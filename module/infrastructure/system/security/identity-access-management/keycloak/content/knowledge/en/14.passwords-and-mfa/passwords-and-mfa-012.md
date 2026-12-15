# Context-appropriate client certificate or Kerberos authentication

Keycloak can authenticate users via X.509 client certificates or Kerberos/SPNEGO. Both methods work well when an organization already operates device management, PKI, or enterprise identity infrastructure, though they impose distinct prerequisites and trust boundaries.

Certificates bind authentication to a private key and certificate issuance policy. Kerberos relies on tickets issued by Kerberos infrastructure, commonly enabling integrated login on domain-joined workstations. Both still require accurate identity mapping to a Keycloak user and never replace application-side authorization checks.

This lesson covers architecture, administrative configuration, and general deployment prerequisites, without diving into Java- or Spring-specific integration code.

## 1. Learning objectives

After this lesson, learners can:

- Distinguish server TLS certificates, client certificates for users, and OAuth client authentication.
- Choose suitable contexts for X.509 or Kerberos without treating them as the same mechanism.
- Explain trust, validation, and user mapping in certificate-based login.
- Describe KDCs, principals, SPNs, keytabs, and browser SPNEGO components.
- Design appropriate fallback, MFA, and authentication-level policies.
- Test across reverse proxies, multi-node clusters, and credential lifecycles.

## 2. Selecting based on existing environment

| Context | Potentially suitable mechanism | Key prerequisites |
|---|---|---|
| Organization with PKI, smart cards, or managed certificate credentials | X.509 client certificate user authentication | Issuance/revocation management, private keys, TLS, and user mapping |
| Domain-joined employee workstations needing integrated SSO | Kerberos/SPNEGO | KDC, user tickets, service principal, keytab, and browser policy |
| Service calling token endpoint with application identity | OAuth client authentication via mTLS or another mechanism | Client configuration and application credentials |
| Public users on unmanaged devices | Evaluate other methods or suitable fallbacks | Cannot assume certs, tickets, or enterprise browser configs exist |

This table does not mean every organization should deploy both. Credential issuance and lifecycle infrastructure represent a major portion of the solution—not merely enabling an execution in a Browser flow.

### 2.1. Define policy before enabling

Answer:

```text
Are we authenticating a person, a device, or an application?
Who issues credentials and who revokes them?
Which identity maps to which user?
Is this method mandatory or is fallback permitted?
What are MFA, authentication-level, and recency requirements?
What happens if supporting infrastructure is unavailable?
```

A shared machine certificate does not prove which individual is sitting at the keyboard. A valid Kerberos ticket likewise does not prove a user recently performed MFA.

## 3. Distinguishing three certificate roles

| Type/role | Who presents it | Who is authenticated |
|---|---|---|
| Server TLS certificate | Keycloak or reverse proxy to browser | Server endpoint the browser connects to |
| Client TLS certificate for user login | Browser/device/authenticator to TLS terminator | Certificate identity to be mapped to a user |
| Certificate for OAuth client authentication | Application to appropriate Keycloak endpoint | Client/application, possibly a service account |

Enabling **Client authentication** on an OIDC client does not enable X.509 user login. Conversely, adding an X.509 authenticator to a Browser flow does not automatically turn access tokens into certificate-bound tokens.

mTLS-bound tokens and X.509 user authentication are distinct capabilities requiring separate design. Never treat using a certificate at login as proof that every subsequent API call requires the same certificate.

## 4. X.509 user authentication flow

Conceptual flow:

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser and keystore
    participant TLS as Trusted TLS terminator
    participant KC as Keycloak
    participant US as User storage
    U->>B: Initiate login request
    B->>TLS: TLS handshake and client certificate if requested
    TLS->>TLS: Validate certificate and proof of private key possession
    TLS->>KC: Forward request with trusted certificate info
    KC->>KC: Evaluate applicable X.509 policies
    KC->>US: Map identity from certificate
    US-->>KC: Matching user
    KC-->>B: Continue flow and return protocol result
