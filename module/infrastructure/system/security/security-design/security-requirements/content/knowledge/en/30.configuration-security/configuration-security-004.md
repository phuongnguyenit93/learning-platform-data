# Secrets not in the repository

## 1. From principle to security requirement

In the **Configuration security** chapter, the requirement "secrets must not be in the repository" aims to separate source-code read access from permission to use system resources. Someone allowed to view code is not automatically allowed to log into databases, sign tokens, or deploy to production.

Within the **SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS** module, this lesson translates that goal into concrete requirements for configuration, workload authentication, authorization, CI/CD, logging, and recovery. Each requirement must have an associated risk, enforcement point, and test evidence; merely adding `.env` to `.gitignore` is insufficient for acceptance.

After this lesson, learners need to be able to do three things:

- Distinguish secret values, ordinary configuration, and secret references.
- Design secret provisioning paths outside Git and controls preventing leaks during development, build, and deployment.
- Specify how to detect, revoke, replace, and handle copies when a secret has entered repository history.

The requirement IDs, service models, and timing targets in this lesson are specification examples. They must be adapted to the assets, identity providers, and operational capabilities of the project.

## 2. What is a secret and what does "repository" include?

### 2.1. Classification by privilege-granting capability

A value is a secret when knowing or possessing it can assist authentication, decryption, signing, account recovery, or exercising a privilege that a repository reader should not have.

| Data type | Examples | Handling in design |
| --- | --- | --- |
| Credentials | Database passwords, API tokens, refresh tokens | Never put real values in Git; provision by identity and environment |
| Secret cryptographic material | Private keys, symmetric encryption keys, recovery seeds | Store and use via appropriate key management; avoid exporting keys unnecessarily |
| Embedded credentials | Connection URLs with passwords, webhook URLs containing tokens | Separate privilege-granting parts from shareable configuration |
| Session data | Login cookies, bearer tokens in HTTP fixtures | Do not use real session data as samples or test recordings |
| Ordinary configuration | Timeouts, feature names, public service addresses | Can be versioned in Git after sensitivity assessment |
| Identifiers or references | Variable name `PAYMENT_API_TOKEN`, secret references, public client IDs | Do not grant privileges themselves but can still reveal system structure |
| Public material | Public keys, public certificates | Do not conflate with private keys; control integrity and intended usage |

File extensions do not determine the entire classification. A `.pem` file may hold a public certificate or a private key; a plain YAML file may contain passwords. A variable name containing `PUBLIC` also does not make a credential public data. For keys designed by a provider for public distribution, verify the exact key type and permission boundaries per provider documentation.

Base64 encoding, splitting strings, or renaming variables does not remove secrecy. Source code containing an encrypted string alongside its decryption key also fails to separate permission boundaries. Storing encrypted configuration in Git is a separate architectural model requiring independent policy and key management; do not automatically treat it as a valid exception to the requirement specified here.

### 2.2. Do not check only files at the latest commit

Git scope to examine includes commit contents, relevant branches and tags, prior history, and refs exposed by the hosting platform. A secret deleted from the main branch can still remain in an older commit or another branch.

Beyond Git, derived copies exist: clones, forks, patches, PR diffs, release assets, build caches, images, logs, and attachments. They need relevant controls even though not all are Git objects. Audit reports must distinguish clearly what was scanned, what was inaccessible, and who owns remediation.

A private repository narrows the reader group without turning Git into a secret vault. A credential used for production can still be read by collaborators, runners, or integration tools needing only source read access.

## 3. Threat model and traceable risks

Suppose a payment service has an application repository, an image build pipeline, and separate workloads running for dev, staging, and production. Developers need to build features; runners need to download dependencies; workloads need to call the database and payment gateway. These three principals do not need the same set of credentials.

```mermaid
flowchart LR
    R[Repository: source code and references] --> B[Build without runtime secrets]
    B --> A[Artifact or image]
    A --> W[Workload]
    I[Workload identity] --> S[External secret store outside Git]
    S -->|Only authorized secrets| W
    C[CI job identity] --> D[Least-privilege build or deploy rights]
```

