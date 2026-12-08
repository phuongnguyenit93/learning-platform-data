# System policies and custom policies in Alibaba Cloud RAM

> **Chapter:** RAM Identity and Access Management  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** While building and operating Java/Spring Boot applications on Alibaba Cloud, development teams need to grant permissions to humans, ECS servers, containers, serverless jobs, and CI/CD pipelines to use services such as OSS, RDS, and monitoring systems. This lesson focuses on how to choose, read, create, attach, and verify **system policies** and **custom policies** in Resource Access Management (RAM).

## 1. What should you be able to do after this lesson?

RAM (Resource Access Management) is Alibaba Cloud's identity and resource access management service. When an identity sends a request to a cloud API, the system must determine **what action** that identity is allowed to perform on **which resource**, under **what conditions**. A *permission policy* is a core part of that decision.

After completing this lesson, you can:

1. Distinguish **system policies** provided by Alibaba Cloud from **custom policies** defined by your organization.
2. Read a JSON policy structure consisting of `Version`, `Statement`, `Effect`, `Action`, `Resource`, and `Condition` when present.
3. Explain the principles of **default deny (no implicit permissions)** and **explicit Deny overrides Allow** in permission evaluation.
4. Design least-privilege permissions for two scenarios: staff who only view resources and a Spring Boot application that only reads objects in one prefix of an OSS bucket.
5. Distinguish a **permission policy**, a RAM role's **trust policy**, VPC/Security Group network configurations, and authorization mechanisms inside the application.
6. Verify results with real APIs, troubleshoot `AccessDenied` errors, and manage the permission lifecycle when deploying to ECS, containers, or serverless.

It is assumed that you already know basic Alibaba Cloud account, RAM user, RAM group, RAM role, and basic VPC, ECS, and OSS concepts. If not, read the definitions in section 2 alongside before practicing. API names, condition types, and resource-level authorization support depend on the service; check RAM and respective service documentation when applying to a real environment.

## 2. Where policies fit in the access model

A request from the Java SDK or Alibaba Cloud Console needs to answer four questions:

- **Who?** A RAM user, a RAM role session, or an identity supported by the service.
- **Doing what?** An API action, for example `oss:GetObject` or `oss:PutObject`.
- **On what?** A bucket, object, ECS instance, or resource with an appropriate identifier.
- **In what context?** Conditions supported by the service and RAM: access source, time, resource tags, etc.

```mermaid
flowchart TD
    Caller["User / Java Application"] --> Identity["Identify RAM identity"]
    Identity --> Policy["Effective policy set"]
    Policy --> Evaluate{"Action + resource + condition"}
    Evaluate -->|Allowed by RAM| Service["Alibaba Cloud Service"]
    Evaluate -->|Denied| Denied["AccessDenied / authorization error"]
    Service --> Other["Service-specific checks\n(bucket policy, data settings, etc.)"]
    Other --> Result["API Result"]
```

For example, an order-processing backend has a RAM role allowing `oss:GetObject` on the object `orders/2026/abc.pdf`. When calling OSS, the system evaluates the permissions of the principal and related policies. After the authorization step, the request can still fail if the object does not exist, the Region/endpoint is wrong, the network path fails, the signature is invalid, or additional rules apply at the service level.

**Distinction required:** A RAM policy governs permissions for **cloud APIs**. It does not replace business authorization inside `order-service`. Whether Customer A is allowed to view Customer B's invoice must be checked by the Java API. A RAM role with permission to read objects from OSS only allows the *application* to perform that operation; it does not automatically ensure *end users* are allowed to view individual invoices.

## 3. Two policy types: system and custom

| Criterion | System policy | Custom policy |
| --- | --- | --- |
| Who creates and maintains it? | Defined and managed by Alibaba Cloud | Created and managed by account/organization administrators |
| Can the content be modified? | System policy content cannot be modified | Content can be updated per workflow and versioning capabilities supported by RAM |
| Typical purpose | Quickly assign common permission sets for a service/function | Precisely define required actions, resources, and conditions |
| Scope | Often relatively broad; must read actual contents | Can be restricted by API, bucket, prefix, instance, or supported conditions |
| Risk when misused | Grants permissions beyond needs; permissions may change with provider updates | Miswritten policy can over-grant permissions or block valid operations |
| How to verify | Inspect system policy contents and test operations | Inspect JSON, validate syntax, analyze scope, and test operations |
| Common scenario | Operators need read access to operational data across many resources | A Spring Boot service only needs to read one prefix of an OSS bucket |

