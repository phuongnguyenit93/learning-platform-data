# Handling exposed credentials on the network: investigation, revocation, and trust recovery

**Exposed credentials on the network** are incidents in which material usable to **authenticate, sign, decrypt, or obtain access** is transmitted, stored, logged, shared, or accessed outside authorized bounds across network infrastructure and related systems. Credentials include passwords, API keys, OAuth tokens, session cookies, refresh tokens, SSH private keys, TLS/mTLS keys, certificates bundled with private keys, VPN pre-shared keys, Wi-Fi PSKs, RADIUS shared secrets, cloud service-account keys, and other machine-to-machine secrets.

The lesson **Handling exposed credentials on the network** belongs to the **Network Incident Response** chapter of the **SECURITY_NETWORK_SECURITY** module. It connects directly to network segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless networking, zero trust, cloud networking, and traffic analysis. The focus is on **limiting credential abuse, preserving evidence, revoking the exact right privileges, restoring services without opening new vulnerabilities, and proving the incident is truly resolved**.

**Core principle:** a secret appearing in a PCAP/log accessible to an authorized team **does not automatically prove an attacker obtained it**; conversely, finding no trace of unauthorized access **does not prove the secret is safe**. Response intensity must reflect **exposure level, credential privileges, revocability, remaining validity, reachable network paths, and usage evidence**. This document is a defensive guide for authorized environments, not instructions for accessing someone else's accounts or devices.

All `.example` domains, identities, documentation-range IPs, and timestamps in examples are fictional. **Never place real secrets into Markdown, terminal output, sample PCAPs, tickets, chats, SIEM tests, or screenshots.** Read-only commands apply strictly to assets the learner is authorized to inspect.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **credentials, secrets, identities, public certificates, private keys, bearer tokens, refresh tokens, sessions, and effective permissions**.
2. Identify exposure paths across **plaintext protocols, reverse proxies, access logs, packet captures, DNS, telemetry exporters, firewall/VPN configs, cloud, and containers**.
3. Assess **the likelihood of credential access** without mistaking exposure signals for confirmed exploitation.
4. Design a workflow: **declare incident → triage → preserve evidence → contain → revoke/rotate → investigate → recover → monitor → improve**.
5. Understand when to **revoke immediately** vs **issue replacements in a safe staged sequence** to reduce disruption.
6. Choose tailored actions for **passwords, OAuth/OIDC, API keys, JWTs, session cookies, SSH keys, TLS/mTLS certificates, VPN/PSK, RADIUS/TACACS+, SNMP, and cloud IAM**.
7. Analyze network telemetry to establish **exposure start time, copy locations, source/destination flows, and usage traces**, respecting TLS/NAT/DoH visibility limits.
8. Coordinate **IAM/IdP, PKI, SRE, SOC, NetworkOps, application owners, and privacy/legal** according to incident scope.
9. Verify **old credentials are genuinely rejected** across all enforcement points and related sessions/tokens are handled.
10. Build **test matrices, playbooks, and runbooks** applicable safely in production.

## 2. Definitions: how do credentials differ from identities and permissions?

An **identity** identifies a principal: user, device, workload, service account, or organization. A **credential** is proof or material used in an authentication mechanism to assert or represent an identity. **Authorization** governs what that principal may do on resources.

| Concept | Example | Why distinguish? |
|---|---|---|
| **Identity** | Service account `orders-api` | Principal name, not a secret itself |
| **Password** | User password | Used to perform authentication |
| **API key** | Partner API access key | Often represents an app or tenant; scope varies by provider |
| **Bearer access token** | OAuth access token | Anyone holding the token can use its scope if accepted by verifiers |
| **Refresh token** | Token used to mint new access tokens | Can sustain access longer than access tokens |
| **Session cookie** | Session ID cookie | Points to server-managed session state or differently scoped session data |
| **Private key** | SSH/TLS client key | Used for signing/proof of possession; not the public certificate |
| **Public certificate** | X.509 certificate without private key | Designed for public distribution; not secret by default |
| **VPN PSK** | Shared secret for IKE or other connections | Often affects multiple peers, not just one user |
| **Authorization scope** | `read:invoices` | Permissions granted to the credential/identity |
| **Trust anchor** | Trusted Root CA certificate | Public, though altering truststores expands trust boundaries |
| **Recovery code** | Account recovery code | Secret capable of recovering or bypassing auth steps |

### 2.1. An exposed credential is not always the entire secret

A packet containing a **public server TLS certificate** does not mean the server private key leaked. A **Base64URL-decoded JWT header/payload** exposes readable claims to whoever holds the token; however, **the full bearer JWT string** remains an access-granting secret. A certificate **hash or fingerprint** is not a private key.

### 2.2. Bearer tokens differ from proof-of-possession

A **bearer token** works for anyone holding it if verifier checks pass. A **sender-constrained token**—bound to an mTLS certificate or DPoP key—requires proving key possession. If the token leaks without the proof key, replay risk may drop; **never assume zero risk** if the key, endpoint, or implementation is also compromised.

### 2.3. Authentication differs from session lifetime

Changing a password **does not automatically terminate all active sessions** across every product. Revoking a refresh token does not automatically kill **self-contained access tokens** still valid until expiry if downstream services validate signatures locally without querying the authorization server. Verify each IdP and verifier's exact behavior.

## 3. Degrees of "exposure" to distinguish

**Exposure status** is part of triage, not a binary yes/no.

| Status | Example | Evidence to seek |
|---|---|---|
| **Potentially captured** | App sends Basic Auth over internal HTTP | PCAP/flow path, TLS presence |
| **Stored in managed log/PCAP** | Proxy debug log contains token | Raw storage path, access permissions, timeframe |
| **Visible outside scope** | Dashboard accidentally shared company-wide | ACL/access logs, viewers |
| **Unauthorized read/download** | Unauthorized account exported PCAP | Query/download audits, storage logs |
| **Signs of credential use** | API calls from unfamiliar IP/ASN/device for same principal | Auth/authorization logs and session binding |
| **Confirmed credential abuse** | Confirmed unauthorized resource actions | Forensic correlation, resource audits |
| **Unknown impact extent** | Export logs expired; insufficient audit trail | Record uncertainty; respond per privilege/risk |

**Do not wait for ironclad proof of exploitation before handling a live, privileged, publicly exposed secret.** Conversely, do not declare "confirmed data exfiltration" from a logging misconfiguration lacking retrieval evidence.

### 3.1. Discovery time, exposure time, and validity window

Distinguish:

- **First exposure:** when the secret first entered an accessible path/record.
- **First observable access:** earliest logged read/export of the artifact.
- **Last exposure:** final time the secret was emitted into uncontrolled logs/packets.
- **Revocation effective:** when verifiers actually reject the old secret—often later than when an admin clicked "revoke."
- **Session termination:** when previously minted sessions stop working.
- **Investigation window:** may need to start **before first known exposure** if logs have gaps.

## 4. Credential exposure surfaces in network infrastructure

| Exposure path | Concrete example | What to clarify |
|---|---|---|
| **Plaintext protocol** | Telnet, FTP, unencrypted HTTP Basic, legacy admin API | Did the secret actually cross the wire in plaintext; who could see the path? |
| **TLS-terminating proxy** | Reverse proxy logging Authorization/Cookie headers | Do raw headers sit on proxies, log exporters, or backends? |
| **Packet capture** | PCAP storing credential-bearing payloads/headers | Where is the file, who read it, retention, downloads/exports? |
| **Access logs / tracing** | API key in URL query params, token in trace attributes | Redaction at source, collectors, storage, and replicas |
| **VPN/network appliance config** | Pre-shared key or service password in config backups | Backup encryption, RBAC, config repositories |
| **DNS** | API token accidentally placed in subdomain/TXT | Query logs, DNS caches, external resolver visibility |
| **Container/Kubernetes** | Secret printed in startup logs or debug endpoints | Pods/log agents/RBAC, ingress/egress network paths |
| **Cloud** | Cloud access key sent to webhook/logging SaaS | IAM audits and region/account scope |
| **Wi-Fi/NAC** | Exposed PSK, RADIUS shared secret, or EAP password | Client/AP/RADIUS scope, active sessions, roaming effects |
| **Email/chat/ticket** | Posting config snippets containing keys | Distribution, retention, and copy permissions |
| **Third-party monitoring** | SaaS ingesting full headers or PCAPs | Vendor access, contractual incident handling |
| **CI/CD artifacts** | Env files holding VPN/server credentials | Build logs, artifact access, dependency credentials |

### 4.1. TLS does not eliminate exposure risk

TLS protects data **over the encrypted segment** when configured and validated properly. However:

- Secrets still exist in process memory at the **client** pre-encryption and **server** post-decryption.
- Load balancers, WAFs, and TLS-terminating reverse proxies see HTTP headers.
- Debug/tracing code can emit tokens into logs.
- Proxy re-encryption protects the next hop while proxy logs may still leak the secret.
- Encrypted TLS PCAPs **do not contain plaintext headers** unless decryption keys or endpoint captures exist.

### 4.2. What is typically NOT a credential in captures?

- Public TLS certificates without private keys.
- Public SSH host keys.
- Normal DNS A/AAAA/CNAME resolution records.
- Standalone IP/MAC addresses or service names.
- Certificate serial numbers or fingerprints.
- **Trace IDs** or correlation IDs (unless a badly designed app treats them as authorization tokens).

These can be **topology/identity sensitive**, yet are not login secrets comparable to passwords/API keys. Never mass-rotate public certificates merely because a certificate chain appeared in a TLS handshake.

## 5. Threat model: what can an actor do with the credential?

~~~mermaid
flowchart LR
    EXP[Secret exposed in network/log/artifact] --> ACCESS{Can attacker access secret?}
    ACCESS -->|No / unknown| TRIAGE[Validate visibility and preserve evidence]
    ACCESS -->|Yes| VALID{Credential still accepted?}
    VALID -->|No| INVEST[Investigate historical use]
    VALID -->|Yes| SCOPE[Scopes, trust boundaries and reachable targets]
    SCOPE --> USE[Possible unauthorized access / lateral movement / exfil]
    USE --> RESP[Contain, revoke, recover and verify]
    TRIAGE --> RESP
    INVEST --> RESP
~~~

### 5.1. Two boundaries to analyze

1. **Data-access boundary:** who can read the packet/log/artifact containing the secret?
2. **Credential-use boundary:** once held, which endpoints can it call, from which network locations, with what privileges?

For example, a VPN PSK leaked in a config backup while firewall rules allow only partner IP ranges reduces Internet exposure. Yet **IP allowlists change or get bypassed**, and shared secrets affect multiple peers; never skip key rotation.

### 5.2. Privileges do not live solely inside one token

- An API key may carry write access across many tenants.
- A session cookie may grant user access without passing admin step-up.
- A cloud service-account key inherits permissions from evolving role bindings.
- An SSH key may be accepted across many servers via copied `authorized_keys`.
- A RADIUS shared secret underpins trust between NADs and servers, not just one client.
- A root/intermediate CA private key has a **far larger blast radius than a leaf service key**.

### 5.3. Visibility limits from the network viewpoint

When traffic traverses VPN/mTLS/DoH/TLS, passive sensors see only **IP/port/bytes/timestamps**; never claim you observed the secret content. Authentication and authorization trails reside in **IdPs, API gateways, IAM, or application audits**, requiring appropriate access.

## 6. Risk-based severity classification

No universal severity scale fits every organization. Evaluate using **privilege, exposure breadth, validity, usability, abuse signals, and data consequences**.

| Factor | Relatively lower | Relatively higher |
|---|---|---|
| **Credential privilege** | Read-only, single sandbox resource | Admin, signer, CA, wildcard production scopes |
| **Exposure location** | Encrypted, audited internal vault | Public repo, Internet bucket, shared dashboard |
| **Remaining validity** | Expired and confirmed rejected by verifiers | Live long-lived static key |
| **Usability** | Proof key uncompromised, isolated network | Bearer token replayable from Internet |
| **Access evidence** | Zero out-of-scope access with full audit | Downloads, foreign logins, or API actions seen |
| **Spread potential** | Single test device | Shared secret across many devices/regions |
| **Related data** | Public test data | Confidential/restricted, customer records |
| **Verifiability** | Complete audits | Wiped logs, expired retention, missing telemetry |

### 6.1. Caution on numeric scoring

Internal triage scoring models can help, but **never sum scores into an absolute risk truth**. A leaked intermediate CA private key or IAM root recovery code demands critical urgency even if "observed accesses = 0."

### 6.2. Three illustrative priority tiers

- **Urgent:** live, public production admin token, or confirmed unauthorized usage.
- **High:** multi-site shared VPN PSK sitting in a broadly readable backup without observed abuse yet.
- **Planned:** expired lab token verified as stored only in a restricted store and unused by apps.

These are **illustrations**, not formal organizational SLAs or legal/contractual reporting thresholds.

## 7. Roles, responsibilities, and coordination channels

| Role | Primary decisions / responsibilities |
|---|---|
| **Incident Commander (IC)** | Orchestrates incident, priorities, timeline, communications, and authorized decisions |
| **SOC / Threat Hunting** | Aggregates indicators, hunts unauthorized usage, maintains chain of evidence |
| **IAM / IdP Owner** | Disables accounts, revokes sessions, rotates secrets, checks federation |
| **PKI / Security Engineering** | Key compromise response, certificate revocation/reissuance, CA trust remediation |
| **NetworkOps** | VPN/NAC/RADIUS/firewall/route segmentation, failover, appliance credentials |
| **SRE / Platform** | Workload deployments/secret stores/agents, rollbacks, application SLOs |
| **Application Owner** | Token scopes, client updates, service behavior, business impact |
| **Cloud Security** | IAM policies, cloud keys, service principals, provider audits, STS sessions |
| **Privacy/Legal/Compliance** | Data classification, contractual/regulatory incident obligations |
| **Communications/Support** | Approved internal/partner/user notifications and status updates |

