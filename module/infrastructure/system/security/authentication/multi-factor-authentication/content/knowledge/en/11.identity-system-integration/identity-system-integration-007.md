# Verifying Claims and Mapping Assurance Levels When Federated Systems Return MFA Results

## 1. The Problem: IdP Says “MFA Succeeded”—Should the App Trust It Immediately?

An enterprise lets employees sign in to a finance application through a centralized identity system (*Identity Provider — IdP*). The IdP returns an ID token whose `amr` field contains the value `mfa`. The application immediately allows the user to approve high-value transactions.

That decision can be wrong even when the token is validly signed. **`mfa` is merely a declared piece of information**: the application must also know *who declared it, whom the token was issued for, which actual authentication method was used, how the assurance level is defined, and how long ago the user authenticated*. Password + TOTP and a FIDO2 passkey with user verification can both be described as MFA, yet they differ sharply in phishing resistance.

This lesson belongs to the **Identity System Integration** chapter of **multi-factor authentication (MFA)**. It covers **general security** applicable to OIDC/OAuth, SAML, SSO, enterprise portals, and services relying on identity providers, independent of programming language.

After this lesson, you will be able to:

1. Verify **assertion/token authenticity before reading any claims**.
2. Correctly interpret `acr`, `amr`, `auth_time` (OIDC) and `AuthnContext`, `AuthnInstant` (SAML).
3. Establish an **assurance-level mapping table with clear provenance, scope, and versioning** rather than guessing from `"mfa"` strings.
4. Decide whether to **allow, request step-up, or deny** when evidence falls short, is stale, or is untrusted.
5. Test cases covering wrong audience, cross-IdP tokens, missing claims, flawed mappings, and stale authentication outcomes.

**Main thesis:** *A cryptographically valid assertion* is a necessary condition for using data sent by the IdP; *an assertion demonstrating the exact MFA level required by the application* is a **separate decision**. Neither may be skipped.

## 2. Trust Boundaries Between IdP and Application

In a federated system, the **Relying Party (RP)** is the application receiving and consuming identity results; in SAML, it is typically called the **Service Provider (SP)**. The IdP authenticates the user, determines or records authentication context, and issues an **assertion** to an RP with which it holds a trust relationship.

```mermaid
flowchart LR
    U[User] -->|Password / passkey / MFA| IDP[IdP authenticates]
    IDP -->|OIDC ID token or SAML assertion| RP[RP verifies source and protocol]
    RP --> M[Interpret claims per trust contract]
    M --> P{Meets action policy?}
    P -- Yes --> A[Grant appropriate session / permissions]
    P -- Insufficient --> S[Reauthentication / step-up]
    P -- Unverifiable --> D[Deny; never silently downgrade]
```

There are **three sequential verification layers**:

| Layer | Verification Question | Example Mistake |
|---|---|---|
| **1. Source and integrity** | Did the assertion come from a trusted IdP, intact, intended for this RP and this request? | Accepting a JWT signed by another IdP or minted for a different client |
| **2. Claim semantics** | What do `acr`/`amr` or `AuthnContext` **mean at that specific IdP**, under active config? | Treating every `mfa` value as “phishing-resistant key” |
| **3. Resource policy** | Do the assurance level, freshness, and extra criteria match the action being executed? | Approving wire transfers using MFA completed that morning |

A digital signature protects data from unauthorized tampering **in transit**, not against the issuer having deployed a weaker MFA method than the application expects. Granting access therefore requires both **technical validation** and an **authentication assurance contract** with the IdP.

### 2.1. Identity, factors, and access permissions are three distinct conclusions

- **Subject**: who the IdP asserts was authenticated.
- **Authentication assurance**: which assurance requirement the evidence/ceremony satisfied.
- **Authorization**: what that account is permitted to do on RP resources.

Claims like `email`, `email_verified`, department name, or roles do not add an MFA factor. Conversely, completing strong MFA **never automatically grants administrative privileges**. The RP must map the identity to an account and evaluate permissions separately.

## 3. Reading OIDC Claims With Accurate Semantics

OIDC typically returns an **ID token** after a valid authentication flow. The token is an assertion directed at a **specific client**; do not substitute an ID token for an access token to call APIs.

