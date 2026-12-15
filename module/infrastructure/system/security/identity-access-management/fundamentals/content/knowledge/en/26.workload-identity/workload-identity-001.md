# What is workload identity?

## 1. The identity of software performing work

A workload identity is an identity used to identify a unit of software when it interacts with another system. With this identity, the receiving party can authenticate the calling software, enforce appropriate access permissions, and record activity for auditing.

A workload can be a web service, a queue-processing worker, a batch job, a serverless function, or a CI/CD pipeline run. It does not necessarily correspond one-to-one with a server: multiple workloads can run on the same machine, and one workload can have multiple instances across different machines. This understanding aligns with the workload concept in [SPIFFE Concepts](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/).

For example, the Java application `orders-api` needs to read product information from `inventory-api`. Instead of treating a request as “coming from the internal network and therefore trusted,” the system wants to determine:

> This request is made by the workload orders-api in the production environment, with evidence verified by the receiving party.

Identity answers the question “who is calling.” Policy answers the question “what is the caller allowed to do.” The two questions must be solved separately.

## 2. Why does IAM need identities for workloads?

A system does not consist only of users. After a user clicks to place an order, multiple automated components may continue processing:

```text
User
  -> orders-api
  -> payment-worker
  -> message broker
  -> storage service and reporting system
```

Each component has a different task and a different set of permissions. If every component shares a single administrative credential, the system encounters three problems:

1. It is difficult to restrict permissions by task.
2. It is difficult to determine which component performed an action.
3. When the credential is exposed, the impact must be handled across multiple workloads at once.

For example, `report-worker` only needs to read aggregated data and write reports. It does not need to delete the payment queue or modify IAM configuration. A dedicated identity helps bind those exact permissions to its task.

Workload identity also separates the application lifecycle from personal accounts. A service should not depend on the access key of an on-call developer. However, each software identity still needs a group of humans responsible for administering it, reviewing permissions, and handling incidents.

## 3. Distinguishing identity, credential, principal, and permission

| Concept | Meaning | Example in the reporting system |
| --- | --- | --- |
| Identity | The identity the system wants to recognize | The `report-worker` workload in production |
| Identifier | An identifying value | A platform-managed URI or ID |
| Principal | The subject evaluated by policy | The authenticated identity when calling an API |
| Credential | Evidence used for authentication | A short-lived token or certificate with a mechanism to prove key possession |
| Issuer | The party issuing identity evidence | A trusted identity service |
| Permission | An allowed operation on a resource | Reading report data |
| Owner | The party responsible for governance | The reporting operations team |

A name such as `report-worker` is not a secret and by itself does not prove the calling source. Someone else can send the same string in an HTTP header.

A credential is part of the mechanism for proving identity. The receiving party needs to verify the evidence according to the established protocol and trust relationship. Simply reading a claim and extracting the workload name is not sufficient for authentication.

An identity can persist across multiple credential rotations. Conversely, a compromised credential can allow someone else to act under that identity within the scope still accepted by the system. Therefore, do not equate “having an identity” with “the software is guaranteed not to be compromised.”

### Differences from human identity

| Aspect | Human identity | Workload identity |
| --- | --- | --- |
| Acting subject | A person using the system | Software or an automated run |
| Common evidence | Sign-in, authentication factors, user session | Runtime evidence, token, certificate, or platform mechanism |
| Lifecycle | Hiring, role changes, offboarding | Deploying, scaling, updating, stopping a workload |
| Accountable unit | The user and management unit | The application-owning or platform team |
| How permissions are applied | By job role and context | By task, resource, and runtime environment |

A workload generally cannot perform interactive MFA actions like a human on every API call. This does not justify lowering authentication controls; the proof mechanism must suit the execution environment and risk level.

## 4. Basic operating model

A general model consists of a workload, an identity issuance system, and a target resource:

```mermaid
sequenceDiagram
    participant W as Workload
    participant I as Identity Issuance System
    participant R as Target Resource or API
    W->>I: Request identity evidence
    I->>I: Verify issuance conditions
    I-->>W: Credential with appropriate scope and lifetime
    W->>R: Request with authentication mechanism
    R->>R: Verify trusted source and identity
    R->>R: Check permissions on resource
    R-->>W: Allow or deny
    W->>I: Obtain new credential before expiration
```

This is a conceptual diagram. An implementation may use a node agent, metadata service, token exchange, SDK, or proxy component; not every platform has the exact same message sequence.

### 4.1. How is a workload initially identified?

Before issuing a credential, the system must have a basis to know which workload is requesting it. That basis can come from the runtime platform, machine identity, deployment object, service account, or evidence issued by another trusted issuer.

