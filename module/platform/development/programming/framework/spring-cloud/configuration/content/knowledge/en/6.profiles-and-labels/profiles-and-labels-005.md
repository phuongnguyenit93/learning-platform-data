# Using Tags or Commits to Pin Configuration Versions

Spring Cloud Config allows clients to request configuration using three main pieces of information: application name, profile, and label. Application name identifies the service to configure; profile identifies the configuration variant by environment or runtime purpose; label identifies the configuration version in the backend. When using Git as the backend, a label can point to a branch, tag, or commit.

Label selection directly affects deployment reproducibility. If production always reads a changing branch, the same application build can receive different configuration sets at two different times. If production uses a protected release tag or a specific commit, the operations team can pinpoint the exact configuration snapshot the client must receive. This lesson focuses on using tags and commits to release, trace, and roll back configuration in a controlled way.

## 1. Distinguishing Profile and Label

Profile and label address two different dimensions:

| Concept | Question | Example |
|---|---|---|
| Application name | Which application needs configuration? | `order-service` |
| Profile | Which variant is the application running? | `staging`, `production` |
| Label | Which repository version is needed? | `config-release-2026.11.0`, a commit SHA |

For example, `order-service` can request configuration with profile `production` and label `config-release-2026.11.0`. The production profile selects values intended for the production environment; the label selects the Git snapshot containing the configuration files at release time.

A single snapshot can contain multiple profile files. Therefore, the same label can provide staging or production configuration depending on the profile requested by the client. This is the foundation for testing one configuration version and promoting that exact snapshot across environments while each environment still receives its appropriate values.

## 2. What Can a Git Backend Label Point To?

Git has several reference types. Spring Cloud Config's Git backend can use a label to select a branch, tag, or commit:

| Label Type | Characteristics | Appropriate Use Case |
|---|---|---|
| Branch, e.g., `main` | Points to the branch tip commit and changes when new commits arrive | Continuous development, test environments needing latest configuration |
| Tag, e.g., `config-release-2026.11.0` | Marks a release version; can be protected against moving or deletion | Staging, production, and releases requiring traceability |
| Commit SHA | Directly identifies a specific commit | Pinning an exact snapshot, incident investigation, or reproducible deployment |

Branches are convenient for development but are mutable references. If a client requests `main` today and tomorrow, the result can differ even though client configuration did not change.

Tags are usually easier to read than commit SHAs and can carry release semantics. Tags are not technically immutable by themselves: authorized users can still delete or recreate a tag pointing to a different commit. For tags to be genuinely trustworthy, the repository must enforce rules protecting tag creation, updates, and deletion.

A commit SHA identifies the exact commit content. Using the full SHA avoids ambiguity where a shortened form may stop being unique as the repository grows. Commit SHAs are the right choice when you need to record the exact commit the system used.

## 3. Configuring Config Server and Config Client

Config Server uses the Git backend to read the repository. Configure the default branch explicitly instead of relying on library version defaults:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          default-label: main
```

`default-label` specifies the Git label the server uses when a request omits a label. Default values can vary across Spring Cloud Config versions; declare it explicitly to avoid depending on historical Git branch defaults.

Config Client can specify a label with `spring.cloud.config.label`. For example:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: production
  config:
    import: "configserver:https://config.example.internal"
  cloud:
    config:
      label: config-release-2026.11.0
```

The client must declare the label from a configuration source available before fetching centralized configuration, such as an environment variable or deployment config. Do not place the required label solely inside the remote configuration set that the client would have to fetch first in order to learn that label.

For example, the label can be passed from the deployment environment:

```bash
SPRING_CLOUD_CONFIG_LABEL=config-release-2026.11.0
SPRING_PROFILES_ACTIVE=production
```

When requesting Config Server, the REST endpoint has the general form:

```text
/{application}/{profile}/{label}
```

For example:

```text
https://config.example.internal/order-service/production/config-release-2026.11.0
```

The endpoint above requests configuration for `order-service`, profile `production`, at the specified label. Protect the endpoint with TLS and appropriate authentication/authorization because responses can contain internal configuration details.

## 4. Creating a Release Tag for the Configuration Repository

A straightforward workflow is to merge reviewed changes into the integration branch, verify the commit, and then create a release tag. Prefer annotated tags to store release messages and metadata.

