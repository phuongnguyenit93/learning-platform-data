# Compromised Admin Account and Access Isolation

## 1. Response Objectives

A compromised Keycloak admin account can impact far more than a single login. Depending on effective permissions, an attacker can modify clients, alter authentication flows, reset credentials, grant privileges to other accounts, create service accounts, or change trusted identity sources. Therefore, simply changing the suspected account's password is only one part of the response.

The objective of this lesson is to establish an approach for isolating access, regaining trustworthy administrative control, assessing scope, and performing verifiable recovery. The content applies to Keycloak as a general identity management platform, independent of application programming languages or frameworks.

After this lesson, learners will be able to:

- Classify admin accounts and affected realm scopes.
- Isolate the administrative path while retaining a trustworthy incident-handling channel.
- Distinguish between blocking new logins, revoking permissions, terminating sessions, and handling already-issued tokens.
- Review persistence changes outside the original account.
- Establish verification criteria before reopening administrative access.

This is an academic runbook that must be adapted to the organization's version, topology, and operational permissions. The described operations must be performed strictly within the scope of systems you manage. Do not apply bulk commands to production based solely on an unclassified indicator.

## 2. Incident Identification and Confidence Levels

Indicators worth investigating:

- Administrative logins from a device, location, or time inconsistent with known activity.
- A new admin account, new service account, or administrative privileges granted out-of-band.
- Unexpected changes to an administrator's MFA, email, or credentials.
- Client redirects, client authentication, identity providers, or flows modified without an approved change.
- Admin events disabled, log retention shortened, or discontinuous history.
- An administrator is no longer able to log in while administrative actions continue to originate under that identity.

An unfamiliar IP or different user-agent alone does not prove an account compromise. Cross-check against VPNs, proxies, work schedules, and legitimate changes. Conversely, the absence of anomalous login alerts does not rule out theft of session tokens or cookies.

Classifying available information:

| Level | Example | Operational Meaning |
| --- | --- | --- |
| Unverified indicator | Login from a new IP | Open investigation, verify evidence, and prepare isolation |
| Credible suspicion | User denies session, undocumented permission changes exist | Prioritize restricting administrative paths and verifying identity |
| Confirmed unauthorized activity | Configuration modified or permissions granted by an invalid session | Isolate, revoke, and review scope immediately |
| Broader loss of trust | Evidence of host, database, or deployment system compromise | Expand response beyond Keycloak accounts |

Clearly record what is known, what is a hypothesis, and what remains unverified. The time an alert is observed is not necessarily the time the compromise began.

## 3. Accurately Determining Permission Scope

### 3.1. Administrators Are Not a Single Permission Type

| Subject Type | Scope Requiring Investigation |
| --- | --- |
| User with `admin` in the master realm | Can administer all realms on the system per Keycloak's permission model |
| Admin from master granted access to only certain realms | The realms and operations actually granted |
| Realm admin of a business realm | That realm and systems affected via the realm's configuration/credentials |
| Delegated admin with restricted scope | The objects and operations allowed by the permission/role |
| Service account with admin permissions | Client credentials, automated workflows, and administered realms |

Keycloak distinguishes between superusers in the master realm and per-realm administrators; permissions can also flow through groups and composite roles. Do not infer scope solely from an account name or whether it can open the Admin Console. [Admin permissions in Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_per_realm_admin_permissions)

An account residing in the master realm does not automatically hold all permissions. Conversely, an account named “automation-reader” can still be dangerous if granted broad permissions beyond what its name implies.

### 3.2. Mapping the Impact Chain

```mermaid
flowchart TD
    A[Compromised admin subject] --> R[Effective permissions and realms]
    R --> U[Users, groups, roles, and credentials]
    R --> C[Clients, service accounts, and secrets]
    R --> F[Flows, MFA, and recovery]
    R --> I[Identity providers and federation]
    R --> K[Keys and trust configuration]
    R --> E[Audit and related operational configuration]
    U --> D[Sessions and data in applications]
    C --> D
    I --> D
    K --> D
```

