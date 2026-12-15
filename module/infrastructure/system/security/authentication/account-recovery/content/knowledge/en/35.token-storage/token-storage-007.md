# Token storage incident response — Responding to token storage incidents

A database backup containing recovery tokens is accessed without authorization. A service logs full password-reset URLs. An operations account with permission to read decryption keys is compromised. All of these scenarios involve token storage, yet their potential for abuse and required handling differ.

Effective response requires determining **which data or capability was exposed, which recovery authority can still be exercised, and which systems remain trustworthy enough to enforce revocation**. Rotating one key or deleting one file does not answer all three questions.

This article focuses on tokens used in password, MFA, passkey, and authentication device recovery. The states, field names, statements, and scenarios below are illustrative designs, not a verbatim playbook for every organization.

## 1. View the incident through the privileges an attacker can exercise

A token store usually holds more kinds of data than a single secret column. It can contain accounts, recovery cases, purposes, lifetimes, bindings, and single-use states.

Therefore, distinguish at least three impact categories:

| Impact category | Examples | Priority question |
| --- | --- | --- |
| Secret exposure | Raw tokens, recovery grants, codes in delivery queues | What authority can whoever obtained the data present right now? |
| Verification data or key exposure | Digests, HMAC verifiers, decryption or signing keys | To what extent can secrets be guessed, recovered, or forged as proof? |
| Loss of integrity or control | Altering state, account, purpose, expiry; using issuance service privileges | Which data and decisions are no longer trustworthy? |

Beyond account takeover risk, there is information disclosure: lists of users requesting recovery, contact addresses, change histories, and relationships between accounts and devices.

NIST SP 800-61 Rev. 3 places incident response within cybersecurity risk management, covering preparation, detection, response, and recovery. The lesson for token store design is to prepare revocation and recovery capabilities before an incident happens. [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final)

## 2. Classify exactly what was exposed

An initial assessment table might look like this:

| Exposed artifact | Concerning capability | What cannot be concluded immediately |
| --- | --- | --- |
| Still-valid raw token | Exercise bearer authority or attempt to continue recovery case | Bindings and additional checks might still block it |
| Digest of a sufficiently strong random token | Data available to test guessed values | Does not mean the secret has been recovered |
| Hash of a short code | Code space can be searched offline depending on protection | Online attempt limits do not protect an exfiltrated copy |
| HMAC verifier with its associated key | Can test guessed values if sufficient data is present | Does not automatically grant authority to create a valid record in a stateful store |
| Ciphertext with decryption access | Can recover the encrypted secret | Must consider key-usage permissions, not just key files |
| Self-contained token signing key | Can mint tokens accepted by key-trusting verifiers, depending on other checks | Unknown whether every endpoint enforces the same acceptance criteria |
| Write-privileged data-store credential | Can alter recovery authority, state, or links | Current row state alone cannot prove safety |
| Running service account | Can invoke issuance, verification, or decryption privileges | Non-exportable keys can still be abused via authorized API calls |

### Hashes do not offer one uniform protection level for all tokens

A long, random secret from an appropriate generator differs from a few-digit OTP. If a token was weakly generated or has a predictable structure, a column named `token_hash` does not guarantee safety.

For short codes, per-record salts prevent sharing precomputed work across records, yet do not enlarge the code space. During incident assessment, evaluate the actual verification mechanism, code strength, and whether protecting keys remain outside the exposure scope.

Never use “we have not seen any logins yet” to dismiss a verification data leak.

## 3. Create an incident record and bound what is known

Early on, record three types of information separately:

| Category | Example |
| --- | --- |
| Confirmed | A bucket containing an export was accessed by an unauthorized principal |
| Likely | The export may have contained tokens still valid at the time of access |
| Unknown | Whether other copies exist; which tokens were used; whether associated keys were invoked |

An illustrative record:

```json
{
  "incidentRef": "inc_example",
  "affectedStoreRef": "recovery_export_example",
  "knownExposure": "READ_ACCESS_TO_EXPORT",
  "exposureStart": "2026-11-23T02:00:00Z",
  "exposureEnd": "2026-11-23T03:00:00Z",
  "timeConfidence": "ESTIMATED",
  "affectedTokenFormat": "OPAQUE_RECOVERY_TOKEN",
  "affectedTenantScope": "UNDER_INVESTIGATION",
  "rawSecretsInTicket": false
}
```

Do not put real secrets or recovery URLs into tickets for illustration. Use references to access-controlled evidence.

The scope to examine goes beyond tokens still active at discovery time. A token consumed during the exposure window could have created a new password, recovery grant, session, or passkey controlled by an outsider.

### Assign operational responsibilities

An incident requires a coordinator, an owner for data and revocation, an evidence custodian, and a user-communications point of contact. In smaller systems, one person may hold multiple roles, yet decisions and accountability must remain clear.

Do not arbitrarily set a “must finish in 15 minutes” deadline for every scenario. Urgency depends on remaining valid authority, forgery capability, account scope, and ongoing access paths.

## 4. Contain without destroying needed evidence

The immediate goal is to stop further reading, modification, or use of affected authority.

Possible actions, within playbook scope and authorization, include:

- Closing public or misconfigured access to the exposed store.
- Revoking compromised principal credentials and blocking active access paths.
- Isolating suspected workloads from issuance or decryption privileges.
- Temporarily pausing sensitive recovery steps if verification conditions cannot yet be trusted.
- Invalidating affected tokens or grants at the authoritative source.
- Preserving necessary evidence in a restricted-access investigation area.

Do not continue issuing new tokens into the same leak path. Nor should you wait until all evidence is collected before blocking a token that can currently be used.

Evidence preservation and containment must be coordinated. Deleting all logs immediately can destroy the ability to identify affected accounts; leaving secret-bearing logs in a public location continues causing harm.

