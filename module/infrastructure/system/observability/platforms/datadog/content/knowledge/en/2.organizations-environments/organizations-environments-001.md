# Datadog site, organization, and how to select the corresponding endpoint

An Agent has a valid API key, yet data still does not appear on the screen you are viewing. A script calling the API is authorized, yet sends requests to the wrong domain. Two teams both use Datadog, yet cannot see each other's data even though their service names are identical. These situations usually require checking three concepts: **site**, **organization**, and **endpoint**.

In the Datadog module, connecting metrics, logs, and APM traces only makes sense when data goes to the right destination and the right organizational scope. Choosing an endpoint is a foundational configuration decision: it affects the ingestion path, authentication, data discoverability, and how the observability system is governed.

This lesson explains how to determine the connection destination before deployment. The examples only use a few familiar sites for illustration; they are not an exhaustive list of sites or endpoints for every Datadog product.

## 1. Learning objectives

After this lesson, you can:

- Distinguish a Datadog site from an organization and an application environment.
- Distinguish a UI URL, an API endpoint, and a telemetry ingestion endpoint.
- Choose a site value based on the actual organization rather than guessing from the region where the application runs.
- Explain the role of an API key and other API authentication credentials.
- Identify misconfigurations of site, organization, and endpoint type.
- Test connectivity layer by layer without exposing authentication credentials.

You should know that a URL consists of a protocol, a hostname, and a path. You do not need to install the Agent yet to complete the exercises in this lesson.

## 2. Site: the Datadog deployment to which an organization belongs

Datadog has multiple sites. A site can be understood as a Datadog deployment with corresponding access domains and connection destinations. The site is tied to where an organization is created and where that organization's data is ingested according to product configuration.

A site is not an application environment name such as `production` or `staging`. Nor is it the cloud region where the application is running.

For example, an application placed in a cloud region in Asia does not automatically imply that the operations team's organization belongs to an Asian site. The organization may have been created on a different site based on organizational decisions. When connecting to that organization, you must use the organization's site.

### Site and data requirements

Choosing a site may relate to network latency, contractual requirements, data governance, and organizational policies. However, you must not infer that simply choosing a site satisfies all legal requirements or all data residency regulations.

Specific requirements must be determined with the responsible team, checking the service scope, data types, and relevant terms. This lesson focuses on choosing the right technical destination, not evaluating compliance for a specific organization.

## 3. Organization: account, data, and governance scope

An organization is an organizational scope in Datadog, tied to the data, users, authentication credentials, and configurations of that scope. When you open a dashboard or search logs, you are operating within a specific organization.

One site can contain multiple organizations. Therefore:

```text
Same site does not mean same organization.
Same service name does not mean same dataset.
Logging into the right domain is not enough to confirm you are viewing the right organization.
```

For example, organizations `commerce-prod` and `commerce-lab` can reside on the same site. They can both have data carrying the tag `service:order-api`. When searching for data, you need to confirm the organization before checking tags.

The organization names in this lesson are illustrative names. You should not infer actual organization names or structure solely from directory names, project names, or application names.

### Organization does not mean application environment

One organization can hold data for multiple environments, distinguished by tags such as `env:production` and `env:staging`. An organization may also choose to separate certain environments into different organizations according to governance requirements.

These two organizational approaches involve trade-offs in access permissions, management, data correlation, and operations. There is no rule that every environment must have its own separate organization.

In particular, the tag `env:production` only describes data. It does not change the site and does not automatically route data to a production organization.

## 4. Endpoint: address for a connection function

An endpoint is an address that a browser or program connects to in order to perform a function. In Datadog practice, at least three groups need to be distinguished.

| Address group | Purpose | Component using it |
| --- | --- | --- |
| UI URL | Log in and operate in the web application | Browser |
| API endpoint | Perform API operations according to the corresponding path and permissions | Scripts, automation tools, integrated applications |
| Data ingestion endpoint | Receive metrics, logs, traces, or related product data | Agent, library, or appropriate forwarder |

Do not take the URL currently open in the browser and use that exact URL as the destination for sending logs or calling all APIs. Even within the same site, functions can use different hostnames, paths, and authentication mechanisms.

