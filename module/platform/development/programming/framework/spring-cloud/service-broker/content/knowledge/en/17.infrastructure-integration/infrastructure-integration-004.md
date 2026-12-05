# Managing Provider Account Credentials and Least Privilege

A service broker must authenticate when calling external infrastructure APIs to create, update, look up, and reclaim resources. The account used for these commands typically has broader permissions than a consumer application. If the broker stores long-lived access keys or is granted administrative rights over an entire cloud account, a single misconfiguration can impact numerous service instances and tenants.

In the **SPRING_CLOUD_SERVICE_BROKER** module, provider integration needs to be designed around a dedicated broker identity, short-lived credentials, and least privilege aligned with the resource lifecycle. Spring Cloud Open Service Broker (SCOSB) handles the Open Service Broker API (OSB API) contract; the infrastructure integration layer requires a credential management layer and provider adapters to safely invoke cloud or Kubernetes APIs.

This lesson explains how to distinguish credential types, choose workload authentication mechanisms, scope permissions by operation and resource boundary, manage secrets and rotation, configure Spring, isolate accounts by tenant, test permissions, and operate auditing.

## 1. Distinguishing Three Authentication Boundaries

A broker typically interacts with at least three distinct identity groups. Credentials should never be shared across them.

| Identity | Caller | Purpose | Example |
|---|---|---|---|
| Platform-to-broker | Cloud Foundry, Kubernetes platform, or marketplace calling the broker | Authenticates OSB API requests to the broker | HTTP Basic, mTLS, or gateway |
| Broker-to-provider | Broker process calling provider APIs | Manages databases, buckets, queues, volumes, or other resources | Workload identity, IAM role, service account |
| Binding-to-service | Consumer application connecting to a bound service | Accesses a database, cache, or service instance | Per-binding username/password, certificate, or token |

**Platform-to-broker credentials** protect broker endpoints. They prove that a request comes from a platform or client authorized to call the broker. These credentials do not automatically grant the broker permission to create resources at the provider.

**Broker-to-provider credentials** represent the broker workload's identity in the infrastructure. They permit the broker to perform the granted set of administrative operations. Never send these credentials to the platform or consumers.

**Binding credentials** are issued per consumer after a bind operation. They should only allow the consumer to access the exact requested resource with granted permissions. Never use the broker's access key as credentials in a binding response.

~~~mermaid
flowchart LR
    P["Platform"] -->|"Platform credential"| B["Service broker"]
    B -->|"Broker workload identity"| I["IAM / Identity provider"]
    I -->|"Short-lived token"| B
    B -->|"Scoped provider API calls"| C["Cloud / Kubernetes provider"]
    B -->|"Binding-specific credential"| A["Consumer application"]
    A -->|"Use service instance"| R["Database / Cache / Service"]
~~~

Separating these three boundaries limits the blast radius if a credential is compromised. If a binding password is leaked, that consumer's access can be revoked without rotating provider admin keys. If a broker credential is leaked, the impact is bounded by the broker's IAM policy.

## 2. Least Privilege Principles for Brokers

Least privilege means the broker identity holds only the permissions necessary to perform its assigned tasks, within the exact resource scope and time window required.

When designing permissions, answer four questions:

1. **Who?** Which workload or component performs the operation?
2. **What?** Create, read, update, delete, tag, or manage credentials?
3. **On which resources?** Which account, project, namespace, region, resource type, or specific resource?
4. **For how long?** How long do credentials live, and can permissions be granted temporarily?

Do not grant full cloud account administrator privileges just because the broker needs to create a database. Analyze the operations actually needed at each lifecycle stage.

| Broker Operation | Provider Permissions Potentially Needed | Recommended Scope Restriction |
|---|---|---|
| Provision | Create resource, read creation status, attach metadata/tags | Resource types and accounts/projects managed by the broker |
| Fetch / status check | Read resource metadata and status | Resources belonging to persisted instances |
| Update | Modify supported attributes | Permitted resources and updatable fields |
| Deprovision | Delete resource or release allocation | Broker-owned resources |
| Bind | Create consumer-facing principal, role, or credential | A specific service instance or database |
| Unbind | Revoke binding principal or credential | Exact principal created by the binding |
| Reconciliation | Read state, find resources with broker markers | Broker-managed account/project and tag/namespace |
| Secret management | Create, read, rotate, or delete secrets | Secret paths scoped by provider and binding |

