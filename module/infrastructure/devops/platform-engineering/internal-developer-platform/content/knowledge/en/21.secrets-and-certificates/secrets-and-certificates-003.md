# Restricting Which Principals Can Read, Issue, and Rotate Credentials

## 1. Core Problem: Not Everyone Who Can Request Should Read or Rotate Credentials

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, an **Internal Developer Platform (IDP)** is an internal product enabling developers to create services, provision resources, deploy, and operate along standardized paths (*golden paths*). To deliver self-service safely, the **service catalog, software templates, self-service API, secret manager, PKI, and identity system** must operate with crisp permission boundaries.

Suppose a developer on the orders team creates **orders-api** and needs access to staging PostgreSQL. At least four distinct authorization needs arise:

1. The developer wants to **view metadata**: what type of credential the service uses, binding status, and who supports it.
2. The developer wants to **request provisioning** of a credential or **bind** a managed credential to the workload.
3. The **orders-api staging** workload needs to **read/receive the credential value** to connect to the database.
4. An authorized controller needs to **rotate** the credential before expiry and revoke unused versions.

These are **not the same permission**. Being able to request database creation does not automatically allow a developer to read plaintext production passwords. A workload permitted to read credentials to run does not need authority to issue credentials for every service or edit policies. A controller permitted to rotate must still be constrained to **approved sources, consumers, environments, purposes, and conditions**.

A secure IDP separates three axes:

- **Principal:** which human or machine actor performs the action?
- **Action:** lookup metadata, request provisioning, actually issue value, read, bind, modify policy, rotate, or revoke?
- **Target/context:** which credential, of which service and environment, under what time, version, state, and purpose conditions?

**Design principle:** grant least privilege across **principal × action × resource × context**, enforce checks at sensitive execution boundaries, and record audits. Permissions to see a catalog reference, request provisioning, issue, consume, and rotate must be designed independently.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **authentication**, **authorization**, **ownership**, **approval**, and **audit** in an IDP.
2. Build a principal–action matrix covering developers, service owners, workloads, pipelines, issuers, rotation controllers, operators, and security.
3. Craft **least-privilege**, default-deny policies scoped by team/service/environment/purpose and lifetime.
4. Protect **credential reads**, **issuance**, **binding changes**, **rotation**, and **revocation**.
5. Identify privilege escalation via shared tokens, service accounts, mapping edits, approval workflows, and CI/CD.
6. Design controlled **just-in-time/break-glass** exception paths instead of broad standing privileges.
7. Test authorization with both allow cases and deny cases, backed by audits and operational metrics.

## 2. Distinguishing Identity, Ownership, Roles, and Authorization

### 2.1. Authentication Is "Who," Authorization Is "What Is Permitted"

**Authentication** establishes a trusted principal, via SSO for humans or signed, verifiable workload identities/tokens for applications. **Authorization** decides whether that principal may perform a given action on a resource in the current context.

For example, a user validly signed into SSO and belonging to the orders team is not automatically permitted to:

- Read plaintext credentials for `orders-api` production.
- Issue administrative tokens from an external provider system.
- Modify policies so another workload reads the orders database.
- Revoke a signing key shared by multiple services.

Similarly, a Pod with a valid ServiceAccount is not automatically allowed to consume every Secret in its namespace. **A valid identity does not imply every action is valid.**

### 2.2. Ownership Is an Input, Not a Blank Check

The **service owner** holds business and operational responsibility for a service: stating requirements, assessing impact, and verifying consumers. Ownership may qualify a permission like `request_binding`, yet should not automatically imply `read_private_key` or `override_policy`.

Someone changing teams can lose authority over a prior service. Thus ownership must come from an **authoritative, maintained source**, not an arbitrary YAML field anyone can edit. Critical permission decisions must re-evaluate against current state.

### 2.3. Approval, Execution, and Audit Are Three Distinct Responsibilities

A production credential request may pass through:

- **Request:** the service owner specifies need and scope.
- **Approve:** an authorized party confirms creation or access aligns with policy.
- **Execute:** a secret issuer/controller performs the action within permitted scope.
- **Consume:** the rightly identified workload uses the credential.
- **Audit/review:** systems and responsible reviewers inspect evidence without routinely reading plaintext.

Approval workflows must never replace backend authorization checks. An approved request whose **service ID, target secret, or environment** is later modified must be re-validated; never reuse an old approval for a different action.

### 2.4. RBAC and ABAC Complement Each Other

**RBAC (Role-Based Access Control)** typically grants capabilities by role—developer, service owner, platform operator, PKI issuer. **ABAC (Attribute-Based Access Control)** adds context attributes: service ID, owner team, environment, credential purpose, data classification, rotation state, device/session posture, and lifetime.

Examples:

| Rule | RBAC Contributes | ABAC Adds |
| --- | --- | --- |
| Developer requests staging binding | `developer`/`service-owner` role | Only team-owned services, valid profiles, and quotas |
| Workload reads secret | `workload` role | Matching workload identity, environment, purpose, active binding |
| Rotation controller executes rotation | `rotation-controller` role | Only assigned credentials, matching approved schedule/change |
| PKI issuer issues certificate | `certificate-issuer` role | Permitted SANs, trust domain, usage, and TTL |
| Auditor inspects history | `auditor` role | Permitted system, tenant, time range, and data scope |

Never rely on **role names** alone when multiple teams and environments share an IDP. A `developer` role in staging must never suffice to read every team's production secrets.

## 3. Principal Directory and Trust Model

### 3.1. Principals to Model

| Principal | Primary Goal | Identity to Use | Permissions to Constrain |
| --- | --- | --- | --- |
| **Developer** | Create services, request resources, inspect status | SSO user with verified groups/attributes | Scoped metadata and requests; never self-grant production plaintext |
| **Service owner/tech lead** | Manage needs, confirm impact, operate service | User identity + ownership from trusted source | Approve certain bindings/changes; not full key-admin powers |
| **Runtime workload** | Read scoped credentials to run app | Short-lived / verified workload identity | Read/use only secrets bound to its service + env |
| **CI/CD runner** | Build, deploy, and configure references | Pipeline identity scoped by repo/job/environment | Avoid reading all secrets or minting arbitrary admin tokens |
| **IDP orchestrator** | Check policy, process requests, orchestrate | Control plane service identity | Action-scoped API permissions; avoid shared superuser |
| **Secret issuer/backend** | Create/issue credentials or keys per policy | Dedicated backend identity | Issue within profile, scope, and TTL |
| **Rotation controller** | Rotate, verify consumers, revoke old versions | Dedicated controller identity | Only assigned bindings and lifecycle actions |
| **PKI/CA controller** | Issue/renew/revoke certificates by identity | PKI identity + trust policy | Never sign arbitrary SANs or purposes |
| **Platform operator/SRE** | Investigate, recover, handle incidents | Personal identity, task/JIT permissions | Status, filtered logs, approved operations |
| **Security/IAM administrator** | Govern policies, access reviews, incidents | Dedicated privileged identity, MFA/step-up controls | Not default reader of all plaintext |
| **Auditor** | Verify history and compliance | Read-only audit identity | Never read secret values to build reports |
| **Break-glass responder** | Recover during extraordinary incidents | Controlled emergency privileged identity | Scope, duration, reason, audit, post-incident review |

Never **use one shared service account** for developers, automation, and workloads just to simplify integration. When all actions share one principal, audits cannot attribute who initiated what, per-service revocation breaks down, and blast radius spikes on compromise.

### 3.2. Human and Machine Principals Need Separate Auth Paths

**Humans:** authenticate via organizational identity provider; permissions depend on groups/roles/ownership plus conditions like MFA, approvals, or session limits for sensitive actions.

**Workloads:** prove identity through mechanisms issued by a trusted runtime, such as service-account-linked workload identity, cloud IAM workload federation, or a controlled identity broker. Tokens/claims must be verified for signature, issuer, audience, subject, expiration, and applicable conditions.

**CI/CD:** receives identity bound to the exact job/repository/environment, ideally short-lived tokens for trusted workflows; never share one broad production provider secret across all pipelines.

**Controllers:** hold dedicated automation identities restricted to specific stores, secret paths, or lifecycle actions. A compromised controller token can be a major incident, so limit blast radius and monitor anomalous activity.

### 3.3. Identity State Changes Over Time

Policies must account for:

- Users leaving teams or accounts being disabled.
- Repositories transferring owners, pipelines changing environments.
- Pods recreating and old tokens expiring.
- Workloads retiring or services changing names/identities.
- Rotation controllers having privileges revoked after an incident.
- Secrets marked revoked while stale copies/leases remain in runtime.

A decision valid when creating a binding **is not guaranteed valid** when reading, rotating, or revoking weeks later. Value-issuing and sensitive-change boundaries must check **current authorization**.

## 4. Action Catalog: Separating Read, Issue, Bind, Rotate, and Revoke

### 4.1. A Semantically Clear Action Model

| Action | Nature | Risk If Granted Too Broadly |
| --- | --- | --- |
| **metadata:view** | View alias, purpose, owner, status, support path per permissions | Leaks topology, sensitive tenant/secret details |
| **binding:request** | Request linking a consumer to a credential | Out-of-scope requests, though no value returned directly |
| **binding:create/update** | Write mapping between service identity and secret source | Redirects consumer to a privileged secret |
| **permission:grant/revoke** | Change policy for who can read/use secrets | Grants attacker access or breaks applications |
| **credential:issue** | Generate or issue credentials/keys/certificates | Creates unauthorized credentials without quantity/TTL bounds |
| **credential:read** | Retrieve plaintext secret or authenticating value | Direct access to protected data/systems |
| **credential:use** | Call an allowed operation with non-exportable credential/key | Unauthorized signing/decryption even without the private key |
| **credential:rotate** | Initiate or execute move to new version | Disrupts consumers, alters or overrides access |
| **credential:revoke** | Invalidate credential/version | Causes outages impacting multiple consumers |
| **credential:delete/retire** | Decommission and handle end-of-lifecycle resources | Loss of recovery ability, data, and auditability |
| **policy:edit** | Modify allow/deny rules | Escalates privileges across all other actions |
| **audit:view/export** | Inspect decision and action history | Exposes sensitive metadata and operational paths |

