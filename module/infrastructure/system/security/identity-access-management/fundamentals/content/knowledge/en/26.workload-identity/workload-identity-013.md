# How is human identity different from workload identity?

## 1. Two types of subjects that both need IAM

In identity and access management, a **human identity** represents a person, while a **workload identity** represents a software component executing work. Both need to be identified, authenticated, authorized, monitored, and revoked, yet they do not share the same lifecycle or ways of proving identity.

For example, a payment system has the following subjects:

- Lan is an accounting employee who signs in to view invoices and request refunds.
- `payment-api` is a service receiving payment requests from applications.
- `settlement-job` is an automated task reconciling transactions every night.
- A CI/CD run builds and deploys a new version of `payment-api`.

Lan is a human subject. The remaining three components are workloads. Who created or operates them still needs to be recorded, yet a workload does not become a human identity merely because a person is accountable for it.

This distinction determines which authentication method the system uses, whom permissions belong to, and what must be disabled when an employee leaves or a service is compromised. Sharing accounts across all cases makes those decisions difficult to enforce and difficult to audit.

## 2. Distinguishing identity, account, and credentials

Before comparing, separate three concepts often used interchangeably.

| Concept | Meaning | Example for humans | Example for workloads |
| --- | --- | --- | --- |
| Identity | Represents the subject within a trust context | Employee Lan in the organization | Service `payment-api` in the production environment |
| Account or principal record | System object used to manage a subject's attributes and permissions | Employee account in the identity management system | Service account or principal registered for the service |
| Credentials | Data or means used to prove identity | Passkey, password combined with additional factors, certificate | Token, certificate and private key, or platform-issued credentials |

A person can have multiple accounts for different contexts, such as a regular account and an administrative account. A workload can also have multiple concurrently running instances using different credentials while representing the same service identity.

Therefore, do not equate an identity with a specific token. When a token is rotated, the logical identity can remain unchanged. Conversely, two parties sharing one credential can make the system see only one principal even though multiple people or different programs are actually using it.

A **principal** is an entity to which the system can attach permissions and make access decisions. This term can apply to both humans and workloads; the word principal does not by itself indicate subject type.

## 3. Core comparison table

| Aspect | Human identity | Workload identity |
| --- | --- | --- |
| Represented subject | A human being | A service, process, task, or software execution run |
| Lifecycle origin | Hiring, contracting, role changes, offboarding | Deployment, startup, scaling instance count, job completion, service retirement |
| Interaction mode | Can participate in sign-in, confirmation, and account recovery | Usually needs automated operation without a human confirming each call |
| Identification basis | HR records or identity verification workflows, plus sign-in mechanisms | Evidence from runtime environment, workload registration, or trusted bootstrap mechanisms |
| Typical authentication | Sign-in via IdP, MFA, passkey, or certificate depending on design | Time-limited tokens, mTLS, workload-issued credentials, or identity federation |
| How permissions are organized | By job duties, department, role, and user context | By software function, dependent resources, environment, and execution run |
| Accountable governing party | The user themselves along with relevant management units | The team or owner of the workload, even though they are not the executing principal |
| Required access trail | Which person performed the action and in which session | Which workload, instance, or job executed; which user was represented if any |
| Prominent risks | Phishing, session hijacking, user privilege abuse | Secret leakage, workload compromise, overly broad identity issuance configs, shared credentials |

These are design differences, not rules dictating that credentials for the two types must have different formats. Both users and workloads can use tokens or certificates. A credential's meaning depends on which subject it represents and how it is issued, verified, and used.

## 4. Human identity is tied to people and individual accountability

### 4.1. Lifecycle follows organizational relationship

An employee account typically starts from an employment or contractual relationship. When that person changes departments, changes duties, or leaves, the organization must update or revoke permissions accordingly.

A common model is joiner–mover–leaver:

1. **Joiner:** create account and grant permissions needed for the initial role.
2. **Mover:** change permissions when duties or working relationships change.
3. **Leaver:** disable access capability when the relationship ends.

An account existing for years does not mean every permission and every sign-in session should last that long. Permissions need review; sessions and credentials must be managed according to the risk level of actions.

