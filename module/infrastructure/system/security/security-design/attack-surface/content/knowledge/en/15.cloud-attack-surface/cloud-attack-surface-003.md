# IAM Role

Cloud infrastructure uses identities to determine who or what component is requesting an action, and uses permissions to decide whether that action is allowed. A workload may need to read object storage, a service may need to query a database, a pipeline may need to deploy an application, or an administrator may need to operate resources. If every component uses long-lived credentials with broad permissions, an incident in one place can open access paths to many other resources.

An **IAM role** is an identity or set of permissions that can be assumed by an eligible principal for a specific duration or context. On many cloud platforms, roles are used to grant temporary permissions to users, workloads, or services without distributing a long-lived credential to each component. Specific implementations vary across providers, but the core concepts include principal, trust relationship, permission policy, assumption conditions, session, and resource scope.

IAM roles are a critical part of the cloud attack surface. A misconfigured role can allow inappropriate principals to gain permissions, allow workloads to access resources beyond their need, or create privilege escalation paths from a low-sensitivity service to an administrative account. Therefore, roles must be managed as security assets: with owners, purposes, trust boundaries, least privilege, lifecycles, evidence, and periodic testing.

## 1. Role of IAM roles in cloud identity

IAM (Identity and Access Management) manages identities, authentication, permissions, and resource access policies. A role is a representation of permissions that can be used by multiple types of principals according to a trust policy or corresponding authorization mechanism.

Common components:

- **Principal:** a user, group, service account, workload, application, cloud account, or service requesting access.
- **Role:** an identity or set of permissions assumed within a specific context.
- **Trust relationship:** rules defining which principals or identity sources are allowed to assume or use the role.
- **Permission policy:** rules defining which actions the role is allowed or denied to perform on resources.
- **Session:** an active period of using a role, typically time-bounded and potentially carrying context or claims.
- **Resource policy:** a policy attached directly to a resource specifying which principals can access it.
- **Condition:** additional constraints such as audience, source identity, network, time, tags, or authentication level.

Do not conflate trust policies and permission policies into a single concept. The trust policy determines who can assume the role; the permission policy determines what the role can do once assumed. Both must be inspected.

### 1.1. How roles differ from users and service accounts

A user typically represents a person or human identity. A service account or workload identity represents an application, process, or service. A role typically describes the permissions that a principal can obtain in a given context.

A user may be allowed to assume an administrative role for a short period. A workload may obtain a role to read a bucket. A pipeline may obtain a role to deploy into a specific environment.

Names and models differ across cloud providers. One platform may call a workload identity a managed identity or service account; another uses role assumption or federated identity. When designing, focus on principals, trust, permissions, lifetime, and resources rather than relying solely on product names.

### 1.2. A role does not prove identity on its own

A request carrying a role name or a claim with a specific value is not sufficient to prove the request is authorized. The system must verify credentials, issuer, audience, signature, or the appropriate authentication mechanism; only then should it apply policies to determine permissions.

Do not use role names, environment variables, or client-supplied headers as authorization evidence. Identity must come from a trusted authentication source and be bound to the proper workload or user.

## 2. Role usage lifecycle

A role usage flow typically includes the following steps:

~~~mermaid
sequenceDiagram
  participant P as Principal
  participant I as Identity / STS
  participant T as Trust policy
  participant R as Role permissions
  participant S as Cloud service
  P->>I: Request to assume role
  I->>T: Check principal and trust conditions
  T-->>I: Allow or deny
  I->>I: Create time-bounded session credentials
  I-->>P: Issue credentials/session
  P->>S: Call API using session credentials
  S->>R: Evaluate permission policy
  R-->>S: Allow or deny
  S-->>P: Return result
~~~

Specific flows may use token exchange, federation, service account binding, managed identities, or provider-specific mechanisms. Regardless of implementation, inspect both the role assumption step and the permission usage step.

### 2.1. Role sessions

A role session is the period during which a principal exercises the role's permissions. A session may carry a duration, source identity, session name, tags, audience, or claims. These attributes help constrain and trace permissions.

