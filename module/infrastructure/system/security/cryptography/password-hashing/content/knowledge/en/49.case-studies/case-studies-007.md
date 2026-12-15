# Case Study: Exposed Hash Database

Unauthorized access to a copy of a credential database creates prolonged risk even when the system does not store plaintext passwords. An attacker can take the password hashes to their own infrastructure and test password guesses offline. Those attempts never traverse the login endpoint, so application rate limits, CAPTCHAs, or account lockouts cannot stop them.

This case study describes a hypothetical scenario for practicing assessment and incident response. Service names, timestamps, data, and events are illustrative examples rather than a report of an actual incident. The objective is to reason from evidence, select appropriate actions, and verify that the system has been restored safely.

## 1. Incident Context

An online service stores authentication credentials in a dedicated database. Account records include user identifiers, email addresses, self-describing password hash strings, and verification metadata. New passwords are hashed using Argon2id with unique salts; older accounts still hold some bcrypt and PBKDF2 hashes from an incomplete migration. A pepper, where used for the newer cohort, resides in a key management service separated from the database.

The operations team detects high-volume reads from a replica and a snapshot downloaded externally via an overly permissive service account. Initial investigation indicates the copy contains email addresses, account identifiers, and password hashes. There is no evidence yet that application servers or the session store were accessed, though the team cannot rule out that some accounts have been cracked or compromised after exfiltration.

Key characteristics of this scenario:

- The attacker retains their copy of the hashes even after the organization closes database access paths.
- Salts are stored alongside hashes and are not secrets. Unique salts reduce the effectiveness of shared lookup tables, yet do not prevent an attacker from testing passwords one by one offline.
- A pepper stored outside the database can diminish an attacker's advantage if the pepper remains confidential and verification is properly designed. If the pepper was also exposed, that advantage for the stolen copy vanishes.
- Different algorithms and parameters yield different resistance against guessing. You cannot assess the entire user base solely from an algorithm name or a single sample hash.
- Login endpoint rate limiting remains essential for protecting online access, but cannot throttle guessing executed against a stolen copy.

## 2. Building a Timeline from Evidence

The response team opens an incident record and designates an incident commander and technical lead. The timestamps below illustrate how to record chronology; in a real incident, use verified log timestamps with explicit time zones.

| Illustrative Time | Event | Decision or Evidence to Preserve |
|---|---|---|
| 09:10 | Alert flags anomalous read volume on replica | Original alert, query/audit events, principal, and access source |
| 09:25 | Confirmed service account holds overly broad read permissions | Pre-incident IAM policy, permission history, and access sessions |
| 09:40 | Snapshot download detected leaving storage region | Cloud audit logs, object access logs, egress metadata, and snapshot ID |
| 10:00 | Revoked service account credentials and restricted replica access | Change record, approver, timestamp, and verification result |
| 11:30 | Confirmed snapshot contains password hashes and identifying data | Schema, table/column list, time range, and reconciled record count |
| Same day | Assessed algorithms, parameters, salts, peppers, and legacy hashes | Runtime/config evidence, format inventory, and key access audit results |
| Post-assessment | Finalized account cohorts requiring password resets, session revocation, or extra verification | Evidence-backed decision, owner, deadline, and approved messaging |
| Recovery phase | Monitored anomalous logins, resets, and rehashes | Aggregate metrics, validation tests, and post-incident report |

Never alter or delete original logs to make a timeline cleaner. Create sanitized derived copies preserving source, checksums, collection timestamps, and collector identity. When clocks skew across systems, record both event time and collection time to avoid misordering events.

## 3. Scoping the Exposed Data

Before deciding on forced password resets, the team must determine exactly what data resided in the copy and which systems were accessed. Scope is more than a row count in a single table.

### Investigation Questions

1. Did the attacker access the primary database, a replica, a backup, or a snapshot?
2. Is there evidence data was exfiltrated, or only anomalous read queries?
3. Which tables and columns are in scope? Are emails, usernames, password hashes, salts, pepper references, MFA recovery data, sessions, or refresh tokens included?
4. Does the copy contain all accounts, or only a specific shard or time window?
5. Do other backups or replicas share the same credentials or access paths?
6. What is the earliest possible access timestamp and the latest confirmed timestamp?
7. Are there signs of unauthorized access to KMS/HSM, the secret manager, CI/CD, or application servers?
8. Have there been anomalous successful logins, password resets, email/MFA changes, or suspicious token usage since exposure?

### Distinguishing Confidence Levels

| Finding | How to Document |
|---|---|
| Confirmed accessed | Audit logs or independent evidence show data was read or exfiltrated |
| Potentially accessed | Matching permissions/access paths plus anomalous indicators, without direct proof of extraction |
| No evidence found | No activity observed within inspected logs and time windows; does not prove non-occurrence |
| Out of scope | Evidence confirms the source system or copy does not contain that component |

