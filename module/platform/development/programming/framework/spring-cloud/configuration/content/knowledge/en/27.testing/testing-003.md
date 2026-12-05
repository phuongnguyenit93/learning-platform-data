# Setting Up a Temporary Git Repository with Branches, Tags, Commits, and Profiles

To test the Spring Cloud Config Git backend reproducibly, you should create a dedicated Git repository for the lab rather than using a production configuration repository. This temporary repository needs branches, tags, and multiple commits to test how Config Server selects labels; it also needs application- and profile-specific files to verify that property sources are assembled properly.

This hands-on lab sets up a **bare Git repository** as a local remote and a working tree to create commits. Config Server points to the bare repository using a `file://` URI. We will query the same application/profile with different labels, then modify a branch and observe which version Config Server returns.

## 1. Lab Objectives and Diagram

After this lesson, learners will be able to:

- Create a temporary Git repository with a bare remote and a working copy.
- Create branches, tags, and multiple commits with different configuration contents.
- Organize shared, application-specific, and profile-specific files.
- Configure Config Server to read the repository via a `file://` URI.
- Call the Environment endpoint by application, profile, and label.
- Verify differences between the current branch, an experimental branch, a tag, and a commit SHA.
- Diagnose clone failures, wrong labels, wrong profiles, slow fetches, and unexpected property sources.

```mermaid
flowchart TD
    W[Working tree: config-work] -->|git push| B[(Bare repository: config-repo.git)]
    B -->|file:// URI| S[Spring Cloud Config Server]
    C[Config Client or curl] -->|application/profile/label| S
    S -->|Environment + property sources| C
```

The commands below use Bash or Git Bash. They can run on Linux/macOS or Git Bash on Windows. If running Config Server on Windows, a later section provides examples for converting a filesystem path to a `file://` URI.

## 2. Preparing Tools and a Dedicated Directory

Prerequisites:

- Git CLI.
- JDK and a build tool suitable for a Spring Boot project.
- A Spring Cloud Config Server application compatible with your Spring Boot/Spring Cloud release train.
- A free local port not used by another application, such as `8888`.

Create a dedicated lab directory:

```bash
mkdir -p /tmp/spring-config-lab/config-work
cd /tmp/spring-config-lab/config-work
```

On Windows, you can use a directory like `C:/spring-config-lab/config-work` in Git Bash or `C:\spring-config-lab\config-work` in PowerShell. Do not place the lab inside a real configuration repository to avoid accidentally committing test data.

Initialize the working repository and set the primary branch to `main`:

```bash
git init
git branch -M main
git config user.name "Config Lab"
git config user.email "config-lab@example.invalid"
```

The name and email here are just commit metadata for the lab and do not need to be real addresses.

## 3. Creating Shared and Profile-Specific Configuration Files

The Spring Cloud Config Git backend recognizes files by application and profile. Examples:

| File | Scope |
|---|---|
| `application.yml` | Shared configuration across applications |
| `application-production.yml` | Shared configuration for the `production` profile |
| `order-service.yml` | Default configuration for `order-service` |
| `order-service-production.yml` | Specific configuration for `order-service` in the `production` profile |
| `order-service-staging.yml` | Specific configuration for `order-service` in the `staging` profile |

Create `application.yml`:

```yaml
platform:
  region: global
feature:
  checkout-enabled: false
```

Create `application-production.yml`:

```yaml
platform:
  region: ap-southeast-1
feature:
  checkout-enabled: true
```

Create `order-service.yml`:

```yaml
checkout:
  timeout: 2s
  max-retries: 2
service:
  banner: order-default
```

Create `order-service-production.yml`:

```yaml
checkout:
  timeout: 5s
  max-retries: 3
service:
  banner: order-production
```

Create `order-service-staging.yml`:

```yaml
checkout:
  timeout: 3s
  max-retries: 1
service:
  banner: order-staging
```

In this lab, distinct `checkout.timeout` values are chosen so you can immediately see which label/profile is being served. Do not put real passwords, tokens, or secrets in a test repository.

If using Bash, you can create the files with here-documents:

```bash
cat > application.yml <<'EOF'
platform:
  region: global
feature:
  checkout-enabled: false
EOF

cat > application-production.yml <<'EOF'
platform:
  region: ap-southeast-1
feature:
  checkout-enabled: true
EOF

cat > order-service.yml <<'EOF'
checkout:
  timeout: 2s
  max-retries: 2
service:
  banner: order-default
EOF

cat > order-service-production.yml <<'EOF'
checkout:
  timeout: 5s
  max-retries: 3
service:
  banner: order-production
EOF

cat > order-service-staging.yml <<'EOF'
checkout:
  timeout: 3s
  max-retries: 1
service:
  banner: order-staging
EOF
```

If creating files using an editor, preserve the exact filename and `.yml` extension; do not accidentally save them as `order-service-production.yaml.txt` due to hidden OS file extensions.

## 4. Creating the First Commit and Release Tag

Inspect the files before committing:

```bash
git status --short
git add application.yml application-production.yml \
  order-service.yml order-service-production.yml \
  order-service-staging.yml
git commit -m "Add initial order service configuration"
```

Record the first commit SHA and create a tag:

```bash
BASE_SHA=$(git rev-parse HEAD)
git tag release-v1 "$BASE_SHA"
```

`release-v1` is a tag pointing to the initial snapshot. We will use this tag and commit SHA to query the old configuration again after the `main` branch changes.

## 5. Creating a Bare Repository as a Local Remote

A bare repository stores Git objects and refs without a working tree. This simulates a lightweight Git server on your local machine:

```bash
cd /tmp/spring-config-lab
git init --bare config-repo.git
```

Return to the working tree, add the remote, and push the branch and tag:

```bash
cd /tmp/spring-config-lab/config-work
git remote add origin /tmp/spring-config-lab/config-repo.git
git push -u origin main
git push origin --tags
```

Inspect the remote and refs:

```bash
git remote -v
git branch --all
git tag --list
git log --oneline --decorate --all
```

The expected result includes the `origin` remote, `main` branch, `release-v1` tag, and the initial commit. You can verify the bare repository with:

```bash
git --git-dir=/tmp/spring-config-lab/config-repo.git show-ref
```

## 6. Creating an Experimental Branch with Different Configuration

Create the `feature-test` branch from the first commit:

```bash
git switch -c feature-test
```

On this branch, change the production timeout to `6s`:

```yaml
checkout:
  timeout: 6s
  max-retries: 3
service:
  banner: order-feature-test
```

Write the changes to `order-service-production.yml`, then commit and push the branch:

```bash
git add order-service-production.yml
git commit -m "Tune production timeout on feature branch"
git push -u origin feature-test
```

The `feature-test` branch now has a commit diverging from `main`, while still based on the same initial snapshot. The `release-v1` tag continues pointing to the initial commit.

## 7. Creating a New Commit on `main`

Switch back to `main`:

```bash
git switch main
```

Change the production timeout to `7s`:

```yaml
checkout:
  timeout: 7s
  max-retries: 2
service:
  banner: order-main-latest
```

Commit and push:

```bash
git add order-service-production.yml
git commit -m "Update production timeout on main"
git push origin main
```

At this point, the three labels have different contents:

| Label | `checkout.timeout` in `production` profile | `service.banner` |
|---|---:|---|
| `release-v1` | `5s` | `order-production` |
| `feature-test` | `6s` | `order-feature-test` |
| `main` | `7s` | `order-main-latest` |

Inspect the state:

```bash
git log --oneline --decorate --all
git show release-v1:order-service-production.yml
git show feature-test:order-service-production.yml
git show main:order-service-production.yml
```

The `git show` commands confirm the contents of each ref before bringing Config Server into the test.

## 8. Configuring Spring Cloud Config Server to Point to the Bare Repository

The Config Server application requires the `spring-cloud-config-server` dependency and `@EnableConfigServer` enabled on the application class.

Example Config Server `application.yml`:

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
          uri: file:///tmp/spring-config-lab/config-repo.git
          default-label: main
          clone-on-start: true
          refresh-rate: 0
