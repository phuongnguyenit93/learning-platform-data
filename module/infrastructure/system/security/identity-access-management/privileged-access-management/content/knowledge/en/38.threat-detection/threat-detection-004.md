# Token theft in privileged access management systems

## 1. Objectives and scope

In a privileged access management system, **token theft** is the unauthorized acquisition of a token or authentication material that can represent a user, application, or session. Risk arises when that party can present the token to a component that accepts it and perform actions within the granted scope.

An adversary using a stolen token may not need the password and may not need to repeat the MFA step performed when the token was issued. Thus, a valid initial login does not guarantee every subsequent request using that token comes from the legitimate principal.

In PAM, impact can include accessing the vault, opening administrative sessions through the gateway, calling management APIs, reading service account secrets, or exercising JIT privileges while they remain valid. Not every token holds all these permissions; impact depends on where the token is accepted, its effective permissions, and additional controls.

After this lesson, learners should be able to:

- Distinguish access tokens, refresh tokens, ID tokens, session cookies, and system-specific PAM tokens.
- Determine when copying a token is sufficient for unauthorized use versus when proof of key possession or other conditions are required.
- Design detection signals based on the chain of token issuance, privilege activation, session opening, and resource access.
- Handle incidents without confusing password changes, JIT termination, or refresh token revocation with invalidating every access token.
- Collect audit-grade evidence without further spreading credentials.

The data fields and algorithms in this lesson are illustrative models for defensive design. Map them to the actual capabilities of your identity provider, vault, gateway, and target resources before implementation.

## 2. Which tokens are stolen?

### 2.1. Distinguishing objects with different lifecycles

| Object | Typical role | Risk if compromised | Points to verify |
|---|---|---|---|
| Access token | Grants access to an API or resource within a specific scope | Calls resources accepting the token while the token remains accepted | Audience, scopes/permissions, lifetime, sender-constraint mechanism, and revocation capability |
| Refresh token | Requests new access tokens per authorization server rules | Sustains ability to obtain new tokens, sometimes far beyond an access token's lifetime | Client, grant, token family, rotation, reuse detection, and revocation policy |
| ID token | Provides authentication details to a client | Can affect login flows if an application validates poorly or mismanages sessions | Do not use ID tokens in place of access tokens to authorize API calls |
| Session cookie | References or carries web application session state | Hijacks sessions if the app accepts the cookie without blocking controls | Server-side session, lifetime, cookie flags, reauthentication, and session revocation |
| PAM gateway or vault token | Permits specific actions like opening sessions, getting leases, or calling vault APIs | Bypasses part of the authorization flow if the token is reusable | Vault/gateway policy, resources, TTL, usage count, and session binding |
| Short-lived workload credential | Represents a workload accessing services or infrastructure | Uses workload privileges from elsewhere if controls permit | Workload identity, runtime environment, audience, permissions, and network conditions |

A session cookie can be a bearer credential without being an OAuth token. An API key can also have bearer properties without sharing the lifecycle or protocol of an OAuth access token. Proper classification determines the right invalidation point and investigative logs.

JWT is merely a format a token can use. Access tokens can be JWTs or opaque strings; you cannot conclude whether a token is revocable solely from its format. A JWT can be paired with server-side state checks, while an opaque token can be affected by caching at the validation point.

### 2.2. Bearer tokens and sender-constrained tokens

With a **bearer token**, whoever holds the token can present it as a credential. Without additional blocking controls, a copy may suffice to call the resource. A valid JWT signature proves the token was issued by a trusted party and was not altered; that signature does not prove the sender of the request is the principal originally issued the token.

With a **sender-constrained token**, the recipient also verifies proof bound to a sender key or credential—such as mTLS or DPoP designs. Simply stealing the token string may not be enough. However, this benefit depends on proper checks across relevant components. If the corresponding key is also compromised or malware can invoke the key on the legitimate device, risk remains.

Managed devices, allowed networks, and geographic location are useful access conditions. They do not inherently turn a bearer token into a cryptographically sender-constrained token.

### 2.3. Identity does not equal current privilege

