# Credential leak — Responding when credentials are exposed

## 1. What Is a Credential Leak?

A **credential leak** is an incident in which a secret or authentication material is disclosed to an unauthorized party, or is stored/transmitted in a place where access control is no longer assured. Leaked credentials may include passwords, TOTP seeds, recovery codes, API keys, client secrets, private keys, certificate bundles, refresh tokens, session cookies, or recovery data capable of re-granting access.

Example: a developer accidentally commits an API key to a public repository. Even though the commit is deleted minutes later, the key may already have been scanned and copied by bots. Deleting the line of code does not revoke the exposed secret. Responders must identify which workload the key belongs to, its scopes and permissions, when it could have been accessed, which services use the key, and then revoke/rotate it and investigate prior activity before replacement.

In the **Incident response** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, the credential leak topic connects credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners need to know how to model trust boundaries and defend against phishing, replay, and login abuse; more importantly, they must turn leak detection into a concrete workflow of containment, revocation, recovery, and recurrence reduction.

**A credential leak does not mean every exposed secret has already been used**, nor can a publicly exposed secret be assumed safe merely because no anomalous login has been observed. Handling must depend on credential type, privilege scope, exposure duration, attacker reachability, and evidence of use.

## 2. Distinguishing Exposure, Leak, Compromise, and Misuse

These terms describe different severity levels:

| Term | Meaning | Example |
| --- | --- | --- |
| **Exposure** | A credential appears in a location or context that may lack proper protection, without knowing who accessed it. | A secret sits in an internal log with broad read permissions. |
| **Leak** | A credential has been disclosed outside authorized boundaries or appears in an uncontrolled location. | An API key is pushed to a public repository. |
| **Compromise** | There is evidence or a credible basis that an attacker obtained the ability to use the credential or associated privileges. | A key is used from an unfamiliar workload to call APIs. |
| **Misuse** | A credential is used without authorization, even if the leak source is not yet clear. | A valid session accesses data outside intended purpose. |
| **Credential theft** | An attacker actively obtains a credential via phishing, malware, dumps, or social engineering. | A user enters their password on a fake page. |

Do not wait to prove misuse before containing. For exposed private keys, refresh tokens, or high-privilege API keys, the mere possibility of copying is usually enough to trigger rotation/revocation per policy. For exposure confined within controlled systems, scoping may be needed before choosing an action.

## 3. Objectives of Credential Leak Incident Response

A sound process must achieve these objectives:

1. **Protect people and systems:** safeguard affected users, data, and services.
2. **Contain access:** stop the exposed credential from continuing to grant access.
3. **Preserve evidence:** retain evidence required for investigation without making additional copies of the secret.
4. **Determine scope:** identify related credentials, accounts, tenants, services, token families, and data.
5. **Eradicate persistence:** locate and remove sessions, keys, federation links, or access mechanisms created by the attacker.
6. **Recover safely:** issue replacement credentials and restore operations with appropriate assurance.
7. **Communicate clearly:** notify the right people at the right level without disclosing new secrets.
8. **Learn and improve:** fix root causes, preventive controls, and detection capabilities.

Response is not just changing a password. If an attacker used the credential to create sessions, add a passkey, issue another API key, or alter recovery channels, those access paths must be investigated and handled individually.

## 4. Trust Boundaries in Credential Leak Handling

Incidents typically traverse multiple components:

~~~mermaid
flowchart TD
    SRC["Detection sources<br/>user, scanner, SIEM, provider"]
    TRIAGE["Incident triage<br/>classify + scope"]
    AUTH["Identity / credential authority"]
    SECRETS["Secret manager / KMS / PKI"]
    SESSIONS["Session and token services"]
    DOWN["Downstream APIs / workloads"]
    EVIDENCE[("Evidence store")]
    COMMS["Verified communication"]
    SRC --> TRIAGE
    TRIAGE --> EVIDENCE
    TRIAGE --> AUTH
    AUTH --> SECRETS
    AUTH --> SESSIONS
    SECRETS --> DOWN
    SESSIONS --> DOWN
    TRIAGE --> COMMS
