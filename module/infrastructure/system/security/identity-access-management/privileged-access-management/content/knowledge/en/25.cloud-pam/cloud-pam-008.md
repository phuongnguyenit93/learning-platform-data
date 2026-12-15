# Cloud API session

## 1. What Is a Cloud API Session in Privileged Access Management?

A cloud API session describes an interval of activity during which a human or workload makes requests to cloud APIs under a specific identity and permission set.

Not every platform has a single technical object called an "API session." In practice, the activity may involve a PAM grant, a role activation, one or more credential sets, multiple HTTP connections, and independent requests to various services.

For instance, an operations engineer is approved to inspect the state of a group of VMs in production. The engineer uses a CLI to obtain short-lived credentials and calls APIs to check resources. During the same work window, the CLI may open multiple connections, automatically retry requests, and obtain fresh credentials via a credential provider.

For PAM, the central question is not merely "was a session opened?", but rather:

- Who actually requested access?
- Which identity does the cloud recognize when APIs are called?
- Which credentials were issued, and until when are they valid?
- Which resources and actions are permitted?
- Can the tool automatically obtain subsequent credentials?
- Which evidence links the approval to cloud actions?
- How do we prove access ended at the enforcement point?

A session marked "closed" in a PAM UI does not prove all related credentials or cloud jobs have stopped running.

### Learning Objectives

After this lesson, the learner can:

1. Distinguish governance sessions, credentials, tokens, connections, and API requests.
2. Design API access with scope and duration matched to the task.
3. Correlate original actors with effective principals and cloud actions.
4. Handle refreshes, expiration, retries, and asynchronous tasks.
5. Verify permission revocation and investigate anomalous usage.

## 2. Distinguishing Objects Commonly Lumped Under "Session"

| Object | Function | What Not to Infer |
|---|---|---|
| IdP sign-in session | Authenticates user with identity source | Signing out blocks all issued tokens |
| PAM grant or activation | Allows requesting or using conditional access | Cloud automatically reads and enforces all internal conditions |
| Credential or access token | Used in authentication or API access mechanisms | Holding credentials means every action is permitted |
| Credential provider | Obtains and supplies credentials to SDKs or CLIs | Provider issues only one set for the whole session |
| HTTP/TLS connection | Carries requests and responses | Closing connection equals revoking credentials |
| API request | Single call to a specific operation | API accepting request means business task finished |
| Cloud task | Work that can continue past initial response | Token expiry automatically cancels the task |
| Audit record | Evidence of an observed event | Every piece of data and outcome was fully logged |

### 2.1. Connections Are Not Privilege Boundaries

A tool can reuse one connection for many requests or open a fresh connection per request. Credentials can also be used across many connections and processes if copied.

Thus, the lifetime of a TCP or HTTP connection is not the lifetime of access rights.

If PAM manages only a terminal connection while credentials were exported outside it, dropping the terminal does not guarantee copies elsewhere stop calling cloud APIs.

### 2.2. Business Sessions and Credentials Can Have a One-to-Many Relationship

A 30-minute grant may involve multiple credential retrievals. Conversely, one credential set can perform many actions within the principal's permissions.

Track relationships among:

- Approved request.
- Governance session or activation.
- Credential issuance events.
- Effective cloud principal.
- Resulting actions and jobs.

You do not need to store secrets to build this correlation. Use issuance references, principal identifiers, and platform-provided audit fields.

### 2.3. One Request Is Not Necessarily a Complete Job

For example, a data-snapshot API may return a task ID. The system then keeps processing without requiring the client to hold the initial connection.

PAM must separate permission to submit job creation, read progress, cancel, and download results. Those permissions can have different lifecycles.

## 3. Original Identity, Effective Identity, and Credential Issuer

### 3.1. Original Actor

The original actor is the human or workload starting the access request flow. For example:

- An engineer assigned to handle a change.
- A deployment pipeline for a repository.
- An operational service assigned a workload identity.

