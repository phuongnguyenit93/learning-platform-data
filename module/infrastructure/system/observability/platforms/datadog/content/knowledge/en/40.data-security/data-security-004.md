# Managing API Keys, Scoped Application Keys, and Client Tokens

A Datadog Agent sending metrics, a script reading a dashboard, and a browser sending RUM events require different types of credentials. Sharing one key across everything makes it hard to identify usage locations, grant permissions, and replace keys when needed. Putting a backend key into a JavaScript bundle also exposes the credential in an environment users can read.

Key management involves choosing the right type, assigning an owner, granting appropriate permissions, storing and distributing in the right place, testing the task, and rotating/revoking with tracking. The goal is to keep collection and investigation paths working while limiting impact if a credential is used unexpectedly.

This lesson uses three illustrative components: the `checkout-api` Agent, a `dashboard-auditor` job that only reads one dashboard, and the `shop-web` application sending RUM. Key names and secret paths below are example designs, contain no real key values, and do not require creating keys in an account to read the lesson.

## 1. Choose the Right Credential Type for the Task

| Type | Typical Task in Lesson | Appropriate Usage Location |
| --- | --- | --- |
| API key | Agent or tool sending telemetry per API requirement | Backend, Agent, CI, or controlled environment |
| Scoped application key | Job calling APIs to read/manage resources per granted permissions | Controlled backend or automation |
| Client token | Browser/mobile sending data via supported SDK | Client-side application |

Datadog uses API keys for reporting access; many data-access APIs also require an application key under the key-pair mechanism. Check the specific endpoint's requirements rather than assuming every API needs only one key just because the Agent can send data. [API Authentication](https://docs.datadoghq.com/api/latest/authentication/).

API keys belong to an organization. Separate credentials and records by actual organization/site; a key name containing `prod` is not proof it belongs to the production organization. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/).

### Note on Options for New Integrations

