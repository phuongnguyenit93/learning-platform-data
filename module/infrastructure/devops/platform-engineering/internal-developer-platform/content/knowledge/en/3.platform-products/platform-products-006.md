# Separating Mandatory Standards from Recommended Defaults

> **Chapter:** Platform Products  
> **Scope:** Designing an Internal Developer Platform (IDP) as an internal product of Platform Engineering.  
> **Focus:** Distinguishing non-negotiable compliance conditions from recommended practices when building service catalogs, software templates, self-service APIs, and golden paths.

## Learning Objectives

After this lesson, learners can:

1. Explain the differences among **mandatory standards**, **conditional standards**, **recommended defaults**, and **supported alternatives**.
2. Identify which rules must be enforced for real risk versus which reflect platform-team convenience preferences.
3. Scope policies by environment, workload type, data classification, permissions, and criticality.
4. Design templates and APIs that allow overriding valid defaults while preventing privilege escalation, quota overruns, or security violations.
5. Author policy records containing owner, rationale, conditions, evidence, enforcement points, exceptions, and lifecycle.
6. Structure transparent policy checks, error handling, and exception approval workflows.
7. Measure the impact of rules and defaults on safety, self-service completion rates, and developer experience.
8. Manage standard changes and template upgrades without breaking services already running on the platform.

## 1. The Problem the Platform Must Solve

An IDP helps developers self-bootstrap services, provision resources, and deploy along standard paths. Yet those paths must serve two goals simultaneously:

- **Protect the organization:** Prevent unbounded permissions, leaked secrets, bypassed data controls, or unowned resources.
- **Enable users to finish their work:** Avoid forcing every team into one framework, memory tier, directory layout, or tool merely because it is what the platform team prefers.

Suppose the IDP HTTP template picks Java, a standard pipeline, 512 MiB RAM, and a least-privilege workload identity. One team wants Node.js with 1 GiB RAM. If Node.js is a supported runtime and the RAM fits within quota, both choices are completely valid. Conversely, the team cannot pick an identity with cluster-admin permissions if that violates policy.

The distinction lies between **obligations** and **choices**. Without separating them, an IDP risks two opposite failures: overly rigid policies driving workarounds, or overly loose policies eroding control.

### 1.1. Four Rule Types to Identify

| Type | Definition | Examples | Proper experience |
| --- | --- | --- | --- |
| **Mandatory** | Condition that must be met within defined scope | Workload has valid owner; actions respect permissions; no plaintext secrets in Git | Check and deny on violation; provide remediation |
| **Conditional** | Enforced only per environment, data tier, or criticality | Production requires extra rollout, recovery, and ops controls | Activate only in applicable context |
| **Recommended default** | Pre-filled value suited to most common cases | Java runtime, small memory preset, standard dashboard | Users may override within valid bounds |
| **Supported alternative** | Non-default configuration formally supported by platform | Node.js, medium preset, another tested pipeline | Allow selection with clear support contract |

Also distinguish **out of scope**. For instance, a dev/test HTTP service offering does not yet support production workloads with sensitive data. A production request may be completely legitimate—just unsupported by this offering. **Out of scope does not automatically mean policy violation.**

### 1.2. Three Questions to Classify a Rule

Before marking any requirement mandatory, ask:

1. If omitted, what **specific risk or obligation** is compromised?
2. **To whom, when, and in which environments** does this requirement apply?
3. Is there an **equivalent alternative** achieving the same protection without using the exact same tool or config pattern?

If the answer is only "the platform team is used to it," "it is easier to document," or "the template currently only supports this," classify it as a **default or product boundary**, unless stronger grounds justify a mandate.

## 2. The Golden Path Is the Best-Supported Journey

A golden path is the path standardized by the IDP so users reach outcomes with minimal effort and risk. An HTTP service creation golden path might include:

1. Find the right pattern in the service catalog.
2. Pick a template with pre-filled settings.
3. Enter name and owner; validate permissions and quotas.
4. Auto-create repository, pipeline, and environment.
5. Test-deploy and receive logs, dashboard, and runbook.
6. Monitor status, handle errors, and manage service lifecycle.

