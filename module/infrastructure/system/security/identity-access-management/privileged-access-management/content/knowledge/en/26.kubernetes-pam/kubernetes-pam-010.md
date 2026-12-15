# Rotate cluster credential

## 1. What kind of change is cluster credential rotation?

Rotating cluster credentials is the process of replacing credentials or cryptographic material associated with a Kubernetes cluster, migrating consumers to the new version, and handling the validity of the old version according to defined objectives.

"Cluster credential" is not a single password. It can be:

- Workload access tokens.
- Client certificates for administrators or system components.
- Server certificates for an endpoint.
- Service account token signing keys.
- CAs and trust bundles.
- Credentials inside kubeconfigs of automation tools.
- Credentials to registries, clouds, or dependent services.

You cannot pick the same command for all the types above. They have different issuers, consumers, verification points, and revocation capabilities.

In PAM, rotation must reduce the risk of exposed or overly long-lived credentials while preserving legitimate administrative and operational capabilities. A newly created file alone is insufficient to conclude rotation is complete.

This lesson focuses on classifying, planning, executing in stages, and verifying. Illustrative runbooks must be mapped onto the cluster's actual version, distribution, topology, and management mechanisms.

## 2. Distinguishing renewal, key rotation, revocation, and trust rotation

| Concept | What changes | What is not automatically proven |
|---|---|---|
| Certificate renewal | Issues a new certificate via renewal workflow | Old private key was replaced or old certificate lost validity |
| Key rotation | Replaces active cryptographic key | Every consumer switched or every verifier stopped trusting the old key |
| Token refresh | Obtains a new token | Previous token copies immediately became invalid |
| Credential revocation | Makes credential no longer accepted per verification mechanism | Already-performed operations were reverted |
| Trust rotation | Changes public keys, CAs, or configs trusted by verifiers | All issuers, clients, and endpoints switched simultaneously |
| Permission change | Changes operations the identity may perform | Credential can no longer authenticate at any receiver |

For example, generating a new client certificate for the same user does not automatically invalidate a certificate copied earlier.

Conversely, removing a user's permissions may block certain operations without stopping the credential from authenticating. If the same identity maps to permissions in another system, that system also needs separate handling.

Before each job, write a concrete objective:

> Replace the client key and certificate of deployment job A, confirm the job uses the new version, handle usability of the old version per current authentication mechanisms, and verify no active copies remain outside inventory.

This objective is more verifiable than saying "rotate kubeconfig."

## 3. Inventorying by issuance, usage, and verification relationships

A credential needs at least three relationships mapped:

1. Who or which system issues and manages it?
2. Which components use it?
3. Which parties verify or trust it?

