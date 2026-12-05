# Releasing Configuration Using Traceable Commits or Tags

With Spring Cloud Config, a configuration change distributed through Git can affect multiple applications and multiple instances at the same time. To know exactly which configuration an application received, every release should be tied to a specific Git revision: a full commit SHA or a release tag protected from modification/deletion. A branch like `main` is useful for development but is a moving reference, so it is insufficient for reproducing a deployment in the future.

Config Server accepts a label in the request to select the corresponding branch, tag, or commit from the Git backend. Config Client can also specify the label via `spring.cloud.config.label`. At release time, the team should record the application, profile, label, and actual revision returned by Config Server, then use this same information to verify rollouts, investigate incidents, and execute rollbacks.

## Learning objectives

After this lesson, you will be able to:

- Distinguish commit SHAs, branches, and tags in configuration version management.
- Select immutable labels for a Spring Cloud Config release.
- Configure Config Client to request a specific label.
- Verify the actual revision served by Config Server via the Environment API.
- Build a review, validation, and configuration tagging workflow.
- Release the same revision across multiple environments and multiple Config Server replicas.
- Record a release manifest to trace configuration by application/profile.
- Roll back using a known revision without rewriting Git history.

## 1. Why does configuration need traceable revisions?

Suppose `catalog-service` encounters an error after a refresh. The operations team needs quick answers:

- Which repository did the instance receive its configuration from?
- Which application and profile does the configuration belong to?
- Which branch, tag, or commit did Config Server serve?
- Which changes were reviewed and who approved them?
- Can we revert to the exact previous configuration?

If clients only request the `main` label, `main` may have moved since deployment. A new request to the same URL will not necessarily return the same content. If clients request an immutable tag or specific commit SHA, the team can reproduce the released revision.

```mermaid
flowchart TD
    A[Config change proposal] --> B[Pull request and review]
    B --> C[CI validation]
    C --> D[Merge to Git]
    D --> E[Create protected release tag]
    E --> F[Config Server resolves label]
    F --> G[Verify Environment version]
    G --> H[Refresh / rollout clients]
    H --> I[Record deployed revision]
    I --> J{Healthy?}
    J -->|Yes| K[Release complete]
    J -->|No| L[Rollback to previous label/revision]
```

Traceable revisions form the foundation for auditing, rollbacks, and analyzing drift across instances.

## 2. How do commit SHAs, branches, and tags differ?

Git has several reference types, and they do not share the same properties:

| Type | Points to | Can it move? | Use in releases |
|---|---|---|---|
| Commit SHA | A specific commit in Git history | Commit content is identified by hash; a reference to a commit does not move on its own | Ideal for reproducing an exact revision. |
| Branch | Tip commit of a development line | Yes; every merge/push can update the branch head | Suitable for development and continuous integration environments. |
| Tag | A named commit | Can be deleted or moved if Git permissions allow | Suitable for releases when tags are protected and never reused. |

Example:

```text
main                       -> commit 9ab...
config-release-2026.11.27  -> commit 4f2...
4f2c...                    -> specific commit
```

`main` may advance to a new commit after deployment. An organizationally protected release tag continues pointing to the released commit. The full commit SHA is the most direct reference when exact content identification is needed.

A tag is not automatically immutable merely because it carries "release" in its name. Git permits users with sufficient permissions to delete or force-update tags. To make tags immutable in practice, use protected tags, restrict creation/deletion permissions, audit changes, and enforce a convention against reusing tag names.

## 3. Creating commits with clear contents

Each configuration commit should modify a single reviewable logical group of changes. The commit message should state which application/profile the change applies to and why it is being made.

Example:

```bash
git status --short
git diff --check
git diff -- application/catalog-service-prod.yml
git add application/catalog-service-prod.yml
git commit -m "config(catalog): reduce search timeout in prod"
```

Before committing, inspect the diff to ensure no plaintext secrets, temporary files, or configurations for another environment are included by mistake. `git diff --check` detects whitespace errors but does not replace schema, policy, or secret scanning checks.

After committing, obtain the full SHA:

```bash
git rev-parse HEAD
```

Record this SHA in release records. Do not record only the first seven characters if audit systems require unique identification that remains unambiguous years later.

## 4. Creating auditable release tags

Release tags should be created after the commit has been merged and required checks have passed. You can use annotated tags to store release messages, or signed tags if your organization requires creator verification.

```bash
git tag -a config-release-2026.11.27 \
  -m "Catalog production config release 2026-11-27"

git show --no-patch --decorate config-release-2026.11.27
git rev-parse config-release-2026.11.27^{commit}
```

If the process requires a GPG/SSH signature:

```bash
git tag -s config-release-2026.11.27 \
  -m "Catalog production config release 2026-11-27"

git verify-tag config-release-2026.11.27
```

Push the approved branch and tag:

```bash
git push origin main
git push origin refs/tags/config-release-2026.11.27
```

Do not force-update an already-released tag. If a bug is discovered, create a new tag pointing to the fix commit or switch clients back to the previous tag/commit. Keep the old tag for auditing and rollback.

Tag signatures are meaningful only when pipelines or governance systems verify signatures against an explicit trust policy. Config Server does not verify tag signatures by default on behalf of Git hosting/CI; signature verification must live in the release pipeline or repository protection mechanisms.

## 5. Using labels to select revisions in Config Server

Config Server's Environment endpoint has the form:

```text
/{application}/{profile}[/{label}]
```

Example request for Catalog's production configuration at a release tag:

```bash
curl -H "Accept: application/json" \
  https://config.internal.example/catalog-service/prod/config-release-2026.11.27
```

The Git backend can resolve a label to a branch, tag, or commit ID. When no label is passed, Config Server uses its configured default label; the default value depends on the Config Server version and Git backend configuration. For reproducible releases, do not rely on a default label that may point to an active development branch.

In the response, inspect these fields:

| Field | Meaning when verifying a release |
|---|---|
| `name` | Requested application. |
| `profiles` | Profiles processed by Config Server. |
| `label` | Requested/resolved label per the API. |
| `version` | Backend revision, typically the commit ID for Git. |
| `propertySources` | Configuration sources and keys aggregated by the server. |

`label` shows the requested reference; `version` verifies the actual commit. These two fields complement each other. If a tag were moved, the same label could yield different `version` values at different times; this is why tags must be protected and revisions recorded.

## 6. Pinning the label on Config Client

Config Client can request a specific label using `spring.cloud.config.label`. Example with Config Data import:

```yaml
spring:
  application:
    name: catalog-service
  config:
    import: "configserver:https://config.internal.example"
  cloud:
    config:
      label: config-release-2026.11.27
```

The client requests configuration for application `catalog-service`, active profiles, and the selected release label. In production, the label should be supplied by deployment manifests or release pipelines so each deployment can record it accurately.

You can use a full commit SHA as the label when your Git backend and Config Server version support resolving commit IDs. This avoids relying on tag names; however, tags are more human-readable operationally and can carry release metadata. A common approach is having the client request a tag while the release manifest records both the tag and the verified commit SHA.

If using legacy bootstrap, the label property still belongs to Config Client configuration, though property loading timing may differ from Config Data. Do not mix `bootstrap.yml` and `spring.config.import` without clearly establishing the project's bootstrap mechanism.

## 7. Branches for development, tags for releases

An operationally clean convention is:

- `main` receives reviewed changes and is used for continuous integration.
- Feature branches serve pull requests only and are never used as production labels.
- Release tags are cut from commits that have been merged and passed checks.
- Production clients use an approved tag or commit SHA.
- Old tags are retained during the retention window for investigation and rollback.

Example lifecycle:

```text
feature/catalog-timeout
          |
          v
      Pull request
          |
          v
    main @ commit A
          |
          v
config-release-2026.11.27 -> commit A
          |
          v
  production rollout
```

Avoid having production continuously track `main` if you need to know the exact running revision. If an organization intentionally uses branch-based continuous delivery, record the resolved commit SHA at deployment time and maintain an independent rollback mechanism.

## 8. Pre-tag review and validation workflow

Configuration pull requests should be validated just like source code changes because a single property can affect many instances or services.

| Check | Objective |
|---|---|
| Diff review | Confirm the right application, profile, keys, and modified values. |
| YAML/Properties parse | Catch syntax errors, duplicate keys, and invalid formatting. |
| Schema/type validation | Check durations, URIs, counts, enums, and value constraints. |
| Secret scanning | Detect plaintext passwords/tokens or committed private keys. |
| Policy validation | Check sensitive keys, required config, and environment limits. |
| Precedence review | Identify which source overrides keys and which clients are affected. |
| Integration test | Verify Config Server returns the right application/profile/label. |
| Approval | Record application owners and approvers for risky changes. |

CI should run on pull request commits and on the final tagged commit. If content changes after CI succeeds, the tag must be created from the validated commit, not a different commit.

## 9. Release manifests for recording deployed configuration

When a release spans multiple applications, multiple profiles, or multiple Git repositories, storing a single shared tag may not be enough. A release manifest records the exact set of revisions used.

Illustrative manifest example:

```yaml
release:
  id: config-release-2026.11.27
  environment: production
  created-at: "2026-11-27T10:00:00Z"
  approved-by:
    - platform-operations
    - catalog-owner

applications:
  - name: catalog-service
    profiles: [prod]
    config-repository: platform-config
    label: config-release-2026.11.27
    commit: 4f2c9a7d8e6b1c0a1234567890abcdef12345678

  - name: inventory-service
    profiles: [prod]
    config-repository: platform-config
    label: config-release-2026.11.27
    commit: 4f2c9a7d8e6b1c0a1234567890abcdef12345678
```

This is an audit artifact generated by the release pipeline, not a required Spring Cloud Config property. The manifest should be stored in a write-restricted location queryable by release ID. Never put secrets or configuration plaintext into the manifest.

If a composite repository uses multiple Git repos, record the URI/label/commit of each repo separately. Identical tag names across two repositories do not guarantee they point to the same release point or are mutually compatible.

## 10. Releasing the same revision across multiple environments

To minimize drift between staging and production, promote the same tested commit/tag rather than manually copying files or recreating commits per environment.

A common pattern:

1. Merge configuration changes into Git.
2. Create an immutable release tag.
3. Deploy the tag to staging and verify the Environment response.
4. Run integration tests and verify application behavior.
5. Approve promoting the same tag/commit to production.
6. Record the served revision and the instances that received the configuration.

If environments require different values, organize differences using separate profiles or contexts while keeping the entire configuration set in the same commit. For example, `application-staging.yml` and `application-prod.yml` live in the same revision. This lets you trace both profiles to the exact commit from which they were released.

Do not create a `prod` tag and move it with every deployment. Release-meaningful tag names should be unique and immutable. If an alias such as `production-current` is needed, treat it as a movable pointer and still record the actual revision SHA on every update.

## 11. Verifying revisions from every Config Server replica

In HA environments, Config Server instances may maintain separate local Git clones or fetch at different times. One replica may already see a new tag while another still serves an older revision if the backend has not synced or refresh settings differ.

For each replica, call the Environment API with the same application, profile, and label:

```bash
curl -H "Accept: application/json" \
  https://config-a.internal:8888/catalog-service/prod/config-release-2026.11.27

curl -H "Accept: application/json" \
  https://config-b.internal:8888/catalog-service/prod/config-release-2026.11.27
```

Compare `version`, `label`, `profiles`, and `propertySources` order. With a Git backend, `version` normally contains the checked-out commit ID. Two servers serving the same release must return the same revision for the same label.

A load balancer health check only proves the server answers health criteria; it does not prove the server has fetched the right revision. Pipelines should verify replica parity before broadcasting refreshes to all clients.

## 12. Refreshing clients after verifying the release

Only after Config Server serves the expected revision should Config Clients be asked to reload configuration. You can refresh individual instances via Actuator or use Spring Cloud Bus to broadcast events to a group of clients.

Workflow:

1. Verify label and commit SHA from Config Server.
2. Refresh a canary instance.
3. Check effective configuration values, application health, and metrics.
4. If the canary passes, broadcast refresh to remaining instances.
5. Record the timestamp and applied revision.

Spring Cloud Bus distributes refresh events; it does not choose commits or ensure Config Server replicas are synchronized. If clients track a mutable branch, two refreshes could pick up two different commits. Pinning an immutable release label ensures every instance requests the same revision.

## 13. Rolling back using a known revision

Configuration rollback should be a new release operation pointing back to a verified revision, not rewriting Git history.

Suppose:

```text
config-release-2026.11.20 -> commit A (verified stable)
config-release-2026.11.27 -> commit B (faulty)
```

You can switch Config Client back to the previous label:

```yaml
spring:
  cloud:
    config:
      label: config-release-2026.11.20
```

Or publish a new rollback tag pointing to commit A to explicitly record the rollback point:

```bash
git tag -a config-rollback-2026.11.27 \
  4f2c9a7d8e6b1c0a1234567890abcdef12345678 \
  -m "Rollback configuration to verified commit A"
```

Then verify Config Server returns commit A's SHA and refresh clients according to a tested rollout. Do not delete the faulty tag; it serves as evidence of a release that occurred and supports root cause analysis.

Rollback only restores Git configuration. If the change rotated passwords, revoked tokens, or altered external schemas, verify that secrets and target systems remain compatible with the old revision before reverting.

## 14. Handling multiple repositories or composite repositories

An Environment can be aggregated from multiple repositories. In that case, a commit or tag in the primary repository does not fully describe the effective configuration.

Example release consisting of:

| Repository | Contents | Revision to record |
|---|---|---|
| `platform-config` | Logging, tracing, default timeouts | Separate tag and commit SHA. |
| `catalog-config` | Catalog business configuration | Separate tag and commit SHA. |
| `security-config` | Security policies or integration settings | Separate tag and commit SHA. |

A release manifest should record all revisions, composite repository order, and the label requested by Config Server. If one repository has not been updated or the label does not exist on one backend, requests may fail or return an unexpected configuration bundle.

With composite repositories, source order also affects duplicate keys. Changing repository order is a behavioral change and must be reviewed, tested, and recorded in the release manifest just like file content changes.

## 15. Protecting release integrity and confidentiality

Traceability means little if unauthorized actors can modify production configuration branches, tags, or commits.

- Enable branch protection and require pull request reviews.
- Restrict permissions to create, delete, and update release tags.
- Use signed commits/tags if the process requires origin verification.
- Record actor, timestamp, pull request, commit SHA, and tag in audit logs.
- Run secret scanning and policy checks before merging.
- Never commit plaintext secrets; use `{cipher}` or a secret backend such as Vault per security design.
- Keep decryption keys isolated from repositories and pipelines that do not need decrypt permissions.
- Restrict Git write access for Config Server; runtime servers usually need read-only repository access.

Immutable tags identify revisions but do not encrypt data. If a repository contains ciphertexts, you must still protect decryption keys and configuration endpoints. If a repository contains plaintext secrets, commits/tags can preserve those secrets permanently in history even if deleted in a later commit.

## 16. Common pitfalls when releasing by label

| Symptom | Possible cause | Resolution |
|---|---|---|
| Same label returns different `version` on two servers | Tag moved, local clones diverged, or backend has not fetched | Protect tags, inspect SHA per replica, and sync backends. |
| Clients receive unexpected new configuration | Clients use a mutable branch like `main` or default label | Pin a specific tag/commit and record deployed revisions. |
| Label does not exist | Tag/branch not pushed or misspelled | Check `git ls-remote --tags` and requested label. |
| Config Server returns right label but wrong profile | Client sends different active profiles | Check `spring.profiles.active` and Environment response. |
| Rollback fails to restore the app | Secrets/databases/schemas changed independently | Verify target system compatibility and build a full rollback plan. |
| One composite repository lacks the label | Tag was not created in that backend | Synchronize release manifests and check each repository. |
| Cannot identify who released the change | Missing audit logs or tag messages/manifests | Add pull requests, signed tags, and release manifests. |

When investigating, start with `label` and `version` in the Environment response, then compare commits in Git hosting and the release manifest. Do not rely solely on tag names shown in a dashboard.

## 17. Example of a complete release pipeline

A pipeline for `catalog-service` can execute the following steps:

```text
1. Pull request
   - review files and owners
   - parse YAML / validate schema
   - secret scan / policy check

2. Merge
   - merge CI-validated commit
   - record full commit SHA

3. Tag
   - create unique annotated or signed tag
   - protected tag, forbid force-update

4. Verify Config Server
   - call /catalog-service/prod/{label}
   - verify label and version SHA on every replica

5. Promote
   - deploy same label to staging then production
   - write release manifest

6. Refresh
   - canary first
   - verify health/config behavior
   - broadcast remaining instances

7. Close release
   - record actual revision and actor
   - archive check results
```

The pipeline should halt before the refresh step if Config Server replicas return different revisions or do not match the expected SHA. Broadcasting refresh events while the backend is inconsistent can leave clients on the same label receiving different contents.

## 18. Key takeaways

- A commit SHA identifies exact content; a branch is a movable pointer; a tag is immutable only when the repository protects modification/deletion rights.
- Config Server uses labels to select branches, tags, or commits in the Git backend.
- Config Client can pin a label via `spring.cloud.config.label`.
- The Environment response includes `label` and `version`; check both to confirm the actual revision.
- Create tags after commits are reviewed and CI passes; never force-update release tags.
- Promote the same tag/commit through staging and production to minimize environment drift.
- With multiple repositories, the release manifest must record the revision and order of each source.
- Verify every Config Server replica before refreshing clients.
- Roll back using a known label/revision; retain tag and commit history for auditing.
- Protect Git, tags, decryption keys, and secrets independently; traceable revisions do not replace security controls.

Releasing configuration via traceable commits or tags ties every refresh to a deterministic dataset. Combined with reviews, CI, tag protection, Environment version verification, release manifests, and controlled rollbacks, teams can explain exactly which configuration ran on each application and restore to a verified revision.

## References

- [Spring Cloud Config – Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config – Client](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Git – git-tag](https://git-scm.com/docs/git-tag)
- [Git – git-rev-parse](https://git-scm.com/docs/git-rev-parse)
