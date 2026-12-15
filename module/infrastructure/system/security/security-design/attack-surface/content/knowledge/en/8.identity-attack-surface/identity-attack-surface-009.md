# SAML endpoint

## Learning objectives

After this lesson, you can:

- Explain the role of Security Assertion Markup Language (SAML) 2.0 in federated login between an Identity Provider (IdP) and a Service Provider (SP).
- Identify SAML endpoints such as Single Sign-On (SSO), Assertion Consumer Service (ACS), Single Logout (SLO), and metadata endpoints.
- Describe SP-initiated and IdP-initiated flows, common bindings, and data passed at each step.
- Establish trust based on entity IDs, metadata, signing certificates, and endpoint configurations.
- Validate Responses and Assertions for signature, audience, recipient, destination, request correlation, and timing.
- Mitigate XML Signature Wrapping, replay, login CSRF, open redirects, assertion leakage, and trust misconfigurations.
- Manage certificate, session, attribute, and provisioning lifecycles and perform scoped SAML endpoint testing.

## 1. SAML endpoints in the identity attack surface

**SAML (Security Assertion Markup Language)** is an XML-based standard for exchanging authentication and attribute data across security domains. SAML 2.0 is widely used for Single Sign-On (SSO), allowing users to authenticate at an Identity Provider (IdP) and access applications acting as Service Providers (SP) without logging in separately at each application.

A **SAML endpoint** is a URL used by an IdP or SP to send, receive, or process SAML messages. Common endpoints include:

- IdP Single Sign-On Service: receives AuthnRequests from SPs and executes the login flow.
- SP Assertion Consumer Service (ACS): receives SAML Responses from the IdP and processes Assertions.
- Single Logout Service (SLO): receives or sends federated logout messages.
- Metadata endpoint: publishes entity details, endpoints, bindings, and public certificates.
- Artifact Resolution Service: resolves SAML artifacts via back-channel in architectures using artifact bindings.

These endpoints form a trust boundary between identity management systems and applications. If an ACS accepts an assertion with an invalid signature, wrong audience, or no binding to a valid request, callers can be impersonated. If metadata or certificates are tampered with, either side may trust the wrong endpoint or signing key. If SLO is mishandled, sessions may remain active after users believe they logged out.

The SAML attack surface is more than a single ACS URL. It encompasses IdP/SP configs, metadata, certificates, XML parsers, bindings, RelayState, NameID, attribute mappings, sessions, and provisioning/deprovisioning workflows.

## 2. Key roles and concepts

### 2.1. Identity Provider and Service Provider

| Component | Role | Security responsibilities |
|---|---|---|
| Identity Provider (IdP) | Authenticates users and issues SAML Responses/Assertions | Verify users, enforce MFA/login policies, sign messages, minimize released attributes |
| Service Provider (SP) | Hosts the application and consumes SAML Assertions | Send AuthnRequests when needed, verify Responses/Assertions, create sessions, and map identities |
| Browser / User Agent | Relays messages between IdP and SP in browser SSO | Never treat as a trusted channel to self-verify SAML contents |
| Metadata publisher | Publishes SAML entity configuration | Protect metadata authenticity, integrity, and update workflows |
| Administrator | Configures trust relationships and integration lifecycles | Approve entities, endpoints, certificates, attributes, and modifications |

An organization may operate an IdP for many SP apps, or an SP app may trust multiple IdPs. Each trust relationship must be managed as a separate integration with an owner, scope, environment, and review schedule.

### 2.2. Entity ID

An Entity ID is a unique identifier for an IdP or SP within a SAML deployment. Entity IDs typically take URI form, though they do not have to be browser-accessible URLs.

Do not equate Entity IDs with ACS URLs or IdP SSO URLs. They serve distinct purposes:

- Entity ID identifies an entity participating in the protocol.
- ACS URL defines where the SP receives Responses.
- SSO URL defines where the IdP accepts AuthnRequests per declared binding.

A configuration might use similar-looking URLs, but the system must validate each field according to its protocol role.

### 2.3. SAML Response and Assertion

