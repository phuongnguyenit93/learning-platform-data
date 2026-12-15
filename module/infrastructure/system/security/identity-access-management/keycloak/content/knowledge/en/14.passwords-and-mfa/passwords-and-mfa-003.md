# TOTP, HOTP, and OTP policy

A six-digit code can change after each time interval or after each time a device generates a code. Those two approaches correspond to TOTP and HOTP. Both rely on a shared secret, but differ in the input that makes the code change and how the server stays synchronized with the device.

In Keycloak, choosing the OTP type is only part of the design. You must align the algorithm, number of digits, acceptance window, replay prevention, attempt limits, credential enrollment, and where OTP is required in the authentication flow.

This lesson explains these mechanisms and operational decisions in the context of a centralized identity management platform, applicable across application types and integration languages.

## 1. An OTP is a short output derived from a long secret

OTP stands for one-time password. With HOTP and TOTP, the device and verifier possess the information needed to compute the same code without sending the secret on every login.

Main components:

| Component | Role |
|---|---|
| Secret `K` | Shared secret key of the credential |
| Moving factor | Value causing codes to change: a counter or time step |
| HMAC | Computes an authentication value from the secret and moving factor |
| Truncation | Extracts a numeric value from the result |
| Number of digits `d` | Determines displayed code length |

The code the user types is a short output, not the secret. Knowing one code does not mean knowing the entire secret; conversely, possessing the secret enables generating corresponding codes for many authentications until the credential is replaced or revoked.

That is why OTP enrollment QR codes and secret strings must be protected like long-term credentials. A screenshot of a QR code can allow someone else to clone the OTP method.

### OTP does not mean every one-time code

TOTP/HOTP codes are computed from a secret by a generator and verifier. Codes sent via email or SMS may use an entirely different issuance, storage, and verification mechanism. Do not apply TOTP/HOTP counter or time-sync rules to every kind of code merely because they are all called OTPs.

## 2. HOTP: code changing by counter

HOTP uses a counter `C` as its moving factor. Conceptually:

```text
HOTP(K, C, d) = extract d digits from HMAC result and dynamic truncation
```

In the original RFC 4226 HOTP specification, the algorithm uses HMAC-SHA-1 and the counter is encoded according to the standard's rules. Do not substitute an arbitrary concatenation like `SHA1(secret + counter)`. [RFC 4226 on HOTP](https://www.rfc-editor.org/rfc/rfc4226.html).

The generator device and server must track matching counter positions. If the device generates extra codes without the user logging in, the device's counter can move ahead of the server.

```text
Device: C = 41 → code generated
        C = 42 → code generated but unused
        C = 43 → user submits code

Server: expects next position from stored counter state
        must search within allowed window and resynchronize after match
```

An HOTP implementation needs:

1. A bounded look-ahead range to handle devices moving ahead.
2. Updating the counter state after successful verification.
3. Preventing acceptance of already-consumed codes outside policy.
4. Concurrency handling so two requests cannot use the same stale state to produce unintended outcomes.

HOTP does not rely on a clock for its moving factor. However, an unconsumed code does not automatically expire after 30 seconds like TOTP. Login session limits or other policies may still invalidate a specific request.

### Standard verification example

With a test secret consisting of the ASCII bytes of `12345678901234567890`, HMAC-SHA-1, and six digits:

| Counter | HOTP |
|---:|---|
| 0 | `755224` |
| 1 | `287082` |
| 2 | `359152` |

