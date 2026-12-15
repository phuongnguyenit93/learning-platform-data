# Authentication requirement

## 1. What is an authentication requirement?

An **authentication requirement** is a specification of the evidence a system must collect, how that evidence is verified, and the conditions under which a subject requesting access is accepted. A subject can be a user, an administrative account, an application, or another service.

After a successful authentication, the system typically issues a time-limited session or authentication credential to process subsequent requests. Therefore, authentication requirements must cover the entire lifecycle: method enrollment, sign-in, step-up authentication, session maintenance, revocation, lost authenticator handling, and account recovery. Specifying only the sign-in form misses many paths that can lead to account takeover.

In security requirements engineering, the goal is not to write a technology checklist such as "use JWT, OAuth, and MFA." The goal is to translate risks into conditions the system **must enforce**, which can be linked to architecture and verified through testing or operational evidence.

For example:

> Before changing the MFA method of an administrative account, the system must require a fresh authentication using a previously enrolled method. An existing sign-in session alone is not sufficient to complete the change.

This sentence describes the behavior to protect. To become a complete requirement, it also needs to define what "fresh" means, which methods are accepted, the case where the user loses their method, and the corresponding test criteria.

### 1.1. Distinguishing related concepts

| Concept | Question to answer | Example |
| --- | --- | --- |
| Identification | Who does the subject claim to be? | Entering a username or sending an application identifier. |
| Authentication | Does the subject have valid evidence for the claimed identity? | Proving control of a private key, password, or enrolled authentication method. |
| Authorization | Which actions is the subject permitted to perform on which resources? | A signed-in user may only view invoices within their granted scope. |
| Identity proofing | How does the account relate to a real-world individual or organization? | Verifying identity when opening an account type that requires real-world identification. |

A successful sign-in does not automatically prove the user has administrative privileges. Verifying an email address only proves control of the mailbox at the time of the check; it does not implicitly prove legal identity. Separating these concepts helps avoid placing misplaced expectations on the authentication mechanism.

## 2. Starting from assets, subjects, and threats

Before choosing authentication methods, it is necessary to determine what is being protected, who needs access, and which parties the system trusts.

A development team should answer at least the following questions:

- What groups of subjects exist: guests, regular users, employees, administrators, automated jobs?
- Which actions cause severe consequences if an attacker performs them on behalf of someone else?
- What trust boundaries exist between browsers, mobile apps, the authentication service, the identity provider, and business services?
- Can an attacker guess passwords, use leaked credentials, trick users into entering codes, steal sessions, or abuse customer support?
- When the identity provider or code delivery channel goes down, how must the system handle access?
- What recovery paths exist for users who lose a device or get locked out, and how could those paths be abused?

### 2.1. Running scenario

Suppose a business portal has three account groups:

1. Customers viewing information and updating profiles.
2. Support staff viewing data within their job scope.
3. Administrators changing security policies and managing privileged accounts.

Internal services also need to call each other's APIs. The system uses a centralized identity provider, but the application remains responsible for verifying sign-in results and managing its own sessions.

The design team identifies several risks:

| Risk ID | Threat scenario | Consequence to prevent |
| --- | --- | --- |
| R-A01 | Using leaked username and password pairs for large-scale sign-in attempts. | Account takeover and data access. |
| R-A02 | Tricking an administrator into entering their password and one-time code on a fake page. | Access to privileged functions. |
| R-A03 | Stealing an active session from a device or through an application vulnerability. | Continuing to operate on behalf of the victim. |
| R-A04 | Abusing account recovery to replace the victim's authentication method. | Bypassing the primary sign-in mechanism. |
| R-A05 | The application accepts a token intended for another system or issued by an untrusted party. | Identity spoofing across system boundaries. |
| R-A06 | Attacking the authentication service or causing mass account lockouts. | Legitimate users unable to access the system. |
| R-A07 | Exposure of keys or secrets shared across multiple services. | Workload impersonation and difficulty determining access origin. |

This is an illustrative model for constructing requirements. The time thresholds and attempt counts appearing in later sections are **design assumptions for this scenario**, which must be adjusted based on risk, user experience, and operational capability of each system; they are not mandatory values for every product.