Investigate both the objects the subject could affect and the changes that actually occurred. Having read access to a secret does not prove the secret was exfiltrated, but if access cannot be ruled out, it must be included in credential-rotation decisions according to the risk scope.

## 4. Initial Priority: Establish a Clean Admin Channel

Do not respond using the same browser or workstation suspected of having cookies or credentials stolen. Use a trusted device and access channel; verify operator identities through an established out-of-band channel.

Before locking accounts or narrowing network access, confirm there is at least one valid recovery administrative path controlled by the response team. This path may be a prepared emergency account, another verified administrator account, or infrastructure access to execute the official recovery procedure.

Principles:

- Incident-handling permissions must be restricted by user, network source, and time.
- Do not share a single admin access token over chat for multiple people to operate with simultaneously.
- Record the actor and purpose of response changes to distinguish them from attacker activity.
- Limit unrelated changes during the investigation to reduce noise.
- Do not create a temporary admin account and leave it standing as permanent access.

If destructive actions or privilege escalation are actively occurring, prioritize stopping ongoing impact. Minimal evidence collection and log preservation can be performed while organizing isolation; do not wait for every report to finish before restricting access.

Coordinating detection, response, and recovery must be prepared in advance as part of risk management, not merely improvised as a sequence of technical steps when an incident occurs. [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final)

## 5. Isolating the Admin Path Outside Keycloak

### 5.1. Blocking the Right Administrative Surface

If independent infrastructure administration is available, restrict the Admin Console and Admin REST API paths exclusively to verified incident-response sources. For incidents involving the master realm, also evaluate the authentication path of the management realm according to the organization's design.

Keycloak's reverse proxy guide recommends exposing `/admin/` internally only and, in the default master realm model, restricting `/realms/master/` from the public internet. When a context path is configured, the actual prefix must be accounted for as well. [Public and administrative paths](https://www.keycloak.org/server/reverseproxy)

Checks for an isolation policy:

| Path | What Must Be Proven |
| --- | --- |
| Dedicated admin hostname | Only authorized sources can reach it |
| Public login hostname | No equivalent Admin API path has been overlooked |
| Direct backend address | Cannot bypass the proxy/ingress |
| Other ingresses/load balancers | Enforce the same isolation policy |
| Context paths and rewrites | Do not create an uncontrolled alternate route |
| Incident-response sources | Retain a valid and monitored administrative path |

Merely hiding the link to the Admin Console or blocking the console page does not stop a token from calling the Admin REST API.

### 5.2. An Admin Hostname Does Not Automatically Enforce Isolation