### Example distinguishing US1 and EU

| Illustrative site | Site value commonly used in configuration | UI URL | API base URL |
| --- | --- | --- | --- |
| US1 | `datadoghq.com` | `https://app.datadoghq.com` | `https://api.datadoghq.com` |
| EU | `datadoghq.eu` | `https://app.datadoghq.eu` | `https://api.datadoghq.eu` |

This table illustrates that the site value, UI hostname, and API base URL are three different values. It does not list all sites and does not describe the ingestion endpoints of each product.

In actual deployment, match the organization's site against the configuration guide for the exact Agent, library, or API being used. Do not construct the hostname of another site by guessing and replacing the suffix.

### A base URL is not yet a full endpoint

An API request usually consists of a base URL, a resource path, an HTTP method, parameters, and authentication credentials.

```text
Illustrative base URL:
https://api.datadoghq.eu

API key validation path:
/api/v1/validate

Full URL:
https://api.datadoghq.eu/api/v1/validate
```

Another API may have a different path, version, and permissions. A successful key validation request does not confirm that every other API will be permitted.

## 5. Relationship between site, organization, and authentication credentials

You can visualize the model as follows:

```mermaid
flowchart TD
    S[Datadog site] --> A[Organization A]
    S --> B[Organization B]
    A --> K[Credentials of A]
    A --> D[Data and configuration of A]
    B --> J[Credentials of B]
    B --> E[Data and configuration of B]
    C[Agent or program] --> T[Endpoint matching site and function]
    K --> C
    T --> A
```

The diagram is a mental model, not a representation of Datadog's entire internal architecture. It emphasizes that both the connection destination and the scope of authentication credentials must match.

### API key

An organization's API key is typically used to authenticate data submission and in APIs that require this key type. A key is not a shared value across all organizations or all sites.

When checking configuration, you need to know which organization the key was issued for and which stream it is used for. Do not copy keys into documentation, logs, tickets, or screenshots for others to identify. You can use the secret's name or reference identifier in a secret management system.

### Other authentication types

Some API operations also require an application key or another authentication mechanism depending on the API and integration method. Execution permissions may depend on the user, service account, scope, or related roles.

Therefore, you need to check the documentation for the exact endpoint:

- Which authentication type is required?
- Which organization does it belong to?
- Does it have the required permissions for the operation?
- Is it calling the endpoint of the right site?

Do not treat a permission error as sole proof of the wrong site. A request may reach the right site yet lack permission for the function being called.

## 6. Process for selecting an endpoint before deployment

### Step 1: identify the target organization

Record the organization expected to receive data or be managed via API. Confirm with the responsible person that this is the target for the project and environment being deployed.

If the account can access multiple organizations, check which organization is currently selected. A successful login in the same browser does not guarantee every tab is displaying the same context.

### Step 2: identify the organization's site

Use the organization information and the corresponding UI domain to confirm the site. In cases going through SSO or an intermediate login path, do not use the identity provider's hostname as the Datadog site.

If an existing collection system is already operating, its configuration can be a clue for cross-checking. However, do not copy blindly because it may belong to another organization or environment.

### Step 3: identify the connection function

Do you need to:

- Log into the UI?
- Call management or query APIs?
- Send metrics via the Agent?
- Forward logs?
- Send traces via an Agent or send directly using a supported mechanism?

The answer determines the endpoint type and the component to configure. The data transmission path can involve multiple hops, not just a single URL.

### Step 4: choose the configuration value for the right component

For example, with the Datadog Agent, the site can be specified via the `site` configuration or the `DD_SITE` environment variable depending on the deployment method.

```yaml
# Illustrative configuration snippet for an Agent connecting to the EU site.
# This is not a complete Agent configuration file.
site: datadoghq.eu
```

Or an illustration of how to set the variable in a PowerShell session:

```powershell
$env:DD_SITE = 'datadoghq.eu'
```

Setting a variable in a shell session only affects processes that inherit the environment from that session. It does not automatically update the configuration of a running Windows service, an already started container, or a workload on another system.

Do not add `https://` to the `DD_SITE` value when the component expects a site name. Conversely, a parameter that expects a full URL needs the protocol according to that component's documentation.