## 3. Structure of a verifiable requirement

A good authentication requirement should include all of the following components:

| Component | Content to record |
| --- | --- |
| Identifier | A stable ID to link design, source code, tests, and evidence. |
| Subject and scope | Who it applies to, which flows, which channels, and which environments. |
| Trigger condition | Sign-in, method change, API request, or performing a sensitive operation. |
| Required behavior | What the system must accept, reject, additionally require, or revoke. |
| Measurable bounds | Validity duration, authentication freshness, revocation time, or load threshold. |
| Failure cases | Outcome when evidence is missing, expired, a service fails, or replay is detected. |
| Risk linkage | Which threat is reduced and what residual risk remains. |
| Acceptance criteria | Observable inputs, actions, and expected results. |
| Ownership | Implementing component, owning team, and evidence provider. |

A phrasing template that can be used is:

> When **[condition]**, **[component]** must **[behavior]** for **[subject scope]**, within **[bounds]**. If **[failure condition]**, the system must **[safe outcome]**. The requirement is verified by **[test or evidence]**.

### 3.1. From vague wishes to concrete specifications

| Insufficiently clear wish | Verifiable specification |
| --- | --- |
| "Sign-in must be secure." | Only create a privileged session after verifying an approved method for the administrator group and checking authentication evidence in the current flow. |
| "Tokens must expire quickly." | Password reset tokens are valid for at most 15 minutes from issuance, are single-use, and become invalid once a new request is issued for the same account. |
| "Brute-force protection exists." | After 5 failures within a 10-minute sliding window for the same account, delay the next check by at least 30 seconds; simultaneously apply per-source limits and global limits at the ingress. |
| "Sign-out must delete the session." | After the server confirms sign-out, all copies of that session identifier must be rejected at verification points within the application scope in at most 60 seconds. |
| "Logging is enabled." | Log the authentication outcome event, timestamp, correlation ID, and appropriate internal identifier; do not log passwords, one-time codes, recovery tokens, or session cookies. |

If one requirement contains multiple behaviors with independent acceptance criteria, it should be split into smaller IDs. For example, "MFA, password-guessing protection, session revocation, and complete logging" are four different responsibility areas, difficult to accept as a single requirement.

## 4. Specifying authentication methods by risk level

### 4.1. Choosing the required assurance level

Not every flow needs the same level of assurance. A session used to view public content differs from a session that permits changing security configurations. However, classification must be based on impact and threat model, not merely on role names.

For the illustrative business portal, the policy could be:

| Group or operation | Illustrative requirement | Objective |
| --- | --- | --- |
| Regular customer sign-in | Enrolled method, plus mechanisms to detect and limit anomalous sign-in attempts. | Reduce unauthorized access and large-scale abuse. |
| Staff accessing business data | Mandatory MFA per organizational policy. | Reduce reliance on a single secret that can be leaked. |
| Administrator sign-in | Mandatory method with phishing resistance by protocol design, such as properly configured WebAuthn. | Reduce the risk of evidence being used on a fake site. |
| Changing MFA method or recovery email | Fresh authentication with an existing method and dedicated controls for sensitive changes. | Prevent a stolen session from taking over the recovery path as well. |
| Services calling internal APIs | Dedicated workload identity, time-limited credentials, and verification of issuer and audience. | Limit impersonation and reduce blast radius if a secret is exposed. |

Accepted methods, enrollment conditions, fallback policies, and who has authority to modify the policy must be clearly specified. An "MFA enabled" field in the database does not prove the current sign-in completed MFA; decisions must rely on evidence from the specific authentication attempt or session.

### 4.2. MFA and phishing resistance

Factors are typically categorized into something the user knows, something they have, and biometric characteristics. Two secrets in the same "something the user knows" category, such as a password and a security question, do not inherently form two independent factors. MFA is multi-factor authentication; requirements must specify which combination of methods satisfies the policy.

It is necessary to distinguish **multi-factor** from **phishing-resistant**. A one-time code may add a possession factor, but the user can still be tricked into relaying the code to an attacker while the code remains valid. When risk requires phishing resistance, the specification must state the required property and qualifying methods rather than merely writing "enable MFA."

