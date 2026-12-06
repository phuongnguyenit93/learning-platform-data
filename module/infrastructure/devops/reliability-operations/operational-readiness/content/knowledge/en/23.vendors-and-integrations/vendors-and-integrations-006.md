# Defining Emergency Support Routes and Required Information

When a dependency or vendor service suffers an incident, the operations team needs to know whom to contact, through which channel, at what severity level, and what information to supply so the request is accepted quickly. A generic email address or hotline number does not prove support readiness. Support routes must align with contracts, coverage hours, severities, entitlements, active services, and contact authorization. The initial information packet must also suffice for the vendor to identify the tenant/account, region, timestamp, symptoms, impact, and technical evidence without back-and-forth delays.

Defining emergency support routes is the process of establishing a clear path from the incident detector to the right internal teams, service owners, vendor support, and decision authorities. The procedure must specify trigger conditions, escalation order, communication channels, contractual response targets, case-opening steps, update cadences, and escalation procedures when a vendor fails to respond. Outbound information must be structured, sanitized of sensitive data, and linked to the internal incident record.

In module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, this topic evaluates service operability when relying on external dependencies. `SERVICE_NAME` describes assessing pre-production readiness from ownership, SLIs/SLOs, capacity, alerting, and runbooks to incident response; `SERVICE_NAME_DESCRIBE` emphasizes evidence-based ORR decisions for safe deployment and handover. Consequently, service owners must prove on-call responders can mobilize the right internal teams and vendors while sharing useful data within security and privacy boundaries.

## Objectives of an emergency support route

A well-designed support route achieves the following objectives:

- **Reachability:** on-call responders can reach the right contact during required coverage hours.
- **Correct routing:** requests reach the team accountable for the specific product, region, account, and incident class.
- **Contract awareness:** case openers know the support tier, severity definitions, response times, and entitlement terms.
- **Actionable context:** the vendor receives enough information to begin triage and investigation immediately.
- **Continuity:** cases are tracked across shift handovers with an internal owner rather than depending on one individual.
- **Escalation:** clear escalation paths exist when responses lag, impact grows, or recovery targets are threatened.
- **Evidence and audit:** communications, decisions, attachments, and contact timestamps are captured in the incident record.
- **Data protection:** only necessary data is shared through approved channels with authorized recipients.

Vendor support routes are part of internal incident response, not a replacement for service ownership. While the vendor may be responsible for restoring their platform, the service owner remains accountable for assessing user impact, coordinating workarounds, protecting data, and deciding when to restore traffic.

## Distinguishing support routes

Not every incident warrants calling a vendor. Teams must determine whether the fault lies in an internal service, a managed dependency, an external provider, or a combination of components.

| Route | When to use | Primary accountable role |
|---|---|---|
| Service on-call | Symptoms inside an application or component owned by the team | Service primary on-call |
| Platform/domain on-call | Shared cloud accounts, clusters, networks, database platforms, identity, or observability | Platform domain owner |
| Security response | Suspected compromise, credential exposure, unauthorized access, or audit tampering | Security on-call per incident policy |
| Vendor support | Faults in vendor-operated products/services or requiring vendor privileges | Internal vendor case owner |
| Account/customer success route | Entitlement, quota, billing, account lockouts, or commercial coordination | Account owner or vendor manager |
| Executive escalation | Severe, prolonged impact requiring organizational resources or executive decisions | Service owner, duty manager, or leadership per policy |

An incident may require multiple routes simultaneously. For example, if an API fails due to a managed database outage: service on-call confirms impact and retains incident ownership; the DBA/platform team checks configuration and connectivity; vendor support investigates the control plane or underlying infrastructure they manage. Never wait for a vendor reply before executing internal mitigations within your control.

### Internal support routing must precede vendor escalation

Before opening a case, establish who confirms that the dependency is genuinely involved and who is authorized to represent the organization to the vendor. This prevents multiple engineers from opening duplicate cases, sending inconsistent data, or making unauthorized commitments to the vendor.

Minimum internal flow to define:

1. Primary on-call receives the page and opens an incident record.
2. Technical lead or domain owner confirms the suspected dependency and blast radius.
3. Vendor case owner checks the service plan, account, support entitlement, and contact route.
4. Incident commander (IC) or service owner determines escalation severity per impact and policy.
5. An authorized representative opens the case, supplies evidence, and maintains vendor liaison.
6. The scribe links the vendor case ID, timestamps, responses, and decisions to the incident record.

During critical incidents, steps may execute in parallel to save time. Runbooks should empower the primary responder or IC to activate the vendor route when criteria are met rather than introducing unnecessary approval queues. However, account representation authority and data-sharing permissions must be pre-defined.

## Cataloging vendors and support entitlements

Support routes are trustworthy only when vendor records stay current and match live services. The vendor inventory should link directly to the dependency inventory and service catalog.

### Information to store per vendor

