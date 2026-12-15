# Service identity – Assuring the identity of services and workloads

## Learning objectives

After this lesson, you will be able to:

- Explain **service identity** (service/workload identity) and distinguish it from user accounts, service names, credentials, service accounts, access rights, and identity evidence.
- Analyze the **trust chain** from an actually running workload to its issued identity, presented tokens/certificates, verifying service, and authorization decision.
- Compare common mechanisms: static secrets/API keys, mTLS with short-lived certificates, OAuth 2.0 client credentials, OIDC/workload identity federation, Kubernetes ServiceAccounts, and SPIFFE/SPIRE identities.
- Design the lifecycle—**provisioning – binding – use – rotation – revocation – retirement**—for non-human identities, following least privilege and environment isolation.
- Identify risks such as **service impersonation, token theft, confused deputy, wrong audience usage, overly broad IAM permissions, and misconfigured trust**, along with corresponding controls.
- Build **security requirements, positive/negative tests, evidence registers**, and assurance arguments to verify identities in production environments.
- Evaluate real-world scenarios with Java/Spring Boot apps and Kubernetes workers, tying identity verification to cross-tenant security, auditing, and continuous remediation.

## 1. What is service identity?

**Service identity** is the identity a system assigns and uses to recognize **a service, process, workload, or software agent** when that agent interacts with other resources or performs a privileged action. In distributed systems, callers are not always human users; they may be Kubernetes pods, virtual machines, batch jobs, queue workers, serverless functions, CI pipelines, or partner systems.

For example: `report-api` receives a report export request and dispatches a job to `export-worker`. The worker needs to read the exact report data, generate a CSV, and write the file to object storage. Databases/storage should not accept every request merely because it originates from an internal subnet. They need to know **which workload is calling** and **what permissions that workload holds**.

In the **SECURITY_SECURITY_ASSURANCE** module, a service is considered to meet security objectives only when there is **verifiable evidence** of its identity, authentication mechanism, effective permissions, and actual operation: from risk scenarios, security requirements, controls, and testing to auditing, findings, and remediation. "Created a ServiceAccount" does not mean "proven the service is properly authenticated and permission-bounded."

### Distinguishing five commonly conflated concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Service/workload** | Executing software component | `export-worker` pod running in namespace `reporting` |
| **Service identity** | Logical identifier meaningful to trust systems | SPIFFE URI, cloud IAM principal, workload identity in IdP |
| **Credential** | Evidence/capability helping a workload prove its identity | Private key, certificate, bearer token, signed assertion |
| **Authentication** | Process of verifying credentials/identity against trust policy | Resource server checks JWT signature, issuer, audience, and expiry |
| **Authorization** | Decision on which actions may execute on which resources | Worker can write to bucket A but cannot read bucket B |

**DNS names, IPs, hostnames, namespaces, or labels are not authentication evidence by themselves.** An attacker can spoof an `X-Service-Name: export-worker` header, alter DNS, run a process in a privileged network zone, or compromise a workload. Identity must be **verified via a trusted mechanism**, and authorization must be checked separately.

**Having a valid token does not automatically mean authorization is granted.** A validly signed access token intended for another service (wrong `aud`) must not be accepted. A valid token for `report-api` carrying only read permission is insufficient to trigger an export or read another tenant.

### How service identity differs from user identity

User identities typically tie to humans and HR lifecycles, and may involve MFA, manager approvals, and session management. Service identities tie to **workloads and machine-to-machine purposes**, generally needing automated, short-lived, rotatable credentials without manual intervention and controlled by environment. Never use employee accounts or shared passwords to "represent a system" when dedicated identity solutions apply.

In **service acting on behalf of a user** scenarios, **two identities** usually need to be distinguished:

- **Caller workload identity:** which service is calling another service.
- **End-user identity/context:** which user initiated the task, and what they are permitted to do on which objects.

A service allowed to make internal calls **must not automatically inherit privileges of other users**, nor skip tenant checks just because workload authentication passed.

## 2. Identity model and assurance levels

An assigned identifier must have an **issuing/asserting subject** and a **source of trust**. Each service identity can be described by these attributes:

| Attribute | Question | Illustration |
| --- | --- | --- |
| **Principal ID** | What stable, unique identifier does the trust system recognize? | `spiffe://prod.example/reporting/export-worker` |
| **Workload owner** | Which team owns the code, runtime, and permissions? | Reporting team |
| **Environment / boundary** | Does the identity belong to production, staging, dev, or a partner? | Production cluster, reporting namespace |
| **Issuer / trust authority** | Who has authority to issue credentials asserting this identity? | Workload IdP, cluster issuer, trust domain |
| **Credential type** | How is it proven? | X.509 SVID, JWT/OIDC access token |
| **Audience / relying party** | To which target system is the credential intended to be presented? | `report-job-api` or defined STS |
| **Validity / renewal** | What are credential lifetimes, revocation, and rotation rules? | Short-lived credentials, automatic renewal |
| **Effective permissions** | Which actions, on which resources, under what conditions are allowed? | `storage:write` on one service's prefix |
| **Attestation basis** | On what evidence does the platform grant identity to the workload? | Pod/ServiceAccount/node/metadata bindings per policy |
| **Evidence / review** | How is proper runtime usage proven? | Sanitized token claims, policy snapshots, negative tests |

**Identity assurance level** is not synonymous with key length or having certificates. An identity can be signed with a strong algorithm yet issued to **any pod** due to a flawed attestation policy. In that case, the system verifies signatures well while **verifying the wrong eligible subject**.

A complete argument should answer:

1. **Right workload receives identity?** Bootstrap, attestation, ownership, separation.
2. **Right credential from trusted issuer?** Trust roots, signing keys, TLS/JWKS trust, lifetime, and algorithms.
3. **Right recipient and context?** Audience, environment, tenant, and token purpose.
4. **Right permissions for specific action?** Principal-to-role/resource policy, conditions, and explicit denies.
5. **Maintained accurately over time?** Rotation, revocation, drift, logging, incidents, and deployment changes.

## 3. Attack surface of service identity

Workload identity risks often surface where credentials are issued, stored, presented, or evaluated.

| Risk scenario | Condition/weakness | Consequence | Control to consider |
| --- | --- | --- | --- |
| Static token leaked from repository | Secret committed or baked into image | Service impersonation across environments | Workload federation, short-lived credentials, secret scanning |
| Shared service account | Multiple pods/jobs share one identity and broad policy | Cannot distinguish usage sources, large blast radius | Dedicated identity per workload/environment, least privilege |
| API trusts client headers | Unauthenticated `X-Service-Name`/`X-Tenant-ID` | Outsiders spoof services or tenants | Authenticate at trust boundary, strip untrusted headers |
| JWT checks signature but skips `aud` | Token meant for service A sent to B | Token substitution/confused deputy | Audience validation, receiver-side authorization |
| Overly broad issuer trust | Accepts tokens from unpermitted tenants/clusters | External workloads impersonate inside system | Tight issuer/trust-domain policies, explicit trust mapping |
| Loss of key/cert control | Private key copied or cert excessively long-lived | Impersonation during validity window | Key management, short TTLs, rotation, revocation response |
| Wildcard cloud IAM permissions | Worker has read access to unneeded data | Workload compromise → broad data leak | Resource scoping, deny tests, IAM reviews |
| Credentials/roles unrevoked on decommission | Old service retired yet principal remains usable | Lingering entry point | Lifecycle inventory, remove trust/roles/grants, revoke tests |
| Identity granted via untrusted labels | Pod can self-assign labels to obtain strong identity | Escalation from low-privilege workload | Trusted attestation attributes, admission, and policy ownership |
| Log pipeline loses service auth sources | Machine-to-machine actions untraceable | Inability to investigate, false assurance | Audit events, end-to-end ingestion/alert tests |

