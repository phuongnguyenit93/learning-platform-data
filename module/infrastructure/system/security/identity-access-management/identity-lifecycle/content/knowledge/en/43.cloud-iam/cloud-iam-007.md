# Temporary cloud credential

**Chapter:** Cloud IAM  
**Topic:** Temporary cloud credential  
**Scope:** Managing short-lived access for humans and workloads in **Identity and Access Management (IAM)** systems; connecting IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and the **Joiner–Mover–Leaver (JML)** model.

## 1. What is a temporary cloud credential?

A **temporary cloud credential** is authentication material with a limited validity period, issued after a system verifies a subject and authorization conditions. It allows a person or workload to execute permitted requests against cloud services within a **defined scope and timeframe**.

Examples:

- An engineer signs in via SSO through an Identity Provider (IdP), selects a read-only role on an AWS account, and receives time-limited AWS STS credentials.
- An application running with an Azure managed identity requests an access token from Microsoft Entra to call a specific resource's API.
- A service on Google Cloud receives an OAuth access token via the metadata server or a supported service account mechanism.
- A CI/CD pipeline presents an OIDC token issued by the CI platform and exchanges it for a short-lived cloud session permitted only to deploy to staging.

What they share is that **the credential has an expiration point**, while representations differ across providers. A temporary credential may be an **access token**, a **multi-part session credential**, or a time-bound proof accepted by the target application/service. Not every short-lived token represents the same kind of authority.

### 1.1. Why are temporary credentials needed?

In legacy models, a script might hold an access key with no clear expiration date. If the key leaks, is copied into logs, or lingers in a repository after the application retires, that access path can persist until the key is revoked.

Temporary credentials help:

1. **Limit exposure time:** A leaked credential can only be used for its remaining validity window, unless the attacker also controls the issuance or refresh mechanism.
2. **Reduce long-lived secret storage:** Workloads obtain credentials at runtime via platform-managed identities or federation.
3. **Apply context at issuance:** Select role, account/project, audience, trust conditions, and certain session caps per provider capabilities.
4. **Improve auditability:** Tie session issuance to the source principal, workload, approval request, and cloud operations.
5. **Support JML:** Block issuing new sessions when an identity changes roles or ends its lifecycle, while addressing live credentials/sessions.

**Important caveat:** A stolen bearer token can still be abused within its validity window. Temporary credentials **do not replace** least privilege, runtime hardening, proper issuer/audience validation, trust controls, and revoking residual permissions.

## 2. Distinguishing credential, token, role, session, and permission

| Concept | Meaning | Example |
| --- | --- | --- |
| **Identity** | Record identifying a human or workload | Employee EMP-6208; service `reporting-api` |
| **Principal** | Subject evaluated by IAM for a request | Role session, managed identity, service account |
| **Authentication** | Verifying identity evidence | SSO with MFA; OIDC token signed by trusted issuer |
| **Authorization** | Deciding what a principal can do on a resource | Read a bucket, deploy a service |
| **Role / policy** | Permission set and conditions granted or evaluated | Deployment role scoped exclusively to staging |
| **Credential** | Information used to prove identity or exercise access | Access token, STS session credentials |
| **Session** | Active access state valid for a timeframe | Cloud console session or assumed-role session |
| **Issuer / STS** | System issuing evidence or exchanging evidence for temporary access | Corporate IdP, CI OIDC issuer, AWS STS |
| **Trust relationship** | Rules determining which issuer/principal may obtain target permissions | Pipeline OIDC subject permitted to use a role |
| **Entitlement** | Permissions assigned to an identity that may outlive any session | Group membership, IAM role assignment, IAM binding |

**Credential expiration does not mean the entitlement was revoked.** A user still belonging to a granting group can sign in again and obtain a fresh credential. Conversely, removing an entitlement may not immediately invalidate an already-issued credential. This distinction is critical during **Mover** and **Leaver**.

### 2.1. Token types often confused

| Type | Primary purpose | Is it a direct credential for calling any cloud API? |
| --- | --- | --- |
| **OIDC ID token** | Proves authentication outcome to a client matching the audience | **No**; do not substitute for an access token when an API requires an access token |
| **OAuth 2.0 access token** | Authorizes calls to a designated resource server | Only for the matching resource/audience and granted permissions |
| **Refresh token** | Requests a new access token per policy | Not used in place of an access token; usually has a distinct lifecycle and needs strict protection |
| **SAML assertion** | Transfers authentication/attribute evidence between IdP and SP | Usually a federation input, not a general cloud API credential |
| **AWS STS session credentials** | Signs and executes AWS API requests under temporary role session rights | Yes, within role/session permissions and applicable boundaries |
| **Kubernetes projected ServiceAccount token** | Proves a Pod's service account to a defined audience | Usually used to authenticate to the Kubernetes API or exchange via cloud federation |
| **Signed URL / Azure SAS** | Grants delegated access to specific resources/actions for a limited time | A **delegated capability**; not equivalent to a general cloud identity/role |
| **Long-lived service-account private key** | Can sign/prove identity or obtain tokens via specific mechanisms | **Not** a temporary-credential model merely because tokens minted from the key expire |

A Signed URL or Shared Access Signature (SAS) is typically a **bearer capability**: anyone possessing the valid URL/token can use it within the signed permissions and expiration. Revoking it early depends on signing method, keys, and service mechanics; blocking the creator's SSO does not automatically revoke every issued URL.

## 3. Two distinct lifecycles: entitlement and credential

A secure system manages both simultaneously:

- **Entitlement lifecycle:** Who is granted which role/group/trust at target clouds? Does that permission still match human or workload status?
- **Credential/session lifecycle:** What proof was issued for an access event, from when to when, and how can it be refreshed or revoked?

~~~mermaid
flowchart TD
    HR["HRIS / Workload registry<br/>Joiner - Mover - Leaver"] --> LIFE["IGA / Lifecycle<br/>Desired access + approvals"]
    LIFE --> IDP["IdP / Directory or workload issuer"]
    LIFE --> GRANT["Cloud IAM entitlement<br/>Role, binding, trust, scope"]
    IDP --> AUTH["Human / workload authentication"]
    AUTH --> EX["Federation / token exchange / STS"]
    GRANT --> EX
    EX --> CRED["Temporary credential + expiration"]
    CRED --> API["Cloud API / resource"]
    GRANT --> DECISION["Resource authorization"]
    API --> DECISION
    DECISION --> LOG["Audit events / monitoring"]
    LIFE -.-> RECON["Desired vs actual vs effective access"]
    GRANT -.-> RECON
    LOG -.-> RECON
