# Regional recovery constraints

## 1. Why does recovery need regional context?

A user registers an account in Vietnam, uses a Singapore phone number, travels for business in Europe, and submits a recovery request from a hotel network. Account data resides in one cloud region; support staff work in another region. If the system relies solely on the IP address's country, it may pick the wrong workflow, route data to the wrong place, or let an adversary actively switch policies via VPN.

**Regional recovery constraints** are the set of region-related constraints during account recovery: applicable regulations, contractual commitments, where data is processed, verification channel availability, and local operational conditions. These constraints shape recovery method selection and execution, yet do not themselves prove the requester's identity.

Within `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, loss of password, MFA, passkey, or authentication device must be handled while controlling account takeover risk. Region is part of decision context; it is not a reason to automatically lower verification strength when a code-delivery channel hits trouble.

For example, SMS failing to reach someone roaming does not mean the system may skip MFA. The system must find an approved option with appropriate protection, route to controlled handling, or pause an operation lacking eligibility.

This lesson focuses on modeling and enforcing constraints. Legal examples were cross-checked on 2026-11-24 to illustrate methodology; they are not an exhaustive list of obligations for every enterprise, industry, or country.

## 2. Do not collapse distinct concepts into one `region` field

| Attribute | What does it describe? | What cannot be inferred from it alone? |
| --- | --- | --- |
| Current access location | Where the network or device appears to operate | Identity, nationality, or all applicable laws |
| Declared or verified residency | Profile info with provenance and update timestamp | Where data is processed or eligibility for a recovery channel |
| Contracting legal entity | Entity providing or contracting the service | That all data processors sit in the same place |
| Assessed legal scope | Obligations identified for a specific processing activity | Can be replaced by IP-derived country |
| Permitted storage/processing regions | Locations approved for each data class and task | That all remote access or subcontractors are approved |
| Phone number country | Routing info and contact context | That the user is in that country or owns the account |
| UI language and time zone | How information is presented to users | That identity assurance policy may change |
| Support agent location | A factor in data access and processing flows | Authority to view evidence or approve recovery |

A good data model keeps these attributes separate and tracks their provenance. For instance, `requestCountry` from network signals differs from `contractingEntity` from service profiles. Without separating them, a UI update could accidentally alter policy-selection permissions.

Do not collect extra nationality, ID documents, or precise location data just to "detect region better". Collect only data necessary for purposeful decisions; when info is missing, use an unknown state and a proper resolution workflow.

## 3. Classify constraints before designing recovery methods

| Constraint group | Questions to answer | Impact on recovery |
| --- | --- | --- |
| Legal and sector-specific | Which rules actually apply to this activity? | Data processing, verification, retention, or sector duties |
| Contractual and tenant | What was committed to the customer? | Data regions, providers, support access permissions |
| Account security | What evidence suffices to grant a specific privilege? | How passwords, MFA, passkeys, and sessions are handled |
| Channel capability | Does the channel work for this account and destination? | Choosing approved options, delays, or delivery failures |
| Local operations | Are appropriate staff, languages, and support hours available? | Queuing, wait notices, and escalation |
| Data protection | Which data crosses which parties, where? | Provider routing, evidence permissions, retention, and telemetry |

These groups must be evaluated together. A verification method may be technically strong yet disallowed for a given data class along a specific processing route. Conversely, a provider permitted to process data does not necessarily deliver sufficient evidence for MFA replacement.

Do not collapse all results into a single `countryAllowed=true` label. Decisions must state which action is allowed, via which method, through which provider, with what data limits and post-recovery privileges.

## 4. Keep a shared security baseline, allow justified differences

### 4.1. Security invariants of the illustrative design

A product can establish the following shared invariants across all deployments:

- Do not grant credential-change privileges without policy-accepted evidence.
- Recovery grants are bounded to account, tenant, purpose, and transaction.
- Single-use permissions have anti-reuse enforcement, including concurrent requests.
- Losing a code-delivery channel does not automatically open a weaker branch.
- Changing password does not implicitly allow removing MFA or binding a new passkey.
- All changes handle old authenticators and sessions per flow policy.
- Decisions are traceable without logging recovery secrets.

These are design decisions in this lesson, not a claim that every law contains the same rules. When applying technical standards, organizations must also inspect exact requirements and conditions of the selected standard.

### 4.2. Differences requiring explicit configuration

Region can affect supported channels, providers, eligible evidence types, notification templates, helpdesk queues, or data storage routes. These differences must have a decision source and tests; do not hide them inside scattered `if country == ...` branches in code.

For example: two tenants share the same internal verification level, yet tenant one permits verification service A while tenant two permits only service B. If service B fails, do not automatically send evidence to A merely because A is up.

A UI change such as switching to Vietnamese must not change verification methods. Switching cloud routes to cut latency also must not alter session revocation mechanisms.

## 5. Legal examples that must be read with exact scope

### 5.1. EU: applicability scope and data transfers are two questions

GDPR Article 3 defines territorial scope under specific conditions; nationality or IP does not replace that assessment. Chapter V, starting at Article 44, governs transfers of data to third countries or international organizations. Do not interpret it as a blanket ban on all processing outside the EU. See [GDPR on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng).

In recovery, identify processing entities, evidence recipients, purposes, and data routes before choosing providers. Assessment results must attach to concrete activities, not merely a label like "European account".

EDPB Guidelines 05/2021, version 2.0, uses three cumulative criteria to identify a data transfer. Example 11 analyzes remote access by a third-country processor to data in the EU. Do not infer every employee accessing data while abroad falls into the same scenario; Example 8 distinguishes employees forming part of the same controller. See [EDPB — Guidelines 05/2021](https://www.edpb.europa.eu/system/files/documents/2023-02/edpb_guidelines_05-2021_interplay_between_the_application_of_art3-chapter_v_of_the_gdpr_v2_en_0.pdf).

### 5.2. Vietnam: use accurate context of currently effective instruments

The Personal Data Protection Law No. 91/2025/QH15 and Decree 356/2025/ND-CP both take effect on 2026-01-01, per the Government Portal. A design created in 2026 must cross-check the applicable legal instruments at deployment time rather than keeping an unreviewed legacy checklist. See [Law 91/2025/QH15](https://chinhphu.vn/?docid=214590&pageid=27160) and [Decree 356/2025/ND-CP](https://chinhphu.vn/?docid=216387&pageid=27160).

Article 3 of the Law addresses scope, purpose, and data retention duration; Article 20 governs cross-border personal data transfer cases and related conditions. Do not infer solely from this that all recovery data must sit in a domestic cloud region, or that using foreign clouds is always permitted. See [full Law text in the Official Gazette](https://congbao.cdnchinhphu.vn/CongBaoCP/VanBan/2025/6/45578/57730-1-2025971-97291-2025-qh15.pdf).

For implementation, documentation must describe where evidence photos go, where analysis services run, support routes, and logs. Assessing conditions, exceptions, or dossier obligations must rely on the complete texts and actual context.

### 5.3. Singapore: examine protection, retention, and transfer separately

PDPC advisory guidelines on key concepts in the PDPA distinguish protection obligations, retention limitation, and transfer limitation. The transfer section addresses requirements for comparable protection when transferring outside Singapore under applicable conditions. Do not equate this with a blanket requirement to store all data inside Singapore. See [PDPC — Advisory Guidelines on Key Concepts in the PDPA](https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Advisory-Guidelines/AG-on-Key-Concepts/Advisory-Guidelines-on-Key-Concepts-in-the-PDPA-17-May-2022.pdf).

In recovery designs, a single provider can create multiple routes: code delivery, operational support, logs, and backups. Assessment must follow actual routes and responsible parties, not merely the provider headquarters' address.

### 5.4. Technical standards do not replace applicable-law assessment

NIST SP 800-63B-4 is guidance on authentication and authenticator management; Section 4.2 covers account recovery. An organization may adopt it or be required to apply it in specific contexts, but must not call it mandatory law for every account globally. See [NIST SP 800-63B-4 — official publication](https://csrc.nist.gov/pubs/sp/800/63/B/4/final).

The three regional examples above illustrate translating legal questions into design inputs. They do not cover every sector requirement, other relevant laws, or every jurisdiction a product may serve.

## 6. Resolve policy from trustworthy data

A policy resolver should not take `country=XX` from a request and immediately select a recovery workflow. Requests may supply signals, yet decisions must reference authoritative backend data and managed applicability records.

Illustrative flow:

```text
Receive request
    → look up account and tenant without disclosing account existence
    → fetch legal entity, policy, and processing scope from backend sources
    → add request risk signals without letting them replace metadata
    → identify simultaneously active constraints
    → find plans satisfying all constraints simultaneously
    → eligible: create scoped recovery transaction
    → ineligible: choose controlled wait, escalation, or rejection
