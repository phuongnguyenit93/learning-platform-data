# Maintaining Documentation, Examples, and Contact Information with Clear Owners

> **Chapter:** Operating Model  
> **Module context:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — designing an Internal Developer Platform as an internal product that enables developers to self-create services, provision resources, and deploy through standard paths. The IDP combines a service catalog, templates, self-service APIs, guardrails, platform operations, and developer experience measurement.  
> **Focus:** Establishing ownership and lifecycle management for documentation, technical examples, and contact information; ensuring content is accurate, verifiable, aligned with service versions, and directs developers to the right support group throughout the platform capability lifecycle.  
> **Convention:** Group names, review deadlines, URLs, contact aliases, and figures in this lesson are illustrative examples. Organizations must replace them with actual data sources and rules; never place personal details or secrets in broadly accessible internal documentation.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why documentation, examples, and contact information are operational assets of an Internal Developer Platform.
2. Distinguish content owners, technical reviewers, maintainers, publishers, and service/support owners.
3. Build an inventory of docs, tutorials, runbooks, templates, code samples, API references, and contact records.
4. Assign accountable owners along product, capability, integration, and service boundaries.
5. Identify authoritative sources for owner, support route, version, SLO, and lifecycle metadata.
6. Design information architecture so developers find guidance by task and service.
7. Manage versioning, compatibility, and deprecation of documentation alongside releases.
8. Maintain examples as executable assets with tests, pinned dependencies, and expected outputs.
9. Integrate docs validation, link checks, snippet tests, and metadata checks into CI.
10. Build a contact directory using group aliases/on-call routes and escalations instead of personal dependencies.
11. Establish review cadences, freshness signals, and update triggers.
12. Manage content when services change owners, APIs, policies, or retire.
13. Ensure content is accessible, well-structured, searchable, and appropriately localized.
14. Handle stale, conflicting, orphaned, or sensitive content.
15. Measure documentation quality, example reliability, contact accuracy, and developer self-service success.
16. Apply the operating model to a case study of a database capability with outdated docs and contacts.
17. Build a checklist to maintain knowledge assets throughout the IDP lifecycle.

## 1. Why Do Documentation, Examples, and Contacts Need Owners?

A developer can scaffold a service using a template, provision a database through a self-service API, and deploy via a pipeline. When an error occurs, they open a troubleshooting guide, run a code sample, and look up a contact in the service catalog. If the docs describe an older API version, the sample no longer builds, or the contact route points to someone who changed teams, developers lose time and may trigger secondary incidents.

These assets directly impact:
- Self-service capability.
- Onboarding speed.
- Configuration correctness.
- Security and compliance.
- Support ticket volume.
- Incident detection and recovery times.
- Developer trust in the platform.

### 1.1. Documentation Is Part of the Service Contract

A platform capability is more than APIs and backends. Consumers also need to know:
- What the capability does and does not do.
- Supported versions/configurations.
- Inputs, outputs, and limits.
- How to use it safely.
- Failure modes and remediation.
- SLOs/support hours.
- Owner and escalation routes.
- Migration/deprecation policies.

If documented contracts diverge from real behavior, consumers will design against incorrect assumptions.

### 1.2. Technical Examples Are Also Products

Code samples get copied into production. A flawed example for retries, secret handling, or IAM permissions can trigger outages or security exposures. Examples therefore require:
- Owners.
- Versions/dependencies.
- Tests.
- Expected results.
- Supported scopes.
- Review dates.
- Migration paths.

### 1.3. Contact Information Is Operational Metadata

A contact record must answer:
- Who owns the service/capability?
- Who handles support requests?
- Who is on-call for production?
- Who holds decision authority?
- Who handles security incidents?
- Where does escalation go if the primary owner does not respond?

Contact information should live alongside the service catalog and ownership registry—not solely on an isolated wiki page.

### 1.4. Without Owners, Content Goes Stale

A doc page does not automatically know when an API changes. A sample does not know when a library hits end-of-life. A contact page does not know when a team changes its on-call alias. An accountable person, update triggers, and verification mechanisms are required.

## 2. Distinguishing Types of Knowledge Assets

| Asset type | Example | Consumers use it to |
| --- | --- | --- |
| Product documentation | IDP overview, onboarding, roadmap | Understand the product and get started |
| Capability documentation | Database provisioning guide | Use a capability |
| API reference | OpenAPI, schemas, error codes | Integrate programmatically |
| Tutorial/how-to | Create a service, deploy a workload | Complete a specific task |
| Runbook | Portal outage, database restore | Operate and handle incidents |
| Troubleshooting | DNS failure, permission denied | Diagnose errors |
| Example/sample | Terraform, YAML, application skeletons | Learn and reuse |
| Template documentation | Inputs, generated files, upgrades | Scaffold compliant projects |
| Policy guidance | Guardrails, exceptions, remediation | Understand and comply with policies |
| Contact/support directory | Owners, on-call, escalation | Reach the right support group |
| Architecture decision record | ADR/RFC decisions | Understand rationale and constraints |
| Release/deprecation notes | Changelogs, migration guides | Upgrade safely |

### 2.1. Docs vs. Runbooks

- Documentation guides consumers in understanding and using a service.
- Runbooks guide operators through specific actions during incidents or routine operations.

One page may link to both, but do not mix general usage guides with high-privilege production operations without distinguishing audiences and authorization.

### 2.2. Examples vs. Templates

