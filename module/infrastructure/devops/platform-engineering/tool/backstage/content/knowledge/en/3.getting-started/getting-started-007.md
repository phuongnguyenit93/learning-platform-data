# Running Built-In TypeScript, Lint, and Test Checks in Backstage

## 1. Purpose of the Verification Step

After initializing and running a Backstage application, the next step is **confirming that the codebase can be checked and tested reproducibly**. A web page opening in a browser does not prove that all packages in the monorepo compile cleanly, follow coding conventions, or behave correctly when facing real data and errors.

In the **DEVOPS_BACKSTAGE** module, we build a developer portal integrating **Software Catalog**, ownership metadata, **Software Templates**, **TechDocs**, DevOps plugins, and identity management. A TypeScript, lint, or test defect at any layer can disrupt the self-service experience—from Catalog views and service scaffolding to backend integration APIs.

Three check groups serve distinct purposes:

| Group | Core Question | Example Defects Caught |
| --- | --- | --- |
| **TypeScript type checking** | Are data types and contracts consistent across packages? | Accessing nonexistent properties, passing wrong types, misusing Backstage APIs |
| **Lint** | Does the code follow configured quality rules and API usage patterns? | Unused imports, unused variables, violating a repository ESLint rule |
| **Tests** | Does behavior specified by test cases still hold? | Incorrect Catalog filter output, buggy upstream error handling, component failing to render error states |

**Expected Outcome:** Learners identify existing scripts, execute and explain all three check groups, distinguish environment issues from code defects, fix an intentional error, and re-verify using the exact failing command.

## 2. Understanding Monorepo Scope Before Running Commands

A Backstage application typically places runnable applications under `packages/` and internally developed plugins under `plugins/`:

```text
developer-portal/
├── package.json                  # Repository-level scripts and workspace declarations
├── yarn.lock
├── packages/
│   ├── app/                      # Backstage UI
│   │   ├── package.json
│   │   └── src/
│   └── backend/                  # Backstage server
│       ├── package.json
│       └── src/
└── plugins/
    ├── portal/                   # Internally developed UI plugin
    │   ├── package.json
    │   └── src/
    ├── portal-backend/           # Backend plugin
    │   ├── package.json
    │   └── src/
    └── portal-common/            # Shared types/contracts
        ├── package.json
        └── src/
```

This is an **illustrative structure**. A new project may contain only `packages/app` and `packages/backend`; do not create extra `plugins/` directories just for this check exercise. Several frontend/backend plugins are installed from npm rather than residing in the source tree.

Each workspace has its own `package.json` and a package name declared in the `name` field. That name might be `app`, `backend`, `@internal/plugin-portal`, or another project-chosen name. `yarn workspace` commands require the **package name**, not the directory path.

Verification has two scopes:

1. **Whole repository:** suitable for establishing a baseline after initialization or before merging branches and deploying. A change to shared types can affect multiple packages.
2. **Single workspace:** suitable when editing a specific plugin for fast feedback; afterward, you must still verify consumers and repository-wide scope per CI policy.

The commands below use Yarn because it is standard in Backstage projects. **Scripts and CLI flags depend on the Backstage version, Yarn version, scaffold method, and repository config.** Before running anything, inspect the scripts declared in `package.json`; do not infer script names from another version's example.

## 3. Preparing the Environment and Discovering Actual Scripts

Open a terminal at the Backstage repository root and verify the Node.js and Yarn versions used by the project:

```bash
node --version
yarn --version
yarn run
```

`yarn run` lists available scripts; inspect root `package.json` and the target workspace's `package.json` to confirm exact script names and definitions. If the repository includes `packageManager`, Corepack configuration, `.nvmrc`, or Node.js guidelines, use that matching version. Do not upgrade Node/Yarn arbitrarily just to bypass test failures, as incompatible versions can introduce new errors.

**Illustrative** example—not a fixed configuration across all Backstage releases:

```json
{
  "scripts": {
    "tsc": "tsc",
    "lint": "backstage-cli repo lint",
    "test": "backstage-cli repo test"
  }
}
```

Some projects use `backstage-cli package lint` and `backstage-cli package test` at the workspace level; others may use ESLint, Jest, Vitest, or custom wrapper scripts. **The names `tsc`, `lint`, and `test` are meaningful only when actually defined** in the package being executed.

If dependencies are not installed yet, restore them per repository instructions using the existing package manager and lockfile. Then check Git status to see whether uncommitted local changes exist:

```bash
git status --short
```

This is especially helpful when checking a baseline: if tests fail before any code edits, record clearly whether the issue pre-existed or resulted from your changes. Never delete the lockfile, wipe the working directory, or mass-update dependencies to fix an uncategorized failure.

## 4. Running TypeScript Checks

### 4.1. Executing Type Checking

When root `package.json` defines a `tsc` script, run:

```bash
yarn tsc
```

In some repositories, `tsc` invokes the TypeScript compiler directly; in others, the script checks multiple project references. Inspect the script and `tsconfig.json`/project references to understand **which packages are actually checked**. Type checking can be executed with `--noEmit` to avoid generating JavaScript outputs, though only pass flags supported by the project's script and config.

Example error:

```text
src/api/getEntity.ts:12:18 - error TS2339:
Property 'ownerName' does not exist on type 'Entity'.
```

Error `TS2339` means code is accessing a property absent from the declared type. In Backstage, entity metadata follows a specific schema; do not assume an entity always has a root-level `ownerName` property. In the Catalog, ownership data usually resides in `spec.owner` on applicable entity kinds, and missing values must be handled.

Illustrative TypeScript snippet showing safe handling of uncertain values:

```ts
type ServiceMetadata = {
  name: string;
  owner?: string;
};

export function ownerLabel(service: ServiceMetadata): string {
  return service.owner?.trim() || 'Unspecified';
}
```

This example uses a custom type to demonstrate optional-field handling; **do not claim `ServiceMetadata` is the official Catalog `Entity` type**. When writing real plugins, import types from official API packages and work against that entity schema.

### 4.2. Common TypeScript Errors in Backstage

| Common Message | Possible Cause | How to Check |
| --- | --- | --- |
| `TS2307 Cannot find module` | Missing dependency, wrong package import name, unexported entrypoint, incomplete install | Check `dependencies`, workspace package name, imports/exports, and installation |
| `TS2339 Property does not exist` | Field missing from type, wrong API version used | Inspect actual type definition and API compatibility |
| `TS2322 Type ... is not assignable` | Value, callback, or props type mismatch | Compare both sides of assignment and align contracts |
| `TS18048 ... is possibly undefined` | Accessing optional data without checks | Add guards, optional chaining, or meaningful business fallbacks |
| Type error appears only in another package | Shared type change broke downstream consumers | Check `-common` packages, public exports, and import sites |

**Do not use `as any`, `@ts-ignore`, or disable `strict` mode broadly just to make checks green.** That typically hides contract bugs at frontend/backend boundaries. If a type assertion is necessary, validate the runtime data properly; TypeScript only verifies compile-time types and does not validate runtime HTTP payloads.

## 5. Running Lint and Analyzing Results

Lint checks source code rules configured by the repository. Backstage commonly uses ESLint with rules tailored for TypeScript, React, and Backstage APIs, though exact rulesets vary across versions and templates.

If a `lint` script exists, run at root:

```bash
yarn lint
```

To check a single workspace, grab its `name` from that workspace's `package.json` and run its package script:

```bash
# Example applies only when this package and script exist
yarn workspace @internal/plugin-portal lint
```

Example lint error:

```ts
const apiUrl = '/api/catalog';

export function headerTitle() {
  return 'Developer Portal';
}
```

