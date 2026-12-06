# Execution User, Filesystem Permissions, and Elevated Privileges

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides hands-on design of GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery workflows safely.

A CI/CD job executes commands inside an environment prepared by GitLab Runner and its executor. Each command runs under a specific operating system identity with permissions to read, write, create, or execute files according to that environment's configuration. If this identity lacks the needed permissions, the job can hit `Permission denied` errors, fail to produce artifacts, or unintentionally create files with ownership that causes issues for subsequent jobs.

After this lesson, learners will be able to identify the execution account per executor, read filesystem permissions and file ownership, troubleshoot workspace access errors, distinguish ordinary user permissions from elevated privileges, and design runners following the principle of least privilege.

## 1. Who Executes Commands Inside a Job?

GitLab orchestrates the pipeline and assigns jobs to a Runner. The Runner and executor create the environment where `before_script`, `script`, and `after_script` commands run. The process identity depends on the executor, Runner configuration, image, and operating system.

| Executor | Common Execution Identity | Where to Check Permissions |
| --- | --- | --- |
| Shell | Operating system account running the GitLab Runner service, typically `gitlab-runner` or `gitlab_ci_multi_runner` on Linux depending on installation method | Workspace on the runner machine, home directory, host-installed tools, and OS resources |
| Docker | User inside the container, usually per the image's `USER` directive or executor config; images without a declared user often run as root inside the container | Container filesystem, mounted volumes, Docker daemon, and host resources reachable through mounts |
| Kubernetes | Container user in the pod, per the image and configured `securityContext` | Container filesystem, volumes, pod security context, service account, and cluster permissions |
| SSH | Login account on the target machine via SSH | Workspace, filesystem, commands, and resources on the remote machine |

You cannot deduce the execution account from the executor name alone. For instance, using the Docker executor does not mean all commands run as root; an image may declare `USER app`, or Runner/Kubernetes configuration may enforce a different identity. Check the actual identity directly inside the job.

```mermaid
flowchart TD
    A[GitLab assigns job] --> B[Runner selects executor]
    B --> C[Executor creates environment]
    C --> D[Determine user, UID, and GID]
    D --> E[Job reads/writes/executes files]
    E --> F{Effective permissions allow?}
    F -- Yes --> G[Continue script]
    F -- No --> H[Permission denied or operation fails]
    H --> I[Inspect owner, mode, ACL, mounts, and security context]
```

```yaml
inspect-identity:
  script:
    - whoami || true
    - id || true
    - pwd
    - echo "Project directory: $CI_PROJECT_DIR"
```

On Linux, `whoami` prints the username and `id` prints the UID, GID, and supplementary groups. Some minimal images omit `whoami` or `id`; in those cases, use equivalent tools or inspect the image and Runner configurations. On Windows executors, use `whoami` in PowerShell/CMD to identify the account and inspect ACLs using Windows tools.

## 2. User Permissions on the Filesystem

On Unix/Linux systems, each file and directory typically has an owner (user), an owning group (group), and permission bits for three classes: owner, group, and others. The three basic permissions are:

- `r` (read): read file contents; for directories, allows listing entry names when combined with required permissions.
- `w` (write): modify file contents; for directories, allows creating, deleting, or renaming entries when permissions and other conditions permit.
- `x` (execute): run executable files; for directories, allows traversing/accessing child entries when their names are known.

Example:

```text
-rw-r----- 1 builduser app  1200 package.json
drwxr-x--- 2 builduser app  4096 dist
```

On the first line, owner `builduser` has read/write permissions; group `app` has read permission; others have no permissions. On the second line, the owner can read, write, and traverse the directory; the group can read and traverse; others have no permissions.

`ls -l` displays permissions and owner/group names; `ls -ln` displays numeric UIDs/GIDs. `stat` shows additional file metadata:

```bash
whoami
id
pwd
ls -ld "$CI_PROJECT_DIR"
ls -ln "$CI_PROJECT_DIR"
stat "$CI_PROJECT_DIR/package.json"
```

A process can access a file only when its effective permissions allow it. Access can also be affected by ACLs, mount options, SELinux/AppArmor, parent directory permissions, and container or host policies. Therefore, seeing that a file exists does not guarantee a process can read or write it.

### Parent Directory Permissions

To open a file, a process needs traverse (`x`) permission on every parent directory in the path. To list entry names inside a directory, both `r` and `x` are normally needed. To create or delete entries inside a directory, `w` and `x` on that directory are normally required.

