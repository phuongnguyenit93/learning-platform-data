# Dependencies on DNS, TLS, SMTP, and System Time

## 1. Keycloak Operates Within a Dependency Chain

A Keycloak system may be running, answering health checks, and connecting to its database while users still cannot log in. The cause may lie in an unresolvable domain name, an invalid TLS certificate, password reset emails not arriving, or a component's clock drifting out of sync.

These four dependency groups participate in different parts of the identity system:

| Dependency | Question it resolves | Typical consequence when failing |
|---|---|---|
| DNS | Where does the service name to connect to point? | Cannot reach Keycloak, identity providers, or mail servers |
| TLS | Are we connecting to the right peer and is data protected? | Browsers block access, code/token exchanges or mail sending fail |
| SMTP | How does the system deliver business emails to mail infrastructure? | Verification emails, password resets, or related notices are not received |
| System time | When is a certificate, token, or action still valid? | Tokens rejected, wrong OTP codes, abnormal session and link behavior |

These dependencies are not completely independent. An SMTP connection may require DNS and TLS. A valid TLS connection in turn relies on accurate time to check certificate validity periods. When Keycloak brokers an external identity provider, the login flow adds connections requiring name resolution and TLS verification.

In centralized identity platform design, describe these dependencies as architectural components with owners, security policies, monitoring, and incident procedures. Do not treat them merely as a handful of deployment parameters.

## 2. Mapping Connection Paths

Consider a learning platform with Keycloak exposed at `https://sso.example.vn`. Keycloak sends mail via `smtp.example.vn` and may redirect users to a partner's identity provider.

```mermaid
flowchart LR
    B[Learner's browser] -->|DNS and HTTPS| P[Proxy or load balancer]
    P -->|Connection per chosen TLS model| K[Keycloak]
    A[Application backend] -->|DNS and HTTPS: tokens, metadata, keys| P
    K -->|DNS and HTTPS| I[Identity provider]
    K -->|DNS and SMTP with TLS| M[Mail infrastructure]
    M -->|Email delivery| U[User's mailbox]
    T[Trusted time source] -.-> K
    T -.-> A
    T -.-> P
```

The diagram omits other dependencies such as the database to stay focused on the topic. Browsers, application backends, and Keycloak may use different resolvers, networks, and trusted certificate stores. Therefore, being able to open a URL from an administrator's workstation does not prove every component can connect.

A practical inventory table should specify:

| Connection | Initiating party | What to determine |
|---|---|---|
| Browser → Keycloak | User device | Public/internal DNS, certificate chain, exposed hostname |
| Backend → Keycloak | Application server | DNS, network route, TLS trust, issuer, and endpoints used |
| Proxy → Keycloak | Proxy/load balancer | HTTP or HTTPS, certificate verification, trusted network |
| Keycloak → External IdP | Keycloak node | DNS, TLS trust, egress, and timeouts |
| Keycloak → SMTP | Keycloak node | Host, port, TLS mode, sender account, and provider limits |
| Node → Time source | OS/platform | Sync source, drift, sync status, and monitoring |

Across multiple environments, build separate tables for development, testing, and production. Do not assume domain names, internal CAs, and network ports from one environment can be reused unchanged in another.

## 3. DNS: Domain Names Are Part of Service Identity

### 3.1. Public Domain and Issuer

In OIDC, the issuer identifies the token-issuing party. For example:

```text
https://sso.example.vn/realms/learning
```

The issuer is bound to scheme, hostname, port if present, and path. It is not merely an IP address that can be swapped arbitrarily. An application configured to trust the public issuer should not switch itself to another internal URL and disable issuer checks just to "make it work."

DNS enables swapping infrastructure behind a stable hostname without forcing users and clients to know individual node addresses. This is why you should pick a stable public hostname from the beginning. Changing the identity platform's hostname can affect redirects, cookies, OIDC/SAML metadata, client configurations, and links already sent via email.

Changing DNS records while keeping the same hostname usually has a different blast radius than changing the hostname itself. These two operations require different plans.

### 3.2. Resolving Names from the Right Vantage Point

Different parties may see different results:

