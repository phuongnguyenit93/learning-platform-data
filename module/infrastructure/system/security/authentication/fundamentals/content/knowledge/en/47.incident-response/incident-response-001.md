# Authentication incident — Identity authentication incident response process

> **Chapter:** Incident response  
> **Topic:** Authentication incident  
> **Scope:** Security Authentication Fundamentals — preparation, detection, triage, investigation, containment, eradication, recovery, and lessons learned when incidents involve identities, credentials, MFA, passkeys, tokens, sessions, federation, and service identities.

## Learning Objectives

After this lesson, you can:

1. Identify and classify authentication, identity, and account compromise incidents.
2. Trigger incident response based on evidence, impact, confidence, and blast radius.
3. Assign the incident commander, technical lead, security analyst, communications lead, and evidence owner.
4. Collect, preserve, and correlate evidence without exposing additional credentials or personal data.
5. Investigate password spraying, credential stuffing, account takeover, MFA fatigue, token/session abuse, and service credential compromise.
6. Choose appropriately scoped containment: revoke sessions/tokens, disable credentials, block sources, require step-up, or restrict functionality.
7. Handle compromise of signing keys, identity providers, federation trust, and recovery channels.
8. Recover services in a safe order, re-verify trust, and monitor for signs of re-compromise.
9. Distinguish a security incident from an outage or configuration error of an identity dependency.
10. Write a timeline, incident report, lessons learned, and action items with owners.

## 1. What Is an Authentication Incident?

An **authentication incident** is an event or sequence of events indicating that an identity authentication process, credential, token, session, or trust relationship may have been compromised, abused, or is no longer operating according to policy. The incident may affect a single account, a service principal, multiple tenants, or the entire identity platform.

Examples:

- An attacker uses a leaked password to sign in to an account;
- Password spraying or credential stuffing results in one or more successful logins;
- A user is spammed with MFA push notifications and accidentally approves one;
- A refresh token is stolen and reused after rotation;
- A session cookie is stolen or continues operating after revocation;
- A private signing key is exposed, allowing forged tokens to be created;
- An OAuth client secret or service API key is exposed publicly;
- Federation trust is altered or an assertion is accepted improperly;
- A recovery flow is abused to take over an account;
- An identity provider or MFA provider outage prevents the system from verifying credentials;
- Misconfiguration causes tokens not to have their audience, issuer, or signature validated properly.

Not every login failure is an incident. A single mistyped password is usually normal activity; a burst of failures with a pattern, an anomalous login success, or an immediate factor change may indicate account takeover.

### Security Incidents vs. Availability Incidents

| Type | Response Objective | Examples |
| --- | --- | --- |
| Security incident | Prevent unauthorized access, preserve evidence, determine impact | Credential theft, token replay, signing-key compromise |
| Service incident | Restore authentication functionality in compliance with policy | IdP outage, database unavailable, MFA provider timeout |
| Mixed incident | Simultaneously address compromise and availability | Attacker overloads the token endpoint, or an outage masks credential abuse |

An outage can generate many login failures without being an attack. Conversely, an attacker can exploit an outage to perform actions in degraded mode. Both directions must be investigated.

## 2. Response Principles

Authentication incident response must protect both the security and the recoverability of the system.

### Core Principles

- **Verify before concluding:** distinguish signals, hypotheses, and confirmed evidence.
- **Limit scope:** contain the exact affected account, credential, client, tenant, or service.
- **Preserve evidence:** record the timeline, request IDs, token references, and redacted logs before changing state when the situation permits.
- **Revoke trust when needed:** compromised credentials must be revoked; do not keep them active merely to avoid disruption.
- **Do not lower authentication standards:** an outage is not a reason to skip signature, issuer, audience, MFA, or authorization checks.
- **Prefer reversible actions:** use step-up, narrowly scoped session revocation, or temporary action limits before broad lockouts, if risk permits.
- **Single source of coordination:** the incident commander aligns priorities and decisions affecting multiple teams.
- **Clear communication:** announce events, impact, guidance, and updates through approved channels.
- **Verify after containment:** confirm the attacker no longer has sessions, tokens, secondary credentials, or persistence.

### Do Not Destroy Evidence

Do not hastily delete accounts, logs, device records, or credential metadata if evidence can be preserved first. When a threat is active, containment may take priority; record the action, timestamp, and rationale for subsequent investigation.

### Do Not Collect Secrets for Investigation

Incident responders do not need to ask users to send passwords, OTPs, recovery codes, or tokens. Use event IDs, session references, credential references, device context, and protected logs.

## 3. Scope and Incident Taxonomy

Classifying by credential type, authentication stage, and affected assets helps select the right playbook.