For example, `builduser` might have read permission on `dist/app.js`, yet if a parent directory denies traversal, the operation still fails. When encountering `Permission denied`, check the entire path rather than only the mode of the final file.

### UID and GID

Linux uses UIDs to identify users and GIDs to identify groups. Two containers can display different usernames while sharing the same numeric UID; conversely, the same username in two images can map to different UIDs. The kernel evaluates permissions based on numeric IDs and process credentials rather than display name strings.

This matters when the Runner mounts a workspace from the host into a container. If the container creates files with UID 0 or a UID mismatched with the host user, files may appear with unexpected ownership when viewed from the host or another job. Compare numeric UIDs/GIDs with `id` and `ls -ln` to find the cause.

## 3. Identity and Permissions by Executor

### Shell Executor

With the Shell executor, the Runner executes commands directly on the host under the Runner's service account. On Linux, this account is typically dedicated and granted access to the workspace and necessary tools.

This means a job can access any resource the service account is allowed to reach on the host: configuration files, shared directories, sockets, processes, or internal networks. The Shell executor does not create a separate filesystem boundary per job like an isolated container. Running untrusted code on a Shell runner therefore poses risks to the host and other jobs.

Check the service account and workspace permissions before use:

```bash
id gitlab-runner
ls -ld /builds
ls -ld /builds/group/project
```

Actual paths depend on `builds_dir` and Runner configuration. Never grant the Runner account read/write access across the entire host just to work around a project permission error. Grant permissions only on the required workspace or resources.

### Docker Executor

The Docker executor runs jobs inside containers. The identity inside the container is usually determined by the image's `USER` directive or executor configuration. If an image does not specify a user, processes may run as root inside the container. Root inside a container must not be assumed harmless: effective capabilities depend on Linux capabilities, namespaces, volume mounts, the Docker daemon, and security configuration.

Example Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY --chown=10001:10001 package*.json ./
RUN npm ci --omit=dev
COPY --chown=10001:10001 . .
USER 10001:10001
CMD ["node", "src/index.js"]
```

The `USER` directive sets the default user for subsequent processes in the container. `COPY --chown` ensures copied files have matching ownership. In a pipeline, the Runner may mount the workspace into the container; ensure the container user has required permissions on mounted paths.

If the container runs as UID 10001 while the host-mounted workspace only allows writes from another UID, build commands can fail. Switching the entire job to root as a quick fix can leave root-owned files inaccessible to later steps. The sustainable fix is aligning UID/GID, group membership, or workspace permissions per Runner policy.

### Kubernetes Executor

The Kubernetes executor creates pods to run jobs. Process identity inside containers can be controlled via `securityContext` at the pod or container level, such as `runAsUser`, `runAsGroup`, `runAsNonRoot`, and `fsGroup`. Actual settings are usually managed by Runner/cluster administrators.

Example snippet of Kubernetes pod/container security context configuration:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  fsGroup: 10001
```

`runAsUser` and `runAsGroup` define the process UID/GID; `runAsNonRoot` requires the container to run as a non-root user; `fsGroup` can influence access permissions on mounted volumes where supported by Kubernetes. Exact behavior depends on volume type, CSI driver, and cluster security policies.

Do not add permission overrides into job definitions if the Runner disallows them or cluster policies forbid them. Coordinate with infrastructure administrators to confirm the effective security context and permissions on persistent or ephemeral volumes.

### SSH Executor

The SSH executor connects to a target machine using the SSH account configured for the Runner. Scripts run on the remote machine under that login account's permissions. Files in the workspace, home directory, and other resources follow the target machine's filesystem permissions.

If a job needs to deploy to `/srv/app`, the SSH account must have appropriate permissions on that directory or invoke a tightly controlled privileged deployment mechanism. Avoid using an SSH account with full host administrative rights when the job only needs to write to one application directory.

## 4. Checking Permissions Inside a Job

When a job encounters access errors, verify identity, paths, permissions, and operations using low-impact inspection commands before changing permissions:

```yaml
check-workspace-permissions:
  script:
    - whoami || true
    - id || true
    - pwd
    - ls -ld "$CI_PROJECT_DIR"
    - ls -ln "$CI_PROJECT_DIR"
    - test -r "$CI_PROJECT_DIR/.gitlab-ci.yml" && echo "readable"
    - test -w "$CI_PROJECT_DIR" && echo "writable"
    - test -x "$CI_PROJECT_DIR" && echo "searchable"
```

