# LAPS and local admin passwords

## 1. The problem to solve

An enterprise can protect Domain Admin accounts very tightly yet still leave hundreds of Windows machines using the same local administrator password. When an attacker obtains the authentication secret for that account on one machine, they can try reusing it on other machines. Shared passwords turn an endpoint incident into a lateral movement path across the system.

Windows LAPS, short for **Local Administrator Password Solution**, manages the password of the local administrative account on each Windows device. Instead of distributing a shared password, each device has a unique password that is rotated by policy and backed up to a supported storage destination. Authorized personnel can retrieve the password for a specific support need.

In Privileged Access Management, the value of LAPS is not merely generating strong passwords. The entire chain must be managed:

**Managed account → in-scope devices → retrieval permissions → usage purpose → password rotation → audit evidence.**

After this lesson, learners should be able to:

- Distinguish local administrator, domain administrators, and the scope of LAPS.
- Design the backup destination, password policy, and retrieval permissions.
- Distinguish expiration, rotation, backup, and logon session handling.
- Operate a controlled support case and verify the outcome.
- Identify misconfigurations, missed accounts, and overly broad read permissions.

## 2. Local administrator and privilege scope

### 2.1. Same name does not mean same identity

Local accounts belong to each Windows machine. For example, `WIN-APP-017\Administrator` belongs to `WIN-APP-017`; it differs from `CORP\Administrator` in Active Directory.

Two machines can both have an account named Administrator, yet they are two distinct identities. Risk arises when they use the same password: one secret can be reused to access multiple machines.

The built-in Administrator account has a SID ending in RID `-500`. Renaming it does not turn it into a new account and does not replace password management. When using Windows LAPS mechanisms targeting the built-in account, understand how policy identifies the account rather than relying solely on display name.

### 2.2. LAPS does not manage all privilege types

LAPS is not a tool for rotating Domain Admin passwords, does not automatically manage all service accounts, and does not automatically control membership of administrative groups.

Windows LAPS can also manage the DSRM password on domain controllers when corresponding prerequisites are met. DSRM serves directory services recovery, unlike a standard local administrator on a member server. A separate management flow is needed for domain controllers.

| Work needed | Control question | Role of LAPS |
|---|---|---|
| Control local admin rights | Who needs admin rights on the machine? | Must pair with group management and elevation mechanisms |
| Manage passwords | How are secrets generated, stored, and changed? | Core capability |
| Control usage | Who retrieves the password, for what, and for how long? | Requires PAM workflow, tickets, and monitoring |
| Revoke access | Which sessions or privileges must end? | Rotation is only part of it |

Having LAPS is not a reason to keep standing local admin rights for all users. Password management and removing unnecessary privileges are complementary measures.

## 3. Windows LAPS and legacy Microsoft LAPS

The name "LAPS" can refer to two generations of the solution.

**Legacy Microsoft LAPS** uses a client-side mechanism and corresponding AD attributes. When surveying older environments, you may encounter `ms-Mcs-AdmPwd` and `ms-Mcs-AdmPwdExpirationTime`.

**Windows LAPS** is a built-in mechanism in supported Windows versions, with its own policies, PowerShell tools, and storage options. Depending on platform and configuration, it can back up to AD DS or Microsoft Entra ID. With AD DS, data uses the `msLAPS-*` attribute family; encryption and password history require corresponding prerequisites.

Do not treat the two generations as completely equivalent:

- Having legacy data does not prove Windows LAPS is processing the new policy.
- Being able to read a legacy password does not prove you can decrypt a Windows LAPS password.
- Tools, attributes, permissions, and behavior must match the generation being deployed.
- You must identify which component actually manages the account and what the authoritative password source is.

When migrating, use a separate test group, check interactions with legacy configuration, and confirm which mechanism takes effect. Avoid having two independent tools rotate the password of the same account.

Examples in this lesson use Windows LAPS. Capabilities depend on Windows version, domain functional level, and management method, and must be verified against the target environment before production rollout.

## 4. Password lifecycle

A typical operational lifecycle:

1. Device receives policy and identifies the managed account.
2. LAPS component on the machine processes policy and generates or rotates the password when eligible.
3. Device backs up password data to the configured destination.
4. Authorized operator retrieves the password for an approved need.
5. Operator uses the account on the exact machine within the scope of work.
6. Password is rotated on schedule, post-use, or upon incident response request.
7. Operator verifies outcome, stores evidence, and closes temporary access if any.