**Do not infer from "running inside a private cluster" that services are safe.** Attackers may compromise a pod, developer credentials, CI pipelines, or a low-privilege service; internal paths and trust boundaries must be treated as real attack surfaces.

## 4. Data flow and trust boundaries in a Java system

Consider a multi-tenant report export flow:

~~~mermaid
flowchart TD
    U["Tenant A/B User"] --> GW["API Gateway"]
    GW --> API["Spring Boot report-api"]
    IDP["User IdP / OAuth authorization"] --> API
    API --> Q["Export Job Queue"]
    Q --> WORKER["export-worker in Kubernetes"]
    K8S["ServiceAccount + projected token"] --> WORKER
    WORKER --> STS["Workload federation / STS"]
    STS --> IAM["Cloud workload principal + scoped role"]
    IAM --> DB[("Report database")]
    IAM --> STORE[("Object Storage")]
    WORKER --> INTERNAL["report-job-api / internal service"]
    CA["Service issuer / trust roots"] --> INTERNAL
    WORKER --> LOG["Audit and security telemetry"]
    INTERNAL --> LOG
~~~

A real deployment may not include every component above; the diagram only **illustrates distinct authentication and authorization points**.

### Boundaries to protect

| Trust boundary | What changes across it | Assurance question |
| --- | --- | --- |
| Client → API gateway | Requests enter from external users/clients outside trust zone | Who authenticates users, where are permissions checked, are headers trusted? |
| API → queue | User-initiated action becomes an async job | Who may publish; does job hold trustworthy tenant/owner data? |
| Queue → worker | Message becomes a privileged workload action | Does worker verify input/owner, scoped per job? |
| Worker → issuer/STS | Workload requests credentials or token exchange | What attestation does issuer check; what are audience and TTL? |
| Worker → database/storage | Machine identity used to access data | Is IAM enforced by action/resource/tenant? |
| Worker → internal API | Receiving service decides whether to trust caller | Are JWT/mTLS validated, bound to right workload, AuthZ enforced? |
| CI/CD → Kubernetes/deployment | Code, images, and configs enter runtime | Who can alter images, ServiceAccounts, policies, or token mounts? |
| Runtime → logging | Security events stored as evidence | Are logs complete, token-free, and auditable? |

### Do not confuse user identity with worker privileges

`report-api` can confirm User A is allowed to export Report R of Tenant A and create a job carrying the **authorized result ID**. The worker must verify job provenance, scope, and tenant/job ownership bindings per design; never trust an arbitrary `tenantId` or `reportId` from a message while skipping authorization.

Service identity verifies **who the worker is**; business authorization verifies **whether this worker is permitted to perform this specific action on behalf of this user**. These are two independent, complementary controls.

## 5. Authentication models and credential issuance mechanisms

There is no single mandatory mechanism for all systems. Choose based on environment, trust boundaries, platform capabilities, data types, risk levels, and operational requirements.

| Method | Identification mechanism | Advantages | Limits/risks |
| --- | --- | --- | --- |
| **Static API key/secret** | Proving possession of secret value | Easy integration with legacy systems | Easy to copy/leak; hard to trace when shared, complex rotation |
| **Mutual TLS (mTLS)** | Both ends authenticate certs and private keys in TLS handshake | Peer auth and channel protection, suited for M2M | Requires PKI/rotation; valid cert does not automatically grant resource rights |
| **OAuth 2.0 client credentials** | Client receives access token from authorization server | Tokens scope audience/permissions and lifetimes by design | How client authenticates to server must still be secure; does not verify workload if using shared secret |
| **Workload identity federation** | Source issuer token/assertion trusted by receiver and exchanged for scoped credentials | Reduces distributing long-lived cloud keys | Misconfigured issuer/audience/subject trust can open broad access |
| **Kubernetes ServiceAccount token** | Token signed for ServiceAccount identity in cluster | Supports projected short-lived tokens with explicit audience | Not automatically a cloud access token; one SA can serve multiple pods |
| **SPIFFE/SPIRE** | Establishes workload identity and issues X.509/JWT SVIDs per trust domain and attestation | Consistent workload IDs, supports mTLS/JWT in distributed systems | Requires proper trust, attestation, issuance policy, and ops setup |
| **Managed workload identity** | Platform attaches identity to workload/compute resource | Avoids static keys and integrates IAM | Must understand actual resource-to-principal mapping, rights, and boundaries |

**Adding authentication layers does not guarantee least privilege.** A worker with valid mTLS and tokens can still leak data if its IAM role allows `storage:*` across all buckets.

### 5.1. Trust level of API keys

API keys are usually **bearer secrets**: anyone holding a valid value can use it within permitted scope. If required for compatibility, enforce:
- Separate keys per integrating system/partner and environment.
- Minimal action/resource scope, expiration, and rotation/revocation.
- Storage in a proper secret manager—never in repositories, logs, URLs, or images.
- Owner/team accountability, distinguishing test from production.
- Monitoring anomalous usage and testing invalidation of old keys.

Never share one key across all workers and treat audit events as evidence capable of distinguishing individual workloads.

### 5.2. mTLS and limits of certificate-embedded identity

In mTLS, the receiving service validates certificate chains against appropriate trust roots and peer certificates; **authorization** must then map a verified attribute (SAN, SPIFFE ID, or designated identity) to action/resource policies.

Inspect: which issuers/trust domains are trusted; workload identifier inside the cert; lifetimes, EKUs/attributes; privilege mappings; key/cert re-issuance; whether any paths accept traffic without mTLS; and whether fallbacks or proxy termination strip peer identity.

If TLS terminates at a proxy, backend apps **must not trust client-supplied headers describing peer identity**. Design verifiable, protected trust and identity forwarding between proxy and backend; passing mTLS at a proxy does not automatically make all downstream APIs pass.

### 5.3. OAuth2/OIDC and service tokens

When a service needs an access token, it may use organization-approved client authentication flows or **workload federation** instead of static secrets. OAuth2 client credentials fit certain M2M flows; however, **OIDC ID tokens** and **OAuth2 access tokens** serve different purposes and must not be swapped arbitrarily.

- **ID token:** asserts an authentication event to an appropriate OIDC **relying party**; not meant by default as a credential to call arbitrary APIs.
- **Access token:** used to request access to a resource server within defined scopes, audience, lifetimes, and constraints.
- **Federation assertion:** token issued by a trusted identity source, exchangeable at an STS or trust system for target resource credentials; never treat it as a cloud key directly without the exchange/authorization step.

Trust must be built on **specific issuers and token types**, not merely "we have a JWT," since JWT is a format and dictates no policy on its own.

## 6. Bootstrap chain and workload attestation

A foundational problem: **how does the issuer know who deserves a service identity before the workload holds a credential?**

A **bootstrap trust** mechanism typically relies on runtime/platform attributes and deployment workflows:

1. The system creates a workload per approved deployment: image, namespace, ServiceAccount, or instance identity.
2. The runtime/platform supplies **contextual evidence**: node, Pod, account, service identity, or short-lived assertion.
3. The issuer/STS/agent checks evidence against **trust configuration** and issuance policies.
4. If satisfied, it issues credentials bounded by audience, validity, and identity claims.
5. The relying party validates the credential and **makes its own authorization decision**.

~~~mermaid
sequenceDiagram
    participant W as Workload
    participant P as Platform identity source
    participant S as Issuer / STS
    participant R as Resource service
    W->>P: Request assertion for workload context
    P-->>W: Signed, audience-scoped short-lived assertion
    W->>S: Present assertion for exchange / credential request
    S->>S: Verify issuer, subject, trust mapping, policy
    S-->>W: Scoped credential / access token
    W->>R: Call API with credential
    R->>R: Verify signature, issuer, audience, lifetime
    R->>R: Authorize by principal/action/resource
    R-->>W: Allow or deny
~~~

This diagram shows **one federation implementation pattern**; mTLS/SPIFFE or managed identity systems follow different detailed sequences.

### Avoid "self-declared label identity"

If any pod can add a `app=payment` label and receive the `payment-prod` principal, that label **is insufficient as trustworthy evidence**. Determine who has authority to create/modify workloads, namespaces, ServiceAccounts, attestation policies, projected tokens, and issuer configs.

**Attestation does not prove images/code are benign.** If CI/CD is compromised and deploys malicious code under a trusted ServiceAccount, the workload can still obtain a valid identity. Identity assurance must pair with **software supply-chain controls, artifact provenance, admission policies, RBAC, and CI/CD protections**, depending on the risk model.

### Assessing common-cause failures

A compromised issuer, cluster CA, or token-signing key can impact **multiple services simultaneously**. Assess trust domain breadth, revoke/rotate speed, anomaly detection, environment isolation, and issuer outage plans. A dashboard showing 50 services hold valid tokens does not prove those services are independent against a **shared compromise**.

## 7. JWT service tokens: non-negotiable checks

When using JWT bearer tokens for M2M, resource servers must validate tokens against **approved token types and trust contracts**, rather than merely reading Base64-decoded claims.

| Check group | Objective | If omitted |
| --- | --- | --- |
| **Signature and trusted keys** | Token issued by trusted issuer using allowed algorithm | Attackers self-sign tokens or use untrusted keys |
| **Issuer (`iss`)** | Token issued by the exact permitted party | Accepts tokens from other clusters/tenants/IdPs |
| **Audience (`aud`)** | Token intended for the receiving resource server | Token substitution: token A used at B |
| **Expiration (`exp`), validity (`nbf`)** | Token within valid window per clock-skew policy | Expired or not-yet-valid credentials accepted |
| **Subject / principal mapping (`sub` and custom claims)** | Caller identifier aligns with issuer convention | Confuses workloads, users, environments, or services |
| **Scope/permission** | Actor holds rights for requested action | Read token used for write actions |
| **Token type / usage** | Distinguishes ID tokens, service assertions, and access tokens | Accepts wrong credential type at API |
| **Trust context / binding** | Checks whether policy demands mTLS/PoP or tenant/resource constraints | Copied bearer tokens can be replayed |
| **Revocation/change handling** | How system handles revoked privileges and live tokens | IAM revoked yet old access tokens keep granting rights |

**Never treat fields sent outside the token as trusted truth.** For example, client-supplied `X-Tenant-Id`, `X-Role`, or arbitrary claims unbacked by a trusted issuer can be forged. If using headers from a gateway, lock down direct paths, strip client-set/overridden headers, and verify backend trust relationships.

### Audience, issuer, and subject answer three distinct questions

- `iss`: **Who issued it?**
- `sub` or defined identity claim: **Which subject does the token describe?** Semantics must follow issuer contract.
- `aud`: **Who is this token intended for?**

Even when all three are valid, the API must still decide **"Is this principal permitted to perform this action on this object?"**. Never check service identity merely by comparing a string inside the request body.

### Bearer-token replay and mitigations

A JWT can carry a valid signature, matching audience, and active lifetime yet **have been copied from a compromised workload**. Relying parties struggle to distinguish originals from copies with pure bearer tokens.

Risk-based options include: short lifetimes and rotation; runtime token protection; egress limits; narrow scopes; sender-constrained tokens or mTLS/proof-of-possession where infrastructure supports; anomalous usage detection; and credential revocation/trust update workflows. **Audience validation alone does not stop replay against that same valid audience.**

## 8. Kubernetes ServiceAccounts and workload federation

A Kubernetes `ServiceAccount` provides an identity tied to an account inside a namespace. A Pod can be configured to use a ServiceAccount; tokens are issued by the platform and can be **projected** with defined audiences and expirations.

### Design rules

- Issue **dedicated ServiceAccounts per workload/task group** when permission boundaries differ; do not default to `default`.
- Lock down Pod creation/modification and **ServiceAccount assignment**; anyone able to run a Pod under a privileged ServiceAccount can exploit that identity.
- Restrict Kubernetes RBAC for ServiceAccounts; never grant `cluster-admin` to normal workers.
- Mount tokens only to processes truly needing them, specifying **intended recipient audiences**. Disable automounting if the app does not need Kubernetes API tokens.
- If tokens federate with cloud, configure **trust mappings (issuer, audience, subject, and namespace/ServiceAccount conditions)** at the receiver; Kubernetes tokens do not automatically become cloud credentials.
- Design for rotation/renewal: applications must reload updated credentials rather than assuming token files never change.
- Separate production and non-production identities/trust, restricting cross-environment calls.

### Illustrative YAML for audience-projected tokens

This example only shows creating a Pod with a ServiceAccount and projected token **for workloads needing credential exchange**. It is not a full vendor STS config or production policy:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-worker
  namespace: reporting
---
apiVersion: v1
kind: Pod
metadata:
  name: export-worker-example
  namespace: reporting
spec:
  serviceAccountName: export-worker
  automountServiceAccountToken: false
  volumes:
    - name: workload-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: "workload-sts.example.internal"
              expirationSeconds: 3600
  containers:
    - name: worker
      image: "registry.example.invalid/report/export-worker:example"
      volumeMounts:
        - name: workload-identity
          mountPath: /var/run/workload-identity
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
~~~

**Interpreting the example's limits:**

1. Audience must match the **party actually validating the token** and federation policy—never use placeholder values in production.
2. Projected ServiceAccount tokens expire and are refreshed by Kubernetes projection mechanisms; apps must handle changing tokens. `3600` seconds is illustrative only.
3. `automountServiceAccountToken: false` prevents default mounts, while the Pod explicitly mounts the **declared projected token volume** as shown.
4. The `:example` image tag and ServiceAccount name do not prove image trustworthiness or adequate workload privileges; real workflows must verify provenance/deployment, IAM, issuer configs, admission, and concrete policies.
5. Token files must be protected—never logged externally or sent to unapproved audiences.
6. In certain cloud models, token exchange, binding ServiceAccounts to cloud IAM roles, or webhook injection use distinct configs; **do not infer cloud permissions from this YAML**.

### When to use federation?

Federation is valuable when workloads need external resources without scattering **long-lived credentials** into Pods, secret stores, or CI. Still, inspect **trust between cluster issuer and receiving system**, IAM role mappings, connection privileges, lifetimes, failure handling, and environment boundaries.

If mappings trust **any ServiceAccount in any namespace** to assume production data-reading roles, federation reduces static key risk while creating **overly broad authorization risk**. Strong identity recognition cannot fix overly permissive IAM policies.

