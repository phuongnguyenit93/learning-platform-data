# Console, Cloud Shell, CLI, and OpenAPI

In Alibaba Cloud, the same resource can be managed through a web interface, a command line, or API calls. Understanding **Console, Cloud Shell, Alibaba Cloud CLI, and OpenAPI** helps learners pick the right tool when deploying applications, managing VPC/ECS/OSS, automating infrastructure, observing operations, and controlling costs. These four access methods have different interfaces, yet all must adhere to Alibaba Cloud identities, access permissions, and resource scopes.

This lesson belongs to the **Alibaba Cloud Overview** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The running example is **listing ECS (Elastic Compute Service) servers in a region**. This is a read-only operation, well suited for getting started before creating resources that may incur charges.

## Learning Objectives

After this lesson, learners can:

1. Explain the roles and differences among Console, Cloud Shell, CLI, and OpenAPI.
2. Select a tool based on the situation: exploring services, troubleshooting incidents, running repeatable commands, or integrating into an application.
3. Perform read operations on ECS information and understand dependencies on account, region, and RAM permissions.
4. Identify secure authentication approaches using RAM, roles, temporary credentials, and SDK credential resolution chains.
5. Analyze common errors, API rate limits, pagination, audit trails, and factors that can incur costs.

## 1. Four Ways to Control the Same Platform

| Tool | How It Works | Suitable Scenarios | Things to Watch Out For |
|---|---|---|---|
| **Alibaba Cloud Console** | Web interface to view and interact with resources | Exploring services, initial setup, visual inspection | Select the right account and region, and verify changes before confirming |
| **Cloud Shell** | Browser-based terminal with cloud tools preinstalled | Running quick operational commands, learning CLI without local setup | Sessions and local files may not persist long; still subject to access permissions |
| **Alibaba Cloud CLI** | Command-line program, typically invoking OpenAPI on the user's behalf | Scripts, batch checks, repeatable operational tasks | Configuring credentials, region, profiles, and script error handling |
| **Alibaba Cloud OpenAPI** | Programming interfaces per service, accessed via SDKs or signed HTTP | Integrating into backends, automation systems, or internal tools | Signing/authentication, API versions, endpoints, pagination, rate limits, and retries |

**Relationship among tools:** Console provides administrative forms and screens; Cloud Shell is a terminal environment capable of running the CLI; CLI translates command-line parameters into API calls; SDKs and your programs can also call OpenAPI. Alibaba Cloud verifies access permissions on the service side before returning results. Therefore, switching from Console to CLI does not elevate a user's privileges.

~~~mermaid
flowchart LR
    A["Administrator / Application"] --> B["Console"]
    A --> C["Cloud Shell"]
    A --> D["Local / CI CLI"]
    A --> E["SDK in Application"]
    C --> F["Alibaba Cloud CLI"]
    D --> F
    F --> G["Service OpenAPI"]
    E --> G
    B --> G
    G --> H{"Authenticate & Check RAM Permissions"}
    H -->|Allowed| I["ECS / VPC / OSS / RDS ..."]
    H -->|Denied| J["Access Denied Error"]
~~~

The diagram shows a conceptual flow: Console may use internal interfaces alongside public OpenAPI; learners should not assume every UI action maps to a single public API call.

## 2. Common Concepts to Verify Before Operating

**Alibaba Cloud account** is the boundary of resource ownership, billing, and administration. Logging in successfully only proves identity; permission to perform actions is determined by policies attached to RAM users/roles, policy conditions, and service configurations.

**RAM (Resource Access Management)** manages identities and authorization. For lab exercises, learners should use an identity with ECS read permissions rather than a root/primary account with broad privileges. **STS (Security Token Service)** issues temporary credentials when an application or person assumes a role.

**Region** is the resource deployment area, such as `ap-southeast-1` (Singapore). The list of ECS instances in one region does not automatically represent all regions. In many services, the region and endpoint of an API call must match.

