# Investigating authentication logs

## Objectives

After this lesson, you will be able to read and correlate authentication events to investigate credential incidents. You will recognize signs of brute force, password spraying, credential stuffing, and anomalous logins; distinguish signals observable in login flows from offline password guessing risks after a hash database exposure; and know how to preserve evidence and handle incidents without exposing additional credentials.

## 1. What do authentication logs help answer?

Authentication logs record what the system observed during identity verification: where a login request came from, which account it targeted, which authentication method was used, what the outcome was, and subsequent steps such as MFA, session creation, or password resets. When logged consistently and correlated via request ID or trace ID, logs help reconstruct timelines and determine impact scope.

Logs have limitations. A series of failed logins may indicate guessing behavior, but does not prove the password was exposed. Nor does a successful login by itself prove the legitimate account owner performed it. More importantly, offline password guessing typically happens against a copy of hashes an attacker already obtained; that computation generates no login requests on your system. Investigating credential incidents requires combining authentication logs with audit logs from databases, storage, backups, administration systems, and secret management services.

Password hashing protects stored passwords by transforming them into salted, computationally expensive one-way verification values. Argon2id, bcrypt, scrypt, and PBKDF2 are options designed for password hashing; they are not encryption mechanisms for decrypting passwords back. Operational logs may record the algorithm name and hash policy ID to investigate configurations, but must never record passwords, salts, or digests. If logs contain hashes, the logs themselves become a copy of data usable for offline password guessing.

## 2. Distinguishing attack types by signals

Different attack types can produce distinct event patterns. The table below describes common indicators, not absolute diagnostic rules.

| Attack type | Common pattern in logs | What to check |
|---|---|---|
| Brute force | Many password attempts against one or a few accounts, often from the same source | Frequency per source and account, verification outcomes, rate limits, and temporary lockouts |
| Password spraying | One source tries a few common passwords across many accounts | Distinct accounts per source within a time window; failure distribution across accounts |
| Credential stuffing | Many leaked username/password pairs tested against the service; often distributed across many IPs | Many targeted accounts, distributed devices or networks, anomalous successful logins, bot indicators |
| Offline password guessing | Attacker steals a copy of hashes and guesses on their own infrastructure | DB, backup, export, admin privilege, and secret store access audits; login logs cannot directly observe offline guessing |
| Session hijacking | Requests using cookies or tokens of an authenticated session from unusual devices/locations | Session creation events, refresh tokens, device changes, session revocations, and sensitive post-login actions |

**Brute force** typically concentrates many attempts on a single account or small group. **Password spraying** spreads attempts across many accounts to evade per-account lockout thresholds. **Credential stuffing** uses credential lists leaked elsewhere; attackers may test many accounts with a few known passwords. Techniques can overlap, and botnets or proxies make a single source IP insufficient for identification.

A login from a new country or device is only a signal to verify. Users may travel, switch networks, or reinstall devices. Combine approximate location, device history, MFA, post-login behavior, and security setting change events before drawing conclusions.

## 3. Designing log events sufficient for investigation

An authentication event should have a stable structure using UTC timestamps and clear fields. Example schema:

| Field | Purpose | Notes |
|---|---|---|
| `timestamp` | Order events chronologically | Use UTC; synchronize clocks across hosts |
| `event` | Event name | E.g. `auth.password.verify`, `auth.mfa.challenge`, `auth.session.created` |
| `outcome` | High-level result | `success`, `failure`, `denied`, `error` |
| `reason` | Standardized internal reason | E.g. `invalid_password`, `rate_limited`, `account_disabled`; do not return sensitive details to clients |
| `request_id`, `trace_id` | Link steps within the same request | Generate IDs containing no user data |
| `subject_ref` | Link events for the same account | Use an internal ID or controlled pseudonymous identifier; never put emails in metric labels |
| `source_ip` | Investigate request origin | Restrict access and retention per policy |
| `client_context` | Help identify client | Keep only required fields; avoid storing arbitrary full headers |
| `auth_method`, `mfa_result` | Identify method and verification outcome | Never log OTPs, backup codes, or challenge contents |
| `hash_scheme`, `hash_policy` | Identify hash configuration used during verification | Log only algorithm name and policy code; never hash strings, salts, or digests |
| `verify_duration_ms` | Measure verification cost | Used to detect latency changes and resource pressure |
| `session_ref` | Link session lifecycle events | Use a reference ID that cannot serve as a bearer token |

