# Monitoring Security Advisories, Rotating Credentials, and Responding to Incidents

Argo CD sits on the path from configuration in Git to Kubernetes resources. Therefore, a security flaw in the delivery system can affect many applications at once; a leaked Git token with write access can also create deployment changes that appear legitimate to the sync mechanism. Safe operations must answer three questions: which systems are affected, which access rights need changing, and what evidence is sufficient to resume delivery.

This lesson builds a sample operational workflow for teams running Argo CD with GitOps. Milestones, templates, and scenarios below are illustrative designs for teams to adapt to real systems. This is not a live CVE list or a guarantee that any fixed version is always secure.

## 1. Objectives and prerequisite knowledge

After this lesson, you can:

- Cross-reference an advisory against exact running versions, components, and configurations.
- Catalog credentials by issuer, consumer, permission scope, and revocation mechanism.
- Execute planned rotations while proving the new credential is actually in use.
- Distinguish scheduled rotation from incident response when exposure or unauthorized use is suspected.
- Preserve required evidence, contain blast radius, and recover from a trustworthy state.
- Set criteria to close incidents and re-enable automation.

You should understand `Application`, `ApplicationSet`, `AppProject`, manual and automated sync, Kubernetes Secrets, `ServiceAccount`, and RBAC. In this lesson, **credential** means a token, password, private key, certificate with private key, or equivalent authentication material. **Issuer** is what issues or governs credential validity; **consumer** is the process actually using that credential.

An `AppProject` or sound RBAC policy is a blast-radius reduction layer. It does not replace patching vulnerable components, protecting Git, and governing credentials at their issuers.

## 2. Organizing the handling lifecycle

Maintain two connected workflows:

| Workflow | Inputs | Required outcomes |
|---|---|---|
| Vulnerability management | Advisories, dependency alerts, image scan results | Evidence-backed impact assessment, patch, or owned temporary mitigation |
| Access management | Expiring credentials, personnel changes, role changes, suspected leaks | New credential works within scope; old credential invalidated per issuer mechanics |

If evidence of unauthorized use appears, open an incident response workflow to coordinate both. Upgrading software alone does not remove permissions an attacker may already have acquired. Rotating a token alone does not remove the vulnerable component or misconfiguration that leaked it.

~~~mermaid
flowchart TD
    A[Advisory or anomaly signal] --> B[Cross-reference assets and evidence]
    B --> C{Signs of compromise?}
    C -->|None found| D[Patch or rotate as planned]
    C -->|Yes or significant suspicion| E[Coordinate incident and contain impact]
    E --> F[Revoke exposed access and remove root cause]
    D --> G[Verify with fresh operation]
    F --> G
    G --> H[Phased recovery and monitoring]
    H --> I[Close work with evidence]
~~~

Assigning roles before an incident prevents ownership gaps. For example, the platform team manages the Argo CD installation; the Kubernetes team manages cluster access identities; the Git admin team manages repo permissions; the identity team manages SSO; application teams assess workload changes. During a live incident, designate an incident coordinator and a timeline scribe, even when one person covers multiple roles.

## 3. Preparing a cross-referenceable asset inventory

A single line saying "Argo CD runs version X" is rarely enough. An installation may include `repo-server`, API server, `application-controller`, `ApplicationSet` controller, Dex, Redis, Config Management Plugins, and extra tools. Image Updater or installation-managing operators also have their own lifecycles.

Recommended inventory fields:

| Field | Illustrative example | Purpose |
|---|---|---|
| Instance identifier | `delivery-prod-region-a` | Pinpoint exact installation |
| Management cluster and namespace | Verified admin context, namespace `argocd` | Avoid acting on wrong target |
| Component and container | `repo-server`, plugin sidecar | Identify exploitation path |
| Configured image | Repository, tag, or digest | Cross-check declared source |
| Running image | `imageID` of running container | Detect drift between declaration and runtime |
| Software version | Verified version or build | Match against affected range |
| Install method | Helm, manifests, operator; config version | Pick right upgrade path |
| Permissions and connectivity | Readable Git, writable clusters, egress paths | Estimate blast radius |
| Owner | Responsible person and on-call channel | Route work to right owner |
| Collection timestamp | UTC and evidence source | Avoid acting on stale data |