~~~

The incident commander coordinates scope and decisions by severity. The identity/credential authority is where credentials can be suspended or revoked. Secret managers, KMS, and PKI manage keys/secrets respectively. Session/token services handle issued sessions and tokens. Downstream services must verify the updated state. The evidence store must be separated from environments the attacker may control.

Do not let the person discovering the incident send plaintext credentials over email, chat, or tickets. Use a secret reference, credential type, discovery location, and timestamp. Only approved people/roles may access necessary evidence.

## 5. Sources of Credential Leak Detection

Incidents may be detected from many sources:

- Secret scanning detects a key in source code, commits, artifacts, or images.
- Cloud/IdP providers alert that a credential was used from an unfamiliar source.
- SIEM detects anomalous logins, token exchanges, or API usage.
- Users report entering a password into a phishing site.
- Developers or employees accidentally send files containing secrets.
- Logs/APMs/crash reports contain tokens or cookies.
- Repositories, package registries, object storage, or backups become public.
- Endpoint detection finds malware stealing browser/session credentials.
- Certificate authorities or KMS alert on unusual key exports/operations.
- Third-party vendors notify of a data breach.

Each source has different reliability and latency. A scanner finding a secret does not prove the key was used; however, a public repository may have been crawled before detection. Provider alerts may confirm usage, but require verifying the exact account, region, and credential.

## 6. Triage: Identifying Credential Type and Severity

Minimum information to collect:

- Credential type and its identifier/reference.
- Principal, tenant, application, workload, or service owner.
- Permissions, scope, audience, and resources the credential can access.
- Where the credential appeared and who could read it.
- Creation time, exposure time, and detection time.
- Whether the credential is still active or already expired/revoked.
- Whether there is evidence of anomalous usage.
- Derived sessions, tokens, child keys, or links created from the credential.
- Feasibility of rotation/revocation and service impact.

Do not include plaintext secrets in triage reports. To identify a specific secret, use a credential ID, key version, or safe fingerprint per internal procedure.

### Reference Severity Matrix

| Level | Indicators | Handling Direction |
| --- | --- | --- |
| **Critical** | Privileged private key/credential exposed publicly; confirmed attacker use; multi-tenant or control-plane impact. | Incident commander, emergency containment, revocation, and broad-scope investigation. |
| **High** | Password, refresh token, API key, or certificate with sensitive privileges exposed outside trust boundaries. | Early suspension/revocation, assess sessions/tokens and downstream access. |
| **Medium** | Secret in internal space with broad read permissions or limited exposure, no misuse evidence yet. | Restrict access, verify audience, risk-based rotation, and monitoring. |
| **Low** | Placeholder, disabled test credential, or data unusable for authentication. | Confirm not a real secret, record, and remediate emission source. |

Severity must be based on impact and exploitability, not solely on the name of the credential type. An API key reading only public data differs from one with identity admin rights; a disabled test token differs from a production refresh token.

## 7. Coordinating and Triggering Incident Response

When an incident is determined to be sufficiently severe:

1. Create an incident ID and assign an incident commander.
2. Identify the owner of the account/service/credential.
3. Choose verified out-of-band communication channels.
4. Record the timeline and containment decisions.
5. Assign identity, platform, endpoint, cloud, legal/privacy, or customer support teams based on scope.
6. Set escalation criteria and status update cadence.
7. Restrict access to evidence and secrets.

Never ask users to send passwords, OTPs, or tokens to prove exposure. Never share secrets in tickets/chat to “verify together.” If verification is needed, use a scanner or operate directly within the secret manager under least privilege.

## 8. Preserving Evidence Before and During Containment

Containment must be fast, yet some evidence can disappear when revoking or deleting resources. Collect at least high-value data:

- Credential reference, type, owner, and status.
- Exposure location, URL/repository/path, or system reference.
- Commit ID, artifact digest, or object version if applicable.
- Detection timestamp and detection source.
- Audit events for creation, reads, uses, rotation, and revocation.
- Login/session/token/API activity within the relevant window.
- KMS/PKI/secret manager access metadata.
- Account, MFA, recovery, role, and federation changes.

