# Workload Identity in Service Identity and IAM Identity Lifecycle Management

## 1. What is workload identity?

**Workload identity** is an identity issued to **an executing software entity performing a task**: an application, microservice, container, pod, batch job, serverless function, CI/CD pipeline, or automated agent. This identity allows systems to answer **"which workload is calling the resource?"** and decide how that workload is **authenticated, authorized, audited, and revoked**.

For example, the **`payments-api`** service needs to read its own secret and publish messages to the **`payment-events`** queue. A sound design enables instances of `payments-api` to prove their workload identity and receive short-lived credentials for **the exact API, queue, and scope**. There is no need to store an employee's password inside containers or share a `cloud-admin` key across every service.

Within the **`SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`** module, workload identity is a form of **non-human identity (NHI)** governed within the IAM lifecycle. The module focuses on **Joiner–Mover–Leaver (JML)**—from verification, account creation, and provisioning to review and revocation when roles or relationships change—connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and limiting **residual access**. For workloads, an application's technical lifecycle differs from an employment contract, yet **the relationship between the workload, its owner, and its granted permissions** must still be governed.

### Learning objectives

After this lesson, readers can:

1. Explain **workload identity** and distinguish it from service accounts, API keys, OAuth clients, human accounts, and device identities.
2. Describe the **chain of trust** by which a workload receives temporary credentials and calls target systems.
3. Understand **attestation, federation, Security Token Service (STS), issuer–subject–audience, mTLS**, and short-lived credentials.
4. Compare representative mechanisms such as **OIDC workload federation**, **Kubernetes ServiceAccount tokens**, and **SPIFFE/SPIRE** at a conceptual level.
5. Design permissions using **least privilege, action–resource–context, RBAC/ABAC/PBAC**, and tenant scoping.
6. Manage **workload lifecycle**, rotation, revocation, residual credentials/sessions, and out-of-order events.
7. Handle the impact of **human owner Joiner–Mover–Leaver** without mistakenly deleting production workloads.
8. Design **auditing, reconciliation, tests, and incident response** for machine identities.

## 2. Why do workloads need separate identities?

In distributed systems, workloads communicate continuously:

- Microservices calling internal APIs.
- Pods accessing secret managers or databases.
- CI/CD pipelines fetching artifacts and deploying.
- Batch jobs processing scheduled data.
- Serverless functions emitting events.
- Monitoring agents reading metrics or logs.
- IAM/SCIM connectors syncing users and groups.

If all of them use **one shared password or one long-lived access key**, systems cannot tell who is calling, cannot narrow scope, and cannot revoke access easily when a single service is compromised.

### Example of a poor design

~~~text
payments-api, reports-job, deployment-runner
        |
        +-- All share SECRET_GLOBAL_ADMIN
        |
        +-- Access every bucket, queue, and database
~~~

When the key leaks from `reports-job`, an attacker can exercise permissions belonging to other services. Audit entries may all show the same **`global-admin`** name.

### Design with separated identities

~~~text
payments-api    -> identity/payments-api    -> queue/payment-events:publish
reports-job     -> identity/reports-job     -> bucket/reports-approved:read
deployment-job  -> identity/deployment-job  -> app/payments:deploy
~~~

Permission paths must be enforced by the resource server or platform IAM; merely renaming accounts while still granting `global-admin` does not improve least privilege.

**The goal is to separate identifiers, reduce privileges, and shorten credential lifetimes**, while maintaining traceability per workload and instance when needed.

## 3. Distinguishing workload identity, service account, and credential

| Concept | Role | Example | Misconception to avoid |
|---|---|---|---|
| **Workload** | Running software performing a task | `payments-api` pod, serverless function | A workload is always a fixed VM |
| **Workload identity** | Verified and trusted machine identity | `service:payments-api` in a trust domain | It is itself a password |
| **Service account** | Technical account bound to a service; scope depends on platform | Kubernetes `ServiceAccount`, SaaS technical user | Accounts always carry static credentials |
| **OAuth client** | Application registered with an authorization server | `client_id=reports-batch` | Public `client_id` is authentication proof |
| **Credential** | Evidence a workload can use to authenticate | JWT, certificate, short-lived token | Credential always proves perpetual permission |
| **Access token** | Credential for a resource server/API | Token with audience and scope | Can be sent to any arbitrary API |
| **Cloud role / permission** | Permissions enforced on resources | `object.read` for bucket A | The role itself is the workload identity |
| **Device identity** | Identity of physical hardware/device | POS terminal, gateway | Equivalent to container identity |
| **Human identity** | Identity of a person and HR relationship | `person-2046` | Can substitute for bots without hurting audit |

**A service account is one implementation of a technical identity**, whereas **workload identity** emphasizes binding authentication to the executing workload and **trusted evidence**. A Kubernetes `ServiceAccount` can serve as the basis for workload identity, though not every service account includes attestation and short-lived tokens.

### Identity differs from account and principal

A logical workload like **`payments-api`** can have multiple **instances/pods**. They may belong to one **service identity** allowed to read configuration, while needing to distinguish instance, environment, or tenant when policy/risk demands. A principal is the entity evaluated by a policy engine; it may represent a logical workload, a service account, or an attested session.

## 4. Workload types and trust boundaries

| Workload type | Environment | Available identity evidence | Risks to evaluate |
|---|---|---|---|
| **Microservice container** | Kubernetes or container platform | `ServiceAccount` token, SPIFFE SVID, runtime attestation | Spoofed pod, token read access, broad RBAC |
| **VM application** | Virtual machine/cloud | Instance identity, metadata credential, certificate | Metadata abuse, credential reuse |
| **Serverless function** | FaaS | Platform execution identity/role | Shared permissions across functions |
| **CI/CD job** | Runner/pipeline | OIDC job assertion, workload federation | Untrusted fork/PR, overly broad claims |
| **Batch/cron** | Scheduler | Workload identity bound to job/runtime | Secrets in scripts or logs |
| **Edge/IoT gateway** | Device outside datacenter | Hardware-backed key, device enrollment | Lost device, cloned key |
| **SaaS integration** | Third party | OAuth client credentials, certificate, vendor token | Overly broad scope, hard to revoke |
| **Monitoring/backup agent** | Host/cluster | Agent identity/managed identity | Permission to read sensitive data and backups |

### Do not trust automatically just because a workload is on an internal network

**Internal IPs, namespaces, container labels, or hostnames are not strong authentication evidence by default.** An attacker inside a cluster can spoof network info, steal tokens, or exploit misconfigurations. Workload identity must be anchored to **evidence that cannot simply be self-asserted** and verified by the policy engine/resource server.

### Critical trust boundaries

- Between **CI/CD runners and cloud production**.
- Between **Kubernetes namespace A and namespace B**.
- Between **tenant A and tenant B**.
- Between **a service mesh and non-mesh applications**.
- Between **production and staging/development**.
- Between **a workload identity provider and target authorization systems**.

Identities sharing the same name in two environments must not automatically be treated as the same authorized principal.

## 5. The workload identity chain of trust

A general model:

~~~mermaid
flowchart LR
    W[Workload instance] --> EV[Platform evidence / attestation]
    EV --> ISS[Issuer / Workload identity provider]
    ISS --> ASS[Short-lived assertion]
    ASS --> STS[STS or token exchange]
    STS --> CRED[Credential for target resource]
    CRED --> API[Resource Server / API]
    API --> POL[Authorization: action, resource, context]
    POL --> AUD[Audit and reconciliation]
    OWNER[Workload registry + owner + JML] --> POL
    OWNER --> ISS
~~~

