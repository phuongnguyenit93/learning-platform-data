# Reading Temporary Workspaces and Safe Path Manipulation

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Custom actions  
> **Objective:** Build custom Scaffolder actions that can read, create, update, and delete files in a template run's workspace without allowing paths to escape the assigned directory. This lesson applies to Backstage self-service workflows where Software Templates create repositories, catalog descriptors, CI/CD configurations, and TechDocs documentation.

## 1. Why Do Custom Actions Need to Understand Workspaces?

Custom actions extend Backstage Scaffolder with organization-specific logic. An action might generate configuration files, read generated metadata, transform content, validate repository structure, or prepare artifacts for a subsequent publish step.

In a portal combining Software Catalog, Software Templates, and TechDocs, intermediate files are typically created within the same run:

- A template fetches a skeleton into the workspace.
- A custom action adds CI/CD or policy files.
- Another action validates `catalog-info.yaml` and `README`.
- A publish action pushes the result to Git.
- A subsequent step can use the created files to register entities or build documentation.

If a custom action writes files into the wrong directory, the publish step may pick up incorrect data. If an action takes a filename from a user and concatenates it directly with the workspace path, a user could try a path like `../../outside.txt` to write outside the working area. That is a path traversal vulnerability and can affect other files on the machine running Backstage.

Three principles must be understood:

1. The workspace is the working directory of a single Scaffolder task.
2. Any path derived from input must be constrained inside the workspace or a temporary directory owned by the action.
3. Never treat filenames, directory names, or archive contents provided by users as trusted data.

## 2. What Is ctx.workspacePath?

When Scaffolder invokes a custom action's handler, the context provides `ctx.workspacePath`, which holds the absolute path to the working directory for that template run.

Example:

~~~typescript
async handler(ctx) {
  ctx.logger.info('Workspace: ' + ctx.workspacePath);
}
~~~

The workspace is where actions in the same task exchange files. If one action creates `catalog-info.yaml` here, a later action can read that file before publishing the repository.

Key characteristics:

- A workspace belongs to a single template/task run.
- Multiple steps in the same task share this working area.
- Actions can read outputs produced by preceding steps.
- The workspace path is provisioned by Scaffolder; never infer it from `process.cwd()` or the backend source code directory.
- Do not store long-lived business data in the workspace because it is a task working area, not persistent storage.

~~~mermaid
flowchart TD
  Task["Scaffolder task"]
  Workspace["ctx.workspacePath<br/>task workspace"]
  Fetch["fetch:template"]
  Custom["Custom action<br/>read / write files"]
  Publish["publish action"]
  Register["catalog:register"]

  Task --> Workspace
  Workspace --> Fetch
  Fetch --> Custom
  Custom --> Publish
  Publish --> Register
~~~

Example: `fetch:template` generates `skeleton/README.md`, a custom action reads that file to append operational content, and a publish action then uses the finalized result.

### 2.1. Do Not Use process.cwd() as the Workspace

`process.cwd()` is the working directory of the Node.js process. It may be the backend installation directory, a container directory, or a location determined by how the service was launched.

If a custom action writes files to `process.cwd()`, the files may sit outside the task workspace and will not be published with the repository. If input controls the path, a bug could overwrite application files.

Always start from `ctx.workspacePath` when a file is part of the template's output. Only use fixed configured paths for data that the action is explicitly permitted to access outside the workspace under its own security boundary.

## 3. Distinguishing the Workspace from an Action's Private Temporary Directory

Backstage provides `ctx.createTemporaryDirectory()` so a custom action can create its own temporary directory on the runner. This directory is automatically cleaned up according to the lifecycle managed by Scaffolder.

| Need | Appropriate storage location | Reason |
| --- | --- | --- |
| Files that subsequent steps must read or publish | `ctx.workspacePath` | Shared across the task |
| Configuration files generated for the repository | `ctx.workspacePath` | Part of the template result |
| Downloaded archive only for extraction/inspection | Directory from `ctx.createTemporaryDirectory()` | Avoids polluting repository output |
| Intermediate JSON files used only within one action | Action temporary directory | Separates scratch data from output |
| Cache or data that must persist across tasks | Cache service or proper storage | Workspace is not durable storage |
| Reports users need to download or publish | Workspace or explicitly designed output | Must exist until the consuming step |