A Response is the SAML message delivered to the SP. A Response may contain one or more Assertions. Assertions carry information about the subject, validity conditions, and statements such as authentication or attribute statements.

The SP must pinpoint the exact element that was signed and the element used to create a session. Never verify one node and then extract subject or attributes from a different node not covered by a valid signature.

### 2.4. NameID and Attributes

NameID identifies the subject inside an assertion per agreed format and policy. Attributes may carry email, display name, groups, roles, or organizational info.

Do not assume email is an immutable identifier. Emails can change, be recycled, or collide across domains. Use a stable subject identifier issued by the IdP alongside explicit account linking rules.

Request only attributes the application genuinely needs. Excess attributes increase shared personal data and can affect permissions if the SP automatically maps them to roles.

## 3. Critical SAML endpoints

### 3.1. IdP Single Sign-On Service

The IdP SSO Service receives AuthnRequests from SPs over supported bindings, authenticates users, and generates Responses. This endpoint should be published in IdP metadata with appropriate bindings.

Controls to enforce:

- Accept requests only over configured bindings and endpoints.
- Verify AuthnRequest signatures if required by policy or declared in metadata.
- Validate SP entity ID and request validity.
- Never allow arbitrary redirect or RelayState parameters to dictate redirect targets.
- Enforce login policies, MFA, and appropriate AuthnContext.
- Log events without storing sensitive credentials or assertions unnecessarily.

### 3.2. Assertion Consumer Service (ACS)

The ACS is the SP endpoint receiving SAML Responses from the IdP, typically via HTTP-POST binding in browser SSO.

The ACS is a critical security boundary. It must:

- Accept Responses only from configured trusted IdPs.
- Verify signatures and algorithms per policy.
- Check Destination, Recipient, and AudienceRestriction.
- Check validity timestamps, InResponseTo, and replay status.
- Validate subject confirmation and assertion conditions.
- Map subject and attributes per approved policy.
- Create sessions only after all mandatory checks succeed.

Never create a session merely because an ACS request contains valid XML or an email field. Assertions must be validated against the exact issuer, signature, audience, recipient, time bounds, and request context.

### 3.3. Single Logout Service (SLO)

SLO supports exchanging logout messages between IdP and SP. One party sends a LogoutRequest asking the peer to terminate corresponding sessions; the receiver replies with a LogoutResponse per protocol.

SLO is more complex than login because users may hold multiple sessions, multiple SPs, and multiple browsers. An application must never assume sending one LogoutRequest guarantees every session across every system has ended.

Determine:

- Which session or NameID is being logged out.
- Whether the LogoutRequest has a valid signature and issuer.
- Whether the request correlates with an active existing session.
- Whether the LogoutResponse carries the exact InResponseTo and status.
- At what point the local session is invalidated.
- Behavior when the IdP or another SP fails to respond.
- Whether users are clearly notified when federated logout only completes partially.

### 3.4. Metadata endpoint

XML metadata describes entity IDs, roles, endpoints, bindings, signing certificates, and protocol capabilities. SPs and IdPs use metadata to establish or refresh trust.

Metadata typically contains endpoint addresses and public certificates. Metadata does not contain private keys and should not contain secrets. However, tampering with metadata can alter where messages go or which keys are trusted, so verify source and integrity.

### 3.5. Artifact Resolution Service

In Artifact Binding, the browser passes a reference artifact instead of carrying the entire Response. The SP or IdP uses back-channel SOAP to ask the peer entity to resolve the artifact into the SAML message.

If using artifacts, enforce peer authentication, TLS protection, authorization to resolve artifacts, short lifetimes, and single-use anti-replay. Disable artifact endpoints if the architecture does not require them.

## 4. SP-initiated and IdP-initiated flows

### 4.1. SP-initiated SSO

In SP-initiated SSO, the user starts at the SP application. The SP generates an AuthnRequest and redirects the browser to the IdP. After authenticating, the IdP sends a Response back to the SP's ACS.

~~~text
User / Browser
     |
     | 1. Open protected resource
     v
Service Provider (SP)
     |
     | 2. Create AuthnRequest + request ID
     | 3. Redirect / POST to IdP SSO
     v