Session duration should match the task. Sensitive administrative sessions should be short and may require step-up authentication. Workloads may need automatic session refresh, but refreshing must continue to verify identity and trust conditions.

### 2.2. Temporary credentials

Temporary credentials reduce risk compared to long-lived secrets embedded in source code or images. However, temporary credentials can still be stolen and used until they expire or are revoked via supported mechanisms.

Protect:

- Where credentials are issued and stored in processes.
- Read permissions on memory, temporary files, and process environments.
- Logs, crash dumps, and telemetry.
- Communication with token services or metadata endpoints.
- Refresh mechanisms and credential lifetimes.
- Response procedures when credentials leak.

## 3. Trust policies and permission policies

These two policy layers answer two distinct questions.

| Policy | Question | Example |
|---|---|---|
| Trust policy | Which principals are allowed to assume the role? | Workload identity from a specified cluster and namespace |
| Permission policy | What can the role do? | Read objects only in a specific bucket |
| Resource policy | Who can access this resource? | A specific role allowed to read a queue |
| Boundary/guardrail | What are the maximum permissions or restricted actions? | Prevent the role from creating administrative principals |
| Session condition | What conditions must the session satisfy? | Specific audience, source identity, or duration |

An overly broad trust policy can allow unwanted principals to assume the role. An overly broad permission policy turns the role into an access point to many resources. A flawed resource policy can open permissions directly and produce outcomes different from what identity policies intended.

### 3.1. Trust relationships

Trust relationships define accepted identity sources. Examine:

- Which principals or accounts are permitted.
- Which issuers are trusted.
- Which audiences or subjects are accepted.
- Which namespaces, service accounts, or workloads are bound.
- MFA or authentication context conditions for users.
- Which source identities or session tags are passed.
- Maximum session duration.
- Whether role chaining or delegation is allowed.

Do not trust an entire account, tenant, or issuer if only one specific workload needs the role. Constrain trust by principal, subject, audience, and conditions appropriate to the platform.

### 3.2. Permission policies

Permission policies define actions, resources, and conditions. A sound policy grants only the actions needed on the right resources and within the right context.

Illustrative YAML showing an abstract policy:

~~~yaml
role: invoice-reader
permissions:
  allow:
    - action: object.read
      resource: storage://invoice-approved/*
      conditions:
        tenant: from_verified_identity
  deny:
    - action: object.delete
      resource: "*"
    - action: iam.change_policy
      resource: "*"
session:
  max_duration_minutes: 30
owner: finance-platform
~~~

This is a conceptual example, not the policy syntax of a specific cloud provider. Actual policies must use the official language and semantics of the platform.

### 3.3. Allow and explicit deny

In many IAM systems, effective permissions are computed from multiple policies, resource policies, boundaries, organization guardrails, and conditions. How allow/deny combine varies by provider and policy type.

Do not assume an allow policy always takes effect or that a deny placed anywhere carries identical semantics across all services. Understand the platform's evaluation model, test policies, and inspect exceptions.

## 4. Common role types

### 4.1. Human access roles

Roles for users or operations teams, such as reading logs, supporting customers, administering databases, or deploying to production.

Recommendations:

- Use federation or SSO where appropriate.
- Require MFA for sensitive permissions.
- Separate read roles from modification roles.
- Use just-in-time or time-bound access.
- Record source identity and usage justification.
- Review memberships and remove permissions when users change roles or leave the organization.

### 4.2. Workload roles

Roles for applications, containers, functions, VMs, or jobs. Workload roles should be bound to dedicated workload identities rather than sharing one broad role across multiple services.

For example, an image processor only needs to read a job's input object and write thumbnail outputs. It does not need permissions to read customer databases or modify IAM.

### 4.3. Deployment roles

Roles for CI/CD or deployment agents. These roles can modify production resources, so they must be constrained by repository, branch, workflow, environment, artifact provenance, and deployment scope.

Do not grant an account-wide administrative role to every pipeline. Separate build, artifact publishing, and deployment; each stage should hold only necessary permissions.