Never declare "only hashes leaked" before inspecting snapshots, backups, logs, and related tables. Some systems store refresh tokens, API keys, or recovery codes in the same database; verify the actual schema and storage layout.

## 4. Assessing Offline Password Guessing Risk

When an attacker holds a copy of the hashes, they can test a candidate password by running the same algorithm and parameters and comparing the result. This happens on their own hardware and generates zero requests to the service. Raising online rate limits after the breach will not slow guessing on the stolen copy.

Risk assessment must consider multiple factors together:

| Factor | Risk Impact | Evidence to Inspect |
|---|---|---|
| Algorithm | Purpose-built KDFs make guessing far costlier than general-purpose fast hashes | Hash format, algorithm ID, and library version |
| Cost parameters | Higher CPU/memory cost reduces guesses per unit of time | Actual memory/time cost, iterations, parallelism, or cost factor |
| Salt | Unique salts force per-record work and defeat shared lookup tables | Salt generation method, length, and library metadata |
| Pepper | A separate secret can keep an isolated database dump insufficient to test password candidates | KMS/HSM audits, access permissions, and proof pepper was unexposed |
| Password strength | Common or short passwords fall easily into guessing dictionaries | Password policy, aggregate checks, and authorized breach checks |
| Legacy hashes | Fast algorithms, low costs, or shared salts elevate risk | Inventory by algorithm/parameter version and account counts |
| Identifying data | Emails/usernames help attackers prioritize targeted password guesses | Exposed column scope and related public breach data |

Salts do not need to be kept secret. There is no need to rotate salts solely because a database leaked; when passwords change or hashes are regenerated, the library generates fresh salts. Peppers are secrets and must be evaluated independently. If the pepper was outside the exposure scope, do not assume the attacker can trivially verify password candidates from the hashes. Equally, never treat a pepper as an absolute guarantee: permissions to use the pepper, configuration copies, logs, and application hosts must all be checked.

If a pepper or related key is suspected compromised, identify the key version and dependent hash cohort. Creating a new pepper does not make an old stolen hash copy safe against an attacker who holds both the hashes and the old pepper. Combine planned password resets/rehashes while retaining the prior key version only as long as needed for safe transition.

Never run password-cracking attempts against production data as an ad-hoc "security measurement" during response. Rely on KDF benchmarks over test data, parameter inventories, and approved assessment methodologies. Where checking weak passwords is required, use approved breach-check services or datasets in a manner that never sends real passwords externally.

## 5. Stopping Ongoing Access and Preserving Evidence

Prioritize closing access paths without destroying forensic evidence:

1. Revoke or rotate credentials of the abused service account; tighten database, replica, and object storage permissions to least privilege.
2. Disable public sharing or unnecessary snapshot downloads; check copies and endpoints that could continue leaking data.
3. Audit other principals sharing similar roles, keys, tokens, or policies; revoke excessive permissions and confirm propagation across all environments.
4. Preserve audit logs, cloud access logs, database logs, snapshot metadata, IAM change history, and egress records per evidence procedures.
5. Audit KMS/HSM and secret manager access; revoke anomalous permissions. If evidence shows a pepper or key was exposed, trigger the corresponding rotation procedure.
6. Check other backups and replicas to prevent the same path from remaining exploitable.
7. Monitor for new access and confirm no unauthorized principals or network paths remain.

Never delete snapshots or logs that may constitute evidence before the investigation lead confirms preservation. When isolating systems, document state before and after each action, the operator, and service impact.

## 6. Deciding on Password Resets and Session Revocation

Not every database incident calls for identical action across all accounts. Decisions must reflect the scope of exposed hashes, KDF strength, pepper status, and evidence of account compromise. A policy can segment response as follows:

| Situation | Typical Appropriate Action |
|---|---|
| Account hashes confirmed inside the stolen copy | Assess offline guessing risk and require password changes for affected cohorts based on risk level; communicate clearly |
| Hashes use fast algorithms, no salt, or very low parameters | Prioritize urgent password resets across the entire cohort using that configuration; consider session revocation if takeover risk is high |
| Hashes use a strong KDF, unique salts, and pepper confirmed isolated | Still evaluate resets based on exposure scope and leaked identifiers; never claim zero risk solely because the KDF is strong |
| Pepper or verification secret also exposed | Treat the extra protection of the pepper for the stolen copy as lost; prioritize resets/rehashes for key-dependent cohorts and rotate key versions |
| Evidence of account takeover exists | Reset passwords, revoke related sessions/tokens, audit MFA and recovery methods |
| Only hash database exposed, no sign of session/token access | Decide on broad session revocation per risk assessment and policy; clarify that a hash dump alone does not prove cookies or tokens leaked |

