# Authentication log: recording, correlating, and investigating authentication events in IAM

At 08:12, an employee signs into the SSO system successfully. Three minutes later, the finance system receives an API request carrying a still-valid access token. At 08:20, HRIS publishes that the employee's employment relationship ended effective at 08:00. During investigation, the security team sees a log line reading "Login successful" but does not know **which account, which authentication method, which device, which IdP, which session, which application, or whether the API request actually belonged to that sign-in session**.

This is the problem of **authentication logging**: recording authentication events so that systems can **trace identities and context**, detect suspicious behavior, support incident response, and reconcile access lifecycles. A useful authentication log is more than "login succeeded/failed"; it needs **clear semantics, accurate subjects, trusted sources, precise timestamps, correlatable identifiers, and sensitive-data protection**.

This lesson belongs to the **Identity logging** chapter, specifically covering **Authentication logs**, within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module scope covers **Joiner–Mover–Leaver (JML)** identity lifecycle management, from verification, account creation, and provisioning to review and revocation upon role changes; integrating **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access.

After this lesson, learners can:

- Identify **which events are authentication events**, distinguishing them from authorization, provisioning, session, and risk events.
- Design **authentication log schemas** for IdP, SAML/OIDC SSO, MFA, passkeys/WebAuthn, certificates/mTLS, PAM, and workload identities.
- Accurately correlate **Person/Engagement, account, issuer, tenant, device, session, request, and application** without relying solely on email/IP.
- Log sufficiently to analyze **Joiner–Mover–Leaver, password spraying, credential stuffing, MFA fatigue, device anomalies, and token/session reuse**.
- Protect **passwords, OTPs, tokens, cookies, private keys, identities, and personal data**, while ensuring integrity, access control, and retention.
- Build a pipeline of **collection → normalization → correlation → detection → investigation → reconciliation** and enforce quality via KPIs, tests, and checklists.

## 1. What is an authentication log?

An **authentication log** is a structured record of **an authentication activity or a step in an authentication flow**, observed and emitted by an authoritative component. It can record:

- A principal **initiating** an authentication request.
- The system **verifying** a password, certificate, authenticator, or assertion.
- The system **requiring or completing MFA/step-up**.
- The IdP **issuing an authentication outcome** to an application in an SSO flow.
- A request being **denied, locked, aborted, or timed out**.
- A session/token being **created, renewed, revoked, or reused** (these events often belong to related *session/token logs*, not identical to login).

An event answers:

> **Which subject performed which authentication step, with which component, at what time, using which method and context, with what outcome, and what evidence links it to subsequent steps?**

### 1.1. Why are structured logs necessary?

~~~text
POOR LOG:
    "User login failed"

INVESTIGABLE LOG:
    eventType       = AUTHENTICATION_FAILED
    eventTime       = 2026-12-01T08:12:03+07:00
    issuerId        = idp-corporate
    tenantId        = tenant-a
    accountRef      = acct-01042
    subjectRef      = person-1042 (when mapping is sufficiently trusted)
    flowId          = flow-771
    authMethod      = PASSWORD
    reasonCategory  = INVALID_CREDENTIAL
    sourceNetwork   = classified/bounded network source
    requestId       = req-8801
    outcome         = DENIED
~~~

Not every system knows every field at the moment of emission. **What cannot be observed must be recorded as `UNKNOWN` or omitted per schema**, never inventing a `personId` or device from an IP.

### 1.2. What purposes do authentication logs serve?

| Purpose | Key question | Example evidence |
| --- | --- | --- |
| **Security monitoring** | Are anomalous logins or attacks occurring? | Fail bursts, suspicious sources, MFA denies. |
| **Incident response** | Who/which path may have been compromised? | Auth flows, accounts, sessions, devices, risk events. |
| **IAM lifecycle** | Can Joiners/Movers/Leavers still sign in? | Auth events before/after `effectiveAt`. |
| **Access governance** | Are there unmanaged accounts, IdPs, or apps? | Local logins bypassing SSO, unknown principals. |
| **Operational troubleshooting** | Why did a login fail? | Protocol results, provider errors, policy denies. |
| **Audit/attestation** | Is there evidence controls operated? | Immutable-like event chains, policy versions, timestamps. |
| **Threat hunting** | Do seemingly isolated events share an actor or campaign? | Correlation across source, time, account cohorts. |

## 2. Distinguishing authentication, authorization, session, and provisioning

These four event categories are easily conflated:

| Category | Question | Example | Conclusion not to infer |
| --- | --- | --- | --- |
| **Authentication** | Did the principal prove its identity? | Password/MFA/passkey/certificate verified. | Permitted to read a specific resource. |
| **Authorization** | Does the subject have permission to do this action on this resource? | API returns `DENY` for lacking Finance role. | User failed authentication. |
| **Session/token** | Is a session credential or access token being accepted? | `SESSION_CREATED`, `TOKEN_REFRESHED`. | User just entered a new password. |
| **Provisioning/JML** | Was an account/permission created, changed, or revoked? | SCIM PATCH `active=false`, group removed. | All application sessions have lost validity. |

### 2.1. One sign-in flow can generate multiple logs

~~~mermaid
flowchart TD
    A["User accesses application"] --> B["App requests sign-in"]
    B --> C["IdP: AUTH_FLOW_STARTED"]
    C --> D["Primary authenticator verified"]
    D --> E["MFA challenge / WebAuthn"]
    E --> F["MFA verified or denied"]
    F --> G["AUTHENTICATION_SUCCEEDED"]
    G --> H["OIDC/SAML assertion/token issued"]
    H --> I["App validates response"]
    I --> J["Application session created"]
    J --> K["API: AUTHORIZATION decision"]
    K --> L["Resource action + audit"]
~~~

IdP's `AUTHENTICATION_SUCCEEDED` **differs from** `APPLICATION_SESSION_CREATED` and **differs from** `RESOURCE_ACCESS_ALLOWED`. Use correlation IDs or appropriate links to connect the chain rather than relabeling everything as "login."

### 2.2. Login success does not mean access success

Someone can authenticate successfully yet be denied by RBAC for lacking a role. Conversely, an API can accept a previously issued token with no new login occurring at request time. Investigating "who accessed the resource?" requires linking **authentication evidence + session/token lineage + authorization/resource logs**.

### 2.3. Authentication failure does not equal an attack

A wrong password can result from a user typo, stale cached credentials in an app, device clock drift, IdP outages, MFA unavailability, Conditional Access, account lockout, or an attack. Classify **reason** and incorporate context rather than labeling every `FAILED` as `ATTACK`.

## 3. Common authentication log sources

| Source | Typical events | Limitations |
| --- | --- | --- |
| **IdP/Directory** | Password verification, MFA, policy challenge/deny, account lock, sign-in. | May not see app-local sessions. |
| **OIDC/OAuth authorization server** | Authorization request, authentication, token issuance, refresh, revoke. | Token events do not mean new user interaction occurred. |
| **SAML IdP** | Authn request, assertion issued, federation errors. | Assertion issued does not prove the SP accepted it. |
| **Relying Party/Service Provider** | Federation response verified/failed, local login, app session creation. | Does not see the full authentication flow inside the IdP. |
| **MFA/Authenticator provider** | Challenge sent, approved/denied, factor enrollment/use. | "Push delivered" is not "factor verified." |
| **PAM/PIM** | Privileged authentication, vault checkout, elevation, session start. | Direct admin paths outside PAM may exist. |
| **VPN/ZTNA/Reverse proxy** | Device/user auth, certificate verification, denied connections. | Does not prove authorization at the backend API. |
| **OS/Directory services** | Kerberos, LDAP bind, local login, SSH, RDP. | Terminology and event IDs are platform-specific. |
| **API gateway/resource server** | Token validated/invalid, client certificate auth, denied token. | A request with a valid token is not a user just logging in. |
| **Cloud workload identity/STS** | Role assumption, service principal auth, token exchange. | Machine subjects differ from Persons; no human MFA. |
| **Application-local authentication** | Local password/session, fallback admin sign-in. | Can bypass IdP/SSO if not monitored separately. |

### 3.1. Do not let a single source create blind spots

In an SSO environment, an application might still support **local admin fallback**. IdP sign-in logs will show nothing, yet a local admin can still enter the app. Maintain an inventory of **authentication paths**: normal paths, break-glass, LDAP/legacy, API/service principals, and fallback routes.

### 3.2. Weight authority by source

An authentication event may arrive from a third-party system; assertions like `username`, `sourceIp`, and `deviceName` must be evaluated for **trustworthiness and spoofability** by source. A trusted reverse proxy log differs completely from an `X-Forwarded-For` header sent from the Internet if the proxy has not sanitized headers.

## 4. Classifying authentication event types

Do not collapse every activity into `LOGIN_SUCCESS` or `LOGIN_FAILURE`.

| Event category | Illustrative event types | Meaning |
| --- | --- | --- |
| **Flow lifecycle** | `AUTH_FLOW_STARTED`, `AUTH_FLOW_ABORTED`, `AUTH_FLOW_TIMED_OUT`. | Authentication flow starts, stops, or times out. |
| **Primary credential** | `PRIMARY_AUTH_VERIFIED`, `PRIMARY_AUTH_FAILED`. | First factor proof checked. |
| **MFA** | `MFA_CHALLENGE_ISSUED`, `MFA_VERIFIED`, `MFA_DENIED`, `MFA_EXPIRED`. | Distinguishes sending challenge from confirmation. |
| **Passwordless** | `PASSKEY_ASSERTION_VERIFIED`, `AUTHENTICATOR_ERROR`. | Verifies an authenticator response. |
| **Certificate** | `CLIENT_CERT_VERIFIED`, `CLIENT_CERT_REJECTED`. | Certificate/PKI-based authentication. |
| **Federation** | `ASSERTION_ACCEPTED`, `ASSERTION_REJECTED`, `FEDERATION_ERROR`. | IdP/SP or OP/RP accepts/processes result. |
| **Final authentication** | `AUTHENTICATION_SUCCEEDED`, `AUTHENTICATION_FAILED`. | Final result per issuer/app policy. |
| **Policy enforcement** | `CONDITIONAL_ACCESS_DENIED`, `STEP_UP_REQUIRED`. | Denied due to posture/risk/assurance. |
| **Account defense** | `ACCOUNT_LOCKED`, `RISK_CHALLENGE_TRIGGERED`. | Controls against credential stuffing/risk. |
| **Session** | `SESSION_CREATED`, `SESSION_REVOKED`, `SESSION_EXPIRED`. | Linked, yet not every event is a login. |
| **Token** | `TOKEN_ISSUED`, `REFRESH_REUSED`, `TOKEN_REVOKED`. | Token issuance, reuse, or revocation events. |
| **Recovery** | `PASSWORD_RESET_COMPLETED`, `FACTOR_RESET_COMPLETED`. | Authentication factor changes; require heightened monitoring. |
| **Emergency** | `BREAK_GLASS_AUTHENTICATED`, `EMERGENCY_SESSION_STARTED`. | Emergency path with dedicated post-use audit requirements. |

**These event names are an illustrative taxonomy**, not a mandatory standard across OAuth, SAML, WebAuthn, or SIEMs. Real systems must document mappings from native events to a normalized schema without discarding useful raw event references.

### 4.1. Multi-step flows must not be counted multiple times as logins

An authentication flow may generate `PRIMARY_AUTH_VERIFIED`, `MFA_VERIFIED`, and `AUTHENTICATION_SUCCEEDED`. Reporting successful login counts should count **final successful flows** by a unique key, never summing all three events.

### 4.2. Absence of a final event does not default to failure

