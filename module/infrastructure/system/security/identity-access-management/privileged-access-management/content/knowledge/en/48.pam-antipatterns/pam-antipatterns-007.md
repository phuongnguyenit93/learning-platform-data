# Not rotating credentials

## 1. Anti-pattern: credentials issued once and used forever

In Privileged Access Management (PAM), **credential rotation** is the process of replacing a credential with a new one, transitioning consumers to the new value, and terminating usability of the old value via the target system's authentication mechanism. Credentials may include admin account passwords, service account passwords, API keys, SSH private keys, infrastructure access keys, or other authentication secrets.

The "not rotating credentials" anti-pattern occurs when an organization treats generating a strong password and putting it in a vault as the finish line. The credential remains valid across years, staff changes, numerous admin sessions, and application updates. No one knows accurately how many people or systems still hold copies of it.

An admin account with a long random password that lives indefinitely still creates substantial risk. Unpredictability resists password guessing; it does not make an already leaked copy vanish. While the old value remains accepted by the target system, anyone holding that copy can keep authenticating within that account's permissions.

In the PAM module, rotation must tie into privilege inventories, least privilege, just-in-time access, vault management, session monitoring, and audit evidence. Changing a secret string without knowing who uses it, what permissions it carries, and whether the old credential actually stopped working does not form a complete privileged access control process.

### Lesson objectives

After this lesson, learners can:

- Spot long-lived privileged credentials and signs of nominal-only rotation.
- Distinguish credential replacement, credential expiration, privilege revocation, and session termination.
- Plan rotation considering dependencies and service availability.
- Design evidence showing the new credential works, the old credential is rejected, and valid consumers transitioned.
- Handle exceptions, rotation failures, and suspected credential exposures via an owner-backed process.

## 2. Why do long-lived credentials become cumulative risk?

### 2.1. Each usage can create another copy

A privileged credential may have passed through terminals, environment variables, config files, admin workstations, deployment pipelines, remote support tools, or backups. Even if the current vault is well controlled, copies predating vault onboarding can still exist.

Common sequence of events:

1. Operations creates a high-privilege account to address an urgent need.
2. The credential is sent to several people and embedded into some automated jobs.
3. Later, the team moves the credential into a vault while keeping the same value on the target system.
4. Staff turn over, new jobs appear, old documents remain.
5. The organization believes the credential is safe because "it's in the vault now."

Step 3 controls future retrievals through the vault, yet does not invalidate copies distributed beforehand. If the organization has not changed the credential on the target system, moving its storage location does not close access paths from those prior copies.

### 2.2. High privilege magnifies the impact of a single leak

A credential for a report-reading account and a credential for a system-admin account may look like identical character strings, yet the impact of exposure differs vastly. A high-privilege credential can permit altering configurations, creating new accounts, extracting sensitive data, or obstructing activity logging.

Rotation does not replace least privilege. However, if a high-privilege credential goes unrotated for a long time, any past exposure can keep providing a path in today.

Risk can be expressed through a qualitative model:

> Risk increases when a credential stays usable for a long time, has many copies, has many access paths, and carries broad privileges.

This is a model for prioritization, not a quantitative formula for probability or financial loss.

### 2.3. Revoking vault read rights does not revoke already known values

When an employee leaves a team, an administrator can remove their access to the vault. If that person previously saw or retrieved the credential, deleting vault read permissions only prevents future retrievals through the vault.

Separate two questions:

- Is that person still permitted to retrieve secrets from the vault?
- Is the secret value that person already knows still accepted by the target system?

A change to the first question does not guarantee a "no" to the second. For credentials previously disclosed to humans, policies must consider rotation or invalidation after events such as returning a shared account, staff changes, or suspected unauthorized access.

### 2.4. No rotation often means no dependency map

Many teams avoid rotating out of fear of breaking services. This fear usually reflects a real underlying issue: they do not fully know which systems still use the credential.

The longer rotation is delayed, the more dependencies grow and the less well understood they become. When an incident eventually forces rotation, the team must replace a critical credential under high pressure and incomplete information.