~~~

**Key takeaway:** Revoking IAM permissions prevents or limits subsequent grants or usage per provider mechanics, yet you must check **credentials issued before revocation**. Never rely solely on the IdP account having been disabled.

### 3.1. Issuer and acceptor differ

In a federation flow, a **source token** issued by issuer A may only serve to **exchange for a cloud credential** at system B. The cloud credential carries its own expiration and permissions. Source token expiration does not necessarily cause the exchanged cloud credential to expire immediately.

~~~text
Source identity token: issued T1, expires T2
Cloud session credential: issued T1b, expires T3
Condition: T1 <= T1b < T2; T3 can be after T2
Leaver event: T4, occurs between T1b and T3

At T4:
  Block new authentication / credential exchanges per policy.
  Revoke entitlements and issued credentials/sessions where supported.
  Reconcile actual permissions until verified state is reached.
~~~

These timestamps are an **illustrative model**, not prescribing specific lifetimes in AWS, Azure, or Google Cloud.

## 4. Information and attributes to verify

Temporary credentials may be opaque bearer tokens, JWTs, session key bundles, or proprietary formats. **Not every credential type contains all fields below**, but equivalent properties must be understood during design:

| Attribute | Question to answer | Risk if wrong |
| --- | --- | --- |
| **Issuer** | Who issued the proof/credential? | Accepting tokens from an untrusted source |
| **Subject / principal** | Who is the source identity and target subject? | Wrong account or wrong workload |
| **Audience / resource** | Which service is the token intended for? | Replay or misuse of tokens meant for another system |
| **Not before / issued at** | When does the token become valid? | Accepting before permitted start |
| **Expiration** | When does the token/credential expire? | Excessive lifetime or outages if TTL is too short |
| **Role / scope / claims** | What permissions does the credential carry? | Overly broad permissions or wrong environment |
| **Session/source correlation** | Which event, workload, or approval originated the session? | Unable to trace during investigation |
| **Revocation / renewal method** | How can it be terminated or refreshed? | Leaver marked complete while old tokens still work |

Example metadata for an audit system (**not actual access token contents or real credentials**):

~~~json
{
  "credentialEventId": "CRED-2026-0620",
  "sourceIdentityId": "WORKLOAD-reporting-staging",
  "sourceIssuer": "https://ci.example.invalid",
  "sourceSubject": "repo:example/reporting:environment:staging",
  "cloudTarget": "staging-reporting",
  "cloudRole": "reporting-staging-deployer",
  "issuedAt": "2026-11-23T07:00:00Z",
  "expiresAt": "2026-11-23T07:30:00Z",
  "verificationState": "issued"
}
~~~

**Never write actual bearer tokens, session tokens, secret access keys, or refresh tokens into logs** just to collect evidence. Use IDs, secure hashes where technically justified, correlation metadata, and timestamps; protect logs against sensitive data exposure.

## 5. Temporary credential issuance flow for users

For employees, sign-in usually starts at the corporate IdP. The cloud acts as a **relying party/service provider** trusting the SAML or OIDC identity proof and then enforcing IAM.

~~~mermaid
sequenceDiagram
    participant U as Employee
    participant I as Corporate IdP / SSO
    participant F as Cloud federation service
    participant A as Cloud IAM
    participant R as Cloud resource
    U->>I: Sign in + MFA per policy
    I-->>U: SAML assertion / OIDC identity proof
    U->>F: Present proof to trusted target
    F->>F: Verify issuer, audience, signature, expiry
    F->>A: Map principal + approved role/scope
    A-->>F: Trust and entitlement decision
    F-->>U: Cloud session / temporary credential
    U->>R: Call API or open console
    R->>A: Check action/resource permissions
    A-->>R: Allow or Deny
    R-->>U: Access result
~~~

The diagram illustrates a logical pattern, not a fixed protocol for every console. Some platforms use session cookies, others issue tokens via SDKs or role sessions; the control points remain **authenticating the right source, mapping the right permissions, and bounding validity duration**.

### 5.1. Why SSO is insufficient to guarantee Leaver

SSO prevents **new sign-ins** once the IdP disables an account. However, the following may remain:

- Previously issued cloud console sessions or API credentials.
- Refresh tokens in systems utilizing that token type.
- Direct IAM role assignments outside the removed group.
- Local cloud users, access keys, guest accounts, or permissions in another tenant.
- Permissions to assume roles/impersonate service accounts.

The Leaver process must revoke and **verify permissions at target clouds**, paired with session-handling measures matching each provider's actual capabilities.

## 6. Temporary credential issuance flow for workloads

For workloads, a **machine or program** must prove identity without a personal password. Common mechanisms include managed identities, instance/task/execution roles, projected Kubernetes ServiceAccount tokens, CI/CD OIDC federation, and service account impersonation.

~~~mermaid
sequenceDiagram
    participant W as Workload / CI job
    participant S as Runtime identity / OIDC issuer
    participant T as Cloud STS / token endpoint
    participant P as Cloud IAM trust + permissions
    participant R as Cloud API
    W->>S: Obtain workload identity evidence
    S-->>W: Time-limited token or proof
    W->>T: Request exchange for cloud credential
    T->>T: Verify issuer, audience, subject, signature, exp
    T->>P: Check whether principal may assume role
    P-->>T: Allow or Deny
    T-->>W: Temporary cloud credential
    W->>R: Execute operations within granted scope
    R->>P: Evaluate resource permissions
    P-->>R: Allow or Deny
    R-->>W: Result
~~~

This is a federation model. A workload running directly inside a cloud may obtain credentials via a metadata service or SDK credential provider, **without manually implementing HTTP token exchange**.

### 6.1. Trust and permissions must be controlled separately

**Trust:** Which workload is permitted to obtain credentials? Inspect issuer, audience, subject, repository, namespace, branch/environment, and conditions genuinely enforced by the provider.

**Permissions:** Once holding credentials, which actions on which resources and scopes may the workload perform? A deployment role should not implicitly read production data or modify IAM.

If issuer and subject are overly broad, **temporary credentials can still be continuously issued to unwanted workloads**. Short TTLs cannot substitute for narrow trust conditions.

## 7. AWS STS: temporary security credentials

**AWS Security Token Service (STS)** provides operations to issue **temporary security credentials** for accessing AWS resources in supported flows. A set of STS credentials typically includes:

- **AccessKeyId:** Identifier of the session access key.
- **SecretAccessKey:** Secret component used to sign AWS API requests.
- **SessionToken:** Session token paired with the temporary key pair.
- **Expiration:** Timestamp when the credential expires.

**Both SecretAccessKey and SessionToken are sensitive data.** Never put them into Git, tickets, logs, screenshots, or shared job outputs.

### 7.1. Common issuance flows

| Flow | Subject / situation | Control points |
| --- | --- | --- |
| **AssumeRole** | Authorized principal assumes an IAM role | Role trust policy, required permissions, session, and permissions |
| **AssumeRoleWithSAML** | SAML federation from an eligible IdP | Assertion signature, issuer, audience, role mapping, trust |
| **AssumeRoleWithWebIdentity** | Trusted web identity/OIDC token | OIDC provider, claims/conditions, role trust, token TTL |
| **GetSessionToken** | Cases needing a temporary session based on IAM user credentials | Protect source credential, MFA, and corresponding restrictions |
| **EC2/Lambda/ECS/EKS runtime role** | Workload using platform-integrated role/identity | No hardcoded keys; keep runtime permissions and boundaries narrow |

**Most workloads should prefer suitable IAM roles or federation rather than managing long-lived IAM user access keys.** Token issuance mechanics depend on the runtime and service.

### 7.2. AWS IAM roles: trust and permissions

A role has a **trust policy** answering "who can assume the role?" and **permissions policies** answering "what can the role session do?". Boundary layers such as **Service Control Policies (SCPs)**, permissions boundaries, session policies, and resource policies can also influence permissions per AWS semantics.

~~~yaml
# Security requirement PSEUDOCODE, NOT AWS IAM policy JSON
role: learning-staging-artifact-reader
trust:
  issuer: approved-ci-issuer
  audience: expected-cloud-token-exchange
  subject:
    repository: org/learning-api
    environment: staging
permissions:
  allow:
    - action: artifact.read
      resource: staging-artifacts
session:
  duration: bounded-by-approved-policy
owner: platform-team
~~~

The trust conditions and action/resource names above are **business descriptions**, not deployable AWS syntax. Implementation must use exact condition keys, ARNs, API names, source-side permission requirements, and session limits supported by AWS.

### 7.3. Use SDK credential providers instead of storing tokens manually

AWS SDKs typically provide a credential provider chain or runtime-specific provider; applications fetch and refresh role credentials through standard mechanisms. You should:

1. Attach the right role to the instance, task, function, pod, or pipeline.
2. Choose a provider/SDK that supports automatic refresh and proper expiration handling.
3. Never log the full credential object.
4. Avoid writing temporary credential files indefinitely onto disk or into CI artifacts.
5. Verify the actual principal and permissions of the service using appropriate tools, such as querying caller identity in a controlled environment.

**Manually calling STS on every request** is usually unnecessary and can cause load, API throttling, or synchronization bugs. Rely on controlled caching and refresh in supported SDKs.

### 7.4. Revoking AWS STS sessions

Removing assume-role permission typically affects **new assume calls**; previously issued sessions can remain valid. AWS provides governance mechanisms to restrict or revoke role sessions depending on scenario—such as applying conditions denying sessions issued before a cutoff timestamp—yet **never claim all STS credentials vanish immediately simply because a user was disabled at the IdP**.

For Leaver or incidents, inspect role trusts, permissions, issued sessions, related role sessions, and other access key paths; verify actual effectiveness after applying revocation controls.

## 8. Microsoft Azure and Entra: access tokens for workloads

In Azure, a workload can use a **managed identity** or **service principal** to request a **Microsoft Entra access token** for a specific resource. The target service accepts the token based on audience/issuer and service checks; **Azure RBAC** or resource-specific authorization determines permitted actions.

### 8.1. System-assigned and user-assigned managed identities

| Identity type | Lifecycle | JML implication |
| --- | --- | --- |
| **System-assigned managed identity** | Tied to one supported Azure resource | When the resource is deleted, the associated identity is typically deleted per service mechanics; still check dependent permissions and data |
| **User-assigned managed identity** | A standalone resource usable by multiple supported workloads | Deleting one workload does not delete this identity; review owners, RBAC assignments, and remaining links |
| **Service principal with federated credential** | Application or principal configured to accept proofs from an external issuer | When repository or origin changes, edit/delete federated credentials and review target roles |
| **Service principal with secret/certificate** | Uses a secret or certificate as identity proof | Issued tokens may be short-lived, yet source secrets still need rotation, expiry, storage, and revocation |

**Managed identities reduce manual secret management**, yet do not guarantee least privilege. A managed identity granted Owner at a broad scope still wields broad privileges once requests authenticate validly.

### 8.2. Access tokens carry specific audiences and lifetimes

An access token for Azure Resource Manager, Storage, or another service **cannot automatically be reused across every API**. Specify the matching resource/scope, handle expiration, and select the corresponding SDK credential provider.

Never assume a single fixed access token lifetime; lifetimes vary by token type, application, access conditions, and system support. Certain services and scenarios support **Continuous Access Evaluation (CAE)**, yet not all access tokens share identical instant revocation capabilities.

### 8.3. Federated identity credentials for CI/CD

Workloads outside Azure can present an OIDC token and use a **federated identity credential** to link to an Entra application/service principal or managed identity in supported scenarios. Constraints on issuer, subject, and audience must match the approved CI source.

After token exchange, the app can only operate on resources if **the target principal holds required role assignments or data permissions**. Broadly scoped assignments remain dangerous even when credentials are short-lived.

### 8.4. Revocation and reconciliation

When a workload retires or an employee changes roles, examine:

- Direct and inherited RBAC assignments.
- Managed identities still attached to other resources.
- Federated identity credentials continuing to trust old repositories/environments.
- Secrets/certificates attached to applications.
- Issued access tokens, refresh mechanisms, and revocation support per service type.

Deleting a Pod, function, or group membership alone does not prove **all cloud tokens or permissions** are gone.

## 9. Google Cloud: short-lived tokens and service account impersonation

Google Cloud provides mechanisms to issue temporary credentials for workloads:

1. **Runtime-attached service account:** Compute/GKE or supported services use metadata/credential providers to obtain tokens instead of storing static private keys.
2. **Service account impersonation:** An authorized source principal calls the **IAM Service Account Credentials API** to mint an access token or supported token for a target service account.
3. **Workload Identity Federation:** Tokens from external issuers are verified via a workload identity pool/provider and exchanged via **Security Token Service (STS)**; IAM access can go directly to the federated principal or via service account impersonation depending on design.

### 9.1. Token exchange does not grant arbitrary API access

Tokens from external OIDC issuers typically **prove the source workload**. STS or federation exchanges that proof for corresponding access. IAM still evaluates permissions on the project/resource, including bindings and applicable restrictions.

~~~yaml
# Design description, NOT directly usable Google Cloud config
workload:
  issuer: approved-ci
  subject: org/reporting/environment/staging
googleTarget:
  project: reporting-staging
  mode: service-account-impersonation
  serviceAccount: reporting-deployer@example-project.iam.gserviceaccount.com
permissions:
  - deploy-only-reporting-staging
session:
  shortLived: true
owner: reporting-platform
~~~

With impersonation, govern **both permissions of the impersonated principal** and **permissions allowing the source principal to impersonate**. If the target service account holds broad Owner/Editor rights, the source workload effectively gains broader indirect permissions than its direct grants suggest.

### 9.2. Access tokens and ID tokens serve different purposes

**OAuth access tokens** serve appropriate resources/APIs. **Service account ID tokens** generally prove identity to a specific audience—such as an HTTP service validating OIDC; never use them as access tokens on APIs expecting OAuth tokens.

Do not create or download **service account private keys** merely to mint time-limited tokens when the platform already supports impersonation, federation, or attached service accounts.

### 9.3. Leaver checks

During deprovisioning:

- Remove IAM bindings or impersonation rights no longer justified.
- Revoke/close federation providers/trusts within valid scope.
- Review service account keys, user-managed keys, and owners.
- Inspect surviving access tokens/sessions against lifetimes and practical mitigation options.
- Read back IAM permissions and verify operations are denied in safe test scenarios.

## 10. Kubernetes ServiceAccount tokens and cloud credentials

Kubernetes provides **ServiceAccounts** for workloads in Pods. Projected Kubernetes tokens are typically JWTs with an **audience and lifetime**, usable to authenticate to the Kubernetes API or as proof in a supported cloud workload identity federation mechanism.

A **Kubernetes ServiceAccount is not a Google Cloud IAM service account**, and Kubernetes **Role/ClusterRole** governs the Kubernetes API—it does not grant access to AWS S3, Azure Storage, or Google Cloud Storage.

### 10.1. How do Pods obtain cloud permissions?

Depending on platform:

- **Amazon EKS:** IRSA or EKS Pod Identity per supported mechanism, mapping the Pod/ServiceAccount identity to an AWS IAM role.
- **Azure AKS:** Microsoft Entra Workload ID uses projected service account tokens and federated credentials to obtain target principal access tokens.
- **Google Kubernetes Engine:** Workload Identity Federation for GKE associates workloads with appropriate Google Cloud principals/roles.

In every case, examine **Kubernetes identity, trust configuration, cloud principal, and IAM permissions**. A namespace or cluster granted broad cloud privileges creates lateral blast radius across Pods.

### 10.2. Projected tokens and audience

~~~yaml
# Partial Kubernetes Pod illustration; cloud providers require separate federation config
apiVersion: v1
kind: Pod
metadata:
  name: reporting-api
  namespace: reporting-dev
spec:
  serviceAccountName: reporting-api
  containers:
    - name: app
      image: registry.example.invalid/reporting-api:v1
      volumeMounts:
        - name: identity-token
          mountPath: /var/run/identity
          readOnly: true
  volumes:
    - name: identity-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 3600
              audience: cloud-token-exchange
~~~

This illustrates the **projected token mechanism**, not a complete cloud federation manifest. The chosen audience must match the token consumer and provider capabilities; `expirationSeconds` in the manifest is a requested duration whose actual lifetime may be bounded by Kubernetes and cluster settings.

### 10.3. Risks if a Pod is compromised

If code inside a Pod is exploited, an attacker can read tokens or temporary credentials accessible inside the Pod while valid. Therefore:

- Configure a dedicated ServiceAccount per workload.
- Restrict who can edit Pods, Deployments, ServiceAccounts, and admission controls.
- Protect metadata endpoints and node credential access paths.
- Minimize cloud and Kubernetes API permissions independently.
- Never write tokens into logs, crash dumps, CI artifacts, or images.
- Enforce short lifetimes, trust conditions, and proper network/runtime isolation.

## 11. CI/CD OIDC: avoiding long-lived access keys

Pipelines typically need permissions to deploy, publish artifacts, or read scan results. **OIDC federation** lets jobs obtain CI-issuer identity tokens and exchange them for temporary cloud credentials, curbing static key management.

### 11.1. Two-layer design

**Trust layer:** Only jobs with the right issuer, audience, repository, branch/tag, workflow, or environment are accepted. Claims must have issuer-guaranteed semantics and cloud-target validation support.

**Permissions layer:** Cloud roles may deploy only the exact application and environment. Never grant IAM administration or production secret reads if a job only pushes staging artifacts.

Example business policy:

~~~yaml
# Cloud-provider-neutral pseudocode
source:
  issuer: https://ci.example.invalid
  audience: cloud-sts
  subject:
    repository: example-org/learning-api
    environment: staging
destination:
  role: learning-staging-deployer
  account: staging-learning
  actions:
    - deploy-approved-release
    - read-approved-artifacts
session:
  maxDuration: according-to-security-policy
owner: learning-platform
~~~

### 11.2. Testing must include negative cases

| Scenario | Expected outcome |
| --- | --- |
| Token with matching issuer, subject, audience, unexpired | Can exchange for session if other conditions pass |
| Token from another repo in the same organization | Denied unless covered by approved trust |
| Token intended for a different audience | Denied |
| Expired token, invalid signature, or untrusted issuer | Denied |
| Right job receives role yet tries reading production secrets | Denied by permissions |
| Retired repository with newly minted token still appearing | Cannot exchange for cloud credentials after trust revocation |
| Session issued before trust change | Monitored and handled per revocation/TTL capabilities |

**Protecting repositories and workflows** is equally vital: anyone able to edit production pipelines can trigger jobs and wield the pipeline's role. Branch protection, reviews, and environment approvals must accompany trust policies.

## 12. Lifetimes, refresh, caching, and clocks

