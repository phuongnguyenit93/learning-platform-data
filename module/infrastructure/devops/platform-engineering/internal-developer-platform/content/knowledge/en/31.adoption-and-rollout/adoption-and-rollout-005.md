# Preparing Documentation, Examples, and Support for New User Onboarding

## 1. Why Must Onboarding Combine Documentation, Examples, and Support?

An **Internal Developer Platform (IDP)** is an internal product that enables developers to self-create services, provision resources, and deploy through **golden paths**. A platform can feature a portal, service catalog, templates, self-service APIs, workflow automation, policy guardrails, CI/CD, and observability. Yet new developers do not automatically understand the platform simply because capabilities exist.

Users need to know which jobs the platform solves, who is eligible, where to start, what to prepare, where results appear, how to handle errors, and where to get support. Without guides, examples, or support, developers revert to asking peers, filing platform tickets, or copying configurations from old services. Even with backend automation in place, true self-service remains unachieved.

Documentation also cannot stand alone as a static wiki. A quickstart must lead to a completable action; example repositories must run on supported versions; troubleshooting must tie to error codes and operation states; support channels must have owners and escalation paths. Together, these components form an enablement system.

For example, a new developer wants to create an HTTP service on the IDP. They need to find the right golden path, understand team ownership and naming rules, pick a template, create a repository, deploy to staging, locate endpoints/logs/metrics, and know how to request help when provisioning fails. A generic "Platform Overview" page cannot guide them through that journey. They need a step-by-step quickstart, a tested example repo, an input reference, troubleshooting for common errors, and a clear support path.

The lesson **"Preparing Documentation, Examples, and Support for New User Onboarding"** belongs to the **Adoption and Rollout** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. It guides building a repeatable onboarding experience: structuring information, writing the right doc types, crafting runnable examples, managing docs-as-code, preparing support operations, and measuring onboarding effectiveness.

After this lesson, readers will be able to:

1. Define onboarding personas, goals, and definition of done.
2. Design information architecture so developers find the right guide.
3. Distinguish tutorials, how-to guides, references, and explanations.
4. Write quickstarts that lead users to a real outcome.
5. Build reproducible example repositories, templates, and sample configs.
6. Manage documentation with versions, owners, and release lifecycles.
7. Design support channels, triage, escalation, and office hours.
8. Embed documentation into the portal, catalog, CLI, and workflows.
9. Measure time-to-first-success, self-service completion, support load, and doc quality.
10. Maintain docs and examples as APIs, templates, and platform capabilities evolve.

> **Principle:** Good onboarding enables developers to complete their first task independently, understand the outcome, and know what to do next. Documentation, examples, and support must all reflect verified platform behavior.

## 2. Onboarding Is an Outcome-Driven Journey

Onboarding is more than sending doc links or granting accounts. It is a sequence moving a new user from unfamiliarity with the platform to independently completing a valuable task.

### 2.1. Onboarding Stages

| Stage | Developer's question | Expected outcome |
| --- | --- | --- |
| Discover | What can the platform help me do? | Understand capabilities and use cases |
| Understand | Am I eligible? | Know eligibility, permissions, and constraints |
| Prepare | What accounts/tools do I need? | Access and prerequisites ready |
| First success | Where do I start? | Complete the first quickstart |
| Operate | How do I monitor my service? | Find endpoint, logs, metrics, owner |
| Recover | What if something breaks? | Know retry, rollback, troubleshooting, support |
| Continue | Where do I learn the next capability? | Find docs matching needs and maturity |

### 2.2. Defining the First Meaningful Outcome

The first outcome should be real developer work, such as:
- Creating a service from a supported template.
- Registering a service in the catalog with the right owner.
- Deploying a version to staging.
- Spinning up a preview environment for a pull request.
- Onboarding an existing service into observability.

"Logging into the portal successfully" is an activation event, not a first meaningful outcome.

### 2.3. Onboarding Differs by Persona

New hires need accounts, team memberships, repo access, and a quickstart. Experienced developers new to the IDP need portal/API usage, golden paths, and policies. Team leads need ownership, lifecycle, and support boundaries. Platform operators need runbooks, diagnostics, and escalations.

### 2.4. Do Not Force Everyone to Learn the Entire Platform

A developer creating a service does not need to read the entire control-plane architecture. Docs should use progressive disclosure: minimal instructions for the current task, deeper explanations when needed, and full references for details.

## 3. Identifying Personas and Information Needs

Effective docs answer the right question at the right moment. Start by understanding users rather than listing pages to write.

### 3.1. Primary Personas

| Persona | Onboarding needs |
| --- | --- |
| New developer | Access, terminology, first service, basic troubleshooting |
| Experienced developer new to IDP | Golden paths, API/CLI, migration from existing workflows |
| Tech lead | Team ownership, service standards, policy and lifecycle |
| Service owner | Runtime, SLOs, costs, incidents, dependency duties |
| Platform operator | Architecture, runbooks, diagnostics, recovery |
| Security reviewer | Identity, policy, evidence, exceptions, and audit |
| Developer champion | Enablement materials, demos, known issues, feedback path |

### 3.2. Timing of Information Needs

- Before starting: platform overview, eligibility, access prerequisites.
- During execution: quickstart, inline help, examples, validation messages.
- Upon completion: next steps, operational checklist, links.
- On error: troubleshooting, status page, support.
- When customizing: reference, architecture explanation, extension guide.

### 3.3. Interviews and Task Observation

Ask new developers:
- What job are you trying to finish?
- Where did you search for docs?
- Which terms or concepts were unclear?
- What did you need to know before starting?
- At which step did you have to ask someone?
- How did you know you succeeded?
- When errors occurred, did you find a resolution path?

Have them complete a task using existing docs and watch closely. Resist helping immediately when they get stuck; note where they pause or misinterpret.

### 3.4. Glossary and Mental Model

IDPs often use terms like service, component, system, resource, environment, template, golden path, operation, owner, and tenant. Define each once as used by the platform. When a term differs from underlying tools, explain the mapping to prevent confusion.

### 3.5. Avoid Building Personas on Assumptions

Base personas on evidence from interviews, analytics, and support tickets. Personas are tools to clarify needs, not rigid stereotypes for individuals.

## 4. Designing Information Architecture for IDP Docs

Developers search by task or question; they should not need to understand internal team structures.

