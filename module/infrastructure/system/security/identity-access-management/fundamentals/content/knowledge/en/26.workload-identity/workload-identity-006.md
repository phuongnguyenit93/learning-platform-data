# Cloud workload identity

**Cloud workload identity** is how an application, service, container, or automated job obtains an identity recognized by a cloud platform to access resources. Instead of placing a long-lived access key into source code, the system binds the workload to a managed identity or establishes a trust relationship with the workload's identity source, then issues appropriate credentials at runtime.

For example, the `invoice-reader` service needs to read invoices from cloud storage. The service does not need a developer's personal account, nor does it need administrative permissions over the entire cloud account. It needs a dedicated production identity, permitted to read the exact invoice data area and trackable in access logs.

In IAM, the goal is to govern who or which component is accessing resources, why the workload is allowed to use that identity, what permissions the identity holds, and how to revoke access when the workload stops operating.

## 1. Identity, credentials, and permissions are three separate parts

A workload having a name or label does not mean it already has cloud access permissions. Distinguish:

| Component | Role | Example with invoice-reader |
|---|---|---|
| Workload identity | Represents the running software or task | Identity dedicated to the production invoice-reading service |
| Runtime environment evidence | Helps the platform recognize the appropriate workload | Token issued by a trusted platform or runtime credential retrieval mechanism |
| Trust relationship | Defines which workload may use the identity or exchange for credentials | Accepts only the designated ServiceAccount in the production cluster |
| Resource-usage credentials | Authentication info for calling cloud services | Access token or temporary credential set used to sign requests |
| Permission policy | Defines allowed actions and resources | Read objects in the invoice area, no delete or modify |

Short-lived credentials are not always a JWT that the application sends as a Bearer token. Depending on the platform, the application may receive an access token or a set of temporary credentials to sign requests according to the cloud service protocol.

Workload identity is also not the identity of the user calling the application. If Mai opens an invoice via `invoice-reader`, the system may need to check both Mai's permission on the invoice and the service's cloud permission on the storage repository. The service being able to read an object does not by itself prove Mai is allowed to view it.

## 2. Two common models

### Identity managed by the cloud environment

The platform attaches an identity to the resource running the application, such as a VM, task, or managed service. The application uses an SDK or platform-provided mechanism to obtain credentials for that identity.

In this model, operators do not have to place a personal account's long-lived key into application configuration. However, you must know the exact boundary to which the identity is attached: VM, task, Pod, or another resource. If multiple applications share that boundary, they may share the granted access.

### Federation from another identity source

Workloads running in Kubernetes, CI/CD systems, on-premises, or other clouds can hold identity evidence from a source trusted by the target cloud. The federation mechanism checks the evidence and binding conditions before granting the workload access with corresponding permissions.

For an OIDC-based federation flow, checks typically involve issuer, subject, audience, and configured attributes. However, not every workload identity mechanism uses the same OIDC flow or the same parameter names.

