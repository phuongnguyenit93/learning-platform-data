# Scope of Security Analysis and Supplemental Evidence Sources

Security analysis in continuous code quality inspection helps teams identify exploitable weaknesses before changes are released. The scope of this work is broader than spotting a dangerous code pattern in a source file. A risk may start from input data, pass through multiple functions, use external libraries, depend on deployment settings, and become a vulnerability only when the application runs in a specific environment.

Therefore, teams must clearly define which components are checked, which risk types are sought, which tools fit, and what evidence is needed to evaluate results. Static analysis, dependency scanning, secret scanning, configuration checks, dynamic testing, and manual review offer different perspectives. Combining them by risk and timing across commits, pull requests (PRs), CI, and releases yields actionable security feedback.

## 1. What is the scope of security analysis?

Security analysis scope defines four things:

1. **Targets inspected:** source code, library dependencies, configuration files, build scripts, container images, Infrastructure as Code (IaC), APIs, and components running alongside the application.
2. **Risks sought:** vulnerabilities in data handling, authentication and authorization, secrets management, weak configurations, vulnerable dependencies, software supply chain flaws, and related issues.
3. **Methods and timing:** static analysis, dependency checks, dynamic testing, manual reviews, or combinations across developer machines, PRs, CI, and pre-release.
4. **Evidence used for conclusions:** code locations, data flows, library versions, deployment configurations, test results, disclosed vulnerability metadata, and operational context.

Good scope must be wide enough to cover risk paths, yet clear enough for the team to know what a finding means and who owns fixing it. Scanning only modified files may miss a legacy function that the new change invokes. Conversely, scanning every component on every commit can slow feedback and generate irrelevant alerts.

A useful question to ask is: **how does this change alter data, access permissions, dependencies, or system configuration; what could be abused; and what evidence do we have to verify?**

## 2. Identifying the attack surface and trust boundaries

Before selecting tools, teams need to understand where the application receives data, where data travels, which resources are protected, and where trust boundaries lie.

### 2.1. Data sources and sensitive sinks

In application security analysis, several concepts are commonly used:

- **Source:** where data enters the system, such as HTTP requests, URL parameters, form payloads, message queues, uploaded files, environment variables, or external systems.
- **Propagation:** steps where data passes through variables, functions, classes, services, or converters.
- **Sink:** where data can cause security impact, such as SQL queries, OS commands, rendered HTML, file paths, network calls, or resource access operations.
- **Sanitization/validation:** checks or transformations ensuring data is suitable for its usage context.
- **Trust boundary:** points where data or access privileges cross from one trust level to another, e.g., from a browser into an API or from an external service into an internal system.

Static analysis tools can trace certain source-to-sink flows to determine whether untrusted data reaches a sensitive sink without protection. However, results depend on the tool's understanding of the language, framework, configuration, and code organization.

### 2.2. Components to bring into scope

| Component | Typical risks to examine | Useful evidence |
|---|---|---|
| Team-developed application code | Injection, broken access control, unsafe error handling, data leaks | Diffs, call graphs, data flows, tests, and reviews |
| APIs and data contracts | Missing authentication, inconsistent authorization, data exposure, or overly permissive inputs | API schemas, middleware, policies, API tests |
| External libraries and packages | Vulnerable versions, unmaintained dependencies, untrusted package sources | Manifests, lockfiles, dependency graphs, SBOMs, and advisories |
| Secrets and configuration | Committed access keys, overly broad permissions, debug settings, or weak encryption | Secret scans, config files, environment variables, secret manager policies |
| Build scripts and CI/CD pipelines | Untrusted code execution, overly broad tokens, unverified artifacts | Pipeline definitions, runner permissions, build logs, artifact provenance |
| Containers and IaC | Exploitable images, insecure network or permission configs, unexpectedly public resources | Dockerfiles, manifests, Terraform or deployment templates, image scan results |
| Deployment and runtime components | Runtime-only vulnerabilities, live config differing from repo config | Deployment inventory, logs, traces, metrics, DAST, and environment tests |