### 4.1. Grouping Content by Task

A reference structure:

- **Start here:** what the IDP is, eligibility, access, first steps.
- **Create:** service templates, repositories, environments, resources.
- **Deploy:** CI/CD, approvals, rollouts, rollbacks.
- **Operate:** logs, metrics, traces, SLOs, incidents.
- **Govern:** ownership, policies, security, costs, lifecycles.
- **Integrate:** APIs, CLI, GitOps, existing toolchain.
- **Troubleshoot:** errors, known issues, support.
- **Reference:** schemas, APIs, CLI flags, policy fields.
- **Concepts:** architecture, control plane, golden paths, tenancy.

### 4.2. Task-Oriented Navigation

A developer wanting to create a service should see "Create a service" upfront—not dig through an internal org tree like "Platform Engineering / Kubernetes / Provisioning / Templates." Multiple entry points can exist, all pointing to canonical docs.

### 4.3. Landing Page

The landing page should answer:
- Who is this platform for?
- Which tasks are supported?
- Where do I start?
- Which golden paths exist?
- What are the prerequisites and limits?
- Where are docs/training/support?
- Where are platform status and known issues?

### 4.4. Taxonomy and Metadata

Each page should carry:
- Task- or concept-oriented title.
- Persona/audience.
- Capability/product area.
- Supported platform versions.
- Prerequisites.
- Owner.
- Last reviewed date.
- Related pages.
- Status: draft, supported, deprecated, archived.

### 4.5. Search and Cross-Linking

Use terms developers actually search: "create service", "namespace", "deploy staging", "permission denied". Add synonyms and legacy tool names in metadata. Link each page to prerequisites, next steps, references, and related troubleshooting.

### 4.6. Avoid Multiple Canonical Pages

If the portal, wiki, and repository each host separate guides, they will drift. Pick one source of truth; other surfaces should render or link to the canonical version. Embedded docs should build and publish automatically from that same source.

## 5. Picking the Right Doc Type: Tutorial, How-To, Reference, Explanation

Each doc type serves a distinct goal. Mixing all four into one sprawling page overwhelms newcomers and frustrates experienced engineers looking up specifics.

| Type | Goal | Structure | Example |
| --- | --- | --- | --- |
| Tutorial | Teach via a guided task | Steps, expected result, verification | Create your first service |
| How-to | Accomplish a specific task | Preconditions, procedure, outcome | Add a database to a service |
| Reference | Describe API/schema/options accurately | Fields, types, defaults, errors | Self-service API reference |
| Explanation | Clarify concepts and rationale | Context, model, trade-offs | Golden path and policy model |

### 5.1. Tutorial

Tutorials walk learners through a controlled journey. They need visible outcomes and minimal prior assumptions.

### 5.2. How-To Guide

How-to guides assume the reader already knows their objective—for example, "Rotate workload credential" or "Rollback deployment." Focus on execution steps and safety conditions.

### 5.3. Reference

References must be exact, complete, and scannable. Minimize narrative prose. Document defaults, required/optional flags, allowed values, permissions, side effects, and error codes.

### 5.4. Explanation

Explanations answer "why"—why services need owners, why operations are asynchronous, why the IDP preserves Git's source of truth. They equip users to make sound decisions in new scenarios.

### 5.5. Linking Between Types

Tutorials link to references for field specs and how-to guides for next steps. How-to guides link to explanations where trade-offs matter. References link to examples. Do not force one page to do everything.

## 6. Writing Quickstarts That Deliver First Success

The quickstart is often the most critical onboarding asset. It takes a developer from zero preparation to their first outcome with minimal friction.

### 6.1. Quickstart Structure

1. Goal and resulting outcome.
2. Eligibility.
3. Prerequisites and access.
4. Verified estimated time.
5. Sequential steps.
6. Expected output at key steps.
7. Final verification.
8. Cleanup or lifecycle.
9. Next steps.
10. Troubleshooting and support link.

### 6.2. Steps Need Expected Results

Never just say "run this command." Show the expected output or state, where to verify it, and what differing results mean.

### 6.3. Measure Completion Time Realistically

If a quickstart claims 10 minutes yet newcomers spend 90 minutes waiting on access approvals, trust erodes. Time multiple newcomers and separate approval or environment delays explicitly.

### 6.4. Use Safe Defaults

Quickstarts should target staging/test resources, bounded quotas, sample data, and cleanup. Never require destructive commands or admin privileges to complete.

### 6.5. Verification Is Mandatory

For example, post-deployment:
- Operation status is `SUCCEEDED`.
- Deployment revision matches commit.
- Runtime health passes.
- Endpoint returns expected response.
- Logs/metrics appear.
- Service catalog shows owner.

### 6.6. Cleanup and Cost

State which resources linger after the tutorial, how to delete them or their TTL, who bears costs, and what data stays. Never leave quickstarts creating infinite-lived resources.

## 7. Role-Based Guides and Learning Paths

Learning paths let users learn just enough for their responsibilities.

### 7.1. Path for New Developers

1. Understand the IDP and supported capabilities.
2. Verify team membership and access.
3. Create a service from a template.
4. Deploy to staging.
5. Locate endpoints, logs, and metrics.
6. Understand ownership, cost, and lifecycle.
7. Know how to troubleshoot and seek support.

### 7.2. Path for Team Leads / Service Owners

1. Register team/service ownership.
2. Pick appropriate golden paths.
3. Confirm criticality and data classification.
4. Review policy/approval requirements.
5. Set up on-call, runbooks, and SLOs.
6. Track cost/resource lifecycles.
7. Handle owner transfers and deprecation.

### 7.3. Path for Platform Operators

1. Understand architecture and dependencies.
2. Trace operation IDs and correlation.
3. Use dashboards and alerts.
4. Handle queue/provider failures.
5. Reconcile partial operations.
6. Execute rollbacks/recovery.
7. Manage integration credentials and releases.

### 7.4. Path for Security Reviewers

1. Identity and trust model.
2. Policy controls and evidence.
3. Exception lifecycles.
4. Artifact provenance and secrets.
5. Audit trails.
6. Findings/remediation ownership.
7. Incident escalation.

### 7.5. Modular Learning

Do not compel every developer through every path. Give each path prerequisites, outcomes, and tested durations. Split paths into bite-sized micro-lessons tied to the moment a developer needs a task.

