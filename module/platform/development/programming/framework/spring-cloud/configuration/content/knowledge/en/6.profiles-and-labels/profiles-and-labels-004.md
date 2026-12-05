# Choosing Labels and Configuring Default Branches on the Server

## 1. What Problem Does a Label Solve?

In Spring Cloud Config, a client typically requests configuration using three pieces of information: application name, profile, and label. Application identifies the service, profile identifies the configuration group by environment or runtime mode, and label identifies the version of the configuration source that Config Server should read.

With a Git backend, a label is usually a branch name, tag, or commit. For example, `order-service` running with the `prod` profile may request the `release-2026-11` label. Config Server then reads the configuration files corresponding to `order-service` and `prod` at the revision specified by that label.

Labels matter greatly for releases. If all clients read the `main` branch, the configuration content they receive can change whenever new commits land on that branch. A deployment today and a deployment next week might receive different configurations even though the application declares the exact same label. Using a fixed tag or commit pinpoints the exact configuration version that was released.

## 2. Distinguishing Client Labels from the Server Default Branch

Two properties are frequently confused:

| Property | Where Configured | Role |
|---|---|---|
| `spring.cloud.config.label` | Config Client | Selects the label the client requests from Config Server. |
| `spring.cloud.config.server.git.default-label` | Config Server | Selects the default label of the Git backend when a request omits a label. |

The client can choose a label proactively. If the client does not send a label, Config Server uses the server's configured default branch or the default of the selected repository. Therefore, `default-label` is not a profile and is not a substitute for `spring.profiles.active`.

For example, Config Server has `default-label: main`, yet a client can request `release-2026-11`. A request with an explicit label chooses that label; the default value is only used when the request omits a label.

## 3. Configuring the Default Branch on Config Server

Config Server is a Spring Boot application and reads its Git backend configuration from its own runtime `Environment`. For a single repository, you can declare the URI and default branch like this:

```yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          default-label: main
          clone-on-start: true
```

In this example:

- `uri` points to the Git repository containing client configurations.
- `default-label: main` specifies the branch used when a client does not pass a label.
- `clone-on-start: true` instructs the server to attempt cloning the repository at startup so URI or permission errors surface early.

Declare `default-label` explicitly instead of relying on library defaults. Default branch names can differ across organizations, and default/fallback behavior can also vary across Spring Cloud Config versions. If a repository still uses `master`, set `default-label: master` explicitly; when migrating to `main`, update the server configuration alongside verifying that the branch already exists.

Some Git backend versions have a compatibility mechanism that tries the `master` branch when the requested branch does not exist; details and control options such as `tryMasterBranch` depend on the release train. Do not rely on this fallback as a release policy. Declare branches explicitly and verify the endpoint against the exact server version.

## 4. Client Selecting a Specific Label

With modern Spring Boot Config Data, the client declares application name, profile, and label as follows:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:${CONFIG_SERVER_URI}"
  cloud:
    config:
      label: release-2026-11
```

The client will request configuration corresponding to:

```text
GET /order-service/prod/release-2026-11
```

Here `prod` is the profile, and `release-2026-11` is the label. These two values can change independently: the same `prod` profile can be tested against a new label before moving the entire application to that configuration version.

If the client wants to use the server's default branch, it can omit `spring.cloud.config.label`:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:${CONFIG_SERVER_URI}"
```

Config Server then uses its configured `default-label`. This is convenient for development environments or when the organization deliberately wants the server to decide the default branch. For production deployments requiring exact reproducibility, consider pinning the label per release.

Older projects may use `bootstrap.yml` and the bootstrap context to configure Config Client. With Spring Boot supporting Config Data, `spring.config.import` is the modern declaration approach. Choose the syntax matching the actual Spring Boot/Spring Cloud version pair, and do not mix the two mechanisms arbitrarily.

## 5. Using a Branch, Tag, or Commit as a Label?

Git offers multiple reference types usable as labels. Each fits a different purpose.