Example of creating a temporary directory:

~~~typescript
async handler(ctx) {
  const scratchPath = await ctx.createTemporaryDirectory();

  ctx.logger.info('Created temporary workspace for intermediate files');

  // Store downloaded archives or intermediate data inside scratchPath.
}
~~~

If an action downloads an archive to inspect metadata and only writes the required files into the repository, download the archive into the temporary directory. After processing, place only the desired output into `ctx.workspacePath`.

Do not create random directories under `/tmp` or system drives manually. Use the context helper so Scaffolder manages the temporary directory lifecycle.

### 3.1. Workspace and Task Recovery

Task recovery and workspace serialization are related but distinct capabilities. When task recovery is enabled, Scaffolder can resume a task after a worker stops. However, the workspace filesystem is not automatically persisted just because recovery is enabled.

If the workspace must survive restarts, install and configure an appropriate workspace provider via `scaffolder.taskRecovery.workspaceProvider`. Without workspace serialization configured, never design custom actions assuming workspace files are guaranteed to remain after a backend restart.

## 4. Path Traversal: The Risk of Concatenating Paths from Input

Suppose a template lets the user enter a filename:

~~~yaml
parameters:
  - title: File to create
    required:
      - filename
    properties:
      filename:
        title: File name
        type: string
~~~

A custom action might receive `ctx.input.filename`. If you write:

~~~typescript
const targetPath = path.join(ctx.workspacePath, ctx.input.filename);
await fs.outputFile(targetPath, ctx.input.contents);
~~~

this handling is unsafe. Users could send values such as:

| Input | Attack intent or error |
| --- | --- |
| `../../outside.txt` | Step out of the workspace |
| `../../../app-config.yaml` | Attempt to overwrite backend configuration |
| `/etc/hosts` | Use an absolute path on Linux |
| `C:\Windows\Temp\file.txt` | Use an absolute path on Windows |
| `..\..\outside.txt` | Use Windows path separators for traversal |
| `folder/../../outside.txt` | Traversal after a valid path prefix |

`path.join()` or `path.resolve()` only normalize paths; they do not enforce a policy that the result must stay inside the workspace. Never use string concatenation, template strings, or plain joins as a security boundary for user-controlled input.

## 5. Using resolveSafeChildPath to Constrain Paths

Backstage provides `resolveSafeChildPath(base, path)` from `@backstage/backend-plugin-api`. It takes a base directory and a target path, returning a path guaranteed to be inside or equal to the base directory; if the path escapes the base, the operation is rejected.

~~~typescript
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';

const targetPath = resolveSafeChildPath(
  ctx.workspacePath,
  ctx.input.filename,
);
~~~

Use this helper for reading, writing, deleting, checking, or extracting files whenever a path may originate from input.

File writing example:

~~~typescript
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import fs from 'fs-extra';

async function writeWorkspaceFile(
  workspacePath: string,
  filename: string,
  contents: string,
) {
  const targetPath = resolveSafeChildPath(workspacePath, filename);

  await fs.outputFile(targetPath, contents, 'utf8');
}
~~~

### 5.1. The Base Path Must Be the Exact Allowed Directory

The first argument defines the boundary. Passing an overly broad base directory such as `/` or the backend installation directory protects too wide a scope and fails to isolate the task.

Correct example:

~~~typescript
const targetPath = resolveSafeChildPath(
  ctx.workspacePath,
  relativeFilename,
);
~~~

Architecturally incorrect example:

~~~typescript
const targetPath = resolveSafeChildPath(
  process.cwd(),
  relativeFilename,
);
~~~

Choose the narrowest base path the action needs. If an action processes an archive inside a scratch directory, the base path must be the scratch directory, not the entire filesystem.

### 5.2. Using isChildPath When Only Checking

If you only need to check whether an existing path resides within an allowed directory, Backstage also provides `isChildPath`. That function is suitable for a predicate check, whereas `resolveSafeChildPath` should be used to build a safe target path for file operations.

Do not re-implement path containment checks using string comparisons such as `target.startsWith(base)`. String prefix checks can be fooled by sibling directories sharing a prefix, differing separators, or normalization differences.