The device must actually process policy to complete the machine-side change. Modifying an attribute in the directory does not mean the password on the machine changes immediately.

### 4.1. Four easily confused states

| State | Meaning | Not yet proven |
|---|---|---|
| Policy assigned | Device is within configuration scope | Machine received and successfully applied it |
| Password exists in store | Backup data exists | Data certainly matches current machine state |
| Expiration requested | Conditions created for rotation | Password on the machine has changed |
| Rotation and backup confirmed | Processing cycle has verified outcome | All old logon sessions have ended |

Offline machines, snapshot restores, or connectivity errors can invalidate assumptions about update timing. Workflows must verify outcomes at both the device and the backup store.

### 4.2. Changing password does not automatically revoke all sessions

Changing a password makes the old secret invalid for subsequent authentications once the new password takes effect. It does not guarantee closing already signed-in sessions, issued tokens, or existing connections.

If the goal is to terminate access, check sessions, processes, and related revocation mechanisms. Windows LAPS post-authentication actions can help depending on platform and configuration; test exact behavior before relying on them.

## 5. Choosing a backup destination

### 5.1. AD DS

In the AD DS model, data is attached to the computer object. You must prepare the schema, permissions for machines to update their own data, and permissions for operational groups.

Design must answer:

- Which OU are machines in, and does policy cover the right scope?
- Do machines have permission to write required LAPS attributes?
- Which groups can read data and which groups can decrypt?
- How do inherited permissions and broad administrative rights affect access?
- When AD is unreachable, how does the recovery workflow operate?

Windows LAPS can store AD passwords in encrypted or unencrypted form at the attribute level, depending on configuration. Password encryption requires an appropriate domain functional level, at least Windows Server 2016, along with valid decryption configuration.

Encryption adds a protective boundary, but it does not turn a domain whose administration has been compromised into an independent, completely safe secret store. You still need to protect administrative identities, AD backups, and permission controls.

Common attributes:

| Attribute | Role |
|---|---|
| `msLAPS-PasswordExpirationTime` | Expiration timestamp used in lifecycle orchestration |
| `msLAPS-Password` | Password data when using Windows LAPS unencrypted storage |
| `msLAPS-EncryptedPassword` | Encrypted password data |

Do not include password-containing attribute values in routine inventory reports. Status reports only need device, timestamp, policy, and outcome.

### 5.2. Microsoft Entra ID

For supported device types and join models, Windows LAPS can back up passwords to Microsoft Entra ID. Tenant configuration, device policy, and retrieval permissions must be designed consistently.

Verify:

- Does the join type match the backup method?
- Has the tenant enabled the required capability and have devices received policy?
- Do support staff have permission to read credentials or only view device information?
- Can permissions be scoped and activated temporarily?
- Are retrieval and configuration-change events collected?

Viewing a device list and reading local administrator passwords are two capabilities with different sensitivity levels.

### 5.3. Hybrid join does not mean dual backup

A hybrid joined device does not automatically maintain two simultaneous password backups. Windows LAPS backup policy selects one destination for the active configuration.

You must know which source actually holds the current password. Do not build workflows based on an unverified assumption that "if AD doesn't have it, Entra probably does."

## 6. Identifying the managed account

### 6.1. Built-in account or dedicated account?

You can choose the built-in Administrator or a dedicated local administrator account aligned with organizational design.

With the built-in account, understand how policy identifies it if the account is renamed. With a dedicated account, ensure the account exists and is in an appropriate state.

**Merely configuring an account name does not automatically create the account on every Windows version.** Automatic account creation or management capabilities exist only on eligible platforms when the corresponding configuration is enabled. Otherwise, creating the account belongs to a separate provisioning workflow.

Successful password management also does not prove the account can sign in by every method. You must also consider enabled state, logon rights, authentication policies, and connection paths.

### 6.2. Do not miss other local admins

Do not assume a single Windows LAPS configuration automatically rotates passwords for every local administrator account on a machine.

| Example account | State | Action needed |
|---|---|---|
| Built-in Administrator | Managed by LAPS | Verify right account, policy, and backup |
| `support-old` | Legacy account sharing password | Verify owner, remove, or manage separately |
| `vendor-maint` | Used by vendor | Evaluate need, duration, and access path |

