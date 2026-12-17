# Do not elevate trust solely because a request comes from an authenticated account

In the `DEVSECOPS_PIPELINE_SECURITY` module, CI/CD pipelines receive requests from many actors: developers, maintainers, bots, webhooks, schedulers, and other workflows. A request may be sent using a valid account or valid token while its content remains dangerous, out of context, or attacker-controlled. Therefore, **authenticating the sender does not equate to trusting the code, data, or action that the request asks the pipeline to perform**.

An account with permission to open pull requests can submit malicious code inside a pull request. A maintainer can inadvertently run commands on data supplied by someone else. A bot issued a token can be compromised. A comment posted by a signed-in user can still contain strings causing injection. If a pipeline automatically elevates permissions just because an event came from a valid account, the boundary between identity and content disappears.

## 1. Distinguishing identity, permissions, and trust levels

When evaluating a request, separate at least four questions:

1. **Authentication:** How does the system verify which account or service sent the request?
2. **Authorization:** Which actions on which resources is that identity permitted to perform?
3. **Integrity and provenance:** Where do accompanying code and data come from, have they been altered, and are they bound to the right revision or run?
4. **Content trust and execution context:** In a job with what permissions, on which runner, and with which secrets can that data be executed or used?

A valid login session only provides evidence of identity at authentication time. It does not prove the account has not been compromised, the device is clean, tokens have not leaked, request content is safe, or the sender has authority to approve a specific release.

| Concept | What can be concluded | What cannot be self-concluded |
|---|---|---|
| Authenticated account | Platform accepted the account's credentials | All content submitted by the account is safe |
| User with repository write access | User can perform certain write operations per policy | User is allowed to read production secrets or deploy to production |
| Pull request created by maintainer | PR creator is a maintainer according to platform data | All commits in the pull request have been reviewed and approved |
| Comment from organization member | Commenter identity belongs to the organization | Comment content is a valid command to run shell or bypass security gates |
| Token issued by CI | Platform issued a token for a job | Code running in the job is safe or the token cannot be abused |
| Artifact downloaded from another workflow | Artifact has a specific download source | Artifact was created by a trusted workflow or was not substituted |

Permissions must be bound to specific actions and resources. A maintainer may be allowed to merge code without necessarily being allowed to self-approve production deployments. A bot may open dependency-update pull requests without needing release permissions. A user may request test runs without freely picking runners with internal access.

## 2. Request evaluation model before granting permissions

Do not assign a blanket "trusted user" label to every request from an account. Evaluate per event and per action. A request should only advance to a privileged job when all relevant conditions pass.

An evaluation model can include these factors:

- **Actor identity:** which user, bot, or service initiated the event; are credentials managed and valid?
- **Actor permissions:** is the actor allowed to open requests, edit code, merge, create tags, approve, or deploy?
- **Event source:** pull request, push, tag, comment, dispatch, schedule, or another workflow?
- **Code source:** repository, branch, commit SHA, tag, and corresponding protection state.
- **Data source:** who can control title, body, branch name, parameters, attachments, artifacts, or caches?
- **Control conditions:** which reviews, status checks, security gates, approvals, signatures, or policies passed?
- **Execution context:** on which runner does the job execute, with what permissions, and with what secret and network reach?

```mermaid
flowchart TD
    A[Receive event or request] --> B[Authenticate identity and source]
    B --> C{Actor authorized to request action?}
    C -- No --> X[Reject and log audit]
    C -- Yes --> D[Classify data and revision]
    D --> E{Inputs pass validation?}
    E -- No --> X
    E -- Yes --> F[Select job and runner by trust level]
    F --> G[Grant least privilege per job]
    G --> H{Requires privilege or production?}
    H -- Yes --> I[Check gates and independent approval]
    H -- No --> J[Execute within limited scope]
    I --> K{Approved?}
    K -- No --> X
    K -- Yes --> J
    J --> L[Inspect outputs and log audit]
```

This diagram emphasizes that authentication is one step in evaluation. Even when identity is valid and authorized to make a request, the pipeline must still classify content, verify revisions, pick the execution environment, and scope permissions to the task.

## 3. Why valid accounts can still send untrusted requests

Several situations cause requests from valid accounts to remain unsafe:

**Account compromise.** Attackers can use valid sessions, tokens, or credentials to open pull requests, create tags, post comments, or trigger workflows. Logs record a legitimate identity, yet the actual intent is not the account owner's.

**Authorized user with potentially harmful input.** Contributors permitted to open pull requests can submit test code aimed at reading environment variables, tampering with caches, or exfiltrating data. Permission to open a pull request does not include permission to use pipeline secrets.