## 6. Validating Inputs Before Filesystem Operations

A custom action's input schema should constrain data types, lengths, and formats. For relative paths, reject absolute paths, traversal segments, unexpected separators, and empty values.

Example helper validating relative paths that use forward-slash separators:

~~~typescript
import { posix, win32 } from 'node:path';
import { InputError } from '@backstage/errors';

function assertRelativeWorkspacePath(value: string) {
  const segments = value.split('/');

  if (
    !value ||
    value.includes('\0') ||
    value.includes('\\') ||
    posix.isAbsolute(value) ||
    win32.isAbsolute(value) ||
    segments.some(segment =>
      segment === '' || segment === '.' || segment === '..',
    )
  ) {
    throw new InputError('Expected a safe relative workspace path');
  }
}
~~~

This helper enforces the template input convention, while `resolveSafeChildPath` remains the final path-containment safeguard. Never omit the safe resolver just because the schema filters `..` strings.

Key guidelines:

- Accept relative paths such as `config/app.yaml`.
- Bound path length and content size.
- Reject absolute paths if the action only operates inside the workspace.
- Standardize separator conventions so templates run consistently on Windows and Linux.
- Use an extension allowlist if the action only processes specific file types.
- Never trust values sent by the frontend; both the input schema and backend handler must validate.

## 7. Example Custom Action for Safe File Writing

The following action accepts a relative path and contents, validates the input, resolves the path inside the workspace, and creates the file. It also returns the relative path so subsequent steps can reference it without exposing the runner's absolute path.

~~~typescript
import { posix, win32, dirname } from 'node:path';
import { InputError } from '@backstage/errors';
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import fs from 'fs-extra';

export const createWorkspaceFileAction = () =>
  createTemplateAction({
    id: 'my-company:workspace:file:create',
    description: 'Create a file inside the Scaffolder workspace',
    schema: {
      input: {
        relativePath: z =>
          z.string().min(1).max(240),
        contents: z =>
          z.string().max(262144),
      },
      output: {
        relativePath: z => z.string(),
      },
    },
    async handler(ctx) {
      const relativePath = ctx.input.relativePath;
      const segments = relativePath.split('/');

      if (
        relativePath.includes('\0') ||
        relativePath.includes('\\') ||
        posix.isAbsolute(relativePath) ||
        win32.isAbsolute(relativePath) ||
        segments.some(segment =>
          segment === '' || segment === '.' || segment === '..',
        )
      ) {
        throw new InputError('relativePath must stay inside the workspace');
      }

      const targetPath = resolveSafeChildPath(
        ctx.workspacePath,
        relativePath,
      );

      await fs.ensureDir(dirname(targetPath));
      await fs.outputFile(targetPath, ctx.input.contents, 'utf8');

      ctx.logger.info('Created workspace file: ' + relativePath);
      ctx.output('relativePath', relativePath);
    },
  });
~~~

Key takeaways:

- The action ID is namespaced to avoid colliding with built-in actions.
- The input schema bounds path length and content size.
- The handler enforces the relative path convention.
- `resolveSafeChildPath` builds the target path inside the workspace.
- `ensureDir` creates parent directories if needed.
- `outputFile` writes UTF-8 contents.
- Output returns only the relative path, not the runner's absolute path.

Do not log file contents if the file could contain secrets, tokens, or internal configurations. If an action handles sensitive data, both Scaffolder task logs and outputs must be controlled.

## 8. Safely Reading Files Inside the Workspace

Reading files also requires path containment. If users can choose a filename, never pass that value directly to `fs.readFile()`.

Example:

~~~typescript
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { InputError } from '@backstage/errors';
import fs from 'fs-extra';

async function readWorkspaceText(
  workspacePath: string,
  relativePath: string,
) {
  const targetPath = resolveSafeChildPath(workspacePath, relativePath);
  const stat = await fs.lstat(targetPath);

  if (stat.isSymbolicLink() || !stat.isFile()) {
    throw new InputError('Expected a regular file inside the workspace');
  }

  const maxBytes = 1024 * 1024;
  if (stat.size > maxBytes) {
    throw new InputError('File exceeds the allowed size');
  }

  return fs.readFile(targetPath, 'utf8');
}
~~~

