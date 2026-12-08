# RAM policy structure: Action, Resource, Effect, and Condition

## 1. What are policies used to decide?

In the **CLOUD_PROVIDERS_ALIBABA** module, learners will deploy applications on Alibaba Cloud with VPC, ECS, OSS, databases, containers, serverless, and event services. A foundational cross-cutting requirement is that each person or application should perform only the operations they need. **Resource Access Management (RAM)** provides identity and access management mechanisms to serve this requirement.

This lesson sits in the **RAM Identity and Access Management** chapter, focusing on **policy structure**: how a statement granting or denying permissions describes *what action*, *on which resource*, *with what effect*, and *under what conditions*.

After this lesson, learners can:

- Read and write the JSON document of a RAM policy with the fields **Version**, **Statement**, **Action**, **Resource**, **Effect**, and **Condition**.
- Distinguish between a policy **allowing** an action and a principal actually **being able** to perform that action.
- Choose the right action and resource scope, avoiding over-broad permissions or believing permissions are restricted when they are not.
- Explain why a request is allowed, explicitly denied, or denied due to lacking matching permissions.
- Use conditions appropriate to the request context and recognize the limitations of policies containing only conditional allows.
- Validate policies with simulated scenarios before attaching them to a RAM user or RAM role.

**Scope:** This lesson focuses on RAM permission policies. Creating RAM users, configuring role trust policies, enterprise identity federation, handling AccessKeys, and service-layer policies are mentioned as needed to understand the control flow. Exact syntax for actions, resources, and conditions must be verified against the authorization documentation of **each service and API** at the time of application.

## 2. Placing policies correctly in the access model

A **RAM user** is an identity managed by the organization within an Alibaba Cloud account. A **RAM role** is a role that authorized principals can assume to use the permissions attached to the role. A **permission policy** describes the operations that are allowed or denied; a policy document does not become an identity on its own and does not create an access session by itself.

For example, an image-processing application needs to download input images from OSS and write processed images to an output prefix. The application needs an appropriate identity/role, the policy attached to the right target, still-valid credentials, and all other system access conditions satisfied. Writing valid JSON alone is not enough for the application to access resources.

~~~mermaid
flowchart TD
    A["User / application"] --> B["RAM identity or role session"]
    B --> C["Send request to Alibaba Cloud API"]
    C --> D["Evaluate policies and related controls"]
    D --> E{"Is request authorized?"}
    E -->|Yes| F["Service continues checks and processing"]
    E -->|No| G["Access denied"]
    F --> H["Execute operation if service conditions are met"]
~~~

**Key vocabulary:**

| Concept | Meaning | Example |
| --- | --- | --- |
| Principal | The identity or session requesting access | RAM user, assumed RAM role session |
| Action | The requested API operation | Reading an OSS object |
| Resource | The target object operated upon | An object in an OSS bucket |
| Request context | Attributes of the request evaluated against conditions | Source IP address |
| Permission policy | A set of statements granting/denying permissions | Rule to read only one OSS prefix |
| Policy attachment | Linking a policy to a supported target | Attaching a custom policy to a RAM role |

A policy defined by an administrator is typically called a **custom policy**. Alibaba Cloud also has provider-managed **system policies**. This lesson prioritizes custom policies to show the impact of each field clearly. When evaluating effective permissions, all policies and control mechanisms applying to the request must be considered.

## 3. JSON skeleton of a RAM permission policy

