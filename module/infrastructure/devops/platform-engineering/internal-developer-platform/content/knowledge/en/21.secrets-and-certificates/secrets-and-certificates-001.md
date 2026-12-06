# Separating Secret Values from Metadata Displayed in the Catalog

## 1. Why Is the Boundary Between the Catalog and Secrets a Core Design Decision?

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, an **Internal Developer Platform (IDP)** is designed as **an internal product** that enables developers to self-create services, provision resources, and deploy via standardized paths (*golden paths*). Capabilities such as the **service catalog**, software templates, self-service APIs, policy checks, secrets/certificates management, and platform operations must work together so developers complete their jobs without stitching together separate systems on their own.

Suppose a developer looks up the **orders-api** service in the catalog. That person may need to know:

- Which team owns the service, which environments it is deployed to, and what type of database it uses.
- Who owns the TLS certificate and when the certificate needs to be renewed.
- Which **workload identity** the application uses to access a secret.
- Whether a secret reference has been configured and whether there are any synchronization errors.
- Where to submit an access request or report an incident when the service cannot read a secret.

To answer these questions, the catalog **does not need** to display database passwords, access tokens, TLS private keys, JWT signing private keys, or certificate bundle contents that include private keys. If the catalog returns those values through APIs, the UI, logs, or search tools, a discovery capability intended for a broad audience turns into a **secret distribution channel**.

**Principle:** the catalog stores and displays **authorization-classified metadata** to describe resources, ownership, status, and how to request access. **Secret values** must reside in a secret management system or an approved storage mechanism; only **authorized workloads or principals** receive the values through a controlled delivery path. Knowing that a secret exists **does not equal** having permission to read that secret.

This lesson focuses on the data boundary between the **catalog** and **secret/certificate management**, especially in self-service journeys such as creating a service, provisioning a database, setting up TLS/mTLS, deploying, and rotating secrets. After this lesson, learners can:

1. Distinguish **secret values**, internal public metadata, restricted metadata, and secret references.
2. Design a catalog schema that is useful to developers without putting secret values into the search data plane.
3. Describe runtime access flows using appropriate identity, authorization, policy, and audit controls.
4. Properly handle the characteristics of certificates, private keys, versions, and rotation lifecycles.
5. Identify leakage paths across templates, API responses, UIs, indexes, logs, telemetry, and data exports.
6. Define acceptance criteria, tests, and guardrails for a golden path that handles secrets securely.

## 2. Terminology: Secret Values Are Not the Same Thing as Metadata

A well-governed system separates multiple categories of data with different protection requirements. Never lump every secret-related field together under "secret" and handle them arbitrarily.

| Concept | Example | Purpose | Default Handling |
| --- | --- | --- | --- |
| **Secret value** | Password, private key, API token, signing key | Authenticate, sign, decrypt, or access resources | Do not store/display in the catalog |
| **Secret reference** | Logical identifier of a registered credential | Bind a workload to a managed secret | May be stored as controlled metadata; grants no read permission |
| **Secret metadata** | Type, owner, environment, purpose, rotation state | Discovery, governance, operational support | Authorize by sensitivity; contains no value |
| **Service metadata** | Service ID, team owner, runbook link | Lookup and accountability | Display only within permitted scope |
| **Credential policy** | Who can read, from which identity, in which environment | Authorization and protection | Managed in the appropriate policy/IAM system |
| **Public certificate** | X.509 certificate containing only public key and attestation info | Verify identity and trust chain | Not a private key, though contents/metadata may still require restriction |
| **Certificate private key** | Private key corresponding to the public key | TLS termination, mTLS, digital signing | High-protection secret value |
| **Audit metadata** | Read/rotate request, outcome, and timestamp | Investigation, auditing, and compliance | Record only necessary data; restricted access |

### 2.1. What Is a Secret Value?

A **secret value** is information that, if exposed, could allow another principal to impersonate, access, or operate beyond its authorization. This includes:

- Database or service account passwords.
- API keys, access tokens, refresh tokens, OAuth client secrets.
- TLS/mTLS private keys, SSH private keys, JWT or artifact signing keys.
- Symmetric encryption keys, credentials for connecting to external systems.
- Contents in configuration files containing sensitive fields, such as a connection string with a password.

It is not only fields named **password** that are sensitive: a URL containing a username/password, a token in a query string, an Authorization header, or credentials encoded in Base64 must still be treated as secrets. **Base64 encoding is not a value-protection mechanism**.

### 2.2. Displayable Metadata Is Not Public by Default

The catalog might state "the service uses a managed secret for PostgreSQL staging," "the certificate is approaching renewal," or "the owner needs to complete rotation." That metadata supports operations, yet you still must consider:

- Does the secret name reveal a vendor, customer, sensitive environment, or privileged account?
- Does the secret path expose organizational structure, tenants, accounts, or operational targets?
- Does certificate metadata such as **Subject Alternative Name (SAN)** expose internal hosts?
- Should one service be able to see another service's metadata?
- Do permission and error states reveal that a resource exists to unauthorized users?

Therefore, **containing no secret value** is a necessary condition, but **not sufficient**. Metadata still requires **classification, authorization, and viewer-scoped filtering**.

### 2.3. A Reference Is a Pointer, Not a Credential

A secret reference should represent a **logical relationship and identifier** between a consumer and a credential. For example:

- Service **orders-api** requires a **database-reader** credential in the **staging** environment.
- The platform stores a **non-secret reference ID** to look up status.
- An authorized component maps that reference to the actual secret version in the secret manager.
- When the workload starts, identity and policy determine whether to issue the secret value.

Do not use a **secret URL containing a token** as a reference in the catalog. A reference must also not act as a **bearer credential**: merely knowing the reference string must never be enough to read the value. If an ID is hard to guess yet the API lets anyone possessing the ID read the secret, that is an authorization flaw, not secure design.

## 3. Trust Domains: Catalog, Control Plane, Secret Store, and Runtime

The catalog is used broadly for **discovery**, while the secret manager and runtime operate on the **authorized secret-delivery** path. Responsibilities and the data crossing each domain must be clearly separated.

~~~mermaid
flowchart TB
    DEV[Developer / Portal / CLI] -->|Look up service and metadata per permissions| CAT[Service catalog]
    DEV -->|Request provisioning/change of reference and policy| API[IDP control plane / Self-service API]
    API -->|Check owner, identity, quota, policy| POL[Authorization / Policy]
    API -->|Register alias and filtered metadata| CAT
    API -->|Manage secrets via backend authorization| VAULT[Secret manager / PKI]
    WORK[Workload with verified identity] -->|Request credential with authorization and audit| VAULT
    VAULT -->|Secret value only to authorized consumer| WORK
    CAT -.->|Only alias / status / links without secret values| WORK
~~~

The diagram is a **conceptual architecture** and does not mandate that workloads connect directly to the secret manager. Depending on the platform, secrets may be delivered via an agent, sidecar, volume, CSI driver, or equivalent integration mechanism. The **protection boundary** remains unchanged: secret values do not pass through the catalog as lookup data.

### 3.1. Separated Responsibilities

| Component | Permitted Responsibilities | Should Not Be Responsible For |
| --- | --- | --- |
| **Service catalog** | Display service, owner, credential type, alias, status, and support guidance per permissions | Storing or returning secret values, private keys, plaintext connection strings |
| **IDP control plane** | Orchestrate requests, verify identity, enforce policy, create mappings and status | Writing values to logs/events or UI responses for users who do not need them |
| **Secret manager/PKI** | Store, issue, rotate, revoke, and audit secrets/keys/certificates | Trusting any request solely because the caller knows the reference |
| **Runtime integration** | Fetch and deliver values to authorized applications in the appropriate environment | Re-sharing secrets via the catalog, logs, build artifacts, or debug endpoints |
| **IAM/policy** | Define read/change permissions per identity, secret, action, and context | Treating catalog view permission as equivalent to secret read permission |
| **Developer** | Discover, request valid permissions, check status, and operate the service | Having to copy passwords/private keys via tickets or portals to get the job done |

An organization may combine some components into the same technical product, but **responsibilities and access permissions** still need separation at the logical design level.

### 3.2. Catalog View Permission Must Not Become Secret Decryption Permission

These are two completely different operations:

1. **Read service metadata:** indicates whether a resource/secret alias exists and how it is governed within the viewer's scope.
2. **Read secret value:** returns data that can be used to authenticate or decrypt.