**Resource ID** identifies a specific resource, such as the ID of an ECS instance. **RequestId** commonly appears in API responses and is useful when looking up incidents in logs or contacting support.

A successful operation typically requires three conditions simultaneously:

- **Right identity and permissions:** having permission to invoke the corresponding API action, such as `ecs:DescribeInstances`.
- **Right scope:** right account, region, resource, and endpoint.
- **Right inputs:** valid API name, parameters, version, or data format.

In practice, “not seeing any ECS instances” can simply result from looking at the wrong region or account. Do not assume the resource has vanished.

## 3. Alibaba Cloud Console: Visual Observation and Interaction

Console is a good starting point when getting familiar with Alibaba Cloud: users sign in, choose a service, inspect resource lists, and use forms to configure settings. For example, an administrator wants to inspect servers:

1. Sign in to the Alibaba Cloud Console using an authorized RAM identity with MFA enabled per organizational policy.
2. Open the **Elastic Compute Service (ECS)** service.
3. Check the account and select the region to observe, such as Singapore (`ap-southeast-1`).
4. Open the **Instances** list and inspect Instance ID, status, VPC, instance type, and related details.
5. If investigating why a machine is unreachable, cross-check VPC, vSwitch, security groups, and monitoring next; do not rush to alter access rules.

Menu paths and buttons in the Console may change across UI updates and services. The core workflow is identifying **service → region → resource list → details/actions**.

Console allows visual verification, yet repeating operations across multiple regions or accounts is hard to reproduce and audit if you rely solely on remembering mouse clicks. That is why you need CLI and APIs for repeatable workflows.

### When Should Console Be Preferred?

- Exploring an unfamiliar service's configuration and inspecting data fields.
- Viewing CloudMonitor charts, bills, events, or resource states.
- Performing infrequent tasks that benefit from visual confirmation.

For high-impact changes such as deleting ECS instances, editing security groups, or creating billable instances, carefully review the impact, region scope, and recovery plan before confirming.

## 4. Cloud Shell: Terminal in the Browser

**Alibaba Cloud Cloud Shell** provides a command-line environment launched from the Console. It typically comes preinstalled with Alibaba Cloud CLI and helper utilities so you can practice quickly without preparing a local machine. Operational permissions in Cloud Shell depend on the session authentication mechanism and the permissions granted to the active identity.

Illustrative workflow:

1. From the Alibaba Cloud Console, open Cloud Shell and complete session initialization steps if prompted.
2. Check CLI status and granted permissions for the session.
3. Try **read-only** commands:

~~~bash
# View installed CLI version
aliyun --version

# List regions returned by the ECS API
aliyun ecs DescribeRegions

# List up to 10 ECS instances in the Singapore region
aliyun ecs DescribeInstances --RegionId ap-southeast-1 --PageSize 10
~~~

The response from `DescribeInstances` is typically JSON containing total instance count, the instance list, and a request ID. The abbreviated example below only illustrates the structure, not the output of an actual account:

~~~json
{
  "TotalCount": 1,
  "Instances": {
    "Instance": [
      {
        "InstanceId": "i-example123",
        "InstanceName": "demo-web",
        "Status": "Running"
      }
    ]
  },
  "RequestId": "example-request-id"
}
~~~

If the result shows no instances, verify that the region in the command matches the region selected in the Console. If you receive a permission error, check the RAM policy attached to the identity in use.

**Notes on Cloud Shell sessions:** this environment is meant for operations and experimentation; do not treat session local storage as a durable home for scripts, backups, or long-term secrets. Store source code in an appropriate version control system, and avoid putting credentials into command history or shareable content.

## 5. Alibaba Cloud CLI: Repeatable Administration

Alibaba Cloud CLI, typically invoked via the `aliyun` command, allows calling service APIs from a terminal on a personal machine, bastion host, or task runner. When working outside Cloud Shell, install the CLI from official channels and determine a suitable credential retrieval mechanism.

One interactive configuration method is:

~~~bash
# Initialize or adjust CLI configuration on a machine with aliyun installed
aliyun configure