### Step 5: check configuration overrides

A component may have its own endpoint configuration or receive values from multiple places, such as environment variables, configuration files, and deployment tools. Precedence order depends on the component.

If an endpoint has already been directly overridden, changing `DD_SITE` will not necessarily change the actual destination of every data stream. You need to inspect the effective configuration rather than just looking at a single line in a file.

In particular, do not apply Agent endpoint parameter names to every library and integration. Configuration names and destination selection methods can differ.

### Step 6: test with a small scope

Perform an appropriate connectivity test, confirm the data or response in the right organization, and only then expand deployment. Test in order: connection destination, network, authentication, permissions or ingestion capability, and finally data discoverability.

Do not try sending a secret sequentially to multiple sites to "see which site accepts it." Determine the destination first, then test the chosen destination.

## 7. Example of validating an API key for the EU site

The following example illustrates a read request to validate an API key. It assumes the `DD_API_KEY` environment variable has been provided through an appropriate secret management mechanism. Do not enter real keys into documentation or shared command snippets.

```powershell
if ([string]::IsNullOrWhiteSpace($env:DD_API_KEY)) {
    throw 'API key is not present in the current process environment.'
}

$apiBaseUrl = 'https://api.datadoghq.eu'
$headers = @{ 'DD-API-KEY' = $env:DD_API_KEY }

$result = Invoke-RestMethod `
    -Method Get `
    -Uri ($apiBaseUrl + '/api/v1/validate') `
    -Headers $headers `
    -ErrorAction Stop

$result.valid
```

Only use the EU example when the target organization actually belongs to the EU site. For another site, choose the corresponding confirmed base URL.

### What does the validation result prove?

If the response indicates the key is valid, you have verified that the key can be used at that endpoint under the current request conditions. You have not proven that:

- The key belongs to the exact organization the project intends to use, if the secret of another organization on the same site was mistakenly selected.
- The Agent is running with the same configuration or the same key.
- Logs, metrics, and traces are all being ingested.
- User accounts have permission to view all related data.
- Other management APIs are authorized.

Do not print full headers or secrets when handling errors. When sharing evidence, prioritize error type, timestamp, hostname, and secret reference name with sensitive information redacted.

## 8. The trace transmission path may differ from the application's outbound path to Datadog

A common mistake is setting the site for the application and assuming all traces will go to the right place. You need to understand which component actually sends data outbound.

Example of a common model:

```text
Instrumented application
        ↓
Agent or collector in the environment
        ↓
Ingestion endpoint of the Datadog site
```

In this model, the application needs to find the right Agent or collector; the forwarding component needs to know the site and authentication credentials to send data to Datadog.

If the application cannot connect to the Agent, changing the site on the Agent side will not fix the first hop. If the Agent forwards data to the wrong site, the application successfully sending to the Agent still does not guarantee data appears in the intended organization.

An integration or direct-sending library may have a different configuration method. Draw the actual path for each stream before modifying endpoints.

## 9. Checklist of easily confused situations

| Situation | Causes to examine | Next verification step |
| --- | --- | --- |
| Can log in but do not see expected data | Wrong organization, view permissions, filters, or data has not arrived yet | Confirm organization, site, time range, and filters |
| API key is rejected | Wrong key, wrong site, key revoked, or incorrect request | Cross-check secret reference, site, and endpoint requirements |
| Key validation API succeeds but Agent cannot send | Agent uses different configuration, proxy, or different connection | Check effective configuration and Agent network path |
| Metrics exist but logs do not | The two streams have different configurations or endpoints | Separately check the logs pipeline and override configurations |
| Traces reach Agent but do not appear in APM | Downstream hop, product configuration, sampling, or search scope | Check each hop and the collected data |
| Data exists with the same service name but is not the expected data | Wrong organization, environment, or tagging method | Check `env`, `service`, `version`, and emission source |
| Request timeout or TLS error | DNS, proxy, firewall, certificate, or wrong endpoint | Check hostname and connectivity; keep TLS verification enabled |

Do not disable certificate verification just to bypass connection errors. Network errors should be investigated along the actual connection path; they should not be masked by a configuration that removes the ability to verify the destination server.

