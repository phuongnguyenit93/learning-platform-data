# Update Workflow When Browsers or Frameworks Change

Browsers and frameworks frequently change parsers, DOM APIs, cookie policies, protection mechanisms, template rendering behaviors, and compatibility semantics. An update can fix a security vulnerability, deprecate legacy APIs, alter URL handling, or affect sanitizers and output encoders. If an application simply bumps a version and checks whether the page loads, security shifts can easily go unnoticed. Conversely, delaying updates too long leaves the application running components with disclosed vulnerabilities or relying on behaviors slated for removal.

The update workflow must turn external changes into traceable engineering decisions: knowing which components are affected, what data passes through them, which controls may shift, which tests must run, and who approves the release. Browsers and frameworks must be governed as part of the security surface, not merely as UI rendering tools.

This lesson falls under governance and compliance for the input/output data protection module. The focus is on establishing a lifecycle for monitoring, evaluating, testing, deploying, and reviewing after browser or framework updates—maintaining validation, canonicalization, sanitization, and output encoding controls as underlying platforms evolve.

## Expected Outcomes

After this lesson, developers and administrators will be able to:

- Build an inventory of browsers, frameworks, runtimes, and libraries affecting input/output security.
- Monitor release notes, security advisories, deprecations, and standards changes.
- Classify changes by security severity, compatibility, and business impact.
- Assess impact across HTML, JavaScript, CSS, URLs, JSON, XML, DOM, and HTTP.
- Define owners, test scope, and acceptance criteria for each change.
- Test across supported browser engines and versions.
- Execute canary/staged rollouts and monitor telemetry.
- Perform controlled rollbacks or apply mitigations when failures occur.
- Manage exceptions, end-of-life versions, and audit evidence.
- Update documentation, threat models, and regression suites after significant changes.

## 1. Why Is an Update Workflow Required?

Browsers and frameworks sit directly on the data path. They govern how strings are parsed, how the DOM is built, how cookies are transmitted, how URLs are interpreted, and how responses are rendered. A minor change to one API can ripple across security controls at multiple layers.

Examples:

- Browsers changing `SameSite` cookie behavior can impact authentication and CSRF protections.
- Browsers adding or altering Trusted Types support can cause legacy DOM sinks to start getting blocked.
- Frameworks changing auto-escaping or hydration can alter template rendering behavior.
- Sanitizer upgrades can change default allowlists or SVG/MathML handling.
- URL parser or router updates can affect redirects and scheme/host validation.
- JSON/XML serializer upgrades can alter numeric, date/time, or optional field representations.
- Browsers removing legacy APIs can silently break security fallbacks.
- Frameworks changing raw HTML handling can open or close an XSS vector.

Not every change introduces a vulnerability. The workflow identifies which areas require verification, the risk level, and the evidence needed prior to deployment.

### 1.1 Three Categories of Changes to Track

| Change type | Examples | Governance action |
|---|---|---|
| Security update | CVEs, advisories, sandbox escapes, XSS fixes | Urgent triage, prioritize update/mitigation |
| Compatibility/behavior change | Deprecated APIs, parser shifts, cookie policies | Impact assessment and regression testing |
| Feature/platform change | New APIs, CSP/Trusted Types support, engine capabilities | Selective evaluation, update standards and tests |

A single release can belong to multiple categories simultaneously. For example, a framework version might fix an XSS vulnerability while also changing SSR behavior. In that case, both security testing and compatibility testing are required.

## 2. Maintaining a Component Inventory

Impact cannot be assessed without knowing which browsers, frameworks, and libraries the application uses. The inventory must reflect running artifacts and actual user environments.

### 2.1 Browser and Runtime Inventory

Document at minimum:

- Browser engines and browsers officially supported by the product.
- Minimum supported versions and tested versions.
- Mobile browsers and WebViews if supported by the product.
- Server-side and client-side JavaScript runtimes.
- Server-side rendering/hydration engines.
- UI frameworks and routers.
- Template engines.
- DOM sanitizers.
- URL/parser libraries.
- JSON/XML serializers.
- CSS processors or sanitizers.
- CSP/Trusted Types integrations.
- HTTP servers, reverse proxies, and CDNs capable of modifying response headers.

Do not infer browser support purely from short-term analytics. Product contracts and actual user demographics must be evaluated together.