| Field | Details to specify |
|---|---|
| Vendor/legal entity | Provider name and contracting legal entity |
| Product/service | Product, edition, module, or service in use |
| Internal owner | Relationship manager and technical owner |
| Account identifiers | Shareable customer/account/tenant/project/subscription IDs |
| Contract reference | Contracts, order forms, support plans, and addenda |
| Entitlement | Support tier, case limits, phone/chat rights, premium support, or TAM if included |
| Coverage hours | 24/7, business hours, regional hours, holidays, and timezone |
| Severity mapping | Vendor severity taxonomy and escalation criteria |
| Response targets | Initial response targets per contract/plan |
| Contact channels | Portals, hotlines, email, support chat, or account escalation |
| Escalation contacts | Support managers, duty managers, account teams, or executive routes |
| Data handling | Permitted data types, processing regions, and approved transfer channels |
| Renewal/expiry | Renewal, expiration, entitlement change, or contract contact dates |
| Last verified | Most recent date routes, phone numbers, and case submission rights were tested |

Never store passwords, API keys, secrets, or full payment details in the vendor inventory. Account IDs and contract references can be sensitive; enforce role-based access control. Credentials for logging into support portals must be managed in an approved identity/secret system.

### Verifying entitlements before incidents occur

Service owners must know which support plan covers their service and which accounts, products, and regions fall under it. Organizations often hold multiple accounts or subscriptions with differing support levels. Never assume one account's premium plan automatically covers every project.

Verify:

- Contracts and support plans are active.
- The active product/edition/region is covered.
- On-call responders or case owners hold permissions to open and track cases.
- High-severity cases qualify for hotlines/phone bridges versus portal-only access.
- Response targets measure initial response versus time to resolution.
- Whether diagnostics or temporary access are prerequisites for support.
- Any case count caps, maintenance windows, or exclusions.
- Account verification or authorized-contact requirements.

Response targets are not resolution commitments unless explicitly stated in the contract. Record initial response, update cadence, workaround targets, and resolution commitments separately where available. Never promise stakeholders a vendor fix timeline based solely on initial response targets.

### Internal severity versus vendor severity

Internal severity reflects impact on services and users; vendor severity may use a different taxonomy. Pre-build a mapping with clear criteria and confirming authorities.

| Sample internal severity | Situation | Requested vendor severity | Action |
|---|---|---|---|
| Critical / SEV-1 | Widespread core service disruption, data loss, or severe security risk | Highest vendor tier; use hotline/urgent route if entitled | Open case immediately, call emergency channel, request incident coordination and regular updates |
| High / SEV-2 | Key functions degraded, rapid SLO burn, limited workarounds | Severity matching service impact | Open priority case, supply evidence, request owner and checkpoints |
| Moderate / SEV-3 | Limited impact, workaround exists, within service objectives | Standard/normal per vendor taxonomy | Portal case or appropriate support channel; track on schedule |
| Low / SEV-4 | Questions, minor bugs, or informational requests without urgency | Low/informational tier | Standard ticket or account support |

This is only a sample mapping. Use your actual vendor's severity names and criteria. If the vendor lacks a direct equivalent, document the closest tier and instruct the case owner to confirm priority. Never downgrade internal severity simply because a vendor classifies it lower; preserve internal severity based on real impact and escalate separately if necessary.

## Designing emergency contact routes

A contact matrix must show on-call responders the primary channel, backup channel, support hours, and required preparation. This information must remain accessible even if SSO, corporate email, or primary systems fail as part of the incident scenario.

### Common contact channels

| Channel | Advantages | Limitations and notes |
|---|---|---|
| Support portal | Provides case ID, history, attachments, and status | May require SSO/entitlement; not always fastest for SEV-1 |
| Emergency hotline | Fast direct human intake | Requires correct account/plan, timezone, language, and caller verification |
| Support chat | Quick exchange and sharing of links/references | Transcripts or summaries must be saved to the incident record |
| Email support | Suitable for non-urgent threads or documents | May be slow; avoid unapproved sensitive data |
| Account manager/TAM | Relationship coordination, escalation, and locating specialists | Does not replace official case channels unless contracted |
| Vendor status page | Check publicly announced incidents | May be incomplete or omit tenant-specific issues |
| Dedicated incident bridge | Multi-party coordination during major incidents | Requires a facilitator, participation rights, and data-sharing rules |

### Contact matrix

Each vendor needs a contact matrix specifying:

- Primary channel by severity and request type.
- After-hours emergency channel.
- Verified support portal URL or internal entry point.
- Hotline and country codes where permitted to store.
- Authorized contacts and caller verification methods.
- Account/tenant references to supply.
- Support hours and timezones.
- Backup contacts if primary channels fail.
- Account manager/TAM or escalation manager.
- Process to open a bridge or invite the vendor to an incident channel.
- Internal owner accountable for the case.

Never put unverified phone numbers or contact addresses in runbooks. Test contacts periodically and after every contract renewal or amendment. If details exist only in one employee's inbox, emergency support capability is unassured.

