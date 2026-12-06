# Assessing Impact When a Deployment Account or Workload Identity Is Compromised

A compromised deployment account or workload identity can allow unauthorized actors to operate under the identity of a legitimate person, pipeline, or application. Severity depends not only on whether credentials were read, but also on what that identity is allowed to do, which resources it can reach, how long it remains valid, and whether lateral movement paths to other systems exist.

In Kubernetes, deployment accounts are typically used by engineers, CI/CD systems, or GitOps tools to create and modify workloads. Workload identities are typically attached to Pods via ServiceAccounts, tokens, or workload identity mechanisms so applications can call the Kubernetes API or cloud services. Both identity types serve different purposes and permission scopes, yet both can become serious entry points if credentials leak.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand identities, authorization, workloads, and cluster self-healing. This lesson presents how to assess blast radius when deployment or workload credentials leak, identify lateral propagation paths, respond to incidents, and minimize access permissions.

## 1. Distinguishing Deployment Identities and Workload Identities

Before assessing impact, determine which credential was exposed and whom that identity represents.

| Identity Type | Who or What Uses It | Common Permissions | Impact If Compromised |
|---|---|---|---|
| Deployer user account | Engineer or administrator | Read/write cluster resources, alter config, operate workloads | Attacker can act as that user within granted permissions |
| CI/CD identity | Pipeline, runner, or deployment agent | Apply manifests, update Deployments, read registry or deployment secrets | Can release malicious workloads, alter config, or access artifacts |
| GitOps controller identity | Argo CD, Flux, or similar controller | Sync desired state from repository to cluster | Can apply malicious changes or skew desired state |
| Kubernetes ServiceAccount | Pod or in-cluster controller | Call Kubernetes API per RBAC bindings | Compromised Pod can use token to perform permitted API actions |
| Cloud workload identity | Pod/service linked to IAM role or service principal | Read object storage, call cloud APIs, access databases or secret managers | Can expand impact from cluster into cloud resources |
| Registry/artifact credential | Pipeline or node pulling images | Push/pull images, read packages | Can replace images, distribute malicious artifacts, or read private images |

One Pod can hold multiple identities simultaneously: a ServiceAccount to call the Kubernetes API, a workload identity to call cloud APIs, and application credentials to connect to databases. During investigation, never lump them together as a single "Pod token."

### Identity Is Not the Same as Process or Node

A ServiceAccount is an identity at the Kubernetes API layer. It is not the Linux process user ID inside the container and does not automatically determine read permissions across all node files. Conversely, a container can run as UID 0 while its ServiceAccount has very narrow Kubernetes permissions; or a container can run non-root while its ServiceAccount token holds broad permissions.

Similarly, IAM permissions of the node, kubelet, or container runtime differ from ServiceAccount permissions. If workloads use node credentials or metadata endpoints instead of dedicated workload identities, an incident in one Pod can impact multiple workloads on the same node or across the node pool.

## 2. What Can a Compromised Credential Be?

Credentials are data or proof used by systems to authenticate an identity. Common forms:

- Bearer tokens or JWTs in environment variables, mounted files, logs, or debug outputs.
- Kubernetes ServiceAccount tokens.
- Kubeconfigs containing tokens or client certificates/private keys.
- Cloud access keys, service principal secrets, or session tokens.
- Personal access tokens (PATs) or Git/CI platform credentials.
- Registry passwords or image push tokens.
- SSH private keys or client certificates.
- Application secrets such as database passwords, API keys, or signing keys.

Not all credentials share the same lifetime or revocation method. Short-lived tokens may expire naturally; long-lived access keys remain usable until disabled; client certificates may require changing trust or waiting for expiration. Determine the exact credential type, issuer, audience, subject, issuance time, and revocation mechanism.

### Authentication and Authorization

- **Authentication** verifies identity: which user or workload is calling?
- **Authorization** decides what that identity is allowed to do on which resources.

A leaked credential lets an attacker bypass authentication as a legitimate identity. Subsequent impact is determined by authorization and reachable access paths. Therefore, knowing only "a token leaked" is insufficient to rate severity; you must determine the token's effective permissions.

## 3. Determining Effective Permission Scope

Impact scope starts from the permissions the identity can exercise at the time of compromise. In Kubernetes RBAC, inspect:

- Whether the subject is a User, Group, or ServiceAccount.
- Whether permissions are attached by RoleBindings or ClusterRoleBindings.
- Which `apiGroups`, `resources`, `resourceNames`, and `verbs` are in the Role/ClusterRole.
- Whether bindings sit in a single namespace or apply cluster-wide.
- Whether access exists to subresources such as `pods/exec`, `pods/attach`, `pods/portforward`, or `secrets`.
- Whether `impersonate`, `bind`, `escalate`, or binding creation permissions exist.
- Whether admission policies, Pod Security Admission, NetworkPolicy, and namespace boundaries further restrict actions.

Do not assess permissions purely from Role names like `view`, `edit`, or `admin`. Read the actual rules and active bindings. A custom-named Role can be far broader than its name suggests.

### High-Impact Permissions

| Permission or Capability | Potential Risk |
|---|---|
| `get`, `list`, `watch` on Secrets | Reads credentials and sensitive configs within scope |
| Create/modify Deployment, StatefulSet, Job, or DaemonSet | Replaces images, commands, volumes, or workload settings |
| Create Pod in a namespace | Can create workloads using ServiceAccounts or referencing resources allowed by policy |
| `pods/exec` or `pods/attach` | Executes commands or interacts with processes in permitted Pods |
| Modify RoleBinding/ClusterRoleBinding | Alters who receives permissions; requires very strict control |
| `impersonate` | Sends requests under another identity if API server permits |
| `bind` or `escalate` | Can create or bind permissions beyond current privileges if corresponding RBAC conditions are met |
| Access to Nodes or `nodes/proxy` | Can expand impact to node infrastructure or sensitive API proxies |
| Push images to production registry | Alters artifacts trusted and pulled by workloads |
| Call cloud APIs with broad IAM role | Accesses data, secrets, compute, or control planes outside Kubernetes |

### Indirect Permissions Matter Too

Having no direct `get secrets` permission does not mean an identity cannot reach secrets. For instance, a principal with permission to create or modify Pods in a namespace may be able to configure a Pod referencing a ServiceAccount or mounting Secrets if other policies do not block it. If the principal has `pods/exec` permission, it can interact with running Pods and access data those Pods are permitted to read.

Similarly, permission to modify a Deployment allows changing a workload's image or command. Code running in the Pod can then access whatever resources the ServiceAccount, workload identity, volumes, or network policies permit. This is why both direct permissions and indirect access paths must be evaluated.

Admission policies, Pod Security Admission, policy engines, namespace boundaries, and NetworkPolicies can mitigate some of these paths, yet never assume they are enabled without verifying.

## 4. Assessing Blast Radius

**Blast radius** is the scope of resources, data, and operations that can be affected if an identity is abused. A practical evaluation traces from credentials to permissions, and from permissions to reachable resources.

~~~text
Blast radius depends on:
  identity and credentials
  + directly granted permissions
  + indirectly reachable permissions
  + accessible resources and data
  + lateral movement capability to other systems
  + remaining credential lifetime
  + detection and containment capability
~~~

This is not a standardized scoring formula. It is a checklist of evaluation dimensions to avoid looking only at a single RoleBinding.

### Scope Tiers of Impact

| Scope | Example | Concern Level |
|---|---|---|
| Single workload | Pod with token reading only its own application configuration | Can impact confidentiality of that application |
| Single namespace | CI identity deploying only into `staging` namespace | Can expose secrets, replace workloads, or disrupt that namespace |
| Multiple namespaces | ServiceAccount with ClusterRole or pipeline with broad bindings | Can affect multiple application teams |
| Cluster-wide | `cluster-admin` or ability to modify cluster-level policies/roles | Can control most workloads and data across the cluster |
| External to cluster | IAM role accessing cloud storage, KMS, databases, or projects/subscriptions | Can impact cloud data and resources |
| Software supply chain | Push access to images/packages or editing shared pipelines | Can propagate changes to multiple clusters and environments |

### Questions to Determine Blast Radius

