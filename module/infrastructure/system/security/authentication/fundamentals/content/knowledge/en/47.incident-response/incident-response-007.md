# Incident credential revocation — Stopping exposed credentials from continuing to be used

An employee reports that their laptop may have had session cookies and refresh tokens stolen by malware. Simultaneously, the system detects an old refresh token being reused from another device, followed by a successful login. Operations needs to stop the attacker from continuing access, yet the account holds many credentials: password, passkeys, TOTP, recovery codes, session cookies, access tokens, refresh tokens, and a certificate used for an internal API. Changing only the password may fail to revoke issued sessions; revoking only the refresh token may not invalidate JWT access tokens; locking only the account may not block a copied workload credential.

**Incident credential revocation** is the controlled invalidation of related credentials, tokens, sessions, and permissions following indicators or evidence of compromise. The goal is to block the attacker's ability to continue authenticating or authorizing, limit blast radius, preserve investigative evidence, and restore access for the rightful owner. Revocation must align with credential type, blast radius, and state propagation across systems; a revoke action in one component does not mean every resource server has stopped accepting that credential.

This lesson belongs to the **Incident response** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. It connects credential revocation with credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners will know how to model trust boundaries and defend against phishing, replay, and login abuse; while designing verifiable containment, rotation, revocation, verification, and recovery workflows.

## 1. Learning Outcomes

After this lesson, learners can:

- Distinguish disabling, revoking, expiring, rotating, replacing, unlinking, and deleting credentials.
- Identify triggers and revocation scope in an authentication incident.
- Build an inventory linking principals, credentials, sessions, token families, devices, workloads, and downstream resources.
- Choose a containment order that stops continued attacker access without destroying evidence.
- Revoke passwords, MFA factors, passkeys, recovery codes, certificates, API keys, access/refresh tokens, and sessions.
- Explain revocation limitations of self-validated JWTs and design appropriate denylists, introspection, session epochs, or TTLs.
- Handle revocation propagation across distributed systems, caches, replicas, gateways, and service meshes.
- Coordinate revocation with rotation, re-enrollment, account recovery, and user notifications.
- Design rollback/contingency plans when a production workload or account credential is revoked by mistake.
- Verify old credentials are truly rejected across all relevant validators.
- Write runbooks, audit evidence, and test criteria for incident credential revocation.

## 2. What Credential Revocation Is and Is Not

A credential is proof used to authenticate or continue access: password, passkey/private key, TOTP secret, recovery code, client certificate, API key, client secret, access token, refresh token, or session cookie. When a credential is exposed, an attacker can use it until it expires or every acceptance point stops trusting it.

Commonly confused operations:

| Operation | Meaning | Example |
| --- | --- | --- |
| Disable | Temporarily prevent a credential/principal from being used per policy; reversible | Temporarily lock an account under investigation |
| Revoke | Mark a credential/grant/session as no longer accepted | Revoke a refresh token family |
| Expire | Credential naturally becomes invalid at a set time | Access token reaches expiry |
| Rotate | Replace an existing credential with a new one | Issue a new API key and retire the old key |
| Replace/re-enroll | Register a new credential after removing the old one | Remove a suspected exposed passkey, then add a new passkey |
| Unlink | Remove the relationship between an external identity/device and an account | Unlink an untrusted IdP account |
| Delete/destroy | Delete data/keys per policy and retention | Destroy an unneeded private key |

Revoking is not the same as immediately deleting a record. Retaining a tombstone or revoked state may be necessary so validators reject old credentials, audits preserve traceability, and credentials cannot be re-imported from backups. Disabling an account also does not automatically revoke every token, certificate, or API key issued to that account or workload.

### 2.1. Revoke vs. Rotate

Rotation creates a new credential and transitions the system to it. Revocation strips the old credential's privileges. During an incident, both are usually required: revoke the exposed credential, then issue a replacement through a verified process. Rotating without revoking the old version allows the attacker to keep using it during any overlap window.

### 2.2. Revoke vs. Logout

Logout normally ends a single client/server session via standard flow. Incident revocation must handle all related sessions, refresh families, tokens, devices, and credentials, while verifying the state has propagated to resource servers. Clearing cookies in a user's browser does not invalidate a copied cookie.