**The golden path is not the sole legitimate path for every application.** It is the journey the platform team tests, documents, measures, and supports best within a defined scope.

For example, a Node.js service may follow the golden path with a different preset. A batch worker outside the HTTP offering may need its own golden path. Never force a worker to masquerade as an HTTP service just to inflate adoption numbers.

### 2.1. Standards and Defaults Side by Side in One Golden Path

| Area | Mandatory standard | Recommended default |
| --- | --- | --- |
| Owner | Verified accountable team | Pre-fill owner from current workspace/team |
| Runtime | Version not banned by org policy | Java or most common runtime in offering |
| CI/CD | Effective artifact and permission checks pass | Platform-provided pipeline template |
| Secrets | No secret leaks; proper access scoping | Template-wired secret reference/workload identity |
| Resources | Within quota and resource usage policies | Small CPU/RAM preset |
| Observability | Control signals and ops ownership per workload type | JSON logging, dashboard, alert presets |
| Network | No unauthorized network exposure | Safe default network policy |
| Release | Meets deployment rules per env and criticality | Standard rollout strategy |

Defaults can also serve as a way to **automatically satisfy standards**. For example, templates generate least-privilege identities per policy. Users do not configure it manually; yet if they swap templates, results must still pass mandatory controls.

## 3. Write Standards Around Control Objectives, Not Tool Preferences

A policy should state a verifiable **protective outcome**.

Weak phrasing:

> Every team must use pipeline X and repository layout Y.

Clearer phrasing:

> Every artifact deployed to production must have traceable provenance and pass organization-mandated security checks. Pipeline X is the IDP's default supported option for enforcing those controls.

This does not mean tools are always freely interchangeable. A rule may mandate a specific tool when compliance, audit, operations, or security grounds exist. When it does, document the **rationale, scope, and owner**, rather than letting tool choice become an unspoken rule.

### 3.1. Common Policy Categories

| Policy category | Objective | Applicable checks |
| --- | --- | --- |
| **Identity & access** | Prevent unauthorized privilege use | Requester authorized; workload identity properly scoped |
| **Secrets & data** | Prevent secret leaks, govern data by class | No plaintext secrets; valid regions/access paths |
| **Supply chain** | Govern artifacts and build pipelines | Build provenance, image/dependency policy scans |
| **Ownership** | Ensure incident and resource accountability | Real active owner in team registry |
| **Observability / audit** | Enable detection, tracing, investigation | Required logs, events, audit trails per service class |
| **Reliability** | Critical services are recoverable | Validated rollout/rollback or restore plans |
| **Quotas & cost** | Prevent runaway spend and orphaned assets | Requests within quota, cost tags, TTL where applicable |
| **Compliance** | Fulfill data and business obligations | Retention, approvals, contextual isolation |

### 3.2. Using Explicit Binding Language

Internal docs can standardize on:

- **MUST:** mandatory within applicable scope; failure blocks or routes to approved exception handling.
- **MUST NOT:** explicitly prohibited behavior.
- **SHOULD:** strong recommendation; alternatives permitted.
- **MAY:** permitted option.

Example:

> Production services **MUST** have an owner and incident path. New HTTP services **SHOULD** use supported templates. Users **MAY** choose an alternate runtime when included in offering scope and satisfying applicable controls.

If all three statements are implemented as identical hard blockers, the design erases crucial distinctions.

## 4. Applicability Must Depend on Context

A rule sensible for production may be excessive for a sandbox holding synthetic data. Sensitive-data storage rules cannot be inferred from framework names alone.

Typical context dimensions include:

- Environment: dev, test, staging, production.
- Workload type: HTTP, worker, batch, stateful database, stream.
- Data classification: synthetic test data, internal, sensitive, regulated compliance.
- Criticality: experimental workload, business system, mission-critical system.
- Deployment region and cloud account.
- Actor, owning team, granted permissions.
- Lifecycle stage: create, deploy, upgrade, permission change, deprovision.