- User devices use public DNS or corporate DNS.
- Backends and Keycloak use the server network or container platform DNS.
- Proxies may use their own resolvers and caches.
- A recipient's mail system uses DNS to evaluate and route mail via its own mechanisms.

With split-horizon DNS, `sso.example.vn` may resolve to an external address from the Internet and a private address from the internal network. This can work well if both paths reach the same service with certificates matching the hostname. However, if one path leads to a new proxy while the other leads to an old cluster, errors may appear only for one group of clients.

When troubleshooting, ask "what does this name resolve to from the failing node?" rather than only asking "is DNS working?"

### 3.3. TTL Is Not a Guarantee of Instant Cutover

TTL instructs how long a record may be cached. In practice, resolvers, clients, and infrastructure may enforce their own caching policies. Existing TCP connections also do not immediately migrate to another address just because DNS changed.

Therefore:

- Lowering TTL right before cutover does not make previously cached records vanish immediately.
- Updating DNS does not automatically migrate established connections.
- DNS alone does not know whether a node is still serving logins healthily without corresponding checks and orchestration.
- A bad record can cause prolonged disruption until stale caches expire or are cleared within the appropriate scope.

When migrating infrastructure, prepare TTL adjustments ahead of time, keep old paths operational during a suitable transition window, and test callers from internal networks too.

### 3.4. DNS Failures Take Multiple Forms

| Symptom | Initial interpretation |
|---|---|
| No record found for target name | Typo, missing record, or querying the wrong DNS zone |
| Query timeout | Resolver or network path to resolver has an issue |
| Address returned, but connection fails | DNS answered; check network route, port, listener, or target service |
| Some attempts succeed, some fail | Multiple addresses with differing health or inconsistent caches |
| Fails only over IPv6 or IPv4 | Records and reachability of the two address families are not equivalent |

Successful name resolution is a necessary condition, not proof that the service is available. Conversely, connecting directly by IP may not be suitable for verifying an HTTPS service that requires a hostname for SNI and certificate verification.

## 4. TLS: Deliberately Securing Each Hop

### 4.1. TLS Protects Both Confidentiality and Peer Identity

Keycloak handles passwords, authorization codes, tokens, session cookies, and administrative actions. TLS protects data in transit and enables the caller to verify it is communicating with the intended service.

A proper TLS connection requires attention to at least:

- The hostname used by the caller must match the name in the certificate.
- The certificate must be within its validity window.
- The certificate chain must lead to a CA trusted by the caller.
- The service must serve enough of the chain for clients to build the trust path.
- Algorithms and protocols must comply with the organization's security policy.
- The caller must actually perform certificate and hostname verification.

"Encrypted" is not enough if the client accepts every certificate or skips hostname validation. In that case, traffic may be encrypted with an unverified peer.

### 4.2. Choosing a TLS Model at the Proxy

Three common models have different boundaries:

| Model | Browser → proxy | Proxy → Keycloak | Architectural consequence |
|---|---|---|---|
| TLS termination at proxy | TLS | HTTP | Internal hop must be protected by network, access controls, and accepted policy |
| TLS termination then re-encryption | TLS | New TLS | Proxy must verify Keycloak's certificate and manage trust appropriately |
| TLS passthrough | TLS stream passes through proxy | TLS terminates at Keycloak | Keycloak holds the service certificate; HTTP inspection at proxy differs from termination |

No single choice fits every deployment. Decide based on network boundaries, security requirements, certificate management capability, and operational maturity.

If using HTTP on the proxy → Keycloak hop, do not simultaneously treat the internal network as open to every source. Restrict the service port to intended callers. If re-encrypting, disabling certificate verification at the proxy undermines a key part of the design.

### 4.3. Public URLs and Forwarded Headers

A proxy may receive HTTPS from users and call Keycloak over HTTP. Keycloak still needs to know the URL external users hit in order to build redirects, publish metadata, and generate valid links.

Misconfiguration can lead to:

```text
User opens: https://sso.example.vn
Generated link: http://keycloak-internal:8080/...
```

The consequence is not merely a wrong URL in the UI. Clients may reject the issuer, browsers cannot reach the internal hostname, or emails contain unusable links.

