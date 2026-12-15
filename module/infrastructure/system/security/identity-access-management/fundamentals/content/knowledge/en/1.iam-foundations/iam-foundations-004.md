# Human Identity and Workload Identity

## 1. Why does IAM need to distinguish users from workloads?

In an Identity and Access Management (IAM) system, the party requesting access is not always a human. An employee logging into an internal portal is one case; a payment service calling an API, an overnight batch job reading a database, and a software deployment pipeline are other cases.

All of these subjects need to be identified, authenticated, authorized, and have their activities logged. However, how they prove their identity and how their lifecycle is managed differ. A human can use a security key and confirm a login. An automated process needs a mechanism to obtain credentials without waiting for a human to click confirm on every execution.

Properly distinguishing the two groups helps avoid two common design mistakes:

- Using an employee's account as the identity to run automated services or jobs.
- Protecting software identities with workflows originally designed for humans, while ignoring where the software runs and how credentials are issued.

In this lesson, **human identity** is an identity tied to a person; **workload identity** is an identity used to identify software when it executes. Both groups follow the least privilege principle, yet require controls suited to their characteristics.

After this lesson, you will be able to classify access subjects, separate identities from credentials, describe user and workload access flows, and recognize the risks of mixing the two identity types.

## 2. Concepts to separate

### 2.1. Identity, account, and principal

**Identity** is the set of information that enables the system to recognize an entity within a trust scope. A user identity may include employee ID, organization, and employment status. A workload identity may be tied to an application, environment, operating unit, and execution context.

**Account** is a record created in a system to represent or serve an identity. One person may have a regular login account and a separate administrative account. An application may have multiple technical accounts across different systems.

**Principal** is the entity the system evaluates when deciding whether to permit access. Depending on the platform, a principal may be a user, service account, application, or role-assumption session. Roles and principals may be modeled differently across products; you must inspect how the actual system represents them.

For example, the `invoice-worker` service in production may obtain temporary credentials to assume a role that only reads the invoice queue. In a specific request, the receiving system may see the principal as that role session rather than the host process name.

### 2.2. Identity is not a credential

**Credential** is the artifact used to prove or represent an identity during access. A credential can be a password, private key, certificate, API key, or token, depending on the protocol.

One identity can change credentials many times while keeping the same identifier and purpose. Conversely, knowing a token string does not mean knowing for sure who is using it: if it is a bearer token, whoever possesses the token can typically use it within the scope and lifetime the token permits.

| Concept | Example with users | Example with workloads |
|---|---|---|
| Identity | Employee with ID `EMP-042` | Service `invoice-worker` in production |
| Representing account | Account in the HR management system | Service account or application principal |
| Credential | Security key, password, session token | Temporary token, private key and certificate, application secret |
| Granted permissions | View invoices belonging to assigned group | Read the designated invoice queue |
| Traceability evidence | User identifier and login session | Workload identifier, credential session, and execution task |

Identity management should not be designed simply by listing passwords or API keys. A list of credentials does not fully indicate who owns the identity, why it needs to exist, or which permissions remain necessary.

### 2.3. Authentication differs from authorization

**Authentication** verifies evidence to determine the accessing subject. **Authorization** decides which actions that subject may perform on which resources in the current context.

A valid token for `invoice-worker` does not automatically allow it to read all data. After checking the token, the system must still apply permission policies. Similarly, an employee who logs in successfully with MFA may still not be permitted to approve a transaction.

## 3. Human identity: identity tied to a person

### 3.1. Characteristics of human identity

A human identity represents an individual accountable for their activities: employees, customers, partners, or administrators. This identity is typically tied to onboarding, role-change, and offboarding processes.

One person may operate across multiple channels and devices. Therefore, systems should not equate that person with a computer, an IP address, or a browser session. Device and network location can be supporting signals for access evaluation, but they do not replace user identity.

Common requirements include:

