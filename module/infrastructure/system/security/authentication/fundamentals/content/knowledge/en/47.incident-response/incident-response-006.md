# Containment

> **Chapter:** Incident response  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Containing authentication incidents to block continued account takeover, use of exposed credentials, or lateral spread to other services; while preserving evidence, maintaining essential services, and verifying that measures have taken effect.

## 1. What Is Containment?

**Containment** is the incident response phase aimed at limiting the scope and impact of an ongoing incident. For authentication systems, the goal is to prevent the attacker from continuing to use a compromised identity, credential, session, token, device, or workload; block movement to other trusted systems; and create conditions to investigate, eradicate root causes, and recover safely.

For example, the security team detects an employee account logging in from an unfamiliar device, adding a new MFA method, and accessing sensitive data. Changing the password is not enough: the attacker may still hold a session cookie, refresh token, newly registered passkey, or OAuth application grant. Containment must identify those access paths, revoke or isolate them within scope, and verify every enforcement point rejects the old credentials.

Containment is not just locking an account. An overly narrow action may allow the attacker to keep operating; an overly broad action may disrupt login organization-wide, destroy evidence, or lock responders out of administrative access. Containment decisions must therefore be grounded in evidence, blast radius, confidence, and the consequences of each option.

### Learning Outcomes

After this lesson, learners can:

- Explain the objectives and principles of containment in authentication incidents.
- Identify affected principals, credentials, sessions, tokens, factors, workloads, and trust boundaries.
- Select containment actions suited to the compromise type.
- Revoke access across multiple nodes, regions, and dependencies.
- Preserve audit trails and investigative evidence.
- Control the risk of the attacker returning via recovery, OAuth grants, or other credentials.
- Maintain essential services while restricting access.
- Verify containment has taken effect and document conditions to transition to eradication/recovery.

## 2. Containment Objectives and Principles

Containment in authentication systems must achieve these objectives:

1. **Stop active access:** block credentials or sessions currently being abused.
2. **Limit blast radius:** prevent the compromised principal from accessing additional tenants, resources, applications, or workloads.
3. **Break persistence:** remove access paths the attacker can retain after a password change.
4. **Protect trust infrastructure:** safeguard the IdP, signing keys, federation configuration, directory, KMS/HSM, and credential issuance systems.
5. **Preserve evidence:** retain logs, token metadata, event timelines, and configuration states needed for investigation.
6. **Maintain essential operations:** keep critical operations running via controlled fallback options.
7. **Verify effectiveness:** confirm the credential is blocked everywhere required.

### Decision-Making Principles

- Every action must have a clear owner, timestamp, scope, and rationale.
- Prefer reversible actions when risk levels permit.
- For ongoing compromises or high spread risk, emergency actions may be required under pre-approved authority.
- Never delete logs, session records, or evidence simply to clean up the system.
- Never send detailed investigative information over channels the attacker may control.
- Never assume an action in the control plane applies instantaneously across every data plane.
- Every change needs a verification method and rollback criteria.

## 3. Containment's Place in Incident Response

Containment usually sits after initial triage and before eradication/recovery. Phases may repeat as new evidence emerges.

~~~mermaid
flowchart LR
    A["Detect and report"] --> B["Triage and scope"]
    B --> C["Contain active access"]
    C --> D["Preserve and analyze evidence"]
    D --> E["Eradicate persistence and root cause"]
    E --> F["Recover services and identities"]
    F --> G["Monitor for recurrence"]
    G --> H["Lessons learned"]
    G -->|New evidence| B
~~~

In practice, evidence preservation and containment often run in parallel. If an attacker is actively accessing systems, responders should not delay urgent action just to finish all analysis. However, record before/after state and save evidence that could be lost when sessions or workloads are terminated.

Containment does not prove the system is clean. It only proves identified access paths have been restricted per tested measures and scope. Eradication must eliminate persistence and root causes; recovery returns services to a safe operational state.

## 4. Triage: Identifying What Is Compromised

Before choosing actions, build a minimal picture of the incident.

### Questions to Answer