A specific flow may omit steps: a platform might issue credentials directly without token exchange, or a service mesh might use **X.509-SVID/mTLS** without an OAuth access token on every request.

### Four questions to verify the chain of trust

1. **Who issues the identity evidence?** Is the issuer configured as trusted?
2. **Which workload is the evidence bound to?** Does the subject adequately distinguish namespace, app, environment, and runtime source?
3. **How does the target resource validate the evidence?** Signature/certificate chain, audience, issuer, expiry, revocation, and trust policy.
4. **What is the workload allowed to do?** Are resource/action scopes, policies, and lifecycle state enforced?

**Authenticating a workload does not mean it holds every permission**. An STS or Identity Provider may issue a valid credential, yet authorization must still constrain access by grant and resource.

## 6. Workload attestation and registration

**Workload attestation** is the process where a trusted component inspects **attributes of the running process or execution environment** before confirming its identity. Depending on the platform, it may rely on:

- Kubernetes `ServiceAccount` and pod details from the control plane.
- Node identity, namespace, pod UID, and runtime metadata.
- VM instance identity and platform-signed metadata.
- CI/CD job identity bound to repository, workflow, ref, or environment.
- TEE/hardware attestation when supported.
- Service, deployment, and workload owner registration rules in the registry.

### Crucial distinctions

**Attestation does not guarantee the code has no vulnerabilities.** A genuine pod deployed from a legitimate environment can still run a poisoned image, suffer process compromise, or use dangerous packages.

**Attestation must not rely solely on self-reported environment variables.** If a workload can set **`isProduction=true`** and the issuer trusts it, an attacker can self-escalate.

### Workload registry

A governance registry should contain:

~~~json
{
  "workloadId": "service:payments-api",
  "ownerTeamId": "payments-platform",
  "environment": "production",
  "namespace": "payments",
  "runtimePlatform": "kubernetes",
  "serviceAccount": "payments-api",
  "trustDomain": "prod.example.org",
  "purpose": "Process payment requests",
  "status": "ACTIVE",
  "approvedResourceScopes": [
    "queue:payment-events:publish",
    "secret:payments-api-config:read"
  ],
  "reviewDueAt": "2027-02-01T00:00:00Z"
}
~~~

This is an **illustrative internal schema**, not a mandatory SPIFFE, Kubernetes, or SCIM API. **The registry is the governance record**, whereas proving the workload is genuinely executing the right deployment must be performed by trusted platform mechanisms.

## 7. Subject, issuer, audience, and critical claims

In OIDC or JWT-based workload federation, understand these common fields:

| Field | Meaning | Essential check |
|---|---|---|
| **iss** | Entity issuing the assertion/token | Exact issuer permitted by trust policy |
| **sub** | Subject identifier within the issuer's namespace | Matches authorized workload/repository/`ServiceAccount` |
| **aud** | Intended recipient of the token | Only the designated target STS/API |
| **exp** | Expiration timestamp | Not expired per trusted clock |
| **nbf / iat** | Not-before / issued-at timestamps | Prevent future-dated/stale tokens per policy |
| **jti** | Token identifier when provided by issuer | Can support replay detection if appropriate state exists |
| **kid** | Key used to sign the token | Select the right key from trusted JWKS |
| **repository / workflow / ref** | Pipeline issuer-specific claims | Validate format and guaranteed provenance |
| **namespace / service account** | Environment-specific claims | Bind to exact cluster/issuer and workload |

**Not every token contains all the claims above.** Claim structure and guarantees depend on the issuer. Never rely on an unattested field such as client-supplied **`repository_name`** to grant production permissions.

### Illustrative assertion payload example

~~~json
{
  "iss": "https://issuer.ci.example.org",
  "sub": "repo:example/payments:environment:production",
  "aud": "sts.production.example.org",
  "iat": 1795395600,
  "nbf": 1795395600,
  "exp": 1795396200,
  "repository": "example/payments",
  "environment": "production",
  "workflow": "deploy-payments"
}
~~~

Unix timestamps are **hypothetical values**. This payload is **not a signed JWT** and does not prove any real deployment; resource servers must trust claims only after validating the full token and trust configuration.

### Subject must be narrow enough

A trust policy permitting **every repository in an organization** may be too broad for a production deployment role. Policies should match exact **issuer, subject, and workflow/environment/ref conditions** according to provider capabilities.

## 8. OIDC workload identity federation: eliminating long-lived cloud keys

**Workload identity federation** allows a workload to obtain an assertion from a **trusted identity provider** and exchange it for short-lived credentials accepted by the target resource.

### General flow

~~~mermaid
sequenceDiagram
    participant JOB as CI Job / Workload
    participant ISS as OIDC Issuer
    participant STS as STS / Cloud Token Service
    participant API as Target API
    JOB->>ISS: Request assertion for defined audience
    ISS-->>JOB: Assertion with issuer, subject, audience, expiry
    JOB->>STS: Present assertion / federation request
    STS->>STS: Verify signature, issuer, aud, sub, trust policy
    STS-->>JOB: Scoped time-limited credential
    JOB->>API: Call action using target credential
    API->>API: Check audience, scope, role, and resource
    API-->>JOB: Result / Deny
~~~

### Benefits

- Reduces the need to store **long-lived client secrets/cloud access keys** in pipelines.
- Issues credentials per **job/instance and lifetime**.
- Can bind **repository, branch/tag/environment, audience, and workflow**.
- Governs access via **trust policy + resource policy**.
- Revoking trust for a source blocks **minting new credentials**.

### Critical limitations

- Credentials issued prior to trust revocation may **remain valid until expiry**, depending on provider and API.
- If a trust policy has overly broad wildcards, unwanted workloads can still exchange credentials.
- An assertion leaked within its validity window risks reuse if adequate replay/binding controls are absent.
- A legitimate job with compromised code can still abuse permissions within its grant scope.
- Some clouds or SaaS apps lack suitable federation support; alternative credentials and controls are needed.

**Federation reduces dependence on long-lived secrets; it does not eliminate authorization, supply-chain security, or revocation operations.**

## 9. STS, token exchange, and target credentials

A **Security Token Service (STS)** validates evidence from one trust domain and issues credentials per policy for another trust domain/resource. In OAuth architectures, **token exchange** may involve standardized mechanisms like OAuth 2.0 Token Exchange; in cloud platforms, federation workflows and APIs follow **platform-specific contracts**.

Credential issuance decisions should rely on:

~~~text
permitCredentialIssuance if
    assertion.signatureValid
    and assertion.issuer in trustedIssuers
    and assertion.audience == configuredSTS
    and assertion.subject matches approvedWorkloadBinding
    and assertion.isWithinValidityWindow
    and workloadRegistry.status == ACTIVE
    and requestedTargetRole is approvedForWorkload
    and requestedScope doesNotExceedApprovedScope
else deny
~~~

This is **pseudocode**, not standard cloud IAM syntax.

### Three distinct permissions to separate

1. **Permission to obtain an assertion:** workload is issued evidence by the issuer.
2. **Permission to exchange the assertion:** STS allows that subject/issuer to receive target credentials.
3. **Permission to access resources:** target credentials permit only configured actions/resources.

A flaw at layer 2 can issue credentials to the wrong workload. A flaw at layer 3 can allow valid credentials overly broad access. **All three require independent policies and auditing**.

## 10. OAuth 2.0 client credentials and workload identity

A service can use the **OAuth 2.0 Client Credentials Grant** to request an access token when acting autonomously rather than on behalf of a specific user. In this design:

- **`client_id`** identifies the OAuth client in the authorization server.
- The client needs an **appropriate authentication method or proof**, such as a secret, private-key JWT, mTLS, or federation mechanism depending on the system.
- The authorization server issues an **access token** per scope/audience and policy.
- The resource server verifies the token and **resource/action authorization**.

~~~mermaid
sequenceDiagram
    participant S as Service A
    participant AS as Authorization Server
    participant RS as Resource Server B
    S->>AS: Client authentication + token request
    AS->>AS: Verify workload/client and policy
    AS-->>S: Scoped access token
    S->>RS: API request + access token
    RS->>RS: Validate token + authorization
    RS-->>S: Permit/Deny + response
~~~

### Client credentials are not a delegated human identity

A token issued to a **workload** does not prove "Lan approved the payment." If an API requires **human accountability** and dynamic SoD, the application must verify the **human actor and proper authority/approval**, rather than treating a broad client token as permission to bypass human checks.

### Do not confuse ID tokens and access tokens

An **OIDC ID token** primarily lets a client verify login/identity assertions from an issuer under the corresponding flow. An **OAuth access token** is the credential sent to a resource server. An ID token with a client audience must not be sent as a bearer token to another API simply because it is also a valid JWT.

## 11. Kubernetes ServiceAccount and bound projected tokens

In Kubernetes, a **ServiceAccount** is a namespaced identity used by pods/workloads when communicating with the Kubernetes API or as a foundation for workload federation. Kubernetes can provide **projected ServiceAccount tokens** refreshed by the runtime with attributes like **audience, expiry, and pod binding** depending on platform version/configuration.

### Example Pod using a dedicated projected token

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-api
  namespace: payments
---
apiVersion: v1
kind: Pod
metadata:
  name: payments-api-example
  namespace: payments
spec:
  serviceAccountName: payments-api
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.org/payments-api:1.2.3
      volumeMounts:
        - name: identity-token
          mountPath: /var/run/workload
          readOnly: true
  volumes:
    - name: identity-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: sts.production.example.org
              expirationSeconds: 3600
~~~

This is an **architectural configuration example**, not a recipe directly applicable to every cluster/STS. Registry, image, and audience are illustrative. Setting **`automountServiceAccountToken: false`** and explicitly mounting a projected volume avoids needlessly giving workloads default Kubernetes API tokens, yet the application must actually read the mounted token and the receiver must **verify exact issuer/audience/subject**.

### Design considerations

1. **`ServiceAccount`s are namespaced**, yet tokens still need verification against **cluster/issuer/trust policy**.
2. A `ServiceAccount` may hold **Kubernetes API RBAC**; it does not automatically hold cloud or SaaS permissions without federation/mapping.
3. **Never let all pods share the `default` `ServiceAccount`** with broad rights.
4. Use **target-specific audiences**; an STS token must not double as a token for arbitrary APIs.
5. Projected tokens expire and kubelet refreshes them; workloads must **handle rotation and caching** properly.
6. Avoid copying tokens into environment variables, logs, artifacts, or images.
7. Audit dangerous rights such as **create pods, read secrets, impersonate users, modify RBAC**.
8. Deleting a pod or `ServiceAccount` does not automatically revoke **target credentials already issued by STS**.

**Bound tokens reduce reuse and tie evidence to runtime objects**, yet do not completely stop stolen tokens from being used within their lifetime if receivers lack additional controls.

## 12. SPIFFE/SPIRE and cross-platform workload identity

**SPIFFE** defines an interoperable workload identity model across heterogeneous platforms. A **SPIFFE ID** is a URI representing an identity, for example:

~~~text
spiffe://prod.example.org/ns/payments/sa/payments-api
~~~

In this example:

- **`prod.example.org`** is the trust domain.
- The path segment can describe namespace/workload per organizational convention.
- The structure after the trust domain is a **governed identifier name**, not self-sufficient proof that this is a valid pod.

A **SPIFFE Verifiable Identity Document (SVID)** is an identity document under SPIFFE. Common forms:

- **X.509-SVID:** certificate carrying the SPIFFE ID in the SAN URI, used for mTLS.
- **JWT-SVID:** JWT carrying the SPIFFE identity and audience per corresponding verification rules.

**SPIRE** is an implementation of SPIFFE concepts, providing registration, node/workload attestation, and SVID issuance/distribution. It does not replace the application's authorization policy.

### General flow

~~~mermaid
flowchart LR
    W[Workload process] --> AG[SPIRE Agent / Workload API]
    AG --> AT[Node and workload attestation]
    AT --> SV[SPIRE Server / Registration]
    SV --> SVID[Issued SVID]
    SVID --> TLS[Service-to-service mTLS / JWT validation]
    TLS --> AUTHZ[Authorization policy + resource scope]
    AUTHZ --> AUDIT[Audit]
~~~

### Key checkpoints

- Correct **trust domain** with a valid trust bundle/certificate chain.
- SPIFFE ID matches service policy—avoid overly broad regexes.
- SVID is valid and properly rotated.
- SVID delivery channel prevents other workloads from spoofing callers.
- For cross-trust-domain federation, **federation bundles and trust relationships** must be governed separately.
- Enforce **deny by default** for unauthorized service identities.
- When a workload retires, stop issuing new SVIDs and handle remaining live connections/credentials per design.

### SPIFFE is not synonymous with service mesh

A service mesh may use SPIFFE/SPIRE for service-to-service authentication; however, **SPIFFE is an identity model**, not an authorization engine or an entire service mesh.

## 13. mTLS: authenticating both sides of a connection

**Mutual TLS (mTLS)** lets both client and server verify each other's certificates. In workload identity systems, certificates can carry service identifiers or SPIFFE IDs.

### What does mTLS help with?

- Server verifies **client workload identity** instead of trusting only IP addresses.
- Client verifies **target server**, reducing the risk of sending data to spoofed endpoints.
- Transport channel is encrypted and authenticated per TLS config.
- Short-lived certificates can reduce long-lived static secrets.

### mTLS does not decide business permissions

A workload authenticated as **`reports-job`** is not necessarily permitted to call **`payment.refund`**. The resource server still needs:

~~~text
permit if
    peer.workloadIdentity == "service:reports-job"
    and action == "report.generate"
    and resource.tenantId in workload.approvedTenants
    and workload.lifecycleState == ACTIVE
    and servicePolicyVersion is current
else deny
~~~

This is pseudocode, not mTLS/TLS syntax. TLS only proves the connection via certificates; **RBAC/ABAC/PBAC and target-specific permissions** determine allowed actions.

### Practical limitations

- Already-established TLS connections may remain open until closed; revoking a certificate/role does not always drop open connections immediately.
- Certificate revocation, TTL, trust bundle rotation, and reload behavior vary across stacks.
- If a proxy/service mesh terminates mTLS, protect **identity headers** forwarded to backends against external client spoofing.
- Some backends still require **object-level authorization** because mTLS only identifies the calling service.

## 14. Cloud workload identity and role binding

Cloud platforms provide **execution identities, instance roles, managed identities, or workload federation**. Names and APIs differ; the shared idea is that workloads obtain platform-issued credentials instead of storing long-lived cloud keys.

### Design by function

| Goal | Conceptual mechanism | Control |
|---|---|---|
| VM calls object storage | VM/instance identity → temporary credential | Role bound to exact instance/service, bucket-scoped |
| Kubernetes Pod calls cloud API | `ServiceAccount`/OIDC assertion → federated credential | Issuer, subject, audience, namespace |
| Serverless function reads secret | Execution role/managed identity | Secret scope, function isolation |
| CI/CD deploys to production | CI OIDC job assertion → production role | Repository, environment, ref, workflow, and approval |
| Cross-cloud job | Federated trust with source identity | Trust domain, scope, TTL, audit |
| Service A calls Service B | mTLS or scoped access token | Audience/peer identity and API authorization |

