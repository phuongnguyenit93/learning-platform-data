# Purpose Limitation: Restricting How Identity Data Is Used

## 1. Data Used for Authentication Is Not Implicitly Authorized for Everything

Purpose limitation is the principle of clearly defining why data is processed and restricting its use to purposes that have been established, reviewed, and permitted.

In IAM, the same data field can serve very different activities. A phone number can be used for account recovery, an email address for sending security notifications, memberships for evaluating permissions, and sign-in history for incident investigation.

Just because a system already possesses data does not mean every service, employee, or analytical model is allowed to use it for a new goal.

For example, An Binh company collects phone numbers to support account recovery. The marketing team wants to use that list to send advertisements. The question is not only whether the marketing team has permission to read the database table, but also whether the data is permitted to be used for marketing purposes in that context.

This lesson focuses on turning purpose limitation into IAM design and operational processes: defining specific purposes, binding data to usage flows, restricting recipients, and controlling reuse.

## 2. Distinguishing Purpose, Operation, and Technical Capability

Three questions must be kept separate:

| Question | Example |
| --- | --- |
| What is the purpose? | Help the account owner recover access |
| What operation needs to be performed? | Read contact info and send a recovery challenge |
| What is the system technically capable of doing? | Querying the entire profile or exporting a user list |

An API permission like reading a profile describes an operational capability, not why that operation is performed. Conversely, an approved purpose does not mean the actor may read every field in the profile.

"Service improvement," "business operations," or "security" can be too broad to guide concrete decisions. A useful purpose helps answer which data is needed, who may use it, and which actions fall outside scope.

A more specific example:

> Verify an account recovery request and send notifications related to that specific recovery attempt, using the contact information managed for this flow.

That description makes it clear that exporting the entire contact directory for a campaign does not belong to the recovery flow, even though both use the phone number field.

Also avoid equating purpose with an application name. An IAM application may perform authentication, account management, user support, and operational reporting. Those activities do not necessarily require the same data or the same usage restrictions.

## 3. Relationship with Other Principles and Controls

Purpose limitation works alongside other controls, though each control answers a distinct question:

| Concept | Core Question |
| --- | --- |
| Purpose limitation | Why is the data processed and what is it used for? |
| Data minimization | For that task, which data is actually needed and at what granularity? |
| Access control | Which subject may perform which operation on the data? |
| Retention limitation | Until what time or condition does the data still need to be kept? |
| Protection in transit and at rest | How is the data protected from unauthorized access or modification? |
| Transparency and user choice | How do users understand and control the related activities? |
| Auditing | Can we trace who processed the data and in which flow? |

An encrypted table can still be misused for an unapproved purpose by someone authorized to decrypt it. An API requiring login can still return excess data. A log kept for a short time can still be diverted to an activity outside the defined scope.

Similarly, a user's one-time consent to an activity is not an unlimited license for every future goal. Record the actual scope and context of that choice rather than using a single blanket flag for all activities.

The design goal is to make controls reinforce one another. Merely tagging data with a purpose label without changing access permissions or processing flows is not enough.

## 4. Describing Purposes Specifically Enough to Enforce

A purpose description should clarify at least the following:

- The intended outcome for the user or operational activity.
- The processing flow and conditions that trigger it.
- The categories of data required.
- Participating principals, services, or recipients.
- Permitted operations.
- Conditions under which the usage need ends.
- The owner responsible for explaining and maintaining the scope.

Example purpose table at An Binh:

| Purpose | Data That May Be Needed | Boundaries to Clarify |
| --- | --- | --- |
| Account sign-in | Identifier and authentication evidence per chosen mechanism | Do not export full profiles to every client |
| Account recovery | Contact info and state of the recovery attempt | Do not use contact lists to send content outside this flow |
| Access permission evaluation | Attributes, memberships, or permissions needed for the decision | Pass only attributes needed for the resource under evaluation |
| Authentication incident investigation | Events, timestamps, and references for correlation | Do not log credentials or open log access to all teams |
| Account lifecycle management | Status and mapping info with authoritative source | Do not copy all source data just because the connector can read it |

