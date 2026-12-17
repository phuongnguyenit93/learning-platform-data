# Distinguishing Static Secrets from Run-Scoped Credentials

In `DEVSECOPS_PIPELINE_SECURITY`, pipelines require credentials to read private dependencies, access registries, sign artifacts, or deploy applications. These credentials may be **static secrets** stored and reused across multiple runs, or **ephemeral credentials** issued specifically for a single workflow run/job and then expired or revoked. The two types differ in lifecycle, authorization model, and exposure risk; choosing properly reduces impact if a runner or pipeline step is compromised.

Static secrets are not automatically insecure: some legacy systems support only long-lived API keys or passwords, and signing keys may need to live long-term inside KMS/HSM. Ephemeral credentials are also not automatically secure: if granted broad administrative privileges, a still-valid token can still be abused. Evaluate **lifetime**, **permission scope**, **recipient**, **revocability**, **usage pattern**, and **audit evidence** together.

## 1. Two Types of Credentials

### Static Secrets

A static secret is a value created once or persisting across multiple runs until replaced, rotated, or revoked. Examples include long-lived API keys, service account passwords, SSH deploy keys, personal access tokens, registry passwords, and stored signing private keys.

Common characteristics:

- Values may be stored in a secret manager, with multiple runs fetching the exact same version.
- Validity lifetimes are generally not tied directly to a single workflow run; credentials may remain usable after a job finishes.
- When exposed, they must be revoked or rotated at the credential-issuing system and all legitimate consumers updated.
- Tracking everywhere a credential was copied can be difficult if used across multiple runners or environments.
- Typically suited to systems lacking federation or on-demand credential issuance, yet require strict lifecycle management.

### Run-Scoped Credentials

Ephemeral/run-scoped credentials are issued for a specific workflow run, job, or session. They usually have short lifetimes, constrained permission scopes, and are generated when a workload proves its identity. Examples include OIDC tokens exchanged for cloud STS credentials, database users/leases created on demand by a secret manager, short-lived registry tokens, or temporary client certificates.

Common characteristics:

- Credentials are issued close to the time of use and bound to workload identity/claims.
- Can be constrained by repository, workflow, ref, environment, resources, and actions.
- Expire after a TTL or are revoked upon job completion, depending on service support.
- Each run/job can receive a distinct credential, aiding traceability and incident containment.
- No need to store long-lived values in repositories or pipeline configs when federation is supported.

"Run-scoped" does not necessarily mean a credential can be used only once. Many temporary tokens can be used multiple times within their validity window. What must be ensured is that the credential is bound to a specific workload and scope, carries a reasonable TTL, and is not reused outside its intended context.

## 2. Comparing Lifecycle and Risk

| Criterion | Static Secrets | Run-Scoped Credentials |
|---|---|---|
| Creation | Created manually, from source systems, or long-lived provisioning workflows | Issued on demand by broker, identity provider, STS, or secret manager |
| Lifetime | Usually persists until rotation/revocation | Short TTL/lease or session; renewable per policy |
| Scope | Easily misconfigured for sharing across multiple jobs if unseparated | Bindable to run/job, subject, audience, ref, environment, and resources |
| Storage | Must be stored in secret manager or key protection system | Typically stores only root/metadata briefly; generated credentials should not be stored long-term |
| Exposure | Can continue to be used after job completion until revoked | Abuse window is generally shorter, yet still dangerous while token remains valid |
| Revocation | May require replacing value at provider and updating consumers | Lease/session revocable or await TTL expiry; capability depends on service |
| Auditing | Requires correlating secret reads with performed actions | Links issuance, subject, run ID, lease, and resource actions directly |
| Operations | Simpler for legacy systems yet labor-intensive to rotate and sync | Requires configuring federation/broker, trust policies, TTLs, renewal, and issuance failure handling |
| Key risks | Long-lived existence, broad reuse, hard to track copies | Overly broad trust policies, token theft during TTL, wrong role issuance, or unsafe renewal |

Periodically rotating a static API key does not turn it into a run-scoped credential. Rotation replaces an old value with a new one on a schedule or event; run-scoped issuance creates a fresh credential whose lifecycle is bound to a workload or execution session.

## 3. Run-Scoped Credential Issuance Model

A common pattern uses OIDC federation:

1. The CI job requests an OIDC token from the platform's identity provider.
2. The token contains issuer, audience, subject, and claims identifying repository, workflow, ref, or environment.
3. The job sends the token to an STS or secret broker.
4. The service verifies signature, lifetime, and trust policy, then maps the workload to a least-privilege role.
5. The service issues a temporary credential or lease; the job uses it for a specific action.
6. The credential expires or is revoked; audits link issuance to the run/job and accessed resources.

```mermaid
sequenceDiagram
    participant Job as CI job
    participant IdP as CI identity provider
    participant Broker as STS / secret broker
    participant Service as Registry / database / cloud API
    Job->>IdP: Request token for audience
    IdP-->>Job: OIDC token with claims
    Job->>Broker: Exchange token for temporary credential
    Broker->>Broker: Verify iss, aud, sub, expiry, and policy
    alt Workload permitted
        Broker-->>Job: Credential with TTL and scoped permissions
        Job->>Service: Perform authorized action
        Service-->>Job: Result
        Broker-->>Job: Expire / revoke lease per policy
    else Policy not satisfied
        Broker-->>Job: Deny credential issuance
    end
```

If the target service supports direct federation, the job can exchange tokens for temporary credentials without needing a secret store to hold an intermediate long-lived key. If a secret broker is required, the broker must verify workload identity and write audit logs. Never use a broadly privileged static credential to call a broker when workload authentication via federation is possible.

## 4. Choosing Credential Type by Need

| Need | Preferred Option | Notes |
|---|---|---|
| Push packages or container images | OIDC federation or short-lived registry token | Constrain namespace/package and write permissions; publish only after security gates. |
| Access cloud APIs | Workload identity federation/STS | Constrain issuer, audience, subject, workflow, ref, and environment. |
| Connect to databases in tests | Lease-based dynamic credentials if database/broker supports | Create user with minimal schema permissions, short TTL, and revoke post-job. |
| Read private dependencies | Short-lived token or read-only credential | Do not use a package write token when only downloading dependencies. |
| Sign artifacts | Signing service/KMS/HSM with per-workload signing permissions | Do not export private keys to runners if calling a signing service works; constrain digests and signing policies. |
| Connect to legacy systems supporting passwords only | Static secret in secret manager | Separate by environment, restrict consumers, rotate, and audit; plan migration when feasible. |
| SSH to hosts | Short-lived SSH certificates or session brokers if available | Avoid shared private keys; restrict principals, hosts, and allowed commands. |

Not every secret can be replaced by a temporary token. A signing private key may require a long lifecycle inside an HSM while jobs only receive policy-governed signing permissions; runners do not necessarily need to read the private key. This separates **key lifecycle** from **key usage permissions**.

## 5. Designing Permissions and Lifetimes for Ephemeral Credentials

### Binding to Specific Workloads

Credentials must be issued based on verified identity. Trust policies should restrict issuer, audience, subject, repository, workflow identity, ref/event, and environment depending on the platform. Do not rely solely on branch name or actor. Pull request/fork jobs must never receive publish or production roles.

### Least Privilege

Credentials should carry only required actions and resources. For example, a publish token may write one package in a registry without deleting other packages, modifying repositories, or deploying to production. A test database lease needs permissions only on the test schema and must never access production data.

### Appropriate TTL

TTLs should be long enough for legitimate work yet short enough to limit the abuse window. Account for job duration, queuing, retries, and service latency. Too short a TTL can cause mid-job failures; too long a TTL diminishes the benefit of ephemeral credentials.

If a job outlasts the TTL, renew only while the workload still satisfies policy and its identity remains valid. Renewal must never become indefinite extension. Audit both issuance and renewal, cap total lease duration, and revoke when jobs are canceled if supported by the service.

### Separating Credentials by Job and Environment

Do not issue one token for an entire workflow if only the publish job needs write permissions. Verify, publish, deploy staging, and deploy production should receive separate credentials. Never pass tokens from an earlier job via outputs or artifacts; downstream jobs must authenticate independently and obtain their own credentials.

## 6. Managing Static Secrets When Replacement Is Not Yet Possible

Some systems do not yet support OIDC, short-lived tokens, or dynamic credentials. In those cases, static secrets may still be used with appropriate compensating controls:

- Store in a secret manager or secret store with authorization, encryption, and auditing; never commit to repositories or bake into runner images.
- Create separate credentials per application, environment, and task; never share one key between staging and production.
- Grant read access only to jobs needing it; avoid admin and write permissions when only read is needed.
- Restrict usage locations via source-service policies where possible, such as IP/network, repository, namespace, or resource scope.
- Record owner, purpose, creation date, version, consumers, lifetime, and rotation schedule.
- Never pass via command-line arguments, logs, outputs, caches, or artifacts; inject only into the process needing it.
- Rotate immediately on suspected exposure; after changing, revoke old values at the provider and verify all consumers cut over.
- Periodically review unused secrets, overly broad credentials, and potential copies on runners or log systems.

If a static credential carries high privileges, prioritize replacing it with federation, temporary tokens, or signing/delegated services. During transition, narrow scopes and increase access monitoring.

## 7. Do Not Confuse Secret Stores with Ephemeral Credential Issuance

A secret manager may store static secrets, generate dynamic credentials, or act as a workload authentication broker. These are distinct functions. Storing a long-lived API key in a secret manager controls read permissions and auditing, yet does not change the lifetime of that API key. Conversely, a broker issuing on-demand database leases can create unique credentials and revoke them automatically when leases expire.

| Function | What Is Managed | What Is Not Automatically Solved |
|---|---|---|
| Static secret storage | Values, versions, ACLs, encryption, auditing, and rotation | Credentials remain long-lived usable if the provider has not revoked them. |
| Secret distribution | Authorized reader identities, timing, and transport channels | Authorized jobs can still expose values if runners are compromised. |
| Dynamic credential issuance | Creating fresh credentials per policy and TTL | Still requires controlling credential permissions, TTLs, renewals, and revocation. |
| Federation | Verifying workload tokens and mapping roles | Overly broad trust policies can still grant roles to wrong workloads. |
| Key management/KMS/HSM | Storing and using keys inside protected boundaries | Still requires restricting who/which workloads can invoke signing or decryption. |

When designing, state explicitly which functions the secret store performs. Never assess security solely on "the secret was placed in a vault."

## 8. Pipeline Example Using Run-Scoped Credentials

The example below is conceptual configuration, not syntax for a specific CI or cloud provider:

```yaml
jobs:
  verify:
    permissions:
      repository: read
    secrets: none
    runner: isolated-untrusted
    steps:
      - run: build-test-and-scan
      - run: upload-candidate-artifact-with-digest

  publish:
    needs: [verify]
    condition: verified_release_candidate
    environment: release
    identity: federated-publish-workload
    credential:
      type: temporary
      audience: registry-publish-service
      ttl: short
      permissions:
        - write: designated-package
    steps:
      - run: verify-artifact-digest-and-provenance
      - run: exchange-workload-token-for-registry-credential
      - run: publish-existing-artifact-by-digest
```

The critical point is that the `verify` job receives no publish credentials. The `publish` job receives tokens only after release conditions pass and independently verifies artifacts by digest. The temporary credential grants write access only to the designated package. If the job is canceled or the token expires, subsequent actions must be denied; never automatically fall back to a broadly privileged static API key.

## 9. Example Using Static Secrets with Compensating Controls

For a legacy registry supporting only static API keys, store the key in a secret manager and restrict permissions:

```text
secret: registry/legacy/service-publisher
owner: release-engineering
consumer: publish-job-in-approved-release-workflow
permissions: write-only-to-service-package
environment: release
rotation_interval: defined-by-policy
audit: enabled
```

This is illustrative metadata, not a standard config format. The API key value is stored in the secret manager; metadata describes only owner, consumer, and policy. The publish job must authenticate its workload before reading the secret. The key must be scoped to the specific package, rotated per policy, and revoked immediately if exposed. Never put real values into metadata files, YAML, or logs.

## 10. Specific Risks of Ephemeral Credentials

Short-lived credentials reduce the abuse window yet still carry risks requiring management:

### Token Stolen During Its Validity Window

A compromised runner can read tokens from environment variables, temporary files, or process memory and use them before expiration. Reduce risk with isolated runners, narrow scopes, short TTLs, process restrictions, no token logging, and revocation upon incident detection.

### Overly Broad Trust Policy

If any workflow in an organization can exchange tokens for a publish role, temporary tokens still grant permissions to the wrong workloads. Constrain issuer, audience, subject, repository, workflow, ref, and environment; test denied cases as well.

### Unbounded Credential Renewal