| Label Type | Characteristics | When to Use |
|---|---|---|
| Branch, e.g., `main` or `develop` | Points to the latest commit on the branch and moves as new commits arrive. | Continuous development, integration environments, or where frequent updates are desired. |
| Tag, e.g., `config-v2.4.0` | Names a release revision; should be protected so it cannot move. | Pinning configuration for a release while keeping a meaningful lookup name. |
| Commit SHA | Directly identifies a specific commit. | Exact reproducibility, incident investigation, or controlled rollback. |

Branches are convenient for continuous updates but do not guarantee immutability. If a client uses `main`, two startups at different times can receive two different configuration sets. Tags are easier to remember than SHAs, though tags must be protected against deletion or movement. Commit SHAs are strictly deterministic, though harder to read and manage manually.

A practical strategy is to use branches for development, create a configuration tag at release time, and record both the tag and the commit SHA in deployment metadata. For systems requiring strict reproducibility, configure clients to use commit SHAs or protected tags.

Do not set labels to environment names. `prod` should be a profile; `config-v2.4.0` or a commit SHA should be the label. Keeping the two concepts independent allows releasing the same configuration version across environments in a controlled sequence.

## 6. Global Default Branch vs. Per-Repository Default Branch

When Config Server serves multiple Git repositories, each repository may need a different default branch. For example, the shared repository uses `main`, while a legacy repository owned by the payments team still uses `master` during a transition period.

You can declare a default repository alongside specialized repositories:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: ${DEFAULT_CONFIG_REPO_URI}
          default-label: main
          repos:
            orders:
              pattern: 'order-service/*'
              uri: ${ORDERS_CONFIG_REPO_URI}
              default-label: main
            payments:
              pattern: 'payment-service/*'
              uri: ${PAYMENTS_CONFIG_REPO_URI}
              default-label: master
