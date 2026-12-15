# Cloud workload authentication

## 1. Workloads also need identities, but do not log in like humans

Cloud workload authentication is the process by which an application, virtual machine, container, serverless function, or automated job proves its identity when accessing another service. For example, a reconciliation job needs to read data from object storage, a service needs to retrieve database credentials from a vault, or a pipeline needs to update deployment configuration.

In PAM, these identities can exercise very powerful permissions even though no human clicks a login button. Therefore, it is necessary to know which workload is calling, who is accountable, where the evidence was issued from, which permissions are used, and how access can be terminated.

Do not solve that need by taking an administrator's account and storing their password or MFA codes inside the application. Human interactive authentication and workload authentication follow different models. The person managing a workload identity may need MFA and approval when changing policies; the running workload needs an automated mechanism suited to the platform.

The design goal is to reduce distribution of long-lived secrets, verify the right subject, and grant sufficient permissions for the task. However, short-lived credentials or managed identities do not automatically guarantee least privilege: a properly authenticated workload may still hold overly broad permissions.

This lesson belongs to the Authentication chapter. The flows and illustrative data below describe how to combine workload identities with PAM, JIT/JEA, vaults, credential lifecycles, and audit evidence; they are not configurations to apply verbatim across every cloud.

## 2. Separating identity, evidence, and effective permissions

| Component | Question | Example |
|---|---|---|
| Logical workload | Which service or task is this? | Payment reconciliation service |
| Runtime instance | Which run or instance is executing? | Specific job run, pod, or VM instance |
| Identity principal | By which identifier does the system recognize the subject? | Managed identity, service account, federated principal |
| Authentication evidence | How does the subject prove association with the identity? | Token, temporary credentials, certificate and private key |
| Permissions | Which actions may the subject take on which targets? | Reading a set of objects or using a vault profile |
| Owner | Who is accountable for the identity and its impact? | Service operations team and resource owner |

One workload may have many instances sharing the same logical identity. When distinguishing individual runs is necessary for investigation or scoping permissions, additional evidence binding the instance, deployment, or job run is required.

A pod name, environment label, or service-name string self-sent in an HTTP header does not prove identity. Those values can inform decisions only when originating from a trusted source and bound to verified evidence.

Also distinguish the source identity from the target identity used after an exchange or delegation step. Audits recording only the target service account name may be insufficient to tell which external workload received credentials.

## 3. Common models

### 3.1. Cloud-platform-managed identities

Applications obtain evidence or credentials via a mechanism attaching an identity to an execution resource. This reduces the need to distribute a long-lived secret per deployment.

