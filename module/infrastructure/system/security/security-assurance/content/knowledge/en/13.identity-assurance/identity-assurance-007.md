# Workload identity: assuring identities for applications, services, and automated tasks

An e-commerce system uses `order-api`, `export-worker`, a database, object storage, and a CI/CD pipeline. Services run inside the same Kubernetes cluster, so the development team once assumed "calls from the internal network are trustworthy." Later, a misconfigured workload grabbed a broadly privileged service account token, queried storage, and read another tenant's exported files.

The problem has multiple layers: **which workload is calling**, **what evidence proves it is a registered workload**, **is the credential meant for the right recipient and still valid**, **is the workload authorized for the specific resource/tenant**, and **how do we verify all of that with operational evidence**?

**Workload identity** is how systems represent, issue, verify, and manage **the identity of an executing compute or software entity**: a service, container, pod, VM, job, serverless function, build runner, or automated agent. Workload identity lets systems make machine-to-machine trust decisions without pretending all internal connections are trustworthy.

In the *Identity assurance* chapter of the `SECURITY_SECURITY_ASSURANCE` module, the goal is linking **risks → identity authentication requirements → controls → testing/audits → evidence → remediation and continuous reassessment**. Learning workload identity is therefore not merely generating tokens; the focus is building an **assurance case** for claims about workload identities and permissions across every environment.

> **Remember:** **Workload authentication** answers "Which identity does the caller genuinely hold, according to which trusted source?" **Workload authorization** answers "Is that identity allowed to perform this action on this resource?" Validly signed credentials **do not automatically** prove all workload operations are authorized, or that the workload has not been compromised.

## 1. What is workload identity?

A **workload** is a software entity executing work in a computing environment. It may run continuously like an API service, on a schedule like a cron job, briefly like a CI runner, or spin up/down frequently like an autoscaling pod.

**Workload identity** typically involves three related yet distinct layers:

1. **Identifier (identity):** a designed stable name or attribute—for example, a service account and namespace, a SPIFFE ID, or a cloud role/workload identity.
2. **Authentication proof (credential):** signed token, X.509 certificate with private key, or credential issued to the workload to prove its identity.
3. **Privileges (authorization):** policies deciding which APIs, secrets, queues, or data that identity may access.

Hypothetical example:

```text
Workload            : export-worker of the orders system
Logical identity    : service account report-worker in namespace orders-prod
Credential          : short-lived token or X.509 SVID
Audience / peer     : orders-reports-api
Permission          : report:read within authorized tenant
Trust anchor        : platform issuer/CA and registration/attestation mechanism
Assessment scope    : production, release-X, flow export-worker -> reports-api
```

A service name in logs is not evidence. A container image named `report-worker` does not prove the running workload is an approved build. Conversely, verifying an identity via a token **does not guarantee** the source code is bug-free or the host is uncompromised.

### Terms to distinguish

| Term | Meaning | Common mistake |
|---|---|---|
| **Workload identity** | Identity attached to a software/workload entity | Equating identity with passwords/tokens |
| **Service account** | Account or principal used by software | Assuming every service account is always short-lived |
| **Credential** | Material used to prove an identity assertion | Treating an unexpired token as proof it wasn't stolen |
| **Attestation** | Collecting/checking evidence of workload environment or attributes to support identity issuance | Treating attestation as proof the entire system has no vulnerabilities |
| **Issuer / certificate authority (CA)** | Component authorized to issue tokens/certificates per trust policy | Trusting any signed credential without checking issuer/chain |
| **Audience (`aud`)** | Intended recipient or target system for which the token was issued | Accepting tokens meant for another API |
| **Subject (`sub`)** | Subject described by the token per issuer convention | Trusting client-entered `sub` in requests |
| **Trust domain** | Governance space for identities/trust anchors and related rules | Merging production and development into one trust scope |
| **Authorization policy** | Rules granting access by action/resource/context | Using authentication as a blanket "admin everywhere" pass |
| **Identity lifecycle** | Registering, issuing, using, rotating, revoking, and retiring identities | Forgetting to revoke rights when applications retire |

## 2. Why does workload identity matter to security assurance?

In microservices architectures, requests traverse multiple components. If all services share one API key or trust the internal network blindly, it becomes very hard to know **who did what**, contain blast radius, and revoke privileges when a component is compromised.

Key risks:

- **Static shared secrets:** multiple services share passwords/API keys, hindering attribution and rotation.
- **Overprivileged service accounts:** a report-reading job holds admin rights over entire storage or IAM.
- **Identity spoofing:** clients or workloads forge headers/service names to gain trust.
- **Token replay or token substitution:** a stolen token is reused or sent to another endpoint skipping `aud` checks.
- **Confused deputy:** a privileged service is tricked into acting for a less-privileged caller.
- **Compromised runner/container:** attackers hijack an execution environment and wield the workload's valid credentials.
- **Misconfigured trust:** production accepts identities or credentials from test environments.
- **Stale identities:** a service shuts down yet IAM roles, secrets, or trust relationships persist.
- **Loss of accountability:** inability to trace actions back to the exact workload, version, and deployment source.

### A concrete scenario

`export-worker` needs to fetch report data from `reports-api`. If `reports-api` only checks `X-Service: export-worker`, anyone able to send HTTP requests can write that header. If it checks only a valid issuer-signed token without checking audience, tokens issued for other services can be misused. And even when the token validly identifies the right workload, if the API fails to restrict the job's **tenant**, the worker can be abused to read unauthorized tenant data.

Therefore, assurance must verify **identification, authentication, and authorization paths right at the trust boundaries**.

## 3. Distinguishing human identity and workload identity

| Dimension | Human identity | Workload identity |
|---|---|---|
| **Subject** | Users, staff, administrators, contractors | Services, jobs, pods, VMs, functions, build runners |
| **Initialization** | HR processes, user identification, account onboarding | Workload registration, deployment metadata, cloud/Kubernetes identity |
| **Typical evidence** | Passwordless, MFA, sessions, post-login tokens | X.509, mTLS, OIDC tokens, projected service account tokens, federation |
| **Lifecycle** | Joiner–Mover–Leaver, role changes | Deploy–scale–rotate–revoke–retire, owner changes |
| **Rate of change** | Days to months, occasionally shorter | Seconds/minutes for ephemeral pods/jobs |
| **Privilege approver** | Line managers, data/system owners | Application/technical owners, platform/IAM owners |
| **Prominent threats** | Phishing, session hijacking, excessive privileges | Secret leaks, token reuse, pod/runner compromise, identity spoofing |
| **Critical evidence** | Grant decisions, identity proofing, access reviews | Workload registration, attestation, issuer/CA, token policies, runtime/deploy evidence |

**AAL (Authenticator Assurance Level)** concepts from human authentication standards should not be mechanically applied to workloads as if machines have human MFA. For machines, define explicit criteria for **bootstrap, attestation, credentials, proof of possession, issuers, audiences, authorization, and lifecycles**.

**A workload may act on behalf of a user**, yet the service's identity and the user's identity are two separate subjects. When delegation is required, specify delegated permissions, scopes, lifetimes, originating user, and auditability; never implicitly grant service admin rights to every user-initiated request.

## 4. Architecture model and trust boundaries