For WebAuthn or passkeys, requirements must clarify the relying party, allowed origins, challenge verification, user verification policy, and credential lifecycle policy. An origin is the web source consisting of protocol, hostname, and port; a credential is the information or key pair registered for authentication. Choosing this technology does not eliminate the need to protect method enrollment, account recovery, and post-sign-in sessions. If the organization requires keys that cannot be exported from a device or requires restricting to managed devices, that must be specified separately; do not infer such properties from the name "passkey."

### 4.3. Enrolling and changing methods

An authentication method is only trustworthy when bound to the right account through a trustworthy process.

Requirements must cover:

- Mandatory evidence before enrolling the first method and additional methods.
- Binding the challenge to the account, purpose, enrollment flow, and expiration time.
- Behavior when the user cancels, the challenge expires, or two requests complete concurrently.
- Fresh authentication before removing or replacing a method protecting the account.
- Notification of changes via a pre-existing channel, consistent with data policy.
- Handling accounts that no longer have a method meeting policy.

Do not allow a session just recovered through a weaker path to automatically grant permission to replace all privileged methods without corresponding controls.

## 5. Requirements when the system supports passwords

### 5.1. Creating, entering, and changing passwords

The specification must define minimum length, maximum supported length, character handling, and checks for guessable or known-leaked passwords. These decisions must remain consistent across registration, password change, and sign-in.

An illustrative policy may require supporting passwords at least 64 characters long, allowing pasting and password managers, and rejecting values present in the system's blocklist of prohibited passwords. This is length support capability; it does not mean every user must set a password of at least 64 characters. Maximum limits and error messages must be clear; the system must never silently truncate a password and authenticate the remainder.

Minimum length and additional conditions must be finalized based on the actual sign-in method, whether MFA is present, and organizational policy. Do not use character-composition rules or periodic rotation schedules as the sole proxy for security level. When there is evidence of credential exposure, an appropriate invalidation and reset flow is needed.

### 5.2. Storing and protecting secrets

Password storage requirements must be distinguished from general data encryption:

- Do not store passwords in plaintext or in a reversibly encrypted form for reuse.
- Store a verifier generated by an adaptive password-hashing function, with a unique salt and approved cost parameters. A salt is a per-password unique value ensuring identical passwords do not produce the same verifier.
- Record the algorithm version and parameters to support upgrades upon successful authentication or through a designed migration process.
- Restrict read access to verifiers; do not let this data appear in logs, support tools, or API responses.
- If using an additional secret such as a pepper, specify where it is managed, access permissions, rotation, and the plan if that secret is compromised. A pepper must be managed separately from verifier data by design.

Do not apply a single fixed hashing cost across all infrastructures. Criteria must connect to measurements on the target environment: resistance against offline guessing, acceptable latency, concurrent load, and how to prevent attackers from turning resource-intensive hashing into a denial-of-service vector.

### 5.3. Limiting password guessing and account existence disclosure

Measures against sign-in guessing must coordinate multiple dimensions. Limiting only by IP can miss distributed botnets; limiting only by account can be abused to lock out victims' accounts.

With the illustrative threshold of 5 failures in 10 minutes, it is also necessary to specify:

1. When the counter starts and ends; whether the window is sliding or fixed.
2. How application nodes share throttling state.
3. Whether a correct sign-in resets the counter and under what conditions.
4. Whether web, mobile, API channels, and legacy flows are all subject to the same policy.
5. Where per-source, network-range, device, or global limits are applied.
6. What way legitimate users have to regain access without creating a control bypass.

Responses for a non-existent account and an incorrect password should use a unified public message, avoiding status codes or response structures that directly reveal account existence. Testing must also examine timing differences large and consistent enough to be exploited; do not assume merely changing message text eliminates all inference channels.

## 6. Sign-in sessions, tokens, and reauthentication

### 6.1. Successful authentication does not end responsibility

After sign-in, a session or token typically becomes the evidence for subsequent requests. A token is data carrying information or usage rights that the recipient verifies according to protocol. If that evidence is stolen, an attacker can act without knowing the password. Therefore, session management is a direct part of authentication requirements.

Requirements must define:

- Session IDs or tokens generated using an appropriate random source with approved unpredictability for the secret portion; if tokens are signed, separate requirements for keys and signature verification must exist.
- When session IDs are newly created or rotated, including at sign-in and upon privilege elevation.
- How they are transmitted and stored on each client type; authentication evidence must not be sent over unprotected connections. TLS hops, TLS termination points, and the trust scope beyond that point must be defined.
- Idle timeout conditions and absolute lifetime.
- Ability to view and terminate individual sessions or all sessions of an account.
- Maximum time for revocation to take effect across all relevant components.
- Behavior when an account is disabled, suspected of compromise, or has its security methods changed.

For browser session cookies, specify domain/path scope, `Secure`, `HttpOnly`, and a `SameSite` policy suited to the application flow. These attributes must accompany defenses against Cross-Site Request Forgery (CSRF) and mitigation of Cross-Site Scripting (XSS). `HttpOnly` restricts JavaScript from reading the cookie but does not prevent all unauthorized actions through a compromised browser.

### 6.2. Example session policy

| Session type | Idle timeout | Absolute lifetime | Requirement for sensitive operations |
| --- | --- | --- | --- |
| Customer | 30 minutes | 12 hours | Require fresh authentication depending on operation type. |
| Staff | 15 minutes | 8 hours | Additional authentication when changing security factors. |
| Administrator | 15 minutes | 8 hours | Fresh authentication evidence no older than 5 minutes before changing security configuration. |

"Activity" must be defined. Background polling calls or token refreshes should not automatically count as active user activity if the policy's goal is to terminate abandoned sessions. Technical renewals must also not silently reset the absolute lifetime.

### 6.3. Revocation and limitations of self-contained tokens

Removing a token from a browser only ends the ability to use the token from that location; a stolen copy may still be accepted server-side.

If the system uses self-contained tokens and only verifies signatures, tokens may continue to be valid until expiration. A requirement such as "revoke within 60 seconds" must have an architectural mechanism that satisfies it: state lookup, revocation list, session versioning, centralized introspection, or an appropriate token lifetime. Choosing the mechanism is a design decision; the ability to meet the bound is what must be verified.

For refresh tokens—tokens used to obtain new access credentials—state the lifetime, scope, storage location, and rotation policy. If per-use rotation is chosen, specify handling of reused old tokens, relationships among tokens in the same family, and valid concurrent requests. A replay-detection policy lacking clear concurrency rules can log users out erroneously or let attacks slip through.

### 6.4. Binding reauthentication to the operation

Reauthentication must bind to the exact account, session, and requested action. A generic client-sent flag like `recentlyAuthenticated=true` is not trustworthy evidence.

For example: before changing a recovery email, the server requires fresh authentication evidence no older than 5 minutes and issues a short-lived continuation grant for that specific operation. Evidence used to change an email does not automatically allow deleting MFA or creating service credentials.

If an action has critical parameters, define which parameters the confirmation evidence binds to and how to handle changes to those parameters. The objective is to prevent a user from confirming one thing while the system executes another.

## 7. Account recovery and fallback paths

### 7.1. Recovery is an alternative authentication flow

The primary sign-in path may be strong, yet the entire account can still be taken over if "forgot password," lost MFA, or customer support functions are easy to abuse.

At a minimum, specify:

- Who may initiate the process and what evidence is sufficient to complete it.
- Which recovery channels are accepted for each account group.
- Validity duration, usage count, and how recovery tokens or codes are invalidated.
- Request and verification rate limits, including notification delivery requests.
- Which changes force revocation of old sessions or credentials.
- Options when both the device and recovery channel are lost.
- Special procedures for privileged accounts and approvers.

Security questions based on easily guessed or searchable personal information should not be treated as strong evidence. A support request must also never automatically bypass controls simply because the requester knows the victim's name, phone number, or job title.

### 7.2. Password reset token example

A specification may require:

> Password reset tokens must be unpredictable, bound to one account and the reset purpose, valid for at most 15 minutes, usable successfully only once, and invalidated when a new reset request is issued for the same account. The server stores only a token verifier rather than the plaintext token. Token consumption and password update must ensure that two completions cannot occur from the same token under concurrent processing.

Additional conditions in the illustrative scenario:

- The recovery initiation API returns a unified public message regardless of whether the account exists.
- The page receiving the token does not send the token to application logs, analytics tools, or third-party resource requests; URLs and referrer policies are designed to limit leakage.
- Opening the link with a read request does not automatically consume the token; the password-setting action must be explicitly confirmed to prevent link scanners from accidentally consuming the token.
- After a password reset, revoke existing sessions within at most 60 seconds and require signing in again.
- Resetting a password does not automatically disable MFA. Lost MFA goes through a separate flow with an appropriate level of assurance.
- Change notifications are sent to a previously verified contact channel per organizational policy.

Backup codes, if supported, must also have single-use rules, verifier storage, attempt throttling, and invalidation of the old batch when generating a new batch.

### 7.3. Emergency accounts

If operations require emergency access accounts when the identity provider suffers an outage, this must be a pre-designed exception: dedicated identity, minimal scope, controlled credential custody, usage approval, monitoring, and post-use credential rotation per policy. Do not turn emergency accounts into everyday shared passwords or an automatic fail-open mechanism when authentication errors occur.

## 8. Identity federation and cross-system authentication

### 8.1. Federated sign-in

When using an external identity provider, responsibilities must be clearly delineated. The provider authenticates the user; the receiving application remains responsible for verifying the protocol, outcome, and session-creation conditions.

If choosing OpenID Connect (OIDC), a protocol providing an identity layer on top of OAuth, specify at least:

- List of trusted issuers and how trust configurations are selected.
- How signatures, allowed algorithms, keys, audience, and expiration are verified.
- Verification of `nonce` when the applicable flow requires it; binding the response to the initiated sign-in transaction, including `state` per flow design.
- Registering and validating redirect URIs (the address receiving redirect results); using PKCE for the Authorization Code flow per chosen policy. PKCE binds authorization code exchange to the initiator of the flow using a temporary secret.
- How subject identifiers map to internal accounts; do not automatically merge accounts solely due to matching emails.
- Which evidence demonstrates that the method or authentication level meets policy, and which values are accepted from which providers.
- Behavior during key rotation, clock skew within allowed bounds, provider downtime, or disabled accounts.

In OIDC design, an ID token provides information about the authentication event to the client; an access token enables resource access according to the protocol and granted scopes. Do not accept any token with a valid signature by default for all purposes. OAuth itself is an authorization framework; sign-in requires well-defined identity protocols and verification.

A token with a valid signature must still be rejected if it has the wrong issuer, wrong audience, wrong usage type, or fails to meet application policy.

### 8.2. Service and workload identities

A workload is an executing unit of software, such as a service or background job. For machine-to-machine communication, requirements must state what identity the credential represents: an application, a workload, an environment, or a specific running instance. Do not use a shared user account for all automated jobs.

Example requirement:

> Each production workload must have a dedicated identity. APIs only accept credentials issued for the correct audience and within validity. Development credentials must not authenticate as production identities. When a workload is disabled, all new authentication attempts must be rejected immediately and issued credentials must lose access within the published revocation window.

The design may choose mTLS (mutual TLS authentication using certificates), short-lived tokens, or infrastructure workload identification mechanisms. Issuance, key storage, rotation, revocation, and behavior when the credential-issuance mechanism fails must be specified. Permissions a workload receives after authentication belong to separate authorization requirements linked to the same identity.

## 9. Logging, data, and incident behavior

### 9.1. Observable evidence

Events to consider include successful or failed sign-ins, throttling triggers, step-up authentication requests, method enrollment or removal, recovery, session creation, revocation, and emergency account usage.

Each event type needs a clear schema: timestamp, event type, outcome, internal reason code, correlation ID, emitting component, and internal account identifier when resolved. Source or device details may only be collected and retained according to approved purposes and data policies.

Do not log passwords, private keys, one-time codes, recovery tokens, access tokens, refresh tokens, or session cookies. If events need to be correlated by session, use a dedicated non-authenticating observation identifier instead of logging the session secret directly.

Logging requirements must also state read permissions, retention duration, integrity, and handling of user-controlled data to prevent log injection. Excessive logging without protection can create an additional source of credential leakage.

### 9.2. Metrics and alerts

