# Assurance attribute

## 1. What question does an assurance attribute answer?

An IAM system may know which account identifies a user, yet still need to ask: **how strong is the available evidence to permit this operation?**

Two requests carrying the same `subject_id` do not necessarily have the same assurance level:

```text
Request A:
  account S1
  logged in with password two hours ago
  requests to view their own course list

Request B:
  account S1
  just completed a stronger authentication step
  requests to change the account recovery method
```

The subject is still S1. What changes is the authentication evidence, when the evidence was created, and the action's requirements.

**Assurance attribute** in this lesson refers to data describing the assurance level of an identity process or evidence. It can reflect identity proofing results, authentication context, or protection level of a federation transaction, depending on the framework used.

There is no single `assurance` field sharing one universal meaning across all IAM products. To use this attribute in decisions, the system needs to know at least: which dimension it belongs to, which framework, who asserted it, which subject and session it applies to, whether it is still valid, and which policy accepts it.

The goal of this lesson is to design and use those attributes without confusing them with roles, self-declared profiles, or an "MFA enabled" flag.

## 2. Distinguishing identity, permissions, and assurance level

| Information group | Question | Example |
| --- | --- | --- |
| Identifier | Which account are we talking about? | `subject_id = S1` |
| Profile | How is the account described? | Display name, language |
| Authorization | What may the account do in which scope? | Instructor may edit class A grades |
| Assurance | Which trust requirements does the evidence or process meet? | Authentication context accepted for sensitive operation |
| Freshness | How long ago did the relevant event occur? | Authenticated 120 seconds ago |
| Risk signal | Are there any suspicious indicators currently? | New device, anomalous behavior |

An instructor holds permission to edit grades, yet the current session may not satisfy the authentication requirement for exporting the entire gradebook. Conversely, a student who just authenticated very strongly still cannot export the whole class's gradebook.

Decisions can be expressed as:

```text
Allow action =
  valid subject and session
  AND account is active
  AND matching tenant and resource
  AND holds permission to perform the action
  AND assurance satisfies policy
  AND evidence is sufficiently fresh
  AND other risk conditions are satisfied
```

This is an illustrative application model. Not every action requires every assurance dimension; required conditions must be chosen according to action demands.

Do not add quantities of different types into one overall trust score without an explicit model:

```text
IAL2 + role ADMIN + riskScore 10 = assurance 12
```

That calculation has no natural meaning. Role is permission, risk score depends on a risk model, and assurance levels belong to specific frameworks.

## 3. Three dimensions to separate: IAL, AAL, and FAL

NIST SP 800-63-4 distinguishes three assurance dimensions. They should not be collapsed into a single unnamespaced "level" number. [NIST — Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63.html).

| Dimension | Evaluated subject | Core question |
| --- | --- | --- |
| IAL — Identity Assurance Level | Identity proofing process | At what assurance level is the applicant bound to the claimed identity? |
| AAL — Authentication Assurance Level | Authentication process and proving authenticator control | Which requirements did the authentication event satisfy? |
| FAL — Federation Assurance Level | Federation process conveying info between IdP and RP | How is the federated identity transaction protected? |

IAL is not password strength. AAL does not confirm all profile data is accurate in real life. FAL is not a special user role.

### 3.1. IAL is tied to identity proofing processes

For instance, a certificate-issuing platform may need an identity verification process before issuing certificates bearing a learner's name. Proofing results must bind to the account and an authoritative verification source.

Email verification proves only something within the scope of the email process performed; it does not by itself prove legal name, date of birth, or authority to represent an organization.

Record the framework version. In SP 800-63A-4, IAL1 already includes identity proofing requirements; do not treat descriptions of IAL1 from older revisions as unchanged. [NIST SP 800-63A-4 — Identity Proofing Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial/).

A service not requiring real-world identity may choose to operate without performing identity proofing under that framework. Do not therefore stamp an arbitrary IAL onto every unassessed account.

### 3.2. AAL speaks to authentication requirements

At a high level, AAL1 allows single-factor or multi-factor authentication; AAL2 requires two distinct factors and related requirements; AAL3 requires phishing-resistant cryptographic authentication with non-exportable private keys among other conditions. This is only directional description, insufficient to self-certify an implementation. [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/).

