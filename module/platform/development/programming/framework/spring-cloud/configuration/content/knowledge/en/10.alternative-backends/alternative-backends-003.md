# Distinguishing the Native Backend from a Git Repository with a File URI

Spring Cloud Config Server can read configuration directly from files on the filesystem using the **native backend**, or read from a Git repository using the **Git backend**. Both can involve URIs starting with `file:`, but they are not the same mechanism. The native backend uses `file:` to specify a location containing YAML or properties files; the Git backend uses `file:` as the address of a Git repository that the server must clone or fetch.

The key distinction lies in the configuration property and the target content:

- `spring.cloud.config.server.native.search-locations` points to a directory or classpath containing ordinary configuration files.
- `spring.cloud.config.server.git.uri` points to a Git repository containing Git metadata and history, even when that repository resides on the same machine as Config Server.

Understanding this difference helps avoid backend misconfiguration, choose the right versioning model, and design appropriate access permissions.

## 1. Why Are These Two Approaches Easily Confused?

Both configurations below use the `file` scheme, but the target objects are different:

```yaml
# Native backend: file: points to a directory containing configuration files
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - file:/srv/config-files
```

```yaml
# Git backend: file: points to a Git repository
spring:
  cloud:
    config:
      server:
        git:
          uri: file:///srv/git/config-repo.git
```

In the first example, `/srv/config-files` only needs to contain files such as `application.yml`, `order-service.yml`, or `order-service-production.yml`. There is no need to initialize a Git repository.

In the second example, `/srv/git/config-repo.git` must be a valid Git repository. Simply placing YAML files into a directory and using that path as a Git URI will not turn the directory into a repository. The Git backend needs to read refs and the object database to resolve branches, tags, or commits.

You can remember the rule: **native looks for files; Git looks for repository versions**. The `file:` prefix only describes how to access the filesystem; the `native.search-locations` or `git.uri` property determines how Config Server interprets the resource.

## 2. Native Backend: Reading a Configuration Directory Directly

The native backend is suitable when configuration is provided as files in the filesystem or classpath of Config Server. To enable it, Config Server must run with the `native` profile.

Configuration example:

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - file:/srv/config-files
            - file:/srv/config-files/{application}
```

`search-locations` defines where Config Server searches for files. Placeholders such as `{application}`, `{profile}`, and `{label}` can be used to organize paths by application name, profile, or label. Declare only the paths you need and verify actual results via the API, especially when multiple search locations contain files with identical names.

If no custom search location is declared, the native backend has default classpath locations such as `classpath:/` and `classpath:/config`. For configuration deployed outside the application, declare explicit paths to avoid depending on content packaged inside the JAR or the process working directory.

A simple directory structure might look like:

```text
/srv/config-files/
├── application.yml
├── application-production.yml
├── order-service.yml
├── order-service-production.yml
├── inventory-service.yml
└── inventory-service-production.yml
```

Files are read directly from this location. Operators can update files via a filesystem deployment workflow, artifact synchronization, or volume mounts. The native backend does not require Git, does not clone repositories, and does not provide commit history.

### The Native Backend and Labels

The native backend does not have Git's branch, tag, or commit semantics. If a search location configuration includes `{label}`, the label value is used as part of the path according to directory conventions organized by the operations team. For example:

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - file:/srv/config-files/{label}
```

In this layout, the label `release-2026.11` can map to the directory `/srv/config-files/release-2026.11`. However, Config Server does not perform a Git checkout or verify history for that directory. Creating versions, protecting directories, rolling back, and controlling changes are the responsibility of the filesystem deployment workflow.

## 3. Git Backend with `file://` URI: Reading a Local Git Repository

The Git backend is commonly used with a remote Git server over HTTPS or SSH. However, the backend can also access a repository located on the filesystem of the machine running Config Server via a `file:` URI.

Example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: file:///srv/git/config-repo.git
          default-label: main
          clone-on-start: true
```

In this example:

- `uri` points to a local Git repository.
- `default-label` specifies the default label when the client does not send one.
- `clone-on-start` instructs Config Server to check and clone the repository at server startup, helping detect URI or permission errors early.

The target repository must be initialized and have commits/branches matching the expected label. A bare repository is usually well suited as a local Git source because it has no working tree with a checked-out branch. You can create a bare repository and clone a working copy for updates:

```bash
git init --bare /srv/git/config-repo.git
git clone /srv/git/config-repo.git /srv/work/config-repo
cd /srv/work/config-repo
git switch -c main
# Add configuration files, then commit and push the main branch
git add .
git commit -m "Add initial configuration"
git push -u origin main
```

The example above creates the `main` branch to match `default-label: main`. After adding or editing configuration files in the working copy, create a commit and push the branch to the bare repository. Config Server reads this repository using the Git backend, so you can still use branches, tags, and commits as labels just as when the Git source lives on a remote Git server.

### Writing File URIs

For absolute paths on Unix-like systems, a URI of the form `file:///srv/git/config-repo.git` represents a local filesystem path. On Windows, URIs typically take the form `file:///C:/config/config-repo.git`; use forward slashes `/` per URI syntax and check how the Git library resolves paths in the runtime environment.