Do not store exposed secrets in evidence if unnecessary. If forensic retention is strictly required, place them in an encrypted evidence vault with highly restricted permissions, access auditing, and purposeful retention. Usually a fingerprint, metadata, and redacted copy suffice.

### Chain of Custody

For evidence requiring preservation:

- Record collector, timestamp, source, and method.
- Hash exported artifacts/logs and record hashes in an evidence manifest.
- Keep originals read-only; analyze copies.
- Log every access, transfer, and export.
- Synchronize clocks and retain both occurred time and collection time.
- Do not modify original logs to strip secrets; create a separate redacted copy.

## 9. Containment: Stopping Further Credential Use

Containment depends on credential type and compromise level. Options include:

- Suspend or revoke the credential at the authority.
- Disable the account or temporarily restrict the affected authentication method.
- Revoke related sessions, refresh token families, and grants.
- Rotate secrets/keys and update consumers.
- Block abused issuers, certificates, or API principals.
- Temporarily reduce scopes/permissions.
- Block attack sources per risk policy, without relying solely on IPs.
- Pause sensitive workflows during verification.

Containment must be confirmed at every verifier. A credential revoked at the IdP may still be accepted by a resource server using stale caches. Determine propagation SLAs and verify empirically after changes.

## 10. Password Leaks

When a password is exposed:

1. Assess the account, tenant, privileges, and possibility of password reuse on other services.
2. Force a password reset via an official flow; never ask users to send new passwords to support.
3. Inspect and revoke sessions/refresh tokens per policy, especially if there are signs of successful login.
4. Increment the security epoch or log out all sessions if needed.
5. Check whether MFA, recovery channels, passkeys, and email/phone were modified.
6. Check for credential stuffing or logins from unfamiliar sources after the exposure time.
7. Recommend unique passwords and a password manager; check exposed passwords in a privacy-preserving manner.

Changing a password does not automatically revoke previously created sessions. If the attacker added an authenticator or changed the recovery email, those credentials and links must be addressed. For privileged accounts, step-up and independent verification may be required before reopening.

## 11. Exposed or Lost Passkeys and Security Keys

Passkey/WebAuthn private keys are typically kept inside an authenticator. A “passkey leak” may mean a lost device, a compromised sync account, a controlled authenticator, or compromised credential backup/sync.

Response:

- Identify the credential ID and authenticator type: device-bound or syncable.
- Suspend/revoke the affected credential at the relying party.
- If a device is lost, revoke related bindings/credentials and sessions per policy.
- If a platform sync account is compromised, handle both that account and all synced devices.
- Inspect new enrollments, sign-ins, and unusual recovery events.
- Use a backup authenticator or sufficient-assurance recovery to register a new passkey.
- Do not attempt to extract private keys or copy non-exportable keys.

The public key stored on the server is not a secret; the private key or ability to use the authenticator is the asset to protect. Credential revocation must rely on the credential ID and state at the RP.

## 12. TOTP, Push MFA, and Recovery Codes

### TOTP Secrets

If a TOTP seed is exposed, the attacker can generate valid codes. Revoke the old binding, generate a new secret after verifying the user, and check for anomalous usages. Do not merely change the password while keeping an exposed TOTP secret.

### Push Authenticators

If a push device is lost or controlled, revoke the binding and inspect approvals near the compromise time. If there are signs of MFA fatigue, examine login transactions, push counts, denials/approvals, and risk context.

### Recovery Codes

If recovery codes are exposed, atomically consume/revoke the entire active code set and issue a new set after verification. Consumed state must update atomically to prevent concurrent double-use. Never send the new code set via email or chat.

### Do Not Downgrade Assurance During Recovery

If the primary MFA method is compromised, do not automatically fall back to weak SMS/email merely for quick recovery. Choose independent evidence matching the risk and account sensitivity; for privileged accounts, dual control or additional verification is required.

## 13. Exposed API Keys and Client Secrets