## 3. When Is Credential Revocation Needed?

Triggers may include:

- User reports a lost device, suspected malware, or password leak.
- Phishing, successful credential stuffing, or account takeover is detected.
- Refresh token reuse or session hijacking is confirmed.
- Private key, certificate, API key, or client secret is pushed to a repository or log.
- Employee departure, vendor contract termination, or workload decommissioning.
- Identity provider, KMS/HSM, secret manager, or signing key is compromised.
- MFA/passkey/recovery method is modified unexpectedly.
- Unauthorized access or policy violation is detected from a specific credential.
- Credential exceeds lifetime, lacks an owner, or fails baseline requirements.

Not every anomaly demands revoking an entire account. Evaluate confidence, credential type, principal privileges, evidence of unauthorized use, and blast radius. When there is evidence of credential theft or signing-key exposure, containment must be proportionally fast and broad.

## 4. Scope Model: From Principal to Every Credential Acceptance Point

One principal may hold many credentials, and one credential may grant access to many resources. Before revoking, map the relationships:

~~~mermaid
flowchart TD
    P[Principal / workload identity] --> C[Credential inventory]
    C --> PW[Password]
    C --> MFA[MFA factors / passkeys]
    C --> CERT[Certificates / API keys]
    P --> S[Sessions]
    S --> AT[Access tokens]
    S --> RT[Refresh token families]
    C --> F[Federated identities / grants]
    AT --> R[Resource servers]
    RT --> AS[Authorization server]
    CERT --> M[Service mesh / APIs]
    F --> IDP[Identity providers]
~~~

### 4.1. Questions to Answer

- Which principal is affected: a single user, a user group, a service account, a tenant, or the whole organization?
- Which specific credential was exposed, and where might it have been copied?
- Can the credential mint other credentials, such as a refresh token or signing key?
- Which tokens/sessions were issued from that credential?
- Which resource servers, API gateways, service meshes, or applications accept it?
- Are any external identities, delegated grants, workload roles, or recovery channels involved?
- Could the credential be cached in browsers, mobile devices, CI/CD, container images, backups, or replicas?
- Is the credential shared among multiple principals? If so, revocation scope may be larger than expected.

### 4.2. Inventory Must Be Trustworthy

Inventories should come from the identity provider, credential registry, session store, certificate authority, secret manager, API gateway, and service owners. An outdated spreadsheet or user self-report may miss orphaned credentials. If you do not know where a credential was issued, you cannot confirm full incident containment.

## 5. Incident Revocation Workflow

A workflow can be organized into steps:

1. **Declare and scope:** confirm incident type, suspected affected principals/credentials, and urgency.
2. **Preserve evidence:** save events/audits, token references, certificate serials, timestamps, and detection source; do not store extra raw secrets.
3. **Contain issuance:** prevent the attacker from receiving new credentials or refreshing privileges from compromised credentials.
4. **Revoke active access:** revoke related sessions, refresh families, tokens, keys/certificates, and grants.
5. **Propagate:** push revocation state to IdPs, gateways, resource servers, caches, and downstream validators.
6. **Verify denial:** test old credentials against acceptance points and confirm rejection.
7. **Rotate and recover:** issue new credentials via verified channels; recover accounts/devices/workloads.
8. **Monitor:** monitor old credentials, new logins, recovery, and post-containment behavior.
9. **Close and learn:** document scope, timing, exceptions, evidence, and improvements.

The order may vary by incident. If a signing key or identity provider is compromised, contain the authority before trusting new tokens. If only a single session cookie leaked, revoke that specific session and inspect credentials used within it.

### 5.1. Preserve Evidence Before Destruction

Record credential references, session/token family IDs, certificate serials, key versions, issuers, audiences, timestamps, and relevant validators. Never copy passwords, OTPs, bearer tokens, or private keys into tickets/chat. If forensic capture is needed, use a dedicated evidence handling procedure with encryption and restricted access.

### 5.2. Containment Does Not Wait for Perfect Analysis

When there is clear evidence a credential was stolen, prioritize stopping the attacker from continuing to use it. You may revoke before knowing the full blast radius, while clearly recording assumptions and monitoring impact. For operations that could disrupt production broadly, coordinate with the incident commander/service owners and use scoped containment where possible.