### Contact paths must have fallbacks

Primary channels can fail alongside the broken dependency. For example, the support portal may rely on the vendor's failing identity provider; corporate email may be down; a hotline may not support the affected region. Define at least one approved alternative path and how to verify identity through it.

Fallbacks may include entitled hotlines, account escalation, alternate portal identities, or vendor duty manager workflows. Never use personal accounts, social media, or unapproved channels to transmit production data. If an emergency fallback is used, share minimal information and transfer full records back to the primary incident record afterward.

## When to open a case or call the vendor?

Not every anomalous metric justifies opening a vendor case. Base the decision on dependency evidence, impact, urgency, internal remediation options, and organizational control boundaries.

Common triggers include:

- A vendor dependency is unavailable or degraded and impacts user journeys.
- Error rates, latency, availability, or queue age threaten SLOs due to a dependency.
- Vendor control planes, APIs, regions, or shared services show failure signs.
- Replication, backups, storage, or managed databases fail beyond internal recovery scope.
- Security advisories or compromise indicators affecting the vendor/product.
- Quotas, rate limits, certificates, entitlements, or account locks block critical functions.
- Unplanned vendor changes or maintenance impact production.
- The team needs vendor-privileged actions, such as inspecting managed infrastructure or restoring the control plane.
- Need to preserve evidence or confirm incident scope from the provider.

Before opening a case, check what the team can safely inspect: status pages, health endpoints, request IDs, error codes, regions, timestamps, and recent changes. Never delay escalation when impact is severe or response windows are tight; open the case early with initial facts and attach deeper evidence afterward.

### Rule against waiting for full root cause

Emergency cases can start as soon as the team confirms symptoms and the suspected dependency, even before root cause is proven. Clearly distinguish confirmed facts from active hypotheses. Avoid asserting the vendor caused the incident based solely on timing correlation with a status page or single API error.

### When not to open a vendor case

- Signals have no impact and remain within normal operating thresholds.
- Errors are confirmed to originate in internal configs or code and can be fixed safely internally.
- Billing/account inquiries accidentally routed to technical support.
- Duplicate cases already exist without new information; update the existing case instead.
- Lacking authorization to share details or relevant account/service details remain unidentified.

These situations may still warrant internal tickets, watch items, or account support requests along the right route. Never use "missing root cause" to delay a case with real production impact.

## Information packet to supply to the vendor

A solid information packet enables support engineers to grasp the incident without repeatedly asking basic questions. Lead with a concise summary, attach detailed evidence, and separate facts from hypotheses.

### 1. Service identification and entitlement

- Customer/organization name per contract.
- Account, tenant, subscription, project, or support contract reference.
- Product, edition, service plan, and active features.
- Affected region, zone, endpoint, or cluster.
- Environment: production, staging, or other.
- Service/component and version if known.
- Authorized contact, callback route, and timezone.
- Related prior case IDs or incident/vendor references.

Send only necessary identifiers through approved channels. Never send passwords, API tokens, private keys, secrets, session cookies, or full payment details to prove entitlement.

### 2. Impact summary

Describe:

- What is broken or degraded.
- Onset time and detection time.
- Affected user journeys, APIs, tenants, regions, or user cohorts.
- Percentage or count of affected requests/transactions if available.
- Impacted SLIs/SLOs and error budget burn if calculated.
- Confirmed scope versus unknown scope.
- Active workarounds, disabled features, and residual risks.
- Internal severity level and why immediate vendor assistance is required.

Avoid writing just "service down." Better example: "Since 10:14 UTC, orders-api in region-a has received timeouts calling the managed database; checkout success dropped from a 99.8% baseline to 71% over a 10-minute window; region-b shows no impact; read-only order history remains operational."

### 3. Observed symptoms and errors

Gather:

- Sanitized error messages and error codes.
- Request/correlation IDs, trace IDs, or vendor operation IDs.
- HTTP statuses, protocol errors, or database error classes.
- Duration, frequency, and error patterns.
- Affected endpoints, API operations, resource IDs, or components.
- Metrics/graphs showing time windows and timezones.
- Logs/traces redacted of sensitive data.
- Synthetic test or health check results.
- Cross-client or cross-region test results if available.

Share representative samples rather than millions of log lines. If large captures are needed, ask the vendor about secure upload methods, size limits, retention, and access controls.

### 4. Recent change context

List potentially relevant changes:

- Release/build/artifact versions.
- Config, feature flag, IAM/policy, or certificate changes.
- Network/DNS/routing changes.
- Database schema, migration, index, or replication changes.
- Quota/limit, scaling, capacity, or maintenance events.
- Announced vendor-side changes or support notices.
- Change timestamps and rollback outcomes if attempted.

Distinguish confirmed changes from hypotheses. Do not attach full diffs containing secrets or unrelated internal details.

### 5. Steps taken and outcomes

Vendors need to know what the team already checked to avoid repeating work:

- Health/status checks and execution timestamps.
- Connectivity, DNS, TLS, authentication, or API tests.
- Checks from alternate regions/zones.
- Failovers, retries, scaling, rollbacks, or traffic shifts performed.
- Temporary changes currently active.
- Before/after results of actions.
- Hypotheses already ruled out.
- Conditions halting further internal actions or requiring vendor intervention.

Document actors and timestamps. If any action changed production state, link the relevant change/incident record and approvals.

### 6. Specific requests to the vendor

Avoid asking merely "please investigate." State concrete questions or actions needed from the vendor:

- Confirm whether a known incident affects the service/region/control plane.
- Inspect specific request IDs or operation IDs.
- Verify quotas, throttling, storage, replication, or backend health.
- Confirm vendor-side maintenance, deployments, or changes.
- Provide supported workarounds and their associated risks.
- Confirm whether additional diagnostics are needed.
- Provide an incident bridge or technical owner for high-severity cases.
- Provide the next update time and escalation criteria.

Clear questions help the vendor route to the right specialist team and help the IC judge whether responses resolve the issue.

## Structure of the vendor incident packet

Prepare a standardized packet usable across portals, hotlines, or approved emails. Lead with a brief summary and list evidence references; not all files must be uploaded upfront.

| Section | Content |
|---|---|
| Header | Internal incident ID, requested vendor severity, opened UTC time, internal owner |
| Customer/account | Contract/account/tenant reference and authorized contact |
| Product scope | Product, edition, region, resource, and environment |
| Impact summary | User journey, blast radius, SLIs/SLOs, and business impact |
| Timeline | Detection, first impact, changes, actions, and escalation |
| Symptoms | Error codes, request IDs, sample traces, and metrics |
| Recent changes | Relevant release/config/network/data/vendor events |
| Troubleshooting | Tests run, results, and ruled-out hypotheses |
| Workaround | Current mitigation, limits, and risks |
| Ask | Specific questions, required support, and expected response level |
| Evidence links | Access-controlled links to dashboards/logs/traces |
| Data handling | Data classification, redaction, and secure upload reference |
| Next checkpoint | Tracker, next update time, and escalation triggers |

### Sample case opening summary

A support request can follow this structure:

    Subject: [SEV-1] Production impact on product/service in region
    Internal incident: INC-ID
    Customer/account reference: approved-account-id
    Product/plan: product-and-support-plan
    Environment: Production
    First observed: UTC timestamp
    Current impact: user journey, scope, rate and affected region
    Symptoms: error codes, request IDs and representative examples
    Recent changes: release/config/network changes with timestamps
    Checks performed: test, result and evidence reference
    Mitigation: current workaround and remaining risk
    Request to vendor:
      1. Confirm known incident or backend degradation for this region/resource.
      2. Investigate the supplied operation/request identifiers.
      3. Provide supported mitigation and next update time.
    Internal owner: name/team and callback route
    Next checkpoint: UTC timestamp

Never enter placeholders or fabricated data into live cases. If a field is unknown, write "unknown" with an expected update time; never guess account IDs, severities, or root causes.

## Protecting data when sending diagnostics

Logs and traces can contain emails, IPs, user IDs, payloads, query parameters, access tokens, session IDs, or transaction data. Vendor support is not automatically authorized to receive raw production data. Before sharing, determine purpose, data classes, recipients, channels, and minimum scope.

### Data minimization principles

- Share only samples relevant to the symptoms and investigation window.
- Redact secrets, tokens, passwords, cookies, private keys, and credentials.
- Mask or pseudonymize user identifiers when the vendor does not need real identities.
- Strip irrelevant payloads and fields.
- Use request IDs/correlation IDs instead of full request bodies when sufficient for tracing.
- Bound record counts, file sizes, and log time ranges.
- Never send production database dumps without explicit approval and protective controls.
- Use organization-approved secure uploads/portals, never public links.

### Pre-upload checks

Senders must confirm:

1. Are the vendor and support team authorized to receive this data class per contract/policy?
2. Is the upload channel encrypted, authenticated, and access-restricted?
3. Does the file contain secrets, PII, payment data, or customer data?
4. Does redaction preserve the technical facts needed to investigate?
5. Do file metadata or filenames reveal sensitive information?
6. Can a smaller sample or query fingerprint suffice instead?
7. Are retention/deletion windows and link revocation defined post-closure?

If sharing authority is unclear, consult Security/Privacy/Legal per incident policy. During severe incidents, open the case immediately using the sanitized summary and request IDs, then transmit deeper diagnostics via secure channels once approved. Never delay notifying a vendor of an outage while waiting to scrub massive logs.

### Chain of custody and evidence

For security incidents or data disputes, retain original artifacts in an access-restricted internal evidence store. Record hashes, export timestamps, exporters, tools, and redaction steps if policy requires. Only approved redacted copies go to the vendor; log exactly which files were sent, to whom, when, and under which case ID.