1. Who owns the credential, which system issued it, and how long does it remain valid?
2. Which Kubernetes APIs, cloud APIs, registries, Git repos, or secret managers can it call?
3. Do permissions apply to one namespace, multiple namespaces, or cluster-wide?
4. Can it read Secrets, exec into Pods, create workloads, or swap images?
5. Do workloads have access to customer data, production databases, or object storage?
6. Can the identity create additional credentials, bindings, tokens, or new workloads?
7. Are audit logs sufficient to determine which actions occurred?
8. Can the credential be revoked without causing excessive service disruption?

## 5. Impact Across Confidentiality, Integrity, and Availability

Three impact categories structure incident assessment systematically.

### Confidentiality

Attackers can read data the identity is permitted to access:

- Kubernetes Secrets, certificates, tokens, or kubeconfigs.
- Configuration variables containing endpoints and credentials.
- Database data, object storage, or backups.
- Logs, artifacts, source code, or private images.
- User data and operational details.

A credential with read-only permissions can still cause a severe incident if data is sensitive. Inability to modify resources does not equate to low risk.

### Integrity

Attackers can alter state or data:

- Update workload images, commands, environment variables, or volumes.
- Modify ConfigMaps/Secrets or routing configuration.
- Change RoleBindings, ServiceAccounts, or policies if permitted.
- Push malicious images or alter packages trusted by pipelines.
- Modify business data through database or API permissions held by the workload.

Workload modifications can persist after the initial credential is revoked if the attacker created new Pods, Jobs, CronJobs, bindings, or artifacts.

### Availability

Attackers can disrupt service:

- Scale Deployments to 0 or delete workloads.
- Delete Pods, PVCs, or critical resources if permitted.
- Modify Services, Ingresses, Gateways, or NetworkPolicies.
- Flood requests or spawn CPU/memory-exhausting workloads.
- Break deployment pipelines or release faulty versions.
- Modify autoscaling, quotas, or node pools if corresponding permissions exist.

Not every deployment identity has permission to delete volumes or cluster resources. Always verify actual permissions before drawing conclusions.

## 6. Propagation Paths from a Compromised Identity

A leaked credential can start a chain of incidents. Common propagation paths:

### From Deployment Account to Workload

1. CI/CD account is compromised.
2. Attacker uses pipeline permissions to change manifests or images.
3. Cluster deploys new workloads or updates existing ones.
4. Workloads run with configured ServiceAccounts and workload identities.
5. Code inside Pods reaches resources the workload is permitted to access.

Impact does not stop at the deployment account's own permissions. If a pipeline can update an application authorized to read production data, code running inside that application extends impact to that data.

### From Workload Identity to Cloud

1. Pod is compromised or the Pod's token is stolen.
2. Attacker uses the ServiceAccount token or workload identity token.
3. Authentication links the token to an IAM role/service principal.
4. Cloud APIs permit actions according to the role's policy.
5. Cloud data or resources can be read, modified, or deleted within permitted scope.

Workload identity avoids storing long-lived access keys in containers, yet does not render credentials harmless. If a valid token is stolen, permissions of the linked identity can still be abused while the token remains valid.

### From Registry to Multiple Environments

If production image push credentials leak, an attacker can overwrite artifacts used across multiple clusters or namespaces. One malicious image can propagate further than a single Pod. Therefore, verify image digests, signatures, provenance, push permissions, and the list of workloads that pulled affected artifacts.

### From Secret Read Permissions to Dependent Systems

Secrets can contain database credentials, partner APIs, signing keys, or external system tokens. When a Secret is read, an incident can cross outside Kubernetes boundaries. Maintain a secret-to-service map to know which credentials unlock which external systems.

## 7. Example Assessment of Two Scenarios

### Scenario A: CI Account Only Updates Deployments in Staging

Suppose a CI identity has permission to update Deployments in the `staging` namespace, has no direct Secret read permissions, no RBAC edit permissions, and no production IAM role.

Potential direct impacts:

- Replace images or Deployment configuration in `staging`.
- Take down staging applications or run unintended code.
- Read data accessible to staging workloads.

Indirect risks to check:

- Which ServiceAccounts can the Deployment use?
- Which Secrets can Pods mount?
- Do staging workloads connect to production databases or APIs?
- Does the image registry share credentials or tags with production?
- Does the staging pipeline have write access to repositories or artifacts trusted by production?

If `staging` is genuinely isolated from `production`, blast radius may remain relatively narrow. If `staging` shares production databases, cloud IAM, or registry credentials, impact is far broader.