## 8. Prerequisites, Access, and First-Day Readiness

Many onboarding attempts stall before the user even opens the quickstart.

### 8.1. Prerequisites Checklist

Depending on the platform:
- Active account/SSO.
- Correct team/group membership.
- Repository access.
- Supported CLI/tool versions.
- Network/VPN if needed.
- Workload identity or policy-compliant role.
- Ready environment/quota.
- Completed approvals.
- Known support channel.

### 8.2. Preflight Checker

Provide a CLI or portal check verifying:
- Authentication.
- Authorization scopes.
- CLI version.
- Required project/team membership.
- API reachability.
- Quotas/eligibility.
- Template availability.

Checkers perform read-only or safe validations only. Never auto-grant privileges or create resources during a preflight run.

### 8.3. Access Denial Guidance

Messages should name the missing permission, resource scope, approver, and where to submit requests. Never force developers to guess group names or ask for broad admin rights.

### 8.4. Environment Consistency

Document OS/shell details, CLI versions, network requirements, and supported browsers. If commands differ across PowerShell, Bash, and zsh, offer variants or cross-platform tooling.

### 8.5. First-Day Path

Newcomers need to know:
- Where to find the platform.
- How to authenticate.
- How to locate their team/service.
- Which quickstart fits.
- Where to check status.
- Support channels and hours.

## 9. Example Repositories and Sample Projects

Examples make documentation runnable, testable, and intentionally copyable.

### 9.1. Examples Must Represent Supported Paths

A sample service can include:
- Minimal application.
- Build/test pipeline.
- Health/readiness endpoints.
- Container configuration.
- Deployment manifest/Helm chart.
- Resource requests/limits.
- Workload identity example.
- Logging/metrics instrumentation.
- Ownership metadata.
- Runbook and README.

### 9.2. Minimal Yet Realistic

Overly trivial examples fail to show how the platform truly works; bloated ones obscure what matters. Pick a compact happy path complete with security, observability, and lifecycle hooks.

### 9.3. Sample Repository Structure

~~~text
sample-http-service/
  README.md
  service.yaml
  catalog-info.yaml
  src/
  tests/
  Dockerfile
  deploy/
    base/
    overlays/
      staging/
  .github/
    workflows/
      ci.yml
  docs/
    runbook.md
    architecture.md
~~~

Filenames and layouts depend on the actual toolchain. Examples must align with supported templates and golden paths.

### 9.4. Annotate Fields Requiring Changes

Highlight:
- Service name.
- Owner/team.
- Environment.
- Resource profile.
- Secret references.
- Endpoint/health paths.
- Observability labels.

Avoid placeholders easily copied straight into production unmodified.

### 9.5. Examples and Templates Must Share One Contract

If an example uses fields diverging from templates, developers build broken mental models. Ideally generate examples from templates or run them through the same validation suite.

### 9.6. Zero Secrets or Production Identifiers

Use dummy values, test domains, and synthetic data. Secret scanners must run continuously on example repositories.

## 10. Runnable Examples and Reproducibility

Code blocks that look right often fail in practice. Runnable examples need explicit environments, versions, and verification.

### 10.1. Pin Versions

Specify:
- CLI/platform API version.
- Runtime/language version.
- Base image digest or supported tag policy.
- Provider plugin version.
- Template version.
- Required permissions.

Avoid `latest` wherever version shifts could break tutorials.

### 10.2. Reproducible Setup

Use devcontainers, containerized toolchains, Makefiles, or preflight scripts to minimize environment drift. Scripts must be reviewed, source-controlled, and never download/execute unverified remote content.

### 10.3. Automated Testing of Examples

CI can run:
- Markdown linting.
- YAML/JSON validation.
- Unit/integration tests.
- Container builds.
- Policy validation.
- Ephemeral environment deployments.
- Endpoint/health checks.
- Resource cleanup.

### 10.4. Idempotent Setup and Cleanup

Re-running setup must not duplicate resources. Cleanup must remove only example-owned resources, verify the environment, and require confirmation for destructive operations.

### 10.5. Expected Output

Key commands should display trimmed expected outputs or target states. Avoid pasting giant logs; highlight clear indicators of success and common failures.

### 10.6. Verify Examples on Clean Environments

Test periodically from clean environments or whenever dependencies shift. "Works on the maintainer's laptop" does not prove reproducibility.

## 11. CLI/API Examples and Command Safety

IDPs typically expose portals, CLIs, and APIs. Docs must demonstrate proper usage, required permissions, and side effects.

### 11.1. Command Example

~~~bash
# Check identity and permissions first
idp auth status

# List supported templates
idp template list

# Create a service in staging
idp service create \
  --name checkout-api \
  --template http-service \
  --environment staging

# Track operation until completion
idp operation get <operation-id>
~~~

This is an illustrative example; adapt commands and flags to the platform's real CLI. Never assume commands exist without verifying them.

### 11.2. Explain Side Effects

Note which commands are read-only, which create resources, which modify production, and which delete data. Show dry-run flags where supported.

### 11.3. Never Hardcode Credentials

Keep access tokens, kubeconfigs, passwords, and cloud keys out of examples. Show SSO/workload identities and secret manager references.

### 11.4. API Examples

Document auth, scopes, request schemas, idempotency keys, async operation responses, status polling, error codes, and rate limits. Never put real tokens in `curl` snippets.

### 11.5. PowerShell and Shell Portability

When users work on Windows, provide PowerShell syntax wherever Bash line continuations or environment variables break. Note tested shells explicitly.

### 11.6. Version Compatibility

Tag examples with matching API/CLI versions. Update examples and compatibility notes alongside releases whenever behavior changes.

## 12. Troubleshooting Docs by Symptom and Error Code

Troubleshooting should let developers self-triage and gather useful diagnostics before filing a support ticket.

### 12.1. Troubleshooting Entry Structure

- Symptom: what does the user see?
- Likely cause: common root causes.
- How to verify: commands or states to inspect.
- Resolution: safe remediation steps.
- Escalation: when to contact support.
- Evidence to attach: operation ID, correlation ID, timestamp, sanitized error.

### 12.2. Examples

