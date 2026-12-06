# Controlling Paths and Execution Data in Custom Actions

## Learning Objectives

After this lesson, you will be able to:
1. Describe the data flow from template parameters to the custom action handler, workspace, outputs, and logs.
2. Validate inputs on the backend using a schema before execution.
3. Confine file operations to the workspace using `resolveSafeChildPath`.
4. Prevent path traversal, Zip Slip, command injection, and SSRF.
5. Protect secrets, outputs, logs, and execution permissions.
6. Test custom actions against attack scenarios and retries.

> **DEVOPS_BACKSTAGE Context:** The developer portal combines the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience while integrating DevOps tools, identity management, and secure deployment. Custom actions can create repositories, write configuration files, provision cloud resources, or trigger pipelines. Because actions run on the backend and can use organizational credentials, controlling paths and execution data is part of the portal's security boundary.

## 1. Where Do Custom Actions Fit in the Execution Flow?

A Software Template defines form parameters, steps, and inputs for each action. Users enter data in the frontend; the Scaffolder backend constructs step inputs, looks up the action by ID, and invokes the corresponding handler.

```mermaid
flowchart TD
    USER[User fills out form] --> PARAM[Template parameters]
    PARAM --> TEMPLATE[Template steps and expressions]
    TEMPLATE --> TASK[Scaffolder task]
    TASK --> ACTION[Custom action handler]
    ACTION --> INPUT[ctx.input]
    ACTION --> WS[ctx.workspacePath and filesystem]
    ACTION --> EXT[API / Git / cloud / process]
    ACTION --> OUT[ctx.output]
    ACTION --> LOG[ctx.logger and task events]
```

Different data sources carry different trust levels:

| Source | Example | How to handle |
| --- | --- | --- |
| User | Service name, namespace, repository, file path | Treat as untrusted input; validate on backend |
| Template author | Action ID, step inputs, Nunjucks expressions | Allow only trusted personnel to create and update templates |
| Template source | Skeleton files, scripts, metadata | Read only from controlled SCM/sources |
| Backend configuration | Host allowlists, credential references, policies | Protect integrity; modifiable only by operators |
| Secret | Git token, cloud token, registry credential | Provide only to actions needing it; never log or output |
| External response | API responses, archives, downloaded files | Treat as untrusted data; validate before writing or processing |

A syntactically valid string can still contain path traversal, command fragments, or dangerous URLs. Schemas validate data shape; action logic must additionally validate scope and business semantics.

## 2. Threat Model of Scaffolder and Custom Actions

According to the Backstage Threat Model, scaffolding jobs execute directly on the host machine by default, including custom actions. Scaffolder often holds credentials with privileges to create repositories or modify resources in external systems. User-supplied template inputs can cause an action to destroy resources accidentally or maliciously.

This leads to three principles:

1. Custom actions are backend code holding the privileges of the Scaffolder process; do not treat them as an isolated sandbox.
2. Templates, modules, and action packages must be reviewed like executable code.
3. Backend privileges must be scoped down, and actions must validate every resource/action before causing side effects.

Backstage uses a closed interpreter for Nunjucks template expressions to prevent templates from directly accessing the Node.js process. That does not automatically make custom actions safe: handlers still run inside the backend process and can use the filesystem, network, configuration, or injected credentials.

If stronger isolation is required, consider running Scaffolder workers in dedicated containers or workloads with restricted filesystem mounts, network egress, and service accounts. Separating deployments reduces blast radius; it does not replace input validation and permission checks inside actions.

## 3. Validating Input on the Backend

### 3.1. Form Schemas Are Not the Only Security Barrier

Template parameters typically use JSON Schema to render forms. Properties such as `required`, `enum`, `minLength`, `maxLength`, and `ui:options` improve the input experience. However, final data must still be validated in the action handler.

Reasons:

- Templates can be invoked via API or dry-run.
- Template authors can modify step inputs.
- Multiple templates can call the same action.
- Values can be produced by expressions or step outputs rather than typed directly by users.
- An action may be reused by other templates in the future.

Therefore, custom actions must define their own `schema.input` and enforce business rules inside the handler.

### 3.2. Schemas with Zod

Backstage supports Zod schemas for custom action inputs and outputs. Example action creating a YAML configuration file inside the workspace:

```ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import fs from 'fs-extra';
import path from 'node:path';
import { type z } from 'zod/v3';

export const createConfigFileAction = () =>
  createTemplateAction({
    id: 'devops:config:create',
    description: 'Create a configuration file in the task workspace',
    schema: {
      input: {
        relativePath: z =>
          z.string().min(1).max(120)
            .regex(/^config\/[A-Za-z0-9][A-Za-z0-9._/-]*\.ya?ml$/)
            .refine(
              value => value.split('/').every(
                part => part.length > 0 && part !== '.' && part !== '..',
              ),
              'Path segments must be ordinary relative names',
            ),
        contents: z => z.string().max(256_000),
      },
      output: {
        relativePath: z => z.string(),
      },
    },
    async handler(ctx) {
      const targetPath = resolveSafeChildPath(
        ctx.workspacePath,
        ctx.input.relativePath,
      );
      await fs.ensureDir(path.dirname(targetPath));
      await fs.writeFile(targetPath, ctx.input.contents, {
        encoding: 'utf8',
        flag: 'wx',
      });
      ctx.output('relativePath', ctx.input.relativePath);
    },
  });
```

This example combines several layers of control:

- The action accepts only files under the `config` directory.
- Paths have length limits and YAML extensions.
- Empty segments, single-dot, and double-dot traversal segments are rejected.
- `resolveSafeChildPath` verifies the child path resides inside the workspace.
- `writeFile` with flag `wx` refuses to overwrite existing files.
- Output returns only the relative path, not file contents or secrets.

A schema is a typed input contract. Conditions such as file creation permissions, allowed directories, namespace names, or publishing rights still need enforcement in the handler.

### 3.3. Allowlists Over Blacklists

Prefer defining permitted values:

- Namespaces restricted to an admin-managed list.
- Environments restricted to configured `development`, `staging`, or `production`.
- Repository hosts restricted to approved SCM integrations.
- File paths restricted to the directory managed by the action.
- Resource types restricted to those genuinely supported by the action.

Do not rely on a blacklist of strings such as `../`, `;`, `&&`, or `$()`. Dangerous strings have many alternative encodings and representations.

### 3.4. Size and Complexity Limits

Input strings can be oversized, objects can hold excessive items, and archives can unpack millions of files. Bound string lengths, array item counts, file sizes, entry counts, total uncompressed sizes, directory depths, timeouts, and concurrency. Reject oversized data before allocating large buffers or spawning processes; for streaming data, enforce limits while reading rather than checking only after download completes.

## 4. Protecting the Filesystem and Workspace Paths

### 4.1. Always Use `resolveSafeChildPath`

Never concatenate paths with strings or rely solely on `path.join`:

```ts
// Unsafe: input may contain ../../ or an absolute path.
const targetPath = ctx.workspacePath + '/' + ctx.input.filename;
```

Use Backstage's helper:

```ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';

const targetPath = resolveSafeChildPath(
  ctx.workspacePath,
  ctx.input.filename,
);
```

This helper is designed to protect file operations against path traversal outside the root directory. Use it for every path derived from input, template parameters, external responses, or archive entries. Read, copy, move, delete, chmod, and extract operations must also stay confined to the workspace or permitted directories.

### 4.2. Do Not Trust Frontend-Validated Paths

| Input | Risk |
| --- | --- |
| `../../etc/passwd` | Relative path traversal |
| `/etc/passwd` | Absolute path |
| `C:\Windows\win.ini` | Windows drive path |
| `\\server\share\file` | UNC path |
| `config/../../outside.yml` | Traversal in middle segment |
| `%2e%2e/%2e%2e/file` | Encoded traversal if decoded improperly |
| `config/link/file.yml` | Symlink inside workspace may point outside |
| `config/new-link.yml` | Dangling symlink may point to non-existent external file |

Do not decode inputs multiple times or normalize across multiple layers with differing rules. Establish one canonical form, validate it, and only then convert it to a filesystem path.

### 4.3. Symlinks and Hard Links

Path traversal does not come solely from `../`. A directory or file inside the workspace can be a symbolic link pointing outside. If an action writes to a child path through a symlink, the operation can affect files outside the workspace.

Ensure you:

- Use a Backstage version containing the patches for `resolveSafeChildPath`.
- Check for symlinks and dangling symlinks inside the workspace before sensitive operations.
- Never create symlinks from user input.
- Never let actions write into directories containing symlinks created by untrusted template sources.
- For high-risk write operations, consider single-use workspaces/containers and filesystem mounts restricted strictly to required areas.
- Test paths containing symlink chains, dangling symlinks, and hard links on the actual deployment OS.

A 2026 Backstage advisory described a symlink-chain and dangling-symlink bypass in `resolveSafeChildPath` (`CVE-2026-24047`, `GHSA-2p49-45hj-7mc9`). Advisory metadata lists `@backstage/cli-common` versions up to `0.1.16` as affected and `0.1.17` onward as patched; the description also mentions the helper used in `backend-plugin-api`. Because package resolution depends on the Backstage release, check the advisory and your actual dependency tree to confirm the patch is included in running dependencies. Do not treat calling the helper as sufficient if the lockfile still pins an affected version.

### 4.4. Archive Extraction and Zip Slip

If an action downloads or extracts ZIP/TAR archives, every archive entry is untrusted data. An entry named `../../outside.txt` can write files outside the target directory if the extraction library fails to validate it.

Safe workflow:

1. Cap compressed archive size and total uncompressed size.
2. Cap entry counts and directory depth.
3. Reject absolute paths, drive paths, UNC paths, and `..` segments in entries.
4. Run `resolveSafeChildPath` on each entry before writing.
5. Reject symlinks, hard links, device files, and special entries unless required by the use case.
6. Check for duplicate paths and file overwrites.
7. Extract inside a temporary workspace/container with minimal filesystem permissions.
8. Move files to the next location only after validating the outcome.

Never assume an extraction library is safe simply because it strips certain path traversal patterns automatically. Verify version, configuration, and behavior using test archives.

### 4.5. Do Not Let Inputs Pick Arbitrary Host Paths

Custom actions should not accept arbitrary `sourcePath` or `destinationPath` values and read/write across the host. Instead:

- Choose a fixed root directory from backend configuration.
- Allow only subdirectories listed in an allowlist.
- Use the action's workspace or temporary directory whenever possible.
- Mount directories holding credentials, sockets, SSH keys, and host configs so they are inaccessible.
- Never return host files or secret contents via action outputs.

`ctx.workspacePath` is the working directory of a single template run; `createTemporaryDirectory` can create temporary directories for intermediate data. Temporary directories also require lifecycle management and storage limits.

## 5. Controlling Command and Process Execution

A custom action may need to invoke CLIs such as `git`, `kubectl`, `helm`, or internal tools. Interpolating input into a command string and running it via a shell exposes the action to command injection.

### 5.1. Do Not Interpolate Input into Shell Commands

Unsafe example:

```ts
// Never put user input into a shell command string.
exec('kubectl apply -f ' + ctx.input.manifest);
```

If input contains quotes, shell metacharacters, or command substitutions, it can alter command execution.

When running processes, prefer APIs accepting the executable and `argv` separately, such as `execFile` or `spawn` with `shell` disabled:

```ts
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';

const execFileAsync = promisify(execFile);
const manifestPath = resolveSafeChildPath(
  ctx.workspacePath,
  ctx.input.manifestPath,
);

await execFileAsync(
  'kubectl',
  ['apply', '-f', manifestPath, '--namespace', ctx.input.namespace],
  {
    cwd: ctx.workspacePath,
    shell: false,
    timeout: 30_000,
    maxBuffer: 1_000_000,
  },
);
```

This example still requires validating `namespace` against an allowlist and confirming `manifestPath` is valid. `execFile` separates `argv` from shell parsing, but it does not automatically make arbitrary executables or arguments safe.

### 5.2. Rules When Spawning Processes

- Prefer SDKs/APIs over invoking shells.
- The executable must be fixed or in an allowlist.
- Never allow users to input arbitrary executables, script paths, or command strings.
- Pass arguments as an array.
- Set `shell: false`.
- Set `timeout`, `maxBuffer`, and concurrency limits.
- Pass only required environment variables.
- Never pass tokens on the command line, as they can appear in process listings or diagnostics.
- Set `cwd` inside a verified workspace.
- Check exit codes and normalize returned errors.
- Do not log raw stdout/stderr if it could contain credentials or sensitive data.