If only the first account is protected while others retain shared passwords, lateral movement paths persist.

### 6.3. Do not use the LAPS account as a service account

Services, scheduled tasks, or automation depending on this account's password can break after rotation.

Use service identities and credential management mechanisms suited to the workload. Do not extend LAPS password age indefinitely just to sustain a poorly designed service dependency.

## 7. Policy design

Policy needs to cover more than password length.

| Configuration area | Decision to make |
|---|---|
| Backup destination | AD DS or Entra ID |
| Account | Which account is managed, how it is created and maintained |
| Password characteristics | Length, generation rules, and support-tool compatibility |
| Password age | Rotation cycle and handling long-offline devices |
| AD data protection | Encryption, decryption principals, history if needed |
| Post-authentication | Grace period and supported actions |
| Operations | Who can read, who can request rotation, how evidence is saved |

### 7.1. Risk-based password age

Password age must balance sensitivity, device offline likelihood, and support demands.

For example, an organization might choose a few weeks for workstations and a different policy for sensitive machines. This is an illustrative choice, not a universal value for every environment.

Do not use short cycles to mask overly broad read permissions. If too many people can always read the current password, fast rotation only shortens part of an old copy's validity window.

### 7.2. Scheduled vs. post-use rotation

Scheduled rotation limits secret age. Post-use rotation limits how long a human-known password remains valid.

Depending on platform, Windows LAPS has post-authentication actions after detecting usage of the managed account. Check which events are detected, grace periods, and supported actions.

Reading a password from the directory does not mean the device has detected a logon. Changing a password and terminating a session are also not the same operation.

Post-authentication actions can affect administrative sessions and running work. Test with real support methods, including console and organization-approved remote support tools.

### 7.3. Avoid conflicting policy sources

Devices may receive configurations from GPO, MDM, or other mechanisms. When multiple sources exist, understand how Windows LAPS selects policy in that environment.

Do not conclude effective configuration solely from a screenshot of one GPO or management page. Check device state, processing events, and corresponding backup records.

## 8. Least privilege for retrieval permissions

### 8.1. Separating operational capabilities

Three capabilities should be separated:

1. **View status**: know which policy, backup, or errors a device has.
2. **Retrieve password**: receive credentials capable of granting admin rights on the device.
3. **Request expiration**: affect password lifecycle within assigned scope.

Permission to request expiration is not automatically permission to read. A password reader also does not inherently need permission to edit the entire deployment policy.

Helpdesk responsible for workstations in one OU should not be able to read passwords for servers or Tier 0 administrative machines.

### 8.2. Read and decrypt permissions in AD

For encrypted passwords, evaluate both attribute data access and decryption-capable identities. These two layers must be configured and tested together.

Having attribute read rights does not mean plaintext can always be retrieved without appropriate decryption capability. Configuring decryption principals also does not replace ACL controls or group management.

Rights such as "All Extended Rights," broad inherited permissions, and object management rights can make actual scope larger than intended. Do not inspect only the newly created LAPS reader group; check effective permissions and grant paths.

### 8.3. Temporary rights still require rotation

Support personnel can be required to activate read permissions for a short time, linked to a ticket and scoped appropriately.

However, permission expiration does not make a secret already read disappear from memory, clipboard, or an uncontrolled copy. Rotation and support-environment hygiene remain necessary.

When changing AD membership, account for existing tokens and logon sessions. Removing someone from a group does not mean all privileges and old sessions are revoked instantaneously.

## 9. Windows LAPS deployment example with AD DS

The following commands illustrate the hypothetical domain `corp.example`. Replace OU, group, and machine names with approved objects in the actual environment.

These are operations that can alter schema, permissions, or credential lifecycles. Execute in a lab or organization-approved change, using an account with appropriate task-specific privileges.

### 9.1. Preparing schema and self permission

Extending the schema has forest-wide scope and must belong to an infrastructure change plan.

~~~powershell
# Run within an approved AD preparation workflow.
Update-LapsADSchema