A token may describe the subject and claims at issuance time, whereas PAM authorization also depends on current state:

- Whether the JIT request is approved and still within its usage window.
- Whether the user is allowed to access that specific target system and environment.
- Whether the gateway session is still active and still bound to the original user, device, and approval.
- Whether JEA rules permit the specific operation or only a narrow set of commands/tasks.
- Whether vault leases, leased credentials, or secret access rights remain valid or have been revoked.

If a resource trusts only embedded token claims without an appropriate refresh or lookup mechanism, changes to JIT or group memberships may not take effect immediately on already-issued tokens. Conversely, a resource checking authorization or session state on each request may reject sooner. Verify each access path rather than inferring from product feature names.

## 3. Why is token theft dangerous for PAM?

### 3.1. MFA protects a moment; tokens are used across many moments

MFA can protect a login or a sensitive action. Afterward, the system may issue tokens or create a session to avoid re-prompting the user on every operation. If post-authentication credentials leak, someone else can reuse that already-granted state.

This does not make MFA useless. It shows the need to protect before, during, and after authentication: admin devices, browsers, clients, transport, token storage, session lifecycles, and privilege usage behavior.

Reauthentication prompts also only work if the action is genuinely blocked until completion and the confirmation binds tightly to the protected action or context. A re-prompt not enforced by the target resource cannot guarantee protection for that operation.

### 3.2. Tokens can span multiple privilege tiers

Consider a legitimate administrative workflow:

```text
Administrator on managed device
  → authenticates at identity provider
  → activates JIT privilege per approved request
  → receives permission to open session at PAM gateway
  → gateway uses vault-managed credential
  → administers resource within JEA limits with session recording
```

Each arrow can produce a new session or credential type. Revoking the login token at the start of the chain may not automatically terminate an SSH, RDP, or application session already established at the end. Likewise, closing a gateway session may not invalidate a secret already read or copied.

Therefore, investigation must determine **which tier the compromised token belongs to** and what additional access objects could be derived from that tier. Avoid relying on a generic revocation checklist that overlooks downstream sessions or credentials.

### 3.3. Least privilege still reduces blast radius

A stolen token does not conjure nonexistent permissions. However, broad permissions, shared audiences, long TTLs, and PAM-bypass paths amplify impact. Coordinated measures include:

- Separating administrative identities from identities used for email, web browsing, and routine work.
- Granting only the audience, scopes, or roles required for the specific task.
- Using JIT for duration of privilege and JEA for allowed operations.
- Maintaining the gateway as the enforcement point when the architecture requires traversing PAM.
- Separating workload identities by application, environment, and responsibility rather than sharing one privileged service account.

## 4. Points where tokens can leak

This section inventories risk surfaces and controls, not instructions for harvesting credentials.

| Lifecycle point | Leak scenario to examine | Corresponding controls and evidence |
|---|---|---|
| Admin device | Malware, helper tools, or high-privilege processes reading authentication state | Hardened admin devices, software restrictions, endpoint telemetry, key protection |
| Browser and web apps | XSS, overly permissive extensions, insecure session handling | XSS prevention, extension governance, proper cookie flags, server-side session controls |
| Clients and automation | Tokens in config files, environment variables, stdout, or working directories | Workload identity, scoped secret injection, file permissions, masking sensitive values |
| Logging and tracing | Authorization headers, cookies, or token issuance responses entering logs | Source-side redaction, logged-field allowlists, collector access controls and retention |
| Support and operations | Users pasting tokens into tickets, chat, screenshots, or screen recordings | Support guidance, secure channels, credential scanning, and leak-response workflows |
| Proxies and integrations | Intermediaries forwarding or logging tokens beyond required scope | Limit hops receiving credentials, TLS, proxy configuration, and integration inventory |
| Artifacts and backups | Tokens remaining in config copies, build artifacts, or diagnostic bundles | Secret scanning, artifact access limits, retention bounds, and invalidating exposed credentials |

`HttpOnly` prevents JavaScript from directly reading cookie values via standard browser APIs, but does not stop all unauthorized session use. `Secure` restricts sending cookies over secure connections per browser rules; `SameSite` helps reduce certain cross-site request risks. These flags must be set properly and do not replace XSS prevention, endpoint security, or session revocation.