| Symptom | Check | Resolution |
| --- | --- | --- |
| Template missing | Eligibility, team membership, template status | Verify access and supported profile |
| Permission denied | Principal, scope, target resource | Request access from right owner |
| Provisioning stuck pending | Operation status, queue age, provider health | Do not resubmit duplicates; inspect operation ID |
| Quota exceeded | Current usage and quota scope | Clean up unused resources or request quota review |
| Deployment unhealthy | Revision, events, health checks, logs | Follow service/runtime runbook |
| Catalog owner missing | Team directory and ownership record | Request owner verification |
| Metrics missing | Instrumentation, labels, scrape target | Check telemetry guide |

### 12.3. Error Codes Must Be Stable

Reference stable API/CLI error codes in docs. Messages evolve over time, while stable codes keep search and triage consistent.

### 12.4. Avoid Advising Blind Retries

When operations produce side effects, blind retries create duplicates. Instruct users to check operation state and idempotency first.

### 12.5. Known Issues

Known-issues pages need affected versions, symptoms, workarounds, owners, status, and next updates. Never let stale workarounds linger without expiry or review.

## 13. Sample Quickstart: Creating Your First Service

A solid quickstart should be testable end-to-end by a new developer. The following outlines content structure without claiming the command/API names represent an actual implementation.

### 13.1. Goal

Create a sample HTTP service from the golden path, register its owner, deploy to staging, and locate endpoints/logs.

### 13.2. Prerequisites

- SSO account and team membership.
- Policy permission to create services.
- Supported IDP CLI version or portal access.
- Staging environment with available quota.
- Repository provider access.

### 13.3. Steps

1. Verify account/team access.
2. Select the `http-service` profile.
3. Enter service name and owner team.
4. Review metadata, resource profile, and policy summary.
5. Submit request and save operation ID.
6. Watch repository/catalog/provisioning steps.
7. Wait for deployment to reach healthy state.
8. Open endpoint and verify response.
9. Open logs, metrics, and runbook.
10. Confirm service owner and lifecycle.

### 13.4. Expected Result

- Repository exists in the target project/group.
- Catalog record holds stable service ID and owner.
- Staging resources carry proper labels/identity.
- Deployment revision matches source revision.
- Health check passes.
- Endpoint returns expected response.
- Logs/metrics carry service identity.
- Runbook and support contact are accessible.

### 13.5. If It Fails

Do not immediately submit a new request. Look up the operation ID, inspect the failed step, read the error code, and check retryability. If partial resources exist, follow the recovery guide or open a support ticket with sanitized evidence.

### 13.6. After the Quickstart

Read how-to guides on adding databases, updating template configs, rolling back deployments, and onboarding existing services. If the sample service was solely for learning, clean it up per the lifecycle guide.

## 14. Guided Tutorials and Workshops

Not every skill sticks from reading docs alone. Some workflows benefit from workshops or pairing.

### 14.1. Workshop Goals

- Understand the developer journey.
- Complete a task with a concrete outcome.
- Practice handling common errors.
- See policy/ownership defaults firsthand.
- Know where to find docs afterward.

### 14.2. Workshop Structure

1. Context and use case.
2. Brief live demo.
3. Developers run the quickstart themselves.
4. Trigger one controlled error.
5. Locate logs/status/support.
6. Q&A and feedback.
7. Next steps.

### 14.3. Hands-On Environment

Use sandboxes with quotas/TTLs, synthetic data, and restricted permissions. Give participants separate namespaces or test tenants when isolation is needed.

### 14.4. Workshop Facilitator Guide

Equip facilitators with:
- Prerequisites.
- Timing.
- Expected outputs.
- Common blockers.
- Demo reset steps.
- Support escalation.
- Cleanup steps.
- Feedback collection.

### 14.5. Recordings Do Not Replace Docs

Videos illustrate flows nicely yet rot quickly as UIs evolve. Pair recordings with transcripts, timestamps, canonical docs, and release/version context.

### 14.6. Train the Trainer

Champions or team leads can coach peers. Provide facilitator kits and updates so they do not fork separate copies of guides.

## 15. Embedding Docs Where Developers Work

Effective docs appear right at the point of need inside the portal, catalog, CLI, and workflows.

### 15.1. Portal Context Links

Template pages should link to:
- Service creation tutorial.
- Required inputs/reference.
- Supported runtime versions.
- Policy/approval explanations.
- Troubleshooting.
- Example repository.
- Owner/support.

### 15.2. Inline Help

Explain tricky fields directly beside inputs—for instance, linking "Owner team" to instructions on finding team IDs and why owners matter for incidents/costs. Avoid stuffing full documentation into oversized tooltips.

### 15.3. CLI Help

Help commands should show flags, defaults, examples, and doc links. Error outputs should link by error code or support reference.

### 15.4. Catalog Integration

Service catalog entries can surface quickstarts, runbooks, ownership guides, lifecycle guides, and docs health. Links must be checked automatically to catch broken URLs.

### 15.5. Workflow Contextual Guidance

When provisioning fails, the portal can link directly to the matching troubleshooting entry by error code. While approvals sit pending, show the approver, expected next action, and policy link.

### 15.6. Single Source, Many Surfaces

Generate portal pages, CLI docs, and static sites from canonical docs where possible. Avoid copy-pasting content across surfaces.

## 16. Docs-as-Code and Contribution Workflows

Managing documentation like code brings version history, review, automated tests, and release discipline. That matters especially for IDPs because docs track APIs, templates, policies, and tool versions tightly.

### 16.1. Colocate Docs with Code When Tightly Coupled

Quickstarts, API references, template instructions, and examples can live alongside code or in a dedicated docs repo. Choose based on ownership and release cadence. When APIs shift frequently, colocated docs help reviewers spot doc impacts inside the same pull request.

### 16.2. Pull Request Workflow

Documentation PRs should include:
- Problem or user question addressed.
- Affected pages and personas.
- Updated screenshots/examples if applicable.
- Owner review.
- Link to implementation/release when relevant.
- Validation results.
- Migration/deprecation notes if breaking.

### 16.3. Risk-Based Reviews

- Typos/link fixes: lightweight review.
- Quickstarts/CLI commands: technical owner review.
- Security/access instructions: security owner review.
- Production runbooks: service/platform operations review.
- API/schema references: API owner review.
- Policy guidance: policy owner review.

### 16.4. Automated Checks

CI pipelines can run:
- Markdown linting.
- Link checkers.
- Spell/style checks.
- YAML/JSON schema validation.
- Code block language checks.
- Example repository tests.
- OpenAPI/reference generation.
- Screenshot/link checks where tooling permits.
- Required metadata validation.

