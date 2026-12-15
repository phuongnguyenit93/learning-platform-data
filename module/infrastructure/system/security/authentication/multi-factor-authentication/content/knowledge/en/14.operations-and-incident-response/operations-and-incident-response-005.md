# Responding to Secret Exposure, Lost Devices, and Mass Factor Revocation

## 1. Distinguishing Incident Types

Not every MFA incident is handled with the same "reset MFA" action. Distinguish among: exposed TOTP/HOTP secrets; lost phones/security keys; hijacked account sessions; seeds exposed in backups or logs; abused privileged employee access; unauthorized access to the credential store; and infrastructure incidents requiring factor revocation for many users.

Response goals: limit the window and scope in which an attacker can use an authenticator, preserve evidence, restore legitimate access with sufficient assurance, notify account owners, and avoid creating a recovery bypass weaker than sign-in. This article describes general security principles applicable across many IAM platforms.

## 2. Pre-Incident Preparation

To revoke effectively, the system must maintain an inventory of factors by user, tenant, opaque device/credential ID, state, enrollment time, and policy. Do not store raw secrets in reporting inventories. Before an incident, prepare least-privilege access for SOC/help desk, atomic revocation capability, audit logs immutable against normal operations, backup authenticators, independent notification channels, and outage runbooks.

Run regular drills: a user losing a key, a dummy TOTP secret exposed in logs, an admin credential compromise, and then multiple accounts sharing a provider. Set triggers for mass factor revocations, anomalous recovery velocity, failure counts, and logins from high-risk contexts.

## 3. Triage and Scoping

**Step 1 - receive the signal:** a user reports a lost device, anomalous login is detected, SIEM alerts on credential exposure, or a provider reports an incident. Record detection time, source, reporter, environment, tenant, and potentially affected data.

**Step 2 - classify:** is it a (shared) TOTP secret, or a FIDO2 private key that is likely non-exportable from the authenticator? Losing a device does not automatically prove the private key is compromised; examine user verification, unlock mechanisms, remaining signed-in sessions on the device, and tokens. For synced passkeys, assess ecosystem sync account risks per policy.

**Step 3 - scope:** one user or multiple tenants; one factor or the entire store; authentication factors only or also session signing keys; data confined to access-restricted logs or evidence of exfiltration? Do not draw definitive conclusions when data is missing; use suspicion levels and define follow-up investigation.

**Step 4 - prioritize:** admin accounts and sensitive actions require faster response; do not overlook business continuity needs and users lacking backup authenticators.

## 4. Containment Actions

Depending on impact:
- Revoke suspected exposed factors and mark them compromised so all verifiers reject them, including caches/replicas.
- Revoke issued sessions/tokens if session hijack is a risk; revocation scope follows policy—do not assume revoking a factor automatically revokes all existing cookies.
- Close anomalous enrollment/recovery paths and require strong step-up for factor changes; temporarily restrict sensitive actions.
- If the secret store is widely exposed, plan controlled cohort-based rotation/re-enrollment. Do not reissue the old seed to users and call it rotation.
- Protect support staff accounts, reset abused sensitive privileges, and review open exceptions.
- Preserve audit logs and evidence before scrubbing logs; avoid recording OTPs or recovery codes in investigation tickets.

Actions that must not be applied arbitrarily: disabling MFA tenant-wide, emailing secrets over standard email, issuing new passkeys solely via password on a suspected compromised account, or deleting all audit logs "for security."

## 5. Consistent Mass Revocation

In multi-user incidents, build the target cohort from authoritative data, verify tenant/policy, dry-run the list, and obtain approval. Revoke in rate-limited batches with status tracking, while ensuring **decisions to reject old factors** take effect consistently across the system. Do not allow notification queues or standby sites to keep accepting revoked credentials.

State model:

~~~text
ACTIVE -> SUSPECTED_COMPROMISED -> REVOKED
                 |                   |
                 +-- review ----------+
REVOKED -> REENROLLMENT_PENDING -> NEW_FACTOR_VERIFIED -> ACTIVE_NEW
~~~

