# Authorized scope

A security review or testing activity may only be performed within the scope permitted by an authorized owner. That scope defines which systems are examined, who is permitted to execute, which actions are acceptable, within what timeframe, and under what limits. In application and infrastructure security, **authorized scope** is the operational boundary between legitimate test targets and unauthorized resources or activities.

Scoping is an essential part of attack surface management. A system can span multiple domains, APIs, cloud accounts, internal networks, service identities, vendors, and data copies. Not every component technically linked to the system automatically falls within testing scope. For example, an application may call a payment partner's API; that does not grant permission to test the partner's infrastructure. A domain may point to a shared service; organizational ownership of the domain likewise does not prove every tenant or backend service behind it is permitted to be tested.

This lesson explains how to establish, verify, document, and maintain authorized scope so security activities have clear targets, safe limits, and verifiable authorization.

## Learning objectives

After this lesson, you will be able to:

- Explain authorized scope and distinguish testing scope from the entire known attack surface.
- Specify in-scope assets, environments, identities, data, actions, timing, and stakeholders.
- Clearly distinguish assets permitted for testing, excluded assets, and assets with unverified ownership.
- Build a matrix of allowed actions, actions requiring additional approval, and prohibited actions.
- Document authorization evidence, rules of engagement, and stop conditions.
- Update scope when architecture, ownership, or test plans change.

## 1. What is authorized scope?

**Authorized scope** is the set of assets, activities, actors, conditions, and limits that an authorized party permits a security team to execute toward a specific objective. Scope must be concrete enough that an operator can verify before starting:

- Which assets are permitted to be touched?
- What is the testing objective?
- Who is the approver and who is accountable for operations?
- Which operations are permitted or prohibited?
- In which environment and timeframe does the activity occur?
- Which data may be processed, retained, or included in evidence?
- When an incident or unexpected finding occurs, when to stop and whom to contact?

Authorized scope is not synonymous with the list of all assets owned by the organization. An asset catalog describes what the organization owns; testing scope describes what is permitted in a specific engagement. These two sets can differ.

For example, an organization operates 20 production applications, yet one test cycle is approved only for two APIs in staging, using test accounts and excluding load testing. The remaining applications still belong to the overall attack surface but lie outside that test cycle's scope.

**Authorization must have a clear basis.** Reachability from the Internet, appearance in DNS, similarity to organizational domain names, or ability to log in with an existing account does not create testing authority. Explicit confirmation is required from the owner or authorized representative for the specific assets and activities.

## 2. Dimensions to define in scope

A good scope describes multiple dimensions. Writing only an application name or an IP range is rarely sufficient to define actual limits.

| Scope dimension | What to specify | Example |
|---|---|---|
| Objective and purpose | Security question to answer | Verify access control of profile API |
| Organization and ownership | Owning unit, operating unit, approver | Product Team A; Platform Operations Team |
| Assets | Name, ID, hostname, API, cloud account, subnet | api-staging.example.internal, cloud account ID |
| Environment | Production, staging, development, sandbox | Staging only |
| Interfaces and protocols | Endpoints, ports, protocols, functions | HTTPS API /v1/profile |
| Identities | Accounts, roles, tenants, service accounts used | Two test accounts with different roles |
| Data | Permitted data types and sensitivity level | Synthetic data, no real customer records |
| Activities | Permitted techniques and actions | Single-request authentication and authorization checks |
| Schedule | Dates, hours, time zone, and expiration | 09:00–17:00 UTC+7 across two approved days |
| Execution source | IP addresses, test hosts, accounts, or executing team | Scanner from registered VPN IP |
| Limits | Rate, load, request count, max data volume | Agreed rate limits |
| Exclusions | Excluded assets and prohibited activities | Production, DoS testing, partner systems |
| Third parties | Vendors, shared services, and relevant approvals | Test only integration side owned by the organization |
| Contacts and incident response | Notification recipients, contact channels, stop conditions | Operations on-call and security point of contact |

These fields should be described in ways verifiable against actual configurations. For example, "staging API" should include hostname or service identifier; "test account" should include role and tenant; "no impact" should translate into concrete limits on load, data, and actions.

## 3. Define objectives before selecting assets

Start with the question needing verification rather than a tool list. Concrete objectives determine which assets are relevant and what interaction depth is needed.

Example objectives:

- Verify users cannot read profiles belonging to another tenant.
- Verify administrative APIs require an approved role.
- Check read permission configuration of a test bucket.
- Verify deployment pipelines use only least-privilege identities.
- Check whether a data flow from an API to the logging system strips sensitive fields.