The diagram shows the target architecture: artifacts need not contain runtime secrets; workloads receive secrets through an authenticated provisioning channel. If the build needs a separate token to fetch dependencies, design a temporary channel for that token and prove it does not leak into build outputs.

| Risk ID | Scenario | Consequence to prevent |
| --- | --- | --- |
| R-01 | Developer commits credentials into configuration or documentation | Git readers gain access to resources outside their scope |
| R-02 | Secret removed from HEAD yet left in history, tags, or copies | Credentials continue to be harvested and used |
| R-03 | CI job receives secrets and runs untrusted code | Secrets are exfiltrated or used to alter the system |
| R-04 | Secrets enter logs, caches, images, or frontend bundles | Artifact read access becomes credential usage capability |
| R-05 | Sharing secrets across environments, services, or users | One incident spreads to unrelated assets |
| R-06 | Secret store fails or old configuration is restored | System falls back to default passwords, restores exposed credentials, or halts uncontrollably |

The model does not assume only external attackers. Developer mistakes, an altered build dependency, and a compromised runner can all cross the boundaries above. Requirement owners must define which principal may read each secret and when.

## 4. Specifying requirements rather than just naming tools

An insufficiently clear requirement:

> Do not commit secrets, use a secret manager, and enable secret scanning.

A verifiable requirement:

> Real service credential values must not appear in commits/refs within the controlled scope. Source code contains only non-secret configuration, variable names, or references. Production workloads may retrieve secrets only for that specific service and environment using an authorized identity. When a mandatory credential is missing, dependent functionality must not use a default password or another environment's credentials.

The requirement record must list repository and ref scope, secret types, provisioning source, owner, prevention mechanism, exception handling, and evidence. Naming a scanning product does not replace behavioral criteria; switching tools must not break the security invariant.

### SR-01 — Do not version real secret values

**Requirement:** Source code, configuration files, documentation, migrations, test fixtures, and scripts in Git must not contain real credentials, real private keys, or equivalent values capable of granting access to managed systems. Scope must cover the refs listed in the requirement record, not only the main branch.

**Acceptance criteria:** Scan contents and history in scope using a defined ruleset, combined with reviewing credential usage points. Results have no unclassified findings; detected real credentials must undergo incident handling, not merely be added to an allowlist. Reports document scope and limitations because scanners cannot absolutely prove every secret is absent.

### SR-02 — Safe templates and no secret fallbacks

**Requirement:** Repositories contain only templates with empty fields or explicit placeholders and non-privilege-granting references. Applications must validate configuration at startup or before enabling related features. There must be no fallback branch to hardcoded passwords, shared tokens, or default admin accounts when provisioning fails.

**Acceptance criteria:** A fresh clone does not provide enough data to access shared dev, staging, or production. Missing credential fields lead to the specified state: service unready or dependent feature disabled. Logs state only the missing configuration name, without printing received values.

### SR-03 — Out-of-Git provisioning via authorized identity

**Requirement:** Each secret has an owner, environment, purpose, and specific consumer identity. Workloads read only required secrets; dev environments do not read production secrets. Prefer short-lived credentials or workload identities when supported by the provider; remaining long-lived credentials must have replacement and revocation plans.

**Acceptance criteria:** Service A's identity cannot read service B's secrets, staging identity cannot read production, and repository-read-only users cannot retrieve secrets. Audit events exist for monitored access operations without containing secret values.

Lifecycle, authorization, and centralized management principles are presented in the [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html). The requirements and acceptance cases in this lesson are illustrative specifications to map onto concrete infrastructure.

## 5. Preventing secrets from entering commits from developer machines

### SR-04 — Separating local configuration from tracked content

**Requirement:** The project must instruct developers to fetch dev credentials through an authorized channel, store them in an appropriate machine location, and avoid putting them into Git-tracked files. Local files holding secrets require appropriate OS access permissions; shared machines and sync tools must be in the threat model.

Example versionable template:

```dotenv
# .env.example: describes configuration contract only
APP_ENV=local
DB_HOST=localhost
DB_USER=
DB_PASSWORD=
PAYMENT_API_TOKEN=
```