# Allow machines in the OU to update their own LAPS data.
Set-LapsADComputerSelfPermission `
    -Identity 'OU=Workstations,DC=corp,DC=example'
~~~

Granting self permission does not replace machine-side policy and does not prove all machines have backed up. Configuration must still be deployed and outcomes verified.

### 9.2. Delegating by group

Suppose the organization has:

- `CORP\GG-LAPS-Workstation-Readers`: permitted to retrieve per workflow.
- `CORP\GG-LAPS-Workstation-Resetters`: permitted to request expiration.

~~~powershell
Set-LapsADReadPasswordPermission `
    -Identity 'OU=Workstations,DC=corp,DC=example' `
    -AllowedPrincipals 'CORP\GG-LAPS-Workstation-Readers'

Set-LapsADResetPasswordPermission `
    -Identity 'OU=Workstations,DC=corp,DC=example' `
    -AllowedPrincipals 'CORP\GG-LAPS-Workstation-Resetters'
~~~

If AD encryption is enabled, configure appropriate decryption principals in Windows LAPS policy. The two delegation commands above do not by themselves complete full encryption and decryption configuration.

A group named "Readers" does not prove the scope is safe. Check membership, owner, membership-edit permissions, and provisioning workflows.

### 9.3. Surveying extended rights

~~~powershell
Find-LapsADExtendedRights `
    -Identity 'OU=Workstations,DC=corp,DC=example'
~~~

Output helps detect principals with extended rights within the surveyed scope. Further evaluate inheritance, nested groups, and rights allowing ACL or object modification.

Test using an operator who holds only the delegated role: confirm they can retrieve in-scope machines and are denied out-of-scope machines. Do not use Domain Admin for all testing because broad privileges mask delegation errors.

### 9.4. Applying policy on a test group

Policy must clearly specify backup destination, account, password characteristics, password age, encryption, and post-authentication actions.

If using a custom account without supported auto-creation, prepare the account via a separate process before testing rotation.

On the test device, in a session with appropriate privileges:

~~~powershell
Invoke-LapsPolicyProcessing
~~~

The command triggers policy processing; it does not by itself prove every step succeeded. Check results and the `Microsoft-Windows-LAPS/Operational` log channel.

Do not force repeated processing across thousands of machines before understanding an error. Wrong policy source, permissions, or connectivity will not be fixed simply by re-running repeatedly.

## 10. Controlled support workflow

Scenario: a technician needs to fix configuration on `WIN-APP-017` where regular accounts lack sufficient privileges.

### 10.1. Before retrieving the password

Require a ticket, exact device, operation scope, approval conditions, and appropriate support channel. The operator needs a plan for ending the session and post-use rotation.

Verify the exact computer object to avoid retrieving the password of an old similarly named object or a pre-reimage object.

### 10.2. Retrieving in a session authorized to handle secrets

Example with AD DS:

~~~powershell
Get-LapsADPassword -Identity 'WIN-APP-017' -AsPlainText
~~~

`-AsPlainText` requests returning the password in readable form when the caller has permission and data can be appropriately decrypted. This operation exposes the secret into the support session.

Do not use this example in a terminal where stdout, transcripts, or session recordings could leak the password. Use an organization-designed channel to protect or mask secrets while preserving retrieval evidence. Do not disable mandatory auditing to run the operation.

Do not export results to CSV, send via chat, paste into tickets, or pass passwords in command-line arguments. Tickets need to record **who retrieved, when, for which machine, and why**, without needing to contain the password.

### 10.3. Using the right context

When using a local account, specify the appropriate context for the tool, such as `WIN-APP-017\Administrator` or the local account representation supported by the tool.

Having the password does not mean RDP or remote administration is always possible. Access paths also depend on logon rights, firewalls, authentication policies, and other restrictions.

Do not broaden logon rights or disable security controls just to "make LAPS work." LAPS supplies credentials; administrative paths must still follow the designed architecture.

### 10.4. Closing and requesting rotation

After work finishes, terminate the session and handle temporary secrets per policy. If workflow requires, mark the password expired in AD:

~~~powershell
Set-LapsADPasswordExpirationTime -Identity 'WIN-APP-017'
~~~

This updates expiration so the device processes next. **It does not directly log on to the machine and change the password immediately.**

If operating on the device itself with appropriate rights, reset can be requested with:

~~~powershell
Reset-LapsPassword
~~~

Verify processing outcome and backup. Do not mark "rotated" merely because the command was sent or the ticket status changed.