- Which principal is affected: user, administrator, service account, workload, or partner?
- Which credentials may be exposed: password, API key, access token, refresh token, session cookie, passkey, certificate, or private key?
- Could the attacker have added factors, recovery methods, OAuth grants, or new sessions?
- Which applications, tenants, resources, and services were accessed?
- Does the incident involve a single account or signs of IdP/directory compromise?
- When did it start, and when was the latest suspicious activity?
- Is there evidence of token replay, MFA fatigue, phishing, consent abuse, or lateral movement?
- Which nodes/regions might be caching old credential state or public keys?
- Which actions might destroy evidence or impact essential services?

### Scope Classification

| Scope | Example | Initial Containment Direction |
|---|---|---|
| Single user principal | Employee's password/session exposed | Restrict account, revoke related sessions and credentials |
| Single privileged principal | Admin phished or MFA bypassed | Isolate admin privileges, inspect changes and managed principals |
| Single factor/credential | Specific API key or passkey exposed | Revoke that exact credential and check alternative access paths |
| Single application/client | OAuth client abused | Disable client/grant or restrict audience/scope |
| Single workload/service | Service credential exposed | Isolate workload, rotate identity and secrets |
| Identity provider/directory | IdP admin or signing key compromised | Trigger emergency trust-infrastructure procedures |
| Multiple tenants/regions | Shared token or signing key exposed | Coordinated wide containment with per-region verification |

Do not narrow scope solely because the initial alert mentions one user. One compromised principal may have created other credentials or accessed multiple services.

## 5. Containment Decision Matrix

Actions depend on certainty and consequences:

| Scenario | Potentially Appropriate Action | Things to Check |
|---|---|---|
| Weak signal, no compromise evidence yet | Increase monitoring, step-up, temporary restrictions | Could it be a false positive or legitimate behavior? |
| One credential with exposure evidence | Revoke credential, block new usage | Do other credentials or related sessions exist? |
| Ongoing account takeover | Suspend account, revoke sessions/tokens, protect recovery | What access paths does the attacker still hold? |
| Privileged account compromised | Temporarily suspend privileges, protect admin plane | Were roles, keys, or IdP configs modified? |
| Service credential exposed | Revoke/rotate, isolate workload, restrict network | Which downstream services and dependent secrets are affected? |
| Signing key/IdP compromised | Emergency trust rotation, distrust key/issuer per plan | Where are caches, federation partners, and issued tokens still accepted? |
| Scope unclear, high spread risk | Segmentation or blocking high-risk access paths | How to maintain response channels and minimum services? |

A good decision specifies: evidence, confidence, risk, action, scope, owner, duration, and exit criteria. Do not turn every login alert into automated account lockouts without review mechanisms.

## 6. Containment for Compromised User Accounts

When there is evidence of account takeover, the goal is to stop the attacker from continuing to use the principal and its attached access paths.

### Commonly Needed Steps

1. Record the principal reference, timestamp, alert, and suspicious activity.
2. Suspend or place the account into a restricted state per incident policy.
3. Revoke all active sessions, including web/mobile and sessions across regions.
4. Revoke refresh tokens, authorization grants, or application sessions that can keep minting access.
5. Evaluate unexpired self-contained access tokens; use introspection, denylists, session versions, or equivalent blocking mechanisms if supported.
6. Inspect recently added or modified factors/recovery methods; suspend suspicious factors.
7. Protect recovery email/phone and linked channels that may have been compromised.
8. Inspect roles, group memberships, delegated access, and OAuth consents created during the incident window.
9. After verifying the account owner through a secure workflow, reset credentials and re-enroll factors if needed.
10. Monitor subsequent logins and recovery requests to detect attacker re-entry.

### Password Change Is Not Enough

Password resets do not automatically revoke:

- Issued session cookies.
- Refresh tokens and grants.
- Unexpired JWT access tokens.
- Attacker-added passkeys or security keys.
- Copied recovery codes.
- OAuth application consents.
- API keys or credentials created inside the account.
- Downstream application sessions.

Determine the session/token architecture and invoke the proper revocation mechanism for each type. Never declare containment complete solely because the password was changed.

## 7. Containment for Exposed Passwords and Credentials

Passwords can leak through phishing, credential stuffing, malware, logs, databases, or compromised devices.

