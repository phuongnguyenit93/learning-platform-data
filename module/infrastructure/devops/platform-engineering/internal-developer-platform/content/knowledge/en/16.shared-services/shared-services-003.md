# Granting Identities, Connectivity, and Resource Permissions to Applications

> **Chapter:** Shared Services  
> **Context:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — designing an Internal Developer Platform (IDP) as an internal product so developers can self-serve service creation, resource provisioning, and deployments via golden paths; integrating service catalog, templates, self-service APIs, guardrails, operations, and measuring developer experience.  
> **Focus:** Granting proper workload identities, establishing connectivity, and enforcing least-privilege permissions for applications using databases, caches, queues, object storage, and other backing services; managing those permissions safely across the entire resource lifecycle.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **authentication**, **authorization**, **network connectivity**, and **service binding**, without treating them as interchangeable.
2. Separate the identities of **developers**, the **IDP control plane**, **provisioning workflows**, **workload runtimes**, and **resource providers**; identify trust boundaries accurately.
3. Design workload identities following least privilege, identity federation, short-lived tokens, and explicit binding to application/service owners.
4. Define a self-service contract allowing an application to request permissions to use a database/cache/queue/bucket without asking for admin credentials or configuring networks manually.
5. Enforce policies by subject, action, resource, environment, team, data classification, and scope; distinguish defaults, quotas, policy denials, and out-of-scope requests.
6. Design binding provisioning steps across IAM, networking, DNS/TLS, secret/identity references, and real connectivity verification up to READY state.
7. Apply suitable patterns on Kubernetes and cloud platforms without hardcoding applications to a single provider or assuming all systems support the same IAM mechanism.
8. Manage rotation, token refresh, permission revocation, owner changes, upgrades, migrations, break-glass access, and resource deletion with auditing and lifecycle controls.
9. Handle partial failures, timeouts, IAM propagation, idempotency, reconciliation, and prevent duplicate permission grants.
10. Measure time-to-successful-connection, self-service rate, IAM/network errors, and guardrails against credential leaks, excessive privileges, and ownerless resources.

## 1. The Problem: The Resource Exists, Yet the Application Cannot Use It

Suppose a developer creates the **order-api** service via an IDP software template. The golden path provisions PostgreSQL for order storage, a cache to reduce latency, a queue for sending emails, and a private bucket for storing invoices.

Provisioning reports that all four resources exist. Still, order-api fails:

- The database has an endpoint, yet the workload lacks an account/role or cannot reach the private network.
- The cache requires TLS/authentication, while the app is using the wrong endpoint or credential.
- The queue exists, yet the producer has not been granted publish permission; the consumer lacks receive/ack permission.
- The bucket is private, yet the role attached to the app is not permitted to write to the right prefix.
- Credentials are pasted into chat for a "quick fix," creating long-term risk.
- IAM policies were updated, yet old tokens or connection pools have not picked up the new permissions.
- The catalog marks the service READY even though no access test ran from the actual application identity.

This is not just an isolated configuration mistake. It demonstrates that **provisioning resources** and **granting permission to use resources** are two separate platform product capabilities.

**The right golden-path outcome:** The application can access **exactly the permitted resources**, with **only the required permissions**, over a **controlled connection path**, backed by **status evidence** and a clear **revocation lifecycle**.

### 1.1. Necessary Conditions for an App to Use a Resource

An access path is truly usable only when all of these hold simultaneously:

| Layer | Question | Example |
| --- | --- | --- |
| **Identity** | Does the system recognize the right workload? | order-api has its own workload identity |
| **Trust** | Does the authorizer trust the identity source and claims? | Issuer, subject, audience verified |
| **Authorization** | Which actions may the workload perform on which resources? | Read/write only order-api's schema |
| **Connectivity** | Does the workload have a network route to the endpoint? | Private DNS, routes, egress/network policies |
| **Transport** | Is the connection protected and server-verified? | TLS, certificate chain, hostname verification |
| **Binding/configuration** | Does the app know the resource ref/endpoint and how to obtain valid credentials? | Workload identity + endpoint reference |
| **Readiness** | Tested in the true app context rather than just seeing provider available? | Minimal probe via app identity |
| **Lifecycle** | When permissions change or the app is deleted, is access updated and revoked? | Reconcile IAM, revoke, remove binding |

Having network access **does not mean** having data permissions. Having IAM permissions **does not mean** DNS/routing/TLS work. And having both still does not prove the app's SDK/driver supports that authentication mechanism.

### 1.2. Three Layers That Must Not Be Equated

- **Authentication (Authn):** Verifies who is calling; e.g., a token proving a service account's identity.
- **Authorization (Authz):** Decides whether the authenticated identity may perform an action on a resource in a given context.
- **Connectivity:** Ability to reach the endpoint over the network and establish appropriate transport.

Service binding connects these layers to a specific **consumer/application**, rather than merely storing a connection string.

## 2. Human Identities and Machine Identities Must Be Separated

A developer having permission to create a database **does not mean** every application they build may administer that database.

Principals to distinguish:

| Principal/Actor | Permitted Actions | What Should Not Be Permitted by Default |
| --- | --- | --- |
| **Developer / human user** | Submit self-service requests within team permissions | Receiving database admin passwords for runtime use |
| **IDP API/control plane** | Authenticate requests, check policies, orchestrate workflows | Accessing all business data |
| **Provisioning automation identity** | Create/modify resources within approved scope | Direct reuse as the application's runtime identity |
| **Application workload identity** | Connect/read/write/publish per binding | Creating IAM roles, deleting arbitrary resources, granting access to other apps |
| **Operations/on-call identity** | Diagnose/restore per permissions, auditing, and incident | Arbitrary data access outside work scope |
| **Resource provider identity/service** | Execute APIs/manage resources per service | Bypassing tenant isolation or auditing |

### 2.1. Separating Control Plane and Data Plane

The **control plane** decides who gets provisioned resources and creates bindings; the **data plane** is where applications use resources at runtime.

~~~mermaid
flowchart TB
    Dev["Developer SSO identity"] --> Portal["Portal / CLI / API"]
    Portal --> Policy["Authn/Authz, offering scope, policy"]
    Policy --> Workflow["IDP provisioning workflow"]
    Workflow --> Admin["Scoped provisioning identity"]
    Admin --> Provider["Provider APIs + resource IAM"]

    App["order-api workload identity"] --> Token["Federated identity / token broker"]
    Token --> Access["Short-lived scoped credential or direct identity"]
    Access --> Network["Private DNS / route / TLS"]
    Network --> Resource["DB / Cache / Queue / Bucket"]
    Provider --> Resource
    Workflow --> Binding["Service binding + catalog reference"]
    Binding -. "References and scope" .-> App
~~~

Do not make order-api's runtime directly depend on the IDP portal being online. The IDP must manage **granting permissions and lifecycle**, while at runtime the token/connection path must rely on identity and provider systems meeting committed reliability.

### 2.2. Confused Deputy: Risk of Abusing Platform Authority on Someone Else's Behalf

An IDP service has permission to create IAM policies for multiple teams. If the API simply trusts an `ownerTeam` parameter sent by the client, a developer on team A could try requesting access for team B's workload.

To prevent **confused deputy** abuse:

1. Authenticate the actor from a trusted source (SSO/token); do not trust self-reported team names.
2. Verify the actor is permitted to manage the application/owner per the registry.
3. Validate requester, target workload, target resource, and action together.
4. Scope the IDP's automation permissions; avoid granting org-wide admin rights unless required.
5. Bind request ID, policy version, owner, and approvals.
6. Re-verify at the IAM/provider enforcement point; never rely solely on the frontend.

## 3. Principles of Workload Identity Design

An identity should represent **one application or one workload with defined accountability**, rather than ambiguously representing an entire team or namespace.

### 3.1. Criteria for a Good Identity

- **Unique within trusted scope:** distinguish dev order-api from production order-api.
- **Has an owner:** linked to service catalog/application team and contact point.
- **Has audience/scope:** credentials are valid only for authorized target systems.
- **Short-lived when possible:** reduces exposure window if a token leaks.
- **Revocable/rotatable:** when an app is compromised or retired.
- **Auditable:** who created the binding, which policy applied, and which permissions were granted.
- **Environment-bounded:** prevent dev identities from accessing production resources.
- **Free of unnecessary sensitive info** in distributed names/claims.

### 3.2. Three Common Ways to Prove Workload Identity

| Approach | Idea | Advantages | Notes |
| --- | --- | --- | --- |
| **Managed static credentials** | Secrets/passwords/API keys stored in a secret manager, fetched by authorized workloads | Fits legacy systems lacking federation support | Rotation, scope, lifetime, and secret-exposure risk |
| **Workload identity federation** | Workload presents a token from a trusted issuer; verifier/STS exchanges it for permissions or short-lived credentials | Avoids long-lived access keys, claim-bound | Trust policy, issuer, audience, subject, and refresh |
| **Platform-native identity** | Runtime/provider issues per-service/workload identities | Clean integration and may avoid password management | Vendor/runtime-specific, not applicable to every resource |

Not every database or cache authenticates directly with OIDC/IAM tokens. A federation model can be used to **access a secret manager** and retrieve rotating database credentials. Publish the actual mechanism rather than calling every case "passwordless."

### 3.3. Assign Identities per Workload Instead of Sharing

Example logical naming:

| Workload | Environment | Logical Identity |
| --- | --- | --- |
| order-api | dev | workload/team-orders/order-api/dev |
| order-worker | dev | workload/team-orders/order-worker/dev |
| order-api | production | workload/team-orders/order-api/production |
| billing-job | production | workload/team-billing/billing-job/production |

order-api may need read/write access to orders, while order-worker only needs to consume a queue and send emails. If both share a high-privilege role, a compromise in the worker could spill into order data.

**Do not use a single default namespace account for every workload** just because it is easy to configure. One namespace can host workloads with different permissions and risk levels.