Not every project uses all of these components. Scope should reflect actual architecture. For example, a service not packaged as a container may not need image scanning, yet still requires checking dependencies, deployment configs, and pipeline permissions.

### 2.3. Change scope vs. system baseline scope

Two layers should be distinguished:

- **Changed scope:** files, functions, dependencies, APIs, or configs directly impacted by a commit/PR. This scope suits fast feedback and assigning fix ownership.
- **System baseline:** all relevant code, dependencies, and components of the product. This is the basis for spotting latent vulnerabilities, transitive dependencies, or call paths starting in legacy code.

A PR editing a single function can alter how a legacy API uses data. Therefore, tools should examine call context and relevant dependencies whenever possible. Teams should also maintain scheduled or main-branch baseline scans to detect newly disclosed library vulnerabilities even when application code does not change.

## 3. Security analysis methods and their limitations

No single tool detects every class of vulnerability. Each method observes the system from a specific angle and has distinct limitations.

| Method | Target and inspection approach | Example finding | Common limitations |
|---|---|---|---|
| SAST (Static Application Security Testing) | Analyzes source or intermediate code without running the application | Request data flowing into an unparameterized SQL query | May lack runtime, framework, or cross-service data-flow context |
| SCA (Software Composition Analysis) | Analyzes direct and transitive packages and versions | Used dependency has a security advisory | Having an advisory does not prove exploitability; must inspect reachability and usage |
| Secret scanning | Looks for tokens, keys, passwords, or secrets likely committed to the repository | Credential-like string detected in a commit | May flag sample data; secrets removed from newer commits can remain in Git history |
| DAST (Dynamic Application Security Testing) | Sends requests to a running application to observe behavior | Endpoint responds abnormally to test payloads | Depends on environment, path coverage, and access rights; cannot prove all branches are safe |
| IAST (Interactive Application Security Testing) | Collects signals inside the application while tests or requests execute | Traces requests flowing through components and sensitive sinks | Observes only executed paths and requires proper instrumentation |
| IaC and configuration scanning | Evaluates infrastructure templates, permissions, networking, and service settings | Storage bucket could become unexpectedly public | Live config may differ from files in the repository |
| Container and artifact scanning | Inspects OS packages, libraries, and settings inside images | Image contains a package with known vulnerabilities | Scanned image may differ from the artifact actually deployed |
| Fuzzing and specialized testing | Generates varied inputs or action sequences to uncover abnormal behavior | Parser crashes or mishandles boundary data | Requires oracles, time, and suitable environments to assess security impact |
| Threat modeling and manual review | Analyzes assets, actors, trust boundaries, business flows, and assumptions | Missing authorization check on a business action | Depends on reviewer expertise and needs updating when architecture changes |

### 3.1. Static analysis (SAST)

SAST is useful when teams want early warnings while coding or opening PRs. Tools apply rules to detect dangerous patterns, trace data flows, and highlight missing validation or proper cryptography.

SAST commonly catches problem classes such as:

- Injection into SQL, OS commands, or templates.
- Cross-site scripting (XSS) from untrusted data entering unsafe HTML contexts.
- Insecure cryptographic algorithms or random number generators.
- Uncontrolled file path handling, deserialization, or redirects.
- Missing error checks or using APIs with security warnings.

Rules must be configured for the project's language, framework, and coding patterns. A rule unaware of internal wrappers or data-access layers may produce false positives or miss data flows. In those cases, teams need to add configuration, data-flow models, or verification tests.

### 3.2. Component analysis (SCA)

Applications typically use many direct and transitive packages. SCA compares dependencies against advisory databases to find known vulnerable versions, policy-relevant licenses, and supply-chain risks.

SCA output should report at least the package, version, dependency path, affected versions, fixed versions if available, and advisory ID. Teams need to verify whether the dependency is actually packaged or executed in the relevant environment. A package present only in a lockfile and not deployed may carry a different priority than a package handling Internet requests.