Identity Provider (IdP)
     |
     | 4. Authenticate user
     | 5. Create signed SAML Response
     v
Browser
     |
     | 6. POST Response to SP ACS
     v
Service Provider (SP)
     |
     | 7. Validate Response / Assertion
     | 8. Create local session
     v
Protected resource
~~~

SP-initiated flow lets the SP correlate Responses with sent AuthnRequests. The SP stores request ID, expiration, and transaction metadata; upon receiving a Response, it verifies `InResponseTo` matches a pending request.

Without correlation, stale Responses or Responses created for a different request could be used out of context.

### 4.2. IdP-initiated SSO

In IdP-initiated SSO, the user starts from the IdP portal. The IdP posts a Response to the SP's ACS without a corresponding SP-initiated AuthnRequest.

Because there is no SP request ID, correlation checks like `InResponseTo` cannot work the same way as SP-initiated flow. This heightens requirements to defend against unsolicited responses and login CSRF.

If IdP-initiated SSO is unneeded, consider disabling it. If required:

- Accept only configured, trusted IdPs.
- Fully validate signature, issuer, audience, recipient, destination, and timestamps.
- Enforce replay checks using both Response ID and Assertion ID.
- Bind account linking to approved tenants and rules.
- Never auto-login into accounts based solely on unverified emails.
- Validate RelayState or destinations against an allowlist.
- Assess login CSRF risk and implement appropriate product-level mitigations.

### 4.3. Comparing the two flows

| Aspect | SP-initiated | IdP-initiated |
|---|---|---|
| Starting point | SP application | Portal or IdP |
| AuthnRequest | Present | No corresponding request from SP |
| InResponseTo | Can be checked against stored request ID | Usually absent for matching |
| Correlation | SP manages request ID and expiration | Relies on other validation checks |
| Notable risks | Request/Response mismatch, replay, RelayState | Unsolicited response, login CSRF, account linking |
| Controls | Strict correlation, Response and Assertion checks | Strict trust, replay protection, account binding, and clear policy |

## 5. SAML bindings and message transport

Bindings define how SAML protocol messages are transported over underlying protocols.

| Binding | High-level operation | Key considerations |
|---|---|---|
| HTTP-Redirect | Message is typically DEFLATE-compressed, Base64-encoded, and placed in query params | URL length limits; data can appear in logs if misconfigured |
| HTTP-POST | Base64-encoded message submitted via browser POST form | Suitable for large Responses; protect ACS and parse XML safely |
| HTTP-Artifact | Browser carries a reference artifact; payload resolved via back-channel | Requires peer authentication and anti-replay on artifact resolution |
| SOAP | Messages exchanged over SOAP/back-channel | Protect endpoint, TLS, and caller authentication |

Bindings do not replace SAML signatures or TLS. TLS protects the transport channel; SAML signatures protect message integrity and origin under configured trust.

Avoid placing assertions or sensitive data in URLs. For Redirect binding, adhere to its signing and canonicalization rules; never arbitrarily apply POST-binding XML signature rules to query strings.

## 6. Metadata and establishing trust

### 6.1. Critical information in metadata

Metadata may include:

- Entity ID.
- Role descriptors for IdP or SP.
- SingleSignOnService, AssertionConsumerService, and SingleLogoutService.
- Supported bindings.
- KeyDescriptors and public certificates for signing or encryption.
- NameIDFormat.
- AttributeConsumingService and requested attribute info.
- Organization and ContactPerson.

SPs must publish accurate ACS and SLO endpoints. IdPs must publish SSO and SLO endpoints with proper signing certificates. Dev, staging, and production environments should each have separate entity IDs, endpoints, and trust where isolation is needed.

### 6.2. Verifying metadata sources

Do not trust metadata automatically just because it loads over HTTPS or from a familiar domain. HTTPS secures the channel to the current server, but processes must still verify authorized sources and govern changes.

Use:

- Digitally signed metadata verified against a configured trust anchor.
- Authenticated and approved distribution channels.
- Hashes or fingerprints exchanged via an independent administrative channel.
- Change review workflows for endpoints, entity IDs, and certificates.
- Metadata versioning and audit trails.