A sound PAM program uses rotation to regularly verify dependency management capability. If a credential can only be changed when every application shuts down, the organization lacks an essential operational capability.

## 3. How does rotation differ from related operations?

| Operation | What actually changes | What must not be assumed automatically |
|---|---|---|
| Onboarding credential to vault | Storage location and secret access control | Old copies have lost validity |
| Rotation | New credential is established; old credential is retired per process | All open sessions are disconnected |
| Expiration | Credential is no longer accepted after expiry condition | A replacement exists and applications received it |
| Privilege revocation | Rights of an identity or role are reduced or removed | Old secret was replaced |
| Account disabling | Account is blocked per target system capability | Independent tokens or sessions were fully revoked |
| Session termination | An active usage session is ended | The credential used to open it lost validity |
| Shortening token lifetime | Lifetime of newly issued tokens is limited | Previously issued tokens change lifetime automatically |
| Updating config file | Consumer is supplied a different value | Target system accepted the new value |

A common pitfall: PAM changes an admin password after checkout ends, yet a previously opened session remains alive. The target system may verify passwords at login and then maintain sessions via another mechanism. To know whether old sessions remain valid, check actual platform behavior and execute appropriate session-management controls.

Likewise, changing an account's password does not necessarily revoke an API token issued for that account. Tokens, session cookies, certificates, and passwords can have distinct lifecycles.

**Operational takeaway:** identify the exact object requiring invalidation. "Rotated" alone does not suffice to claim "all old access paths are closed."

## 4. Common symptoms of the anti-pattern

### 4.1. Password stays unchanged across multiple checkouts

Multiple people check out a shared admin account from the vault. Checkouts log who retrieved it and when, yet after check-in the password does not change.

Anyone who received the password can reuse it outside the checkout flow if the target system still allows direct login. In that case, vault audits only reflect secret retrievals, not every actual usage.

Appropriate measures depend on the platform: rotate after use for disclosed credentials, proxy sessions to minimize secret exposure, restrict direct login paths, and govern target permissions. Never assume one single control solves everything.

### 4.2. Vault reports "rotated successfully" while only updating its record

A job generates a new value and saves it in the vault, yet changing the password on the target system fails. The dashboard shows a new version while the server still uses the old one.

This is fake rotation from a control perspective. Distinguish at least three states:

- A new credential candidate was generated.
- The target system accepted the new credential.
- Valid consumers can use the new credential and the old value is rejected.

Simply incrementing a version in the vault does not prove the latter two states.

### 4.3. "Nobody knows who uses it so leave it alone"

A privileged service account is shared by several jobs. Whenever rotation is proposed, stakeholders worry their jobs will break. With no overall owner, exceptions get extended indefinitely.

Remediation starts with inventorying consumers, separating identities, and establishing ownership. Never blindly rotate a shared account with unknown dependencies and treat ensuing outages as the default discovery method.

### 4.4. Restoring backups accidentally restores old credentials

After restoring an application or environment from backup, old configurations return. If the old credential is still accepted as a "fallback," the application may keep running and hide the config drift.

Recovery procedures must check current credential versions, refresh secrets via approved mechanisms, and verify old credentials are not unintentionally reactivated. Backups themselves need protection since they may contain historical secrets, even after those secrets lose validity.

### 4.5. Rotation fails silently without alerts

A scheduled rotation job fails for weeks. The job writes error logs somewhere nobody reads, while reporting only counts configured schedules.

What must be measured is execution outcomes and the age of currently active credentials. Having a rotation schedule configured does not prove rotation actually happened.

## 5. Choosing the right mechanism for each credential type

Do not apply the exact same secret-replacement flow to every kind of authentication material.

