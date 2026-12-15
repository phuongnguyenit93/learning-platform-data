# Audit Kubernetes privileged verb

## Lesson objectives

After this lesson, you can:

- Identify Kubernetes operations requiring auditing by verb, resource, subresource, and scope.
- Distinguish API request verbs from special permissions such as `bind`, `escalate`, and `impersonate`.
- Choose appropriate audit levels to obtain evidence without leaking Secrets or tokens.
- Link Kubernetes events to identities, PAM requests, JIT windows, and permission changes.
- Design alerts, tests, and reconciliation accounting for audit limitations.

## 1. What does auditing privileged verbs aim to answer?

In Kubernetes PAM, **auditing privileged verbs** means monitoring and storing evidence of API operations that can alter privileges, access sensitive assets, or heavily impact the system.

The goal is not merely finding suspicious commands. It must answer:

1. Who authenticated to the API server?
2. Under which identity was the request executed?
3. Which cluster, namespace, and resource did the action affect?
4. Did it belong to an approved request?
5. Did the API receive, reject, or accept the request?
6. How did final permissions or state change?
7. Do any access paths spawned after the operation remain?

A record saying "someone ran kubectl" is insufficient. Users can send the exact same request via other clients, automation, or admin UIs.

### 1.1. No single verb list covers every risk

A verb has meaning only together with resource and context:

- `get` on public configuration differs from `get` on a Secret.
- `create` on a monitoring object differs from `create` on `serviceaccounts/token`.
- `patch` on a routine label differs from `patch` on an authorization policy.
- `delete` on a test resource differs from deleting a production guardrail component.

Therefore, detection models should rely on a complete tuple:

~~~text
Identity + verb + API group + resource + subresource
+ cluster + namespace + object + outcome + grant context
~~~

### 1.2. Auditing does not replace authorization or admission

Auditing supports detection, investigation, and compliance auditing. It does not block requests by itself.

Authorization decides permission to perform the request. Admission and other checks evaluate content or subsequent conditions. Determine which layer blocks actions and which only records and alerts. [Kubernetes documentation on authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/).

## 2. Distinguishing three categories of actions

### 2.1. Resource request verbs

Common verbs include `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`, and `deletecollection`. They express how the API is accessed, not directly business risk levels.

A single `kubectl` command can generate multiple requests. Conversely, two differently named commands can affect the same resource type.

Do not build rules based solely on the command name a user types.

### 2.2. Subresources alter permission semantics

A Pod and its subresources are not the same control target:

| Target | Semantics to examine |
|---|---|
| pods | Pod object |
| pods/log | Log access |
| pods/exec | Initiating command execution via corresponding API |
| pods/attach | Connecting to running process/container |
| pods/portforward | Opening a forwarding path to workload |
| pods/ephemeralcontainers | Modifying debugging containers per supported API |

Check actual requests and client versions. Do not assume every interactive operation always appears under the same verb or connection pattern.

### 2.3. Special permissions in authorization

`bind`, `escalate`, and `impersonate` are permissions with special roles in access control. They do not necessarily appear as standalone audit events whose `verb` field equals those exact names.

For example:

- Creating a RoleBinding typically appears as `create` on `rolebindings`.
- Changing Role rules may appear under `update` or `patch`.
- Using impersonation requires inspecting identity details inside the event of the actual action.

