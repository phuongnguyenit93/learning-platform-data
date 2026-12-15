# Interpreting amr, acr, and SAML AuthnContext Under a Trust Contract

An admin portal logs in via an Identity Provider (**IdP**) and receives a notice that "the user is authenticated." The portal must ensure the user completed sufficiently strong MFA before being allowed to alter critical settings. However, **a successful sign-in notice does not inherently reveal which authentication methods were used, how trustworthy they are, or when authentication occurred**.

Federated identity protocols have ways to describe authentication outcomes:

- **`amr`** in OpenID Connect (OIDC): references the methods used to authenticate.
- **`acr`** in OIDC: references an **authentication context class** per a classification system agreed upon by the parties.
- **SAML `AuthnContext`**: declares authentication context inside an assertion, typically via `AuthnContextClassRef` or another context declaration form.

These values **are not three equivalent names for "MFA enabled."** They only carry security meaning when the recipient understands **who issued them, how contents are protected, what the values mean, whether issuance policy is trustworthy, and whether the result is still fresh enough for the current action**.

This lesson belongs to the **Authentication Sessions and Identity Federation** chapter in the MFA and related authentication factors module. The content is general security knowledge, independent of programming languages, IdPs, or specific vendor platforms.

**After this lesson, you will be able to:**

1. Distinguish `amr`, `acr`, `auth_time`, and SAML `AuthnContext`.
2. Understand why a claim string only holds value under a **trust contract** between the IdP and the relying application.
3. Read and evaluate OIDC ID Token, SAML AuthnStatement, and step-up request examples.
4. Design context mappings across OIDC, SAML, and internal policies **without fabricating MFA evidence**.
5. Verify issuer, signature, audience, session, and freshness before permitting sensitive operations.
6. Build a testing matrix for missing claims, downgrades, stale authentications, and misconfigured mappings.

## 1. The Real Problem: A Service Relying on Another Party's Authentication

In a federated identity system, users typically interact with at least three roles:

| Role | Responsibility | Common name |
| --- | --- | --- |
| **User** | Presents authentication factors and requests service | End user/subject |
| **Identity Provider** | Verifies the user per its own procedures and issues results to relying parties | IdP; OpenID Provider (OP) in OIDC |
| **Relying service** | Checks results from the IdP and decides on session creation and access grants | Relying Party (RP) in OIDC; Service Provider (SP) in SAML |

```mermaid
sequenceDiagram
    participant U as User
    participant R as RP / SP
    participant I as IdP / OP
    U->>R: Wants access to sensitive service
    R->>I: Request authentication (optionally requesting context)
    I->>U: Perform or reuse authentication session
    U->>I: Supply evidence per IdP policy
    I-->>R: Protocol result with authentication context
    R->>R: Verify signature, source, context, and timestamp
    R->>R: Apply trust contract and authorization
    R-->>U: Allow, prompt step-up, or deny
```

The **trust boundary** lies between the IdP and the RP/SP. The RP does not directly observe every authentication step at the IdP; it receives a **protocol-issued assertion**. Therefore:

- The RP must verify the assertion comes from an **IdP trusted for that account/context**.
- The RP must know **what the IdP commits to regarding `amr`, `acr`, or `AuthnContext` values**.
- The RP must still independently control **app sessions and business permissions**; authenticating at the IdP does not automatically grant permission to modify every piece of data.

## 2. A Trust Contract Is More Than SSO Configuration

A **trust contract** here means the set of **technical and operational rules agreed upon by both parties** to interpret an authentication result. It may be documented in policies, service agreements, federation profile configs, and protocol documentation.

At a minimum, both parties must agree on:

1. **Which IdP is trusted:** issuer, metadata, keys/certificates, key rotation, and tenant scope.
2. **Which services may receive results:** audience, client ID, SP entity ID, and protocol bindings.
3. **What context values mean:** which criteria each `acr` or `AuthnContextClassRef` certifies.
4. **How `amr` is emitted:** which methods are recorded, which terms are supported, and when it may be omitted.
5. **Factor and attack-resistance requirements:** whether independent factors, user verification, phishing resistance, or hardware key protection are genuinely enforced.
6. **Authentication freshness:** which timestamps are emitted and how long they remain valid for sensitive actions.
7. **Fallback and recovery paths:** whether MFA resets, SMS, recovery codes, helpdesk actions, and exceptions still satisfy the same context.
8. **Operational changes:** who is authorized to change context definitions, policy versions, testing, and change notifications.
9. **Audit evidence:** what the RP can inspect if it suspects the IdP emitted an incorrect context.

If an IdP arbitrarily emits the string `"high"` with no policy description, the RP **cannot infer "high = two phishing-resistant factors"** purely from the string name.

## 3. `amr`: Authentication Methods Reported by the IdP

In OpenID Connect, `amr` (*Authentication Methods References*) is an **optional** ID Token claim taking the form of an **array of strings**. It describes the authentication methods the OP reports were used during authentication.

ID Token payload example **for illustration only**:

```json
{
  "iss": "https://idp.example.test",
  "sub": "subject-42",
  "aud": "client-admin-portal",
  "iat": 1767262500,
  "exp": 1767262800,
  "auth_time": 1767262200,
  "amr": ["pwd", "otp", "mfa"]
}
```