No single token storage location fits every client type. Server-side web apps, SPAs, desktop clients, and workloads face different constraints. Storage decisions should follow a threat model and supported authentication libraries, avoiding homegrown encryption where the decryption key sits next to the token and treating that as complete protection.

## 5. Building data for detection

### 5.1. Observe both issuance and usage

Reading standard login logs alone is insufficient. An existing access token can be used against an API without creating a new interactive login. Collection design should correlate the following sources within system capabilities:

1. Authentication, token issuance, refresh token, and grant-state-change events from the identity provider.
2. JIT privilege request, approval, activation, and termination events.
3. PAM gateway session open, usage, disconnect, and close events.
4. Vault access audits, lease issuance/revocation, secret retrieval, and rotation.
5. Authorization decision logs and actual operations at target resources.
6. Device, workload, network telemetry, and relevant configuration changes.

Not every provider emits all these events or shares common identifiers. Missing data must be recorded as a visibility gap; do not interpret it as an absence of anomalous behavior.

### 5.2. Minimum event model

An illustrative normalized model may look like:

```json
{
  "event_time": "2026-01-15T02:12:00Z",
  "ingest_time": "2026-01-15T02:12:03Z",
  "event_type": "privileged_api_request",
  "issuer_id": "idp-lab",
  "tenant_id": "tenant-lab-a",
  "subject_id": "admin-lab-17",
  "client_id": "pam-portal-lab",
  "audience": "vault-api-lab",
  "token_ref": "protected-reference-42",
  "token_issued_at": "2026-01-15T02:00:00Z",
  "token_expires_at": "2026-01-15T02:20:00Z",
  "grant_ref": "grant-lab-8",
  "jit_request_id": "jit-lab-231",
  "pam_session_id": "pam-lab-901",
  "device_id": "device-lab-7",
  "device_evidence_source": "trusted-gateway",
  "source_network_ref": "managed-admin-egress",
  "target_id": "vault-prod-lab",
  "action": "read_secret_metadata",
  "decision": "allow",
  "correlation_id": "trace-lab-502"
}
```

All identifiers in the example are synthetic; no real tokens exist. Fields `token_ref`, `grant_ref`, `jit_request_id`, and `pam_session_id` are not mandatory claims in every protocol. They may be internal audit references enriched at trusted enforcement points.

Design clarifications needed:

- **Subject identifier:** combine issuer, tenant, and subject; avoid joining on mutable display names or emails.
- **Token identifier:** if `jti` exists, do not assume global uniqueness. Namespace it with the issuer and necessary context; verify issuer guarantees.
- **Device source:** a client-asserted `device_id` differs from device evidence verified by a trusted component. Do not weight them equally when computing confidence.
- **Timestamps:** store event time and ingestion time, synchronize clocks, and handle late logs and bounded skew.
- **Outcome:** record both allow/deny decisions and completed operations if available. A denied request does not prove the resource was accessed.
- **Data boundaries:** token claims should only inform reasoning after proper verification at the responsible component; decoding a JWT does not equal validating a JWT.

### 5.3. Keep credentials out of monitoring systems

Do not log full access tokens, refresh tokens, cookies, Authorization headers, private keys, or retrieved secrets in routine logs. Doing so can turn the monitoring platform into a new credential store.

Prefer provider-supported audit identifiers or a non-authenticating reference. If a fingerprint is needed to correlate tokens, design its algorithm, keys, access controls, and retention explicitly. HMAC with a protected key may be suitable; fingerprinting should occur only in a component already authorized to handle the token. It is not a justification for centralizing raw tokens at a collector.

A fingerprint is not a real token, yet it remains sensitive because it allows linking behavior across sources. Apply access controls and retention limits to correlation data too. If an investigation strictly requires retaining a sample credential, use a separate restricted evidence store under approved procedures—never paste it into tickets or operations chat.

## 6. Key detection signals

### 6.1. Same token appearing in incompatible contexts

