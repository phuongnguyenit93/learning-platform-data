# Resource IDs, Endpoints, and Naming Conventions on Alibaba Cloud

When building applications on **Alibaba Cloud**, a resource often appears in several forms: a name chosen by engineers for easy recognition, a system-assigned ID for API calls, an endpoint address for connecting, and tags for governance. Confusing these values can cause an application to call the wrong region, misconfigure access permissions, or act on the wrong production resource.

This lesson belongs to the **Alibaba Cloud Overview** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The concepts below will be used throughout deploying VPC networking, ECS servers, OSS storage, databases, containers, serverless, and event integration. The goal is to know how to **identify the right resource, connect to the right service, and name systematically**, laying a foundation for infrastructure that is secure, scalable, easy to monitor, and ready for cost allocation.

After this lesson, learners can:

- Distinguish resource ID, resource name, region/zone ID, ARN, tags, endpoints, and actual application access addresses.
- Choose the right public endpoint or internal/VPC endpoint based on service, region, and caller location.
- Design naming conventions compatible with each resource type's constraints, especially OSS buckets.
- Pass IDs between resources using Infrastructure as Code (IaC), record operational metadata, and troubleshoot common identification errors.

## 1. Big Picture: Identifiers Differ from Connection Addresses

Suppose a development team operates the `orders` service in Singapore and stores invoice files on OSS. The following values serve different purposes:

| Concept | Illustrative Example | Question Answered |
| --- | --- | --- |
| **Account ID** | `<account-id>` | Which Alibaba Cloud account owns the resource? |
| **Region ID** | `ap-southeast-1` | In which region is the resource deployed? |
| **Zone ID** | An available zone in `ap-southeast-1` | Where does a zone-bound resource reside? |
| **Resource ID** | `i-<ecs-issued-id>`, `vpc-<vpc-issued-id>` | Which specific object must the API reference? |
| **Resource name** | `acme-prod-orders-api-apse1-01` | How do humans recognize this object? |
| **Tag** | `environment=prod`, `project=orders` | By what criteria are resources filtered, inventoried, and cost-allocated? |
| **API endpoint** | `ecs.ap-southeast-1.aliyuncs.com` | Where do SDKs/APIs send management requests to the service? |
| **Resource access address** | `<bucket>.oss-ap-southeast-1.aliyuncs.com` | By what address do applications access data or connect to the resource? |
| **ARN** | `acs:ram::<account-id>:role/<role-name>` | In a RAM context, how is the resource or principal represented for authorization? |

**Core principle:** a human-readable name does not replace a resource ID; a resource ID is not a hostname; an endpoint does not uniquely identify a single resource. When looking up or operating resources, record **account, service, region, resource type, and ID**. Include Zone if the resource type is zone-bound.

```text
Alibaba Cloud Account
  └── Region: ap-southeast-1 (Singapore)
       ├── VPC: Alibaba Cloud-issued ID, operations-chosen name
       │    └── vSwitch: own ID, resides in one zone
       │         └── ECS: own InstanceId, has private IP
       └── OSS: bucket with globally unique name across OSS, object has object key

Application / CLI / SDK ──[service endpoint in region]──> Alibaba Cloud API
                                   └──[resource ID / bucket + object key]──> Target Object
```

## 2. Resource IDs: Who Creates Them and When Are They Used?

A **Resource ID** is an identifier assigned by the service upon object creation. APIs typically use the ID to read status, update configuration, attach tags, or reference dependent resources. An ID is an *opaque* string: store and pass it intact without parsing suffixes to infer account, region, or creation order.

| Service / Object | Common ID Field | Usage |
| --- | --- | --- |
| ECS instance | `InstanceId`, typically prefixed with `i-` | Look up, start, or manage a specific VM |
| VPC | `VpcId`, typically prefixed with `vpc-` | Attach vSwitches and network components to the right VPC |
| vSwitch | `VSwitchId`, typically prefixed with `vsw-` | Choose a subnet to place ECS or other resources |
| Security Group | `SecurityGroupId`, typically prefixed with `sg-` | Select the traffic-control policy group |
| ApsaraDB RDS instance | `DBInstanceId` | Specify the database instance in administrative API calls |
| OSS bucket | **Bucket name** | Identifies a bucket in OSS; does not use an ECS-like instance ID |
| OSS object | **Object key** within a bucket | Identifies a file/object, e.g., `invoices/2026/0001.pdf` |