| Incident Group | Common Indicators | Potentially Affected Assets |
| --- | --- | --- |
| Password compromise | Unusual login, credential stuffing, password spraying | User account, session, user data |
| MFA compromise | Push fatigue, OTP phishing, factor replacement | Account, recovery path, assurance |
| Passkey/authenticator issue | Unusual credential enrollment, lost authenticator | Public-key credential, account |
| Token compromise | Access/refresh token theft, replay, wrong audience | API, resource server, delegated access |
| Session compromise | Cookie theft, session fixation, session reuse | Web/mobile session, account actions |
| Signing-key compromise | Unauthorized token/assertion signing | Multiple clients/APIs/tenants |
| Client/service credential | Exposed API key, client secret, private key | Workload, database, SaaS integration |
| Federation compromise | IdP/SP trust, redirect URI, SAML/OIDC validation | Federated accounts, enterprise apps |
| Account recovery abuse | Abused recovery link/code | Account ownership, credential enrollment |
| Identity platform outage | Widespread login/token/introspection/session errors | Availability, business operations |
| Privileged identity abuse | Abnormal use of admin account or break-glass | IAM policy, tenant, signing configuration |

### Classification by Impact

- **Identity:** a single user, a group, a service account, or a privileged principal?
- **Scope:** one application, one tenant, multiple tenants, or an entire issuer?
- **Privilege:** standard read access, sensitive data, admin, or signing authority?
- **Outcome:** attempt only, authenticated, session created, sensitive action executed, or trust modified?
- **Duration:** ongoing, ended, or unknown?
- **Confidence:** suspected, strong evidence, or confirmed?

## 4. Severity and Incident Trigger Criteria

Severity determines response speed, staffing, and escalation level. Severity should consider impact and confidence; it should not be based solely on event volume.

| Level | Reference Criteria | Examples |
| --- | --- | --- |
| Critical | Compromise of a trust root or multiple privileged principals; broad scope; attacker can issue unauthorized credentials/tokens | Signing key compromise, IdP admin takeover |
| High | Account/service with significant privileges compromised, or token/session abuse with evidence | Refresh token reuse accompanied by sensitive actions |
| Medium | Suspicious behavior with limited scope, no severe impact observed yet | MFA fatigue on a few accounts |
| Low | Isolated signal or unconfirmed anomaly | A single login from a new source, a few password failures |
| Informational | Approved change event or status requiring monitoring | Scheduled rotation, expiring credential |

### Trigger an Incident When

- A successful login occurs after a credential attack sequence with unusual context;
- Refresh token reuse or session reuse is confirmed;
- An MFA factor, recovery email, or passkey is modified without authorization;
- A signing key, client secret, or service credential is exposed;
- There is evidence that forged tokens/assertions were accepted;
- A privileged identity performs an unapproved action;
- Multiple tenants or services are affected simultaneously;
- An identity provider shows signs of compromise, not merely an outage;
- A recovery flow grants access to someone other than the rightful owner.

### Distinguishing Confidence from Severity

A signal with low confidence but high potential impact still requires rapid triage; it does not necessarily require declaring Critical immediately. Conversely, an event with high confidence but low impact can be handled under a narrowly scoped playbook.

## 5. Incident Roles and Coordination

During a major incident, multiple teams may work together. Clear roles help prevent conflicting actions or missed decisions.

| Role | Responsibilities |
| --- | --- |
| Incident commander (IC) | Coordinates, sets priorities, approves major containment decisions, and tracks progress |
| Security incident lead | Leads threat analysis, compromise scoping, and containment |
| Identity/IAM technical lead | Understands issuers, credentials, tokens, sessions, federation, and policies |
| Platform/SRE lead | Investigates availability, dependencies, capacity, and recovery |
| Application owner | Determines business impact and verifies functionality after recovery |
| Evidence custodian | Collects, preserves, controls access to, and maintains chain of custody |
| Communications lead | Prepares internal/customer notifications upon approval |
| Legal/privacy/compliance | Assesses notification obligations and data handling |
| Scribe | Records the timeline, decisions, owners, evidence, and action items |

One person may fill multiple roles in a small incident. For Critical/High incidents, a clear IC and decision recorder are required.

### Coordination Rules

- All actions affecting multiple tenants/services must be recorded and coordinated through the IC;
- System owners confirm technical impact before major configuration changes;
- The security lead confirms threat scope and containment;
- Communications does not speculate on root cause or scope;
- Escalate when an owner is missing, evidence is lost, or containment fails.

## 6. Pre-Incident Preparation

Effective response begins before an incident occurs.

### Things to Prepare

