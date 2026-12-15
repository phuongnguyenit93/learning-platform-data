# Device-bound authentication

## 1. What is device-bound authentication?

Device-bound authentication is an authentication approach based on a credential or key bound to a specific device or authenticator. The verifier requires proof of key usage rather than merely trusting a machine name, network address, or client-asserted flag.

In Privileged Access Management (PAM), this mechanism can help restrict the use of identities or access sessions to authorized administrative workstations. However, it must be stated explicitly **which device is bound, at which step, and which evidence is verified**. A credential bound to a portable security key does not by itself bind the user to a specific administrative laptop.

After this lesson, learners will be able to:

- Distinguish device identity, proof of key possession, compliance state, and access permissions.
- Determine the protection level of hardware keys, device certificates, and sender-constrained tokens.
- Design enrollment and user–device–key bindings for PAM.
- Enforce bindings at permission issuance and usage steps, rather than checking only at login.
- Plan revocation, device replacement, failure handling, and evidence retention.

Diagrams, policies, and pseudocode in this lesson are design models. They are not universal configurations for every OS, IdP, or PAM product.

## 2. Scenario: right account, wrong device

An is permitted to use a dedicated administrative workstation to access production. The organization wants to reduce the chance that a password or token is extracted from that machine and used from another machine.

If PAM checks only a `device_name` field sent by the client, another client can claim the same name. If it checks only the corporate IP address, many different devices may traverse the same VPN or NAT. Those signals can support policy, but do not replace cryptographic proof of a registered key.

A stronger design can register a key tied to the administrative machine, verify key usage, and bind that result to the right account and requested permissions. If copying tokens must also be constrained, the token-usage path needs a corresponding binding mechanism as well.

Do not promise that this design prevents all activity from a compromised machine. Malware running on a legitimate device can still abuse sessions or key-usage capabilities it can reach. Endpoint protection, session management, and permission limits remain necessary.

## 3. Five independent questions to answer

| Question | Related component | What is not proven by that answer alone |
|---|---|---|
| Which device is this? | Registered device identity | Is the current device actually using the key? |
| Can the client use the key? | Proof of possession | Is the key inside hardware or exported to another machine? |
| What state is the device in? | Posture, compliance, management status | Does the user have administrative rights on this resource? |
| Who is operating? | User authentication, MFA if required | Is the device within the permitted scope? |
| What are the user and device allowed to do? | PAM authorization policy | Permissions will not self-limit accurately if the enforcement layer lacks support |

A registered device may fall out of compliance. A compliant device may belong to someone else. A strongly authenticated user may be using an out-of-scope machine. Policies must combine appropriate conditions rather than collapsing them into a single "trusted" flag.

With shared devices, accurately bind the authenticating human user to the device key or identity. Do not automatically treat the asset custodian in inventory as the person operating at the time of the event.

## 4. Hardware-bound keys and actual assurance levels

A key stored in a file can still generate valid signatures. However, if the key file can be copied, proving key possession does not prove the client is running on a single physical device.