## 4. Federation and Short-Lived Tokens

In a federation system, an initial identity provider (issuer) attests to the workload; the relying party validates token/claims before granting resource access.

### 4.1. Core Concepts

- **Issuer (iss):** trusted system issuing tokens.
- **Subject (sub):** asserted workload identity.
- **Audience (aud):** intended recipient of the token, preventing cross-service token misuse.
- **Issued at / expiry:** issuance and expiration timestamps.
- **Signature and key rotation:** verifies token integrity and active signing keys.
- **Trust policy:** relying party accepts only allowed issuer/subject/audience/claim combinations.
- **Role/policy binding:** maps workload identity to resource permissions.
- **STS or token exchange:** mechanism issuing downstream credentials based on identity proof, where supported by the provider.

**A valid signature alone is not enough.** If workload A's token can assume workload B's permissions because the trust policy matches too broadly, the system remains insecure.

### 4.2. Identity Exchange Diagram

~~~mermaid
sequenceDiagram
    participant App as Workload order-api
    participant Iss as Trusted workload issuer
    participant Broker as Federation / STS
    participant IAM as IAM policy
    participant DB as Data resource
    App->>Iss: Request workload attestation
    Iss-->>App: Short-lived token with iss/sub/aud/exp
    App->>Broker: Present token with matching audience
    Broker->>IAM: Verify issuer, subject, audience, role trust
    alt Valid trust and permissions
      IAM-->>Broker: Allow scoped role
      Broker-->>App: Time-bound credential
      App->>DB: TLS + authenticate + authorized action
      DB-->>App: Response per resource permissions
    else Invalid
      IAM-->>Broker: Deny
      Broker-->>App: Refuse + audit
    end
~~~

The diagram is conceptual: some providers consolidate steps into dedicated APIs; some resources still require engine-managed database users or secrets. Do not force a single sequence onto every technology.

### 4.3. Common Trust Misconfigurations

| Mistake | Consequence | Control |
| --- | --- | --- |
| Accepting any subject from issuer | Other workloads can impersonate broad roles | Match specific subject, namespace/service account, and environment |
| Skipping audience validation | Tokens for other services can be misused | Bind audience strictly to recipient |
| Long-lived tokens | Larger abuse window if leaked | Short-lived tokens, rotation, renewal |
| Shared trust across dev/prod | Dev can potentially touch production | Separate boundaries by account/project, identity, and policy |
| Granting admin roles instead of specific actions | Large blast radius if app compromised | Least privilege by resource/action |
| Not verifying token source via TLS/signature | Identity spoofing | Trust anchors, JWKS/certificates, and verification config |
| Not auditing policy changes | Hard to trace accountability | Versioned policies, actor, and change events |

### 4.4. Token Refresh and Expiration Are Part of Reliability

When tokens expire, the application SDK/sidecar must have a runtime-compatible refresh path. Otherwise, all apps may lose access after an hour even though resources remain healthy.

Design:

1. Credential lifetime and renewal lead time before expiry.
2. How SDKs acquire new credentials without unnecessarily restarting the entire application.
3. Reasonable retry/backoff if the issuer or STS is briefly disrupted.
4. Clock skew handling and token time validation.
5. Revocation/trust changes and still-valid tokens.
6. Whether open connection pools must reconnect when credentials or roles change.
7. Telemetry distinguishing token expired, permission denied, and network timeout errors.

Do not extend token lifetimes indefinitely just to hide refresh issues.

## 5. Kubernetes ServiceAccounts and Runtime Identity

On Kubernetes, a **ServiceAccount** is a Kubernetes API-level identity for a workload/pod. Cloud workload identity or service-to-resource authentication can build upon a ServiceAccount with additional tokens/bindings depending on runtime and provider.

### 5.1. Do Not Confuse a ServiceAccount with Cloud Permissions

Declaring a ServiceAccount **does not automatically grant access to PostgreSQL, queues, or buckets**. Cloud/provider permissions depend on federation/trust mapping or equivalent identity mechanisms; database permissions also depend on the data system itself.

~~~yaml
# Illustrative Kubernetes manifest; does not yet include provider federation configuration.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: team-orders-dev
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: team-orders-dev
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      serviceAccountName: order-api
      containers:
        - name: app
          image: registry.example.org/orders/order-api:sample
          env:
            - name: DB_ENDPOINT_REF
              value: "internal/db-orders-dev"
~~~

The example intentionally disables auto-mounting Kubernetes API tokens because the app in this setup does not need to call the Kubernetes API. **If using cloud identity federation based on ServiceAccount tokens, a mechanism must project tokens with controlled audience**; you cannot disable all tokens and simultaneously assume cloud SDKs will still work. Exact configuration depends on cluster/provider.

### 5.2. Audience-Scoped Projected Tokens

A workload identity design can use a projected token for a service account and a **dedicated audience**. The token should:

- Be issued to the right workload/pod via runtime mechanisms.
- Have a short lifetime and a refresh path.
- Never enter images or Git repositories.
- Be trusted by recipients only when trust claims match.
- Be mounted/accessed strictly as needed.
- Never share a broad-audience bearer token across unrelated services.

Illustrative example of projected token principles in a Pod (not a complete config for any specific cloud integration):

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: order-api-identity-demo
  namespace: team-orders-dev
spec:
  serviceAccountName: order-api
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.org/orders/order-api:sample
      volumeMounts:
        - name: workload-token
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: workload-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: "resource-federation.example.org"
              expirationSeconds: 3600
~~~

This syntax illustrates a Kubernetes-issued token; relying-party trust, resource permissions, and corresponding SDK/token-exchange config are required. Do not copy into production without checking your threat model and provider requirements.

### 5.3. Distinguishing Kubernetes RBAC from Application Data Permissions

- **Kubernetes RBAC:** governs which Kubernetes API actions a pod/controller can call on which cluster resources.
- **Cloud IAM:** governs which cloud APIs/resources an identity may use.
- **Database grants:** govern connect, query, and update/schema operations in the database.
- **NetworkPolicy/CNI:** governs which network flows are permitted (when the network plane enforces them).
- **Application authorization:** governs which business users may access an order/invoice.

A Kubernetes RoleBinding allowing Pod reads **does not create** SQL SELECT or object write rights. Conversely, a workload holding SQL privileges does not necessarily need Kubernetes API permissions.

## 6. Resource Identity and Action-Level Permissions

A good binding specifies the tuple:

\[
\text{Allow} = f(\text{subject}, \text{action}, \text{resource}, \text{context}, \text{policy})
\]

Where:

- **Subject:** identity of the workload or caller.
- **Action:** connect, select, insert, publish, consume, read object, delete object, etc.
- **Resource:** database/schema/table, queue, topic, bucket/prefix, cache namespace, etc.
- **Context:** environment, region, service/team ownership, data classification, TTL, network profile.
- **Policy:** active rules, including hard guardrails and permitted exceptions.

### 6.1. RBAC and ABAC in an IDP

**RBAC (Role-Based Access Control)** groups permissions by role, e.g., db-reader/db-writer or queue-producer/consumer.

**ABAC (Attribute-Based Access Control)** evaluates identity, resource, and context attributes, e.g., ownerTeam matches resource, environment=dev, permitted dataClass.

In practice, many systems combine both:

1. Developers hold a role allowing resource creation in a given environment.
2. The IDP verifies ownerTeam and entitlement.
3. The workload receives a specific role scoped to the exact resource.
4. The provider/database uses IAM, ACLs, or grants to enforce.
5. The system records approvals and expiration for sensitive permissions.

### 6.2. Illustrative Action Matrix

| Resource | Consumer Identity | Required Permissions | Not Granted by Default |
| --- | --- | --- | --- |
| PostgreSQL orders | order-api | Connect, read/write app schema | SUPERUSER, CREATE ROLE, DROP DATABASE |
| PostgreSQL orders | reporting-job | Connect, SELECT on granted tables/views | INSERT/UPDATE on business tables |
| Cache product | product-api | Read/write allocated key-space | Cluster admin, flush all |
| Queue email | order-api | Publish to email-job queue | Consume/ack and administer arbitrary queues |
| Queue email | email-worker | Receive/ack from email-job queue | Publish to other topics or delete broker |
| Object invoices | invoice-service | Write/read service-owned prefix | List/modify all buckets in account |
| Object invoices | audit-reader | Read objects in audit scope | Write/delete, change encryption policy |

Do not force applications to carry admin permissions to auto-create schemas or queues at runtime when unnecessary. If migrations genuinely need elevated privileges, create a **separate migration identity** in CI/CD and revoke or scope it strictly by schema and approval.

## 7. Granting Access Is More Than Checking Who Created the Resource

Suppose a team-orders developer creates a PostgreSQL instance. Creation success does not imply order-api is permitted to read the data. Three distinct accountable actions exist:

1. **Create instance:** Actor has permission to create a resource under the offering.
2. **Create binding:** Actor/automation has permission to link a workload under a valid owner/team to the instance.
3. **Use instance:** Runtime workload has an identity authenticated by the provider/database and granted the proper actions.

Separating these steps blocks scenarios where a developer permitted to create an instance attempts to bind someone else's workload or attach production privileges out of scope.

### 7.1. Preconditions for Creating a Binding

Before issuing a binding:

- The resource exists and belongs to an allowed offering/environment.
- The consumer service is registered with a trusted owner.
- The requester is authorized on both consumer and resource, or holds valid approval.
- The workload identity is verified to belong to the service/environment.
- Requested permissions are within actions supported by the offering.
- Network profile and data classification allow the connection path.
- No conflict with existing grants, quotas, or separation-of-duties policies.
- Revoke/rotate/audit mechanisms exist for post-bind lifecycle.

### 7.2. Example: Developer Permissions vs. Runtime Permissions