Rotation also does not replace checking for surviving sessions. When the goal is revoking access, handle sessions and tokens appropriately.

### 10.5. Ticket closure evidence

Record device, account, retriever, approval, work duration, rotation request, and confirmation result.

If incomplete, note the error, owner, and next step. Do not retrieve plaintext again solely to take a screenshot proving the password changed; prefer timestamps, statuses, and events that do not contain secrets.

## 11. Monitoring and audit evidence

### 11.1. Connecting three layers

| Layer | Evidence to observe |
|---|---|
| Device | Policy processing, rotation, backup, errors, post-auth actions |
| Store and identity | Credential readers, permission, group, and policy changes |
| Administrative activity | Logons and work performed using local accounts |

LAPS logs on the machine do not themselves prove who read the password in AD or Entra. Credential-read events also do not prove that person logged on successfully.

With AD DS, auditing attribute access depends on audit configuration, SACLs, and event collection at appropriate places. Do not assume every password read is logged simply because LAPS is enabled.

### 11.2. Signals worth investigating

- One person reading passwords for many machines within a short period.
- Retrieval outside working hours or without a matching ticket.
- LAPS reader group gaining members out-of-band.
- Sensitive OU inheriting broad permissions outside design.
- Machines failing to back up or rotate past operational thresholds.
- Changing backup destination, disabling encryption, or changing decryption principals outside change control.
- LAPS account used as a daily work account.

Alerts should carry device context, sensitivity level, and assigned scope. Plaintext does not need to be collected to build these alerts.

### 11.3. Useful metrics

Track percentage of devices applying policy and holding valid backups; rotation success rate; count of exception machines; unmanaged admin accounts; count of users with standing read permissions; and percentage of retrievals linked to tickets with post-use verification.

"All OUs have linked GPO" reflects only configuration assignment, not proven deployment on devices.

## 12. Diagnosing failures

### 12.1. No backup password

Check in order:

1. Does the platform support the required capability?
2. Are you looking at the exact device and directory object?
3. Which policy is effective, and which backup destination is selected?
4. Does the managed account exist and is it eligible?
5. Does the device have connectivity and required write permissions?
6. At which step do processing logs show an error?

Do not set one shared password across a group of machines to "temporarily finish deployment."

### 12.2. Data exists but cannot be read

Distinguish missing read permission, missing decryption capability, wrong principal, stale membership/token, wrong generation of tooling, or wrong backup destination.

Fix the exact configuration and permission layer. Granting Domain Admin to helpdesk to bypass errors is not an appropriate delegation solution.

### 12.3. Password retrieved but logon fails

Possible causes include choosing the domain instead of the local account, disabled account, disallowed logon method, or mismatched backup after restore/reimage.

Check machine name, account, password source, backup time, device status, and access path. Do not try multiple privileged credentials on a machine whose state is unclear.

If password mismatch is suspected, use an approved recovery channel to bring the machine back into a valid managed state.

### 12.4. Expiration requested but not rotated

The machine may be offline, may not have processed policy yet, or may have encountered permission or backup errors. Expiration in the store does not replace processing evidence on the machine.

Keep the work item pending verification, noting cause and owner. Do not treat sending the request as completed rotation.

### 12.5. Restore, clone, and reinstall

A restore can roll the local password back to an older state while the store holds a newer version. A reimage can create an account or computer object differing from assumptions.

Provisioning and recovery workflows must verify LAPS returns to a valid state and does not retain passwords from a shared image. If supported password history is used, history read permissions must be controlled just like current secret read permissions.

## 13. Break-glass and incident response

LAPS can support local access when normal administrative paths fail. Availability depends on store reachability, operator permissions, and most recent sync state.

If the retrieval path depends on the failing infrastructure, simply saying "we have LAPS" is insufficient for break-glass. Drill connectivity loss, AD/Entra unavailability, or long-offline machines.

Do not solve this by exporting all passwords to a spreadsheet. If the organization uses an approved supplemental escrow mechanism, that mechanism requires encryption, access control, retention limits, auditing, and appropriate updates.

When a machine is compromised:

- Do not enter high-value domain admin credentials onto a machine suspected of compromise.
- Isolate and investigate per incident response workflows.
- Determine whether LAPS passwords were read or exposed during support sessions.
- Rotate and verify within the affected scope.
- Handle sessions, tokens, and persistence separately.
- Review read permissions if the exposure source was a support account or admin store.