An **illustrative example**, not a real signed JWT:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-4826",
  "aud": "finance-client",
  "exp": 1790003600,
  "iat": 1790000000,
  "auth_time": 1789999700,
  "amr": ["pwd", "otp"],
  "acr": "urn:example:assurance:password-totp",
  "nonce": "nonce-of-original-request"
}
```

`example.test` and `urn:example:assurance:password-totp` are **hypothetical**, not standard ACR codes recognized by every IdP or a real token usable in practice. Timestamps merely illustrate Unix timestamp formatting, not recommended token lifetimes.

| Claim | Primary Information | Proper Usage |
|---|---|---|
| `iss` | **Issuer** that minted the token | Exact match against registered IdP/tenant and trusted metadata |
| `sub` | Subject identifier scoped to the issuer | Bind accounts via durable identity, typically the `(iss, sub)` pair |
| `aud` | Intended **audience** for the token | Must include the proper client ID; reject tokens issued for another RP |
| `azp` (when applicable) | Authorized party in multi-audience contexts | Validate per OIDC rules and client design |
| `exp`, `iat` | Expiration and **token issuance** time | Check expiry and reasonable clock skew; `iat` is **not** when MFA ran |
| `nonce` (when used) | Binds token to the client's auth request | Match the initiated nonce to prevent replay/flow swapping |
| `auth_time` | Time the user **authenticated** per IdP | Compute authentication freshness for sensitive actions |
| `amr` | List of auth methods declared by IdP | Requires understanding vocabulary and IdP usage; do not over-infer |
| `acr` | Assurance context/class declared by IdP | Map only when the RP holds an **agreed, verified definition** |

**Two practical warnings:**

1. `amr`, `acr`, and `auth_time` **are not always emitted**. Several claims are conditional on the flow; the RP must check their presence when policy mandates them.
2. `amr` is typically a **set of methods**, proving neither ordering nor exact timestamps for each method. Seeing a label does not automatically prove every requirement of a multi-factor authenticator.

### 3.1. Distinguishing `acr` from `amr`

- **`amr` roughly answers:** *Which methods did the IdP declare were used?* For example, codes like `pwd`, `otp`, or vendor-supported values.
- **`acr` answers:** *Which assurance class/context does the IdP assert the authentication event achieved?* This may be a URI or policy-specific code.

One IdP might define an `acr` corresponding to **phishing-resistant MFA** and enforce those conditions before emitting assertions. Another IdP might use an identical or near-identical string while enforcing a weaker policy. Hence the RP **must never infer from string names**, and must instead verify definitions, configurations, enforcement policies, and trust relationships.

### 3.2. `auth_time` cannot be replaced with `iat`

Suppose an ID token issued at 15:00 has `iat` corresponding to 15:00, yet `auth_time` is 08:00 because the IdP reused an authenticated SSO session. If the task requires reauthentication within the **last 5 minutes**, a **newly issued** token can still **fail freshness**.

Refresh tokens or SSO cookies can issue fresh tokens **without creating a new MFA event**. The RP must enforce freshness based on `auth_time` or equivalent trusted proof, never refresh token issuance time.

## 4. Validating OIDC Tokens Before Consuming Claims

An RP must never inspect `acr`/`amr` and grant access simply because JSON looks plausible. **Protocol verification** must happen first.

### 4.1. Essential steps

1. **Bind the exact IdP to the initiated request:** identify allowed issuers rather than picking an issuer from a user-supplied claim. With multiple IdPs, prevent callback mix-ups.
2. **Protect the authorization flow:** validate `state`, redirect URI, and Authorization Code Flow bindings; use **PKCE** per design and current security guidance.
3. **Verify the ID token:** signature/allowed algorithm using the issuer's trusted keys, `iss`, `aud`, `azp` when applicable, `exp`, `iat`, `nonce` when used, subject, and relevant specification rules.
4. **Link the exact account:** use durable identifiers—usually `iss` + `sub`—alongside tenant/account-linking policies. Never auto-merge accounts solely by `email`.
5. **Only afterward interpret assurance:** evaluate `acr`, `amr`, and `auth_time` per the IdP/RP contract and each resource's requirements.
6. **Decide session/permissions:** if qualified, establish an appropriate session; if insufficient, trigger step-up or deny—never fill in optimistic defaults.

If the RP uses an **access token** to call an API, the resource server must validate that token per its own format and contract (e.g., JWT signature or opaque introspection), plus issuer, audience, expiry, scope, and permissions. **Do not apply ID token validation rules to accept arbitrary access tokens**, nor use ID tokens as API credentials.

### 4.2. Unverifiable results must fail safely

Invalid signatures, unknown issuers, wrong audiences, mismatched nonces, expired tokens, or mismatched callbacks are **assertion validation failures**. Do not bother checking whether `acr` is high or low: **grant no session or access from that token**.

When only the **assurance level** falls short on an otherwise valid assertion, the RP may permit **low-sensitivity tasks** per policy while blocking actions needing strong MFA. Do not conflate “missing ACR” with “forged token”—yet **never treat missing ACR as high AAL**.

## 5. Mapping Assurance Levels: Contracts Over String Matching

An application may define three access tiers:

- **Read basic info:** accepts any valid authenticated session per policy.
- **View sensitive data:** requires recognized MFA that is sufficiently fresh.
- **Admin or critical approvals:** requires a **phishing-resistant** method and tighter freshness.

To decide cleanly, the RP needs a **governed mapping table** translating IdP outputs into internal assurance attributes. The example below illustrates design structure only; all URIs are **hypothetical**.

| Verified Issuer / Condition | IdP ACR (Hypothetical) | Agreed Meaning | Permitted Internal Level |
|---|---|---|---|
| `https://id.example.test` + policy v3 | `urn:example:acr:pwd` | Password only | `BASE_AUTH` |
| Same IdP + policy v3 | `urn:example:acr:pwd-totp` | Password + TOTP, not phishing-resistant | `MFA_NON_PR` |
| Same IdP + policy v3 | `urn:example:acr:fido2-uv` | WebAuthn/FIDO2 with verified UV, phishing-resistant policy | `MFA_PR` |
| Same IdP, missing/unrecognized ACR | Any unknown value | No agreed semantics | `UNVERIFIED_ASSURANCE` |
| Different IdP, no contract | `urn:example:acr:fido2-uv` | Cannot borrow the first issuer's mapping | `UNVERIFIED_ASSURANCE` |