```

Notable properties:

| Property | Purpose |
|---|---|
| `git.uri` | Path to the bare Git repository |
| `git.default-label` | Default label when a request does not specify one; the lab sets `main` explicitly |
| `git.clone-on-start` | Instructs Config Server to clone the repository at startup to catch errors early |
| `git.refresh-rate` | Minimum interval between fetches; `0` requests a fetch per request in this lab |

`refresh-rate: 0` is convenient for a hands-on lab because you can immediately query again after pushing a new commit. In real environments, choose a fetch frequency appropriate for Git server load and desired update latency.

### `file://` Paths Across Operating Systems

| Operating System | Example URI |
|---|---|
| Linux | `file:///srv/config-lab/config-repo.git` |
| macOS | `file:///Users/dev/config-lab/config-repo.git` |
| Windows | `file:///C:/spring-config-lab/config-repo.git` |

URIs use `/` forward slashes, even on Windows. If a path contains spaces, encode them as `%20`; ideally, use directories without spaces to minimize errors. The Config Server process must have read permissions on the repository and permissions to create the working clone/cache at the location used by the Git backend.

`file://` is only suitable for local labs or controlled shared filesystems. In production, use a Git server over HTTPS/SSH or an organizationally supported backend; do not point Config Server at a directory that users can modify arbitrarily.

## 9. Starting and Verifying Config Server

Start the Config Server application using your project's build tool. With `clone-on-start` enabled, startup logs should show that the repository was cloned successfully.

If the server runs at `localhost:8888`, test the endpoint:

```bash
curl --fail --silent --show-error \
  http://localhost:8888/order-service/production/main
```

Endpoint format:

```text
/{application}/{profile}/{label}
```

Where:

- `application`: `order-service`.
- `profile`: `production`.
- `label`: `main`, `feature-test`, `release-v1`, or a commit SHA.

The response is Environment JSON containing version metadata and a `propertySources` list. Do not just check for HTTP 200; inspect `version`, `label`, and the values in the property sources to confirm Config Server read the right ref.

## 10. Comparing the `production` and `staging` Profiles

Call the same application and `main` label with two profiles:

```bash
curl --fail --silent --show-error \
  http://localhost:8888/order-service/production/main

curl --fail --silent --show-error \
  http://localhost:8888/order-service/staging/main
```

Observed results:

| Key | `production` Profile | `staging` Profile |
|---|---|---|
| `platform.region` | `ap-southeast-1` | `global` if no staging source overrides it |
| `feature.checkout-enabled` | `true` | `false` if no staging source overrides it |
| `checkout.timeout` | `7s` | `3s` |
| `checkout.max-retries` | `2` | `1` |
| `service.banner` | `order-main-latest` | `order-staging` |

Profile-specific files are only applied when the request includes the corresponding profile. If a key is not declared in a profile-specific file, Config Server can pull the value from the application-specific file or shared context according to property source order.

## 11. Comparing Branch, Tag, and Commit SHA via the API

Call the same application/profile with each label:

```bash
curl --fail --silent --show-error \
  http://localhost:8888/order-service/production/main

curl --fail --silent --show-error \
  http://localhost:8888/order-service/production/feature-test

curl --fail --silent --show-error \
  http://localhost:8888/order-service/production/release-v1
```

Expected results:

- `main` returns timeout `7s`.
- `feature-test` returns timeout `6s`.
- `release-v1` returns timeout `5s`.

Try querying by the commit SHA of the initial snapshot as the label:

```bash
BASE_SHA=$(git rev-parse release-v1)
curl --fail --silent --show-error \
  "http://localhost:8888/order-service/production/${BASE_SHA}"
```

The commit SHA and the `release-v1` tag both point to the initial snapshot, so the expected result is timeout `5s`. This is how you verify the reproducibility of a released configuration version.

Behind a reverse proxy or in other shells, ensure labels are properly URL-encoded. This lab uses a `feature-test` branch without `/` to avoid confusion between path separators and characters inside the label.

## 12. Testing the Default Label

If no label is passed in the request:

```bash
curl --fail --silent --show-error \
  http://localhost:8888/order-service/production
```