### 4.1. Illustrative Context Matrix

*This table illustrates methodology only. Organizations must define real policies per actual risk and obligations.*

| Scenario | Illustrative mandatory rules | Recommended defaults | Path when out of scope |
| --- | --- | --- | --- |
| Dev HTTP with synthetic data | Owner, identity, quota, secret handling | Single replica, small preset, JSON logs | Request new offering if framework unsupported |
| Test HTTP with internal data | Core rules plus data-access controls | Sample pipeline and dashboard | Review workflow if sensitive data needed |
| Production HTTP | Release policies, owner, audit, ops readiness | Standard pipeline and tested rollout config | Specialized case review |
| Production with sensitive data | Production rules plus data-tier controls | Hardened configuration preset | Security/compliance review with clear owner |
| Temporary sandbox | Permissions, quotas, isolation, expiry when needed | Short TTL, small size | Request cap increase with rationale |

Tiered application does not mean skipping core rules in dev. For example, credential exposure risks must still be prevented across all environments.

## 5. Modeling Policies and Defaults as Separate Assets

**Mandatory policies** and **recommended defaults** differ in owners, reasons for change, and validation methods.

### 5.1. Profile of a Mandatory Policy

Every policy should specify:

| Attribute | Questions to answer |
| --- | --- |
| Policy ID, version | Does the rule have an identifier and change history? |
| Rationale | Which risk or obligation does it mitigate? |
| Owner | Who can approve, revise, or retire the rule? |
| Scope | Which contexts and subjects must comply? |
| Pass/fail | What conditions prove allowance or denial? |
| Enforcement | Where checked: API, CI/CD, IaC, admission, IAM? |
| Evidence | Are policy version, actor, and check verdict logged? |
| Remediation | How can users fix violations themselves? |
| Exception | Are exceptions allowed; who approves and when do they expire? |
| Lifecycle | Effective date, review cadence, transition plan? |

Metadata example **proposed by this lesson**, not a standard policy engine schema:

~~~yaml
kind: MandatoryPolicy
apiVersion: platform.example.org/v1
metadata:
  id: workload-owner-required
  version: "1"
  ownerTeam: platform-security-governance
spec:
  rationale: "Bao dam truy vet trach nhiem workload"
  appliesTo:
    environments: [dev, test, staging, production]
    workloadKinds: [service, worker, batch]
  rule:
    field: ownerTeam
    validation: active-team-registry
  enforcement:
    points: [self-service-api, deployment-policy]
    decisionOnViolation: deny
  evidence:
    record: [actor, workload, policyVersion, decision]
  exceptions:
    allowed: false
  lifecycle:
    status: active
~~~

A free-text owner field cannot verify accountability. Values should be validated against an authoritative team registry.

### 5.2. Profile of a Recommended Default

~~~yaml
kind: RecommendedDefault
apiVersion: platform.example.org/v1
metadata:
  id: http-dev-resource-preset
  version: "2"
  ownerTeam: platform-engineering
spec:
  offering: http-service-dev
  field: resources.preset
  default: small
  supportedAlternatives: [medium, large]
  userCanOverride: true
  overrideRequiresApproval: false
  rationale: "Phu hop voi workload dev pho bien"
  mandatoryConstraints:
    - resource-quota
  metrics:
    - default-acceptance-rate
    - override-rate
    - completion-rate
~~~

Here, switching small to medium is a **valid override** when quota allows—no policy exception approval needed.

### 5.3. When Can a Recommendation Become a Mandate?

An initial default may later become mandatory if new evidence arises. Before converting, however:

1. Define the risk and control objective.
2. Specify scope and owner.
3. Measure affected services and current usage patterns.
4. Test enforceability, false positives, and bypass vectors.
5. Provide remediation, migration guides, and exception paths where permitted.
6. Announce effective date, version, and accountabilities.

Never silently promote a platform-team preference into an org-wide mandate just by locking a template field.

## 6. Enforcing Policies at Trusted Boundaries