If a CLI supports reading secrets from `stdin`, prefer that over command arguments. Even then, restrict process privileges and the execution environment.

### 5.3. Avoid Running Scripts from Untrusted Templates

Never let an action automatically run scripts uploaded or generated in the workspace by users without review. A script can read configuration files, harvest environment credentials, or open network connections.

If a use case requires building/testing user-generated code, run it in an isolated build worker inside an unprivileged container; do not mount Docker sockets or host filesystems; use a least-privilege service account; and constrain network egress, runtime duration, and workspace retention.

## 6. Controlling URLs, Networking, and SSRF

Custom actions may accept repository URLs, webhook URLs, artifact URLs, or internal system endpoints. Allowing arbitrary URLs enables actions to be abused to hit `localhost`, private networks, or cloud metadata endpoints.

### 6.1. Host and Protocol Allowlists

For actions calling external APIs:

- Accept HTTPS only unless an approved exception exists.
- Parse URLs with the `URL` API, not prefix string checks.
- Match hostnames against an exact allowlist.
- Restrict ports per service.
- Reject URLs with embedded usernames/passwords.
- Never automatically follow redirects to unvalidated hosts.
- Validate all redirects and destination IP addresses.
- Block loopback, link-local, private ranges, and cloud metadata endpoints unless required by the use case.

Initial check example:

```ts
const url = new URL(ctx.input.endpoint);

if (
  url.protocol !== 'https:' ||
  !allowedHosts.has(url.hostname) ||
  url.username ||
  url.password
) {
  throw new Error('Endpoint is not allowed');
}
```

This is only the initial allowlist step. For sensitive systems, control DNS resolution, redirects, and network egress at the infrastructure layer to mitigate DNS rebinding and SSRF.

### 6.2. Use Configured Integrations and URL Reader

If an action needs to read SCM or documentation, prefer Backstage integrations and `UrlReaderService` with configured provider allowlists over fetching arbitrary URLs. Validate host, repo, branch, path, and access permissions before passing URLs to HTTP clients, `git clone`, or archive extractors.

## 7. Protecting Secrets, Outputs, and Logs

### 7.1. Secrets Are Not Ordinary Template Parameters

Do not ask users to paste tokens into form parameters when secret management or user credentials can be used.

Backstage supports `scaffolder.defaultEnvironment.secrets`. Secrets are resolved from environment variables and accessed in action steps via the `environment.secrets` expression. They exist only in backend actions, do not appear in frontend forms, and Backstage automatically masks them in logs.

Example:

```yaml
scaffolder:
  defaultEnvironment:
    secrets:
      GITHUB_TOKEN: ${GITHUB_TOKEN}
      DEPLOY_TOKEN: ${DEPLOY_TOKEN}
```

The template passes the secret to the action that needs it:

```yaml
steps:
  - id: publish
    name: Publish artifact
    action: devops:artifact:publish
    input:
      token: ${{ environment.secrets.GITHUB_TOKEN }}
      artifactName: ${{ parameters.artifactName }}
```

In the handler, `token` appears in the schema-declared input. Treat it as a secret from the start.

### 7.2. Do Not Log Secrets or Raw Input

Avoid writing:

```ts
ctx.logger.info('Action input', ctx.input);
ctx.logger.info('Token', ctx.input.token);
```

Masking reduces the risk of logs leaking recognized secret values, but does not replace avoiding logging them altogether. Secrets can be transformed, encoded, truncated, or embedded in error messages where masking fails to recognize them.

Log safe metadata instead:

```ts
ctx.logger.info('Publishing artifact', {
  artifactName: ctx.input.artifactName,
  target: ctx.input.target,
});
```

Never log tokens, passwords, private keys, authorization headers, connection strings, or sensitive payloads.

### 7.3. Outputs Are Data Passed Downstream

`ctx.output` passes action data to template outputs or subsequent steps. Therefore, never output:

- Access tokens or refresh tokens.
- Private keys or passwords.
- Contents of configuration files containing secrets.
- HTTP responses containing credentials.
- Error stacks or command lines containing secrets.

Output only required data, such as repository URLs, entity references, resource IDs, or relative paths. Define `schema.output` and cap output size.