| Decision | Principal | Question |
| --- | --- | --- |
| Create dev database | Developer → IDP API | Does the developer belong to team-orders with creation quota? |
| Bind database to order-api | IDP workflow | Do app and resource match owner, environment, and policy? |
| Grant database role | IAM/DB provisioning | Which privileges does order-api need on which schema? |
| Runtime connection | order-api identity | Are token/secret/TLS and DB privileges valid? |
| Audit changes | Operations / Security | Did anyone escalate privileges or delete bindings outside policy? |

Do not use a developer-owned database user as a runtime credential if doing so complicates access control when developers change teams.

## 8. Network Connectivity: DNS, Routes, Firewalls, and TLS

Identity solves only **who** is allowed; to use the resource, the application also needs an appropriate **connection path**.

### 8.1. Components of a Connection Path

| Component | Key Question |
| --- | --- |
| Endpoint/service discovery | Which hostname/IP/port does the workload retrieve? |
| DNS resolution | Does DNS in the source environment resolve private names? |
| Route/peering/private endpoint | Does a real path reach the resource's region/account? |
| Network policy/security groups/firewall | Do egress/ingress allow the exact source and destination? |
| Proxy/service mesh if present | Does it affect mTLS, identity, or ports? |
| TLS/client verification | Are certificate chains and server hostnames or mTLS verified properly? |
| Provider ACL/IAM | Once past the network, does the identity have action permissions? |
| Timeout/retry | How are connection errors bounded and identified? |

A database cannot be assumed private merely because its hostname says "internal." Verify network and provider policies truly prevent unintended public paths.

### 8.2. Least-Privilege Network Principles

- Open egress only to needed resources/ports and environments.
- Restrict ingress by trusted sources and tenant scope.
- Avoid wildcards to all databases or all subnets just to "prevent errors."
- Maintain dev/test and production isolation per organizational architecture.
- Prevent one workload from using another workload's private network as a bypass.
- Restrict admin ports from application runtimes.
- Provide a network verification path from the actual runtime, not solely from an engineer's laptop.

### 8.3. Kubernetes NetworkPolicy Requires CNI Enforcement

A NetworkPolicy takes effect only if the cluster's network/CNI implementation supports and enforces the relevant policies; environments may also use service meshes, cloud firewalls, or other network controls.

Illustrative example of an **egress allow-list** idea for an application (not a complete production policy):

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-api-egress-db
  namespace: team-orders-dev
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 10.30.0.0/24
      ports:
        - protocol: TCP
          port: 5432
~~~

**Limitations of the example:** This is a single allow-rule with a hypothetical IP CIDR. If it is the sole egress policy applied to a Pod, DNS, OIDC/STS, secret manager, telemetry, or other connections could be blocked. CIDRs do not prove database identity and can change with topology; use platform-managed endpoints/policies where possible. Network-level isolation on the database side is also needed.

### 8.4. TLS and Server Verification

Do not merely toggle a flag `ssl=true`. Connections must comply with policy:

- Use transport encryption to the provider/backend.
- Verify certificate chains and hostname/server identity.
- Manage CA trust or mTLS client certificates/secrets if required.
- Monitor certificate expiry and rotation.
- Never disable TLS verification to fix provisioning errors.
- Avoid logging connection strings containing passwords in logs, traces, or error reports.

If using mTLS via a service mesh, check whether the backend resource still requires its own TLS or IAM/database auth. "The mesh encrypts traffic" does not automatically replace application permissions.

## 9. Service Binding as the Contract Linking Consumer and Resource

A **service binding** describes how an application identity connects to a resource under defined permissions and scope. It differs from a **service offering** (a package that can be created) and a **service instance** (an existing resource).

A binding requires at least:

| Field | Meaning |
| --- | --- |
| Binding ID/version | Identifier and reconciliation capability |
| Consumer service / workload ID | Which application is allowed to use it |
| Consumer identity | Runtime identity and environment |
| Resource ID/offering | Specific resource, not just service type |
| Permission set | Action/resource scope, e.g., DB read-write app schema |
| Network profile | Source/destination, route/private endpoint |
| Credential/identity reference | How to obtain credentials, not necessarily a password |
| Connection references | Endpoint/port/protocol or appropriate secret ref |
| Status/condition | PENDING/BOUND/FAILED/REVOKED and reason |
| Owner/approval/policy version | Verified permissions and accountability |
| Lifecycle | Rebind, rotate, revoke, delete |
| Audit | Who requested, when, outcome, and changes |

### 9.1. Conceptual YAML Schema

~~~yaml
# This is an illustrative model, not an off-the-shelf Kubernetes CRD.
apiVersion: platform.example.org/v1
kind: PlatformServiceBinding
metadata:
  name: order-api-postgres-dev
  ownerTeam: team-orders
spec:
  consumer:
    serviceId: order-api
    environment: dev
    identityRef: workload/team-orders/order-api/dev
  target:
    offeringId: postgresql-dev-standard
    instanceRef: db-orders-dev-01
  requestedPermissions:
    - connect
    - read-write-application-schema
  network:
    profile: private-dev
    destinationRef: internal/db-orders-dev-01
  access:
    type: federated-or-managed-credential
    credentialReference: secrets/team-orders/db-orders-app
    tls: required
  lifecycle:
    revokeWithConsumer: true
    revokeWithResource: true
  status:
    phase: PENDING
~~~

The YAML above illustrates contract fields and **does not assert** that any specific provider supports `"read-write-application-schema"` as a single IAM action. Adapters must map it to concrete DB roles/grants, cloud IAM, and network controls.

### 9.2. Bindings Must Not Contain Secret Values

Wrong:

~~~text
IDP creates DB -> prints admin password to CI log
-> developer pastes into chat
-> commits CONNECTION_STRING into repo
-> all pods share long-lived credential
~~~

Better:

~~~text
IDP creates resource and scoped role
-> stores short-lived/rotatable secret if engine requires password
-> issues secret reference or workload federation
-> application retrieves using authorized identity
-> verifies connection
-> audits and supports revocation when no longer needed
~~~

**Secret references also require authorization**; avoid assuming anyone seeing a secret path is completely harmless. Metadata can reveal resource names or internal structure, so APIs/catalogs must enforce read permissions.

### 9.3. Bindings Can Target Existing Resources

Not every application needs a newly created resource. For instance, an analytics team might need a **read-only binding** to an already-owned reporting database.

The process must confirm:

- Who owns the database and has authority to approve a new consumer?
- What classification is the data, and does it fit tenant/region?
- Which schemas/tables receive SELECT permissions?
- Which network path is needed; can a read-replica endpoint be used?
- Is access time-bound or subject to periodic review?
- Who handles schema changes or heavy consumer load?

**Creating a binding** is a self-service product just as important as **creating an instance**.

## 10. Database-Specific Permission Models

Databases may authenticate via username/password, IAM database authentication, client certificates, or other mechanisms depending on engine and provider. Never assume every engine accepts pod JWTs directly.

### 10.1. Separating Permissions by Job Role

| Logical Role | Job | Appropriate Permissions |
| --- | --- | --- |
| **Application runtime** | Read/write business records | Connect and DML on in-scope schema/tables |
| **Migration job** | Alter schema | DDL within approved scope; avoid admin role if possible |
| **Read-only reporting** | Run report queries | SELECT on permitted views/tables |
| **DB operator** | Backup/restore/tuning/incidents | Controlled and audited administrative permissions |
| **Provisioner** | Create/modify database resource | Separate provider IAM, never used at runtime |

### 10.2. PostgreSQL GRANT Example

Example illustrating SQL permission structure; adjust to schema owners, engine versions, and organizational rules:

~~~sql
-- Illustrative only; roles must be created and managed separately.
GRANT CONNECT ON DATABASE orders TO order_app_runtime;
GRANT USAGE ON SCHEMA app TO order_app_runtime;

GRANT SELECT, INSERT, UPDATE, DELETE
  ON ALL TABLES IN SCHEMA app TO order_app_runtime;

GRANT USAGE, SELECT
  ON ALL SEQUENCES IN SCHEMA app TO order_app_runtime;

-- Permissions for future objects must be executed for the role creating
-- objects (or appropriate role); they do not apply automatically to every owner.
ALTER DEFAULT PRIVILEGES FOR ROLE order_schema_owner IN SCHEMA app
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO order_app_runtime;
~~~

**Safety note:** GRANT on existing tables differs from default privileges for newly created tables. PostgreSQL default privileges depend on **the role creating the object**, not just the schema name; sequence permissions also need attention. Organizations must ensure the app role cannot create extensions, manage roles, drop databases, or access other schemas unless permitted.

### 10.3. Do Not Use Admin Roles to Sidestep Permission Errors

If a migration needs DDL while runtime only has DML:

- Run migrations using a dedicated identity/pipeline with bounded DDL rights.
- Separate DDL jobs from the application runtime.
- Have review, backup/migration plans, and data-aware rollback paths.
- Do not grant long-lived SUPERUSER to runtime just to make a deployment "work quickly."

### 10.4. Context-Accurate Database Connectivity Checks

A READY check should use an identity or credential **equivalent to application permissions**, execute a safe probe in the permitted schema/DB, connect over TLS, and verify the hostname.

Testing with DB admin from a bastion might pass while the application is blocked by network policy or missing a role. That is not valid READY evidence for the consumer.

## 11. Caches: Operation Permissions and Data Boundaries

Caches typically run over custom protocols/clients supporting usernames/passwords, ACLs, or IAM integration depending on engine/provider.

### 11.1. Cache Permission Model

- Application allowed GET/SET within the relevant key space.
- Do not grant config-modification commands, FLUSHALL, or node/cluster admin by default.
- Enforce private endpoints, transport protection, and auth.
- Define size quotas, TTL/eviction policies, and runtime fallback.
- If multiple teams share a cache, strong tenant isolation is needed; **key prefixes alone may not form a secure isolation boundary**.
- When an app changes owners or retires, revoke credentials and clean keys per policy.

### 11.2. Notes on Key Namespaces and ACLs