### 2.2 Inventory by Security Function

For each component, record its role and associated sinks/sources:

| Component | Relevant security function | Data/paths to inspect |
|---|---|---|
| Browser engine | HTML parser, DOM, cookies, CSP, CORS | DOM sinks, navigation, storage, responses |
| UI framework | Template escaping, hydration, raw HTML | Components, SSR output, client rendering |
| Router | Path/query parsing, redirects | URLs, route parameters |
| Sanitizer | HTML allowlists and URL filtering | Rich text, CMS content |
| JSON serializer | API and state serialization | Response DTOs, embedded state |
| XML library | Partner/message output | XML nodes, namespaces, bytes |
| CSS tooling | Style generation | User themes, CSS values |
| HTTP gateway/CDN | Headers, caching, compression | CSP, CORS, `Content-Type`, `Vary` |

The inventory should track owners, active versions, release sources, end-of-life dates, criticality, and links to test suites. SBOMs or dependency manifests assist package tracking but do not replace an actual browser inventory.

### 2.3 Distinguishing Build Versions from Running Versions

Lockfiles or package manifests show declared dependencies. They do not prove production artifacts actually run those exact versions. Link together:

- Source commits.
- Lockfiles and dependency resolutions.
- Build artifacts.
- Containers/images or release packages.
- Deployment environments.
- Runtime/browser telemetry.
- SBOMs or inventories generated directly from artifacts.

For user-updated browsers, the organization may lack exact control over individual machine versions. Define support ranges, browser matrices, and policies for phasing out overly outdated versions.

## 3. Monitoring Trusted Change Sources

Establish information sources with clear owners and cadences. Do not rely solely on social media posts or unofficial changelogs.

Recommended sources:

- Official release notes and security advisories from browser vendors.
- Framework release notes, migration guides, and advisories.
- Security bulletins for sanitizers, serializers, routers, and parsers.
- Runtime release schedules and end-of-life notices.
- Web standards and official API documentation when behaviors change.
- Dependency scanning, SBOM scanners, and vulnerability management tools.
- Incidents, bug reports, and internal telemetry.
- Reports from penetration tests, bug bounties, or security reviews.

### 3.1 Configuring Monitoring

For each source, document:

- Official URL or notification channel.
- Responsible component/team.
- Review cadence.
- How tickets or security incidents are created.
- Recipients for urgent alerts.
- How evidence and decisions are recorded.
- Response SLAs per organizational risk policy.

Every developer does not need to read every release note individually. An assigned owner can aggregate changes and route them to responsible teams based on the inventory.

### 3.2 Do Not Track CVEs Alone

Many critical changes carry no CVE. Deprecations, parser shifts, cookie policies, or template engine changes can invalidate security assumptions without being classified as direct vulnerabilities.

Also track:

- Deprecated or removed APIs.
- Default configuration changes.
- Auto-escaping changes.
- URL parsing or normalization changes.
- CSP directive support changes.
- Trusted Types behavior changes.
- Cookie/third-party storage changes.
- CORS/preflight behavior changes.
- Serializer compatibility changes.
- Sandbox, `iframe`, or permission model changes.

## 4. Intaking and Triaging Changes

Every change requires a traceable record. This record may be a ticket, change request, or security advisory case per organizational processes.

Minimum fields:

- Component and current version.
- Proposed version or change.
- Announcement source and release date.
- Change category: security, compatibility, or feature.
- CVE/advisory ID if applicable.
- Affected environments and products.
- Evaluating owner.
- Target deadline or SLA per policy.
- Required tests.
- Outcome, decision, and approver.

### 4.1 Prioritizing Changes

A practical classification:

| Priority | Signal | Action |
|---|---|---|
| Critical | Actively exploited vulnerability directly impacting systems or data | Trigger emergency change process, mitigate immediately, and update ASAP |
| High | Severe advisory; component lies on sensitive data paths | Prioritize next sprint/release with security-focused testing |
| Medium | Behavior/deprecation affects certain flows | Schedule upgrade and regression testing |
| Low | Feature with no impact on security contracts | Place in maintenance backlog or routine upgrade schedule |

Exact thresholds must follow organizational risk management policies. Do not rely solely on CVSS: exposure, exploitability, data sensitivity, required privileges, and mitigability all matter.

