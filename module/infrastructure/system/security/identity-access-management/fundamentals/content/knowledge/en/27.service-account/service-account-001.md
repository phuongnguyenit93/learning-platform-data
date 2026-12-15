# What Is a Service Account?

## 1. An Identity for Software Performing Work

A **service account** is an identity created for an application, service, or automated task to use when accessing resources. It helps systems identify which software is sending a request and decide what that software is permitted to do.

For example, a Java batch job runs every night to read invoice data and generate reports. The work must continue even if the programmer who wrote it changes their password, goes on leave, or leaves the company. Instead of running under a developer's personal account, the job uses a dedicated service account for the report export function.

When the job accesses a database or API, the service account is the identity that can be recorded in authorization decisions and audit logs. Operators remain accountable for the job without needing to embed their personal credentials into the application.

A service account can be used by:

- A backend service calling another service's API.
- A batch job reading data and generating reports.
- A CI/CD pipeline deploying an application.
- A monitoring agent sending operational metrics.
- A data backup or synchronization process.

Naming and implementation details vary across operating systems, databases, container platforms, and IAM systems. What they share is that this identity serves **software operations**, with permissions and a lifecycle that must be clearly managed.

## 2. Where Does a Service Account Fit in the IAM Model?

To understand service accounts, it is necessary to separate four concepts that are often conflated into one.

| Concept | Meaning | Illustrative example |
|---|---|---|
| Identity or principal | The entity recognized by the system to make access decisions | The principal of the `invoice-report-prod` job |
| Credential | Evidence or mechanism used to prove identity | An access token, a private key bound to a certificate, a secret |
| Permission or privilege | An allowed action over a scope of resources | Reading finalized invoices, writing files to the report area |
| Role or permission group | A way to bundle and assign multiple permissions to a principal | A report-data reader role |

A service account is an **identity**, not the password, token, or role itself.

A service account may persist over a long period while its credentials are rotated many times. Replacing a token does not necessarily create a new identity. Conversely, deleting a token from an application configuration does not mean the account has been deleted or other credentials for the same account have been revoked.

Similarly, a service account does not automatically possess administrative privileges simply because it is used by software. Its permissions are determined by policies and associated grants. An account permitted only to read a single data table is still a service account; an account with system-wide administrative privileges is also a service account, but carries far greater risk.

### Authentication and authorization are two separate questions

**Authentication** answers: "Which identity is this request genuinely coming from?" **Authorization** answers: "Is that identity allowed to perform this action on this resource?"

Suppose the job's service account has successfully authenticated to the invoice API. That does not mean it can delete invoices, modify user permissions, or read data across all business units. The API must still enforce policies for each operation type and data scope.

Knowing an account name does not prove identity either. If a client sends a self-declared header such as `X-Service-Account: invoice-report-prod`, the server cannot rely solely on that string to trust that the client is the legitimate job. Identity must be derived from a trusted authentication mechanism and verified by the receiving side.

## 3. How Does It Differ from a User Account?

A user account represents a human being. A service account represents software or an automated function. This distinction affects how credentials are issued, how permissions are designed, and how monitoring and revocation work.

| Aspect | User account | Service account |
|---|---|---|
| Acting entity | A specific person | An application, service, or automated task |
| Typical operation | Interactive via UI, tools, or login sessions | Automated execution, either continuous or scheduled |
| Proof of identity | May use passwords, MFA, passkeys, or other suitable mechanisms | Typically uses credentials or authentication mechanisms suited for machines |
| Basis for permissions | User's job role and responsibilities | Technical needs of the workload on specific resources |
| Lifecycle triggers | Team transfer, role change, departure | Deployment, feature change, environment change, decommissioning |
| Management accountability | Tied to the account holder | Must have an owner who is an accountable person or team |

A service account typically does not need interactive login like a human user. Where the platform supports it, unnecessary login types should be restricted. However, "non-interactive" does not mean "unprotected": its credentials may be used programmatically at high speed and over long durations.

You should not solve an application's inability to enter MFA codes by embedding a personal account password and disabling MFA for that person. Mechanisms built for workloads should be used instead, while tightly controlling who can administer the service account, issue credentials, or modify its policies.

Having a service account owner does not mean the application runs under the owner's personal identity. The owner is the party responsible for explaining the account's purpose, approving permission needs, handling alerts, and confirming when the account is no longer needed.

## 4. Service Accounts, Workload Identity, and Related Terms

**Workload identity** is the broad concept of identifying and authenticating running software. A service account is one way of representing or providing an identity for a workload across many platforms.

One workload may have its own dedicated service account. Multiple replicas of the same service may also share a single logical identity. Conversely, an application may require separate identities for runtime and for the deployment pipeline because the two functions have different permission needs.

Several terms must be understood within the scope of the system in use:

- **Operating system account:** determines which user, group, and local access permissions a process runs with. An account created specifically to run a daemon can be a service account at the OS layer.
- **Database account:** recognized by the database to check permissions on schemas, tables, or operations. This account may be dedicated to an application.
- **IAM platform principal:** the entity that the platform uses to authenticate and assign permissions for APIs or resources it manages.
- **Managed identity or platform-managed identity:** reduces the need for the application to store long-lived credentials itself, though the specific principal and authorization model depend on the platform.
- **OAuth client:** identifies a client in the OAuth protocol. A client acting on its own behalf may be associated with an application identity, but one cannot assume every OAuth client is a service account or shares the same permission model.

Objects across these layers do not automatically collapse into a single identity. A process running under the OS user `report-worker` can still connect to a database using a different account and call an API using yet another principal. You must know precisely which principal each target system sees.

## 5. How Does a Service Account Make a Request?

Consider a model in which a workload obtains a token from a credential issuer. The basic flow consists of the following steps:

1. The workload is bound to a provisioned identity.
2. The workload proves eligibility to receive a credential, such as through a platform mechanism or an assertion from a trusted source.
3. The issuer verifies the request and issues an appropriate token.
4. The workload sends the token when calling the target resource over a protected connection.
5. The resource validates the token and enforces authorization policies.
6. The system logs the identity, operation, resource, and access outcome.

```mermaid
sequenceDiagram
    participant W as Java Workload
    participant I as Credential Issuer
    participant R as Resource API
    W->>I: Request token with proof of identity
    I->>I: Verify workload and issuance conditions
    I-->>W: Scoped, time-limited token
    W->>R: Business request with token
    R->>R: Validate token and access permissions
    R-->>W: Result or denial
```

This is an illustrative model; not every service account uses tokens or a separate issuance service. An application may authenticate directly to a database or use certificates to establish mTLS. In any model, the receiving party still needs a trustworthy basis to identify the principal and evaluate permissions.

Short-lived credentials help limit the window during which a stolen credential can be used. However, if an attacker still controls the workload or the credential issuance path, they can continue obtaining new credentials. Therefore, both the runtime environment and the permission to obtain credentials must be protected, not just token lifetimes reduced.

A token issued for a reporting API should also not be implicitly usable against an administrative API. Constraints such as intended token audience, lifetime, and permission scope must be enforced according to the system's specific mechanisms.

## 6. Example: Designing an Identity for a Java Batch Job

Suppose a Java application `invoice-report` runs nightly to generate reports. Its business needs are:

- Read finalized invoice data within an assigned scope.
- Write new files to the report storage area.
- Publish an event notifying that the report has completed.

It does not need to create users, assign roles, modify invoices, or delete the entire storage area.

The design intent can be described as follows. The fields below are illustrative information only, not deployment syntax for a specific IAM provider:

```yaml
principal: invoice-report-prod
workload: invoice-report
environment: production
owner: finance-platform-team
purpose: Generate nightly invoice reports
allowed_operations:
  - read_closed_invoices_in_assigned_scope
  - create_report_objects_in_assigned_location
  - publish_report_completed_event
```

From those needs, the implementation team maps them to the roles, grants, or policies supported by each target system. If the platform lacks an exact matching role, an appropriate permission scope must be designed or the access pattern reconsidered; do not automatically pick an administrative role for convenience.

### Separating runtime from deployment

A CI/CD pipeline may need to deploy a new version of `invoice-report`. Deployment permissions are not business permissions of the running job.

Two identities should be separated:

| Identity | Responsibility | Typical permissions within required scope |
|---|---|---|
| Deployment identity | Update permitted workloads and configurations | Replace application version, attach configuration within deployment scope |
| Runtime identity | Perform reporting tasks | Read assigned data, create report files, emit events |

If the runtime identity has permission to modify its own policies or grant itself additional permissions, an application vulnerability can become a privilege escalation path. If the deployment identity can replace code or attach a stronger runtime identity, that permission must also be treated as sensitive.

### Separating environments

Development and production environments typically require separate principals. Sharing credentials allows a configuration on a developer machine to become an access path to production data, while also making it difficult for audits to distinguish the source.

A name with the suffix `prod` only helps human readers understand its purpose; it is not a security boundary. The real boundary lies in the principals, policies, trust relationships, and resources enforced by the system.

### Verifying both allowed and denied actions

After assigning permissions, do not verify only that the job can generate reports. You must verify that out-of-scope actions—such as modifying invoices or reading another data area—are denied as designed.

This testing must use appropriate data and environments so as not to cause business impact. The goal is to prove that permissions match requirements, rather than concluding "the application runs, so the permissions must be right."

## 7. Issuing Credentials for a Service Account

A service account does not have to use a password or a long-lived key file. The credential issuance mechanism depends on the runtime environment and target system.

| Approach | Characteristics | What must be managed |
|---|---|---|
| Platform-issued short-lived credentials | The application obtains credentials based on the runtime environment's identity | Which workloads may receive credentials, trust, lifetime, resource permissions |
| Federation | Exchanges proof from one trusted system for credentials in another system | Issuer, subject, token exchange conditions, and trust scope |
| Certificates and private keys | Uses cryptography to prove key possession | Private key protection, issuance, renewal, and revocation |
| Static secrets or keys | Relatively easy to integrate with legacy systems | Secure storage, distribution, rotation, leak detection, and revocation |

