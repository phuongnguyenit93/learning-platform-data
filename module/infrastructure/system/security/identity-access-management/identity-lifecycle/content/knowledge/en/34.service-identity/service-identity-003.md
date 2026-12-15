# Application Identity in IAM: Identifying Applications and Managing Machine-to-Machine Access Lifecycles

**Application identity** is an identity recognized and used by a system to **authenticate, authorize, and audit the actions of an application or software component**. When a synchronization service calls an API, a background job reads data from object storage, or a deployment orchestrator modifies cloud resources, the acting subject is typically an **application/workload**, not an employee interacting directly. Application identity enables systems to answer: **which application is calling, where is it running, who owns it, what can it do, for how long, and who is accountable when it needs to be revoked?**

The lesson **"Application identity"** belongs to the **Service identity** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module. The module covers identity lifecycle management following **Joiner–Mover–Leaver (JML)**—from verification, account creation, and provisioning to periodic review and revocation when roles change. For application identity, the JML model is adapted to **application onboarding – owner/mission changes – decommissioning**, connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and the goal of eliminating **residual access**.

**Introductory scenario:** A reporting application named **report-worker** pulls statistical data from the Finance API every night. The development team creates a fake employee account and stores the password in an environment variable so the job can log in; the API allows access to all tenant data. When the person in charge leaves the company, no one knows which application owns the account, the password may have been copied, and the permissions persist. Proper application identity design requires **a dedicated principal for the application, a trusted source for workload authentication, minimal API scope, clear ownership, lifecycle-managed credentials, logging, and a verifiable revocation procedure**.

## 1. What problem does application identity solve?

In distributed architectures, applications frequently need to interact **without a human user directly present**:

- Service A reads configuration from Service B.
- A backend API calls an ERP, CRM, or payment system.
- A CI/CD runner deploys an application to a production cluster.
- A batch job synchronizes periodic reports.
- A Kubernetes workload accesses cloud storage or a vault.
- A SaaS integration updates data through an OAuth API.
- An automation bot executes an approved workflow.

If every connection uses **one shared account** or employee login credentials, systems struggle to tell **which application originated the action**, whether the scope is appropriate, whether credentials must be revoked when staff leave, and how far a leaked secret's blast radius extends.

### Benefits of application identity

| Goal | How application identity helps |
| --- | --- |
| **Clear identification** | Each application/workload has an appropriately issued and managed principal. |
| **Accurate subject authentication** | Relies on client authentication, workload attestation, managed identity, mTLS, or federation. |
| **Least privilege** | Grants only necessary actions/resources/tenants; avoids default admin roles. |
| **Traceability** | Ties API calls to client/principal, owner, environment, and correlation ID. |
| **Lifecycle management** | Onboard, adjust scope/owner, rotate credentials, revoke, decommission. |
| **Independence from human accounts** | Employee Mover/Leaver events do not necessarily break validly operating services. |
| **Reduced residual access** | Revokes unused client grants, credentials, service accounts, and trust paths. |

**Application identity does not make an application trustworthy on its own.** A legitimate workload can still be exploited or over-configured. It must be combined with **credential protection, least privilege, token validation, resource-level authorization, and monitoring**.

## 2. Distinguishing application identity, service account, and user identity

These terms are closely related but are not always equivalent across providers.

| Term | Practical definition | Example |
| --- | --- | --- |
| **Human/user identity** | Identity of a person verified through IdP, SSO, MFA, or an appropriate mechanism. | Employee reading invoices in a browser. |
| **Application identity** | Identity representing an application when authenticating/accessing systems. | `report-worker` client calling Finance API. |
| **Workload identity** | Identity bound to the executing workload/runtime, typically short-lived. | Kubernetes Pod using OIDC federation to obtain cloud tokens. |
| **Service account** | Non-human account for a service or automation, platform-dependent. | Kubernetes `ServiceAccount`; cloud service account; SaaS technical account. |
| **Service principal** | Identity/permission object representing an application in a specific identity environment. | Application principal created in an identity tenant. |
| **OAuth client** | Entity registered with an Authorization Server to use OAuth flows. | Confidential client using client credentials. |
| **App registration** | Application registration config: `client_id`, redirect URI, credentials, or trust. | Application registration in an IdP. |
| **Machine identity** | Broad term for machine, service, device, and workload identities. | Certificate identity of a service. |

**There is no universal 1:1 mapping** among these terms. One application may have **one registration but multiple service principals** across tenants; one service deployed in staging/production may use **two separate workload identities**; one application may use multiple OAuth clients for independent environments.

### Human and application identities can appear together

A user signs into Finance Portal via SSO, and Finance Portal then calls another API for reports:

- **Human identity** answers who the user is.
- **Application identity** answers which application/intermediary is making the call.
- **Delegation/authorization context** answers whether the application is acting on behalf of the user or purely under the application's own permissions.

**Never collapse every application request into the user's permissions, nor assume the application is authorized to act on behalf of every user.**

## 3. Components to distinguish in an IAM system

| Component | Role | What must NOT be inferred |
| --- | --- | --- |
| **Application registration** | Metadata identifying the client and security settings. | Registration automatically grants permission to read every API. |
| **Client ID** | Public identifier of an OAuth client. | Client ID is a secret or sufficient proof of identity. |
| **Client credential** | How a confidential client authenticates to the AS. | Having a credential means the application can perform any action. |
| **Service principal / target principal** | Application identity in a specific authorization system. | A principal in tenant A is automatically trusted by tenant B. |
| **Authorization Server (AS)** | Authenticates clients and issues tokens per policy/grant. | An issued token is valid for every Resource Server. |
| **Resource Server (RS)** | API/service protecting resources. | One scope is always enough for every business action. |
| **Policy Enforcement Point (PEP)** | Blocks/allows access at endpoints/resources. | Every endpoint and batch worker uses the exact same controls. |
| **Policy/Entitlement Catalog** | Defines permissions, app roles, resource scopes. | Role name fully describes effective access. |
| **Workload identity provider / attestation** | Binds workload runtime to a principal. | Every workload running in a cluster shares the same trust. |
| **Audit & Inventory** | Records identities, grants, owners, usage, and events. | Having logs proves the application has least privilege. |

### Service principal is not a credential

A principal is the **entity assigned permissions**; a credential or federation mechanism is **how that identity is authenticated**. Rotating a secret does not necessarily change the principal ID; revoking a permission does not necessarily invalidate a secret; deleting an app registration can have varying side effects depending on the provider.

Therefore, lifecycle management must separate **identity lifecycle**, **credential lifecycle**, and **authorization/grant lifecycle**, and verify final state at the target.

## 4. Fundamental interaction diagrams

### 4.1 Machine-to-machine without a user

~~~mermaid
sequenceDiagram
    participant W as Report Worker
    participant AS as Authorization Server
    participant RS as Finance API / Resource Server
    participant P as IAM Policy & Attribute Source
    W->>AS: Authenticate client/workload + request token
    AS->>P: Check trust, grant, policy, audience
    P-->>AS: Decision and valid scopes
    AS-->>W: Access token with matching audience/scope
    W->>RS: API request + access token
    RS->>RS: Check issuer, signature/keys, exp, audience...
    RS->>P: Check principal, action, tenant, resource
    P-->>RS: ALLOW / DENY
    RS-->>W: Response per allowed permissions
~~~

**Never conflate the Authorization Server with the Resource Server**. Receiving a token from the AS only proves token issuance met certain conditions; the RS must still verify the token is **intended for itself** and enforce the request's business policy.

### 4.2 User + intermediary application

~~~mermaid
flowchart LR
    U["Authenticated user"] --> WEB["Web App / Client"]
    WEB --> API["Backend API"]
    API --> D{"Access context?"}
    D -->|Delegated| DE["Token/authorization carrying valid delegated permissions"]
    D -->|App-only| AO["Application identity and app permissions"]
    DE --> RS["Downstream Resource Server"]
    AO --> RS
    RS --> A["Check subject/client, scope, tenant, resource"]
~~~

**Delegated access** and **application-only access** must not be conflated. An application holding broad app-only permissions can bypass user restrictions if the backend chooses the wrong token or fails to constrain resources.

## 5. Usage patterns for application identity

| Pattern | Executing subject | Typical mechanism | Key risk |
| --- | --- | --- | --- |
| **Backend-to-backend** | Service A calls Service B. | OAuth client credentials, mTLS, or workload identity. | Broad token audience, excessive app roles. |
| **Scheduled job** | Job running without a user. | Managed identity or client credential. | Long-lived credentials, vanishing owner, forgotten cron. |
| **Cloud automation** | IaC, CI/CD, serverless functions. | Workload federation, role binding/assume-role. | Broad trust policy, wildcard production permissions. |
| **SaaS integration** | Connector to CRM/ERP. | OAuth application permissions or API key. | Overly broad consent, residual tokens after integration removal. |
| **Human delegated app** | Web app acting on behalf of a user. | Authorization code + PKCE, downstream OBO/token exchange when supported. | Confusing user permissions with app permissions, unsafe token forwarding. |
| **Kubernetes workload** | Pod/Job with `ServiceAccount`. | Bound projected token / external federation / mesh mTLS. | Shared SA, overly broad token mount, wrong audience. |
| **Emergency automation** | Recovery controller. | Conditional break-glass credential/role. | Standing high privilege and lack of independent audit. |