### 16.5. Pre-Publish Previews

Pull request previews let reviewers and design partners verify navigation, formatting, code snippets, and cross-links before merging.

### 16.6. Releasing Docs Alongside the Platform

Whenever a release modifies APIs, templates, CLIs, or error codes, include doc updates in the release checklist. A breaking change lacking a migration guide or deprecation notice is not ready to ship.

## 17. Documentation Versioning and Compatibility

Developers may run differing CLI, template, or API versions. Docs must make clear which guidance applies.

### 17.1. Version Context

Each page can declare:
- Platform release/channel.
- API version.
- CLI version.
- Template version.
- Runtime/provider version.
- Last validated date.

Do not duplicate every page for every release when behavior has not changed. Version pages only when instructions or semantics genuinely diverge.

### 17.2. Current vs. Previous Versions

Keep current docs as the default while supporting older versions within published compatibility windows. Links must clarify which version a page targets so developers do not run new commands on old CLIs.

### 17.3. Deprecation Notices

A deprecation notice must state:
- Deprecated feature/command/template.
- Version where deprecation starts.
- Planned end-of-support date.
- Replacement path.
- Migration steps.
- Exception/support contact.

### 17.4. Breaking Changes

When API fields, CLI flags, or template schemas change:
- Update references.
- Update examples.
- Update quickstarts if affected.
- Add migration guides.
- Update troubleshooting.
- Test old/new behavior across the compatibility window.
- Notify affected users.

### 17.5. Avoiding Version Drift

Never label docs "latest" while CI tests only one pinned version. State supported ranges and show how to check local versions.

## 18. Documentation Ownership and Lifecycle

Docs do not update themselves. Every page needs an owner empowered to verify behavior.

### 18.1. Documentation Owner

Accountable for:
- Accuracy and completeness.
- Version compatibility.
- Review cadence.
- Broken links.
- Example validity.
- User feedback.
- Deprecation/archiving.

### 18.2. Technical Owner vs. Editorial Owner

The technical owner verifies behavior, APIs, and commands. The editorial owner maintains structure, clarity, terminology, and consistency. One person can fill both roles on small pages, provided responsibilities remain clear.

### 18.3. Review Triggers

Do not rely strictly on calendar reviews. Trigger reviews whenever:
- APIs/CLIs/templates change.
- Policies or approval flows shift.
- Provider integrations change.
- New error codes appear.
- Incidents reveal inaccurate docs.
- Teams/owners/support channels change.
- Tools are deprecated.
- Repeated user feedback points to gaps.

### 18.4. Freshness Metadata

Display owner, last reviewed date, and applicable versions. An older review date does not automatically mean content is wrong, yet surfacing it prevents false confidence.

### 18.5. Archive Instead of Erasing History

Older pages may still matter for audits or legacy-version users. Mark them archived/deprecated, link to replacements, and block them from surfacing as current guidance.

### 18.6. Documentation Lifecycle

~~~mermaid
flowchart TD
    Change["Platform/API/template change"] --> Impact["Identify affected docs and examples"]
    Impact --> Owner["Assign documentation and technical owners"]
    Owner --> Edit["Update canonical source"]
    Edit --> Review["Review behavior, clarity and security"]
    Review --> Test["Run link, schema and example tests"]
    Test --> Pass{"Validation passes?"}
    Pass -->|No| Edit
    Pass -->|Yes| Publish["Publish with version and review metadata"]
    Publish --> Monitor["Collect search, support and task feedback"]
    Monitor --> ReviewDue{"New change or review trigger?"}
    ReviewDue -->|Yes| Impact
    ReviewDue -->|No| Archive["Deprecate/archive when lifecycle ends"]
~~~

## 19. Writing Style, Accessibility, and Localization

Documentation must remain readable for people with varied backgrounds and working setups.

### 19.1. Task-Oriented, Concise, Active Prose

- Use concrete verbs.
- Keep one primary action per step.
- Expand acronyms on first use.
- Avoid internal jargon developers do not need.
- State expected results and next actions.
- Keep terminology identical across portal, CLI, and docs.

### 19.2. Headings and Scannability

Write headings as questions or tasks. Use lists for steps and checklists, tables for comparisons, and code blocks for commands/configs. Avoid endless walls of unbroken paragraphs.

### 19.3. Accessibility

- Never convey status solely through color.
- Add alt text or descriptions to images/diagrams.
- Follow proper heading hierarchy.
- Write meaningful link text instead of "click here."
- Specify languages on code blocks.
- Keep table headers clear and widths manageable.
- Provide captions/transcripts for videos.
- Ensure docs work cleanly with keyboards/screen readers where interfaces support them.

### 19.4. Localization

If the platform serves multilingual teams, define a canonical language and translation workflow. Keep technical identifiers, commands, and API fields untranslated while translating prose. Never let translations alter policy or command semantics.

### 19.5. Translation Freshness

Translations need version/source references and sync status. When the canonical source updates, flag translations for review. Never present outdated translations as current guidance.

### 19.6. Inclusive Examples

Use neutral service/team names, synthetic data, and examples free of sensitive info. Avoid assuming every developer uses the same OS, shell, or cloud account.

## 20. Support Model for New IDP Users

Support is part of the product. Developers need to know where to ask, and the platform team needs clear routing to resolve issues in the right place.

### 20.1. Support Tiers

| Tier | Channel/owner | Scope |
| --- | --- | --- |
| Self-service | Docs, portal help, CLI help | Common questions and standard actions |
| Community/team support | Team channels, champions | Shared experience and workflow questions |
| Platform support | Helpdesk/issue queue | APIs, templates, provisioning, access |
| Capability owner | CI, catalog, identity, runtime teams | Failures inside specialized systems |
| Incident/on-call | Incident process | Production impacts or security incidents |

### 20.2. Single Entry Point, Routed to the Right Owner

Use a unified support portal/channel so developers never have to guess which team to ping. Route tickets by service, capability, error code, and severity. Never leave requests in an unowned queue.

### 20.3. Support Boundaries

Clarify:
- Platform team supports the IDP control plane, templates, and integrations.
- Service teams own application code and runtime behavior.
- Shared capability owners support specialized systems.
- Security team handles policy exceptions and security incidents per authority.
- Developers/team leads own service metadata and ownership.