Suppose a platform has `frontend`, `order-api`, `export-worker`, a queue, `reports-api`, and a data store.

```mermaid
flowchart LR
    U["User"] --> G["Gateway"]
    G --> API["Order API"]
    API --> Q[("Queue")]
    Q --> W["Export Worker"]
    W -- "Workload credential + job" --> R["Reports API"]
    R --> DB[("Tenant reports DB")]
    W --> OBJ[("Export object storage")]
    IDP["Workload Identity Issuer / Trust Service"] -. "Issues proof per attestation" .-> W
    IDP -. "Trust anchor / verifier config" .-> R
    IAM["Authorization policy / registry"] -. "Allowed workload / tenant scope" .-> R
```

**Boundaries to assess:**

| Boundary | What cannot be blindly trusted | Required checks and evidence |
|---|---|---|
| Gateway → API | User identity and resource permissions | User token validation, object-level authorization |
| API → queue | Producer, tenant/job/approval inside message | Producer IAM, trusted job source, schema, and authorization |
| Queue → worker | Payload may be altered or come from low-privilege producer | Verify job origin, tenant binding, replay/idempotency |
| Worker → reports API | True caller, credentials, and call scope | Workload authentication, issuer/audience/expiry, permissions |
| Reports API → DB | Object/tenant read rights, DB service account | Query/DB policies, least privilege, cross-tenant tests |
| Worker → object storage | Write permissions, download paths, and lifetimes | Workload IAM, storage ACLs/policies, download authorization |
| CI/CD → production | Which artifact/runner may deploy | Workload federation, branch/environment conditions, approvals |

Critical condition: **mTLS can authenticate peers/workloads by design, yet does not automatically grant business privileges**. Similarly, a token with `sub=export-worker` must be verified by the receiver; sending a `sub` string in the payload is not authentication.

## 5. The workload identity trust chain

A trust design can be broken into seven stages. Each stage yields a control and an assurance checkpoint.

```mermaid
flowchart TD
    A["1. Register workload and owner"] --> B["2. Bootstrap + verify attributes / attestation"]
    B --> C["3. Issue short-lived token/certificate"]
    C --> D["4. Workload proves credential to peer"]
    D --> E["5. Peer verifies trust + identity claims"]
    E --> F["6. Authorize by action/resource/context"]
    F --> G["7. Logging + rotation/revocation/reassessment"]
    G --> B
```

### 5.1. Initial registration and provisioning

First, establish **who created** the workload, which app/environment it serves, what identity it runs under, and what resources it needs to call. A basic inventory should capture:

- Application/system owner and technical owner.
- Workload name, namespace/project/account, and environment.
- Workload type: deployment, job, serverless, VM, CI runner.
- Trusted trust domain or issuer.
- Required access rights, resources, audiences, tenant/project scopes.
- Parties authorized to change deployments and identity issuance policies.
- Credential issuance/rotation/revocation mechanisms; review dates and sunset dates if applicable.

Lacking an owner and scope leaves no reliable basis to certify long-term machine identity rights.

### 5.2. Bootstrap: who is trusted initially?

The chicken-and-egg problem: when a workload lacks credentials, **on what basis** does the identity issuer trust it is a registered workload?

Possible bootstrap/attestation sources include:

- Kubernetes service accounts bound to pods by the API server and orchestration attributes.
- Instance identities or metadata protected by cloud providers under their respective models.
- Node/agent attestation via infrastructure-appropriate mechanisms.
- Execution-environment evidence, boot/host integrity, or hardware roots where used.
- Trust established by pipelines and deployment policies, where backed by corresponding evidence.

**Attestation is only as strong as its underlying data and root of trust.** A namespace or label that low-privilege users can freely set is weak evidence of workload legitimacy. If attackers can deploy pods under privileged service accounts, completely valid tokens can still be issued to unintended workloads.

### 5.3. Issuance: granting bounded credentials

Issuers grant tokens/certificates specifying **identity, audience or peer scope, lifetime, keys/signatures**, and necessary attributes. Prefer dynamically issued, short-lived credentials bound to the active workload where supported by the platform.

Avoid passing long-lived secrets via build images, broad environment variables, or repositories when suitable identity federation exists. Still, short-lived credentials **do not prevent** abuse within their active validity window.

### 5.4. Verification: receivers must validate

Receivers must verify credentials against **authoritatively configured** trust anchors and validation rules rather than trusting client headers. For signed tokens, this may require checking allowed signatures/algorithms, issuer, audience, lifetime, `nbf` where present, subject, and appropriate revocation/binding policies.

With mTLS, receivers must trust the right CA/bundle, verify valid unexpired certificates, and check workload identifiers in SANs per convention—not merely proving "the connection is encrypted."

### 5.5. Authorization: only necessary privileges

Once an authenticated workload principal is established, the system must still check:

- Which workload, from which environment/trust domain?
- Which endpoints, methods, and actions are permitted?
- Which tenant or project data may be read/written?
- Can it fetch secrets, publish messages, execute exports/deployments?
- Are permissions bounded by time, job/approval status, and target objects?

**Authentication success ≠ authorization success.** That is a separate claim requiring separate tests and evidence.

### 5.6. Lifecycle and operational evidence

When workloads autoscale, upgrade builds, switch namespaces, change owners, or retire, identities and privileges must be updated. Logs/telemetry must trace principals, endpoints, outcomes, timestamps, and resource contexts without recording raw credentials.

## 6. Common workload identity implementations

| Model | Nature | When suitable | Limits to evaluate |
|---|---|---|---|
| **Kubernetes service account token** | Token for service account identity bound to cluster workloads | Pods calling Kubernetes API or systems trusting configured cluster issuer/tokens | SA rights and pod-creation rights form a boundary; audiences and validators must align |
| **SPIFFE / SPIRE** | Standardized workload identifiers plus attestation/issuance infrastructure | Cross-environment service-to-service needing unified identities | Requires managing trust domains, attestation, agents/CAs, and policies |
| **mTLS with workload certificates** | X.509 certificates for peer authentication and channel protection | Service meshes, internal APIs, or peer workloads | CA trust, SAN identities, key lifecycles, and business authorization handled separately |
| **OIDC workload federation / token exchange** | External issuer tokens exchanged for time-bound credentials per trust policy | K8s/CI/workloads calling cloud APIs without static keys | Issuer/audience/subject conditions and token exchanges must be tightly restricted |
| **Cloud-native workload roles/identities** | Cloud-managed roles/identities attached to VMs/functions/containers | Scoped access to cloud resources | Metadata exposure, trust policies, least privilege, and lifecycles |
| **Static API keys/client secrets** | Shared secrets proving client identity | Legacy systems or constrained integrations | Difficult rotation/revocation, copy risks, lack of granular identity |

Not every organization needs SPIFFE or a service mesh. Select solutions based on **trust boundaries, threat models, platform capabilities, operational responsibilities, and required evidence**. A complex security tool with overly broad trust policies can be weaker than a simpler, tightly governed approach.

## 7. Kubernetes service accounts and projected tokens

In Kubernetes, a **ServiceAccount** supplies identity for processes inside pods interacting with the Kubernetes API and can serve as the basis for other identity integrations. Which service account a workload uses depends on `serviceAccountName` and pod creation policies; cluster permissions depend on **RBAC**, not the service account's name.