Never auto-update trust from unverified sources. Compromised metadata could redirect ACS, SSO URLs, or signing certificates to attacker-controlled values.

### 6.3. Entity ID and endpoint matching

Compare Entity IDs strictly against approved metadata. Never normalize or transform URIs in ways that collapse two distinct entities into one.

Endpoints must be validated by binding, location, and index/role. Never accept Responses on any arbitrary ACS merely because the URL shares a domain. If multiple ACS endpoints exist, clearly define which ACS is permitted per environment and transaction type.

### 6.4. Metadata refresh

Metadata changes when endpoints or certificates rotate. Establish refresh schedules and approval workflows; monitor:

- Entity ID modifications.
- New endpoints or bindings.
- New, expiring, or removed certificates.
- Added or removed role descriptors.
- Changes to attributes or NameID formats.

Provide a reasonable transition window during certificate rotation to avoid outages without leaving old keys active indefinitely. If metadata refresh fails, define explicit fallback behavior and never fail over to an untrusted source.

## 7. Signatures, encryption, and XML validation

### 7.1. Response and Assertion signatures

SAML can sign the Response, the Assertion, or both depending on profile and deployment policy. The SP must specify which signature is mandatory and verify the exact element consumed.

If policy requires Assertions to be signed, reject Responses with a valid Response signature whose consumed Assertion lacks protection. If accepting a Response-level signature, ensure the entire consumed Assertion sits inside the signed Response and structure is strictly validated.

### 7.2. XML Signature Wrapping

XML Signature Wrapping (XSW) refers to vulnerabilities where an application validates one signed XML element yet consumes a different element due to parser quirks or flawed node-selection logic. Attackers exploit nested XML structures, duplicate IDs, or abnormal node placement to trick applications into reading an unsigned Assertion.

Defenses:

- Use well-maintained SAML/XML libraries with secure configurations.
- Reject malformed XML, duplicate IDs, or multiple Assertions outside policy.
- Disable external entities and unnecessary external resource access in the XML parser.
- Allow only approved signature and canonicalization algorithms.
- Verify the signature on the exact node and extract subject/attributes from that exact verified node.
- Never write custom XML signature logic or select nodes with loose XPath queries.
- Patch libraries promptly when security advisories appear.

### 7.3. Verifying signing certificates

SAML signatures must be verified using certificates/public keys belonging to the trusted IdP. Never trust a certificate embedded inside the Response message itself as an independent trust anchor.

Verify:

- Certificate belongs to verified metadata or trust store.
- Key usage and algorithm comply with policy.
- Certificate is within validity dates per deployment rules.
- Key rollover supports controlled transition periods.
- Revoked or suspected compromised certificates follow incident procedures.
- Weak algorithms and signature downgrade configurations are rejected.

### 7.4. Encryption

SAML Assertions can be encrypted for the SP to protect contents traversing browsers or intermediaries. Encryption provides confidentiality, not signature or origin authentication.

Decryption private keys must be tightly protected, rotated, and access-controlled. SPs must handle decryption failures safely and avoid logging plaintext assertions. If sensitive data does not need transmission, minimize attributes at the IdP.

### 7.5. TLS

Enforce HTTPS for SAML endpoints and manage TLS certificates per organizational procedures. TLS does not replace SAML signatures: Responses traverse browsers or intermediaries, so SPs must still verify signatures and protocol conditions.

## 8. Checking Assertion conditions

A validly signed Response might still not be meant for the SP, not match the current request, or be expired. The SP must validate all conditions.

| Field / condition | Meaning | Check at SP |
|---|---|---|
| Issuer | Issuing entity | Matches configured trusted IdP |
| Destination | Where Response is directed | Matches expected endpoint for transaction |
| AudienceRestriction | Entities allowed to consume Assertion | Contains exact SP Entity ID |
| Recipient | Where subject confirmation is directed | Matches selected ACS |
| InResponseTo | Request ID answered by Response | Matches pending AuthnRequest if SP-initiated |
| NotBefore | Earliest valid time for Assertion | Must not be used before this time, allowing bounded clock skew |
| NotOnOrAfter | Expiration timestamp | Reject once expired |
| SubjectConfirmationData | Subject confirmation criteria | Validate method, recipient, timestamps, and request correlation |
| Response ID / Assertion ID | Message identifiers | Used to detect replay within relevant validity window |
| Status | Processing outcome at IdP | Accept only success statuses per policy |