An IDP may be reached via portal, CLI, API, and automated workflows. Users can bypass the portal via direct API calls or CI/CD pushes. Therefore, **hiding a UI option never replaces enforcement at execution points**.

~~~mermaid
flowchart TD
    U["Portal / CLI / API client"] --> I["Self-service API"]
    I --> A["Authentication and authorization"]
    A --> V["Validation + mandatory policy checks"]
    V -->|Pass| W["Workflow / CI-CD / IaC"]
    V -->|Fail| E["Explain error and fix"]
    W --> P["Provider / IAM / admission enforcement"]
    P -->|Pass| R["Resource or deployment"]
    P -->|Fail| E
    V --> L["Audit + policy version"]
    P --> L
~~~

### 6.1. Role of Each Layer

| Layer | Responsibility | What not to expect |
| --- | --- | --- |
| **Templates, portal** | Pre-fill defaults, guide offering choice, fail fast | Locking form fields prevents API bypasses |
| **Self-service API** | Authn, authz, scope, inputs, policies, audit logging | Returning HTTP 202 proves resource readiness |
| **CI/CD** | Check build/deploy conditions, provenance, relevant policies | One pipeline check replaces runtime controls |
| **IaC / provisioning** | Validate infra configs, quotas, validity | Valid manifest equals completed provisioning |
| **Provider / IAM / admission** | Block unauthorized operations where assets actually change | Portal is the sole entry path |
| **Telemetry / audit** | Track compliance, drift, incidents | Zero alerts equals zero violations |

Share one authoritative policy definition or controlled sync mechanism so the portal never says "allowed" while the provider always denies, or vice versa.

## 7. Separating Default Resolution from Policy Evaluation

These two functions carry distinct responsibilities:

- **Default resolution:** Fill unspecified parameters using offering/version, team, and environment.
- **Policy evaluation:** Assess the resulting configuration against permissions, scope, and active mandatory rules.

Illustrative flow:

~~~text
function submitCreateService(user, request):
    checkAuthentication(user)
    offering = findSupportedOffering(request.offering)
    checkEligibility(user, offering)

    effective = applyDefaultsOnlyWhenMissing(
        request, offering.defaults
    )
    validateSchema(effective)

    decision = evaluateMandatoryPolicies(
        user, effective, offering.policyVersion
    )
    audit(user, decision, offering.version)

    if decision.denied:
        return explain(decision.violations, decision.remediation)

    id = startWorkflow(effective)
    return accepted(id, statusUrl(id))
~~~

This is illustrative pseudocode, not production code. Real systems also require idempotency, secret protection, async status, deployment-time checks, and partial-failure handling.

### 7.1. Sample Decision Table

| Request | Result | Rationale |
| --- | --- | --- |
| No preset specified | Fill small, check quota | Helpful default |
| Choose medium within quota | Allow | Valid override |
| Choose large exceeding quota | Deny or guide quota increase | Mandatory constraint |
| Choose Node.js in offering | Allow | Supported alternative |
| Runtime outside offering, policy compliant | Out of self-service scope; guide support path | Product boundary |
| Missing valid owner | Deny | Ownership policy violation |
| Production missing required rules | Deny deploy until met | Environment policy |
| User changes runtime post-approval | Re-evaluate at deploy step | Runtime config must satisfy current policy |

Remember: **defaults must also pass mandatory checks**. If the small preset exceeds a team's remaining quota, using the default does not grant a quota bypass.

## 8. Designing UX So Users Understand Constraint Levels

Self-service forms should clarify **why** a value is set and **whether users may change it**.

Example in an HTTP service creation flow:

| Field | Display | Behavior |
| --- | --- | --- |
| Service owner | Mandatory, suggested team from identity | Select valid team; verify permission |
| Runtime | Java recommended | Allow switching to supported runtimes |
| Memory | Small recommended | Allow selecting presets within quota |
| Pipeline | Standard recommended | Swappable for supported alternatives |
| Secrets | Secret reference required | Block entering plaintext secrets into repo |
| Environment | Offering currently supports dev/test | Production routes to another offering/process |
| Audit | Auto-enabled, cannot be disabled in scope | Explain purpose and policy owner |