- Examples illustrate a pattern or small task.
- Templates generate project/workload scaffolding used as a starting point.
- Templates require stricter lifecycle, compatibility, and migration policies than simple snippets.

### 2.3. Contact Records vs. Ownership Records

Ownership records define accountable owners/decision authorities. Contact records supply channels to reach owners/support groups. Contacts must reference stable team/group aliases and never replace ownership metadata.

## 3. Building a Documentation Ownership Model

### 3.1. Roles

| Role | Responsibility |
| --- | --- |
| Content owner | Accountable for content accuracy and consumer fit |
| Technical reviewer | Verifies technical accuracy, APIs, configs, and examples |
| Maintainer | Maintains files/repositories, handles issues and updates |
| Publisher | Manages publishing, navigation, and releases |
| Product owner | Prioritizes documentation against product outcomes |
| Capability owner | Ensures capability docs match contracts |
| Integration owner | Maintains integration guides and provider compatibility |
| Service/support owner | Maintains runbooks, contacts, and escalation |
| Security/data reviewer | Checks sensitive content, policies, and data handling |
| Localization reviewer | Reviews language and localized terminology |

One person may hold multiple roles, provided accountability remains clear.

### 3.2. What Is the Content Owner Responsible For?

- Does content match current behavior?
- Are audience and prerequisites clear?
- Do examples run successfully?
- Are links and references still valid?
- Are version/support scopes stated?
- Are contact routes accurate?
- Are migration/deprecation notices needed?
- Is content free of secrets or inappropriate data?
- Are review dates and owner metadata kept current?

### 3.3. Ownership by Service Boundary

| Content | Primary owner | Typical reviewers |
| --- | --- | --- |
| IDP onboarding | Platform product/docs owner | Developer representatives |
| Service catalog guide | Catalog capability owner | Application consumers |
| Database provisioning docs | Database capability owner | Data infrastructure/security |
| Cloud provider adapter guide | Integration owner | Provider/infrastructure owner |
| Kubernetes deployment docs | Runtime/deployment capability owner | Application/SRE |
| IAM/secrets guide | Identity capability owner | Security |
| Application runbook | Application service owner | SRE/operations |
| Shared network runbook | Network service owner | Security/platform |
| API reference | API/system owner | Integration consumers |
| Template sample | Template maintainer | Consumer team and security |

### 3.4. One Document Can Have Multiple Reviewers but One Accountable Owner

Never list "Platform/Infra/Security" as a shared owner if nobody is accountable for updates. Assign one content owner and list reviewer groups separately.

## 4. Content Inventory and Ownership Registry

### 4.1. Inventory Fields

Every knowledge asset should record:
- Unique content ID.
- Title/type.
- Product/capability/service ID.
- Audience/persona.
- Content owner/team.
- Technical reviewer.
- Maintainer/repository.
- Related service/API/template version.
- Lifecycle state.
- Published location.
- Support/contact reference.
- Last reviewed date.
- Next review date or review trigger.
- Sensitivity/classification.
- Dependencies/related docs.

### 4.2. Content Lifecycle States

| State | Meaning |
| --- | --- |
| `DRAFT` | In progress, not yet official guidance |
| `REVIEW` | Awaiting technical/content review |
| `PUBLISHED` | Published and supported |
| `NEEDS_UPDATE` | Trigger indicates content may be stale |
| `DEPRECATED` | No longer recommended; replacement/migration exists |
| `ARCHIVED` | Retained for historical reference, not for current tasks |
| `RETIRED` | Removed from navigation/active support |

### 4.3. Sample Registry Entry

~~~yaml
apiVersion: platform.example.org/v1
kind: KnowledgeAsset
metadata:
  contentId: postgres-provisioning-guide
spec:
  title: "Provision a production PostgreSQL database"
  type: capability-guide
  serviceId: postgres-self-service
  owner:
    team: data-platform-capability
    group: data-platform-docs
  reviewers:
    - data-infrastructure
    - security-engineering
  audience:
    - application-developers
    - service-owners
  supportedVersions:
    - "v2"
  lifecycle:
    state: published
    lastReviewed: "2026-12-01"
    reviewTrigger:
      - api-contract-change
      - policy-change
      - provider-version-change
  contactRef: data-platform-support
~~~

This is an illustrative schema. A real registry must validate team/group references, lifecycle values, dates, and service IDs. Never store personal phone numbers or secrets in metadata.

### 4.4. The Registry Must Link to the Catalog

When developers open a service/capability detail view, they should access:
- Getting started.
- API reference.
- Examples.
- Troubleshooting.
- Role-appropriate runbooks.
- Support routes.
- Owners.
- Supported versions.
- Status/maintenance.
- Deprecation/migration notices.

Do not force developers to search across disconnected wikis.

## 5. Selecting Authoritative Sources and Avoiding Conflicting Content

### 5.1. Every Piece of Data Needs One Authoritative Source

For example:
- Service owners come from the ownership registry.
- On-call aliases come from the team directory/on-call system.
- API schemas come from source repositories/specs.
- Supported template versions come from the template catalog.
- SLOs/status come from the service status source.
- Policy behavior comes from versioned policy repositories.
- Provider support levels come from service contracts.

Docs may display summaries, but should link or sync from the authoritative source rather than copying manually.

### 5.2. Source-of-Truth Matrix