```

If TLS terminates directly at Keycloak, Keycloak extracts client certificate data from that connection. If TLS terminates at a proxy, a properly protected certificate-forwarding mechanism is required.

A copy of a public certificate alone does not prove possession of the private key. Proof of possession during TLS and the trust boundary forwarding certificate details are essential parts of the design.

## 5. Certificate and private key prerequisites

### 5.1. User side

The browser or platform must access credentials holding the certificate and matching private key—for instance, via OS certificate stores or smart cards with supported middleware.

Verify:

- Can the browser see the client authentication credential?
- Can the user unlock the private key via a managed mechanism?
- Is the necessary certificate chain available?
- Is the certificate within validity dates and intended key usage?
- Do device/browser policies allow selecting the right certificate?

Never send private key files or exported secret bundles in support tickets to "test connectivity." Public certificates may also contain personal data needing controlled sharing, and never substitute for private keys.

### 5.2. Trust and validation side

Design checks according to policy:

| Category | Examples |
|---|---|
| Trust chain | Certificate chains to an allowed CA/trust anchor |
| Validity period | Not Before, Not After, and accurate system clocks |
| Intended purpose | Appropriate Key Usage, Extended Key Usage, and certificate policies |
| Revocation | CRL or OCSP per configuration capabilities |
| CA scoping | Do not trust every cert from every CA inside an overly broad truststore |
| Mapping | Certificate identity resolves to exactly one authorized user |

Keycloak supports X.509 user authentication and supplemental checks such as revocation status, key usage, or extended key usage depending on configuration. Read exact capabilities and defaults for your version rather than assuming all checks are on automatically. [Keycloak X.509 user authentication guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_x509).

### 5.3. Revocation and availability

If CRL/OCSP is unreachable, the system needs an explicit failure policy. Failing open vs. rejecting all logins carry vastly different consequences.

Choose based on security requirements, PKI availability, and supported caching. Never resolve an OCSP outage by permanently disabling revocation checks while keeping old protection claims intact.

Certificate revocation also does not prove existing sessions or tokens were invalidated. When handling a lost private key or smart card, evaluate session lifecycles separately.

## 6. Client certificate requirements at the TLS layer

Keycloak exposes `https-client-auth` with documented options:

| Value | General meaning |
|---|---|
| `none` | Do not request client certificates at this TLS layer |
| `request` | Accept connections without a cert; if a cert is presented, run corresponding validation |
| `required` | Require a cert; connections without a cert are rejected |

Illustrative config snippet:

```text
https-client-auth=request
```

This is not a complete configuration. You still need the HTTPS server certificate, truststore/mTLS trust settings, and deployment parameters. [Keycloak mTLS documentation](https://www.keycloak.org/server/mutual-tls).

### 6.1. TLS requirement and flow requirement are two layers

`request` at TLS does not make X.509 optional for every user. The Browser flow can still require X.509 within its designed scope.

Conversely, `required` on the TLS listener can reject requests before they reach any Browser flow. Switching to another realm does not turn that shared listener into cert-optional.

In environments serving both certificate users and public users, design access endpoints and TLS scope within supported capabilities. Never treat a listener-level option as a per-realm property.

### 6.2. Invalid certs can fail before the flow starts

Missing a certificate and presenting an invalid certificate do not always behave identically. A TLS handshake error can abort before Keycloak ever gets a chance to fall back to a password form.

When testing fallback, test both no certificate and expired/wrong-CA certificates rather than assuming all failures land cleanly on the same fallback screen.

## 7. Mapping certificates to users

After validating a certificate per policy, Keycloak must locate the matching user. Identity sources and mapping methods can inspect subject fields, email, attributes, or other supported certificate details.

Safe mapping requires:

1. Identifiers issued by the CA under trustworthy processes.
2. Clear extraction rules avoiding overly broad regular expressions.
3. Resolution to a single exact user, never arbitrarily picking the first match.
4. Mapped user attributes protected from self-editing by users to impersonate others.
5. Lifecycle plans for renewals, issuer changes, or identifier updates.

### 7.1. Do not use CN as a default global key

Display names may not be unique. Emails can also change or collide depending on realm rules. Pick fields aligned with certificate issuance and user-management policies.

If using serial numbers, pair them with issuer semantics per configuration; serials are not globally unique across all CAs. If using thumbprints, certificate renewal or re-issuance typically changes that value.

### 7.2. Verify CA and realm boundaries

A shared multi-purpose truststore may hold many CAs. Validating a TLS chain to one CA does not mean that certificate should log into every realm.

Configure CA/issuer/policy constraints and mappings accordingly. Never map a certificate from an out-of-scope CA to a user solely because an email string matches.

### 7.3. Identity confirmation is not an independent factor

A screen asking the user to confirm the matched identity can help UX, yet clicking confirm does not prove an extra credential. Options to skip identity confirmation must be evaluated around mapping and actual policy—never call that toggling MFA.

## 8. X.509 behind a reverse proxy

Two primary topologies exist:

| Topology | How client certificates reach Keycloak |
|---|---|
| TLS passthrough | Keycloak handles client TLS directly |
| TLS termination at proxy | Proxy must forward cert details via configured lookup mechanism |

When forwarding certs via headers, those headers form part of the trust boundary. Never configure Keycloak to trust a certificate header while exposing the backend directly to the Internet.

Ensure:

- Only trusted proxies can reach the relevant backend path.
- Proxies strip/overwrite client-supplied headers rather than keeping arbitrary client values.
- Certificates are injected into headers only after proper TLS/verification handling.
- Keycloak uses the matching cert lookup provider, encoding, and chain depth.
- When trusting proxy verification results, the proxy genuinely enforces required checks.

Keycloak warns that trusting proxy headers when the proxy does not verify client certificates lets forged certificates authenticate. Documentation also describes passthrough as avoiding header forwarding where appropriate. [Keycloak reverse proxy and X.509 guide](https://www.keycloak.org/server/reverseproxy).

A TLS connection between proxy and Keycloak only secures the backend hop as configured; it does not prove what certificate an Internet client presented. The two hops must be bridged via an intact trust mechanism.

## 9. Kerberos/SPNEGO in integrated login

### 9.1. Components

| Component | Role |
|---|---|
| Kerberos realm | Principal domain and policy of the Kerberos system |
| KDC | Issues tickets per Kerberos protocol and policy |
| User principal | User identity, e.g., `linh@CORP.EXAMPLE.TEST` |
| Service principal | Service identity receiving tickets, e.g., HTTP for Keycloak hostname |
| Keytab | File containing service keys for server-side Kerberos processing |
| SPNEGO/HTTP Negotiate | Mechanism for browser and server to negotiate integrated HTTP auth |
| User federation | How Keycloak looks up and maps related user info |

A **Kerberos realm** is not a **Keycloak realm**. They may follow related naming conventions, yet remain separate administrative concepts.

### 9.2. Service identity example

```text
Keycloak realm: training
Public Keycloak host: sso.corp.example.test
Kerberos realm: CORP.EXAMPLE.TEST
HTTP service principal: HTTP/sso.corp.example.test@CORP.EXAMPLE.TEST
```

The principal must match the real public hostname and Kerberos infrastructure. Never replace the public hostname with a container IP or internal node name expecting browsers to request matching service tickets.

## 10. Conceptual Kerberos flow

```mermaid
sequenceDiagram
    actor U as User
    participant OS as Machine with Kerberos client
    participant KDC as KDC
    participant B as Browser
    participant KC as Keycloak
    participant LDAP as User storage
    U->>OS: Log into corporate environment
    OS->>KDC: Obtain appropriate context/ticket
    B->>KC: Login request
    KC-->>B: HTTP Negotiate challenge
    B->>OS: Request service credentials
    OS->>KDC: Request ticket for HTTP/sso.corp.example.test
    KDC-->>OS: Service ticket
    B->>KC: Authorization: Negotiate [token]
    KC->>KC: Validate token using service credentials
    KC->>LDAP: Look up corresponding user if using LDAP federation
    LDAP-->>KC: User info
    KC-->>B: Continue flow and return OIDC/SAML result
