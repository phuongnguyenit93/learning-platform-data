# Authentication, Scopes, and Account Permissions for Calling the API

A script can read a dashboard, yet Terraform gets a 403 when working with a monitor. That is not necessarily caused by a wrong secret: the tool may be using a different identity, a different endpoint, or lacking permission for that specific task. To troubleshoot properly, you need to distinguish the credential used for authentication from the permissions actually granted to the identity and tool.

This lesson focuses on how to design and verify a Datadog API calling flow: identifying the organization/site, selecting an authentication mechanism, listing endpoints, granting appropriate scopes and permissions, and testing with a clearly scoped task. Examples use a read-only `dashboard-auditor` job reading dashboard configurations and a test monitor-management automation; they contain no real secrets or instructions to alter live operating accounts.

## 1. Three Questions to Answer Before Writing a Request

1. Which organization/site is the request sent to?
2. Which identity and credential type does the request authenticate with?
3. Is that identity allowed to perform the operation on the target resource?

```mermaid
flowchart LR
    A["Task to perform"] --> B["Endpoint + method + resource"]
    B --> C["Organization / API host"]
    C --> D["Credential and owner"]
    D --> E["Scopes + permissions + resource limits"]
    E --> F["Validity check"]
    F --> G["Actual task check"]
```

This is a design and verification sequence, not a diagram of Datadog's entire internal authorization engine. Each layer has its own failures and requires its own evidence.

### Authentication Is Different from Authorization

Authentication tells the system who the credential belongs to. Permission checks determine whether the specific request is allowed to execute. A successful validate call does not prove a script can edit monitors; a successful GET dashboard call does not prove a job can read logs or manage users.

It is also necessary to distinguish sending telemetry from managing configuration via the API. An Agent sending metrics and an automation creating monitors may both send HTTP requests, but using POST does not mean they need the same credential type or the same permissions.

## 2. Choosing an Authentication Mechanism by Tool and Task

Datadog currently recommends a Personal Access Token or Service Access Token for new integrations. For tools that still use application keys, it is necessary to understand the API key/application key pair mechanism rather than swapping configuration strings at random. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/).

| Mechanism | Typical identity/role | What to verify |
| --- | --- | --- |
| API key for telemetry flows that require it | Organization-level credential | Correct organization/site and ingestion endpoint |
| API key + application key | API access under the application key owner | Key pair, scopes, owner permissions, and endpoint requirements |
| Personal Access Token, PAT | Tasks tied to an individual user | Scopes, expiration, and client support |
| Service Access Token, SAT | Team automation via service account | Owner, scopes, selected expiration, and client support |

API keys are organization-specific; an application key also belongs to the organization where it was created. A user belonging to multiple organizations does not mean a single application key works across all of those organizations. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/).

### 2.1. PAT for Individual-Tied Work

