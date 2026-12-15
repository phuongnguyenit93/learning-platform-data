# Encryption in Transit

## 1. On Which Transmission Paths Must Data Be Protected?

Encryption in transit is protecting data during transmission between components using an appropriate cryptographic mechanism. The goal is not merely to make a packet hard to read, but also to protect integrity and authenticate peers according to the chosen protocol model.

A learning platform may use HTTPS for its login page while still sending credentials from the backend to a notification service over an unprotected connection. A system might also encrypt the hop from the browser to the edge, then forward data in plaintext from the edge to the application. Saying "the website already has HTTPS" does not sufficiently describe the scope of data being protected.

In security requirements design, one must trace from assets and data flows to each concrete connection: who sends, who receives, across which boundary, over which protocol, who verifies the peer, and how the system behaves when a secure connection cannot be established.

After this lesson, learners can:

- Distinguish transport encryption from encoding, hashing, encryption at rest, and application-layer end-to-end encryption.
- Inventory data hops and identify where protection terminates on each channel.
- Specify protocol profiles, identities, trust sources, and policies against unintended downgrades.
- Identify risks of TLS termination, internal connections, background jobs, and auxiliary paths.
- Build acceptance evidence for security, recoverability, and change operations.

## 2. Protection Objectives and Boundaries

### 2.1. Confidentiality, Integrity, and Authentication Should Not Be Separated

TLS is a widely used mechanism for protecting client-server communication against eavesdropping, modification, and message spoofing. Proper peer authentication and protocol configuration are critical conditions for the channel to serve that goal. [RFC 8446 on TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html).

If a client encrypts yet accepts any certificate, data can be sent to a spoofed peer. If only a hash without a trusted source or proper authentication mechanism is verified, an intermediary can replace both the content and the accompanying value.

A complete requirement must describe what protection is needed and which identities are allowed to receive the data. Do not use the single word "encrypted" to infer all security properties.

### 2.2. Do Not Confuse with Other Operations

| Mechanism | Typical objective | Why it does not replace transport protection |
| --- | --- | --- |
| Base64 or other encoding | Represent data in a format | Provides no confidentiality against anyone who knows how to decode the representation |
| Unkeyed hash | Produce a fingerprint of data | Does not encrypt content and does not authenticate sender identity |
| Encryption at rest | Protect data on storage media | Does not automatically protect copies being sent over the network |
| Message signature | Protect origin and integrity under a key model | Does not automatically make content confidential |
| Payload encryption | Protect specific content between chosen decryption points | Requires a separate contract; does not automatically hide all transport headers or metadata |
| Authenticated TLS channel | Protect data between channel endpoints | Does not protect data after a valid endpoint decrypts it |

Mechanisms can be combined, but do not use one mechanism's name to claim properties belonging to another.

### 2.3. Where the Channel Terminates, Plaintext Access Begins

If a proxy terminates TLS, the proxy is able to process plaintext per its function. If the proxy opens a new TLS connection to the backend, those are two encrypted channels, with the proxy acting as a point holding access to the content.

Hop-by-hop encryption can be an appropriate architecture. However, it should not be called end-to-end encryption against the proxy itself if the proxy must read the content.

If the requirement is that an intermediary must not read a payload type, payload or message protection must be designed between the actual trusted endpoints, with corresponding key management and processing logic—not merely relabeling TLS termination.

### 2.4. What Still Needs Control Outside the Transmission Path

Encryption in transit does not automatically resolve:

- Application or user permissions at an already authenticated endpoint.
- Plaintext in memory, logs, traces, caches, or exported files after decryption.
- Malware on a client or server holding permission to read the data.
- Business-invalid content returned by a legitimate peer.
- All forms of metadata such as network addresses, timing, and exchange sizes.
- Repeated requests caused by client retries or a business flow executing multiple times.

Remaining scope must be documented in the threat model and assigned to other appropriate requirements.

## 3. Inventory Data Flows Before Selecting Configuration

### 3.1. Start from Assets

For a learning platform, in-scope data may include credentials, tokens, learner profiles, submissions, test results, unpublished content, and administrative data.

Do not inventory only user-facing APIs. Copies of data may pass through queues, search services, observability systems, report export tools, and sync jobs. Each path can create a connection outside the website's ingress configuration.