Dependency scans should re-run periodically because advisories may be published after a PR has merged. This is why security checks cannot be tied solely to code-change events.

### 3.3. Secret scanning

Secret scanning searches for credential indicators in diffs and repository history. When discovering a potentially active secret, follow the credential response process: revoke or rotate it, verify usage scope, inspect access logs, and move secrets into a proper secret management mechanism.

Removing a string in a new commit does not automatically invalidate an old credential. If a secret entered Git history or appeared in logs, assess exposure scope based on wherever the data was copied. Dummy strings or fake test credentials should be clearly marked to avoid alert fatigue, yet exceptions must never mask paths holding real secrets.

### 3.4. Dynamic testing and runtime evidence

DAST tests the application from an outside perspective while running. It is useful for observing endpoint behavior, HTTP headers/configurations, authentication, sessions, and reproducible attack flows.

DAST results depend on discovered endpoints, test accounts, test data, and environment state. A clean scan does not mean every endpoint is safe. Record which requests ran, the environment, timestamp, accounts, and areas that could not be tested.

Runtime logs, traces, and metrics add insight into how the application actually operates. They help determine whether an endpoint is called, which dependencies are loaded, which errors occur, and whether anomalous behavior repeats. However, operational data must obey data-protection policies; do not place tokens, passwords, or sensitive personal data into analysis reports.

## 4. Supplemental evidence sources to combine

An alert becomes trustworthy only with enough context to explain why the issue can occur and its impact. The sources below help verify or supplement code analysis results.

### 4.1. Diffs, history, and code structure

Diffs show concrete changes; commit and pull request history explain rationale, reviewers, and prior decisions. Call graphs and data flows show which functions call which, which layers data traverses, and where sensitive sinks reside.

This evidence helps answer:

- Can untrusted data reach a sink?
- Does the change bypass existing middleware or authorization layers?
- Is a legacy function being invoked from a new endpoint?
- Is the rule firing on executable code or merely on test, example, or generated code?

### 4.2. Manifests, lockfiles, dependency graphs, and SBOMs

Manifests describe declared dependencies; lockfiles record resolved versions; dependency graphs illustrate direct and transitive paths. An SBOM (Software Bill of Materials) inventories software components of an artifact or product at a point in time.

These sources help determine which packages actually exist in a build, which dependency paths bring a package into the product, and which artifacts need evaluation when a new advisory arrives. An SBOM must bind to a specific artifact version; a package list on one branch does not automatically represent every deployed build.

### 4.3. Configuration, IaC, and environment metadata

Repository config files express intended configuration. IaC describes a subset of provisioned infrastructure resources. Deployment environment metadata reveals actual configuration, such as service account permissions, network exposure, secret references, and image versions.

Combining these sources separates code bugs from environment misconfigurations. An endpoint with authentication checks in code but deployed with misordered middleware can still create risk. Conversely, an apparently weak default config in the repository may be overridden by the deployment environment; that must be verified with traceable evidence.

### 4.4. API schemas, tests, and business documentation

API schemas and data contracts clarify expected data types, access controls, and supported states. Tests supply evidence of executed behavior; security tests can verify access permissions, input validation, error handling, and behavior across different users.

Business documentation exposes requirements not inferable from code syntax alone. For example, two users with the same role might still be allowed to view only records belonging to their own organization. Checking only roles without checking resource ownership can pass many static rules while leaving an object-level authorization flaw.

### 4.5. Threat models, advisories, and vulnerability metadata

Threat models capture assets, actors, trust boundaries, data flows, assumptions, and controls. Vendor advisories, vulnerability databases, and security bulletins provide affected packages or versions, exploitation conditions, and remediation guidance.

This information helps evaluate whether a warning applies to actual usage. Record source, identifier, data version, and lookup time since advisories and severity ratings can evolve.

### 4.6. Logs, traces, metrics, and incident reports

Operational data can confirm whether a path is truly used, whether errors occur in live environments, and how broad the impact could be. Past incident reports help teams spot recurring bug patterns or high-risk areas.