A flow with `AUTH_FLOW_STARTED` and no terminal event may mean the user closed the tab, lost connectivity, hit a provider error, lost telemetry, or exhibited suspicious activity. After a reasonable wait window, assign `UNKNOWN`/`ABANDONED`/`INCOMPLETE` per policy rather than assuming `INVALID_PASSWORD`.

## 5. Minimum schema for an authentication event

A good authentication log requires **event identification, timestamps, source, subject, method, outcome, context, and trace**.

| Field group | Example fields | Why it matters |
| --- | --- | --- |
| **Event identity** | `eventId`, `eventType`, `schemaVersion`. | Prevents double-counting and manages versioning. |
| **Time** | `eventTime`, `observedAt`, `ingestedAt`. | Distinguishes when it occurred vs. when received. |
| **Source** | `sourceSystem`, `issuerId`, `tenantId`. | Namespace, trust, and ownership. |
| **Principal** | `subjectId`, `accountId`, `principalType`. | Identifies which human or machine actor. |
| **Identity mapping** | `personId`, `engagementId` or `workloadId`. | Correlates JML and owners when sources are trusted. |
| **Authentication** | `authMethod`, `factors`, `authStrength`. | Method and assurance actually achieved. |
| **Outcome** | `outcome`, `reasonCategory`, `providerCode`. | Distinguishes success/denial/error. |
| **Flow/session** | `authFlowId`, `requestId`, `sessionRef`. | Joins steps and traces sessions. |
| **Application** | `clientId`, `relyingPartyId`, `resourceId`. | Identifies the system receiving the outcome. |
| **Network** | `sourceIp` or network reference, `userAgentCategory`. | Risk analysis, subject to trust limits. |
| **Device** | `deviceId`, `deviceEvidenceRef`, `postureState`. | Binds endpoint context from trusted sources. |
| **Risk/policy** | `riskLevel`, `policyId`, `policyVersion`. | Explains why a challenge/deny happened. |
| **Assurance** | `correlationConfidence`, `sourceIntegrityRef`. | Evaluates confidence in conclusions. |

Not every event needs to store **full IP addresses, verbatim user-agents, or exact coordinates**; choose minimal attributes matching purpose, security, and regulations. For investigations, sensitive fields can reside in a **deeply access-controlled store** while dashboards use reduced-detail views.

### 5.1. Illustrative JSON example: completed login

~~~json
{
  "schemaVersion": "auth-event-v1",
  "eventId": "evt-auth-20261201-00042",
  "eventType": "AUTHENTICATION_SUCCEEDED",
  "eventTime": "2026-12-01T08:12:09+07:00",
  "ingestedAt": "2026-12-01T08:12:11+07:00",
  "sourceSystem": "corporate-idp",
  "issuerId": "https://idp.example.invalid/tenant-a",
  "tenantId": "tenant-a",
  "principalType": "HUMAN",
  "accountId": "acct-01042",
  "subjectId": "sub-idp-1042",
  "personId": "person-1042",
  "engagementId": "EMP-5812",
  "identityMappingConfidence": "AUTHORITATIVE",
  "authFlowId": "flow-00771",
  "requestId": "req-8801",
  "clientId": "finance-portal",
  "authMethods": ["PASSWORD", "WEBAUTHN"],
  "authStrength": "POLICY_REQUIRED_FACTORS_MET",
  "outcome": "SUCCESS",
  "riskLevel": "LOW",
  "policyId": "workforce-signin-policy",
  "policyVersion": "v7",
  "deviceId": "device-ref-101",
  "deviceEvidenceRef": "mdm-posture-881",
  "sessionRef": "sess-ref-00912",
  "sourceIpClass": "CORPORATE_EGRESS",
  "traceId": "trace-idp-8801"
}
~~~

**This example is entirely synthetic**; field names are not a universal standard across all IdPs. The `example.invalid` domain is strictly illustrative, not a live service. IDs are references only, not real tokens or personal accounts.

### 5.2. JSON example: failure without secrets

~~~json
{
  "schemaVersion": "auth-event-v1",
  "eventId": "evt-auth-20261201-00043",
  "eventType": "AUTHENTICATION_FAILED",
  "eventTime": "2026-12-01T08:12:14+07:00",
  "sourceSystem": "corporate-idp",
  "tenantId": "tenant-a",
  "principalType": "HUMAN",
  "accountRef": "acct-pseudonym-9f1",
  "authFlowId": "flow-00772",
  "authMethod": "PASSWORD",
  "outcome": "DENIED",
  "reasonCategory": "INVALID_CREDENTIAL_OR_UNKNOWN_ACCOUNT",
  "sourceNetworkRef": "network-class-447",
  "policyVersion": "v7",
  "traceId": "trace-idp-8802"
}
~~~

In many scenarios **do not confirm to the client whether an account exists**, preventing user enumeration. Internal logs can retain finer classification when needed and protected, yet **must never contain submitted passwords**, even wrong ones.

## 6. Identity correlation: Subject, Account, Person, and Engagement

To answer IAM questions, separate:

~~~text
Person
  └── Engagement E1 (Employee)
        ├── IdP account A
        ├── Application local account B
        └── Privileged account C

Person may have a new Engagement E2 upon rehire.
Device D has its own identity; session S binds to account/issuer.
Workload W has a principal distinct from human accounts.
~~~

### 6.1. Safe join keys

| Key | Purpose | Note |
| --- | --- | --- |
| **Person ID** | Identifies the human across multiple accounts when mapping is verified. | Never infer from display name/email. |
| **Engagement ID** | Identifies employment/contract relationship per JML. | Rehire may create a new Engagement. |
| **Issuer + Subject** | OIDC principal within a specific namespace. | `sub` lacks global meaning without `iss`. |
| **Directory object ID/SID** | Identity within directory scope. | Separate namespace and lifecycle per directory. |
| **Account ID** | Local/PAM/SaaS account. | One Person can have many accounts. |
| **Session reference** | Specific session or session family. | Never store raw cookie/session secrets. |
| **Device ID + issuer/tenant** | Device/attestation context. | Can be re-enrolled or reassigned. |
| **Workload/Service principal ID** | Machine subject, owner/team. | Never bind to a Person merely because they created it. |

### 6.2. Why email, IP, and hostname are insufficient

Emails can change or be recycled; IPs share NAT/VPN/proxies; hostnames can collide or be spoofed; secondary admin accounts may belong to the same Person. Correlate using **authoritative sources, immutable/stable IDs, tenants, and effective times**, recording confidence levels.

### 6.3. Uncertain correlation

When a local account cannot be confidently mapped to a Person, set:

~~~text
identityCorrelation = UNRESOLVED
accountRef          = local-admin-42
ownerStatus         = UNKNOWN
triageOwner         = application-security
~~~

Never assign that log to whoever currently holds an email resembling the account name. **`UNKNOWN` is a governance signal**, not data allowed to be ignored.

## 7. Time in logs: `eventTime`, `observedAt`, `ingestedAt`

A log has at least three timestamps that may differ:

| Field | Meaning | Risk when conflated |
| --- | --- | --- |
| **eventTime** | When the event actually occurred per source clock. | Source clock skew. |
| **observedAt** | When a sensor/gateway observed the event. | Buffering or delay at source. |
| **ingestedAt** | When the collector/SIEM received the record. | Pipeline/network delay. |

### 7.1. Late-arriving log example

~~~text
08:00  HRIS: Leaver effectiveAt.
08:05  IdP: Authentication attempt after Leaver.
08:10  SIEM receives 08:05 IdP log.
08:15  SIEM receives 08:00 HRIS event.
~~~

If dashboards sort by `ingestedAt`, they may display the login before the Leaver, even though **Leaver `effectiveAt` was earlier**. When investigating JML, use **event time/effective time from authoritative sources**, plus ingest-lag notes, never relying solely on SIEM arrival order.

### 7.2. Timezones and UTC

Use timestamps with explicit timezone/offset, e.g., `2026-12-01T08:12:00+07:00` or its UTC equivalent, synchronize source clocks, and alert on clock drift. Do not force every product to display local time; **normalization rules must be consistent and reproducible**.

### 7.3. Distributed event ordering

An OIDC/SAML flow crosses multiple servers, queues, and retries. Exact ordering cannot be inferred from timestamps differing by a few milliseconds. Where needed, reconstruct using `flowId`, `requestId`, `sequence`, `sourceVersion`, causal references, and business preconditions. For late events, update versioned **findings** without deleting original events.

## 8. Outcomes and failure reasons must be consistent

### 8.1. Outcome model

~~~text
SUCCESS       = step or flow confirmed successful.
DENIED        = request denied per credential/policy.
CHALLENGED    = additional step needed, no final outcome yet.
CANCELLED     = actor/app actively canceled when observable.
TIMED_OUT     = flow/challenge expired.
ERROR         = technical/infrastructure/protocol error.
INDETERMINATE = insufficient data to conclude.
~~~

**Choose outcomes matching event granularity.** `MFA_CHALLENGE_ISSUED` may carry `CHALLENGED`, while the same auth flow later emits `AUTHENTICATION_SUCCEEDED`. That is not a contradiction.

### 8.2. Reason taxonomy

| Reason category | Concrete examples | Recommended action |
| --- | --- | --- |
| **INVALID_CREDENTIAL** | Invalid password, passkey assertion, or certificate. | Analyze source, counts, account cohort. |
| **ACCOUNT_DISABLED/EXPIRED** | Leaver, contractor end date, disabled account. | Check JML `effectiveAt` and local bypass paths. |
| **ACCOUNT_LOCKED** | Policy lockout after repeated attempts. | Check brute force and user impact. |
| **MFA_NOT_COMPLETED** | Push denied/expired or user did not confirm. | Do not conflate with wrong password. |
| **DEVICE_NONCOMPLIANT** | MDM/EDR posture failed. | Check freshness, policy, remediation. |
| **CONDITIONAL_ACCESS_DENIED** | Context/risk/tenant insufficient. | Check policy version, exceptions. |
| **FEDERATION_VALIDATION_FAILED** | OIDC/SAML issuer/audience/signature mismatch. | Investigate config/trust or suspicious events. |
| **TOKEN_EXPIRED/REVOKED** | API rejects bearer/session. | Check token/session, do not call it a bad-password login. |
| **PROVIDER_UNAVAILABLE** | IdP, MFA, directory outage. | Alert SRE/Identity Ops, avoid false attack positives. |
| **CLIENT_ABORTED** | App halted flow or missed callback. | Diagnose UX and event flow, do not infer intent. |
| **UNKNOWN** | Cause unclear due to missing evidence. | Record data-quality gap and triage. |

### 8.3. Retain provider codes while normalizing safely

Keep `rawProviderCode` or controlled references for support debugging alongside a shared `reasonCategory`. Never pass raw error messages containing passwords, HTTP Authorization headers, tokens, or private data straight to SIEM.

## 9. MFA logging: challenges, factors, and assurance

An MFA flow may include:

~~~text
AUTH_FLOW_STARTED
  -> PRIMARY_AUTH_VERIFIED
  -> MFA_CHALLENGE_ISSUED
  -> MFA_CHALLENGE_DELIVERED (if provider has evidence)
  -> MFA_RESPONSE_VERIFIED or MFA_DENIED/EXPIRED
  -> AUTHENTICATION_SUCCEEDED or FAILED
~~~

**MFA challenge sent != MFA verified != login succeeded.**

### 9.1. Fields to record

