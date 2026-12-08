# RAM users, RAM groups, and RAM roles on Alibaba Cloud

## 1. Why distinguish between the three identity types?

When deploying applications on Alibaba Cloud, resources such as VPC, ECS, OSS, databases, containers, or serverless services need to be accessed by **users, programs, and services**. If every person and every application uses the primary Alibaba Cloud account with full administrative permissions, a single leaked credential or an accidental operation can affect many resources.

**Resource Access Management (RAM)** is the identity and access management service on Alibaba Cloud. RAM helps define **who or which component is allowed to perform what action on which resource, under what conditions**. The three foundational entities are:

- **RAM user:** an identity that can be issued its own credentials for a person or a specific use case.
- **RAM group:** a collection of RAM users for managing shared permissions; the group itself cannot log in or call APIs.
- **RAM role:** an identity that a trusted principal **assumes** for a period of time to obtain the role's permissions, typically through temporary credentials.

In the **CLOUD_PROVIDERS_ALIBABA** module, mastering these three entities is the first step to deploying Alibaba Cloud infrastructure securely, from ECS, OSS, VPC, and databases to ACK, serverless, monitoring, and automation. After this lesson, learners can choose the appropriate identity type, assign least-privilege policies, explain the assume role flow, and test access using allow/deny cases.

## 2. Identity and permission model in RAM

### 2.1. Alibaba Cloud account and RAM identities

The **Alibaba Cloud account** is the owner of resources and has a broad scope of permissions. From this account, an administrator can create RAM identities and delegate permissions for day-to-day work. The primary account should not be used for routine operations; its credentials must be protected and strong authentication must be configured, including MFA when available.

The three RAM entities answer different questions:

| Entity | Represents | Has its own identity? | Can log in / call APIs directly? | How permissions are received |
| --- | --- | --- | --- | --- |
| RAM user | A user or agent granted a long-term identity | Yes | Possible, if issued the corresponding authentication mechanism | Directly attached policies and policies via RAM groups |
| RAM group | A collection of multiple RAM users | It is a group management entity | No | Policies attached to the group take effect for RAM users belonging to the group |
| RAM role | A set of permissions used through the assume role mechanism | Yes | Does not use fixed login credentials like a user; must be assumed via a supported mechanism | Policies attached to the role, within the scope of the assumed session |

**Note:** A RAM user can exist without being issued a console password or AccessKey. Creating a user does not automatically mean the user is allowed to access resources. Similarly, a role requires configuring **who can assume it** and **what the role is allowed to do**; these two questions are addressed by different policies.

### 2.2. Authentication, authorization, and policy

- **Authentication**: determines who is logging in or calling an API, for example authenticating via the console, an AccessKey, identity federation, or a temporary token.
- **Authorization**: decides whether an action is permitted on the target resource.
- **Policy**: a document describing a set of permissions, typically containing Effect, Action, Resource, and when needed, Condition.
- **Principal**: the identity or entity making a request, for example a RAM user or a RAM role session.
- **Resource**: the target object being accessed, for example an OSS bucket, an object, an ECS instance, or a suitable resource ARN.

A policy can be attached to a RAM user, RAM group, or RAM role according to the mechanisms supported by RAM. It is necessary to distinguish a **permission policy** from a role's **trust policy**, which is covered later.

### 2.3. Overview of relationships

~~~mermaid
flowchart TB
    OWNER[Alibaba Cloud account]
    OWNER --> U1[RAM user: An]
    OWNER --> U2[RAM user: Binh]
    OWNER --> G[RAM group: Developers]
    U1 --> G
    U2 --> G
    G --> GP[Permission policy: group permissions]
    OWNER --> R[RAM role: LessonReadRole]
    SERVICE[ECS / trusted principal] -->|"Assume role via STS"| R
    R --> RP[Permission policy: allowed object read]
    GP --> API[Alibaba Cloud API / resources]
    RP --> API
~~~

*The diagram illustrates logical relationships. A group contains only RAM users; a role is not a member of a group. Effective permissions also depend on policy conditions and other control mechanisms applied to resources.*

## 3. RAM user: a dedicated identity for performing operations