### Frequently overlooked issues

1. **Trust policy granting role assumption** differs from the **role's permission policy**.
2. A workload may assume a legitimate role while that role still holds overly broad permissions.
3. If multiple services share one execution identity, **blast radius** is hard to isolate.
4. Role-issued credentials may persist after the workload or role binding changes, depending on the provider.
5. Resource-based policies may grant extra permissions outside identity-based roles.
6. **Deny/least privilege** must evaluate final effective permissions, not just role names that look narrow.
7. Never assume **staging** and **production** can share the same role/issuer trust without increasing risk.

**Do not equate the ability to obtain credentials with permission to call every cloud resource.**

## 15. CI/CD workload identity: keeping cloud keys out of repositories

Pipelines are where workload identity has major impact because many organizations used to store **long-lived cloud access keys** in CI secrets.

### Safer flow

1. Runner creates a **job identity** authenticated by the CI platform.
2. Job obtains an **OIDC assertion with audience targeting STS**.
3. STS checks issuer, subject, and policy-trusted claims.
4. STS issues **short-lived credentials for a narrow deploy role**.
5. Job deploys only to the approved project/service/environment.
6. Audit links actions to **repository, job, commit, artifact, and actor/approver**.
7. When the job ends, credentials expire and are not retained in artifacts/logs.

### Sample vendor-neutral trust policy

~~~yaml
trustedIssuer: https://issuer.ci.example.org
allowedSubject: repo:example/payments:environment:production
audience: sts.production.example.org
conditions:
  repository: example/payments
  environment: production
  workflow: deploy-payments
targetRole: payments-production-deployer
maxCredentialLifetimeSeconds: 1800
allowedActions:
  - deployment.deploy
  - deployment.rollback
resourceScope:
  service: payments
  environment: production
~~~

This is an **illustrative internal policy language**, not configuration to paste directly into a cloud vendor. Claim names, subject formatting, and assurance levels must be verified against the issuer's own documentation.

### Special risks

- **Untrusted pull requests or forks** executing code permitted to fetch production assertions.
- Policies trusting **repository** without checking **environment/ref/workflow**.
- Attackers altering a workflow file and still obtaining the production role.
- Unprotected artifact integrity leading to deployment of unintended code.
- Reusable workflows or shared runners eroding isolation.
- Job logs printing raw tokens or artifacts embedding credentials.
- Release authors being able to self-**approve** and deploy in violation of SoD.

**Workload identity does not replace supply-chain controls or independent approvals.** Separate **who can obtain credentials** from **who can release artifacts**, and control both.

## 16. Service-to-service authorization: identity is not permission

Suppose **`orders-api`** calls **`payments-api`**. mTLS may confirm `orders-api` is calling, yet `payments-api` still needs to check:

- **Action:** `create-payment`, `read-payment`, `refund-payment`.
- **Resource:** which tenant and owner the order/payment belongs to.
- **Scope:** whether `orders-api` is authorized to create payments for the assigned project/tenant.
- **Context:** whether the request links to a valid order, replay/idempotency protections.
- **Delegation:** whether it is acting on behalf of a user, and which user.
- **Rate/amount limits** and SoD for sensitive actions.
- **Lifecycle:** workload remains `ACTIVE`, with current trust and role mappings.

~~~mermaid
sequenceDiagram
    participant O as orders-api
    participant P as payments-api
    participant AUTH as Authorization policy
    participant DB as Payments datastore
    O->>P: mTLS + POST payment(orderId, tenant)
    P->>AUTH: Peer ID, action, resource, context
    AUTH->>AUTH: Trust + workload scope + business checks
    AUTH-->>P: Permit or Deny
    alt Permit
        P->>DB: Validate order/payment and transaction
        DB-->>P: Result
        P-->>O: Operation result
    else Deny
        P-->>O: Forbidden
    end
~~~

### Confused deputy

**Confused deputy** occurs when a highly privileged service is exploited by another service/process to perform an unauthorized action. For instance, `reports-api` holds read access to both tenants, while a tenant A client submits a **`resourceId` belonging to tenant B** and `reports-api` reads it on their behalf.

Prevention:

1. Verify identities of **caller and workload**.
2. Bind **resource ownership/tenant** from trusted data.
3. Never grant workloads global privileges just because they are "internal backends."
4. Use access tokens with **exact API audience and scope**.
5. Distinguish **workload authority** from **delegated user authority**.
6. Enforce object-level authorization, not just route-level roles.

## 17. Delegation and "on behalf of" a user

A workload may act **autonomously** or **on behalf of a user**:

| Case | Accountable subject | What to distinguish |
|---|---|---|
| **Periodic batch job** | Workload + organizational owner | No interactive user present |
| **User-triggered API action** | User + executing service | Trace both actor and workload |
| **OAuth delegated call** | Authorizing user, client intermediary | Both user and client scopes are bounded |
| **Internal service-to-service** | Caller workload | Never infer a human user's permissions |
| **CI/CD deploy** | Pipeline workload + change approver | SoD among author, approver, deployer |

### Rules restricting "borrowed privileges"

Never allow service A to freely pass an **`X-User-Id`** header and have service B treat it as an authenticated identity. If propagating identity through a gateway or service mesh, enforce **clear trust boundaries, integrity protection, and verifiability**.

A workload allowed to generate reports does not automatically hold permission to **view every user's reports**. When acting "on behalf of," apply **intersection or proper delegation policies**, rather than unioning workload and user permissions to expand access.

### Audit both sides

Sensitive events should log **workload principal, human actor (if any), delegated authority, target resource, action, and outcome**, without logging bearer tokens or secrets.

## 18. Least privilege for workloads: action, resource, environment, and time

A workload needs the minimum permissions for its approved purpose.

\[
WorkloadGrant=(Identity,\ Actions,\ ResourceScope,\ Environment,\ Time,\ Conditions)
\]

Example:

| Workload | Overly broad permission | Narrower permission |
|---|---|---|
| **`payments-api`** | Cloud project owner | publish messages to `payment-events`, read service config secrets |
| **`reports-job`** | Storage admin on all buckets | `object.read` on `reports/approved` prefix |
| **`backup-agent`** | Database superuser | controlled backup-related permissions |
| **`monitoring-agent`** | `Cluster-admin` | read metrics/logs in designated namespaces |
| **`CI deployer`** | Global deployment administrator | deploy one service in an approved environment |
| **`data-ingest`** | Data warehouse admin | append to designated tables/datasets |

### Reducing role explosion

Instead of creating a new role per container instance, use a **logical service identity** with **resource-scoped policies**, or use environment/namespace attributes to determine scope when supported by the engine.

However, **do not merge workloads with different purposes into one identity** just to reduce role count. Separating identities aids traceability, rotation, and containment if a workload is compromised.

### Default deny

If a workload is unregistered, retired, lacks an owner, has an untrusted identity issuer, or requests out-of-scope access, **never auto-grant sensitive permissions**. Any exception must have an owner, lifetime, and explicit remediation plan.

## 19. PBAC/ABAC/RBAC for workload identity

Workload identity is an input to **authorization policy**, not the entire decision.

- **RBAC:** which roles the service identity holds and what permissions those roles carry.
- **ABAC:** environment, namespace, project, tenant, resource classification, time.
- **PBAC:** aggregates rules, deny guardrails, and decisions.
- **ReBAC:** which project, service owner, or repository the workload relates to.

### Conceptual policy example

