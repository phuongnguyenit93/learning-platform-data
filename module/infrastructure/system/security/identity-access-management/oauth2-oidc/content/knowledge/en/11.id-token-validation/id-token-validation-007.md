# `acr` and `amr` Under the Provider's Contract

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, OpenID Connect (OIDC) can provide additional information about the context and methods that the OpenID Provider (OP) used to authenticate the user. Two commonly referenced claims are **acr** (Authentication Context Class Reference) and **amr** (Authentication Methods References). They help applications evaluate authentication results against policy, but they are meaningful only when the client understands the exact contract published by the provider.

**acr** describes the authentication class or context that the OP asserts was satisfied. **amr** describes the authentication methods used. The two claims are related but not synonymous: one describes the assurance level/context, while the other describes the methods. You cannot infer on your own that a lexically higher acr value or a longer amr list always represents a higher assurance level.

OAuth 2.0 is an authorization framework; OIDC adds identity authentication. Applications must still verify the ID token's signature and claims, understand the semantics committed to by the provider, map results to internal policies, and control sensitive actions. This lesson applies to web, SPA, mobile, and service applications in general, independent of Java or Spring Security.

## 1. Why Are `acr` and `amr` Needed?

An application may accept multiple sign-in methods: password, passkey, security key, OTP, smart card, or enterprise federated login. However, not every action should be permitted solely because the user logged in successfully.

For example, an employee portal may allow viewing work schedules after standard authentication. When the user updates payroll bank details or approves a large expense, the application may require a higher assurance level, such as multi-factor authentication or a phishing-resistant method.

The application needs to answer two questions:

- **What context did the authentication result achieve?** This is information that acr can express.
- **Which methods authenticated the user?** This is information that amr can express.

If the provider returns only the subject and authentication timestamp, the client knows the user was authenticated, yet may lack sufficient information to enforce assurance-level policies. acr and amr provide this context according to the contract agreed upon between the application and the provider.

## 2. Distinguishing `acr` and `amr`

| Claim | Full Name | Information Expressed | Question the Application Can Ask |
|---|---|---|---|
| acr | Authentication Context Class Reference | Authentication class/context asserted by the OP | Which assurance class did the authentication result satisfy? |
| amr | Authentication Methods References | The authentication methods that were used | Which methods did the user authenticate with? |

Illustrative ID token payload example:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "employee-482",
  "aud": "employee-portal",
  "exp": 1800004500,
  "iat": 1800000900,
  "auth_time": 1800000300,
  "acr": "urn:example:assurance:high",
  "amr": ["pwd", "otp"]
}
~~~

The values above are illustrative only. The provider must define the meaning of `urn:example:assurance:high` and guarantee consistent issuance of that claim. amr indicates that the provider reports using password and OTP; this does not by itself prove that the OTP was delivered over a secure channel, how independent the factors were, or that the overall process meets a specific assurance standard.

**acr is the asserted outcome/context; amr is a description of methods.** Applications should not build a generic ranking table based on claim names or the count of elements in amr.

## 3. `acr`: Authentication Context Class

acr is typically a string identifier for an authentication class, commonly represented as a URI or URN. The meaning of each value depends on the profile, federation, or contract between the client and the OP.

Illustrative examples:

~~~text
urn:example:assurance:basic
urn:example:assurance:strong
urn:example:assurance:high
~~~

These names are not a universal OIDC scale. You cannot assume high is always stronger than strong or basic under a common standard unless the provider explicitly defines that relationship. Two different providers may use the same string with different meanings; conversely, two different strings may represent equivalent assurance levels under internal policy.

An acr contract should clearly specify:

- The exact identifier of each value.
- Which authentication workflow satisfies that value.
- Whether MFA, user verification, or a phishing-resistant method is required.
- Which factors are considered independent and how fallback methods are handled.
- How the provider handles sign-in via an existing SSO session.
- Conditions under which the value is returned in the ID token.
- How values are versioned or deprecated.

Do not infer assurance levels from display names, URI prefixes, or alphabetical ordering. Clients should map provider-confirmed values onto explicitly named internal policies.

## 4. `amr`: Authentication Methods Used

amr is an array of strings referencing authentication methods. OIDC Core defines this claim; RFC 8176 registers a set of commonly used authentication method reference values. Some examples:

| amr Value | Common Meaning |
|---|---|
| pwd | Password authentication |
| otp | One-time password |
| sms | Code or authentication via SMS |
| hwk | Hardware-secured key |
| swk | Software-secured key |
| mfa | Multi-factor authentication |
| fpt | Fingerprint recognition |
| face | Facial recognition |
| iris | Iris recognition |
| sc | Smart card |
| pin | PIN code |
| rba | Risk-based authentication |
| pop | Proof of possession |