In application design, do not infer an authentication reached AAL2 just because there were two input screens. A password plus a security question can still be two pieces of knowledge evidence.

Nor should one assume every passkey achieves AAL3. Key protection, exportability/sync capabilities, authentication flow, and profile requirements all need review.

### 3.3. FAL cannot be inferred from a user field

A column `user.fal = 3` does not automatically give SSO transactions extra protection. Federation assurance relates to how assertions are issued, transmitted, bound, and processed in a specific architecture.

Applications need assessment results or trusted configurations for the federation flow. Do not treat a signed token or an HTTPS connection as sole proof that every requirement of an FAL has been met.

## 4. Assurance has scope and timing

An account may possess a strong authenticator that the user has not used in the current session. Separate three concepts:

```text
Capability:
  which authenticators has the account registered?

Event:
  which process was used during this authentication?

Requirement:
  which conditions must the impending action meet?
```

An `mfa_enrolled = true` flag describes account capability or configuration. It does not describe the authentication event of a request.

Example:

```text
S1 has one passkey and one password.

Laptop session:
  just authenticated via a process accepted for sensitive tasks.

Phone session:
  logged in earlier via a basic process.

Wrong:
  raising the assurance of both sessions because S1 once authenticated strongly.
```

The assurance result of an event must bind to the exact session or transaction. Never use an account's "highest ever achieved level" to decide all future requests.

Timestamps must also match semantics: identity proofing time, authentication time, token issuance time, and when the application received evidence are all distinct milestones.

## 5. OIDC: properly understanding acr, amr, and auth_time

Three common claims when handling authentication context:

| Claim | Role |
| --- | --- |
| `acr` | Reference to the Authentication Context Class the IdP asserts was satisfied |
| `amr` | List of authentication methods used |
| `auth_time` | Time when the user was authenticated |

