# Choosing Datadog API v1/v2 and the Right Site Endpoint

An API call can use valid JSON and still fail because it was sent to the wrong site, wrong host, or wrong operation. Conversely, receiving HTTP 200 is not enough to prove you are working with the right organization and the right dataset.

In Datadog, two decisions must be made separately:

- Choose the **operation and API version** according to the task to perform.
- Choose the **target site endpoint** according to the organization and product involved.

This lesson shows how to read the documentation, assemble a valid request, and verify the result before putting it into a script, SDK, or Terraform. Service names, organization names, and numbers in the examples are learning data; code snippets only illustrate read or validation calls when the user already has appropriate permissions.

## 1. API Version and Site Answer Two Different Questions

| Component | Question answered | Example |
| --- | --- | --- |
| API operation | What do you want to do? | Validate a key, search logs, list monitors |
| API version | Which contract applies to that operation? | `/api/v1/...` or `/api/v2/...` |
| Datadog site | Where do the organization and data reside? | EU1, US3, AP1 |
| Host | Which HTTP service type receives the request? | API host or logs intake |
| Credentials | Which identity and permissions are used? | Method supported by the endpoint |
| Request schema | What structure do the parameters have? | Query string, JSON body, time |

Do not use the version number to infer the site. `v2` does not mean a new region; EU1 is not an API version either.

An integration can call both v1 and v2 operations on the same site. A v2 operation can also have endpoints on multiple sites. Each choice must be based on the operation documentation and the target environment.

Example:

```text
Purpose: Validate API key
Site: EU1
Method: GET
Host: api.datadoghq.eu
Path: /api/v1/validate
```

Changing `v1` to `v2` is not how you move an integration from US1 to EU1. Changing sites means replacing with the right endpoint and using the right organization context, while the operation contract must still be preserved.

## 2. Reading a URL Component by Component

Consider this illustrative URL:

```text
https://api.datadoghq.eu/api/v2/logs/events/search
└─ TLS ─┘└── API host ──┘└──── operation path ────┘
```

A request also has a method, headers, and body:

```text
POST /api/v2/logs/events/search
Host: api.datadoghq.eu
Accept: application/json
Content-Type: application/json
<authentication headers according to the selected method>

<request body according to this operation>
```