### 4.2 Security Updates and Compatibility Are Not Mutually Exclusive

A security patch may introduce breaking changes. Do not delay indefinitely just because tests are incomplete, yet do not deploy blindly. Choose actions proportionally to risk:

- Upgrade immediately if verifiable.
- Apply temporary mitigations if testing requires time.
- Disable vulnerable features if safely possible.
- Restrict exposure or routes.
- Record mitigation expiration dates and owners.
- Never leave vulnerable versions unpatched indefinitely without formal risk acceptance.

## 5. Assessing Impact on Input/Output Security

After receiving a change, map it to active data flows and security controls. Do not stop at reading release notes; identify which code invokes altered APIs or relies on changed behaviors.

### 5.1 HTML and Template Engines

Verify:

- Has default auto-escaping changed?
- Have raw/safe HTML helper semantics changed?
- Has sanitizer integration changed?
- Do SSR and client hydration produce divergent markup?
- Does the parser handle malformed HTML differently?
- Have SVG, MathML, namespaces, or URL attributes changed?
- Do new components use `innerHTML` or equivalent sinks?

Regression suites need fixtures containing plain text, attributes, rich HTML, malformed markup, and previously problematic payloads.

### 5.2 JavaScript and DOM

Verify:

- Are DOM sinks/APIs deprecated or behaviorally altered?
- Has Trusted Types support or enforcement changed?
- Has the framework altered how scripts or event handlers are created?
- Does hydration execute code or mutate the DOM differently?
- Have dynamic imports and script loading semantics changed?
- Does URL/query/`postMessage` data flow into new sinks?
- Has browser behavior regarding inline scripts or CSP changed?

Test source-to-sink flows and live browser execution, not just static string scans.

### 5.3 CSS and URLs

Verify:

- Have CSS parsers and style sanitizers changed?
- Are URLs inside CSS handled differently?
- Have URL APIs, percent-decoding, or hostname normalization behaviors shifted?
- Has the router changed path normalization or redirect handling?
- Have browser scheme handling or navigation policies changed?
- Can CSS injection trigger unintended requests or data disclosure?

Test schemes, hosts, ports, encoded separators, malformed URLs, redirects, and CSS value boundaries.

### 5.4 JSON, XML, and Messages

Verify:

- Has the serializer changed how `undefined`, `null`, large numbers, decimals, or dates are represented?
- Are unknown fields and enums handled differently?
- Have XML namespaces, escaping, or byte encodings changed?
- Has the parser changed behavior on duplicate keys or malformed inputs?
- Do consumers and producers remain schema-compatible?
- Are signatures/MACs affected by byte representation or canonicalization changes?

Run round-trip and cross-version tests, not just producer unit tests.

### 5.5 HTTP, CORS, CSP, and Cookies

Verify:

- Are CSP headers modified by middleware or proxies?
- Do nonces/hashes still match responses after SSR/minification/CDN caching?
- Have browsers altered `SameSite` or third-party cookie behaviors?
- Have CORS preflights, credentialed requests, or cache variations changed?
- Are `Content-Type` and `nosniff` behaviors appropriate?
- Do redirects and error responses retain security headers?

Test real browsers across every supported engine and verify responses through the deployed environment's public ingress.

## 6. Evaluating Indirect Dependencies

Frameworks often depend on external sanitizers, parsers, routers, or serializers. Upgrading a framework can simultaneously bump transitive dependencies or swap versions the application never calls directly.

Checklist:

- Compare dependency trees before and after.
- Inspect the lockfile diff.
- Identify added, removed, or major-bumped packages.
- Read advisories for both direct and transitive dependencies.
- Check for archived or unmaintained packages.
- Verify licenses and supply chain origins against policy.
- Generate an SBOM from the new artifact.
- Check whether dependencies include native addons or browser polyfills.
- Confirm packages are fetched from approved registries and sources.

Do not inspect only direct package versions in `package.json`. A transitive dependency may sit directly along HTML, URL, or XML processing paths.

## 7. Defining the Test Matrix and Acceptance Criteria

The test matrix should reflect the change scope and support policy. Not every browser must run the entire suite, but each supported engine and environment with meaningful differences must be represented.

Example matrix:

| Platform | Test role |
|---|---|
| Supported stable Chromium desktop | Primary regressions and CSP/Trusted Types |
| Supported stable Firefox | Parser, DOM, CORS, and CSP compatibility |
| Supported Safari/WebKit | Cookies, storage, rendering, and URL behavior |
| Mobile browsers | Viewports, cookies, and navigation |
| In-product WebViews | Runtime/API compatibility |
| Server-side runtimes | SSR, serializers, templates, and dependency behavior |

### 7.1 Testing by Change Scope

- Security patch: test affected flows, security regressions, and full-system smoke tests.
- Major framework upgrade: run full regressions, the browser matrix, and migration tests.
- Minor/patch upgrade: run suites per impact analysis alongside foundational tests.
- Browser release: run compatibility suites on the new browser version and watch telemetry/canaries.
- Sanitizer/serializer update: run specialized corpus, boundary, round-trip, and regression tests.
- CSP/CORS config change: run browser tests from allowed/untrusted origins and response header smoke tests.

### 7.2 Pass Criteria

A change is not deemed passing merely because the build and unit tests pass. At minimum:

- No new vulnerabilities or known regressions.
- Security invariants remain intact.
- Input validation and canonicalization remain consistent.
- Output encoding/sanitization matches context.
- Response DTOs do not leak internal fields.
- CSP/CORS/cookie behaviors conform to policy.
- API and message contracts remain compatible.
- Runtime errors or crashes do not exceed acceptable thresholds.
- Telemetry shows no severe browser-specific failures.
- Rollback or mitigation plans are ready.

## 8. Maintaining a Regression Corpus

Maintain a fixed test corpus covering previously discovered input/output bugs. The corpus should use synthetic data and sentinels, never real secrets or production data.

Organize by context:

- HTML text and attributes.
- Rich HTML and sanitizers.
- JavaScript/DOM sinks.
- CSS values.
- URL/path/canonicalization.
- JSON/XML parsers and serializers.
- CORS/CSP/cookies.
- File uploads and `Content-Disposition`.
- Logs, errors, and response headers.
- Browser-specific behaviors.

Every resolved bug needs a test that reproduces the failure before the fix and passes afterward. Whenever browsers or frameworks change, re-run the corpus to catch regressions.

### 8.1 Test Behavior, Not Just Implementation Details

Prefer assertions on security invariants:

- Input renders as plain text without creating unintended DOM nodes.
- Out-of-allowlist URLs do not trigger navigation.
- Scripts do not execute.
- Untrusted origins cannot read responses per CORS policy.
- Sensitive fields never appear.
- Invalid inputs cause no side effects.
- XML/JSON bytes conform to contracts.
- Logs contain no tokens or sensitive paths.

Avoid writing tests that only assert an internal function was called; framework updates may alter internal implementations while security invariants must still hold.

## 9. Phased Update Workflow

### Phase 1: Intake and Triage

- Receive release notes/advisories.
- Create a change record.
- Identify affected components/versions/environments.
- Classify security and compatibility impacts.
- Assign an owner and target deadline.
- Determine whether the emergency process is needed.

### Phase 2: Impact Assessment

- Check the inventory and dependency tree.
- Locate relevant call sites and APIs.
- Map to data flows and sinks.
- Assess data sensitivity, privileges, and exposure.
- Identify migrations/deprecations.
- Document risks and mitigations.

### Phase 3: Testing in a Controlled Environment

- Upgrade versions on a dedicated branch.
- Update lockfiles and build artifacts.
- Run static analysis and dependency scans.
- Execute unit, integration, and browser matrix suites.
- Compare headers, DOM, network traffic, and serializer outputs.
- Record failures and decisions.

### Phase 4: Review and Approval

- Developer owner confirms code changes.
- Security reviewer evaluates affected controls.
- QA confirms regression and compatibility results.
- Operations confirms deployment, monitoring, and rollback readiness.
- Risk owner approves exceptions if any exist.

Roles may overlap in small teams, yet accountability and decisions must be recorded. Implementers must never unilaterally bypass failing security tests without proper review.

### Phase 5: Staged Rollout

- Deploy to test/staging environments.
- Run smoke tests against public URLs through ingress/CDN.
- Roll out canary to a small user group or traffic percentage.
- Monitor error rates, CSP reports, browser console telemetry, and business metrics.
- Expand rollout once thresholds are met.
- Halt or roll back if signals cross thresholds.