Some cache engines support ACLs by key pattern and command, while others offer only instance-level permissions. Thus, packages may need **dedicated instances** for sensitive workloads or multi-tenant scenarios that cannot be safely isolated with existing primitives.

Do not write in the catalog that "each team can only access its own key prefix" if the actual backend does not enforce it.

### 11.3. Cache Readiness

READY is not just pinging an endpoint. For offerings with ACLs/namespaces, check:

1. App identity reaches the endpoint over an allowed network.
2. TLS/authentication matches the tier.
3. A test key can be read/written within the granted scope.
4. Critical forbidden operations (e.g., admin/other namespaces) are denied in non-destructive tests.
5. Resource has owner, metrics, and appropriate alerts.

**Cache invalidation correctness** remains application logic, not an automatic benefit of service binding.

## 12. Queues and Event Streams: Producer vs. Consumer Permissions Differ

A queue typically requires publish/send, receive/consume, ack/delete-message, and administrative operations. Event streams add topic/partition, consumer group, and schema access depending on the provider.

### 12.1. Two Identities for Two Application Roles

| Workload | Permissions on email-jobs | Not Granted by Default |
| --- | --- | --- |
| order-api | Publish to queue | Receive/ack, purge, delete queue |
| email-worker | Receive and ack/delete processed messages | Publish to arbitrary topics, administer broker |
| incident-operator | View DLQ/lag and perform controlled replay | Long-lived unaudited admin accounts |
| platform-provisioner | Create queue/config per offering | Process business emails |

Producers do not need the ability to delete messages waiting for consumers. Workers do not need permission to delete the entire queue.

### 12.2. Processing Semantics Do Not Come from IAM

Even with accurate permissions, messages can still:

- Be redelivered when timeouts/visibility windows expire.
- Arrive out of expected order.
- Carry older or incompatible schema versions.
- Land in a DLQ after repeated retries.
- Accumulate when consumers lag.

**Consume/ack** permissions do not prove the application processes "exactly once." Business handlers should be idempotent with managed retry/replay handling.

### 12.3. Task-Level Permission Verification

Producer binding READY: can publish an identifiable test message that is not unintentionally routed to business consumers.

Consumer binding READY: can receive/ack a test message in a safe environment without requiring permission to delete the whole queue.

For negative authorization checks, use safe actions or test fixtures—never call real purge/delete on production resources just to prove denial.

## 13. Object Storage: Permissions by Bucket, Prefix, and Action

Object storage typically separates list, get, put, delete object, and bucket/account policy modification permissions.

### 13.1. Illustrative Permission Matrix

| Consumer | Resource Scope | Permissions |
| --- | --- | --- |
| invoice-writer | Invoices bucket, prefix uploads/team-orders | Put object per policy |
| invoice-reader | Prefix matching owner and data class | Get object per permissions |
| lifecycle-controller | Expired objects in scope | Delete per retention/hold |
| audit-reader | Audit logs or audit objects per policy | Read metadata/logs per permissions |
| bucket-provisioner | Create bucket, encryption, policy | Separate control plane, never app runtime |

**Prefixes do not replace application authorization.** If multiple customers of an app store files in the same bucket, the app must still check which business user is permitted to view which file.

### 13.2. Presigned URLs Are a Time-Bound Delegation Form

An app can issue signed URLs so clients upload or download objects directly. Conditions:

1. The end user has been authenticated and authorized by the application.
2. The URL is bound to the exact key/prefix, action, duration, and constraints where provider-supported.
3. Never use admin access keys to arbitrarily sign across all buckets.
4. Never write active URLs into public logs or share out of scope.
5. Consider revocation/locking if a URL leaks; many URLs expire only by TTL or credential invalidation.
6. Inspect actual files after upload and protect the app from untrusted data.

A signed value grants access to whoever holds the URL while valid; **do not treat such URLs as ordinary public links**.

### 13.3. Bucket Binding READY

Verify private bucket status, encryption, region, scoped app identity, network/policy access, and a put/get/delete pair on a safe test object if permitted by the offering. If an app needs read-only access, do not test with write permissions outside its contract.

Never delete business objects to verify delete permissions; test with objects that have dedicated test lifecycles.

## 14. API Model: Requesting a Resource Binding

Self-service APIs should let developers express **intent** rather than entering IAM policy JSON, security group IDs, subnets, and passwords.

Example: "Bind dev order-api to db-orders-dev-01 with app-read-write permissions."

### 14.1. Hypothetical Request

~~~http
POST /v1/service-bindings
Idempotency-Key: bind-order-api-db-dev-01
Content-Type: application/json
Authorization: Bearer <user-credential-from-trusted-client>

{
  "consumerServiceId": "order-api",
  "consumerEnvironment": "dev",
  "resourceId": "db-orders-dev-01",
  "accessProfile": "app-read-write",
  "requestedByTeam": "team-orders"
}
~~~

This is an illustrative API; not a standard format for any specific product. The token above is a placeholder. In real implementations, requester team/ownership must be verified from a trusted source rather than trusting `requestedByTeam` alone.

### 14.2. Asynchronous Response

~~~http
HTTP/1.1 202 Accepted
Location: /v1/binding-requests/br-008
Content-Type: application/json

{
  "bindingRequestId": "br-008",
  "state": "PENDING",
  "consumerServiceId": "order-api",
  "resourceId": "db-orders-dev-01",
  "statusUrl": "/v1/binding-requests/br-008"
}
~~~

**202 Accepted does not mean permissions are granted, networking is open, or the app can connect.** Do not use this state as the numerator for binding success metrics.

### 14.3. READY Response

~~~json
{
  "bindingRequestId": "br-008",
  "state": "READY",
  "bindingId": "bind-orders-db-dev",
  "consumerIdentity": "workload/team-orders/order-api/dev",
  "resourceId": "db-orders-dev-01",
  "accessProfile": "app-read-write",
  "connection": {
    "endpointReference": "internal/db-orders-dev-01",
    "credentialReference": "secrets/team-orders/orders-db-app",
    "transport": "tls-required"
  },
  "checks": {
    "identityVerified": true,
    "authorizationVerified": true,
    "networkVerified": true,
    "connectionVerified": true
  },
  "policyBundleVersion": "demo-1",
  "operations": {
    "documentationUrl": "https://docs.example.org/bindings/postgresql",
    "supportRoute": "platform-data-help"
  }
}
~~~

Protect this record by owner/role; although `credentialReference` holds no secret, access control still applies.

### 14.4. Useful Error Response

~~~json
{
  "bindingRequestId": "br-008",
  "state": "REJECTED",
  "error": {
    "code": "BINDING_OWNER_MISMATCH",
    "message": "Consumer and resource do not share a valid owner or approval",
    "retryable": false,
    "policyId": "cross-team-data-access",
    "remediation": "Request resource-owner approval per the data-sharing workflow"
  }
}
~~~

Error responses must not leak sensitive internal policies or unauthorized identities/metadata, yet should give users enough clarity on **what to do next**.

## 15. Verifiable and Recoverable Permission Workflows

A binding may span multiple systems: IAM, provider ACLs, DNS/network, secret managers, the catalog, and workload config. Steps lack a single distributed transaction.

### 15.1. Logical Steps

~~~mermaid
flowchart TD
    A["Receive binding request + idempotency"] --> B["Authenticate caller + consumer management rights"]
    B --> C["Verify instance and resource owner"]
    C --> D["Policy: action, data class, environment, quota"]
    D -->|DENY| X["REJECTED + reason + audit"]
    D -->|ALLOW| E["Create/resolve workload identity"]
    E --> F["Grant scoped IAM / DB ACL"]
    F --> G["Configure private network, DNS, TLS profile"]
    G --> H["Secret/credential reference if needed"]
    H --> I["Probe using consumer context"]
    I -->|PASS| J["READY + binding/catalog + audit"]
    I -->|FAIL| K["FAILED/PENDING + step + remediation"]
    K --> L["Reconcile, safe retry, or revoke excess"]
    L --> I
~~~

This conceptual diagram does not imply infinite retries: limits, timeouts, backoff, and support routes are required. A resource may not reflect permissions immediately due to IAM propagation delay; PENDING state makes sense until verification passes or times out.

### 15.2. Idempotency and Reconciliation

Suppose the API times out after granting the DB role. The client resends the same request:

1. Check idempotency key and payload.
2. Look up the recorded binding ID/desired state.
3. Compare against actual IAM/DB grants/network policy.
4. If granted accurately, resume missing steps and return the matching state.
5. If policies changed, re-evaluate per contract and record the decision.
6. If broader permissions than desired exist, do not treat that as success; revoke excess per workflow.

Never create duplicate credentials, IAM roles, or ACLs each time a user clicks Retry.

### 15.3. Partial Failures

| Scenario | Correct Behavior |
| --- | --- |
| DB role granted but network opening failed | Keep non-READY state; reconcile or revoke excess role safely |
| Network opened but IAM denied | Do not report READY; close unneeded temporary paths |
| Secret created but not attached to workload | Retain reference with owner and TTL; resume/revoke safely |
| IAM updated but tokens/connections not refreshed | Check propagation/expiry, guide reconnect/refresh |
| Catalog says READY while provider policy drifted | Detect drift, mark DEGRADED, and remediate |
| Resource deleted mid-binding | Halt/roll back granting steps, avoid orphan access |
| Caller loses permissions mid-process | Recheck where needed, stop new actions, and audit |

Never auto-delete a **database containing data** just because a binding failed. That is a different lifecycle from binding lifecycle.

## 16. Separating Provisioning, Binding, and Runtime Usage

A core design principle is that **provisioning privileges never enter application containers**.

### 16.1. Three Separate Contracts

| Contract | Purpose | Example |
| --- | --- | --- |
| **Resource provisioning** | Create PostgreSQL instance, queue, or bucket | POST data-service instances |
| **Service binding** | Grant permissions and config to a workload | POST service-bindings |
| **Runtime access** | Connect, obtain tokens/secrets, and perform actions | DB/queue/object-store client SDK |