One application may combine multiple patterns. Define **identity, trust boundary, authorization type, and owner** for each flow instead of granting one all-powerful service principal for everything.

## 6. Application identity in OAuth 2.x: clients and application permissions

OAuth is an authorization framework; not every flow is equivalent or meant for user authentication. For machine-to-machine applications, the **Client Credentials Grant** is a common choice **when a confidential client can authenticate with the AS and is granted app-only permissions**.

### Conceptual token request example

~~~http
POST /oauth2/token HTTP/1.1
Host: idp.example.internal
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports.read
~~~

Client authentication credentials **are not shown in the example**; the AS may require mTLS, `private_key_jwt`, a client secret, or another method depending on the contract. Actual endpoints, scopes, and authentication methods belong to the deployment, not universal defaults.

### Understanding tokens accurately

A JWT access token may contain claims such as:

~~~json
{
  "iss": "https://idp.example.internal",
  "sub": "app-report-worker",
  "aud": "finance-api",
  "client_id": "report-worker",
  "scope": "reports.read",
  "iat": 1795420000,
  "exp": 1795420600
}
~~~

**The claim structure is illustrative only**. Not every access token is a JWT, and not every provider uses identical claims; JWT access-token profiles have their own rules. The semantics of **`sub`, `client_id`, `appid`, `roles`, `scp`, and `azp`** must follow the **issuer contract**—never apply one vendor's rules blindly to another.

The Resource Server should verify per implementation:

1. Token comes from a **trusted issuer**; reject self-signed client tokens.
2. Signature/keys/JWKS or introspection are valid, using an **allowed algorithm**.
3. **Audience** matches the target API; a token meant for API A must not work at API B.
4. Time bounds **`exp`, `nbf`** if present, with controlled clock skew.
5. **Client/principal** is derived from trusted claims/responses.
6. **Scope/app role** matches the action and **resource/tenant authorization** in the backend.
7. Account/application grants still satisfy current conditions if policy requires rapid revocation.
8. Additional context such as sender constraints, workload identity, network, or risk per policy.

**Client ID is not a password**, and **an OIDC ID token does not replace an access token for calling APIs**.

## 7. Client Credentials and delegated access must not be equated

| Criterion | App-only / Client Credentials | Delegated user access |
| --- | --- | --- |
| Is a user present? | Not required. | Permissions are delegated from a user via an appropriate flow. |
| Permissions depend on | Application grants, service principal, policy. | User permissions, client, and resource server policy per model. |
| When user hits Leaver | Does not necessarily stop an app-only job; check owner and business need. | User-delegated tokens/grants typically must be handled per user lifecycle policy. |
| Audit | App/client/workload is the acting principal. | Must identify both user and client, sometimes the OBO chain. |
| Risk | Overly broad app permissions / leaked credentials. | Overly broad consent, token forwarding, actor confusion. |
| Example | Nightly data aggregation job. | Web app reading records on behalf of a signed-in user. |

### On-behalf-of (OBO) and token exchange

A backend may need to call API B **on behalf of a signed-in user**. Mechanisms like OBO/token exchange (if supported by AS/RS) must preserve **user identity, client identity, audience, scopes, and trust** per contract. **Never forward an access token issued for API A verbatim to API B** if audiences do not match; doing so creates token confusion and confused deputy risks.

### When an application uses app-only permissions to serve a user request

When a backend uses broad **app-only permissions** to process a user-submitted request, it must still **verify the user's authorization on the resource itself before calling downstream APIs**. App-only permissions must never become a bypass around a user's RBAC/ABAC limits.

## 8. Ways to authenticate an application identity

| Method | Principle | Advantages | Caveats |
| --- | --- | --- | --- |
| **Client secret** | App presents a secret to authenticate with AS. | Broadly implemented, compatible with many systems. | Secrets can be copied; storing in source/logs is high risk. |
| **`private_key_jwt`** | App proves private-key possession via a signed assertion. | No shared secret transmitted; supports key rotation. | Private key must be protected; requires proper JWT validation and key lifecycle. |
| **Mutual TLS (mTLS)** | Both ends authenticate with certificates per trust config. | Certificate-based client auth; can support sender-constrained tokens. | PKI, expiry, SAN mapping, revocation, and TLS termination complexity. |
| **Managed identity** | Platform supplies identity/tokens to eligible workloads. | Reduces need to self-store long-lived secrets. | Must protect runtime, principal bindings, and metadata/token endpoints. |
| **Workload identity federation** | AS trusts an external issuer's workload attestation/assertion under conditions. | Can exchange for short-lived tokens, reducing static secrets. | Must tightly bind **issuer, subject, audience, repo/namespace/environment**. |
| **Platform service account** | Runtime attaches an identity to a pod/job/service. | Identifies workload by namespace and runtime. | Does not automatically hold cloud/API rights; needs explicit trust and authz. |
| **API key** | Secret string identifying/authenticating a client depending on implementation. | Easy legacy integration. | Often limited in expiry/scope/rotation; requires security review. |

**Secretless** aims to reduce directly managed static secrets, **not to imply the workload lacks credentials/tokens**. Managed identity or federation still involves short-lived tokens, trust bindings, and potential abuse if the runtime or policy is compromised.

## 9. Workload identity federation: trusting the right workload, not every runner

When a CI/CD job or pod needs a token to call a Cloud API, identity federation can use a **short-lived assertion** from a trusted issuer instead of storing a long-lived client secret.

~~~mermaid
sequenceDiagram
    participant W as Workload / CI Job
    participant I as Trusted Workload Issuer
    participant AS as Cloud STS / Authorization Server
    participant R as Cloud Resource / API
    W->>I: Request workload assertion per runtime identity
    I-->>W: Signed assertion with iss, sub, aud, exp
    W->>AS: Exchange assertion + requested audience/scope
    AS->>AS: Verify issuer, signature, subject binding, audience, expiry
    AS->>AS: Evaluate trust policy + authorized role/scope
    AS-->>W: Short-lived access credential/token
    W->>R: API request with credential/token
    R->>R: Verify token and resource-level authorization
    R-->>W: ALLOW or DENY
~~~

**Never assume an OIDC assertion can be used directly as an access token at the target API**. A token exchange / security token service step is typically required per provider contract; audience and token type must be properly verified.

### Components of a trust binding

| Component | Conceptual example | Risk if overly broad |
| --- | --- | --- |
| **Issuer (`iss`)** | Approved cluster or CI provider issuer. | Trusting tokens from external issuers outside the org. |
| **Subject (`sub`)** | Specific workload/service account. | Trusting all repos, projects, or namespaces. |
| **Audience (`aud`)** | Token exchange target for cloud STS. | Tokens meant for another audience get reused. |
| **Namespace/repository** | Specific namespace, repo, and project identity. | Staging jobs can assume production roles. |
| **Branch/environment/ref** | Protected production deployment environment. | Untrusted pull requests can assume production roles. |
| **Token TTL** | Bounded assertion/credential lifetime. | Tokens linger long after decommissioning. |
| **Role binding** | Approved cloud actions/resources. | Admin wildcards broader than needed. |

**Trust policy and permission policy are two independent gates**: trust determines **who can receive/assume the role**, while permission policy determines **what the role can do**. A narrow role with a trust policy open to any repository is still risky; a tight trust policy paired with a global admin role still has a massive blast radius.

### Critical operational conditions

Avoid overly broad subject patterns such as all workloads in a namespace or all branches when only production deployments need access. When changing repositories, service account names, or issuers, **re-evaluate trust bindings** and **revoke old bindings** so two unintended assume-role paths do not remain.

## 10. Kubernetes ServiceAccount and workload identity

In Kubernetes, a **ServiceAccount** is a namespaced API object attachable to a pod. It is not synonymous with an OAuth client, IdP user, or cloud service account in every sense:

- Pods can use **projected, bound ServiceAccount tokens** with suitable audience and expiry.
- Kubernetes RBAC grants permissions to call the **Kubernetes API** for the `ServiceAccount`; it does not automatically open Finance API or cloud account permissions.
- When federating to cloud, the receiving side needs a **trust binding** for the appropriate issuer/subject/audience.
- Workloads may additionally need **mTLS service identity** in a service mesh or SPIFFE/SPIRE if deployed.
- Separate **dev, staging, and production** with distinct `ServiceAccount`s and permissions when risk levels differ.