### 7.4. Task Recovery and Secret Retention

When task recovery is enabled, Scaffolder retains secrets until a task reaches a terminal state (`completed`/`failed`) so execution can resume after a restart. Step outputs are also restored for subsequent steps. Therefore:

- Never output secrets so secrets do not enter step data streams.
- Restrict who can read tasks and task logs.
- Define retention periods for tasks/events and workspaces.
- Do not enable workspace serialization unless needed.
- Use short-lived, narrowly scoped credentials.
- Ensure failed tasks are eventually cleaned up and secrets expire cleanly.

Workspace serialization is configured separately; task recovery does not automatically persist workspace filesystems unless a workspace provider is configured.

## 8. Authorization for Templates and Actions

### 8.1. Restrict Who Can Create or Edit Templates

The Backstage Threat Model recommends restricting template creation/updates to trusted groups. Templates contain actions executed on the backend host; a minor change in step inputs can cause an action to create or delete resources.

For DEVOPS_BACKSTAGE:

- Ingest Templates only from trusted repositories or entity providers.
- Restrict Template registration, editing, and deletion permissions.
- Do not allow users to register arbitrary Template entities from uncontrolled sources.
- Review every change to actions, inputs, credential mappings, and publish targets.
- Assign a clear owner to every template.

### 8.2. Use the Scaffolder Permission Framework

Scaffolder provides permissions controlling task creation, task read/cancel, template parameter/step reads, and action execution. `actionExecutePermission` can restrict actions by ID or by input conditions.

In default configuration, all internal users are permitted to execute templates. If organizational policy requires restricting users, operators must enable and configure the Permission Framework on the backend; do not assume sensitive actions are blocked merely because a template is hidden on the frontend.

Example policy rules:

- Developers may run actions creating repositories in approved namespaces.
- Only Platform Engineering may run actions provisioning production resources.
- Actions deleting or updating existing resources require a separate permission group.
- Certain parameters/steps tagged `secret` are readable only by authorized roles.
- Task read/cancel is restricted to creators or operations teams.

Some permissions/action conditions in current Backstage documentation are exported from alpha entry points. Check the API stage and Backstage version before using them in production.

Do not rely on hiding buttons or template cards on the frontend. Permissions must be configured in backend policy. UI filtering affects template discoverability, not authorization.

### 8.3. `requireScmUserCredentials` Does Not Protect Every Custom Action

Backstage provides `scaffolder.requireScmUserCredentials` for certain built-in GitHub, GitLab, Bitbucket, and Azure DevOps actions. This setting requires supported actions to use user-provided credentials.

Backstage documentation notes that custom actions and SCM readers not accepting user tokens are unaffected by this option. Therefore, custom actions must design their own credential models and authorization; do not assume enabling `requireScmUserCredentials` protects all custom actions.

### 8.4. Distinguish Identity from Target System Permissions

Backstage permissions determine which users can invoke which actions. They do not automatically constrain OAuth tokens or service accounts used by the action against Git, cloud, or Kubernetes.

For instance, a user has permission to run a development deploy action, while the backend token holds full production admin privileges. If the action does not check environment and resource scope, the backend token can turn a permitted operation into privilege escalation.

Verify both layers:

1. Backstage policy: who can run the action, with which inputs/resources?
2. Provider IAM/OAuth: which projects, repositories, namespaces, and environments can the action's credential operate on?

## 9. Side Effects, Retries, and Idempotency

Custom actions may create repositories, provision cloud resources, open pull requests, or trigger deployments. These operations have side effects outside the workspace.

Tasks can be retried manually or recovered after a worker restart. An action may run again if a side effect succeeded before the task persisted step completion.

Therefore:

- Design actions to be idempotent.
- Use idempotency keys or deterministic resource names.
- Check whether a resource already exists before creating it.
- Use `ctx.checkpoint` for operations that must not re-run during task recovery.
- Persist resource IDs needed for cleanup or resumption.
- Define behavior when a subsequent step fails.
- Provide compensating/cleanup actions if a template provisions multiple resources.
- Never assume a retry is a fresh run guaranteed to have caused no prior side effects.

Conceptual checkpoint example:

```ts
const result = await ctx.checkpoint?.({
  key: 'create.release-resource.v1',

  fn: async () => {
    return await createReleaseResource({
      name: ctx.input.resourceName,
      environment: ctx.input.environment,
    });
  },
});

ctx.output('resourceId', result?.id);
```

Checkpoints require unique keys within a task scope. If the stored data shape changes, version the key to avoid reading cached checkpoint results with an obsolete shape.

## 10. Security Testing for Custom Actions

### 10.1. Unit Testing with Mock Action Context

Backstage provides `createMockActionContext` from `@backstage/plugin-scaffolder-node-test-utils`. Temporary workspaces can be created with `createMockDirectory` from `@backstage/backend-test-utils`.

Example:

```ts
import { createMockDirectory } from '@backstage/backend-test-utils';
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import fs from 'fs-extra';
import path from 'node:path';
import { createConfigFileAction } from './createConfigFileAction';

describe('devops:config:create', () => {
  const workspace = createMockDirectory();
  const action = createConfigFileAction();

  it('writes a file inside the workspace', async () => {
    const context = createMockActionContext({
      workspacePath: workspace.resolve('workspace'),
      input: {
        relativePath: 'config/service.yaml',
        contents: 'name: payments',
      },
    });

    await action.handler(context);

    const filePath = path.join(
      workspace.resolve('workspace'),
      'config/service.yaml',
    );

    await expect(fs.readFile(filePath, 'utf8')).resolves.toBe(
      'name: payments',
    );

    expect(context.output).toHaveBeenCalledWith(
      'relativePath',
      'config/service.yaml',
    );
  });
});
```

### 10.2. Testing Path Traversal

Tests must verify traversal inputs are rejected and no files are created outside the workspace:

```ts
it.each([
  '../outside.yaml',
  'config/../../outside.yaml',
  '/etc/passwd',
  'C:\\Windows\\win.ini',
  '\\\\server\\share\\file.yaml',
])('rejects unsafe path %s', async relativePath => {
  const context = createMockActionContext({
    workspacePath: workspace.resolve('workspace'),
    input: {
      relativePath,
      contents: 'unexpected',
    },
  });

  await expect(action.handler(context)).rejects.toThrow();
});
```

Depending on the OS, some Windows paths may not be treated as absolute on Unix. Run tests on the production target OS/container or cross-check both forward-slash and backslash separators.

### 10.3. Essential Security Test Suite

| Category | Test cases |
| --- | --- |
| Input | Missing fields, wrong types, oversized strings, oversized arrays |
| Path | `../`, absolute paths, drive paths, UNC, encoded traversal |
| Symlink | Symlink chains, dangling symlinks, symlinks in parent directories |
| Archive | Zip Slip, absolute entries, symlink entries, archive bombs |
| File | Overwriting existing files, special files, permission denied, disk full |
| Process | Shell metacharacters, command substitution, timeouts, oversized output |
| URL | HTTP instead of HTTPS, non-allowlisted hosts, redirects, private IPs |
| Secret | Tokens absent from logs, outputs, exceptions, or task results |
| Permission | Unauthorized user invoking action, production input rejected |
| Retry | Re-running action does not create duplicate resources |
| Failure | Provider timeouts, partial success, cleanup failure |

Do not test only the happy path. Test every boundary where data leaves Scaffolder or triggers side effects.

## 11. Auditing and Observability

The Scaffolder backend emits audit events for operations such as:

- Fetching template parameter schemas.
- Fetching installed action lists.
- Creating, reading, canceling, and retrying tasks.
- Streaming task events/logs.
- Dry-runs.
- Starting and completing task execution.

For custom actions with side effects, log additional organizational audit metadata:

- Actor/user identity.
- Template name and task ID.
- Action ID and version.
- Resource target and environment.
- Operation type.
- Outcome, duration, and correlation ID.
- Created or modified resource ID.

Never put secrets, tokens, or sensitive content into audit events. Audit logs must be stored in systems with restricted read access and appropriate retention.

Monitor for anomalous signals:

- Spikes in task or action execution volume.
- A user invoking sensitive actions at high frequency.
- Repeated path validation or permission failures.
- Long-running actions, timeouts, or oversized outputs.
- Production resources created/deleted outside deployment windows.
- Templates or actions modified outside the review process.