Do not allow `REVOKED -> ACTIVE` for the **same credential** merely because a user asks to reopen it; require verification and issuance of a new credential. For exposed TOTP seeds, rotate the seed and ensure the old seed is no longer valid, including in caches, failovers, and restored backups.

## 6. Incident-Source Response Matrix

| Scenario | Containment | Recovery |
| --- | --- | --- |
| Lost phone containing TOTP app | Revoke old seed per suspicion level; evaluate sessions | Appropriate identity verification, new seed, notification |
| Lost FIDO2 key | Revoke credential ID and risky sessions | Use backup key or approved recovery; enroll new key |
| QR seed leaked into logs | Isolate logs, identify who accessed them, revoke seed | Rotate secret, inspect logging pipeline |
| SIM swap | Do not treat phone number as a trusted channel | Choose stronger method and review recovery |
| Abused MFA push | Block anomalous challenges; investigate session/password | Encourage phishing-resistant methods; detect fatigue |
| Attacker holds session cookie | Revoke sessions/tokens; investigate root cause | Re-login and step-up; protect cookies/sessions |
| Wide authenticator store exposure | Isolate privileges; revoke/rotate by scope | Cohort-based re-enrollment; system-wide monitoring |

Every action must have an audit actor, reason, approval where required, effective timestamp, target list, and readback verification. Do not merely log "done" from a batch script.

## 7. Valid Access Recovery Workflow

Post-incident recovery must account for specifics: whether the user still has a trusted backup factor, privileged account status, exposed method, risk signals, and notification channels. If no factor remains, verify identity through a pre-designed workflow with separation of support duties. Do not fall back from an exposed seed to simple email-only recovery if email may also be compromised.

After re-enrollment, verify that the user can use the new factor, old factors are blocked, old sessions are revoked per policy, notifications are sent, and no rogue credentials were added during the investigation window. Educate users to recognize fake approval prompts and never give OTPs to support staff.

## 8. Testing and Evidence

| ID | Lab Test Case | Result |
| --- | --- | --- |
| I01 | Revoke TOTP seed and submit old code | Rejected across all replicas |
| I02 | Revoke FIDO2 key and replay previously valid assertion | Does not create a new session |
| I03 | Revoke factor while challenge is pending | Challenge cannot be verified successfully |
| I04 | Two revoke batches with the same ID | Idempotent; does not resurrect factor |
| I05 | Restore old factor store backup | Does not reactivate revoked credentials |
| I06 | Admin/support attempts unapproved un-revoke | Denied and audited |
| I07 | Post-incident recovery | Does not bypass identity verification/step-up |
| I08 | Mass re-enrollment | Does not bind factor to wrong user/tenant |

Record results at account, audit, cache, session, and policy levels; do not store test secrets in public tickets. Also test mid-batch failures and resume handling so no cohort is missed.

## 9. Communication and Postmortem

Notify affected users through appropriate channels with clear instructions on required actions, official support channels, and how to recognize social engineering. Do not send QR codes containing seeds or recovery codes in notification emails. Internally, record decision timelines, affected scope, evidence, potential leakage, and remaining risk. All emergency privilege grants must expire and undergo post-incident review.

The postmortem should identify root causes (secret handling, device, provider, policy, logging, support privileges), propagation conditions, and preventive controls. Assign improvement owners, set retest criteria, and verify at incident closure.

## 10. Exercises

1. Build a runbook for when 200 dummy TOTP seeds are found in a log aggregator. Analyze log isolation, seed revocation, re-enrollment, and monitoring steps.
2. Compare handling a lost FIDO2 key with user verification versus a lost unlocked phone without screen lock. Do not assume identical risk levels.
3. Design a safe batch revocation when one region is temporarily disconnected and caches hold stale data.
4. Show how to detect old factors being restored from backup.
5. Write a support workflow for users who lose all devices without creating an MFA backdoor.

**Conclusion:** factor revocation must be enforced across all authentication paths, preserve evidence, and be paired with verified recovery. "Clicked reset MFA" is not security evidence.
