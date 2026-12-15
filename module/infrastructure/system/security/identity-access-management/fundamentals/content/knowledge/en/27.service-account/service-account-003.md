# Service Account Scope

## 1. What Scope Does a Service Account Cover?

A service account is a technical identity used by a workload to authenticate and access resources. For example, a report aggregation job needs to read invoice data without depending on an operator's personal account.

**Service account scope** in IAM design is the boundary within which that technical identity is permitted to operate: which workload it serves, in which environment, which actions it performs on which resources, and under what conditions. This scope emerges from policies and identity-usage mechanisms; it does not necessarily exist as a single attribute named `scope` on the service account object.

A clear requirement might be:

> The production invoice reporting job is permitted to read input files in the dedicated invoice data area; it must not modify source data, read HR reports, or alter IAM policies.

Conversely, a description like "service account for the reporting system" is insufficient to define permission boundaries. It states the purpose without specifying resources, actions, or entities allowed to use the account.

In practice, the word scope is easily applied to several different concepts:

| Aspect | Question to answer | What must not be assumed |
| --- | --- | --- |
| Identity scope | Which tenant, project, domain, or namespace is the account created in? | The creation location automatically limits all access permissions |
| Usage scope | Which workload or principal is allowed to use this identity? | Knowing the account name equals permission to use it |
| Resource scope | Which resources can the identity access? | Only resources in the account's creation location can be accessed |
| Action scope | What can the identity read, write, delete, or administer? | A well-named role definitely contains only the required permissions |
| Credential scope | Where, for what purpose, and for how long can the current token or session be used? | A narrow token proves the entire service account always has narrow permissions |

The goal of this lesson is to define these boundaries and avoid granting broader permissions than the workload's mission requires.

## 2. Where an Identity Is Created Is Not the Entire Access Boundary

A platform may place a service account inside a project or namespace for organization, naming, and lifecycle management. However, access permissions are still governed by associated policies.

For example, `sa-report-prod` is created in the reporting project but can be granted read permissions on data in the finance project if the platform and organizational policy permit. Conversely, residing in the reporting project does not prove it has permission to read every resource in that project.

Similarly, an identity belonging to a specific namespace may be granted permissions on resources outside the namespace or outside the orchestration system through appropriate bindings. To determine the actual scope, one must examine policies and trust relationships rather than looking only at the account name or creation location.

Permissions can also come from multiple sources: direct bindings, group memberships, resource policies, inheritance from parent scopes, or a session assuming another identity. One should not conclude an account has least privilege simply because its direct bindings look narrow.

Evaluation order for allow, deny, conditions, and session limits depends on the platform. There is no single simple union or intersection formula that applies verbatim to every IAM system. You must verify the effective permission calculation mechanism of the system in use.

## 3. Separating Service Account Permissions and Permissions to Use the Service Account

A service account can appear on both sides of an authorization relationship:

- It is a **principal** permitted to access data or APIs.
- It can be a **protected target** when other humans or workloads request to use it, create credentials for it, or change its configuration.

For example, `sa-report-prod` has permission to read the invoice data store. A pipeline has permission to deploy jobs running under that identity. Anyone controlling the pipeline may therefore have an indirect path to the data, even if their personal account lacks direct read permission.

```mermaid
flowchart LR
    U[Deployer person or team] -->|Modifies and releases code| W[Reporting job]
    W -->|Allowed to run under identity| S[sa-report-prod]
    S -->|Reads granted data| D[Invoice data]
    C[Principal allowed to create credentials] -->|Obtains credentials per policy| S
```

The diagram illustrates permission usage paths that require governance; it does not mean every job-modification permission automatically grants token retrieval across every platform. Actual capability depends on the deployment mechanism, runtime identity, and additional controls.

