# Tracing Execution Chains Across Repositories and Platforms

A software change frequently traverses multiple repositories and multiple CI/CD systems before becoming a deployed artifact. An application repository may invoke a reusable workflow from a platform repository; a build pipeline may push an artifact to a registry; a release pipeline in another repository verifies provenance and asks a deployment broker to deploy to cloud or Kubernetes. During an incident, a single run ID or workflow name is insufficient to reconstruct the full chain: who initiated the change, which pipelines processed it, which artifacts were built, who signed/approved them, and which digest is running.

Within the **Pipeline Handoffs** section of the `DEVSECOPS_PIPELINE_SECURITY` module, this lesson focuses on **tracing execution chains across repositories and platforms**. The goal is to link events across repositories, CI providers, registries, identity providers, and deployment environments using stable identifiers and verifiable causal relationships. Traces must support investigation and auditing without turning caller-declared metadata into trusted evidence or leaking tokens/secrets.

## 1. Why Cross-Repository and Cross-Platform Tracing Is Needed

A release chain can have components managed by multiple teams:

- Application repository containing source code and dependency manifests.
- Pipeline repository containing reusable workflows, actions, or build templates.
- CI provider running jobs and issuing workload identities.
- Builder creating images/packages and provenance.
- Registry storing artifacts, tags, and audit records.
- Signing service or KMS signing digests.
- Release orchestrator checking gates and requesting approvals.
- Deployment platform updating cloud resources or clusters.
- Runtime platform recording the actual running image digest.

Each system has its own IDs. A run ID from provider A does not necessarily carry meaning in provider B; workflow names can collide; repositories can be renamed; branches/tags can move; artifact names can be reused. Linking events solely by name or timestamp easily pairs the wrong two runs or misses intermediate steps.

Cross-system tracing must answer:

1. **Change origin:** Which repository ID, commit SHA, ref, PR/review, and actor created the input?
2. **Execution chain:** Which workflows/runs/jobs executed on each platform? Which run called which run?
3. **Inputs and outputs:** Which dependencies, reusable workflows, toolchains, and artifact digests were used/created?
4. **Identities and permissions:** Which workload identities accessed secrets, signed, published, or deployed?
5. **Decisions:** Which policy versions, security gates, approvals, and exceptions allowed progress?
6. **Outcomes:** Which digest did the registry record, what did the deployment controller apply, and which digest is runtime running?

A useful trace is not merely a list of logs. It is an event graph capturing origin, parent-child, input-output, and decision-evidence relationships.

## 2. Distinguishing Stable Identifiers from Display Names

Display names are helpful for humans but insufficient as join keys. Use stable IDs scoped by provider/tenant, combined with namespaces to prevent collisions.

| Object | Reference to Store | Should Not Be Used as Sole Key |
|---|---|---|
| Repository | Provider, organization/tenant ID, repository ID | Repository name alone |
| Workflow | Repository ID, workflow ID/path, workflow revision/SHA | Workflow name |
| Run | Provider, tenant/repository ID, run ID, attempt | Run number or short URL |
| Job/step | Run ID, job ID, attempt, step index/name | Job name alone |
| Source | Repository ID, full commit SHA, ref, and event | Branch name or commit message |
| Artifact | Registry/repository, immutable digest, media type | Filename, tag, or package display name |
| Identity | Issuer, subject, audience, identity/provider ID | Username, display name, or IP |
| Approval | Approval/deployment record ID, actor ID, target, digest, and timestamp | "approved" label/comment |
| Deployment | Provider/account/cluster, deployment ID, target resource, artifact digest | Service or environment name alone |

Some IDs are only unique within a repository or organization. Therefore, composite keys can combine provider + tenant ID + repository ID + run ID + attempt. Store display names for searchability, while using IDs to join records.

If a repository moves organizations or migrates CI providers, retain historical mappings between old and new IDs. Never rewrite historical records to substitute new names; append alias/migration events with effective timestamps.

## 3. Event Model and Causal Relationships

An event should describe what occurred, the emitter, timestamp, related objects, and relationships to other events. A minimal schema may include:

- Unique event ID.
- Event type and schema version.
- Provider/platform and tenant namespace.
- Source identity: repository, workflow, run, job, actor/workload.
- Correlation/trace ID and parent event/handoff ID.
- Source commit/ref/event and artifact digest if applicable.
- Action, target resource, and decision.
- Policy, gate, approval, or exception reference.
- Source timestamp, provider timestamp, and collector receipt time.
- Event sequence/attempt and verification status.
- Evidence references and payload digest.