| Credential type | Lifecycle management direction | Specific points to check |
|---|---|---|
| Checked-out admin password | Can rotate after use or per events and risk policies | Direct login, lingering sessions, value disclosure |
| Service account password | Coordinated rotation with consumers and dependencies | Connection pools, scheduled jobs, caches, fallback configs |
| Static API key | Create replacement key, deploy, then revoke old key if platform supports | Every environment and app still using the old key |
| SSH key pair | Distribute new public key, verify, then remove old public key from trust stores | Trust lists on every target, old private keys, SSH sessions |
| Short-lived dynamic credential | Issued on demand, bounded TTL, and lease management | Issuance rights, renewals, revocation, issuer's own credentials |
| Authentication certificates | Manage renewal, re-keying, and trust per design | Cert expiry, private keys, revocation mechanisms, and caches |
| Emergency credentials | Rotate after use or suspected exposure, plus recovery verification | Independence of recovery path and re-sealing |

### 5.1. SSH keys: renaming the label is not rotating the key

Renaming a private key file or editing a public key comment does not alter key material. Rotating a key requires generating a new key pair, deploying the new public key to the proper trust locations, testing, and then removing trust for the old key.

If the old public key remains accepted on a missed server, the old private key can still unlock that server. Deleting a private key from an admin workstation does not revoke a copy held by someone else.

### 5.2. Dynamic credentials reduce the need to distribute long-lived secrets

Where systems support short-lived credentials, consumers can obtain a distinct credential with a limited lifetime. When the lease expires or is revoked per platform mechanics, that credential can no longer establish new authentications.

This approach reduces sharing a static secret, yet still requires governing:

- The identity used to request credentials.
- Permissions of the issuer.
- TTL, renewals, and revocation conditions.
- Behavior of already established sessions or connections.
- Root credentials the issuer uses to mint other credentials, if any.

Do not swap a long-lived service password for an equally long-lived vault token and consider the problem completely solved.

### 5.3. Do not equate all passwords with shared privileged credentials

This lesson focuses on managing privileged credentials—especially machine secrets, shared credentials, and disclosed credentials. Do not extrapolate this into forcing users to frequently rotate every personal password regardless of context.

Policies must consider identity type, authentication method, exposure likelihood, privilege level, and incident detection capabilities. When evidence or reasonable suspicion of credential exposure exists, follow incident response processes rather than waiting for the scheduled cycle.

## 6. Designing risk- and event-driven rotation policies

### 6.1. No single cadence fits every system

Rotation cadences should be set based on usage traits and technical capabilities. A scoped read-only credential for an isolated workload differs from an infrastructure admin password previously shared with multiple vendors.

Factors to consider include:

- Privilege level and scope of reachable resources.
- Whether credentials are visible to humans or used solely by proxies.
- Number of consumers, distribution breadth, and usage frequency.
- Automation, testing, and revocation capabilities on the target system.
- Ability to detect stolen or misused credentials.
- Operational requirements and constraints approved by the organization.
- Triggering events such as checkouts, personnel changes, contract endings, or exposure discoveries.

Avoid picking one arbitrary number and treating every deviation from it as identical risk. Also avoid invoking "risk-based policy" to keep a privileged credential forever without an owner and compensating controls.

### 6.2. Scheduled rotation and event-driven rotation complement each other

Scheduled rotation establishes predictable operational cadence. Event-driven rotation handles situations that raise the chance a credential became known or used unexpectedly.

Examples of events policies should evaluate:

- End of a session using a disclosed privileged credential.
- Someone who knew the secret leaving the team or ending support duties.
- Credential appearing in logs, repositories, or unauthorized sharing tools.
- Admin workstation or workload holding the credential compromised.
- Authentication signs from anomalous sources.
- Major changes in consumer set or account privileges.

When intrusion is suspected, rotation is only one part of response. Consider blocking access paths, revoking tokens, terminating sessions, checking persistence, and protecting the identity or system performing rotation. If an adversary still controls a consumer, they may steal the new credential too.

### 6.3. Example policy profile

The example below is an illustrative data model, not configuration for a specific product:

```yaml
credentialPolicy:
  credentialId: cred-reporting-writer
  identity: svc-reporting-writer
  ownerTeam: reporting-platform
  target: reporting-database
  privilegeScope: reporting-schema-write
  trigger:
    scheduled: policy-defined
    onSuspectedExposure: immediate-response
    onConsumerRetirement: review-and-revoke
  delivery: authenticated-secret-reference
  overlap:
    allowed: true
    maxWindow: approved-change-window
  verification:
    newAuthentication: required
    consumerHealth: required
    oldAuthenticationDenied: required
  failureOwner: platform-oncall
  exception:
    requiresExpiry: true
    requiresCompensatingControls: true
```

This profile is useful because it binds the credential to an owner, target resource, consumers, and verification gates. With only a field like `rotationEnabled: true`, it is hard to know what happens when rotation fails.

## 7. Controlled rotation workflow

Successful rotation must satisfy three independent conditions:

1. The new credential actually works within the proper scope.
2. Legitimate consumers continue performing necessary work.
3. The old credential loses validity per policy, with appropriate evidence.

### 7.1. Step 1 — Inventory and confirm ownership

Before replacing a credential, know:

- Which account or identity uses the credential.
- Which system decides whether the credential is valid.
- Which consumers use it, including rarely run jobs and standby systems.
- Who owns the service and who owns the credential.
- How secrets are distributed and refreshed.
- How to verify the old credential is rejected.
- How to recover the service if cutover fails.

Never put secret values into inventory sheets. Use identifiers, version IDs, or secret references to link evidence.

### 7.2. Step 2 — Choose a transition strategy

Two common models:

**Single-valid-credential model.** Some systems only permit one active password per account. Changing it on the target can cause errors for consumers that haven't picked up the new value. Coordinate change windows, reload capabilities, job schedules, and recovery options carefully.

**Dual-valid-credential overlap model.** If the system supports multiple keys or credentials, create the new one, deploy, verify, and then revoke the old one. This allows less disruptive transitions, yet requires clear deadlines for the overlap period.

Never assume an account supports two concurrent passwords or a product supports dual keys. Verify this capability on the actual target system.

### 7.3. Step 3 — Generate and set the new credential

The process must use secret-generation sources suited to the credential type, transmit over protected channels, and avoid logging values. The identity performing rotation should hold only permissions needed for managed accounts.

Handle cases where the target change succeeded yet the response was lost. A timeout does not prove the change didn't happen. Blind retries can mint multiple versions or desynchronize the vault from the target.

Orchestrators should have operation IDs, per-step state tracking, and reconciliation capabilities. For non-idempotent operations, inspect actual state before retrying.

### 7.4. Step 4 — Distribute or refresh consumers

Consumers may pull new secrets via vault references, reload mechanisms, or next connection initialization. Understand when applications read secrets.

An application reading a config file once at startup will not automatically pick up a new value just because the file changed. A connection pool holding active connections may not perform a new authentication to test the credential.

Include easily overlooked consumers in testing:

- Scheduled jobs running only end-of-day or end-of-month.
- Workers receiving low task volume.
- Standby nodes not serving live traffic yet.
- Deployment pipelines and rollback tools.
- Backup, monitoring, and admin tasks.
- Recovery environments relying on pre-saved configs.

### 7.5. Step 5 — Verify via a fresh authentication

Testing must prove the new credential establishes a fresh authentication with required permissions. An old connection still returning data does not prove the application transitioned credentials.

A canary can execute a safe business operation, open a fresh connection, and record results via an operation ID. There is no need to print credentials to prove which version was used; version references and target auth logs can supply proper evidence.

Verification checks should stay narrow enough to avoid unintended business modifications. For example, if testing read rights, do not run a command altering production data just to prove connectivity works.

### 7.6. Step 6 — Revoke the old credential and close the overlap window

Once valid consumers have switched, revoke the old credential per target mechanics. For API keys, that may be disabling the old key; for SSH, removing the old public key from trust stores; for single passwords, the prior value must be denied on new logins.

If using two keys, never mark "consumers switched" as completed while the old key remains valid indefinitely.

Verify across the full scope. An old key revoked in primary environments yet still valid in standby environments means rotation is only partially done.

### 7.7. Step 7 — Record results and monitor post-cutover