### 3.1. Characteristics and lifecycle

A **RAM user** is created within the scope of an Alibaba Cloud account and has its own identity. Depending on the purpose, an administrator can configure:

1. **Console access:** a sign-in method for the management interface, which can be accompanied by MFA.
2. **API access:** an authentication mechanism suitable for tools or programs, in which an AccessKey is a form of long-term credential that must be carefully protected.
3. **Authorization:** attaching policies directly to the user or through one or more RAM groups.
4. **Revocation:** removing from groups, detaching policies, disabling/revoking credentials, and finally deleting the identity when it is no longer needed.

A RAM user does not have default permissions to freely manage all of ECS, VPC, or OSS. Effective permissions come from attached policies and the mechanisms applied at the time of the API call.

### 3.2. When should a RAM user be used?

Situations where a RAM user can be used include:

- Administrative or technical staff who need a dedicated, traceable identity when identity federation or SSO is not yet in use.
- A legacy system that requires an authentication mechanism compatible with a RAM user, after evaluating the feasibility of migrating to roles and temporary tokens.
- A narrowly scoped, tightly managed task account in cases where the integrated platform does not yet support a more suitable mechanism.

For enterprise environments with a centralized identity management system, **prioritize evaluating SSO/federation and roles** before creating many RAM users for humans. For applications running on ECS or cloud platforms that support workload identities, **prioritize RAM roles and temporary credentials** over storing long-term AccessKeys in source code.

### 3.3. Common risks

**Sharing a single user across the entire team.** It becomes impossible to identify who is responsible for an operation, difficult to revoke an individual's permissions, and increases the risk of credential exposure.

**Granting broad administrative permissions to new users.** When a user only needs to read objects from an OSS directory, there is no need to grant account-wide administrative permissions or permissions for all buckets.

**Putting AccessKeys into Git, unprotected build variables, or logs.** AccessKeys can be copied and used unintentionally. If exposed, they must be revoked/rotated according to procedure and the related actions investigated.

**Failing to handle personnel lifecycle events.** When someone changes roles or leaves the organization, their groups/permissions, active sessions, and corresponding credentials must be revoked according to procedure.

## 4. RAM group: managing permissions by user group

### 4.1. How it works

A **RAM group** is a collection of RAM users. Administrators attach policies to the group so that members receive shared permissions. A group does not have a password, AccessKey, or token representing the group itself, and is not a login principal.

Suppose there is a team developing an online learning platform:

| RAM group | Example members | Permission needs |
| --- | --- | --- |
| Developers | An, Binh | View logs and resource status in the development environment |
| Operators | Chi, Dung | Perform operational actions on assigned resources |
| Auditors | Ha | Read-only access to allowed configurations and audit data |

When Binh joins the Developers group, the group's policies can apply to Binh without having to attach each policy individually again. When Binh transitions to operations, the administrator can update membership according to the job role.

### 4.2. Direct permissions and group-inherited permissions

A RAM user can have:

- Policies **attached directly** to the user.
- Policies **attached through groups** of which the user is a member.
- Other restrictions or conditions related to specific requests.

According to basic evaluation principles, an action must be allowed by an effective policy, while a matching explicit **Deny** policy can block the action even if an **Allow** exists elsewhere. One should not assume that combined Allow policies always grant access if resource-level constraints, conditions, or other governance controls apply.

For example: the Developers group has permission to read logs for the development environment, while user An is additionally granted permission to view the configuration of a specialized bucket. Direct permissions should have a justification and a review schedule to avoid unbounded accumulation.

### 4.3. Designing maintainable groups

- Create groups by **job function and permission scope**, rather than by the names of small, unstable projects.
- Separate **development, staging, and production** by policies and resources; do not assume permissions for testing environments apply to production.
- Use group-attached policies for common permissions; limit excessive direct-attachment exceptions.
- Periodically review membership, continued need for permissions, and separation-of-duties conflicts.
- Do not treat groups as a permission mechanism for ECS or Kubernetes pods: workloads require appropriate identities and assume role mechanisms.

## 5. RAM role: permissions obtained via temporary sessions