## 9. SPIFFE/SPIRE, mTLS, and cross-platform identification

SPIFFE defines a standardized workload identity format and model, commonly featuring a **SPIFFE ID** URI:

~~~text
spiffe://example.org/reporting/export-worker
~~~

An **SVID** (*SPIFFE Verifiable Identity Document*) is verifiable proof of a workload identity, commonly formatted as **X.509-SVID** for mTLS or **JWT-SVID** for appropriate cases. SPIRE is an implementation supporting attestation and SVID issuance based on attestation configs.

### Essential considerations with SPIFFE

- **Trust domain:** which authorities and trust roots does the system accept?
- **Registration/attestation:** what conditions qualify a workload for a SPIFFE ID?
- **Identity mapping:** which services may hold which IDs, in which environments/namespaces?
- **Credential lifecycle:** how are keys/certificates/tokens re-issued and rotated?
- **Authorization:** which IDs does the receiver permit for which actions/resources—not merely "same trust domain"?
- **Federation:** across multiple trust domains, who trusts which domain under what policy?

For instance, two workloads holding valid certificates in the same trust domain **do not automatically have rights to call all of each other's APIs**. mTLS authenticates peers and secures channels; services still need authorization by principal and action.

**Assurance caution:** Attestation via Pod/node selectors, labels, or metadata is only as strong as the trustworthiness and edit permissions of those attributes. Using SPIFFE/SPIRE does not automatically block workload compromises, CI compromises, or privileged insiders.

## 10. Authorization by service identity: separating principal and business context

Immediately after authenticating a service, the API must make an authorization decision. A useful conceptual model is:

\[
\text{Allow} =
\text{AuthenticatedCaller}
\land \text{PermittedAction}
\land \text{PermittedResource}
\land \text{ContextConditions}
\]

This is a **logical representation**, not a formula replacing a policy engine. Concrete conditions include environment, tenant, request origin, time, risk signals, delegated permissions, and resource owner.

### Naming a service is not an authorization policy

Suppose `export-worker` holds `scope=reports.write` yet must act on `tenant-A` for an approved job. The API must verify:

- Which caller identity, and does the token carry `aud=report-job-api`?
- Does the scope permit the corresponding action?
- Is the resource/job within the workload's assigned scope, and does the **originating user's tenant** align?
- Could input data be tampered with via the queue or client?
- Are job owner bindings, expiry, idempotency, and anti-replay checks needed?
- Is the worker's IAM/storage role scoped strictly to required read/write resources?

A **confused deputy** occurs when a privileged service performs an unintended action for a less-privileged actor because it insufficiently validates requests or context. Verify **both caller identity and privileges of the represented actor/context** right across trust boundaries.

### Policies easily missed in layered systems

| Layer | Can check | Cannot replace |
| --- | --- | --- |
| Network/mTLS | Peer, allowed connection, channel service identity | Object-level and tenant permissions |
| Gateway | Tokens, routes, rate limits, certain scopes | Authorization inside jobs/workers when alternate call paths exist |
| Application | Actions, roles, object owners, tenants/contexts | Direct storage/database IAM permissions |
| Cloud IAM/resource policy | Workload principals, resources/actions, conditions | Business permissions of the end user initiating jobs |
| Queue/consumer | Producer identity, message integrity, job authorization | API permission checks for external users |
| Monitoring | Actions, abuse, and policy edits | Preventive controls if impact occurs before alerts |

Having "a gateway validating JWTs" does not let workers trust all internal messages, nor justify granting `storage:*` to every service.

## 11. Java/Spring Boot: validating inbound JWTs for source and audience

A Spring Boot 3 / Spring Security 6 resource server can validate JWT bearer tokens for an **internal API**. The example below illustrates **RS256 signatures from trusted JWKS, issuer, audience, token lifetime, and scopes**; URLs and audiences are fictional learning data.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class WorkloadApiSecurity {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.POST, "/internal/report-jobs/**")
                    .hasAuthority("SCOPE_reports.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    JwtDecoder jwtDecoder() {
        // The two URLs below are illustrative: must come from
        // approved trust configuration/JWKS metadata.
        String issuer = "https://identity.example.invalid/workloads";
        String jwkSetUri = "https://identity.example.invalid/keys";
        String expectedAudience = "report-job-api";

        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(jwkSetUri)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            if (jwt.getAudience().contains(expectedAudience)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Invalid audience", null));
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience));
        return decoder;
    }
}
~~~

### What exactly does this example prove?

- Accepts only JWTs verified using keys from the **configured trusted JWKS** and selected algorithm in the example, checking issuer, audience, and timestamps per validator.
- Route `POST /internal/report-jobs/**` requires `SCOPE_reports.write` authority per default mapping for matching scope claims.
- Other routes are denied via `anyRequest().denyAll()`, except the illustrative health endpoint.

**Insufficient to consider a complete production application:**

1. Issuer/JWKS URLs, accepted algorithms, key rotation, network egress, and trust stores must match the real system's issuer configuration.
2. Must validate **exact access token type** and workload identity via issuer-defined claims. Scope alone does not ensure only `export-worker` may call.
3. Spring Security requires resource server dependencies and proper app configs; the snippet assumes dependencies exist.
4. `permitAll()` on health is illustrative; production must consider ingress/network exposure and response content.
5. CSRF/session policies must match the app model; never blindly disable protections without knowing clients.
6. Behind a proxy, never trust unauthenticated identity headers.
7. Must verify **object, tenant, and job** privileges in the business layer. `SCOPE_reports.write` does not prove a worker may create jobs for another tenant.
8. Never decode Base64 to trust claims; verify via resource server or equivalent trusted components.
9. Bearer tokens can be replayed before expiry if stolen; consider narrow scopes, short lifetimes, network restrictions, sender constraints, or mTLS per threat model.

### Service identity must tie to explicit policies

Suppose only registered workloads may submit jobs. After JWT authentication, the authorization layer can check **issuer-assured principal/claims**, scopes, service registries, and tenant/resource rights—never relying solely on `scope` or a request-body string.

Example policy checker (`callerPrincipal` must come from a **trusted authenticated context**, not client headers):

~~~java
import java.util.Set;

public final class ServiceJobPolicy {
    private static final Set<String> APPROVED_CALLERS =
        Set.of("reporting/export-worker", "reporting/scheduled-export");

    public boolean maySubmitJob(
            String callerPrincipal,
            Set<String> validatedScopes,
            String requestedTenant,
            Set<String> permittedTenants) {

        return APPROVED_CALLERS.contains(callerPrincipal)
            && validatedScopes.contains("reports.write")
            && requestedTenant != null
            && permittedTenants.contains(requestedTenant);
    }
}
~~~

This is **illustrative logic**, not a JWT validator. `permittedTenants` must also come from trusted policy/data, never from a caller-submitted tenant list. In real projects, identities/claims follow issuer conventions and versioned policies rather than hardcoded allowlists bypassing change management.

## 12. Example tests for service policy and verification outcomes

These unit tests only verify decision logic after another component has **verified** identity and scopes:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Set;
import org.junit.jupiter.api.Test;

class ServiceJobPolicyTest {
    private final ServiceJobPolicy policy = new ServiceJobPolicy();

    @Test
    void approvedWorkerMaySubmitInPermittedTenant() {
        assertTrue(policy.maySubmitJob(
            "reporting/export-worker",
            Set.of("reports.write"),
            "tenant-A",
            Set.of("tenant-A")));
    }