Temporary credentials must be used **before expiration** and refreshed safely. Do not pick TTLs arbitrarily: too long increases exposure, while too short risks service outages if runtimes lose contact with token issuers.

### 12.1. Distinct lifetimes

| Lifetime | Meaning | Key point |
| --- | --- | --- |
| **Source token TTL** | How long the CI/IdP identity token remains valid to present to the target | Expiration can block new exchanges |
| **Cloud credential TTL** | How long the target STS session or access token remains valid | May differ from source token TTL |
| **Refresh capability** | Whether the runtime can request a new token | Depends on principal status, trust, and source credentials |
| **Entitlement lifetime** | How long roles/bindings/trusts stay valid | May far exceed any single session |
| **Business approval expiry** | Date/time through which access is approved | JML must block new issuance and revoke entitlements upon expiry |

Access approved for one hour **is not automatically equivalent** to issuing a one-hour token: the role assignment may linger afterward without a removal workflow. Enforce both **entitlement expiry** and **session expiry**.

### 12.2. Safe refresh in applications

Logic pattern:

~~~text
credentialProvider = cloudSdk.providerForCurrentRuntime()

beforeEachRequest:
    credential = credentialProvider.currentValidCredential()
    if credential.nearExpiry:
        credentialProvider.refreshWithBackoffAndJitter()
    if noValidCredential:
        failClosedAndReport()
    else:
        sendSignedOrAuthorizedCloudRequest(credential)
~~~

This is pseudocode; many SDKs already build in caching/refresh so apps **do not manually invoke refresh on every request**. Core rules:

- Refresh proactively before expiry with an adequate buffer rather than waiting until expiry.
- Avoid thousands of instances refreshing simultaneously; use backoff/jitter or supported SDK providers.
- Respect protocol clock-skew tolerances and synchronize system clocks.
- Never fall back to a high-privilege static key if refresh fails.
- Never keep sending an expired token merely to "save" a request.
- Revoked IAM access must result in **denial of new credentials**, not infinite retries with invalid credentials.

### 12.3. Common failure modes

| Failure | Symptom | Handling |
| --- | --- | --- |
| Token expires mid-request | API returns auth error | Proper provider refresh, idempotent retry where safe |
| Runtime clock skew | Token judged not-yet-valid or already expired | Sync clocks; never weaken validation checks casually |
| Issuer/STS outage | Cannot mint new tokens | Use still-valid cache per policy, circuit breakers, alerts |
| Trust updated without claim update | Token exchange rejected | Align issuer/aud/sub and config versions |
| Wrong role permissions | Token issued yet resource API denies | Distinguish auth errors from authorization errors |
| Provider cache fails to refresh | App replays expired credential | Use supported SDK/provider or fix refresh loop |

## 13. Revocation: blocking new issuance and invalidating old sessions

**Revocation** is not identical across all providers. Separate **blocking the source from issuing new tokens**, **revoking entitlements**, and **handling already-issued credentials/sessions**.

~~~mermaid
flowchart TD
    E["Mover / Leaver / incident event"] --> S["Block or restrict source identity"]
    E --> G["Revoke groups, roles, bindings, trusts"]
    S --> N["Prevent new sign-in/exchange"]
    G --> N
    E --> P["Enumerate related sessions, keys, and access paths"]
    P --> D{"Provider supports suitable revocation?"}
    D -->|Yes| R["Revoke / deny / invalidate via supported mechanism"]
    D -->|Not immediately| T["Monitor TTL, reduce permissions, block usage where feasible"]
    R --> V["Readback and verify permissions"]
    T --> V
    N --> V
    V --> F{"Desired state reached?"}
    F -->|Yes| OK["VERIFIED + evidence"]
    F -->|No| X["EXCEPTION + owner + deadline"]
~~~

### 13.1. Four actions that cannot be collapsed into one

1. **Disable IdP account:** Usually blocks new authentications, yet does not ensure all cloud sessions immediately vanish.
2. **Remove role assignment / trust:** Reduces or blocks one grant path, yet alternate paths or old sessions require separate checks.
3. **Revoke key/token/session:** Possible only per credential type, provider, and supported API scope; know which tokens can be invalidated.
4. **Verify effective access:** Read back and/or test allowed/denied actions at the target with timestamped verification evidence.

### 13.2. Do not conflate self-contained JWTs with online status lookups

A JWT may be validated by a service via signature and expiration without querying session state at the IdP on every request. Thus, **deleting a user at the source does not necessarily make already-issued tokens rejected immediately by services**. Revocation mechanisms, introspection, CAE, or deny policies may narrow this window, though behavior must be verified per service/flow.

During incident response, know exactly **which access paths remain valid until when**, and whether additional blocks are enforced by target systems.

## 14. Joiner–Mover–Leaver for users

Temporary credentials connect directly to a person's permission lifecycle, yet a credential **is not the authoritative source** proving employment status. HRIS or an authorized source determines eligibility.

| Phase | Event | Actions | Verification criteria |
| --- | --- | --- | --- |
| **Joiner** | Verified employee/partner with approved access | Create/link IdP; assign scoped groups/roles; enable SSO/MFA; configure short-lived sessions | Receives exact permissions; out-of-scope actions denied |
| **Mover** | Change of title, team, project, account, or contract term | Recompute desired entitlements; revoke old permissions; update role mappings; check sessions | No permissions from old role remain outside approved exceptions |
| **Leaver** | Offboarding, contract end, or emergency lock | Disable IdP; remove grants/keys; revoke sessions as supported; review cloud-local accounts | No unintended access paths remain, with evidence |

### 14.1. Joiner: authorized users must be verified identities

Suppose employee **Quan**, source ID **EMP-6208**, joins the SRE team. HRIS emits a Joiner event; the IdP attaches a stable subject and MFA policy. IGA assigns a production log-reader group without IAM-modification rights.

Quan signs in via SSO and receives a time-limited cloud session. Grants must record **person ID, issuer/subject, cloud principal/role, account scope, approving owner, expiration, and verification outcome**. Never correlate accounts solely via mutable/reusable email addresses.

### 14.2. Mover: short TTLs do not revoke old roles

Quan transfers to Analytics. If the old SRE group persists, the current session soon expires yet Quan can **sign in again and receive another SRE session**. Therefore:

1. Receive the Mover event with effective timestamp.
2. Compute desired access for the new team.
3. Remove invalid SRE role assignments/groups/bindings.
4. Check direct grants, trusts, local accounts, and previously issued sessions.
5. Record outcomes per target cloud; mark complete only once verified.