OWASP specifies revoking, replacing secrets, and handling exposed copies during remediation; handling secrets in logs must preserve necessary evidence integrity. [OWASP Secrets Management Cheat Sheet, Remediation](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html#92-remediation)

### “Stop sending emails” is not enough

A kill switch on token delivery stops only one stage. Tokens already sent may still work; grants already created may still proceed; in-flight requests may be about to commit.

Separately identify mechanisms to block new issuance, block exchanging tokens for grants, and block final actions. Containment must reach the point where authority is enforced.

## 5. Revoke tokens at the authoritative state source

For stateful opaque tokens, individual records or a defined scope can be revoked.

An illustrative pseudo-SQL statement:

```sql
UPDATE recovery_token
SET state = 'REVOKED',
    revoked_at = :trusted_now,
    revocation_reason = 'STORAGE_INCIDENT',
    incident_ref = :incident_ref,
    version = version + 1
WHERE tenant_ref = :tenant_ref
  AND issuance_batch_ref = :affected_batch
  AND state = 'ACTIVE';
```

The statement above is not a complete remediation plan. Before applying it in a real incident, batch scope, transactions, execution permissions, and derived authority must be determined.

A result of “120 rows updated” does not prove every token-accepting component has read the new state.

### A generation-based revocation approach

If the system is designed with a generation mechanism, tokens or grants can be bound to an issuance generation. The server maintains the currently accepted generation in a trusted source.

```text
Accept token only when:
    secret and context are valid
    and token.state == ACTIVE
    and token.expiresAt > trustedNow
    and token.issuanceGeneration == acceptedGeneration
    and policy permits the current action
```

Incrementing the generation can block a wide scope without waiting to update individual rows, provided every redemption point enforces that condition.

The generation inside a self-contained token must reside in integrity-protected data. The server's currently accepted value must never be self-declared by the client.

This mechanism also needs clear scoping: per tenant, purpose group, or entire service. Do not apply a system-wide change when a smaller, sufficiently safe scope can be determined, yet do not assume a narrow scope if evidence does not support it.

### Guarding the cutoff against in-flight requests

A request may have read a valid token before the revocation committed. If it proceeds to change the password afterward without checking conditions at the execution point, revocation has not achieved its intended effect.

The design needs coordination such as state locking, version checks, or generation checks serialized with the final action. In some scenarios it may be necessary to pause accepting new tasks and drain in-flight requests before confirming the cutoff.

Never simply emit a “please revoke” event and report that authority is blocked everywhere.

## 6. Handle keys and credentials according to their function

A token storage incident may require handling several different secrets:

| Secret or privilege | What to clarify |
| --- | --- |
| Store read credential | Block access and existing access sessions; reissue least-privilege access from a trusted environment |
| Write-capable credential | Verify data integrity and issuance decisions, not just rotate connection passwords |
| Encryption key | Which data could have been decrypted; where decryption call permissions still exist |
| HMAC key used for verifiers | Which verifier versions and token sets are affected |
| Self-contained token signing key | Which verifiers still trust the old key and might accept forged tokens |
| Delivery service secret | Which providers could be used to send or read recovery contents |

### Rotating a key does not make outsiders forget captured secrets

If raw tokens were read, re-encrypting data in the store does not erase those copies. The tokens must be invalidated where they are redeemed.

If both ciphertext and decryption keys were exposed, re-encrypting under a new key protects future data, yet does not revoke plaintext already extracted earlier.

With HMAC verifiers, changing keys may invalidate old verifiers or require a pre-designed transition flow. You cannot “rehash every token with the new key” without the original tokens when the system stores only verifiers.

Do not restore revoked tokens merely to make key migration convenient.

### Old keys must not keep granting authority via compatibility branches

When a signing key is suspected compromised, a configuration that “signs with the new key while still accepting old-key signatures” can leave forged tokens usable across verifiers.

Identify where keys are cached, cache TTLs, involved third parties, and how to stop trusting old keys. If all verification points cannot be controlled, document that containment limitation.

If old key material is retained for investigation or evidence decryption, that permission must be separated from production authorization paths.

## 7. Track derived authority from exposed tokens

A simple graph might be:

```text
Token T
   -> Recovery grant G
      -> Password change
      -> MFA removal or replacement
      -> Passkey registration
      -> New session creation
```

Revoking T only blocks future use of T. It does not automatically undo already-committed steps.

Locate operations executed during the exposure window and determine:

- Which grants were created from affected tokens or cases.
- Which passwords or authentication methods were changed.
- Which recovery channels or notification addresses were modified.
- Which sessions can still continue accessing the account.
- Which authenticators have evidence of being added or hijacked by an outsider.

OWASP notes that resetting a password alone may be insufficient to regain control of a compromised account; sessions, recovery methods, and MFA must also be examined alongside appropriate recovery proof. [OWASP Forgot Password Cheat Sheet, Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise)

Do not automatically delete every passkey across all accounts simply because an export contained expired tokens. Broad-impact decisions must rest on scope, data confidence, and residual risk.

Conversely, do not leave a passkey with evidence of attacker registration active merely because the original token was revoked.

### Recovery generation and session generation may differ

A recovery token revocation counter is not implicitly used by the session authentication layer. The two systems may have separate state stores, caches, and enforcement mechanisms.

In reports, separate “recovery tokens blocked” from “sessions blocked.” Merge them only when the architecture truly enforces a single shared condition across all relevant access paths.

## 8. Examine all storage locations and replicas

The primary store may be secure again while other copies still retain data:

| Storage location | Risks to examine |
| --- | --- |
| Caches, replicas, other regions | Stale revocation state or unblocked read permissions |
| Queues and dead-letter queues | Raw token delivery payloads might be replayed |
| Logs, tracing, APM | URLs or request bodies containing secrets |
| Exports, dashboards, support tools | Downloaded copies persisting outside the primary store |
| Snapshots and backups | Restoring old data might resurrect authority |
| Memory, crash dumps, temp files | Runtime may have retained secrets after database columns changed |
| Provider systems | Delivery contents or credentials residing outside direct infrastructure |

For queues, delayed delivery jobs must verify that the token or case is still permitted to be distributed per contract. Sending a revoked token causes users to receive useless links; if an old acceptance branch remains, the risk is greater.

Do not let post-incident resends automatically mint new authority from affected cases without re-evaluating issuance conditions.

Deleting an object from the primary store does not prove every prior version, replica, or download has been deleted. Those limits must be documented in the incident record.

## 9. Preserve and reconcile evidence safely

Reconstruct at least these milestones:

1. Earliest possible start of unauthorized access.
2. Evidenced reads, exports, decryptions, or data modifications.
3. Tokens or grants used within the relevant window.
4. Changes to accounts and sessions.
5. Time when old authority was genuinely blocked.
6. Time when new authority could safely be issued and used.

Time of discovery is not the start of intrusion. The time a revocation command was sent is not when every redemption point finished applying it.

OWASP recommends avoiding directly logging access tokens, passwords, session identifiers, and other secrets; logs must also be protected from unauthorized access and tampering. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

During investigation, prefer token record references, case references, operation references, key versions, and principal references. Retrieve sensitive data only when needed for identification, and keep it in a controlled evidence area.

### Evidence has limits

Seeing no token-usage event may mean the token was not used, yet it can also result from missing logs, lag, wrong time windows, or log tampering.

Hashing an evidence copy helps verify the integrity of that copy later. It does not prove the source data was complete or unaltered before collection.

When a write-privileged principal was compromised, reconcile primary data against sufficiently trustworthy independent sources. Do not merely read `state=REVOKED` in the potentially altered store itself and conclude the incident is contained.

## 10. Recover from a trusted environment and state

Before restoring the recovery flow, establish to what extent the root cause and intrusion path have been addressed.

An illustrative recovery path:

```mermaid
flowchart TD
    A[Detect affected token store] --> B[Block access paths and old authority]
    B --> C[Scope tokens and derived authority]
    C --> D[Eliminate root cause and restore trusted environment]
    D --> E[Apply revocation state and appropriate new keys]
    E --> F[Verify enforcement points reject old authority]
    F --> G[Allow new issuance within controlled scope]
    G --> H[Monitor and remediate affected accounts]
```

If a workload was compromised, rotating secrets and immediately giving new secrets to that same workload can leak them again. Service identities, access permissions, deployment artifacts, and possible attacker persistence must be reviewed.

### Do not resurrect tokens via backups

Suppose a backup was taken at 01:00, token T was revoked at 03:00, and the system restores the backup at 04:00. If revocation state resided only in the rolled-back data, T may reappear as unused or unrevoked.

Recovery design must ensure newer security state is applied before opening usage paths. An independent revocation source or new generation not rolled back with old snapshots may be required.

This is a property that must be designed in, not something fixed by adding a column after restore and assuming safety.

Do not restore old secret verifiers, grants, or credentials solely because they exist in a backup. Restored copies must be accompanied by decisions on which authority remains acceptable.

## 11. Reopen the service under concrete conditions

“Keys have been rotated” is not the only condition for recovery. Under this article's model, proposed conditions include:

| Condition | Required operational evidence |
| --- | --- |
| Unauthorized read or write path blocked | Related permissions, principals, and access paths remediated |
| Old recovery authority blocked | Authoritative state and redemption points uniformly enforcing |
| Derived authority handled per scope | Grants, sessions, authenticators, and account changes triaged |
| New issuance avoids leak paths | Storage, delivery, logging, and service identities controlled |
| New protective material in trusted environment | Key usage permissions and credentials appropriately scoped |
| Recovery does not reverse revocation | Post-incident security state preserved across restores |
| Activity monitoring operational | Evidence sources active and owners assigned to anomalies |

These conditions must be applied to the actual architecture. Never use a single request on one node to infer that all replicas, regions, and verifiers have been remediated.

If part of the scope is not yet controlled, independent portions with sound safety evidence may be reopened under an authorized risk decision. Reports must explicitly state remaining restrictions.

Never drop rate limits, state checks, or proof requirements merely to reduce user friction after an incident.

## 12. Support users and communicate only verified facts

Notifications should rest on substantiated facts: types of data affected, which authority was blocked, what users need to do, and official support channels.

An illustrative notice:

> We have invalidated recovery requests within the affected scope. If you still need to recover your account, please visit the official app or website to start again. Support staff will never ask you to send passwords, codes, or recovery links.

Do not claim “no accounts were accessed” if evidence is insufficient. Nor should you tell all users their accounts were compromised when only a dataset read is confirmed.

Where account compromise is suspected, new contact channels added during the incident window may be untrustworthy. Use properly vetted evidence and channels, while avoiding mechanically restoring an old address a user abandoned due to loss of control.

### Do not create new phishing paths

Never ask users to paste recovery tokens into tickets, read OTPs to support, or install unfamiliar software to “clean tokens.”

When sending guidance, keep instructions consistent with official access paths and avoid embedding a new recovery grant inside mass notifications. Issuance of new authority must still follow normal recovery checks.

Legal or contractual notification requirements must be handled per applicable context and authorized contacts; never treat a single generic deadline as a rule across all jurisdictions.

## 13. End-to-end scenario: raw tokens written to logging system

A password-reset token issuance service accidentally logs full URLs to APM in one deployment release. An account with APM read access is accessed without authorization.

### Confirmed facts

- APM contains URLs holding tokens from one deployment window.
- An unauthorized principal read data within that window.
- No evidence indicates signing keys, encryption keys, or the primary store were modified.

### Reasoning about scope

Determine which tokens were logged, which accounts are involved, their expirations, and their current states. Also examine which tokens were used during the exposure window, as they may have created grants or account changes before discovery.

Bindings can reduce the usability of the token alone, yet are insufficient to conclude every logged token is harmless. You must know which binding conditions were set and actually enforced.

### Containment and recovery

In one handling approach:

1. Block unauthorized read access and the runtime path continuing to log secrets.
2. Preserve necessary evidence in a restricted-access area.
3. Revoke tokens in the substantiated scope and handle related grants.
4. Investigate committed operations to identify accounts needing remediation.
5. Handle log and APM copies per evidence-retention and data policies.
6. Reopen new issuance after the logging path is fixed and blocking of old authority is verified.
7. Notify and monitor relevant cases.

In this situation, rotating signing keys is not an automatic reaction solely because tokens leaked, if there is no evidence that key was affected. Measures must match the exact authority and capability actually compromised.

If investigation reveals the principal also had write access to the primary store, the scope must expand. Never cling to initial conclusions when new evidence emerges.

## 14. Misconceptions to avoid when closing an incident

| Misconception | Accurate understanding |
| --- | --- |
| Token expiration ends the incident by itself | Derived authority, personal data, and remaining intrusion paths must still be examined |
| Hashing alone means zero risk | Entropy, verification method, keys, write access, and related data must be assessed |
| Rotating keys invalidates all old tokens | True only when redemption points actually stop accepting old authority |
| Deleting token rows is complete revocation | Caches, self-contained tokens, and grants may still have active paths |
| Changing passwords fully recovers accounts | Attacker-controlled sessions or authenticators may remain |
| Restoring a backup returns to a safe state | Backups can resurrect revoked authority or altered data |
| No anomalous logs means no abuse | Conclusions depend on completeness and trustworthiness of evidence sources |

The closing report must state root cause, confirmed scope, what could not be determined, revoked authority, reopening conditions, and assigned improvements.

For a recovery token store, the target outcome is that intrusion paths are remediated, old authority can no longer be exercised within the decided scope, derived authority has been reviewed, and new authority is issued only from a sufficiently trustworthy environment and process.