Obtain original identity from an authoritative authentication source. A self-typed session name from the client does not prove who is acting.

### 3.2. Effective Principal

The effective principal is the identity the cloud evaluates on API requests. It may be a role session, service account, or application identity.

The effective principal may differ from the original actor. Logging only the effective principal makes multiple users sharing one role hard to separate during investigations.

Conversely, logging only the original actor without knowing the effective principal obscures actual permission sets and access paths.

### 3.3. Issuer, Broker, and Resource Server

- **Issuer** mints credentials or tokens per system mechanisms.
- **PAM Broker** checks requests and coordinates obtaining access.
- **Resource server** protects APIs or resources and enforces access decisions.

A broker may participate only when issuing credentials. Afterward, the client calls cloud APIs directly, bypassing the broker.

This is a vital architectural distinction. A condition checked by the broker at session open is not automatically re-checked on every API call if the resource server has no knowledge of that condition.

### 3.4. Delegation Chains

A flow can pass through multiple identities:

```text
Original user or workload
    -> identity authenticated with issuer
    -> intermediate principal
    -> effective cloud principal
    -> request to resource
```

Not every platform supports the same chaining patterns or retains the full actor chain across all logs. Verify which fields exist and how reliable linking is.

Caller-set session tags or labels become trustworthy evidence only when the source and ability to set them are properly controlled.

## 4. Credentials Across Common Cloud Models

### 4.1. AWS: Temporary Credentials and Session Tokens

AWS temporary credentials consist of an access key ID, secret access key, and session token. Calling APIs with them requires supplying the session token per the corresponding mechanism; they carry an expiration time. SDKs or suitable credential providers can fetch a new set before the old set expires. [AWS IAM — Use temporary credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_temp_use-resources.html).

Distinguish already-issued credentials from the ability to request the next set. A tool automatically fetching a fresh set does not mean the old set's expiration was extended.

### 4.2. Microsoft Identity Platform: Access Tokens and Refresh Tokens