Distinguish relationship types:

- **Parent-child:** workflow A launched workflow B; which request/handoff run B belongs to.
- **Input-output:** which source/dependencies a build run consumed and which artifact digest it created.
- **Authorization:** which identity policy permitted to execute an action.
- **Approval:** who approved which target/digest and when.
- **Promotion:** which artifact digest moved from one registry/environment to another.
- **Deployment:** which deployment ID applied which digest to a target.
- **Supersedes/revokes:** a new event altering the trust state of an older artifact or approval.

Do not infer relationships solely from two close timestamps. Caller and receiver must propagate a correlation/handoff ID, and the receiver must verify the parent request via API or appropriate signatures. When links are missing, mark events as orphan/unresolved instead of stitching by time.

## 4. Using Correlation IDs, Trace IDs, and Request IDs in Proper Scope

A cross-platform trace can use distinct IDs:

- **Trace ID:** groups operations belonging to one major business flow, such as a release.
- **Span ID:** identifies one processing segment within a trace.
- **Event ID:** identifies a single specific record, never reused.
- **Handoff/request ID:** links the request a caller sent with the decision/response the receiver returned.
- **Parent run reference:** points to the upstream run or job that generated the request.
- **Idempotency key:** prevents an operation with side effects from executing multiple times.

Generate the trace ID at the first trust boundary or accept an upstream ID after authenticating the source. Do not let untrusted callers pick trace IDs and then treat them as authorization evidence. If propagating trace context via W3C Trace Context or similar headers, treat it strictly as correlation metadata; never use `traceparent`/`tracestate` as credentials or authorization decisions.

Each platform may maintain its own trace/span IDs. Maintain an explicit mapping between the global trace ID and provider-native run/job IDs. If a flow is retried, preserve correlation to the original request while issuing new attempt/event IDs so history is not overwritten.

## 5. Linking Runs Across Repositories and CI Providers

A workflow may invoke a reusable workflow, trigger repository dispatch, call another provider's API, or hand off to an external build system. Each handoff must create a two-ended linkage record:

- Caller provider/tenant/repository/workflow/run/attempt/job.
- Receiver provider/tenant/repository/workflow/run/attempt/job.
- Request ID, trace ID, parent event ID, and timestamp.
- Verified caller workload identity and audience.
- Event type, requested action, and target.
- Source repository ID, commit SHA, and ref.
- Artifact digest/provenance reference if the handoff involves artifacts.
- Receiver decision: allow/deny, policy version, and reason.
- Response/child run ID and final outcome.

Do not store only URLs to runs; URLs can change or require access rights. Store provider-native identifiers and keep URLs as convenience fields. The receiver should return a receipt containing the request ID and child run reference for the caller to save in the trace.

When calling another provider, use API credentials or workload identities scoped only to create/read the required workflow. Never use shared administrative tokens across all repositories. Record the exact service principal/installation identity that made the API call.

## 6. Tracing Sources and Dependencies Across Multiple Repositories

An artifact may depend on multiple repositories:

- Application source repository.
- Repository housing reusable workflows/actions.
- Repository housing build scripts or container base images.
- Repository housing IaC/deployment charts.
- Repository housing shared libraries or generated code.
- Policy/trust bundle repository used to evaluate releases.

Traces must record every input influencing the artifact:

| Input | Evidence to Store |
|---|---|
| Source repository | Repository ID, commit SHA, ref, PR/review reference |
| Reusable workflow | Repository ID, workflow path, pinned revision/SHA |
| Action/plugin | Publisher/repository, immutable commit SHA or digest |
| Dependency | Package URL/name/version, resolved digest/checksum, lockfile reference |
| Base image | Registry/repository and image digest |
| Build toolchain | Builder image/version, tool version, and configuration digest |
| Policy | Policy repository/revision, rule set/version |
| IaC/deploy manifest | Repository ID, commit SHA, module/chart digest |

Do not use mutable tags like `latest` as sole evidence for base images, actions, or dependencies. If a platform does not provide digests, document the limitation and supplement verification via checksums or other trusted sources.

For submodules, reusable workflows, and remote modules, trace both the repository and the actual resolved revision. A protected source commit may still call mutable action tags or changing image tags; trust policies must include these inputs whenever they affect artifacts.

## 7. Binding Artifacts, Signatures, and Provenance into the Execution Trace