### 4.4. Cross-account or cross-project roles

A principal from another account/project/tenant can assume a role or be granted access via a resource policy. This is a trust boundary between administrative domains.

Define the source account, specific principal, purpose, target resources, duration, and revocation method. Avoid wildcard accounts or organization-wide trust unless required.

### 4.5. Service-linked and provider-managed roles

Some cloud services create roles or principals to execute management tasks. Do not delete or modify these roles without understanding dependencies. However, inventory them, inspect their permissions, trust service principals, and confirm which services are permitted to use them.

## 5. Workload identity and federation

Workload identity enables applications to obtain an identity without embedding long-lived secrets. Federation enables an identity provider to issue tokens that the cloud provider verifies to grant a session or permissions.

### 5.1. Common models

- VMs or instances obtain a role via an instance-attached identity.
- Containers obtain an identity by service account or workload binding.
- Kubernetes workloads use OIDC federation to exchange service account tokens for cloud credentials.
- CI/CD uses OIDC tokens to assume short-lived deployment roles.
- Service-to-service uses managed identities or token exchange.

### 5.2. Verifying claims

When using federation, verify:

- The issuer is accurate and trusted.
- The audience matches the service receiving the token.
- The subject is constrained to the required workload, repository, or service account.
- The token has a valid lifetime and signature.
- Claims regarding namespace, branch, environment, or workflow cannot be spoofed by out-of-scope principals.
- Tokens are not accepted by roles other than their intended issuance purpose.

Checking only the issuer is insufficient if one issuer serves multiple workloads. A trust policy must bind both audience and subject or equivalent conditions.

### 5.3. CI/CD federation

Pipelines often run code from repositories, branches, or pull requests. If role trust is overly broad, untrusted code can obtain production credentials.

Controls:

- Restrict repository, branch, tag, or workflow identity.
- Isolate pull requests from forks away from jobs with production permissions.
- Use protected environments and deployment approvals.
- Constrain audience and token lifetimes.
- Separate build, publish, and deploy roles.
- Prevent pipelines from modifying trust policies or granting broader roles to themselves.
- Audit workflows, runners, and federation configuration changes.

## 6. Least privilege and permission design

Least privilege is the principle of granting only the minimum permissions necessary for a task, within the required scope and duration.

### 6.1. Narrowing actions and resources

Instead of granting permissions to manage all storage, a role should only have object-read actions and only on the required bucket/prefix. Instead of granting IAM administration permissions, a pipeline should only update resources belonging to the stack it deploys.

Check:

- Does the action require write or delete permissions?
- Can the resource be specified explicitly?
- Are conditions available by tenant, tag, region, or environment?
- Is list-all-resources granted when only one object is needed?
- Can roles be split by task?

### 6.2. Avoiding broad wildcards

Wildcard actions or resources can open permissions beyond need. A role may initially serve one service and later be reused for another, silently expanding its permission scope.

If a wildcard is unavoidable, document the rationale, constrain it with conditions or guardrails, and assign an owner and review deadline.

### 6.3. Separating read, write, and admin

Separating permissions limits impact when credentials leak:

- Read-only roles for observation and investigation.
- Application roles for business operations.
- Deployment roles for releases.
- Admin roles for privileged configuration changes.
- Break-glass roles for monitored emergency situations.

Do not grant admin permissions merely to resolve an application access error. Identify the exact missing action and grant the appropriate permission.

### 6.4. Resource and tag-based permissions

ABAC (Attribute-Based Access Control) can use tags or attributes on principals and resources to make authorization decisions. For example, a workload only accesses resources with matching environment and owner tags.

Tags are only useful if tag creation and modification are protected. If a principal can assign itself tags used in permission conditions, it can expand its own access scope. Identify who can modify tags and verify integrity controls.

## 7. Privilege escalation and attack paths

IAM roles can create privilege escalation paths when a principal has permissions to modify policies, create principals, attach roles, or pass permissions to other workloads.

### 7.1. Risk patterns