A permission needed only for reconciliation does not have to allow resource deletion. Separating read permissions from mutating permissions lets the broker run verification jobs under a more restricted identity.

### Avoid Habitual Wildcard Permissions

Permissions such as wildcards, Administrator, Owner, `cluster-admin`, or reading all secrets usually far exceed actual needs. Use broad permissions only when the provider lacks fine-grained controls and the justification, scope, and compensating controls have been explicitly reviewed.

If a provider API requires account-level list permissions to locate resources, restrict that permission to a dedicated account/project and filter results using broker-managed metadata. Never widen delete or write permissions just to solve a read query.

## 3. Building a Permission Matrix Before Configuring IAM

Before creating an IAM policy or Kubernetes Role, list the operations performed by each provider adapter. A matrix exposes excess permissions and supports security reviews.

Example for a broker managing PostgreSQL:

| Adapter Task | Required Action | Not Needed by Default |
|---|---|---|
| Create database instance | Create database resource and attach broker tags | Modify account IAM policies |
| Check provision | Read operation/resource status | Read application data inside the database |
| Increase storage | Modify storage parameters of managed resource | Change networking across all resources |
| Create binding | Create database role/user with binding permissions | Create cloud admin users |
| Revoke binding | Disable/drop exact role/user | Delete the database instance |
| Deprovision | Delete resource belonging to verified instance | Delete resources lacking broker markers |
| Reconciliation | Read resources and match tags/IDs | List secrets belonging to other tenants |

From this matrix, build policies following these rules:

- Separate cloud control-plane permissions from database data-plane permissions.
- Separate instance operations from binding operations where possible.
- Allow only approved regions, projects, namespaces, and resource types.
- Use broker-originated tags/labels to identify broker-owned resources.
- Never allow request parameters to dictate the policy, role, or account used by the broker.
- Re-review policies whenever adding new provider features or changing the service lifecycle.

## 4. Preferring Workload Identity and Short-Lived Credentials

The safest approach is usually for the broker to prove its identity via the runtime environment and receive short-lived tokens from an identity provider. That way, the application does not need to carry long-lived access keys in configuration files.

| Infrastructure | Mechanism to Consider | How It Works |
|---|---|---|
| AWS | IAM role for workloads, EKS Pod Identity, or IRSA | Pod/compute workload receives temporary credentials bound to an IAM role |
| Google Cloud | Workload Identity Federation or service account impersonation | Workload proves external identity to obtain a service account token |
| Azure | Managed Identity / workload identity | Workload acquires tokens from Microsoft Entra ID without storing long-lived client secrets |
| Kubernetes | Short-lived ServiceAccount tokens and RBAC | Pod uses Kubernetes identity to call the API server within granted namespaces/scopes |
| On-premises systems | Vault or identity broker | Workload authenticates with a credential issuer to receive policy-scoped secrets/tokens |

Short-lived credentials reduce exposure windows if compromised. The broker should request tokens with the appropriate audience and scope, never receiving tokens broader than the provider adapter requires.

### Token Issuance Flow

~~~mermaid
sequenceDiagram
    participant W as Broker workload
    participant ID as Identity provider
    participant IAM as IAM policy
    participant API as Provider API

    W->>ID: Prove workload identity
    ID->>IAM: Check role and policy
    IAM-->>ID: Granted permissions
    ID-->>W: Short-lived access token
    W->>API: Call API with token
    API->>IAM: Evaluate action/resource
    IAM-->>API: Allow or deny
    API-->>W: Operation result
~~~

Tokens have expiration times. The provider client or credential provider must refresh before expiration with a buffer and jitter so multiple replicas do not refresh simultaneously. Never cache tokens indefinitely or assume a token remains valid after workload identity revocation.

## 5. When Are Static Credentials Necessary?