For example:

```bash
# Inspect the commit selected for release
git log -1 --oneline

# Create an annotated tag at the current commit
git tag -a config-release-2026.11.0 -m "Configuration release 2026.11.0"

# Push the tag to the remote
git push origin config-release-2026.11.0
```

If you need to tag a specific commit, pass the commit SHA as the last argument:

```bash
git tag -a config-release-2026.11.0 FULL_COMMIT_SHA -m "Configuration release 2026.11.0"
```

`FULL_COMMIT_SHA` is a placeholder; replace it with the full SHA verified in the repository. Do not use the literal placeholder string in actual commands.

After creating the tag, verify that it points to the right commit:

```bash
git show --no-patch --format=fuller config-release-2026.11.0
git rev-parse config-release-2026.11.0^{commit}
```

Then confirm the tag appears on the remote and Config Server can read this label. Creating a tag successfully on a local machine does not guarantee the tag has been pushed to the remote that Config Server accesses.

## 5. A Reproducible Configuration Release Workflow

A solid release workflow should link pull requests, commits, tags, test results, and running environments.

1. **Create change:** the owning team updates configuration files and opens a pull request.
2. **Review:** check property semantics, affected application/profile scope, and operational risk.
3. **Automated checks:** YAML parsing, schema validation, secret detection, naming convention checks, and test calls to Config Server.
4. **Merge:** merge approved changes into the integration branch.
5. **Lock snapshot:** record the commit SHA and create a release tag pointing to that exact commit.
6. **Staging verification:** configure the staging client or environment to use this tag; verify the application receives the right property sources and expected behavior.
7. **Promote to production:** use the same tag for production, with the production profile.
8. **Record audit trail:** log the tag, commit SHA, release timestamp, approver, and affected services.

For example, the same `config-release-2026.11.0` tag can be used like this:

| Environment | Application | Profile | Label |
|---|---|---|---|
| Staging | `order-service` | `staging` | `config-release-2026.11.0` |
| Production | `order-service` | `production` | `config-release-2026.11.0` |
| Staging | `inventory-service` | `staging` | `config-release-2026.11.0` |
| Production | `inventory-service` | `production` | `config-release-2026.11.0` |

Each application/profile receives matching files within the same Git snapshot. When a production-specific change is needed, that change must go into a new snapshot and follow the release process; do not modify an existing tag to silently update contents.

## 6. Using Commit SHAs When Exact Pinning Is Needed

Tags help humans identify versions; commit SHAs help machines and operators identify the exact commit. A full SHA can be used as the label in `spring.cloud.config.label` if the Git backend and deployed Spring Cloud Config version support resolving commit labels.

For example:

```yaml
spring:
  cloud:
    config:
      label: FULL_COMMIT_SHA
```

In a release pipeline, both tag and SHA can be recorded in deployment metadata:

```text
CONFIG_LABEL=config-release-2026.11.0
CONFIG_COMMIT=FULL_COMMIT_SHA
APPLICATION=order-service
PROFILE=production
```

The tag provides a readable release name; the SHA lets you verify the tag still points to the same commit. Under strict audit requirements, pipelines can store the SHA alongside the application version in deployment records or artifact metadata.

Do not assume every Git backend handles every label form identically. Test the Config Server endpoint with both tags and commit SHAs on the exact server version before adopting them in a production pipeline. For commit SHAs, use the full SHA and verify the commit belongs to the repository/remote Config Server clones.

## 7. Branch, Tag, and Commit: Which Should You Choose?

| Need | Option to Consider | Rationale |
|---|---|---|
| Development environment needing frequent updates | Integration branch such as `main` or `develop` | Every new commit can be tested immediately |
| Staging testing a candidate configuration | Candidate tag or commit SHA | Test results are tied to a definite snapshot |
| Production requiring reproducibility | Protected release tag or commit SHA | Does not drift with new commits on a branch |
| Investigating a historical incident | Commit SHA recorded in deployment records | Pinpoints exact configuration content at the time of failure |
| Testing temporary changes | Dedicated branch | Easy to modify, discard, or merge after testing |

Do not rely on a mutable branch as the sole record of a production release. Even if environment branches are used, record the actual commit served by the server and maintain a way to reproduce or roll back to that commit.