`lstat()` retrieves metadata for the path entry itself and lets you check whether the file is a symbolic link. Size limits prevent loading a huge file into memory just because an input pointed to it.

If an action reads multiple files:

- Determine the base directory to read from.
- Resolve each child path with a safe helper.
- Traverse directories with `readdir({ withFileTypes: true })`.
- Skip or reject symbolic links unless explicitly required by business logic.
- Only read file types on an allowlist.
- Limit file count, per-file size, and total bytes read.

## 9. Listing Directories and Traversing File Trees

A custom action might need to generate a manifest or inspect repository structure. When traversing a file tree, control every entry rather than recursing over paths assembled from input.

Example listing a subdirectory:

~~~typescript
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import fs from 'fs-extra';

async function listWorkspaceFiles(
  workspacePath: string,
  relativeDirectory: string,
) {
  const directoryPath = resolveSafeChildPath(
    workspacePath,
    relativeDirectory,
  );

  const entries = await fs.readdir(directoryPath, {
    withFileTypes: true,
  });

  return entries
    .filter(entry => entry.isFile())
    .map(entry => entry.name);
}
~~~

The example above lists only direct files in the directory. If recursive traversal is required:

1. Resolve the base directory once.
2. Use `Dirent` to distinguish files, directories, and symbolic links.
3. Recurse only into real directories.
4. Reject or skip symbolic links per policy.
5. Bound traversal depth and entry count.
6. Resolve each child path before reading or writing.

Never call `readdir()` and concatenate entry names onto paths via plain string concatenation.

## 10. Deleting Files or Directories Without Deleting the Workspace

A custom action may need to remove temporary files or build directories. You must strictly define which targets the action is allowed to delete.

Example deleting a relative file:

~~~typescript
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { InputError } from '@backstage/errors';
import fs from 'fs-extra';

async function removeWorkspaceFile(
  workspacePath: string,
  relativePath: string,
) {
  if (!relativePath || relativePath === '.' || relativePath === '/') {
    throw new InputError('Refusing to remove the workspace root');
  }

  const targetPath = resolveSafeChildPath(workspacePath, relativePath);
  const stat = await fs.lstat(targetPath);

  if (stat.isSymbolicLink()) {
    throw new InputError('Refusing to remove a symbolic link');
  }

  await fs.remove(targetPath);
}
~~~

Never use raw input to delete the workspace root directly. Never run `fs.emptyDir(ctx.workspacePath)` or `fs.remove(ctx.workspacePath)` unless the action is explicitly responsible for finalizing and cleaning the entire workspace under a tightly controlled design.

For recursive directory deletion, verify the path sits inside a dedicated subdirectory created by the action. Prevent templates from passing broad paths like `.` or `output/..`.

## 11. Symbolic Links, Archive Extraction, and Security Patches

Using `resolveSafeChildPath` alone is not an excuse to skip dependency updates or symbolic link checks.

A symbolic link can point from a location inside the workspace to a file or directory outside the workspace. An intermediate link chain or dangling symlink can cause the resolved destination to differ from the path the action author believed was being accessed.

Backstage published GHSA-2p49-45hj-7mc9 / CVE-2026-24047 regarding bypassing `resolveSafeChildPath` checks via symlink chains and dangling symlinks. The advisory lists `@backstage/cli-common` versions up to 0.1.16 as affected and from 0.1.17 as patched; its description also notes the helper resides in `@backstage/backend-plugin-api` and advises checking for patched versions. Cross-reference the advisory, release notes, and lockfiles to confirm all dependencies in use have received the patch. <https://github.com/backstage/backstage/security/advisories/GHSA-2p49-45hj-7mc9>

Measures to take:

- Use patched Backstage and path-resolution dependency versions.
- Do not allow untrusted templates to create arbitrary symbolic links.
- When traversing directories, do not follow symbolic links unless there is a clear requirement.
- When reading files, check file type with `lstat` and reject symlinks if the action only expects regular files.
- Run the backend under an OS user with minimal filesystem permissions.
- Isolate the backend in a container or runtime with restricted filesystem access.
- Never let Scaffolder write to directories containing backend configuration, source code, or secrets.