This is **illustrative JSON content**, not an actual signed JWT. The `example.test` domain and timestamps are purely for study.

Common terms in method registries may include:

| Example `amr` value | Reference-level meaning | What must not be inferred |
| --- | --- | --- |
| `pwd` | Password authentication was used | That password was the sole factor |
| `otp` | An OTP method was used | Whether OTP came from SMS, TOTP, or which app unless contract specifies |
| `mfa` | OP reports multi-factor authentication was applied | Certainly phishing-resistant or meeting highest assurance |
| `hwk` | Hardware-protected key involved per corresponding definition | That all devices are certified equally |
| `swk` | Software key involved per corresponding definition | Definitely confined to a single physical device |
| `pin` | PIN was used as an authentication method in the described context | PIN is independent of every other factor |
| `face` or `fpt` | Reports corresponding biometric method | That the service receives face/fingerprint data or knows real-world identity |

Some values are registered under **RFC 8176 and the IANA Authentication Method Reference Values registry**. However, **not every IdP emits the same set of values or granularity**. Custom values may exist that are defined solely by a vendor's contract or documentation.

### Three Important Limitations of `amr`

**First, `amr` is not a factor counter.** The array `["pwd", "otp", "mfa"]` does not mean "three factors"; `mfa` is an aggregate OP descriptor for MFA, not a third factor.

**Second, a method list does not prove independence.** Password and OTP retrieved from the same compromised device can share a single point of failure. Evaluating assurance requires examining authenticator design and operational processes.

**Third, `amr` does not inherently describe phishing resistance.** `otp` cannot distinguish whether a user can be tricked into typing a code onto a spoofed page. Even when cryptographic key methods are reported, the RP must still understand the IdP's context and criteria.

**Conclusion:** `amr` is useful for **explaining reported authentication methods**, aiding audits, and sometimes supporting policy if IdP/RP agreed; it should not be used alone as an assurance-level label.

## 4. `acr`: Authentication Context Class, Not a Method List

`acr` (*Authentication Context Class Reference*) is an **optional** OIDC claim whose value is **a string** referencing an authentication context class assigned by the OP to the authentication event.

Illustrative example:

```json
{
  "iss": "https://idp.example.test",
  "sub": "subject-42",
  "aud": "client-admin-portal",
  "iat": 1767262500,
  "exp": 1767262800,
  "auth_time": 1767262200,
  "acr": "urn:example:acr:phishing-resistant"
}
```

The value `urn:example:acr:phishing-resistant` is **invented by this lesson for illustration**. It is **not a standard ACR recognized by all IdPs**.

An internal contract might define:

| Illustrative value | Conditions IdP must prove under contract | What can the app use it for? |
| --- | --- | --- |
| `urn:example:acr:base` | Authenticated via agreed baseline process | Permit low-risk access |
| `urn:example:acr:mfa` | Met organization's specific MFA criteria | Permit operations requiring MFA |
| `urn:example:acr:phishing-resistant` | Met clearly specified phishing-resistant profile and corresponding lifecycle protections | Usable for high-risk actions per policy |

These labels only carry value when their **definitions and IdP enforcement** have been verified. For instance, a "phishing-resistant" profile must specify authentication types, RP/origin binding or equivalent mechanisms, user verification when mandatory, recovery paths, and fallback handling.

### Quick Comparison

| Aspect | `amr` | `acr` |
| --- | --- | --- |
| OIDC data type | Array of strings | Single string |
| Question answered | "Which methods did the OP report using?" | "Which context class did the OP report the auth belongs to?" |
| Security meaning | Depends on method definitions and collection | Depends on profile and trust contract |
| Can be omitted? | Yes | Yes |
| Proves phishing resistance alone? | No | Only when **the profile is defined and the trusted IdP enforces it properly** |
| Replaces authorization? | No | No |

Sometimes an RP **receives `acr` without `amr`**, because the contract only requires the IdP to emit an aggregate context. That is not automatically an error. Conversely, having `amr` without `acr` is insufficient to synthesize an ACR if policy demands an agreed profile.

## 5. "Requesting ACR" Differs from "Receiving a Compliant ACR"

In OIDC, an RP can **request** a context class via parameters like `acr_values` or the protocol-supported `claims` mechanism.

Example authorization request containing illustrative values:

```text
scope=openid
response_type=code
client_id=client-admin-portal
acr_values=urn:example:acr:phishing-resistant
```

**This only illustrates the relevant parameters**, not a complete Authorization Request. Real requests also need redirect URI handling, state, nonce when applicable, PKCE, and conditions for the chosen flow.

In OIDC, `acr_values` expresses the context values the RP prefers the OP to use; **never assume the OP always complies or always returns the desired value**. The `claims` mechanism allows expressing more detailed claim requests, including essentiality, yet support levels and error behavior must be confirmed per protocol, configuration, and contract with the OP.

For sensitive actions, the RP must:

1. Construct the request per protocol.
2. **Inspect the actual result** inside a verified ID Token.
3. Match `acr` against the **contract-permitted profiles**.
4. Check authentication freshness and other policy conditions.
5. Deny or prompt step-up when the result is **missing, unrecognized, or insufficiently strong**.

A "Require MFA" button in the RP does not make the OP obey policy without **corresponding technical enforcement and trust contracts**.

