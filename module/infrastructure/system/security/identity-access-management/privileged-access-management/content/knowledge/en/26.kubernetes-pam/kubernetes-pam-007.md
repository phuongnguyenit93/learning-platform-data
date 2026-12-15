# Break-glass cluster access

A Kubernetes cluster may keep running applications while the operations team can no longer log in to administer it. Causes may include an IdP outage, the PAM gateway failing to issue sessions, an altered ClusterRoleBinding, or network-path failure to the API server.

In those situations, merely having a high-privilege kubeconfig on hand is not enough. The on-call engineer must also retrieve the credential, reach the right endpoint, verify the server, authenticate, hold permissions to fix the issue, and preserve evidence of what was done.

Break-glass cluster access is an emergency access capability prepared to restore cluster control when normal administrative paths fail or are no longer trustworthy. In Privileged Access Management (PAM), this capability requires activation conditions, accountable persons, safeguarded access media, task-appropriate permissions, and a verifiable closure workflow.

This lesson uses a platform-neutral model. Certain details specific to kubeadm-managed clusters are marked clearly; do not treat them as default configurations across every Kubernetes service.

## 1. Learning objectives

After this lesson, you can:

- Distinguish loss of access paths from control-plane failures or application failures.
- Design emergency paths sufficiently independent of the SSO, PAM, vault, and network being backed up.
- Choose recovery identities and permission scopes matching the exact incident type.
- Understand revocation limits of credentials, bindings, and special groups.
- Execute a controlled emergency session from activation through permission closure.
- Rehearse entering the cluster, fixing the fault, and restoring custody state.

## 2. Distinguishing incident types

Do not start every incident by hunting for a stronger credential. First identify which layer has the problem.

| Failing layer | Example | Can another credential help? |
| --- | --- | --- |
| Connectivity | Cannot reach private API server endpoint | Useful only if an authorized alternate network path exists |
| TLS trust | Server certificate unverified or wrong endpoint | Must fix trust data properly; not just switch users |
| Authentication | SSO cannot issue tokens or tokens are rejected | A pre-configured fallback authentication mechanism may help |
| Authorization | Valid principal lacks recovery permissions | Effective permission path in the right scope is needed |
| Admission | Changes rejected by policies or webhooks | Recovery workflow for the exact blocking control is needed |
| Control plane | API server or state store cannot serve requests | Infrastructure recovery or platform support may be needed |
| Application | One workload fails while API remains healthy | Usually needs appropriate operational permissions, not necessarily break-glass |

One fault often manifests across multiple components. For example, an authenticating gateway outage can stop requests from reaching the API server even though the API server is healthy.

Error codes are clues, not complete conclusions. A `Forbidden` response may need deeper analysis of authorization or admission. Timeouts may stem from network, endpoints, or backend services.

### 2.1. Limits of break-glass

An emergency credential does not bring a down API server back up. Nor does it automatically restore lost application data.

If the workflow requires accessing control-plane hosts, backups, or cloud infrastructure, those are separate privileges that must be explicitly designed and granted. Do not infer access to those systems merely from having Kubernetes administration duties.

## 3. Defining activation conditions

Activation conditions must tie to a concrete recovery task:

> The normal administrative login path is unavailable or suspected untrustworthy; emergency changes within assigned scope are needed to restore cluster control.

An activation decision should capture:

- Affected cluster and environment.
- Which access path failed or lost trust.
- Recovery objective.
- Authorizer, executor, and observer per policy.
- Change scope and time to re-evaluate.
- Recording channel if the primary ticketing or approval system is down.

Break-glass is not a fallback when an engineer forgot to request permissions, a pipeline hits a `Forbidden` error, or a team wants to deploy faster.

If the IdP is suspected compromised, emails or approvals through that very IdP may not be trustworthy enough. Pre-prepared alternate verification channels are needed rather than arbitrarily picking a chat account as authorization proof.

### 3.1. Do not use emergency permissions to expand the task

A session permitted to fix authorization paths does not implicitly allow reading every application's Secrets or performing other pending changes.

