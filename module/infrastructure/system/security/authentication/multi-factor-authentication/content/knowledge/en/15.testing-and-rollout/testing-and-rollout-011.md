# Testing amr, acr, Freshness, and Assurance Levels in SSO Authentication

## 1. The Problem: "Signed In via SSO" Does Not Mean "MFA Satisfied"

Applications integrated with SSO typically receive a token or assertion from an Identity Provider (IdP) and assume the user is authenticated. However, SSO may reuse an older password-only session, or the token may lack evidence of a method strong enough for the current action. An application requiring phishing-resistant MFA cannot infer from the mere presence of an ID token that the requirement was met.

This lesson designs tests for authentication claims such as **amr** (Authentication Methods References), **acr** (Authentication Context Class Reference), and **auth_time** in OpenID Connect; corresponding authentication contexts in SAML; along with freshness, step-up, token lifecycle, and trust policies between IdP and application.

## 2. Meaning and Limitations of Claims

- **amr** typically lists methods involved in authentication (e.g., password, otp, or key-based methods), though vocabularies and combinations can vary by IdP. Do not assume every value or combination represents two independent factors. The claim may also be absent.
- **acr** expresses the authentication context/assurance class by agreement between issuer and relying party. Values are typically vendor- or system-defined; do not treat strings like `AAL2`, `loa2`, or `mfa` as standard proof without an explicit mapping and implementation commitment.
- **auth_time** is when the subject's session was authenticated according to the IdP's semantics, not necessarily when step-up was just completed in the current application. Understand how the IdP updates it upon MFA and interactive prompts.
- **max_age**, **acr_values**, **prompt**, and request parameters can request fresh authentication or a higher context; sending parameters does not prove the IdP fulfilled them. Inspect the actual response.
- For SAML, verify `AuthnContextClassRef`, `AuthnInstant`, assertion conditions, and federation authentication policies.

Claims are valid only after the token/assertion has been cryptographically verified and issuer/audience/subject/tenant contexts match. Never accept claims sent directly by the browser.

## 3. Trust Boundaries in an OIDC Flow

Example: application A requires standard resources, while application B sharing the same SSO requires administrative operations. The IdP might return a "silent" login to A from an existing session; B requires strong, fresh step-up. B must evaluate the authentication result from the IdP against B's own policy rather than relying on application A's cookie.

Test in order:
1. Initiate authorization request bound with `state`/`nonce`/PKCE (per applicable flow).
2. Receive authorization response, enforce CSRF/mix-up defenses, and verify the code matches client/redirect.
3. Backend verifies ID token or equivalent: signature, issuer, audience, expiry, nonce, subject, and other protocol checks.
4. Interpret `amr`/`acr`/`auth_time` through a **governed and versioned mapping**.
5. Compare against the resource policy: required assurance, method, freshness window, and transaction binding requirements.
6. If unmet, deny sensitive access, trigger step-up, and re-verify the fresh response.

A token with a valid signature yet insufficient assurance must be treated as **authenticated-but-insufficient**, never granting access merely because authentication succeeded.

## 4. Claim and Freshness Test Matrix

| ID | Lab input | Check required |
| --- | --- | --- |
| S01 | `amr` reflects password only; policy requires MFA | Do not grant sensitive access |
| S02 | `amr` contains otp; policy requires phishing-resistant | Do not elevate to unproven assurance |
| S03 | `acr` missing or unmapped | Fail closed or handle explicitly by policy; never assume strong |
| S04 | `acr` has strong value, but token issuer mismatches trust config | Reject on trust failure |
| S05 | `auth_time` too old for freshness requirement | Demand fresh authentication/step-up |
| S06 | `auth_time` is fresh, yet method falls short | Still deny resources needing strong methods |
| S07 | `max_age=0` requested, yet IdP returns old session | Detect policy non-compliance |
| S08 | `prompt=none` with insufficient SSO session | Trigger required interaction or deny, never pass through |
| S09 | Token issued for client A used at client B | Reject on audience mismatch |
| S10 | Valid ID token, yet app session revoked | Do not resurrect revoked session |
| S11 | IdP alters `acr`/`amr` mapping | Catch mismatch; do not silently relax policy |
| S12 | Refresh token mints new token after policy tightened | Do not use stale claims to skip step-up |

