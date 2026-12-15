# Authentication Context

> **Chapter:** Authentication context  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. Learners will understand how to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Modeling and using authentication context as evidence with clear provenance, timestamp, method, and assurance level; helping applications decide when the current session is sufficiently trustworthy and when re-authentication or step-up is required.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what authentication context is and distinguish it from credentials, identity profiles, sessions, access tokens, and authorization context.
2. Describe key attributes: subject, issuer, authentication time, method, factors, assurance level, issuing authority, and session binding.
3. Distinguish authentication time from token issue time, session creation time, and request time.
4. Read and interpret context claims in OIDC such as `auth_time`, `acr`, `amr`, `iss`, `sub`, and `sid` according to the contract with the issuer.
5. Understand how SAML represents authentication context via `AuthnContextClassRef`, `AuthnInstant`, and related attributes.
6. Design assurance and freshness policies for different operations without inferring assurance solely from the number of factors.
7. Store, transmit, and verify context server-side; never trust self-asserted authentication flags from the client.
8. Design step-up authentication, handle recovery, prevent downgrade/replay attacks, and test the trust boundaries of authentication context.

## 1. What is Authentication Context?

**Authentication context** is a structured set of information describing how a subject was authenticated, at what time, by which component, and at what assurance level.

A login attempt has more than just a pass/fail outcome. To make secure decisions, an application often needs to know additional details:

- Which subject was authenticated?
- Which issuer or authentication system produced the result?
- Which method did the user use: password, passkey, certificate, OTP, or a combination of methods?
- How many independent factors were used, and do they satisfy the policy?
- When did the authentication occur?
- Was user presence or user verification confirmed?
- Is the method phishing-resistant?
- Is the result bound to a specific transaction, device, key, or session?
- Is the context still fresh enough for the requested operation?

For example, two users both log in successfully, yet their contexts differ:

- User A uses a password and a TOTP code.
- User B uses a passkey with user verification on the authenticator.
- User C uses an existing IdP session and signs in via SSO without re-authenticating during the current application access.

All three may receive an application session, but their phishing resistance, authentication time, and step-up requirements can differ. If the application only stores `authenticated=true`, it discards the information needed to enforce appropriate policies.

### What Authentication Context Is Not

- **Not a credential:** context describes the evidence used; it is not a password, OTP seed, private key, or passkey secret.
- **Not an identity profile:** name, email, department, and avatar describe user attributes, not how the user just authenticated.
- **Not a session:** a session is the access state maintained across requests; context is a piece of data that can be attached to a session.
- **Not an access token:** a token is a credential presented to a resource server; a token may carry some claims about the authentication context.
- **Not an authorization decision:** context supplies data to the policy; final permissions also depend on the resource, action, subject, tenant, and business state.

## 2. Why Do Applications Need Authentication Context?

If every successful login is treated identically, an application can easily grant overly broad permissions or retain high privileges for too long.

Authentication context helps applications:

- Require stronger authentication before changing a password, recovery email, or authenticator.
- Restrict sensitive operations if the session was created through a weaker fallback.
- Verify whether authentication is sufficiently recent before approving a transaction.
- Distinguish a session logged in with a passkey from a session using a password or recovery.
- Make step-up decisions when risk increases.
- Apply consistent policies across multiple applications or resource servers.
- Investigate incidents by knowing which credential and which issuer created the session.

### Example Action-Based Policies

| Action | Acceptable Context | Why |
| --- | --- | --- |
| View public content | Valid session, recent authentication not required. | Low impact. |
| View personal profile | Valid, unexpired authenticated session. | Private data requires a verified subject. |
| Change recovery email | Recent re-authentication using a sufficiently strong method. | This change affects account recovery capability. |
| Add/remove passkey | Policy-driven step-up, verifying the correct account and transaction. | This operation can transfer account control. |
| Grant administrative privileges | High assurance, fresh authentication, and separate admin authorization check. | Impact of abuse is very high. |
| Approve high-value transaction | Strong, fresh context bound to the exact transaction. | Reduces replay risk or erroneous approval. |

These are design examples, not a universal assurance table for every organization. Policies must be based on assets, impact, user base, and the capabilities of the authentication system.

## 3. Components of an Authentication Context

There is no single mandatory object schema for every application. An internal model typically includes the following attribute groups:

| Group | Example Attributes | Purpose |
| --- | --- | --- |
| Subject | `issuer`, `subject`, `tenant` | Identify the principal within a trusted namespace. |
| Source | `authenticationAuthority`, `clientId`, `protocol` | Indicate which system/application produced the result. |
| Time | `authenticatedAt`, `issuedAt`, `expiresAt` | Evaluate freshness and lifecycle. |
| Method | `methods`, `factors`, `authenticatorTypes` | Describe the credentials and factors used. |
| Assurance level | `assuranceLevel`, `acr`, `policyId` | Map the result to internal policy. |
| Protection properties | `phishingResistant`, `userVerified`, `senderConstrained` | Describe the verified security properties. |
| Binding | `transactionId`, `sessionId`, `credentialId` | Tie the evidence to the exact transaction/session/credential. |
| State | `recoveryUsed`, `stepUp`, `revoked` | Reflect special context and validity status. |

Not every field needs to be stored or placed inside a token. Keep only the data necessary for policy, auditing, and operations; avoid storing overly detailed device traces or unnecessary sensitive information.

### Illustrative Example

~~~text
AuthenticationContext
  issuer: "https://login.example.edu"
  subject: "learner-42"
  tenant: "university-a"
  method: ["webauthn"]
  factors: ["possession", "local-user-verification"]
  authenticatedAt: 2026-11-22T08:30:00Z
  assuranceLevel: "ORG_AAL2_PHISHING_RESISTANT"
  phishingResistant: true
  userVerified: true
  recoveryUsed: false
  sessionRef: "server-side-session-reference"
~~~

The assurance level name above is a hypothetical internal profile. It does not mean every passkey automatically reaches the same AAL or that every system uses this label. The application must know the actual evidence and the issuer's mapping rules.

## 4. Distinguishing Authentication Event, Context, Session, and Token

Four related yet distinct concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Authentication event** | An authentication event occurring at a specific point in time. | User completes passkey authentication at 08:30. |
| **Authentication context** | Structured description of the event and evidence. | Passkey, user verification, issuer, assurance, and timestamp. |
| **Session** | Access state maintained across requests. | Learning Portal session cookie. |
| **Access token** | Credential used to call a resource server. | Token with audience `learning-api` and scope `progress:read`. |

A session can outlive the window during which the initial authentication remains fresh enough for sensitive operations. A new access token can be issued via a refresh token without any new authentication interaction. Therefore, never infer a fresh authentication context merely because a session or token was just created.

### Timeline Example

~~~text
08:30  User authenticates with a passkey
08:31  Application creates a local session
08:45  Authorization server issues a new access token
09:20  User requests to change recovery email
~~~

At 09:20, `authenticatedAt` can still be 08:30. A token issued at 08:45 does not mean the user just re-authenticated. If the policy requires authentication within the last 5 minutes, the system needs step-up authentication rather than looking at token issuance time.

## 5. Authentication Context and Authentication Factors

Context must describe the factors that were actually verified. Common factor categories:

- **Knowledge:** something the user knows, such as a password or PIN verified by the system.
- **Possession:** something the user possesses/controls, such as an authenticator, security key, or private key.
- **Inherence:** biometric characteristics verified by a local authenticator, such as a fingerprint or face.

Not every signal constitutes an independent factor. For example:

- A password and a security question may both belong to the knowledge category.
- SMS OTP and TOTP both require evaluating how the channel/secret is protected; having both does not automatically mean two independent factors.
- On-device biometrics typically unlock a local private key; the server does not receive fingerprint/facial data and should not treat biometric templates as credentials sent over the network.
- Two UI steps do not equal MFA if they do not verify independent factors according to policy.

### Counting Factors Is Not Enough to Determine Assurance

A two-factor flow can still be vulnerable to phishing if an attacker can capture and relay both factors. Assurance level also depends on:

- How the authenticator is registered and bound to the account.
- Quality and independence of the factors.
- Phishing and replay resistance.
- Protection of the channel, device, and private key.
- How server-side verification is performed.
- Authenticator recovery and replacement procedures.

Context should store the verified methods/properties, not just a single `mfa=true` flag.

## 6. Authentication Time, Token Issue Time, and Session Time

Time is a critical part of context. It is necessary to distinguish:

- **Authentication time:** when the user actually completed authentication according to protocol semantics.
- **Token issue time:** when the token was issued.
- **Session creation time:** when the application created the session.
- **Request time:** when the API received the request.
- **Step-up time:** when the most recent step-up authentication completed.

