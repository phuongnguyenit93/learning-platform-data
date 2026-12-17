# Provisioning and Deleting Temporary Secret Files in Execution Environments

Within the `DEVSECOPS_PIPELINE_SECURITY` module, some CI/CD tools must receive secrets as files: SSH keys, TLS certificates, kubeconfigs, registry configs, signing files, package manager credentials, or cloud config files. Secret files allow tools to read credentials in their required format, yet also create an extra copy of the secret on the filesystem. If files are written into workspaces, caches, artifacts, or shared directories, secrets can outlive the job and cross pipeline trust boundaries.

Temporary secret files must be created in a job-private area with unpredictable names, restricted access permissions, short lifetimes, and explicit cleanup procedures. Jobs should receive secrets only at the step that actually needs them. Upon completion or failure, the pipeline deletes the file and its containing directory; ephemeral runners are further destroyed after the job to reduce residual data risk.

The core principle is **minimizing copies, minimizing lifetime, and restricting where secrets can be read**. Deleting files is a necessary control layer, yet does not replace isolated runners, short-lived credentials, least privilege, and revocability.

## 1. When Are Temporary Secret Files Necessary?

Not every secret needs to be written to disk. First, identify the tool's interface and choose the credential-passing method that creates the fewest copies.

| Secret or Tool Type | Preferred Approach | When a File Is Necessary |
|---|---|---|
| Cloud credentials | OIDC/workload identity with short-lived sessions | SDK or tool strictly requires reading a credential/config file |
| SSH keys | SSH agent or remote signing mechanism | Tool only supports `-i path/to/key` |
| TLS certificates and private keys | Secret store, certificate manager, or workload identity | Client requires a certificate/key file pair |
| Kubernetes credentials | OIDC exec plugin or identity integration | Tool requires a temporary kubeconfig |
| Registry/package tokens | Short-lived token via stdin or step-scoped environment variable | Package manager strictly requires reading config files like `.npmrc` or `pip.conf` |
| Artifact signing keys | KMS/HSM or remote signing service | Local signing tool strictly requires reading key/certificate files |
| GPG keyrings | Signing service or agent | Tool requires a dedicated GPG home inside the job |

Avoid creating files solely to pass a value that the tool can safely accept via stdin, sockets, agents, or environment variables. However, environment variables also carry risks: child processes can inherit them, runners may collect diagnostics, and code in the same job can read the environment. Inject secrets only into the step needing them and unset variables after creating the file if no longer needed.

### Do Not Confuse Temporary Files with Temporary Credentials

A randomly named file deleted at the end of a job can still hold a long-lived access key. Temporary files only limit filesystem storage time; they do not shorten credential lifetimes. Prefer short-lived tokens, resource restrictions, and revocability. With OIDC, grant roles bound to the exact repository/ref/workflow/environment and let the provider issue short-lived sessions.

## 2. Choosing File Storage Locations

Do not write secrets into the repository workspace, source directory, build output directory, or any directory that can be packaged into artifacts. Workspaces are commonly inputs to upload, cache, Docker build, or diagnostic steps; a credential file accidentally sitting there can be published.

Prefer a runner-private temporary directory, such as `RUNNER_TEMP` in GitHub Actions or the CI platform's equivalent variable. If the platform provides no dedicated directory, create a randomized directory inside the OS temporary area after verifying permissions and storage policies.

Selection criteria:

- Directory sits outside the workspace and outside uploaded/cached directories.
- Access permissions belong strictly to the job-running account and processes truly needing read access.
- Directory/file names are generated via secure APIs, never derived from branch names, pull requests, or arbitrary inputs.
- Never use directories shared across jobs, repositories, or differing trust levels.
- Temporary disks are encrypted or runners use ephemeral storage with clear lifecycles when handling sensitive secrets.
- Paths contain no secrets, tokens, or personal information; filenames should be neutral.

`/tmp`, `%TEMP%`, or `RUNNER_TEMP` are not inherently secure memory regions. On self-managed runners, these directories may sit on persistent disks and survive after the job ends. Understand host configurations, containers, volume mounts, snapshots, backups, and how the platform reuses runners.

## 3. Creating Directories and Files with Least Privilege on Linux

On Linux, set `umask 077` before creating resources so new files grant read/write only to the owner and new directories grant access only to the owner. Use `mktemp` to generate randomized names atomically rather than assembling fixed names like `/tmp/deploy-key.pem`.