Configure the public hostname and proxy handling mechanisms according to the deployed version. Headers such as `Forwarded` or `X-Forwarded-*` variants should only be trusted when arriving via an identified proxy and processed properly. Do not allow an external request to spoof a hostname and make Keycloak generate verification or password reset links pointing to an arbitrary domain.

### 4.4. Inbound TLS and Outbound TLS Are Independent Directions

Installing a valid certificate for `sso.example.vn` does not make Keycloak trust certificates of external IdPs or SMTP servers. Distinguish:

- **Serving certificate:** proves the identity of the Keycloak endpoint or proxy to callers.
- **Truststore:** the set of CAs or policies a component uses to verify services it connects to.

Similarly, browsers may trust an internal CA while the application backend is not configured to trust that CA. In that case, the login UI opens normally while backend code-exchange requests fail.

When changing CAs, deploy the new trust chain to relevant callers beforehand or on a schedule with an overlap window. Do not fix failures by disabling TLS verification system-wide.

### 4.5. Certificate Renewal Is an Operational Process

Tracking expiration dates is necessary but insufficient. A renewal is complete only once the new certificate is actually served by endpoints and accepted by clients.

The procedure should cover:

1. Issuing the new certificate with the right service names and key policy.
2. Deploying the full certificate chain and protecting the private key.
3. Applying the appropriate reload or redeployment mechanism for the component holding TLS.
4. Testing the endpoint from both user networks and application networks.
5. Checking all nodes/proxies that can receive connections.
6. Maintaining the ability to roll back to a still-valid configuration if deployment fails.

Do not assume replacing a certificate file on disk means every process and node is now using it. When there are multiple DNS addresses or multiple ingress points, verify consistency across the entire serving path.

## 5. SMTP: Dependency of Email-Based Identity Journeys

### 5.1. Which Functions Involve SMTP?

Keycloak can use a realm's email configuration to support actions such as email address verification and password reset. Exact impact depends on active authentication flows, required actions, and policies.

If the application requires new users to verify their email before entering the system, mail delivery failures can block the entire cohort of new sign-ups from completing login. If email is used only for password resets, users with working passwords and MFA may still log in, while those needing account recovery are blocked.

Therefore, SMTP criticality must be assessed per user journey, not merely by whether "the login screen still loads."

### 5.2. Parameters to Align On

| Category | Decisions required |
|---|---|
| Connectivity | Hostname, port, timeout, and egress route |
| Security | Implicit TLS or STARTTLS, certificate verification |
| Authentication | Account or method supported by SMTP service, secret storage |
| Sender identity | From address, display name, reply-to address if used |
| Sending policy | Quotas, allowed recipients, sandbox mode, abuse prevention |
| Deliverability | Sending domain configuration, SPF/DKIM/DMARC per mail infrastructure, and delivery tracking |

Port 587 is commonly used for message submission with STARTTLS; port 465 is commonly used with implicit TLS upon connection. These are common conventions and do not replace the specific mail service's documentation. Do not choose a mode merely by guessing from the port number.

STARTTLS begins as a plain SMTP connection and upgrades to TLS. When policy requires TLS, the system must fail if required protection cannot be established, rather than silently sending sensitive data over an unprotected connection. With implicit TLS, TLS negotiation happens before normal SMTP exchanges; picking the wrong mode typically causes connections to fail immediately at handshake.

### 5.3. SMTP Acceptance Does Not Mean the User Received It

An email's journey can be broken down into milestones:

```text
Keycloak composes email
    → connects and authenticates to SMTP
    → SMTP accepts message
    → mail infrastructure delivers
    → recipient server accepts
    → message appears in Inbox or another folder
    → user reads and clicks link
```

A success log in Keycloak usually confirms only part of this journey. Emails can still be delayed, rejected downstream, routed to spam, or held by organizational policies.

SPF, DKIM, and DMARC help receiving systems assess sending authorization and domain identity alignment. They do not guarantee Inbox placement and do not substitute for TLS on the Keycloak-to-SMTP connection. These settings typically live in DNS and mail infrastructure; coordinate with the sending domain's owner.