Objectives should state the verification goal and business scope. "Test the entire system" is too broad without corresponding asset lists, methods, limits, and approvals.

After defining objectives, list assets directly connected to the flow under test. Record technical dependencies as well to recognize what could be indirectly affected. A discovered dependency does not automatically enter scope; it is a signal to verify ownership and request approval if needed.

## 4. Classifying assets by scope status

Assign each asset a clear status. Four categories work well:

| Status | Meaning | Handling |
|---|---|---|
| In scope | Identified and authorized for specific activities | Perform only explicitly documented actions |
| Out of scope | Explicitly excluded or unauthorized | Do not test; avoid sending active requests |
| Conditional | Permitted only when conditions or added approval are met | Verify conditions prior to starting |
| Unknown / unverified | Ownership, identifier, or authorization not yet verified | Pause interaction and request verification |

Do not treat unknown as in scope merely because an asset sits next to an approved system. Likewise, marking an asset in scope does not mean every action against it is permitted; asset status and permitted actions must be specified separately.

Example: the staging API gateway is approved for authentication and authorization checks. The database called by the API may be recorded as a technical dependency yet excluded from direct interaction. The testing team may verify behavior through the API per approved methods, without independently connecting to the database or querying data directly.

## 5. Verifying asset boundaries and ownership

Names and technical links can be misleading. Verify assets using stable identifiers and accountable owners.

### 5.1. Domains, hostnames, and APIs

For domains and hostnames, record full name, environment, DNS owner, target service, and verification timestamp. A wildcard like `*.example.com` can cover hostnames operated by other teams or vendors. Never infer permission to test an entire wildcard from approval of one specific hostname.

For APIs, record endpoints or endpoint groups, versions, methods, functions, and environments. If only certain operations are permitted, state them explicitly. Permission to test a read endpoint does not automatically cover calling write, delete, refund, or configuration-change operations.

### 5.2. IP addresses and networks

An IP range can host multiple servers, shared appliances, or reassigned addresses. Verify the address range, owner, environment, ports, and permitted protocols. Clarify whether testing may occur only from designated sources or over VPN, bastion, or internal networks.

If an asset resides on a shared network, specify how targets are constrained to avoid impacting out-of-scope systems. Ownership of an IP within an organization's block does not prove every service on that IP is authorized.

### 5.3. Cloud accounts and shared resources

In the cloud, resource identifiers should include account or subscription, region, project, resource ID, and owner. Bucket names, database names, or environment tags can overlap across accounts.

Clearly distinguish configuration read permissions, UI testing permissions, resource modification rights, and data access rights. Approval for configuration review does not automatically authorize editing policies, creating users, deleting resources, or accessing real data.

### 5.4. Identities and tenants

Specify exact accounts or roles to be used, corresponding tenants, credential issuance method, expiration, and expected permissions. Support or admin accounts with broad privileges require separate handling. Do not use real user credentials unless explicitly permitted by the plan.

For multi-tenant applications, explicitly designate test tenants, representative accounts, and permitted data. Never expand testing to another tenant simply because a parameter identifier in a request can be modified.

### 5.5. Vendors and third-party systems

An application may rely on identity services, CDNs, payment gateways, email providers, analytics, or support platforms. Using a service does not automatically grant permission to test the vendor's infrastructure.

Clearly distinguish organization-owned components, vendor-operated components, and integration points between them. If activities could affect a vendor, obtain appropriate approvals per contract and vendor processes. Otherwise, constrain testing to organization-controlled assets.

## 6. Defining permitted actions

Asset scope and action scope are two distinct layers. Build an action matrix so operators know precisely what they may do.

| Action group | Examples | How to record in scope |
|---|---|---|
| Passive observation | Reading diagrams, inspecting exported configs, reviewing docs | Specify data sources and authorized recipients |
| Configuration review | Reviewing policies, roles, security groups, API configs | Specify assigned accounts and read permissions |
| Authentication testing | Verifying login flows using test accounts | Specify accounts, environment, and limits |
| Authorization testing | Checking object-, tenant-, and function-level permissions | Specify test account/object pairs |
| Input testing | Sending controlled test inputs | Specify data types and request limits |
| Load testing | Generating traffic or measuring throughput capacity | Requires separate approval for load levels, timing, and monitoring |
| Data/config modification | Creating, editing, deleting, changing roles or policies | Perform only if explicitly stated, with a recovery plan |
| High-impact testing | Tests capable of disruption, account lockout, or real state changes | Prohibited by default without explicit approval |
| Third-party testing | Interacting with vendor infrastructure | Requires confirmation of owner authority and specific conditions |