### Scenario B: Application ServiceAccount Has Broad Permissions

Suppose an API Pod uses a ServiceAccount with a ClusterRole permitting reading Secrets across multiple namespaces and creating Pods. If the token is stolen, an attacker can access sensitive data or create new workloads within policy limits.

Potential impacts:

- Exposure of credentials across multiple applications.
- Unauthorized workload creation or cluster state alteration.
- Using stolen credentials to access databases, cloud accounts, or external services.
- Maintaining persistence via newly created workloads or credentials if permitted to create them.

In this scenario, handle both the leaked token and the overly broad RBAC configuration. Simply deleting the compromised Pod while leaving broad permissions intact risks recurrence.

## 8. Indicators of Identity Abuse

Not every unusual credential use is an attack. Correlate log sources, baselines, and change context.

### Kubernetes API Indicators

- Requests from a ServiceAccount or user outside deployment windows.
- Accessing Secrets, ConfigMaps, or namespaces outside normal scope.
- Unplanned creation of Pods, Jobs, CronJobs, or DaemonSets.
- Changes to Roles, RoleBindings, ClusterRoleBindings, or ServiceAccounts.
- Unusual use of `exec`, `attach`, or `portforward`.
- Changes to Pod images, commands, `hostPath`, privileged settings, or service accounts.
- Changes to Services, Ingresses, Gateways, NetworkPolicies, or autoscaling.

### CI/CD and Registry Indicators

- Pipelines running from unusual branches, runners, actors, or times.
- Artifacts pushed outside release processes.
- Production image tags changing without matching commits/releases.
- Credentials or tokens used from IPs/locations/agents outside baseline.
- Changes to pipeline definitions, runner permissions, or deployment environment protections.

### Cloud and Data Service Indicators

- IAM roles invoked from unusual workloads or sources.
- Spikes in object reads, database queries, or secret manager accesses.
- Changes to IAM policies, trust relationships, keys, or network rules.
- Newly created access keys/sessions or activity outside deployment hours.
- Unusually high data downloads or egress traffic.

### Evidence Sources to Preserve

| Source | Evidence |
|---|---|
| Kubernetes audit logs | Identity, verb, resource, namespace, object, source IP, timestamp, and response |
| CI/CD audit logs | Actor, pipeline run, commit, runner, variable/secret access, and deployment target |
| Cloud audit logs | Principal, role, API action, resource, and request origin |
| Registry audits | Pull/push, digest, tag, actor, and timestamp |
| Workload logs/metrics | Restarts, unusual processes, network egress, application errors, and traffic shifts |
| Git history/reviews | Commits, approvals, branch protection, and pipeline/manifest changes |

Logs may be missing or altered if auditing was never enabled or if an attacker gained logging admin permissions. Ship audit logs to storage with separate access permissions and appropriate retention.

## 9. Severity Assessment

Initial triage can consider three factors:

1. **Permissions:** What can the identity read, modify, delete, or grant?
2. **Assets:** Which data and services lie within reach?
3. **Evidence of abuse:** Is it only potential exposure, or has anomalous activity already occurred?

| Severity Rating | Typical Indicators | Response Direction |
|---|---|---|
| Lower | Test credentials, narrow permissions, non-sensitive resources, no signs of unauthorized use | Revoke/rotate, verify scope, review storage and permissions |
| High | Production credentials or Secret read/workload deploy permissions; unknown whether already used | Treat as active security incident; rapid containment, audit and dependency review |
| Critical | Cluster-wide/cloud-wide permissions, sensitive data, RBAC edit rights, or evidence of resource reads/deletions/mutations | Activate incident response, isolate scope, preserve evidence, coordinate cluster/cloud/security owners |

This is qualitative guidance and does not replace your organization's severity framework. If it is unknown whether a leaked credential was used, never assume there was zero impact.

## 10. Responding When Credentials Are Compromised

The goal is to stop continued use of the credential, prevent lateral spread, preserve necessary evidence, and restore a trusted state.

### Step 1: Confirm Credential Type and Scope

Record:

- Which identity owns the credential and which system issued it.
- Token/key/certificate expiration, audience, scope, or key version.
- Where the credential appeared: Git, logs, image, runner, Pod, file, or endpoint.
- Earliest possible exposure time and most recent observed use.
- Involved clusters, namespaces, cloud accounts, registries, and data services.

