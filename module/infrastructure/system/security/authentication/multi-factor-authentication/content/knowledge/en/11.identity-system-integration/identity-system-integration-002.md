# Passing and Verifying Authentication Context via OIDC and SAML

## 1. The Problem: Successful SSO Does Not Mean Required MFA Was Met

An administrative application requires users to perform **phishing-resistant multi-factor authentication (MFA)** before modifying access permissions. The application uses a centralized identity system for Single Sign-On (*SSO*).

Two users both receive a “login successful” response from the identity provider:

- User A authenticates with a passkey that enforces user verification and service binding.
- User B uses a password and a TOTP code that can be phished in real time.

If the application only checks “is there a valid token?” and allows both to perform administrative actions, the **phishing-resistant** requirement has not been enforced on the application side. Conversely, if the application inspects the **actual authentication context** and rejects evidence that fails policy, the system can support multiple login methods while still enforcing access control accurately.

**OIDC (OpenID Connect)** and **SAML 2.0** provide mechanisms to convey *when* and *under what context* a user was authenticated. However, they **do not automatically certify** every token or assertion as strong MFA. The receiving party must verify that information under a **trust contract** with the issuer.

This lesson belongs to the **Identity System Integration** chapter of general multi-factor authentication (MFA) security knowledge, independent of operating system, programming language, or any specific identity provider.

**Learning objectives:**

1. Distinguish between IdP, RP/SP, authentication evidence, tokens, assertions, and authentication context.
2. Explain the OIDC claims `acr`, `amr`, and `auth_time`, as well as how to request and validate them.
3. Understand SAML `AuthnStatement`, `AuthnContextClassRef`, `RequestedAuthnContext`, `AuthnInstant`, and `ForceAuthn`.
4. Build rules mapping authentication context to MFA policy, **AAL**, phishing resistance, and reauthentication windows.
5. Distinguish **token/assertion validity** checks from **actual assurance level** checks.
6. Identify risks of assurance downgrade, misinterpreting claims, reusing stale SSO sessions, and identity linking flaws.
7. Build a context testing matrix and safe error-handling procedures.

> **Core principle:** a validly signed **ID Token** or **SAML Assertion** confirms that a trusted issuer made certain statements. The application must verify the exact statements required for the requested **resource and operation**, not merely verify the signature.

## 2. Who Issues, Who Trusts, and Who Decides Access?

| Role | OIDC | SAML 2.0 | Responsibility |
| --- | --- | --- | --- |
| **User (end user)** | End user | Subject | Performs authentication as requested. |
| **Identity provider** | OpenID Provider (OP) | Identity Provider (IdP) | Authenticates the user and issues identity/context results. |
| **Relying application** | Relying Party (RP) / OIDC Client | Service Provider (SP) | Verifies tokens/assertions and enforces access policy. |
| **Resource-serving component** | API/resource server (when using OAuth) | SP or backend service | Verifies permissions, tokens/sessions, and assurance requirements. |
| **Authenticator** | TOTP, passkey, FIDO2 key, PKI card, etc. | Similar | Provides authentication evidence at the IdP/OP via the actual mechanism. |

Conceptual flow:

```mermaid
sequenceDiagram
    participant U as User
    participant RP as Application RP / SP
    participant IdP as OP / IdP
    U->>RP: Request action requiring strong authentication
    RP->>IdP: Request desired authentication context / level
    IdP->>U: Perform or reuse authentication per policy
    U-->>IdP: Supply requested evidence
    IdP-->>RP: Signed result, with context if provided
    RP->>RP: Verify signature, session, identity, timestamp, and context
    alt Fully meets policy
        RP-->>U: Grant permission for the corresponding operation
    else Missing or insufficient
        RP-->>U: Deny / require step-up authentication
    end
```

Two checks must never be collapsed into one:

- **Token/assertion validity:** correct issuer, signature, audience, expiration, request binding, and replay protection.
- **Authentication assurance authorization:** do the actual context and assurance level satisfy the **current action**?

A valid token indicating **password-only login** can still be **insufficient** to rotate administrative access keys.

## 3. What Is Authentication Context?

**Authentication context** describes the conditions or process class that the identity provider used to authenticate the user. It may relate to the method, factors, strength, device, timestamp, and satisfied policy profile.

Do not confuse these concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Authentication method** | Which mechanism was used? | Password, OTP, WebAuthn, PKI smart card. |
| **Authentication context/class** | An **assurance class** declared by the IdP/OP by convention. | “Satisfied the organization's phishing-resistant policy”. |
| **Authentication time** | When the user actually authenticated. | 2 minutes ago, not when a new token was issued. |
| **Authenticator assurance** | Technical properties of the authenticator and verification process. | Single vs. multi-factor, user verification requirement, key protection. |
| **Session assurance** | Evidence recognized for the current session. | A low-level session requiring step-up before a sensitive action. |
| **Authorization** | What actions is the user allowed to perform? | Allowed to view profiles, not allowed to change admin roles. |

**AAL** is the Authentication Assurance Level concept in NIST SP 800-63B. It is not synonymous with a method name like `otp` or `mfa`. Furthermore, a resource may require **both an AAL level and phishing-resistance properties, device conditions, and session freshness**.

### 3.1. A contract between the IdP and the application is mandatory

A claim or URN named “high assurance” only has meaning when the RP knows:

1. **Who** issued it and whether they are trusted for that type of assertion?
2. Does the value have an **exact definition**?
3. What evidence/devices does the provider actually check before returning that value?
4. Does the value apply to the **current authentication event**, rather than merely having been enrolled or verified earlier?
5. How should the application behave when the value is missing, unrecognized, or insufficient?

For example, an organization might agree that `urn:example:auth:phishing-resistant` is only issued by the IdP when login is proven via a verifier-bound cryptographic method with user verification per policy. This URN string is **only a self-defined example**, not a universal standard that all IdPs interpret identically.

## 4. OIDC: The Three Claims `acr`, `amr`, and `auth_time`

In OIDC, the OP can include authentication information in the **ID Token**. Three claims are especially important:

| Claim | Type | Meaning | Common Mistake |
| --- | --- | --- | --- |
| `acr` | String | Name of the **authentication context class** the OP claims was satisfied. | Assuming every `acr` value implies standard AAL or phishing resistance. |
| `amr` | Array of strings | **Authentication methods references** the OP declares were used. | Seeing `"mfa"` and inferring authenticator type, phishing resistance, or AAL3. |
| `auth_time` | Unix timestamp integer (seconds) | Time of the last user authentication per OIDC semantics. | Using the token's `iat` instead of when the user actually authenticated. |

**Illustrative ID Token payload example**, not for production use:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-84",
  "aud": "portal-client",
  "exp": 1900000300,
  "iat": 1900000000,
  "auth_time": 1899999940,
  "acr": "urn:example:auth:phishing-resistant",
  "amr": ["hwk", "pin"]
}
```

Explanation:

- `iss`, `sub`, `aud`, `exp`, `iat` are essential claims for validating the ID Token and subject.
- `auth_time` is 60 seconds earlier than `iat` in the example: a newly issued token **does not mean** the user just authenticated.
- `acr` is a **contractual claim from the OP**; the RP must understand its meaning and trust the issuance policy.
- `amr` helps describe methods; values such as `hwk` or `pin` have meaning via applicable profiles/registries, but **you must not add strings together to conclude an AAL level was met**.

**Note:** `acr` and `amr` are optional claims in OIDC Core depending on supported context; `auth_time` is required in certain cases, such as when `max_age` is requested. When a policy-required claim is missing, the application must **require additional authentication or deny access**; never fill in “MFA succeeded” by default.

### 4.1. `acr` – context class, not an automatic certificate

For example, an OP declares:

- `urn:example:auth:password`: password only.
- `urn:example:auth:mfa-otp`: password + OTP under internal policy.
- `urn:example:auth:phishing-resistant`: phishing-resistant cryptographic method under internal policy.

These are **illustrative values**. An RP cannot infer assurance from the literal substring “phishing-resistant” if the IdP lacks corresponding source checks and auditing policies.

Two OPs can define values differently. When using multiple IdPs, the application must **map accurately per issuer and federation agreement**, rather than merging all similar-looking `acr` values into one tier.

### 4.2. `amr` – methods used, not complete assurance

OIDC can include an `amr` array such as `["pwd", "otp"]` or `["hwk", "pin"]` when supported by the OP. These values are only **method indicators** issued by the OP.

- `pwd` represents password authentication, without confirming password quality or phishing resistance.
- `otp` indicates an OTP form, without confirming whether it is TOTP, SMS, or website-bound.
- `mfa` indicates multi-factor according to the OP's representation, but is not itself proof of **phishing resistance**.
- `hwk` or `pin` alone do not prove **what level of hardware protection the key has**, when the PIN was applied, or whether the verifier received proper user verification signals.

The registry and examples in **RFC 8176** help standardize `amr` names, yet **semantic contracts and OP configuration** still must be verified per deployment.

### 4.3. `auth_time` – avoid confusing a new token with a new login

An SSO session can last for hours. The OP may issue a new ID Token **without requiring the user to re-enter authentication factors**. In that case, the token's `iat` changes, while `auth_time` may still reflect the earlier authentication.

If an operation requires authentication within 5 minutes:

\[
t_{\mathrm{now}}-\mathrm{auth\_time}\leq 300\ \mathrm{seconds}
\]

The RP should compare `auth_time` against trusted time with a reasonable clock skew policy, and never use `iat` as a substitute. If the claim is missing or invalid for this operation, it must require reauthentication or deny access.

The 300-second figure is a **policy example**, not a universal default timeout mandated by OIDC or NIST for all resources.

## 5. OIDC: How to Request Context?

OIDC defines parameters for the RP to **request** appropriate context and freshness from the OP:

| Mechanism | What Does the RP Request? | What to Verify in the Response |
| --- | --- | --- |
| `acr_values` | List of desired `acr` values, in order of preference. | Whether the actual `acr` meets policy. |
| `claims` | Request specific claims (can mark `essential` or restrict `values`). | Whether the OP actually returned the required claims and matching values. |
| `max_age` | Maximum allowable age of user authentication in seconds. | Whether `auth_time` is present and sufficiently fresh. |
| `prompt=login` | Ask the OP to reauthenticate the user. | Actual context and `auth_time`, not just that a login screen appeared. |
| `nonce` | Value binding the OIDC result to the request per flow/security needs. | `nonce` claim matches the value from the corresponding transaction when required. |
| `state` | Ties the callback to the RP transaction to prevent CSRF/flow mix-ups. | Returned `state` matches the initiated transaction session. |

Illustrative example of a request via **Authorization Code Flow** with PKCE:

```text
GET https://id.example.test/authorize?
    response_type=code
    &client_id=portal-client
    &redirect_uri=https%3A%2F%2Fportal.example.test%2Fcallback
    &scope=openid
    &state=<random-value-bound-to-transaction>
    &nonce=<random-value-bound-to-transaction>
    &code_challenge=<PKCE-value>
    &code_challenge_method=S256
    &max_age=300
    &acr_values=urn%3Aexample%3Aauth%3Aphishing-resistant