| Field | Meaning | Do not store |
| --- | --- | --- |
| **factorType** | WebAuthn, TOTP, push, SMS, hardware token... | TOTP/SMS/OTP codes. |
| **factorRef** | Pseudonymized/masked reference ID. | Seeds/secrets or unnecessary public PII. |
| **challengeId/flowId** | Correlates challenge to response. | Challenge/session secrets. |
| **challengeIssuedAt/respondedAt** | Latency, timeouts, spam patterns. | Raw sensitive payloads. |
| **outcome** | `APPROVED`, `DENIED`, `EXPIRED`, `CANCELLED`. | Claiming "success" just because push delivered. |
| **authStrength/assurance** | Policy level satisfied. | Claiming phishing-resistant if factor does not qualify. |
| **risk/context** | Unknown device, impossible travel signal, policy challenge. | Unnecessary precise geolocation. |

### 9.2. MFA fatigue / push bombing

A user receiving repeated pushes may tap Approve by mistake or under pressure. Investigative indicators include:

- Unusual spike in challenges/pushes to the same account/factor.
- Sequence of multiple `DENIED`/`EXPIRED` followed by one `APPROVED`.
- Changed network/device source within a short time window.
- Sensitive actions, new factor enrollment, or session changes right after Approval.

**A single approval does not prove the real user intentionally approved it.** Correlate device/risk, token issuance, resource actions, and user feedback via proper response procedures.

## 10. Passkeys/WebAuthn and phishing-resistant authentication logs

With WebAuthn, the server sends a challenge and verifies the assertion from the authenticator. Authentication logs should record **protocol verification outcomes** and policy context without logging sensitive raw authenticator data unnecessarily.

### 10.1. Useful fields

- `authenticatorCredentialRef` or a managed/minimized credential ID.
- Verified `rpId`/relying party namespace.
- `challengeFlowRef` and freshness.
- `userVerificationResult` when checked per policy.
- `signatureVerificationResult` and credential status.
- `authenticatorClass` or assurance level if supported by policy.
- `failureReason` such as invalid signature, challenge mismatch, or credential revoked.

**Do not treat every "passwordless" method as having equal assurance.** For example, passkey usage, user verification, and phishing resistance depend on the specific flow and policy enforced.

### 10.2. Attestation does not equal overall device posture

WebAuthn authenticator attestation, when used, speaks to authenticator properties or origin within attestation scope; **it does not verify the laptop OS is compliant**. If policy requires device trust, correlate with UEM/MDM/EDR or corresponding platform evidence.

## 11. Certificates, Kerberos, LDAP, SSH, and non-browser authentication

Not every authentication event originates from an HTML login form.

| Method/source | Worth logging | Common mistake |
| --- | --- | --- |
| **mTLS/X.509** | Client identity, issuer, cert ref, validation/revocation result, target. | Logging raw private keys or treating valid cert as authorization. |
| **Kerberos** | Ticket request/validation result, principal, service, domain/realm, reason. | Treating ticket issuance as approval for all resource access. |
| **LDAP bind** | Bind identity, auth method, source/target, result, error code. | Logging bind passwords or overly broad full DNs. |
| **SSH** | Principal/key ref, source, host, auth result, session ref. | Logging only username without key/host/owner mapping. |
| **RDP/OS local login** | Logon type, account, host, result, session/logoff. | Failing to distinguish interactive vs. service logons. |
| **Cloud STS/assume-role** | Service/workload principal, trust, role, session duration, outcome. | Treating role assumption as a human MFA login. |

### 11.1. Machine authentication can occur continuously

A service may use mTLS to authenticate thousands of connections per minute. Do not count every handshake as a human sign-in. Analyze by **principal type, credential type, workload owner, service identity, and baseline**, separating connection events from token/session issuance events.

### 11.2. A non-expired certificate does not prove validity

In certificate validation logs, distinguish **trusted chain, proper EKU, NotBefore/NotAfter, revocation status, and hostname/SAN or principal binding** per mechanism used. A successful TLS handshake does not prove the subject is authorized for business operations.

## 12. SSO federation: linking IdP and application logs

An SSO flow traverses multiple systems; investigations must follow **issuer → RP/SP → app session → API**.

### 12.1. OIDC

Typical milestones:

~~~text
RP sends authorization request
IdP begins auth flow
User authenticates / MFA checks
OP issues authorization response/code
RP exchanges code (if flow uses token exchange)
RP validates ID token + issuer/audience/nonce...
RP creates local session
Resource server validates access token for API
~~~

**Never log raw authorization codes, access tokens, refresh tokens, or ID tokens** into dashboards, traces, or tickets. Instead record **flow ID, safe token issuance reference/`jti`, issuer/audience, `clientId`, timestamp, and validation outcome**.

### 12.2. SAML

Track:

- AuthnRequest reference and SP/IdP metadata version if needed.
- Assertion issuance/validation outcome.
- Issuer, Audience, Recipient/Destination, and time conditions as metadata.
- Signature/certificate verification result.
- NameID/subject mapping reference (without exposing unnecessary raw PII).
- SP session creation and SSO logout/SLO when used.

**IdP assertion issued ≠ SP session created.** If the SP rejects an assertion due to audience mismatch, an event must exist at the SP; looking only at IdP success logs misses login failures.

### 12.3. Correlating without storing secrets

Use `authFlowId`, `requestId`, `traceId`, `stateRef`, `assertionRef`, or `providerEventId` with data-masking policies. **Do not log raw OAuth `state`/`nonce` if used in flow protection carrying secret/binding value**; use non-disclosing reference IDs.

### 12.4. Post-SSO sessions are a separate layer

A user authenticates at the IdP at 09:00; the app creates a cookie session valid until 17:00. At 13:00, the IdP account is disabled. If the SP lacks session revocation, the app cookie may remain active. Thus, authentication logs must link with **IdP disable events, SP session lifecycles, API authorization, and revocation verification**.

## 13. Correlating authentication logs with session management

Authentication logs typically open an access chain, yet **sessions outlive a single authentication**. A user can hold a session across many requests, token refreshes, or applications.

### 13.1. Session events to link

| Event | Milestones to store | Meaning |
| --- | --- | --- |
| **AUTHENTICATION_SUCCEEDED** | `authenticatedAt`, auth flow, method/assurance. | User passed authentication per policy. |
| **SESSION_CREATED** | `sessionRef`, `createdAt`, `absoluteExpiresAt`. | Application established a session. |
| **SESSION_USED** | Time, app/resource, source context. | Request used the session. |
| **SESSION_STEP_UP** | Factor, assurance, outcome, time. | Added assurance for an operation. |
| **TOKEN_REFRESHED** | `familyRef`, `tokenRef`, time, policy result. | Issued a new token, **not a new login**. |
| **SESSION_REVOKED** | Reason, `requestedAt`, `effectiveAt`, actor/system. | Revocation request or action occurred. |
| **SESSION_EXPIRED** | `IDLE`/`ABSOLUTE`/token reason, time. | Deadline reached or session marked expired. |
| **RESOURCE_ACCESS_DENIED** | PEP, app/action, session/token reference. | Evidence access was not enforced at target. |

### 13.2. Absolute timeouts and log semantics

Suppose a session has an absolute deadline at 17:00:

~~~text
09:00  AUTHENTICATION_SUCCEEDED
09:00  SESSION_CREATED (absoluteExpiresAt=17:00)
16:59  RESOURCE_ACCESS_ALLOWED
17:00  SESSION_EXPIRED_ABSOLUTE
17:01  RESOURCE_ACCESS_DENIED (session-ref matching)
~~~

A `SESSION_EXPIRED_ABSOLUTE` event in a store **does not prove** every API has already rejected associated tokens. **PEP denial** or evidence bounding token lifetimes within system assurance scope is required.

### 13.3. One person may hold multiple sessions

Logging out of one browser may revoke only one session, while IdP SSO cookies, mobile refresh families, and other app sessions stay alive. Upon user **logout all**, security incidents, or Leaver:

- Correlate all `sessionRef`/`tokenFamilyRef` belonging to the right principal/tenant.
- Track revocation commands and outcomes separately per provider.
- Detect sessions remaining usable past deadlines/events.
- Never log raw tokens while tracing.

### 13.4. Distinguishing fresh logins from silent SSO

An RP redirecting to the IdP and receiving a successful callback does not necessarily mean the user just entered a password. Capture `authenticationTime`, `sessionCreationTime`, and actual auth method when provided by the source. Never count every SSO redirect/callback as "user just performed MFA."

## 14. Authentication logs in Joiner–Mover–Leaver

Combined with **HRIS, IAM/IGA, IdP, SSO, SCIM, and applications**, authentication logs become tools to verify **effective lifecycle access**, not merely login counts.

### 14.1. Joiner: starting too early or missing expected access

For example, an employee has `startDate` Dec 01, yet an account is pre-provisioned Nov 28:

| Situation | What to observe | Conclusion |
| --- | --- | --- |
| Preboarding login to restricted portal. | Auth event, app, purpose, policy, `effectiveAt`. | May be valid if policy allows. |
| Successful login to production app before start date. | Auth, app session, resource action, role, and identity mapping. | Check eligibility; do not assume valid. |
| Login denied as not yet ACTIVE. | `ACCOUNT_NOT_YET_ACTIVE`, `clientId`, policy version. | Likely proper control, not necessarily an incident. |
| Widespread login failures after start date. | Account status, IdP/SCIM sync, errors. | Possibly provisioning/HRIS failure. |

**Pre-provisioned ≠ Active/Authorized.** Even a successful authentication does not override policies governing relationship start time.

### 14.2. Mover: logging in with old roles and attributes

An employee transfers from SRE to Finance at 13:00:

~~~text
13:00 HRIS Mover effectiveAt
13:01 IGA revoke SRE role, grant Finance role
13:02 IdP logs authentication success with current account
13:03 App API receives cached token with old SRE claim
13:04 App allows production-admin action (unexpected)
~~~

**Authentication success is not the problem itself**, because the employee still works at the company. The risk is **authorization/privileged action after the old role should have ceased**. Link auth logs with token issuance, claim versions, IdP group changes, app-local roles, and PEP decisions.

### 14.3. Leaver: login attempts after termination

One high-value rule:

~~~text
IF subject.engagementState == TERMINATED at eventTime
AND event is authentication attempt/success
THEN correlate identity + application + access path
     verify whether account/session remains usable
     prioritize by risk and observed effective access
~~~

**Not every attempt is a successful breach.** A denied login after Leaver can prove controls blocked properly. Conversely, **`LOGIN_SUCCESS` after Leaver** or allowed app session/API actions require urgent investigation based on severity, source data, and policy.

### 14.4. Leaver verification layers

| Source | What to check | Conclusion not drawable from single log |
| --- | --- | --- |
| **HRIS** | `EffectiveAt`, employee/contractor, Person–Engagement. | Sessions were revoked. |
| **IdP** | Sign-in disabled, auth attempts/successes after end. | App-local logins are always blocked. |
| **SCIM** | User `active=false`, group membership updates. | Cookies/API keys are dead. |
| **Application SP** | Local login/session, token-based auth. | App denies access solely because IdP locked. |
| **PAM** | Privileged accounts/sessions/usage. | Admin rights are gone on direct paths. |
| **API gateway** | Credential usage, access attempts, allow/deny. | All other data sources are also synchronized. |

### 14.5. Rehire and new Engagement

A rehired Person may reuse the same email/UPN, yet a **new Engagement** does not automatically renew old sessions or old role approvals. Correlating `personId` links history when authorized; `engagementId` separates **employment stints E1 and E2**. Never attribute an E1 auth event to E2 merely because of matching emails.

### 14.6. Contractor, partner, and guest identities