## 6. Revoking Passwords and Related Credentials

Passwords are not tokens with a revoked state in every system. The standard approach is invalidating the old verifier via a password reset or credential version change and requiring the user to set a new password.

### Steps

- Identify the account and potentially exposed password verifier.
- Require a reset via a verified recovery flow, or set a `password-reset-required` flag.
- Increment the password credential version/revocation epoch if the application supports it.
- Revoke sessions/refresh tokens issued before or after the compromise time per policy.
- Invalidate old reset links and pending challenges.
- Assess password reuse risk and advise changing it on other services if the user reused it.
- Use a modern password KDF when creating the new verifier; never send new passwords via email/chat.

Changing a password does not automatically terminate all sessions. Some systems check the password only at login; already-issued access tokens may remain valid. Combine password changes with session/token revocation and validator policies.

## 7. Revoking MFA, Passkeys, and Recovery Methods

An account takeover may start with a password yet persist via an attacker-added MFA factor, passkey, or recovery method. Inspect all authenticators, not just the initial factor.

### 7.1. TOTP and Authenticator Apps

- Revoke/disable the suspected exposed TOTP credential or secret.
- Cancel pending enrollment challenges/sessions.
- Require re-enrollment through a verified flow.
- Never ask users to send TOTP seeds or codes to support.
- If a secret backup/sync was compromised, evaluate every device holding that secret.

### 7.2. Push MFA and Security Keys

- Revoke compromised registrations/device bindings.
- Inspect push approval, deny, timeout, and number-matching events.
- Remove authenticators only after a sufficiently trusted recovery path is available to avoid locking out the rightful owner.
- Require re-enrollment from a verified device/channel.
- Check whether the attacker added a factor of their own.

### 7.3. Passkeys/WebAuthn

Passkeys are typically public-key credentials bound to an RP ID and credential record. Servers can disable/delete the credential record or mark it revoked per policy; they cannot erase the private key from every synced user device. Instruct the user to remove the passkey from their authenticator/device if a device was lost, while revoking the credential server-side and terminating created sessions.

Inspect credential ID, user handle, authenticator metadata, and registration time. Do not rely on the device display name to decide which credential to revoke.

### 7.4. Recovery Codes and Recovery Channels

- Revoke the entire issued recovery code set if exposure is suspected.
- Generate a new code set after verifying the user.
- Revoke old reset tokens, email verification tokens, and recovery challenges.
- Verify recovery email/phone/backup contacts were not altered by the attacker.
- Audit support overrides, recovery requests, and identity proofing evidence.

A recovery method can be a stronger entry point into an account than a password. If the primary mailbox is compromised, sending a reset link to that same mailbox is not independent recovery.

## 8. Revoking Sessions, Access Tokens, and Refresh Tokens

### 8.1. Sessions

The session store should support revocation by session ID/reference, principal, device, or timestamp. Once a session is revoked, all subsequent requests must be rejected where session state is checked. If session state is cached, define TTLs and propagation SLAs.

Never log session cookies in audits. Use opaque session references to correlate events.

### 8.2. Refresh Token Families

Refresh token rotation must maintain token family state. When a refresh token shows signs of exposure:

- Revoke the exposed token and descendants in the family per policy.
- Halt issuance of new access tokens from that family.
- Record reuse/compromise events.
- Handle legitimate retries if verified operation IDs/client bindings exist.
- Inspect related sessions/devices and other families for the same principal if needed.

Revoking only the refresh token does not necessarily invalidate currently active access tokens.

### 8.3. JWT Access Tokens

Signed, self-contained JWTs are typically validated offline by resource servers. Marking a JWT revoked in the issuer's database does not invalidate its signature. Strategies:

- **Short TTL:** bound the remaining time a token can be used.
- **Introspection/reference tokens:** resource servers query the authority on token status.
- **Denylist:** check revoked token IDs/`jti` or session references.
- **Revocation epoch:** tokens carry a version/issued-at; resource servers compare against principal/session state.
- **Sender constraint:** DPoP/mTLS makes standalone copied tokens hard to use from another client.