Separating them lets one resource serve multiple apps with different permissions, and lets an app switch resources or lose permissions without deleting the resource.

### 16.2. Cross-Team Resource Sharing Permissions

Suppose analytics-service needs to read a database managed by team-orders. The IDP needs a conditional sharing offering/binding:

- The orders team remains the **resource owner**.
- The analytics team is the **consumer owner**.
- Valid business purpose and data classification exist.
- Owner or data steward approval may be required.
- SELECT permissions scoped by schema/view, expiration, and environment.
- Auditing/usage attributed to a dedicated consumer identity.
- Revocation when the sharing agreement ends.

Do not copy order-api's database password to analytics-service just to deploy faster. Doing so destroys accountability and revocability.

## 17. Testing Negative Authorization and Readiness

Some systems check only "login succeeded" and declare completion. A security contract must also prove **prohibited actions stay blocked**.

### 17.1. Four Test Groups

1. **Positive access:** workload can perform permitted actions on the right resource.
2. **Negative access:** workload cannot perform forbidden actions, tested with non-destructive fixtures.
3. **Network isolation:** out-of-scope workloads cannot reach endpoints over disallowed paths.
4. **Lifecycle:** when a binding is revoked, new tokens/connections stop being authorized per contract.

### 17.2. Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Dev order-api connects to db-orders-dev over TLS with DML role | ALLOW |
| Dev order-api attempts CREATE ROLE when ungranted | DENY |
| Dev order-api attempts to access db-billing-prod | DENY |
| email-worker receives email-jobs messages per permissions | ALLOW |
| email-worker attempts to purge queue outside permissions | DENY, using safe test method |
| invoice-service writes object to permitted prefix | ALLOW |
| invoice-service accesses another team's prefix | DENY |
| Developer from another team attempts to bind resource without approval | REJECTED |
| Retired app requests new credentials | DENY after revocation takes effect |
| IAM grant valid yet DNS fails to resolve | NOT_READY, network failure |
| Provider resource available yet secret binding missing | NOT_READY |
| Token expires while SDK renews validly | Connection continues per policy |
| Token expires and cannot refresh | Classified error, no privilege escalation |

### 17.3. Never Test Negative Access with Destructive Operations on Production

Do not run DROP DATABASE, delete entire buckets, or execute real purges as permission tests. Use test environments, sandbox resources, or published policy simulations/probes. Negative tests must produce non-harmful evidence.

### 17.4. READY Differs from Long-Term HEALTHY

- **READY:** Consumer has proper permissions, a connection path, and initial usage checks pass.
- **HEALTHY:** Resource and access path stay operational per monitoring/SLOs over time.
- **DEGRADED:** Partial connectivity/permissions or service quality degraded, supported per contract.
- **REVOKED:** Binding is no longer valid; remaining tokens/connections must be handled per actual semantics.

Being READY once does not guarantee token refresh and IAM propagation will always succeed. Day-2 monitoring is necessary.

## 18. Day-2: Rotation, Renewal, Revocation, and Permission Changes

Day-one permissions can become overly broad, expire, or become unneeded as apps evolve. Service bindings are therefore **lifecycle objects**, not "set and forget" configurations.

### 18.1. Four Distinct Operations

| Operation | Purpose | Consequences to Manage |
| --- | --- | --- |
| **Renew/refresh** | Issue fresh token/credential for existing valid permissions | SDK, credential caches, STS rate, token expiry |
| **Rotate** | Replace credential/key or certificate | Overlap window, reload, pools, post-change checks |
| **Modify access** | Expand/narrow action/resource scope with approval | Re-evaluate policies, update grants, drift |
| **Revoke** | Terminate permissions or binding | Valid tokens, open sessions/connections, DNS/network, cleanup |

When a DB credential rotates, some connection pools keep open connections until recreated; changing passwords does not automatically sever existing sessions in all engines. Determine **actual target-system semantics** rather than promising "instant revocation" if the provider still accepts previously issued tokens/sessions.

### 18.2. Controlled Rotation Flow

Example database using passwords via a secret manager:

1. Verify requester/automation authority and resource owner.
2. Generate new least-privilege credential, store securely.
3. Update the secret reference/version retrievable by application runtime.
4. Ensure apps refresh secrets or reconnect within the permitted overlap window.
5. Test app connectivity with the new credential.
6. Revoke the old credential per milestone and agreement where needed.
7. Record audit, notify, and monitor connection/auth errors.

Some engines allow changing a single user's password without natural overlap. Those require dual users, connection draining, or scheduled maintenance; **do not assume every provider supports two active credentials simultaneously**.

### 18.3. Short-Lived Tokens Do Not Equal Instant Revocation

If an issued bearer token has a 30-minute lifetime, deleting a trust binding or stopping new token issuance does not necessarily invalidate already-issued tokens at every service immediately. Understand:

- Whether the resource validates tokens offline or calls introspection.
- How long tokens/STS credentials remain valid.
- Whether open connections/sessions survive permission changes.
- Whether the provider supports revoking active sessions or credentials.
- Acceptable revocation latency bounds by data classification.
- What extra network/resource isolation steps are needed upon compromise.

For sensitive permissions, designs must include an **incident revoke** path matching the provider and exposure-reduction goals.

### 18.4. Team/Owner Transfers and Environment Promotion

When an application transfers teams:

1. Update the owner in the authoritative ownership source.
2. Verify dependent resources and consumers.
3. Re-evaluate manager and workload permissions.
4. Transition chargeback/alert/support routes per plan.
5. Revoke old entitlements and grant new entitlements per policy.
6. Avoid runtime disruption if transactions are active; set a concrete cutover schedule.
7. Audit and confirm no orphaned bindings remain.

When promoting from dev to production, **never copy dev credentials or elevate dev identities**. Create or bind production identities and production resources per the corresponding offering, data class, backup/SLO, and policies.

## 19. Safely Revoking Bindings When Apps or Resources Are Deleted

Self-service must work both ways: granting permissions cleanly and revoking them cleanly.

### 19.1. Revocation Triggers

- Application/worker retired.
- Service binding revoked by owner or security.
- Resource deprovisioned or transferred to a new owner.
- Credential suspected compromised.
- Temporary permissions/exceptions expired.
- Namespace/project/account deleted.
- Application changed identity, runtime, or environment.
- Audits detect drifted or inappropriate permissions.

### 19.2. Responsible Revocation Order

A sample workflow:

1. Mark binding **REVOKING** and prevent new sessions/credentials within provider capabilities.
2. Verify authorized action and ensure data is not deleted by mistake.
3. Revoke IAM grants, DB roles/ACLs, queue permissions, bucket policies, or secret entitlements.
4. Address still-valid sessions/tokens and apply tier-appropriate extra steps.
5. Close binding-exclusive network paths without impacting other consumers.
6. Update service catalog/instance dependency graph.
7. Revoke or rotate secrets once consumers finish transitioning.
8. Verify negative access and **REVOKED** state; record audit.
9. Route un-automatable permission remnants to incident/support owners.

**Never delete a database holding data just to revoke one consuming application.** Binding lifecycle and resource lifecycle are distinct processes.

### 19.3. Dependency Graphs Help Prevent "Accidental Deletion"

For example, database **orders-reporting** has two bindings: order-api (read-write) and analytics-job (read-only). When analytics-job retires, revoke only the analytics binding; do not alter order-api permissions or delete the database.

The service catalog/metadata must maintain trustworthy consumer–resource links to protect high-impact changes. If the dependency registry is incomplete, the system should flag risk and require verification rather than claiming "no consumers" from incomplete lists.

### 19.4. A Binding State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: Policy denied
    Validating --> Granting: Allowed
    Granting --> Verifying
    Granting --> Failed: Step failed
    Verifying --> Ready: Checks passed
    Verifying --> Failed: Checks failed
    Failed --> Granting: Reconcile/retry allowed
    Ready --> Updating: Change permission/identity
    Updating --> Verifying
    Ready --> Revoking: Delete/expiry/incident
    Updating --> Revoking: Authorized revoke
    Revoking --> Revoked: Negative access verified
    Revoking --> FailedRevocation: Partial failure
    FailedRevocation --> Revoking: Reconcile
    Revoked --> [*]
~~~

If an emergency revocation fails, it is a **security/operational concern** requiring escalation—not a UI error to hide.

## 20. Break-Glass and Emergency Permissions

Certain production incidents require investigative or recovery rights beyond normal permissions. The solution is not leaving permanent admin credentials with every engineer.

### 20.1. Break-Glass Objectives

- Permissions used strictly under emergency criteria.
- Strongly authenticated human identity per policy.
- Reason/incident ID, plus approval when feasible.
- Clear scope, duration, actions, and resources.
- Sufficient logs/audits for post-incident review.
- Automatic expiration or revocation; never left open permanently.
- Independent of components that might fail during the incident if operational design requires an out-of-band emergency path.

### 20.2. When Is It Permitted?

For example, temporary permission to restore a production database may be granted per runbook and designated approvers. Break-glass must never become a way to perform routine development or bypass a policy that should be solved in product design.

Emergency permissions also need **compensating controls** such as post-incident reviews, real-time alerts, or network restrictions.

### 20.3. A Decision Table

| Scenario | Handling |
| --- | --- |
| Developer wants to view logs for their own service | Normal permissions via catalog/observability |
| Workload needs additional DB SELECT in an allowed schema | Modify binding per scope and appropriate approval |
| Production data loss requiring runbook restore | Incident/change path with temporary rights and audit |
| Team wants admin role to avoid DDL errors | Separate migration role and fix permission contract |
| User wants to disable auditing for speed | Deny under mandatory policy; never grant arbitrary break-glass |

## 21. Multi-Tenancy and Environment Separation

An IDP may serve many teams, namespaces, accounts, and clusters. Logical identities must pair with **tenant and environment boundaries**.