- A principal can edit a trust policy to assume a stronger role.
- A principal can attach broad permission policies to another role.
- A principal can create access keys or long-lived credentials for a privileged principal.
- A principal can create a workload and attach a powerful role to it.
- A principal can pass a role to a service or job they control.
- A principal can modify a pipeline to execute code under a deployment role.
- A principal can alter a resource policy to grant direct access.
- A principal can modify tags or attributes used in ABAC.
- A principal can create or edit federation providers and claims mappings.

### 7.2. Sensitive permissions to review

Exact action names vary by cloud provider, but commonly sensitive permission groups include:

- Creating, modifying, or deleting roles.
- Modifying trust relationships or federation configurations.
- Attaching, replacing, or deleting permission policies.
- Creating access keys or credentials for other principals.
- Attaching roles to VMs, functions, containers, or services.
- Passing roles to other services or allowing services to assume roles.
- Modifying organization policies, permission boundaries, or guardrails.
- Changing resource policies, key policies, or secret policies.
- Modifying pipelines, runners, or deployment workflows.

A permission that appears to only manage workloads can become a path to high privileges if the principal can attach strong roles to workloads they control.

### 7.3. Attack path analysis

~~~mermaid
flowchart LR
  low["Low-privilege principal"] --> deploy["Permission to modify workload"]
  deploy --> attach["Attach privileged role"]
  attach --> session["Workload receives credentials"]
  session --> admin["Access administrative resources"]
  admin --> data["Read or modify critical data"]
~~~

When evaluating a role, do not inspect only its direct permissions. Look for principals that can alter code, configurations, trusts, tags, or workloads to cause the role to be used differently.

### 7.4. Preventing escalation

- Separate permissions to modify workloads from permissions to attach privileged roles.
- Restrict attachable roles via allowlists.
- Use permission boundaries or organization guardrails where supported by the platform.
- Block trust and policy modifications from routine workloads.
- Separate IAM administration from application administration.
- Protect pipelines and artifact provenance.
- Alert when a role has permissions to create principals or alter policies.
- Review paths from low privilege to high privilege, not just individual role policies.

## 8. Cross-account and cross-project trust

Cross-account access allows a principal from one administrative domain to access resources in another. This is common for multi-account organizations, vendors, shared services, and segmented workloads.

### 8.1. Risks of overly broad trust

Trusting an entire account or organization can permit more principals than intended. If the source account is compromised, the target role can become a lateral movement path.

### 8.2. Designing bounded trust

- Specify exact accounts or principals.
- Restrict source identities or external identifiers where appropriate.
- Use audience and subject conditions for federation.
- Limit role session duration.
- Constrain permissions at the target resources.
- Keep resource policies and identity policies consistent.
- Record owners in both source and target accounts.
- Maintain a process to terminate trust when a partner or workload is no longer needed.

An external ID or equivalent condition can help prevent the confused deputy problem in certain third-party service models. It does not replace principal verification and permission restriction.

### 8.3. Confused deputy

A confused deputy occurs when a high-privilege service is tricked by another principal into performing an action on that principal's behalf without properly checking the request source or intent. The service may be trusted to assume a role, but overly broad trust allows another tenant or customer to exploit the service's permissions.

Controls:

- Bind trust to the customer's or partner's specific account/principal.
- Use an external identifier or verified request context.
- Verify resource owner and tenant on every operation.
- Do not allow a service to exercise its permissions on resources arbitrarily chosen by callers.
- Record source identity for traceability.

## 9. Roles across cloud platforms

Providers have different terminology and models. The following examples aid comparison; syntax and semantics should not be assumed identical.

### 9.1. AWS

In AWS IAM, a role has a trust policy defining which principals can assume the role and permission policies defining the role's permissions. STS can issue temporary security credentials. Related concepts include instance profiles, service roles, cross-account roles, web identity federation, session policies, permissions boundaries, and service control policies.

Points to review:

- Trust principals and conditions.
- Assume-role or pass-role actions.
- Policy attachments and resource ARNs.
- Session duration and source identity.
- Instance profile or service role bindings.
- SCPs, permission boundaries, and resource policies.