| Information | Authoritative source | Documentation behavior |
| --- | --- | --- |
| Service owner | Ownership registry/catalog | Render/link |
| On-call route | On-call/team directory | Reference stable group alias |
| API schema | API repository/OpenAPI | Generate reference where possible |
| Template version | Template catalog/release tags | Display supported versions |
| Policy rules | Policy-as-code repository | Explain intent and remediation |
| SLO/status | Monitoring/status system | Link live status |
| Provider lifecycle | Provider contracts/release notices | Summarize with source |
| Data retention | Data governance records | Link approved policy |
| Support hours | Support profile/service catalog | Render from maintained records |

### 5.3. Avoid Creating Two Sources That Can Drift

If docs list one contact, the portal lists another, and the on-call tool uses a third alias, developers do not know which to trust. Prefer:
- Storing metadata once.
- Publishing/rendering in multiple places.
- Validating against stale references.
- Showing source and last-updated timestamps.
- Assigning an owner for sync integrations.

### 5.4. Summaries Still Require Review

Automatically rendering metadata does not guarantee the surrounding prose is accurate. Owners must still review instructions, rationale, examples, and caveats.

## 6. Information Architecture and Discoverability

### 6.1. Organize Around Developer Tasks

Developers typically search for:
- How do I start a service?
- How do I provision a database?
- Why did my deployment fail?
- Which permissions do I need?
- Where do I find the owner?
- How do I upgrade a template?
- Who takes incidents?
- How do I decommission a resource?

Information architecture should prioritize tasks, capabilities, and lifecycles rather than mirroring teams or repositories.

### 6.2. Suggested Navigation

- Start here / onboarding.
- Build a service.
- Provision resources.
- Configure identity and secrets.
- Build and deploy.
- Operate and observe.
- Security and policy.
- Troubleshooting.
- Service catalog.
- Support and contacts.
- Release notes/migrations.
- Architecture decisions.

### 6.3. Metadata Supporting Search

- Service/capability ID.
- Runtime/language.
- Environment.
- Task/action.
- Error code.
- Version.
- Audience.
- Owner.
- Lifecycle state.
- Tags/synonyms.

### 6.4. Search Quality

Measure:
- Search success rate.
- Query refinements.
- No-result searches.
- Click-through to helpful pages.
- Time to find answers.
- Search-to-ticket conversion.
- Outdated result clicks.

Do not measure page views alone. High views on a page can mean developers keep hitting errors or cannot find answers.

## 7. Writing Usable Documentation

### 7.1. Each Page Must State Audience and Task

A solid page states:
- Who is it for?
- Which task does it solve?
- Prerequisites?
- Required permissions?
- Supported environments/versions?
- Expected results?
- Failure/rollback handling?
- Support route?

### 7.2. Tutorial Structure

1. Purpose/outcome.
2. Prerequisites.
3. Required permissions.
4. Steps.
5. Example input.
6. Expected output.
7. Validation.
8. Troubleshooting.
9. Cleanup/rollback.
10. Related docs/support.

### 7.3. Reference Structure

- Scope.
- API/resource model.
- Inputs/outputs.
- Defaults.
- Limits/quotas.
- Error codes.
- Authentication/authorization.
- Compatibility.
- Versioning.
- Examples.
- Lifecycle/deprecation.
- Owner/support.

### 7.4. Runbook Structure

- Service and owner.
- Trigger/symptom.
- Impact/severity.
- Preconditions/access.
- Safe diagnostics.
- Decision steps.
- Mitigation/recovery.
- Verification.
- Escalation.
- Communication.
- Post-incident actions.
- Last reviewed.

### 7.5. Action-Oriented Writing

- Use concrete commands.
- Show expected outputs.
- Separate required steps from optional guidance.
- Place warnings beside risky steps.
- Use stable identifiers.
- Avoid unexplained jargon.
- Do not write "contact the platform team" when you can point to a specific support route.

## 8. Examples as Code: Managing Executable Examples

### 8.1. Why Examples Need Testing

An untested code snippet can:
- Use a changed API.
- Reference incompatible dependencies.
- Lack permissions.
- Hardcode secrets.
- Leak uncleaned resources.
- Use unsafe retries.
- Fail on currently supported runtime versions.

Untested examples frequently become sources of production bugs when developers copy them verbatim.

### 8.2. Example Metadata

Every example should capture:
- Example ID.
- Owner/maintainer.
- Language/runtime version.
- Dependency versions.
- Platform/API/template version.
- Prerequisites/permissions.
- Test command.
- Expected output.
- Cleanup command.
- Last validated date.
- Support scope.

### 8.3. Example Repository Structure

~~~text
examples/
  postgres-self-service/
    README.md
    request.yaml
    app/
      connection-example.ts
    tests/
      contract.test.ts
    expected/
      operation-success.json
    metadata.yaml
~~~

This is a suggested structure. Choose a layout suited to your actual repositories and consumer discovery patterns.

### 8.4. Sample Example Metadata

~~~yaml
apiVersion: platform.example.org/v1
kind: Example
metadata:
  id: postgres-node-client
spec:
  ownerTeam: data-platform-capability
  runtime:
    language: node
    version: "22"
  dependencies:
    - name: pg
      version: "pinned-supported-version"
  platform:
    capability: postgres-self-service
    contractVersion: "v2"
  validation:
    command: "npm test"
    expected: "connection smoke test passes"
  cleanup:
    command: "npm run cleanup"
  reviewDate: "2027-03-01"
