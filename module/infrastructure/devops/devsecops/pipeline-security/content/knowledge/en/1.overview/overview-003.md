# Distinguishing Pipeline Security from Application Security Scanning

In DevSecOps, **CI/CD pipeline security** and **application security scanning** frequently appear in the same workflow, yet they protect different targets. Pipeline security protects the path that moves changes from the source repository through testing, building, and releasing to runtime environments. Application security scanning searches for weaknesses inside the software being developed, the components that software uses, and the behavior of the application while running.

In this Overview section of the `DEVSECOPS_PIPELINE_SECURITY` module, the learning scope is: **securing the entire CI/CD pipeline from source code and workflow definitions to runners, dependencies, secrets, and release artifacts**. The focus is on trust boundaries, least privilege, verifying build provenance, security gates, and auditing deployment steps. Therefore, when classifying a security measure, ask whether it protects the chain that builds and releases software or looks for vulnerabilities inside the software itself.

## 1. What Does CI/CD Pipeline Security Protect?

A CI/CD pipeline is an automated sequence of operations. A change can pass through the source repository, workflow definition files, CI orchestrator, runners, build tools, dependencies, artifact storage, and deployment systems. Each component can read data, execute code, or pass permissions to the next component. If a single link is compromised, an attacker can alter build results, steal credentials, or push untrusted artifacts into production.

Pipeline security focuses on protecting the **integrity, authenticity, and authorization of this chain**. It answers questions such as:

- Who is allowed to modify workflows and release conditions?
- In what environment is code from pull requests or untrusted sources executed?
- Which networks, data stores, and credentials can runners access?
- Which jobs receive tokens and secrets, for how long, and with what permissions?
- Is the release artifact bound to the exact approved commit, workflow, and build environment?
- Who approved, deployed which version, into which environment, and at what time?

The main trust boundaries can be viewed by stage:

| Stage | Risks to the Pipeline | Typical Protective Measures |
|---|---|---|
| Source code and trigger events | Malicious commits or pull requests; unauthorized users editing code or release configs | Branch protection, required reviews, CODEOWNERS for workflows, verifying event identity and origin |
| Workflow definitions | Added or skipped jobs; altered execution commands; workflows invoking untrusted actions | Review workflow changes, configuration policy checks, use controlled reusable workflows, pin actions to immutable commits |
| Runners and execution environments | Untrusted code hijacking runners, reading workspaces, or reusing leftover credentials | Ephemeral runners, per-job isolation, network restrictions, post-run environment cleanup, avoiding unnecessary admin privileges |
| Dependencies and build tools | Spoofed, hijacked, or unexpectedly altered packages or actions | Lockfiles, controlled versions, source and signature checks, pinning tools/actions to immutable versions |
| Secrets and identities | Exposure of broad write tokens; secrets granted to jobs that do not need them | Per-job least privilege, per-environment secrets, short-lived credentials via OIDC, rotation and revocation |
| Artifacts and build provenance | Replaced artifacts, rebuilds with different inputs, or untraceable origins | Immutable digests, signatures and attestations, recording commit/workflow/builder metadata, verification before release |
| Deployment and operations | Unapproved deployments, wrong target environment, or missing audit trail | Environment protection, deployment approvals, dedicated deploy permissions, logging and rollback traceability |

These measures protect the **process of creating and delivering software**. They do not by themselves prove that the source code is free of logic bugs or security vulnerabilities.

## 2. What Does Application Security Scanning Check?

Application Security Scanning (commonly called AppSec scanning) analyzes source code, dependencies, configurations, or running applications to find exploitable weaknesses. Its primary target is **the application itself and the components that constitute the application**.

Common techniques include:

- **SAST (Static Application Security Testing):** analyzes source code or compiled code without executing the application. Tools can find data flows leading to SQL injection, unsafe input handling, access control flaws, or dangerous API usage.
- **SCA (Software Composition Analysis):** inventories dependencies and matches versions against vulnerability databases, license policies, or supply-chain advisories. Results typically identify packages, versions, and impact levels.
- **DAST (Dynamic Application Security Testing):** sends requests to a running application in a test environment to detect externally observable issues, such as weak authentication configurations or endpoints with unsafe input handling.
- **Container and deployment configuration scanning:** inspects images, base operating systems, packages, container settings, or infrastructure configurations to identify outdated components and insecure defaults.
- **Repository secret scanning:** detects API keys, passwords, or tokens potentially committed to a repository. This is a leak-detection activity; it does not replace scoping, issuing, and revoking pipeline credentials.