Example of a standardized failure event:

~~~json
{
  "timestamp": "2026-11-29T10:15:22.481Z",
  "event": "auth.password.verify",
  "outcome": "failure",
  "reason": "invalid_password",
  "service": "identity-api",
  "environment": "production",
  "request_id": "req-7f21c",
  "trace_id": "tr-5b810",
  "subject_ref": "acct-ref-v2-8d91",
  "source_ip": "203.0.113.42",
  "auth_method": "password",
  "hash_scheme": "argon2id",
  "hash_policy": "pwd-v3",
  "verify_duration_ms": 94
}
~~~

The values above are illustrative. `subject_ref` must be generated consistently so investigations can correlate events for the same account. If using HMAC to pseudonymize account identifiers, the HMAC key must be managed separately with restricted access and a rotation plan. Never use unkeyed hashes of emails or usernames as pseudonyms because inputs can be easily guessed.

Log events at key boundaries: start and end of password verification, MFA outcomes, session creation or revocation, password changes, reset requests and completions, recovery email or phone changes, MFA factor changes, and account lock/unlock events. You do not need to log every internal step if it does not aid investigation; what matters is reconstructing the sequence and final outcome.

## 4. Data that must never enter logs

Logs are often shipped to multiple systems: collectors, SIEMs, analytics stores, dashboards, exports, and backups. Every copy expands who can access the data. Design from the start so logs never become a secret store.

Never log:

- User passwords, even when verification fails.
- Password hash strings, salts, peppers, or encryption keys.
- Access tokens, refresh tokens, session cookies, API keys, authorization headers, or recovery codes.
- OTPs, MFA backup codes, security question answers, or active reset links.
- Full request bodies that might contain credentials.
- Personal information unnecessary for investigation.

Do not log secrets and rely on dashboard masking afterward. Data may already reside in raw logs or copies prior to masking. Emit only allowlisted fields. If inspecting request bodies during debugging is necessary, use controlled debugging that masks data before storage with a very short retention; collect no authentication fields by default.

Normalize and sanitize client-supplied values to prevent log injection, such as newline characters forging another log record. Enforce field length limits, validate data types, and strip arbitrary fields. Never use emails, usernames, IPs, session IDs, or request IDs as high-cardinality metric labels; metrics should use small-cardinality labels such as algorithm, policy, method, and outcome.

## 5. Finding anomalous patterns through correlation

Do not inspect isolated log lines one by one. Aggregate across multiple dimensions and compare against service baselines. The following queries are generic SQL examples; table names, time functions, and syntax must be adapted to your logging system.

**One source testing many accounts within 10 minutes** — a signal potentially matching password spraying or credential stuffing:

~~~sql
SELECT
    source_ip,
    COUNT(*) AS attempts,
    COUNT(DISTINCT subject_ref) AS accounts,
    SUM(CASE WHEN outcome = 'success' THEN 1 ELSE 0 END) AS successes
FROM auth_events
WHERE event = 'auth.password.verify'
  AND timestamp >= CURRENT_TIMESTAMP - INTERVAL '10 minutes'
GROUP BY source_ip
HAVING COUNT(*) >= 30
   AND COUNT(DISTINCT subject_ref) >= 10
ORDER BY attempts DESC;
~~~

**One account tested from many sources** — potentially a distributed attack or a user switching networks repeatedly:

~~~sql
SELECT
    subject_ref,
    COUNT(*) AS attempts,
    COUNT(DISTINCT source_ip) AS source_count,
    SUM(CASE WHEN outcome = 'success' THEN 1 ELSE 0 END) AS successes
FROM auth_events
WHERE event = 'auth.password.verify'
  AND timestamp >= CURRENT_TIMESTAMP - INTERVAL '15 minutes'
GROUP BY subject_ref
HAVING COUNT(*) >= 10
   AND COUNT(DISTINCT source_ip) >= 5
ORDER BY attempts DESC;
~~~

