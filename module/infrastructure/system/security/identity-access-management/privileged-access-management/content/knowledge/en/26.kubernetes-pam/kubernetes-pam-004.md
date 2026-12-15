# Service account token

## 1. What is a service account token?

A service account token is a credential enabling a receiver to authenticate a subject under a Kubernetes ServiceAccount identity. Workloads use tokens to call the Kubernetes API or another service configured to trust those tokens.

A ServiceAccount is an identity object; a token is a piece of proof to use that identity. The two concepts are not identical. One ServiceAccount can be used by multiple Pods and have multiple tokens with different lifecycles or audiences.

Tokens are used as bearer credentials: any party holding a valid copy of the token can present it to authenticate. Therefore, do not put tokens into logs, tickets, repositories, or online decoding tools. Kubernetes documentation describes the username format `system:serviceaccount:<namespace>:<name>`. [Kubernetes: Authenticating](https://kubernetes.io/docs/reference/access-authn-authz/authentication/).

In PAM, tokens must be managed according to the capabilities the identity can perform. The token of a workload that only reads configuration differs significantly from the token of a controller managing resources cluster-wide. Same token mechanism, yet very different blast radius.

This lesson aims to design minimal workload identities, issue purpose-specific tokens, handle rotation and revocation, and produce evidence without leaking credentials.

## 2. Distinguishing identity, token, and permissions

| Component | Question to answer | Example |
|---|---|---|
| ServiceAccount | Which identity is the workload using? | orders-config-reader in namespace pam-lab |
| Token | By which mechanism is authentication proof issued? | Token projected into Pod via projected volume |
| Audience | Which receiver is the token created for? | Kubernetes API or Reports service |
| Role and binding | What is the identity allowed to do at the Kubernetes API? | Read one specified ConfigMap |
| External receiver policy | What permissions does the authenticated token map to? | Submit reports only for the Orders app |
| Pod and deployment identity | Who controls code that can use the token? | Release pipeline or someone allowed to edit workloads |
| Downstream credentials | Can the token be exchanged for another credential? | Credential accessing an external service |

An authenticatable token does not mean every action is allowed. Conversely, a short-lived token does not mean the identity's permissions are narrow.

A useful analysis model:

~~~text
Who controls the workload?
    -> Which ServiceAccount does the workload use?
    -> For which audience is the token issued?
    -> How does the receiver verify it?
    -> Which permissions does the identity map to?
    -> Can it create persisting permissions or credentials?
~~~

A ServiceAccount is also not a Linux account inside the container. Changing the process UID does not automatically change the ServiceAccount. Image pull credentials are a different kind of access information; do not treat every Pod-related Secret as a service account token.

## 3. Short-lived tokens vs. Secret-stored tokens

Kubernetes supports TokenRequest and projected service account tokens to provide time-bound credentials. Long-lived Secret token mechanisms may still exist in legacy systems or manually created configurations. Do not infer token type merely from a workload running in Kubernetes. [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

In PAM design, inventory by actual lifecycle:

| Question | Time-bound issued token | Long-lived static credential |
|---|---|---|
| Expires over time? | Must check actual granted lifetime | May lack an appropriate expiration |
| Who refreshes? | Kubelet, client, or issuing system per chosen mechanism | Needs a separate rotation workflow |
| Bound to a specific object? | Depends on issuance request and token type | Not bound to a Pod by default |
| How is leakage handled? | Block usage and reissue, handle bound objects if any | Revoke credential and reconcile copies |
| Usable outside issuance location? | Possible, if still valid and reaching the receiver | Possible, under the same access conditions |

This table is an evaluation framework. Verify actual configuration instead of labeling something "short-lived" by intuition.

A token issued via TokenRequest is not necessarily a Pod-bound token. When using issuance workflows outside projected volumes, know which object bindings, audiences, and actual lifetimes the request specifies.

Do not turn a short-lived token into a long-lived secret in practice by repeatedly copying it into Secrets, build files, or personal machines while bypassing source management.

## 4. Projected token lifecycle

In the projected token mechanism, kubelet obtains a token for the Pod and refreshes the file as needed; the application must reload the token after rotation. Disable automatic mounting on the ServiceAccount or Pod with `automountServiceAccountToken`; if both specify it, the Pod setting takes precedence. [Kubernetes: Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

From this mechanism, application design must solve two independent things:

1. The new credential appears at the managed path.
2. The client actually reads and uses the new credential.

If the application only reads the file at startup and keeps the token string in memory forever, the file being updated does not prove subsequent requests use the new token.

### Illustrative operational sequence

~~~mermaid
sequenceDiagram
    participant P as Pod and application
    participant K as Kubelet
    participant A as Kubernetes API
    participant D as Token-receiving service

    K->>A: Request token for Pod and audience
    A-->>K: Token with lifetime
    K-->>P: Update projected token file
    P->>D: Call service with current token
    D-->>P: Result after authentication and authorization
    K->>A: Request replacement token when needed
    A-->>K: New token
    K-->>P: Update file
    P->>P: Reload credential per client mechanism
~~~

The diagram depicts the normal flow, not a guarantee that every refresh succeeds. Failure observability and defined behavior are needed when the control plane or issuer is unavailable.

### Do not treat rotation as instant revocation of old tokens

An application switching to a new token does not automatically prove every copy of the old token lost validity. Check old lifetimes, object bindings, and how the receiver verifies tokens.

This is why you must test both operational continuity and time limits on using old copies.

## 5. Audience: the right token for the right receiver

Audience identifies the intended receiver. A token intended for one internal service should not be accepted at another service merely because they share the same issuer.

In an illustrative design:

~~~text
Token A:
    issuer = trusted cluster
    subject = ServiceAccount Orders
    audience = Reports

Token B:
    issuer = trusted cluster
    subject = ServiceAccount Orders
    audience = Kubernetes API
~~~

Both tokens have the same subject identity, yet different intended purposes.

The Reports side must check that the token is intended for Reports, then apply its own business permissions. Kubernetes RBAC does not automatically become Reports' authorization policy.

Audience is not an encryption measure. Tokens must still be protected in storage, transit, and processing. Do not use setting a "hard-to-guess" audience as a substitute for permission checks.

### Issuer, subject, and scope must be evaluated together

Checking only the ServiceAccount name is insufficient if multiple clusters or namespaces can use the same name. Receivers must be configured to trust the right source and map subjects to the right scope.

For example, `orders-reporter` in a test namespace should not automatically receive permission to write production reports just by sharing a name with another identity.

This is a receiver authorization design requirement, not an automatic property of a validly signed token.

## 6. Disabling automount when a workload needs no token

Not every application needs to call the Kubernetes API or use a ServiceAccount token for another service.

An illustrative ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-web
  namespace: pam-lab
automountServiceAccountToken: false
~~~

In the Pod or workload's Pod template, express intent explicitly:

~~~yaml
spec:
  serviceAccountName: orders-web
  automountServiceAccountToken: false
~~~

The Pod spec snippet is only an excerpt; when using a Deployment, it belongs in the corresponding Pod template.

Disabling automount reduces unnecessary credential delivery. It does not prove the container has no tokens at all or cannot call the API with another credential.

Check additionally:

- Are projected tokens manually declared?
- Are there Secrets or other files containing credentials?
- Does an injector or platform mechanism add credentials?
- Can someone editing the workload re-enable mounting?
- Is there a workload identity link to an external service?

Changing a manifest template also does not prove every running Pod has changed. Deployment plans need to confirm the actual configuration of workloads and related Pods.

## 7. Example of least privilege at the Kubernetes API

Suppose Orders only needs to read a single ConfigMap `orders-runtime-settings` in namespace `pam-lab`.

The following manifests are examples for a test environment where this namespace already exists:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-config-reader
  namespace: pam-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: pam-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-runtime-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-config-reader
  namespace: pam-lab
subjects:
  - kind: ServiceAccount
    name: orders-config-reader
    namespace: pam-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-config-reader
~~~

This Role describes a narrow grant. It does not create deny rules to negate other roles: Kubernetes RBAC is additive. [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

A workload needing the Kubernetes API can be configured to allow mounting the appropriate token on the Pod, with the client using the right credential and verifying API server TLS. Do not enable automount for every workload just to serve one workload needing the API.

### What the example has not proven

- The ServiceAccount has no other bindings granting broader permissions.
- A group of the ServiceAccount is not granted extra permissions.
- Anyone editing the workload cannot switch to a stronger ServiceAccount.
- The token is not leaked through debug tools or logs.
- A receiver outside the cluster does not map the identity to other permissions.

Reconcile these points before concluding effective permissions are strictly one operation.

Permission to read a ConfigMap must also be examined by configuration contents. Do not put secrets into a ConfigMap and then treat this permission as low-risk merely because the resource is not of kind Secret.

## 8. Example projected token for a dedicated service

Suppose a reporter only submits reports to Reports. The workload does not need to use the Kubernetes API. We use a different ServiceAccount from the reader in the previous section.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-reporter
  namespace: pam-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: orders-reporter-example
  namespace: pam-lab
spec:
  serviceAccountName: orders-reporter
  automountServiceAccountToken: false
  containers:
    - name: reporter
      image: registry.example.internal/pam-lab/orders-reporter:training
      env:
        - name: REPORTS_TOKEN_FILE
          value: /var/run/secrets/reports/report-token
      volumeMounts:
        - name: reports-token
          mountPath: /var/run/secrets/reports
          readOnly: true
  volumes:
    - name: reports-token
      projected:
        sources:
          - serviceAccountToken:
              path: report-token
              audience: https://reports.example.internal
              expirationSeconds: 600
~~~

The image and service address are illustrative values; replace them with approved and verified artifacts and configurations. The variable `REPORTS_TOKEN_FILE` is a convention of the example application, not an environment variable natively understood by Kubernetes.

Projected tokens support audience, path, and requested expiration; the minimum expiration for this field is 600 seconds. Mounting a projected volume using subPath does not receive updates from the volume source. [Kubernetes: Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/).

In the template, the application reads the token from a file rather than placing the token value in an environment variable. Only the container needing the token mounts that volume.

This template does not yet create Reports, TLS, trust policies, or report-submission permissions. Receivers must be configured separately. The audience inside a token also does not ensure permission to call the Kubernetes API.

A read-only mount prevents modifying the file through that mount permission; it does not prevent a process from reading and copying the token. Therefore, you must still evaluate who controls code and workload debug permissions.

## 9. How does a receiver verify a token?

### 9.1. Decoding is not verifying

Reading a JWT payload only reveals the presented claims. It does not prove signature, issuer, expiration, or subject permissions.

A receiver must use an appropriate verification library and configuration. Do not write a custom verifier by splitting strings and trusting the fields inside.

In the Reports design, decisions that must be made explicit are:

- Which issuer is trusted.
- Which keys and algorithms are accepted.
- Which audience represents Reports.
- Which identities may submit which report types.
- Which times and states make a request invalid.
- How verification-source errors are handled.

These values must come from trusted configuration, not from an unverified token to arbitrarily pick a source to trust.

### 9.2. Offline verification and object state

A receiver can verify JWTs using public keys. However, offline verification does not automatically know whether the object to which the token is bound still exists. When needing to ensure bindings remain valid per the control plane, Kubernetes documentation directs using TokenReview. [Kubernetes: Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/).

Accordingly, the design must explicitly choose an assurance level:

| Option | Trade-off to manage |
|---|---|
| Offline verification | Less control-plane dependency when handling requests, but lacks current bound-object state |
| TokenReview | Provides an API verification path, requiring management of caller identity, availability, and caching |
| Combined | Must define conditions for each path and not silently downgrade assurance on error |

Do not automatically fall back from a failed TokenReview to "check signature only and allow" if that violates the service's policy.

### 9.3. TokenReview must verify audience and result

Example request structure, not a file for storing real tokens:

~~~yaml
apiVersion: authentication.k8s.io/v1
kind: TokenReview
spec:
  audiences:
    - https://reports.example.internal
  token: "<token passed only through secret-handling path>"
~~~

A client setting audiences must confirm a compatible audience in the result and check authentication status. If audience is omitted from the request, the API uses the Kubernetes API server's default audience, not Reports by default. [Kubernetes: TokenReview API](https://kubernetes.io/docs/reference/kubernetes-api/definitions/token-review-v1-authentication/).

The identity used to call TokenReview is the verifier's own identity. Do not grant broad token-checking permissions to every application merely because they present tokens.

A conceptual flow for Reports:

~~~text
receive_report(request):
    token = extract_bearer_credential_without_logging(request)
    result = verify_token_with_trusted_source(
        token,
        reports_audience
    )

    if cannot_verify:
        handle_per_defined_error_policy
        do_not_treat_as_authenticated

    if not authenticated or audience_mismatch:
        reject

    principal = get_verified_identity(result)
    if principal not allowed to submit this report type:
        reject

    validate_report_content_and_scope()
    log_event_without_token()
    execute_business_logic()
~~~

The pseudocode separates authentication from business permissions. It is not yet a complete implementation covering TLS, caching, size limits, retries, or error handling.

## 10. Permissions that can create token-access paths

Not only those with Read Secret permissions deserve attention. Examine who can control workloads and credential issuance processes.

Kubernetes points out that Pod-creation permissions can open paths to using ServiceAccounts in the namespace; `create` on `serviceaccounts/token` permits requesting tokens for existing ServiceAccounts. These capabilities must be controlled together with appropriate RBAC and admission. [Kubernetes: RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

Thus, a PAM analysis should examine:

| Capability | Design question |
|---|---|
| Edit code or image | Can the editor make the workload exfiltrate the token? |
| Select serviceAccountName | Can a stronger ServiceAccount be used beyond need? |
| Create token requests | For which identities and audiences can tokens be requested? |
| Debug or execute in container | Who can read application files and memory? |
| Edit RBAC | Who can expand permissions of the running identity? |
| Edit receiver policy | Who can map a low-privilege token to strong business permissions? |
| Edit log configuration | Could it cause tokens or headers to be written out? |
| Administer node or runtime | Is there a path to reach workload credentials? |

These are questions to evaluate permission combinations; not a claim that any principal with a single arbitrary operation can execute the entire chain.

### Strong ServiceAccounts need a real usage boundary

If a ServiceAccount holds high privileges, do not let anyone creating workloads in the same scope freely select it.

The boundary may require combining:

- Namespace separation by trust level.
- Admission controlling permitted identities.
- Controlling image sources and Pod template changes.
- Managing debug permissions.
- Task and deployment-source approvals.
- Monitoring runtime identity changes.

A narrow ServiceAccount configuration while the deployment workflow permits switching to a stronger identity fails to preserve the least-privilege commitment.

## 11. Revocation: four distinct problems

When a token is leaked or a workload is no longer trusted, separate four tasks:

1. Block the principal from performing sensitive actions.
2. Make the leaked credential no longer accepted by receivers.
3. Prevent the affected source from obtaining new credentials.
4. Handle changes or other credentials created during the affected window.

A single action rarely resolves all four.

### 11.1. Changing RBAC is changing permissions, not automatically canceling tokens

If a RoleBinding is removed, verify the corresponding permissions are lost at the Kubernetes API. The token may still authenticate the identity, and receivers outside Kubernetes may use different policies.

Therefore, do not report "the token has been revoked" just because an administrative operation was denied after an RBAC edit.

Also reconcile other grants for the same identity. Under an additive permission model, removing one binding does not necessarily remove permissions granted via another binding.

### 11.2. Object-bound tokens

Tokens bound to a Pod have a lifecycle relationship with the bound object and UID. The API server checks these bindings; deleting the object should not be described as instant revocation at every receiver. Offline JWT verification still carries the limits noted earlier. [Kubernetes: Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/).

Remediation plans must record deletion request timestamps, object state, and observed authentication at targets. Do not substitute a blanket claim like "deleting the Pod stops everything everywhere immediately."

If a controller creates replacement Pods, ensure the source of new creation has been handled. Otherwise, a still-compromised code source can keep running in the new Pod and receive new credentials.

### 11.3. Static credentials and copies

For tokens stored in Secrets, identify the exact credential and the receiver's checking mechanism before choosing a revocation measure.

Do not treat deleting a copied file on a personal machine as revoking the source credential. Nor delete ServiceAccounts or Secrets wholesale without assessing workload dependencies.

If a token entered a repository or artifact, handling distribution locations is part of the work; credential validity must be addressed simultaneously.

### 11.4. Downstream issued credentials

A service account token can be presented to a broker or service to obtain another credential. Two lifecycles then exist:

~~~text
Kubernetes token
    -> Verified at broker
    -> Target system credential
    -> Session or task in target system
~~~

Invalidating the source token does not prove credentials or sessions in the target system have expired. Reconcile renewal mechanisms, issued credentials, and residual permissions.

## 12. Rotation and operational continuity

Rotation must both limit use of old credentials and ensure legitimate workloads can use new credentials.

A verification plan should cover:

- The client reads the correct projected volume path.
- The client has a credential-reload mechanism that is understood and tested.
- Tokens are not copied to a fixed path while ignoring updates.
- Authentication errors are distinguished from network errors and permission errors.
- Retries are bounded, avoiding continuous error loops.
- Tokens are not logged for debugging when rotation fails.
- Receivers handle trust keys and configuration changes as designed.

### Illustrative scenario

Reporter runs stably right after startup, yet stops submitting after a while. The Pod did not restart, and the token file was updated.

The application might be holding the old credential in memory. Or the error might lie in the issuer, system clock, audience, or receiver policy.

Use evidence to distinguish, such as:

- File update timestamps without reading out the token value.
- Client credential-reload results.
- Reason codes safely returned by the receiver.
- Token issuance events and workload status.
- Clock alignment between both systems.

Do not fix it by creating a non-expiring token and putting it into an environment variable just to make the error temporarily vanish.

## 13. Testing permissions and testing tokens

### 13.1. Checking authorization without printing tokens

In an authorized test cluster, someone with impersonation permission can check:

~~~shell
kubectl --context pam-lab -n pam-lab auth can-i get configmaps/orders-runtime-settings --as=system:serviceaccount:pam-lab:orders-config-reader

kubectl --context pam-lab -n pam-lab auth can-i get secrets --as=system:serviceaccount:pam-lab:orders-config-reader
~~~

Using `--as` requires appropriate impersonation permission. `auth can-i` tests authorization; it does not prove a specific token remains valid. [Kubernetes: kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Two distinct test questions:

- Is this identity allowed to perform the action?
- Is the credential under test properly authenticated with the required audience and state?

Do not use the answer to the first question as a full replacement for the second.

If permissions are granted via groups, ensure tests represent the accurate identity context. A result under a different context is not sufficient evidence for the real workload.

### 13.2. Verification matrix for reader and reporter

| Test case | Expected result |
|---|---|
| Reader reads the right ConfigMap | Allowed when credential is valid |
| Reader reads another ConfigMap | Denied if no supplementary grant source exists |
| Reader reads Secret | Denied per design |
| Reader edits RBAC | Denied |
| Reporter submits report within scope | Allowed after authentication and business authorization |
| Token with wrong audience at Reports | Denied |
| Token from issuer outside trust set | Denied |
| Expired token | Denied per verification mechanism |
| Tampered JWT payload | Denied |
| Rotation occurs while application runs | New requests use new credential without leaking tokens |
| Automount disabled for workload needing no credential | No unintended automatic mount |
| Pod replaced during revocation plan | No untrusted source continues receiving unintended privileges |
| Kubernetes permissions removed | Removed operation no longer allowed; not confused with auth revocation |
| Receiver verifies offline | Revocation detection delay measured and recorded |
| Credential exchanged via broker | Target lifecycle reconciled separately |

A timeout or connection error is not proof that permissions were blocked. Observe authentication, authorization, and service status responses in context.

## 14. Auditing and evidence without containing tokens

Kubernetes auditing has different collection levels; the Metadata level does not record request or response bodies. Choose an appropriate level for token-handling APIs rather than enabling body logging broadly. [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

Design rationale: TokenReview requests carry an input token and token-issuance responses can carry credentials. Evidence must not become a secret-distribution channel.

### Desired evidence chain

~~~text
Workload owner
  -> Approved deployment revision
  -> Actual Pod and ServiceAccount
  -> Token configuration and issuance source
  -> Receiver, audience, and permission decision
  -> Usage outcome
  -> Rotation, revocation, and reconciliation
~~~

An illustrative operational record template:

~~~yaml
workload_identity_record:
  application: orders
  environment: training
  cluster_reference: cluster-pam-lab
  namespace: pam-lab
  service_account: orders-reporter
  accountable_owner: team-orders

  purpose: submit-orders-reports
  kubernetes_api_access_required: false
  automount_expected: false

  credential_delivery:
    mechanism: projected-service-account-token
    audience: https://reports.example.internal
    mount_path: /var/run/secrets/reports/report-token
    application_reload_required: true

  receiver:
    trust_policy_reference: REPORTS-TRUST-EX-014
    authorization_policy_reference: REPORTS-AUTHZ-EX-014
    bound_state_validation: "<actual chosen mechanism>"
    cache_policy_reference: "<cache policy if any>"

  lifecycle:
    issuance_control_reference: "<token issuance control point>"
    revocation_plan_reference: REVOKE-EX-014
    downstream_credentials: "<list or none>"

  evidence:
    deployment_reference: DEPLOY-EX-014
    verification_reference: VERIFY-EX-014
    raw_token_storage: forbidden
~~~

This is a governance record, not a Kubernetes resource. It must reflect actual configuration and verification.

Useful reconciliation details can include cluster, namespace, ServiceAccount, Pod UID, workload revision, timestamp, operation, and result code. Use only verified identifiers that actually exist in the environment's audit sources.

If multiple Pods share a ServiceAccount, seeing only the username is insufficient to pinpoint a specific Pod or issuer. Additional linking evidence is needed, and explicitly note when data is insufficient.

## 15. Real-world scenario: reporter leaks credential through logs

### Context

Orders' reporter sends requests to Reports. Upon error, a debug mode prints all headers to logs. The team discovers a bearer credential in the output.

An insufficient reaction is disabling debug and concluding the matter resolved. The credential may already have been collected, copied, or used during the preceding window.

### Scope analysis

The team must determine:

1. Which Pod, ServiceAccount, and code revision logged the token.
2. Which audiences and receivers are involved.
3. Who or which systems can read the logs.
4. Through which mechanisms the token remains valid.
5. Whether any untrusted source can mint new tokens or create new Pods.
6. Whether Reports issued another credential or session after authentication.
7. Whether any operations outside reporting needs occurred during the affected period.

### Illustrative handling plan

The team stops the faulty version from continuing to emit credentials and protects log sources. They handle permissions at Reports, credential issuance sources, and bound objects according to an evaluated plan.

If a broker is used, the team also checks issued target credentials. They fix the debug code, confirm sensitive headers are no longer printed, and re-test rotation.

Deleting logs containing credentials must follow the organization's evidence-preservation and data-handling procedures. Do not delete all evidence simply to make the incident look closed.

### Incident closure conditions

- No untrusted code source continues receiving or emitting credentials.
- Affected credentials are handled according to each receiver's mechanisms.
- No unplanned residual permissions or sessions remain.
- Data impact is investigated based on available evidence.
- The fixed version still submits valid reports and uses new tokens after rotation.
- The record explicitly states the verified scope and what cannot be concluded.

## 16. Common mistakes

### Using one administrative ServiceAccount for all workloads

Hard to limit blast radius and hard to revoke a single application independently. Identities must match appropriate accountability boundaries.

### Treating a token inside a Pod as unusable elsewhere

A copied bearer credential must be treated as a leaked credential, subject to its validity and actual receiver reachability.

### Putting token values into images or manifests

Credentials then travel with artifacts, change history, and deployment systems. Design runtime issuance instead.

### Checking only the signature

Receivers also need audience, trust source, lifecycle, and business permissions aligned with purpose.

### Setting a short TTL and ignoring strong permissions

Within a short window, major changes or other credentials can still be created if the identity permits them.

### Disabling automount only on the ServiceAccount

Inspect actual Pod configurations, extra mounts, and permissions of those allowed to edit workloads.

### Trusting kubelet rotation instead of client behavior

The application must use the new file, not keep holding the old version in memory.

### Removing a RoleBinding and reporting system-wide token cancellation

Kubernetes permissions, token authentication, and permissions at other receivers are separate targets requiring separate handling.

### Copying tokens into logs for error analysis

Error codes, timestamps, and appropriate identifiers can be collected without placing intact credentials into observability systems.

### Using workload tokens as human accounts

This weakens accountability and personnel lifecycle management. Administrators need individual identities with appropriate privileged mechanisms.

## 17. Practice lab

Design two workloads in the `pam-lab` test namespace:

- Reader only reads the `orders-runtime-settings` ConfigMap.
- Reporter only submits reports to a test service, needing no Kubernetes API access.

Requirements:

1. Each workload has its own ServiceAccount and owner.
2. Do not use cluster-admin instead of task permissions.
3. Tokens are mounted only when needed and only into the container needing them.
4. Reporter has an audience verified by the receiver.
5. The client uses tokens after rotation.
6. A plan exists for handling tokens written to logs.
7. Permission and lifecycle evidence exists without storing real tokens.

Deliverables to produce:

- ServiceAccount, RBAC, and relevant Pod spec manifests.
- A description of who can select the ServiceAccount or edit workload code.
- Reports' trust and authorization policies.
- A test matrix for allow, deny, and post-revocation cases.
- Credential-free rotation test results.
- Downstream credential diagram if a broker exists.
- Hypothetical incident record and closure conditions.

Do not print or place tokens into learning reports. Operations modifying workloads, deleting objects, or changing permissions are performed only in authorized environments and scopes.

A passing solution proves legitimate tasks continue working, out-of-scope access is restricted, and revocation conclusions match each receiver.

## 18. Self-check questions

**Why do short-lived tokens still fall within PAM scope?**

Because impact depends on the identity's permissions, credential usability, and changes that can be created while still valid.

**Is a narrow ServiceAccount sufficient if users can switch the workload to a stronger identity?**

Not sufficient. Permission to choose runtime identities is also part of the privilege path.

**Why does Reports need its own policy even when Kubernetes verifies the token?**

Identity authentication does not answer which report types and business scope that identity is allowed to submit.

**Why test rotation with a real application?**

To confirm the client loads and uses the new credential as designed, rather than merely observing the file changed.

**What does an `auth can-i` returning `yes` prove?**

It supports evaluating authorization in the tested context. It does not by itself prove a specific token, audience, or object binding is valid.

**Is revoking the source token enough if it was exchanged for another credential?**

No. Target credentials, sessions, and re-issuance paths must be reconciled.

**Does a connection error after revocation prove access was blocked?**

No. Data showing the authentication or authorization mechanism actually denies per design is required.

**What evidence is better than storing real tokens?**

Verified identities, deployment revisions, permission configurations, timestamps, and check results sufficiently linked for reconciliation.