Choose strategies based on latency, availability, privacy, and urgency. If an API checks only signatures and expiry without checking revocation state, explicitly note that JWTs remain valid until expiry.

### 8.4. Refresh Must Not Revive Revoked Privileges

The refresh endpoint must verify account status, grant, token family, credential version, and revocation state before issuing new tokens. Never check only the refresh token's signature. If the principal is disabled or the session is revoked, refreshes must be denied per policy.

## 9. Revoking Certificates, API Keys, and Client Secrets

### 9.1. Certificates

- Identify issuer/CA, serial number, SAN, subject, and workloads/services using the certificate.
- Revoke the certificate at the CA or identity authority.
- Update CRL/OCSP/trust bundles per the deployed mechanism.
- Verify TLS terminators, gateways, service meshes, and clients reload state.
- Issue a new certificate with a new private key; never reuse a suspected exposed key.
- Verify the old certificate is rejected at every relevant validator.

Some validators do not check OCSP/CRL in real time or use long caches. In such cases, update trust bundles, denylist serials, retire compromised CAs/issuers, or lower TTLs per plan. Revoking at the CA without checking validators can create a false sense of security.

### 9.2. API Keys and Client Secrets

- Disable the old key at the API gateway/provider/receiving service.
- Locate all copies in secret managers, CI/CD, environments, container images, and backups.
- Create separate new keys per workload/client with narrow scopes and appropriate expiry.
- Update consumers in a controlled rollout.
- Verify the old key is rejected; monitor requests still attempting the old key.
- Purge unneeded copies per retention and evidence policies.

If a secret is shared across multiple services, treat the entire consumer group as blast radius. Avoid retaining shared secrets post-incident if transitioning to workload identity/federation is possible.

### 9.3. Signing Keys and Issuer Compromise

If a private signing key used to sign JWTs/certificates leaks, the impact is far graver than a single stolen token: attackers can mint forged tokens trusted by validators. You must:

- Stop signing with the compromised key.
- Rotate the key and update JWKS/trust bundles/certificate chains.
- Determine how long validators cache the old public key.
- Revoke/deny tokens issued by that key per key ID/issuer policy.
- Force re-authentication and reissue credentials if necessary.
- Investigate all tokens/assertions signed during the suspicious window.

Do not merely delete the key from KMS and overlook validators still caching old public keys or trust chains.

## 10. Workload Identities, Federation, and CI/CD Credentials

Workload credentials can exist outside user accounts:

- SPIFFE SVIDs or workload certificates.
- Cloud managed identities and access tokens.
- Kubernetes service account tokens.
- Federated OIDC assertions from CI/CD.
- Service account keys, API keys, or pipeline secrets.
- mTLS private keys and trust bundles.

When a workload is compromised:

1. Suspend or disable identity issuance for the affected workload/subject.
2. Revoke SVIDs/certificates/tokens or cloud grants at the authority.
3. Stop the compromised workload runtime, pod, VM, node, or pipeline.
4. Remove invalid role bindings and federation trust conditions.
5. Rotate private keys/secrets and verify image/build provenance.
6. Redeploy a clean workload with a new identity if needed.
7. Verify resource servers no longer accept old credentials.

Do not delete service accounts before collecting identity references and required audits. In Kubernetes/cloud, deleting a pod/VM does not automatically invalidate tokens copied outside.

## 11. Revocation Propagation in Distributed Systems

Credentials may be accepted at many validators: IdPs, API gateways, service meshes, backends, caches, CDNs, database proxies, and workers. A revoke command must reach all these points within SLA.

~~~mermaid
flowchart TD
    I[Incident command] --> A[Identity authority / token store]
    A --> E[Revocation event / outbox]
    E --> G[API gateways]
    E --> R[Resource servers]
    E --> M[Service mesh / certificate validators]
    E --> C[Session and token caches]
    G --> V[Verification checks]
    R --> V
    M --> V
    C --> V
    V --> D[Old credential denied]
~~~

### 11.1. Authoritative Source of State

Identify which system is the source of truth for revoked state. Validators should not guess from client-sent events or unversioned caches. Use events with integrity protection, sequence/version numbers, and durable retries.

### 11.2. Cache Invalidation