### 9.2. Microsoft Azure

Azure uses Microsoft Entra identities, managed identities, service principals, and Azure role-based access control (Azure RBAC). Concepts close to roles include role definitions, role assignments, scopes, and managed identities.

Points to review:

- Principals assigned roles.
- Role definitions and actions/dataActions.
- Assignment scopes: management group, subscription, resource group, or resource.
- Managed identities attached to workloads.
- Permissions to create role assignments or modify role definitions.
- Federated credentials and workload identity trusts.

### 9.3. Google Cloud

Google Cloud uses IAM principals, service accounts, roles, and policy bindings. Workloads can use service accounts, service account impersonation, or Workload Identity Federation.

Points to review:

- Principals and bindings.
- Predefined or custom roles.
- Scope and resource hierarchy.
- Permissions for `actAs`, impersonation, or creating service account keys.
- Workload Identity Federation providers and attribute conditions.
- Service accounts attached to workloads.

### 9.4. Comparison principles

When working multi-cloud, establish a unified model:

| Attribute | Question to answer |
|---|---|
| Principal | Who or which workload receives permissions? |
| Trust | Which identity source is trusted? |
| Permission | Which actions can be performed? |
| Scope | Which account, project, subscription, or resource do permissions apply to? |
| Session | How long are credentials valid? |
| Delegation | To whom can the principal grant or pass permissions? |
| Guardrail | Which mechanism caps maximum permissions? |
| Audit | Which events record role assumption and permission usage? |

Do not copy policies between providers merely by renaming actions. Map semantics and test actual outcomes on each platform.

## 10. Credentials, metadata services, and role bindings

Workloads typically retrieve temporary credentials via a metadata service, agent, or token exchange endpoint. This is a sensitive point because any process able to access the credentials can exercise the workload's permissions.

### 10.1. Instance metadata

VMs or instances can query the metadata endpoint to obtain configuration info or credentials attached to the instance. If an application has an SSRF vulnerability or an unrestricted proxy, an attacker may attempt to reach metadata and retrieve credentials.

Controls:

- Use platform-recommended metadata protections, such as requiring session tokens or safer versions.
- Restrict metadata access from workloads that do not require it.
- Block SSRF and access to link-local metadata endpoints at the egress layer.
- Do not let untrusted containers share node-level permissions.
- Use dedicated workload identities rather than broad node roles.
- Monitor abnormal metadata access.

### 10.2. Containers and Kubernetes

Do not attach a broad role to an entire node if each pod only needs narrow permissions. Use dedicated service accounts or workload identities per application, namespace, and environment.

Review:

- Which pods mount service account tokens?
- Do tokens have appropriate audiences and subjects?
- Who can create pods with privileged service accounts?
- Who can exec into pods or edit deployments?
- Can node roles be used from inside containers?
- Can workloads retrieve credentials from node metadata?
- Do namespaces and admission policies restrict bindings?

### 10.3. Token theft and credential exposure

Credentials can leak via environment variables, files, debug endpoints, logs, crash dumps, images, or memory. If a role has broad permissions, a longer credential lifetime enlarges the abuse window.

Reduce risk with short sessions, least privilege, secure storage, not logging tokens, rotation/revocation, and auditing activity after suspected exposure.

## 11. Administrative privileges and break-glass roles

Administrative roles can alter IAM, networks, logging, keys, data stores, and workloads. They must be protected far more strictly than business roles.

### 11.1. Privileged roles

- Grant only to teams and users with clear duties.
- Require MFA or phishing-resistant authentication where appropriate.
- Use just-in-time access and short durations.
- Separate read, modification, and approval permissions.
- Record rationale, ticket, or incident ID upon assuming the role.
- Alert on after-hours or out-of-baseline usage.
- Periodically review memberships and permissions.

### 11.2. Break-glass access

A break-glass role is an emergency access mechanism when normal authentication or operational paths are unavailable. Requirements:

- Define permitted usage scenarios.
- Protect credentials and access channels.
- Require approval or dual control where possible.
- Log independently and alert immediately upon use.
- Restrict duration and permissions.
- Periodically test credentials, procedures, and recovery capability.
- Review after every usage.

Do not let break-glass become a routinely used administrative account or an unmonitored exception.

## 12. Role inventory and access review

An organization cannot manage least privilege without knowing which roles exist, who can assume them, and what resources they can access.

### 12.1. Inventory fields

| Field | Purpose |
|---|---|
| Role ID / name | Role identifier |
| Provider/account/project | Platform and administrative domain |
| Role type | Human, workload, deployment, cross-account, or managed |
| Owner | Responsible team |
| Business purpose | Reason for existence |
| Trusted principals | Permitted principals or federation sources |
| Trust conditions | Issuer, subject, audience, MFA, source identity |
| Permission policies | Actions, resources, and conditions |
| Resource scope | Account, project, subscription, or resource |
| Sensitive actions | IAM, key, network, data, or deployment actions |
| Session duration | Maximum lifetime |
| Credential source | STS, managed identity, federation, or other |
| Delegation path | Principals able to attach/pass the role |
| Guardrails | Boundaries, organization policies, and deny rules |
| Last used | Most recent usage |
| Last reviewed | Review date |
| Evidence | Policy exports, audit logs, and test results |

Do not store access tokens, secrets, or private keys in the inventory. Store metadata and secure references to credential management systems.

### 12.2. Access review

Reviews should ask:

- Does the role still serve a business purpose?
- Is the owner still accurate?
- Which principals actually use the role?
- Is the trust policy broader than necessary?
- Are there unused or unnecessary permissions?
- Are there permissions that could lead to privilege escalation?
- Are there duplicate roles or roles without owners?
- Is session duration appropriate?
- Are there unexpected resource policies or policy attachments?
- Does the role need to be revoked or split?

Do not remove permissions based solely on a period of non-use if there are periodic or emergency tasks. Verify with the owner and operational schedule before making changes.

## 13. Logging and anomaly detection

IAM audit logs identify who assumed a role, modified policies, or exercised permissions to access resources.

### 13.1. Events to monitor

- Role assumption, token exchange, or impersonation.
- Role creation, deletion, and trust policy changes.
- Attaching/detaching or editing permission policies.
- Role assignments, service account bindings, and delegation.
- Access key or service account key creation.
- Changes to permission boundaries or organization guardrails.
- Resource policy and key policy changes.
- Usage of privileged roles.
- Abnormal access to metadata services or token endpoints.
- Changes to pipelines or federation providers.

### 13.2. Context to record

- Source principal and target role.
- Account/project/subscription and resource.
- Source identity, session name, and audience.
- Timestamp, source address, and user agent if available.
- Action called and allow/deny outcome.
- Changed policy or configuration.
- Correlation ID, deployment revision, or ticket.

Logs must be protected against unauthorized modification/deletion, centralized with restricted access, and retained appropriately. Avoid logging raw credentials or tokens.

### 13.3. Alert signals

- New roles with administrative permissions or broad wildcards.
- Trust policy changes adding new principals or issuers.
- A workload assuming a role it has never used before.
- A role assumed from an unusual account, region, or network.
- Creation of long-lived keys for service accounts.
- A role used to modify IAM or logging.
- A principal gaining permission to attach roles to privileged workloads.
- Unusual increases in session duration.
- A role accessing resources outside its business scope.

Correlate audit events with cloud asset inventories, deployment history, network flows, and workload identities to identify attack paths.

## 14. Process for designing and deploying IAM roles

### Step 1: Define the task

Specify who or which workload the role serves, which actions, and which resources. Avoid creating roles just to make a failing request work.

### Step 2: Select principal and identity source

Choose user federation, managed identity, service account, or appropriate workload identity. Avoid long-lived secrets if temporary credential mechanisms exist.

### Step 3: Design the trust policy

Constrain principals, issuers, audiences, subjects, and session conditions. Determine whether delegation and role chaining are necessary.

### Step 4: Design the permission policy