These timestamps are not interchangeable.

### In OIDC

- **`auth_time`:** time when user authentication occurred, if requested or provided according to the profile.
- **`iat`:** time when the ID token was issued.
- **`exp`:** time when the ID token expires.
- **`max_age`:** authorization request parameter instructing the OP to re-authenticate if the previous authentication is too old.

For example, an ID token may have a recent `iat` because it was issued after a refresh or a new flow, while `auth_time` still reflects the earlier authentication. The client must check `auth_time` when policy requires freshness.

### Clock Skew

Distributed systems can experience time drift. Synchronize clocks and define a small, bounded clock skew tolerance. Never widen the time window excessively to mask clock errors, as attackers can exploit stale tokens/assertions.

### Freshness Policy

A policy might define:

~~~text
SensitiveActionPolicy
  maximumAuthenticationAge: 5 minutes
  acceptedAssurance: "ORG_AAL2"
  requirePhishingResistance: true
  requireUserVerification: true
  requireSameSubject: true
~~~

These values are examples only. For each operation, the application must compute authentication age from a trusted timestamp, verify assurance, and enforce exact subject binding—not merely check whether the session is still active.

## 7. OIDC: `acr`, `amr`, `auth_time`, and Related Claims

OpenID Connect provides several claims that help the RP understand the authentication context. Specific meanings and values must be interpreted according to OIDC Core, the applicable profile, and the agreement with the OP.

| Claim | Meaning | Notes |
| --- | --- | --- |
| **iss** | Issuer of the ID token. | Must match the RP's trusted issuer exactly. |
| **sub** | Subject identifier. | Identifier scoped to the issuer; typically used as the `iss + sub` pair. |
| **auth_time** | Time of user authentication. | Used for freshness; distinct from `iat`. |
| **acr** | Authentication Context Class Reference. | Authentication class/context code per profile or agreement with the OP. |
| **amr** | Authentication Methods References. | List of authentication methods used; values carry semantics per registry/profile/issuer. |
| **sid** | Session identifier in some profiles/extensions. | Can support session correlation and logout; not a user identifier replacing `sub`. |
| **nonce** | Value binding the ID token to the authentication request. | RP must verify it matches the stored transaction. |

### `acr` Is Not a Global Scale

Two OPs can issue the same `acr` string while defining different assurance requirements. Conversely, two OPs can use different strings for equivalent levels.

The RP needs an **agreed-upon mapping**:

| `acr` Value from OP | Example Internal Mapping | Conditions |
| --- | --- | --- |
| `urn:example:loa:1` | `LOW` | Only for low-risk operations. |
| `urn:example:loa:2` | `STANDARD_MFA` | Must have a profile defining factors and policy. |
| `urn:example:loa:3` | `HIGH_PHISHING_RESISTANT` | Accepted only if the OP guarantees the corresponding methods and controls. |

The URIs in this table are hypothetical values. You cannot take a name like `loa:3`, `aal2`, or `high` and assume it equals a NIST assurance level or another standard without a verified mapping.

### `amr` Does Not Replace Validation

An RP may see common values such as `pwd`, `otp`, `hwk`, or profile-specific values. However, it must know how the OP defines them, whether independent factors are proven, and whether the result is protected by the ID token signature. Never use a client-supplied string to assign authentication methods.

## 8. SAML: `AuthnContext` and `AuthnInstant`

In SAML, authentication context is typically represented in `AuthnStatement`:

- **`AuthnInstant`:** time of authentication.
- **`AuthnContextClassRef`:** authentication class/context asserted by the IdP.
- **`AuthnContextDeclRef/Decl`:** reference or detailed context declaration if used.
- **`SessionIndex`:** IdP session index, potentially related to Single Logout.
- **`Subject/NameID`:** authenticated subject per the federation contract.

The SP must verify signature, issuer, audience, destination, recipient, validity period, `InResponseTo`, and replay protection before using the context in an assertion.

### Mapping `AuthnContext`

Like `acr` in OIDC, `AuthnContextClassRef` does not automatically share the same meaning across all IdPs. Organizations must agree on:

- Which class URI represents which method.
- Whether MFA is required.
- Whether phishing resistance is required.
- How `AuthnInstant` is calculated.
- Whether the IdP guarantees user verification or hardware protection.
- Which values are accepted for each application.

Do not treat an assertion with a valid signature as high assurance if `AuthnContext` does not meet policy.

## 9. Assurance Levels and Interpretation