Artifacts are the critical bridge between build pipelines and release/deploy pipelines. Every artifact creation must record:

- Build run ID/attempt and builder identity.
- Source repository ID, commit SHA, and ref.
- Materials/dependencies and resolved digests.
- Build definition/workflow revision.
- Artifact URI, media type, digest, and publication timestamp.
- SBOM, scan results, and provenance/attestation references.
- Signer identity, signature/certificate reference, and verification outcome.
- Registry publish actor, repository, and audit event.

Downstream pipelines must verify artifact digest and provenance independently. Never accept only an artifact name or tag sent upstream. If an artifact is copied across registries, record before/after digests and confirm content remained unchanged. If a package is repackaged or manifests regenerated, treat it as a new artifact with a new digest linked to its parent artifact.

Traces must show which digest each security gate evaluated. An SCA report on a source commit does not itself prove the final image was scanned; a valid signature does not prove the signer was authorized to sign that artifact unless trust policy is checked.

## 8. Linking Identity, Secret Access, and Approvals

Investigating a privileged action requires knowing which workload received privileges and based on which decisions.

Store references to:

- OIDC issuer, subject, audience, and token/session ID if permitted to log.
- Verified repository/workflow/ref/environment claims.
- Cloud role/session name and session ID.
- Secret manager lease ID, path/resource identifier, and issue/revoke timestamps; never store secret values.
- KMS/HSM key ID, signing request ID, and audit event.
- Approval record ID, reviewer actor ID, target environment, and artifact digest.
- Exception/break-glass ID, owner, approver, and expiry.

Never log OIDC tokens, passwords, private keys, authorization headers, or response bodies containing secrets into traces. Use policy-compliant opaque IDs/fingerprints to link to identity/secret management systems. If claims contain personal data, minimize or pseudonymize per retention policy.

Approvals must bind to digest/target and remain valid at the time of side effects. If an approval is revoked or an artifact is quarantined after request creation, the receiver must re-check before deploying.

## 9. Time, Sequence, and Causal Order

Platforms have differing clocks, timezones, and latencies. Do not order an entire trace solely by source timestamps.

Store separately:

- Source time: time recorded by the event source.
- Provider time: time recorded by the CI/control plane.
- Received at: time the collector received the event.
- Sequence: ordering within the same source/instance/attempt if available.
- Caused by: event/request ID that triggered the subsequent action.

Use UTC and standard timestamp formats; synchronize clocks via managed sources. Track clock skew and latency. Caused-by relationships, parent runs, and handoff IDs are generally more reliable than timestamps for reconstructing causal order.

If events arrive late or out of order, the collector can update the graph after verifying references. Never mutate original records; append link/correction events. If a source clock is suspected of tampering, prioritize provider timestamps, collector receipt times, and independent audits, while explicitly noting uncertainty.

## 10. Normalizing Trace Schemas Across Platforms

A common schema enables querying without losing provider-specific fields. Example:

```json
{
  "schema": "pipeline-execution-event/v1",
  "event_id": "evt-8a41",
  "trace_id": "trc-2026-00418",
  "parent_event_id": "evt-8a40",
  "handoff_id": "handoff-52d1",
  "event_type": "artifact.promoted",
  "platform": {
    "provider": "ci-provider-b",
    "tenant_id": "tenant-12",
    "native_run_id": "run-99182",
    "attempt": 2,
    "job_id": "promote-release"
  },
  "source": {
    "repository_id": "repo-98765",
    "workflow_ref": "org/release/.github/workflows/promote.yml@<COMMIT_SHA>",
    "commit_sha": "<FULL_COMMIT_SHA>",
    "ref": "refs/tags/v4.8.2"
  },
  "artifact": {
    "uri": "registry.example/team/service",
    "digest": "sha256:<DIGEST>",
    "provenance_ref": "attestation://build/run-48152"
  },
  "decision": {
    "result": "allow",
    "policy_version": "release-policy-17",
    "approval_ref": "approval-2026-0142"
  },
  "time": {
    "source_time": "2026-12-14T10:24:12Z",
    "received_at": "2026-12-14T10:24:14Z"
  }
}
```

This is an illustrative schema. In real implementations:

1. Generate unique event IDs at the producer or collector; prevent duplicates with idempotency keys.
2. Namespace native IDs with provider, tenant, and repository to avoid collisions.
3. Keep raw provider payloads in restricted storage if needed, while normalizing queryable fields.
4. Label fields as verified, unverified, derived, or missing; do not lose data provenance.
5. Version schemas and support backward compatibility.
6. Validate types, lengths, enums, and payload sizes; reject undefined fields capable of altering permissions.
7. Record policy/verification versions to explain decisions at the time they occurred.
8. Never place secrets/tokens in events; use references to secret manager/identity audits.

## 11. Trace Collection and Storage Architecture

A reference architecture:

```mermaid
flowchart LR
    A["Repo app / CI A"] --> C["Event collector"]
    B["Repo pipeline / CI B"] --> C
    D["Registry / signer / KMS"] --> C
    E["Identity / approval service"] --> C
    F["Cloud / cluster control plane"] --> C
    C --> G["Schema validation and identity mapping"]
    G --> H["Append-only event store"]
    H --> I["Trace graph / query index"]
    I --> J["Audit and incident investigation"]
```

Implementation principles:

- Producers emit events over authenticated channels such as mTLS or workload identity.
- Collectors record receipt time, authenticate sources, validate schemas, and enforce payload limits.
- Event stores are append-only; permissions for append, query, export, retention, and delete are separated.
- Query indices can be rebuilt from the event store; indices are not primary evidence.
- Sensitive raw payloads are encrypted with restricted read access.
- Audits of queries/exports and collector/schema changes are also forwarded to an independent system.
- Monitor event drops, queue backlogs, source heartbeats, sequence gaps, and collector outages.
- Maintain retention, backup, restore, and legal holds matching investigative requirements.

If the collector cannot verify source identity or event schema, send the record to quarantine/dead-letter for handling; never assign trust automatically. When critical events are lost, mark the trace incomplete.

## 12. Detecting Broken Traces or Wrong Linkages

A chain that looks complete can still be stitched incorrectly if based only on names. Detect:

- Parent run does not exist or belongs to a different repository/tenant.
- Child run lacks a valid handoff/request ID.
- Handoff ID reused across multiple non-idempotent side effects.
- Source SHA in the run differs from the approved commit.
- Artifact digest mismatches provenance or registry audit.
- Signer identity is outside trust policy.
- Approval record binds to a different target/digest.
- Deployed runtime digest differs from the approved digest.
- Event sequences are missing, duplicated, or appear after the source instance was canceled.
- Provider timestamp/collector receipt time shows anomalous skew.
- Run was retried yet the trace overwrote the old attempt.
- Repository/workflow names match while native IDs differ.

Never auto-stitch records missing a parent merely because timestamps are close. Emit an `unresolved` or `trace_incomplete` status, trigger investigation, and preserve original evidence.

## 13. Querying Traces to Investigate a Release

When reconstructing a release, start from the artifact digest or deployment ID and work backward:

1. From runtime/deployment records, retrieve the actual image/package digest.
2. From registry audits, retrieve publisher identity, push events, and package metadata.
3. From provenance, retrieve build run, builder identity, source commit, and materials.
4. From the CI control plane, retrieve repository/workflow/run/attempt, event, and actor.
5. From source-control APIs, retrieve PR, reviews, required checks, and protected ref state.
6. From the policy service, retrieve gate results, policy versions, and exceptions.
7. From identity/secret audits, retrieve roles/sessions/leases and issue/revocation timestamps.
8. From the approval service, retrieve reviewer, target, digest, and decision.
9. Join handoff IDs and parent-child run references to build the timeline/graph.
10. Flag missing events, contradictions, or events originating solely from potentially compromised hosts.

If starting from a commit, query all build runs creating artifacts from that commit, then locate promotions/deployments for each digest. If starting from a compromised identity, query every session, signing request, registry push, and deployment during the exposure window.

## 14. Example Handoff Between Two Platforms

Suppose CI provider A builds an image from an application repository; CI provider B receives a request to promote and deploy. The handoff must pass verifiable references, not generic assertions like "build succeeded."

```yaml
handoff:
  id: "handoff-52d1"
  trace_id: "trc-2026-00418"
  parent:
    provider: "ci-provider-a"
    tenant_id: "tenant-12"
    repository_id: "repo-98765"
    workflow_id: "build.yml"
    run_id: "run-48152"
    attempt: 1
  source:
    commit_sha: "<FULL_COMMIT_SHA>"
    ref: "refs/heads/main"
  artifact:
    registry: "registry.example"
    repository: "team/service"
    digest: "sha256:<DIGEST>"
    provenance_ref: "attestation://build/run-48152"
  requested_action: "promote-to-staging"
  target: "staging/service-a"
  expires_at: "2026-12-14T10:30:00Z"
```