### 7.1. Secure incident communication

- Use access-controlled incident channels; never paste actual secrets into messages.
- Reference each secret by **secret ID, owner, scope, or safe fingerprint**.
- Separate technical containment threads from broad stakeholder updates.
- Log decisions and approvers, especially when disrupting VPN/identity access.
- When rotating shared secrets with partners, use pre-agreed authenticated channels; never email new keys in plaintext.

### 7.2. Enforce proper authorization

Discovering a credential in a PCAP does **not** grant permission to **test-log-in with it**. Attempting login creates unauthorized access and taints evidence. Verify validity through **IdP/admin APIs/audits or authorized test harnesses**, never ad-hoc live replays.

## 8. Lifecycle of responding to exposed credentials

~~~mermaid
flowchart TD
    DETECT[Detect / receive report] --> TRIAGE[Triage scope and sensitivity]
    TRIAGE --> PRESERVE[Preserve evidence and stop further logging]
    PRESERVE --> CONTAIN[Contain accounts, network paths and sessions]
    CONTAIN --> ROTATE[Revoke or rotate credentials safely]
    ROTATE --> INVESTIGATE[Investigate historical use and blast radius]
    INVESTIGATE --> RECOVER[Restore business flows with new secrets]
    RECOVER --> VERIFY[Verify old credentials rejected]
    VERIFY --> MONITOR[Heightened monitoring and lessons learned]
    MONITOR --> CLOSE[Incident closure with evidence]
    INVESTIGATE -.New indicators.-> CONTAIN
~~~

**This is not a rigid waterfall.** For an active compromised admin credential, revoke/disable may happen **simultaneously with preserving evidence**. For a core routing/AAA shared secret without abuse yet, emergency HA/coordinated rotation avoids unnecessary outages without stalling endlessly. Credential nature and risk dictate ordering.

### 8.1. Mandatory milestones

- Detection timestamp and reporting source.
- First/last known exposure and last known valid use.
- Storage locations, telemetry pipelines, and dependent systems.
- Incident severity, owner, and approver.
- Per-verifier credential status: old accepted/revoked/expired/unknown.
- Session and refresh-token state.
- Replacement key deployment status on clients and servers.
- Negative test results rejecting the old credential across approved scope.
- Monitoring window and unresolved uncertainties.

## 9. Triage: the first 15 decisions

1. **Do not copy the secret elsewhere.** Use metadata/references.
2. Confirm it is truly a secret rather than public or already-redacted data.
3. Identify secret type: password, API key, bearer/refresh token, private key, PSK, or cert.
4. Identify principal, account/project/tenant, environment, and owner.
5. Determine privilege level and which resources are network-reachable.
6. Establish first-seen and last-seen times across logs/PCAPs.
7. Map where the artifact replicated: object storage, SIEM, backups, tickets, SaaS.
8. Assess whether anyone outside scope could access the artifact.
9. Check whether the secret is still valid, its expiry, and revocability.
10. Hunt for anomalous auth/API use **without logging in with the secret**.
11. Check for active sessions, refresh tokens, or long-lived connections.
12. Assess revocation impact: production dependencies, VPNs, network gear, routes.
13. Coordinate IC and owners to pick **revoke now / staged rotation / emergency isolation**.
14. Stop ongoing leaks: debug logging, excessive captures, unsafe exporters.
15. Document decisions, evidence, and unknowns; never declare "safe" with missing logs.

### 9.1. Incident worksheet template

| Field | Illustrative description |
|---|---|
| Incident ID | `INC-example-2026-007` |
| Secret reference | `secrets/payments/partner-key-v2` (not the key value) |
| Type | Partner API key |
| Owner | `payments-platform` |
| Environment | production |
| Identity/scope | `partner-client`, `write:invoice` |
| First/last exposure | Verified UTC timestamps |
| Artifact locations | proxy debug logs + SIEM index + backup |
| Current status | suspected exposure, abuse unconfirmed |
| Containment decision | stop header logging + network scope + rotate |
| Revocation plan | provision new key → deploy → revoke old key, or revoke immediately if abused |
| Dependent services | `orders-api`, `billing-worker` |
| Test evidence | new key works, old key denied, no new log leak |
| Remaining uncertainty | storage export audit incomplete |

This is a **note-taking template** containing no real credentials.

## 10. Preserving evidence without multiplying the secret

A common mistake is copying raw **`Authorization` headers, cookies, or private keys** into multiple tools "just to be thorough," widening exposure. Separate **raw evidence** inside restricted vaults from **redacted working notes**.

### 10.1. Evidence worth preserving

- Packet captures/time ranges from authorized sensors.
- Auth/authorization audit events (actor, IP, device, method, MFA, result).
- Proxy access logs and collector exporter/version configs.
- Cloud IAM API events, role assumptions, token issuances, and resource actions.
- VPN/NAC/RADIUS/TACACS+ session logs.
- Kubernetes audit/Pod UID/deployment/secret references.
- Key/certificate issuance, revocation, and expiry events.
- Network flow/NAT mapping logs, firewall rules, and change history.
- File/object metadata: creation, permissions, reads, downloads, copies.
- Proof that old secrets are rejected and new secrets work.

### 10.2. Chain of custody and access restrictions

1. Record collector, timestamp, sensor/tool version, timezone, and filters.
2. Store originals in encrypted, access-restricted vaults with read/export auditing.
3. Work from redacted derivatives when feasible without altering originals.
4. Set retention per incident, data classification, and legal obligations.
5. Never attach secret-bearing raw PCAPs to broad tickets/chats.
6. If value matching is necessary, use **protected secret lookup systems** with bounded matching.
7. Plain hashing of low-entropy passwords/tokens risks offline dictionary guessing; if fingerprinting tokens, use **keyed HMAC or high-entropy keyed hashes with strict access controls** per policy.
8. In external summaries, share only authorized **secret IDs or permitted trailing characters**, never full values.
9. Never arbitrarily wipe raw forensic data under legal hold; block new access/replication per approval instead.
10. Do not let log redaction strip essential **actor, timestamp, scope, and outcome** fields.

### 10.3. Why "deleting from the dashboard" is insufficient

Data often lingers in collector buffers, SIEM raw indices, object storage, replicas, backups, exports, email attachments, and third-party monitors. Hiding UI visibility addresses **only one surface**. Inventory all copies, lock down permissions immediately, and execute audited deletion/retention workflows.

## 11. Packet capture and network telemetry: what's visible and what isn't?

| Vantage point | Observable | Limitations |
|---|---|---|
| Plaintext HTTP PCAP | Headers/payloads may expose Basic Auth/tokens | Limited to sensor path and snaplen |
| HTTPS TLS PCAP | IPs/ports, version-dependent TLS metadata | Cannot read `Authorization` header without authorized decryption |
| TLS-terminating reverse proxy | HTTP headers/URL/body if logged/inspected | Can itself become a new leak source |
| Firewall flow logs | Source/dest/port/bytes/allow/deny | Cannot identify credential values |
| NetFlow/IPFIX/sFlow | Flow volume/metadata, sampled headers if supported | Sampling/coverage and packet privacy |
| VPN/AAA logs | User/device/auth outcome/tunnel lifecycle | Does not prove packet payloads |
| DNS query logs | Domains/queries/responses in scope | Cannot see tokens used inside HTTPS |
| EDR/Endpoint logs | Processes, auth attempts, file accesses per agent | Requires privileges and coverage |
| Cloud IAM logs | Principal/API/action/outcome | Log gaps and ingestion lag |
| App audits | Resource operations, tenant/user authZ | Local app logs may be tampered if host compromised |

### 11.1. TLS private keys do not cross standard handshakes

In normal TLS, **server/client private keys are never transmitted in the handshake**. Public certificates may appear depending on version/context, while private keys reside on endpoints/HSMs/keystores. Suspected private-key leaks stem from **key files, config exports, backups, memory compromise, CI artifacts, source repos, or secret-store reads**—not seeing a TLS certificate in a PCAP.

### 11.2. Authorized TLS decryption for investigations

Enterprises sometimes operate authorized TLS-decrypting proxies or app-level header tracing, which **increases the duty to protect decrypted data**. Never disable certificate validation, ask users for raw passwords/secrets, or extract TLS session keys without explicit approval and architecture support.

### 11.3. Secrets leaked in URLs or DNS

URL query parameters leak into reverse proxies, browser histories, analytics, and shared logs. Tokens placed in DNS labels/TXT traverse multiple resolvers, DNS security logs, and caches. **Rotate the secret and fix application design**—never merely hide a log line. Because DNS queries can reach external authoritative servers, assess external exposure scope.

## 12. Determining blast radius and abuse paths

One credential may belong to **one service identity** yet be accepted across **many resources** or environments. Blast radius combines **privileges + reachability + validity window + abuse feasibility**, not just how many clients hold the secret.

### 12.1. Building a dependency graph

~~~mermaid
flowchart TD
    K[Exposed key reference] --> ID[Principal / token audience / permissions]
    ID --> API[API resources / SaaS tenant]
    ID --> CL[Cloud IAM roles / projects]
    ID --> VPN[VPN / network services if applicable]
    API --> DATA[Data classifications and operations]
    CL --> DATA
    VPN --> NET[Reachable network segments]
    NET --> DATA
    K --> DEP[Applications/agents holding old secret]
    DEP --> ROT[Rotation and availability plan]
~~~

### 12.2. Fields to map

- Credential **type, issuer, tenant, audience, scope, environment, and expiration**.
- Who/what: users, Pods, devices, CI jobs, network appliances.
- Where: accepted endpoints, trust domains, resource policies, service accounts.
- Privileges: read, write, admin, token minting, signing, key management.
- Network reachability: Internet, VPN, peering, private endpoints, management zones.
- Distribution: secret store references, env vars, config backups, PKCS#12 bundles.
- Active sessions, refresh-token families, delegated permissions, or chained credentials.
- Current consumers and rotation dependencies.
- Adequacy of monitoring/identity logs to spot unusual use.

### 12.3. Indirect blast radius

A cloud key with only Secret Manager read access lets an abuser harvest **many other secrets**. A VPN credential reaching a management subnet extends risk far beyond VPN auth. An intermediate CA signing key lets the holder mint certificates trusted within chain/policy limits. **Assess privilege chaining via authorized security review**, never by testing exploits with the leaked credential.

## 13. Handling user passwords and administrative accounts

Passwords participate in **stateful, multi-step authentication**: login, MFA, session creation, refresh, or federation. Changing the password string alone is often insufficient.

### 13.1. Triage and control workflow

1. Identify user/account ID, system owner, IdP, and systems authenticating with the password directly.
2. Determine if **plaintext password** leaked or only a hash/snippet; leaked hashes still demand risk assessment.
3. Inspect last successful/failed logins, new devices, impossible travel (weighted by reliability), MFA events, and recent password resets.
4. Temporarily disable or lock the account if risk/scope requires per policy.
5. **Reset password via an authenticated channel**—never paste new passwords in tickets/chats.
6. **Revoke sessions/refresh tokens** per IdP/app capabilities and verify downstream session persistence.
7. Audit MFA enrollments, recovery methods, federated grants, and app passwords.
8. Inspect newly granted admin/role bindings, new API keys, and delegated sessions during the suspect window.
9. Check for password reuse on other systems; notify users per policy without asking them for old passwords.
10. Monitor post-remediation logins and sensitive resource actions.

### 13.2. Password-authenticated service accounts

Service accounts often **lack UI MFA**, share passwords across apps, or never expire. You must:

- Inventory all consumers and target apps.
- Issue replacement credentials via secret managers/standard workflows.
- Roll out consumers via canary/HA to avoid outages.
- Revoke the old credential and verify rejection.
- Inspect surviving application connection pools/sessions.
- Migrate to workload identity, mTLS, or short-lived tokens where feasible.

### 13.3. Shared human/service passwords

This indicates an architectural flaw to fix. When multiple humans or devices share one secret, usernames cannot attribute actions. Move toward **per-user/per-service identities**, privileged access management, and centralized auditing.

### 13.4. Resets and sign-outs can be independent

Never promise "changing password = logging out every device." Apps may hold valid session cookies, SSO federation tokens, offline tokens, or remembered devices. Ask product owners and **test post-revocation authorization behavior**.

## 14. OAuth/OIDC, JWTs, refresh tokens, and session cookies

Tokens commonly leak via **`Authorization: Bearer` headers, Cookies, URL queries, redirect logs, traces, crash dumps, or debug proxies**. Remediation depends on issuer and verifier design.

### 14.1. Token classification

