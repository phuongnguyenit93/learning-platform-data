# Application identity

## 1. Applications also need an identity

**Application identity** is a security identity used to identify an application when it interacts with other systems. This identity helps APIs, databases, or infrastructure services determine which application is requesting access and apply appropriate permissions.

For example, an invoicing service needs to read orders and write invoices. It should not sign in using a developer's personal account or share an administrative account with other services. The system needs to recognize a principal dedicated to the invoicing service and grant only the permissions required for that job.

Application identity falls within the scope of workload identity: a running program may need to prove its identity without a human directly entering a password. An application can have multiple components, environments, and running replicas; how identities are divided must reflect actual security boundaries.

Application identity is not simply a product name, directory name, or container name. Those labels carry security value only when verified by the platform and linked to a principal under trust rules.

## 2. Separating identifier, credential, and permission

Three components are commonly confused when configuring applications:

| Component | Role | Conceptual example |
| --- | --- | --- |
| Identity or principal | Subject recognized by the system | The identity of the invoicing service in production |
| Credential or authentication proof | Proves the right to use the identity | Private-key signature, platform-issued credential, or trusted federated token |
| Authorization policy | Decides what the identity may do | Read orders from one system and write invoices to a designated store |

A Client ID or principal ID is typically an identifier, not a secret sufficient to prove the application. Conversely, a client secret, private key, or access token may be a credential that must be protected.

Rotating a credential does not necessarily create a new identity. An application can rotate keys while keeping the same principal and permissions. Conversely, creating another principal while copying all credentials and broad permissions from the old principal creates no meaningful isolation.

An access token is typically proof of permission usage for a time period and intended for a specific recipient. It does not replace the full governance record of an application identity, such as owner, purpose, status, and permission grant history.

## 3. Object layers that may appear

Depending on the platform, the concept of an “application” may be represented by multiple objects:

| Layer | Question to answer |
| --- | --- |
| Application registration | What logical application is this, and what protocols does it use? |
| Principal within an administrative scope | How is the application represented in this tenant or system? |
| Running workload | Which process or environment is allowed to use that principal? |
| Credential | Which proof is currently valid and how is it issued? |
| Permission assignment | Which resources is the principal allowed to access? |

An example of one product's terminology: Microsoft Entra distinguishes between the application object in the home tenant and the service principal representing the application in a tenant. One should not treat the app/client ID and object ID of these objects as interchangeable values. [Microsoft Learn: Application and service principal objects](https://learn.microsoft.com/en-us/entra/identity-platform/app-objects-and-service-principals)

Specific object names and relationships differ across platforms. During integration, clearly identify which ID is used for authentication, which ID is used when assigning permissions, and which ID appears in tokens or audit logs.

A multi-tenant application also does not automatically receive the same permissions in every tenant. The existence of a representative object and the granting of resource access permissions are two separate decisions within each administrative scope.

## 4. Choosing boundaries for application identity

If all services share a single `backend-admin` principal, the system struggles to limit impact when one service is compromised. Audit logs also cannot clearly show which business application actually performed an operation.

An illustrative approach is separating by function and environment:

| Logical principal | Job | Desired boundary |
| --- | --- | --- |
| `billing-api-prod` | Production invoicing | Read required order data and write to the production invoice store |
| `billing-api-test` | Invoicing feature testing | Access test resources only |
| `invoice-export-prod` | Exporting invoice reports | Read report export dataset, do not modify invoices |
| `deployment-pipeline-prod` | Deploying application versions | Controlled deployment permissions, not implicitly runtime business permissions |

The names in the table only illustrate boundary placement. Actual policies must bind to identifiers verified by the system, rather than matching mutable display names.

It is not necessary to create a long-lived principal for each replica. Replicas with the same role can share a logical identity if it fits the trust model, while still maintaining separate instance details for investigation. Where stronger isolation is required, split identities or bind credentials accordingly.