    @Test
    void unknownServiceCannotReuseScope() {
        assertFalse(policy.maySubmitJob(
            "unknown/service",
            Set.of("reports.write"),
            "tenant-A",
            Set.of("tenant-A")));
    }

    @Test
    void validServiceCannotCrossTenantBoundary() {
        assertFalse(policy.maySubmitJob(
            "reporting/export-worker",
            Set.of("reports.write"),
            "tenant-B",
            Set.of("tenant-A")));
    }

    @Test
    void readOnlyScopeCannotSubmitJob() {
        assertFalse(policy.maySubmitJob(
            "reporting/export-worker",
            Set.of("reports.read"),
            "tenant-A",
            Set.of("tenant-A")));
    }
}
~~~

**These unit tests do not verify JWT issuer/audience, Kubernetes/STS trust, or cloud IAM.** They cover only application policy logic. Concluding a service identity is secure requires integration and runtime tests with signed tokens from suitable test issuers, resource servers, network policies, and effective permissions.

### Test plan aligned with security requirements

| Test ID | Scenario | Expected result |
| --- | --- | --- |
| **SID-T01** | Valid workload uses access token with right issuer, audience, scope | Permitted to call right API/action per policy |
| **SID-T02** | Missing token or invalid signature | Denied before business processing |
| **SID-T03** | Token with valid signature yet wrong `aud` | Rejected by resource server |
| **SID-T04** | Token from untrusted issuer/cluster | Rejected, never mapped to privileged principal |
| **SID-T05** | Expired or not-yet-valid token | Rejected per time policy |
| **SID-T06** | Valid caller lacking required scope/action | Denied at authorization |
| **SID-T07** | Tenant A worker requests Tenant B job | Denied; no cross-tenant data created |
| **SID-T08** | Spoofed service name, role, or tenant headers | Does not alter authenticated identity/permissions |
| **SID-T09** | Bypassing ingress/gateway via internal port | Access blocked or still enforces authN/authZ by design |
| **SID-T10** | Presenting Kubernetes token to API outside its audience | Rejected as wrong-purpose access token |
| **SID-T11** | Revoking identity/role or stopping workload | New privileges and old credentials handled per documented policy |
| **SID-T12** | Rotating signing keys/certificates | New credentials work; old ones expire per approved plan and limits |
| **SID-T13** | Cloud IAM role reads out-of-scope bucket B | Effective permission or test request must deny |
| **SID-T14** | Log collector/issuer/STS unavailable | Appropriate fail-safe/failure mode; outage detected and escalated |
| **SID-T15** | Upgrading deployment and ServiceAccount binding | Running identity matches right principal/role without unintended trust widening |

Tests must be **authorized**, avoiding real credentials in logs or reports. When running negative access tests in production, use dedicated test identities/resources without disrupting service.

## 13. Lifecycle of service identities and credentials

Service identity does not end once a token is issued. Without lifecycle management, stale accounts, wildcard roles, and unrevoked credentials accumulate over time.

~~~mermaid
flowchart LR
    I["Request + owner + purpose"] --> A["Approve and create principal"]
    A --> B["Bind workload and least privileges"]
    B --> C["Issue short-lived credential"]
    C --> D["Use + authN/authZ + logging"]
    D --> E["Renew / rotate / monitor"]
    E --> D
    D --> R["Change / revoke / compromise"]
    R --> X["Revoke trust/permissions and retest"]
    X --> Z["Decommission + destroy credentials + evidence"]
~~~

### 13.1. Onboarding / enrollment

Confirm business justification, system owner, environment, resources, needed actions, data classification, and platform identity issuance capability. For CI jobs, separate **build/test** rights from **signing/release/production deploy** rights; one runner should not hold all privileges by default.

### 13.2. Issuance and bootstrap

Define issuers, trust roots, identity mappings, key/cert management, token lifetimes, audiences, scopes, and attestation policies. In protected models, credentials should be short-lived and safely renewable; exact lifetimes are set by the organization per risk and platform.

### 13.3. Usage and authorization

Receiving services validate credentials **at trust boundaries**, then verify actions/resources/tenants; log appropriate security events without storing raw tokens, secrets, or unnecessary payload details.

### 13.4. Rotation and renewal

- **Token/certificate signing key rotation** and **workload credential re-issuance** are distinct activities needing coordinated plans.
- Define key overlap windows, JWKS/trust-bundle refresh methods, and failure handling.
- Test that **new credentials are accepted** and **old credentials are rejected upon expiration** per policy.
- Workloads must not cache projected tokens in memory indefinitely once rotated on disk.
- Avoid baking credentials into images or immutable configs with no revocation path.

### 13.5. Revocation and incidents

**Revoking an IAM role** does not necessarily invalidate already-issued JWT bearer tokens immediately. Depending on technology, immediate revocation may require short TTLs, introspection/revocation mechanisms, trust/key rotation, network isolation, or principal blocking. Decisions must match actual capabilities—never promise "revoking a service account instantly invalidates all tokens" without verifying.

When credentials leak, coordinate incident response: scope usage, inspect logs, rotate, assess impacted assets, check remaining token lifetimes, and investigate activity. Never record raw tokens in unprotected incident evidence.

### 13.6. Decommission

When removing a service from production, remove or close all related boundaries: Kubernetes ServiceAccounts, IAM roles/bindings, secrets/keys, trust policies, API client registrations, network access, backup/rotation jobs, and CI permissions. Verify the old principal **can no longer perform unauthorized actions**. A shut-down service with an active principal remains a lingering risk.

## 14. Controlling identity provenance and the CI/CD supply chain

A workload may present a valid token while executing **unintended code**. When assessing service identity, clarify this chain:

~~~text
Source/PR review
    -> Build + dependency checks
    -> Artifact provenance / image digest
    -> Approved deployment
    -> Runtime workload attributes
    -> Service identity / token issuance
    -> Resource-server authentication + authorization
~~~

Checking only `serviceAccountName: export-worker` in a manifest does not prove **the Pod was deployed from a trusted artifact**. Conversely, a verified image digest alone does not prove IAM privileges and issuer mappings are accurate.

### Related controls

| Control | Objective | Evidence |
| --- | --- | --- |
| CI permission separation | Low-privilege runners cannot alter production trust/identities | CI effective IAM permissions, negative tests |
| Artifact integrity | Deployments use artifacts built/reviewed per process | Build records, digests, deploy verification |
| Admission/runtime identity binding | Workloads receive right principals under approved conditions | ServiceAccounts, cluster policies, runtime snapshots |
| Scoped issuer trust | Only trusted issuers/subjects and audiences can exchange tokens | STS trust configs, mapping tests |
| Secret and token hygiene | No credential leaks in code/logs/images | Scans, code reviews, secret inventories |
| Change detection | Changes to service identities/IAM/cert policies detected | Config drift, IAM change events, reviewers |
| Environment isolation | Non-prod identities cannot act as production | Separate trust/roles, deny tests |

Specifically for **CI/CD federation**, claims like repository/branch/environment must be validated against the **issuer's real token contract**, rather than relying on pipeline names self-declared by runners. If a token trust policy accepts every branch while granting production deploy roles, a routine code change becomes a privilege escalation vector.

## 15. Security requirements and verifiable control matrix

To avoid checkbox reviews, every requirement should state **subject, behavior, scope, and evidence**.