- Inventory of issuers, clients, resource servers, credentials, and owners;
- Trust boundary and dependency diagrams;
- Runbooks for each credential/token/session type;
- Mechanisms to revoke sessions, refresh tokens, API keys, certificates, and signing keys;
- Protected and periodically tested break-glass accounts;
- Communication channels outside the primary identity provider;
- Audited log/evidence access procedures;
- Synthetic accounts/test tenants with limited privileges;
- Failover and degraded mode procedures;
- Third-party and escalation contact lists;
- Incident timeline and report templates;
- Tabletop and technical exercises.

### Containment Readiness

Before an incident, you must know:

- Can tokens be revoked by subject, session, or token family?
- Can a client or issuer be disabled without bringing down all applications?
- Within what timeframe can a signing key be rotated and verifiers/JWKS updated?
- Can reauthentication or step-up be forced for an affected group?
- Can recovery or enrollment be paused temporarily?
- Can an MFA provider outage be distinguished from MFA abuse?

Do not wait until a compromise occurs to figure out how to revoke credentials.

## 7. Incident Response Lifecycle

A general process can be divided into phases: prepare, detect, analyze, contain, eradicate, recover, and learn. In practice, phases may iterate as new evidence emerges.

`````````mermaid
flowchart TD
    A["Prepare: inventory, runbook, access"] --> B["Detect: alert, report, anomaly"]
    B --> C["Analyze: validate evidence and scope"]
    C --> D{"Incident confirmed?"}
    D -- "No" --> E["Close as benign/configuration issue; retain notes"]
    D -- "Yes" --> F["Contain: limit attacker access"]
    F --> G["Eradicate: remove persistence and root cause"]
    G --> H["Recover: restore trusted authentication"]
    H --> I["Monitor: detect recurrence"]
    I --> J["Learn: post-incident review and actions"]
    J --> A
`````````

### Detect

Receive alerts, user reports, threat intelligence, or third-party signals. Record the time received, source, and incident ID.

### Analyze

Verify events, classify outcomes, build the timeline, identify principals/resources, check successes following failures, and assess the extent of compromise.

### Contain

Prevent the attacker from continuing to use credentials/sessions/tokens or modifying trust. Choose the smallest-scope containment that addresses the risk.

### Eradicate

Remove exposed credentials, persistence, malicious clients, redirect URIs, unfamiliar factors, unauthorized keys, or weak configurations.

### Recover

Restore services and reissue credentials through a trusted workflow; verify tokens, sessions, policies, and monitoring.

### Learn

Draw lessons on root cause, detection gaps, response latency, communication, and control changes.

## 8. Initial Triage and Evidence Collection

Triage must answer: what happened, which principal, which assets, since when, is it still ongoing, and what evidence confirms it?

### Information to Record

- Incident ID, alert ID, and detection rule/version;
- Event time and ingest time;
- Subject/client/tenant reference;
- Authentication method and credential type;
- Processed source/device/network references;
- Login success/failure, MFA outcome, token issuance/use;
- Session/token/credential reference;
- Request/correlation ID;
- Accessed resource/action;
- Deployments, key rotations, policy changes, or outages near that time;
- Collector, log source, and export timestamp.

### Evidence Sources

- Identity provider authentication/audit logs;
- API gateway and resource server logs;
- Token issuance/introspection events;
- Session store audits;
- MFA/passkey provider events;
- Credential enrollment/revocation history;
- KMS/HSM signing audits;
- Secret manager access logs;
- Device/session risk signals;
- WAF/network/DNS telemetry;
- Change management and deployment records.

### Do Not Collect

- Passwords or password hashes to send over chat;
- OTPs, TOTP seeds, recovery codes;
- Raw access/refresh/ID tokens;
- Session cookies or Authorization headers;
- Private keys/client secrets;
- Bulk unrelated PII.

Prefer references and redacted evidence. If sensitive artifacts must be preserved for investigation, store them in an evidence repository with access control, encryption, auditing, and appropriate retention.

## 9. Timeline and Chain of Custody

A timeline links events across multiple systems; chain of custody proves evidence has not been altered or accessed without authorization.

### Timeline

Record:

- Time of detection and incident activation;
- First credential failure;
- First suspicious login/token/session success;
- MFA/recovery/factor changes;
- Sensitive actions or accessed data;
- Containment time;
- Revocation/disablement/rotation;
- Time attacker activity stopped;
- Recovery and verification.

Standardize timestamps to UTC and store both event time and ingest time. Note clock skew if log sources are unsynchronized.

### Chain of Custody

For critical evidence:

1. Record the source and collection method;
2. Record the collector, timestamp, and incident ID;
3. Keep originals in read-only storage if possible;
4. Compute integrity hashes for exported files;
5. Log every access/transfer;
6. Restrict view and export permissions;
7. Document redactions or transformations performed;
8. Apply retention/legal hold per policy.

Do not edit original evidence directly to scrub PII. Create a redacted working copy and maintain a link to the original artifact in a controlled repository.

## 10. Blast Radius Assessment

Blast radius is the scope of accounts, credentials, applications, tenants, resources, and data that may be affected.

### Questions

- Does the compromised credential belong to a user, service, admin, or issuer?
- Is the credential shared across multiple apps/environments?
- What audience/scope do the tokens have?
- Which sessions or token families were created from that login?
- Were any refresh tokens or secondary credentials issued?
- Can the account change email, MFA, recovery, or identity links?
- Were sensitive actions performed after authentication?
- Do other clients/tenants share the same signing key or trust configuration?
- Are there backups/replicas/logs containing the exposed credential?

### Scope Classification

| Level | Scope | Handling Direction |
| --- | --- | --- |
| Single principal | One user/service identity | Revoke related credentials/sessions, inspect actions |
| Client/application | One OAuth client or application | Disable/rotate client credentials, inspect audiences |
| Tenant | Multiple principals in one tenant | Tenant containment, review policies and admins |
| Issuer/platform | Multiple clients/resource servers | Platform-level incident, assess keys/trust |
| Cross-organization | Federation/vendor/partner | Coordinate with stakeholders and assess trust boundaries |

Do not conclude blast radius solely from alert counts. A single signing key can have massive impact even from a single event; a brute-force burst can generate thousands of failures without a single compromised account.

## 11. Containment: Limiting Attacker Access

Containment aims to stop the attacker from continuing to use credentials, tokens, sessions, or trust relationships. Choose measures based on evidence and blast radius.

### Containment Measures

- Revoke sessions or session families;
- Revoke refresh tokens and authorization grants;
- Disable or rotate passwords/API keys/client secrets;
- Revoke certificates or workload credentials;
- Force reauthentication or step-up for affected principals;
- Temporarily pause password reset, MFA enrollment, or account linking if the flow is being abused;
- Disable a compromised OAuth client or federation connection;
- Block sources/campaigns at the gateway/WAF when evidence is sufficient;
- Restrict scopes, audiences, or sensitive operations;
- Pause token issuance if signing trust is no longer safe.

### Choose the Smallest Effective Scope

If one account is compromised, revoking that account's sessions and credentials may suffice. If a signing key is compromised, locking one user is not enough; all tokens that could be signed by that key and every verifier trusting the issuer must be addressed.

### Disruptive Containment

Mass session revocation, disabling an IdP, or rotating a signing key can lock out many legitimate users. Before executing, the IC must know:

- The scope of affected users/services;
- Whether safe rollback is possible;
- Whether old credentials are still safe;
- Whether verifiers will receive the revocation/key update;
- Whether an approved break-glass path exists;
- Whether customers or application owners must be notified.

If a credential has been compromised, do not roll back to that credential merely to reduce downtime.

## 12. Eradication: Removing Root Causes and Persistence

After containment, root causes must be eliminated so the attacker cannot return via another credential or access path.

### Check for Persistence

- Secondary accounts or new admin accounts;
- Unfamiliar passkeys/security keys;
- New MFA phones, authenticators, or recovery emails;
- New OAuth clients, refresh tokens, or grants;
- Unrevoked sessions;
- New API keys, SSH keys, certificates, or workload identities;
- Modified redirect URIs, federation trust, or IdP configuration;
- Added roles/groups/permissions;
- Email forwarding rules or mailbox compromise related to recovery;
- Modified automation secrets or CI/CD variables;
- Disabled logging/alert suppression.

### Removal

- Delete/revoke unauthorized credentials;
- Revoke sessions, token families, and grants;
- Restore policies, redirect URIs, and trust configurations;
- Rotate exposed secrets and update consumers;
- Re-enroll factors via a strong verification process;
- Patch root causes such as XSS, phishing flows, secret exposure, or weak access policies;
- Verify all replicas/caches have received the new state;
- Verify old tokens/credentials are no longer accepted.

Do not remove only the first artifact seen. Find the initial cause and all credentials that may have been exposed at the same time.

## 13. Recovery: Restoring Trusted Services and Identities

Recovery is not simply turning endpoints back on. The system must return to a state where identities and permissions can be verified with vetted trust material.

### Recovery Checklist