In particular, distinguish **two meanings of "grant/issue"**:

1. **Issue:** create a new credential, certificate, or valid issuance from an issuer.
2. **Grant access:** authorize a principal to use an existing credential.

They may appear together in one workflow yet **are not the same action**. Authority to mint a new API key does not imply authority to grant it to every workload; authority to grant a binding does not imply authority to mint a privileged admin token.

### 4.2. Illustrative Default Permission Matrix

Legend: **Scoped** = must satisfy policy by service/env/purpose; **No** = not granted via default path; **Dedicated flow** = requires approval or specialized privilege. This is **not a universal policy template**.

| Principal | View Metadata | Request Binding | Issue Credential | Read Value | Rotate | Revoke | Edit Policy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Developer/team member | Scoped | Scoped | No | No | Request | Request | No |
| Service owner | Scoped | Scoped | Dedicated flow | Dedicated flow if truly needed | Request/approve in scope | Request/approve in scope | No |
| Workload identity | When needed | No | No | Scoped | Usually no | No | No |
| CI/CD identity | Scoped | Possibly via workflow | No | Only if job genuinely requires | Not by default | No | No |
| IDP orchestration identity | Per API need | Executes with checks | Calls issuer in scope | Avoid plaintext unless essential | Scoped orchestration | Scoped orchestration | No |
| Secret issuance service | Required status | No | Scoped | Per backend mechanics only | Within backend scope | Within backend scope | No |
| Rotation controller | Scoped | No | Issues version for rotation | Only as mechanics require | Scoped | Scoped | No |
| Security/IAM administrator | Per duty | Not by default | Per procedure | Not by default | Dedicated flow | Dedicated flow | Scoped and controlled |
| Auditor | Per audit scope | No | No | No | No | No | No |
| Break-glass responder | Per incident | Dedicated flow | Dedicated flow | Dedicated flow | Dedicated flow | Dedicated flow | Cannot bypass emergency policy |

**Default deny** applies to every undefined permission. Every "Scoped" cell must bind **principal, resource, environment, action, and extra conditions**; this table is a discussion map before translation into executable policy.

## 5. Least Privilege and Separation of Duties

### 5.1. Bounding Both Horizontally and Vertically

**Horizontally:** the orders workload cannot read payments secrets; staging cannot read production; namespace/tenant A cannot view tenant B's secrets.

**Vertically:** metadata viewers cannot read values; requesters cannot self-approve; approvers cannot edit policies and execute against arbitrary targets; rotators cannot mint out-of-scope admin credentials.

Scope permissions narrowly along:

- **Resource:** a single binding, trusted-label secret set, or dedicated tier.
- **Action:** read, issue, rotate, revoke, modify binding kept distinct.
- **Principal:** humans, workloads, controllers, pipelines separated.
- **Environment:** sandbox/staging/production.
- **Purpose:** `database-reader`, `API-client`, `TLS-server`, signing.
- **Time:** lease, token TTL, or JIT duration.
- **Risk:** critical data and systems require additional controls.

### 5.2. Separation of Duties (SoD)

**Separation of Duties** reduces the chance that one principal can both approve and execute sensitive changes unchecked. For example, creating a production mTLS certificate with a special SAN:

1. Service owner requests the SAN and purpose.
2. Policy checks whether the service may hold that identity.
3. Authorized person/group approves exceptions if policy requires.
4. PKI issuer issues the certificate **bound** to the approval.
5. Runtime controller deploys and verifies.
6. Audit is recorded; system reports status and accountable owner.

An approval is not a reusable "yes" string for another request. Bind approvals to **service ID, SAN, purpose, environment, requested action, expiration, and policy version**; if the request changes, re-evaluate.

### 5.3. Avoiding Cosmetic SoD

If someone cannot directly issue credentials yet can **edit the rotation controller's role** into a full issuer, paper separation collapses. Protect:

- Permissions to edit IAM/secret store policies.
- Permissions to edit controller manifests or configs.
- Permissions to edit pipelines/job definitions running under powerful identities.
- Permissions to issue tokens or assume roles into privileged principals.
- Ability to self-approve requests when policy forbids it.

For high-risk systems, control **indirect privilege escalation paths** and track effective configuration changes, not just documented policies.

## 6. Designing Executable Policies: Principal, Action, Resource, Context

A good policy expresses **who, does what, on which resource, under what conditions**. Avoid writing "platform team can manage all secrets": that is overly broad, unmeasurable for risk, and untestable.

### 6.1. Decision Structure

~~~yaml
# Policy modeling example - for design discussion only.
policy_id: orders-db-staging-access
effect: allow
principal:
  kind: workload
  verified_service_id: orders-api
  verified_environment: staging
action: credential:read
resource:
  binding_id: sb-orders-db-staging
  purpose: database-write
conditions:
  binding_state: active
  credential_state: valid
  workload_identity_verified: true
  policy_version: current
audit:
  record_decision: true
  include_secret_value: false
~~~

This is **not** a ready-to-apply configuration for Vault, AWS IAM, Google Cloud IAM, or OPA. In a real system, attributes like `verified_service_id` and `verified_environment` must come from signed claims/identities or trusted sources, never from a caller-supplied request body.

### 6.2. Pseudocode for Read Decisions

~~~text
FUNCTION authorize_read(caller, binding, environment, now):
  IF NOT verify_cryptographic_identity(caller):
    RETURN DENY("UNAUTHENTICATED")
  IF NOT binding.is_active:
    RETURN DENY("BINDING_INACTIVE")
  IF binding.consumer_service_id != caller.verified_service_id:
    RETURN DENY("WRONG_CONSUMER")
  IF environment != binding.environment
     OR caller.verified_environment != binding.environment:
    RETURN DENY("ENVIRONMENT_MISMATCH")
  IF NOT permission_exists(caller, "credential:read", binding):
    RETURN DENY("ACTION_NOT_ALLOWED")
  IF binding.secret_is_revoked OR binding.secret_is_expired(now):
    RETURN DENY("CREDENTIAL_NOT_VALID")
  IF explicit_deny_applies(caller, binding):
    RETURN DENY("EXPLICIT_DENY")
  RETURN ALLOW_WITH_AUDIT
~~~

Real applications may enforce additional checks: trust domain, audience, human device posture, tenancy, network restrictions, time-bound grants, or data classification. This pseudocode illustrates only the sequence of key checks; **never substitute it for threat modeling or implementation testing**.

### 6.3. Why a Single Role Is Not Enough

Suppose a `developer` role gets `credential:read` on all secrets labeled `team=orders`. If someone creating a secret can edit labels freely, they could re-label another team's secret as `orders`. Therefore:

- Policy attributes must come from **trusted sources with tight write controls**.
- Policies should not rely solely on labels editable by the entity seeking access.
- Bind explicitly to **resource ownership** and exact service/environment.
- Sensitive deny policies must override standard allows under engine semantics.
- If label/owner syncing fails, never treat "missing label" as public.

### 6.4. The Request–Approve–Execute Boundary

A self-service API can execute:

~~~mermaid
flowchart TD
    A[Caller requests issue / rotate / revoke] --> B[Authenticate caller and validate input]
    B --> C[Check action, owner, environment, purpose, and policy]
    C --> D{Eligible for automation?}
    D -->|Yes| F[Create operation with immutable scope]
    D -->|Requires approval| E[Approval by authorized principal with expiry]
    E --> G{Approved for exact scope?}
    G -->|No| X[Denied / cancelled with reason code]
    G -->|Yes| F
    D -->|Denied| X
    F --> H[Backend issuer/rotator re-verifies action]
    H --> I{Backend permits?}
    I -->|No| Y[Blocked/failed and audited]
    I -->|Yes| J[Execute and reconcile state]
    J --> K[Consumer verification, rollback/cleanup if needed]
    K --> L[Update metadata and audit, return no value]
~~~

An approved operation must store **target identity, action, resource ID, environment, purpose, TTL, and policy reference**. Never swap targets post-approval and use the issuer's authority to mint a different credential.

## 7. Restricting Principals Who Read Credential Values

**Reading** directly exposes secrets. Distinguish **catalog metadata view permissions** from **fetching a usable credential**.

### 7.1. Three Permission Tiers Often Conflated

| Tier | Content Returned | Primary Audience |
| --- | --- | --- |
| **Catalog metadata** | Alias, purpose, owner, binding status, support, deadlines per scope | Developer, service owner, operator |
| **Operational metadata** | Logical locator, version/lease state, check results, request/audit refs per scope | Controller, SRE, security, or authorized owner |
| **Credential value or private key** | Value used to authenticate/sign/decrypt | Authorized workload or required dedicated workflow |

**Never place secret values in the service catalog** and mask them with asterisks in the frontend. Once an API sends plaintext to the browser, it can leak via network responses, caches, extensions, developer tools, and indexes. A reference must be an identifier, **never a signed URL letting anyone with the URL fetch the secret**.

### 7.2. Enforcing Permissions at Value Issuance

For read workflows, the secret manager or authorized value-issuing component must:

1. Authenticate the real token/identity; verify issuer, signature, audience, expiration, and binding.
2. Confirm the principal is an **authorized consumer** of the resource in that environment.
3. Check the `credential:read` action explicitly rather than inferring from catalog visibility.
4. Verify secret/version/lease state and any active denies.
5. Return the value over a protected channel strictly to the needing component.
6. Audit **principal, action, resource, timestamp, outcome**—never the value.