These are OIDC components, not three different names for one assurance level. [OpenID Connect Core, §2](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

Example context excerpt:

```json
{
  "iss": "https://login.example.org",
  "sub": "user-7391",
  "acr": "urn:example:auth:mfa-policy:v2",
  "amr": ["pwd", "otp"]
}
```

The `acr` string in the example is defined by the hypothetical system. It is not a standard NIST AAL2 name and carries no global meaning simply because it looks like a URI.

RFC 8176 clearly distinguishes the policy class referenced by `acr` from specific methods described by `amr`. [RFC 8176, §3](https://www.rfc-editor.org/rfc/rfc8176.html#section-3).

In applications, the design consequence is not writing:

```text
amr has two elements -> assurance level 2
acr contains digit "3" -> satisfies all level 3 requirements
acr = "high" at every IdP -> identical policy
```

Two declared methods do not describe how authenticators are protected, bound to accounts, or recovered. To accept a context class, an RP needs a contract with the issuer and controlled mappings.

Context claims might be absent from a response. If an action requires specific evidence and the data is missing, never fill in a high level based on the provider's name or the fact that the user reached the UI.

## 6. From external claims to internal attributes

### 6.1. Verify the source before using values

JSON containing `acr = high` sent by a client is not evidence. Protocol checks must complete before data becomes trusted context.

A design flow:

```mermaid
flowchart LR
    I["Evidence from IdP"] --> V["Verify per protocol"]
    V --> B["Bind subject, session, and RP"]
    B --> M["Map by issuer and policy"]
    M --> C["Internal assurance context"]
    C --> P["Evaluate action and freshness"]
```

The verification layer handles requirements such as signature, allowed algorithms, issuer, audience, expiration, and login-flow bindings. Details depend on token type and protocol deployed.

A cryptographically valid token proves the source asserted that value. It does not prove the source meets all business requirements the RP needs.

### 6.2. Mappings must be namespaced and governed by policy

An internal mapping can be governed by:

```text
issuer + tenant/trust scope + acr + mapping version
    -> profile accepted by the application
```

Example:

```text
https://login.example.org
tenant-a
urn:example:auth:mfa-policy:v2
mapping-2026-11

    -> APP_MFA_PROFILE
```

`APP_MFA_PROFILE` is an internal profile of the example. Do not assume it equals AAL2. Claiming equivalence requires evaluating the corresponding requirements and managing evidence for that conclusion.

Do not use regexes to guess levels:

```java
// No contract on the meaning of the numeric suffix in acr.
int assurance = Integer.parseInt(acr.substring(acr.length() - 1));
```

Do not compare URIs lexicographically. If profiles have mutual acceptance relationships, express those relationships explicitly in policy.

### 6.3. Do not combine evidence from unrelated events

An old login with a strong `acr` and a recent login with a fresh timestamp do not combine into "recent strong authentication."

```text
Wrong:
  take strongest acr in history
  + take latest auth_time across all sessions
  = current session has recent strong authentication
```

Fields must describe the same event or an authentication chain explicitly bound by the framework and implementation. Similarly, do not merge `amr` across two accounts or two devices into a list of methods supposedly used together.

## 7. Data model: storing conclusions with context

A single `assurance = true` column drops critical details. When designing storage or caches, two data types can be separated.

### 7.1. Proofing results have their own lifecycle

```json
{
  "subjectId": "S1",
  "dimension": "IDENTITY_PROOFING",
  "framework": "org.example:proofing-policy:v2",
  "result": "REVIEWED_IDENTITY",
  "source": "https://proofing.example.org",
  "evidenceRef": "proofing-event-8401",
  "assessedAt": "2026-11-01T02:00:00Z",
  "status": "ACTIVE"
}
```

This is an illustrative application record. `REVIEWED_IDENTITY` is not a NIST IAL. The example's policy must define what requirements produce that result and when re-evaluation is required.

Reference evidence rather than copying ID documents, photos, or biometrics into every application profile. Who can read evidence and how long it is kept are separate decisions.

### 7.2. Authentication context bound to a session

```json
{
  "subjectId": "S1",
  "sessionId": "session-21",
  "tenantId": "tenant-a",
  "dimension": "AUTHENTICATION",
  "issuer": "https://login.example.org",
  "externalAcr": "urn:example:auth:mfa-policy:v2",
  "acceptedProfile": "APP_MFA_PROFILE",
  "mappingVersion": "mapping-2026-11",
  "authenticationEventRef": "auth-event-209",
  "authenticatedAt": "2026-11-26T03:58:00Z",
  "validUntil": "2026-11-26T04:15:00Z",
  "revoked": false
}
```

The timestamps and field names above belong to the internal model, not standard OIDC claims. `validUntil` is the context expiration per design; it does not replace an action's "authenticated within the last five minutes" requirement.

Additional fields can store the receiving source, policy version, and revocation state. Avoid dumping full tokens or authenticator data into records just for tracing convenience.

## 8. Freshness: still-valid evidence may not be fresh enough

Suppose a token is valid until 12:00, yet changing recovery methods requires suitable authentication within the last five minutes. A request at 11:55 with an authentication event from 09:00 fails that condition.

```text
Validity:
  now < validUntil

Freshness:
  now - authenticatedAt <= maxAuthenticationAge
```

Both conditions must be checked separately.

OIDC distinguishes `auth_time` from `iat`; when refreshing an ID token, a new `iat` does not make an old authentication event fresh. `max_age` is used to request an authentication age limit and triggers returning `auth_time`. [OpenID Connect Core, §3.1.2.1 and §12.2](https://openid.net/specs/openid-connect-core-1_0.html#RefreshTokenResponse).

For this lesson's design, the RP must also verify the result meets the evidence age required by the action. Never replace `authenticatedAt` with the time the server just received the token.

Specify how clock skew and future timestamps are handled. The Java example below chooses to reject authentication timestamps in the future; a real system may have a clearly defined and bounded tolerance.

The five-minute mark in this lesson is an illustrative policy for one action, not a mandatory universal NIST or OIDC timeout. Other actions can use other requirements selected per risk and system contract.

## 9. Action-based assurance policies

A learning platform can pick different requirements:

| Action | Business permission | Illustrative context requirement |
| --- | --- | --- |
| View public content | May not require an account | No user session assurance required |
| View own submission | Owner in appropriate tenant | Valid session per application policy |
| Change recovery method | Account self-management permission | Accepted authentication profile and sufficiently fresh |
| Export full gradebook | Class data export permission | Stronger profile if policy requires |
| Grant tenant admin rights | Privilege management permission | Suitable context, fresh auth, and approval conditions if any |

This table is a business-analysis example, not a mandatory mapping to NIST levels.

Do not configure a single system-wide threshold and apply it equally to reading public content and changing privileges. Also, do not check assurance only on the initial screen if the action-executing request can be sent directly.

Three useful outcome types during evaluation:

```text
ALLOW:
  permitted and sufficient evidence for the action.

STEP_UP_REQUIRED:
  may proceed after a stronger or fresher authentication process.

DENY:
  no permission, wrong scope, invalid evidence,
  or untrusted source/context.
```

Never prompt someone who lacks permission to "authenticate stronger" as if doing so would grant them permission. Missing authorization and missing assurance must be handled according to their distinct causes.

## 10. Java: deciding from trusted profiles and freshness

The example below uses Java 17 or later and the standard library. Profiles `BASELINE`, `MFA_PROFILE`, `RESISTANT_PROFILE` are internal example names, not NIST levels.

`AuthContext` is assumed to be produced by an authentication adapter after verifying evidence. `RequestState` is obtained from the server's security context and authorization outcome for the current action. Do not accept these objects directly from a request body.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import java.util.Set;

public class AssuranceDecisionDemo {

    enum Profile {
        BASELINE, MFA_PROFILE, RESISTANT_PROFILE
    }

    enum Decision {
        ALLOW, STEP_UP_REQUIRED, DENY
    }

    record TrustKey(String issuer, String tenantId, String acr) {
    }

    record AuthContext(
            String subjectId,
            String sessionId,
            String tenantId,
            String issuer,
            String acr,
            Instant authenticatedAt,
            Instant validUntil,
            boolean revoked) {
    }

    record RequestState(
            String subjectId,
            String sessionId,
            String tenantId,
            boolean accountActive,
            boolean authorizedForAction) {
    }

    record Requirement(
            Set<Profile> acceptedProfiles,
            Duration maxAuthenticationAge) {
    }

    static Decision evaluate(
            AuthContext auth,
            RequestState request,
            Requirement requirement,
            Instant now,
            Map<TrustKey, Profile> trustedProfiles) {

        if (request == null
                || !request.accountActive()
                || !request.authorizedForAction()) {
            return Decision.DENY;
        }

        if (auth == null
                || request.subjectId() == null
                || request.sessionId() == null
                || request.tenantId() == null) {
            return Decision.DENY;
        }

        boolean sameContext =
                request.subjectId().equals(auth.subjectId())
                && request.sessionId().equals(auth.sessionId())
                && request.tenantId().equals(auth.tenantId());

        if (!sameContext
                || auth.revoked()
                || auth.validUntil() == null
                || !now.isBefore(auth.validUntil())) {
            return Decision.DENY;
        }

        TrustKey key = new TrustKey(
                auth.issuer(), auth.tenantId(), auth.acr());
        Profile profile = trustedProfiles.get(key);

        if (profile == null) {
            return Decision.DENY;
        }

        if (auth.authenticatedAt() == null) {
            return Decision.STEP_UP_REQUIRED;
        }

        if (auth.authenticatedAt().isAfter(now)) {
            return Decision.DENY;
        }

        if (!requirement.acceptedProfiles().contains(profile)) {
            return Decision.STEP_UP_REQUIRED;
        }

        Duration age = Duration.between(auth.authenticatedAt(), now);
        if (age.compareTo(requirement.maxAuthenticationAge()) > 0) {
            return Decision.STEP_UP_REQUIRED;
        }

        return Decision.ALLOW;
    }

    static AuthContext sample(
            String issuer, String acr, Instant authTime, Instant now) {
        return new AuthContext(
                "S1", "session-21", "tenant-a",
                issuer, acr, authTime,
                now.plusSeconds(900), false);
    }

    public static void main(String[] args) {
        String issuer = "https://login.example.org";
        String baselineAcr = "urn:example:auth:baseline:v1";
        String mfaAcr = "urn:example:auth:mfa-policy:v2";
        String resistantAcr = "urn:example:auth:resistant-policy:v1";

        Map<TrustKey, Profile> mapping = Map.of(
                new TrustKey(issuer, "tenant-a", baselineAcr),
                Profile.BASELINE,
                new TrustKey(issuer, "tenant-a", mfaAcr),
                Profile.MFA_PROFILE,
                new TrustKey(issuer, "tenant-a", resistantAcr),
                Profile.RESISTANT_PROFILE
        );

        Requirement sensitiveAction = new Requirement(
                Set.of(Profile.MFA_PROFILE, Profile.RESISTANT_PROFILE),
                Duration.ofMinutes(5));

        Instant now = Instant.parse("2026-11-26T04:00:00Z");
        RequestState allowedRequest = new RequestState(
                "S1", "session-21", "tenant-a", true, true);

        AuthContext recentMfa = sample(
                issuer, mfaAcr, now.minusSeconds(120), now);
        AuthContext oldMfa = sample(
                issuer, mfaAcr, now.minusSeconds(600), now);
        AuthContext recentBaseline = sample(
                issuer, baselineAcr, now.minusSeconds(30), now);
        AuthContext unknownIssuer = sample(
                "https://untrusted.example.org",
                mfaAcr, now.minusSeconds(30), now);
        AuthContext missingTime = sample(
                issuer, mfaAcr, null, now);

        System.out.println("Recent MFA: " + evaluate(
                recentMfa, allowedRequest, sensitiveAction, now, mapping));
        System.out.println("Old MFA: " + evaluate(
                oldMfa, allowedRequest, sensitiveAction, now, mapping));
        System.out.println("Baseline only: " + evaluate(
                recentBaseline, allowedRequest, sensitiveAction, now, mapping));
        System.out.println("Unknown issuer: " + evaluate(
                unknownIssuer, allowedRequest, sensitiveAction, now, mapping));

        RequestState otherSession = new RequestState(
                "S1", "session-other", "tenant-a", true, true);
        System.out.println("Different session: " + evaluate(
                recentMfa, otherSession, sensitiveAction, now, mapping));

        RequestState unauthorized = new RequestState(
                "S1", "session-21", "tenant-a", true, false);
        System.out.println("No business permission: " + evaluate(
                recentMfa, unauthorized, sensitiveAction, now, mapping));

        System.out.println("Missing authentication time: " + evaluate(
                missingTime, allowedRequest, sensitiveAction, now, mapping));
    }
}
```

Expected output:

```text
Recent MFA: ALLOW
Old MFA: STEP_UP_REQUIRED
Baseline only: STEP_UP_REQUIRED
Unknown issuer: DENY
Different session: DENY
No business permission: DENY
Missing authentication time: STEP_UP_REQUIRED
```

Important decisions of the example:

- Mappings use issuer, tenant, and `acr` together; an identical string from another source is not recognized as the same profile.
- Accepted profiles are an explicit set, not using `enum.ordinal()` to assume all profiles share a single hierarchy.
- The same subject in different sessions cannot borrow each other's evidence.
- An unexpired token or context does not bypass authentication-age requirements.
- Missing business permission causes denial even when holding a strong profile.
- Missing authentication time on a recognized context prompts for additional evidence rather than substituting current time.

The program illustrates only one branch of authentication policy. It does not implement signature verification, token replay protection, proofing, FAL, distributed revocation, or a complete policy engine. Input fields must be constructed at the stated trust boundary; class names do not guarantee that on their own.

`Requirement` and mappings in the example are static server-managed configurations. If configurations are loaded externally, validate profile sets, non-negative durations, trusted sources, and versions before use.

## 11. Properly scoped step-up authentication

Step-up is requesting a stronger or fresher authentication context suitable for an action, such as a stronger profile or fresher authentication. It does not necessarily mean "add an OTP" in every scenario.

An application flow can be:

```mermaid
sequenceDiagram
    participant U as User
    participant RP as Application
    participant IdP as Identity Provider
    participant P as Policy

    U->>RP: Request sensitive action
    RP->>P: Permissions, resource, and current context
    P-->>RP: Step-up required
    RP->>IdP: Request appropriate context and freshness
    IdP->>U: Perform required authentication
    IdP-->>RP: Authentication result
    RP->>RP: Verify result and transaction binding
    RP->>P: Re-evaluate all conditions
    P-->>RP: Allow or deny
```

The application does not perform the sensitive change first and ask for more authentication afterward.

The returned result must correspond to the original step-up request and the exact account. If the user selects a different account at the IdP, never use that result to elevate assurance on the previously open account.

Necessary bindings can include parent session, account, tenant, pending request, expiration, and protocol anti-forgery parameters. Some actions also need transaction-content binding; a strong login does not automatically confirm every parameter the client submits later.

In OAuth, RFC 9470 defines the `insufficient_user_authentication` challenge and parameters such as `acr_values` and `max_age` to convey the resource server's authentication requirements. [RFC 9470, §3–5](https://www.rfc-editor.org/rfc/rfc9470.html#section-3).

Example challenge for a system supporting that protocol:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication", acr_values="urn:example:auth:mfa-policy:v2", max_age="300"
```

The `acr` value and 300 seconds are illustrative choices. Clients must recognize the protocol and guide the user through the right flow; they cannot simply edit tokens or retry the old request to satisfy the requirement.

Sending a context request does not replace checking the returned result. If the source does not support it or does not return an accepted outcome, the application does not treat a successful redirect as enough.

After step-up, re-evaluate permissions and resource state. The user may have lost permissions during authentication; a fresh result does not resurrect revoked rights.

## 12. Who may write assurance attributes?

Display names may be user-editable, yet attributes serving as trust evidence need separate write paths.

Example of a profile-update request that must not permit:

```json
{
  "displayName": "Minh An",
  "assuranceLevel": 3,
  "identityProofed": true,
  "lastStrongAuthenticationAt": "2026-11-26T04:00:00Z"
}
```

Clients sending those values do not generate evidence. If the API deserializes the whole object and saves it to the entity, a profile edit becomes unauthorized trust elevation.

Write permissions should follow responsibility:

| Component | Data it may create or update per contract |
| --- | --- |
| Profile service | Self-managed attributes within allowed scope |
| Proofing service | Proofing results, sources, and evidence references |
| Authentication adapter | Verified context bound to event and session |
| Trust mapping admin | Relationships among sources, external profiles, and internal policies |
| Policy engine | Evaluation results of action requirements |
| Audit service | Event and decision records per granted permissions |

This is a logical separation; small systems may implement several responsibilities in one service while still protecting write paths.

A tenant admin allowed to manage users does not implicitly hold authority to declare every user meets a proofing or authentication assurance level. If an override or exception workflow exists, record it explicitly as a scoped, time-limited policy exception; never forge history saying "user authenticated strongly" when that never happened.

Similarly, a field from a directory may only be used under agreed semantics. Never take a "VIP" or "verified employee" column and rename it `AAL3`.

## 13. Lifecycle: revocation, recovery, and policy changes

Assurance is not a badge granted once and kept forever.

### 13.1. Revoking evidence or authentication methods

When proofing evidence is found false, there must be a way to invalidate or replace the associated conclusion. History must still show the old result once existed and when it stopped being accepted.

When an authenticator is lost or revoked, determine the impact on related contexts and sessions per policy. Deleting a device record while letting sensitive decision caches stay valid indefinitely does not complete lifecycle management.

Not every event must destroy every session; requirements depend on threat models and policies. What is needed are clear, enforceable rules.

### 13.2. Account recovery does not preserve old levels automatically

An account that previously used strong methods but was just recovered via another flow must not automatically get a new strong context simply because the profile still says "MFA enabled."

Recovery flows must define what trust level is established, which actions are permitted immediately, and when re-authentication or authenticator re-binding is required. Do not take pre-recovery assurance to skip checks on post-recovery changes.

A new timestamp from a recovery flow is also not automatically equivalent to the completion time of the authentication profile required by an action.

### 13.3. Profile or mapping changes

If an IdP changes how it implements an `acr` class, the RP must review its mapping. Keeping the same string name does not guarantee implementation or agreements have not changed.

When updating mappings, manage versions and decide whether contexts created under the old version remain acceptable. One option is forcing re-evaluation or re-authentication for affected actions.

Do not bulk-upgrade old contexts to a new profile just because the profile was renamed. Changing policy and obtaining fresh evidence are two distinct events.

### 13.4. Account locking remains independently effective

Strong assurance does not override a `DISABLED` state or a policy deny decision. A disabled admin must not keep administering simply because an unexpired strong assertion remains.

Subject identifiers can remain unchanged for tracing; access conditions must reflect current status.

## 14. Caching and synchronization in distributed systems

If every service caches only:

```text
subject S1 -> assurance HIGH
```

the system loses session scope, source, evidence age, and policy version.

A context cache may need the following information:

```text
subject_id
session_id or authentication_event_id
issuer and tenant/RP scope
accepted profile
authenticated_at
valid_until
mapping_version
revocation status or context version
```

This is not a mandatory field list for every cache. Choose according to what is cached: authentication evidence, mapping results, or decisions for a specific resource.

Caching an `ALLOW` decision also requires tracking action, resource, current permissions, and policy version. Do not reuse a read-action outcome to permit privilege changes.

TTLs must match related bounds. If a decision requires authentication within five minutes, do not cache `ALLOW` for an hour and overlook when the evidence becomes too stale. When the same context serves multiple actions with different thresholds, evaluate freshness per action.

Revocation needs a propagation mechanism to decision points: checking current state, invalidation events, or another designed mechanism. Short TTLs bound lag, yet do not guarantee instant revocation on their own.

If the state source is unreachable, behavior must follow the action's policy. For actions requiring confirmed valid evidence, never use a connection error as a reason to assume evidence remains strong enough.

Downgrading or revoking a context in one service must be respected by paths executing sensitive tasks; updating a badge on the UI alone is insufficient.

## 15. Auditing: why was the decision made?

A record containing only `assurance = 2` usually cannot explain why the system allowed access or requested re-authentication.

Example internal decision event:

```json
{
  "eventType": "ASSURANCE_POLICY_EVALUATED",
  "subjectId": "S1",
  "tenantId": "tenant-a",
  "action": "CHANGE_RECOVERY_METHOD",
  "authenticationEventRef": "auth-event-209",
  "profile": "APP_MFA_PROFILE",
  "mappingVersion": "mapping-2026-11",
  "policyId": "recovery-change-v3",
  "authenticatedAt": "2026-11-26T03:50:00Z",
  "evaluatedAt": "2026-11-26T04:00:00Z",
  "maxAuthenticationAgeSeconds": 300,
  "decision": "STEP_UP_REQUIRED",
  "reasonCode": "AUTHENTICATION_TOO_OLD"
}
```

The illustrative event shows the context had a matching profile, yet the authentication event was 600 seconds old, exceeding the 300-second threshold.

Event references and policy versions help distinguish source failures, mapping mistakes, missing permissions, and stale evidence. In operations, correlation IDs or suitable internal references also link steps without putting bearer tokens into logs.

Do not log passwords, OTPs, usable tokens, private keys, or full proofing dossiers to explain a decision. Authentication method details also need appropriate read permissions; not everyone viewing activity history needs to see which authenticator type a user used.

If a staff member approves an exception, record the actual actor, exception conditions, and expiration. Never turn a manual approval into fake evidence of an authentication event.

## 16. Assurance for workloads and risk signals

Concepts of subjects and trusted sources also apply to workloads, yet human-oriented profiles should not be copied mechanically.

A workload may have evidence of its runtime environment, credential issuer, or device state. Using them requires a separate framework and verification mechanism with clear scope. An mTLS certificate or a "managed" label does not automatically mean a workload meets an IAL or AAL from human workflows.

Nor should two configuration secrets in the same environment be treated as two independent factors merely because they have different names.

For users, signals like a familiar device or network address can affect action requirements. However, a low risk score does not generate the evidence required by an authentication profile.

```text
Possible:
  unfamiliar device -> require stronger context or deny per policy.

Never infer:
  familiar device -> treat as if missing authenticator were used.
```

If a product has adaptive authentication, specify exactly how signals are used and how changes are controlled. Never record an unprovenanced "confidence" score and compare it directly against a differently defined assurance level.

## 17. Common mistakes

| Mistake | What was confused | More suitable design |
| --- | --- | --- |
| Using `mfa_enrolled` to allow sensitive actions | Account config with session event | Evaluate current session context |
| Taking the strongest assurance ever seen | History with evidence for current request | Bind results to session and event |
| Treating `amr.length >= 2` as AAL2 | Method count with framework requirements | Authoritative mapping and profile validation |
| Using `iat` as authentication time | Token issuance with authentication event | Use the semantically right timestamp |
| Trusting any `acr = high` | String name with namespaced profile | Map by source and scope |
| Signed token means all levels accepted | Claim issuer with levels issuer may assert | Enforce trust contract |
| Assigning one shared number to IAL, AAL, FAL | Three distinct dimensions | Keep dimensions and frameworks explicit |
| Letting users edit assurance fields | Self-declared attributes with evidence | Separate authoritative write paths |
| Strong auth equals sufficient permission | Assurance with authorization | Check both permissions and evidence |
| Step-up on session A elevates session B | Same account with same context | Bind session and transaction |
| Source errors default to high level | Missing evidence with valid evidence | Handle missing data per policy |
| Renaming profile upgrades old contexts | Config change with fresh evidence | Version mappings and re-evaluate |

## 18. Practice scenarios

### Scenario A: MFA enabled, yet basic login

An account has enrolled MFA, yet the current session only went through a basic flow. The user wants to change the recovery address.

**Expected outcome:** check session context, not only enrollment flags. If the action requires a different profile or fresher authentication, perform step-up and re-evaluate before making the change.

### Scenario B: freshly refreshed token

A new token was issued one minute ago, while the context's authentication event occurred two hours ago. The action requires evidence within five minutes.

**Expected outcome:** context is not fresh enough. Refreshing does not satisfy re-authentication; use the actual timestamp of the authentication event.

### Scenario C: two IdPs with the same acr string

IdP A and IdP B both issue `acr = high`, yet only A has an approved trust mapping for the tenant.

**Expected outcome:** do not apply A's mapping to B. Missing an accepted source or profile is a trust issue, not a missing numeric comparison.

### Scenario D: student authenticates very strongly

A student completes the application's strongest profile and calls the API to export the entire class gradebook.

**Expected outcome:** deny due to lack of business permission. Strong assurance does not turn a student into an instructor or administrator.

### Scenario E: two sessions of the same subject

Laptop and phone both belong to S1. The user steps up on the laptop, then performs a sensitive operation on the phone.

**Expected outcome:** evaluate the phone's context. Do not use the laptop's result unless the system has a clearly defined evidence-transfer or binding mechanism.

### Scenario F: missing time claim

An issuer with a valid mapping returns an accepted profile without the timestamp needed for freshness checks.

**Expected outcome:** do not default to current time. Route to a workflow obtaining sufficient context or deny the action per policy; avoid infinite step-up loops when the source lacks support.

### Scenario G: proofing evidence revoked

A previously accepted proofing result is revoked by the authoritative source. One service still holds a stale cache entry.

**Expected outcome:** invalidation mechanisms or version checks must make current decisions reflect the revocation within committed bounds. Old history is kept for explanation, never used as still-valid evidence.

### Scenario H: administrator self-elevates attributes

A tenant admin updates a user profile and includes `assuranceLevel = 3`.

**Expected outcome:** the API does not write fields outside the operation's authority. If a special approval workflow exists, it must produce a distinct evidence or exception record with source and scope, never faking an authentication event that did not happen.

## 19. Applying to IAM design

When adding an assurance attribute, be able to answer: which process does it describe, which framework and version does it belong to, who asserts it, who has write rights, which subject and context does the evidence bind to, and what makes it too stale or revoked?

When using the attribute in policy, specify what the action requires, which sources are trusted, how mappings are managed, how missing evidence is handled, and whether authorization is checked independently.

A stable subject identifier tells which account is referenced. Assurance adds requirements on accepted evidence and processes. Access decisions are trustworthy only when both parts are bound to the right scope, right time, and right policy.