### Phase 6: Post-Release Verification

- Confirm actual runtime versions/artifacts in production.
- Inspect response headers and security configurations.
- Verify the browser matrix against production-like paths.
- Monitor errors segmented by browser/framework version.
- Close the change record with evidence.
- Update inventories, SBOMs, and support matrices.
- File follow-ups for remaining deprecation or migration debt.

## 10. Emergency Security Update Workflow

When facing a severe advisory or active exploitation signals, the workflow must prioritize rapid exposure reduction while preserving evidence and controls.

Steps:

1. Identify affected components and versions in running artifacts.
2. Identify potentially impacted endpoints, data flows, and privileges.
3. Assess exploitability and exposure level.
4. Inspect official patches and migration notes.
5. If immediate upgrade is blocked, select verifiable temporary mitigations.
6. Run minimum mandatory tests for impacted flows plus smoke tests.
7. Deploy via the emergency approval path.
8. Verify the deployed version in production.
9. Monitor errors and security telemetry.
10. Complete regression tests and post-incident reviews.

Never rely solely on hiding version numbers or blocking a single header when the vulnerability resides in a parser or runtime. Mitigations must sever the exploitation path according to the threat model.

### 10.1 When No Patch Exists Yet

If the vendor has not yet released a fix:

- Identify features or routes that can be disabled.
- Restrict exploitable inputs or data sources.
- Reduce exposure via network or authentication policies.
- Add appropriate monitoring and detection.
- Record a risk owner and review deadline.
- Monitor official advisories.
- Prepare for rapid patch deployment once released.

Do not patch third-party libraries ad hoc in production without ownership, tests, and a maintenance plan. If a temporary fork/patch is unavoidable, record the source, diff, owner, expiration date, and path back to upstream.

## 11. Staged Rollout and Rollback

Browser/framework updates can alter rendering or API behavior for one user cohort before another. Canary rollouts surface issues before full exposure.

Monitor:

- HTTP 4xx/5xx rates and latency.
- Client-side exceptions by browser/engine.
- CSP violations and Trusted Types violations.
- CORS failures and preflight errors.
- Authentication/session failures.
- Rendering/hydration mismatches.
- File upload/download failures.
- JSON/XML parse/serialization errors.
- Message retries/dead-letter queues.
- Support tickets and accessibility issues.

### 11.1 Rollback Criteria

Predefine rollout halt thresholds, such as:

- Newly introduced security bugs or policy bypasses.
- A critical flow failing on a supported browser.
- Error rates exceeding agreed operational thresholds.
- Responses beginning to leak fields, paths, or tokens.
- CSP/CORS being relaxed out of policy as a workaround.
- Consumers failing to read message contracts.
- Severe browser-specific crashes or hydration failures.

Rollbacks must be safe with respect to already-issued databases, schemas, and messages. Rolling back to a prior version is not always trivial if migrations or events changed. Verify backward compatibility and data migrations before release.

### 11.2 Never Roll Back Blindly to a Vulnerable Version

If the update is a security fix, rolling back can reintroduce the vulnerability. Choose among:

- Rolling back application code while keeping the patched dependency if compatible.
- Disabling the broken feature.
- Applying mitigations.
- Shipping a hotfix resolving compatibility.
- Obtaining time-bound risk acceptance through formal channels if no alternative exists.

Rollback decisions must explicitly record security impact and remediation deadlines.

## 12. Managing Browser Support and End-of-Life Versions

Applications must publish a browser support policy. Without a policy, teams cannot determine when an aging browser may be dropped or when fallbacks are required.

The policy should specify:

- Supported browsers/engines.
- Minimum supported versions.
- Support window after vendor end-of-life.
- Handling of WebViews and enterprise-managed browsers.
- Customer notification lead times before dropping support.
- Safe fallbacks for unsupported APIs.
- Criteria for rejecting dangerously outdated versions when detectable.

Do not rely on User-Agent sniffing as the sole security mechanism. Feature detection is better suited for API capabilities, though real testing on target versions remains necessary.

### 12.1 Fallbacks Must Never Weaken Security

If an older browser lacks Trusted Types support, the fallback must still rely on sanitizers and safe DOM APIs. If a browser lacks support for a CSP directive, never automatically enable `unsafe-inline` or weaken the policy application-wide.

