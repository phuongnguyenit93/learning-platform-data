# Pass-the-hash

## 1. What does Pass-the-hash mean for PAM?

Pass-the-hash (PtH) uses a stolen hash to authenticate without knowing the plaintext password. This lesson focuses on reusing the **NT hash** over NTLM on Windows. MITRE ATT&CK identifies this technique as T1550.002. [MITRE ATT&CK: Pass the Hash](https://attack.mitre.org/techniques/T1550/002/)

For privileged access management, the question to answer is not merely "who stole the password?" A more important question is: **if a device is compromised, what resources can the authentication material present on that device open, for how long, and over which path?**

For example, a technician is approved to fix a service on `APP-01`. They use a shared administrative account and log in from their daily workstation. If that account's authentication material is extracted from a weak point in this chain, an adversary may attempt to use the same identity against `APP-02`, `FILE-01`, or other hosts that accept the account. Knowing the name of the dumping tool does not answer the incident scope; you need actual effective permissions, network paths, protocols, and timestamps.

After this lesson, learners should be able to:

- Distinguish an NT hash from a plaintext password and an NTLM challenge-response capture.
- Identify the conditions that turn an exposed hash into lateral movement capability.
- Combine Windows authentication, endpoint, and PAM session telemetry for investigation.
- Design least privilege, JIT/JEA, vaulting, and rotation to reduce blast radius.
- Propose ways to validate controls using synthetic data and operational evidence.

## 2. Mechanism: why is authentication possible without knowing the password?

### 2.1. The NT hash is a reusable secret

In a simplified model, Windows computes the NT hash from the password using MD4 over its UTF-16LE representation. With NTLMv2, the key used to compute the response is further derived from the NT hash along with the username and domain. Therefore, possessing the appropriate NT hash can be enough to compute a fresh response without recovering the plaintext password. This is a property of the authentication path, not evidence that the hash was "decrypted." [Microsoft MS-NLMP Specification: NTLM v2 Authentication](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-nlmp/5e550938-91d4-459f-b67d-75d70009e3f3)

Conceptually, the flow looks like this:

```text
Requester receives server challenge
                    |
                    v
Uses key derived from account secret to compute response
                    |
                    v
Server or authenticating authority validates response
                    |
                    v
If valid and policy allows: access context is created
```

The hash is not transmitted verbatim in every packet. The term "pass-the-hash" describes using the hash as authentication material in place of the plaintext password; it does not mean the server simply compares a hash string sent by the client.

### 2.2. Do not conflate data formats

| Data | Accurate understanding | Investigative consequence |
|---|---|---|
| Plaintext password | Secret entered by a user or stored by an application | Can be used across multiple authentication flows allowed for the account |
| NT hash | Value directly tied to the Windows password secret | Can be used in PtH over compatible paths |
| Captured NTLM challenge-response on the network | Response bound to a specific authentication exchange | Not identical to an NT hash; not reusable by default like an NT hash |
| Kerberos ticket | Authentication material belonging to the Kerberos mechanism | Must analyze for pass-the-ticket or related Kerberos techniques |
| Cached domain logon verifier | Data supporting domain login when a DC is unreachable | Should not be assumed to be an NT hash directly usable for PtH |

Switching from NTLMv1 to NTLMv2 does not eliminate the need to keep the NT hash secret. Conversely, seeing a hash-like string does not prove it can be used to authenticate. You must determine what type of material it is, which identity it belongs to, and whether the target system accepts the corresponding authentication path.

For a vault, "non-plaintext" data can still be a privileged secret. Never place hashes, tickets, or memory dumps into support tickets, PAM session screens, or documentation examples.

## 3. Conditions that turn exposure into real risk

An exposed hash does not automatically grant administrative access to every machine. Analyze the following chain of conditions.

### 3.1. Usable authentication material is present

The risk source may be a compromised endpoint, a sensitive backup, a system image, or a poorly protected secrets store. Required privileges and access methods vary by source; do not assume a regular user can always read this material.

For PAM, inventory where privileged accounts can appear: administrative workstations, target hosts, brokers, background services, and automation tools. A list of accounts in the vault only reflects part of the exposure surface if accounts are still used directly outside the broker.

### 3.2. The corresponding identity is still accepted

Distinguish local accounts from domain accounts:

- For local accounts, a common dangerous condition is reusing the same administrative password across many hosts. Local identities belong to individual machines, so the same display name does not mean the same SID.
- For domain accounts, check which systems the account can log onto and what privileges it holds there. Domain account status does not equal domain-wide administrative rights.
- Accounts that are disabled, denied a given logon type, or stripped of target permissions may not yield the intended access.

Evidence must specify the authoritative domain or host, the SID when available, and the timestamp when status was verified.

### 3.3. A suitable network path and protocol exist

SMB, remote administration paths, and services using Windows authentication must be evaluated in actual configuration context. Do not conclude every open RDP port allows PtH; the authentication mode and policy of each access path govern usability.

A server may accept an identity while a firewall only permits connections from dedicated administrative workstations. Conversely, a well-protected vault storing passwords cannot compensate for every workstation being able to reach administrative ports on all servers.

### 3.4. Post-authentication privileges suffice for subsequent actions

Successful authentication and executing administrative actions are two distinct events. Tokens, group memberships, resource permissions, logon types, and target-host policies continue to constrain actions.

Therefore, a verification result must separate:

```text
Is the network path reachable?
    -> Did authentication succeed?
        -> Does the account hold the needed privileges?
            -> What actions actually occurred?
```

If there is only evidence of normal read-only share access, do not report it as "full server compromise."

## 4. Distinguishing from easily confused techniques

PtH focuses on reusing a hash. Password cracking attempts to recover a password from derived data. NTLM relay forwards an authentication exchange to another party, whereas pass-the-ticket uses a Kerberos ticket. Overpass-the-hash can use password-related material to obtain a Kerberos ticket when conditions permit; not every PtH creates a ticket. [MITRE ATT&CK: PtH and overpass-the-hash description](https://attack.mitre.org/techniques/T1550/002/)

Implications for control selection:

| Control | Primary value | What should not be inferred |
|---|---|---|
| Long, unique passwords | Limits password guessing and reuse across accounts and hosts | An already-exposed hash naturally loses usability |
| SMB signing | Protects SMB integrity; critical for relay prevention | All valid hash-based authentications are blocked |
| MFA at the PAM portal | Increases assurance when a user enters PAM | Direct NTLM paths on target hosts require the same MFA step |
| Preferring Kerberos | Reduces reliance on NTLM when properly configured and operated | All ticket or identity theft disappears |
| PAM session monitoring | Links actions through the broker to the operator and request | Automatically sees all connections bypassing the broker |

This table is a way to analyze protection scope. Actual effectiveness must be measured on the specific architecture rather than simply checking off deployed products or features.

## 5. Where does PAM break the risk chain?

### 5.1. Inventory permissions and eliminate overly broad shared accounts

Start with verifiable relationships:

```text
Human / workload
    -> privileged account
        -> groups and effective permissions
            -> accessible hosts or services
                -> access paths and authentication material that may remain cached
```

For example, account `ops-web` is intended only to operate the web server tier. If the account is also a local administrator on a file server due to legacy deployment history, that is a privilege edge to remove, not a default exception.

Separating daily-driver accounts from administrative accounts reduces exposure of sensitive identities in browsers, email, and office software. Administrative tiering reduces the chance that a lower-tier compromise exposes credentials with higher-tier privileges. However, separating account names has little value if all accounts share the same password or are logged into from the same untrusted endpoint.

### 5.2. Unique local administrator passwords per machine

Uniform local administrator passwords expand the reuse blast radius of a hash. Windows LAPS supports per-device management and rotation of local administrator passwords with controlled retrieval permissions. [Microsoft Learn: Windows LAPS overview](https://learn.microsoft.com/en-us/windows-server/identity/laps/laps-overview?trk=public_post_comment-text)

For operational acceptance, a team may require the following evidence:

- Each managed device has a recent rotation status.
- Retrievers of the secret have an appropriate role and access reason.
- OS imaging workflows do not reintroduce a shared password.
- Offline devices, non-reporting devices, and secondary admin accounts have assigned remediation owners.

These are operational acceptance criteria for the design, not a guarantee that enabling a policy automatically fixes every preexisting password.

If an endpoint remains compromised, new secrets can continue to be exposed. Rotation must accompany remediation of the intrusion source.

### 5.3. Vaulting and credential injection

A vault must govern the secret lifecycle: account onboarding, ownership verification, checkout, rotation, reconciliation, and recovery when rotation fails.

Credential injection reduces the need for operators to know or copy plaintext passwords. During assessment, also verify:

1. Which identity does the broker use to open connections to target hosts?
2. Does the secret or authentication material appear on the broker or target?
3. Are there direct access paths bypassing the broker?
4. Can session evidence be linked to both the target account and the requester?
5. Did rotation succeed on the authoritative system, or only update the vault record?

Do not place a single shared secret for hundreds of machines into a vault and claim lateral movement is restricted. Vaulting improves secret governance; privilege scope and reusability must still be designed separately.

### 5.4. JIT and JEA

JIT grants privileges based on approved timing and need. JEA restricts allowed administrative operations. Combining both reduces standing privilege accounts and limits the ability of a single abused identity to do everything.

Example design for a service restart task:

```text
Request: restart web service on APP-01
Requester: individual identity
Approval: APP-01 scope, 20-minute duration
Granted privilege: only the named service operation
Connection source: registered admin workstation
Evidence: request -> grant decision -> session -> action -> revocation
```

A critical verification point is actual enforcement. Ending a JIT window does not always mean previously issued tokens, connections, and processes terminate immediately. Verify both new access attempts and existing sessions, then define appropriate termination mechanisms.

A JEA endpoint must also be treated as an administrative surface: allowed commands, parameters, ability to invoke external tools, and execution identity must all fall within the design scope.

### 5.5. Protecting authentication material on endpoints

Credential Guard uses VBS-based isolation to protect certain authentication secrets, including domain account NTLM hashes. It does not protect the entire SAM hive or AD database. Therefore, do not treat "Credential Guard enabled" as proof that all local accounts and all secret copies are safe. [Microsoft Learn: Credential Guard](https://learn.microsoft.com/en-us/windows/security/identity-protection/credential-guard/)

PAM design should tie endpoint protection posture to administrative eligibility. A machine with an agent that has stopped sending telemetry for days should not be treated as equivalent to a verified healthy host.

For RDP, Remote Credential Guard and Restricted Admin handle identities differently. Remote Credential Guard requires Kerberos and does not fall back to NTLM. Review each mode's requirements and limitations before adopting it for remote support paths. [Microsoft Learn: Remote Credential Guard](https://learn.microsoft.com/en-us/windows/security/identity-protection/remote-credential-guard)

In particular, reducing credentials delivered to a target host does not mean all ways of using a hash to connect to a target are eliminated. Restricted Admin can be involved in PtH abuse paths when enabled; this is why both credential protection and authentication acceptance must be evaluated. [MITRE ATT&CK: Restricted Admin abuse case](https://attack.mitre.org/techniques/T1550/002/)

### 5.6. Evidence-driven NTLM reduction and control

Before blocking NTLM, audit dependent flows, identify owners, and test impact. Microsoft provides policies to audit or restrict NTLM; unprepared blocking can break applications and operational tasks. [Microsoft Learn: Restrict NTLM outgoing traffic](https://learn.microsoft.com/de-de/windows/security/threat-protection/security-policy-settings/network-security-restrict-ntlm-outgoing-ntlm-traffic-to-remote-servers)

An operational roadmap may include:

1. Measure NTLM by source, target, account, service, and frequency.
2. Classify administrative flows, workloads, and unknown dependencies.
3. Fix configurations causing Kerberos-intended flows to fall back to NTLM.
4. Pilot restrictive policies on a small scope with success and rollback criteria.
5. Manage exceptions with owners, expiration dates, and remediation plans.
6. Monitor allowed events, blocked events, and log-source health post-rollout.

Long-lived exceptions without an accountable owner often become bypass paths around PAM policy.

## 6. Detection: look for an evidence chain, not a "certain PtH" Event ID

### 6.1. What Windows tells us

Event 4624 is generated on the host where a logon session is created. For this investigation, focus on target account, domain, Logon Type, authentication package, source address, and Logon ID. A network logon using NTLM is a signal to place in context, not proof of PtH on its own. [Microsoft Learn: Event 4624](https://learn.microsoft.com/windows/security/threat-protection/auditing/event-4624)

Event 4776 records NTLM credential validation at the authoritative host: a DC for domain accounts, or the local host for local accounts. The event provides Source Workstation but does not by itself identify the full target resource host. [Microsoft Learn: Event 4776](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-4776)

Additional observations often helpful when corresponding auditing is enabled:

| Observation | Question it helps answer | Limitation |
|---|---|---|
| 4624, Logon Type 3, NTLM | Who established a network logon at the target? | Backups, administration, and valid apps can also generate this pattern |
| 4776 | Which account did the authority validate, and from which workstation? | Does not replace target resource host logs |
| 4672 | Which session was assigned special privileges? | Many legitimate system activities generate this event |
| 4688 or process telemetry | Which processes ran after logon? | Detail depends on auditing, EDR, and collection permissions |
| Sensitive credential access telemetry | Are there signs of authentication material access prior to connection? | Missing telemetry does not prove nothing was extracted |
| Broker, vault, and JIT logs | Is there a valid request and session for the same account, target, and time? | Out-of-PAM paths may have no session ID |
| Network logs | Which source actually connected to which resource? | NAT, proxies, and brokers can obscure the original user source |

The absence of 4648 does not prove PtH. Likewise, do not require every incident to have a fixed Logon Type or process. Implementation techniques, access paths, and audit settings alter the observable artifacts.

### 6.2. Identity and timestamp linkage quality

Before writing correlation rules, normalize:

- Event timestamps in UTC and measured clock skew.
- SID or canonical identifier, authoritative domain, and account name.
- Stable Host ID rather than mutable hostnames or IPs alone.
- Source role: regular workstation, admin workstation, broker, or workload host.
- Grant scope: account, target, operations, source, and validity window.
- Event Record ID plus generating host to trace back to raw records.

Logon ID should only be joined within an appropriate host and lifecycle scope; it is not a global key across endpoints. For local accounts sharing a name, using only `Administrator` merges identities belonging to different machines.

Ingestion time is not event occurrence time. Late-arriving logs can cause a rule to execute before approval evidence arrives; the pipeline must support re-evaluation and record latency.

### 6.3. Patterns worth prioritizing for investigation

A PAM environment detection design may raise priority when multiple conditions co-occur:

- An administrative account uses NTLM from a source not authorized for administration.
- An account moves across multiple hosts outside its usual target set.
- Authentication succeeds without a matching grant or PAM session.
- Indicators of credential access appear on the source prior to connection.
- Post-logon administrative actions differ from the approved task.
- New access occurs after privileges were revoked or the secret was confirmed rotated.

These patterns are design hypotheses requiring tuning. They are not guaranteed PtH signatures.

For example, a backup system may access many servers using NTLM. Rather than exempting the entire backup account, verify the exact source, target set, schedule, owner, and operation type. An unfamiliar source host using the same account must still be investigated.

## 7. Correlation example on normalized data

Assume a SIEM has conceptual tables `AuthEvent` and `PamGrant`. This is an illustrative schema, not default table names of any product.

```text
AuthEvent:
  event_id, event_time_utc, target_host_id
  account_id, account_authority, source_host_id
  logon_type, auth_protocol, result

PamGrant:
  grant_id, account_id, target_host_id, source_host_id
  valid_from_utc, valid_until_utc, state, request_id
```

For domain accounts, `account_id` may be a normalized SID. For local accounts, the key must preserve the authoritative host. The pipeline should mark "undetermined" rather than blindly joining same-named accounts.

Illustrative logic:

```text
for each auth in AuthEvent:
    if auth.result != SUCCESS:
        continue

    if auth.event_id != 4624:
        continue

    if auth.logon_type != NETWORK or auth.auth_protocol != NTLM:
        continue

    if not privileged_inventory.contains(auth.account_id, auth.event_time_utc):
        continue

    grant = find_effective_grant(
        account = auth.account_id,
        target = auth.target_host_id,
        source = auth.source_host_id,
        at = auth.event_time_utc
    )

    reasons = []

    if not management_policy.allows(auth.source_host_id, auth.target_host_id):
        reasons.add("UNAPPROVED_SOURCE_PATH")

    if grant is missing:
        reasons.add("NO_MATCHING_GRANT")

    if auth.source_host_id is unknown:
        reasons.add("SOURCE_IDENTITY_INCOMPLETE")

    if reasons is not empty:
        create_investigation_candidate(
            auth.event_id,
            auth.target_host_id,
            auth.account_id,
            auth.event_time_utc,
            reasons
        )
```

`find_effective_grant` must check when the grant was actually active and revoked, not just the record's current status. A grant revoked at 09:12 must not legitimize a new login at 09:18 just because the initial plan allowed until 09:30.

The output is an investigation candidate for "policy-deviating NTLM privileged authentication," not a PtH verdict. Investigators add 4776, source telemetry, target processes, and session evidence to evaluate the hypothesis.

Distinguish three outcomes:

1. **Evidence matches policy:** continue checking whether actions stayed within scope.
2. **Evidence not found due to missing data:** open an investigation request and a data-quality alert.
3. **Evidence shows out-of-scope access:** prioritize handling; still identify the actual technique rather than labeling prematurely.

## 8. Reading 4624 logs in a non-intrusive way

The PowerShell example below only reads the Security log on the current host and filters network logons using the NTLM authentication package. Run it on an authorized host with appropriate log-reading permissions. This is not a PtH detector and does not collect hashes.

```powershell
$windowStart = (Get-Date).AddMinutes(-30)

Get-WinEvent -FilterHashtable @{
    LogName = 'Security'
    Id = 4624
    StartTime = $windowStart
} -ErrorAction Stop | ForEach-Object {
    $eventRecord = $_
    [xml]$eventXml = $eventRecord.ToXml()
    $eventFields = @{}

    foreach ($field in $eventXml.Event.EventData.Data) {
        $eventFields[[string]$field.Name] = [string]$field.'#text'
    }

    if ($eventFields['LogonType'] -eq '3' -and
        $eventFields['AuthenticationPackageName'] -eq 'NTLM') {
        [pscustomobject]@{
            TimeUtc = $eventRecord.TimeCreated.ToUniversalTime()
            Computer = $eventRecord.MachineName
            RecordId = $eventRecord.RecordId
            TargetUserSid = $eventFields['TargetUserSid']
            TargetDomain = $eventFields['TargetDomainName']
            TargetUser = $eventFields['TargetUserName']
            TargetLogonId = $eventFields['TargetLogonId']
            SourceIp = $eventFields['IpAddress']
            SourceWorkstation = $eventFields['WorkstationName']
            NtlmPackage = $eventFields['LmPackageName']
        }
    }
}
```

Selecting fields by name from XML avoids relying on array index positions in `Properties`. If a source field is empty or `-`, enrich it with other data; do not replace it with a guessed source address.

Empty results can stem from no matching events, auditing disabled, insufficient retention, or querying the wrong timeframe. Query errors must be distinguished from successful queries returning no results.

In operations, do not use a fixed 30-minute window as an investigation boundary. That is only an illustrative choice for a small query; search ranges must derive from the timeline and log quality.

## 9. Sample investigation scenario

All machine names, accounts, and timestamps below are hypothetical.

Operations has the following rules:

- Server administration must originate from `PAW-OPS-01` via `PAM-BROKER-01`.
- Account `CORP\\adm.web.01` holds a JIT grant to `APP-01` from 09:00 to 09:20 UTC.
- Workstation `WS-USER-17` is not allowed to open administrative connections to servers.
- There is no grant to `FILE-01`.

Timeline:

| Time UTC | Observation | Initial meaning |
|---|---|---|
| 09:02 | Broker opens session to APP-01 per approved request | Expected administrative activity exists |
| 09:06 | EDR on WS-USER-17 reports anomalous access to a credential-holding component | Need to verify process, privileges, and alert quality |
| 09:08 | FILE-01 logs 4624, Type 3, NTLM for adm.web.01 from WS-USER-17 | Deviates from both allowed source and allowed target |
| 09:08 | DC logs 4776 for the same account with matching Source Workstation | Adds evidence of NTLM validation |
| 09:09 | FILE-01 telemetry logs creation of an administrative task outside the request | Raises suspicion of identity abuse |

Do not use the grant to APP-01 to legitimize the event on FILE-01. Similarly, an account having a valid PAM session does not prove all activity by that account during the same period is legitimate.

Analyze question by question:

1. **Is the source truly WS-USER-17?** Cross-check asset records, DHCP, network logs, and clock skew.
2. **Do the identities match?** Compare SID, domain, and canonical format rather than display name alone.
3. **Did the path truly bypass the broker?** Check network flows and broker logs.
4. **Is there a credible credential theft source?** Check EDR alerts and preceding processes.
5. **Can legitimate software explain it?** Check operational jobs, service accounts, and recent changes.
6. **What is the scope of post-logon actions?** Verify permissions and artifacts rather than inferring from authentication.

An appropriate initial conclusion is "suspected NTLM administrative account abuse, investigate for PtH." Only when additional evidence links stolen authentication material to the usage activity should the team raise certainty on the specific technique label.

## 10. Response tied to privilege and secret lifecycles

### 10.1. Containment and evidence preservation

Act within the organization's authorized response authority:

- Record involved accounts, source hosts, target hosts, timestamps, and access paths.
- Preserve required logs and artifacts in an access-controlled evidence repository.
- Isolate suspected compromised sources using mechanisms commensurate with impact.
- Suspend related grants, access paths, or identities when required by risk assessment.
- Check what other privileged accounts were present on affected sources or targets.

Do not send memory dumps or secrets over coordination chat channels. If sensitive artifacts must be collected, procedures must define authorized readers and retention periods.

### 10.2. Revoking privileges and terminating existing access

Changing a password affects only part of the lifecycle. Distinguish:

```text
Can the old secret still be used for new authentications?
Are group memberships or grants still active?
Are existing network sessions still live?
Do already-created tokens or processes still hold privileges?
Were persistent tasks, services, or mechanisms installed?
```

The plan must target the right objects: terminate broker sessions, target-host sessions, JIT grants, and related workloads. Do not claim all access ended solely because the vault reported rotation succeeded.

### 10.3. Rotation and recovery from a trusted baseline

For shared local accounts, remediate every machine in the identified password-reuse group, then change the design to unique secrets. Do not rotate only on the first machine seen.

For domain accounts, verify dependent systems before changing secrets, prepare service update plans, and confirm changes at the authoritative system. During an incident, speed and availability trade-offs must be decided through the response process, not ad-hoc actions by an individual on-call responder.

Rotation evidence should include:

- Account identifier and authoritative system.
- Start time, completion time, and outcome.
- Confirmation that the new secret synced to the right consumers.
- Verification results showing new access complies with policy.
- Status of old sessions and remediation of sources that could keep stealing secrets.

If an endpoint remains under attacker control, deploying new secrets to that same endpoint can recreate the incident.

### 10.4. Incident closure criteria

A proposed set of criteria for organizations using PAM:

1. Affected sources and identities are reasonably identified or contained.
2. Intrusion sources have been remediated per recovery procedures.
3. Privileges, sessions, and rotations have been handled across the actual scope.
4. Related targets were checked rather than only the host that triggered the initial alert.
5. Discovered PAM bypass paths and overly broad privileges have been remediated.
6. Telemetry is confirmed active and monitored for a period chosen by the response team.

Do not use a period of "no new alerts" as the sole criterion if log sources are broken.

## 11. Validation practice without generating real hashes

This exercise uses synthetic data. The goal is to test detection logic and PAM workflows without performing credential theft.

### 11.1. Minimum dataset

Prepare synthetic records with consistent identifiers:

| Sample | Authentication | PAM Grant | Expectation |
|---|---|---|---|
| A | Valid source and target, inside allowed window | Matches account, source, target, time | Do not alert solely for NTLM; still subject to organizational NTLM policy |
| B | Unfamiliar source, out-of-scope target | No match | Create high-priority investigation candidate |
| C | Right account, wrong target host | Grant exists for another host | Do not treat that grant as valid for this event |
| D | New access after revocation timestamp | Grant inactive at event time | Create investigation candidate |
| E | Two local accounts with same name on two hosts | Only one identity granted | Do not join by name alone |
| F | Missing source due to incomplete data | Cannot correlate | Flag missing data and investigate; do not auto-mark valid |
| G | Late-ingested log | Grant was valid when event occurred | Correlate by event time and re-evaluate |
| H | Backup account, source differs from baseline | Exception only for standard source | Do not exempt the entire account |

Each result should retain reasons, input data, and logic version so others can reproduce it.

### 11.2. PAM control acceptance

Separate data validation from system validation:

- **Data:** does the rule distinguish the samples above accurately?
- **Access path:** are machines outside the administrative scope blocked by policy?
- **Privileges:** does the account hold only approved privileges on the exact target?
- **Lifecycle:** do grant, revocation, and rotation have confirmation evidence on target systems?
- **Visibility:** can target authentications be linked back to PAM requests and sessions?

Connectivity tests or privilege changes should only be executed within assigned scope and environment procedures. Synthetic data tests logic, but does not replace evidence that firewalls, brokers, and target systems enforce controls properly.

## 12. Misconceptions to avoid in reports

| Overstated claim | Better-supported phrasing |
|---|---|
| "NTLM means it is definitely PtH" | NTLM authentication occurred; additional evidence is needed to distinguish valid activity from abuse |
| "MFA makes PtH impossible" | MFA protects the integrated path; check other direct authentication paths |
| "A hash is not a password so it is not sensitive" | A hash can be sufficient authentication material over compatible paths |
| "Enabling LAPS eliminates PtH" | Unique local secrets reduce reuse scope; endpoints and domain accounts still need protection |
| "Credential Guard protects all Windows secrets" | Protection scope has limits; consider account types and secret storage locations |
| "Successful rotation means all sessions are terminated" | Separately verify new authentications, old sessions, tokens, and processes |
| "No PAM logs means no administration occurred" | Administration may have bypassed the broker or telemetry may be missing |
| "Same local administrator name means same identity" | Preserve authoritative host and account identifier when correlating |

The core of PtH defense in PAM is managing **authentication material, effective privileges, access paths, and evidence** simultaneously. An identity with narrow scope, short lifetime, and controlled access sources limits impact when secrets are exposed; complete telemetry enables detecting usage outside that scope.