Here `PR` stands for **phishing-resistant**; the table **does not** dictate that those ACRs automatically satisfy NIST AAL2/AAL3 or equivalents. Mapping to a formal standard tier requires verifying **all requirements of that tier**, not just a method name.

### 5.1. What information must a mapping table contain?

Each mapping row needs at minimum:

- Permitted **issuer and tenant/trust domain**; never apply one global mapping to all IdPs.
- **Claim value and policy version** (or equivalent contract) governing issuance.
- **Method definition** and mandatory controls: factor count, authenticator characteristics, phishing resistance, user verification, fallback risks.
- **Internal level and freshness requirements** the RP allows from that claim.
- **Owner**, review date, change triggers, and behavior if IdP settings drift.

Specifically, when an IdP allows **fallback** from a strong method to SMS or email, it must never emit the same “phishing-resistant” ACR merely because both paths show an “MFA completed” screen. The IdP must ensure **ACR reflects the actual method used**, or the RP must downgrade its conclusion.

### 5.2. Do not “upgrade” merely from two claims

For instance, `amr: ["pwd", "otp"]` paired with an unclear `acr` **must not be promoted** to `MFA_PR`. OTPs can be relayed via phishing. Conversely, omitting `amr` **does not negate** a well-defined, enforced, verified contractual ACR—though if RP policy **requires both**, verify both.

**Rule:** Conclude only those properties that the **trusted source committed to and the receiver can adequately verify**. Any guess from label strings or “this service usually uses passkeys” is an invalid basis for unlocking sensitive permissions.

## 6. Distinguishing AAL, IAL, FAL, and Phishing Resistance

When organizations apply **NIST Digital Identity Guidelines**, they must separate assurance dimensions instead of compressing everything into “level 2”:

| Dimension | What Is Evaluated | Example Question |
|---|---|---|
| **IAL — Identity Assurance Level** | Assurance of the **initial identity proofing** process | How strongly is the account bound to a real-world identity? |
| **AAL — Authentication Assurance Level** | Assurance of the **user authentication mechanism** | Do the authenticator and ceremony meet the target AAL requirements? |
| **FAL — Federation Assurance Level** | Assurance when **conveying and consuming assertions** across parties | How do IdP and RP protect and bind assertions and federation links? |

A token whose `acr` says “AAL2” **does not prove** identity proofing met IAL2, nor that federation met FAL2. Likewise, strong MFA at the IdP cannot offset an RP accepting wrong-audience tokens. Levels must be evaluated against the **applicable standard edition**, technical properties, and trust contract.

### 6.1. MFA and phishing resistance are separate properties to verify

**Password + TOTP** may qualify as MFA under a given policy, yet TOTP codes can be phished and replayed immediately to the real site. Properly implemented **WebAuthn/FIDO2** can provide phishing resistance via assertions bound to RP ID/origin; satisfying a specific assurance tier still depends on user verification, authenticator properties, and other controls.

Therefore, instead of storing just `mfa=true`, an internal policy model can separate:

```text
authenticated_subject = verified
assurance_class      = BASE_AUTH | MFA_NON_PR | MFA_PR | UNKNOWN
auth_time            = actual IdP authentication timestamp
issuer_context       = IdP / tenant / mapping policy version
session_risk         = signals used separately for access decisions
```

These names are an **illustrative policy model**, not standard OIDC/SAML claims. In particular, `MFA_PR` here **is not AAL3 certification**. If a specific AAL is required, the mapping table must tie back to full standard criteria, compliance evidence, and scope.

### 6.2. Do not lose assurance across multi-hop chains