This is an illustrative table, not a default permission list. Each system must determine required data based on its actual mechanisms and scope.

A purpose can be versioned. When scope changes, a new version helps distinguish which data and activities were evaluated under which description. However, incrementing a version number does not automatically grant new usage rights; changes still need review before taking effect.

## 5. Mapping Data Along Its Actual Paths

Identity data rarely stays inside a single table. It can traverse directories, identity providers, applications, caches, logs, support systems, and analytics stores.

~~~mermaid
flowchart LR
    A[Identity Source] --> B[Identity Provider]
    B --> C[Application receiving required info]
    B --> D[Account recovery flow]
    B --> E[Audit events]
    C --> F[Cache and application data]
    E --> G[Controlled investigation]
    E --> H[Proposed new use requiring review]
~~~

At each transfer point, ask:

| Question | Example Issue Uncovered |
| --- | --- |
| Why does the recipient need the data? | Client only needs an identifier but receives the whole profile |
| Can less data be returned? | Send eligibility status instead of raw attribute |
| Are extra copies created? | Tokens or responses are written verbatim into logs |
| Where does the data go next? | Support team exports CSV and loads it into analytics store |
| Who controls permissions and retention at the destination? | Recipient keeps a copy longer than the source flow |
| Is the purpose altered at the destination? | Security logs turn into personal tracking reports |

Purpose limitations must follow copies and related derived data. If the primary copy is tightly controlled while exported copies are used freely, source-level restrictions are no longer effective.

Do not inspect only official systems. Temporary files, reports sent through support channels, test data, and copies in diagnostic tools can all become reuse paths.

## 6. Translating Purposes into Configuration and Access Decisions

A structured description can be maintained to link purposes to permitted flows. For example:

~~~yaml
purposeId: IAM_ACCOUNT_RECOVERY_V1
owner: identity_operations
description: Verify and complete account recovery requests
allowedWorkflows:
  - verify_recovery_request
  - deliver_recovery_challenge
allowedDataCategories:
  - account_reference
  - recovery_contact
  - recovery_attempt_state
allowedServiceRoles:
  - recovery_orchestrator
retentionPolicyRef: recovery_data_lifecycle
~~~

This is an illustrative design artifact, not a configuration that guarantees enforcement on its own.

When translating into policy, correlate at least the caller, service, action, data, business workflow, and request context. RBAC can restrict role groups; ABAC can add relevant conditions. Role names alone do not capture full purpose limitations.

An illustrative decision:

~~~text
Permit operation when:
    service identity is verified
    AND service is authorized to run the recovery workflow
    AND there is an active recovery attempt in an appropriate state
    AND operation belongs to the current step of the workflow
    AND requested data is within the allowed set
    AND all other scope conditions are met
~~~

Do not trust a self-asserted `purpose` field from the client without validation. If a client can arbitrarily send `purpose = account_recovery` and receive a contact directory, that label is merely a caller assertion.

Purpose context should be derived or confirmed from controlled server-side workflows: appropriate endpoints, service roles, transaction state, and associated data. Changing a header must not expand permissions.

Even when a request is valid, APIs should still restrict outputs. For example, a support screen might only need partially masked contact information, while the challenge-delivery service sends directly without returning the full value to an operator.

## 7. Limiting Attributes in SSO, Tokens, and APIs

SSO reduces repeated logins, but it can also become a data distribution hub if every application receives the same large profile.

For each client and API, determine what information is actually needed for its purpose. An application that only needs account recognition does not necessarily need date of birth, phone number, all internal groups, or HR profiles.

Design options to consider include:

- Returning an explicit allowlist of attributes instead of automatically serializing the entire user object.
- Restricting claims and recipients per usage flow.
- Separating display data from data required for authorization decisions.
- Avoiding sensitive attributes in tokens if the recipient does not need them.
- Controlling whether tokens, responses, and claims are written to logs or diagnostic tools.