```

This is only a **human-readable representation**: characters in real URLs must be properly encoded, and placeholders are not usable values. `state`, `nonce`, and PKCE must be generated, stored, bound, and verified according to the implemented flow.

**Important:** `acr_values` does not turn a request into a guarantee that the OP will return that value. In OIDC Core it is a **voluntary request/preferred value**; the RP must check the returned ID Token's `acr` against policy. If the OP does not satisfy the requested class, **do not grant high privileges merely because the parameter was sent in the request**.

### 5.1. `claims` and essential `acr` requests

An RP supporting the `claims` parameter can request:

```json
{
  "id_token": {
    "acr": {
      "essential": true,
      "values": ["urn:example:auth:phishing-resistant"]
    },
    "auth_time": {
      "essential": true
    }
  }
}
```

You still must verify that the OP supports this parameter and enforces it properly; **a request is no substitute for verifying the result**. Not all OPs identically support `acr_values`, `claims`, `max_age`, or custom profiles.

### 5.2. Step-up in OIDC

When a user moves from viewing reports to editing admin permissions:

1. The RP determines the new action requires **phishing-resistant MFA** and fresh authentication within the required window.
2. The RP sends a new authentication request to the OP with `acr_values`/`claims` and `max_age` or equivalent supported parameters.
3. The OP reauthenticates or steps up per policy.
4. The RP verifies the **new ID Token** and the `acr` and `auth_time` claims.
5. Only when policy is met does the RP grant permission for the operation. Otherwise, it **denies or continues at the lower privilege level**, never silently downgrading requirements.

**`prompt=login` does not mean “require phishing-resistant MFA”.** It requests a reauthentication prompt/event, whereas **the type of evidence used** must be represented and verified via policy/context.

## 6. SAML 2.0: Where Does Context Live?

In SAML 2.0 Web Browser SSO, the IdP can return a **SAML Response** containing an **Assertion**. Inside the assertion, `AuthnStatement` describes an authentication event for the subject, including timestamp and context:

| SAML Element | Role |
| --- | --- |
| `AuthnStatement` | Statement asserting that the subject was authenticated and describing that event. |
| `AuthnInstant` | Timestamp when the authentication event occurred. |
| `AuthnContext` | Describes the authentication context class or declaration. |
| `AuthnContextClassRef` | URI identifying the context class asserted by the IdP. |
| `AuthnContextDeclRef` | Reference to a detailed context declaration per profile/contract. |
| `SessionIndex` | IdP session identifier used for session management/logout when implemented. |
| `SessionNotOnOrAfter` | Declared session upper time bound; does not itself guarantee RP session termination. |

**Illustrative snippet inside an assertion**:

```xml
<saml:AuthnStatement
  AuthnInstant="2026-12-01T02:02:00Z"
  SessionIndex="session-84">
  <saml:AuthnContext>
    <saml:AuthnContextClassRef>
      urn:example:auth:phishing-resistant
    </saml:AuthnContextClassRef>
  </saml:AuthnContext>
</saml:AuthnStatement>
```

This is **not a complete or signed SAML Assertion**; it only illustrates where context appears. The URI value `urn:example:auth:phishing-resistant` is a self-defined example and must not be treated as a standard carrying default assurance.

Like `acr` in OIDC, `AuthnContextClassRef` is not proven strong merely by its name. The SP must have a **contract with the IdP** defining the URI's meaning, how MFA is enforced, and what conditions produce that assertion.

### 6.1. Does SAML have an equivalent to OIDC `amr`?

SAML `AuthnContext` can convey a **context class or declaration**. However, it lacks a universal standard field directly equivalent to OIDC's `amr` array for every IdP to list methods from a shared registry.

An IdP may include additional SAML attributes or federation-specific profiles to describe methods. The SP may rely on those attributes only when:

- The values and structure are defined/agreed upon.
- The values reside inside a fully verified assertion.
- The issuer is trusted to make that assertion.
- The IdP workflow genuinely enforces the corresponding conditions.

Never build a naive “SAML AuthnContext = OIDC amr” table based on string names.

### 6.2. Standardized class examples do not imply MFA was achieved

SAML defines several context classes such as `PasswordProtectedTransport`. A class indicates **the authentication mechanism or condition within its definition**, not automatically two factors or phishing resistance. If an SP requires MFA and only sees `PasswordProtectedTransport`, the SP must check against explicit policy; never add “password + TLS = MFA”.

In some academic/federation ecosystems, profiles such as the **REFEDS MFA Profile** define the value `https://refeds.org/profile/mfa`. Its meaning and usage conditions belong to the **applicable profile**, and seeing that value does not mean every instance is phishing-resistant or meets a specific AAL.

## 7. SAML: How Does the SP Request Level/Context?

In SAML, the SP can send an `AuthnRequest` with `RequestedAuthnContext` to express the desired context class. A conceptual example:

```xml
<samlp:AuthnRequest
  ID="_req84"
  Version="2.0"
  IssueInstant="2026-12-01T02:01:58Z"
  ForceAuthn="true">
  <samlp:RequestedAuthnContext Comparison="exact">
    <saml:AuthnContextClassRef>
      urn:example:auth:phishing-resistant
    </saml:AuthnContextClassRef>
  </samlp:RequestedAuthnContext>
</samlp:AuthnRequest>
```

This XML snippet is **not a complete SAML request**: it omits required elements such as issuer, destination, and binding/signature per the deployment profile. It only shows **how intent is expressed**:

- `RequestedAuthnContext`: the context class requested by the SP.
- `Comparison="exact"`: requests exact class matching.
- `ForceAuthn="true"`: asks the IdP to authenticate the user directly rather than relying solely on a prior authentication session context, per SAML semantics.

### 7.1. `Comparison` does not create a global assurance hierarchy

SAML supports comparison types such as `exact`, `minimum`, `maximum`, and `better` in `RequestedAuthnContext`. However, **“stronger” is not a globally defined ordering** across all classes and all IdPs. If a comparison other than `exact` is used, both parties must agree on evaluation rules and relationships between classes.

For operations requiring specific phishing-resistant methods, **explicit policy matching** is usually easier to audit than assuming any longer URI or one containing the word “strong” ranks higher.

### 7.2. `ForceAuthn` does not specify which factor type to use

`ForceAuthn="true"` influences reauthentication; it **does not define** a requirement to use FIDO2, TOTP, or achieve AAL3. If the IdP reauthenticates with a password only, the SP must still reject operations requiring phishing-resistant MFA.

Similarly, the `IsPassive` attribute relates to authenticating **without user interaction**; do not use it as a substitute for assurance checks. A request that simultaneously needs interactive step-up and forces passive mode may fail in certain scenarios.

### 7.3. The SP always verifies the **returned context**, not just the request

The proper workflow:

1. SP issues an `AuthnRequest` with a unique `ID`, destination, issuer, and requested context.
2. IdP authenticates per policy and issues a SAML Response/Assertion.
3. SP verifies the signature, structure, audience, request binding, and expiration.
4. SP extracts **`AuthnContextClassRef`/`AuthnInstant` from the verified assertion**.
5. SP compares the actual context against the operation policy.
6. If requirements are not met, the SP denies or triggers an appropriate flow; never grant high privileges.

Never read `RequestedAuthnContext` from the **SP's own request** and treat the user as having satisfied that class.

## 8. Comparing OIDC and SAML for the Same Requirement

| Purpose | OIDC | SAML 2.0 | What to Verify |
| --- | --- | --- | --- |
| **Request context** | `acr_values` or `acr` claim inside `claims`. | `RequestedAuthnContext` in `AuthnRequest`. | Whether the IdP/OP actually supports and honors the profile. |
| **Achieved context** | `acr` claim in the ID Token. | `AuthnContextClassRef` or agreed equivalent in `AuthnStatement`. | Whether the returned value is asserted by a trusted IdP/OP and satisfies policy. |
| **Methods used** | `amr` claim when present, potentially referencing RFC 8176. | Information in `AuthnContext`/profile/additional attributes, if deployed. | Do not infer MFA properties or phishing resistance from generic labels alone. |
| **Authentication timestamp** | `auth_time`. | `AuthnInstant`. | Whether it is fresh enough for the operation. |
| **Request reauthentication** | `max_age`, `prompt=login`. | `ForceAuthn` and related policies. | Whether actual authentication is fresh and used the right method. |
| **Request-response binding** | `state`, `nonce` when required, and Authorization Code Flow/PKCE. | `InResponseTo`, request ID, recipient/destination, and binding profile. | No flow mix-up/CSRF/replay. |
| **Issuer verification** | `iss`, ID Token signature, trusted OP keys. | Issuer, SAML signature, and trusted IdP metadata/keys. | Do not trust arbitrary issuers from requests. |
| **Recipient verification** | `aud`, `azp` where applicable, client ID. | `AudienceRestriction`, `Recipient`, `Destination`, and SP entity ID. | Whether the assertion/token is intended for this RP/SP. |
| **Session age** | `auth_time`, RP session policy. | `AuthnInstant`, `SessionIndex`/`SessionNotOnOrAfter`, and SP policy. | A new token is not necessarily a new authentication; SP sessions have their own lifecycle. |

**Takeaway from the table:** both protocols represent context differently, yet both require **trusting the right issuer, checking actual outcomes, and never silently downgrading assurance**. Context data is only trustworthy after the entire token/assertion passes secure validation.

## 9. Verifying an OIDC ID Token Before Reading Context

An OIDC RP must validate several properties before relying on `acr`, `amr`, or `auth_time`.

### 9.1. Integrity and subject binding

- Verify the **signature** using an allowed algorithm and keys fetched from trusted configuration/metadata of the **exact issuer**; do not blindly trust key URLs or algorithms advertised inside the token itself without control.
- Check that `iss` matches the configured OP; do not accept a token from another OP solely because its signature is valid.
- Check that `aud` includes the **RP's client ID**; handle `azp` and related requirements where applicable.
- Check `exp`, `iat`, and other timestamps per profile and reasonable clock skew.
- Verify `nonce` if the flow/requirements use it, and match `state` on the callback against the initiated transaction.
- Use Authorization Code Flow with **PKCE**, verifying `redirect_uri` and flow mix-up protections; do not establish sessions solely from unverified front-channel data.
- Link user identity via the **`(iss, sub)` pair** or an approved mapping model; do not treat display email as a globally immutable identifier.

Only after verifying token validity should you **read and map authentication context**. Reading `acr` from a JWT whose signature or issuer has not been verified could let an attacker self-assert “high MFA”.

### 9.2. An ID Token is not an access token

- OIDC **ID Tokens** deliver identity assertions to the RP.
- **Access tokens** authorize access to resources/APIs under OAuth mechanisms and separate rules.
- **Refresh tokens** allow obtaining new tokens when permitted.

APIs must not default to accepting **ID Tokens as access tokens**. Resource servers must validate access tokens for issuer, audience, scope, policy, and applicable profile. If an API requires strong MFA evidence, it needs an **assurance propagation and policy enforcement model designed for that API**, rather than inferring it from the user having logged into a UI.

### 9.3. What if the IdP does not return `acr` or `auth_time`?

Never fill in a default value of “MFA completed”. For example, an administrative application needs:

- `acr` belonging to a set defined as **phishing-resistant** and trusted for this issuer.
- `auth_time` present and not older than the policy window.
- Evidence verified in an ID Token intended for the current RP.

If the OP only returns `amr=["mfa"]` without `acr` or specific contractual evidence, the RP may **lack sufficient data** to confirm phishing resistance. The proper path is to **request step-up**, select a compliant OP, or deny the operation—never silently lower the requirement.

## 10. Verifying a SAML Assertion Before Trusting `AuthnContext`

With SAML, validation steps depend on binding/profile, but an SP must pay close attention to:

1. **Signature and structure:** verify the XML signature against trusted IdP keys and allowed algorithms, ensuring **the exact assertion/response being processed** is the object that was actually signed; protect against XML signature wrapping.
2. **Issuer and metadata:** trust only the IdP configured for this connection; manage signing keys and rotation securely.
3. **Audience:** `AudienceRestriction` must match the allowed SP entity ID.
4. **Destination and recipient:** `Destination`, `Recipient`, and the ACS endpoint must match the configured binding/URL.
5. **Request correlation:** verify `InResponseTo` against a pending `AuthnRequest` when required by the flow, along with `SubjectConfirmationData` conditions.
6. **Time validity:** `NotBefore`, `NotOnOrAfter`, `AuthnInstant`, and session conditions per policy, with controlled clock skew.
7. **Replay protection:** reject previously used assertion/request IDs; retain state long enough per protocol rules.
8. **Subject and permissions:** validate `NameID`/identifiers per agreed profile, map safely to the account, and then authorize separately.
9. **Context:** extract `AuthnContext` solely from the **verified assertion**, and evaluate against resource requirements and freshness.