`test -r`, `test -w`, and `test -x` verify read, write, and traverse/execute access under current credentials. They are more reliable than guessing from account names. If a check fails, record the path and owner/group/mode details to identify the exact missing permission layer.

On Windows runners, check identity with `whoami`, ACLs with `icacls`, and permissions of the service account. Unix mode bits do not fully describe Windows permissions; use tools appropriate to the execution OS.

### Fixing Permissions at the Right Scope

If a job needs to execute a script that lacks the execute bit, set the permission in the repository or before invoking the script:

```yaml
run-build-script:
  script:
    - chmod u+x scripts/build.sh
    - ./scripts/build.sh
```

If a job needs to create an output directory, create it inside a workspace location where the user has write access:

```yaml
package-app:
  script:
    - mkdir -p "$CI_PROJECT_DIR/dist"
    - ./scripts/package.sh "$CI_PROJECT_DIR/dist"
```

`chmod` modifies mode bits only when the user owns the file (or has sufficient privilege) and the filesystem allows it. Regular users cannot `chown` files to an arbitrary owner; changing ownership normally requires admin rights or specific capabilities. Never run `chmod -R 777` across a workspace or system directory as a blanket workaround: it grants overly broad permissions, weakens isolation, and can introduce file-tampering vulnerabilities.

## 5. Elevated Privileges: Root, Sudo, and Privileged Containers

Elevated privileges allow a process to perform actions unavailable to ordinary users, such as installing system packages, changing file ownership, mounting filesystems, or controlling host resources. These privileges must be granted deliberately.

### Root and Sudo

On Linux, root (UID 0) holds broad administrative authority on the system. `sudo` allows authorized users to run commands under another identity, typically root, according to `sudoers` policy. Not every runner has `sudo` installed or permitted; a Shell Runner account may lack sudo access, while a container running as root can still be constrained by capabilities and namespaces.

Do not add `sudo` to scripts assuming it will always work. If a job needs extra dependencies, prefer an image with the tools preinstalled or build a dedicated image in a build step. If host actions are required, administrators should provide a narrow, controlled deployment command rather than granting unrestricted sudo to all jobs.

### Docker Privileged Mode and the Docker Socket

Docker privileged mode grants containers very broad extra privileges, disabling many protective boundaries that standard containers rely on. Mounting the host's Docker socket into a job is similarly sensitive: processes can send commands to the Docker daemon and typically launch containers with deep host access.

Needing to build container images does not automatically mean privileged mode is required. Evaluate unprivileged builders or dedicated build services suited to your infrastructure. Enable `privileged` only with a clear technical requirement, restrict the runner to trusted projects and pipelines, and understand the host access the job can obtain.

### Linux Capabilities and Allow Privilege Escalation

Linux capabilities split root's administrative powers into finer-grained privileges. A container can run as a non-root user while retaining certain capabilities; conversely, a root container can have capabilities dropped. On Kubernetes, `allowPrivilegeEscalation: false` prevents processes from gaining extra privileges through certain mechanisms, though it does not replace restricting user IDs, capabilities, volumes, and pod permissions.

Do not rely solely on `whoami` to conclude a job is low-privilege. Inspect security contexts, capabilities, privileged mode, mounts, and the service account granted by the executor.

## 6. Workspace, Artifacts, and File Ownership

Jobs can create files in the workspace and save them as artifacts. File ownership and mode bits at creation time can affect downstream processing, especially when using volumes or reused workspaces.

For instance, a build job running as UID 0 in a container might write `dist/app.tar.gz` owned by root onto a host-mounted volume. A subsequent job running as an unprivileged user may be able to read the file if mode allows, yet fail to overwrite or remove it if directory permissions forbid it. In another case, a file with mode `600` owned by a mismatched UID may be unreadable to the next job.

Verify ownership and modes before packaging artifacts:

```yaml
build-artifact:
  script:
    - ./build.sh
    - ls -ln dist
    - chmod -R u=rwX,go=rX dist
  artifacts:
    paths:
      - dist/
```

The `chmod` command above grants read/write (plus execute/traverse where applicable) to the owner and read/traverse to group/others as specified; it does not change ownership. Choose modes appropriate to the data type and security policy. Never include secrets or temporary files containing sensitive information in artifacts.