**Bot with permissions broader than its task.** A dependency-updating bot may only need to create pull requests. If the bot's token has repository write, tag creation, and package registry access, a bot compromise can impact releases.

**Content controlled by others.** A maintainer might trigger a workflow via a comment or parameter authored by a contributor. The triggering actor and the actor controlling the data are not necessarily the same person.

**Valid request in the wrong context.** Someone authorized to run test workflows might accidentally pick a production environment if the pipeline accepts free-form environment names. Having trigger permission does not equate to permission to choose any deployment target.

**State changed after review.** A pull request can receive additional commits after being reviewed. If approvals are no longer tied to the exact revision, the pipeline could run unreviewed code under previously granted conditions.

Therefore, do not use account name, organization membership, or login status as the sole signal to decide a job's privilege level.

## 4. Classifying events and accompanying data

Each event type has distinct characteristics regarding actors, data, and controllability. Configurations must select appropriate jobs and permissions per type.

| Event | Data to treat as untrusted | Appropriate handling |
|---|---|---|
| Pull request from fork | Source code, title, body, branch name, commits, changed files | Run checks with least privilege, no release secrets, use isolated runner |
| Internal pull request | Contributor-controlled code and parameters; mutable state | Enforce reviews and status checks; do not grant secrets by default solely due to org membership |
| Push to protected branch | Commit passed policy yet code may still carry bugs or risky behavior | Run trusted build with needed permissions; separate publish/deploy and verify outputs |
| Tag or release creation | Tag, release metadata, tagged commit, and creator | Protect tag creation rights; verify tag points to an allowed commit following process |
| Workflow dispatch | Manual inputs, chosen ref, initiator | Check action rights, ref and input allowlists; protect privileged environments |
| Issue/PR comment | Comment text, commands, arguments, or paths | Parse strictly per allowed syntax; verify dedicated command rights; do not pass directly to shell |
| Schedule | Checked-out revision and workflow state at runtime | Run only on defined ref; keep least privilege and inspect config changes |
| External webhook | Payload, headers, IDs, and sender-generated fields | Verify signature, prevent replay, validate schema and per-action authorization |
| Workflow completion | Metadata and artifacts from prior workflow | Verify source workflow, run ID, repository, ref, commit, and digest before use |

An event coming from the official CI system can still carry user-controlled data. The platform guarantees event origin and identity according to its mechanisms; applications must still determine which fields users can edit and how to handle them.

## 5. Controlling pull requests and privileged workflows

Pull requests exemplify the difference between sender identity and code trustworthiness. A contributor with a valid account can propose changes, yet code in the pull request has not been approved to run with secrets or release rights.

Secure designs typically separate two kinds of work:

- **Pull request validation:** check out the revision under test, run tests and analysis in an isolated runner; read-only token if needed; no production secrets, registry write rights, or deploy rights.
- **Trusted build/release:** run only on merged revisions or protected release tags; generate artifacts, SBOMs, and provenance; use short-lived identities to publish after gates pass.

Do not combine pull request code testing with privileged release steps in the same job. If build results must be reused, store artifacts per run and verify provenance, commit SHA, and digest before consumption by trusted jobs.

### Caution with `pull_request_target`

In GitHub Actions, `pull_request_target` runs the workflow in the base branch context and can receive repository tokens or secrets per configuration. This event is useful for controlled metadata operations like labeling or commenting on pull requests. However, if the workflow checks out code from the pull request branch and runs its scripts, actions, or build commands, untrusted code can run in a high-privilege job.

If using `pull_request_target`:

1. Perform only minimal required metadata operations.
2. Do not check out and execute code from the pull request head in jobs with secrets or write tokens.
3. Do not run scripts, actions, or build configurations taken from the pull request.
4. Check the requester and required permissions before writing comments, labels, or metadata changes.
5. If testing pull request code is needed, move to a `pull_request` workflow with low privileges and dedicated runners.

Similarly, workflows triggered by `workflow_run` can run in a higher-trust context than the prior workflow. Artifacts or outputs generated by the prior workflow must still be treated as untrusted data until verifying the exact repository, workflow, run ID, ref, commit SHA, and digest. Do not automatically execute scripts or binaries downloaded from artifacts simply because the source workflow succeeded.

## 6. Handling manual inputs, comments, and webhooks

Manual inputs are typically submitted by signed-in users, yet their values remain untrusted input data. A workflow dispatch may be initiated by a maintainer, yet parameters like `environment`, `ref`, `package`, `command`, or `target` still require validation.