API keys/client secrets can usually be used immediately by anyone holding them. Upon detection:

1. Identify the key ID, owner, scope, tenant, environment, and consumers.
2. Inspect usage logs from the earliest possible exposure time.
3. Generate a new key via the secret manager if service continuity is needed.
4. Update consumers through a secure deployment process.
5. Verify consumers use the new key.
6. Revoke the old key and verify verifiers received the state.
7. Review child keys, token exchanges, or credentials created using the old key.
8. Investigate data read, modified, exported, or deleted.

Do not merely delete the key from the repository. Git history, forks, caches, build artifacts, container images, and logs may still contain the secret. Run secret scanning across all locations where it may have been copied.

For workloads with many consumers, rotation can use a brief, controlled overlap: issue the new key, migrate consumers, confirm, then revoke the old key. Overlap must have a deadline, monitoring, and must not be used if the old key is actively exploited by an attacker.

## 14. Exposed Certificates and Private Keys

A public certificate is not a secret; its corresponding private key is the secret that may allow signing, client authentication, or decryption depending on key usage.

If a private key is compromised:

- Identify certificate serial, issuer, key usage, subject/SAN, and relying parties.
- Revoke the certificate at the CA per PKI policy and publish status via CRL/OCSP or equivalent mechanism.
- Generate a new key pair; do not reuse an exposed private key.
- Issue a new certificate and update workloads/clients.
- Inspect trust/revocation caches at gateways and downstream services.
- Audit signatures or client authentications made during the compromise window.
- If it is a CA signing key, trigger dedicated PKI incident procedures and assess the entire affected certificate chain.

If a certificate expired without private key exposure, the incident may simply be operational. If the private key became public, waiting for expiry is insufficient; revocation and downstream trust must be handled.

## 15. Exposed Tokens, Session Cookies, and Refresh Tokens

Bearer tokens/cookies can allow attackers access without knowing the password:

- Identify token type, issuer, audience, scope, expiry, and principal.
- Revoke the token or grant if supported by the system.
- Revoke the refresh token family to stop issuing new tokens.
- Invalidate server-side sessions and security epochs when needed.
- Inspect token exchanges, delegated grants, and created downstream sessions.
- For self-contained JWTs, check whether resource servers support introspection, denylists, version checks, or short expiries.
- Check revocation caches and propagation across all regions.

Deleting a cookie on the user's device does not invalidate the copy the attacker took. Server-side logout and revocation must happen at the authority/resource server. For sender-constrained tokens, still verify the bound key and credential status; proof-of-possession does not substitute for handling key compromise.

## 16. Blast Radius and Lateral Movement

One credential can be the starting point for many access paths. Investigation must expand along relationships:

- Account and tenant owning the credential.
- Created sessions and refresh token families.
- Other issued API keys, certificates, or workload identities.
- Added or modified passkeys/MFA/recovery methods.
- OAuth grants, federation links, and delegated permissions.
- Roles, groups, service accounts, and privilege escalation.
- Accessed resources, datasets, or tenants.
- CI/CD pipelines, repositories, artifacts, and secret stores where the key appeared.

Do not stop investigating at the first credential. The attacker may establish persistence by adding a passkey, changing recovery email, creating a new API key, or granting OAuth consent. Look for post-compromise actions and revoke derived access paths as well.

## 17. Timeline Analysis and Determining Exposure Duration

Exposure start time may precede detection time:

1. Determine when the secret was first created or written to the source.
2. Find the earliest commit, artifact, backup, log, or copy.
3. Determine when the repository/storage became public or permissions changed.
4. Find the earliest time it could have been crawled/downloaded.
5. Find all credential uses and post-authentication activities.
6. Determine when containment took effect on each verifier.
7. Confirm no unauthorized active sessions/tokens or child credentials remain.

Distinguish occurred time, ingestion time, and provider-recorded time. Clock skew and delayed logs can distort timelines. Use correlation IDs, event versions, and multiple independent sources to verify.

## 18. Recovery and Reissuing Credentials

After containment, recover only when a trusted state can be established:

- Verify identity via an independent method still deemed trustworthy.
- Re-enroll new credentials on controlled devices/secret stores.
- Generate new keys/secrets using an appropriate CSPRNG or KMS/HSM.
- Bind credentials to the right principal, tenant, audience, and scope.
- Check enrollment proofs and step-up when needed.
- Revoke old credentials, sessions, and related tokens.
- Inspect recovery channels and federation links.
- Notify via pre-verified channels.
- Monitor logins, token exchanges, and API usage post-recovery.

Do not restore compromised credentials from backup. Backups may restore necessary metadata or state, but exposed secrets must be rotated/reissued. For non-exportable private keys, generate a new key and update public keys/certificates.

## 19. Communicating with Users and the Organization

Incident notifications must be accurate, helpful, and avoid introducing additional risk:

- State the type of affected activity or credential at an appropriate level.
- Instruct users to act via the official app/website.
- Never ask users to send passwords, OTPs, recovery codes, or tokens.
- Never include new secrets in emails/SMS.
- Clarify whether users must reset passwords, re-enroll MFA, or revoke sessions.
- Provide verified support channels and instructions for reporting suspicious activity.
- Do not assert data was stolen without evidence.
- Coordinate with legal/privacy/compliance per applicable obligations.

If workload or partner credentials are affected, notify technical owners and consumers that need to rotate. Do not disclose details publicly that could help an attacker reuse keys or locate still-weak systems.

## 20. Post-Containment Monitoring

After revoking/rotating, continue monitoring:

- Attempts to use old credentials.
- Logins/token exchanges from revoked sessions or refresh families.
- New credentials created outside normal processes.
- Changes to recovery channels, passkeys, or MFA.
- Anomalous API usage after the old key was revoked.
- Access to related resources/tenants.
- Revocation propagation delay and stale caches.
- Service errors caused by consumers not yet switched to the new key.
- Remaining copies of the secret in repositories, artifacts, logs, or backups.

Do not close the incident immediately after an API reports revocation succeeded. Verify every verifier and downstream service rejects the old credential, and new operations work with replacement credentials.

## 21. Pseudocode: Coordinating Containment

This is conceptual pseudocode. Real actions must pass through an authorized authority and proper approvals:

~~~text
respondToCredentialLeak(finding):
    incident = openIncident(finding.source, finding.detectedAt)
    credential = resolveCredentialReference(finding.credentialRef)

    require credential.ownerIsKnown
    severity = assessSeverity(
        credential.type,
        credential.scope,
        exposureReachability,
        observedUsage,
        affectedPrincipals
    )

    preserveMinimalEvidence(
        sourceReference = finding.sourceReference,
        credentialReference = credential.auditReference,
        timestamps = finding.timestamps,
        accessEvents = collectRelevantAuditMetadata()
    )

    notifyIncidentCommander(incident, severity)
    require containmentApprovalIfPolicyRequires(severity)

    revokeOrSuspendAtAuthority(credential)
    revokeRelatedSessionsAndTokenFamilies(credential)
    invalidateDownstreamCachesAndGrants(credential)

    scope = investigateDerivedAccess(
        sessions = credential.relatedSessions,
        grants = credential.relatedGrants,
        credentialsCreatedAfterExposure = true,
        resourcesAccessed = true
    )

    rotateOrReissueCredential(credential)
    verifyOldCredentialRejectedEverywhere(credential)
    verifyReplacementWorksForAuthorizedConsumers()
    notifyVerifiedOwners(scope)
    monitorForOldCredentialReuseAndPersistence()
    documentEvidenceDecisionsAndLessons(incident)
~~~

In real implementations:

- Never pass plaintext secrets into incident objects, logs, or notifications.
- Use credential references and authorized authority APIs.
- Ensure idempotency for revoke/rotate so retries do not create ambiguous states.
- Record each step's status: requested, approved, executed, propagated, and verified.
- If the revocation service is unavailable, do not declare containment complete.
- Distinguish automated actions from actions requiring human approval.

## 22. Real-World Scenario: Production API Key Committed Publicly