### 20.4. Support Hours and Response Expectations

Publish support hours, severity-based response targets, and on-call escalation. Never promise 24/7 coverage without an established rotation, monitoring, and incident process.

### 20.5. Ticket Template

A support request should collect:
- Service ID/team.
- Journey/operation ID.
- Timestamp and timezone.
- Error code and sanitized message.
- Environment/region.
- Expected vs. actual behavior.
- Recent changes.
- Steps already attempted.
- Impact/severity.
- Links to logs/runbooks where permitted.

Never ask users to paste tokens, secrets, customer payloads, or unsanitized production logs.

## 21. Triage, Escalation, and Incident Handling

Effective support separates how-to questions, product defects, policy denials, and dependency incidents.

### 21.1. Triage Categories

- How-to: guidance or docs gap.
- Access: identity/group/permission.
- Product bug: behavior diverges from contract.
- Provisioning: workflow/provider failure.
- Policy: denial/exception/evidence.
- Dependency: Git, CI, registry, cloud, observability.
- Incident: service/platform impact.
- Feature request: unsupported capability.

### 21.2. Severity

A straightforward model:
- Sev 1: production-wide outage or severe security incident.
- Sev 2: multiple teams or critical journeys blocked without a workaround.
- Sev 3: single team/user impacted with a workaround.
- Sev 4: questions, doc issues, or enhancements.

Severity levels must match organizational incident management; never let routine tickets bypass incident processes.

### 21.3. Escalation Path

~~~mermaid
flowchart TD
    User["Developer needs help"] --> Intake["Single support entry point"]
    Intake --> Classify["Classify type and severity"]
    Classify --> Docs["How-to / documentation"]
    Classify --> Access["Identity and access owner"]
    Classify --> Platform["IDP platform support"]
    Classify --> Capability["Capability/tool owner"]
    Classify --> Incident["Incident commander / on-call"]
    Docs --> Close["Resolution and knowledge update"]
    Access --> Close
    Platform --> Close
    Capability --> Close
    Incident --> Review["Post-incident review"]
    Review --> Close
    Close --> Feedback["Update docs, examples and product backlog"]
~~~

### 21.4. Escalation Context

Handing off tickets must preserve operation IDs, service IDs, correlation IDs, impact, and steps tried. Never make developers repeat their story every time a ticket changes owners.

### 21.5. Incident Communication

Communicate affected capabilities, user impact, workarounds, next updates, and owners. Afterward, update known issues, troubleshooting, and runbooks. If inaccurate docs contributed to the incident, file a corrective action.

### 21.6. Building a Knowledge Base from Support

Recurring questions belong in docs or inline help. However, never dump raw tickets directly into a knowledge base; sanitize, verify, and assign owners first.

## 22. Office Hours, Champions, and Community Support

Not every question requires a formal ticket. Many issues resolve rapidly in office hours or community channels.

### 22.1. Office Hours

Run regular sessions for:
- Golden-path Q&A.
- Pairing on first services.
- Troubleshooting.
- Template/policy reviews.
- Guidance migrating existing workflows.
- Feedback on docs and the portal.

### 22.2. Preparing Office Hours

Publish schedules, scope, pre-submitted question channels, and follow-up handling. Facilitators should log recurring questions and action owners.

### 22.3. Developer Champions

Champions are experienced users supporting their teams and sharing patterns. Equip them with:
- Champion guides.
- Demo scripts.
- FAQs.
- Known issues.
- Escalation paths.
- Release update notes.

Champions do not replace platform support or on-call rotations.

### 22.4. Community Channels

Define which questions belong in the channel, expected response times, rules against sharing secrets, and how to convert issues into tickets/incidents. Pin canonical docs rather than letting authoritative answers remain buried in chat history.

### 22.5. Measuring Community Load

Track recurring questions, response times, resolutions, and ticket conversion rates. If champions keep fixing the same error repeatedly, fix the product or docs.

## 23. Support Runbooks and Internal Readiness

Support staff must understand how the platform operates before developers enter the pilot.

### 23.1. Internal Runbook

- Architecture and dependency map.
- Operation lifecycles/state transitions.
- Common errors.
- API/adapter health.
- Queue/provider diagnostics.
- Identity and access troubleshooting.
- Partial resource cleanup.
- Reconciliation.
- Rollback/recovery.
- Incident escalation.
- Developer communication templates.

### 23.2. Support Rehearsals

Before rollout:
- Simulate permission denied.
- Simulate quota exhaustion.
- Simulate provider timeouts.
- Trace operations by correlation ID.
- Practice safe retries/cancellations.
- Run through escalations.
- Update known issues.
- Confirm responders understand support boundaries.

### 23.3. Knowledge Transfer

When capability owners change, hand over runbooks, dashboards, credential ownership, open incidents, known issues, and doc ownership. Dropping links in chat does not constitute handover.

### 23.4. Support Capacity

Estimate ticket volumes, expected pilot cohorts, office-hour demand, and incident coverage. If the platform team lacks capacity, shrink rollout waves or raise self-service readiness before expanding.

## 24. Metrics for Evaluating Onboarding and Documentation

Measure whether developers find, understand, and apply docs to finish tasks—not just page views.

### 24.1. Onboarding Outcome Metrics

| Metric | Suggested definition | What to learn |
| --- | --- | --- |
| Time-to-first-success | From eligible/start to first outcome meeting definition of done | Do newcomers get value quickly? |
| Quickstart completion | Completers / starters | Is the guide executable? |
| First-time success | Tasks finished without retry/support | Are defaults and docs clear? |
| Drop-off by step | Where users stop | Where does friction sit? |
| Repeat usage | Users returning to the journey | Is there real value? |
| Self-service completion | Completed without manual intervention | Is dependency reduced? |

### 24.2. Documentation Quality Metrics

- Search success rate.
- Zero-result search rate.
- Time to locate answers.
- Broken link rate.
- Docs freshness/owner coverage.
- Example test pass rate.
- Tutorial task success.
- Feedback/issue rate per page.
- Version mismatch incidents.
- Pages marked stale/deprecated.

### 24.3. Support Metrics

- Tickets per successful journey.
- First response/resolution time.
- Reopen rate.
- Escalation rate.
- Self-service deflection (measured carefully).
- Repeat issue rate.
- Office-hour questions by category.
- Support load per capability owner.