Useful metrics include failure rate by flow group, throttling trigger counts, MFA completion rate, recovery counts, sign-in latency, and actual revocation propagation time.

An illustrative alert requirement:

> When the same administrator account experiences at least 20 failed authentication attempts within a 5-minute sliding window, the monitoring system must generate an alert within at most 2 minutes after reaching the threshold. The alert contains the internal account ID, timestamp, and correlation ID, and contains no authentication secrets.

Alert aggregation, handling of duplicate events, and the responsible responder must be specified. Alert thresholds support operations; they do not replace preventive controls in the sign-in flow.

### 9.3. Availability without silently lowering policy

When evidence cannot be verified due to a dependency failure, the system must not treat that failure as successful authentication. This does not mean all existing sessions must be terminated immediately: clearly decide what can still be verified with trusted data already held, which data may be cached, and the lifetime of that cached data.

For example:

- Do not allow administrator sign-in with only a password when the MFA service is down.
- Continue accepting tokens only with existing trusted keys within approved cache lifetimes and conditions; do not dynamically fetch keys from arbitrary addresses supplied by the token.
- If the revocation state store is unreachable, apply the finalized policy per session type; do not let each service choose different behavior independently.
- Set timeouts, queue limits, and resource budgets for authentication flows so dependency failures do not bring down the entire application.

Performance requirements must also be measurable. For instance, server-side processing time at the 95th percentile does not exceed 2 seconds at 100 sign-in requests per second on the stated acceptance configuration, excluding user MFA input time. The 95th percentile means at least 95% of measurements do not exceed that value. Load scenarios must include failed sign-ins and rate-limiting activity rather than measuring only the success path.

## 10. Illustrative requirement set linked to risks

The table below is an abridged requirement set for the hypothetical business portal. The policies and thresholds above serve as a baseline so each row is traceable. This is an illustrative framework; parameters referencing policies must be finalized before serving as actual acceptance documentation.

| Requirement ID | Required behavior | Risk | Implementing party | Primary acceptance evidence |
| --- | --- | --- | --- | --- |
| AUTH-01 | Only create an administrative session after verifying an approved phishing-resistant method; both primary sign-in and fallback paths must comply with corresponding policy. | R-A01, R-A02 | Identity team and admin application. | Paths missing the method are rejected; valid evidence is accepted only for the matching transaction. |
| AUTH-02 | All password sign-in channels apply at least a 30-second delay after 5 failures within a 10-minute sliding window, along with defined source and global limits. | R-A01, R-A06 | Access gateway and authentication service. | Distributed attempts across multiple nodes share the same counter; tests state the limits of source identification. |
| AUTH-03 | Changing security configurations requires fresh authentication no older than 5 minutes using a policy-compliant method; evidence binds to session and operation. | R-A03, R-A04 | Business backend and authentication service. | An active session with stale evidence is insufficient to execute the operation. |
| AUTH-04 | A revoked session ID must become invalid at all verification points of the application within at most 60 seconds. | R-A03 | Session platform team and APIs. | Replaying a copy of the session ID after the revocation deadline is rejected across all test nodes. |
| AUTH-05 | Password reset tokens expire in 15 minutes, are single-use, invalidate upon new token issuance, and do not disable MFA. | R-A04 | Account service. | Tests for expiration, old tokens, reuse, and two concurrent completions. |
| AUTH-06 | Only accept federated sign-in results matching the right issuer, audience, validity period, transaction, and method policy. | R-A05 | Identity integration layer. | Reject tokens with valid signatures but wrong audience or wrong transaction. |
| AUTH-07 | Log authentication and method-change events per schema; strip secrets before all registered log sinks. | R-A01–R-A05 | Authentication and observability teams. | Inspect log sinks across both success and failure paths for absence of test secrets. |
| AUTH-08 | MFA provider failures must not cause administrator sign-in to downgrade to single-factor password. | R-A02, R-A06 | Identity and operations teams. | Simulating dependency failure still refuses to create a non-compliant session. |
| AUTH-09 | Each workload has a per-environment identity, checks audience, and has defined rotation and revocation mechanisms. | R-A07 | Platform team and service owners. | Credentials for the wrong environment or wrong audience are rejected; revocation time is measured. |