Never copy plaintext secrets into tickets, chats, or investigation logs. Use IDs, fingerprints, or redacted resource names.

### Step 2: Restrict Credential Usage

Depending on identity type:

- Revoke PATs, CI tokens, or runner credentials at the issuing platform.
- Disable/rotate cloud access keys or service principal secrets.
- Update workload identity trust policies to stop accepting new tokens.
- Revoke or replace ServiceAccount tokens according to token type and cluster authentication behavior.
- Revoke/rotate client certificates or remove legacy trust per PKI workflows.
- Pause affected pipelines or runners if necessary.

For bearer tokens, deleting a copy from a file does not invalidate the token. Action must be taken at the issuer, API server, IAM provider, or relevant authentication system.

### Step 3: Isolate Propagation Paths

- Pause suspected deployments or GitOps syncs if they continue applying malicious changes.
- Block anomalous access sources at firewalls, egress policies, or identity providers when justified.
- Isolate compromised workloads per organizational procedures while ensuring critical evidence is not destroyed.
- Remove unnecessary RBAC permissions and check newly created bindings.
- Block suspect image digests or artifacts from release flows.
- Protect dependent systems whose credentials may have been read.

Do not mass-delete Pods or Secrets immediately upon detection. Some actions destroy forensic evidence, impair investigation, or cause wider outages. Coordinate containment with cluster owners and incident responders.

### Step 4: Hunt for Persistence and Prior Actions

Inspect:

- New or modified Pods, Jobs, CronJobs, DaemonSets, or Deployments.
- New ServiceAccounts, RoleBindings, ClusterRoleBindings, or tokens.
- Updated image digests and tags.
- Modified ConfigMaps, Secrets, Ingresses, Gateways, and NetworkPolicies.
- Cloud IAM policies, keys, role trusts, or resource policies.
- Registries, Git repositories, pipeline definitions, and runners.
- Databases, object storage, and partner APIs with anomalous access.

Original credentials may be revoked while workloads or bindings created during the intrusion remain. Locate and remove unauthorized state after preserving evidence.

### Step 5: Rotate Related Credentials

If a Secret was read, treat its value as potentially compromised even without observed use. Identify all services trusting that credential and rotate in a controlled order:

1. Issue new credentials.
2. Update the secret manager/Kubernetes Secret or workload configuration.
3. Deploy workloads and confirm connectivity using the new credentials.
4. Revoke old credentials.
5. Inspect logs/audits to confirm old credentials are no longer accepted.

If a token was shared across multiple applications, coordinate rotation schedules to avoid outages. Prioritize splitting shared credentials into separate per-workload identities.

### Step 6: Restore and Verify Trust

- Redeploy from verified sources, images, and manifests.
- Verify image digests, signatures, and provenance per procedures.
- Restore data from backups if evidence shows tampering or deletion.
- Verify IAM/RBAC permissions have returned to least privilege.
- Confirm auditing, alerting, and network policies are functioning.
- Monitor post-recovery to catch lingering old credentials or persistence.

### Step 7: Document and Improve

Build a timeline covering affected assets, leaked credentials, effective permissions, observed actions, containment decisions, revoke/rotate timestamps, and recovery verification evidence. After the incident, update threat models, credential provisioning workflows, RBAC, auditing, and response drills.

## 11. Credential Revocation by Type

There is no single revoke action for every credential type.

| Credential | Revocation / Mitigation Action | What to Verify |
|---|---|---|
| CI/CD token or PAT | Revoke in CI/Git platform; issue new token with narrow scope | Pipelines, runners, caches, and artifacts no longer use old token |
| Long-lived cloud access key | Disable/delete key and issue new credentials | No remaining workloads or scripts depend on old key |
| Cloud federated workload identity | Modify trust policy/subject/audience or remove role assignment | Old tokens expire/are rejected; legitimate workloads still function |
| Kubernetes projected ServiceAccount token | Handle bound Pod/ServiceAccount and token per bound-token mechanics; check lifetime and TokenReview/authenticator | Leaked token no longer accepted; clean Pods receive new tokens with proper permissions |
| Legacy ServiceAccount token Secret | Delete/rotate token Secret or ServiceAccount per cluster mechanics | No old long-lived tokens left in Secrets, backups, or dependent systems |
| Kubeconfig using client certificate | Issue new certificate and revoke/remove old trust per PKI/cluster | Old certificate no longer trusted; existing binding permissions reviewed |
| Database/API credential | Rotate at target system and update workload consumers | Old credentials rejected and connection pools refreshed |
| Registry credential | Revoke token, change push/pull permissions, and inspect artifacts | No unauthorized actors pushing; production images verified |