The prefixes in the table help when reading logs; **do not rely on prefixes as a format contract across all services and eras**. Retrieve actual IDs from API responses, Terraform outputs, Resource Center, or the service's details page. For instance, when the VPC creation API returns `VpcId`, pass that exact value into the vSwitch creation request; the VPC name is only for operator lookup.

Lifecycle notes:

1. Display names of many resource types can be edited; the resource's own ID is preserved during renaming if the service supports renaming.
2. When a resource is deleted and recreated, the new resource may receive a new ID even if the old name is reused. Therefore, never treat names as primary keys in deployment systems.
3. An OSS bucket name cannot be changed after creation; using a different name requires planning a new bucket and migrating data/related configs.
4. An ID does not grant permissions on its own. Access is still evaluated against RAM policies, identity, network policies, and service configuration.

### Resource IDs and ARNs Are Not the Same

In **Resource Access Management (RAM)**, policies can reference resources via an **Alibaba Cloud Resource Name (ARN)**. One ARN form in policies is:

```text
acs:<ram-code>:<region>:<account-id>:<relative-resource-id>
```

Example ARN of a RAM role:

```text
acs:ram::<account-id>:role/orders-readonly
```

In this example, the region field is empty per the RAM role ARN format. Some resource management APIs use the `arn:acs:...` representation; therefore, **always check the ARN format specified by the API or service in use**, rather than manually prepending a prefix to a resource ID. When writing RAM policies, use only ARNs and actions supported by the service's authorization documentation; avoid broad wildcards merely for convenience.

## 3. Region, Zone, and Endpoint

**Region** is the geographic scope of deployment, such as `ap-southeast-1` (Singapore). **Zone** is an availability domain within a region, applying to resources such as vSwitches and ECS. When working with a regional API, you generally need both `RegionId` and the corresponding endpoint. Choosing the wrong region can cause the API not to find an ID even though the resource exists in another region.

### 3.1 Common Address Types

| Type | Example in Singapore | Usage |
| --- | --- | --- |
| ECS public API endpoint | `https://ecs.ap-southeast-1.aliyuncs.com` | Call ECS OpenAPI over the public network |
| ECS VPC API endpoint | `https://ecs-vpc.ap-southeast-1.aliyuncs.com` | Call ECS OpenAPI over supported internal networks in the same region |
| OSS public endpoint | `https://oss-ap-southeast-1.aliyuncs.com` | Configure OSS SDK/CLI to access OSS over the public network |
| OSS internal endpoint | `https://oss-ap-southeast-1-internal.aliyuncs.com` | ECS or compatible services in the same region access OSS over the internal network |
| OSS bucket domain | `https://<bucket>.oss-ap-southeast-1.aliyuncs.com` | Domain targeting a specific bucket, used in object access contexts |
| RDS connection | Connection address shown on the RDS instance page | Application connects to the database per network type, port, and instance config |
| Accessing app on ECS | Private IP, public IP, EIP, or load balancer domain | Clients access the **deployed application**, not ECS OpenAPI |

Addresses in the table are **real examples for region `ap-southeast-1`**. Each product maintains its own endpoint list; do not extrapolate mechanically from ECS endpoints to RDS, ACK, Function Compute, or EventBridge. Consult the *Endpoints* table in the API documentation or OpenAPI Explorer for the **exact service, region, and network type**.

### 3.2 Two Connection Flows to Distinguish

```mermaid
flowchart LR
    A[Deployment Pipeline / SDK] -->|HTTPS + RAM credentials| B[ECS OpenAPI endpoint]
    B -->|InstanceId| C[Manage ECS instance]
    D[App running on ECS] -->|HTTPS + OSS permissions| E[OSS internal endpoint]
    E -->|Bucket + Object key| F[Read or write object]
```

The first flow is the **control plane**: APIs that modify or read infrastructure configuration. The second flow is the **data plane**: applications accessing the data they need. Although both run over HTTPS, each flow has distinct endpoints, requests, RAM permissions, and error handling.

### 3.3 Choosing Public vs. Internal/VPC Endpoints