## 12. Common Mistakes and Fixes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Concatenating `workspacePath` with input strings | Path traversal | Use `resolveSafeChildPath` and schema allowlists |
| Validating paths only on the frontend | Direct API calls bypass validation | Validate in action schema and handler |
| Assuming path helper is safe across all versions | Symlink bypass in older dependencies | Check advisories and resolved dependency versions |
| Extracting archives without checking entries | Zip Slip, symlink traversal | Validate every entry and cap archive limits |
| Using `exec` with command strings | Command injection | Use `execFile`/`spawn` with fixed `argv`, `shell: false` |
| Accepting arbitrary URLs | SSRF and metadata/private network access | Allowlist hosts, validate redirects/IPs, enforce egress |
| Logging entire `ctx.input` | Token or sensitive data exposure | Log safe metadata, redact |
| Putting secrets into `ctx.output` | Secret exposure via step or task outputs | Output only non-sensitive resource IDs/URLs |
| Hiding actions only in frontend | Endpoint remains callable | Configure `actionExecutePermission` on backend |
| Using one admin service token | Privilege escalation via inputs | Scope credentials and validate resources/actions |
| Neglecting idempotency | Retries create duplicate resources | Use checkpoints or idempotency keys |
| Installing templates from arbitrary sources | Templates alter backend behavior | Ingest only from trusted SCM and review owners |
| Using workspaces for persistent storage | File leakage or accumulation | Enforce cleanup and retention policies |
| Assuming `requireScmUserCredentials` protects custom actions | Custom actions are unaffected by default | Design custom credential model and permission checks |

## 13. Pre-Production Review Workflow for Custom Actions

1. Identify which resources the action creates, reads, updates, or deletes.
2. Document data sources: user input, template source, config, secrets, or external APIs.
3. Define input/output schemas and size limits.
4. Define path root, allowed directories, and file extension allowlists.
5. Use `resolveSafeChildPath` for all external-data-derived file paths.
6. Check dependency versions and advisories related to path resolution.
7. Review symlinks, archive extraction, and filesystem permissions.
8. Review process execution, executable allowlists, `argv`, timeouts, and environment.
9. Review URL allowlists, redirects, DNS/IP, and network egress.
10. Define credentials, IAM scopes, secret lifecycles, and rotation procedures.
11. Configure Scaffolder permissions for templates, actions, and tasks.
12. Allow Templates only from trusted SCM sources and maintainers.
13. Test traversal, injection, SSRF, secret leakage, and retries.
14. Enable audit events, dashboards, and alerts for actions with side effects.
15. Run staging/canary tests with least-privilege test credentials.
16. Maintain rollback, cleanup, and credential revocation plans.

### Pre-Production Checklist

- [ ] Inputs are validated on the backend with schemas.
- [ ] Allowlists exist for paths, hosts, namespaces, environments, and operations.
- [ ] All filesystem paths are confined to the workspace or approved roots.
- [ ] `resolveSafeChildPath` and related dependencies are patched.
- [ ] Symlinks, archive entries, and file overwrites are controlled.
- [ ] No arbitrary command strings or executables are accepted from users.
- [ ] Processes run with timeouts, `maxBuffer`, `shell: false`, and minimal environments.
- [ ] URLs and redirects are controlled; network egress is restricted.
- [ ] Secrets do not appear in logs, outputs, or error messages.
- [ ] Action permissions and template ownership are configured.
- [ ] Credentials are minimally scoped without shared admin tokens.
- [ ] Actions are idempotent or protected by appropriate checkpoints.
- [ ] Unit/integration security tests cover failure cases.
- [ ] Auditing, monitoring, cleanup, and rollback are in place.

## 14. Hands-On Exercise: Safe Config File Creation Custom Action

**Context:** DEVOPS_BACKSTAGE provides a template to create a new service. Custom action `devops:config:create` writes `service.yaml` into the workspace prior to publishing the repository. Users enter the service name and description; the action has file-write capability and the template subsequently publishes to SCM.

**Tasks:**