A development team discovers a production API key in a commit of a public repository. The key belongs to a user-profile sync service with permissions to read and update certain account attributes. The commit was removed from the main branch, yet remains in Git history.

### Triage

1. Identify key ID, owner, scope, tenant, and all consumers.
2. Identify the earliest commit, public duration, and potential forks/caches.
3. Inspect audit/API logs from the exposure start time.
4. Search for requests from unfamiliar sources, unusual volume, resource exports, and account changes.
5. Determine whether the key can mint tokens or child credentials.

### Containment and Recovery

1. If feasible, generate a new key in the secret manager and update consumers in a controlled rollout.
2. Confirm consumers use the new key, then revoke the old key; if actively exploited, prioritize immediate revocation and accept controlled disruption.
3. Invalidate credential caches/API gateway state.
4. Find sessions, tokens, or credentials created using the old key and revoke per policy.
5. Audit read/modified data and affected accounts.
6. Scan all Git history, forks, CI logs, artifacts, container images, and backups.
7. Remove the secret from the emission source to prevent recurrence, while treating the old key as compromised until revocation is verified.
8. Update secret scanning, pre-commit/CI controls, and repository permissions.

### Incident Closure Criteria

- The old key is rejected at all verifiers.
- Legitimate consumers have switched to the new key.
- No unexplained sessions/tokens or child credentials remain.
- Scope of accessed data and accounts has been determined.
- Secret copies have been handled as feasible and per policy.
- Evidence, timeline, owners, and preventive actions are documented.

## 23. Common Response Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only deleting the secret from source | Copies in history, forks, and artifacts remain usable. | Revoke/rotate first, then clean up copies. |
| Only changing the password | Attacker-added sessions, refresh tokens, MFA, or passkeys stay active. | Check all access paths and revoke related items. |
| Failing to determine key scope | Replacement key may lack or over-provision permissions; missed consumers. | Inventory owner, scope, audience, and consumers. |
| Revoking without checking propagation | Caches/downstream still accept old credentials. | Verify rejection at every verifier. |
| Sending secrets in tickets/chat | Creates more copies and widens access. | Use references, secret manager, and evidence vault. |
| Restoring exposed secret from backup | Compromised credential returns to life. | Reissue new keys/secrets; enforce tombstone/revocation state. |
| Deleting logs before collection | Loss of timeline and misuse evidence. | Preserve metadata/evidence per chain of custody. |
| Waiting for misuse before acting on public keys | Attacker can use them before detection. | Risk-based containment immediately on confirmed leak. |
| Indiscriminately revoking all credentials | Broad outage, loss of recovery capability. | Scope by relationships and risk; prioritize order. |
| Notifications containing secret links/tokens | Notification becomes an account takeover vector. | Official links, one-time tokens, and no URL logging. |
| Not hunting for child credentials/persistence | Attacker keeps access after original key is revoked. | Search sessions, grants, new keys, recovery, and role changes. |

## 24. Testing the Credential Leak Playbook

| Scenario | Expected Result |
| --- | --- |
| Phished password | Reset via trusted flow; sessions/tokens and recovery changes reviewed. |
| API key in public repository | Key owner/scope identified, revoked/rotated, and rejection verified. |
| Stolen refresh token | Token family revoked; reuse and downstream sessions investigated. |
| Stolen session cookie | Server-side session revoked; client-side cookie deletion treated as insufficient. |
| Exposed TOTP secret | Old binding revoked and new secret enrolled after verification. |
| Exposed recovery codes | Old code set consumed/revoked atomically; new set issued post-recovery. |
| Lost passkey device | Specific credential/binding revoked; backup credential used to re-enroll. |
| Exposed certificate private key | Certificate revoked, new key pair generated, downstream trust updated. |
| Secret exposed in logs/APM | Log access restricted, copies handled, credential rotated, pipeline fixed. |
| Attacker added passkey | Unfamiliar credential, sessions, recovery, and notification events correlated for investigation. |
| Revoke service timeout | Incident not marked contained; retries/alternate controls triggered. |
| Cache still active after revocation | Propagation alert fires; verifier not considered containment-complete. |
| Consumer key rotation fails | Unmigrated consumers tracked; old key not left active indefinitely. |
| Old backup snapshot contains revoked key | Tombstone/revocation state wins; key not restored to active. |
| Evidence export | Hash, provenance, owner, and chain of custody recorded. |
| User notification | Secret-free; sent via verified channel with clear content. |