1. Root cause is addressed or an approved mitigation is in place;
2. Compromised credentials/secrets/keys have been revoked/rotated;
3. Issuer, audience, signing algorithm, and JWKS are verified;
4. Session/token/recovery state is synchronized;
5. Resource servers and clients have received the new configuration;
6. MFA/passkeys/recovery factors of affected principals are verified;
7. Synthetic login/token/validation transactions succeed;
8. Security controls and alert pipelines are operational;
9. Traffic is reopened in phases;
10. Monitor for recurrence and rollback triggers.

### Phased Recovery

- Canary one client/tenant or a small user group;
- Verify login and token issuance;
- Verify token validation at resource servers;
- Verify revocation and session behavior;
- Expand in batches;
- Monitor failure rates, latency, and security alerts;
- Close the incident only when stability is evidenced.

### Recovering User Accounts

When an account is taken over:

- Verify the requester under an independent recovery policy;
- Revoke attacker-added sessions/tokens and factors;
- Reset credentials through a trusted channel;
- Re-enroll MFA/passkeys if needed;
- Check email/phone/recovery channels;
- Notify of critical activity and provide account protection guidance;
- Review actions/data access during the compromise window.

Do not send temporary passwords, OTPs, or recovery codes over insecure channels. Do not use the suspected compromised email/phone itself as the sole proof.

## 14. Playbook: Password Spraying and Credential Stuffing

### Indicators

- Failures increase across many subjects;
- One source/campaign tries many accounts;
- Failures per account are low, but unique subjects are high;
- Traffic is distributed across many IPs with a similar pattern;
- Some login successes appear after a sequence of failures;
- Recently logged-in accounts have new devices/sessions.

### Investigation

1. Check reason codes to separate invalid credentials from dependency errors;
2. Identify unique subjects, sources, clients, ASNs, and user-agent patterns;
3. Find login successes following failures;
4. Check MFA completion and session creation;
5. Identify sensitive actions after login;
6. Compare against baseline, maintenance, and provider health.

### Containment

- Rate limit by account, source, client, and campaign;
- Block high-confidence sources for a limited duration;
- Force step-up on at-risk accounts;
- Revoke sessions for confirmed takeover accounts;
- Reset credentials or force password changes per policy;
- Do not bulk-lock accounts merely for sharing an IP/NAT;
- Protect recovery endpoints so attackers do not pivot to abusing the reset flow.

### Recovery and Follow-Up

- Monitor successes after containment;
- Check password reuse and breach exposure;
- Review rate-limit thresholds and bot controls;
- Improve telemetry for distributed sources/campaigns;
- Notify affected users per policy.

## 15. Playbook: Account Takeover and MFA Fatigue

### Indicators

- Login success from an unusual source/device;
- Multiple MFA challenges denied/timed out, followed by an approved challenge;
- Factor, email, or phone recently changed;
- Recovery flow completed right before login;
- New session performs sensitive operations;
- User reports they did not initiate the login or approval.

### Investigation

- Identify the login transaction, method, and assurance;
- Check the challenge ID and approval timestamp;
- Identify the device/source sending the challenge;
- Check factor enrollment/recovery changes;
- List sessions, refresh tokens, and token families;
- Review actions, data access, and account linking after login;
- Check mailbox/device compromise that may assist the attacker.

### Containment

- Revoke all related sessions/tokens;
- Pause new factor/recovery changes if being abused;
- Force reauthentication via a trusted factor;
- Remove unfamiliar factors after verifying the account owner;
- Restrict sensitive actions and require step-up;
- Alert the user via an independent channel;
- Escalate if the account has admin privileges or sensitive data access.

### Recovery

- Verify the account owner via an independent procedure;
- Re-enroll passkeys/MFA;
- Check recovery email/phone and trusted devices;
- Rotate passwords/credentials when exposure is possible;
- Revoke old sessions and refresh token families;
- Monitor the account after recovery.

Do not ask users to approve additional push notifications to prove their identity during suspected MFA fatigue. Use an approved alternative verification procedure.

## 16. Playbook: Token, Session, and Signing-Key Compromise

### Token/Session Theft

**Indicators:** tokens used from unusual contexts, refresh token reuse, sessions remaining active after revocation, or inappropriate sensitive actions.

**Actions:**

1. Identify token type, issuer, audience, scope, subject, and token family reference;
2. Identify which resource servers accepted the token;
3. Revoke related refresh token families, sessions, and grants;
4. If JWT access tokens cannot be revoked immediately, use a denylist/version or restrict resources per policy;
5. Rotate source credentials if the token was obtained from a client secret/password;
6. Inspect endpoints/logs/storage that may have leaked the token;
7. Verify old tokens are rejected or expire within SLA.

### Signing-Key Compromise

A signing-key compromise is a high-tier trust incident because the attacker can mint forged tokens/assertions trusted by verifiers.