### Actions

- Mark the credential compromised and require a password change via a trusted channel.
- Block known compromised passwords using a password blocklist if applicable.
- Revoke related sessions and refresh tokens.
- Check for password reuse on other accounts only through authorized security workflows; never attempt to log in to external services.
- Inspect MFA/recovery factors, OAuth grants, and account profile changes.
- Verify password resets are not intercepted by an attacker via recovery email or phone.
- If there are signs of database/verifier exposure, protect the credential store, evaluate hashing parameters, and prepare broad resets per the incident plan.

Never send new passwords or reset links via unverified channels. Help desk staff must never ask users to read out OTPs or recovery codes.

### Widespread Credential Stuffing

If many accounts are targeted with leaked credentials:

- Apply rate limiting, bot mitigation, and risk-based step-up.
- Block patterns by source and velocity, avoiding reliance on a single IP.
- Prioritize protecting privileged accounts and sensitive-access accounts.
- Identify accounts with suspicious login successes following failure bursts.
- Require targeted resets/step-up based on evidence, avoiding ungrounded mass lockouts.
- Monitor success rates from suspicious sources and post-login activity.

## 8. Containment for Stolen Sessions and Tokens

Sessions and bearer tokens are credentials usable by anyone holding them.

### Session Cookies

- Revoke the session ID server-side.
- Invalidate session store entries and related caches.
- Increment session version or authentication epoch if supported.
- Clearing browser cookies is client hygiene; it does not replace server-side revocation.
- Revoke downstream application sessions if they maintain independent sessions.
- Inspect session fixation or XSS that may have exposed the session.

### Refresh Tokens

- Revoke the compromised refresh token family or grant.
- If rotation is enabled, check reuse detection and revoke the family per policy.
- Verify which client/application owns the token.
- Consider revoking consent or authorization grants if the attacker can re-mint tokens.

### JWT Access Tokens

Self-contained JWTs usually cannot be deleted everywhere after issuance. Rotating signing keys does not automatically invalidate old JWTs if resource servers still trust the old public key.

Measures may include:

- Using short access token lifetimes suited to the threat model.
- Checking denylists by token ID or principal/session version when emergency revocation is needed.
- Using introspection or a token status service if architecture supports it.
- Rejecting compromised key IDs/issuers at verifiers and gateways.
- Revoking refresh tokens to prevent new token issuance.
- Isolating resource servers that have not yet received the revocation policy.

Caches and every resource server must be checked. If one region still accepts old tokens, containment is not globally effective.

### Opaque Tokens

For opaque tokens, revoking at the authorization server/introspection store may take effect faster, yet resource server caches may still retain active status. Verify actual TTLs and invalidation.

## 9. Containment for MFA, Passkeys, and Recovery Factors

Attackers may maintain persistence by adding their own factors, stealing seeds, hijacking devices, or abusing help desk recovery.

### TOTP and Push MFA

- Temporarily suspend factors showing signs of compromise.
- Revoke old seeds/credentials and re-enroll via an appropriate proofing process.
- Revoke exposed recovery codes; issue a new set after verification.
- Block anomalous push challenges and investigate MFA fatigue.
- Never reset only the password while the attacker still controls the authenticator.

### Passkeys/WebAuthn

- List credentials registered during the incident window.
- Revoke suspicious credential IDs against the account record and authenticator registry.
- Check device changes, recovery, and passkey sync signals if provided by the ecosystem.
- Require proper proof-of-control before registering a new passkey.
- Do not delete all organization passkeys if only one credential is compromised without broader evidence.

### Recovery Methods

- Verify recovery email/phone is not attacker-controlled.
- Revoke active recovery codes and reset tokens.
- Apply cooldowns or step-up for recovery method changes.
- Review help desk factor-reset requests near the compromise time.
- Notify via verified channels about revoked/changed factors.

Recovery is an alternate authentication path. Failing to contain recovery lets the attacker regain access after responders have revoked sessions.

## 10. Containment for OAuth/OIDC and Federation

Federation can bridge access across multiple apps and organizations. A compromised account may have granted consent to a malicious app or bound an incorrect identity link.

### Checks and Actions