### 14.3. Leaver: lock source, revoke targets, inspect sessions

When Quan leaves, disabling the IdP is step one. IAM lifecycle must reconcile every cloud account/subscription/project and revoke Quan's roles, keys, guest/local accounts, API tokens, or impersonation rights. If an issued session cannot be revoked immediately, record an exception with an owner, expiration time, or additional blocks.

**Do not delete a role shared by 40 employees** just because Quan departed; remove Quan's specific assignments or access. Shared role definitions are managed in their own lifecycle.

## 15. Joiner–Mover–Leaver for workloads and service accounts

Workloads lack HRIS; authoritative sources include **service catalogs, CMDBs, IaC repositories, CI/CD registries, or integration management systems**. Each workload needs a stable ID, primary/backup owners, and runtime metadata.

### 15.1. Joiner: provisioning proper permissions for applications

A new workload needs:

- Workload ID, application, owner, and active status.
- Trusted runtime identity and issuer/metadata source.
- Specific roles/trusts for dev/staging/production.
- Minimal action and resource permission scope.
- Short-lived credential retrieval and safe refresh schedule.
- Session-issuance/API usage logging, periodic reviews, and retirement mechanics.

Example workflow metadata:

~~~yaml
# Governance data, not a cloud policy
workloadId: learning-reporting-staging
owner: learning-platform
runtime: ci-pipeline
identitySource: approved-oidc-issuer
repository: org/learning-reporting
environment: staging
cloudTarget: reporting-staging
role: staging-artifact-reader
staticKeyAllowed: false
credentialLifetime: short
reviewCadence: quarterly
state: active
~~~

### 15.2. Mover: changing origin, environment, or owner

When a pipeline switches repositories or promotes from staging to production, **update subject/issuer/trust and target permissions**. Adding production access while leaving an overly broad staging trust or old-account grants creates residual access.

If a dual-environment transition window exists, exceptions must specify owner, scope, and expiration. After migration, read back targets and revoke invalid grants.

### 15.3. Leaver: retiring workloads

When a service or job stops:

1. Verify no required dependencies remain or all are handed over.
2. Delete invalid trusts/federated credentials and roles/bindings.
3. Disable/delete dedicated identities where appropriate; handle static keys, tokens, and secrets.
4. Inspect already-issued temporary credentials per revocation/expiry capabilities.
5. Reconcile all target accounts/projects/resources and save outcomes.

**Deleting a Kubernetes Pod or archiving a repository does not automatically delete cloud roles, service accounts, or user-assigned managed identities.** Those objects have separate lifecycles requiring explicit checks.

### 15.4. When a workload owner leaves the company

If the developer leaves while the app keeps running, transfer ownership to an authorized team; ensure the workload uses a dedicated identity and protected credentials. If the pipeline ever relied on personal secrets, revoke/rotate them; never keep an application running on a former employee's credentials.

## 16. Least privilege, RBAC/ABAC, and time-bound access

Temporary credentials shrink **usage duration**, not **permission scope**. IAM must restrict:

| Dimension | Appropriate example | Inappropriate example |
| --- | --- | --- |
| **Action** | Read report objects only | Full IAM and Storage admin |
| **Resource** | One bucket or one specific service | Every resource across the organization |
| **Environment** | Staging only | Production access held by an experimental job |
| **Principal** | One approved workload ID | Any repository sharing the CI issuer |
| **Time** | Short-lived credentials, time-bound elevation | Static access key with no expiry |
| **Context** | Trust via governed claims, audience, and attributes | Trusting tags/claims editable by the principal itself |

**RBAC** grants permissions by role; **ABAC** uses principal, resource, and context attributes when supported. Bounding sessions/credentials never replaces governing groups and roles after Mover.

### 16.1. JIT privileged access vs temporary credentials

**Just-in-time (JIT) privileged access** is the decision to **grant sensitive permissions within an approved window**. A temporary credential is the mechanism **carrying issued access with an expiration**. Both can be combined:

~~~text
12:00  On-call engineer requests intervention access for production service
12:02  Owner approves JIT for a 30-minute window
12:03  IAM opens narrow role/assignment; user obtains session
12:30  Workflow terminates elevated entitlement per approval
12:31  Reconcile assignments and sessions; apply revocation where supported
12:35  Store VERIFIED outcome or EXCEPTION with owner
~~~

**Ending a JIT window does not guarantee already-issued sessions expire instantly.** Know credential TTLs, revocation mechanics, and how to verify effective permissions.

### 16.2. Indirect privilege escalation paths

A workload holding a token for a log-reader role that also permits **editing trust policies**, **impersonating strong service accounts**, **reading admin key secrets**, or **editing production deployment pipelines** effectively wields far greater power than its role label implies. Access reviews must inspect these paths.

## 17. When credentials leak: incident response

A leaked short-lived token can still be abused while valid. When credentials surface in logs, repositories, images, tickets, or unauthorized places:

1. **Identify credential type and source principal:** STS session, OAuth access token, service account key, or signed URL/SAS?
2. **Determine scope and expiration:** Resources, roles, audience, special permissions, and token-reissuance paths.
3. **Block re-issuance:** Lock/contain compromised source, narrow trusts, or disable applicable access per scenario.
4. **Revoke or reduce permissions:** Invoke provider-supported API/session revocation; if a static key, disable/rotate; if a bearer capability, handle via signing keys and resource rules.
5. **Preserve evidence:** Usage logs, role assumptions, token exchanges, and cloud API activity in the relevant window.
6. **Verify no paths remain:** Read back policies/bindings/trusts, check permissions, and monitor live sessions.
7. **Fix root cause:** Remove raw token logging, harden CI, secure namespaces/repositories, and eliminate unneeded static credentials.

Never paste leaked credentials into incident tickets. Provide only **identifying metadata** and handle compromised secrets under secure procedures.

### 17.1. Response table by credential type

| Compromised type | Priority actions |
| --- | --- |
| AWS STS session credential | Identify role/session, block continued use via supported mechanisms, review permissions and API logs |
| Azure access token | Identify principal/audience/resource, use supported revocation or permission reduction; monitor TTL |
| Google Cloud access token | Constrain IAM/impersonation, handle token per platform capabilities, inspect logs |
| CI OIDC source token | Identify repository/job/issuer, tighten trust, and block new exchanges |
| Refresh token | Revoke sessions/refresh capability at issuer if supported; check newly issued tokens |
| Static access key/client secret | Disable/rotate immediately per policy; replace credential mechanism |
| Signed URL/SAS | Inspect signing type, key/policy, and supported invalidation or expiration options |