Requirement IDs must appear in corresponding designs and link to test cases. If session policies or recovery paths change, the team must identify which requirement IDs and evidence are affected.

## 11. Example of a complete specification for one requirement

### AUTH-03 — Fresh authentication before changing security methods

**Objective:** Reduce the likelihood that a stolen session is used to gain long-term control over an account.

**Scope:** APIs for changing recovery email, enrolling or removing MFA, and modifying administrative security configurations. The procedure for losing all methods belongs to a separate recovery flow and must not be marked complete by this same rule.

**Preconditions:** The user already holds a valid session; the server identifies the account, session type, and applicable method policy.

**Required behavior:**

1. The server must determine the most recent authentication completion timestamp from a trusted source, never accepting a client-declared timestamp.
2. Evidence must be no older than 5 minutes at the time of change approval and must satisfy the policy for the operation. Evidence in the future beyond approved clock skew must be rejected.
3. Without qualifying evidence, the API must not alter security state and must require step-up authentication.
4. The step-up challenge must have a maximum lifetime of 5 minutes, bound to the account, session, and operation type. Success grants a single-use continuation permission for that exact operation within at most 2 minutes and without exceeding the authentication evidence freshness limit.
5. The server must re-check conditions at the time of executing the change, consuming the continuation permission and updating state in a way that prevents two successful uses.
6. Upon success or failure, log the event per logging policy; do not log secret evidence contents.
7. Upon dependency failure or insufficient evidence, leave security state unchanged and return a handleable failure result to the client.

**Acceptance criteria:**

| Case | Setup and action | Expected result |
| --- | --- | --- |
| Qualifying evidence | Same account and session, right operation, authenticated 2 minutes ago. | Permitted to complete once if other conditions are met. |
| Stale evidence | Authentication is older than 5 minutes at approval time. | No data changed; fresh authentication required. |
| Wrong session | Use evidence from session A to perform change through session B. | Rejected; state unmodified. |
| Wrong operation | Use continuation permission for email change to delete MFA. | Rejected; evidence for the specific operation required. |
| Replay | Reuse continuation permission after one completion. | Subsequent attempt rejected. |
| Concurrent requests | Send two change requests with the same continuation permission. | At most one request permitted to complete using that permission. |
| Delayed past freshness | Authenticate at minute 0, issue continuation permission at minute 4, execute after minute 5. | Rejected because evidence is no longer fresh enough, even though the continuation permission's own 2-minute window has not elapsed. |
| Dependency failure | Disconnect verification service during step-up flow. | No data changed and no automatic fallback to a weaker method. |

**Acceptance evidence:** API test results, concurrency test results, dependency failure tests, and sample events stripped of secrets. Requirement owner is the product security team; the account team implements, QA verifies, and operations monitors production errors.

## 12. Linking requirements to architecture and testing across the SDLC

### 12.1. Allocation of responsibility

One requirement may need multiple components working together. For example, sign-in rate limiting may begin at the access gateway, share state at the authentication service, and raise alerts in the monitoring system. Lacking an end-to-end owner easily creates gaps between teams.

For each requirement, the following traceability chain should be maintained:

```text
Assets and protection goals
  -> Threat scenarios / risks
    -> Authentication requirement ID
    -> Architectural decisions and components
    -> Test cases + evidence
    -> Operational metrics + responder
```

Example for AUTH-04:

```text
R-A03: Stolen session copy
    -> AUTH-04: Revocation effective within at most 60 seconds
    -> Session state store + change propagation mechanism + API enforcement checks
    -> Replay tests across multiple nodes, including nodes with cached data
    -> Measure revocation latency and alert when threshold exceeded
```

If the architecture has no way to check revocation before token expiration, the team must change the design or surface the actual limitation for an explicit risk-acceptance decision. Do not keep a "60 seconds" promise in documentation when the system cannot achieve it.

### 12.2. Layers of evidence