Evidence should record who or which component ran the change, credential ID, target, transitioned versions, timestamps, and gate outcomes. Never log secret values.

Post-change monitoring must span key consumer execution cadences. Zero errors in the first few minutes does not prove an end-of-day job works. For rarely executed jobs, a specially designed check may be needed rather than leaving old credentials valid indefinitely to wait.

## 8. State model to avoid "half-baked success"

The diagram below illustrates rotation supporting an overlap window; this is a conceptual model and does not apply verbatim to single-password systems:

```mermaid
flowchart TD
    A[Credential and consumers inventoried] --> B[Generate and set new credential]
    B --> C[New authentication with new credential]
    C --> D[Transition consumers and health check]
    D --> E[Revoke old credential]
    E --> F[Confirm old credential denied]
    F --> G[Close rotation and store evidence]
    B -->|Error or unknown state| H[Reconcile and assign owner]
    C -->|Failed| H
    D -->|Failed| H
    E -->|Failed| H
    F -->|Failed| H
```

States must be named after what has actually been proved. For instance, `NEW_SECRET_STORED` can be a valid intermediate state, yet should never be displayed as `ROTATION_COMPLETED`.

An operational log entry could look like:

```text
operation_id: rot-lab-0042
credential_id: cred-reporting-writer
old_version: version-A
new_version: version-B
target_update: PASS
new_authentication: PASS
consumer_transition: PASS
old_credential_revocation: PASS
old_authentication_denied: PASS
status: COMPLETED
```

`version-A` and `version-B` here are illustrative labels. Version labels assigned by a secrets manager or orchestrator must carry clear meaning; never derive versions by logging a substring of the secret value.

## 9. Real-world scenario: service account shared for too long

### 9.1. Context

A reporting platform has a service account `svc-reporting-writer`. The credential was created long ago, holds write rights on the reporting database, and is used by three components:

- Online request-handling API.
- Data aggregation worker.
- Nightly report-export job.

The team moved the credential into a vault, yet apps still read a copy inside deployment configs. The password remained unrotated because "all three systems are running fine."

After a worker host is compromised, the credential may have been stolen. Isolating that single host leaves credential copies usable from elsewhere within remaining network and permission boundaries.

### 9.2. Gap analysis

There are four distinct problems:

1. Long-lived credential lacking lifecycle evidence.
2. One identity shared across consumers with differing needs.
3. Secret source in the vault and app config copies can drift.
4. No transition workflow or verification that old credentials get rejected.

Changing the password once solves only the immediate emergency. Afterward, architecture and processes must still improve to prevent recurrence.

### 9.3. Remediation

During response, operations coordinates isolating the compromised host and securing the delivery path for the new credential. They review related sessions, tokens, and rights rather than focusing solely on one password.

The app team confirms all three consumers and owners. Rotation executes via a trusted admin path. API and worker refresh secrets; the nightly job is verified via a controlled auth run inside the change window. The old credential is denied on new connections.

Once stable, the team separates identities per consumer and narrows permissions. They implement controlled secret retrieval, monitor authentication errors, test rotations, and set up time-bound exception workflows.

If the target system supports only one password, the team must use a cutover strategy matching that limit. You cannot write a plan to "keep both passwords active for a few hours" when the platform lacks support.

### 9.4. Evidence to retain

Incident and change records should show:

- Suspected exposure window and affected credential scope.
- Confirmed consumers and accountable owners.
- New version applied on the target.
- Fresh authentication results for each key consumer.
- Denial results for the old credential.
- Handling of sessions or tokens with separate lifecycles.
- Incident closure time and follow-up improvements.

Never store old or new passwords inside tickets for "complete evidence."

## 10. Handling errors without reopening dangerous access paths

### 10.1. New credential works yet one consumer fails

If the target accepted the new credential while one application fails auth, check how the app fetches secrets, cached versions, reload timing, and actual connection targets.

Do not immediately conclude the new credential is broken. Some consumers may use stale values or point to another target environment. Verify via credential IDs, version references, and appropriate auth logs.