## 8. Protecting Tags and Controlling Changes

Tags can be moved or deleted by users with sufficient permissions. Therefore, release workflows need a tag protection policy:

- Only the release pipeline or designated owners may create release tags.
- Block force-updates and deletion of release tags on the remote if the Git platform supports it.
- Do not reuse an already-released tag name for different content.
- If a defect is found after release, create a new version tag or roll back to an older known-good tag.
- Annotated tags can be signed to authenticate release origin if the organization operates signing key infrastructure.
- Record tags and commit SHAs in deployment records.

Do not delete old tags merely to tidy up the tag list. Old tags serve as evidence of which configuration was distributed and provide rollback targets when needed. Retention policies may set age limits, provided they satisfy traceability and audit requirements.

## 9. Rolling Back with a Tag or Commit

When new configuration causes errors, rollback must return clients to a known-good snapshot. This can be done by changing the deployment label back to the previous tag, then refreshing or restarting the application according to the designed mechanism.

For example:

```text
# Version experiencing issues
SPRING_CLOUD_CONFIG_LABEL=config-release-2026.11.0

# Previously verified version
SPRING_CLOUD_CONFIG_LABEL=config-release-2026.10.3
```

After changing the label, verify that the client actually sends requests with the new label, Config Server returns the right version, and instances have applied the configuration. If the client reads configuration only at startup, restart per the deployment procedure. If using refresh or Spring Cloud Bus, verify the event reached instances and relevant beans can accept the new values.

Do not create a new tag pointing to old content solely for rollback if the organization needs to preserve release history. You can redeploy the previously verified old tag. When releasing a subsequent fix, create a new version tag with a new commit.

## 10. Common Issues

| Symptom | Common Cause | Resolution |
|---|---|---|
| Config Server cannot find label | Tag/branch was not pushed or label is misspelled | Check remote refs and query the exact endpoint |
| Client receives new configuration without label change | Client is using a mutable branch | Pin a tag or commit SHA for environments needing reproducibility |
| Local tag is right but server returns different content | Remote tag points elsewhere, cache/clone not updated, or tag moved | Verify remote tag, commit SHA, and Config Server repository state |
| Two environments differ despite same label | Different profiles or higher-precedence config source | Inspect application, profile, property sources, and client local config |
| Rolled back label but instances retain old values | Client has not refreshed or bean does not support hot reload | Check refresh events, instance state, or restart |
| Old release cannot be reproduced | Tag was deleted/moved or commit is no longer reachable | Protect tags, record SHAs, and preserve repository history access |

When diagnosing, record all three values: application, profile, and label. Checking only the label is insufficient because the same commit can hold multiple configuration sets across applications and profiles.

## 11. Configuration Release Checklist

Before promoting a configuration snapshot, the release team can verify:

- [ ] Pull request has been reviewed by the appropriate owners.
- [ ] CI passed syntax checks, schema checks, and secret scanning.
- [ ] Commit SHA has been recorded.
- [ ] Release tag has been created and pushed to the remote.
- [ ] Tag is protected against out-of-process updates or deletion.
- [ ] Config Server returns the expected configuration for the target application/profile/label.
- [ ] Staging tested the exact tag planned for production.
- [ ] Deployment record captures label, SHA, profile, application, and timestamp.
- [ ] A previously verified tag or commit is available for rollback.

## 12. Learning Outcomes After This Lesson

After this lesson, learners should be able to:

- Explain the role of labels in Spring Cloud Config configuration requests.
- Distinguish branches, tags, and commit SHAs when using a Git backend.
- Configure `spring.cloud.config.label` on Config Client and `default-label` on Config Server.
- Create and verify a release tag pointing to the intended commit.
- Design a workflow for staging verification and promoting the same snapshot to production.
- Protect release tags, record commit provenance, and avoid altering released tag contents.
- Roll back using a known-good tag or commit and verify clients received the reverted configuration.

**Self-check:** `order-service` is running in production with label `config-release-2026.10.3`. The release team updates a timeout, creates tag `config-release-2026.11.0`, and verifies it successfully in staging. Explain how to configure production to use the exact new tag, what data should be written to the deployment record, and how to revert to the previous version if errors appear after a refresh. Why should production not simply be configured to read the `main` branch?