Never edit original artifacts to clean them up. Generate a separate redacted sharing copy while preserving internal mappings/references per policy. If the vendor requests additional data, record the purpose and approval before sending.

## Case opening and vendor coordination workflow

A clear workflow prevents cases from stalling after the portal reports "submitted."

### Step 1: Confirm impact and dependency

Primary on-call confirms symptoms, service, region, user journey, and SLIs/SLOs. Technical lead inspects the dependency map, request/trace IDs, and recent changes. If cause remains uncertain, record hypotheses and confidence levels.

### Step 2: Determine route and entitlement

Vendor case owner checks the contact matrix, support plan, coverage hours, severity mapping, and authorized contacts. For SEV-1/SEV-2, use contracted emergency channels when criteria are met. Avoid standard email when plans designate dedicated hotlines or portals.

### Step 3: Open the case and record references

Send the summary and minimal identifiers. Log the vendor case ID, submission timestamp, channel, vendor severity, assignee, and response target. Link the case to the internal incident ID.

### Step 4: Establish update cadence

Ask the vendor to confirm an owner, next update time, requested evidence, and escalation criteria. Internally, set checkpoints matching severity and incident policy. While awaiting vendor conclusions, continue updating internal impact and mitigations.

### Step 5: Parallel investigation and action tracking

Technical lead continues inspecting internal layers; vendor investigates components under their control. Every action gets an owner, deadline, expected outcome, and evidence. Prevent multiple teams from making conflicting changes simultaneously.

### Step 6: Escalate when needed

If no response arrives within the response target, impact widens, the vendor fails to assign a technical owner, or workarounds prove insufficient, trigger the escalation path. Log timestamps, contacts reached, outcomes, and next steps. Missed response targets trigger escalation, though they do not automatically prove contractual breach—breach determinations rest with contract owners/Legal.

### Step 7: Verify workarounds and recovery

Never apply vendor-proposed workarounds without understanding impacts on data, security, consistency, and rollback. Service owner/IC confirms authority, technical lead evaluates preconditions, and executors log outcomes. Even after the vendor declares resolved, verify internal SLIs/SLOs, business flows, and data integrity.

### Step 8: Close the case and archive records

Record resolution summaries, confirmed root causes, workarounds/fixes, recovery timestamps, open actions, and vendor follow-ups. Closing a vendor case does not automatically close the internal incident. Transfer remaining tasks to problem/change records with owners and deadlines.

## Case tracking and escalation when vendors are unresponsive

Vendor cases need one accountable internal owner tracking status, checkpoints, contacts, and follow-up requests even when multiple engineers investigate; the IC retains overall incident command.

### Case states to track

| State | Meaning | Required action |
|---|---|---|
| Draft | Preparing information | Verify scope, entitlement, and data handling |
| Submitted | Case sent | Record case ID and verify delivery |
| Acknowledged | Vendor confirmed receipt | Log owner, severity, response target, and next update |
| Investigating | Vendor investigating | Track evidence requests and internal updates |
| Waiting on customer | Vendor awaiting organizational input | Assign owner, deadline, and reply via secure channel |
| Mitigation proposed | Vendor suggests workaround | Assess risk, approval, testing, and rollback |
| Monitoring | Change applied; observing | Check SLIs/SLOs, data integrity, and recurrence |
| Resolved | Vendor confirms fix | Verify internally and log resolution evidence |
| Closed | Case ended per vendor process | Archive records and remaining follow-ups |
| Escalated | Moved up escalation tiers | Track recipient, deadline, and escalation outcome |

### Escalation conditions

Trigger escalation when one or more conditions occur:

- No acknowledgement received within the response target or internal deadline.
- Vendor fails to provide a technical owner or next update time.
- Vendor severity understates internal impact with no alternative path.
- Impact spreads, SLO burn accelerates, or RTO faces breach.
- Proposed workarounds are unsafe or unfeasible.
- Case bounces repeatedly between queues without progress.
- Vendor requests data beyond authorized sharing bounds.
- Security/privacy/data-impact indicators require dedicated escalation.
- Recurring incidents or multi-customer/account/region impact.

### Escalation tiers

1. **Support queue/engineer:** initial intake and triage.
2. **Vendor duty manager/technical lead:** when progress stalls, ownership is missing, or cross-team coordination is needed.
3. **Account manager/TAM/support manager:** when prioritization, entitlement resolution, or organizational coordination is needed.
4. **Vendor incident leadership/executive route:** when severe, prolonged impact requires senior resource decisions.
5. **Contract/commercial/legal route:** when evaluating obligations, service credits, formal notices, or contractual disputes.

Do not skip tiers if the contract prescribes a sequence, unless emergency rules allow it. During SEV-1 incidents, multiple tiers may engage in parallel per policy. Specify who holds escalation authority and who retains internal incident ownership.

### Unresponsive vendor or unavailable portal

If primary channels fail:

- Use verified fallback contacts.
- Log timestamps and outcomes of every channel attempt.
- Check the vendor status page or published incident advisories.
- Contact account/TAM/duty manager via approved routes.
- Sustain internal workarounds and data protections.
- Escalate to the service owner/duty manager if response delays threaten RTO/SLOs.
- Explicitly note vendor dependency and residual risk in incident updates.

Never assume a green status page means your tenant is unaffected, nor assume vendor silence means they are actively fixing it. Obtain acknowledgement or confirmation from an accountable contact.

## Coordinating vendor-proposed workarounds and changes

Vendors may suggest switching endpoints, restarting managed components, rotating credentials, failing over regions, raising quotas, or running diagnostic commands. These actions can impact production and data.

Before executing, determine:

- Who holds approval authority inside the organization?
- Which components, regions, tenants, and user journeys are affected?
- Are data consistency, encryption, access, networking, or compliance impacted?
- Are appropriate backups/snapshots or recovery points ready?
- Is rollback possible? If not, what is the forward-recovery plan?
- Is a maintenance window or traffic drain needed?
- Can it be tested in staging/canary or narrow scope first?
- What are the stop conditions and post-change validations?
- Who logs commands, operation IDs, timestamps, and outcomes?

Vendor support does not automatically hold authority to alter customer accounts. Support permissions, remote sessions, or temporary roles must be granted strictly by policy, scope, and duration. Immediately revoke access and review audit logs after the session ends.

### Do not confuse workarounds with resolution

Workarounds may restore partial functionality while leaving backlogs, pending records, or risks. Document the service's degraded state, remaining limits, acceptable duration, and long-term remediation actions. Declare resolved only when internal criteria pass—not merely when the vendor closes their alert.

## Managing communications and status updates

The vendor case owner should stay synchronized with the IC and communications lead. Technical updates sent to vendors can be more detailed than customer communications, yet both must rely on verified facts.

Every vendor update should state:

- Internal incident ID and vendor case ID.
- Current severity/priority and rationale for any change.
- Updated impact, confirmed scope, and unknowns.
- Actions executed and observed outcomes.
- Questions or evidence currently awaiting vendor action.
- Active workarounds and residual risks.
- Next update time and escalation owner.

Never send vendors more customer detail or business impact than needed. Never forward raw internal chats, unverified theories, or privileged commentary. Route requests for official statements or customer commitments to Communications/Legal owners.

### Updating internal stakeholders

The IC or communications lead should clearly report:

- Whether a vendor case is open and its case ID.
- Whether the vendor acknowledged, assigned severity, and next update time.
- Which teams are investigating and who holds internal ownership.
- Active workarounds and their constraints.
- Impact on RTO/SLOs and next decisions.
- Escalation triggers if the vendor fails to respond.

Avoid saying merely "waiting on vendor." State ongoing internal actions and the next checkpoint.

## Security and access controls during vendor support

Vendor support may request log access, remote sessions, tenant access, or diagnostic runs. Manage every such request as a production access path.

Required controls:

- Only authorized staff may open cases and grant support access.
- Use dedicated vendor identities; never share internal accounts.
- Verify support engineer identity and ticket/session references.
- Grant least-privilege access scoped by resource/action and time-bound.
- Monitor support sessions, audit actions, and revoke access upon completion.
- Never grant read access to sensitive data unless required for resolution.
- Never transmit credentials via email/chat; use a secret manager or approved secure channels.
- Log shared data, purpose, recipients, and timestamps.
- Coordinate with Security/Privacy/Legal for data breaches, PII, or cross-border access.

If the vendor requests production access, require them to specify purpose, participants, required permissions, duration, and planned actions. The organization must retain the ability to terminate sessions and verify revocation. Never leave support access active indefinitely after case closure.

## Sample vendor contact and case records

The YAML below illustrates how to store support routes and case details. This is not a mandatory product schema; organizations can map it into service catalogs, vendor registers, or incident platforms.

    vendor_support:
      vendor: managed-database-provider
      product: managed-database
      internal_owner: database-platform-owner
      service_owner: orders-service-owner
      entitlement:
        plan: approved-support-plan
        account_reference: approved-account-reference
        coverage: 24x7
        timezone: UTC
        response_target: contract-defined
      contacts:
        primary:
          channel: support-portal
          reference: approved-portal-entry
        emergency:
          channel: contract-approved-hotline
          reference: restricted-contact-record
        escalation:
          - role: vendor-duty-manager
            reference: restricted-contact-record
          - role: account-manager
            reference: restricted-contact-record
      severity_mapping:
        internal_critical: vendor-highest-supported-priority
        internal_high: vendor-high-priority
      verification:
        last_tested: YYYY-MM-DD
        verified_by: vendor-case-owner
        next_review: YYYY-MM-DD

    vendor_case:
      internal_incident_id: INC-0001
      vendor_case_id: CASE-REFERENCE
      opened_at: YYYY-MM-DDTHH:MM:SSZ
      opened_by: authorized-case-owner
      internal_severity: SEV-1
      vendor_severity: vendor-confirmed-priority
      product_region: region-reference
      impact_summary: Short verified impact statement
      evidence:
        - type: redacted-log-sample
          reference: restricted-evidence-reference
          approved_for_sharing: true
        - type: request-id-list
          reference: restricted-evidence-reference
          approved_for_sharing: true
      status: acknowledged
      vendor_owner: support-engineer-reference
      next_update_at: YYYY-MM-DDTHH:MM:SSZ
      escalation:
        required: false
        reason: null
      internal_owner: incident-case-owner

