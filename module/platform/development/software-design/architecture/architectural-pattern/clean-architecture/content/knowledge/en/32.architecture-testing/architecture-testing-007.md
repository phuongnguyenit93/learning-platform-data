# Integrating Architecture Fitness Functions into CI Pipelines with Clear Violation Messages

## 1. Why Are Automated Architecture Checks Needed?

Clean Architecture establishes rules such as Domain not depending on frameworks, Application not depending on adapters, and dependencies pointing inward. As a project grows, a convenient import or a module calling the database directly can weaken these rules while business unit tests still stay green.

An **architecture fitness function** is an automated, repeatable check that measures an architectural property and reports when that property is violated. For example:

- Domain does not import HTTP controllers, ORMs, or UI libraries.
- Application does not depend on adapter implementations.
- Modules do not form dependency cycles.
- Adapters only call other modules through allowed contracts.

Integrating fitness functions into CI turns architectural rules into a quality gate with immediate feedback inside pull requests. Code authors know which file violates a rule, which dependency caused the error, and which direction to fix it.

### Learning Outcomes

After this lesson, learners can:

1. Translate the Dependency Rule into automated checks that run locally and in CI.
2. Choose fitness functions with clear scope and measurable signals.
3. Design violation messages containing the rule, source file, target dependency, and remediation guidance.
4. Set up CI gates so critical violations fail the build.
5. Handle existing architectural debt without expanding exceptions indefinitely.
6. Test the fitness function itself to verify it genuinely catches invalid dependencies.

## 2. What Properties Does a Good Fitness Function Need?

An architectural rule is only useful when the team can understand and act on its results:

| Property | Question to answer |
| --- | --- |
| Measurable | What exact property is being checked? |
| Automated | Can it run repeatedly without manual code reading? |
| Reproducible | Do the same commit and configuration yield the same result? |
| Clear thresholds | Which violations fail CI, and which only warn? |
| Owned | Who is responsible for fixing the rule or handling exceptions? |
| Actionable messages | Does the fixer know the file, dependency, reason, and remediation? |

A fitness function is not just another name for every test. Unit tests verify the behavior of a unit; architecture fitness functions verify structural properties or quality constraints at the module/system level.

## 3. Selecting Properties to Protect

For a Clean Architecture application, you can start with these rules:

| Property | Desired condition | Suggested severity |
| --- | --- | --- |
| Dependency direction | Domain does not depend on Application or adapters | Error |
| Application boundary | Application does not import concrete adapters/frameworks | Error |
| Acyclic dependencies | Modules do not create dependency cycles | Error |
| Module ownership | Modules only use public APIs of other modules | Error or warning during migration |
| Layering exception | Legacy exceptions are scoped and time-bounded | Warning with an owner |

Do not start with dozens of vague rules. Pick a few rules protecting the biggest risks, run them against the codebase, and confirm they reflect the architecture the team actually intends to uphold.

### 3.1. Desired Dependency Diagram

~~~mermaid
flowchart TB
  AD["Adapters / Frameworks"]
  AP["Application"]
  D["Domain"]
  AD --> AP
  AP --> D
  AD --> D
~~~

Arrows indicate source code dependency direction. Domain knows nothing about Application or adapters. Application can use Domain and abstractions owned by Application. Adapters implement those abstractions and are allowed to depend on inner layers.

## 4. Example: Checking the Dependency Rule with dependency-cruiser

For TypeScript/JavaScript projects, dependency-cruiser can analyze imports/requires and detect rule-breaking dependencies. Install the tool as a development dependency and commit the lockfile so local and CI environments use the same version:

~~~bash
npm install --save-dev dependency-cruiser
~~~

Create configuration file `.dependency-cruiser.cjs` at the project root:

~~~js
module.exports = {
  forbidden: [
    {
      name: "domain-no-outward-dependencies",
      comment:
        "Domain may only depend on Domain and foundational libraries; move abstractions inward or mapping outward to adapters.",
      severity: "error",
      from: {
        path: "^src/domain(?:/|$)",
      },
      to: {
        path: "^src/(?:application|adapters|infrastructure|presentation)(?:/|$)",
      },
    },
    {
      name: "application-no-adapter-dependencies",
      comment:
        "Application owns ports; HTTP, database, and framework implementations must live in adapters.",
      severity: "error",
      from: {
        path: "^src/application(?:/|$)",
      },
      to: {
        path: "^src/(?:adapters|infrastructure|presentation)(?:/|$)",
      },
    },
    {
      name: "no-circular-dependencies",
      comment:
        "Eliminate dependency cycles by extracting contracts or moving responsibility to the module owning the abstraction.",
      severity: "error",
      from: {},
      to: {
        circular: true,
      },
    },
  ],
  options: {
    doNotFollow: {
      path: "node_modules",
    },
    tsPreCompilationDeps: true,
  },
};
~~~