### 4.2. Users can be asked to participate in authentication

Humans can interact with authentication devices, accept a challenge, or re-confirm before sensitive actions. Therefore, MFA and context-based step-up authentication are appropriate tools in many human identity flows.

Not every user API request must show an MFA screen. Typically, a user signs in to establish a session or receive credentials, and applications use them per policy. Re-authentication requirements depend on action, time, risk, and session design.

### 4.3. Accountability is more than knowing a username

A dedicated account links events to a person, yet context is still needed: timestamp, session, device, authentication mechanism, and action. When an account is compromised, logs prove the account's credentials were used; they do not by themselves prove the owner intentionally performed that action.

Therefore, personal accounts should not be shared among multiple people. Nor should a program silently use that account for automated operations, because logs will struggle to separate direct human actions from program actions.

## 5. Workload identity is tied to execution function

### 5.1. Lifecycles can be short and change rapidly

A service instance may exist for only a few minutes, while the logical service exists for years. A CI/CD job may finish immediately after completing deployment. IAM for workloads must handle automated credential issuance and rotation without relying on human sign-in per run.

Distinguish:

- **Logical service identity:** indicates this is production `payment-api`.
- **Execution session identity or identifier:** helps distinguish specific instances, containers, or runs when needed.

Not every architecture needs a separate authorization principal per instance. However, if multiple instances share a service identity, the system should still have a way to record execution sessions suited to investigation and operations. Do not claim a shared token uniquely identifies each process if the actual design does not supply that information.

### 5.2. No human stands by for every access

A nightly reconciliation task must acquire credentials on its own or use an authentication mechanism designed for it. Forcing a job to enter a password and wait for human MFA approval on every run breaks automation, and easily leads to saving personal credentials in config to bypass the workflow.

Workloads can use evidence from the platform or runtime environment to obtain time-limited credentials. The system can verify attributes such as environment, service account, or runtime context before issuing an identity. This approach still carries trust assumptions; credentials do not appear without an issuing source or bootstrap mechanism.

### 5.3. Workloads still need human owners

A non-human identity does not mean an unowned identity. Each workload needs an owning team or point of contact to explain its purpose, approve permissions, handle incidents, and retire the identity when the software ceases operating.

The owner can change without changing the entire service identity. When an engineer changes teams, the new team can take over the workload; the service should not stop running simply because that engineer's personal account was disabled.

## 6. Why not use personal accounts for programs?

Suppose Lan generates an access token from her own account and puts it into the reconciliation task. The task may run, yet the design ties automated operations to Lan's permissions and lifecycle.

Problems that can emerge:

| Problem | Concrete example |
| --- | --- |
| Broader permissions than the task needs | Lan can view many data types, whereas the job only needs to read settled transactions |
| Misaligned lifecycle | Lan leaves the company and token revocation breaks the job |
| Difficult accountability | Logs show only Lan's account, unclear whether Lan acted or the job executed |
| Difficult handover | Changing maintainers requires replacing credentials in multiple places |
| Credential leak causes broad impact | A secret taken from the pipeline can unlock access beyond job scope |

A better design creates a dedicated identity for `settlement-job`, granting exact permissions to read transactions needing reconciliation and write results to a designated location. Lan or Lan's team is recorded as the workload manager, rather than becoming the principal the job borrows for access.

Using a service account is also insufficient if that account is shared across dozens of applications with system-wide admin rights. The goal is separating permissions and lifecycles by actual responsibility, not merely renaming accounts.

## 7. Authentication: the medium may look the same, the meaning differs

### 7.1. Do not classify identity solely by token

A JWT can represent a user, an application, or a context containing both. A certificate can also represent a person, a device, or a service depending on how it is issued and verified.

When accepting credentials, the system needs to understand the issuer's contract: who the subject is, which resources the credential is intended for, whether it is still valid, and which attributes are trusted. Do not assume a field named `sub`, `user`, or `client` always carries the same meaning across all issuers.

### 7.2. User MFA does not protect workload credentials

Lan may sign in with MFA before configuring a pipeline. That protects Lan's sign-in activity, but does not mean secrets the pipeline stores afterward are protected from copying or runtime abuse.