The second read permission must be checked separately at the **value-issuing boundary**, based on the workload/principal's verified identity, intended purpose, environment, version, and policy. Do not check permissions only in the UI and assume the backend or API cannot be called directly.

### 3.3. Metadata Write Permissions Also Require Protection

Someone authorized to edit an alias in the catalog or a backend mapping could **redirect a workload to another secret**, even without seeing the value at edit time. Therefore, separate these permissions:

- **View metadata:** view information within scope.
- **Create/change reference:** propose associating a secret with a service.
- **Approve binding:** confirm the service, environment, purpose, and owner are valid.
- **Read/rotate/revoke value:** performed only by authorized identities/roles in the secret management system.
- **Audit:** view operation history within granted scope.

Do not allow arbitrarily changing a service's reference to a secret belonging to another service/tenant merely by editing a YAML field. Policies at the control plane and secret manager must prevent **confused-deputy** attacks: a highly privileged backend must not use its own permissions to read and return secrets to an insufficiently authorized caller.

## 4. Classifying Catalog Data by Visibility Level

A practical approach is to design **distinct projections** for broad internal access, owning team members, and authorized administrative actors. These do not have to be three separate databases; what matters is that the API, index, and UI enforce **consistent access control**.

| Field | Can Be Broadly Visible in IDP? | Conditions / Notes |
| --- | --- | --- |
| Service ID and owner group | Usually yes, per policy | Used for discovery, though sensitive services may be restricted |
| Credential purpose/type | Possibly yes | "database access" is safer than exposing sensitive endpoints/accounts |
| Secret logical alias | Depends on sensitivity | Use aliases that do not contain customer names or privilege details |
| Environment | Per permissions | Production details may need restriction |
| Binding status | Per permissions | "configured", "invalid", "action required"; do not expose value |
| Last check/rotation date | Per permissions | Helpful for owners; avoid leaking overly detailed access logs |
| Certificate expiration date | Per permissions | Supports TLS operations; no private key attached |
| Certificate fingerprint | Per usage need | Can aid verification, still metadata governed by policy |
| Secret manager physical path | Usually restricted | Can expose topology/tenants and enable enumeration |
| Secret version identifier | Usually restricted | Expose only when needed for troubleshooting/rollout |
| Raw secret value | **No** | Absent from catalog schema or projections |
| TLS private key / PEM key bundle | **No** | Only in an approved secret/key store or HSM |
| Password/token in URL or annotation | **No** | Avoid even encoded or base64 data |

### 4.1. "Hiding in the UI Only" Is Not Enough

Masking content with asterisks on a web page does not protect a secret if:

- The Catalog API already returns plaintext in JSON and the frontend only masks it during rendering.
- The value resides in HTML, the JavaScript bundle, client state, or browser devtools.
- The search index indexes the secret in a full-text field even if the UI hides it.
- GraphQL/APIs allow querying another field that returns the value.
- Exports, webhooks, plugins, or analytics receive the data before the UI masks it.

**Stronger rule:** a secret value **is never an attribute of a catalog entity**, never enters the indexing pipeline, and is never serialized in catalog responses. This is an architectural design constraint, not a CSS rule.

### 4.2. Two Projections of the Same Service

**Projection for users with catalog view permission:**

~~~yaml
# Conceptual structure example, not a standard schema of a specific product.
service:
  id: orders-api
  owner: orders-team
  environment: staging
credentials:
  - alias: orders-db-reader
    purpose: database-read
    status: configured
    managed_by: platform-secrets
    support_owner: platform-runtime
certificate:
  binding_alias: orders-staging-tls
  managed: true
  lifecycle_status: healthy
~~~

**Projection for users with appropriate operational permissions** may add:

~~~yaml
service: orders-api
secret_bindings:
  - alias: orders-db-reader
    scope: staging
    logical_reference_id: secretref-7f3a
    target_workload_identity: service-orders-staging
    rotation_state: current
    last_verified_at: "2026-11-18T08:00:00Z"
certificate_bindings:
  - alias: orders-staging-tls
    certificate_record_id: certrec-18e2
    renewal_status: scheduled
    expiry_window: "within-30-days"
~~~

These values are **illustrative identifiers and states**, not secrets. If a reference ID/path or workload identity remains sensitive under the organization's threat model, permit them only in appropriately authorized projections.

### 4.3. Fields to Strictly Avoid in Entities

~~~yaml
# ANTI-PATTERN - UNSAFE STRUCTURE, PLACEHOLDERS ONLY.
service:
  id: orders-api
  database_password: "EXAMPLE_VALUE_MUST_NOT_APPEAR_IN_CATALOG"
  access_token: "EXAMPLE_VALUE_MUST_NOT_APPEAR_IN_CATALOG"
  tls_private_key: "EXAMPLE_VALUE_MUST_NOT_APPEAR_IN_CATALOG"
  connection_url_with_password: "EXAMPLE_VALUE_MUST_NOT_APPEAR_IN_CATALOG"
~~~

Do not merely "change the field to hidden." **Remove value fields from the catalog contract**, purge previously indexed/cached data if any exists, assess exposure scope, and **rotate/revoke** credentials according to incident response procedures if exposure is suspected.

## 5. Schema Design: Minimal Metadata, Explicit Bindings, and Source of Truth

A good catalog entity describes the **relationship** between a service and the kind of secret it needs, rather than carrying the secret itself. To avoid creating additional operational debt, define an **authoritative data source** (*source of truth*) for each attribute.

### 5.1. Data Responsibility Table

| Data | Authoritative Source | Catalog Role |
| --- | --- | --- |
| Service ID, owner, workload type | Maintained service/ownership registry | Display and link; has an update workflow |
| Credential type and purpose | Service contract or validated request record | Display description per permissions |
| Logical reference ID | Secret-binding registry / IDP control plane | Point to binding; never resolve to plaintext |
| Secret value and versions | Secret manager or appropriate KMS/HSM/key management system | **Never store and never serve** |
| Secret read permissions | IAM, policy engine, and secret manager | May display aggregated permission status if permitted |
| Rotation/revocation activity | Secret lifecycle controller / PKI | Display status, deadlines, and operational owner |
| Certificate status | PKI/certificate controller | Display filtered expiry/renewal metadata |
| Secret access audit | Separately protected audit store | Link or scoped aggregate queries only |

If the catalog independently maintains **rotation = healthy** while the secret manager has actually revoked that version, the metadata will mislead operators. Require a source of truth, update timestamps, and defined behavior when data is out of sync.

### 5.2. Separating Public and Operational Views by Schema

A conceptual contract for **metadata without secret values**:

~~~yaml
api_version: idp.example/v1
kind: SecretBindingMetadata
metadata:
  binding_id: sb-orders-db-staging
  owning_service: orders-api
  owner_group: orders-team
  classification: restricted-operational
spec:
  purpose: database-read
  environment: staging
  secret_alias: orders-db-reader
  consumer_workload: orders-api-staging
  delivery_mode: workload-secret-integration
status:
  binding_state: active
  rotation_state: current
  last_validated_at: "2026-11-18T08:00:00Z"
  next_action: none
~~~

These fields are solely to explain the **data model**, not a Backstage, Kubernetes, Vault, or product-specific schema. Designers must confirm which fields could be inferred as sensitive and decide on suitable projections and roles.

**Do not add** fields such as `credential_value`, `private_key_pem`, `raw_connection_string`, `decrypted_payload`, `vault_response`, or `debug_dump`. Do not provide an **expand=true** option on the catalog API to load them, even if restricted to privileged groups; reading values requires a dedicated flow controlled at the secret store.

### 5.3. Separating Logical References from Physical Storage Locations

Suppose a team switches secret manager providers or restructures its path hierarchy:

- **Logical alias:** `orders-db-reader` for `orders-api` in `staging`.
- **Physical locator:** exact storage location managed by an authorized backend.
- **Secret version:** currently issued version and verification status.
- **Consumer binding:** which identity is authorized to read that purpose.

The catalog only needs the logical alias and minimal operational info. The control plane/secret-binding registry maps it to the physical locator and version. As a result, users do not have to update large numbers of catalog entities whenever the secret store changes.

Do not use **alias names or locators as proof of ownership**. Anyone who can see or guess an alias must still be denied if identity/policy does not permit access. In addition, when renaming an alias, check for collisions and potential impact on existing workloads.

### 5.4. Stateful Metadata and Reliability

States to distinguish:

| State | Meaning | What the UI Should Communicate |
| --- | --- | --- |
| **configured** | Logical mapping created | Does not yet assert the workload can read |
| **access_verified** | Secret retrieval verified via an authorized path | Includes verification timestamp and scope |
| **rotation_due** | Due date/condition for rotation reached | Owner and action guidance |
| **rotation_in_progress** | Replacing version or updating consumers | Do not treat result as stable yet |
| **out_of_sync** | Metadata and secret system disagree | Warn against relying on metadata to confirm health |
| **revoked** | Credential/version is no longer valid | Prevent dependent workflows from treating it as successful |
| **unknown** | No trustworthy evidence yet | Do not display as healthy/compliant |

State names are design examples. For secrets with multiple consumers, binding-level status can differ from version status: a new secret has been created, but one consumer has not picked it up yet. Collapsing everything into "active" makes root-cause analysis difficult for on-call responders.

## 6. Secret Access Flow: Authenticate at Runtime, Not from the Catalog

### 6.1. Service and Binding Creation Flow

A golden path for creating an HTTP API with a database can run as follows:

1. Developer selects template, service ID, owner, environment, and resource profile.
2. IDP validates the requester's identity, scope conditions, quota, and policy.
3. Platform creates the resource and registers a managed **secret binding**.
4. IDP stores the **alias, purpose, owner, and status** in the registry/catalog per permissions.
5. The runtime workload uses the appropriate **workload identity** to retrieve the credential from the designated system.
6. The workload tests connectivity, verifies required permissions, and reports **usable** status.
7. The UI/catalog displays **task completion success**, without displaying the secret value.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant IDP as IDP API / Orchestrator
    participant IAM as IAM / Policy
    participant Store as Secret manager
    participant Cat as Service catalog
    participant App as Workload
    Dev->>IDP: Request resource + service identity
    IDP->>IAM: Validate requester, scope, quota
    IAM-->>IDP: Allowed or denied with reason
    alt Allowed
        IDP->>Store: Create/associate credential under backend authorization
        Store-->>IDP: Opaque reference / operation status
        IDP->>Cat: Save metadata and logical binding only
        IDP-->>Dev: Request ID + status URL (no secret value)
        App->>Store: Authenticate using workload identity
        Store->>IAM: Check read permission for this binding
        IAM-->>Store: Allow only if valid
        Store-->>App: Secret value on authorized protected channel
        App-->>IDP: Verify connection / report safe result
        IDP-->>Dev: Usable / blocked / failed status
    else Denied
        IDP-->>Dev: Reason and authorized next action
    end
~~~

This diagram illustrates **keeping values out of the Developer UI/Catalog**. An actual system may deliver secrets through an agent/sidecar, CSI, external secret operator, or injected file; in those cases, permissions on intermediate components, namespaces, nodes, and places where data may be written or cached must be controlled.

### 6.2. Requester Identity Differs from Workload Identity

A developer may be authorized to **submit a binding creation request**, without necessarily being authorized to **read the secret value**. An application may be granted read-only access to the credential needed for its job, even if the developer cannot view plaintext.

Examples:

| Principal | Actions Potentially Permitted | Permissions That Must Not Be Inferred |
| --- | --- | --- |
| Orders team developer | View `orders-api` metadata, request staging binding | Read plaintext database password or production secrets |
| Deploy pipeline | Deploy reference configuration and verify status | Download all secrets of other teams |
| `orders-api` staging workload | Read only the assigned staging credential | Read production credentials or `payments-api` secrets |
| Platform operator | Troubleshoot binding errors and view permitted audits | Default permission to view all secret values |
| Authorized service owner | Approve rotation or binding changes | Bypass secret manager policies |

Prefer **specific, scoped, short-lived identities** rather than sharing one high-privilege token across multiple services. Avoid letting an IDP server use superuser privileges to fetch plaintext and "proxy" it to any user able to call an endpoint.

### 6.3. Authorization Must Be Checked Where the Value Is Issued

For a request to read a secret, verify at least:

- **Who:** verified identity, workload identity, or user role.
- **What:** secret/resource, action (read, rotate, revoke, update).
- **Where:** environment, namespace/project/tenant.
- **Why/scope:** service owner, purpose, and valid binding.
- **When:** validity period, revocation state, session/lease conditions.
- **Under which policy:** policy version and audit decision.

The catalog may show "binding exists" without granting actual access; the secret manager must deny access if the principal is invalid. Do not rely solely on hard-to-guess reference IDs, naming conventions, or callers being on an internal network.

### 6.4. Secure Delivery Is Part of the Self-Service Experience

Self-service is effective when developers can:

1. Initiate a valid binding.
2. See pending/configured/verified status, owner, and actionable error guidance.
3. Know which service identity will be used and see evidence of a successful connection.
4. Self-request rotation or revocation **within permitted bounds**.
5. Avoid copying passwords into tickets, sending tokens over chat, or storing private keys in repositories.

The system may require approval for special cases, but approvals must have clear status and owners. "Having a secret request form" does not prove self-service if a platform engineer still has to hand-deliver the password afterward.

## 7. Access Policy and Multi-Environment Isolation

In a multi-team IDP, a validly named reference can still have the wrong **owning team, environment, or purpose**. A major risk is accidentally using a production credential in staging or binding another service's secret.

### 7.1. Least Privilege by Service and Environment

An illustrative policy description:

~~~text
ALLOW read-secret IF
  caller.is_authenticated
  AND caller.kind == workload
  AND caller.service_id == binding.consumer_service_id
  AND caller.environment == binding.environment
  AND binding.status == active
  AND caller.has_valid_runtime_attestation
  AND binding.purpose IN allowed_purposes_for_caller
  AND no_explicit_deny_applies

OTHERWISE DENY AND AUDIT
~~~

This is **pseudocode**, not a runnable policy for OPA, IAM, or a specific product. Depending on the platform, attestation may be a verified workload identity token, service account claims, or another trusted mechanism. Each environment must define **verifiable security conditions**, never trusting a user-supplied string as an identity.

### 7.2. Distinguishing Administrative Actions

| Action | Control Principle |
| --- | --- |
| View metadata | Catalog authorization by team, service, classification |
| Create reference/binding | Verify service ownership, environment, and purpose |
| Change consumer identity | Appropriate verification and approval; prevent attaching another team's secret |
| Retrieve secret value | Secret manager evaluates identity and permissions at read time |
| Rotate credential | Authorized role, consumer impact assessment, audit, and recovery plan |
| Revoke/retire | Dependency check; emergency workflow when exposed |
| View detailed audit | Restricted to authorized investigators, avoiding unnecessary metadata exposure |

**Check both reads and writes.** If someone only has write access to a mapping but can set `consumer_id` to a high-privilege identity they control, they can indirectly gain read access. When approving a binding, the backend must verify ownership relationships and change permissions on **both source and target objects**.

### 7.3. Failure Modes to Define

- **Unknown reference:** must not issue a value; return a status error that does not enumerate secrets.
- **Unauthorized:** deny before resolving or returning sensitive data; record a filtered audit entry.
- **Stale owner:** block sensitive changes or require re-verification.
- **Staging identity pointing to production secret:** block via environment binding and policy.
- **Secret version revoked:** runtime must not receive the old version; controlled refresh/recovery must exist.
- **Secret manager unavailable:** use only pre-designed cache/lease mechanisms within TTL and risk limits; never fall back to plaintext in the catalog.
- **Rotation in progress:** track consumer status; do not declare completion while part of the workload still uses the old credential.

A permission error can guide users with "contact owner / register binding" without confirming whether a specific production secret exists behind that reference name.

## 8. TLS/mTLS Certificates: Which Parts Are Public, Which Must Stay Secret?

A digital certificate contains fields such as **public key, subject, issuer, validity period, serial number, SAN, and CA signature**. A public certificate alone usually **does not contain a private key**. However, in operations, many bundle files or secret objects contain **both the certificate chain and the private key**, so you cannot look only at a filename and conclude the data is safe for the catalog.

### 8.1. Identifying Data Types Correctly