A notable signal occurs when the same token reference is accepted in two incompatible contexts within the same time window: a familiar admin device and an unrelated workload environment, or two sources with conflicting evidence for the same user session.

This is not an automatic verdict of token theft. Enterprise proxies, NAT, VPNs, distributed clients, or legitimate processes sharing a token can produce multiple source addresses. Conversely, an unauthorized user operating through the same proxy or legitimate endpoint may produce no obvious IP change.

A stronger signal emerges with multiple independent pieces of evidence: a token intended for an interactive admin client used from an unapproved workload, lacking matching JIT, and performing sensitive secret reads outside approved work.

### 6.2. Privilege used without matching approval or session

Compare operations against mandatory policy conditions:

- Whether a JIT request exists for the exact subject, resource, and timeframe.
- Whether the user traversed the gateway if the resource requires gateway access.
- Whether `pam_session_id` validly links to the subject and task in question.
- Whether token claims align with effective privileges under the current authorization model.
- Whether actions exceed the approved JEA set or expand to unrequested resources.

Detecting a policy deviation is evidence requiring investigation even before knowing whether a token was stolen. Causes may include misconfiguration, direct access paths bypassing PAM, broken log correlation, or abuse by the legitimate account itself.

### 6.3. Anomalous post-token-issuance behavior

Behaviors to combine with context include: bulk secret reads, creating additional credentials, altering vault policies, modifying application trust, opening unusually many admin sessions, or accessing environments unrelated to the work request.

Evaluate against user groups and workload types. An approved rotation job may access many credentials quickly; a user permitted only to diagnose one server has a different baseline. Using a single system-wide threshold typically creates excessive false positives while missing critical activity on rarely accessed resources.

### 6.4. Refresh token reuse or anomalous issuance chains

In a refresh token rotation design with reuse detection, an event where an old refresh token is reused is a valuable signal. However, detection capability, grace periods, concurrent-request handling, and token-family revocation scope depend on the implementation.

Legitimate clients can generate duplicate requests due to retries or race conditions across processes. Do not build rules declaring an incident from a single reuse event without understanding client and provider behavior. Nor should the absence of a reuse event be treated as proof a refresh token was not compromised.

### 6.5. Activity continuing after expected revocation

If audits show requests accepted after a revocation mechanism was confirmed to apply to that path, check:

1. Actual revocation timestamp and state-propagation latency.
2. Whether logs use event time or ingestion time.
3. Whether the token used was the old access token, a new token, or a different credential.
4. Whether caches, downstream sessions, or alternate paths bypassed the check point.
5. Whether revocation scope covered the right user, grant, client, token family, lease, or session.

Do not assume every use after a revoke command means an attacker just obtained a new token. Conclusions require stitching the event sequence and understanding revocation semantics.

## 7. Illustrative correlation rule

The snippet below is **pseudocode**, not a query ready to run in a SIEM. Time windows, action sets, and thresholds must be tuned to your architecture, log latency, and approved access paths.

```text
FOR each accepted privileged request R:
    identity = (R.issuer_id, R.tenant_id, R.subject_id)
    policy = policy_for(R.target_id, R.action, R.event_time)
    reasons = []

    IF policy.requires_jit:
        jit_state = lookup_jit_with_late_event_tolerance(identity, R)
        IF jit_state == CONFIRMED_NO_MATCH:
            reasons.add("missing_required_jit")
        ELSE IF jit_state == UNKNOWN:
            record_visibility_gap("jit_correlation_incomplete", R)

    IF policy.requires_gateway:
        session_state = lookup_trusted_pam_session(identity, R)
        IF session_state == CONFIRMED_NO_MATCH:
            reasons.add("missing_required_gateway_session")

    IF R.token_ref IS AVAILABLE:
        prior = accepted_requests_for_same_token_namespace(R)
        IF trusted_contexts_are_incompatible(prior, R):
            reasons.add("incompatible_token_use_contexts")

    IF action_exceeds_approved_work_scope(R):
        reasons.add("action_outside_approved_scope")

    IF reasons IS NOT EMPTY:
        emit_correlated_alert(
            identity = identity,
            target = R.target_id,
            reasons = reasons,
            evidence_refs = collect_non_secret_evidence_refs(R)
        )
```