An architecture might follow **Upstream IdP → Identity Broker → RP**. The RP sees only the broker's assertion, not the upstream IdP's MFA ceremony directly. The broker may normalize an internal ACR, yet it may assert only the tier it **can guarantee from verified upstream results and trust contracts**.

If the broker receives neither method nor authentication timestamp from upstream, it must not invent `acr=strong-mfa` merely because the customer pays for an enterprise tier. You need rules for propagating assurance or dropping to unverified status, plus clear ownership for monitoring upstream configuration drift.

## 7. SAML: Checking AuthnContext and AuthnInstant

Federated systems do not rely solely on OIDC. With **SAML 2.0**, the IdP can issue assertions containing **AuthnStatement**, **AuthnContext**, authentication timestamps, and session references.

**Illustrative snippet**, not a complete SAML response or validly signed assertion:

```xml
<saml:AuthnStatement
    AuthnInstant="2026-12-01T03:00:00Z"
    SessionIndex="session-reference-123">
  <saml:AuthnContext>
    <saml:AuthnContextClassRef>
      urn:example:authn:password-totp
    </saml:AuthnContextClassRef>
  </saml:AuthnContext>
</saml:AuthnStatement>
```

`urn:example:authn:password-totp` is an **illustrative string**, meaningful only when agreed upon and enforced by IdP and SP. It is **not** automatically equivalent to a standard AAL. `SessionIndex` is a SAML session reference usable for Single Logout; it is neither a bearer token nor a second MFA factor.

### 7.1. Validate the full assertion before using AuthnContext

The SP must validate SAML response/assertion conditions applicable to its flow, such as:

1. **Issuer and signature trust:** configured IdP; verify signature with trusted keys/certificates, signature placement, and signed element scope per profile/deployment.
2. **Recipient and request binding:** `AudienceRestriction`, `Recipient`, `Destination`, `InResponseTo` where applicable, matching SP entity ID and endpoints.
3. **Validity window and replay:** `NotBefore`, `NotOnOrAfter`, `SubjectConfirmationData`, and detection of previously consumed assertions.
4. **User identity:** subject/NameID bound to the exact account and tenant; never use email or unconstrained NameID as a cross-IdP unique key without linking policy.
5. **Authentication context:** only then read `AuthnInstant` and `AuthnContextClassRef` and apply agreed assurance mappings.

**An SP must never grant sensitive access solely because XML contains an impressive-looking `AuthnContextClassRef`.** If the signature covers another node, the assertion was not verified, or it came from an unauthorized IdP, the assurance conclusion is untrustworthy.

### 7.2. Requesting stronger authentication in SAML

An SP can send an `AuthnRequest` with **`RequestedAuthnContext`** to indicate a desired authentication class, or use **`ForceAuthn`** to request reauthentication when supported by the IdP. Yet a **request** is not **proof of outcome**.

The SP must still inspect the returned assertion: source, `AuthnInstant`, actual `AuthnContext`, and action policy. When the IdP cannot meet the requested tier, the SP must deny the corresponding action or switch to an **approved** authentication path—never assume step-up occurred.

### 7.3. Do not mechanically project OIDC semantics onto SAML

| OIDC | Closest SAML Counterpart | Differences to Remember |
|---|---|---|
| `iss` | `Issuer` | Same issuing-authority role, different assertion syntax and validation rules |
| `sub` | Subject/`NameID` | No guaranteed stability or scoping without an explicit contract |
| `auth_time` | `AuthnInstant` | Both relate to authentication timing; interpret per protocol/context |
| `acr` | `AuthnContextClassRef` | Operate via **agreed mappings**, never naive string matching |
| Some `amr` | Extra info via profile/attributes | No mandatory one-to-one mapping for every method list |
| `sid` in some logout flows | `SessionIndex` | Session reference, not an assurance indicator |

## 8. Designing an RP Policy Engine: Verify First, Then Map

Suppose an application enforces these rules:

- Read general pages: accepts `BASE_AUTH` or higher.
- View sensitive HR records: requires `MFA_NON_PR` or higher assurance **recognized by policy**, within the last 30 minutes.
- Approve payments: requires `MFA_PR`, authentication within the last 5 minutes, and payment-approval permissions.

The 30-minute and 5-minute windows are **illustrative values only**, not fixed mandates from NIST or OIDC.

### 8.1. Platform-agnostic pseudocode