Runtime evidence typically has retention and coverage limits. Not seeing a request in logs does not prove it cannot happen. Teams should document the time window, sampled systems, sampling rates, and visibility constraints when using these sources.

### 4.7. Evaluating evidence sources

| Source | What it can verify | What else to check |
|---|---|---|
| Diffs and call graphs | Execution paths and change impact | Whether dynamic dispatch or external services are covered |
| Lockfiles and SBOMs | Components and versions in dependencies or artifacts | Which build the SBOM came from and whether it matches deployed artifacts |
| API schemas and tests | Contracts and tested behavior | Whether object-level and cross-role access tests exist |
| IaC and runtime configs | Intended config and deployment state | Whether data is fresh, matches the right environment, and has full visibility |
| Security advisories | Known affected versions and conditions | Whether the version is actually used and the exploit path is feasible |
| Logs, traces, and metrics | Observed behavior over a time window | Whether sampling, missing data, or retention limits apply |
| Threat models and reviews | Business risks, assumptions, and design | Whether documentation was updated after architectural changes |

## 5. Evaluating alerts using evidence and context

Do not decide remediation purely from a rule name or severity score. An alert should be evaluated across multiple dimensions:

- **Severity:** potential consequence if exploited.
- **Exploitability:** conditions and effort needed to exploit.
- **Reachability:** whether the affected code or dependency lies on an invocable execution path.
- **Exposure:** whether the component is accessible from the Internet, internal networks, authenticated users, or only build environments.
- **Involved assets and data:** value and sensitivity of affected features, systems, or data.
- **Finding confidence:** whether the tool has concrete proof or merely matched a suspicious pattern.
- **Existing controls:** whether authentication, authorization, network policies, sandboxes, or other protections mitigate the risk.

CVSS or tool severity scales aid categorization, but cannot replace contextual assessment. High scores require prompt review; final priority also depends on reachability, impact, and deployment scope.

### 5.1. Distinguishing finding, evidence, and assessment

- **Finding:** output emitted by a rule or tool, e.g., a parameter concatenated directly into a SQL query.
- **Evidence:** data supporting or refuting the finding, e.g., trace from request to query, parameterization site, tests, or middleware configuration.
- **Assessment:** the team's conclusion on validity, risk level, remediation approach, and owner.

Separating these three prevents treating every warning as a confirmed vulnerability. It also helps teams explain why a warning was fixed, conditionally accepted, or closed as a false positive.

### 5.2. Example: prioritizing by reachability

Suppose a scanner flags a dependency with a high-severity advisory. The team needs to verify whether the package sits in the release artifact, whether the version falls in the affected range, whether the vulnerable function is called by the application, and whether the corresponding endpoint is exposed. If the package lies on an Internet-facing request path, priority is typically high. If it exists only in an undeployed test tool, production risk may be lower, though still worth tracking because it can affect build environments.

Similarly, a source-code injection alert must be traced from source to sink. If data is already bound by a parameterized query or handled via a context-safe API, the finding may be a false positive. If data comes straight from a request and is concatenated into the query, prioritize fixing it and adding tests.

## 6. Setting inspection scope across commit, PR, and CI stages

Each stage should run checks matching available speed, scope, and environment.

| Stage | Priority scope | Required evidence |
|---|---|---|
| While coding | Fast SAST rules, secret checks in edited files, security linting | Code location, rule, fix guidance |
| Pre-commit | Secret scanning and fast checks on diffs | Affected file/snippet, suspected secret type, verification steps |
| On PR open or update | SAST on changes and call context; SCA; IaC/config checks; related security tests | Data flow, dependency path, advisory, config, and gate status |
| CI on main branch | Full-repo baseline scan, dependency graph, and artifacts; security integration tests | Report per commit/build, baseline, and new issues |
| Pre-release | Container/artifact scans, DAST in suitable environment, SBOM and config verification | Artifact ID, environment, tested endpoints, and results |
| Post-deployment | Monitoring logs, traces, alerts, new advisories, and incidents | Timestamp, observation scope, runtime evidence, and corrective action |