# Test the ECS API with a read-only operation
aliyun ecs DescribeInstances --RegionId ap-southeast-1 --PageSize 10
~~~

The configuration command may prompt for the authentication method, default region, output format, and other parameters depending on the CLI version. In real environments, prefer **roles and temporary credentials**, and follow your organization's secrets management procedures. Never store AccessKeys in repositories, shareable scripts, or logs.

### Understanding an API Command's Syntax

In the example `aliyun ecs DescribeInstances --RegionId ap-southeast-1 --PageSize 10`:

| Part | Meaning |
|---|---|
| `aliyun` | Alibaba Cloud CLI program |
| `ecs` | Elastic Compute Service |
| `DescribeInstances` | OpenAPI action name to query ECS instance details |
| `--RegionId ap-southeast-1` | Parameter specifying the Singapore region |
| `--PageSize 10` | Requests the API to return at most 10 records per page, within service limits |

The command above is a **read-only** example. Do not turn it into a full inventory tool without handling pagination. When the number of instances exceeds the page size, pass the appropriate `PageNumber`, iterate through pages, and verify the total returned count according to the API's rules.

### Profiles, Environments, and Scripts

The CLI supports configuration mechanisms for multiple working contexts. Operations teams typically separate learning, staging, and production environments to reduce the chance of operating on the wrong target. Before running batch scripts, print or verify the active account, region, and execution identity using mechanisms supported by the environment.

For example, a script gathering all ECS instances across multiple regions must:

1. Determine the exact list of regions that actually need inventorying.
2. Call `DescribeInstances` separately for each region.
3. Handle all result pages and API errors.
4. Record the region, Instance ID, collection timestamp, and RequestId when available.
5. Implement rate limiting and controlled retries to avoid throttling.

For complex infrastructure provisioning tasks, CLI scripts can help, yet require managing state, permissions, and recovery. As scale grows, consider an appropriate Infrastructure as Code tool instead of relying on hard-to-control sequences of manual commands.

## 6. OpenAPI: Programmatic Interface to Services

**OpenAPI** in the context of Alibaba Cloud is the set of programming interfaces published by each service. Each API's documentation defines the action name, required parameters, response format, error codes, required permissions, limits, and API version information. Do not assume every service uses the same protocol or parameter names.

For instance, ECS provides the `DescribeInstances` operation. Applications call this API to build server inventories, summarize states, or inspect resources before deployment. When coding, prefer **official SDKs** or request-signing libraries rather than assembling authentication signatures manually.

### OpenAPI Explorer

**OpenAPI Explorer** is a tool for exploring and testing API calls alongside Alibaba Cloud documentation. A safe workflow:

1. Locate the ECS service and the `DescribeInstances` action.
2. Check required permissions, endpoint, region, and parameters.
3. Fill in `RegionId = ap-southeast-1` and choose a small pagination parameter.
4. Send a read-only call using an authorized identity.
5. Inspect the response, RequestId, and error codes (if any).
6. Reference the SDK sample provided by the tool, then adapt it to your application's authentication mechanism.

An action in Explorer still invokes the live service. For APIs that create, modify, or delete resources, read the impact and potential charges carefully before executing.

### Example: Calling ECS OpenAPI with the Python SDK

Below is an illustrative example using the modern Alibaba Cloud SDK. This code **does not embed an AccessKey**; the credential provider retrieves credentials from validly configured sources such as environment variables or roles. Install the corresponding SDK packages before running.

~~~bash
python -m pip install alibabacloud-credentials alibabacloud-tea-openapi alibabacloud-ecs20140526
~~~

~~~python
from alibabacloud_credentials.client import Client as CredentialClient
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_ecs20140526.client import Client as EcsClient
from alibabacloud_ecs20140526 import models as ecs_models

region_id = "ap-southeast-1"

# Retrieve credentials according to the runtime environment configuration.
credential = CredentialClient()