### 7.1. Identifiers and namespaces

A service account is generally identified by name **and namespace** within a cluster—e.g., `orders-prod/report-worker`. When consuming tokens carrying `sub`, understand how the issuer formats service accounts and verify tokens originate from the matching trusted cluster/issuer.

**Do not use just the name `report-worker` as a global identifier.** Different clusters/namespaces can share identical service account names under distinct trust domains and privileges. Production and development require policy boundaries even when workload names match.

### 7.2. Pod sample with projected service account tokens

This example creates a service account and explicitly mounts a token carrying a dedicated audience for `orders-reports-api`. This is an **educational manifest**, not a complete production deployment.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-worker
  namespace: orders-prod
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: report-worker-example
  namespace: orders-prod
spec:
  serviceAccountName: report-worker
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.invalid/orders/report-worker:example
      volumeMounts:
        - name: report-api-identity
          mountPath: /var/run/secrets/report-api
          readOnly: true
  volumes:
    - name: report-api-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: orders-reports-api
              expirationSeconds: 3600
```

**Key points:**

- `automountServiceAccountToken: false` suppresses unnecessary default token mounts; the volume is **explicitly** declared for this use case.
- `audience: orders-reports-api` requests a token for a specific recipient; the recipient must also **verify the exact audience**, not merely claim presence.
- `expirationSeconds` expresses the requested lifetime per cluster capabilities/limits; apps must manage token lifecycles rather than assuming immutable tokens.
- Projected tokens are refreshed by Kubernetes per its projection mechanism. Applications should **reload credentials** as needed instead of caching values in memory indefinitely.
- This manifest **grants zero privileges** to the worker on `reports-api`, databases, or object storage.
- Custom token audiences matter only when `reports-api` enforces issuer/signature/audience/subject verification and matching app policies.

**Trust note:** whoever can create/edit Pods or set `serviceAccountName` controls which identity a workload gets. Control RBAC/admission policies, deployment pipeline identities, and pod-level token access. Copied tokens can be replayed during their valid window without appropriate bindings and abuse controls.

### 7.3. Verify reality, not just YAML

A review must verify:

1. The exact service account is attached to the running pod in the right namespace/cluster.
2. RBAC policies restrict Kubernetes API actions as needed.
3. Permissions to create/edit workloads/service accounts and read secrets/tokens are not overly broad.
4. How the receiver checks audience/issuer/subject; ensure unintended clusters aren't trusted.
5. Containers have no paths to read credentials from other pods, hosts, volumes, or logs.
6. Rotation, issuer failures, and token expiration are handled safely.
7. APIs/workers enforce resource/tenant authorization alongside authentication.

A dashboard screenshot of a ServiceAccount is insufficient to prove these points.

## 8. SPIFFE and SPIRE: unified identification across workloads

**SPIFFE** standardizes workload identity concepts across diverse deployment environments. Workloads can receive a URI-formatted **SPIFFE ID**, for example:

```text
spiffe://corp.example/ns/orders-prod/sa/report-worker
```

Here, `corp.example` is an illustrative *trust domain*, while the path expresses the workload name per **organizational convention**. Do not infer universal standard paths across all deployments from one example.

An **SVID (SPIFFE Verifiable Identity Document)** is verifiable proof of a SPIFFE identity, existing as **X.509-SVID** or **JWT-SVID** per use case. Recipients must validate documents against matching trust bundles/validators and **authorize** the identity post-verification.

**SPIRE** is a system implementation issuing/maintaining SPIFFE identities via registration and attestation. The architecture typically involves server and agent components performing node/workload identification, SVID issuance, and trust coordination.

### A simple SVID flow

```mermaid
sequenceDiagram
    participant W as Workload A
    participant AG as SPIRE Agent
    participant IS as Identity/Attestation Service
    participant B as Workload B
    W->>AG: Request SVID via Workload API
    AG->>IS: Node/workload evidence per configured mechanism
    IS-->>AG: Registered identity and valid proof
    AG-->>W: SVID + matching trust bundle
    W->>B: Connect via mTLS or JWT per design
    B->>B: Verify chain/issuer, identity, scope, and policy
    B-->>W: PERMIT or DENY
```

This diagram is a **conceptual model**, not a full depiction of internal ordering or concrete SPIRE configs. Assurance checkpoints include **registration entries, selector/attestation rules, edit privileges over them, CA/trust bundles, SVID lifecycles, and peer policies**.

### Claims never to over-infer

- Holding a SPIFFE ID **does not prove** running code has no vulnerabilities.
- Attestation via trusted metadata **does not replace** business-action checks.
- mTLS between two SPIFFE identities **does not prove** data tenants are permitted.
- Trust domains must not expand arbitrarily; dev/test identities must never inherit prod rights.
- Host/node/agent compromises can undermine identity or credential trustworthiness; assess limits and mitigations.

## 9. OIDC federation and cloud workload identity

Commonly, workloads need cloud resource APIs without storing **long-lived access keys**. **Workload identity federation** helps:

1. Workload runs in an environment with a trusted issuer (Kubernetes, CI provider, or compute platform).
2. Workload receives an issuer-authenticated token/credential carrying subject, audience, lifetime, and claims.
3. Cloud security token service or equivalent **validates** the credential and trust policy conditions.
4. If satisfied, it issues **short-lived, privilege-scoped** credentials for a cloud role/service principal.
5. Workload uses cloud credentials to access exact resources; actions are audited.

```mermaid
sequenceDiagram
    participant W as Build Runner / Workload
    participant I as Trusted OIDC Issuer
    participant STS as Cloud Token Service
    participant API as Cloud Resource API
    W->>I: Obtain token per identity/workflow
    I-->>W: Signed OIDC token with subject and audience
    W->>STS: Token exchange / role assumption
    STS->>STS: Verify issuer, signature, aud, sub, and policy
    STS-->>W: Temporary scoped cloud credential
    W->>API: Invoke action with temporary credential
    API->>API: Authorize per role/resource policy
    API-->>W: Allow / deny