Scan outputs are typically lists of findings with location, vulnerability type, severity, evidence, and remediation guidance. Development and AppSec teams use those results to fix code, upgrade dependencies, adjust configurations, or verify false positives.

Application scanning has limitations. SAST can miss bugs that only surface at runtime; DAST only observes flows and states reached by test suites; SCA does not automatically determine every way a dependency can be exploited in a specific application. Therefore, findings must be evaluated in context, considering exposure, exploitability, and business impact.

## 3. Direct Comparison of the Two Scopes

| Criterion | CI/CD Pipeline Security | Application Security Scanning |
|---|---|---|
| Protected target | Repositories, workflows, runners, credentials, build tools, artifacts, and deployment processes | Application code, dependencies, images, app configurations, and runtime behavior |
| Core question | Can the build or release process be tampered with without authorization? | Does the software contain exploitable weaknesses? |
| Typical threats | Modified workflows, hijacked runners, stolen tokens, substituted build dependencies, swapped artifacts | Injection, auth/authorization flaws, vulnerable dependencies with CVEs, weak app configurations |
| Typical controls | Least privilege, isolated runners, reviewed workflows, short-lived credentials, provenance, signatures, deploy approvals | SAST, SCA, DAST, container scanning, configuration checks, security testing |
| Output evidence | Workflow history, job permissions, runner logs, artifact digests, signatures/attestations, approvals, and deploy logs | Finding reports, affected code or package locations, test requests/responses, risk ratings |
| Primary owners | Platform/DevOps/DevSecOps and CI/CD system administrators | Developers, AppSec, and application-owning teams |

A quick way to distinguish them is to look at **what can be attacked**. If the issue allows an attacker to control a job, steal a token, alter the process, or swap an artifact along the release path, it is a pipeline security issue. If the issue lies in application logic, data processing, runtime dependencies, or running endpoints, it is an AppSec issue. An incident can span both scopes if it crosses multiple boundaries.

## 4. Why Must Both Activities Be Deployed Together?

Application security scanning is often executed right inside the pipeline, but running in the same place does not make the two concepts identical. The pipeline is the **execution and policy-enforcement platform**; the scanning tool is **a check performed on the product**.

The two dimensions of protection complement each other:

1. A secure pipeline ensures scanning tools execute from a trusted workflow, on deterministic inputs, with appropriate permissions; results cannot easily be altered or bypassed.
2. Application scanning helps detect vulnerabilities in code and dependencies before artifacts advance to subsequent environments.
3. Provenance and digests bind check results to the exact released artifact. If rebuilt after scanning without verifying equivalence, prior scan results may no longer apply to the new artifact.
4. Deployment auditing helps determine which artifact was delivered to which environment, who or which policy authorized deployment, and whether it traces back to the commit and check evidence.

For example, an application with a SQL injection flaw can still be built by a well-secured pipeline. In that case, pipeline security is working, while AppSec must detect and require fixing the vulnerability. Conversely, SAST and SCA may report no critical findings, yet if a runner is compromised or a deploy token is overly broad, an attacker can still swap the artifact or deploy different code. A clean scan report does not prove the pipeline is trustworthy; a well-secured pipeline does not prove the application is secure.

### Clarifying Commonly Confused Cases

- **SCA for application dependencies** finds vulnerabilities in libraries packaged or used by the application at runtime. **Pipeline dependency protection** also covers actions, plugins, compilers, build images, and tools with execution rights in the job. The same package can belong to both scopes depending on where it is used and what permissions it holds.
- **Secret scanning** finds exposed credential strings in code or repository history. **Pipeline secret security** governs real credentials injected into jobs, their permission scopes, lifetimes, storage locations, usage, and revocation.
- **Container image scanning** can detect vulnerable OS packages inside an application image. **Pipeline security** checks who built the image, from which inputs, on which runner, whether the digest changed, and whether the image was verified before deployment.
- **IaC configuration checking** finds misconfigured infrastructure in Terraform, Kubernetes, or deployment manifests. Pipeline security adds protection for the workflow running IaC tools, cloud access credentials, and the change-application step.

## 5. Organizing Security Gates at the Right Layer

A security gate is a policy condition determining whether a change or artifact may proceed. A sound process should have gates for both scopes:

**Pipeline security gates** should verify that workflow changes received proper authorized review, actions and tools are pinned to immutable versions, runners are isolated, jobs are not receiving excessive permissions or secrets, and artifacts carry valid provenance/digests. Deployment gates must confirm the proper release branch or source, target environment, sufficient approvals, and exact verified artifact.