# ECS endpoint corresponding to the region used in the example.
config = open_api_models.Config(credential=credential)
config.endpoint = "ecs.ap-southeast-1.aliyuncs.com"

client = EcsClient(config)
request = ecs_models.DescribeInstancesRequest(
    region_id=region_id,
    page_number=1,
    page_size=10,
)

response = client.describe_instances(request)
print("TotalCount:", response.body.total_count)
print("RequestId:", response.body.request_id)
~~~

Key points to understand in the snippet:

- `CredentialClient` looks up authentication sources according to SDK-supported mechanisms; the underlying account/role still needs corresponding ECS permissions.
- `config.endpoint` selects the ECS OpenAPI address; `region_id` specifies the region of the data to read.
- `DescribeInstancesRequest` represents typed parameters instead of building raw HTTP strings manually.
- `response.body` holds the API response payload; an application must add exception handling, pagination, retries, and safe logging before production use.

Endpoints, package names, and credential provider capabilities must be cross-checked against the SDK/library version chosen by the actual project. When running on ECS, containers, or serverless functions, prefer assigning an appropriate role to the workload to avoid distributing long-lived access keys.

### Why Are SDKs Usually Better Than Manual HTTP Signing?

OpenAPIs require credentials and request-signing rules. SDKs handle error-prone details such as signatures, parameter encoding, endpoints, errors, and data types. If direct HTTP calls are unavoidable, developers must follow the **exact signing protocol and published API version for that service**, and never send an AccessKey Secret as a plaintext public parameter.

## 7. Identity, RAM, and Minimum Security Practices

Regardless of the tool used, distinguish **authentication** (verifying who is calling) from **authorization** (whether the caller is allowed to perform that action). Common mapping:

| Access Channel | Identity Mechanism to Watch |
|---|---|
| Console | Account or RAM user login session, MFA, and associated RAM policies |
| Cloud Shell | Authentication context of the Cloud Shell session and actual granted permissions |
| CLI | Profiles/configuration, short-lived credentials, or supported auth mechanisms |
| SDK/OpenAPI | Credential provider, RAM role/STS, or credential source configured for the workload |

A minimal RAM policy for the **list ECS instances** exercise can be designed along these lines (illustrative sample; verify policy alignment with your organization and actual APIs):

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ecs:DescribeInstances",
        "ecs:DescribeRegions"
      ],
      "Resource": "*"
    }
  ]
}
~~~

Some `Describe` operations support or require broad resource scopes; for other APIs, check resource restriction capabilities and conditions in the authorization documentation. Do not copy this example into a full-system administrative policy without assessing real needs.

**Guiding principles:**

- Prefer **least privilege**: grant only the actions, resources, and conditions required for the exercise.
- Use **RAM roles and STS** for automated systems whenever the deployment platform supports them.
- Enable MFA for administrative accounts; minimize using the root account for day-to-day work.
- Never place AccessKeys, security tokens, or sensitive data into Git, screenshots, logs, displayed errors, or public support tickets.
- Separate permissions among learning, staging, and production environments; review and revoke credentials when no longer needed.
- Inspect action history via **ActionTrail** and operational metrics via **CloudMonitor** when appropriately configured/licensed.

## 8. From API Calls to Reliable Operations

A command succeeding once is not enough to put it into a scheduled job or backend. Necessary considerations include:

| Issue | Common Symptoms / Causes | Resolution |
|---|---|---|
| Wrong account or region | Empty list even though ECS instances appear in Console elsewhere | Verify account, region, endpoint, and filter conditions |
| Insufficient RAM permissions | API returns authorization/permission error | Look up the API action, policies, roles, and applicable conditions; add only needed permissions |
| Wrong or expired credentials | Auth/signature/token errors | Check credential source, STS expiration, system clock, and SDK/CLI config |
| Invalid parameters | Error codes related to `InvalidParameter`, region, or format | Cross-check documentation for the exact API and version being called |
| Missing pagination | Only a subset of resources appears | Use `PageNumber`/`PageSize` or pagination tokens per API rules |
| Rate limiting | Throttling errors when calling too rapidly | Reduce call frequency, use exponential backoff and jitter; respect service quotas |
| Timeouts / transient errors | Network or service fails to respond in time | Set timeouts, log RequestId, use bounded retries; distinguish retryable errors |
| Executing mutating commands | Creating billable resources, changing permissions, or accidental deletion | Confirm environment, preview impact, use confirmation mechanisms and idempotency if supported |