### 10.1. XML signature wrapping and mismatched trusted regions

A critical vulnerability occurs when a library verifies the signature of **one valid XML subtree**, while application logic reads the subject/context from **a different unsigned XML subtree**.

Therefore:

- Use a well-maintained SAML library and verify its signature, schema, and reference URI validation configuration.
- Never write a custom parser that queries `AuthnContextClassRef` with an arbitrary XPath across the entire document prior to verification.
- Ensure the data section used to create sessions/decisions is the exact section authenticated and bound.
- Do not accept a “valid assertion” whose audience/recipient target does not match the SP.

### 10.2. Valid assertion, invalid access grant

For example, an assertion is properly signed by the right IdP and includes an `AuthnContextClassRef` indicating MFA, yet:

- This SP is not the target audience;
- The assertion has expired;
- `InResponseTo` does not match the login attempt;
- The subject is mapped to the wrong admin account;
- The context only represents OTP MFA while the operation requires phishing resistance.

**Any failing condition can require the SP to deny access.** A valid signature is a **necessary condition**, not a sufficient one.

## 11. Mapping OIDC/SAML Context to Internal Policy

An application may accept logins from multiple IdPs, using both OIDC and SAML. A safe approach is to **normalize verified context** into well-defined internal attributes instead of letting every admin screen compare arbitrary claim strings.

Example internal model:

| Internal Attribute | Possible Sources | Must Be Clearly Defined |
| --- | --- | --- |
| `issuer_id` | OIDC `iss`; trusted SAML issuer. | Which provider issued the assertion. |
| `subject_id` | OIDC `sub` with `iss`; mapped SAML NameID/attribute. | Stable, unique identity within the designed scope. |
| `assurance_class` | OIDC `acr` or SAML `AuthnContextClassRef`. | Verified policy class for this issuer. |
| `method_evidence` | OIDC `amr` or agreed SAML data. | Only conveys what the issuer can genuinely assert. |
| `authn_instant` | OIDC `auth_time`; SAML `AuthnInstant`. | Timestamp of the accepted authentication event. |
| `phishing_resistant` | Derived from a **trusted context profile**, never from arbitrary strings. | Whether phishing resistance holds per verified policy. |
| `device_assurance` | Signed claim/attribute belonging to a specific profile, if any. | Device type, endpoint management, key protection, when required by policy. |

**Illustrative organization-defined mapping matrix** only:

| Trusted Source | Agreed Context Value | Interpretation After Verification | Allowed For |
| --- | --- | --- | --- |
| IdP-A (OIDC) | `urn:example:a:mfa-otp` | MFA per policy A; **does not assert phishing resistance**. | Eligible internal information viewing. |
| IdP-A (OIDC) | `urn:example:a:prf-uv` | Phishing-resistant cryptographic MFA with user verification per policy A. | Admin actions while still sufficiently fresh. |
| IdP-B (SAML) | `urn:example:b:prf-managed` | Phishing-resistant and managed device per audited profile B. | Admin actions per corresponding policy. |
| IdP-B (SAML) | `urn:oasis:names:tc:SAML:2.0:ac:classes:PasswordProtectedTransport` | A specific SAML context class; **does not automatically mark MFA**. | Only operations accepted by policy. |
| Unknown IdP or unmapped claim | `anything` | Insufficient assurance evidence. | **Do not grant high privileges**. |

The URIs `urn:example:a:*` and `urn:example:b:*` are **fabricated illustrative values**, not built-in vendor profiles. A production matrix must have versioned configuration, an owner, documented OP/IdP rules, and operational evidence.

### 11.1. Do not compute `acr` from `amr` by naive addition

For example, `["pwd","otp"]` may indicate multi-factor authentication as interpreted by the issuer. However, it does not state whether the OTP traveled via SMS or an independent authenticator, whether it can be relayed, or how the issuer checks the device.

Therefore, never design rules like:

```text
if amr contains "mfa" -> phishing_resistant = true
if AuthnContext URI contains "strong" -> AAL3
if iat was just generated -> user just reauthenticated
```

These are **false inferences**. Strong properties must come from **verified profile semantics**, not substrings or newly issued token timestamps.

### 11.2. Each issuer has its own trust domain

The same `acr` value can carry different meanings across two systems. Never allow a token from issuer B to match a rule saying “issuer A issues `mfa-high`” simply because the claim string looks identical.

Each federation connection must clearly specify:

- Issuer/entity ID and trusted keys.
- Which claims/attributes are allowed for assurance decisions.
- Exact meaning of each value and the policy the IdP commits to enforcing.
- Mechanisms to detect missing claims, configuration changes, session revocations, or policy drift.
- Which groups of applications/resources may accept assertions from that issuer.

## 12. Practical Example: Admin Application with Two Access Tiers

Assume `portal.example.test` has:

1. **Reports page:** allows MFA login per internal policy.
2. **Admin role change page:** requires **phishing-resistant MFA** and authentication within **5 minutes**.

A user signs in via OIDC with password + TOTP and opens the reports page. The OP returns `acr=urn:example:a:mfa-otp`, with `auth_time` 20 minutes ago.

**For the reports page:** if this context class is permitted and all other token/session checks pass, the RP can grant view access.

**For the role change page:** the RP must deny or trigger **step-up**. It sends a new OIDC request asking for `urn:example:a:prf-uv` and sufficiently fresh authentication. Only if the returned token genuinely contains that matching `acr` and an `auth_time` within 5 minutes may the action proceed.

If another customer uses SAML, the SP can send an `AuthnRequest` with `RequestedAuthnContext` requesting the equivalent profile and `ForceAuthn` when reauthentication is needed. Afterward, the SP **must verify** `AuthnContextClassRef` and `AuthnInstant` in the verified assertion.

### 12.1. General decision rules