If the entire credential database was taken or the exact account subset cannot be determined, broader measures may be warranted. If only a single partition was affected and can be reliably isolated, actions can target that cohort. Document rationale, exceptions, approvers, and review dates.

Password changes and session revocation solve two distinct problems. Changing passwords protects future logins and diminishes the value of stolen hashes once new passwords take effect. Revoking sessions terminates previously granted access. If sessions or tokens resided in the exposed database or compromise signs appear, revoke affected sessions; if only hashes leaked, base decisions on evidence and risk rather than assuming every token was stolen.

## 7. Rehashing and Handling Legacy Accounts

A new hash cannot be derived from an old password hash without knowing the original password. The proper upgrade path is verifying the password a user submits and then generating a new hash from that plaintext using the current algorithm and parameters. When users are required to reset passwords, the system creates the new hash directly during the reset flow.

Workflow for accounts still able to log in:

1. Allow verifying legacy hashes only if the format and parameters are on the allowlist and still permitted by policy.
2. After verification succeeds, evaluate `needs_rehash`.
3. Generate a new hash with a fresh salt, current algorithm, and current parameters; if using a pepper, apply the new pepper version as planned.
4. Update the record conditionally so concurrent password changes are not overwritten.
5. Emit aggregate metrics on rehash outcomes and update legacy hash distribution.

For hash cohorts too weak or unsafe to continue verifying, do not wait for users to log in organically to upgrade. Mandate resets through an identity-verified recovery flow. Inactive accounts require explicit deadlines and handling rules; never automatically assume lack of logins proves an account is unaffected.

Never feed an old hash into a new KDF as though it were the user's password. "Re-hashing a hash" yields a different string without protecting the original password as intended and breaks compatibility when the user types their original password.

## 8. Securing Accounts After Reset

Direct users to the official website or app to change their passwords. Recommend long, unique passwords created and stored with a password manager. If they reused the same password on other services, advise changing it on those services via official channels. Never ask users to send passwords, OTPs, or recovery codes to support.

After a reset, audit vectors an attacker could use to regain access:

- Do recovery emails and phone numbers still belong to the legitimate owner?
- Was MFA added, removed, or modified unexpectedly?
- Are there unrecognized devices, sessions, refresh tokens, or remember-me tokens?
- Were any API keys, personal access tokens, or third-party integrations created during the suspicious window?
- Were permissions, notification addresses, or payment details modified?

Enable or require MFA per policy, preferring phishing-resistant methods where supported. MFA reduces single-password takeover risk but does not substitute for remediating exposed hashes, stolen sessions, or privileged tokens.

## 9. User Notification and Support Coordination

Notifications must distinguish confirmed facts from ongoing investigation. If hashes leaked, explain that hash data is not plaintext passwords yet can be used for offline guessing. Avoid asserting "no passwords were exposed" without evidence regarding guessability and data scope.

A notification can cover:

- When the incident was detected and which systems were involved.
- Data types confirmed present in the copy, such as emails and password hashes.
- Unconfirmed aspects, such as whether sessions or peppers were accessed without authorization.
- Containment and remediation taken, such as revoking database permissions, securing snapshots, and requiring resets for affected cohorts.
- Required user actions, timelines, and official channels.
- How to report suspicious activity and when the next update will follow.

Notifications via email or SMS must never ask users to reply with passwords, OTPs, or recovery codes. Reset links must use official domains, single-use time-limited tokens, and never embed new passwords in URLs. Support teams need FAQs, identity-verification scripts, and escalation paths prepared beforehand so agents do not give contradictory answers.

Legal, regulatory, or partner notification obligations must be evaluated under applicable laws, contracts, and policies for the actual scope. Record the reviewer responsible, rationale, decisions, and deadlines; never infer statutory duties or timelines solely from this case study.

## 10. Recovery and Verifying Containment

After closing access paths, addressing affected cohorts, and deploying safeguards, verify the system has returned to a safe state:

1. Confirm abused credentials and permissions are revoked; no unauthorized snapshot or replica paths remain.
2. Verify related backups, replicas, and repositories have been reviewed with proper access controls.
3. If a pepper was affected, confirm the new version is deployed, older hash cohorts are addressed, and old keys are not deleted until transition completes.
4. Confirm password reset works properly, reset tokens are single-use, and tokens do not leak via logs or URLs.
5. Test that older sessions/tokens are rejected per revocation decisions across all relevant instances and gateways.
6. Measure reset completion rates, rehash errors, login failures, and remaining legacy hashes.
7. Monitor anomalous logins, credential stuffing, and account recovery activity during heightened monitoring.
8. Verify alerts are active for database access, snapshot exports, service permissions, and KMS/HSM access.
9. Record containment completion timestamp, recovery timestamp, and residual risks.