When objectives change, re-evaluate scope and record reasons. Maintaining this boundary keeps operators focused on recovery and helps post-reviews distinguish necessary actions from out-of-task activity.

## 4. Mapping the access-path dependency chain

A normal administrative path might look like:

```text
Administrator
     |
     v
SSO / IdP
     |
     v
PAM and approval
     |
     v
Proxy or management access network
     |
     v
API server: authentication → authorization → admission
     |
     v
Resources needing recovery
```

Emergency paths must be evaluated against components expected to fail. They do not need to be independent of everything, yet must be independent enough for every published scenario.

### 4.1. Common dependency loops

| Intended design | Dependency loop to catch |
| --- | --- |
| Fallback credentials stored in vault | Vault logs in only via the failing SSO |
| Using bastion instead of primary gateway | Bastion still needs the same IdP or lost network path |
| Issuing short-lived certs in emergencies | Signing service needs permissions on the very locked-out cluster |
| Recovering via GitOps | Controller or repository depends on the failing system |
| Reading runbook in wiki | Wiki requires the non-working SSO |
| Receiving MFA codes on one device | Only one person holds the device and is unreachable |
| Sending emergency-account usage alerts | Alerts go only to the down tenant or messaging system |

Example of a design failing the objective:

```text
Need to fix RBAC
  → need to fetch emergency credential
    → need to access vault
      → need vault Pod running inside cluster
        → need to fix cluster access config
```

The issue lies in recoverability, not whether the vault is secure enough in routine operations.

### 4.2. Endpoint and trust independence

If the emergency path goes directly to the API server instead of through a proxy, prepare:

- Exact endpoint and permitted network path.
- Server certificate verification mechanism.
- Corresponding firewall or access rules.
- Direct authentication capability supported by the API server.
- Required management devices and tools.

Do not leave emergency endpoints broadly exposed without controls just to reduce dependencies. Availability and source-access limits must be designed together.

Do not add flags skipping TLS verification to runbooks as a fix-all for connection errors. Doing so can cause on-call engineers to send credentials to an unverified endpoint.

## 5. Choosing recovery identities

### 5.1. Fallback identities still going through RBAC

A principal can authenticate independently of the primary SSO path yet receive permissions via ordinary bindings.

An advantage of this design is scoping permissions and removing grant paths cleanly. However, if the recovery binding or role itself was deleted, the principal may authenticate successfully yet still fail to fix the fault.

Test the exact scenario. "Able to log in when IdP is down" differs from "able to recover when all relevant admin bindings were altered."

### 5.2. Special groups are not equivalent to ordinary bindings