The thresholds of 30, 10, and 15 minutes in these examples merely illustrate how to group data. Do not treat them as universal safe thresholds. Tune according to normal traffic, user scale, network topology, peak hours, and risk levels. A corporate NAT IP may represent many legitimate users; a distributed attack may stay below any single-IP threshold.

**Successful login after a failure streak** must be examined alongside MFA and post-login events. An investigative query can fetch successful verifications and check the count of preceding failures for the same `subject_ref` within a time window. When this pattern appears, check device, IP, MFA outcome, session creation, password changes, MFA factor additions, and sensitive actions. A successful login after several failures can simply be the account owner recalling the right password after typos; raise suspicion only when corroborated by additional signals.

Observe both rates and absolute counts. For example, a failure rate rising from 1% to 5% might look unusual, yet if there are only a handful of requests the impact differs vastly from thousands of attempts per minute. Alert against baselines and time windows; separate production traffic from testing, health checks, and support team activity.

## 6. Correlating authentication logs with the credential lifecycle

Password verification is only one step in a chain of events. During investigation, reconstruct a timeline by `subject_ref`, `request_id`, `trace_id`, and `session_ref`:

1. Login request received.
2. Password verification succeeds or fails, along with `hash_policy` used.
3. MFA is challenged, completed, failed, or bypassed per policy.
4. Session is created, refreshed, revoked, or denied.
5. Whether password, recovery email, phone number, or MFA factors changed.
6. Whether sensitive post-login actions occurred, such as data downloads, API key creation, permission changes, or adding trusted devices.

If an account logs in successfully from an unfamiliar client, then adds a new MFA factor and revokes the old factor, that sequence requires priority investigation. If an account only shows a few failures followed by a successful login from a familiar device, the cause may be user typos. Conclusions must rest on the full sequence and corroborating evidence.

When `hash_policy` changes in logs, consult the policy registry to identify the corresponding algorithm, variant, and parameters. A policy code like `pwd-v3` must map to an immutable configuration. Policy changes can increase verification duration; correlate `verify_duration_ms`, CPU, and memory to distinguish normal post-rollout behavior from overload attacks.

If many hash parsing errors or unsupported hash formats appear, investigate possible data corruption, misdeployment, incomplete migrations, or unauthorized edits to the credentials table. This is not automatically proof of password guessing. Compare against release timestamps, migration history, DB audits, and access permission changes.

## 7. Investigating suspected hash exposure and offline guessing

When signs indicate unauthorized access or export of the credentials table, open a separate investigation track. Determine what data may have been read, when, which account or service performed it, the scope of copies, and whether the attacker could also have obtained supplementary secrets.

Check evidence sources:

- Database audit logs: bulk reads, exports, dumps, off-hours access, or unfamiliar identities.
- Audits for backups, snapshots, object storage, data warehouses, and operational support tools.
- Privilege grant history, service accounts, administrative connections, and network configuration changes.
- Secret manager or HSM: accesses to peppers, encryption keys, or related secrets.
- Pipeline, application server, and deployment tool logs that may have received copies of data.

Salts are typically stored alongside hashes and do not need to remain secret; a salt's purpose is giving each password a unique hashing input, preventing reuse of common precomputed lookup tables. A pepper is an optional supplementary secret, typically kept outside the database. Peppers do not replace salts or high-cost password hashing. If the pepper was exposed alongside the database, assume that supplementary protection layer is compromised.

If hashes were copied, attackers can guess passwords offline without generating additional events on the login service. Resistance depends on the algorithm, parameters, password length and unpredictability, and salt uniqueness. Argon2id is typically preferred where deployable; bcrypt, scrypt, or PBKDF2 may still exist in legacy systems and must be evaluated by their specific parameters. Looking solely at the algorithm name is insufficient to conclude security posture.

Rehash-on-login upgrades records when users log in validly, but does not erase hash copies the attacker already stole. If the original password was guessed from that stolen copy, saving a new hash does not change the user's password. For hash exposure incidents, evaluate password reset requirements, session revocations, and credential resets per impact scope while investigating the root cause of data access. Do not wait for full inventory migration before addressing accounts at risk of takeover.

