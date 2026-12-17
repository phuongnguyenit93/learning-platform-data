# Tracing Actions to the Exact Run Rather Than Just a Shared Account

In CI/CD pipelines, multiple builds and deployments may share the same service account or workload role. If logs record only "service account published package" or "deploy account updated production", investigators cannot easily determine which run performed the action, who triggered or approved it, which source code was used, or which artifact was deployed. A shared account reveals which principal held permission, but is insufficient to explain the context of each individual execution.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, every sensitive action must be linked to a specific run, job, workflow revision, commit, workload identity, target resource, and artifact digest. The objective is to build an end-to-end traceability chain from the initiating person or event, through the CI/CD run and issued credential, to the final change in a registry or deployment environment. This chain supports auditing, incident investigation, abuse detection, and proving that release processes complied with policy.

## 1. Why recording only the account is insufficient

A service account can be used by multiple workflows or multiple runs. For example, a bot with package-write access to a registry might be invoked by testing pipelines, release pipelines, and emergency tasks. Registry logs might display only the same account name for every write. When a package is overwritten, the team cannot tell which write came from which workflow without linking metadata.

Investigative questions that must be answered:

- Who or which event initiated the run?
- Who reviewed or approved the high-risk action?
- Which workflow and revision were loaded?
- Which exact run, attempt, and job executed the action?
- Which source repository, ref, and commit SHA were checked out?
- Which workload identity or service account received permissions?
- For which audience and role was the token issued, and over what time window?
- Which resource, package, artifact, or environment was affected?
- Was the outcome success, failure, or denial?

Without this information, logs may prove the account acted, yet fail to attribute the action to a specific run. Relying on a single shared account also increases the risk of confusion during credential rotation or permission revocation.

## 2. Distinguishing subjects within a single run

A deployment often involves multiple subjects. Do not collapse all of them into a single "user" or "account" field.

| Subject | Meaning | Evidence to retain |
|---|---|---|
| Initiator | Person or system creating the event that started the workflow | User/actor ID, event type, timestamp, and event source |
| Approver | Person confirming the release or environment gate | User ID, decision, timestamp, justification, and approved object |
| Workflow/run | Single execution of a pipeline definition | Repository, workflow path/revision, run ID, attempt, and event |
| Job/runner | Specific execution unit within the run | Job ID/name, runner identity, runner group/image, and duration |
| Workload identity | Ephemeral identity representing the job | Issuer, subject, audience, relevant claims, and token lifetime |
| Service account/role | Principal or permissions used by the target system | Principal ID, role, scope, and enforced policy |
| Artifact/resource | Created or modified object | Artifact digest, package/version, resource ID, and environment |

The initiator is not necessarily the approver; nor is the approver the principal directly calling the API. A job may receive a workload identity, which is then mapped to a cloud service principal. Logs must preserve each of these links to separate human accountability from automated execution.

## 3. Creating a trace key for each run

CI/CD platforms typically provide a run ID or build ID. Use the platform-generated identifier as the primary key to correlate logs for that run. Do not generate an arbitrary random ID while discarding the platform ID, because registries, clouds, or CI providers may not know how to look up that custom ID.

A trace record may include:

| Field | Example content | Purpose |
|---|---|---|
| `platform` | CI provider name | Identifies the system issuing the ID |
| `repository_id` | Stable repository ID | Distinguishes repositories sharing names or renamed over time |
| `run_id` | Run ID | Correlates events and runs within CI |
| `run_attempt` | Retry attempt number | Distinguishes initial run from retries |
| `job_id` / `job_name` | Job ID or name | Identifies the job executing the action |
| `workflow_ref` / `workflow_sha` | Workflow path and revision | Identifies orchestration logic |
| `source_sha` | Checked-out commit | Identifies exact source code |
| `actor_id` / `approver_id` | Initiating/approving user ID | Traces human accountability |
| `workload_subject` | Workload identity subject | Links the job to its ephemeral principal |
| `target_resource` | Registry, package, or environment | Identifies the affected object |
| `artifact_digest` | Artifact digest | Pinpoints exact content |
| `operation` / `result` | Publish, deploy, success/denied | Explains action and outcome |

Run ID alone is often insufficient to distinguish individual jobs or attempts. Combine run ID with attempt, job ID, and step/action when that granularity is needed. If one run produces multiple artifacts, record each digest and its relationship to the producing job.

Do not use timestamps or branch names as unique keys. Multiple jobs can run concurrently; branches can move; workflow or service account names can be reused. Only stable identifiers and their relationships establish a reliable trace chain.

## 4. Binding identities to runs via claims and metadata

Workload identities can carry claims describing repository, ref, workflow, or run. When using OIDC federation, the target service should verify issuer, audience, and relevant claims before granting permissions. When the platform provides run ID, run attempt, workflow identity, or environment claims, record them to tie token issuance events to CI runs.