IPs, hostnames, and image tags frequently change during autoscaling or redeployment. They can serve as supporting data, but should not alone become the sole proof that a process may receive a privileged application identity.

## 5. How does an application prove its identity?

Authentication mechanisms depend on the platform and protocol, though main patterns can be identified:

| Approach | General proof method | Items to manage |
| --- | --- | --- |
| Shared secret | Application presents an issued secret | Distribution, storage, rotation, and revocation of the secret |
| Asymmetric keys or certificates | Proving ability to use the private key | Key protection, trusting the issuer, and certificate lifecycle |
| Platform-managed identity | Platform associates an authorized workload with a principal and issues credentials | Permission to attach identities, trustworthiness of runtime environment, and credential issuance endpoint |
| Federation | Accepting evidence from an external issuer under configured conditions | Issuer, subject, audience, and conditions mapping to the right workload |

In OAuth 2.0, client credentials allow a client to request an access token using its own credentials or supported authentication to access pre-arranged permissions. This grant is for confidential clients; it is not a reason to embed a client secret in JavaScript or user-facing apps and treat it as a safe secret. [RFC 6749, section 4.4](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.4)

An identity usage flow can be envisioned as follows:

```text
Workload deployed in an authorized environment
  -> platform or identity service verifies identity eligibility conditions
  -> workload receives scoped proof or token
  -> workload presents proof to target resource
  -> receiving party verifies identity and checks permissions
```

An application not holding a static password in a configuration file does not mean it has no credentials or no trust boundaries left. Credentials may still reside in memory, be issued through a platform endpoint, or derive from a key that requires protection.

Google Cloud recommends preferring suitable alternatives to avoid user-managed service account keys whenever possible, because a leaked key can be used to act with the service account's permissions. This is a concrete example of reducing distribution of long-lived credentials. [Google Cloud: Best practices for managing service account keys](https://docs.cloud.google.com/iam/docs/best-practices-for-managing-service-account-keys)

## 6. The problem of establishing initial trust

A critical question is: before an application has a credential, how does the system know which identity it is allowed to receive?

If sending the name `billing-api-prod` is enough to obtain a production token, an attacker can send the same name. The system needs a trust basis such as runtime environment identity, workload attestation results, or evidence from a configured issuer.

In a federation model for pipelines, policy may require evidence belonging to the exact organization, repository, deployment environment, and audience. Trusting the platform's general issuer without restricting subject or context can allow another workload to receive production permissions.

In container environments, a label or service account name may participate in mapping decisions. However, it is necessary to control who can deploy workloads with that attribute, who can bind identities, and who can fetch credentials. Attributes set by untrusted parties do not automatically constitute strong evidence.

SPIFFE provides a way to represent workload identity with a SPIFFE ID and a verifiable document called an SVID, in X.509 or JWT format. Identity and identity-proving documents are distinct concepts in this model. [SPIFFE Concepts](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/)

The takeaway when designing does not lie in copying a URI name. You must determine who has authority to issue evidence, which workloads may receive it, how the receiving party trusts that authority, and which conditions could be manipulated by others.

## 7. App-only and user-delegated permissions

An application can operate with its own permissions or within a user-delegated context. The two cases must be distinguished in policy and auditing:

| Case | Identity context | Example |
| --- | --- | --- |
| App-only | Permissions granted to the application under the applicable model | Nightly reconciliation job |
| Delegated | Application participates in using permissions in a user context | Employee opens the application to view permitted invoices |

An app-only job does not need to fabricate a user account named `"robot"` and sign in with that account's password. Nor should one infer that a user performed MFA merely because the application received a valid token.

In delegated flows, a user having broad permissions does not mean the application automatically receives all of those permissions. APIs must enforce both credential limits and policies applicable to the user, client, tenant, and resource.

If a backend service receives a request and calls another service using only its own identity, the receiving party may see only the backend's permissions. The backend must not inadvertently become a tool for low-privileged users to perform over-privileged operations. Input requests must be checked and appropriate authorization context propagation or exchange mechanisms used when business logic demands it.