- Having a sufficiently stable personal identifier to link permissions and audit records.
- Having appropriate account provisioning, initial verification, and access recovery processes.
- Protecting login with authentication methods proportional to risk level.
- Managing sessions, limiting usage lifetimes, and requiring re-authentication when needed.
- Adjusting permissions when users transfer positions or change duties.
- Revoking access when employment ends or account compromise is detected.

For privileged accounts, stronger authentication, task-based approvals, and permissions existing only for the required timeframe may be needed. Properly deployed security keys or passkeys can defend against phishing attacks that OTPs remain vulnerable to, yet the quality of account recovery processes also directly affects actual protection.

### 3.2. Typical access flow

```mermaid
sequenceDiagram
    actor User as User
    participant IdP as Identity System
    participant App as Application
    participant API as Business API
    User->>App: Open application
    App->>IdP: Initiate login flow
    User->>IdP: Authenticate per policy, including MFA if required
    IdP-->>App: Login result per protocol
    App-->>User: Establish application session
    App->>API: Request with user's access context
    API->>API: Verify evidence and resource permissions
    API-->>App: Result within permitted scope
```

The diagram describes responsibilities at a conceptual level. How tokens are exchanged and sessions are managed depends on application architecture. When using OpenID Connect (OIDC), ID tokens help the application receive the user authentication result per the protocol. OAuth-protected APIs typically receive access tokens intended for those APIs; ID tokens should not be used by default in place of access tokens.

### 3.3. Risks to watch out for

Prominent risks include phishing, session hijacking, recovery flow abuse, permission accumulation across multiple job transfers, and accounts remaining active after users leave the organization.

Shared accounts undermine accountability. If multiple people share an `admin` account, logs only show that account acted, which is insufficient to identify which individual performed the action. Each person should have a personal identity; administrative permissions should be granted via controllable and auditable mechanisms.

## 4. Workload identity: identity of executing software

### 4.1. What do workloads include?

Workloads can be long-running services, containers, serverless functions, data processing processes, scheduled jobs, CI/CD pipelines, or software agents performing automated tasks.

Workload identity answers questions such as:

- Which application or task is this?
- What environment is it running in?
- Is it permitted to assume the identity or role it is requesting?
- Which resources and actions is that identity allowed to access?

**Machine identity** is sometimes used more broadly to cover identities of devices, servers, applications, and workloads. Terminology scope varies across organizations. In this lesson, workload identity focuses on software identities during execution; a single server may run multiple workloads requiring different identities.

### 4.2. A workload is not equivalent to a machine or an instance

One service may run across dozens of instances. Instances may share one logical identity if they perform the same duty and share the same trust boundary. The system still needs instance, session, or job context to investigate specific activities.

Conversely, workloads running on the same machine should not automatically share the permissions of that machine. If a report export service and a payment service have different duties, sharing one broad-permission credential causes an incident in one service to spread to the other.

Two levels must be distinguished:

- **Logical identity:** the application or group of tasks granted the same set of permissions.
- **Execution context:** the specific run, instance, deployment, or session using permissions.

Creating a long-lived account for every process is not necessarily required. What is needed is granting permissions at the appropriate level and retaining sufficient trail to distinguish activities requiring investigation.

### 4.3. How do workloads typically prove identity?

Common mechanisms include:

| Mechanism | Meaning | What must be controlled |
|---|---|---|
| API key or application secret | Workload presents an issued credential | Storage, distribution, lifetime, rotation, and revocation |
| Private key and certificate | Workload proves key possession per protocol | Trust chain, identifier in certificate, key protection, and certificate lifecycle |
| Platform-issued identity | Runtime environment provides a mechanism to obtain credentials | Which workload gets bound to the identity and which processes can reach the credential issuance mechanism |
| Identity federation | Target system accepts evidence from a trusted issuer | Issuer, audience, subject, lifetime, and permission mapping conditions |