Do not confuse `file:///path/to/repo` with `file://host/path`. The first form points to a local path on the Config Server machine. The form with a host is a URI with an authority and may not be supported as a remote filesystem in the way you expect. If the repository is on another machine, using HTTPS or SSH is usually preferable; if using a network share, mount it into the machine/container filesystem and test actual access permissions.

## 4. Comparing the Two Backends

| Criterion | Native Backend | Git Backend with `file://` URI |
|---|---|---|
| Primary property | `native.search-locations` | `git.uri` |
| Target object | Directory/classpath containing YAML or properties files | Local Git repository |
| Requires Git metadata | No | Yes |
| Activation | `native` profile | Git backend configuration; typically the default Git backend |
| Configuration versioning | Self-managed via directory structure and deployment workflow | Branches, tags, commits |
| Change history | No built-in Git history | Has Git commit history and diffs |
| Update mechanism | Replace files or update volume/artifact | Commit/push to repository; Git backend fetches according to its mechanism |
| Rollback | Restore previous version of files or directory | Select a known-good tag, branch, or commit |
| Filesystem permissions | Server account needs read access to search locations | Server account needs read access to repository and Git metadata |
| Suitable use cases | Simple configuration packaged with deployment or managed by filesystem | Needs history, Git labels, and review/release workflow |

Both backends can still be combined in an intentional architecture via a composite environment repository, though you must understand repository precedence order and test property sources. For a typical Config Server, choose one backend explicitly to avoid accidentally running the `native` profile when expecting the Git backend or vice versa.

## 5. Clients Call the Same API Regardless of Backend

Config Clients generally do not need to know whether Config Server is reading files directly or reading a Git repository. Clients send the application, profile, and label; the server is responsible for resolving the data source.

Request example:

```text
/{application}/{profile}/{label}
```

With the Git backend, a label such as `main` or `config-release-2026.11.0` can point to a Git branch or tag. With the native backend, a label only has meaning according to how search locations use the `{label}` placeholder or configured storage rules.

Endpoint call example:

```bash
curl --fail --silent --show-error \
  "https://config.example.internal/order-service/production/main"
```

This is a generic endpoint example; the response may contain internal configuration or secrets. In real environments, use authentication and TLS, and do not print or store sensitive responses in logs. When verifying a backend, confirm the `name`, `profiles`, `label` metadata and the matching property sources.

## 6. Updates and Reproducibility

With the native backend, content is read from files in search locations. When files change, visibility of new values depends on how the filesystem is updated, how deployments are performed, and the reading/caching behavior of the version in use. The native backend does not fetch Git and cannot use a commit SHA to reproduce content. If rollback is needed, operations must retain released artifacts or directory snapshots.

With the Git backend, Config Server uses Git to resolve labels and synchronize the repository according to backend settings. You can manage `refresh-rate`, branches, tags, and commits as needed. A mutable branch like `main` can point to new commits over time; release tags or specific commits are better suited when production configuration reproducibility is required.

When using a local Git URI, you still need to update the bare repository or source repository properly. Modifying files in a separate working directory does not automatically change the repository that Config Server is reading. You must commit and push to the repository specified by the URI, then verify that Config Server sees the new commit according to its fetch/cache policy.

## 7. Access Permissions and Security

With the native backend, the OS account running Config Server must have read access to the search locations. Mount only the necessary directories, prefer read-only mounts, and do not place secret files in directories that can be served to multiple clients. If using placeholders in paths, constrain application/profile/label inputs and restrict search locations to permitted configuration areas.

With the Git backend over `file://`, the account running Config Server must have read access to the repository and Git metadata. Local URIs do not use Git server SSH/HTTPS authentication; access is governed primarily by filesystem permissions, user/group ownership, mounts, and host policies. Restrict repository read permissions and prevent unrelated processes from modifying refs or the object database.

For both backends:

- Protect Config Server endpoints with TLS, authentication, and appropriate authorization.
- Do not store plaintext passwords, tokens, or private keys in widely distributed configuration files.
- Do not expose Actuator endpoints that can reveal property sources.
- Grant access only to workloads that need to read configuration.
- Track file changes or Git commits and retain release audit trails.