Kubernetes warns that `system:masters` bypasses RBAC checks; removing a RoleBinding or ClusterRoleBinding does not revoke privileges of members of this group. Therefore, do not treat this as an ordinary admin group whose access can end simply by deleting a grant. [Kubernetes RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

If this capability is used for last-resort recovery, understand the credential's sensitivity and the plan for handling compromise. Anyone accessing that credential can bypass grant paths normally governed by PAM.

Bypassing authorization does not mean all other layers are skipped. Connectivity, authentication, admission, and control-plane health still must be evaluated.

### 5.3. kubeadm-specific example

kubeadm documentation distinguishes `admin.conf`, which uses the `kubeadm:cluster-admins` group bound to administrative privileges, from `super-admin.conf`, which uses the `system:masters` group for special recovery capability. These files must be protected and never shared as routine operational configs. [kubeadm cluster creation documentation](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm/).

This is an example for one specific bootstrap method. Clusters created by other versions, tools, or services may differ in structure. Inspect actual principals and mechanisms rather than inferring permissions solely from filenames.

Do not distribute bootstrap admin files across the whole team as a backup plan. Creating multiple copies multiplies places requiring protection and obscures who can use the credential.

### 5.4. Provider-managed clusters

A managed Kubernetes service may offer access management, mapping recovery, or dedicated support via the cloud control plane.

Identify which Kubernetes permissions the organization controls and which belong to the provider. Do not assume you can log into control-plane hosts or fetch kubeadm files on a managed service.

Cloud permissions capable of altering cluster access paths are also privileged. They require dedicated identities, credential custody, activation conditions, and audits; do not let them become an out-of-band bypass around PAM.

## 6. Recovery credentials and lifecycle

### 6.1. Pre-staged credentials

A pre-staged fallback credential reduces dependence on issuance systems during incidents, yet creates standing access capability before it is needed.

Manage:

- Expiration and usability status.
- Custodians and authorized recipients.
- Copy count.
- Storage location, decryption media, and access logs.
- Update plans when changing CA, endpoints, or authentication mechanisms.
- Plans when credentials or custody media are suspected compromised.

Do not let credentials expire without alerts. At the same time, do not extend all credentials indefinitely just to reduce renewal work.

### 6.2. Credentials issued upon activation

A service issuing short-lived credentials can shorten credential lifetimes. However, that service must remain available under the failure model being backed up.

Analyze requester identity, signing or issuance permissions, approval sources, and key storage. If the issuing component depends on the very IAM or API path that is down, it may fail to deliver the intended recovery capability.

Do not hand CA private keys down to on-call engineers' laptops so they can mint arbitrary credentials. Identity-issuance capability can carry a larger blast radius than a pre-scoped recovery credential.

### 6.3. Client certificate revocation limits

Kubernetes documentation states that X.509 client certificate authentication does not support individual certificate revocation the way some systems expect; issued certificates remain valid until expiration in the described mechanism. Design lifecycles and responses around that property. [Kubernetes Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#x509-client-certificates).

Removing permissions of a principal passing through RBAC and making a credential unable to authenticate are two distinct things. For credentials using a special group bypassing RBAC, this limit must be factored in from design time.

Issuing a new certificate does not automatically invalidate an old one. If the trust domain must change to address a compromised credential, evaluate impact on legitimate clients and follow proper PKI recovery workflows; never rotate CAs casually.

### 6.4. Kubeconfig is not the permission itself

A kubeconfig can embed credential data, reference files, or invoke credential plugins.

A file labeled "offline emergency config" that still invokes a plugin needing SSO remains dependent on SSO. A file without raw tokens can also grant access if it references an existing private key.

Inventory the underlying mechanism and related dependencies. Do not print full kubeconfigs containing secrets into tickets just to prove readiness.

### 6.5. MFA and reality of the authentication path

A direct client authentication mechanism does not necessarily include an interactive MFA step per request.

If policy requires multi-factor or two-person controls, identify where they are enforced: retrieving the credential, unlocking a device, through an independent gateway, or via platform-supported mechanisms. Do not write that the API server enforces MFA just because the file sits inside an MFA-protected vault.

Checkout controls reduce credential-retrieval risk, yet evaluate the risk of credentials being copied and reused outside the gateway afterward.

## 7. Custody and handover

A custody approach can use an isolated vault, encrypted media, or suitable sealing mechanisms. The aim is balancing security with usability under expected incident conditions.

Questions to answer include:

- Who can open it and who is notified of the opening?
- When primary holders are unavailable, who can substitute?
- Do backups share location or device risks with primary systems?
- Is decryption material stored alongside the data in an uncontrolled way?
- How is inventory audited without exposing contents?
- After use, to what custody state is the credential returned?

### 7.1. Dual control must take effect at usage time

If two parties must coordinate, the mechanism must actually prevent one person from obtaining full access capability alone per design.

Two signatures added after an incident do not prove dual control when opening the credential. Two pieces of data in the same vault unlockable by one person also fail to achieve the desired separation.

Pre-define scenarios where the second person is unreachable. If a special emergency bypass exists, it needs explicit authority, scope, and post-review, never improvised under high pressure.

### 7.2. Tracing holders of shared credentials

If a last-resort approach uses a shared custodied principal, record who checked it out, who used it, timestamps, and the incident record.

Restrict concurrent usage if that obscures attribution of actions. During shift handovers, record session state and the incoming holder.

Audits showing only a shared username do not prove which individual acted. A trusted supplementary evidence chain from credential receipt to usage session is required.

## 8. Activation and verification runbook

A useful runbook must stay accessible when systems expected to fail are down. Do not keep the sole copy inside a wiki accessible only through the SSO being backed up.

### 8.1. Pre-staged contents

| Information group | Required contents |
| --- | --- |
| Target | Cluster identifier, environment, endpoint, and owner |
| Failure model | Which scenarios the design withstands and which dependencies remain |
| Identity | Recovery principal, authentication mechanism, and permission path |
| Credential | Custody location by inventory ID, expiration, and holders |
| Device | Admin workstation, tools, network config, and trust requirements |
| Approval | Authorized persons, primary channel, and alternate channel |
| Task | Permitted recovery operations and limits |
| Evidence | How handovers, sessions, changes, and outcomes are logged |
| Closure | Handling residual permissions, credentials, connections, and configs |
| Failure branch | Where to escalate if API is unreachable or permissions are insufficient |

Runbooks should not contain raw secrets just for convenience. They must point to the proper custody medium retrievable by authorized personnel under incident conditions.

### 8.2. Step 1: log the situation and assign people

Confirm objective, target, and reason for break-glass. Assign executor along with observer or approver roles proportional to impact.

If root cause is not yet fully known, record the current hypothesis and constrain actions. Avoid vague decisions like "log in with the strongest account and figure it out later."

### 8.3. Step 2: prepare device and retrieve credential

Use a sufficiently trusted device. If workstation or IdP compromise is suspected, do not automatically reuse that same environment to handle recovery credentials.

Check custody-medium integrity, credential expiration, and cluster details. If seals look tampered with or uninventoried copies appear, switch to the suspected-compromise branch.

Record handover using medium identifiers, never passwords, tokens, or private keys.

### 8.4. Step 3: verify the right target

Before impactful actions:

- Confirm kubeconfig and active context.
- Verify endpoint and server trust against pre-staged configuration.
- Confirm the identity recognized by the API via supported mechanisms.
- Confirm target cluster and resource scope.
- Check audit capability and record current state.
- Cross-check permissions needed for planned changes.

Client-side context names are not trusted cluster identifiers. A context named `production` can still point to the wrong endpoint if the file was altered.

### 8.5. Example verification in a learning environment

The commands below describe read-only verification only, not a workflow to grant or tear down privileges:

```bash
kubectl --kubeconfig=./emergency-lab.config --context=lab-recovery config current-context
kubectl --kubeconfig=./emergency-lab.config --context=lab-recovery auth can-i get clusterrolebindings.rbac.authorization.k8s.io
kubectl --kubeconfig=./emergency-lab.config --context=lab-recovery auth can-i patch clusterrolebindings.rbac.authorization.k8s.io
kubectl --kubeconfig=./emergency-lab.config --context=lab-recovery get clusterrolebinding lab-recovery-target -o yaml
```

The object `lab-recovery-target` must be a prepared test object; do not assume a binding with a similar name exists on a real cluster.

`can-i` tests authorization capability per request. An allow result does not prove admission will accept a specific edit or that every task step will succeed. [Permission check reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Do not print raw credentials to confirm identity. Reading user labels in kubeconfig also does not replace verifying the principal the API actually recognizes.

## 9. Performing recovery changes

### 9.1. Read state first, fix only what is needed

Collect relevant configuration and evidence within assigned scope. Compare against governed configurations trusted in the current situation.

A manifest received through an unverified channel does not become a safe recovery artifact just because someone calls it "the last working version."

For example, if an on-call group's binding was deleted, restoring that exact binding may suffice. There is no need to grant admin to every member or every ServiceAccount to bypass the error.

### 9.2. Distinguishing emergency changes from declarative sources

In GitOps-managed clusters, direct changes may be reverted. Conversely, a broken configuration in the repository can be repeatedly reapplied.

Runbooks must define coordination with controllers and config owners:

1. Identify whether the object is reconciled from an external source.
2. Record the emergency change and rationale.
3. Apply appropriate reconcile controls if needed and authorized.
4. Fix the desired source so the right state persists.
5. Restore automation and check for drift.

Do not turn off all cluster automation just because one object is being reconciled. Every pause needs scope and an end condition.

### 9.3. When admission blocks operations

Authorization is one step in request processing, while admission applies afterward. A credential with high authorization does not guarantee every change clears policies or webhooks. [Authorization model](https://kubernetes.io/docs/reference/access-authn-authz/authorization/).

If the fault lies in admission, follow a recovery branch designed for that exact layer. Identify which policy or webhook blocks, which action needs fixing, and which permissions are truly sufficient.

Do not by default delete all webhooks, relax all Pod security, or disable auditing to "clear the path." Those changes introduce additional risk and affect unrelated workloads.

### 9.4. When the API server is unavailable

If the fault lies in the control plane or state store, retrying the same request with another credential may not help.

For self-managed clusters, switch to infrastructure, host, or state-recovery runbooks with separate authority. For managed services, cloud control-plane actions or provider support may be required per design.

This lesson does not provide a generic command to directly edit control-plane data. Intervening in platform state needs dedicated workflows, because mistakes can corrupt consistency or cause data loss.

### 9.5. Confirming recovery via the normal path

After changes, test a fresh login through the normal operational path and run a representative permitted task.

An existing old session does not prove new logins work. Conversely, succeeding at login without necessary permissions has not met the objective.

If the platform has sync or config-propagation latency, record and test according to actual behavior. Do not keep expanding permissions just because you did not wait for the right check window.

## 10. Evidence and monitoring

The goal is linking the entire chain:

```text
Incident and authority
        |
        v
Credential recipient
        |
        v
Identity / session to API
        |
        v
Actual objects and changes
        |
        v
Recovery outcome
        |
        v
Revocation, handover, and post-review
```

### 10.1. What to record

| Group | Example evidence |
| --- | --- |
| Activation | Reason, cluster, scope, authorizer |
| Handover | Recipient, timestamp, medium identifier |
| Authentication | Principal, outcome, matching access source |
| Activity | Verb, resource kind, namespace, object name, outcome |
| Changes | Protected pre-change and post-change config references |
| Spawned privileges | Created bindings, principals, credentials, or trusts |
| Closure | Stop timestamp, removed permissions, handled credentials |
| Post-review | Unexpected actions, evidence gaps, items to fix |

Do not copy raw Secrets, tokens, or private keys into records. When change payloads contain sensitive data, store them under suitable access scopes and use references rather than broad distribution.

### 10.2. API audits have specific scope

The API audit does not by default record every command inside containers or every host action. Metadata level also differs from request or response body levels. Choose suitable policies and know which sensitive data may appear in logs. [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

If an emergency session involves host or cloud steps, evidence is needed at those layers as well. An audit event for creating a Pod does not reveal all subsequent activity inside that Pod.

### 10.3. Do not let administrators erase all evidence

Evaluate the emergency principal's permissions over collectors, audit configs, storage repositories, encryption keys, and target admin systems.

Off-cluster storage reduces dependency, yet is not truly independent if the same principal holds cloud permissions to delete it. Describe actual separation rather than merely drawing two separate boxes.

Monitor emergency credential usage, credential edits, new authentication media, and audit-weakening changes. Alerts must reach accountable persons even when primary channels are failing.

### 10.4. When auditing fails

Runbooks need pre-defined behavior: which operations must wait, which may proceed within authorized scope, and how temporary evidence is recorded.

An observer or protected supplemental log may be needed. However, supplemental records do not fully substitute for platform-native evidence.

When the audit path recovers, reconcile the missing interval and applied changes. Do not mark evidence complete with only one-sided unverified notes.

## 11. Closing an emergency session

Closure is not just closing a terminal. Both permissions and custody state must be restored.

### 11.1. Inventory all spawned capabilities

During the session, items created or modified may include:

- Roles, bindings, and privileged groups.
- ServiceAccounts or related credentials.
- Certificates or authentication trusts.
- Workloads using different identities.
- Continuing Jobs or controllers.
- Interactive connections and watch streams.
- Credential files, caches, or config copies on devices.
- Data copies extracted for investigation.

Revoking the initial principal does not automatically revoke all newly created capabilities.

### 11.2. Revoke along the exact permission path

If the principal receives permissions via RBAC, handle the grant at the proper management source and check remaining paths. Permissions from groups or other bindings may still persist.

If the credential can bypass RBAC, do not report revocation solely from deleting a ClusterRoleBinding. Execute the credential and trust-domain handling plan matching the design.

Explicitly document remaining technical limits, such as old credentials remaining valid for authentication until expiration. Limits must be managed and monitored rather than hidden behind a "closed" status.

### 11.3. Long-lived sessions and running tasks

A new denied request does not prove open connections or created jobs have terminated.

Handle interactive sessions, active watches, and running processes using platform-supported mechanisms. Assess impact before stopping tasks that may be actively recovering the system.

### 11.4. Rotation and handover

Revealed passwords or static tokens may need rotation per procedure. For client certificates, issuing a new one does not automatically invalidate the old one. Hardware authenticators also need not be replaced after every legitimate use; handle them upon loss, suspected compromise, or custodian change.

After handling:

1. Update custody records and inventory.
2. Restrict or clean local copies per policy.
3. Verify the emergency path remains usable via appropriate methods.
4. Return media to custodied state.
5. Confirm owners for remaining limits or follow-up items.

Do not close an incident with a sealed package holding an unusable expired credential.

### 11.5. Residual permissions and final configuration

Compare the final state against permitted changes. Look specifically for new principals, broad bindings, uninventoried keys, policy exemptions, or GitOps configs that could recreate access paths.

Restore temporarily altered auditing and automation states. Prove normal paths work and the emergency path has returned to standby status.

## 12. Two illustrative scenarios

### 12.1. IdP outage while API server stays healthy

A cluster uses SSO via an enterprise IdP. The IdP stops issuing new tokens; the on-call team cannot log in through PAM.

The prepared backup path has an independent authentication mechanism, intact recovery bindings, and reachable endpoint and network. Credentials are custodied outside the IdP dependency loop.

On-call actions:

1. Confirm this is an identity-path outage, not an API outage.
2. Activate and retrieve the credential per authority.
3. Access the right cluster, verify principal and permissions.
4. Perform approved emergency operational tasks or help restore access paths.
5. Verify fresh login via the normal path once the IdP recovers.
6. Close permissions, handle credentials, and reconcile audits.

Do not edit RBAC by default if RBAC has no issue. Nor create standing admin accounts for the whole team just while waiting for the IdP to return.

### 12.2. Admin binding erroneously altered

In a self-managed cluster, a configuration change strips the admin group of RBAC-editing permissions. Authentication succeeds, yet needed operations are denied.

A backup principal relying on the same deleted binding fails to solve this case. The plan must include pre-prepared recovery capability at the appropriate layer.

On-call actions:

1. Identify the binding or configuration source causing permission loss.
2. Use the authorized recovery path for RBAC-loss scenarios.
3. Restore the specific configuration from a trusted source.
4. Sync GitOps sources if applicable.
5. Verify administrators can log in anew and hold exact permissions.
6. Close the recovery path per properties of the credential used.
7. Investigate how the change could strip administrative paths.

The difference between the two scenarios lies in the failing layer and required recovery capability. A credential independent of the IdP is not necessarily independent of RBAC failures.

## 13. Rehearsing by failure model

A drill must state assumptions: which components are unavailable, which remain healthy, and which task must be completed.

### 13.1. Verification layers

| Layer | Outcome to prove |
| --- | --- |
| People | Authorized approvers and backup holders are reachable |
| Documentation | Runbooks remain accurate and accessible when primary systems fail |
| Media | Correct custodied copy opens without leaking credentials |
| Network and TLS | Reaches the right API endpoint, verifies server properly |
| Authentication | Backup principal accepted per designed mechanism |
| Authorization | Representative recovery action succeeds |
| Evidence | Alerts fire and audits link to the actor |
| Closure | Permissions, credentials, and custody state fully handled |

### 13.2. Scenario suite to consider

- IdP unavailable while control plane is healthy.
- Primary PAM or vault unreachable.
- Primary custodian unavailable or primary authenticator lost.
- Endpoint, CA, or credential expiration changed.
- Admin binding deleted in a test environment.
- Admission blocking required changes.
- API server unavailable to test escalation branches.
- Primary audit or alert channel down.
- GitOps reapplying broken configuration.
- Old credential tested after incident closure.

Each scenario may require a different test method. You do not have to break all of production to test resilience.

### 13.3. Measure both recovery ability and control quality

Measure time to retrieve media, reach the API, verify permissions, execute the test action, and close permissions.

Also record off-runbook actions, unintended secrets in logs, unexpected dependencies, and residual permissions. Fast access to the wrong cluster or inability to close permissions is not a successful drill.

Drill schedules must match risk and change rates. Retest after changes affecting IdP, PAM, endpoints, CA, versions, custodians, networks, or configuration management systems.

## 14. Mistakes to avoid

### 14.1. Giving one admin file to everyone

Multiple copies increase credential-leak risk and weaken accountability. Routine users need individual identities; recovery files are governed for dedicated purposes.

### 14.2. Granting JIT access when the granting component is broken

A JIT design must have a working starting point. If every credential issuance needs the very API or IdP currently down, no recovery path exists for that failure model.

### 14.3. Rehearsing only login

Being able to log in without being able to fix target permissions or configs is insufficient. Test a representative recovery action within authorized scope.

### 14.4. Dropping TLS, admission, or audits for simplicity

Those changes carry separate scope and risk. Handle only the actually failing layer via designed branches; do not treat emergencies as permission to turn off all controls.

### 14.5. Deleting a binding and concluding the credential is invalidated

Bindings, authentication mechanisms, and special groups behave differently. Prove which capabilities are lost and which remain.

### 14.6. Minting a new certificate and forgetting the old one

Understand the validity of old certificates and copies. Rotation succeeds only when post-change state is verified against actual mechanisms.

### 14.7. Stale custody records

Accurate runbooks paired with stale endpoints, expired credentials, or departed custodians still fail. Inventory and updates are continuous operations of recovery readiness.

## 15. Applied exercise

You manage two clusters: one self-managed cluster and one managed cluster. Both share the same IdP, the same PAM, and a vault running inside the self-managed cluster.

Design for two scenarios:

- The IdP fails to issue new tokens.
- An RBAC change causes the platform team to lose binding-editing permissions on the self-managed cluster.

For each scenario, answer:

1. Which components are assumed still operational?
2. Which dependency loops exist in the fallback path?
3. Which principal is used and through which mechanism does it receive permissions?
4. Is the credential pre-staged or issued at activation, and why?
5. Which revocation limits require management?
6. How does on-call retrieve media, verify the target, and apply changes?
7. Which evidence links the entire session?
8. How are permissions closed and custody media restored?
9. Which safe drill proves the design?

A good answer clearly distinguishes the managed cluster from the self-managed cluster and does not assume one kubeconfig file solves every failure layer.

## 16. Completion criteria

Break-glass cluster access meets its objective when an organization can demonstrate:

- Clear activation conditions, objectives, and authority.
- Access paths withstanding the failures they are designed to back up.
- Prepared endpoints, server trust, networking, and devices.
- Principals holding real permissions to perform recovery tasks.
- Credentials, issuing keys, and authenticators custodied according to lifecycle.
- Accurate understanding of limits of bindings, special groups, and credential revocation.
- Operations backed by evidence from activation to closure.
- Residual permissions, sessions, credentials, and changes checked after use.
- Runbooks and custody records kept current and rehearsed per risk.

Emergency cluster access is a governed recovery path. It must be strong enough to fix anticipated faults, independent enough not to fail alongside the primary path, and clear enough that users do not retain out-of-task privileges once the system is operating again.