**Emergency Actions:**

1. Declare a Critical incident and identify the key ID, algorithm, issuer, verifiers, and token population;
2. Stop signing with the compromised key;
3. Generate a new key pair in KMS/HSM under controlled procedures;
4. Publish the new public key and update issuers/verifiers;
5. Block the old key to the extent supported by verifiers; do not merely wait for tokens to expire if the attacker can keep signing;
6. Force refresh JWKS/trust caches and check for stale nodes/regions;
7. Revoke potentially affected sessions/tokens;
8. Investigate KMS/HSM access permissions and export/key operation sources;
9. Search for anomalous tokens/assertions issued during the compromise window;
10. Verify all verifiers reject new tokens signed with the old key.

### Notes

- The old public key may need to be retained to verify valid tokens during normal rotation; when a private key is compromised, the decision to keep/drop the key must follow incident policy.
- Do not export a private key to a file or chat channel for emergency handling.
- Do not change the key only on the issuer; verifiers, gateways, caches, and regional replicas must all be updated.
- Monitor tokens signed with the new key and unknown `kid` events after rotation.

## 17. Playbook: OAuth Client, Federation, and Service Credential Compromise

### OAuth Client Secret / API Key

- Identify the client ID, owner, audience, scope, and consumers;
- Check where the credential was exposed: source, CI, logs, or secret manager;
- Create a new credential or replacement client registration;
- Roll out to all consumers;
- Revoke the old secret and verify the provider rejects it;
- Revoke related grants/tokens/sessions if necessary;
- Reduce scope and separate credentials by environment.

### Federation Trust Compromise

- Identify the issuer, SP/client, metadata version, and signing certificate;
- Check redirect URIs, audience, recipient, state, nonce, and assertion IDs;
- Disable the compromised trust relationship if necessary;
- Replace signing certificates/keys per procedure;
- Verify metadata and trust bundles at all consumers;
- Inspect account linking and provisioning occurring during the incident window.

### Workload / Service Identity

- Identify the workload, namespace, node, service account, and trust policy;
- Check credential type: API key, client secret, mTLS certificate, workload token;
- Revoke/rotate credentials and update consumers;
- Pause the workload or restrict network access when necessary;
- Check secret manager reads, KMS signing, and service-to-service access;
- Search for lateral movement to other services;
- Verify old credentials are no longer accepted.

## 18. Playbook: Identity Provider Outage or Misconfiguration

Not every outage is a security incident, but you must evaluate whether the failure weakens authentication decisions.

### Outage Indicators

- Token endpoint timeouts or rising 5xx errors;
- JWKS/discovery unreachable;
- MFA provider slow or failing to send challenges;
- Session store/database unavailable;
- KMS/HSM signing failures;
- Clock drift or TLS/DNS errors;
- Multiple clients/regions affected simultaneously after a deployment.

### Distinguishing from Compromise

- Check recent deployments/configuration changes;
- Correlate provider health and network telemetry;
- Determine whether tokens/signatures/issuers are being accepted improperly;
- Check for unusual admin changes and signing operations;
- Search for login/token successes from unexpected principals;
- Check whether any trust policy was relaxed or unexpectedly failed open.

### Response

- Activate a service incident or mixed incident based on evidence;
- Apply approved degraded mode;
- Local JWT validation continues only if the key cache is still trusted and tokens are valid;
- An opaque token introspection cache miss must not be treated as active;
- Do not bypass signature, issuer, audience, or MFA policies;
- Limit retry storms and apply load shedding;
- Recover dependencies in order;
- After recovery, inspect tokens/sessions accepted during the outage window.

## 19. Communication, Notification, and External Coordination

Authentication incidents can affect access, personal data, and business operations. Communications must be accurate, controlled, and avoid disclosing information that helps the attacker.

### Audiences

- Affected users;
- Application/service owners;
- IAM/security/platform teams;
- Customer support;
- Leadership and incident management;
- Legal/privacy/compliance;
- Relevant identity providers, cloud providers, or vendors;
- Authorities/partners under applicable obligations.

### Notification Content

- What is known and unknown;
- Confirmed scope of impact;
- Timing and current status;
- Actions users need to take;
- Official support channels;
- Time of the next update;
- Guidance not to share passwords, OTPs, or recovery codes.

Do not publish IPs, detection thresholds, detailed containment methods, or sensitive evidence on public channels. All external communications require authorized approval.

### Vendor Coordination

When an incident involves an IdP/MFA/cloud vendor:

- Use prepared escalation contacts;
- Provide redacted timestamps, request IDs, tenant/client references, and symptoms;
- Do not send raw tokens, passwords, or private keys;
- Request scope and timeline confirmation from the vendor;
- Record vendor responses and vendor-dependent decisions.

