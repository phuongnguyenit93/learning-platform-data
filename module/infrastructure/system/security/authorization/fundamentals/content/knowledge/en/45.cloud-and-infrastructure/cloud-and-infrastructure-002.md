# Resource Policy: Authorizing Directly at Cloud Resources

A **resource policy** is an access control policy attached to, or managed at the scope of, an infrastructure resource: a storage bucket, queue, encryption key, secrets store, role, or another cloud resource. The policy defines **which principal may perform which action on which resource, under what conditions**. The cloud service enforces this decision when receiving an access request.

This lesson belongs to the **Cloud and Infrastructure** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The goal is to apply the **subject – action – resource – context** model and the principle of separating authentication from authorization decisions. Resource policies protect infrastructure; the application still needs RBAC, ABAC, object-level permissions, and server-side tenant checks before using infrastructure resources on behalf of a user.

Example: a report-exporting backend uses the cloud role `report-reader`. A bucket policy allows this role to read exported report files. That only confirms the **backend's role** is allowed to call the storage service; it **does not prove** the user calling the API is permitted to view reports of any given tenant. If the application lacks membership/ACL checks, a legitimate cloud role can become a vehicle for cross-tenant access.

## 1. Why Are Resource Policies Needed?

A SaaS system typically must enforce two distinct boundaries:

| Boundary | Question to Answer | Typical Enforcement Point |
| --- | --- | --- |
| **Business** | Is `user-42` permitted to perform `report:export` on `report-99` belonging to `tenant-a`? | Backend, authorization middleware/service, or application PDP |
| **Infrastructure** | Is role `report-reader` permitted to read object `tenants/tenant-a/exports/report-99.csv`? | Cloud IAM and storage service resource policy |

Business policies evaluate user identity, tenant role/membership, report owner/ACL, status, and contextual conditions. Infrastructure policies evaluate cloud identity, API action, ARN or resource name, and provider-supported condition keys.

~~~mermaid
flowchart TD
    A["Client calls report export API"] --> B["Backend authenticates session/token"]
    B --> C["Check business policy:<br/>user + action + report + tenant"]
    C -->|Deny| D["Do not export report"]
    C -->|Allow| E["Backend uses service identity<br/>to call Cloud API"]
    E --> F["IAM + resource policy + guardrails<br/>check principal/action/resource/context"]
    F -->|Deny| G["Cloud denies"]
    F -->|Allow| H["Access only objects within granted scope"]
~~~

Both layers must operate. The cloud may grant the right permissions to the backend yet remain unaware of end-user identities if the backend uses a shared service role. Conversely, the application might authorize properly while the IAM role holds excessive permissions; a coding bug or leaked credential would then cause greater impact than necessary.

**Principle:** Business authorization decides *who may use which data*; resource policy restricts *which cloud identity may perform which API on which resource*. The two layers reinforce each other under the principle of least privilege.

## 2. Structure and Semantics of a Resource Policy

A statement in many policy models can be represented as:

~~~text
statement = {
  principal: applicable subject,
  action:    controlled operation,
  resource:  target resource or resource scope,
  effect:    Allow / Deny,
  condition: additional conditions (optional)
}

request = (authenticated_principal, action, resource, context)
~~~

In AWS, a resource-based policy such as an S3 bucket policy has fields `Principal`, `Action`, `Resource`, `Effect`, `Condition`, and optionally `Sid`. Other providers have their own policy or role-binding formats; do not assume every platform uses AWS-style JSON syntax.

| Component | Example | Verification Meaning |
| --- | --- | --- |
| Principal | `arn:aws:iam::111122223333:role/report-reader` | Must be an authenticated cloud identity, not taken from self-asserted client headers |
| Action | `s3:GetObject` | Only the exact permitted API; do not confuse with `PutObject`, `DeleteObject`, or `ListBucket` |
| Resource | `arn:aws:s3:::company-reports/tenants/tenant-a/*` | Only the corresponding object scope; wildcards may be broader than desired |
| Effect | `Allow` or `Deny` | Policy requires an explicit decision-combining algorithm |
| Condition | Caller source, principal tag, TLS, or relevant metadata | Only use condition keys actually supported by the service and action |