These are reference values, not an exhaustive list, nor does it mean every OP supports or emits them. A provider may use other values under its own profile. The client must know which values the provider uses, their exact definitions, how multiple methods are recorded, and which authentication event the claim reflects.

amr generally describes the methods that participated in the authentication process, but does not necessarily specify ordering, factor independence, implementation quality, or which method was decisive. For instance, an amr containing pwd and otp does not automatically reveal whether the OTP arrived via SMS, an authenticator app, or a hardware token unless the provider distinguishes them further. Do not infer a phishing-resistant factor solely from a generic label.

## 5. Relationship Between `acr`, `amr`, and `auth_time`

These three claims answer three different questions:

| Claim | Meaning |
|---|---|
| acr | Which authentication context/class was satisfied? |
| amr | Which methods were used? |
| auth_time | At what time was the user authenticated? |

For example, an ID token is issued at 15:00, but auth_time is 09:00. A fresh token does not mean a fresh authentication. acr may still represent a strong authentication class achieved at 09:00; amr describes the methods from that authentication. If an action requires authentication within the last five minutes, the client must check auth_time or request an appropriate max_age. acr and amr do not replace freshness checks.

When evaluating sensitive operations, an application may require all three conditions: a sufficiently strong context, methods satisfying policy, and a sufficiently recent authentication timestamp. Checking only acr can miss session staleness; checking only amr may leave uncertainty about how strongly the provider assured the overall flow.

## 6. Requesting `acr` from the OP via `acr_values`

An OIDC Authentication Request can use the **acr_values** parameter to ask the OP to process authentication under one or more desired contexts. The value is a space-separated list of acr strings, where order expresses the client's preference priority.

Example:

~~~text
scope=openid
acr_values=urn:example:assurance:high%20urn:example:assurance:strong
~~~

The client is asking the OP to prefer the high context followed by strong. However, acr_values is a request mechanism per OIDC and does not turn the requested value into an achieved outcome. The OP may have its own policies, SSO session, or capabilities; the client must inspect the actual acr claim in the received ID token.

If policy strictly requires a specific value, the client must use the appropriate essential claim request mechanism rather than sending a hint alone. OIDC supports the Claims Request Parameter to request the acr claim as essential.

Illustrative JSON claims request example:

~~~json
{
  "id_token": {
    "acr": {
      "essential": true,
      "values": [
        "urn:example:assurance:high"
      ]
    }
  }
}
~~~

The claims request is passed via the `claims` parameter per OIDC rules and must be URL-encoded when placed in an authorization request. The client must confirm the provider supports claims requests and understand how the provider behaves when unable to satisfy them. If the result does not meet policy, the client must deny the sensitive action.

## 7. Requesting `amr` and Controlling Claim Issuance

A client may request the amr claim via the Claims Request Parameter if supported by the provider. Example of requesting the amr claim as voluntary:

~~~json
{
  "id_token": {
    "amr": {
      "essential": false
    }
  }
}
~~~

If the client requests the claim as essential, that is a stronger requirement that the claim must be provided to fulfill the request. Even so, the client must inspect the returned amr contents and validate them against the provider contract. Having the claim present with values insufficient for policy does not mean the business requirement was satisfied.

Not every provider emits complete amr values or supports every claim request mechanism. Some OPs emit the claim only with specific configurations, federation profiles, or access permissions. Clients should check provider documentation, metadata, and actual outputs in a test environment before relying on the claim.

If the provider does not supply amr, never infer methods from the login UI, button labels, email addresses, or device types. When policy requires this data, there must be a contract and a reliable delivery mechanism, or else actions requiring that data must be disallowed.

## 8. What Must the Provider Contract Describe?

When integrating an OP, the application team and identity management team must agree on a contract for acr and amr. This contract should be managed alongside the issuer configuration and integration version.

| Contract Item | Questions to Answer |
|---|---|
| List of acr values | Which values can the provider return? |
| Semantics of acr | Which authentication workflow or level does each value guarantee? |
| Relationships among acr values | Is any ordering or subsumption relationship guaranteed? |
| List of amr values | Which method codes does the provider use and under what definitions? |
| Timing of amr | Does the claim reflect the current authentication's methods, or can it include data from an earlier session? |
| SSO behavior | When reusing an old SSO session, how are acr/amr retained, updated, or constrained? |
| `acr_values` requests | Which values does the provider support and how does it respond when unable to satisfy them? |
| Claims requests | Are essential acr/amr requests supported? |
| Errors and fallbacks | Does an unsatisfiable request return an error or a lower-assurance result? |
| Versioning | How are changes to semantics or claim values communicated and transitioned? |

The contract should include ID token examples for each scenario, exact claim definitions, issuance conditions, and error cases. Do not write a vague statement like "high means MFA"; specify which methods are accepted, which factors are independent, user verification requirements, and how recovery and exceptions are handled.