```text
RESOURCE: /admin/change-roles
POLICY:
  required_phishing_resistant = true
  max_auth_age_seconds = 300
  allowed_issuers = [IdP-A, IdP-B]
  require_active_account = true

ON RECEIVING OIDC/SAML RESULT:
  verify signature, issuer, audience, request-binding, timestamps, replay
  map subject to exact account and check authorization
  extract context and authn_instant from verified result

  if required values missing or issuer lacks trusted mapping:
      deny entry to /admin/change-roles

  if context does not prove phishing resistance per mapping:
      require step-up or deny

  if authn_instant is too old per policy:
      require reauthentication or deny

  if all conditions pass:
      grant permission and log decision evidence/source securely
```

Do not log raw ID Tokens, SAML Assertions, or session cookies; only log transaction references, issuer, resolved context class, timestamps, and outcomes with appropriate access controls.

### 12.2. What if the IdP says “requested context not supported”?

The application must not convert the requirement into “any MFA will do”. Instead, it can:

- Block the operation and explain that an approved method is required.
- Guide the user to select an organization-approved IdP/credential.
- Allow access to less sensitive functions if the current session meets their tier.
- Route to support to handle enrollment or policy issues, without adding an MFA bypass path.

**Never declare success** based on having sent `acr_values` or `RequestedAuthnContext`: only the **verified response value** governs the decision.

## 13. Assurance Downgrade and Context Confusion Scenarios

| Scenario | Mistake | Consequence | Control |
| --- | --- | --- | --- |
| **Request strong, accept weak** | RP sends `acr_values` and ignores returned `acr`. | Grants privileged functions via weak method. | Verify actual context before granting access. |
| **Over-trusting `amr="mfa"`** | Assuming any MFA is phishing-resistant. | Relayable OTP unlocks phishing-resistant tasks. | Accept only profiles with agreed semantics. |
| **Confusing `iat` with `auth_time`** | Newly issued token treated as fresh authentication. | Stale SSO bypasses reauthentication requirements. | Check actual authentication event and freshness. |
| **SAML `ForceAuthn` without checking response** | Assuming ForceAuthn flag guarantees MFA. | IdP may reauthenticate with an unsuitable method. | Verify `AuthnContextClassRef` and `AuthnInstant`. |
| **Missing context** | Empty value defaults to `high`. | Unauthorized privilege escalation. | Missing/unknown semantics -> never grant high privilege. |
| **Cross-issuer trust error** | Trusting identical `acr` strings across IdPs with different policies. | Weak federation path treated as strong. | Per-issuer mapping and technical contracts. |
| **Token/assertion meant for another RP** | Skipping audience/recipient checks. | Token substitution / confused deputy. | Verify recipient and request binding. |
| **SAML XML signature wrapping** | Signature checked on one node, context read from another. | Unsigned claims dictate access. | Secure SAML parser/library; use only the signed node. |
| **SP session survives IdP changes** | Assuming IdP logout/revocation auto-destroys all RP cookies. | Stale session retains access. | Session/reauthentication policies, synchronized logout when supported. |
| **Email used as sole identity key** | Merging accounts when emails match/change across issuers. | Identity and privilege mix-up. | Bind via `iss+sub` or strictly governed identifiers. |
| **Weak fallback method** | OP allows fallback to SMS while still emitting the strong context class. | Silent downgrade. | IdP must emit accurate actual context; RP tests every branch. |

### 13.1. Trusted IdPs can still emit incorrect context

A valid signature only proves **the right IdP issued it**. If the IdP is misconfigured—for example, tagging every TOTP login with `acr=phishing-resistant`—the RP can be misled by an **operational error on the federation side**.

To reduce risk, maintain:

- Clear profile documentation and designated owners.
- End-to-end testing with every real authentication method.
- Monitoring for IdP policy changes.
- Federation error reporting and rejection mechanisms when claims become untrustworthy.
- Incident review for sessions/tokens already issued with incorrect context.

An RP cannot directly observe every authenticator action inside the IdP; it **relies on assured assertions and IdP auditing** within the federation relationship.

## 14. Clocks, Session Age, Logout, and Revocation

Authentication context is usually tied to **time**. Distinguish between:

- **When the user authenticated:** OIDC `auth_time` or SAML `AuthnInstant`.
- **When the token/assertion was issued:** OIDC `iat`, SAML `IssueInstant`.
- **When the token/assertion expires:** `exp` or `NotOnOrAfter` as applicable.
- **When the RP/SP session ends:** managed by the application, not automatically identical to token expiration.
- **When the authenticator or session is revoked:** a separate security event that may happen after a valid login.

### 14.1. Why past strong authentication does not last forever

A user logs in with a phishing-resistant passkey at 08:00, works until 16:00, and opens the admin role-change page. The application requires reauthentication within 5 minutes. Even if the OP issues a new ID Token at 15:59, if `auth_time` remains 08:00, **freshness is not met**, even though `acr` still reflects the method used earlier.

The application must request a **new authentication event** with the right context, verify `auth_time` or `AuthnInstant` in the response, and never elevate permissions just because a token was refreshed.

### 14.2. Logout does not replace credential revocation

Revoking a passkey, FIDO2 key, or smart card at the IdP generally blocks **new logins using that credential**. It does not automatically ensure **all RPs have terminated existing sessions**. Conversely, logging out of one RP session does not necessarily terminate other SSO/application sessions.

Policy must distinguish:

- **Revoke authenticator:** reject the credential for new authentications.
- **Revoke IdP session:** disable that session's ability to continue SSO.
- **Revoke RP/SP session:** invalidate already-issued application cookies or sessions.
- **Revoke token/grant:** prevent continued use or obtaining new tokens within architectural limits.
- **Reauthentication:** require fresh evidence when elevating assurance or refreshing freshness.

Logout/revocation mechanisms vary across products and protocols; do not assume having a `SessionIndex` or short-lived access token automatically resolves all access paths.

## 15. Common Integration Bugs and Diagnostics