Do not assume Keycloak provides a durable email queue with retry policies meeting all business requirements. If email reliability is critical, verify the exact behavior of your deployment and the mail infrastructure's ingestion, buffering, retry, and rate-limit capabilities.

### 5.4. Links Inside Emails Are Also a Security Surface

Verification or password reset emails may contain links carrying tokens for a specific action. Ensure:

- Links use the right public hostname and HTTPS.
- Lifetimes are sufficient for realistic user experience without exceeding actual need.
- Email contents do not direct users to internal hostnames or different environments.
- Logs, analytics systems, and support tools do not collect full links containing tokens.
- SMTP accounts and support mailboxes are not used as shared repositories for recovery links.

Do not extend link lifetimes dramatically merely to mask chronically slow mail delivery. Address delivery root causes and design controlled resend flows.

If automated email scanners open links before the user does, verify actual behavior with the action type and confirmation mechanism in use. Do not blame every "link is no longer valid" error on clock drift or users clicking too slowly.

### 5.5. Avoid Turning Mail Sending into an Abuse Vector

Resend verification and password reset features need appropriate rate limits to reduce spam, user harassment, and SMTP quota exhaustion. UI responses should also avoid easily enumerating accounts.

Changing SMTP passwords or revoking sending rights can break multiple realms simultaneously if they share one account. Inventory sharing scope, schedule secret rotation, and test mail delivery journeys after changes.

## 6. System Time: Foundation of Time-Bounded Decisions

### 6.1. Where Time Is Used

Digital identity relies on many conditions valid only within a time window:

| Mechanism | Role of the clock |
|---|---|
| TLS | Determines whether certificates are active and not yet expired |
| Tokens | Checks expiration and start of validity if present |
| Authorization codes and login transactions | Bounds the window allowed for completion |
| Sessions and account actions | Applies timeouts and lifetimes per policy |
| TOTP | Computes codes based on time steps |
| Logs and incident investigation | Correlates events across proxies, Keycloak, apps, and mail infrastructure |

In JWTs, `exp` represents expiration time and `nbf`, if present, represents the time before which the token must not be accepted. `iat` indicates issuance time; how token age or future issuance times are evaluated depends on protocol, library, and policy. Do not collapse all time claims into a single identical check.

### 6.2. UTC Does Not Mean an Accurate Clock

UTC is a representation and time reference standard. A machine set to the UTC timezone can still be minutes fast or slow compared to real time.

Conversely, a machine displaying Vietnam timezone can still have exact absolute time if the OS is accurately synchronized. When operating multiple components, standardize log and tool display formats while monitoring actual clock drift.

Unix timestamps used in many protocols do not depend on how operators display timezones. Changing the timezone is not a fix for token errors caused by clock skew.

### 6.3. Clock Drift Causes Two-Way Failures

Suppose a token is issued on time and expires shortly afterward:

- An API running fast compared to real time may treat the token as expired prematurely.
- An API running slow may accept the token past the intended cutoff.
- A machine verifying certificates with a skewed clock may report valid certificates as not yet valid or already expired.
- A TOTP generator out of sync with the verifier may produce rejected codes.

In a multi-node cluster, drift between nodes can cause intermittent errors depending on which node handles a request. One mis-timed node is enough to create "sometimes works, sometimes fails" symptoms even when most of the cluster is healthy.

Setting clocks backward can also cause time-bounded data to be evaluated against past timestamps. Never manually adjust clocks as a quick test on a live user-facing system.

### 6.4. Clock Skew Is a Tolerance, Not a Synchronization Strategy

Some libraries allow small clock skew tolerances when checking token timestamps to absorb bounded operational drift. This tolerance alters the actual acceptance boundary and must fall within overall policy.

Making tolerance too large allows tokens to be accepted longer or earlier than intended. Nor does it fix everything, such as TOTP, TLS certificates, or uncorrelatable logs across systems.

Establish reliable time sources, OS/platform time synchronization, and out-of-sync alerts. For VMs or containers, understand which layer manages the actual clock; containers usually share the host clock, so adjusting time inside an individual component is not standard operations.

## 7. Designing Availability per User Journey

Not every dependency failure breaks every operation immediately. Analyze by activity:

| Activity | Related DNS/TLS | SMTP | Time |
|---|---|---|---|
| Opening login screen | Path to Keycloak and required assets | Usually not needed yet | TLS and login states still require accuracy |
| Password and TOTP login | Path to Keycloak, possibly federated systems | Depends on flow/required action | Especially critical for TOTP and tokens |
| External IdP login | Both Keycloak and IdP plus exchange links | Depends on policy | Needed for certificates and auth assertions |
| Email password reset | Keycloak, SMTP, and link-opening path | Mandatory for this journey | Link lifetimes and certificates |
| API local access token validation | May use cached keys/metadata | Not in normal request path | Needed for token expiration checks |
| Token refresh | Path to token endpoint | Usually not needed | Sessions and tokens must align in time |

An API holding cached public keys and sufficient verification data can continue validating already-issued tokens even if Keycloak is temporarily unreachable. That does not mean new logins and token refreshes continue working. If new keys must be fetched due to key rotation or introspection is used, behavior differs as well.

Similarly, SMTP failure does not erase existing sessions. However, if email is a mandatory step in the flow, affected users remain blocked. Availability statements must specify "which operations continue working" rather than merely stating the service is up.

### Setting Bounded Timeouts and Retries

All outbound connections need appropriate timeouts so a slow dependency does not hold resources indefinitely. Retries must consider safety and idempotency:

- Do not blindly retry email sends, flooding users with messages and increasing load.
- Do not assume every authorization code exchange can be retried indefinitely; codes are single-use and a timed-out request may already have been consumed.
- Do not let all nodes retry in lockstep, creating a thundering herd when a service recovers.

Rate limiting, backoff, and failure tracking prevent turning a minor dependency hiccup into resource exhaustion for Keycloak or applications.

## 8. Monitoring Must Verify from the Right Perspective

### 8.1. Signals to Track

| Group | Useful signals | Limits of the signal |
|---|---|---|
| DNS | Resolution latency, resolver errors, results across network zones | Having an IP address does not prove target service health |
| TLS | Certificate expiration, hostname/chain validity, handshake errors per caller | An unexpired certificate can still have wrong SANs or missing chains |
| SMTP | Connection, auth, acceptance rate, latency, delivery feedback | SMTP acceptance does not prove Inbox delivery |
| Time | Sync status, offset, active source, anomalous jumps | Nice-looking timestamps do not prove clock accuracy |
| Journeys | Synthetic login, MFA, email, and callback checks | One synthetic account does not cover every tenant/flow |

Monitoring Keycloak endpoints externally catches issues internal health checks miss: public DNS, ingress certificates, or user network paths. You must also check from application networks to catch trust or DNS issues isolated to backends.

### 8.2. Controlled Synthetic Checks

A periodic check routine might include:

1. Resolving the hostname and establishing HTTPS to the test realm's OIDC metadata.
2. Verifying advertised issuer and endpoints match expected URLs.
3. Running an authorized synthetic login flow and confirming the callback.
4. Sending an email to a test mailbox and measuring delivery latency if infrastructure permits.
5. Checking time synchronization status across relevant infrastructure layers.

Do not use realm administrator accounts for routine synthetic login probes. Test accounts should have minimal privileges, hold no learner data, and be rate-limited. If journeys require MFA, design appropriate dedicated checks rather than disabling MFA for real users.

### 8.3. Diagnostic Tool Examples

The following commands are examples for operators running from an appropriate environment. They do not alter system configuration.

```powershell
# Inspect name resolution from a Windows machine
Resolve-DnsName sso.example.vn

# Check Windows time synchronization service status
w32tm /query /status

# Inspect displayed time with timezone offset
Get-Date -Format o
```

If OpenSSL is installed, inspect endpoint TLS using the exact hostname:

```text
openssl s_client -connect sso.example.vn:443 -servername sso.example.vn -verify_hostname sso.example.vn -verify_return_error
```

To test a STARTTLS handshake with SMTP per provider configuration:

```text
openssl s_client -starttls smtp -connect smtp.example.vn:587 -servername smtp.example.vn -verify_hostname smtp.example.vn -verify_return_error
```

