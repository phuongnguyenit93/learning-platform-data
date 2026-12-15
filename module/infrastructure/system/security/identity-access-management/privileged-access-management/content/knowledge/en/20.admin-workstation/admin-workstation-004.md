# MFA on Admin Workstations

## 1. Objectives of protecting the admin workstation

An admin workstation is a device used to perform sensitive administrative work. In a Privileged Access Management (PAM) system, it is the starting point for many sessions to the vault, PAM portal, cloud platforms, and critical servers.

MFA on an admin workstation is not merely adding a prompt when opening a browser. One must define the authentication method at each point: device sign-in, accessing identity services, entering PAM, activating privileges, and opening administrative sessions. Each point has different mechanisms, lifetimes, and enforcement capabilities.

After this lesson, learners can:

- Distinguish MFA for machine sign-in from MFA protecting administrative resources.
- Choose methods aligned with phishing-resistance and credential-protection requirements.
- Combine MFA with personal identities, device posture, and JIT/JEA privileges.
- Design enrollment, backup keys, recovery, and handling of open sessions.
- Test alternative paths, remote access, CLI/API, and offline states.

The endpoint device still must be protected. Microsoft's documentation on privileged access devices emphasizes that a compromised source machine can undermine the assurances of accounts, jump servers, and resources. Therefore, MFA must sit within a design that protects the entire access path. [Guidance on privileged access devices](https://learn.microsoft.com/en-us/security/privileged-access-workstations/privileged-access-devices).

## 2. Scenario: MFA in one place, yet another path remains

An uses an administrative machine to operate a payment service. The PAM web portal requires MFA, yet another administrative account can still sign in directly to the server via a path that does not go through that portal.

In this scenario, the web portal having MFA is true, yet it does not prove every equivalent path to privileges is protected. Actual accounts, protocols, and endpoints must be inventoried, rather than merely demonstrating one successful browser sign-in.

Another case: An unlocks the machine with a strong method at the start of the shift, then uses a PAM session that remains active for many hours to perform a highly sensitive operation. Whether re-authentication is needed depends on policy for that operation; having unlocked the machine earlier does not answer that question on its own.

The goal is to ensure the right person, from the right device, meets authentication requirements at the right time, and then receives only the privileges needed for the job.

## 3. Four authentication points that must be designed separately

| Check point | Object to protect | What must not be inferred automatically |
|---|---|---|
| OS sign-in or unlock | Right to use the workstation session | That all administrative apps have received matching MFA evidence |
| IdP/PAM sign-in | Identity accessing administrative services | Access to all resources or all target accounts |
| Privilege activation, credential retrieval | A specific elevation operation | That old evidence is always fresh enough for this operation |
| Opening and using a session to target | Administrative path and target account | That all direct sessions outside PAM have been blocked |

These points may share one authentication result when integration permits and policy accepts it. It is not always necessary to force the user to re-enter credentials at every step, but one must know which result is used, to which subject it belongs, and whether it meets the required method and freshness.