For routine rotation with an approved overlap window, transition can pause or use designed recovery paths within allowed limits. Keep an owner and deadline on unfinished items.

### 10.2. Unclear whether vault and target are synchronized

Pausing retries can prevent further state confusion. Inspect target outcomes via protected admin channels, cross-check operation IDs, and reconcile using tool capabilities.

Never try passwords sequentially on production accounts to guess state without considering account lockout risks, alert storms, or consumer disruptions.

### 10.3. Old credential suspected compromised

If the old value leaked or is suspected leaked, "rolling back" to that same value restores the very access path you need closed. Recovery plans should favor another clean credential, an approved backup identity, or a controlled break-glass workflow.

New credentials can also leak if pushed to uncleaned hosts. Therefore, isolation order, compromise cleanup, and secret distribution must be coordinated within the incident plan.

### 10.4. Target system lacks automated rotation support

Lack of an API does not make risk disappear. Approved manual procedures, maintenance windows, and post-change auth checks may be required.

Exceptions should state owner, technical reason, expiration date, compensating controls, and plans to remove the limitation. Compensating controls can include restricting access sources, cutting privileges, session proxying, and tighter monitoring. They reduce part of the risk; they do not prove the old credential is harmless.

An auto-renewing exception without re-evaluation usually turns into formalizing the anti-pattern.

## 11. Lab exercise in a simulated environment

The exercise aims to observe the difference between "secret updated," "consumers switched," and "old credential revoked." Use dummy identities and values in an isolated lab; never put production credentials into labs.

### 11.1. Model setup

Create an authentication model supporting two concurrently valid test credentials and three simulated consumers. Call those values `LAB_VALUE_A` and `LAB_VALUE_B`; these are placeholders only.

Initial state table:

| Component | Active credential | Status |
|---|---|---|
| Consumer API | A | Running |
| Consumer worker | A | Running |
| Consumer scheduled job | A | Not yet run |
| Authentication system | Accepts A | Normal |

If your lab tool only supports one password, adapt the exercise to a single-credential cutover model; do not try simulating overlap with a capability the target lacks.

### 11.2. Experiment 1 — Update only the vault record

Update the lab secret source to B while keeping the auth side accepting only A. Attempt to open a fresh session with a consumer that fetched B.

Expected outcome: authentication fails because the verifier deciding valid credentials has not changed. This demonstrates storing a new value does not equal successful rotation.

### 11.3. Experiment 2 — Missing an infrequently run consumer

Make the target accept B, switch the API and worker to B, yet keep the scheduled job on A. If the model supports overlap, both A and B remain accepted during transition.

After revoking A, run the scheduled job. The job failing proves testing two frequently active consumers did not cover the third consumer.

Fix by updating the job's secret source, opening a fresh authentication, and re-testing. Do not re-enable A indefinitely to hide the unmigrated job.

### 11.4. Experiment 3 — Test old credential post-revocation

Perform a fresh authentication using A via controlled testing. Expect denial. Then authenticate using B and verify allowed operations still succeed.

Record results without printing A or B into logs. In the lab, use credential labels and operation IDs.

### 11.5. Experiment 4 — Distinguish old sessions from fresh logins

If the lab platform maintains sessions independently of passwords, open a session using A before revoking it. After revoking A, compare:

- A fresh login using A.
- An operation through the previously opened session.

Session behavior depends on the platform. Record what is observed rather than assuming password rotation always drops sessions. From there, determine whether separate revocation or session-termination actions are required.

### 11.6. Lab completion criteria

The exercise meets its goal when able to demonstrate:

- Consumers receiving B authenticate freshly and succeed.
- All consumers in the model migrated per design.
- A is rejected on fresh authentications post-revocation.
- Old session behavior was observed and explained.
- Reports contain only identifiers, states, and timestamps—no secrets.
- A failed transition is caught and remediated without hiding behind a "success" status.

## 12. Measuring rotation effectiveness

Measurements must reflect active credentials and target states, not just PAM tool configuration.