### 21.1. Isolation Dimensions to Consider

- Team/owner and service/application ID.
- Dev/test/staging/production.
- Cloud account/project/subscription.
- Namespace/cluster or private network segment.
- Data classification and data residency region.
- Resource type: dedicated/shared database, broker, cache, or bucket.
- Specific workload/pod/service account.
- Permission providers: IAM trust, database ACLs, messaging ACLs, storage policies.

Do not treat identical namespace names across two clusters as identical identities. Identity federation must include cluster issuer/subject or other trusted claims in trust decisions.

### 21.2. Shared Resources Need Real Per-Tenant Permissions

For example, a shared cache cluster serving multiple teams must ensure:

- The provider supports authorization by database/key pattern, user, command, or tenant per contract.
- One consumer cannot read/delete another tenant's data.
- Resource exhaustion by one tenant is bounded via capacity/quotas.
- Monitoring and auditing distinguish consumers/tenants.
- Rotation/revocation for tenant A does not interrupt tenant B.

If the backend lacks primitives to isolate data safely, use a shared cluster with dedicated logical databases/roles, dedicated instances, or declare **multi-tenant shared access unsupported**.

### 21.3. Cross-Account and Cross-Region

Connecting resources across accounts/projects/regions introduces:

- Trust boundaries between two identity domains.
- Resource policies and caller policies may both need to allow access.
- Network peering/private endpoints and DNS resolution.
- Encryption/key management, data residency, and egress costs.
- Cross-team ownership and incident/escalation paths.
- Cross-account revocation and auditing capability.

A package may support a single dev/test region first, expanding after risks are thoroughly reviewed. **Out of scope** differs from **policy violation**; never open manual workarounds lacking accountability.

## 22. Service Catalog and Software Templates Guide User Choices

Developers should not have to know IAM policy JSON, subnet IDs, or secret engines before creating a service.

### 22.1. Information Needed on the Offering Page

| Field | What Users Need |
| --- | --- |
| Resource category | Database, cache, queue, object storage |
| Intended use | Jobs, outcomes, and usage conditions |
| Eligibility | Valid teams, environments, data classes, workloads |
| Binding profiles | Read-only, app read-write, publisher, consumer, object write, etc. |
| Network model | Private, TLS, regions, and other conditions |
| Credential method | Federated identity, managed secrets, or provider-specific |
| Limitations | No public DBs, cross-region, specialized engines, etc. |
| Lifecycle | Create, bind, rotate, revoke, delete |
| Support | Owner, hours, incident route, and documentation |
| Cost | Resource/egress/connection costs where applicable |
| Version | Offering, profile, and policy versions |

### 22.2. Service-Creation Templates Can Declare Dependencies

A developer initializes order-api from a template and selects:

~~~yaml
# Example intent declaration; not a Kubernetes standard.
service:
  id: order-api
  ownerTeam: team-orders
  environment: dev
  workloadIdentity: workload/team-orders/order-api/dev

dependencies:
  - offering: postgresql-dev-standard
    instanceAlias: orders-db
    accessProfile: app-read-write
    bindingRequired: true
  - offering: work-queue-dev
    instanceAlias: email-jobs
    accessProfile: publisher
    bindingRequired: true
  - offering: private-object-storage-dev
    instanceAlias: invoices
    accessProfile: object-writer
    bindingRequired: false
~~~

Templates should **provide good defaults** and constrain validly editable fields; IAM, policies, networking, and secrets are configured via workflows. Never copy provider-specific access keys into Git.

### 22.3. Runtime-Specific Connection Documentation

A good guide for Node.js, Java, or Python should state:

1. Where the app retrieves endpoints/config refs.
2. Which identity the SDK/driver authenticates with.
3. How to fetch/refresh credentials if needed.
4. How TLS and timeouts/retries must be configured.
5. How to debug permission/network/token errors.
6. How to run local dev safely without production secrets.
7. How rotation and revocation work upon retirement.
8. Who helps if provider-specific behavior occurs.

Do not force users to guess whether a "connection refused" error stems from NetworkPolicy, DNS, IAM, or a driver.

## 23. Handling Local Development and CI/CD Environments

A golden-path challenge is that in-cluster apps use workload identity, whereas local developer machines and CI pipelines run under different runtimes.

### 23.1. Local Development

Options:

- Use local database/cache/queue emulators or containers for synthetic data.
- Provision dedicated dev sandbox resources with TTL and quota.
- Use short-lived developer SSO credentials with dedicated permissions, scoped strictly to dev.
- Use controlled port forwarding/bastion if permitted by policy.
- Test using managed credential references; never commit static passwords into repositories.

Never let developers use production workload identities on laptops out of convenience. Human and workload identities have different roles and threat models.

### 23.2. CI/CD Identity Differs from Runtime Identity

Pipelines may require:

- Rights to build images and publish artifacts.
- Rights to deploy approved workloads.
- Rights to run scoped database migrations.
- Rights to read test secrets/configs per policy.

These privileges must not automatically flow into runtime Pods. CI/CD automation needs its own identity, short-lived credentials where feasible, auditing, and environment-specific policies.

### 23.3. Branch Preview Environments

If every pull request spins up an environment:

- Identities and resource names are scoped to the preview.
- Permissions do not spill into main/prod.
- Production secrets/test data are not copied directly outside policy.
- TTLs, cost quotas, and auto-cleanup exist.
- When the pull request closes, bindings and resources are revoked cleanly.
- Still-valid tokens are handled per provider expiration/semantics.

This is a lifecycle problem: fast creation must pair with **clean, verifiable teardown**.

## 24. Observability, Auditing, and Troubleshooting Access Errors

A platform may emit many log streams; link them using **correlation IDs** instead of asking developers to paste secrets into tickets.

### 24.1. Separating Control-Plane and Data-Plane Telemetry

| Layer | Useful Signals |
| --- | --- |
| IDP API | Request ID, caller team, offering, action, policy decision, status |
| IAM/federation | Trust denials, STS/token failures, token refresh errors |
| Secret manager | Secret reference accesses, rotation/revocation events |
| Network | DNS failures, dropped connections, TLS failures, denied egress |
| Provider resource | DB auth failed, queue permission denied, bucket 403, cache ACL |
| App runtime | Connection failures, retries, credential refresh, request latency |
| Catalog/lifecycle | Binding owner, version, age, stale or revoked references |
| Audit | Actor, resource, old/new policy, approvals, timestamps |

Never store tokens, passwords, private keys, active presigned URLs, or sensitive personal data in product event logs.

### 24.2. Error Taxonomy to Reduce Manual Support

| Illustrative Error Code | Meaning | Resolution |
| --- | --- | --- |
| IDENTITY_NOT_REGISTERED | Consumer lacks a valid identity | Register service/identity per offering |
| TRUST_SUBJECT_MISMATCH | Claims mismatch trust policy | Check issuer/sub/audience mapping |
| TOKEN_EXPIRED | Credential expired | Refresh/restart client if needed; avoid static tokens |
| BINDING_OWNER_MISMATCH | Consumer/resource owners differ without approval | Request approval from resource owner |
| RESOURCE_SCOPE_DENIED | Wrong environment/data class/action | Choose valid scope or support route |
| NETWORK_UNREACHABLE | Route/firewall/DNS blocks connection | Check network profile and endpoint |
| TLS_VERIFICATION_FAILED | Invalid certificate/hostname | Fix trust/certificate; never disable verification |
| RESOURCE_PERMISSION_DENIED | Provider/DB ACL denies action | Check resource grants and role mapping |
| IAM_PROPAGATION_PENDING | Permissions propagating | Monitor, safe retry with timeout |
| SECRET_REFERENCE_UNAVAILABLE | Workload cannot read secret | Verify secret entitlement and state |
| BINDING_DRIFT_DETECTED | Actual state deviates from desired policy | Reconcile or escalate |
| REVOKE_INCOMPLETE | Partial permissions still remain | Incident/ops owner resolves; do not report revoked |

Not every 403 is networking. Not every timeout is IAM. Separating error codes helps users self-resolve and helps platform teams pinpoint the failing system.

### 24.3. Tracing a Binding Grant Journey

~~~text
journey-id: journey-814
binding-request: br-008
consumer: order-api/dev
resource: db-orders-dev-01
policy-version: policy-bundle-12
steps:
  - identity verified: PASS
  - requester authorized: PASS
  - resource ownership verified: PASS
  - DB role grant: PASS
  - private network route: PASS
  - credential reference: PASS
  - connection probe: FAIL (TLS hostname mismatch)
final-state: FAILED
remediation: check endpoint DNS/certificate, do not disable TLS verification
~~~

Information must be authorized per viewer to avoid exposing unauthorized topology/resources.

## 25. Measuring Experience and Protection Quality

An access-granting feature is valuable when developers reach an **authorized and usable** state while protecting data and resources.

### 25.1. Denominator Definitions

- **Demand:** independent resource-usage request, deduplicated of duplicate retries.
- **Eligible:** consumer–resource–permission request within offering and policy scope.
- **Adopted:** eligible request executed via IDP self-service.
- **Bound/Ready:** binding verified in consumer context meeting READY criteria.
- **Self-served:** completed without platform engineers manually granting permissions.
- **Denied:** rejected per policy.
- **Out of scope:** IDP lacks capability/contract for a valid need.
- **Revoke completed:** grants/tokens/sessions verified revoked per mechanism within committed scope.

### 25.2. Calculation Example

In one period, there are 120 requests to connect applications to backing services after deduplicating retries:

- 90 requests fall within self-service scope.
- 72 of 90 choose the IDP to create bindings.
- 60 of 72 reach READY without platform intervention.
- 12 of 72 fail or require intervention.
- 30 requests are out of scope.

| Metric | Formula | Result |
| --- | --- | ---: |
| **Coverage** | 90 / 120 | **75%** |
| **In-scope adoption** | 72 / 90 | **80%** |
| **Binding success among IDP starts** | 60 / 72 | **83.3%** |
| **In-scope self-service completion** | 60 / 90 | **66.7%** |
| **Total demand self-served** | 60 / 120 | **50%** |