```

This diagram simplifies messages and ticket caching. Keycloak does not need the user's domain password to verify a service ticket along this path, and browsers never send a TGT as if it were a website password.

Illustrative HTTP exchange:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Negotiate
```

Followed potentially by a request containing:

```http
Authorization: Negotiate REDACTED_TOKEN
```

Never copy real tokens into reports. Seeing a `Negotiate` header alone also does not prove user mapping and Kerberos validation succeeded.

## 11. Preparing Kerberos across three sides

### 11.1. KDC and service principal

Identity administrators must provision user principals and the HTTP service principal for Keycloak's public endpoint. In Active Directory, manage SPNs and service accounts per directory rules; on other systems, use the corresponding KDC tools and documentation.

Wrong or duplicate SPNs cause tickets to mismatch the intended service/key. Never fix errors by disabling checks or weakening encryption policies arbitrarily.

### 11.2. Keycloak and keytab

Keycloak needs Kerberos realm, service principal, keytab location, and relevant domain/ticket settings configured.

A keytab is a service secret. Ensure:

- Read permissions are restricted to the server process user.
- Never commit keytabs to source control, public images, or tickets.
- Distribute to authorized nodes via proper secret management.
- Plan key rotation, key versions (kvno), and sync between KDC and nodes.
- Maintain synchronized system clocks and accurate DNS.