The process of verifying these attributes is often called attestation. For example, [SPIRE Concepts](https://spiffe.io/docs/latest/spire-about/spire-concepts/) describes matching observed attributes of a node and process against registration conditions to issue the corresponding identity.

A self-declared rule from the workload such as `service=payment` is only trustworthy if the system can verify it and control who is allowed to create workloads carrying that attribute. If any party can attach labels to itself to receive a privileged identity, the identity issuance mechanism has been opened too broadly.

Attestation does not automatically mean the software is proven completely safe. The level of assurance depends on the verified data, how the platform is protected, and who has permission to modify deployment configurations.

### 4.2. Credentials must be verified by the receiving party

For a token, the receiving party needs to verify cryptographic protection, issuer, intended recipient, and lifetime according to the profile. For certificate-based authentication, it needs to verify the trust chain, expected identity, and proof of possession of the corresponding key.

Do not accept an arbitrary certificate merely because it exists, or an arbitrary token merely because it contains a `sub` field. Trust configuration determines which issuer is allowed to attest which identity.

### 4.3. Successful authentication does not grant permissions

After correctly identifying `report-worker`, the resource still has to evaluate policy. A validly identified workload may lack permission to read a data store or invoke a specific method.

A credential addresses proof; a policy defines permissions. Two services being able to use mTLS does not automatically create a rule stating “service A may only call the read function of service B.”

## 5. Example: a reporting workload following least privilege

Suppose `report-worker` runs periodically in production. It needs to:

- Read aggregated order data.
- Write files to the reporting storage area.
- Not modify source data.
- Not read secrets belonging to other applications.

We choose an illustrative identifier in SPIFFE format:

```text
spiffe://prod.example.test/reporting/report-worker
```

SPIFFE uses a URI to identify a workload within a trust domain, and an SVID is a verifiable document bound to that identity. See [SPIFFE Concepts](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/). The string above is an example, not an actively deployed identity.

A conceptual policy can be written as follows:

```yaml
principal: spiffe://prod.example.test/reporting/report-worker
allow:
  - action: orders.summary.read
    resource: orders-api/summary
  - action: report.write
    resource: storage/reports/daily/*
```

The YAML above only expresses authorization intent, not implementation syntax for SPIFFE, Kubernetes, or a cloud provider. A SPIFFE identifier does not automatically enforce the permissions written in this example.

When receiving a data read request, the API can execute the following logic:

```text
caller = authenticateUsingTrustedMechanism(request)

if caller.identity != expectedReportWorkerIdentity:
    deny

if not policy.allows(
    caller,
    action = "orders.summary.read",
    resource = "orders-api/summary"
):
    deny

return aggregatedOrderData
```

`authenticateUsingTrustedMechanism` is a conceptual function. It must extract the identity from an authenticated mechanism, not from a self-declared header such as `X-Workload-Name`.

If the request passes through a proxy, it is necessary to know where authentication terminates and how identity information is forwarded. Allowing external clients to send a header that looks like an authentication result breaks the trust boundary.

### Is one identity for multiple replicas appropriate?

It can be, if the replicas perform the same task and require the same permissions. The logical identity `report-worker` can remain stable while instances are created, stopped, and replaced.

For incident investigation, logs should still include trustworthy metadata about the instance, run, or deployment. Sharing a logical identity across replicas does not mean losing the ability to distinguish which run a request came from.

Conversely, do not group `report-worker`, `payment-worker`, and administrative tools under the same identity simply because they run on the same node. Different tasks and permission scopes are grounds for separation.

## 6. How do service accounts, managed identities, and federation relate?

### 6.1. A service account is a representation of software identity

In Kubernetes, a ServiceAccount is a non-human, namespace-scoped identity. A Pod can use a ServiceAccount's credentials to identify itself to parties that accept that mechanism. See [Kubernetes Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

Distinguish between the ServiceAccount object and the token issued for it. The object represents the identity; the token is a form of credential.

Assigning a ServiceAccount to a Pod also does not automatically grant permissions to every API or cloud service. Kubernetes permissions depend on the corresponding policies; permissions in other systems require trust and authorization configuration in those systems.

If multiple unrelated workloads share a single service account with broad permissions, having a ServiceAccount still does not achieve identity separation.

### 6.2. Managed identity shifts credential management down to the platform

A managed identity mechanism can allow an application to obtain tokens through a platform-managed identity, reducing the need for developers to store long-lived application credentials. Microsoft describes this model in [Managed identities for Azure resources](https://learn.microsoft.com/en-us/entra/identity/managed-identities-azure-resources/overview).

This benefit does not mean operators no longer need to grant permissions or manage the lifecycle. An identity attached to the wrong application, or an identity granted excessive permissions, still poses risks.

Similarly, [AWS IAM roles](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles.html) support issuing temporary credentials for sessions using a role. Roles can also be used for humans; seeing an IAM role does not automatically mean it is exclusively a workload identity.

### 6.3. Federation connects trust domains

Workload identity federation allows one system to rely on evidence from an already trusted domain to issue or accept permissions for a workload in another domain.

For example, a CI/CD pipeline obtains a token from the pipeline platform and then uses federation to access cloud resources. The goal is to avoid copying a long-lived cloud key into every pipeline.

[Google Cloud Workload Identity Federation](https://docs.cloud.google.com/iam/docs/workload-identity-federation) describes a model using federated identities for external workloads in place of service account keys, along with attribute mapping and access conditions.

Federation requires specific constraints: which issuer, which subject, which audience, and which context are trusted to receive permissions. Do not use overly broad rules such as “any token from this CI platform can deploy to production.”

An example design can restrict access to the exact repository, branch, or deployment environment attested by the issuer. However, it is still necessary to control who can modify the pipeline or trigger runs that satisfy those conditions.

Workload identity is the overarching concept; service accounts, managed identities, federation, and SPIFFE are related mechanisms at different layers. They are not always interchangeable terms.

## 7. Separating deployers, workloads, and end users

A request in a system may involve three identities:

| Identity | Example | Audit question |
| --- | --- | --- |
| System changer | Engineer deploying a release | Who modified and deployed the application? |
| Running workload | `orders-api` in production | Which component executed the request? |
| Business user | Customer placing an order | On whose behalf was the operation performed? |

If `orders-api` calls the payment API on behalf of a customer, the workload identity indicates the calling component. It does not by itself prove the customer is authorized to pay for that order.

The receiving party may need both the application context and the authenticated user context, or an explicit delegation mechanism. Do not arbitrarily attach `user_id` to a request and treat it as valid authorization.

The converse is also important: a system task such as overnight metrics aggregation may have no end user present. In that case, the workload's permissions are granted for the automated task, without needing to fabricate a personal account to explain every request.

Separating the three identities enables accurate accountability without mixing deployment administration permissions with runtime data access permissions.

## 8. Lifecycle and accompanying controls

A workload identity governance model may include:

1. Defining the task, owning team, and resources that need access.
2. Provisioning the identity and configuring the conditions under which a workload can obtain it.
3. Binding least-privilege permissions by action, resource, and environment.
4. Issuing credentials over an appropriate channel and protecting storage and usage.
5. Renewing credentials, monitoring errors, and reviewing activity.
6. When retiring the workload, removing permissions, stopping new issuance, and handling still-valid credentials.

This is a general design framework. The actual effectiveness of revocation depends on the credential, policy, caching, and how the receiving party enforces checks.

### Short-lived identities do not mean there are no secrets

Tokens, private keys, or temporary credentials still need protection. The benefit is reducing manual distribution of long-lived keys and limiting the window of abuse, not making sensitive data disappear completely.

If another process can read a workload's credential, it can impersonate that workload within the scope permitted by the mechanism. Runtime isolation, file read permissions, memory, identity issuance endpoints, and metadata access paths must be protected.

### Workloads must not receive permissions merely by being on an internal network

IPs can change, be shared, or indicate only network location. Network policies and network segmentation remain useful, but they do not completely replace identity authentication and authorization.

Similarly, node identity and workload identity have different granularity. Granting every Pod the node's permissions can allow one compromised workload to affect resources belonging to another workload.

### Stopping new issuance may not immediately block existing activity

If a credential is still accepted, or an already authenticated connection continues to persist under policy, stopping the issuer from minting new credentials may not immediately cut off access. The system must clearly understand credential lifetimes, revocation mechanisms, and when permissions are re-evaluated.

Do not handle credential renewal failures by silently falling back to a shared administrative key. Behavior when the identity platform fails must be explicitly designed, appropriate to validity limits and risk levels.

## 9. Auditing and common design mistakes

A useful access event may contain:

```text
workload_identity: authenticated identity
instance_or_run_id: related instance or run
issuer_or_trust_domain: attesting source
action: requested operation
resource: target resource
decision: allow or deny
policy_reference: policy leading to the decision
correlation_id: processing correlation identifier
```

This is an illustrative log schema. Metadata used for investigation needs a clear source and trust level. Do not write raw tokens, private keys, or credentials to logs.

| Design mistake | Consequence |
| --- | --- |
| Every service shares one administrative identity | Large blast radius, difficult accountability |
| Separating identities but granting full permissions to all | Fails to establish meaningful permission boundaries |
| Trusting workload names in self-declared requests | Vulnerable to impersonation |
| Letting workloads choose privileged identities themselves | Bypasses identity issuance controls |
| Using the same identity for test and production | Permission leakage across environments |
| Checking only credentials while skipping policy | Valid workloads may over-access resources |
| Allowing untrusted pipelines to receive deploy permissions | Privilege takeover via the deployment chain |
| Stopping an application while leaving permissions and credentials intact | Creates orphaned identities or permissions |
| Treating short-lived credentials as not needing protection | Can still be copied and abused |

A small design exercise: `report-worker` needs additional permission to read customer data to generate a new report. One should not simply grant access to the entire database for convenience. It is necessary to identify the required data fields, readable resources, environment constraints, approving group, and auditing method. A dedicated identity is the attachment point for policy, while the quality of authorization depends on those decisions.

Workload identity turns software into an IAM subject that can be identified, authorized, and lifecycle-managed. A complete design must bind the identity to the real workload, protect credentials, and enforce proper permissions at the accessed resource.