| Type | Exposure risk | Remediation approach |
|---|---|---|
| **Opaque access token** | Usable against APIs until expiry/revocation via introspection | Revoke at auth server; verify resource servers check live state |
| **Self-contained JWT access token** | Accepted by signature until `exp` | Revoke per design: denylist/version/short TTL; rotate signing keys only with planned rollout |
| **Refresh token** | Mints fresh access tokens long-term | Revoke token family/grant; verify rotation and reuse detection |
| **OIDC ID token** | Asserts auth event for client audience; abuse depends on client | Trace misuse paths; never use ID tokens as API bearer tokens |
| **Session cookie/ID** | Represents authenticated web session | Invalidate server-side session, rotate identifiers, check session stores |
| **DPoP/mTLS-bound token** | Requires matching proof key/certificate | Check whether proof credential leaked alongside token |
| **Signed URL** | Grants object read/write for scope and TTL | Revoke signing basis/object policy/URL if supported; check download audits |

### 14.2. JWTs are not "encrypted security"

Most JWS-format JWTs are only **signed**; anyone can Base64URL-decode the payload claims, though claims must never be modified or trusted without validating signature, audience, issuer, and expiry. An exposed full bearer JWT remains an active secret. Never paste raw JWTs into external online decoders.

### 14.3. Revocation must account for verifiers

A signature-valid JWT keeps working if an API service **skips revocation lists** or token-version checks. For urgent response, consider:

- Disabling principal/resource access at the policy/authorization layer.
- Blocking suspect sessions/clients via incident-approved controls.
- Rotating signing keys **only if the signing key is affected** or via an owner-approved plan, as it invalidates all active tokens.
- Waiting for expiry only under documented risk acceptance for low-scope, contained cases—**never wait out expiry for high-risk secrets**.

### 14.4. Refresh tokens can outlast short-lived access tokens

A 5-minute bearer access token expires fast, yet a leaked refresh token lets an actor mint new access tokens until the grant is revoked or reuse detection triggers. Inspect **refresh families, offline access, device grants, sessions, and delegated permissions**.

### 14.5. Cookie attributes curb some attacks, not leaked cookies

`Secure`, `HttpOnly`, and `SameSite` defend against specific threat classes. Once a cookie leaks via logs/PCAPs or host compromise, **server-side session invalidation remains essential** alongside CSRF/XSS/session-fixation defenses.

## 15. API keys, webhooks, and SaaS integrations

API keys power **service integrations**, and many providers allow creating a new key before deleting the old one—minimizing downtime when weighed carefully against abuse risk.

### 15.1. API key response checklist

1. Identify issuer/provider and **key ID**—never log the full key in incident notes.
2. Verify environments/tenants/regions, scopes, and allowed client networks.
3. Locate every workload, CI job, scheduled task, webhook, and partner using the key.
4. Review provider audits for last-used IP, API methods, resource accesses, and anomalous actions.
5. For active abuse or critical exposure: **revoke/block immediately** per authority, managing resulting disruption.
6. Where abuse is unconfirmed and downtime severe: issue a narrow-scoped new key, cut over consumers, verify, then revoke the old key ASAP within an approved window.
7. Check retry queues, pending jobs, and secrets cached in memory/connection pools.
8. Check whether the key can mint additional keys or delegated grants; audit any downstream privileges.
9. Narrow IAM/API resource privileges even when network egress restricts to the SaaS endpoint.
10. Verify headers/queries/bodies no longer log the new key.

### 15.2. An approved destination does not mean data is safe

A valid API key for object storage or logging SaaS can exfiltrate data to an **allowlisted domain**. Egress firewalls cannot replace application authorization and resource-level IAM. Pair **scopes, tenant/bucket restrictions, DLP, quotas, and resource audits**.

### 15.3. Webhook signing keys

Webhooks often use HMAC shared secrets to authenticate messages. Exposure allows attackers to forge valid-looking events. Rotation requires:

- Key IDs/versioning, supporting brief time-boxed dual verification if needed.
- Sequenced publisher and subscriber updates.
- Replay protection via timestamps/nonces/event IDs.
- Monitoring unsigned/old-key verification failures.
- Revoking old keys and testing rejection of old signatures.
- Keeping full shared secrets and raw sensitive event bodies out of logs.

**Never merely change the public webhook URL** when the signing secret leaked.

## 16. SSH keys, bastions, and device administration

An **SSH private key** accepted by bastions, Linux servers, or network appliances is a credential; the **public key** is not secret. Impact depends on where the public key is authorized and what privileges the account holds.

### 16.1. Workflow when an SSH private key is exposed

1. Identify key fingerprint, principal, owner, and every target trusting the public key.
2. With SSH CAs, identify **user certificates**, validity periods, and CA/revocation mechanisms.
3. Remove or revoke authorization for the old public key/SSH certificate across all approved targets.
4. Generate a new key pair under cryptographic policy, favoring hardware-backed keys where appropriate.
5. Distribute public keys/certificates via configuration management/CA—never copy private keys.
6. Audit accounts, `sudo`, `authorized_keys` changes, and bastion logs.
7. Test in lab/approved paths that the old key is rejected and the new key works.
8. Inspect active SSH sessions, cached agents, and port forwards; removing a key does not always kill open sessions.
9. Tighten bastion/firewall management access and boost monitoring.
10. Audit apps/CI/CD embedding the private key and purge/rotate copies per policy.

### 16.2. SSH host keys vs SSH user keys

- **Host private key compromise** enables server impersonation if client trust checks are weak.
- **User private key compromise** grants login to servers accepting that public key.
- **SSH CA private key compromise** compromises broad certificates/identities.

Each carries distinct scope and rotation workflows; "swap `authorized_keys`" does not remediate a CA compromise.

### 16.3. SSH agent forwarding

SSH agent forwarding lets a compromised intermediate host abuse an agent credential without ever copying the private key file to disk. Inspect approved bastion/session logs and agent-socket permissions rather than searching only for private-key files on servers.

## 17. TLS/mTLS private keys, certificates, and PKI

TLS/mTLS exposure distinguishes **leaf service keys**, **client-auth keys**, **intermediate CA keys**, **root CA keys**, and **truststore certificates**.

### 17.1. When a leaf server private key is exposed

- Identify key pair, cert serial/SANs, owner, endpoints, clusters/regions, and timeline.
- Generate a new key pair, issue the replacement cert, and roll it out to exact endpoints.
- **Revoke the old cert** per PKI policy where supported; verify CRL/OCSP or actual trust controls.
- Purge old keys from secrets/keystores, backups, and CI per process; track unpurgeable copies.
- Verify clients still trust the certificate chain/trust anchors.
- Correlate server identity, SNI, TLS termination points, and alternate proxies/LBs.
- Monitor TLS handshake failures, mTLS authorization decisions, and service SLOs.
- Test whether any clients/regions still accept the old certificate.

**Note:** revocation checking varies widely across TLS stacks and clients; several fail open or skip checks entirely. Never promise CRL/OCSP alone blocks old certificates without verifying.

### 17.2. When a client mTLS private key is exposed

Anyone holding the client key can impersonate that workload/client within trust/policy limits. Replace **key + certificate**, revoke/deny the old principal/cert where supported, rotate workload identity, and **audit resource-server authorization**. Replacing only server certificates does not address a leaked client-auth key.

### 17.3. When a CA signing key is exposed

This is a **far higher-tier trust incident** than a leaf compromise:

1. IC/PKI lead identifies root/intermediate scope, signing permissions, and certificate population.
2. Halt/restrict unauthorized issuance and lock down HSM/CA admin access.
3. Gather issuance logs, CT logs, or enterprise certificate inventories within scope.
4. Assess potentially forged certificates and which truststores trust the CA.
5. Plan CA/trust-anchor replacement, leaf certificate reissuance, chain updates, and revocation/distrust.
6. Roll out cleanly to prevent enterprise-wide TLS/mTLS outages.
7. Verify trust bundles across Java, browsers, OSes, ingresses, service meshes, VPNs, and network gear.
8. Monitor handshake/trust errors and unauthorized issuance.
9. Never distrust a root CA enterprise-wide without an emergency plan unless forced by risk.
10. Close with evidence of trust rotation, revocation, and incident review.

### 17.4. HSM/non-exportable keys

Keys inside HSMs/KMS may be non-exportable; exposing a **key identifier/certificate** does not mean the private key was extracted. Yet if an attacker acquires **signing API permissions**, they can abuse the key without exporting it. Audit key policies, KMS logs, signing operations, and compromised callers.

### 17.5. Certificate rotation and OCSP/CRL

Distinguish:

- **NotBefore/NotAfter:** certificate validity window.
- **Revocation:** CA status handled per client policy.
- **Trust anchor acceptance:** do clients trust the issuer/chain?
- **Identity binding:** do SAN/SPIFFE ID/client principals match policy?
- **Session reuse:** already-established TLS connections do not automatically drop when a new cert deploys.

**Crucial negative test:** target clients or services **must reject the old cert/key** per incident policy—do not just verify the new cert is served.

## 18. VPN, Wi-Fi/NAC, and RADIUS/TACACS+ secrets

Network-layer credentials affect **many devices and long-lived tunnels**, requiring NetworkOps coordination to avoid self-inflicted outages.

### 18.1. VPN username/password or MFA sessions

- Disable compromised user/device access per risk level.
- Reset passwords and revoke VPN/SSO sessions/tokens.
- Inspect active tunnel lifecycles, client certificates, device posture, and MFA enrollments.
- Correlate VPN login source IP, device ID, assigned tunnel IP, and network flows.
- Check lateral movement over VPN to Mgmt/Prod and newly granted accounts.
- Confirm firewall segmentation continues constraining VPN users.

### 18.2. IPsec/IKE PSK or peer certificates

With a shared **IPsec pre-shared key** across multiple peers, exposure carries wide impact. Plans typically require:

1. Inventorying peer IDs, IKE versions/auth methods, and HA sites.
2. Checking vendor support for safe dual-key/overlap windows (if any).
3. Coordinating two-ended key updates and rekey timing.
4. Verifying tunnel establishment, routes, traffic selectors, and crypto negotiation.
5. Removing the old PSK and verifying old-auth rejection.
6. Monitoring tunnel flaps, routing failover, NAT-T, and service availability.

For **client-certificate** VPNs, follow leaf client PKI procedures instead of PSK workflows. For **WireGuard**, an exposed peer private key requires rotating the keypair, updating peer public-key mappings, auditing ACLs/`AllowedIPs`, and checking active sessions—there is no X.509 certificate revocation unless X.509 wrappers are used.

### 18.3. Wi-Fi PSKs

WPA-Personal relies on shared passphrases/PSKs; exposure can let unauthorized clients join if other controls permit. Rotation requires:

- Separating corporate vs guest SSIDs and affected client counts.
- Updating APs/controllers and managed devices per change plan.
- Replacing the old credential and verifying old clients are denied.
- Preserving VLAN segmentation and client isolation.
- Evaluating migration to **802.1X/EAP-TLS** with per-device identities where appropriate.

### 18.4. EAP-TLS and RADIUS

In WPA-Enterprise/802.1X, exposing a **client private key/cert** differs from exposing a **RADIUS client–server shared secret**:

- Client cert/key: revoke/reissue for one device/user and verify identity mappings.
- RADIUS shared secret: rotate per NAS/AP/switch/VPN-gateway–to–RADIUS-server pair; mismatches break auth for many clients.
- Inspect authorized 802.1X sessions, reauthentication timers, CoA/Disconnect support, and AAA logs.
- For password-based EAP methods, check both credentials and server-certificate validation.

### 18.5. TACACS+ secrets and network admin logins

A TACACS+ shared secret secures exchanges between network gear and the AAA server—it is not an admin's personal password. Exposure requires rotating on both device and AAA server safely, auditing admin commands, and reviewing fallback local accounts. Transport security varies by version/implementation and deployment; never assume the shared secret guarantees modern encryption across all management paths.

## 19. Network devices: SNMP, routing authentication, and management secrets

Network gear holds many secrets in configs/backups:

- SNMPv1/v2c **community strings**.
- SNMPv3 authentication/privacy keys.
- NETCONF/RESTCONF/API tokens, SSH admin credentials.
- Routing protocol auth keys such as BGP TCP-MD5/TCP-AO or key chains per platform.
- OSPF authentication or control-plane integrity mechanisms per version.
- Local break-glass admin accounts.
- NTP authentication keys where deployed.
- Secrets for TACACS+/RADIUS/Syslog/TLS collectors.

### 19.1. SNMPv1/v2c communities

Community strings allow read or write depending on config; exposed write communities carry higher risk. Defenses:

1. Restrict allowed UDP/161/162 sources on the management plane.
2. Rotate communities on devices and managers, revoking old strings.
3. Audit SNMP write permissions and recent config edits.
4. Migrate to SNMPv3 `authPriv` where feasible.
5. Restrict MIB views and per-manager access; never rely on community strings alone.

### 19.2. SNMPv3 authentication/privacy

SNMPv3 defines users/keys and security levels, though **`authNoPriv` does not encrypt payloads** like `authPriv`. On exposure, rotate user keys/passwords properly, check engine IDs/time and manager configs, and never log new secrets in SNMP trap logs.

### 19.3. Routing authentication key compromise

When BGP/TCP-AO/TCP-MD5/OSPF auth keys leak, assess **adjacency/session security** and on-path/off-path abuse feasibility per reachability. Rotation plans must:

- Inventory neighbors, address families, and algorithm/key-chain support.
- Use device-supported hitless key rollover mechanisms when available.
- Coordinate both sides to prevent route flaps.
- Monitor control-plane counters, BGP sessions, routing convergence, and route changes.
- Avoid dropping Internet/WAN cores due to uncoordinated rollover without fallback.
- Verify the old key is rejected and control-plane policies remain intact.

### 19.4. Break-glass accounts and configuration backups