Short-lived credentials issued by the platform or via identity federation often reduce the need to store long-lived secrets in applications. However, this choice is not automatically secure: if a workload is compromised or policies allow assuming overly broad roles, an attacker can still obtain and use valid credentials.

Mutual TLS (mTLS) authentication can prove parties hold keys corresponding to trusted certificates. Connection-layer authentication still needs to connect to business authorization policies. A valid certificate does not mean permission to call every API.

### 4.4. Why not force workloads to use MFA like humans?

Interactive MFA is designed for humans who can participate in the authentication process. A job running at 02:00 cannot depend on an employee receiving a notification and approving every API call.

A human using MFA to create an application secret does not turn subsequent uses of that secret into MFA-backed access. If the secret is stolen, whoever holds it can use it according to the capabilities the system permits.

For workloads, control focuses on binding identity to a trusted runtime environment, restricting who can obtain credentials, reducing permission scope and credential lifetimes, protecting the runtime environment, and monitoring activity. Humans managing workload permission grants should still be protected with human identity controls.

## 5. Comparing the two identity types

| Aspect | Human identity | Workload identity |
|---|---|---|
| Represented entity | A human | An application, service, or executing task |
| Interactivity | Can sign in, confirm, recover accounts | Usually must operate automatically |
| Lifecycle triggers | Onboarding, role transfer, departure, contract termination | Application creation, deployment, environment changes, decommissioning |
| Common evidence | Security keys, passkeys, passwords combined with other factors | Platform-issued tokens, certificates, federation evidence, application secrets |
| Permission organization | Groups, job roles, contextual permissions | Application function, environment, resources, and execution conditions |
| Prominent abuse forms | Phishing, session hijacking, shared accounts | Secret leakage, workload compromise, credential issuance abuse |
| Operational responsibility | Individual user and account management teams | Designated application or service owning team |
| Useful audit data | Personal identifier, session, login method | Principal, environment, credential session, instance or job ID |
| Recovery approach | Verify user then restore access | Restore trusted environment, re-issue credentials, and redeploy as needed |

Classification is based on the entity the identity represents and its intended purpose, not merely on an account name or whether a human clicked a start button.

For example, a developer clicks to trigger a pipeline. The developer's identity is a human identity; the identity used by the pipeline to deploy the application remains a workload identity. Logs should link both sides to know who triggered the run and which workload executed it.

## 6. A single request can involve both humans and workloads

### 6.1. Workload acting with its own permissions

An overnight revenue aggregation job does not necessarily represent a signed-in user. It uses an application identity with permissions approved for that task.

In OAuth 2.0, client credentials is a grant type commonly used for clients capable of protecting credentials to obtain an access token for the client's own permissions, without a user login step during that token issuance. OAuth 2.0 primarily serves authorization; not every OAuth flow should be treated as a user authentication flow.

APIs called by the job must restrict permissions to the task: for instance, reading only required reporting data rather than having full write permissions across all business tables.

### 6.2. Workload acting on behalf of a user

An employee asks an application to export invoice data. The application may need to call a data service with that employee's authorized context.

Here there are two separate questions:

1. Which application is making the call?
2. On behalf of which user and within what scope is the application acting?

The design must preserve the relationship between the executing party and the represented user. Depending on platform and protocol, this may be represented via client, subject, actor information, or a delegation chain. Do not assume all tokens contain all those fields with the exact same meaning.

Access decisions must evaluate all relevant boundaries: the application's permissions, the user's permissions, and the specific resource. A token with the `invoice.read` scope does not suffice to conclude the user may read every customer's invoices. The API must still check resource or tenant relationships per policy.

### 6.3. Confused deputy risk

Suppose a report export service has permission to read the data store. A user sends a request specifying `tenantId` and an output path. If the service only checks that it holds valid credentials and executes every request, a low-privileged user could make it read another tenant's data.

This is a form of **confused deputy** risk: a privileged component is tricked into performing actions exceeding the requester's permissions.

