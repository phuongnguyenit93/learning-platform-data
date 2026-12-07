# Distinguishing API key, application key, and client token

An Agent sending metrics, a script managing monitors, and a web page sending user experience data can all connect to Datadog. These three streams do not share the same authentication needs. Using the wrong key type can cause connections to fail; placing a server-side secret into frontend code can expand the impact far beyond the original collection purpose.

In the Datadog module, metrics, logs, and APM traces need to be sent to the right organization; query or management operations require appropriate permissions; client-side data needs a mechanism designed for environments that cannot keep secrets. This lesson explains three common concepts: **API key**, **application key**, and **client token**.

All values in examples are placeholders. Do not use real keys in exercises, documentation, or shared code snippets.

## 1. Learning objectives

After this lesson, you can:

- Choose the credential type based on the connection stream and where code runs.
- Explain why an application key does not replace an API key in APIs that require both.
- Distinguish an application key from a RUM application identifier.
- Identify why a client token may appear on the frontend yet still needs to be managed.
- Design storage, authorization, verification, and controlled key rotation.
- Distinguish authentication errors, permission errors, wrong site, and collection misconfigurations.

You should understand HTTP headers, environment variables, and the difference between backend and frontend. You do not need to create real keys to complete this lesson.

## 2. Start from the connection stream

Before asking "which key is needed?", answer three questions:

1. Which component actually connects to Datadog?
2. Does it need to send data, read data, or manage configuration?
3. Is that component capable of keeping a secret?

Example:

```text
Agent on server → sends telemetry → can receive managed secrets.

Operations script → reads or manages via API → needs API authentication and permissions.

JavaScript in browser → sends client data → cannot hide secrets from users.
```

Do not infer the key type solely from the application name. One system with a frontend, backend, and Agent may use different mechanisms at each hop.

## 3. Comparison table of the three types

| Attribute | API key | Application key | Client token |
| --- | --- | --- | --- |
| Common role | Authenticates organization in data collection and APIs requiring an API key | Provides permission context for API operations requiring an application key | Allows supported client SDKs or streams to send data |
| Typical usage location | Agent, forwarder, backend, operational tools | Automation scripts or services in a server environment | Browser, client application, or appropriate integration |
| Does it need to be kept secret? | Yes | Yes | Designed so it can appear in the client per product guidance |
| Is it blanket admin permission? | Should not be interpreted as such; capability depends on endpoint and config | Permissions depend on principal, scope, and related permissions | Not an authentication credential for management APIs |
| Can it replace the other two types? | No | No | No |

This table describes common roles and does not replace per-endpoint authentication requirements. Some streams have other authentication mechanisms; follow the documentation of the exact API or SDK in use.

## 4. API key: authentication for organization and supported streams

An API key is tied to a Datadog organization. In many collection models, the Agent or forwarder uses an API key to send telemetry to Datadog.

```mermaid
flowchart LR
    A[Application and infrastructure] --> B[Agent or forwarder]
    S[Managed secret: API key] --> B
    B --> C[Ingestion endpoint of appropriate site]
    C --> D[Target organization]
```

An application can send data to a local Agent without directly holding the organization's API key. Determine the actual path to know which component must receive the secret.

### An API key does not mean permission for every API

Many API operations require an application key or another authentication mechanism in addition. An API key accepted for data submission does not prove it is qualified to read dashboards or edit monitors.

Conversely, an error on a management API does not prove the Agent cannot send data. The two streams can use different endpoints and permission requirements.

### Associate API keys with operational purpose

In internal governance, you should know which stream each key is used for, who is responsible, and which workloads depend on it. Clear reference names help with key rotation and incident handling.

Example secret reference names, not real keys:

```text
observability/production/datadog/collector-api-key
observability/staging/datadog/collector-api-key
```

How keys are split must fit the organization's governance model. There is no need to create one key per instance if doing so makes management harder without corresponding value; nor should keys be arbitrarily shared across scopes with different rotation needs and responsibilities.

## 5. Application key: permissions for API operations