An **assurance level** describes the degree of confidence a system can place in an authentication event under a set of requirements. Frameworks such as NIST SP 800-63B define Authentication Assurance Levels (AAL) based on requirements for authenticators, factors, replay resistance, phishing resistance, and process protections.

Key principles:

- AAL is not simply the number of screens or code entry prompts.
- MFA is an important condition at certain levels, but it alone is not enough to conclude all AAL requirements are met.
- Phishing resistance must be evaluated based on protocol/authenticator properties.
- Recovery and authenticator replacement workflows can alter the trust level.
- Context from an IdP can only be mapped to internal assurance when both parties understand and verify the same profile.

### Example Internal Classification

| Internal Level | Example Interpretation | Permitted Operations |
| --- | --- | --- |
| `LOW` | Basic single method with little phishing-resistance evidence. | Public content or low-risk functions. |
| `STANDARD` | Account authentication meeting standard policy. | Personal tasks with moderate risk. |
| `MFA` | Independent factors completed per policy. | Moderately sensitive operations, subject to freshness. |
| `PHISHING_RESISTANT` | Method with verified phishing-resistant binding. | Can satisfy higher requirements if still fresh and bound to the right subject. |
| `HIGH_ASSURANCE` | Meets strict organizational/chosen-standard profile. | Privileged permissions under separate policy. |

These are illustrative labels, not claims of equivalence to AAL1/AAL2/AAL3. If an organization adopts NIST AAL or another framework, it must evaluate against the full requirements of that framework and document the profile explicitly.

## 10. Context Bound to Sessions and Access Tokens

An application may hold authentication context in a server-side session or receive part of the context via a verified token/assertion.

### Server-Side Session

Advantages:

- Easy to update or revoke context.
- Can store step-up state, recovery state, and authentication timestamps.
- Avoids placing every detail into cookies or access tokens.

Requirements:

- Session ID must be protected and rotated at authentication boundaries.
- Context must be bound to the correct subject and session.
- Clients must not be able to modify context attributes.
- Cache/session store must update consistently upon step-up or revocation.

### Tokens

Tokens may carry claims such as `auth_time`, `acr`, `amr`, `iss`, `sub`, or profile-specific claims. When using tokens:

- Trust claims only after signature verification or introspection.
- Verify issuer, audience, expiration, and token type.
- Understand which resource the token was issued for.
- Do not assume access tokens and ID tokens carry the same claims or semantics.
- Do not use an old token to prove fresh authentication.
- Do not forward assurance claims across services without preserving provenance and semantics.

### Do Not Confuse a New Token with Fresh Authentication

A refresh token can mint a new access token without requiring user interaction. Thus, a recent `iat` does not equal a recent `auth_time`. Resource servers must rely on verified authentication claims/metadata and policy rather than inferring freshness from when the token was received.

## 11. Context-Based Step-Up Authentication

Step-up authentication requires the user to provide stronger or fresher evidence when an action demands a higher assurance level than the current context provides.

### General Flow

1. The API receives a request for a sensitive action.
2. The server identifies the subject and context from the verified session/token.
3. The policy engine evaluates assurance, method, freshness, transaction binding, and risk.
4. If the context is sufficient, proceed to business authorization checks.
5. If the context is insufficient, the server requests step-up via the IdP or a registered authenticator.
6. The step-up result is verified and bound to the exact subject and transaction.
7. The server updates the context, authentication timestamp, and session state; rotate the session ID if required by policy/framework.
8. The API re-evaluates the policy before executing the action.

~~~mermaid
flowchart TD
    R["Sensitive operation request"] --> C["Retrieve trusted authentication context"]
    C --> P{"Sufficient assurance and freshness?"}
    P -->|"Yes"| A["Check permissions on resource/action"]
    P -->|"No"| S["Require step-up"]
    S --> V["Verify new result"]
    V --> Q{"Correct subject, transaction,\nand policy?"}
    Q -->|"No"| X["Deny"]
    Q -->|"Yes"| U["Update context and session"]
    U --> A
    A --> D{"Sufficient business permissions?"}
    D -->|"Yes"| O["Execute action"]
    D -->|"No"| F["403 / permission denied"]
~~~

### Step-Up Must Be Bound to the Exact Action

If a user steps up to change an email address, yet the result can be replayed to add a passkey or approve a transaction, the context can be misused. For high-impact operations, bind the step-up using an appropriate transaction identifier, action, resource, or confirmation.