A clear representation divides actions into three groups:

- **Allowed:** specifically described with conditions in the authorization document.
- **Requires additional approval:** executed only after an authorized person confirms arising conditions.
- **Prohibited:** not executed during this test cycle.

If documentation does not clearly state whether an action is allowed, treat it as unauthorized and request clarification before acting. Do not infer authority from broad goals or because a tool happens to support that action.

## 7. Rules of Engagement (RoE)

Rules of Engagement (RoE) describe how the team operates within the approved scope. RoE turn high-level permission into enforceable operational boundaries.

An RoE should include:

**Schedule and time zone.** Specify start date, end date, permitted hours, exclusions such as holidays if any, and handling if work extends past the window. Include time zones so teams share a single interpretation.

**Execution source.** Record source IPs, VPNs, test hosts, accounts, and executing personnel. This helps operations recognize approved activity and distinguish it from unexpected traffic.

**Rate and limits.** Specify rate limits, concurrent requests, payload sizes, record counts, and maximum duration. Any limit change requires approver sign-off.

**Test data.** Prefer synthetic data or dedicated accounts. If real data is necessary, specify data types, purpose, access permissions, data masking, evidence storage location, and deletion deadlines.

**Acceptable impact.** Identify actions that may create records, trigger notifications, lock test accounts, or alter state. Clarify unacceptable impacts and recovery mechanisms.

**Monitoring and coordination.** Designate points of contact for operations, security, application owners, and approvers. Define communication channels during test windows and pre-/post-phase notifications.

**Evidence.** Define retainable artifacts: timestamps, endpoints, response codes, test identifiers, redacted screenshots, and relevant logs. Avoid collecting more data than needed to prove a finding.

**Stop conditions.** Explicitly state events requiring immediate halt, such as observing real customer data outside test accounts, service degradation, hitting wrong assets, signs of unexpected compromise, or losing contact with operations points of contact.

The following diagram depicts the approval and launch flow for an activity:

~~~mermaid
flowchart TD
    A["Define testing objectives"] --> B["List assets and dependencies"]
    B --> C["Verify owners and authorization rights"]
    C --> D{"Are all assets and actions clear?"}
    D -->|No| E["Clarify or exclude from scope"]
    E --> C
    D -->|Yes| F["Document RoE, schedule, and limits"]
    F --> G["Authorized owner approves"]
    G --> H{"Approved?"}
    H -->|No| I["Do not start; update plan"]
    H -->|Yes| J["Pre-execution checks"]
    J --> K["Execute within scope"]
    K --> L{"Stop condition met?"}
    L -->|Yes| M["Stop, preserve evidence, and notify"]
    L -->|No| N["Conclude, reconcile, and report"]
~~~

## 8. Authorization evidence and accountability

A scope is valid when it proves who authorized which activities. Authorization records must be stored in an organization-appropriate location and remain retrievable when needed.

Details typically required:

- Activity name, objective, request ID, or project code.
- Identity of approver, title, or authorized role.
- Asset owners and relevant operations contacts.
- List of approved assets, environments, and actions.
- Authorization validity period and conditions.
- Exclusions, limits, stop conditions, and data handling rules.
- Document version, approval timestamp, and change history.

Distinguish requester, executor, asset owner, and approver. One person may hold multiple roles, yet approval authority must align with governance policies and asset control rights. A team member requesting a test does not automatically prove they hold authority to authorize testing across the entire system.

When scope is updated, save a new version and highlight what changed. Operators must know which version is in effect before starting or resuming work.

## 9. Handling unexpected assets and scope changes

During review, teams may uncover new hostnames, hidden APIs, linked cloud accounts, or third-party services absent from the list. Discovering an asset does not grant permission to continue testing it.

The handling process should be:

1. Record the indicator and discovery source at the minimum necessary level.
2. Perform no further active interaction with the unverified asset.
3. Verify ownership and relationship to approved objectives through the appropriate contact.
4. Propose adding to scope, keeping out of scope, or recording as a tracked dependency.
5. Wait for updated approval before expanding activity.
6. Save the new scope version and notify stakeholders.

Scope must also update when organizational changes occur: changing domains, switching environments, altering cloud accounts, migrating data, adding tenants, changing vendors, adjusting permissions, or rescheduling testing. If changes invalidate initial safety conditions, pause affected work to re-verify.