For example on Windows: Microsoft Entra Conditional Access protects access to cloud resources; it does not directly replace Windows sign-in policy. Sign-in log documentation also notes that distinction when explaining Windows Hello for Business status. Thus, enabling a cloud policy does not mean the same policy is enforced at the machine sign-in screen. [Documentation on sign-in context and Conditional Access](https://learn.microsoft.com/en-us/entra/identity/monitoring-health/concept-sign-in-log-activity-details).

## 4. MFA must be understood by factors and protocols

MFA requires combining different factor types according to the deployed mechanism. Do not count screens or entry prompts to determine the number of factors.

| User experience | How it must be evaluated |
|---|---|
| Password plus a PIN entered as an independent secret | Does not automatically form two factors if both are only something the user knows |
| Touching a security key | May only indicate presence; must know which other factor the flow uses |
| Protected key and PIN/biometrics to use the key | Can form an appropriate multi-factor flow, depending on the authenticator and verifier checks |
| Elevation dialog in the OS | Does not automatically equate to MFA or PAM work approval |
| OTP code from a hardware device | Can be a possession factor, yet lacks FIDO's phishing-resistant properties on its own |

A PIN used to unlock key usage should not be confused with an account password sent to a service. Similarly, a pre-boot disk-unlock PIN does not automatically prove the PAM application authenticated the user with MFA.

If a phishing-resistant method is required, a method meeting that requirement must be configured and verified. A generic `MFA=true` flag is insufficient to assert that all desired properties were achieved.

## 5. Method choices for administrative machines

### 5.1. Platform-bound credentials

A device-managed mechanism can use a local key paired with a PIN or biometrics. In Windows Hello for Business, public-key credentials are registered with the identity system; whether keys are hardware- or software-backed depends on capabilities and deployment policy. If hardware backing is mandatory, that requirement must be configured and verified. [How Windows Hello for Business works](https://learn.microsoft.com/en-us/windows/security/identity-protection/hello-for-business/how-it-works).

Do not infer that every interface labeled “Hello” or every PIN prompt is equivalent to the same enterprise model. Actual account type, enrollment, configuration, and authentication path must be checked.

### 5.2. FIDO security keys

Security keys can serve authentication to an IdP or PAM when components support them. User verification requirements, enrollment process, accepted devices, and backup keys must be defined.

A roaming key can be used across multiple machines. It proves authenticator conditions per the corresponding flow, without automatically proving the machine in use is an authorized admin workstation. If both are needed, add device identity and posture checks.

### 5.3. Certificates or smart cards

Some architectures use certificates and key-protection devices. Protection depends on certificate issuance, private key handling, verifier checks, and revocation lifecycle. Do not treat a mere public certificate file as sufficient to prove right to use the credential.

### 5.4. Other methods and fallback paths

If the organization still uses OTP or push, evaluate them by risk, platform support, and migration roadmap. Do not maintain a weaker path indefinitely merely to avoid troubleshooting the primary path.

Methods used for web, local sign-in, SSH, and RDP may differ. Build a support matrix and test it, rather than picking one method and assuming every protocol integrates automatically.

## 6. Separate accounts and keep the source device appropriate

Admin workstations should serve administrative work within the designed scope. Using the same privileged session to read email, open unverified files, or browse arbitrarily increases the likelihood of endpoint compromise.

Administrative accounts should have personal identities and be separated from standard work accounts per the organization's architecture. Do not share one PAM account and one authenticator across a team and expect logs to automatically identify who acted.

However, signing into the OS of an administrative machine also does not necessarily require granting standing local administrator privileges. Workstation operation rights, PAM request rights, and target privileges are scopes that must be examined separately.

Remote control paths into an admin workstation also belong to the protection boundary. If a machine with insufficient assurance can control input and view output of an administrative session, impact must be assessed; hardening the destination of the remote session does not automatically address all risks on the source machine.

Applications, updates, storage encryption, endpoint protection, and configuration management must also be controlled. MFA reduces one group of authentication risks; it does not make a compromised device a safe place to hold privileged sessions.

## 7. Designing the end-to-end access flow

```mermaid
flowchart LR
    W[Sign into admin machine] --> I[Authenticate to IdP or PAM]
    I --> R[Work request and approval]
    R --> J[Check at JIT privilege activation]
    J --> S[Admin session to exact resource]
    S --> E[Close, revoke, and reconcile]
    D[Device identity and posture] --> I
    D --> J
    A[Authentication method and freshness] --> J
```

An illustrative flow:

1. An uses a provisioned device and signs in per OS policy.
2. Client accesses the right IdP/PAM via an organization-managed path.
3. System verifies subject, device, and authentication method.
4. An requests a task on a specific resource, tied to an appropriate change or incident.
5. At activation, PAM re-evaluates required conditions, including authentication freshness if applicable.
6. PAM grants bounded privileges or opens a session with an allowed target account.
7. After the task, close activity and verify privilege/credential lifecycle per design.

If using federation, PAM trusts results only from configured and verified issuers. Headers, browser parameters, or a `strong_auth=true` string cannot become evidence on their own.

Each step needs identifiers to link evidence, yet passwords, OTPs, or full tokens should not be sent to logs just to create correlation.

## 8. Method and freshness policy at sensitive operations

Higher requirements can be set when activating production or disclosing sensitive credentials compared to viewing the resource catalog. Conditions must clearly state method types, freshness, and handling if unmet.

Example policy contract, not a product configuration:

```text
Subject:
  Operator's personal administrative account.

Device:
  Authorized admin workstation meeting the posture profile.

Service sign-in:
  Authentication method within the organization-accepted set.

Activating production tasks:
  Requires phishing-resistant method per supported integration.
  Authentication evidence meets max freshness of 5 minutes in lab.
  Work request, scope, and approval remain valid.

Privileges after activation:
  Only authorized capabilities and resources.
  Maximum duration 15 minutes in lab.
```

The values of 5 and 15 minutes are examples for testing only; they are not universal standards. IdP session lifetime, PAM session lifetime, authentication evidence freshness, and privilege lease are not the same clock.

Microsoft Entra authentication strengths are an example of controlling accepted method sets, usable with authentication context for sensitive operations per platform support. Semantics of both method and freshness must be checked; do not infer all conditions are always satisfied in a single interaction simply because two settings were configured. [Documentation on authentication strengths](https://learn.microsoft.com/en-us/entra/identity/authentication/concept-authentication-strengths).

Re-authenticating with a method outside the required set does not automatically satisfy the method condition. Conversely, a strong method used long ago may not meet the freshness condition for the current operation.

## 9. SSO and prompts: do not count prompts to evaluate protection

SSO can spare users from re-entering credentials when prior evidence is accepted by policy. Not seeing a new prompt is insufficient to conclude MFA was bypassed.

One must check which evidence the system used, who verified it, when, and which policy allowed reuse. Nor should one trust that a session remains valid for all tasks merely because the user has not logged out.

If additional authentication prompts are implemented, the UI must accurately reflect the work being performed. Do not ask users to approve prompts not tied to an action they initiated. Unexpected prompts need a reporting and investigation process.

When testing, use controlled session states: fresh session, valid session, expired evidence, and unsuitable method. Testing only a brand-new browser window can miss session-reuse behavior.

Similarly, browser private mode changes only part of client-side state retention; it does not prove an authentication context is completely independent of all OS or broker components.

## 10. Method enrollment and backup key management

Enrollment is the moment credentials are added to an account capable of receiving special privileges. Identity, exact account, exact device, and authority to add methods must be checked before creating the binding.

A process may include device provisioning, subject verification, primary method enrollment, backup method enrollment if permitted, testing both paths, and recording management events. For backup hardware keys, create independent credentials per supported mechanism; there is no need to clone the primary key's private key.

Store backup methods so they are not lost at the same time as the machine and primary key. At the same time, ensure they are actually registered for the needed services rather than merely storing an unconfigured device.

Adding new methods or resetting can alter the protection boundary. Do not let a session failing the conditions add a new credential itself and then use that credential to obtain sensitive privileges without corresponding checks.

Support personnel should not ask users to send PINs, OTPs, private keys, or recovery codes in tickets. Verification evidence is the result in the system, not a copy of the user's secret.

## 11. Screen lock, logout, and session lifecycle

Screen locking helps restrict others from using the workstation session when the operator steps away. However, it does not automatically mean all cloud sessions, proxy sessions, or PAM leases have ended.

Policies must be defined for:

- Idle timeout before locking the device.
- Unlock conditions and permitted fallback paths.
- Idle PAM sessions and sessions with active tasks.
- Lifetimes of JIT privileges, tokens, and issued credentials.
- Behavior upon logout, disconnect, sleep, or device revocation.

If the requirement is that locking the machine simultaneously prevents a type of privileged session from continuing, an integrated mechanism and proving test must exist. Do not rely solely on the desktop UI switching to the lock screen.

Similarly, logging out of the PAM portal does not necessarily stop processes already running on the target. Session termination, privilege revocation, and remaining tasks must be described per system capabilities.

After work, users must close sessions and privileges properly per procedure. Yet enforcing time limits should not depend entirely on them remembering to click a button; mandatory limits need corresponding mechanisms.

## 12. Remote access, CLI/API, and direct administrative paths

A web portal with MFA does not automatically protect SSH, RDP, APIs, or local accounts. Usage paths must be inventoried and control points defined for each path.

| Access path | Questions to test |
|---|---|
| Web PAM from admin machine | Does it receive the right method, device, and freshness evidence? |
| SSH/RDP via gateway | How does the gateway check the user, and which target account is used? |
| Direct SSH/RDP | Is it allowed to exist, in what scope, and with what corresponding controls? |
| CLI/API | Does it use human or workload identity, and what scope and lifetime do tokens have? |
| Remote into admin workstation | Do the source machine and remote session meet the trust model? |
| Local elevation | Which mechanism allows the operation, and is separate MFA required by design? |

Public-key login or network-layer authentication does not automatically prove the same MFA requirement as the PAM portal. Specific mechanisms and evidence for each flow must be evaluated.

Do not embed long-lived administrative credentials in configuration files, browsers, or scripts merely to avoid MFA interaction. For workloads, use identities and credential issuance suited to automation; do not turn a human account exempted from MFA into an unmanaged service account.

If a product does not support the desired requirement on a protocol, change the access path, restrict the scope, or handle an explicit exception. Do not claim protection based solely on a favorable demo path.

## 13. Offline, lost authenticators, and emergency access

Devices may allow some form of offline sign-in or unlock depending on configuration. That must be evaluated separately from the ability to obtain fresh evidence from the IdP to access remote administrative resources.

If policy requires online checks for privilege activation, a user unlocking the desktop does not satisfy that condition. The system must deny or wait per the designed branch when unable to verify, rather than silently downgrading requirements.

When an authenticator is lost, identify related accounts and credentials, verify the reporter via an authorized process, revoke affected bindings, and assess active sessions. Then use backup methods or a controlled re-issuance flow.

Do not assume changing a password automatically revokes all tokens, sessions, and keys across all platforms. Understand actual behavior of the IdP, PAM, and targets, and verify remediation results.

Emergency access must be designed in advance with subjects, scope, usage conditions, authentication methods, credential storage, and post-use reconciliation accountability. An emergency account does not automatically mean a path without strong authentication or monitoring.

Before tightening MFA enforcement, test recovery paths in an authorized environment to avoid locking out all administrators. This does not mean keeping a standing shared password for everyone to bypass controls.

## 14. Evidence and alerts on the administrative path

One must be able to link user identity, source device, authentication result, work request, grant, and session to target. Each component may use different identifiers, so clear correlation rules are needed.

Events worth monitoring include:

- Adding, removing, or resetting authentication methods on privileged accounts.
- Changes to method policies, freshness, exclusion groups, or fallback path configs.
- Privilege activation lacking suitable or linkable evidence.
- Use of emergency accounts or unexpected administrative paths.
- Devices losing management, having stale posture, or related risk states.

Do not treat an aggregate MFA flag as the entirety of evidence. During investigation, one needs method, verifier source, timestamp, and applied policy. One must also distinguish insufficient logging from confirmed control bypass.

Protect logs and session data per required permissions. Do not write PINs, OTPs, private keys, full tokens, or cookies into reporting systems. Device details and credential identifiers must also be handled per purpose and retention period.

## 15. Small-scope rollout plan

Start with a small group of admin workstations, lab accounts, and representative test resources. Build a matrix of OS, browsers, clients, authenticators, remote paths, and PAM tasks to support.

Define machine sign-in, service sign-in, elevation operations, and session management policies separately. Each requirement needs an owner and a proving test, avoiding a vague line like “MFA enabled”.

If an evaluation or report-only mode exists, use it to find impact and gaps before enforcing. Observation results are not proof that non-compliant paths are blocked. After enabling, test both allowed and denied branches.

User guidance should describe normal operation, how to recognize abnormal prompts, how to use backup methods, and support channels. Avoid designs that routinely force operators to request MFA exemptions to get work done.

When expanding, track failures by point: unable to sign into machine, failing cloud method requirements, missing claims to PAM, or unable to open target sessions. Proper classification helps fix configuration without unnecessarily widening privileges.

## 16. Lab acceptance test suite

Use only authorized test devices, accounts, tokens, and resources. Prepare recovery paths before testing lost-method branches.

| Test | What to prove |
|---|---|
| Machine sign-in with chosen method | Right credential type, account, and OS configuration |
| Try alternative local sign-in path | Behavior matches policy, no unexpected fallback |
| Access PAM from eligible device | Receives exact required identity and evidence |
| Use MFA but out-of-scope device | Privilege not granted merely because user completed MFA |
| Use method outside required set | Sensitive operation cannot complete with that method |
| Expired authentication evidence | Privilege activation handled per freshness condition |
| SSO still valid per policy | Does not force new prompt or report bypass merely due to no interaction |
| Screen lock with active admin session | Session behavior matches design, not inferred from lock screen |
| PAM logout while task already running on target | Actual state of session, privileges, and processes is known |
| Call CLI/API or direct SSH/RDP | Matches allowed boundaries and corresponding auth mechanisms |
| Use backup method | Meets policy and has linked evidence |
| Revoke lost credential | Cannot newly authenticate within revocation scope; old sessions handled properly |
| Device offline or IdP unresponsive | Does not silently downgrade requirements when online check is needed |
| Activate emergency path | Scoped privileges, alerts, and post-use reconciliation |

Save configurations, session contexts, policies, authentication results, and actual privileges. Test the same cases across declared supported clients; one browser working properly does not substitute for testing the entire administrative path.

## 17. Lab exercise: designing MFA for an admin workstation

Pick a lab workstation and a bounded PAM task, such as reading status of a simulated production service for 15 minutes. Map the authentication points from machine sign-in to target session end.

For each point, define the method, evidence, result reuse rules, freshness requirements, and fallback paths. Combine personal identity with authorized device, posture, work request, and least privilege; do not treat one MFA prompt as authorizing every subsequent action.

Describe enrollment, backup methods, revocation, and recovery when a device or authenticator is lost. Then execute appropriate tests and reconcile evidence.

The result is satisfactory when it can clearly explain who authenticated by what means, which device and access path were accepted, which privileges were granted for how long, and how the system behaves when evidence no longer satisfies requirements.