An application key is used with APIs that require this key type. In many API requests, the application key is supplied alongside the API key: the API key relates to the organization, while the application key relates to the principal and permission scope of the operation.

The name "application key" is easily misunderstood. It does not mean this is a key that must be attached to every application you want to monitor. Setting up APM for a service does not mean embedding an application key in the service's code.

### Owning principal and scope

An application key can be governed in association with a user or service account depending on the usage model. Effective permissions relate to the principal's permissions and the scopes granted to the key.

If a script only needs to read one resource type, grant the scopes needed for that read rather than expanding to edit or delete permissions. Having appropriate scopes does not eliminate the requirement that the principal itself must hold the corresponding permissions.

For long-lived automation, design stable ownership. A script relying on a personal application key can be affected when that account's permissions or status change. A single staff member's key should not be treated as the default governance foundation for all team automation.

### Illustration of a request using two headers

Some Datadog APIs use headers as follows:

```http
GET /api/v1/monitor HTTP/1.1
Host: api.datadoghq.eu
DD-API-KEY: <managed-api-key>
DD-APPLICATION-KEY: <application-key-with-appropriate-read-permission>
```

This is a request shape illustration, not a command to run, and contains no real keys. The illustrative host belongs to the EU site; only use it when the target organization actually belongs to that site. Reading monitors must also meet the endpoint's permission requirements.

Do not use a client token in place of an application key. Nor assume an endpoint only needs an API key if that endpoint requires both.

## 6. Client token: for supported client streams

Code running in a browser cannot keep secrets in the same way a backend keeps secrets. Users can inspect JavaScript bundles, network requests, and many configuration values passed to the client.

A client token is designed for client-side collection streams supported by Datadog, such as user-facing application observability SDKs. It allows sending appropriate data types without placing secret API keys or application keys into client applications.

### Being present on the client does not mean no management is needed

A client token does not grant permission to read or manage an organization as a management API credential. However, misuse of the token can relate to unwanted data submission, analysis noise, or increased collection volume.

You need to know which application uses the token, who is responsible, and how to replace it if necessary. Use the control mechanisms supported by the product and deployment model; do not assume a single control option is a barrier against every type of abuse.

### Client token differs from API key and application key

Do not use an API key or application key as a "quick fix" when a frontend SDK is not sending data. First verify the right SDK type, organization, site, token, application configuration, and network path.

Also do not use a client token to call APIs that list monitors or manage dashboards. That is a stream with a different purpose and permission requirements.

## 7. Application key differs from RUM application ID

In Real User Monitoring configuration, you may encounter both `clientToken` and `applicationId`. The `applicationId` value identifies the RUM application; it is not an application key used to authorize management API calls.

Illustrative configuration data example:

```javascript
const browserObservationConfig = {
  applicationId: '<rum-application-id>',
  clientToken: '<client-token>',
  site: 'datadoghq.eu',
  service: 'storefront-web',
  env: 'staging',
  version: 'web-2.4.0'
};
```

The snippet above only illustrates common configuration values, not a complete SDK integration guide. Initialization methods and required options depend on the specific SDK.

Points to remember:

```text
applicationId: RUM application identifier.
application key: secret credential for API operations that require it.
clientToken: token for supported client collection streams.
```

If a secret application key was entered into frontend configuration and released, handle it as a potentially exposed secret. Fixing the variable name without rotating or revoking the key does not resolve the risk of the distributed value.

## 8. Choose key type by scenario

| Scenario | Option to consider | What must be confirmed |
| --- | --- | --- |
| Agent sending metrics or telemetry for an organization | API key for the corresponding collection stream | Organization, site, effective configuration |
| Backend sending data directly via a supported API | Endpoint's authentication mechanism, typically involving an API key | Data type, endpoint, secret protection method |
| Script reading monitors | API key and application key per API requirements | Read permissions, scopes, owning principal, site |
| Automation tool modifying configuration | Specific API's credentials and permissions | Least privilege, resource scope, change audit trail |
| Observability SDK in browser | Client token and identifiers per SDK | Token, application, site, allowed data to collect |
| User logging into the UI | Organization's login mechanism | Account, SSO, or authentication method enforced by the org |

