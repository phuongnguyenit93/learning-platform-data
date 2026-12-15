# Service

A system does not only have humans logging in and interacting. An invoice service calls a storage service, a nightly job exports reports, a worker reads from a queue, and a reporting application calls an API on behalf of a user. In those interactions, a **service** is an actor that must be identified, authorized, and audited.

In IAM, the key question is not merely “can this service call the API?” but also:

- Which identity is the service proving?
- Is it acting with its own permissions or on behalf of a user?
- Which resources and tenants is it allowed to operate on?
- Who is responsible for managing its identity, credentials, and permissions?
- When the service stops operating or is compromised, how is access revoked?

This lesson treats a service as an actor in an identity and access management system. The focus is the relationship between service functionality, technical identity, effective subject, and permission scope.

## 1. Service in the IAM actor model

### 1.1. A software service capable of acting

A service is a software component providing or performing a function. It can receive requests, process events, run background jobs, or call other systems.

Examples:

- An invoice service receiving and processing invoice business logic.
- A reporting service aggregating data.
- A worker converting documents from a queue.
- A scheduled job synchronizing employee status.
- A deployment controller creating or modifying infrastructure resources.

One service does not necessarily correspond to a single process. One logical function can have many concurrent instances or many short-lived jobs.

Conversely, two functions running inside the same application do not obligate them to share one identity with all permissions. The degree of identity separation should match functional boundaries, trust levels, and operational needs.

### 1.2. A service can both call and provide resources

A service can occupy two positions:

| Position | Main IAM question | Example |
|---|---|---|
| Caller | How does the recipient identify and limit the service’s permissions? | Reporting service calls the invoice API |
| Resource provider | How does the service authenticate and authorize callers? | Invoice API checks a request to read an invoice |
| Both in the same flow | Which context is preserved and which permissions are used for downstream calls? | Invoice API calls the storage service to return a file |

In OAuth, a service can play the role of client when requesting or using tokens, and resource server when providing protected APIs. These are protocol roles, not a conclusion that the service always has a single permission model.

The fact that a service authenticated the caller at ingress does not make every outbound call valid. Each boundary must check the proper identity, purpose, and permissions.

### 1.3. A service can also be an administered resource

When the reporting service reads invoices, the reporting service is the calling actor.

When an administrator modifies the configuration or identity of the reporting service, the service configuration becomes the resource in a different decision.

Therefore, it is necessary to distinguish:

- Permissions the service uses to do its work.
- Permissions humans or admin tools use to control the service.
- Permissions to create credentials or assume the service’s identity.
- Permissions to modify authorization policies for the service.

Someone without direct permission to read data can still access data if free to change the code running under an identity with read permission. Deployment and configuration-change permissions can carry security impact equivalent to using the workload identity itself.

## 2. Service, workload, and service account are not the same concept

| Concept | Meaning | Example |
|---|---|---|
| Service | Software function or component | Report export service |
| Workload | Unit of software execution in an operating environment | A worker or running group of instances |
| Service identity | Logical identity used to identify a service or workload | `service:report-exporter` |
| Service account | Technical account record managed by a platform | Account dedicated to the report export job |
| Principal | Identity recognized by security mechanisms in a request or policy | Principal of the service calling the API |
| Credential | Evidence or artifact to authenticate/access | Private key, client secret, access token |
| Owner | Person or team responsible for governance | Reporting platform team |
| Instance reference | Reference to a single run or instance | `worker-instance-27` |

Exact names and relationships among objects depend on the platform.

A service account is not the running process itself. It is a managed object that a process can use to establish identity. Another platform may issue a workload identity via trust relationships without requiring a user account in the application database.

A service may also need multiple identities for different functions or environments. For example, a report export job and an identity administration job should not automatically share all permissions merely because they belong to the same development team.

Do not identify subject type solely by naming. An account ending in `-svc` does not automatically become a well-managed service identity; explicit subject type, owner, purpose, and lifecycle are required.

## 3. Three ways a service participates in a request

### 3.1. Acting under its own identity

A scheduled job reads data already permitted by the organization to generate a report.

```text
Effective subject: reporting service
Acting actor: workload running the job
Interactive user: none
Scope: data and operations granted to the service
```