Some legacy providers or environments do not yet support workload identity. In those cases, the broker may need a client secret, API key, or access key. This should remain a tightly controlled fallback:

- Store secrets in Vault, a cloud secret manager, or a dedicated secret management system.
- Grant secret read permissions only to the broker's service identity.
- Separate secrets by environment and provider account.
- Define expiration dates, rotation schedules, and revocation procedures.
- Never commit secrets to Git, Docker images, Helm values, or shared configuration files.
- Never pass secrets in query strings, logs, tracing, or error messages.
- Consider issuing separate credentials per provider account or tenant group.
- Track last-used timestamps, creation dates, and expiration dates.

Do not place secret values directly inside `application.yml`. Configuration files should only specify the authentication mode and a reference to the secret:

~~~yaml
broker:
  providers:
    primary:
      type: aws
      region: ap-southeast-1
      credential-mode: workload-identity
    legacy:
      type: external-api
      credential-mode: secret-manager
      secret-reference: secret://broker/providers/legacy-api
~~~

The configuration snippet above contains only metadata and secret references. Never place real access keys, client secrets, or passwords in YAML. Secret values are fetched at runtime from an authorized store.

## 6. Structuring the Credential Layer in Spring

Do not let every provider adapter read environment variables or decrypt secrets independently. Define an abstraction so adapters receive credentials for the provider/account selected by the broker.

Example model:

~~~java
import java.time.Instant;
import reactor.core.publisher.Mono;

public record ProviderTarget(
        String providerId,
        String accountReference,
        String region
) {
}

public record ProviderSession(
        String accessToken,
        Instant expiresAt
) {
}

public interface ProviderCredentialProvider {

    Mono<ProviderSession> acquire(ProviderTarget target);
}
~~~

`ProviderTarget` holds the account reference verified by the broker. `ProviderSession` represents the token and its expiration timestamp. Implementations can obtain tokens via workload identity, SDK credential chains, or a secret manager.

Example service using the credential provider:

~~~java
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class ProviderProvisioningGateway {

    private final ProviderCredentialProvider credentialProvider;
    private final ProviderApiClient providerApiClient;

    public ProviderProvisioningGateway(
            ProviderCredentialProvider credentialProvider,
            ProviderApiClient providerApiClient) {
        this.credentialProvider = credentialProvider;
        this.providerApiClient = providerApiClient;
    }

    public Mono<ProviderResult> provision(
            ProviderTarget target,
            ProvisionCommand command) {

        return credentialProvider.acquire(target)
                .flatMap(session -> providerApiClient.createResource(
                        target,
                        session.accessToken(),
                        command));
    }
}
~~~

This is an abbreviated architectural example; `ProviderApiClient`, `ProvisionCommand`, and `ProviderResult` belong to the application domain. In production systems, keep tokens in memory only as long as needed and never emit them into logs or exceptions. If a provider SDK already supports credential refresh, prefer the SDK's official credential chain rather than writing custom request-signing logic.

### Separating Non-Secret Configuration from Credentials

`@ConfigurationProperties` can be used to bind provider ID, region, account reference, and credential mode. The credential provider is responsible for acquiring tokens when needed.

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "broker.providers.primary")
public record ProviderProperties(
        String type,
        String region,
        String accountReference,
        String credentialMode,
        String secretReference
) {
}
~~~

Do not add `accessKey`, `secretKey`, or `password` fields to shared properties objects unless specifically required. If binding a secret from a secret manager is unavoidable, use a controlled type and lifecycle, avoid logging the object, and keep secret values out of actuator endpoints.

## 7. Authorization by Resource and Tenant

A broker may manage resources for multiple organizations or tenants. Never allow callers to submit an account ID, role ARN, project ID, or Kubernetes namespace and have the broker use it directly.

Instead, the broker maintains a managed mapping:

~~~mermaid
flowchart TD
    A["Authenticated tenant"] --> B["Tenant-to-provider mapping"]
    B --> C["Provider account reference"]
    B --> D["Allowed regions and plans"]
    B --> E["Namespace and resource policy"]
    C --> F["Credential provider"]
    D --> F
    E --> F
    F --> G["Short-lived provider session"]
