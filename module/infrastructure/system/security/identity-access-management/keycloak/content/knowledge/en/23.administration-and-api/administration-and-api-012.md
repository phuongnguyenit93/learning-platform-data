# Emergency Admin Accounts and Recovery Procedures

## 1. Purpose of an Emergency Administrative Path

An authentication flow change, identity provider outage, or MFA device failure can lock administrators out of logging into Keycloak. If every administrative identity depends on the failing system, operations teams can lose even the ability to fix the configuration.

An emergency admin account—commonly called a break-glass account—is part of a continuity plan for maintaining control when normal administrative paths become unusable. It is not a shared account for everyday work.

A complete plan requires:

- An identity or recovery method matched to the incident scope.
- Protected credentials retrievable even when primary dependencies fail.
- Procedures for checking, using, recording, and terminating emergency privileges.
- A recovery mechanism supported by the actual Keycloak version.
- Drills proving the recovery path still works.

Keeping a password in a vault is useless if that account is still forced through the exact IdP that is down.

## 2. Classify the Incident Before Using Broad Privileges

Not every login failure is a system-wide loss of administrative access.

| Situation | Scope to inspect |
| --- | --- |
| One admin loses an MFA factor | Recover that identity via another active admin per policy |
| One realm misconfigures a flow | Realm admin or identity with permissions on that realm |
| Corporate IdP outage | Administrative path independent of that IdP |
| All admins lose roles or cannot log in | Break-glass procedure or out-of-band recovery |
| Keycloak cannot connect to database | Infrastructure recovery; another account will not help |
| Misconfigured TLS, hostname, or proxy | Fix access path and related configuration |
| Suspected admin account compromise | Incident response, revocation, and evidence preservation |

Determine whether you face an availability outage, misconfiguration, or signs of intrusion. If an admin was compromised, restoring login alone is insufficient; investigate what changes the attacker may have made.

Prefer the smallest privilege scope sufficient to resolve the issue. A system-wide emergency account should not be used to handle routine account support requests.

## 3. Emergency Accounts Must Be Independent of Protected Dependencies

For example, operations admins normally sign in via a corporate IdP. A fallback path may use a separately managed local identity with an appropriate independent authentication mechanism.

Examine the entire dependency chain:

```mermaid
flowchart TD
    OP[Incident responder] --> VAULT[Access recovery credentials]
    OP --> NET[Admin network path]
    VAULT --> AUTH[Emergency identity]
    NET --> KC[Keycloak]
    AUTH --> KC
    KC --> DB[Available database and configuration]
```

If the secret vault also requires logging in via the exact failing IdP, a local identity has not yet established true independence. Likewise, if all administrative network access depends on a service that just went down, the account may remain unreachable.

However, independence does not mean removing all protections. Protect credentials, network access, and usage evidence commensurate with risk.

A local user also does not automatically bypass authentication flows. Verify that the actual login path lets that identity authenticate when an IdP or shared step is down.

## 4. Choosing an Emergency Identity Model

### Pre-Provisioned Standby Identity

An identity existing prior to an incident with designed permissions. The advantage is rapid usability; the trade-off is maintaining a standing privileged account that must be continuously protected.

Document owner, scope, authentication mechanism, credential custody, usage alerts, and last test date.

### Temporary Identity Created via Supported Recovery Mechanisms

Some situations require creating or re-granting an administrative identity operationally outside normal login flows. This reduces standing privileges, yet depends on infrastructure access and version-specific procedures.

Do not assume every version supports the same commands, flags, or operational preconditions. Prepare and rehearse the procedure beforehand.

### Machine Identity for Emergency APIs

A service account can serve a defined set of recovery operations via the Admin REST API if designed that way. It carries its own secret/key protection model and does not automatically substitute for a human account logging into the Admin Console.

Do not create a full-privilege service account and scatter its secret across pipelines as a convenient fallback. A leaked machine secret can be abused without interactive human authentication.

You do not necessarily need all three models. Choose based on risk, target recovery time, and actual environmental dependencies.

## 5. `master`, Realm, and Infrastructure Scopes

An account with admin rights in one realm normally cannot modify another realm or restore system-wide configuration.

An account in `master` holds permissions only per its assigned roles and mechanisms. It does not become a system-wide admin merely by residing in `master`; conversely, broad roles there can impact multiple realms.

Distinguish:

| Capability | What is it for? |
| --- | --- |
| Realm admin permissions | Modifying IAM resources in the assigned realm |
| Multi-realm or system-wide Keycloak admin permissions | Performing granted operations across corresponding realms |
| Infrastructure permissions | Stopping services, viewing deployment config, handling database, running proper recovery tools |

A Keycloak account cannot fix every infrastructure failure. Infrastructure operators must also use supported procedures rather than manually editing sensitive database tables to simulate administrative rights.

Plans must name who holds each capability instead of collapsing everything into "contact admin."

## 6. Protecting Credentials and Access Paths