```

Do not disclose to callers which tenant an account belongs to or which special policies apply via differing messages. Data needed for backend decisions does not necessarily belong in public API responses.

### 6.1. Missing or conflicting data

Suppose a contract record permits a processing route, yet the provider catalog currently has no valid route for receiving evidence at request time. Do not pick a "global default" or let users change their country to bypass the conflict.

A controlled result can be `POLICY_REVIEW_REQUIRED`, where the backend logs an internal reason code and the UI provides suitable support guidance. This status does not prove fraud; it indicates the system lacks sufficient basis to perform a sensitive operation.

If a user genuinely relocates or changes service relationships, updating profile records must go through a dedicated workflow with proper data sources and checks. Do not allow changing legal applicability profiles as an unverified side step inside the recovery flow itself.

## 7. Combining constraints: not just ranking countries

Suppose a transaction has three confirmed internal constraints:

1. The account class may replace MFA only via approved options in method set H.
2. The tenant allows only provider group P to handle evidence.
3. Data class D may travel only over approved routes T.

A feasible plan must satisfy all three conditions while meeting current technical capabilities. An option in H using a provider outside P remains ineligible. A provider in P cannot be used if the specific route is not in T.

The problem can be framed as a set of plans:

```text
FeasiblePlans = {
  plan | meets verification requirements
         and meets tenant policy
         and has permitted data routes
         and channel is operational
         and meets operational conditions
}
```

Each element is a **complete plan**, not merely a factor name. If policy requires a combination of two proofs, do not intersect sets of "factor names" and lose the combination requirement. Email appearing in two lists does not mean email alone forms a valid plan.

"Pick the strictest policy" is also not a clear enough algorithm. One policy forbids a type of collection while another requires that exact evidence; the two conditions may have zero simultaneously valid plans. In that case, resolve the conflict or halt the operation rather than synthesizing an unassessed hybrid policy.

## 8. Bind policy to transactions and re-verify at execution

When creating a transaction, save policy version, account/tenant scope, recovery type, selected plan, and processing route references. This data helps explain decisions and prevents a later request from switching regions to obtain different privileges.

However, saving a snapshot does not mean ignoring changes until transaction expiration. If a provider is suspended, a route loses approval, or new risk emerges, execution must verify relevant current conditions.

A sound design rule is:

> Use snapshots to preserve context and boundaries of granted permissions; use current checks to avoid continuing a plan that was revoked or lost eligibility. If a new option is needed, create or re-approve a plan under a controlled process.

Important scenarios:

| Mid-flow change | Behavior to define in policy |
| --- | --- |
| User switches language | Change presentation; do not change verification permissions |
| IP shifts to another country | Evaluate risk; do not automatically alter account legal scope |
| Provider approval revoked | Stop new dispatches on that route; handle pending transactions per incident plan |
| New policy requires extra verification | Identify which transactions need re-evaluation; do not silently skip new rules |
| User asks to use another channel | Re-select within permitted plans and control validity of old proof |
| System fails over processing region | Preserve data constraints and anti-replay state; verify approved fallback routes |

## 9. Illustrative regional configuration profile

The YAML below is a design documentation model, not a lesson YAML schema, not a live deployed configuration, and not a certification that a route complies with law. Profile IDs, method sets, and approvals are synthetic internal identifiers.

```yaml
profileId: customer-recovery-profile-example
version: example-v3
state: draft