A PAT authenticates independently without requiring an API key, has mandatory scopes, and has a mandatory TTL. It fits tasks that should be attributed to an owning user, with a chosen expiration. Datadog recommends using `Authorization: Bearer <PAT>` for requests. [Personal Access Tokens](https://docs.datadoghq.com/account_management/personal-access-tokens/).

Do not let an individual experiment turn into a team's scheduled job without redesigning ownership and lifecycle. A user changing roles, leaving the company, or a token expiring are all operational events the tool must account for.

### 2.2. SAT for Team Automation

An SAT belongs to a service account, is used independently, and requires scopes; expiration can be chosen according to product-supported needs, including a non-expiring option. This is an automation identity, avoiding tying a long-running job to a personal account. [Service Access Tokens](https://docs.datadoghq.com/account_management/service-access-tokens/).

Non-expiring does not mean no one is accountable. The job still needs an inventory entry, permission reviews, a secret distribution path, and a process to rotate/revoke when its purpose ends.

### 2.3. API Key and Application Key Pair

For the key-pair mechanism, the API Reference describes the `DD-API-KEY` and `DD-APPLICATION-KEY` headers. Send only the credentials needed for the mechanism/endpoint in use. [Datadog API Reference](https://docs.datadoghq.com/api/latest/).

```http
DD-API-KEY: <ORGANIZATION_API_KEY>
DD-APPLICATION-KEY: <AUTHORIZED_APPLICATION_KEY>
```

For bearer tokens, the request looks like:

```http
Authorization: Bearer <PAT_OR_SAT>
```

These are header format templates, not usable secrets. Never fill real values into documentation, repositories, or shared examples.

A client token used for client-side SDK data submission does not replace credentials for managing dashboards, monitors, or accounts. Choose the mechanism supported by the endpoint and tool.

## 3. Start from the Endpoint, Not from the Admin Role

List the operations the tool actually performs. "Reading dashboard configuration" differs from "querying data used by widgets"; "managing monitors" also involves reading current state, validating, and updating.

| Task | Illustrative endpoint | Permission in endpoint docs |
| --- | --- | --- |
| Read a known dashboard | `GET /api/v1/dashboard/{dashboard_id}` | `dashboards_read` |
| Read a known monitor | `GET /api/v1/monitor/{monitor_id}` | `monitors_read` |
| Create a monitor | `POST /api/v1/monitor` | Permission options such as `monitors_write` or `monitors_draft_write`; must match the intended behavior |

Cross-check each page: [Get a dashboard](https://docs.datadoghq.com/api/latest/dashboards/get-a-dashboard/), [Get a monitor's details](https://docs.datadoghq.com/api/latest/monitors/get-a-monitors-details/), [Create a monitor](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/).

This table is not the complete permission set for every monitor type or every Terraform resource. Its purpose is to show how to read an endpoint's requirements, then add the actual requests the tool makes.

### 3.1. Permission Profile for dashboard-auditor

```text
Purpose: read dashboard definitions to cross-check configuration.
Endpoint: GET /api/v1/dashboard/{dashboard_id}.
Identity: designated automation service account.
Credential: SAT or key-pair mechanism supported by the client.
Permissions/scopes to review: dashboards_read.
Not implied by purpose: editing dashboards, user administration, querying all logs.
Test resource: confirmed dashboard ID in the target organization.
Evidence: valid credential and job reads the target dashboard accurately.
```

Having `auditor` in a job name does not automatically make it read-only. The saved list of scopes/permissions and the verification task are the actual evidence.

### 3.2. Read and Write Permissions Need Separate Justification

A deployment tool may need to read a resource before changing it. Do not assume only write permission is needed because the final goal is creating/editing. Conversely, a read-only job does not need write permissions "just in case".

When adding a new resource to automation, update the endpoint and permission list. If a tool calls discovery or validation endpoints on its own, identify those requests from docs or sanitized logs; do not open all permissions just to avoid investigating.

### 3.3. Check Endpoint-Specific Notes

The monitor validation docs include a specific note for log monitors regarding unscoped application keys and `logs_read_data`. Do not take a metric monitor's requirements and assume every monitor type is identical. [Validate a monitor](https://docs.datadoghq.com/api/latest/monitors/validate-a-monitor/).

For special cases, verify the supported credential mechanism and separate automation by required scope if appropriate. One endpoint having a special condition is not a reason to give every job's credential broad permissions.

## 4. Scopes, Owner Permissions, and Resource Restrictions

With a scoped application key, only the specified scopes are granted; the owner must hold the permissions needed to delegate them. If the owner's roles/permissions change, the scopes already set on the application key do not update automatically. Review credentials separately when owner permissions change. [Application key scopes](https://docs.datadoghq.com/account_management/api-app-keys/#scopes).

Do not assume a newly created application key is read-only or already scoped. Read back the saved configuration before putting it into a job.

### 4.1. Do Not Substitute One Generic Formula for Verification

When diagnosing, check owner identity, credential scopes, endpoint permissions, and resource restrictions. Do not assume changing an owner's role automatically revokes all previous capabilities across every token/key type; mechanisms have different lifecycles and rules.

If permissions need to be reduced, update the required configuration, read it back, and test from the consumer. When revoking, follow the specific credential type's process and verify the consumer is no longer using the old version.

### 4.2. Operation Scopes Are Not Service/Env Filters

`dashboards_read` is an operation permission, not a `service:checkout-api` condition. Naming a credential `checkout-prod` or adding a tag filter in a script does not create an independent authorization boundary.

Datadog provides per-resource restriction mechanisms for certain resource types by supported principals, such as roles, teams, or users/service accounts. Check the capabilities of the specific resource and test using the API-calling identity. [Granular Access Control](https://docs.datadoghq.com/account_management/rbac/granular_access/).

A user being able to open a resource in the UI does not prove the job's token is allowed to do the same. UI session, automation credential, and relevant scopes/restrictions must be verified separately.

## 5. Confirming Site, Host, and Client Configuration

Credentials must go to the organization's right API host. Authentication docs list endpoints by site; for example, US1 uses `https://api.datadoghq.com` and EU uses `https://api.datadoghq.eu`. The browser dashboard URL is not an API base URL to arbitrarily concatenate with endpoints. [Authentication](https://docs.datadoghq.com/api/latest/authentication/).

Record the following in the integration profile without secrets:

```text
Organization: confirmed ID/name in the target account
Datadog site: actual site
API base URL: host per site documentation
Client: HTTP script / SDK / Terraform provider and selected version
Mechanism: bearer token or API key/application key pair
Owner: corresponding user or service account
Consumer: job/runner/workspace that will actually call the API
```

### 5.1. Environment Variables Are Not Identical Across Clients

An API example may use `DD_SITE` to build the host. An SDK has a server or base URL configuration field; the Terraform provider has `api_url`. Do not assume one variable name is read automatically by every tool.

When a script runs on an operator's machine but fails in CI, compare the resolved configuration of that exact client: host, credential type, secret source, library/provider version, and workload identity. Output only necessary metadata; never print the full environment or configured headers.

### 5.2. Wrong Organization and Wrong Permissions Can Look Alike

A dashboard ID taken from organization A may not work when the client calls organization B. If you see 403/404, check host, org, ID, and identity before escalating permissions.

Do not try credentials against random hosts to see where they work. Use only the organization's confirmed endpoint; sending credentials to a host from untrusted input creates another secret exposure path.

## 6. Two-Tier Checks: Credential and Task

### 6.1. Checking the API Key Separately When Using That Mechanism

`GET /api/v1/validate` checks only the API key, not the application key. A successful response has `valid: true`; the docs describe 403 for an invalid API key. [Validate API key](https://docs.datadoghq.com/api/latest/authentication/validate-api-key/).

Therefore, a job with a valid API key but a wrong or under-privileged application key can still fail on resource management requests. Do not use this endpoint's result as the sole criterion for the entire integration.

### 6.2. Auth Probe and Scoped Read Check

`GET /api/v2/validate_keys` is a lightweight probe for API-calling credentials; current docs show a bearer token example and a `status: ok` response. An auth probe does not replace checking permissions on the target endpoint. [Validate API and application keys](https://docs.datadoghq.com/api/latest/key-management/validate-api-and-application-keys/).

The PowerShell example below uses a bearer token provisioned in the environment. It only performs GETs and does not create, modify, or delete resources. The illustrative API base URL is EU; replace with the confirmed host before use.

```powershell
$apiBase = 'https://api.datadoghq.eu'

if ([string]::IsNullOrWhiteSpace($env:DD_BEARER_TOKEN) -or
    [string]::IsNullOrWhiteSpace($env:DD_DASHBOARD_ID)) {
    throw 'Missing token or dashboard ID in provisioned environment.'
}

$headers = @{
    Authorization = 'Bearer ' + $env:DD_BEARER_TOKEN
    Accept = 'application/json'
}

$probe = Invoke-RestMethod `
    -Method Get `
    -Uri ($apiBase + '/api/v2/validate_keys') `
    -Headers $headers `
    -ErrorAction Stop

if ($probe.status -ne 'ok') {
    throw 'Credential has not been verified as valid.'
}

$dashboardId = [uri]::EscapeDataString($env:DD_DASHBOARD_ID)
$dashboard = Invoke-RestMethod `
    -Method Get `
    -Uri ($apiBase + '/api/v1/dashboard/' + $dashboardId) `
    -Headers $headers `
    -ErrorAction Stop

if ($dashboard.id -ne $env:DD_DASHBOARD_ID) {
    throw 'Response does not match expected dashboard.'
}

'AUTHENTICATION=PASS'
'DASHBOARD_READ=PASS'
```

The script does not display the token or the full dashboard definition. Do not add header dumps, HTTP tracing, or environment printing to logs just to prove secrets were loaded.

Good evidence is the actual consumer reading the right resource with the intended credential. A result on a personal machine does not prove a scheduled job received the same token/secret version.

### 6.3. Testing the Key-Pair Mechanism Separately

If the client uses an API key/application key, use the exact two headers for that mechanism. In a corresponding script, the headers dictionary could be:

```powershell
$headers = @{
    'DD-API-KEY' = $env:DD_API_KEY
    'DD-APPLICATION-KEY' = $env:DD_APP_KEY
    Accept = 'application/json'
}
```

Check that the variables are populated before making the request. `DD_APP_KEY` is an example/tool environment variable name, while `DD-APPLICATION-KEY` is the HTTP header name; do not confuse the two configuration layers.

PATs/SATs also support being placed in the application-key header to support compatible integrations. When a valid PAT or SAT is sent in that header, Datadog authenticates using the token and does not evaluate the accompanying API key. Hence, a successful request in that setup does not prove the API key was used or is valid. [PAT application key header](https://docs.datadoghq.com/account_management/personal-access-tokens/#application-key-header), [SAT application key header](https://docs.datadoghq.com/account_management/service-access-tokens/#application-key-header).

When testing or migrating mechanisms, record explicitly which credential type is actually being used. Do not mix old/new variables and infer permissions from a successful call of unclear identity.

### 6.4. Testing Restricted Actions in a Test Environment

A successful read does not prove write access is blocked. If you need to verify restrictions, build a test against a dedicated test resource and permitted operation, while also reading back the saved scopes/restrictions.

Do not call DELETE on a live dashboard just to test whether a key is read-only. A schema error or nonexistent ID is also not evidence the API blocked the call due to permissions. A test must produce results that distinguish the causes.

## 7. Configuring Terraform According to the Chosen Mechanism

The Terraform provider is an API client. It needs host, credentials, and permissions matching all resources and data sources in the configuration, not just the one resource the author is focusing on.

Current Datadog provider docs include `bearer_token`, accepting a PAT/SAT, along with environment variables `DD_BEARER_TOKEN` or `DATADOG_BEARER_TOKEN`. The key-pair mechanism uses `api_key`/`app_key` or `DD_API_KEY`/`DD_APP_KEY`; API URL uses `api_url` or `DD_HOST`. Check docs for the version locked in the project, because support in current docs does not prove an older provider version shares the same schema. [Datadog Terraform provider](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/index.md).

Host configuration snippet, with credentials injected into the workload from the chosen secret mechanism:

```hcl
provider "datadog" {
  api_url = "https://api.datadoghq.eu/"
}
```

This snippet only illustrates provider configuration; a project also needs to declare the `DataDog/datadog` source, a tested version, and the resources/data sources to manage. Do not hardcode tokens in HCL just to make examples easy to run.

### 7.1. Plan Needs to Read Remote State

By default, `terraform plan` reads the current state of remote objects before comparing and proposing changes. Plan itself does not apply the proposed changes. [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan).

Therefore, monitor-management automation needs read permissions for refresh/inspection, along with appropriate write permissions if changes are applied afterward. A successful manual GET or a successful plan does not prove every apply request will be permitted.

The tool may also call validation endpoints. List relevant requests by the actual resources/provider rather than assuming POST always creates data or that every plan step uses only a single GET endpoint.

### 7.2. Separating Local Config Errors from API Errors

`terraform validate` checks configuration according to that command's role; it is not complete proof of permissions for all Datadog resources. If the provider rejects `bearer_token`, check version/schema. If a real request gets 403, check endpoint, credential type, and permissions.

Disabling provider validation does not grant extra permissions in Datadog and does not fix an invalid API credential. Skipping validation merely removes a diagnostic signal; the real task still needs authorization from the platform.

### 7.3. Same Variable Name Does Not Guarantee the Same Consumer

The runner for plan and the runner for apply may receive different secrets, run in different workspaces, or have different overriding variables. Check both paths: organization/site, owner identity, token ID/secret version per inventory, and granted scopes.

A design may use a read-only check identity and a deployment identity with change permissions, if the workflow supports it. In that case, reports must state which identity is used at each step; do not describe the check step's read-only permissions as the permissions of the entire pipeline.

## 8. Diagnosing 401/403 Without Arbitrarily Expanding Permissions

The HTTP status code is the starting point. Read the endpoint and response in context, then classify the failure: host/organization, loaded secret, auth mechanism, permissions, resource restrictions, or API-specific conditions.

| Symptom | Check next | Unjustified action |
| --- | --- | --- |
| API key validation fails | Right site/org? Secret/version loaded? Key still active? | Add user-admin permissions |
| Probe passes but GET dashboard gets 403 | `dashboards_read`, owner, resource, and mechanism in use | Conclude probe is broken because permissions differ |
| GET passes but write gets 403 | Write endpoint, permissions/scopes, resource restrictions | Switch to shared Admin credential |
| Only Terraform fails | Version/schema, host, credential picked by provider, auxiliary endpoints | Disable validation and assume API is authorized |
| Local machine works, CI fails | Workload identity, secret injection, expiration, and client config | Copy personal session/credential into CI |
| 403 when issuing/managing credentials | Token-type restrictions and credential management permissions | Add every product scope |
| 404 for a known ID | Org/site, ID, endpoint, and caller visibility | Claim resource was deleted |
| 400 when validating payload | Schema, data types, endpoint conditions | Revoke key assuming it is broken |
| 429 | Call rate, request limits, and API retry policy | Grant higher permissions to stop rate limits |

Do not build a rule saying "401 is always API key, 403 is always scopes". Even the API key validation endpoint can return 403 for an invalid key; APIs have their own specifications.

### 8.1. Limits Not Solved by the Admin Role

PATs/SATs are restricted on certain credential management operations: they cannot create or update application keys. Issuing new tokens is also constrained by the scopes and expiration of the calling credential, per each token type's rules. Violating requests can return 403 even when an operator tries elevating roles. [PAT restrictions](https://docs.datadoghq.com/account_management/personal-access-tokens/#restrictions-on-pat-authenticated-api-calls), [SAT restrictions](https://docs.datadoghq.com/account_management/service-access-tokens/#restrictions-on-sat-authenticated-api-calls).

When designing credential-issuing automation, check the specific endpoints and allowed mechanisms separately. Do not treat being able to read dashboards or create monitors as proof a credential can manage every key type.

### 8.2. Building a Reproducible Error Report

Keep enough details for someone else to diagnose:

```text
Consumer and client/provider version:
Confirmed organization/site and API host:
HTTP method + path, without credentials:
Test resource/ID:
Auth mechanism, owner, and token/key ID per inventory:
Expected scopes/permissions:
HTTP status, timestamp, and sanitized error message:
Was auth probe run, and with what result:
Minimum task to perform:
```

Do not attach full requests, environment dumps, or secret config files. For CI-only failures, collect evidence from that exact runner; local test results are only comparison data.

### 8.3. Adding Permissions Only with Explainable Justification

If a missing permission is confirmed, record which request needs it and why the tool must call that request. Update permissions/scopes intentionally, read them back, and retry the task. If the permission still does not resolve the error, return to the diagnostic model rather than accumulating trial permissions.

At the same time, check previously granted unnecessary permissions. An integration that runs with broad privileges has not yet met least-privilege goals.

## 9. Credential Lifecycle Is Part of API Reliability

A properly permissioned job today can still stop running when a token expires, a credential is revoked, the owner changes, or a runner fails to load a new secret. Operational design must cover those situations.

### 9.1. Storing and Distributing by Consumer

Use an organization-managed secret manager or CI secret mechanism. A workload should receive only the credentials needed for its tasks. Template files or HCL in a repository should hold only non-secret info like host and variable/reference names.

A credential inventory entry should include owner, consumer, org/site, mechanism, saved scopes, expiration if any, secret reference/version, and latest check. Never store secrets in the inventory. Use the token/key ID when communicating.

Credentials used in a shell should be loaded from the chosen mechanism, not typed literally into command history. Avoid passing credentials in URLs. If using a tool with tracing, review outputs before saving or sharing.

### 9.2. Rotating Credentials with a Verified Cutover

A suggested process:

1. List consumers still using the old version and the permissions actually needed.
2. Issue the new version with owner/scopes/expiration matching the chosen mechanism.
3. Store the new secret/version in the managed distribution path.
4. Run the probe and minimum task with the new version.
5. Switch the actual consumer and confirm it loaded the new version.
6. Revoke the old version under agreed cutover conditions.
7. Monitor consumer errors to catch missed dependencies.

Updating a value in the secret store does not prove a long-running process reloaded it. Depending on the client and deployment, a consumer may load credentials only at startup. Verify actual behavior instead of waiting an arbitrary duration and marking it done.

When secret exposure is suspected, recovery must not put the exposed secret back into use. Address the exposure path and move to a clean credential per incident procedures, while monitoring impact on collection and automation.

### 9.3. Preserving Traceability

In run logs, record job name, client/provider version, timestamp, org/site, managed credential ID/version, and outcome. When using Audit Trail, match requests against the designed identity rather than only knowing "the pipeline succeeded".

A consumer using the right service account credential with verified scope is easier to manage than a group of jobs sharing a personal key where no one knows all the places it is used.

## 10. Three Practical Scenarios

### Scenario A — Read-Only Dashboard Job

Requirement: `dashboard-auditor` reads a known test dashboard definition. Choose the automation owner, a client-supported mechanism, and the `dashboards_read` permission; confirm org/site and ID.

Run the probe and then the GET call in a dedicated environment. Record output from the actual consumer, read back scopes, and verify no administrative permissions unrelated to the request are present. Explain why the result does not allow concluding the job can read all widget data or edit dashboards.

The deliverable of the exercise is the endpoint/permission/owner profile and task evidence, not a copy of the secret.

### Scenario B — Terraform Managing a Test Monitor

Requirement: configure a test monitor in a project with a pinned provider version. List the read, validate, and change steps the resource uses. Cross-check endpoint requirements, monitor type, and resource restrictions.

Design the credential for the real runner, configure the API host, and select a mechanism supported by the provider version. Read the plan to evaluate proposed changes; when applying in a practice environment under existing permissions, check resource state again after the operation.

Record clearly which evidence comes from local validation, API calls, plan, and apply results. Do not use one passing step as a substitute for all remaining steps.

### Scenario C — Debugging 403 After Credential Rotation

Suppose requests still succeed on a personal machine, but CI just switched to a new token and failed. Check in order: does the client support the new mechanism; are host/org right; did the runner load the right secret; is the token still valid; do scopes/owner and endpoint match.

If the token was placed in the application-key header, verify the token mechanism taking effect rather than inferring from the accompanying API key. If the error is on a credential-management operation, also check PAT/SAT restrictions.

Conclude with an explainable fix and a successful reproduction test from CI. Do not finish by switching to an Admin credential and ignoring the root cause.

## 11. Handover Record for an Integration

| Item | Question the recipient needs answered |
| --- | --- |
| Task and endpoints | What must the consumer do, on which resources? |
| Host and organization | Where do requests actually go? |
| Identity and mechanism | Which user/service account, and which credential type does the client use? |
| Scopes/permissions/restrictions | Which permissions are justified, and which limits were verified? |
| Secret distribution | Who manages it, where does the consumer get it, and when is it loaded? |
| Evidence | Which probe and task ran using the exact consumer? |
| Lifecycle | How are expiration, owner changes, revocation, or secret rotation handled? |
| Verification limits | Which endpoints, resource types, or consumers have not been tested? |

An operationally ready API flow needs more than a valid credential. The team must know requests go to the right place, the identity holds appropriate permissions, and the real task runs in the target environment. When errors occur, that record helps separate authentication, permission, and client configuration issues while maintaining intentional access boundaries.