| TLS/PKI Data | Nature | Appropriate Handling |
| --- | --- | --- |
| Public (leaf) certificate | Certificate containing public key and identity info | Cryptographically public, though host/tenant metadata may be restricted |
| Certificate chain/intermediate CA | Public trust verification chain | Distributable to appropriate clients; verify trust source |
| Private key matching certificate | Secret that creates signatures or completes TLS handshakes | Store/deliver only via appropriate key store; never in catalog |
| PKCS#12/PFX containing private key | Bundle that may contain a private key | Treat as a secret even if the file is labeled "certificate" |
| Keystore password | Secret value | Never in catalog, URLs, or logs |
| Certificate fingerprint | Identifier derived from the public certificate | Use for verification when needed; may restrict by context |
| Subject/SAN/issuer | Identity and trust metadata | May expose sensitive hostnames or topology |
| Expiry/renewal state | Lifecycle metadata | Useful for role-scoped dashboards |
| CA private signing key | CA's signing key | Protected in CA/HSM system; strictly limited access |

**Do not confuse them:** a public certificate is not a secret value, yet a **certificate object** or keystore file may contain a private key. Nor should every internal SAN be assumed public to every employee.

### 8.2. Only Necessary Metadata Appears in the Catalog

Example of a managed TLS binding:

~~~yaml
# Metadata example (contains no PEM or private key).
service:
  id: orders-api
  owner: orders-team
certificate_binding:
  alias: orders-staging-ingress
  environment: staging
  usage: server-tls
  managed_by: approved-pki
  public_cert_record: certrec-b417
  renewal_mode: automated
  status: healthy
  days_until_expiry: 42
  support_owner: platform-pki
~~~

Do not store `private_key_pem`, keystore passwords, tokens for calling the CA, or raw key material. If `public_cert_record`, SAN, or exact expiry poses an internal host exposure risk, use a restricted projection or summary status such as **renewal_due** instead of details.

### 8.3. Issuing Certificates and Private Keys

A sound PKI flow typically includes:

1. A workload or authorized component requests a certificate identity for the proper service/environment.
2. The PKI verifies the requester's identity, permitted SAN/purpose, and validity policy.
3. The private key is generated and protected inside the appropriate trust boundary, ideally never exported from an HSM/keystore if the model allows.
4. The certificate is issued, deployed through a controlled path, and bound to a valid consumer.
5. The catalog receives **binding status, ownership, and expiry** per permissions, not the private key.
6. The system verifies real TLS/mTLS, trust chain, and rotation results before reporting completion.

Avoid cases where someone has to **copy a private key from a portal**, send files over chat, or commit them to a repository. For mTLS, you must also check **mutual authentication**, trust policy, and certificate lifecycles for both client and server.

### 8.4. Do Not Confuse "Has a Certificate" with "TLS Is Working Properly"

An unexpired certificate does not guarantee:

- The key and public certificate match.
- The server presents the right chain and the endpoint has a certificate with the right SAN.
- The trust chain is valid on intended clients.
- TLS configuration meets protocol/cipher and hostname verification policies.
- The private key has not been compromised or the certificate revoked.
- Every replica has received the new certificate version after rotation.

Thus the catalog status **certificate_configured** is only one step. **TLS operational success** requires checks matching the workload and clients, not just reading the expiration date.

## 9. Secret and Certificate Lifecycle: Create, Issue, Rotate, Revoke, Retire

Separating values from metadata must be maintained across **the entire lifecycle**. A design that is secure at creation time yet logs the secret during rotation or archives it during revocation is still a leak.

### 9.1. Required Stages

| Stage | Control Plane Actions | Data the Catalog Should Keep |
| --- | --- | --- |
| **Request/approve** | Determine service, purpose, identity, environment, and policy | Alias, owner, request status, filtered reason |
| **Create/issue** | Generate or obtain credential/certificate in appropriate store | Binding ID and status, no raw value |
| **Distribute/use** | Deliver value via runtime identity to authorized consumer | Verified access status, no token |
| **Monitor** | Check TTL, expiry, issuance failures, drift, consumer health | Aggregated signals, owner, and permitted deadlines |
| **Rotate/renew** | Issue new version, migrate consumers, verify, revoke old version | Authorized rotation state, version state |
| **Revoke** | Invalidate credential/certificate when necessary | Revoked/action required; do not retain old copies |
| **Retire** | Remove binding, revoke permissions/resources, follow retention | Retired status and audit reference |

### 9.2. Rotation Is Stateful, Not Just Replacing a Value in the Store

Changing a password in the secret manager **is not enough** if the application still holds the old credential in memory, a connection pool, or a mounted file. For certificates, replacing a certificate record is also insufficient if the load balancer or sidecar has not reloaded.

A proper rotation cycle:

~~~mermaid
flowchart TD
    A[Due / start rotation] --> B[Check owner, policy, and consumers]
    B --> C[Issue new credential or certificate version]
    C --> D[Distribute via protected path]
    D --> E[Consumer reload / reconnect / planned rollout]
    E --> F{Consumers and health verified?}
    F -->|No| G[Halt, investigate, recover per policy]
    G --> E
    F -->|Yes| H[Revoke old version when safe]
    H --> I[Audit and update rotation status in catalog]
~~~

**Do not assume two credentials can always be used simultaneously.** Dual-key/overlap support depends on the target system and risk profile. Some systems allow only one password, while others permit multiple tokens/keys or certificates during transition. Designs must specify switchover timing, timeouts, feasible rollbacks, and emergency handling for old versions.

### 9.3. Short-Lived Certificates and Workload Identity

Where appropriate, prefer verified workload identities and short-lived credentials/certificates that are automatically issued and renewed. This reduces reliance on shared long-lived passwords and limits exposure impact. However:

- The issuance system must be reliable with appropriate availability.
- Runtime must handle reload/renewal prior to expiry.
- Monitor issuance/renewal errors and alert early enough relative to actual lifetimes.
- Do not store short-lived issuance tokens in the catalog, search index, or logs.
- Have a recovery plan if the CA/secret manager suffers an outage without breaking protection policies.

"Short-lived credential" does not mean skipping audit or authorization. A short-lived value is still a secret while it remains valid.

### 9.4. Detecting and Handling Leaks

When a value is discovered to have appeared in the catalog, logs, or repositories:

1. **Stop further spread:** isolate endpoints, fix serializers/schemas, and block related indexes/exports.
2. **Assess exposure scope:** which users or systems may have accessed caches, replicas, backups, and related audits.
3. **Rotate/revoke** the suspected credential per incident procedures; keys may require extra steps.
4. **Handle copies** in caches/indexes/artifacts/logs according to retention, legal, and incident response policies.
5. **Verify consumers** have switched to the new credential and any improperly granted permissions are revoked.
6. **Fix root cause**, add tests to prevent recurrence, and document the timeline.

**Merely removing the field from the UI does not fix plaintext already sitting in caches or exports.** Nor should the secret value itself be posted in incident tickets.

## 10. Common Leakage Paths Outside the Catalog Database

Even when the catalog schema has no password field, secrets can still leak via **indirect data paths**.

### 10.1. Threat Scenario Table

| Location | Risk Scenario | Recommended Control |
| --- | --- | --- |
| **Software template** | Developer enters secret into form; engine renders plaintext into repo | Template accepts only aliases or requests secret bindings; validate schema |
| **Portal/browser** | API returns raw value and frontend masks with asterisks | Keep values out of responses, client state, HTML, and network payloads |
| **GraphQL/REST** | Debug endpoint or expand field returns secret | Strict schema/allowlist, server-side authorization, regression tests |
| **Catalog ingestion** | Plugin imports file containing password from repo/CI | Sanitize before ingest, strip sensitive fields, reject violating records |
| **Search/index** | Full-text search indexes connection string or private key | Index allowlist, export testing, purge on incident |
| **CI/CD** | Environment variables/logs/command lines print tokens | Mask per policy without relying solely on masking; avoid echo, restrict scope |
| **Observability** | Structured logs/traces/exceptions record request headers | Schema-based redaction, data minimization, access control |
| **Event bus/webhook** | `resource.created` event includes provider response containing credential | Event contract carries state/IDs only; test consumers and replay |
| **Backup/export** | Snapshot or CSV export of catalog contains old plaintext | Inspect schema and history; encryption/access/retention |
| **GitOps/repository** | YAML/Helm values contain base64 secrets and are committed | Use secret references, approved encrypted workflows, secret scanning |
| **Kubernetes API** | Secret object readable by broadly privileged identities | Narrow RBAC, appropriate encryption at rest, limit logs/dumps |
| **Support ticket/chat** | User pastes password to ask for help | Guide users to share reference ID, reason code, and correlation ID instead |
| **URL/redirect** | Token in query string recorded in access logs/browser history | Keep credentials out of URLs; use proper auth flows |