If multiple providers are supported, each issuer has its own contract. Never reuse provider A's acr/amr mapping table for provider B simply because the claim names look similar.

## 9. Mapping `acr`/`amr` to Internal Policies

Applications should build a mapping layer from validated claims to internal policies. For example:

| Internal Policy | Illustrative Provider Condition | Permitted Actions |
|---|---|---|
| STANDARD | acr corresponding to the baseline class per contract | View standard data |
| STRONG | acr defined by contract as strong authentication | Update certain profile details |
| HIGH_RISK | acr meets high-assurance profile and auth_time is fresh | Approve sensitive transactions |

The names STANDARD, STRONG, and HIGH_RISK are internal policy labels, not OIDC standard values. Every mapping must be approved and tested by the security owner.

Conceptual logic example:

~~~text
1. Verify ID token signature and claims.
2. Confirm iss, aud, exp, nonce, and mandatory conditions.
3. Read provider-asserted acr and amr.
4. Read auth_time if the action has recency requirements.
5. Map the result per the issuer's contract.
6. Check the policy for the action and resource.
7. Allow, require step-up, or deny.
~~~

Do not compare acr strings lexicographically or using arbitrary numeric ordering unless the provider has committed to a hierarchical relationship. Do not count amr array elements to deduce assurance level. If a claim is missing, ambiguous, or does not match the contract, policy should treat it as insufficient for sensitive actions.

## 10. Verifying the ID Token Before Trusting `acr`/`amr`

acr and amr are claims inside the ID token; the client may trust them only after validating the token per OIDC. A baseline flow includes:

1. Verify the signature using the issuer's trusted key and a permitted algorithm.
2. Verify that iss matches the configured issuer exactly.
3. Verify that aud contains client_id; handle azp when applicable.
4. Verify exp, iat, and time constraints.
5. Verify nonce matches the login transaction if a nonce was sent.
6. Verify auth_time when the request included max_age or policy requires recency.
7. Only then read acr/amr and map them per the provider contract.

Never trust claims taken from query strings, unverified responses, UserInfo not bound to the authenticated subject, or frontend self-reported values. Do not use an access token in place of an ID token to evaluate sign-in acr/amr unless the API token has an explicit claim contract for that purpose.

If using the UserInfo endpoint to fetch additional data, the client must verify that the subject in UserInfo matches sub in the ID token. Never let data from another source overwrite verified authentication claims.

## 11. Contract-Based Step-Up Authentication

When an action requires a higher authentication level than the current session, the application can initiate a new OIDC Authentication Request with acr_values or a Claims Request Parameter to request the needed context. You may combine `prompt=login` or `max_age` if fresh authentication is required, though those parameters serve distinct purposes.

Example of an action requiring the high context:

~~~text
response_type=code
scope=openid
prompt=login
max_age=300
acr_values=urn:example:assurance:high
state=TRANSACTION_STATE
nonce=TRANSACTION_NONCE
code_challenge=PKCE_CHALLENGE
code_challenge_method=S256
~~~

If it is necessary to guarantee acr carries a specific value, the client can request the acr claim as essential via the claims parameter per the provider contract. After callback, the client validates the ID token and checks the actual acr, auth_time, and required claims before permitting the action.

If the provider returns a lower acr than requested, omits acr, or cannot re-authenticate, the application should not silently downgrade policy. It may prompt the user to choose another method, route to a support workflow, or deny the operation. Fallback behavior must be designed upfront and must never weaken policy inadvertently.

## 12. Limitations When Interpreting `amr`

amr describes methods used, not a detailed audit report of the entire workflow. Keep in mind:

- amr may not indicate the sequence or role of individual methods.
- A value such as mfa does not by itself disclose which factors were used or whether they are independent.
- otp does not clarify whether the code came over SMS, an authenticator app, or a hardware device unless the provider distinguishes them.
- hwk or swk does not by itself prove phishing resistance or user verification.
- Some biometric methods may merely unlock a key on the device; it does not mean biometric data was sent to the OP.
- The claim may reflect the most recent authentication process of the SSO session rather than a new authentication in the current transaction.

If policy requires phishing-resistant factors, independent multi-factor authentication, or managed-device authentication, there must be clear semantics in the acr contract or another provider-committed claim/profile. Never infer this from a single amr string.

## 13. Applying to Web, SPA, Mobile, and Services

### Web Backend

The backend executes the Authorization Code Flow, maintains transaction state, and validates the ID token on the server. Upon receiving acr/amr, the backend maps them according to the issuer contract and stores the assurance result and authentication timestamp in a session with an appropriate lifetime. Sensitive actions must be re-checked on the backend.

### SPA

An SPA receives the ID token via Authorization Code Flow + PKCE. Because browser-executed code can be inspected or tampered with via XSS, JavaScript must never make the final decision that a user has sufficient assurance for a sensitive transaction. The backend/API must validate the token or receive verified results from a trusted component before enforcing policy.