Rules must distinguish **no approval** from **approval log not yet received**. State `UNKNOWN` does not mean access was authorized; it describes detection certainty. Whether an enforcement point fails open or fails closed is a separate architectural decision matching operational needs and sensitivity.

For resources that do not expose safe token identifiers, detection can still operate on subject, client, session, and behavior. In that case, do not label events "same token" solely because two events share a subject.

Conditions that directly violate privileged access policy can trigger standalone alerts without waiting for multiple signals. Triage priority should reflect resource sensitivity, actual action, evidence confidence, and whether the credential remains usable.

## 8. Illustrative scenario: admin token appearing outside approved session

### 8.1. Context and timeline

An administrator receives JIT approval to inspect a system during 02:00–02:15 UTC. Policy requires a managed admin device and access via the gateway. A vault API access token is issued at 02:00 with an expiration of 02:20 under the simulated configuration.

| Time UTC | Event | Initial meaning |
|---|---|---|
| 02:00 | JIT activated for the target resource | Valid approval exists within a finite window |
| 02:01 | Gateway opens session from admin device | Expected flow is active |
| 02:06 | Same token reference appears from a workload outside the approved flow | Sign of token use in an improper context |
| 02:07 | Workload requests to read a secret for a resource outside JIT scope | Raises investigation priority; check allow/deny and actual result |
| 02:08 | SOC confirms workload has no matching valid task | Reduces likelihood of approved activity |
| 02:09 | Execute containment across affected tiers | Monitor enforcement rather than only logging command dispatch |

Co-occurrence of `token_ref` is only valid if that reference is generated reliably, free of unexpected collisions, and not self-asserted by the client. If those conditions are not met, phrase the finding as "anomalous activity for the same identity" rather than asserting the same token.

### 8.2. Hypothesis-driven investigation

Consider at least these possibilities: token copied, workload misconfigured to share credentials against policy, proxy flow mis-mapped, or a valid integration not yet added to policy. Also inspect the admin endpoint and log pipelines for leak sources without over-collecting credentials.

Decisive questions include:

- Was the 02:07 request denied or did it read the secret? Is there access evidence at the vault itself?
- Did the workload use the token issued at 02:00 or obtain a new token from another grant?
- Were any downstream sessions or leased credentials created from that activity?
- Did the administrator perform corresponding actions, and does session evidence match?
- Are there signs of credential creation, role changes, or policy edits to maintain access?

The continued presence of a valid admin session does not rule out token theft. The legitimate principal and an unauthorized user can operate concurrently.

### 8.3. JIT windows and token lifetimes

In the example, JIT ends at 02:15 while the token states an expiration of 02:20. From those two timestamps alone, you cannot conclude the resource definitely allows five extra minutes of privilege. Nor can you conclude privilege automatically ended right at 02:15.

The outcome depends on whether the resource checks current permissions, session state, revocation events, or relies solely on claims inside the token. In practice, test both new requests and already-established sessions to determine the true exposure window. When designing JIT, bind privilege termination to enforcement mechanisms across relevant tiers rather than only shortening timers in the approval UI.

## 9. Tier-by-tier incident response

### 9.1. Identify exposed objects and reduce impact

Open an incident record noting subject, issuer, tenant, client, resource, credential type, suspected exposure time, privileges, and related sessions. Avoid placing credential values in shared records. Use evidence references to connect systems.

Depending on evidence and impact, containment may include locking or restricting affected identities, blocking clients or workloads, disconnecting devices, terminating PAM sessions, and restricting resource access. For production systems, choose a scope sufficient to stop ongoing unauthorized use while coordinating with service owners to manage operational impact. Do not delay pre-authorized emergency actions just to wait for every log to arrive.

### 9.2. Revoking the right objects

