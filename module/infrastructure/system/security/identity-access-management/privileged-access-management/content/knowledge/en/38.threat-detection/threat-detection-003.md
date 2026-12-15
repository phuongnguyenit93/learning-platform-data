# Pass-the-ticket: detecting unauthorized Kerberos ticket usage in PAM

## 1. Objectives and scope

Pass-the-ticket (PtT) is the use of a stolen Kerberos ticket to authenticate as another identity without knowing their password. MITRE ATT&CK classifies this technique as **T1550.003 — Pass the Ticket**. The stolen ticket may be a ticket-granting ticket (TGT) or a ticket for a specific service. [MITRE ATT&CK: Pass the Ticket](https://attack.mitre.org/techniques/T1550/003/)

In Privileged Access Management (PAM), the key investigative question is: **is this identity being used from the right device, via the right access path, at the right time, and within the approved scope?** A successful authentication only proves the system accepted the authentication material; it does not prove the user presenting it is the authorized account owner.

After this lesson, learners will be able to:

- Distinguish between using a stolen TGT and using a stolen service ticket.
- Identify the data needed to link domain controllers, source hosts, target hosts, and PAM.
- Design conditional detection hypotheses and explain their limitations and false positives.
- Investigate based on evidence to scope affected tickets, accounts, and access sessions.
- Propose PAM measures to reduce ticket theft opportunities and limit impact when a ticket is exposed.

The exercises focus on Active Directory environments using Kerberos. The scenarios, hostnames, accounts, timestamps, and weights below are instructional examples, not detection signatures or default configurations for any specific product.

## 2. Understanding Kerberos authentication material

### 2.1. Key components to know

| Component | Role in authentication | Investigative significance |
|---|---|---|
| Principal | Identity of a user, computer, or service | Normalize identities before joining data |
| KDC | Ticket-issuing component; in AD typically runs on domain controllers | Collect events from all relevant DCs |
| TGT | Ticket used to request service tickets | An exposed TGT can lead to requesting access to many services within the identity's permissions |
| Service ticket | Ticket intended for a target service principal | Verify the service, resource, and actual permissions on the target |
| Session key | Session key accompanying the credential context | Do not equate a network-captured ticket blob with a full usable credential |
| Ticket cache | Where the client holds Kerberos credentials | A point that requires protection on endpoints |
| Authenticator | Message proving the client possesses the session key during authentication | Must be distinguished from the ticket itself |
| SPN | Identifier for a service instance | Map to the service account and resource at the corresponding point in time |

In the Kerberos model, the client holds the ticket along with its copy of the session key. When authenticating to a service, the client presents the ticket and an authenticator protected by the session key. Therefore, "obtaining a ticket" in a PtT context typically means obtaining a usable credential—including the required key material—rather than simply copying an arbitrary encrypted packet. [Microsoft: Session Tickets](https://learn.microsoft.com/en-us/windows/win32/secauthn/session-tickets)

Do not infer that "having a TGT grants admin rights to every machine." Effective permissions still depend on identity, authorization data, ACLs, policies, and how the service processes requests. Risk rises sharply when the ticket belongs to a broadly privileged administrative account or one used across multiple infrastructure tiers.

### 2.2. Two paths for using stolen tickets

```mermaid
sequenceDiagram
    participant P as Legitimate admin device
    participant D as Domain controller / KDC
    participant X as Compromised endpoint
    participant S as Sensitive service
    P->>D: Authenticate and receive TGT
    Note over P,X: Kerberos credential compromised
    alt Credential includes usable TGT
        X->>D: Request service ticket using TGT
        D-->>X: Service ticket if request accepted
        X->>S: Present service ticket and authenticator
    else Credential includes usable service ticket
        X->>S: Use service credential directly
        Note over X,D: May not require a new ticket request at KDC
    end
    S-->>X: Accept or deny per authentication and permissions
```

This diagram illustrates attack hypotheses to locate evidence, not a hands-on procedure for extracting or injecting tickets.

The first branch suggests looking for service ticket requests from unusual machines. The second branch reminds us that monitoring only domain controllers can miss the use of already-held credentials. Both branches require inspecting activity at the target resource.

### 2.3. Why a replay cache does not prevent PtT

Kerberos includes a mechanism to detect replayed authenticators. The replay cache tracks recent authenticators to catch duplicate requests. However, someone holding both the credential and the session key can generate a brand-new authenticator; that differs from replaying an exact captured message. Therefore, "replay cache enabled" cannot be cited as proof that PtT cannot occur. [MIT Kerberos: replay cache](https://web.mit.edu/Kerberos/www/krb5-1.13/doc/basic/rcache_def.html)

Time synchronization helps systems operate and investigate accurately. It does not replace protecting credentials on endpoints.

## 3. Distinguishing closely related techniques

The following terms help frame the right investigative questions. An incident may involve multiple techniques in sequence; the table entries are not mutually exclusive labels.

| Technique | Core material or behavior | Question to clarify |
|---|---|---|
| Pass-the-ticket | Using existing Kerberos credentials under another identity | Where did the credential originate and in what context was it used? |
| Pass-the-hash | Using an NTLM hash to perform NTLM authentication | Was the actual protocol in that access event NTLM or Kerberos? |
| Overpass-the-hash / pass-the-key | Using long-term key material to request Kerberos credentials | Is there new ticket-issuance activity and evidence of key extraction? |
| Golden Ticket | Forging a TGT using key material of the KRBTGT account | Is there evidence of identity infrastructure or KRBTGT key compromise? |
| Silver Ticket | Forging a service ticket using a service account's key material | Which service and which service account key may have been affected? |
| Legitimate SSO | Reusing the rightful principal's credentials within an allowed flow | Do device, session, target, and purpose match policy? |

Using forged tickets can overlap with PtT behavior. However, missing a TGT issuance event is insufficient to label a Golden Ticket, just as seeing no new service ticket request is insufficient to assert a Silver Ticket.

For incident reporting, separate three statements:

1. **Observed:** for example, Kerberos authentication from an unauthorized machine.
2. **Hypothesis:** for example, administrative account credentials may have been used without authorization.
3. **Undetermined:** for example, whether the credential was a stolen ticket or a forged ticket.

This phrasing keeps response decisions anchored to actual evidence.

## 4. Why is PtT a PAM problem?

Consider a hypothetical administrative model:

- Operators use regular accounts for daily work.
- Account `adm.minh` may only be used from administrative workstation `PAW-01`.
- Access to `FS-ADMIN-01` must go through `PAM-GW-01`.
- Administrative privileges are granted via JIT within an approved window.
- PAM sessions link to requester, approver, target, and change record.

If `adm.minh` appears on `WS-23` and then accesses `FS-ADMIN-01` directly, the system has two issues to investigate: the credential may have escaped the administrative boundary, and the network allows bypassing the PAM flow.

You do not need to finish proving PtT before addressing a confirmed access-path violation. Conversely, do not label every out-of-PAM connection as PtT: legacy paths, automated jobs, or unrecorded operational exceptions may exist.

### 4.1. Different PAM controls address different parts

| Control | Main contribution | Limitation to remember |
|---|---|---|
| Vaulting and password rotation | Governs long-term secrets, limits password sharing | Does not prove session credentials have been revoked |
| MFA on PAM entry | Stronger verification at the start of an administrative flow | Does not by default challenge every subsequent Kerberos ticket use |
| Dedicated admin workstations and tiering | Restricts where privileged credentials appear | Must inspect endpoints, accounts, and actual logon paths |
| JIT | Narrows privilege grant duration | Ending a JIT window does not guarantee existing tickets or sessions expire immediately |
| JEA | Restricts allowed administrative actions | Depends on endpoints and services enforcing the restriction model |
| Session broker | Centralizes access paths and ties sessions to operators | Must control direct access paths bypassing the broker |
| Session recording and auditing | Aids tracing actions within managed workflows | Does not cover sessions initiated outside PAM by default |

The goal is to link **real person → privilege request → technical account → source machine → session → resource → action**. Each missing link reduces the ability to explain a privileged identity usage.

## 5. Collecting and interpreting detection telemetry

### 5.1. Domain controller telemetry

Event **4768** relates to TGT requests/issuance and appears on domain controllers. During investigation, capture timestamp, identity, client address, result, and issuing DC. Do not check only one DC if clients can use other DCs. [Microsoft: Event 4768](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-4768)

Event **4769** logs service ticket requests at the KDC, on domain controllers. The Logon GUID field can help link events, though in some cases it is an all-zeros GUID. The Service Name field must be interpreted according to schema and service mapping; do not assume it is always a full SPN. [Microsoft: Event 4769](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-4769)

A successful service ticket request does not prove the client used the ticket, nor does it prove application access succeeded. Look for evidence on the service side.

Do not enforce a rule that "4768 must appear within five minutes before every 4769." A valid TGT can serve many requests across its lifetime. Search windows must reflect ticket policies, work cycles, and log coverage.

### 5.2. Target host telemetry

Event **4624** is generated where the logon session is created, typically the accessed host. During analysis, check target account, authentication package, logon type, source address, and Logon ID. A network logon type 3 does not inherently indicate an attack; source fields may also be empty depending on context. [Microsoft: Event 4624](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-4624)

Event **4672** indicates special privileges were assigned to a new session. It helps assess sensitivity, not prove privileges were used or abused. It can be joined by Logon ID to 4624 on the same host within an appropriate time context. [Microsoft: Event 4672](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-4672)

Add service-level auditing to see actions: which resources were opened, what operations were performed, and what the outcomes were. An accepted logon and a sensitive data read are two events with different meanings.

### 5.3. Source host, network, and PAM telemetry

| Source | Required data | Investigative value |
|---|---|---|
| EDR on source host | Process tree, executing user, credential-region access signs, outbound connections | Links endpoint activity with identity usage |
| EDR on target host | Processes, services, scheduled tasks, and post-logon resource activity | Determines impact and scope |
| Network | Source-destination pair, timestamp, port/service, and observation point | Checks whether traffic used the gateway or went direct |
| PAM | Session ID, target account, operator, target, time, authorization status | Explains whether access fell inside an approved flow |
| CMDB / inventory | Device ID, owner, role, administrative tier | Separates admin workstations from regular user workstations |
| DHCP / VPN / gateway | Historical address and connection-path mappings | Prevents assigning a current IP to the wrong historical machine |
| Change management | Work item, accountable person, timeframe, and exceptions | Tests legitimate-activity hypotheses |

If endpoints are shared or IPs traverse NAT, two addresses do not always correspond to two independent people and machines. Reconstruct device identity at the time of the event rather than relying on the latest mapping table.

If an identity product raises a suspected PtT alert, save both the detector name and raw evidence. Microsoft Defender for Identity has related alert groups; display names can vary across alert schemas. This serves as an investigative input, not a replacement for verifying underlying telemetry. [Microsoft: Defender for Identity alerts](https://learn.microsoft.com/en-us/defender-for-identity/alerts-xdr)

### 5.4. Data quality prerequisites

Before evaluating a rule, check:

1. Necessary auditing is enabled on relevant machine groups and DCs.
2. Logs ship continuously, have adequate retention, and account for latency.
3. Timestamps are normalized to one time zone; keep both event time and ingestion time.
4. Parsers read XML field names, track versions, and do not depend on display column positions.
5. Identities are normalized with domain/realm; prefer SIDs when present.
6. IPv4-mapped IPv6 addresses, gateway addresses, and multi-homed hosts are handled consistently.
7. Raw records remain available to verify joins.

**Missing logs** is a condition requiring data-quality investigation. It differs from **verified absence of activity**.

## 6. Formulating detection hypotheses

### 6.1. Hypothesis A: privileged identity appears on an unauthorized source machine

Condition chain:

- Account is in the privileged inventory at event time.
- Access source is not in the allowed source group for that account and target.
- Kerberos requests or service-side activity align in time.
- No valid exception explains the access path.

This detects **policy-violating identity usage**, which can lead to a PtT hypothesis. It remains valuable even when the credential extraction method is unknown.

Limitations: stale device inventories, new gateways, emergency replacement hosts, or wrong IP mappings can cause false positives.

### 6.2. Hypothesis B: same identity used in two hard-to-reconcile contexts

Example: `adm.minh` is active from a PAW in an approved session while simultaneously initiating connections from a regular user workstation to multiple administrative servers.

Suspicion rises if accompanied by:

- Second source belongs to a tier forbidden for that account.
- Behavior from the second source differs from the approved task scope.
- EDR records suspicious credential-related activity.
- The operator confirms they did not perform that activity.

Concurrency is only a correlation signal. An administrator may hold multiple valid sessions, a broker may open connections from multiple nodes, or an application may use delegation that must be modeled.

### 6.3. Hypothesis C: inconsistent ticket-issuance and service-usage chain

A 4769 from a new source without matching TGT issuance history is a starting point for searching, not a verdict. Expand the search across DCs, timeframes, renewals, trusts, and relevant delegations.

Conversely, Kerberos activity on a target without a recent 4769 may represent valid cached ticket use or stolen service credentials. Inspecting endpoint context and access paths helps distinguish them.

Do not use the absence of 4768/4769 as the sole condition to automatically isolate a machine.

### 6.4. Hypothesis D: sensitive activity following endpoint signals

A higher-investigative-value chain:

```text
Suspicious credential access signal on endpoint
    → Administrative identity appears in anomalous connection
    → Access to resources outside work scope
    → Administrative actions or sensitive changes on target
```

Steps must be linked with sufficiently reliable device, account, and time matches. Do not link two independent alerts merely because they occurred within the same hour.

If an attacker uses credentials directly on a compromised admin workstation, the source may still be in the allowlist. Therefore, detection must also evaluate processes, control sessions, targets, and operations; a source-machine allowlist does not guarantee safety.

## 7. Illustrative correlation logic

### 7.1. Normalized data model

The example below is an instructional schema, not out-of-the-box fields in every SIEM:

```text
KerberosServiceUse:
  event_time, ingest_time
  account_key, source_device_id, source_ip
  target_device_id, service_key
  outcome, evidence_reference

PrivilegedAccessPolicy:
  account_key, valid_from, valid_to
  allowed_sources, allowed_targets, required_route

PamSession:
  session_id, operator_id, account_key
  source_or_gateway_id, target_device_id
  start_time, end_time, approval_state

EndpointSignal:
  device_id, event_time, category, confidence
  process_reference, evidence_reference
```

`KerberosServiceUse` should represent observed or authenticated service activity from an appropriate source. Do not turn every 4769 ticket request into "access succeeded."

`account_key` must avoid merging same-named accounts across two domains. `service_key` must reflect mapping quality rather than guessing an exact SPN from a service account name.

### 7.2. Rule pseudocode

```text
for each observed Kerberos service use:
    policy = lookup policy valid at event_time
    if policy is absent:
        record inventory gap
        continue with separate risk review

    source_context = resolve device identity at event_time
    pam_context = find session matching account, target, route and time
    telemetry_health = evaluate relevant collectors and delay

    reasons = []
    if source_context violates policy:
        reasons += "SOURCE_POLICY_VIOLATION"
    if observed route violates policy:
        reasons += "ROUTE_POLICY_VIOLATION"
    if PAM data is healthy and no matching session after delay allowance:
        reasons += "NO_MATCHING_PAM_SESSION"
    if a related endpoint credential signal exists:
        reasons += "RELATED_ENDPOINT_SIGNAL"
    if activity exceeds approved target or operation scope:
        reasons += "APPROVED_SCOPE_MISMATCH"

    if policy violation exists and independent corroboration exists:
        create investigation candidate with raw evidence references
    else:
        retain context for hunting and data-quality review
```

"Independent corroboration" in this example may be a matching endpoint signal or target-host auditing of unusual actions. Two alerts generated from the same 4769 event are not two independent sources of evidence.

Do not apply a naive PAM anti-join when the PAM collector is unhealthy. If PAM data is unavailable, the state must be `UNKNOWN`, not `NO_SESSION`.

### 7.3. Alert prioritization and action

A team might test these weights in a lab: source violation +3, route violation +3, missing PAM session when data is healthy +2, related endpoint signal +4. This is an illustrative design for testing and must be calibrated with real data.

Scores help order the investigation queue. Containment decisions must weigh confidence, resource sensitivity, operational impact, and specific evidence. Do not treat a high score as confirmation of PtT.

Rules should output explanations: which account, which policy, which source, which evidence, and which data is missing. An alert that cannot explain its join is hard to audit and improve.

## 8. Sample investigation scenario

### 8.1. Context

Lab domain `LAB.EXAMPLE` allows `adm.minh` to administer `FS-ADMIN-01` via PAM from 08:00–08:30. `PAW-01` is the approved source; `WS-23` is a regular workstation.

The table below uses hypothetical UTC-normalized timestamps. Records are stitched from multiple sources rather than coming from a single event.

| Time | Observation | Initial assessment |
|---|---|---|
| 08:00 | PAM opens session S-204 for `adm.minh` from PAW flow | Valid administrative session exists |
| 08:01 | DC-A logs TGT issuance for the account from PAW context | Matches expected flow |
| 08:12 | EDR on `WS-23` reports suspected credential-access behavior | Need to verify process and confidence |
| 08:14 | DC-B logs 4769 for `adm.minh`, source mapped to `WS-23` | Identity appears on out-of-policy source |
| 08:15 | Target host logs Kerberos logon and direct connection from that source | Evidence of service usage bypassing gateway |
| 08:16 | Resource audit logs operations outside approved task | Signs of scope overreach |
| 08:18 | Operator confirms using only PAW via PAM | Adds human statement; store alongside technical evidence |

Appropriate initial conclusion: **suspected unauthorized use of administrative account Kerberos credentials**, high investigation priority. Insufficient grounds to assert ticket type, extraction method, or ticket forgery.

### 8.2. Follow-up checks

1. Verify IP-to-device mapping for `WS-23` at 08:14 rather than relying on current IP.
2. Cross-check collectors, raw XML, and timestamps across DC-A, DC-B, and target host.
3. Determine which service 4769 targeted and which resource that service maps to.
4. Link target session to resource audit using meaningful same-host correlation keys.
5. Check whether the EDR signal directly links to the access chain or is background noise.
6. Check PAM for backup gateway nodes, delegations, or automated tasks not yet modeled.
7. Expand the search across accounts, source hosts, and other targets within the incident window.

Operator confirmation that they did not perform the action raises suspicion, but does not by itself prove credentials were stolen. Shared accounts or incomplete operational logs can make human statements insufficient to distinguish actors.

### 8.3. Variants requiring search adjustments

If there is no recent 4769 yet target audits still show Kerberos from `WS-23`, do not discard the hypothesis. Check for existing service credential reuse, valid caching, missing logs, and delegation flows.

If all activity originates from `PAW-01`, do not close the alert just because the source is valid. Check whether the PAW is compromised, the session hijacked, processes appropriate, and operations aligned with the task.

## 9. Observation practice using read-only commands

Run only within authorized labs or assigned investigation hosts. The commands below are for viewing information; they do not extract session keys, export credentials, or inject tickets.

### 9.1. Inspecting tickets in the current session

```powershell
klist
klist tgt
```

On Windows, `klist` lists tickets in the cache of the corresponding session context; `klist tgt` displays TGT details. Record client, server, times, and flags needed for investigation. Results from the current session do not represent all sessions on the host. [Microsoft: klist](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/klist)

Do not share outputs containing sensitive details on broad channels. Ticket metadata also reveals accounts, service names, and environment structure.

### 9.2. Reading logon events on a target host

Example run directly on a target host with granted log-read permissions:

```powershell
$investigationStart = (Get-Date).AddMinutes(-30)

Get-WinEvent -FilterHashtable @{
    LogName   = 'Security'
    Id        = 4624
    StartTime = $investigationStart
} | ForEach-Object {
    $eventXml = [xml]$_.ToXml()
    $fields = @{}
    foreach ($item in $eventXml.Event.EventData.Data) {
        $fields[[string]$item.Name] = [string]$item.'#text'
    }

    [pscustomobject]@{
        TimeCreated           = $_.TimeCreated
        Computer              = $_.MachineName
        RecordId              = $_.RecordId
        Account               = $fields['TargetUserName']
        Domain                = $fields['TargetDomainName']
        AuthenticationPackage = $fields['AuthenticationPackageName']
        LogonType             = $fields['LogonType']
        SourceIp              = $fields['IpAddress']
        TargetLogonId         = $fields['TargetLogonId']
        LogonGuid             = $fields['LogonGuid']
    }
}
```

This is a short observational query to understand data fields, not a SIEM rule. The 30-minute window is illustrative; adjust to incident scope. Some fields may be empty, and log-reading errors must be recorded rather than interpreted as no activity.

When searching 4768/4769, use collected DC logs and appropriate analyzers. Do not run local logon queries and assume you observed the entire domain.

## 10. Triage and evidence preservation

### 10.1. Questions in priority order

1. **Was there actual activity at the target?** Separate ticket requests, successful authentication, and resource operations.
2. **What privileges did the identity hold at that time?** Examine resource permissions, groups, roles, and temporary grants.
3. **How certain is the source attribution?** Verify DHCP, VPN, gateway, multi-homing, and mapping intervals.
4. **Was the flow authorized?** Compare source, gateway, target, and approval window.
5. **Are there independent endpoint indicators or impacts?** Review processes, target audits, and sensitive changes.
6. **Is log coverage sufficient to support conclusions?** Explicitly state missing DCs, hosts, or timeframes.
7. **How far should scope expand?** Search by identity, device, service, and administrative relationships.

Do not start by searching for a single attack tool name and ignoring all other activity. Credential misuse can exist without any familiar tool name.

### 10.2. Minimum evidence record

Preserve raw events, source, Record ID, timestamps, collector, and alert references. For files collected under investigative procedures, record collector identity, time, storage location, and checksum to detect tampering.

Save the rule version, PAM policy, and inventory snapshot used in the join. If an account is added to an allowlist after the incident, the report must still explain the policy as it stood at access time.

Keep credential material out of routine reports. Tickets or dumps may remain usable secrets; collect them only under proper authorization and dedicated procedures with matching access controls.

## 11. Responding to suspected or confirmed unauthorized ticket use

### 11.1. Blocking usage paths and containing affected hosts

Prioritize according to risk and the response plan: restrict source connections to sensitive resources, isolate suspected compromised endpoints, block PAM bypass paths, and terminate related sessions in session management.

Stopping a session in the PAM UI does not prove direct out-of-PAM connections were closed. Check at the gateway, target host, and serving services.

In situations with immediate harm risk, containment may need to occur before all evidence is gathered. Document decisions, timestamps, and impacts on investigative visibility.

### 11.2. Handling accounts and credential forms

Changing passwords or locking accounts may be part of the plan, but do not treat them as guaranteeing immediate invalidation of all existing TGTs, service tickets, and established sessions. Separately check account state, remaining credentials, service-side sessions, and network paths.

Purging the cache on one host only affects that cleared context; it does not prove copies stolen to another host have disappeared. Similarly, ticket expiration does not mean all existing application connections automatically close right away.

For service accounts, identify dependencies before rotating keys or restarting services. Afterward, verify operational health and verify old credentials can no longer be reused under authorized test scenarios.

Do not automatically reset KRBTGT for every PtT alert. Suspected KRBTGT key compromise or forged tickets require dedicated AD recovery workflows accounting for replication, scope, and operational impact.

### 11.3. Eliminating root causes and verifying recovery

Investigate why credentials appeared in an inappropriate location: admin accounts logging onto regular machines, compromised endpoints, risky delegation flows, exposed service secrets, or shared admin paths.

After remediation, verify:

- Source hosts were remediated per procedure and show no remaining signs of unauthorized control.
- Out-of-policy access paths are blocked at enforcement points.
- Affected credentials and related sessions have been addressed.
- Legitimate PAM access still works with full auditing.
- Anomalous activity ceases across the defined observation window.
- Data gaps or conclusion limits are documented in the record.

Do not close an incident merely because a password changed or one alert was marked resolved.

## 12. Reducing risk through PAM and endpoint design

### 12.1. Reducing where privileged credentials can appear

Use dedicated administrative accounts, dedicated admin workstations, and access tiering. Block high-tier account logons on lower-tier machines where policy is enforced, rather than only writing usage guidelines.

Review broadly privileged service accounts, automated jobs, and delegation. Limit unnecessary credential forwarding; define owners, allowed execution hosts, and targets for every service identity.

If a broker exists, govern both sides: who can open sessions into the broker and which resources the broker can reach. The broker is a sensitive component requiring monitoring, not just a connection aggregator.

### 12.2. Protecting credentials at the OS layer

Credential Guard uses VBS to isolate and protect certain secrets, including TGTs, helping reduce credential theft risk. Verify enforcement status and compatibility in your environment; do not assume every ticket type, application, or machine receives identical protection. [Microsoft: Credential Guard](https://learn.microsoft.com/en-us/windows/security/identity-protection/credential-guard/)

Combine endpoint protection, reduced local admin rights, patching, and application control. A compromised endpoint can still pose risk through legitimate sessions even when extraction of certain secrets is restricted.

Protected Users and authentication policies/silos can add restrictions for suitable accounts. Test authentication requirements, delegation, and applications before rollout. Microsoft notes not to place service accounts and computer accounts in Protected Users. [Microsoft: Configure protected accounts](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/how-to-configure-protected-accounts)

### 12.3. Narrowing exposure duration and blast radius

Design JIT/JEA around specific tasks. Grant lifetime, ticket lifetime, and application session lifetime are distinct concepts; privilege termination plans must account for all three.

Choose ticket lifetimes based on risk and operational dependencies. Do not treat one fixed number as a universal answer, nor assume strong encryption algorithms prevent using an already-compromised credential.

Enforce mandatory admin paths via network controls and target configuration. If regular workstations can still connect directly to sensitive administrative services, PAM monitoring visibility will continue to have gaps.

## 13. Analysis exercise and completion criteria

### 13.1. Synthetic dataset

```text
A. 09:00  PAM opens session for adm.ha → DB-01, source PAW-02.
B. 09:04  DC logs 4769 for adm.ha from source verified as WS-18.
C. 09:05  DB-01 logs Kerberos network logon from WS-18.
D. 09:06  Application audit logs admin operation outside approved scope.
E. EDR collector on WS-18 stopped sending data at 08:50.
F. No 4768 found in DC logs over the last 15 minutes.
```

Tasks:

1. Write an interim conclusion without exceeding the evidence.
2. Identify two policy violations and at least three missing pieces of information.
3. Explain why F does not confirm PtT or Golden Ticket.
4. Identify containment actions to evaluate along with operational impacts.
5. Propose one PAM improvement and one data-quality improvement.

### 13.2. Analysis guidance

An appropriate conclusion is: "Observed an administrative account accessing outside its approved source and workflow, accompanied by out-of-scope operations; suspected unauthorized credential use. Method of credential acquisition or creation is undetermined."

Missing details to gather include account-to-service mappings, log coverage and retention across all relevant DCs, ticket policy, gateway/delegation exceptions, target operation details, and the cause of EDR telemetry loss.

Loss of EDR telemetry is a visibility gap, not proof of a clean machine. Absence of 4768 in 15 minutes does not rule out a TGT issued earlier, on another DC, or delayed in log ingestion.

You can evaluate restricting the source to DB-01 and terminating the out-of-policy session while coordinating with system owners to avoid unnecessary disruption. You do not need to assume a confirmed specific tool family to evaluate handling an already-evidenced access violation.

### 13.3. Completion criteria

Learners meet expectations when they can explain: how a ticket differs from a session key; why successful authentication can still be unauthorized use; which logs record ticket issuance versus prove actions; how PAM context raises confidence; and why recovery must address endpoints, accounts, credentials, sessions, and network paths together.

The practical deliverable should include a sourced timeline, a detection hypothesis with clear boundaries, a scoped response plan, and a recovery verification check. Creating or using stolen tickets is not required to complete this exercise.