If equivalent protection cannot be preserved, evaluate dropping support for that browser rather than silently lowering security posture.

## 13. Managing Deprecations and Migrations

When browsers or frameworks mark an API as deprecated, establish a removal plan before the API disappears.

A migration record should include:

- Deprecated API or behavior.
- Affected call sites and components.
- Replacement API.
- Security impact.
- Tests to add.
- Owner.
- Target release.
- Progress.
- Completion criteria.

Prioritize replacing APIs tied to dangerous sinks such as raw HTML, dynamic code, legacy URL parsers, or unsafe serializers. Do not wait until production builds break to act.

### 13.1 Controlled Warning Tracking

CI can collect deprecation warnings, though triage is required to manage noise. New warnings in security-sensitive dependencies must be triaged. Never suppress all warnings just to keep logs clean.

When a warning cannot be fixed immediately, create an exception with an owner and expiration; document why the API remains necessary and what mitigations apply.

## 14. Managing Exceptions and Risk Acceptance

Not every change can be completed immediately. Exceptions must remain transparent, scoped, and time-bound.

An exception record must include:

- Component and version.
- Reason for not updating or migrating yet.
- Affected data flows and controls.
- Threat/risk assessment.
- Active mitigations.
- Additional tests or monitoring.
- Responsible owner.
- Approver per policy.
- Expiration date and closure criteria.

Never grant indefinite exceptions. Never reuse a single blanket approval across multiple applications or environments if exposure differs. Upon expiration, re-evaluate or close the exception.

## 15. Evidence and Audit Trail

To demonstrate the workflow operates effectively, store evidence linked to each change record:

- Evaluated release notes/advisories.
- Before/after inventories and versions.
- Dependency diffs and SBOMs.
- Impact assessments and threat model updates.
- Test plans and results.
- Browser matrix and tested browser versions.
- CSP/CORS headers captured from deployed environments.
- Screenshot/DOM/network evidence using synthetic data.
- Security reviews and approvals.
- Canary metrics and rollback decisions.
- Production version verification.
- Exceptions and risk acceptances if applicable.

Evidence must not contain tokens, cookies, personal data, or production payloads. Use sentinel data and redaction.

### 15.1 Traceability

Each change should link:

- Change/ticket ID.
- Commits and pull requests.
- Build artifacts.
- Deployments.
- Test runs.
- Security advisories.
- Approvers.
- Related incidents if any.

Traceability enables rapid investigation when a browser release or framework update surfaces a regression weeks later.

## 16. Roles and Collaboration

An effective workflow requires clear division of responsibilities:

| Role | Primary responsibility |
|---|---|
| Product/service owner | Determines support policies and business priorities |
| Frontend/platform engineer | Inventory, migrations, and compatibility |
| Security engineer | Impact assessment, security testing, and risk review |
| QA/test engineer | Browser matrix, regressions, and evidence |
| Operations/SRE | Rollout, monitoring, and rollback |
| Dependency owner | Tracks advisories, versions, and SBOMs |
| Risk approver | Approves exceptions per policy |

Small teams may combine roles, yet accountability and decisions must remain clearly recorded. Never close a change ticket merely because the package manager finished installing the new version.

## 17. Example Change Record

~~~yaml
changeId: SEC-CHANGE-2026-014
component: ui-framework
fromVersion: "current-supported"
toVersion: "next-approved"
changeType:
  - security
  - compatibility
affectedFlows:
  - rich-text-rendering
  - server-side-rendering
  - client-hydration
securityControls:
  - html-sanitizer
  - trusted-types
  - content-security-policy
tests:
  - sanitizer-regression
  - dom-xss-browser-suite
  - ssr-hydration-suite
  - browser-engine-matrix
rollout:
  stages:
    - staging
    - canary
    - production
rollbackOwner: platform-oncall
status: pending-review
~~~

This is a structural example, not real system metadata. Versions, test suites, and owners must come from internal inventories and processes. Never leave placeholders or dummy values in production change records.

## 18. Workflow Diagram