List actions, resources, and conditions. Start from minimal permissions; add permissions based on evidenced need. Identify sensitive permissions and escalation paths.

### Step 5: Apply guardrails

Use appropriate organization policies, permission boundaries, resource policies, or deny rules to cap maximum permissions and block dangerous changes.

### Step 6: Test

Verify authorized and unauthorized principals assuming the role; verify allowed and denied actions; verify delegation, cross-account, session expiry, and resource scope.

### Step 7: Deploy and monitor

Deploy per environment, enable auditing, alert on policy changes, and track actual permissions used.

### Step 8: Review and decommission

Periodically review roles, remove unneeded principals, revoke trusts and credentials, and delete roles when dependencies end.

## 15. Controlled IAM role testing

Test only accounts, projects, subscriptions, roles, and resources approved by the organization. Prioritize policy simulators, test accounts, and test principals. Do not attempt unauthorized privilege escalation in production.

### 15.1. Testing matrix

| Category | Scenario | Expected outcome |
|---|---|---|
| Trust allow | Authorized principal requests role | Receives session matching policy |
| Trust deny | Out-of-scope principal requests role | Denied |
| Audience | Token has wrong audience | Cannot assume role |
| Subject | Incorrect workload or repository | Cannot assume role |
| Permission allow | Role performs needed action on right resource | Allowed |
| Permission deny | Role performs action outside its duty | Denied |
| Resource scope | Role accesses out-of-scope resource | Denied |
| Session expiry | Using credentials after expiration | Rejected |
| Delegation | Principal attempts to attach privileged role | Blocked if unauthorized |
| Policy change | Workload attempts to edit trust/permission policy | Denied and audited |
| Cross-account | Principal from unauthorized account | Cannot assume or access |
| ABAC tag | Principal modifies tag to gain permissions | Cannot bypass policy |
| Metadata | Workload without permission attempts to access node credentials | Blocked |
| Key creation | Creating long-lived credentials outside policy | Blocked or alerted |
| Audit | Role assumption and policy changes | Full traceable events generated |

### 15.2. Attack path testing

Map paths from low-privilege principals to sensitive resources. Identify each required step: modifying a workload, attaching a role, altering trust, fetching credentials, invoking actions, or changing a resource policy. Check which policy, separation of duties, or guardrail blocks each edge.

### 15.3. Post-change testing

After modifying trust or permission policies, re-run both allow and deny tests. A policy change can inadvertently grant new permissions or break legitimate tasks. Save the policy version, test results, and approver.

## 16. Responding to IAM role abuse

When unauthorized role assumption or usage is detected:

1. Identify the source principal, target role, session, and timestamp.
2. Identify the credential source and workload using the role.
3. Revoke or invalidate trusts/credentials using platform mechanisms.
4. Block compromised principals or workloads if needed.
5. Inspect executed actions and accessed resources.
6. Look for changes to IAM, resource policies, keys, networks, logging, and pipelines.
7. Identify other roles that could be reached via delegation or trust chains.
8. Preserve audit logs and policy snapshots.
9. Revoke keys or secrets showing signs of exposure.
10. Restore policies from verified versions and re-test.
11. Review data read, modified, or deleted.
12. Update inventory, attack paths, and preventive controls.

Do not simply delete the suspected role while ignoring a workload or principal that can recreate the role, alter trust, or acquire new credentials.

## 17. Common mistakes

- **Trusting an entire account or tenant:** unnecessary principals can assume the role.
- **Confusing trust with permissions:** a role may be assumed legitimately while internal permissions are overly broad, or vice versa.
- **Using wildcard actions/resources:** opens a permission scope larger than the task.
- **Sharing one role across multiple workloads:** one leaked credential impacts multiple systems.
- **Granting administrative roles to pipelines:** build code or workflows can modify the entire environment.
- **Allowing workloads to modify role policies:** creates privilege escalation paths.
- **Failing to control pass/attach/impersonate:** principals can attach strong roles to workloads they control.
- **Using long-lived credentials:** lengthens the abuse window if secrets leak.
- **Ignoring resource policies:** permissions can be granted directly outside identity policies.
- **Not verifying federation claims:** tokens from a valid issuer may have inappropriate subjects or audiences.
- **Treating tags as trusted data:** principals may modify attributes used in ABAC.
- **Not auditing role assumptions:** makes it hard to identify who used permissions and from where.
- **Failing to decommission trusts:** retired partners or workloads can still assume roles.