A single step-up does not automatically authorize every future action. The context satisfies only policies with matching requirements and within the defined freshness window.

## 12. Provenance: Source and Integrity of Context

Authentication context is only useful if the application knows **who asserted that information and how the evidence was verified**.

Trusted sources:

- Internal authentication results recorded by the authentication service.
- Verified ID tokens from a configured issuer.
- Verified SAML assertions from a trusted IdP.
- Server-side session context created from a valid authentication event.
- Introspection responses from an authenticated and protected authorization server.

Sources that are not trustworthy on their own:

- JSON bodies sent by the browser, e.g., `mfaPassed=true`.
- Self-asserted headers like `X-User` or `X-Auth-Level` from a public client.
- Client-reported User-Agent, IP, or device label.
- Email address or display name.
- Flags in `localStorage`/`sessionStorage`.
- The timestamp when a token was refreshed without new authentication evidence.

### Recording Provenance

An internal context should be traceable back to:

- Issuer or authentication authority.
- Authentication event ID.
- Client/RP that received the result.
- Protocol/profile and mapping policy version.
- Authentication timestamp and recording timestamp.
- Subject/tenant to which the result applies.
- Validation results and transaction bindings.

There is no need to store full raw assertions or raw tokens in sessions/logs. Store references/audit IDs and minimal data; raw credentials may contain sensitive information and create additional exposure risk.

## 13. Modeling Context in Java

The following example shows a conceptual immutable internal object. This is not a standard OIDC/SAML schema and should never be accepted directly from a browser.

~~~java
import java.time.Instant;
import java.util.Set;

public record AuthenticationContext(
        String issuer,
        String subject,
        String tenantId,
        Set<String> methods,
        Set<String> factors,
        String assuranceLevel,
        Instant authenticatedAt,
        boolean phishingResistant,
        boolean userVerified,
        boolean recoveryUsed,
        String authenticationEventId
) {
    public AuthenticationContext {
        if (issuer == null || issuer.isBlank()) {
            throw new IllegalArgumentException("issuer is required");
        }
        if (subject == null || subject.isBlank()) {
            throw new IllegalArgumentException("subject is required");
        }
        methods = Set.copyOf(methods);
        factors = Set.copyOf(factors);
    }
}
~~~

Key points to note:

- The object is constructed after the server verifies the authentication result.
- `issuer` and `subject` must come from a verified source.
- `methods` and `factors` must be mapped according to the contract with the authenticator/IdP.
- `phishingResistant` must not be set merely because the method name contains "passkey"; profile, binding, and validation results must be known.
- `assuranceLevel` is the output of internal policy mapping, not a client-submitted label.
- `authenticatedAt` is the authentication time per protocol semantics, not the object instantiation time.
- Never store secrets, OTPs, private keys, or raw biometric data in the object.

### Checking Freshness

~~~java
import java.time.Duration;
import java.time.Instant;

public final class AuthenticationPolicy {

    private AuthenticationPolicy() {
    }

    public static boolean isFresh(
            AuthenticationContext context,
            Instant now,
            Duration maximumAge
    ) {
        if (context == null || context.authenticatedAt() == null) {
            return false;
        }

        Instant oldestAccepted = now.minus(maximumAge);

        return !context.authenticatedAt().isBefore(oldestAccepted)
                && !context.authenticatedAt().isAfter(now.plusSeconds(60));
    }
}
~~~

This is a simplified example. Production implementations must handle bounded clock skew, invalid timestamps, expiry, revoked contexts, per-issuer policies, and assurance/method requirements. Do not use a single freshness function as a substitute for the full policy engine.

## 14. Risks When Context Is Misinterpreted or Spoofed