| Symptom | Root Causes to Check | Resolution |
| --- | --- | --- |
| Valid OIDC token, yet admin access denied | Missing/wrong `acr` profile, stale `auth_time`, disallowed issuer. | Check RP policy, mapping, and how the OP emits claims; never disable validation. |
| `acr_values` sent, but returned `acr` differs | OP does not support or enforce the requested class. | Check OP config, `claims`/policy; deny high privilege if unmet. |
| `amr` only contains `mfa` | Insufficient data to confirm phishing resistance. | Require a trusted assurance profile; do not guess from method names. |
| OIDC step-up still uses old session | Only a new token was issued without reauthentication. | Request `max_age`/reauthentication and verify `auth_time`. |
| SAML `ForceAuthn` sent, yet RP still denies | Assertion has non-compliant `AuthnContext` or stale `AuthnInstant`. | Verify IdP enforces actual policy; handle mismatches explicitly. |
| SAML `AuthnContextClassRef` missing | IdP/profile does not emit the required context. | Configure federation with the right profile; do not assign implicit values. |
| Assertion valid in environment A, fails in B | Mismatched audience, recipient, ACS URL, metadata, or clock. | Fix trust/destination config; never remove checks. |
| Token from another IdP wrongly accepted | Mapping by email or missing issuer validation. | Bind identity and assurance per issuer + subject. |
| Logged out of IdP, yet SP remains accessible | Separate SP session was not revoked. | Establish application logout/session revocation mechanisms. |
| An RP grants high privilege even though IdP used password only | RP skips context check or OP emits wrong value. | Audit both IdP issuance config and RP decision logic. |

**Never fix bugs by disabling signature, audience, `auth_time`, or `AuthnContext` checks.** Doing so turns an integration error into a security bypass. If the IdP/OP cannot currently supply the required attributes, the proper action is to **deny that privilege tier** and deploy a compatible profile.

## 16. OIDC and SAML Testing Matrix

Test using **mock/test accounts and mock IdPs or authorized environments**. For each case, record **expected RP/SP context**, **actual context returned by IdP/OP**, and **authorization decision**. Never use real users' tokens or disable signature checks to “make tests pass”.

| Scenario | Test Input / Action | Mandatory Result |
| --- | --- | --- |
| **OIDC right class and fresh** | Verified ID Token, `acr` in allowed policy, `auth_time` sufficiently fresh. | Grant corresponding permission if all other conditions pass. |
| **OIDC missing `acr`** | OP omits the context claim. | Do not allow operations requiring a specific authentication class. |
| **OIDC insufficient `acr`** | Strong `acr_values` sent, but token reports password/OTP context. | Deny or step-up; never assume OP followed the request. |
| **OIDC only `amr=["mfa"]`** | No verified phishing-resistant profile. | Do not automatically recognize phishing-resistant status. |
| **OIDC new token, old auth** | Fresh `iat`, `auth_time` exceeds threshold. | Deny operation requiring fresh auth; require reauthentication. |
| **OIDC forged/untrusted issuer** | Token from unconfigured OP or mismatched `iss`. | Reject regardless of how appealing `acr` looks. |
| **OIDC wrong audience** | ID Token issued for a different client. | Reject token. |
| **OIDC wrong state/nonce** | Callback mismatches transaction or nonce mismatches when applicable. | Reject and log security event. |
| **OIDC invalid signature/algorithm** | Tampered token or algorithm outside allowlist. | Reject; never arbitrarily accept `"alg": "none"`. |
| **OIDC IdP switch** | Two issuers return the same `acr` string under different profiles. | Apply per-issuer mapping; do not share default assurance. |
| **SAML right context** | Assertion from trusted IdP, valid audience and `AuthnContextClassRef`. | Grant access when context/time/permissions pass. |
| **SAML strong request, weak assertion** | Strong `RequestedAuthnContext`, weak returned `AuthnContext`. | Do not grant high privilege. |
| **SAML ForceAuthn fails to elevate method** | Reauthentication requested, insufficient context returned. | Deny/step-up; do not treat ForceAuthn as proof of MFA. |
| **SAML mismatched `InResponseTo`** | Assertion does not match a pending request. | Reject per chosen profile and replay protection. |
| **SAML wrong audience/recipient** | Assertion meant for another SP or endpoint. | Reject. |
| **SAML expired/replayed** | `NotOnOrAfter` passed or same assertion ID reused. | Reject; do not reuse assertion. |
| **SAML XML signature wrapping** | One valid subtree signed, application reads context from another. | Accept content only from properly verified assertion; reject malformed structures. |
| **Stale SSO session** | IdP mints a new token without a new authentication event. | Do not use token issuance time to satisfy freshness requirements. |
| **Weak MFA fallback** | User selects SMS/TOTP on a portal requiring phishing-resistant MFA. | Session must not be marked as meeting the strong class if evidence falls short. |
| **IdP error / unmapped value** | OP/IdP omits claims or sends unrecognized values. | Do not fail open; allow low privilege only if that policy is genuinely met. |

### 16.1. Test both the issuer and the receiver

**On the IdP/OP side:** for every real login method, confirm the **exact context** is placed into the token/assertion with the right timestamp. Test stale sessions, fallbacks, recovery, and accounts with multiple authenticators.

**On the RP/SP side:** confirm only **verified and explicitly mapped** values grant access. Test missing claims, wrong issuers, wrong audiences, skewed/stale timestamps, and tampered assertions/tokens.

**In end-to-end flows:** ensure that when a user attempts to open a high-assurance resource, the RP/SP genuinely **requests and verifies** the appropriate method, rather than merely testing normal login.

## 17. Three Decision Scenarios and Exercises

### Scenario A – `amr` present without a trusted `acr`

An application receives an ID Token containing:

```json
{
  "iss": "https://id.example.test",
  "amr": ["pwd", "otp", "mfa"],
  "auth_time": 1899999999
}
```

Assume all other required ID Token claims are complete and valid, and the application requires **phishing-resistant MFA**.

**Questions:** should permission be granted merely because `"mfa"` is present? What additional data is needed? If the OP does not emit a trusted `acr`, what should the application do?