```text
EVALUATE_FEDERATED_LOGIN(assertion, requested_action, auth_request):
    verified = VALIDATE_PROTOCOL_AND_ASSERTION(assertion, auth_request)
    if verified.failed:
        return DENY("invalid assertion")

    principal = RESOLVE_SUBJECT(verified.issuer, verified.subject, tenant)
    if principal.not_allowed:
        return DENY("unauthorized account/tenant")

    policy = RESOURCE_POLICY(requested_action)
    mapping = TRUSTED_MAPPING(
        issuer=verified.issuer,
        tenant=verified.tenant,
        assurance_claim=verified.acr_or_authn_context,
        contract_version=ACTIVE_TRUST_CONTRACT
    )

    if mapping.unknown:
        if policy.requires_strong_assurance:
            return STEP_UP_OR_DENY("cannot prove assurance level")
        return ALLOW_ONLY_IF_BASE_AUTH_POLICY_IS_SATISFIED()

    if policy.requires_method_evidence:
        CHECK_METHOD_CLAIMS_WHEN_PRESENT_AND_REQUIRED(verified, mapping)

    if mapping.assurance < policy.required_assurance:
        return STEP_UP_OR_DENY("insufficient assurance")

    if policy.requires_fresh_authentication:
        if verified.auth_time_missing_or_untrusted:
            return STEP_UP_OR_DENY("missing trusted authentication timestamp")
        if VERIFIED_AUTH_AGE(verified.auth_time) > policy.max_auth_age:
            return STEP_UP_OR_DENY("authentication too stale")

    if principal.lacks_permission_for(requested_action):
        return DENY("insufficient permissions despite MFA")

    return ALLOW_WITH_SCOPED_SESSION_AND_AUDIT()
```

In the pseudocode, comparing assurance with `<` is merely a **relation defined by internal policy**. In reality, assurance classes may carry **multiple attributes that do not collapse into a single linear scale**. For example, a phishing-resistant method lacking corporate device management compliance is not automatically equivalent to every other strong policy.

### 8.2. Four outcome states worth separating

| Outcome | When Used | Behavior |
|---|---|---|
| **INVALID_ASSERTION** | Invalid signature, issuer, audience, request binding, or expiry | **Deny**; trust zero claims |
| **VALID_BUT_INSUFFICIENT** | Assertion valid, but assurance/freshness below requirement | Allow low scope only if policy permits; require step-up for sensitive tasks |
| **UNKNOWN_ASSURANCE** | `acr`/`AuthnContext` missing, unfamiliar, or unmapped | Never promote; prompt IdP/reauth or deny assurance-gated rights |
| **VALID_AND_SUFFICIENT** | Source, semantics, freshness, and permissions all pass | Grant session/rights **strictly scoped** to the action |

**Never trust unprotected client claims:** a JSON request body containing `"mfa": true`, `"level": 3`, or `"auth_time": "now"` never substitutes for a server-verified assertion.

## 9. Step-Up via IdP: Requests, Outcomes, and Limits

When an RP needs a stronger tier, it can request **reauthentication** or **step-up** (elevating assurance). This means more than merely bouncing back to the IdP page.

### 9.1. OIDC example

Suppose an RP session holds `MFA_NON_PR` from password + TOTP. The user wants to add an admin key, requiring sufficiently fresh `MFA_PR`.

1. RP initiates a **new authentication transaction** and safely saves correlation state.
2. RP sends a request to the IdP with appropriate parameters such as `max_age` and contractual **`acr_values`**; `prompt=login` or other requirements may be included when needed and supported by the IdP.
3. IdP selects a compliant method and authenticates per policy, rather than reusing an SSO cookie if policy demands a fresh step.
4. RP verifies the **complete OIDC response**, including `state`, code/PKCE, ID token, and `nonce` where applicable; then checks **actual received ACR** and `auth_time`.
5. Only when assurance, freshness, and permissions pass does the RP allow the action; if the IdP returns a lower tier, lacks evidence, or errors out, **do not grant access**.

For example, `max_age=0` tells the IdP to perform reauthentication per OIDC; however, it **does not guarantee phishing-resistant MFA**. You must evaluate the **achieved ACR** and IdP commitment. `acr_values` expresses requested/preferred values by agreement; it is not a certificate of final achievement.

### 9.2. Requesting step-up does not refresh every assurance tier

An IdP might report a reauthentication timestamp without proving **the new method met RP policy**. Conversely, an IdP might log a strong step-up event while `auth_time`/claims do not make clear to the RP **when that strong level was actually achieved**. If policy requires both an assurance level **and** freshness of that exact level, the RP needs a **clear claim contract** or verified supplementary authentication, never guessing from two timestamps alone.

If the IdP cannot express the needed properties, the RP must pick a **better standardized integration, a directly supported method, or deny the operation**—never let users “confirm MFA” via a UI checkbox.

### 9.3. Preventing infinite login redirect loops

If the RP demands `MFA_PR` while the IdP repeatedly returns `MFA_NON_PR`, the application must not redirect endlessly. Cap retry attempts, display a safe generic explanation, point users to enroll a stronger authenticator or contact support, and log a **policy mismatch** for operations follow-up.

## 10. Mapping Across Multiple IdPs, Brokers, or Tenants

Every federated system risks **trust-scope confusion** when receiving identical claim strings from different providers.