### 8.1. Audience and recipient

Audience defines which SP or entity may consume the Assertion. Recipient defines the endpoint receiving subject confirmation. These two fields do not substitute for one another.

SPs must compare strictly against configured values rather than similar domains or substrings. An Assertion issued for one SP must never establish a session at another SP.

### 8.2. Destination

The Response Destination must match the expected receiving endpoint. Define the canonical URL published by the SP and handle reverse proxies or load balancers safely. Never construct comparison values from untrusted `Host` headers.

### 8.3. InResponseTo and correlation

In SP-initiated flows, store the outgoing request ID with expiration and usage state. Upon receiving a Response, confirm `InResponseTo` matches a pending, unused request.

Do not merely check that the request ID exists; bind it to the browser session or transaction that initiated the flow. Delete or mark the request consumed once completed to prevent duplicate processing.

### 8.4. Time bounds and clock skew

Validate `NotBefore` and `NotOnOrAfter` against synchronized system clocks. Small, configurable, monitored clock skew may be permitted. Never arbitrarily widen time tolerances to cover up clock synchronization failures.

### 8.5. Replay protection

Maintain a time-bounded cache or state store for processed Response IDs and Assertion IDs. A consumed message must never be accepted again during its validity window.

Replay protection must span all SP instances. If each node maintains only a local cache, the same Response can be replayed to another node and accepted again. Use shared state or system-wide replay protection.

## 9. RelayState and post-login navigation

RelayState is often used to preserve state or navigation targets across a SAML flow. It may be an opaque SP-generated reference or integration-specific data.

If an SP puts arbitrary URLs in RelayState and redirects users there post-login, it can introduce open redirects or phishing. Never treat RelayState as a trusted URL simply because it came back from the IdP.

Recommendations:

- Use random opaque tokens or server-side references bound to the transaction.
- Bind RelayState to the session or AuthnRequest.
- If a redirect destination is needed, permit only internal routes or exact allowlisted destinations.
- Never store tokens, session secrets, or sensitive personal data inside RelayState.
- Validate size and format per binding.
- Never trust client-modified RelayState values.

For SP-initiated flows, bind RelayState to the pending request. For IdP-initiated flows, enforce explicit policies to avoid turning RelayState into an arbitrary redirector.

## 10. NameID, attribute mapping, and account linking

### 10.1. Choosing a stable subject

The SP must define how `NameID` maps to internal accounts. Prefer stable identifiers agreed with the IdP. Emails can change, collide, or be recycled; never automatically treat email as the primary identity key.

Document `NameID` format and semantics: `persistent`, `transient`, `email`, or others. Never assume the IdP always emits the same format unless guaranteed by metadata or contract.

### 10.2. Attribute minimization

Request only needed attributes. If an app needs only subject ID and permission groups, avoid receiving unrelated personal info.

Validate attributes for source, type, cardinality, and interpretation. Never turn arbitrary values like `isAdmin=true` into elevated privileges without an established trust contract and policy.

### 10.3. Account linking

When a SAML user logs in for the first time, the SP may create an account or link to an existing one. Workflows must define:

- Which IdPs are allowed to create accounts.
- Which Entity ID and subject form the unique identifier.
- Whether extra verification is required when linking to an existing account.
- Handling for duplicate or changed emails.
- Unlinking accounts when users leave the organization.
- Revoking privileges and sessions when the IdP disables a user.

Never auto-link accounts solely because an assertion's email matches an internal account's email, unless explicit verification workflows and policies allow it.

### 10.4. Role and group mapping

Mapping IdP groups or roles to app permissions requires allowlists and owners. Avoid accepting all groups and auto-granting privileges. When a group is removed or disappears from assertions, the SP must explicitly update permissions rather than retaining stale roles indefinitely.

## 11. Provisioning and identity lifecycle