~~~text
permit if
    peer.workloadId == "service:payments-api"
    and peer.environment == "production"
    and workloadRegistry[peer.workloadId].state == ACTIVE
    and action == "queue.message.publish"
    and resource.queueId == "payment-events"
    and resource.tenantId in workload.approvedTenants
    and credential.issuer is trusted
    and credential.audience == thisResourceServer
    and credential.isWithinValidityWindow
    and not policy.hasMandatoryDeny
else deny
~~~

This is **pseudocode**. Not all tokens carry the same claims, and **`peer.environment`** must not be trusted if supplied solely by the client.

### Blocking conflicting permissions

A service identity might hold both **`security.policy.edit`** and **`security.policy.publish`**. When the organization requires **dual control**, the workload must face SoD checks at execution steps; pipelines may need independent human approval even with valid workload credentials.

## 20. Workload-specific lifecycle: Create–Activate–Change–Retire

Workloads have no "hire date" like employees. A dedicated lifecycle model:

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Registered: Owner + purpose + identity mapping
    Registered --> Eligible: Security review + policy approved
    Eligible --> Active: Deployment + attestation + credential issuance
    Active --> Changed: Release, scope, owner, or environment changes
    Changed --> Active: Revalidate and reissue valid credentials
    Active --> Suspended: Incident / trust failure
    Suspended --> Active: Approved recovery + re-attestation
    Active --> Retiring: Service sunset / migration
    Suspended --> Retiring: Retire after investigation
    Retiring --> Retired: Revoke, deprovision, verify
    Retired --> [*]
~~~

### Step 1 — Register

- Identify the **logical workload** with a stable namespaced ID.
- Declare **owner team, purpose, source repo/deployment, and environment**.
- Specify **issuer, trust domain**, and expected attestation method.
- Define required **action/resource scope**.
- Define **review cycle, expiry, or retirement triggers**.

### Step 2 — Activate

- Deployment/instance is attested by the platform.
- STS/issuer verifies bindings and issues short-lived credentials.
- Resource server permits only valid actions.
- Log issuance evidence without logging credentials.

### Step 3 — Change

- When namespace, repository, owner, runtime, or resource scope changes, **re-evaluate trust policy**.
- Do not just rename the identity and keep legacy permissions.
- Update role mappings and negative tests.

### Step 4 — Retire

- Stop issuing new credentials.
- Revoke related roles, trust relationships, and secrets.
- Handle issued credentials, sessions, and target permissions.
- Read back permission state to verify no invalid access remains.

## 21. Ownership, sponsorship, and human owner JML

A workload usually has an **owner team**, and sometimes an individual technical owner. When that person undergoes **Joiner–Mover–Leaver**, distinguish the **human lifecycle** from the **workload lifecycle**.

### Owner Joiner

A new hire joining the Platform team may be granted permission to **administer the workload registry, deployments, and secrets** per duty; that **does not automatically grant the workload extra runtime permissions**. Employee operational permissions and service identity permissions are two distinct permission sets.

### Owner Mover

An engineer transfers from Payments to Analytics:

- Remove personal permissions on Payments deployments, secret managers, and trust policies.
- Update the owner registry if the owning team changes.
- Review workload permissions if the service shifts teams or purpose.
- Address credentials the former owner may have known.
- Check SoD and approve/release permissions after the change.

### Owner Leaver

When an owner resigns, **do not automatically delete production `payments-api` just because the manager left**. You must:

1. Terminate that person's **human privileged access** and personal credentials.
2. **Transfer ownership** to an authorized team/person.
3. Reconcile workload registry, secret access, approval routes, and incident escalation.
4. **Rotate or revoke secrets** the individual could have known, based on risk.
5. Audit whether workload identity grants still serve a legitimate purpose.
6. Verify the Leaver's accounts/tokens/roles cannot control the workload unauthorizedly.

### Rejoiner

If a former employee returns, do not automatically restore historical admin/workload owner rights. Require a new working relationship, fresh approvals, and current entitlements.

**Human owner Leaver and workload Retire are two separate events**, yet tightly coupled for control: the departing human's rights must be cut, while valid workloads continue running under a new owner.

## 22. Rotation and credential lifetimes

A key strength of modern workload identity is **the ability to issue short-lived credentials with automatic renewal**.

### Credential types

| Type | Can be short-lived? | What to manage |
|---|---|---|
| **OIDC assertion** | Typically short `exp` | Issuer, audience, trust, subject, leaks |
| **STS-issued credential** | Platform-dependent, often session-based | Role scope, TTL, revocation limits |
| **SPIFFE X.509-SVID** | Issued/rotated via SPIFFE mechanisms | Trust bundle, certificate reload, connection lifecycle |
| **JWT-SVID** | Has `exp` and audience | Signature, subject, audience, replay |
| **OAuth access token** | Has `exp` per AS policy | Audience, scope, refresh, stale grants |
| **Static API key** | May lack default `exp` | Vault, inventory, rotation, revocation |
| **Long-lived service secret** | Can be used indefinitely if unchecked | Phase out, restrict scope, rotation plan |

### Operational principles

1. Use **TTLs aligned with risk and refresh capabilities**.
2. Keep tokens out of logs, error responses, build artifacts, or config images.
3. Configure SDKs/agents to **refresh before expiry** and handle races.
4. Account for **clock skew**, issuer outages, and caching.
5. When rotating trust bundles/signing keys, maintain a controlled overlap window to avoid dropping all services.
6. Distinguish **rotation** (swapping credentials) from **revocation** (terminating rights).
7. Never stretch TTL to infinity just because refresh failed; fix the underlying platform issue.
8. For remaining long-lived secrets, maintain an owner, scope, secure store, and phase-out plan.

**Short-lived tokens can still be abused within their validity window.** TTL narrows the risk window, rather than removing the need for action and resource controls.

## 23. Revoking workload identity: synchronizing multiple layers

A compromised or retired workload must be blocked across different layers:

| Layer | Action | Limitation |
|---|---|---|
| **Workload registry** | Set state to `SUSPENDED`/`RETIRED` | Registry flag works only if issuer/PEP checks it |
| **Issuer/STS** | Stop minting new credentials, edit trust bindings | Old tokens/credentials may remain alive |
| **Runtime** | Scale down/stop pods, isolate jobs | Workload might run elsewhere |
| **IAM role binding** | Remove cloud/SaaS/API target permissions | Target caches/sessions may lag |
| **Certificate/trust** | Rotate/revoke SVIDs, swap trust bundles properly | Open mTLS connections may persist |
| **OAuth token** | Revoke/introspect/denylist where supported | Self-contained JWTs usually are not "deleted" instantly |
| **API key/secret** | Revoke/rotate independent credentials | Copies may remain in artifacts |
| **Resource policy** | Deny workload subject/action directly at PEP/RS | Requires coverage across all access paths |
| **Audit/reconciliation** | Readback and negative tests | Misses paths if inventory is incomplete |

### An incident example

At 09:00 a compromised `reports-job` pod is detected. Security kills the pod and removes the service account's trust. However, the job had already fetched temporary cloud credentials expiring at 10:00. If the cloud API still accepts those credentials, the attacker can keep reading data during the remaining lifetime.

Response must evaluate **resource-level deny, available revocation/cutover, key rotation, and scope**. Never declare "fully revoked" merely from deleting a pod.

### Incident closure criteria

- No **new credentials** are issued outside policy.
- **Target permissions** have been removed or blocked.
- Remaining live tokens/certs/sessions are handled per platform capability.
- Sensitive actions return **Deny in controlled verification**.
- Evidence, owner, and any exceptions where coverage is incomplete are recorded.