Note on Kubernetes ServiceAccount tokens: modern projected tokens are typically short-lived and bound to an audience, Pod, or ServiceAccount per issuance mechanics. Legacy tokens can have longer lifecycles. Do not assume restarting a Pod or deleting a random token file revokes every issued copy. Determine token type, issuer, bound object, and cluster authentication behavior.

For client certificates, many clusters lack a simple instant revocation mechanism per certificate like revoking an API token. Replacing certificates, adjusting CA/trust, or waiting for expiration per PKI workflows may be necessary. Verify platform capabilities before declaring a credential invalidated.

## 12. Prevention Through Least Privilege and Short-Lived Identities

### Separate Identities by Role and Environment

- Use dedicated identities per pipeline, namespace, or environment.
- Never use an administrator's kubeconfig for routine CI/CD jobs.
- Separate staging and production deploy permissions.
- Never share ServiceAccounts across applications that do not share a trust boundary.
- Use workload identity instead of long-lived access keys embedded in images or manifests.

### Restrict RBAC Permissions

- Grant only required verbs and resources.
- Prefer namespace-scoped Roles/RoleBindings when cluster-wide permissions are unneeded.
- Avoid granting `cluster-admin` to pipelines or application ServiceAccounts.
- Restrict `get`/`list`/`watch` on Secrets.
- Control permissions to create Pods, modify workloads, `exec`, and `port-forward`.
- Restrict `bind`, `escalate`, `impersonate`, and RBAC modification rights.
- Audit bindings periodically and after every role change.

### Use Short-Lived Credentials with Appropriate Audiences

Short-lived tokens shrink the window of abuse after exposure. Audiences restrict tokens to the right verifying service. Workload identity federation can exchange a Kubernetes token for short-lived cloud credentials without storing cloud keys inside Pods.

However, short-lived tokens can still be abused while valid. If a workload remains compromised continuously, an attacker can request fresh tokens. Therefore, protect processes, nodes, ServiceAccounts, and trust policies rather than merely reducing TTLs.

### Reduce Secret Exposure

- Disable automatic ServiceAccount token mounting if a Pod does not need to call the Kubernetes API.
- Never grant Secret read permissions to workloads that only need to call a Service.
- Use a secret manager with access governed by workload identity.
- Separate Secrets by application and environment.
- Never share production credentials in staging or development.
- Keep secrets out of images, source code, command lines, and logs.

### Strengthen Detection

- Enable Kubernetes audit policies with appropriate detail levels for sensitive access.
- Ship audit logs to storage independent of the cluster.
- Monitor changes to RBAC, ServiceAccounts, Pod specs, and image digests.
- Monitor cloud IAM and secret manager audits.
- Alert on sensitive operations outside deployment windows.
- Establish baselines for pipelines, runners, source IPs, and workload behavior.

## 13. Compromised Credential Assessment Checklist

When receiving an alert, use this checklist so no relevant layer is missed:

| Item | Question to Answer |
|---|---|
| Identity | Which user, CI, ServiceAccount, or cloud identity owns the credential? |
| Issuer | What issued the token/key/certificate, and which authentication mechanism verifies it? |
| Lifetime | How long is the credential valid? Can it be revoked immediately? |
| Kubernetes scope | Which namespaces, clusters, and resources are reachable? |
| RBAC | Does it have Secret read, workload edit, exec, Pod creation, or binding edit permissions? |
| Cloud | Which IAM roles, service principals, or managed service permissions exist? |
| Registry/Git/CI | Can it push images, modify pipelines, or access which repositories? |
| Data | Which Secrets or business data could be read/modified/deleted? |
| Evidence | Are audit logs, CI logs, registry logs, and cloud logs available? |
| Persistence | Were any new workloads, bindings, keys, or artifacts created? |
| Containment | Have credentials been disabled/revoked and propagation paths blocked? |
| Recovery | Have workloads been redeployed from trusted sources and credentials rotated? |