This is access using the service’s own permissions. There is no need to attach a fabricated user to the request.

The person who wrote or deployed the service may be recorded in administrative history. That person is not automatically the subject of every job running later.

### 3.2. Calling on behalf of a user

Lan uses the reporting application to view invoices. The application calls the API on Lan’s behalf through a supported delegation mechanism.

```text
Represented user: Lan
Actor/client: reporting application
Delegation scope: invoice.read
Target resource: invoices in tenant A
```

The decision must evaluate both Lan’s permissions on the resource and the limits applying to the application and the delegation relationship.

Having its own credential is not sufficient to say a service may call on behalf of any user. Mechanisms to establish and protect delegation context must be designed explicitly.

### 3.3. Using its own permissions to serve a user request

An application may check Lan’s permissions at the API layer, then use its own identity to access internal data stores.

This is a different architectural choice from passing user tokens through every tier. It can be suitable if authorization boundaries are clearly defined and enforced.

However, the system must answer:

- Which layer is responsible for checking permissions by user and tenant?
- Which resources is the service allowed to access under its own permissions?
- How is the client prevented from arbitrarily choosing accounts or out-of-scope resources?
- Do logs preserve both the requester and the executing service?
- Can other call paths bypass that check layer?

You must not use “this is an internal request” as an excuse to skip all data constraints.

## 4. Designing identities for services

### 4.1. Start from purpose and permission boundaries

An illustrative identity description:

```json
{
  "service_id": "service-report-exporter",
  "subject_type": "workload",
  "environment": "production",
  "owner_team": "reporting-platform",
  "purpose": "Export approved reports",
  "status": "active"
}
```

This is an illustrative internal schema, not a standard protocol claim.

Information that typically needs to be managed includes:

- Purpose of existence.
- Owner and operational contact.
- Allowed execution environments.
- Target applications or APIs to call.
- Permissions and resource scope.
- Identity acquisition mechanism.
- Review and decommissioning process.

Owner is an accountability relationship. It does not mean the service inherits all permissions of the team or individual listed as owner.

### 4.2. Separate environments and functions when boundaries need protection

Test identities should not automatically have permissions on production data.

If a development token or credential is leaked, separating identities and permissions limits the blast radius.

Similarly, a service that only reads data to generate reports should not share an account-administration identity. When two functions have different risks and responsibilities, separating identities clarifies permissions, revocation, and auditing.

Each instance does not necessarily need a permanently existing account. A logical identity per workload with instance references added in logs may be used, depending on the platform model.

### 4.3. Permission to assume an identity must also be controlled

Data access permissions do not reside solely in the roles assigned to a service. It is also necessary to control who can:

- Obtain or use the service’s credentials.
- Change identity binding configurations.
- Deploy code running under that identity.
- Change images, job code, or startup configurations.
- Grant more permissions or assume a stronger role.

If anyone can create a workload carrying a privileged identity, limiting direct permissions on personal accounts will no longer be enough.

## 5. How does a service prove its identity?

### 5.1. Do not rely on names, network addresses, or self-assertions

Values such as `X-Service-Name: reporting`, hostnames, or call paths do not prove on their own which service is sending a request.

An API needs an appropriate mechanism to establish the caller’s identity, such as:

| Mechanism | Basis of use | Points to manage |
|---|---|---|
| Certificates and mTLS | Proof of key possession along with certificate trust | Provisioning, validation, identity mapping, lifetime, and revocation |
| OAuth with appropriate client flow | Token issued by authorization system per client identity and permissions | Client authentication, scope, intended audience, lifetime |
| Platform-issued workload identity | Evidence bound to the workload under platform trust | Conditions to receive identity, environment, and workload permissions |
| Managed static credentials | Secrets or keys issued to the service | Storage, distribution, rotation, revocation, and usage limits |

This list describes approaches; it does not state that every system must use all of them.

API keys have different meanings across platforms. In some places they identify an application for quotas; in others they are credentials with access capabilities. You must understand the exact meaning before using one as an authentication or authorization basis.

### 5.2. OAuth client credentials do not represent a logged-in person

With the client credentials flow, the client receives a token to access within the scope granted to the client itself under the model in use.