applicability:
  source: server-managed-service-profile
  accountClasses:
    - customer
  legalAssessmentRef: pending-real-assessment
  contractAssessmentRef: pending-real-assessment
  requestCountryIsAuthoritative: false
  localeChangesSecurityPolicy: false

security:
  baselineRef: recovery-baseline-example
  methodPlanSetRef: approved-combinations-example
  grantBindings:
    - accountId
    - tenantId
    - purpose
    - transactionId
    - policyVersion
  allowAutomaticWeakerFallback: false
  revalidateBeforeCredentialChange: true

dataHandling:
  processingRouteSetRef: approved-routes-example
  supportAccessSetRef: approved-support-access-example
  notificationProviderSetRef: approved-notification-example
  retentionPolicyRef: data-class-retention-example
  rawRecoverySecretsInTelemetry: false
  emergencyCrossRegionBypass: false

failureHandling:
  noFeasiblePlan: controlled-review-or-stop
  deliveryFailure: retry-or-replan-without-downgrade
  missingApplicability: policy-review-required
  providerApprovalRevoked: stop-new-processing-and-review

assessment:
  deploymentVerified: false
  sourceReviewCompleted: false
  endToEndTestsCompleted: false
```

`state: draft` and `false` assessment values intentionally show the example is not yet approved or tested. Do not flip them to `true` simply because a config file was created.

References in the configuration must resolve to owned, versioned objects. A string like `approved-routes-example` enforces nothing on its own; backends, adapters, infrastructure, and support tools must all honor that decision.

## 10. Mapping data routes for the entire recovery flow

Primary database placement is only part of the picture. Recovery typically traverses API gateways, rate limiters, risk evaluation services, messaging providers, support tools, evidence stores, and observability systems. Each component may process a different data type in a different location.

| Route | Data to inventory | Regional constraint questions |
| --- | --- | --- |
| Client → recovery backend | Identifiers, request signals, entered proofs | Which backend receives data; does edge log request bodies? |
| Backend → email/SMS provider | Contact addresses, codes, or links per design | Which providers and routes are approved; what do their logs retain? |
| Client/backend → verification service | Documents, photos, or verification outcomes per option | Is data sent to the right place and for the right purpose? |
| Backend → anti-abuse system | Network, device, account, or transaction signals | Is data minimized; is the analytics route within assessed scope? |
| Helpdesk → evidence store | Documents, decisions, and action history | Who can view, from where, with what permissions; is download allowed? |
| Services → logs, traces, alerts | Transaction IDs, reason codes, errors, and metadata | Are secrets or sensitive data accidentally exported to cross-region observability? |
| Data store → backup or DR | Copies and recovery state | Where do backups sit; can restores reactivate old data or tokens? |

Each route should have a record specifying data type, sender, receiver, processing location, storage location, access controls, purpose, retention policy, approval basis, and failover conditions. If a field is unknown, mark it unknown and assign an owner to verify; do not treat it as "no data transfer".

### 10.1. Encryption does not replace route assessment

Encryption in transit and at rest are important safeguards in design. They do not themselves answer all questions about recipients, access controls, purposes, or data transfers. One must know who holds keys and who can view data after decryption.

Similarly, "data residency" terms in contracts must be read at exact scope. A commitment on storage location may differ from commitments on all processing locations, remote support, or backups. Architecture must enforce what was committed without arbitrarily expanding or narrowing the term's meaning.

### 10.2. Global logs can break design intent

Suppose evidence photos are kept in an approved store, yet adapter HTTP errors log full request bodies into centralized logging. The primary store region remains right while the log route created an unintended copy.

The fix is designing allowlist log schemas, redacting or stripping sensitive fields before emission, and checking proxies, APMs, dead-letter queues, and support tools. Do not just add a line "do not log OTPs" to docs and assume all layers comply.

## 11. Email, SMS channels, and alternatives

### 11.1. Deliverability does not equal verification sufficiency

An SMS accepted by a provider does not prove the user received it. A delivery receipt also does not prove the rightful account owner controls the device. Delivery outcomes are operational data; recovery authorization must come from checking proofs and method policy.

In each market, verify practical delivery capabilities of the sending route: supported destinations, sender registration conditions, processing latency, sending limits, and error reporting. Specific telecom rules must be verified against authoritative sources and provider contracts, not copied by default from another market's example.

If a fallback provider is needed, approve both the provider and route beforehand. "Both send SMS" does not guarantee two providers share processing locations, subcontractors, logs, or contract terms.

### 11.2. Resend and channel switching belong to the same anti-abuse model

Someone may try requesting codes from multiple IPs, switching endpoints, or picking another language to evade limits. Those variants should not create unbounded new transactions or split key account and flow counters.

Policy must specify whether resends keep or replace proofs, whether old proofs stay valid, how attempt counts accumulate, and which requests may switch channels. Do not keep multiple concurrent valid codes unintended by design merely to work around slow delivery.

When switching from SMS to another option, re-evaluate the complete plan. Do not swap SMS for email piecemeal if the post-switch evidence combination no longer satisfies MFA replacement requirements.

### 11.3. Latency must not silently extend secrets

If a code arrives late, the backend must still enforce expiration. The UI cannot make a code valid again by changing time zones, resetting countdown clocks, or adding time upon each page reload.

Lifetimes, retry counts, and resend rules are policy decisions requiring tests. There is no single TTL correct for every recovery type, channel, or standard scope. Latency issues should be addressed through plan design and channel operations rather than auto-extending all live codes.

## 12. Identity evidence and helpdesk across regions

### 12.1. Different document types do not mean lowering verification objectives

Users might not hold document types common where the engineering team works. Names, addresses, or document formats can also differ. A design accepting only one domestic template can lock out legitimate users.

The solution is not accepting arbitrary document photos. Define permitted evidence options, verification capability, verification objectives, and processing routes for each case group. If an alternative exists, it must be approved under the corresponding protective objective.

Do not collect passports or biometrics by default from everyone requesting recovery. Each collection adds necessity, data protection, processing capability, and retention requirements. When conditions for using a given evidence type are unmet, do not shift liability onto users via a generic checkbox.

### 12.2. Support permissions must evaluate actions and data scope

An agent speaking the user's language does not necessarily have permission to view that tenant's documents or approve MFA replacement. Capabilities can be split: translating notices, reviewing documents, evaluating exceptions, and authorizing execution of changes.

An internal permission matrix can check role, tenant, action type, approved support route, and data sensitivity simultaneously. Checking only `role=SUPPORT` is far too coarse for a tool that can transfer account control.

| Helpdesk operation | What must be restricted in design |
| --- | --- |
| Guiding users | Display only support-needed data; never read or ask for OTPs over arbitrary channels |
| Viewing evidence | Scoped per case and data type; approved access route |
| Approving exceptions | Authorized individuals; auditable criteria and reasons |
| Initiating recovery steps | Scoped, purposeful grants; never turn into login-as-user permission |
| Handling emergencies | Defined workflow; time and action bounds; appropriate post-review |

Staff should not copy evidence into personal chat apps to ask a colleague in another region for help. If escalation is needed, use approved tools and routes with minimal data for the receiving role.

### 12.3. Business hours do not change verification thresholds

If an eligible queue operates only during local hours, clearly inform users of wait windows and tracking steps. Do not lower requirements because a night shift is short-staffed or an internal SLA is about to breach.

Availability can be improved via approved backup options, staffing capacity, or helping users set up recovery methods before incidents occur. Good user experience does not require opening an uncontrolled shortcut.

## 13. Language, time zones, and accessibility

### 13.1. Language serves accurate action comprehension

Notices must help users distinguish resetting a password, replacing MFA, enrolling a passkey, or handling suspected compromise. Translations must not alter the meaning of granted privileges or drop critical warnings.

Support links must match published products and languages. Do not fabricate local phone numbers or promise 24/7 timezone coverage when no matching service exists. When a language is unsupported, present realistic options within the approved workflow.

### 13.2. Security-relevant timestamps must be evaluated on the server

An implementation model can store milestones such as `issuedAt`, `expiresAt`, `approvedAt`, and `consumedAt` as unified instants, converting to user time zones for display. In Java, `Instant` suits representing absolute points in time; UI formatting is a separate concern.

For instance, a notice can display date, time, and time zone for a support appointment. Yet grant expiration decisions must rely on trustworthy backend time and policy, never client-submitted date-time strings.

Distinguish proof lifetimes, operational wait windows, risk evaluation windows, and data retention durations. They serve different purposes. Extending a support ticket does not auto-extend a reset token; token expiration also does not mean immediately deleting all related decision traces.

### 13.3. Accessibility must be designed as an option

Someone unable to use voice calls or complete a UI step still needs a support path meeting verification objectives. Do not treat accessibility barriers as fraud signals; neither drop safeguards to move faster.

Assess alternatives upfront and test experiences across in-scope languages, screen sizes, assistive tools, and channel types. If accessibility legal duties exist in a market, record exact sources in the applicability dossier; do not assume every location shares the same requirements.

## 14. Regional failover, single-use state, and sessions

### 14.1. A DR plan must protect both data and privileges

When a primary processing region fails, the system may route requests to a standby region. Beforehand, one must know which data classes the standby region may process, which policies and states it holds, which provider routes are approved, and how security invariants remain intact.

A flag `allowFailover=true` is insufficient. Specify data routes, operational permissions, and state protocols under failure conditions.

| Risk during region failover | Possible consequence | What to verify |
| --- | --- | --- |
| Consumption state replication lags | Already-used grant accepted again | Authoritative decision point and handling of uncertain states |
| Code-attempt counters split by region | Adversary gets extra guesses by switching regions | Counter scope and suitable consistency strategy |
| Key or policy version drift | One region accepts a grant another region rejects | Versioning, rotation process, and fail-safe rejection |
| Standby provider unapproved | Data sent over an out-of-scope route | Route catalog and pre-send checks |
| Old backup restored | Revoked credentials or grants resurrected | Revocation-state reconciliation and restored-data handling |
| Session store updates lag | Old tokens continue accepted by a service | Revocation mechanisms, caches, and committed validity windows |

In distributed systems, explicitly define where authority sits to consume a grant and how correctness is achieved under contention or partitions. Do not claim "globally once" merely because each database has local transactions.

If a standby region cannot confirm whether a grant was consumed, the safe choice for sensitive actions may be delaying or requiring workflow restart. Record that decision in design and inform users appropriately rather than opening privileges just to preserve success rates.

### 14.2. Credential recovery does not end account protection

After password change, MFA change, or new passkey registration, handle ongoing access per flow policy. A lost-device case differs from a case where an adversary may hold an active session; do not rely solely on geographic location to decide which sessions are trustworthy.

List web sessions, mobile sessions, refresh tokens, access tokens, and IdP-linked sessions if applicable. Define enforcement points and acceptable latency. Test old tokens across relevant services and regions; one region deleting a record does not prove every region stopped accepting it.

When users travel, valid sessions may exist across multiple locations. Revocation should follow policy and risk evidence, rather than wiping every session whose country differs from residency and calling the adversary eliminated.

## 15. Plan selection algorithm: design-level example

Below is pseudocode describing decision order, not production code or automatic legal-applicability determination. `applicabilityProfile` comes from managed backend records; it is never built directly from `Accept-Language`, IP, or arbitrary client country fields.

```text
function planRecovery(account, tenant, requestedAction, requestSignals):
    profile = loadManagedApplicabilityProfile(account, tenant)
    if profile is missing or unresolved:
        return CONTROLLED_REVIEW

    baseline = loadSecurityPolicy(account.class, requestedAction)
    constraints = loadApplicableConstraints(profile, tenant)
    candidates = buildCompleteMethodPlans(baseline, account)

    feasible = []
    for plan in candidates:
        if not satisfiesProofRequirements(plan, baseline):
            continue
        if not satisfiesAllConstraints(plan, constraints):
            continue
        if not hasApprovedProcessingRoutes(plan, profile):
            continue
        if not hasRequiredOperationalCapabilities(plan):
            continue
        if not allowedByRiskDecision(plan, requestSignals):
            continue
        feasible.add(plan)

    if feasible is empty:
        return CONTROLLED_REVIEW_OR_STOP

    selected = selectPlanUsingApprovedPreference(feasible)
    return createScopedRecoveryTransaction(selected, profile, baseline)