SAML SSO primarily conveys authentication info and attributes at login time. It does not completely solve account creation, updates, and deletion lifecycles.

It can be combined with standard provisioning or dedicated workflows:

- Just-in-Time (JIT) provisioning creating accounts on first login.
- SCIM or another provisioning mechanism syncing users/groups.
- Manual admin workflows for apps with sensitive privileges.

When combining SAML with provisioning:

- Define the authoritative data source for accounts and groups.
- Grant permissions only from approved attributes/groups.
- Enforce clear SLAs for disable, suspend, and terminate actions.
- Revoke sessions or refresh credentials when identities are disabled.
- Monitor sync errors and orphaned accounts.
- Never allow JIT to auto-grant admin roles from unverified attributes.

When an IdP stops issuing assertions for a user, existing SP sessions do not close automatically. SPs need session lifetimes, SLO, or provisioning events to manage the lifecycle.

## 12. Single Logout and session management

SLO can help coordinate logout between IdP and SP, but reliability depends on both sides supporting and properly executing the protocol.

An SP should:

- Bind SAML sessions to `NameID`, `SessionIndex`, and the corresponding IdP where available.
- Validate `LogoutRequest` and `LogoutResponse` for signature, issuer, destination, and correlation.
- Invalidate local sessions per policy.
- Prevent logout message replay.
- Log success, failure, or partial outcomes.
- Never treat closing a browser tab as proof that a session was revoked.

If SLO fails, enforce appropriate local session lifetimes and revocation mechanisms. Users and support teams must understand that logging out of one SP may not terminate sessions across all other apps.

## 13. Certificate and key lifecycle

SAML uses certificates/public keys to verify signatures and optionally the SP's public key to encrypt Assertions. Private keys must be protected as privileged credentials.

### 13.1. Certificate rollover

A safe rollover workflow typically includes:

1. Generate a new key pair in a controlled environment.
2. Publish the new certificate in metadata via mutually supported workflows.
3. Update trust on the peer side and verify metadata.
4. Maintain a transition window accepting both old and new keys if needed.
5. Switch signing or encryption to the new key.
6. Verify operations with the new certificate.
7. Remove the old certificate once transition needs expire.

Never swap certificates unilaterally without coordinating with the peer. Avoid keeping multiple stale certificates with unclear purposes.

### 13.2. Protecting private keys

- Store private keys in a secret manager, HSM, or suitable protection mechanism.
- Restrict which humans and workloads can use keys.
- Log access and rotation actions.
- Never place private keys in repositories, images, or tickets.
- Maintain emergency procedures if a key is compromised.
- Separate signing and decryption keys when architecture calls for it.

### 13.3. Monitoring expiration

Monitor certificate expiration and metadata freshness. Alert well ahead of expiration to coordinate between IdP and SP. If a certificate expires or is suspected compromised, know which endpoints are impacted and how to transition trust safely.

## 14. Logging, monitoring, and incident response

### 14.1. Events to record

- IdP and SP Entity IDs.
- Endpoint and binding used.
- Receipt timestamps for AuthnRequest, Response, LogoutRequest, and LogoutResponse.
- Traceable Request ID, Response ID, and Assertion ID.
- Validation outcomes for signature, issuer, audience, recipient, destination, and time conditions.
- Account mapping and provisioning outcomes.
- Certificate fingerprint or key ID per policy.
- Login, logout, rejection, and parser error outcomes.
- Correlation ID and associated application session.

Never log raw SAML Responses, plaintext Assertions, private keys, session cookies, or unneeded personal data. If XML evidence must be retained for forensics, use an access-controlled, encrypted store with explicit retention rules.

### 14.2. Indicators warranting alerts

- Assertions from untrusted issuers.
- Audience, Recipient, or Destination mismatches.
- Missing or already-consumed `InResponseTo`.
- Replayed Response ID or Assertion ID.
- Invalid signatures, disallowed algorithms, or untrusted certificates.
- Unapproved metadata, endpoint, or certificate changes.
- Spikes in failed logins or XML parse errors.
- New attributes or groups altering special privileges.
- Logout failures or unexpectedly persisting sessions.
- Assertions carrying attributes exceeding data contracts.