```

**Federation does not mean "any OIDC token is valid."** Trust policies must tightly pin **issuer**, `aud`, `sub`, and provider-specific attributes: repository/workflow/branch/environment/service account/namespace/cluster, etc. Checking only organization names while letting any repo or branch assume production deploy roles breaks trust boundaries.

### CI/CD is a workload identity

Pipelines are not "anonymous users." Build runners or deployment jobs are workloads, often carrying high privileges:

| Action | Identity requirement | Privileges to restrict |
|---|---|---|
| Checkout/test | CI workload granted read rights to needed sources | No production secrets for unit tests |
| Build/scan | Workload executes from controlled workflows/commits | Read only needed dependencies/tools |
| Publish artifact | Identity tied to approved repository/pipeline | Write only to designated registries/projects |
| Deploy staging | Job holds staging environment rights | Cannot assume production roles |
| Deploy production | Job holds matching provenance, approvals, and trust conditions | Deploy rights strictly for target service/environment, short lifetime |

**A validly issued token for an untrusted branch workflow can still be abused** if cloud roles trust all branches. Combine branch/environment protections, workflow edit controls, release approvals, OIDC claim constraints, and source-to-deployment evidence.

## 10. Token/certificate verification and non-skippable checks

Workload authentication is a **security boundary**. If receivers mis-authenticate, all downstream authorization rests on a spoofed identity.

### 10.1. For JWT/OIDC tokens

Receivers must use maintained libraries/validators checking at least applicable attributes:

| Factor | Verification question | Risk if missing |
|---|---|---|
| **Signature/algorithm** | Is signature properly verified and only permitted algorithms allowed? | Forged tokens, algorithm confusion |
| **Issuer (`iss`)** | Does token originate from an issuer trusted for the environment? | Accepts tokens from dev or uncontrolled issuers |
| **Audience (`aud`)** | Is token intended for this exact API/token-exchange service? | Token substitution/confused deputy |
| **Subject (`sub`)** | Does subject match registered workload with safe mapping rules? | Impersonation via similar names/service accounts |
| **Expiry (`exp`)** | Is token unexpired under reasonable clock-skew policy? | Expired credentials reused |
| **Not-before (`nbf`)** | Has token reached valid start time if claim exists? | Premature credentials accepted |
| **Issued-at (`iat`)** | Are issuance-time anomalies detected if checked by policy? | Fails to flag invalid token age/source |
| **Key selection/rotation** | Keys fetched from trusted source, matching issuer, handling rollovers? | Trusts attacker-pointed keys or outages on rotation |
| **Replay / token theft** | Audience binding, short TTL, mTLS/token binding, or replay defenses applied? | Copied valid credentials replayed |
| **Authorization scope** | Post-verification, what actions/resources is identity permitted? | Valid authN yet over-privileged access |

Not every token includes every claim. Validators must follow **actual token profiles and issuer/receiver criteria**. Where present, `jti` can support anti-replay/revocation designs, yet merely seeing `jti` **does not automatically** prevent replay.

**Never hand-roll JWT signature verification** just to avoid dependencies. Code examples here handle authorization *after* a trusted component builds the principal; evidence verification must use vetted, maintained solutions.

### 10.2. For X.509 and mTLS

Typically verify:

- Peer certificate chains to the **exact trust bundle/CA**, unexpired and policy-compliant.
- Workload identity sits in an **appropriate SAN** (e.g., URI SAN for SPIFFE ID); do not blindly trust CN or arbitrary client strings.
- Private keys are governed and accessible solely within intended workload scope.
- Mutual authentication truly occurs when **mTLS** is required, not merely server-side TLS.
- Policies specify **which endpoints/resources are permitted** after verifying peer identity.
- Rotation/expiry/revocation and trust bundle incidents are handled/monitored.

Even when mTLS authenticates Service A, Service B must still verify **action, audience/peer scope, environment, and tenant**. Encrypted TLS traffic does not mean business payloads are authorized.

### 10.3. Trust policies and verification keys

Never accept request-supplied URLs/JWKS/issuers as arbitrary trust sources. Trust roots and mapping policies must be managed by authorized personnel with reviews and tests on config edits. Verify that **key rotation** never causes silent fail-open or prolonged unnoticed validation failures.

## 11. Authenticated workload is not yet an authorized workload

Post-authentication, receivers often construct a **verified workload principal** holding proven or corroborated attributes:

```text
principal:
  trustDomain: corp.example
  namespace: orders-prod
  serviceAccount: report-worker
  environment: production
  audience: orders-reports-api
  tenantScope: tenant-A
  permissions: [report:read]
  expiresAt: <verified token/credential expiry>
```

This is a **logical representation**. `tenantScope` and `permissions` may need fetching from **authoritative registries or policies**, not necessarily embedded inside tokens. Never trust them simply because clients supply them in JSON or headers.

### Three checks to distinguish

1. **Authentication:** credential comes from a trusted issuer/trust domain and identifies the workload.
2. **Authorization:** is the workload permitted to call `readReport` on Tenant A's reports?
3. **Business authorization / delegation:** does the report belong to an approved job, and is the initiating user authorized?

A worker holding `report:read` for Tenant A **must not** swap `tenantId=tenant-B` in requests to read Tenant B. If a worker applies broad "read any tenant" privileges to arbitrary user requests, it becomes a **confused deputy**.

### Protecting identity propagation

When gateways/service meshes inject identity headers, apps may trust them only when mechanisms ensure **header provenance and integrity** (e.g., blocking direct paths, stripping untrusted headers, authenticating proxies/sidecars, or signed tokens). Client-sent `X-Workload-Id: report-worker` headers are not identity proof.

## 12. Java 17: checking authorization after workload authentication

The example below illustrates an **authorization policy** class in `orders-reports-api`. `VerifiedWorkload` represents an outcome **already verified by a separate validator**, never an object deserialized directly from HTTP bodies or headers.

It permits only `report-worker` in the exact trust domain/namespace/environment to read **same-tenant** resources with matching audience and privileges. `PII`-classified resources require an extra specific permission.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

record VerifiedWorkload(
        String trustDomain,
        String namespace,
        String serviceAccount,
        String environment,
        String tenantId,
        String audience,
        Instant expiresAt,
        Set<String> grants) {}

record ReportResource(
        String id, String tenantId,
        String environment, String classification) {}

public final class WorkloadPolicy {
    private WorkloadPolicy() {}

    public static boolean mayRead(
            VerifiedWorkload caller,
            ReportResource report,
            Instant now) {

        if (caller == null || report == null || now == null
                || caller.expiresAt() == null
                || caller.grants() == null) {
            return false;
        }

        // Identity values must originate from a trusted validator/registry.
        if (!"corp.example".equals(caller.trustDomain())
                || !"orders-prod".equals(caller.namespace())
                || !"report-worker".equals(caller.serviceAccount())
                || !"production".equals(caller.environment())
                || !"orders-reports-api".equals(caller.audience())) {
            return false;
        }

        // Expires at exact expiresAt timestamp.
        if (!now.isBefore(caller.expiresAt())) {
            return false;
        }

        // Report tenant must come from authoritative resource storage.
        if (report.id() == null || report.id().isBlank()
                || caller.tenantId() == null
                || caller.tenantId().isBlank()
                || !Objects.equals(caller.tenantId(), report.tenantId())
                || !Objects.equals(
                        caller.environment(), report.environment())) {
            return false;
        }

        if ("PII".equals(report.classification())) {
            return caller.grants().contains("report:read:pii");
        }
        if ("INTERNAL".equals(report.classification())) {
            return caller.grants().contains("report:read");
        }
        return false;
    }
}
```

**Meaning and limits:**

- Strings like `corp.example`, `orders-prod`, and `report-worker` are **fictional demo policy values**, not to be hardcoded as shown in real systems. Production uses governed, versioned policy engines/configs.
- This class **does not verify JWT signatures, token binding, certificates, or CA validity**. Those checks must finish at the trust boundary before constructing `VerifiedWorkload`.
- `grants` requires a trusted permission source; client-declared permissions create vulnerabilities.
- `ReportResource.tenantId` must come from verified report records, never requester input.
- Real systems must inspect requests/jobs, authorize before side effects, guard cache/storage access, and cover queue paths.
- Even when a service can read PII, **job/user delegation** and data purpose checks may still be required before returning data.

### JUnit 5: critical negative cases

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Instant;
import java.util.Set;
import org.junit.jupiter.api.Test;

