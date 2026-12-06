# Identifying Protected Assets

Token security design begins with the question: **what is the system protecting, who can alter or use it, and what are the consequences if each asset is exposed, modified, lost, or becomes inaccessible?** If the design team only lists OAuth endpoints or chooses between JWT and opaque tokens before identifying assets, they can easily overlook refresh tokens, grant information, credentials used to call introspection, HMAC keys, tenant data, caches, copies in logs, and operational dependencies.

In OAuth 2.0 using **opaque access tokens**, the token string typically does not carry readable claims itself. That does not make the token harmless: a valid opaque bearer token can allow its holder to call APIs. The Resource Server (RS) needs to ask the Authorization Server (AS) via introspection to learn its status and authorized metadata. Therefore, assets requiring protection span across the client, AS, RS, token store, secret manager, network, cache, telemetry, backups, and operational processes.

The lesson **“Identifying Protected Assets”** belongs to the chapter **“Token Security Design”** of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The module covers the opaque access token mechanism in OAuth 2.0, distinguishing it from JWT and how the RS verifies validity via introspection; while also managing scope, audience, expiration, revocation, caching, and resilience. This lesson focuses on **asset identification**: identifying assets, owners, value, security properties, storage/transmission locations, lifecycle, dependencies, and priority levels as input for threat modeling and security architecture.

**Example scope:** OAuth 2.0 Authorization Server/Resource Server, RFC 6749/6750/7009/7662, resource indicators, and sender-constrained tokens; implementation examples may use Java 17, Spring Boot 3.x, and Spring Security 6.5+. Client names, tokens, endpoints, tenants, and data in this lesson are simulated. The lesson does not assume a specific AS vendor, cloud provider, or token format.

## 1. What is an asset in token security?

An **asset** is data, a credential, a capability, a system component, or an activity that has value to the organization and needs to be protected. Value can come from:

- The ability to access resources or perform actions.
- The authority to decide who is allowed access.
- The ability to verify identity, tokens, and grant status.
- Cryptographic secrets that enable issuing, looking up, signing, encrypting, or authenticating.
- Continuity of authentication/authorization services.
- Personal data, tenant data, and evidence for investigation.
- Trust between clients, AS, RS, gateways, and workloads.

In token security design, assets are **not only tokens**. For example, an opaque access token is a credential; a refresh token is another credential that can issue new access tokens; an introspection client secret allows the RS to call the AS; a token database holds state and grant links; an HMAC lookup key may be needed to find a token's digest; and AS policy decides which scopes/audiences are granted.

### 1.1. Distinguishing asset, component, and control

| Concept | Question | Example |
|---|---|---|
| **Asset** | What has value and needs protection? | Refresh token, grant state, HMAC key |
| **Component** | Where is the asset created/stored/processed? | AS, Redis, database, KMS, RS |
| **Trust boundary** | Which boundary changes the trust level? | Client → gateway, RS → AS |
| **Threat** | What could happen to the asset? | Token theft, unauthorized introspection |
| **Vulnerability** | What condition makes the threat feasible? | Logging Authorization header, overly broad IAM |
| **Control** | How to reduce likelihood or impact? | Redaction, least privilege, short TTL |
| **Evidence** | How do we know the control works? | Test, audit event, metric, policy review |

Do not write “Redis is an asset” and stop there. Redis is a component; **token verdict cache, refresh-token family state, revocation markers, and cache encryption keys** are the assets or asset instances stored by Redis. Each type has different value and consequences.

### 1.2. Assets can be data or capabilities

A secret may not contain user data yet still be a critical asset because it grants a capability:

- RS client credential allowing calls to the introspection endpoint.
- OAuth client secret allowing a client to authenticate at the AS token endpoint.
- Private key used for mTLS or private_key_jwt.
- HMAC key used to look up token digests.
- KMS key used to decrypt token records or secrets.
- Workload identity with permission to read secrets or access the AS.

**Access permissions (capabilities) must also be inventoried**, because an attacker may not need to obtain the database if they have already compromised an identity allowed to read data or call sensitive APIs.

## 2. Goals of building an asset inventory

A good asset inventory must answer these questions:

1. Which assets exist in each OAuth flow?
2. Which owner/business domain does the asset belong to?
3. Where does it reside, where does it travel, and where is it copied to?
4. Who can create, read, modify, revoke, rotate, or delete it?
5. What can it be used for if stolen?
6. At what levels are confidentiality, integrity, availability, authenticity, accountability, and privacy important?
7. What lifecycle/expiry/rotation/retention does it have?
8. Which keys, services, identities, networks, or policies does the asset depend on?
9. Is there a way to detect unauthorized access or use?
10. Are there tests or evidence proving the controls work?

An inventory is not a list fixed forever. It needs to be updated when:

- Adding a grant type, client, resource server, or tenant.
- Changing token format or issuer.
- Enabling introspection cache, token exchange, or sender-constrained tokens.
- Changing secret manager, database, KMS, gateway, or region.
- Adding batch jobs, queues, mobile clients, or partner integrations.
- Changing retention, revocation SLA, or disaster recovery.

## 3. Starting from OAuth actors and data flows

Before listing assets, draw a diagram of the main actors and flows. For example:

```mermaid
flowchart LR
    U[Resource Owner / User] --> C[OAuth Client]
    C -->|Authorization / Token Request| AS[Authorization Server]
    AS -->|Opaque Access Token| C
    C -->|Bearer Token| RS[Resource Server]
    RS -->|Authenticated Introspection Request| AS
    AS --> TS[(Token and Grant Store)]
    AS --> SM[Secret Manager / KMS]
    RS --> CACHE[(Introspection Cache)]
    AS --> AUDIT[(Audit Events)]
    RS --> OBS[Logs / Metrics / Traces]
    C --> SEC[Client Secure Storage]
```

The diagram shows that an API request can touch many assets:

- The client stores the access token.
- The client sends the bearer token over the network.
- The RS temporarily holds the token in memory/filter context.
- The RS uses its own credential to call the AS.
- The AS looks up token/grant state.
- The AS returns introspection metadata.
- The RS may cache the verdict.
- Gateways, proxies, APM, and logs may see request metadata.

**Every arrow is a place to examine data exposure, authentication, authorization, integrity, and availability.** Do not inventory only the database and secret manager while forgetting transit paths or process memory.

### 3.1. Distinguishing actors from assets

| Actor | Role | Related assets |
|---|---|---|
| Resource Owner | User/resource owner | Identity, consent, session |
| OAuth Client | Requests tokens and calls APIs | Client credential, AT, RT |
| Authorization Server | Issues, manages tokens and introspection | Token store, signing/HMAC keys, policies |
| Resource Server | Protects APIs and verifies AT | Introspection credential, cache, authorization context |
| Gateway/Proxy | Routes requests | Headers, routing config, TLS identity |
| Secret Manager/KMS | Stores and protects keys/secrets | Secret versions, key policies, audit |
| Operator/CI workload | Deploys and operates | Workload identity, deployment credentials |
| Monitoring platform | Collects telemetry | Logs, traces, metrics, alert data |

An actor may own or access an asset, but an actor is not automatically the owner of all data it processes. For example, the RS is a consumer of the introspection response; the AS is the authority deciding token status.

## 4. Classifying assets by group

A practical approach is to divide assets into groups, then expand into individual asset instances with specific owners and locations.

### 4.1. Credentials and bearer tokens

| Asset | Purpose | Consequence if exposed |
|---|---|---|
| Opaque access token (AT) | Calls protected APIs | Attacker replays token while still valid |
| Refresh token (RT) | Requests new access tokens | Can maintain long-term access or mint new ATs |
| Authorization code | Completes authorization-code flow | Can be redeemed unauthorizedly if binding conditions are insufficient |
| OAuth client secret | Authenticates confidential client | Attacker impersonates client at AS |
| RS introspection credential | Authenticates RS when calling introspection | Attacker can impersonate RS caller or enumerate token state within permissions |
| Device/user session credential | Maintains login/consent session | Session hijacking or unauthorized token requests |
| DPoP proof/key reference | Proves key possession | Leaked private key can break sender constraint |
| mTLS client private key/certificate | Authenticates workload/client | Impersonating client or using token bound to wrong identity |

Do not lump these credentials into a single item “OAuth token”. They have different **audiences, holders, verifiers, lifetimes, revocations, and blast radii**.