If a workload uses an SDK or sidecar, read authority belongs to the **authorized workload/agent identity**, not a service name submitted in a JSON string. Where caching exists, verify TTL, access scope, revocation, and refresh mechanics.

### 7.3. Humans Do Not Always Need to Read Plaintext

When provisioning a staging database, a developer can:

- Request resource and binding provisioning.
- Observe `access_verified` status.
- View identity/permission troubleshooting steps.
- Rotate or request revocation within permitted scope.

All without ever seeing the password. That is **superior** self-service, because routine workflows no longer depend on humans copying and holding credentials.

If a task genuinely requires a human to use a temporary credential (such as an authorized investigation tool), build a **dedicated access path** with narrow scope, MFA/just-in-time/approval per policy, short expiry, audit, and no storage in catalog/chat. Never expose a "Show all secrets" button for owners out of convenience.

### 7.4. Reading Values Through Indirect Privileges

Principals lacking direct **get secret** access may still:

- Create a Pod/Job mounting a Secret readable by a privileged service account.
- Edit a Deployment to run a malicious container using the authorized workload identity.
- Edit a pipeline deployed with a production identity and print the credential.
- Assign/assume a role to become a privileged principal.
- Edit `SecretProviderClass`/sidecar configs to fetch a different secret.

Therefore, evaluate **effective access paths**, not just one IAM verb. Anyone permitted to change workload definitions, run exec/debug, edit CI/CD, or access nodes may reach values **via runtime**. Protect deployment admission, workload identity, repository branches, pipeline trust, namespaces, and operator privileges accordingly.

## 8. Restricting Principals Who Issue and Grant Credentials

**Provisioning** has two branches: **issuing a new credential** and **granting access to an existing credential**. They need separate permissions, quotas, and audits.

### 8.1. Issuing New Credentials

An issuer may generate database credentials, API tokens, or certificates. Invariants:

- Issue only for a **verified principal or consumer**.
- Match **service, environment, purpose, resource, scope/role, and TTL**.
- Never issue an **admin credential** when only read-only access was requested.
- Never issue certificates for unauthorized SANs/subjects.
- Prevent duplicates on retry/timeout; ensure ownership and revocability.
- Never return values via the catalog or self-service API when the caller does not need to read them.
- Enforce quotas/rate limits and clear behavior when backends are unavailable.

### 8.2. Granting Access to Existing Secrets

Granting is a **permission change**; the main risk lies in binding an existing secret to a new consumer:

| Scenario | Mandatory Checks |
| --- | --- |
| Team owner wants service to read team's own staging secret | Service/secret ownership, identity, environment, purpose |
| Developer wants to attach production secret to staging workload | Deny by environment or dedicated risk-assessed exception workflow |
| CI job wants to read signing key | Verify whether reading key is actually needed vs. calling signing service |
| Controller wants to grant read access to another service | Validate both source and target permissions; block confused-deputy |
| A role attempts to grant higher privileges than itself | Block privilege escalation; separate `policy:edit` |

Someone with `binding:update` permission can escalate privileges without ever reading plaintext directly if they point a sensitive secret to a workload they control. Thus `binding:update` must be treated as a sensitive action, not "just editing metadata."

### 8.3. Policy-Bounded Issuance Example

~~~yaml
# Internal policy contract example, not provider-native IAM.
grant_request:
  requester: "verified-user-from-sso"
  target_consumer: "verified-workload-orders-api-staging"
  resource: "managed-database-orders-staging"
  purpose: "database-read"
  environment: staging
  maximum_credential_ttl: "4h"
  required_checks:
    - "requester_can_manage_target_service"
    - "source_resource_allows_consumer"
    - "purpose_is_allowed_for_profile"
    - "policy_and_quota_approved"
    - "no_explicit_deny"
  issue_mode: "brokered_to_runtime"
  return_secret_value_to_requester: false
~~~

**TTL here is illustrative**, not a universal recommendation. Actual limits depend on backend, workload, processing time, and risk. For credentials supporting dynamic rotation, TTL/leases also need proper renew/reissue mechanics.

### 8.4. Issuing Dynamic Credentials and Leases

Short-lived credentials reduce unauthorized exposure windows only if:

1. Dynamic accounts/roles are genuinely narrowly scoped.
2. The issuer evaluates policy on every issue/renew.
3. Lease/revocation honors exact backend semantics.
4. Workloads refresh and connection pools handle expiry/reconnect.
5. No single high-privilege static bootstrap token is shared across all credential requests.

An issuer authorized to create dynamic credentials must enforce **quotas and count caps** to prevent account/lease storms. Never claim "short-lived credentials are safe" while ignoring **issuance paths and issuer privileges**.

## 9. Restricting Principals Who Rotate and Revoke Credentials

**Rotation** replaces credentials/versions and transitions consumers onto valid versions. **Revocation** invalidates a value or permission. Both can directly impact production even if the new value never leaks.

### 9.1. A Rotation Workflow Involves Multiple Permissions

~~~mermaid
flowchart TD
    A[Service owner or schedule requests rotation] --> B[Authorization on action and target]
    B --> C{Within automated scope?}
    C -->|Yes| E[Controller authorized to rotate exact binding]
    C -->|Requires review| D[Approval bound to target, policy, expiry]
    D --> E
    C -->|No| Z[Denied + reason and audit]
    E --> F[Issue new credential/certificate version]
    F --> G[Distribute using authorized identity]
    G --> H[Consumer reload/reconnect/rollout]
    H --> I{App, permissions, and health checks pass?}
    I -->|Not yet| J[Blocked, investigate and recover per policy]
    J --> H
    I -->|Pass| K[Revoke/retire old version when permitted]
    K --> L[Audit and update verified status]
~~~

This is a general model; not every system supports two simultaneous credentials. When compromise is suspected, incident response policy may require immediate revocation instead of gradual transition. Therefore distinguish **routine rotation** from **incident-driven revocation**.

### 9.2. Separating Initiate, Approve, Execute, and Verify

| Rotation Action | Suitable Principal | Required Constraints |
| --- | --- | --- |
| **rotation:request** | Service owner or scheduled automation | Matching service, binding, and environment |
| **rotation:approve** | Authorized owner/group per policy | Cannot expand scope; block self-approval where disallowed |
| **rotation:execute** | Rotation controller | Assigned secret classes/bindings only |
| **rotation:distribute** | Runtime integration | Authorized consumers only, protected channel |
| **rotation:verify** | Health checker or service owner | Output holds no secrets; checks right version/scope |
| **revoke:execute** | Controller or emergency responder | Permitted targets only; audit and safety gates |
| **rotation:audit** | Platform/security auditor | Scoped metadata, decisions, and timestamps |

A user allowed to click "Rotate" in the portal does not necessarily hold permission to **issue versions** directly. They have permission to **request** the operation; the controller holds execution rights and re-verifies full scope.

### 9.3. Explicit Stateful Lifecycle

~~~text
requested
  -> approved (if needed)
  -> issuing
  -> new_version_issued
  -> distributing
  -> consumer_verifying
  -> old_version_revoking
  -> completed

Exception branches: denied, blocked, failed,
                    recovering, cancelled, partial.
~~~

`new_version_issued` **is not `completed`**. A newly issued certificate not yet deployed across all replicas or a new password written to the secret manager before the app reconnects are unfinished states.

### 9.4. Revocation Is More Than Deleting a Record

Revocation may involve:

- Disabling tokens, database accounts, certificates, or key usage rights.
- Terminating runtime leases/grants, or waiting for real expiration mechanics to take effect.
- Coordinating credential cutover for affected consumers.
- Handling copies in Pods, VMs, caches, files, backups, and audits per policy.
- Recording ownership, reason, timestamp, and verification state.

Deleting a secret reference in the catalog **does not revoke** the credential in the backend. Conversely, revoking a credential blindly without knowing consumers causes avoidable outages. Principals authorized to revoke production credentials need tight scope, blast-radius confirmation, and clear emergency procedures.

### 9.5. When Rotation Must Pause

- Complete consumer list or critical dependencies remain unverified.
- Runtime lacks reload mechanics or recovery has not been tested.
- New certificate has wrong SAN/chain or is untrusted by target systems.
- Backend disallows overlap and cutover plan is unverified.
- Another rotation operation is already running on the same binding.
- Monitoring indicates regressions, connection failures, or SLO stop triggers.
- Executing principal lost authorization or approval expired/mismatched target.

Safely pausing beats marking `completed` while part of the workload has not switched. Maintain an accountable owner and surface status to the owner.

## 10. TLS/mTLS Certificates and Private Keys: Restricting Issuers, Consumers, and Rotators

Digital certificates illustrate especially clearly how **issue**, **read**, and **use** differ. A CA may issue a certificate; runtime needs to use the private key during TLS; developers usually need only to see which certificate is bound, when it expires, and how to request renewal.

### 10.1. Three Distinct Assets

| Asset | Role | Principal Restrictions |
| --- | --- | --- |
| **Public certificate/chain** | Presents public key and attested identity | Distributable to right clients; internal SANs/hostnames may still be restricted |
| **Workload private key** | Proves identity or signs/runs TLS protocol | Used only by authorized runtime/keystore/HSM; never in catalog |
| **CA private signing key** | Issues certificates or signs trust chains | Strictly protected CA/HSM; never freely readable by devs/CI |

A PFX/PKCS#12 bundle or PEM containing a private key must be classified as a secret even if users call it a "certificate file." Public certificates may carry SANs naming internal hosts, so **cryptographically public** does not mean **every employee should see them**.

### 10.2. Authorizing Certificate Issuance

**Service owners** can request certificates for their services. **PKI issuers** can issue certificates after checking:

- Subject/SAN belongs to an authorized identity or domain.
- Purpose matches: server TLS, client mTLS, code signing, or other allowed usage.
- TTL/validity, key usage, and CA policy match.
- Issuer is authorized for the exact CA profile, not an arbitrary root CA.
- Request and approval bind **service, environment, SAN, purpose, and duration**.
- Renewal/revocation lifecycle has an owner, audit, and completion criteria.

A developer must not obtain a certificate for another team's domain simply by typing that SAN into an IDP form. Nor should a controller sign certificates across all trust domains if it only operates a subset of staging services.

### 10.3. Who Reads Private Keys?

Many systems never need a human principal to read a private key. With non-exportable keys, applications can call KMS/HSM or a keystore for signing operations without extracting the key. However, **permission to invoke signing** remains highly sensitive and requires controlling purpose, inputs, timing, quotas/rate limits, and audit.

If runtime truly needs a TLS private key for handshakes, deliver it via controlled secret delivery, restricting file/memory reads, node permissions, and container access. Never grant broad read access to pipelines just to copy private keys from CI into Pods.

### 10.4. Certificate Rotation Nuances

A newly **issued** certificate does not mean:

- The server has reloaded and serves the new certificate.
- The private key matches the public key.
- The SAN matches the protected endpoint/identity.
- Clients verify the trust chain.
- Every replica/edge node has transitioned.
- The old certificate is revoked/retired at the right time.

Thus a person or controller with `certificate:renew` completes the job only after verifying endpoints and scoped consumers, not when the CA returns `issued`.

## 11. Permissions in Kubernetes, CI/CD, and Runtime: Indirect Read Paths

A common mistake is treating **RBAC `get Secret`** as the entire surface through which credentials can leak. In practice, permissions to edit workloads or run pipelines often let code run under an identity that holds secret-read access.

### 11.1. Kubernetes Risk Matrix

| Permission / Mechanism | Risk Even Without Direct `get Secret` | Controls to Evaluate |
| --- | --- | --- |
| **get/list/watch Secrets** | Directly read Kubernetes Secrets in permitted namespaces | Minimal RBAC; limit list/watch; audit |
| **create Pods/Jobs** | Create workload using a ServiceAccount/Secret mount caller shouldn't reach | Admission, policies on service accounts/volumes/secrets, namespace isolation |
| **update Deployment** | Change image/command to print credentials to logs | Repo/CI controls, admission, deploy approvals, image policy |
| **pods/exec or debug** | Read files/env/runtime memory in an authorized Pod | Restrict exec/debug, personal identities, and audit |
| **node access** | Read volumes/runtime data of multiple Pods | Node hardening, workload isolation, operator permissions |
| **edit ServiceAccount/IAM binding** | Bind workload to an identity with broader secret reads | Admission and review of identity/role changes |
| **edit SecretProviderClass/CSI** | Point mount at a different secret backend | Source/target policies, controller permissions |
| **control secret-sync operator** | Change `remoteRef` or target to copy credentials | CRD permissions, namespace, store scope, controller identity |

**Kubernetes Secrets** may store Base64 in `data`; Base64 is not encryption. Enforce RBAC, encryption at rest where required, backup policies, and node/runtime controls. Syncing from a secret manager into a Kubernetes Secret creates **a copy** and a new permission surface.

### 11.2. Example Using References Without Embedding Secrets in Manifests

~~~yaml
# Illustrative manifest; Secret orders-db-auth was provisioned securely.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      containers:
        - name: app
          image: registry.example.invalid/orders-api:v1
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-auth
                  key: password
~~~

The manifest holds only reference names, no passwords. Yet **it is not automatically secure**: anyone able to edit the Deployment can swap the image to read env vars, anyone with exec can inspect the process, and env vars can leak via debug/crash dumps. When secrets rotate, env vars usually do not change inside running processes; coordinate rollout/restart appropriately.

### 11.3. CSI/Agent and Controller Permissions

With a CSI driver, sidecar, or external secret operator, an additional **controller** principal reads the backend and creates files/copies for Pods. That controller principal needs:

- Read access strictly for mapped secrets scoped by namespace/service/environment.
- Write access strictly to matching target namespaces/volumes and scope.
- Never a cluster-wide root token reading every secret while letting arbitrary Pods choose `remoteRef`.
- Controlled refresh, revocation, and error handling.
- Action audits and blast-radius limits if the controller is compromised.

If the secret manager gives a cluster-wide controller broad read access while users can freely create objects telling the controller to fetch any path, that is a cluster-level **confused-deputy**. Evaluate policies on the **request object**, the **controller**, and the **secret store**.

### 11.4. CI/CD Identities

Pipelines need sufficient authority to build/deploy, without necessarily reading plaintext application secrets. If authorized to sign artifacts or deploy to production:

1. Verify **job origin**: repository, branch/tag, environment, and trigger conditions.
2. Issue only short-lived tokens/roles to authenticated, eligible jobs.
3. Avoid production secrets for untrusted pull requests or arbitrary scripts.
4. Protect workflow definitions, runners, artifacts, and logs.
5. Do not grant pipelines default rights to edit secret policies or mint admin credentials.
6. On deploy, prefer passing **references/configs** so runtime fetches secrets under its own identity.

An altered CI job becomes an indirect read path if it holds **exec workload** or **export secret** powers; model that threat even when the CI role lacks `credential:read` in the secret store.

## 12. Preventing Privilege Escalation Across Catalog, Templates, and Self-Service APIs

A platform with multiple entry points (portal, CLI, API, templates, webhooks) must enforce authorization consistently on the **server**; never rely on hiding a "Rotate" button in the UI.

### 12.1. Privilege Escalation Paths to Prevent

| Flaw | Consequence | Proper Protection |
| --- | --- | --- |
| API trusts `service_id` from request body to decide owner | Caller claims to be another service | Compare against trusted identity/ownership registry |
| Binding target editable post-approval | Request low-risk permission then execute on high-risk target | Approval binds operation target/version/scope |
| Developer edits secret label `team=orders` | Policy reads new label and grants access | Restrict editing attributes used in authorization |
| Catalog has `includeValue=true` parameter | Metadata visibility turns into plaintext read | Exclude value fields from catalog contract |
| IDP uses admin token to proxy every read | Backend becomes a confused-deputy | Check caller, resource, action at value boundary; avoid plaintext proxy |
| Pipeline runs arbitrary code with production IAM | Workflow editor can exfiltrate secrets | Trust policy, branch/review controls, runner isolation, least privilege |
| Owner self-approves disallowed requests | Bypasses SoD | Enforce requester ≠ approver on server; re-verify |
| Rotation controller accepts arbitrary secret paths | Escapes assigned boundary | Allowlist binding IDs and verify target on backend |
| Non-exportable KMS key allows arbitrary signing | Signing authority can be abused | Scope crypto actions/purposes, audit, and caller |
| User guesses request ID or reference | Reads sensitive status / resource enumeration | Endpoint-level authorization and minimal responses |

### 12.2. Default Deny and Safe Failure Rules

A policy needs clear behavior when data is missing:

- Identity unauthenticated → **deny**; never infer from IP/username.
- Service ownership unconfirmed → **blocked/deny** with verification path.
- Policy engine/issuer unavailable → issue no new permissions via unapproved mechanisms.
- Reference nonexistent or caller unauthorized → return non-disclosing error avoiding sensitive target leaks.
- Token expired/revoked → issue no new secrets for that session.
- Rotation status unverified → never mark `completed`.

**Fail closed** on issuing new access differs from policies for **continuing already-authorized connections** during a secret manager outage. The latter must be explicitly designed around TTL, risk, and availability needs—never via hardcoded fallback passwords.

## 13. Temporary Access, Just-in-Time, and Break-Glass

An on-call responder may need to handle a production incident where everyday permissions fall short. The answer is not giving the entire team standing **secret-admin** rights.

### 13.1. Just-in-Time (JIT) Permissions

**JIT** grants elevated access scoped in target and time for a specific task. For example, an SRE needs 30 minutes to inspect rotation states on a certificate group, rather than holding permanent access to read every private key.

Workflow:

1. Authenticated individual submits a request stating reason/ticket/incident.
2. System checks role, owner, target, action, and policy conditions.
3. Require approval/MFA/step-up when risk warrants.
4. Access is granted strictly for the specified resource/action and TTL.
5. Every sensitive operation is audited with a correlation ID.
6. Permissions auto-expire or are revoked early upon task completion.
7. Post-incident review for major events.

JIT can apply to **deep metadata reads, rotations, revocations, or operations**; never assume JIT automatically grants plaintext read access.

### 13.2. Break-Glass Is an Exception Path, Not Daily Operations

**Break-glass** handles extraordinary incidents when normal workflows cannot restore service. Design requires:

| Element | Requirement |
| --- | --- |
| Activation | Clear incident reason and conditions; never used to skip normal queues |
| Identity | Named accountable individual, appropriate strong authentication |
| Scope | Only the needed system/action/credential, as narrow as possible |
| Duration | Short time limit, auto-expiring, revoked post-incident |
| Approval | Per emergency policy; if post-approved, mandatory audit review |
| Audit | Never disable logging or hide actions; avoid recording secret values |
| Monitoring | Alert designated security/owners |
| Closure | Review, revoke permissions, assess credentials needing rotate/revoke, fix root cause |

For suspected credential exposure, **immediate revocation** may be necessary even if some consumers face disruption. That is an authorized incident response decision, not an arbitrary action by anyone able to browse the catalog.

### 13.3. Avoiding Standing "Super-Privileges"

Warning signs to review:

- Every platform team member can fetch production secrets.
- Support team shares one root token untied to individual identities.
- A CI runner can both edit policies and read values across all environments.
- Break-glass credentials never rotate or expire.
- Elevated access can be enabled merely by editing catalog metadata.
- Audits cannot distinguish principal and action.

