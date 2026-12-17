# Limitations of Non-Exportable Keys When a Device Remains Vulnerable to Signing Abuse

Private keys protected inside hardware or isolated key stores typically carry a **non-exportable** attribute. This property reduces the risk of an adversary extracting a copy of the private key to take to another device. However, a non-exportable key does not mean it is immune to unauthorized use. If the device, login session, or component authorized to request signing operations is compromised, an adversary can still force the device itself to perform operations with a key they cannot read.

This highlights the critical distinction between **protecting key confidentiality** and **protecting key usage authority**. Hardware may keep the key inside a protected boundary and return only signatures, yet if the key usage interface accepts requests from a compromised process or user, the device can generate valid signatures for attacker-chosen messages. In that case, the key was never extracted, yet authentication or signing functionality was abused.

This lesson analyzes the limits of non-exportable keys using general security principles, independent of programming language and platform. It applies to personal devices, servers, hardware security devices, centralized key stores, and systems using private keys for authentication or data signing.

## 1. What Does Non-Exportability Protect?

A non-exportable private key is generated or imported into a controlled protection domain. That domain's policy prevents reading or exporting raw key material through supported interfaces. Cryptographic operations occur inside the protection domain; callers receive only outputs such as signatures or authentication results.

Simple model:

```text
Subject application or device
          |
          | Request to sign data M
          v
Key usage interface
          |
          v
Key protection domain
  - Holds private key
  - Executes signing operation
  - Never returns raw key outside
          |
          | Returns signature S
          v
Application sends M and S to verifier
```

An adversary may be unable to read the private key from the protection domain. That blocks certain attack paths like copying key files, dumping key memory, or stealing copies for offline use. Yet this design still requires an interface for authorized callers to request signing. That interface becomes a security boundary requiring protection.

### Distinguishing Three Adversary Capabilities

| Adversary Capability | Meaning | How Does Non-Exportability Help? |
|---|---|---|
| Read or copy private key | Extract raw key material for use elsewhere | Can prevent or substantially raise difficulty if protection boundary works properly |
| Invoke device signing operation | Submit data to signing interface and receive signature | Does not prevent this on its own; requires caller, payload, and context controls |
| Abuse legitimate application or session | Control a process, login session, or approval flow already authorized to use the key | Cannot distinguish legitimate requests from adversary-controlled requests by itself |

Consequently, evaluating key protection requires examining both extraction resistance and usage control. A well-protected key that signs arbitrary data requested by a compromised process can still cause severe damage.

## 2. What Is Signing Abuse?

Signing abuse occurs when an adversary does not need to extract the private key, instead controlling a component permitted to request signing. The protection component receives the request, executes the proper cryptographic math, and returns a valid signature. The verifier observes a signature matching the public key and may trust that the message was signed by the authorized subject.

A general attack flow:

```text
Legitimate application or session is hijacked
                 |
                 v
Adversary crafts or alters data to be signed
                 |
                 v
Submits request over authorized interface
                 |
                 v
Protection device uses non-exportable key
                 |
                 v
Returns valid signature
                 |
                 v
Adversary uses signature to forge action
```

The device may have performed exactly as designed: withholding the key and returning only a signature. The gap lies in its inability to know whether the signing request reflects the subject's genuine intent. If the device simply accepts arbitrary byte strings without policy over caller, content, purpose, or transaction, it cannot independently judge business validity.

### Example: Service Signing Key

A service keeps its private key inside protective hardware to sign authentication messages. A process is permitted to call the signing interface. An attacker hijacks that process and submits signing requests for attacker-crafted data. The hardware never reveals the private key, yet produces signatures. Recipients verify signatures successfully and may accept the messages as issued by the service.

### Example: User Authentication Device

A user holds a non-exportable private key on an authentication device. A malicious application controls an active login session and triggers a signing operation for a transaction the user never intended to approve. If the device checks only whether the application holds permission to invoke the key, signing can succeed without the user understanding what was actually signed.

In both examples, key confidentiality remained intact. Control over the signing capability was the asset abused.

## 3. Threat Model: Key Protection vs. Operation Protection

During design, identify which components an adversary might control and which interfaces remain exposed when those components are compromised.

### Assets to Protect

- The private key and restricting its use strictly within the authorized domain.
- Authority to request signing or authentication with the key.
- Integrity of the meaning of signed messages, transactions, or challenges.
- Identity of the person or process requesting the operation.
- Subject consent for the action being signed.
- Integrity of software, configurations, and key control policies.
- Audit evidence of key usage.