`hostname-admin` helps define the administrative URL, but does not by itself prevent the Admin REST API from being accessed via the frontend URL. Access restrictions must be enforced at the appropriate proxy/network layer. [Limitations of hostname-admin](https://www.keycloak.org/server/hostname)

This must be verified using real requests from both permitted and blocked sources. Do not treat changing the admin domain as proof of isolation.

### 5.3. Preserving Services According to Risk Scope

Prioritize isolating the administrative path when business flows can be kept safe. However, if the attacker still has a path to issue tokens or make harmful configuration changes, it may be necessary to further restrict a realm, client, or service group.

Document the choice and its impact: who will be required to re-authenticate, which integrations will stop, whether old tokens remain valid at APIs, and what recovery path exists. Do not shut down the entire system simply because it is the easiest action, nor leave all access open before the administrative path is under control.

## 6. Revoking Subjects and Access Mechanisms

### 6.1. Four Distinct Actions

| Action | Objective | Limitation to Remember |
| --- | --- | --- |
| Disable account | Prevent new logins based on user state | Not proof that all tokens/sessions across all services are invalidated |
| Revoke admin permissions | Remove administrative capability via roles/permissions | Must examine groups, composite roles, and other subjects granted privileges |
| Terminate sessions | Cut relevant sessions and continuation capability per design | Must account for online sessions, offline access, and local application sessions |
| Rotate credentials | Eliminate exposed or unauthorized secrets/factors | Does not automatically remove persistent access via another account |

For an account confirmed to be compromised, you can disable it and revoke permissions within the response scope, terminate sessions, and handle credentials once a clean admin channel is available. Preserve identities and data needed for investigation; deleting the user immediately may destroy relationships or complicate evidence correlation.

### 6.2. Checking Effective Permissions

Review:

- Roles assigned directly to the user.
- Roles granted through groups and inherited groups.
- Composite roles containing administrative permissions.
- Delegated administrative permissions on specific users/clients/realms.
- Privileges the attacker recently granted to other users or service accounts.
- Changes in federation or broker sources that restore permissions upon login.

Removing only a direct role while permissions continue to flow through a group fails to achieve the goal. Renaming an account does not change its permissions either.

### 6.3. Online Sessions, Refresh, and Offline Access

Use the session-management capabilities of your exact Keycloak version to terminate relevant sessions, then verify the result. The Admin REST API provides a user logout operation; the API and UI also offer operations for consents/offline access within specific scopes. Verify the realm name, user ID, and internal client ID before invoking them. [User sessions and consents in the Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html)

Do not assume online logout automatically revokes all offline tokens. Offline access is designed with a lifecycle separate from online SSO sessions, so it must be inventoried and handled separately if the affected subject or client has that capability.

Post-revocation verification:

```text
New login with the isolated account -> rejected
Refresh relying on the revoked session -> does not continue granting unexpected access
Offline access in scope -> handled and verified separately
Admin API from blocked sources -> unreachable under the isolation policy
```

Do not test using real stolen tokens in an external tool. When revocation behavior must be verified, use controlled internal testing methods and avoid putting credentials into logs.

### 6.4. Already-Issued Access Tokens

Resource servers performing local JWT verification may continue accepting already-issued tokens until expiration unless an additional state/revocation check exists. Behavior at the Keycloak Admin API and at a business API is not necessarily identical.

For not-before/revocation policies, identify which component actually enforces them. Do not assume an arbitrary JWT library will become aware of a new revocation cutoff just because Keycloak updated its policy. If rapid blocking is required, measures at the gateway/resource server or a designed state-checking mechanism may be necessary.

Until old tokens are proven ineffective, maintain the external isolation layer on the administrative surface. This is why changing a password and immediately reopening the Admin API is a premature conclusion.

## 7. Restoring and Rotating Credentials Trustworthily

### 7.1. Do Not Only Change the Password

Examine the factors the attacker may have controlled:

| Component | What to Review |
| --- | --- |
| Admin password | Was it exposed, reset, or reused elsewhere? |
| OTP/WebAuthn/passkey | Are there new credentials not belonging to the account owner? |
| Recovery codes | Could they have been read, regenerated, or used without authorization? |
| Email/recovery path | Was the address changed or the email account compromised? |
| Federated identity link | Are there unexpected links to other IdPs? |
| Workstation sessions | Could cookies/tokens continue to be stolen after reset? |

Verify the account owner over a trusted channel before re-registering required factors. Do not send new credentials via an email address or workstation still suspected of being controlled.

If the identity source resides in LDAP or another IdP, coordinate remediation at the authoritative source. Resetting a local value in Keycloak does not automatically fix the upstream account or sessions at an external IdP.

### 7.2. Service Accounts and Automation

If a service account is compromised, focus on client credentials, keys, allowed grants, roles, and the pipelines using it. A service account is not protected by forcing a human user to enter OTP in the Browser flow.

If a client secret or private key may have been exposed, rotate it through the appropriate deployment workflow, confirm all instances have loaded the new credentials, and remove the old credentials per policy. During the transition, the client's administrative permissions must be restricted or the client disabled if needed to stop ongoing impact.

Do not merely regenerate a secret while leaving intact a pipeline that could continue exposing the new secret. Inspect secret stores, CI/CD, task runners, and credential read permissions.

### 7.3. Recovery When No Valid Admin Remains

Keycloak provides a bootstrap/recovery procedure to create a temporary admin user or service account. Running the recovery command must follow the conditions of the exact version, database configuration, and node states; it is not a way to create another admin while bypassing operational steps. [Official admin bootstrap and recovery](https://www.keycloak.org/server/bootstrap-admin-recovery)

A controlled sequence should include:

1. Verify infrastructure privileges and ensure the executing host is trustworthy.
2. Preserve relevant data/logs and assess maintenance-window impact.
3. Execute recovery per version documentation, including stopping nodes when using a tool that requires offline operation.
4. Re-establish a secure admin path with necessary permissions and appropriate MFA/policies.
5. Manually delete the temporary account/service account after durable administrative access is restored.
6. Verify no bootstrap credentials or temporary secrets remain in deployment configurations.

Do not directly edit database tables to assign permissions using a snippet unsuitable for the version. This can break consistency, miss related structures, and complicate audit correlation.

## 8. Preserving Evidence and Building a Timeline

### 8.1. Sources to Preserve

| Source | Questions It Can Help Answer |
| --- | --- |
| User events | Which logins, errors, credential changes, and session behaviors were recorded? |
| Admin events | Which resources were created/modified/deleted, and by which subject? |
| Reverse proxy/ingress | Where did requests come from, to which paths, and when? |
| Independent observability systems | Did logging continue after internal auditing was altered? |
| Known-good configs/backups | What differences appeared during the suspected timeframe? |
| CI/CD, secret managers, and infrastructure | Were there accesses or changes outside Keycloak? |
| Applications consuming identities | Were there anomalous sessions, permissions, or business actions? |

Admin events record administrative operations via the Admin Console/REST when auditing is configured. Include representation may add resource contents to events; that data must be protected, and broad collection should not be enabled blindly without evaluating sensitive information. [Auditing admin events](https://www.keycloak.org/docs/latest/server_admin/index.html#_admin_events)

If the attacker had audit-administration permissions, logs inside Keycloak should not be trusted as the sole source of truth. Failing to find an event may mean logging was not enabled, retention expired, or logs were tampered with; it does not prove no changes occurred.

### 8.2. Preservation with Provenance

Collected artifacts need timestamps, timezone, source, collector, and integrity checksums per organizational procedure. Store originals in an access-controlled location; perform analysis on working copies. Backups/exports may contain secrets and personal data and must be protected accordingly.

Do not delete logs or perform overwriting restores before determining what data must be preserved, unless stopping ongoing impact demands emergency action. When emergency action must come first, document the decision and the resulting evidence gap.

### 8.3. A Timeline Must Have Multiple Milestones

```text
T_last_good: last known-good configuration/activity milestone
T_first_suspicious: earliest indicator under investigation
T_first_confirmed: earliest confirmed unauthorized action
T_containment: isolation layer takes effect
T_revocation: critical revocations executed
T_validation: tests proving old paths are blocked
T_recovery: phased reopening of access
```

Do not merge `T_first_suspicious` and `T_first_confirmed` if the evidence carries different confidence levels. Check clock skew across log sources before ordering closely spaced operations.

## 9. Finding Persistence Paths

Once the initial subject is isolated, compare the current configuration against a trusted baseline. Do not look only for accounts created after the alert; an attacker may modify an existing object.

### 9.1. Identities and Permissions

- New users, re-enabled users, or modified credentials.
- Groups attached to admin roles or users added to those groups.
- Expanded composite roles.
- Service accounts granted administrative permissions.
- Restricted admin permissions broadened or assigned to other subjects.
- Impersonation activity and any associated target accounts, if applicable.

### 9.2. Clients and Token Issuance

- Expanded Redirect URIs, Web Origins, or post-logout redirects.
- Modified client authentication or grants.
- Client secrets, client authentication keys, or service account configurations added/changed.
- Modified client scopes, protocol mappers, and role scope mappings.
- Clients used for administrative automation without a clear owner.

An old client with a new secret and broad permissions can provide long-term access without needing the original admin account.

### 9.3. Flows, MFA, and Recovery

- Changed flow bindings or client overrides.
- Downgraded MFA steps, required actions, or authentication conditions.
- Modified reset/recovery procedures.
- Changed SMTP configuration or user email addresses.
- Session/token lifetimes extended beyond the baseline.

Do not check only whether a flow page has the expected name; verify its actual execution content and which clients use which flow.

### 9.4. Identity Sources and Trust Configuration

- New identity providers or modified URLs/keys on existing providers.
- Mappers from an IdP or LDAP granting unintended extra permissions.
- Altered federation configurations, sync modes, or data sources.
- Whether signing/verification key configurations differ from the baseline.
- Modified event listeners, audit configurations, and components capable of exporting data.

Review according to the permissions the attacker could have exercised; do not automatically conclude every component type was altered. Each finding must have a subject/resource/timestamp and evidence level.

## 10. Scoping Secret and Key Replacement

### 10.1. Do Not Equate Admin Compromise with Every Key Being Exposed

A compromised admin account does not automatically prove the realm's private key was exfiltrated. However, the ability to modify key configuration or access to the host/database can alter the trust assessment.

| Evidence/Scope | Response Option to Evaluate |
| --- | --- |
| Only admin session stolen, no secret access observed | Revoke sessions, restore credentials, and review changes/permission scope |
| Client secret may have been read | Put that client into the credential-rotation plan and block old credentials |
| Bind/SMTP/IdP credentials may be exposed | Rotate at the source system and update consumers |
| Key configuration altered without authorization | Restore trust and inspect tokens/assertions generated by the involved key |
| Private key or keystore compromised | Execute compromised-key procedure and coordinate across all verifiers |
| Host/database/CI controlled | Rebuild/recover on a trustworthy platform, not just user resets |

Do not blindly rotate every secret without knowing where each is used and causing uncontrolled outages. Nor should you exclude a secret from scope simply because logs did not record a read operation when observability is incomplete.

### 10.2. Suspected Signing Key Compromise Is a Separate Branch

When a signing key is confirmed or reasonably believed compromised, coordinate key rotation and removal of the untrusted key per Keycloak guidance, along with a plan for JWKS caches and verifiers. Merely adding a new key while still trusting the compromised key does not eliminate acceptance of material forged with the old key.

Conversely, deleting the key immediately can cause valid existing tokens/assertions to be rejected and impact services. Emergency decisions must be recorded along with their scope and verification method. Do not assume every API refreshes JWKS instantaneously when Keycloak changes configuration.

## 11. Restoring Configuration Using a Trusted Baseline

Do not restore an entire snapshot solely because it predates the alert timestamp. Assess whether the snapshot predates the actual intrusion time and which legitimate changes would be lost.

A controlled recovery approach:

1. Preserve a copy of the current state for investigation.
2. Identify the baseline from verified configuration management/backups.
3. Classify differences into legitimate, unauthorized, and unknown.
4. Remove or fix unauthorized objects in dependency order.
5. Rotate affected credentials without reintroducing old secrets from backup.
6. Test in a recovery environment before opening broader access, if conditions permit.
7. Reconcile the post-change state against objectives and response logs.

If trust in the host/runtime has been lost, a clean realm configuration on the same compromised platform is not sufficient. Recover from a trustworthy platform and deployment chain while investigating affected infrastructure privileges.

## 12. Verifying Isolation and Reopening Conditions

### 12.1. Multi-Perspective Checks

| Check | What Must Be Proven |
| --- | --- |
| Sources outside the admin allowlist | Cannot reach the Admin API/Console under the isolation policy |
| Permitted incident-response sources | Clean administrators can still perform necessary operations |
| Original account | Cannot log in or obtain unplanned admin permissions |
| Inherited permissions | No group/composite paths remain that re-grant revoked permissions |
| Related service accounts | Old credentials and permissions are blocked within scope |
| Sessions/refresh/offline access | Do not continue maintaining permissions outside response decisions |
| Client/flow/IdP configuration | Matches the approved baseline |
| Business applications | Do not retain unauthorized sessions/permissions per revocation commitments |
| Independent audit | New administrative actions are recorded and observable |

Use controlled test accounts and tokens to verify mechanisms; do not distribute compromised credentials so “everyone can verify.” An HTTP response from a proxy must be distinguished from an authentication/authorization response from Keycloak to know which layer is blocking access.

### 12.2. Reopening Decision Gate

Proceed with phased reopening only when there is sufficient basis that:

- The entry vector or conditions enabling account takeover have been addressed within known scope.
- Unauthorized subjects and credentials no longer hold continuing permissions.
- Changes capable of maintaining access persistence have been reviewed and remediated.
- Old tokens/sessions have been blocked or remaining limits are clearly defined.
- The new administrative path has MFA, least privilege, and appropriate network restrictions.
- Enhanced monitoring can detect critical behaviors again.

Do not use “no new alerts seen for a few minutes” as the sole evidence. Observation duration and reopening scope must be based on risk, evidence strength, and detection capability.

## 13. Response Record Template

```text
Incident ID:
Coordinator:
Timestamp and timezone:

Affected subject:
Realm and effective permissions:
Confirmed indicators:
Hypotheses under investigation:
Timeframe to review:

Isolation measures:
    object/path/network source
    effective timestamp
    executor
    verification result

Revocation and recovery:
    users, roles, groups, sessions, clients, credentials
    before/after state
    evidence without secrets

Objects altered without authorization:
Secrets/keys in assessment scope:
Impact on services and users:
Evidence limitations:
Reopening conditions:
Remaining actions and owners:
```

The record must distinguish attacker actions from actions taken by the response team. Documenting a decision not to rotate a secret or not to revoke an entire realm is equally important when based on assessed evidence and bounds.

## 14. Illustrative Scenario

An administrator of the `workforce` realm discovers their MFA has been changed. Admin events show a session of that same subject created a client with a service account and granted it an admin role. There is no evidence of host or database compromise yet.

Logical sequence:

1. Use a clean machine and another verified admin, while restricting the administrative path at the ingress.
2. Preserve relevant logs and the state of the new user/client.
3. Disable the compromised account, revoke permissions/sessions, and check offline access within scope.
4. Disable the unauthorized service account subject and handle its credentials/permissions.
5. Review the relevant timeframe for other client, flow, IdP, group, and role changes.
6. Restore the account owner's credentials via a trusted channel, verifying device and recovery email.
7. Verify old permissions no longer work, the new configuration matches the baseline, and the admin path is open only to authorized sources.
8. Reopen partially with monitoring, explicitly recording what has not yet been proven.

If you only change the original user's password, the new service account may still provide an administrative path. If you only delete the new client without checking the admin's sessions and credentials, the attacker may still continue modifying configuration. The scenario demonstrates the need to address the subject, access mechanisms, and left-behind changes together.

## 15. Lab Exercise

In a test realm and test infrastructure, simulate an unauthorized change using a clearly scoped test account; do not use production admin accounts.

Prepare two test admins, one client, and independent logs. Include in the scenario one permission assigned via a group and one service account so learners must verify effective permissions rather than direct roles alone.

Steps:

1. Classify indicators and determine the permission scope of the simulated compromised subject.
2. Tabulate administrative access paths, including frontend URLs and direct backend paths if present.
3. Design isolation that preserves a clean admin channel; test both permitted and blocked sources.
4. Revoke access mechanisms of the test subject within the lab scope.
5. Find inherited permissions and newly created subjects that still have administrative access.
6. Reconcile before/after configuration, sessions, and audit logs.
7. Write reopening conditions along with the limitations of the findings.

The lab is complete when learners prove the unauthorized administrative path is blocked, permissions do not return through another source, and investigative data is preserved with provenance. Results must also state what remains unverified, especially old tokens at resource servers, offline access, and infrastructure trust boundaries.