Example creating a temporary SSH key file in a GitHub Actions step:

```yaml
steps:
  - name: Deploy with a temporary SSH key
    env:
      DEPLOY_KEY: ${{ secrets.DEPLOY_KEY }}
    shell: bash
    run: |
      set -euo pipefail
      set +x
      umask 077

      secret_dir="$(mktemp -d "${RUNNER_TEMP:?}/ci-secret.XXXXXX")"
      cleanup() {
        local exit_code=$?
        trap - EXIT
        if [[ -n "${secret_dir:-}" && -d "$secret_dir" ]]; then
          if ! rm -rf -- "$secret_dir"; then
            printf '%s\n' 'Temporary credential cleanup failed' >&2
            if (( exit_code == 0 )); then exit_code=1; fi
          fi
        fi
        exit "$exit_code"
      }
      trap cleanup EXIT
      trap 'exit 130' INT
      trap 'exit 143' TERM

      key_file="$secret_dir/deploy_key"
      printf '%s' "$DEPLOY_KEY" > "$key_file"
      chmod 600 "$key_file"
      unset DEPLOY_KEY

      ssh -o IdentitiesOnly=yes -i "$key_file" \
        -o StrictHostKeyChecking=yes deploy@example.internal true
```

This example illustrates the file lifecycle; replace host, user, and known-hosts configurations with securely managed values. Never disable `StrictHostKeyChecking` to make pipelines run more easily. If a key has a passphrase, use an agent or an appropriate passphrase input step rather than writing passphrases into commands.

Key points:

- The secret is injected only into the step needing it, not placed at the workflow level if other jobs do not need it.
- `umask 077` is set before creating files and directories.
- `mktemp -d` creates a private directory with a randomized name and restricted default permissions.
- `printf '%s'` writes the exact secret content without adding unintended newlines.
- `chmod 600` restricts the key file to owner read/write.
- `unset` removes the variable from the shell environment before invoking subsequent programs.
- `trap` invokes cleanup on normal or error shell exit; signal handlers force the shell to exit so the `EXIT` trap runs.

If a job is forcibly killed, loses power, or the process receives `SIGKILL`, traps may not run. Therefore, shell cleanup must be paired with ephemeral runners and post-job machine destruction.

### Pre-Write Checks

`RUNNER_TEMP` must exist and belong to a runner-managed area. Never accept temporary directory paths from pull requests or external inputs. If another variable must be used, verify the parent directory and permissions before creating files. Never run `mkdir -p` on an arbitrary path and write secrets there.

Never create a file with a fixed name and change permissions afterward, because in the window between those two operations the file may be created with broad default permissions or exploited via symlinks. Create a private directory with `mktemp -d`, maintain strict permissions from the outset, and then write the secret.

## 4. Creating Files from Text or Binary Secrets

Multiline text secrets like PEM/SSH keys must be written accurately without shell interpretation or newline alteration. Use environment variables and `printf '%s'`; never place secrets directly in command bodies or command-line arguments.

For PEM files:

```bash
printf '%s' "$TLS_PRIVATE_KEY" > "$secret_dir/tls.key"
chmod 600 "$secret_dir/tls.key"
```

For binary secrets stored as Base64 in a secret store:

```bash
printf '%s' "$CLIENT_CERT_B64" | base64 --decode > "$secret_dir/client.p12"
chmod 600 "$secret_dir/client.p12"
unset CLIENT_CERT_B64
```

Base64 is only a data representation, not encryption or secret protection. Protection still relies on the secret store, job access permissions, and where the file is written. Decoding flags can vary between GNU, BSD, and Windows tools; use a version verified in the runner image.

Do not use `echo` to write secrets because escape-sequence and newline handling varies across shells. Never pass secrets to `cat`, `env`, `printenv`, `set`, `Write-Output`, or debug commands. When verifying a file, check permissions, size, format, or an approved fingerprint; never print file contents.

### Handling Encoding and Newlines

- Confirm whether the target tool expects UTF-8, ASCII, PEM, or raw binary bytes.
- Avoid adding a BOM when writing config files for tools that do not support BOMs.
- Do not automatically trim whitespace or newlines if they are part of a key/certificate.
- If a secret store holds values in Base64, decode exactly once and verify the output format.
- Do not pass binary secrets via environment variables if size limits or byte alteration may occur; use safe files/streams.