## 18. Common anti-patterns

| Anti-pattern | Why it is risky | Fix |
| --- | --- | --- |
| Storing long-lived access keys in CI when OIDC is supported | Keys can linger after pipeline deletion | Use federation/managed identities |
| Letting an entire CI org assume the same role | Unapproved repos can obtain credentials | Constrain issuer, audience, subject, environment |
| Short-lived tokens paired with Administrator roles | Massive damage remains possible within a short TTL | Narrow roles, actions, and scopes |
| Inspecting only expiration fields | Ignores refresh rights and token re-issuance | Control source identity, trust, and entitlements |
| Logging raw credentials for debugging | Logs turn into a secret store | Log only metadata and correlation IDs |
| Reading JWT payloads without verifying signatures | Accepts forged claims | Validate issuer, signature, audience, expiry |
| Using OIDC ID tokens instead of API access tokens | Wrong purpose, audience, and auth model | Use the exact token type required by the resource server |
| Falling back to a high-privilege static key when SDK fails | An auth error turns into a security bypass | Fail closed, use standard providers, and alert |
| Disabling IdP and marking Leaver done | Old roles/keys/sessions can persist | Reconcile target clouds and address credentials |
| Deleting Pod while leaving managed identity behind | IAM grants persist | Deprovision identity, role bindings, and trusts |
| Treating token expiry as sufficient for Mover | Old entitlements stay, allowing re-login | Revoke old role entitlements |
| Confusing source tokens with target credentials | Revokes in the wrong place, missing cloud sessions | Track both TTLs and exchange paths |
| Assuming a 200 from revoke API means finished | Permissions may remain via other grants | Read back and verify effective access |
| Sharing one service account across all workloads | Cannot isolate or revoke per service | Create per-workload principals and scoped permissions |
| Assuming short-lived means unstealable | Bearer tokens still work while unexpired | Harden runtime, least privilege, trust, and monitoring |

## 19. Reconciliation and verifying residual access

To reduce **residual access**, the system must compare:

- **Desired access:** Approved permissions given human/workload status, duties, resources, and duration.
- **Assigned access:** Configured groups, roles, bindings, trusts, impersonations, keys, and grants.
- **Effective access:** Operations IAM actually allows after boundaries, conditions, and live sessions.

### 19.1. Reconciliation workflow pseudocode

~~~text
event = getAuthorizedLifecycleEvent(identityOrWorkloadId)
targets = discoverAllCloudTargets(identityOrWorkloadId)

for target in targets:
    desired = approvedEntitlements(identityOrWorkloadId, target)
    assigned = enumerateRolesGroupsBindingsTrustAndKeys(target)
    stale = compareNormalizedGrants(assigned, desired)

    for grant in stale:
        revokeGrantWithAudit(grant)

    sessions = discoverRelevantSessionsWhenSupported(target)
    handleRevocationOrExpiry(sessions)

    verification = assessEffectiveAccessUsingSupportedMethods(target)
    if verification.meetsDesiredState:
        recordVerified(event, target)
    else:
        recordExceptionWithOwnerAndDeadline(event, target, verification)
~~~

This is **business pseudocode**. Not every cloud provider exposes APIs listing all live sessions; combine logs, TTLs, restrictive policies, permission simulation, or authorized checks based on actual platform support. Role comparison must normalize **principal, role, scope, conditions, source, and duration**, rather than comparing role names superficially.

### 19.2. Statuses must accurately reflect evidence

~~~text
REQUESTED   Permission grant/change/revocation requested
APPROVED    Decision approved
APPLIED     Operation on target cloud returned success
VERIFIED    Desired permission state verified
FAILED      Operation or verification failed
EXCEPTION   Unhandled access path remains, with owner and deadline
~~~

**APPLIED is not VERIFIED.** If an unexpired credential cannot be revoked immediately, record the residual exposure and accountable owner; never claim Leaver terminated every session.

## 20. End-to-end scenario: one employee and one pipeline

A company deploys **Learning Analytics** across three environments. Employee Quan (ID **EMP-6208**) is an operations engineer, while pipeline **learning-analytics-deployer** is a workload owned by the Platform team.

### 20.1. Quan's Joiner

Quan signs in via IdP/SSO and MFA to obtain a log-reading role in dev. The cloud session has a bounded lifetime. Verification confirms dev log reads succeed while production IAM edits are denied. Audits record employee ID, role version, and permission reconciliation outcomes.

### 20.2. Quan's Mover

Quan transfers to the Data team. Dev log-reading access is no longer needed, yet a direct role assignment remains in the cloud. When the current token expires, Quan can still sign in again and receive permissions from that assignment. JML must remove the direct grant and verify rather than waiting for TTL expiry.

### 20.3. Quan's Leaver

The IdP disables the user at offboarding time; the system revokes roles and checks cloud-local keys and active sessions. If one session cannot be revoked immediately, the event remains in **EXCEPTION** with an owner until verification criteria are met.

### 20.4. Pipeline's Joiner

The pipeline uses an OIDC token from the exact repository and staging environment to exchange for temporary cloud credentials permitted only to deploy the staging service. Platform owners govern role and trust lifecycles; Quan's personal access keys are never used.

### 20.5. Pipeline's Leaver

When the pipeline retires, trusts and role bindings are revoked. An old job holding an unexpired identity token cannot exchange for a new cloud session once the trust relationship is properly blocked. Previously issued cloud credentials are handled per TTL/revocation mechanics with recorded evidence.

### 20.6. Example audit record

~~~json
{
  "eventId": "JML-LEAVER-6208",
  "identityId": "EMP-6208",
  "eventType": "leaver",
  "source": "HRIS",
  "cloudTarget": "learning-dev",
  "operation": "revoke-role-assignment-and-sessions",
  "changeApplied": true,
  "effectiveAccessVerified": false,
  "status": "verification_pending",
  "occurredAt": "2026-11-23T07:00:00Z"
}
~~~

**verification_pending** states only that changes were applied while the final state remains unproven. Only once no unauthorized access paths remain within verification scope does the system record **VERIFIED** with readback evidence.

## 21. Monitoring and operational metrics

### 21.1. Logs and evidence to collect