An 83.3% figure does not mean most organizational needs are served. Coverage and adoption distinguish **product scope limits** from **usability of existing packages**.

### 25.3. Scorecard Covering Both Outcomes and Guardrails

| Perspective | Metric | Question |
| --- | --- | --- |
| Developer | p75 request-to-READY binding time | How long until the app can connect? |
| Developer | Self-resolution rate after error messages | Is error UX clear enough? |
| Developer | Handoffs/tickets per 100 binding jobs | How much human intervention occurs? |
| Product | Coverage by resource and cohort | Which data types/workloads are out of scope? |
| Reliability | IAM propagation, token refresh, failed/stuck bindings | Are day-2 processes reliable? |
| Security | Excessive privilege, policy bypasses, credential leaks | Is least privilege upheld? |
| Governance | Ownerless bindings, unrevoked expired rights | Is orphan access present? |
| FinOps | Consumerless resources, support TCO | Do bindings drive wasted cost? |
| Operations | Auth/connectivity incidents and recovery time | Does the platform team support appropriately? |

### 25.4. Do Not Automatically Treat High Denials as Failure

Policy denials may rise because the system is catching violations better. Analyze:

- How many cases were rightly blocked?
- How many false positives resulted from faulty metadata/trust mappings?
- How many out-of-scope requests violated no policy?
- Were users guided to the right access profile?
- Are there loopholes bypassing the IDP to obtain access anyway?

Do not optimize the allow rate by widening roles; nor aim to maximize denials.

## 26. Threat Modeling a Permission-Granting Journey

Before launching a golden path, the platform team should map assets, principals, trust boundaries, and attacker abuse vectors.

### 26.1. Minimum Threat Model

| Asset/Path | Threat | Mitigation |
| --- | --- | --- |
| IDP API | User alters teamId/resourceId for unauthorized binding | Server-side authorization and trusted ownership |
| Provisioner identity | Over-broad role abused | Scoped permissions, split duties, auditing |
| OIDC federation | Token from another workload trusted | Exact issuer/subject/audience matching |
| Service account token | Token stolen from Pod | Short lifetime, restricted mount/access, runtime hardening |
| Secret manager | Workload reads another team's secret | Secret access policy by identity/resource |
| Database | App role has admin rights | Minimal DB grants, separate migration identity |
| Queue | Producer can purge or consumer reads other tenant's data | Action/resource ACLs, tenancy isolation |
| Object storage | Public bucket or overly broad presigned URL | Private policy, scoped signer, and TTL |
| Network | Route bypasses segmentation | Egress/ingress controls, private endpoints |
| Lifecycle | Forgotten identity revocation when app retires | Reconcile, expiry, periodic access reviews |
| Observability | Logs capture tokens or signed URLs | Redaction, retention, and least-privilege log access |

### 26.2. Defense in Depth

No single layer suffices:

- The portal helps users understand scope.
- The IDP API authenticates and checks policy.
- The provisioner acts under bounded IAM.
- Provider resource ACLs block unauthorized actions.
- Network controls restrict reachability.
- TLS verifies servers and protects transport.
- Workload runtime holds tokens/secrets securely.
- Auditing and drift detection catch discrepancies.
- Revocation and incident response limit blast radius on compromise.

Layers must complement, not replace, one another. For instance, **NetworkPolicy cannot fix an overly broad DB admin role**, and **correct DB roles do not protect a token logged publicly**.

## 27. Running Scenario: Ordering Application Using Four Backing Services

**Hypothetical context:** Nam Ha Company has an IDP provisioning HTTP services, dev/test PostgreSQL, dev cache, work queues, and private buckets. Team **team-orders** develops **order-api** and **email-worker**. The IDP serves multiple teams with SSO, service catalog, secret manager, IaC, private networking, and a cloud provider.

### 27.1. Identity Design

| Application | Identity | Environment | Purpose |
| --- | --- | --- | --- |
| order-api | workload/team-orders/order-api/dev | dev | Business API |
| email-worker | workload/team-orders/email-worker/dev | dev | Process emails from queue |
| invoice-service | workload/team-orders/invoice-service/dev | dev | Write/read test invoices |
| schema-migrator | workload/team-orders/schema-migrator/dev | dev | Run DB migrations via CI/CD |

Do not share production principals, and never use a developer's admin credentials as a runtime identity.

### 27.2. Binding Design

| Consumer | Resource | Access Profile | Network/Credentials |
| --- | --- | --- | --- |
| order-api | orders-db-dev | SQL connect + app schema DML | Private/TLS, per-workload DB role |
| schema-migrator | orders-db-dev | Scoped DDL migrations | Separate CI/CD identity, reviewed |
| order-api | product-cache-dev | Permitted key/value operations | Private endpoint + cache ACL |
| order-api | email-jobs-dev | Publish only | Scoped queue permission |
| email-worker | email-jobs-dev | Receive/ack only | Scoped consumer permission |
| invoice-service | invoices-dev | Put/Get in granted prefix | Private bucket, scoped identity |

### 27.3. Golden Path from Request to Connection

~~~mermaid
flowchart TB
    A["Developer selects order-api template"] --> B["Verify owner + eligibility"]
    B --> C["Provision DB, cache, queue, bucket"]
    C --> D["Register workload identities"]
    D --> E["Grant DB/Cache/Queue/Storage permissions"]
    E --> F["Network + DNS + TLS + secret refs"]
    F --> G["Deploy apps with service accounts"]
    G --> H["Probe access using actual app identities"]
    H --> I{"All required bindings READY?"}
    I -->|Yes| J["READY + catalog + runbooks"]
    I -->|No| K["FAILED/PARTIAL + step + recovery"]
    K --> L["Reconcile or roll back excess permissions"]
~~~

### 27.4. Failures Appearing During the Pilot

Assume four failures occur:

1. **PostgreSQL:** IAM grants finish, yet the app hits a TLS hostname mismatch.
2. **Cache:** The workload reads/writes fine, yet its role can also flush the entire instance.
3. **Queue:** order-api was granted consume even though it only needs publish.
4. **Bucket:** invoice-service can list the entire bucket instead of only its permitted prefix.

With only positive connectivity tests, the latter three over-privileges would go unnoticed. Negative authorization tests and entitlement-diff reviews against access profiles are necessary.

### 27.5. Improvement Decisions

The platform team implements:

- Fix DNS/certificate mapping and add clear TLS errors; **do not disable TLS verification**.
- Narrow cache ACLs and queue permissions per consumer.
- Scope bucket prefixes and run matching negative access checks.
- Add an excessive-privilege check before marking READY.
- Separate schema-migrator identity from order-api.
- Monitor IAM propagation/token refresh and owner changes.
- Share results with application teams; do not advertise production readiness from a dev pilot.

### 27.6. Hypothetical Results

In 30 binding journeys within pilot scope:

- 24 reach READY without intervention.
- 3 fail on network/TLS.
- 2 fail on identity/trust.
- 1 hits a provider IAM propagation timeout.
- Two over-privileged bindings are caught during checks.

Completion rate is:

\[
24/30=80\%
\]

Do not simply report "80% success, ready to scale" while ignoring two over-privileged bindings. Catching and fixing excessive privilege can be a mandatory gate to continue the pilot, regardless of completion rate.

### 27.7. What Else Is Needed Before Production?

Before opening production:

- Approved data-service tiers, data classes, and regions.
- Production identities and trust domains isolated from dev.
- Tested network segmentation, TLS, and secret lifecycle.
- IAM/DB/queue/storage authorization and negative tests.
- Auditing, incident/on-call, monitoring, and access reviews.
- Backup/restore, RPO/RTO when resource packages commit to them.
- Token refresh/revocation behavior matching SLOs.
- Rollback/migration paths when changing identities or permissions.
- Clear ownership and support routes.
- Suitable cost/TCO and resource/permission limits.

**Never just copy dev YAML into a production namespace** and consider these requirements satisfied.

## 28. Phased Roadmap for Binding Capabilities

An organization can start with modest staffing. Instead of trying to build a universal IAM system for every technology, ship slices of value.

### 28.1. Recommended Phases

| Phase | Scope | Acceptance Criteria |
| --- | --- | --- |
| **Discovery** | JTBD, common resources, access tickets, security needs | Problem statement, owners, and scope |
| **Database binding MVP** | One engine, dev/test, one identity profile | Role creation, private network, secret ref, READY, and revoke |
| **Golden path pilot** | One HTTP template with DB and queue as needed | End-to-end deploy, right permissions, audits, actionable errors |
| **Multi-resource profiles** | Cache, queue producer/consumer, bucket prefixes | Action scopes and negative tests per type |
| **Day-2 access lifecycle** | Rotate/refresh, modify, owner transfer, revoke | Reconcile, tokens/sessions handled per policy |
| **Reliability & operations** | Drift detection, metrics, runbooks, stuck jobs | In-scope SLOs/alerts and support contract |
| **Production evaluation** | Data policies, on-call, credential revocation, segmentation | Threat model, recovery tests, approvals |
| **Versioning/deprecation** | Profile/identity migration and retirement | No abandoned bindings or service consumers |

### 28.2. When Is a New Abstraction Needed?

Do not build a new identity broker solely to have a unified facade. Reuse:

- Existing SSO/identity providers.
- Kubernetes ServiceAccounts and projected tokens where suitable.
- Provider cloud workload identity/federation.
- Secret managers, database role automation, and IAM.
- Network policy tooling and service meshes where present.
- Existing organizational IaC/operators/workflow engines.

Add a control-plane layer only when evidence demonstrates the need to unify contracts, policies, auditing, lifecycle, and supportability.