## 5. Restricting Secret Scope in Workflows

A multi-step job typically shares a workspace, process context, and portions of the environment. If a secret is declared at the workflow or job level, every step in that scope may have an opportunity to read it. Narrow the scope to the step needing it.

```yaml
jobs:
  test:
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - run: ./ci/test.sh

  deploy:
    needs: test
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Create temporary deploy credential
        env:
          DEPLOY_KEY: ${{ secrets.DEPLOY_KEY }}
        run: ./ci/deploy-with-temp-key.sh
```

In this example, the `test` job receives no deploy key. The `deploy` job binds to the `production` environment and only the credential-creating step receives the secret. Real actions must be pinned to full commit SHAs; environments need protection rules, and cloud/SSH permissions must be resource-scoped.

If a deployment script invokes multiple child tools, do not pass secrets to every process unnecessarily. Prefer creating temporary files inside the script, passing file paths only to the exact process, and unsetting variables after writing. Never leave secrets in shell profiles, runner global environments, or machine-wide variables.

### Avoiding Command-Line Arguments Containing Secrets

Do not call `tool --password "$SECRET"` if the tool supports files, stdin, or dedicated environment variables. Arguments can appear in process lists, crash dumps, telemetry, or diagnostic logs. Passing a temporary file path is acceptable provided the path itself contains no secret; credential contents should never appear in `argv`.

## 6. Managing Multiple Types of Credential Files

A dedicated directory per step keeps files requiring cleanup in one place. Never share one credential directory across jobs or environments.

| File | Variable/Config Pointing to File | Security Notes |
|---|---|---|
| SSH private key | `IdentityFile` or `ssh -i` | `chmod 600`, verify host key, provision only to deploy steps |
| TLS private key/certificate | Client `--key`/`--cert` flags | Separate read permissions for key and cert if supported; never upload to artifacts |
| kubeconfig | `KUBECONFIG` | Context/cluster must be fixed; short-lived tokens and small namespace permissions |
| AWS shared credentials/config | `AWS_SHARED_CREDENTIALS_FILE`, `AWS_CONFIG_FILE` | Prefer OIDC; avoid runner-wide default profiles |
| Google application credentials | `GOOGLE_APPLICATION_CREDENTIALS` | Prefer workload identity federation; if file is required, keep only during the step needing it |
| Azure service principal certificate | Certificate path required by tool | Prefer federated credentials; restrict certificate permissions and delete after use |
| `.npmrc`/`.pypirc`/`pip.conf` | Package manager dedicated config path | Tokens only read/publish exact package scopes; never cache config files |
| GPG home/keyring | `GNUPGHOME` | Create private home, strict directory permissions, clean both keyring and agent sockets |
| Docker/registry config | `DOCKER_CONFIG` | Avoid shared `$HOME/.docker/config.json`; keep out of image layers |

Exact variable names depend on tools and versions. Consult official documentation to confirm whether the tool reads the variable, whether it copies credentials elsewhere, and whether it has its own cleanup mechanics.

### Example with Temporary kubeconfig

```bash
set -euo pipefail
set +x
umask 077

secret_dir="$(mktemp -d "${RUNNER_TEMP:?}/kubeconfig.XXXXXX")"
cleanup() {
  if [[ -n "${secret_dir:-}" && -d "$secret_dir" ]]; then
    rm -rf -- "$secret_dir"
  fi
}
trap cleanup EXIT

export KUBECONFIG="$secret_dir/config"
printf '%s' "$KUBECONFIG_CONTENT" > "$KUBECONFIG"
chmod 600 "$KUBECONFIG"
unset KUBECONFIG_CONTENT

kubectl --context production-payments get deployment payments-api
```

A kubeconfig can contain bearer tokens, certificates, or exec plugin details. Do not reuse this file across multiple clusters or jobs unnecessarily. The context in the example must be verified; a context name alone does not prove the cluster is production. Kubernetes-side RBAC must still constrain namespaces and actions.

### Example with Package Managers

Create a dedicated config in a temporary directory and point a variable to it, rather than writing tokens to `.npmrc` inside the repository:

```bash
set -euo pipefail
set +x
umask 077

secret_dir="$(mktemp -d "${RUNNER_TEMP:?}/package-auth.XXXXXX")"
cleanup() {
  if [[ -n "${secret_dir:-}" && -d "$secret_dir" ]]; then
    rm -rf -- "$secret_dir"
  fi
}
trap cleanup EXIT

config_file="$secret_dir/npmrc"
printf '//registry.example.internal/:_authToken=%s\n' "$NPM_READ_TOKEN" > "$config_file"
chmod 600 "$config_file"
unset NPM_READ_TOKEN

npm ci --userconfig "$config_file"
```

The registry URL must be fixed and managed in project configuration. Tokens should only read required packages; if a job only installs dependencies, never use a publish token. Ensure npm does not copy the config file into logs, artifacts, or caches.

## 7. Automatic Cleanup on Success, Failure, or Cancellation

Cleanup must be designed alongside file creation. Relying solely on a trailing `rm` at the end of a script means any error or early exit will bypass that command.

### Using Traps in Shells

In Bash, register `trap` immediately after creating the directory. Cleanup functions should:

- Delete only paths created by `mktemp` in the current run.
- Use `rm -rf --` so path names starting with a dash are not interpreted as options.
- Never print contents or variable names containing secrets.
- Never mask primary step errors; cleanup is housekeeping and should be logged if it fails.
- Never use broad wildcards like `rm -rf "$RUNNER_TEMP"/*` that could delete other processes' data.

Cleanup example with path validation:

```bash
set -euo pipefail
umask 077

temp_root="${RUNNER_TEMP:?RUNNER_TEMP must be set}"
secret_dir="$(mktemp -d "$temp_root/secret-work.XXXXXX")"

cleanup() {
  local exit_code=$?
  trap - EXIT
  if [[ -n "${secret_dir:-}" && "$secret_dir" == "$temp_root"/secret-work.* ]]; then
    if ! rm -rf -- "$secret_dir"; then
      printf '%s\n' 'Temporary credential cleanup failed' >&2
      if (( exit_code == 0 )); then exit_code=1; fi
    fi
  fi
  exit "$exit_code"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
```

This pattern preserves the exit code of the main command. In real deployments, `temp_root` must be a verified runner path not controlled by external inputs. Do not allow untrusted jobs to modify parent directories or swap symlinks on temporary directories. If cleanup fails, log the error and rely on runner destruction to handle the rest.

### Workflow-Level Cleanup

A separate cleanup step can aid observability, yet should not be the sole layer because workflows can be canceled before that step runs. In GitHub Actions, `if: always()` runs cleanup after prior steps complete or fail, yet forced cancellation, runner loss, or OS crashes can still prevent it from executing.

If using a separate cleanup step:

- Store the temporary directory path as a validated output, never storing secret contents.
- Have cleanup delete only directories created by that exact run.
- Do not grant additional secrets or cloud permissions to the cleanup step.
- Never let cleanup steps run commands built from arbitrary pull request paths.
- Test both cancellation and timeout paths.

An in-process trap is generally more reliable than a separate step for files created and used within one script. For files spanning multiple steps, establish clear ownership and end-of-job cleanup, and destroy runners after jobs handling sensitive credentials.

## 8. Mitigating Risks on Windows and PowerShell

On Windows runners, temporary directories typically reside under the agent user's area. Generate randomized names, restrict ACLs, and delete inside `finally`. Do not assume Unix `chmod` permissions apply to NTFS.

PowerShell example:

```powershell
$ErrorActionPreference = 'Stop'
$secretDir = Join-Path $env:RUNNER_TEMP ([Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $secretDir | Out-Null

try {
    & icacls.exe $secretDir /inheritance:r /grant:r "$($env:USERNAME):(OI)(CI)F" | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not restrict temporary directory permissions'
    }

    $keyFile = Join-Path $secretDir 'deploy-key.pem'
    $encoding = [System.Text.UTF8Encoding]::new($false)
    $bytes = $encoding.GetBytes($env:DEPLOY_KEY)
    [System.IO.File]::WriteAllBytes($keyFile, $bytes)
    Remove-Item Env:DEPLOY_KEY -ErrorAction SilentlyContinue

    & ssh.exe -o IdentitiesOnly=yes -i $keyFile deploy@example.internal true
    if ($LASTEXITCODE -ne 0) {
        throw 'Deployment command failed'
    }
}
finally {
    Remove-Item Env:DEPLOY_KEY -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $secretDir -Recurse -Force -ErrorAction SilentlyContinue
}
```