| Verification layer | Verification examples | Points to note |
| --- | --- | --- |
| Configuration and design | Allowed methods, session lifetimes, key sources, cookie scope. | Must verify the configuration actually deployed. |
| Unit | Evidence age calculation, expiration rules, method-policy mapping. | Insufficient to prove behavior across multiple components. |
| Integration | Identity callbacks, session creation, password changes, revocation. | Include malformed data and untrusted dependencies. |
| End-to-end | Web, mobile, API, recovery links, sensitive operations. | Cover all active access paths. |
| Concurrency and distributed | Concurrent single-use token consumption, cross-node counters, revocation latency. | Test atomicity and caching effects. |
| Failure and load | MFA timeout, session store outage, failed sign-ins under heavy load. | Verify failure behavior and resource budgets. |
| Operations | Alerts, missing events, key rotation, emergency accounts. | Use test data; obtain response and recovery evidence. |

Failure cases often provide stronger evidence than merely proving a valid user can sign in. For example, a token with a valid signature but wrong audience is a mandatory case when the risk lies at trust boundaries.

### 12.3. Maintaining requirements post-release

Authentication requirements should be reviewed when adding access channels, changing identity providers, modifying MFA policies, introducing new sensitive data into the system, or when an account takeover incident occurs.

Every exception needs a scope, owner, residual risk, compensating control, expiration date, and removal plan. An exception without an end date easily becomes a long-lived weak sign-in path.

When thresholds or methods change, documentation, deployment configurations, test criteria, and observability must all be updated. Test evidence from an old version does not automatically prove the requirement is still met after a change.

## 13. Common specification mistakes

| Mistake | Why it causes problems | How to fix |
| --- | --- | --- |
| Writing only "use JWT" or "use OAuth." | Technology names do not describe subjects, trusted parties, revocation, or rejection conditions. | State the properties and behaviors to achieve, then link to architectural choices. |
| Protecting only primary sign-in. | Legacy flows, password reset, or support can become bypass paths. | Enumerate the entire lifecycle and all fallback paths. |
| Assuming any MFA is phishing-resistant. | Evidence can be relayed in a real-time phishing attack. | Explicitly state the threat model and properties of permitted methods. |
| Using account state instead of session evidence. | An account may have MFA enrolled, yet the current session has not completed MFA. | Check the session's authentication context and policy compliance level. |
| Locking accounts indefinitely after a few failures. | Attackers can cause denial of access for victims. | Specify delays, multi-dimensional limits, and a controlled recovery path. |
| Treating sign-out as deleting client-side data. | A stolen session copy can still work. | Require server-side revocation and propagation time bounds. |
| Checking only that a token has a valid signature. | Tokens for the wrong audience, wrong type, or wrong transaction may be accepted. | Validate the full trust context per protocol and policy. |
| Disabling MFA during password reset. | A weak recovery channel can negate all other protective layers. | Separate workflows and require commensurate evidence. |
| Logging secrets for easier debugging. | Anyone with log read access can gain sign-in capability. | Design dedicated observable events and inspect log sinks. |
| Not finalizing dependency failure behavior. | Components may silently downgrade policy or block the wrong users. | Specify each failure case and verify via simulation. |

## 14. Applied exercise

A team proposes the requirement: "The system must support secure sign-in, have MFA, auto-expire sessions, and allow recovery when a phone is lost."

Convert this requirement into an acceptance-ready specification:

1. Select at least two subject groups and three actions with differing impact levels.
2. Identify at least four threats, including session hijacking and recovery abuse.
3. Write uniquely identified requirements for sign-in methods, MFA enrollment, attempt throttling, sessions, reauthentication, and lost MFA.
4. For each requirement, specify scope, rejection conditions, measurable bounds, and responsible components.
5. Design at least one success case, one failure case, and one boundary or concurrency case for each critical flow.
6. Specify evidence for session revocation time and behavior when the identity provider goes down.

Example partial answer for a lost phone: an active session alone is insufficient to remove MFA; the user must prove identity via an enrolled backup method or an approved support workflow. After recovery, the lost credential must be revoked, enrolling a new method must require evidence, and all changes must be logged and notified per policy. Details such as waiting periods, approvers, and post-recovery session validity must be finalized as separate requirements.

A requirement set achieves its purpose when designers know what to build, testers know what to test, and operators know what signals indicate a control is no longer operating as committed. That is how identity protection goals are transformed into concrete security commitments across the development lifecycle.