## 6. `auth_time` and Freshness: A New Token Is Not Necessarily a New Auth

Besides "authenticated by which method?", RPs often need to know **when the user authenticated**.

In OIDC:

- `auth_time`: time the OP performed user authentication, expressed in Unix time, when the claim is emitted.
- `iat`: time the token was issued.
- `exp`: deadline beyond which the token is no longer accepted.

These three timestamps **are not synonymous**.

For example, the OP authenticated the user at 09:00 and maintained an SSO session. At 15:00, the RP app requests a new ID Token and the OP issues:

```text
auth_time = 09:00   (authentication time at OP)
iat       = 15:00   (ID Token issuance time)
exp       = 15:05   (ID Token expiration)
```

The RP **must not use `iat=15:00` to infer that the user re-entered MFA at 15:00**.

### Step-Up Needs Both Method and Timestamp

Suppose policy requires:

- Context belonging to the agreed phishing-resistant profile; and
- Fresh enough authentication, e.g., within **5 minutes** before the admin operation.

The five-minute example is an **illustrative rule**, not a mandatory lifetime for every app.

The RP must evaluate all of:

```text
Is ACR recognized?
AND does context satisfy the required profile?
AND is auth_time present and meaningful per contract?
AND is the authentication timestamp fresh enough?
AND are the token and session still valid?
```

OIDC can use `max_age` to request an authentication age cap, and `prompt=login` to ask the OP to reauthenticate per protocol semantics. **Ultimately the RP must still verify the received `auth_time` and `acr`**; never assume sending parameters suffices.

If you need to distinguish **freshly executed MFA** from **reusing an IdP session that previously ran MFA**, the contract must specify clearly what `auth_time`, ACR, and OP step-up behavior mean.

## 7. SAML `AuthnContext`: Describing Context Inside an Assertion

In SAML 2.0, an assertion can contain an **`AuthnStatement`** (information about the authentication event). Inside it, `AuthnContext` describes the context reported by the IdP.

Illustrative XML snippet:

```xml
<saml:AuthnStatement
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    AuthnInstant="2026-01-01T09:00:00Z"
    SessionIndex="_session-example">
  <saml:AuthnContext>
    <saml:AuthnContextClassRef>urn:oasis:names:tc:SAML:2.0:ac:classes:PasswordProtectedTransport</saml:AuthnContextClassRef>
  </saml:AuthnContext>
</saml:AuthnStatement>
```

**Attention:** this is an **illustrative assertion snippet**, not a complete signed SAML Response. In real deployments, signatures, bindings, conditions, and other protocol checks are mandatory per profile.

Concepts:

| Component | Meaning | What must not be misunderstood |
| --- | --- | --- |
| `AuthnStatement` | Reports the subject's authentication per the IdP | Not the SP's authorization decision |
| `AuthnInstant` | Authentication timestamp reported by the IdP | Not when the SAML Response just arrived |
| `SessionIndex` | Related session reference at the IdP if present | Does not prove authentication just occurred |
| `AuthnContext` | Declares authentication context | Does not inherently carry a universal "strength score" |
| `AuthnContextClassRef` | URI referencing a context class | Does not automatically equate to MFA |
| `AuthnContextDecl`/`AuthnContextDeclRef` | Context declaration form or declaration reference | Must be handled per actual structure and profile |

For instance, the standard `PasswordProtectedTransport` describes **a SAML authentication context class**—never read it by default as "phishing-resistant MFA."

SAML defines various standard AuthnContext classes, yet **no universal assurance ordering should be inferred** merely by reading class names. If an organization needs high/low tiers, definitions and comparison rules must be agreed upon by IdP/SP.

## 8. `RequestedAuthnContext` and `ForceAuthn`: SP Intent

When an SP initiates login via SAML, it can use `AuthnRequest` to express the context it wants the IdP to satisfy.

Illustrative request snippet:

```xml
<samlp:RequestedAuthnContext
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    Comparison="exact">
  <saml:AuthnContextClassRef>urn:example:saml:context:mfa</saml:AuthnContextClassRef>
</samlp:RequestedAuthnContext>
```

The URI `urn:example:saml:context:mfa` in the example is an **illustrative value invented by this lesson**, meaningful only if IdP and SP agreed on that profile.

`Comparison="exact"` asks to match the stated class per SAML request semantics. Values like `minimum`, `maximum`, or `better` can only be safely used when there are **hierarchy/comparison semantics** identically understood by both parties; never rank AuthnContext URIs on your own by name.

SAML `AuthnRequest` also has the `ForceAuthn` attribute asking the IdP to **reauthenticate the user rather than relying solely on an existing session** per protocol semantics. However:

- The SP must know whether the IdP supports, understands, and enforces the request.
- The SP must check the **actual AuthnContext and `AuthnInstant`** in the received assertion.
- A `ForceAuthn` request does not guarantee the authentication method satisfied the desired strong profile.
- With unsolicited/IdP-initiated SSO, request–response relationships differ from SP-initiated flows; policy must clearly specify what is accepted and checked.

**A request never replaces verification.** This rule holds for both OIDC `acr_values` and SAML `RequestedAuthnContext`.

## 9. Comparing OIDC and SAML Without Forcing Them into One