~~~

### 8.5. Pin Dependencies and Environments

- Pin versions or use lockfiles.
- Avoid floating tags in production-oriented examples.
- Use test containers/sandboxes.
- Document supported runtime matrices.
- Check OS/tool prerequisites.
- Use mock API endpoints or environment variables.
- Never commit real credentials.

### 8.6. Cleanup and Idempotency

Examples creating cloud resources need:
- Clear resource naming.
- TTL/expiry if applicable.
- Cleanup steps.
- Safe retries.
- Cost warnings.
- Least-privilege identities.
- Isolation from out-of-scope resources.

## 9. CI Validation for Docs and Examples

### 9.1. Basic Checks

- Markdown linting/formatting.
- Broken links.
- Spelling/terminology checks.
- YAML/JSON syntax.
- Code block language tags.
- Metadata schema validation.
- Owner/team reference validation.
- Secret scanning.
- API schema consistency.
- Example build/test execution.
- Version compatibility checks.

### 9.2. Risk-Based Checks

- Doc typos: lightweight lint.
- API references: diff/generate from source schemas.
- IAM/secret guides: security reviewer.
- Production runbooks: service owner and operations review.
- Terraform/cloud examples: validate plans in isolated sandboxes.
- Destructive cleanup: test against disposable resources with explicit safeguards.

### 9.3. Sample Pipeline

~~~yaml
name: validate-knowledge-assets
on:
  pull_request:
    paths:
      - "docs/**"
      - "examples/**"
      - "catalog/**"
jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Check markdown
        run: markdownlint-cli2 "docs/**/*.md"
      - name: Check links
        run: linkchecker docs/
      - name: Validate metadata
        run: ./scripts/validate-content-metadata.sh
      - name: Scan for secrets
        run: ./scripts/secret-scan.sh
      - name: Test examples
        run: ./scripts/test-examples.sh
~~~

This is an illustrative pipeline; pin action/tool versions and enforce your organization's runner, network, and credential policies. Never grant production credentials to docs CI.

### 9.4. Flaky Examples

If an example depends on providers/networks:
- Run mock/contract tests on PRs.
- Run integration tests on schedules or release pipelines.
- Document external dependencies.
- Bound retries.
- Separate infrastructure flakes from code failures.
- Never automatically mark an example healthy because tests were skipped.

## 10. Maintaining Contact Information with Clear Owners

### 10.1. Contact Types

- Product owner/contact.
- Capability support group.
- Integration owner.
- Infrastructure service desk.
- Application on-call.
- Security incident route.
- Data/privacy authority.
- Provider escalation owner.
- Architecture/policy review forum.
- Documentation feedback route.

### 10.2. Prefer Group Aliases and Managed Routes

Use:
- Team mailboxes/group aliases.
- Ticket queues.
- On-call schedule aliases.
- Pager/service routes.
- Status pages.
- Restricted security reporting channels.

Avoid listing only individual names, personal phone numbers, or unbacked chat handles. Contacts must keep working when an engineer takes leave, switches teams, or leaves the organization.

### 10.3. Contact Record Fields

- Contact ID.
- Service/capability.
- Contact purpose.
- Owning team.
- Stable group alias/route.
- Support hours/timezone.
- Emergency coverage.
- Escalation route.
- Access restrictions.
- Primary/backup role references.
- Last verified date.
- Next review/trigger.

### 10.4. Sample Contact Directory

~~~yaml
apiVersion: platform.example.org/v1
kind: SupportContact
metadata:
  contactId: data-platform-support
spec:
  serviceId: postgres-self-service
  purpose: standard-support
  owningTeam: data-platform
  route:
    type: ticket-queue
    reference: "data-platform-support"
  hours:
    timezone: "Asia/Ho_Chi_Minh"
    schedule: "business-hours"
  emergency:
    route: "data-platform-oncall"
    coverage: "24x7-for-production-sev1"
  escalation:
    route: "platform-incident-command"
  lastVerified: "2026-12-01"
  reviewTrigger:
    - team-change
    - support-tier-change
    - oncall-rotation-change
~~~

Do not use fictional aliases in production. Replace with verified internal groups/routes.

### 10.5. Contacts Must Match Support Contracts

If the catalog claims 24x7 while the alias only routes to a business-hours queue, the metadata is broken. Contact records must align with:
- Support profiles.
- On-call rotations.
- Service tiers.
- Escalation policies.
- Incident processes.
- Provider support contracts.

## 11. Review Cadence and Freshness Policy

### 11.1. Not All Content Needs the Same Cadence

| Asset | Reference review cadence | Immediate update trigger |
| --- | --- | --- |
| Getting started | 6 months | Onboarding/template flow changes |
| API reference | Every release/contract change | API/schema changes |
| Template guide | Every template release | Defaults/inputs/versions change |
| Examples | Every release or scheduled CI | Dependency/runtime/API changes |
| Production runbooks | 3–6 months | Incident/architecture changes |
| Security guidance | Per security policy, at least periodically | Threats/controls change |
| Support contacts | 1–3 months | Team/on-call/support tier changes |
| Architecture decisions | When assumptions change | New decision supersedes |
| Deprecation guides | Per milestone | Migration deadline/provider notice |

Cadences are suggestions; criticality and rate of change dictate actual schedules.

### 11.2. Review Triggers Matter More Than Fixed Calendars