### 10.1. Issuer and tenant belong in the policy key

Suppose:

- IdP A defines `acr=corp-strong` to require WebAuthn with UV.
- IdP B also uses `acr=corp-strong` for password + SMS.

The RP **must never share one mapping row** merely because the string matches. Bind mappings to **issuer, tenant/trust domain, policy version, and contract**. If the RP accepts multiple IdPs, link user identities carefully: two ID tokens sharing an email address need not represent the same subject.

### 10.2. Brokers must never “invent” stronger ACRs than upstream

When a broker consumes an upstream IdP result and mints assertions for the RP, verify:

- Did the broker validate the upstream token/assertion against the **exact issuer and audience**?
- Does the broker know the meaning of the upstream ACR/AuthnContext, or did it only see `mfa=true`?
- Was an **actual step-up** executed, or were claims merely relabeled?
- Does the mapping restrict weak fallbacks and upstream config changes?
- Does the RP trust the **broker's** issuer and mappings, rather than assuming it receives raw upstream IdP tokens directly?

A multi-hop federation chain is only as strong as the **commitments actually verified end-to-end**. A grand-sounding ACR at the final hop cannot rescue a broker that trusted the wrong upstream issuer or silently downgraded methods.

### 10.3. IdP configuration changes must trigger mapping reviews

Changes such as enabling SMS fallbacks, allowing email recovery, altering UV requirements, enabling credential syncing, shifting default auth tiers, or swapping primary IdPs can alter **the real-world meaning of an ACR**. Organizations should:

1. Assign an explicit owner per mapping.
2. Retest whenever configs, authenticators, or IdPs change.
3. Version mappings with effective dates and rules for handling existing sessions.
4. Monitor live assertions to spot unfamiliar, missing, or unexpected claims.

Never treat “the issuer URL hasn't changed” as proof that the IdP's MFA policy stayed constant.

## 11. Four Practical Scenarios

### Scenario A — MFA succeeded, yet not phishing-resistant

**Context:** An employee opens a reports page via SSO. The IdP returns `amr=["pwd","otp"]`, `acr=urn:example:acr:pwd-totp`; the RP needs MFA to view reports, yet **requires phishing-resistant MFA** to grant admin privileges.

**Decision:** If the mapping is trusted, allow report viewing when other checks pass. **Deny** admin privilege assignment because TOTP can be relayed via phishing. Require step-up using a method satisfying `MFA_PR`.

### Scenario B — Valid IdP, wrong audience

**Context:** The HR app receives a validly signed ID token from the corporate IdP, yet `aud` is the Finance app's client ID.

**Decision:** **Reject the token** without even reading `acr`. Assertions may only be consumed by the intended recipient authorized by the IdP. Never let users edit client IDs in UI settings to “make the token work”.

### Scenario C — Fresh token, stale authentication

**Context:** A user authenticates with a passkey at 08:00. At 16:00, the IdP mints a new ID token from the SSO session with a fresh `iat`, while `auth_time` remains 08:00. A wire transfer requires reauthentication within the last 5 minutes.

**Decision:** Method strength may suffice, yet **freshness fails**. RP requires reauthentication/step-up and verifies the real result before approval—never substituting `iat` for `auth_time`.

### Scenario D — SAML carries an unfamiliar AuthnContext

**Context:** The SP receives a validly signed SAML assertion with `AuthnContextClassRef=urn:partner:login:v4`, yet no contract defines that value.

**Decision:** **Never auto-map** to AAL2 or `MFA_PR`. The SP may permit low-sensitivity functions if policy accepts basic federated auth; functions demanding strong MFA must stay blocked until a verified mapping or approved step-up path exists.

## 12. Negative Test Matrix and Expected Results

Testing should use **mock/test IdPs and accounts or authorized environments**, never forging real users' tokens. Configure safe mock assertions and test the RP's policy engine.

| Test Case | Simulated Input | Expected Result |
|---|---|---|
| 1. Untrusted issuer | Validly signed token from unregistered IdP | **INVALID_ASSERTION**, reject |
| 2. Wrong audience | ID token issued for another RP | Reject without evaluating assurance |
| 3. Expired token | `exp` in the past | Reject |
| 4. Nonce/state mismatch | Callback from a different transaction | Reject; do not attach to current session |
| 5. Unfamiliar ACR | Unmapped `acr` from a trusted issuer | **UNKNOWN_ASSURANCE**, deny strong-MFA privileges |
| 6. Missing `auth_time` | Policy requires freshness, claim omitted | Reauth/step-up or deny operation |
| 7. Fresh token, old auth | Recent `iat`, stale `auth_time` | Block action needing recent authentication |
| 8. Weak MFA | `acr` mapped to password + TOTP | Allow only matching policy; never promote to phishing-resistant |
| 9. Same ACR, different issuer | IdP B uses IdP A's label | Do not apply IdP A's mapping |
| 10. Unknown SAML AuthnContext | Valid SAML assertion with unrecognized class | Do not assume high tier |
| 11. Claims conflict with IdP policy | Strong ACR paired with anomalous method/recovery signal | Block sensitive actions; investigate semantics/mapping |
| 12. IdP refuses step-up | Response stays at lower tier | Deny sensitive privilege; no infinite redirect |
| 13. ACR config drift | Weak fallback enabled while ACR stays identical | Flag discrepancy; suspend strong mapping until clarified |
| 14. Subject from different tenant | Identical email, distinct `iss/sub` | Never merge identity or privileges |

