# Patching Sanitizer Libraries When Bypasses Are Found

An HTML sanitizer is an important defense layer when a product needs to display rich-text content supplied by users or external systems. The sanitizer parses HTML and removes or transforms constructs disallowed by policy. However, a sanitizer is software with its own parser, configuration, and dependencies; flaws in the library, DOM implementation, or browser differences can create bypasses. When a bypass is disclosed or discovered in the product, treat it as a security issue in the content-processing chain: identify affected versions, upgrade to the fixed release, review configurations, and prove the fix with regression tests.

Within the scope of SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, this lesson belongs to the **HTML sanitization** chapter and focuses on how to respond when a sanitizer has a bypass. The goal is to restore the HTML content trust boundary, minimize exposure time, update dependencies safely, and prevent regressions. A temporary string patch or regex change must not be treated as a substitute for a library fix.

## 1. What Does a Sanitizer Bypass Mean?

A sanitizer receives content that may contain untrusted markup, parses its structure, and produces output containing only elements and attributes permitted by the policy. A bypass occurs when an input passes through this process yet the final result still retains constructs or behaviors that the policy intended to strip.

Bypasses can originate from multiple layers:

- Parser or sanitizer bugs causing a dangerous HTML construct to go unrecognized.
- Mutation XSS (mXSS): the browser parser or DOM operations transform markup after sanitization, making the final structure differ from what the sanitizer inspected.
- Parsing differences between the sanitizer, server-side DOM implementation, and user browsers.
- Overly broad allowlist configurations permitting unnecessary tags, attributes, namespaces, or URL schemes.
- The application modifying the string after sanitization, concatenating markup, or passing the output into a different context.
- Underlying dependencies, such as a DOM parser or HTML processing library, having flaws affecting how the sanitizer sees the structure.

Not every bypass report affects every configuration. Exploitability depends on the library version, configuration, input types, browser/server environment, how output is used, and where it is displayed. Verify actual scope rather than looking only at a CVE name or advisory headline.

## 2. Initial Response Upon Receiving a Bypass Report

When receiving an advisory, research report, or internal finding, immediately record and triage it:

1. Identify the sanitizer library, running version, and all usage sites.
2. Determine which content types or configurations the bypass affects: HTML tags, attributes, URLs, SVG, MathML, CSS, namespaces, or parser behavior.
3. Determine whether the application uses the sanitizer on the client, server, workers, email rendering, previews, exports, or background jobs.
4. Identify direct dependencies and transitive dependencies related to parsers/DOM implementations.
5. Check official patches, fixed versions, upgrade conditions, and behavior changes.
6. Assess content stored or exported during the exposure window; determine whether data needs to be reviewed or reprocessed.

Minimum information to record in the security ticket: advisory or reference ID, package name, current version, fixed version, active configuration, affected data paths, exposure level, mitigations, owner, and target completion date.

Do not paste unverified exploit payloads into production for testing. Use isolated test fixtures, staging environments, or reproductions controlled by the security team. If a report contains malicious data, store and share it following security evidence handling procedures rather than pasting it freely into public issues or logs.

## 3. Identifying Versions and Dependency Scope

The application may invoke a sanitizer directly or through a wrapper, component, or framework. A package can appear in multiple versions inside the dependency tree; updating only the directly declared dependency does not guarantee the version actually bundled or executed on the server is replaced.

### 3.1. Find Every Place the Sanitizer Is Used

Check:

- Package manifests and lockfiles across every workspace/package.
- Dependency trees at runtime and build time.
- Actual released frontend bundles.
- Server-side rendering, workers, jobs, previews, and email services.
- Internal wrappers or helpers with generic names like sanitizeHtml, cleanMarkup, or safeRichText.
- Plugins, extensions, or components that may bundle their own sanitizer.

Example inspection commands in a Node.js project:

~~~bash
npm ls dompurify
npm explain dompurify
~~~

The package name here is an example for an application using DOMPurify. For other packages, substitute the actual dependency name. Use the equivalent package manager commands and inspect workspaces, lockfiles, and bundles alike. Do not conclude an update is complete simply because the manifest specifies a new version range; verify the version actually installed and bundled.