### Example ServiceAccount declaration

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-reader
  namespace: finance-prod
automountServiceAccountToken: false
~~~

This is an example resource; **`automountServiceAccountToken: false`** prevents automatically mounting the default ServiceAccount token into a pod, rather than configuring federation on its own. If a workload needs a token for federation, configure a **projected token with appropriate audience/expiration**, mount it intentionally, and set up the receiver's trust policy. Never enable automatic token mounting purely for convenience.

### Example Pod using a projected token (illustrative)

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: invoice-job
  namespace: finance-prod
spec:
  serviceAccountName: invoice-reader
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.internal/invoice-worker:1.0.0
      volumeMounts:
        - name: federation-token
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: federation-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 3600
              audience: finance-token-exchange
~~~

This is an **illustrative declaration**, not a production-ready secure configuration as-is. Add resource limits, image provenance, admission/security controls, network policies, runtime hardening, and corresponding issuer/token exchange settings. **Audience** must match the token-accepting party, not an arbitrary name lacking a trust contract.

### SPIFFE/SPIRE and certificate-based service identity

Another architecture uses a **SPIFFE ID** and X.509-SVID/JWT-SVID issued by a trusted system to identify workloads. This is a **design option**, not a mandatory requirement of OAuth or Kubernetes. Protect workload attestation, trust domains, certificate lifecycles, and API authorization policies; **mTLS authenticating peer identity does not itself define business permissions**.

## 11. App registration, service principal, and environment separation

In some IdP/cloud platforms, an **application registration** holds declarative app metadata, whereas a **service principal** is the entity representing the app in a tenant/directory where grants/consent attach.

For example, an organization has a **reporting-platform** product deployed as:

~~~text
Business application: reporting-platform
  ├─ Development workload principal
  │    └─ reports.test.read on test data
  ├─ Staging workload principal
  │    └─ reports.stage.read in staging tenant
  └─ Production workload principal
       └─ reports.read in tenant-vn, no admin
~~~

Not every workload necessarily requires a separate app registration on every platform, yet **trust bindings, grants, owners, and credentials per environment** must be separated by risk. Reusing the same client secret for development and production increases the chance of **exposing the production identity from a less-protected environment**.

### Checks before creating a principal

1. Does the application have a **business purpose, catalog ID, and owner**?
2. Can an existing valid platform identity be reused, or is a new principal needed?
3. Must **tenant/environment/scope** be split into separate principals?
4. Who is authorized to register apps, create credentials, grant consent, and edit trust policies?
5. Is there an **API/resource owner approval** policy for application permissions?
6. Can we audit **who can impersonate/assume** the principal?
7. Are **decommission date, review cadence, and incident owner** defined?

**Creating a registration is not equivalent to granting access to resources**. Grants/consent, IAM role bindings, resource policies, and runtime checks are separate steps.

## 12. Application identity and RBAC/ABAC

**RBAC** can assign app roles such as `REPORTS_READER` to an application principal. **ABAC** can restrict by workload name, tenant, environment, namespace, resource classification, owner, or context.

### Narrow permission model

~~~yaml
policyId: finance-app-read
principalType: APPLICATION
subject:
  applicationId: report-worker
  environment: production
  ownerTeam: finance-platform
  trustedRuntimeIdentity: true
action: invoice.summary.read
resource:
  tenant: tenant-vn
  classificationAtMost: INTERNAL
context:
  tokenAudience: finance-api
  networkOrWorkloadAttestationRequired: true
effect: PERMIT_WHEN_ALL_MATCH
default: DENY
~~~

This is **pseudoconfiguration**, not syntax for a specific policy engine. Subject attributes must be **bound from trusted sources**, never taken verbatim from an application's HTTP body. The backend should read resource tenant/classification from authoritative systems.

### Check both permissions and privilege-escalation paths

An application principal might hold only `REPORTS_READER`, yet:

- Have permission to **read all secrets** of an admin service.
- Have permission to **`assumeRole`** into a stronger principal.
- Be able to modify the **trust policy** of a target role.
- Be able to alter a **CI/CD pipeline** running with production permissions.
- Have **`grantRole`** or administrative permissions over other accounts.

Therefore, least privilege must evaluate **effective capabilities and privilege escalation paths**, not just the scopes printed inside a token.

## 13. Managing application identity across the JML lifecycle

Employee JML can be mapped into a tailored lifecycle for applications:

| Application stage | JML equivalent | Control objective |
| --- | --- | --- |
| **Design/Registration** | Pre-Joiner | Define owner, purpose, trust, and permission scope. |
| **Onboarding/Activation** | Joiner | Create principal, apply approved trust and grants, test APIs. |
| **Scaling/Deployment** | Context Mover | Adding replicas/regions does not automatically expand permissions. |
| **Change of owner/scope** | Mover | Re-approve permissions and trust, drop old grants, rotate credentials if needed. |
| **Key/certificate rotation** | Lifecycle hygiene | Swap credentials without losing principal control or causing unnecessary downtime. |
| **Risk/Access review** | Periodic/event review | Reconcile actual vs. desired and runtime usage. |
| **Suspension/Incident containment** | Temporary lock | Block tokens/grants/traffic, isolate workload, recover under control. |
| **Decommission/Offboarding** | Leaver | Revoke grants, trust, keys, service accounts, and verify `DENY`. |

### Do not equate employee Leaver with application Leaver

When a developer or owner leaves the company, the application may still serve customers. Do not automatically delete the service principal and cause an outage. **Transfer ownership, remove the former owner's access to repositories/CI/CD/vault, evaluate previously known credentials, and assign a new accountable owner**.

Conversely, once an application is decommissioned, even if its human owner remains `ACTIVE`, **the application principal and credentials must not persist indefinitely** just because the employee's HR account is still active.

## 14. Joiner: workflow for creating a secure application identity

An onboarding workflow can follow these steps:

1. **Register the need**: application/service ID, function, data flows, owner, tenant, environment.
2. **Verify provenance**: repository/project, deployment pipeline, runtime, software vendor, sponsorship.
3. **Select authentication model**: managed identity/federation if supported; otherwise evaluate certificate/`private_key_jwt`/secret.
4. **Create per-environment principals**: stable ID, owner, and corresponding target identifiers.
5. **Bind trust tightly**: issuer, subject, audience, namespace/repo/environment, approved role.
6. **Define least privilege**: actions, resource scopes, tenants, lifetime, network/context.
7. **Check SoD/privilege chains**: can the application self-approve, grant permissions, or hide audit trails?
8. **Obtain proper authority approval**: application owner, API/data owner, and security/platform per risk.
9. **Provision and manage credentials safely**: never place secrets in source control or build logs.
10. **Read back** principal, trust policy, grants, credential metadata, and token audience.
11. **Positive/negative tests**: valid API calls `ALLOW`; cross-tenant/admin/unapproved actions `DENY`.
12. **Add to inventory**: purpose, owner, credentials, TTL, rotation, audit, and expiry/decommission trigger.

### Do not use a shared account by default

When multiple jobs share one principal, logs struggle to tell **which job** caused an action, revoking one integration without breaking others is hard, and the blast radius of a leaked secret grows. Consider **one principal per workload by duty/risk** or bindings with granular attribution instead of a shared admin account.

## 15. Mover: application changes permissions, environment, or owner

Application Mover happens when:

- Functionality expands from **read-only** to **write/export**.
- Moving from staging to production.
- Adding a tenant/region or integrating a new API.
- Changing owning team, repository, or CI/CD runner.
- Migrating from static secrets to federation/managed identity.
- Changing AS/IdP issuer, certificate trust, token exchange, or role mappings.

### Change classification and actions

| Change | Before applying | After applying |
| --- | --- | --- |
| Add API permission | Risk/SoD/owner approval, resource scope. | Verify API `ALLOW`s exact scope and `DENY`s out-of-scope. |
| Change tenant | Check cross-tenant trust/consent, partitioned data. | Revoke unused grants on old tenant. |
| Change environment | Separate identity, trust, CI/CD protections. | Test that staging principal cannot enter production. |
| Change owner | Check repository, vault, CI/CD, credential custody rights. | Remove former owner, reassign incident contact, rotate as needed. |
| Change issuer/credential | Evaluate migration feasibility, dual-key overlap. | Revoke old credential/trust after verifying cutover. |
| Reduce app permissions | Identify existing role, ACL, scope, token paths. | Readback and verified `DENY` for removed rights. |

**Every permission change must verify whether old permissions are actually gone**. Merely adding new roles while leaving old roles intact accumulates residual access over time.

## 16. Leaver/decommission: verifiable application identity revocation

Decommissioning is where application principals are easily missed because the application may be shut down while credentials/trust remain valid.

### Items to handle

