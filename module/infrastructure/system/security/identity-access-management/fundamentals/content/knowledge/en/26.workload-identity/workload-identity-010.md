# Workload identity federation

## 1. The problem: workloads need permissions without holding long-lived keys

A deployment pipeline needs to push images to a registry. A service running on Kubernetes needs to read objects in storage. A process in a data center needs to call an API on another platform. In all three cases, the receiving party must know which program is requesting access and what that program is allowed to do.

A simple implementation is issuing an API key or service account key, storing it in pipeline or server secrets, and reusing it repeatedly. However, keys can be copied to other environments, make individual runs hard to distinguish, and remain valid after the original workload terminates. Key rotation also requires coordination among the issuer, storage locations, and every consumer.

**Workload identity federation** is a mechanism allowing a target domain to trust identity evidence issued by a source domain for a workload. The target domain verifies the evidence, determines the corresponding principal, and applies its own policies. A common implementation exchanges the source token for short-lived credentials used at the target system.

Workloads can use an identity already confirmed by their runtime platform instead of carrying a pre-provisioned long-lived key for the target domain. This reduces the need to distribute keys to individual workloads; it does not eliminate all signing keys, tokens, or components requiring protection in the IAM system.

Within IAM, separate three questions:

- **What does the source confirm?** For instance, which project a job belongs to, or which service account a workload runs under.
- **What evidence does the target accept?** Issuer, audience, subject, and context conditions must match trust configuration.
- **What may the principal do?** Permissions on APIs and resources are still determined by authorization at the target.

## 2. Components and trust boundaries

| Component | Role in federation | Illustrative example |
| --- | --- | --- |
| Workload | Program needing access to resources outside its runtime domain | Deployment job, pod, data-processing process |
| Source issuer | Confirms workload identity and issues evidence | CI system or workload orchestrator |
| Source evidence | Token or assertion proving identity, with specific lifetime and recipient | Signed JWT intended for a broker |
| Trusted receiver | Verifies evidence and maps identity | Federation endpoint, broker, or security token service |
| Target principal | Identity the target system uses for authorization | Federated principal, role session, or permitted service account |
| Resource server | Enforces permissions on resources | Registry, object storage, internal API |

In this lesson, **broker** is a general term for the component receiving evidence and issuing target credentials. It may be a standalone service or part of the IAM system. Not every federation architecture exposes all components as independent services.

Trusting an issuer does not mean trusting every identity that issuer can attest. For example, a CI platform serving thousands of repositories should not allow every pipeline on that platform to hold enterprise production deployment permissions.

Every trust relationship must be narrowed to the exact intended workload group. Permissions to administer the source issuer, federation configuration, and target policies therefore all belong to the access control chain.

## 3. Typical access flow

```mermaid
sequenceDiagram
    participant W as Workload
    participant I as Source issuer
    participant B as Target broker
    participant R as Resource server
    W->>I: Request evidence for broker audience
    I-->>W: Signed, time-limited source token
    W->>B: Send source token and request credential
    Note over B: Verify token, trust conditions, and principal mapping
    B-->>W: Short-lived credential per policy
    W->>R: Call API using target credential
    Note over R: Authenticate credential and check resource permissions
    R-->>W: Result or access denial
```

This flow has two distinct decision gates:

1. **Federation gate:** whether the workload is accepted as a target principal or permitted to use the selected target identity.
2. **Resource gate:** whether that principal is allowed to perform the specific action on the specific resource.

Successfully exchanging a token yet having the API call denied can be correct behavior: the identity was accepted but lacks permission for the requested operation. Conversely, attaching permissions to a target account is not enough for an external workload to use that account; a trust relationship and permission to switch to that identity are also needed if the architecture requires them.

A related protocol is OAuth 2.0 Token Exchange, which enables requesting a token from a security token service using an input token. This is one mechanism that can be used to build the flow above, not a generic name for all federation protocols. [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html)

## 4. Verifying source evidence