```

In this example, the default repository and the orders repository use `main`, while the payments repository uses `master`. When a `payment-service` client omits a label, the server uses the default branch of the matched repository if that per-repository setting is supported in the version in use.

When a client sends an explicit label, that label is used for the request. Thus, a client requesting `release-2026-11` requests the revision with that name instead of the default branch. If the selected repository lacks that label, the request fails or returns an error depending on the backend and version; the server should not silently switch to another branch without a verified policy.

With multi-repository setups, verify two things simultaneously: that the pattern matched the right repository and that the label exists in that repository. A branch existing in the orders repository does not mean it exists in the payments repository.

## 7. Changing the Default Branch When Migrating from master to main

Many older repositories were initialized with a `master` branch, whereas newer repositories typically use `main`. Switching over should be managed like a release change.

Recommended procedure:

1. Create the `main` branch from the current revision of `master` and verify both branches have identical contents at the cutover point.
2. Update branch protection, write permissions, pipelines, and merge rules so `main` becomes the primary development branch.
3. Test Config Server with the `main` label via the endpoint and a test client.
4. Update `spring.cloud.config.server.git.default-label` or the default label setting of the corresponding repository.
5. Check clients that do not declare `spring.cloud.config.label`, as they are directly affected by the server-side default change.
6. Check clients that pin a specific label; they will keep requesting their explicit label until client configuration is updated.
7. After a validation period, stop updating `master` or delete the legacy branch per repository governance policy.

Changing the default label can impact many clients at once. Roll out this change via pull request, prepare a rollback plan, and monitor configuration fetch errors after deployment.

## 8. Verifying Labels via Config Server Endpoints

Config Server exposes an endpoint of the form:

```text
GET /{application}/{profile}/{label}
```

For example, test the default branch by omitting the label from the path:

```text
GET https://config.example.internal/order-service/prod
```

Then test a specific label:

```text
GET https://config.example.internal/order-service/prod/release-2026-11
```

The `Environment` response shows the application, profile, label, and returned property sources. During verification, confirm:

- Whether the request used an explicit label or relied on the server's default label.
- Whether the returned label matches the intended branch, tag, or commit.
- Whether shared files and application/profile-specific files were located.
- Whether the value of a test key matches the chosen Git revision.
- Whether any secrets were accidentally included in the response.

Endpoints should be called using an authorized read identity and over HTTPS in deployed environments. Do not paste full responses containing sensitive data into logs or tickets.

## 9. Common Errors When Selecting Labels

| Symptom | Cause to Check | Remediation |
|---|---|---|
| Client omits label but receives wrong configuration | Server-side `default-label` points to an unexpected branch or the matched repository has its own default. | Inspect Git backend configuration and test the endpoint without a label. |
| Client sends label but server cannot find it | Branch, tag, or commit does not exist in the matched repository; wrong casing or deleted label. | Check Git refs in the right repository and fix the request label. |
| `order-service` works but `payment-service` fails with the same label | The label exists in the orders repository but not in the payments repository. | Verify repository routing and create/deploy matching labels for each repository. |
| Some clients still use the old branch after changing the default | Clients declare `spring.cloud.config.label` explicitly or retain legacy bootstrap config. | Check client configuration and actual requests; update labels deliberately. |
| Same label yields different content across two deployments | The label is a moving branch that received new commits. | Use a tag or fixed commit for releases and record the revision. |
| Server switches to another branch when a label does not exist | Fallback behavior of the Git backend or version in use. | Configure `default-label` explicitly, inspect fallback options, and test on the exact release train. |

When investigating, verify in order: requested application/profile, matched repository, requested label, applied default label, actual Git ref, and returned revision. Do not change multiple properties at once before identifying which step failed.

## 10. Label Governance Rules per Environment

An operationally straightforward label policy can look like this:

| Environment | Recommended Label Choice | Rationale |
|---|---|---|
| Local/dev | `develop` or personal branch | Receive frequent changes during development. |
| Test/CI | Integration branch or commit SHA | Test the exact content selected by the pipeline. |
| Staging | Release candidate tag or commit SHA | Validate the configuration set intended for production. |
| Production | Protected release tag or commit SHA | Accurate reproducibility and rollback. |

This is a reference convention; organizations should adapt it to their release practices. What matters is that every deployment knows the exact label and Git revision used.

Do not let multiple teams invent tag or branch names without conventions. You can adopt patterns like `config-release-YYYY.MM.N` or tie configuration versions to application releases. Tags must be protected against force-updates; if a tag is moved, the label name no longer guarantees the same content.

When multiple services release independently, each client can choose its own label. However, if a configuration change involves cross-service compatibility, the pipeline must coordinate labels to avoid a split old/new state.

## 11. Hands-On Lab

### Step 1: Set up the default branch

Create a Git repository with a `main` branch. Configure Config Server with `spring.cloud.config.server.git.default-label: main`, start the server, and call the endpoint for an application/profile without passing a label.

**Expected outcome:** Identify which branch the server selects when the request omits a label.

### Step 2: Request an explicit label

Create a `feature/config-timeout` branch, change a value in a configuration file, and request the endpoint with that label. Compare the response against the request without a label.

**Expected outcome:** Understand that a client-supplied label overrides the default selection for that request.

### Step 3: Test tags and commit SHAs

Create a release tag on a commit, then call the endpoint using the tag. Try using a commit SHA if the backend and deployed version support it.

**Expected outcome:** Distinguish moving branches from tags/commits used to pin revisions.

### Step 4: Configure per-repository default labels

Declare two repositories with different default branches and matching application patterns. Call the endpoint for each application without passing a label.

**Expected outcome:** Verify the matched repository's default label and how it interacts with the global configuration.

### Step 5: Rehearse changing the default branch

Migrate a test repository from `master` to `main`, update the server configuration, and check both clients that omit a label and clients that pin a label.

**Expected outcome:** Know which clients are affected when the server-side default label changes.

## 12. Self-Check

1. How do `spring.cloud.config.label` and `spring.cloud.config.server.git.default-label` differ?
2. When a client omits a label, which label does Config Server choose?
3. When a client sends an explicit label, is the default label still used for that request?
4. How do branches, tags, and commit SHAs differ in stability?
5. Why should production typically pin a tag or commit?
6. Can separate default labels be configured per Git repository, and what must be verified by version?
7. Which clients are affected when the server changes its default label?
8. How do you verify the actual label and Git revision returned?

Upon completing this lab, learners can select labels according to their release strategy, configure default branches on Config Server, handle multiple repositories, and determine the exact configuration version each client is using.