Safeguards include checking permissions on the resource, binding the tenant to the authenticated context, restricting output destinations, and preserving authorization context across services. A client-supplied `userId` field is not identity evidence if not bound to a trusted context.

## 7. Issuing workload credentials via identity federation

One implementation approach lets a workload obtain evidence from its runtime environment, then exchange that evidence for temporary credentials in the target system. This can replace long-lived secrets copied into pipelines or application configs.

```mermaid
sequenceDiagram
    participant W as Workload
    participant P as Runtime Platform
    participant B as Credential Issuance Service
    participant R as Target Resource
    W->>P: Request identity evidence
    P-->>W: Time-bound and contextual evidence
    W->>B: Present evidence, request identity or role
    B->>B: Verify issuer, audience, and trust conditions
    B-->>W: Temporary credentials with restricted permissions
    W->>R: Call resource using credentials
    R->>R: Verify credentials and access policy
    R-->>W: Result
```

**Identity federation** establishes trust relationships between identity domains. The target system relies on evidence from an external issuer, yet must still decide which evidence is accepted and what permissions it maps to.

For JWT-based evidence, verification typically involves signature, issuer (`iss`), audience (`aud`), expiration, and subject (`sub`). Additional conditions depend on the evidence source: project, repository, branch, deployment environment, or namespace. Only use claims whose meaning is guaranteed by the issuer and actually checked by the target system.

For example, a production pipeline must be restricted to approved projects, deployment workflows, and environments. Checking only that evidence came from a familiar CI provider is too broad: many organizations and unrelated jobs can also receive evidence from that provider. In particular, code from untrusted contributors should not have a path to obtain production permissions simply because it runs on the same CI platform.

Removing static secrets shifts focus to trust relationship configuration, pipeline modification permissions, and runner security. These components become critical parts of the security boundary.

## 8. Designing permissions and lifecycles for both identity types

### 8.1. Every identity needs a purpose and an owner

User identities are tied to an individual, yet still require a unit responsible for granting and maintaining permissions. Workload identities require a clear owning team, because they cannot respond to review requests or policy change notifications on their own.

Useful management metadata for a workload includes purpose, owning team, environment, target resources, credential issuance method, and decommissioning conditions. A durable operating group should be designated rather than tying ownership only to whoever created the account first.

An employee creating a service account does not mean that service account represents the employee. When the employee leaves, responsibility must be transferred and workload management permissions reviewed, alongside processing their personal account per offboarding procedures.

### 8.2. Grant permissions by function and environment

The least privilege principle applies to both humans and software. Permissions must suffice to complete the task, be scoped to resources, and be time-bound when appropriate.

RBAC can group permissions by role, such as invoice approver or queue reader service. ABAC can evaluate additional attributes and context such as tenant, environment, or resource type. Attributes used for permission grants must come from trusted sources; if a caller can modify an attribute and gain elevated permissions, the policy no longer protects its intended target.

Development and production identities should normally be separated. Separation must be reflected in identity issuance configurations and access policies, not just naming suffixes. A development token must not be accepted to obtain production permissions without an intentionally designed and controlled transition mechanism.

Example minimal permissions for an invoice processing service:

| Operation | Illustrative decision | Reason |
|---|---|---|
| Receive messages from production invoice queue | Allow | Primary duty |
| Acknowledge message processing completion | Allow | Needed to complete queue processing |
| Write results to designated output data area | Allow | Part of business workflow |
| Delete entire customer data store | Deny | Does not serve duty |
| Create new identities or grant self admin rights | Deny | Exceeds service responsibility |
| Read secrets of another application | Deny | Crosses application boundary |

Permissions to create or edit identities, modify trust policies, and bind roles to workloads can lead to privilege escalation. Someone not allowed to read data directly can still reach it if permitted to deploy arbitrary code under a workload holding read permissions for that data. Therefore, permission reviews must evaluate the ability to control workloads.