### 3.2. Check Transitive Dependencies

A sanitizer may rely on another DOM implementation or parser when running server-side. If the bypass involves how the parser builds the DOM, check that dependency as well along with the compatible versions supported by the sanitizer. Do not arbitrarily bump a DOM implementation to the latest version if the sanitizer does not yet support it or if API changes could alter behavior.

Use dependency trees, package manager audits, SBOMs, and dependency scanning tools to identify copies in use. If multiple versions exist, determine which code path loads which version; a package lingering unused in a lockfile differs from one included in the production bundle.

### 3.3. Cross-Check the Advisory Against Actual Configuration

Read official advisories and release notes to determine:

- Affected versions and versions containing the fix.
- Exploitation conditions and relevant configurations.
- Allowlist or behavior changes that might affect valid content.
- Whether the parser, DOM implementation, or framework must be updated simultaneously.
- Whether there are migration notes, breaking changes, or API change requirements.

Prioritize sources from the upstream project, maintainers, trusted advisory databases, and package vendors. Do not choose a version based solely on social media posts or unverified forks.

## 4. Upgrading to the Fixed Release

Once the fixed version is identified, update the dependency via the project's package manager. Use a version confirmed by maintainers as a fixed version and compatible with the application. Do not guess version numbers if the advisory is unclear.

Illustrative example:

~~~bash
npm install dompurify@<fixed-version>
npm ls dompurify
~~~

Replace the placeholder with the version verified from official advisories/releases. If the project uses pnpm or Yarn, update using the corresponding tool and lockfile. Commit both manifest and lockfile; do not manually edit resolved versions in the lockfile when the package manager can regenerate them accurately.

After updating:

1. Perform a clean dependency install following CI workflow, such as npm ci when using npm with a managed lockfile.
2. Verify the dependency tree shows the fixed version in all relevant code paths.
3. Inspect frontend bundles and server artifacts to confirm no old version remains.
4. Check for duplicate package versions, build caches, and published artifacts.
5. Review release notes for breaking changes, default policy changes, or new behaviors.
6. Run unit, integration, browser, and security regression tests.

Do not use force overrides or package resolutions to force an incompatible version without verification. If a transitive dependency must be overridden, document the reason, test API compatibility, and track removal of the override once upstream updates.

## 5. Temporary Mitigations While Waiting for a Patch

If a suitable fix is not yet available or cannot be deployed immediately, reduce exposure along actual data paths. Temporary mitigations must have an owner, expiration time, and removal criteria:

- Temporarily disable accepting or rendering rich HTML; display content as plain text using textContent or template auto-escaping.
- Temporarily permit only a tiny verified subset of tags/attributes if the advisory confirms configuration-based mitigation works.
- Remove raw HTML paths, escaping-bypass helpers, or APIs permitting unchecked markup insertion.
- Block or isolate specific affected content types, such as unnecessary namespaces or features, if explicitly supported by policy.
- Restrict permissions for users able to create or edit rich content if that is the real exposure source.
- Use CSP and Trusted Types to reduce impact of certain browser execution paths as defense-in-depth.

Do not write custom regex to strip strings mentioned in an advisory and consider the issue closed. HTML parsing is complex and another variant can bypass it. Do not swap the sanitizer for an unmaintained library or custom-written parser. If no reliable mitigation exists, disable raw HTML features until the patch is deployed.

Mitigations must not silently compromise data integrity. If falling back from rich HTML to plain text, notify relevant stakeholders and retain original content under secure storage processes if required by business needs. Never overwrite original content with a truncated or altered version without an explicit data decision.

## 6. Reviewing Sanitizer Call Sites and Configurations

Upgrading the package is necessary but insufficient if the application calls the wrong API or uses an overly broad configuration. Review all call sites:

- Is there one official sanitizer used consistently?
- Does any place disable escaping, return raw HTML, or bypass the sanitizer?
- Does the allowlist contain only tags and attributes needed by the product?
- Are SVG, MathML, style, iframe, form, custom elements, or unnecessary namespaces permitted?
- Are URLs in href/src validated for scheme and destination policy?
- Do custom hooks or callbacks alter the DOM after sanitization?
- Is sanitizer output concatenated with strings, mutated in the DOM, or re-serialized and re-parsed differently?
- Do server and browser use different configurations?