That token should not be interpreted as “the service manager has logged in” or “the service is acting on behalf of every employee”.

A represented user, if any, must be established by the corresponding delegation mechanism. Adding `user_id` to a request does not turn a service token into a token calling on behalf of that person.

Access tokens can be JWTs or opaque strings. The API uses a supported verification mechanism rather than assuming every token can be decoded and its payload immediately trusted.

### 5.3. mTLS does not replace business permission checks

mTLS can help parties authenticate via certificates and protect connections. After that step, the API still must map the accepted identity and decide whether the service is permitted to perform the specific action.

For example, the reporting service being validly identified does not mean it has permission to approve invoices.

If a proxy or service mesh is present, it is necessary to know which identity was authenticated at each hop and how the application receives that context. Authenticating a proxy does not by itself prove the initial user identity or every actor in the chain.

### 5.4. Human MFA and workload authentication have different purposes

A non-interactive workload typically needs identity-acquisition and credential mechanisms suited for software, rather than depending on an employee entering MFA codes on every run.

That does not mean reducing controls. Permissions to administer the service, alter trust configurations, assume privileges, or access credentials may require MFA, approval, and time limits for humans.

Do not solve background tasks by sharing a user account and turning off MFA so the service can run. That mixes human identity with software identity and makes revocation and auditing difficult.

## 6. Least privilege for services

### 6.1. Separate permissions by action, resource, and conditions

Consider a report export service for tenant A:

| Action | Scope | Intended permission |
|---|---|---|
| Read invoice data permitted for export | Tenant A, right data types | Permitted per policy |
| Write report files | Tenant A’s storage area and report prefix | Permitted per policy |
| Approve or delete invoices | Business data | Not granted to export job |
| Read tenant B reports | Another tenant | Not granted unless approved need exists |
| Modify user roles | IAM configuration | Not granted |
| Issue credentials or alter trust relationships | Identity administration | Not granted to export function |

Do not grant administrative permissions just to avoid figuring out the minimal permissions a task needs.

Permissions may be represented via roles, scopes, resource policies, or a combination of mechanisms. What must be preserved is meaning and scope, not the model’s naming.

### 6.2. Scope alone does not solve all resource permissions

A token with scope `invoice.read` may indicate one type of operation is permitted. The API still must determine the meaning of the scope and resource constraints under the system’s contract.

A general read scope does not prove the service has permission to read every tenant. Conditions such as granted tenant, resource set, data state, and delegation relationships (if any) must be checked.

Similarly, a role named `report_exporter` needs a clear definition. A role name is insufficient to explain permissions if the underlying policy contains broad permissions beyond its purpose.

### 6.3. A token intended for one API must be checked at that API

A token issued to call the invoice API does not automatically have validity at the identity administration service or storage repository.

Recipients must verify the token according to the mechanism in use, including trust source, purpose, lifetime, and intended audience. Do not accept any token with a valid signature from an issuer while ignoring usage scope.

Do not forward user tokens across every service merely for convenience. If downstream calls are needed, it must be determined whether the current token is intended for the next recipient and whether the model permits it.

### 6.4. Prevent a service from becoming an unintended proxy

A common mistake is a service with broad permissions trusting input data controlled by a less-privileged party.

Example:

```text
Client picks an arbitrary account
    ↓
Service reads data using its own permissions
    ↓
Service sends data to a destination address supplied by the client
```

Even if the service authenticates properly with its own credential, this flow can still leak data if requester permissions, source scope, and target destination are not checked.

This is a form of confused deputy risk: a privileged party is exploited to perform an action the requester is not allowed to perform directly.

Design measures include restricting operations, checking actual resources, preserving delegation context, and controlling outputs as well. Service authentication is a foundational layer; it does not solve this entire problem on its own.

## 7. Example: report export service calling an API and storage

### 7.1. Subjects and boundaries

In this example, the reporting service runs under its own permissions granted for tenant A’s data export work. It does not act on behalf of a specific user.

```mermaid
flowchart LR
    A[Report export workload] --> B[Trusted identity provider]
    B --> C[Access context appropriate for each API]
    C --> D[Invoice API]
    C --> E[Storage service]
    D --> F[Check service identity and read permission]
    E --> G[Check service identity and write permission]
```