| Question | OIDC | SAML 2.0 |
| --- | --- | --- |
| Which authentication methods are reported? | `amr` if emitted by OP | No direct `amr` claim equivalent in SAML core |
| Which authentication context class is declared? | `acr` | `AuthnContext`, typically `AuthnContextClassRef` |
| When did authentication occur? | `auth_time` if present | `AuthnInstant` |
| Want a specific context? | `acr_values` or claim requests per OIDC | `RequestedAuthnContext` |
| Want fresh authentication? | `max_age`, `prompt=login`, and verify result | `ForceAuthn` and verify `AuthnInstant` |
| Must result be protected and verified? | ID Token, signature/issuer/audience/nonce/expiry per flow | Assertion/Response, signature, issuer, audience, recipient, expiry... |
| Know whether user has business permissions yet? | **Not yet** | **Not yet** |

**No automatic one-to-one mapping exists** across `amr`, `acr`, and `AuthnContextClassRef`. They express different layers of meaning. Nor should a standard `AuthnContextClassRef` value be assumed equal to a specific `amr` set.

When translating across an identity broker (SAML↔OIDC gateway), the broker may only **emit target contexts proven compliant under contract**. It must never "upgrade" assurance simply because it translated a string name.

## 10. Contract-Driven Mapping: Criteria First, URIs Second

A safe design defines **internal control profiles**, then maps each issuer into those profiles when evidence exists.

Illustrative contract example:

| Internal profile | Criteria needing verification in contract | Recognized OIDC `acr` (illustrative) | Recognized SAML context (illustrative) |
| --- | --- | --- | --- |
| **BASE** | Account authenticated at baseline level | `urn:example:acr:base` | `urn:example:saml:context:base` |
| **MFA** | At least two factor groups per independence criteria, proper fallback and recovery controls | `urn:example:acr:mfa` | `urn:example:saml:context:mfa` |
| **PR-MFA** | Evaluated phishing-resistant method, UV required if policy demands, lifecycle and recovery meet criteria | `urn:example:acr:phishing-resistant` | `urn:example:saml:context:phishing-resistant` |

**All `urn:example:*` URIs in the table are hypothetical**, not standard URNs or certifications any IdP must recognize. An IdP may use completely different profile names.

Proper operational flow:

1. List **actions/resources needing protection**.
2. Define requirements for factors, phishing resistance, sessions, and recovery.
3. Agree on profiles and verification evidence with each IdP.
4. Configure allowlists of **issuer + context value + contract version**.
5. Upon receiving results, verify the token/assertion and map **per exact issuer**.
6. If no trusted mapping rule applies, treat context as **unproven**, rather than guessing from words like "MFA," "strong," or "high."
7. Test fallbacks, account recovery, and IdP policy changes.

### Do Not Auto-Map `amr` to the PR-MFA Profile

Example payload:

```json
{
  "amr": ["pwd", "otp", "mfa"]
}
```

That array lets us conclude that **the IdP reported** using password and OTP with an MFA mechanism. Yet it is **insufficient** to map to "phishing-resistant": OTPs can be phished onto spoofed pages or relayed in real time.

A mapping rule like `if amr includes "mfa" then high_assurance=true` is a **dangerous rule** unless "high_assurance" actually holds a narrow, defined meaning backed by the IdP. For phishing-resistant requirements, evidence/profiles satisfying that exact requirement must be used.

## 11. Verify the ID Token Before Interpreting Claims

No matter how nice `acr` looks, the RP **must never trust JSON content sent by the client itself**. In OIDC, info must come from an ID Token verified per flow and OP configuration.

Essential checks:

- **Signature and keys:** verify signature, accepted algorithms, and keys matching the trusted OP.
- **Issuer (`iss`):** matches configured OP for that context/account.
- **Audience (`aud`):** ID Token genuinely intended for the RP/client; verify `azp` requirements where applicable.
- **Validity (`exp`, `iat`):** check per protocol rules and policy-defined bounded clock skew.
- **Nonce and request binding:** if `nonce` is used in the flow, verify per rules; also bind the login transaction via `state`/PKCE where applicable.
- **Subject (`sub`):** bind identity to exact issuer/tenant; never rely solely on display email as unique ID.
- **Context (`acr`/`amr`):** only interpret per contract after the token is trusted.
- **Freshness (`auth_time`):** use real auth timestamp when policy requires; never substitute `iat`.

In systems with multiple OPs or identity brokers, identical ACR strings from two issuers **do not inherently share the same meaning**. RPs must look up by exact **issuer and contract**.

**Note:** Access Tokens and ID Tokens serve different purposes. RPs must not accept an arbitrary Access Token as an ID Token to infer user context. Likewise, never treat an OAuth scope named "mfa" as proof the OP ran MFA.

## 12. Verify the SAML Assertion Before Interpreting `AuthnContext`

The SP must fully validate SAML per the deployed binding/profile. Typically critical checks:

- **Signature:** verify valid signature against trusted IdP certificate/metadata; guard against signing wrong elements and XML Signature Wrapping.
- **Issuer:** matches configured IdP for the SP/tenant.
- **AudienceRestriction:** assertion intended for the exact SP.
- **Destination/Recipient:** result delivered to exact endpoint and bearer confirmation conditions.
- **`InResponseTo`:** bind to pending SP-initiated request where applicable, avoiding unsolicited out-of-transaction responses.
- **NotBefore/NotOnOrAfter:** validate time intervals, including SubjectConfirmationData per profile.
- **Subject/NameID:** map to exact account, not merely email or display name.
- **`AuthnStatement`/`AuthnContext`:** read context of the actual authentication event asserted by the IdP.
- **Replay protection:** track processed assertion IDs or Response IDs to prevent duplicate session creation.

Never treat SAML `SessionNotOnOrAfter` (if present) or `NotOnOrAfter` as a fresh authentication timestamp. **`AuthnInstant` is the timestamp reported by the IdP for the auth event**, while assertion validity bounds mainly limit when the message may be accepted.

When an SP receives an assertion with insufficient context, the right decision is **requiring supported step-up or denying the operation**. Never automatically turn `PasswordProtectedTransport` into "MFA" just because the user entered the corporate system.

## 13. RP/SP Sessions and IdP Sessions Have Different Lifecycles

A user may simultaneously hold:

- An SSO session at the IdP.
- An App A session.
- An App B session.
- A prior MFA authentication event.

These sessions do not necessarily start, expire, or get revoked at the same time.

```mermaid
flowchart LR
    U["User"] --> I["IdP: SSO session"]
    I --> A["RP A: application session"]
    I --> B["SP B: application session"]
    I --> C["RP C: application session"]
    A --> D["Sensitive action: check ACR and freshness"]
    B --> E["Routine action: different policy"]
```

Points to separate:

- **A token/assertion valid** to start a session may not remain fresh enough for an action hours later.
- **A new RP session** does not mean the IdP just reauthenticated.
- **A newly issued ID Token** does not mean fresh MFA occurred.
- **Logging out of an RP** does not guarantee IdP or other RP sessions terminated.
- **Changing/losing an authenticator at the IdP** may require RPs to re-evaluate existing sessions per policy, rather than waiting for next login.

For sensitive operations, RPs should store **trusted authentication context** with timestamps, check validity, and bound reuse—never merely storing a `is_mfa=true` flag lacking source or timestamp.

## 14. Step-Up: From High-Risk Request to Trusted Decision

Suppose a user logged into an enterprise portal under a baseline profile, but prepares to **add a new administrator**. The application demands an agreed phishing-resistant MFA profile and sufficiently fresh authentication.

Logical flow:

1. RP identifies the action as high risk.
2. RP checks whether the current session already holds a **valid and fresh enough context**.
3. If not, RP initiates an authentication/step-up request to the IdP using appropriate protocol parameters.
4. IdP performs the method per policy and issues a result.
5. RP **verifies the actual result** (signature, issuer, audience, subject, context, timestamp).
6. RP proceeds with the action only if contract criteria are satisfied.
7. RP checks **authorization for the action** separately from authentication.

```mermaid
flowchart TD
    A["Sensitive action requested"] --> B{"RP session has sufficient and fresh context?"}
    B -- "Yes" --> F["Check authorization and business rules"]
    B -- "No" --> C["Request IdP step-up"]
    C --> D["Receive and verify ID Token / SAML assertion"]
    D --> E{"Context, timestamp, and contract met?"}
    E -- "No" --> X["Deny / guide to qualifying method"]
    E -- "Yes" --> F
    F --> G{"Permitted to act?"}
    G -- "Yes" --> H["Execute action"]
    G -- "No" --> X
```

### When the IdP Does Not Support the Required Profile

The application can:

- Deny the sensitive operation.
- Guide the user to enroll a strong enough factor.
- Use another authorized IdP/flow if policy permits.
- Route to a protected exception workflow commensurate with risk.

**Never silently downgrade requirements** from `PR-MFA` to `SMS OTP` just to "unblock" users, especially when phishing resistance is mandatory.

## 15. Pseudocode for Trust-Contract-Driven Decisions

This is a logical model, **not a specific product's API or syntax**:

```text
AUTHORIZE_HIGH_RISK_ACTION(federated_result, local_session, action):
    ASSERT VALIDATED_PROTOCOL_RESULT(federated_result)

    issuer  = federated_result.verified_issuer
    subject = federated_result.verified_subject
    context = federated_result.authn_context
    time    = federated_result.authn_time

    contract = TRUST_CONTRACT_FOR(issuer, local_application)
    REQUIRE contract EXISTS AND is_current

    REQUIRE SUBJECT_MATCHES_LOCAL_ACCOUNT(issuer, subject, local_session)
    REQUIRE CONTEXT_VALUE_RECOGNIZED_BY(contract, context)
    REQUIRE PROFILE_FOR(context, contract) SATISFIES action.required_profile

    IF action.requires_recent_authentication:
        REQUIRE time IS PRESENT AND TRUSTED_FOR_FRESHNESS(contract)
        REQUIRE SERVER_NOW - time <= action.max_auth_age
        REQUIRE time IS NOT IMPLAUSIBLY_IN_FUTURE

    # amr may serve as an additional signal if required by contract,
    # but must never self-elevate profile from unproven amr strings.
    REQUIRE ADDITIONAL_METHOD_EVIDENCE_IF_CONTRACT_REQUIRES_IT()

    REQUIRE LOCAL_SESSION_IS_VALID(local_session)
    REQUIRE LOCAL_AUTHORIZATION_ALLOW(subject, action)

    RETURN ALLOW
```