### 5.1. How does a RAM role differ from a RAM user?

A **RAM role** is an identity with a name and a set of permission policies, but it is used after a **trusted principal** performs an assume role operation. Instead of issuing a dedicated long-term AccessKey to each application, the system can use **Security Token Service (STS)** or a supported mechanism to obtain temporary credentials for the role session.

A set of temporary credentials typically includes:

- AccessKey ID.
- AccessKey Secret.
- Security Token.
- The session expiration timestamp.

The application must use the token within its validity period and refresh it when needed. They must not be written to logs or treated as public data simply because they are short-lived.

### 5.2. Two layers that determine a role's permissions

For a role to be used securely, **two independent questions** must be answered:

1. **Who is allowed to assume the role?** The trust policy specifies the trusted principals and the corresponding method for assuming the role. For certain principal types, the caller also needs permission to perform the assume role action.
2. **What actions can the role perform after being assumed?** Permission policies attached to the role specify the Action, Resource, Effect, and applicable conditions.

Both **eligibility to assume the role** and **the role's permissions** are required. A trust policy allowing a principal to assume a role does not mean the role can access all services; conversely, a broad permission policy does not allow an arbitrary principal to assume the role.

~~~mermaid
sequenceDiagram
    participant App as Spring Boot application on ECS
    participant Runtime as ECS identity mechanism
    participant STS as Temporary credential issuance mechanism
    participant OSS as Alibaba Cloud OSS
    App->>Runtime: Request workload identity
    Runtime->>STS: Apply associated role
    STS-->>Runtime: Time-limited credentials
    Runtime-->>App: Credentials / refresh mechanism
    App->>OSS: GetObject with temporary credentials
    OSS->>OSS: Evaluate effective permissions
    OSS-->>App: Object or AccessDenied error
~~~

*Conceptual diagram. The specific credential retrieval API, token refresh mechanism, and internal path depend on the SDK/runtime and service configuration.*

### 5.3. Ways to use RAM roles

**Roles for Alibaba Cloud services.** For example, an ECS instance is attached to an appropriate role so that an application on the instance can call OSS, reducing the need to store a long-term AccessKey on the machine. Attach only a role with least-privilege permissions for that specific workload.

**Roles for authorized users or applications.** A RAM user or a supported principal can be permitted to assume a role to carry out tasks within a defined scope.

**Cross-account access roles.** An organization can set up a role in the resource account and trust a principal belonging to another account, through an appropriate trust and permission configuration. Distinguish between the account holding the role and the account where the user or program initially authenticates.

**Roles via identity federation.** Certain federation models can use an IdP, SAML, or OIDC to allow an access session to assume a role, depending on the integrated mechanism and product. Do not assume all token types or providers are accepted without configuring trust.

**Service-linked roles.** Some products create or require a service-linked role to perform actions on behalf of the account. This type of role has its own governance rules; do not modify or delete it arbitrarily while the service is using it.

### 5.4. Benefits and limitations of temporary credentials

Temporary credentials help reduce the window of usability if credentials are exposed, support permission isolation per workload, and make revocation easier by modifying trust/permissions or using supported session management mechanisms. However, a role does not automatically protect an application if:

- The role allows access to all of OSS or management of all ECS instances.
- The application leaks credentials in logs or debug endpoints.
- Multiple applications on the same machine share an overly broad identity.
- Assume role permissions allow a low-trust principal to switch to a high-privilege role.
- Sensitive APIs invoked by the role session are not monitored.

Treat a **role as an authorization boundary that must be controlled**, not as a way to make an application secure merely by attaching a role.

## 6. Policies attached to users, groups, and roles

### 6.1. Key components of a policy

RAM uses JSON-formatted policies to describe permissions, with common fields:

| Field | Role | Example |
| --- | --- | --- |
| Version | Policy syntax version | "1" |
| Statement | One or more authorization statements | List of JSON objects |
| Effect | Allow or deny | "Allow", "Deny" |
| Action | Applicable API action | "oss:GetObject" |
| Resource | Scope of resources | ARN of bucket/object |
| Condition | Additional conditions, when supported by the service | Appropriate context-based constraint |