### 4.2. Token state and authorization data

| Asset | Example content | Why sensitive |
|---|---|---|
| Token record | Digest/reference, format, issued_at, exp, state | Determines whether token is still valid |
| Grant record | Client, subject, consent, scopes, resources | Links multiple tokens to one granted authorization |
| Refresh-token family state | Parent/child, rotation, reuse status | Detects replay and revokes sessions |
| Revocation marker | Token/grant revoked_at, reason code | Ensures token is invalidated |
| Authorization policy | Client-resource-scope allowlist | Determines granted permissions |
| Consent record | Which resources/scopes user approved | Privacy and legal evidence |
| Client registration | Redirect URIs, auth method, keys, grants | Client trust and token configuration |
| Resource registration | Identifier/audience, policy | Separates APIs and prevents confused deputy |
| Tenant mapping | Subject/client ↔ tenant/resource | Tenant and data isolation |
| Introspection metadata | active, scope, aud, sub, exp, client_id | RS uses it to authenticate and authorize |

### 4.3. Cryptographic material and key management

- JWT signing private keys (if AS still issues JWTs).
- Public JWK/JWKS and issuer trust metadata.
- HMAC key/pepper used to create token lookup digests.
- Encryption/decryption keys for token store or secret envelopes.
- KMS/HSM root keys, wrapping keys, and key policies.
- DPoP private keys.
- mTLS private keys, certificates, and trust anchors.
- Database TLS certificates and workload identity credentials.
- Key version metadata, rotation/retirement/revocation records.

Public keys usually do not require confidentiality like private keys, but **integrity/authenticity** of JWKS and issuer metadata remains critical. An attacker replacing public keys/trust metadata can make the RS trust forged tokens.

### 4.4. Identity and personal data

- Subject identifier, username, email, phone, or account reference.
- Tenant ID, organization, role, group, and relationship data.
- Device/session identifiers, authentication time, authentication method.
- Consent history, account status, and risk signals.
- Claims or introspection attributes that can be linked to a person.

Some attributes are not secrets in the cryptographic sense but are still privacy-sensitive. They must be classified according to data protection policy and exposure must be limited.

### 4.5. Service, endpoint, and configuration

- Token endpoint, introspection endpoint, revocation endpoint.
- Issuer identifier, discovery metadata, JWKS URI.
- AS/RS network policies, DNS, service mesh routing.
- TLS truststore, certificate chain, mTLS trust configuration.
- Introspection timeout/retry/cache configuration.
- Allowed algorithms, audience allowlists, scope mapping.
- Client registration and workload IAM policies.
- Feature flags, rollout cohorts, and migration settings.

An endpoint URL might not be a secret, but **modifying an endpoint or trust config** can divert credentials to an attacker-controlled destination. Therefore, configuration integrity and authenticity are assets.

### 4.6. Operational and evidence assets

- Authentication/authorization audit events.
- Security logs, traces, metrics, and alert history.
- Deployment artifacts, Helm/Terraform state, CI/CD variables.
- Backups/snapshots of token store, secret manager, and KMS metadata.
- Incident records, revocation decisions, and change approvals.
- Runbooks, break-glass procedures, and recovery credentials.
- Capacity/availability data of AS, DB, Redis, and secret manager.

Logs and backups are often underestimated because they are “not used to call APIs directly”. Yet they can contain bearer tokens, identifiers, key versions, or state that allows an attacker to recover credentials.

## 5. Distinguishing assets by CIA and additional security properties

CIA is the starting point:

- **Confidentiality:** only authorized principals can read the asset.
- **Integrity:** only valid changes are accepted.
- **Availability:** the asset/service is available at the required level.

In token security, it is also necessary to add:

- **Authenticity:** verifying the correct issuer, caller, key, and metadata source.
- **Authorization correctness:** scope, audience, tenant, and policy are not broadened.
- **Accountability:** important actions have sufficient audit evidence for investigation.
- **Privacy:** identifying data is minimized, with restricted access and retention.
- **Freshness:** token state/revocation/policy version is not stale beyond acceptable limits.

### 5.1. Attribute matrix by asset

| Asset | Confidentiality | Integrity | Availability | Prominent properties |
|---|---|---|---|---|
| Opaque AT | Very high | High | Medium/high | Freshness, bearer replay |
| RT | Very high | Very high | High | Rotation/reuse detection |
| RS introspection secret | Very high | Very high | High | Authenticity, least privilege |
| Token/grant state | High | Very high | Very high | Freshness, accountability |
| HMAC lookup key | Very high | Very high | High | Key lifecycle |
| JWT private signing key | Very high | Very high | High | Authenticity, non-repudiation context |
| JWKS/public trust config | Low on secrecy | Very high | High | Authenticity, integrity |
| Scope/audience policy | Medium/high | Very high | High | Authorization correctness |
| User/tenant mapping | Very high | Very high | High | Privacy, isolation |
| Audit logs | High | Very high | High | Accountability, retention |
| Introspection cache | High | High | High | Freshness, consistency |
| AS endpoint/config | Low/medium | Very high | Very high | Authenticity, routing integrity |

The “very high/high/medium” ratings are qualitative examples. Organizations must determine them based on business impact, threat model, regulatory requirements, and actual SLOs.

### 5.2. One asset has multiple security objectives

Opaque AT needs confidentiality because a holder can replay it. But integrity of the token value is also important: if an attacker modifies one character, the AS must not confuse it with another valid token. A token record needs integrity so an attacker cannot change active, scope, audience, exp, or grant reference. Availability of the token store is important because the RS needs introspection to verify new tokens.

### 5.3. Do not equate confidentiality with secrecy

Some public assets still require integrity/authenticity:

- Issuer metadata may be public but requires HTTPS and trusted issuer binding.
- JWKS public keys may be publicly readable but must not be replaceable by an attacker.
- API resource identifiers are not secrets but must be matched accurately by AS/RS.
- Scope names may be public, but authorization policy mappings must be protected.

## 6. Identifying assets by each OAuth flow

Not every flow has the same assets. Walk through each flow to find the credentials, state, and data created.

### 6.1. Authorization Code Flow

```mermaid
sequenceDiagram
    participant U as User
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Start sign-in
    C->>AS: Authorization request + state + PKCE challenge
    AS->>U: Authenticate / consent
    U->>AS: Approve
    AS-->>C: Redirect with authorization code + state
    C->>AS: Token request + code verifier + client auth if applicable
    AS-->>C: Access token + optional refresh token
    C->>RS: Bearer access token
    RS->>AS: Introspection request
    AS-->>RS: active + authorized metadata
```

Assets to identify:

- state to prevent CSRF/mix-up per client design.
- PKCE code_verifier and challenge binding.
- Authorization code and code redemption state.
- Redirect URI registration and callback route.
- User authentication session and consent.
- Client credential if confidential client.
- Access token/refresh token after token exchange.
- Issuer/client/resource context to prevent code/token substitution.

An authorization code is usually short-lived but is still a one-time credential. If exposed before redemption and bindings are insufficient, an attacker can exchange the code for tokens. Do not treat “one-time” as proof that it needs no protection.

### 6.2. Client Credentials Flow

The client credentials flow has no end-user resource owner in the grant. Main assets:

- Client ID and client authentication credential.
- Private key/certificate/workload identity.
- Client registration and allowed scopes/resources.
- Access token bound to client subject/actor.
- Token/grant state and introspection metadata.
- Rate limits, service identity mapping, and audit events.

Do not assign a fake user subject to “fill” the introspection response. The RS needs to distinguish user-representing tokens from workload-representing tokens to apply the appropriate authorization policy.

### 6.3. Refresh Token Flow

Assets:

- Refresh token value and token family reference.
- RT rotation state, reuse detection markers.
- Grant/session status, client binding.
- Scope/resource constraints of refresh.
- New AT and old AT lifecycle.
- Client secure storage and refresh concurrency lock.

RTs typically have a longer lifetime than ATs and can issue multiple new ATs. Therefore, **an RT has a higher blast radius than a short-lived AT**. If an RT is exposed, an attacker can maintain access until the family/session is revoked or expires.

### 6.4. Token Introspection Flow

Assets:

- RS workload identity or introspection client credential.
- Introspection endpoint and TLS trust.
- Raw opaque token in the request body.
- Token store lookup key/digest and state.
- Introspection response (active, scope, aud, sub, exp, etc.).
- RS local cache and principal/authentication object.
- AS audit event for caller/token lookup.