## 14. Inspection Commands for Assessment

The following commands assist in checking permissions and state. They do not replace audit logs and must be run with an appropriately authorized account.

Check current identity:

~~~bash
kubectl auth whoami
~~~

Check whether an identity is allowed to perform a specific action:

~~~bash
kubectl auth can-i get secrets -n shop --as=system:serviceaccount:shop:orders-api
kubectl auth can-i create pods -n shop --as=system:serviceaccount:shop:orders-api
kubectl auth can-i update deployments -n shop --as=system:serviceaccount:shop:deployer
~~~

The `--as` operation requires the caller to hold permission to impersonate the corresponding identity. Results reflect authorization at the moment of the check and do not prove whether the identity has or has not been abused.

List bindings and ServiceAccounts for review:

~~~bash
kubectl get rolebindings,roles -A
kubectl get clusterrolebindings,clusterroles
kubectl get serviceaccounts -A
kubectl get pods -A -o wide
~~~

Check the ServiceAccount attached to a workload:

~~~bash
kubectl get deployment orders-api -n shop -o jsonpath='{.spec.template.spec.serviceAccountName}'
~~~

Check Pod token automount configuration:

~~~bash
kubectl get pod <pod-name> -n <namespace> -o jsonpath='{.spec.automountServiceAccountToken}'
kubectl get serviceaccount <service-account-name> -n <namespace> -o yaml
~~~

Never dump all Secrets or print tokens into shared terminals. When investigating, focus on resource names, metadata, subjects, timestamps, and audit events; inspect secret values only with clear justification in a controlled environment.

## 15. Common Misconceptions

**"A Pod token only allows reading the Kubernetes API."** A ServiceAccount token can be linked to cloud or other service permissions via workload identity. Inspect all trust relationships of that identity.

**"Without `get Secret` permission, someone cannot obtain Secrets."** Permission to create Pods or edit workloads can provide an indirect path to Secrets if admission and other policies do not block it. Assess access to resources workloads are allowed to mount.

**"Short-lived credentials are nothing to worry about if leaked."** Tokens still within their validity window can be abused. If an attacker maintains access to the workload, they can request new tokens.

**"Deleting the Pod revokes the ServiceAccount token."** Revocation depends on whether the token is projected or legacy, bound objects, issuer, and authenticator. Verify the old token is rejected.

**"Changing the database password is enough."** Other credentials such as cloud keys, registry tokens, kubeconfigs, or CI tokens may also be exposed. Inventory every secret potentially accessed.

**"Credentials leaked, yet no anomalous logs means they weren't used."** Logging might not be enabled, may have gaps, or may have been deleted. Absence of evidence does not prove absence of action.

**"Revoking credentials closes the incident."** Workloads, RoleBindings, images, or configuration changes created prior to revocation can still persist. Hunt for persistence and restore a trusted state.

**"`cluster-admin` is only dangerous inside the cluster."** `cluster-admin` can read Secrets and alter workloads; those workloads may access cloud accounts, databases, or external systems. Impact can extend beyond the cluster.

## 16. Self-Check

1. A ServiceAccount token leaks. Why must you inspect RoleBindings, ClusterRoleBindings, and workload identity trusts before determining impact?
2. A CI identity only has permission to update a Deployment, yet the Deployment runs Pods authorized to read production data. What indirect impact is possible?
3. Why can Pod creation permissions expand access scope even when the principal lacks direct `get secrets` permissions?
4. A credential has read-only permissions. What types of data can still make the incident critical?
5. When can an identity incident impact registries, cloud accounts, or external databases outside the cluster?
6. Why should you not assume deleting a Pod or restarting a workload revokes all leaked tokens?
7. Outline the response sequence when a production pipeline's PAT is discovered committed to a repository.
8. After rotating credentials, what types of persistence should be checked before declaring the cluster back in a trusted state?

By assessing impact based on identity, effective permissions, reachable assets, and propagation paths, learners can determine true blast radius instead of looking solely at the leaked token type. Combining least privilege, short-lived credentials, auditing, containment, and rotation reduces the chance that a compromised deployment account or workload escalates into a cluster-wide or cloud-wide incident.