## 18. Design and operations checklist

Before promoting a role to production, check:

- [ ] Role has a clear business purpose and owner.
- [ ] Principals are explicitly specified.
- [ ] Trust policy constrains account, issuer, subject, audience, and required conditions.
- [ ] Permission policy constrains actions, resources, and conditions.
- [ ] Wildcards have justification, constraints, and a review deadline.
- [ ] Roles are separated by workload and task.
- [ ] Workload identities or temporary credentials are prioritized.
- [ ] Session duration matches sensitivity level.
- [ ] MFA or step-up authentication is enforced for sensitive user roles.
- [ ] Permissions to create/edit roles, trusts, policies, and credentials are restricted.
- [ ] Guardrails exist to prevent privilege escalation.
- [ ] Cross-account trusts have owners on both sides.
- [ ] Metadata services and token endpoints are protected.
- [ ] CI/CD roles constrain repository, branch, workflow, and environment.
- [ ] Resource policies and policy evaluation are inspected together.
- [ ] Audit logs record role assumption, policy changes, and sensitive actions.
- [ ] Access review and decommission processes are in place.
- [ ] Allow/deny and attack path testing are conducted in authorized environments.
- [ ] Response procedures exist for credential or role abuse.

## 19. Practical example: roles for an invoice processing service

Suppose a cloud platform has a service that receives invoices, processes PDFs, and saves results to object storage. The parser worker only needs to read one input file and write one result file.

### 19.1. Role separation

| Role | Principal | Required permissions |
|---|---|---|
| invoice-ingest | API ingestion service | Write objects to quarantine per tenant |
| invoice-parser | Parser worker | Read job object and write output to temporary area |
| invoice-approval | Approval service | Read results and transition status to approved |
| invoice-download | Download service | Read approved objects after verifying user permissions |
| invoice-deploy | CI/CD workload | Deploy service in approved environments |

### 19.2. Trust and permissions

- Each role trusts only its corresponding workload identity.
- Parser worker does not receive node roles or permission to read the entire bucket.
- Parser role cannot modify IAM, secrets, networks, or policies.
- Ingestion only writes to quarantine; it cannot self-approve documents.
- Approval service lacks production deployment permissions.
- Deployment role trusts only approved workflows/repositories/environments.
- Session credentials have appropriate lifetimes and are not logged.

### 19.3. Testing

- Other workloads cannot assume the `invoice-parser` role.
- Parser worker cannot read objects belonging to another tenant.
- Parser cannot delete originals or mark documents as approved.
- Ingestion service cannot read approved data if unneeded.
- Pipelines from untrusted pull requests cannot assume the `invoice-deploy` role.
- Parser cannot alter trust policies or create access keys.
- Audit logs capture source principal, role, session, and action.

This example demonstrates that roles should reflect the specific duty and trust boundary of each workload. Separating roles helps contain impact if one component is compromised.

## 20. Self-check

1. How does a trust policy differ from a permission policy?
2. Why do temporary role credentials still need protection?
3. Which claims need to be constrained when using workload identity federation?
4. How can permissions to attach roles to workloads create attack paths?
5. How does the confused deputy problem arise in cross-account models?
6. Why must resource policies be analyzed alongside identity policies?
7. Which permissions can lead to privilege escalation?
8. How do you verify a role holds only the minimum required permissions?

An IAM role is the junction between identities, permissions, and cloud resources. A secure design explicitly identifies allowed principals, limits permissions by action and resource, uses temporary credentials, protects federation and metadata, prevents dangerous delegation, and monitors usage and policy changes. Inventories, access reviews, and attack path testing help uncover over-privileged roles or stale trust relationships before they become entry paths into the cloud environment.