An introspection request has **two credential domains**: the token being checked and the RS caller's credential. They do not serve the same purpose and should not share secrets. The AS must authenticate the caller before returning metadata.

### 6.5. Revocation Flow

Assets:

- Token/grant identifier and revocation endpoint.
- Client authentication or token ownership proof.
- Token family/session state.
- Revocation event and propagation channel.
- RS introspection cache/invalidation.
- Audit evidence and operator permissions.

Revocation is not just updating one row. It is necessary to identify which RSs are caching active:true, whether invalidation can reach them, and whether JWT/offline consumers know the new state.

## 7. Assets by location in the system

An asset can exist in multiple copies and states. It needs to be inventoried by **data lifecycle**:

```mermaid
flowchart LR
    ISSUE[AS issues token] --> RESP[HTTP token response]
    RESP --> CLIENT[Client memory / secure storage]
    CLIENT --> NET[Network request]
    NET --> EDGE[Gateway / proxy]
    EDGE --> RS[RS process memory]
    RS --> INTROSPECT[AS introspection]
    INTROSPECT --> STORE[Token store]
    RS --> CACHE[RS cache]
    RESP --> LOGS[Potential response / debug logs]
    NET --> TRACE[Potential traces / APM]
    STORE --> BACKUP[Snapshots / backups]
```

### 7.1. At rest

Identify:

- Database tables/columns.
- Redis keys/values and persistence/snapshots.
- Secret manager versions.
- KMS/HSM key objects.
- Filesystem volumes, Kubernetes Secrets, mounted files.
- Client secure storage.
- Backups, exports, data warehouse, and support bundles.

### 7.2. In transit

Identify:

- Browser/mobile → gateway.
- Gateway → RS.
- RS → AS introspection.
- Client → AS token endpoint.
- AS → database/Redis/KMS.
- AS/RS → logs, traces, metrics exporters.
- Region-to-region replication.

TLS protects the transport path, but does not prevent applications/proxies from logging data after TLS termination. Both where TLS is terminated and where plaintext can appear must be inventoried.

### 7.3. In use

Identify:

- Heap/process memory.
- HTTP request/response buffers.
- SecurityContext/principal/claims maps.
- Thread-local/context propagation.
- Heap dumps, crash dumps, and diagnostic snapshots.
- Debuggers, remote management, profilers.
- Sidecars/agents reading processes or network.

There is no way to completely avoid a bearer token appearing in memory if the application must process it. The goal is to reduce its lifetime, memory-read permissions, dump exposure, and unnecessary copies.

### 7.4. Derived data

Derived data includes:

- HMAC token digest.
- Token fingerprint.
- Cache key.
- Principal/authority object.
- Authorization decision cache.
- Aggregated metrics and audit correlation IDs.
- Token issuance/validation counters.

Derived data can still be sensitive. A hash/digest does not automatically become harmless data; it can enable correlation, enumeration, or lookup if an attacker has the appropriate key/data source.

## 8. Asset owner, custodian, consumer, and authority

An inventory needs to distinguish at least four roles:

- **Business/data owner:** responsible for value, intended use, classification, and risk acceptance.
- **Technical custodian:** operates the system storing/processing the asset, performs backups, access control, and recovery.
- **Consumer:** component/actor authorized to read or use the asset.
- **Authority/verifier:** system with authority to decide validity or authorize the asset.

Example with an opaque AT:

| Role | Example |
|---|---|
| Owner | API/product owner of Orders |
| Custodian | Identity Platform operating AS/token store |
| Consumer | Orders RS |
| Authority | AS deciding active token status and metadata |
| Holder | OAuth client/user session issued the token |

Do not assume a database operator has the right to change authorization policies. Separation of duties helps reduce the risk that a single account can read tokens, modify grants, swap keys, and delete audits.

### 8.1. Permission matrix by asset

| Asset | Read | Write/update | Revoke/rotate | Audit |
|---|---|---|---|---|
| Opaque AT | Holder and AS processing path | Do not modify token value | AS/token owner per policy | AS issuance/revocation |
| RT | Client holder and AS | AS rotation flow | AS/session owner | Refresh/reuse events |
| RS introspection secret | RS workload via secret delivery | Secret manager automation | AS registration + secret owner | Secret manager and AS |
| Token/grant state | AS services as needed | AS authorization services | AS grant authority | AS audit |
| HMAC lookup key | AS token lookup service | KMS/key rotation workflow | Key custodian with approval | KMS audit |
| Scope/audience policy | AS/authorized operators | Policy deployment pipeline | Security/product owner | Change management |
| Introspection cache | RS process | RS cache code | TTL/invalidation logic | Metrics, do not log token |
| Audit logs | Security/audit roles | Append-only logging pipeline | Retention authority | Immutable access/change logs |

Permissions in the table are examples. Each organization needs to replace them with actual service accounts, human roles, and policies. If an owner or permission cannot be determined, mark it explicitly as **unknown** for follow-up; do not guess.

### 8.2. Ownership does not mean technical monopoly

An asset may be used by multiple teams, but it should have **one ultimately accountable owner** for classification/risk decisions. The technical custodian may be the platform team; the API owner decides required scopes; the security team reviews the threat model; the AS remains the authority for issuing/revoking tokens.

## 9. Classifying sensitivity and criticality levels

Do not use a single label “secret” for all assets. Two independent axes can be built:

1. **Data sensitivity:** consequences if the contents are read/exposed.
2. **Operational criticality:** consequences if the asset is unavailable, modified, or lost.

Example:

| Asset | Sensitivity | Criticality | Reason |
|---|---|---|---|
| Opaque AT | Restricted | High | Can be replayed to access APIs |
| RT | Restricted | Very high | Can mint new ATs over a long period |
| RS introspection secret | Restricted | High | Impersonates RS caller or disrupts introspection |
| HMAC lookup key | Restricted | High | Affects token lookup and digest migration |
| Token/grant database | Confidential/restricted | Very high | Permission and revocation state |
| JWKS public keys | Public | High integrity | Modification can forge trust |
| Scope names | Internal/public depending on org | High integrity | Wrong mapping causes privilege escalation |
| Audit logs | Confidential | High | Investigation, compliance, accountability |
| AS endpoint metadata | Internal/public depending on org | High integrity | Changing endpoint can divert secrets/tokens to attacker |

### 9.1. Example classification scheme

| Label | Meaning | Example |
|---|---|---|
| Public | Widely published | Public API documentation |
| Internal | Used internally, low/moderate impact if exposed | Service inventory containing no secrets |
| Confidential | Exposure could impact business/privacy | Tenant mapping, audit logs |
| Restricted | Exposure can directly grant access or break trust | AT, RT, client secret, private key, HMAC key |

Classification must be tied to **handling requirements**: encryption, access approval, storage, transport, redaction, retention, and deletion. A label without concrete controls does not reduce risk.

### 9.2. Public data that is integrity-critical

Public JWKS does not need to be hidden, but it requires:

- TLS and issuer binding.
- Trusted source/discovery configuration.
- Publish/update permission controls.
- Cache policy and key rotation.
- Monitoring when the key set changes abnormally.

An attacker modifying JWKS can cause the RS to trust forged signatures. Therefore, asset classification cannot be based solely on confidentiality.

## 10. Asset lifecycle: from creation to deletion

Each asset should be assigned a lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Provisioned
    Provisioned --> Active
    Active --> Rotating
    Rotating --> Active
    Active --> Revoked
    Active --> Expired
    Revoked --> Retained
    Expired --> Retained
    Retained --> Destroyed
    Destroyed --> [*]