Both are **permission policies**. Both must be **attached** to an appropriate identity or applied via a mechanism supported by RAM; simply creating a policy does not mean permissions are in effect.

An account can manage RAM users, RAM groups, and RAM roles:

- **RAM user:** represents a long-term identity in the account; can receive policies directly or via groups.
- **RAM group:** a collection of RAM users; attaching policies to a group helps manage a set of people with the same responsibilities.
- **RAM role:** an identity **assumed** by a trusted principal to use permissions in a session; generally more suitable than long-term credentials for ECS/container workloads and cross-service integrations.

A **permission policy** describes *what the role can do*. A role's **trust policy** describes *who can assume that role* under applicable conditions. A role with a correct OSS policy but a wrong trust policy still cannot be used by the application; conversely, successfully assuming a role does not automatically grant permissions beyond the role's permission policies.

## 4. System policies: fast to use, but understand the scope

Alibaba Cloud provides pre-managed policies for common permission sets. Common example names:

- `AliyunOSSReadOnlyAccess`: a read-only permission set for OSS operations under its current definition.
- `AliyunOSSFullAccess`: a broad operational permission set for OSS.
- `AliyunECSReadOnlyAccess`: a permission set to read ECS information under its current definition.
- `AdministratorAccess`: very broad administrative permissions, to be considered only for administrative roles that genuinely require them.

This list provides **example policy names**. Before attaching one, open the policy details in the RAM Console and read the exact `Action`, `Resource`, and `Condition`. Do not infer scope solely from the suffix `ReadOnlyAccess` or `FullAccess`: "read-only" permissions can still expose sensitive configurations or data across many resources, while "full access" usually exceeds what a Java application needs.

### 4.1. When should a system policy be chosen?

System policies make sense for:

1. A new lab exercise needing to view resource lists, verify topology, or inspect service status.
2. Administrative/operational roles with broad responsibilities matching the policy scope.
3. An exploratory phase before designing a custom policy and testing the required APIs.

However, permissions should be narrowed when moving to production applications or CI/CD. For instance, `order-service` reading invoices in `oss://company-files-prod/invoices/` does not need permission to read every object in every bucket in the account.

### 4.2. The security cost of attaching broad policies

Suppose a RAM user runs a script to check OSS storage usage but is attached `AliyunOSSFullAccess`. If the user's credentials are leaked, an attacker could operate on far more buckets than the original task required. Risk arises from **unnecessary permissions**, regardless of whether the script uses all of them.

Evaluate both **resource scope** and **action severity**: `List`, `Get`, `Put`, `Delete`, `ModifyPolicy`, or `ManageCredentials` carry different levels of impact. Even "read-only" requires evaluating what data can be read.

### 4.3. Can a system policy be copied and edited?

Do not edit system policies directly. If you want adjustments, **create a custom policy** containing only the required statements, using the system policy as a reference to understand action groups, then reduce permissions. Be careful to avoid copying an overly broad list of actions and simply renaming it: that does not achieve the principle of least privilege.

## 5. Reading the JSON structure of a custom policy