### 10.2. Masking Does Not Replace Data Design

A logger may mask token-like strings yet still miss:

- Passwords embedded in URLs or Base64 strings.
- Data structured under unexpected field names.
- Private keys split across lines or fragmented.
- Secrets stored in exception stacks, metric labels, or tracing baggage.
- Error screenshots or debug snippets attached by users.

Prioritize **not emitting secrets into logs/events at the source**. Redaction, masking, and secret scanning are defense-in-depth layers, not license to put plaintext into the catalog and hope tools catch it all.

### 10.3. Metadata in Labels/Annotations Can Be Replicated

Within a platform ecosystem, resource labels/annotations may be:

- Synced to the catalog, monitoring, inventory, or audits.
- Exported in IaC plans, GitOps diffs, and dashboards.
- Accessed by more roles than the secret manager.

Therefore attach only **non-credential identifiers or references** to labels/annotations when policy permits. Never put access tokens, private keys, full connection strings, or signed URLs into fields that are easily copied.

### 10.4. Manifest Example Using a Reference Instead of a Literal

Kubernetes illustration of a container referencing a **Kubernetes Secret key** provisioned through proper workflow:

~~~yaml
# Example manifest; DOES NOT create or contain secret values.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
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
          image: example.invalid/orders-api:illustrative-version
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-binding
                  key: password
~~~

Educational point: **the manifest contains only reference names**, not passwords. Even so, Kubernetes Secrets do not solve every risk on their own: data can be read by identities granted access on the Kubernetes API, mounts/env can leak through debugging, and Base64 in the `data` field is not encryption. You need RBAC controls, encryption at rest as required, node/runtime permissions, secure delivery from the secret manager, and an appropriate rotation lifecycle. Values injected via environment variables may also require a restart/redeploy to update after rotation.

Some platforms prefer file/CSI mounts or SDK/agent reads directly from the secret manager. Choice depends on threat model, compatibility, permissions, refresh capability, and reliability; **never** put a Kubernetes Secret name into the catalog and assume it allows bypassing runtime policy.

## 11. Designing Self-Service Experience When Users Cannot View Plaintext

Developers still need a solid experience to know **whether a secret is bound, where permissions stand, why a service cannot connect, and what to do next**. Not showing plaintext does not mean leaving users "in the dark."

### 11.1. UI/CLI/API Tasks to Support

| Task | Information Shown | What Must Not Be Returned |
| --- | --- | --- |
| Find service secret bindings | Alias, purpose, scope, owner, status | Value, private key, or bearer URL |
| Create standard binding | Valid inputs, policy decision, request ID | Unnecessary backend auth data |
| Check permissions | "Workload identity not yet authorized" and remediation path | Secret content or full policies of other tenants |
| Track provisioning | Validating, pending, created, verifying | Provider response containing credential |
| Verify connectivity | Test pass/fail, timestamp, safe reason code | Password in error string or raw DB URL |
| Rotation/renewal | Version transition state, whether consumers updated | Old/new secret values or raw private keys |
| Troubleshoot | Correlation ID, owner, runbook, remediation steps | Logs with tokens/headers or debug dumps |
| Revocation | Affected consumers and verification results | Plaintext secret history |

A **configured** status can include a message: "Credential binding has been created; connection from the staging workload has not yet been verified. Check the workload identity and contact the platform team with the request ID." That is far more useful than a "Show password" button in the catalog.

### 11.2. Example API Returning Metadata Only

~~~http
GET /platform/v1/services/orders-api/secret-bindings
Authorization: Bearer [caller-access-token-not-shown]

HTTP/1.1 200 OK
Content-Type: application/json

{
  "service_id": "orders-api",
  "environment": "staging",
  "bindings": [
    {
      "binding_id": "sb-orders-db-staging",
      "alias": "orders-db-reader",
      "purpose": "database-read",
      "status": "access_verified",
      "last_checked_at": "2026-11-18T08:00:00Z",
      "support_owner": "platform-runtime"
    }
  ]
}
~~~

This example uses a placeholder token to illustrate the auth header and **contains no real token**. Metadata responses must be authorized on the backend; never let the catalog API accept a parameter to resolve and directly return a secret value. If the UI offers "Request access," it must lead to a dedicated **authorization workflow**, not automatically switch to a plaintext response.

### 11.3. Returning Useful Errors Without Over-Disclosing

An error response might look like:

~~~json
{
  "request_id": "req-21d4",
  "stage": "validate_secret_binding",
  "status": "blocked",
  "reason_code": "WORKLOAD_IDENTITY_NOT_AUTHORIZED",
  "action": "request_access_for_service_identity",
  "support_owner": "platform-runtime",
  "correlation_id": "trace-913c"
}
~~~

No value or physical path is included. If the requester is not permitted to know a resource exists, the backend may need to return less detail under the threat model to prevent **resource enumeration**. Detail levels for service owners versus general portal viewers should differ.

### 11.4. UI and API Acceptance Criteria

A self-service flow meets requirements when:

1. Users in an eligible cohort can view and request valid bindings.
2. No secret values appear in responses, client-side state, source code, links, or logs.
3. Asynchronous status, owner, actionable errors, and correlation IDs exist.
4. Permission checks occur at the control plane, secret manager, and runtime.
5. **Usable** is confirmed only after the real workload has been verified using the resource within the required scope.
6. An unauthorized user guessing the exact reference still cannot read the secret.
7. Special cases have an exception path and audit; passwords never have to be sent manually.

## 12. Scenario A: Creating a New HTTP API Using PostgreSQL Staging

**Illustrative context:** the orders team creates a new service using the standard software template. The service needs to connect to PostgreSQL staging. Developers want to complete this themselves without knowing where the secret manager stores things internally.

### 12.1. Unsuitable Path

1. Portal asks the user to enter `DB_PASSWORD`.
2. Template writes the password into a repository configuration file.
3. Catalog imports the repository and displays the password on the "Configuration" page.
4. Pipeline prints the full connection string when connection fails.
5. An employee with catalog read access obtains the password despite not belonging to the database-owning group.

This is not secure self-service. Problems include **unnecessary plaintext collection, multiple copies, improper role access, and inability to revoke effectively**.

### 12.2. Better-Designed Path

| Step | IDP Responsibility | What the User Sees |
| --- | --- | --- |
| Select template | Determine standard workload, owner, and workload identity | Service type, environment, support boundaries |
| Request database | Validate policy/quota and provision resource | Request ID, profile, and status |
| Set up credential | Secret manager creates/manages credential; control plane registers binding | Alias and credential binding status |
| Deploy | Runtime receives binding via identity and controlled delivery | Deployment status; no value visible |
| Verify | Workload tests connection under granted permissions | Connection passed/failed, safe reason code |
| Operate | Rotation/lease/audit and catalog metadata updated | Owner, rotation status, remediation steps |

**Developers do not need to copy passwords into the portal.** Some systems still require developers to access credentials for specialized operations; such permissions must be granted for a specific purpose via a dedicated path, not because they can view the catalog.

### 12.3. End-to-End Success Criteria

**Technical success:** provisioning, binding, and deployment requests return contract-compliant states.

**Task success:** application can connect and use the database within granted permissions; owner/resource/policy are correct; no plaintext credential exists in the catalog.

**Self-service success:** developer finishes through the golden path without a platform engineer manually sending passwords or editing permissions outside the workflow.

**Guardrail:** no cross-environment/cross-team credential reads, no leaks in APIs/indexes/logs, no orphan resources created, with audit and rotation plan in place.

### 12.4. What to Investigate When It Fails

If the service cannot connect:

- Does the binding exist yet?
- Does the running workload identity match the authorized identity?
- Is the credential version active and unrevoked?
- Did the runtime pick up the new value after rotation?
- Are network/database policies blocking the connection?
- Are logs redacted with the right correlation ID and owner?

Never suggest that developers "print the password to logs to check." Instead, diagnostic tools must report the **status of each condition** without exposing secrets.

## 13. Scenario B: Managing TLS Certificates for a Production API

**Illustrative context:** a production service uses TLS. The operations team wants to see which certificates are expiring soon and self-request renewals per policy, without letting private keys appear in the catalog or portal.

### 13.1. Metadata Needed

- Service ID, owner, environment, and certificate purpose (server TLS/mTLS).
- Authorized certificate record ID or alias.
- CA/issuer at the permitted level of detail.
- Expiration date or displayable warning window.
- Renewal status, last check timestamp, and handling owner.
- Deployment/verification status across relevant endpoints or consumers.