### Mobile

Mobile apps use the system browser and Authorization Code + PKCE. After callback, the app validates the ID token against issuer configuration or sends the result to a backend for verification. Never infer amr from device model, biometric sensors, or login screens; rely only on claims issued by the provider and confirmed by contract.

### Service-to-Service

Client credentials generally represent workloads, with no end user authenticating via OIDC. Therefore, user acr/amr are not default claims for this flow. If a service performs an action on behalf of a user, preserve the delegated identity context and identify which component is responsible for evaluating user assurance. Never assign user authentication claims to a workload simply because the workload holds strong credentials.

## 14. Common Mistakes and How to Avoid Them

| Mistake | Risk | Prevention |
|---|---|---|
| Treating acr as a global scale | Incorrect assurance mapping across providers | Use semantics defined in the issuer contract |
| Treating mfa in amr as sufficient for any action | Unknown factors and underlying workflow | Define specific policies and guarantees in the contract |
| Counting amr values | Method count does not reflect assurance level | Evaluate semantics of each value and acr |
| Trusting acr/amr before validating the ID token | Claims could be forged or swapped | Verify signature and OIDC claims first |
| Reusing provider A's contract for provider B | Identical strings may carry different meanings | Map per issuer and contract version |
| Ignoring auth_time | Strong but stale sessions still get accepted | Combine max_age and check auth_time |
| Accepting a lower acr silently | Policy silently downgraded | Deny or require step-up per approved fallback |
| Inferring amr from UI or device | Unverified information | Rely solely on claims from the authenticated provider |

## 15. End-to-End Example: Expense Approval

An enterprise uses an internal OP for signing into an approval portal. The provider contract defines acr `urn:corp:assurance:standard` for normal sign-in and `urn:corp:assurance:transaction-approval` for an approved authentication workflow dedicated to expense approvals. The provider also publishes amr values per RFC 8176 or an agreed internal profile.

When a user opens the dashboard, the application accepts the STANDARD policy. When the user approves a large expense, the backend requests the `transaction-approval` context and fresh authentication within a time limit. The OP runs the appropriate workflow and returns a signed ID token containing acr, amr, and auth_time.

The backend verifies signature, iss, aud, exp, nonce, and auth_time. Next, the backend evaluates acr against the issuer contract, checks amr if policy demands a specific method, and confirms the authentication is fresh enough. If all conditions are satisfied, the backend permits the approval. If acr mismatches or auth_time is too old, the backend requires another step-up or denies the action.

The application does not deduce that the expense is protected simply because amr contains two entries. The decision rests on provider-committed semantics, internal policy, and the specific transaction state.

## 16. Provider Integration Checklist

Before using acr/amr to protect features, confirm:

- [ ] The issuer and provider contract version have been identified.
- [ ] The provider publishes the list of acr values and the assurance meaning of each.
- [ ] The provider publishes the list of amr values, definitions, and issuance conditions.
- [ ] Relationships among acr values are defined if policy needs hierarchy; never infer hierarchy on your own.
- [ ] How to request acr_values and Claims Request Parameters has been agreed upon.
- [ ] How the provider handles unsatisfiable requests, missing claims, or unfulfillable essential claims is documented.
- [ ] The ID token is verified for signature, iss, aud, exp, nonce, and auth_time before trusting acr/amr.
- [ ] Internal policy maps claims per issuer, without sharing a default mapping across all providers.
- [ ] Authentication recency is checked when required by the action.
- [ ] MFA, phishing resistance, or independent factors are never inferred merely from the count of amr entries.
- [ ] Backend/API enforces policies for sensitive actions.
- [ ] Tests exist for acr mismatch, missing amr, provider semantics changes, stale tokens, and failed step-up.

## 17. Key Takeaways

- acr describes the authentication class/context; amr describes the methods used.
- auth_time indicates when authentication occurred; it does not replace acr or amr.
- acr meanings typically depend on the OP, profile, or federation contract; there is no global hierarchy across all strings.
- amr has reference values in RFC 8176, though providers may support specific value sets and semantics.
- acr_values is a way to request context; the acr claim in the ID token tells what result the OP actually reports.
- acr can be requested as essential via the Claims Request Parameter if supported by the provider; the client must still check the result.
- Trust acr/amr only after validating the ID token and matching the issuer to its contract.
- Never count amr entries or rely on claim names to conclude MFA, phishing resistance, or assurance.
- Step-up requires clear policy, appropriate requests, and post-authentication claim verification; never silently downgrade when the provider cannot satisfy it.

When integrating acr and amr, align with the provider on exactly what each value means, which workflow produces it, under which conditions the claim is emitted, and which internal policy the application maps it to. An explicit contract enables consistent assurance evaluation instead of guessing from claim strings that lack universal semantics.