**Hint:** `amr` describes methods but does not certify phishing resistance. You need a context profile with agreed semantics or equivalent verification, and must deny or step-up when evidence is missing.

### Scenario B – `ForceAuthn` is not enough

An SP sends `AuthnRequest ForceAuthn="true"` and requests an organization-defined context `urn:example:auth:prf`. The IdP prompts the user to re-enter their password and returns an `AuthnContextClassRef` indicating password only.

**Questions:** is having just reauthenticated sufficient? Which fields must the SP inspect? Should `ForceAuthn` be treated as guaranteeing the requested context was achieved?

**Hint:** freshness and assurance level are two **independent** conditions. Both `AuthnInstant` and actual `AuthnContext` must be verified; do not grant permission if either mandatory condition fails.

### Scenario C – Two IdPs using the same context name

IdP-A only emits `urn:example:high` when the user uses a phishing-resistant cryptographic authenticator. IdP-B emits the same value when the user uses password + SMS OTP.

**Questions:** can the RP store one shared mapping for both? How should the mapping key be designed? Upon discovering IdP-B has weaker semantics, how should existing sessions be reviewed?

**Hint:** map by **(issuer, context value)** and policy contract; if mis-issuance occurred, audit existing sessions and granted privileges.

### Design exercise: one policy, two protocols

Design a hypothetical administrative application with these requirements:

- Accept logins only from two approved issuers.
- Before changing permissions, the user must have **phishing-resistant** authentication within **5 minutes**.
- A low-assurance session may read internal news, **not** change permissions.
- Missing or unrecognized context must be denied for high-privilege operations.

Write out:

1. A minimal mapping table for OIDC `acr` and SAML `AuthnContextClassRef`.
2. OIDC `acr_values`/`max_age` and SAML `RequestedAuthnContext`/`ForceAuthn` requests.
3. Mandatory checks upon receiving the ID Token/Assertion.
4. Handling steps when the IdP cannot satisfy the request.
5. Five negative test cases: missing claim, wrong issuer, too old, insufficient class, replayed assertion/token.

**Never use real tokens, private signing certificates, session cookies, or real account credentials** in exercises.

## 18. Identity Integration Design and Acceptance Checklist

- [ ] A **per-issuer/IdP trust contract** exists defining `acr`, `amr`, `AuthnContext`, and supporting claims/attributes.
- [ ] Clearly specified which resources/operations require **AAL, phishing resistance, and freshness** without conflating these properties.
- [ ] RP fully validates OIDC ID Tokens: signature/algorithm, `iss`, `aud`, timestamps, `state`/`nonce`, and appropriate flow.
- [ ] SP validates SAML: signature over the exact data subtree, issuer, audience, destination, recipient, `InResponseTo`, expiration, and replay.
- [ ] Context is read from the **verified result**, never from request parameters or client-supplied data.
- [ ] OIDC RP checks actual `acr` after sending `acr_values`/`claims`; does not treat the request as proof.
- [ ] SAML SP checks actual `AuthnContextClassRef` after sending `RequestedAuthnContext`.
- [ ] `auth_time` and `AuthnInstant` are used for authentication timestamps; `iat`/`IssueInstant` are not substituted.
- [ ] `prompt=login` or `ForceAuthn` is not treated as proof of using the right MFA method.
- [ ] Missing/unrecognized/wrong-issuer values **do not default to high assurance**.
- [ ] Phishing resistance is never inferred from `amr=["mfa"]` or context strings containing “strong”.
- [ ] Identity mapping is stable per issuer/subject, not solely mutable email addresses.
- [ ] The issuing side is tested across **all real methods**, including fallbacks and recovery.
- [ ] RP/SP sessions, refresh tokens, and logout/revocation are managed under dedicated policies.
- [ ] Step-up is tested on sensitive actions; high privileges are never granted from low-assurance sessions.
- [ ] Claim/mapping errors and IdP policy changes are monitored **without logging raw tokens/assertions**.
- [ ] Rejection/user-support procedures are documented when the IdP cannot meet requirements.

## 19. References and Conclusion

Standard references to consult during implementation:

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID Token, `acr`, `amr`, `auth_time`, `acr_values`, `claims`, `max_age`, `prompt`, and validation steps.
- [IETF RFC 8176 – Authentication Method Reference Values](https://datatracker.ietf.org/doc/html/rfc8176): registry and meanings of common `amr` values.
- [OASIS – SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf): `AuthnStatement`, `AuthnContext`, `RequestedAuthnContext`, `ForceAuthn`, `AuthnInstant`, and assertion conditions.
- [OASIS – SAML 2.0 Profiles](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf): Web Browser SSO flows, SP/IdP requirements, and assertion handling.
- [OASIS – SAML 2.0 Bindings](https://docs.oasis-open.org/security/saml/v2.0/saml-bindings-2.0-os.pdf): SAML request/response transport and protocol bindings.
- [REFEDS MFA Profile](https://refeds.org/profile/mfa): example federation profile standardizing an MFA class under controlled semantics.
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): AAL tiers, method properties, phishing resistance, and reauthentication windows.
- [NIST SP 800-63C-4 – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): principles for identity linking, assertions, and protecting authentication outcomes in federation.
- [IETF RFC 9700 – OAuth 2.0 Security Best Current Practice](https://datatracker.ietf.org/doc/html/rfc9700): OAuth security principles covering code flow, tokens, and trust boundaries.

**Conclusion:** both OIDC and SAML provide mechanisms to **convey authentication context** from the IdP/OP to the RP/SP, yet neither automatically determines that a session achieved strong MFA. Applications must **verify the signed result**, understand the exact per-issuer meaning of every value, check **the authentication class and freshness**, and only then authorize access according to resource requirements.

The decisive factor is the **context that was actually verified**, not the strength the application originally requested or method names appearing inside a token. When evidence is missing or the IdP cannot meet requirements, the safe behavior is to **deny high privilege or require step-up**, never to quietly downgrade policy.