1. **Disable or delete principal/app registration** per policy/provider and actual dependencies.
2. **Revoke application grants/app roles/cloud IAM bindings** at APIs and target resources.
3. **Revoke client secrets, private keys, certificates**, and obsolete trust bindings.
4. **Revoke refresh tokens/grants**, if the flow uses them; handle issued access tokens separately.
5. **Remove workload federation mappings** (issuer/subject/audience/role trust).
6. **Clean up ServiceAccount/namespace bindings** and retired workload identities.
7. **Revoke or rotate API keys/PATs** created separately in SaaS/legacy targets.
8. **Clean up related direct ACLs, scheduled jobs, delegated grants, and local integration accounts**.
9. **Audit impersonate/`assumeRole` permissions** or secret access held by other principals targeting the retired app.
10. **Retain audit/evidence and required business data** per retention policy before purging metadata.

### Safe ordering

Stop traffic/jobs and confirm dependencies have migrated to valid principals before deleting credentials; in a severe incident, **sensitive paths may need immediate blocking** per incident response procedures. Never keep a principal "just in case" indefinitely without an owner, expiry, or approved exception.

### Revoke accepted is not verified

An API returning HTTP 200/204 on role deletion **does not prove every Resource Server has blocked active tokens**. Check:

- Whether unexpired old tokens are still accepted by the RS and for how long.
- Whether app-local ACLs or independent sessions exist.
- Whether federation trust still allows minting new tokens.
- Whether another service principal can impersonate or use old credentials.
- Whether all mandatory targets have passed **readback/negative probes**.

If a target cannot be checked, record **`UNVERIFIED`/`COVERAGE_GAP`**, never `PASS`.

## 17. Credential management and zero-downtime rotation

A credential is a **lifecycle-managed asset** tied to an application identity. One principal may hold multiple credentials during transition; each credential must be controlled individually.

### Credential inventory

| Attribute | Purpose |
| --- | --- |
| Credential ID / key ID | Distinguish keys belonging to the same principal. |
| Credential type | Client secret, private key, certificate, token binding, workload federation. |
| `IssuedAt`, `validFrom`, `expiresAt` | Track lifetimes and overlap periods. |
| Owner/rotation operator | Accountable person or system. |
| Usage/`lastSeen` and telemetry source | Spot stale credentials, without mistaking missing logs for non-use. |
| Bound application/tenant/environment | Prevent cross-environment credential misuse. |
| Storage/control | Vault/KMS/HSM, runtime injection, export restrictions. |
| Revocation status and evidence | Distinguish revocation requested from blocked at verifier. |
| Incident/compromise reference | Prioritize handling when compromise is suspected. |

**Never store raw secret values or private keys in inventory tables or audit logs**—store only governance metadata. Credentials belong in a suitable vault/secure store with read controls and access trails.

### Controlled rotation workflow

~~~mermaid
flowchart TD
    A["Credential nearing expiry / suspected leak / policy trigger"] --> B["Confirm owner, affected consumers, scope, risk"]
    B --> C["Create new credential or new federation binding"]
    C --> D["Update workload runtime/vault via secure channel"]
    D --> E["Test token issuance + API ALLOW/DENY in exact scope"]
    E --> F{"Confirmed consumers switched to new?"}
    F -->|No| G["Investigate / controlled rollback"]
    G --> D
    F -->|Yes| H["Revoke old credential / old trust"]
    H --> I["Verify old credential is no longer accepted"]
    I --> J["Audit, close rotation, check alerts"]
~~~

In a **compromised credential** incident, response procedures may require immediate revocation rather than preserving overlap to avoid downtime. For routine rotation, the overlap window must be short, with a deadline, telemetry, and clear owner.

### Common rotation mistakes

- Rotating the secret in the IdP while the app still runs an old version embedded in a container image.
- Issuing a new credential without removing the old one; widening the abuse window.
- Deleting the old credential before all replicas switch over, causing an outage.
- Updating the vault while the app fails to reload, causing ongoing authentication errors.
- Signing JWTs with a new key while the resource server caches a stale JWKS.
- mTLS cert expires while monitoring only watches client secrets.
- Changing federation issuer/subject while leaving the old wildcard trust binding intact.

### Do not infer from usage counts alone

A rarely logged credential might be used for **disaster recovery**, a periodic job, or suffer from missing telemetry. Verify dependencies/owner before disabling, though unowned, high-risk, or compromised credentials must be handled per policy rather than waiting for an arbitrary "unused" day threshold.

## 18. Least privilege and access certification for application principals

A quality review should compare:

\[
\text{PotentialExcess} =
\text{EffectiveAppPermissions} \setminus \text{ApprovedBusinessNeed}
\]

The set difference above is conceptual only. With wildcard scopes, RBAC inheritance, ABAC conditions, and dynamic permissions, normalize action/resource/context or verify via a policy simulator/PEP rather than comparing role name strings alone.

| Review target | Question |
| --- | --- |
| Business purpose | Does the workload still serve the business? Is there an accountable owner? |
| Application principal | Is this principal used in production/staging or already decommissioned? |
| OAuth client grants | Are scopes/app roles broader than the API calls actually needed? |
| Cloud IAM permissions | Are there wildcards, cross-account/cross-project trusts, or admin rights? |
| Service account bindings | Are namespace, pod/runtime, and who can impersonate accurate? |
| Secrets/keys | Are there long-lived, overdue, unrotated credentials, or secrets known by a Leaver? |
| Conditional policies | Are tenant, environment, classification, audience, and time windows enforced? |
| Logs/evidence | Is there proof of `ALLOW`/`DENY` at targets and workload identity provenance? |
| Expiry/decommission | Are roles/trust/tokens lingering when the workload is gone? |

### Review decisions

- **`KEEP`:** app still needed, minimal scope, valid owner and evidence.
- **`REDUCE/CHANGE`:** narrow grants, migrate secrets to federation, split staging/production, add expiry.
- **`REVOKE/DECOMMISSION`:** app no longer used or permissions unapproved.
- **`INVESTIGATE`:** missing owner, unclear principal mapping, or unknown actual state.
- **`EXCEPTION`:** only when policy allows, with owner, scope, TTL, compensating controls, and audit.

**Never auto-`KEEP`** when an owner fails to respond or because an application identity has no human manager. Workloads must have a **real application/service owner** and an escalation path.

## 19. Service ownership and human accountability

Application identity **is not a human**, yet still requires accountable individuals/teams to manage it.

| Role | Responsibility |
| --- | --- |
| **Business owner** | Confirms what purpose the app still serves and which data it needs. |
| **Technical/application owner** | Manages code, deployments, runtime, principal, and dependencies. |
| **API/resource owner** | Approves actions/tenant/resource scope on the target API. |
| **Identity/IAM operator** | Registers principals, grants, policies, inventory, and reconciliation. |
| **Security/platform reviewer** | Reviews credential model, federation trust, privilege escalation, and SoD. |
| **Credential custodian** | Protects and rotates secrets/keys per policy. |
| **Auditor/verifier** | Checks applied decisions, tracks risk/exceptions, and verifies revocation. |

### When an owner hits Leaver or Mover

1. HRIS reports the personnel change with a stable subject ID and `effectiveAt`.
2. Inventory traces back **application principals/workload secrets** owned or controllable by that person.
3. Select a new owner and verify acceptance before dropping any incident support channels.
4. Revoke the former owner's access on **vault, repository, CI/CD, cloud roles, app registrations, and trust policies**.
5. Assess rotating credentials the former owner could have read, prioritized by sensitivity and threat model.
6. Verify applications remain operational without losing valid permissions due to the owner change.
7. Record audit trail, update owner reference, and set the next review deadline.

**Separate transferring ownership from granting extra permissions to the new owner**: the new owner does not automatically need global admin; use minimal roles and proper approvals.

## 20. SoD and privilege escalation paths via application identity

**Separation of Duties (SoD)** does not apply only to humans creating and approving transactions. An application identity can be used to **act in place of or exceed a user's permissions**.

### Conflict examples

| Capability A | Capability B | Risk |
| --- | --- | --- |
| CI bot can edit build workflows. | Same bot can self-approve production releases. | Bypasses code review / independent approval. |
| Service can create payments. | Service also approves the same payment. | Eliminates independent maker–checker control. |
| Principal edits IAM policies. | Principal also deletes audit trails. | Covers up privilege escalation. |
| User controls Creator app. | Same user assumes Approver app. | Two service accounts without independent actors. |
| Connector has `grantRole`. | Connector decides which requests are approved. | Self-grants permissions outside approval. |

### Controls

- Separate **authorizer/approver** from **technical executor**.
- Verify **user/delegation origin** when a workload acts on a human's behalf.
- Enforce **anti-self-approval** in the business backend, not merely by service principal name.
- Control **impersonation, service account token creation, secret-read, and trust-policy modification**.
- Run **readback and no-side-effect tests** on critical APIs.
- Record both **technical actor** and **business initiator** when appropriate without blurring audit attribution.