**Note on Case 11:** Conflicts are meaningful only once claim semantics and scope are precisely understood; an `amr` omitting a step is not always fraud. For sensitive functions, **withhold high privileges whenever evidence appears inconsistent**, then clarify with the IdP instead of patching claims yourself.

## 13. Operations and Monitoring: Will Today's Valid Claim Still Be Trustworthy Tomorrow?

Federated MFA integration is not a one-time JWT signature check at launch. IdPs change policies, apps add sensitive resources, or federations insert brokers/tenants. All of these affect **the meaning of assurance**.

### 13.1. Changes requiring re-evaluation

- IdP changes MFA rules—especially adding **fallback methods** or “trusted device” bypasses.
- Updates to IdP lists, tenant names, client IDs, RP IDs, admin policies, or federated account scopes.
- Changes in how `amr`, `acr`, `auth_time`, `AuthnContextClassRef`, or fallback defaults are emitted.
- Rotated signing keys/certs, discovery metadata, SAML/OIDC endpoints, and replay policies.
- Adding an identity broker or altering trust with an upstream IdP.
- Tightening RP policy from “any MFA” to “phishing-resistant MFA within a short freshness window”.

Upon detecting unapproved drift, prioritize **halting privileges requiring unverified assurance**; low-sensitivity features may stay open if baseline authentication remains valid and permitted by policy.

### 13.2. Sufficient auditing without logging bearer tokens

Every authorization decision needs an audit trail:

| Should Log | Should Never Log |
|---|---|
| Event ID, non-sensitive request correlation ID, timestamp | Raw ID tokens, access tokens, refresh tokens |
| Recognized issuer/trust domain, client ID/audience | Session cookies, authorization codes, private keys |
| Subject via internal or protected identifier | Passwords, OTP seeds, recently entered OTP codes |
| Mapped internal ACR and mapping version | Full SAML/XML assertions containing private attributes |
| Check outcome: `INVALID_ASSERTION`, `UNKNOWN_ASSURANCE`, `STEP_UP_REQUIRED`, `ALLOW` | Unnecessary sensitive claims like full personal profiles |
| Verified auth_time as needed, action policy, decision reason | Token material sufficient for anyone to replay authentication |

Logs should support **correlating** IdP auth events, RP-accepted assertions, and RP authorization outcomes. Never dump raw bearer credentials just to “debug easily”.

### 13.3. When claims suddenly shift

If an app observes unfamiliar ACRs spiking or every SSO login returning `acr=strong` right after the IdP enables SMS fallbacks:

1. Verify results using an **authorized test login** against current IdP policy.
2. Compare against trust contracts/mapping versions; never alter signed values arbitrarily.
3. Pause granting sensitive privileges under the suspect mapping.
4. Coordinate with IdP owners to confirm real methods, auth timestamps, and claim logic.
5. Retest thoroughly before restoring privileges tied to that assurance tier.

This is an **integration semantics and governance issue**, not necessarily forged signatures by an attacker.

## 14. Exercises with Answers

### Exercise 1 — `mfa` claim and sensitive transactions

**Prompt:** A valid OIDC token has `amr=["pwd","otp"]`. The RP requires phishing-resistant MFA to approve a payment order.

**Answer:** Insufficient. Password + OTP may satisfy one MFA tier but is **not phishing-resistant by default**. Check the trusted mapping and require step-up to a compliant method if unmet.

### Exercise 2 — Identical ACR value across two IdPs

**Prompt:** IdP A and B both emit `acr=urn:example:acr:strong`, yet A mandates WebAuthn with UV while B permits SMS.

**Answer:** Never share a mapping based solely on name. Map by **issuer, tenant, policy version, and enforcement commitments**; grant high tier only when both source and substance comply.

### Exercise 3 — Fresh ID token, old MFA event

**Prompt:** `iat` corresponds to 14:00, `auth_time` to 08:00. RP requires authentication within the last 5 minutes.

**Answer:** Fails freshness despite newly issued token. Demand reauthentication, verifying the **new resulting `auth_time`** and actual assurance before granting access.