Caches may keep returning active results after revocation. Implement:

- TTLs bounded by risk level.
- Push invalidation or polling/version checks.
- Cache keys containing issuer, token/session reference, principal, and tenant if needed.
- Handling for duplicate/out-of-order events.
- Purging stale caches when a newer version arrives.
- Metrics for propagation lag and validator acknowledgements.

### 11.3. Fail-Open vs. Fail-Closed

If the revocation service is unavailable, decisions depend on sensitivity. Sensitive resources may fail closed or require re-authentication; less sensitive systems may accept unexpired caches within an approved SLA. Never allow validators to default to trusting credentials indefinitely when revocation state is unreachable.

### 11.4. Revoke Propagation SLA

Define the maximum duration from revocation commit until every relevant validator rejects the credential. For instance, a short-lived access token may be bounded by TTL; a privileged session may require near-real-time push revocation. SLAs must be measurable, not merely targets on paper.

## 12. Revocation Order and Limiting Blast Radius

No single fixed order fits every incident. A common sequence is:

1. Block the attacker from obtaining new credentials: suspend issuance, revoke refresh grants, or disable compromised clients.
2. Revoke sessions/tokens with evidence of compromise.
3. Revoke the root exposed credential (password, passkey, key, certificate, API key).
4. Revoke downstream grants, role bindings, and delegated tokens.
5. Remediate compromised devices/workloads.
6. Rotate signing keys/CAs if trust authorities were affected.
7. Verify validators and downstream systems have enforced changes.

If a signing key/CA is compromised, prioritize authority trust boundaries before issuing new credentials. If only one user session leaked, do not revoke the entire tenant unless evidence shows broader scope.

### 12.1. Blast Radius by Incident Type

| Incident | Revocation Scope to Evaluate |
| --- | --- |
| Single user password exposed | Password verifier, sessions, refresh families, reset challenges, recovery activity |
| Lost device | Device-bound passkeys/factors, sessions/tokens on device, device trust |
| TOTP seed exposed | Factor record, pending challenges, recovery codes if from the same leak source |
| Stolen refresh token | Token family, session, descendant tokens, access token policy |
| Single service API key exposed | Key, workload grants, downstream permissions, all consumers sharing the key |
| mTLS private key exposed | Certificate, trust mapping, workload sessions, and key copies |
| IdP signing key exposed | Tokens/assertions signed with the key, validator trust, federation, and downstream grants |
| Workload node compromised | Workload identities on node, credentials issued from node, service account/role bindings |

## 13. Rotation and Restoring Access

After containment, legitimate users or workloads need new credentials. Recovery must occur over a still-secure trust path.

### 13.1. User Recovery

- Verify the user via a method independent of the exposed credential.
- If primary email/phone is suspected compromised, do not use it as the sole verification channel.
- Revoke affected credentials/factors and old sessions.
- Enroll new password/passkey/MFA with explicit confirmation.
- Generate new recovery codes and invalidate the old set.
- Send notifications via verified contacts; report which devices/sessions were revoked.
- Inspect account linking, email, phone, forwarding rules, and altered permissions.
- Require step-up before sensitive actions during recovery if risk remains elevated.

### 13.2. Workload Recovery

- Verify image/build artifacts and deployment pipeline are clean.
- Generate a new key pair; old private keys must never be reused.
- Issue new workload identities/certificates/tokens from a trusted authority.
- Assign least-privilege roles/scopes.
- Update consumers via rolling deployment.
- Verify old credentials are rejected and the new workload operates properly.

### 13.3. Overlap During Rotation

Overlap may be needed for zero-downtime rollout, yet during an incident where old credentials are exposed, overlap leaves a window for attackers. If overlap is unavoidable:

- Keep duration short, with a firm deadline and owner.
- Constrain the old credential by source/client if possible.
- Monitor every request using the old credential.
- Grant no additional permissions to the old credential.
- Provide a kill switch to end overlap early.
- Verify after the deadline that the old credential is rejected.

## 14. Notification, Support, and Evidence

User notifications must:

- Describe the event type at an understandable level.
- Instruct users to open the official app/site, never clicking unfamiliar links.
- Specify which sessions or methods were revoked if confirmed.
- Guide users on safely re-enrolling credentials.
- Never ask users to send passwords, OTPs, recovery codes, or private keys to support.
- Provide an opaque incident reference code.

Support teams need clear identity verification procedures, revocation permissions, and escalation paths. Support overrides require auditing, rationale, approvers, and narrow scope. Never use security questions or personal info as the sole verification method.

### 14.1. Evidence to Retain

- Incident ID, detection timestamp, and decision makers.
- Principal/credential/session/token family references.
- Issuer, audience, key version, certificate serial, or workload identity.
- Revoke commands and commit outcomes.
- Validators/resource servers that acknowledged state.
- Timestamps when old credentials began failing at each checkpoint.
- Newly issued credentials and verified recovery methods.
- Exceptions, propagation failures, rollbacks, and rationales.
- Notification/communication status.

Never store raw secrets in incident tickets. Evidence requires integrity, access control, retention, and auditing.

## 15. Pseudocode: Coordinating Credential Revocation

Conceptual example for an incident coordinator:

~~~ts
async function containCompromisedPrincipal(incident, principalRef) {
  const scope = await inventory.resolveCredentialGraph(principalRef);

  await incidentStore.recordScope({
    incidentId: incident.id,
    principalRef,
    credentialRefs: scope.credentialRefs,
    sessionRefs: scope.sessionRefs,
    tokenFamilyRefs: scope.tokenFamilyRefs,
    workloadRefs: scope.workloadRefs
  });

  // Prevent further privilege issuance from compromised refreshes/grants.
  await identityAuthority.suspendRiskyIssuance({
    principalRef,
    incidentId: incident.id
  });

  const revokeResults = await revocationCoordinator.revoke({
    principalRef,
    sessionRefs: scope.sessionRefs,
    tokenFamilyRefs: scope.tokenFamilyRefs,
    credentialRefs: scope.compromisedCredentialRefs,
    grantRefs: scope.grantRefs,
    reason: "SECURITY_INCIDENT"
  });

  await propagation.waitForRequiredValidators({
    revocationRefs: revokeResults.references,
    deadline: incident.revocationSla
  });

  const verification = await verifierProbe.checkOldCredentials({
    references: revokeResults.references,
    validators: scope.acceptingValidators
  });

  if (!verification.allDenied) {
    await incidentStore.escalate({
      incidentId: incident.id,
      reason: "REVOCATION_PROPAGATION_INCOMPLETE",
      pendingValidators: verification.pendingValidators
    });
    return { status: "CONTAINMENT_INCOMPLETE" };
  }

  return { status: "CONTAINED", evidenceRef: verification.evidenceRef };
}
~~~

This is pseudocode, not a production API. Verify authorization of the human/automation calling revoke, idempotency, partial failures, event outbox, rate limits, retries, and auditing. Never delete inventories/evidence before confirmation. If any validator has not received revocation, do not declare incident containment complete.

## 16. Sample Runbook: Suspected Exposure of a User's Refresh Token

**Scenario:** a consumed old refresh token reappears from a different context; it is unclear whether this is a legitimate retry or an attacker.

### Triage

1. Pull events from the authorization server; verify producer and token family state.
2. Check operation ID, client binding, timing, and refresh history to rule out legitimate retries.
3. Identify the user, sessions, devices, and access tokens issued from the family.
4. Check account privileges, recovery methods, MFA/passkey changes, and sensitive actions.

### Containment

1. If reuse is unexplained, revoke the refresh family and related grants.
2. Revoke related sessions/devices per policy.
3. Block current access tokens via introspection/denylist/session epoch if supported; otherwise, note remaining TTL and tighten controls.
4. If there is evidence the root credential leaked, reset the password or revoke the corresponding authenticator.
5. Notify via verified contacts and require recovery if needed.

### Verification

1. Replay the old refresh token against the token endpoint in a safe testing/verification environment and confirm rejection.
2. Verify descendant tokens cannot refresh.
3. Verify APIs/resource servers reject sessions/access tokens within SLA.
4. Verify caches/gateways/replicas received the revocation.
5. Monitor requests continuing to use old credentials.

### Recovery and Closure