- Revoke authorization grants and refresh tokens of suspicious clients.
- Disable the OAuth client or integration if the client secret/private key is exposed.
- Revoke anomalous consents and inspect granted scopes.
- Inspect redirect URIs, federation metadata, issuer trust, and signing keys.
- Inspect new identity linkings, especially links based on email or mutable attributes.
- Inspect service providers that created downstream sessions from the affected IdP.
- If the IdP is compromised, coordinate with every relying party to block the issuer/key per plan.

### Do Not Confuse Logout with Revocation

Logging out of one app usually ends only the local session. It does not automatically revoke refresh tokens, consents, sessions in other apps, or already-issued tokens. Containment must check each state layer.

## 11. Containment for API Keys, Client Secrets, and Service Credentials

Service credentials often carry broad access and reside in CI/CD, secret managers, containers, functions, or deployment configs.

### Actions

1. Identify key ID, owner, application, environment, scope, and dependencies.
2. Revoke the exposed key/secret or immediately reduce privileges per the incident plan.
3. Issue a new credential via secret manager or workload identity.
4. Roll out replacement to legitimate consumers in a controlled sequence.
5. Verify the old key is rejected across all gateways, regions, and services.
6. Search for copies in source repositories, build logs, artifacts, environment variables, tickets, and telemetry.
7. Audit requests made with that credential during the compromise window.
8. Revoke downstream credentials that the exposed key could have created.

### Avoid Unverified Rotation

Creating a new key does not mean the old key is disabled. Verify revocation state, propagation, caches, legacy consumers, and fallback configs. Never leave the old key active indefinitely merely to avoid updating clients.

For workload identities, isolate the workload or workload pool, revoke certificates/tokens, update trust policies, and redeploy workloads from verified images/configs.

## 12. Containment for Certificates and Signing Keys

Certificates and signing keys establish trust at scale. Compromising an issuer's private key can affect many principals and services.

### Client Certificates/mTLS

- Identify certificate, subject/SAN, issuer, serial, and workload owner.
- Revoke the certificate via CRL/OCSP or the deployed trust mechanism.
- Update trust bundles/deny policies at verifiers.
- Rotate to a new certificate for legitimate workloads.
- Check TLS terminators, gateways, and backends for cached old state.
- Isolate the workload if synchronous revocation is not yet possible.

### Token Signing Keys/JWT Issuers

1. Identify key ID, algorithm, issuer, and potential exposure window.
2. Stop using the compromised private key to sign new tokens.
3. Issue a new key through a protected process and publish the verified public key.
4. Update verifiers to reject the compromised key ID per emergency policy.
5. Revoke or restrict tokens signed with the old key.
6. Check JWKS caches, gateways, mobile/backend verifiers, and federation partners.
7. Investigate access to KMS/HSM, backups, and signing pipelines.

Do not merely remove the key from JWKS and assume all verifiers updated. Verifiers may cache old keys or use stale configurations. Propagation must be measured and confirmed.

### Issuer Compromise Scope

If an issuer or IdP signing key is compromised, all tokens in the relevant window may need to be treated as untrusted. Scope must consider key exposure, audits, token lifetimes, issuer usage, and downstream trust. Coordinate with relying parties before broad changes to avoid causing prolonged outages.

## 13. Containment for Identity Providers and Directories

The IdP is the trust anchor for many applications. Compromise of an IdP admin account, federation config, or signing key can undermine trust broadly.

### Emergency Actions

- Isolate or suspend the compromised privileged admin principal.
- Revoke admin sessions, refresh tokens, and grants.
- Inspect recently changed role assignments, conditional access, MFA policies, and authentication method policies.
- Inspect newly created OAuth apps, service principals, client secrets, and federation trusts.
- Protect break-glass accounts and independent administrative channels.
- Evaluate directory sync, group memberships, and account lifecycle changes.
- If signing keys are affected, execute key containment and coordinate with verifiers.
- Temporarily restrict federation or token issuance to the required scope.

### Maintain Independent Response Channels

Responders must not rely entirely on a potentially compromised IdP to sign in to investigative or recovery tools. Controlled break-glass access is required, with individual identities, strong authentication, approval, monitoring, and periodic testing.