Update when:
- APIs/schemas change.
- New template versions ship.
- Providers announce deprecations.
- IAM/network/policies change.
- SLOs/support hours change.
- Incidents expose inaccurate runbooks.
- Owners/teams change.
- Contact routes change.
- Runtimes/libraries reach end-of-life.
- Data retention/security requirements change.

### 11.3. Freshness Score

Evaluate by:
- Review within policy window.
- Owner exists.
- Links resolve.
- Versions still supported.
- Example tests pass.
- Contact routes verified.
- No unresolved critical comments.
- Related service state is active.

Never let an aggregate score mask a critical failure. For instance, a broken P1 contact route demands an immediate alert even if everything else scores high.

### 11.4. Stale Content States

- Current: reviewed, version supported.
- Review due: approaching deadline.
- Needs update: change trigger fired.
- Suspected stale: unverified.
- Deprecated: replacement available.
- Archived: historical reference only.

Surface status clearly to consumers; never let stale docs look like current instructions.

## 12. Content Lifecycle from Creation to Retirement

~~~mermaid
flowchart LR
    A["Identify content need"] --> B["Assign owner and audience"]
    B --> C["Draft with authoritative references"]
    C --> D["Technical/content review"]
    D --> E["Validate links, examples and metadata"]
    E --> F["Publish and link from catalog"]
    F --> G["Monitor freshness and feedback"]
    G --> H{"Change trigger or review due?"}
    H -->|No| G
    H -->|Yes| I["Update, deprecate or archive"]
    I --> D
~~~

### 12.1. Create

- Identify consumer task.
- Choose content type.
- Assign owner/reviewer.
- Identify source of truth.
- Choose version/scope.
- Determine sensitivity.

### 12.2. Review and Publish

- Technical review.
- User review if altering journeys.
- Security/privacy review when required.
- Link/example/metadata checks.
- Accessibility/language review.
- Publish and link in the catalog.

### 12.3. Maintain

- Monitor feedback.
- Handle due reviews.
- Update with releases.
- Run examples CI.
- Verify contact routes.
- Link to changes/incidents.

### 12.4. Deprecate/Archive/Retire

- Identify consumers.
- Point clearly to replacements.
- Display warnings and deadlines.
- Update catalog/search.
- Retain historical records if required for audits.
- Remove from active navigation.
- Prevent archived docs from outranking current guides.

## 13. Syncing Docs with Release and Change Management

### 13.1. Documentation Is a Release Deliverable

Release checklists should include:
- API reference.
- Template usage.
- Changelog.
- Migration guide.
- Known issues.
- Support profile.
- Runbooks.
- Contact routes.
- Example compatibility.
- Deprecation notices.

Never release breaking behavior and write docs afterward.

### 13.2. Docs Versioning

Organize via:
- Versioned docs aligned to API/capability releases.
- Latest docs for current versions.
- Archived docs for older versions.
- Migration guides across major versions.

Display which version consumers are viewing to prevent copying `latest` guidance onto older workloads.

### 13.3. Compatibility Matrix

| Platform capability | API version | Template version | Example status |
| --- | --- | --- | --- |
| Database self-service | v2 | db-template v3 | Supported |
| Database self-service | v1 | db-template v2 | Deprecated |
| Deployment workflow | v3 | service-template v4 | Supported |
| Deployment workflow | v2 | service-template v2 | Retired |

This is an illustrative table. Pull versions/statuses from the real release registry.

### 13.4. Release Notes

State:
- What changed.
- Who is affected.
- Required actions.
- New defaults/limits.
- Compatibility.
- Migration steps.
- Support contact.
- Effective/deprecation dates.

## 14. Ownership Handoffs When Teams or Services Change

### 14.1. Handoff Triggers

- Team restructuring.
- Service transfers.
- Capability splits/merges.
- Maintainer departures.
- Vendor/provider changes.
- Product retirements.
- On-call ownership changes.

### 14.2. Handoff Package

- Content inventory.
- Owner/maintainer/reviewer lists.
- Repositories and publishing paths.
- Source-of-truth references.
- Supported versions.
- Open doc issues.
- Examples/tests status.
- Contact/support routes.
- Runbooks/alerts.
- Deprecation dates.
- Sensitive content review.
- Review cadence.
- Outstanding incidents/actions.

### 14.3. Receiving Owner Acceptance

The receiving owner must:
- Confirm scope.
- Hold required access.
- Understand release/versioning processes.
- Accept support obligations.
- Confirm contact routes.
- Have capacity and backups.
- Set the next review date.

Changing an owner field in the catalog alone is not a completed handoff.

### 14.4. When No Receiving Owner Exists Yet

- Mark content/capability as orphaned.
- Assign an interim owner.
- Stop promoting content as current if unverified.
- Assess risk of inaccurate runbooks/contacts.
- Create a deprecation or transfer plan.
- Escalate to product/engineering leadership.

## 15. Content Quality: Accuracy, Clarity, and Accessibility

### 15.1. Accuracy

- Technical reviewers verify commands/configs.
- Version scope is clear.
- Expected outputs are verified.
- Limits/defaults are accurate.
- Security guidance aligns with policy.
- Contact routes are testable.

### 15.2. Clarity

- One page serves a clear purpose.
- Headings describe tasks.
- Steps are ordered.
- Code blocks carry language tags.
- Required vs. optional items are distinguished.
- Error messages are explained.
- Links point to next steps.
- Avoid duplicating authoritative sources unnecessarily.