Per-machine passwords limit credential reuse across machines; they do not remove the control held by an attacker who already has high privileges on a device.

## 14. Practice scenario

### 14.1. Context and design

A company has 600 workstations. The old image contains a local admin account with a shared password. Helpdesk needs to support certain tasks; servers are handled by another team.

The goal is to end shared passwords, enable support when needed, and retain audit evidence.

The organization selects an appropriate account for Windows LAPS management, backs up to AD DS, and enables encryption where prerequisites are met. Helpdesk can read only within workstation scope; the server team has separate permissions.

Machines not yet applying policy, surplus admin accounts, and long-offline machines are tracked as exceptions needing resolution, not excluded from reporting denominators to inflate completion rates.

Read access is tied to role, duration, and ticket. After use, the workflow requires rotation and outcome verification.

### 14.2. Test suite

1. Select a representative group of machines covering OS versions and usage conditions.
2. Assign policy, verify account, backup, and logs.
3. Have a properly authorized support user retrieve the test machine's password.
4. Confirm unauthorized users are denied and helpdesk cannot read servers.
5. Use the permitted support path, perform a minor operation, then terminate the session.
6. Request rotation, verify outcome, and check old session behavior.
7. Test an offline machine or controlled permission failure to validate diagnostics.
8. Verify tickets, logs, and session recording tools do not leak secrets.

You do not need to display two passwords side-by-side to prove they differ. Lifecycle can be evaluated by timestamps, processing outcomes, and controlled-lab authentication tests.

### 14.3. Acceptance criteria

- In-scope machines have verified policy and backups.
- No shared passwords or forgotten admins remain in acceptance scope.
- Read/decrypt permissions match scope and are tested with real roles.
- Post-use rotation has verified results.
- Logs link retrieval, logon, and ticket without unnecessary plaintext storage.
- Recovery procedures are drilled and exceptions have owners.

Merely creating a GPO or seeing populated attributes is insufficient to certify the criteria above.

## 15. Common mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Continuing shared passwords | Secret usable across many machines | Manage each device individually |
| Giving helpdesk domain-wide read | One compromised identity impacts multiple tiers | Limit scope and duration |
| Using encryption instead of ACLs | Misses read, decrypt, or admin rights | Evaluate all permission layers together |
| Targeting a non-existent account | Fails to manage the right object | Prepare the appropriate account |
| Running services with LAPS account | Rotation breaks workloads | Separate service identities |
| Writing passwords in tickets | Increases copies and viewers | Record only metadata and evidence |
| Calling expiration update rotation | Ignores offline or failing machines | Confirm processing and backup |
| Assuming password change closes sessions | Old sessions/tokens may persist | Revoke sessions separately |
| Testing only as Domain Admin | Masks least-privilege defects | Test using assigned roles |
| Keeping standing local admin because LAPS exists | Unnecessary privileges remain | Pair with least privilege/elevation |

## 16. Self-assessment questions

**Do two machines with an Administrator account of the same name share the same identity?**

No. They are two separate local accounts. Reuse risk arises when the authentication secret is shared.

**With LAPS, can all users keep local admin?**

No. Administrative privileges still need to be granted according to need and appropriate duration.

**What does setting expiration to the present prove?**

If the operation succeeds, an expiration request has been updated in the store. Device processing and outcome evidence are still required before concluding the password has changed.

**Does AD read permission guarantee reading encrypted plaintext?**

No. Decryption capability, allowed principals, and actual prerequisites must be considered.

**Does hybrid joined automatically back up to both AD DS and Entra ID?**

No. Check the configured destination and actual state.

**Why is rotation needed after a technician uses the password?**

To limit how long an exposed secret remains valid. Rotation does not replace session termination.

**Do audit reports need to contain passwords?**

No. They need retriever, device, purpose, timestamp, permissions, and outcome; plaintext only increases risk.

**Does LAPS remove malware on a compromised machine?**

No. Isolation, investigation, persistence cleanup, and recovery still require separate procedures.

LAPS achieves PAM value when unique per-device passwords are paired with narrow retrieval rights, clear purpose, verified rotation, and traceable evidence.