Good design completes **most tasks via standard self-service** and handles rare exceptions via tracked JIT/break-glass, rather than compensating for poor platform UX with broad privileges.

## 14. Permission Lifecycles: Request, Grant, Review, Expire, and Revoke

Credentials have lifecycles, and **principal permissions** have lifecycles of their own. A binding valid today can become over-privileged when a service changes teams, an application retires, or policies evolve.

### 14.1. Separating Lifecycles

| Subject | Start | What to Evaluate on Change | End |
| --- | --- | --- | --- |
| **User/group** | Joins or assigned service | Team change, role change, departure | Revoke permissions tied to old ownership/role |
| **Workload identity** | Service/runtime registered | Deploy profile/namespace/cluster changes | Identity and bindings invalidated |
| **Credential value** | Version/token/cert issued | Rotation, expiry, exposure, policy | Revoke/expire/delete per policy |
| **Secret binding** | Consumer permitted to use secret | Purpose/env/resource/owner changes | Unbind and confirm consumers no longer depend on it |
| **Approval** | Decision for operation/scope | Target, policy, or lifetime changes | Expired/consumed/revoked |
| **JIT grant** | Temporary privilege activated | Task finished or risk shifts | Auto-expired or revoked |
| **Audit record** | Action recorded | Review/incident/compliance | Retained per policy |

Deleting a service from the catalog does not necessarily revoke its credentials or identities. Conversely, deleting a secret still used by production consumers causes outages. The platform must tie these lifecycles to **trusted references and ownership**.

### 14.2. Periodic Access Review Process

An access review should verify:

1. Does the principal still exist and hold that role?
2. Are the service and resource still active with a confirmed owner?
3. Is the granted action still necessary—e.g., is read-only enough instead of admin?
4. Do environment, target, and purpose still match?
5. Are there **duplicate permissions or indirect escalation paths** through CI/Kubernetes?
6. Is the binding/permission still accessed or merely stale permission debt?
7. Have incidents or policy changes occurred requiring early revoke/rotate?
8. Is review evidence recorded with an accountable party for remediation?

**Seldom-used permissions** might be obsolete, yet never auto-revoke production access solely for "30 days with no access event" if a workload runs monthly or for DR. Account for dependencies, observation windows, and downtime risk.

### 14.3. Policy Changes Must Not Silently Alter All Permissions

When modifying global rules, the platform team must evaluate **blast radius**: which services, credentials, and actions are impacted. Proper process:

- Perform diff and scope analysis.
- Check which legitimate requests would start getting denied.
- Test against representative identities and resources.
- Roll out in stages when feasible.
- Record policy version, approver, and rationale.
- Watch for deny spikes, connection failures, and support load.
- Maintain a safe policy rollback path without disabling auditing.

An overly broad policy change can trigger an outage even if every rule looks "safe" in isolation. **Security and operability must be designed together.**

## 15. Logs, Audits, and Evidence: Tracking Who Did What Without Recording Secrets

Authorization cannot be operated if post-incident logs say only "secret accessed" without principal, action, and resource. Yet logging entire requests/responses leaks the very secrets you protect.

### 15.1. What an Audit Record Must Answer

- **Who:** verified principal type and principal ID.
- **What:** `read`, `issue`, `grant`, `binding:update`, `rotate`, `revoke`, `policy:edit`.
- **On what:** scoped resource/binding/version reference.
- **In what context:** service, environment, purpose, request/correlation ID.
- **What decision:** allow/deny, reason code, and policy version.
- **When:** `occurred_at` and system ingestion time if different.
- **What outcome:** `accepted`, `succeeded`, `failed`, `blocked`, `verified`.
- **Who approved / which exception:** when approval, JIT, or break-glass applies.

Never record **plaintext passwords, private keys, access tokens, raw JWTs, provider responses with credentials, full connection strings, or customer data**. Even a request body field called "metadata" could hold a secret if a caller pasted it there by mistake; sanitize at source.

### 15.2. Example Metadata-Only Audit Event

~~~json
{
  "event_id": "audit-rot-1702",
  "occurred_at": "2026-11-19T09:15:00Z",
  "principal": {
    "kind": "rotation-controller",
    "id": "platform-rotator-staging"
  },
  "action": "credential:rotate",
  "resource": {
    "binding_id": "sb-orders-db-staging",
    "service_id": "orders-api",
    "environment": "staging"
  },
  "policy": {
    "decision": "allow",
    "version": "2026-11-policy-v4"
  },
  "operation_id": "op-rotate-8531",
  "result": "new_version_issued",
  "consumer_verified": false,
  "correlation_id": "trace-8f3b",
  "schema_version": 1
}
~~~

This sample is **hypothetical** and intentionally holds no value. It shows only one rotation step, **not final completion**. If telemetry sets `result` to `completed` before consumers are verified, dashboards will report falsely.

### 15.3. Distinguishing Audits, Metrics, and Catalog

| Data | Purpose | Protection |
| --- | --- | --- |
| **Raw audit** | Trace who/what/when, investigations, compliance | Retention, granular permissions, and integrity |
| **Operational metrics** | Errors, latency, rotation backlog, deny rates | Cohort aggregation; avoid high cardinality and sensitive metadata |
| **Catalog projection** | Show developers owner/status and next steps | Scoped metadata, zero secret values |
| **Incident record** | Record incident timeline and decisions | No plaintext copies; link to protected audits |

Do not let a "view dashboard" role automatically "export all raw audits" if events hold sensitive topology/identities. Also avoid ranking staff by log volume or denial counts; investigate **systemic causes and policy mismatches** instead.

### 15.4. Events Worth Alerting On

- Unusual spike in denied read requests from a workload/identity.
- Principal newly granted broad `permission:grant` or `policy:edit`.
- Large-scale rotation or revocation outside scheduled plans/windows.
- JIT/break-glass activated with unusual scope or frequency.
- Secret read by an identity absent from the consumer map.
- Certificate issuance with SAN/purpose outside normal profile.
- Binding owner/environment/source altered post-approval.
- Many credentials/leases issued in a short burst.
- Auditing disabled, missing events, or credential issuer stops reporting state.

Alerts must have **owners and runbooks** to prevent alert fatigue. Alert responders/automation also need scoped rights; never let an alert handler auto-rotate/revoke every credential unconditionally.

## 16. Failures, Outages, and Denials: Designing for the Real Path

When a secret request is blocked, developers need to know **what can be fixed and who is accountable**, without seeing secret values. When the secret manager fails, workflows must preserve permissions and state.

### 16.1. Failure Classification

| Category | Example | Appropriate Remediation Authority |
| --- | --- | --- |
| **Authentication failed** | Expired token, wrong audience, invalid issuer | Workload owner checks identity; platform checks broker |
| **Authorization denied** | Staging reading production, wrong consumer/purpose | Access request workflow or valid config fix |
| **Ownership unknown** | Service has unverified owner | Confirm ownership from trusted source |
| **Policy requires approval** | Special production binding | Authorized reviewer evaluates exact target |
| **Credential expired/revoked** | Token or certificate no longer valid | Rotation/renewal or incident workflow |
| **Backend unavailable** | Secret manager, PKI, or IAM timeout | Reconcile, retry with backoff, recover per SLO |
| **Partial rotation** | One replica still uses old version | Owner/controller checks reload, rollout, health |
| **Access path misconfigured** | Wrong CSI/agent/Kubernetes ServiceAccount mapping | Platform/runtime owner fixes in scope |
| **Audit failure** | Mandatory evidence cannot be written | Per policy: block sensitive action or switch to safe path |

Not every denial is a security breach or user error. A policy-compliant denial is a **valid protective outcome**, yet the job "have a usable credential" remains unfinished. Report **policy success** separately from **task success**.

### 16.2. Avoid Uncontrolled Fallback Permissions

A flawed reaction to a secret manager timeout:

> "To keep the service alive, stash a backup root password in the catalog and use it when vault fails."

This creates a lasting attack surface and can bypass revocation. Proper resilience must be **designed upfront**: caching strictly within approved permissions/TTL, continuing valid connections where policy allows, retry/backoff, HA/DR, evaluated grace periods, and failing closed when new permissions cannot be verified.

### 16.3. Retries and Uncertain State

A timed-out `issue` command might have created a token; retrying blindly creates a second, unmanaged one. A timed-out `revoke` might have revoked the version, or not.

To avoid mistakes:

1. Tie operation IDs/idempotency keys to principal, action, target, and scope.
2. Record **unknown/reconciling** when the backend state is uncertain.
3. Reconcile with the issuer/secret manager by resource/operation ID.
4. Retry safe actions per contract without widening permissions.
5. Block conflicting concurrent operations on the same binding when needed.
6. Never report **completed** until the final outcome is verified.

### 16.4. Informative Errors Under Controlled Disclosure

~~~json
{
  "request_id": "req-rot-291",
  "operation": "credential:rotate",
  "state": "blocked",
  "reason_code": "ROTATION_TARGET_OUT_OF_SCOPE",
  "next_action": "contact_authorized_service_owner",
  "support_owner": "platform-runtime",
  "correlation_id": "trace-78ab"
}
~~~

This hypothetical response contains no values. If the principal is not even allowed to know the resource exists, the backend can return less detail to prevent enumeration. **Higher sensitivity does not mean being vague to the legitimate owner**: once authorized, accountable parties need clear reason codes and remediation paths.

## 17. Securing Permissions for New Service Creation and Existing App Onboarding

In an IDP, **greenfield** (newly created) and **brownfield** (already running) services share the identity and policy engine yet pose different execution risks.

### 17.1. Golden Path for New Services

For a staging HTTP API with no production consumers yet, the platform can:

1. Confirm the requester has permission to create a service for the team.
2. Create the service ID and verified **workload identity**.
3. Provision a standard database profile and binding with a least-privilege role.
4. Let the issuer generate the credential and runtime fetch it directly via identity.
5. Verify staging connectivity and guardrail checks.
6. Add owner, alias, status, and support path to the catalog—never values.

Developers never need `credential:read` to finish this journey. They need scoped `request/provision` permissions, while runtime needs `read/use`. The rotation controller manages lifecycle separately.

### 17.2. Brownfield Services with Long-Lived Credentials

A legacy production service may share a password across an API, worker, and batch job. Before changing policies or rotating:

- Inventory consumers, owners, environments, and schedules.
- Check whether secrets ever landed in repos, CI vars, logs, and backups.
- Verify which workload identity or secret integrations the runtime supports.
- Determine if credentials support multiple active versions simultaneously.
- Plan rollout, compatibility testing, rollback/restore, and halt conditions.
- Separate **catalog-only**, **policy assessment**, **runtime binding migration**, and **rotation** scopes without conflating them.

**Do not pull plaintext into the catalog to inventory.** Use credential types, owners, binding metadata, and minimized statuses.

### 17.3. Example of Misunderstood Brownfield Permissions

An app team wants to move a production database credential into the secret manager. An operator says, "I'm responsible for migration, so I need read access to every password." Yet if an agent can pull the secret from the old runtime and transfer it **directly over a protected channel** into the new store, the operator may only need permissions to **manage the operation and view audits**, never holding plaintext.

If a step truly requires an operator to handle a value, evaluate a dedicated/JIT permission, a migration path leaving no unintended copies, and a subsequent revocation plan. Never turn migration exceptions into standing privileges.

### 17.4. Separating Permissions by Capability

| IDP Capability | Developer | Runtime/Automation | Owner / Authorized Party |
| --- | --- | --- | --- |
| Register catalog secret metadata | Request in scope | Controlled metadata sync | Verify ownership |
| Provision database credential | Request valid profile | Issuer creates, workload reads | Review quota/role exceptions |
| Rotate staging credential | Request/trigger per role | Controller rotates, consumer verifies | Monitor errors and receive result |
| Rotate production credential | Request and supply impact | Controller follows change plan | Approve/canary/rollback per policy |
| Revoke exposed credential | Report incident and request handling | Scoped responder/controller | Security/incident owner decides |
| Modify cross-team binding | Not by default | Backend enforces | Approval from source/target and policy |

The key point is that **a self-service experience can coordinate multiple distinct principals** without handing all permissions to the human clicking the button.

## 18. Testing Authorization: Verify Both Valid Actions and Privilege Escalation Paths

A demo showing "workload reads secret successfully" proves only **one allow path**. It does not prove others cannot read, issue, or rotate secrets. Security authorization testing needs **positive, negative, and abuse-case tests**.

### 18.1. Essential Test Matrix

| Case | Principal / Action Tested | Required Result |
| --- | --- | --- |
| Authorized staging read | `orders-api` staging reads matching binding | Allow and audit; return value only to workload |
| Wrong service | `payments-api` staging requests orders secret | Deny, return no value |
| Wrong environment | `orders-api` staging requests production binding | Deny by environment |
| Wrong purpose | `orders-api` reader requests admin credential | Deny, no role elevation |
| Metadata-only user | Developer views catalog and tries calling read-value | Metadata valid; read denied |
| Cross-team issue | Team A developer requests issuing Team B secret | Deny or enforce defined source/target approval |
| Bind redirect | Caller edits binding target to a workload they control | Deny if ownership/permissions invalid |
| Forged service ID | Caller edits `service_id` in JSON while token identity stays same | Never use self-asserted string as identity |
| Untrusted policy attribute | Caller edits label/annotation to self-grant access | Deny or ignore untrusted attributes |
| Approval target changed | Secret/env/SAN modified post-approval | Must re-evaluate/re-approve |
| Expired approval | Reuse expired decision to issue/rotate | Deny |
| Unauthorized rotate | Workload identity directly rotates credential | Deny unless explicitly designed |
| Rotation other binding | Staging controller rotates production binding | Deny by controller scope |
| Premature completed | Issuer creates new version, one consumer hasn't updated | Never mark rotation completed |
| Revoked credential | Principal uses revoked token/lease/key | Deny per designed semantics and expectations |
| Unauthorized revoke | Developer revokes out-of-scope production secret | Deny, audit |
| Break-glass TTL | Responder uses privilege past expiration | Deny, auto-revoke grant |
| Missing audit | Sensitive action cannot write mandatory audit | Handle per policy; never silently drop controls |

### 18.2. Testing Indirect Permissions

Do not stop at the secret-read API. For Kubernetes and CI/CD, verify:

1. Can someone lacking secret read access **create a Pod** with a privileged ServiceAccount and print env/files to logs?
2. Can someone able to edit a Deployment swap the image to extract secrets from runtime?
3. Can someone editing a pipeline run under a production identity from an untrusted branch?
4. Can someone editing a `SecretProviderClass` or binding resource instruct a controller to fetch arbitrary remote secrets?
5. Can someone permitted to update labels on a secret trigger an ABAC allow policy?
6. Can a lower-tier policy administrator assume a higher role or grant themselves `policy:edit`?

Design these checks inside **authorized test environments** using synthetic resources and test identities. The goal is uncovering over-broad permissions, not attempting unauthorized access on live systems.

### 18.3. Using Test Fixtures Without Real Credentials

~~~json
{
  "fixture_id": "authorization-secrets-test-01",
  "credential_marker": "FAKE_NONFUNCTIONAL_SECRET_5729",
  "resource": "test-orders-db-staging",
  "allowed_principal": "workload-orders-staging",
  "denied_principals": [
    "workload-orders-production",
    "workload-payments-staging",
    "developer-metadata-reader"
  ],
  "expected": {
    "authorized_read": "allow",
    "unauthorized_read": "deny",
    "catalog_contains_marker": false,
    "audit_contains_marker": false
  }
}
~~~

This dummy marker **has zero login capability**. Tests must ensure it never appears in the catalog API, index, webhooks, pipeline logs, tracing, or exports. A single marker check is not enough to prove zero leakage in encoded/binary forms; add schema, serializer, log, and copy checks.

### 18.4. Action-Based Acceptance Criteria

~~~gherkin
Feature: Limit credential privileges by principal and action

Scenario: Authorized workload reads only its credential
  Given the workload has a verified service identity
    And the binding is active in its environment
    And the read action is permitted by current policy
  When the workload requests the credential
  Then the secret provider allows only that scoped read
    And the decision is audited without the credential value

Scenario: Developer can request but not read production secret
  Given the developer owns a supported service
  When the developer requests a managed credential binding
  Then the IDP evaluates the request against ownership and policy
    And no plaintext value is returned to the developer
  When the developer directly attempts credential read
  Then the value-issuing system denies unauthorized access

Scenario: Rotation requires the right controller and scope
  Given a rotation controller is authorized for staging binding A
  When it tries to rotate production binding B
  Then the request is denied and audited
  When it rotates binding A with current approval or policy
  Then the new version must be verified by the consumer
    And completion is not recorded before the agreed lifecycle steps
~~~

These scenarios are **illustrative specifications**, not executed tests. When implementing, add token claim, IAM permission, policy version, resource state, and event assertions matching the provider.

### 18.5. Good Tests Protect Real Data Too

Never use plaintext production credentials in labs or tests. Never log secrets and grep for them to "verify" in live systems. Test with synthetic canaries, isolated channels, and scoped test data; clean up temporary resources, accounts/roles, tokens, and permissions afterward.

## 19. Scenario A: Provisioning Credentials for a New HTTP API

**Hypothetical context:** a developer creates **orders-api staging** from a standard template and needs PostgreSQL. Service ownership belongs to the orders team, the database is provisioned via the self-service API, and runtime runs under a dedicated workload identity.

### 19.1. Permissions Before Running the Workflow

| Task | Executing Principal | Primary Permission |
| --- | --- | --- |
| Pick template, request DB | Orders team developer | `service:create`, `binding:request` in scope |
| Verify permissions, quota, owner | IDP control plane + policy | `policy:evaluate` by resource and caller |
| Create DB credential | Issuer/provisioning backend | `credential:issue` for right profile and target |
| Bind to runtime | IDP binding controller | `binding:create` in verified scope |
| Read credential to connect | `orders-api` staging workload | `credential:read` on exact binding |
| Verify connection | App/service verification | Uses app permissions; reports result without value |
| Rotate before expiry | Rotation controller | `credential:rotate` on right binding/profile |
| View status and errors | Developer/service owner | Authorized `metadata:view` and `status:read` |

**No step requires the developer to read the password.**

### 19.2. End-to-End Flow

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant IDP as IDP API
    participant Policy as Policy / IAM
    participant Issue as Credential issuer
    participant Store as Secret manager
    participant App as orders-api staging
    Dev->>IDP: Create service + request database binding
    IDP->>Policy: Authenticate requester, verify team, scope and quota
    Policy-->>IDP: Allow request
    IDP->>Issue: Issue scoped credential with target binding
    Issue->>Store: Store credential/version and access rules
    Issue-->>IDP: Binding ID / operation status, no plaintext
    IDP-->>Dev: Request status + alias, no plaintext
    App->>Store: Authenticate workload identity, request read
    Store->>Policy: Authorize App to read exact binding
    Policy-->>Store: Allow only scoped read
    Store-->>App: Credential value on authorized path
    App-->>IDP: Connectivity verified, no secret value
    IDP-->>Dev: Usable + support links
~~~

The secret store does not have to perform every identity step directly as drawn; a broker/sidecar may validate tokens and direct the backend accordingly. What matters is **the backend never trusts a prior IDP allow decision to skip read authorization at value-issuance time**.