Guests/partners may log in via federation, external IdPs, or local guest accounts. Data to evaluate includes **sponsor, tenant, issuer, contract expiry, `invitedAt`, consent/trust, and last successful auth**, within system visibility. Logs should flag **ownerless/expired guest activity** while avoiding guessing internal Persons from external accounts.

## 15. Privileged authentication and emergency/break-glass

Logins to PAM, admin accounts, or emergency access carry different risk levels than ordinary employee portals.

### 15.1. Events to prioritize

- Admin/privileged account login success/failure.
- Step-up and **phishing-resistant MFA** per policy.
- Privileged role activation/eligibility.
- Vault checkout/credential access.
- Break-glass account authentication when normal IdP/PAM is unavailable.
- Privileged session start/end and high-impact actions.
- Local admin logins bypassing SSO.
- Password resets/MFA factor resets for privileged accounts.
- Privileged account sign-ins **after Mover/Leaver**.

### 15.2. Break-glass must not be log-blind

If an emergency mechanism is built to work when the primary IdP fails, maintain a sufficiently reliable independent trail: **incidentId, named actor/checkout, `activationAt`, scope, session reference, alert, action trail, review owner, and post-incident review**. Some components may be offline; buffer/push logs upon recovery and explicitly document evidence gaps.

**Never use emergency accounts to skip authentication monitoring.** If a shared emergency account cannot be bound to an individual by design, treat it as an **attribution gap** requiring compensating controls and risk assessment.

### 15.3. SoD and approval logs

An approver's login log does not prove a request was validly approved. Link:

~~~text
approver authenticated
  -> actor identity + current authority checked
  -> approval decision with request version
  -> provisioning/elevation executed
  -> target privilege verified
  -> privileged actions audited
~~~

A person holding a regular user account and an admin account is still **the same Person** when checking self-approval per policy. Correlate via canonical identity rather than treating two different account IDs as independent proof.

## 16. Workload identities, service principals, and machine authentication

Not all authentication has a human on the other end. A CI/CD pipeline, microservice, scheduler, or cloud agent may use:

- OAuth 2.0 `client_credentials`.
- Workload federation/token exchange.
- mTLS/X.509 client certificates.
- Managed identities/cloud role assumption.
- SSH keys, database service authentication.
- Kubernetes service accounts/platform-issued tokens.

### 16.1. Fields changing by principal type

| Human | Workload |
| --- | --- |
| `personId`, `engagementId`, `accountId`. | `workloadId`, `servicePrincipalId`, `ownerTeam`. |
| MFA/passkey/password methods. | Certificates, token exchanges, client credentials, federated assertions. |
| Device/user sign-in context. | Host/node/namespace/runner context where available. |
| Joiner/Mover/Leaver status. | Deploy/rotate/decommission states, owner transfers. |
| Human sessions and user authorization. | Service token lifetimes, scopes, API authorization. |

### 16.2. Do not label machine token issuance as "employee login"

A workload can mint thousands of tokens per shift. Counting them in human login KPIs creates noise. Analyze `principalType=WORKLOAD`, workload owners, expected cadence, issuers, audiences, scopes, and trust domains separately.

### 16.3. Credentials and owner lifecycles

When an engineer departs (Leaver), a job may still need to run legitimately. **Do not keep the departing person's account alive so the job continues**; migrate to a workload identity with an `ownerTeam`, secret rotation, and least privilege. Authentication logs help detect **PAT/service tokens still used from departed personal accounts**.

### 16.4. Detecting workload anomalies

Indicative signals:

- Service principal accesses a sensitive tenant/resource outside baseline for the first time.
- Old client certificate is still accepted after revocation.
- New token audience/scope outside approved deployments.
- Workload runs from an unfamiliar environment/runner or high-risk host.
- A service account whose owner left the organization without transferring custody.

**Do not automatically treat a workload change as an attack** if it reflects a valid rollout/scale event. Correlate change/deployment context and owners before concluding.

## 17. Device trust and network context in logs

Authentication logs may carry `deviceId`, MDM compliance, EDR risk, `certificateRef`, IP, user-agent, and VPN/ZTNA context. These signals are helpful yet non-equivalent.

| Signal | Can help with | Do not infer |
| --- | --- | --- |
| **Source IP/ASN** | Analyzing network origins, relative location changes. | IP is a device ID or exact physical human location. |
| **User-Agent** | Identifying client types, abnormal shifts. | User-agent cannot be spoofed. |
| **Device ID** | Linking device records if source is trusted. | Client-asserted ID is authenticated. |
| **MDM compliance** | Posture per one policy and snapshot. | Zero malware or uncompromised state. |
| **EDR risk** | Runtime anomaly signals. | No alert = guaranteed safe. |
| **mTLS certificate** | Proof of control over trusted private key. | Current user is authorized for action. |
| **Geo-IP** | Approximating network source region. | Physical location, especially over VPN/proxies. |

### 17.1. Distinguishing original IP from proxies

If systems behind a proxy receive `X-Forwarded-For`, define which proxies are trusted and whether client-supplied headers are stripped. An attacker can send spoofed headers if the app trusts them directly; analytics and logs then become untrustworthy.

### 17.2. Risk changing mid-session

A device was compliant at login, yet EDR flags `HIGH_RISK` 30 minutes later. The initial authentication log **does not turn false**; it still reflects the authentication that happened. Emit additional **device-risk events, session risk changes, and authorization/resource denials/revocations**, linked via session/device references.

## 18. Detection use cases: from signal to investigation

Authentication logs are foundational for risk detection, yet a **detection rule** must clearly define:

- In-scope sources and principal types.
- Conditions, time windows, and justified thresholds.
- Valid denominators/baselines for user or workload cohorts.
- Scenarios causing false positives.
- Ways to raise confidence via MFA, session, endpoint, JML, and resource evidence.
- Severity, owner, response actions, and closure criteria.

### 18.1. Password spraying

**Password spraying** typically tries one or a few common passwords across many accounts to evade per-account lockout thresholds. Indicative signals:

~~~text
time window = W (e.g., configured by Detection Engineering)
source cluster has many INVALID_CREDENTIAL events
distinct target accounts high
attempts per target low or distributed
optional: some accounts reach AUTHENTICATION_SUCCEEDED after attempts
~~~

Never hardcode a universal threshold like "10 errors = attack." Many users after a password rotation or behind a shared egress proxy can generate similar patterns. Correlate **sources, target diversity, devices, auth methods, risk, and user reports**.

### 18.2. Credential stuffing

Credential stuffing tests **leaked or harvested username/password pairs** against login services. Signals may include:

- High failure volume across many accounts from diverse source distributions.
- Small yet notable success ratio within large attempt sets.
- Unusual user-agent/device fingerprints (never sole proof).
- Targeted accounts subsequently changing passwords/factors or accessing unusual data.

Distinguish from password spraying by **attempt distribution patterns across identities, sources, and outcomes**, rather than relying on one reason field.

### 18.3. Single-account brute force

Repeated `INVALID_CREDENTIAL` events for the same account from one or more IPs. Evaluate **account lockouts, rate limits, MFA challenges, compromised password signals**, and user impact. Avoid broad lockouts that allow attackers to inflict **denial of service** on legitimate users.

### 18.4. MFA fatigue / unexpected approvals

Repeated `DENIED`/`EXPIRED` MFA pushes followed by an `APPROVED`, then login from an unfamiliar device, warrants investigation. **Number matching, device binding, and contextual approval**, when available, increase assurance yet do not replace user confirmation evidence.

### 18.5. Impossible travel and anomalous locations

Two logins geographically distant via Geo-IP within a short span can trigger an impossible-travel alert. However, VPNs, corporate proxies, mobile roaming, NAT, or inaccurate Geo-IP can cause false alarms. **Do not use IP geolocation as exact proof of physical location**; combine device/session/network context and user verification.

### 18.6. New device / new authenticator

A login from an unseen device or newly enrolled factor just before privileged actions can signal risk. Yet Joiners, phone upgrades, or laptop replacements are valid reasons. Link with **device enrollment, factor reset approvals, asset assignments, and JML**.

### 18.7. Token/session misuse

Signals:

- Refresh token replay/reuse detected by issuer.
- Invalid issuer/audience tokens or revoked sessions still accepted by APIs.
- Same session reference appearing across two client environments incompatible with the session binding model.
- Access tokens used after Leaver or `LOST` device.
- Privileged sessions outside JIT/absolute deadlines.

Several of these belong to **token/session logs** and cannot be derived from login logs alone.

### 18.8. Federation trust failures

Spikes in `INVALID_SIGNATURE`, `AUDIENCE_MISMATCH`, or `UNKNOWN_ISSUER` may stem from botched certificate rotation or suspicious activity. Inspect **change windows, metadata versions, affected SP counts, and source distributions**; never assume every SAML/OIDC error is an attack.

## 19. Defensive correlation rule examples

### 19.1. Illustrative rule: Leaver authentication success

~~~text
for each auth event e where:
    e.eventType == AUTHENTICATION_SUCCEEDED
    e.principalType == HUMAN

    identity = correlateToAuthoritativeEngagement(e)
    if identity is unresolved:
        reportIdentityMappingGap(e)
        continue

    if identity.terminationEffectiveAt != null
       and e.eventTime >= identity.terminationEffectiveAt:

        risk = evaluate(
            applicationSensitivity(e.clientId),
            privilegedAccount(e.accountId),
            deviceTrust(e.deviceId),
            subsequentResourceAccess(e.sessionRef),
            knownTerminationPropagationWindow()
        )
        openAlertWithEvidenceAndOwner(e, identity, risk)
~~~

**This is pseudocode for a SIEM/correlation pipeline**, not runnable production code. Real environments must handle **late events, identity correlation uncertainty, timestamp skew, app-local users, and approved exceptions**. Never label an event "confirmed abuse" from an auth event alone without resource evidence.

### 19.2. Pseudocode for detecting MFA anomalies

~~~text
for each human account over configured time window:
    challenges = verifiedSourceMfaEvents(account)
    if repeatedDeniedOrExpired(challenges)
       and followedByApproval(challenges):

        correlate:
            authenticated session
            client/device changes
            privileged actions and factor resets
            user-reported suspicious prompts

        prioritize by effective access and asset criticality
        createAlertWithoutStoringRawOtpOrToken()
~~~

### 19.3. Never let detection rely on a self-declared field

If a rule depends entirely on a client-supplied IP in an unauthenticated header, an attacker can skew correlation. Use **trusted edge/network metadata** or mark data provenance. Regardless of source log diversity, always know which fields are **provider-observed** vs. **user-supplied**.

## 20. Log collection: pipeline architecture

~~~mermaid
flowchart TD
    IDP["IdP / Directory / MFA"] --> COL["Collectors / Authenticated ingestion"]
    SSO["OIDC / SAML RPs / SPs"] --> COL
    PAM["PAM / Break-glass"] --> COL
    APP["Applications / APIs / VPN"] --> COL
    M2M["Workload identity / Cloud STS"] --> COL
    COL --> RAW["Protected source events<br/>immutable references"]
    COL --> NORM["Schema validation<br/>normalization + redaction"]
    NORM --> ENR["Identity/JML mapping<br/>device + session + resource context"]
    ENR --> SIEM["SIEM / detection<br/>correlation + alert"]
    SIEM --> IR["Triage / IR / IAM Operations"]
    ENR --> AUD["Auditable query store<br/>retention + controlled access"]
    IR --> FIX["Revoke / containment<br/>readback + verify"]
    FIX --> SIEM
~~~

### 20.1. Steps