Never use unaudited shared accounts. Never store break-glass secrets in the same location or trust boundary under investigation.

## 14. Containment at Workload and Network Boundaries

If an attacker already used a credential to access a service, revoking credentials at the IdP alone may not stop running processes or open connections.

Measures:

- Isolate workloads from networks or sensitive dependencies per segmentation policy.
- Block egress to anomalous endpoints.
- Restrict service-to-service routes and audiences.
- Revoke workload certificates/tokens and rotate secrets.
- Stop running jobs/workers if there is evidence of takeover.
- Preserve snapshots and memory/disk evidence per forensics procedures when needed.
- Redeploy fresh workloads from verified images/configs.
- Inspect service meshes, sidecars, gateways, and proxies for cached credentials or connection pools.

Network isolation can hinder evidence collection or disrupt business processing. Choose isolation levels based on compromise severity and data preservation requirements.

## 15. Preserving Evidence During Containment

Containment must limit damage without destroying investigative capability.

### Collect Before or Concurrently When Possible

- Authentication/security audit events.
- Login, MFA, session issuance/revocation, and recovery events.
- Necessary token metadata such as issuer, audience, key ID, and pseudonymized token ID; never store raw tokens.
- IdP/admin configuration changes.
- Group, role, consent, and federation changes.
- API key/certificate issuance, rotation, and revocation history.
- Gateway, WAF, DNS, network flow, and workload logs.
- KMS/HSM audits and secret manager accesses.
- Host time synchronization state and clock offset.
- Incident timeline, operator actions, and approval records.

### Preservation

- Record UTC timestamps, sources, collectors, owners, and collection methods.
- Retain originals or immutable copies per evidence policy.
- Control access permissions and log every view/export.
- Use hashes/checksums to verify evidence integrity when appropriate.
- Explicitly note missing, lost, or overwritten data.
- Never take screenshots or exports containing tokens/secrets and place them into ordinary tickets.

If immediate revocation is required to stop an attacker, record credential/session state and before/after timestamps if possible. Never delay urgent containment simply because every log has not yet been gathered.

## 16. Preventing Attacker Re-Entry

After blocking known access paths, search for and eliminate persistence:

- New factors, passkeys, recovery emails/phones, or recovery codes.
- Refresh token families, OAuth consents, and application grants.
- New API keys, client secrets, service accounts, or workload identities.
- Anomalous role/group assignments, privileged accounts, or admin consents.
- New federation trusts, redirect URIs, signing keys, or certificates.
- Downstream sessions and token exchange/delegation grants.
- Scheduled jobs, automation, deployment pipelines, or scripts that can re-mint credentials.
- Email forwarding rules or mailbox sessions if email is a recovery channel.
- Abused help desk tickets or MFA reset workflows.

Do not conclude containment simply because anomalous logins stopped. Determine whether the attacker can still regenerate credentials or intercept recovery notifications.

## 17. Maintaining Services and Avoiding Over-Containment

A containment measure can impact many users and dependent systems. Choose the smallest scope that still blocks the identified risk.

### Options

- Revoke a specific credential instead of disabling the entire principal when other factors remain trustworthy.
- Suspend a privileged role instead of locking the entire account if investigative access must remain.
- Isolate a single workload/tenant/region when boundaries can be proven.
- Increase step-up or temporarily reduce scopes when risk signals do not warrant full revocation.
- Keep read-only mode for business functions while pausing sensitive operations.
- Use controlled break-glass access to maintain administration and recovery.

### When Is Broad Containment Needed?

- Signing key or issuer trust is compromised.
- IdP admin plane is no longer trustworthy.
- Multiple tenants/regions accept forged credentials.
- Attacker can mint new tokens/roles at scale.
- Exposed credential scope cannot be determined and spread risk is very high.

Broad containment requires an incident commander, dependent system owners, a communication plan, and a recovery sequence. Document why broad scope was chosen and criteria for narrowing it.

## 18. Communication During Containment

Incident information must travel through verified channels and strictly on a need-to-know basis.

Internal messages should state:

- Affected systems or principal groups.
- Actions users need to take, if any.
- Which services are currently restricted.
- Official support channels.
- Time of next update.