## 20. Incident Closure and Post-Incident Review

Do not close an incident simply because alerts have gone quiet. Evidence is required that the attacker no longer has access and the system has returned to a trusted state.

### Closure Criteria

- Containment is complete and verified;
- Compromised credentials/tokens/sessions/trust have been revoked or replaced;
- Persistence has been checked;
- Recovery is complete and service health is stable;
- Monitoring/alert pipelines are operational;
- Owners confirm dependent applications work;
- Residual risks and exceptions are documented;
- Communications and notification obligations are handled;
- Action items have owners and deadlines.

### Post-Incident Review

Evaluate:

- Root cause and contributing factors;
- Which detection triggered first and which detections were missing;
- Time from compromise to detection/containment/recovery;
- Which evidence was missing or arrived late;
- Whether containment was too broad or too narrow;
- Whether degraded mode introduced risk;
- Whether communication was accurate and timely;
- Which credential lifecycles, access controls, or policies need changes;
- Which tests/runbooks need to be added.

### Good Action Items

Each action item needs:

- Description of the specific change;
- Owner;
- Priority;
- Deadline;
- Dependencies;
- How completion is verified;
- Link to incident/evidence;
- Tracking status.

Avoid vague conclusions such as “improve security.” State concrete controls, e.g., “enable refresh token reuse detection for all confidential clients and alert within one minute.”

## 21. Sample Incident Record

The following template is a reference framework for documenting an incident. Store only approved references and evidence; do not enter passwords, tokens, or secrets.

`````````yaml
incident:
  id: IR-2026-0042
  title: Suspected account takeover
  category: authentication
  severity: high
  confidence: medium
  status: investigating
  detected_at: "2026-11-22T07:10:00Z"
  commander: identity-incident-commander
  technical_owner: iam-oncall
scope:
  tenant_ref: tenant-17
  subject_ref: sub-hmac-31a9
  client_id: web-portal
  session_refs:
    - sess-ref-01
evidence:
  alert_ids:
    - alert-2026-0142
  request_ids:
    - req-7d11
  sources:
    - idp-audit
    - api-gateway
    - session-store-audit
timeline:
  - at: "2026-11-22T07:10:00Z"
    event: detection
    note: "Unusual login sequence detected"
  - at: "2026-11-22T07:18:00Z"
    event: containment
    note: "Related sessions revoked"
decisions:
  - action: revoke_session_family
    approved_by: incident-commander
    reason: suspected_session_compromise
    result: completed
recovery:
  credential_reset: pending
  factor_review: pending
  monitoring_window: 24h
`````````

This example uses simulated data. In a real system, the incident record requires access control, auditing, retention, and protected evidence links.

## 22. Acceptance Test Suite and Exercises

| Case | Exercise Method | Expected Result |
| --- | --- | --- |
| Alert intake | Fire a test authentication alert | Creates incident record with ID and owner |
| Severity triage | Provide evidence at multiple impact levels | Severity/confidence are classified separately |
| Role assignment | Trigger a High incident | Has IC, security lead, technical owner, and scribe |
| Evidence collection | Collect events from IdP/gateway/session store | Has source, timestamp, request ID, and access control |
| Secret redaction | Send test token/password markers into log paths | Does not appear in tickets, chat, or alerts |
| Timeline | Send events from multiple services with clock offset | Timeline records UTC, event time, and ingest time |
| Chain of custody | Export an evidence file | Has hash, collector, timestamp, and access log |
| Blast radius | Simulate a single user compromise | Only related principals/resources are identified |
| Password spraying | Emit events across many subjects | Detects campaign without accidentally locking entire tenant |
| Credential stuffing | Simulate login success after failure sequence | Inspects session and subsequent actions |
| MFA fatigue | Multiple denies/timeouts then approve | Alert and playbook require factor verification |
| Passkey enrollment abuse | Add unfamiliar credential after risky login | Detects enrollment and supports revocation |
| Account takeover | Unusual login then recovery factor change | Revokes sessions/tokens and verifies owner |
| Refresh token reuse | Use an already-rotated token family | Revokes family per policy and audits |
| Session theft | Use session from unusual context | Session is restricted/revoked after triage |
| Signing key compromise | Simulate key marked compromised | Stops signing, rotates key, updates verifiers |
| JWKS stale cache | Keep a verifier using an old key set | Identifies stale node and verifies old key blocked |
| OAuth client secret leak | Mark a test secret exposed | Rotates client credential and checks consumers |
| Service API key leak | Use a revoked key | Provider/verifier rejects old credential |
| mTLS certificate revoke | Use a revoked certificate | Handshake/identity rejected per policy |
| Federation trust change | Modify metadata/redirect URI outside change | Alerts and checks issuer/client trust |
| Recovery abuse | Use a consumed recovery token | Rejects replay, does not change credential |
| IdP outage | Block token endpoint | Policy-compliant degraded mode, no fail-open |
| MFA provider outage | Cause widespread provider timeouts | Service incident distinguished from MFA abuse |
| Session store outage | Make store unavailable | Does not forge sessions or skip checks |
| Break-glass | Use emergency account in exercise | Has approval, MFA, audit, and post-use revoke/rotation |
| Containment scope | Revoke one subject in a large tenant | Does not disrupt out-of-scope principals |
| Containment rollback | Test recovery after false positive | Has approved rollback and audit |
| Eradication | Search for secondary factors/clients/sessions | Persistence is detected and removed |
| Recovery canary | Recover one client/tenant | Login, token, validation, and revocation all work |
| Recovery monitoring | Monitor after recovery | No reappearance of compromise indicators |
| Communications | Draft simulated notification | Accurate content, approved, no secret leakage |
| Vendor escalation | Send redacted evidence | Vendor receives enough context without raw credentials |
| Post-incident review | Conclude tabletop | Has root cause, owners, and measurable action items |
| RTO/RPO | Drill failover/restore | Meets targets and verifies revoked/one-time state |
| Alert pipeline loss | Stop collector during exercise | Telemetry gap is detected |
| Incident record | Complete record template | Has timeline, evidence, decisions, and recovery state |