Config Server uses the configured `default-label`, which is `main` in this lab. The result should therefore match the `/order-service/production/main` request.

If you want to verify the server's default label, declare `default-label` explicitly rather than relying on defaults that differ across versions or configurations. When a request only specifies application/profile, a default label error can be mistaken for a Git branch issue.

## 13. Checking Property Sources and Precedence

The Environment response contains a `propertySources` list. This is key evidence for determining which file each value comes from.

With the `production` profile, check the relevant sources:

- `application.yml` provides shared configuration.
- `application-production.yml` provides shared configuration for production.
- `order-service.yml` provides application-specific configuration.
- `order-service-production.yml` provides application- and profile-specific configuration.

Config Server merges sources according to application/profile precedence rules. A more specific source can override values from a shared source. Inspect the order of `propertySources` in the response rather than looking only at a single resolved value.

For example, `checkout.timeout` appears in both `order-service.yml` and `order-service-production.yml`; a request for the `production` profile should use the profile-specific value. If the response is unexpected, check the filename, profile in the URL, label, and property source order.

Do not rely solely on `curl` returning HTTP 200 to conclude that profiles are working properly. A successful request could still be using the default profile if the client/request did not send the expected profile.

## 14. Testing Branch Changes After Config Server Is Running

Because `refresh-rate` in this lab is set to `0`, after pushing a new commit to `main`, calling the endpoint with label `main` again lets you observe the new value.

Try updating `order-service-production.yml` on `main`:

```yaml
checkout:
  timeout: 8s
  max-retries: 2
service:
  banner: order-main-second-update
```

Commit and push:

```bash
git add order-service-production.yml
git commit -m "Raise production timeout for config watch test"
git push origin main
```

Query again:

```bash
curl --fail --silent --show-error \
  http://localhost:8888/order-service/production/main
```

The expected value is `8s`. The `feature-test` and `release-v1` labels must still return `6s` and `5s`, respectively. If the result does not change, check fetch logs, repository URI, label, `refresh-rate`, and whether the push succeeded.

If `refresh-rate` is a positive number, Config Server may not re-fetch immediately after a push. Wait for the configured fetch interval to elapse or use an appropriate test setting; do not assume the Git backend is broken just because the response does not change right away.

## 15. Using a Config Client for End-to-End Verification

Once the Config Server API is working, you can run a small Config Client application to verify Config Data import.

Dependency:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-config</artifactId>
</dependency>
```

Example client `application.yml`:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:http://localhost:8888"
```

Activate the profile and label via environment variables:

```bash
export SPRING_PROFILES_ACTIVE=production
export SPRING_CLOUD_CONFIG_LABEL=feature-test
```

Start the client. It should receive the `order-service` configuration for the `production` profile and `feature-test` label; `checkout.timeout` is expected to be `6s` given the lab branch state created earlier.

You can switch the label to `release-v1` or `main` to verify the client picks up the right version. If you need to observe the values, use an internal endpoint or runner that only returns non-sensitive keys, and never expose the full Environment over the network.

## 16. Suggested Test Matrix

| Test Case | Request or Action | Expected Result |
|---|---|---|
| Default profile | `/order-service/default/main` | Includes shared and default application config; no production/staging profile-specific sources |
| Production profile | `/order-service/production/main` | Has production values; timeout `7s` before the second update commit |
| Staging profile | `/order-service/staging/main` | Timeout `3s`, retry `1` |
| Experimental branch | `/order-service/production/feature-test` | Timeout `6s` |
| Release tag | `/order-service/production/release-v1` | Timeout `5s` |
| Commit SHA | `/order-service/production/{BASE_SHA}` | Timeout `5s` |
| Default label | `/order-service/production` | Uses `default-label: main` |
| Main branch after new commit | `/order-service/production/main` | Timeout updates to `8s` once the server has fetched |
| Non-existent branch | `/order-service/production/no-such-label` | Error indicating label/ref not found; check response and server logs |
| Non-existent application | `/unknown-service/production/main` | May return an Environment with only shared sources or an error depending on backend; inspect property sources |

Save test results as a table or test report for the lab environment. Do not include responses containing secrets in logs or artifacts.