Never send raw IOCs, credentials, tokens, privileged account names, or sensitive technical details over broad channels. Never reveal exact detection rules or how to evade containment to the attacker.

For affected users, provide clear instructions on changing credentials, verifying factors, and recognizing legitimate notifications. Never ask them to send passwords, OTPs, private keys, or recovery codes to support teams.

## 19. Verifying Containment Has Taken Effect

An API call returning success does not prove every verifier has stopped accepting the old credential.

### Layered Verification

1. **Control plane:** account, key, grant, or certificate state transitioned properly.
2. **Propagation:** all regions, replicas, caches, and downstream systems received the change.
3. **Data plane:** test requests with the revoked credential are rejected at each resource server.
4. **Persistence:** attacker has no remaining factors, recovery paths, consents, or alternate credentials.
5. **Monitoring:** no further successful access from blocked principals/credentials; new alerts are handled.
6. **Service health:** legitimate functionality continues working within the agreed maintenance scope.

### Controlled Testing

- Use revoked test credentials; never reuse real secrets in test logs.
- Test from multiple regions and client paths.
- Check old sessions/tokens, refresh tokens, and grants.
- Check JWKS/caches and certificate trust propagation.
- Verify accounts/factors cannot self-recover via compromised recovery paths.
- Verify alerts fire when requests use old credentials.

Never send compromised credentials to external systems for testing. Use approved testing environments and endpoints.

## 20. Containment Exit Criteria

Transition to eradication/recovery only when sufficient evidence supports the defined scope:

- Abused credentials/sessions are blocked or isolated.
- Suspicious credential re-issuance paths are restricted.
- New permissions and grants created during the incident window are reviewed.
- Affected trust infrastructure has temporary safeguards in place.
- Necessary evidence is preserved with an assigned owner.
- Required nodes/regions/downstream systems confirmed the revocation policy.
- Essential services have a clear operational status.
- Residual risks, assumptions, and containment limits are documented.
- Incident commander or authorized owner approves the next step.

Containment does not require every root cause to be eradicated. That belongs to eradication. However, sufficient controls must be in place so the attacker cannot keep using known access paths while responders address root causes.

## 21. Practice Scenario: Compromised Administrator Account

**Context:** An administrator receives multiple MFA push notifications and eventually approves one they did not initiate. Afterwards, there is a login from an unusual location, a new passkey is registered, and an OAuth application is granted data-read permissions.

### Containment Plan

1. Open an incident, assign an incident commander, and record timestamps.
2. Suspend the privileged principal or temporarily strip admin roles per emergency procedure.
3. Revoke all related sessions, refresh tokens, and grants.
4. Block the new passkey and suspicious factor/recovery changes.
5. Revoke the new OAuth consent/client grant; inspect granted scopes and issued tokens.
6. Inspect IdP admin, role, group, federation, and application changes during the incident window.
7. Verify recovery email/phone and mailbox session are not compromised.
8. Collect audits, sign-in logs, MFA events, token metadata, and admin activity.
9. Check relying parties and downstream apps that created sessions from the IdP.
10. Verify requests using old sessions/tokens are rejected across all regions.
11. After independent proofing, reset password, enroll new factors, and reinstate roles via approval.
12. Monitor logins, consents, and factor changes for re-compromise.

### Why Is Password Change Alone Insufficient?

The attacker may still hold session cookies, refresh tokens, the new passkey, or the OAuth grant. If email is also compromised, the attacker can reset the password again. Containment must address every access-persistence path, not just the initial credential.

## 22. Sample Incident Containment Record

JSON example illustrating an action record. Never place raw credentials or secrets into the record.

~~~json
{
  "incident_id": "IR-2026-0142",
  "action_id": "ACT-003",
  "action_type": "revoke_sessions",
  "scope": {
    "principal_ref": "pseudonymous-7f31",
    "applications": ["admin-portal", "reporting-api"],
    "regions": ["region-a", "region-b"]
  },
  "reason": "suspected_account_takeover",
  "owner": "identity-response",
  "approved_by": "incident-commander",
  "started_at": "2026-11-22T09:15:00Z",
  "completed_at": "2026-11-22T09:17:30Z",
  "verification": {
    "old_session_rejected": true,
    "refresh_token_revoked": true,
    "downstream_confirmed": true
  },
  "status": "contained"
}
~~~

