# Malware assisted attacker

In the **Recovery Threat Model** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, a **malware assisted attacker** is an adversary who leverages malware or a compromised component on a device to assist in attacking the recovery flow. Instead of merely guessing passwords from outside, the adversary can observe secrets, use existing sessions, or interfere with parts of operations the user believes are secure.

This model is especially important when recovering after losing a password, MFA, passkey, or authentication device. If the user performs the entire process within a still-compromised environment, the new password and new recovery secrets may immediately fall back into the adversary's hands. The flow reports success, yet control of the account has not truly been regained.

This lesson focuses on identifying adversary capabilities, trust boundaries, and defensive control choices. Knowing how to build malware is not required to analyze these weaknesses.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish typical remote attacks from attacks assisted by malicious components on a device.
- Describe the assets in a recovery flow that can be observed, used, or altered.
- Explain why MFA, single-use tokens, HTTPS, and familiar devices have limits against this threat model.
- Design a recovery path that reduces reliance on an environment suspected of compromise.
- Combine evidence, permission scope, transaction state, and session revocation to reduce the adversary's ability to maintain access.
- State clearly what the service can verify and what it cannot guarantee about device cleanliness.

## 2. Adversary capabilities must be described specifically

Avoid a single blanket assumption that "if there is malware, the adversary can do anything." Capabilities depend on the compromised component, its permissions, the platform, and credential protection mechanisms.

| Affected environment | Capabilities to evaluate per actual privileges | Bounds to maintain when reasoning |
| --- | --- | --- |
| Malicious browser extension | Read or modify page content within granted permissions; observe in-page actions | Do not assume access to every origin, every cookie, or the entire OS |
| Malicious process in OS user account | Observe input, read certain files or app data if permissions allow | May be restricted by platform isolation, encryption, and protections |
| High-privilege device compromise | Deeper interference into apps, UI, and session data | Do not infer all hardware-backed keys can be exported as secrets |
| Malicious mobile app with sensitive permissions | Observe notifications, screen content, or assist actions if OS and permissions permit | Do not assume every app can read OTPs or other apps' data |
| Compromised browser or browser profile | Use login context, observe recovery steps, or influence requests | Distinguish capability to read secrets from capability to act |

An adversary unable to export a private key can still cause harm if they control an authenticated session or trick the user into performing an unintended signing operation. Conversely, one should not claim every passkey is stolen merely because a malicious component appeared in a browser.

### Three capability types to distinguish

- **Observation:** reading displayed data, input, or secrets within access scope.
- **Action:** using a session, invoking functions, or driving actions within an authorized context.
- **Interference:** altering data, delivery destinations, UI content, or action intent received by the server.

An adversary may possess only a subset of these three categories. The clearer the threat model, the better grounded the controls and the less unnecessary friction imposed on users.

## 3. Notable assets in the recovery flow

| Asset | Why valuable to the adversary | Consequences to consider |
| --- | --- | --- |
| Recovery link or token | May carry authority to continue a transaction | Adversary exchanges token for authority ahead of the user or hijacks the next step |
| OTPs and backup recovery codes | May be evidence accepted by policy | Codes used without authorization, even with short lifetimes |
| Session cookies and refresh tokens | Allow access without re-entering all factors | Continued access after the user changes the password |
| New password | Created while the user tries to regain control | Adversary immediately knows the newly changed credential |
| TOTP setup secrets or new backup codes | Establish long-term authentication or recovery paths | Both parties hold a secret the user thinks only they know |
| Authenticator enrollment authority | Allows binding a new authentication method | Adversary adds their key without needing the existing key |
| Approved recovery decision | May grant authority to perform sensitive changes | A valid verification step used for an out-of-scope action |
| Profile info and transaction history | Can be used to persuade support | Adversary answers questions accurately using data read on the device |

Assets are not limited to copyable secret strings. **The ability to perform actions inside an authorized session** is also an asset. This is why a control that only prevents reading cookies may fail to stop all actions inside a controlled browser.

## 4. Typical attack chain

A generalized chain may look like this:

```mermaid
flowchart TD
    M[Malicious component with privileges on device] --> O[Observe secrets or recovery actions]
    M --> S[Use existing session context]
    O --> G[Obtain authority to continue transaction]
    S --> G
    G --> C[Request credential change or add authenticator]
    C --> P[Create adversary-controlled access path]
    P --> R[Continue access after user believes recovery succeeded]
```

This is an analytical model, not an assertion that every step succeeds on every platform. For instance, if the API requires independent evidence and does not allow an existing session to enroll new factors on its own, the chain may be blocked at the credential-change step.

### 4.1. Before recovery

The adversary may already hold a session, know the password, or read data used as verification answers. They may also have modified the recovery channel before the user noticed the incident.

Therefore, the channel "currently recorded on the profile" does not always mean a channel validly established prior to account compromise. Change history and incident context can affect the choice of recovery basis.

### 4.2. During recovery

The user opens links, enters codes, sets a password, and configures new factors. This is a window where multiple secrets or sensitive privileges pass through a single environment. Malware can assist the adversary in observing or using those privileges according to its actual capabilities.

With only a single-use token, the adversary can still be the party that uses it successfully first. Single-use bounds the number of uses; it does not by itself distinguish who the legitimate user is.

### 4.3. After recovery

The adversary may continue holding old sessions, refresh tokens, a new authenticator, or secrets the user just created on the compromised device. They do not necessarily have to repeat the entire recovery chain.

The model must consider persistence after changes, rather than treating password change as the endpoint of analysis.

## 5. Trust boundaries commonly misunderstood

### 5.1. A legitimate browser does not mean legitimate intent

The server may receive a request from the right browser, with valid cookies and anti-CSRF tokens. This helps against corresponding attack models, but it does not prove the user actually intended the action's content if the execution environment was tampered with.

A component with privileges inside the application context can operate outside the assumptions of cross-site request protections. Hence, CSRF checks do not replace verification and action-binding requirements in recovery transactions.

### 5.2. Two channels on the same environment can fail together

Email and an authenticator app are functionally two distinct channels. Yet if both are used on a device where the adversary has corresponding observation capability, they may not provide the independence the design expects.

Similarly, sending a second code to a notification on the same device may not substantially raise trust under a compromised-device assumption. Dependencies on the device, synced accounts, and actual access rights must be documented.

### 5.3. A familiar device can be a compromised device

Matching IPs, device identification cookies, or usage history can lower suspicion in some contexts. With malware on a familiar device, those very indicators can appear in the adversary's requests.

A "familiar device" score must not be used to waive mandatory evidence for actions like removing MFA or changing recovery channels. At the same time, a new device does not by itself prove fraud: the legitimate account owner may be trying to avoid a device suspected of compromise.