Illustrative minimal configuration example with DOMPurify:

~~~js
const clean = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "br", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});
~~~

This example illustrates a small allowlist, not a configuration suitable for every product. Verify the library's URL policy, scheme configuration, version-specific behavior, and actual rich-text requirements. Do not add tags/attributes just to make a display test pass if the product does not need them.

Do not mutate a sanitized HTML string by concatenating new markup. If content needs to be added, create DOM nodes via createElement and assign text with textContent; if more rich HTML is needed, pass the entire source through a controlled sanitization pipeline before using the sink.

## 7. Regression Testing After Upgrading

A patch is only proven effective when tests demonstrate the bypass is blocked in the application's real environment and valid content continues working. Build minimal regression fixtures from the report or verified reproduction; keep fixtures in an internal test repository with appropriate access controls.

### 7.1. Testing the Reported Bypass

For each bypass:

1. Identify the minimal input reproducing the flaw and required configuration conditions.
2. Run against the exact old version in an isolated environment if confirming impact is needed.
3. Run the same fixture through the fixed version.
4. Inspect the DOM output after browser parsing, not just the string returned by the sanitizer.
5. Verify no off-allowlist nodes, attributes, URLs, or behaviors exist.
6. Save the test as a regression case to run in CI.

Do not place executable test payloads on user-facing pages or in production. Browser tests should run in an isolated origin without real tokens, cookies, or data; block network egress and check for side effects.

### 7.2. Testing Valid Functionality

Sanitizer patches can change how valid HTML is handled. Test content the product must support:

- Permitted paragraphs, line breaks, lists, and text formatting.
- Valid links with policy-permitted schemes and attributes.
- Unicode characters, entities, quotes, and multilingual content.
- Content missing closing tags or non-standard markup users might submit.
- Long content and nested structures within limits.
- Previously stored content rendered after the upgrade.

Do not loosen the allowlist merely to restore legacy markup if that markup is unnecessary or unsafe. If a behavior change is a breaking change, update product documentation and notify the feature owner.

### 7.3. Checking Browser and Server Environments

If the sanitizer runs in the browser, test across supported browsers and inspect the final DOM. If the sanitizer runs server-side, test both the server-side parser/DOM implementation and browser parsers when users receive HTML. If both environments use different implementations, test round-trips: sanitize on the server, render in the browser, and verify the final structure still complies with policy.

For mutation XSS, tests must inspect the DOM after browser parsing, serialization, mutation, and rendering. Comparing the output string only against an expected string can miss changes introduced by the browser parser.

## 8. Auditing Stored Content and Distributed Data

If a bypass existed for an extended period, stored rich HTML data may have been processed by the vulnerable version. Upgrading the sanitizer does not automatically fix previously stored content or previously generated caches.

Assess:

- Which content passed through the affected version?
- Is that content re-rendered through the new sanitizer on every read?
- Do HTML caches, search indexes, emails, exports, or static pages hold old output?
- Was content copied to other systems or sent externally?
- Is there evidence users accessed affected content or experienced side effects?

If data must be reprocessed, create a migration plan with backups, batch limits, an audit trail, and rollback capability. Never run a bulk rewrite script directly on production without testing on a data copy and verifying results. If signs of exploitation are found, coordinate with the incident response process to preserve logs and determine impact scope.

Caches must be invalidated or rebuilt if they contain sanitized output created by a vulnerable version. Check CDNs, application caches, search indexes, and static renders; if code is updated while stale cached HTML continues to be served, users can still receive unsafe content.

## 9. Deploying the Patch Safely

A controlled rollout should include:

1. Merge updated manifests and lockfiles after CI passes.
2. Build new artifacts from a clean environment, verifying the dependency tree and version inside the artifact.
3. Deploy to staging and run the regression suite with the corresponding browsers/runtime.
4. Roll out via canary or small cohort if supported by infrastructure; monitor render errors, crashes, latency, and XSS alerts.
5. Expand rollout after confirming the sanitizer is not bypassed and valid content still works.
6. Invalidate caches or rebuild content generated from old versions if assessment requires it.
7. Monitor post-deployment and maintain a controlled rollback plan.