### Potential Adversary Capabilities

- Hijacking a process granted permission to use the key.
- Stealing login sessions or caller credentials.
- Injecting or modifying data before the application submits a signing request.
- Sending repeated or high-volume requests through a legitimate interface.
- Tricking a user into approving different content than what they believe they are confirming.
- Modifying configurations, policies, or allowlists of applications permitted to call the key.
- Abusing administrative privileges to alter usage permissions without reading the private key.

### Trust Boundaries

A system typically involves at least four layers:

1. **Key-holding domain:** protects key material and performs cryptographic math.
2. **Operation request interface:** receives signing commands from applications, services, or users.
3. **Authorization decision layer:** determines who can call, what data types may be signed, and in what context.
4. **Verifier or business system:** decides whether the signature is valid and the action is permitted.

If the authorization decision layer resides entirely inside a compromised process, an adversary can bypass it. If the verifier checks only cryptographic signatures without checking identity, purpose, and status, valid signatures may be accepted beyond their intended scope.

## 4. Signing Oracle: When a Device Becomes an Adversary's Signing Tool

A *signing oracle* is an interface allowing callers to submit input data and receive corresponding signatures. This interface may be a legitimate system function. It becomes a risk when callers are inadequately constrained or when signed data is not bound to a verified purpose.

If a device signs any payload submitted by an authorized application, a compromised application turns the device into a signature generator for the adversary. The non-exportable key remains unexposed, yet the adversary can produce many valid signatures within whatever bounds the interface permits.

### Why Checking Process Access Permissions Alone Is Insufficient

A legitimate application can be exploited after receiving access. Malware inside the application, compromised libraries, stolen sessions, or access control bugs can cause malicious requests to originate from the exact process identity the device trusts.

Checking caller identity remains necessary, yet it only answers "who is calling under current identification mechanisms?" It does not answer "did the subject authorize signing this content?" Caller identity must be combined with payload policies, context, business permissions, and proof of consent where required.

### Arbitrary Data vs. Semantic Data

An interface signing arbitrary byte strings usually has no understanding of payload meaning. It may sign bytes that recipients interpret as fund transfers, permission changes, certificate issuance, or authentication assertions. Without knowing action type and critical fields, the device cannot enforce corresponding business limits.

For sensitive operations, define message structure and purpose prior to signing. Systems can restrict signing to defined object types, validate required fields, and bind signatures to recipients, sessions, transaction IDs, or protocol domains. Signing structured representations reduces the risk of a valid signature being reinterpreted in another context.

## 5. Constraining Key Usage Permissions

A fundamental principle is granting key invocation rights only to necessary components, at minimal scope. Usage permissions should be enforced at the protection boundary or an independent, trustworthy decision layer rather than relying solely on application conventions.

### Least Privilege

- Allow only necessary identities or processes to request key operations.
- Separate key configuration administration from daily key usage.
- Isolate signing permissions for different purposes using separate keys or policies where appropriate.
- Restrict the count and types of permitted operations.
- Revoke access immediately when accounts, devices, processes, or workloads cease to qualify.
- Avoid sharing a broadly privileged key across applications at different trust levels.

Least privilege shrinks the paths an adversary can abuse, though it does not eliminate risk when an authorized component is hijacked. Payload and context restrictions must be layered on top.

### Key Usage Policies

Policies can constrain:

| Attribute | Example Restriction |
|---|---|
| Algorithms and parameters | Accept only approved algorithms and parameters |
| Purpose | Sign only authentication, documents, or transactions for a defined purpose |
| Caller | Allow only authenticated processes, workloads, or roles |
| Input data | Allow only structured message types with required fields |
| Context | Bind to session, recipient, protocol, or environment |
| Volume | Limit rate, total count, or transaction value over a time window |
| Time | Permit only within validity windows or active session conditions |
| Approval | Require user confirmation or multiple roles for sensitive actions |

Some limits can be enforced directly in hardware; others must be enforced by control services or business systems. Define enforcement boundaries clearly and never assume hardware understands every application-level policy.

### Purpose-Based Key Separation

If a single key serves multiple purposes, abusing one interface compromises all those purposes. Separating keys by role and protocol domain limits blast radius. Deriving or generating per-purpose keys must follow standard mechanisms and key management policies; never reuse a key merely because the same subject owns it.

Certificate Key Usage or Extended Key Usage extensions restrict how verifiers accept certificates, yet they should not be treated as the sole mechanism stopping a device interface from signing arbitrary data. Both key users and verifiers must enforce proper policies.