The receiver on provider B must independently verify run A via API or signed attestation, check repository/workflow/ref/commit, verify digest/provenance, check target allowlist and approval, and create the child run linked back to the handoff ID. Do not trust `requested_action` or `target` merely because they appear in YAML. The receiver maps action/target against protected policy and returns the child run ID and decision receipt.

If provider B cannot query provider A, use attestations signed by a trusted builder identity and an independent verifier policy. Never use a broad shared secret to treat every request from provider A as valid.

## 15. Protecting Trace Data and Query Permissions

Traces can reveal internal repositories, service names, actors, infrastructure configs, and deployment history. Protect traces as sensitive operational data:

- Segment read access by organization, repository, environment, and incident role.
- Never display tokens, secrets, private keys, or authorization headers.
- Pseudonymize actors when routine queries do not need direct identities.
- Restrict exports; log actor, query, time range, and export hash.
- Encrypt event stores and backups; manage keys separately.
- Set retention per evidence type and legal/incident policies.
- Keep immutable records for critical audits; record corrections as new events.
- Do not allow CI jobs to modify or delete already-submitted traces.

Do not dump all raw logs into a broadly accessible dashboard. Query indices should expose only necessary fields; investigators receive temporary permissions to view raw evidence during incidents.

## 16. Testing Traceability and Incident Scenarios

Test the trace pipeline as a security capability:

- Repository A calls a workflow in repository B; is the parent-child link accurate?
- CI provider A hands off to provider B; are request ID and receipt stored at both ends?
- A run is retried; does the new attempt create a distinct record while preserving linkage to the original trace?
- An artifact is copied to another registry; do before/after digests match?
- A tag moves; does the trace still pinpoint the approved digest?
- Approval is revoked after request creation; does the receiver re-check before side effects?
- Events are duplicated or replayed; do collector/receiver deduplicate?
- Events arrive out of order; does the system preserve source time, receipt time, and causal links?
- A producer stops sending logs; do heartbeat/sequence gap alerts trigger?
- A provider API is unavailable; does the trace mark incomplete rather than stitching by name?
- An identity/runner is compromised; can all related artifact/sign/deploy events be located?
- An artifact is quarantined; can the trace find every consumer and deployment?

Periodically run sample queries from commit to runtime digest and vice versa. Measure the percentage of events with parent links, artifact digests, verified identities, policy decisions, and approval references. Every gap in privileged chains needs an owner and remediation deadline.

## 17. Auditing and Cross-Platform Traceability Checklist

Audit records must answer who, where, under which identity, using which source/artifact, under which policy, and producing which side effect.

Checklist:

- **Stable IDs:** Are repository/workflow/run/job/attempt namespaced by provider and tenant?
- **Correlation:** Are trace ID, event ID, handoff ID, and parent-child references present?
- **Source:** Are commit SHA, ref, event, and dependency revisions verified?
- **Cross-platform:** Are caller/receiver mappings and native IDs recorded on both providers?
- **Artifact:** Are digest, provenance, signature, SBOM, and registry audits linked?
- **Identity:** Are OIDC/role/session/lease references stored without storing secrets?
- **Approval:** Are reviewer, policy version, target, and digest linked?
- **Time:** Are source/provider/collector timestamps and sequences distinguished?
- **Integrity:** Are event sources authenticated, event stores append-only, and corrections non-destructive?
- **Completeness:** Are heartbeats, sequence gaps, orphan events, and trace-incomplete detections active?
- **Privacy:** Are query/export permissions and retention controlled?
- **Investigation:** Can traces navigate from deployment digest back to source commit and from commit to all deployments?

Security gates for publish/deploy should reject if the trace lacks required source identity, artifact digest, provenance, approval, or parent run reference. During log/collector outages, mark evidence incomplete and require independent verification; never treat missing events as proof an action did not occur.

## Conclusion

Tracing across repositories and CI platforms requires an event graph linked by stable IDs, handoff/parent-child references, source commits, artifact digests, identities, policies, and approvals. Keep native IDs namespaced, establish correlation IDs at trust boundaries, verify metadata through control planes, bind provenance to exact digests, distinguish source time from receipt time, and detect trace gaps. When each pipeline records handoff receipts and receivers re-verify before side effects, organizations can reconstruct the path from source changes to artifacts and runtime without guessing from names or timestamps.