Keycloak documents creating the HTTP service principal, configuring Kerberos, and granting keytab read permissions to the server process. [Keycloak Kerberos guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_kerberos).

### 11.3. User machine and browser

The workstation must hold a valid Kerberos context, obtain service tickets when needed, and allow the browser to send integrated credentials to the exact endpoint.

Corporate-managed devices usually carry supportive policies, but do not assume every browser, private window, BYOD device, or off-network laptop behaves identically.

Restrict browser allowlists for integrated authentication to specific trusted hostnames/domains. Never open integrated auth to all websites just to make one login succeed.

Platforms provide ticket inspection tools like `klist`. During diagnostics, operations can check whether the needed service ticket exists and is valid—without collecting or sharing sensitive tickets outside support boundaries.

## 12. Enabling Kerberos in Keycloak and user mapping

### 12.1. Browser flow

Enable the **Kerberos** execution in the effective flow per policy. Keycloak documentation describes switching it from Disabled to Alternative when optional or configuring it as required in appropriate contexts.

When a fallback exists, test browsers that send no ticket. When Kerberos is mandatory, prove fallback paths cannot let users bypass the requirement.

Never flip an execution inside an unbound flow and assume the feature is active.

### 12.2. Appropriate federation

Keycloak supports integrating Kerberos alongside LDAP or standalone Kerberos providers depending on configuration.

- With Kerberos-enabled LDAP federation, user profiles and mappings are managed together from LDAP.
- With standalone Kerberos providers without LDAP, do not expect attributes like first name, last name, or email to populate automatically as from a full user directory.

Verify principals map to the right user, especially across multiple Kerberos realms or colliding usernames.

### 12.3. Do not strip realm suffixes carelessly

Two principals like:

```text
linh@REALM-A.EXAMPLE
linh@REALM-B.EXAMPLE
```

are not automatically the same person merely because the part before `@` matches. Cross-realm trust and lookup configurations must preserve required identity boundaries.

If mappings or user stores discard realm suffixes, evaluate collisions and account mis-mapping risks before permitting multiple login sources.

### 12.4. Delegation is a separate requirement from Keycloak SSO

Kerberos login into Keycloak does not mean applications need the user's ticket to call downstream services. Credential delegation expands where credentials travel and carries distinct governance demands.

Never enable delegation or stuff Kerberos credentials into tokens just to achieve normal SSO. Current Keycloak documentation also notes limitations and deprecation status for delegation capabilities; verify before relying on it in any design.

## 13. MFA, step-up, and context-based fallback

### 13.1. Do not infer MFA from method names

A certificate whose private key requires a smart-card PIN differs from an auto-loaded software key on a shared workstation. Kerberos from a domain login session can likewise originate in varying ways.

To assign ACR/LoA levels, specify exact proof and policy satisfying each level. Never assign uniform high assurance to every certificate or principal merely because no Keycloak password box appeared.

### 13.2. Fallback is a complete authentication path

If cert/Kerberos is only a convenience option, falling back to password plus MFA per policy may be appropriate.

If policy mandates corporate devices/certificates, a password-only path must never become an automatic fallback whenever certs or tickets are absent.

Scenarios needing clear decisions:

| Scenario | What to define |
|---|---|
| No client cert presented | Is fallback allowed? |
| Invalid or revoked client cert | How is it rejected at TLS/flow? |
| Cannot obtain Kerberos ticket | Is this an out-of-scope device or infrastructure outage? |
| Mapping finds no user | Reject, controlled provisioning, or route elsewhere? |
| CA/OCSP/KDC/LDAP unavailable | Which failure behavior matches policy? |