The example below allows reading objects whose key names start with **public/** in the OSS bucket **learning-materials**. This is an instructional example; the bucket and access permissions must exist and match your environment in real usage.

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:learning-materials/public/*"
      ]
    }
  ]
}
~~~

Main parts:

| Field | Type and role | Required in basic example? |
| --- | --- | --- |
| **Version** | String identifying the policy language version, typically **"1"** in current RAM docs | Yes |
| **Statement** | List of permission statements; each evaluated by action, resource, and condition | Yes |
| **Effect** | **"Allow"** or **"Deny"** for the statement | Yes in every statement |
| **Action** | API/action name(s); usually a string or list of strings | Yes in basic statements |
| **Resource** | Resource identifier(s); can be a string or list of strings | Yes in basic statements |
| **Condition** | Additional conditions based on request attributes | Optional |

**Version** is the policy syntax version, not the deployed version of a resource and not the revision count of policy edits. **Statement** can contain one or more statements. A statement lacking **Condition** is not restricted by conditions within that statement itself; effective permissions may still be restricted by other policies or rules.

Policy documents are **JSON**: field names and values like **"Allow"** must be spelled accurately; slash comments, trailing commas, or unsubstituted template variables must not be submitted to the system. A well-formatted template can still have no effect if the action name or resource format is not supported by the service.

## 4. Action — what operation does the request want to perform?

**Action** describes the operation the request needs authorized, typically in the form:

~~~text
<service-name>:<action-name>
~~~

Examples with OSS:

| Action | General meaning | Considerations |
| --- | --- | --- |
| **oss:GetObject** | Retrieve object content | Reading objects does not automatically allow listing buckets |
| **oss:PutObject** | Write an object | Can create or overwrite keys within the granted scope, subject to service conditions |
| **oss:DeleteObject** | Delete an object | Destructive data impact; requires tight restriction |
| **oss:ListObjects** | List objects in a bucket | Resource scope for listing may differ from that of object operations |

The applicable scope of an action must be looked up in the service's **RAM authorization** documentation. SDK operation names, management console labels, and the action requiring authorization cannot always be guessed by manually concatenating names.

A single statement can contain multiple actions needing permission on the same set of resources:

~~~json
{
  "Effect": "Allow",
  "Action": [
    "oss:GetObject",
    "oss:PutObject"
  ],
  "Resource": [
    "acs:oss:*:*:learning-materials/uploads/*"
  ]
}
~~~

The statement above does not grant object deletion permission because **oss:DeleteObject** is absent. However, **PutObject** can overwrite existing objects; therefore "cannot delete" does not mean "cannot alter data."

### 4.1. Wildcards in Action

Examples:

- **"oss:GetObject"**: only one specific action.
- **"oss:*"**: broad scope, representing actions in the OSS namespace matching the system's matching rules.
- **"*"**: the broadest action expression, which may cover unintended services/actions if other conditions also allow them.

Wildcards are convenient for testing but dangerous if attached to production identities. Start from the list of operations the workflow truly needs and expand only when there is evidence of missing permissions. Do not treat wildcards in **Action** as "safe" merely because **Resource** looks narrow: some APIs do not support resource-level restrictions at the expected granularity.

### 4.2. Actions are technical permissions, not business roles

A RAM policy does not directly understand requirements like "employees can only view this month's reports" or "the app can only write approved data." Those requirements must be translated into APIs, resources, supported conditions, and supplementary controls in the application/workflow.

**Example:** The requirement "the service only reads input images" corresponds to **GetObject** on the input prefix. If the application also needs to discover the list of images, listing is a **separate** permission and must be evaluated according to the resource/condition model supported by OSS.

## 5. Resource — which objects is the action permitted on?

**Resource** narrows the scope of resources to which a statement applies. In RAM, many resources use **Alibaba Cloud Resource Name (ACS)** identifiers with the general structure:

~~~text
acs:<service>:<region>:<account>:<resource>
~~~

The specific structure of the **resource** portion depends on the service. Do not guess ACS paths from Console URLs or resource display names. Some APIs support authorization down to buckets/objects, instances, or specific levels; some operations only support **Resource: "*"**.

OSS examples:

~~~text
acs:oss:*:*:learning-materials
acs:oss:*:*:learning-materials/public/*
acs:oss:*:*:learning-materials/uploads/*
~~~

Interpretation:

- The identifier ending in **learning-materials** represents the bucket resource under OSS rules.
- The identifier ending in **public/** followed by **\*** represents objects whose keys start with **public/**.
- The identifier ending in **uploads/** followed by **\*** represents objects within the **uploads/** key scope.

OSS is object storage. "Folders" in the Console primarily reflect **object key prefixes**; do not assume they are folder objects with separate permissions like in a traditional filesystem.

### 5.1. Action and Resource must be compatible

A common mistake is granting the right action but using the wrong resource type. For instance, retrieving an object usually requires referencing an **object ARN**, whereas listing objects usually applies at the **bucket ARN**.

Example of two separate statements reflecting two resource levels:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:ListObjects"
      ],
      "Resource": [
        "acs:oss:*:*:learning-materials"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:learning-materials/public/*"
      ]
    }
  ]
}
~~~

**Limitation of the example:** The bucket-level **ListObjects** statement may allow listing keys outside the **public/** prefix, depending on the specific action and conditions supported by the service. The **GetObject** statement only grants reading object contents in the stated prefix. Do not assume the **GetObject** restriction automatically narrows **ListObjects** results. If the business requirement is to only see object names under one prefix, research the permissions and **Condition** for the listing API or choose a separate-bucket design.

### 5.2. What does using an asterisk mean?

These pairs differ enormously:

| Action | Resource | Preliminary interpretation |
| --- | --- | --- |
| `oss:GetObject` | `acs:oss:*:*:learning-materials/public/*` | Read objects in one specific prefix |
| `oss:GetObject` | `acs:oss:*:*:learning-materials/*` | Read objects across the entire bucket |
| `oss:GetObject` | `*` | May read objects across a much broader scope if other controls permit |
| `oss:*` | `*` | Grants very broad OSS permissions; unsuitable for default use in production |

The **\*** characters in the region/account segments of the example are wildcards under the corresponding ACS syntax, not proof that every resource type supports every wildcard pattern. Check the authorization documentation for the action and actual account scope.

### 5.3. Not all operations have granular resources

Operations like **Describe**, **List**, metadata discovery, or global management of certain services may require **"Resource": "*"** because the API does not yet support resource-level authorization. In such cases, reduce scope via **Action**, supported **Condition** keys, account separation, role design, and other controls.

Do not "fix" an AccessDenied error by changing both **Action** and **Resource** to **"*"** and leaving that configuration in place. First find the action actually being denied, check its resource support documentation, and verify compatibility.

## 6. Effect — Allow, Deny, and implicit deny

**Effect** has two core values:

- **"Allow"**: the statement can grant permission for a request matching **Action**, **Resource**, and **Condition**.
- **"Deny"**: the statement can explicitly reject a request matching **Action**, **Resource**, and **Condition**.

Basic reasoning for a request in the authorization system:

1. If a **Deny** statement applies, the request is explicitly denied.
2. If no Deny applies and at least one matching **Allow** statement exists, the request can be authorized at the policy layer under evaluation.
3. If no matching Allow exists, the request is **implicitly denied** (*implicit deny*).

This is the core reasoning model; effective permissions are also influenced by other policies, identity type, role trust relationships, resource policies, security measures, and service-specific rules. **An Allow in one statement is not a promise that the API will always succeed.**

~~~mermaid
flowchart TD
    R["Request: principal + action + resource + context"] --> D{"Does a Deny apply?"}
    D -->|Yes| X["Explicit deny"]
    D -->|No| A{"Is there a matching Allow?"}
    A -->|No| I["Implicit deny"]
    A -->|Yes| C["Continue authorization checks and service conditions"]
    C --> S["Succeed if all required checks pass"]
~~~

### 6.1. Example of high-priority Deny

The policy below allows reading, writing, and deleting objects in **uploads/**, while denying deletion of objects in **uploads/locked/**:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject",
        "oss:PutObject",
        "oss:DeleteObject"
      ],
      "Resource": [
        "acs:oss:*:*:learning-materials/uploads/*"
      ]
    },
    {
      "Effect": "Deny",
      "Action": [
        "oss:DeleteObject"
      ],
      "Resource": [
        "acs:oss:*:*:learning-materials/uploads/locked/*"
      ]
    }
  ]
}
~~~

| Request | Matching statements | Result in the policy model above |
| --- | --- | --- |
| Get object **uploads/a.jpg** | Allow GetObject | Permitted at policy layer |
| Delete object **uploads/a.jpg** | Allow DeleteObject | Permitted at policy layer |
| Delete object **uploads/locked/a.jpg** | Both Allow and Deny | **Explicitly denied** |
| Write object **uploads/locked/a.jpg** | Allow PutObject, no corresponding Deny | Can be permitted to write/overwrite |
| Delete object **archive/a.jpg** | No matching Allow | **Implicitly denied** |

Lesson from the fourth row: **blocking deletion does not prevent data modification**. To protect content in the **locked/** area, you must also design restrictions on **PutObject** and other operations capable of altering data. Features such as OSS versioning or retention, if used, can serve as additional defense but must be configured separately.

### 6.2. Why Deny policies must be managed carefully

An overly broad Deny can lock out even administrators from necessary tasks, even when Allow exists in another policy. Before deploying a Deny on critical accounts, fully understand affected actions/resources, recovery scenarios, and how to test without causing a lockout.

Deny is well suited to express explicit guardrails; do not reflexively add Deny for every unused action, because **not granting Allow** already results in implicit deny in the standard model.

## 7. Condition — when are permissions in effect?

**Condition** describes criteria the request context must satisfy for a statement to apply. A condition typically has three components:

1. **Condition operator**, for example **IpAddress** for checking IP address ranges.
2. **Condition key**, for example **acs:SourceIp**, providing an attribute of the request.
3. **Expected value**, for example an IP range controlled by the organization.

Example granting object reads in prefix **team/** only when the request originates from an illustrative IP range:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:learning-materials/team/*"
      ],
      "Condition": {
        "IpAddress": {
          "acs:SourceIp": [
            "203.0.113.0/24"
          ]
        }
      }
    }
  ]
}
~~~

**203.0.113.0/24** is a documentation-reserved address range; replace it with the actual confirmed source range if applied. In environments with NAT, VPN, or proxies, the IP address seen by Alibaba Cloud may be the public egress address, differing from the local IP of the user's machine.

Example illustrating how to read all four components together:

> **Effect = Allow** operation **Action = oss:GetObject** on **Resource = objects under team/**, but only when **Condition = source IP lies within the specified range**.

### 7.1. Condition is a filter on a single statement

If a request does not satisfy the Condition in an **Allow** statement, that statement simply **does not grant permission**. This is very different from an activated **Deny** statement.

Suppose the same RAM user also has another policy allowing **oss:GetObject** across the entire bucket without an IP condition. Then the **Allow + Condition** policy in the example **does not establish a global IP restriction**. Permission can still come from the remaining Allow. If the goal is to constrain all access paths, evaluate the overall set of Allows, appropriate Deny mechanisms, and accompanying controls.

### 7.2. Condition keys depend on data and supportability

Not every service/API provides the same set of condition keys or applies them identically. A condition key absent from the context can cause matching outcomes different from expectations, depending on the operator and evaluation rules. Therefore:

- Choose condition keys from **RAM** documentation or the official **authorization** documentation for the specific action.
- Check value types: strings, numbers, booleans, timestamps, IPs, and lists cannot be substituted arbitrarily.
- Confirm how the system handles **multiple values**, **multiple condition keys**, missing keys in a request, and negation operators before deploying.
- Test **true**, **false**, and **missing-data** condition cases when appropriate.
- Confirm the data source reflects what you intend to control: public IP, tags, time, MFA info, or other attributes only when supported by the service.

Do not invent condition key names or assume prefix, tag, or MFA conditions are supported for every action.

### 7.3. Comparing control approaches for the same goal

The goal "allow only on-duty staff to download reports" may require multiple layers:

| Requirement | Appropriate tool | Limitations to recognize |
| --- | --- | --- |
| Read only | **Action: oss:GetObject** | Does not restrict paths or time by itself |
| Read only report objects | **Resource** by bucket and prefix | Does not restrict listing info by itself |
| Read only from corporate network | **Condition** using appropriate IP key | Can be bypassed by another Allow if not designed holistically |
| Only on-duty staff access | RAM user/role, groups, grant and revoke workflow | Policies do not automatically know shift schedules without supporting context |
| Prevent public data exposure | OSS bucket policy/ACL, block public access, and related settings | Must be checked alongside RAM policies |

**Condition** helps express context-based requirements, but cannot replace comprehensive identity governance, authentication, and data lifecycle management.

## 8. How the system matches a request against a policy

To read or debug policies, describe a request as a four-tuple:

~~~text
Request = (principal, action, resource, context)
~~~

Example:

~~~text
principal: RAM role used by the image-processing worker
action:    oss:GetObject
resource:  acs:oss:*:*:learning-materials/team/img-001.png
context:   acs:SourceIp = 203.0.113.42
~~~

When analyzing the example in section 7, walk through step by step:

1. **Principal:** confirm the application is using the right RAM role or authorized session, and the policy is attached in the right place.
2. **Action:** match the API action against **oss:GetObject**.
3. **Resource:** object **team/img-001.png** matches the **team/** prefix of the granted ARN.
4. **Condition:** address **203.0.113.42** falls within the example's **203.0.113.0/24** range.
5. **Effect:** the matching statement allows the request within the scope of that policy.
6. **Remaining checks:** check other applicable policies/restrictions, authentication, object existence, and service operating conditions.

If **action** changes to **oss:DeleteObject**, the statement no longer matches. If **resource** changes to **archive/img-001.png**, the statement also no longer matches. If action and resource remain the same but the source IP moves outside the range, the condition does not match.

### 8.1. Decision table for the IP-based example

Assuming only the policy in section 7 produces Allow and no other controls alter the outcome:

| Action | Object key | Source IP | Conclusion |
| --- | --- | --- | --- |
| oss:GetObject | team/img-001.png | 203.0.113.42 | Matching Allow |
| oss:GetObject | team/img-001.png | 198.51.100.42 | No matching Allow |
| oss:PutObject | team/img-001.png | 203.0.113.42 | No matching Allow |
| oss:GetObject | private/img-001.png | 203.0.113.42 | No matching Allow |

The IPs **198.51.100.0/24** and **203.0.113.0/24** here are merely illustrative documentation IPs. The table is for learning policy evaluation, not proof that a real API call succeeded or was denied.

### 8.2. Three outcomes to keep distinct

- **Matching Allow:** Can proceed to other authorization/condition checks.
- **No matching Allow:** Lacks permission at the policy layer under inspection; typically leads to AccessDenied.
- **Matching Deny:** Explicitly denied; another ordinary Allow cannot override Deny.

Additionally, an API can fail because the object does not exist, wrong region, invalid endpoint, expired credentials, bucket policy, or other service configurations. Do not attribute every API failure to a RAM policy syntax error.

## 9. Designing policies by the principle of least privilege

Suppose a system on Alibaba Cloud has the following flow:

~~~mermaid
flowchart LR
    U["User uploads image"] --> O1["OSS: incoming/"]
    O1 --> W["Image-processing worker"]
    W --> O2["OSS: processed/"]
    W --> L["Monitoring/log service"]
~~~

The worker needs to **read input images** and **write output images** in the same bucket **image-workflow**. It has no need to delete images, modify bucket policies, or administer ECS.

An illustrative custom RAM permission policy:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:image-workflow/incoming/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "oss:PutObject"
      ],
      "Resource": [
        "acs:oss:*:*:image-workflow/processed/*"
      ]
    }
  ]
}
~~~

**Granted permissions:** read objects under prefix **incoming/**, write objects under prefix **processed/**. Permissions **not** granted in this policy: delete objects, read objects in prefixes outside **incoming/**, modify the bucket, or call ECS/VPC APIs.

**Limitations to evaluate separately:**

- If the worker needs to browse a list of objects, this policy lacks a listing action. You can design an event-driven flow so the worker receives the exact object key and avoids needing to list, or grant listing permissions through a supported mechanism.
- If the worker must decrypt objects using a key management service, additional permissions for that service may be needed.
- If the SDK uses supplementary APIs, analyze the actions actually called rather than broadening blindly.
- Attach the policy to a **RAM role** assumed by the workload via a supported mechanism; manage short-lived credentials and restrict access appropriately.
- The worker should not need passwords or long-term AccessKeys of the Alibaba Cloud account owner.

### 9.1. Translating business requirements into a permission table

| Component | Need | Planned Action | Planned Resource |
| --- | --- | --- | --- |
| Worker | Read new images | oss:GetObject | image-workflow/incoming/* |
| Worker | Save processed images | oss:PutObject | image-workflow/processed/* |
| Worker | Delete input images | No need | Do not grant |
| Worker | Delete or modify bucket | No need | Do not grant |
| Worker | List all buckets in account | No need | Do not grant |

This table is a **permission contract** for developers and operators to cross-check. If requirements change, first update the requirements and technical evidence, then modify the policy.

### 9.2. Separating policies by responsibility

If one workload both processes objects and manages OSS access permissions, policies become hard to govern. Separate roles:

- **Runtime role:** only data read/write permissions needed by the application.
- **Deployment role:** permissions to deploy resources within the pipeline's scope.
- **Security/operations role:** permissions to view configurations, inspect logs, or handle incidents per responsibilities.

Role separation must go hand in hand with assume role workflows, session limits, MFA where applicable, and integration testing. Do not automatically assume that simply because a role is named **readonly**, it has no write permissions; the actual attached policy content determines it.

## 10. Process for creating and testing a custom policy

When practicing on an authorized account, follow this sequence. RAM Console UI and button names may change over time; consult current product guides.

### Step 1 — Identify resources and operations

Describe the input as a business statement, e.g., "worker needs to read objects from incoming/ and write objects to processed/." List relevant buckets, prefixes, regions, account owner, services, and endpoints. Separate operations **needed immediately** from operations **possibly needed later**.

### Step 2 — Consult authorization documentation

For each API, confirm:

- Exact RAM **Action** name.
- Resource type, ACS pattern, and resource-level authorization support.
- Supported condition keys and operators.
- Additional actions or dependent permissions if required by the API.
- Service-specific limitations and authentication formats.

This is the decisive step to avoid a policy template that looks plausible but does not execute as intended.

### Step 3 — Write the minimal JSON

Start with **Allow** using specific actions and narrow resources. Group actions into one statement when they genuinely share the same resource/condition scope; split statements when they differ. Add Condition or Deny only when the goal and compatibility are clearly established.

### Step 4 — Verify syntax and policy limits

Use a JSON editor or the RAM Console policy creation/validation feature to check formatting. Valid JSON parsing does not prove action names, ARNs, or conditions are right. When creating a policy in Console/API, distinguish the **policy name** from the **PolicyDocument** content.

### Step 5 — Attach to a test identity

Prefer dev/sandbox environments and dedicated, narrowly scoped RAM users/roles. Do not test with account owner access keys. Verify role trust/assumption if using a RAM role. Apply the same credential method the real application is expected to use.

### Step 6 — Test both allowed and disallowed cases

Example with the worker policy in section 9:

| Test case | Expectation |
| --- | --- |
| Read incoming/a.png | Permitted if other controls do not block |
| Write processed/a.png | Permitted if other controls do not block |
| Read processed/a.png | Not granted by this policy |
| Write incoming/a.png | Not granted by this policy |
| Delete incoming/a.png | Not granted by this policy |
| Call bucket admin operations | Not granted by this policy |

Note: when the test account has other policies, results may differ from expectations based on **one** individual policy. Before concluding a policy is right, verify all effective permissions and relevant logs/diagnostics.

### Step 7 — Deploy, monitor, and review

Document purpose, owner, consuming application, granted actions/resources, and review date. When workflows or personnel change, narrow or revoke unneeded permissions. Monitoring services, operation logs, and alerts can help detect unusual permission usage; logging scope must be configured per service and retention policy.

## 11. Policy reading mistakes that lead to wrong authorization

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using **oss:GetObject** and assuming **ListObjects** is included | UI/SDK cannot list objects | Identify needed list API and appropriate policy |
| Using bucket ARN for object-level actions | Resource mismatch, AccessDenied | Use object ARN following OSS format |
| Mixing actions with incompatible resources | Some actions are not granted properly | Split statements by resource type |
| Using **Resource: "*"** as a quick fix | Expands permissions beyond needed scope | Look up API authorization, use wildcard only if required |
| Thinking **Allow + Condition** blocks all access outside the condition | Other Allows may still grant access | Review all policies, design holistic restrictions |
| Blocking **DeleteObject** while still allowing **PutObject** everywhere | Object contents can still be altered | Model overwrites and all data-modifying operations |
| Reading only one policy of a user | Misses permissions from other policies, groups, roles, or service layers | Check effective permissions across the whole context |
| Using an unsupported condition key | Condition does not take effect as expected | Verify service authorization docs and test |
| Giving RAM role right permissions but wrong trust config | Workload cannot assume the role | Check trust policy and permission policy separately |
| Attaching broad policies to production to save time | Increases blast radius if credentials leak | Separate permissions by job, document, and review periodically |

Some permission errors do not raise immediate errors: for instance, allowing broader bucket listing than needed may still run "successfully," yet accidentally expose sensitive object names. Therefore test results must include **what must not happen**, not just cases that succeed.

## 12. Distinguishing permission policy and role trust policy

Both can use JSON structure and contain keywords **Statement**, **Effect**, and **Action**, yet they answer two different questions:

- **Permission policy:** Once a valid identity or session exists, which APIs can the principal call on which resources? This is the main policy type in this lesson.
- **Role trust policy:** Who is allowed to assume the role? This part may use constructs involving **Principal** and actions like **sts:AssumeRole**, per RAM role rules.

A role with a permission policy for **oss:GetObject** still cannot be used if the workload cannot assume the role. Conversely, successfully assuming a role does not mean the role has permission to access every bucket. Do not copy a permission policy template verbatim into a trust policy or vice versa; the two policy types serve different purposes and have distinct syntax fields.

## 13. Practice exercise: analyze and fix a policy

**Context:** The development team manages OSS bucket **training-reports**. The reporting application only needs to read objects under prefix **daily/** and must not delete or modify content. A team member proposes:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:*"
      ],
      "Resource": [
        "*"
      ]
    }
  ]
}
~~~

**Practice requirements:**

1. Point out why the policy above far exceeds business needs.
2. Write a policy restricting object reads to **training-reports/daily/**.
3. Explain whether the application can list objects with the policy just written.
4. Consider an additional scenario: allow reading only from one source IP range. Where should **Condition** be placed, and why must other policies be reviewed?
5. List positive and negative test cases to ensure the read-only requirement.

### Suggested solution

Least-privilege policy for the requirement "know exact object keys and only need to read":

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:training-reports/daily/*"
      ]
    }
  ]
}
~~~

Explanation:

- **Action** has only object-read permission; no write, delete, or administrative operations.
- **Resource** matches only object keys starting with **daily/** in the chosen bucket.
- **Effect = Allow** establishes the granted permission if the request matches.
- **Condition** is absent because the basic requirement has no contextual constraints yet.

This policy **does not implicitly grant object-listing permission**. If the application needs ListObjects, you must add the action with a bucket resource and check whether listing scope can be restricted as required. Another architectural option is passing object keys directly from an event stream instead of granting bucket-wide listing permissions.

When adding IP restrictions, a **Condition** in the form of **IpAddress/acs:SourceIp** can be added as in section 7. In that case the policy creates only a **conditional Allow**; it does not automatically revoke Allows that the RAM user/role receives elsewhere.

**Positive test case:** retrieve **daily/2026-11-29.json** using a valid test identity and credentials. **Negative test cases:** try reading **private/summary.json**, writing **daily/test.json**, deleting **daily/test.json**, and accessing from an IP that does not satisfy the Condition when using the conditional variant. Test only on test data or with approved permissions to avoid impacting production data.

## 14. From policies to Alibaba Cloud operations

A good policy directly connects system design with security and cost control:

- **VPC and ECS:** identify APIs that create/modify/delete networks and servers; avoid granting infrastructure admin permissions to runtime applications.
- **OSS and databases:** separate read, write, list, and administrative permissions; do not infer one service's permissions from another service's syntax.
- **Containers and serverless:** design permissions for workloads/roles so runtimes call only needed APIs, preferring temporary credentials when supported by the platform.
- **Event integration:** separate permissions to create/configure event flows from consumer data-processing permissions.
- **Monitoring and cost control:** limit who can view logs, create resources, or adjust billing settings; watch sensitive permissions and anomalous activity.

When reading any policy, follow the sequence: **Who is attached to the policy? Which Action? Which Resource? What Effect? What Condition? What are the other policies and control layers?** Only by answering all of these questions can you evaluate whether a RAM policy genuinely enforces least privilege for an Alibaba Cloud application.