1. **Source onboarding:** catalog monitored IdPs, MFA, SPs, local auth, PAM, and cloud principals.
2. **Authenticated transport:** use secure channels, authorize producers, prevent cross-tenant spoofing.
3. **Validation:** schema, event ID, timestamp, source ID, outcome; never drop error events.
4. **Redaction:** strip secrets/raw headers/excess PII prior to replicating logs.
5. **Normalization:** map to a shared taxonomy while preserving references to source events.
6. **Enrichment:** join JML/owner/device/role/app data with timestamps and `sourceVersion`.
7. **Detection/correlation:** produce findings with rule version, evidence, and uncertainty.
8. **Retention/audit:** protect integrity, access policies, durations, deletion, and audit access.
9. **Incident/feedback loop:** use investigation findings to refine rules, mappings, and source quality.

### 20.2. Raw and normalized data must preserve semantics

Two providers may use `success` differently: one reports **password verified**, another **full flow completed**. Normalizing both to `AUTHENTICATION_SUCCEEDED` creates false assurance. Retain `eventStage`, `sourceOutcome`, or sufficiently granular taxonomies, plus protected originals when needed for investigation.

### 20.3. Preventing producer event spoofing

When an ingestion API accepts logs from many apps, authenticate **log producer identity**, enforce tenant/source bindings, and prevent an app from emitting fake `IdP_AUTH_SUCCESS` events on behalf of the real IdP. Signed log records or transport integrity, source-to-schema permissions, and provenance boost trustworthiness.

## 21. At-least-once delivery, deduplication, and event ordering

Log pipelines typically prioritize **not dropping events**; hence events can be redelivered.

### 21.1. Never count retries as new logins

Suppose the IdP emits `eventId=E-100`, and the collector receives it twice due to retries. Without deduplication, dashboards could count **two `AUTH_SUCCESS` events**.

~~~text
deduplication key = sourceSystem + tenantId + providerEventId
if providerEventId absent:
    use a documented fallback with collision/false-dedup risk noted
~~~

Never assume every vendor provides globally unique `eventId`s; fallbacks must have bounded time scopes and avoid accidentally merging two real logins.

### 21.2. Late-arriving events

An `MFA_APPROVED` event may arrive before `MFA_CHALLENGE_ISSUED` due to queueing and lag. Correlation needs **windowing, event-time semantics, watermarks/late-event policies, or finding-update mechanisms**. Never invert outcome meanings because of odd ingest ordering.

### 21.3. When sources go down or lose logs

During an IdP outage, zero login failures in SIEM does not mean "nobody tried logging in." Detect:

- Producer heartbeats/health and `lastEventTime`.
- Expected event volume relative to traffic/auth activity.
- Connector lag, API polling errors, or rate limits.
- Dropped pagination pages, schema/version changes.
- Gaps in a single tenant or application group.

**Silence from a source is not proof of absence of attacks.** Record telemetry as `degraded`/`unknown` and notify owners.

## 22. Do not log secret authentication material

Authentication logging must keep **events investigable** without turning logs into credential caches for attackers to harvest.

### 22.1. Data that must never appear verbatim in regular logs

- Correct or incorrect passwords, old/new passwords, and security answers.
- TOTP seeds, OTP/SMS codes, recovery codes, or push approval secrets.
- Access tokens, refresh tokens, ID tokens, raw session cookies, bearer headers.
- OAuth authorization codes, `client_secret`, API keys/PATs, private keys.
- Full SAML assertions, OIDC token responses, or WebAuthn private credentials.
- Raw HTTP `Authorization` or credential headers, even on login failures.
- Recovery links, reset tokens, magic links, or email verification tokens.

### 22.2. What to log instead

| Do not log | Log instead |
| --- | --- |
| Raw access token | Token issuance/reference ID, safely designed security hash or safe `jti`, issuer/audience/expiry. |
| Raw cookie | Session reference, lifecycle state, `createdAt`, revocation reason. |
| Password value | Credential verification outcome, reason category. |
| OTP/magic-link content | Challenge/flow reference, factor type, and outcome. |
| Private key | Certificate/key metadata reference, fingerprint per security policy. |
| Full user profile | Stable subject/account reference and minimal allowed attributes. |
| Full sensitive HTTP request | Endpoint/action/response outcome and redacted request trace ID. |

**Hashing alone does not make a string harmless.** Directly hashing a low-entropy token, an email address, or an observable secret can enable correlation or reverse-lookup risks. Using hashing/HMAC/tokenization requires a threat model, key management, and separate access policies.

### 22.3. Be careful when logging errors

An exception in authentication middleware can inadvertently dump the entire request body, headers, query string, or callback URL. Before sending error stacks/contexts to SIEM:

1. Specify loggable fields via an **allowlist**.
2. Redact or strip potentially secret fields.
3. Scrub nested fields, query parameters, exception causes, and serialized objects.
4. Audit framework/code settings that auto-log requests/responses in `DEBUG`.
5. Test failure cases containing secrets to confirm logs do not leak them.

**Hiding messages shown to users is not enough**; secrets can still leak through metrics, traces, reverse proxies, or audit sinks.

## 23. Protecting personal data, retention, and viewing permissions

Authentication logs reveal **work habits, devices, network origins, account status, MFA factors, and resource access activity**. This constitutes privacy-risk data even without passwords.

### 23.1. Governance principles

| Principle | Application to authentication logging |
| --- | --- |
| **Purpose limitation** | Use strictly for defined security, IAM audit, and ops; never repurpose arbitrarily. |
| **Data minimization** | Keep only fields needed for detection and tracing. |
| **Role-based access** | SOC, Identity Ops, Application Owners, and Audit have distinct viewing scopes. |
| **Tenant/subject isolation** | Users of one tenant cannot view logs of another tenant. |
| **Encryption** | Protect transport and storage, manage key access. |
| **Retention/deletion** | Periods per purpose, risk tier, policy, and applicable obligations. |
| **Access auditing** | Log sensitive queries/exports and logging config changes. |
| **Integrity preservation** | Detect tampering/deletion or log gaps. |
| **Controlled sharing** | Use pseudonymization/redaction and approvals when exporting. |

### 23.2. No single universal retention period

Depending on laws, standards, system types, and purposes, organizations need differing retention periods. Never state "all authentication logs must be kept 90 days/1 year/7 years" as a universal rule. Define:

- **Fast query tier (hot)** for detection/incidents.
- **Longer storage tier (cold)** if needed for investigations or audits.
- **Legal hold/incident preservation** per authorized process.
- **Deletion/anonymization after purpose expires**, including backups and data lakes where in scope.
- **Access logs of the SIEM itself** to curb data misuse.

### 23.3. Geolocation and device fingerprints

Precise GPS locations of all employees are unnecessary just to detect anomalous logins. Coarse Geo-IP may suffice with recorded uncertainty. Device fingerprinting carries privacy risks; use only purposeful, lawful signals governed by policy.

### 23.4. Tiered report access

- **Executive dashboards:** rates, trends, aggregate risks, no detailed PII.
- **Application owners:** events for apps and subjects they manage.
- **Identity/SOC:** drill-down per investigative duties and granted permissions.
- **Internal audit:** read necessary evidence without rights to alter raw logs.
- **Data subject/service owner requests:** handled through dedicated workflows without exposing out-of-scope logs.

## 24. Integrity, tamper detection, and chain of custody

Authentication logs hold audit value when an organization can prove **where events came from, that they were not altered unauthorizedly, and that extraction/movement was controlled**.

### 24.1. Commonly used measures

- **Write-once/append-only controls** or modification/deletion locks where needed.
- **Producer authentication** and transport integrity.
- **Separation of duties:** application admins cannot delete logs investigating themselves.
- **Restricted administrative actions** with independent SIEM/storage auditing.
- **Cryptographic integrity**: hashing/chaining/signing when required by the threat model.
- **Time synchronization** and source/ingest timestamps.
- **Access history** for search, export, retention overrides, and deletion.
- **Backups/replication** protected and restore-tested.
- **Gap detection** when collectors or sources stop emitting logs.

### 24.2. Illustrative hash chain

~~~text
eventHash[i] = HASH(
    canonicalEvent[i]
    || eventHash[i-1]
    || sourceIdentity
)
~~~

A hash chain helps **detect modifications, deletions, or reordering within a trusted-anchored chain**, yet does not by itself prove:

- The source system told the truth in the original event.
- No events were dropped prior to entering the chain.
- Source timestamps are accurate.
- An adversary controlling both storage and trust anchors could not rebuild a new chain.

Stronger assurance requires **trusted anchoring, signatures/key management, independent copies, completeness verification, and governance**, as warranted.

### 24.3. Chain of custody during investigation

When logs become incident evidence, record:

1. Source, collecting person/process, time, and query.
2. Data scope, filters, and time window.
3. Integrity/digest checks at export time if applicable.
4. Storage location, access rights, and all handoffs.
5. Supplemental notes/updated interpretations (never deleting originals).

**Investigation files may revise conclusions when new evidence arrives**, but original authentication events should never be silently altered to fit a hypothesis.

## 25. Data completeness: source inventory and coverage

One cannot claim "no unauthorized logins occurred" if many apps do not emit logs or emit only successes.

### 25.1. Multi-dimensional coverage checks

| Dimension | Question |
| --- | --- |
| **Applications** | Are all in-scope apps monitored for both local and SSO logins? |
| **Identity providers** | Are multiple IdPs, external federations, or tenants unintegrated? |
| **Principal types** | Are human, privileged, guest, and workload events separated? |
| **Event outcomes** | Are successes, failures, challenges, timeouts, provider errors, and tokens complete? |
| **Device/network** | Which sources lack device context or trusted IPs? |
| **Time coverage** | Do collectors run 24/7 and detect log gaps? |
| **Authentication paths** | Are break-glass, local admin, SSH/RDP/VPN/legacy missed? |
| **Lifecycle identity mapping** | How many events join cleanly to Person/Engagement or workload owner? |
| **Retention** | Is data queryable across the required investigation window? |

### 25.2. "No events" has multiple meanings

~~~text
NO_EVENTS_DUE_TO_NO_AUTH_ACTIVITY
NO_EVENTS_DUE_TO_SOURCE_OUTAGE
NO_EVENTS_DUE_TO_COLLECTOR_FAILURE
NO_EVENTS_DUE_TO_FILTER_DROPPED
NO_EVENTS_DUE_TO_RETENTION_EXPIRED
UNKNOWN
~~~

Only the first indicates **zero activity**; all others represent **data quality/telemetry risks**, never proof of security.

### 25.3. Suggested source inventory

~~~yaml
# Illustrative metadata, not a specific SIEM product config.
sourceId: corporate-idp-tenant-a
systemOwner: identity-operations
principalTypes: [HUMAN, SERVICE]
eventTypes:
  - AUTHENTICATION_SUCCEEDED
  - AUTHENTICATION_FAILED
  - MFA_CHALLENGE_ISSUED
  - MFA_VERIFIED
deliveryMode: API_POLLING
schemaVersion: auth-event-v1
expectedHeartbeat: true
sourceTimeZone: UTC
lastDataQualityReview: "2026-12-01"
evidenceHandlingPolicy: identity-audit-v3
~~~

If a source **does not support MFA logs**, do not add `MFA_VERIFIED` to its list just to make a dashboard look complete. Document the capability gap and evaluated compensating measures.

## 26. Error handling and observability of the log pipeline itself

### 26.1. Errors to alert on