These are public values from the RFC test vectors, used only to verify implementations. Never use this secret for real accounts. [RFC 4226 test vectors](https://www.rfc-editor.org/rfc/rfc4226.html).

## 3. TOTP: using time steps as the counter

TOTP builds on HOTP but derives the moving factor from time:

```text
T = floor((UnixTime - T0) / X)
TOTP = HOTP(K, T)
```

Where:

- `UnixTime` is the current time in seconds since the Unix epoch.
- `T0` is the start epoch.
- `X` is the length of one time step in seconds.
- `floor` rounds down to an integer.

RFC 6238 specifies a default 30-second step and permits HMAC family algorithms matching an agreed profile. Both device and verifier must use the same parameters. [RFC 6238 on TOTP](https://www.rfc-editor.org/rfc/rfc6238.html).

Example with `T0 = 0`, `X = 30`:

```text
UnixTime = 59  → T = 1
UnixTime = 60  → T = 2
UnixTime = 89  → T = 2
UnixTime = 90  → T = 3
```

Within the same time step, the output for the same credential is identical. That is a property of code generation; it does not mean the server must accept the same code multiple times.

```mermaid
flowchart LR
    Time[Unix time] --> Step[Compute time step T]
    Secret[Credential secret K] --> HMAC[HMAC and truncation]
    Step --> HMAC
    HMAC --> OTP[d-digit code]
```

TOTP uses absolute time, not display-timezone clock strings. Changing a UI clock format will not fix a device with skewed system time.

## 4. Comparing TOTP and HOTP by management concerns

| Criterion | TOTP | HOTP |
|---|---|---|
| Moving factor | Time step | Counter |
| Common cause of drift | Clock skew or entry/transmission delay | Device generating extra unused codes |
| Primary sync state | Time and window policy | Stored and updated counter |
| When does the code change? | Upon entering a new time step | As the generator's counter advances |
| Code lifetime | Bounded by time and policy | Depends on counter, consumption, and related policy |
| What to test in a cluster | Clocks, window, replay prevention | Atomic counter updates and synchronization |
| User experience | Must enter within accepted time range | No rush against a short time step |

Do not judge security solely by the label TOTP or HOTP. An overly wide window, unlimited guessing attempts, leaked secrets, or weak recovery can undermine either one.

TOTP is often convenient with common authenticator apps because users do not manually sync counters. HOTP can fit specific devices and counter-based workflows, provided that state is managed deliberately.

## 5. OTP policy in Keycloak

The realm's OTP policy controls the parameters used for configuring and verifying OTPs according to supported features. Keycloak documentation describes fields such as OTP type, hash algorithm, number of digits, look-around window, period for TOTP, and initial counter for HOTP. [OTP Policy in Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

| Field or config group | Decision to understand |
|---|---|
| OTP Type | Use TOTP or HOTP |
| OTP hash algorithm | HMAC algorithm compatible between generator and verifier |
| Number of digits | Length of code user enters |
| Look around window | Range of moving factors tried during verification |
| OTP token period | TOTP time step length |
| Initial counter | Starting counter for HOTP |
| Reusable code, when supported by version | Whether to accept a TOTP code again within the window |

UI and supported values can vary by version. Check against your deployed Keycloak version, generator apps, and users' actual credentials.

### Algorithms must be compatible

Options like SHA1, SHA256, or SHA512 in this context specify the hash family used with OTP HMAC. They do not mean hashing a secret like a password and taking digits.

Do not assume every OTP generator or device implements every option shown in the server UI. When changing algorithms, test enrollment, generation, verification, and recovery across the generators your organization actually supports.

Short output length and attempt limits remain the direct drivers of online code guessing. Changing the hash algorithm without managing those factors does not solve guessing risk.

### Policy is not a remote update to generators

Changing the period or digit count in a realm does not update settings already stored in users' devices. You must know which parameters existing credentials hold, how server changes apply, and whether re-enrollment is needed.

Therefore, any policy change affecting interoperability requires testing both old and new credentials, a transition plan, and a recovery path—not just checking one newly enrolled account.

## 6. TOTP window: usability vs. number of accepted codes

If device and server are perfectly synchronized, only the current time step would need checking. In practice, users may start typing near a rollover boundary or device clocks may drift slightly.

An acceptance window checking neighboring steps reduces false rejections. Example with symmetric window `w = 1`:

```text
Server is at step T = 100
Candidate steps checked: 99, 100, 101
```

With a 30-second period, that covers three candidate time steps. Keycloak documentation uses a window of 1 as an example spanning three time intervals. However, do not interpret this as "every code always remains valid for exactly 90 seconds from when the user sees it." Remaining acceptance time depends on position within the step, clock skew, and whether it has been used.

### Impact on guessing

A six-digit code has one million possible values; an eight-digit code has one hundred million. If the server checks multiple moving factors simultaneously, multiple outputs may be accepted on a single attempt.

A simple estimate of random single-attempt guess probability is:

```text
distinct candidate outputs / 10^d
```

Checking three distinct six-digit outputs gives roughly `3 / 1,000,000` for a random guess. This is only an illustrative model; reuse, output collisions, attempt limits, and other controls alter the real risk.

A wider window increases tolerance for drift but also widens the set of codes a guess can match. When multiple users report invalid OTPs, check clocks, parameters, and latency before widening the realm-wide window.

## 7. HOTP window and counter synchronization

With HOTP, the common issue is the generator advancing ahead of the server—for example, a user presses the generate button several times and submits only the last code.

The server can search within a permitted counter range. Once a code matches at an eligible counter, state must advance past the accepted code according to the implementation's mechanism.

```text
Server expects: counter 20
Device sends code at counter 23
Does the window cover 23?
  Yes → can verify and synchronize per policy
  No  → requires appropriate resync or recovery workflow
```

Do not widen the window excessively as a substitute for counter management. It increases checked codes and verification cost while masking provisioning or device-usage issues.

In multi-node environments, test two concurrent requests submitting the same HOTP code. Counter updates must take effect consistently. If two nodes both read the old counter and both accept a code, single-use guarantees may fail.

Do not arbitrarily roll a counter backward to make an old code work. Credential resync and revocation operations must follow supported procedures with verification of the requester.

## 8. Identical generated codes do not mean reuse is allowed

With TOTP, opening an app twice in the same time step displays the same code. The server can still reject the second entry after the code has been used successfully.

Current Keycloak documentation includes a Reusable code option and states reuse is disabled by default unless enabled by an administrator. Therefore, do not treat the old claim "TOTP is always stateless and always reusable within a period" as a universal rule. [Keycloak TOTP configuration](https://www.keycloak.org/docs/latest/server_admin/index.html).

Distinguish between:

```text
Code generation:
  K and T unchanged → output can be identical

Code acceptance:
  also depends on window, used state,
  account, session, and verifier policy
```

If a user logs in consecutively at two places and the code still on screen was already consumed, UX may require waiting for the next code. Do not enable reuse merely to mask a symptom without evaluating anti-replay policy.

NIST SP 800-63B-4 requires verifiers to accept an OTP only once within its validity period to prevent replay, while also limiting failed attempts. If your deployment must meet this criterion, actual configuration and behavior must be verified accordingly. [NIST OTP guidance](https://pages.nist.gov/800-63-4/sp800-63b.html).

## 9. Credential enrollment and requiring OTP at login

An OTP policy defines how OTP works. It does not prove every user is required to provide OTP on every login path.

There are two separate responsibilities:

1. **Enrollment**: generate secret, provision the generator, verify setup, and store the credential via Keycloak mechanisms.
2. **Authentication**: flow requires the user to prove possession with an OTP credential per policy.

```mermaid
flowchart TB
    Policy[OTP Policy] --> Enroll[Configure OTP process]
    Enroll --> Credential[Credential bound to account]
    Credential --> Verify[OTP Form in appropriate flow]
    Flow[Flow requirements and branches] --> Verify
    Verify --> Result[Authentication outcome]
```

A user without OTP may be routed to enrollment, skipped in a Conditional group, or rejected depending on design. Make an intentional choice and test it; do not infer behavior merely because the realm has an OTP Policy.

Self-enrolling a new OTP right after entering a password does not prove prior possession of that factor. If sensitive clients require a pre-provisioned factor, design onboarding and authentication policies accordingly.

SSO must also be evaluated separately. A Cookie branch can reuse a session without showing the OTP Form on a new visit. MFA requirements, authentication recency, or step-up must be expressed through appropriate mechanisms, not merely by OTP's presence in one branch.

## 10. Protecting secrets and device replacement procedures

The verifier needs the secret or access to use the secret to compute OTP outputs. It cannot be treated like a password stored as a one-way hash while still computing TOTP/HOTP via the same mechanism.

Layers to review include:

- Access controls on credential stores and databases.
- Protection of backups, exports, support tools, and test environments.
- TLS channels during enrollment and code submission.
- Avoiding logging secrets, QR codes, OTP codes, or sensitive data in URLs or telemetry.
- Sync or backup policies of authenticator apps.
- Revocation procedures when a device is lost or a secret is suspected copied.

Do not assume a specific encryption layer exists merely because Keycloak manages the credential. Verify actual protection mechanisms in your deployment and actual access boundaries.

### One secret on two devices is still a cloned credential

If the same secret is imported into two generators, both can produce the same code sequence under the same parameters. That does not automatically create two independently revocable credentials.

When per-device management is needed, examine multi-credential enrollment and credential identifiers per supported features. If a shared secret is exposed, deleting the app on one device does not stop other copies from generating codes.

### Recovery must not become MFA bypass

Losing an OTP requires a designed recovery path: a pre-issued fallback method, an appropriate verification procedure, or credential administration per organizational policy.

Do not simply delete OTP and let password entry self-issue a new factor in every case without evaluating evidence. Factor replacement procedures must be properly protected because they govern who gets to bind a new secret to an account.

## 11. Attempt limits and phishing-resistance boundaries

OTP has short outputs, requiring online guessing controls. An operational policy must include attempt limits, wait intervals, appropriate lockout mechanisms, and failure visibility. Do not limit solely by IP, as many sources can target one account while many legitimate users share one network address.

If using Keycloak's brute-force detection, verify it is enabled and applies across relevant authentication paths. Test with lab accounts having known thresholds to distinguish wrong codes, temporary lockouts, and synchronization errors.

Manually entered OTPs also do not inherently resist phishing. A fake site can capture the code and relay it in real time to the real service. Short windows and single-use checks narrow some opportunities but do not bind the code to the specific origin or action the user believes they are authenticating.

NIST classifies OTP as non-phishing-resistant. When protection requires binding to the authentication provider, evaluate appropriate methods like WebAuthn alongside system usage policies. [OTP and phishing resistance per NIST](https://pages.nist.gov/800-63-4/sp800-63b.html).

Do not confuse offline code generation on a phone with OAuth offline access. A TOTP/HOTP generator works without network connectivity, yet the user still must submit proof to Keycloak for the system to verify the login.

## 12. Reproducible OTP policy testing

| Test case | Result to verify |
|---|---|
| Valid TOTP mid-step | Accepted when other conditions are valid |
| Submitted near step boundary | Handled according to configured window |
| Clock skew inside and outside window | Accepted or rejected within expected bounds |
| Same TOTP code after success | Behavior matches reuse policy |
| HOTP ahead by a few counters | Synchronizes within allowed range |
| HOTP beyond window | Does not search unboundedly |
| Two concurrent requests with one code | Does not violate single-use policy |
| Code with leading zero | Leading digit not stripped by integer parsing in UI |
| Mismatched algorithm, digits, or period | Rejected and diagnosable |
| Old credentials after policy change | Compatible outcome or defined migration path |
| User without OTP | Enrolls, skips, or rejected per flow policy |
| Multiple wrong attempts | Attempt limits and lockout states behave as designed |
| Lost device or revoked credential | Codes from old secret are no longer unintentionally accepted |
| Active SSO session | MFA/step-up requirement not misinferred from form absence |

For TOTP, tests must control time or record exact time steps. Typing a code near the end of a cycle can be flaky without accounting for transit time and acceptance windows.

For HOTP, restore counter fixtures properly after each case. Do not reuse test data whose counter has advanced and compare against initial expectations.

With multiple nodes, run replay and synchronization tests across different nodes. Also check clocks and state propagation instead of testing sequentially over one sticky connection.

## 13. Diagnosing when users report codes are always wrong

Check in order:

1. Confirm the right account and right credential in the generator.
2. Confirm TOTP vs. HOTP to avoid type mismatch.
3. Check system time for TOTP or counter state for HOTP.
4. Compare algorithm, digits, and period of the actual credential.
5. Check whether the code was already used, window bounds, and attempt-limit state.
6. Check if the credential was revoked, replaced, or affected by policy changes.
7. Inspect authentication session or flow errors before blaming OTP math.

Do not ask users to send QR images or secrets for support convenience. Diagnostic evidence should be credential type, non-secret settings, timestamps, sanitized error codes, and authentication path details.

A solid OTP policy coordinates three parts: generator and Keycloak agree on parameters, the flow requires proof from the right subjects, and operations controls secrets, replay, guessing attempts, and recovery. TOTP and HOTP are code-generation mechanisms; MFA effectiveness still depends on how those parts assemble into a complete authentication lifecycle.