| Object | Actions to consider | What that action does not guarantee on its own |
|---|---|---|
| Login session or session cookie | Invalidate server-side session, require reauthentication per policy | All access tokens and downstream sessions are immediately blocked |
| Refresh token or grant | Revoke grant/token family per provider capabilities | Already-issued access tokens immediately lose validity on every resource |
| Access token | Apply revocation, denylist, introspection, or resource-side controls if supported | Every system shares the same revocation semantics and latency |
| JIT privilege | End activation and update effective privileges | Open sessions or tokens carrying old claims terminate automatically |
| PAM gateway session | Terminate session and revoke session-opening tickets/tokens | Credentials already leaked externally can no longer be used |
| Vault lease or leased credential | Revoke lease and disable credential at target via supported mechanisms | All sessions already authenticated with that credential are disconnected |
| Actual secret that was read | Rotate or replace secret, update consumers, and invalidate old version | Login tokens or other persistence mechanisms are handled |
| Compromised sender-constrained key | Revoke credential/certificate or replace keys and bindings | Revoking a single token removes the ability to request or use other tokens |

Not every row needs to be applied in every incident. Scope must match actually affected objects and resulting access paths. If a secret is confirmed to have been read without authorization, merely revoking the token used to read it usually fails to address the full consequence.

Changing a password can be part of response if credentials or accounts were affected. Never assume changing a password revokes all cookies, refresh tokens, access tokens, API keys, and admin sessions; verify each system's behavior.

Do not rotate the issuer's entire signing key just because a single bearer token leaked. A copied token does not mean the signing key was lost. Rotating signing keys can disrupt many clients and is not the right revocation mechanism for every resource. Consider it only based on evidence of key compromise and corresponding key-management procedures.

### 9.3. Verifying containment effectiveness

After each critical measure, verify at enforcement points rather than only reading command-success status:

- Can the affected subject, grant, or session still mint new access tokens?
- Do resources reject revoked-scope credentials according to documented mechanisms?
- Have gateway sessions and target sessions actually terminated?
- Are rotated old credentials still accepted by target resources?
- Is there activity from other credentials, clients, or identities created during the incident?

Prefer testing with authorized verification accounts and environments, or reliable telemetry. Do not paste suspected stolen tokens into external tools to "check if still alive." If an investigation requires handling live credential samples, follow dedicated access permissions and evidence procedures.

### 9.4. Preserving evidence and recovering

Record timestamps, operators, objects, containment actions, results, and verification sources. Preserve logs from issuer, PAM, vault, endpoints, and target resources with provenance, integrity checks, and access history per investigative procedures.

Before restoring service, fix the leak cause: endpoint malware, logs containing tokens, clients sharing credentials, buggy apps, or overly broad integration permissions. Re-establish sessions from an appropriately vetted environment, re-grant least privilege, and monitor post-recovery. If break-glass access is used to maintain operations, clearly log user, time, purpose, and subsequent rotation or revocation.

## 10. Prevention in PAM design

### 10.1. Reducing token capture and reuse opportunities

Use managed admin devices, minimize unnecessary software and extensions, separate admin work from general web browsing, and limit cross-process data read permissions. Where end-to-end support exists, consider sender-constrained tokens with appropriately protected keys.

Across apps and infrastructure, enforce TLS with proper certificate validation, avoid passing credentials in URLs, scrub credentials from logs, and pass tokens only to components that truly need them. Inventory proxies, collectors, support agents, and diagnostic bundles since they may retain copies outside initial design assumptions.

### 10.2. Narrowing usage duration and scope

Select access token lifetimes matching sensitivity and operational needs. Short TTLs limit part of the usage window but do not stop immediate post-theft actions, address compromised refresh tokens, or replace authorization controls.

Enforce resource-specific audiences, narrow scopes or roles, and per-workload, per-environment identities. Restrict offline access or long-lived token issuance where tasks do not need them. For refresh tokens, use rotation and reuse detection when supported properly by the client model; verify revocation and concurrent-request behavior.

JIT narrows privilege duration, JEA narrows allowed actions, vaults reduce the need for humans to know secrets, and session monitoring improves detection. Overall effectiveness depends on whether targets enforce these limits and whether credentials leave the protected flow.

### 10.3. Designing revocability from the start