TPMs, secure elements, or equivalent hardware protection mechanisms can be used to restrict key exportability. This depends on key type, key-creation policy, and platform. TPM documentation distinguishes migratable keys from non-migratable keys; having a TPM in a machine does not automatically mean every application key is protected the same way. [Microsoft documentation on TPM](https://learn.microsoft.com/en-us/windows/security/hardware-security/tpm/tpm-fundamentals).

When a specific assurance level is required, determine:

- Where was the key generated and which components may use it?
- Is key export or migration allowed?
- Is there trustworthy evidence of that property?
- When does the verifier check the evidence?
- If key-protection capability changes, how does the system detect and handle it?

A client-sent "hardware-backed" label is insufficient. Conversely, do not make absolute claims that a key is unextractable under every attack model solely from a technology name. Requirements must match the platform, configuration, and verified assurance level.

A non-exportable private key also does not mean nobody can ask the device to sign data while the device is under attacker control. Control over applications permitted to use the key, unlock conditions, and post-authentication access paths remains vital.

## 5. Device-bound credentials do not always mean workstation-bound

Three cases can occur:

| Case | Where the key resides | Consequence for PAM policy |
|---|---|---|
| Key inside the admin machine's TPM | That machine's platform per configuration | Can serve to prove the key belongs to a registered machine |
| Credential on a portable security key | A physical authenticator that can be carried around | Does not by itself prove the laptop in use is an allowed admin machine |
| Synced credential | Sync ecosystem and enrolled devices | Not equivalent to requiring existence on one specific device |

The FIDO Alliance distinguishes synced passkeys from device-bound passkeys. Therefore, a user logging in with a passkey is insufficient to conclude the credential is restricted to the administrative machine in question. [FIDO Alliance explanation of passkeys](https://fidoalliance.org/passkeys/).

If the organization requires both user authentication via a security key and access only from a managed administrative workstation, those are two separate conditions that must be enforced. A valid portable key does not replace endpoint device conditions.

Similarly, a device-bound credential does not automatically create MFA. Factor count and user verification requirements depend on the actual authentication flow; do not count a device ID and a hostname as two independent factors.

## 6. Device and key enrollment: where trust begins

Proof of key usage has value only when the system already knows which device or subject that key represents. Enrollment creates this relationship and must be protected as a sensitive operation.

A process may include:

1. Verifying the person or system authorized to enroll devices.
2. Checking the device against management inventory and permitted usage scope.
3. Generating keys per protection requirements on supported platforms.
4. Checking provenance evidence or attestation if required by policy.
5. Binding the public key or certificate to the device identity, subject, and purpose.
6. Testing authentication, storing policy version, and recording issuance evidence.

Attestation can provide evidence about key or platform properties under the mechanism in use. It does not automatically prove the device belongs to the right employee or is always free of malware. Trust anchors, verification logic, and rules for handling missing or unrecognized evidence are needed.

Do not allow a newly compromised account to self-enroll new devices without appropriate conditions. If enrollment is flawed, any subsequent valid signatures could still come from an untrusted device.

Inventory records should use managed identifiers, status, subject relationships, and key references. Serial numbers or hostnames can assist operations but should not be used alone as proof of key possession.

## 7. Conceptual authentication flow

A flow can be described as follows:

```mermaid
sequenceDiagram
    participant O as Operator
    participant C as Client on admin device
    participant K as Protected key
    participant V as Verifier
    participant P as PAM
    O->>C: Request privileged access
    C->>V: Initiate authentication flow
    V-->>C: Protocol challenge and context
    C->>K: Request proof generation
    K-->>C: Proof of key usage
    C->>V: Submit response
    V->>V: Verify protocol and registered key relationship
    V-->>P: Protected result with device reference
    P->>P: Cross-check user, device, and permission scope
```

The diagram does not define a new signature protocol. Implementations must use supported protocols and full verification components: validating responses in the right context, replay protection per protocol, identifying the exact key, and handling lifetimes.

A signature can be valid yet not serve the request under evaluation. Therefore, do not accept an arbitrary "signed" blob while ignoring the recipient, session, purpose, and protocol-defined conditions.

If authentication occurs at an IdP, PAM must verify results from the configured source, for the exact audience, and for the exact subject. A client-added `device_id` header does not replace that verification result.

## 8. Common binding approaches and their limits

### 8.1. Public key authentication at the IdP

Users may authenticate using credentials protected on a device. The IdP verifies the credentials and supplies the result to PAM per identity integration.

Know what that result actually proves: did the user use an allowed authenticator, a key belonging to a registered device, or also device state? Do not infer attributes the IdP did not confirm.

In particular, if PAM creates an ordinary session cookie after authentication, the binding property of the login step does not automatically turn into cryptographic binding for every use of that cookie.

### 8.2. Device certificates and mTLS

mTLS can be used for a client to prove usage of the key corresponding to a certificate. In OAuth, RFC 8705 further defines how to bind access tokens to a client certificate so resources check the token alongside that relationship. Enabling client authentication on an endpoint does not automatically mean all access tokens have become certificate-bound tokens. [RFC 8705 on mTLS and certificate-bound tokens](https://www.rfc-editor.org/rfc/rfc8705.html).

To treat this as device binding, the certificate issuance process, private key protection, and device mapping must meet requirements. A public certificate file is not enough to log in; what must be proven is the right to use the corresponding private key.

### 8.3. Sender-constrained tokens with DPoP

DPoP is an application-layer mechanism to bind OAuth tokens to keys and verify proof on use. It does not by itself prove the key resides in a TPM or that the device is compliant. Proof must be verified together with the token, key relationship, and request context; a valid proof standing alone does not decide access permissions. [RFC 9449 on DPoP](https://www.rfc-editor.org/rfc/rfc9449.html).

For hardware-backed key requirements, a separate mechanism must guarantee key provenance and properties. DPoP also does not replace TLS or fully protect an already-compromised client.

### 8.4. Checking device posture

Posture or compliance can confirm things like whether a device is managed, meets configuration baselines, or has no risk flags per observation sources. This is distinct from proof of possession.

A design may require both: proof for a registered key and device state still satisfying policy. Each condition needs a source, freshness, and behavior when unverifiable.

## 9. Binding must continue to granted PAM permissions

After login, PAM can issue a grant or lease. If decisions rely on the device, preserve relationships among subject, device, key reference, and permitted scope.

Illustrative data model:

```json
{
  "request_id": "PAM-LAB-806",
  "request_revision": 1,
  "subject_reference": "idp-lab:user-an",
  "device_reference": "managed-device-17",
  "device_key_reference": "registered-key-17-v2",
  "authentication_evidence_reference": "auth-lab-806",
  "posture_evidence_reference": "posture-lab-522",
  "capability": "payment-status-read",
  "resources": ["asset-app-pay-01"],
  "maximum_duration_minutes": 15,
  "policy_version": "pam-device-policy-v3"
}
```

This is a system-side record after verification, not a payload submitted by the user and trusted wholesale. Effective permissions must be granted for exact capabilities and resources, rather than using a valid device result to open the entire environment.

If a grant is used over an API, proxy, or credential-retrieval path, specify which point checks the binding at usage time. If the user receives a password usable from any machine, checking the device at checkout time does not bind that password to the receiving machine.

Similarly, short-lived certificates or tokens only limit certain risk windows. They do not automatically restrict the target account if that account still has other long-lived authentication paths outside PAM's scope.

## 10. Pseudocode for user-and-device decision logic

The example below illustrates verification responsibilities, not a cryptographic verifier or complete protocol implementation:

```text
function evaluatePrivilegedRequest(request, trustedContext):
    require validAuthenticatedSubject(trustedContext.subject)
    require request.revision == storedCurrentRevision(request.id)

    deviceProof = verifySupportedProtocolProof(trustedContext)
    if deviceProof is INVALID or UNKNOWN:
        return DENY_OR_WAIT("device-proof-unverified")

    device = resolveRegisteredDevice(deviceProof.keyReference)
    if device is missing or device.status != ACTIVE:
        return DENY("device-not-active")

    if not subjectMayUseDevice(trustedContext.subject, device):
        return DENY("subject-device-pair-not-allowed")

    if not freshVerifiedPostureMeetsPolicy(device, request):
        return DENY_OR_WAIT("posture-requirement-not-met")

    if not authenticationMeetsActionRequirement(trustedContext, request):
        return REQUIRE_STEP_UP_OR_DENY

    if not authorizedForExactScope(trustedContext.subject, request):
        return DENY("scope-not-authorized")

    return APPROVE_EXACT_SCOPE(
        subject = trustedContext.subject,
        device = device.id,
        keyReference = deviceProof.keyReference,
        scope = request.resolvedScope,
        duration = permittedDuration(request)
    )
```

`verifySupportedProtocolProof` must perform full verification under the chosen mechanism, not merely check the existence of a header. `freshVerifiedPostureMeetsPolicy` must use a trusted management source; do not read compliance flags from self-asserted data.

`DENY_OR_WAIT` must be implemented as an explicit state per policy. Waiting for verification must not grant permissions while waiting. Also do not fall back to bearer tokens or passwords when mandatory proof is missing.

The pseudocode does not yet describe the enforcement layer when the grant is exercised. That layer must still uphold the bindings promised by policy; otherwise, a sound decision early in the flow can still lead to permissions usable from elsewhere.

## 11. Reverse proxies, gateways, and side paths

In real systems, connections may traverse load balancers or reverse proxies before reaching PAM. Specify which component performs verification and how trusted results pass to the backend.

If a gateway verifies a client certificate and sends internal metadata, the backend must not trust that same header from Internet clients. Control connection paths, permitted sources, protection of internal data, and stripping of external self-asserted values.

Do not leave direct access paths to the backend bypassing the gateway when policy relies on gateway checks. Similarly, a secondary API, legacy endpoint, or local admin path can undermine bindings if it accepts broader credentials.

With application-layer proofs, test request context across intermediaries per protocol and deployment details. Do not "make it work" by ignoring mismatched checks caused by misconfigured proxies.

Device conditions must be checked across all declared supported paths: web, CLI, API, session proxies, or automation channels. A successful browser demo does not prove all paths have the same protection level.

## 12. Expiration, revocation, and state changes

Multiple distinct lifecycles exist:

| Object | Change example | What must be evaluated |
|---|---|---|
| Device identity | Lost, decommissioned, ownership transferred | Is it still permitted to authenticate or receive grants? |
| Key/certificate | Key rotation, expiration, suspected compromise | Which sessions, tokens, and bindings still use the old key? |
| Device state | Non-compliant or suspected compromise | Are new attempts blocked and ongoing activities handled? |
| Authentication session | Expired or revoked | Do applications continue accepting separate sessions? |
| PAM permissions | Lease expired or canceled | Are target permissions and admin sessions handled properly? |

Access token lifetime, posture freshness, and grant duration are not the same value. Decide which conditions are checked at login, at activation, and at permission usage.

For systems that do not check revocation status in real time, understand the effective residual window. Do not promise "revoking the device stops all activity immediately" if it only blocks the next token issuance.

When replacing a machine or losing access to a non-migratable key, generating and enrolling new credentials via an approved process is generally required. Do not break protection requirements by exporting the old key just for convenience when switching machines.

If a transition window between old and new keys is needed, limit its duration and reconcile closing the old binding. A handed-over device should not retain access merely because the user account still exists.

## 13. Shared devices, VDI, and workloads

With shared administrative machines, the device may be valid, yet each user still needs individual authentication and permissions. Credentials issued to a machine do not by themselves prove who is requesting an administrative session.

In VDI or remote desktop setups, know whether the private key lives on the local machine, virtual desktop, or a forwarded device. A policy requiring "only from an admin machine" can be interpreted differently without clearly defining system boundaries.

What does a key on a VDI machine prove about the physical machine connecting into VDI? What does a forwarded security key prove about the virtual desktop? Those questions need answers via trust diagrams and tests, not merely a "device-bound" label.

For workloads, keys can bind to a node, agent, or key-protection service. Separate workload identity, node identity, and the job initiator. A shared remote key service may protect private keys well, yet does not automatically bind every client calling it to a single physical endpoint.

## 14. Evidence and monitoring

Events must help correlate user, device, key reference, policy, grant, and resource. Distinguish proof failures, unregistered keys, revoked devices, stale posture, and insufficient permissions; they should not all collapse into one "login failed" code.

Signals worth watching include new device enrollment right before sensitive actions, use of revoked keys, policy changes permitting fallbacks, and access via endpoints lacking expected bindings.

Do not place private keys, full tokens, or unnecessary attestation data into logs. Device-identifying data also carries privacy implications and requires appropriate read permissions and retention limits.

Evidence identifiers and verification outcomes can be stored for traceability, alongside policy versions. A `device_trusted=true` flag alone does not explain which component verified it, from which source, and within which scope.

Monitor the health of enrollment, posture, verification, and revocation services. If a status source goes stale, the system must reflect unverified state and handle it per policy rather than preserving a compliant status indefinitely.

## 15. Misconceptions to avoid

| Misconception | Accurate assessment |
|---|---|
| Correct device ID proves the right device | Must know the ID source and key-binding evidence |
| Having a TPM means no key can be exported | Check provider, key type, configuration, and evidence |
| Having DPoP means the key is in hardware | Token binding and key-storage properties are two separate issues |
| Logging in with a security key means the right admin laptop | Portable keys can be used across many machines |
| Compliant device means user gets admin rights | Authentication and permission scope still require verification |
| Device-bound auth means cookies cannot be copied | Check session-protection mechanisms and usage points |
| Revoking a device stops all tasks immediately | Check active tokens, sessions, leases, and running processes |
| One endpoint checked means all endpoints check | Inventory and test every single access path |

A good design clearly states the level of protection achieved and remaining windows. Do not use device-binding terminology as a blanket promise for unimplemented layers.

## 16. Lab acceptance test suite

Use only organization-approved test accounts, tokens, and devices. Do not move production credentials around to test anti-copying properties.

| Test | What to prove |
|---|---|
| Authorized user from registered device and key | Authenticated and granted exact scope |
| Client only self-asserts device ID of a valid machine | Not treated as having valid proof |
| Unregistered or inactive key | Cannot be used to obtain new permissions |
| Valid device but user not permitted to use it | Not granted access merely because the device is right |
| Valid user but out-of-scope device | Handled according to device policy |
| Stale posture or unresponsive source | Not implicitly treated as compliant |
| Test token presented from client without bound key | Unusable on paths requiring corresponding proof |
| Proof fails protocol checks | Denied; does not downgrade to an unbound path |
| Call backend bypassing gateway | Cannot bypass conditions delegated to the gateway |
| Revoke device while sessions and leases are active | Actual behavior matches per-layer commitments |
| Rotate key and register new version | New key works properly; old binding handled |
| Test supported CLI/VDI or API | Preserves the exact device semantics defined by design |

Beyond allow/deny outcomes, preserve evidence sources, applied policy, target permission states, and revocation outcomes. Testing happy paths is necessary but insufficient; missing-proof, wrong-key, and unverifiable-status cases reveal whether boundaries are genuinely enforced.

## 17. Design exercise for a PAM access path

Select a lab administrative machine and a status-read-only capability on a mock server. Define whether binding applies to the admin machine, a portable authenticator, or solely a client key; do not conflate these three concepts.

Draw the enrollment, authentication, grant issuance, and permission usage flows. At each step, note who verifies, what data is trusted, where the key resides, and what happens when evidence is missing. Add appropriate user authentication and device posture requirements.

Finally, describe machine replacement, key revocation, handling open sessions, and testing unsupported paths. A complete output must demonstrate that another client cannot simply copy a device name or transferable credential to obtain the same rights, while making no promises beyond the chosen enforcement layer's capabilities.