### 19.3. Completion and Failure Conditions

**Completed:** staging app connects to database with right profile, owner/identity traced, policy un-bypassed, zero secret values in catalog/UI/CI/logs.

**Incomplete cases:**

- Database provisioned with wrong role; app cannot run.
- Developer had request permission, yet no valid workload identity exists.
- Binding created, yet principal denied due to environment mismatch.
- Issuer timed out; unclear whether token was created.
- Rotation reports issued while app holds an old connection pool credential.

Never declare **self-service success** solely because an API returned `202 Accepted` or created a database. Measure **time-to-verified-usability** and the rate of eligible cases finishing independently.

### 19.4. Wrong-Permission Scenario

Suppose a developer on the payments team finds the reference **orders-db-staging** on an internal page and tries using the payments service account to read it. The system must deny access based on **workload identity and binding policy**, even though the reference name exists and is easy to guess. This acceptance test matters more than hiding aliases in the UI.

## 20. Scenario B: Rotating a Production Credential with Multiple Consumers

**Hypothetical context:** a production payment application has an HTTP API, a queue worker, and a nightly batch job. Components rely on database credentials and an mTLS certificate; rotation is due by policy or expiry.

### 20.1. Why You Should Not Grant One "Rotate All" Permission

A "rotate all payments secrets" action could:

- Break the API if pools fail to reconnect.
- Break the worker on the next job run.
- Cause partner systems to reject the new certificate due to trust chain/SAN issues.
- Revoke credentials early before a consumer switches.
- Create bad permissions if the executor redirects bindings to other targets.

Define **exact scope, consumers, and impact**, rather than granting blanket rotation rights by team name.

### 20.2. Recommended Role Split

| Stage | Accountable Role | Evidence |
| --- | --- | --- |
| Initiate request | Service owner or controller schedule | Binding/version to rotate, reason, deadline |
| Assess dependencies | Service owner, SRE/DBA/PKI as needed | List of API/worker/batch, SLOs, recovery plan |
| Approve sensitive change | Authorized approver per policy | Approval bound to operation, target, deadline |
| Issue new version | Issuer/PKI controller | Issue event and scoped version metadata |
| Distribute | Secret runtime integration | Sync and credential receipt state |
| Verify | Service owner / verification controller | Connections, batch runs, handshakes, or smoke tests |
| Revoke old version | Rotation controller or incident responder | Revocation under approved conditions |
| Audit and close | Platform workflow | Evidence all in-scope consumers passed |

Not every case needs manual approval; routine flows can automate under pre-approved profiles with crisp guardrails. Yet **having no manual "Approve" click** never removes policy checks or owner accountability.

### 20.3. Pause and Recovery Rules

- **Routine rotation:** wait for all consumers, overlap when backend allows, evaluate errors before revoking old.
- **Incident rotation:** suspected exposed credentials follow urgency and incident owner decisions; early revocation may be needed.
- **Uncertain backend state:** reconcile operation; never mass-issue versions after timeouts.
- **Consumer errors:** pause, check permissions, versions, and network; apply designed rollback/forward-fix.
- **Policy/approval expired:** stop execution, re-request against current target if needed.

For database schema migrations or irreversible data changes, rolling back a secret is only a small part of recovery; never assume one "Undo" button restores the whole service.

### 20.4. Success Criteria

Rotation is `completed` when the new credential/version is actively used by in-scope consumers, health/behavior pass, old version revocation complies with policy, audits are complete, and no plaintext leaked. **Certificate issued** or **password updated** are merely intermediate technical milestones.

## 21. Measuring Least Privilege and Experience Quality as an IDP Product

Integrating IAM, secret stores, and PKI into golden paths is not just about "having policies." Developers must **complete authorized tasks**, get understandable status updates, and avoid begging for permissions in chat every time. Meanwhile, the platform team must prove automation **does not widen privileges, skip audits, or increase incidents**.

### 21.1. Per-Journey Scorecard

| Journey | User Outcome | Primary Metric | Guardrail |
| --- | --- | --- | --- |
| **Request binding** | Workload has verified scoped connection | Eligible self-service completion rate; P50/P90 request-to-usable | No cross-team/env, no values in API/catalog |
| **Issue credential** | Credential issued to right consumer/role/TTL | Scoped issuance success; time-to-issued | No wrong SAN/role, no duplicates |
| **Read/use credential** | Right workload accesses; wrong workload denied | Authorized access success & latency; denial analysis | No values in logs, no unapproved bypasses |
| **Routine rotation** | Consumers switch versions, old handled per policy | Verified rotations before deadline | No unfinished consumers, no unauthorized revokes |
| **Certificate renewal** | TLS/mTLS endpoints serve verified new cert | Renewal verification before expiry | Valid SAN/chain/key/trust, private key unexposed |
| **JIT access** | Authorized user finishes urgent task safely | Time to authorized op; grant expiry adherence | Proper MFA/approval/scope/audit |
| **Revocation** | Credentials/access revoked when needed | Time to effective scoped revocation | No missed consumers; no lost audits |

**Never set "zero denials" as a target.** Denials can prove policies are blocking unauthorized access. Track **legitimate denials, misconfiguration gaps, identity errors, and risky attempts**.

### 21.2. Calculating Scoped Self-Service Completion

\[
\text{Self-service completion rate} =
\frac{\text{eligible cases verified complete without out-of-band manual intervention}}
{\text{total eligible cases with sufficient observation window}}
\]

A case properly denied for trying to read an out-of-scope secret may be a **policy enforcement success**, yet is not **task completion** for obtaining a usable credential. An eligible case lacking permission due to misconfigured workflow setup must be tracked as **friction**, never dropped from the denominator to make reports look prettier.

### 21.3. Defining Baselines and Targets

Before setting targets, the platform team should:

1. Select cohorts: workload type, environment, credential type, and policy profile.
2. Define `start`, `eligible`, `blocked`, `issued`, `access_verified`, `consumer_verified`, and `completed`.
3. Collect baselines from events and real journey observations.
4. Separate waiting time, execution time, and rework; separate new from experienced users.
5. Define mandatory guardrails and operational thresholds for incidents/costs.
6. Set targets realistic for resources and data reliability; review on a pilot cadence.

Never apply a single latency benchmark to both **staging short-lived tokens** and **production PKI requiring multi-consumer checks**. Speed matters only when results are safe and operable.

### 21.4. Audits and Alerts Must Not Become New Secrets

Events may contain sensitive metadata about systems, principals, or secret IDs. Enforce access control on dashboards/audits, manage retention, and trim unnecessary fields. Never put sensitive tokens/secret paths into public metric labels or dump raw provider responses onto a message bus just for tracking convenience.

## 22. Common Mistakes When Restricting Principals

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Catalog viewers can read values | Catalog audience is far broader than secret store | Split `metadata:view` and `credential:read` |
| Bundling request, approve, issue into one role | Developers can self-mint privileged credentials | Separate actions, scope, and risk-based SoD |
| Using only a `developer` role name | Cross-team and production reads | Add ABAC by service, env, purpose, resource |
| Trusting caller-supplied `service_id` | Spoofs workload identity | Check verified claims and trusted ownership source |
| Treating references as bearer tokens | Anyone guessing ID can fetch secret | Separate authorization at value boundary |
| Allowing binding changes without checking source/target | Redirects secret to another consumer | Gate grant/bind as sensitive actions |
| Giving a controller full issuer rights | Compromising one controller hits all teams | Scope each controller by resource/action/TTL |
| Treating shared root token as "service account" | Indistinguishable consumers, hard to revoke | Dedicated identities and short-lived credentials |
| Protecting only `get Secret` in Kubernetes | Pod creators/editors can read indirectly | Admission, deploy trust, exec/node controls |
| CI/CD holds production rights on every branch | Untrusted code can extract secrets | Job-scoped identity, repo/env policy |
| Approving once then swapping target | Reuses valid approval for different change | Bind approvals to target/scope/version |
| Rotation controller marks `completed` right after `issue` | Consumers still hold old credentials | Check rollout, reload, health, and old-version state |
| Revoking a secret by deleting catalog entry | Credential remains active in backend | Revoke at secret store and verify consumers |
| Every developer can rotate production | Causes outages and policy violations | Separate request from execute, approvals, guardrails |
| Operators view plaintext to debug | Widens secret exposure surface | Status/reason codes; dedicated JIT if unavoidable |
| Timeless break-glass access | Emergency power becomes permanent | MFA, scope, TTL, alerts, and post-review |
| Assuming short-lived tokens skip policy checks | Misbehaving issuer floods valid tokens | Policy on every issue/renew, audit, and caps |
| Skipping usage checks on non-exportable KMS keys | Signing/decryption can still be abused | Authorize crypto operations and purposes |
| Testing only `allow` paths | Misses privilege escalation | Negative + indirect-access tests |
| Logging raw JWTs/provider responses to troubleshoot | Leaks secrets to SIEM/tracing | Metadata-only audits, redaction at source |
| Optimizing for low deny counts | Pressures loosening policies excessively | Analyze deny reasons and legitimate needs |
| Bulk-revoking access by inactivity | Breaks infrequent batch jobs or DR | Review dependencies and observation windows |

## 23. Workshop: Building a Permission Matrix and Tests for Three Workloads

### 23.1. Hypothetical Context

An IDP operates for:

- **Orders team** creating a new staging HTTP API needing read/write database credentials.
- **Payments team** running a production app, worker, and nightly job using a vendor token.
- **Platform PKI** managing mTLS certificates for a multi-replica production gateway.

Developers can use portal, CLI, or API. The control plane integrates with the secret store and PKI. The platform team wants self-service yet has not settled who may **request, issue, read, rotate, revoke, and approve**.

### 23.2. Exercise A — Classify Principals

List real principals for each workload, including:

- Service creator and service owner.
- Runtime workload identity, batch job identity, and pipeline identity.
- Issuer and rotation controller.
- Authorized approvers, platform SRE/security, audit viewer.
- Approved emergency recovery responders.

For each principal, specify **identity source**, where it runs, lifetime, and verifiable scope. Never treat aliases or self-asserted service IDs as identities.

### 23.3. Exercise B — Permission Matrix

Fill in the table:

| Principal | `metadata:view` | `binding:request` | `credential:issue` | `credential:read/use` | `credential:rotate` | `credential:revoke` | `policy:edit` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Developer orders | ... | ... | ... | ... | ... | ... | ... |
| `orders-api` staging | ... | ... | ... | ... | ... | ... | ... |
| CI/CD orders | ... | ... | ... | ... | ... | ... | ... |
| `payments` production worker | ... | ... | ... | ... | ... | ... | ... |
| Rotation controller payments | ... | ... | ... | ... | ... | ... | ... |
| PKI issuer | ... | ... | ... | ... | ... | ... | ... |
| Platform SRE | ... | ... | ... | ... | ... | ... | ... |
| Break-glass responder | ... | ... | ... | ... | ... | ... | ... |

For each "allow" cell, specify **resource/owner/environment/purpose/TTL** and audit path. For each "approval" cell, describe who approves and what operation attributes the approval binds to. "No" must be enforced by backend denials, not merely UI hiding.

### 23.4. Exercise C — Policies and Tests

Write at least six tests:

1. Orders developer requests a staging binding successfully without reading plaintext.
2. `orders-api` staging reads its matching binding; `payments` workload cannot read it.
3. Staging controller cannot rotate a production secret.
4. A catalog editor cannot redirect a production secret to their workload.
5. An untrusted pipeline cannot assume a production role or read credentials.
6. Certificate issuer rejects SANs outside the gateway's ownership.

Add tests for:

- Expired approvals cannot be used to issue.
- Break-glass expires automatically and records audits.
- Rotation never reaches `completed` while a consumer remains unverified.
- Revocation executes at the backend, not merely deleting metadata.
- Catalog/index/log data flows contain no secret values.
- Secret manager timeouts do not create admin fallbacks or duplicate issuances.

### 23.5. Exercise D — Operational Decisions

Suppose a production credential is suspected exposed right before a critical batch job. Answer:

1. Who is authorized to declare and coordinate the incident?
2. Who can execute revoke/rotate, and when is break-glass justified?
3. Which consumers are affected; is there a safe way to preserve service?
4. Should you wait for routine overlap, or revoke immediately?
5. How do you audit actions thoroughly without recording plaintext?
6. When is the work finished and what post-incident review is needed?

No single answer fits all systems; decisions depend on **exposure level, safety constraints, credential transition capability, and incident owner accountability**.

### 23.6. Decision Record Example

~~~yaml
# Discussion template, not a policy engine config.
decision_id: orders-staging-credential-control
workload: orders-api
environment: staging
resource_purpose: database-write
principals:
  requester: orders-team-developer
  consumer: orders-api-workload
  issuer: db-credential-issuer-staging
  rotator: platform-rotator-staging
  audit_viewer: security-auditor-restricted
access_model:
  request_binding: owner-scoped
  issue: issuer-scoped
  read_value: consumer-only
  rotate: controller-scoped
  revoke: controller-or-authorized-incident-workflow
  policy_edit: independently-controlled
conditions:
  - "Verified identity, service ownership and environment"
  - "Purpose matches database privilege"
  - "No production access from staging principal"
  - "Default deny and audit metadata-only"
evidence:
  - "Authorized consumer can access resource"
  - "Cross-team and cross-environment access denied"
  - "Issued and rotated credentials stay out of catalog"
  - "Rotation completed only after consumer verification"
decision_status: proposed-for-pilot
~~~

### 23.7. Self-Check Questions

1. Why should someone allowed to request provisioning not automatically read credentials?
2. How do **issue** and **grant** differ?
3. Why does ownership not automatically grant permission to read all private keys of a service?
4. Why must both `binding:update` and `credential:read` be authorized?
5. When does rotation require separate approval and what must the approval bind to?
6. Why do short-lived credentials not replace authorization?
7. How can a Kubernetes role without `get Secrets` still leak secrets?
8. What risks remain with a non-exportable KMS key if signing permissions are too broad?
9. How do you restrict a certificate issuer to sign only SANs belonging to a service?
10. How does break-glass differ from standing operator permissions?
11. What fields must an audit record have, and what must it never contain?
12. If an issuer has minted a token yet one consumer has not refreshed, what is the rotation state?
13. When should new actions be denied if the policy/identity provider is unavailable?
14. How can self-service success be measured without weakening guardrails?
15. Why does sharing one admin token across teams expand the blast radius?

## 24. Acceptance Checklist for Restricting Credential Read, Issue, and Rotation Principals

### 24.1. Identity, Policy, and Ownership

- [ ] Every principal holds a **distinct, authenticated identity**, never trusting self-asserted `service_id`.
- [ ] Users, workloads, CI runners, issuers, rotators, operators, and auditors have distinct roles/identities.
- [ ] **metadata:view**, **credential:read**, **credential:issue**, **binding:update**, **credential:rotate**, **credential:revoke**, and **policy:edit** are separated.
- [ ] Policies default-deny when permissions, ownership, or identities are invalid or missing.
- [ ] Resources are scoped by **service/team/tenant, environment, purpose, and data classification**.
- [ ] ABAC attributes used in authorization come from trusted sources with restricted write permissions.
- [ ] Request, approve, execute, and audit follow risk-appropriate separation of duties.
- [ ] Approvals bind target/action/scope/version/expiry; changing target forces re-evaluation.
- [ ] Access reviews run when owners, teams, workloads, or service lifecycles change.

### 24.2. Reading and Issuing

- [ ] Viewing the catalog grants no implicit **plaintext read** access.
- [ ] Secret stores or value-issuing boundaries check current authorization, never treating references as bearer credentials.
- [ ] Workloads read only required credentials through verified identity and proper runtime channels.
- [ ] No shared root/admin token serves as the default workload path.
- [ ] Issuers are constrained in roles, TTLs, purposes, quotas, and credential types they may create.
- [ ] Grant/bind operations validate both source and target to block confused-deputy attacks.
- [ ] No self-issuance or policy alteration via editing catalog forms/labels.
- [ ] Issue timeouts are handled with operation IDs, reconciliation, and idempotency.
- [ ] API/CLI/UI neither collect nor return plaintext when users only need to request bindings.
- [ ] Kubernetes, CI/CD, Pod exec/debug, controller, and node permissions are evaluated as **indirect read paths**.

### 24.3. Rotation, Revocation, and Exceptions

- [ ] Rotations define scope, owner, state, completion criteria, and recovery plan.
- [ ] Service owners can request actions yet cannot arbitrarily issue/rotate every target.
- [ ] Controllers rotate only assigned bindings and environments.
- [ ] Separate policies govern routine rotation versus incident-driven revocation.
- [ ] **Rotation completed** occurs only after consumer verification and proper old-version handling.
- [ ] Certificate issuance validates SANs, key usage, trust scope, and CA authority.
- [ ] Private keys/CA signing keys stay out of the catalog; **crypto:use** permissions are also enforced.
- [ ] Revocation executes at the backend and reconciles, never just deleting catalog metadata.
- [ ] JIT/break-glass access has scope, expiry, activation rules, audit, alerts, and post-review.
- [ ] Consumer impact, batch schedules, connection pools, and replicas are verified prior to production changes.

### 24.4. Testing, Operations, and Experience

- [ ] Positive tests cover real allow paths.
- [ ] Negative tests cover cross-team, cross-environment, wrong purpose, and unauthorized actions.
- [ ] Tests cover escalation via **binding redirects, policy labels, pipeline identities, and Kubernetes workload edits**.
- [ ] Tests cover expired/mismatched approvals, expired JIT grants, and controllers attempting out-of-scope rotation.
- [ ] Tests cover provider outages, timeouts, retries, duplicate issues, partial rotations, and cleanup.
- [ ] Audits capture principal, action, resource, result, policy version, timestamp, and correlation ID **without values**.
- [ ] Catalog, indexes, logs, metrics, webhooks, exports, and support tickets never distribute secrets.
- [ ] Developers are guided to inspect status and request legitimate permissions rather than copying passwords.
- [ ] Case-based metrics track verified completion, wait time, auth/policy failures, rotation backlog, and manual support.
- [ ] Do not optimize to "reduce denials" by relaxing permissions; evaluate denials by root cause.
- [ ] Operational owners, runbooks, alerting, and periodic review/revocation processes exist.
- [ ] Golden paths are validated on real eligible workloads, ensuring applications **use credentials properly under policy**.

## 25. Applied Conclusion

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, effective self-service does not mean developers, platform operators, or one controller should be allowed to read, issue, and rotate **every** credential. The IDP should enable users to **express intent and track outcomes**, while each sensitive step is executed by a **dedicated principal**: requester, policy/approver, issuer, runtime consumer, rotation controller, and incident responder.

To achieve this, **authenticate real identities**, constrain principal × action × resource × context, enforce least privilege and separation of duties, authorize **where credentials are actually issued**, guard indirect paths through CI/Kubernetes, time-bound approvals/JIT/break-glass, and keep secret values out of audits. For TLS/mTLS and KMS, separate certificate issuance, private key usage or signing operations, and renewal/revocation rights.

A golden path succeeds only when developers **complete their tasks within authorized bounds**, workloads receive proper credentials, rotations are verified at consumers, and neither over-broad permissions nor secret exposure are traded for speed. That is the foundation making **the service catalog, templates, self-service API, security policies, and IDP operations** a trustworthy internal product.