## 10. Stop conditions and handling sensitive findings

Stop conditions must be agreed upon before testing begins. Operators must not unilaterally decide to continue when signs indicate out-of-scope drift or unintended impact.

Examples of stop conditions:

- Requests or responses reveal real user or tenant data outside the plan.
- Target asset fails to match approved identifiers.
- Activity increases errors, latency, or degrades service functionality.
- Signs indicate access to vendor or external party systems.
- Test accounts suffer unexpected lockouts or real state changes.
- Credentials, keys, or secrets risk exposure in tools or evidence.
- Test window expires or contact with accountable personnel is lost.

Upon stopping, halt relevant operations, do not expand access further, record timestamp and state, preserve minimum required evidence per rules, and notify the designated contact. Resume only after root cause is addressed and scope or RoE is re-confirmed if needed.

If unexpected sensitive data is discovered, do not copy additional records to "prove it thoroughly." Retain only minimal details sufficient to identify location, issue type, and timestamp; follow the organization's data handling and incident reporting procedures.

## 11. Example: API authorization testing scope

A security team needs to verify whether a profile-viewing API enforces tenant-based authorization. The proposed scope is as follows:

| Component | Approved scope |
|---|---|
| Objective | Verify users cannot read profiles outside their tenant |
| Environment | Staging |
| API | `GET /v1/profiles/{profile_id}` on verified staging hostname |
| Accounts | Two test accounts belonging to two synthetic tenants |
| Data | Synthetic profiles, containing no real customer data |
| Actions | Send read requests using IDs belonging to test accounts |
| Limits | Single requests, low rate, no load runs |
| Out of scope | Production, direct database access, admin APIs, real tenants, and vendor infrastructure |
| Schedule | Testing window specified in approval |
| Stop condition | Responses containing real data or degrading staging |

Within this scope, the team can use two test accounts to verify access behavior across synthetic tenants. If a response inadvertently contains real data, the team must stop the relevant operation and report per RoE. The team may not unilaterally expand to admin endpoints, the database, or production to investigate further without approval.

This example shows that scope must bind asset, action, identity, and data together. Writing only "permitted to test profile API" leaves too many questions unanswered: which API, which methods, which accounts, which data, and whether state-changing requests are allowed.

## 12. Authorized scope document template

The following template can standardize a review cycle. Fields must be filled in and confirmed by accountable people; sample values do not substitute for real approvals.

### 12.1. Human-readable summary

| Field | Value to record |
|---|---|
| Activity ID | Request ID or project code |
| Objective | Security question to verify |
| Approver | Name, role, and basis of authority |
| Asset owner | Accountable team and contact |
| Executor | Team, accounts, and test source |
| In-scope assets | Full identifiers, environment, and owner |
| Out-of-scope assets | Excluded assets and rationale |
| Allowed actions | Specific operations and methodologies |
| Actions needing extra approval | Conditions and supplemental approver |
| Limits | Rate, data, load, and execution source |
| Schedule | Start, end, and time zone |
| Data and evidence | Data types, masking, storage location, deletion deadline |
| Stop conditions | Events, notification recipients, and contact methods |
| Version | Document version and approval history |

### 12.2. Illustrative YAML record

~~~yaml
scope_id: SEC-TEST-2026-014
objective: verify_tenant_authorization_for_profile_api
approval:
  status: approved
  approver_role: application_security_owner
  approved_at: "2026-11-20T09:00:00+07:00"
  expires_at: "2026-11-22T17:00:00+07:00"
owners:
  asset_owner: customer_platform_team
  operations_contact: platform_on_call
  test_team: security_assurance
environment: staging
assets:
  in_scope:
    - id: profile-api-staging
      type: https_api
      hostname: api-staging.example.internal
      endpoints:
        - method: GET
          path: /v1/profiles/{profile_id}
  out_of_scope:
    - production_environment
    - direct_database_access
    - third_party_identity_provider_infrastructure
identities:
  allowed_test_accounts:
    - tenant-a-test-user
    - tenant-b-test-user
data:
  allowed: synthetic_test_records
  prohibited: production_customer_data
actions:
  allowed:
    - authenticated_read_request
    - tenant_boundary_authorization_check
  requires_additional_approval:
    - configuration_change
    - load_test
  prohibited:
    - destructive_operation
    - denial_of_service_test
    - production_access
limits:
  request_rate: low
  concurrent_requests: 1
  source: approved_test_vpn