Emergency accounts often bypass central IdPs; if leaked inside router/switch backups, lock down backups, rotate local credentials per change plan, and test continuity. **Never delete the sole working break-glass account** before confirming a controlled alternative works.

## 20. Cloud IAM, access keys, and temporary credentials

Cloud platforms span long-lived access keys, workload/service principals, temporary security tokens, OAuth grants, managed identities, instance profiles, and KMS signing permissions.

### 20.1. Long-lived access keys

- Identify account/project/subscription, principal, key ID, and permissions.
- Stop new leaks from CI, configs, logs, or PCAPs.
- Disable/revoke the old key per risk, or run an approved staged rotation when outage risk demands.
- Review cloud audits: last use, source IP/VPC endpoint, API calls, new roles/users/keys, policy edits.
- Check resource-level permissions, object reads, KMS usage, network edits, snapshots, and secret reads.
- Provision new credentials via managed secret stores—or migrate to workload identity where supported.
- Deploy to workloads, test services, and revoke the old key.
- Inspect **temporary sessions minted by the old key** per cloud provider semantics; disabling a long-lived key does not always kill active child sessions.
- Monitor privilege escalation and anomalies throughout exposure and post-remediation.

### 20.2. Temporary credentials

Temporary access keys/tokens carry expirations, session policies, and issuers. **Do not assume they are unrevocable**, nor assume disabling the parent key instantly kills all issued sessions. Cloud/STS semantics vary; apply provider-specific session invalidation, principal-policy edits, and endpoint authorization checks.

### 20.3. Cloud instance metadata and SSRF

An app vulnerable to SSRF may hit metadata endpoints or token services outside intended scope depending on provider/config. Defend via:

- Workload identity and instance metadata hardening per provider.
- Network/IMDS restrictions, hop limits, headers, and session tokens where available.
- Egress policies, URL validation, and narrow per-workload IAM scopes.
- Cloud audits of issued/used temporary credentials.
- Never fetch real metadata credentials just to "prove SSRF"; use mock tests and policy evidence.

### 20.4. KMS/private keys and permission abuse

Even when private keys are non-exportable, incidents can expose **`Sign`/`Decrypt` permissions** or caller credentials. Rotate caller credentials, tighten key policies, and audit cryptographic operations. Never assume "no exported key file" means signing capabilities weren't abused.

## 21. Kubernetes Secrets, ServiceAccounts, and container workloads

Kubernetes Secret objects store credentials, yet **a Secret is not automatically safe simply because it lives in the Kubernetes API**. RBAC, encryption at rest, etcd, auditing, node access, Pod mounts, container logs, and external secret stores all shape risk.

### 21.1. Common exposure paths

- Secret values printed during container startup or debug exceptions.
- Secrets placed in environment variables dumped via processes/debug tooling.
- Secrets mounted inside a compromised workload Pod.
- Overly permissive Kubernetes API `get`/`list` RBAC on secrets.
- Secrets committed into Helm values, Git manifests, or CI logs.
- ServiceAccount tokens copied outside Pod boundaries.
- Secrets replicated into backups or observability tools.
- Misconfigured cluster admin or external key-store policies.

### 21.2. When a Kubernetes Secret value leaks

1. Identify **Secret name/namespace/type**, owner, and consumers without reading full values unnecessarily.
2. Inventory Pods, Deployments, Jobs, ExternalSecrets, and external consumers.
3. Rotate the secret at the **source of truth** (Vault/cloud manager/provider), not only the Kubernetes copy.
4. Verify consumer refresh mechanics: environment variables typically require Pod restarts/rollouts; mounted/projected volumes follow specific update semantics.
5. Canary rollouts and check service availability.
6. Revoke the old credential at the backend/issuer and test rejection.
7. Check old Pods, running Jobs, connection pools, and cached tokens.
8. Audit RBAC for `get`/`list`/`watch` on secrets, API audit events, and service-account privileges.
9. Check logs, Kubernetes events, GitOps revisions, and telemetry pipelines for further leaks.
10. Contain malicious Pods before rotating if they would immediately read the new secret.

### 21.3. ServiceAccount tokens

Projected ServiceAccount tokens typically carry bounded audiences, expirations, and object bindings; **legacy static tokens live indefinitely**. Deleting a Pod does not revoke every token in every setup. Inspect:

- Token issuer, audience, bound object, expiration.
- API server/authenticator validation behavior.
- RBAC rights and impersonation/role-binding changes.
- Token consumers outside the cluster.
- API audits and cloud workload identity mappings.

### 21.4. Pod identity compromise differs from Secret value leaks

If an attacker can still `exec` into a Pod or read Kubernetes Secrets, rotating a secret while **leaving attacker access intact** exposes the new secret immediately. Containment must address **compromised workloads, service account permissions, node/cluster control plane, egress, and audits** before or alongside rollout.

## 22. Service mesh and workload identity

Service mesh mTLS often uses **short-lived workload certificates/SVIDs** and identity policies. Exposing a leaf key/workload token differs from exposing a **signing CA key**, yet both require assessing trust domains and reachable services.

### 22.1. Scoping

- Workload identity: namespace/service account/SPIFFE ID per platform.
- Certificate key pair, expiry, rotation mechanism, and mounted secret store.
- CA/trust domain and cross-cluster trust setups.
- mTLS `STRICT`/`PERMISSIVE` modes and authorization policies.
- Sidecar/ambient/waypoint datapath coverage.
- Which source workloads could spoof peer identity with the leaked key.
- Which server services currently trust that identity.
- Whether long-lived connections are re-authenticated.

### 22.2. Response steps

1. Stop attackers from reading further secrets/workload data.
2. Recreate/reissue compromised leaf identity and revoke/distrust the old cert/principal per mesh mechanics.
3. Confirm proxies/sidecars/waypoints received updated trust bundles and policies.
4. Test that the old client identity is denied at destinations.
5. Check whether `AuthorizationPolicy` restricts service-to-service access tightly enough.
6. Monitor TLS handshake failures, authZ denies, new connections, and route bypasses.
7. Verify cross-cluster and failover trust behavior.
8. If a CA key leaked, escalate to the CA incident process—do not just restart Pods.

**mTLS workload identity authenticates peers; it does not replace business user/tenant authorization.** An attacker holding a reachable credential can still abuse APIs allowed by mTLS if app authZ is weak.

## 23. Third-party vendors, integrators, and shared credentials

When credentials are shared with partners (VPN/IPsec, webhook signing, mTLS clients, API keys, file transfers, AAA), one-sided rotation fails.

### 23.1. Coordination workflow

1. Identify incident owners and **approved contacts** at each partner.
2. Determine who is the issuer vs consumer for each secret.
3. Send **ID/reference, scope, risk, and deadline** via authenticated channels—never send old secret values.
4. Agree on the sequence of generate/distribute/activate/disable across parties.
5. Decide on any short overlap or dual verification and its exact end time.
6. Test mTLS/API/PSK handshakes with the new secret in authorized environments.
7. Confirm the old credential is rejected at both ends.
8. Collect evidence of revoked old credentials and access audits.
9. Track contractual notification SLAs and privacy/compliance involvement if applicable.
10. Review vendor telemetry/backups/retention if the secret leaked on the partner's side.

### 23.2. Partner outage vs security regression

A new API key working while the partner still accepts the old key is an **unresolved security issue**. Conversely, blocking the old key while the new cert isn't trusted causes an **incomplete recovery outage**. Require **both positive and negative tests**.

## 24. Designing rotation by dependency and urgency

Changes may proceed in phases yet must enforce an **explicit deadline to revoke the old credential**. Never allow two keys to stay valid forever.

### 24.1. Staged rotation workflow for service credentials

~~~mermaid
sequenceDiagram
    participant IC as Incident Commander
    participant ISS as Secret Issuer
    participant APP as Application Consumers
    participant VER as Resource Verifier
    participant MON as Monitoring
    IC->>ISS: Authorize new scoped secret
    ISS-->>APP: Secure distribution via secret manager
    APP->>VER: New credential test
    VER-->>APP: New authentication accepted
    APP-->>IC: All consumers cut over
    IC->>ISS: Revoke old credential
    ISS->>VER: Old authorization disabled
    VER-->>MON: Old credential rejection evidence
    MON-->>IC: No unexpected old uses / coverage reviewed
~~~

**Use staged overlap only when risk permits and no active abuse demands immediate revocation.** If attackers are actively exploiting the secret, IC decisions prioritize containment over availability.

### 24.2. Applying by condition

| Condition | Priority decision |
|---|---|
| Confirmed malicious use of admin token | Disable/revoke immediately + isolate source/target per policy |
| Shared partner PSK on core VPN | Emergency coordinated rotation, HA/rollback, risk owner approval |
| API key with many unmapped consumers | Rapid inventory and monitored short-window staged cutover |
| Expired short-lived token, no refresh compromise | Verify verifier rejection and investigate historical usage |
| Signing CA private key compromise | High-impact PKI incident: halt issuance, distrust/reissue plan |
| SSH private key in public artifact | Revoke authorized keys across all servers + review sessions |
| Session cookie leaked in proxy logs | Invalidate sessions, stop header logging, inspect access logs |
| Compromised app/Pod still reads new secrets | Remove attacker foothold first, then rotate again |

### 24.3. Exit conditions for rotation

- New credential issued/stored with proper scope.
- All intended consumers migrated; zero apps/agents using old value.
- Old credential disabled/revoked by authority.
- Dependent old sessions/tokens handled per product semantics.
- Negative tests confirm old credential is rejected at representative verifiers.
- Positive tests confirm new credential and business workflows succeed.
- Logs/telemetry no longer emit the new secret.
- Coverage, DR/regions, failover, and monitoring accepted.
- Remaining uncertainties and unpurgeable artifacts assigned owners/plans.

## 25. Credential revocation: differences among revoke, disable, rotate, and expire

Each action carries distinct meaning:

- **Rotate:** issue/switch to a new secret or keypair; does not by itself invalidate the old credential.
- **Revoke:** issuer/authority marks a credential invalid per product mechanics.
- **Disable account/principal:** blocks or restricts an identity, potentially affecting multiple credentials.
- **Invalidate session:** terminates previously established authorization/session state.
- **Expire:** credential ages out by timestamp; often too slow in emergencies.
- **Deny policy:** blocks an identity/token/network path at an enforcement point, acting as containment when revocation lags.
- **Distrust CA/trust anchor:** removes a trusted issuer from verifiers, carrying sweeping impact.

### 25.1. Credential type and enforcement matrix

| Credential | Potentially needed actions | What to verify |
|---|---|---|
| Password | Reset + revoke SSO sessions/refresh | Downstream sessions, app passwords |
| API key | Revoke key ID + deploy new key | Provider API, caches, all consumers |
| Bearer JWT access token | Token denylist/version/policy, or wait for `exp` under risk acceptance | Stateless verifiers, clock leeway, audience |
| Refresh token | Revoke grant/family | Previously minted access tokens |
| Session cookie | Invalidate server-side session | Edge/browser/app stores, session replication |
| SSH user key | Remove authorization / revoke cert | Hosts/CA, agents, active sessions |
| Leaf TLS client certificate | New key/cert, revoke/distrust old | mTLS verifiers, trust bundles, CRL/OCSP |
| Root/intermediate signing key | PKI incident: halt issuance, new chain/distrust/reissue | Every relying party and truststore |
| IPsec PSK | Rotate at both peers | Existing security associations / reauth |
| Wi-Fi shared PSK | Update AP/client secret | Existing associations and reauth |
| RADIUS shared secret | Update on NAD and RADIUS server | Pair mapping, reauth, fallback |
| SNMP community/v3 keys | Update devices + managers | Read/write rights, monitoring health |
| Cloud IAM key | Disable/delete key, new principal/credentials | STS sessions, resource roles, provider audits |
| Kubernetes SA token | Restrict principal/RBAC, invalidate per issuer/binding | API server/cloud integrations, bound objects |
| KMS signing permission | Disable caller permission and audit Sign/Decrypt | Key stays non-exportable while API could be abused |

### 25.2. Eventual consistency and propagation

An admin action succeeding on the **control plane** takes time to propagate across verifier caches, JWKS, trust bundles, and session replicas. Therefore:

1. Record when the revocation request was accepted.
2. Check propagation bounds per product contract.
3. Test multiple nodes, regions, and edge services.
4. Watch old-token auth failures and unexpected successful uses.
5. Keep compensating controls active during the propagation window if risk is high.
6. Never label "revoked everywhere" merely because one admin API returned 200.

### 25.3. Proper negative tests

Never test a full leaked token on production from an analyst laptop. Verify using **issuer/verifier audit state, authorized test identities/keys of the same class, or automated test harnesses with secret protections and signed controls**. If testing the actual compromised credential is strictly necessary, obtain **incident approval**, use a restricted test environment, audit thoroughly, and keep the secret out of tickets/consoles.

### 25.4. Time-boxed overlap

Dual credentials avoid downtime yet prolong exposure:

- Use only with risk-owner approval.
- Set a hard overlap expiration deadline.
- Monitor every old-key use during cutover.
- Revoke immediately if unauthorized usage appears.
- Block the old credential at window close and verify.
- Never treat "dual-key forever" as rotation.

## 26. Network-layer containment: curbing abuse paths without destroying evidence

When credentials leak, **network containment** shrinks reachable attack surface while issuers revoke. Yet firewalls do not replace authentication, and containment must not trigger unnecessary outages.

### 26.1. Conditional network measures