### 2.1. Default Deny and Explicit Deny

In the AWS IAM model:

- Without an applicable Allow, a request results in **implicit deny**.
- With an applicable **explicit Deny**, a request is denied even if an Allow exists elsewhere.
- Having a matching Allow does not guarantee the final outcome; you must consider other effective limits such as SCPs, permission boundaries, session policies, conditions, and specifics of each principal/resource type.

Within the same account, some resource-based grants can directly authorize principals according to IAM rules; cross-account access usually also requires matching permissions from the caller's account. Exceptions and permission-merging rules depend on the resource policy type and principal, so do not rely on a "one Allow is enough" rule for every case.

Do not confuse **"no Deny"** with **"allowed"**. A default-deny system must demonstrate a valid grant path for the specific request.

### 2.2. Right Action, Right ARN

In Amazon S3, common scopes differ:

~~~text
Bucket ARN:
arn:aws:s3:::example-company-reports

Object ARN:
arn:aws:s3:::example-company-reports/tenants/tenant-a/r99.csv

Prefix object ARN:
arn:aws:s3:::example-company-reports/tenants/tenant-a/*
~~~

| Operation | Typical Corresponding Action | Resource ARN |
| --- | --- | --- |
| Download object with known key | `s3:GetObject` | Object ARN |
| List objects | `s3:ListBucket` | Bucket ARN; can restrict with `s3:prefix` |
| Write object | `s3:PutObject` | Object ARN |
| Delete object | `s3:DeleteObject` | Object ARN |

A role that only needs to download objects does not automatically need `s3:ListBucket`. When restricting by prefix, you must understand the actual operation scope; a pattern on an object key does not mean the cloud service knows report ownership relationships in the application database.

## 3. Example Bucket Policy Restricting Role and Path

Suppose `example-company-reports` is a bucket containing multi-tenant data:

~~~text
example-company-reports/
  tenants/tenant-a/exports/report-99.csv
  tenants/tenant-a/exports/report-100.csv
  tenants/tenant-b/exports/report-25.csv
~~~

Only the role `tenant-a-report-reader` in account `111122223333` needs to read tenant A's exported report objects. Illustrative bucket policy:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowApprovedRoleReadTenantAExports",
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::111122223333:role/tenant-a-report-reader"
      },
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::example-company-reports/tenants/tenant-a/exports/*"
    }
  ]
}
~~~

These are example values; replace account, role, bucket, and scope with values from the real environment. It does **not** form a complete security configuration; you must review bucket ownership, Block Public Access, other IAM policies, KMS key policy if data is encrypted with SSE-KMS, and applicable infrastructure conditions.

Explanation:

1. `Principal` is pinned to the trusted role. Clients cannot self-assert "I am this role" via body/header.
2. `Action` is `s3:GetObject`, excluding write, delete, or bucket listing.
3. `Resource` only matches objects beneath `tenants/tenant-a/exports/`. The role receives no permission from this statement to read `tenant-b`.
4. No extra `Condition` is present; if access should be restricted to a specific organization, endpoint, or caller source, you must choose condition keys valid for S3 and that request type.

**Note:** A bucket policy is one input to IAM evaluation, not a "deny everywhere else" mechanism just because an Allow statement has a narrow scope. If the role holds broad permissions granted by another policy without an appropriate Deny/guardrail, you must examine the actual combined result. Therefore, review **full effective permissions**, not just the new statement.

### 3.1. Scoping Tenants Across Multiple Layers

The prefix `tenants/tenant-a/` narrows credential scope, but the application must still check:

- The application principal has been authenticated via a trusted token/session.
- The user has active membership in `tenant-a`.
- Report `report-99` actually belongs to `tenant-a` and action `report:export` is allowed.
- The object key is retrieved from the authorized report record, not concatenated directly from arbitrary client paths or query strings.
- Reading/downloading the export meets ABAC conditions such as report status, classification level, approval, or MFA requirement.

An application using a **shared cloud role across multiple tenants** must enforce these checks on the server, since the cloud primarily sees the backend's role. If stronger isolation is required, consider separate accounts, buckets, roles, credentials, or encryption keys per tenant, trading off operational and policy-management overhead.

## 4. Explicit Deny and Contextual Conditions

A resource policy can add a Deny statement to protect against a class of requests. The illustrative example below denies S3 access over insecure transport for principals that are not AWS services:

~~~json
{
  "Sid": "DenyInsecureTransportForNonServicePrincipals",
  "Effect": "Deny",
  "Principal": "*",
  "Action": "s3:*",
  "Resource": [
    "arn:aws:s3:::example-company-reports",
    "arn:aws:s3:::example-company-reports/*"
  ],
  "Condition": {
    "Bool": {
      "aws:SecureTransport": "false",
      "aws:PrincipalIsAWSService": "false"
    }
  }
}
~~~

In this statement, both Bool values must match. The service principal exception avoids accidentally blocking certain internal requests whose network context differs from ordinary clients. Re-evaluate against the actual services, principals, and integration flows before applying.

Conditions are trustworthy only when attributes are **verified by the system or determined by the cloud provider**. A self-entered `X-Tenant-Id` client header cannot replace membership unless there is a trusted mechanism to pass and verify attributes.

Beyond TLS, depending on the service, conditions may target organization/account, source VPC endpoint, principal tags, resource tags, source ARN, or API-specific attributes. Not every condition key is present on every request type. Wildcard, negation, and `IfExists` operators can produce unexpected results when a key is absent: test missing-attribute cases as well.

**Explicit Denies must be reviewed carefully** because they can block maintenance, backup, and recovery operations if the scope or conditions are wrong.

## 5. Cross-Account Access and Role Trust Policies

Cross-account access is a classic use case for resource policies. For example, an analytics team in account B must access a queue or object owned by account A.

Factors to verify:

1. **True principal:** The role/user in account B is authenticated; the ARN in the statement cannot be spoofed by a client.
2. **Resource side trusts that principal:** The resource policy in account A specifies the exact subject, action, ARN, and conditions.
3. **Caller-side permissions:** In many AWS cross-account models, the principal in account B also needs appropriate IAM permissions. Rules depend on principal type and resource-based policy.
4. **Guardrails:** SCPs, permission boundaries, session policies, explicit Denies, organizational policies, and other conditions may restrict the action.
5. **Dependent resources:** For example, an S3 object using SSE-KMS may require `kms:Decrypt` in both IAM and the KMS key policy. Being allowed `GetObject` does not imply permission to decrypt.

An **IAM role trust policy** is a form of resource-based policy attached to a role that specifies which principals can call `sts:AssumeRole` on that role. Trusting a caller to assume the role is distinct from the permissions the role can exercise once assumed. Identity policies and other permission limits still participate in the corresponding decision.

If a third party is allowed to assume a role, evaluate **confused deputy** protection using an external ID or binding mechanism required by the integration model. An external ID should not be treated as a password; its role is to bind the assume-role call to the expected authorization relationship.

### 5.1. Confused Deputy in Cloud Services

A confused deputy occurs when a service with legitimate permissions is abused by another party to act on resources that the other party is not directly authorized to access.

Suppose the `report-events` queue should only receive messages from the specific SNS topic `approved-report-events`. Putting only the service principal `sns.amazonaws.com` in the SQS resource policy may be overly broad. You can bind both the source topic and account:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowOnlyApprovedSnsTopic",
      "Effect": "Allow",
      "Principal": { "Service": "sns.amazonaws.com" },
      "Action": "sqs:SendMessage",
      "Resource": "arn:aws:sqs:ap-southeast-1:111122223333:report-events",
      "Condition": {
        "ArnEquals": {
          "aws:SourceArn": "arn:aws:sns:ap-southeast-1:111122223333:approved-report-events"
        },
        "StringEquals": {
          "aws:SourceAccount": "111122223333"
        }
      }
    }
  ]
}
~~~

`aws:SourceArn` and `aws:SourceAccount` are examples of source conditions in service-to-service requests. Exact support depends on the service pair and how the request is generated; during implementation, check provider documentation and test the subscription configuration. This policy only describes permission to send messages into the queue; the consumer must still validate message schema and tenant at the application layer.

## 6. Combining Resource Policies with RBAC, ABAC, and Object-Level Authorization

| Model | Question | Example |
| --- | --- | --- |
| **RBAC** | Which operations does the role permit? | Role `report-reader` gets `s3:GetObject` in defined scope; user with role `analyst` gets `report:read` |
| **ABAC** | Do subject/resource/context attributes satisfy conditions? | Principal and object share matching tenant tag; report is approved; user completed MFA |
| **Object-level authorization** | Does the user have permission on the specific record? | User reads `report-99` but may not read `report-100` despite same tenant |
| **Tenant authorization** | Does the principal belong to the tenant owning the resource? | Tenant A admin cannot export tenant B reports |
| **Infrastructure resource policy** | Does the service/cloud principal have access to the cloud resource? | Role only reads objects under tenant A's prefix |

### 6.1. Tag-Based ABAC Requires Checking Tag Sources and Edit Permissions

An ABAC design might express the idea:

~~~text
allow read
  when principal.tenant == resource.tenant
   and principal.team   == resource.team
   and resource.classification == "internal"
~~~

If an actor can modify its own `principal.tenant` or the `resource.team` tag, the policy can be bypassed. You must control who can modify tags and which system supplies them; tagging, untagging, and changing security classifications also require separate policies.

Different cloud services support different condition keys, even within the same provider. Do not assume every action supports object tag conditions or request subject conditions. If tags are missing or out of sync, apply a suitably conservative fallback policy: never infer permission when conditions cannot be evaluated.

### 6.2. Infrastructure Policies Do Not Replace Server-Side Checks

A multi-tenant API may use a shared cloud role `report-exporter`:

~~~text
user-42 (tenant-a) --> Backend --\
                                   +--> report-exporter role --> S3
user-99 (tenant-b) --> Backend --/
~~~

Cloud IAM only sees `report-exporter` when the role makes API calls, so if this role can read both tenant A and tenant B, the backend must verify user permissions before selecting an object key. The business action `report:export` is also not synonymous with `s3:GetObject`; they belong to two different permission layers and scopes.

When business conditions apply such as "only the owner can export", "report is not locked", or "tenant A admin has no access in tenant B", the application layer must load verified data and evaluate before calling the cloud. Never use unverified claims, client-provided tenant IDs, header roles, or UI show/hide flags as authorization evidence.

## 7. Resource Policies Across AWS, Google Cloud, Azure, and Kubernetes

The concept of resource-scoped access is implemented differently across platforms:

| Platform | Relevant Mechanisms | Design Cautions |
| --- | --- | --- |
| **AWS** | Bucket/queue/topic/key policies, IAM role trust policies; other IAM policies and guardrails | Many resource-based policies have `Principal`; must evaluate full IAM rules and service conditions |
| **Google Cloud** | IAM allow policies attached at resources and ancestors, role bindings, IAM Conditions; deny mechanisms per supported scope | Permissions can inherit from organization, folder, project; do not assume AWS-style JSON semantics |
| **Microsoft Azure** | Azure RBAC role assignments across management group/subscription/resource group/resource, plus service-specific access policies or ACLs | Scope of role assignments and data-plane permissions must be examined separately; do not assume every resource has an AWS-style policy |
| **Kubernetes** | Role/ClusterRole and RoleBinding/ClusterRoleBinding, admission control | Namespace/cluster scope, service accounts, and verbs have distinct semantics; not a direct equivalent of S3 bucket policies |

Therefore, when reviewing a design, explicitly document the **provider, resource type, scope, principal, action, and permission evaluation algorithm**, along with policy inheritance scope. A role assignment at a project or resource group can grant permissions across more child resources than the author anticipated.

## 8. Direct Access Paths and Dependent Resources

### 8.1. Pre-Signed URL / Signed URL

An application may issue a signed URL so clients download objects directly, offloading traffic from the backend. The URL is a **bearer capability** within the permitted method/object/lifetime scope: anyone possessing the URL can use it within that scope.

Risks:

- The URL remains valid after the user loses membership, while the system expects immediate revocation.
- The URL gets recorded in logs, referrers, analytics, or forwarded to another party.
- The backend accidentally signs another tenant's key due to trusting client input.
- The TTL is too long or the signer has overly broad permission scope.

Mitigation: issue signed URLs only after business authorization checks; use minimal method, object, and TTL; protect URLs like credentials; design a way to invalidate/rotate access paths if emergency blocking is required. For data requiring continuous authorization checks, use a proxy or distribution layer that re-evaluates rather than issuing long-lived URLs.

### 8.2. CDN, KMS, Queues, and Background Jobs

- **CDN:** A private bucket can still leak data through a public CDN distribution path. Viewer authorization must be enforced appropriately with CDN cache keys and purging.
- **KMS:** Permission to read an encrypted object is insufficient without permission to use the corresponding key. KMS policies and per-tenant encryption must be evaluated independently.
- **Queue/event:** Permission to publish an event does not mean a `tenantId` payload field is trustworthy. Consumers must verify source/schema and check tenant boundaries before side effects.
- **Export/background jobs:** If a job executes minutes later, user permissions may have changed. Define whether authorization is checked at job creation, execution, and result delivery based on specific revocation requirements.

## 9. Common Anti-Patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `Principal: "*"` with broad Allow | Unexpected public or cross-account access | Allow only trusted principals, add appropriate guardrails/conditions |
| `Action: "*"` or `s3:*` just to read objects | Credential can write, delete, or manage resources | Grant only minimal actions |
| `Resource: "*"` for a multi-tenant service role | One app bug exposes the entire environment | Scope by bucket/prefix/account/tenant |
| Checking only Allow statement, ignoring IAM/SCP/KMS | Misjudged effective permissions | Inspect all relevant policies/guardrails |
| Specifying only service principal without source restriction | Confused deputy | Constrain source ARN/account when supported by service |
| Trusting `X-Tenant-Id` or object key from client | Cross-tenant access / BOLA | Verify user, membership, and resource mapping on server |
| Letting clients edit tags used in ABAC | Attribute spoofing to self-grant permissions | Control tag edit permissions, data source, and versions |
| Wildcard prefixes followed by new features | Unintended privilege expansion | Review action/resource diffs on every change |
| Proper IAM policy but long-lived signed URLs | Cannot revoke access as required | Bounded TTL and emergency access-blocking mechanism |
| Failing Allow when policy errors or fails to load | Fail open, data leak | Deny or return transient error; produce no side effects |

## 10. Implementation and Testing Workflow

### 10.1. Designing Least Privilege

1. **Identify resources:** buckets, object prefixes, queues, keys, topics, secrets, roles, and dependent resources.
2. **Identify identities:** service identities, roles, cross-account principals, managed services; verify authentication paths and who can assume roles.
3. **Enumerate actions:** only needed operations; separate read, write, delete, list, publish, and admin.
4. **Restrict scope:** bind realistic resources and scopes, dev/staging/prod environments, tenants, source accounts, and ABAC conditions.
5. **Evaluate other policies:** role identity policies, resource policies, permissions boundaries, SCPs, session policies, KMS/secret policies, explicit denies.
6. **Code review:** use Infrastructure as Code, restrict who can edit policies, review wildcards, ARNs/accounts, source conditions, and rollback paths.
7. **Test in a safe environment:** valid requests and denied cases, cross-account/tenant, public access, and dependent resource failures.
8. **Post-deployment monitoring:** retain audits of policy changes, sensitive accesses, and anomalous denials.

### 10.2. Testing Matrix

Given a bucket policy granting `s3:GetObject` to role `tenant-a-report-reader` under prefix `tenant-a/exports/`:

| Request | Expected Result |
| --- | --- |
| Granted role calls `GetObject` on tenant A object | Statement grants Allow; final outcome depends on remaining policies/guardrails |
| Role without matching grant reads same object | Deny unless granted from another source |
| Granted role calls `DeleteObject` | Statement does not grant Delete; denied unless granted elsewhere |
| Granted role reads tenant B object | Statement does not apply; no implicit permission |
| Anonymous principal reads object | No anonymous grant from this policy |
| Tenant A user requests tenant B report via same backend role | **Application must Deny**, even if cloud role has access to other objects |
| Resource requires KMS decrypt, role lacks key permission | Cloud denies the operation requiring decryption |
| Applicable explicit Deny exists | Deny despite Allow |
| Source service/account fails condition | Not permitted by the source-constrained statement |
| User token expired while service role remains valid | Backend must deny before calling cloud |
| Signed URL still valid but user permission revoked | Behavior must match designed revocation policy; typically requires short TTL or invalidation mechanism |
| Application policy store/PDP fails | Do not default Allow or export data |

IAM tests can use provider simulators or policy evaluators when appropriate. However, **IAM simulation does not replace integration testing** from the application API through the PEP, down to the service role, and against real resources in a test environment. Test list, download, export, background job endpoints, and direct access paths.

### 10.3. Auditing and Operations

Retain minimum trace records: who changed the policy, version, ARN/scope, principal, action, timestamp, request ID, and outcome. Connect the chain **user request → authorization decision → service identity → cloud API request** to investigate unauthorized access.

On AWS, CloudTrail records management events and can be configured for **data events** on S3 object operations; permission analysis tools like IAM Access Analyzer help find unintended sharing scopes. Google Cloud Audit Logs and Azure Activity/diagnostic logs have their own mechanisms. Do not assume all data accesses are logged by default; configure scope, retention, log protection, and cost.

Do not log credentials, secrets, or signed URLs. Use correlation IDs and safe metadata to link decisions without exposing access capabilities.

## 11. Exercise: One Bucket for Two Tenants

An application has:

~~~text
s3://company-reports/tenants/tenant-a/exports/r99.csv
s3://company-reports/tenants/tenant-b/exports/r25.csv
~~~

The backend uses role `report-exporter` with `s3:GetObject` on `arn:aws:s3:::company-reports/tenants/*`. User `user-42` belongs only to tenant A. Endpoint `GET /tenants/{tenantId}/reports/{reportId}/download` takes `tenantId` from the URL, constructs the object key directly by string concatenation, and downloads the data using the cloud role.

**Questions:**

1. Is the bucket policy sufficient to protect tenant A and tenant B data? Why or why not?
2. If an attacker changes `tenantId` to `tenant-b` and guesses a report ID, what could happen?
3. Propose proper backend checks and ways to narrow the infrastructure role scope.
4. If the backend issues a signed URL for the object and the user's permission is revoked immediately afterward, what security condition must be designed in advance?

### Reference Answers

1. No. The bucket policy verifies that the backend role may access many objects; it does not verify which end user holds membership/ACL on which report.
2. The backend could fetch tenant B's object using its valid role, leading to cross-tenant access (BOLA/IDOR) if business authorization checks are missing.
3. Authenticate the principal; verify user membership in the requested tenant; query the report by `reportId + tenantId`; check `report:download`, owner/ACL, status, and ABAC conditions; retrieve the trusted object key from the verified record. On the cloud side, restrict buckets/prefixes/roles or issue per-tenant credentials if stronger isolation is needed.
4. A signed URL is a bearer capability that may remain usable after revocation. You must limit TTL, bind method/object, protect the URL, and design a blocking mechanism or re-authorization requirement if policy demands immediate revocation.

## 12. Resource Policy Review Checklist

- [ ] Principal is verified and sufficiently narrowly scoped?
- [ ] Action and Resource have proper scope; no unnecessary wildcards?
- [ ] Account, tenant, environment, role, and policy inheritance have been checked?
- [ ] Default deny, explicit deny, and guardrails are fully evaluated?
- [ ] Cross-account/service principals have appropriate trust and source conditions?
- [ ] ABAC tags/conditions come from trusted sources and have protected edit permissions?
- [ ] Both Cloud IAM and server-side business authorization are enforced?
- [ ] KMS, CDN, signed URLs, queues, and background jobs have corresponding policies?
- [ ] Tests cover public, wrong principal, wrong action, wrong tenant, wrong resource, revocation, and system failures?
- [ ] Auditing, policy versioning, review, and rollback mechanisms are established?

**Remember:** Resource policies control access to **cloud resources**, while the application decides **business-subject permissions on each resource and tenant**. Both layers are needed: grant only minimal infrastructure permissions to the right principals, while fully verifying subject – action – resource – context on the server before permitting operations.