| Situation | Impact | Response |
| --- | --- | --- |
| **IdP API rate limit** | Delayed logs or dropped pages. | Backoff, cursor/checkpoint, gap detection. |
| **Collector credential expired** | Data collection stops. | Owner alert, service credential rotation, health check. |
| **Schema change** | Parser drops outcome fields. | Schema version monitoring and quarantine invalid records. |
| **Clock skew** | Corrupted JML/attack timelines. | Time skew alert, trusted time sources. |
| **Duplicate delivery** | Inflated login failure/success counts. | Provenance-aware deduplication keys. |
| **Partial outage** | One tenant loses logs. | Tenant-level heartbeat/volume detection. |
| **Sensitive field leakage** | Tokens/PII appear in logs. | Containment, access restriction, deletion/rotation per incident process. |
| **Search index failure** | SIEM queries miss records while raw store holds them. | Separate ingest success from query availability. |
| **Faulty retention job** | Logs deleted prematurely. | Audit retention controls, restore if authorized. |
| **Alert engine failure** | Logs arrive without firing alerts. | Synthetic detections, rule execution tests. |

### 26.2. Do not let logging crash authentication flows

Synchronous logging can raise latency or hurt availability. However, for ultra-sensitive operations, **inability to record mandatory audits** may be a policy reason to deny or safely queue. Architect by **risk tier**, avoiding a blanket fail-open or fail-closed choice everywhere.

Crucially, **never automatically waive audit requirements for privileged actions because the logging system is down**, and never declare an event saved merely because code invoked a log-send call.

### 26.3. Dedicated pipeline monitoring

Measure:

- Producer/source availability.
- Transport/ingest latency percentiles.
- Parse/normalization failure rates.
- Event loss/gap rates against reconcilable sources.
- Duplication rates and false deduplication risks.
- Schema contract test status.
- Sensitive field detection incidents.
- Query/index freshness.
- Retention compliance and access audits.

## 27. Threat model: attackers exploiting or evading authentication logging

| Threat | Manifestation | Controls to consider |
| --- | --- | --- |
| **Log tampering/deletion** | Compromised admin deletes login traces. | Restricted writes, integrity, independent storage, SoD. |
| **Producer spoofing** | App emits fake IdP `AUTH_SUCCESS`. | Authenticated log sources, source ID binding. |
| **Missing local path** | Attack uses local admin unseen by IdP. | Auth-path inventory, app-local logs. |
| **Credential leakage via logs** | Raw tokens/passwords printed in error traces. | Allowlist logging, redaction, sensitive-field tests. |
| **PII exfiltration from SIEM** | Abuse of search/export privileges on staff. | Least privilege, access audits, masking, retention. |
| **Event flooding** | Massive junk logs drown real alerts. | Rate controls, prioritization, protected pipelines, sampling policies. |
| **Clock/ordering manipulation** | Misleading activity sequence. | Trusted time, provenance, causal ID correlation. |
| **Tenant crossover** | Logs tagged to wrong tenant/person. | Namespace validation and identity source versioning. |
| **False device context** | Client spoofs user-agent/IP/headers. | Trusted edge data, device proofs. |
| **Attacker controls account+MFA** | Login success looks "normal." | Risk/behavior/resource telemetry and incident response. |
| **Retention abuse** | Deleting evidence before audits. | Policy-governed deletion and legal-hold workflows. |
| **Telemetry blind spots** | Outage creates event gaps. | Source heartbeats, backups, and exceptions. |

**The goal is not logging as much as possible**, but logging **accurately, sufficiently, reliably, traceably, and with bounded data risk**.

## 28. Runbook for investigating anomalous authentication

### Step 1 – Identify finding and scope

Collect `detectionId`/`ruleVersion`, event IDs, tenant/issuer, time window, affected accounts, `principalType`, and severity. Verify whether the source is healthy and data is complete.

### Step 2 – Verify identity mapping

Map `accountId → issuer/subject → Person/Engagement` or `workload/ownerTeam` from authoritative sources. If ambiguous, mark `UNRESOLVED`; never attribute actions to a specific individual without proof.

### Step 3 – Build the timeline

~~~text
HRIS/IGA lifecycle event
  -> authentication attempt / challenge / final outcome
  -> IdP or SP token/session issuance
  -> resource/API authorization
  -> privilege or account changes
  -> response/revocation and verification
~~~

Use `eventTime`, `effectiveAt`, `observedAt`, `ingestedAt`, timezones, and correlation references to distinguish when events happened vs. when they were detected.

### Step 4 – Classify root cause

Consider possibilities:

- User mistyped password or lost MFA device.
- Conditional Access/MDM/EDR policy change.
- IdP/provider/network outage.
- Legacy client using cached old credentials.
- Password spraying/credential stuffing.
- Session/token reuse or account takeover.
- Leaver/expired contractor still holding local path.
- Workload credential or misattributed automation.

### Step 5 – Prioritize by actual permissions

An auth success into an app holding sensitive data takes higher priority than many blocked login failures, given comparable risk context. Inspect **PAM activations, roles/permissions, exports/downloads, factor resets, device risk, and ongoing tokens/sessions**.

### Step 6 – Authorized mitigation

Per Security/IAM procedures:

- Revoke session/token families and lock suspected compromised credentials.
- Require verified factor reset/re-enrollment.
- Tighten Conditional Access or device risk controls.
- Temporarily block app-local/privileged access and inspect direct grants.
- Escalate to incident response upon signs of compromise.

Never unilaterally alter roles, disable MFA, or bulk-lock users from a single unverified alert.

### Step 7 – Verify remediation

Reconcile **IdP, SP, PAM, and API gateway/resources**, ensuring policy-violating paths are denied. `ACCOUNT_DISABLED` or `SCIM_PATCH_204` does not prove old sessions lost access.

### Step 8 – Close and learn from the incident

Document root cause, affected scope, evidence gaps, detection rule tuning, owners, and remediation deadlines. If false positive, preserve legitimate context to refine rules without removing controls.

## 29. Designing authentication logging reports

Two reporting tiers are recommended:

### 29.1. Executive summary

Focus on:

- Scope of observed IdPs/apps/tenants and principal types.
- Success/denied/error trends over time with denominators.
- Critical findings: privileged, Leaver, emergency, token replay.
- Telemetry gaps, ownerless accounts, unmanaged local auth paths.
- Incident/remediation status and unverified risks.

### 29.2. Operational detail

Filter/correlate by:

| Filter | Purpose |
| --- | --- |
| **Time range/asOf** | Build consistent timelines. |
| **Tenant/issuer/source** | Avoid namespace mix-ups. |
| **Principal type** | Separate human/workload/guest/privileged. |
| **Event type/outcome/reason** | Diagnose exact failure stage. |
| **Client/application** | Identify sign-in target and SP. |
| **Auth method/factor** | Assess assurance/MFA and policy. |
| **Account/Person/Engagement** | Link JML. |
| **Device/session/token reference** | Trace sessions and risk. |
| **Risk/detection IDs** | Investigate findings and response outcomes. |
| **Source freshness/coverage** | Avoid mistaking missing logs for zero activity. |

### 29.3. Reports must not leak secrets

CSV/XLSX exports must protect sensitive data and prevent **formula injection** from client-controlled fields like user-agents, usernames, or error text starting with `=`, `+`, `-`, or `@`. Use type-safe exports and proper escaping instead of letting spreadsheets execute log strings as formulas.

Never attach raw JWTs, session cookies, MFA OTPs, or full SAML assertions for readers to "cross-check quickly."

## 30. Case study 1 – Password spraying masked by a shared IP

**Hypothetical context:** an organization sees hundreds of failed password authentications within 15 minutes. All requests appear to come from the same corporate VPN egress IP right after users had to change passwords during a rotation wave.

### 30.1. Initial evidence

| Observation | May indicate | Does not yet prove |
| --- | --- | --- |
| Many `INVALID_CREDENTIAL`. | System receiving many wrong password attempts. | All came from an attacker. |
| Many target accounts. | Distributed pattern consistent with spraying. | Definitely one actor. |
| Single egress IP. | Multiple requests traversed one network chokepoint. | A single device. |
| Recent password rotation. | May cause stale credentials in apps/automation. | All failures are operational errors. |
| One account eventually succeeds. | An authentication success requiring analysis. | That success came from the spraying source or is compromised. |

### 30.2. Investigation workflow

1. Segment events by **principalType, clientId, authMethod, outcome, and account cohort**.
2. Inspect source IPs via **trusted proxy metadata**, ignoring user-supplied headers.
3. Cross-check devices/agents, applications, and request rates for legacy clients holding stale passwords.
4. Join final `AUTHENTICATION_SUCCEEDED` to flow, MFA, device/session, and resource actions.
5. Check account lockouts, user reports, and telemetry from other sources.
6. If suspicion persists, mitigate per incident process; avoid enterprise-wide lockouts based on contextless rules.

### 30.3. Illustrative conclusion

Suppose most failures came from desktop clients not yet updated with the new password, while a distinct cluster of attempts came from an unknown Internet origin entering the same reverse proxy. **Do not merge both groups into one root cause.** Reports should classify **operational login failures** and **suspected spraying** with separate evidence, confidence, and owners.

### 30.4. Lesson

Detection relying on `failedCount` and a single IP creates false positives and false negatives. **Account diversity, trusted origins, flow outcomes, and system change context** provide accurate explanations.

## 31. Case study 2 – IdP success while Leaver retains a SaaS session

**Hypothetical context:** employee Mai ends her contract at 11:00. IdP blocks new sign-ins and SCIM sets User `active=false` in SaaS, yet an app session created at 09:00 remains usable until 12:00.

### 31.1. Timeline

| Hypothetical time | Event | What to understand |
| --- | --- | --- |
| **09:00** | IdP `AUTHENTICATION_SUCCEEDED`. | Mai logged in while engagement was `ACTIVE`. |
| **09:01** | SaaS `SESSION_CREATED`. | Local session exists in SaaS. |
| **11:00** | HRIS Leaver `effectiveAt`. | Access eligibility changed. |
| **11:02** | IdP `ACCOUNT_DISABLED`. | Blocks new logins through IdP. |
| **11:03** | SCIM PATCH success. | Provider accepted update; does not prove session destroyed. |
| **11:10** | SaaS API `RESOURCE_ACCESS_ALLOWED` using old session. | **Confirmed residual access** if disallowed by policy. |
| **11:14** | App owner revokes local session. | Revocation command, not yet verified. |
| **11:16** | SaaS API retested and returns `DENY`. | Evidence the actual exposure was closed. |

### 31.2. Crucial truth

Looking only at IdP authentication logs after 11:00 shows **zero new login successes** and misleads systems into concluding "Leaver has no remaining access." Yet API permissions still worked via the **local session** without needing a fresh login.

### 31.3. Right decisions

- Record the 11:00–11:16 residual access window per observed evidence.
- Audit actions and data accessed between 11:00 and the block.
- Check other SaaS app-local sessions/tokens in scope.
- Improve event-driven session revocation rather than relying only on SCIM User state.
- Retain remediation/`verifiedAt` and findings to measure SLA without erasing history.

### 31.4. Lesson

**Authentication logs are the starting point for investigation, not sufficient proof that all effective access is gone.** Combine lifecycle, session, provisioning, and resource access logs.

## 32. Case study 3 – MFA fatigue leading to a privileged session

**Hypothetical context:** an employee receives multiple MFA pushes they did not initiate. Over 20 minutes, logs record 12 denied/expired challenges, followed by one `APPROVED` and a successful PAM session.

### 32.1. Hypothetical event chain