Running full DAST or fuzzing on every PR is not always necessary. Teams can run a compact, stable suite on PRs and schedule deeper testing in staging environments. However, critical vulnerabilities or potentially active secrets require fast response rather than waiting for the next scheduled scan.

### 6.1. New code checks and baselines

For repositories with many existing warnings, store a baseline to separate legacy issues from new ones. PRs should be strictly evaluated on new risks introduced or exposed by the change. Full-system scans must still continue to catch new advisories, configuration drift, or re-evaluated legacy issues.

A baseline is not a permanent exemption list. When an old dependency gets a new advisory or a previously low-risk data path becomes exploitable, re-assess findings against current evidence.

## 7. Rules, quality profiles, and security quality gates

Rules specify conditions or risk patterns to detect. Quality profiles group rules fitting the language, framework, application type, and risk appetite. Security quality gates define criteria deciding whether a change can proceed or must be addressed first.

A security profile can organize rules by category:

- Injection and untrusted data handling.
- Authentication, authorization, and session management.
- Cryptography and data protection.
- Secrets and configuration.
- Dependencies and software supply chain.
- Containers, IaC, and deployment permissions.
- Logging, error handling, and information disclosure.

A PR gate might require zero new potentially active secrets, zero confirmed new critical vulnerabilities, passing mandatory security checks, and explicit owners for all exceptions. Concrete criteria should reflect system risk, tool capabilities, and operational commitments.

Gates must supply failure reasons, affected locations or components, evidence, confidence levels, and remediation guidance. Simply displaying a failed status without explaining which condition failed slows fixes and encourages teams to ignore results.

### 7.1. Managing exceptions

Some alerts may be confirmed false positives or inapplicable in a given context. Exceptions should state:

- Exempted alert ID or rule.
- Exempted file, package, environment, or scope.
- Technical evidence and rationale.
- Approver or accountable owner.
- Review expiration date and revocation conditions.

Avoid disabling entire rules just to turn the pipeline green. When code, dependencies, or environments change, old exceptions may become invalid. Serious issues require controlled, accountable, time-bound risk acceptance.

## 8. Example: tracing injection risk from request to query

Suppose an order-lookup API accepts a customer ID from a request. If source code concatenates input directly into the query, a scanner may report an injection risk.

~~~javascript
// Unsafe example: input data is concatenated into the query.
async function findOrders(db, request) {
  const customerId = request.query.customerId;
  const sql = "SELECT * FROM orders WHERE customer_id = '" + customerId + "'";
  return db.query(sql);
}
~~~

To assess the warning, the team gathers evidence:

1. Identify the request as the source and check who can call the endpoint.
2. Trace `customerId` through intermediate functions or classes.
3. Identify the query as the sink and check whether data is properly bound.
4. Inspect authentication and authorization middleware. Authenticating a user does not automatically prove they may view every order.
5. Write tests with malformed inputs and per-customer/tenant access control tests.
6. Check logs or traces in a test environment to confirm execution paths, if needed.

A safer implementation uses parameterized queries and verifies data ownership:

~~~javascript
async function findOrders(db, request, currentUser) {
  const customerId = request.query.customerId;

  if (!customerId || customerId !== currentUser.customerId) {
    throw new Error("Forbidden");
  }

  return db.query(
    "SELECT * FROM orders WHERE customer_id = ?",
    [customerId]
  );
}
~~~

Placeholder syntax depends on the database driver; this example illustrates the parameterization principle. In real systems, authorization checks must rely on business policy and trusted data from the authentication context, not client-supplied claims.

After fixing, tests must verify both properties: inputs cannot alter query structure, and users cannot access orders outside permitted scope. SAST verifies part of the data flow; API tests verify behavior; business reviews confirm access policy. These three evidence sources reinforce one another.

## 9. Managing results, confidence, and alert noise

A security finding should carry enough detail for the recipient to understand and act. Depending on the tool, a finding record should include:

| Field | Purpose |
|---|---|
| Finding ID and rule/advisory ID | Stable identifier for tracking across scans |
| Component and version | Pinpoints affected file, package, image, endpoint, or config |
| Location and evidence path | Lets the handler verify quickly |
| Risk type and description | Explains behavior that could cause harm |
| Severity and confidence | Indicates consequence level and finding reliability |
| Reachability and exposure | Shows execution path reachability and exposure level |
| Source, data version, and scan timestamp | Supports provenance tracking and freshness assessment |
| Remediation guidance | Suggests patch, upgraded version, or verification steps |
| Status, owner, and due date | Supports task and exception management |

When handling an alert:

1. Read the rule description and raw evidence.
2. Determine whether the component belongs to a relevant artifact or environment.
3. Reproduce or trace the data path if the result is unclear.
4. Assess severity, reachability, exposure, and business impact.
5. Fix the root cause or record a time-bound exception.
6. Re-run the right check and retain verification evidence.

False positives must be recorded with concrete rationale. If a tool repeatedly misflags an internal framework, teams can add models, configuration, or rule tuning. If alerts get ignored due to missing information, improve reporting output and assignment rather than merely lowering severity.

Never treat closing an alert as proof the system is secure. A finding may be closed as fixed, not applicable, duplicate, or risk-accepted; each status carries different meaning and must be preserved.

## 10. Limitations to state explicitly when interpreting results

- **Zero alerts does not mean zero vulnerabilities.** Tools only find patterns and paths they understand.
- **Code scanning does not prove production config is safe.** Reconcile against live configurations and environments.
- **Having a vulnerable dependency does not automatically prove exploitability.** Check version, usage, reachability, and exploit conditions.
- **A passing security test proves only the tested scenario.** Unexecuted paths still require evaluation.
- **Severity cannot replace context.** Reachability, assets, and business impact can change priority order.
- **Runtime evidence can be incomplete.** Sampling, retention windows, and visibility limits can hide events.
- **Exceptions can go stale.** Re-evaluate whenever code, dependencies, architecture, or environments change.

Reports should state scan scope, checked commit or artifact, tool and data versions, environment, uncovered areas, and known limitations. This helps readers accurately interpret what pass or fail means.

## 11. Checklist for defining and operating security analysis scope

- [ ] Key assets, data flows, trust boundaries, and attack surfaces are identified.
- [ ] Scope includes application code and relevant components such as dependencies, secrets, configs, pipelines, containers, or IaC per real architecture.
- [ ] Changed scope is distinguished from system-wide baseline scans.
- [ ] SAST is configured for project languages, frameworks, and key internal APIs.
- [ ] SCA inspects direct dependencies, transitive dependencies, and release artifacts.
- [ ] Secret scanning checks diffs and has a response process for exposed credentials.
- [ ] Configs, IaC, containers, and pipelines are inspected when in deployment scope.
- [ ] DAST, fuzzing, or specialized testing is used for risks needing runtime observation.
- [ ] Supplemental evidence comes from tests, API schemas, threat models, advisories, and runtime telemetry as appropriate.
- [ ] Every finding has location, source, evidence, severity, confidence, and remediation guidance.
- [ ] Remediation priority is driven by impact, exploitability, reachability, and exposure.
- [ ] False positives and exceptions have rationale, owners, and review dates.
- [ ] Quality gates control new issues per agreed policy.
- [ ] Reports specify commit/artifact, scan timestamp, scope, and coverage gaps.
- [ ] Newly disclosed vulnerabilities and production signals feed back into inspection loops.

Security analysis delivers value when the team clearly understands which components it inspects, which risks it hunts, and what evidence backs conclusions. SAST, SCA, secret scanning, DAST, configuration checks, and manual reviews complement one another; diffs, dependency graphs, SBOMs, tests, threat models, advisories, and runtime data help verify alerts in real context. When scope is well defined and results integrate into commits, PRs, CI, and release workflows, teams can prioritize new risks, cut alert noise, and improve security based on evidence.