Do not equate Helm chart versions with Argo CD versions. Do not infer running images solely from Deployment tags; during incomplete rollouts, multiple versions can coexist. With custom-built images, also track added tools and sidecars.

The commands below read only selected fields, for environments you have permission to observe. Replace context and namespace with verified values:

~~~bash
kubectl --context delivery-admin -n argocd get pods \
  -o 'custom-columns=POD:.metadata.name,CONTAINERS:.spec.containers[*].name,IMAGES:.spec.containers[*].image,IMAGE_IDS:.status.containerStatuses[*].imageID'

kubectl --context delivery-admin -n argocd get deployments,statefulsets \
  -o 'custom-columns=KIND:.kind,NAME:.metadata.name,IMAGES:.spec.template.spec.containers[*].image'
~~~

This output prints no Secret contents, yet still contains internal infrastructure details. Store only within permitted boundaries. It also does not confirm versions of binaries added via volumes or init containers; that requires extra evidence from packaging pipelines.

## 4. Receiving and triaging advisories

### 4.1. Choosing sources and intake owners

Use [Argo CD GitHub Security Advisories](https://github.com/argoproj/argo-cd/security/advisories) as the primary source for project-published advisories. Also track advisories for separately deployed components such as Kubernetes, Dex, Redis, plugins, Image Updater, and identity providers.

[Argo CD Security Policy](https://github.com/argoproj/argo-cd/blob/master/SECURITY.md) describes support policy and vulnerability reporting. At the time referenced for this lesson, the project stated support for the three most recent minor releases; policies can change, so re-check when handling advisories. Older branches may receive patches only on a best-effort basis. Scanner findings must be verified for exploitability in the Argo CD context, especially for bundled image dependencies.

Create a tracking ticket whenever a new advisory or update arrives. Record publication date, update date, and when the team received it. Every item must have an assignee, next review time, and escalation path to incident on-call if new evidence emerges.

### 4.2. Assessing applicability

Do not judge solely by Critical/High severity. For each instance, walk through these questions:

1. Does the component named in the advisory exist and run here?
2. Is the version or build within the affected range, accounting for vendor backports if any?
3. Are the features and configs required for the exploit path enabled?
4. Who can reach that path: unauthenticated users, authenticated accounts, repo editors, or internal plugins?
5. If exploited, which credentials can the process read and which clusters can it impact?
6. Is there evidence of unauthorized activity, or only potential exposure?

Conclusions should use clear statuses: **investigating**, **affected**, **confirmed not affected with evidence**, **temporarily mitigated**, or **remediated and verified**. "No anomalous logs seen" is usually only enough to say undetected, especially when logging is incomplete or retention is short.

Example team-designed assessment ticket:

~~~yaml
trackingId: SEC-DELIVERY-EXAMPLE
advisoryUrl: "URL of official advisory"
instance: delivery-prod-region-a
component: repo-server
observedVersion: "verified version"
observedImageDigest: "collected digest"
applicability: investigating
prerequisites:
  featureEnabled: unknown
  reachableByUntrustedSource: unknown
owner: platform-oncall
nextReviewAt: "UTC timestamp"
evidenceRefs:
  - "inventory evidence ID"
  - "sanitized config ID"
~~~

This is a work tracking record, not an Argo CD Custom Resource. Never include tokens, private keys, Secret contents, or URLs containing passwords in the record.

An example showing why advisory updates matter is [GHSA-jj8j-82j2-7ph7](https://github.com/argoproj/argo-cd/security/advisories/GHSA-jj8j-82j2-7ph7), published on 2026-11-20, describing a Secret data masking bypass noted as an incomplete fix for a prior vulnerability. This lesson does not use that ID to infer your system's version. When responding, read `affected versions`, `patched versions`, and conditions directly in the active advisory; never assume patching once covers every variant.

## 5. From impact conclusion to a verifiable patch

Proposed six-gate patching workflow:

| Gate | Action | Evidence to proceed |
|---|---|---|
| Target selection | Pick version containing fix for right branch | Corresponding advisory and release |
| Source verification | Verify artifacts, images, signatures, or provenance | Digest and provenance verification results |
| Change assessment | Read upgrade guide, configs, CRDs, and plugin compatibility | List of required changes |
| Narrow testing | Test on a representative non-prod instance | Git read, render, compare, and canary sync pass |
| Rollout | Update via the installation's owning mechanism | Rollout complete, config verified |
| Post-patch check | Inspect all replicas and affected behavior | No legacy components remain in target scope |

[Argo CD Upgrading Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/) requires reading inter-version changes and recommends applying matching manifests rather than just swapping image tags. For Helm or operator-managed installs, update through that owning source so changes are not overwritten. Read intermediate minor steps if crossing multiple minor releases.

[Signed release assets docs](https://argo-cd.readthedocs.io/en/stable/operator-manual/signed-release-assets/) describe checking image signatures and provenance. When applying, follow release-matched instructions, bind expected release identities, and verify the exact digest being deployed. A valid signature for another artifact does not prove the running artifact is genuine.

If immediate patching is impossible, take workarounds from the advisory and validate against your exact config. Record owner, scope, expiration, and verification tests. For instance, restricting input to the affected component may reduce reachability; claiming risk reduction requires evidence that all equivalent paths were reviewed.

Do not use "disable TLS verification" to fix connection errors during patching. Do not mark remediation complete merely because scanners stop alerting if runtime versions or mitigations were never verified. If forced to roll back to a vulnerable version due to compatibility issues, reopen the risk item and maintain temporary controls.

## 6. Map credentials before rotating

Credential inventories contain no secret values. They should hold issuer ID, permission scope, expiration, consumers, config provisioning location, reload method, and who can revoke.

| Group | Typical consumer | Where to find validity control | Separation points |
|---|---|---|---|
| Git read | Argo CD fetching sources | Git hosting, deploy keys, app installations, or token issuer | Source read rights differ from config write rights |
| Git write | CI or Image Updater | Git hosting and bot identity | Can alter desired state |
| Registry read | Image checker or `kubelet` | Registry, cloud IAM, token issuer | Updater credential is not automatically workload `imagePullSecret` |
| Cluster | Controller or API server per function | Kubernetes RBAC, token/cert issuer, or cloud IAM | Deleting cluster registration does not revoke all rights on target cluster |
| Argo CD API | Bots or human operators | Accounts or project roles in Argo CD | Revoke exact token and identity type |
| SSO/Dex | Users and auth components | IdP, client configs, sessions, or related tokens | Client secrets and user sessions have different lifecycles |
| Webhooks | Webhook senders and receivers | Auth config on both ends | Rotating one end early can break event verification |
| Signing or decryption keys | CI, plugins, secret operators | KMS, key vaults, key-management systems | Trusted public key is not the exposed private key |

Argo CD supports multiple cluster-access configs including bearer tokens, IAM configs, and exec providers; see [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters). Choose a mechanism supported by your running version and image. If using an exec provider, the required binary must exist inside the image.

[Kubernetes recommends time-bound ServiceAccount tokens](https://kubernetes.io/docs/concepts/security/service-accounts/) where appropriate. However, copying a short-lived token into `bearerToken` does not create a token-renewal mechanism. Specify which process renews, when it reloads, and how failures are detected.

To gauge impact if a management namespace is compromised, examine indirect permissions too. Anyone able to create or edit Pods can access credentials used by those Pods even without direct Secret read rights. Secret `list` can also return Secret contents; viewing metadata via a column-selected CLI command does not create a metadata-only RBAC permission. [Kubernetes Secret good practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) explains these access paths.

## 7. Scheduled rotation: verified cutover from A to B

Call the active credential **A** and the new credential **B**. The workflow below assumes the issuer supports a controlled overlap window, there is no sign A is exposed, and consumers remain trustworthy. If the issuer permits only one active credential, plan a maintenance window or switching mechanism upfront.

### Step 1: Identify scope and recovery path

List all consumers of A: Argo CD instances, CI jobs, updaters, test apps, and infrequent tasks. Check whether multiple repos share a credential template or multiple clusters share an identity.

Confirm beforehand who can issue B if A expires, and how to update configurations if Argo CD can no longer read its repo. Emergency admin access must have an independent, controlled, and logged path. Never depend entirely on the very authentication path about to be changed.

### Step 2: Issue B with required scope

Issue at the issuer, choose an appropriate lifetime, and record the ID and expiration date in the tracking record. For a Git read bot, do not upgrade to write access just to pass a check. For a Git write identity, constrain repos, branches, and operations per platform capabilities.

If narrowing permissions simultaneously, note this as a permission change alongside credential rotation. That explains expected `403` responses due to reduced scope rather than mistaking them for a bad token string.

### Step 3: Verify B through an independent, scoped path

Test one required operation with B from a trusted environment. Do not pass B in command-line arguments, write it to logs, or paste it into tickets. Use an admin-approved secret-delivery mechanism and output only pass/fail and test ID.

For Git, read tests must touch the exact private repo. For registries, tests must reach the exact image repository. For clusters, verify identity and permitted operations within designed scope. Testing against a public endpoint does not prove B is valid.

### Step 4: Update the config source owning the credential

If Secrets are synced by an operator from a secret manager, change the value or version at that source and verify the operator updated the right object. If Secrets use encrypted Git config, follow the current encryption and deployment workflow. Editing live objects alone can be overwritten by the owning source.

Keep separate evidence for "source changed," "Secret changed," and "consumer loaded change." Those three milestones can happen at different times.

### Step 5: Reload at consumers via their actual mechanism

There is no universal restart action for all cases. Check whether the component reads Secrets directly, receives environment variables, reads files, or uses application caches.

For Secret-backed environment variables, Kubernetes does not update env vars in running containers when a Secret changes; containers need restarting per a suitable rollout process. A changed Secret file also does not prove the app re-read the value. See [Distribute credentials to Pods](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

For cached or renewable tokens, verify cache duration and refresh behavior per exact version docs. Do not confuse re-reading an expired token with requesting a new token. A TTL setting in config does not build renewal functionality at the issuer.

### Step 6: Prove a fresh request uses B

Design a test distinguishing fresh results from cached data while keeping impact small. For example:

| Consumer | Suggested test | Evidence to look for |
|---|---|---|
| Argo CD reading Git | Read a new non-sensitive canary commit | Fresh read/render result and Git audit if available |
| Git write bot | Make a harmless change in a designated test branch | Right identity, right permissions, blocked out of scope |
| Registry client | Fresh request to a private canary repository | Expected response and scrubbed auth logs |
| Argo CD managing cluster | Permitted canary action in a test namespace | Target API audit and canary result |
| Bot using Argo CD API | Fresh permitted read or action | Matching token ID or identity, RBAC-aligned result |

Previously cloned repos, cached node images, keep-alive connections, or UI pages showing stale data can create false confidence. If the provider does not log credential IDs in audits, design test timing and cutover so you have grounds to conclude; document evidence limitations explicitly if indistinguishable.

Refreshing an Application lets the controller spot source changes; with auto-sync enabled, that can trigger deployment. Therefore, Git canary tests require controlled sources and sync policies.

### Step 7: Revoke A at the issuer

Once in-scope consumers are using B, revoke A at the authority managing validity. Deleting copy A in Kubernetes removes only one storage spot. Copies leaked elsewhere stay usable as long as the issuer accepts them.

For time-bound tokens or issued sessions, trace access token, refresh token, and session lifecycles. Revoking an issuance mechanism does not always invalidate previously issued tokens immediately; know issuer and verifier behavior.

### Step 8: Negative test and close

From an authorized test environment, confirm A can no longer access designated resources. Do not print A while testing. Prefer adding evidence of revoked/deleted state at the issuer.

Distinguish outcomes:

- Network blocked: proves the network path is blocked, not that the issuer revoked A.
- `403`: may have authenticated without enough permissions; does not prove token invalidation.
- `401` or appropriate rejection: interpret according to active protocol and issuer.
- Test succeeding over an old connection: investigate caches, sessions, or still-valid child tokens.

If you lack permission to revoke A or one consumer has not switched, the ticket remains open. Record owner and remaining risk rather than closing with "Secret updated."

## 8. Applying to credential classes in Argo CD

### 8.1. Git credentials and write bots

Check both per-repo credentials and shared templates. If you rotate a template while a repo has its own credential, tests may still use the old one. Record exactly which repos were verified and which credential source is active.

Separate Argo CD source reads from CI/updater Git writes. When rotating write bots, check infrequent scheduled tasks and child-token creation if the bot uses a Git App. Installation rights and token-issuing credentials both need clear owners.

### 8.2. Argo CD API access tokens

Distinguish local account API tokens, project role tokens, and SSO sessions before revoking. They are not managed in the same place.

For example, the CLI deletes a local account token by **token ID**, not the secret string:

~~~bash
# Illustrative example: run in a trusted admin session after verifying
# account and ID in the change record.
argocd account delete-token --account delivery-bot token-id-A
~~~

This mutates token validity, not an observation command. Run only after confirming the right instance, account, and ID. See [argocd account delete-token reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_delete-token/).

Project role tokens are managed per project role; [Argo CD Security docs](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#authentication) describe revocation via corresponding JWT references. SSO tokens follow IdP mechanisms. Do not change one local password and assume all API tokens and SSO sessions are invalidated.

### 8.3. Cluster credentials

Separate the two sides: connection config held by Argo CD and the identity trusted by the target cluster. Revoking or narrowing rights must happen on the target side—such as RBAC or IAM—per actual mechanics.

Do not blindly run a bulk delete on a shared ServiceAccount or ClusterRole across clusters. That identity may serve multiple apps; doing so can break all reconciliation. Inspect bindings, resource scope, and consumers before acting.

### 8.4. Certificates, webhooks, and cryptographic keys

Certificate rotation requires checking trust chains, endpoint names, expirations, and verifying sides. Adding a new CA to a trust store does not rotate the serving cert; rotating the cert does not guarantee all clients trust the new CA yet.

For webhooks, coordinate both ends and verify freshly authenticated events. For signing or decryption keys, identify what was signed/encrypted with the old key, who holds copies, and what historical data needs handling. Rotating an encryption key does not rotate an exposed app password. Suspected private-key theft must follow incident response rather than extending old key trust windows as in routine rotation.

## 9. When compromise is suspected: change priorities

Scheduled rotation prioritizes controlled transition. When evidence shows a token is being abused, delaying revocation to finish testing B can prolong damage. The coordinator must choose appropriate containment, including accepting temporary delivery pauses.

Recommended sequence:

1. **Open incident and establish initial scope.** Record known facts, hypotheses, confidence levels, owners, and coordinating systems.
2. **Preserve minimal evidence alongside containment.** Capture credential IDs, timestamps, commits/digests, request IDs, and key events from trusted sources. Never wait for perfect collection before revoking an actively abused token.
3. **Block unauthorized use.** Revoke at the issuer and restrict relevant permissions or network paths; each action has an expected scope and impact.
4. **Identify and eradicate root cause.** Patch flaws, fix CI workflows, replace compromised images or environments, and remove persistence mechanisms.
5. **Re-issue access to trustworthy components.** Do not deliver new credentials into a Pod, runner, or plugin that an attacker may still control.
6. **Recover in phases and monitor.** Re-enable only once config sources, identities, and recovery tests meet preset criteria.

If the Argo CD control plane itself is suspected compromised, data from its UI or logs may be untrustworthy. Cross-check Git hosting audits, Kubernetes audits, and provider telemetry from independent admin paths. Inspect all credentials the compromised component could read, not just the one appearing in the alert.

When a secret hits Git, [GitHub guides prioritizing revocation or rotation](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository) before considering history cleanup. Removing commits from branch tips does not invalidate copied tokens. Rewriting history also impacts clones and commit SHAs, so coordinate separately.

## 10. Contain blast radius at the right control layer

GitOps systems often have multiple writers. Each layer needs its own decision:

| Layer | Question during isolation | Do not infer |
|---|---|---|
| Git and artifacts | Who can still write repos or publish images? | Turning off sync does not revoke Git write rights |
| CI and Image Updater | Which jobs or bots can still produce changes? | Stopping one job does not stop all writers |
| `ApplicationSet` | Which Applications can the controller recreate or edit? | Manual edits to child Applications will stick |
| Auto-sync | Which changes can the controller still apply automatically? | Turning off auto-sync cancels an active operation |
| Active operations | Which applies, prunes, or hooks are running now? | Terminating an operation reverses changes already applied |
| Kubernetes and cloud APIs | Which identities can still write directly? | `AppProject` blocks principals holding direct API rights |

[Automated sync docs](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) note that Applications managed by `ApplicationSet` must be handled through that managing mechanism when altering auto-sync. During an incident, check both the effective state afterward and whether the controller overwrites it.

Choose the narrowest scope sufficient to block the identified harm path without missing equivalent rights. For example, blocking public ingress is insufficient if a stolen credential can call APIs over internal networks. Conversely, blocking all controller egress may halt reconciliation across many clusters; record impacts and recovery steps.

Do not delete `Application` or `ApplicationSet` objects to "pause" without analyzing deletion lifecycles and finalizers. Deletion can wipe the very resources the team is trying to protect.

## 11. Collect evidence without creating new leaks

Useful evidence connects **who, using which identity, did what, when, on which resource, and with what outcome**. Record times in UTC or explicit timezones; never merge logs with skewed clocks without noting offsets.

Recommended team sources:

| Source | Facts to preserve | Limitations |
|---|---|---|
| Git hosting | Actor, token/app ID if available, commits, permission edits, pushes | Commit author is not always the pushing identity |
| Argo CD | Application, project, operation, revision, config changes | May lack data or be tampered with if control plane compromised |
| Kubernetes audit | User, verb, resource, namespace, request UID, response code | Only events logged by active policy/backend |
| Registry | Repository, digest, push/pull ops, principal | Cached images may generate no new pull |
| IdP or cloud IAM | Sessions, token grants, permission edits, revocations, principals | Token validity mechanics depend on the service |
| CI and runners | Workflow, run, actor, artifact ID, environment changes | Logs or artifacts may contain leaked secrets |

Use reference IDs pointing to controlled evidence stores. Never copy raw credentials into tickets "for the record." If raw evidence contains secrets, store originals under team protection and share scrubbed versions for routine coordination. Record collector, source, timestamp, and integrity checks.

In Kubernetes auditing, `Metadata` level records request metadata without request/response bodies; rules match on first match. The snippet below shows a Secret rule that must appear before broader, more detailed rules:

~~~yaml
# Partial audit policy managed by control-plane admins.
# This is not a workload manifest to kubectl apply.
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    resources:
      - group: ""
        resources: ["secrets"]
  # Merge remaining system rules after reviewing required log detail.
~~~

Configure policies and backends to fit cluster operations; YAML in docs does not turn auditing on. It also cannot recover unrecorded past logs. See [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

Do not assume all logs safely mask data. Proxies, CI scripts, plugins, and support logs may follow different rules. Avoid turning on system-wide debug and pasting full logs into chat. Query by time window, component, and request ID, and inspect excerpts before sharing.

## 12. Recover from a trustworthy state

Three prerequisites before re-enabling automation:

**Configuration sources are verified.** Repos, branches, write permissions, `Application`/`ApplicationSet` configs, and deployed artifacts are all checked. A commit that "looks like the old one" is insufficient if external dependencies or image tags can still drift. Also inspect changes to permission configs, webhooks, bots, and Application generators.

**Execution environments are cleaned or rebuilt per incident assessment.** Compromised components must not receive new credentials. Restarting the same image and volume is insufficient to conclude persistence was removed. If replacing images, verify trusted artifacts and startup configs before restoring permissions.

**Access rights are verified.** New credentials perform required operations, old credentials are handled at issuers, and out-of-scope access is denied. If old token/session windows remain open, document controls bounding those windows.

Next, recover in a planned order:

1. Pick a low-dependency canary Application with clear functional checks.
2. Fetch Git sources freshly, render, and review changes in a sensitive-data-controlled environment.
3. Confirm revisions to apply, possible prune/hook actions, and any leftover operations.
4. Apply the canary change via a trusted admin path.
5. Verify Kubernetes outcomes and application behavior.
6. Re-enable in waves while watching auth errors, write activity, and unexpected diffs.
7. Remove temporary controls item by item, recording owners and results.

Example status check in Bash:

~~~bash
kubectl --context delivery-admin -n argocd get applications.argoproj.io catalog-canary \
  -o 'custom-columns=APP:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status,REVISION:.status.sync.revision,REVISIONS:.status.sync.revisions,OP_PHASE:.status.operationState.phase'
~~~

`OP_PHASE` is the reported operation phase, which may belong to an earlier run; verify timestamps and revisions of the evaluated operation. `Synced` and `Healthy` support recovery checks, yet do not prove the app was untouched or business logic works. App teams must confirm via their own tests.

If Git still holds harmful config, enabling auto-sync can re-apply it. Fix desired state and write paths before re-enabling. On rollbacks, check migration, hook, and data impacts; restoring old manifests does not automatically undo side effects outside Kubernetes.

Backups are also sensitive assets. [Argo CD Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/) describes export/import of installation data. When used in incidents, protect backups and re-verify configs, permissions, and credentials post-restore. Old snapshots may contain revoked credentials or untrusted configs; re-provision from trusted sources rather than treating a successful restore as case closed.

## 13. Sample scenario: Git write token leaked in a CI artifact

An operations team has the following setup:

- Argo CD reads repo `delivery-config` using a read-only credential.
- A CI bot holds a token with write access to the app config branch.
- Application `catalog-prod` tracks that branch with auto-sync enabled.
- A workflow artifact accidentally captures the write bot's token.

This is a simulated scenario. Commit labels `C17`, `C18` only explain the timeline, not real SHAs for running commands.

| Illustrative timestamp | Fact | Team decision |
|---|---|---|
| 09:00 UTC | Alert flags artifact containing token | Open incident; log artifact ID and credential ID without copying token |
| 09:03 UTC | Git audit shows unexpected push by bot creating `C18` | Treat token as actively used; revoke at Git hosting |
| 09:05 UTC | `C18` modifies application image | Restrict writers and sync for affected scope; inspect live operations |
| 09:08 UTC | Some workloads may already run new image | Extend assessment down to cluster/runtime, not just Git |
| 09:12 UTC | Identified how token entered artifact | Fix workflow and inspect runners before issuing new token |
| Recovery phase | Commits and artifacts reconciled | Apply trusted config via canary, verify runtime, then reopen in waves |

Timestamps illustrate information discovery order, not SLAs for all incidents. Revocation and containment may need to happen simultaneously, ahead of detailed investigation.

Points to verify in this scenario:

- The leaked token is the bot's write token; rotating Argo CD's read-only credential does not address the exposed write privilege.
- Revoking the token blocks further access per issuer semantics, yet does not delete commit `C18` or replace already-deployed workloads.
- Removing the artifact from user downloads does not prove nobody kept a copy.
- If the changed image ran, assess its runtime permissions and any app credentials it could reach.
- Delivering new token B to an uncleaned runner can immediately leak B as well.
- Re-enabling auto-sync while the branch still points to `C18` can re-apply the harmful change.

A sample recovery summary might state: "Token A was revoked at Git hosting; bot moved to B in an inspected environment; config branch fixed; canary and in-scope workload groups run verified artifacts; no unexpected writes observed within the monitoring window." Where logs are missing, state the exact gap instead of claiming zero unauthorized access absolutely.

## 14. Practice drills without causing real incidents

### Exercise A: Advisory tabletop

Pick an official advisory and a synthetic inventory of three instances: one inside the affected range, one with the prerequisite feature disabled, and one lacking version evidence.

Fill out an assessment ticket for each instance, recording conclusion and missing evidence. Propose patch or workaround, owner, next review time, and post-deployment verification. Never run exploit payloads against live systems.

Good results distinguish "confirmed not affected" from "unknown." If relying on a disabled feature, identify where effective config is checked and how it could be re-enabled.

### Exercise B: Rotating two test credentials

Use a private test repo with no real data, a canary Application isolated from production, and two least-privilege test credentials A/B. Never reuse production tokens.

Execute:

1. Record consumer inventory and confirm A is active on the test repo.
2. Issue B and verify repo read via a trusted path.
3. Update via the config-owning source; monitor delivery to the consumer.
4. Push a harmless canary change to force a fresh read.
5. Verify the consumer reads the change using B per evidence design.
6. Revoke A at the issuer; confirm A is denied.
7. Record results using IDs and statuses only, putting no secret values into reports.

Halt the exercise if you notice the wrong context was used or any link to production sources exists. Cleanup of test resources must follow created scope and understood deletion lifecycles.

### Exercise C: Switching from rotation to incident response

In a tabletop exercise, the facilitator injects a new fact: "An unauthorized push occurred using A before B finished testing."

Learners must pivot the plan: consider revoking A immediately and accepting a change freeze, preserve minimal evidence, assess affected commits/workloads, and verify whether B's provisioning target remains trustworthy. Do not keep A active just to finish Exercise B sequentially.

A passing submission explains the trade-off between availability and leaving an unauthorized access path open, along with concrete conditions for recovery.

## 15. Metrics and closing incidents

Start with metrics tied to accountable owners:

| Metric | Operational question |
|---|---|
| Time from advisory receipt to triage | Does the team know which instances need action? |
| Remaining affected instances and reachability | Which backlog items need priority? |
| Overdue workarounds | Which temporary controls are being forgotten? |
| Credentials lacking clear owner or expiration | Who handles them when revocation is needed? |
| Rotations missing proof of B usage or A revocation | Which tasks are only half finished? |
| Time from confirmed leak to bounding related access | How fast can the team act at the issuer? |
| Drills with full recovery tests | Does the runbook work when primary access fails? |

Interpret auth errors in context. One `401` during a registry handshake is not enough to conclude token theft; a `403` after RBAC tightening may be expected behavior; `429` usually indicates rate limits. Alerts should link to data sources and investigation guides rather than treating every connectivity error as a security incident.

Before closing, the coordinator should confirm:

- Advisories have conclusions for all in-scope instances; unresolved items have owners and due dates.
- Affected credentials are classified, revoked, or bounded for remaining validity windows.
- Root causes or compromise paths are addressed per available evidence.
- Git, controller configs, permissions, and recovery artifacts are verified.
- Fresh tests and permission-boundary checks pass; apps meet recovery criteria.
- Any log gaps or unproven scope limitations are stated explicitly.
- Temporary controls are deliberately removed or handed to ongoing owners.
- Follow-up improvements have assignees and target completion dates.

Document lessons with concrete conditions. For example: "Workflow exported all env vars into artifacts; replaced with an allow-list of fields and pre-publish artifact checks" is clearer than "improve security." Do not blame whoever clicked the last button when permission design and workflows allowed mistakes to propagate.

## 16. Self-check questions

**1. The Secret in the Argo CD namespace changed, yet Git still reports successful access after A was revoked. Can we conclude B is in use?**

Not yet. Verify the actual active credential source, cached data, or active sessions, and trigger a fresh request to a private source. Check Git audits if available. Reading stale cached data is insufficient evidence.

**2. A new patched image is out and the canary works. Why must remaining replicas still be checked?**

Rollout may be incomplete, or sidecars/plugins may still hold the affected component. Remediation conclusions must cover the entire scope, including any config changes required by the fix.

**3. A Git write token leaked, yet Argo CD holds only a read-only Git credential. Can workloads be impacted?**

Yes. Anyone able to write to a tracked repo can alter desired state. Cluster propagation depends on tracked sources, sync policies, and other controls; check whether changes were actually applied.

**4. Is disabling auto-sync enough to isolate a suspected compromised installation?**

No. Check Git writers, CI/updaters, `ApplicationSet`, running operations, and direct API write rights. Each path can cause impact and requires its own decision and evidence.

**5. Upon discovering A is being abused, must we always wait for B to be ready before revoking A?**

No. Coordinators may need to revoke immediately and accept downtime to limit damage. Do not issue B into an untrusted environment; recover via an independent admin path after addressing root cause.

**6. Does restoring Argo CD config from a pre-incident snapshot restore full trustworthiness?**

Not automatically. Verify snapshots, permissions, credentials, source configs, and execution environments. Old credentials may be revoked or exposed; restored application data also does not replace fresh runtime verification.