For every privileged access path, clearly answer who can revoke, which objects are revoked, impact on open sessions, expected latency, and verification evidence. Specifically check resources that self-validate tokens, caching layers, intermittently connected networks, and long-lived protocol sessions.

If an access path does not support immediate access token invalidation, document that limitation and add compensating controls such as short TTLs, gateway or resource-level controls, permission limits, and session termination capability. Do not promise "instant system-wide revocation" without enforcement evidence.

## 11. Defensive lab exercise with synthetic data

### 11.1. Setup and dataset

Execute on a synthetic event table or authorized lab environment. There is no need to collect, export, or reuse real tokens. Use non-authenticating references:

```text
02:00  jit_activated        subject=admin-lab-17 target=server-lab-a
02:01  pam_session_opened   subject=admin-lab-17 session=S-A device=D-A
02:02  api_allow            token_ref=T-A target=server-lab-a context=D-A
02:06  api_allow            token_ref=T-A target=vault-lab-b context=W-B
02:07  secret_read_denied   token_ref=T-A target=vault-lab-b context=W-B
02:09  grant_revoked        subject=admin-lab-17 grant=G-A
02:10  pam_session_closed   subject=admin-lab-17 session=S-A
02:11  api_allow            token_ref=T-A target=server-lab-a context=W-B
```

In this dataset, `W-B` is a workload outside the approved administrative flow. Event `api_allow` does not equate to reading a secret; rely on the specific operation type. Event `secret_read_denied` indicates that read failed, not that all other reads failed.

### 11.2. Tasks

1. Correlate events by subject, token reference, resource, and session; note cases lacking data for a conclusion.
2. Classify the anomalous signals at 02:06 and 02:07. Distinguish policy deviation from confirmed token theft evidence.
3. Explain at least two reasons why `api_allow` could appear at 02:11 after the grant revocation event.
4. Propose objects to inspect or revoke along with evidence sources to confirm enforcement.
5. Design a legitimate variant with a VPN IP change while keeping the same device and session to test false positives.
6. Design a variant without `token_ref`; adjust the detector's conclusion so it does not claim the same token.

### 11.3. Expected outcomes

A strong solution recognizes the need to investigate using `T-A` in context `W-B`, without concluding successful secret retrieval from a deny event. It also avoids treating grant revocation as proof that all access tokens are blocked immediately: the 02:11 request may stem from an access token still accepted, state caching, an alternate access path, or out-of-order logs. Additional data is needed to pick the cause.

The containment plan should cover grants, access tokens per real capability, PAM sessions, and derived credentials if any. The lab passes only when it specifies enforcement-point evidence and keeps raw credentials out of logs, not merely when it generates many alerts.

## 12. Common errors and key principles

| Misconception | Understanding to apply |
|---|---|
| "MFA is enabled so copied tokens cannot be used" | Check token type and usage-time constraints; issuance-time MFA does not verify the sender of every request |
| "A signed JWT cannot be replayed" | Signatures protect integrity and origin, not against reuse of a copy |
| "Decoding a JWT is enough to trust claims" | Claims must be verified according to the responsibilities and configuration of the accepting component |
| "An IP change equals token theft" | Use context and independent evidence; VPNs, proxies, and NAT create valid changes |
| "No new login means no unauthorized access" | Existing tokens or sessions can be used without creating a new interactive login |
| "When JIT expires, all sessions stop automatically" | Verify authorization at resources, gateway sessions, and downstream sessions |
| "Revoking refresh tokens or changing passwords handles all tokens" | Verify revocation scope per credential type and derived sessions |
| "Logging full tokens improves investigation accuracy" | Use audit references and minimal data; avoid creating new leak points |
| "An exposed token requires rotating system-wide signing keys" | Distinguish single-credential exposure from issuer signing-key loss; act on evidence |

Token theft must be addressed end-to-end from identity, device, and client to the PAM gateway, vault, and target resources. Effective defense combines least privilege, JIT/JEA, credential protection, behavioral monitoring, and verified revocation mechanisms. When an incident occurs, the decisive questions are what actions the credential holder can still perform, over which access paths, and what evidence confirms those capabilities have been blocked.