## 6. Binding Signatures to User Intent and Transaction Content

For operations with business impact, the system must verify that the signed content matches what the subject actually intends to approve. This is critical when an application displays one message while sending different bytes to the signing device.

### Displaying Exact Content to Be Signed

When user confirmation is required, a trustworthy UI must display critical fields directly from the data being signed: recipient, amount, resource, action, duration, or permission scope. Avoid displaying generic prompts like "Confirm" when the underlying signing payload could be altered.

Confirmation flows must guarantee:

1. Transaction data is constructed and validated prior to requesting a signature.
2. Information shown to the user derives from the exact object to be signed.
3. After user confirmation, data cannot be silently altered before signing executes.
4. The signature cryptographically binds the exact content displayed and approved.
5. Recipients validate the signature and context fields before executing actions.

If an application is compromised and controls both data and display UI, in-app prompts provide no independent confirmation path. High-impact actions need an isolated or stronger protected confirmation channel where the subject can inspect actual details before approving.

### Presence Confirmation vs. Subject Verification

Some mechanisms require user presence, device unlock, or re-authentication before key usage. While these curb silent background operations, they do not guarantee the user understands what is being signed. Generic confirmation prompts can be abused through approval fatigue or hiding transaction details.

Distinguish between:

- **User presence:** a required physical action or interaction occurred.
- **User verification:** the system confirmed the subject unlocked or satisfied an authentication factor.
- **Transaction-specific consent:** the subject understands and approves the exact payload being signed.

These three conditions are related yet not interchangeable. For sensitive transactions, consent must bind to specific payload contents and context.

## 7. Context Binding, Anti-Replay, and Anti-Cross-Purpose Use

A valid signature can still be replayed in another session, sent to a different recipient, or repurposed for another protocol if signed data omits necessary binding fields.

Signed messages should include or cryptographically link appropriate context fields:

- Sender and recipient identities.
- Action purpose or operation type.
- Unique transaction ID or session ID.
- Nonce or sequence number to prevent replay.
- Creation timestamp and validity window where appropriate.
- Protocol version and usage domain.
- Other critical parameters defining signature semantics.

### Domain Separation

Domain separation distinguishes signed data across different purposes or protocols. A signature produced for purpose A must not be accepted as proof for purpose B simply because both use the same key and signature scheme. Signatures can be bound to domain tags, message types, versions, or protocol-standardized structures.

Binding must be enforced consistently on both signing and verifying sides. Adding a descriptive field without including it inside the cryptographically signed payload creates no cryptographic binding.

### Anti-Replay

A valid signing request or signature must not be replayable indefinitely. Verifiers must validate nonces, sequence numbers, transaction IDs, or spent state. Timestamps alone are insufficient if systems fail to enforce time windows and track already-processed messages.

If an adversary steals a valid signature, session binding and anti-replay state prevent moving that signature to another session. However, if the adversary can still instruct the device to sign fresh payloads for a new session, caller access and payload controls are also required.

## 8. Rate Limiting, Quotas, and Monitoring

Even through a single valid signing interface, unbounded operations allow an adversary to inflict large-scale damage. Quotas and monitoring help detect or cap abuse.

Controls may include:

- Rate limiting signing operations over a time window.
- Limits scoped by caller, identity, key, message type, or resource.
- Caps on volume or value of signed transactions.
- Pausing or requiring step-up verification upon anomalous usage patterns.
- Requiring extra approval for actions exceeding thresholds.
- Detecting repeated, spiked, or historically anomalous requests.
- Capability to disable key invocation rights without extracting or destroying the key.

Quotas must balance security against availability. Limits set too low disrupt legitimate operations; limits too loose give adversaries room for large-scale abuse. Base thresholds on real traffic, risk tiers, and escalation workflows.

### Key Usage Logs

Logs should capture details sufficient for investigation:

- Key or certificate identifier, never private key values.
- Caller identity and request source at a verifiable trust level.
- Timestamp, operation type, and purpose.
- Data type or signed transaction ID without exposing unnecessary sensitive payloads.
- Outcome: allowed, denied, or error.
- Verification or additional approval requirements triggered.
- Anomaly signals and response actions.

Logs must be protected from unauthorized modification, with read access restricted. Never record private keys, session secrets, or full sensitive payloads without approved justification. Logs are trustworthy only when clocks, caller identities, and event sources are reliable for forensics.

## 9. Attestation and Limits of Device State Evidence