Use allowlists for values with finite options. For example, environment can only be `staging` or `production`; service names must match configured services; refs must be permitted branches or tags. Reject invalid values instead of automatically normalizing them in ways that could change meaning.

For comment commands, separate two steps: verify the sender has permission to request the specific action, and parse the comment content against a restricted syntax. Someone permitted to comment does not necessarily have permission to run deployment commands. Do not use simple `contains()` checks or loose string matching to recognize sensitive commands; avoid quoted text or discussion content accidentally triggering actions.

For webhooks, verify the signature over the exact raw request body per provider specifications, check timestamps or anti-replay mechanisms if present, and validate schemas before processing. A signature proves the payload came from a party holding the webhook signing secret and was unaltered in transit; it does not prove every field in the payload is safe or the sender is authorized for every action. Authorization and content checks remain necessary.

### Example: passing comment data via environment variable

Unsafe example:

```yaml
- name: Run requested task
  run: ./ci/task.sh "${{ github.event.comment.body }}"
```

Comments can contain characters altering shell syntax or script arguments. A safer approach is placing data in an environment variable and letting the program parse according to defined syntax:

```yaml
- name: Parse requested task
  env:
    COMMENT_BODY: ${{ github.event.comment.body }}
  run: ./ci/parse-task.sh
```

Environment variables reduce direct interpolation risks into shell code, but do not inherently validate permissions or command validity. `parse-task.sh` must still accept an explicit set of commands, inspect each argument, and reject inputs outside the schema. The job must also hold the lowest permissions appropriate for allowed actions.

## 7. Binding approvals to exact revisions and exact actions

Approval is a scoped decision. Approval for a pull request, release, or deployment only has meaning when identifying the exact approved content and action.

For pull requests, approvals must bind to specific revisions. If new commits arrive after review, require re-verification per repository policy. Do not treat past approvals as indefinite consent for subsequent content.

For releases, verify the tag points to a commit authorized for release, mandatory checks belong to that exact commit, and artifacts were built from the corresponding revision. If tags can be moved, protect tag creation/edit permissions and record both commit SHA and artifact digest.

For production deployments, distinguish:

- Who can trigger the workflow.
- Who can approve the deployment.
- Which machine identity receives deployment rights.
- Who can modify environment policies or approver lists.

A single entity should not be able to modify content, self-approve, and self-deploy without independent controls on sensitive environments. Approvals should confirm a specific artifact by digest, a specific target environment, and a specific change. If the artifact or target changes after approval, re-evaluate.

## 8. Grant permissions after evaluation, not before and hoping it stays safe

A common design mistake is granting broad tokens or secrets to a workflow and relying on `if` conditions in later steps to prevent usage. Code might run before checks, actions might access environment variables, or a misconfigured step might expose credentials.

Better design includes:

1. Setting workflow default permissions as low as possible.
2. Enabling additional permissions only in jobs that need them.
3. Placing run conditions at the job level so privileged jobs never launch on inappropriate events.
4. Injecting secrets into environments/jobs only after conditions and approvals are satisfied.
5. Using short-lived, resource-scoped credentials and revoking them upon completion.
6. Separating runners and workspaces by trust level; never reusing data written by untrusted jobs.
7. Logging authorization decisions and actual actions.

Job-level conditions are an important control layer, yet they do not replace platform policies. Branch protection, environment protection, OIDC trust policies, and registry permissions must be configured at their authoritative sources. When conditions are duplicated across layers, ensure consistency and eliminate side trigger paths bypassing primary controls.

## 9. Illustrative scenario: maintainer triggers workflow from external request

Suppose a contributor opens a pull request and comments "deploy staging". A maintainer logs in legitimately and wants to use workflow dispatch or a comment command to request deploying a test build.

An insecure design treats the maintainer's trigger as sufficient to run a script fetching the branch name from the pull request, checking out that code, reading secrets, and deploying. In this chain, the triggerer is a maintainer, yet the code content and branch name remain contributor-controlled. The job could run unvetted code with deployment privileges.

A safer design performs these steps:

1. Workflow verifies the maintainer's identity and confirms they hold permission to request staging deployment per policy.
2. Comment or input is parsed against a fixed schema; accepting only action `deploy-staging` and a valid pull request identifier.
3. Pipeline retrieves metadata from a trusted API, determining the repository and exact commit SHA; never passing arbitrary branch strings into shell commands.
4. Pull request code is built/tested in an isolated runner without deployment secrets.
5. Artifacts are produced and stored by digest; check results bind to commit SHA and run ID.
6. The deployment job receives only the verified artifact, using a dedicated staging identity and narrowly scoped update rights.
7. If a transition to production is requested, it must pass independent production gates and approvals.
8. Logs record requester, commit, digest, environment, approver, and deploying machine identity.