```

Not every asset has all states. Access tokens typically move from issued/active to expired or revoked; HMAC keys can be active, retiring, retired; audit records can be retained and then destroyed per retention policy.

### 10.1. Lifecycle questions

For each asset, ask:

- Who creates it and under what conditions?
- Are there entropy/cryptographic generation requirements?
- Is it bound to a client, subject, tenant, resource, or device?
- When may it be read/used?
- Can it be rotated? If rotated, how are old tokens handled?
- At which authority does revocation occur?
- At which component is expiry checked?
- Is there a grace/overlap window?
- How long do backups retain old versions?
- Upon deletion, is crypto-shredding or evidence required?

### 10.2. AT, RT, and client credentials have different lifecycles

| Asset | Issuance | Expiry/rotation | Revocation authority |
|---|---|---|---|
| Opaque AT | AS | Usually short TTL | AS token/grant state |
| RT | AS | Rotation/reuse detection | AS token family/session |
| OAuth client secret | AS/client registration | Planned/emergency rotation | AS client registration |
| RS introspection credential | AS RS registration/secret manager | Planned/emergency rotation | AS caller registration |
| HMAC lookup key | Key management system | Versioned migration | AS token store/key owner |
| mTLS certificate | PKI/CA | Certificate renewal | PKI trust/revocation policy |

Do not use the AT expiration as the rotation schedule for HMAC/KMS/client keys. Each type has different dependencies and recovery procedures.

## 11. Trust boundaries and asset crossing

A trust boundary is where data or a request passes from one security domain to another. Each time an asset crosses a boundary, determine:

- How is the sender authenticated?
- Does the receiver verify integrity/authenticity?
- Is there encryption in transit?
- Could the asset be logged/cached/copied?
- Does the receiver actually need all of the data?
- Could errors/redirects/retries expose or send the asset to the wrong place?

### 11.1. Sample boundary inventory

| Boundary | Asset crossing | Risks to review |
|---|---|---|
| Browser/mobile → gateway | AT, cookie/session, request metadata | Theft, XSS, proxy logs |
| Client → token endpoint | RT, authorization code, client auth | Credential leakage, replay |
| Gateway → RS | AT, headers, tenant context | Header spoofing, route confusion |
| RS → AS introspection | AT + RS credential | Credential exfiltration, caller abuse |
| AS → token database | Token digest, grant state | Unauthorized read/write |
| AS → KMS/secret manager | Key reference, workload identity | IAM abuse, key misuse |
| RS → cache | Introspection verdict/metadata | Stale authorization, cache poisoning |
| Workload → telemetry | Error/claims/request metadata | Secret/PII leakage |
| Primary → DR region | Token/grant/secret metadata | Stale revocation, trust drift |

### 11.2. Token crossing gateway/proxy

Bearer ATs are usually in the Authorization header. A gateway may terminate TLS and see the header in plaintext inside process memory. Inventory:

- Header forwarding rules.
- Header/body logging configuration.
- Redirect behavior.
- Retry/replay behavior.
- WAF/API analytics capture.
- Downstream propagation.
- Debug/tracing instrumentation.

Do not treat TLS as the sole control: TLS protects the transport segment, but the token is still present at the endpoint and proxy that terminated TLS.

### 11.3. Introspection boundary

The RS sends the token to the AS while also authenticating the RS itself. The asset inventory needs to record:

- Fixed AS URL and issuer binding.
- RS client ID and credential/key reference.
- TLS certificate trust.
- Request body field containing the raw token.
- Response metadata and error classes.
- Rate limits, timeouts, retry budgets.
- Audit event and cache invalidation path.

If the RS can choose the introspection URL from a request header, an attacker can turn the RS into a credential/token forwarder. The endpoint must come from trusted server-side configuration.

## 12. Asset dependencies and blast radius

An asset can depend on other assets. For example:

```mermaid
flowchart TD
    AT[Opaque Access Token] --> DIGEST[Token Lookup Digest]
    DIGEST --> HMAC[HMAC Lookup Key]
    DIGEST --> DB[Token Store Index]
    DB --> GRANT[Grant / Consent State]
    GRANT --> POLICY[Scope / Audience Policy]
    RS[Resource Server] --> RSSECRET[Introspection Credential]
    RSSECRET --> SM[Secret Manager]
    SM --> KMS[KMS / Wrapping Key]
    RS --> AS[AS Introspection Endpoint]
    AS --> DB