## 8. Credential incident handling workflow

When an alert fires, follow ordered steps to minimize impact and preserve evidence.

**Verify the alert.** Check detection source, timing, environment, log field reliability, and baseline. Rule out approved tests, misconfigurations, or duplicate events. Never delete logs or alter original data during verification.

**Determine scope.** Group events by account, source, device, authentication method, and time window. Locate suspicious successful logins, active sessions, recovery factor changes, and sensitive actions. Distinguish suspected online attacks from suspected unauthorized access to the hash store.

**Preserve evidence.** Save relevant log extracts with metadata on source, extraction time, and extractor. Keep originals immutable or use log stores with access controls, auditing, and tamper detection. Synchronize timestamps, document queries and filter scopes so others can reproduce findings. Share only the minimum necessary data.

**Contain.** Depending on severity and evidence, apply rate limiting, block clearly malicious sources, enforce step-up MFA, pause sensitive actions, or require additional verification. For accounts showing signs of takeover, revoke sessions and refresh tokens, reset passwords via secure procedures, and audit and restore MFA factors. Avoid mass account lockouts based solely on failure counts, as attackers can abuse lockouts to cause denial of service.

**Eradicate and recover.** Patch the data access vector, revoke exposed permissions or keys, fix log configurations, strengthen backup protections, and re-verify credential data flows. If pepper or related secret exposure is discovered, execute the appropriate key rotation workflow and assess affected accounts. Test recovery and verification before lifting emergency controls.

**Post-incident monitoring.** Maintain heightened alerts for affected accounts, sources, and policies. Watch for anomalous successful logins, resets, MFA additions, token issuance, and retry attempts. Document root cause, exposure window, affected data, remediation actions, and improvement items.

## 9. Practice scenario: many failures followed by a successful login

Suppose the SIEM detects 420 failed verifications across 85 accounts from multiple IPs within 12 minutes. Afterward, three accounts show successful logins. One of the three accounts adds a new trusted device and creates an API key.

Do not draw conclusions from the number 420 alone. Check:

1. Do the IPs belong to a related ASN, proxy, or network range? Are there shared user agents, automation signs, or uniform request cadences?
2. Did each IP target one account or many accounts? From how many IPs was each account targeted? Does the pattern match spraying or stuffing?
3. Did the three successful logins use the right password, complete MFA, and come from previously seen devices?
4. After logging in, did the accounts change passwords, add MFA, create API keys, download data, or alter permissions?
5. Is there evidence from other sources of leaked credential lists or unauthorized access to the hash store?

If an account creates an API key from an unfamiliar device right after a suspicious login sequence, prioritize revoking sessions and the API key, verifying the account owner via a trusted channel, resetting the password, and auditing key usage. Expand the investigation to the other two accounts and accounts matching the same probing pattern. If only failures appear with no successful logins or subsequent activity, continue monitoring and tune rate-limiting controls per risk level.

Document conclusions based on evidence: what is confirmed, what remains a hypothesis, what data is missing, and what actions were taken. This prevents response teams from mistaking a statistical alert for a proven compromise.

## 10. Investigation checklist

- [ ] Logs include UTC timestamps, event names, outcomes, reasons, and consistent request/trace IDs.
- [ ] Events can be correlated by pseudonymous account, source, device, and session lifecycle.
- [ ] Logs record only algorithm and hash policy ID when needed; never passwords, hashes, salts, peppers, tokens, or OTPs.
- [ ] Baselines and queries exist by both source and account to detect brute force, spraying, and stuffing.
- [ ] MFA, session creation/revocation, password resets, and sensitive post-login actions have been audited.
- [ ] If hash exposure is suspected, DB, backup, export, storage, and secret manager audits have been inspected.
- [ ] Evidence is preserved under access control, with provenance and reproducibility.
- [ ] Containment measures are proportionate, avoiding mass lockouts causing denial of service.
- [ ] Recovery plans, post-incident monitoring, and root cause documentation are in place.

Effective authentication log investigation combines login patterns, MFA outcomes, session lifecycles, and data access audits. Logs reveal what the system observed; when hash theft is suspected, storage locations and copies must also be inspected because offline guessing can occur entirely outside the authentication service.