- **From a dev machine or CI outside Alibaba Cloud:** typically use the public endpoint published by the service, over HTTPS with proper authentication.
- **From ECS or workloads inside a same-region VPC:** prefer the internal/VPC endpoint when supported by the service; verify network reachability and DNS. This can reduce latency and data transfer costs compared to public paths, depending on product and traffic type.
- **Cross-region:** do not assume private endpoints are reachable across regions, even when VPCs are interconnected. Check support and design explicitly for cross-region needs.
- **For Internet users:** never put internal endpoints or private IPs into public client configs. Consider serving applications through load balancers, appropriate domains, or signed URLs for objects per security requirements.

**Important OSS case to remember:** when configuring the `endpoint` parameter for the OSS SDK, typically pass the **service-level** domain `oss-ap-southeast-1.aliyuncs.com` (or its `-internal` variant), while passing the **bucket name** as a separate parameter. Do not prepend `<bucket>.` inside `endpoint` if the SDK expects a service-level endpoint; mixing the two values can cause routing or signature errors.

*Illustrative* configuration example (key names defined by the application, not a universal Alibaba Cloud SDK schema):

```yaml
cloud:
  alibaba:
    region-id: ap-southeast-1
    ecs-api-endpoint: https://ecs.ap-southeast-1.aliyuncs.com
    oss:
      bucket: acme-prod-orders-files-apse1-7f2c
      endpoint: https://oss-ap-southeast-1-internal.aliyuncs.com
```

This configuration snippet only suits an application with internal network connectivity to OSS Singapore. If running from a laptop outside Alibaba Cloud, replace it with the public OSS endpoint. Credentials should come from a secure authorization mechanism (such as a RAM role with STS when appropriate); never embed AccessKeys in config files or source code.

## 4. Naming Conventions: Readable by Humans, Operable by Machines

Alibaba Cloud has many products with varying naming limits. Therefore, an **internal convention** needs two layers: a recognizable naming pattern and a per-resource-type validation rule set.

A concise pattern for freely named resources is:

```text
<org>-<env>-<app>-<component>-<region-short>-<sequence>
```

| Part | Meaning | Example Value |
| --- | --- | --- |
| `org` | Organization or owning unit code | `acme` |
| `env` | Deployment environment | `dev`, `stg`, `prod` |
| `app` | Product or project | `orders` |
| `component` | Resource role | `vpc`, `vsw`, `api`, `db`, `files` |
| `region-short` | Short code defined by the team with explicit mapping | `apse1` ↔ `ap-southeast-1` |
| `sequence` | Distinguishes multiple objects with the same role | `01`, `02` |

Consistent application examples:

| Object | Suggested Name | Note |
| --- | --- | --- |
| VPC | `acme-prod-orders-vpc-apse1-01` | Application network boundary |
| vSwitch | `acme-prod-orders-vsw-apse1a-01` | `apse1a` is an internal code indicating the chosen zone |
| Security Group | `acme-prod-orders-sg-apse1-01` | Display name only; does not replace `SecurityGroupId` |
| API ECS | `acme-prod-orders-api-apse1-01` | Use `InstanceId` in automation |
| OSS bucket | `acme-prod-orders-files-apse1-7f2c` | Suffix helps reduce collision probability; still must check global availability |
| RDS display name | `acme-prod-orders-db-apse1-01` | Check actual name attribute constraints before applying |

If your organization deploys across multiple zones, include the zone code in zone-bound resource names; otherwise, the region code suffices. Do not pick a convention so long that names get truncated and lose important distinguishing parts.

### 4.1 Mandatory Rules for OSS Buckets

For **standard OSS buckets**, names:

1. Must be **globally unique across all of OSS**, even across accounts and regions.
2. Must be **3–63 characters** long.
3. May contain only lowercase letters `a-z`, digits `0-9`, and hyphens `-`.
4. Must start and end with a lowercase letter or digit.
5. Cannot be renamed after creation.

| Name | Result | Reason |
| --- | --- | --- |
| `acme-prod-orders-files-apse1-7f2c` | Syntactically valid | Still must verify whether the name is already taken |
| `Acme-Orders` | Invalid | Contains uppercase letters |
| `acme_orders` | Invalid | Contains underscore `_` |
| `acme-orders-` | Invalid | Ends with `-` |