Real records must be stored in an incident system with appropriate access control, retention, and auditing. Values in the example are simulated data.

## 23. Containment Testing

Test in tabletops, labs, or authorized environments with simulated credentials:

| Scenario | Expected Result |
|---|---|
| User account takeover | Account/sessions restricted per policy |
| Password changed yet old sessions remain | Test detects unrevoked sessions |
| Refresh token exposed | Token family/grant revoked per policy |
| Old JWT after signing key rotation | Verifiers reject compromised key/credential per emergency policy |
| One region has not received revocation | Containment not marked globally complete |
| Unfamiliar passkey added | Credential reviewed and revoked after verification |
| Recovery email compromised | Recovery channel isolated and re-verified |
| Anomalous OAuth consent | Grant/client revoked and scope investigated |
| API key exposed | Old key rejected at all gateways/regions |
| Client certificate compromised | Trust/deny policy enforced at all verifiers |
| Workload credential exposed | Workload isolated, new credential issued via trust path |
| IdP admin compromised | Admin plane and trust changes inspected |
| Signing key exposed | Issuer stops signing with old key and verifiers block it |
| Directory lookup unavailable | Does not fail-open or grant roles from unverified data |
| Clock skew across nodes | Revocation/expiry enforced per unified policy |
| Cache retains old credential state | Invalidation/TTL verified |
| Attacker creates alternate factor | Persistence path detected and revoked |
| Evidence collection ongoing | Necessary logs and state preserved intact |
| Workload network isolation | Evidence retained and service impact assessed |
| Break-glass access | Has owner, approval, expiry, and audit |
| Broad containment | Has incident commander, dependency owners, and recovery sequence |
| Old credential reused | Request rejected and detection generates alert |

## 24. Containment Checklist for Authentication Incidents

- [ ] Incident owner/commander assigned and scope documented.
- [ ] Affected principals, credentials, factors, sessions, tokens, and trust boundaries identified.
- [ ] Affected applications, tenants, workloads, regions, and downstream dependencies identified.
- [ ] Evidence and before/after timeline recorded where feasible.
- [ ] Containment chosen based on confidence, risk, and service impact.
- [ ] Compromised principal suspended/restricted per incident policy.
- [ ] Session cookies and server-side sessions revoked across all regions.
- [ ] Refresh tokens, grants, consents, and related downstream sessions revoked.
- [ ] Self-contained access tokens and emergency deny mechanisms evaluated.
- [ ] New passkeys, MFA factors, recovery codes, and recovery channels reviewed.
- [ ] Exposed API keys, client secrets, certificates, or workload identities rotated/revoked.
- [ ] If signing key/IdP compromised, key/issuer containment coordinated across all verifiers.
- [ ] Role/group/federation/client changes reviewed during the incident window.
- [ ] Email, help desk, and potentially compromised recovery paths protected.
- [ ] Workloads/networks isolated when credential led to execution or lateral movement.
- [ ] Audit, KMS/HSM, gateway, IdP, and workload evidence preserved.
- [ ] No raw tokens/passwords/OTPs/private keys written into incident records.
- [ ] Revocation propagation verified across control plane, caches, and data plane.
- [ ] Old credentials verified rejected across all regions/downstream systems.
- [ ] Controlled break-glass and essential services maintained.
- [ ] Persistence, factor replacement, and re-entry monitored.
- [ ] Residual risk, exit criteria, and phase-transition approval documented.

## Key Takeaways

Containment in an authentication incident must block continued access and prevent the attacker from returning through any related credential path. Changing a password or locking one account is insufficient if sessions, refresh tokens, passkeys, recovery methods, OAuth grants, API keys, or workload identities remain valid.

Select scope based on evidence and blast radius; preserve audits/evidence; verify revocation propagation across all nodes, caches, and downstream systems; and maintain independent response channels. Transition to eradication/recovery only when known access paths are restricted, remaining state is documented, and an authorized owner approves.