## 29. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Sharing admin passwords across apps | No permission separation and hard revocation | Dedicated workload identities, least privilege |
| Developer has DB create rights so app gets root | Blurs control plane and runtime | Separate actor/provisioner/workload |
| Trusting client-supplied team/resource IDs | Confused deputy, cross-team access | Trusted ownership + server-side authorization |
| One service account for all pods in a namespace | Privilege sprawl across workloads | Separate identities per service/role |
| Configuring only Kubernetes ServiceAccount and assuming cloud IAM is ready | Missing trust/role bindings | Clear federation/trust/provider mapping |
| OIDC trust checking only issuer, skipping sub/aud | Over-broad role assumption | Match issuer, subject, audience, context |
| Putting long-lived cloud access keys in repos | Exposed secrets, hard to revoke | Short-lived federation or secret manager |
| Auto-mounting tokens into every Pod | Expands token-theft surface | Mount only when needed, proper audience and lifetime |
| Granting network access and assuming data access is set | DB ACLs/provider IAM may still be wrong | Network + authorization + app probe |
| Granting IAM without configuring DNS/TLS | App cannot connect | Full connectivity contract |
| Disabling TLS verification to fix errors | Risk of MITM or wrong backend connection | Fix CA, hostname, endpoint |
| Testing READY with admin credentials from a laptop | Misleading consumer status | Probe with app-equivalent identity and network |
| Granting queue publish and consume to every client | Wide blast radius | Separate producer/consumer profiles |
| Opening bucket ACL to whole account or all prefixes | Cross-tenant data leaks | Scoped permissions and app-level authz |
| Logging active presigned URLs | Leaks access capability | Treat URLs like bearer credentials |
| Refreshing tokens by issuing non-expiring tokens | Higher compromise risk | Standard credential lifecycle |
| Promising instant revocation while tokens stay valid | Unrealistic expectations | Publish semantics, handle sessions/incidents |
| Retrying role/secret creation on every timeout | Duplicate grants, drift, and cost | Idempotency + reconciliation |
| Deleting resources because a binding failed | Stateful data loss | Separate binding and instance lifecycles |
| Not tracking IAM drift | Lingering excess privileges | Desired vs. actual, alerts, access reviews |
| Equating low denial rates with strong security | May miss bypass paths | Negative tests, audits, risk reviews |
| Not reviewing permissions after owner transfer | Old users/roles retain access | Re-evaluate and revoke cleanly |
| Measuring accepted API calls as access success | Apps still cannot connect | Verified READY and self-service completion |

## 30. Practice Exercise: Granting Permissions for an Ordering System

**Context:** A company's IDP has 12 application teams, managed PostgreSQL, cache, queues, private object storage, Kubernetes, IAM, a secret manager, a service catalog, and a self-service workflow API. Team **team-sales** builds two workloads: **sales-api** and **email-worker** in dev/test.

Across one month, there are 160 independent binding creation needs after deduplicating retries:

- 120 needs fall under supported offerings and policies.
- 96 of the 120 eligible needs choose the IDP.
- 78 of 96 bindings reach READY using consumer identity without platform intervention.
- 18 bindings remain incomplete: 7 network/TLS errors, 5 permission/trust errors, 4 IAM propagation timeouts, and 2 inconsistent workflow states.
- 6 bindings belong to retired apps yet have not been revoked.
- One app uses a database role permitted to create other roles because the provisioning module over-granted it.

### Requirements

1. Draw a diagram distinguishing developer identity, IDP API, provisioner identity, workload identity, and provider/backend.
2. Choose separate logical identities for dev sales-api, dev email-worker, and a migration job; explain why not to share.
3. Design PostgreSQL, queue, and object storage permission matrices by consumer; separate read/write, publish/consume, and admin.
4. Distinguish **Authn**, **Authz**, **network connectivity**, **TLS**, and **binding READY** with failure examples.
5. Write an asynchronous binding-creation API request/response using an idempotency key and containing no plaintext secrets.
6. Propose non-destructive positive and negative authorization checks.
7. Describe handling when the provider already created a DB role while the network policy is not yet synced.
8. Design a revocation flow after email-worker retires; explain how still-valid tokens and sessions must be handled.
9. State guardrails required when another team requests read-only access to team-sales's reporting database.
10. Calculate coverage, in-scope adoption, IDP binding success, in-scope completion, and overall self-served demand.
11. Set four outcome/operational metrics and four security guardrails for the pilot.
12. Recommend a post-pilot decision when completion is fairly strong yet over-privileged roles and orphaned bindings exist.

### 30.1. Calculation Guide

\[
\text{Coverage}=120/160=75\%
\]

\[
\text{In-scope adoption}=96/120=80\%
\]

\[
\text{IDP binding success}=78/96=81.25\%
\]

\[
\text{In-scope self-service completion}=78/120=65\%
\]

\[
\text{Overall self-served demand}=78/160=48.75\%
\]

The 81.25% success rate applies only to journeys that chose the IDP. It cannot be called serving 81.25% of all demand.

### 30.2. Solution Hints

- `sales-api` can hold DB DML rights on its business schema and queue publish rights, but **not** SUPERUSER or queue purge.
- `email-worker` can receive/ack on the queue; do not grant database or bucket reads by default if unneeded.
- The migration job holds bounded DDL rights with a separate CI/CD identity.
- Private networking, TLS server verification, and IAM/DB ACLs must all be right; missing any layer means the binding is not READY.
- Excess privileges and 6 orphaned bindings are **guardrail failures** to fix before expanding. Never accept them by widening IAM roles.
- Upon revocation, handle remaining valid tokens/sessions per engine/provider and run suitable negative access checks; never claim instant invalidation blindly.
- The organization should fix RBAC mapping, integrate lifecycle-tied reconciliation/revocation, verify negative authorization, and repeat the pilot on a broader cohort.

## 31. Release Checklist for Identity and Connectivity Capabilities

| Question | Required Evidence |
| --- | --- |
| Are human, provisioner, and workload identities separated? | Trust boundaries clearly described |
| Are identities bound to the right service owner/environment? | Service catalog/registry verified |
| Are least-privilege role/action profiles defined? | Permission matrix and DB/queue/storage ACLs |
| Does federation trust verify iss/sub/aud? | Negative trust tests and policy reviews |
| Are secure secret/reference mechanisms used? | No plaintext credentials in APIs/logs/repos |
| Are token lifetime, refresh, and revocation clear? | Credential lifecycle contract, expiry tested |
| Are Kubernetes API permissions kept closed unless needed? | ServiceAccount and RBAC reviews |
| Are private networking, DNS, routes, and egress accurate? | Runtime connectivity tests |
| Are TLS and server identity verified? | Certificate verification never disabled |
| Is binding separated from resource provisioning? | Separate lifecycles and IDs |
| Is the caller authorized on both consumer and resource? | Authz/trusted ownership checks |
| Are approvals required for cross-team/sensitive data classes? | Audits, resource owner/data steward |
| Are idempotency and reconciliation present? | Retries do not create duplicate grants/roles |
| Are partial failures handled? | FAILED/PENDING + step + remediation |
| Is READY probed in consumer context? | Not merely provider available |
| Are both positive and negative access tested? | Non-destructive test artifacts |
| Are policies enforced server-side/provider-side? | Bypassing the portal is still blocked |
| Do data-plane rights stay within provisioning bounds? | Separation of duties |
| Are CI/CD and migration identities separate? | Never reuse app runtime admin |
| Is revocation triggered on app/resource retirement? | Lifecycle hooks, owner, and expiry |
| Are remaining valid tokens/sessions accounted for? | Revocation semantics and incident paths |
| Is drift/permission-creep detection active? | Desired state compared with actual grants |
| Is auth/connectivity monitoring enabled? | Correlation IDs, error codes, dashboards |
| Do support routes have clear owners? | IAM/network/DB provider escalation |
| Are metrics and guardrails tracked? | Coverage, READY, privilege violations, stale bindings |
| Is there a break-glass runbook? | Authority, duration, and audit |
| Are policies/bindings/identities versioned? | Migration and backward compatibility |
| Was the pilot verified? | Real users completed jobs securely |

## 32. Key Takeaways

- **Provisioning resources** and **granting applications permission to use resources** are distinct capabilities. Resource existence does not prove app usability.
- A valid access path simultaneously requires **identity, trust, authorization, networking, transport protection, configuration/binding, and readiness verification**.
- Separate **developer identity**, **IDP/provisioner identity**, and **workload runtime identity**; never place cloud/database admin permissions inside app containers.
- Apply **least privilege** across subject, action, resource, and context; database runtime, migrations, queue producers/consumers, caches, and bucket writers require different profiles.
- Workload identity federation and short-lived tokens reduce reliance on static secrets, yet still require validating **issuer, subject, audience**, refresh, and revocation semantics.
- Kubernetes ServiceAccounts, cloud IAM, database grants, NetworkPolicies, and application authorization have independent scopes. Never assume one layer covers the others.
- **Service binding** is a consumer–resource contract covering permissions, networking, credential references, status, owner, and lifecycle. Bindings should be created, updated, and revoked independently of instances.
- **API 202 Accepted is not READY.** READY requires verifying the application's actual identity and connection path; both positive and negative authorization matter.
- IAM/network/secret changes can be asynchronous. **Idempotency, reconciliation, bounded retries, auditing, and partial-failure handling** are essential.
- Rotation, token renewal, owner transfers, revocation, break-glass access, and lifecycle cleanup are core product features, not manual afterthoughts.
- Measure self-service completion to READY alongside **excessive privilege, orphaned bindings, secret/token leaks, false denials, cost, and incidents**. Never trade security for completion numbers.
- A golden path succeeds when applications **access the right resources, with the right permissions, over the right network, with reliable operations and revocation** within published support scope.

**Self-check question:** A workload can connect to PostgreSQL over TLS, yet uses a SUPERUSER role, a non-expiring token, and its binding lingers after the service retired. Can you call that state READY under a safe IDP contract? Point out every broken boundary, the remediation plan, and how to verify the fix's effectiveness.