schedule:
  timezone: Asia/Ho_Chi_Minh
  start: "2026-11-21T09:00:00+07:00"
  end: "2026-11-21T17:00:00+07:00"
stop_conditions:
  - unexpected_real_customer_data
  - service_degradation
  - asset_identity_mismatch
evidence:
  minimize_sensitive_data: true
  redact_credentials: true
  retention_days: 30
change_control:
  require_reapproval_for_scope_expansion: true
~~~

Identifiers and timestamps in the YAML serve only to illustrate structure. When applying in practice, replace them with verified real values; never copy an example as an active approval.

## 13. Maintaining scope throughout the testing lifecycle

Scope is not a document read once at kickoff. It must guide planning, execution, finding handling, and engagement closure.

**Before starting:** verify hostnames, IPs, resource IDs, tenants, environments, and accounts against the approved list. Check validity dates, approvers, execution sources, limits, and operations contacts. Verify tools are configured to target only permitted assets.

**During execution:** maintain a list of assets and actions under test; log changes, exceptions, and stop conditions. If responses show an unexpected target, halt the relevant operation and verify before continuing.

**Upon change:** obtain supplemental approval before expanding assets, methods, permissions, data, sources, or schedule. Update the document version and notify executing teams.

**Upon conclusion:** confirm activities have stopped, revoke or expire test accounts and credentials, delete temporary data per policy, store evidence for the proper retention window, and document any assets left untested. Reports must clearly state actual completed scope alongside excluded or blocked portions.

Several metrics can help improve the process:

- Percentage of tested assets with verified owners and identifiers.
- Percentage of activities holding valid written authorization prior to launch.
- Number of stops triggered due to unclear asset or action scope.
- Number of scope changes properly approved and versioned.
- Percentage of test accounts revoked after conclusion.
- Percentage of findings traceable to in-scope assets, actions, and evidence.

These metrics help uncover weaknesses in approval and preparation processes. Do not treat tested asset count as the sole metric; a small engagement with clear objectives and limits can still yield high-value security outcomes.

## 14. Common mistakes

**Treating reachable assets as authorized assets.** Connectivity only indicates a network path exists. Ownership and written authorization must be verified.

**Using overly broad wildcards.** A wildcard domain or IP range may span shared systems, other environments, or vendor services. Specify individual identifiers and owners.

**Specifying assets without specifying actions.** Permission to test an API does not mean permission to delete data, alter roles, or run load tests. Record permissions by action type.

**Overlooking dependencies and third parties.** A request may pass through CDNs, identity services, payment gateways, or SaaS platforms. Distinguish organization-owned parts from third-party-operated parts.

**Failing to define test tenants and test data.** Multi-tenant testing can inadvertently touch real data. Explicitly state permitted accounts, tenants, and data.

**Omitting expiration and stop conditions.** An open-ended approval may be reused after architecture or ownership changes. Set validity windows and halt triggers.

**Expanding scope based on technical discoveries.** Finding related hostnames or accounts does not automatically extend authorization. Record, verify, and request approval before continuing.

**Skipping post-test reconciliation.** Test accounts, tokens, temporary files, and test modifications may persist. Build revocation and cleanup into closure steps.

## 15. Practical scope-setting workflow

A practical workflow can follow these steps:

1. State the security objective and question to verify.
2. Identify approvers, asset owners, operations teams, and executors.
3. Build the asset list with concrete identifiers, environments, and owners.
4. Classify each asset as in scope, out of scope, conditional, or unknown.
5. List allowed actions, actions needing extra approval, and prohibited actions.
6. Specify accounts, tenants, data, execution sources, schedule, and limits.
7. Document Rules of Engagement, data handling, evidence rules, and stop conditions.
8. Obtain traceable approval and save the active version.
9. Reconcile against actual configurations before running tools or starting interactions.
10. Monitor changes, halt on boundary crossings, and seek re-approval when needed.
11. Conclude by revoking test access, cleaning up temporary data, and reporting what was executed.

An activity should start only once assets, actions, schedule, and approvers are clear. If a critical element remains ambiguous, narrow the activity to verified components or wait for clarification.

## Conclusion

Authorized scope defines the boundary within which a security activity is permitted to occur. To make that boundary enforceable, clearly describe assets, owners, environments, identities, data, actions, schedule, limits, and stakeholders. Verify authority before interacting, separate approved assets from unknown ones, uphold Rules of Engagement, and halt upon detecting out-of-scope crossings. When scope is managed as a living part of security workflows, organizations can run targeted testing, minimize unintended impact, and produce trustworthy evidence for hardening decisions.