**Two distinct service principals do not guarantee independence** if the same person or pipeline controls both.

## 21. Multi-tenancy and consent: scoped application access

An application may operate across multiple tenants or organization accounts. Receiving **consent/grant** in one tenant does not imply every other tenant trusts it or grants the same permissions.

### Scope dimensions

| Dimension | Example | Risk |
| --- | --- | --- |
| Tenant/directory | `tenant-vn`, `tenant-sg` | Cross-tenant data leak if `resourceId`/tenant checks are missing. |
| Environment | dev/staging/prod | Staging workload assumes production identity. |
| Resource | 1 bucket/project/namespace | Wildcard turns into account-wide access. |
| API audience | `finance-api`, `crm-api` | Token audience confusion across APIs. |
| Permission | `reports.read`, `report.export` | Read-only misinterpreted as export rights. |
| Time | 30-minute JIT | Grant/credential remains valid past expiry. |
| Data classification | `PUBLIC`/`INTERNAL`/`RESTRICTED` | App reads data exceeding allowed classification. |

### Rules when onboarding multi-tenant integrations

1. Verify **service principal/tenant mapping** and trusted issuer.
2. Require **authorized approver/consent** in the target tenant.
3. Grant only scopes/app roles **needed within each tenant**.
4. Backend resolves tenant/resource from verified data, not merely client paths/headers.
5. Check which endpoints are reachable via **client credentials** without a user.
6. When offboarding a tenant, revoke **grants and related tokens/trust** for that tenant without impacting other tenants.

**Tenant ID inside a token does not prove access to every resource bearing that tenant**; object-level authorization is still needed when requests reach the RS.

## 22. Blocking confused deputy and identity substitution

**Confused deputy** occurs when a privileged service is tricked into performing an action its caller is unauthorized to perform, due to failing to bind intent or authorization context.

### Example

~~~text
User Alice is only allowed to read tenant A invoices.
Frontend calls report-worker with an invoiceId belonging to tenant B.
report-worker holds app-only permission to read all tenants.
If report-worker trusts the client-supplied invoiceId and uses its app token
to fetch tenant B data => Alice escalates privileges via application identity.
~~~

To prevent this:

- Separate **user request authorization** from **app-to-app authentication**.
- Verify the user is permitted to access the **exact resource** before using app-only credentials.
- Bind **tenant, action, and resource IDs** in policy; never let clients self-assert them.
- Use **narrow-audience tokens**, sender constraints, or delegated/OBO flows where appropriate.
- When a request needs user identity, capture and pass **verified delegation context** per contract.
- Downstream APIs check resource policies rather than merely checking whether the app has a `read` scope.

**Application identity represents the software, not a license for every user to borrow the application's privileges.**

## 23. Auditing and events to record

An application identity management system must log trails across **both control plane and data plane**.

| Event | Evidence to store | Purpose |
| --- | --- | --- |
| Application registered | app/principal IDs, owner, environment, purpose, approval ref. | Know where the identity originated. |
| Credential created/rotated/revoked | key reference, type, timestamps, operator, evidence. | Track credential lifecycle. |
| Trust policy changed | issuer/subject/audience binding diff and approver. | Spot expanded assume-role capabilities. |
| App permission granted | target, tenant, scope/role, owner, validity, decision. | Traceability of granted permissions. |
| Token issued/rejected | client/principal ref, grant type, `aud`, reason, timestamp. | Detect identity/token abuse. |
| API accessed/denied | app/subject, action, resource class, tenant, policy outcome. | Verify business authorization. |
| Owner changed | old/new owner refs, `effectiveAt`, handover approval. | Prevent orphan principals. |
| Credential suspected compromised | incident, containment/revoke status. | Prioritize remediation. |
| App decommissioned | grants/trust/credentials removed, verified targets. | Prevent residual access. |

### Do not store secrets in audit logs

Never log **access/refresh tokens, client secrets, private keys, API keys, ServiceAccount bearer tokens, session cookies, or detailed financial data**. To correlate events, use **request ID, credential ID, protected hashed references, or correlation IDs** per policy to avoid turning the SIEM into a credential store.

### Distinguish identity trails from business action trails

A token issued to an app is an **authentication/authorization grant** event, not proof the app executed an action. An allowed API request is a **data-plane authorization** event, not proof a business outcome committed. For write operations, auditing may need to record **transaction results and no-side-effect on `DENY`**.

## 24. Metrics and health signals for application identity

| KPI / signal | Definition | Caveat when interpreting |
| --- | --- | --- |
| **Owned application identity coverage** | Percentage of principals with valid owner/purpose/target. | An owner on paper who hit Leaver must count as a gap. |
| **Static secret share** | Percentage of workloads relying on static credentials in measured scope. | Do not assume federation fits every legacy app. |
| **Credential expiration/rotation compliance** | Credentials within lifetime and rotated/revoked per policy. | Metadata updates differ from verifiers rejecting old keys. |
| **Overprivileged service principals** | App grants/roles without valid need or with wildcards. | Evaluate effective access, not just role counts. |
| **Cross-environment trust violations** | Dev/staging can assume production identity against policy. | May require live trust testing, not just config inspection. |
| **Dormant principal count** | Principals with no recorded usage in the measurement window. | Missing logs or DR jobs do not equal "unused." |
| **Unapproved consent/grant** | New API permissions missing owner/approval. | Consent can span multiple tenants and sources. |
| **Decommission residual count** | Principals/tokens/trust still permitting access after end date. | Do not count only apps deleted from the catalog. |
| **Verified revocation latency** | Time from `effectiveAt` to `DENY` on required PEPs/targets. | Do not substitute connector HTTP 204 time. |
| **Workload token anomaly** | Unusual token audience/client/grant, issuance surge. | Consider behavior baselines to avoid false positives. |
| **Unverified critical paths** | High-risk permission paths lacking readback or PEP probes. | Unknown does not mean zero risk. |

### Do not optimize for "fewer identities" as a goal

One shared service account for 100 jobs makes the inventory show a single principal, yet concentrates risk and ruins audit attribution. The right goal is **identities aligned to responsibility boundaries and least privilege**, not simply minimizing principal count.

## 25. Handling compromised application identity credentials

When a secret, certificate private key, or workload token is suspected compromised, have a playbook ready:

1. **Confirm principal type, credential, and scope**: app ID, tenant, audiences, scopes, environments.
2. **Contain immediately** per risk: revoke credential/grant or block network/API/role per incident policy.
3. **Do not assume rotation invalidates issued tokens**: check AS/RS capabilities and TTL/revocation windows.
4. **Look for abuse signals**: anomalous token issuances, cross-region calls, new role grants, API exports.
5. **Preserve evidence**: audit references, timestamps, change history; never expose secrets in tickets.
6. **Reissue with a stronger trust model**: reduce permissions, adopt short-lived/federated identity where possible.
7. **Verify legitimate apps keep operating** after containment/cutover.
8. **Verify old credentials are no longer accepted** at in-scope verifiers/PEPs.
9. **Inspect trust/permission chains** that might have been altered for persistence.
10. **Post-incident review**: owner, CI/CD, secret storage, logging, detection, and rotation cadence.

**Responding to a compromised credential is a security incident prioritizing containment**, not routine rotation. Transition windows must be balanced against abuse risk, rather than promising "zero downtime" despite active compromise evidence.

## 26. Java pseudocode: application acquiring tokens via workload identity

For a workload running in an environment supporting managed/federated identity, the application can rely on the **platform's credential provider** to obtain an API-specific token without holding a client secret itself.

The following is **architectural pseudocode**, not an immediately runnable API for a specific cloud SDK:

~~~java
// Pseudocode: do not hand-roll token exchange protocols in production.
record WorkloadToken(String value, String audience, java.time.Instant expiresAt) {}

interface TrustedWorkloadCredentialProvider {
    WorkloadToken acquireTokenFor(String resourceAudience, String approvedScope);
}

final class FinanceReportClient {
    private final TrustedWorkloadCredentialProvider credentialProvider;
    private final FinanceApiTransport transport;

    FinanceReportClient(
            TrustedWorkloadCredentialProvider credentialProvider,
            FinanceApiTransport transport) {
        this.credentialProvider = credentialProvider;
        this.transport = transport;
    }

    ReportSummary loadApprovedTenantSummary(String tenantId) {
        WorkloadToken token = credentialProvider.acquireTokenFor(
            "finance-api",
            "reports.read"
        );

        if (token == null
                || !"finance-api".equals(token.audience())
                || !token.expiresAt().isAfter(java.time.Instant.now())) {
            throw new SecurityException("Unable to obtain valid workload token");
        }

        // Transport must use TLS; never log the bearer token.
        // TenantId must not be treated as authorization just because the client sends it.
        return transport.getApprovedSummary(token.value(), tenantId);
    }
}
~~~