### 15.3. Accessibility

- Proper heading hierarchy.
- Meaningful link text.
- Never rely on color alone as a signal.
- Diagrams include text explanations.
- Tables have headers.
- Images have alt text.
- Code examples use copyable text.
- Content works on mobile/screen readers if supported by the portal.

### 15.4. Localization

For localized docs (such as Vietnamese docs):
- Keep API/field/command names intact.
- Use consistent terminology.
- Maintain a glossary for technical terms.
- Do not translate resource/enum identifiers.
- Sync versions between translations and the source.
- Flag untranslated sections.
- Assign owners for translation and technical review.

### 15.5. Avoid Stale Translations

When source content changes:
- Flag translations for review.
- Link to the source version.
- Diff changes.
- Update affected sections.
- Never leave outdated translations marked as current.

## 16. Security, Privacy, and Sensitive Information in Knowledge Assets

### 16.1. Never Place Secrets in Docs/Examples

Never commit:
- API tokens.
- Passwords.
- Private keys.
- Real certificates.
- Production connection strings.
- Customer data.
- Unauthorized personal contact details.

Use placeholders and secret manager references.

### 16.2. Runbook Access Control

Some runbooks contain:
- Privileged commands.
- Internal topology.
- Incident response details.
- Security containment.
- Recovery procedures.

Classify sensitivity and restrict access by role. General developer guides should not contain privileged operational steps.

### 16.3. Contact Privacy

Prefer group aliases and managed escalation routes. When named role holders are required, source them from access-controlled authoritative directories and avoid duplicating personal data across pages.

### 16.4. Security Review Triggers

- Adding commands with destructive effects.
- Adding permissions/roles.
- Changing secret/certificate processes.
- Opening network access.
- Describing data exports.
- Adding provider integrations.
- Publishing incident/security runbooks.
- Changing security escalation contact routes.

## 17. Feedback and Content Maintenance Workflows

### 17.1. Feedback Sources

- "Was this helpful?" ratings.
- Documentation issues/PRs.
- Zero-result search queries.
- Support tickets.
- Incident postmortems.
- Example CI failures.
- Developer interviews.
- Office hours.
- Portal analytics.
- Release upgrade feedback.

### 17.2. Feedback Workflow

~~~mermaid
flowchart TD
    A["Developer feedback / failed example / stale contact"] --> B["Create content issue with page and version"]
    B --> C["Resolve content owner from registry"]
    C --> D["Classify accuracy, clarity, freshness or contact defect"]
    D --> E["Prioritize by impact and risk"]
    E --> F["Update docs/example/metadata"]
    F --> G["Run validation and reviewer approval"]
    G --> H["Publish and notify affected consumers"]
    H --> I["Measure resolution and feedback"]
~~~

### 17.3. Feedback Requires Context

Capture:
- Page/content ID.
- Version.
- User task.
- What was unclear/incorrect.
- Error code/operation ID if relevant.
- Environment.
- Desired correction.
- Sensitive data stripped.

### 17.4. Never Blame the Reader

If developers follow the docs and fail, inspect the content and contract first. Never assume the user simply failed to read carefully. Docs are part of the platform interface.

## 18. Contact Verification and Escalation Testing

### 18.1. Verifying Contact Routes

Periodically check:
- Aliases exist and have members.
- Ticket queues receive requests.
- On-call schedules have primaries/secondaries.
- Escalation routes function.
- Timezones/schedules are accurate.
- Service catalog points to the right route.
- Fallbacks work when primary systems are down.

### 18.2. Controlled Testing

- Send clearly tagged test tickets.
- Test paging during scheduled exercises.
- Confirm acknowledgements.
- Test escalation when primary does not respond.
- Verify restricted security channels.
- Never fire fake production pages outside approved exercises.

### 18.3. Contact Accuracy Incidents

If a contact route is broken:
- Fix the authoritative source.
- Update rendered locations.
- Notify affected service owners.
- Identify missed incidents/tickets.
- Add automated validation.
- Review root cause and ownership processes.

~~~mermaid
sequenceDiagram
    participant Registry as Ownership/contact registry
    participant Catalog as Service catalog
    participant Queue as Support queue
    participant Pager as On-call route
    participant Owner as Service owner
    Registry->>Catalog: Publish current support profile
    Registry->>Queue: Verify standard contact route
    Registry->>Pager: Verify emergency route and rotation
    Queue-->>Registry: Confirm test ticket received
    Pager-->>Registry: Confirm scheduled test acknowledgement
    Registry->>Owner: Request review of hours and escalation
    Owner-->>Registry: Accept or correct contact metadata
    Registry->>Catalog: Republish verified contact data
~~~

## 19. Automation and Governance for Knowledge Assets

### 19.1. Automation Opportunities

- Generate API references from schemas.
- Render owners/contacts from the catalog.
- Validate metadata.
- Check broken links.
- Test code snippets.
- Detect unsupported dependency versions.
- Alert on overdue reviews.
- Detect stale team/contact references.
- Link content changes with releases.
- Find orphaned pages.

### 19.2. Automation Does Not Replace Owners

CI can verify a link exists, not whether instructions match intent. Metadata validators can confirm a group alias exists, not whether that group actually answers incidents. Owners must still review meaning and operational readiness.

### 19.3. Governance Rules