Conversely, a workload using two static secrets does not automatically provide guarantees equivalent to a properly designed user MFA mechanism. Evaluate factors, trusted sources, protection methods, and subject bindings rather than counting credential fields.

### 7.3. Reducing static secrets does not mean no credentials remain

A workload identity mechanism can relieve applications from keeping long-lived passwords in config files. Nonetheless, keys, tokens, certificates, or evidence still exist in one or more system components.

Credential-issuing endpoints, transport channels, and memory or files holding credentials during use still need protection. Stolen short-lived credentials can still hold value while valid, depending on bindings and resource-side checks.

## 8. Authorization: software function and user duties

Human identities are generally authorized according to user duties. Workload identities are generally authorized according to software technical or business functions. Both must follow least privilege.

Example:

```text
User Lan:
  Can request refunds within assigned business scope.

Workload payment-api:
  Can call the refund-execution endpoint of payment-ledger.
  Cannot edit HR records.

Workload settlement-job:
  Can read settled transactions and write reconciliation reports.
  Cannot create refund requests.
```

This is a conceptual policy description, not product configuration syntax.

RBAC or ABAC can apply to both identity types. For humans, attributes may be business group and scope of responsibility; for workloads, environment and service function. Do not assume RBAC is only for humans or ABAC is only for machines.

Separating principals between development and production also prevents a less-controlled environment from gaining permissions over production data merely by sharing an application name. Environment must be determined from a trusted source, not an arbitrary parameter sent by the caller.

## 9. When a request involves both a user and a workload

Many actions cannot be described by only one identity type. Lan clicks “Refund,” the app sends a request to `payment-api`, and that service calls `payment-ledger`. At least two questions arise:

1. Is `payment-api` an authorized service permitted to call `payment-ledger`?
2. Is the user whom the service is representing permitted to refund this specific transaction?

Service authentication answers only part of this. If every request passing through `payment-api` gets refunded regardless of user permissions, the service has become a privilege-escalation path.

```mermaid
sequenceDiagram
    participant U as User Lan
    participant A as Payment API
    participant L as Payment Ledger
    U->>A: Refund request and user context
    A->>A: Authenticate and validate initial request
    A->>L: Authenticate workload and forward protected delegation context
    L->>L: Verify caller is an authorized service
    L->>L: Verify user permissions, tenant, and transaction
    L-->>A: Result
    A-->>U: Result for user
```

The diagram shows logical checks. Context-forwarding mechanisms vary across architectures; forwarding the raw incoming token is not always valid. A token intended for `payment-api` may not be accepted at `payment-ledger`. Forwarding, token exchange, or using another delegation mechanism must follow the system contract.

User context should not simply be a header like `X-User: lan` that any caller can edit. The receiving service must have a basis to trust that context and know which intermediary passed it. Gateways or proxies must also control stripping and resetting headers belonging to their trust domain.

In logs, distinguish the **represented subject** from the **acting executor**. Specific field names depend on the system; the key is not losing track of the intermediate workload when preserving user identity, or losing track of the user when logging only service identity.

## 10. Does the workload hold its own permissions or delegated authority?

These two modes must be distinguished in policy.

### 10.1. Acting under the workload's own permissions

`settlement-job` runs on schedule and reads settled transactions. No signed-in user is being represented by the task on each run. The task uses permissions granted to its own identity.

Who enabled the schedule or approved deployment remains important audit data. However, do not create a fake user identity just to make job logs look like interactive operations.

### 10.2. Acting on behalf of a user

`payment-api` processes Lan's refund request. In this case, `payment-api`'s inter-service calling permissions do not automatically grant Lan permission over every transaction. The system must also verify delegation scope, Lan's permissions, and business conditions.

Allowing the refund can be envisioned as:

```text
Allow refund when all hold simultaneously:
  Calling workload is permitted to use the refund function.
  User or delegation context has been verified.
  User is permitted to refund for this tenant and transaction.
  Action falls within accepted delegation scope.
  All mandatory business conditions are met.
```

This illustrates the example, not a uniform formula across all systems. Some architectures use pre-approved grants or consent; in those cases, the system must verify the corresponding grant and its constraints.