“Access context appropriate for each API” may use separate tokens or mechanisms depending on architecture. The diagram does not require a single shared token for all parties.

The invoice API checks source data read permissions. Storage checks destination write permissions. Both must identify the service accurately according to their own trust relationships.

### 7.2. Decision on the invoice API side

Illustrative pseudocode:

```text
function exportInvoice(request, invoiceId):
    authentication = validateServiceCredential(request)
    if authentication is not valid:
        rejectAndStop()

    serviceSubject = resolveTrustedServiceIdentity(authentication)
    if serviceSubject is missing or serviceSubject is disabled:
        denyAndStop()

    invoice = loadInvoiceMetadata(invoiceId)

    decision = authorize(
        subject = serviceSubject,
        action = "invoice.export",
        resource = invoice,
        context = trustedRequestContext(authentication)
    )

    if decision != PERMIT:
        recordDeniedDecision()
        denyAndStop()

    destination = resolveApprovedReportDestination(
        serviceSubject,
        invoice.tenantId
    )

    if destination is not allowed for this export:
        denyAndStop()

    data = loadAllowedExportFields(invoice)
    result = writeReportUsingAppropriateStorageCredential(data, destination)
    recordExportResult(serviceSubject, invoice, destination, result)
    return result
```

Function names describe responsibilities, not ready-made implementation APIs.

Important boundaries:

- Service identity must not be taken from a self-declared field.
- Data tenant is determined from the actual resource.
- Export only permitted fields.
- Write destination is determined or checked per policy.
- Credentials calling storage must be appropriate for storage.
- Operation outcome is audited separately from the allow decision.

### 7.3. When the request originates from a user

If Lan clicks export report, the application needs an additional decision checking whether Lan is permitted to request exporting that data.

Once accepted, the task may run using the service’s own permissions or continue under a user delegation model. The two choices have different verification and revocation mechanisms.

It is necessary to record clearly:

```text
requested_by: Lan's account
executed_by: workload identity
represented_subject: present only if model needs it and has basis
target_scope: tenant and data being exported
```

Do not mechanically set `requested_by` as the effective subject. Nor drop it if explaining who initiated the task is needed.

If policy requires Lan to still hold permission when the worker runs, that condition must be re-evaluated. If the service is permitted to complete an accepted task under its own permissions, a dedicated policy is needed for execution authority and work scope.

## 8. Managing credentials and trust relationships

### 8.1. Prefer reducing long-lived secrets that must be distributed

When a platform supports appropriate workload identity mechanisms, the need to store a static secret in each deployment can be reduced.

This mechanism still needs governance:

- Which workloads may receive the identity.
- Conditions on environment or deployment configuration.
- Granted permission scope.
- Lifetime of evidence or tokens.
- Who has authority to modify trust configurations.
- How to terminate identity acquisition when the workload is no longer valid.

Short-lived tokens help limit the usable window of a leaked token, yet do not fix an attacker’s ability to keep obtaining new tokens. Both the identity source and the compromised workload must be addressed.

### 8.2. If using static secrets, manage them as security assets

Client secrets, API keys, or private keys should not be:

- Hardcoded in source code or widely shared configuration files.
- Baked into images shared across all environments.
- Printed to logs on startup or when requests fail.
- Sent over inappropriate channels just for operational convenience.
- Shared across multiple services without clear justification.

A secret management system or platform-supported distribution mechanism may be used. Permission to read the secret itself must also be restricted and audited.

Storing a secret in an environment variable does not make it safe on its own. You must examine who can read process environments, deployment configs, dumps, or debug output.

For private keys, reducing the ability to export or copy keys when the platform provides suitable capabilities can also help control risk.

### 8.3. Rotation needs a transition plan

A rotation process may include:

1. Creating or issuing a new credential via a supported mechanism.
2. Distributing to the right workload or updating the corresponding trust relationship.
3. Verifying the service can use the new credential.
4. Ending usability of the old credential.
5. Checking where copies remain or callers still using the old credential.

Overlap windows, if needed, must be bounded. Do not keep old credentials indefinitely simply because it is unknown which services still use them.

Changing credentials does not require changing the service’s logical identity. A stable identifier allows tracking permissions and history continuously while authentication evidence is replaced.