### Exercise 4 — Signed SAML assertion meant for a different SP

**Prompt:** The HR SP receives an assertion from a trusted IdP with a strong `AuthnContextClassRef`, yet `AudienceRestriction` names the Finance system.

**Answer:** Reject due to **wrong audience**. Never consult AuthnContext when an assertion is invalid for this SP.

### Exercise 5 — An IdP omits `acr`

**Prompt:** OIDC token is valid for signature, subject, and audience; `acr` is absent. RP has an internal news page and an admin role-granting feature.

**Answer:** May allow news reading if **baseline auth policy** permits; never grant admin privileges. Require step-up, update the integration, or obtain trusted assurance evidence.

### Exercise 6 — Step-up is just a redirect

**Prompt:** RP requests a high tier and redirects to the IdP. IdP reuses its SSO cookie and returns the old ACR; RP grants access because “the user came back from the IdP”.

**Answer:** Wrong. **Requesting step-up is not the outcome of step-up.** The RP must verify actual claims/assurance and freshness, denying if below policy.

### Exercise 7 — Broker relabels assurance

**Prompt:** A broker receives `mfa=true` from an upstream IdP and emits `acr=phishing-resistant` to the RP without knowing the upstream method.

**Answer:** No basis for promotion. The broker needs an explicit upstream contract and evidence, or must perform strong auth at its own layer per policy; otherwise it must emit **unverified** status.

### Exercise 8 — Duplicate email across two tenants

**Prompt:** A user holds the same email address in two tenants. The RP merges both assertions onto one admin account.

**Answer:** Insecure. Bind accounts by **issuer, subject, tenant, and account governance policy**, never relying solely on email.

## 15. Integration Design and Review Checklist

- [ ] RP maintains an approved list of **issuers/trust domains/tenants** and trusted metadata.
- [ ] Verifies **signature, algorithm, audience, issuer, expiration, and request binding** per protocol before parsing claims.
- [ ] OIDC client validates `state`, redirect URI, PKCE, `nonce`, and `azp` where applicable.
- [ ] SAML SP validates signature, AudienceRestriction, Recipient/Destination, `InResponseTo`, and replay protection per profile.
- [ ] Never uses **ID tokens as access tokens**, nor trusts JWTs merely for looking well-formed.
- [ ] Subject mapping accounts for **issuer and tenant**; never auto-merges solely on `email`.
- [ ] `acr`, `amr`, and `AuthnContext` have **semantic contracts and mapping owners**.
- [ ] Separated **MFA tier**, **phishing resistance**, **freshness**, and **action authorization**.
- [ ] Never tags AAL/IAL/FAL levels from an unverified claim alone.
- [ ] When policy requires it, trusted **`auth_time`/`AuthnInstant`** is checked; `iat` never substitutes.
- [ ] Missing/unfamiliar/conflicting claims never get promoted; handled via step-up or safe denial.
- [ ] RP verifies step-up **outcomes**, not merely having requested or redirected to the IdP.
- [ ] Mappings are **isolated by issuer/tenant/policy version**, never shared across all IdPs.
- [ ] Tested weak fallbacks, IdP config changes, new issuers, multi-hop brokers, and multi-tenancy.
- [ ] Authorization rules differ between routine and privileged actions, with corresponding audits.
- [ ] Assurance discrepancies are monitored without storing raw sensitive tokens/assertions.

## 16. References and Conclusion

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token validation, `acr`, `amr`, `auth_time`, `max_age`, and authentication requests.
- [RFC 8176 — Authentication Method Reference Values](https://www.rfc-editor.org/rfc/rfc8176): reference `amr` claim values; distinguish vocabulary codes from assurance levels.
- [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700): authorization flow, token, client, and boundary security checks.
- [OASIS — SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf): assertions, conditions, AuthnStatement, and AuthnContext.
- [OASIS — SAML 2.0 Technical Overview](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html): federated identity, SP/IdP, and authentication messages.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticators, authentication assurance levels, and reauthentication.
- [NIST SP 800-63C — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): federation relationships, federation assurance, and assertion controls.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication, step-up, and related security controls.
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): protections for OAuth/OIDC flows.

Standards, claim vocabularies, and IdP policies evolve across versions. In real implementations, always check the **documentation for the versions in use** and approved IdP/RP contracts; ACR URIs in the examples above are purely illustrative.

**Conclusion:** When receiving MFA results from a federated system, the RP must **verify the assertion's exact source and intended recipient**, then **interpret claims under a trust contract**, and finally **evaluate assurance level, phishing resistance, freshness, and action permissions**. Neither a valid signature nor an `"mfa"` label suffices to authorize sensitive operations. Per-issuer/policy mapping, verifying step-up outcomes, and failing safely when evidence is missing are what make federated MFA genuinely trustworthy.