### 14.3. SAML incident response

1. Identify affected IdPs, SPs, entity IDs, endpoints, and environments.
2. Preserve logs, metadata versions, certificate fingerprints, request/response IDs, and timestamps.
3. Classify failure type: trust, signature, assertion condition, replay, account mapping, or session.
4. If signing key compromise is suspected, coordinate IdP/SP certificate replacement and trust updates over verified channels.
5. Revoke or terminate affected sessions per system capabilities.
6. Audit accounts, groups, roles, and accessed data.
7. Fix metadata, parser, validation, or policy; retest with test transactions.
8. Verify old assertions, old endpoints, and old certificates are no longer accepted as planned.

Never share assertions or metadata containing sensitive info over unprotected support channels.

## 15. Scoped SAML endpoint testing

Testing must explicitly define IdPs, SPs, entity IDs, endpoints, environments, test accounts, and permitted message types. Use only test assertions and test credentials. Never send forged messages to third-party IdPs/SPs outside approved scope.

| Category | Scenario to verify | Expected result |
|---|---|---|
| Metadata trust | Unverified metadata or altered endpoints/certificates | Not automatically trusted |
| Issuer | Assertion from a different IdP | Rejected |
| Signature | Missing, invalid, or disallowed-algorithm signature | Rejected |
| Signature coverage | Consumed Assertion sits outside verified element | Rejected |
| Audience | Assertion meant for another SP | Rejected |
| Recipient / Destination | URL mismatches ACS or expected endpoint | Rejected |
| InResponseTo | Wrong, missing, or expired Request ID | Rejected in SP-initiated flow |
| Time conditions | Future NotBefore or past NotOnOrAfter | Rejected per clock skew policy |
| Replay | Previously used Response or Assertion ID | Rejected |
| XML parser | Malformed XML, duplicate IDs, or external entities | Safely rejected |
| RelayState | Navigation value outside allowlist or unbound to transaction | No redirect to unintended destinations |
| Account mapping | Matching email but different subject/IdP | No auto-linking violating policy |
| Attribute mapping | Disallowed group or role | No privileges granted outside allowlist |
| SLO | LogoutRequest with invalid signature or correlation | Rejected; sessions handled per policy |
| Certificate rollover | New/old keys during transition window | Accepted strictly within trust window |
| Logging | Success, failure, replay, and metadata changes | Audited without storing raw assertions/secrets |

### 15.1. Post-change testing

Re-evaluate when:

- Adding a new IdP or SP.
- Changing Entity ID, ACS, SSO, or SLO endpoints.
- Changing bindings or enabling IdP-initiated SSO.
- Modifying metadata, certificates, or signing algorithms.
- Modifying NameID format, attribute, or group mappings.
- Enabling JIT provisioning or changing SCIM integrations.
- Updating parsers, SAML libraries, or XML security configurations.
- Changing reverse proxies, load balancers, or canonical URLs.
- Updating session policies, replay caches, or SLO.

Each finding should link endpoint, entity, certificate, request/response ID, configuration, owner, and retest result.

## 16. Example: integrating SAML SSO for an HR application

Suppose a company uses a central IdP for employees to access an HR application acting as an SP.

### 16.1. Trust configuration

- IdP has a dedicated Entity ID and SSO endpoint for production.
- SP has a dedicated Entity ID and publishes ACS over HTTPS.
- Both sides exchange metadata via an authenticated, approved channel.
- SP trusts the IdP's signing certificate per verified metadata.
- Attribute release includes only stable subject, work email, and groups needed by the app.

### 16.2. Login flow

1. Employee opens the HR application.
2. SP generates an AuthnRequest, stores the request ID, and redirects the browser to the IdP.
3. IdP authenticates the employee per policy, enforcing MFA when required.
4. IdP sends a Response to the ACS.
5. ACS validates signature, issuer, destination, audience, recipient, InResponseTo, timestamps, and replay.
6. SP maps NameID to the internal account and checks groups against an allowlist.
7. SP creates an app session and writes an audit event.

### 16.3. When an employee leaves the company