### 8.3. Human identity lifecycle

A typical lifecycle includes creating an account at onboarding, granting permissions per duty, updating during role transfers, periodic reviews, and revoking when no longer needed.

When transferring positions, old permissions should be reviewed for removal rather than only adding new permissions. When terminating access, the account, existing sessions, tokens, and recovery methods must all be addressed per each system's capabilities.

### 8.4. Workload identity lifecycle

A workload's lifecycle is tied to the system and deployment environment:

1. Define the duty and owning team.
2. Create the identity or trust mapping for the right workload.
3. Grant minimal permissions by resource and environment.
4. Establish credential acquisition mechanisms and traceability.
5. Review when architecture, runtime location, or access permissions change.
6. When retiring the workload, remove remaining trust relationships, permissions, and credentials.

Deleting a container or stopping a virtual machine does not necessarily delete service accounts, API keys, or permissions granted in other systems. Leftover artifacts can become unmanaged identities.

### 8.5. Distinguishing credential rotation from permission revocation

Rotation replaces an old credential with a new credential. Permission revocation removes the ability to perform an action or assume an identity. These two operations serve related but non-identical objectives.

For example, changing an application secret may prevent using the old secret to obtain new tokens. However, previously issued access tokens may continue to be accepted until expiration, depending on how the system validates and revokes tokens.

Similarly, locking an account does not always invalidate all sessions and tokens across related systems immediately. Incident response designs must know actual validity lifetimes and the revocation mechanisms each component supports.

## 9. Auditing and detecting abuse

Auditing must allow connecting events from identity acquisition through resource access. Storing only a "successfully authenticated" message will not suffice to explain a sensitive action.

For human identities, useful information includes user identifier, session, timestamp, application, authentication outcome, and accessed resource. For workload identities, add environment, executing identity, credential session, and job or instance ID when available.

For calls made on behalf of a user, it must be possible to associate the user with the executing application. Actor or subject identification data should only be trusted after verifying its source and how it is protected.

Illustrative audit record example; field names are system-defined:

```json
{
  "event": "invoice.export",
  "actor_type": "workload",
  "actor_id": "invoice-exporter-prod",
  "delegated_user_id": "EMP-042",
  "tenant_id": "tenant-a",
  "resource": "invoice-batch-2026-11",
  "action": "read",
  "decision": "allow",
  "request_id": "req-78c2",
  "job_id": "export-job-815"
}
```

This record is only valuable if `delegated_user_id` and `tenant_id` are established from verified context. Copying client-supplied values directly into logs does not prove an authorization relationship.

Do not log passwords, private keys, or full tokens. Session identifiers or correlation IDs designed for auditing can be used to link events without leaking credentials.

Signals worth investigating include a workload suddenly calling previously unused resources, a production identity appearing in another environment, a retired job still exhibiting access, or an application beginning to request permissions broader than its approved duty.

## 10. Comprehensive example: invoice processing system

Suppose a system has accountants, a web application, an `invoice-worker` service, and a deployment pipeline.

| Subject | Identity type | Access need | Illustrative control |
|---|---|---|---|
| Accountant | Human | View and approve invoices within assigned scope | Centralized login, appropriate authentication, per-invoice permission checks |
| Web application backend | Workload | Call business APIs per application function | Separate identity; preserve authorization context when calling on behalf of users |
| `invoice-worker` | Workload | Receive and process invoice tasks | Temporary credentials, permissions on specific queues and output areas |
| Deployment pipeline | Workload | Deploy specific services into specific environments | Strict trust conditions, restricted deployment permissions, linked to triggering user or event |
| Operations administrator | Human | Handle incidents and approved configuration changes | Personal identity, controlled privileged rights, action audit trail |

A weak design might use a team lead's account for the pipeline, let all services share a `system-admin` key, and record the requesting user in an arbitrary unverified field.