| Measure | When useful | Risks / considerations |
|---|---|---|
| Block compromised endpoint/device at NAC/EDR | Device shows signs of compromise | Can sever forensic access or business workloads |
| Restrict VPN account/tunnel | VPN credential leaked or anomalous session | Drops legitimate remote access |
| Restrict sources to admin ports | SSH/network admin key leaked | Must preserve break-glass paths |
| Egress deny to unauthorized domains | Compromised app may exfiltrate | Avoid cutting essential DNS/telemetry |
| Isolate Pod/namespace | Workload keeps reading rotated secrets | Dependencies, orchestration, lateral movement |
| Restrict SaaS API by IP/tenant scope | Slow issuer revocation | IP allowlists alone fail via NAT/proxies |
| Temporarily disable external token endpoint | Issuer under active abuse | Breaks login/refresh for all users |
| WAF/API gateway deny principal/key ID | Token still valid on alternate backends | Must check all bypass routes |

### 26.2. Never substitute IP allowlists for user authorization

An admin-scoped token restricted to corporate IPs **can still be abused from a compromised corporate machine**, hijacked VPN session, or trusted proxy. IP allowlists are defense-in-depth, not proof of user/workload identity.

### 26.3. Block first or rotate first?

During ongoing compromise, **blocking attacker access paths and revoking** often outweigh continuity. For shared BGP/AAA keys lacking abuse signs on sensitive core links, coordinated staged rotation may fit better. Weigh severity, approved change/incident ownership, and recovery plans.

### 26.4. Multi-hop containment scope

Access chains span:

- VPN user → bastion → management API → device → cloud resource.
- Pod → service mesh → internal API → cloud IAM → object storage.
- Laptop → Wi-Fi NAC → SaaS IdP → API.

Blocking one hop fails if **alternate routes, credentials, or delegations** exist. Inspect VPC peering, PrivateLink, IPv6, `hostNetwork`, direct Internet, regional DR, and admin break-glass paths.

## 27. Detecting signs of compromised credential usage

**Hunting** must center on identities and actions, not just IPs. When tokens leak via proxy logs, attackers often route through VPNs/residential proxies matching legitimate user geographies.

### 27.1. Signals to monitor

| Signal | Typical source | Limitations |
|---|---|---|
| Logins from new devices or unfamiliar sessions | IdP/VPN | Geolocation/VPN NAT false positives |
| Token used post-revocation | Auth/resource servers | Token caching/propagation or replay attempts |
| Abnormal token grants / refresh requests | OAuth issuer | Legitimate reauth/recovery flows |
| API calls outside resource baseline | API gateway/app audits | Legitimate new jobs or role updates |
| Cloud role assumption / key creation | Cloud IAM audits | Control-plane ingestion lag |
| SSH successes to unfamiliar hosts | Bastion/OS audits | Needs source identity and authorized maintenance check |
| Failed mTLS handshakes with old cert | Proxy/mesh/PKI | Could be un-rotated app rather than attacker |
| VPN login followed by lateral access | VPN + firewall/NDR | Shared NAT, split tunnels, partial logs |
| Exfil-like outbound byte spikes | NetFlow/IPFIX/DLP | Legitimate backups/exports |
| Bursts of secret/role reads | Cloud/secret manager audits | Incident responders also read records |
| Changes in AAA/routing device configs | TACACS+, network config audits | Firmware upgrades or planned changes |
| Logs/collectors/defenses disabled | Cloud/Kubernetes audits | Policy rollouts need verified owners |

### 27.2. Constructing a timeline

~~~mermaid
flowchart TD
    T1[Credential first exposed] --> T2[Potential unauthorized read/export]
    T2 --> T3[Authentication/session events]
    T3 --> T4[Resource/API actions]
    T4 --> T5[Network flows and data transfers]
    T5 --> T6[Revocation effective]
    T6 --> T7[Post-revocation verification]
    META[UTC clock and NAT/session mappings] -.Correlate.-> T3
    META -.Correlate.-> T5
~~~

Steps may be missing or out of order if logs have gaps or usage preceded recorded exposure. Every event needs **source, timestamp reliability, principal confidence, and action**.

### 27.3. Session attribution: watch NAT and cloud intermediaries

A login from a public NAT gateway IP proves no single user; a cloud service principal can back many workloads. Join:

- IdP principal and session/credential ID.
- Device ID or client certificate identity.
- VPN tunnel assignment logs.
- Time-anchored pre/post-NAT tuples.
- Pod UID / service account / caller workload.
- Cloud trace/request IDs and resource audits.
- Region/account/tenant and API action details.

### 27.4. Never let investigations create new leaks

Answering "is this token in the logs?" requires **protected internal secret scanners, fingerprints/metadata, and authorized queries**. Pasting a full token into a SIEM search bar replicates it into query histories, logs, and tickets. Use secret-safe tooling.

## 28. Detection engineering for credential exposure and post-revocation

### 28.1. High-value detections

1. Secret scanners spotting token patterns in **outbound logs/CI artifacts** at source or ingestion with proper permissions.
2. Sensitive header-logging detectors for `Authorization`, `Cookie`, `Set-Cookie`, or signed URLs.
3. Secret manager audits: spike in read volume or unique principals vs baseline.
4. IdP alerts: new devices, suspicious consents, MFA resets, refresh-token reuse.
5. Cloud: `CreateAccessKey`, `UpdateAssumeRolePolicy`, role grants, unexpected secret reads per platform.
6. Network: SSH/VPN/AAA logins outside approved sources or baseline management segments.
7. PKI: unexpected cert issuance, key exports/signs, revocation gaps.
8. Old-credential acceptance past planned revocation cutoff.
9. Telemetry absence: audit source/exporter suddenly silent.
10. Unauthorized edits to policy, log retention, or flow exporter configs.

### 28.2. Pseudorule: old credential accepted post-cutoff

~~~yaml
# Illustrative detection intent, NOT a vendor-specific SIEM rule.
rule_id: "old-credential-accepted-after-revocation"
inputs:
  - issuer_audit
  - resource_server_auth_events
match:
  credential_reference: "key-id-or-fingerprint-not-value"
  event_result: "authentication_success"
  event_time: "after_verified_revocation_effective_time"
group_by:
  - issuer
  - credential_reference
  - resource_server
  - principal
action: "raise-high-priority-investigation"
required_context:
  - "clock_quality"
  - "verifier_cache_policy"
  - "revoke_propagation_status"
  - "event_source_trust"
privacy:
  never_index_raw_credential: true
~~~

An accepted event post-cutoff could stem from a **stale verifier**, delayed ingestion, clock skew, or key-mapping error; either way it demands action because auth still works. Never assume every hit is confirmed attacker activity.

### 28.3. Telemetry self-monitoring

If cloud audits, reverse proxy logs, or flow exports go dark mid-incident, security dashboards stay falsely "green." Track **last event time, collector received/exported/dropped metrics, ingestion lag, query completeness, and audit config edits**.

### 28.4. Alert quality

Alerts should display **non-secret credential references**, risk level, revocation state, owner, source confidence, impacted resource, timestamp, and playbook link. Keep full bearer tokens, private keys, and low-entropy password hashes out of alert bodies.

## 29. Investigating data exfiltration and real-world impact

Exposed secrets enable **data reads**, yet not every read or outbound byte equals exfiltration.

### 29.1. Three evidentiary tiers

- **Potential access:** credential holds permissions to data, remains valid, and is reachable.
- **Observed access:** provider/app audits log read, write, or download actions.
- **Confirmed unauthorized disclosure:** evidence proves an unauthorized party accessed/received data across subject, resource, timestamp, and authorization.

Incident records must preserve these distinctions to guide accurate response without overclaiming.

### 29.2. Investigative data sources

| Source | Contribution | Blind spots |
|---|---|---|
| Object storage audit | GET/LIST/PUT resource and caller | May lack body/consent context |
| Database audit | Queries/rows/export operations per config | Misses off-network traffic without mapping |
| Proxy/DLP | Upload source, bytes, classification, policy | TLS visibility and privacy limits |
| NetFlow/IPFIX/sFlow | Destination IP/port, bytes, timing | No payload contents |
| IdP/IAM logs | Principal/session/role/token usage | Shared service principals hide end-users |
| Endpoint EDR | Process/file activity per coverage | Invisible to remote SaaS server state |
| Application audit | User/tenant/business operations | App logs may lack detail or suffer tampering |
| DNS query logs | Domain associations and resolver paths | DNS queries do not prove connection success |

### 29.3. Never sum bytes across multiple observation points

One transfer crosses Pod CNI, service mesh, firewall, and WAN gateway; summing every NetFlow record multiplies apparent exfiltration volume. Use a **canonical network boundary**, NAT mappings, and app/resource audits. Encryption limits content DLP at network middleboxes.

### 29.4. Data classification and notifications

When sensitive data exposure is indicated, engage privacy/legal/compliance to evaluate **data classification, affected individuals, legal obligations, contracts, and notification requirements**. Never invent statutory timelines or thresholds without reviewing applicable jurisdictions and contracts.

## 30. Fixing leaks in logs, traces, packet captures, and monitoring

**Revoking a secret without fixing the leak source simply leaks the replacement secret into telemetry.**

### 30.1. Source-remediation workflow

1. Pinpoint **where the secret enters telemetry**: app loggers, proxies, WAFs, tracers, debug/PCAPs, CI, DNS metadata, crash dumps.
2. Update logging formats to **strip `Authorization`/Cookie/PSK/private keys/raw URL queries**—never just mask UI views.
3. Disable risky temporary debug modes under incident authority.
4. Enforce redaction/tokenization at source and ingest pipelines; never emit full secrets.
5. Audit collector queues, raw indices, replicas, backups, exports, and SaaS integrations.
6. Restrict access immediately while handling deletion, retention, and legal holds.
7. Rotate credentials **after stopping new leaks (or concurrently)** if urgency demands.
8. Test with **synthetic canary secrets**, never real credentials.
9. Verify secret-leak alerts drop to baseline and data minimization holds.
10. Document approved exceptions if a forensic tool must retain raw evidence temporarily.

### 30.2. Never log full tokens as correlation IDs

Identify tokens via **issuer-provided key IDs, session references, or keyed fingerprints inside secure pipelines**—never full tokens as labels or keys. Plain hashing of weak secrets/passwords fails against offline guessing. **Do not use the secret itself as a SQL/index key** when metadata alternatives exist.

### 30.3. Prevent log injection and query amplification

Client-controlled HTTP headers or URLs can inject newlines/JSON into structured logs; enforce escaping and bounds. Token/secret strings in analytics cause cardinality explosions and index sensitive data; bound fields, lengths, retention, and query ACLs.

### 30.4. When PCAPs were exported to a third party

- Identify partner/SaaS recipients, regional storage, access/exports, and retention.
- Request deletion/access restriction via approved security/legal channels.
- Check copies inside case attachments, notebooks, and backups.
- Rotate credentials contained in the PCAP and investigate historical misuse.
- Never claim "all copies deleted" without written confirmation from the custodian.
- Archive notices sent and third-party remediation confirmations.

## 31. Long-term prevention: secrets lifecycle and zero trust

An incident ends durably only when recurrence probability and blast radius shrink.

### 31.1. Secrets management

- Store secrets in **managed secret stores** with RBAC/IAM, encryption, auditing, and access approvals.
- Favor short-lived/dynamic credentials and automated rotation where apps support it.
- Enforce **per-service/per-environment identities**—never shared admin passwords or API keys.
- Apply least privilege, narrow scopes, audiences, and resource/tenant isolation.
- Never hardcode secrets in Git, container images, Helm values, or client bundles.
- Run CI/CD secret scanning and source-side log redaction.
- Enforce software supply-chain controls and deployment provenance.
- Maintain a credential inventory with owners, expiries, review dates, and dependencies.

### 31.2. Network architecture

- Segment Dev/Prod/Mgmt and lock down remote admin/appliance management access.
- Restrict egress to approved destinations via proxy/identity controls.
- Enforce mTLS/SSH/TLS with verified peer certificates; eliminate plaintext auth on untrusted networks.
- Pair VPN/NAC with MFA, device posture, and per-device credentials where feasible.
- Scope cloud private endpoints and IAM/resource policies tightly.
- Place audits/IDS/IPS/NDR to spot unauthorized connections and abuse without capturing arbitrary payloads.
- Independently monitor secret stores, IdPs, issuers, network configs, and collector health.
- Maintain identical identity, firewall, and rotation controls across DR/failover paths.

### 31.3. Credential lifecycle

~~~mermaid
flowchart LR
    REQ[Request approved identity/scope] --> ISS[Issue securely]
    ISS --> DIST[Distribute via secret manager]
    DIST --> USE[Use with verified transport]
    USE --> AUD[Audit and monitor]
    AUD --> ROT[Rotate on schedule/event]
    ROT --> REVOKE[Revoke old credential]
    REVOKE --> VERIFY[Verify rejection and retention]
    VERIFY --> REQ
~~~

### 31.4. Users and operations teams

- Train users **never to send passwords/tokens** to support over chat/email.
- When receiving screenshots/logs exposing tokens, lock down access and open an incident reference.
- Audit access permissions to PCAPs, access logs, and telemetry dashboards.
- Drill cross-team responses across IAM/SOC/PKI/Network/SRE with clear per-step owners.
- Trim default debug logging and exception secret dumps.
- Periodically test old-session invalidation per product.

## 32. Practical phased implementation plan

### Phase 1 — Inventory

