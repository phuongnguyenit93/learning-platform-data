# Inherence Factor

## 1. What Is an Inherence Factor?

An **inherence factor** is an authentication factor category based on inherent human characteristics, often phrased as **"something you are" — biological or behavioral traits**. Familiar examples include fingerprints, faces, and irises.

In an IAM system, that characteristic is typically processed by a biometric mechanism: capturing a sample, extracting features, and comparing against registered reference data. The result helps an authentication component decide whether to allow using an authenticator or continuing a transaction.

Three questions must be distinguished:

| Question | How Can Biometrics Participate? | What Is Not Automatically Proven |
|---|---|---|
| Is this the person who registered this characteristic? | Comparing a new sample against the reference | That person's legal identity |
| Does this person control the authenticator bound to the account? | Allowing use of a key or device after a local check | That all actions on the account are valid |
| What is this person allowed to do? | Providing evidence for authentication policy | Permissions on tenants, roles, or resources |

Therefore, "successful facial recognition" is not synonymous with "granted administrative permissions." Access decisions still belong to the authorization mechanism, such as RBAC or ABAC.

Biometrics are also not inherently an initial identity-proofing process. If someone enrolls their own fingerprint on a device holding someone else's credential, subsequent matches are meaningful only within that enrollment boundary. The quality of the linkage between account, device, and user is an essential part of the design.

## 2. Position Among Authentication Factor Categories

The three common categories are:

| Factor Category | Meaning | Examples |
|---|---|---|
| Knowledge | Something the user knows | Password, PIN used to activate an authenticator |
| Possession | Something the user controls | Security key, device holding an authentication key |
| Inherence | Characteristic of the user | Fingerprint, face, iris |

The number of interaction steps is not the number of factor categories. Scanning a fingerprint and then scanning a face still uses two methods within the inherence category; having two scans does not automatically make them two independent factor categories.

One physical authenticator can combine multiple factors. For example, a device holds a private key and requires a fingerprint match before using the key. The user performs one convenient gesture, yet the design can combine control of the authenticator with activation via a biometric characteristic.

Conversely, sending a face photo to an API does not by itself prove possession. You must examine what evidence binds the device, the captured sample, and the transaction, rather than counting the phone appearing in the user experience as a second factor.