**Do not apply the 3–63 character OSS bucket rules to all services.** Names for ECS, VPCs, databases, RAM roles, object keys, and resource groups have their own rules; some accept characters that OSS buckets forbid. A shared convention should favor lowercase letters, digits, and `-` for reusability, yet each resource must still be checked against the API creating it.

### 4.2 Tags and Resource Groups Complement Names

Do not cram all operational metadata into a single name string. For resources that support tags, use a consistent key set, for example:

```yaml
environment: prod
project: orders
owner_team: platform
cost_center: commerce
managed_by: terraform
data_classification: internal
```

- Names make logs and console views quick to read; **tags** enable filtering, grouping, owner lookup, and cost allocation.
- **Resource groups** help organize supported resources for administrative management; this mechanism is distinct from tags, names, and RAM policies.
- Tag keys/values are case-sensitive. Standardize on a single format such as `environment=prod`, avoiding simultaneous `Env=PROD`, `env=production`, and `environment=prod` without a normalization policy.
- Never put passwords, AccessKeys, tokens, personal data, or sensitive info into names and tags; some administrative views and billing reports display tags as plaintext.
- Tagging support, quotas, and tag policies can vary by service. Verify a resource supports tags before relying on them for automation or compliance checks.

## 5. Hands-On: Passing the Right IDs with Terraform

The example below creates a VPC and vSwitch in Singapore. The vSwitch's `vpc_id` value comes directly from the **ID returned by Alibaba Cloud after creating the VPC**, rather than filling in the human-readable name. The account running Terraform must have appropriate permissions and secure provider authentication configured.

```hcl
terraform {
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
    }
  }
}

provider "alicloud" {
  region = "ap-southeast-1"
}

data "alicloud_zones" "available" {
  available_resource_creation = "VSwitch"
}

resource "alicloud_vpc" "orders" {
  vpc_name   = "acme-prod-orders-vpc-apse1-01"
  cidr_block = "10.40.0.0/16"

  tags = {
    environment = "prod"
    project     = "orders"
    managed_by  = "terraform"
  }
}

resource "alicloud_vswitch" "orders" {
  vswitch_name = "acme-prod-orders-vsw-apse1-01"
  cidr_block   = "10.40.1.0/24"
  vpc_id       = alicloud_vpc.orders.id
  zone_id      = data.alicloud_zones.available.zones[0].id
}

output "vpc_id" {
  value = alicloud_vpc.orders.id
}

output "vswitch_id" {
  value = alicloud_vswitch.orders.id
}
```

In an environment with Terraform installed and access permissions configured, learners can run `terraform init` and then `terraform plan` to inspect the plan before deploying. Only run `terraform apply` in an authorized lab account, because this operation creates live infrastructure. The zone is selected from the available list; in production, select zones based on architecture and service support rather than defaulting to the first item.

Notice the three independent values:

- `vpc_name`: a name we choose for human recognition.
- `alicloud_vpc.orders.id`: a system-assigned ID used to establish dependency references.
- `region` on the provider and `zone_id` on the vSwitch: resource placement location.

When passing Terraform-created resources to another application, pass IDs through outputs and a managed configuration system—never hard-copy an ID from dev into prod. Terraform state may contain sensitive data; protect state read/write permissions and avoid leaking state or credentials via logs.

## 6. Recording Resources for Operations, Monitoring, and Cost Control

A minimal inventory record may contain:

```json
{
  "cloud": "alibaba",
  "accountAlias": "commerce-prod",
  "service": "ecs",
  "resourceType": "instance",
  "regionId": "ap-southeast-1",
  "zoneId": "<actual-zone-id>",
  "resourceId": "<actual-InstanceId>",
  "resourceName": "acme-prod-orders-api-apse1-01",
  "tags": {
    "environment": "prod",
    "project": "orders",
    "cost_center": "commerce"
  }
}
```

This is a **recommended internal data schema**, not a JSON structure returned by all Alibaba Cloud APIs. It links deployment logs, operational alerts, costs, and owners within a single lookup system. When investigating incidents, also record error codes and the API `RequestId`; never log passwords or secrets.

You can use **Resource Center** to inspect resource IDs, names, types, regions, tags, and configuration details of supported resources. For multi-account governance, never assume resource names are unique: include account and region context in inventory tools, CMDB tables, or dashboards.