## 24. IdP, SSO, and SCIM: what workload identity does not replace automatically

**IdP** is commonly used for human login/SSO, yet can also support **machine-to-machine clients, certificate trust, and workload federation**. Distinguish:

| Area | For employees | For workloads |
|---|---|---|
| **Identity source** | HRIS/contract and identity proofing | Service/workload registry, deployment/attestation |
| **Authentication** | Passwordless/MFA/SSO | Certificates, workload tokens, federation, client auth |
| **Credential lifecycle** | Authenticator enrollment, sessions | Issuance/rotation/revocation of tokens, SVIDs, keys |
| **Authorization** | RBAC/ABAC per person, resource | Service principal + action/resource policy |
| **Provisioning** | SCIM User/Group, SaaS accounts | Platform IAM, workload roles, service accounts, vendor APIs |
| **Joiner/Mover/Leaver** | Personnel relationship events | Create/Change/Retire and owner JML |
| **Audit** | Human actor/account | Workload principal, instance/job, owner, delegated actor |

### SCIM is not a universal workload attestation mechanism

SCIM typically manages **Users and Groups**, which helps when a service identity exists as a SaaS technical user. However, **SCIM does not provide a universal standard for pod attestation or issuing SPIFFE SVIDs**. For cloud/Kubernetes workloads, provisioning typically uses platform IAM, Kubernetes APIs, IaC, or dedicated integrations.

### SSO is not a runtime service identity

A service should not log in using an **employee's SSO username/password** and hold cookies in a bot. That destroys traceability, may bypass MFA, and ties machine permissions to the owner's employment lifecycle.

### Role mapping and residual access

When JML makes a manager a Leaver, their **SSO disablement** does not automatically revoke the workload's cloud roles. Conversely, deleting a workload service account does not disable the administrator's human access. Maintain inventory and reconciliation on both sides.

## 25. Protecting metadata services and token delivery

Some clouds/runtimes expose a **metadata endpoint** for workloads to fetch identity tokens or temporary credentials. If an attacker tricks a service into fetching arbitrary URLs (**SSRF**) or if the endpoint is unrestricted, they can steal the workload's credentials.

### Defenses

1. Use **platform-protected metadata access mechanisms**, including session/tokens or hop limits where offered.
2. Restrict which workloads can reach the metadata endpoint.
3. Prevent applications from performing arbitrary URL fetches to metadata services from user input.
4. Apply network/egress policies where appropriate; do not treat egress filtering as the sole defense.
5. Isolate instances/roles across workloads with different trust levels.
6. Minimize permissions attached to metadata-retrievable credentials.
7. Alert on anomalies when workloads request unexpected roles/tokens.
8. Never log responses containing credentials.
9. For containers sharing a host, verify **isolation of host metadata and node privileges**.

### A service cannot be "safe because the token is hard to read"

Any service permitted to read a token in its execution environment can leak it via bugs, debug logs, core dumps, or attackers. Design **least privilege, runtime isolation, TTL, monitoring, and revocation**.

## 26. Preventing identity spoofing, replay, and confused deputy

| Threat | Manifestation | Control |
|---|---|---|
| **Issuer spoofing** | Token signed by untrusted source | Accept only configured issuers/JWKS or CAs |
| **Audience confusion** | API A token used against API B | Verify `aud` per resource server |
| **Overly broad subject wildcard** | Another repo or ServiceAccount grabs prod role | Exact subject/resource trust policy |
| **Token replay** | Stolen assertion presented again | Short TTL, `jti`/state where possible, appropriate token binding |
| **JWT `alg` confusion** | Validator accepts wrong algorithm | Algorithm allowlist, verify keys and token type |
| **Stale claims** | Role removed while old token keeps rights | State checks, cache invalidation, proper revocation |
| **Key leakage** | Private key inside image/git/CI logs | Vault/workload federation, secret scanning, rotation |
| **Metadata SSRF** | Service tricked into reading metadata credentials | IMDS protection, SSRF defense, egress restrictions |
| **Confused deputy** | High-privilege service acts outside requester's scope | Object-level authorization, caller/delegation binding |
| **Cross-tenant access** | Valid token reads another tenant's resources | Tenant isolation at API and data layers |
| **Service identity sharing** | Multiple workloads share a principal | Separate identities and roles by blast radius |
| **Untrusted CI workflow** | Fork/PR receives deploy rights | Job claims, branch/environment approval, least privilege |
| **Supply chain compromise** | Legitimate image/job runs malicious code | Artifact integrity, provenance, runtime protections |
| **Privilege escalation** | Role can grant roles or read broad secrets | SoD, permission boundaries, guardrails |
| **Orphan service principal** | Unowned yet retains permissions | Inventory, ownership review, expiry/remediation |
| **Stale policy rollback** | Restoring a previously revoked grant config | Versioning/fencing and JML-aware restore |

### Distinguish token authentication from resource authorization

A validly signed JWT does not mean the client **is permitted to read object B**. The resource server must check **issuer, signature, audience, timestamps, subject trust** and still check **permissions, tenant, resource, and action**.

### Do not trust a certificate merely because some CA signed it

With mTLS, validate the exact **CA/trust domain, subject/SAN, EKU where applicable, validity, revocation strategy, and identity mapping**. A valid certificate signed by a shared CA that does not belong to an authorized workload is insufficient to `Permit`.

## 27. JML states and race conditions in workload lifecycles

Workloads change constantly: redeploys, scale-outs, cert rotations, namespace moves, repo changes, owner transfers. Updates may arrive **out of order** across IAM, STS, and targets.

### Scenario: retired, then an old job re-grants access

- 09:00 owner marks `reports-job` **`RETIRED`**.
- 09:01 IAM removes the cloud role.
- 09:02 an old provisioning job from a previous deployment retries.
- 09:03 the old job re-assigns the role and STS can resume minting credentials.

Without **desired-state versioning, event ordering, fencing, or revalidation**, a retired workload can still get re-provisioned.

### How to handle it

1. Define a **source of truth** for workload state and owners.
2. Attach **`workloadVersion`/generation** to critical changes.
3. Before provisioning/rotating/assuming a role, verify the workload is still **`ACTIVE` with current mappings**.
4. Never let stale approvals auto-reactivate access.
5. Use **idempotency keys** per operation/resource.
6. On timeouts, **read back** before retrying.
7. Block out-of-policy grants at the resource server when needed.
8. Reconcile after rollouts, migrations, retirements, and security incidents.

**Deployment rollbacks must not mean rolling back authorization to previously revoked permissions.**

## 28. Auditing and distinguishing service identity from human actors

A machine action should be linkable to:

- **Logical workload ID**.
- **Instance/pod/job ID** when observability requires it.
- **Issuer/trust domain** and credential type (not the raw token).
- **Target resource**, tenant, and environment.
- **Action/permission**.
- **Decision**: Permit, Deny, error.
- **Policy/role version** and grant source.
- **Owner team** and linked human actor if workflow-initiated.
- **Request/trace/correlation ID**.
- **Timestamp**, outcome, and transaction ID.
- **Revocation/rotation events** when applicable.

### Illustrative audit event

~~~json
{
  "eventId": "workload-authz-20261123-0117",
  "correlationId": "corr-b9a4",
  "workloadId": "service:payments-api",
  "instanceId": "pod:payments-api-5c8d",
  "ownerTeamId": "payments-platform",
  "identityIssuer": "https://issuer.cluster.example.org",
  "targetService": "events-api",
  "action": "queue.message.publish",
  "resourceId": "payment-events",
  "tenantId": "org-vn",
  "policyVersion": "payments-authz-v6",
  "decision": "PERMIT",
  "executionOutcome": "SUCCESS",
  "observedAt": "2026-11-23T09:20:00+07:00"
}
~~~