| Data | Reason |
| --- | --- |
| Source identity and JML events | Know the authoritative source and change timing |
| Issuer, subject, audience, trust reference | Trace why credentials were issued |
| Target principal/role/scope | Know where permissions are exercised |
| Credential issuance metadata and expiration | Track validity windows without exposing secrets |
| Role assumption/token exchange events | Identify sessions issued from which sources |
| Cloud API access/audit events | Determine which actions were performed |
| IAM grant/trust/key changes | Inspect permissions granted, revoked, or modified |
| Approvals, owners, and change tickets | Link technical changes to business rationale |
| Readbacks, verifications, and exceptions | Separate requests, applies, and actual outcomes |

Never store raw bearer tokens, private keys, refresh tokens, or session secrets in logging systems. For correlation, use provider-supported session/token identifiers and appropriate secure storage.

### 21.2. Metrics to monitor

| Metric | Meaning |
| --- | --- |
| **Percentage of workloads using short-lived credentials** | Progress eliminating static keys |
| **Ownerless long-lived keys count** | Detects orphan credentials |
| **P95 revocation time after Leaver** | From event effective time until permissions are VERIFIED |
| **Active sessions/credentials after deprovisioning** | Measures residual access and revocation limits |
| **Percentage of JML events with readbacks** | Measures completion evidence quality |
| **Trusts with overly broad audience/subject** | Identifies unauthorized credential re-issuance paths |
| **Privileged workload sessions count** | Prioritizes monitoring elevated production roles |
| **Refresh failure rate** | Detects authentication outage risks |
| **Anomalous credential usage count** | Detects abuse or key leaks |
| **Percentage of service identities with owner and review cadence** | Governs non-human identity lifecycles |

Segment metrics by **provider, environment, principal type, permission sensitivity, and workload/human**. A credential with production IAM admin rights requires tighter alert and response thresholds than a restricted sandbox reader.

## 22. Temporary cloud credential implementation checklist

1. **Source identity:** Know which person/workload is requesting and the authoritative source.
2. **Standard authentication:** Use IdP/SSO with MFA for humans; suitable managed identities/federation for workloads.
3. **Narrow trust:** Verify issuer, signature, audience, subject, token lifetime, and provider-supported claims.
4. **Right token:** Distinguish ID tokens, access tokens, SAML assertions, STS credentials, refresh tokens, and delegated URLs.
5. **Right target principal:** Map sources to approved roles, service accounts, or identities.
6. **Least privilege:** RBAC/ABAC and IAM constrain actions/resources/scope; inspect escalation paths.
7. **Sound lifetimes:** Design session TTLs and entitlement expirations separately with risk justification.
8. **Safe refresh:** Use standard SDK/credential providers and sensible caching; never fall back to admin keys.
9. **No secret leaks:** Never commit, log, share tokens, or store in CI artifacts.
10. **Workload owners:** Every service account, pipeline, Pod, or managed identity has an accountable person/team.
11. **Complete JML:** Joiner grants right permissions, Mover revokes old access, Leaver blocks re-issuance and handles live credentials.
12. **Understood revocation:** Document each provider's actual revocation capabilities and TTL-wait limits.
13. **Mandatory readbacks:** Reconcile roles, trusts, keys, sessions, and effective access before marking VERIFIED.
14. **Negative testing:** Reject wrong issuer/audience/sub tokens, expired credentials, and out-of-scope actions.
15. **Auditing:** Log source, time, permissions, owner, approvals, outcomes, and exceptions without leaking secrets.
16. **Incident response:** Maintain playbooks for leaked credentials, compromised issuers, or STS issuance outages.

## 23. Self-check exercises

### Exercise 1. Does token expiration replace permission revocation?

**Scenario:** An engineer moves from SRE to Analytics with only 10 minutes left on their cloud session. An administrator suggests just waiting for the credential to expire.

**Answer:** Insufficient. If SRE role assignments/groups/trusts remain valid, they can obtain fresh sessions. Revoke old entitlements, check alternate grant paths, and address current sessions per provider mechanics.

### Exercise 2. Valid OIDC token rejected by STS

**Scenario:** A CI job presents a validly signed token whose audience differs from the federation target's expected audience.

**Answer:** Rejection is correct. A validly signed token still fails target matching; validate issuer, audience, subject, and applicable conditions.

### Exercise 3. Azure managed identity already holds a token

**Scenario:** An Azure workload obtained an access token yet still cannot read a blob.

**Answer:** The token proves identity/authorization for a matching audience, while the resource evaluates role assignments and data permissions. Check scope, data-plane role, propagation status, and conditions; never grant subscription-wide Owner.

### Exercise 4. GCP service account impersonation

**Scenario:** A pipeline only holds a direct log-reader binding yet can impersonate a service account holding project Editor.

**Answer:** The pipeline has a broader indirect access path. Review impersonation rights and the target service account's permissions rather than checking only direct bindings on the source principal.

### Exercise 5. Pod deleted while credential remains live

**Scenario:** A Pod is deleted at 14:00, while a previously issued temporary token remains valid until 14:30.

**Answer:** Deleting the Pod does not guarantee immediate cloud token invalidation. Check token and actual revocation mechanics, revoke trusts/bindings to prevent new issuance, monitor remaining TTL, and verify permissions.

### Exercise 6. How do refresh tokens differ from access tokens?

**Scenario:** An application claims it only uses one-hour access tokens, yet stores unrevoked multi-day refresh tokens.

**Answer:** Refresh tokens can mint fresh access tokens, extending effective access duration well beyond one hour. Protect and govern refresh token lifecycles separately, with revocation upon user Leaver or incidents.

## 24. Summary

**Temporary cloud credentials** are essential for accessing AWS, Azure, and Google Cloud without embedding long-lived secrets across every application. AWS uses STS role sessions and temporary credentials; Azure commonly uses Entra access tokens via managed identities or federation; Google Cloud uses access tokens, workload federation, and service account impersonation per configuration. Kubernetes and CI/CD supply identity evidence trusted by cloud platforms when conditions hold.

To provide genuine security value, temporary credentials must be paired with **trusted identities and trusts, RBAC/ABAC least privilege, safe lifetimes and refresh, monitoring, and verifiable revocation**. Within the **Joiner–Mover–Leaver** lifecycle, govern entitlements, credential issuance, and issued sessions separately. Only once invalid roles, bindings, trusts, keys, and sessions are handled at the right target clouds, **residual access is verified**, and audit evidence exists is the JML event complete from an access control perspective.