| ID | Security requirement | Implemented control | Verification/evidence |
| --- | --- | --- | --- |
| **SID-REQ-01** | Every production workload has a dedicated principal/owner within required scope | Service identity registry, workload binding | Inventory, owners, runtime SA/principal mappings |
| **SID-REQ-02** | Only approved issuers/trust domains issue high-privilege identities | Issuer policies, attestation, STS trust | Trust policy reviews, negative issuance/federation tests |
| **SID-REQ-03** | Resource APIs accept only tokens matching issuer, audience, lifetime, type, and signature | JWT/mTLS validation | Invalid/expired/wrong-audience negative tests |
| **SID-REQ-04** | Workloads perform actions/access resources strictly under least privilege | IAM/resource policies, app policies | Effective IAM snapshots, positive/negative access |
| **SID-REQ-05** | Services acting for users still protect tenant and object permissions | Business authorization, job ownership | Cross-tenant tests, queue/job mapping checks |
| **SID-REQ-06** | Credentials are not static, shared, or leaked per applicable policy | Short-lived identity/secret controls, scanning | Secret scans, runtime workload inspection, rotation evidence |
| **SID-REQ-07** | Identity/role/issuer changes trigger checks and reviews | CI/IaC gates, change management, drift detection | Change IDs, diffs, reviewers, runtime retests |
| **SID-REQ-08** | Revocation/decommission restricts unneeded privileges within approved timeframes | Revoke/rotation/lifecycle workflows | Post-revoke negative tests, token expiry policies |
| **SID-REQ-09** | Issuance, changes, denials, and privileged uses leave an audit trail | Logging, correlation, monitoring | Synthetic events, collector/alert results |
| **SID-REQ-10** | Assessors can trace evidence to exact services and deployments | Evidence register, artifact and policy refs | Signed-off assessments, deployment IDs, limitations |

There is no single mandatory control list for every architecture. Requirements must adapt to risk, frameworks, regulations, and approved mechanisms; **exact token lifetimes or review frequencies** must come from applicable policies.

## 16. Assurance case: risk → control → test → evidence

Example for a worker with storage read permissions:

| Link | Content |
| --- | --- |
| **RISK-SID-01** | If the worker is compromised or its token stolen, broad cloud privileges could expose out-of-scope customer data. |
| **OBJ-CONF-01** | Protect data and minimize a single workload's blast radius. |
| **SID-REQ-04** | Worker reads/writes only resources matching its approved task. |
| **CTRL-SID-01** | Dedicated principal, minimally scoped cloud role, and short-lived workload tokens. |
| **SID-T13** | Test legitimate access on bucket A, unauthorized access on bucket B, and inspect effective policies. |
| **EV-SID-01** | STS trust snapshot, Kubernetes SA/pod binding, IAM policy, tests, and deployment ID. |
| **FIND-SID-01** | If wildcards remain in roles, do not lower residual risk merely because federation is enabled. |
| **RETEST-SID-01** | Narrow privileges, reconcile runtime, retest B denied while A keeps working. |

### YAML evidence register template

Values inside `<...>` are placeholders, not real verification outcomes:

~~~yaml
assessment_id: SID-ASSURANCE-001
module: SECURITY_SECURITY_ASSURANCE
claim_id: CLAIM-SID-01
risk_id: RISK-SID-01
requirement_ids: [SID-REQ-01, SID-REQ-02, SID-REQ-03, SID-REQ-04]
control_ids: [CTRL-SID-01]
environment: production
service: export-worker
workload_identity:
  principal_id: "<VERIFIED_PRINCIPAL_ID>"
  owner: "<SERVICE_OWNER>"
  runtime_binding: "<NAMESPACE_SERVICE_ACCOUNT_OR_INSTANCE>"
  issuer: "<TRUSTED_ISSUER>"
  audience: "<EXPECTED_AUDIENCE>"
  trust_policy_ref: "<STS_OR_ISSUER_POLICY_ID>"
resource_scope:
  - "<ALLOWED_BUCKET_OR_API>"
  - "<DENIED_RESOURCE_USED_IN_TEST>"
implementation:
  artifact_digest: "<CONTAINER_DIGEST>"
  deployment_id: "<ACTUAL_DEPLOYMENT>"
  iam_policy_ref: "<EFFECTIVE_IAM_SNAPSHOT>"
  secret_management_ref: "<CREDENTIAL_LIFECYCLE_POLICY>"
verification:
  assessed_at: "<ISO_8601_UTC>"
  test_ids: [SID-T01, SID-T03, SID-T04, SID-T07, SID-T13]
  test_report_ref: "<SANITIZED_POSITIVE_NEGATIVE_RESULTS>"
  issuer_rotation_test_ref: "<IF_APPLICABLE>"
  audit_event_ref: "<SYNTHETIC_EVENT_AND_COLLECTOR_TRACE>"
  result: "<PASS_FAIL_INCONCLUSIVE>"
  reviewer: "<AUTHORIZED_ASSESSOR>"
finding_refs: ["<FINDING_IF_ANY>"]
residual_risk: "<REVIEWED_RATIONALE_AND_DECISION>"
limitations: "<UNTESTED_CALL_PATHS_OR_IDENTITY_MAPPING>"
reassessment_triggers:
  - "Workload, ServiceAccount, issuer, IAM, ingress or artifact change"
  - "Security incident, unexpected token use or policy drift"
~~~

YAML is only an **index**; artifacts must exist with appropriate provenance, timestamps, versions, scope, and integrity. Never collect raw access tokens or private keys into dossiers to "prove identity exists." Store **sanitized token claims, trust configs, non-sensitive key IDs, and verification results** under controlled access.

### Distinguishing design, implementation, and operating effectiveness

| Evidence type | Answers | Does not automatically prove |
| --- | --- | --- |
| **Design** | Which workload gets what identity? How are roles designed? | Policies deployed, runtime uses right principal |
| **Implementation** | Do manifests/IaC/code/pipelines implement identity checks? | Actual running build lacks drift/bypasses |
| **Runtime effectiveness** | Within test scope, are invalid tokens blocked and out-of-scope access denied? | All future states, all regions, and untested paths are safe |
| **Governance** | Are owners, approvals, exceptions, and review schedules complete? | Credentials were revoked or privileges expired |
| **Incident evidence** | Signs of anomalous usage, timelines, and responses? | Lack of logs means lack of abuse |

**A claim's scope must not exceed its evidence's scope.** Testing issuer/audience in staging with a test IdP is insufficient to conclude all production deployments validate real issuers/audiences accurately.

## 17. Evaluating status and handling findings

Keep these statuses distinct:

- **PASS:** sufficient evidence shows requirements are met within the assessed scope, timestamp, and environment.
- **FAIL:** verification finds non-compliance (e.g., wrong-audience tokens accepted; IAM retains out-of-policy privileges).
- **INCONCLUSIVE:** missing sources, insufficient inspection access, or inability to verify a route or runtime state.
- **NOT_RUN / OVERDUE:** check has not occurred or is past due; requires triage and review.
- **EXCEPTION_APPROVED:** authorized party accepts deviation/risk under concrete conditions; **does not turn the control into PASS**.
- **REVOKE_PENDING:** identity/role revocation decided, yet effectiveness not yet verified.

### Remediation example

**FIND-SID-01:** Production `export-worker` uses a cloud role permitting reads across all buckets, whereas its task only needs one export prefix.