Messages should clearly distinguish:

- **DEFAULT_OVERRIDDEN:** Recommended value changed, still supported.
- **POLICY_DENIED:** Mandatory rule violated; includes policy ID and fix.
- **OUT_OF_SCOPE:** Need falls outside current offering.
- **REVIEW_REQUIRED:** Case needs policy-mandated approval.
- **WORKFLOW_FAILED:** Permitted, but execution failed.

Error code names are illustrative suggestions; real implementations must align with the API contract.

### 8.1. API Response on Valid Default Override

~~~json
{
  "requestId": "req-208",
  "state": "PENDING",
  "offering": "http-service-dev",
  "effectiveConfiguration": {
    "runtime": "node",
    "resourcePreset": "medium"
  },
  "defaultsOverridden": ["runtime", "resourcePreset"],
  "policy": {
    "decision": "ALLOWED",
    "bundleVersion": "2026-12"
  },
  "statusUrl": "/v1/requests/req-208"
}
~~~

PENDING indicates the request was received, **not** that deployment succeeded. Provide dedicated status and error tracking.

### 8.2. Response on Rule Violation

~~~json
{
  "state": "REJECTED",
  "policy": {
    "decision": "DENIED",
    "violations": [
      {
        "id": "workload-owner-required",
        "message": "Khong xac minh duoc ownerTeam",
        "remediation": "Chon mot nhom hop le trong team registry",
        "exceptionAvailable": false
      }
    ]
  }
}
~~~

Error payloads should be specific enough for self-remediation without leaking tokens, secrets, or sensitive internals.

## 9. Overriding a Default Differs from Requesting a Policy Exception

This distinction is vital in product operations.

| Situation | Classification | Handling |
| --- | --- | --- |
| Change memory from small to medium within quota | Default override | Self-change, no approval needed |
| Pick Node.js over Java when supported by IDP | Supported alternative | Self-change |
| Use different pipeline satisfying mandatory controls | Alternative or equivalence review | Check support contract, verify evidence |
| Need quota above allocated cap | Quota change / policy exception | Evaluated by authorized approver |
| Skip mandatory sensitive-data check | Policy violation | Deny; allow exception only if rule permits |
| Create prod worker outside HTTP dev/test offering | Out of offering scope | Point to another offering or submit expansion demand |
| Missing owner on workload requiring ownership | Mandatory violation | Supply owner; never grant bypass |

### 9.1. Accountable Exception Workflow

~~~mermaid
flowchart TD
    A["Select configuration"] --> B{"Differs from default?"}
    B -->|No| C["Evaluate policy"]
    B -->|Yes| D{"Change within supported bounds?"}
    D -->|Yes| C
    D -->|No| E{"Out of scope or policy violation?"}
    E -->|Out of scope| F["Guide to offering or support request"]
    E -->|Policy violation| G{"Policy allows exceptions?"}
    G -->|No| H["Deny, explain remediation"]
    G -->|Yes| I["Record rationale, owner, scope, expiry"]
    I --> J["Review risk and compensating controls"]
    J --> K{"Approved?"}
    K -->|Yes| L["Time-bound exception + audit"]
    K -->|No| H
    L --> C
    C --> M["Run workflow if conditions met"]
~~~

An exception should record ID, linked policy, actor, owner, scope, rationale, compensating controls, approver, effective date, and expiration. Not every rule permits exceptions.

Revoke exceptions upon expiration or when no longer needed. Recurring identical exceptions are a signal: is the policy overly rigid, the offering too narrow, or the standard path unclear?

## 10. Policy-as-Code Needs Tests and Versioning

Policy-as-code lets rules be written as reviewed, tested, and auditable code/configs. It **does not replace** risk assessment, decision ownership, or user communication.

### 10.1. Test Suites Must Cover Both Allow and Deny Cases