class WorkloadPolicyTest {
    private static final Instant NOW =
            Instant.parse("2026-11-28T00:00:00Z");

    private static VerifiedWorkload worker(Set<String> grants) {
        return new VerifiedWorkload(
                "corp.example", "orders-prod", "report-worker",
                "production", "tenant-A", "orders-reports-api",
                NOW.plusSeconds(900), grants);
    }

    private static ReportResource internalReport() {
        return new ReportResource(
                "report-42", "tenant-A", "production", "INTERNAL");
    }

    @Test
    void allowsExpectedWorkerForItsTenant() {
        assertTrue(WorkloadPolicy.mayRead(
                worker(Set.of("report:read")), internalReport(), NOW));
    }

    @Test
    void deniesCrossTenantEvenWithValidServiceIdentity() {
        var otherTenant = new ReportResource(
                "report-43", "tenant-B", "production", "INTERNAL");
        assertFalse(WorkloadPolicy.mayRead(
                worker(Set.of("report:read")), otherTenant, NOW));
    }

    @Test
    void deniesWrongAudience() {
        var wrongAudience = new VerifiedWorkload(
                "corp.example", "orders-prod", "report-worker",
                "production", "tenant-A", "different-api",
                NOW.plusSeconds(900), Set.of("report:read"));
        assertFalse(WorkloadPolicy.mayRead(
                wrongAudience, internalReport(), NOW));
    }

    @Test
    void deniesDevIdentityOnProduction() {
        var devWorker = new VerifiedWorkload(
                "corp.example", "orders-dev", "report-worker",
                "development", "tenant-A", "orders-reports-api",
                NOW.plusSeconds(900), Set.of("report:read"));
        assertFalse(WorkloadPolicy.mayRead(
                devWorker, internalReport(), NOW));
    }

    @Test
    void deniesExpiredCredential() {
        var expired = new VerifiedWorkload(
                "corp.example", "orders-prod", "report-worker",
                "production", "tenant-A", "orders-reports-api",
                NOW, Set.of("report:read"));
        assertFalse(WorkloadPolicy.mayRead(
                expired, internalReport(), NOW));
    }

    @Test
    void requiresSeparatePermissionForPii() {
        var piiReport = new ReportResource(
                "report-pii", "tenant-A", "production", "PII");
        assertFalse(WorkloadPolicy.mayRead(
                worker(Set.of("report:read")), piiReport, NOW));
        assertTrue(WorkloadPolicy.mayRead(
                worker(Set.of("report:read:pii")), piiReport, NOW));
    }