Also do not assert that a specific HTTP status code always equals a single cause. Read the endpoint type, error body, and request context, while avoiding putting secrets into reports.

## 10. Example configuration by environment

Suppose the organization `commerce-main` belongs to the EU site and receives data from both staging and production.

| Attribute | Staging | Production |
| --- | --- | --- |
| Target organization | `commerce-main` | `commerce-main` |
| Site | `datadoghq.eu` | `datadoghq.eu` |
| Environment tag | `env:staging` | `env:production` |
| Service name | `service:order-api` | `service:order-api` |
| Secret source | Managed reference for staging | Managed reference for production |

Having two environments on the same site does not prevent distinguishing them, provided tags and query configurations are correct. Whether to use separate keys or split organizations should follow governance design; do not infer it solely from environment names.

Now suppose a lab belongs to a different organization on US1. The lab configuration needs to be defined as a separate destination. Do not simply change `env:lab` on the production configuration and treat that as switching organizations.

### Configuration should be managed together

A deployment configuration set may need to record:

```text
Confirmed target organization:
Site:
Stream type: metrics / logs / traces / management API
Component actually sending outbound:
Effective configuration source:
Secret reference:
Endpoint overrides if any:
Environment and service tags:
Responsible person:
Post-deployment verification evidence:
```

This is an operational information template, not a Datadog configuration format. Do not put secret values into the form.

## 11. Changing site is not just changing a hostname

If an organization needs to move to another site, it should not be treated as changing a single environment variable. Planning is required for the target organization, authentication credentials, collection sources, configuration, access permissions, and data verification methods.

Historical data, dashboards, monitors, integrations, and automation workflows may require separate handling plans. Do not assume that old data or configurations will automatically appear on the new site after changing endpoints.

During a migration, a transitional phase may occur where some sources send to the old destination and some send to the new destination. This causes aggregate dashboards and alerts to miss data if not prepared for.

A plan needs to clearly define completion criteria, how to handle failed checks, and the impact of dual-shipping if applicable. Dual-shipping can also affect cost; understand the behavior of each stream before using it.

## 12. Mistakes to avoid

- **Choosing a site based on application server location:** must be based on the target organization and confirmed governance decisions.
- **Using `app.*` as the API base URL:** the web UI and the API serve different purposes.
- **Attaching `env:production` to switch organizations:** tags are not an account routing mechanism.
- **Changing `DD_SITE` and ignoring endpoint overrides:** the effective configuration may still point elsewhere.
- **Seeing a valid key and assuming everything is right:** must check organization, transmission stream, and actually received data.
- **Using one successful check for every pipeline:** metrics, logs, and traces can travel through different configurations.
- **Putting keys into logs to debug:** use secret references and redacted evidence.
- **Testing every site with the same secret:** determine the authorized destination before making requests.

## 13. Thinking practice exercise

You are tasked with connecting `inventory-api` in staging. The person in charge states that the target organization is `warehouse-observability`, belonging to the EU site. The application sends traces to an Agent in the environment, and the Agent sends data to Datadog.

Answer the following:

1. What site value needs to be configured for the forwarding component?
2. Why is `env:staging` still necessary even when the right organization has been selected?
3. Which connection hops need to be checked separately?
4. If the API key check succeeds but no traces appear, what will you check next?
5. If the secret actually belongs to another organization on the same site, why might a standalone key check fail to detect this business-level mix-up?
6. What evidence will you record so others can verify the deployment without viewing the real key?

A satisfactory answer identifies the right site, distinguishes the application-to-Agent hop from the Agent-to-Datadog hop, confirms the organization of the secret, and preserves the environment tag in the data.

## 14. Self-check

1. How do site, organization, and application environment differ?
2. Can one site contain multiple organizations with the same service name?
3. Why not use the UI URL for every API request or telemetry ingestion stream?
4. Does `DD_SITE` typically take a site name or a full URL?
5. Does changing an environment variable in a shell automatically fix a running service?
6. What does a successful API key check prove, and what does it leave open?
7. Why should changing a site be treated as a planned operational change?

When answering, describe the destination, authentication credentials, and each data hop. That line of reasoning helps identify the right place to fix instead of changing endpoints by guesswork.