### 8.4. Revoking credentials does not always revoke issued tokens

Disabling a client secret can prevent obtaining new tokens with that secret, yet does not implicitly invalidate all already-issued access tokens immediately.

Similarly, revoking a certificate or altering identity-acquisition configuration must be enforced at relevant verification points. Connection sessions, tokens, caches, and each component’s validation mechanism can affect time to take effect.

The design must specify clearly:

- How subsequent authentication or token issuance is prevented.
- How already-issued access evidence is handled.
- Which APIs need policy updates or live status checks.
- Maximum acceptable latency.

Do not take a single action and assume the entire access chain has stopped.

### 8.5. When credential compromise is suspected

Response must examine both the credential and the scope the service can access.

Actions may include isolating affected workloads, revoking or rotating credentials, preventing new token issuance, handling valid tokens, restricting permissions, and inspecting anomalous activity.

Rotating a secret while leaving a compromised workload intact can allow the new secret to be stolen again. The exposure source must be identified and remediated, not just the secret value replaced.

## 9. Lifecycle of a service identity

### 9.1. Creation

Before granting permissions, determine what function the service serves, who is responsible, and where it will run.

An identity creation request should describe:

```text
Purpose: export approved reports
Owner: reporting-platform team
Environment: production
Target APIs: invoices and report storage
Scope: tenant A and granted report area
Authentication mechanism: per operating platform
Review: per organizational policy
```

This is governance information, not credentials.

Do not create technical accounts without an owner or unknown usage purpose. When revocation or incident response is needed, ownerless identities are very difficult to evaluate.

### 9.2. Operation and changes

When a service changes function, environment, or responsible team, permissions and trust relationships must be reviewed.

Do not merely add new permissions while keeping all old ones. A service transitioning from administrative functions to read-only still needs permissions narrowed to its current function.

Notable changes include:

- Adding target APIs.
- Expanding tenants or data types.
- Adding write, delete, or administrative operations.
- Allowing another workload to assume the same identity.
- Changing owner or operational provider.
- Changing code source, image, or deployment mechanism.

Permission to administer account or role provisioning is a high-impact privilege. An identity-sync service needs permissions matching the sync business task, rather than full default IAM system administration.

### 9.3. Review and decommissioning

Reviews need to examine both configured permissions and actual usage.

A credential with no recent activity may be a standby component or a rarely running job. Conversely, an active credential does not prove it still has an approved purpose. Usage data is supporting evidence, not a substitute for owner confirmation.

When retiring a service, consider:

- Stopping workloads, schedules, and related triggers.
- Preventing new identity acquisition or token issuance.
- Revoking credentials and permissions no longer needed.
- Handling remaining tokens, connections, or tasks.
- Removing unused secret copies and configurations.
- Retaining necessary administrative trails per policy.
- Updating owners and dependencies to avoid unintended restoration.

Do not arbitrarily reuse an old service identifier for a new function. Doing so can cause the new function to inherit old permissions or make activity history hard to distinguish.

## 10. Auditing service actions

A useful event might record:

```json
{
  "event": "report_export_completed",
  "executing_subject_type": "workload",
  "service_id": "service-report-exporter",
  "instance_ref": "worker-instance-27",
  "environment": "production",
  "requested_by_account_id": "account-2048",
  "execution_mode": "service_own_authority",
  "tenant_id": "tenant-a",
  "action": "report.export",
  "resource_ref": "report-job-91",
  "authorization_decision": "PERMIT",
  "operation_result": "SUCCESS",
  "request_id": "request-71f",
  "occurred_at": "2026-10-01T08:00:00Z"
}
```

This is an illustrative schema. A scheduled job may not have `requested_by_account_id`; a user-delegation flow may need to add the represented subject and delegation basis.

Points to preserve:

- Logical identity of the service to track across deployments.
- Instance or task reference if granular tracing is needed.
- Relevant environment and tenant.
- Requester, if present and established reliably.
- Own authority vs. user delegation mode.
- Action, resource, authorization outcome, and execution outcome.

Permitting does not mean the operation succeeded. An API might permit writing while storage fails; logs need to distinguish the two outcomes.