Google Cloud Workload Identity Federation, for instance, supports granting permissions directly to federated principals or accessing via service account impersonation; impersonation should not be treated as a mandatory step in every implementation. See [Google Cloud: Workload Identity Federation](https://docs.cloud.google.com/iam/docs/workload-identity-federation).

## 3. An illustrative federation flow

Suppose `invoice-reader` runs in a production Kubernetes cluster and needs to access an invoice store in the target cloud:

```mermaid
sequenceDiagram
    participant W as invoice-reader
    participant P as Identity source platform
    participant C as Cloud identity service
    participant R as Invoice store
    W->>P: Obtain identity evidence for workload
    P-->>W: Evidence with appropriate scope and lifetime
    W->>C: Request credentials per federation relationship
    C->>C: Verify source and identity usage conditions
    C-->>W: Short-lived credentials per cloud mechanism
    W->>R: Authenticated request
    R->>R: Evaluate permissions on action and resource
    R-->>W: Return data or deny
```

This is a custom logical flow to explain responsibilities. An SDK, agent, or platform service may perform several steps on behalf of the application. The diagram does not require applications to manually download, parse, and exchange tokens with hand-written code.

There are two separate decisions to verify during integration:

1. Is the current workload allowed to use the chosen cloud identity?
2. With that identity, is the request allowed to read the requested invoice object?

If the first step succeeds but read permission has not been granted, requests to the storage repository are still denied. If read permission is granted but the federation relationship does not match, the workload may fail immediately when retrieving credentials.

## 4. Comparing several cloud implementations

Product names and IAM objects differ across providers. They can be compared conceptually as follows:

| Platform | Illustrative mechanism | Items to govern |
|---|---|---|
| AWS | IAM roles for workloads and temporary security credentials | Who may use the role, role permissions, and credential scope |
| Azure | Managed identities and appropriate workload identity federation relationships | Which resources may use the identity, permissions on target services, and identity lifecycle |
| Google Cloud | Service account identities or principals via Workload Identity Federation | Which principals are trusted, direct access permissions, or impersonation permissions if used |

On Amazon EC2, an application can use temporary credentials from an IAM role attached to the instance. AWS also distinguishes task-level roles in ECS from the underlying instance role. One should not assume every process on the same VM automatically has separate application identities. See [AWS: IAM roles for applications running on EC2](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_switch-role-ec2.html).

Azure has system-assigned managed identities whose lifecycle is tied to the resource, and user-assigned managed identities with an independent lifecycle that can be attached to multiple resources. When deleting a workload, check the actual identity type to handle remaining permissions and references. See [Microsoft: Managed identities overview](https://learn.microsoft.com/en-us/entra/identity/managed-identities-azure-resources/overview).

Do not copy one provider's trust configuration directly to another simply by renaming roles. Principal identifiers, audiences, binding conditions, and credential sources must be configured according to the product being used.

## 5. Designing sufficiently narrow trust relationships

An issuer can issue tokens for a vast number of workloads. Trusting only the issuer without restricting specific workloads can allow an unintended application to use a production cloud identity.

For `invoice-reader`, the design team can document an illustrative contract:

```yaml
# Design description; not a provider deployment manifest.
workload: invoice-reader
environment: production
source:
  issuer: https://cluster-prod.example.com
  subject: system:serviceaccount:billing:invoice-reader
  expectedAudience: <AUDIENCE_CONFIGURED_FOR_EXCHANGE_MECHANISM>
targetIdentity: invoice-reader-prod
allowedAccess:
  action: read-invoice-objects
  resourceBoundary: production-invoice-storage
owner: billing-platform-team
```

These values only explain intent. `expectedAudience`, identity names, and actions in the example are not values reusable across AWS, Azure, or Google Cloud. Actual configuration must follow the contract of the chosen exchange mechanism.

Issuer and subject must be evaluated together. A ServiceAccount with the same name in a test cluster is not automatically a production workload. A namespace is also not independent proof if untrusted parties can create workloads or obtain tokens under an allowed ServiceAccount.

Microsoft Entra uses federated identity credential configurations to describe trusted token sources, with corresponding issuer, subject, and audience values for that model. See [Microsoft: Federated identity credentials overview](https://learn.microsoft.com/graph/api/resources/federatedidentitycredentials-overview?view=graph-rest-1.0).

For CI/CD, trust relationships must check repository, branch, or deployment environment according to the platform's actual claims and mechanisms. Do not allow a job running untrusted pull-request code to use a production deployment identity merely because it originates from the same CI system.

## 6. Separating permission to use an identity from permissions on resources

A workload that only reads invoices should have permissions serving that task. It does not need permission to edit IAM policies, create long-lived keys, or alter its own federation relationships.

In particular, indirect permissions must also be governed:

- Who is allowed to attach a high-privilege identity to a new VM or application?
- Who is allowed to deploy code running under a production identity?
- Who is allowed to create Pods using a ServiceAccount federated with cloud permissions?
- Who is allowed to modify the issuer, subject, or conditions of a federation relationship?
- Who is allowed to grant additional permissions to the target identity?

If someone can replace the code of `invoice-reader`, they can influence the requests that workload makes using its permissions. Therefore, permission to deploy code into a privileged workload is also part of the security boundary, even if that person never directly holds cloud credentials.

In the example, the deployment pipeline and the runtime application should have separate identities. The pipeline may need to update the service version without needing to read invoice contents. The runtime service needs to read data without needing to deploy other versions or grant permissions to a new client.

At the application layer, cloud permissions also need to be narrow enough for the permitted data area. If the workload identity can read an entire multi-tenant store, the application must still enforce tenant policies for users; meanwhile, the design team should evaluate whether cloud permissions can be subdivided to reduce blast radius if the workload is compromised.

## 7. A Kubernetes ServiceAccount is not automatically a cloud identity

A Kubernetes ServiceAccount is an identity within a cluster context. That identity can participate in relationships with cloud APIs, but does not automatically hold cloud permissions just because a Pod specifies `serviceAccountName`.

Kubernetes supports short-lived ServiceAccount tokens via TokenRequest and projected volumes; tokens can be issued for appropriate audiences. Corresponding cloud integration and trust mechanisms are required to use them outside the cluster. See [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

When deploying `invoice-reader`, operations must cross-check all pieces: the Pod's ServiceAccount, the mechanism to obtain cloud credentials, the binding relationship, resource permissions, and SDK support for that credential retrieval method. Do not merely check the ServiceAccount name and conclude the integration works.

Pod-level identity also does not replace runtime isolation. If the application can still access broad-privileged node credentials or another workload's credentials, configuring a separate identity is insufficient to guarantee actual access boundaries.

AWS notes restricting access to the Instance Metadata Service in connection with credential isolation when using IAM roles for service accounts; containers also do not become an independent security boundary solely through an identity mechanism. See [AWS EKS: IAM roles for service accounts](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html).

Consequently, evaluate token file read permissions, agent or metadata endpoint access permissions, container privileges, and isolation between workloads. Having short-lived credentials still does not mean code running inside a compromised workload cannot misuse them.

## 8. Obtaining and renewing credentials in the application

Applications should use credential providers supported by the SDK and platform for the runtime environment. Providers can typically handle credential acquisition and lifecycle renewal, though specific capabilities depend on the SDK, version, and configuration.

The following invented pseudocode illustrates responsibility organization:

```text
credentialsProvider = configureProviderForApprovedRuntimeIdentity()
storageClient = createStorageClient(credentialsProvider)

for each invoiceRequest:
    authorizeBusinessRequest(invoiceRequest)
    storageClient.read(approvedInvoiceLocation(invoiceRequest))
```

Applications must not copy temporary credentials once into a fixed variable and assume they last forever. For tokens updated in files, the reader or provider must support picking up new versions via the integration mechanism; reading the file only at startup can cause long-running processes to fail when the old token expires.

In production, verify the actual identity selected by the SDK. A credential search chain might pick up environment variables or other configurations unintentionally. A successful API call does not prove the application is using the intended least-privilege workload identity.

When renewal fails, the system needs alerts and appropriately bounded retries. Do not fall back to an administrative key hidden in configuration just to keep the application running, as that breaks the designed permission boundary.

## 9. Lifecycle, revocation, and incidents

A workload identity needs a clear owner, target environment, and approved task. When a service is replaced or retired, review remaining identities, permission bindings, and federation relationships.

For identities with independent lifecycles or shared across multiple resources, deleting one instance is not enough to conclude the identity is no longer used. Conversely, deleting a shared identity without inventorying dependencies can disrupt multiple workloads.

When suspecting `invoice-reader` is compromised, a response plan may include isolating the workload, blocking the abused code or token source, narrowing trust, revoking permissions, and investigating executed requests. Distinguish between stopping new credential issuance and the effect on already issued credentials.

Revocation effectiveness depends on credential type, service policy, and caching on each platform. Do not assume that deleting a federation binding will immediately invalidate every existing token or credential session across all APIs.

Short-lived credentials reduce the usage window of a leaked copy, but an attacker controlling the workload can still obtain new copies while the trust relationship and their ability to run code remain. Incident response must address ongoing ability to obtain credentials, not just wait for the current copy to expire.

## 10. Verification and deployment auditing

The following scenarios are verification suggestions for the invoice-reading service:

| Scenario | What to observe |
|---|---|
| Production workload with correct identity | Reads the granted invoice area only |
| Same ServiceAccount name in test cluster | Cannot use production identity outside approved trust |
| Evidence subject or audience mismatch | Rejected at credential issuance mechanism |
| Valid identity calls delete operation | Denied by resource permissions |
| Reading data outside permitted area | Blocked by configured resource boundaries |
| Credentials reach renewal window | Application receives new copy via provider as designed |
| Credential issuance service temporarily unavailable | Proper error observability and behavior, no high-privilege fallback |
| Static key left in environment variables | Detects actual credential source, not confused with workload identity |
| Another workload in the same runtime environment | Cannot use privileged identity outside approved boundaries |
| Workload retired | Identity and leftover bindings handled per lifecycle and dependencies |

Audit logs should link the source workload, target identity or credential session, action, resource, and timestamp. When impersonation is involved, preserve traceability of the identity usage chain per platform-provided data. Do not write source tokens, access tokens, or credential secrets to standard logs.

Cloud workload identity reduces the distribution of long-lived keys to applications, but governance value lies across the entire chain: workload proof source, identity usage conditions, resource permissions, runtime isolation, and revocation lifecycle. Those parts must be designed together so a workload has the right permissions for the right task in the IAM system.