| Risk | How It Occurs | Mitigation |
| --- | --- | --- |
| **Context spoofing** | Client sends self-asserted `mfa=true`, `acr=high`, or role. | Derive context only from verified tokens/assertions/sessions. |
| **Stale authentication** | Session is still alive, but the authentication event is too old. | Check `authenticatedAt` against action policy and trigger step-up. |
| **Token refresh confusion** | A newly minted token is treated as fresh authentication despite only being refreshed. | Distinguish `iat` from `auth_time`. |
| **Assurance mapping error** | Treating `acr`/`AuthnContext` from all IdPs as equivalent. | Use agreed per-issuer/profile mappings. |
| **MFA inflation** | Counting two steps of the same factor type as independent MFA. | Verify factor independence and authenticator properties. |
| **Downgrade** | Attacker forces weak fallback/recovery yet session stays marked high assurance. | Keep lower context, require step-up, or restrict permissions. |
| **Issuer confusion** | Context from a different issuer/tenant gets attached to the current subject. | Verify issuer, audience, tenant, and subject binding. |
| **Session fixation** | Authenticated context is attached to a session ID already known to the attacker. | Rotate session ID at authentication boundaries. |
| **Replay** | An old assertion/step-up result is reused. | Nonce, transaction binding, expiry, and replay detection. |
| **Context leakage** | Logs contain tokens, assertions, or overly detailed device data. | Minimize data, redact secrets, and restrict log access. |
| **Confused deputy** | Downstream service uses context for the wrong audience/action. | Preserve audience, actor, subject, and delegation semantics. |

### Recovery Does Not Automatically Equal Strong Authentication

If a user recovers an account via support email or a manual workflow, the application must not assign a context as if they had just used a phishing-resistant passkey. Recovery can restore access, but it must explicitly record `recoveryUsed`, the method, and the corresponding assurance level.

After recovery, the system can require enrolling a new authenticator, notify previous channels, revoke old sessions, and require step-up before sensitive actions. Never let the recovery workflow become an easier privilege-escalation path than primary login.

## 15. Real-World Example: Learning Platform

The Learning Platform has three categories of actions:

- Learners view content and progress.
- Instructors update grades and feedback.
- Administrators change roles, recovery emails, and tenant configurations.

### Context at Login

A learner authenticates via OIDC using a passkey. The RP verifies the ID token, issuer, audience, nonce, and timestamps. An internal context is created with the issuer-scoped subject, WebAuthn method, and the assurance mapping agreed upon with the IdP. The RP rotates the session ID and stores the context in a server-side session.

### Viewing Progress

The learner calls the progress API. The API verifies the session/access token, subject, and scope. The login context is valid; the API checks that the learner is enrolled in the course before returning data.

### Updating Grades

An instructor opens the grade update feature. Policy requires:

- The subject is an active instructor.
- Permissions exist for the specific class and course.
- Context meets the required assurance level.
- Authentication time is sufficiently fresh.
- User verification or an appropriate step-up method is present per profile.

If the context is older than the threshold, the application requests step-up. After the IdP returns the new result, the RP verifies issuer, subject, `auth_time`, and `acr`/`amr` against the mapping, updates the context, and re-evaluates permissions.

### Changing an Administrator's Recovery Email

This operation can affect account control. The application requires a policy-compliant phishing-resistant method, recent authentication, transaction confirmation, and notification via a previously registered channel. Context from a weak recovery flow or an old SSO session does not qualify.

This example demonstrates how context helps distinguish a logged-in user, a user with business permissions, and a user who has just proven sufficient authentication strength for a specific action.

## 16. Testing Authentication Context

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Valid context from trusted issuer | Verify token/assertion and build context. | Context binds the exact issuer, subject, and policy mapping. |
| Client sends `mfa=true` | Modify request body/header. | Server ignores self-asserted flags. |
| ID token has wrong `iss` | Use a token from another issuer. | Context is not created. |
| ID token has wrong `audience` | Use a token intended for another RP. | Rejected. |
| `auth_time` is too old | Create an old context and call a sensitive operation. | Step-up required or denied per policy. |
| Recent `iat` but old `auth_time` | Simulate an access/ID token re-issued after refresh. | Not treated as fresh authentication. |
| Unmapped `acr` | Use an unknown value or un-onboarded issuer. | Do not auto-elevate assurance; deny or apply low level per policy. |
| `amr` fails policy | Missing factor or ambiguous semantics. | Do not mark as MFA/phishing-resistant. |
| Recovery used | Create context with `recoveryUsed`. | Do not auto-elevate to passkey assurance; apply recovery policy. |
| Context wrong subject | Step-up returns a different subject from the current session. | Rejected and context is not attached. |
| Context wrong tenant | Valid issuer/subject but mismatched tenant. | Rejected. |
| Replay step-up transaction | Resend an already used response. | Replay detection rejects it. |
| Session fixation | Hold a pre-login session ID and reuse it post-login. | New ID is issued; old ID has no authenticated context. |
| Token refresh | Request new token without user interaction. | Authentication time remains unchanged per trusted source. |
| Clock skew | Future timestamp or too far from policy bounds. | Rejected or handled within bounded clock-skew window. |
| Revoked context | Revoke session/credential/issuer mapping. | Subsequent requests do not inherit old context. |
| Downstream service | Forward context to an API with a different audience. | API only accepts context/tokens intended for itself. |
| Logs/traces | Send tokens and context through observability systems. | No secrets/raw tokens logged; context data minimized. |