~~~

Example internal mapping:

| Authenticated Tenant | Provider Account Reference | Region | Namespace |
|---|---|---|---|
| org-001 | cloud-account-a | ap-southeast-1 | broker-org-001 |
| org-002 | cloud-account-b | ap-southeast-2 | broker-org-002 |

Tenant identifiers must come from an identity or context verified by the broker. Do not trust an `organization` field in `parameters` unless bound to the caller. Account and namespace selection must pass through server-side policy.

Isolation models can include:

- **Dedicated account per tenant:** strong isolation, higher operational overhead.
- **Account per tenant group:** balance between isolation and management.
- **Shared account with resource boundaries:** requires strict policies, mandatory tags/labels, and ownership checks before every operation.
- **Tenant-assumed role:** the broker uses its base workload identity to assume a restricted role scoped to the mapped account or tenant.

Regardless of model, never allow tenants to pick provider credentials or specify an arbitrary role in OSB API requests.

## 8. Least Privilege Example on Kubernetes

When the provider is the Kubernetes API, the broker typically needs to create and manage certain resources within designated namespaces. Use namespace-scoped **Role** and **RoleBinding** rather than granting **cluster-admin** to the broker's ServiceAccount.

Example Role scoped to a dedicated namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: service-broker-resource-manager
  namespace: broker-org-001
rules:
  - apiGroups: [""]
    resources: ["services", "configmaps", "persistentvolumeclaims"]
    verbs: ["get", "list", "watch", "create", "patch", "delete"]
  - apiGroups: ["apps"]
    resources: ["deployments", "statefulsets"]
    verbs: ["get", "list", "watch", "create", "patch", "delete"]
~~~

Bind the Role to the broker's ServiceAccount in that namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: service-broker-resource-manager
  namespace: broker-org-001
subjects:
  - kind: ServiceAccount
    name: service-broker
    namespace: broker-system
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: service-broker-resource-manager
~~~

The RoleBinding in this example can reference a ServiceAccount in a different namespace. The Role still confines granted permissions to the **broker-org-001** namespace. Verify the exact namespaces and resource types that the adapter actually uses.

If the broker needs to manage Kubernetes Secrets, add minimal permissions for that exact use case. `list` or `watch` permissions on secrets can expose many secrets in the namespace; do not add those verbs merely for debugging convenience. Kubernetes RBAC also cannot restrict `create` using `resourceNames` in the way many people expect. Separate namespaces, admission policies, or external secret controllers may be needed to bound scope.

The broker's ServiceAccount should configure `automountServiceAccountToken` and projected tokens according to cluster requirements. If a specific pod does not need to call the Kubernetes API, do not mount the token into that container. Never grant a broad ClusterRoleBinding just because the broker needs to create resources in a single namespace.

## 9. Permission Examples on Cloud Providers

With AWS, Google Cloud, or Azure, use IAM roles, service accounts, or managed identities attached to workloads. Policies must restrict by resource type, account/project, region, tags, or resource groups supported by the provider.

A policy review for a database-managing broker should examine:

| Permission Group | Review Questions |
|---|---|
| Create | Can it only create database resources belonging to the service broker? |
| Read | Does it need to read every database in the account or only managed resources? |
| Modify | Are updatable attributes and resource scopes restricted? |
| Delete | Are tags/ownership verified before deletion? |
| Identity | Does the broker need to create IAM users/roles or only database principals? |
| Pass/impersonate role | Can delegated roles be restricted to specific targets? |
| Secret access | Can it only read the broker's secret prefix or secret IDs? |
| Network | Does it need to modify security groups/firewalls, and within what scope? |

Do not grant permissions to modify IAM, networking, or secrets simply because they might be useful in the future. When a new feature requires new permissions, update the policy alongside code changes and review them together as part of the release.

## 10. Secret Management and Rotation

Long-lived credentials must be replaced before expiration or immediately upon signs of compromise. Rotation must coordinate between the identity provider, broker runtime, and provider adapter to avoid interrupting operations.

### Rotation for Short-Lived Credentials