## 17. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Config Server cannot clone repository | Wrong `file://` URI, non-existent path, or process lacks read permission | Check absolute URI, filesystem permissions, and clone-on-start logs |
| Bare repository has no `main` branch | Branch not pushed yet or branch has a different name | Run `git branch -a` in the working tree and `show-ref` in the bare repo |
| Tag cannot be queried | Tag not pushed or does not point to a commit present in the remote | Run `git push origin --tags`, check `git show-ref --tags` |
| Commit SHA cannot be queried | Wrong SHA or commit missing from the repository cloned by the server | Use `git rev-parse`, verify the commit was pushed/is reachable from the remote |
| `main` still returns old value | Server has not fetched, `refresh-rate` is positive, or request uses wrong label | Check fetch logs, refresh-rate, version, and full endpoint URL |
| `production` profile not applied | Wrong filename or request missing the production profile | Check `order-service-production.yml` and the `/production/` URL segment |
| Key has an unexpected value | Property source precedence or misnamed application/profile file | Read all `propertySources` and compare each source |
| Local Windows URI error | Backslashes used or URI missing `/` after scheme | Use `file:///C:/...` format and encode spaces |
| Clone locked or permission error | Config Server cannot create/read the clone/cache directory | Check the process user and permissions on the working directory |
| Client receives different config than curl | Client uses a different application/profile/label or local property source overrides | Check environment variables, Config Data import, and client logs |

## 18. Cleaning Up the Lab

When finished, stop Config Server and the client. The bare repository and working tree are only test data; you can delete the dedicated lab directory:

```bash
rm -rf /tmp/spring-config-lab
```

On Windows, delete the exact `C:\spring-config-lab` directory after confirming it contains no other data. Never run deletion commands with unverified path variables or on real repository directories.

## 19. Completion Checklist

- [ ] Created a dedicated working repository and bare remote.
- [ ] Configured Git identity for lab commits.
- [ ] Created `application.yml` and `application-production.yml`.
- [ ] Created `order-service.yml`, `order-service-production.yml`, and `order-service-staging.yml`.
- [ ] Created the initial commit and `release-v1` tag.
- [ ] Created the `feature-test` branch with different values.
- [ ] Created a new commit on `main` with values different from the branch/tag.
- [ ] Pushed branches and tags to the bare remote.
- [ ] Config Server pointed to the correct `file://` URI and cloned successfully.
- [ ] Called the API with application, profile, and each label.
- [ ] Checked property source order and profile-specific values.
- [ ] Verified `default-label` and commit SHA.
- [ ] Tested pushing a new commit after the server started.
- [ ] Verified how `refresh-rate` affects when the server sees new commits.
- [ ] Tested Config Client import end-to-end if a sample application is available.
- [ ] Stopped applications and cleaned up the dedicated lab directory.

## 20. Learning Outcomes

After this lesson, learners should be able to:

- Set up a temporary Git repository with a working tree and bare remote.
- Create and distinguish between branches, tags, and commit SHAs.
- Organize configuration files by Spring Cloud Config application and profile.
- Configure Config Server with a Git backend via a `file://` URI.
- Query the Environment by application/profile/label and read property sources.
- Explain why the same application/profile can return different values depending on branch, tag, or commit.
- Diagnose clone errors, filesystem permissions, fetch intervals, wrong profiles, and wrong labels.
- Use the lab to test configuration changes without impacting production repositories.

**Self-check:** After setting up the lab, `/order-service/production/main` returns `7s`, `/feature-test` returns `6s`, and `/release-v1` returns `5s`. Explain which commits/refs these values come from, how to verify them with `git log` and `git show`, and describe what to check if you just pushed a new commit to `main` but Config Server still returns `7s`.

## References

- [Spring Cloud Config — Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config — Serving Configuration](https://docs.spring.io/spring-cloud-config/reference/server/serving-configuration.html)
- [Spring Cloud Config Client — Config Data Import](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Git — git init](https://git-scm.com/docs/git-init)
- [Git — git branch](https://git-scm.com/docs/git-branch)
- [Git — git tag](https://git-scm.com/docs/git-tag)