These example values are placeholders. Never store real phone numbers, account identifiers, or private contacts in public repositories. Real contact details must reside in access-controlled systems. Response targets must reference verified contracts/plans rather than assumed numbers.

## Example: managed database impacting production

Suppose `orders-api` in `region-a` begins timing out when opening connections to a managed database. Checkout success drops sharply; `region-b` remains unaffected. The team does not yet know if the fault lies in the network path, quotas, or vendor backend.

### Verification and case opening

Primary on-call opens an internal incident, capturing UTC timestamps, request IDs, region, database resource reference, and SLIs/SLOs. Technical lead checks DNS/TLS, connection pools, recent deployments, and the vendor status page, separating facts from hypotheses.

The vendor case owner confirms the 24/7 support plan covers that account and region, then opens a case via the contracted emergency route. The case summary documents impact, onset time, error classes, sample request IDs, recent changes, and checks already run. Log samples are redacted and transmitted via an approved secure upload.

### Coordinating while awaiting vendor response

The IC retains incident ownership. The application team lowers concurrency to keep traffic within safe bounds; DBAs inspect replica/connection states; the vendor is asked to verify backend health and quotas. Each action carries an owner, deadline, and result. The vendor case ID is linked to the incident record.

If the vendor misses acknowledgement targets or SLO burn accelerates, the case owner calls the duty manager/account escalation while the IC engages the service owner to evaluate failover or degraded mode. Approved internal mitigations proceed without waiting on the vendor.

### Recovery verification and case closure

The vendor reports backend recovery, yet the team continues verifying connection success, query latency, checkout flows, replication lag, and transaction records. Traffic ramps up gradually; backlogs drain at bounded rates. Once SLIs/SLOs and business validations pass, the IC transitions the incident to monitoring/resolved per policy. The case owner logs the resolution summary, vendor references, and follow-up actions; the internal incident closes only after open actions are assigned to owners.

This example shows that a vendor case is one track of incident coordination. The vendor resolves what they control, while the internal team retains authority over impact assessment, traffic, data, and recovery criteria.

## Drilling support routes and verifying contacts

Do not wait for a live outage to test hotlines, portals, or entitlements. Drills can use test cases, tabletops, or contractual verification calls while avoiding fake emergency incidents that disrupt the vendor.

| Scenario | What to verify | Evidence |
|---|---|---|
| Standard case opening | Authorized staff can log in and open cases for the right account/product | Test case reference and timestamp |
| Emergency hotline | Hotline answers and verifies entitlement | Test record per vendor process |
| After-hours/holidays | Contact routes and timezones match coverage | Contact verification record |
| Portal unavailable | Fallback route works without unapproved channels | Fallback exercise |
| Severity mapping | Vendor understands internal severity and requested priority | Sample case or tabletop result |
| Incomplete evidence | Team can submit initial packet and supplement later | Sample packet and review |
| Sensitive diagnostics | Redaction, approvals, and secure uploads work | Evidence handling record |
| Unresponsive vendor | Escalation to duty manager/account route | Escalation exercise record |
| Vendor-proposed change | Approval, access, rollback, and validation executed | Change/incident record |
| Shift handover | Incoming responder assumes case ownership, checkpoints, and contacts | Handover record |
| Case resolved | Internal recovery verified before closing incident | SLIs/SLOs and business validation |

Drills must record participants, timestamps, routes used, outcomes, bottlenecks, and remediation actions. Never open live production emergency cases without prior agreement from both the vendor and the organization. Re-verify whenever contacts or contracts change.

## Integrating into Operational Readiness Review

ORR must verify the team can mobilize vendors when dependencies affect production and transmit required information safely. Reviewers should check:

1. Does the vendor/dependency inventory accurately identify products, accounts, regions, and owners?
2. Is there active evidence for support plans, entitlements, coverage hours, timezones, and response targets?
3. Do internal/vendor severity mappings have clear criteria and confirming authorities?
4. Have portals, hotlines, fallbacks, and escalation contacts in the contact matrix been tested?
5. Are on-call responders authorized to open cases and represent the account?
6. Are triggers clear for when to open a case, call the hotline, or escalate?
7. Does the vendor incident packet include account references, impact, timestamps, symptoms, request IDs, recent changes, checks, and specific asks?
8. Are redaction, secure upload, and diagnostic approval procedures defined?
9. Are case owner, internal incident owner, next updates, and handovers assigned?
10. Are procedures defined for unacknowledged cases, portal outages, or response delays?
11. Do vendor workarounds/changes enforce approvals, access controls, rollbacks, and validations?
12. Does case closure include resolution evidence and follow-up owners?
13. Have contacts, entitlements, and routes been drilled or verified recently?