1. Catalog credential types across network and service workflows.
2. Map storage owners, issuers, verifiers, and expected lifetimes.
3. Tag criticality, scope, trust domain, tenant, and production dependencies.
4. Scan telemetry, tickets, and build artifacts for accidental secrets.
5. Document supported revocation and session-invalidation mechanics.
6. Verify break-glass workflows and DR dependencies.

### Phase 2 — Pre-incident hardening

1. Enable redaction policies across apps, proxies, and collectors.
2. Enable audited secret-manager reads, issuer auth logs, and cloud audits.
3. Build alerts for exposure indicators and anomalous token usage.
4. Standardize non-secret key IDs/fingerprints.
5. Enforce least privilege and network segmentation.
6. Maintain synthetic test identities/secrets for drills without risking real credentials.

### Phase 3 — Incident drills

1. Use **synthetic credentials** in a lab.
2. Simulate a proxy log exposing a dummy header/token without sending real traffic externally.
3. Trigger alerts/triage and preserve redacted evidence.
4. Run approved revocation in the lab issuer.
5. Test new secret acceptance and old secret rejection.
6. Test session/revocation propagation and stale caches.
7. Monitor app SLOs, retries, and error responses.
8. Audit access permissions on SIEM/capture storage.
9. Evaluate timeline reconstruction across IdP/flow/app logs.
10. Track gaps, owners, and deadlines post-drill.

### Phase 4 — Production operations

1. Run a canary rotation on a non-critical integration.
2. Measure propagation/time-to-revoke and check failover verifiers.
3. Assign secret owners and nearing-expiry alerts.
4. Monitor old-key usage, unredacted log incidents, and permission edits.
5. Refresh runbooks whenever IdP, cloud, CA, VPN, mesh, or CNI changes.
6. Verify DR regions/clusters also reject old credentials.
7. Ensure every exception carries an owner and expiration.

## 33. Read-only practice in authorized environments

Commands below **inspect metadata/state only**—they do not revoke, start captures, dump credentials, or log in as others. Outputs like names, topology, cert subjects, or RBAC remain sensitive; share only after classification/redaction.

### 33.1. Inspecting network routes and sessions on an authorized lab host

~~~bash
# Run only on an authorized lab host/container
date -u
ip -4 route show
ip -6 route show
ss -tun
~~~

**`ss -tun`** shows sockets per user privileges; never infer session authentication from socket state. Remote addresses behind NAT require mappings to identify workloads/users. Never treat an `ESTABLISHED` socket as proof a credential remains valid.

### 33.2. Kubernetes: inspect metadata without reading values

~~~bash
# Check current principal permissions without reading Secrets
kubectl auth can-i list secrets -n payments-lab
kubectl auth can-i get secrets -n payments-lab

# Display metadata only; Secret names themselves may be sensitive
kubectl get secrets -n payments-lab \
  -o custom-columns=NAME:.metadata.name,TYPE:.type,CREATED:.metadata.creationTimestamp

# List authorized workload identities and Pod names
kubectl get serviceaccounts -n payments-lab
kubectl get pods -n payments-lab -o wide
~~~

**Never run `kubectl get secret -o yaml/json` or base64-decode** when only inventorying, as that leaks values. Namespace names are illustrative; stay inside your granted scope.

### 33.3. Inspecting a public certificate offline

~~~bash
# File must contain ONLY the public CERTIFICATE, never private keys or PKCS#12 bundles
openssl x509 -in approved-public-cert.pem \
  -noout -subject -issuer -serial -dates -ext subjectAltName
~~~

This reads metadata from an existing public certificate file. Never print private keys or passwords in terminals, and keep sensitive public certificate metadata out of open tickets unnecessarily.

### 33.4. Checking secret status without viewing values

Safe practice reads issuer dashboards by **Key ID**, active/disabled status, scope, last-used timestamp, and redacted audits. If a tool only offers an API returning raw secrets, do not call it for metadata—request a controlled status/audit endpoint from the product owner.

### 33.5. Analyzing logs with synthetic data

~~~json
{
  "timestamp_utc": "2026-11-28T08:00:00Z",
  "incident_id": "INC-example-007",
  "principal": "svc-payments-lab",
  "credential_ref": "api-key-id-lab-02",
  "secret_value_present": false,
  "source_type": "proxy-access-log",
  "resource": "invoice-api-lab",
  "auth_result": "denied",
  "reason_class": "credential_revoked",
  "policy_version": "lab-v4"
}
~~~

This is an **illustrative schema**, not a native IdP log. Every field requires provenance; `result=denied` may come from auth, firewall, or app authorization at different layers, so identify the exact decision point.

## 34. Technical acceptance criteria after recovery

Do not mark "resolved" merely because a new credential was issued. Verify:

1. **Exposure stopped:** logs/PCAPs/tickets no longer record secrets.
2. **Old credential rejected:** relevant verifiers deny it.
3. **New credential accepted:** valid users/services operate under least privilege.
4. **Sessions addressed:** sessions, refresh grants, and long-lived tunnels match policy.
5. **Privilege integrity:** no unexplained new roles, grants, or keys remain.
6. **Data impact assessed:** API/resource audits reviewed across window and gaps.
7. **Telemetry complete:** auth/network/issuer logs suffer no silent drops.
8. **Network controls effective:** Mgmt/Prod/egress access enforces least privilege.
9. **DR parity:** standby/regional trust stores and identity policies are synced.
10. **Evidence protected:** raw artifacts restricted with clear retention/review.
11. **Business availability:** SLOs, error rates, retry storms, and VPN/session health are stable.
12. **Post-incident monitoring:** suspicious reuse/replay alerts active.
13. **Third-party confirmation:** partners confirmed revocation/cutover where they verify.
14. **Outstanding uncertainties:** owned and planned, never hidden.

### 34.1. Strong closure evidence

An acceptance report includes:

- Key IDs / cert serials / references (no secret values).
- Issuer revocation status and timestamps.
- Verifier policy/config versions.
- Test case IDs with positive/negative evidence.
- Affected system/client counts and rollback status.
- Capture/log data classifications and storage scope.
- Incident commander closure sign-off.
- Follow-up tickets for systemic gaps.

### 34.2. Insufficient evidence

- "Password reset": session state remains unknown.
- "Certificate swapped": old cert rejection unverified.
- "No weird logins seen": logs could be missing or attacker used corporate networks.
- "Firewall blocked external IPs": token could work inside trusted networks.
- "Deleted the log line": raw copies may persist.
- "All clients are online": a legacy batch client may still hold the old key.
- "Cloud key inactive": temporary sessions or secondary keys may still live.

**Verify revocation effectiveness, not merely that an admin action ran.**

## 35. Test matrix for exposed-credential incident response

All cases below are **test plans**, not executed results. Use **lab identities, synthetic secrets, and authorized assets**—never expose real production secrets to test alerts. Cases touching routing/VPN/AAA/CAs belong in a **lab or approved change window** to protect production availability.

Every test must record: **ID, owner, environment, secret type/reference (no value), issuer/verifier, source/scope, policy version, expected result, actual result, UTC timestamp, PASS/FAIL/BLOCKED/NOT_RUN status, redacted evidence, and rollback**.

| ID | Scenario | Expected | Evidence |
|---|---|---|---|
| C01 | Only public TLS cert seen in PCAP | Not flagged as private-key leak | Certificate/public-key metadata |
| C02 | Synthetic bearer token logged in HTTP lab log | Exposure detected and incident opened | Redacted alert + log rule |
| C03 | TLS capture without decryption | Never claims `Authorization` visibility | PCAP/TLS details |
| C04 | Reverse proxy debug logs raw Cookie header | Log pipeline fixed at source | Before/after synthetic test |
| C05 | Secret lands in SIEM index and backups | Copy/retention inventory built | Data lineage/audit |
| C06 | Log dashboard RBAC overly broad | Access exposure caught and tightened | ACL diff + access logs |
| C07 | Read-only token exposed | Blast radius matches exact scopes/resources | Issuer resource scope |
| C08 | Active admin credential with suspected abuse | Containment/revocation prioritized | IC decision + issuer audit |
| C09 | Service API key needs staged rotation | New works before old revoked per risk decision | Provider + app metrics |
| C10 | Old key still accepted in one region | Fails; stale verifier remediated | Per-region negative checks |
| C11 | Password reset yet session cookie survives | Independent session invalidation verified | IdP/app session audits |
| C12 | Refresh token family suspected exposed | Entire family/grant handled | Issuer revoke result |
| C13 | Stateless JWT remains valid post-admin-revoke | Compensating control or risk plan active | Verifier decision |
| C14 | Token has mismatched resource audience | Resource server rejects it | API auth logs |
| C15 | Sender-constrained token without proof key | Bare-token holder denied access | Lab token binding test |
| C16 | Multi-node session logout | All session stores cleared | Multi-node audit |
| C17 | Webhook HMAC secret rotated | New signatures pass; old rejected | Signed test events |
| C18 | SSH user private key exposed | Old login right stripped across all hosts | Bastion/authorized_keys audit |
| C19 | SSH host private key exposed | Host trust / `known_hosts` remediation plan | Client trust test |
| C20 | SSH user-CA signing key exposed | Escalates as CA trust incident, not single user | PKI rollout evidence |
| C21 | Leaf TLS server key exposed | New key/cert works; old chain handled cleanly | TLS verifiers/PKI audit |
| C22 | One client still trusts revoked cert | CRL/OCSP/trust limits caught | Client behavior test |
| C23 | Simulated intermediate CA private key leak | Owned PKI emergency rollout workflow | CA recovery tabletop |
| C24 | mTLS client key exposed | Old client cert/identity denied | Destination auth decisions |
| C25 | Non-exportable KMS key with leaked caller perm | Unauthorized sign/decrypt API blocked | KMS IAM/audit |
| C26 | Dual-site IPsec PSK rotation | Old auth rejected; new tunnel stable | IKE/tunnel logs |
| C27 | WireGuard peer key rotation | Peer mapping updated; old key purged | Peer config/handshake audit |
| C28 | VPN user reset while tunnel survives | Active tunnel/session handled per policy | VPN session state |
| C29 | Lab Wi-Fi shared PSK rotation | Old PSK denied; managed clients stay up | WLAN controller logs |
| C30 | EAP-TLS device cert revoked | Unauthorized device loses NAC access | RADIUS/NAC logs |
| C31 | Two-ended RADIUS shared secret update | Auth stable; old secret retired | RADIUS/NAD logs |
| C32 | TACACS+ device-to-server secret rotated | Admin audit continuous; access intact | AAA config and tests |
| C33 | SNMPv2c write community exposed | Community revoked; manager updated | SNMP ACL/config audit |
| C34 | SNMPv3 authPriv key rotation | Manager keeps polling; old key disabled | Read-only SNMP status |
| C35 | BGP routing auth key rollover | Adjacency stable; old key removed | BGP neighbor health |
| C36 | Break-glass password rotation | New emergency login tested; old removed | Approved break-glass record |
| C37 | Cloud long-lived key revoked | Key disabled; zero unexpected usage | Cloud IAM audit |
| C38 | Temporary STS sessions post-key-disable | No blind revocation claim; controlled per provider | Temporary session test |
| C39 | Compromised principal read multiple secrets | Downstream credential blast radius mapped | Secret manager audit |
| C40 | Kubernetes Secret env var updated | Pods pick up new value via approved rollout | Deployment/test events |
| C41 | Projected SA token vs legacy token | Expiry/audience/binding checked properly | API server auth logs |
| C42 | Mesh certs rotated across two clusters | Trust/policy parity; old identity denied | mTLS/authz metrics |
| C43 | Cloud private endpoint still admits old principal | Resource IAM fixed, not just Internet firewall | Endpoint audit |
| C44 | Proxy egress blocks unauthorized use | IP policy never mistaken for token revocation | Proxy + issuer logs |
| C45 | Synthetic bulk export to approved domain | DLP/app audits support accurate review | Test data classification |
| C46 | Secret scanner catches synthetic log sample | Alerts without printing raw token | Scanner synthetic run |
| C47 | Proxy/header redaction deployed | New logs contain zero tokens | Lab synthetic ingestion |
| C48 | Old SIEM copies persist in backups | Access controls and retention/legal plan set | Artifact inventory |
| C49 | Collector disabled mid-incident | Telemetry absence alert fires | Collector liveness metrics |
| C50 | UTC clock skew across VPN, IdP, firewall | Timeline records uncertainty/normalizes | Clock sync diagnostics |
| C51 | DR region standby verifier stale | Negative tests during failover catch it | DR acceptance evidence |
| C52 | Partner vendor revocation delayed | Owner/ETA/compensating controls active | Partner acknowledgement |
| C53 | RBAC lets readers view full PCAPs | Least privilege and query audit enforced | Storage ACL review |
| C54 | One NAT IP shared across principals | No false single-actor attribution | Session + NAT mapping |
| C55 | Rotation triggers 401 spike for valid clients | Rollback/consumer inventory ready | App SLO, access logs |
| C56 | Incident closure request | Closes only when old denied, new works, logs safe | Closure checklist + IC approval |

### 35.1. Why both positive and negative tests?

- **Positive test:** new credentials and legitimate business flows work.
- **Negative test:** old credentials and unauthorized identities are rejected.
- **Authorization test:** out-of-scope resources/tenants stay inaccessible.
- **Security pipeline test:** logs/traces/DLP no longer capture the new secret.
- **Availability test:** HA, VPN, AAA, routing, and app SLOs stay healthy.
- **Audit test:** issuer/verifier/network logs supply complete UTC-stamped proof.