### Points to implement using trusted libraries/platforms

1. **Token acquisition**: use official SDKs or organization-approved components; never bypass signature/issuer/audience checks.
2. **Credential availability**: the workload can obtain tokens only once runtime/subject binding is proven.
3. **Token cache**: short-term cache keyed by audience/scope, honoring expiry and refreshing proactively per SDK contract.
4. **Transport security**: TLS, endpoint allowlists, and preventing redirects that leak bearer tokens.
5. **Exception handling**: never fall back to a static admin credential if federation token acquisition fails.
6. **Audit**: record principal ID, operation, target, and outcome; never log token values.
7. **Least privilege**: the application principal holds only `reports.read` and the corresponding resource scope.

**Checking `token.audience` on the client is purely a defensive local check**, not a replacement for API verification. A client cannot self-declare its token valid; **the Resource Server is where authentication and authorization decisions occur**.

## 27. Java pseudocode: Resource Server checking application identity

In practice, use **OAuth2 Resource Server/JWT validation middleware** configured with issuer, signing keys, accepted algorithms, audience, and lifetimes. Never write custom JWT parsing code that trusts unverified claims.

The example below assumes the framework layer **has already verified the access token** before constructing `VerifiedToken`:

~~~java
import java.util.Set;

record VerifiedToken(
    String issuer,
    String audience,
    String principalId,
    String clientId,
    Set<String> scopes,
    boolean isApplicationOnly,
    boolean isFromTrustedIssuer
) {}

record InvoiceSummaryResource(
    String tenantId,
    String classification
) {}

final class FinanceApplicationAuthorization {
    boolean mayReadSummary(VerifiedToken token, InvoiceSummaryResource resource) {
        if (token == null || resource == null) {
            return false;
        }

        // VerifiedToken must be constructed by the framework verifier,
        // never from self-asserted client headers.
        return token.isFromTrustedIssuer()
            && "finance-api".equals(token.audience())
            && token.isApplicationOnly()
            && "report-worker-prod".equals(token.clientId())
            && token.scopes() != null
            && token.scopes().contains("reports.read")
            && "tenant-vn".equals(resource.tenantId())
            && "INTERNAL".equals(resource.classification());
    }
}
~~~

### Purpose of the pattern

- **Client is identified** from the issuer contract, not an `X-Client-Id` header.
- **Exact audience** for Finance API; a CRM token will fail.
- **Correct principal type**: app-only rights, not confused with a delegated user token.
- **Clear action scope**: `reports.read` does not imply `report.export` or `invoice.approve`.
- **Resource scope** retrieved from backend data; never trust client-asserted `tenantId`.
- **Default deny** when token/resource conditions are missing.

**Limitations:** the snippet only illustrates combining checks and does not cover every case. In reality, claims may use `roles` instead of `scope` for app-only tokens, issuers may use different field names for client ID, and classifications may have multiple tiers. Mapping must follow the provider contract, be tested, and never rely on a single field alone.

### Do not omit OAuth token verification

The token verification layer must check **signature/introspection, issuer, audience, expiration/not-before, algorithm, key rotation, token type**, and client/sender constraints if policy requires them. Any arbitrary JSON string containing `scope=reports.read` **does not become a valid access token**.

### Time-bound authorization control

For short-TTL rights or urgent Leaver/decommissioning, APIs may need **current-state/entitlement version checks or revocation mechanisms** alongside self-contained tokens; otherwise, the residual window during which old tokens remain valid must be measured and accepted per SLA.

## 28. Sample application identity profile and lifecycle events

A catalog entry might describe:

~~~yaml
applicationIdentityId: appid-report-worker-prod
applicationName: report-worker
principalType: WORKLOAD
environment: production
tenantId: tenant-vn
owner:
  businessTeam: finance-reporting
  technicalTeam: platform-finance
  incidentContactRef: team-finance-oncall
purpose: Aggregate internal reports on schedule
runtime:
  kind: kubernetes
  namespace: finance-prod
  serviceAccount: report-worker
authentication:
  method: WORKLOAD_IDENTITY_FEDERATION
  trustedIssuerRef: cluster-issuer-prod
  allowedSubjectRef: system:serviceaccount:finance-prod:report-worker
  tokenExchangeAudience: finance-token-exchange
authorization:
  resourceServer: finance-api
  approvedActions: [reports.read]
  resourceScope: tenant-vn
  approvalRef: app-access-042
  policyVersion: finance-app-v5
credentialLifecycle:
  staticSecretPresent: false
  tokenMaxLifetimeByPolicySeconds: 900
governance:
  nextReviewDue: "2027-02-23"
  decommissionTrigger: project-closure
  status: ACTIVE
~~~

**Illustrative YAML only**, not a standard cloud provider/SCIM schema. Some policies may not enforce a 900-second token cap; this value represents **governance intent** and must not be assumed enforced without AS/RS verification. Max lifetime values must match issuer capabilities and actually issued tokens.

### Minimum lifecycle events

| Event | Key data | Action |
| --- | --- | --- |
| `APP_REGISTERED` | `appId`, owner, scope, approved purpose. | Create inventory; do not auto-grant permissions. |
| `PRINCIPAL_ACTIVATED` | `principalId`, runtime trust, grants, `effectiveAt`. | Verify authentication and authorization. |
| `APP_PERMISSION_CHANGED` | policy version, approved delta, old/new scope. | Reassess risk, apply, read back, and test. |
| `CREDENTIAL_ROTATED` | credential ref, old/new state, verification. | Confirm consumers cut over, revoke old credential. |
| `OWNER_CHANGED` | old/new owner, HR change event, `effectiveAt`. | Revoke former owner rights, check secret custody. |
| `APP_SUSPENDED` | incident/suspension reason, scope. | Block active access per incident policy. |
| `APP_DECOMMISSION_REQUESTED` | desired removal set, dependencies, `effectiveAt`. | Stop workload, revoke trust/grants/credentials. |
| `APP_ACCESS_VERIFIED_REVOKED` | target PEP refs, `verifiedAt`, evidence. | Close once mandatory paths return `DENY`. |

### Preventing stale events from overwriting newer state

Just like employee JML, workload provisioning events need **stable app/principal IDs, revision/version, `effectiveAt`, idempotency keys, and current-state checks**. If an old job emits `APP_ACTIVATED` after decommissioning, the system must not recreate the principal/permissions outside policy.

## 29. Application identity test matrix

The test suite should use **authorized test environments and principals**, preferring synthetic data. Never copy production private keys/secrets into test fixtures; use dedicated test keys when verifying key lifecycles.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| AI01 | Workload has valid principal, audience, and `reports.read` scope. | `ALLOW` valid action in the right tenant. |
| AI02 | Public Client ID without valid credential/trust. | Cannot obtain an access token. |
| AI03 | Token with forged signature or untrusted issuer. | Resource Server rejects. |
| AI04 | Token meant for CRM API sent to Finance API. | `DENY` due to wrong audience. |
| AI05 | Expired access token or future `nbf`. | `DENY` per token validation. |
| AI06 | Workload with `reports.read` tries `report.export`. | `DENY`; scope does not expand automatically. |
| AI07 | Tenant VN workload reads tenant SG resource. | `DENY` per resource tenant isolation. |
| AI08 | Client sends `X-Client-Id` of another principal. | Does not override verified identity. |
| AI09 | Client sends `resource.classification=PUBLIC`. | Does not override backend classification. |
| AI10 | Client has no user yet calls a delegated-only endpoint. | `DENY` or route to proper flow per policy. |
| AI11 | Web app uses app-only token to read unauthorized user objects. | Backend blocks confused deputy/cross-user access. |
| AI12 | OIDC ID token used instead of access token at API. | `DENY`; wrong token purpose rejected. |
| AI13 | App-only token missing required claim/role per issuer contract. | `DENY`/fail-safe, never default `ALLOW`. |
| AI14 | Managed identity token endpoint called by unauthorized workload. | No token issued for target identity. |
| AI15 | Federation assertion has issuer differing from trust policy. | STS/AS rejects exchange. |
| AI16 | Federation assertion has staging subject requesting production role. | `DENY` subject/environment mismatch. |
| AI17 | Federation assertion has wrong audience for STS. | `DENY` audience mismatch. |
| AI18 | Trust policy uses unusually broad repo wildcard. | Risk review detects and requires narrowing. |
| AI19 | K8s pod uses a ServiceAccount different from approved binding. | Cannot receive production credentials. |
| AI20 | K8s ServiceAccount lacks Kubernetes RBAC yet holds a token. | Token does not grant external cluster/API rights. |
| AI21 | New credential works while old credential remains unrevoked. | Do not close rotation; flag residual exposure. |
| AI22 | Old credential revoked while old JWT access token stays unexpired. | Measure RS behavior and handle per revocation SLA. |
| AI23 | Client secret appears in CI logs. | Secret exposure incident/rotation workflow. |
| AI24 | Expired private key or wrong mTLS certificate identity. | Authentication fails with alert. |
| AI25 | Resource Server fails to refresh trust keys after rotation. | Detect, fix key propagation, never disable validation. |
| AI26 | One principal shared between dev and production outside policy. | Detect and split trust/grants appropriately. |
| AI27 | App registration exists without resource owner consent. | Does not automatically hold API permissions. |
| AI28 | One tenant offboards while another still uses the app. | Revoke only the offboarded tenant; preserve valid access. |
| AI29 | Role named Reader is modified to include Export permission. | Detect catalog drift, reassess access. |
| AI30 | App owner hits Leaver while workload remains valid. | Transfer owner, revoke former owner rights, do not blindly delete service. |
| AI31 | App decommissioned while service principal retains grants. | Residual access finding and revoke. |
| AI32 | Service principal deleted while SaaS PAT stays active. | Not `VERIFIED`; remediate local access path. |
| AI33 | Old workload federation subject remains trusted after migration. | Revoke stale trust and verify old exchange returns `DENY`. |
| AI34 | Old credential secret retried after rotation. | Client auth `DENY`; audit does not leak secret. |
| AI35 | Workload uses `assumeRole` to exceed granted scope. | Audit impersonation path, `DENY` if outside policy. |
| AI36 | Bot creates and approves transactions where policy requires independence. | Detect and `DENY` SoD conflict at PEP. |
| AI37 | Policy returns `DENY` yet batch export still writes a file. | `FAIL` no-side-effect; fix missing PEP. |
| AI38 | API returns 503 due to outage on a negative test. | Must not count as verified `DENY`. |
| AI39 | App principal recreated by stale event after decommission. | Idempotency/revision blocks regrant. |
| AI40 | Target lacks grant readback API. | Record `UNVERIFIED`/coverage gap with owner/remediation. |