A signed token does not inherently hide contents from parties able to read the token. Signing and limiting data exposure serve different goals.

An OAuth scope may describe API call capabilities, but a scope name alone does not prove every use of the data aligns with the purpose. Controls must continue at the API, where the data is processed, and when it is forwarded.

Context- or recipient-specific identifiers can reduce some cross-correlation compared to using the same ID everywhere. However, auxiliary data, mapping tables, or other signals can still link individuals. Do not treat changing identifiers as an anonymity guarantee.

## 8. Security Logs Are Not an Unrestricted Data Source

Audit logs must support investigation and accountability. Those goals do not require recording every piece of information available in a request.

A login event can typically record event type, timestamp, outcome, and an appropriate reference without recording passwords, MFA codes, tokens, or the full profile.

Having collected logs for incident investigation does not automatically permit repurposing logs for every report about people. For instance, using sign-in timestamps to rank performance or infer working hours is a different activity that requires review under its own scope.

Even within security, the word "security" needs specificity. Investigating a confirmed incident, detecting anomalous login attempts, and building a dataset for a new model can differ in data, recipients, duration, and linkability.

Log access can be tiered by need:

| Need | Restriction Approach |
| --- | --- |
| Monitoring system health | Aggregate metrics without direct identities |
| Tracing a failed flow | Transaction references with selected diagnostic fields |
| Investigating account-related events | Detailed access scoped by role and case |
| Exporting data for another activity | Separate review of purpose, scope, and recipients |

Reducing direct identifiers helps, but it does not make all logs anonymous. A sequence of events, account codes, or a combination of timing and context can still tie back to a person.

Permission to read logs and permission to resolve references to real identities can be separated where appropriate. Detailed lookup or export operations also need corresponding audit evidence.

## 9. Controlling Proposals to Use Data for a New Purpose

Purposes can evolve with product and operational needs. The issue is not banning all changes, but avoiding automatic reuse merely because the data already exists.

For instance, an analytics team wants to use account recovery history to train a behavioral prediction model. Before transferring data, clarify:

1. Which specific problem the model solves and whether it needs identity data.
2. How the new activity differs from the original collection purpose.
3. How users and stakeholders are informed of the usage context.
4. Which data, granularity, and linkability are genuinely needed.
5. Which parties receive the data and who else it may be forwarded to.
6. New risks to data subjects and to the system.
7. Who owns the authorization decision, applicable conditions, and accountability.
8. Changes needed in flows, permissions, retention, and information provided to users.

The outcome may be not using that dataset, using more suitable aggregated data, generating synthetic data, narrowing scope, or launching a new activity with established conditions.

Do not start by copying data to a new system and evaluating afterward. Once a copy has been distributed, it is hard to recall and hard to account for every use.

Also do not treat renaming columns, hashing emails, or attaching a new label as sufficient to settle the purpose question. Hashing guessable values can still allow matching; if a mapping table exists, linkability still requires control.

## 10. Data Lifecycle Must Match the Purpose

When a purpose is fulfilled or no longer active, review which data still needs to be retained and which must end use according to the defined design.

Lifecycles can vary across data categories:

| Data Type | Question When Flow Ends |
| --- | --- |
| Recovery challenge | When does it expire and stop being accepted? |
| Temporary transaction state | When is it cleaned up after completion or expiration? |
| Recovery contact info | Is it still used for the corresponding account and purpose? |
| Required audit events | Which parts are retained for traceability and on what schedule? |
| Analytics copies or exports | Who is responsible for ending retention and use? |
| Caches and backups | How does data enter and leave the lifecycle? |

Do not apply the same expiration to everything just to simplify configuration. Short-lived transaction data, active account profiles, and investigative events have different needs.

If a dataset must continue to be retained for another established activity, describe the remaining scope, access limits, and end conditions. Do not use "might need it later" to open indefinite retention.

Deleting a record in the primary system does not prove all copies have ended their lifecycle. Account for queues, caches, export files, support tools, test environments, and backups.