1. Verify effective IAM permissions, other grant paths, workload bindings, and data scope.
2. Analyze impact and abuse conditions; if signs of compromise exist, escalate to incident response.
3. Propose a role scoping exact actions/resources and conditions; review with Service/Data Owner.
4. Deploy changes per change management; confirm workload runs under the new role.
5. **Positive test:** worker still reads/writes needed resources.
6. **Negative test:** out-of-scope buckets/tenants are denied.
7. Inspect still-valid tokens/sessions, old credentials, and shared-role services; document limits.
8. Archive test reports, policy snapshots, deployment IDs, reviewer sign-off, and update residual risk.
9. If exceptions exist, keep gap status separate from acceptance decisions; set expirations and review triggers.

Closing a ticket with "updated YAML" or "bound ServiceAccount" without testing **effective permissions** is insufficient for security assurance conclusions.

## 18. Responsibilities and governance for non-human identities

| Role | Core responsibility | Typical artifacts supplied |
| --- | --- | --- |
| **Service / Tech Owner** | Defines workloads, needed actions, data, tenants, and ownership | Service inventory, data flows, trust boundaries |
| **Developer** | Avoids logging credentials, implements authorization, negative tests, handles token renewal | Source/PRs, test runs, API authorization logic |
| **Ops / Platform / SRE** | Configures Kubernetes SAs, runtime identities, IAM, networks, certs, rotation, monitoring | Cluster/IAM snapshots, deployments, rotation records |
| **Identity / IAM Team** | Operates issuers/trust, federation policies, principal registries, key lifecycles | Issuer configs, trust reviews, effective permission records |
| **Security / AppSec / SOC** | Threat models, control assessments, detects impersonation/anomalies, responds | Risk assessments, control testing, alerts/timelines |
| **Data / Risk Owner** | Determines impact and holds authority to accept residual risk | Risk treatments, approvals, exceptions |
| **Assessor / Auditor** | Reconciles evidence, scope, effectiveness, and findings | Assessment results, retests, review trails |

A ServiceAccount may be created or edited by several operators. The **lifecycle owner** is not necessarily whoever ran the creation command; when staff change teams, hand over and review related workload identities.

### Minimal inventory fields

| Field | Content |
| --- | --- |
| Identity ID and type | Workload principal, service account, SPIFFE ID, cloud role |
| Service owner / environment | Accountable team, cluster/namespace/region |
| Issuer / audience / credential type | Trust source, recipient, TTL/rotation |
| Grant paths / effective permissions | Actions, resources, scopes, and conditions |
| Runtime binding | Deployment, Pod/VM/function, attestation policy |
| Data classification / purpose | Assets and justification for privileges |
| Token/cert/secret lifecycle | Renewal, revocation, review dates, and incident handling |
| Evidence refs | Positive/negative tests, policies, deployments, logs |
| Exceptions / findings | Open deviations, expirations, and approval authority |
| Decommission status | Whether credentials/grants/trust were stripped and retested |

**Never use "no human logs in" as an excuse to skip access reviews.** Non-human identities often hold broad rights and need risk-based reviews—especially CI/CD, backup, monitoring, KMS, and production deployment accounts.

## 19. Continuous monitoring and reassessment triggers

Service identities are impacted by releases, network edits, policies, and system lifecycles. A security assurance program must manage **drift and evidence freshness**.

| Trigger | What to verify | Evidence |
| --- | --- | --- |
| Adding worker/service or namespace | Dedicated owner, separate identity, needed permissions? | Inventory, SA/principal binding, access tests |
| Modifying IAM role or resource policy | Out-of-scope grants or indirect paths introduced? | Effective policy diffs, deny tests |
| Changing issuer/JWKS/trust roots | Which tokens are trusted, is rotation safe? | Trust configs, valid/invalid token tests |
| Changing CI runner/deployment/admission policy | Who can obtain workload identity or deploy code? | CI IAM, provenance, runtime workload attributes |
| Adding API/queue or tenant | Are caller policies still accurate? | DFDs, authorization negative tests |
| Token/secret leaked or anomaly detected | Assess blast radius, revoke/rotate, investigate timeline | Incident reports, token usage/audits, revocation proof |
| Staging connects to production | Cross-environment trust/secrets/identities? | Issuer mappings, policy tests |
| Issuer/STS or log collector fails | Verified fail-safes, detection, and runbooks? | Synthetic tests, alert delivery, outage evidence |
| Service retired | Associated roles, credentials, bindings, and trust removed? | Decommission approvals, deny tests |
| Audit finding / expired exception | Are controls passing, does residual risk need new decisions? | Findings, remediation, retests, decisions |

### Metrics and interpretation limits

Useful metrics: % of workloads with dedicated owners/principals; active wildcard permissions; count of long-lived or shared credentials; inactive identities not yet decommissioned; credential age and rotation success rate; % of services/roles with positive-negative tests; count of overly broad trust mappings; changes lacking retests; time-to-revoke; detection coverage; expired exceptions.

Never interpret **"100% of services have identities"** as "100% of access is protected." You must verify identities go to the **right workloads**, privileges follow **least privilege**, tokens validate the **right audience**, and **no bypass paths exist**. Good metrics pair with sample evidence and alerts if collectors lose data.

## 20. Case study: CI tokens and production privileges of export-worker

### Context

A financial platform has:
- `report-api` authenticating user OIDC and accepting report export requests.
- `export-worker` on Kubernetes consuming queue jobs and producing CSVs.
- Cloud storage holding multi-tenant reports.
- CI/CD authorized to deploy workers and alter ServiceAccount bindings.
- Workload identity federation passing ServiceAccount tokens to STS for cloud credentials.

The security team discovers:
1. Federation trust policy trusts any subject prefixed with `system:serviceaccount:reporting:`, without restricting specific ServiceAccounts.
2. Roles issued by STS hold `storage:*` across multiple buckets, including production customer data.
3. Developers can create new Pods in the `reporting` namespace and assign a ServiceAccount using the same trust.
4. Internal APIs check only JWT signatures and `exp`, skipping `aud`.
5. A CI job printed a debug token into logs during a failed run.
6. The security dashboard displays "workload identity enabled – compliant."

### Threat model and claim flaws

| Finding | Harm path | Why dashboard is insufficient |
| --- | --- | --- |
| Overly broad subject trust | Unapproved Pods can exchange tokens for powerful roles | "Has federation" does not prove who gets privileges |
| Wildcard roles | Compromised workload accesses out-of-scope data | Strong auth alone does not shrink blast radius |
| Broad Pod creation/RBAC | Anyone able to create workloads can grab sensitive identities | SA attestation fails when SA assignment rights are wide |
| Skipping `aud` validation | Validly signed tokens meant for other APIs can be misused | Signature-only validation fails against token substitution |
| Token in CI logs | Credentials can be read and replayed within validity window | Must investigate rather than ignoring due to short TTL |

### Ordered remediation plan