Do not log tokens, client secrets, private keys, or entire exported datasets just to prove the service ran. Credentials used for access and identifiers used for auditing must be kept separate.

The service owner can be looked up through the identity management system or configuration. A person should not be recorded as the executing actor merely because they are the owner.

## 11. Common scenarios

### 11.1. The employee who created a service leaves

A worker uses its author’s personal credentials. When that person leaves, the operations team wants to keep the account so the worker keeps running.

**Analysis:** this is a sign software identity was wrongly tied to a human lifecycle. It must be migrated to a managed service identity, required permissions confirmed, and old credentials handled.

A departed person’s login capability should not be kept alive just to preserve a background task.

### 11.2. A test service has permissions in production

A development service shares credentials with production.

**Analysis:** an incident in the test environment can open a path to production data. Identities, credentials or trust relationships, and policies must be separated along environment boundaries.

Changing a configuration label to `dev` is insufficient if the actual identity still carries the same production permissions.

### 11.3. Service has read scope but API allows writing

The API only checks whether the token is valid and then allows calling every endpoint.

**Analysis:** authentication exists, but authorization is not adequately enforced. The API must check permissions for the action and resource, including scope limits and internal conditions.

Two endpoints belonging to the same service does not mean read permission on one endpoint allows writing on the other.

### 11.4. Job keeps stale user permissions

Lan requests a data export, but Lan’s membership expires before the worker runs. The worker keeps a copy of roles from job creation time.

**Analysis:** handling must follow the execution-time policy. If current user permissions are required, they must be re-checked. If the job runs under its own accepted service authority, the basis and limits of that mode must be clearly defined.

Do not silently use stale permissions indefinitely and log every action as if Lan were still directly performing it.

## 12. Design mistakes to avoid

| Mistake | Consequence | Appropriate design |
|---|---|---|
| Using a personal account for a service | Mixed accountability and lifecycles | Use managed service/workload identities |
| Sharing an identity across functions with different permissions | Large blast radius, hard to revoke | Separate by functional boundary and required trust |
| Sharing permissions between test and production | Weak-environment incident affects production | Separate identities and scope by environment |
| Trusting service name in a header | Actor spoofing | Authenticate via trusted mechanism and map clearly |
| Allowing any action once token is valid | Missing authorization | Check action, resource, scope, and conditions |
| Allowing service with credentials to act for any user | Loss of delegation boundaries | Maintain delegation mechanisms and represented subjects |
| Granting admin permissions so jobs run easily | Far exceeds task needs | Grant exact least privilege and review |
| Allowing free deployment under strong identities | Privilege escalation via executed code | Control who can assume and use the identity |
| Rotating secret while ignoring tokens and compromised workloads | Unauthorized access continues | Remediate leak source, provisioning, and valid evidence |
| Lacking an owner or purpose | No one responsible for revocation | Manage identity as an object with a lifecycle |
| Logging only service name | Missing delegation and resource context | Log executing subject, requester, scope, and outcome |

## 13. Design questions you must be able to answer

1. What does the service do, and which APIs, actions, and resources does it need to access?
2. How are logical identity, running workload, and specific instances distinguished?
3. Does each flow use the service’s own authority or delegated user permissions?
4. Who is allowed to assume the identity, read credentials, or deploy code running under that identity?
5. Where are tenant, environment, and data scopes enforced?
6. How are credentials issued, stored, rotated, and revoked?
7. After revocation, for how long can old tokens or contexts still be accepted?
8. Who is the owner and when must permissions be reviewed?
9. Do logs explain what the service did, for whom, in which scope, and with what outcome?
10. When the service is retired, which accounts, policies, secrets, schedules, and trust relationships must be cleaned up?

## 14. Key takeaways

A service is a software actor that can both call and provide resources. Service, workload, service account, principal, and credential are related but non-identical components.

It must be clearly determined whether a service is using its own permissions or acting on behalf of a user. Service authentication does not automatically grant all permissions, does not prove a user’s identity, and does not replace checking action, resource, tenant, and delegation scope.

A service identity needs a clear purpose, owner, least privilege, and lifecycle. Controlling who can use the identity, managing credentials, and maintaining audit trails are the foundation for safely operating tasks without a directly logged-in human.