The IdP disables the account and stops issuing new assertions. Provisioning integration sends a disable event to the app; the SP revokes sessions and permissions per policy. If SLO is supported, it complements this workflow. The application must not rely solely on the next login attempt to discover the account was disabled.

### 16.4. Layered controls

| Layer | Controls |
|---|---|
| Entity trust | Verified Entity IDs and metadata |
| Endpoint | HTTPS ACS/SSO/SLO, clear bindings and locations |
| Message | Signature, issuer, audience, recipient, destination |
| Transaction | InResponseTo, RelayState, and replay cache |
| Identity | Stable NameID, attribute minimization, group allowlist |
| Session | Local session expiry, revocation, and SLO |
| Key | Certificate rollover, private key protection |
| Operations | Audit, alerts, incident response, and scoped testing |

## 17. Common mistakes

- **Checking only that XML parses cleanly:** syntactically valid XML does not mean the message is trustworthy.
- **Trusting certificates embedded in the Response:** trust anchors must come from verified metadata or configuration.
- **Verifying one node while consuming another:** enables XML Signature Wrapping.
- **Omitting Audience checks:** Assertions meant for another SP get accepted.
- **Ignoring Recipient or Destination:** Responses can be sent to unintended endpoints.
- **Omitting InResponseTo validation:** Responses unrelated to the current request get accepted.
- **Missing replay protection:** the same Response or Assertion can spawn multiple sessions.
- **Accepting arbitrary RelayState:** enables open redirects or login CSRF.
- **Using email as an immutable identity key:** accounts can be mislinked when emails change or get recycled.
- **Assuming SLO guarantees global logout:** an SP may fail to respond or keep local sessions alive.
- **Auto-updating metadata from unverified sources:** trusted endpoints or certificates can be hijacked.
- **No rollover process:** expired certificates cause outages or old keys stay trusted.
- **Logging raw assertions:** exposes PII, subjects, and authentication data.
- **Unchecked privileges from attributes/groups:** IdP data can grant excessive permissions.

## 18. SAML endpoint review checklist

- [ ] Each IdP/SP has a clear owner, Entity ID, environment, and integration scope.
- [ ] Metadata comes from an authentic source with a change review workflow.
- [ ] ACS, SSO, SLO, and Artifact endpoints match metadata and supported bindings.
- [ ] Only configured IdPs are trusted.
- [ ] Response/Assertion signatures are verified using certificates from approved trust.
- [ ] XML parser disables external entities and handles XML structures safely.
- [ ] The verified node is the exact node used to extract subject and attributes.
- [ ] Issuer, AudienceRestriction, Recipient, and Destination are strictly validated.
- [ ] InResponseTo is validated in SP-initiated flows.
- [ ] NotBefore, NotOnOrAfter, and clock skew have explicit policies.
- [ ] Response ID and Assertion ID replay protection is shared across instances.
- [ ] RelayState is bound to the transaction and cannot cause open redirects.
- [ ] IdP-initiated SSO is disabled or protected with dedicated controls.
- [ ] NameID is stable; email is not automatically treated as an immutable identifier.
- [ ] Attributes and groups are minimized, validated, and mapped via allowlists.
- [ ] JIT/SCIM provisioning and account disablement workflows are defined.
- [ ] SLO and local session revocation define clear behavior when a peer fails to respond.
- [ ] Certificates and private keys have owners, protection, rotation, and revocation workflows.
- [ ] Logs are traceable without storing plaintext assertions or unneeded secrets.
- [ ] Alerts exist for signature failures, replay, metadata drift, and certificate expiry.
- [ ] SAML testing occurs within approved scope and after modifications.

## Conclusion

SAML endpoints form the identity-exchange boundary between IdPs and SPs. Protecting them demands accurate trust and metadata management, XML signature verification on the exact consumed payload, checks on audience/recipient/destination/timing/correlation, replay protection, and RelayState controls. NameID, attributes, sessions, SLO, and certificates also require clear lifecycles. When endpoints are inventoried, monitored, and tested within an approved scope, organizations reduce risks of impersonation, faulty account linking, and unauthorized access through SSO systems.