**An essential detail:** `CONTEXT_VALUE_RECOGNIZED_BY` must evaluate **issuer and contract version**, not merely string matching. A matching string emitted by an untrusted IdP must never grant privileges.

If the contract gives no clear meaning to a received value, the RP should conclude **"insufficient evidence,"** rather than guessing "definitely weak" or "definitely strong." For actions requiring a mandatory profile, the outcome must be **disallowed** until compliant authentication occurs.

## 16. Identity Brokers: Where Context Is Easily Lost or Falsely Elevated

An organization may translate protocols:

```text
External SAML IdP → Identity broker → Internal OIDC RP
```

The broker receives `AuthnContext` and emits an ID Token containing `acr` or `amr`. This requires extreme care.

### Proper Mapping

A broker may emit a target `acr` when:

1. It **has verified the SAML assertion** per protocol.
2. Verified the right issuer, tenant, subject, and context.
3. Contract with source IdP defines **the conditions guaranteed by the source context**.
4. Contract with target RP defines **the conditions of the target ACR**.
5. Target criteria are met, including freshness, fallback, and lifecycle controls where applicable.
6. The broker stores sufficient reference evidence and mapping rule version for auditing.

### Improper Mapping

Unsafe example:

```text
IF any SAML AuthnContextClassRef exists:
    issue acr = "urn:example:acr:phishing-resistant"
    issue amr = ["mfa"]
```

An assertion carrying `PasswordProtectedTransport` still has an `AuthnContextClassRef`, yet it **does not prove a phishing-resistant profile**. The broker must never emit assertions stronger than actual evidence.

Similarly, if the source IdP only reports an aggregate `AuthnContext`, the broker **cannot fabricate `amr=["pwd","otp"]`** unless it has a trusted source detailing which methods were used.

## 17. Fallback and Recovery Paths Determine Context Honesty

Suppose ACR profile `PR-MFA` is advertised as "requires phishing-resistant method." Yet an account can be recovered via a helpdesk phone call checking only date of birth, and immediately log in receiving the `PR-MFA` claim.

You must ask:

- Does the IdP emit ACR based on the **actual authentication method of this login** or based on **MFA configured in the account profile**?
- Can a fallback path lower assurance while **keeping the exact same ACR name**?
- Does the recovery workflow verify identity and re-issue authenticators commensurately?
- Are backup codes or SMS allowed where a phishing-resistant profile is mandatory?
- When a device is lost/revoked, how are existing sessions handled?

**A sound policy must define context issuance rules per authentication event**, not solely by whether the account "registered a security key" in the past.

If the OP lets a user log in with password + SMS when a strong profile was requested, the RP must recognize that context **does not meet the phishing-resistant profile**, unless equivalent methods/criteria are proven per policy.

## 18. Common Inference and Downgrade Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Trusting `amr=["mfa"]` as guaranteed phishing-resistant | Accepts relayable OTP mechanisms | Require defined phishing-resistant profile and contract |
| Treating `acr="high"` as a universal standard | Value can mean different things across issuers | Map by issuer + contract |
| Substituting `iat` for `auth_time` | Fresh token masks stale authentication | Verify true auth timestamp |
| Sending `acr_values` without checking output | IdP may use a different context | Inspect actual received `acr` |
| Sending `ForceAuthn` and assuming strong MFA ran | May only reauthenticate with a weak method | Check `AuthnInstant` and `AuthnContext` |
| Reading `PasswordProtectedTransport` as MFA | Elevates assurance without evidence | Interpret per agreed SAML profile |
| Broker converts every SAML context into strong ACR | Downgrades controls post-translation | Conditional mapping, auditing, fail closed |
| Checking claims without verifying signature/audience | Forged or misdirected tokens/assertions | Protocol verification before claims |
| Using email as sole subject identifier | Risk of cross-tenant account misbinding | Bind `iss` + `sub` / NameID per contract |
| Allowing SMS fallback for roles requiring PR-MFA | Weak path breaks strong policy | Commensurate fallback/recovery governance |
| Storing `is_mfa=true` in RP for many hours | Cannot evaluate freshness or source | Store context with origin, time, and limits |
| Treating strong authentication as authorization | Broken access control | Separate business permission checks |

## 19. Trust Contract and Step-Up Testing Matrix

Only execute with **authorized IdPs, SP/RPs, and test accounts**. Never attempt to forge tokens to access others' services.