Controls to evaluate include:

- Strong credentials never reused on regular accounts.
- MFA or independent authentication mechanisms meeting policy.
- Backup factor custody when a primary device is lost or unreachable.
- Vault and retrieval procedures functional during expected outage scenarios.
- Access restricted strictly to accountable personnel.
- Alerts on credential retrieval, login, or privilege changes of emergency identities.
- Periodic review of authorized users.

If using hardware keys or factors requiring physical presence, plans must account for location, on-call shifts, and accessibility. If using a secret vault, inspect the vault's own authentication dependencies and recovery paths.

Do not store passwords, keys, recovery codes, and all access instructions in a single location where one failure destroys everything. Separation must fit operational needs without making procedures so complex they miss target recovery times.

Usage rules and logging must be agreed before an incident. Emergency access is never a license to skip auditing or expand scope beyond recovery goals.

## 7. Runbooks Must Be Specific Without Containing Secrets

A runbook might follow this structure:

```yaml
purpose: restore Keycloak administrative access
environment: production
scope: assigned realms and components
owners:
  incidentLead: on-call incident lead role
  executor: authorized operations role
references:
  deploymentVersion: version information source
  recoveryIdentity: registry identifier, no password recorded
  credentialLocation: vault or workflow reference
  trustedAdminEndpoint: verified administrative address
checks:
  - identify failure and scope
  - verify access path and dependencies
  - apply version-appropriate recovery mechanism
  - make minimal changes
  - verify and terminate temporary privileges
```

This is a procedural documentation template, not an executable Keycloak configuration.

Runbooks must also specify mandatory stop conditions: unconfirmed environment, missing required backups, version mismatch with instructions, or suspected unexpected tampering with system state.

Login URLs, realm scopes, and emergency identifiers may be documented in protected records. Actual secrets belong in proper storage channels, never in broadly shared runbooks.

## 8. Procedure for Using a Pre-Provisioned Emergency Account

### Step 1: Record and define the objective

Log the incident, executor, environment, and minimal required changes. Collect relevant failure evidence before editing to preserve investigative capability.

### Step 2: Verify the independent path

Confirm Keycloak and the database are healthy enough for login; verify the trusted endpoint and admin network path. Never enter credentials into a hostname just sent from an unverified source.

### Step 3: Retrieve credentials and log in

Use the rehearsed mechanism. If the local account still gets routed to the broken IdP or an unusable step, do not test arbitrary hints hoping they bypass policy. Switch to the recovery path prepared for that scenario.

### Step 4: Fix only what is broken

For example, restore a known-safe flow or IdP config, re-grant roles to a legitimate identity, or handle an individual account's authentication factor per policy.

Never disable realm-wide MFA to resolve one person losing a device. Never widen login or registration beyond need just to regain temporary access.

### Step 5: Verify normal administrative paths

Use a regular operational identity to confirm the primary path works again. Never treat the emergency account logging in as proof the incident is resolved.

### Step 6: Terminate emergency privileges

End sessions, handle/rotate credentials and temporary privileges, verify audits, and complete post-incident steps.

## 9. When No Administrative Identity Remains Usable

If every administrative identity is unusable, you need your version's official recovery mechanism and operational access outside that login path.

Releases may provide bootstrap tools or temporary admin creation under specific conditions. A command such as `bootstrap-admin` must follow the exact documentation and help output for the deployed version; never copy commands and environment variables from another generation.

Before executing, verify:

1. Distribution and version match the database.
2. Connection config targets the exact system and database.
3. Instance stop requirements or exclusivity constraints per recovery mechanism.
4. Backups and appropriate rollback capability prior to action.
5. Credential delivery without leaking via command lines, logs, or out-of-policy artifacts.
6. How to restart and verify the temporary identity.
7. How to strip privileges or delete the temporary identity upon completion.

In a cluster, if the procedure requires stopping instances, stopping one node is insufficient while other nodes still access the shared database. Coordinate across the full required scope.

Do not assume bootstrap environment variables used at initial installation will reset an existing account when re-run against a database that already has a `master` realm. Behavior depends on mechanism and version.

Never directly edit password hashes, credential JSON, or role tables in the database as an ad-hoc recovery workaround. Such edits bypass invariants, caches, and security checks enforced by supported tools.

## 10. Restoring from Backup Is an Option with a Different Scope

Restoring databases or configurations from backups may be necessary in some incidents, yet it is not equivalent to resetting an admin password.

Before restoring, know:

| Aspect | Question |
| --- | --- |
| Scope | Only one config, one realm, or all shared data? |
| Compatibility | Do Keycloak version and database schema match? |
| Data loss | Which changes since the backup timestamp will be lost? |
| Secrets and keys | What needs restoring or rotating? |
| Integrations | Do clients, issuers, and identity links remain consistent? |
| Tokens and sessions | How are tokens issued before or after backup handled? |