A service returning 200 after a key swap **does not prove the old key was revoked**. An old-key 401 at one gateway **does not prove all sibling verifiers reject it**.

### 35.2. Actions forbidden on production without explicit approval

- Intentionally leaking a real token to a partner.
- Testing login with a leaked admin credential from an out-of-scope host.
- Disabling all VPN/AAA/PKI signing infrastructure.
- Exploiting SSRF to fetch real cloud metadata credentials.
- Sharing raw PCAPs or private keys externally to "ask for verification."
- Launching network scans or DDoS floods to test containment.

**Without safe lab conditions, mark `NOT_RUN` or `BLOCKED`—never fabricate `PASS`.**

## 36. Eighteen analytical scenarios and guided answers

### Scenario A — Password inside internal HTTP Basic Auth

A legacy admin portal uses HTTP Basic over an internal VLAN. An authorized PCAP captures plaintext username/password.

**Analysis:** this is plaintext exposure along the packet path, not proof an attacker stole it. Stop plaintext auth or migrate to validated HTTPS, reset the password, revoke related sessions, audit sensor/PCAP viewers, and restrict management network access.

### Scenario B — Token in reverse proxy debug logs

An ingress proxy logs `Authorization: Bearer` into raw access logs after debug was enabled. SIEM forwards logs to a third party.

**Analysis:** fix logging at source, lock down raw indices/exports, evaluate third-party access, rotate the token, and invalidate related sessions. Masking the dashboard UI alone is insufficient.

### Scenario C — Public certificate seen, private-key leak reported

An analyst sees a TLS certificate chain in a PCAP and reports the server private key was stolen.

**Analysis:** public certificates are meant for public distribution. Private keys do not traverse standard TLS handshakes; look for key-file, config, memory, or API permission compromise before claiming a key leak.

### Scenario D — Password changed yet web session stays live

A user's password leaks; IdP resets it successfully, yet old application session cookies remain accepted.

**Analysis:** password and session lifecycles are often independent. Invalidate server-side session stores, refresh tokens, and remembered devices, and inspect sign-in history.

### Scenario E — JWT access token stays valid post-revocation

A resource server verifies JWS signatures locally and checks `exp` without calling IdP introspection.

**Analysis:** tokens remain usable until `exp` unless verifiers enforce denylists/token versions/policies. Apply compensating controls and verify propagation rather than assuming admin revocation kills stateless JWTs immediately.

### Scenario F — Refresh token saved inside trace attributes

A tracing SDK logs refresh tokens into spans; source logs were scrubbed, yet the tracing backend retains copies.

**Analysis:** revoke the refresh token family/grant, inspect issued access tokens, lock down trace storage, purge replicas/retention per policy, and test that the SDK no longer emits secrets.

### Scenario G — Old API key still used by a batch worker

Main pods switched to the new key, yet a nightly cron job still uses the old key.

**Analysis:** inventories must include batch/CI/scheduled jobs. If exposure risk is high, do not leave the old key alive for days waiting on a cron job; execute an owned canary/emergency cutover.

### Scenario H — SSH private key in a build artifact

A CI artifact embeds a private key granting SSH access to multiple application servers.

**Analysis:** remove authorized public keys across all targets, rotate the key pair, audit artifact downloads and bastion/`sudo` logs, and check agent forwarding and downstream credentials. Deleting the build artifact does not revoke the key.

### Scenario I — VPN PSK shared across multiple sites

A VPN config is accidentally exposed in a ticket. Its IPsec PSK is shared by four peers.

**Analysis:** coordinate rotation at both ends across peers, accounting for sessions/rekeys/HA and network reachability. Avoid breaking core WAN without approved changes, yet do not postpone indefinitely.

### Scenario J — RADIUS shared secret mistaken for a user password

NAC logs expose the shared secret between switch and RADIUS server; support resets end-user passwords.

**Analysis:** this is a device-to-AAA protocol shared secret; rotate it on both NADs and RADIUS servers and review AAA trust rather than resetting only user passwords.

### Scenario K — Wi-Fi PSK changed yet old devices remain connected

APs adopt the new PSK while several clients stay associated during cutover.

**Analysis:** check active associations, reauth timers, controller disconnect tools, and policies. Test that the old PSK fails new authentications rather than merely checking the SSID is up.

### Scenario L — Cloud key deleted yet STS sessions persist

An owner deletes a long-lived access key, yet audits show temporary credentials minted earlier still calling APIs.

**Analysis:** session lifecycles depend on the cloud provider. Audit issuer/resource policies, session durations, and provider session-invalidation controls—never assume "parent key deleted = all child sessions dead."

### Scenario M — Kubernetes Secret updated yet Pods keep old value

Secret manager updated the key; containers reading it via environment variables haven't restarted and fail with 401.

**Analysis:** env vars do not live-reload inside running processes. Execute an approved Pod/consumer rollout, verify old-key revocation, and fix GitOps/ExternalSecrets sync if needed.

### Scenario N — Mesh certs rotated yet DR cluster trusts old CA

Primary region uses the new CA/trust bundle; DR cluster lags behind, still accepting old client identities.

**Analysis:** audit trust bundles/CA issuers in every region, xDS/SDS propagation, mTLS authZ, and negative tests. Never downgrade mTLS `STRICT` to mask trust errors.

### Scenario O — Expired leaf cert over-reported as "compromise"

Monitoring flags an expired server cert (`NotAfter` passed) with zero signs of private-key exposure.

**Analysis:** this is a **certificate expiration outage** or misconfiguration, distinct from **private-key disclosure**. Renew/redeploy and verify, without falsely declaring key compromise.

### Scenario P — SaaS upload to approved domain suspected of exfil

A workload uses an exposed API key to upload large volumes to an allowlisted cloud storage domain.

**Analysis:** flow bytes are a signal, not payload/classification proof. Inspect resource IAM, object reads, app audits, DLP, and identity logs; allowlisted domains do not prove legitimate intent.

### Scenario Q — SIEM shows zero suspicious logins post-incident

Cloud audit ingestion stopped 45 minutes before first exposure, leaving the dashboard reading "no suspicious activity."

**Analysis:** missing telemetry is not absence of attack. Document the audit gap, rely on independent sources, contain proportionally to privilege/risk, and restore monitoring.

### Scenario R — Replacement credential immediately leaks again

A developer swaps the API key, yet the reverse proxy still logs full `Authorization` headers to a shared dashboard.

**Analysis:** the root leak mechanism stayed open. Stop source log emission, restrict stored copies, rotate again post-fix, test with a synthetic secret, and add regression checks.

## 37. Symptom-based troubleshooting

### 37.1. Old API key revoked yet one verifier returns 200

**Possibilities:** stale cache/region lag, duplicate issuers, request actually used another credential, auth fallback, proxy caching, or test hit a different route.

**Check:** issuer/key ID, verifier logs, actual auth decision, policy version, UTC propagation window, and request identity. Never conclude "provider failed to revoke" from HTTP 200 on a public endpoint.

### 37.2. New key deployed yet app repeatedly gets 401

**Possibilities:** Pod hasn't reloaded, secret-manager version mismatch, wrong token audience/scope, clock skew, different provider endpoint, or secondary region still using old key.

**Check:** deployment revision, issuer status, secret reference/version (no values), app auth error codes, rollout map, and retries.

### 37.3. VPN tunnel down after PSK rotation

**Possibilities:** IKE peer missed key update, mismatched ID/profile, lifetimes/rekey, NAT-T, routes/traffic selectors, or stale HA peer.

**Check:** secret-free VPN debug metadata, tunnel status, peer config versions, route health. Execute rollback/roll-forward per change plan—never open unauthenticated VPN.

### 37.4. SNMP monitoring goes silent after secret change

**Possibilities:** manager still using old community/key, SNMPv3 `authPriv` profile mismatch, source ACLs, engine ID/session cache, or device policy.

**Check:** per-manager agent status and authorized read-only tests without logging new keys.

### 37.5. TLS handshake failures after certificate replacement

**Possibilities:** missing trust CA, SAN mismatch, broken intermediate chain, cert not yet valid (`NotBefore`), mTLS peer identity drift, client pinning, or clock skew.

**Check:** public cert metadata, chain, client truststores, SNI, mTLS authZ, and service proxy logs. Never bypass TLS verification as a default fix.

### 37.6. Cloud API activity continues after IAM key disabled

**Possibilities:** temporary sessions, role assumption, alternate keys, workload identities, or delayed audit ingestion.

**Check:** credential ID/session principal, `eventTime` vs `ingestionTime`, resource account, STS scopes, and provider session controls.

### 37.7. Kubernetes Secret deleted yet workload still has access

**Possibilities:** app cached value in memory, env var still inside running process, mounted volume data, live sessions/refresh tokens, or backend key unrevoked.

**Check:** backend issuer status, Pod rollout state, and session lifecycles—deleting a Secret object never revokes remote credentials.

### 37.8. Logs redacted yet scanner still finds the token

**Possibilities:** old raw indices/backups, queued collector buffers, separate tracing pipeline, third-party replicas, or another app log source.

**Check:** data lineage, source vs processed event times, policy versions, and retention/access controls. Never wipe forensic data chaotically.

### 37.9. No auth audit logs around suspected exposure time

**Possibilities:** telemetry disabled, export lag, out-of-scope region/source, logger sampling, expired retention, or attacker log tampering.

**Check:** collector self-metrics, independent audit sources, clock sync, service behavior, and earliest surviving logs. Mark uncertainty explicitly.

### 37.10. IdP flags login from unusual geography

**Possibilities:** compromised session, VPN exit node, proxy/NAT, mobile roaming, or bad IP geolocation.

**Check:** device/session binding, MFA, account behavior, IP/ASN confidence, and resource actions rather than geo alone.

### 37.11. Data transfers spike after rotation

**Possibilities:** legitimate recovery/backfill, queued retries, partner resync, or active exfiltration.

**Check:** resource audits, data classification, business changes, network boundaries, DLP, and source identity. Never equate throughput alone with confirmed exfiltration.

### 37.12. Partner claims old PSK rotated yet traffic passes

**Possibilities:** old IPsec SA hasn't rekeyed, another peer, cert-based/alternate tunnel, or standby unit missed update.

**Check:** IKE/SA lifecycle, peer config status, authorized lab/change negative test, and HA paths.

### 37.13. Old SSH key removed yet session stays active

**Possibilities:** SSH session authenticated prior to removal, session multiplexing (`ControlMaster`), agent forwarding, or alternate identity.

**Check:** bastion/host session audits, session termination policies, `authorized_keys`/SSH CA updates, and account permissions.

### 37.14. DR region accepts the old token

**Possibilities:** replication lag, verifier config drift, cached JWKS/trust bundles, or region-specific issuers.

**Check:** per-region issuer/verifier policies, independent deny tests, and failover paths. Never claim "globally revoked" based solely on the primary region.

## 38. Runbook: responding to network-exposed credentials

### Phase A — Declare, classify, and preserve evidence

1. Log incident ID, UTC time, reporter, scope, and nature of indicator.
2. Confirm whether material is actually sensitive or just a public certificate/fingerprint.
3. Classify credentials, issuers, owners, identities, permissions, and affected systems.
4. Establish first/last exposure and locate all artifact/collector/storage copies.
5. Store raw evidence in an approved encrypted vault; keep secrets out of channels/tickets.
6. Check telemetry completeness, capture drops, and auth-log ingestion lag.
7. Set severity based on validity, privilege, reachability, data class, and usage evidence.
8. Engage IC and IAM/PKI/Network/SRE/Cloud/Legal teams as needed.

### Phase B — Stop ongoing exposure and contain

1. Stop log/capture/header exports emitting new secrets without destroying evidence.
2. Restrict artifact access, SIEM query/export permissions, and third-party access.
3. Disable compromised principals or revoke keys/sessions immediately if risk is urgent.
4. Use network segmentation/NAC/VPN/firewalls to block abuse paths where appropriate.
5. Check whether attacker footholds can read replacement secrets; remediate compromised devices/Pods.
6. Preserve break-glass/DR paths with owners/approvals—never open default Internet egress.
7. Record exact actions, approvers, effective times, and uncertainties.

### Phase C — Rotate, revoke, and verify

1. Confirm issuer/verifier mechanics per credential type.
2. For service keys with consumers, provision/deploy scoped replacements if overlap is acceptable.
3. For confirmed malicious use, prioritize immediate revocation/disabling and controlled recovery.
4. Invalidate refresh/session grants or token families as needed.
5. For PKI, reissue/revoke/distrust certificates/chains within exact scope.
6. For VPN/AAA/routing keys, coordinate peers and verify session/route health.
7. For cloud/K8s, inspect temporary sessions, running Pods, stale env values, and alternate keys.
8. Verify new credentials on approved services.
9. Run negative tests against representative verifiers/regions for old credentials.
10. Monitor old-key attempts, unauthorized actions, SLOs, and telemetry health.

### Phase D — Investigate historical impact

1. Build timeline: exposure → access → token issuance → API actions → revocation.
2. Correlate IdP/auth, cloud IAM, resource/app audits, EDR, VPN/NAC, firewalls, and NetFlow/IPFIX.
3. Use timestamps + identity/session/NAT/Pod mappings—never attribute actors by shared IP.
4. Check credential chaining, role escalations, newly minted keys, and downstream secret reads.
5. Separate potential, observed, and confirmed unauthorized data access.
6. Document affected data classes/resources, audit gaps, and confidence.
7. Notify partners/privacy/legal per applicable policies and obligations.
8. If additional dependent credentials were exposed, expand containment/rotation.