- Do not publish critical runbooks without an owner.
- Do not publish production examples without tests/cleanup.
- Do not publish support contacts without verified routes.
- Do not retire guides without identifying consumers/replacements.
- Do not edit policy guidance without policy owner review.
- Do not let stale critical docs appear current.
- Every exception must carry an expiry and authority.

## 20. Metrics for Documentation, Examples, and Contact Ownership

### 20.1. Documentation Metrics

- Pages with a named owner.
- Pages reviewed within policy.
- Stale/duplicate/orphaned pages.
- Search success/no-result rates.
- Task completion from docs.
- Helpfulness ratings/effort scores.
- Docs-related support tickets.
- Time to find owners/instructions.

### 20.2. Example Metrics

- Examples passing CI.
- Supported version coverage.
- Last successful validation.
- Copy/run success feedback.
- Example-related defects.
- Secret-scan findings.
- Cleanup success.
- Dependency update lag.

### 20.3. Contact Metrics

- Contact records with verified routes.
- Failed/misdirected support requests.
- Time to reach primary owner.
- On-call escalation success.
- Stale alias count.
- Contact review freshness.
- Security route test success.

### 20.4. Ownership/Lifecycle Metrics

- Content with an accountable owner.
- Handoff completion.
- Overdue reviews.
- Deprecation migration completion.
- Owner changes propagated.
- Critical assets lacking backup maintainers.
- Assets linked to authoritative sources.

### 20.5. Avoid Vanity Metrics

Page views, word counts, and new page counts do not prove docs are useful. Combine task success, support deflection, example reliability, and contact accuracy.

## 21. Anti-Patterns When Maintaining Knowledge Assets

| Anti-pattern | Consequence | Remedy |
| --- | --- | --- |
| Wiki pages without owners | Stale content | Named content owners |
| Individual names as contacts | Support path breaks on team changes | Group aliases/on-call routes |
| Duplicating owner/contact across pages | Conflicting metadata | Authoritative registry/rendering |
| Unversioned docs | Consumers follow wrong instructions | Versioned docs |
| Untested examples | Broken code when copied | Executable examples/CI |
| Floating dependency versions | Unexpected behavior shifts | Pin/lock and compatibility checks |
| Examples lacking cleanup | Resource leaks/costs | Cleanup/TTL |
| Privileged runbooks open to everyone | Misuse of privileged commands | Role-based access |
| Docs written post-release | Consumers left unguided | Docs as release deliverables |
| Calendar-only reviews | Misses change triggers | Event-driven freshness |
| Translations out of sync with source | Wrong-version instructions | Translation lifecycle |
| Passing link checks treated as content accuracy | Bad technical guidance | Technical reviews |
| Untested contact aliases | Lost tickets/pages | Scheduled route verification |
| Archived docs top search results | Developers read old docs | Lifecycle-aware search |
| No receiving owner on transfers | Orphaned knowledge | Accepted handoffs |
| Support routes diverge from catalog | Misrouting | Sync from support profiles |
| Snippets contain secrets | Credential exposure | Secret scanning/placeholders |
| Expected outputs omitted | Hard to verify task success | Verification steps |
| Measuring only page views | Misses task success | Outcome metrics |
| Docs never updated after incidents | Repeated errors | Post-incident doc actions |

## 22. Case Study: Outdated Database Guide and Contact Route

**Hypothetical context:** Minh Hai Company has 26 application teams using an IDP. The database self-service capability recently upgraded its API from v1 to v2. Changes included:
- Field `databaseClass` renamed to `capacityTier`.
- Secret binding moved to workload identity.
- Database team renamed from `data-platform-old` to `data-platform`.
- The old on-call alias still appeared in the wiki.
- Code samples used an unsupported driver version.
- Troubleshooting guides instructed manual permission grants.

New developers followed the old docs, submitted rejected requests, and routed tickets to an unstaffed alias.

### 22.1. Ownership Gap Analysis

- Capability owner was not linked to the docs inventory.
- API release checklist lacked a documentation gate.
- Examples were not run in CI.
- Contact data was copied manually.
- Runbooks were not reviewed after the identity change.
- Search still ranked old pages first.

### 22.2. Remediation

1. Capability owner takes ownership of the entire database guide.
2. API owner updates the reference from the v2 schema.
3. Template/example maintainer pins a supported driver version.
4. Security reviewer updates workload identity guidance.
5. Support owner updates the contact route from the authoritative directory.
6. Catalog renders the new support profile.
7. Archive the v1 guide and add a migration notice.
8. CI tests provisioning/binding samples.
9. Link checkers and owner metadata validators run on PRs.
10. Verify ticket queue and on-call route.
11. Notify teams still on API v1.
12. Track failed request/ticket trends post-release.

### 22.3. Expected Outcome

- Developers use the right API version.
- Samples are tested prior to publishing.
- Tickets reach the right group.
- Manual grant instructions are replaced with supported identity flows.
- Owners and review triggers are recorded.
- Old guides no longer surface as current.
- Platform releases enforce documentation acceptance criteria.

### 22.4. Lesson Learned

Docs, examples, and contacts have dependencies just like code. When a capability changes, every dependent asset must be inventoried and reviewed. Content owners cannot guess technical changes; capability/integration/service owners must emit change signals.

## 23. Practical Exercise: Building an Ownership Model for Knowledge Assets