A concrete example from Google Cloud is the risk of privilege escalation via impersonation, key creation, or modifying resources attached to a high-privilege service account. The general takeaway is to control both the use of the identity and the permissions held by that identity. [Google Cloud: Best practices for using service accounts securely](https://docs.cloud.google.com/iam/docs/best-practices-service-accounts)

The following capabilities must be evaluated separately rather than lumped together under a single "manage service account" label:

| Capability | Impact on permission scope |
| --- | --- |
| Using a service account for a workload | Allows the workload to run with the permissions granted to the identity |
| Obtaining credentials or impersonating | May allow a principal to perform actions under the target identity |
| Creating or exporting keys | May create a path to use the identity outside the intended runtime environment |
| Modifying the service account's policy | May change which entities are allowed to use or administer the identity |
| Modifying target resource policies | May expand the permissions enjoyed by the identity |
| Modifying code running under the service account | May alter behavior that exercises existing permissions |

Permission names, granularity, and concrete effects must be verified against the platform. Do not assume that everyone managing metadata holds all capabilities in the table, or that management permissions are completely unrelated to data access.

## 4. Narrowing Both Resources and Actions Together

To constrain a service account, first describe the job in terms of **action-on-resource** pairs, then add necessary conditions.

Suppose the `invoice-report` job performs three business steps:

1. Read input invoice files for a reporting period.
2. Compute in memory or in the job's temporary area.
3. Write results to the designated reporting area.

Permission design must distinguish between input and output areas:

| Resource | Required permissions | Out-of-scope permissions |
| --- | --- | --- |
| Input invoice data | Read objects to process; list if the retrieval pattern requires it | Overwrite, delete, or alter policy |
| Report output area | Create results per the export design | Administer the entire repository or read other departments' data |
| Logging system | Emit application logs via supported mechanisms | Delete audit logs or disable log collection |
| IAM configuration | No modification permissions needed for this business flow | Self-grant roles, create keys for other identities |

List permission needs separate scrutiny. An account that only needs to read a known object name might not need to list the entire repository. Conversely, a library that discovers input files might genuinely need list permission within an appropriate scope. Do not add permissions purely for convenience, yet do not overlook real operational dependencies.

"Read-only" can still be a very broad permission if applied to all sensitive data. A narrow scope must consider the volume of resources, data classification, and exposure impact—not merely whether the account can write.

### When the system does not support fine enough granularity

Not every service supports policies down to individual rows, paths, or prefixes. A string like `invoices/*` in a design document does not create an actual boundary if the target API does not enforce that condition.

When isolation is needed and policy mechanisms are not granular enough, it may be necessary to separate data stores, separate resources, place an authorization-enforcing intermediary API in front, or choose another data model. Naming conventions should not be treated as proof that access has been restricted.

## 5. Conceptual Policy Example

The example below describes a **read-only input data task** of the reporting system. This is pseudoconfiguration to express intent, not a schema or permission set directly deployable on a product.

```yaml
# Pseudoconfiguration: verify against the platform's IAM mechanism.
serviceAccount: sa-invoice-reader-prod
purpose: Read input invoice data for the reporting job

useBinding:
  allowedWorkload: runtime/prod/invoice-report
  allowedEnvironment: production

resourceBinding:
  principal: sa-invoice-reader-prod
  actions:
    - object.read
  resource: data/prod/invoices/input/*

credentialConstraints:
  intendedAudience: invoice-data-api
  maximumLifetimeSeconds: 900
```

`object.read`, the resource pattern, and the constraint fields are illustrative symbols. You must verify that the target service supports restricting down to the desired resource scope, that the credential issuer enforces the corresponding audience and lifetime, and that the actual workload carries the declared identity.

This policy expresses two distinct decisions: which workload may use the service account, and which resources the service account may read. The lifetime section bounds a single credential; it does not replace data bindings.

Because the example lists only one allow, it does not prove an absolute deny exists against every other action. If the service account also receives a broad role elsewhere, effective permissions can exceed the intent in this example. All applicable permission sources must be examined.

If the job also needs to write reports, the exact write permission on the proper output area must be granted as designed; do not turn the input scope into repository-wide admin permissions to solve that need.

## 6. OAuth Scopes, Audience, and Lifetime Do Not Replace IAM Policies

In OAuth 2.0, the `scope` parameter expresses the access scope requested by the client or granted by the authorization server to a token. Scope values are defined by the authorization server and are case-sensitive. One should not guess meaning from scope names while ignoring the API contract. [RFC 6749, Section 3.3](https://www.rfc-editor.org/rfc/rfc6749.html#section-3.3)

In this lesson, distinguish among:

- **IAM permissions of the service account:** what the identity is allowed to do per policies at the target system.
- **Scope or session restrictions:** a specific credential can be further restricted in operation types.
- **Audience:** the intended recipient of the token based on the token type and authentication mechanism in use.
- **Lifetime:** how long the credential remains accepted per system rules.

For instance, a token valid for 15 minutes that carries permission to delete all data can still cause major damage within those 15 minutes. A token with the right audience also does not prove the identity can only read a single directory. Each mechanism addresses a different part of the access requirement.

A token with a read scope does not automatically grant permission to read a resource if the API also requires an IAM permission the principal lacks. Conversely, if a service account holds broad permissions and a consumer can obtain a broader token, the fact that an application currently requests a narrow scope does not guarantee the service account itself is constrained.

The exact relationship among scopes, roles, resource policies, and sessions must follow the product's mechanics. Some systems do not use OAuth scopes for service accounts; every platform should not be forced into the same model.

## 7. Choosing Boundaries by Workload and Environment

A single service account shared across multiple functions accumulates the permissions of all those functions. When one workload is compromised, the remaining workloads may be affected through the shared permissions.

Suppose the system has three tasks:

| Workload | Illustrative identity | Primary scope |
| --- | --- | --- |
| Read production input data | `sa-invoice-reader-prod` | Read input invoice data |
| Export production reports | `sa-report-writer-prod` | Write results to the report area |
| Deploy application | `sa-invoice-deployer-prod` | Update the target application per deployment workflow |

Separating identities by task is meaningful when those tasks have separate execution and authorization boundaries. If the same process can freely use all three credentials, creating three account names alone does not achieve the desired isolation.

Development, staging, and production environments typically carry different risk levels and administrative permissions. Using one service account with both development and production permissions turns a compromise in a less-protected environment into a path toward production.

However, it is unnecessary to automatically create a service account per ephemeral instance. Multiple replicas of the same workload sharing the same purpose and trust boundary can share a logical identity, while logs retain instance or session information for traceability. The criterion for separation is differences in task, permissions, and trust level—not simply process count.

Account names should help humans recognize purpose and environment, yet names only aid governance. A name containing `prod` will not prevent a development workload from using the account if policy still permits it.

## 8. Checking Indirect Permission-Expansion Paths

A service account may hold only a data-reader role yet still carry major impact if permitted to create credentials for a stronger account. Therefore, scope checks must examine actions that yield additional permissions, not just the list of data APIs currently called.

Questions to answer include:

- Can the account use or impersonate other identities?
- Can the account modify policies, group memberships, or trust configurations?
- Can the account create keys or credentials for a higher-privilege identity?
- Can the account modify code or configuration of a workload running under a stronger identity?
- Can the account read secrets containing credentials for other systems?

For example, permission to read a single secret is still highly sensitive if that secret holds database administrator keys. An API scope of "read one object" does not reflect the full permission scope reachable from that object's contents.

Similarly, a deployment account may not hold direct data-read permissions, yet if permitted to deploy arbitrary code into a service that can read data, this indirect path must be evaluated. Code approval workflows, pipeline protections, and runtime identity constraints are all part of scope design.

## 9. Verifying Scope with Both Allowed and Denied Requests

A successful request only proves the business flow works. To evaluate boundaries, you must also identify actions close to the task that must fail.

For `sa-invoice-reader-prod` in the read-only example:

| Request | Expected outcome | Boundary verified |
| --- | --- | --- |
| Read a granted input invoice object | Succeeds | Permissions needed for business work |
| Overwrite or delete input data | Denied | Actions |
| Read HR data | Denied | Resources and data domain |
| Development workload requests production identity | Denied | Allowed caller and environment |
| Create credentials for an administrative account | Denied | Permission-expansion path |
| Use token at an unintended recipient | Denied per token contract | Audience |
| Use credential after expiration | Denied | Credential lifecycle |

Denials must stem from the control under evaluation. For instance, a network error does not prove the resource policy is right; object-not-found does not prove the account lacks read permission on it. You must examine the effective principal, requested resource, and authorization evaluation reason if the platform provides it.

When a required operation is denied, identify the missing permission and actual dependency, then fix the exact binding. Granting an administrative role to make the error disappear typically pushes scope far beyond initial intent.

## 10. Maintaining Scope Across the Service Account Lifecycle

Permission scope can gradually expand as a system adds features, moves data, or alters pipelines. Therefore, scope must be governed as an owned decision, not just an account-creation configuration.

Governance records should indicate purpose, accountable team, consuming workload, environment, key permissions, and rationale. This information supports lifecycle management; none of it needs to be stuffed into tokens or access logs.

When modifying permissions:

1. Reconcile new actions against workload mission and resource boundaries.
2. Determine whether adding permissions changes trust levels or creates a path to use another identity.
3. Check inherited permissions and other bindings to avoid assuming a local change narrowed all permissions.
4. Verify allowed flows and critical out-of-scope requests.
5. Record the change and monitor access after deployment.

When reducing permissions or retiring a workload, review resource bindings, identity usage bindings, long-lived keys, and active sessions. Deleting a key does not necessarily block a workload using another credential retrieval mechanism. Deleting a new-credential issuance binding does not automatically invalidate all already-issued tokens immediately.

When policy changes take effect, whether tokens can be revoked, and how existing sessions check permissions all depend on the platform. Revocation plans must align with real mechanics rather than extrapolating from a single delete operation.

## 11. How to Articulate a Testable Scope

Instead of saying "reporting account, read-only permissions," state:

> `sa-invoice-reader-prod` serves the production invoice report input-reading job. Only approved runtimes may use this identity. The account reads solely the input invoice data area and holds no permission to modify data, administer policies, or obtain credentials of other identities. Credentials are issued for the designated audience with a lifetime governed by operational policy. Inherited permissions and identity-usage paths must be included in scope verification.

This description links the workload, allowed identity users, actions, resources, and credential lifecycle. It forms the basis for translating business requirements into concrete policies and verifying that least privilege is enforced.