The example requires running under a dedicated runner account and checking actual parent directory ACLs. `icacls` restricts inherited permissions on the new directory; organizations may need to retain administrator or SYSTEM permissions per host baselines. Do not copy examples mechanically if runners use different service accounts or ACL policies. SSH commands still require managed and verified known-hosts.

PowerShell `finally` runs when scripts exit via normal flow or exceptions, yet is not guaranteed if processes are forcibly killed or hosts shut down. Therefore, Windows runners handling secrets should be ephemeral VMs/agents destroyed after each job.

## 9. Protecting Files When Using Containers and Building Images

A common mistake is copying secrets into Docker build contexts or placing them in `ARG`/`ENV` inside Dockerfiles. Credentials can then persist in image layers, build caches, metadata, or registries even if deleted in a later layer.

Never do this:

```dockerfile
COPY .npmrc /root/.npmrc
RUN npm ci
RUN rm -f /root/.npmrc
```

Deleting a file in a later layer does not erase contents from prior layers. Similarly, `ARG TOKEN` and `ENV TOKEN=...` can expose values via history, metadata, or runtime environments.

With Docker BuildKit, use secret mounts:

```dockerfile
# syntax=docker/dockerfile:1.7
FROM node:22
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
COPY . .
```

Pass the secret file to the build:

```bash
docker build --secret id=npmrc,src="$NPMRC_FILE" -t app:test .
```

BuildKit mounts the secret into the required step and keeps the mount out of image layers by default. However, build commands or package install scripts can still read and copy secrets into outputs if executed code is untrusted. Use secrets only with builds from controlled sources; restrict token permissions and prevent malicious dependencies/scripts from exfiltrating credentials.

Additional principles:

- Keep secret files outside the build context; add `.dockerignore` rules as an additional defense layer.
- Never use `COPY`, `ADD`, `ARG`, or `ENV` to introduce secrets into images.
- Never assume deleting files within the same build suffices to erase earlier layers.
- Never cache directories containing secrets or package-manager configs.
- Never mount host credential directories into untrusted containers.
- Restrict network egress of build steps when external access is unnecessary.

## 10. Preventing Secret Files from Entering Artifacts, Caches, and Logs

End-of-job cleanup is insufficient if files were copied earlier. Inspect all data paths:

| Path | How Leaks Occur | Control |
|---|---|---|
| Artifact upload | Credential files sit inside workspace or output directory | Store outside workspace; allowlist upload files; scan artifacts before release |
| Cache | Caching entire home/workspace directories containing configs/tokens | Never cache credential paths; partition caches by trust domain |
| Docker build context | Secrets copied into layers or caches | BuildKit secret mounts; `.dockerignore`; avoid `ARG`/`ENV` |
| Logs | `cat`, `env`, `set -x`, debug output, or stack traces | Disable tracing; never print contents; limit diagnostics |
| Process arguments | Secrets inside command-line parameters | Use file paths, stdin, sockets, or dedicated env vars |
| Workspace | Temporary files created alongside source | Use private `RUNNER_TEMP` and cleanup |
| Home directory | Tools write credentials to default configs | Specify private config/home inside temporary directory |
| Crash dumps | Processes write secret-containing memory into dumps | Disable unnecessary dumps, restrict permissions, and clean dump areas |
| Runner snapshots/backups | Temporary storage retained after job | Ephemeral disks, encryption, and host destruction policies |

Before uploading artifacts, use path allowlists instead of uploading the entire workspace. Check filenames, symlinks, and hidden files. Secret scanners help detect some credentials yet cannot prove artifacts contain no secrets; design data paths cleanly from the start.

## 11. Access Permissions and Runner Isolation

File permissions control only which OS users can read a file. If multiple jobs run under the same account, host, or container namespace, file permissions may not isolate one job from another.

For self-managed runners:

- Prefer ephemeral runners or single-use VMs for every secret-bearing job.
- Never run fork jobs on runners with production secrets, cloud metadata access, or internal network access.
- Use dedicated OS accounts, container/VM isolation, and restricted file permissions.
- Separate temporary volumes between jobs; never mount credential-bearing directories into other containers.
- Restrict root/Administrator rights and access to the Docker socket.
- Destroy machines or rebuild images after sensitive jobs; do not merely delete workspaces.
- Monitor processes, network egress, and file access while credentials exist.