Within the digital authentication scope of NIST SP 800-63B-4, biometrics are used together with a physical authenticator in MFA, a non-biometric authentication option must be available, and biometric data must be protected as sensitive personal information. That document also does not allow voice-based biometric comparison within that scope. Those are requirements of that specific framework, not a claim that all voice recognition systems serve the same purpose. [NIST SP 800-63B-4, Use of Biometrics](https://pages.nist.gov/800-63-4/sp800-63b.html#biometrics).

## 3. Characteristic Types and Usage Limits

### 3.1. Biological Characteristics

Methods can rely on fingerprint ridges, facial structure, irises, or other physical traits. They differ in sensors, capture conditions, cost, and usability.

For example:

- Fingerprints can be hard to capture when fingers are wet, injured, or when users must wear gloves.
- Faces depend on sensor capabilities, pose, and environmental conditions.
- Irises require appropriate capture procedures and hardware; you cannot infer from an ordinary eye photo that the system has a reliable comparison.

These are scenarios to test per product, not a conclusion that one method is always better than another.

### 3.2. Behavioral Characteristics

Keystroke dynamics, mouse movement patterns, or gait can be used as behavioral signals. In many designs, they support risk assessment or detecting deviations from history.

You should not automatically treat a behavioral score as a strong authentication factor equivalent to every other biometric mechanism. You must know what purpose the method was evaluated for, whether the user expresses authentication intent, and how anti-spoofing works.

For example, "the user is typing unusually" may prompt the system to require additional authentication. It is not enough to conclude the account was compromised, because the user may be using a new keyboard or have an injury.

## 4. From Biometric Sample to Matching Decision

A simplified pipeline can be described as follows:

```mermaid
flowchart LR
    C[Sensor captures sample] --> Q[Quality check]
    Q --> P[Feature extraction]
    P --> M[Compare with reference]
    R[Enrolled reference] --> M
    M --> S[Match score]
    S --> T[Apply threshold and policy]
    T --> D[Allow or deny next step]
```

Components do not necessarily run in the same place. What matters is knowing which boundaries are trusted and what data crosses those boundaries.

### Samples, Templates, and Credentials Are Not the Same Thing

| Concept | Role |
|---|---|
| Biometric sample | Data captured from a single measurement, such as a sensor image |
| Feature or template | Feature representation used for comparison |
| Matcher | Component that performs matching |
| Authenticator | Component or device participating in authentication per protocol |
| Credential | Data binding an account identity to authentication evidence, e.g., a registered public key |

In a public-key design, a fingerprint template is not the service's public-key credential. The template can remain inside a local protection boundary while the service holds the credential ID and public key.

A template should also not be viewed as "an image with sensitive information removed." It still represents user characteristics and must be protected according to the risks of the specific system. Simply changing the storage format does not remove data protection responsibilities.

### Why Not Simply Hash a Sample and Compare?

Two captures of the same finger rarely produce the exact same byte sequence. Rotation, pressure, noise, or the captured region can differ.

A conventional hash changes drastically when input changes; it does not provide the approximate comparison required for biometrics. Template protection schemes require specialized mechanisms and corresponding evaluation; you cannot replace them with a hash command and consider the problem solved.

## 5. Enrollment: Registering References and Binding Accounts

Enrollment is the stage of creating a reference for future comparisons. This process matters because a system can match very accurately against a reference registered for the wrong person.

A design process should clarify:

1. Who is permitted to enroll or change biometric characteristics?
2. How was the account or device authenticated prior to enrollment?
3. Does the sample meet minimum quality?
4. Where is the reference stored and how is it protected?
5. Does adding a new person or characteristic affect existing credentials?
6. What notifications do the user and responsible team receive?
7. Are fallback and recovery options ready?

### One Device Can Accept Multiple People

Personal devices may allow enrolling multiple fingerprints or multiple people knowing the same PIN. Thus, from a remote service's perspective, a device reporting user verification does not necessarily identify which finger or which natural person performed it.

For example, Lan and Minh can both unlock a tablet. If both can activate a credential for Lan's account, the service should not claim it uniquely verified Lan's identity via face simply from the success result.

In privileged administration environments, shared devices, shared OS accounts, and permissions to add biometrics must be evaluated. That problem cannot be solved with a single "enable fingerprint" checkbox.

### Device Biometric Enrollment Differs from Service Credential Registration

The two flows can be separate:

```text
Local biometric enrollment:
    Sensor -> create reference -> store within device boundary

Service credential registration:
    Authorized transaction -> create or bind key
    -> service stores public key and account association
```

Enrolling a new fingerprint does not automatically create a new account on every service. Conversely, adding a new credential to an account must be protected because it opens an additional access path to the account.

## 6. Local Matching and Centralized Matching

| Design Characteristic | Local Matching | Centralized Matching |
|---|---|---|
| Where comparison happens | On the device or within the authenticator boundary | On a service or backend system |
| Data the app service needs to receive | Can be only protocol evidence | May include samples, features, or results from a biometric service |
| Issues to evaluate | Protecting the device, matcher, keys, and activation mechanism | Capture path, data transmission, template store, processing rights |
| Blast radius if data is exposed | Depends on the compromised data and boundary | Can concentrate many profiles in one store |
| Operational constraints | Platform capabilities and fallback options | Service availability, quality, and data lifecycle |

You should not conclude "local is always safe" or "centralized is always wrong." You must evaluate purpose, anti-spoofing, privacy, risk level, and implementation.

However, if service login can be achieved with locally activated cryptographic credentials, collecting additional images or templates on the backend creates a different data-protection obligation. The design team must justify why collection is needed, who has access, and when data is deleted.

### A Login Flow Using Public Keys and Local Verification

```text
1. Service issues a challenge bound to the login transaction.
2. Client forwards the request to the appropriate authenticator.
3. Authenticator performs user verification per its capability and policy.
4. If permitted, authenticator uses the credential to generate evidence.
5. Service verifies protocol evidence and account association.
6. Service applies account status, session, and access policy.
```

In WebAuthn, biometric recognition is performed locally; biometric data is not sent to the relying party. User verification can use biometrics or a PIN; the UV flag does not by itself indicate the specific method. User presence also differs from user verification. [W3C WebAuthn, User Verification and Biometric Privacy](https://www.w3.org/TR/webauthn-3/#sctn-biometric-privacy).

This has an important consequence for IAM: a service can verify a credential and protocol result without knowing the user's face image or fingerprint sample. There is no need to build an "upload fingerprint to log in" API just because the device UI displays a fingerprint scan prompt.

## 7. Approximate Matching and Error Types

Biometrics typically produce a match score rather than an exact equality check like comparing two character strings. The system uses a threshold to decide acceptance or rejection.

Suppose a matcher produces a similarity score where higher scores mean closer similarity:

```text
accept match if similarity_score >= threshold
```

This is an illustrative model. A product may use a distance score with the opposite comparison direction, or make internal decisions without exposing scores.

### 7.1. False Match Rate — FMR

FMR describes the rate of comparisons between samples from different people that the matcher nevertheless accepts as a match:

```text
FMR = number of different-person comparisons falsely accepted
      / total different-person comparisons evaluated
```

Hypothetical example: out of 100,000 different-person comparisons, 4 are falsely accepted. The FMR on that test set is 0.004%.

That figure does not mean the probability of an arbitrary account being compromised is 0.004%. An actual attack also involves sample selection, attempt limits, sensor spoofing, device protections, and the full protocol.

### 7.2. False Non-Match Rate — FNMR

FNMR describes the rate of comparisons from the same person that are concluded to be non-matches:

```text
FNMR = number of same-person comparisons falsely rejected
       / total same-person comparisons evaluated
```

Hypothetical example: 600 out of 20,000 same-person comparisons are rejected. The FNMR on that test set is 3%.

Legitimate users who are rejected may have to retry or switch methods. If many users experience this, support costs and pressure on recovery paths will increase.

### 7.3. Do Not Lump Every Error Into Matcher Error

You must separate:

| Incident Type | Example | Operational Meaning |
|---|---|---|
| Failure to enroll | Cannot capture a reference meeting requirements | User needs another method from the start |
| Failure to acquire sample | Sensor cannot read finger | A comparison may not even have occurred |
| False non-match | Matcher rejects same-person sample | Related to FNMR under evaluation conditions |
| Blocked by protection | Exceeded attempt limits or temporarily locked | Policy or authenticator decision |
| Protocol error | Expired challenge, invalid signature | Not a biometric error |
| Access error | Account locked or lost membership | Not resolved by re-scanning |

Terms like false acceptance rate and false rejection rate may be used at a system or transaction scope in evaluation reports. Do not assume they are always synonymous with per-comparison FMR/FNMR; check the definitions and denominators of the specific report.

### 7.4. Thresholds Involve Trade-Offs

Given the same matcher, data, and similarity scoring method, raising the threshold generally makes acceptance stricter: it may reduce false matches while increasing false rejections. It must be evaluated under real usage conditions, not just a favorable demo set.

A useful quality report should specify:

- Acquisition method and hardware.
- Environmental conditions and sample quality.
- Test definitions, denominators, and sample counts.
- Evaluated thresholds or configurations.
- Covered user groups and usage scenarios.
- Uncertainty bounds of the results.

If no errors are observed in a small test set, you cannot infer that the system has zero error probability. Nor can you directly compare similarity scores from two products if they do not share the same scale and evaluation methodology.

### 7.5. 1:1 Verification Differs from 1:N Identification

In verification, the system compares a new sample against the reference of a designated identity. In identification, the system searches across many references to return matching candidates.

Logging into a specific account is usually closer to verification, whereas searching for a person in an image database is a different problem. Do not take 1:1 test results and claim equivalent 1:N performance; database scale, number of comparisons, and decision rules must all be considered.

## 8. Biometric Traits Are Not Secrets That Can Be Kept Completely Hidden

Faces are visible in everyday life, photos can be shared, and fingerprints can be left on surfaces. That does not mean every observation is enough to defeat a specific system, but it shows biometrics should not be designed like a password that only the user knows.

An exposed password can be replaced with a new string. A user cannot replace their face or set of fingerprints the same way.

Therefore, incident response must distinguish:

- Revoking the service's credential or authentication key.
- Removing an authenticator bound to the account.
- Deleting or re-enrolling references in the biometric system.
- Assessing the impact of exposed biometric data.

Re-enrolling can change a template or binding relationship, but it does not make leaked images or traits disappear. If using revocable template transformation or protection technologies, evaluate that specific mechanism; do not assume every template can be "rotated" like an API key.

## 9. Anti-Spoofing Requires Protecting the Entire Capture Path

### Presentation Attacks and PAD

A presentation attack is presenting a fake object or fabricated data to a capture interface to be recognized as a legitimate person. Presentation Attack Detection — PAD — is the set of measures for detecting such presentations.

PAD can be a necessary layer of defense, but a "has liveness" label is insufficient to evaluate an entire system. You need to know which modalities were tested, under what conditions, and with what limitations.

Things to check:

- Does the sample source truly come from a trusted sensor?
- Can an untrusted client modify the PAD result?
- Can old samples or results be replayed in a new transaction?
- Are the matcher and key-holding component properly bound together?
- Are retry limits and temporary lockouts enforced in the right place?

### Injection Differs from Sensor Presentation

If an attacker injects data after the sensor or directly alters processing results, checking only what appears in front of the camera is insufficient. The design must protect both the data pipeline and component boundaries.

Similarly, a client sending JSON like this does not produce trustworthy evidence:

```json
{
  "accountId": "user-123",
  "biometricPassed": true
}
```

The server cannot treat a client-sent boolean as an authentication result simply because the screen just played a face-scan animation. Protocol evidence from a trusted component, bound to the transaction and account, is required.

### "Deepfake" Is Not a Substitute for a Threat Model

Synthetic images or audio are a source of risk, but security requirements need to be more specific than "anti-deepfake." You must identify the inputs, verifying components, types of evidence, and evaluated attack scope.

Do not use one successful spoofing demo to infer every device is trivially bypassed; nor use one successful anti-spoofing demo to declare a system unattackable.

## 10. Inherence Factors Do Not Automatically Provide Phishing Resistance

Users can be tricked into performing a biometric action inside an improper flow. Protection also depends on the protocol and which service the evidence is bound to.

For example:

- A fake page asking to submit a face photo does not have the same properties as using a credential scoped to a single relying party.
- A compromised app may try to use a valid session after the user unlocks it.
- A successful scan does not by itself prove the user understood or approved a specific money transfer transaction.

You must separate **user verification**, **authentication intent**, and **action approval**. A camera seeing a face while the user is reading the screen is not enough to show they actively want to log in or change permissions.

If the system requires fresh authentication for a sensitive operation, the server must initiate and verify an appropriate transaction. Do not rely solely on a frontend variable like `recentFaceCheck=true` or a session created hours ago.

## 11. Privacy and Data Lifecycle

A design using biometrics must clearly answer:

1. Does the service actually need to capture or store biometric data?
2. Where are raw samples, templates, and metadata kept?
3. Who has permission to read, use, export, or delete the data?
4. Is the data used only for authentication or also for other purposes?
5. When a user leaves the organization or deletes their account, how are copies handled?
6. What option exists for people who cannot or do not wish to use this method?

Those decisions depend on organizational purpose and applicable requirements. You should not claim a mechanism is legally compliant solely because data is encrypted or the user clicked agree.

### Data Minimization in IAM

If a service only needs to verify cryptographic evidence, do not place biometric samples into login logs, analytics, or support tickets.

An event may only need:

```text
principalId
credentialReference
authenticationTransactionId
authenticatorCategory
userVerificationResult
authenticationTime
policyDecision
reasonCode
```

Even these fields need appropriate access controls and retention periods. `userVerificationResult` must record only verified evidence; do not turn it into `fingerprintVerified` when the service does not know the actual method.

Credentials, public keys, and device references have a different meaning from biometric samples. Classifying data properly avoids both mistakes: over-collection and assuming reference data carries no sensitivity.

## 12. Fallback and Recovery Are Part of the Protection Level

A biometric method can become unusable due to physical changes, sensor failure, device loss, or environmental conditions. Alternative paths must be designed upfront.

Fallback in authentication usually means using another registered method accepted by policy. Account recovery is the process of restoring access when normal methods are no longer available. These two flows should not be collapsed into "skip biometrics."

| Scenario | Handling to Design | What to Avoid |
|---|---|---|
| Unable to read fingerprint | Accepted alternative method | Lowering the threshold for all users |
| Device lost | Revoke related credential, use backup authenticator or recovery | Treating face data as a way to replace a key |
| User injured | Appropriate accessibility mechanism while preserving assurance requirements | Forcing unlimited retries or permanent lockouts |
| Suspected unauthorized biometric enrollment | Inspect device, credentials, and account activity | Merely asking for a re-scan |
| Credential revoked | Block at the authentication system | Allowing login because the matcher still reports a match |

An overly easy recovery path can lower the protection level of the entire account. For example, requiring a strong authenticator at login while allowing resets based only on easily found personal data creates a weaker access path.

Do not solve false non-matches by letting support staff manually mark "face verified" and create an admin session. A process with clear authority, evidence, limits, and auditability is needed.

## 13. Applying This in an IAM Application

Suppose an admin portal uses a device-activated public-key credential. The portal collects neither images nor templates. Policy requires user verification and sufficiently fresh login evidence to change roles.

The following snippet only illustrates separation of responsibilities; API names are pseudocode, not a directly usable Java library:

```java
ValidatedAssertion proof =
        webAuthnVerifier.verifyAndConsumeTransaction(
                response, expectedTransaction);

if (!proof.userVerificationSatisfied()) {
    return deny("USER_VERIFICATION_REQUIRED");
}

Account account = accounts.findByCredential(proof.credentialId());

if (account == null || !account.isActive()) {
    return deny("ACCOUNT_NOT_ACTIVE");
}

if (!authenticationPolicy.accepts(proof, account, requestedAction)) {
    return deny("AUTHENTICATION_POLICY_NOT_MET");
}

return authorization.decide(
        account.id(), requestedAction, targetResource);
```

`verifyAndConsumeTransaction` here represents full protocol verification by a maintained component, including binding of challenge, origin/RP, credential, and corresponding evidence. It is not a single standalone signature check.

`userVerificationSatisfied` is a conclusion based on policy and established trust, not merely reading an arbitrary client-declared flag. If the service needs specific requirements about the authenticator or method, appropriate evidence and support are required; do not infer "fingerprint was used" from a UV result.

Tasks still required after authentication:

- Check account and credential status.
- Check tenant membership.
- Apply roles, attributes, and permissions on resources.
- Manage sessions, lifetimes, and step-up authentication requirements.
- Revoke permissions and credentials over their lifecycle.
- Write audit logs at an appropriate level of detail.

The inherence factor addresses part of authentication evidence; it does not replace the remaining IAM components.

## 14. Common Misconceptions

| Misconception | More Accurate Understanding |
|---|---|
| "A fingerprint is a password that cannot be exposed" | Biometric traits are not secrets that can be rotated like passwords |
| "Two face scans equal MFA" | The number of scans does not create two factor categories |
| "UV present means a face was used" | UV can be satisfied by another method |
| "Touching a key is always user verification" | A touch may prove only user presence |
| "Backend must store fingerprints to support fingerprint login" | A local design may send only protocol evidence |
| "A hashed template is no longer sensitive" | Template protection cannot be inferred from a hash label |
| "The false match rate is the probability of being hacked" | Matcher error rates are only part of the threat model |
| "If biometrics pass, grant back revoked permissions" | Permissions depend on account status and current policy |
| "Unlocking the phone means logged into all apps" | Each app still has its own credentials, sessions, and policies |
| "Seeing a face means the user approves the action" | Intent and transaction-bound approval must be established |

## 15. Scenario-Based Self-Check

**Scenario 1 — Adding a fingerprint on a shared device.** A machine allows two employees to unlock it, while an application credential is bound to one account. Determine who can activate the credential and what the server actually knows. Do not start from the assumption that one credential always corresponds uniquely to one person who can unlock the device.

**Scenario 2 — Lost membership while biometrics still work.** A user left tenant Alpha, yet the device still matches their fingerprint successfully. The right outcome is that the device can complete the local check, but the service must deny Alpha permissions per authoritative state.

**Scenario 3 — Matcher reports non-match due to injury.** Determine whether this is a sample-acquisition failure, a matching failure, or an attempt-limit lock. Then use an appropriate fallback method. Do not weaken system-wide policy just to solve one case.

**Scenario 4 — Service receives the UV flag.** What can be concluded about the method, freshness, and actor? Distinguish protocol evidence, authenticator policy, and data the service is not provided.

**Scenario 5 — Template store breach.** List what needs to be revoked, which data needs assessment, and which systems are affected. Do not treat re-issuing public-key credentials as erasing the impact of exposed biometric data.

A good way to evaluate a design is always to ask: which trait is used, where matching happens, who protects the reference, how the result is bound to the transaction, and what valid access paths users have when this method is unavailable. Answering those questions clearly helps apply inherence factors with appropriate trust and scope.