For jobs running in ephemeral containers or pods, workspaces may be recreated per job. Artifacts downloaded by GitLab into a downstream job's workspace do not necessarily preserve original host ownership or mode bits across all executors and transfer paths. When specific permissions are required, verify and set them in the receiving job per policy instead of relying on UID assumptions across environments.

## 7. Trust Boundaries and the Principle of Least Privilege

Code inside a repository can alter the scripts executed by a Runner. Anyone able to edit `.gitlab-ci.yml` or invoked scripts can act on any resources reachable by the job's execution identity. Consequently, broadly privileged runners must be treated as part of the trusted computing boundary.

Apply the following principles:

1. **Use dedicated accounts:** do not run a Shell Runner under personal accounts or host administrator accounts without explicit justification.
2. **Restrict workspaces:** grant read/write access only to the project directory and genuinely required resources.
3. **Separate runners by trust level:** build/test runners for untrusted code must not share host privileges with production deployment runners.
4. **Limit elevated privileges:** avoid privileged mode, the Docker socket, host mounts, and unrestricted sudo; when unavoidable, isolate runners and restrict allowed projects/refs.
5. **Protect secrets:** use protected variables/secrets and expose them only to required jobs, refs, and environments; never write secrets to artifacts or logs.
6. **Control fork/MR pipelines:** do not run untrusted code on runners with access to secrets or internal infrastructure without adequate isolation.
7. **Keep environments reproducible:** standardize images and UIDs/GIDs, clean workspaces properly, and avoid arbitrary permissive overrides.

Seeing a runner online and jobs passing does not prove the permission model is safe. A pipeline might succeed only because it runs as root or with overly broad filesystem permissions, creating major exposure for the host and other data. Evaluate both execution correctness and the scope of privileges granted to the job.

## 8. Diagnosing Common Permission Errors

| Symptom | Possible Cause | Investigation and Resolution |
| --- | --- | --- |
| `Permission denied` reading a file | User lacks `r`, lacks `x` on a parent directory, or is blocked by ACL | Check `id`, `ls -l`, `namei -l`/ACLs, and permissions across the entire path |
| Cannot create directory in workspace | User lacks write permission on parent directory or mount is read-only | Check owner/group/mode, mount options, and security context |
| Script exists but fails to execute | Missing execute bit, invalid shebang, or filesystem mounted `noexec` | Check `ls -l`, shebang line, and mount options; invoke via interpreter if appropriate |
| Generated files owned by root | Container or job ran as UID 0 on a mounted workspace | Check `id` and `ls -ln`; align UID/GID or fix image/Runner user policy |
| Downstream job cannot read artifact | Mode too restrictive, mismatched UID/GID, or file omitted from artifact | Check permissions in receiving job and `artifacts:paths`; set proper mode before upload |
| `sudo` fails | User not in sudoers, sudo not installed, or policy forbids it | Use an image with preinstalled tools or ask admins for a narrowly scoped operation |
| Docker job denied privileges | Missing capability, daemon/socket disallowed, or privileged disabled | Identify build requirements; choose an appropriate builder or controlled dedicated runner |
| Job fails on only one runner | Differing UID/GID, mounts, ACLs, or executor configs across runners | Compare identity, filesystem, and environment configs between runners |

A concise diagnostic workflow:

1. Print process identity (`whoami`, `id`) and current working directory (`pwd`).
2. Identify the denied file/directory and inspect permissions along the entire path.
3. Check numeric owner/group IDs, ACLs, mount options, and user namespaces if present.
4. Identify the executor and how the workspace is mounted or created.
5. Grant only the minimum required permission; re-run the job and verify output ownership and modes.

## 9. Takeaways When Designing Runners and Jobs

- Every job command runs under an OS identity determined by the executor, image, and Runner configuration.
- The Shell executor uses the host service account; Docker/Kubernetes use container/pod users and security contexts; SSH uses the account on the target host.
- Filesystem permissions depend on UID/GID, owner, group, mode, ACLs, parent directory permissions, and mount/security policies.
- Root, sudo, privileged containers, the Docker socket, and Linux capabilities can substantially expand job privileges.
- Files created by a job can carry ownership/modes affecting artifacts or subsequent steps; verify them in both producing and consuming jobs.
- Enforce least privilege, separate runners by trust level, and protect secrets; never use broad permissions to mask filesystem misconfigurations.

By clearly identifying the execution user, filesystem permissions, and elevated privileges, pipeline designers can select suitable executors, resolve permission errors methodically, and limit the impact of CI/CD code on runner machines and deployment infrastructure.