```

A dependency graph helps answer: if a key is compromised or a service suffers an outage, which assets/flows are affected?

### 12.1. Blast radius questions

- How many clients/services use a single credential?
- How many token records does one HMAC key protect?
- How many secrets does one KMS key unwrap?
- Does one RS introspection client have permission to introspect all audiences or only one resource?
- Can one database role modify both token state and audit events?
- How many downstream services can one gateway header affect?
- How many RSs use a single issuer/JWKS trust config?

### 12.2. Shared assets increase blast radius

A client secret shared across multiple RSs makes rotation/incidents affect a wide scope. An admin identity with permission to read all tenant secrets weakens isolation. A signing key shared across multiple issuers can turn one compromise into a trust-domain-wide incident.

Prefer **per-client/per-service credentials**, narrowly scoped workload identities, key separation by purpose, and appropriate tenant isolation. If sharing is unavoidable, document the reason, consumers, compensating controls, and owner.

### 12.3. Dependency failure differs from asset compromise

An AS outage makes opaque introspection unavailable, but does not mean tokens were exposed. A secret manager outage may prevent workloads from fetching new credentials, but does not by itself prove old credentials were compromised. Distinguish:

- Confidentiality incident: asset was read/exposed.
- Integrity incident: asset/policy/state was modified.
- Availability incident: asset/service is inaccessible.
- Authenticity incident: issuer/caller/source cannot be verified.
- Freshness incident: verdict or revocation state is stale.

## 13. Asset inventory template

The inventory needs enough detail for other teams to understand the asset, location, owner, trust boundary, and controls. Minimum template:

| Field | Content |
|---|---|
| Asset ID | Stable ID, containing no secrets |
| Asset name/type | Opaque AT, RT, HMAC key, grant state... |
| Description/purpose | Why the asset exists |
| Owner | Business/data owner |
| Custodian | Operating team/service |
| Consumers | Workloads/actors allowed to use it |
| Authority/verifier | AS, RS, KMS, PKI... |
| Classification | Public/Internal/Confidential/Restricted |
| Security objectives | C/I/A/authenticity/privacy/freshness |
| Location | System, database, path, namespace, region |
| Data flow | Source, destination, transport, copies |
| Access policy | Human/workload roles and permissions |
| Lifecycle | Issued, active, rotated, revoked, expired, deleted |
| Dependencies | Keys, services, policies, network |
| Retention/backup | TTL, snapshots, restore semantics |
| Threat scenarios | Theft, tampering, outage, misuse |
| Controls/evidence | RBAC, encryption, test, audit, metric |
| Risk/priority | Impact, likelihood, risk owner |
| Review date | Next inventory/review date |

### 13.1. Asset ID naming rules

An Asset ID must:

- Be stable across renames or deployments.
- Contain no raw tokens, secrets, emails, or tenant identifiers.
- Be mappable to a CMDB/service inventory if the organization has one.
- Distinguish asset type and instance.
- Be usable in audit/risk tracking.

Example: `ASSET-OAUTH-AT-ORDERS-PROD` or `ASSET-KEY-HMAC-TOKEN-LOOKUP-V3`. Example names are simulated identifiers only.

### 13.2. Do not store secrets in the inventory

The inventory records a **reference/alias/version**, not the value:

```yaml
asset_id: ASSET-RS-CREDENTIAL-ORDERS-PROD
asset_type: introspection_client_credential
secret_reference: secret-manager://prod/orders-rs/introspection
version_alias: current
owner: identity-platform
consumer: orders-api
classification: restricted
rotation_policy: managed
```

The URI and alias in the example are simulated. Do not put tokens, client secrets, private keys, passwords, HMAC material, or plaintext backup keys into spreadsheets, wikis, or issue trackers.

## 14. Step-by-step asset discovery

An asset identification workshop can be conducted in the following order:

### Step 1 — Define system scope

Specify:

- Which AS/issuer is in scope.
- Which RS/API/resource is protected.
- Client types: web, mobile, service-to-service, partner, batch.
- Grant types and OAuth extensions used.
- Token formats: opaque, JWT coexistence if any.
- Environments, regions, tenants, and external providers.

Do not start with the entire enterprise if the goal is only one resource server. Choose a clear enough boundary and expand along dependencies.

### Step 2 — Draw flows and trust boundaries

Draw authorization, token issuance, API call, introspection, refresh, revocation, key rotation, and backup/restore flows. Record sender/receiver, authentication method, protocol, data fields, and where TLS terminates.

### Step 3 — List data/capabilities at each step

At each step, ask:

- Which credentials are sent or verified?
- Which metadata is created/read/modified?
- Which authorization decisions are made?
- Which keys/secrets permit the operation?
- Are there caches, queues, logs, traces, or backups?
- Which identities/roles have management permissions?

### Step 4 — Track copies and derived assets

A token can have multiple copies: response buffers, client secure storage, Authorization headers, gateway memory, RS SecurityContext, trace attributes, support dumps. The inventory must record where it can appear, including places where it is only allowed to reside briefly.

### Step 5 — Assign owners and classification

Every asset needs an owner, custodian, consumers, classification, and handling requirements. If unclear, mark owner as unknown and assign an action to determine it.

### Step 6 — Record lifecycle and dependencies

Identify issuance, expiry, rotation, revocation, retention, backup, recovery, and deletion. Map dependencies to keys, identities, databases, networks, policies, and services.

### Step 7 — Assess impact and prioritize

Assess confidentiality/integrity/availability/authenticity/privacy/freshness consequences. Review exploitability, exposure, and blast radius.

### Step 8 — Link to controls and evidence

For each risk, record preventive/detective/recovery controls and evidence: IAM policies, tests, audit events, metrics, backup restore drills, or access reviews.

### Step 9 — Review with the right owners

The AS team confirms token/grant lifecycle; the RS team confirms local cache and authorization; platform confirms secret manager/KMS; product/data owner confirms privacy/business impact; security confirms threat coverage.

### Step 10 — Version and maintain the inventory

Attach version, review date, change reference, and owner. When adding a client/resource/tenant or changing keys/storage, update the inventory in the same change process.

## 15. Worked example: Orders API using opaque access tokens

Suppose the system has:

- OAuth client: orders-web.
- Authorization Server: identity.example.test.
- Resource Server: orders-api.
- Introspection endpoint: /oauth2/introspect.
- Token store: database, with Redis cache for lookup.
- RS positive introspection cache.
- Secret manager/KMS managing the RS caller credential and HMAC lookup key.

Flow:

1. User logs in and consents.
2. Client receives opaque AT and RT.
3. Client calls Orders API with bearer AT.
4. RS sends AT together with RS caller credential to AS introspection endpoint.
5. AS authenticates RS caller, looks up token/grant state, and returns active, scope, audience, expiry, and necessary metadata.
6. RS checks audience/scope/tenant/object authorization.
7. RS may cache the verdict within the TTL policy.
8. Upon logout/revoke, AS changes token/grant state and RS must see the result per the revocation SLA.

### 15.1. Abbreviated inventory

| ID | Asset | Owner | Location | Classification | Primary risk |
|---|---|---|---|---|---|
| A01 | Opaque AT | Identity/Orders | Client, network, RS memory | Restricted | Bearer replay |
| A02 | RT | Identity | Client secure storage, AS store | Restricted | Long-lived account/session takeover |
| A03 | RS introspection credential | Identity Platform | Secret manager, RS runtime | Restricted | Caller impersonation |
| A04 | Grant/token state | Identity | AS database/Redis | Confidential/Restricted | Unauthorized authorization state change |
| A05 | HMAC lookup key | Identity Crypto | KMS/HSM | Restricted | Token lookup compromise/availability loss |
| A06 | Introspection cache | Orders | RS memory/Redis | Confidential | Stale active verdict |
| A07 | Scope/audience policy | Identity + Orders | AS config, RS config | Internal/Confidential | Privilege escalation |
| A08 | Tenant mapping | Orders | Application database | Confidential | Cross-tenant access |
| A09 | Audit events | Security | Audit platform | Confidential | Evidence tampering/leakage |
| A10 | AS endpoint/trust config | Platform | Deployment config | Internal | Credential forwarding to wrong endpoint |
| A11 | KMS wrapping key | Platform/Security | KMS/HSM | Restricted | Secret/token record decryption |
| A12 | Backup snapshot | Platform/Identity | Backup storage | Restricted | Restore old state or expose credentials |

### 15.2. Why is each asset important?

**A01 Opaque AT:** If exposed, an attacker can call Orders API until the token expires, is revoked, or sender-binding policy blocks replay. Therefore, the AT must be redacted, transported over TLS, have audience restrictions, and use an appropriate TTL.

**A02 RT:** Can mint new access tokens. Requires client binding, rotation/reuse detection, secure storage, and family revocation.

**A03 RS introspection credential:** Does not represent a user. It proves which workload is querying the AS. Needs narrow permissions, rotation, and auditing.

**A04 Token/grant state:** This is authority data. If an attacker alters active, exp, scope, or grant relations, the AS could return wrong verdicts to every RS.

**A05 HMAC lookup key:** Not a bearer token. It helps the AS look up digests. Exposing the key can aid token lookup/correlation; losing the key can render token records unsearchable.

**A06 Introspection cache:** Does not need to store raw tokens if a safe fingerprint can be used, but verdicts/metadata and TTL must be protected. A stale active:true can let revoked tokens pass through.

**A07 Scope/audience policy:** A policy bug can issue tokens for the wrong resource or broader permissions than intended. Requires review, change approval, and negative tests.

**A08 Tenant mapping:** A mapping bug can turn a valid token of tenant A into permission to read tenant B's data. Requires integrity, isolation, and object-level authorization.

**A09 Audit events:** Supports investigating who issued/revoked tokens or read secrets. Needs append-only/tamper resistance, retention, and access control.

**A10 AS endpoint/trust config:** If modified, the RS could send raw tokens and credentials to a fake endpoint. Requires trusted configuration, TLS verification, and change audit.

**A11 KMS wrapping key:** Protects secrets/ciphertexts. Loss or compromise impacts decryptability and confidentiality; rotation needs a rewrap/recovery plan.

**A12 Backup:** May contain old token/grant state, secret versions, and audit evidence. Restore must reconcile the revocation ledger so revoked credentials are not resurrected.

## 16. Asset identification for specialized opaque-token components

### 16.1. Token lookup storage

If the AS stores an HMAC digest instead of the raw AT, inventory at least:

- Raw token at issuance/response/lookup time.
- HMAC digest and database index.
- HMAC key alias/version and KMS permissions.
- Token record state/expiry/revocation.
- Migration strategy when rotating the HMAC key.
- Backups/replicas of digests and key metadata.

**Do not conclude DB read access is harmless just because raw tokens are not stored.** Token metadata/grant/subject remain sensitive; if an attacker has the HMAC key or access to process memory, the risk differs substantially.

### 16.2. Introspection response

The response may contain:

- active.
- scope.
- client_id.
- username or sub.
- aud.
- iss.
- exp, iat, nbf.
- cnf or sender-binding metadata if used by the profile.

Only inventory the fields the AS actually returns. Identify which fields the RS needs to authorize, which fields are personal data, and which fields can be cached. Do not put the entire response into debug logs.

### 16.3. Introspection cache

Cache assets include:

- Cache key/fingerprint.
- Active/inactive verdict.
- Scope/audience/subject metadata.
- Cache TTL and insertion timestamp.
- Invalidation channel/event.
- Eviction/size policy.
- Encryption/replication if distributed.

The cache key must separate context by issuer/resource or policy if the same token can be queried by multiple RSs. Positive cache TTL must match exp and the revocation SLA. Negative cache also needs a TTL so inactive status is not held forever if the AS has eventual consistency or new token records.

### 16.4. Client token cache

Client caches may hold AT/RT by resource, scope, issuer, format, and sender-binding key reference. The asset inventory should record:

- Secure storage technology.
- Backup/sync behavior.
- Device migration/restore.
- App logs/crash reporting.
- Logout/delete behavior.
- Concurrent refresh and token replacement.

Do not assume OS secure storage protects itself when the device is rooted/jailbroken or the process is compromised.

## 17. Asset valuation: valuing consequences rather than just counting

Asset value can be estimated through:

- **Business impact:** revenue, operations, customer service, partners.
- **Security impact:** account takeover, privilege escalation, lateral movement.
- **Privacy impact:** number of people/tenants affected, data types.
- **Regulatory/legal impact:** notification obligations, retention, audit.
- **Recovery impact:** recovery time, key loss, reissuing tokens.
- **Blast radius:** number of dependent clients, resources, tenants, regions, systems.

### 17.1. Impact dimensions

| Dimension | Question |
|---|---|
| Confidentiality | If read, what can the attacker learn or replay? |
| Integrity | If modified, which authorization decisions does the attacker alter? |
| Availability | If lost, how many APIs/clients stop working? |
| Authenticity | If forged, whom or which issuer does the system falsely trust? |
| Privacy | Can users/tenants be identified/linked? |
| Freshness | How long can state be stale before detection/blocking? |
| Recoverability | How quickly can it be rotated/reissued/restored? |

### 17.2. Example comparing two assets

A public JWKS endpoint has low confidentiality but very high integrity. If its keys are replaced, the RS could accept forged JWTs. An RT has very high confidentiality because a holder can use it to request new ATs; integrity of RT family state is also very high because altering reuse status can break revocation.

Therefore, do not rank assets solely based on whether they are “a secret or not”.

## 18. Prioritizing risk: asset value, threat likelihood, and exposure

An asset inventory is not yet a risk assessment. After identification, the team needs to combine:

- Asset value/impact.
- Threat scenario.
- Vulnerability/exposure.
- Likelihood.
- Existing controls and control effectiveness.
- Residual risk and owner.

A simple scoring model can be used:

```text
Impact:     1 (low) .. 5 (critical)
Likelihood: 1 (rare) .. 5 (frequent)
Exposure:   1 (isolated) .. 3 (internet/reusable/shared)