**Application scanning gates** can require zero critical vulnerabilities above policy thresholds, appropriate dependency patches, execution of required security tests, and accountable owners for finding exceptions. Thresholds must be grounded in risk, exploitability, and service context, rather than raw alert counts alone.

For both gate types, the gate enforcement mechanism itself must be protected. Workflows must not allow a pull request to arbitrarily remove check steps and still merge. Protect workflow files with mandatory reviews or CODEOWNERS, require status checks from trusted sources in branch protection/rulesets, and control policy bypass permissions. Exceptions must have a justification, owner, scope, and expiration time; expired exceptions must be re-evaluated.

## 6. Example: Pipeline with Application Scanning and Separated Release Permissions

The example below illustrates a GitHub Actions-style workflow. `<40_HEX_COMMIT_SHA>` values are placeholders: in an actual workflow, replace them with the full commit SHA of a reviewed action. Script names are illustrative of the project's process.

```yaml
name: ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Application security checks
        run: ./ci/run-appsec-scans.sh

      - name: Tests and build
        run: ./ci/test-and-build.sh

      - name: Save build output
        uses: actions/upload-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

  release:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: verify
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/download-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

      - name: Verify provenance and digest
        run: ./ci/verify-provenance.sh dist/

      - name: Deploy exact artifact
        run: ./ci/deploy-by-digest.sh dist/
```

Security highlights of this example:

- Both pull requests and pushes to `main` run verification, yet the `verify` job has only read access to the repository. Do not pass production credentials into jobs executing code from pull requests.
- `persist-credentials: false` prevents keeping checkout-configured credentials in the Git config after fetching code.
- Actions are pinned to immutable commit SHAs so a tag cannot be redirected to different code without changing the workflow.
- The `release` job runs only after `verify` succeeds and only on pushes to `main`. The `production` environment must be configured with appropriate protection rules and approvals.
- `id-token: write` is granted solely to the release job so it can obtain a short-lived OIDC identity when supported by the target system. This permission should not be granted broadly to every job.
- The verification step must validate the provenance and digest of the exact artifact to be deployed. Do not rebuild a separate copy after scanning and assume old results still hold.
- For the verification step to have data, a trusted builder must generate an attestation bound to the artifact digest, commit, and executed workflow. Attestation generation is omitted from the YAML snippet to focus on permission boundaries and pre-deploy verification.

This is an illustrative skeleton, not a copy-paste configuration for every repository. In real environments, configure branch protection/rulesets to enforce mandatory gates, protect workflows from unreviewed edits, use ephemeral runners or equivalently isolated runners, and verify attestations per organizational trust policy. In particular, do not run untrusted pull request code in a context with secrets or write permissions. On GitHub Actions, be cautious with `pull_request_target`: do not check out and execute code from a fork branch in a workflow carrying target repository permissions.

## 7. Pre-Release Authorization Checks

The following questions can be used during pipeline reviews or incident investigations:

- **Source and workflow:** Where did the commit come from? Who reviewed workflow changes? Can mandatory check jobs be altered or skipped by the very pull request under review?
- **Runners:** Does the job run in an environment shared with other jobs? Is the runner destroyed after execution? What data or internal networks can untrusted code reach?
- **Dependencies and tools:** Are dependencies, actions, and images pinned to specific versions? Are sources, signatures, or checksums verified where appropriate?
- **Secrets and permissions:** Does each job hold only the minimum required permissions? Are tokens short-lived? Do pull request check jobs receive secrets or deploy permissions?
- **Scan results:** Which SAST/SCA/DAST scans ran on which commit? Which findings block release? Which exceptions remain valid and who owns them?
- **Artifacts:** Which digest was generated? Is there evidence of source revision, workflow, and builder? Is the verified artifact the exact one being deployed?
- **Deployment:** Who or which policy approved it? Which artifact was deployed to which environment? Do logs contain sufficient information for traceability and rollback?

When an alert appears, explicitly label which layer it belongs to. For example: "Dependency `lib-example` has a CVE in the application" is an AppSec finding; "Build action uses a mutable tag" is a pipeline finding; "Deploy token leaked in runner logs" is an incident involving both pipeline secret management and credential response procedures. Accurate classification routes work to the right owners, identifies what evidence to collect, and avoids mistaking an application scan report for end-to-end supply chain security.

## Conclusion

Application security scanning looks for vulnerabilities inside software; pipeline security protects the trustworthiness of the process that builds, tests, packages, and deploys software. Both activities must be connected through auditable security gates, least privilege, and provenance evidence bound to the exact artifact. Only when both the product and its supply chain are controlled does an organization have a trustworthy basis for pushing a release into production.