Some environments provide attestation evidence describing the state of hardware, firmware, or software associated with a key. Attestation helps verifiers assess the environment where a key was generated, whether a device meets specific conditions, and whether the key resides in the expected protection domain.

Attestation is useful, yet its limits must be understood:

- It reflects specific measured or attested properties; it does not prove the entire device is uncompromisable.
- A device may boot into a trusted state and subsequently be exploited at the application layer.
- Attestation does not prove user consent for specific signed content.
- Evidence can be stale or replayed without nonces, timestamps, and session binding.
- Verifiers must check attestation origin, trust chain, policy, and evidence freshness.
- Passing attestation does not replace key invocation access controls.

Accordingly, attestation serves as one signal in an overall trust decision. Systems can require minimum device posture before granting key usage rights while continuing to monitor post-activation behavior.

## 10. Protecting Layers Surrounding the Key-Holding Device

Non-exportability protects only one part of the system. Adversaries frequently target applications, sessions, operating systems, administrative workflows, or approval systems to invoke signing.

Layers to harden:

### Device and Execution Environment

- Maintain secure boot and software integrity checks supported by the environment.
- Apply security patches and remove unnecessary components.
- Restrict administrative privileges and separate operational accounts from key-using accounts.
- Isolate applications authorized to invoke keys from unneeded components.
- Protect communication channels between applications and the key-holding domain.
- Monitor configuration changes, access permissions, and software permitted to invoke keys.

### Sessions and Caller Identities

- Authenticate callers at the service or device boundary.
- Use time-bound, narrowly scoped credentials.
- Bind requests to active sessions and verify session state prior to signing.
- Revoke sessions or invocation permissions upon detecting compromise.
- Prevent administrative sessions from self-granting unbounded signing permissions.

### Approval Workflows

- Require independent approval for high-impact actions.
- Separate initiators and approvers where appropriate.
- Display transaction details over a trusted channel.
- Bound approvals in time and scope.
- Bind recorded consent to the exact payload being signed.

No single layer stops all abuse. The goal is forcing adversaries across multiple independent boundaries and limiting damage if one component falls.

## 11. When Should Multi-Party Approval Be Required?

For keys authorized to sign sensitive or high-impact actions, a single caller represents an overly concentrated point of failure. Policies may require multiple independent roles, threshold approvals, or dual control.

For example, signing a new trust configuration or critical release command may require separate initiator and approver roles. The control device or service executes only once approval thresholds are met. Mechanisms must bind approvals to the exact payload and version; if data changes post-approval, re-approval is mandatory.

In certain systems, cryptographic threshold schemes or multiple independent keys may be used. These architectural choices require dedicated design and evaluation; never invent ad-hoc multi-signature combinations without formal specification. Account for availability, collusion risk, emergency workflows, and recovery when an approver is unavailable.

## 12. Responding to Detected Signing Abuse

When signs indicate unauthorized key usage, do not ask only whether the private key was exported. Evaluate whether an adversary invoked signing, what data was signed, and which recipients may have accepted those signatures.

Response workflows may include:

1. **Limit ongoing abuse:** suspend or narrow key invocation rights, isolate suspected processes or sessions.
2. **Preserve evidence:** retain logs, timestamps, caller IDs, transaction IDs, and device state per forensic procedures.
3. **Determine scope:** identify signatures produced during the suspicious window, affected data types, and recipients.
4. **Assess key status:** determine whether the key may have been extracted or only abused through the interface; never assume safety solely because no key copy was found.
5. **Prevent further acceptance:** notify verifiers, revoke certificates or credentials if needed, and update policies.
6. **Rotate key when warranted:** generate a new key pair in an inspected protection domain, issue a new certificate, and update identity mappings.
7. **Remediate root cause:** fix exploited caller permissions, application bugs, confirmation flows, configurations, or admin channels.
8. **Verify recovery:** test that unauthorized requests are rejected while legitimate operations function within permitted bounds.

Even if evidence points only to signing interface abuse without key extraction, still evaluate key rotation based on risk. Unauthorized signatures already produced may remain accepted by recipients until the certificate is revoked or invalidated.

### Does Certificate Revocation Solve Everything?

Revocation enables verifiers enforcing status checks to reject the certificate. However, revocation does not erase signatures already created and does not automatically revoke permissions of the key-calling application. Calling permissions must be disabled, compromised components fixed, keys replaced where appropriate, and signed actions audited.

## 13. Testing the Limits of Non-Exportable Keys

Testing must verify both objectives: the key cannot be exported against policy, and signing operations cannot be abused outside scope. Testing only that raw keys are unreadable is insufficient.