Illustrative risk score = Impact x Likelihood x Exposure
```

Example tiering:

| Score | Suggested priority | Action |
|---:|---|---|
| 1–10 | Low | Monitor and address per schedule |
| 11–25 | Medium | Assign owner and remediation date |
| 26–40 | High | Prioritize controls and review |
| 41–75 | Critical | Escalate, reduce exposure immediately |

This is an **illustrative scale**, not a mandatory standard. If the organization has a formal risk framework, use that framework. Do not sum scores mechanically if a threat scenario has catastrophic consequences despite low likelihood.

### 18.1. Scoring examples

| Scenario | Impact | Likelihood | Exposure | Score | Why |
|---|---:|---:|---:|---:|---|
| RT exposed in mobile crash report | 5 | 3 | 3 | 45 | Long-lived credential, easy to replay |
| RS secret readable from a pod | 4 | 2 | 2 | 16 | Narrow scope but can impersonate RS |
| JWKS public endpoint outage | 3 | 2 | 3 | 18 | JWT validation can fail on cache miss |
| Scope mapping modified | 5 | 3 | 2 | 30 | Can grant permissions beyond intended |
| Partial audit log loss | 3 | 2 | 2 | 12 | Reduces investigation capability |

Scores help prioritize reviews; they do not replace threat analysis, controls, and business owners.

## 19. From asset to threat scenario

For each important asset, write a threat scenario using the structure:

```text
Actor:
  Who could cause the event?

Action:
  What can the actor read, change, delete, forge, replay or deny?

Asset:
  Which asset is affected?

Precondition:
  What exposure or weakness makes it possible?

Impact:
  What business/security/privacy outcome follows?

Existing control:
  What currently prevents, detects or limits it?

Evidence:
  How do we test the control?
```

### 19.1. Example: opaque AT gets logged

```text
Actor: attacker with access to log platform
Action: read and replay a bearer token
Asset: opaque AT
Precondition: Authorization header is recorded in gateway logs
Impact: unauthorized Orders API access until revocation/expiry
Controls: header redaction, short TTL, revocation, least-privilege log access
Evidence: sentinel test verifies token never appears in logs/traces
```

### 19.2. Example: RS introspection credential exposed

```text
Actor: compromised workload or insider
Action: call introspection as Orders RS
Asset: RS client credential and introspection metadata
Precondition: credential shared across services or broad AS permission
Impact: token-state enumeration or abuse within caller authorization scope
Controls: per-RS identity, narrow introspection policy, rate limits, audit, rotation
Evidence: Payments identity cannot introspect Orders-only test token
```

### 19.3. Example: token store state modified

```text
Actor: attacker with write access to token database
Action: change revoked/expired record to active or widen scope
Asset: token/grant state and authorization metadata
Precondition: DB role has excessive write permissions or weak integrity controls
Impact: previously revoked token may be accepted by RS
Controls: service-only writes, DB audit, integrity checks, append-only revocation events
Evidence: unauthorized DB role cannot alter state; revoked-token test remains inactive
```

## 20. Distinguishing crown jewels from supporting assets

**Crown jewels** are assets whose compromise can cause the greatest impact to business/security. In an opaque-token platform, crown jewels typically include:

- RTs and token families.
- High-privilege RS/AS credentials.
- HMAC/cryptographic keys.
- Token/grant/revocation state.
- Scope/audience/client registration policies.
- Identity/tenant mappings.
- AS issuer/trust configuration.

Supporting assets may include:

- CI/CD pipelines and deployment identities.
- Secret manager/KMS administration plane.
- Database/Redis infrastructure.
- Gateways, service mesh, and DNS.
- Logs, traces, audit platform.
- Backup/DR environments.

Supporting assets do not mean less important. A CI/CD identity can alter configs or deploy code that reads crown jewels. A KMS administrator can decrypt multiple secrets. DNS/config integrity can divert traffic to fake endpoints.

### 20.1. Capability path to crown jewels

Draw the path from actor to asset:

```text
Untrusted pull request
  -> CI job identity
  -> deployment secret read permission
  -> RS introspection credential
  -> AS caller impersonation
  -> introspection metadata within allowed policy
```

An actor does not need direct permissions on the AS if it can compromise a workload allowed to read credentials. The inventory should record **indirect access paths** and transitive dependencies.

## 21. Asset identification and privacy

Identity/token metadata can contain personal data or contextually sensitive data:

- Subject ID can link back to a person.
- username, email, tenant, group/role can reveal organizational relationships.
- Consent and authentication time can reflect behavior.
- Device/session identifiers can track users.
- Introspection logs can link users with API usage.

### 21.1. Data minimization

For each field, ask:

- Does the RS actually need this field to authorize?
- Can a stable opaque reference be used instead of PII?
- Can username/email be omitted from the introspection response?
- Does the field need caching? If so, for what TTL?
- Who can read logs/traces?
- Is retention for a valid purpose?

### 21.2. Do not turn audit into an unbounded data lake

Audits must be sufficient to know actor, action, target alias, result, time, and correlation reference. Avoid logging raw AT/RT, client secrets, full claims, or full introspection responses. Use IDs designed for audit and retention policies.

### 21.3. Privacy and security can both require data minimization

Do not store extra personal data in tokens just because JWTs can carry claims. When switching to opaque tokens, introspection responses also should not return every attribute the AS knows. The RS should only receive metadata needed to enforce its policies.

## 22. Asset availability and business continuity

An asset may not require high confidentiality yet be critical for availability:

- AS introspection endpoint.
- Token database/Redis.
- KMS/HSM.
- Secret manager.
- DNS/service discovery.
- JWKS endpoint if JWTs still exist.
- Revocation event bus/cache invalidation.

### 22.1. Business impact questions

- If the AS loses connectivity, which RSs cannot verify new tokens?
- If KMS loses connectivity, can the AS issue/introspect tokens?
- Does a secret manager outage affect startup only or the request path as well?
- Does token DB failover preserve the latest revocation state?
- If Redis goes down, does the AS have a DB fallback?
- Does the DR region have the same issuer/client registrations/key versions?
- Do RTO/RPO align with token/revocation risk?

### 22.2. RPO is especially critical for revocation

If a token database backup was taken before a revocation, restoring an old snapshot can resurrect token/grant state. **Data recovery** must be separated from **security revocation ledger reconciliation**. A low RPO is still insufficient if revocation events have not replicated or the restore procedure does not replay them.

### 22.3. Fail closed does not mean every dependency must be synchronous

An RS may use a positive introspection cache with a bounded TTL during temporary AS unavailability, if policy accepts it. However, the asset inventory must clearly state that the cache is a copy of an authorization decision, what the TTL/invalidation is, and whether token expiry is enforced at the RS. Do not treat cache as a permanent authority source.

## 23. Access matrix: who can do what with assets?

The asset inventory should include an actor-to-asset matrix to detect overly broad permissions:

| Actor/identity | Read AT/RT | Introspect AT | Modify grant | Read HMAC key | Modify policy | Read audit |
|---|---|---|---|---|---|---|
| OAuth client | Tokens of its own issued grant | No by default | No | No | No | No |
| Orders RS workload | AT of request being processed | Yes, per caller policy | No | No | No | Only service events if needed |
| Payments RS workload | AT of Payments request | Per Payments policy | No | No | No | Only service events if needed |
| AS token service | Needed per flow | Internal authority | Per service role | HMAC operation via KMS | Not necessarily | Writes events |
| AS policy admin | No by default | No by default | Policy/grant admin per duty | No | Yes via approved workflow | Yes |
| DB operator | No plaintext token needed | No | Do not arbitrarily alter authorization fields | No | No | DB infrastructure audit |
| KMS operator | No raw key read if HSM/non-exportable | No | Do not alter grants | Manages key policy under dual control | No | KMS audit |
| Security auditor | No | No | No | No | No | Yes per scope |

This is a permission template, not a universal rule. In practice there may be additional support roles, break-glass, backup operators, and automation identities.

### 23.1. Least privilege must consider indirect permissions

An identity might not have permission to read a secret directly, yet have permission to:

- Deploy containers running under a service account that can read secrets.
- Modify environment variables or command lines to exfiltrate secrets.
- Generate debug/heap dumps from a process holding tokens.
- Change the AS endpoint or DNS config.
- Modify pipelines to read environment variables.
- Change policy bundles or database migrations.

Therefore, the inventory should not rely solely on a list of IAM actions. It must record **permissions controlling workloads, code, config, and execution context**.

### 23.2. Human access and workload access

Separate:

- Human identity: engineer, operator, DBA, auditor, incident responder.
- Workload identity: AS pod, RS service account, CI job, batch worker.
- External identity: partner client, federated workload, SaaS integration.

Each type has different authentication, approval, lifetime, and auditing. Do not use shared human accounts or long-lived static secrets for workloads when suitable workload identities exist.

## 24. Asset inventory by environment and tenant

One asset type can have multiple instances:

```text
orders-rs-introspection-credential:
  dev
  staging
  production-ap-southeast
  production-eu-west