1. **Investigate and contain exposure:** determine who can read logs holding tokens, lifetimes, audiences, scopes, and usage traces; trigger incident processes where warranted.
2. **Block improper identity issuance:** narrow trust mappings to exact issuers, audiences, namespaces, ServiceAccounts, and vetted conditions.
3. **Restrict workload creation:** review Kubernetes RBAC/admission, deploy/CI rights, and ServiceAccount assignment policies.
4. **Shrink cloud permissions:** replace wildcard roles with exact worker actions/resources; verify **effective policies**.
5. **Harden resource servers:** add issuer/audience/token-type checks and contracted caller/resource authorization.
6. **Fix logging practices:** eliminate raw token printing, revoke/rotate as feasible, audit log access, and add secret scanning.
7. **Test and deploy:** run positive, wrong-issuer/audience, unauthorized Pod subject, wrong-bucket, and cross-tenant job tests; reconcile live deployment and trust.
8. **Assess residual risk:** identify still-valid old credentials, untested bypass paths, log blind spots, and obtain authorized owner acceptance if needed.
9. **Continuous monitoring:** alert when roles/trust mappings widen; review identity inventory and decommissions.

### Assurance conclusions to phrase carefully

**Do not write:** "The system is secure because it uses Kubernetes ServiceAccounts and STS."

**May write once verified:** "Within the scope of the evaluated production `export-worker` release, STS accepts assertions only from approved workload subjects/issuers/audiences; effective cloud permissions permit only policy-aligned actions/resources; internal APIs reject wrong-audience tokens and cross-tenant jobs; test evidence and runtime snapshots tie to deployment IDs. Unevaluated paths are listed."

This conclusion remains bounded by **point-in-time state and test scope**, never permanently guaranteed after IAM, issuer, or pipeline edits.

## 21. Practical exercise

**Scenario:** an enterprise runs three Java/Spring Boot services: `orders-api`, `billing-worker`, and `audit-service`. They communicate via REST and queues on Kubernetes, writing some data to cloud storage. Observations:

- Two services share the `default` ServiceAccount.
- A JWT access token intended for `orders-api` is sent to `audit-service` and still accepted.
- `billing-worker` holds read rights across all buckets even though it only writes payment results to one prefix.
- Test CI runners have rights to modify production ServiceAccount mappings.
- Logs capture `Authorization` headers to assist debugging.
- An old service was undeployed, yet its OAuth client credential remains active.

### Tasks

1. Draw data flows and mark trust boundaries across APIs, queues, identity issuers, and storage.
2. Write at least **three risk scenarios** detailing actors, conditions, actions/resources, consequences, and missing controls.
3. Define design principles for **dedicated identities, issuers/audiences, and least privilege** across the three services.
4. Design at least **six negative tests**, including wrong audience, wrong issuer, expired token, cross-tenant, storage outside prefix, and wrong ServiceAccount.
5. Distinguish **revoking a principal**, **revoking a role**, **rotating signing keys**, and **token expiration**; state each mechanism's limits.
6. Draft an evidence record template covering principal, issuer, audience, runtime binding, deployment ID, IAM snapshot, test report, owner, and reviewer.
7. Propose incident handling for tokens appearing in logs without destroying evidence or spreading raw tokens further.
8. Define reassessment triggers after changes to CI runners, issuers, storage policies, or ServiceAccounts.

### Sample solution guide

| Issue | Proposed fix | Required evidence |
| --- | --- | --- |
| Shared ServiceAccount | Create dedicated principals/bindings per workload/need | Runtime SA mapping, deny policies, inventory |
| Wrong-audience tokens accepted | Resource server verifies target API `aud`, `iss`, signature/lifetime | Positive + wrong-audience/wrong-issuer tests |
| IAM wildcard | Narrow principal actions/resources and restrict by prefix | Effective IAM policy, allowed/denied storage tests |
| CI can edit production trust | Separate build/test/deploy rights, limit approvals and identity bindings | CI IAM, workflow reviews, artifact/deployment evidence |
| Logging Authorization headers | Strip tokens from logs, scope exposure, rotate/revoke/investigate | Sanitized incident timeline, code/config fixes, regression tests |
| Old service's OAuth client | Decommission client, credentials, roles, and trust; verify access gone | Revocation record and negative access tests |

**Advanced exercise:** A service authenticating with X.509-SVID and mTLS passes authentication, yet the API returns all tenants' data because the service holds a `GLOBAL_READER` role. Why is this not an mTLS failure yet still a **security assurance program failure**? Specify policy/data-layer controls, cross-tenant tests, and evidence proving permission scope shrunk.

## 22. Common pitfalls

| Misconception | Why wrong? | Appropriate practice |
| --- | --- | --- |
| "Service has a DNS name/hostname, so it is authenticated." | Names are not verified credentials | Authenticate via mTLS/JWT/issuer and policy mapping |
| "Having a valid JWT grants access to every API." | Wrong audience/scope/resource, token type, or business permissions | Check token validation and authorization independently |
| "JWT signature suffices; skip audience check." | Token substitution/confused deputy | Validate `iss`/`aud`/expiry/type per contract |
| "Same cluster is safe; skip internal auth." | Internal workloads/credentials can be compromised | Per-workload identity, network and app authorization |
| "Kubernetes ServiceAccount auto-grants right cloud rights." | Cloud trust and IAM mapping are separate configs | Verify federation policies and effective roles |
| "Short-lived projected tokens stop all replay." | Stolen bearer tokens remain usable while valid | Runtime token hygiene, small scopes, detection, sender constraints if applicable |
| "SPIFFE/mTLS proves images are secure." | Identity attestation does not replace supply-chain integrity | Protect CI/admission/deploy and verify runtime |
| "Readonly-named roles are always low risk." | Bulk data reads can cause severe exposure | Inspect actions/resources/data classification |
| "Revoking rights at IdP kills tokens instantly." | Token/cache/session and resource-server checks vary | Test revocation latency and design fitting revocation |
| "JWT scope suffices for end-user permissions." | Workload identity does not replace tenant/object checks | Context and object-level policies |
| "IaC exists, so runtime matches." | Drift, old deployments, out-of-band trust edits | Actual-state checks and negative tests |
| "Seeing authn failure alerts suffices for audits." | Success/privilege-change events may miss, or collectors break | Synthetic events, completeness, and chain evidence |
| "Staging tests prove production is safe." | Issuers, secrets, networks, IAM, token policies may differ | Test within exact target scope/deployment |
| "Decommissioning workload deletes identity automatically." | IAM roles, client credentials, static secrets, trust links remain | Lifecycle inventory, revocation, and retests |
| "Approved exception means control PASS." | Residual risk acceptance differs from technical effectiveness | Track FAIL/INCONCLUSIVE separately from approvals/expiries |

## Key takeaways

- **Service identity** identifies which workload is acting; **credentials** prove that identity; **authorization** governs what it may do on which resources.
- Trustworthy identities require **bootstrap/attestation, governed issuers and trust roots, purpose-bounded tokens/certificates, and lifecycle controls**—not just naming a ServiceAccount.
- **JWT and mTLS** must be validated against proper trust contexts; JWTs need issuer, audience, signature, lifetime, and token-type policy checks; mTLS requires mapping peer identities to privileges. Neither replaces object/tenant authorization.
- **Kubernetes ServiceAccounts, STS federation, SPIFFE/SPIRE, and IAM** serve distinct roles; eliminating static keys does not mean permissions are minimal.
- Every service identity needs an **owner, environment, scope, policy, credential lifecycle, rotation/revocation, decommission, and evidence**; non-human accounts cannot skip access reviews.
- Security assurance requires **risks → requirements → controls → positive/negative tests → evidence → findings → remediation/retest**, paired with release-accurate runtime verification.
- **Reassess continuously** when workloads, CI, issuers, IAM, routes, tenants, or token policies change, or after incidents; missing evidence is never an automatic PASS.