### Periodic Drills

- Run tabletop exercises for password, API key, passkey, and certificate leaks.
- Drill multi-region revocation and verify propagation.
- Test key rotation while some consumers are offline.
- Test secret scanning across Git history, artifacts, logs, and backups.
- Measure time to detect, contain, rotate, and verify.
- Review false positives to avoid unnecessary mass rotations.
- Audit runbooks, on-call, escalation, and evidence access permissions.

## 25. Credential Leak Response Checklist

- [ ] Record incident ID, owner, detection timestamp, and detection source.
- [ ] Identify credential type, principal, tenant, scope, audience, and consumers.
- [ ] Distinguish exposure, leak, compromise, and misuse.
- [ ] Assess severity based on reachability and impact.
- [ ] Never place plaintext secrets in chat, tickets, logs, or notifications.
- [ ] Preserve audit metadata, source references, and chain of custody.
- [ ] Determine the earliest possible access time, not only detection time.
- [ ] Suspend/revoke the credential at the authoritative authority.
- [ ] Revoke related sessions, refresh token families, grants, and child credentials.
- [ ] Check propagation/caches at every verifier and downstream service.
- [ ] Rotate/reissue a new key; do not reuse compromised secrets.
- [ ] Investigate accounts, tenants, resources, data access, and persistence.
- [ ] Check recovery channels, passkeys/MFA, federation links, and role changes.
- [ ] Notify via verified channels without sending secrets.
- [ ] Verify legitimate consumers have switched to the new credential.
- [ ] Scan repository history, artifacts, images, logs, backups, and forks.
- [ ] Monitor for reuse of old credentials and anomalous behavior post-containment.
- [ ] Document root cause, timeline, impact, and preventive actions.

## 26. Self-Check Questions

**Question 1.** Why is deleting an API key from a repository insufficient to handle a credential leak?

**Hint:** The secret may remain in Git history, forks, artifacts, caches, or already be copied. You must revoke/rotate and verify verifiers reject the old key.

**Question 2.** Does changing a password automatically revoke previously created sessions?

**Hint:** Not by default. Session/token revocation or a security epoch per policy and propagation verification are required.

**Question 3.** Why must credentials created after the leak time be investigated?

**Hint:** An attacker may create a passkey, API key, OAuth grant, or recovery channel to maintain persistence.

**Question 4.** When a certificate's private key is exposed, can the old key continue to be used after issuing a new certificate?

**Hint:** No. A new key pair is required, the old certificate must be revoked, and trust/revocation must be updated at relying parties.

**Question 5.** Why should plaintext secrets not be sent in incident tickets?

**Hint:** Tickets can be shared, indexed, exported, and retained long-term; this creates more copies and expands who can access them.

**Question 6.** When can containment be considered complete?

**Hint:** When the old credential is rejected at all verifiers, related sessions/tokens are handled, consumers have migrated, and no uncontrolled unauthorized access paths remain.

**Question 7.** Can backups be used to restore an exposed API key?

**Hint:** No. Backups may restore metadata, but a compromised secret must be rotated/reissued; revocation tombstones must override old snapshots.

## 27. Key Takeaways

**A credential leak is an identity access control incident, not merely a secret string appearing in the wrong place.** Response must determine credential type, owner, scope, exposure duration, and derived access paths; preserve evidence; revoke/suspend at the authority; address sessions, refresh tokens, grants, passkeys, MFA, and child credentials; then rotate/reissue and verify all verifiers reject the old credential. Never send secrets via tickets/chat, never treat source deletion as containment, and never restore compromised credentials from backup. An incident may be closed only when scope is assessed, old access is disabled, legitimate operations are restored, and the root cause has preventive measures.