A lease could be continuously renewed, or a job could hold a session long after its task ends. Cap maximum TTLs, total duration, renewal counts, and require valid identity at every renewal.

### Job Ends While Session Remains Active

Credentials can remain valid until TTL expiry or session revocation. Use revocation mechanisms where supported, monitor sessions, and never assume canceling a job automatically revokes all credentials on external systems.

### Clock Skew and Issuance Failures

Clock drift can make tokens not-yet-valid or prematurely expired. Unavailable issuing services can fail jobs. Pipelines must fail clearly rather than switching to a broadly privileged fallback credential just to keep releasing.

## 11. Auditing Credential Issuance and Usage

Audits must tie credentials to exact runs and actions:

| Evidence | Fields to Record |
|---|---|
| Issuance request | Repository, workflow, event, ref, commit SHA, run ID, and job ID. |
| Workload identity | Issuer, subject, audience, and verified claims; never store raw tokens. |
| Issued credential | Credential type, role, scope, lease/session ID, issuance timestamp, and lifetime. |
| Renewal/revocation | Renewal count, reason, actor/system, and revoke/expire timestamp. |
| Resource action | Registry/package/database/cloud resource, action, digest, and outcome. |
| Policy decision | Policy version, matched conditions, allow/deny result, and exception ID if any. |

Logs across CI, identity providers, brokers, and target systems should carry correlation IDs or linking fields for investigations. Never write credential values, JWTs, passwords, or private keys to logs. Alert when temporary credentials are used after runs end, subjects mismatch, permissions exceed scope, or static secrets are accessed by unexpected workloads.

## 12. Migrating from Static Secrets to Run-Scoped Credentials

Do not replace every credential at once without understanding dependencies and target system capabilities. Migrate by resource type:

1. **Inventory:** catalog static credentials, permissions, consumers, environments, owners, and lifetimes.
2. **Risk triage:** prioritize high-privilege credentials, credentials shared across jobs, production-accessing credentials, or those with historical runner/log exposure.
3. **Verify support:** check whether services support OIDC federation, STS, short-lived tokens, dynamic secrets, certificate brokers, or signing APIs.
4. **Design trust policies:** define issuer, audience, subject, workflow/ref/environment, and least-privilege roles; define TTLs and revocation workflows.
5. **Negative testing:** confirm jobs with wrong repositories, workflows, refs, or environments cannot obtain credentials.
6. **Migrate consumers:** update one job/environment first; monitor issuance, actions, and errors in audits.
7. **Revoke old credentials:** only after confirming no consumers remain; check copies in secret stores, runners, caches, logs, and configs.
8. **Periodic review:** check for over-privileged roles, token TTLs, unrevoked leases, and remaining static secrets.

During migration, never let jobs automatically try a static credential if temporary issuance fails. Such fallback turns a federation outage into a permanent bypass path. If emergency fallback is needed, require an independent break-glass process with time limits, approvers, and auditing.

## 13. Selection and Operations Checklist

- [ ] Credentials are classified as static secrets, short-lived tokens, dynamic leases, or workload identities.
- [ ] Static credentials have owners, consumers, scopes, creation dates, versions, lifetimes, and rotation schedules.
- [ ] Run/job-scoped credentials are bound to issuer, audience, subject, and required context.
- [ ] Permissions are restricted by resource and action; no shared admin roles are used.
- [ ] TTLs suffice for work while limiting abuse windows; renewals are bounded and audited.
- [ ] Verify jobs receive no publish/deploy credentials; each environment uses appropriate roles.
- [ ] Credentials are never saved in source, images, workspaces, caches, outputs, or artifacts.
- [ ] Jobs do not automatically fall back to broad static credentials when temporary issuance fails.
- [ ] Leases/sessions can be revoked or their exact expiration time is known.
- [ ] Audits link run/job, workload identity, credential issuance, scope, resources, and actions without storing secret values.
- [ ] Negative tests cover wrong issuer/audience/subject, wrong ref/environment jobs, expired TTLs, and out-of-scope permissions.
- [ ] Plans exist to migrate, rotate, and revoke static credentials no longer needed.

Static secrets remain appropriate when target systems do not yet support dynamic issuance, yet must be strictly stored, authorized, rotated, and audited. Run-scoped credentials limit duration and usage scope when bound to workloads and least-privilege roles. Secure pipelines should prefer temporary credentials wherever supported while managing remaining static secrets under clear lifecycles.
