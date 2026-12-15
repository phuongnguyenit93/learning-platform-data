# Machine identity

An invoice-processing program needs to read a queue, call a tax service, and write results to a data store. These operations happen automatically, with no employee signing in before each call. The system must still determine who is calling, what evidence confirms that identity, and which resources the program is allowed to affect.

Machine identity addresses the identity aspect for non-human entities. Within an IAM system, this identity must be authorized, audited, and lifecycle-managed with clear accountability, similar to user identity governance requirements but adapted to how machines and software operate.

## 1. What does machine identity include?

In this lesson, machine identity is understood as an identity used to identify and authenticate a non-human entity, such as a server, device, application, service, or automated task. Terminology can vary across platforms. A common classification places device identity and workload identity under machine identity; workload represents software, whereas device represents hardware/devices. See [Microsoft Learn: Workload identities, other machine identities, and human identities](https://learn.microsoft.com/en-us/entra/workload-id/workload-identities-overview#workload-identities-other-machine-identities-and-human-identities).

Example in an invoice-processing system:

| Entity | Identity to consider | Purpose |
|---|---|---|
| Virtual machine running the application | Instance or host identity | Interacting with the platform and infrastructure services |
| Invoice-processing process | Workload identity | Reading the queue and writing invoice results |
| CI/CD deployment task | Automation identity | Deploying authorized application versions |
| Warehouse scanner device | Device identity | Sending data from a registered device |

A physical machine does not necessarily have only one identity for every purpose. The same machine may run a monitoring agent, an invoice application, and a backup service, each requiring its own permission set.

Conversely, a logical workload can run multiple replicas. In SPIFFE, the workload concept can be smaller than a node or span multiple nodes. Thus, workload identity is not forced to be identical to a specific machine. See [SPIFFE Concepts: Workload](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/#workload).

## 2. Separating identity, credential, and permission

These three concepts often appear together but serve different roles:

| Concept | Question answered | Illustrative example |
|---|---|---|
| Identity / principal | Who is the entity being identified? | `invoice-worker` in production |
| Credential | How does the entity prove its identity? | A short-lived token or a certificate bound to a private key |
| Authorization policy | What is that identity allowed to do? | Only read the invoice queue within a specific scope |

An identifier string such as `invoice-worker` can be self-declared by any process. Credentials and the authentication mechanism enable the receiving party to verify that the caller has sufficient evidence to represent that identity.

Credentials can be rotated multiple times while the logical identity remains unchanged. For example, a service rotates its keys and receives a new certificate each cycle, while the policy continues granting permissions to the same service identity.

An illustrative governance record might look like the following. This is descriptive data created for the lesson, not a product schema:

```yaml
identity: invoice-worker-production
kind: workload
ownerTeam: finance-platform
environment: production
purpose: Process invoice messages
credentialMode: short-lived-certificate
allowedActions:
  - consume:invoice-input
  - publish:invoice-result
reviewOn:
  - ownership-change
  - permission-change
  - service-retirement
```

The record must designate an accountable person or team even though the acting subject is software. When anomalous access is detected, the organization must know who has authority to isolate the workload and approve changes to its permissions.

### Data that is insufficient as proof of identity

IP addresses, hostnames, container names, or an `X-Service-Name` header can be useful for routing and observability. They do not by themselves prove the caller has the right to represent a principal. IPs can be reused, multiple workloads can share NAT, and headers can be set arbitrarily by clients.

If a proxy forwards an authenticated identity to an application via metadata, the application needs a trusted channel with the proxy and controls against metadata overwriting. Do not treat an arbitrary header appearing in an HTTP request as cryptographic proof.

## 3. Choosing identity granularity

Suppose three programs run on the same machine:

```text
Server A
  ├─ invoice-worker: processes invoices
  ├─ metrics-agent: sends monitoring metrics
  └─ backup-agent: backs up data
```

If all three use a single credential with broad administrative permissions, compromising one agent could affect the remaining functions. Logs would also struggle to distinguish which program actually used the shared credential.

The design can separate them by purpose:

- `invoice-worker`: reads the input queue and writes processing results.
- `metrics-agent`: sends metrics only to the designated receiver.
- `backup-agent`: reads data requiring backup and writes to a restricted backup store.

Granularity must fit security boundaries and operational capability. It is not necessary to create a new principal for every short-lived process if replicas truly share the same function and policy. However, workloads with different permissions or trust levels must be separated to reduce blast radius when an incident occurs.

At a minimum, separate scopes with clear isolation requirements, such as production and testing, or deployment pipelines and business-serving applications. An identity from a test environment must not have permission to write production data simply because two services share the same name.

If multiple replicas share a workload identity, audit evidence still needs information about the running version, instance, or specific certificate. The logical principal enables policy enforcement; instance context aids event investigation.

## 4. Common forms of credentials

Machine identities are not required to use a single credential type. Choose based on protocol, platform, and key protection capabilities:

| Form | Typical usage | Management considerations |
|---|---|---|
| API key or shared secret | Application presents a secret per service contract | Storage, permission scope, rotation, and duplication risk |
| OAuth access token | Workload uses token to call APIs | Issuer, audience, lifetime, and granted permissions |
| X.509 certificate with private key | Authentication via TLS/mTLS in appropriate designs | Trust chain, identity in the certificate, and private key protection |
| SSH key or SSH certificate | Host or client authentication by SSH role | Separating host identity, account, and execution permissions |
| Cloud platform temporary credentials | Application uses platform-issued credentials | Issuance conditions, policy, and renewal mechanism |

Certificates generally contain public data; the part that must stay secret is the corresponding private key. Copying a public certificate does not automatically allow forging a connection if the attacker does not control the private key and the authentication protocol works properly.

With a bearer token, whoever holds the token can use it while it remains accepted. Short-lived credentials reduce the exploitation window when exposed, but do not make tokens non-sensitive.

In AWS, an IAM role attached to EC2 can provide temporary credentials to applications instead of distributing long-lived access keys. AWS also notes that applications on the same instance can share the scope of the instance's role, so workload boundaries must be considered. See [AWS IAM: Use an IAM role for applications on EC2](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_switch-role-ec2.html).

This is an example of one platform's capability; it does not mean every workload must run on EC2 or that every machine automatically has secure credentials without configuration.

## 5. Bootstrap: how does a machine obtain its first credential?

A credential-issuing service must determine who is requesting before issuing an identity. If simply declaring the name `invoice-worker-production` suffices, any software can request that service's permissions.

Bootstrap is the process of establishing initial trust. Depending on the environment, evidence can come from the cloud platform, orchestrator, hardware-backed key protection, or a controlled registration process.

In SPIRE, node attestation verifies the node, while workload attestation evaluates process attributes via trusted sources and matches them against registered conditions. See [SPIRE Concepts: Attestation](https://spiffe.io/docs/latest/spire-about/spire-concepts/#attestation).

A conceptual flow can look like this:

```mermaid
sequenceDiagram
    participant W as Workload
    participant P as Trusted platform or agent
    participant I as Identity issuance system
    participant R as Resource API
    W->>P: Request credential for workload
    P->>I: Verified evidence and context
    I->>I: Evaluate identity issuance conditions
    I-->>W: Scoped credential
    W->>R: Call API with identity evidence
    R->>R: Authenticate and check permissions
```

This is a responsibility diagram; actual credential delivery depends on the platform. The system must control both who can request an identity and who can modify identity issuance rules.

For example, if someone can arbitrarily assign any workload to a privileged service account, technically valid issuance of short-lived tokens still does not stop that person from gaining high privileges. Permissions to create workloads, select service accounts, edit policies, and access credentials are all part of the security boundary.

“Not having to manually manage long-lived secrets in application code” also does not mean the system has no secrets left. Issuer signing keys, private keys, and bootstrap credentials still need protection; responsibility may shift to the platform or identity service.

## 6. Workload identity in Kubernetes and SPIFFE

### Kubernetes ServiceAccount

A Kubernetes ServiceAccount is a non-human, namespace-scoped account that Pods and other components can use to authenticate. Permissions are granted separately via mechanisms such as RBAC. Kubernetes supports short-lived tokens through TokenRequest and projected volumes when properly configured. See [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

An illustrative identity configuration must be viewed in full context:

```text
Cluster:        production-cluster
Namespace:      finance
ServiceAccount: invoice-worker
Workload:       invoice processing program
```

The name `invoice-worker` in another cluster or another namespace is not automatically the same principal. A ServiceAccount token is also not implicitly accepted by every API outside the cluster; the target system must have a trust relationship and verify the token according to its contract.

Applications receiving rotating credentials must read the new credential properly. Reading a token once at startup and holding it forever in memory may cause the application to keep sending the old token after the platform issues a new one.

### SPIFFE ID and identity evidence

SPIFFE distinguishes between a SPIFFE ID, a trust domain, and a verifiable document called an SVID. The ID identifies the workload; the SVID provides evidence bound to that identity. Formats described in the documentation include X.509-SVID and JWT-SVID. See [SPIFFE Concepts](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/).

Example of a SPIFFE ID:

```text
spiffe://prod.example.org/finance/invoice-worker
```

This identifier only carries authentication meaning when the receiving party verifies the corresponding evidence and accepts the trust domain per configuration. Putting the raw string into a header is not equivalent to presenting a valid SVID.

These models can be combined within an architecture, but Kubernetes ServiceAccount, SPIFFE ID, and cloud role are not names that can be mechanically swapped. Controlled mapping between identity domains is required when linking them.

## 7. Machine authentication and operation authorization are two steps

Suppose `invoice-worker` presents a valid certificate over mTLS to the invoice API. A connection with an authenticated identity still does not decide whether the workload may delete data, read another tenant's invoices, or modify IAM permissions.

An illustrative policy can express:

```text
Principal: spiffe://prod.example.org/finance/invoice-worker
Allow:     receive messages from invoice-input
Allow:     send results to invoice-result
Limit:     only data within assigned scope
Deny:      IAM administration or issuing credentials to other workloads
```

In this design, the resource must verify sufficient evidence and conditions:

1. Is the issuer or trust root in the trust configuration?
2. Is the credential still valid and used for its intended purpose?
3. Did the caller prove authorization to use the credential according to the protocol?
4. Does policy allow the authenticated principal to perform the operation on the specific resource?
5. Are tenant, environment, and business-state conditions satisfied?

Standard TLS authenticating only the server in a normal connection does not automatically authenticate the client like mTLS. Even when mTLS authenticates both sides, the application still needs to decide which principal may call which endpoint.

If a workload acts on behalf of a user, both the workload identity and the user authorization context must be established separately. An application's own permissions must not be used to bypass limits placed on the user calling the application.

## 8. Managing the machine identity lifecycle

Workloads are often created and deleted automatically, so manually managing individual credentials easily leads to omissions. The lifecycle must tie into service and infrastructure lifecycles:

| Stage | Tasks to control |
|---|---|
| Registration | Define purpose, owner, environment, and identity to provision |
| Issuance | Verify credential eligibility conditions, set permission boundaries |
| Operation | Monitor access, auto-renew credentials, and check for errors |
| Change | Review permissions when function, owner, or environment changes |
| Incident | Isolate workload, handle credentials, and update policy |
| Retirement | Remove identity issuance bindings, permissions, and related credentials |

Rotating a credential and revoking an identity are two different actions. Rotating a key may still allow the principal to use its old permissions. Stopping new credential issuance also does not guarantee already issued credentials become invalid immediately across all receivers.

For certificates or tokens verified locally, lifetimes, status-checking mechanisms, caches, and established connections can affect actual invalidation timing. Revocation scenarios should be tested rather than merely confirming that an object was deleted in an IAM console.

An incident response procedure may include: blocking the principal's permissions at resources, blocking the ability to obtain new credentials, handling exposed credentials, isolating the execution environment, and investigating prior actions. Exact steps depend on platform capabilities and incident severity.

When changing owners or operations teams, responsibility and identity governance permissions must be updated. A machine identity should not become ownerless simply because the employee who created it left the organization.

## 9. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using personal accounts for background tasks | Automation becomes tied to one person's lifecycle and permissions | Create a suitable principal for automation with a clear owner |
| Embedding long-lived keys in images or source code | Multiple copies contain hard-to-control credentials | Separate credential issuance from builds; protect the issuing source |
| Sharing one identity across services with different functions | Large blast radius and difficult traceability | Split by purpose, permissions, and trust boundaries |
| Trusting all requests from the internal network | Turns network location into implicit privilege | Authenticate principal and enforce policy at the enforcement point |
| Treating a valid certificate as administrative permission | Confuses authentication with authorization | Map authenticated identity to specific permissions |
| Having rotation without the application picking up new credentials | Access failures when the old credential expires | Verify reload mechanisms and connection behavior |
| Deleting the workload while keeping permissions and usable credentials | Access persists beyond the intended lifecycle | Verify the full chain of stopping issuance, revocation, and removing permissions |

Managed identities or short-lived credentials do not make a compromised workload harmless. An attacker inside the process can use that process's legitimate permissions. Therefore, least privilege, workload isolation, protecting credential issuance paths, and behavioral monitoring must still work together.

Remaining secrets need clear usage scope and management accountability. Merely moving a secret from source code to an environment variable does not eliminate risks of exposure via diagnostics, logs, or process-reading permissions.

## 10. Audit evidence and self-check

An access event for a machine identity should help answer: which principal, which evidence was authenticated, which instance executed, which resource was affected, and which policy allowed or denied it. Details such as owner, environment, workload version, and correlation ID connect technical events with operational accountability.

Do not put raw tokens or private keys into logs. Non-sensitive credential identifiers, event IDs, and required attributes can be used per organizational retention policies.

For the invoice system, verify the following scenarios:

| Scenario | Expected behavior |
|---|---|
| Workload with correct identity and permission receives messages | Corresponding task is allowed |
| Another workload self-declares the same name via HTTP header | Not treated as authenticated |
| Staging identity calls production resource | Denied unless an approved permission relationship exists |
| Valid credential performs an out-of-policy operation | Operation is denied |
| Credential is renewed | Application continues using the new credential properly |
| One replica is isolated | Sufficient data exists to identify activity from that replica |
| Service is retired | Ability to obtain credentials and remaining permissions are fully handled |
| Workload is compromised while credentials remain valid | Impact containment and response measures exist beyond credential checks |

Machine identity delivers value when an authenticated identity is connected to least-privilege permissions, an execution environment, and an accountable owner. Managing this relationship well enables operational automation while maintaining control over who accesses resources and when that access must end.