### 13.2. Values Excluded from the Catalog

- Private keys, keystore passwords, signing keys, or CA tokens.
- PFX/PKCS#12 bundles containing private keys.
- Secrets used to reissue or auto-renew.
- Debug output from PKI components containing credentials.

Public certificates or fingerprints can be distributed when needed for verification; however, assess whether **internal system metadata needs display restrictions**.

### 13.3. Recommended Renewal Workflow

1. PKI/controller monitors expiry and emits a **renewal_due** event.
2. Catalog displays status/scope to authorized owners.
3. Authorized controller requests a new certificate from the CA; the private key stays inside the protected boundary.
4. Runtime/load balancer receives the certificate via an authorized channel and executes reload/cutover appropriately.
5. Verify the endpoint presents the proper public certificate/chain, SAN, validity, and health.
6. Verify required replicas or clients accept the change and policy checks pass.
7. Update metadata to **renewal_verified**, retain audit; handle old keys/versions per allowed lifecycle.

**Do not treat "certificate issued" as "TLS service is secure."** A certificate may be issued yet undeployed, have the wrong SAN, mismatch its private key, or leave a replica serving the old version.

### 13.4. Specific Guardrails

| Risk | Control Condition |
| --- | --- |
| Private key leaked via catalog | Catalog schema contains no key material; test responses/indexes/exports |
| Issuing certificate for wrong name | CA/PKI verifies identity and SAN within permitted scope |
| Renewing too late | Alert based on TTL/expiry, clear owner, monitor controller errors |
| Partial replica update failure | Rollout verification and appropriate mTLS/handshake signals |
| Automated rotation causing downtime | Pre-tested transition and recovery plan |
| Loss of investigation capability | Request/certificate record ID, audit, and correlation ID without exposing keys |

## 14. Onboarding Existing Services into the Catalog Without Importing Secret Values

Brownfield services are especially prone to secrets sitting in legacy config files, pipeline variables, scripts, or repositories. The goal of **adopt existing** is not to import every environment variable verbatim into the catalog.

### 14.1. Discovery Within Authorized Scope

For a running service, identify:

- Which **credential purposes** exist: database read/write, third-party API, message broker, TLS/mTLS?
- Where values are currently stored, who owns them, and who currently has read access?
- Are any secrets hardcoded or leaked into CI/logs/backups?
- Does the current service identity/runtime support controlled secret delivery?
- Do consumers share a single secret or can permissions be split per service?
- What expiration, rotation mechanism, rollback, and dependencies apply to each credential?

Do not pull plaintext into a discovery tool just to "make aggregation easier." If existence checks are unavoidable, use **metadata-only scanners or redacted reports** run within authorized scope.

### 14.2. Risk-Based Migration Roadmap

| Phase | Actions | Completion Criteria |
| --- | --- | --- |
| **Inventory** | List secret purposes/sources/owners without collecting plaintext | Verified relationship table |
| **Classify** | Identify data needing protection and current exposure points | Risk list and remediation scope |
| **Register** | Register alias/binding metadata in the catalog | No raw values in catalog/index |
| **Authorize** | Design workload identities and policies | Valid callers/consumers allowed; invalid callers denied |
| **Migrate delivery** | Switch secret delivery to runtime integration | Application works; compatibility verified |
| **Rotate/revoke old** | Replace old credentials under an appropriate plan | New consumers active; old versions revoked when safe |
| **Clean up** | Handle legacy configs and old copies per policy | Known leak paths eliminated within scope |
| **Operate** | Monitor rotation, access, audit, and drift | Owner, runbooks, and operational metrics active |

A catalog onboarding pass may cover only **inventory + metadata registration**. Do not report "fully migrated secrets" while the application still reads old credentials from a repo or runtime and the transition has not been verified.

### 14.3. Migrating Secrets Is a Risk-Bearing Change

When changing a production database credential, examine:

- Can consumers migrate simultaneously, or is a dual-acceptance overlap phase required?
- Do sessions/connection pools retain the old credential?
- On failure, can you roll back without increasing risk of using an exposed credential?
- Are connectivity tests, on-call procedures, and maintenance timing adequate?
- Could rotation affect undiscovered consumers outside the catalog?

Do not put a "replace all passwords" script into a golden path without verifying blast radius. **Separating catalog metadata** is the baseline requirement; changing secret delivery mechanisms requires a dedicated plan with owners.

## 15. Testing to Prove the Catalog Does Not Distribute Secrets

A solid security criterion must have **testable evidence**, rather than stopping at "the backend is encrypted." A core objective is **no secret values in any projection, serialization, export, or catalog consumption path**.

### 15.1. Testing Layers

| Layer | What to Verify | Appropriate Approach |
| --- | --- | --- |
| **Schema contract** | Entities/APIs have no fields carrying secret values | Schema allowlists, serializer and event contract checks |
| **Ingestion** | Import/plugin inputs with dangerous fields are blocked/redacted before storage | Test with non-real canary placeholders |
| **API response** | REST/GraphQL never returns plaintext or provider responses | Contract tests across multiple roles and query fields |
| **UI/browser** | No raw values in HTML, client state, network responses, or local cache | Inspect user flows across authorized and unauthorized roles |
| **Search/export** | Full-text indexes, CSVs, webhooks, feeds contain no secret values | Inspect outputs/indexes with test fixtures |
| **Authorization** | Reading metadata differs from reading values; cross-team/env roles denied | Negative permission tests on catalog, binding API, secret store |
| **Runtime** | Proper workload can read; wrong workload is denied | Integration tests with test secrets and test identities |
| **CI/logs/telemetry** | No tokens/keys in logs, traces, metric labels, incident bundles | Data classification tests and structured logging checks |
| **Rotation** | New version is used, old version handled properly, metadata updated | E2E rotation test in a safe environment |
| **Revocation** | Revoked credentials are no longer issued; catalog status does not mislead | Revocation and fail-closed behavior tests |

### 15.2. Testing with Non-Authenticating Markers

To test leakage paths, you can use a **purely synthetic string with zero login capability** in test fixtures, for example:

~~~json
{
  "fixture_secret_marker": "DO_NOT_PUBLISH_FIXTURE_MARKER_742",
  "service_id": "test-service",
  "expected_catalog_projection": {
    "service_id": "test-service",
    "secret_binding": {
      "alias": "test-db-binding",
      "status": "configured"
    }
  }
}
~~~

**Test expectation:** the marker exists only in the test secret store environment or test-owned fixture; it never appears in the catalog API, index, export, HTML, application events, or inspected logs. Never use production secrets to "test if anything leaks."

For automated testing, the concept can be expressed in pseudocode:

~~~text
GIVEN a non-production secret fixture contains a unique dummy marker
AND catalog has a valid metadata-only binding to that fixture
WHEN catalog API, search, export, webhook and UI render are executed
THEN no output contains the marker
AND no catalog schema field can carry the secret payload
AND unauthorized secret-store read is denied
AND an authorized workload may read only its test credential
AND the test leaves no leaked data or active credentials behind
~~~

Note that not every form of secret matches a plain text marker; this test is **only one defense layer**. Verify schemas, binary payloads, encoders, serialized objects, logs, and other export paths with appropriate mechanisms—never treat a single marker grep as complete assurance.

### 15.3. Negative Tests Matter More Than Happy-Path Demos

A test suite should cover:

1. Team A developer views Team A's catalog but **cannot read Team B's values**.
2. Staging workload cannot read production credentials even with similar alias names.
3. Anyone knowing a binding ID without authorization is denied.
4. Catalog read permission does not imply **read-secret-value** API permission.
5. Anyone permitted to edit metadata cannot point a binding to someone else's secret.
6. When the secret manager fails, the catalog does not fall back to displaying plaintext copies.
7. When ingestion receives raw credentials, the data is rejected/blocked and logs contain no raw credentials.
8. After rotation/revocation, the catalog reports actual state and stops pointing to old versions.
9. Tokens accidentally present in URLs, pipeline outputs, or errors do not enter the catalog.
10. Certificate bundles containing private keys are classified as secrets and blocked from export as public certificates.

### 15.4. Reviewing Historical Data Flows

If the catalog ever ingested plaintext, updating the schema does not automatically purge:

- Data in older database records, snapshots, and backups.
- Existing search indexes and CDN/proxy/browser caches within prior scope.
- Logs, traces, event replay stores, and webhook consumers.
- Exports, documents/tickets, or replicated environments.