Add tests for users switching accounts across tabs, newly linked federations, global logout, and browsers holding multiple sessions. Seeing a re-login page in the UI is insufficient evidence of assurance.

## 5. Example Policy Test Configuration

~~~yaml
resource_policies:
  ordinary_dashboard:
    accepted_assurance_contexts: [baseline_mfa]
    max_auth_age_seconds: 43200
  admin_action:
    accepted_assurance_contexts: [phishing_resistant_verified]
    max_auth_age_seconds: 300
    require_step_up: true
  transaction_approval:
    accepted_assurance_contexts: [phishing_resistant_verified]
    max_auth_age_seconds: 120
    require_transaction_binding: true
identity_provider_mapping:
  issuer: https://idp.example.test
  acr_to_assurance:
    urn:example:baseline: baseline_mfa
    urn:example:strong: phishing_resistant_verified
~~~

This is a sample fixture; URIs/TTLs/policies are for testing only. The "strong" mapping must be backed by IdP configuration and actual factors used; an `acr` string asserted by an IdP is insufficient if the IdP itself does not uphold that meaning.

## 6. Testing Freshness and Step-Up

Pin fixed timestamps in the test environment. Authenticate the user at T0, open app A at T0+2 minutes, then access operation B at T0+20 minutes when B's policy requires freshness under five minutes. Send a step-up request, verify B denies access prior to the fresh response, and compare the new `auth_time`/method/assurance.

Repeat with anomalies: IdP returns a new token while keeping the old `auth_time`, token from app A replayed to B, user cancels step-up, token refreshed without interaction, policy updated mid-flow, and SSO session terminated at the IdP. Judge results by server-side state in application B.

If `auth_time` tracks initial password login while MFA occurred later, establish a claim contract or timestamp check for the strong factor itself. Never assume a newly signed token means a factor was just exercised.

## 7. SAML and Multi-IdP Federation

For SAML, verify signature, `Issuer`, `AudienceRestriction`, `Recipient`, `InResponseTo`, `Conditions`/`NotBefore`/`NotOnOrAfter`, and `SubjectConfirmation` before interpreting `AuthnStatement`/`AuthnContext`. Never consume context values from an unverified assertion or untrusted source.

In multi-IdP federations, two providers might use identical labels with different policy meanings. Create tests with the same user across IdP X and IdP Y; application policies must map by **issuer**, never globally by `acr` string alone. Test account linking and subject claims when emails change to avoid misattributing assurance to another account.

## 8. Automated Testing, Monitoring, and Fail-Closed Behavior

The test harness should include a mock IdP or test tenant capable of minting ID tokens/assertions for both valid and intentionally malformed cases. Never use production private keys to sign test tokens. For every case, assert the API authorization decision, issued token/session count, policy version, audit event, `auth_time`, and correlation ID—not merely the HTTP status code.

When an IdP omits required claims, the application needs an explicit rule: request fresh interaction, apply another trusted policy mechanism, or deny sensitive access. Never default to `authenticated=true`. Assurance caches must be scoped by session/client/audience with TTLs and invalidation on revocation or policy tightening.

Monitor step-up failure rates, insufficient method rejections, missing claims, IdP errors, and denied sessions. Never log raw tokens or sensitive data; debugging can store token hashes/correlation IDs in a protected environment.

## 9. Exercises and PASS Gate

1. Given three mock ID tokens—a fresh password-only token, an old TOTP token, and a fresh passkey token—determine which are accepted by `baseline` vs. `admin_action` policies, explaining both method and freshness.
2. Design tests for a token with a valid signature but wrong audience, issuer, or nonce; prove the app rejects before evaluating `acr`.
3. Simulate an IdP returning a "strong" `acr` with a stale `auth_time`; specify fail-closed handling.
4. Write tests for refresh tokens and silent SSO after policy upgrades; ensure old assurance is not reused.
5. Compare equivalent checks across OIDC and SAML, noting fields that are conceptually close yet not identical.

**PASS gate:** every sensitive permission derives from verified authentication responses, issuer-scoped mappings are governed, assurance matches the actual method, freshness is measured from a meaningful timestamp, step-up genuinely executes, and no bypass exists via cache/token refresh/SSO.