This is an **illustrative internal audit schema**. Never store bearer tokens, client secrets, private keys, or unnecessary sensitive data.

### Do not confuse Decision with Execution

- **PDP Permit:** policy allowed based on inputs.
- **Target API execution succeeded:** operation completed successfully.
- **Token issued:** workload received credentials; does not prove it used them.
- **Role revoked:** grant removed in control plane; does not prove old sessions/credentials are invalid.
- **Workload suspended:** issuer may stop minting new credentials, yet old tokens may still work.

Each event requires separate evidence for auditing and incident response.

## 29. Metrics for tracking Workload Identity

| Metric | Meaning | Caveat |
|---|---|---|
| **Total workload identities** | Number of principals in scope | Not equal to pod/job count |
| **Workloads with approved owner** | Percentage with valid owner/team | Human owner Leaver requires transfer |
| **Long-lived secret inventory** | Keys/secrets lacking short TTLs | Prioritize controlled migration |
| **Federated vs static credential ratio** | Usage of mechanisms avoiding shared keys | Federation adds value only when trust is narrow |
| **Overprivileged workload grants** | Permissions exceeding approved purpose | Inspect effective permissions |
| **Unused privileged grants** | Sensitive permissions not exercised | Signal for investigation, not blind deletion |
| **Expired/retired-but-active identities** | Workloads lacking justification yet holding roles/tokens | Residual access risk |
| **Credential issuance anomalies** | Unexpected STS token minting | Distinguish legitimate scale-outs |
| **Trust policy wildcard exposure** | Overly broad subject/issuer bindings | Can open production to out-of-scope workloads |
| **Token validation failure rate** | Wrong issuer/`aud`/`exp`/signature | May indicate misconfiguration or attack |
| **Revocation verification latency** | From retire/suspend to target Deny | Differs from registry update time |
| **Service identity reuse** | Apps with different functions sharing one principal | Expands blast radius |
| **Cross-tenant denial tests** | Paths blocked per isolation policy | Must check coverage |
| **Unmapped local technical accounts** | SaaS/service users unlinked to registry | Cannot claim under control |
| **Owner JML handoff backlog** | Workloads missing new owner after Mover/Leaver | Risk of unowned secrets/approvals |
| **Attestation/rotation failures** | Failure to issue/rotate credentials on time | Impacts availability |

Never optimize a KPI for "fewer workload identities" by forcing multiple services onto one shared account. The goal is **accurate identities, accurate permissions, clear ownership, bounded blast radius, and provable revocation**.

## 30. Testing Workload Identity and federation

| Scenario | Condition | Expected outcome |
|---|---|---|
| **Valid issuer** | Assertion signed by trusted issuer | Proceed to further checks; not auto-Permit |
| **Forged issuer** | Issuer URL not in trust policy | Deny |
| **Wrong audience** | Assertion meant for API A sent to STS B | Deny |
| **Wrong subject** | Another CI repo tries assuming production role | Deny |
| **Expired token** | Server time past `exp` | Deny |
| **Not-yet-valid token** | `nbf` in the future | Deny per clock/skew policy |
| **Missing claim** | Required subject/issuer absent | Do not auto-Permit |
| **Disallowed JWT `alg`** | Header specifies algorithm outside allowlist | Deny |
| **Workload `RETIRED`** | Registry inactive yet new token requested | Do not issue new credentials |
| **Retired existing token** | Old token still within `exp` | Target handles per revocation/cutoff policy |
| **Cross-tenant request** | Tenant A service reads tenant B object | Deny |
| **Out-of-scope action** | Reports job calls `secret.delete` | Deny |
| **Staging uses prod role** | Same service name, different environment | Deny unless explicitly authorized |
| **Default Kubernetes SA** | Unapproved pod requests cloud permissions | Deny |
| **`ServiceAccount` token rotation** | Token file changes on refresh | SDK keeps working within right TTL |
| **STS unavailable** | Cannot obtain new credentials | Never fall back to shared `global-admin` key |
| **Leaked secret** | Credential harvested unauthorizedly | Incident/rotate/revoke, limit scope |
| **Untrusted CI pull request** | Fork job attempts production deploy | Deny |
| **Approval bypass** | Pipeline author self-approves release violating SoD | Deny / require independent approval |
| **Multiple instances** | Scale-out across pods of valid service | Policies do not cross-grant across workloads |
| **SSRF to metadata** | Untrusted URL targets metadata service | Request blocked per design |
| **Human owner Leaver** | Service still needed, old owner departs | Remove old owner rights, transfer service owner |
| **Retire event race** | Old provisioning job runs after retire | Versioning/fencing blocks re-grant |
| **Target permission drift** | App role grants broader rights than mapping | Finding flagged during reconciliation |
| **Audit** | Token/credential issued and used | Trace matches exact workload, no secret logged |

### Testing layers

1. **Trust configuration tests:** issuer, subject, audience, claims, and certificate chains.
2. **Credential lifecycle tests:** issuance, refresh, expiry, rotation, revocation.
3. **RBAC/ABAC tests:** action/resource scope and tenant isolation.
4. **Runtime tests:** mTLS, mesh/proxy identity propagation, and backend PEP.
5. **JML tests:** owner Joiner/Mover/Leaver, service Change/Retire.
6. **Concurrency tests:** stale jobs, timeout retries, token refresh races.
7. **Adversarial tests:** SSRF, token replay, forged headers, confused deputy.
8. **Negative tests:** out-of-scope actions still Deny despite valid credential signatures.
9. **Audit/reconciliation tests:** observed access and evidence without secret exposure.

**A successfully issued federation token does not prove resource authorization policies are secure**. Test actual actions, deny cases, and paths bypassing the trust proxy.

## 31. Runbook when Workload Identity fails or cannot be revoked

### A. Workload receives 401

1. Verify workload runtime is running and identity binding is accurate.
2. Safely inspect credential issuer, **audience, subject, signature, `nbf`/`exp`**.
3. Check JWKS/certificate trust bundle and clock skew.
4. Check token mount/refresh without pasting credentials into logs or tickets.
5. Confirm whether the target API accepts that credential type.
6. Never patch temporarily by skipping signature verification, disabling mTLS, or using a shared admin key.

### B. Workload receives 403

1. Is the credential valid and targeted to the right API?
2. Which actions do target roles/resource policies grant?
3. Are resource/tenant/environment inside the grant scope?
4. Do any deny policies, SoD rules, classifications, or conditions apply?
5. Have role mappings/SCIM/target APIs finished updating?
6. Was a permission revoked per change/retire while the workload hasn't redeployed?
7. Never assign `global-admin` to mask a missing narrow permission.

### C. STS fails to issue credentials

1. Check if issuer/trust configuration changed.
2. Is the assertion still valid with the right audience?
3. Does the subject match the workload binding exactly?
4. Did the CI job originate from a disallowed fork/ref?
5. Is the owner/workload registry suspended or retired?
6. Check quota/rate limit/network errors with bounded backoff.
7. Never retry in ways that expose assertions or disable security checks.

### D. Retired workload still retains access

1. Prioritize **blocking high-risk actions at the resource policy/PEP**.
2. Enumerate all issuers, STS-issued credentials, role bindings, and API keys.
3. Stop minting new credentials; delete stale trust bindings.
4. Check still-valid tokens/certs, mTLS sessions, and open connections.
5. Remove permissions at targets; read back observed state.
6. Run controlled deny tests on revoked actions.
7. If credentials cannot be revoked instantaneously, apply compensating controls and log a finding.
8. Close once no out-of-policy permissions remain within verified scope.