In JWT-based models, being able to read the payload does not mean the identity has been authenticated. A signed JWT can usually still have its contents read; the signature protects integrity and proves the signing source, rather than encrypting payload contents.

Important values typically include:

| Value | Meaning to cross-check |
| --- | --- |
| `iss` | Exact issuer configured as trusted |
| `sub` | Subject within that issuer's identity namespace |
| `aud` | Recipient for which the token was issued |
| `exp`, `nbf` | Accepted time window per token profile |
| Additional attributes | Project, environment, workflow, or workload details required by policy |

The broker must verify the signature using keys bound to the trusted issuer and accept only algorithms configured for that token type. Checking issuer, audience, and rules specific to each JWT type helps prevent mistakenly accepting tokens issued for another context. [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725.html)

In practical design, pay attention to the following points as well:

- Do not merge subjects from two different issuers into one identity simply because their `sub` strings match. The pair of issuer and subject establishes the identifying context.
- Do not use any claim before the token is verified to make authorization decisions. A caller-crafted payload can mimic the structure of a valid payload.
- Do not allow an arbitrary key URL inside a token to become a trusted key source. Key retrieval must follow controlled configuration and discovery mechanisms.
- Claims used for access conditions must be confirmed by an authoritative source. A label filled in by the job submitter does not inherently carry the same trustworthiness as a project identifier issued by the platform.
- Missing required claims must result in denial rather than defaulting to a broader value or a production environment value.

### The two audiences can differ

In a token-exchange flow, the source token may target the broker, while the output credential targets the destination API. These are two token usages with two different recipients.

For example, a source token with `aud = urn:example:artifact-broker` is not automatically a registry access token. The registry must also not accept that token merely because the source issuer appears on a trust list elsewhere. Each receiver must check credential type and audience according to its own contract.

## 5. Identity mapping and authorization

After verifying evidence, the system must decide which target principal the source attributes correspond to. Two common arrangements exist:

| Arrangement | Authorization approach | Controls needed |
| --- | --- | --- |
| Direct authorization for federated principal | Resource policies reference federated identities or identity sets | Identity set scope and attribute conditions |
| Using a target role or service account | Workload is allowed to obtain a session or credential for the target identity | Permission to use the target identity and permissions held by that identity |

These two patterns depend on platform capabilities. Do not assume all products use identical terminology or the same intermediate steps.

If using a target service account, evaluate separately:

- **Who may use the account?** Only workloads matching defined trust relationships.
- **What may the account do?** Only operations and resources needed for the task.
- **Can actions be traced back to the source?** Logs must retain sufficient info about source identity and target session per system capability.

Consolidating many workloads into one shared administrative account can keep federation working while losing permission isolation. For instance, a build pipeline only needs to write artifacts, while a release pipeline needs to deploy a service. Those two tasks should not implicitly receive the same project-wide admin permissions.

## 6. Example: pipeline allowed only to write one application's artifacts

Suppose an enterprise has a repository containing the `invoice-api` application. Only the release workflow of that repository, running in a protected release environment, is allowed to write artifacts into that application's dedicated storage area. Pull-request check workflows do not have this permission.

The following example uses **hypothetical claims and policies for illustration**, not configuration to copy verbatim into a provider. Claim names, subject formatting, environment protection mechanisms, and mapping rules must match the deployment platform.

Illustrative source payload:

```json
{
  "iss": "https://ci.example.org/oidc",
  "sub": "project:repo-471:workflow:release:environment:production",
  "aud": "urn:example:artifact-broker",
  "repository_id": "repo-471",
  "workflow_id": "release",
  "environment": "production",
  "iat": 1900000000,
  "exp": 1900000300
}
```

Timestamps illustrate only a five-minute validity window. This payload contains no signature and is not a credential for real use.

A conceptual policy can be expressed as follows:

```yaml
# Pseudoconfiguration: not a product schema.
trustedSource:
  issuer: https://ci.example.org/oidc
  acceptedAudience: urn:example:artifact-broker
  requiredClaims:
    sub: project:repo-471:workflow:release:environment:production
    repository_id: repo-471
    workflow_id: release
    environment: production
mappedPrincipal: artifact-writer-invoice-api
destinationPermission:
  action: artifact.upload
  resource: artifacts/invoice-api/releases/*
credentialPolicy:
  maximumLifetimeSeconds: 600
  allowPrivilegeExpansion: false
```

`artifact.upload` and the resource path above are also illustrative symbols. In deployment, use the actual permissions, resource identifiers, and conditions supported by the target system.

This policy is meaningful only if the CI platform genuinely guarantees the claims above. Control who can edit the release workflow, who can approve the environment, and which job types can request tokens with those attributes. Checking only the `main` branch name while untrusted users can modify workflows or spoof environment labels will not create a trustworthy deployment boundary.

Stable identifiers like repository IDs are generally more reliable than mutable or reusable display names. Still, a stable ID does not replace repository permission governance: someone who takes control of the source can cause the platform to issue a valid token for a malicious workload.

### Requests that must be denied

| Scenario | Expected outcome |
| --- | --- |
| Same issuer but different repository | Does not receive `invoice-api` credentials |
| Right repository but pull-request check workflow | Fails release condition |
| Right subject but audience intended for another system | Denied at federation gate |
| Expired token or tampered payload | Denied during evidence verification |
| Exchanges valid token then writes to another application's artifact area | Denied at resource gate |
| Token missing required environment claim | Denied, does not infer production |

This table helps separate identity verification from permission scope checks. A complete design needs both layers.

## 7. Another example: Kubernetes workload accessing external systems

In a supported architecture, a pod can receive a service account token with an audience intended for a federation receiver. The receiver verifies the cluster's issuer, audience, and service account identity, then grants permissions in the external system.

Subjects formatted as `system:serviceaccount:namespace:name` typically represent a ServiceAccount identity in Kubernetes. However, the same subject string can appear across different clusters. Checking only namespace and service account name while ignoring the cluster issuer loses part of the identity context.

Also distinguish **logical name** from **entity with a specific lifecycle**. Deleting and recreating a service account with the same name may allow a name-based federation relationship to keep matching. When binding to an exact entity is required, check whether the source system provides an appropriate immutable identifier and whether the receiver supports checking it. Do not assume changing or deleting an object at the source immediately invalidates all credentials already issued at the target.

Permission to create pods or run code under a trusted service account is a permission that impacts external cluster access. Someone lacking direct object storage permissions can still reach it if permitted to freely create workloads using an identity federated with storage permissions.

Federation therefore extends the trust chain from the target domain back to workload governance at the source domain.

## 8. Token lifecycle and revocation capability

Federation usually involves short-lived credentials, yet at least two lifecycles must be managed: source evidence and target credentials. The two credentials can have different expiration times.

For example, a source token with two minutes left might be used to request a target credential living ten more minutes if service policy permits. Do not infer that output credentials automatically expire at the same time as input tokens. The design must explicitly specify time limits and accept risks appropriate to the task.

During operation:

- Request credentials only when needed; keep them in memory or protected runtime storage instead of writing them into repositories or artifacts.
- When renewal is needed, obtain fresh evidence from the source platform via supported mechanisms. Do not assume source tokens or target credentials always have refresh tokens.
- If caching credentials, partition caches by source identity, target identity, audience, scope, and necessary authorization context. A shared cache can accidentally hand production credentials to another workload.
- Renew before expiration with a reasonable buffer while avoiding having many instances request tokens simultaneously.
- When the issuer or broker fails, bound retries and surface clear errors. Do not fall back to a long-lived administrative key just to keep access flowing.

Deleting a federation binding generally blocks subsequent credential acquisitions. Already issued credentials may remain usable until expiration unless the system has revocation or policy checks that invalidate them earlier. The effect of removing resource permissions also depends on how the target evaluates permissions and configuration propagation latency.

Response plans must distinguish blocking new issuance, invalidating existing sessions, and blocking actions at resources. Fixing only one side may not achieve immediate access termination.