~~~text
14:00-14:18  12 x MFA_DENIED/MFA_EXPIRED
14:19        MFA_VERIFIED for flow-8801
14:19        AUTHENTICATION_SUCCEEDED
14:20        PAM_SESSION_STARTED
14:21        PRIVILEGED_ROLE_ACTIVATED
14:24        Production IAM policy change requested
~~~

### 32.2. Investigation must distinguish

| Question | Evidence |
| --- | --- |
| Did the user log in or get push-bombed? | User verification via authorized process, auth flow, source/device. |
| Was factor approval genuine? | MFA provider verified event, assurance, and account binding. |
| Did login use an unfamiliar client/device? | Trusted device/MDM/EDR/risk evidence. |
| Were admin privileges properly approved? | PAM approval, JIT policy, SoD, and current authority. |
| Did harmful actions occur? | Resource/API audits, config changes, session traces. |
| Was a factor compromised or added unauthorizedly? | Factor enrollment/reset history. |

### 32.3. Suggested response

If signs of session compromise appear, coordinate IAM/Security to **revoke sessions/token families, secure the account, verify factors, and assess impact of privileged changes** per incident policy. Never dismiss anomalous challenge sequences simply because the event says "MFA PASS."

### 32.4. Lesson

`AUTHENTICATION_SUCCEEDED` reflects **the provider accepted the flow**; when anomalies precede or follow it, evaluate legitimacy rather than treating success as the final conclusion.

## 33. Case study 4 – Workload credential of a departed staffer still in use

**Hypothetical context:** a batch job uses a PAT created by engineer Binh. Binh becomes a Leaver on Dec 01, yet the script keeps running and calling the API nightly. The IdP sees no new user login, so human-login-only dashboards raise no alerts.

### 33.1. Correct trail to link

~~~text
HRIS Leaver: Person Binh, effectiveAt
    -> IAM account + PAT inventory
    -> tokenRef / principal owner metadata
    -> nightly API authentication/authorization events
    -> resource actions
    -> secret rotation / workload migration
    -> actual denial of old token
~~~

### 33.2. Mistakes to avoid

- Counting only interactive logins while ignoring API keys/PATs.
- Labeling the service job as "Binh logs in every night" despite **zero user interaction**.
- Keeping Binh's personal account `ACTIVE` just so the batch job keeps running.
- Revoking the PAT without provisioning a replacement workload identity, causing unplanned critical outages.
- Writing the raw PAT into logs/tickets to prove "which token was used."

### 33.3. Remediation and improvement

Migrate the job to a **service/workload principal with an `ownerTeam`**, grant least-privilege scopes, rotate/revoke the old PAT, confirm the API rejects the revoked credential, and add detection for **credential use after owner termination**. Separate **workload login/events** from human interactive logs while keeping owner linkage.

### 33.4. Lesson

**No new logins does not mean no ongoing access.** Authentication logging in IAM must cover service identities and API credentials with accountability and lifecycles distinct from humans.

## 34. Case study 5 – Authentication logs missing due to provider outage

**Hypothetical context:** the SIEM dashboard shows zero failed logins for two hours, coinciding with the IdP API collector hitting 429 errors and delayed events.

### 34.1. False conclusion

> "Password spraying stopped because failed logins dropped to 0."

### 34.2. Evidence-based conclusion

"From 02:00–04:00, IdP authentication telemetry was **degraded** due to collector rate limiting. Zero attempts cannot be concluded. Recover checkpoints/cursors, reconcile event counts with the source, assess data loss, and consult VPN/proxy/app logs within trusted scope."

### 34.3. Lesson

**Data availability and event absence must be distinguished.** If pipelines fail to detect source outages, a quiet dashboard creates a false sense of security.

## 35. KPIs for authentication logging

| KPI | Suggested calculation/definition | Interpretation notes |
| --- | --- | --- |
| **Authentication source coverage** | In-scope login sources sending logs ÷ total mandatory sources. | Requires an independent inventory. |
| **Event coverage by principal type** | Monitored human/guest/admin/workload ÷ total in-scope population. | Never mix machines with humans. |
| **Final flow completion** | Auth flows with terminal outcome ÷ flows started with enough time to finish. | Avoid treating in-progress/late events as failures. |
| **Authentication success rate** | Final successful flows ÷ final completed flows in scope. | Never count MFA steps as new logins. |
| **Failure/deny rate** | Final denies ÷ final completed flows in scope. | High rate may reflect outage, working policy, or attack. |
| **MFA evidence coverage** | High-risk logins with factor verification evidence ÷ logins requiring MFA. | Challenge sent does not count as verified. |
| **Privileged auth monitoring coverage** | Onboarded privileged auth paths ÷ total paths per inventory. | Missing local admin creates blind spots. |
| **Leaver authentication anomalies** | Verified auth attempts/successes after termination `effectiveAt`. | Needs Person–Engagement mapping and timestamps. |
| **Post-Leaver effective access** | Resource access permitted past termination against policy. | Cannot be inferred from auth logs alone. |
| **Identity correlation coverage** | Events mapped to trusted principals ÷ events needing mapping. | Report `UNKNOWN` separately. |
| **Log ingestion latency p50/p95** | `ingestedAt - eventTime` when clocks are reliable. | Note clock skew and sample population. |
| **Source outage/gap duration** | Total time sources lacked reliable data. | Never mistake for zero activity. |
| **Duplicate event rate** | Identifiable duplicate records ÷ raw records. | Balance dedup against audit preservation. |
| **Detection time to triage** | Alert created → owner acknowledged. | Measures response readiness. |
| **False-positive rate** | Investigated findings proven incorrect ÷ conclusive findings. | Do not count `UNKNOWN` as false positive. |
| **Log secret leakage incidents** | Cases of credentials exposed via pipeline. | High severity even at low count. |
| **Retention/access compliance** | Datasets and access meeting policy ÷ auditable datasets. | Requires scope and evidence. |
| **Effective revocation verification** | Revocable paths with denial evidence ÷ mandatory paths. | Provider ACK does not replace readback. |

### 35.1. KPIs must not mix incompatible denominators

A person logs in once, yet uses 10 access tokens, 15 API requests, and 2 MFA challenges. Summing them into 28 "authentication attempts" yields meaningless ratios. Define distinct units:

~~~text
Auth flow      = a single authentication process with its own ID.
Auth step      = a password/MFA/WebAuthn step inside a flow.
Session        = an application/IdP session state.
Token event    = a token issued/refresh/revoked event.
Resource call  = an API request with an authorization decision.
Person/account = subject/identifier linked within a namespace.
~~~

### 35.2. Hypothetical dashboard

~~~text
IDENTITY AUTHENTICATION LOGGING – EXAMPLE
As-of: 2026-12-01 10:00 +07:00
Scope: Workforce IdP tenant-a + 8 applications + PAM

Known authentication paths in scope: 25
Integrated sources: 23
Source coverage: 23 / 25 = 92%

Final auth flows observed: 12,000
  SUCCESS: 10,800
  DENIED:   1,050
  ERROR:      150

Auth success rate: 10,800 / 12,000 = 90%

Unresolved subject mapping among observed final flows: 180
Source gaps: 2 (local admin path + external partner gateway)
High-risk auth findings open: 7
Post-Leaver resource access confirmed: 1

Priority actions:
  - Onboard the two missing authentication paths.
  - Investigate the confirmed post-Leaver access.
  - Resolve identity mapping gaps by authoritative sources.
  - Validate privileged/MFA and session enforcement coverage.
~~~

**All figures are entirely synthetic.** `12,000` represents final flows **observed within integrated sources**, not every login across the enterprise. 92% source coverage does not prove 92% of every event type or request was collected.

## 36. End-to-end authentication logging tests

### 36.1. Objectives

Verify not merely "the log file has lines," but that:

1. **Authentication sources actually emit events with accurate stages and outcomes.**
2. **Collectors receive them completely without leaking secrets.**
3. **Normalization preserves semantics and prevents double-counting.**
4. **Correlation links the right subject/tenant/session.**
5. **Detections fire and route alerts to owners.**
6. **Auditing/retrieval and retention operate per policy.**

### 36.2. Suggested test matrix

| ID | Scenario in authorized environment | Expected |
| --- | --- | --- |
| **LOG-01** | Valid user logs in successfully. | One final success event with issuer, subject, flow. |
| **LOG-02** | Wrong password. | Accurate auth failure reason, **password not logged**. |
| **LOG-03** | MFA challenge sent but user does not approve. | Challenge issued + timeout/deny, no false final success. |
| **LOG-04** | MFA verified then final auth success. | Steps tied to same flow, not counted as multiple logins. |
| **LOG-05** | WebAuthn/passkey assertion failed. | Method/reason logged accurately, no secrets stored. |
| **LOG-06** | Noncompliant device denied by Conditional Access. | Deny reason/policy/deviceRef, not mislabeled invalid password. |
| **LOG-07** | OIDC RP rejects ID token due to audience mismatch. | Separate IdP/RP outcomes, federation error traceable. |
| **LOG-08** | SAML SP rejects assertion on signature. | Accurate source/issuer/SP logs and reason, no raw assertion logged. |
| **LOG-09** | Local app admin signs in outside SSO. | Dedicated log source exists, not lost to IdP blindness. |
| **LOG-10** | Break-glass used in approved drill. | Complete actor/incident/session/alert/review references. |
| **LOG-11** | Workload uses client credentials. | `PrincipalType=WORKLOAD`, `ownerTeam`, excluded from human logins. |
| **LOG-12** | Mover uses token with old role. | Auth success and authorization denial/use separated accurately, JML-linked. |
| **LOG-13** | Leaver attempt denied. | Properly blocked, with source `effectiveAt`/correlation. |
| **LOG-14** | Leaver local session permitted by API. | Detection joins JML+session+PEP, not IdP alone. |
| **LOG-15** | Provider event duplicated by retry. | Deduplicated for reporting, preserving source audit reference. |
| **LOG-16** | Event arrives late or out of ingest order. | Timeline uses event/effective time with late-event handling. |
| **LOG-17** | MDM/source logs missing for one tenant. | Coverage gap/heartbeat alert, never reports 0 attacks. |
| **LOG-18** | Collector hits 429 or expired credential. | Error/lag monitor and safe retry/checkpointing. |
| **LOG-19** | Client sends fake `X-Forwarded-For`. | Raw header not trusted as verified source IP. |
| **LOG-20** | Failed HTTP request carries raw Authorization header. | Token/header absent from logs, traces, and exports. |
| **LOG-21** | Source attempts spoofing another tenant/source ID. | Ingestion rejects or isolates via source binding. |
| **LOG-22** | User views executive dashboard. | Sees summaries/own tenant only; no detailed PII leaked. |
| **LOG-23** | Authorized SOC user exports logs. | Export audited, properly redacted and retained. |
| **LOG-24** | Collector/SIEM admin tries unauthorized deletion. | Access denied and tamper attempt audited. |
| **LOG-25** | An authentication source experiences outage. | Accurate source-gap alert; detection report notes limits. |
| **LOG-26** | Login success, resource API denied for missing role. | Not mislogged as authentication failure. |
| **LOG-27** | Token refresh after login. | Token event, does not add a final human login. |
| **LOG-28** | Session passes absolute timeout yet API accepts token. | Auth/session/resource logs detect the violation. |
| **LOG-29** | Rehire with same email yet new Engagement. | Old sessions not bound to E2. |
| **LOG-30** | User-agent/error text starts with formula characters in CSV export. | No formula injection executes in spreadsheets. |

### 36.3. Testing quality via invariants