RBAC has dedicated conditions when creating/modifying roles and bindings; `bind` or `escalate` checks may participate during that processing. [Privilege escalation controls in RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#privilege-escalation-prevention-and-bootstrapping).

A rule searching only for `verb == bind` can miss major privilege-granting changes.

## 3. Building an inventory of operations to monitor

A starter inventory for PAM can include:

| Group | API signals of interest | Impact to evaluate |
|---|---|---|
| RBAC changes | create/update/patch/delete on roles, bindings | Escalating permissions, changing recipients, or removing guardrails |
| Secret access | get/list/watch on secrets | Reaching credentials or sensitive data |
| Token issuance | create on serviceaccounts/token | Creating ability to authenticate as a ServiceAccount |
| Interactive sessions | pods/exec, attach, portforward | Reaching runtime or internal services |
| Workload edits | Creating/editing Pods or workload controllers | Changing running code, identity, volumes, or config |
| Certificate issuance | CSRs, approvals, and signing results | Creating new authentication paths |
| Control edits | Webhooks, policies, or protection configs | Weakening checks for subsequent operations |
| Broad-impact operations | deletecollection or multi-namespace actions | Disruption or state loss |
| Sensitive proxy access | nodes/proxy and related paths | Accessing kubelet capabilities outside normal flows |

This is an analytical inventory, not a claim that every request in the table is an incident. Legitimate controllers can perform these actions too.

Kubernetes highlights risks such as workload creation, token requests, `bind`/`escalate`, and node proxies in its RBAC guidance. In particular, `get` on `nodes/proxy` should not be viewed simply as read-only permission. [RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

### 3.1. Adding cluster-specific scope

Every cluster needs to add:

- Custom resources and controllers with strong permissions.
- Special namespaces.
- Resources holding credentials or secret references.
- Workloads linked to cloud identities.
- GitOps, CI/CD, and privilege-granting tools.
- Non-default authorization or admission mechanisms.

Update the inventory when installing extensions or changing operating models. A static list of built-in resources alone may become insufficient.

## 4. Understanding the audit request lifecycle

A request can emit events at stages such as `RequestReceived`, `ResponseStarted`, `ResponseComplete`, or `Panic`. Certain stages apply only to specific request types.

Audit levels include `None`, `Metadata`, `Request`, and `RequestResponse`; higher levels can record bodies as well. Policies evaluate rules in order and pick the first match. [Kubernetes Auditing documentation](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

### 4.1. Do not count every stage as a new action

The same `auditID` can appear multiple times across stages. Pipelines should preserve stage information while correlating them into one request.

An internal data model can separate:

- Raw input events.
- Aggregated request record per cluster and `auditID`.
- Risk classification results.
- Related alert or investigation records.

Do not blindly deduplicate all stages sharing an `auditID`; later stages may add outcomes absent in earlier ones.

### 4.2. Received is not success

`RequestReceived` only proves the request reached the audit point. It does not prove authorization allowed it or the resource changed.

`ResponseStarted` on a long-lived connection also does not prove all internal activity completed.

### 4.3. API outcome is not business outcome

An accepted request may create work for a controller to handle later. A delete request may still wait on finalizers. A workload change may fail to roll out successfully.

Evidence must distinguish:

1. Request occurred.
2. API response occurred.
3. Object changed.
4. System reached or failed to reach desired state.

### 4.4. Do not attribute every error code to one cause

A `403` code may relate to authorization or other checks. Inspect the response source, available trusted fields and annotations, and actual configuration.

Failed requests still hold detection value: repeated attempts to read Secrets or create bindings outside permitted windows may warrant investigation.

## 5. Key evidence fields

The audit schema has fields such as `auditID`, `stage`, `verb`, `user`, `impersonatedUser`, `objectRef`, `requestURI`, and `responseStatus`. `userAgent` is client-supplied; `sourceIPs` must be interpreted together with trusted proxy paths. [audit.k8s.io/v1 Schema](https://kubernetes.io/docs/reference/config-api/apiserver-audit.v1/).

| Field or detail | What it is used for | Caution point |
|---|---|---|
| Cluster ID | Distinguish event sources | Do not rely solely on personal machine context names |
| auditID and stage | Stitch request lifecycle | Not synonymous with human user session |
| user | Authenticated identity | Service accounts do not automatically reveal human requesters |
| impersonatedUser | Impersonated identity if any | Preserve both original caller and effective identity |
| verb | API operation kind | Insufficient alone to judge risk |
| objectRef | Resource, namespace, name, subresource when present | May lack fields depending on request type or stage |
| requestURI | Request path and parameters | May contain sensitive data in query parameters |
| responseStatus | Response at corresponding stage | Not proof all downstream effects finished |
| Timestamp | Place inside approval window | Must account for clocks and ingest lag |
| requestObject | Submitted body when policy records it | Not necessarily the final post-processing state |
| Grant source | Link PAM and JIT requests | Usually pulled from external systems |

### 5.1. Illustrative record

The following example illustrates only part of the structure, not a real log:

~~~json
{
  "apiVersion": "audit.k8s.io/v1",
  "kind": "Event",
  "level": "Metadata",
  "auditID": "d5628ad1-2e91-4a4b-a4fb-1c2f4d233e19",
  "stage": "ResponseComplete",
  "requestURI": "/apis/rbac.authorization.k8s.io/v1/namespaces/payments-prod/rolebindings",
  "verb": "create",
  "user": {
    "username": "example-operator",
    "groups": ["example-payments-operators"]
  },
  "objectRef": {
    "apiGroup": "rbac.authorization.k8s.io",
    "resource": "rolebindings",
    "namespace": "payments-prod",
    "name": "example-maintenance-binding"
  },
  "responseStatus": {
    "code": 201
  }
}
~~~

The record shows a RoleBinding creation request received a `201` response. It does not yet show `roleRef` and `subjects` because the example only records `Metadata`.

To conclude who received what permissions, additional change-content evidence or reliably correlated object state is needed. Reading the current object after multiple subsequent changes may not accurately reconstruct contents at event time.

### 5.2. Distinguishing observed evidence from inference

With full managed manifests, object revisions, and change history, new permissions can be reconciled against approved requests.

If only metadata is available, record "binding change detected, content verification needed," rather than claiming `cluster-admin` was granted without seeing `roleRef`.

## 6. Auditing bind and escalate properly

### 6.1. Tracking changes to RBAC objects

Operations to inspect include:

- Creating Roles or ClusterRoles.
- Adding or modifying rules.
- Creating bindings.
- Changing binding subjects.
- Changing permission sources aggregated into roles.
- Deleting or replacing objects to alter final permissions.

Analyze both namespaced and cluster-scoped scopes. A small subject change can grant huge permissions without modifying role contents.

### 6.2. Separating special privilege grants from usage

Two distinct questions:

1. Who was just granted `bind` or `escalate`?
2. Afterward, which roles or bindings did that person use that capability to change?

The first question requires understanding granted rules. The second requires auditing actual actions and outcomes.

Do not expect a one-to-one pair of events. Internal authorization checks do not automatically emit a separate audit request.

### 6.3. Role names do not measure consequences

A role named `viewer` can be edited to hold strong permissions. A custom role can be aggregated into another role.

Detection systems need rule revisions or trusted snapshots. Do not alert only when `roleRef.name` equals `cluster-admin` while missing roles with equivalent privileges or indirect paths.

### 6.4. Patch contents must be parsed by patch type

A patch may contain only change operations rather than the full object. Do not parse every `requestObject` as a complete manifest.

When computing permission diffs, use pre-state, appropriate patch contents, and revision-linked post-state. If inputs are missing, mark the outcome unknown instead of guessing wrongly.

## 7. Auditing impersonation

Impersonation allows an authorized caller to ask the API to act under another identity. Kubernetes has dedicated permission checks for this. [User Impersonation documentation](https://kubernetes.io/docs/reference/access-authn-authz/user-impersonation/).

For PAM, preserve two layers:

- The initially authenticated person or system.
- The identity used to execute the action after impersonation.

### 7.1. Why preserve both?

A broker may legitimately act on a user's behalf. Keeping only the effective identity loses evidence of which broker initiated it. Keeping only the broker hides which individual's request triggered the operation.

Data in the PAM system must also be protected. Never treat a self-declared username string from a client as equivalent to an authenticated identity.

### 7.2. Alerting by permitted relationships

Example conditions to evaluate:

- A caller uses an identity outside the authorized set.
- The effective identity holds permissions more sensitive than request scope.
- Impersonation occurs outside expected windows or namespaces.
- A broker begins using a new uninventoried identity.

Do not alert on all impersonation at the same severity if the organization uses it legitimately at scale. However, exemptions need clear scope and testing.

## 8. Auditing Secrets, TokenRequest, and certificates

### 8.1. Reading Secrets can be a privileged action

Do not watch only writes. `get`, `list`, and `watch` requests can reach sensitive data depending on resources and permissions.

Needed context includes identity, namespace, Secret type per safely collectable metadata, timestamp, frequency, and deviation from routine tasks.

Never read or copy Secret values just to make alerts look more authoritative. Access evidence does not need to contain the accessed secret.

### 8.2. TokenRequest must be recorded without storing tokens

A request creating a token for a ServiceAccount can create a new authentication capability. Link the requester, target ServiceAccount, outcome, and grant conditions using safely collectable fields.

Do not log response bodies containing tokens into ordinary log stores. Never use the token itself as a correlation key between systems.

If a token was written to logs, treat it as a credential exposure and handle log access scope, copies, and token validity.

### 8.3. Approving a CSR does not mean a certificate was issued

In CSR flows, requesting, approving, signing, and retrieving certificates are distinct steps. Kubernetes docs describe approval via the `approval` subresource along with signer-scoped permissions. [Certificates and Certificate Signing Requests](https://kubernetes.io/docs/reference/access-authn-authz/certificate-signing-requests/).

Therefore, distinguish:

- Who created the request.
- Who approved and for which signer.
- Whether the request was actually signed.
- Identity and purpose of the issued certificate.
- What subsequent access that credential can create.

Do not search solely for the `approve` audit verb and assume the whole flow is covered.

## 9. Choosing audit policy by data risk

### 9.1. Metadata is a starting point, not a promise of no sensitive data

Metadata omits request/response bodies at the audit level, yet fields such as URIs, resource names, errors, or identity details can still be sensitive.

In particular, commands or parameters may sit in the query string of an interactive request. Operators must not pass secrets on the command line or URL expecting Metadata level to mask them automatically.

Standard audit policies pick levels and request sets; do not assume they automatically scrub arbitrary sensitive fields. If sanitized downstream, raw upstream data still requires protection.

### 9.2. Request helps understand contents but needs limits

For RBAC changes, request contents help identify subjects or rules. However, annotations and user-supplied fields can still contain non-public data.

Recording `Request` requires appropriate scope, access permissions, retention periods, and data-handling workflows.

### 9.3. Avoid RequestResponse by default for everything

Logging full response bodies can expose Secrets, tokens, or other data. It also raises bandwidth and storage costs.

Decisions to include bodies must stem from specific investigative questions, not a "more logs are always better" rule.

## 10. Illustrative policy

The following policy illustrates preferring metadata for paths potentially containing secrets and recording request bodies for selected RBAC changes:

~~~yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    resources:
      - group: ""
        resources:
          - secrets
          - serviceaccounts/token
          - pods/exec
          - pods/attach
          - pods/portforward
          - nodes/proxy

  - level: Request
    verbs:
      - create
      - update
      - patch
      - delete
      - deletecollection
    resources:
      - group: rbac.authorization.k8s.io
        resources:
          - roles
          - rolebindings
          - clusterroles
          - clusterrolebindings

  - level: Metadata
    resources:
      - group: certificates.k8s.io
        resources:
          - certificatesigningrequests
          - certificatesigningrequests/approval
          - certificatesigningrequests/status

  - level: Metadata
~~~

This is a learning policy, not a configuration recommended for verbatim deployment on every cluster. This lesson does not deploy this policy onto live systems.

### 10.1. What to understand in the example

- Rules are ordered; catch-all comes last.
- Resources and subresources must be targeted accurately.
- The RBAC rule raises the level only for listed verbs.
- The catch-all keeps metadata for the remainder, so volume must be evaluated.
- No rule here generates alerts or blocks actions by itself.
- No mechanism here scrubs sensitive data embedded in URIs.
- No stages are dropped in this example; pipelines must correlate multiple stages of the same request.

### 10.2. Policy is not the entire audit pipeline

Configure the recording source, receiver, storage permissions, event-loss monitoring, and operational workflows. For provider-managed clusters, enabling or exporting audits may differ from configuring the API server directly.

Do not confirm auditing works simply because a valid YAML exists. Verify real events travel end-to-end to the analysis destination.

## 11. Building a detection pipeline

A reference model:

~~~text
Kubernetes audit
      ↓
Protected collection and raw storage
      ↓
Normalize / correlate stages per request
      ↓
Enrich with identity, permissions, PAM requests, and resource state
      ↓
Risk classification
      ↓
Alerts → responder → outcome reconciliation
~~~

### 11.1. Normalizing without losing evidence

Normalized records should keep references to controlled source data. Do not replace the whole event with a tag like `privileged=true` and discard fields needed for investigation.

When a field is missing, record missing data explicitly. Do not assign namespaces or identities from unreliable guesses.

### 11.2. Separating attempt, accepted, and verified

A system can use internal states:

- `ATTEMPT_OBSERVED`: request seen.
- `RESPONSE_OBSERVED`: response exists and API outcome classified.
- `CHANGE_CONFIRMED`: change reconciled.
- `IMPACT_VERIFIED`: related consequences checked.
- `NEEDS_RECONCILIATION`: insufficient facts to conclude.

Names are illustrative. Value lies in not lumping everything into "success" or "failure."

### 11.3. Pseudocode for detecting authorization changes

~~~text
on_audit_event(event):
    request = correlate_by_cluster_and_audit_id(event)

    if targets_rbac_resource(request):
        if is_change_verb(request):
            finding = open_or_update_finding(request)

            finding.actor = authenticated_identity(request)
            finding.effective_identity = impersonated_or_original_identity(request)
            finding.scope = observed_resource_scope(request)
            finding.outcome = classify_observed_response(request)

            evidence = load_authorized_change_evidence(request)

            if evidence.is_sufficient:
                finding.permission_change = calculate_change(evidence)
            else:
                finding.permission_change = UNKNOWN

            approval = match_trusted_pam_approval(request, evidence)
            finding.approval_match = approval.result

            route_by_risk_and_uncertainty(finding)
~~~

This is pseudocode, not an executable query or script. Production systems must handle patches, missing stages, late-arriving events, and multiple edits to the same object.

## 12. Linking audits with PAM and JIT

An event occurring inside an approved time window does not prove it was approved. Cross-check identity, cluster, namespace, action, and scope.

| PAM data | Kubernetes data to reconcile |
|---|---|
| Granted person | `user` and effective identity with trusted correlation |
| Target cluster | Event source and cluster identifier |
| Namespace | Actual request scope |
| Role or action | Related rules, resources, and change contents |
| Execution window | Source timestamps, grant, and revocation times |
| Plan | Permitted objects, parameters, and changes |
| Closure | Evidence of new requests and final permissions |

### 12.1. Controllers acting on a user's behalf

If a controller creates a RoleBinding, Kubernetes audits may record the controller's identity. Link back to which request caused the controller to make the change.

Correlation identifiers must be protected against spoofing or arbitrary edits. An annotation anyone can write does not automatically become approval proof.

### 12.2. Tracking spawned permissions during the window

Someone granted temporary privileges may create other bindings, credentials, or workloads. Those objects may remain after the initial JIT binding is deleted.

PAM should reconcile all related changes against the final desired state, not merely count cleanup events.

### 12.3. Distinguishing source time from ingest time

An event arriving at the SIEM after the window does not mean the operation happened after the window. Use source timestamps and track ingest lag.

Conversely, skewed source clocks make correlation unreliable. Pipelines must monitor time quality.

## 13. Scenario: binding edit followed by Secret read

An engineer receives diagnostic access for an application. During that window, the following appear:

1. A request creating a RoleBinding.
2. A Secret read by the newly granted identity.
3. A request opening an interactive session into a Pod.
4. The initial JIT request binding gets cleaned up upon expiration.

### 13.1. What cannot be concluded immediately

You cannot assert compromise purely from chronological sequence. Unreconciled legitimate changes might exist.

Nor can you conclude safety just because all actions fell inside the JIT window. Diagnostic approval does not implicitly permit granting new permissions or reading any Secret.

### 13.2. Investigation workflow

- Identify cluster, namespace, and real identity in each request.
- Retrieve binding contents from authorized evidence sources.
- Inspect `roleRef`, `subjects`, and effective rules at that time.
- Cross-check against the approved plan.
- Identify which Secrets were accessed without copying values into routine records.
- Review interactive session scope and available evidence limits.
- Evaluate newly created credentials, workloads, or permission paths.
- Verify whether cleanup handled spawned permissions or only the first binding.

### 13.3. Reporting with clear certainty levels

Example:

> Confirmed creation of a binding for a ServiceAccount outside the initial approval scope. Successful API response observed for Secret access. Available audits do not prove contents of all commands inside the interactive session. Spawned bindings and related credentials are under remediation; record remains open.

The report separates observed facts from areas lacking evidence.

## 14. Audit limitations and blind spots

### 14.1. API audit is not a terminal transcript

An exec-open event helps identify who opened a connection to a Pod. It does not record all interactive commands, output, or internal container activity.

If that level of evidence is required, add supplementary mechanisms and inspect collection coverage. Do not let session-recording requirements inadvertently record secrets.

### 14.2. Not all activity passes through the same API server

Node access, kubelet, applications, or external systems may need other log sources. In particular, proxies or other admin paths must be assessed to avoid assuming central audits cover everything behind them.

### 14.3. Controllers create causal chains

A human creates a Deployment; controllers then create ReplicaSets and Pods under controller identities. Link by owner reference, revision, and timing when facts suffice.

Do not attribute every controller request to the nearest human in time. Concurrent work can produce false conclusions.

### 14.4. Event loss is a state requiring monitoring

Missing events can result from no activity, non-logging policies, failing collection pipelines, or expired retention.

Monitor event counts, latency, delivery errors, capacity, and source continuity. An empty dashboard does not prove a quiet cluster.

## 15. Testing before trusting alerts

Test cases must run in an authorized environment using simulated identities and data.

| Test case | Desired evidence |
|---|---|
| Valid binding creation | Actor, scope, outcome, and approval match present |
| Denied binding creation | Attempt and proper outcome classification present |
| Patch subjects | Not misparsed as a full manifest |
| Edit rule containing special privileges | New permissions and affected subjects detected |
| Authorized impersonation | Preserves both original and effective identities |
| Simulated Secret read | Access recorded; simulated value not leaked to unauthorized stores |
| Test token creation | Issuance trace exists; response token omitted from routine logs |
| Open interactive session | Identifies verb, subresource, and stages of real flow |
| Test CSR approval | Distinguishes approval from signing and usage |
| Late or duplicate events | Does not double-count actions or misalign windows |
| Log source interruption | Coverage alert fires |
| JIT cleanup leaving spawned binding | Detected and keeps record open |

When using sensitive-like dummy data in tests, use distinct markers to verify leakage paths without putting real credentials into logs.

Do not run real privilege-escalation exploits just to generate alerts in production.

## 16. Alert operations and evidence protection

### 16.1. Alerts must be actionable

A useful alert names the cluster, object, actor, effective identity, action, observed outcome, and reason for review.

Attach evidence references per access permissions; never send bodies containing tokens or Secrets to broad notification channels.

### 16.2. Reducing noise by scope, not infinite exemptions

Legitimate controllers can be recognized, yet exemptions need explicit resources, scopes, and actions. If a controller is compromised, ignoring all of its activity creates a huge blind spot.

When changing baselines, retain owners and verification evidence.

### 16.3. Metrics worth tracking

- Percentage of cluster sources recently tested.
- Latency from source to alert.
- Count of risky requests unlinked to identities or requests.
- Count of unreconciled permission changes.
- Count of parser errors and stage-missing events.
- Time from detection to remediation of residual permissions.
- Count of sensitive-data detections entering unsuitable stores.

Do not measure only log volume or alert counts. Measure ability to conclude and remediate.

## 17. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Searching only for verbs bind/escalate | Misses real RBAC modification requests | Analyze resources, verbs, and permission contents |
| Tracking only create/update/delete | Misses Secret reads and sensitive proxy paths | Classify by consequence |
| Ignoring subresources | Confuses Pod reads with exec or token requests | Normalize resources and subresources |
| Counting each stage as an operation | Inflates action counts | Correlate by cluster and auditID |
| Treating RequestReceived as success | Wrong outcome conclusions | Track response and final state |
| Attributing every 403 to RBAC denial | Misdiagnoses control layer | Use context and source evidence |
| Logging RequestResponse for everything | Risks leaking Secrets or tokens | Pick levels by questions needing answers |
| Thinking Metadata is always harmless | Misses URIs and sensitive details | Evaluate real data and protect logs |
| Keeping only the impersonated identity | Loses initiator attribution | Keep both identity layers |
| Treating exec audits as logs of all commands | Misjudges session evidence | State limits and supplementary sources |
| Closing records after initial cleanup | Misses spawned permissions | Reconcile final effective permissions |
| Exempting entire controllers from monitoring | Creates blind spots if compromised | Use scoped, tested exemptions |

## 18. Practice

### Exercise 1: Fixing a detection rule

A rule only matches `event.verb` in `{bind, escalate, impersonate}`.

Explain which actions can be missed. Redesign using resource groups, role/binding changes, and identity details.

### Exercise 2: Choosing audit levels

You need to track ServiceAccount token creation, RoleBinding updates, and Secret reads.

Choose minimal information per category. Explain how to know which subjects or rules changed while keeping tokens and Secret data out of ordinary log stores.

### Exercise 3: Reading request lifecycles

One request has `RequestReceived` then `ResponseStarted` without `ResponseComplete` yet. Another request has `ResponseComplete` with an error.

List what is known, what is unknown, and how to present outcomes without calling them all the same success or failure.

### Exercise 4: Reconciling JIT

A new binding is created within an approved window, yet target role and ServiceAccount differ from the plan.

Design reconciliation data, alerts, and handling workflows for spawned permissions. Explain why checking timestamps alone is insufficient.

### Exercise 5: Writing a report with blind spots

You see an exec opened into a Pod without a terminal transcript and with insufficient logs from external systems.

Write a report distinguishing confirmed API actions, unobserved scope, and next investigative steps. Do not infer command contents solely from seeing an open session.

## 19. Key takeaways

Auditing privileged operations in Kubernetes must rely on identity, verb, resource, subresource, scope, and outcome. Command names or a list of special verbs alone cannot reconstruct permission changes.

An effective PAM implementation protects audit data, links requests to execution, and distinguishes observation from inference. Evidence must extend to final permissions and state while explicitly stating activities outside API audit coverage.