1. Verify the user via an independent method.
2. Issue fresh sessions and credentials.
3. Verify passkeys/MFA/recovery methods and account linking.
4. Record audits, propagation times, and any exceptions.
5. Close the incident once containment and recovery evidence is complete.

## 17. Acceptance Criteria and Testing

| Scenario | Expected Result |
| --- | --- |
| User password compromised | Old password no longer authenticates; related sessions/tokens handled per policy |
| User changes password yet old sessions persist | Old sessions revoked or remaining lifetime/restrictions explicitly documented and controlled |
| Consumed refresh token reappears | Family reuse policy triggers; no new tokens issued from old credential |
| Access JWT revoked yet API checks only signature | Test proves limitation; TTL/introspection/denylist/epoch enforced per SLA |
| TOTP seed exposed | Old factor disabled; new seed enrolled via verified recovery |
| Passkey on lost device | Server-side credential record revoked; related sessions handled; user instructed to remove synced copy if needed |
| Recovery codes exposed | Old code set disabled; new set issued post-verification |
| Certificate private key exposed | Old certificate revoked/denied at all validators; new key pair generated |
| Shared API key exposed | All known consumers inventoried; old key rejected and new keys have separate owners/scopes |
| IdP signing key compromised | Issuance halted/rotated; validator trust and tokens signed by old key addressed |
| Workload node compromised | Related workload identities/credentials revoked; clean workload redeployed |
| Duplicate revocation event | Processed idempotently without conflicting state |
| Late or out-of-order revocation event | Version/sequence prevents stale state from overwriting revoked state |
| One validator offline | Incident not marked contained until validator verifies or approved fallback is active |
| Cache still returns credential active | Invalidation/TTL/epoch brings cache to rejected state within SLA |
| Rotation overlap active | Has owner/deadline/monitoring; old credential retired on schedule |
| Recovery via suspected compromised email | Independent proofing channel used; reset link not sole proof |
| Accidental revocation of workload credential | Trusted re-issuance path, audit, and service recovery available |
| Alert reports revoke success yet resource still accepts | Verification failure detected; containment incomplete |
| Incident closed | Has inventory, revoke results, propagation evidence, recovery record, and owner |

### Operational Metrics

Track time from detection to revoke commit, propagation time to last validator, validator acknowledgement rate, count of old credentials still attempted, count of revoked sessions/token families, count of newly issued credentials, rotation errors, orphaned credentials, and recovery time. Measure SLAs separately for user sessions, privileged accounts, workload credentials, and signing authorities.

## 18. Self-Check Exercise

An employee reports a lost laptop after signing in to the system. The identity provider detects refresh token reuse; the account has a password, two passkeys, TOTP, recovery codes, and multiple sessions. The employee also has access to an internal application via a workload integration. APIs use short-lived JWT access tokens and the service mesh uses mTLS.

Tasks:

1. Identify the credential/session/token inventory to collect.
2. Distinguish evidence to preserve from secrets that must never enter tickets.
3. Establish containment order and explain why changing the password alone is insufficient.
4. Design revocation for the refresh family, sessions, access JWTs, and related passkeys.
5. Determine when to revoke TOTP/recovery codes vs. keeping trustworthy authenticators.
6. Check whether integration/workload credentials could be affected by the lost device or exposed tokens.
7. Design propagation verification for the gateway, APIs, and service mesh.
8. Design a recovery flow and user notification over verified channels.
9. Write test cases for cache outage, offline validator, duplicate retry, and accidental revocation.

**Evaluation Hint:** A strong solution includes an inventory mapped by credential-session-token relationships, evidence-driven containment, awareness of JWT limits, per-validator revocation verification, rotation with fresh credentials, and independent recovery. Never mark complete solely because the identity provider returned success on the revoke call.

---

**Key Takeaway:** Incident credential revocation is the process of blocking compromised credentials everywhere they might be accepted. Identify the principal and credential graph, safely preserve evidence, stop new issuance/refreshes, revoke related sessions/tokens/factors/keys/grants, propagate state to validators, and **verify old credentials are genuinely rejected**. Only after containment should you recover with fresh credentials over verified channels. Changing a password, deleting a cookie, or marking a token revoked in one isolated service does not prove the entire system is safe.