When appropriately supported by the environment, automated short-lived credential issuance can reduce the need to distribute long-lived secrets. This does not eliminate managing the owner, permissions, audit, and lifecycle of the principal.

If static secrets must be used, do not place them directly in source code or commit them to a repository. Use controlled secret storage and distribution mechanisms, restrict who can read them, and plan credential rotation. Do not log secrets for debugging purposes.

Do not distribute runtime credentials to an entire team so everyone can conveniently log in under the service identity. When operators need to inspect something, they should use their personal identities with administrative privileges or a scoped impersonation/role-assumption mechanism with appropriate auditing. Permission to use or assume a service account is itself a privilege that must be controlled.

## 8. Lifecycle of a Service Account

A service account should not be created and left to exist indefinitely without an accountable party. At minimum, the lifecycle includes:

1. **Request and purpose definition:** which workload needs the account, why it is needed, and which resources are involved.
2. **Provisioning:** creating the principal in the right environment, recording the owner and a traceable identifier.
3. **Permission assignment:** granting the least privilege required, accounting for indirect permissions and credential-issuance permissions.
4. **Credential issuance and use:** implementing an appropriate authentication mechanism, protecting credentials, and collecting audit logs.
5. **Review and modification:** evaluating permissions when functionality, environment, owner, or sensitivity changes.
6. **Revocation and retirement:** stopping new credential issuance, handling existing credentials and sessions, removing permissions, and preventing automation from recreating old access.

Rotating credentials and reviewing permissions are two distinct tasks. Rotation replaces authentication proof; it does not automatically reduce excessive permissions. A new token for the same service account can still inherit overly broad permissions if policies are not changed.

When a workload is decommissioned, merely removing application configuration does not guarantee the principal is revoked at the target system. Conversely, deleting the principal does not guarantee all issued tokens or active sessions immediately become invalid. Handling must follow how each system performs authentication, authorization, and session management.

## 9. Audit and Accountability When Multiple Instances Share an Account

Audit logs should indicate which principal performed what action, on which resource, when, and with what outcome. For service accounts, logs also need information that helps trace back to the workload source: environment, instance, execution ID, or request ID when supported by the system.

If ten replicas share `invoice-report-prod`, the principal identifies the application function, but on its own it does not indicate which replica sent the request. It may be necessary to correlate audit logs from the credential issuer, platform logs, and application logs to identify a specific execution.

This differs from sharing one service account across multiple unrelated applications. In that case, permissions tend to accumulate, making it hard to distinguish who needs which permission and difficult to revoke access without impacting other applications.

The granularity of identity separation should reflect boundaries of function, environment, permissions, and traceability needs. It is not necessary to create a long-lived principal for every short-lived process; however, workloads with different needs and trust levels should not be lumped together merely to reduce account count.

Auditing must also track administrative activity: who created the account, who issued credentials, who modified policies, and who authorized a workload to use the identity. A business request carrying a service identity may trace back to an earlier administrative change.

## 10. Common Misconceptions

### "A service account is a shared password"

The account is the principal; a password or secret is only one form of credential. Broadly sharing a secret eliminates control over who can act under that identity.

### "Internal software can use an admin account"

Network location does not replace permission boundaries. When an application is exploited or a credential is leaked, the blast radius depends on the service account's effective permissions.

### "Creating a separate account already achieves least privilege"

Separating identities helps establish boundaries and traceability, but permissions must still be restricted. A dedicated account with a full-access role still violates the principle of least privilege.

### "No human logs in, so no owner is needed"

Precisely because the account runs automatically and can outlast multiple staff turnovers, a clear owner is needed to handle alerts and decide when to retire it.

### "Successful login means permission to do anything"

Authentication only establishes identity. Permissions for actions, resources, and data must still be evaluated separately.

### "Using automated credentials eliminates credential risk"

Short-lived credentials can still be abused while valid. If the runtime environment or permission to obtain credentials is compromised, an attacker can continue obtaining new credentials. Automation reduces some operational burden, but does not replace access control.

### "Just rename the account to repurpose it for another application"

The display name does not determine all permission relationships. Repurposing an account may retain old grants, trust relationships, or credential issuance paths. New requirements must be re-evaluated based on actual identity and permissions.

## 11. How to Recognize a Manageable Service Account Design

For every service account, the operations team should be able to explain: which workload uses it, who is accountable for it, how it receives credentials, which resources it can access, and how it will be revoked.

A sound design allows rotating credentials without arbitrarily changing identities, changing owners without introducing personal accounts into runtime, and changing application features while reviewing permissions. Auditing must make it possible to connect machine activity back to human administrative decisions.

Service accounts provide a clear boundary between the software performing the work and the people managing that software. The value of this boundary is realized only when paired with least privilege, suitable authentication mechanisms, clear ownership, and end-to-end workload lifecycle management.