Access tokens are used by clients to call protected APIs. Target APIs validate tokens; clients should use returned metadata to manage lifetimes and treat tokens as opaque rather than relying on decoding them locally. [Microsoft Learn — Access tokens](https://learn.microsoft.com/en-us/entra/identity-platform/access-tokens).

In flows with refresh tokens, refresh tokens can request fresh access tokens. Not all workload authentication flows issue refresh tokens to clients. [Microsoft Learn — Refresh tokens](https://learn.microsoft.com/en-us/entra/identity-platform/refresh-tokens).

Therefore, inventories must record exact flow types and token-renewal capabilities, not merely the current access token's lifetime.

### 4.3. Google Cloud: Short-Lived Credentials for Service Accounts

When generating an access token via service account impersonation under the flow described by Google, the access token is not accompanied by a refresh token. When it expires, impersonation must be run again to obtain a new token. [Google Cloud — Create short-lived credentials](https://docs.cloud.google.com/iam/docs/create-short-lived-credentials-direct).

That does not mean SDKs always require manual human action. A properly configured component can request the next token using its source identity as long as it remains authorized.

### 4.4. Do Not Apply One Lifetime Across All Platforms

Supported lifetimes depend on credential type, issuance flow, policies, principal, and service.

Do not bake assumptions like "all cloud tokens expire after one hour" or "logout revokes all tokens" into designs. Use real issuance and expiration timestamps, and verify re-issuance capability.

## 5. Designing Permission Scope for API Sessions

### 5.1. Valid Authentication Is Insufficient

An accepted credential is only part of an access decision. Systems also evaluate policies and conditions covering principal, resource, and action.

Do not use a single IAM formula for all clouds. How identity policies, resource policies, denies, conditions, and organization limits interact depends on the platform.

At the PAM design layer, verify that valid requests can operate only within approved work scope.

### 5.2. Specify Concrete Business Actions

Instead of writing "production access," write:

> Read status of resources belonging to the identified deployment group to verify an incident, within the approved window.

Then map to required APIs and permissions.

A task may also need auxiliary operations to list or resolve resources. Identify them explicitly instead of granting broad admin rights to avoid permission errors.

Read rights must also be bounded. Reading secrets, downloading objects, or exporting data is not low-impact merely because it alters no configurations.

### 5.3. Scope, Audience, and Resource Are Not Identical

In token mechanisms with audiences, audience identifies the target API or recipient the token is meant for. It does not guarantee the token accesses only one specific resource or performs only one operation type.

Scopes or roles must also be interpreted per the API and authorization model in use. A string `read` in an internal request does not automatically become read-only permissions in the cloud.

If the platform cannot constrain down to an exact resource or condition, document that limitation and pick an appropriate enforcement architecture.

### 5.4. Where Should Grant Conditions Be Enforced?

Options include:

- Target principal holds narrow permissions matched to the task.
- Session or token mechanisms support needed constraints.
- Resource policies or platform conditions enforce constraints.
- A broker holds credentials and runs approved individual actions on the client's behalf.
- A controlled workflow accepts only approved changes.

Evaluate bypass paths. If the client holds broad credentials and can call APIs directly, checks inside an optional proxy will not bound all paths using those credentials.

## 6. Three Clocks: Grant, Credential, and Job

Suppose a PAM session is approved from 09:00 to 09:15. An illustrative credential issued at 09:00 might remain accepted by the target until 09:45.

These times are for analysis only, not defaults of a specific product.

```text
09:00          09:15                         09:45
|---------------|-----------------------------|
PAM Grant       expires
Credential      may still be accepted         expires
```

If the cloud does not check grant state and no extra constraint applies, grant expiration at 09:15 does not stop existing credentials.

### 6.1. Issuance Window and Usage Window

Design separately:

1. Until when can the client request new credentials?
2. Until when will issued credentials be accepted by the target?
3. Until when can the client start new jobs?
4. How far can already-accepted jobs continue?

A broker stopping new issuance at 09:15 addresses only the first question. It does not solve the rest.

### 6.2. Do Not Fake Expiration with Internal Labels

If the cloud issues credentials outlasting the approval window, recording a shorter `expires_at` in the PAM database does not inform the cloud of that limit.

Designs must use constraints the target actually enforces, or pick another pattern such as per-operation execution where credentials are never handed to the client.

If requested deadlines cannot be met, state the technical limit and adjust design. Never report a strict deadline without enforcement evidence.

### 6.3. Refresh Must Account for Remaining Time

When a client needs fresh credentials near the end of the window, the broker or issuer must re-check grant, scope, and remaining time.

Never issue a set whose lifetime exceeds the approved window while assuming the client will stop using it on its own.

Some platforms enforce minimum durations, maximum durations, or other bounds. Handle them per real behavior rather than simply computing a desired duration.

## 7. Flow for Managing a Cloud API Session

```mermaid
sequenceDiagram
    participant U as User or workload
    participant P as PAM Broker
    participant I as Credential issuer
    participant C as Cloud API
    participant L as Audit source
    U->>P: Request task and scope
    P->>P: Verify identity, approval, and duration
    P->>I: Request credential via allowed mechanism
    I-->>P: Credential and issuance metadata
    P-->>U: Provide constrained execution capability
    U->>C: Call API under effective principal
    C->>C: Authenticate and evaluate permissions
    C-->>U: Result or job ID
    C->>L: Audit events per service capability
    U->>P: Request subsequent credential if needed
    P->>P: Re-verify grant before issuing next
```

The diagram shows the case where the client calls cloud APIs directly after receiving credentials. In a credential-holding proxy model, the data path flows through the proxy, and you must verify no broad credential issuance paths leak outside.

### 7.1. Before Issuance

Confirm:

- Actor authenticated at the required level.
- Exact target cloud, tenant, account, subscription, or project.
- Effective principal within the allowed selection scope.
- Task and resources match approval.
- Duration is enforceable.
- Issuance and usage evidence can be linked.
- Mechanisms to halt new issuance and handle existing credentials are defined.

For workloads, use appropriate machine identities and source proofs. Never ask an automated process to enter human MFA and look for ways to save codes to bypass the workflow.

### 7.2. During Use

Tooling must keep current environment and principal clear. A profile named production pointing to another tenant is still the wrong target.

Sensitive operations must verify targets from authoritative info. Never trust only a display name or an environment variable set at session start without checking.

### 7.3. Upon Closure

Closure must stop new credential issuance, handle active permissions per platform capability, reconcile operations, and clean up session-managed credential copies.

Cleaning local caches is part of operational hygiene. It does not prove external copies were invalidated.

## 8. Storing Session Metadata Without Storing Secrets

A governance record may look like:

```yaml
pam_session_reference: PAM-API-DEMO-078
grant_reference: GRANT-DEMO-084

actor:
  stable_reference: engineer-demo-lan
  principal_type: human
  identity_source_reference: workforce-idp-demo

cloud_context:
  provider_reference: provider-demo
  tenant_or_organization_reference: organization-demo-a
  resource_boundary_reference: production-boundary-demo
  effective_principal_reference: operations-reader-demo

task:
  operation_reference: inspect-deployment-state
  resource_set_reference: approved-resource-set-demo
  change_reference: CHANGE-DEMO-217

validity:
  approved_start: "2030-05-14T09:00:00Z"
  approved_end: "2030-05-14T09:15:00Z"

credential_issuance:
  record_reference: ISSUANCE-DEMO-028
  provider_reference: credential-provider-demo
  issued_at: "2030-05-14T09:00:20Z"
  expires_at: "2030-05-14T09:15:00Z"
  secret_material_stored: false

enforcement:
  scope_control_reference: VERIFIED-SCOPE-CONTROL-DEMO
  expiry_control_reference: VERIFIED-EXPIRY-CONTROL-DEMO

lifecycle:
  state: active
  closure_reference: null
```

This is an illustrative schema. Enforcement fields are references to controls requiring verification, not settings that magically create bounds.

### 8.1. Do Not Put These Values in Reports

- Access tokens and refresh tokens.
- Secret access keys.
- Session tokens usable alongside credentials.
- Private keys or client secrets.
- Authentication cookies.
- Full `Authorization` headers.
- Pre-signed URLs still usable to access resources.
- Response payloads containing unneeded secrets or sensitive data.

Credential or token IDs can also be sensitive metadata. Store only when correlation requires it and protect under appropriate classification.

### 8.2. Do Not Use Raw Tokens as Default Correlation Keys

Do not store raw tokens to look up related calls. Prefer platform-supplied issuance or session IDs where available.

If an internal reference is needed, design it explicitly and link via a trusted source. Never assume a client-side request ID automatically appears in cloud audit logs.

## 9. Protecting Credentials in CLIs, SDKs, and Runtimes

### 9.1. Short-Lived Credentials Are Still Credentials

If a still-valid credential is copied, anyone holding it can use it within the bounds allowed by authentication and enforcement conditions.

TLS protects transport, yet does not stop another process authorized to read memory, caches, or outputs from grabbing credentials client-side.

Never treat short-lived tokens as data safe to print to consoles or paste into tickets.

### 9.2. Common Leak Locations

- Command history and transcripts.
- SDK or proxy debug logs.
- Environment variables readable by other processes per OS permissions.
- Cache or config files with overly broad read permissions.
- Artifacts, crash dumps, and terminal screenshots.
- CI variables printed during errors or scripts.
- Synced clipboard contents.
- Config files baked into images or repositories.

Not all platforms or tools store in the same spots. Understand the credential provider and debug modes of your tools.

### 9.3. Keep Credentials Within Appropriate Process Scope

Use managed workspaces, controlled providers, or execution proxies to reduce credential distribution.

If creating a session-specific cache, manage the path, permissions, and lifecycle of that exact cache. Never wipe caches broadly across other users or sessions to close one task.

For workloads, check who can run code under the same identity, read credential-issuing metadata, or alter issuer configurations.

### 9.4. Do Not Decode Tokens Client-Side to Decide Authorization

Clients need expiration and target endpoints, while authoritative authorization decisions reside in the target API's mechanisms.

Decoding a JWT shows readable fields only; it does not verify signature, issuer, or current state. Some access tokens do not even use formats clients can or should interpret.

Use appropriate metadata and libraries for the active flow. Never paste real tokens into external inspection websites just to inspect contents.

## 10. Refresh, Expiration, and Retries

### 10.1. Managing Credential Providers

A credential provider can fetch fresh sets automatically. Thus, design must establish:

- Which source identity does the provider use?
- For which principals can it request?
- Where are re-issuance conditions checked?
- How does the provider stop when the grant expires?
- Are there caches or copies in other processes?
- Who can edit provider configurations?

Stopping one process does not affect other providers using the same source identity.

### 10.2. Do Not Treat Every Error as a Reason to Grant More Permissions

An API failure can stem from expired credentials, missing permissions, wrong resource, wrong audience, rate limiting, network issues, or service health.

Classify errors from platform responses. Never see a generic error code and automatically grant broader roles or infinitely loop authentication.

If permissions genuinely outside approved scope are missing, halt dependent actions and re-evaluate need. Never silently convert a status-read session into an admin session.

### 10.3. Retries Can Cause Repeated Effects

If a client times out after the cloud received a mutating request, retrying may create duplicate resources or repeat business side effects, depending on the API.

Use idempotency mechanisms actually supported by the API, or read back state to reconcile before retrying.

Never assume an arbitrary application-set request ID acts as an idempotency key in the cloud. Nor assume using the same credentials makes two requests collapse into one.

### 10.4. Expiration Mid-Task

When a token expires, fresh requests need valid credentials per target mechanics. Previously accepted cloud jobs may keep running.

If the client loses permission to read job status, record an indeterminate result and use an authorized identity to reconcile. Never pull a shared admin credential just to "finish up."

### 10.5. Concurrency

Multiple workers or threads in the same app may detect impending expiry simultaneously. Providers need suitable coordination to avoid issuance storms.

However, cache optimization must never mix principals, tenants, or grants across distinct sessions. Cache keys must reflect every boundary in the design.

## 11. Asynchronous Jobs and Result-Download Permissions

### 11.1. Separate Permissions Across the Job Lifecycle

A data export workflow may involve distinct capabilities:

1. Initiate export.
2. View progress.
3. Cancel export.
4. Read output artifacts.
5. Generate or share download links.
6. Delete artifacts.

Granting one capability does not imply granting the rest.

An API named read or list may also return URLs carrying access capability. Classify by data and impact, not just HTTP verb.

### 11.2. Token Expiry Is Not a Cancel Button

If a job was accepted by the cloud at 09:10, client token expiry at 09:15 does not prove the job halted then.

Design must define how far approved jobs run, who monitors them, who holds cancel rights, and who receives outputs.

When policy demands stopping the job too, use platform-supported cancellation or containment mechanisms and verify state afterward.

### 11.3. Artifacts Have Separate Lifecycles

An output file or download URL may remain usable after the initial API session closes.

Manage lifetime, read rights, and sharing of artifacts as part of the workflow. Never drop live URLs into shared logs or support reports if they grant access.

Ending the session does not undo data previously downloaded or shared.

## 12. Auditing a Cloud API Session

### 12.1. Multiple Evidence Layers Needed

| Source | Helps Answer | Limitations |
|---|---|---|
| IdP | How did the source identity authenticate? | Does not fully show cloud APIs called |
| PAM | Who was approved, for what, for when? | Does not prove all calls went through broker |
| Credential issuer | Which principal received credentials and when? | Issuance does not prove usage |
| Control-plane audit | Which configs or resources were affected? | Does not replace all data-access logs |
| Data-plane audit | Which data activities were recorded? | Depends on service and settings |
| Client or workflow | What intent and state did the run have? | Can be missing or untrustworthy if client compromised |
| Resource state source | What is the final current state? | Current state does not replace full history |

No single source answers every question on its own.

### 12.2. Log Coverage Must Be Verified per Platform

AWS CloudTrail distinguishes management events and data events. Do not assume recording management events covers all data accesses. [AWS CloudTrail — Logging management events](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/logging-management-events-with-cloudtrail.html).

Azure Activity Log mainly covers control-plane operations; resource logs cover in-resource activity and require diagnostic settings. Activity Log also does not cover every request denied at authentication or authorization. [Microsoft Learn — Activity log](https://learn.microsoft.com/en-us/azure/azure-monitor/fundamentals/activity-log).

Google Cloud separates Admin Activity, Data Access, System Event, and Policy Denied audit logs. Read coverage and configuration details per service, especially for Data Access. [Google Cloud — Cloud Audit Logs](https://docs.cloud.google.com/logging/docs/audit).

A conclusion of "saw no API call" is meaningful only within the services, event types, and timeframe genuinely observed.

### 12.3. Useful Correlation Fields

A normalized event can hold:

```yaml
event_reference: CLOUD-EVENT-DEMO-602
event_time: "2030-05-14T09:06:12Z"
ingest_time: "2030-05-14T09:06:40Z"

identity:
  effective_principal_reference: operations-reader-demo
  original_actor_reference: engineer-demo-lan
  original_actor_attribution: linked-from-trusted-issuance-record

context:
  cloud_boundary_reference: production-boundary-demo
  pam_session_reference: PAM-API-DEMO-078
  grant_reference: GRANT-DEMO-084
  issuance_reference: ISSUANCE-DEMO-028

operation:
  service_reference: compute-service-demo
  action_reference: inspect-resource-state
  resource_reference: resource-demo-19
  request_reference: PROVIDER-REQUEST-DEMO-402
  outcome: success

evidence:
  provider_event_reference: ORIGINAL-EVENT-DEMO-602
  source_reference: cloud-audit-source-demo
```

This is an illustrative normalized event. Not every cloud provides all of these fields out of the box.

If original actor is inferred by a join, record the source and join confidence. Never present it as directly asserted by the cloud when the raw event omitted it.

### 12.4. Event Time vs. Ingestion Time

Logs ingested after a grant expires can describe actions occurring before expiry.

Investigations must compare event timestamps, credential issuance times, revocation times, and clock skew appropriately. Never inspect only SIEM ingest timestamps and conclude credentials were used post-revocation.

## 13. Multi-Layer Session Revocation and Closure

### 13.1. Halt New Credential Issuance

You may need to stop grants, activations, credential-request rights, or federation conditions per supported mechanisms.

Check whether providers can use an alternate source path to keep requesting. Removing access at one broker is insufficient if the actor can still obtain the same principal directly.

### 13.2. Handle Existing Credentials

Pre-expiry revocation capability depends on platform, credential type, and target service.

Designs may need session invalidation mechanisms, deny conditions, permission changes, or other provider-supported measures. There is no universal logout command applying to every Cloud API session.

For token types blocked only at expiry or when targets check specific conditions, document the remaining window and use stronger measures if faster containment is required.

### 13.3. Remediate Created Effects

A privileged session may have created new role assignments, trusts, keys, workloads, or jobs.

Those objects do not disappear merely because initial credentials lose validity. Compare against approved content and remediate unauthorized edits or temporary rights.

### 13.4. Client-Side Cleanup

You may need to stop managed processes, wipe session-scoped credential copies, halt providers, and close workspaces.

This is a supplemental control. Never treat "cleared local cache" as proof that credentials were revoked in the cloud.

### 13.5. Read Back State and Run Safe Access Checks

Session closure outcomes must prove:

- No new credentials can be obtained outside authorization.
- Requests using associated credentials are handled per revocation policy.
- Jobs and artifacts follow lifecycle contracts.
- No unapproved temporary permissions or spawned paths remain.
- Closure evidence correlates to the original session.

Pick low-impact authorized checks. Never make hazardous modifications just to prove credentials lost access.

## 14. End-to-End Scenario: Deployment Verification Session

Engineer Lan is approved from 09:00 to 09:15 to read resource state for a deployment. Tooling uses a provider retrieving credentials for a dedicated verification principal.

### 14.1. Expected State

- Original actor is Lan; effective principal is the defined verification identity.
- Target is the exact approved production environment.
- Only APIs and resources serving the task are in scope.
- All credential issuances link to the same grant.
- Expiration mechanism is controlled by the target or authoritative execution path.
- Past the window, no further out-of-approval access is granted.
- Logs adequately correlate verification calls with the session.

### 14.2. Sub-scenario A: Tool Requests Fresh Credentials at 09:14

You cannot simply see 1 minute remaining on the grant and issue a set lasting dozens of minutes without matching controls.

The broker must evaluate remaining time and platform enforcement capabilities. If mechanics cannot satisfy the bound, refuse further issuance or switch to an approved alternative to finish within scope.

Never auto-extend the grant just because an SDK wants to continue.

### 14.3. Sub-scenario B: An API Reports Missing Permission

Determine whether that API belongs to the task and approved grant.

If a needed auxiliary read was omitted, follow the permission-amendment flow. If it is an out-of-scope write operation, denial is the right outcome.

Never switch to a broad admin principal just to clear the error.

### 14.4. Sub-scenario C: Request to Start an Out-of-Scope Job

The tool includes a diagnostic data-export button. Although named like a check, it creates a job and artifacts containing data.

A status-read grant does not authorize that job. Evaluate job-creation permissions, data contents, storage destination, and recipients before granting.

### 14.5. Sub-scenario D: Log Arrives at 09:18

Inspect the event timestamp and associated credentials. This could be a delayed log for a 09:13 call, or a fresh call past the window.

The two cases yield different conclusions. Ingest time alone cannot establish a violation.

## 15. Detecting Anomalous Usage

### 15.1. Signals to Monitor

- Credentials used outside approved targets or environments.
- One actor requesting credentials for multiple sensitive principals outside tasks.
- Credential issuance rate spiking inconsistently with workload patterns.
- Permission-granting, credential-creating, or log-altering APIs appearing in check-only sessions.
- Activity uncorrelated to any grant or issuance record.
- Fresh issuance requests after session revocation.
- Credentials used from sources inconsistent with defined binding mechanisms.
- Usage past the time it should have been blocked at the target.
- A job producing data or download links outside approved scope.

These are signals to investigate. New IP addresses can result from proxies or infra shifts; familiar IPs also do not prove the process holding credentials is legitimate.

### 15.2. Distinguish Operational Errors from Compromise Indicators

A burst of expiration errors may come from a provider failing to renew. A burst of permission errors may follow a deployment changing called APIs. Either can also appear during credential abuse.

Combine actor, effective principal, job, source, resource, action, and timing. Do not judge solely by error counts.

### 15.3. Useful Operational Metrics

Track percentage of sessions correlating original actor to APIs, percentage of issuances lacking valid grants, count of unexpected spawned permissions, and target-measured revocation latency.

Also monitor lost log sources, percentage of events missing principal or request references, and services lacking proper auditing.

Few alerts do not prove low risk when visibility is missing.

## 16. Responding to Suspected Session Credential Compromise

An investigation workflow can include:

1. Identify affected credentials or issuance records without spreading secrets.
2. Identify actor, effective principal, targets, and actual permissions.
3. Halt new issuance across related source paths.
4. Apply credential blocking or permission limits supported by the platform.
5. Contain suspected compromised processes, workloads, or devices.
6. Review executed APIs and spawned permissions, trusts, jobs, or artifacts.
7. Preserve evidence and verify target-side containment.
8. Restore legitimate work using verified identities and environments.

Never assume changing a source password or rotating one key revokes previously issued tokens. Check real mechanics.

Nor should you merely wait for tokens to expire if a self-reissuance route or newly minted credential exists. Address continued access acquisition too.

Scope containment tightly once information permits. A principal shared across many services enlarges the blast radius of disabling it, illustrating the value of upfront identity separation.

## 17. Verifying API Session Design

Checks below use authorized test resources and identities.

| Category | Scenario | Expected Evidence |
|---|---|---|
| Identity | Ineligible actor requests target principal | Receives no usable credentials |
| Target | Client picks wrong tenant or resource boundary | Blocked or caught prior to sensitive actions |
| Scope | Calls API outside approved task | Target or mandatory enforcement path denies |
| Duration | Tests before, during, and after window | Behavior matches published controls |
| Refresh | Provider requests next set near grant end | Does not create window past approved scope |
| Revocation | Halts grant while credential still valid | Time new requests get blocked is measured |
| Cache | Runs two grants with distinct principals | Credentials and contexts never mix |
| Retry | Simulates timeout after request received | No unintended duplicate effects |
| Async | Token expires while job runs | Job and result-read rights obey separate contracts |
| Audit | Calls representative control & data planes | Right log sources and identity links present |
| Secrets | Enables tool error or debug mode | No tokens or credentials leak into reports |
| Bypass | Attempts calling outside proxy where allowed | Does not bypass designed control bounds |

Record credential type, target, test timestamp, and outcome. "Logout succeeded" does not replace evidence from the target API.

If a case cannot be verified due to missing logs or representative environments, document the limitation. Never turn unverified areas into a PASS.

## 18. Analysis Exercise

An engineer receives a 15-minute PAM session to view system status. The CLI obtains credentials valid longer than the PAM session, and a provider keeps requesting fresh ones via a still-permitted source identity.

The engineer closes the PAM browser on time. Another CLI process keeps running. Meanwhile, a job was created with a result download link. Operations checks only sign-in logs and concludes all access ended.

Analyze:

1. How many distinct lifecycles exist in this scenario?
2. What did closing the browser affect, and what did it fail to prove?
3. Which new credential issuance paths must be inspected?
4. Which log sources are required to see executed APIs and jobs?
5. How can access be terminated without missing artifacts or spawned permissions?
6. What design changes are required to enforce the 15-minute window?

### Analysis Guide

There are at least the grant lifecycle, browser session, issued credentials, provider re-issuance capability, CLI process, cloud job, and artifact download rights.

Closing the browser does not prove old credentials are blocked or that the provider cannot fetch new ones. Inspect issuers, source rights, caches, and related principal assumption paths.

Sign-in logs cover only one link in the evidence chain. You need credential issuance audits, cloud API logs, job state sources, and artifact access logs.

Closure must address new issuance, existing credentials, and capabilities spawned during the session. Measure enforcement at the target rather than merely flipping status in PAM.

To hold a 15-minute window, use mechanisms the enforcement point understands and checks. If the platform or credential type cannot meet that, pick a different principal, workflow, or execution path with verified bounds.

## 19. Key Points to Remember

A cloud API session is an activity chain carrying identity, permissions, credentials, and evidence; it is more than a connection or terminal window.

Manage grant lifetime, credential lifetime, re-issuance capability, and spawned job lifecycles separately.

PAM must correlate original actor, effective principal, approval, issuance, and real actions. Protecting secrets means keeping secrets out of audits.

Session closure is complete only after verifying the exact access paths to block and handling related permissions, jobs, or artifacts per approved scope.