Never use Allow Access to mask an infrastructure failure when that authentication method is a mandatory security control.

### 13.3. SSO can mask the step under test

An active SSO cookie can let a user enter an app without re-running cert/Kerberos. Test in a clean context to verify fresh authentication, then test session reuse separately.

When actions need higher recency or assurance, enforce step-up and check at resources. Token expiry, credential revocation, and SSO session expiration are separate events.

## 14. Layer-by-layer diagnostics

| Symptom | Layer to check first |
|---|---|
| Browser never prompts for cert | TLS `request`/`required`, available credentials, cert selection policy |
| TLS fails before login page | CA/trust chain, validity dates, cert usage, listener settings |
| Valid cert logs in wrong or fails | Identity source, mapping, attributes, and CA scoping |
| Cert fails only through proxy | Cert lookup provider, headers, encoding, chain, and backend boundary |
| No Negotiate challenge seen | Effective flow, Kerberos execution, and request path |
| Challenge sent but browser sends no ticket | Client ticket, browser allowlist, hostname, and KDC connectivity |
| Negotiate token sent but server rejects | SPN/service principal, keytab, key version, ciphers, and clocks |
| Kerberos succeeds but wrong user/profile | Federation, principal lookup, and namespace |
| Works on only one node | Truststore/keytab/provider config and rollout state across nodes |
| Re-logs in immediately after logout | Existing cookie or OS/cert credentials enabling fresh SSO per policy |

Never leave deep debug logging enabled indefinitely in production. Logs and diagnostic bundles can capture principals, certificate metadata, or tokens; restrict collection, access, and retention.

## 15. Test matrix

| Case | Verification goal |
|---|---|
| Valid cert, right CA, right mapping | Logs into right user and client |
| No cert presented | Fallback or rejection matches policy |
| Expired, wrong-CA, or revoked cert | Cannot pass authentication requirements |
| Machine cert instead of personal cert | Not mis-mapped to a user via assumptions |
| Two certs with colliding identifier | Does not arbitrarily pick wrong user |
| Self-supplied cert header bypassing trusted proxy | Rejected as authentication proof |
| Cert renewal or CA rotation | Mapping and trust update cleanly per plan |
| Ticket for valid service principal | Kerberos logs in right user |
| Wrong hostname/SPN or stale keytab | Fails noticeably without opening weak paths |
| Browser outside trusted allowlist | Expected behavior; credentials not sent to untrusted hosts |
| Two Kerberos realms with same username | Namespaces do not collide improperly |
| Supporting provider/PKI outage | Failure mode matches policy and is observable |
| Node switch / failover | Consistent behavior across cluster |
| Disabled account | Alternate method does not bypass admin disablement |
| SSO sessions/tokens existing before revocation | Separate lifecycle understood and handled |

Use test environments and controlled certificates/keytabs/tickets. Reports should record masked identifiers and per-layer outcomes—never private keys, keytabs, or live tokens.

## 16. Lab exercises for both contexts

### Context A: certificate login

1. Prepare a test PKI and test users with clear mappings.
2. Configure TLS and appropriate trust at the TLS termination point.
3. Create a custom Browser flow with an X.509 execution per policy.
4. Configure validation and user mapping.
5. Test valid certs, missing certs, invalid certs, and unmapped certs.
6. If using a proxy, test the boundary against spoofed self-supplied headers.
7. Test cert replacement/revocation and inspect active sessions.

### Context B: integrated Kerberos login

1. Record public Keycloak hostname, Kerberos realm, and HTTP principal.
2. Prepare KDC, keytab, and test client/browser settings.
3. Configure federation and Kerberos execution in the effective flow.
4. Obtain a service ticket and log in as the right user.
5. Test machines lacking tickets, unmapped principals, and nodes with mismatched keytabs in a test environment.
6. Verify fallback, MFA/authentication levels, and session lifecycle.

An appropriate deployment aligns credentials, trust infrastructure, identity mapping, and how applications consume results. Enabling an execution is only one piece; effectiveness must be proven across valid, denied, and failure scenarios at every layer.