```

Preference ordering among feasible plans can consider cost, usability, or experience. It runs only **after** eliminating plans failing mandatory conditions. A cheaper or faster-delivering plan must never gain permission to bypass security and data-route filters.

Before changing credentials, re-verify grant, proof, transaction state, expiration, action permissions, and revocation conditions. Having "selected a plan" is not yet "account recovered".

When consuming single-use permissions, mutations must follow the system's consistency protocol. If calling external services outside local transactions, design idempotency, retries, and corresponding intermediate states; do not hide this behind one line of pseudocode.

Detailed reason codes can be logged internally for operations. Public APIs should return only info users need to proceed, avoiding disclosure of accounts, tenants, held evidence, or special policies for unverified identifiers.

## 16. Test matrix for regional constraints

The tests below are an illustrative plan; the lesson does not claim they are implemented or executed on the module. When applying, use test accounts, simulated routes, or authorized environments.

| Test case | Verification objective | Required observable result |
| --- | --- | --- |
| IP change or VPN mid-flow | Do not swap applicability profile via network location | Permission boundaries stay unchanged; risk signals handled per policy |
| Language or time-zone switch | Do not alter security policy via presentation | Display text switches properly; proof and grant validity rules hold |
| Arbitrary country field sent in request | Prevent client context tampering | Backend ignores it for unlocking other recovery methods |
| Account missing applicability profile | Prevent implicit fallback to easier policy | Routes to controlled state, does not issue credential-change grant |
| SMS blocked or delayed | Prevent automatic verification downgrade | Retries or re-plans within valid set; does not skip MFA |
| Code arrives after expiration | Backend enforcement | Code rejected; UI does not alter expiration |
| Resend from multiple regions | Prevent unintended limit splitting | Counters and valid proof counts match policy; no extra cumulative privilege |
| Approved provider but unapproved route | Distinguish entity from processing route | Blocks sending data over ineligible route |
| Provider approval revoked mid-flow | Current-condition enforcement | Stops new dispatches under old approval; transaction handled cleanly |
| Helpdesk on unauthorized access route | Backend data-permission enforcement | Cannot view or export evidence solely via support role |
| Concurrent requests across two regions | Anti-replay under failover | No extra credential changes or extra permissions from same grant |
| Old backup restored | Prevent resurrecting invalidated privileges | Revocation and expiration states reconciled before serving |
| Old token calls service in another region | Session revocation effectiveness | Behavior matches published revocation window and scope |
| Adapter error returns payload | Prevent telemetry leakage | Logs, traces, and dead-letter queues receive no prohibited data |

### 16.1. Verify both effects and data flows

For a blocked provider switch, do not check only the API's HTTP status. Confirm the provider received no payload, no copy sits in queues, and no background task sends it later.

For a replay case, verify effective state transition counts, created or altered credentials, and post-operation privileges. Two identical responses can be idempotency; an error response can still conceal a side effect in a flawed design.

For helpdesk permissions, test UI paths, direct APIs, file download endpoints, and export tools if in scope. Hiding buttons does not create an authorization boundary.

### 16.2. Verify policy and deployment configuration changes

Each test result should state release, policy version, route set, and relevant provider configuration. If any decision component changes after testing, assess impact on prior evidence.

Automation can check profiles referencing nonexistent routes, missing owners, or unapproved fallback configs. These structural checks do not prove lawful data processing or sufficient assurance; they help catch bugs prior to behavioral tests and expert review.

## 17. End-to-end scenario: user loses phone while traveling

A user has an account served by legal entity A under tenant T. They are in another country, lost the phone holding their usual authenticator, and still have a pre-established recovery code. SMS to their registered number fails due to channel issues. The tenant permits only a specific set of evidence routes and support teams.

This is a hypothetical scenario for analysis. Do not assign any specific country's obligations to entity A or tenant T.

### 17.1. Choices prone to error

- Using the new IP to switch the account to a policy for the travel destination.
- Treating phone country code as sufficient basis for selecting all legal rules.
- Allowing entry of a new email and sending full recovery privileges there without matching checks.
- Dropping MFA requirements because SMS fails.
- Letting arbitrary helpdesk agents view evidence over external chat.
- Routing payloads to an unapproved global provider to cut wait times.
- Completing credential change while leaving old grants or access intact against policy.

### 17.2. Structured handling

1. Fetch account, tenant, and applicability profile from backend; treat request location as a separate risk signal.
2. Identify exactly which methods the user lost and which pre-established options remain, per allowed flows.
3. Evaluate the recovery code plus remaining conditions against complete plans accepted by policy for the requested action.
4. If a feasible plan exists, verify data routes and operational readiness before executing; do not assume one code suffices for every account class.
5. If help is needed, route the case to appropriate roles and access paths, supplying only necessary data.
6. If no plan satisfies conditions, hold in pending state or stop sensitive actions; explain realistic support options without leaking excessive internal details.
7. Once eligible, issue a purpose-scoped grant, replace or enroll methods per policy, and handle lost methods.
8. Consume single-use privilege, handle sessions, and send notifications per plan; log redacted decisions to support later verification.

A good user experience clearly explains what is pending, which support channels are available, and what the user can do next. It need not promise "instant recovery" when the system lacks sufficient evidence to protect account ownership.

## 18. Managing legal and operational changes

Regional constraints are not static. An instrument may have different issuance dates, effective dates, and transitional clauses. A provider may change subcontractors, support locations, or delivery routes while keeping the same commercial service name.

Source records should state title, version or document ID, verification date, applicability status, relevant conditions, internal interpretation, and confirming owner. Do not take the publication date of a blog post as the effective date of a regulation.

| Change | What needs re-evaluation |
| --- | --- |
| Applicable law or clause changes | Applicability profiles, collected data, processing routes, and related workflows |
| New market or customer segment opens | Serving legal entity, contracts, evidence options, support, and providers |
| SMS/email provider changes | Payload routes, logs, subprocessors, delivery conditions, and fallback plans |
| Cloud region or DR added | Data scope, access permissions, token state, and session mechanisms |
| Additional helpdesk team hired | Data permissions, access routes, training, approvals, and escalations |
| Recovery method added | Protection level, needed data, market availability, and negative tests |
| Retention or telemetry changes | Copy scope, deletion mechanisms, and data potentially leaving planned routes |

Changes must pass impact assessment and corresponding testing. Rollback mechanisms must also know which routes remain permitted; never revert to a configuration whose approval was revoked merely because it ran stably before.

When sources or interpretations remain unclear, engineers should concretely describe data, actions, and intended routes so accountable owners can evaluate. A question asking "is this compliant?" without diagrams and context rarely yields an actionable decision.

## 19. Self-check questions

**Question 1:** A user's IP shifts from Vietnam to Germany. Should the backend automatically switch the applicability profile to a Germany-specific profile?

Not based solely on that shift. Request location is a signal for risk or experience evaluation; applicability profiles must rest on confirmed conditions and authoritative sources. If a genuine change occurs in service relationship or profile data, process it through the appropriate update workflow.

**Question 2:** Evidence is stored in an approved region, yet support teams and logs sit elsewhere. Does that suffice to conclude processing routes meet constraints?

No. Access, recipients, telemetry, queues, and copies must all be inventoried. Legal assessment also depends on specific entities and conditions, not solely primary disk location.

**Question 3:** Can the system automatically switch from SMS to email when roaming prevents SMS delivery?

Only if the post-switch plan is allowed by policy and simultaneously satisfies verification, data-route, and anti-abuse conditions. A delivery failure does not itself create authority to lower protection levels.

**Question 4:** A transaction saved a policy snapshot before a provider's approval was revoked. May evidence continue sending per the snapshot?

Do not treat snapshots as a license to ignore revocations. Processing must verify relevant current conditions and switch to an approved option or controlled handling. Snapshots remain needed to explain earlier decisions.

**Question 5:** Does using one global verification level eliminate the need for regional configuration?

No. A uniform verification level does not resolve differences in data routes, contracts, providers, evidence types, languages, operations, or applicable obligations. Those differences must be explicitly represented while preserving security invariants.

**Question 6:** Why not just intersect sets of allowed methods?

Because requirements can apply to evidence combinations and complete plans, not merely individual method names. Email appearing in two sets does not prove email alone suffices for MFA replacement. Evaluate complete plans and handle cases where no plan satisfies all constraints.

## 20. Pre-production design check

A region-aware recovery design should answer these questions:

- Where does the backend obtain applicability scope, and which data cannot be altered by clients?
- Are access location, data region, legal entity, tenant, and language clearly separated?
- Does each plan meet verification requirements for password, MFA, passkey, or device loss?
- Are all provider, helpdesk, log, backup, and DR routes inventoried and approved within scope?
- Do slow or failed channels cause verification downgrades, proof extensions, or multiplied attempt counts?
- Are mid-flow policy changes re-checked before modifying credentials?
- Does failover preserve data constraints, anti-replay, and session revocation behavior?
- Do users receive proper guidance on language, wait times, and accessibility?
- Are source records, deployment decisions, and test results versioned for review upon change?

Region should make recovery decisions more accurate: right applicability conditions, right data routes, right verification methods, and right post-recovery privileges. It should never become a client-editable variable used to bypass account protection.