With workload identity and short-lived tokens:

1. Track the token's expiration timestamp.
2. Refresh ahead of expiration with a safety buffer.
3. Add jitter so replicas do not refresh at the same instant.
4. If refresh fails, perform bounded retries and classify the error.
5. Never continue using an expired token.
6. Monitor refresh failure rates and remaining token lifetime.

### Rotation for Long-Lived API Keys or Client Secrets

For providers that only support static secrets, use an overlapping replacement process when supported by the provider:

1. Create a new credential with the same least-privilege scope.
2. Store the new version in the secret manager.
3. Update the broker to read the new version or refresh the secret reference.
4. Run a non-mutating provider operation to confirm the new credential works.
5. Switch all replicas to the new credential.
6. Monitor authentication errors and confirm no requests still use the old credential.
7. Revoke the old credential.
8. Write an audit record noting the actor, timestamp, and version.

If the provider does not support two active credentials simultaneously, schedule a rotation plan with a maintenance window and rollback capability. Never delete the old credential before confirming the broker has switched to the new one.

### Caching and Refreshing

Never cache secrets indefinitely. Caches should have a short TTL tied to token expiration and support invalidation when secret versions change. Across multiple replicas, avoid having all replicas refresh in lockstep; use jitter or refresh coordination if needed.

Never record token values in metric labels, logs, trace attributes, or exception messages. Log only the provider ID, masked account reference, credential version, expiry bucket, and refresh outcome.

## 11. Handling Rejected Credentials or Unavailable Providers

Provider calls can fail due to expired tokens, revoked policies, locked accounts, quotas, or transient provider API errors. Do not collapse all of these into a single generic provision error.

| Error Group | Handling Approach |
|---|---|
| Expired token | Refresh token/credential and retry once if the operation is safe |
| Permission denied | Do not continuously retry; log the denied action/resource and alert operations |
| Disabled account or role | Halt operation and alert on identity configuration |
| Secret manager timeout | Bounded retry; keep operation in an inconclusive state |
| Provider throttling | Backoff with jitter and respect `retry-after` if present |
| Provider 5xx or network timeout | Check idempotency/provider operation before retrying |
| Resource not owned by broker | Do not delete or modify; require reconciliation/manual review |
| Policy changed mid-operation | Re-verify current permissions before the next side effect |

When a provider returns permission denied, never automatically request broader permissions. Identify the specific denied action and resource, then update the IAM policy through a reviewed governance workflow.

If a timeout occurs after the provider may have executed the operation, look up the provider operation ID or resource marker before resending. Retrying a resource creation command without idempotency can create duplicate resources.

## 12. Auditing and Observing Permission Usage

Every significant provider call should carry audit context answering which workload executed the operation, on which account, and why.

An audit event can record:

| Field | Example |
|---|---|
| actor | broker-service-account |
| tenant reference | verified org-001 |
| provider | aws / gcp / azure / kubernetes |
| account reference | cloud-account-a |
| operation ID | op-123 |
| service instance ID | instance-100 |
| action | CreateDatabase |
| resource reference | resource-9a8f |
| credential mode | workload-identity |
| credential version | version-12 |
| result | allowed / denied / success / failure |
| timestamp | execution timestamp |
| correlation ID | ID linking logs across components |

Never log access tokens, client secrets, private keys, passwords, or full HTTP `Authorization` headers. If you need to correlate with a credential, log only the secret version or a non-reversible fingerprint.

Useful metrics:

- Provider request count by action and result.
- Permission denied error count by provider/account.
- Token refresh success rate.
- Count of credentials nearing expiration.
- Count of provider calls using static credentials.
- Count of resources rejected due to unverified ownership.
- Count of operations halted due to policy or account mapping.

Alerts should target actionable events, such as repeated token refresh failures, expiring credentials, or a new action denied by IAM right after deployment.

## 13. Testing Credential Providers and Least Privilege

Testing must not only verify that provider calls succeed. It must prove the broker cannot perform operations beyond its granted permissions.