Evidence can include the vendor register, contract/support plan references, contact verifications, test cases, severity mappings, redacted sample incident packets, secure upload procedures, escalation drills, vendor case records, change approvals, and recovery validations. Link evidence accurately to the specific service, product, account, region, and timestamp.

Listing only a vendor name without knowing account entitlements or lacking after-hours contacts for a 24/7 service means readiness is unproven. If on-call can open cases yet lacks permission or approval rules to share diagnostics, a readiness gap remains. Address gaps with owners, deadlines, and compensating controls before handover.

## Emergency support route checklist

- [ ] Vendor/dependency inventory records products, accounts, regions, contracts, owners, and support plans.
- [ ] Entitlements apply to the exact service/account and are active.
- [ ] Coverage hours, timezones, response targets, and support limits are confirmed.
- [ ] Internal/vendor severity mappings have clear criteria and accountable owners.
- [ ] Contact matrix includes verified portals, hotlines, backups, and escalation contacts.
- [ ] Contact routes have fallbacks when portals/SSO/email or primary channels fail.
- [ ] Primary on-call, vendor case owner, service owner, and IC responsibilities are clear.
- [ ] Triggers for opening cases and calling emergency routes are documented in runbooks.
- [ ] Case packets include identifiers, impact, timelines, symptoms, request IDs, recent changes, and checks.
- [ ] Specific asks and next update times are explicitly stated.
- [ ] Diagnostics are redacted, approved, and sent via secure channels.
- [ ] Case IDs, vendor owners, response targets, and checkpoints link to internal incidents.
- [ ] Escalation triggers cover non-acknowledgement, stalled progress, or growing impact.
- [ ] Vendor workarounds/changes enforce approvals, access controls, rollbacks, and validations.
- [ ] Internal teams verify SLIs/SLOs, business flows, and data integrity before declaring recovery.
- [ ] Handovers formally transfer case owners, actions, and next checkpoints.
- [ ] Contacts/entitlements are reviewed periodically and after contract changes.
- [ ] Portals, hotlines, fallbacks, escalations, secure evidence, and case closures have been drilled.

Mark non-applicable items with justification. Passing items require evidence from contracts, contact verifications, tests, or case records. Never mark ready solely because a support email address was saved; prove on-call can reach the right route, send valid packets, and track through resolution.

## Common mistakes

- **Saving only a generic support email:** lacks emergency routing and accountability. Build a contact matrix by severity and coverage.
- **Skipping entitlement verification:** opening a case when the account lacks hotline or premium support rights. Verify products, accounts, and plans.
- **Confusing response targets with resolution times:** sets false stakeholder expectations. Record response, update, and resolution commitments separately.
- **Using internal severity as vendor severity without mapping:** vendors may assign lower priority. Define mappings and describe concrete impact.
- **Waiting for root cause before opening a case:** wastes critical time during severe outages. Open with verified symptoms and supplement later.
- **Opening duplicate cases:** scatters context and hampers vendor coordination. Assign a single case owner and link related cases.
- **Sending raw logs with secrets/PII:** creates secondary data exposure risks. Redact, minimize, and use secure uploads.
- **Asking merely "please investigate":** vendors lack direction on what to verify. Supply specific asks and operation/request IDs.
- **Omitting case IDs from incident records:** incoming shifts lose support status. Link cases, owners, and next checkpoints.
- **Pausing internal mitigations while waiting on the vendor:** prolongs user impact despite safe workarounds. Continue internal actions within your control.
- **Treating status pages as definitive proof:** individual tenants may still suffer impact. Check specific resources and requests.
- **Granting unbounded vendor access:** widens blast radius. Use time-bound, narrow-scoped, audited access.
- **Closing incidents when vendors close cases:** backlogs, reconciliation, or residual risks may remain. Verify internal SLIs/SLOs and business flows.
- **Failing to update contacts after renewals/changes:** hotlines or authorized contacts go stale. Tie contact verification to vendor reviews.
- **Lacking fallbacks when portals break:** loses communication precisely when needed. Drill approved alternate routes.
- **Dropping vendor case handovers:** cases stall across shift rotations. Formally hand over owners, statuses, evidence requests, and next updates.

An emergency support route is reliable only when it connects on-call to accountable internal owners and vendors backed by active entitlements, fallback paths, and explicit escalation rules. A well-structured information packet conveys scope, impact, timestamps, symptoms, changes, steps taken, and specific requests while safeguarding sensitive data. By linking vendor cases to internal incidents with clear owners and cross-shift checkpoints, organizations mobilize external support rapidly while retaining control over production decisions and recovery evidence.