### How to run tests effectively

1. Choose **positive controls** proving authorized workloads and APIs still function.
2. Verify **trust boundaries** first: issuer, subject, audience, env, tenant.
3. Verify **token validation** at the resource server using dedicated test issuers/keys.
4. Verify **least privilege**: unapproved actions/resources/tenants must `DENY`.
5. Verify **credential lifecycle**: issuance, rotation, old-key revocation, and token expiry.
6. Verify **JML/decommissioning**: old trust and grants do not resurrect.
7. Verify **fault paths**: STS/AS outage, PDP timeout, stale cache, partial connector failure.
8. Record evidence, owner, policy version, and `VERIFIED`/`UNVERIFIED` status.

**HTTP 401/403/404** may be returned per API contract to avoid leaking information; inspect **security decisions, response bodies, and absence of unauthorized effects**, rather than forcing one HTTP status code across all systems.

## 30. Practical scenario: `report-worker` from Joiner to Leaver

### Context and requirements

The Finance team has a nightly job aggregating internal reports. The target resource is **Finance API**, which serves two tenants: VN and SG. The job is only allowed to read **tenant VN financial summaries**; it must not approve payments, view other users' sensitive invoices, or access admin APIs.

The organization runs an IdP/Authorization Server, a production Kubernetes cluster, workload federation, IGA for grant approvals, cloud IAM, a vault, and Finance API auditing.

### Step 1 – Onboard and assign owner

The record contains:

~~~text
Business app ID       = report-worker
Workload principal    = report-worker-prod
Owner team            = finance-reporting
Runtime               = namespace finance-prod / ServiceAccount report-worker
Target resource       = finance-api
Approved action       = reports.read
Approved resource     = tenant-vn, classification INTERNAL
Credential strategy   = workload federation, no app-owned static secret
Security review       = permission scope + trust binding + audit
~~~

The application team and API owner approve the scope above; IAM creates the principal/binding, configures issuer–subject–audience for the exact deployment, and withholds production rights from the staging principal.

### Step 2 – Verify at activation

| Probe | Expected | Why |
| --- | --- | --- |
| Production `report-worker` requests token for Finance API. | `TOKEN ISSUED` if trust is valid. | Workload authenticated with exact issuer/subject/audience. |
| Workload calls `reports.read` for tenant VN. | `ALLOW`. | Approved mission. |
| Same workload calls `reports.read` for tenant SG. | `DENY`. | Tenant isolation. |
| Workload calls `invoice.export`. | `DENY`. | Lacks export permission. |
| Workload calls `payment.approve`. | `DENY`. | Lacks app role/SoD entitlement. |
| Staging job tries to assume production role. | `DENY`. | Trust binding separates environments. |
| CRM API token sent to Finance API. | `DENY`. | Audience/RS verification. |

**Only when both positive and negative tests pass** is the application confirmed to have accurate permissions. Successful token issuance does not replace API authorization.

### Step 3 – Mover: job adds export functionality

Three months later, the team proposes adding `report.export` to send statistical tables to the BI system.

Evaluation:

1. Is raw data export required, or only anonymized aggregates?
2. Which tenant and classification does the export cover; does it include sensitive data?
3. Can an endpoint returning pre-aggregated data be used instead of broad export rights?
4. Do the Finance data owner and BI owner approve?
5. Do the changed role/scope open paths to SG data or admin actions?
6. Is a separate principal needed for export functionality so it can be revoked independently?

**Never automatically append export permissions to the existing `report-worker-prod` role** if scope/risk changes. If approved, update the policy version and rerun the negative test matrix.

### Step 4 – Mover: owner departs

An employee on the Finance team leaves the company while the workload remains valid. IAM:

- Finds personal roles able to edit app registration, trust, grants, or vault/CI/CD.
- Revokes the departing person's permissions and transfers the owner reference properly.
- Evaluates whether credentials need rotation or CI/CD protections updated.
- Does not delete the live principal solely due to one human Leaver.
- Records the new owner, audit trail, and review date.

### Step 5 – Leaver: project closes and app decommissions

When Finance no longer needs `report-worker`:

1. Stop the scheduled job; check dependencies and data retention.
2. Revoke Finance API app grants, service account/bindings, and workload trust.
3. Disable/delete the principal/registration per platform policy.
4. Confirm staging/other principals used by other services still work.
5. Verify old assertions can no longer exchange for new tokens after revocation.
6. Verify unexpired access tokens are blocked by the RS within the accepted SLA.
7. Remove local PATs/secrets or jobs if any were created at targets.
8. Save evidence and mark completion **`VERIFIED`** only after checking mandatory targets.

### Discovering residual access

Suppose the principal was deleted from the IdP, yet a **SaaS PAT** once issued for `report-worker` can still call a Finance legacy export endpoint. The campaign must not be closed as "decommission complete"; this is **residual application access** requiring PAT revocation, usage investigation, and adding the target to inventory.

**Lesson:** application identity requires **governance accountability across its entire lifecycle**, not a client ID created and forgotten when the software stops running.

## 31. Common mistakes with application identity

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using an employee's account/password for a cron job. | Leaver breaks the service or secrets are shared without clear ownership. | Dedicated application principal and proper workload credentials. |
| Assuming `client_id` is a secret. | Allows client impersonation via public ID. | Real client authentication or trust/attestation. |
| Assuming app registration equals granted access. | Confuses trust/consent/permissions; hard to check actual state. | Separate registration, principal, grants, and resource policy. |
| Using an OIDC ID token to call an API. | Wrong token purpose/audience; causes token confusion. | Use an access token meant for the RS and verify audience. |
| Trusting a JWT just because the JSON parses. | Accepts forged claims; bypasses authentication. | Official JWT verifier/introspection and full validation. |
| Failing to check token audience. | Token for another API accesses the wrong resource. | Audience restriction at RS/AS. |
| Failing to constrain tenant/resource under app-only access. | Confused deputy and cross-tenant access. | API enforces business authorization on resources. |
| Granting global admin to every integration. | Huge blast radius upon credential compromise. | Minimal scopes/app roles, tight trust, and owner approval. |
| Sharing one credential across dev and prod. | Low-trust environment compromises production. | Separate principals/credentials/trust by environment. |
| Overly broad wildcard in federation trust. | Any workload/repo/namespace can assume the role. | Bind issuer, subject, `aud`, and production environment. |
| Assuming Kubernetes ServiceAccount grants cloud permissions. | Misconfigured trust or uncontrolled grants. | Separate K8s RBAC, workload assertions, cloud role bindings, and API authz. |
| Treating managed identity as zero credential risk. | Ignores runtime compromise and token theft. | Constrain runtime, trust, TTL, scopes, and monitoring. |
| Storing private keys in repos/container images. | Credentials copied widely, hard to revoke. | Vault/HSM/KMS/secret manager, export limits, and rotation. |
| Rotating a new secret without revoking the old one. | Residual risk remains unchanged. | Bounded overlap and verified old-key `DENY`. |
| Revoking a secret and assuming all access tokens died. | Old JWTs stay valid at the RS. | TTL/revocation/current-state checks per architecture. |
| Deleting the principal immediately when the human owner leaves. | Causes downtime for valid applications. | Transfer owner, revoke old human rights, evaluate rotation. |
| Keeping service principals indefinitely after project closure. | Ghost application identities with residual grants. | Decommission workflow and verified revocation. |
| Ignoring local API keys/PATs in SaaS. | IdP principal deleted while API accepts local tokens. | Multi-source inventory and target readback. |
| Using app-only tokens to substitute for any user's rights. | Low-privilege user invokes broad app functions. | User authorization before app performs delegated calls. |
| Assuming two service accounts guarantee SoD. | One controller may still control both steps. | Inspect effective controllers, impersonation, pipelines, and approvals. |
| Counting principals without evaluating permissions. | One all-powerful principal looks like a lean posture. | Track capabilities/tenants/risk/privilege-hours and audit. |
| Testing only the main API, skipping batch/export workers. | Permissions remain usable via unguarded paths without PEPs. | Test all critical enforcement paths. |
| Counting HTTP 503 as policy `DENY`. | Outage mistaken for security success. | Positive controls and decision evidence. |
| Failing to guard against delayed/replayed events on decommission. | App identity re-granted after deletion. | Revisions, idempotency, and current lifecycle state checks. |