Principles:

- Use configured, trusted issuers; verify token signatures against issuer metadata.
- Constrain audience to the token-receiving service.
- Verify repository/project, branch/tag, workflow, and environment against policy.
- Record the subject and necessary claims in audit events; never log raw JWT tokens.
- Link credential issuance events to run ID, attempt, and job ID where supported by the platform.
- Grant roles matching job needs and limit credential lifetime.

Claims inside a token are assertions issued by the issuer, yet both the issuer and trust policy must be evaluated. A claim showing a job originated from a specific repository does not itself prove the source was reviewed or the artifact is safe. The target service must still validate release conditions, digests, and provenance per policy.

## 5. Example recording run metadata in GitHub Actions

GitHub Actions provides default environment variables such as `GITHUB_RUN_ID`, `GITHUB_RUN_ATTEMPT`, `GITHUB_JOB`, `GITHUB_REPOSITORY_ID`, `GITHUB_SHA`, `GITHUB_REF`, `GITHUB_WORKFLOW_REF`, `GITHUB_WORKFLOW_SHA`, `GITHUB_ACTOR`, and `GITHUB_EVENT_NAME`. Non-sensitive fields like these can be written into artifact metadata or deployment records.

The following example illustrates writing metadata into a file to attach alongside build outputs. The file contains only identifying context; never place tokens, secrets, or full event payloads inside artifacts.

~~~yaml
steps:
  - name: Record CI execution context
    shell: bash
    run: |
      mkdir -p build-metadata
      {
        printf 'repository_id=%s\n' "$GITHUB_REPOSITORY_ID"
        printf 'repository=%s\n' "$GITHUB_REPOSITORY"
        printf 'run_id=%s\n' "$GITHUB_RUN_ID"
        printf 'run_attempt=%s\n' "$GITHUB_RUN_ATTEMPT"
        printf 'job=%s\n' "$GITHUB_JOB"
        printf 'workflow_ref=%s\n' "$GITHUB_WORKFLOW_REF"
        printf 'workflow_sha=%s\n' "$GITHUB_WORKFLOW_SHA"
        printf 'source_sha=%s\n' "$GITHUB_SHA"
        printf 'ref=%s\n' "$GITHUB_REF"
        printf 'actor=%s\n' "$GITHUB_ACTOR"
        printf 'event=%s\n' "$GITHUB_EVENT_NAME"
      } > build-metadata/execution-context.txt
~~~

This is metadata supporting traceability, not a signed attestation. Files generated by a job can be altered by code running within that same job. For high-assurance releases, generate provenance or attestations using a trusted builder identity, sign or verify per platform capabilities, and bind metadata to the artifact digest.

In certain cases, `GITHUB_ACTOR` and `GITHUB_TRIGGERING_ACTOR` may differ, such as when a run is re-triggered by someone else. When you need to distinguish the original run creator from the person retrying it, record both as supported by the platform. Do not treat `actor` as the environment approver; approval events must be sourced from environment audit logs or release management systems.

## 6. Correlating CI/CD logs with cloud, registry, and deployment systems

A single run can emit logs across multiple systems. The CI provider logs workflows/jobs; the identity provider logs token exchanges; the cloud logs API calls; the registry logs package pushes/pulls; the deployment system logs environment changes. If every system logs only a generic account name without run metadata, stitching events together becomes very difficult.

Correlation design should follow this pattern:

1. CI records run ID, attempt, job ID, repository, workflow revision, and source SHA.
2. Workload identity carries claims verified by the trust policy; token exchange events are logged alongside the principal and granted role.
3. Jobs pass non-sensitive correlation metadata in requests or deployment annotations where APIs support it.
4. Registries store actor/principal, package, version, digest, and release-source metadata.
5. Deployment systems store artifact digest, environment, deployment ID, workload principal, and run reference.
6. Centralized audit platforms correlate records using stable IDs and time windows.

Not every API supports custom metadata. In those cases, use separate principals per workload or environment, record token exchange events, and correlate using request ID, resource ID, timestamp, and CI run ID. Document the limits of that correlation so investigators do not infer that two concurrent events definitely belong to the same run.

## 7. Using correlation IDs properly

A correlation ID is an identifier propagated across multiple components to link logs belonging to the same activity. It can be the run ID combined with attempt, or a dedicated ID generated at the start of the flow and passed with requests. A correlation ID does not replace an authenticated identity and must never be used as a credential.

Usage rules:

- Prefer stable IDs from the CI provider; if a custom ID is needed, preserve its link to the original run ID.
- Include the correlation ID in deployment annotations, request metadata, or log fields where supported.
- Never allow arbitrary user input to overwrite a system-authenticated correlation ID.
- Never embed secrets, tokens, or sensitive personal data inside an ID.
- Add trace IDs/span IDs for distributed tracing if needed, while preserving links to run/job identity.
- Never use correlation IDs to make access control decisions; authorization must rely on verified identities and policies.