Kubernetes has many TLS relationships: API server serving clients, kubelet authenticating to API server, API server connecting to etcd, and control-plane components using dedicated credentials. Do not treat all PKI as one shared certificate pair. [Kubernetes: PKI certificates and requirements](https://kubernetes.io/docs/setup/best-practices/certificates/).

### Illustrative inventory table

| Credential | Consumers | Verifiers | Blast radius to inspect |
|---|---|---|---|
| Admin client certificate | Human tools or automation | API server | Subject permissions and recognized groups |
| Kubelet client certificate | Kubelet | API server | Node relationship with control plane |
| API server serving certificate | API server | Clients and API callers | Endpoint verification and TLS handshake ability |
| API server to etcd credential | API server | etcd | Reading and writing cluster state |
| ServiceAccount token | Workloads or clients | API server or trusting services | Kubernetes permissions and permissions at other receivers |
| Token signing key | Token issuer | Signature verifiers | Scope of all related tokens and relying parties |
| CA or trust bundle | TLS verifiers | Components themselves using trust | Many dependent certificates and connection paths |
| Registry credential | Image-pulling components | Registry | Deployment and artifact-pull capabilities |

This table is an analytical framework. A distribution or managed cluster may delegate part of these responsibilities to the provider.

### Data that should be in the inventory

- Cluster identifier and environment.
- Credential kind and subject.
- Business owner along with technical team.
- Issuer or signer.
- Consumers, distribution locations, and copies.
- Verifiers, trust stores, and update mechanisms.
- Actual expiration, not just requested expiration.
- Version ID, fingerprint, or suitable public identifier.
- Rotation, revocation, and verification procedures.
- Downstream credentials or dependency relationships.
- Recovery mechanism if administrative paths are lost.

Do not place private keys, tokens, or passwords into the inventory. Store only references to controlled secret stores and necessary metadata.

## 4. Distinguishing self-managed and managed clusters

### Self-managed clusters

Platform teams can directly manage PKI, component configurations, and reload or restart workflows. Runbooks must match how the cluster was built.

A cluster using kubeadm does not mean every credential is managed by kubeadm. External CAs, custom automation, or add-on components may exist.

### Managed clusters

Part of the control plane, CA, or rotation mechanism may belong to the provider. Users must identify supported administrative operations rather than editing PKI files per self-managed cluster guides.

Plans must still inventory organization-owned items:

- Human and automation kubeconfigs.
- Workload identities.
- Remaining static tokens.
- Registry or external service credentials.
- Trust configured in webhooks, monitoring systems, and brokers.
- Break-glass paths and cloud permissions managing the cluster.

### Responsibility contract

For each credential, record who is responsible for creating, distributing, activating, retiring the old one, and verifying.

Do not let two sides assume the other revoked old credentials. A provider task reporting success may not cover all organization clients or off-cluster receivers.

## 5. Scheduled rotation differs from handling compromised credentials

### Scheduled rotation

The goal is replacing before expiration, lowering credential age, and exercising lifecycle operations.

A controlled transition window may let consumers adopt the new version before ceasing acceptance of the old version.

### Rotation upon suspected compromise

The goal also includes blocking untrusted parties. A transition window continuing to trust the old credential can leave the compromised access path open.

Evaluate:

- Which credential leaked: token, client private key, or signing key?
- Can the compromised source issue new credentials?
- Does the affected party still control workloads or signers?
- Can permissions be reduced or target access blocked during transition?
- What disruption level is acceptable to stop the incident?
- Were downstream credentials or target sessions already issued?

Do not mechanically apply a "trust both old and new keys" runbook to a compromised signing key. Decisions to retain a transition window must reflect the risk of continued credential forgery.

### Rotation does not replace impact investigation

New credentials do not revert data already read or modified. Reconcile permissions, resources, identities, and artifacts created during the affected window.

If the workload source remains compromised, it can acquire new credentials after rotation. Address source trustworthiness before treating secret replacement as sufficient remediation.

## 6. Designing transition sequences and stop conditions

A common model for scheduled changes:

~~~mermaid
flowchart LR
    A[Inventory and approval] --> B[Prepare new version]
    B --> C[Prepare verifiers if needed]
    C --> D[Migrate consumers in cohorts]
    D --> E[Verify in practice]
    E --> F[Retire or untrust old version]
    F --> G[Test denial and close record]
~~~

Not every credential type supports two concurrent versions. For each phase, explicitly state technical feasibility.

### Pre-start conditions

- Right cluster, scope, and credential type identified.
- Inventory covers critical dependencies.
- Task-scoped permissions and duration in place.
- Health and access baseline confirmed.
- Method exists to obtain new credentials without leaking secrets.
- Verified recovery path exists.
- Knowledge of which components reload and which need restarts.
- Stop criteria defined if the system degrades.
- Plan does not rely on an about-to-expire credential to finish all remaining steps.

### Checkpoints after each cohort

After changing a component, verify new connections work and mandatory capabilities remain intact before proceeding.

A multi-control-plane-node cluster does not guarantee zero downtime by itself. Remaining node health, load balancers, client connections, and quorum of dependent systems also matter.

Do not swap every credential simultaneously just to shorten step count if that destroys fault isolation and recoverability.

## 7. ServiceAccount tokens: replacing tokens differs from replacing signing keys

### 7.1. Workload token rotation

Projected tokens are issued with expiration and refreshed by kubelet; applications must use the new token file. This differs from static tokens stored in Secrets and does not replace ServiceAccount permission management. [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

A workload runbook should specify:

1. Identity and audience used.
2. How credentials reach the container.
3. How the application reloads tokens.
4. By which mechanism receivers verify.
5. Paths preventing new tokens when the workload loses trust.
6. Downstream credentials obtainable from the source token.

Do not copy tokens into tickets to compare before and after. Use metadata or secret-sanitized test results.

### 7.2. Rotating service account token signing keys

Rotating signing keys replaces the signature source for many tokens, not just one Pod's credential.

Kubernetes separates the signing key from verification keys; verification config can accept multiple keys. Thus, an appropriate transition phase can be designed, yet verifiers outside the API server must also be considered. [Kubernetes: Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

An illustrative scheduled plan:

- Prepare the new signing key in an authorized key management system.
- Ensure relevant verifiers can verify new tokens.
- Switch issuers per tested plan.
- Confirm new tokens are genuinely issued with the new key.
- Identify the final time tokens were issued with the old key.
- Monitor consumers and old token lifetimes.
- Stop accepting the old key at all verifiers in scope.
- Verify old-generation tokens are rejected per criteria.

Do not assume updating one API server switched every signer in a multi-instance control plane.

### 7.3. Computing transition windows from facts

In scheduled cases, if all old tokens have finite lifetimes and verifiers check expiration properly, a planning bound can be used:

~~~text
Point to consider untrusting old key
    >= last issuance timestamp using old key
       + actual maximum lifetime of old tokens
       + evaluated clock/propagation margin
~~~

This is not a sufficient formula for every system. Caches, static tokens, unmigrated issuers, and unupdated relying parties must also be checked.

If the old key is compromised, untrusted parties can mint more tokens while the key stays accepted. Never use the last legitimate issuance timestamp to infer all forged credentials expired.

### 7.4. Offline verifiers and downstream credentials

Services caching public keys may not update simultaneously with the control plane. Check refresh policies, handling of new keys, and ceasing acceptance of old keys.

If tokens exchange for credentials in other systems, track target credential lifecycles. Removing the source key does not automatically terminate all sessions already granted at targets.

## 8. Client certificates and kubeconfigs

A kubeconfig is an access configuration that may contain credentials or references to credential-fetching mechanisms. Renaming contexts or swapping endpoints does not rotate credentials.

When handling a kubeconfig, determine:

- Does it use client certificates, tokens, or another credential-fetching mechanism?
- Are private keys or certificates embedded?
- Are copies on personal machines, runners, or secret stores?
- Who has permissions to read and modify the file?
- Which file and profile are clients using?
- Does the old version still authenticate and receive permissions?

### Renewal does not mean the old certificate is revoked

Kubernetes authentication documentation states client certificate mechanisms do not support revoking individual certificates as a dedicated revocation operation. Thus, issuing a new certificate does not cancel an old certificate still accepted by the trust source. [Kubernetes: Authenticating](https://kubernetes.io/docs/reference/access-authn-authz/authentication/).

Runbooks must separate:

- Confirming the new certificate works.
- Confirming the subject's permissions are accurate.
- Handling the old certificate per actual mechanisms.
- Handling private key copies and kubeconfig files.
- Handling related downstream connections or sessions.

If the old certificate leaked, you may need permission or access-point controls, identity-model changes, or a broader-scope trust change. Solutions must examine the subject's effective permissions; do not assume removing one binding suffices for every administrative identity.

### Accountability and least privilege

Do not issue one shared admin kubeconfig to multiple people just to make rotation easier. When everyone shares one identity, logs struggle to tie actions to individuals.

Human identities should follow individual lifecycles and appropriate time-bound privileged flows. Automation needs dedicated identities with task permissions, owners, and feasible rotation mechanisms.

## 9. Certificate renewal in kubeadm clusters

For clusters actually managed by kubeadm, the following read-only command helps inventory expirations:

~~~shell
kubeadm certs check-expiration
~~~

Run only in authorized environments and hosts; this is not a complete check of all cluster credentials.

kubeadm provides renewal operations for certificates it manages. Runbooks must account for multiple control-plane nodes needing updates and components potentially needing restarts to pick up new certificates. kubeadm does not automatically provide a full rotation or CA replacement workflow from renewal alone. [Kubernetes: Certificate Management with kubeadm](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-certs/).

### What must the runbook verify?

Before renewal:

- Identify the exact certificate and consumers.
- Identify the responsible CA and signer.
- Check subject, usage purpose, and endpoint names to serve.
- Know whether the tool generates a new private key or reuses the key.
- Identify which files change and which configs reference them.
- Have a recovery copy protected proportionally to sensitivity.

After renewal:

- New certificate has right attributes and expiration.
- New private key matches the certificate if key replacement was the goal.
- Components actually loaded the new version.
- Endpoints or clients are using the right certificate.
- Distributed kubeconfigs for consumers were updated as needed.
- Critical connections still authenticate properly.

Do not use one successful command as proof of all these steps.

### Inspecting certificates without reading private keys

In a kubeadm cluster with this exact path, public certificate metadata can be read:

~~~shell
openssl x509 -in /etc/kubernetes/pki/apiserver.crt -noout -dates -issuer -subject -fingerprint -sha256
~~~

The path only illustrates the corresponding configuration. Output shows metadata of the file on disk, not proof that the API server is serving that exact file.

If endpoints sit behind a load balancer, inspect each backend or equivalent evidence sources. One connection might hit an updated instance while another still serves the old version.

Do not disable TLS verification as a step to confirm success.

## 10. Kubelet: client certificates and serving certificates differ

Kubelet client certificates are used when kubelet calls the API server. Kubernetes provides mechanisms to generate keys and request replacement certificates when rotation is configured and issuance flows work properly. [Kubernetes: Configure Certificate Rotation for the Kubelet](https://kubernetes.io/docs/tasks/tls/certificate-rotation/).

Serving certificates protecting kubelet endpoints are a separate relationship. Bootstrap and approval flows for serving certificates should not be assumed automatically identical to client certificates; docs note appropriate approval mechanisms are needed for serving CSRs. [Kubernetes: TLS Bootstrapping](https://kubernetes.io/docs/reference/access-authn-authz/kubelet-tls-bootstrapping/).

### Check the flow, not just the flags

A config flag enabling rotation does not prove rotation occurred.

Observe:

1. Are new certificate requests generated for the right subject?
2. Do requests carry the right signer, purpose, and attributes?
3. Is approval valid and independent per policy?
4. Was the certificate issued?
5. Did kubelet pick it up and use it?
6. Do new connections to targets succeed?
7. Are any nodes stuck waiting or using soon-to-expire credentials?

You can view CSRs in an authorized environment:

~~~shell
kubectl --context pam-lab get csr
~~~

This command only aids observation. Do not blindly bulk-approve Pending CSRs just to make alerts vanish.

### Approving CSRs is also privileged

A party able to issue or approve certificates can influence trusted identities.

Workflows must verify request source, identity, purpose, and scope. Do not rely solely on self-declared CSR names or node names from an untrusted party as sole proof.

If a node or bootstrap source was compromised, issuing new certificates to that same source can preserve unwanted access paths.

## 11. Rotating CAs and trust bundles

Replacing a CA replaces a trust root that can affect many certificates, clients, and endpoints. Its scope is larger than renewing a leaf certificate.

Kubernetes manual CA rotation docs use a phased transition model and state HA assumptions; single-API-server clusters can experience downtime during restarts. Config points also do not uniformly accept CA bundles identically. [Kubernetes: Manual Rotation of CA Certificates](https://kubernetes.io/docs/tasks/tls/manual-rotation-of-ca-certificates/).

### Scheduled transition model

For components supporting suitable mechanisms, a conceptual plan can include:

1. Prepare the new CA and protected signing source.
2. Prepare verifiers to trust new certificates while preserving needed connectivity during transition.
3. Issue new certificates to consumers.
4. Switch endpoints and clients in dependency order.
5. Verify new connections and control-plane functions.
6. Handle consumers still using old trust or certificates.
7. Remove old trust when conditions are met.
8. Verify old paths are no longer accepted within target scope.

Do not copy a CA bundle into every file named `ca.crt` without knowing whether that file is for verifying or signing and whether the component supports bundles.

CA private keys also do not need distribution to every verifier. Trust verifiers typically need appropriate public data; creating extra copies of signing keys expands the surface requiring protection.

### Draw the dependency graph before changing

~~~text
CA or trust source
  -> Endpoint certificate
  -> Trust store of clients calling endpoint

CA or trust source
  -> Client certificate
  -> Trust store of server receiving client

Token signing source
  -> Token
  -> Verification keys and receiver caches
~~~

These three relationships can coexist without substituting for each other.

For instance, replacing the API server serving certificate may require clients to trust the matching CA. It does not rotate workload token signing keys. Conversely, rotating token signing keys does not fix TLS errors to the API server endpoint.

### Commonly missed scopes

- Administrative tools outside the cluster.
- Deployment runners and pipelines.
- Organization-installed controllers or operators.
- Admission webhooks and extension APIs.
- Monitoring, backup, and recovery systems.
- In-cluster configs and clients loading trust once at startup.
- Bootstrap or discovery data.
- etcd and proxies with separate trust domains.

Identify each item from actual architecture rather than treating a default checklist as complete.

## 12. Registry, cloud, and external service credentials

Rotating cluster credentials sometimes starts from a Secret used for a registry or external service API. Then separate:

- Source credential at the provider.
- Distributed copy inside the cluster.
- How applications or components load the credential.
- Downstream sessions or credentials.

Updating only the cluster Secret does not prove the old credential was revoked at the source service. Rotating only at the source service without migrating consumers can break legitimate workloads.

### Illustrative runbook for external credentials

1. Identify workloads, owners, and required permissions.
2. Create a new version via provider-supported mechanisms.
3. Distribute through an authorized secret store or workflow.
4. Migrate a canary group of consumers.
5. Verify business operations and denial boundaries.
6. Migrate remaining consumers.
7. Cease accepting the old version at the source.
8. Reconcile errors, copies, and target credentials.

If the provider does not support two concurrent credentials, design the switchover window and recovery plan around that constraint.

Rotation is also an opportunity to review permissions. Do not keep broad administrative roles by default if the task only needs pulling images or reading one dataset.

## 13. Rotation job records and separation of duties

A job may require strong privileges, yet not everyone involved needs to hold all privileges.

Responsibilities can be separated:

| Responsibility | Required capability |
|---|---|
| Service owner | Confirms need, scope, and business criteria |
| Approver | Approves change together with impact level |
| Executor | Performs authorized tasks within duration |
| Signer or vault manager | Issues and protects cryptographic material per task |
| Verifier | Reconciles versions, outcomes, and permission limits |
| Incident responder | Coordinates on stop signals or suspected compromise |

Small teams may combine some roles, yet conflicts and independent checkpoints must be recognized.

### Illustrative record

~~~yaml
credential_rotation_job:
  job_reference: ROTATE-EX-028
  cluster_reference: cluster-orders-training
  environment: training
  accountable_owner: platform-team
  objective: replace-deployment-client-credential

  credential:
    kind: client-certificate-and-private-key
    principal_reference: orders-deployer
    issuer_reference: "<verified issuer>"
    previous_public_fingerprint: "<public fingerprint>"
    replacement_public_fingerprint: "<new public fingerprint>"
    private_material_reference: "<secret store reference>"

  scope:
    consumers:
      - runner-orders-training
    verifiers:
      - api-endpoint-training
    downstream_credentials: none

  execution:
    request_reference: CHANGE-EX-028
    approval_reference: APPROVAL-EX-028
    operator_reference: "<individual identity>"
    privileged_activation_reference: "<task session>"
    planned_start: "<timestamp with timezone>"
    planned_end: "<timestamp with timezone>"

  verification:
    new_credential_test_reference: TEST-NEW-EX-028
    old_credential_handling_reference: TEST-OLD-EX-028
    permission_regression_reference: TEST-SCOPE-EX-028
    runtime_evidence_reference: EVID-EX-028

  recovery:
    procedure_reference: RECOVER-EX-028
    compromised_material_allowed_for_reuse: false
~~~

The template is a governance record, not a configuration applied to Kubernetes.

The old-credential handling field must describe real mechanisms. For client certificates lacking suitable individual revocation paths, do not fill in "revoked" just because a replacement certificate was created.

## 14. Post-rotation testing

### 14.1. Proving usage of the new version

Evidence must come from consumption points or verifiers, not solely from the credential-issuing system.

For example:

- Endpoint serves a certificate with the new fingerprint.
- Client uses the right identity and credential version.
- New token is accepted by verifiers with the right audience.
- Kubelet re-established connections using the replacement credential.
- Pipeline completes approved tasks.
- External services log no authentication errors from unmigrated consumers.

Do not let clients silently fall back to the old credential and report testing passed. Know which path was actually used.

### 14.2. Proving permission boundaries remain accurate

Rotation should not accidentally widen permissions or swap identities.

Testing must include:

| Group | Example expectation |
|---|---|
| Legitimate tasks | New identity reads or updates permitted resources |
| Cross-application | Cannot act on another team's resources |
| Cross-environment | Does not receive production permissions from test credentials |
| IAM/RBAC administration | Cannot self-grant extra permissions beyond task |
| Untrusted sources | Does not continue receiving new credentials |
| Wrong receiver | Does not accept tokens meant for another audience |
| Invalid metadata | Certificates or tokens with wrong attributes handled per mechanism |

A valid new credential carrying a stronger permission group than initially intended is an authorization incident, not a good rotation result.

### 14.3. Proving handling of the old version

For a credential meant to lose validity, test via authorized mechanisms without spreading secrets.

Conclusions should be specific enough:

> The old credential is no longer accepted at the tested verifier set after the cutover mark; verifiers outside scope remain unverified.

Or:

> The old certificate remains valid for authentication under the current CA until expiration; API permissions were handled per plan, and remaining limitations are documented.

Do not use timeouts, broken endpoints, or network errors as proof of revocation. Distinguish authentication failure, permission denial, and service unavailability.

### 14.4. Checking actual control capability

Clusters may keep running old Pods while losing part of the control plane. Therefore, do not check only whether applications return HTTP responses.

Plans may need safe-scope checks:

- Clients read allowed resources.
- Controllers continue reconciling.
- Schedulers and nodes update status as designed.
- Test workloads are created and run normally.
- Monitoring receives required telemetry.
- Subsequent credential issuance still functions.

Test steps must fit environment permissions and blast radius.

## 15. Recovery, rollback, and break-glass

### 15.1. Preparing before losing access

A backup is useful only if protected, at the right revision, and usable when normal administrative paths fail.

Determine:

- Who is allowed to open recovery copies.
- Which copy holds active private keys or valid credentials.
- Which configurations must match the credential.
- Whether restoring one node stays compatible with other nodes.
- Which out-of-band paths or provider support remain usable.
- Which conditions allow break-glass activation.
- Which temporary permissions and items require revocation and reconciliation post-recovery.

Do not distribute CA private keys broadly just for "easy recovery."

### 15.2. Rollback is not always returning to the old credential

In scheduled rotation, reverting to the previous configuration may be an evaluated option.

In a credential-compromise incident, reusing the old key can reopen the very access path you want blocked. Recovery may have to roll forward with another new credential or forward trust updates, rather than restoring untrusted material.

Decisions must reflect fault type, compromise scope, and response objectives.

### 15.3. Stop criteria

Example signals requiring halting migration of the next cohort:

- Unable to prove which credential components are using.
- A control-plane cohort fails to recover health.
- Rising TLS or authentication errors without identified root cause.
- Critical consumers lack new trust.
- Prepared recovery path is no longer intact.
- Signs of tampering in the issuer or secret store.
- New credentials carry out-of-scope permissions.

Halting migration does not mean abandoning the job. Keep state understandable, investigate, and follow defined recovery plans.

## 16. Auditing and protecting cryptographic material

Evidence must show who changed what, on which cluster, why, when, and with what outcome.

Desired chain:

~~~text
Inventory
  -> Request and approval
  -> Issue or create new version
  -> Controlled distribution
  -> Consumer loads and uses
  -> Verifier checks
  -> Old version handling
  -> Terminate task permissions and close record
~~~

### Suitable data

- Job ID and change ID.
- Individual identity along with privileged session.
- Identifiers of credential, signer, and consumers.
- Public fingerprint or version.
- Expiration and activation timestamps.
- Migrated and unmigrated components.
- Outcomes of permitted tasks and denial cases.
- Exceptions with owners and remediation deadlines.
- Break-glass usage records if any.

### Data excluded from ordinary evidence

- Private keys.
- Intact tokens.
- Kubeconfigs with embedded credentials.
- Passwords or external service access keys.
- Secret dumps.
- Authentication headers in traces.

Design suitable audit collection levels so tracking token issuance does not leak tokens in bodies. Kubernetes distinguishes `Metadata`, `Request`, and `RequestResponse` levels; do not enable broad body logging for all secret-bearing APIs. [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

Backups containing credentials must have matching access permissions and lifecycles. Finishing a job does not mean keeping every old private key indefinitely in a shared folder.

## 17. Real-world scenario: pipeline changed credential yet old machine still accesses

### Context

The Orders team replaces the client certificate of its deployment pipeline. The new runner uses the new certificate and finishes a test deployment.

An old machine still holds a kubeconfig containing the previous certificate. When trying a permitted read operation, the machine still accesses the API.

### What does this tell us?

It does not prove renewal failed. It proves the goal "the old certificate can no longer be used" was not met by issuing a new certificate.

Analyze separately:

- Is the new certificate actually used by the runner?
- Is the old certificate still unexpired and trusted?
- Do both certificates map to the same identity and groups?
- Is there a way to handle permissions at the target within that subject's scope?
- Must the credential model change to meet lifecycle requirements?
- Does the old machine hold other credentials?

### Better handling approach

The team revises job criteria, separating rotating active credentials from ending validity of old versions. They inventory copies, handle permissions, and address trust sources under an evaluated plan.

If the goal requires temporary privileges, the team evaluates a time-bound access workflow with proper termination mechanisms instead of repeatedly issuing long-lived certificates for the same shared account.

The team also checks credentials or permissions that may have been created by earlier administrative sessions.

### Evidence needed before closing

- Runner uses the new credential with accurate scope.
- Clear conclusion regarding validity and permissions of the old certificate.
- Copies and uninventoried grant sources handled or recorded as exceptions.
- No broader permissions spawned.
- Owners assigned for items unrevocable under current mechanisms.
- Privileged permissions used to execute the job terminated.

## 18. Common mistakes

### Running renewal and reporting the whole cluster was rotated

One certificate type does not represent tokens, signing keys, CAs, and off-cluster credentials.

### Forgetting off-cluster consumers

Runners, backups, dashboards, and admin workstations may hold separate credentials or trust stores.

### Looking only at the new file on disk

Components may not have reloaded, or clients may be using a different configuration path.

### Keeping both old and new keys indefinitely

Transition windows need termination criteria. Otherwise, the goal of eliminating old versions may never be met.

### Removing old trust before consumers migrate

Can break administrative paths or dependent component functionality.

### Assuming all CA files work identically

Distinguish signing sources, verification data, and bundle-support limits of each component.

### Treating automated rotation as needing no monitoring

Issuance, approval, distribution, or credential-loading workflows can still fail.

### Bulk-approving CSRs

Can issue incorrect identities. Approving certificates is a privileged operation requiring request verification.

### Revoking at the source while skipping target sessions

Downstream issued credentials or sessions in other systems may remain active.

### Reusing compromised keys for quick recovery

Can restore untrusted access paths. An incident-appropriate recovery plan is needed.

### Adding admin permissions to bypass rotation errors

Failures may stem from trust, clocks, audience, or reload. Opening permissions does not fix the real cause.

## 19. Practice lab

Design a rotation job on a test cluster for three object types:

- Orders deployment pipeline credential.
- Reporting workload token.
- A serving certificate managed by the platform team in the lab environment.

No CA replacement or production impact is required to finish the lesson.

### Deliverables to produce

1. Inventory listing issuer, consumers, verifiers, and owners.
2. Separate objectives for each credential type.
3. Dependency diagram and copies.
4. Cutover plan, timeline, and task permissions.
5. Mechanism to observe active versions without storing secrets.
6. Test cases for permitted tasks, out-of-scope access, and old-credential handling.
7. Reload or restart approach per component.
8. Stop and recovery criteria.
9. Exception record if mechanisms do not support revocation as desired.
10. Evidence of terminating the executor's privileged permissions.

### Self-assessment table

| Question | Required outcome |
|---|---|
| Which credential type was replaced? | Exact description, not generalized as "all credentials" |
| Was the private key replaced? | Evidence matching the objective |
| Who is using the new version? | List of verified consumers |
| Who still uses the old version? | Inventory or evidence none remain in scope |
| Is the old credential rejected? | Conclusion per mechanism, not inferred from creating a new version |
| Were unneeded new permissions added? | Test cases show scope preserved |
| Can it recover on failure? | Plan verified in lab |
| Were secrets leaked in reports? | No intact tokens or private keys |

If a condition is unmet, document it explicitly rather than marking complete based on one successful command.

## 20. Self-check questions

**Why is "rotate kubeconfig" an insufficient description?**

Because a kubeconfig can contain or reference multiple credential types. You must know which mechanism is changing, which consumers use it, and how old versions are handled.

**Does issuing a new certificate automatically revoke the old certificate?**

No. Validity of the old one depends on trust sources and authentication mechanisms, not merely the existence of a replacement certificate.

**How do token rotation and signing-key rotation differ in scope?**

One replaces a credential being used; the other replaces a signing source that can affect many tokens and many verifiers.

**Why test new connections after switching?**

Prior connections or caches can mask that a component has not actually switched to the new credential or trust.

**Does HA guarantee zero-downtime jobs?**

No. Remaining instances, connection paths, dependency states, and operation ordering still must be checked.

**When should you not roll back to the old credential?**

When it is no longer trusted or reusing it would reopen an access path that needs blocking.

**Does a network error prove the old credential was revoked?**

No. You must identify the exact response from the authentication or authorization mechanism at the target.

**What is the most important condition to close the job?**

Objectives for new credentials, accurately scoped permissions, and old-version handling all have evidence within the defined scope, with any exceptions explicitly documented.