Datadog documentation now includes Personal Access Tokens and Service Access Tokens for API access: they work standalone, carry scopes, and offer expiration options different from application keys. When designing new integrations, check current recommendations and tool capabilities; this lesson focuses on managing API keys, application keys, and client tokens in flows that require them. [Personal Access Tokens](https://docs.datadoghq.com/account_management/personal-access-tokens/), [Service Access Tokens](https://docs.datadoghq.com/account_management/service-access-tokens/).

Do not switch a working deployment to a new token type by dropping an arbitrary string into every configuration field. Confirm the client/endpoint supports that mechanism and run separate verification before switching.

## 2. Distinguish Authentication from Action Permissions

Two questions must be verified independently:

- **Is the credential valid?** Is it recognized by the system in the target organization/site?
- **Is the action permitted?** Do the identity and scopes allow the needed endpoint, action, and resource?

A valid API key does not prove an application key has permission to read logs or edit monitors. An application key scoped to read dashboards also does not prove it can read every underlying data type a dashboard uses.

```mermaid
flowchart LR
    A["Consumer: Agent / job / SDK"] --> B["Right credential type"]
    B --> C["Right organization and site"]
    C --> D["Valid credential"]
    D --> E["Sufficient permissions for endpoint/resource"]
    E --> F["Actual task works"]
```

This diagram is a verification sequence, not a new permission mechanism. Read exact API responses and requirements at each step.

### Do Not Equate Ingestion with Administrative Permissions

An Agent typically needs credentials for sending telemetry, without needing an extra application key just to feel fully configured. Conversely, a job managing dashboards/monitors may need corresponding API permissions; an API key used for ingestion does not grant those automatically.

When documenting records, avoid generic labels like "Datadog token." Use explicit credential type, purpose, and consumer so operators do not put a client token in an API key slot or place administrative keys in a browser.

## 3. Design Scopes for Application Keys

Start from the list of operations the tool actually needs to perform, not from the key creator's permissions. For `dashboard-auditor`, the illustrative requirement is reading a known dashboard definition, comparing it with expected config, and outputting an internal report.

| Job Requirement | Permission to Consider | Not Implied by This Requirement |
| --- | --- | --- |
| Read dashboard definition | Endpoint's dashboard read permission | Edit/delete dashboard |
| Write check result report | Permission on corresponding report storage | Datadog user administration |
| Run on schedule | Stable automation identity | Using an administrator's personal application key |

The `GET /api/v1/dashboard/{dashboard_id}` endpoint requires `dashboards_read`. Use endpoint documentation to list permissions instead of guessing from product names. [Get a dashboard](https://docs.datadoghq.com/api/latest/dashboards/get-a-dashboard/).

With scoped application keys, Datadog grants only selected scopes; the owner must also hold the permissions required to delegate. Scope names are case-sensitive. Changing the owner's role does not automatically update configured scope lists, so keys must be reviewed separately when permissions change. [Application key scopes](https://docs.datadoghq.com/account_management/api-app-keys/#scopes).

### 3.1. Verify Saved Scopes, Not Just the Selection Screen

A design workflow can be:

1. List endpoints and actions the tool uses.
2. Select the right owner and confirm owner permissions.
3. Create or edit the application key with an intentional set of scopes.
4. Re-read the saved configuration and compare against the expected list.
5. Run a read operation with controllable scope.
6. Record unnecessary permissions excluded from design.

Do not assume a new application key is read-only by default. If explicit scoping was not chosen, check effective permissions before handing it to a job. Nor should you treat an empty scope list as an automatic "deny all"; verify the behavior of the key creation mechanism in use.

### 3.2. Scopes Do Not Replace All Data Boundaries

`dashboards_read` describes an operational capability, not a condition like `service:checkout-api` in a query. Do not treat naming a key `checkout-prod-read` or adding a filter in code as an independent access boundary.

If there is a requirement to restrict resources or data, inspect RBAC and corresponding product/resource restriction mechanisms. Save scopes alongside owner and verified limits; do not promise "key only reads one service" when the only evidence is that the job intentionally queries one service.

### 3.3. When a Tool Reports Insufficient Permissions

Before adding more scopes, check the actual endpoint, HTTP method, organization/site, and owning identity. A client may call extra endpoints to discover resources or check settings; determine whether that is a real requirement or an unused feature.

If adding a permission is needed, record the endpoint creating the need and re-test the task. Do not switch to an Admin key just to make 403 go away and leave that configuration in place long term. "The job runs" does not prove permissions are right-sized.

## 4. Choose an Appropriate Owner for Automation

An application key is tied to a user or service account. For long-running team jobs, a service account identity decouples automation lifecycle from an individual person.

Datadog describes service accounts as non-interactive accounts that can own application keys. Personal keys stop working when that user account is disabled; service accounts avoid direct dependency on an employee leaving the team. [Service Accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/).

An illustrative structure:

```text
Service account: svc-dashboard-auditor
Purpose: read dashboard config for internal checks
Operational owner: platform-observability
Application key: dashboard-auditor-read
Expected scope: dashboards_read
Consumer: a defined scheduled job
Secret reference: reference path in the organization's secret manager
```

Names and owners in the example are management records, not account creation commands. A service account still needs selected roles/permissions; creating the account does not mean all its keys are automatically restricted properly.

If using a personal application key for a short experiment, clearly record consumer, purpose, and revocation condition. Do not turn that experiment into a shared system without updating owner, records, and distribution paths.

## 5. Document Keys Without Copying Secrets

Management records answer who is accountable, where a key is used, and when it can be revoked. They are not a vault for key values.

| Record Field | Illustrative Example | Operational Value |
| --- | --- | --- |
| Type and name | Application key / `dashboard-auditor-read` | Select right verification method |
| ID or management identifier | ID taken from authorized management UI | Reference without putting secret in tickets |
| Organization and site | Confirmed organization, actual site | Avoid sending to wrong destination |
| Identity owner | `svc-dashboard-auditor` | Know related lifecycle and permissions |
| Operational owner | platform-observability team | Someone to handle job failures |
| Consumer | Known job, namespace, or Agent group | Assess impact when rotating keys |
| Saved scopes | `dashboards_read` | Compare against endpoint requirements |
| Secret reference | Path and version in secret manager | Locate exact distributed version |
| Last verification | Timestamp, test type, result | Evidence of actual usage |
| Replacement plan | Schedule, owner, end condition | Avoid keeping keys with no remaining purpose |

Do not write full keys into dashboard descriptions, deployment logs, tickets, or this table. When discussing a credential, use its ID, management name, and secret version. Secret references must also be distributed in line with how the organization manages infrastructure.

### Separate by Manageable Boundaries

Group consumers so you know who is affected upon revocation: for instance, one infrastructure group's Agents and a dashboard audit job use separate records. You do not have to create a key per process; nor should you lump everything onto one key simply because initial setup is faster.

Key separation is a traceability and lifecycle decision. Naming by `env` does not create a permission boundary in Datadog. Verify organization and permission mechanisms instead of treating naming conventions as isolation proof.

A "last used" field, if present, is only one signal. Monthly jobs, standby machines, or rarely triggered pipelines may not appear in the observation window. Before revoking, cross-check deployed configurations and consumer lists, not merely recent traffic.

## 6. Store and Distribute Backend Keys

API keys and application keys must go through the system's secret management mechanism. The flow should include a workload identity authorized to fetch secrets, an appropriate transport path, and secret read permissions scoped by consumer.

```mermaid
flowchart LR
    A["Secret manager"] -->|"Authorized workload fetches"| B["Backend Agent / job"]
    B -->|"Request matching credential type"| C["Confirmed Datadog site"]
    D["Management record: ID, owner, consumer"] -. "Version reference" .-> A
```

The record contains no secret values. Someone reading the record does not thereby gain permission to pull keys from the secret manager.

### 6.1. Secrets Must Be Saved Immediately During Creation

For service account application keys, Datadog shows the value only at creation time. If lost, you must create a replacement key via the appropriate process. Prepare the storage location and access permissions before clicking create, then confirm the secret saved successfully. [Service Accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/).

Do not use clipboards or group chats as long-term transit storage. The key creator must finish the task with a record showing owner, secret reference, and intended consumer; finishing creation without knowing where it is stored is not a completed deployment step.

### 6.2. Secret References in Agent Configuration

Datadog Agent supports fetching secrets via a configured backend using `ENC[<secret_id>]` reference syntax. The example below only illustrates the reference field; it is not a standalone runnable Agent configuration. Select the backend, workload permissions, and secret ID syntax appropriate for the backend/Agent version in use. [Agent Secrets Management](https://docs.datadoghq.com/agent/configuration/secrets-management/).

```yaml
# Illustrative snippet; the corresponding secret backend must be configured first.
api_key: ENC[<secret_id_for_chosen_backend>]
```

The string `ENC[...]` does not mean an API key typed into the file is automatically encrypted. It requires a functioning secret resolution mechanism; a consumer lacking permission to fetch the secret will still fail.

For CI jobs, the CI secret store is one distribution option, but you must restrict which workflows/jobs can read it. Updating a value in the secret store also does not prove running processes loaded the new version; verify injection method, startup timing, and consumer reload behavior.

### 6.3. Avoid Exposure During Diagnostics

Verification examples in this lesson read secrets from pre-populated environment variables. This is an interface for illustrative scripts, not advice to store permanent keys in shell profiles.

- Do not hardcode keys into repositories, container images, or shared configuration files.
- Do not pass keys in URLs; use headers per API documentation.
- Do not print the entire environment, request headers, or HTTP configuration objects when troubleshooting.
- Do not enable HTTP tracing and paste raw output into widely readable tickets.
- Do not rely solely on CI secret masking: transformed values or other tools may print in ways masking does not recognize.

When sending evidence, keep only test type, HTTP code, timestamp, consumer, site, and permitted management identifiers. Inspect error content before attaching, as client logs can include unexpected details.

## 7. Validate Keys First, Then Test the Real Task

A deployment workflow should have two layers: credential validation and running the minimal required task. Passing the first layer does not substitute for the second.

### 7.1. Validate an API Key Separately

`GET /api/v1/validate` checks an API key. On success, the response includes `valid: true`; this is not a test of an application key or its scopes. [Validate API key](https://docs.datadoghq.com/api/latest/authentication/validate-api-key/).

The PowerShell example below is intended for an environment securely provisioned with secrets. It creates or modifies no Datadog resources. `DD_SITE` must be the organization's exact site, such as `datadoghq.com` or `datadoghq.eu`, not the dashboard page URL.

```powershell
if ([string]::IsNullOrWhiteSpace($env:DD_SITE) -or
    [string]::IsNullOrWhiteSpace($env:DD_API_KEY)) {
    throw 'Missing site or API key in provisioned environment.'
}

# DD_SITE is supplied by trusted deployment configuration.
$baseUri = 'https://api.' + $env:DD_SITE
$validation = Invoke-RestMethod `
    -Method Get `
    -Uri ($baseUri + '/api/v1/validate') `
    -Headers @{ 'DD-API-KEY' = $env:DD_API_KEY } `
    -ErrorAction Stop

if ($validation.valid -ne $true) {
    throw 'API key not verified as valid.'
}
'API_KEY_VALIDATION=PASS'
```

Only run the script with a site confirmed in controlled configuration: the script sends credentials to a host built from that value. Do not accept arbitrary `DD_SITE` from external input or swap hosts to probe connections.

Do not conclude from a successful validation that the Agent has already sent metrics. Beyond authentication, collection config, networking, queues, and ingestion paths must be verified with real data.

### 7.2. Validate the API Key and Application Key Pair

Datadog provides `GET /api/v2/validate_keys` to check the two keys used for requests. With the key-pair mechanism, send the exact headers per authentication documentation; a successful response is `status: ok`. That is a lightweight authentication check, not proof of permission to call every API. [Validate API and application keys](https://docs.datadoghq.com/api/latest/key-management/validate-api-and-application-keys/), [API Authentication](https://docs.datadoghq.com/api/latest/authentication/).

If migrating to PAT or SAT, test the corresponding bearer token mechanism separately; do not mix results across credential types in audit records.

### 7.3. Execute the Read Needed by the Job

For `dashboard-auditor`, key evidence is reading the expected dashboard. The snippet below uses the key-pair mechanism and assumes `DD_SITE`, `DD_API_KEY`, `DD_APP_KEY`, and `DD_DASHBOARD_ID` are provided in the runtime environment. `DD_APP_KEY` is the variable name in this example.

```powershell
foreach ($value in @(
    $env:DD_SITE, $env:DD_API_KEY,
    $env:DD_APP_KEY, $env:DD_DASHBOARD_ID
)) {
    if ([string]::IsNullOrWhiteSpace($value)) {
        throw 'Missing configuration for dashboard read check.'
    }
}

$baseUri = 'https://api.' + $env:DD_SITE
$dashboardId = [uri]::EscapeDataString($env:DD_DASHBOARD_ID)
$dashboard = Invoke-RestMethod `
    -Method Get `
    -Uri ($baseUri + '/api/v1/dashboard/' + $dashboardId) `
    -Headers @{
        'DD-API-KEY' = $env:DD_API_KEY
        'DD-APPLICATION-KEY' = $env:DD_APP_KEY
    } `
    -ErrorAction Stop

if ($dashboard.id -ne $env:DD_DASHBOARD_ID) {
    throw 'Result does not match dashboard under test.'
}
'DASHBOARD_READ=PASS'
```

This snippet outputs only the test result. Do not print the full response containing dashboard configuration to CI logs when the report only needs to know the read succeeded.

A successful read together with the saved scopes list provide complementary evidence. If you need to verify a blocked action, run a test in an isolated environment, on test-dedicated resources, following approved procedures. Do not call DELETE on a production dashboard to prove a key lacks delete permission.

## 8. Manage Client Tokens in Client-Side Applications

Client tokens serve data ingestion paths of supported SDKs. For Browser RUM, the token appears client-side and can be read by users. It does not grant Datadog data read capabilities like backend keys; it still must be managed to prevent unintended ingestion. Datadog recommends rotating tokens and offers bot filtering or authenticated proxy options depending on need. [RUM Data Security — Client token](https://docs.datadoghq.com/data_security/real_user_monitoring/#client-token).

Do not solve the token appearing in the bundle by replacing it with an API key or application key. Both backend key types must stay inside controlled environments; SDKs must receive the credential type supported by the product.

### 8.1. Tie Tokens to Application Profiles and Releases

For `shop-web`, the record can capture:

```text
Consumer: Browser RUM of shop-web
Credential type: client token
Organization/site: confirmed value
Operational owner: web-platform team
Usage config: SDK configuration of the web release
Ingestion evidence: tagged test session in test environment
Replacement plan: update config, deploy, verify, revoke old version
```

Records must track which releases received the token and which devices/bundles might still run old versions. The goal is to avoid revoking a token only to discover an un-updated client still uses it.

The token is only one part of SDK configuration. If RUM shows no data, check application config, site, SDK initialization, connectivity, and how the right session/time range is searched. Do not immediately conclude the token is wrong when data sits under another filter or time window.

### 8.2. Being Public Does Not Mean Abandoning Lifecycle

An ingestion token used unexpectedly can generate noisy data and increase collection volume. Watch for anomalies such as unusual origins, event spikes, unfamiliar services/apps, or sessions mismatched with product traffic. These are signals to investigate, not standalone proof of token abuse.

Do not assume a client token automatically locks to a domain just because it is placed in one application. If tighter origin control is needed, evaluate product-supported mechanisms and appropriate proxy architectures; verify with actual requests in a test environment.

A new token in a web deploy does not switch open browser tabs to the new version. Caches, CDNs, long-lived sessions, and un-upgraded mobile apps may continue using prior configuration. Transition plans must address those consumers, observation windows, and when support for the old version ends.

## 9. Rotate Keys via an Evidence-Backed Transition

Key rotation means moving consumers to a new credential and ending usability of the old credential. Merely creating an additional key and leaving both active indefinitely increases the number of credentials to manage without ending the old lifecycle.

Below is a proposed operational procedure for scheduled rotation or owner changes. It must be adapted to the system's secret distribution and consumer characteristics.

| Phase | Action | Evidence to Advance |
| --- | --- | --- |
| Preparation | Inventory consumers, owners, permissions, and reload methods | Know where updates are needed and who handles them |
| Create new version | Select type, owner, and required scopes | New config matches design |
| Store and test | Save secret/version, validate, and run task test | New credential accepted and task runs |
| Canary rollout | Switch one observable consumer | Consumer actually loads new version |
| Full rollout | Update remaining consumers | Rollout checklist with per-location outcomes |
| Revoke old version | Terminate old credential access | Revocation status confirmed |
| Post-revocation watch | Monitor job errors or telemetry gaps | Detect and fix leftover dependencies |

### 9.1. Example with dashboard-auditor

Suppose the job runs daily. Create a new application key with defined owner and scopes, store it as a new secret version, then run the dashboard read test using the new credential in a controlled environment.

Next, point the job configuration to the new version and observe an actual run with evidence from the job itself. Record deployment/job name, timestamp, secret version, and result. Do not print the secret into output to prove it changed.

A successful manual run on an operator's laptop does not prove the scheduler picked up the new version. Check the actual running process, resolved config, and schedule; wait appropriately for the consumer's cycle rather than picking an arbitrary wait time.

Only revoke the old key after meeting defined cutover criteria. Then monitor for authentication errors in the expected consumer and any other jobs that might still hold old references. If a missed consumer is found, provision the new version properly and update the dependency list.

### 9.2. Example with an Agent Fleet

For an Agent fleet, create a new API key and push it through the chosen secret distribution path. Switch a small subset first, confirm it loads the new config and continues sending expected data. Then roll out across controlled scopes.

Evidence includes both rollout status and signals in Datadog: expected hosts/consumers, post-change time window, and necessary metrics/logs. Do not consider an overall system chart still showing data sufficient, because a subset of Agents stopping sends can be hidden by the rest.

If consumers cache secrets or read them only at startup, use supported reload/restart procedures. Updating the version in the secret store without updating consumer state has not completed the transition.

### 9.3. Do Not Use an Exposed Old Key as a Rollback Plan

During scheduled rotation, rollback may involve fixing new version distribution or returning consumers to a working configuration per an agreed plan. When exposure is suspected, prioritize blocking continued use of that credential and deploying a clean credential; putting an exposed key back into service does not resolve the incident.

Before revoking, understand the exact behavior of the credential type and tool in use. Do not treat revocation as an arbitrarily undoable experiment; especially for application keys, ensure a path exists to issue and distribute a replacement key. [Revoke keys](https://docs.datadoghq.com/account_management/api-app-keys/#revoke-keys).

## 10. Revoke on Staff Changes, Role Changes, or Incidents

Offboarding does not end with disabling a user. Datadog notes API keys and client tokens can continue existing after their creator is disabled; they must be inventoried and managed under their own lifecycle. [Remove keys or client tokens](https://docs.datadoghq.com/account_management/api-app-keys/#remove-api-keys-or-client-tokens).

When someone leaves a team or changes roles, cross-check credentials they created/managed, active automations, and new owners. For automation application keys, verify owning identity, permissions/scopes, and secret paths; transferring responsibility on paper alone does not change the consumer's identity.

### When Backend Secret Exposure Is Suspected

A proposed response sequence:

1. Identify credential type, ID, organization/site, and related consumers. Do not paste the key value into incident channels.
2. Assess abuse potential and the impact of revocation on running ingestion/jobs.
3. Issue and distribute a replacement credential per incident conditions; revoke the affected credential per determined urgency.
4. Find the exposure point: repository, build history, artifacts, logs, host configs, or shared systems. Deleting a string in its current location does not revoke copies already made.
5. Inspect unusual actions or data within the credential's blast radius. Preserve evidence as IDs, timestamps, and properly sanitized events.
6. Confirm consumers run on the new credential and close the old record in the inventory.

For client tokens present in JavaScript by design, merely seeing the token is not evidence of backend key leakage. Handle via ingestion-abuse signals and token lifecycle while verifying no API key/application key was mistakenly bundled into the client.

### Reduce Credential Management Permissions

Using a credential and creating/viewing/managing credentials are two distinct needs. Check roles of key managers, service accounts, and secret store read permissions. Do not grant permission to manage all keys merely because a job needs to call one read endpoint.

Datadog RBAC documentation lists permissions for managing keys/tokens alongside product permissions. Use them to design realistic roles rather than treating all key management actions as default for everyone. [Datadog Role Permissions](https://docs.datadoghq.com/account_management/rbac/permissions/).

## 11. Diagnose Errors by Layer

| Symptom | Check Next | Actions Lacking Sufficient Basis |
| --- | --- | --- |
| API key validation fails | Site, organization, loaded secret/version, key status, response | Create an overly broad application key |
| Key pair validates, GET dashboard returns 403 | Endpoint scopes, owner, relevant permissions/resources, actual method | Conclude all credentials are broken |
| Job runs manually, scheduler fails | Workload identity, secret injection, environment, and version | Copy the manual runner's key |
| Job reads dashboard, log read fails | Which permissions logs endpoint needs and whether job actually needs to call it | Add all data read scopes |
| Agent stops sending after key switch | Rollout, secret loading, network, and signals per host group | Claim key works because overall dashboard still has data |
| RUM drops after client token change | SDK/config version, site, release, legacy clients, and search filters | Put an API key into browser SDK |
| Old credential still seen in configs | Have consumers loaded the new version, where else in transition record | Revoke remaining keys en masse without knowing impact |
| Request returns 429 | Rate limits, call schedule, and retry policy | Switch to a higher-privileged key |

401/403 are cues to read additional context, not a one-to-one rule that "401 is always API key, 403 is always scope." Distinguish validation requests from resource operation requests and retain sanitized responses if investigation is needed.

When a change was just made, use bounded retries per client mechanisms and API docs, recording timestamps and results. Do not loop infinitely, repeatedly create extra keys, or ignore errors just because another check succeeded.

## 12. Practice Exercise in an Isolated Environment

The exercise uses a test dashboard, a test consumer, and credentials provisioned by an authorized person. There is no need to test write/delete permissions on live operational resources.

### Step 1 — Define Requirements

State clearly: the job only reads a known dashboard definition, without needing to edit dashboards, administer users, or query all products. Select an automation owner and build an inventory for the credential pair per the tool's API mechanism.

### Step 2 — Configure and Verify

Confirm organization/site, store the secret in the test environment's distribution mechanism, and re-read saved scopes. Run the appropriate validation test, then run the required dashboard read test.

Passing evidence is the exact consumer reading the exact resource with an appropriate permission record. A successful validation response alone does not satisfy the task requirement.

### Step 3 — Execute One Cutover

Create a replacement credential for the test consumer, save the new version, run checks, then switch the consumer. Record an actual run using the new configuration. Revoke the old version per plan and verify the consumer continues working.

If a run still uses the old version, fix config/reload and re-test; do not mark complete merely because the secret store UI was updated.

### Step 4 — Drill with a Client Token

Trace the path from Browser RUM configuration to the bundle and open browsers. List where the new token configuration must pass through and which clients might still run the old version. Define data verification and revocation conditions for this scenario rather than copying the backend scheduled job's cutover schedule verbatim.

### Step 5 — Hand Over Records

Final records include credential type, owner, site/organization, consumer, verified scopes, secret reference, task evidence, and old key status. No key values included.

Recipients must be able to answer four questions: which consumers still depend on this credential, who is permitted to replace it, how to verify the new version works, and when the old version can be revoked. Only when those questions have concrete evidence can operations teams rotate keys without relying on the creator's memory.