### 11.1. Zip Slip When Extracting Archives

Archives can contain entries like `../../outside.txt` or absolute paths. If an extraction library writes files using entry names without constraining the base directory, the archive can write outside the target directory.

When extracting:

1. Inspect each entry's metadata before writing.
2. Reject absolute paths and traversal segments.
3. Resolve each entry using `resolveSafeChildPath(extractRoot, entryPath)`.
4. Reject symbolic links and hard links unless a controlled use case exists.
5. Limit file count, total extracted size, and directory depth.
6. Allow only required extensions or file types.
7. Do not automatically extract into `ctx.workspacePath` if the archive is untrusted; use a scratch directory first and then copy verified files to the workspace.

Never assume an archive's contents are safe based on its filename or because it was downloaded from an internal SCM.

## 12. Using Temporary Directories to Download and Process Intermediate Data

Example of downloading an archive into a temporary directory and moving only validated output files into the workspace:

~~~typescript
import type { ActionContext } from '@backstage/plugin-scaffolder-node';
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import fs from 'fs-extra';

async function prepareArchive(ctx: ActionContext) {
  const scratchPath = await ctx.createTemporaryDirectory();
  const archivePath = resolveSafeChildPath(
    scratchPath,
    'source.zip',
  );

  // Download archive to archivePath using an HTTP client with timeout and size limit.
  // Inspect archive, entry paths, file types, and size before using.

  const outputPath = resolveSafeChildPath(
    ctx.workspacePath,
    'generated/manifest.json',
  );

  await fs.outputFile(outputPath, JSON.stringify({ ready: true }), 'utf8');
}
~~~

This snippet focuses on filesystem boundaries; downloading and extracting should use libraries supporting size limits, timeouts, and entry inspection. Never extract archives using a shell command containing user-supplied paths.

Intermediate data should be automatically removed along with the temporary directory. Only final files needed by subsequent steps should be written to the workspace.

## 13. Cancellation, Resource Limits, and Logging

Custom actions execute within a Scaffolder task. If a task is canceled or the backend needs to abort an action, the context may provide `ctx.signal`. Network calls or long-running operations should respect this signal when supported by the underlying library.

Limits that should be enforced:

| Resource | Control |
| --- | --- |
| Input size | Bound filename length and contents in the schema |
| Read file size | Check `stat.size` before loading into memory |
| File count | Limit number of entries when scanning the workspace |
| Directory depth | Stop traversal beyond a threshold |
| Archives | Limit compressed size, uncompressed size, and entry count |
| Processing time | Use timeouts on network requests and support abort signals |
| Workspace disk usage | Write only needed outputs; avoid unnecessary duplication of large files |

Logs should record diagnostic information such as task ID, step ID, relative path, and operation outcome. Avoid logging sensitive file contents, tokens, secrets, or unnecessary absolute paths.

Example:

~~~typescript
ctx.logger.info('Processing workspace file for task ' + ctx.task.id);
~~~

Never return full file contents or secrets in `ctx.output`. Emit only the metadata needed by subsequent steps.

### 13.1. Do Not Use the Workspace as Persistent State Storage

If an action needs to record that an API call created a resource in an external system, use checkpoints or appropriate storage to manage state and retryability. Never assume workspace files act as a durable record across task recovery.

Backstage documentation distinguishes task recovery from workspace serialization. If a workflow must recover filesystem state after a restart, configure an appropriate workspace provider; otherwise, design actions so they can safely regenerate files or re-process work.

## 14. Registering Custom Actions and Using Them in Templates

Custom actions are created with `createTemplateAction` and registered with the Scaffolder backend. Action names should carry an organizational namespace and follow `provider:entity:verb` to prevent collisions with built-in actions.

Example registering an action through a backend module:

~~~typescript
import { createBackendModule } from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from '@backstage/plugin-scaffolder-node/alpha';
import { createWorkspaceFileAction } from './actions/createWorkspaceFile';

export const customScaffolderModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'workspace-actions',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ scaffolder }) {
        scaffolder.addActions(createWorkspaceFileAction());
      },
    });
  },
});
~~~

Module and extension point registration must match your application's backend system and package versions.