Paths in rules must match the repository's actual structure. If the project uses aliases in `tsconfig`, configure the corresponding resolver so the tool can analyze dependencies after resolution; otherwise, some alias imports may be reported as unresolved or fail to be checked as expected.

### 4.1. Adding the Check Command to Package Scripts

~~~json
{
  "scripts": {
    "architecture:check": "depcruise --config .dependency-cruiser.cjs --output-type err-long src"
  }
}
~~~

Run locally before opening a pull request:

~~~bash
npm run architecture:check
~~~

`err-long` produces a text report showing the violated rule and dependency; `error` severity makes the command exit with a non-zero status on violations. You can change the output format if the team wants to store machine-readable reports, but information shown to the fixer must remain clear.

## 5. Violation Messages Must Help Authors Fix the Issue

A useful report needs to answer four questions:

1. **Which rule was violated?** Use a stable name like `domain-no-outward-dependencies`.
2. **Which file created the dependency?** For example, `src/domain/enrollment.ts`.
3. **Where does the dependency point?** For example, `src/adapters/http/enrollment-controller.ts`.
4. **How to fix it?** Move HTTP mapping to an adapter; if Domain needs abstract behavior, place the contract inside the inner ring.

Example desired message:

~~~text
ERROR domain-no-outward-dependencies
  from: src/domain/enrollment.ts
  to:   src/adapters/http/enrollment-controller.ts
  why:  Domain must not depend on an outer adapter.
  fix:  Move HTTP mapping to the controller/presenter adapter.
~~~

This is an illustrative format for interpreting results. Exact output depends on the output format and tool version. Rule names and comments in configuration should be specific enough for readers to understand the cause without asking the rule author.

### 5.1. Write Rules Around Responsibilities, Not Arbitrary Filenames

Good rules describe an architectural boundary. For example, `application-no-adapter-dependencies` remains meaningful longer than a rule banning a specific file named `PrismaRepository`. When switching ORMs or frameworks, the principle still holds.

Avoid overly broad rules like "never import any external package" if Domain is allowed to use pure value libraries, or overly narrow rules that block one path while missing other aliases.

## 6. Proving the Fitness Function Catches Violations

A rule that always reports PASS is not necessarily a good rule; it might not be scanning the right source root or the resolver might not recognize imports. Test both valid cases and intentional violations.

Suppose a Domain file temporarily has a wrong import:

~~~ts
// src/domain/enrollment.ts — intentional violation example
import { HttpResponse } from "../adapters/http/http-response";

export class Enrollment {
  // ...
}
~~~

Run:

~~~bash
npm run architecture:check
~~~

Expected result: the command fails and reports rule `domain-no-outward-dependencies`, file `src/domain/enrollment.ts`, and the HTTP dependency. After removing the import and keeping Domain independent of response types, re-running must PASS.

You can turn this check into a dedicated configuration test in CI or a rule verification script:

| Fixture | Expected result |
| --- | --- |
| Domain imports Domain | PASS |
| Application imports Domain | PASS |
| Adapter imports Application port | PASS |
| Domain imports HTTP adapter | FAIL |
| Application imports database adapter | FAIL |
| Two modules form a dependency cycle | FAIL |

If there are no automated fixtures, at least verify rules with an intentionally wrong dependency on a test branch and remove it before merging. Never rely solely on the command exiting without error.

## 7. Integrating Fitness Functions into CI

Fitness functions must run on pull requests so violations are caught before merging. A minimal GitHub Actions job:

~~~yaml
name: Architecture checks

on:
  pull_request:
  push:
    branches: [main]

jobs:
  architecture:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm
      - run: npm ci
      - name: Check architecture boundaries
        run: npm run architecture:check
~~~

The job uses the lockfile to install the exact tool version. When rule severity is `error`, a violating dependency fails the step and the pull request cannot satisfy the required check until fixed or an exception is reviewed.

Mark the job as a required status check in branch protection if the team wants to guarantee no merges occur when fitness functions fail. Running the command only on developer machines without a CI gate will not prevent new violations from entering the main branch.

### 7.1. Position in the Pipeline

A typical pipeline can run:

1. Install dependencies from lockfile.
2. Format/lint and typecheck.
3. Architecture fitness functions.
4. Unit and integration tests.
5. Build/package.
6. E2E or security checks as needed.

Architecture checks can run early because they are usually fast and provide immediate feedback on bad imports. If needed, run them in parallel with lint/typecheck; what matters is that the result remains a required check.

## 8. Handling Architectural Debt and Exceptions

Existing codebases may already contain violations before fitness functions are added. Enabling all rules at `error` level immediately can turn CI red on every pull request, even changes that add no new debt. Yet ignoring all violations renders the rules useless.

A practical roadmap:

1. Run an initial report and group violations by rule/module.
2. Pick a few critical boundaries to block new violations first.
3. Record specific exceptions with a reason, owner, and expiration date.
4. Do not use broad wildcards to skip entire folders or entire categories of dependencies.
5. Gradually pay down old debt; promote warnings to errors once a module is clean.
6. Periodically review exceptions and remove them as soon as they are no longer needed.