Exercises should include benign, attack, and outage scenarios. The goal is not only to prove responders know how to run commands, but also to confirm containment does not destroy evidence, lower authentication standards, or cause out-of-scope impact.

## 23. Authentication Incident Response Checklist

- **Detection:** Does the alert or report have a source, timestamp, event ID, and owner?
- **Classification:** Security incident, service incident, or mixed incident?
- **Severity:** Are impact, confidence, scope, and privilege evaluated?
- **Command:** Are incident commander, technical lead, evidence owner, and scribe assigned?
- **Evidence:** Are logs, request IDs, and session/token references preserved with chain of custody?
- **Privacy:** Are passwords, OTPs, tokens, cookies, and private keys excluded from collection or sharing?
- **Timeline:** Are event time, ingest time, clock skew, and decisions recorded?
- **Blast radius:** Are affected users, services, clients, tenants, issuers, audiences, and resources identified?
- **Containment:** Are sessions/tokens/credentials/trust revoked within the proper scope?
- **Persistence:** Have unfamiliar factors, OAuth grants, clients, roles, redirect URIs, and recovery channels been checked?
- **Eradication:** Have root causes and secondary credentials been removed?
- **Recovery:** Are issuers, keys, JWKS, sessions, policies, and applications verified?
- **Availability:** Do degraded mode, retries, and failover avoid bypassing authentication?
- **Communications:** Have users, owners, and vendors received approved information?
- **Monitoring:** Is recurrence monitoring active after containment/recovery?
- **Closure:** Are residual risks, notifications, and action items recorded?
- **Learning:** Are runbooks, alerts, tests, and controls updated?

### Self-Check Questions

1. Why is an authentication incident not synonymous with a login failure?
2. When should an incident be classified as a mixed incident rather than solely a security or service incident?
3. How does severity differ from confidence?
4. Why should the incident commander and evidence custodian have separate responsibilities?
5. What fields are needed in a timeline and chain of custody?
6. How do you determine blast radius when a signing key is compromised?
7. Why should containment not merely delete the first discovered account?
8. When should you revoke sessions/tokens versus rotate a signing key?
9. Why must you not roll back to a compromised credential?
10. Why does an identity provider outage not permit skipping signature or audience validation?
11. Which persistence paths must be checked after an account takeover?
12. What criteria prove an incident is ready for closure?

## Conclusion

**Authentication incident response is the process of restoring trust: determining what was compromised, limiting attacker access, removing persistence, and re-verifying identities before restoring service.** Responders must properly distinguish security incidents from outages, assign roles, preserve evidence, build a timeline, and assess blast radius across principals, credentials, tokens, sessions, issuers, and resources. Containment must revoke the right credentials/sessions/grants; signing-key or federation compromise must be handled at the trust platform scope. Recovery requires verifying keys, policies, sessions, factors, and all verifiers before reopening traffic. An incident only ends once persistence is checked, services are stable, affected parties receive appropriate guidance, and action items have owners. Exercises, audits, and post-incident reviews shorten detection and response time while maintaining authentication standards and protecting personal data.