| Case | Expected result |
| --- | --- |
| Dev, valid owner, medium preset within quota | ALLOW |
| Dev, owner missing from registry | DENY |
| Dev, default preset exceeding current quota | DENY |
| Production, missing mandatory release check | DENY |
| Production, non-default runtime allowed by policy | ALLOW if offering/execution path supports |
| Approved exception that has expired | DENY |
| User had portal permission, revoked before deploy | DENY at execution point |
| Valid config in portal differs from actual manifest | Re-check and deny if non-compliant |

Testing only that the policy function ran is insufficient; test allow/deny behavior at real enforcement boundaries.

### 10.2. Rolling Out New Rules Under Control

1. Publish objective, owner, scope, and effective date.
2. Audit impacted workloads and remediation paths.
3. Test the rule for false positives and bypass vectors.
4. Run a warn/audit phase before blocking if risk permits.
5. Update template defaults so new services comply effortlessly.
6. Provide migration guides, exceptions, and support for legacy systems.
7. Enable enforcement per authorized schedule.
8. Monitor incidents, tickets, false positives, latency, and compliance rates.

When severe risk demands urgent action, organizations may skip long warning phases; that depends on risk severity and incident response rules.

## 11. Standard, Template, and Offering Lifecycles Are Three Different Things

Suppose the platform team changes default memory from 512 MiB to 1 GiB. Existing services staying on 512 MiB do not suddenly violate policy. That is a **template change**.

If Security issues a new rule for production workloads holding sensitive data, all in-scope workloads must be checked and updated by the effective date. That is a **mandatory policy change**.

If the dev/test golden path expands to production with different SLOs and runbooks, that is an **offering scope change**.

| Change type | Impact on existing services | Required work |
| --- | --- | --- |
| Template default | New services get updated preset; old ones may stay or upgrade | Version template, write migration guide when appropriate |
| Mandatory policy | All in-scope workloads must meet new rule | Impact assessment, communication, checks, enforcement |
| Offering scope | Supported audience/capabilities change | Update contract, docs, status, accountabilities, SLOs |
| Runtime end-of-support | May trigger both default and policy shifts | Replacement path, migration, deadlines, support |

Never let a template update silently substitute for policy approval. Never claim "all services are compliant" just because the new template was updated.

## 12. Measuring Protection and Experience Simultaneously

An IDP must track **protection**, **job completion**, and **default quality**.

| Metric group | Suggested definition | Meaning |
| --- | --- | --- |
| Compliance | In-scope compliant workloads / total in-scope workloads | Are standards met per env and policy? |
| Violations & bypasses | Confirmed violations and bypass attempts | Are risks blocked and detected? |
| Exceptions | Active, expiring, and overdue exceptions | Are policies creating debt or recurring needs? |
| False positives | Valid requests blocked by bad rules/metadata | Are policies creating needless friction? |
| Default acceptance | Share of requests keeping recommended values | Do defaults fit target segments? |
| Override rate | Share of requests overriding one or more defaults | How diverse are user needs? |
| Self-service completion | Eligible requests completed unaided / total eligible requests | Does the golden path deliver real value? |
| p75 completion time | From task start to usable result | Measures full experience, including waits |
| Policy friction | Time to resolve policy denial; tickets per 100 requests | Can users self-fix errors? |
| Governance TCO | Effort spent updating rules, reviewing exceptions, auditing, supporting | Is standard maintenance cost sustainable? |

### 12.1. Rate Calculation Example

In a hypothetical month, the golden path receives 100 valid in-scope requests:

- 70 requests keep default runtime and resource preset.
- 30 requests override at least one default within supported bounds.
- 92 requests complete, including 25 from the override group.
- 8 requests fail or drop off; 3 denied for missing mandatory rules, 5 due to workflow or other issues.

Then:

\[
\text{Default acceptance rate} = 70/100 = 70\%
\]

\[
\text{Completion rate} = 92/100 = 92\%
\]

\[
\text{Override group completion rate} = 25/30 \approx 83.3\%
\]

Default acceptance is **not compliance rate**. Users making valid overrides remain compliant. A completion gap between groups simply signals something to investigate, not proof that overrides break workflows.