A template can invoke the action:

~~~yaml
steps:
  - id: create-config
    name: Create configuration file
    action: my-company:workspace:file:create
    input:
      relativePath: config/service.yaml
      contents: |
        service:
          name: payments-api
          owner: group:default/payments

  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: github.com?owner=platform-engineering&repo=payments-api
~~~

The first action writes the file in the workspace; the subsequent publish action pushes that file into the repository. If the action mistakenly wrote to a scratch directory, the file would not be published with the template output.

## 15. Testing Custom Actions with a Mock Workspace

Backstage provides `createMockActionContext` in `@backstage/plugin-scaffolder-node-test-utils`. Tests can pass a dedicated `workspacePath` to verify files are written to the exact expected location.

Example:

~~~typescript
import fs from 'fs-extra';
import path from 'node:path';
import { createMockDirectory } from '@backstage/backend-test-utils';
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import { createWorkspaceFileAction } from './createWorkspaceFile';

describe('my-company:workspace:file:create', () => {
  const workspacePath = createMockDirectory().resolve('workspace');
  const action = createWorkspaceFileAction();

  it('writes a file inside the workspace', async () => {
    const ctx = createMockActionContext({
      input: {
        relativePath: 'generated/README.md',
        contents: '# Payments API',
      },
      workspacePath,
    });

    await action.handler(ctx);

    await expect(
      fs.readFile(
        path.join(workspacePath, 'generated', 'README.md'),
        'utf8',
      ),
    ).resolves.toBe('# Payments API');
  });

  it('rejects a path that traverses outside the workspace', async () => {
    const ctx = createMockActionContext({
      input: {
        relativePath: '../outside.txt',
        contents: 'should not be written',
      },
      workspacePath,
    });

    await expect(action.handler(ctx)).rejects.toThrow();
  });
});
~~~

### 15.1. Security Test Matrix

| Case | Expected outcome |
| --- | --- |
| `generated/README.md` | Written successfully inside the workspace |
| `../outside.txt` | Rejected |
| `/etc/passwd` | Rejected |
| Windows absolute path | Rejected |
| Path containing `..` segment | Rejected |
| Missing file when reading | Clear error returned |
| Directory instead of file | Rejected |
| File exceeding size limit | Rejected |
| Symbolic link pointing outside | Rejected; path resolution dependency must be patched |
| Archive containing traversal entries | Entries rejected before writing |
| Task canceled | Action stops when operation supports abort signal |
| Scratch directory | Cleaned up per helper lifecycle |

Symlink tests should run on an environment supporting symlinks with permission to create them. Testing should cover direct links, link chains, and dangling links, while also confirming installed dependencies carry the security patch.

## 16. Common Pitfalls and How to Fix Them

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| File missing from repository | Action wrote to temporary directory instead of workspace | Write outputs meant for publishing into `ctx.workspacePath` |
| File ends up in backend directory | Used `process.cwd()` or hardcoded path | Use the workspace path provided by context |
| Action throws path escapes base | Input contains traversal or absolute path | Validate relative path and resolve safely |
| File written successfully but next step cannot read it | Steps use different paths or file is in wrong directory | Standardize relative paths across the workflow |
| File read succeeds but content is huge | No size limit enforced | Check `stat.size` before reading |
| Archive writes files outside target directory | Zip Slip or symlink entry | Validate every entry and use safe child path resolution |
| Action works on Linux but fails on Windows | Path separators or drive letters handled inconsistently | Use Backstage helpers and strict relative path conventions |
| Symlink traversal still possible | Path-resolution dependency lacks patch | Check advisories and lockfiles; upgrade dependencies |
| Workspace lost after restart | Task recovery lacks workspace provider configuration | Configure workspace provider or redesign to regenerate workspace |
| Temporary directory retains unexpected data | Used manually created directory instead of context helper | Use `ctx.createTemporaryDirectory()` |
| Wrong file deleted | Deleted path from input without base containment or scope checks | Resolve safe path, check against root, and verify file type before deleting |

## 17. Lab Exercise: Creating a Safe Manifest Reader and Writer Action

### Objective

Create a custom action for the Payments API template to:

- Read a configuration file inside the workspace.
- Verify the file exists and does not exceed a size limit.
- Write a JSON manifest into the `generated` directory.
- Return the relative path for subsequent steps to consume.
- Reject paths that escape the workspace.

### Step 1 — Declare Inputs

Define inputs including:

- `sourcePath`: relative path to the file to read.
- `outputPath`: relative path to the manifest file to write.
- `maxBytes`: read file size limit with an appropriate default and maximum.

### Step 2 — Validate Paths

- Reject empty and absolute paths.
- Reject `.` and `..` segments.
- Reject backslashes if the action convention requires `/`.
- Use `resolveSafeChildPath` for both source and destination.

### Step 3 — Read Source

- Use `lstat` to verify it is a regular file.
- Check size before reading.
- Read with the specified encoding.
- Handle `ENOENT`, `EACCES`, and non-regular files.

### Step 4 — Generate Manifest

- Parse contents according to the expected format.
- Extract only needed fields.
- Write JSON to the output path inside the workspace.
- Return the relative path via `ctx.output`.

### Step 5 — Test

Test a valid file, a missing file, a directory instead of a file, an oversized file, path traversal, an absolute path, and a symlink. Confirm every rejected case creates no files outside the workspace.

### Completion Criteria

- Action operates solely within the assigned workspace.
- Created file can be consumed by a subsequent publish step.
- Scratch data does not appear in the repository.
- Invalid inputs are rejected on the backend.
- Large files, symlinks, and archives are controlled.
- Logs contain no sensitive contents.
- Tests cover both valid paths and path traversal attempts.

## 18. Pre-Release Checklist for Filesystem Custom Actions

- [ ] Identified which files belong in repository output versus scratch space.
- [ ] Using `ctx.workspacePath` for files shared across steps.
- [ ] Using `ctx.createTemporaryDirectory()` for intermediate data.
- [ ] Not using `process.cwd()` or hardcoded paths as a workspace.
- [ ] Not using string concatenation or plain `path.join()` on untrusted inputs.
- [ ] Using `resolveSafeChildPath` with the narrowest appropriate base path.
- [ ] Validating inputs as relative paths matching action conventions.
- [ ] Checking file types via `lstat` before reading or deleting.
- [ ] Not following symbolic links outside permitted scope.
- [ ] Updated dependencies per current symlink/path-traversal advisories.
- [ ] Bounded file size, entry count, depth, and archive volume.
- [ ] Validated every archive entry before extraction.
- [ ] Disallowed deleting the workspace root or broad out-of-scope directories.
- [ ] Using `ctx.signal` for long operations where supported by libraries.
- [ ] Not logging secrets or sensitive file contents.
- [ ] Tested traversal on both Windows and Linux when running cross-platform.
- [ ] Tested symlink chains and dangling symlinks with patched dependencies.
- [ ] Configured a workspace provider if task recovery requires filesystem serialization.

## References

- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/): creating actions, input/output schemas, context, and temporary directories.
- [Backstage — ActionContext API](https://backstage.io/api/next/types/_backstage_plugin-scaffolder-node.index.ActionContext.html): `workspacePath`, `createTemporaryDirectory`, `signal`, and context properties.
- [Backstage — resolveSafeChildPath API](https://backstage.io/api/next/functions/_backstage_backend-plugin-api.index.resolveSafeChildPath.html): constraining paths inside a base path.
- [Backstage — SECURITY.md](https://github.com/backstage/backstage/blob/master/SECURITY.md): local file path resolution rules and recommendations for `resolveSafeChildPath`.
- [Backstage — Writing Tests For Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/): `createMockActionContext` and `workspacePath` in unit tests.
- [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/): task recovery and workspace serialization.
- [Backstage — GHSA-2p49-45hj-7mc9](https://github.com/backstage/backstage/security/advisories/GHSA-2p49-45hj-7mc9): symlink chain/dangling symlink bypass in `resolveSafeChildPath`, published January 2026.

> **Version note:** Scaffolder context APIs and path helpers may change across Backstage versions. These examples use `createTemplateAction`, `ctx.workspacePath`, `ctx.createTemporaryDirectory`, and `resolveSafeChildPath`; verify the pinned packages in your repository and check security advisories before releasing.