A diagnostic tool using its own CA store may yield different results than the live process. Therefore, verify whether the actual application trusts that certificate chain. Never put SMTP passwords, tokens, or action links into command histories or support outputs.

## 9. Evidence-Based Incident Isolation

### Scenario 1: Browser Loads Login, Application Cannot Exchange Code

Observation: the Keycloak login page opens normally and the user submits credentials successfully, yet the application callback reports an error connecting to the token endpoint.

Analysis approach:

1. Browser and backend are two different callers.
2. Check what address the backend resolves the hostname to and whether a network route exists.
3. Check whether the backend trusts the CA serving Keycloak.
4. Verify hostname, certificate chain, backend system clock, and token endpoint URL from metadata.
5. Only after TLS succeeds should you analyze protocol errors during code exchange.

Do not change redirect URIs or disable issuer verification when the real fault is backend TLS trust.

### Scenario 2: Test Email Sends Successfully, Users Receive Nothing

Observation: Keycloak logs no SMTP errors, yet password reset emails arrive very late or land in spam.

Analysis approach:

- Verify whether SMTP accepted the message or only the connection succeeded.
- Use an appropriate correlation or message identifier to trace in mail infrastructure without storing full sensitive links.
- Check sandbox policies, quotas, recipient domains, and delivery feedback.
- Check sending domain configuration and recipient-side filtering.
- Measure end-to-end delivery latency before considering adjusting link lifetimes.

An SMTP connectivity test does not replace an inbox delivery test.

### Scenario 3: TOTP and Tokens Fail Only on a Subset of Requests

Observation: for the same user and application, some logins succeed while others report invalid OTP codes or invalid/expired tokens.

Analysis approach:

1. Correlate events with the handling node and event timestamp.
2. Check clock drift on every Keycloak node, API server, and related infrastructure.
3. Identify nodes that lost their time sync source or recently restarted after long downtime.
4. Check the user's TOTP device if failures are isolated to one user.
5. Fix synchronization and re-observe before widening authentication tolerances.

Do not widen TOTP acceptance windows or clock skew system-wide before identifying the source of drift.

### Scenario 4: Expired Certificate Errors Persist After Renewal

Likely causes include an un-updated proxy, an IPv6 address still pointing to an old endpoint, a node holding the old certificate in memory, or clients traversing an alternate network path.

Inspect every TLS termination point, all DNS records, and the actual path taken by failing clients. Do not assume users are mistaken merely because one check from an admin workstation showed the new certificate.

## 10. Change Control and Operational Ownership

The four dependency groups are often managed by different teams. Incidents drag on when it is unclear who owns DNS records, who holds certificate keys, who manages SMTP credentials, and who owns host time sync.

Each dependency should document at minimum:

```text
Service name and environment
Technical owner and internal contact channel
Consumers and affected user journeys
Hostname, port, and allowed network zones
TLS verification method and trust source
Secret, renewal, and rotation policy
Alerting signals and caller-side checks
Change, verification, and rollback procedures
```

A sound change plan always links infrastructure actions to business verification. After updating DNS or certificates, test login and token exchange. After updating SMTP, test receiving an email and opening the link in the right environment. After fixing time sync, check tokens, MFA, and telemetry across nodes.

Separate test environments from production as well. Test emails must never go to real users; test hostnames must never appear in production emails; test CAs or test SMTP credentials must never accidentally overwrite live configuration.

## 11. Invariants to Maintain in the Architecture

A reliable Keycloak deployment upholds these conditions:

- Every caller uses the defined hostname and issuer, never altering them arbitrarily to bypass connection errors.
- Each connection hop has explicit decisions on TLS, identity verification, and trust boundaries.
- Email is evaluated by real delivery journeys and the security of action links.
- Time is synchronized, monitored, and kept within bounds required by authentication mechanisms.
- Incidents are isolated by caller and failing step rather than disabling security checks to mask symptoms.

DNS steers components to the right addresses, TLS verifies and protects connection paths, SMTP supports email-based journeys, and time determines whether credentials remain valid. Designing and operating all four deliberately enables Keycloak to serve as a dependable centralized identity platform across the entire system.