For backups, the design must understand how long copies persist and how stale data is handled upon restore. Restoration must not silently reactivate data-usage flows that were already terminated.

## 11. Recipients and Related Services Must Also Have Boundaries

A service permitted to receive data for one flow is not implicitly permitted to forward it to every other service.

For example, a recovery challenge delivery service may need the destination address and message body. That does not mean it needs internal memberships, full login history, or permission to export account lists.

At a service or recipient boundary, define:

- Which data is transmitted.
- The specific flow and purpose of the transmission.
- Access permissions, retention, and deletion at the recipient.
- Whether forwarding or copying is allowed.
- Evidence required to reconcile execution.
- How data is handled when the flow or integration ends.

Workload identities are not exempt from this issue. A deployment pipeline or automated service may read data about people, or log actions tied to the initiator. Therefore, workload permissions must also be scoped to the data processing flow.

Service accounts with broad permissions simply because they are "internal" increase the likelihood of out-of-purpose data use. Grant just-enough permissions and avoid sharing one credential across activities with different scopes.

## 12. Applying This at An Binh

An Binh has three needs: account recovery, detecting anomalous authentication events, and service health reporting.

The initial design put phone numbers, emails, and sign-in history into one shared store. Support staff and the analytics team could both export the entire table.

The IAM team shifted to a flow-based design:

| Flow | Data Provided | Usage Boundary |
| --- | --- | --- |
| Account recovery | Account reference, contact needed for challenge, recovery attempt state | Only for the corresponding recovery transaction |
| User support | Partially masked info and status needed for explanation | No contact directory exports from support screens |
| Authentication investigation | Events and references needed for the case | Detailed access scoped by permission and investigation bounds |
| Operations dashboard | Counts, outcome categories, and aggregate latency | No need to list individual identities |
| New analytics proposal | Does not automatically receive copies | Review purpose and data design before transmission |

When the marketing team asked for the list of phone numbers from the recovery flow, the system did not treat read access to a shared store as sufficient. The request was handled as a separate data-use proposal with its own owner and decision before any technical change.

When a team wanted to use sign-in logs to evaluate working hours, the IAM team likewise did not infer that having security logs available meant that activity was already in scope. They clearly identified it as a purpose change requiring review.

The design outcome is not just a policy document. APIs are field-restricted, support roles lose bulk export permissions, dashboards use aggregate data, and data export paths have checkpoints.

## 13. Monitoring and Verifying Enforcement

Technical signals can be monitored to detect scope creep:

| Signal | Investigation Question |
| --- | --- |
| API returns additional fields after deployment | Was there a purpose change or accidental over-returning? |
| A role starts bulk-exporting data | Does the activity belong to an allowed flow? |
| A new recipient appears | Have the recipient's data and purpose been defined? |
| Expired data is still being queried | Is the lifecycle mechanism being enforced? |
| Client sets arbitrary `purpose` values | Is server-side decision logic trusting untrusted input? |
| Logs contain intact profiles or tokens | Are there unintended copies? |
| Test data contains real profiles | Did the copy flow exceed the defined purpose? |

These signals help detect issues; they do not by themselves prove the entire system complies with purpose limitation. Human workflows and post-export usage also need governance.

Design verification scenarios include:

- The recovery service can read only data needed for a valid recovery attempt.
- A client changing a purpose label without a corresponding flow receives no extra permissions.
- An API does not return a new field merely because the source data object gained that field.
- Support personnel can complete their work without exporting the entire contact directory.
- Aggregate dashboards do not require viewers to have detailed identity lookup permissions.
- Investigation flows can correlate necessary events without logging credentials.
- When adding a recipient, default configuration does not automatically share all attributes.
- Temporary data and copies follow defined lifecycles.
- After restoration, previously applied restrictions are not bypassed by old data or configuration.

Purpose limitation works when a specific purpose leads to specific boundaries: selected data, validated flows, just-enough permissions, clear recipients, and defined lifecycle endpoints. In IAM, that design protects identity data even when callers are authenticated and the system has the technical capability to read more.