The Datadog API uses HTTP, resource URLs, JSON, and status codes. The API Reference describes authentication using `DD-API-KEY` and, for endpoints that require it, `DD-APPLICATION-KEY`. [Datadog API Reference](https://docs.datadoghq.com/api/latest/).

Four common structural mistakes:

| Mistake | Example not to guess |
| --- | --- |
| Using the UI host | Sending API calls to `app.datadoghq.eu` just because that is where you log in |
| Duplicating the path | Base URL already includes `/api` and then appending `/api/v1/...` |
| Changing version blindly | Changing `/api/v1/query` to `/api/v2/query` |
| Using the wrong service | Sending logs to the API search host/path |

Do not treat a URL as a string whose words can be swapped one by one to guess an endpoint. Method and path are part of the published contract.

## 3. Identifying the Site Before Configuring Tools

Datadog has independent sites. Do not treat changing the host as a way to access the same data on another site. With a custom domain, you can check your site under My Preferences; the documentation also has a site selector to view matching information. [Getting Started with Datadog Sites](https://docs.datadoghq.com/getting_started/site/).

The comparison table below uses the sites and API bases listed in the current documentation:

| Site | UI URL | Site parameter | API base for general API operations |
| --- | --- | --- | --- |
| US1 | `https://app.datadoghq.com` | `datadoghq.com` | `https://api.datadoghq.com` |
| US3 | `https://us3.datadoghq.com` | `us3.datadoghq.com` | `https://api.us3.datadoghq.com` |
| US5 | `https://us5.datadoghq.com` | `us5.datadoghq.com` | `https://api.us5.datadoghq.com` |
| EU1 | `https://app.datadoghq.eu` | `datadoghq.eu` | `https://api.datadoghq.eu` |
| AP1 | `https://ap1.datadoghq.com` | `ap1.datadoghq.com` | `https://api.ap1.datadoghq.com` |
| AP2 | `https://ap2.datadoghq.com` | `ap2.datadoghq.com` | `https://api.ap2.datadoghq.com` |
| UK1 | `https://uk1.datadoghq.com` | `uk1.datadoghq.com` | `https://api.uk1.datadoghq.com` |
| US1-FED | `https://app.ddog-gov.com` | `ddog-gov.com` | `https://api.ddog-gov.com` |
| US2-FED | `https://us2.ddog-gov.com` | `us2.ddog-gov.com` | `https://api.us2.ddog-gov.com` |

Site parameters are taken from [Datadog Sites](https://docs.datadoghq.com/getting_started/site/#access-the-datadog-site); API bases are cross-checked against the endpoint table of [Authentication API](https://docs.datadoghq.com/api/latest/authentication/).

This table helps with orientation; when implementing, check the endpoint of the specific operation itself. Intake endpoints or specialized APIs may use different hosts.

Do not choose a site based on where your laptop is located, your personal timezone, or the runner's cloud region. The question to answer is which Datadog site the target organization uses.

## 4. The Right Organization Still Needs Verification

The site is part of the context, not the entire target identity.

Consider a hypothetical company with:

```text
Organization A:
EU1, serving the payment system.

Organization B:
EU1, serving the learning environment.

Organization C:
US3, serving another unit.
```

Both A and B can use the same EU1 API base. A valid response in EU1 does not by itself prove you are querying A.

Before attaching credentials to a task, write down:

```text
Target organization name/identifier:
Datadog site:
Automation purpose:
Execution identity:
Configured credential source:
Expected resource scope:
```

Do not record secret values in this sheet.

When there are multiple organizations, keep the target configuration and credentials as one explicit bundle. Avoid picking the site from one variable while picking credentials from a source unrelated to the target.

For read operations, you can cross-check a known resource or learning dataset belonging to the target organization. Do not use "the API returned a list" as the sole verification.

## 5. Choosing v1/v2 by Operation, Not by What Feels Newer

The API Reference is organized by resource group and individual operation. Some operations are still marked v1 latest in the documentation; others are v2 latest.

Examples at the time of lookup:

| Need | Method and path listed in documentation |
| --- | --- |
| Validate API key | `GET /api/v1/validate` |
| List monitors | `GET /api/v1/monitor` |
| Search logs with POST v2 | `POST /api/v2/logs/events/search` |
| Query timeseries v2 | `POST /api/v2/query/timeseries` |

Operation sources: [Validate API Key](https://docs.datadoghq.com/api/latest/authentication/validate-api-key/), [Get All Monitors](https://docs.datadoghq.com/api/latest/monitors/get-all-monitors/), [Search Logs](https://docs.datadoghq.com/api/latest/logs/search-logs-post/), and [Timeseries Query](https://docs.datadoghq.com/api/latest/metrics/query-timeseries-data-across-multiple-products/).

From this table you cannot conclude:

- All v1 APIs have been retired.
- Every resource has an equivalent v2 API.
- The same resource name means identical request/response schemas.
- Simply changing the version number completes a migration.
- An endpoint available on one site is guaranteed to be identically available on every site.

Choose the operation that solves the exact task and read that operation's current status, requirements, and recommendations.

If the documentation recommends a new endpoint for a specific need, treat that as a signal to evaluate a migration. Do not turn it into a rule to replace every URL across the repository.

## 6. A Repeatable Endpoint Selection Process

A short process:

```text
Describe the task
→ find the API group
→ choose the right operation
→ select the target site in documentation
→ read method, URL, and schema
→ read permission/authentication requirements
→ send an appropriately small request
→ verify content and context
```

Example task:

> Fetch one page of logs for sample service `checkout` over the last 15 minutes to verify collection.

Do not start with "use API v2". Start with the operation of searching logs, then find the corresponding operation.

Operation sheet:

| Field | Example value |
| --- | --- |
| Need | Search logs |
| Documentation | Search logs (POST) |
| Version | v2 |
| Method | POST |
| Site | EU1 |
| Host | `api.datadoghq.eu` |
| Path | `/api/v2/logs/events/search` |
| Request | Operation's JSON body |
| Permission | Cross-check logs read permission requirement |
| Output | One page of results and related metadata |

The sheet lets reviewers see both the site and the request contract at the same time. A screenshot showing only the path is usually not enough to catch a wrong target.

## 7. API Host and Intake Host Are Not Interchangeable

For logs, the documentation distinguishes:

| Task in EU1 | Endpoint |
| --- | --- |
| Send logs | `POST https://http-intake.logs.datadoghq.eu/api/v2/logs` |
| Search logs | `POST https://api.datadoghq.eu/api/v2/logs/events/search` |

Those are two different operations even though both contain `v2` and the word `logs`. [Logs API](https://docs.datadoghq.com/api/latest/logs/).

Sending telemetry, querying telemetry, and managing configuration are three types of needs to identify:

```text
Ingest:
Bring new data into the system.

Query:
Read or aggregate existing data.

Manage:
Create/edit/delete configuration or resources.
```

Using the same HTTP POST does not mean the same kind of effect. POST can be a search operation because complex queries live in the body; an intake POST brings new data into the system.

When copying an example, read the operation name as well. A syntactically valid URL that belongs to a different task is still the wrong choice.

Similarly, do not take the local Agent trace receiver address to substitute for Datadog's API host. Follow the exact data path or API being configured.

## 8. Reading a Documentation Page with a Fixed Checklist

Before writing code, gather the following from the operation page:

| Item to read | Purpose |
| --- | --- |
| Name and description | Distinguish similar-looking operations |
| Version/status | Pick a supported contract for the need |
| Endpoint by site | Pick the right host and path |
| Method | Avoid inferring from the resource name |
| Permissions/scopes | Prepare the right identity and permissions |
| Request fields | Know required/optional fields and parameter placement |
| Response | Write the parser and verify results |
| Pagination | Know whether a response is the full result set |
| Error responses | Formulate diagnostic steps |
| Notes/deprecation | Avoid keeping an outdated assumption |

The documentation URL path `/api/latest/...` is where you look up current documentation. It does not mean HTTP requests should call `/api/latest/...`.

For example, a documentation page with `latest` can still describe the operation `/api/v1/validate`.

Likewise, do not use an old snippet in a ticket as the sole source of truth. It may have been written for another site, use an old schema, or only match the author's permissions.

When preparing a long-lived integration, record the operation source and lookup date in operational docs or the change description. There is no need to copy the entire API Reference into source code.

## 9. Credentials Must Match the Target and Method

API keys and application keys belong to an organization; application keys also belong to their creator and can be restricted by scopes. A person belonging to multiple organizations needs matching credentials under this mechanism. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/).

Therefore, there are three separate questions:

```text
Authentication:
Are the credentials valid for the target?

Authorization:
Does the identity have permission to perform the operation?

Data scope:
Which data is the identity allowed to read?
```

Do not fix permission errors by randomly trying every key or every site. Identify the target organization, site, and endpoint requirements first.

Datadog documentation currently recommends a Personal Access Token or Service Access Token for new integrations instead of an application key; these tokens use scopes and do not require an accompanying API key. The choice must fit the endpoint and tooling in use. [Credentials guidance](https://docs.datadoghq.com/account_management/api-app-keys/#application-keys).

The key-based examples below help identify requests and distinguish check types; they do not mean every new integration must use a key pair.

Practical principles:

- Retrieve credentials from the secret mechanism provisioned for the task.
- Never put real values in URLs, example code, commits, or screenshots.
- Never print full request headers for debugging.
- Keep the target site explicit before attaching secrets.
- Read the operation's permission requirements instead of inferring from GET vs. POST.

An API key that works for sending telemetry does not prove a log-reading or monitor-editing operation is authorized.

## 10. First Small Call: Validating the API Key on the Right Site

The `GET /api/v1/validate` endpoint validates the **API key**, not the application key. A successful result includes the `valid` field; an invalid key may return 403 per the operation contract. [Validate API Key](https://docs.datadoghq.com/api/latest/authentication/validate-api-key/).

Bash/cURL example, assuming `DD_API_KEY` is present in an authorized session environment:

```bash
# Choose according to the target organization; EU1 is only an example.
DD_API_BASE="https://api.datadoghq.eu"

if [ -z "${DD_API_KEY:-}" ]; then
  printf '%s\n' 'Missing DD_API_KEY' >&2
  exit 1
fi

curl --silent --show-error \
  --request GET \
  --url "${DD_API_BASE}/api/v1/validate" \
  --header "Accept: application/json" \
  --header "DD-API-KEY: ${DD_API_KEY}" \
  --write-out '\nHTTP_STATUS=%{http_code}\n'
```

In this example, the HTTP status is printed separately so you do not only look at the body. Production scripts must check status and handle errors according to the tooling used; the snippet does not implement retries or a parser yet.

Do not add `-v` to a CI log where it can expose headers. When diagnostics are needed, record secret-redacted metadata such as host, method, path, status, and call time.

A response such as:

```json
{
  "valid": true
}
```

only confirms the API key in that check. It does not confirm:

| Not yet confirmed | Why |
| --- | --- |
| Application key/token for other operations | Not checked by this operation |
| Permission to read logs | Separate authorization requirement |
| Right business organization | Needs credential context cross-check |
| Query has data | No query has been run |
| SDK/Terraform share the same host config | Each tool has its own configuration |

If using another authentication method, pick a check supported by that method/tool's documentation. Do not pass an access token into the API key header just to force this example to run.

## 11. Searching Logs with v2 Without Printing Raw Logs

The Search logs (POST) operation uses a JSON body, requires the `logs_read_data` permission, and is paginated. Fields such as `filter`, `sort`, and `page` must follow the operation schema. [Search Logs (POST)](https://docs.datadoghq.com/api/latest/logs/search-logs-post/).

PowerShell example for the key-pair method. Assumes `DD_API_KEY` and `DD_APP_KEY` are supplied via the environment's secret mechanism:

```powershell
$ddApiBase = 'https://api.datadoghq.eu'

if ([string]::IsNullOrWhiteSpace($env:DD_API_KEY) -or
    [string]::IsNullOrWhiteSpace($env:DD_APP_KEY)) {
    throw 'Missing credentials for this key-based example'
}

$ddHeaders = @{
    Accept = 'application/json'
    'DD-API-KEY' = $env:DD_API_KEY
    'DD-APPLICATION-KEY' = $env:DD_APP_KEY
}

$ddRequest = @{
    filter = @{
        query = 'service:checkout env:learning'
        from = 'now-15m'
        to = 'now'
    }
    sort = '-timestamp'
    page = @{
        limit = 5
    }
}

$ddInvoke = @{
    Method = 'Post'
    Uri = "$ddApiBase/api/v2/logs/events/search"
    Headers = $ddHeaders
    ContentType = 'application/json'
    Body = ($ddRequest | ConvertTo-Json -Depth 6)
}

$ddResult = Invoke-RestMethod @ddInvoke

[pscustomobject]@{
    ApiBase = $ddApiBase
    Operation = 'POST /api/v2/logs/events/search'
    ReturnedInThisPage = @($ddResult.data).Count
}
```

The example output only prints metadata and the count of items on the current page. Do not automatically print full log messages into the CI console.

If this sample service or environment does not exist, an empty response can be completely valid. Choose a learning scope known to have data to verify, instead of widening the query to `*` just to make the count go up.

POST here performs a search. It does not have the same meaning as a POST sending logs to intake.


## 12. Requests and Responses Must Follow the Schema

Two operations both returning JSON does not mean the JSON has the same shape.

A parser needs to know:

```text
Which field holds the results?
Is it an object, an array, or a structure with data/attributes?
Where is pagination information located?
Are there null values or missing data?
How is time represented?
Which HTTP status and body report errors?
```

Do not use a generic parser assuming every v2 endpoint has the same nested data, or every v1 response is an array.

For logs search in the example, the item count of one page is not the total matching logs in the window. The operation documentation describes paginated results; to continue, you must use the pagination information returned by the endpoint. [Search Logs (POST)](https://docs.datadoghq.com/api/latest/logs/search-logs-post/).

Distinguish:

| Value | Meaning |
| --- | --- |
| Items in current page | Amount of data the request just received |
| Total matching count | Available only if the operation provides it by contract |
| Pages read | Client loop state |
| Stop condition | Per pagination mechanism and task limits |

Do not assume "received fewer than limit" or "no total field" is sufficient proof for every API. Follow the mechanism described by the operation.

A task that only needs a connectivity check can intentionally read one small page. A task exporting full data needs separate design for pagination, scope, resource limits, and storage destination.

## 13. Time Is Part of the API Contract

Field names `from` or `to` appear in many APIs, with no guarantee of the same type or unit.

Metrics timeseries example:

| Operation | Input placement and unit described in docs |
| --- | --- |
| `GET /api/v1/query` | Query parameters `from`, `to`: Unix epoch seconds |
| `POST /api/v2/query/timeseries` | Body attributes `from`, `to`: Unix epoch milliseconds |

Datadog recommends the v2 timeseries endpoint for timeseries queries instead of the corresponding v1 endpoint. This is a recommendation specific to that operation group. [Query Timeseries Points v1](https://docs.datadoghq.com/api/latest/metrics/query-timeseries-points/), [Query Timeseries v2](https://docs.datadoghq.com/api/latest/metrics/query-timeseries-data-across-multiple-products/).

Do not turn this table into a rule that "all v1 uses seconds, all v2 uses milliseconds". Read the fields of each operation.

A naming convention in code helps reduce mix-ups:

```text
from_epoch_seconds
to_epoch_seconds

from_epoch_milliseconds
to_epoch_milliseconds

from_iso8601
to_iso8601
```

When switching operations, check both input and output. An endpoint may accept one unit while returning timestamps in another unit per the response schema.

If a query is empty, check:

1. Are the start/end bounds right?
2. Is the timezone expressed explicitly?
3. Were milliseconds accidentally passed into a seconds field?
4. Does the window overlap available data?
5. Do the filter and identity scope fit?

A time-unit mistake is not solved by switching sites or raising permissions.

For investigations requiring reproducibility, record the fixed window used. `now-15m` is convenient for checking near-present data, but each call may look at a different interval.

## 14. Distinguishing HTTP API, SDK, and Provider Versions

There are at least three version layers:

| Layer | Conceptual example | What it does not decide automatically |
| --- | --- | --- |
| HTTP API | `/api/v1/...`, `/api/v2/...` | Installed package version |
| SDK | Release version of the API client | That every operation shares the same HTTP version |
| Terraform provider | Datadog provider version | API paths whose numbers users manually rewrite |

The API Reference has client examples selecting the v1 or v2 namespace by endpoint. For instance, the Go library has a module path containing `datadog-api-client-go/v2`, yet the Validate API key example still uses the `datadogV1` package. [Client Libraries](https://docs.datadoghq.com/api/latest/), [Validate API Key — Go](https://docs.datadoghq.com/api/latest/authentication/validate-api-key/).

Therefore, `/v2` in a Go module name is not enough to conclude requests will go to `/api/v2/...`.

When using an SDK, verify:

```text
Package and version in use:
API class/method:
Request model:
Response model:
Server/site configuration:
Authentication method:
Corresponding HTTP operation:
```

If an SDK does not yet expose the needed operation, check SDK version support or a controlled HTTP call option. Do not guess class/model names.

Upgrading an SDK can change models or configuration behavior. Choose a version for the project and consult the relevant docs/changelog; do not treat a fixed "latest" in a lesson as a guarantee for every future deployment.

## 15. Each Tool Has Its Own Way to Configure Site

A variable named `DD_SITE` in a shell does not guarantee every tool on the machine uses it.

| Tool/layer | What to verify |
| --- | --- |
| Direct cURL | Actual URL passed to the command |
| Custom HTTP client | Base URL and how paths are joined |
| Datadog SDK | Site/server configuration of that exact library and version |
| Terraform provider | `api_url` and corresponding configuration |
| Agent or collector | Intake/site per collection mechanism, distinct from management API tasks |

Do not copy variable names across layers just because they share the Datadog brand.

For Terraform, for example, the provider has an `api_url` attribute; the provider docs describe it as the base API URL and omit `/api/` at the end of this value. The documented default is US1. [Datadog Terraform Provider](https://registry.terraform.io/providers/DataDog/datadog/latest/docs).

This configuration snippet only illustrates selecting the EU1 host:

```hcl
provider "datadog" {
  api_url = "https://api.datadoghq.eu/"
}
```

This is only the site configuration part; authentication and other Terraform sections must be configured according to the project and provider version.

Do not write:

```text
api_url = https://api.datadoghq.eu/api/v2
```

to try to force every Terraform resource to use API v2. The provider uses whichever operations it supports; `api_url` selects the base endpoint.

When an SDK or provider has multiple configuration sources, read that tool's own precedence rules. A hardcoded value may make it seem like environment variables have no effect; a different CI variable can also make runtime behave differently from a personal machine.

Always check the effective configuration, not just the file the operator just edited.

## 16. Pairing Site and Credentials Explicitly in Automation

A good configuration pattern lets a reviewer read the target before running.

Conceptual example:

```text
Target: learning-eu
Organization: identified learning organization
Site: EU1
API base: https://api.datadoghq.eu
Credential source: secret provisioned for this target
Operation: POST /api/v2/logs/events/search
Scope: sample service and small window
```

Do not put secrets into target names or public configuration.

If a script takes the site as input, it can map through an allowlist of targets rather than accepting an arbitrary URL. Here is a PowerShell example that only selects the host without calling the API yet:

```powershell
$ddApiBases = @{
    EU1 = 'https://api.datadoghq.eu'
    US3 = 'https://api.us3.datadoghq.com'
    AP1 = 'https://api.ap1.datadoghq.com'
}

$ddSiteId = $env:OBS_TARGET_SITE

if ([string]::IsNullOrWhiteSpace($ddSiteId) -or
    -not $ddApiBases.ContainsKey($ddSiteId)) {
    throw 'Unsupported Datadog target site for this automation'
}

$ddApiBase = $ddApiBases[$ddSiteId]

[pscustomobject]@{
    TargetSite = $ddSiteId
    ApiBase = $ddApiBase
}
```

The list only shows illustrative targets; a project chooses the exact sites it is authorized to use.

Target configuration sources and permission to fetch credentials also need to be controlled by task. A valid host list does not by itself fix picking the wrong organization or wrong environment.

Avoid letting an untrusted change arbitrarily alter the URL receiving requests with secrets. Determine the target first, and only then attach authentication to the request.

In particular, never write a loop sending the same credentials to every site "until a host returns 200". That hides configuration root causes and creates unnecessary submissions.

## 17. Diagnosing Layer by Layer Instead of Changing Many Things at Once

When a request fails, separate the layers:

```text
Target configuration
→ DNS/connectivity/TLS
→ HTTP host, method, and path
→ authentication
→ authorization
→ schema/query
→ data and pagination
```

Guidance table:

| Symptom | What to check | What not to conclude right away |
| --- | --- | --- |
| No HTTP response | DNS, proxy, egress, TLS, timeout | API version is unsupported |
| 400 or validation error | Body, fields, data types, time | Key is definitely wrong |
| 401/403 per endpoint | Auth method, key/token, permissions, target | Just grant admin |
| 404 | Method/path, ID, site/org, resource visibility | Resource was deleted |
| 405 | Does method match the operation? | Site is broken |
| 429 | Rate limits and call schedule | Need to move request to another site |
| 5xx | Service or intermediary error, retryability | Request never reached server |
| 2xx but empty | Scope, time range, data permissions, whether data exists | Site is definitely wrong |
| 2xx but HTML | Host, redirect, proxy, or login page | JSON parser is the only problem |

Not every operation returns all of the statuses above. Check the response/error section of the operation being called.

If key validation succeeds but logs search returns 403, that is evidence to investigate permissions and auth method for logs search next. You cannot conclude the entire authentication system is broken.

If the server returns a required-field error, keep the verified host unchanged and fix the body according to the schema. Changing host, key, method, and body all at once makes it hard to tell what fixed the issue.

## 18. Rate Limits Are Not a Reason to Switch Sites

Datadog describes 429 for rate limiting and headers such as `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`; limits vary by API. [API Rate Limits](https://docs.datadoghq.com/api/latest/rate-limits/).

A request to the right target can still be rate-limited. Handling must fit the endpoint:

- Read the actual headers and error.
- Reduce frequency or concurrency.
- Use sensible pagination and scope.
- Wait per reset information when appropriate.
- Cap retry count and total duration.

Switching to another site is not a way to expand quota for the same organization. It changes the destination of the call.

For timeouts or 5xx, consider operation semantics before retrying. Read searches and resource creations have different duplication risks. Do not treat "never retry any POST" or "retry every error" as sufficient rules.

This lesson does not build a full retry library. When implemented in automation, retry logic must fit the operation's effect, be bounded, and emit observable metadata.

## 19. Logging Enough Metadata to Investigate Without Logging Secrets

A useful operational log:

```text
target=learning-eu
site=EU1
host=api.datadoghq.eu
method=POST
path=/api/v2/logs/events/search
http_status=200
duration_ms=<measured>
returned_in_page=<measured>
time_window=<non-sensitive description>
```

This is an illustrative structure, not a real measurement.

Do not log:

```text
DD-API-KEY: <actual secret>
DD-APPLICATION-KEY: <actual secret>
Authorization: Bearer <actual token>
Full raw log response copied into public CI output
```

A log-reading response can contain payloads, customer identifiers, or infrastructure details. Calling an API to observe the system does not mean all output is allowed into every log store.

In technical support issues, prefer selected secret-free metadata. If a sample body is needed, prepare one appropriate for the audience and purpose.

Logging the operation name helps distinguish two POST requests with different effects. Logging the host helps detect when runtime config is still using the default site.

## 20. Moving from a v1 to a v2 Operation Is Changing the Contract

A concrete example is timeseries query: the v1 and v2 endpoints have different methods, request structures, and input units as shown. Therefore, do not replace the string `v1` with `v2` across the entire codebase.

A migration checklist:

| Aspect to compare | Question |
| --- | --- |
| Need | Does the new operation deliver the required result? |
| Site | Is there an endpoint matching the target site? |
| Method/path | How exactly do they change? |
| Credentials/permissions | Are there different requirements or scopes? |
| Request | Query parameters or JSON body? |
| Time | What are the type, unit, and window bounds? |
| Query semantics | Are aggregation, grouping, and formulas equivalent? |
| Response | Which fields does the parser need to read? |
| Pagination | Does continuation and stopping change? |
| Errors/limits | Do error handling or call rates need changes? |
| Tooling | Does the SDK/provider in use support it? |

Evaluate results by semantics, not just HTTP status.

For observability data, two responses both returning 200 can still differ because:

- Different windows were used.
- Grouping or aggregation differed.
- One request only fetched one page.
- Data gaps are represented differently.
- The new output was misparsed.

If running a comparison, pick a fixed window and an authorized dataset. Document what must be equivalent and what is intentionally changed.

Keep only the requests needed for the task; there is no need to run both in parallel indefinitely just to prove both "still work".

## 21. Scenario: Script Intended for EU1 Is Calling Default US1

A team wants to read logs for sample service `checkout`. The target organization is in EU1, but the old script has:

```text
API base:
https://api.datadoghq.com

Path:
 /api/v2/logs/events/search

Credentials:
Provisioned for the EU1 target
```

The first symptom is an authentication or permission error depending on the actual response. A single status code alone cannot definitively identify a wrong site.

### Step 1 — Identify the Target Using Authoritative Information

The team checks the organization in use and its site in Datadog, then reads the operation's EU1 endpoint. Record the target explicitly instead of inferring from runner location.

Required result:

```text
Target organization: identified organization
Site: EU1
API base: https://api.datadoghq.eu
Operation: POST /api/v2/logs/events/search
```

### Step 2 — Fix the Right Configuration Layer

The team changes the HTTP client's API base; they do not change the path to v1 because the issue under investigation is the target.

If the script uses an SDK, they check the SDK's server/site configuration. If a Terraform workflow is also present, they check `api_url` separately; do not assume the script's variables configured the provider.

### Step 3 — Check According to the Credential Method

In a key-based scenario, validating the API key on EU1 checks part of authentication. It does not confirm the application key or permission to read logs.

If the logs request still returns 403, the team checks the required permissions and the identity's scopes, rather than switching to a public endpoint or hunting for an arbitrary broad-privilege key.

### Step 4 — Verify the Data

Once the request succeeds, the team uses the sample service/environment and a window known to have data.

Empty results are checked by query and time. They do not treat an empty 200 as complete if the task requires proving sample data was collected properly.

### Step 5 — Keep Effective Configuration Readable

Runtime info is logged as secret-free metadata: target, host, method, path, and status. Sample configs omit real key values.

The team does not convert every operation to v2. Each operation keeps the version matching the documentation, paired with the identified target site.

## 22. Common Wrong Choices

| Wrong choice | Appropriate decision |
| --- | --- |
| Use v2 for every resource because the number is higher | Choose the operation per current documentation |
| Use the login page URL as API base | Check the site's API endpoint |
| Change host based on the operator's country | Identify the target organization's site |
| Treat every API host as the same organization | Pair target and credentials explicitly |
| Use logs intake to search logs | Distinguish ingest from query |
| Assume POST always creates something new | Read the operation semantics |
| Assume API key validation success means enough permissions | Check authorization requirements separately |
| Put `/api/v2` into Terraform `api_url` | Use the base URL per provider schema |
| Assume having `DD_SITE` fixes every tool | Check each tool's effective configuration |
| Assume SDK package v2 means HTTP API v2 | Read the corresponding API class and operation |
| See 403 and swap keys randomly | Check site, method, and permissions with evidence |
| Assume one page is the entire result set | Follow the operation's pagination |
| Use time numbers without noting units | Check fields and name variables clearly |
| Hit 429 and switch sites | Adjust call rate per endpoint |
| Debug by printing full headers/responses | Select metadata and protect content |

A sound decision needs evidence of both the target and the contract. "The command ran without errors" is only part of verification.

## 23. Exercise: Mapping Operations and Verifying the Right Target

Perform in a learning environment or authorized scope. You do not need to create resources or send new telemetry to complete the core portion.

### Part A — Identify the Site

Record:

```text
Target organization:
Site:
UI URL:
Site parameter:
API base:
Verification source:
```

If using a custom domain, determine the site from account details rather than manually trimming the domain.

### Part B — Select Two Operations

Pick one v1 operation and one v2 operation from the documentation that fit a learning need.

For each operation, fill in:

```text
Need:
Operation name:
Documentation page:
API version:
Method:
Endpoint for site:
Request schema:
Permissions/authentication method:
Response and pagination:
```

Do not invent a fake v2 operation for a resource just to make two URLs look alike.

### Part C — Small Check

If appropriate credentials are available:

1. Verify the host before sending the request.
2. Make a small call matching the need.
3. Record status and secret-free metadata.
4. Verify expected content within the learning scope.
5. Note what has not yet been verified.

If credentials have not been provisioned, complete the mapping and describe the planned check. Do not use another organization's credentials to fill the gap.

### Part D — Explain the Results

Answer these questions using evidence from the exercise:

- Why does this operation use v1 or v2?
- Where was the site determined from?
- Is this host API or intake?
- What did the key check confirm and not confirm?
- Is the response the complete result set?
- If moving to an SDK or Terraform, which target configuration needs review?

The exercise succeeds when you have the right operation, the right site endpoint, and results interpreted according to the contract of the exact API called.