1. Create a scaffolder backend module to register the custom action.
2. Define input schemas for `relativePath` and `contents`.
3. Permit only YAML files under the `config` directory.
4. Bound path length and contents size.
5. Use `resolveSafeChildPath` with `ctx.workspacePath`.
6. Reject path traversal, absolute paths, and paths with invalid segments.
7. Write files using a mechanism rejecting unintended overwrites.
8. Output only the relative path, never file contents.
9. Never log the entire `ctx.input`.
10. Write unit tests using `createMockActionContext` and `createMockDirectory`.
11. Test `../`, absolute paths, Windows paths, and symlinks.
12. Add a permission policy so only the Platform Engineering group can execute production publish actions.
13. Verify the action cannot invoke host paths or endpoints outside the allowlist.
14. Enable auditing and confirm tasks record actor, action ID, resource, and outcome.
15. Write a rollback plan if file generation or publishing fails.

Review template:

```markdown
# Custom Action Security Review

## Action identity
- Action ID:
- Package/module:
- Owner:
- Template source:
- Backstage release:

## Data flow
- User inputs:
- Template inputs:
- Backend configuration:
- Secrets:
- External responses:
- Outputs:

## Filesystem
- Workspace root:
- Allowed directories:
- Allowed extensions:
- resolveSafeChildPath:
- Symlink/archive handling:
- Overwrite policy:

## Execution
- External executable/API:
- Allowed arguments:
- Timeout and size limits:
- URL/host allowlist:
- Network egress:
- Credential scope:

## Authorization
- Template owner:
- Action permission:
- Task permission:
- Production approval:
- Provider IAM policy:

## Validation
- Invalid input tests:
- Traversal tests:
- Symlink tests:
- Injection tests:
- SSRF tests:
- Secret leakage tests:
- Retry/idempotency tests:

## Operations
- Audit event:
- Metrics/alerts:
- Cleanup:
- Rollback:
- Credential rotation:
```

### Self-Assessment Criteria

- Accurately describe data flow into custom action handlers.
- Treat user inputs and template sources as untrusted data.
- Validate inputs using backend schemas.
- Use `resolveSafeChildPath` and control symlinks/archives.
- Understand `CVE-2026-24047` risks and dependency patching.
- Prevent command injection and SSRF.
- Protect secrets, logs, and action outputs.
- Apply the permission framework and template source governance.
- Design idempotent actions across retries/recovery.
- Have negative tests, auditing, monitoring, and rollback.

## 15. Connecting to DEVOPS_BACKSTAGE Capabilities

Custom action controls safeguard the developer portal's self-service workflows:

- **Software Templates:** inputs and actions are validated, bounding repository and resource creation rights.
- **Software Catalog:** Templates are ingested only from trusted sources, preventing users from introducing arbitrary executable templates into the Catalog.
- **Software Catalog ownership:** actions use verified owners/resources instead of trusting form-submitted owner strings.
- **TechDocs:** generated documentation files stay confined to the workspace without unintended file overwrites.
- **CI/CD:** processes, pipelines, and deployment actions use narrowly scoped credentials, timeouts, and auditing.
- **Cloud integrations:** URLs, namespaces, projects, and environments are allowlisted; preventing SSRF and privilege escalation.
- **Identity and Permissions:** policies determine who can execute which actions on which resources.
- **Platform governance:** templates/actions have owners, reviews, versioning, auditing, and revocation processes.

Custom actions are the intersection between user-supplied data and organizational backend privileges. When paths, inputs, processes, URLs, secrets, and permissions all have clear boundaries, DEVOPS_BACKSTAGE can provide a self-service experience while controlling the impact of every execution.

## References

Official Backstage documentation and related advisories:

- [Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/): `createTemplateAction`, input/output schemas, handler context, and `resolveSafeChildPath`.
- [Backstage Threat Model](https://backstage.io/docs/overview/threat-model/): Scaffolder execution on backend host, template trust, and operator responsibilities.
- [Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/): `actionExecutePermission`, task permissions, and parameter/step authorization.
- [Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/): `defaultEnvironment` secrets, secret masking, task recovery, and `requireScmUserCredentials`.
- [Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/): `createMockActionContext`, `createMockDirectory`, and custom action testing.
- [Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/): task, step, action, and dry-run audit events.
- [GHSA-2p49-45hj-7mc9 / CVE-2026-24047](https://github.com/backstage/backstage/security/advisories/GHSA-2p49-45hj-7mc9): `resolveSafeChildPath` symlink-chain and dangling-symlink bypass.