Programmatic keys do not replace user login workflows. Do not ask operators to paste keys into a page that is not part of a confirmed integration flow.

### Short decision rules

```text
Code running on a client that cannot keep secrets?
→ Use the product-supported client mechanism.

Component sending telemetry on a backend or collector?
→ Check authentication for the sending stream, usually involving an API key.

Program reading or managing resources via API?
→ Check full key types, scopes, and endpoint permissions.
```

If the key type is still unclear, return to the connection path diagram. Do not choose based on a key name sounding similar to an application name.

## 9. Site, organization, and key must match

A key is not a shared value across all sites and organizations. When configuring a connection, confirm simultaneously:

```text
Target organization:
Site:
Endpoint and function:
Credential type:
Secret or token reference:
Required principal and permissions:
Component actually using it:
```

The fields `env`, `service`, and `version` help describe data. They do not route data to another organization and do not grant additional API permissions.

A valid API key for organization A can be the wrong key for a project needing to send to organization B. If the two organizations are on the same site, a standalone key check may not detect this business-destination mix-up. Manage key issuance sources and verify where data actually appears.

## 10. Keep secrets in the right place

### Backend and operational tools

API keys and application keys should be supplied through a secret management system or an appropriate controlled deployment mechanism. Restrict secret read access, do not commit them to repositories, and do not include them in error messages.

Environment variables are a way to pass values to a process, not proof that a secret is fully protected. Process configuration read permissions, deployment logs, and diagnostic tools still need to be reviewed.

When troubleshooting errors, avoid printing:

- Headers containing keys.
- URLs or parameters containing secrets.
- Entire configuration objects containing credentials.
- Secret contents extracted from the secret management system.

Prefer logging the reference name, key type, target hostname, timestamp, and error type with sensitive data redacted.

### Frontend and build process

If a variable is bundled into JavaScript sent to the browser, that value can be read by users. Naming a variable with `SECRET`, storing the value in an environment file, or obfuscating code does not turn it into a secret on the client.

Therefore, do not put API keys and application keys into frontend bundles. Only pass values that the client SDK is designed to use and configuration data permitted to be public under the product model.

### A proxy does not automatically solve everything

If a backend sits between the client and Datadog, the backend can hold secrets on behalf of the client. However, the intermediate endpoint must have authentication, functional limits, and traffic controls appropriate to the design.

A proxy that allows anyone to send arbitrary requests using a server-side key can become an unauthorized gateway for using that key. Hiding the key from the bundle alone is not enough to ensure a secure connection stream.

## 11. Manage lifecycle and key rotation

A key needs an operational owner, purpose, storage source, list of usage locations, and replacement plan. The secret value should not be the only piece of information identifying it.

### Controlled key rotation process

1. Identify all workloads or scripts depending on the old key.
2. Create replacement credentials in the right organization, with appropriate permissions.
3. Update the secret source and deploy to the consuming components.
4. Verify components picked up the new configuration and data or API streams work properly.
5. Monitor authentication errors, data gaps, and alert impacts.
6. Revoke the old key once transition criteria are met, or follow incident response procedures if the key was exposed.
7. Update governance records and any remaining references to the old key.

Do not assume that editing a value in the secret system causes all running processes to immediately pick up the new value. Some components need to reload configuration or be redeployed according to their mechanisms.

### When secret exposure is suspected

An API key or application key appearing in a public bundle, repository, log, or ticket must be handled under the organization's incident process. Actions may include rotating or revoking the key, checking usage locations, assessing related activity, and fixing the exposure path.

Simply removing the key line from a new code version does not ensure old copies, history, or artifacts have disappeared. The focus is making the exposed value unusable and reducing the chance of recurrence.

For a client token, evaluate the situation according to the client stream's function and abuse potential. Do not mechanically apply the same impact severity as an administrative application key, yet also do not ignore abnormal data submissions or rising costs.