| Test Case | Expected Result |
|---|---|
| Broker acquires token from workload identity | No static secret required in configuration |
| Token nearing expiration | Credential provider refreshes before expiration |
| Expired token | Does not send requests with the stale token |
| Policy allows create in account A | Resource creation in account A succeeds |
| Request picks account outside mapping | Rejected before calling provider |
| Action absent from IAM policy | Provider returns permission denied; broker does not escalate permissions |
| Resource lacks ownership tag/label | Blocks update/delete |
| Tenant A requests Tenant B's resource | Authorization fails |
| Non-existent secret reference | Operation fails cleanly without logging secrets |
| Rotation to new secret version | Broker switches to new version before revoking old version |
| Kubernetes Role scoped to one namespace | Cannot access resources in other namespaces |
| Kubernetes broker does not need to read Secrets | Has no `list`/`watch` permissions on secrets |
| Logs and traces | No plaintext tokens or secrets appear |
| Provider timeout after create | Reconciliation avoids creating duplicate resources |

Include unit tests for credential providers, integration tests against an IAM sandbox or test cluster, and policy tests verifying both allow and deny paths. Mocking a provider client that always returns success does not prove least privilege works.

## 14. Rollout Process for a New Provider

When onboarding AWS, Google Cloud, Azure, Kubernetes, or an internal provider, proceed in order:

1. List the resources the offering will create, update, read, and delete.
2. Write an action/resource matrix for each operation.
3. Choose workload identity or a short-lived credential mechanism if supported by the provider.
4. Provision a dedicated account/project/namespace or role for the broker.
5. Author policies restricting actions, resources, regions, and tenant scope.
6. Design the mapping from authenticated tenants to provider account references.
7. Build a dedicated `ProviderCredentialProvider` and provider adapter.
8. Place secrets in the secret manager; Spring configuration holds only metadata and references.
9. Set up refresh, rotation, auditing, and alerts.
10. Test allow/deny permissions, tenant isolation, token expiry, and resource ownership.
11. Roll out through dev/staging environments before production.
12. Periodically review policies and revoke permissions no longer used by code.

When modifying a provider adapter, update the permission matrix and policies alongside functional changes. Never wait until production reports permission denied and then attach a broad admin role as a quick fix.

## 15. Security Review Checklist

Before promoting a provider-connected broker to production, verify:

- Platform credentials, provider credentials, and binding credentials are kept separate.
- The broker runs using workload identity or short-lived credentials whenever possible.
- No plaintext secrets exist in Git, images, logs, traces, or application YAML.
- IAM policies grant only required actions for the exact resources/accounts/regions.
- Create, modify, delete, and read permissions are reviewed independently.
- Tenant-to-account mappings are broker-managed and verified.
- Provider resources carry tags/labels to establish ownership.
- Kubernetes uses namespace-scoped Role/RoleBinding without granting `cluster-admin` arbitrarily.
- Tokens and secrets have expiration, rotation, invalidation, and auditing.
- Permission denied never triggers automatic privilege escalation.
- Retries on provider calls enforce idempotency and reconciliation.
- Tests verify both allow and deny paths.
- Alerts exist for credential expiration, refresh failures, and permission drift.

## Conclusion

A broker needs a dedicated identity to manage resources at providers, with just enough permissions for provision, update, bind, unbind, deprovision, and reconciliation. Separate platform, broker, and consumer credentials; prefer workload identity and short-lived tokens; store static secrets in a secret manager; scope IAM by action, resource, account, region, and tenant; and establish rotation, auditing, and deny-path testing. In Spring Cloud Service Broker, a dedicated **ProviderCredentialProvider** and provider adapter ensure infrastructure operations use the right identity, reduce excess privileges, and keep credentials out of OSB API data flows.

## References

- [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — managing application configuration and externalized configuration sources.
- [AWS IAM Best Practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html) — least privilege, temporary credentials, and workload roles.
- [Google Cloud Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation) — workload authentication without long-lived service account keys.
- [Microsoft Entra Workload ID](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation) — federation and workload identities.
- [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role, ClusterRole, RoleBinding, and API permissions.
- [Kubernetes Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity and ServiceAccount tokens.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — storing, rotating, accessing, and auditing secrets.