### 10.3. Asynchronous tasks after the user session ends

A user may request generating a report taking several minutes. A queue-processing worker continues the work after the browser closes. This case must explicitly define whether permissions were captured at request intake or must be re-checked at execution time, and what happens if the user's permissions are revoked while waiting.

Do not assume the browser session stays alive forever, or store user passwords in the queue to sign in again. The task needs a dedicated workload identity and a protected work or delegation representation with appropriate scope and lifetime.

## 11. How do lifecycle and permission revocation differ?

| Event | For human identity | For workload identity |
| --- | --- | --- |
| Employee leaves | Disable account, handle sessions and person's permissions | Change owner if needed; review credentials or configs that person could control |
| An instance stops | Does not directly decide user account lifecycle | Stop issuance or renewal for the instance per design; handle still-valid credentials |
| Application retired | User may still need accounts for other apps | Retire service identity and unneeded permissions and trust links |
| A credential leaks | Handle credentials, sessions, and account impact scope | Handle credentials, runtime environment, and ability to keep requesting new credentials |
| Business function changes | Review user's roles and duties | Review permissions according to software's new function |

Revocation must also distinguish blocking new issuance, blocking renewal, and invalidating existing credentials. A short-lived token does not mean immediate revocation across all services. Established connections or sessions may have separate re-evaluation rules.

For a compromised workload, merely rotating tokens may be insufficient if the controlled process retains permission to request new tokens. Address the identity-issuance basis, execution environment, or resource policies appropriate to the situation.

For humans, changing a password should also not be assumed to have terminated every session and every derived credential. Actual effect depends on the system's session management and revocation mechanisms.

## 12. Cases commonly misclassified

### 12.1. “This account is named robot so it must be a workload identity”

A name is insufficient to determine subject type. An account named `robot-admin` using a password shared by the whole team is an unaccountable design. Examine who uses it, what it represents, and how permissions are governed.

### 12.2. “An engineer triggered the job so the job has the engineer's identity”

The initiator and the executing principal are two separate facts. A deployment may be approved by Lan yet executed using the pipeline's identity. Logs should preserve both the approval trail and the executing identity, rather than merging them into one.

### 12.3. “A service account has an owner so it is a human identity”

The owner is the governance contact. The subject represented by the service account can still be a service. Separate governance metadata from information used to make runtime access decisions.

### 12.4. “Every device is a workload”

Device identity represents a device or corresponding managed entity; workload identity represents executing software. One device can run multiple workloads and be used by multiple people. Depending on architecture, access decisions may require user, device, and workload together.

### 12.5. “On the same internal network so no need to distinguish identities”

Network location does not tell who the caller is or what it is allowed to do. Another workload on the same network may have completely different functions and permissions. Network controls help restrict access paths, but do not replace identity and authorization at resources.

## 13. Questions to answer when designing

To choose the right model, start from specific subjects and actions:

1. Is this action requested directly by a human, performed by an automated program, or both?
2. Which principal needs to appear in authorization decisions, and which person or team owns that principal?
3. What basis does the system have to trust the identity: user sign-in, environment evidence, or another mechanism?
4. What resource scope and lifetime do credentials have; who can fetch, store, or use them?
5. Does the workload operate under its own permissions or represent a user within a defined scope?
6. When a user changes roles, an instance stops, or an application retires, which permissions must change?
7. Do logs distinguish initiator, executing workload, and affected resource object?

For example, for a job reading reconciliation data, the answers might be: workload runs automatically under its own permissions, identity issued by platform based on runtime context, read-only permissions for required dataset, finance team owns it, and each run carries a correlation ID in logs. Once described this way, selecting tokens, certificates, or credential issuance mechanisms has a clear basis.

## 14. Key takeaways

Human identity and workload identity differ primarily in the represented subject and governance lifecycle. Humans can participate in sign-in and interactive confirmation; workloads require automated authentication based on a trust foundation suited to the execution environment.

Both require least privilege, protected credentials, revocation capability, and auditing. A single request can simultaneously carry human and workload identities; keeping both roles distinct enables accurate permission checks, prevents services from becoming privilege-escalation paths, and pinpoints accountability when investigating events.