### E. Human owner leaves

1. Receive an authoritative HRIS Leaver event.
2. Revoke the departing person's permissions across registry, IAM, CI/CD, secrets, and cloud.
3. Confirm whether the workload must continue running.
4. Designate a new owner and update approvals/escalation.
5. Audit secrets or credentials the departing person may have known.
6. Keep legitimate production services running while eliminating residual human privileges.

## 32. End-to-end scenario: Workload Identity in a payment system

Suppose an enterprise runs **`payments-api`** on Kubernetes, **`reporting-batch`** on a schedule, and the **`deploy-payments`** CI/CD pipeline. All three workloads need cloud access, yet must not share one `cloud-admin` key.

### Phase 1 — Identity design

The Platform team registers:

- **`service:payments-api`** owned by Payments Platform.
- **`job:reporting-batch`** owned by Analytics Platform.
- **`pipeline:deploy-payments`** governed by Release Engineering.

Each workload has **purpose, runtime source, trusted issuer, resource scope, and review date**. Security approves narrow roles, avoiding project-wide grants.

### Phase 2 — Workload authentication

`payments-api` pods use a **projected `ServiceAccount` token** with an audience targeting STS. STS accepts only the production cluster's issuer and the approved service account subject. STS then mints short-lived credentials for **`queue.message.publish`** on `payment-events`.

Meanwhile, **`reporting-batch`** receives credentials restricted to reading from the approved reports storage prefix, with no permission to publish payments.

### Phase 3 — CI/CD federation

The `deploy-payments` pipeline runs on an approved workflow and receives an OIDC assertion from the CI issuer. STS validates **repository/environment/workflow/subject** and issues short-lived credentials to deploy **production `payments` service**. The pipeline stores no long-lived cloud access keys in the repository.

A pull request from an untrusted fork attempts to obtain the production deploy role. The trust policy rejects that subject/ref/environment from receiving credentials, returning **`deny`**.

### Phase 4 — Authorization and SoD

An internal caller asks `payments-api` to create a transaction. mTLS authenticates the calling service, yet `payments-api` also validates **tenant, `orderId`, action, and permission**. If the payload requests a transaction for another tenant, the API rejects it even though the caller holds a valid certificate.

The pipeline also requires **independent change approval** when production policies demand it; workload identity does not allow code authors to bypass release controls.

### Phase 5 — Owner Mover

The engineer responsible for `payments-api` transfers teams. IAM removes their personal access on production cloud and CI secrets and updates the owner registry. `payments-api` is not deleted because it remains a legitimate production workload.

Security checks old secrets, sessions, and role mappings. The workload continues using its dedicated identity with verified permissions.

### Phase 6 — Incident and revocation

`reporting-batch` tokens are discovered logged into an untrusted system. Incident response blocks sensitive scopes where possible, stops issuing new tokens, handles live credentials, and fixes logging. They do not simply rotate secret metadata and assume old tokens are dead. The team verifies the endpoint no longer lets out-of-policy tokens read data.

### Phase 7 — Retiring the batch job

`reporting-batch` is replaced. The registry flips to **`RETIRED`**, STS trust bindings and target roles are removed, used secrets are addressed, and the runtime job is stopped. Reconciliation verifies **`reporting-batch` no longer holds storage read access**, including residual credentials within observable scope.

### Lessons

**Workload identity binds permissions to actual running software and trusted proof issuers**, rather than tying services to human passwords or shared admin keys. Security value is achieved only when **issuer/trust policy, authorization scope, lifecycle, rotation, revocation, auditing, and reconciliation** operate in sync.

## 33. Secure Workload Identity design checklist

1. **Definition:** Is workload identity distinguished from human accounts, service accounts, and credentials?
2. **Catalog:** Does every workload have a stable ID, purpose, owner, and environment?
3. **Trust:** Are issuer/trust domain, subject, and audience strictly verified?
4. **Attestation:** Does workload evidence come from a trusted platform rather than client self-assertion?
5. **Registration:** Are changes to repos, service accounts, namespaces, and runtimes reviewed?
6. **Authentication:** Does STS/JWT/certificate verification check signature, `exp`, algorithm, and trust?
7. **Federation:** Are short-lived credentials used instead of static cloud keys where feasible?
8. **Scopes:** Do roles restrict to exact actions, resources, tenants, and environments?
9. **RBAC/ABAC/PBAC:** Does a valid credential avoid automatically granting access to every resource?
10. **mTLS:** Is peer authentication paired with backend object-level authorization?
11. **SPIFFE/SVID:** Are workload IDs, trust bundles, and rotation governed when used?
12. **Kubernetes:** Dedicated `ServiceAccount`s, audience-bound projected tokens, and narrow RBAC?
13. **CI/CD:** Does trust policy constrain repository, ref/workflow/environment per issuer capability?
14. **Supply chain:** Are artifact provenance, runner trust, and approvals checked separately?
15. **Delegation:** Does acting on behalf of a user bind the right actor/subject?
16. **SoD:** Are change authors blocked from self-approving/releasing against policy?
17. **Secret storage:** Are credentials absent from images, git, logs, and artifacts?
18. **Rotation:** Do SDKs and platforms refresh tokens/certs cleanly before expiry?
19. **Revocation:** Does retire/suspend stop new issuance and address live credentials?
20. **Owner JML:** Does human Leaver strip personal rights without mistakenly deleting running services?
21. **Mover:** Do owner/role changes trigger reviews of workload grants and secrets?
22. **Rejoiner:** Are returning humans blocked from auto-inheriting historical workload admin rights?
23. **Non-human lifecycle:** Do create, activate, change, suspend, and retire have owners and audit?
24. **Metadata security:** Are IMDS/SSRF and token delivery protected?
25. **Cross-tenant:** Are roles/tokens blocked from crossing tenants/resources?
26. **Threat model:** Have replay, forged headers, confused deputy, and trust wildcards been tested?
27. **Cache/session:** Are old tokens/certs/connections handled per capability and risk?
28. **Concurrency:** Do version/fencing controls stop stale jobs from re-granting after retire?
29. **Audit:** Are issuer, workload, instance/job, action, resource, decision, and human actor (when present) traced?
30. **Access review:** Are service principals, SaaS technical users, and local grants inventoried?
31. **Metrics:** Tracking orphan/overprivileged/retired-but-active identities, TTL, and revoke latency?
32. **Negative tests:** Do valid signatures with wrong audience, scope, or tenant return Deny?
33. **Reconciliation:** Does observed target access match desired state with explicit coverage?
34. **Incident response:** Are runbooks ready for rotation, containment, credential leaks, and owner transfer?
35. **Closure:** Refusing to declare completion merely because pods stopped or control-plane roles were removed?

### Key takeaway

**Workload identity is an identity used to authenticate and govern permissions of executing software**, including microservices, containers, jobs, and CI/CD pipelines. It distinguishes **workload principal** from **credential** and **permission**, enabling mechanisms like **OIDC federation, STS, Kubernetes ServiceAccount tokens, SPIFFE/SVID, and mTLS** per platform capability. Secure designs require **trusted issuer/subject/audience, least-privilege scopes, short-lived credentials, proper attestation, token/session controls, auditing, and verifiable revocation**. Within **IAM Identity Lifecycle**, the **workload Create–Change–Retire lifecycle** must link with **accountable humans' Joiner–Mover–Leaver**, without conflating them: **cutting departing humans' rights, transferring ownership of valid workloads, blocking stale re-grants, and verifying actual target access** are what truly reduce **residual access**.