### 12.2. Interpreting Metric Shifts Properly

When a new policy activates and deployment failures rise, distinguish:

- Policy caught genuine misconfigurations previously ignored.
- Users did not know the new rule or lacked compliant templates.
- Owner or classification metadata was wrong.
- Rule had false positives blocking valid requests.
- A workflow step lacked status, pushing users to chat.

Evaluate using audits, telemetry, tickets, task surveys, and ops data together. Never measure success solely by blocked-request counts or number of policies added.

## 13. End-to-End Scenario: Three Development Teams

**Hypothetical scenario:** Binh Minh Corp has 20 app teams. The IDP supports HTTP service bootstrapping, dev/test namespace provisioning, and standard pipelines. Platform defaults are Java, small memory, standard CI/CD, and sample log dashboard. Security mandates valid owners, least-privilege IAM, secret handling, and quotas.

Three teams approach the IDP:

- **Team A:** Java HTTP service, standard needs, accepts all defaults.
- **Team B:** Node.js HTTP service, needs medium memory within quota.
- **Team C:** Production worker processing sensitive data, needing custom networking and recovery.

### 13.1. Mapping Needs to Constraint Levels

| Case | Decision type | Handling |
| --- | --- | --- |
| A uses Java and small | Accepts defaults | Follow current golden path |
| B picks supported Node.js | Default override | No exception needed |
| B picks medium within quota | Default override | Verify quota, allow |
| A/B lacks valid owner | Mandatory violation | Block and guide owner verification |
| A/B requests unauthorized cluster-admin | Mandatory violation | Deny, guide valid permission request |
| C needs production worker | Out of HTTP dev/test offering scope | Point to appropriate offering/deploy process |
| C handles sensitive data | Conditional mandatory | Evaluate extra data, IAM, audit, ops controls |

You cannot label C "non-compliant" simply for not using the HTTP template. The platform team must publish current boundaries and production rules instead of an ambiguous banned list.

### 13.2. Expected Journey

For A and B, the same self-service API accepts distinct configs, fills defaults for omitted fields, checks policies, invokes workflows, and returns status. For C, the IDP surfaces boundaries upfront and directs them to the right process.

A state flow might look like:

~~~mermaid
flowchart LR
    A["Select offering"] --> B["Apply defaults and allow valid overrides"]
    B --> C["Check permissions, quota, and policies"]
    C -->|Pass| D["Service creation workflow"]
    C -->|Fail| E["Reason + remediation / exception"]
    D --> F["READY on passing deploy and checks"]
    D -->|Error| G["Status, failed step, and retry"]
~~~

### 13.3. Post-Pilot Improvement Decision

Suppose 40% of requests override small to medium and mostly succeed. The platform team investigates:

- Does a specific workload segment routinely need medium?
- Does the small default force repeated trial runs?
- Would raising the default impact cost, quotas, and utilization?
- Should defaults vary by runtime or use two distinct templates?
- Do quota and identity rules continue protecting effectively?

One option is keeping small for Team A while setting medium as default for a verified Node.js segment. **There is no need to turn medium memory into a mandatory policy** simply because many choose it.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Locking all template fields | Users file exceptions for harmless changes | Separate policies from defaults and offering scope |
| Writing "must use tool X" when goal is control Y | Vendor lock-in and blocks equivalent solutions | State control outcome and required evidence |
| Validating only in frontend | API/CLI can bypass controls | Enforce policies at server/provider boundaries |
| Applying production rules to all sandboxes | Friction disproportionate to risk | Tier rules by context |
| Granting indefinite exceptions | Unreviewed control debt accumulates | Enforce owners, rationale, expiry, and audit |
| Equating out-of-scope with policy violation | Misleading messages, eroded trust | Separate reason codes and support paths |
| Tracking only policy pass rates | Misses degrading UX | Track completion, p75, false positives, tickets |
| Loosening permissions due to frequent denials | Weakens access guardrails | Analyze root causes, fix valid request flows |
| Updating template assuming old services comply | Fleet drift and upgrade gaps | Version, migrate, and audit existing fleet |
| Policies without owners | Rules linger with nobody accountable | Assign ownership and review cadences |
| Treating high override rates as violations | Coerced nominal adoption | Measure outcomes and review default quality |
| Actionless error messages | Users stay blocked on platform team | Include policy ID, scope, and remediation |