### Phase E — Recovery and closure

1. Verify business functions and user/API/VPN/mTLS/AAA routes are restored.
2. Verify old credentials are rejected across all known verifiers and DR paths.
3. Confirm no new secrets appear in logs, traces, tickets, or PCAP pipelines.
4. Confirm least privilege and network segmentation remain intact.
5. Confirm telemetry completeness and active replay-attempt alerts.
6. Enforce access/retention/deletion plans on raw evidence copies.
7. Complete incident report with outcomes, evidence, limitations, and follow-ups.
8. IC approves closure once known gaps have owners and deadlines.

## 39. Common pitfalls

1. **Treating a public TLS certificate in PCAP as a private-key leak.** Different material entirely.
2. **Assuming zero observed misuse means safe.** Audits may have gaps.
3. **Treating a secret in logs as confirmed exfiltration.** Requires access evidence.
4. **Pasting real tokens into SIEM searches/chats.** Creates fresh copies.
5. **Writing secrets into incident tickets.** Widens exposure audience.
6. **Turning off all logging without saving evidence.** Blinds investigation.
7. **Deleting tokens only in dashboard UIs.** Raw indices/backups still retain them.
8. **Rotating without revoking old keys.** Both credentials remain valid.
9. **Revoking without fixing the leak source.** New keys will leak right away.
10. **Resetting passwords and assuming all sessions logged out.** Explicit session invalidation is needed.
11. **Revoking refresh tokens and assuming JWT access tokens die instantly.** Verifier semantics differ.
12. **Thinking signed JWTs are encrypted.** JWS claims are readable.
13. **Using OIDC ID tokens as API bearer tokens.** Wrong audience and purpose.
14. **Ignoring token binding during risk triage.** DPoP/mTLS add proof constraints.
15. **Relying on token expiry for public admin secrets.** Risk may be immediate.
16. **Distrusting a root CA in production without a rollout plan.** Causes sweeping outages.
17. **Replacing a leaf cert while keeping the compromised private key.** Key remains exposed.
18. **Revoking a cert without checking if clients verify revocation.** Always test.
19. **Assuming TLS handshakes transmit private keys.** Normally they never do.
20. **Assuming non-exportable HSM keys cannot be abused.** Signing API callers can be compromised.
21. **Assuming disabling a cloud key kills all temporary sessions.** Check provider specifics.
22. **Deleting only the Kubernetes Secret object.** Workloads/backends still retain values.
23. **Forgetting to restart Pods reading env vars after secret updates.** Apps keep old values.
24. **Rotating secrets while attackers keep Pod access.** New secrets get stolen immediately.
25. **Assuming ServiceAccount tokens are always short-lived.** Legacy static setups exist.
26. **Changing VPN passwords while leaving active tunnels up.** Sessions can persist.
27. **Changing PSKs on one side without peer coordination.** Brings VPN down.
28. **Treating WireGuard keys like X.509 certificates.** Revocation mechanics differ.
29. **Rotating RADIUS shared secrets without updating NADs.** Breaks network auth.
30. **Confusing SNMP read communities with write communities.** Blast radii differ.
31. **Skipping SNMPv3 `authPriv` in security designs.** Auth and encryption levels matter.
32. **Swapping routing auth keys without HA/key-chain plans.** Causes BGP/OSPF flaps.
33. **Deleting the only break-glass account before testing its replacement.** Loses recovery access.
34. **Substituting IP allowlists for credential revocation.** Trusted IPs/networks can be abused.
35. **Treating one gateway 401 as global revocation proof.** Alternate verifiers exist.
36. **Skipping DR regions/standbys in testing.** Old keys often linger there.
37. **Missing batch jobs/legacy integrations in inventory.** Old credentials stay in use.
38. **Leaving old/new key overlap unbounded.** Extends exposure window.
39. **Failing to trace downstream delegated credentials.** Derived privileges survive.
40. **Treating public IPs as end-user identities.** NAT/VPN/shared proxies mask users.
41. **Equating NetFlow volume with confirmed exfiltration.** Lacks payload/resource proof.
42. **Treating DNS queries to unfamiliar domains as confirmed credential abuse.** Needs correlation.
43. **Ignoring collector/IdP audit outages.** False green dashboards.
44. **Ignoring clock skew and log ingestion lag.** Skewed timelines.
45. **Failing to restrict PCAP/SIEM query access.** Expands internal exposure.
46. **Using plain hashes of weak passwords as public fingerprints.** Vulnerable to offline cracking.
47. **Relying on post-ingest UI redaction.** Raw copies persist.
48. **Failing to separate observed access from potential access.** Overstates impact.
49. **Having no key owner or `review_due`.** Zero accountability.
50. **Using real secrets in tabletop drills.** Causes real incidents unnecessarily.
51. **Closing incidents as soon as the app recovers.** Old-key rejection still unverified.
52. **Skipping data-classification/legal reviews when PCAPs left the org.** Misses compliance duties.
53. **Assuming credential issuer and resource verifier share one state.** Caches and replicas diverge.
54. **Overlooking egress/management reachability.** Underestimates blast radius.
55. **Rotating network-wide CAs/AAA without a plan.** Uncontrolled outages.

## 40. Checklist for handling exposed credentials on the network

- [ ] Incident Commander, owner, incident ID, and scope established.
- [ ] Credential type identified and distinguished from public certs/fingerprints.
- [ ] Only secret references—never raw values—stored in tickets/chats.
- [ ] Accurate first/last known exposure UTC times and audit limits documented.
- [ ] Exposure classified: captured / stored / viewed / downloaded / used / confirmed.
- [ ] Privileges, audience, tenant, environment, expiry, and reachability mapped.
- [ ] Issuers, verifiers, revocation mechanics, and propagation lags identified.
- [ ] Source consumer apps, agents, scheduled jobs, and partners inventoried.
- [ ] Raw PCAP/log/tracing/SIEM/backup/third-party copies inventoried.
- [ ] Original evidence protected with chain of custody.
- [ ] Leak sources via headers/URLs/debug/captures stopped.
- [ ] Data-minimization/redaction regression tests passed using synthetic secrets.
- [ ] Incident-approved access controls enforced on raw artifacts.
- [ ] User password resets checked alongside active sessions/refresh grants.
- [ ] JWT access vs opaque vs ID token behaviors verified.
- [ ] Session invalidation checked across multiple resource servers/regions.
- [ ] Resource/tenant/IAM permissions checked beyond network controls.
- [ ] If SSH keys leaked, authorized usage revoked across all approved hosts.
- [ ] If SSH CA/PKI keys leaked, high-impact CA incident workflow engaged.
- [ ] If leaf cert/key leaked, new key issued and old cert handled.
- [ ] CRL/OCSP/truststore validation limits assessed.
- [ ] If VPN PSK leaked, both peers/HA sites rotated together.
- [ ] If WireGuard peer key leaked, mappings updated and old peer revoked.
- [ ] If Wi-Fi shared PSK leaked, APs and client enrollments updated.
- [ ] If EAP-TLS cert leaked, exact device identity revoked/reissued.
- [ ] If RADIUS/TACACS+ secret leaked, device/server peers updated.
- [ ] If SNMP community/key leaked, managers/devices updated and permissions tightened.
- [ ] If routing auth keys leaked, hitless rollover and route monitoring executed.
- [ ] Break-glass recovery path maintained and tested per authority.
- [ ] If cloud key leaked, temporary STS sessions and delegated rights checked.
- [ ] If KMS signing permission leaked, cryptographic operations audited.
- [ ] If Kubernetes Secret leaked, source of truth and Pod consumption handled.
- [ ] If ServiceAccount token leaked, issuer/audience/expiry/binding verified.
- [ ] If service mesh identity leaked, mTLS trust/AuthorizationPolicy and DR verified.
- [ ] Third-party verifiers confirmed revocation/cutover.
- [ ] Immediate revocation vs risk-owned staged cutover explicitly decided.
- [ ] Old-key overlap bound by clear deadline and monitoring.
- [ ] No lingering attacker foothold able to read replacement credentials.
- [ ] Positive test confirms new credential works.
- [ ] Negative test confirms old credential rejected via approved test workflow.
- [ ] Unauthorized resource/tenant access tested and still denied.
- [ ] Active sessions, refresh grants, and long-lived connections checked.
- [ ] All regions, clusters, and standby verifiers checked—not just primary.
- [ ] Network segmentation, VPN/NAC, and egress restrictions remain effective.
- [ ] Service/VPN/AAA/route SLOs checked post-change.
- [ ] Alerts active for old-credential reuse and suspicious resource reads.
- [ ] Telemetry exporters/collectors/audit logs have full coverage, freshness, and integrity.
- [ ] Checked for unusual key creation, role edits, secret reads, and data transfers.
- [ ] Data impact classified as potential/observed/confirmed with evidence.
- [ ] Privacy/legal/compliance review conducted if sensitive data involved.
- [ ] Plans set for raw evidence retention/deletion/legal holds and third-party copies.
- [ ] Post-incident report, root cause, owners, deadlines, and regression tests completed.
- [ ] Incident closed only after IC reviews all unresolved gaps.

## 41. Quick glossary

| Term | Explanation |
|---|---|
| **Credential** | Material authenticating/representing an identity, such as a secret or key |
| **Secret** | Information requiring protection from unauthorized access |
| **Bearer token** | Token usable by anyone possessing it if accepted by verifiers |
| **OAuth access token** | Token authorizing resource API calls per scope/audience |
| **Refresh token** | Token requesting new access tokens under a grant/session |
| **JWT/JWS** | JSON Web Token / JSON Web Signature format; not encrypted by default |
| **Session cookie** | Cookie carrying a session ID/data per application design |
| **DPoP / sender-constrained** | Mechanism binding a token to proof of private-key possession |
| **API key** | Credential authenticating an app/integration per issuer |
| **Private/public key** | Secret private key vs shareable public key for signing/encryption |
| **X.509 certificate** | Certificate binding an identity/public key via an issuer's digital signature |
| **Leaf / intermediate / root CA** | End-entity cert, intermediate CA, and top-level trust anchor |
| **Revocation** | Invalidating a credential per issuer/verifier policy |
| **Rotation** | Issuing and cutting over to a replacement credential |
| **Session invalidation** | Terminating an already-authenticated session state |
| **Propagation delay** | Lag between control-plane revocation and all verifiers enforcing it |
| **mTLS** | Mutual TLS authenticating both peers with certificates/keys |
| **SVID / SPIFFE** | Workload identity document and standard identifier in SPIFFE systems |
| **PSK** | Pre-shared Key used in VPNs, Wi-Fi, or other protocols |
| **IKE/IPsec** | Key exchange and network-layer VPN security suite |
| **WireGuard peer key** | Key material authenticating peers in WireGuard |
| **NAC / 802.1X** | Network Access Control / port-based authentication |
| **RADIUS/TACACS+** | AAA protocols between network devices and servers |
| **SNMP community/authPriv** | Legacy shared string vs SNMPv3 authenticated/encrypted modes |
| **BGP TCP-MD5/TCP-AO** | Mechanisms protecting BGP TCP routing sessions |
| **Cloud IAM / STS** | Identity/permissions and temporary credential issuance service |
| **ServiceAccount** | Identity for workloads/Kubernetes API access |
| **Secret Manager / KMS/HSM** | Secret store, cryptographic key management, and hardware-backed protection |
| **Blast radius** | Scope of privileges/assets potentially impacted |
| **Containment** | Limiting abuse paths before or alongside remediation |
| **Chain of custody** | Audit trail of who collected, handled, and accessed evidence |
| **DLP** | Data Loss Prevention |
| **NDR/IDS/IPS** | Network detection, intrusion detection/prevention |
| **Canary rollout** | Partial rollout measuring impact before wider expansion |
| **Positive/negative test** | Verifying permitted flows work and old/unauthorized flows fail |
| **RBAC/ABAC** | Role-Based / Attribute-Based Access Control |
| **IdP** | Identity Provider |
| **Rekey** | Refreshing cryptographic key/session material per protocol |

## 42. Summary

**Exposed credentials on the network** are more than a token or password glimpsed in a PCAP. The incident spans **where the credential was logged, who could access it, where it remains valid, which privileges can be abused, and what downstream sessions or delegated credentials stem from it**. Effective response ties **evidence, privileges, issuers/verifiers, network trust boundaries, and application availability** into a single coordinated plan.

The right methodology is to **stop ongoing leaks, preserve access-controlled evidence, revoke or rotate tailored to credential type, terminate required sessions, investigate historical usage, and prove old credentials are actually rejected**. Passwords differ from JWTs, refresh tokens differ from session cookies, SSH user keys differ from CA signing keys, VPN PSKs differ from mTLS certificates, and long-lived cloud keys differ from temporary STS sessions—no single "reset secret" works for all.

Within **SECURITY_NETWORK_SECURITY**, strong incident response combines **network segmentation, firewall/egress controls, VPN/NAC, DNS/NetFlow, IDS/IPS, cloud/Kubernetes/IAM, PKI, observability, and DLP** to contain abuse and verify recovery. **Close the incident only when evidence proves old credentials are rejected across verified scope, replacements work safely, leak sources are fixed, telemetry is intact, and remaining risks have owners.**