| Metric | Question answered | Reading caveats |
|---|---|---|
| Active credential age | How long has this credential been valid? | Metadata edits are not rotations |
| Percentage of managed credentials with owners | Who owns the lifecycle? | Owners must actually be able to coordinate |
| Gate-complete rotation rate | How many transitions passed criteria? | Separate target, consumer, and revocation failures |
| Policy-overdue credentials | Which credentials need handling? | Distinguish approved exceptions from violations |
| Revocation time on suspected leak | How long to close old credentials? | Define start triggers and closure evidence |
| Actual overlap window | How long do old and new stay valid together? | Watch for stretched transition windows |
| Consumers still on old versions | Are there unmigrated dependencies? | May need proactive checks for rare jobs |
| Auth errors post-rotation | Were services impacted? | Correlate changes and identify root cause |

An illustrative completion rate can be computed as:

> Number of rotation operations passing all mandatory gates / Total number of rotation operations due for evaluation in the period.

Clearly publish the denominator and how in-progress operations, exceptions, and skipped jobs are treated. Never inflate rates by deleting failed operations from reports.

Do not claim "the old credential is no longer used" merely because no logs appear in a single source. Log sources may be missing, data may be incomplete, or a consumer's schedule hasn't fired yet. Negative evidence must be interpreted alongside observation coverage.

## 13. Fixes that look right yet leave the anti-pattern intact

### "Password is very long so rotation isn't needed"

Unpredictable passwords reduce guessing risks. If the value was already extracted from a consumer, length stops no one holding a copy from using it.

### "Changed in vault so target definitely changed"

The vault might be storage-only or have a broken connector. Verify on the target system and with a fresh authentication.

### "Application still runs so it got the new credential"

The application may be riding old connections or sessions. Test behavior when creating fresh connections and when infrequent tasks launch.

### "Keep old keys forever as safe fallback"

Keeping old credentials valid indefinitely defeats revocation goals. Recovery plans need separate conditions, lifetimes, and controls; suspected leaked credentials should not be default fallback points.

### "Rotate as frequently as possible regardless of dependencies"

Automation lacking inventory, testing, and reconciliation can cause recurring outages. Effectiveness comes from limiting compromised credential usability and keeping transitions reliable.

### "Short-lived credentials mean nothing left to manage"

Bootstrap identities, issuance permissions, renewal mechanics, and long-lived sessions still require management. Short-lived credentials are one tool, not a replacement for all of PAM.

### "Changing passwords fixes a compromised host"

If attackers still control the host or hold tokens, sessions, and other persistence mechanisms, they can continue accessing or steal the new credential. Rotation must pair with properly scoped incident response.

## 14. Self-check questions

1. Why is removing someone's vault access insufficient to revoke a password they previously knew?
2. Why does a fresh authentication carry higher proof value than an existing connection staying alive?
3. For SSH keys, which trust locations must change so the old private key no longer grants entry?
4. If old and new API keys are both valid, what condition permits closing the rotation?
5. How does a scheduled job running only at month-end affect consumer verification planning?
6. When a credential change times out, why shouldn't you assume the change didn't happen?
7. If an old credential is suspected leaked, what must service recovery plans avoid?
8. What identities and issuance permissions still require protection with short-lived dynamic credentials?
9. Why is counting configured rotation schedules insufficient to evaluate effectiveness?
10. What details must a no-rotation exception include to prevent becoming an indefinite decision?

A strong answer always separates secrets-vault state, target authentication state, consumer state, and session state.

## 15. Principles to remember

Privileged credentials must have a lifecycle bound to identities, permissions, consumers, and owners. Storing in a vault is one protective step; managing validity on the target system determines whether old copies still work.

Rotation is complete only when the new credential serves legitimate demand, consumers transition as designed, and the old credential ceases validity with clear evidence. Sessions and tokens with independent lifecycles must be inspected separately.

For critical systems, build rotation capability before incidents strike: inventory dependencies, test transitions, monitor errors, and prepare recovery. A credential that cannot be replaced under control signals a need to improve PAM architecture and operations.