An ID self-logged by a job can be spoofed by malicious code. For sensitive actions, the receiving system must extract the principal from request authentication, while correlation metadata only helps tie the request back to a run. When possible, target services should store both the verified principal and the CI-provided correlation ID.

## 8. Tracing approvals and production deployments

For production, distinguish at least four events: release creation, approval, workload credential issuance, and deployment execution. Different subjects may handle each step.

Approval records should include:

- Approver and user ID.
- Environment or deployment scope.
- Approved artifact digest or release reference.
- Associated run ID, workflow, or deployment request.
- Timestamp, decision, and rationale if any.

Deployment records should include:

- Workload principal and assumed role.
- Run ID, attempt, job ID, and workflow revision.
- Source commit and actual artifact digest.
- Environment, resource/deployment ID, and outcome.
- Start/end timestamps and correlation/request ID.

Tying approval to an artifact digest prevents approving a tag name that is later moved to different content. If the artifact changes after approval, require re-verification or re-approval per policy.

## 9. Protecting audit trail quality and integrity

An audit trail is useful only if data is complete, consistent, and tamper-resistant. Common risks:

- Jobs hold permissions to modify or delete their own logs.
- Logs record only a service account name while omitting run/job metadata.
- Retries overwrite results of previous attempts.
- Multiple repositories share one principal, making it impossible to attribute actions to a specific source.
- Artifacts or deployment records omit digests.
- Clocks across CI, cloud, and registries are unsynchronized.
- Correlation IDs are controlled by external inputs and can be spoofed.

Mitigations:

- Forward audit logs to a centralized system with isolated write permissions; jobs cannot delete or alter received logs.
- Retain logs per retention policies and investigation/compliance requirements.
- Synchronize clocks across runners and log receivers.
- Record every run attempt, job, and deployment separately; never overwrite historical events.
- Use dedicated principals per application, environment, or function where needed to reduce ambiguity.
- Periodically test querying backward from a deployment ID to run, commit, workflow, and approver.
- Never log raw secrets, JWT tokens, private keys, or payloads containing sensitive data.

## 10. Example structured deployment record

A structured record can use JSON or the organization's standard log format. The example below is illustrative data; actual identifiers must come from real systems.

~~~json
{
  "event": "deployment.completed",
  "platform": "ci-provider",
  "repository_id": "repository-id",
  "repository": "organization/application",
  "run_id": "run-id",
  "run_attempt": 2,
  "job_id": "deploy-job-id",
  "workflow_ref": "organization/application/.github/workflows/release.yml@refs/heads/main",
  "workflow_sha": "workflow-commit-sha",
  "source_sha": "source-commit-sha",
  "actor_id": "initiating-user-id",
  "approver_id": "approving-user-id",
  "workload_subject": "verified-workload-subject",
  "service_principal": "deployment-principal-id",
  "environment": "production",
  "artifact_digest": "sha256:artifact-digest",
  "deployment_id": "target-deployment-id",
  "correlation_id": "run-id-attempt-job-id",
  "result": "success"
}
~~~

Not every system provides all of the above fields. Use `null` or omit unavailable fields; never infer or fabricate actor, approver, or workload subject. Clearly separate data emitted by CI, data verified by the identity provider, and data recorded by the target service. This helps investigators know which fields are authoritative evidence versus metadata passed in by a job.

## 11. Traceability verification checklist

- [ ] Every workflow run records its platform ID, attempt, and repository ID.
- [ ] Every sensitive action links to a job ID and workflow revision.
- [ ] Actual checked-out source ref and commit SHA are recorded.
- [ ] Initiator and approver are recorded separately.
- [ ] Workload identity, issuer, subject, audience, and role are saved as supported by the platform.
- [ ] Service principals or service accounts are mapped to the related run/job.
- [ ] Artifact digests are recorded in publish and deployment records.
- [ ] Registry and cloud audit logs preserve principal, resource, operation, request ID, and outcome.
- [ ] Correlation IDs propagate across systems without substituting for credentials or authorization.
- [ ] Retries and individual attempts are stored separately without overwriting history.
- [ ] Audit logs are shipped to storage with isolated write/delete permissions and synchronized clocks.
- [ ] You can trace backward from a deployment ID to approver, run, commit, workflow, and artifact.

## Conclusion

Tracing to the exact run requires more than an account or service account name. Pipelines must record initiator, approver, workflow run, attempt, job, source commit, workload identity, target-system principal, and artifact digest. Correlation IDs connect logs across CI, identity providers, registries, and deployment environments, while access control must still rely on authenticated identities and policies. When audit trails are stored separately, protected from job tampering, and populated with stable identifiers, teams can determine precisely which run produced or deployed an artifact, who approved it, and which automated identity carried out the operation.