**Especially for write operations:** a timeout does not prove the previous request failed. Never blindly loop resource creation or deletion commands. Use a client token/idempotency key when supported by the API, or check resource state before deciding to rerun.

**Cost awareness:** listing ECS instances does not create new servers, yet creating ECS instances, storage, data transfers, network addresses, databases, or enabling other services can increase costs. When writing scripts or applications, control resource counts, regions, lifecycles, and budgets; verify which products incur charges before enabling them.

## 9. Synthesis Lab: Inventorying ECS Across Four Channels

**Context:** A development team wants to identify running ECS instances in the Singapore region before configuring monitoring and calculating infrastructure costs. The team has read-only permissions on a lab account.

**Step A — Console.** Open ECS, select Singapore, and record the observed instance count and Instance IDs. If there are no instances, record 0; do not create new ones just to test the exercise.

**Step B — Cloud Shell.** Open a Cloud Shell session and run:

~~~bash
aliyun ecs DescribeInstances --RegionId ap-southeast-1 --PageSize 10 --PageNumber 1
~~~

Check `TotalCount`, the `Instances.Instance` field (if present), and `RequestId`. If the total exceeds the returned records, request the next page and aggregate.

**Step C — CLI on a local machine or authorized lab environment.** Use a dedicated lab credential profile and run the same operation. Compare the list with Cloud Shell, noting that the two sessions may be using **different identities/accounts** even within the same region.

**Step D — OpenAPI Explorer or SDK.** Locate `DescribeInstances`, send equivalent parameters, and compare Instance IDs. With the SDK, parse the response and store only needed fields, avoiding logging any credentials.

**Suggested observation table:**

| Channel | Verified Account/Role | Region | Total ECS | Result |
|---|---|---|---|---|
| Console | Fill from lab environment | `ap-southeast-1` | … | Pass / needs check |
| Cloud Shell | Fill from actual session | `ap-southeast-1` | … | Pass / needs check |
| CLI | Fill from profile/role | `ap-southeast-1` | … | Pass / needs check |
| OpenAPI | Fill from SDK/Explorer identity | `ap-southeast-1` | … | Pass / needs check |

**Completion criteria:** learners identify why data might differ across channels, name the RAM actions required for read commands, understand how to control pagination, and describe where to find the RequestId when errors occur.

### Self-Check Questions

1. Why can someone who can log into the Console still receive an error when calling `DescribeInstances`?
2. How do Cloud Shell and a locally installed CLI differ in runtime environment, file persistence, and credential management?
3. When the Console shows 23 instances yet the CLI only returns 10 records, what should be checked?
4. In a backend running on ECS or a container platform, why are RAM roles and STS usually better than embedding an AccessKey in source code?
5. Why should read-only OpenAPI operations be distinguished from create/delete operations when designing retries?

## 10. Connecting to Upcoming Topics

Console provides initial visibility into **VPC, ECS, OSS, and databases**; Cloud Shell and CLI support repeatable operational tasks; OpenAPI and SDKs embed those capabilities into applications, automation systems, and event flows. When moving to containers, serverless, or monitoring, the core principles stay the same: **right identity, least privilege, explicit region, right API version, and observable results**.

Suitable reference materials during real implementations include: Alibaba Cloud Console/Cloud Shell guides, Alibaba Cloud CLI docs, OpenAPI Explorer and ECS API Reference, RAM/STS docs, official SDKs, ActionTrail, and CloudMonitor. Cross-check parameters, permissions, endpoints, and limits against your active service versions before moving examples into production.