## 15. Practice Exercise

A platform team's HTTP service form includes fields: runtime, CPU, pipeline, owner, environment, and secret configuration. The team wants to lock every field because "everything is standardized." Security requires least-privilege access, no plaintext secrets in source code, and quota compliance.

Tasks:

1. Classify each field as **mandatory**, **default**, **supported choice**, or **offering boundary**. Explain conditions under which one field can shift levels in another context.
2. Author three mandatory policies with ID, objective, scope, owner, pass/fail check, and remediation.
3. Propose three overridable defaults with override conditions.
4. Design a decision table for: changing CPU within quota, exceeding quota, switching to a supported runtime, out-of-scope runtime, missing owner, production request.
5. Identify enforcement points across portal, API, CI/CD/IaC, and provider.
6. Design a time-bound quota increase flow distinct from in-quota CPU overrides.
7. Define four metrics covering compliance, default overrides, completion, and policy friction.
8. Write a rollout plan for a new mandatory policy taking effect after a transition period.

### Suggested Answers

- Java, small CPU, and standard pipeline can be **recommended defaults**. Node.js or medium within offering bounds are valid alternatives.
- Valid owner, scoped IAM, non-plaintext secrets, and quotas are **mandatory standards** per defined scope.
- Production sits outside the HTTP dev/test offering; route to a dedicated offering or workflow rather than treating it as a violation.
- Enforce policies in API and execution systems while showing early guidance in the portal.
- Measure eligible completion rate, override rate, policy compliance rate, and resolution time from denial to valid submission.
- For new policies, define owner, rationale, impact check, migration guide, notice, rule tests, and enforcement cutover milestone.

## 16. Pre-Release Checklist for Golden Paths

| Question | Required evidence |
| --- | --- |
| Are mandatory / conditional / recommended / supported separated? | Rule table and behavior examples |
| Does every mandatory rule have goal, owner, scope? | Policy ID, approval source, rationale |
| Are defaults tested with target users? | Pilot and selection rates |
| Do valid overrides work seamlessly? | Form/API accept them and run policy checks |
| Are policy denials distinct from out-of-scope? | Separate reason codes and support paths |
| Are enforcement points trustworthy? | Bypassing portal cannot bypass controls |
| Are policy errors self-remediable? | Message includes ID, cause, remediation |
| Do exceptions have decision authority and expiry? | Approval, audit, expiration |
| Are both allow and deny cases tested? | Test cases by environment and scope |
| Are versioning, migration, and change comms ready? | Policy/template/offering versions |
| Are both UX and safety measured? | Completion, p75, false positives, overrides, incidents |
| Is operational ownership assigned? | Owner, support channel, runbook, review cadence |

## 17. Key Takeaways

- **Mandatory standards** exist to fulfill protective goals and explicit accountabilities. **Recommended defaults** help users start fast with high-success configs.
- A **golden path** is the best-supported path within clear boundaries; diverging from a template is not automatically a violation.
- Distinguish **default overrides**, **policy exceptions**, and **out-of-scope offerings** so users follow the right path.
- Document objective, scope, evidence, owner, enforcement, exceptions, and lifecycle for policies; document suggested values, valid alternatives, and metrics for defaults.
- Enforce rules at **trusted boundaries** while explaining them early in portal, CLI, and API to cut rework.
- Track **compliance**, **self-service completion**, **policy friction**, **override rate**, and **maintenance cost** together.
- Policy, template, and offering changes carry different consequences; version them and plan transitions for dependent services.

**Self-check question:** If 60% of new HTTP services raise memory from small to medium while staying within quotas and IAM rules, is that a compliance failure? What data would help you decide whether to change the default rather than locking the preset?