A custom policy can be represented in JSON. Illustrative structure:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:company-files-dev/invoices/*"
      ]
    }
  ]
}
```

Meaning of the example policy: allows the identity attached to this policy to **read objects** under the `invoices/` prefix of bucket `company-files-dev` when requests match the action and resource.

| Field | Meaning | Authoring notes |
| --- | --- | --- |
| `Version` | **Policy language** version | `"1"` is the value commonly used in RAM examples; do not confuse with the revision number of a custom policy |
| `Statement` | List of rules | A policy can have multiple statements |
| `Effect` | `Allow` or `Deny` | Explicit `Deny` overrides `Allow` when matched |
| `Action` | Controlled API/action names | Use actions listed in the service's official authorization reference |
| `Resource` | Target resources to which actions apply | Use the resource identifier format (`acs:...`) and restrict as tightly as the action supports |
| `Condition` | Optional conditions | Use only keys/operators actually supported by the action and service |

### 5.1. Action: granting the right operations

With OSS, you may encounter actions such as:

- `oss:GetObject`: read object content.
- `oss:PutObject`: write/upload an object.
- `oss:DeleteObject`: delete an object.
- `oss:ListObjects`: list objects as supported by the operation/service.

Do not attach unused actions on the assumption "we might need them later." In an endpoint generating download URLs, `GetObject` permission may suffice for signing/reading operations depending on the SDK and usage flow; `DeleteObject` or bucket policy management clearly does not belong to that need.

Some APIs have similar names but different scopes, or require additional permissions. When `AccessDenied` occurs, find the **exact action name corresponding to the actual request** in the service documentation, then add it based on evidence rather than granting `oss:*` or `*` to test.

### 5.2. Resource: limiting where actions apply

Alibaba Cloud resource identifiers follow the format `acs:<service>:<region>:<account>:<resource>`, though applicable fields depend on the service. For OSS, for example:

```text
acs:oss:*:*:company-files-dev/invoices/*
```

The identifier above expresses the scope of objects whose keys start with `invoices/` in the example bucket. The `*` characters in the Region/account fields are components of the format supported by OSS in this illustrative scenario; this does not imply all services accept wildcards in those positions. Always use the standard resource format of the **action** being granted.

**Common confusion:** Permissions on a **bucket** and permissions on an **object** can be different resource types. If an application needs to list objects or query bucket-level settings, a policy with only `bucket/prefix/*` may not be enough; conversely, do not grant `bucket` or `*` simply because an API failed without identifying the action.

Some actions only support `*` as the resource at the policy level or do not support granular resource restrictions. In such cases, other risk-reduction mechanisms may be needed, such as account/environment separation, supported conditions, dedicated roles, and operational monitoring.

### 5.3. Condition: controlling additional context

`Condition` is used to restrict when a statement applies: it can be based on IP source, time, tags, or context keys depending on the action/service. A Condition **does not replace** `Action` or `Resource`; all three must match the request for an Allow statement to take effect.

For example, a business requirement "allow operations only from the IP-controlled system" may lead to an IP-source condition policy. Before writing it, verify: (a) whether the service/API supports that condition key, (b) the actual IP source when passing through NAT/proxy, (c) what happens when requests arrive from another network, and (d) whether IP restrictions break automated tasks.

For cloud-hosted workloads, **RAM role + private network + specific resource policies** are usually a more important foundation than relying solely on a static IP whitelist.

## 6. Permission evaluation principles and policy conflicts

A conservative mental model when reading RAM permission policies:

1. Identify the logged-in principal or role session actually sending the request.
2. Gather all policies effective for that principal and determine whether statements match the action, resource, and condition.
3. If a matching **explicit Deny** exists, the request is denied under the deny-precedence rule.
4. If no Deny applies and a matching **Allow** exists, the request can pass the RAM authorization step.
5. If no valid Allow is found, the request is not granted permission by default in the basic permission policy model.
6. The service may still check bucket policies, security configurations, object permissions, resource policy mechanisms, or other constraints; RAM permissions do not guarantee an API will always succeed.

### 6.1. Verification matrix

| Policies effective for the request | Expected RAM authorization result |
| --- | --- |
| No matching Allow | Denied by default |
| Matching Allow, no matching Deny | May be permitted |
| One policy Allows, another policy Denies the same action/resource | Denied due to explicit Deny |
| Policy has the right action but a different resource | Does not match that statement |
| Policy has the right action/resource but condition is not met | That statement does not grant permission |

This is the model for **permission policies in this lesson**. For cross-account access, resource policies, role sessions, and other control layers, verify the combined rules of the specific case rather than inferring from a single policy alone.

### 6.2. Illustrating explicit Deny

Suppose a custom policy allows an application to read/write objects in the invoices directory, while wanting to prevent deletion:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject",
        "oss:PutObject"
      ],
      "Resource": [
        "acs:oss:*:*:company-files-dev/invoices/*"
      ]
    },
    {
      "Effect": "Deny",
      "Action": [
        "oss:DeleteObject"
      ],
      "Resource": [
        "acs:oss:*:*:company-files-dev/invoices/*"
      ]
    }
  ]
}
```

With this policy alone, `DeleteObject` is already not Allowed and therefore remains denied. The `Deny` statement expresses an **active guardrail**: if the principal later receives an additional broad Allow policy for the same operation, the matching Deny still takes precedence under the corresponding evaluation rules.

Be cautious with broad Deny statements: a Deny statement for `oss:*` on `*` can block recovery operations that the operations team is expected to perform. When an error occurs, read **all effective policies**, not only the policy just edited.

## 7. Least-privilege design example for a Java/Spring Boot application

Suppose `order-service` runs on ECS, uses RDS to store order data, and uses a dedicated OSS bucket `company-files-dev` to store invoices in `invoices/`. Application requirements:

- Can upload invoice PDF files.
- Can re-download files to generate URLs returned to API-authenticated users.
- Does not need to delete objects.
- Does not need to list the entire bucket or change bucket configurations.
- Does not need ECS, RAM, or RDS administrative permissions just to call OSS.

Starting custom policy:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:PutObject",
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:company-files-dev/invoices/*"
      ]
    }
  ]
}
```

The policy above does not automatically address special needs such as multipart upload, URL signing with specific SDK mechanisms, customer-managed key encryption, querying bucket metadata, or cross-account access. If actual flows use those features, add the **required actions based on logs and documentation** and verify each case.

### 7.1. Attaching the policy to the workload's RAM role

Instead of embedding AccessKeys in `application.yml`, the deployment flow is typically designed as follows:

```mermaid
sequenceDiagram
    actor Client as End User
    participant API as Spring Boot on ECS
    participant Role as RAM role / credential provider
    participant OSS as OSS bucket
    Client->>API: GET /orders/{id}/invoice
    API->>API: Authenticate and check order ownership
    API->>Role: Obtain temporary credentials via runtime mechanism
    Role-->>API: Valid credentials for the role
    API->>OSS: GetObject (API uses role credentials)
    OSS->>OSS: Evaluate permissions and bucket configuration
    OSS-->>API: Object / error
    API-->>Client: Permitted content / error response
```

In practice, the **SDK credential provider** typically handles obtaining and refreshing credentials rather than doing so per HTTP request; the diagram illustrates responsibility boundaries and does not require the application to call STS manually every time. Configure the RAM role attachment/assume mechanism properly for the ECS, SAE, ACK, or Function Compute runtime in use. Do not assume the exact same role configuration works identically across all runtimes.

### 7.2. Boundaries of the Spring Boot application

Business code example, intentionally separating end-user authorization from cloud permissions:

```java
@Service
public class InvoiceService {

    private final OrderRepository orders;
    private final InvoiceObjectStorage storage;

    public InvoiceService(OrderRepository orders, InvoiceObjectStorage storage) {
        this.orders = orders;
        this.storage = storage;
    }

    public InputStream downloadInvoice(String userId, String orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        if (!order.belongsTo(userId)) {
            throw new AccessDeniedException("Not allowed to read this order");
        }

        return storage.getObject(order.getInvoiceObjectKey());
    }
}
```

This code snippet is a **conceptual pattern** demonstrating the order of permission checks, not a standalone compilable class: `OrderRepository`, `InvoiceObjectStorage`, and exceptions must be defined in the project. The `storage` layer uses the OSS SDK and an appropriate credential provider; the service layer enforces user permissions before calling the cloud. It is also necessary to verify that the stored object belongs to a valid namespace and enforce additional business rules.

A custom policy for an ECS role is only **one of the conditions** of a secure system. VPC/Security Groups protect network paths; RDS has its own account/permission mechanisms; OSS bucket policies provide additional controls by design; Spring Security authentication and authorization are responsible for end users.

### 7.3. Separating permissions between applications and operators

| Principal | Need | Suggested policy type |
| --- | --- | --- |
| `order-service` runtime | `GetObject` / `PutObject` within application prefix | Custom policy on RAM role |
| Support engineer viewing OSS resources only | Read metadata/objects within permitted scope | System read-only **if** scope is suitable, otherwise custom |
| CI/CD pipeline | Push images, deploy application versions | Custom policy restricted to exact tasks and environment |
| Account administrator | Manage RAM, resources, and security when assigned | Job-function administrative permissions; control privileged identities |
| Web/mobile users | Read invoices belonging to their own orders | Business authorization at the API; do not issue RAM users per customer |

Separating roles for runtime, pipeline, and humans helps reduce impact if one credential or component is compromised.

## 8. Process for creating and attaching a custom policy

Menu names on the Alibaba Cloud Console may change across UI versions, but the core workflow is:

1. **Describe permission requirements:** who needs permissions, which actions, which resources, in which environment; record operations that must not be permitted.
2. **Verify actions and resources:** check the service's permission list in RAM documentation; note bucket-level versus object-level.
3. **Write the JSON policy:** create one or more clear `Allow` statements, using intentional `Deny` if a guardrail is needed.
4. **Create the custom policy in RAM:** name it, document purpose, owner, and environment; use syntax/policy validation tools if available.
5. **Attach to the right principal:** user/group when for humans, role when for workloads or trusted integrations.
6. **Verify the role's trust policy:** validate the assume role source and credential duration per supported mechanism.
7. **Test both Allow and Deny:** run permitted and unpermitted operations using the **actual credentials of the principal**.
8. **Record evidence:** policy version, API results, permission approver, and next review date.
9. **Deploy by environment:** create policies and bindings using IaC or controlled workflows; avoid manual edits drifting between staging and production.

A custom policy can be updated as requirements change. A small change to action/resource/condition can break many applications if the same policy is attached to multiple roles. Therefore, prefer **policies per task and environment**, track dependencies before editing, and re-test after updating.

## 9. Hands-on lab: Comparing system policies and custom policies

**Context:** You manage the development environment of `order-service` and want to test the difference between an OSS read-only system policy and a custom policy that reads only invoices.

### 9.1. Lab preparation

You need a permitted Alibaba Cloud testing environment with a capped budget, a private bucket e.g. `company-files-dev`, and some mock objects:

```text
company-files-dev/
├── invoices/
│   ├── invoice-a.pdf
│   └── invoice-b.pdf
└── confidential/
    └── internal-plan.txt
```

The files are all mock data and contain no real personal/customer information. Use a dedicated bucket for the lab so permission tests do not affect running systems. Resource tags such as `environment=lab` can be attached for easier cost tracking and cleanup after the lesson.

Create two test identities under the model supported by your environment, or two independent roles with accurately issued sessions. The goal is to **know which principal each test credential belongs to every time**. Do not test using the account owner's access key, because owner administrative permissions will skew the conclusions.

### 9.2. Part A — System policy

1. Inspect the contents of `AliyunOSSReadOnlyAccess` or an appropriate read-only system policy in the RAM Console.
2. Attach the system policy to test principal A within the permitted scope.
3. Access object `invoices/invoice-a.pdf` using the appropriate OSS API/SDK.
4. Try reading object `confidential/internal-plan.txt`.
5. Try `PutObject` or `DeleteObject` on a lab object.
6. Record the results and explain the difference between **read-only permissions** and **read-only permissions within a single prefix**.

**Caution:** read access may be subject to additional constraints from bucket policies, bucket type, or account settings; if a test fails, investigate the cause instead of assuming the system policy does not grant that action.

### 9.3. Part B — Custom policy

Create a custom policy containing only:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": ["acs:oss:*:*:company-files-dev/invoices/*"]
    }
  ]
}
```

Attach the policy to principal B, ensuring principal B **has no other policy accidentally granting broad permissions**, then perform the checks:

| Operation tested with principal B | Expectation considering only this policy | What to observe |
| --- | --- | --- |
| `GetObject`: `invoices/invoice-a.pdf` | Allow | Object downloads successfully if no other guardrails block it |
| `GetObject`: `confidential/internal-plan.txt` | Deny (no matching Allow) | `AccessDenied` or corresponding authorization error |
| `PutObject`: `invoices/new.pdf` | Deny | Cannot upload because `PutObject` is missing |
| `DeleteObject`: `invoices/invoice-a.pdf` | Deny | Cannot delete because `DeleteObject` is missing |
| List the entire bucket | Not implicitly granted by `GetObject` alone | Verify object listing requires its own permission |
| Read an object from another bucket | Deny | Resource does not match |

In a real lab, results depend on the principal's total permissions and related policies; if they differ from expectations, review section 10 before adding permissions.

### 9.4. Part C — Requirement change

Suppose `order-service` needs to add invoice upload functionality. Update policy B to add **only** `oss:PutObject` on `invoices/*`, without opening read access to `confidential/` or object deletion.

Re-run the matrix and answer:

- What impact does the new permission have on upload and download flows?
- If the frontend uploads files directly to OSS via signed URLs, does the backend need full bucket administrative permissions?
- If the system policy `AliyunOSSFullAccess` is added to the role, what basis remains to claim the scope is restricted to `invoices/`?
- What should be done if a colleague suggests using `Action: "*"` and `Resource: "*"` to "quickly fix" a 403 error?

**Lab deliverables:** two JSON policy files documented in the team's report/repository per workflow; an Allow/Deny test table; an explanation of over-privileging risks; a list of created policies and roles to be cleaned up after finishing practice. These files are student learning artifacts in the lab project, not a requirement to auto-generate extra files while authoring this documentation.

## 10. Evidence-based AccessDenied troubleshooting

When the Java SDK returns an authorization error, avoid repeatedly changing policies by adding wildcards. Instead, identify five pieces of information: **principal**, **action**, **resource**, **condition/context**, and **additional protection mechanisms**.

| Symptom | Common possibilities | Resolution path |
| --- | --- | --- |
| Principal A can read, principal B gets 403 | B lacks a policy or has a different role | Check the identity/role being used by the SDK |
| `GetObject` inside `invoices/` works, outside prefix gets 403 | Resource scope matches design | Confirm this is an expected deny |
| Allow is attached yet still denied | Effective Deny or another guardrail exists | Check all policies, bucket policy, session, and context |
| Policy created but no permissions take effect | Policy not attached or attached to wrong principal | Check RAM user/group/role binding |
| ECS uses developer key instead of role | Credential provider prioritizes another config source | Check environment variables, profiles, instance role |
| Role cannot be assumed | Trust policy or assume source does not match | Check trust principal, runtime binding, credential mechanism |
| Fails only when calling bucket list action | Missing bucket-level permission or separate action | Verify the API's action and resource type |
| Cloud operation reports network timeout | VPC, endpoint, DNS, egress, TLS | Distinguish connectivity errors from authorization errors |
| Has RAM permission yet object still cannot download | Bucket policy, object, endpoint, encryption, or service setting | Read error code/request ID and OSS documentation |

### 10.1. Step-by-step investigation procedure

1. **Prove the real identity:** which RAM role is the runtime using, where does the SDK pull credentials from, is an old AccessKey still in use?
2. **Capture request ID and error code:** note the failing action, method, and resource; avoid logging secrets.
3. **Inspect effective statements:** is there a matching Allow? Any Deny? Are conditions met? Are there policies from other groups/roles?
4. **Inspect the service layer:** bucket policy, endpoint/Region address, object key, ACL, and other enabled mechanisms.
5. **Retry narrowly:** fix the exact action/resource/condition, run Allow and Deny tests to ensure no over-privileging.
6. **Review consequences:** do IaC, operational docs, alerts, or runbooks need updating?

For example, when an error message states `oss:GetObject` was denied on `company-files-dev/confidential/internal-plan.txt`, this may be the **correct result** of a policy allowing only `invoices/*`. A 403 error is not necessarily an incident requiring permissions to be "opened up."

## 11. Error-prone designs and how to improve them

### 11.1. Attaching broad policies to applications for deployment convenience

**Avoid:**

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "*",
      "Resource": "*"
    }
  ]
}
```

The snippet above illustrates **an extremely broad Allow permission**, not a pattern to apply. An order-processing backend that only needs a few OSS operations having administrative permissions over all services dramatically increases impact if the process leaks credentials or suffers an RCE/SSRF vulnerability.

**How to improve:** separate policies per task; derive actions from actual API flows; use specific resource scopes; use RAM roles for workloads and test out-of-scope access.

### 11.2. Restricting only the UI while keeping broad API permissions

Hiding the "Delete file" button in the UI does not reduce the RAM role's permissions. If the role still has `oss:DeleteObject`, any code/SDK using those credentials can attempt the action. Conversely, a least-privilege policy does not replace user permission checks at the Spring Security layer.

**How to improve:** enforce controls in both business APIs and RAM. Apply the principle of least privilege for cloud accounts and object-level authorization for application users.

### 11.3. Using static AccessKeys for ECS or containers

An AccessKey stored in source code, images, shared CI variables, or logs can be copied and persist for too long. Attaching a custom policy to a role is also pointless if the SDK actually prioritizes another static access key.

**How to improve:** leverage RAM roles and the runtime's temporary credential mechanism; use the appropriate credential provider with the Java SDK, restrict pipeline permissions, and monitor credential changes.

### 11.4. Granting permissions once and never reviewing them

Systems add new features, buckets change, environments split, and provider system policies can be updated. Policies created for labs can linger forever if they lack an owner and review date.

**How to improve:** assign owners, document purposes, separate dev/prod, review permissions periodically or after major changes, revoke unnecessary policies, detect unused roles, log configuration changes, and manage changes through IaC.

### 11.5. Overlooking other permission paths

A principal can receive permissions directly, via RAM groups, or via roles; a resource such as OSS also has its own policy mechanisms. Therefore, removing an Allow from one custom policy is not enough to prove a request is blocked if other permissions remain in effect.

**How to improve:** inspect the principal's and resource's total effective permissions; do not evaluate security simply by opening a single JSON file.

## 12. Choosing policies by scenario

```mermaid
flowchart TD
    Need["Identify task and principal"] --> Narrow{"Need to restrict\nAPI/resources/conditions?"}
    Narrow -->|Yes| Custom["Design minimal custom policy"]
    Narrow -->|Not yet, broad ops role| System{"Does existing system policy\nmatch scope?"}
    System -->|Yes| AttachSystem["Attach system policy with controls"]
    System -->|No| Custom
    Custom --> Verify["Test allowed and denied requests"]
    AttachSystem --> Verify
    Verify --> Result{"Results correct?"}
    Result -->|No| Diagnose["Check principal, action,\nresource, condition, and other policies"]
    Diagnose --> Verify
    Result -->|Yes| Release["Record owner, environment,\nreview and revocation process"]
```

Quick selection table:

| Scenario | Initial recommendation | Reason |
| --- | --- | --- |
| Support staff need to view ECS info in a lab | Inspect system read-only contents, use if scope fits | Less policy authoring; broader scope may be acceptable in a lab |
| Java runtime reading OSS invoices only | Custom policy `oss:GetObject` by prefix | Minimizes workload permissions |
| Backend needs to upload and read objects | Custom policy `PutObject` + `GetObject` on prefix | Clear actions and resources |
| Pipeline needs to deploy to staging | Custom policy by job and environment | Avoids equating deploy permissions with account admin permissions |
| Operations team needs administrative access to multiple services | Define functions/groups, grant broad permissions only when genuinely needed | Limits privileged accounts and reduces error blast radius |
| Cross-account access requirement | RAM role + trust policy + permission policy and corresponding resource policies | Must verify both assume capability and execution permissions |

Do not use the same policy simply because components belong to the `order-service` system. Web runtime, image-processing workers, DB migrations, and deploy pipelines have different duties; when needed, each component should have its own role.

## 13. Pre-production policy review checklist

- [ ] **Clear principal:** which RAM user/group/role is the policy attached to? Are long-term credentials truly necessary?
- [ ] **Minimal actions:** which use case does each action serve? Are there unnecessary destructive or administrative actions?
- [ ] **Tight resources:** why is any wildcard used? Does the action support resource-level permissions?
- [ ] **Valid conditions:** are keys and operators supported by the API? Tested when conditions evaluate true and false?
- [ ] **No unintended Deny:** does another policy have a Deny breaking operations? Checked permissions via groups/roles?
- [ ] **Correct trust policy:** who can assume the role, and does the assume source match ECS/SAE/ACK/FC?
- [ ] **Related services properly scoped:** bucket policies, RDS security, network/VPC config, and data access checked independently.
- [ ] **Secure credentials:** no real AccessKeys, secrets, or tokens in Git, Docker images, logs, or documentation examples.
- [ ] **Positive and negative testing:** evidence exists that allowed APIs succeed and prohibited APIs are denied.
- [ ] **Controllable operations:** know who owns the policy, rollback steps, review date, and revocation method; changes managed via process/IaC.
- [ ] **Observable incidents:** logs and audit trails suffice to identify principal, action, and request ID without exposing sensitive data.
- [ ] **Cost and environment:** permission tests impact only lab resources; no leftover ECS/buckets/roles beyond needs.

## 14. Practice questions and extended exercises

**Question 1.** An engineer only needs to view ECS configurations to investigate performance. Should `AdministratorAccess` be attached? Propose a suitable system policy or custom policy and explain what must be checked in the permission contents.

**Question 2.** RAM role `invoice-reader` has a custom policy allowing `oss:GetObject` on `invoices/*`. Another policy denies `oss:GetObject` on the same prefix. Will a file-read request be permitted? Why?

**Question 3.** A Java application has the right role attached yet still receives `AccessDenied`. Describe how to verify that the SDK is using **the role's credentials** rather than an old AccessKey in an environment variable.

**Question 4.** Why is `Resource: "*"` sometimes required for an action yet still needs risk evaluation? State measures to limit impact when an action does not support resource-level restrictions.

**Question 5.** Customer A logs into the application and calls `GET /orders/B/invoice`. The backend's RAM role has valid `oss:GetObject`. Should the request succeed? State Spring Boot's verification responsibilities.

**Extended exercise:** Design three RAM roles for `order-service`: `api-runtime` only reads/writes objects in `invoices/*`, `report-worker` only reads objects in `reports/*`, and `deploy-pipeline` performs only defined deployment operations. Specify the trust principal and action requirements for each role. For each role, create at least three denied test cases; avoid creating roles or policies outside a practice environment.

**Completion criteria:** You can distinguish system/custom policies, read JSON contents, accurately explain Allow/Deny relationships, select the narrowest scope for a Java workload, and prove permissions by testing both allowed and denied directions.

## 15. Guide to reading official documentation

When applying to a real system, check the current version of Alibaba Cloud documentation rather than copying policies from unknown sources:

1. **RAM — Overview, Policy elements, and Policy syntax:** policy structure, policy types, permissions granted via users/groups/roles.
2. **RAM — System policies and Custom policies:** system policy contents, creating/attaching/updating custom policies.
3. **RAM — Permission evaluation and Role trust policies:** combination rules, AssumeRole, role session limits, and cross-account permissions.
4. **OSS — Actions/Resources/Condition keys for RAM:** exact OSS action names and resource identifier formats by API used.
5. **Java SDK — Credential providers and RAM roles:** how to use temporary credentials for ECS, containers, or serverless.
6. **OSS/RDS/ECS security best practices:** control layers outside RAM such as networking, bucket policies, database accounts, encryption, and auditing.

Official documentation is the authoritative source for supported actions, conditions, quotas, and behaviors at deployment time. The JSON snippets in this lesson use mock buckets and data for learning principles, not production-approved configurations.

---

A good policy answers four concrete questions: **who is calling, which API is being called, which resource is being operated on, and why does that permission need to exist?** System policies let you start quickly when the scope fits; custom policies express permission boundaries closely matching user and workload duties. For Java applications on Alibaba Cloud, pair those boundaries with network, data, and business authorization protections to avoid turning an application bug into broad access across the cloud account.