If `no-unused-vars`/`@typescript-eslint/no-unused-vars` is enabled, the unused `apiUrl` variable triggers a lint failure. The fix is to remove the variable or use it intentionally—not to add meaningless suppression comments.

Distinguish the outputs:

- **Error:** rule violation at error severity, normally causing a non-zero exit code.
- **Warning:** quality notice; pipelines may still fail if configured with a warning threshold.
- **Formatter:** Prettier or another formatter may be configured as a separate script; `lint` does not automatically include formatting checks.

Some scripts allow auto-fixing safe issues via `--fix`, though flag forwarding depends on the wrapper. Check the script and CLI usage before running auto-fix, and review the diff afterward. Automated formatting never replaces reviewing logic changes.

## 6. Running Existing Tests

### 6.1. Distinguishing Test Levels

In a Backstage portal, tests can live at multiple levels:

| Test Level | Backstage Example | Required Dependencies |
| --- | --- | --- |
| **Unit test** | Normalizing entity references, classifying build status, handling owner fallback | Pure TypeScript logic, mock data |
| **Component test** | Catalog card displays owner, Scaffolder page shows validation errors | React Testing Library or equivalent, API mocks |
| **Backend integration test** | Plugin endpoint responds properly, auth/permissions enforced | Test backend, service mocks, or test fixtures |
| **End-to-end test** | User logs in, opens Catalog, creates service, views TechDocs | Frontend, backend, and test environment integration |

Not every new repository has all test levels. The goal at initialization is to **verify and understand existing tests**, not necessarily to build a full E2E suite yet.

### 6.2. Running Declared Tests

If root `package.json` defines a `test` script, start with:

```bash
yarn test
```

Some setups enter watch mode interactively. To run a single pass in CI or verification, check whether the script accepts non-watch flags—for example with a Jest-based runner:

```bash
# Example when the test script forwards the corresponding Jest flag
yarn test --watch=false
```

To narrow scope to a specific plugin with tests:

```bash
# Replace workspace name with its actual `name` value
yarn workspace @internal/plugin-portal test --watch=false
```

If the wrapper script does not accept `--watch=false`, use the official non-watch option of the runner configured by the repository. Never assume tests passed simply because the command exited cleanly without finding any test files. Check the total discovered test suites/tests and verify whether the runner uses `passWithNoTests`.

### 6.3. Reading Test Output

Illustrative output example:

```text
PASS src/utils/ownerLabel.test.ts
  ownerLabel
    ✓ returns owner when data is present
    ✓ uses fallback value when owner is missing

Test Suites: 1 passed, 1 total
Tests:       2 passed, 2 total
```

Here, one suite with two tests passed. However, this only proves the **two described cases** pass; it does not prove the entire application is bug-free. A passing suite unrelated to backend endpoints does not guarantee backend APIs are secure or functional.

When a test FAILS, read in order: **suite/test name → expected (`expected`) → actual (`received`) → stack trace → setup/mocks**. In particular, distinguish failing assertions from tests unable to start due to missing environment config, database setup, or mocks.

## 7. Hands-On Example with a TypeScript Function in a Plugin

Suppose an internal frontend plugin displays an owner label for a service. This is a pure function easy to verify with type checking, lint, and unit tests. Paths below are **illustrative** in a workspace configured with TypeScript/Jest:

```ts
// plugins/portal/src/utils/ownerLabel.ts
export type OwnerInfo = {
  displayName?: string;
};

export function ownerLabel(owner: OwnerInfo | undefined): string {
  const name = owner?.displayName?.trim();
  return name ? name : 'Owner unspecified';
}
```

Write tests covering both normal inputs and missing data:

```ts
// plugins/portal/src/utils/ownerLabel.test.ts
import { ownerLabel } from './ownerLabel';

describe('ownerLabel', () => {
  it('displays valid owner name', () => {
    expect(ownerLabel({ displayName: 'Platform Team' })).toBe('Platform Team');
  });

  it('trims extra whitespace', () => {
    expect(ownerLabel({ displayName: '  Platform Team  ' }))
      .toBe('Platform Team');
  });

  it('returns fallback if owner is undefined', () => {
    expect(ownerLabel(undefined)).toBe('Owner unspecified');
  });

  it('returns fallback if name contains only whitespace', () => {
    expect(ownerLabel({ displayName: '   ' }))
      .toBe('Owner unspecified');
  });
});
```

This example uses Jest globals `describe`, `it`, and `expect`. They only work if the workspace configures Jest with matching type definitions; with other runners, use their corresponding APIs and config. `OwnerInfo` is an illustrative contract, not the Catalog entity schema.

A sound check order is **type check → lint → targeted tests → repository-wide test suite**. If a test fails for an empty owner, fix the fallback logic and re-run that exact test; once green, broaden scope to verify whether other packages are affected.

## 8. Recommended Verification Flow After Initialization

```mermaid
flowchart TD
    A[Check Node/Yarn and scripts] --> B[Verify dependencies and baseline]
    B --> C[TypeScript type checking]
    C --> D{PASS?}
    D -- No --> E[Fix type or dependency errors]
    E --> C
    D -- Yes --> F[Lint]
    F --> G{PASS?}
    G -- No --> H[Fix lint violations]
    H --> F
    G -- Yes --> I[Run existing tests]
    I --> J{PASS?}
    J -- No --> K[Analyze assertions, mocks, and environment]
    K --> I
    J -- Yes --> L[Inspect test count and scope]
    L --> M[Record results for CI reproducibility]
```

An example sequence—**running only lines whose scripts exist**—is:

```bash
node --version
yarn --version
yarn run
git status --short
yarn tsc
yarn lint
yarn test --watch=false
```

These commands illustrate common shell syntax; do not copy them blindly into a repository without checking its declared scripts and runner versions. When running in a pipeline, align conditions and commands with local usage so results remain reproducible.

### Verification Scope When Editing Shared Packages

Suppose `portal-common` exports a `ServiceHealth` type used by both `portal` and `portal-backend`. After editing `ServiceHealth`, a standalone test in `portal-common` may pass while the frontend or backend fails to compile. In that case, check **every package consuming the contract** and finally run repository-level checks.

Conversely, when editing only copy in a frontend component, running targeted tests first gives quick feedback without running heavy E2E suites on every iteration. Final scope still follows CI policy and change risk.

## 9. Classifying and Resolving Common Errors

| Symptom | How to Interpret | Appropriate Action |
| --- | --- | --- |
| `yarn: command not found` | Yarn not ready in shell | Check Node/Corepack and project-required package manager |
| `Command ... not found` | Script or executable not declared/installed | Inspect `package.json` and current workspace; do not guess script names |
| TypeScript cannot find internal package | Wrong `name`, missing dependency, or entrypoint export | Inspect workspace config and both `package.json` files |
| Type check fails in shared types | Contract changed and consumers weren't updated | Update types and all callers in the same change |
| Lint reports unused import | Leftover import after refactoring | Remove import or fix intended usage |
| Snapshot test fails after UI change | Rendered UI differs from saved snapshot | Confirm change is intended before updating snapshot |
| Backend test fails on port/database | Test environment or setup unmet | Check test fixtures, mocks, connection strings, ports, and required resources |
| Test succeeds yet reports `0 tests` | No test files matched or runner allows empty runs | Inspect test discovery patterns and scope; do not count as test evidence |
| Local PASS but CI FAIL | Differing Node/Yarn, lockfile, config, secrets, OS, or flags | Compare tool versions, scripts, safe env vars, and first failing log line |
| Flaky tests | Dependent on timing, network, execution order, or shared state | Mock time/I/O, isolate test data, and verify test independence |

### Concrete Error Analysis Example

Suppose `yarn tsc` reports that a component requires prop `entityRef: string` while the caller holds `entityRef: string | undefined`. Two distinct fixes carry different semantics:

- If the entity is not ready yet, render a loading or error state in the caller and render the component only when `entityRef` exists.
- If the component is designed to accept an undefined entity, update the prop contract and handle the fallback inside the component.

Forcing `entityRef!` to silence the warning does not resolve missing runtime data. Choose the fix based on desired UX, then add a test for the missing-entity branch if it is an important case.

## 10. Checks in CI and Relationship to Backstage Operations

In CI, checks normally execute as dedicated jobs or command chains with defined **exit codes**. By convention, exit code `0` indicates success; non-zero indicates failure. However, a runner succeeding only validates the tests that actually ran under how it was configured.

When putting checks into pipelines:

1. Pin Node/Yarn versions compatible with Backstage and use the committed lockfile for reproducible dependencies.
2. Specify clearly which scripts and workspaces execute; targeted checks can run on pull requests with full checks before merge or release.
3. Archive execution logs, especially the first error; where supported, save test reports/coverage as artifacts for analysis.
4. Never let tests use production tokens or mutate real resources when mocks/fixtures work; integrations with Git, CI/CD, and cloud must use least-privilege credentials in test environments.
5. Review tests covering authentication, authorization/permission policies, and sensitive data for backend plugins that create or deploy resources.

**Coverage does not equal quality:** high coverage can still miss edge cases like disconnected services, entities missing owners, `403` API responses, unpublished TechDocs, or mid-run Scaffolder action failures. As you expand the self-service portal, add tests targeting business behavior and real-world integration boundaries.

## 11. Self-Check Practical Exercise

Perform on an initialized Backstage repository with dependencies installed, without adding new plugins:

1. **Identify scripts:** inspect root `package.json`, existing workspaces, and confirm which type check, lint, and test commands are actually supported.
2. **Record baseline:** run all three check groups sequentially. Record Node/Yarn versions, script names, number of tests discovered, and PASS/FAIL results. If a script does not exist, mark it **unconfigured**.
3. **Inspect an existing test:** identify the tested function/component/router, inputs, expected results, and mocks. Explain why the test adds value.
4. **Practice error analysis on a test branch:** in a pure function or non-sensitive component, intentionally introduce a small type/lint error to observe location and error code, then restore the change cleanly. Do not deliberately break a running real backend.
5. **Re-run checks:** verify the previously failing command now PASSES; re-run related check suites and check Git status to confirm no unintended changes remain.
6. **Summarize conclusions:** summarize what was genuinely type checked, linted, and tested; note one testing gap to address during plugin development.

Sample recording table—fill with data **measured from your repository**, never copy hypothetical outputs:

| Item | Actual Command/Script | Scope | Result | Notes |
| --- | --- | --- | --- | --- |
| TypeScript | ... | ... | PASS / FAIL / N/A | First type error or TS version |
| Lint | ... | ... | PASS / FAIL / N/A | Number of errors/warnings if any |
| Tests | ... | ... | PASS / FAIL / N/A | Discovered suites/tests count |

## 12. Completion Criteria

Learners complete the **Getting Started — Running Built-In TypeScript, Lint, and Test Checks** topic when they can:

- Explain the differences among **type checking**, **linting**, and **testing**, and why all three matter for a developer portal.
- Identify the **actual scripts and scope** of each command in a Backstage monorepo without confusing package names with directories.
- Run checks or state accurately why they cannot run yet, read the first error, and distinguish environment, contract, and behavioral issues.
- Prove tests were genuinely discovered; understand that one passing test does not prove all Catalog, Scaffolder, or TechDocs integrations were verified.
- Re-verify after fixes and record minimal facts so teammates or CI can reproduce the result.

Within **DEVOPS_BACKSTAGE**, this is the technical baseline needed before writing new plugins, adding DevOps integrations, or configuring self-service workflows that act on real systems. TypeScript enforces code contracts, lint preserves conventions, and tests protect user behavior and integration boundaries as the portal scales.