### 24.4. Guardrail Metrics

- Security incidents caused by instructions/examples.
- Destructive command mistakes.
- Secrets exposed in docs/tickets.
- Resource costs from sample environments.
- Inaccurate policy guidance.
- Production incidents linked to stale runbooks.
- On-call load exceeding capacity.

### 24.5. Avoid Vanity Metrics

Page views, downloads, and workshop headcount track activity, not user success. Pair analytics with task observation and user feedback.

### 24.6. Cohort Analysis

Segment by persona, team maturity, OS/shell, runtime, and first-time vs. repeat user. A quickstart that clicks for platform engineers may still trip up newly hired application developers.

## 25. Feedback Loops and Continuous Improvement

Onboarding assets must evolve based on actual behavior and recurring questions.

### 25.1. Collecting Feedback at the Right Moment

- Upon completing a quickstart.
- When a step fails.
- When search returns zero results.
- After resolving a support ticket.
- After office hours.
- After deploying/operating a service for the first time.

### 25.2. Feedback Record

Capture:
- Persona/cohort.
- Page/example/version.
- Task and step.
- Expected vs. actual.
- Confusion/error.
- Impact/frequency.
- Sanitized evidence.
- Owner and disposition.

### 25.3. Prioritization

Prioritize:
1. Inaccurate content causing security/production risk.
2. Guidance blocking first success.
3. Broken examples/commands.
4. Recurring error/troubleshooting gaps.
5. Discoverability/accessibility.
6. Editorial polish.

### 25.4. Close the Loop

Notify submitters when issues are fixed, limitations documented, or items added to roadmaps. Submitters need to see outcomes, not necessarily get every suggestion accepted.

### 25.5. Documentation Debt

Track docs debt like technical debt: owner, severity, affected versions, due date, and risk. Never leave deprecated pages or broken examples around indefinitely.

## 26. Case Study: Onboarding New Developers onto a Service Creation Golden Path

### 26.1. Context

Northstar Retail rolled out an IDP with a portal, catalog, service templates, provisioning API, and Kubernetes staging. Previously, new developers asked colleagues to locate sample repos, request namespaces, configure CI, and find dashboards.

The platform team aims to onboard a new cohort of 12 developers across four teams within two weeks.

### 26.2. Preparing Assets

- Landing page explaining capabilities and eligibility.
- HTTP service creation quickstart.
- Example repository with CI, health checks, ownership, and telemetry.
- CLI/API reference.
- Error-code-indexed troubleshooting.
- Team ownership/access guide.
- Runbook and support channel.
- Workshop facilitator guide.
- Known issues/status page.

### 26.3. Onboarding Flow

~~~mermaid
flowchart TD
    Invite["Invite eligible developer"] --> Access["Verify SSO, team and permissions"]
    Access --> Learn["Read start-here and prerequisites"]
    Learn --> Quickstart["Follow service creation quickstart"]
    Quickstart --> Example["Build and deploy sample service"]
    Example --> Verify["Verify endpoint, logs, metrics and owner"]
    Verify --> Operate["Read operate and lifecycle guide"]
    Operate --> Support["Know troubleshooting and support path"]
    Support --> Feedback["Submit feedback and complete onboarding"]
~~~

### 26.4. Support Setup

- 45-minute kickoff session.
- Optional pairing for first run.
- Office hours twice weekly.
- One shared support queue.
- Daily triage during pilot.
- One champion per team.
- Stop condition if access or provisioning introduces security risk.

### 26.5. Illustrative Results

After two weeks:
- 10/12 developers completed their first service deployment.
- 8 finished independently without pairing.
- Most questions centered on team access and quotas.
- One quickstart command diverged from the current CLI release.
- The example repository lacked cleanup instructions.
- Support noticed the quota error code lacked a troubleshooting page.

These numbers merely illustrate how to analyze; real outcomes must draw from cohort telemetry and support logs.

### 26.6. Improvements Made

- Added a preflight access checker.
- Pinned the CLI version in the quickstart.
- Added cleanup and cost notes to the example.
- Wrote quota troubleshooting docs.
- Updated inline help for team selection.
- Retested the quickstart in a clean environment prior to the next wave.

### 26.7. Lessons

Successful onboarding aligns access, docs, examples, and support. A great quickstart cannot compensate for missing permissions; attentive support should never become a crutch masking missing docs or confusing workflows.

## 27. Exercise: Designing an IDP Onboarding Kit

**Context:** An IDP supports three golden paths: creating an HTTP service, spinning up preview environments, and onboarding existing services. Portal docs are scattered, example repos lack automated tests, and support questions scatter across multiple chat channels.

### 27.1. Tasks

1. Define personas and first meaningful outcomes.
2. Design information architecture and a landing page.
3. Map tutorials/how-to guides/references/explanations to needs.
4. Outline a service creation quickstart.
5. Design an example repository and version pinning.
6. Define prerequisites and preflight checks.
7. Write troubleshooting entries for permissions, quotas, and provider timeouts.
8. Establish a docs-as-code workflow and review rules.
9. Define documentation owners and review triggers.
10. Design support tiers, intake, triage, and escalation.
11. Draft an office-hours/champion plan.
12. Define onboarding, docs, support, and guardrail metrics.
13. Design a workshop and feedback loop.
14. Establish readiness gates ahead of wave rollouts.

### 27.2. Solution Guidance

- Start from developer tasks rather than forcing platform-architecture reading upfront.
- Include expected outputs and verification in quickstarts.
- Run automated tests on examples in clean environments.
- Give every page an owner, version context, and last-reviewed metadata.
- Set clear routing and escalation on support channels.
- Measure task success, repeat usage, and support load rather than page views alone.
- Retest docs after every API/CLI/template change.

## 28. Game Day: Developer Unable to Complete the Quickstart

### 28.1. Hypothesis

"A new developer can work through the quickstart independently, pinpoint where they are blocked, and furnish enough evidence for support to resolve it without sharing secrets or having someone else perform actions for them."

### 28.2. Preparation

- A developer unfamiliar with the IDP or someone acting the newcomer persona.
- Valid test account and team membership.
- Published quickstart/version.
- Example repository and staging environment.
- Support queue, correlation IDs, and runbook.
- One controlled error such as quota exceeded or permission denied.

### 28.3. Steps