For example, Azure managed identities allow applications to obtain Microsoft Entra tokens without managing credentials for that identity themselves. System-assigned identities tie lifecycle to the resource; user-assigned identities are managed separately and can be attached to multiple resources. [Microsoft — Managed identities for Azure resources](https://learn.microsoft.com/en-us/entra/identity/managed-identities-azure-resources/overview)

In PAM design, define the boundary of identity attachment. If multiple applications run on the same resource sharing the same ability to fetch credentials, that identity's permissions can become shared across more applications than intended.

Who is permitted to attach a powerful identity to compute is itself a privileged right. Someone without direct permission to read data who can run code under an identity allowed to read can still create an indirect access path.

### 3.2. Federation from external identities

A platform receives evidence from an issuer with an established trust relationship, verifies it, and maps the subject to permissions in the target environment. Federation is useful when workloads run in another cloud, private infrastructure, or CI/CD systems.

Google Cloud Workload Identity Federation supports access using federated identities instead of service account keys. Permissions can be granted directly to federated principals or use service account impersonation depending on integration. [Google Cloud — Workload Identity Federation](https://docs.cloud.google.com/iam/docs/workload-identity-federation)

Federation does not mean trusting any token signed by a well-known provider. The trust relationship must specify the accepted set of subjects, token purpose, and permission mapping.

### 3.3. Temporary credentials for cloud APIs

AWS STS provides temporary security credentials used in role and federation models. Credentials have an expiration and do not need to be embedded like a long-lived access key in the application. [AWS — Temporary security credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_temp.html)

Not every cloud credential is a JWT to attach directly to an HTTP bearer header. Depending on the system, a client may use an access token, a set of temporary credentials to sign requests, or a certificate and private key. Use the exact protocol and corresponding client components.

In a PAM model, issuing temporary credentials still requires binding to source identity, permission scope, and lifetime. A short-lived credential set that grants administrative rights over an entire account still carries major impact during that window.

### 3.4. Cryptographic identity between workloads

An internal service system may use certificates or tokens to prove identity to other services. SPIFFE describes SVIDs containing a workload identity as cryptographically verifiable documents, in formats such as X.509 or JWT. [SPIFFE — Concepts](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/)

Verifying identity at this layer does not automatically grant permission to call every cloud API. Reaching another IAM system still requires appropriate trust relationships, mappings, and authorization decisions.

## 4. Bootstrap: who vouches for the workload initially?

A critical question is: without pre-distributed passwords, how does the platform know whom to issue an identity to?

In one design, the execution platform checks runtime context and identity-attachment policies. In another, a trusted issuer issues evidence to the workload, and the target system verifies that evidence.

The starting point remains a root of trust:

| Trust root or constraint | What needs governance |
|---|---|
| Compute platform | Who can create, modify, and run workloads under the identity? |
| Orchestrator | Who can choose service accounts or token configurations? |
| Issuer | Who can issue tokens and control signing keys? |
| Mapping | Which claims become principals or permission attributes? |
| Target | Who can assign roles or alter resource policies? |

Trust management cannot be eliminated simply by renaming passwords to tokens. The goal is to place trust relationships where they are verifiable, narrow their scope, and manage their lifecycle better.

### Valid identity does not prove code is safe

If someone can modify an image, change configuration, or launch code under a powerful service account, that code can obtain valid evidence for that very workload. Successful authentication in that case does not prove the software version or behavior is safe.

Therefore, deployment rights, pipeline modification, identity attachment, and policy changes must all be included in privilege inventories. Protecting only runtime secrets is insufficient to govern identity-usage paths.

## 5. Illustrative authentication and authorization flow

A vendor-neutral model:

```mermaid
sequenceDiagram
    participant W as Workload instance
    participant I as Platform / issuer
    participant E as Identity exchange point
    participant P as Policy / PAM
    participant R as Target API or vault
    W->>I: Request evidence for permitted purpose
    I->>I: Verify context and identity constraints
    I-->>W: Source evidence
    W->>E: Present evidence and request target permissions
    E->>E: Verify issuer, subject, purpose, and validity
    E->>P: Check mapping, scope, and grant if needed
    P-->>E: Allow or deny
    E-->>W: Scoped, time-bound target credentials
    W->>R: Call resource using appropriate protocol
    R->>R: Authenticate and authorize at target
```

Not every system separates all components as shown. A platform may combine several steps; an application using a managed identity might not handle source evidence directly.

Preserve these relationships regardless of which steps are combined:

1. Which workload the platform or issuer recognized.
2. For which audience or purpose the evidence was issued.
3. Which mapping translates the source subject into target identity/permissions.
4. Which credentials were issued, with what expiration and scope.
5. How the target resource checks permissions.
6. Which events connect the entire usage.

Source evidence and target credentials may have different audiences, lifetimes, and revocation methods. Do not treat them as interchangeable merely because both are character strings.

## 6. Verifying trust relationships before mapping permissions

### 6.1. A valid signature is not enough

For a flow using claim-bearing tokens, verifier design must specify:

- Which issuers are accepted and which keys belong to those issuers.
- Evidence type, algorithms, and corresponding verification process.
- Audience or purpose accepted by the verifier.
- Subject and attributes used to identify the workload.
- Expiration, not-before time, and allowed clock skew.
- Mandatory organizational, environment, resource, or run conditions.
- How stale evidence, revocation status, and unconfirmed conditions are handled.

These are design questions; specific checks depend on the protocol. Do not take a generic checklist and ignore platform-specific requirements.

For JWTs, being able to read the payload or decode it does not mean the token has been verified. Selecting metadata or keys from untrusted data can also break the trust relationship if the verifier fails to restrict permitted sources.

### 6.2. Multi-tenant issuers require narrow conditions

An issuer may serve multiple organizations or repositories. Trust based solely on an issuer URL can accept far more subjects than needed.

Google Cloud notes risks of colliding mappings, mutable/reusable attributes, and issuers shared across multiple tenants; conditions must narrow down to authoritative identity sources. [Google Cloud — Workload Identity Federation best practices](https://docs.cloud.google.com/iam/docs/best-practices-for-using-workload-identity-federation)

The design inference for PAM is: attributes that determine permissions must have clear sources and meanings. A self-set environment variable `ENVIRONMENT=production` on a job is insufficient to prove the job is permitted to run in production.

For CI/CD, examine repository/project subjects, workflow context, deployment environments, and constraints genuinely guaranteed by the issuer. Do not open sensitive deployment rights to every job simply because they share a freely typed branch name.

### 6.3. Avoiding ambiguous mappings

Two issuers can use the same subject string. Two environments can also have service accounts with the same name. Mappings must distinguish trust contexts by design rather than treating a bare subject as globally unique.

When an identity or resource is deleted and recreated with the same display name, assess whether old permissions might inadvertently apply to the new subject. Using appropriate stable identifiers and managing mapping lifecycles prevents unintended privilege inheritance.

Permission to edit mappings is sensitive: changing one expression can place additional workloads into a principal holding powerful rights without editing resource policies.

## 7. Kubernetes service accounts and cloud permissions are two layers

In Kubernetes, a ServiceAccount provides identity for workloads within an appropriate scope. Projected tokens can have lifetimes and audiences; applications verifying tokens must accept the exact audience. Offline verification and API-backed checks can behave differently when the bound object is deleted. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)

A ServiceAccount inside a cluster does not automatically possess cloud permissions. An integration or trust relationship is needed to define which principal, role, or managed identity in the target environment it maps to.

Operational questions to clarify:

| Question | Why is it needed? |
|---|---|
| Which ServiceAccount does the pod actually use? | Avoid falling back to a shared default identity |
| Which container receives the token or credential-fetching endpoint? | Bound the reach of evidence |
| Who is allowed to run pods under that account? | This can be an indirect permission-usage capability |
| For which audience was the token issued? | Avoid using evidence for the wrong purpose |
| How does the client read the current token? | Avoid holding onto expired copies indefinitely |
| How does cloud mapping reference namespace, cluster, and subject? | Avoid mixing identities across environments |
| How does deleting the pod/account affect issued cloud credentials? | Do not equate the lifecycles of two layers |

Do not infer that when a source token expires, every credential exchanged from it immediately becomes invalid as well. Each verifier and target credential has its own checking mechanism; reconcile actual integration behavior.

Designs must also prevent application workloads from inheriting broader node permissions than intended. Container, host, metadata endpoint, and operational permissions must be evaluated within the same model.

## 8. Standing permissions and special permissions must be managed differently

### 8.1. Baseline permissions for continuously running services

A service may continuously need to read a set of configurations or write one type of data. Those permissions should be narrow and have an owner, without necessarily requiring human approval every time an SDK refreshes credentials.

Automatic re-issuance of short-lived credentials does not automatically constitute "JIT privilege elevation." If a workload can obtain powerful rights at any time due to a standing assignment, its effective baseline permissions remain strong.

Inventory granted capabilities, not merely credentials existing at a single point in time.

### 8.2. Elevated permissions for sensitive tasks

A maintenance job may need higher permissions than normal during a specific window. PAM can govern a grant bound to:

- Workload identity and organization/environment.
- Verified task, job run, or deployment.
- Resources, actions, and permission profile.
- Start window, absolute deadline, and usage count if applicable.
- Authoritative decision or automated policy.
- Re-issuance, termination, and evidence conditions.

The requester may differ from the executing workload. Audits should retain both the initiating person or system and the executing subject, rather than logging all actions as one generic automation account.

JEA in this context means constraining task execution capability: which APIs, resources, parameters, or profiles are permitted. Do not grant full-admin roles and treat short duration as sufficient.

### 8.3. Vault read access does not mean every secret is needed

A workload can authenticate to a vault using a cloud identity and request dynamic credentials or specific secrets. Map the identity to the exact paths/profiles and permitted operations.

If the target supports direct identity authentication, issuing long-lived application passwords for that relationship may be unnecessary. If the target still requires passwords or keys, the vault and rotation process still play a role; federating to the vault does not automatically eliminate target credentials.

When secrets are handed to a workload, know the consumers, usage locations, lifecycle, and compromise handling. Do not protect only the secret-retrieval path while ignoring how the application uses or stores it.

## 9. Example: reconciliation job reading only a dataset

### 9.1. Need and scope

A production reconciliation job needs to read a defined reconciliation period's object set. It does not need to write, delete objects, modify IAM, or create long-lived credentials.

The organization chooses a dedicated identity for the job and a conditional access policy. Each run carries a run reference from a trusted orchestrator, linked to the dataset and corresponding grant.

Illustrative intent description:

```yaml
policy_ref: payments-reconciliation-access-v3
workload:
  logical_identity_ref: reconciliation-prod
  accepted_issuer_ref: approved-runtime-issuer
  required_subject_ref: workload-payments-reconciliation
  environment_ref: production
  run_binding: required
target:
  resource_ref: payments-reconciliation-input
  permitted_actions:
    - read_approved_objects
  object_set_ref: reconciliation-period-2026-11-25
  write: denied
  delete: denied
  iam_management: denied
grant:
  request_ref: reconciliation-run-731
  not_before: "2026-11-26T14:00:00+07:00"
  absolute_access_until: "2026-11-26T14:30:00+07:00"
credential_intent:
  preferred_lifetime_seconds: 600
  renewal_requires_active_grant: true
audit:
  link_run_grant_and_resource_requests: true
```

This is mock data describing policy, not AWS, Azure, or Google Cloud IAM syntax. Action names, lifetimes, and limits must be translated into actual enforcement mechanisms of the target environment.

A field like `preferred_lifetime_seconds: 600` does not guarantee the provider can issue exactly 600 seconds. Actual issuance limits and results must be checked. If the platform cannot enforce mandatory deadlines, change the design or add an enforcement point with sufficient capability rather than merely writing a desired value.

### 9.2. Illustrative sequence

1. The orchestrator creates run R-731 using an authoritative identity.
2. Runtime issues properly scoped evidence to the workload.
3. The exchange point verifies issuer, subject, purpose, and run context relationships.
4. Policy confirms the grant is active and permits only the selected period's object set.
5. The workload receives appropriate target credentials and calls the read API.
6. Target logs are linked to the principal, grant, and run.
7. When re-issuance is needed, the system checks the active grant; it does not treat an earlier grant as a permanent decision.
8. At expiration, no further permissions are issued outside the window and remaining credentials/activities are handled per the enforcement model.

If a request to read an object outside the permitted set arrives, authentication may still succeed, yet authorization must deny. This proves authentication and authorization are two separate concerns.

### 9.3. Re-issuance must not extend grants unintentionally

Suppose the initial issuance at 14:05 gives credentials expiring at 14:15. If re-issued at 14:25, the absolute access deadline remains 14:30.

The design must ensure credentials or enforcement points do not permit access past 14:30 when that is a hard requirement. Do not blindly add 10 minutes on every refresh.

Similarly, retrying a job after failure must not automatically create a new permission window if the old run or grant has expired. Creating new runs and new permissions must follow business rules.

## 10. Refresh, caching, and availability

### 10.1. Clients must properly manage current credentials

An application may use platform-supported SDKs or client mechanisms to obtain and refresh credentials. Check:

- Which credential sources are permitted in production.
- Which actual identity is selected when multiple exist.
- How credentials are swapped without keeping expired copies in connections or other processes.
- Refresh timing, clock skew, and concurrent request volume.
- How errors are reported without printing credentials.
- Retry limits and mitigation against synchronized refresh storms.

Do not assume every credential lookup chain is safe in every environment. If an application silently falls back to an access key from environment variables or a developer's file when federation fails, the effective identity may diverge from intended policy.

In the lesson's model, production restricts credential sources by design and inspects effective principals using secret-free data.

### 10.2. Outages do not create new permissions

When an issuer or exchange point is down, an application may still hold unexpired credentials. How far continued usage is allowed depends on policy and target mechanisms.

Do not extend expirations client-side, do not use expired credentials, and do not silently switch to a standing administrative key to mask failures. If a fallback path exists, it needs its own prepared identity, permissions, and activation procedure.

Metadata, verification key, and decision caches need explicit limits. When mandatory data is no longer trustworthy or fresh enough, the system must handle it per policy rather than defaulting to allow.

### 10.3. Re-issuing credentials does not mean renewing all sessions

A database connection, application session, or long-running task may have its own lifecycle. Expiration of the credentials used to initiate the connection does not by itself prove the connection has stopped.

If the requirement is terminating a task at a deadline, corresponding orchestration and enforcement mechanisms are needed. Do not infer that solely from the TTL of the token used for initial authentication.

## 11. Protecting runtime, metadata, and credential-retrieval paths

Credentials absent from source code can still be stolen or misused if the execution environment is compromised.

Examine these paths:

| Access path | Risks to evaluate |
|---|---|
| Metadata or identity endpoint | Which processes can request compute credentials? |
| Mounted token files | Which containers, users, or processes can read them? |
| Identity-issuing socket/agent | How are callers identified and authorized? |
| Memory and crash dumps | Can credentials or accessed data leak? |
| Logs and tracing | Do headers, responses, or configs contain secrets? |
| Debug tools | Who can execute code in the workload's identity context? |

A vulnerability causing the application to send requests to unintended destinations can impact credential-retrieval paths if the environment lacks proper boundaries. Metadata and network protections depend on the platform, so apply controls suited to the real environment rather than an unverified generic rule.

Separating workloads and runtime permissions reduces blast radius. Do not attach a powerful administrative identity to a host running multiple applications simply because that configuration is convenient.

Even without extracting tokens externally, an actor controlling a process can call APIs under that process's identity. Protecting credentials and bounding permissions must be done together.

## 12. Revocation and response when a workload is compromised

### 12.1. Separate blocking new issuance from handling issued credentials

Multiple actions may be required:

1. Prevent the workload from obtaining further evidence or new credentials.
2. Modify or disable affected mappings/trusts.
3. Restrict permissions at target resources.
4. Stop or isolate compromised instances/jobs under appropriate authority.
5. Address still-valid target sessions, tokens, or credentials.
6. Assess secrets that were read and impacted consumers.
7. Preserve evidence and confirm results at each layer.

Changing a trust policy does not automatically carry the same semantics as revoking all already-issued credentials. Methods and latency must be verified per platform.

AWS provides mechanisms to deny permissions for role sessions issued before a timestamp where supported; the operation can affect multiple sessions sharing the same role. This illustrates why revocation requires understanding exact scope rather than assuming a per-token invalidation button. [AWS — Revoke IAM role temporary security credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html)

### 12.2. Shared permissions broaden impact

If multiple services share one role or identity, revocation can disrupt uncompromised services. Conversely, stopping one instance does not necessarily stop copied credentials from continuing to be used.

Designing identities around accountability and blast-radius boundaries makes targeted revocation easier. Not every request requires a separate identity, but the accepted level of sharing must be explicit.

### 12.3. Preserve unconfirmed state

An orchestrator sending a disable command does not mean cloud APIs, vaults, and target applications have all applied it. Record confirmation results, errors, and pending items.

If a task already created resources or changed configurations, credential expiration does not undo those effects. Incident response must examine actions already taken, not merely future login capability.

## 13. Evidence and governing the identity system itself

The evidence chain should link:

```text
Owner and logical workload
    -> Deployment / instance / job run
    -> Verified issuer and source identity
    -> Mapping, policy, and authorization decision
    -> Target principal/role and credential issuance
    -> API request or vault operation
    -> Resource, action, and outcome
    -> Expiration, revocation, and reconciliation
```

Distinguish the initiating human or system from the executing workload. In impersonation/delegation chains, preserve relationships sufficient to tell which source identity led to target permissions, per what integration data actually provides.

Do not use client-chosen session names as sole proof of actor. Also do not log access tokens, private keys, temporary credentials, TOTP seeds, or secrets retrieved from a vault into audit logs.

Permissions capable of altering the trust model must be governed as privileged rights:

- Creating or modifying issuers/providers.
- Rotating signing keys and metadata endpoints.
- Modifying mappings, trust conditions, or role assignments.
- Attaching identities to compute or allowing impersonation.
- Modifying workloads, pipelines, or images running under powerful identities.
- Modifying PAM/vault policies and deleting related evidence.

Someone with rights to modify these components can create a path to data without directly calling data APIs. Privilege inventories must include these indirect capabilities.

## 14. Common mistakes and lab practice

| Mistake | Consequence | Adjustment |
|---|---|---|
| All workloads share one admin identity | Loss of separation and hard targeted revocation | Separate by duty, environment, and impact |
| Trust issuer without restricting subject | Out-of-need subjects can be accepted | Constrain authoritative identity sets and attributes |
| Use display name as durable identifier | Name reuse can inherit permissions | Manage identifiers and mapping lifecycles |
| Broad permissions because tokens are short-lived | Impact remains high during validity window | Restrict actions and resources |
| Deleting a pod revokes all cloud access | Target credentials have separate lifecycles | Verify and handle each layer |
| SDK falls back to old key on federation error | Identity and privilege drift | Control production credential sources |
| Token expiry means all work stopped | Sessions and tasks may still be running | Design deadlines and separate enforcement points |
| Log full responses for debugging | Credentials can leak into log systems | Store only necessary metadata and references |
| Modify trust without approval | Can open indirect privileged paths | Govern identity system changes |
| Rotate secret but forget consumers | Can cause outages or leave stale copies | Inventory consumers and reconcile lifecycle |

To practice, pick a lab workload needing only to read a test resource. Model the source identity, trust relationship, target principal, and restricted policy for a specific task. Do not use production accounts or data.

Verify sequentially that a valid workload performs the allowed action; other workloads, wrong audiences, expired credentials, and out-of-scope actions cannot proceed down that path. Also check whether the client falls back to unexpected credential sources when the primary path fails.

Next, simulate grant expiration and stop new issuance. Document how already-issued credentials, open sessions, and running tasks were handled, which parts remain unconfirmed, and which evidence links them to the exact run.

Output must prove more than "the application called the API successfully": it must identify which workload authenticated, why it was granted permission, what scope was enforced, and how access ends when the task or trust conditions change.