If the tool supports a baseline, use a reviewed baseline updated intentionally. A baseline must not become an indefinite exemption list; track the old violation count and prevent new violations from increasing it.

### 8.1. When Should Warnings Be Used?

- **Error:** new core rules that can be fixed immediately and have no valid exceptions.
- **Warning:** architectural debt under active migration or new rules being calibrated.
- **Metric:** trends such as cross-module dependency counts or complexity; used to track changes, not necessarily to block every pull request.

Do not lower severity just to make CI green. When an exception exists, document its scope and remediation plan.

## 9. Extending Fitness Functions as Needed

Once dependency direction is protected, additional measurements can be added:

| Property | Fitness function that can be used |
| --- | --- |
| Module boundary | Block imports of another module's private paths |
| Dependency cycle | Detect cycles between packages/modules |
| API compatibility | Compare OpenAPI schemas or event contracts |
| Migration safety | Verify migrations are ordered and runnable on a test database |
| Runtime performance | Measure critical-path latency in a controlled environment |
| Security boundary | Check vulnerable dependencies or rules forbidding secrets |

Only add rules when there is a specific risk and an owner for the results. Do not bundle linting, security scanning, performance benchmarks, and dependency rules into a single generic message that leaves fixers unsure where to act.

## 10. Monitoring the Quality of the Fitness Functions Themselves

Fitness functions also require maintenance:

- Do rules still reflect the current architecture?
- Are import aliases or generated code causing rules to miss cases?
- Are false positives causing developers to suppress rules frequently?
- Is execution time fast enough to keep on pull requests?
- Do reports include the rule name, source, target, and remediation guidance?
- Are there fixtures proving rules catch violations?
- Do exceptions have an owner, reason, and review date?

If a rule reports falsely or fails to catch real errors, fix the rule/resolver and fixtures. Do not just tweak source code to make the report disappear.

## 11. Common Mistakes

- **Running architecture checks only on personal machines:** CI does not protect the main branch.
- **Rules without explanatory messages:** developers have to guess why an import is forbidden.
- **Overly broad rules:** block valid dependencies and create many false positives.
- **Overly narrow rules:** block only one folder/file while letting other dependency paths slip through.
- **Not testing rules with invalid fixtures:** commands PASS even when configuration fails to scan properly.
- **Disabling rules when CI turns red:** architectural debt grows without explicit decisions.
- **Baselines without owners/expiry:** exceptions become the default architecture.
- **Using E2E tests to check dependency direction:** slow feedback and the wrong kind of evidence.
- **Looking only at violation counts:** fails to distinguish core violations from trend metrics.

## 12. Implementation Checklist

- [ ] Each fitness function describes a measurable architectural property.
- [ ] Rules have stable names, severities, and understandable rationales.
- [ ] The Dependency Rule is translated into rules matching actual layers/modules.
- [ ] Resolvers accurately resolve aliases and source roots.
- [ ] There are PASS fixtures for valid dependencies and FAIL fixtures for invalid dependencies.
- [ ] Local commands and CI use the same config/tool versions.
- [ ] CI runs on pull requests and serves as a required check where appropriate.
- [ ] Reports clearly identify the rule, source file, target dependency, and how to fix it.
- [ ] Legacy violations have an owner, reason, and deadline.
- [ ] Rules are not suppressed with broad or indefinite exceptions.
- [ ] Someone is accountable for maintaining the fitness functions.

## 13. Practice Exercise

A Clean Architecture project has `domain`, `application`, `adapters`, and `infrastructure` directories. Recently, Domain started importing an HTTP response type; Application calls an ORM client directly; two application modules depend on each other circularly. CI currently runs only lint and unit tests.

**Tasks:**

1. Write three fitness functions to block the invalid dependencies described above.
2. Assign rule names, severities, and comments explaining how to fix them.
3. Run the rules against a valid fixture and intentionally violating fixtures.
4. Create a package script so developers run the exact same command locally.
5. Add a CI job that runs on pull requests and acts as a required check.
6. Propose a way to handle legacy violations without exempting an entire module.
7. Define a message format so developers can find the source file, target dependency, and remediation path.
8. Choose one additional valuable fitness function for the module, such as contract compatibility or module boundaries.

**Self-assessment hint:** if Domain imports an adapter, CI must fail naming the specific rule and both paths. If dependencies are valid, CI must pass. A fixer should understand how to resolve the issue solely from the report without asking the rule author.

## 14. Summary

Architecture fitness functions turn principles such as the Dependency Rule, module boundaries, and dependency cycles into repeatable automated checks. Choose properties with clear risks, assign clear rule names and actionable messages, and run the same configuration locally and in CI.

CI truly protects architecture only when critical violations fail required checks, while legacy exceptions have scope, owners, and deadlines. Test both valid cases and intentional violations to prove fitness functions work. That gives the team early feedback and keeps Clean Architecture structure stable as the system evolves.