A better design will:

1. Reserve personal accounts for human login and individual actions.
2. Issue separate identities to applications, workers, and pipelines along duty boundaries.
3. Separate environments and restrict the resources each workload may use.
4. Preserve user context when executing delegated tasks.
5. Check permissions in business APIs, even when calls come from an internal workload.
6. Record the chain from triggering user or event to job and accessed resources.
7. Periodically remove unused identities, trust relationships, and credentials.

If an accountant leaves the company, the organization revokes their personal access and handles related sessions and tokens. `invoice-worker` can still operate under its own identity and purpose. If the worker itself is compromised, the response isolates its runtime environment, blocks credential acquisition, limits existing access, and restores the workload from trusted sources per supported system mechanisms.

## 11. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "Accounts without human login don't need management." | Automated identities still hold permissions, owners, and lifecycles; sometimes with very broad access |
| "Service accounts always have minimal permissions." | Service account is just one identity representation; actual privilege depends on policy |
| "The API key creator used MFA so every key usage has MFA." | Key creation and key usage are two separate events; protection at creation does not replace protecting credentials at runtime |
| "Short-lived tokens mean token leaks aren't concerning." | Tokens can still be used while valid; permission scope and protection mechanisms still determine blast radius |
| "Workloads on the internal network can be fully trusted." | Network location does not suffice to establish identity and resource permissions |
| "One server only needs one identity for all services." | Services with different duties and permissions may need separate identities despite sharing a host |
| "Having SSO for employees solves IAM." | SSO supports human access; workload identities still require separate provisioning, authorization, and revocation mechanisms |
| "Stopping an application makes all its permissions disappear." | Accounts, keys, and permissions in external systems may still persist |

## 12. Knowledge self-check

**Scenario 1:** A backup job uses a developer's account because that account already has read access to the data. What is the problem?

The automated job depends on a human identity and an individual's lifecycle. It may hold permissions broader than needed, makes distinguishing human and job activities difficult, and easily breaks or creates exceptions when that person leaves. A workload identity with a clear owner and permissions dedicated to the backup task should be used.

**Scenario 2:** A pipeline receives a short-lived token from the CI system. The target policy only checks the issuer and grants production admin rights. Is the design strict enough?

No. Which evidence may receive permissions must be restricted based on trusted attributes supported by the system, such as project, code repository, and deployment environment. Furthermore, production admin rights must be replaced with permissions sufficient for the actual duty. Short lifetimes do not fix an overly broad trust relationship.

**Scenario 3:** An API successfully authenticates a calling workload, then takes any `customerId` and returns corresponding data. What is missing?

Authorization checks on the specific customer or resource are missing. If the workload calls on behalf of a user, the API must evaluate verified delegation context. If the workload uses its own permissions, application policy must still clearly determine which customers or datasets are within its permitted scope.

**Scenario 4:** An administrator clicks to run a deployment job. Logs only store the administrator's name. Is that sufficient for investigation?

Insufficient. It is necessary to link the initiator with the pipeline identity, job ID, environment, deployment changes, and related access actions. The initiator and the executing workload are two distinct entities in the same activity chain.

## 13. Key takeaways

- Human identity represents a person; workload identity represents software executing work.
- Identity, account, principal, and credential are related but not identical.
- Both identity types require authentication, authorization, ownership, lifecycle management, and auditing.
- Users need suitable authentication methods and session management; workloads need automated credential mechanisms tied to runtime environment trust boundaries.
- Short-lived credentials and identity federation reduce reliance on long-lived secrets, yet still demand accurate trust policies and least privilege.
- When a workload acts on behalf of a user, delegation relationships and permissions on specific resources must be preserved and checked.
- Controlling a workload can indirectly yield the workload's permissions; this access path must be considered when granting administrative and deployment permissions.
- Revoking identities or credentials must account for already issued sessions and tokens, as well as actual target system behavior.