~~~mermaid
flowchart TD
    A["Receive release notes or advisory"] --> B["Create change record and classify"]
    B --> C["Check inventory and dependency tree"]
    C --> D["Assess data flows, sinks, and security controls"]
    D --> E["Define migration, test matrix, and owner"]
    E --> F["Upgrade in controlled environment"]
    F --> G["Security, compatibility, and browser regressions"]
    G --> H{"Meets criteria?"}
    H -- "No" --> I["Fix, mitigate, or hold release"]
    I --> F
    H -- "Yes" --> J["Review and approve"]
    J --> K["Canary and staged rollout"]
    K --> L{"Telemetry stable?"}
    L -- "No" --> M["Halt rollout, rollback/mitigate"]
    M --> N["Investigate and add regression test"]
    L -- "Yes" --> O["Verify production and update inventory"]
    O --> P["Store evidence and close change record"]
~~~

For emergency security updates, certain steps may be streamlined under emergency procedures without skipping risk assessment, deployed version verification, and evidence capture.

## 19. Common Governance Failures

- **Upgrading packages only for new features:** misses security advisories and deprecations.
- **Reading only changelogs:** fails to map changes onto actual data flows and sinks.
- **Lacking browser/framework inventories:** cannot tell which environments are affected.
- **Checking only passing builds:** overlooks browser rendering and security behaviors.
- **Testing on a single browser:** misses other engines or WebViews.
- **Using latest browser version as support policy:** ignores real users and enterprise environments.
- **Upgrading sanitizers without running the corpus:** risks allowlist shifts or regressions.
- **Relaxing CSP to fix compatibility:** inadvertently weakens defense-in-depth.
- **Adding pass-through default policies when frameworks change:** legitimizes untrusted data.
- **Ignoring transitive dependencies:** vulnerabilities can hide inside indirect parsers or sanitizers.
- **Rolling back to vulnerable versions:** restores patched exposure.
- **Lacking owners for deprecations:** legacy APIs linger until sudden removal.
- **Exceptions without expirations:** security debt becomes permanent.
- **Failing to verify production artifacts:** source and runtime versions may diverge.
- **Failing to retain evidence:** cannot prove changes were properly evaluated.

## 20. Pre-Closure Checklist for a Change

### Intake and Inventory

- [ ] Official release note/advisory sources are archived.
- [ ] Component, old/new versions, and environments are identified.
- [ ] Browser/framework/runtime/dependency inventories are updated.
- [ ] Direct and transitive dependency diffs are reviewed.
- [ ] Security advisories/CVEs and end-of-life status are evaluated.
- [ ] Owner and target deadline are assigned.

### Impact Assessment

- [ ] HTML/template auto-escaping and raw HTML paths are checked.
- [ ] JavaScript/DOM sinks and Trusted Types are checked.
- [ ] CSS parsers/values and URL handling are checked.
- [ ] JSON/XML serializers and schema compatibility are checked.
- [ ] CORS, CSP, cookies, redirects, and caching are checked.
- [ ] File, log, error response, and message outputs are reviewed.
- [ ] Threat models and data flows are updated if needed.

### Testing and Rollout

- [ ] Security regression suite passes.
- [ ] Browser matrix matching the support policy has executed.
- [ ] Framework migration/deprecation tests pass.
- [ ] Browser rendering, network traffic, and console logs are observed.
- [ ] CSP/CORS headers are verified through ingress/CDN.
- [ ] Canary metrics and rollback thresholds are defined.
- [ ] Artifacts and runtime versions are verified.
- [ ] No unresolved security regressions remain.

### Governance and Evidence

- [ ] Security/QA/Operations reviews are completed proportionally to change risk.
- [ ] Exceptions have owners, mitigations, and expirations.
- [ ] SBOM/inventory is updated.
- [ ] Test results and approvals are linked to the change record.
- [ ] Production verification is complete.
- [ ] Follow-ups and deprecation debt have assigned owners.
- [ ] Evidence contains no secrets or personal data.

## Conclusion

The update workflow when browsers or frameworks change must connect release/advisory tracking with inventories, impact assessments, testing, rollouts, and auditing. Every change must be mapped to specific data flows and security controls: HTML, JavaScript, CSS, URLs, JSON, XML, DOM, CORS, CSP, cookies, and serializers. Passing builds are never enough; require regressions across supported browsers, verification of live artifacts and headers, canary deployments, and controlled rollbacks. Security updates must be prioritized by exposure and risk; exceptions require owners, mitigations, and expirations. After release, update inventories, regression corpora, and evidence so subsequent platform shifts can be evaluated accurately.