A successful permission-revocation command alone does not prove containment. Re-verify using an authorized test principal or approved query to confirm the old access path is denied. Never use real customer data dumps for testing without explicit approval and safeguards.

## 11. Post-Incident Monitoring Metrics

Aggregate metrics track both remediation effectiveness and user impact:

| Metric | Purpose |
|---|---|
| `credential_store_access_anomalies_total` | Track anomalous access to the credential store or snapshots |
| `password_reset_required_accounts` | Count of accounts in cohorts required to reset |
| `password_reset_completed_total` | Reset completion progress by cohort and time |
| `password_hash_rehash_operations_total` | Hash upgrade outcomes after successful verification |
| `password_hash_legacy_records` | Remaining hashes using legacy algorithms/parameters |
| `pepper_access_failures_total` | Pepper/KMS/HSM access failures |
| `revoked_session_reuse_total` | Attempts submitting previously revoked sessions/tokens |
| `suspicious_login_events_total` | Anomalous login events following the incident |

Never use email, user ID, password hash, salt, pepper, or token as metric labels. To track cohorts, use aggregated cohorts with restricted access. Alert if reset progress lags behind plan, legacy hashes stop falling, new snapshot access appears, or revoked tokens are still accepted.

## 12. Common Mistakes in This Scenario

- **Assuming exposed hashes equal plaintext passwords taken:** hashes are not plaintext, yet offline guessing remains a real threat.
- **Assuming strong hashes mean no action needed:** strong KDFs increase guessing cost but do not eliminate risk from weak passwords, leaked identifiers, or exposed peppers.
- **Raising rate limits to block offline cracking:** rate limits only govern requests hitting the system, not hash copies analyzed externally.
- **Assuming salts are secrets:** salts are typically stored with hashes; their role is making each record's computation unique and defeating shared lookup tables.
- **Rotating the pepper without addressing old hashes:** an attacker holding both old hashes and the old pepper can still run guesses.
- **Re-hashing old hashes:** does not replace verifying original passwords and can lock users out.
- **Forcing every user to reset without scoping:** can cause severe disruption; base decisions on evidence and risk, expanding broadly if scope cannot be bounded.
- **Failing to revoke sessions when takeover evidence exists:** changing a password does not automatically invalidate every active session or refresh token.
- **Failing to check backups/replicas:** the exact same access path can continue exposing additional copies.
- **Putting hashes or tokens into investigation tickets/logs:** creates additional credential copies and widens incident scope.

## 13. Lessons Learned and Long-Term Improvements

Once contained, convert findings into owned improvements:

- Narrow read permissions on databases, replicas, and backups; use dedicated service accounts and periodic access reviews.
- Separate password hash stores from the secret manager/KMS/HSM; never co-locate peppers or key material with database copies.
- Standardize KDFs for new passwords, preferring Argon2id where suitable with parameters benchmarked on real hardware.
- Establish time-bound plans to upgrade legacy hashes via verify-then-rehash, or password resets for cohorts that cannot remain safely supported.
- Audit parsers and parameter bounds so tampered records cannot force servers into excessive KDF computation.
- Improve alerts on bulk reads, snapshot exports, permission changes, and KMS/HSM access.
- Drill session/token revocation, password resets, user communication, and forensic preservation.
- Review audit log retention and access controls; preserve needed evidence without creating extra stores of real passwords/hashes.
- Feed lessons into threat models, runbooks, provisioning workflows, and periodic security testing.

## 14. Closure Criteria for the Case Study

The response team should recommend closing the incident only when evidence shows:

- Affected databases, snapshots, replicas, and fields are scoped, or remaining unknowns are explicitly documented.
- Unauthorized access paths are blocked; abused credentials, permissions, and principals are remediated.
- Pepper and dependent secret status is verified; rotation/reset plans executed if needed.
- Affected cohorts have clear dispositions regarding password resets, rehashes, and session/token revocation.
- Users received appropriate notifications and have an official support channel.
- High-risk legacy hashes are addressed under a time-bound plan.
- Logs, evidence, timeline, and chain of custody are preserved; no real secrets or hashes appear in out-of-scope shared documents.
- Post-remediation tests confirm old permissions are denied, resets work, revoked sessions/tokens are blocked, and alerts fire.
- Remaining findings carry owners, deadlines, interim controls, and formal risk acceptance for any exceptions.
- The post-incident report documents root cause, impact, detection/containment/recovery timings, and required improvements.

This case demonstrates that protecting password hashes does not end with selecting a KDF. Database access controls, pepper management, storage formats, legacy hashes, reset workflows, sessions, auditing, and incident response all determine the blast radius when a credential store is exposed. Preparing these mechanisms ahead of time equips teams to respond from evidence and curb attackers' ability to exploit stolen copies.