    @Test
    void deniesMissingInputAndPermission() {
        assertFalse(WorkloadPolicy.mayRead(
                null, internalReport(), NOW));
        assertFalse(WorkloadPolicy.mayRead(
                worker(Set.of()), internalReport(), NOW));
    }
}
```

**These unit tests only verify demo method logic**, not that a real cluster issues tokens properly, the API verified cryptographic credentials, or `mayRead` is called on every access path. **Integration/security tests** must simulate authenticated requests, wrong issuers, wrong audiences, expired tokens, spoofed headers, queue paths, and cross-tenant calls, while verifying **no data or side effects leak**.

## 13. Lifecycle: from workload creation to identity revocation

Workloads may be short-lived, yet roles/IAM/trust policies can persist for years. Thus, manage the **machine identity lifecycle**, not just credential rotation.

| Stage | Tasks | Required evidence |
|---|---|---|
| **Register / onboard** | Assign owner, trust domain, workload selector, environment, least privilege | Workload inventory, approvals, mapping policy |
| **Provision / bootstrap** | Verify platform/node/pod, issue identity per approved rules | Attestation rules, issuer config, issuance events |
| **Deploy / activate** | Bind exact service account/role to real workload | Manifests, image provenance, runtime metadata |
| **Authenticate / authorize** | Receiver validates credentials and decides per action/resource | Token/peer tests, policy reviews, audit events |
| **Rotate / renew** | Refresh tokens/certs, safely update trust bundles/keys | Rotation logs, expiry alerts, canary/negative tests |
| **Change / scale** | Verify namespaces, service accounts, audiences, tenants, rights when scaling or switching envs | Deployment diffs, IAM reviews, updated inventory |
| **Suspend / revoke** | Halt new issuance, revoke rights, invalidate sessions/tokens, or alter trust policy per design | IAM/registration changes, retests, impact records |
| **Retire** | Delete/disable identity, secrets, roles, registrations, and storage access | Decommission tickets, effective-access checks |
| **Recertify** | Confirm owner, purpose, and privileges remain needed | Access review decisions, scope, justification |

**Distinguishing rotation from revocation:** issuing new credentials does not necessarily invalidate old ones immediately. For already-issued tokens, immediate revocation may need extra mechanisms (policy updates, severing access, token-state checks, rotating trust anchors, or waiting out expiry per model), depending on token type and issuer/verifier capabilities. **Never promise instant revocation for self-contained JWTs** if the system validates only signatures and `exp`.

### Responding to credential exposure

1. Identify affected identity, audience, permissions, and exposure timestamp.
2. Restrict or isolate affected paths per incident response procedures.
3. Disable trust/roles, revoke credentials, or shorten usage windows per platform capabilities.
4. Inspect logs and detect anomalous activity during the exposure window.
5. Rotate/reissue with root-cause remediation: block log/build leaks, fix RBAC, harden runners.
6. Retest and update risk registers, control evidence, owners, and assurance conclusions.

Short-lived tokens are a **window-reduction measure**, not an absolute guarantee against hijacking.

## 14. Threat modeling workload identity with STRIDE

| STRIDE | Scenario at identity boundary | Controls to check | Tests/evidence |
|---|---|---|---|
| **S – Spoofing** | Workload spoofs headers/service name, fakes issuer, or reuses another service's token | Verify issuer/subject/audience, mTLS peer identity, trust policies | Invalid issuer, wrong subject, spoofed header tests |
| **T – Tampering** | Modifying claims/mapping configs or altering artifacts/manifests to gain privileged roles | Signature validation, protected configs, RBAC, build provenance | Policy diff reviews, deploy audits, negative tests |
| **R – Repudiation** | Cannot tell which workload ran an export/deploy | Workload identity in audit trails, correlation/job IDs | Log completeness and credential/subject traces |
| **I – Information disclosure** | Tokens leaked in logs, env vars, or images; accessing other tenants' data | Credential hygiene, least privilege, data-level authz | Secret scans, token exposure reviews, cross-tenant tests |
| **D – Denial of service** | Issuer/CA/identity provider breaks; failed token renewals halt system | HA, cache/renewal design, retries/backoff, safe degradation | Failure simulations, rotation/expiry tests |
| **E – Elevation of privilege** | Creating pods with privileged service accounts, CI assuming prod roles under wrong conditions | RBAC/admission control, OIDC trust claims, SoD/JIT | Pod/runner RBAC reviews, wrong branch/namespace tests |

### Weaknesses never to overlook

**Metadata service / token endpoints:** On some platforms, workloads retrieve credentials from metadata endpoints. If apps have SSRF or other workloads can hit out-of-scope endpoints, credentials can be stolen. Review isolation, metadata access policies, IAM scoping, and anti-SSRF controls per platform model.

**Sidecar/service mesh:** A proxy may authenticate peers, yet the app still needs business permission checks. Ensure ingress passes through enforcement points with no uncontrolled internal ports or bypasses.

**Namespace/cluster confusion:** Service accounts sharing names across clusters do not share identities. Trust policies must separate trust sources, environments, and rights; never assume shared clusters mean shared tenants.

**Confused deputy in exports:** A worker holding `data:read-all` must not turn that into cross-tenant read access for arbitrary users/jobs. Bind jobs to trusted requesters/tenants/approvals and verify at execution points.

**Compromised workloads:** Hijacked workloads wield real credentials. Identity assurance distinguishes and bounds rights, yet must combine with runtime hardening, detection, least privilege, isolation, and incident response.

## 15. Control mapping: from risk to testing

Example for `export-worker`:

| Risk / requirement | Control | Enforcement point | Required tests | Suitable evidence |
|---|---|---|---|---|
| `RISK-WI-01`: spoofed worker identity | `CTRL-WI-01`: issuer/subject/audience verification | Reports API or identity-aware proxy | Wrong issuer/sub/aud, expired, tampered tokens | Validator config, negative tests |
| `RISK-WI-02`: dev workload takes prod rights | `CTRL-WI-02`: environment-scoped trust policy | STS/IAM, gateway, API | Dev issuer/namespace cannot assume prod role | Federation policy, IAM reviews |
| `RISK-WI-03`: overprivileged service account | `CTRL-WI-03`: least privilege & workload ownership | Cloud IAM, Kubernetes RBAC, app policy | Unauthorized actions/resources, role recertification | Effective policy, approvals, reviews |
| `RISK-WI-04`: token leak or reuse | `CTRL-WI-04`: short-lived credentials & controlled access | Issuer, pod/runner, verifier | Expired/replay/failure modes and leak checks | Token configs, rotation tests, logs |
| `RISK-WI-05`: cross-tenant data export | `CTRL-WI-05`: tenant/job authorization | Export worker + Reports API + storage | Cross-tenant API/queue/download tests | Integration reports, code/DB policy reviews |
| `RISK-WI-06`: identity unrevoked on retire | `CTRL-WI-06`: identity lifecycle | Inventory, IAM/registry, decommission | Deactivated identity/token/role unusable | Termination records, effective-access checks |

**Verification timing and scope** matter as much as control type. Checking roles in test does not prove production policies match; a JWT validation unit test does not prove workers export only authorized tenants' data.

### Mapping to standards/frameworks

Resources like NIST CSF, NIST SP 800-53, ISO/IEC 27001/27002, or technology guides help select controls. When mapping, record **source, edition, verified clauses, applicability scope, and equivalence rationale**. Never assign clause numbers or claim "compliance" merely for having workload identity. Depending on the source, requirements may span account governance, credential management, monitoring, authorization, and periodic reviews—**no single short-lived token satisfies them all**.

## 16. Designing assessments and negative tests

An assurance test suite should verify **authorized paths**, **denied paths**, **lifecycle incidents**, and **bypass attempts**.

| Test ID | Scenario | Expected outcome | Evidence |
|---|---|---|---|
| `TEST-WI-01` | Valid workload, issuer, audience, rights, and tenant | Permitted granted action within scope | Authn/authz integration tests |
| `TEST-WI-02` | Invalid signature or untrusted issuer token | Rejected before business logic | Validator tests, issuer trust configs |
| `TEST-WI-03` | Valid token meant for another API (different `aud`) | Rejected at non-target peer | Audience negative tests |
| `TEST-WI-04` | Expired token or future `nbf` | Rejected per time policy | Expiry/not-before tests |
| `TEST-WI-05` | Spoofed `X-Workload-Id` header | No privilege escalation, no authn bypass | Spoofing tests via gateway |
| `TEST-WI-06` | Dev pod/other namespace using same SA name | Granted no production privileges | Wrong environment/subject tests |
| `TEST-WI-07` | Workload with valid credentials lacking permission | Action/resource denied | Authorization tests |
| `TEST-WI-08` | Worker reads another tenant's resource | Returns no data and generates no cross-tenant files | Cross-tenant end-to-end tests |
| `TEST-WI-09` | Workload retired/role revoked | Cannot keep exercising rights post-revocation per design | Effective-access retests, token lifecycle |
| `TEST-WI-10` | Token/certificate renewed/rotated | Continues working with new credentials; old handled properly | Rotation tests, logs |
| `TEST-WI-11` | Issuer/CA outage or key rollover | No fail-open; handles per availability and security design | Controlled failure-mode/chaos tests |
| `TEST-WI-12` | CI job from unpermitted branch/workflow | Cannot assume production role | OIDC trust policy + negative CI tests |
| `TEST-WI-13` | Identity mapping changed post-deploy | Policies/evidence updated, no leftover permissions | Drift detection, config and runtime reviews |
| `TEST-WI-14` | Tokens appearing in logs/build artifacts | No credential disclosure; detected if present | Logging reviews, secret detection checks |

For production infrastructure scenarios, tests must be **authorized and safely designed**, avoiding user disruption or secret leaks in test logs. For failure/chaos tests, staging/canary environments paired with relevant production config evidence can substitute for risking broad outages.

**Passing tests look beyond HTTP status.** An API returning `403` after enqueuing a job or creating sensitive files still fails the control.

## 17. Claim – Argument – Evidence for workload identity

In security assurance, conclusions must state **exact claims** backed by arguments and evidence.

| Element | Example at `reports-api` |
|---|---|
| **Claim** | Within the assessed release/scope, only registered, authorized workloads read report data belonging to the exact tenant |
| **Argument** | Credentials issue solely per attestation/trust policy; peers validate issuer/identity/audience/expiry; authorization enforces tenant/permissions; queue/storage paths cannot bypass |
| **Evidence: registration/issuance** | Workload registry, owners/approvals, issuer/CA settings, bootstrap/attestation policies |
| **Evidence: implementation** | K8s manifests/IAM/mTLS/OIDC validator configs, code reviews, release artifacts |
| **Evidence: functional tests** | Negative token/peer tests, cross-tenant integration tests, CI reports |
| **Evidence: operating** | Issuance/rotation events, workload auth failures, IAM change history, runtime logs |
| **Assumptions** | Trusted issuers and CAs, protected pod/runner policies, accurate identity metadata |
| **Limitations** | Legacy services using static API keys or exporter routes unassessed |
| **Conclusion** | Pass/fail/inconclusive within scope, detailing residual risks and specific findings |

A `PASS` on token validation does not fully prove "only Tenant A sees Tenant A data," because that requires separate **authorization tests and data-flow evidence**.

### Three levels of effectiveness to evaluate

1. **Design effectiveness:** does the chain identity/bootstrap/issuer/verification/authorization address the threat model if run as designed?
2. **Implementation effectiveness:** are Kubernetes/IAM/federation, trust bundles, validators, and policies accurately configured in the target environment?
3. **Operating effectiveness:** during the assessment period, did controls operate properly, did credentials rotate/revoke, and were policy drift and exceptions handled?

A ServiceAccount snapshot at quarter-end does not prove it held least privilege **throughout the quarter**. A staging integration test does not prove production accepted/rejected credentials accurately last period. Explicitly state which claim each evidence piece supports.

## 18. Workload identity assurance record template

The YAML below is a **recording template**, not evidence that any real system passes. Replace placeholders with genuine references when governing systems.

```yaml
identity_assurance_id: "WI-ASSURE-007"
module: "SECURITY_SECURITY_ASSURANCE"
workload:
  name: "report-worker"
  type: "kubernetes-pod"
  application: "orders"
  environment: "production"
  namespace: "orders-prod"
  owner: "<application-owner>"
  technical_owner: "<platform-owner>"
  registry_reference: "<approved-workload-registration>"