| Case | Condition | Expected result |
| --- | --- | --- |
| T01 | ID Token valid signature, issuer, audience, and contracted ACR | Proceeds to session/freshness/authorization checks |
| T02 | ID Token has strong `acr` but invalid signature | Denied |
| T03 | Valid token from untrusted `iss` | Denied |
| T04 | Token issued for another client | Denied per audience/flow check |
| T05 | `acr` missing while action requires specific profile | Do not infer; step-up or deny |
| T06 | `amr` contains `mfa` while `acr` fails requirement | Do not elevate to required profile from `amr` alone |
| T07 | `acr` correct but `auth_time` too old | Disallow action requiring fresh authentication |
| T08 | Fresh `iat` with stale `auth_time` | Do not treat as fresh MFA |
| T09 | RP sends strong `acr_values`, OP returns weaker ACR | Disallow; handle insufficient assurance |
| T10 | IdP emits unfamiliar `amr` outside RP's known set | Do not invent meanings; follow contract |
| T11 | Two issuers use identical `acr` string with different contracts | Only approved issuer/profile accepted |
| T12 | Valid SAML assertion with accepted context | Proceeds to timing/authorization checks |
| T13 | SAML assertion has `PasswordProtectedTransport` when SP needs MFA | Do not treat as MFA |
| T14 | SAML `AuthnInstant` old, `IssueInstant` new | Do not treat as fresh reauthentication |
| T15 | SP requests `RequestedAuthnContext`, receives another class | Do not assume IdP complied |
| T16 | SAML `ForceAuthn` sent yet IdP fails to report matching context | Do not grant sensitive action |
| T17 | SAML response has wrong Audience/Recipient | Denied despite good-looking AuthnContext |
| T18 | SAML assertion replayed | Replay rejected per profile |
| T19 | Federation broker receives low SAML level, emits high OIDC level | Translation policy must block |
| T20 | Broker has no mapping for source context | Must not fabricate strong ACR or AMR |
| T21 | User signs in with SMS fallback when PR-MFA profile mandatory | Do not emit/accept PR-MFA without meeting criteria |
| T22 | Account has MFA reset and creates session via weak recovery | Must not consider high ACR achieved |
| T23 | RP session stays active after context expires freshness for sensitive op | Require step-up before that operation |
| T24 | User meets required ACR yet lacks business permissions | Denied by authorization |
| T25 | Contract config updates version; old token carries previously accepted context | Handled per version-transition policy and freshness |
| T26 | Token has `amr` without `acr` | Handled per contract requirements; never interpolate ACR |
| T27 | ID Token valid yet app switched to another account/tenant | Do not misbind subject/session |
| T28 | IdP returns error unable to meet required level | Do not silently downgrade; offer safe guidance path |

When testing, observe **outgoing requests, verified tokens/assertions, mapping decisions, auth timestamps, and authorization outcomes**. A "SSO succeeded" banner does not prove the app enforced the trust contract.

## 20. Logging and Auditing: Record Evidence, Never Secrets

To investigate why an RP permitted an action, record **policy decisions** alongside verified context while minimizing personal data.

Useful metadata:

- RP session/transaction reference ID without logging full tokens.
- Verified issuer/tenant and appropriately referenced internal account ID.
- Received context value **after validating the token/assertion**.
- Contract profile and mapping rule version applied.
- Authentication timestamp and age at decision time.
- Step-up outcome, required profile, and accept/reject reason.
- Admin event reference when policies or exceptions change.

Logical audit example:

```yaml
event: "federated_auth_context_evaluated"
relying_party: "admin-portal"
issuer_ref: "trusted-idp-1"
account_ref: "local-user-042"
requested_profile: "PR-MFA"
received_context: "urn:example:acr:phishing-resistant"
contract_version: "policy-v3"
auth_age_seconds: 95
result: "allowed_after_authorization"
```

This is **illustrative data**, not a mandatory schema or proof any real IdP achieved PR-MFA.

**Never store** raw ID Tokens, assertions containing unnecessary PII, access tokens, session cookies, OTPs, private keys, recovery codes, or biometric data in broad-access logs. Audits require access control, retention limits, and incident handling plans.

## 21. Three Analysis Scenarios

### Scenario A — MFA in `amr`, Without a Contract-Recognized ACR

An admin portal reads relevant claims from a verified ID Token:

```json
{
  "amr": ["pwd", "otp", "mfa"],
  "auth_time": 1767262200
}
```

The portal requires a phishing-resistant profile.

**Analysis:** `amr` tells us the methods reported by the IdP, yet cannot guarantee OTP resists phishing. If the contract requires an `acr` denoting a phishing-resistant profile and the token lacks it, the RP **lacks sufficient evidence to permit**. Prompt appropriate step-up or deny.

### Scenario B — SAML Context Looks Strong, Yet Auth Session Is Stale

An SP receives a newly issued assertion with an MFA-trusted context. However, `AuthnInstant` shows authentication happened hours earlier, while the operation requires fresh authentication.

**Analysis:** relying only on `IssueInstant` or Response arrival time causes misjudgment. The SP must inspect `AuthnInstant`, enforce age limits, and trigger ForceAuthn/RequestedAuthnContext or a fresh verification flow per contract if needed.

### Scenario C — Broker Translates SAML to OIDC

A partner IdP emits SAML with `PasswordProtectedTransport`. A broker applies the rule "if AuthnContext exists, emit `acr=phishing-resistant`."

**Analysis:** this is an **unsubstantiated assurance-elevation flaw**. The broker must stop that mapping and only emit target context when source semantics are understood and conditions verified. Nor may an RP trust a URI blindly without knowing the issuer and translation contract.

## 22. Design and Operations Checklist