orders-token-store:
  tenant-blue
  tenant-red
  shared-system-records
```

Do not record a single line “Orders RS secret” if production and staging use different credentials or multiple regions have different state versions.

### 24.1. Environment isolation

The inventory must show:

- Do dev/test/prod isolate secrets, keys, issuers, and token stores?
- Can staging workloads read production secrets?
- What permissions do CI jobs from untrusted pull requests have?
- Do backups/test fixtures contain production data?
- Do local developer environments use real tokens?
- Does the test AS have trust relationships or network access to production?

### 24.2. Tenant isolation

For multi-tenant AS/RS:

- Do tenant-specific credentials need separation?
- Which tenants' tokens is an RS caller allowed to introspect?
- Are token store keys/indexes tenant-namespaced?
- Do cache keys have appropriate tenant/resource context?
- Does auditing separate read access to tenant data?
- Could backup/restore mix tenant states?
- Can support roles access all tenants or only assigned tenants?

Do not put a tenant ID from an unverified header into secret paths or authorization lookups. Tenant context must be verified from the grant, client/resource registration, or trusted server-side mapping.

### 24.3. Region and disaster recovery

A DR region may contain:

- Old secret versions.
- Unsynced client registrations.
- Old JWKS.
- Token store snapshots from before revocation.
- Uninvalidated caches.
- Different KMS key versions or trust anchors.

The inventory must record source-of-truth, replication mode, recovery owner, RPO/RTO, and the procedure to reconcile revocations after restore.

## 25. Distinguishing primary assets from metadata and evidence

Not all data has the value of a bearer credential. However, metadata can help an attacker find, use, or recover assets.

| Data | Role | Handling |
|---|---|---|
| Raw AT/RT | Credential | Restricted, never log, secure transport/storage |
| HMAC digest | Lookup reference | Confidential/restricted depending on design, protect key separately |
| Token record ID | Internal reference | Access-controlled, avoid public exposure |
| Active verdict | Authorization decision copy | Protect integrity/freshness, bounded TTL |
| Client ID | Identifier, usually not secret | Protect integrity, limit enumeration where needed |
| Issuer URL | Trust metadata | Pin/allowlist trusted issuer |
| Scope string | Permission label | Protect policy mapping and grant calculation |
| Audit correlation ID | Evidence reference | Avoid embedding PII/token, access control |
| Metric labels | Aggregate telemetry | Bounded cardinality, no secret/PII |
| Secret alias/version | Key reference | Internal, avoid revealing unnecessary topology |

### 25.1. Metadata can aid enumeration

The introspection endpoint should not return metadata to unauthorized callers. Even active:false/active:true can reveal token existence. The AS must authenticate callers and apply a response privacy policy.

### 25.2. Digests and fingerprints are not always anonymous

A stable fingerprint can link multiple events to the same token. If an attacker has token candidates or the key, fingerprints can assist correlation or guessing. Choose an HMAC keyed digest if tokens need indexing, restrict access, and do not put fingerprints into public telemetry.

## 26. Anti-patterns in asset identification

### 26.1. Listing only servers and databases

Consequence: overlooking bearer tokens, client secrets, HMAC/KMS keys, response metadata, process memory, CI/CD, and backups. Inventory by **flow + data lifecycle**, not just topology.

### 26.2. Lumping all tokens into one asset

AT, RT, authorization code, ID token, and RS introspection credentials have different semantics. Record holder, verifier, audience, expiry, rotation, and revocation separately.

### 26.3. Marking only secrets, ignoring integrity

Public JWKS, AS endpoints, scope policies, client registrations, and tenant mappings may not be secret, but if altered they cause trust/authorization failures.

### 26.4. Treating logs and backups as out-of-scope

Raw AT/RT, Authorization headers, Basic headers, token responses, or introspection responses can be copied into logs, traces, support bundles, and snapshots. Automated pipelines must also be checked.

### 26.5. Recording owner as “Platform” or “Security”

This is usually too vague. Record the specific team/role, accountable owner, custodian, and escalation path.

### 26.6. Listing controls without evidence

“Has encryption”, “has RBAC”, “has monitoring” is not enough. The inventory should point to specific policies, tests, audits, or evidence.

### 26.7. Considering only compromise, ignoring outage

Opaque-token RSs depend on introspection. AS, token DB, KMS, secret manager, DNS, and cache invalidation can all be availability assets.

### 26.8. Rating all assets with a single score

An exposed AT and an AS outage have different impacts. Analyze CIA, freshness, privacy, blast radius, and recoverability instead of a single generic label.

### 26.9. Treating hashes as harmless data

Digests, token fingerprints, and stable IDs can still support correlation, enumeration, or lookup. Document key dependencies and access boundaries.

### 26.10. Inventory without lifecycle

Omitting expiry, rotation, revocation, retention, and deletion causes stale assets to linger in backups, caches, key stores, or client devices.

## 27. Asset identification workshop: agenda and outputs

A 60–90 minute workshop for an OAuth resource domain can consist of:

| Time | Activity | Output |
|---:|---|---|
| 0–10 min | Define scope, owners, clients/resources | Boundary and participant list |
| 10–25 min | Draw authorization/token/introspection/revocation flows | Data-flow diagram |
| 25–40 min | List assets by flow and lifecycle | Draft asset inventory |
| 40–55 min | Assign owner, classification, C/I/A, and dependencies | Asset metadata |
| 55–70 min | Write threat scenarios and blast radius | Top threat/impact list |
| 70–85 min | Identify gaps, evidence, and actions | Control/evidence backlog |
| 85–90 min | Confirm owner, due date, and review date | Accepted inventory version |

Outputs should include:

1. Diagrams of actors/data flows/trust boundaries.
2. Asset inventory with stable IDs.
3. Classification and security objectives.
4. Owner/custodian/consumer/authority mapping.
5. Lifecycle, dependency, and backup/DR notes.
6. Top risks/threat scenarios.
7. Control gaps and evidence links.
8. Action owners, due dates, and review triggers.

### 27.1. Who should participate?

- AS/Identity engineer.
- RS/API owner.
- Client/mobile/web owner if there are client apps.
- Platform/cloud/secret manager/KMS owner.
- Database/Redis operator.
- Security architect/threat model facilitator.
- Privacy/data owner.
- SRE/on-call/incident response.
- CI/CD owner if deployment identities have asset access.

Not everyone needs to attend every session, but those who understand the lifecycle and access permissions must confirm their portion of the inventory.

## 28. From inventory to security architecture

The asset inventory is an input, not a complete security architecture. After inventorying, translate each risk into requirements/controls:

| Asset/risk | Security requirement | Control candidate | Evidence |
|---|---|---|---|
| AT exposed | Bearer token does not appear in telemetry | Header/body redaction, short TTL | Sentinel log/trace test |
| RT exposed | Reuse is detected and family is revoked | Rotation, reuse detection | Replay integration test |
| RS secret exposed | Caller credential has narrow blast radius | Per-RS credential, AS caller authorization | Cross-service deny test |
| Token store altered | Unauthorized state change is blocked/detected | Least-privilege DB role, audit, integrity controls | DB role test |
| Cache stale | Revoked token is rejected within SLA | Bounded positive TTL/invalidation | Revoke-to-denial test |
| HMAC key lost | Token lookup has recovery plan | Versioned key ring, backup/rewrap | Key rotation/recovery drill |
| Wrong scope policy | Token receives no permissions beyond grant | Policy review, deny-by-default | Scope/audience negative tests |
| Wrong tenant mapping | No cross-tenant access | Server-side mapping, object authorization | Tenant isolation tests |
| AS outage | RS does not fail open | HA, timeout, bounded cache, fail closed | Chaos/fault injection |
| Audit tampered | Trustworthy evidence | Append-only storage, RBAC | Tamper/access review |

### 28.1. One asset may require multiple controls

Opaque AT needs:

- Confidentiality: secure storage, TLS, redaction.
- Integrity: token lookup/record integrity.
- Availability: AS/token store availability.
- Freshness: expiry/revocation/cache TTL.
- Accountability: issuance/revocation audit.

Do not try to find a single control for every property.

### 28.2. Controls can create new assets

For example, adding a cache to increase availability creates additional assets:

- Cache key/fingerprint.
- Cached active verdict.
- Cache encryption key if needed.
- Invalidation event.
- Cache administration permission.

Adding audit logging creates log data, storage, retention policies, and access permissions. Every new control must be fed back into the inventory if it creates valuable data or capabilities.

## 29. Asset validation: checking if the inventory is accurate

An inventory is only trustworthy if it can be verified. Several ways:

### 29.1. Data-flow walkthrough

Pick a real request in a test environment and trace:

1. Where is the token issued?
2. Which proxies/logging does the response pass through?
3. Where does the client store it?
4. Which gateways does the Authorization header pass through?
5. What data does the RS process/cache hold?
6. To which endpoint does the introspection request send the raw token/credential?
7. Which token/grant records and keys does the AS read?
8. Which fields do audit/metrics/traces record?

### 29.2. Access review

- Check workload IAM.
- Check AS client registrations.
- Check database roles and Redis ACLs.
- Check secret manager policies.
- Check KMS key policies.
- Check human break-glass access.
- Check CI/CD environment protections.

### 29.3. Telemetry sentinel

Use a test-only token and test-only client secret with clear markers to verify:

- Does not appear in application logs.
- Does not appear in gateway/proxy logs.
- Does not appear in traces/APM.
- Does not appear in metric labels.
- Does not appear in CI output/artifacts.

The marker must be a fake credential in a test environment; do not use production tokens as sentinels.

### 29.4. Backup/restore validation

- Restore into an isolated environment.
- Inspect token/grant records.
- Reconcile revocation events after the snapshot.
- Inspect key version/ciphertext mapping.
- Inspect audit evidence and retention.
- Confirm revoked tokens are not reactivated.

## 30. Asset inventory review triggers

Do not only review on a schedule; update when changes occur:

- Adding an OAuth client or partner.
- Adding an API/resource/audience.
- Changing scope or consent policy.
- Changing grant type or refresh token behavior.
- Adding an opaque/JWT dual-validation path.
- Adding an introspection cache or distributed cache.
- Rotating/revoking signing, HMAC, DPoP, mTLS, or KMS keys.
- Changing AS/RS endpoints, DNS, gateway, or service mesh.
- Changing secret manager, database, Redis, or backup platform.
- Adding a tenant/region/DR site.
- Changing logging/APM/analytics vendor.
- Adding CI/CD identities or deployment privileges.
- Having an incident, audit finding, or policy exception.

Each review should record the reviewer, date, version, and changed assets.

## 31. Practical checklist: have enough assets been identified?

### Scope and flows

1. AS, RS, clients, resources, tenants, and environments are identified.
2. Authorization, token, refresh, introspection, and revocation flows are drawn.
3. Trust boundaries and TLS termination points are marked.
4. Batch jobs, gateways, downstream services, and partner integrations are inventoried.

### Credentials and data

5. AT, RT, authorization code, and client credentials are recorded separately.
6. RS introspection credential is separated from user AT.
7. Token/grant/session/revocation state is inventoried.
8. Scope, audience, consent, and client/resource registrations are recorded.
9. Identity/tenant mappings and introspection metadata are classified.
10. HMAC, signing, encryption, DPoP, mTLS, and KMS keys are recorded by purpose.

### Storage and data lifecycle

11. At-rest, in-transit, and in-use locations are documented.
12. Log, trace, metric, crash dump, support bundle, and CI artifact copies are covered.
13. Backup/replica/snapshot and restore behavior are covered.
14. Cache key, verdict, TTL, invalidation, and eviction policy are covered.
15. Derived data/fingerprints/digests and key dependencies are covered.

### Ownership and access

16. Each asset has a business/data owner.
17. Each asset has a technical custodian.
18. Consumers and authority/verifier are identified.
19. Human/workload/external identities are distinguished.
20. An access matrix and indirect capability paths exist.
21. Least privilege is applied for the RS introspection caller.
22. Tenant/environment/region isolation review exists.

### Classification and risk

23. Classification and handling requirements exist.
24. C/I/A are evaluated alongside authenticity, privacy, accountability, and freshness.
25. Impact, likelihood, exposure, and blast radius exist.
26. Crown jewels and supporting assets are distinguished.
27. Threat scenarios exist for critical assets.
28. Residual risk owner and remediation plan exist.

### Lifecycle and evidence

29. Issuance/provisioning, rotation, revocation, expiry, retention, and deletion are covered.
30. Dependency graph and key/service recovery plan exist.
31. Evidence exists: IAM review, tests, audits, metrics, restore drills.
32. Review triggers and next review date exist.
33. The inventory contains no raw tokens, passwords, or private key material.

## 32. Conclusion

**Identifying protected assets is the first step in token security design**, because every threat model, control, and recovery plan needs to know what has value and which properties must be preserved. With OAuth 2.0 opaque tokens, assets do not stop at the access token string. It is necessary to identify refresh tokens, authorization codes, client credentials, RS introspection credentials, token/grant state, scope/audience policies, HMAC/KMS/PKI keys, identity/tenant mappings, introspection caches, AS endpoints/configs, audit logs, telemetry, CI/CD identities, and backups.

A useful inventory must describe **asset instance, owner, custodian, consumers, authority, classification, location, data flow, access policy, lifecycle, dependencies, backup/retention, threats, controls, and evidence**. Drawing flows and trust boundaries helps uncover copies of credentials in clients, networks, gateways, process memory, caches, logs, and backups. Analyzing CIA alongside authenticity, privacy, accountability, and freshness helps avoid protecting only confidentiality while neglecting policy integrity or revocation freshness.

Finally, the inventory must be verified via walkthroughs, access reviews, sentinel tests, restore drills, and review triggers. When a new control creates a new cache, key, log, or capability, update the inventory. **Properly identified assets with clear owners** help the design team prioritize controls by blast radius and business impact, rather than choosing solutions based on token format or component names.

## 33. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): OAuth roles, grants, authorization code, access/refresh tokens, and token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer credential semantics, token presentation, and security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation endpoint and token/grant lifecycle.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): RS authorization, introspection metadata, active state, and privacy.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS credentials and certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): proof-of-possession key and sender-constrained tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth threat mitigation and current security practices.
- [OWASP — Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): asset, threat, trust boundary, and risk analysis.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret inventory, access, rotation, storage, and incident response.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log data minimization, sensitive data exclusion, and access controls.
- [OWASP — Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): key/data storage and cryptographic controls.
- [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final): likelihood, impact, and risk assessment.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): access control, audit, identification, contingency planning, and system integrity controls.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle and management.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework): privacy risk identification and data processing context.