| Test Scenario | Expected Outcome |
|---|---|
| Unauthorized caller requests signing | Request rejected at control boundary |
| Valid process requests disallowed purpose | Policy rejects operation |
| Malformed data or missing required fields | Invalid payload is not signed |
| Recipient or value altered after user confirmation | Signature not produced for altered data; re-confirmation required |
| Replayed signing request | Nonce, sequence number, or transaction state causes rejection |
| Request exceeds quota | Rate-limited, paused, or requires extra approval |
| Caller session expired or revoked | Cannot continue using key via that session |
| Device fails posture attestation | Policy denies or narrows key usage rights |
| Non-exportable key check | Raw key material cannot be retrieved via permitted interfaces |
| Key used via valid interface | Only policy-compliant operations succeed |
| Single key used across multiple purposes | Cross-domain or wrong-purpose requests rejected |
| Abuse detected | Logs suffice for forensics; invocation rights can be disabled and status updated |

### Testing Normal and Compromised Paths

Verify a valid operation end-to-end: authenticated caller, valid payload, fresh context, valid user/policy approval, device signing, and successful recipient verification.

Then test variations: same caller with altered payload; different caller; stale session; different purpose; out-of-bounds values; already-processed transactions; and anomalous request rates. These tests demonstrate how well the system protects key usage authority, beyond merely proving hardware keeps secrets.

## 14. Comprehensive Example: Protected Signing Key with Compromised Application

An organization uses a non-exportable key to sign service authentication messages. The key stays inside protective hardware, and only an intermediary service is allowed to request signing. Initially, the intermediary accepts requests from multiple components without thoroughly checking permissions or payloads.

A calling component is compromised. The adversary hijacks its session and sends arbitrary messages to the intermediary. The intermediary forwards payloads to hardware; the hardware signs and returns signatures. The private key is never read out, yet the adversary obtains valid signatures.

To mitigate risk, the organization layers controls:

1. Each calling component authenticates individually and holds rights only for one message type.
2. The intermediary validates structure, recipient, purpose, and transaction ID prior to requesting signing.
3. Requests bind to nonces or active sessions to prevent replay.
4. Quotas apply per caller identity, operation type, and sensitivity tier.
5. Privileged actions require independent approval bound to the exact payload to be signed.
6. Recipients verify signatures, context, and transaction state before execution.
7. Key usage logs are monitored for anomalous patterns.

When a calling component is compromised, the organization revokes that component's sessions and permissions without immediately rotating every key. If unauthorized signatures occurred or key compromise is suspected, the organization scopes impact, revokes certificates if necessary, and rotates the key. The updated design limits a compromised caller's ability to turn the signing interface into an arbitrary signing tool.

## 15. Design and Operations Checklist

Before relying on a non-exportable key for authentication or signing, verify:

1. Assets, purposes, and consequences of signing operations are clearly defined.
2. Keys are generated and kept in an appropriate protection domain; non-exportability policy is verified.
3. Caller identities are verified at the key usage boundary.
4. Key invocation permissions are constrained by subject, process, purpose, and environment.
5. Signed payloads are structured, validated, and bound to necessary context.
6. For sensitive actions, content shown to approvers matches exact data to be signed.
7. Anti-replay and cross-protocol/cross-purpose protections are enforced.
8. Quotas, monitoring, and ability to revoke calling permissions exist.
9. Attestation, if used, has clear roots of trust, freshness, and evaluation policy.
10. Verifiers validate signature, identity, purpose, status, and business permissions.
11. Logs suffice for investigation without exposing private keys or secrets.
12. Response procedures exist for signing interface abuse even without key extraction.
13. Both non-exportability and rejection of unauthorized signing requests are tested.

## 16. Key Takeaways

Non-exportability reduces the risk of an adversary extracting private key material from a protection domain. It does not inherently prevent an adversary from using a device as a signing tool if they hijack an application, session, or invocation rights. Therefore, key protection must encompass both key confidentiality and key usage authority.

Designs must restrict callers, purposes, payloads, and context; bind signatures to sessions and transactions; confirm exact content when user consent is required; and enforce quotas, monitoring, and revocation workflows. Attestation and hardware protection are supporting layers—they do not replace access controls and business validation.

When evaluating a key-holding device, ask not only "can the adversary steal the private key?" but also "what can the adversary make the device sign, in what context, and under whose authority?" Answering the second question limits abuse even while the key remains safely inside its protection boundary.