## 7. Common Errors and How to Verify

| Symptom | Possibilities to Check | Resolution |
| --- | --- | --- |
| API reports ECS/VPC not found | Wrong `RegionId`, wrong account, wrong resource ID, or resource was replaced | Verify account and region in console/Resource Center, fetch existing ID, check API operation |
| Cannot access OSS from laptop | Internal endpoint is configured | Use the region-appropriate public endpoint and verify access policies |
| OSS returns `NoSuchBucket` or redirect/connection errors | Wrong bucket name, bucket in another region, or wrong endpoint | Cross-check bucket name and bucket region, select matching endpoint |
| OSS signature error or invalid request | Prepended bucket name into SDK `endpoint` field, wrong signing region, or invalid credentials | Separate `endpoint` and `bucket`, verify region, signature version, and SDK config |
| API `AccessDenied` / HTTP 403 | Principal lacks permissions, policy or network policy restriction | Inspect RAM role/user, action, resource ARN, policy, and specific error code; avoid granting broad permissions just to test |
| OSS bucket creation rejected | Invalid name syntax or already exists globally | Validate regex against bucket rules, choose an available unique name |
| Dashboards mix dev and prod | Names/tags missing environment or inconsistent tag formats | Standardize `environment`, map account, region, ID, and reconcile inventory |

**Recommended diagnostic sequence:** identify **who is calling** (account/RAM principal) → **which service** → **which region** → **which endpoint** → **which ID, bucket, and object key** → **which permissions and network paths**. Check `RequestId` and the official error code in the response before concluding the root cause.

## 8. Applied Exercise

**Scenario:** A team deploys an `orders` system in `ap-southeast-1` with ECS running APIs, VPC, vSwitch, and OSS storing documents. The team needs to operate both `dev` and `prod`, track costs by project, and restrict backend workload data access over the public network.

1. Propose names for the `prod` VPC, vSwitch, ECS, and OSS bucket. Clearly indicate which are administrator-chosen names and which are IDs obtained from system responses. Verify bucket name uniqueness before creating it.
2. Suppose the backend runs on ECS in Singapore: which OSS endpoint should it choose? If a tool runs from a personal laptop outside Alibaba Cloud, which endpoint should it choose? State why.
3. In the Terraform snippet, explain why `vpc_id = alicloud_vpc.orders.id` is safer than passing `vpc_name` or manually copying an ID string.
4. Create a minimal tag set consisting of `environment`, `project`, `owner_team`, `cost_center`, and `managed_by`; list valid values so all environments stay consistent.
5. You see `ResourceNotFound` in logs while seeing an ECS with the same name in the console. List the verification sequence for account, region, ID, and creation/deletion timestamps before changing code.

**Completion criteria:** learners can explain the purpose of each field, do not treat endpoints as IDs, do not use display names as unique keys, select the right network endpoints, and define a consistently applicable naming + tagging convention.

## Official Reference Documentation

- [ECS API Endpoints](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-endpoint) — look up public/VPC endpoints by region.
- [OpenAPI Endpoints](https://www.alibabacloud.com/help/en/openapi/endpoints) — distinguish central, regional, public, and VPC endpoints.
- [OSS Regions and endpoints](https://www.alibabacloud.com/help/en/oss/user-guide/regions-and-endpoints) and [Access OSS via endpoints and bucket domains](https://www.alibabacloud.com/help/en/oss/user-guide/access-oss-via-bucket-domain-name) — choosing endpoints and bucket domains.
- [OSS Bucket naming conventions](https://www.alibabacloud.com/help/en/oss/user-guide/bucket-naming-conventions) — bucket naming constraints.
- [RAM Policy elements](https://www.alibabacloud.com/help/en/ram/policy-elements) — ARN structure and component meanings.
- [Resource Center: View resource details](https://www.alibabacloud.com/help/en/resource-management/resource-center/user-guide/view-the-details-of-a-resource) — looking up resource ID, name, type, region, and tags.
- [Best practices for tag design](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/best-practices-for-tag-design) — standardizing tags for search and cost allocation.
- [VPCs and vSwitches](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch) — Terraform example using VPC ID when creating a vSwitch.