**System policies** are pre-provided by Alibaba Cloud for convenient administration in common scenarios. **Custom policies** are defined by the organization to restrict precisely the required actions and resources. Broad system policies such as administrative permissions should only be granted to identities that genuinely need them, with corresponding controls and reviews.

### 6.2. Permission policy example: reading only one object prefix in OSS

Suppose an application only needs to download documents from the **lessons/** prefix of a private OSS bucket with the illustrative name **edu-materials-private**. A custom policy allowing object read operations is represented as follows:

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
        "acs:oss:*:*:edu-materials-private/lessons/*"
      ]
    }
  ]
}
~~~

Meaning:

- **Action** contains only the operation to read object content; it does not implicitly grant write, delete, or bucket administration permissions.
- **Resource** restricts the object path inside a bucket; wildcards and ARN format must be verified against service documentation when applied.
- This policy can be attached to a RAM role serving the application. If only this permission is attached, another API such as listing all buckets may still be denied.
- If the application needs to list objects or access additional metadata, identify the **specific API actions** and appropriate permission scope rather than automatically adding broad permissions.
- Bucket policies, resource policies, and other security configurations may continue to affect the outcome. The example illustrates only IAM permissions and does not replace a complete OSS permission design.

**Operational warning:** the bucket name and ARN above are sample data. During real deployment, create policies based on the exact account, bucket, objects, and operations the application uses, then test one request that must be allowed and one request that must be denied.

### 6.3. Trust policy example: only the ECS service can assume the role

For a role used by ECS, the trust policy document can have the following illustrative structure:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": [
          "ecs.aliyuncs.com"
        ]
      },
      "Action": [
        "sts:AssumeRole"
      ]
    }
  ]
}
~~~

This is a **trust policy**, intended to specify which service principal is allowed to use the role. It does **not** directly grant OSS read permissions. OSS read permissions must reside in the permission policy attached to the role. For ECS to actually use the role, the administrator also needs to **attach the role to the instance** via the supported mechanism and verify the application's credential flow.

The trust policy example is a conceptual template for an ECS service role; the exact policy may vary depending on principal type, product, and deployment approach.

### 6.4. How to reason during permission evaluation

Suppose RAM user Mai belongs to the Developers group:

- The Developers group is granted **Allow** to view certain development resources.
- User Mai has a **Deny** policy for deleting a set of resources.
- A deletion request matching the Deny scope must be rejected, even if a matching Allow policy exists elsewhere.
- If there is no valid Allow for an action and resource, the request is denied by default.

For a RAM role, before evaluating resource operation permissions, **the ability to assume the role** must also be evaluated. After assuming it, the effective permissions of the role session are governed by policies, session limits, and related constraints. Complex scenarios may also involve organization-level policies or target-service policies; inspect actual results and logs when debugging.

## 7. Choosing a RAM user, RAM group, or RAM role by scenario

| Scenario | Primary choice | Explanation |
| --- | --- | --- |
| Engineers need console access with individual identities | RAM user or appropriate federation/SSO | Need to know who performed an action; grant permissions via groups or roles depending on the model |
| Multiple engineers share the same permission to view dev logs | RAM group | One policy applies to many RAM users, easy to add/remove members |
| Spring Boot API on ECS needs to download files from OSS | ECS-attached RAM role | Application uses temporary credentials, avoiding hardcoded AccessKeys in code |
| Automated job managing a limited group of resources | Supported workload RAM role | Separates task permissions and restricts session/operations |
| Audit team needs to view configurations without modifying them | RAM group or role depending on access mechanism | Separates read permissions from modification permissions |
| Partner vendor needs access to another account's resources for a limited period | Cross-account role with least-privilege trust and permissions | Restricts who can assume the role, actions, resources, and duration |
| Application running in Kubernetes | Environment-appropriate workload identity / role mechanism | Do not issue RAM user AccessKeys per pod if a temporary token option exists |
| Team member leaves the organization | Disable identity and revoke permissions/sessions per procedure | Groups are only one part; remaining accounts, credentials, and access paths must be handled |

### 7.1. Three practical principles

**Permissions follow the job.** Someone who needs to view logs should only view the exact log type and environment. A workload that needs to download documents should only read the relevant object prefix.

**Identities follow the actor.** Each individual, workload, and integration has its own scope of responsibility. Do not share a single user or powerful role across all services.

**Credentials should be as short-lived as possible.** Prefer federated identities and roles with temporary tokens when supported; manage and rotate long-lived keys when their use is unavoidable.

## 8. Hands-on practice: authorizing a Spring Boot learning application

### 8.1. Requirements and design

A team is building an online learning platform on Alibaba Cloud:

- **An** and **Binh** are developers who need to view the development environment.
- **Chi** operates production and needs permissions on authorized production resources.
- A **Spring Boot** service running on ECS needs to download lessons from OSS, and must not delete documents.
- The primary account is used only for controlled high-level administrative activities.

Proposed model:

~~~mermaid
flowchart TB
    ACCT[Alibaba Cloud account]
    ACCT --> USERS[RAM users: An, Binh, Chi]
    USERS --> DEV[Group: DevReaders]
    USERS --> OPS[Group: ProdOperators]
    DEV --> DP[Policy: read-only on dev resources]
    OPS --> OP[Policy: restricted operations]
    ACCT --> ROLE[Role: LessonReaderEcsRole]
    ECS[ECS running Spring Boot] -->|"Attach instance role"| ROLE
    ROLE --> RP[Policy: oss:GetObject on lessons/*]
    RP --> OSS[(OSS bucket: edu-materials-private)]
~~~

*The diagram simplifies relationships; each user's membership must be declared explicitly. Do not grant both production and development permissions to all users if their work does not require it.*

### 8.2. Implementation steps via the RAM console

Console menu names and screens may vary by UI version; look for the RAM administration sections corresponding to **Users, Groups, Roles, and Policies**.

**Step 1 — Create human identities.** Create individual RAM users for An, Binh, and Chi if the organization uses the user model. Configure login and MFA according to organizational policy; avoid creating API AccessKeys for people who only need the console.

**Step 2 — Create groups.** Create DevReaders and ProdOperators. Assign users according to their duties and verify that no one is accidentally placed in an unnecessary privileged group.

**Step 3 — Create policies for groups.** Use custom policies restricting the environment, actions, and resources, such as permission to observe dev resources; do not use account-wide administrative permissions as the default option.

**Step 4 — Create a role for the application.** Create a role with a trust policy suitable for ECS, and attach a custom permission policy allowing only reading objects under the lessons/ prefix of the target OSS bucket.

**Step 5 — Associate the role with ECS.** Attach the instance RAM role to the right ECS instance and verify that the application can obtain temporary credentials using the mechanism supported by the SDK. Do not embed AccessKeys in application configuration.

**Step 6 — Test and observe.** Call the valid object-read API; attempt to read outside the prefix and delete an object to verify that unauthorized operations are denied; check appropriate audit/logs without logging credentials.

### 8.3. How does a Java application receive credentials?

With Java/Spring Boot code, the goal is for the Alibaba Cloud SDK to use a **credential provider** supported in the runtime environment. The provider can obtain temporary credentials from the role attached to ECS or the corresponding workload identity mechanism. Upon expiration, the provider must support refreshing the token according to the actual configuration.

~~~text
Spring Boot service
  -> Appropriate Alibaba Cloud credential provider
  -> Workload identity / role attached to ECS
  -> Temporary STS credentials
  -> OSS SDK: GetObject(bucket, key)
  -> RAM permission policy + resource controls
  -> Object content or AccessDenied
~~~

This is a **conceptual flow**, not compilable Java code. Class names and provider configuration vary by the generation of OSS/Credentials SDK in use. During implementation, choose a vendor-supported SDK and provider, enable TLS, use the appropriate endpoint, handle token expiration, and do not print the entire credentials object to logs.

### 8.4. Permission testing matrix

| Principal / session | Operation | Expected result | Why |
| --- | --- | --- | --- |
| An via group DevReaders | View designated dev resources | Allow | Has an Allow policy with the right scope |
| An via group DevReaders | Delete production resources | Deny | Not granted appropriate permissions |
| Chi via group ProdOperators | Perform operational tasks within authorized scope | Allow | Has a matching policy for the action/resource |
| ECS via LessonReaderEcsRole | Read lessons/chapter-01.pdf | Allow | Matches the action and prefix of the example policy |
| ECS via LessonReaderEcsRole | Read private/admin.csv outside the prefix | Deny | Resource is outside the granted scope |
| ECS via LessonReaderEcsRole | Delete lessons/chapter-01.pdf | Deny | Lacks DeleteObject permission |
| Untrusted principal | Assume LessonReaderEcsRole | Deny | Does not satisfy the trust policy and related conditions |

**Table conditions:** Results are deduced within the illustrative authorization model, assuming no other policies grant or block permissions, and all related conditions are satisfied. Real deployment testing must verify both RAM permissions and target service policies.

### 8.5. Troubleshooting AccessDenied errors in order

When a Spring Boot application encounters an access error calling OSS:

1. **Identify the actual principal.** Which credential provider is the application using? Is it receiving the expected role, or accidentally using an old AccessKey from environment variables?
2. **Check trust and the assume role mechanism.** Is the role attached to the instance? Is the principal allowed to assume the role? Is the token still valid?
3. **Check the action.** Does the actual API require GetObject, ListObjects, or another action?
4. **Check the resource.** Are the bucket, prefix, object key, and ARN within the granted scope?
5. **Check other permissions.** Is there an explicit Deny, a related restriction, or a bucket policy blocking access?
6. **Check region, endpoint, and data.** Connection errors, bucket name, region, or TLS issues can produce symptoms other than AccessDenied; distinguish the exact error code before fixing.
7. **Check audit logs.** Read necessary records according to security policy to confirm the principal, action, and timestamp; avoid printing secrets or tokens.

Do not resolve errors by immediately attaching a full-access policy. That action can mask the real cause and create a privilege escalation path.

## 9. Advanced security and lifecycle governance

### 9.1. Least privilege and separation of duties

A sound model should separate duties with conflicting risks:

| Job role | Permissions to grant | Permissions to avoid unless required |
| --- | --- | --- |
| Developer | View logs, deploy to dev or staging per procedure | Managing all of production and RAM |
| Operator | Modify designated production resources, read alerts | Arbitrarily modifying account-wide RAM policies |
| Auditor | Read configurations and audit records per classification | Deleting logs or modifying security configurations |
| Lesson reading service | Read OSS objects in the exact prefix | Deleting buckets, updating RAM, creating AccessKeys |

If someone must perform a privileged task, use a dedicated time-bounded elevation mechanism or a corresponding controlled workflow; do not hold permanently elevated permissions indefinitely merely for convenience.

### 9.2. Preventing privilege escalation

Permissions to manage RAM, modify trust policies, assign privileged roles, or create credentials can indirectly expand access scope. Therefore:

- Restrict who can create/modify RAM users, groups, roles, policies, and credentials.
- Review changes to policies, trust principals, and assume role permissions as sensitive security changes.
- Do not attach broad administrative policies to roles automatically assumed by workloads.
- For multi-component applications, consider dedicated roles per function rather than one shared role for all instances.
- When using CI/CD or Infrastructure as Code (IaC), keep role/policy configurations in a review workflow, control target environments, and do not commit secrets.

### 9.3. Revocation and monitoring

Permission revocation may include: detaching policies, removing users from groups, disabling accounts, revoking AccessKeys, modifying trust policies, detaching roles from resources, and applying session invalidation mechanisms as supported by the service. **Issued temporary credentials may remain valid until expiration or until blocked by effective mechanisms**, so design session durations and incident response procedures accordingly.

For monitoring, track events for creating/modifying policies, role trust, AccessKeys, anomalous logins, and critical permission changes using the audit and alerting services chosen by the organization. A service like **ActionTrail** can help record relevant API events; log scope, retention duration, and cost must be configured according to requirements.

### 9.4. Cloud authorization and application authorization do not replace each other

RAM controls access to Alibaba Cloud resources/services. If a Spring Boot API has features allowing students to view grades, view documents, or teachers to edit courses, the application **must still perform its own authentication and business authorization** at the API, service, and data layers.

For example, an ECS role has permission to download OSS objects so the backend can serve documents. That **does not mean every student is allowed to download every document**. The backend must verify which course the user belongs to before returning content or issuing a time-limited access URL according to policy.

## 10. Common misconceptions

**"A group is a type of user that multiple people log into."** False. A group organizes RAM users and policies; it does not represent login credentials.

**"A role is just a renamed user."** False. A RAM role is obtained via trust/assume role; a RAM user is a long-term identity and can be issued direct authentication methods.

**"A trust policy for ECS already grants OSS permissions."** False. The trust policy determines that ECS can assume the role; a separate permission policy determines OSS operation permissions.

**"Temporary roles do not need permission restrictions."** False. A temporary session can still cause major damage if the role has broad administrative permissions.

**"As long as there is one Allow policy, the request is guaranteed to succeed."** False. Policy conditions, Deny statements, bucket configurations, or other service controls may apply.

**"Every RAM user must have an AccessKey."** False. For users who only need the console or use federation, creating unnecessary API keys increases risk.

**"An application in the same VPC can automatically read OSS or RDS."** False. Network connectivity and IAM/authorization address different requirements; both network security and resource permissions must be satisfied simultaneously.

## 11. Deployment checklist and review questions

Before putting RAM configurations into a real environment:

- [ ] All users, applications, services, and accounts requiring access have been fully identified.
- [ ] The primary Alibaba Cloud account is not used for routine daily operations.
- [ ] RAM users have appropriate authentication, MFA where applicable, and no redundant AccessKeys.
- [ ] RAM groups reflect job functions and have memberships reviewed periodically.
- [ ] RAM roles have clear trust principals, and only necessary workloads/principals can assume them.
- [ ] Permission policies restrict Action, Resource, and Condition according to actual needs.
- [ ] No wildcard permissions or broad administrative policies remain without justification.
- [ ] Applications use temporary credentials where supported, and handle refresh securely.
- [ ] At least one action that must be allowed and one action that must be denied have been tested.
- [ ] Procedures exist for provisioning, changing, revoking, auditing, and responding to credential exposure.
- [ ] OSS/RDS access permissions and Spring Boot business authorization are tested separately.

**Self-assessment questions**

1. How do RAM user, RAM group, and RAM role differ in how they authenticate and receive permissions?
2. If 20 developers all need to read dev logs, how does a group reduce administrative effort?
3. Why should a Spring Boot application running on ECS consider an instance RAM role instead of a fixed AccessKey?
4. What two different questions do a trust policy and a permission policy answer? Why are both needed?
5. If a role only has **oss:GetObject** permission for the **lessons/** path, can the application delete objects in that path? Why?
6. A principal has permission to assume a role, but the role lacks the desired OSS permission. What behavior should occur when calling OSS?
7. Why is granting a document-reading RAM role to the backend insufficient to authorize students at the Spring Boot layer?
8. When encountering an AccessDenied error, why is granting full permissions not the first troubleshooting step?

**Answer hints**

1. A user is a long-term identity; a group aggregates users and policies; a role is used after being assumed via a trusted mechanism with an appropriate session.
2. Attach the policy once to the group and manage membership; reduces inconsistent individual policy attachments.
3. Limits storing long-term keys, isolates permissions by workload, and uses time-bounded credentials.
4. Trust defines who can assume the role; permission defines what the role can do.
5. No. GetObject only allows reading objects within that scope; DeleteObject is a separate permission.
6. STS can issue the corresponding role session, but the OSS API will deny the unpermitted action.
7. RAM authorizes cloud resources, whereas business logic must determine which student is allowed to retrieve which document.
8. It is necessary to identify the exact principal, action, resource, trust, policies, and actual error to preserve the principle of least privilege.

Once **RAM user, RAM group, and RAM role** are properly distinguished, learners have the foundation to protect Alibaba Cloud resources, organize operational personnel, assign identities to applications, manage permissions across VPC/ECS/OSS, and expand into container security, serverless, monitoring, and cost control.