This is a **leak assessment and response** problem, not merely a refactor. Follow incident response/retention policies, coordinate with security, consider rotating/revoking, and verify which copies can be sanitized under policy and legal rules.

## 16. Tracking Experience and Secret State Without Collecting Values

An IDP must measure self-service effectiveness and operational reliability. These metrics **do not require storing passwords or private keys**.

### 16.1. Product and Operational Metrics

| Question | Suggested Metric | Guardrail |
| --- | --- | --- |
| Can developers bind secrets? | Percentage of eligible binding requests reaching **access_verified** | No mis-scoped owner/environment grants |
| How long does the task take? | P50/P90 time from request to workload usability | Do not measure mapping creation time alone |
| Is it truly self-service? | Completion rate without out-of-band intervention | Do not hide tickets or workarounds |
| Where do errors occur? | Failure count by `reason_code`, scope, stage | No secret values in error labels |
| Is rotation working? | Rotations verified before deadline, pending consumers | Do not treat "issued" as "deployed" |
| Are certificates safe before expiry? | Bindings approaching expiry, renewal failures, verified delivery | Do not expose full SANs if restricted |
| Are permissions accurate? | Unauthorized reads denied, policy drift, binding mismatches | Avoid overly detailed tenant secret errors |
| What is the support burden? | Tickets per 100 cases, manual handling time | Do not cut tickets by removing support channels |
| Is there lifecycle debt? | Stale bindings, unused secrets, orphan credentials, revoked-but-referenced | Retire per policy and dependencies |

**Do not treat "number of secret reads" as a "higher is better" goal.** Rising read counts may indicate poor caching, retry loops, or buggy code; it is an operational/security signal to interpret per workload.

### 16.2. Event Telemetry Containing Only Minimal State and Context

~~~json
{
  "event_id": "evt-binding-91",
  "event_type": "secret_binding_access_verified",
  "occurred_at": "2026-11-18T09:10:00Z",
  "case_id": "provision-orders-db-84",
  "service_id": "orders-api",
  "environment": "staging",
  "purpose": "database-read",
  "binding_id": "sb-orders-db-staging",
  "result": "success",
  "policy_decision": "allow",
  "correlation_id": "trace-10a3",
  "schema_version": 1
}
~~~

This is an **educational event example**. Binding IDs, service IDs, and purposes must also be access-controlled or coarsened if sensitive. A **verified** event must be emitted from real checks at the workload or verification system, not immediately upon saving metadata.

### 16.3. Distinguishing Outcomes Across Four Workflows

| Workflow | Technical Success | Task Success |
| --- | --- | --- |
| **Register binding** | Metadata record created | Mapping accurate, permissions and consumer verified within scope |
| **Provision secret-backed resource** | Resource provisioned | Workload connects and uses resource; owner/policy accurate |
| **Rotate secret** | New secret version exists | Consumers switched to valid version and verified |
| **Renew certificate** | CA issues new certificate | Endpoint serves right chain/key, health passes, no unapproved outage |

Some denial states represent **policy success**, not completion of the JTBD "have a usable resource." Measure by outcome type to avoid misleading reporting.

### 16.4. Measurement Data Quality

Metrics should be computed by `case_id` rather than API call counts, distinguishing requests from attempts/retries. Report eligible cohorts, observation windows, open/pending cases, late-arriving events, and telemetry failures explicitly. The goal is improving **the process**, not ranking individuals by secret access errors.

## 17. Shared Responsibilities Among Developer, Platform, Security, and Service Owner

Data separation endures only with clear **owners and accountability boundaries**. Most secret incidents stem not from a missing portal button, but from lack of lifecycle ownership or inconsistent policy enforcement.

| Role | Primary Responsibilities | Permissions That Should Not Be Default |
| --- | --- | --- |
| **Developer/service owner** | Specify purpose, workload, environment; use bindings properly; verify connectivity and rotation impact | View plaintext secrets of other environments/teams |
| **Platform product owner** | Define needs, self-service scope, status experience, and product goals | Bypass authorization "for a quick demo" |
| **Platform engineering** | Maintain control plane, binding registry, integrations, event contracts, recovery, support | Return secret values via a catalog debug endpoint |
| **Security/IAM** | Least privilege, policies, data classification, threat modeling, access monitoring | Treat all metadata without passwords as public |
| **PKI/certificate owner** | CA/certificate issuance, rotation, revocation, trust policy, key handling | Put CA private keys into repos or portals |
| **SRE/on-call** | SLOs, incident response, runtime health, rollout/rollback, emergency support | Copy secrets into tickets/logs for troubleshooting |
| **Audit/compliance (if any)** | Retention rules, violation checks, compliance evidence | Collect plaintext in reports for easier reconciliation |

### 17.1. Simple RACI for a Binding

Example responsibility split to adapt to the organization:

| Activity | Service Team | Platform | Security/IAM |
| --- | --- | --- | --- |
| Confirm secret purpose | **Accountable for content** | Consulted on contract | Consulted on classification |
| Maintain value-free catalog schema | Participates in checks | **Owner of implementation/ops** | Validates security requirements |
| Issuance and read policy | Provides use case/identity | Implements integration | **Policy owner** |
| Verify consumer connectivity | **Owner of app verification** | Supports infrastructure | Reviews policy impact |
| Production-impacting rotation | Accepts impact and verifies | Orchestrates/provides workflow | Sets standards and exceptions |
| Leak detection | Report immediately, stop sharing | Isolate pipeline/system | Coordinates incident response |

**Owner** denotes operational accountability, not a bypass around authorization. Being listed in the catalog does not automatically grant permission to extract private keys or override a secret manager denial.

## 18. Common Mistakes and Corrections

| Mistake | Consequence | Better Approach |
| --- | --- | --- |
| Storing passwords/tokens in catalog attributes | Anyone permitted to browse can read secrets | Store only scoped alias, purpose, status, owner |
| UI masks while backend returns plaintext | Leaks via network, DOM, plugins, exports | Remove secrets from catalog schema/APIs |
| Putting tokens in reference URLs | Copied via logs/history; becomes a bearer URL | Use opaque IDs with no inherent authority |
| Letting anyone knowing an alias read the value | Authorization flaw and enumeration | IAM/secret store verifies principal, resource, action, context |
| Using one shared admin token across workloads | Huge blast radius on compromise | Scoped workload identities and least privilege per service/env |
| Checking reads only while allowing arbitrary binding edits | Redirects secret to unauthorized consumer | Validate writes/ownership and prevent confused-deputy |
| Treating Base64 as encryption | Credentials easily decoded | Protect secret store, key management, and permissions |
| Assuming public certificate files are always harmless | May be bundles with private keys or expose sensitive SANs | Classify content and metadata before displaying |
| Treating "certificate issued" as rotation success | Endpoints still serve old key/cert | Verify live TLS/consumers after deployment |
| Assuming rotation is always zero-downtime | Services disconnect due to un-reloaded apps or no dual-key support | Design rollout, overlap/rollback per system capabilities |
| Debugging by printing env vars | Passwords land in CI/logs and tickets | Inspect state/permissions via redacted reason codes |
| Importing all legacy configs into the catalog | Plaintext replicated; search index spreads it | Inventory and sanitize before ingest; scoped adoption |
| Declaring `access_verified` upon alias creation | Inflates self-service metrics | Run real runtime checks and distinguish states |
| Checking UI display only | Misses CLI/API, logs, indexes, and webhooks | Audit end-to-end data flows and serialization |
| Hiding fields when a leak is discovered | Misses backups/caches and still-valid credentials | Incident response, rotate/revoke, handle copies per policy |
| Granting overly broad support permissions | Operators can read every secret needlessly | Role-scoped support, audit, and controlled break-glass |

**Top design principle:** preserve **self-service** at the task level without turning the catalog into a secondary secret store or decryption gateway for lookup users.

## 19. Practical Exercise: Designing a Metadata-Only Catalog for a Service

### 19.1. Hypothetical Context

The commerce team has a **checkout-api** service that needs to:

- Read a staging PostgreSQL database using workload identity.
- Call an external vendor via an API credential.
- Serve HTTPS using a TLS certificate managed by internal PKI.
- Display owner, support path, and rotation status in the service catalog.
- Allow developers to request bindings and track outcomes, while **never** reading private keys or plaintext credentials via the portal.

The examples below are strictly for architectural learning and require no access to any real secret.

### 19.2. Tasks