Empty fields are not sample login credentials. If test data is needed, create new credentials for an isolated sandbox or use mocks; never copy live credentials into fixtures. `.env` is also not a standard automatically loaded by every runtime: the configuration loading mechanism must be specified separately.

Example `.gitignore` rules to reduce accidental file additions:

```gitignore
.env
.env.*
!.env.example
/local-secrets/
/config/local-secrets.*
```

This is an example for a hypothetical project structure. Verify that shareable template files are not accidentally blocked and actual secret paths are covered. Per the [Git gitignore documentation](https://git-scm.com/docs/gitignore), ignore rules do not affect already-tracked files; nor are they a sufficient control to stop someone from deliberately adding a file.

**Acceptance criteria:** In a test repository, untracked local files do not appear in staged files under normal workflows; `.env.example` remains versionable. A separate test case must prove the system still has a detection gate when a file is force-added or a secret resides in an unignored file.

### SR-05 — Multi-layered scanning and scoped exception management

**Requirement:** The design must have an early feedback layer on developer machines and a platform-managed control layer at push or prior to change merge/release. Do not rely solely on local hooks because developers may omit or bypass hooks.

Distinguish two capabilities: **push protection** attempts to block data from entering the remote; **CI scans** usually detect only after content has reached the remote. If the objective requires blocking before data ingestion, a post-push CI check does not satisfy that objective. If the scanner errors, status must not report "no secrets found"; protected merge/release flows must halt or follow a managed exception.

Rulesets should cover provider credential formats, secret keys, privilege-granting configurations, and appropriate generic signatures. Entropy or regex detection can have false positives and false negatives. Git history scans must have sufficient history/refs; shallow checkouts do not prove entire history was checked.

**Exceptions:** A synthetic fixture verified to grant no privileges may require a specific suppression by rule and location, with owner, rationale, and review deadline. Never ignore an entire config directory, every `password` string, or all historical findings just to make the pipeline green. A baseline is a debt register requiring triage and remediation, not a declaration that old credentials are safe.

[GitHub documentation on push protection](https://docs.github.com/en/code-security/concepts/secret-security/push-protection) describes blocking pushes upon recognizing secrets and bypass mechanisms. In a real project, verify features, secret types, and protected write paths under the active configuration; do not assume every commit via API, web, or bots receives identical coverage.

**Acceptance criteria:** Place a non-authenticating synthetic marker in a dedicated test rule, test through supported write paths, and confirm the corresponding gate blocks accurately. Test skipping hooks, scanner failure, and overly broad suppressions to prove no path turns into a silent pass.

## 6. CI/CD and artifacts not becoming a second secret store

### SR-06 — Jobs receive secrets only when truly needed and sufficiently trusted

**Requirement:** Build, test, deploy, and runtime must have separate permission scopes. Jobs running code from untrusted sources must not receive sensitive secrets or identities with equivalent privileges. Trust conditions must rely on workflow source, executed code, environment, and pipeline modification rights, not merely event names.

A job holding secrets that checks out and executes untrusted pull-request code can exfiltrate secrets itself. That a secret is hidden in the CI config UI does not mean someone able to edit workflows cannot misuse it. Control workflow edits, executed dependencies/actions, and permissions of CI-issued tokens.

For OIDC-based deployment, job identities can be exchanged for short-lived privileges rather than storing long-lived cloud keys in CI configuration, as described in [GitHub Actions OIDC documentation](https://docs.github.com/en/actions/concepts/security/openid-connect). Recipient trust policies must verify issuer, audience, subject, and appropriate platform conditions for repository/ref/environment or workflow. Merely enabling OIDC token issuance with an overly broad trust policy fails the authorization requirement.

**Acceptance criteria:** Jobs from unauthorized contexts cannot read secrets and cannot exchange tokens for production privileges. Authorized deployment jobs can perform only actions within their scope. Documentation must state who may edit workflows and who is authorized to trigger deployments.

### SR-07 — Do not place secrets into build outputs or runtime diagnostics

**Requirement:** Secrets must not be written into workflows, auto-generated source, image layers, packages, frontend bundles, source maps, shared caches, or artifacts. When a build needs credentials to fetch dependencies, use an appropriate temporary channel and do not copy values into outputs.

[Docker build secrets documentation](https://docs.docker.com/build/building/secrets/) describes secret mounts for builds and advises against using build arguments or Dockerfile environment variables to pass secrets. Deleting a file in a later build command does not ensure data vanished from earlier layers. Secret mounts also do not stop scripts from actively printing or copying contents, so build code must still be controlled.

At runtime, environment variables or mounted files are delivery channels, not complete security boundaries by themselves. Account for process/file read permissions, debug endpoints, crash dumps, config-dump commands, and diagnostic tools. For frontends running on user devices, any credential embedded in the bundle must be treated as readable by users; operations needing server secrets must move to an authorized server component.

**Acceptance criteria:** Pass non-privileged test values through builds and failure branches, then inspect artifacts, relevant image layers, caches, and diagnostics within the defined scope. Checking only the final container's filesystem does not prove earlier layers contain no secrets.

### SR-08 — Do not expose secrets via logs and scan reports

**Requirement:** Applications, pipelines, and scanners must not print full secrets. Finding reports use rule IDs, locations, and an appropriate marker; restrict report read access. Do not place secret strings into exceptions, recordable command-line arguments, URL queries, or error reports sent to third parties.

Masking is a supporting layer. Values split apart, encoded, or transformed by tools may no longer match filters. [GitHub Actions security guidance](https://docs.github.com/en/actions/reference/security/secure-use) notes that automatic masking is not guaranteed across every transformation. Designs must minimize output at the source and test failure branches, rather than relying only on `***` strings in success logs.

**Acceptance criteria:** Place a test marker into a credential field, exercise success and failure paths, and confirm no verbatim or in-scope transformed marker appears in logs or diagnostic artifacts. When a scanner detects a marker, the report still provides sufficient location info to remediate without copying the full value.

## 7. Secret lifecycle and behavior on provisioning failure

### SR-09 — Verifiable replacement and revocation

**Requirement:** Every secret must have an owner, usage locations, permission scope, re-issuance method, and old-value invalidation method. Prefer separating secrets per service and environment so an incident does not force replacing one credential shared across the entire system.

For scheduled changes, a transition window may be needed for consumers to pick up new values if supported by the provider. Limit how long two versions remain simultaneously valid and verify the old value is rejected afterward. When exposure is suspected, prioritize disabling exposed privileges commensurate with risk; do not keep old credentials active by default solely to avoid any disruption.

**Acceptance criteria:** After revocation, the old value can no longer perform the protected action; valid consumers using the new value succeed. If the credential can spawn sessions, child tokens, or other resources, the runbook must identify what remains valid and whether additional revocation is needed.

### SR-10 — Recovery does not bring back old secrets

**Requirement:** When the secret store is unreachable, service behavior must be pre-specified: unready, disabling related features, or continuing within bounds using already-fetched valid secrets if permitted by design. Never fall back to hardcoded values or expand permissions to "keep running temporarily."

If secret caching is necessary, specify storage location, read permissions, lifetime, revocation response, and cleanup when no longer used. Recovery plans must restore reference configurations, policies, and access permissions; never package active credentials into the repository as a backup.

**Acceptance criteria:** Drill secret store outage, secret expiration, revoked read permissions, and application rollback. The system does not use default credentials, does not read cross-environment, and does not reactivate previously revoked values. Observed results must match the service's outage and recovery objectives.

## 8. When a secret has been committed: handle privileges first, copies second

### 8.1. Deleting at the current commit does not revoke the credential

A developer spots a password in a config file, deletes that line, and commits. The current file is clean yet earlier commits still hold the password. People who cloned, cache systems, or anyone able to read old refs may still hold a copy.

For a local file that was already tracked, the following operational example removes the file from the index while keeping the local copy:

```text
git rm --cached -- .env
```

Per [`git rm` documentation](https://git-scm.com/docs/git-rm), `--cached` affects the index and keeps the file in the working tree. This command does not erase history, does not revoke credentials, and does not make copies on other machines disappear. This is a documentation example; real operations must verify index state and target files before applying.

### 8.2. SR-11 — Incident response procedure for secrets in Git

**Requirement:** Detecting a real credential in Git or related outputs must open an incident response workflow with an owner and defined time targets. Do not treat "line deleted," "alert closed," or "current scan is green" as proof the incident is resolved.

The procedure needs verifiable steps:

1. **Triage and contain spread:** record location, timestamp, privilege type, and exposed surface; do not paste raw credentials into tickets or chat. Restrict investigative copies with appropriate access controls.
2. **Disable exposed privileges:** revoke or rotate at the credential issuer; verify the action took effect. Depending on credential type, address surviving sessions, child tokens, or derived privileges.
3. **Investigate impact:** inspect target resource audit logs during the window the credential could have been used; determine whether unexpected actions occurred and which assets were affected.
4. **Replace provisioning path:** move the new value outside Git, update consumers, and verify least privilege. Never commit a new value to replace the old one.
5. **Address remaining stored data:** evaluate the need to scrub history/refs and controllable copies, logs, artifacts, caches, releases, and forks. Coordinate with platform owners when needed.
6. **Prevent recurrence:** add appropriate rules or reviews, instruct holders of old clones, re-verify scope, and close the incident with revocation evidence and tracked remaining items.

[GitHub's guide on removing sensitive data](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository) places revoking/rotating credentials first and describes the impact of rewriting history. Rewriting can alter commit hashes and affect branches, tags, signatures, and collaborators' work. Plan coordination carefully; do not mass force-push just to clear a scan report's alerts.

Scrubbing history and disabling credentials solve two different goals. It cannot be guaranteed that every external copy was deleted. For signing private keys or decryption keys, replacing the key also does not automatically undo previously decrypted data or abused signatures; impact must be assessed by asset type.

**Acceptance criteria:** The old credential is rejected by the issuer, new consumers operate properly, controllable surfaces are handled per incident decision, and remaining items have owners. Reports do not claim "removed from the entire Internet"; they record accurately the addressed scope and missing evidence.

### 8.3. Example measurable time targets

A project might set a target for high-privilege production credentials: acknowledge the incident within 15 minutes and disable exposed privileges within 30 minutes of a confirmed alert. These are only illustrative numbers for writing internal SLAs, not a universal standard.

The specification must define start timestamps, on-call responders, authority to execute revocation, and scenarios where providers do not support instant revocation. Timing evidence comes from alerting systems, actions at the issuer, and tests against the old credential, not solely ticket-closure timestamps.

## 9. Requirement and evidence traceability matrix

| Requirement | Risk | Primary enforcement point | Evidence to collect |
| --- | --- | --- | --- |
| SR-01 | R-01, R-02 | Repository policy, scanner, review | Ref/history scope, triage results, and scan limitations |
| SR-02 | R-01, R-06 | Templates and application config checks | Fresh clone lacks real credentials; missing secret has no fallback |
| SR-03 | R-05 | Secret store, IAM, workload identity | Permission tests per service and environment, audit events |
| SR-04 | R-01 | Developer machines, ignore rules, project docs | Local files not accidentally staged; templates remain trackable |
| SR-05 | R-01, R-02 | Hooks, push protection, CI, merge/release gates | Markers blocked; scanner errors and bypasses do not silently pass |
| SR-06 | R-03, R-05 | Workflows, trust policies, job permissions | Untrusted contexts receive no secrets or deploy privileges |
| SR-07 | R-04 | Build transport, packaging, artifact publishing | Inspection of outputs, layers, and caches in scope |
| SR-08 | R-04 | Logging, scanner reporting, diagnostics | Reports locate issues without containing secret markers |
| SR-09 | R-02, R-05 | Credential provider and consumers | Old value fails, new value works, permission scope accurate |
| SR-10 | R-06 | Runtime provisioning, cache, recovery procedures | Failure and rollback drills do not reactivate old credentials |
| SR-11 | R-02, R-04 | Incident response and Git platform governance | Verified revocation, copies addressed per scope and owner |

Each project must add accountable team or individual names to the matrix. For example, an application team cannot alone prove SR-03 using environment-variable reading code if secret store permissions are managed by the platform team. Evidence must span the exact responsibility boundaries.

## 10. Test suite for requirement acceptance

The cases below target isolated test repositories and environments. Use synthetic markers or project-controlled sandbox credentials; do not create a real leak to test leak-prevention gates. Markers prove enforcement paths and configured rules only; they do not prove scanners recognize every secret type.

| ID | Setup | Pass condition |
| --- | --- | --- |
| T-01 | Fresh clone, no identity or secrets provisioned | Cannot access shared environments or production |
| T-02 | Omit required credential configuration | Application/feature enters defined state; no default password used |
| T-03 | Local file ignored and template contains no credentials | Normal file-add flow ignores local file yet tracks template |
| T-04 | Bypass hooks and place marker in source file | Platform-managed gate still detects; outcome matches push/merge/release goal |
| T-05 | Marker exists only in old commit or in-scope branch/tag | History/ref scan detects it; report does not rely solely on HEAD |
| T-06 | Simulate scanner error, missing permissions, or shallow history | Outcome is error/insufficient scope; mandatory gate does not report PASS |
| T-07 | Untrusted job requests secrets or production privileges | Receives no secrets and cannot exchange identity for unauthorized privileges |
| T-08 | Staging workload requests production or other-service secrets | Denied and generates appropriate audit event |
| T-09 | Build with marker in temporary credential channel | Marker does not appear in in-scope artifacts, layers, or caches |
| T-10 | Success and error flows with marker in sensitive field | Logs, exceptions, and scan reports do not expose the value |
| T-11 | Rotate/revoke controlled sandbox credential | Old credential rejected, consumer using new value succeeds |
| T-12 | Secret store unavailable or credential revoked | Behavior matches contract, no fallback or cross-environment reading |
| T-13 | Application rollback and configuration restore | Does not put previously exposed credentials into Git or re-grant access to old values |
| T-14 | Suppression requested for synthetic fixture | Only approved scope is ignored; markers outside scope remain blocked |
| T-15 | Drill a credential that appeared in a test remote | Evidence of revocation, investigation, and copy handling; not merely deleting at HEAD |

Acceptance reports record checked repositories/refs, ruleset version, marker types, tested write paths, workflow config, identity permissions, and location of secret-filtered evidence. A "0 findings" result must be read alongside scope, scanner errors, and active suppressions.

## 11. Real-world scenario: database password in a config file

A team keeps the staging database password in `application.yml` of a private repository. The file has existed across many commits; the pipeline packages the resource directly into artifacts. The team plans to move the password to an environment variable and delete the old line.

Requirement analysis shows all three layers must be addressed:

1. **Exposed privileges:** identify the credential, database scope, and people/systems that could have read it. Revoke or replace it at the database; verify the old password can no longer log in.
2. **New provisioning path:** configuration in Git holds only the contract or reference; staging workloads have permission to fetch staging credentials through a managed channel. Developers and CI do not need production secrets to build.
3. **Persisting data:** evaluate history, old artifacts, caches, and related copies. Deleting in a new commit does not replace these actions. Add scan gates and missing-credential tests so there is no fallback to the old password.

A fix is considered satisfactory only when the old value has lost access, workloads work properly with the new value, versioned content omits the new value, and evidence for remaining storage surfaces is recorded. If the project merely swaps one hardcoded string for another, the original risk remains.

## 12. Self-check questions

1. A `.env` file was committed last month. What part does adding the file to `.gitignore` solve, and what evidence is still missing to handle the incident?
2. A private repository contains no secrets, yet a workflow can read a cloud key and run code from an untrusted PR. Write an authentication/authorization requirement and a test case for that boundary.
3. A scanner reports no findings after a shallow checkout. How should scope limitations be documented and what conditions must be added before claiming history was scanned?
4. An image deletes a credential file in its final layer. State the evidence needed to confirm secrets are absent from the distributed artifact.
5. When the secret store goes down, the application intends to use a default password to keep running. Rewrite the recovery requirement so behavior and pass/fail criteria are unambiguous.
6. After rotating a credential, the old value still grants access because consumers still accept both versions. What conditions must the revocation requirement add so it does not stop at "issued new secret"?

Each answer must connect **risk → requirement → enforcement point → test → evidence → owner**. Thus, the principle "secrets not in the repository" becomes a verifiable part of design and the development lifecycle.