### 3.2. A Multi-Hop Flow

```mermaid
flowchart LR
    A[Browser] -->|Channel 1| B[Edge or reverse proxy]
    B -->|Channel 2| C[Learning application]
    C -->|Channel 3| D[(Database)]
    C -->|Channel 4| E[Broker]
    E -->|Channel 5| F[Notification worker]
    F -->|Channel 6| G[Integration API]
    C -->|Channel 7| H[Logging and tracing system]
```

Channel labels do not assert that all already use TLS. They represent data transmission relationships needing evaluation, protection mechanism selection, and accountable owners.

### 3.3. Illustrative Connection Catalog

| Hop | Data traversing | Decisions to specify |
| --- | --- | --- |
| Browser to edge | Sessions, login credentials, profiles | HTTPS, browser policies, and website identity |
| Edge to application | Headers and body decrypted at edge | Protection channel, upstream identity, and trust source |
| Application to database | Credentials and business records | Mandatory encryption mode and driver server verification |
| Producer to broker | Events and learner data | Protection channel and broker identity |
| Broker to consumer | Same or variant events | Separate consumer connection, not inferred from producer |
| Worker to external API | Integration credentials and notification content | Client profile, target identity, and failover |
| Application to observability | Logs and traces that may hold sensitive data | Transport protection and data minimization at the source |

For each hop, add environment, host or service identity, port, client library, trust configuration, owner, and acceptance method. Familiar ports or protocol names in documentation are not enough to prove deployment state.

### 3.4. Network Boundaries Are Not Proof of Trust

A connection inside a VPC, subnet, or cluster may still traverse shared infrastructure and components with differing trust levels. An attack source may also already reside inside the environment.

If a hop is exempted from encryption under an organizational risk decision, the exact hop, data types, compensating controls, and exception expiration must be stated. Do not treat every connection labeled "internal" as automatically out of scope for requirements.

## 4. Selecting a Managed Protection Profile

### 4.1. A Profile Must Define More Than an Algorithm Name

A profile may stipulate:

- Allowed protocol versions and preference order.
- Approved set of cryptographic mechanisms per platform and protection goal.
- How server authentication—and client authentication when required—is performed.
- Trust anchor source, reference identity, and certificate lifecycle.
- Policy against continuing in plaintext or unauthenticated mode.
- Resumption, early data, and limits applicable to sensitive data.
- How configuration is deployed, monitored, and changed across instances.

Do not hard-code a cipher list and treat it as the entire cryptographic requirement for years. Profiles must be versioned and updated alongside platform, interoperability, and security reviews.

### 4.2. TLS Versions