identity:
  trust_domain: "corp.example"
  service_account: "report-worker"
  issuer: "<verified-issuer>"
  subject: "<expected-subject>"
  accepted_audience: "orders-reports-api"
  credential_type: "<projected-jwt-or-x509-svid>"
  bootstrap_attestation: "<approved-mechanism>"
  issuance_evidence: "<issuance-record>"
  trust_policy_version: "<policy-version>"
authorization:
  allowed_actions: ["report:read"]
  tenant_scope: ["tenant-A"]
  allowed_resources: ["reports-api"]
  production_role: "<approved-workload-role>"
  expiration_and_revocation: "<policy-reference>"
risks:
  - id: "RISK-WI-01"
    scenario: "Workload impersonation or wrong-audience token"
  - id: "RISK-WI-05"
    scenario: "Valid workload identity used for cross-tenant export"
controls:
  - id: "CTRL-WI-01"
    owner: "<identity-platform-owner>"
  - id: "CTRL-WI-05"
    owner: "<report-api-owner>"
assessment:
  scope: ["worker -> reports-api", "reports-api -> tenant data"]
  assessed_release: "<release-or-digest>"
  evaluated_at: "<ISO-8601>"
  methods: ["configuration-review", "negative-integration-tests"]
  test_ids: ["TEST-WI-02", "TEST-WI-03", "TEST-WI-08"]
  evidence_refs:
    - "<validator-config-review>"
    - "<ci-test-report>"
    - "<deployment-linked-runtime-evidence>"
  conclusion: "PENDING"
  limitations:
    - "Legacy export path not yet assessed"
operations:
  credential_rotation_check: "<evidence-or-pending>"
  lifecycle_recertification: "<access-review-reference>"
  last_owner_confirmation: "<date>"
  retired_at: null
findings:
  - "<open-finding-id-or-none>"
residual_risk:
  owner: "<authorized-risk-owner>"
  decision_ref: "<approved-decision-or-pending>"
next_review: "<date>"
reassessment_triggers:
  - "Issuer, trust domain, service account or namespace change"
  - "New tenant flow, workload role, CI pipeline or incident"