## 8. Running Multiple Config Server Instances

If Config Server has multiple replicas, each instance must see a consistent configuration source.

With the native backend, if each container has its own filesystem, updating a file on one instance does not automatically give other instances the new content. You can use immutable images/artifacts or mount a shared volume in an appropriate mode, then deploy uniformly across replicas.

With the Git backend using `file://`, every replica must be able to access the source repository in the same state. If each replica maintains an independent local repository copy, define an update and synchronization strategy to avoid serving different labels or commits. For distributed systems, a remote Git server over HTTPS/SSH is usually easier to govern and audit than sharing a repository over a filesystem.

Do not assume an absolute host path automatically exists inside containers or across all nodes. Check mounts, UID/GID, read permissions, volume availability, and deployment behavior when pods are recreated.

## 9. Common Errors and Diagnosis

| Symptom | Common Cause | Resolution |
|---|---|---|
| Native backend cannot find files | `native` profile not activated, wrong `search-locations`, or server lacks read permission | Check active profile, absolute path, and filesystem permissions |
| Git backend reports clone/read repository error | URI points to a non-Git directory or server user lacks permissions | Verify repository metadata, refs, URI, and read permissions |
| Using `file:` but Config Server behaves unexpectedly | File URI placed on the wrong property or wrong backend selected | Native uses `native.search-locations`; Git uses `git.uri` |
| Git label not found | Branch/tag does not exist in source repository or wrong `default-label` | Check refs and labels in the target repository |
| Native file updated but API returns old values | Server reads a different location, volume has not updated, or cache/other instance | Check search locations, mounts, and responses from each replica |
| New commit in local working copy not seen by server | Not pushed to the repository pointed to by `file://` or backend has not fetched | Check remote path, commit/branch, and Git backend refresh policy |
| Replicas return different configuration | Local filesystems/repositories are out of sync | Use a controlled shared source or deploy the same snapshot to all replicas |

Diagnosis should start from the active backend configuration, then verify the actual path visible to the process, read permissions, and finally endpoint responses by application/profile/label. Do not see a `file:` string and assume the server is using the native backend.

## 10. Which Backend Should You Choose?

Choose the **native backend** when:

- Configuration consists of simple files packaged in the image or mounted from a managed directory.
- Branches, tags, commits, or Git history are not needed to distribute configuration.
- Filesystem update and rollback workflows are already clearly organized.
- Development or testing environments need a simple file source.

Choose the **Git backend with a `file://` URI** when:

- You want to use a local Git repository without needing a remote Git server.
- You need branches, tags, commits, and Git change history.
- There is a clear commit, review, tagging, and rollback workflow.
- Config Server has stable access to the repository on the filesystem.

If multiple teams collaborate on configuration changes and need reviews and independent releases, a remote Git server is usually better suited than sharing a local Git directory. If you only need to read a set of files packaged alongside the application, the native backend can be simpler.

## 11. Backend Verification Checklist

Before putting Config Server into operation, verify:

- [ ] Clearly identified whether the backend to use is native or Git.
- [ ] Native uses `spring.cloud.config.server.native.search-locations` and the `native` profile.
- [ ] Git uses `spring.cloud.config.server.git.uri` pointing to a valid Git repository.
- [ ] The `file:` path is an absolute path actually visible to the Config Server process.
- [ ] The account running the server has read permissions for the target directory or repository.
- [ ] For the Git backend, the default branch/tag/commit exists in the source repository.
- [ ] Tested the endpoint by application, profile, and label.
- [ ] Verified that Config Server replicas see the same data source.
- [ ] A process is in place for secret protection, change review, and rollback.

## 12. Learning Objectives

After this lesson, learners should be able to:

- Explain why native `search-locations: file:` and Git `uri: file://` are two ways of accessing the filesystem with different semantics.
- Configure the native backend to read YAML/properties files directly.
- Configure the Git backend to read a local Git repository using a file URI.
- Recognize Git metadata requirements, branches/tags/commits, and how labels are interpreted by each backend.
- Diagnose path, profile, filesystem permission, Git ref, and multi-replica synchronization issues.
- Choose an appropriate backend based on history, versioning, operational, and security requirements.

**Self-check:** One Config Server has `search-locations: file:/srv/config-files` and another has `git.uri: file:///srv/git/config-repo.git`. Explain what type of data each path must contain, when the `native` profile is required, why having YAML files alone is insufficient for the Git backend, and how to confirm that a release tag can be read from a local repository.