## 32. Secure application identity implementation checklist

1. **Defined purpose:** Every workload/app identity has an application ID, business purpose, and system catalog reference.
2. **Clear owner:** Business/technical owner, incident contact, escalation; no unowned principals.
3. **Proper principal:** No human accounts or arbitrary shared admins for automation.
4. **Environment boundaries:** Dev/staging/prod and tenants separated per risk.
5. **Tight trust bindings:** Issuer, subject, audience, runtime/repository/namespace, and TTL verified.
6. **Credential model:** Prefer short-lived/managed/federated credentials where capable; remaining secrets securely managed.
7. **Credential inventory:** Key IDs, expiry, rotation, owner, storage, compromise indicators, and revoke evidence.
8. **Least privilege:** API scopes/app roles match exact action/resource/tenant; avoid habitual wildcards.
9. **Resource-level authorization:** RS validates tokens and business policies; OAuth issuance alone is insufficient.
10. **Accurate delegation:** Separate app-only from user-delegated; prevent confused deputy/on-behalf-of misuse.
11. **IdP/SSO/OIDC/OAuth mapping:** `client`/`principal`/`issuer`/`aud`/`scope`/`roles` interpreted per trust contract.
12. **SCIM and app-local grants:** Never substitute SCIM success for SaaS/legacy target readback.
13. **Kubernetes/cloud identity:** Separate K8s RBAC, cloud role grants, trust, and API permissions.
14. **SoD:** Humans/tools cannot self-create, self-approve, or hide audit trails across service identities.
15. **Joiner:** Onboarding requires approval, principal creation, trust, grants, and positive/negative tests.
16. **Mover:** Owner, permission, issuer, environment, CI/CD, or credential changes trigger reassessment and removal of old state.
17. **Leaver/decommission:** Remove app grants, trust, keys, sessions/PATs, and principals, and verify targets.
18. **Human owner Leaver:** Never blindly delete valid workloads; transfer ownership and revoke the departing person's access.
19. **Runtime provenance:** Verify the workload runs in the right deployment/trust domain, not just client ID.
20. **Token validation:** Issuer, signature/keys, `alg`, expiration, audience, type, and app grants checked per contract.
21. **Rotation:** Bounded overlap, verified consumer cutover, and old credentials rejected.
22. **Incident response:** Playbook for secret compromise, containment, token/grant review, and recovery.
23. **Audit:** Identity/credential/grant/usage/decommission events logged without secrets.
24. **PEP coverage:** APIs, admin routes, batch jobs, background workers, exports, and downstream paths properly guarded.
25. **Verification:** Separate `REQUESTED`, `APPLIED`, `VERIFIED`; never close on HTTP success without checking effective access.
26. **Coverage gaps:** Unobservable permissions/tokens/legacy targets have an owner, severity, and remediation plan.
27. **Change control:** Role catalogs, trust policies, app registrations, and grants have versioning/approvals/audit.
28. **Continuous review:** Review based on risk, HR events, workload decommissioning, and long-unused permissions.

**Completion criteria:** Application identity must be **authenticated by a trusted source, authorized only for necessary work, owned, and lifecycle-controlled**. For decommissioned applications, termination is considered `VERIFIED` only once critical access paths return denials within approved scope and SLA.

## 33. Self-check questions

**Question 1.** How does application identity differ from user identity?

**Answer:** Application identity represents an application/workload during authentication and authorization; user identity represents a person. A single call may carry both app context and delegated user context, but the two permission sources do not substitute for each other.

**Question 2.** Is Client ID a password protecting an OAuth client?

**Answer:** No. Client ID is typically public and only identifies the client. Confidential clients require a proper authentication/trust mechanism such as mTLS, `private_key_jwt`, client secret, or workload federation per the AS contract.

**Question 3.** Why is app registration insufficient to conclude an application can call the Finance API?

**Answer:** Registration is metadata/configuration. Grants/consent, principal, token audience/scope, and resource-level authorization are what determine what the API actually permits.

**Question 4.** When are Client Credentials used, and do they represent a signed-in user?

**Answer:** Typically used for machine-to-machine confidential clients requiring no user presence. It grants application-level permissions per grant/policy and does not inherently represent user permissions.

**Question 5.** Can an OIDC ID token be used to call a Resource Server?

**Answer:** It should not be. An ID token lets the client verify authentication results; protected APIs require tokens of the right type/purpose, audience, and policy—typically an access token.

**Question 6.** What must match when configuring workload identity federation?

**Answer:** Trusted issuer, subject bound to the exact workload, audience matching STS/AS, expiry, environment/repository/namespace, trust policy, and least-privilege role permissions.

**Question 7.** Does a Kubernetes ServiceAccount automatically allow a pod to access cloud storage?

**Answer:** No. A Kubernetes `ServiceAccount` identifies the workload within the cluster and can be used for Kubernetes RBAC; cloud access requires separate trust/federation and cloud IAM permissions.

**Question 8.** Why should staging and production not share a single service principal?

**Answer:** Staging may operate at a lower trust level; shared credentials/trust can expose production if staging is compromised. Separating principals/trust/grants along risk boundaries reduces blast radius.

**Question 9.** Does an app with `reports.read` scope automatically read all report resources?

**Answer:** No. The Resource Server must still check tenant, classification, owner/resource scope, and other business policies. Scope is one condition, not a replacement for object-level authorization.

**Question 10.** Why does secret rotation not prove old access tokens are invalidated?

**Answer:** Access tokens may have been issued prior to rotation and remain unexpired at the RS. TTL/revocation/introspection/current-state checks per architecture and effective access verification at the PEP are required.

**Question 11.** If the owner of an application identity leaves the company, must the principal be deleted immediately?

**Answer:** Not necessarily. The application may still serve valid business operations. Transfer ownership, revoke the departing person's access, evaluate credential rotation, and review grants.

**Question 12.** Why do two separate service accounts not always guarantee SoD?

**Answer:** If one person/workload can assume both or modify the CI/CD pipeline for both, control remains centralized. Evaluate effective controllers and independent approvals.

**Question 13.** When decommissioning an app registration, why must you also search for PATs/local API keys?

**Answer:** Those credentials may be managed separately by SaaS/legacy targets and are not revoked when the IdP principal is deleted. Check all actual access paths.

**Question 14.** An API returns 503 when testing an old access token after decommissioning. Can you report permissions revoked?

**Answer:** Not yet. That is an availability error, not proof that authorization denied access. Positive controls and negative probes are needed to confirm the resource server is healthy and truly returns `DENY`.

**Question 15.** What indicates an application identity is well governed?

**Answer:** Clear owner/purpose, verifiable trust/credentials, least privilege, environment separation, complete auditing, verifiable rotation/revocation, `ALLOW` for valid app requests, and `DENY` for out-of-scope actions.

---

**Key takeaway:** **Application identity is the software's identity, not a substitute employee account or merely a client ID.** A secure system manages **principals, credentials, trust, OAuth tokens, RBAC/ABAC grants, owners, and access evidence** as objects with distinct lifecycles. Under **application Joiner–Mover–Leaver**, **register properly → grant narrow rights → review/rotate on change → revoke with verification upon decommissioning**, while handling the impact of **owner JML**. The ultimate goal is that legitimate workloads still perform their duties, while **unnecessary or out-of-scope permissions are genuinely blocked at the Resource Server/PEP**, reducing **residual access**.