If long-lived runners must be used, maintain verifiable host cleanup and rebuild procedures. Check temporary directories, homes, profiles, caches, credential helpers, agent sockets, lingering processes, and log files. Never hand a runner that held credentials to a lower-trust job.

## 12. File Deletion and Limitations of Secure Deletion

Once tools complete, delete temporary files and directories immediately when no longer needed. Use in-process cleanup while letting runner cleanup handle abnormal cases.

However, do not claim that `rm`, `Remove-Item`, or `shred` guarantees data is unrecoverable:

- SSDs use wear leveling and over-provisioning; overwriting a file does not guarantee overwriting the exact physical cells.
- Filesystem journals, copy-on-write, snapshots, and backups can retain old copies.
- Container overlay layers or image caches can preserve copied contents.
- Swap, hibernation, crash dumps, and memory dumps can retain process data.
- Runner storage may be snapshotted or reused by underlying infrastructure.

Therefore, prioritize reducing copy persistence: use short-lived credentials, files on encrypted ephemeral storage, ephemeral runners, and post-job storage/machine destruction. Deleting files is logical cleanup; destroying encryption keys or destroying machines/volumes per provider mechanics is the more appropriate residual-data layer in many environments.

If cleanup fails:

1. Mark the job/runner for isolation; do not reuse the runner for other jobs.
2. Revoke or rotate the credential if the file could remain readable outside the job's scope.
3. Log the resource path/name and cleanup status without logging secret contents.
4. Destroy the runner or volume per platform procedures.
5. Investigate whether the file entered artifacts, caches, images, or backups.

## 13. Rotation, Revocation, and Credential Lifetimes

A temporary file can be copied while a process is running. Consequently, credentials need scope and lifetimes suited to the task:

- Use OIDC/workload identity instead of long-lived access keys when providers support it.
- Issue read-only or single-package-publish tokens; avoid organization-wide admin credentials.
- Set short expirations and revoke when jobs fail, runners are suspected compromised, or leak signs appear.
- Separate staging and production credentials; never reuse the same private key across multiple services.
- Rotate certificates/keys on schedule and after incidents; update secret stores and trust relationships under control.
- Do not store credentials in repository variables when policy-controlled secret stores or federation can be used.
- Record owner, purpose, creation date, expiration date, and revocation method.

If a private key was written to a file, assume it could have been read by any equivalently privileged process during that window. Deleting the file does not revoke copies taken by other processes. Upon suspected exposure, revoke/rotate the credential at the issuing system.

## 14. Testing Creation and Deletion Workflows

Do not test only that scripts succeed. Confirm files are created with proper permissions, exist only when needed, and do not leak into artifacts/caches.

| Scenario | Check | Expected Result |
|---|---|---|
| Job succeeds | Inspect temporary directory after step | File and directory are gone |
| Deploy command fails | Force command non-zero exit and check cleanup | Cleanup still runs and original exit code is preserved |
| Job is canceled | Cancel run while credential is in use | Runner is destroyed or out-of-process cleanup handles remainder |
| File permissions | Inspect mode/ACL right after creation | Only the job account can read |
| Two concurrent jobs | Create files simultaneously | Each job gets its own directory without overwriting |
| Path tampering | Attempt directory swap or symlink | No secret written outside verified temporary root |
| Artifact upload | Scan artifacts and check allowlist | No credential files or sensitive configs |
| Cache | Inspect keys and cached paths | Contains no secret files, home configs, or agent state |
| Docker build | Inspect image layers and build cache | Secret absent from layers or metadata |
| Cleanup failure | Simulate permission denied on deletion | Runner isolated/destroyed; incident audited |
| Revoked token | Attempt using credential after job ends | Target system rejects or session already expired |

Run tests on sandbox runners with mock credentials first. When checking permissions, use non-sensitive marker files; never print private key or token contents to prove a file was created.

## 15. Reviewing and Auditing Changes

Changes involving secret files can reside in workflow YAML, shell/PowerShell scripts, Dockerfiles, internal actions, runner images, or artifact/cache configurations. Reviewers must determine:

1. Which secret is read, from which secret store, and by which identity?
2. Where is the file created, via which API, and with what file permissions/ACLs?
3. Which step actually requires the file, and can secret scope be narrowed further?
4. Can OIDC, agents, stdin, or signing services avoid writing a file?
5. Is the file inside workspaces, build contexts, homes, caches, or artifact paths?
6. Is cleanup registered before using the secret, and does it handle errors/cancellations?
7. Can runners be reused post-job; who can read residual files?
8. Do credentials have short lifetimes, small resource scopes, and revocation procedures?
9. Are permissions, cleanup, and leak paths to artifacts/caches/images tested?
10. Can audit logs tie credential usage to workflow run, job, actor, resource, and timestamp?

Audit logs should capture credential type, secret reference or non-sensitive identifier, job/run ID, logical path, creation/deletion timestamps, cleanup result, and accessed resources. Never log secret values, private keys, tokens, or file contents.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Writing secret files into workspace | Files can be uploaded or cached | Use private temporary directory outside workspace |
| Using fixed filenames in `/tmp` | Collisions, symlink attacks, or cross-reads | Use `mktemp`/atomic file creation APIs |
| Calling `chmod` only after writing | Window exists where file has default permissions | `umask 077` before creation and check mode/ACL |
| Injecting secrets at workflow level | Multiple jobs/steps can read them | Scope secrets to the exact step needing them |
| Putting secrets in `argv` | Exposed via process lists or diagnostics | Use file paths, stdin, sockets, or dedicated env vars |
| Deleting only at script end | Errors or cancellations skip cleanup | Register trap/finally immediately after directory creation |
| Believing `rm`/`shred` wipes physically | Copies can remain in SSDs, snapshots, or layers | Use short-lived credentials, encryption, and ephemeral runners |
| Copying secrets into Docker images then deleting | Earlier layers still contain secrets | Use BuildKit secret mounts |
| Using default `$HOME` for credential tools | Secrets can persist across jobs | Specify private config/home in temporary directory |
| Using long-lived runners for untrusted jobs | Files/processes/credentials can linger | Separate pools and destroy runners after sensitive jobs |
| Failing to rotate on cleanup failure | Copies may remain usable | Isolate runner and revoke/rotate credentials |

## 17. Checklist for Each Temporary Secret File

- [ ] Clear technical justification exists for why the tool requires a file instead of OIDC, agent, stdin, or API.
- [ ] Secret has a short lifetime and permissions scoped to the exact resource.
- [ ] Secret is injected only into the step actually needing it.
- [ ] File is created in a private directory outside the workspace using safe random APIs/names.
- [ ] `umask 077` or equivalent ACL is applied before writing data.
- [ ] No fixed filenames or paths controlled by external inputs are used.
- [ ] Secret is written preserving bytes/encoding without printing to logs.
- [ ] Variables holding the secret are unset or dropped from scope after file creation if no longer needed.
- [ ] File is excluded from artifacts, caches, Docker contexts, image layers, and shared homes.
- [ ] Cleanup is registered immediately after creating the directory and runs on normal/error exits.
- [ ] Cancellation or host failures are mitigated by ephemeral runners and storage destruction.
- [ ] Checks verify file permissions/ACLs, cleanup, artifacts/caches, and revocability.
- [ ] Audit logs contain no secret values or file contents.

## 18. Self-Assessment Questions

1. Does the tool truly need a secret file, or does it support OIDC, agents, stdin, or secret mounts?
2. Is the file created outside the workspace and outside artifact/cache paths?
3. Are access permissions restricted at the exact moment of file creation?
4. If the job fails mid-way or is canceled, who deletes the file and who destroys the runner?
5. Is the runner reused under the same OS account or volume?
6. Can the secret be written into process arguments, debug logs, crash dumps, or shell traces?
7. Can Docker builds store the file in layers or caches?
8. Does cleanup failure trigger runner isolation and credential revocation?
9. Can you verify that artifacts and caches contain no secret files?
10. If a private key was copied before deletion, what is the rotate/revoke procedure?

Temporary secret files are only safe when the full lifecycle is controlled: provisioned to the right job, created in a private area with restricted permissions, used briefly, cleaned up across all exit paths, and paired with runner/storage destruction where needed. Combining these steps with short-lived identities, small resource scopes, and thorough auditing reduces the chance that one job's credential becomes an access path into other repositories, projects, or environments.