In this scenario, the maintainer is authenticated and may be authorized to request an action. Yet code, parameters, and artifacts are still evaluated by origin, integrity, and policy before being used in a privileged context.

## 10. Recording and auditing trust decisions

For incident investigation, records must show why a request was accepted and which permissions were granted. Logs should correlate:

- Event ID, event type, timestamp, and sender source.
- Actor identity, credential type, or authentication mechanism at metadata level.
- Repository, ref, commit SHA, tag, and protection status.
- Workflow file/revision, job ID, run ID, and runner identity.
- Validated inputs and authorization decisions; avoid logging secrets or unnecessary sensitive data.
- Token/role permissions, secret references, and credential validity windows.
- Security gates, scan results, approvals, approvers, and exception justifications.
- Artifact digest, provenance, SBOM, and target registry.
- Environment, deployment identity, outcome, and deployment timestamp.

Logs must be stored where jobs cannot arbitrarily edit or delete them. Do not write token values, secrets, or sensitive payloads to audit logs. Record secret reference names, accessing identities, timestamps, and outcomes to aid investigation without exposing credentials.

When detecting suspicious requests, preserve event IDs, run IDs, commit SHAs, digests, and relevant logs. Revoke potentially compromised tokens or sessions, pause privileged triggers if needed, inspect created artifacts, and identify environments that received deployments. Do not rely solely on account names in logs to conclude the account owner performed the action.

## 11. Mistakes to avoid

| Mistake | Risk | Control measure |
|---|---|---|
| Trusting every request from org members | Internal accounts can be compromised or submit harmful data | Evaluate each event, permission, and content separately |
| Substituting sender rights for action rights | Maintainers may trigger functions beyond permitted scope | Authorize by action, resource, and environment |
| Pull requests running with secrets | Unapproved code can read or exfiltrate credentials | PR jobs without secrets, low privileges, and isolated runners |
| `pull_request_target` checking out and running PR code | PR code runs in high-privilege context | Manipulate metadata only; test code in low-privilege workflows |
| Privileged workflow executing another workflow's artifact | Untrusted artifacts may execute with elevated privileges | Verify source, run ID, commit, digest; never run unverified code directly |
| Using comments as shell commands | Comment content can cause injection | Parse allowlist syntax, pass via environment variables, and verify permissions |
| Trusting user-entered tag or branch names | References can move or contain invalid data | Map to permitted refs and record immutable commit SHAs |
| Approvals not bound to revisions | Code modified post-review can still be released | Require re-review on revision changes; verify SHA before build/deploy |
| Granting secrets at workflow level | Unnecessary jobs can access secrets | Scope secrets per job/environment and use short-lived credentials |
| Logging actor without inputs and revisions | Hard to tell what content was actually processed | Log event, run, commit, digest, and policy decisions |

## 12. Checklist before elevating privileges for a request

- [ ] Actor identity is authenticated by an appropriate mechanism and is traceable.
- [ ] Actor is authorized for the exact action and resource, not merely holding a valid account.
- [ ] Event type and trigger source are clearly classified.
- [ ] User-controlled content such as title, body, branch, tag, comment, and dispatch inputs are treated as untrusted data.
- [ ] Repository, ref, and commit SHA are identified; approvals bind to the exact revision.
- [ ] Jobs running untrusted code receive no release secrets, registry write rights, or production rights.
- [ ] Runners, workspaces, and caches are separated by trust level.
- [ ] Actions, reusable workflows, dependencies, and artifacts have verifiable origins/identifiers.
- [ ] `pull_request_target`, `workflow_run`, and indirect triggers have had privilege paths reviewed.
- [ ] Inputs are checked for schema, allowlists, and semantics prior to use in commands or resource selection.
- [ ] Secrets and tokens are issued only after appropriate conditions and approvals pass.
- [ ] Security gates, provenance, and digests are verified before publishing/deploying.
- [ ] Initiators, approvers, and machine identities are distinguished in policies and audits.
- [ ] Logs capture events, runs, revisions, permissions, artifacts, and environments without disclosing secrets.

A valid account only proves an identity submitted a request through an accepted mechanism. A request's trust level further depends on specific permissions, code origin, data integrity, approval conditions, and execution context. When pipelines keep these decisions separate, a compromised account or malicious input can rarely turn itself into secret access, artifact release, or production deployment.