## 12. Check errors layer by layer

| Symptom | Questions to check | What not to conclude hastily |
| --- | --- | --- |
| Agent not sending data | Does the API key match the organization, site, and process receiving the secret? | All data types use the exact same configuration |
| API returns authentication error | Are key type, header, site, and active value right? | Simply granting more permissions will fix it |
| API rejects operation | Do the principal and application key have the required permissions and scopes? | The API key is definitely invalid |
| Frontend SDK not sending data | Do client token, application ID if needed, site, and SDK config match? | Must replace with an application key |
| Key check succeeds but no data appears | Is the sender using the right key and is data going into the right organization? | Successful authentication equals whole pipeline success |
| Failure after account changes | Which principal or permissions does the automation depend on? | Every key shares the same lifecycle as personal accounts |

When analyzing HTTP responses, read the error body and endpoint requirements. Do not use a single status code as the conclusion for every cause; proxies, permissions, and request configurations can all play a role.

Do not send a key to an unconfirmed hostname just to test connectivity. Select the right destination first, then check network, authentication, permissions, and results in order.

## 13. Complete scenario: a store with three Datadog streams

The system consists of `storefront-web`, `order-api`, infrastructure Agents, and a monitor automation tool.

### Stream A: Agent sending telemetry

The Agent receives an API key via the deployment environment's secret mechanism. It sends data to the endpoint of the site corresponding to the target organization. Tags such as `env`, `service`, and `version` describe the data source.

There is no need to give the monitor management tool's application key to the Agent just because both use Datadog.

### Stream B: frontend sending experience data

The client SDK uses a client token and required application identifiers. The configuration contains the frontend service name, environment, and frontend version.

Do not put the Agent's API key or the automation application key into web code. Also do not send sensitive form data just because the SDK has been integrated.

### Stream C: monitor management automation

The operational tool uses credentials per API requirements, tied to an appropriate principal and permissions. If only reading is needed, grant necessary read permissions; if modification is needed, edit permissions must be designed to match work scope.

The tool has its own secret source and lifecycle so key rotation does not accidentally disrupt Agent collection.

| Stream | Type to focus on managing | Verification evidence |
| --- | --- | --- |
| Agent | API key | Data appears in the right organization and source |
| Frontend | Client token, application ID when required by SDK | Client data matches application, environment, and collection config |
| API automation | API key, application key, or mechanism per endpoint | Operations with right permissions, right resources, and right site |

Successfully verifying one stream does not substitute for verifying the other two streams.

## 14. Thinking practice exercise

Read the hypothetical configurations and identify the issues:

1. A developer enters an application key into the `applicationId` field of a RUM configuration and builds the frontend.
2. A script only reads monitors yet uses an application key with many unnecessary modification permissions.
3. The Agent's secret was rotated in the secret management system, yet the process continues sending with the old key.
4. A client token is used in the header of a dashboard management API.
5. An API key is valid, yet belongs to the lab organization instead of production.

For each case, state:

- The type of mix-up occurring.
- Potential consequences for functionality, permissions, or data.
- Evidence to inspect without exposing keys.
- How to fix it and verification conditions after fixing.

A satisfactory answer identifies Case 1 as both the wrong value type and a potential secret exposure; requires checking effective configuration in Case 3; and does not treat Case 5 as correct solely because the API key passes a validity check.

## 15. Self-check

1. Why can a single system require multiple types of Datadog credentials?
2. How do an API key and an application key complement each other's roles in an API requiring both?
3. Why is an application key not a RUM application ID?
4. Even though a client token can appear on the frontend, in what aspects does it still need management?
5. How do an application key's scopes relate to the owning principal's permissions?
6. Why is a frontend environment variable not a place to hide an API key?
7. After rotating a secret, what must be checked to know the process is truly using the new value?
8. Why is a valid key not enough to prove data is entering the project's right organization?

Answer in terms of the connection stream, where code runs, and required permissions. Those three factors help choose the right credential type and keep usage scope clear.