A realm export is not a complete backup of all system state. Nor should you infer that a database restore invalidates all previously issued access tokens: APIs verifying JWTs independently may keep accepting tokens based on trusted keys and lifetimes.

If the incident involves intrusion, restoring a snapshot does not replace hunting for persistence, rotating compromised credentials, and evaluating tokens or permissions created by the attacker.

Never switch server versions or roll back schemas arbitrarily. Recovery plans must be tested against real upgrade paths and backups.

## 11. Post-Recovery Verification

Verify both administrative permissions and user behavior:

- Regular operational identities can log in.
- Target realms and permissions are granted at exact scope.
- Restored configurations match desired state.
- Relevant user login, MFA, or IdP flows operate per policy.
- Critical clients receive tokens with proper issuer, audience, and lifetimes.
- APIs continue rejecting out-of-scope tokens and actions.
- No temporary openings—such as broad redirect URIs, extra roles, or weak flows—were left behind.
- Nodes run consistent configurations and data as designed.

If keys, secrets, roles, or session policies changed, test behavior of both new artifacts and pre-existing tokens or caches per incident goals.

Never test deleting a realm or real accounts to prove permissions. Use non-destructive checks and appropriate test data.

## 12. Post-Use Revocation and Readiness for Next Time

Cleanup depends on the model:

| Model | Post-use action |
| --- | --- |
| Standing standby account | End sessions, handle/rotate credentials per policy, re-verify readiness |
| Temporary identity | Revoke roles, delete or disable per procedure, confirm no unexpected access paths remain |
| Emergency service account | Handle secrets/keys, permissions, and tokens per designed lifecycle |

Do not disable your only standby account and assume the system still has an active emergency path. If policy picks a standing model, keep it protected and usable; if policy picks a temporary model, prove recreation remains viable.

Rotating passwords or secrets does not guarantee all issued tokens immediately become invalid everywhere. Use revocation mechanisms and test against token-accepting endpoints.

Audit any accounts, clients, or roles created during the incident. Never let a temporary identity remain a permanent admin simply because everyone regained login access afterward.

## 13. Auditing, Alerting, and Evidence Preservation

Record at minimum:

```text
Incident ID and timestamps
Initiator and executor
Recovery path used
Identities and permission scopes
Modified resources and configurations
Verification outcomes
How credentials or temporary rights were handled
Remaining follow-up items
```

Never record passwords, secrets, recovery codes, or tokens in incident records. If before/after representations must be stored, protect them and strip sensitive data per investigative needs.

Alerts can monitor credential retrieval, successful or failed logins of emergency identities, role changes, and temporary admin creation. Alerting systems also need resilient delivery paths when primary services fail.

Admin Events, access logs, infrastructure logs, and secret store audits complement one another. Do not assume a single source records every recovery step.

If a service account executes actions on behalf of an operator, preserve both the machine identity and requesting actor in the trail. Do not end up seeing every change coming from one client without context of who used it.

## 14. Rehearse to Uncover Hidden Dependencies

A safe drill can verify access details, credential retrieval, login, reading an allowed configuration, and ending the session within a predefined scope.

Scenarios to rehearse in an appropriate environment:

| Scenario | What to prove |
|---|---|
| Corporate IdP unavailable | Emergency path is genuinely independent |
| An admin's MFA device lost | Scoped recovery procedure exists |
| Realm flow misconfigured | Recoverable with proper permissions or mechanism |
| No admins can log in | Out-of-band recovery mechanism tested |
| Node or session store failure | Not misdiagnosed as wrong password or corrupting cluster state |
| Primary secret store unreachable | Retrieval path works under fallback design |
| Temporary identity created | Cleanly stripped of rights and verified post-use |
| Tokens persist after revocation | Actual effective timing and mechanisms understood |

Measure time until administrative control is restored and time until normal paths recover. Compare against organizational recovery objectives, then fix unworkable steps.

After Keycloak upgrades, IdP changes, authentication flow edits, vault changes, or network changes, update and re-drill affected parts. A runbook accurate last year may break after architectural shifts.

## 15. Example: Misconfigured Administrative IdP

Suppose a change causes an upstream IdP to reject all logins from the operations team.

A controlled response:

1. Confirm Keycloak and the database remain healthy and the failure centers on the IdP path.
2. Record recent changes and data requiring restoration.
3. Use the emergency admin path already tested as independent of that IdP.
4. Restore the exact required IdP or flow configuration.
5. Log in with a regular operational identity and verify permissions.
6. Verify impacted application flows.
7. End the emergency session; handle credentials and temporary rights.
8. Save evidence, root cause, and preventive improvements.

If step 3 fails because local accounts are also forced through that IdP, that is a gap in the contingency plan. Switch to a supported recovery mechanism rather than loosening policies ad hoc.

A reliable emergency admin path must be sufficiently independent, accurately scoped, and paired with a clear teardown process. Recoverability is proven only when operations teams can use it in realistic failure scenarios and return the system to normal governance without leaving behind temporary privileges or weakened controls.