```

Control records should also note **issuer/trust policy version**, because changing trust relationships can invalidate old conclusions. Never place real tokens, private keys, passwords, or personal data in YAML or tickets.

Fields like `PENDING` or `limitations` must not be scrubbed to turn reports green. **Workload identity assurance must remain honest about scope and evidence sources.**

## 19. Sample finding: CI workload can assume production role from out-of-scope branch

Suppose a repository contains a build workflow. The cloud role's trust policy for production deploys verifies the right OIDC issuer yet **accepts overly broad repository subjects**; jobs on unapproved branches can also obtain temporary production credentials.

| Element | Illustration |
|---|---|
| **Finding ID** | `FND-WI-007` |
| **Criteria** | Only approved deployment workflows from permitted environments/revisions may obtain production deploy rights |
| **Condition** | Federation trust policy fails to restrict branches/environments/workflow subjects adequately within governed scope |
| **Evidence** | Policy review, claim-contract check, and authorized negative CI test |
| **Risk** | Unapproved code or jobs can gain production release/data-read rights |
| **Root cause to verify** | Overly broad policy mapping or unreviewed edits when CI provider/workflows changed |
| **Owner** | Platform/IAM and CI/CD management team |
| **Remediation** | Tighten issuer/audience/subject conditions, protect workflows and approval rights, bound roles |
| **Verification** | Unauthorized workflows denied, authorized workflows succeed, production config verified |
| **Residual risk** | Runner rights, artifact provenance, and secrets in older workflows still need assessment |

**Do not conclude a finding is fixed merely upon opening a policy pull request.** Reconcile deployed trust policies, rerun authorized negative tests, inspect effective role privileges, and verify related paths.

If suspected credential abuse occurred, escalate via incident response rather than filing only a hardening ticket.

## 20. Governance, ownership, and recertification

Workload identities are numerous and fast-changing, easily becoming "orphan accounts." An assurance program must divide responsibilities:

| Role | Responsibility |
|---|---|
| **Application/workload owner** | Defines purpose and needed permissions, approves changes/retirement |
| **Platform/Kubernetes owner** | Secures orchestration, service accounts, node/pod trust, token projection, admission/RBAC |
| **Identity/PKI/Federation team** | Manages issuers, CAs, trust policies, registrations, key rotation, and revocation |
| **Developer/Tech Lead** | Uses credentials with matching audiences, protects tokens, implements authorization and tests |
| **Cloud/IAM owner** | Bounds role trust, permissions, federation conditions, and audits |
| **AppSec/Security architecture** | Threat modeling, trust-boundary reviews, control design, and negative-test guidance |
| **Risk owner** | Decides residual risk/exceptions within authority |
| **Auditor/Assurance assessor** | Evaluates evidence, scope completeness, operating effectiveness, and remediation |

### Recertification for workload identities

Recertification must check:

- Does the service still exist? Who is the owner?
- Does the workload match the right namespace/project/environment/issuer?
- Do IAM permissions and trust policies still align with app scope?
- Are there duplicate identities or needlessly long-lived credentials?
- Have branches, pipelines, image provenance, or deployment policies changed?
- Is there operational evidence of rotation/revocation?
- Is the workload retired while roles/secrets/registration entries persist?

**Never use "machine accounts have no line manager, so skip recertification."** Assign reviews to technical/application owners with independent oversight commensurate with risk.

## 21. Continuous assurance and operational metrics

A sound identity setup can degrade when issuers, clusters, namespaces, cloud roles, images, or API audiences change. Treat workload identity as a lifecycle control: **design → implementation → continuous monitoring → reassessment**.

| SDLC / operations | Activity needed | Evidence |
|---|---|---|
| **Threat modeling** | Identify trust boundaries, workload calls, token/credential threats | DFDs, abuse cases, risk-to-control mappings |
| **Design review** | Issuer/subject/aud rules, attestation, least privilege, and fail-safes | Architecture and policy reviews |
| **PR / Coding** | No hardcoded secrets, audience-pinned credentials, principal/tenant checks | Code reviews, unit/negative tests |
| **CI / Build** | Protect OIDC trust/runners/releases, scan secrets and configs | Policy diffs, CI logs, provenance |
| **Pre-release** | Test wrong issuer/aud/sub, wrong env, missing roles, cross-tenant | Release-linked integration tests |
| **Production** | Monitor token issuance/auth failures, rotations, IAM drift, unusual access | Audit events, alerts, access reviews |
| **Incident / decommission** | Revoke/rotate, update trust, verify access gone | IR records, effective-access retests, inventory updates |

### Useful metrics, without over-interpretation

| Metric | Meaning | Limitations |
|---|---|---|
| **Identity inventory coverage** | Share of in-scope workloads with verified IDs and owners | Inventories may omit shadow workloads |
| **Short-lived credential adoption** | Usage of time-bound, dynamically managed credentials | Short-lived credentials can still be abused while valid |
| **Least-privilege review completion** | Workload permissions/trust policies reviewed periodically | Completed reviews do not guarantee policies actually narrowed |
| **Invalid issuer/aud rejection coverage** | Flows/endpoints with negative auth validation tests | Test coverage differs from system-wide effectiveness |
| **Credential rotation/revocation success** | Lifecycle mechanisms verified under chosen conditions | Does not prove every incident resolves instantaneously |
| **Open privileged workload findings** | Open risks tied to high-privilege identities | Must categorize by impact and assets |
| **Unowned or stale workload identities** | Machine identity governance debt | Some rare DR identities have valid reasons to exist |
| **Verified workload authorization coverage** | Critical paths holding in-scope authN + authZ evidence | Must consider freshness, evidence quality, and side paths |

Define **denominators, scope, periods, data sources, and VERIFIED criteria** before reporting percentages. For example, "95% of workloads use short-lived tokens" does not mean "95% of the system is safe," especially if the remaining 5% are runners holding production-wide deploy rights.

## 22. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Same VPC/cluster means services are trustworthy." | Network locality proves neither identity nor privileges |
| "Container name or `X-Service` header suffices for authentication." | Credentials from trusted sources must be verified |
| "A decodable JWT means authenticated." | Decoding does not verify signatures/issuers/audiences |
| "mTLS is enabled, so skip authorization." | Peer authentication does not determine resource/tenant rights |
| "Kubernetes service accounts have access to all APIs." | Kubernetes RBAC and application IAM/policies are separate layers |
| "Short-lived credentials cannot be stolen." | Exposed tokens remain usable until expiration |
| "Having a SPIFFE ID proves a workload isn't compromised." | Identity and attestation are scoped, not blanket security guarantees |
| "Token audience doesn't need checking." | Skipping audience checks enables wrong-recipient token misuse |
| "Federation eliminates all IAM risks." | Overly broad trust policies still grant valid credentials to unintended workloads |
| "Dev and prod share a service name, so they share a role." | Separate issuers, trust domains, namespaces, environments, and policies |
| "Valid workload identity means read access to all tenants." | Resource-level authorization and business delegation are still required |
| "Rotating credentials revokes old tokens." | Old credentials can remain active depending on verifier/issuer design |
| "Java policy unit tests prove real tokens are validated." | Policy unit tests cannot replace crypto/issuer/integration tests |
| "Shutting down a service auto-removes privileges." | IAM roles, registrations, static secrets, and trust links can persist |
| "All green dashboard rows equal full assurance." | Trace back to scope, tests, evidence, timing, and limitations |

## 23. Case scenario exercise

A company uses Kubernetes, CI OIDC federation, and cloud storage. `invoice-exporter` runs in namespace `billing-prod`, calls a reports API, and stores files. After a change, the company finds:

- The same service account is shared by `invoice-exporter` and `debug-job`.
- The reports API verifies JWT signatures yet skips checking `aud`.
- CI workflows on experimental branches can obtain production deploy roles.
- The object storage IAM role can read every tenant.
- Short-lived tokens are properly issued yet frequently appear in debug logs.
- The assurance report contains only an IAM screenshot and policy unit test results, yet still marks `PASS`.

**Tasks:**

1. Distinguish **identity**, **credential**, **authorization**, and **trust anchor** in this scenario.
2. Identify **trust boundaries** across pods, issuers, reports API, CI/STS, and storage.
3. Analyze at least four **risk scenarios** using STRIDE or privilege abuse.
4. Propose controls for **issuer/audience**, separating service accounts, federation, storage scoping, and token protection.
5. Design **negative tests**: wrong audience, wrong branch, cross-tenant, and `debug-job` impersonation.
6. Write a **scoped assurance claim** and list missing evidence before reaching a conclusion.
7. If tokens leaked, what **response, revocation/rotation, and post-audit** steps are needed; what are the limits of self-contained JWTs?

**Self-check hint:** Do not fix only Java logic. Separate `debug-job`'s identity/policy, check `aud` at APIs, tighten CI trust policies, narrow object storage rights, and strip tokens from logs. Authorization function unit tests neither prove live infrastructure checks signatures/provenance nor substitute for integration tests across data paths. Signed credentials can still be replayed within validity windows without suitable limits/defenses.

## 24. Checklist for designing and assessing workload identity

- [ ] Defined **workload, owner, purpose, environment, and trust domain**; maintained inventory and sunset policies.
- [ ] Separated **logical identity**, credentials, attestation, and authorization.
- [ ] Identified **trust boundaries** across workloads, issuers/CAs, verifiers, STS, APIs, and resources.
- [ ] Allowed only properly registered/attested workloads to obtain matching identities/credentials.
- [ ] Never granted privileges based on container names, internal IPs, or self-declared client headers.
- [ ] Verified exact issuers/CAs, signatures/chains, `aud`, `sub`, lifetimes, and profile conditions.
- [ ] Used short-lived credentials and governed rotation/revocation; avoided confusing rotation with revocation.
- [ ] Bounded service accounts, workload roles, secrets, queues, storage, and IAM via **least privilege**.
- [ ] Isolated **development/staging/production** with matching trust/policies/permissions.
- [ ] Protected bootstrap paths and abilities to create pods, swap service accounts, or edit federation/CI policies.
- [ ] For mTLS/SPIFFE, inspected peer identities, trust bundles, and app-side authorization separately.
- [ ] For OIDC federation, tightened issuers, audiences, subjects, and provider-specific workflow/namespace/branch conditions.
- [ ] For multi-tenant APIs, enforced **resource/tenant/job delegation** even for authenticated workloads.
- [ ] Protected credentials from logs, images, repositories, and improper metadata access.
- [ ] Tested valid, wrong issuer/audience/subject, expired, replay, wrong environment, and unauthorized resource cases.
- [ ] Proved rejections neither leak data nor produce side effects in HTTP, queues, or batch/exports.
- [ ] Tied evidence to issuer/trust policy versions, commits/builds, environments, releases, and timestamps.
- [ ] Separated **design, implementation, and operating effectiveness**; recorded limitations and `INCONCLUSIVE` when evidence is missing.
- [ ] Established owners, recertification, decommissioning, incident response, and verification of effective revocation.
- [ ] Set reassessment triggers when issuers, CAs, namespaces, clusters, CI/CD, cloud roles, tenants, or APIs change, or upon findings.
- [ ] Assurance conclusions state only **what was verified in scope**, never inferring absolute safety from one valid token.

**Remember:** **Workload identity** establishes **which workload is requesting an action**, what evidence supports that identity, and which privileges are permitted. A credible `SECURITY_SECURITY_ASSURANCE` program must verify **registration/attestation → credential issuance → peer authentication → resource authorization → operations/rotation/revocation → evidence → findings/remediation → reassessment**. **Accurate identity is only a necessary condition; accurate privileges and operational effectiveness evidence justify sound assurance conclusions.**