Rollback must be weighed carefully: reverting to the vulnerable sanitizer version can reopen the vulnerability. If a rollback is needed due to compatibility errors, prefer disabling rich HTML or applying a verified mitigation while preparing a new build; do not automatically revert to an exploitable package.

## 10. Post-Patch Monitoring and Dependency Lifecycle Management

After deployment, monitor:

- Sanitizer and parser versions running across every service.
- Dependency scanning results and new advisories.
- Abnormal increases in sanitization errors, render errors, or stripped content rates.
- Relevant CSP/Trusted Types alerts and browser reports.
- New call sites using raw HTML or bypassing escaping.
- Drift between manifests, lockfiles, bundles, and production artifacts.

Establish a security advisory intake process, define package owners, set assessment SLAs by severity, and define emergency patch release workflows. For critical dependencies, use an SBOM or inventory to quickly locate affected services. Maintain version pinning/lockfiles for reproducible builds and check dependencies in CI.

Do not automatically upgrade every production dependency to the latest version without compatibility testing; however, do not delay verified security patches without justification and mitigation. Maintain a documented risk decision, owner, and remediation deadline.

## 11. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Updating only the manifest without checking lockfile/bundle | Production may still run the old version. | Verify the dependency tree and actual artifacts. |
| Updating only the direct sanitizer | Underlying parser/DOM dependencies may still contain flaws. | Cross-check advisories and update compatible related dependencies. |
| Writing custom regex to strip bypass payloads | Misses parser variants and creates a false sense of security. | Apply upstream patches or temporarily disable rich HTML. |
| Loosening allowlist so legacy content displays again | Exposes risky tags/attributes. | Allow only constructs with product need and test separately. |
| Testing only the sanitizer's returned string | Misses browser parser mutations. | Inspect the final DOM in the browser. |
| Testing only the bypass without testing valid content | Patch may break rich-text features. | Run both security regression and compatibility suites. |
| Updating code only while keeping old caches | HTML produced by the vulnerable version continues to be served. | Evaluate and invalidate/rebuild caches. |
| Rolling back to an exploitable version | Reopens the vulnerability. | Disable rich HTML or use verified mitigations while fixing rollout issues. |
| Treating CSP as a sanitizer patch | Sinks and data may still remain unsafe. | Fix dependencies, pipelines, and safe sinks; CSP is supplemental. |

## 12. Bypass Response Checklist

1. Are the advisory, package, affected versions, and fixed version recorded from official sources?
2. Have all sanitizer usage sites been located, including client, server, workers, email, preview, and export?
3. Have transitive dependencies, DOM implementations, lockfiles, and actual bundles been verified?
4. Have configurations, allowlists, namespaces, URL policies, and custom hooks been reviewed?
5. If immediate patching is impossible, has rich HTML been disabled or restricted with a reliable mitigation, owner, and deadline?
6. Were manifests and lockfiles updated via the package manager without manually editing resolved versions?
7. Does CI perform a clean build and verify the actually packaged version?
8. Do regression tests reproduce the bypass, inspect the browser DOM, and verify side effects?
9. Do compatibility tests verify valid content, Unicode, links, and required product markup?
10. Have stored data, caches, exports, and artifacts generated during the exposure window been reviewed?
11. Does the rollout include staging/canary, monitoring, cache invalidation, and a rollback plan that does not reopen the flaw?
12. Are advisory tracking, SBOM/inventory, ownership, and SLAs in place for future patches?

When a sanitizer has a bypass, address it across dependencies and the entire data flow through to browser sinks. Verify affected versions, upgrade to the official fixed release, audit configurations and parser dependencies, and prove the fix with regression tests on real DOMs. While waiting for a patch, reduce exposure by pausing rich HTML or applying verified mitigations; never replace a fix with makeshift regex. After deployment, inspect legacy data and caches, monitor dependency drift, and maintain an advisory intake process so fixes stay applied everywhere.