**Hypothetical context:** An IDP includes:
- Portal/service catalog.
- Java/Node templates.
- PostgreSQL/queue provisioning.
- Kubernetes deployment.
- Secrets/identity.
- Policy-as-code.
- Observability onboarding.

Current inventory:
- 120 doc pages.
- 35 examples.
- 18 runbooks.
- 42 contact records.
- 30% of pages lack owners.
- 12 examples do not run in CI.
- 9 contact routes are unverified.
- 20 pages describe old API/template versions.
- Some runbooks expose privileged commands inside developer docs.

### 23.1. Tasks

1. Design a content inventory schema.
2. Classify docs, examples, runbooks, API refs, and contact records.
3. Appoint content owners, technical reviewers, maintainers, and publishers.
4. Link content to product/capability/integration IDs.
5. Choose authoritative sources for owners, contacts, APIs, and support metadata.
6. Design lifecycle states and review cadences.
7. Build a versioning/deprecation strategy.
8. Add CI checks for links, metadata, examples, and secrets.
9. Move privileged runbooks into an access-controlled area.
10. Verify the 9 contact routes and fallbacks.
11. Plan fixes for the 20 stale pages.
12. Design translation/source synchronization.
13. Propose metrics and a dashboard.
14. Create a 90-day remediation plan.
15. Build a handoff process when owners/teams change.

### 23.2. Suggested Solution Direction

- Prioritize the 9 unverified contact routes and runbooks exposing privileged commands due to operational/security risk.
- Inventory by service/capability and lifecycle, not merely by folders.
- Generate API references from authoritative schemas wherever possible.
- Examples need pinned dependencies, tests, and cleanup.
- Contact records should pull from the group/on-call directory.
- Unowned pages need interim owners or `suspected stale` status.
- Docs/API/template releases must share one change checklist.
- The 20 stale pages need migration notices and an archival strategy.
- A 90-day plan splits into inventory/ownership, critical remediation, automation, and then adoption/metrics.

## 24. Checklist for Maintaining Documentation, Examples, and Contacts

| Question | Required evidence |
| --- | --- |
| Is the content inventory complete? | Asset registry |
| Does every asset have an owner? | Named accountable team |
| Are technical reviewers designated? | Review metadata |
| Is content linked to product/capability/service IDs? | Catalog references |
| Are authoritative sources clear? | Source-of-truth map |
| Are audience/tasks defined? | Content purpose |
| Are version/support scopes visible? | Version metadata |
| Do examples have owners and pinned dependencies? | Example manifest |
| Do examples run in CI? | Test results |
| Are cleanup and permissions safe? | Example review |
| Are links checked? | Link validation |
| Is metadata schema validated? | CI check |
| Is secret scanning enabled? | Scan report |
| Do API references match schemas? | Generated/contract checks |
| Do contacts use group aliases/managed routes? | Contact registry |
| Are on-call/escalations verified? | Test tickets/pages |
| Are timezones/support hours accurate? | Support profile |
| Do runbooks have access controls? | Classification/access review |
| Are review cadences and triggers clear? | Freshness policy |
| Do releases update docs? | Release checklist |
| Are deprecation/migration paths clear? | Consumer notices |
| Do translations track source versions? | Localization status |
| Do handoffs have receiving owner acceptance? | Handoff record |
| Are stale/orphaned assets detected? | Dashboards/alerts |
| Does feedback have an owner? | Content issue queue |
| Do metrics measure task success? | DX scorecard |
| Do critical assets have backup maintainers? | Maintainer coverage |
| Are historical docs kept distinct from current? | Search/navigation state |
| Are security/privacy reviews properly scoped? | Review evidence |
| Is the program reviewed periodically? | Governance cadence |

## 25. Key Takeaways

- Documentation, examples, and contact information are components of the service contract and developer experience; they require owners, lifecycles, and quality controls.
- Content owners own accuracy; technical reviewers verify behavior; maintainers keep sources healthy; service/support owners maintain contacts and operational routes.
- Every asset needs a content ID, service/capability reference, audience, owner, version, lifecycle state, and review triggers.
- Use authoritative sources for owners, API schemas, template versions, SLOs, support hours, and contacts; render/link across surfaces rather than copying manually.
- Organize docs by developer tasks and capabilities; help developers reach guidance, troubleshooting, runbooks, and support routes straight from the service catalog.
- Examples need pinned versions/dependencies, tests, expected outputs, cleanup, owners, and supported scopes.
- CI can check links, metadata, syntax, secrets, and runnable examples; technical owners must still review meaning.
- Prefer group aliases, ticket queues, and stable on-call routes for contacts; periodically test acknowledgements, escalations, and fallbacks.
- Review by cadence and change triggers such as APIs, templates, policies, providers, teams, support tiers, or incidents.
- Deprecating/archiving requires inventorying consumers, naming replacements, updating search/navigation, and keeping appropriate historical records.
- Handoffs complete only when the receiving owner accepts scope, access, support, contacts, maintenance, and review dates.
- Measure task success, example pass rates, contact accuracy, stale content, support ticket deflection, and developer effort; never rely on page views alone.
- Well-maintained knowledge assets enable accurate self-service, cut support toil, and sustain operational continuity as the platform or organization evolves.

**Self-check question:** A database capability recently changed its API and identity model, yet the docs still reference old fields, examples fail to run, and the contact page points to a disbanded team. How would you establish content owners, authoritative sources, remediation order, CI validation, and the handoff process?