1. **Classify data:** list secret values, references, displayable metadata, restricted metadata, and audit data.
2. **Draw the data flow:** developer → portal/API → control plane → policy → secret store → workload → catalog status.
3. **Define permissions:** what can a commerce developer, staging service runtime, production workload, platform operator, and out-of-team user see?
4. **Create a catalog schema:** include service ID, owner, alias, purpose, environment, status, and support path; strictly no plaintext.
5. **Separate control plane contracts:** binding request, policy decision, operation status, access verification, rotation status.
6. **Write two negative tests:** knowing an alias does not permit reading the value; a staging identity cannot read production secrets.
7. **Write a secret rotation test:** verify the consumer receives the new version, the old binding is revoked on schedule, and errors report remediation steps.
8. **Write a TLS test:** verify the certificate is issued and the endpoint serves the right chain/certificate without exporting the private key.
9. **Test leakage paths:** catalog API, index, UI, logs, events/webhooks, and exports must contain no canary marker.
10. **Set acceptance criteria:** when is a developer considered to have completed self-service without copying credentials through chat?

### 19.3. Classification Worksheet

| Attribute | Non-Sensitive Example Value | Classification | Authoritative Source | Visible to Whom? |
| --- | --- | --- | --- | --- |
| Service ID | `checkout-api` | Service metadata | Service registry | ... |
| Owner group | `commerce-team` | Service metadata | Ownership registry | ... |
| Database credential purpose | `database-read` | Scoped metadata | Binding registry | ... |
| Logical alias | `checkout-db-reader` | Potentially restricted metadata | Binding registry | ... |
| Physical secret locator | Do not enter plaintext | Restricted metadata | Secret backend | ... |
| Database password | **Exclude from worksheet** | Secret value | Secret manager | Never via catalog |
| TLS certificate expiry | `within-30-days` | Lifecycle metadata | PKI controller | ... |
| TLS private key | **Exclude from worksheet** | Secret value | PKI/keystore | Never via catalog |
| Rotation status | `verified` | Lifecycle metadata | Rotation controller | ... |
| Audit event reference | `audit-event-id` | Restricted metadata | Audit store | ... |

Never collect or paste real secret values into worksheets, even when studying UX. Use placeholders and dummy mappings for analysis.

### 19.4. Example Security Design Decision

~~~yaml
# Decision record example, not a production schema.
decision_id: catalog-metadata-only
scope:
  service: checkout-api
  environments: ["staging", "production"]
data_boundaries:
  catalog:
    allowed: ["service_id", "owner", "credential_purpose",
              "logical_alias", "status", "support_owner"]
    forbidden: ["password", "token", "private_key", "raw_secret",
                "credentialed_url"]
  secret_manager:
    owns: ["secret_value", "versions", "leases", "revocation"]
  policy_engine:
    decides: ["binding_change", "read_secret", "rotate", "revoke"]
runtime:
  authentication: workload_identity
  authorization: least_privilege_per_service_environment
verification:
  - "Unauthorized secret reads are denied"
  - "Catalog API, index and exports never expose secret values"
  - "An authorized workload can verify resource access"
  - "Rotation completes only after consumer verification"
  - "TLS private keys remain outside catalog"
~~~

**A strong solution** explains why the chosen metadata is sufficient for developer self-service, which metadata must be restricted, and how the system can prove secret values are not distributed.

### 19.5. Self-Check Questions

1. Why does masking a password with asterisks in the frontend fail to prevent leaks if the API already returns plaintext?
2. How does a secret reference differ from a secret value and a bearer token?
3. Why should catalog read permission not grant default read permission in the vault?
4. When can a secret alias without plaintext still be sensitive metadata?
5. Why must **binding change** permissions be checked in addition to **secret read** permissions?
6. When is a certificate PEM a public certificate and when must a bundle be treated as a secret?
7. Why is a newly issued certificate insufficient to conclude that a service's TLS is operating properly?
8. How can rotation be performed without having users copy old/new passwords through a portal?
9. If a secret store API times out, under what conditions can a retry proceed without creating duplicates or over-granting permissions?
10. If the catalog API is fixed while an older search index once contained a token, what security work remains?
11. Why does an integration using Kubernetes Secrets still require RBAC, runtime protection, and rotation controls?
12. How do you measure self-service binding success without logging secret values into telemetry?

## 20. Acceptance Checklist for Secret/Certificate Management Capability in an IDP

### 20.1. Data and API Design

- [ ] Catalog entities **have no fields carrying passwords, tokens, private keys, credentialed URLs, or raw secrets**.
- [ ] Authoritative data sources exist for service owners, logical bindings, secret lifecycles, and policies.
- [ ] **References are identifiers only**, never bearer credentials that self-grant read access.
- [ ] Metadata is classified as internal public vs. restricted by threat model and viewer.
- [ ] Public projections, operational projections, APIs, GraphQL, and search indexes enforce identical protection rules.
- [ ] No **expand/decrypt** option exists on catalog endpoints to return secret values.
- [ ] Ingestion/plugin/import mechanisms accept only allowed metadata and handle invalid data safely.
- [ ] Exports, webhooks, event buses, linked audits, and documentation never leak plaintext.

### 20.2. Identity and Policy

- [ ] Callers are authenticated on every critical path, **not only in the UI**.
- [ ] Viewing metadata is separated from **read/create/change/rotate/revoke secret** permissions.
- [ ] The secret manager enforces authorization where values are issued.
- [ ] Workload identities are scoped by service, environment, purpose, and appropriate lifetime.
- [ ] No shared admin token is used across workloads as the default path.
- [ ] Negative tests cover cross-team reads, cross-environment reads, and confused-deputy attacks.
- [ ] Modifying references/bindings checks both source and target along with valid ownership.
- [ ] Sensitive operations are audited **without recording secret values**.

### 20.3. Runtime and Lifecycle

- [ ] Secrets are delivered via runtime-appropriate protected channels; no copying over chat/tickets.
- [ ] Caching, TTL, lease, and refresh mechanisms are designed; no fallback to plaintext in the catalog.
- [ ] Rotation tracks **consumer adoption of the new version and health**, not just version creation.
- [ ] Revocation/retirement processes exist and leave no uncontrolled orphan bindings/credentials.
- [ ] Public certificates, certificate bundles, and private keys are properly classified.
- [ ] TLS/mTLS is verified on appropriate endpoints or consumers after renewal.
- [ ] Recovery plans exist for secret manager, PKI, or integration failures.
- [ ] For brownfield services, consumer impact, version cutover feasibility, and legacy copies have been assessed.

### 20.4. Experience Quality and Leak Detection

- [ ] Developers can view aliases, owners, purposes, statuses, and **safe error remediation** within their permission scope.
- [ ] **Binding configured** is separated from **workload access verified**.
- [ ] Resource provisioning tasks complete only when the **consumer can use the resource under policy**.
- [ ] Correlation IDs, request IDs, and asynchronous states exist; retries do not create unintended duplicates.
- [ ] Logs, metrics, tracing, CI outputs, and support flows are designed not to store secret values.
- [ ] Tests use **non-credential dummy markers** across catalog UI/API/index/export/webhooks.
- [ ] Negative tests cover unauthorized reads, wrong environments, revoked versions, and invalid bindings.
- [ ] Handling procedures exist for caches, backups, and rotation/revocation if historical exposure is detected.
- [ ] Operational owners, support channels, and metrics exist for self-service completion, lead time, and rotation health.
- [ ] Telemetry data is never used to rank individual performance; it measures the work system only.

## 21. Applied Conclusion

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, developers need to discover services, request resources, configure TLS, and track rotation in a **self-service** manner. Yet that experience does not require them to view, copy, or place **secret values** into the service catalog. The catalog must provide **metadata actionable enough for governance and operations**, while secret values stay inside **secret managers/PKI** and reach only **authorized workloads or principals** via proper identity, authorization, and delivery channels.

This separation must be defended across **schemas, APIs, UIs, search indexes, software templates, CI/CD, logs, event telemetry, exports, rotation, and running applications**. For certificates, carefully distinguish **public certificates** from **private keys and key-containing bundles**; likewise, "certificate issued" does not mean "TLS endpoint verified."

A successful golden path lets developers **know that a credential binding is properly configured, the workload can access the resource, remediation paths exist, and lifecycle status is clear**, without turning the catalog into a second secret store. That is how **developer experience, platform reusability, and security policy** come together in a sustainable internal product.