- [ ] RP/SP clearly identifies which IdPs are trusted per account/tenant group.
- [ ] A **trust contract** defines meanings for every ACR/AuthnContext and matching security requirements.
- [ ] `amr` is treated as a method descriptor; **elements are not counted to verify factor count**.
- [ ] `acr` is mapped by issuer and profile, never ranked arbitrarily by string name.
- [ ] SAML `AuthnContextClassRef` is interpreted per spec/contract, never automatically treated as MFA.
- [ ] `acr_values`/`RequestedAuthnContext` requests are followed by **checking actual returned results**.
- [ ] When fresh auth is needed, RP/SP checks `auth_time`/`AuthnInstant` instead of `iat`/`IssueInstant`.
- [ ] OIDC ID Tokens are fully verified: signature, issuer, audience, expiry, transaction binding, and subject.
- [ ] SAML assertions/Responses are verified per profile: signature, issuer, audience, recipient, expiry, InResponseTo, and replay.
- [ ] Identity brokers never emit ACR or AMR stronger than verified source evidence.
- [ ] Fallbacks, recovery, MFA resets, and exception paths never invalidate committed context meanings.
- [ ] Policy version changes undergo compatibility testing and define old-session handling rules.
- [ ] High-risk operations enforce step-up and fresh enough context.
- [ ] **Business authorization** is always checked separately post-authentication.
- [ ] Audits capture issuer, context, contract version, timestamps, and outcomes without raw tokens/secrets.
- [ ] Tested missing claims, unfamiliar issuers, weak contexts, stale auth, bad broker mappings, and method downgrades.

## 23. Practical Exercises and Discussion

**Exercise 1 — Classifying claims.** Given an ID Token with `amr=["pwd","otp","mfa"]` and `acr="urn:example:acr:mfa"`, state clearly what each field indicates and what **cannot be inferred** about phishing resistance.

**Exercise 2 — Trust contract.** Build a table covering three profiles—BASE, MFA, and PR-MFA—for a hypothetical RP. Each profile must list factor criteria, freshness, fallback/recovery, accepted IdPs, and testing methods.

**Exercise 3 — Distinguishing timestamps.** An ID Token is issued at 15:00 while `auth_time` reads 09:00. The app requires authentication within 10 minutes. What is the conclusion and what must the OP be asked to do?

**Exercise 4 — From `acr_values` to outcome.** RP requests a strong profile yet OP returns a weak `acr`. Design handling that blocks the admin operation without causing an infinite step-up redirect loop.

**Exercise 5 — SAML AuthnContext.** Read the `AuthnStatement` example in Section 7. Identify `AuthnInstant`, `SessionIndex`, and `AuthnContextClassRef`. Why can `PasswordProtectedTransport` not be called MFA?

**Exercise 6 — RequestedAuthnContext.** An SP picks `Comparison="minimum"`, yet IdP/SP have not agreed on class ordering. Analyze the risk and how to switch to verifiable rules.

**Exercise 7 — Broker.** Design a SAML→OIDC mapping ensuring a source context is never promoted to PR-MFA without evidence. Specify handling for unknown contexts and audit logging rules.

**Exercise 8 — Session separation.** A user still has an App A session and IdP SSO while the IdP just revoked an authenticator. Propose risk re-evaluation principles before sensitive operations at A.

**Exercise 9 — Testing.** Pick eight cases from Section 19; specify hypothetical inputs, validation results, mapping decisions, freshness conditions, and expected RP/SP responses.

**Exercise 10 — Assessing recovery.** An IdP promises PR-MFA yet permits SMS recovery and still returns `acr=PR-MFA`. List questions to ask the IdP before accepting the contract.

### Self-Assessment Questions

1. How do `amr` and `acr` differ in the questions they answer?
2. Why does `amr=["pwd","otp","mfa"]` not prove three factors?
3. Why does `acr="high"` have no universal assurance meaning?
4. Can an RP assume step-up succeeded just by sending `acr_values`?
5. How does `auth_time` differ from `iat`?
6. What is the role of `max_age` when an RP requests authentication freshness?
7. Inside which SAML structure does `AuthnContextClassRef` reside?
8. How does `AuthnInstant` differ from SAML `IssueInstant`?
9. Do `RequestedAuthnContext` and `ForceAuthn` themselves guarantee a phishing-resistant method?
10. Why does OIDC `amr` lack a direct equivalent mapping in SAML core?
11. When a broker converts SAML→OIDC, what evidence is required before emitting a strong ACR?
12. Why must issuer and audience be checked before reading `acr` or `AuthnContext`?
13. How can weak recovery undermine a trust contract?
14. Why does a valid RP app session not mean the MFA context is still fresh enough?
15. Does passing PR-MFA authentication automatically grant a user permission to delete resources?

## 24. Key Takeaways

- **`amr` describes methods, `acr` describes a context class; SAML `AuthnContext` declares context inside SAML structure.** They are not interchangeable labels.
- **Context values carry meaning by issuer and trust contract**, not from words like "mfa," "high," or "strong" in a string.
- **Requesting ACR/AuthnContext is only a request**; the RP/SP must verify the actual received context and apply its own policy.
- **Freshness is a separate attribute.** `auth_time` and SAML `AuthnInstant` differ from token/assertion issuance times.
- **Protocol validation precedes context interpretation:** signature, issuer, audience, expiry, subject, and anti-replay are foundational.
- **Identity brokers must never synthesize assurance higher than source evidence.** Fallbacks and recovery belong inside trusted profile definitions.
- **Strong MFA does not replace authorization and session management.** Sensitive actions require sufficiently strong, sufficiently fresh context plus valid business permissions.