1. Ask the developer to locate the landing page without sending a direct link.
2. Have them identify prerequisites themselves.
3. Run preflight checks and start the quickstart.
4. Inject the selected test error.
5. Watch the developer look up status/error guidance.
6. Check whether docs explain retryability and next actions.
7. Submit a support request using the ticket template.
8. Verify the ticket includes service/operation IDs with zero secrets.
9. Support triages and routes to the right owner.
10. Fix the blocker or apply an approved workaround.
11. Complete first deployment and verification.
12. Locate endpoint, logs, metrics, and runbook.
13. Clean up sample resources.
14. Gather feedback and measure time-to-first-success.
15. Update docs/examples for any discovered gaps.

### 28.4. Passing Criteria

| What to prove | Evidence |
| --- | --- |
| Discoverability | Developer locates the right landing page |
| Clarity | Understands prerequisites and steps |
| Reproducibility | Example runs in a clean environment |
| Verification | Knows how to confirm the outcome |
| Troubleshooting | Identifies cause and next action |
| Supportability | Ticket has adequate evidence and routes properly |
| Security | Zero leaked secrets or overly broad permissions |
| Operability | Endpoint/logs/runbook discoverable |
| Cleanup | Test resources disposed properly |
| Learning loop | Feedback assigned owners and docs updated |

## 29. Anti-Patterns When Preparing Onboarding Assets

### 29.1. One Giant Page for Every Persona

Overwhelms newcomers and slows expert lookups. **Split learning paths by role and task**.

### 29.2. Command-Only Quickstarts

Developers lack prerequisites, expected outputs, or cleanup steps. **Give every step verification and next actions**.

### 29.3. Untested Examples

Stale snippets waste time and generate tickets. **Test examples in CI and clean environments**.

### 29.4. Ownerless Documentation

Nobody maintains pages when APIs evolve. **Assign technical owners and review triggers**.

### 29.5. Multiple Canonical Sources

Portal, wiki, and repos diverge. **Designate one source of truth**.

### 29.6. Using Page Views as Adoption

Traffic never proves first success. **Track task completion, repeat usage, and support demand**.

### 29.7. Support Living Solely in Private Chats

Answers are unsearchable and lack escalation. **Use owned intake queues and turn recurring questions into docs**.

### 29.8. Confusing Questions with Incidents

Production impact gets treated like a routine ticket. **Triage severity and follow incident processes**.

### 29.9. Office Hours Without Follow-Up

Verbal answers vanish afterward. **Log actions, assign owners, and update knowledge bases**.

### 29.10. Docs Lagging Behind Releases

Commands/APIs change while old guides stay live. **Make docs part of the release checklist**.

### 29.11. Videos Replacing References

Videos are hard to search and rot quickly. **Pair with transcripts and canonical written docs**.

### 29.12. Training Masking Usability Defects

Developers succeed only with hand-holding. **Observe unguided self-service tasks after training**.

### 29.13. Examples Without Cleanup

Sample resources accrue costs and leave orphans. **Define TTLs, cleanup owners, and verification**.

### 29.14. Overpromising Support Coverage

Advertising 24/7 support without an on-call rotation. **Commit only to realistic capacity and incident models**.

## 30. Checklist Before Opening Onboarding to a New Cohort

1. Are personas and first meaningful outcomes clear?
2. Are eligibility and access prerequisites accurate?
3. Does the landing page provide task-based entry points?
4. Are tutorials/how-to guides/references/explanations separated?
5. Do quickstarts include expected outputs and verification?
6. Has completion time been measured realistically?
7. Do examples match template/API versions?
8. Do examples run cleanly in fresh environments?
9. Do commands note side effects and required permissions?
10. Are secrets and production identifiers absent?
11. Are cleanup/TTL/costs documented?
12. Does troubleshooting list symptoms/error codes/next actions?
13. Do docs include owners and last-reviewed/version metadata?
14. Have search, navigation, and links been checked?
15. Have accessibility and localization needs been reviewed?
16. Do portal/CLI/catalog link to canonical docs?
17. Do support intake and ticket templates work?
18. Are triage/severity/escalation clear?
19. Do office hours/champions have owners?
20. Have support runbooks been rehearsed?
21. Are telemetry and feedback collection live?
22. Are guardrails and stop conditions clear?
23. Are cohort size and support capacity aligned?
24. Are known issues and status pages updated?
25. Are docs/examples included in release checklists?

## 31. Post-Rollout Onboarding Maintenance Checklist

1. Do API/CLI/template changes trigger doc reviews?
2. Are broken links and stale pages detected?
3. Do example CI pipelines stay green?
4. Are quickstarts retested on schedule?
5. Are recurring support questions turned into docs?
6. Do error codes and troubleshooting remain aligned?
7. Are owners and support channels still active?
8. Is deprecated guidance flagged clearly?
9. Is version compatibility published?
10. Do translations keep pace with canonical sources?
11. Do office-hour feedback items receive dispositions?
12. Does docs debt have owners and due dates?
13. Are onboarding outcomes segmented by cohort?
14. Is time-to-first-success improving?
15. Is support load dropping while guardrails hold?
16. Are first-time success and repeat usage measured?
17. Are incidents tied to docs/examples reviewed?
18. Do upcoming learning paths and capabilities have guides?

## 32. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, onboarding is core to developer experience and must be engineered as an outcome-driven journey. New developers need clear entry points, eligibility clarity, access readiness, guided quickstarts, verification, operational visibility, and accessible support when errors hit. Docs should organize around tasks and personas; tutorials, how-to guides, references, and explanations each serve distinct roles; examples must run cleanly with pinned versions, verification, and cleanup.

A sustainable enablement system spans **information architecture → learning paths → quickstarts and how-to guides → runnable examples → contextual help → troubleshooting → support intake/triage/escalation → feedback and metrics → doc maintenance**. Docs-as-code, clear owners, review triggers, and release checklists keep instructions synced with APIs, CLIs, templates, and policies. Support models require boundaries, response expectations, rehearsed runbooks, and capacity; office hours and champions reinforce self-service rather than substituting for it.

Success is not measured by pages published or workshop attendance. Success is developers finding answers, completing their first real job independently, understanding status and recovery, and reducing support toil for the platform team without compromising security, reliability, or cost guardrails. When documentation, examples, and support are tested and maintained as part of the product, an IDP onboards newcomers consistently and scales adoption without relying on tribal knowledge.