## 17. Design Checklist

- [ ] Authentication context is defined and distinguished from identity, credentials, sessions, tokens, and authorization.
- [ ] Context includes issuer/source, subject, tenant, and authentication event reference.
- [ ] Authentication time, token issue time, session creation time, and request time are distinguished.
- [ ] Freshness policies exist for each category of operations.
- [ ] Approved mappings exist for OIDC `acr`/`amr` and SAML `AuthnContext`.
- [ ] `acr` names or factor counts are not treated as universal assurance.
- [ ] Factor independence, user verification, and phishing resistance are verified per profile.
- [ ] Context is constructed only from server-side sources or verified assertions/tokens.
- [ ] Self-asserted client authentication flags/roles are never trusted.
- [ ] Context is bound to the exact subject, issuer, tenant, session, and transaction.
- [ ] Step-up is enforced for operations requiring higher assurance or freshness.
- [ ] Recovery/fallback has a dedicated context and does not auto-elevate assurance.
- [ ] Session ID is rotated at authentication and privilege-change boundaries.
- [ ] Revocation, logout, and context update mechanisms exist across distributed systems.
- [ ] Passwords, OTPs, private keys, raw tokens, cookies, or biometric data are never logged.
- [ ] Tests cover stale context, issuer/audience mismatch, replay, downgrade, and context spoofing.

## 18. Self-Check

**Q1.** What does authentication context describe?

**Answer:** It describes how a subject was authenticated, when, by which source, and under what assurance level/conditions. It is input data for policy evaluation, not a credential or a complete authorization decision.

**Q2.** Why can `iat` not be used in place of `auth_time`?

**Answer:** `iat` is when the token was issued; `auth_time` is when the user actually authenticated. A new token can be issued via a refresh without new authentication interaction.

**Q3.** Are two sequentially entered factors always MFA?

**Answer:** No. You must examine whether they belong to independent factor categories, are properly verified, and satisfy policy. Two passwords or two steps in the same knowledge category are not automatically MFA.

**Q4.** Why does `acr` require per-issuer mapping?

**Answer:** Assurance values and meanings are defined by the OP/profile. The same string across two issuers does not guarantee the same level of protection.

**Q5.** Can `amr` be sent by the client itself to prove passkey usage?

**Answer:** No. The RP must only trust `amr` from a verified ID token or other trusted source, and must understand its semantics under the contract with the OP.

**Q6.** Does an unexpired session mean the authentication context is still fresh?

**Answer:** No. Session timeout and freshness are two distinct policies. An active session may still require step-up before sensitive operations.

**Q7.** Does successful recovery automatically create a phishing-resistant context?

**Answer:** No. The context must explicitly record the recovery method and actual assurance. Recovery may restore access, but it is not equivalent to a phishing-resistant passkey.

**Q8.** Why must context be bound to both subject and tenant?

**Answer:** To prevent an authentication result for one user or tenant from being applied to another user's or tenant's session. In federation, identity is typically determined by `issuer + subject`.

**Q9.** Once step-up completes, is storing `mfa=true` sufficient?

**Answer:** No. You must store the source, subject, timestamp, method, assurance mapping, transaction, and verification state; policy must evaluate the specific action.

**Q10.** What should a resource server do if context lacks sufficient assurance or is too old?

**Answer:** Require step-up or deny per policy before performing the action. Never self-elevate assurance, never trust client flags, and always perform separate business authorization checks.

## Key Takeaways

**Authentication context** captures the evidence of authentication: subject, issuer, methods/factors, timestamp, assurance, and related bindings. It tells an application how a session was created and whether it is fresh and strong enough for the current action.

Distinguish authentication time from token issue time, `acr` from internal assurance mappings, `amr` from verified factor evidence, and context from authorization. Trust context only from sources with provenance; bind it to the exact issuer, subject, tenant, session, and transaction. Recovery/fallback does not auto-elevate assurance; sensitive operations require step-up when context is missing or stale. **A single successful login is not a permanent license for every action: policy must evaluate the exact evidence and timing of the authentication event.**