## 8. Authorizing the application by job

For the invoicing service, the design team can start from concrete requirements:

```text
Application: billing-api-prod

Needs:
  read order fields used for invoicing
  create and update invoices within assigned scope
  write processing events to designated location

Does not need:
  user administration
  modifying IAM policies
  reading other services' secrets
  accessing test and production data with the same credential
```

This is a requirements description, not a provider's policy syntax. Each requirement must then be translated into actions, resources, and conditions enforceable by the platform.

Having a valid identity does not replace object-level permission checks. If the application serves multiple tenants, the API still needs to verify which tenant owns the accessed resource and what the principal is permitted to do there.

Permissions to alter credentials, add federation links, attach identities to workloads, or deploy new code under a privileged identity are all sensitive. Someone lacking direct data-read permissions who can deploy arbitrary code under a data-reading principal can still achieve equivalent access.

Therefore, evaluating application permissions must include identity administration paths and deployment pipelines, rather than listing only roles attached at the resource server.

## 9. Application identity lifecycle management

An application identity needs a clear owner and purpose from creation. A useful governance record may track logical name, principal ID, environment, owning team, authorized resources, and authentication mechanism.

| Stage | Tasks to perform |
| --- | --- |
| Creation | Verify need, choose identity boundary, and designate owner |
| Authorization | Attach least-privilege permissions, verify resources and conditions |
| Operation | Monitor usage, credential issuance errors, and emerging permissions |
| Credential rotation | Deploy new version, verify usage, then revoke old version per plan |
| Change of purpose or owner | Review permissions, trust links, and operational accountability |
| Application retirement | Stop credential issuance, remove permissions and links in a safe order |

Access token lifetime, certificate lifetime, and principal lifetime are distinct milestones. Disabling a principal or deleting a key does not automatically cause every issued access token to be immediately rejected across all APIs; the system's verification, caching, and revocation mechanisms must be understood.

For short-lived credentials, the application needs an appropriate renewal and disruption-handling mechanism. When the identity issuance service is temporarily unavailable, it should not fall back to an administrative account or shared secret outside the design.

When an application is retired, deleting source code or containers is not enough. Principals, role assignments, credentials, federation links, and permissions on data stores may remain and still need handling.

## 10. Auditing, incident handling, and verification

Audits should reflect the verified principal, logical application, environment, resource, action, and outcome. Deployment or instance details help investigate which replica performed an action when multiple replicas share a logical identity.

Do not log client secrets, private keys, or full tokens. An “authentication succeeded” status is also insufficient to prove a valid action: it must be combined with authorization check results and business context.

When suspecting an application identity compromise, identify which control path was lost: copied credential, compromised workload, modified pipeline, or overly broad identity issuance policy. Rotating a secret will not address the root cause if the attacker still has permission to fetch new credentials or deploy code under the same principal.

The following scenarios help verify the design:

| Scenario | Required outcome |
| --- | --- |
| Test workload requests production identity | Denied by environment boundaries |
| Client knows only client ID | Cannot prove identity with that ID alone |
| Federation evidence has wrong subject or audience | Does not receive privileged identity |
| Valid application calls an API outside its audience | Not accepted merely for sharing the same issuer |
| Application reads resources outside granted scope | Access control denies |
| New replica is legitimately deployed | Receives correct identity and permissions per design |
| Credential is rotated or renewed | Application operates as planned; old credential handled properly |
| Retired principal | Cannot continue receiving new permissions or be left abandoned in infrastructure |
| Unauthorized user attempts to attach privileged identity | Administration and deployment paths block the operation |

Application identity brings applications and workloads into the same accountable identity management model: clear subjects, authentication evidence from trusted sources, permissions scoped to the job, and a governed lifecycle. Security relies on both how identity is issued and how resources enforce its permissions.