~~~text
finalAuthFlows = finalSuccess + finalDenied + finalError + otherTerminal
completedFlowCount <= distinctStartedFlowCount + documentedImportedFlows
noRawSecretsFoundInApprovedLogFields
eventId is unique within declared source/tenant namespace
eventTime and ingestedAt are present and parseable
issuer + subject is correctly namespaced for OIDC
noHumanMfaClaimForMachineClientCredentials
sourceHealthGap cannot be treated as zero authentication activity
Leaver review uses termination effectiveAt, not only ingestion order
~~~

These are **illustrative data invariants**. A system might lack `FLOW_STARTED` due to sampling/retention; document the exception rather than ignoring invariants or fabricating final events.

### 36.4. Test fixtures and cleanup

Use owned test accounts/tenants, devices, workloads, certificates, and synthetic users. Never test real staff passwords or run password spraying in production to test SIEM. **Inject clearly tagged synthetic events** or run authorized negative login tests in staging. Clean up test credentials/sessions and purge synthetic data per policy.

## 37. Operating model: who owns authentication logs?

Identity Ops may manage an auth log source, yet multiple teams share responsibility for meaning and proper use.

| Role | Responsibility |
| --- | --- |
| **IAM/IdP owner** | Defines IdP event semantics, account/JML mappings, and source logs. |
| **Application/SP owner** | Supplies local/federated login, session, and authorization references. |
| **MFA/Endpoint owner** | Factors, device posture, telemetry availability, and trust provenance. |
| **PAM/Privileged access owner** | Privileged logins, elevations, break-glass, and session evidence. |
| **Workload/cloud owner** | Service principals, issuers, credential lifecycles, and `ownerTeam`. |
| **SOC/Detection Engineering** | Use cases, correlation rules, triage, incident evidence. |
| **SIEM/Data Engineering** | Ingestion, normalization, schemas, dedup, retention, completeness. |
| **HR/JML owner** | Authoritative Person/Engagement `effectiveAt` and statuses. |
| **Risk/Compliance/Privacy** | Retention, lawful purpose, viewing limits, sensitive data. |
| **Internal Audit** | Checks completeness, integrity, and evidence controls without altering raw data. |

### 37.1. Establishing a logging contract per source

Each source should define:

- `sourceId`, namespace/tenant, and owner.
- Provided **event types** and success/failure semantics.
- **Schema version**, mapping/transform rules, and raw provenance.
- Required fields, secrets/PII policies, and redaction methods.
- Timestamp semantics, timezone, and acceptable lag.
- Delivery semantics, checkpoint/dedup keys, and replay behavior.
- Retention/availability and change notification processes.
- Testing methods: synthetic auth events, health checks, alert tests.

### 37.2. IdP or app changes are logging changes

When upgrading an IdP, swapping MFA providers, adding SSO, migrating LDAP, changing login policies, or editing role catalogs, assess whether **event types/fields changed**. A `loginOutcome` changing from `SUCCESS` to `COMPLETED` without updating the parser creates blind spots.

### 37.3. Investigations must not alter source logs

SOC/IAM may append **case notes, normalized corrections, identity mapping updates, or updated findings**, while preserving **source events and lineage**. Revising conclusions with new evidence is valid; overwriting old logs or erasing error trails is inappropriate.

## 38. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| **"Login success" = user can access all data** | Ignores authorization/SoD. | Join auth with PEP/resource logs. |
| **"No logins" = zero access** | Misses existing sessions/tokens/API keys. | Combine session/token/resource evidence. |
| **Counting every MFA step as a login** | Distorts success/failure rates. | Count final auth flows by unique key. |
| **Push sent = MFA verified** | Inflates reported assurance. | Separate challenge issued/delivered/verified. |
| **Every failure is brute force** | High false positives, wrongful lockouts. | Reason taxonomy and operational context. |
| **Collecting only IdP logs** | Misses app-local admin, break-glass, workloads. | Inventory all auth paths. |
| **Using email/IP as identity key** | Mixes Persons, devices, tenants, or rehires. | Issuer+subject, stable IDs, and trusted mappings. |
| **Ignoring HRIS `sourceVersion`/`effectiveAt`** | Wrong pre/post-Leaver conclusions. | Event time and authoritative history. |
| **Counting retries as new logins** | Inflated metrics/detections. | Dedup by source namespace + `providerEventId`. |
| **Equating password verified with final auth success** | False MFA-bypass alarms or bad metrics. | Clear event granularity. |
| **Trusting client `X-Forwarded-For`** | Spoofed source IPs corrupt risk analysis. | Trusted edge metadata. |
| **Logging raw requests on error** | Leaks passwords/tokens/OTPs into SIEM. | Allowlist fields and redaction tests. |
| **Keeping all data indefinitely** | Privacy/cost/policy violations. | Purpose-bound retention, deletion controls. |
| **App admins can delete audits** | Enables covering tracks. | SoD, append-only/immutable controls, audit integrity. |
| **Source outage lowers dashboard alerts** | False assurance during telemetry loss. | Source heartbeats, lag/gap detection. |
| **SCIM 204 = zero sessions left** | Residual access after Leaver. | Resource/session verification. |
| **IdP login success = SAML/OIDC SP logged in** | Misses federation validation errors. | Correlate IdP and SP acceptance. |
| **MFA approved event means uncompromisable** | Misses MFA fatigue/social engineering. | Combine context and incident evidence. |
| **Mixing workload logins with human logins** | Noisy dashboards, flawed detections. | `PrincipalType` and workload baselines. |
| **Claiming 100% coverage from onboarded sources** | Excludes unintegrated sources from denominator. | Independent inventory and unknown paths. |
| **Exporting raw logs to CSV unchecked** | PII exposure or formula injection. | Safe exports, type controls, masking. |
| **Deleting raw events when changing normalization** | Breaks re-investigation. | Event lineage and versioned corrections. |

## 39. Authentication logging implementation checklist

### 39.1. Scope and semantics

1. Is there a **complete inventory of authentication paths**: IdP, SP/RP, local apps, PAM, VPN, OS, workloads, and emergency?
2. Does every source have an **owner, issuer/tenant namespace, event types, and schema contract**?
3. Are **authentication, authorization, session/token, provisioning, and resource access** distinguished?
4. Are **flow started, primary verified, MFA challenge/verified, and final success/failure** separated?
5. Are **human, guest, privileged, and service/workload** separated in `principalType`?
6. Do `reasonCategory` codes separate **invalid credential, account disabled, MFA, conditional access, federation error, and provider outage**?
7. Are **policy versions, provider outcomes, source event IDs, and audit references** recorded when needed?
8. Are flows without terminal outcomes handled as `UNKNOWN`/`ABANDONED`/`TIMED_OUT` per proper semantics?

### 39.2. Identity and correlation

9. Are **issuer+subject/`accountId`** linked to Person/Engagement via trusted sources rather than email alone?
10. Do Mover/Rehire flows preserve **Engagement history**, preventing out-of-context reuse of old roles/sessions?
11. Are device ID, IP, user-agent, and Geo-IP logged with **provenance/uncertainty** rather than treated as definitive IDs?
12. Do auth flows carry `authFlowId`/`requestId`/`traceId` linking IdP, MFA, RP/SP, and sessions?
13. Do OIDC/SAML log **assertion/token validation outcomes** without leaking raw assertions/tokens?
14. Can **session/token families ↔ API/PEP authorizations** be joined to evaluate actual access?
15. Do workload identities have distinct **service principal/`ownerTeam`, issuer, scope, and credential references**?
16. Are unmappable local/unknown accounts flagged `UNRESOLVED` with an assigned owner?

### 39.3. Joiner–Mover–Leaver, privilege, and detection

17. Are **login successes before Start Date or after End Date** detected against policy and authoritative `effectiveAt`?
18. Are **Mover stale role/token claims** checked against actual authorization, not just auth success?
19. Are Leavers reconciled across **IdP disable, SCIM, app-local sessions, PAM, and API keys**?
20. Do **break-glass/privileged sign-ins** have alerts, named actors or documented attribution gaps, and post-use reviews?
21. Are use cases covered for **password spraying, credential stuffing, MFA fatigue, impossible travel, token replay, and unknown issuers**?
22. Do rules have **false-positive conditions, owners, severities, versions, triage actions, and tests**?
23. Are **blocked failed attempts** distinguished from **confirmed effective unauthorized access**?
24. Are **workload credentials still used after owner Leaver** checked per owner/policy?

### 39.4. Sensitive data and auditing

25. Are **passwords, OTPs, raw JWTs, refresh tokens, cookies, authorization codes, private keys, PATs, and secrets** blocked from logs?
26. Do exceptions/errors/traces use **allowlist redaction** tested under failure paths?
27. Are **transport, ingestion producer identity, storage, search/export, and tenant isolation** protected?
28. Do retention/backup/deletion/legal holds follow defined purposes and obligations?
29. Do logs have **integrity controls, access auditing, and SoD** between privileged users and evidence custodians?
30. Do CSV/XLSX exports guard against **formula injection/PII**, preventing user strings from executing as formulas?
31. During incidents, are **evidence lineage and chain of custody** maintained appropriately?

### 39.5. Pipeline and measurement

32. Are `eventTime`, `observedAt`, and `ingestedAt` separated with clock skew/timezone checks?
33. Are **duplicates, retries, out-of-order, and late events** handled without mismerging distinct auth flows?
34. Are **producer heartbeats, rate limits, cursors/checkpoints, parse errors, and missing data sources** monitored?
35. Are metrics tracked for **source coverage from independent inventory, final-flow counts, MFA evidence, identity mapping, ingestion delay, and privileged coverage**?
36. Are **IdP/RP/SP/SCIM/PAM/Workload/Local** tested to verify in-scope log completeness?
37. Are **auth success vs. API resource allow** measured separately to avoid inferring permissions incorrectly?
38. Are **controlled synthetic tests** run on alert rules to verify incident routing?
39. Are **unverifiable authentication paths or source outages** declared in dashboards?
40. Prior to release, have owners confirmed **policy, schema, denominators, scope, data, and conclusion limits**?

## 40. Conclusion: Authentication logs are authentication evidence, not the whole access story

A useful identity logging system must maintain this chain:

~~~text
AUTHORITATIVE IDENTITY CONTEXT
    Person/Engagement or Workload + Owner + Tenant
                         ↓
AUTHENTICATION EVIDENCE
    Source + Flow + Method/MFA + Outcome + Time
                         ↓
FEDERATION / SESSION / TOKEN LINEAGE
    IdP/SSO → RP/SP → Session → Token family
                         ↓
AUTHORIZATION AND EFFECTIVE ACCESS
    Role + Resource + Action + API/PEP decision
                         ↓
RISK DETECTION AND JML RECONCILIATION
    Joiner–Mover–Leaver + Device + PAM + Credential
                         ↓
INTEGRITY, RETENTION, PRIVACY AND RESPONSE
    Protected evidence + Owner + Alert + Verification
~~~

**Remember:** **Authentication logs record evidence of authentication activities and their steps; they do not prove the subject is permitted to perform every action or that all sessions have been revoked.** Separate **authentication success/failure, MFA challenges, federation acceptance, session/token lifecycles, provisioning, and resource authorization**; connect them using **issuer/tenant, stable subject IDs, Person/Engagement or workload owners, flow/session references, and well-sourced timestamps**. To protect **Joiner–Mover–Leaver**, logs must detect **logins outside relationship validity, continued use of old roles, privileged account activity, and residual tokens/service credentials**. Reliable logging requires **complete coverage, proper schemas, deduplication, source-outage detection, zero leaked secrets, integrity/retention, and effect verification at target applications/APIs**. Logging then serves not merely reporting, but **detecting, investigating, and closing the remediation loop on actual access**.