## 9. Commonly overlooked risks

### Overly broad trust

Conditions like “any token from this CI platform” or “any workload in this namespace” are appropriate only when that entire scope genuinely shares the same trust level. A namespace shared across multiple teams is rarely a narrow enough boundary for production permissions.

### Confusing runtime controls with credential protection

Short-lived tokens are still credentials. If it is a bearer token, whoever obtains it can use it while valid under conditions enforced by the receiver. Do not print tokens in logs, embed them in error messages, or pass them through shared artifacts.

Federation also does not prove a workload runs safe code. If the runtime is compromised, an attacker can leverage that runtime's legitimate token-acquisition rights. Combine workload isolation, deployment permissions, source protection, and least-privilege resource permissions.

### Confused deputy and arbitrary target identity requests

A broker authorized to mint multiple session types can be abused if it merely verifies a token and follows whatever role or account the caller asks for. The broker must verify the relationship between the source identity and permitted target identities. Callers must not unilaterally decide that a valid token for workload A suffices to receive credentials for administrative account B.

### Mapping that loses context

If every pipeline collapses into a `ci-runner` principal, the system may struggle to separate permissions and trace access sources. Preserve or record necessary attributes such as issuer, project ID, workload type, and execution run while avoiding placing unnecessary sensitive data into tokens or logs.

## 10. Observability and diagnosing errors gate by gate

Useful logs should correlate evidence issuance events, federation requests, and resource access events. Record timestamp, issuer, subject or normalized identifier, target principal, policy outcome, correlation ID, and requested resource. Specific fields depend on platform capabilities and privacy policies.

Do not log full tokens or credentials. Only enough information is needed to correlate events and distinguish causes.

| Symptom | Appropriate diagnostic question |
| --- | --- |
| Workload cannot obtain source evidence | Does the runtime have permission to request the right token type and audience? |
| Broker rejects issuer or signature | Do issuer configuration, key source, and key rotation state match? |
| Broker rejects conditions | Do actual subject and claims match the configured binding? |
| Token treated as expired or not yet valid | Are clocks and lifetime calculations aligned? |
| Token exchange succeeds but API denies | Does the actual principal have permission on the exact resource and operation? |
| Access works then fails after a while | Are credentials renewed properly, or is a cache holding expired tokens? |

When actual claims differ from expectations, find the root cause in the source identity contract or mapping configuration. Loosening conditions to accept every subject may mask an immediate error while opening permissions to unintended workloads.

## 11. Integrating federation into the IAM governance lifecycle

A federation binding is a permission-granting path that needs a clear owner and purpose, just like a role binding or service account usage permission. When onboarding a workload, define the issuing source, accepted identity, required resources, credential lifetime, and audit trail.

When a workload changes, evaluate the impact of moving repositories, switching clusters, changing workflows, altering source administration permissions, or introducing new release environments. A small change at the source can break access or cause a different set of workloads to match trust conditions.

When a workload is retired, revoke unneeded bindings, clean up unused target permissions, and handle existing credentials using platform-supported mechanisms. Do not leave an unowned trust relationship intact simply because no recent activity was observed.

Administrative accounts capable of modifying issuers, federation configurations, or target principal permissions must be protected commensurately. Workloads do not perform interactive MFA like humans; instead, assurance comes from the runtime platform, evidence-issuance mechanisms, and administrative controls protecting that chain.

## 12. Self-check questions

1. Why is verifying a token signature alone insufficient to grant a workload production access?
2. If the same issuer mints tokens for two repositories, which policy prevents the other repository from receiving this application's permissions?
3. Why is a token intended for the broker not automatically usable at the resource API?
4. What can still happen after deleting a federation binding if target credentials have not expired?
5. How does permission to create workloads under a service account relate to permissions on external systems?

A sound federation design clearly explains source identity, trust conditions, target principal, action scope, and credential lifecycle. If any link is unclear, eliminating long-lived keys alone does not guarantee access permissions are properly constrained.