A deployment profile may prefer TLS 1.3 and keep TLS 1.2 only with appropriate configuration when compatibility is needed. Legacy SSL, TLS 1.0, and TLS 1.1 do not belong in this profile. RFC 9325 provides guidance on secure TLS usage, including versions and avoiding fallback to deprecated versions. [RFC 9325, version recommendations](https://www.rfc-editor.org/rfc/rfc9325.html#section-3.1).

This is a starting point to specify a concrete profile, not a claim that all clients automatically have proper settings. One must test what is actually negotiated and what endpoints still accept when asked to use out-of-policy configurations.

Do not use vague syntax like "TLS 1.2+" and assume it describes all future versions, ciphers, or downgrade behavior. Enumerate the approved profile and its update process.

### 4.3. Encryption and Integrity Mechanisms

A modern web profile must avoid unencrypted, unauthenticated, or deprecated ciphers. OWASP also emphasizes choosing AEAD mechanisms and avoiding legacy configurations lacking suitable protection properties. [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html#only-support-strong-ciphers).

Application teams should use maintained protocol libraries instead of assembling algorithms, nonces, MACs, and key exchanges themselves to replace TLS. When using another protocol or additional payload protection mechanism, a separate profile and review for that mechanism are required.

### 4.4. Peer Verification

Certificates must be verified under trust policy, and target identities must match the service the application intends to call. Trusting a CA does not mean trusting every service name that CA issues. [RFC 9525 on TLS service identity](https://www.rfc-editor.org/rfc/rfc9525.html).

The profile must specify reference identity sources, trust material, and behavior when verification fails. Do not enable encryption while disabling hostname verification or accepting any certificate chain just to resolve connection errors.

### 4.5. Conceptual Profile Example

```yaml
profileId: learning-sensitive-transit-v1
encryptionMode: required
protocolPolicy:
  allowedVersions:
    - TLSv1.3
    - TLSv1.2
  preferredVersion: TLSv1.3
  cipherPolicyRef: approved-platform-ciphers-v1
peerAuthentication:
  verifyTrustPath: true
  verifyServiceIdentity: true
  trustPolicyRef: approved-service-pki-v3
plaintextFallback: forbidden
unverifiedPeerFallback: forbidden
earlyDataPolicy: disabled-for-sensitive-commands
configurationOwner: platform-security
```

This YAML illustrates decisions that must be made, not a schema ready to drop straight into a proxy or driver. Referenced values must point to real policies with configurations, owners, and evidence, rather than serving as nice-sounding names for missing content.

## 5. TLS Termination and Trust Relationships Between Components

### 5.1. Hop-by-Hop Protection Can Be Valid, but Scope Must Be Named Correctly

The edge often needs to decrypt to route, inspect, or enforce policies. Afterward, the edge can establish a new authenticated channel to the backend. Requirements must specify both channels and the edge's permissions regarding plaintext.

A responsibility table could be:

| Relationship | Who verifies the peer? | Expected identity | Points reading plaintext |
| --- | --- | --- | --- |
| Client to edge | Client verifies edge | Public service name | Client and edge |
| Edge to backend | Edge verifies backend | Backend service identity | Edge and backend |
| Backend to data store | Client library at backend | Data store server identity | Backend and data store |
| Worker to partner | Worker's HTTP client | Approved integration endpoint | Worker and partner |

If mTLS is chosen, add client verification responsibilities on the receiving side. Having only the server present a certificate is insufficient for mutual authentication requirements.

### 5.2. Private Networks, VPNs, and Service Meshes

A VPN or service mesh can protect a specific transmission scope. That scope must be defined precisely: from which node to which node, from which proxy to which proxy, and whether the segment between the application and proxy lies within a trusted boundary.

Do not assume enabling a control-plane feature causes every workload to use it. Exempted workloads, unmanaged ports, temporary jobs, or direct paths may fall outside the protection mechanism.

If the mesh authenticates workload identities, the application still needs business authorization and a way to ingest verified identities. A connection carrying a service identity does not automatically represent all permissions of the user the service is handling.

### 5.3. Propagating Identity Through Proxies

After termination, the backend may receive origin information via headers or metadata. That information is trustworthy only within the designed boundary: who creates it, which channel protects it, whether external clients can forge it, and whether paths exist that bypass the proxy.

Encryption in transit protects the established channel; it does not automatically turn every `Forwarded`, `X-Forwarded-*` field, or username in the body into a trusted identity assertion.

### 5.4. When Payloads Must Be Protected from Intermediaries

If a broker, gateway, or transit provider must not read certain content, consider message encryption with defined decrypting parties. The design must address key issuance and revocation, origin authentication, context binding, and malformed data handling.

TLS channels may still be needed to protect credentials, metadata, and other elements on each hop. Payload encryption does not by default permit sending credentials in plaintext or skipping destination verification.

Payload encryption can affect search, moderation, routing, and recovery. This is an architectural decision with functional costs and should not be applied merely to achieve an ill-defined "end-to-end" label.

## 6. Enforcing Protected Channels and Preventing Unintended Plaintext

### 6.1. Mandatory Differs from Preferred

A configuration that "prefers TLS but allows unencrypted connections if unsupported" does not satisfy a mandatory encryption requirement. What needs verification is behavior when a secure connection cannot be established.

A mandatory profile must not send credentials and in-scope data over a connection failing the conditions. Servers also need to restrict listeners and processing paths so sensitive business logic is not served over an unintended plaintext port.

A server cannot stop an arbitrary client from transmitting data over the network before it arrives. Therefore, requirements must cover both proper initial client configuration and server behavior rejecting processing on disallowed paths. A rejection response does not make already transmitted plaintext confidential again.

### 6.2. Do Not Fall Back on Certificate or Negotiation Errors

Distinguish negotiating a version allowed by the profile from retreating to an out-of-profile mode. Selecting TLS 1.2 within a profile permitting it is not the same as continuing over HTTP after a TLS error.

Do not catch a certificate exception and construct a verification-skipping client to retry. Do not switch an endpoint to an IP or another name just to evade identity matching errors.

Retries must preserve the protection policy. If errors cannot be resolved within the allowed budget, the feature needs defined degradation or error-reporting behavior rather than lowering protection itself.

### 6.3. Connection-Upgrading Protocols

Some protocols start from an unprotected channel and upgrade to TLS. If used for data needing protection, mandatory upgrade mode must be configured and credentials must not be sent prior to achieving secure conditions.

Do not treat a notice that "the server supports TLS" as proof the client will reject when upgrade capability is missing or tampered with. Acceptance cases must recreate the exact missing-upgrade situation and observe application data.

### 6.4. Drivers and Libraries May Separate Protection Levels

A database client may have separate options for encryption, trust verification, and server identity verification. Do not assume an option named "require" or "ssl" means the same thing across all drivers.

Requirements must specify the protection outcome and map to documentation for the exact product, version, and provider deployed. Seeing a parameter with the word TLS in a connection string does not prove the profile has been applied.

## 7. Protecting Browser Flows

### 7.1. HTTPS Must Cover the Entire In-Scope Application

A login page using HTTPS that subsequently switches sessions or data to HTTP loses protection for the remainder. Executable resources, API calls, uploads, and downloads can be other paths needing inventorying.

Do not let executable content or sensitive data depend on a plaintext resource within a flow declared secure. This check must examine dynamically generated URLs and fallback endpoints as well.

### 7.2. Redirects Do Not Protect the Transmission Prior to Redirect

If a client already sent a password over HTTP, an HTTPS redirect response cannot recall data that traveled over the unencrypted path. The application must form secure URLs before sending credentials or sensitive bodies.

For APIs, explicitly specify whether redirects are followed, which targets are allowed, and whether credentials are forwarded. A valid certificate at a new destination still does not prove that destination has business permission to receive the data.

### 7.3. HSTS Helps Browsers Maintain HTTPS Policy

HSTS allows a website to declare a secure-access-only policy to supporting user agents. The policy is received over a secure connection; one should not assume a browser unaware of the policy is protected on every initial visit. [RFC 6797 on HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797.html).

Header example:

```http
Strict-Transport-Security: max-age=31536000
```

The duration above is only a configuration example. Adding subdomain scope requires evaluating all affected hosts and their ability to operate HTTPS. Do not enable broad scope only to discover auxiliary services cannot meet it.

HSTS does not replace encryption for backend hops and does not automatically configure server-to-server clients. Specifications must define the user agents and connection paths protected by this mechanism.

### 7.4. Cookies and Data in URLs

Session cookies need appropriate attributes so they do not travel over disallowed channels, alongside other session controls per the application model. Attributes such as HttpOnly and SameSite address different aspects; they do not replace channel encryption.

Data in URLs remains within the TLS-protected part on the corresponding HTTPS channel, yet may appear in history, logs, or processing points after decryption. Do not place tokens or sensitive data in URLs merely because transport is encrypted.

## 8. Sessions, Forward Secrecy, and Early Data

### 8.1. Long-Term Keys Should Not Reopen All Past Traffic

Forward secrecy aims to limit compromise of long-term authentication keys from leading to decryption of past sessions when corresponding protocol and session-secret management conditions hold. Profiles must account for resumption and session-secret lifecycles, not only certificates. [RFC 9325 on forward secrecy](https://www.rfc-editor.org/rfc/rfc9325.html#section-7.3).

This property does not protect data an attacker read at a compromised endpoint, or session secrets stolen directly in another scenario. Assumptions must be described accurately when writing requirements.

### 8.2. Reusing Connections Is Not Bypassing Security

Connection pooling and resumption can reduce setup cost. However, authentication state, ticket secrets, expirations, and when new policies take effect must be managed.

A trust change or identity revocation does not necessarily re-apply across every request traveling over an existing connection. If the organization requires changes to take effect within a specific timeframe, mechanisms are needed for pools, sessions, tickets, and affected instances.

### 8.3. 0-RTT and Replay

TLS 1.3 early data has limitations related to replay. Encryption of early data should not be treated as proof that a business action executes only once. [RFC 8446, replay risks of 0-RTT](https://www.rfc-editor.org/rfc/rfc8446.html#appendix-E.5).

A profile for sensitive operations can disable early data or permit it only under a safety-evaluated specification. If infrastructure cannot distinguish operations prior to processing, disabling across the entire in-scope listener may be required.

Idempotency and business-layer replay controls still have distinct roles. They do not make all forms of early data automatically safe, nor do they replace authentication and authorization.

### 8.4. Effective Limits Must Be Measurable

A requirement such as "identity revocation takes effect within T" must specify whether T applies to new connections, active connections, or all sensitive operations. Value T must be selected and backed by an enforcement mechanism.

Do not promise immediate effect based solely on having replaced a certificate on one server or updated a truststore. Evidence must observe actual traffic and live state across the committed scope.

## 9. Translating Objectives into Security Requirements

### 9.1. A Weak Requirement Creates No Concrete Obligation

Weak requirement:

> All data must be encrypted using strong algorithms during transmission.

This sentence defines neither which data, which paths, who verifies the recipient, nor what happens when encryption cannot be established. It can be interpreted as merely enabling HTTPS at ingress.

Clearer requirement:

> Every connection in the catalog transmitting credentials and learner data must use an approved transit protection profile with proper peer authentication. Hops after TLS termination are evaluated independently. Clients must not send in-scope data over connections failing the profile and must not automatically fall back to plaintext or unauthenticated peers.

For acceptance, the catalog and profile must be documents with concrete content, owners, versions, and mappings to deployed configurations.

### 9.2. Illustrative Requirements Set

| Code | Requirement | Expected evidence |
| --- | --- | --- |
| EIT-01 | Every in-scope data flow must have a catalog of hops, endpoints, and owners | Data diagrams and connection catalog |
| EIT-02 | Every hop must use mandatory protection per profile, or hold a separately managed risk exception | Configuration and applicable scope records |
| EIT-03 | Profile must define versions, cryptographic mechanisms, and update alongside the platform | Profile record and actual configuration evidence |
| EIT-04 | Client must verify peer identity and trust source per policy | Correct-target, wrong-target, and untrusted cases |
| EIT-05 | Must not send credentials or in-scope data over plaintext when secure connection fails | Fault testing and observation of client behavior |
| EIT-06 | Each TLS termination must specify plaintext-reading points and policy for the next hop | Trust boundary map and proxy responsibilities |
| EIT-07 | Backup paths, retries, background jobs, and auxiliary channels must obey the same scoped requirements | Failover, job, and alternate route cases |
| EIT-08 | Clients and servers must reject out-of-profile configurations rather than merely preferring strong ones when convenient | Negative negotiation testing |
| EIT-09 | Early data, resumption, and session state must have policies suited to sensitive operations | Configuration and corresponding lifecycle test cases |
| EIT-10 | Key material and trust material must have clear governance sources, permissions, and change procedures | Provisioning, rotation, and revocation records |
| EIT-11 | Security changes must have effective-time bounds across relevant instances, pools, and connection routes | Convergence evidence within published scope |
| EIT-12 | Do not log secrets or unnecessary plaintext to diagnose connection issues | Log schemas, access controls, and data inspection |
| EIT-13 | Deployed configurations must be tested through real paths from the consumer side | Client/runtime and real endpoint evidence in acceptance environment |
| EIT-14 | Do not build custom cryptographic protocols replacing standard mechanisms without suitable design and review | Component records and architecture decisions |

Codes are examples of requirement organization, not standard codes. Exceptions must be scoped, time-bound decisions, not a verification-bypass flag that any service can toggle itself.

### 9.3. Tracing Risks to Mechanisms and Evidence

```text
Asset: integration credentials and notification content with learner data
    ↓
Threat: backend connects to a spoofed peer or falls back to plaintext
    ↓
Requirements: EIT-04 + EIT-05 + EIT-07
    ↓
Design: mandatory client profile; target verification; cataloged failover
    ↓
Evidence: wrong-identity endpoint rejected; no relaxed retries;
application data is not sent to non-compliant peers
```

Separate evidence is needed for the edge-backend hop. Do not take results from user-to-edge connections to cover that hop by default.

## 10. Acceptance Criteria

This section describes evidence to collect when implementing requirements. The list in this lesson does not imply tests have been run on a specific system.

### 10.1. Test Both Allowing and Rejecting

An endpoint negotiating strong TLS with a modern client does not prove it rejects deprecated versions or out-of-profile configurations. Likewise, a client successfully calling a valid server does not prove it rejects invalid certificates.

Positive cases prove compatibility of valid paths. Negative cases prove protection boundaries hold when encountering disallowed conditions.

### 10.2. Case Matrix

| Case | Setup in test environment | Result to demonstrate |
| --- | --- | --- |
| Valid path | Matching client, target, and profile | Data exchanged over channel meeting requirements |
| Out-of-profile version | Offer only a deprecated version | Does not negotiate into an accepted business connection |
| Out-of-profile cipher | Restrict attempt to unapproved mechanisms | Does not silently pick out-of-policy settings |
| Wrong target identity | Trusted chain not representing the service to call | Client rejects and does not send in-scope data |
| No matching trust | Right identity but trust source fails requirements | Does not use trust-all to continue |
| Loss of protection | Protocol or endpoint fails to provide required channel | Does not fall back to plaintext |
| TLS termination | Observe each hop after the edge | Each hop meets its own policy, not only ingress |
| Failover | Primary endpoint fails; switch to standby | New target is approved and verified |
| Background work | Workers, brokers, and external services | No unprotected side paths |
| Upgrade mode | Cannot complete protocol-mandated upgrade | Does not send credentials before or instead of mandatory upgrade |
| Early data | Flows within sensitive scope | Not processed outside chosen replay policy |
| Rotation | Change keys, certificates, or trust policy | Protection maintained during rollout and rollback |
| Misconfiguration | Missing trust material or profile | Does not synthesize relaxed configuration |
| Multi-instance | One instance or route has different configuration | Drift detected and handled within effective bounds |

If the product requires mTLS on a hop, add cases for missing client identity, untrusted identity, and valid identity lacking business authorization. These are three distinct properties to distinguish.

### 10.3. Observing Network Traffic Within Proper Scope

In a controlled environment, identifiable test data can be used to verify it does not traverse plaintext segments outside policy. Observation requires authorization, tight scope, and avoiding unnecessary collection of real secrets.

Seeing no readable strings in a capture is insufficient to prove all requirements. Data might be compressed, bypass the observation point, or be encrypted to the wrong peer. Configurations, actual parameters, and identity tests must be combined.

Conversely, seeing plaintext at a point after termination may align with the published architecture. Check whether that point belongs to the set of endpoints permitted to decrypt rather than concluding solely from packet appearance.

### 10.4. Use Real Clients and Runtimes

A browser, a JVM, a driver, and an agent may use different trust sources or policies. Results from a diagnostic tool do not automatically prove the application behaves identically.

Evidence must record client library, runtime/provider, profile, endpoint, proxy route, and whether connections are new or reused. For mesh- or edge-managed configurations, also record version and the scope of workloads actually receiving the configuration.

### 10.5. Insufficient Evidence

- A website showing an HTTPS icon does not prove backends, queues, and data stores are protected.
- Using port 443 does not prove proper peer authentication.
- Having an unexpired certificate does not prove the full profile is enforced.
- A single successful TLS 1.3 handshake does not prove the endpoint disabled legacy protocols.
- A valid configuration file does not prove running instances are using that file.
- A compliant primary path does not prove retry and failover paths are compliant.
- Payload encryption does not prove credentials and other metadata are protected.

## 11. Operations and Change Management

### 11.1. Designate Owners for Both Sides of Connections

The server side is responsible for providing appropriate configurations and identities. The client side is responsible for requesting the profile, verifying peers, and handling errors. Both sides need a clear compatibility contract.

Do not merely assign certificate issuance to a team and expect clients to adapt automatically. Truststores, legacy runtimes, proxies, and pools can cause rollouts to fail even when the new certificate meets goals.

### 11.2. Key and Configuration Lifecycle

Procedures may include:

1. Inventory current data, hops, and profiles.
2. Evaluate necessary protocol, library, or identity changes.
3. Prepare key material and trust material from managed sources.
4. Test compatibility across supported consumers and routes.
5. Roll out with observability and scoped limits where appropriate.
6. Verify convergence, handle stale connection state, and complete revocation.
7. Remove old configurations or expired exceptions per plan.

Private keys, session secrets, and trust sources require appropriate administrative permissions. Do not put private keys into repositories or logs to simplify deployment.

### 11.3. Recovery Still Preserves Protection Level

When a secure connection cannot be established, products may choose to defer, return errors, or use an approved fallback path. If holding data for resending, temporary storage mechanisms are subject to separate storage and access control requirements.

Do not recover by enabling plaintext or disabling verification without a properly scoped risk decision. Emergency flags can become permanent configurations if expirations and checks are lacking.

### 11.4. Observing Drift and Lifecycles

Useful metrics may include inventoried hops, hops with profile-compliance evidence, identity verification failures, negotiation errors, out-of-policy configuration usage, and remaining certificate lifetimes per operational needs.

Denominators must be clear. "100% of endpoints have certs" is not "100% of in-scope data flows are protected." One endpoint can serve multiple routes or clients with differing protection levels.

Alerts need enough context to locate owners without containing tokens, private keys, or sensitive payloads. The aim is investigating channel errors without creating a new data leak path through observability systems.

### 11.5. Check After Architectural Changes

Adding a proxy, broker, worker, or vendor creates new termination points or transmission hops. Inventories, profiles, and evidence must be updated within the same functional change.

Do not reuse an ingress test report from before an architectural change to conclude the entire current system still meets requirements.

## 12. Common Design Mistakes

### 12.1. Encrypting Only the Internet Hop

Internal hops can carry the same sensitive data and face their own threat actors. Assess by flows and trust boundaries, not only by public/private location.

### 12.2. Encrypting Without Verifying the Recipient

A channel to a spoofed peer can still be encrypted. Trust source and peer identity checks must be preserved per profile.

### 12.3. Manually Encrypting One Field and Skipping Channel Protection

This approach can expose credentials, other structures, or create integrity flaws. If payload protection is needed, design it as an additional mechanism with a clear contract.

### 12.4. Allowing Plaintext When TLS Fails

This fails precisely when protection is needed. Mandatory requirements must be verified on error branches, not only successful connection paths.

### 12.5. Equating Transport Encryption with End-to-End Encryption

Every intermediary terminating a channel can read the data architecturally. If the goal is excluding intermediaries from reading payloads, the protection model and corresponding key management must change.

### 12.6. Fixing Performance by Removing Verification

Handshake, connection, and verification costs must be solved with pooling design, scalability, and evaluated optimizations. Do not turn off authentication or lower profiles to hit a latency metric.

### 12.7. Treating One-Time Configuration Checks as Enough

Libraries, certificates, endpoints, and network routes change. Requirements must connect to deployment lifecycles and drift detection, not just launch time.

## 13. Specification Template for Notification Flow

```text
ID: SEC-TRANSIT-LEARNER-NOTIFICATION

Assets:
Integration credentials and learner data inside notifications.

Scope:
Application → broker → worker → notification API, including retries, failover,
channel-terminating proxies, and observability paths holding in-scope data.

Mandatory protection:
Each hop uses an approved profile mapped to real configuration.
Peer authentication matches target identities and managed trust sources.
Do not use internal labels to exclude hops from requirements automatically.

Decryption points:
List components permitted to receive plaintext. If payloads need protection
from an intermediary, provide separate message and key management design.

Error behavior:
Do not send data over plaintext or to peers failing the profile.
Retries do not relax verification requirements. Standby endpoints must be approved.
Data held temporarily for resending is subject to separate storage and permission policies.

Lifecycle:
Specify rotation, revocation, resumption, early data, and change effective-time limits
across in-scope instances, pools, and network routes.

Evidence:
Test valid paths and out-of-profile rejections on each hop;
verify wrong identity, trust errors, missing protection, failover, and rotation.
Use test data, observe at proper points and with real clients/runtimes.

Owners:
Application team owns flows and data; platform team owns profiles;
individual client/server owners manage configurations; operations manages convergence and incidents.
```

Encryption in transit must be described via concrete channels and allowed trusted endpoints. Only when requirements cover each hop, peer authentication, failure branches, and change lifecycles does a system have a basis to prove data is protected along its real paths rather than merely sporting an HTTPS label on the exterior.
