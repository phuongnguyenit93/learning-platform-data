# Reviewing Encoder, Sanitizer, and Parser Libraries

## Objectives

Applications routinely rely on libraries to encode outputs, sanitize rich HTML, parse HTML/XML/JSON/URLs, process file uploads, and transform content. These libraries sit directly on the boundary between untrusted data and how the system interprets that data. A poor selection, outdated version, or overly permissive configuration can turn a protective layer into a weakness: an encoder used in the wrong context, a sanitizer missing a dangerous construct, or a parser exploited to exhaust CPU/memory or read unexpected resources.

Reviewing libraries goes beyond merely checking for CVEs. You must verify that the library solves the exact problem, is actively maintained and reliably distributed, matches the semantics of the target runtime and browsers, is configured with an allowlist, enforces resource limits, and is invoked properly everywhere. A well-built library can still be misused; a library with no public advisories may still fail your threat model or be abandoned.

This lesson focuses on three groups:

- **Encoder:** transforms data into a safe representation for a specific output context, such as HTML text, HTML attributes, JavaScript strings, URL components, or CSS values.
- **Sanitizer:** parses and removes or normalizes disallowed structures, typically used when a product must accept a subset of HTML or rich content formats.
- **Parser:** reads data according to a format's grammar such as HTML, XML, JSON, URLs, images, or archives; parsers must have input size, complexity, entity/reference, and resource usage controls.

After this lesson, learners will be able to:

1. Build an inventory of direct and transitive encoders, sanitizers, and parsers in an application.
2. Evaluate suitability, maintainability, provenance, and supply chain risks of dependencies.
3. Distinguish the guarantees of encoders, sanitizers, and parsers; select the right tool for the right context.
4. Review allowlist configurations, URL schemes, namespaces, SVG handling, and parser features.
5. Design limits for size, depth, execution time, memory, and element counts.
6. Monitor advisories, assess exploitability, and plan upgrades.
7. Build regression tests for encoding, sanitization, parser edge cases, and browser behavior.
8. Record review evidence, ownership, risk acceptance decisions, and periodic review schedules.

## 1. Why Must These Libraries Be Reviewed?

### 1.1. They Process Data at Trust Boundaries

Encoders, sanitizers, and parsers frequently receive data from requests, databases, file uploads, external APIs, or user-generated content. Their output may go directly into browsers, filesystems, logs, API responses, or another parser.

Failures can occur across multiple layers:

- A context-mismatched encoder allows characters to break out of HTML attributes or JavaScript strings.
- A sanitizer fails to recognize a dangerous element, attribute, namespace, or URL scheme.
- A parser suffers from memory corruption, stack exhaustion, or unexpected entity processing.
- The parser and browser interpret the same markup differently, causing the sanitizer to miss structures after browser HTML recovery.
- A library depends on another package with vulnerabilities or compromised publishing credentials.
- The application invokes the right library, then modifies, decodes, or concatenates its output, invalidating the guarantees.

### 1.2. One Dependency Can Play Multiple Roles

The same package may provide both a parser and a serializer, or a sanitizer may embed an internal parser. A framework may pull in parsers across multiple transitive dependency layers without the development team calling them directly.

Consequently, the inventory must include:

- Direct dependencies declared in manifests.
- Transitive dependencies pinned in lockfiles.
- Packages dynamically loaded by frameworks or plugins.
- Runtime or browser APIs used as parsers or serializers.
- Native libraries or binaries invoked via bindings.
- External services performing sanitization, parsing, or conversion.
- Versions packaged inside containers, serverless images, or desktop/mobile clients.

Do not just grep for package names in source code. Inspect dependency trees, lockfiles, SBOMs, or built artifacts to identify what is actually deployed.

### 1.3. Risks Are Not Limited to CVEs

Reviews must also evaluate:

- **Correctness:** does the library handle the grammar and context accurately?
- **Security design:** are defaults safe, and can configurations restrict capabilities?
- **Maintenance:** are there releases, issue triage, and security updates?
- **Supply chain:** are the package, maintainers, repository, and artifacts trustworthy?
- **Compatibility:** is behavior consistent with supported browsers and runtimes?
- **Performance:** can anomalous inputs spike CPU, memory, or queues?
- **Governance:** who owns it, who tracks advisories, and who approves upgrades?

## 2. Building an Inventory and Scoping Usage

### 2.1. Identifying Direct and Transitive Dependencies

Collect package lists from manifests and lockfiles across every application, worker, CLI, build tool, and service. For each package, document:

- Name and ecosystem.
- Resolved version.
- Direct or transitive dependency.
- Runtime or build-time.
- Components calling the package.
- Actual functionality utilized.
- Deployed artifact version and origin.
- Responsible owner.

Build-only dependencies can still affect released outputs or artifacts. Do not overlook build plugins, code generators, bundlers, or source-map processors if they participate in the release pipeline.

### 2.2. Mapping Data Flows

Link each dependency to its data sources and sinks:

| Library group | Source | Sink or outcome |
|---|---|---|
| HTML encoder | User fields, template data | HTML text or attributes |
| JavaScript encoder/serializer | API data, server-rendered state | Script contexts or JSON data blocks |
| URL encoder/parser | Queries, redirects, links, resource URLs | `href`, `src`, navigation, or HTTP clients |
| CSS handling | Themes, style customization | `style` attributes or stylesheets |
| HTML sanitizer | Rich text, comments, CMS | Rendered HTML fragments |
| XML parser | Uploads, integration messages | DOM/tree or transformed output |
| JSON parser/serializer | APIs, queues, configs | Object models or responses |
| Image/document parser | File uploads | Thumbnails, previews, or converted files |
| Archive parser | Uploaded packages | Files extracted into storage |

Note whether data passes through multiple parsers. For instance, HTML is sanitized and inserted into a template, then the frontend passes it to `innerHTML`; or XML is parsed and serialized into HTML. Every step represents a boundary requiring review.

### 2.3. Classifying Criticality

Prioritize dependencies by:

- Exposure to untrusted data.
- Ability to produce active outputs like HTML, scripts, URLs, or CSS.
- Privilege level of the process or origin consuming the output.
- Prevalence of the dependency across applications.
- Remote or unauthenticated exploitability.
- Ability to enforce resource limits and isolate the parser.
- Difficulty of replacing or upgrading the library.

A parser handling all backend file uploads typically carries higher priority than an encoder used strictly for fixed internal strings. A sanitizer used in an admin preview can have high impact when privileged users view content authored by others.

## 3. Reviewing Encoders

### 3.1. Encoders Must Match the Context

No single generic encoder is safe everywhere. Select libraries by exact output context:

| Context | Requirement |
|---|---|
| HTML text node | Encode special characters for HTML text |
| HTML attribute | Encode for attribute context and always quote attributes |
| JavaScript string | Avoid concatenating data into code; if mandatory, use a dedicated JS-context serializer/encoder |
| URL component | Encode components per URL rules; validate URLs and schemes separately |
| CSS value | Prefer enums/schemas; if needed, use CSS-aware handling |
| JSON | Use a JSON serializer; after parsing, still render per target context |
| Shell argument | Pass arguments separately; never use HTML/URL encoders to protect shells |

A library labeled an HTML encoder is not automatically safe for script blocks, style blocks, or URL schemes. Review exact APIs and the contexts each API guarantees to support.

### 3.2. Checking Contracts and Semantics

Read the encoder documentation to determine:

- Exact supported contexts.
- Which characters are encoded and what representation is produced.
- Handling of Unicode, surrogates, invalid sequences, and null bytes.
- Whether text nodes are distinguished from attributes.
- Whether both single and double quotes are encoded when required.
- Whether it handles URL components or full URLs.
- Whether input is normalized prior to encoding.
- Behavioral differences between server and browser runtimes.
- Potential for double-encoding or inconsistent decoding.

Do not judge safety by function names like `escape`, `encode`, or `sanitize`. Inspect the API contract, official examples, and the library's test suite.

### 3.3. Separating Encoding from Validation

Encoding protects representation inside a target context. It does not validate whether data meets business rules.

For example, HTML encoding does not prove a URL uses HTTPS or belongs to an allowlisted hostname. URL encoding does not prove a path stays inside an allowed directory. JSON serialization does not prove an object lacks secrets.

Review two separate questions:

1. Is the value permitted by the schema and policy?
2. If permitted, how is it safely represented within the specific sink?

### 3.4. Avoiding Premature Encoding and Double-Encoding

Do not store an HTML-encoded string and reuse that representation everywhere. The same data might appear in HTML, email, JSON, logs, or CSV; each sink has distinct rules.

The preferred pattern is:

~~~text
Canonical application data
        |
        +----> HTML text encoder ----> HTML text node
        |
        +----> Attribute encoder ---> quoted attribute
        |
        +----> JSON serializer ------> JSON response
        |
        +----> URL component encoder -> URL component
        |
        +----> Log serializer -------> structured log
~~~

Never decode an untrusted string merely for prettier display before sending it to a sink. Any decoding step can alter characters and reintroduce structures that must be evaluated as a trust boundary.

### 3.5. Reviewing APIs and Call Sites

Locate all call sites and verify:

- Correct function for the context.
- Correct order of parsing, validation, and encoding.
- No raw output bypasses.
- No decoding after encoding prior to rendering.
- No arbitrary disabling of template or framework escaping.
- No safe/trusted wrappers marking raw input as trustworthy.
- No markup appended after partial encoding.
- Error paths and fallback paths also apply encoding.

Pay special attention to internal helpers. A helper named `safeHtml` could be misused in a URL or JavaScript context if its contract is unclear.

## 4. Reviewing HTML Sanitizers

### 4.1. Determine Whether the Product Truly Needs HTML

If only plain text is needed, store and render text via text APIs or template auto-escaping. Accept rich HTML only when backed by a clear business requirement such as an article editor or formatted content.

Each feature needs its own policy:

- Which elements are allowed?
- Which attributes are allowed?
- Which URL schemes and hosts are allowed?
- Are images, iframes, SVGs, or embeds permitted?
- Are inline styles or classes allowed?
- Are `target`, `rel`, or accessibility attributes needed?
- Is the content displayed in browsers, emails, PDFs, or multiple sinks?

Do not enable all sanitizer features simply because the package supports them.

### 4.2. Prefer Allowlists

A sanitizer should start from a minimal allowlist containing:

- Elements required for the use case.
- Attributes required on each specific element.
- Permitted URL schemes and resource origins.
- Supported namespaces.
- Permitted CSS properties/values if styling is supported.
- Rules for handling links, `target`, and `rel`.
- Policies for SVG, MathML, `iframe`, `object`, and `embed`.

Blocklists of individual dangerous tags are generally insufficient because HTML supports many elements, attributes, namespaces, and browser markup recovery behaviors.

### 4.3. Verify the Sanitizer Uses a Proper Parser

An HTML sanitizer must understand HTML parser behavior, malformed markup, namespaces, and attributes. Regexes or string replacements cannot accurately simulate how browsers build a DOM.

Review:

- The parser used by the sanitizer.
- Parser version and browser compatibility.
- Handling of malformed nesting and duplicate attributes.
- Handling of SVG/MathML namespaces.
- URL parsing and scheme normalization.
- Entity decoding and reserialization.
- Mutation XSS or parser differentials.
- Behavior when fragments are inserted into different documents.

Results should be evaluated by re-parsing in target browser contexts, not merely by comparing output strings.

### 4.4. Checking URL Policies

A sanitizer might permit `href` or `src` yet still require URL policy verification. Inspect:

- Permitted schemes.
- Relative URLs and protocol-relative URLs.
- Host allowlists when external resources are permitted.
- Credentials/userinfo inside URLs.
- Ports and redirect behaviors.
- Whitespace, control characters, and unusual encodings.
- Whether canonicalized URLs alter schemes or hosts.

Do not rely on simple regexes to verify hostnames. Use standard URL parsers and explicit policies.

### 4.5. Do Not Arbitrarily Modify Post-Sanitization Output

A sanitizer produces a fragment conforming to a policy. If the application subsequently adds attributes, alters `href`, concatenates strings, decodes entities, or moves nodes into another context, the original guarantees can break.

If transformations are needed:

1. Perform them on a structured DOM/model.
2. Validate new values against policy.
3. Never add event handlers or out-of-allowlist resource sinks.
4. Re-sanitize the final fragment if changes could affect structure.
5. Render into the exact context evaluated by the policy.

Never mark a raw string as trusted HTML just because it passed through a helper earlier.

### 4.6. Testing Mutation XSS and Parser Differentials

A fragment can be parsed one way by the sanitizer and re-parsed differently by the browser once inserted into a document. Reviews must check:

- Differences between the sanitizer parser and browser parsers.
- Whether malformed markup generates new nodes upon re-parsing.
- Whether namespace switching creates out-of-policy elements or attributes.
- Whether entities/references are decoded further in downstream steps.
- Whether DOM mutations expose new sinks.
- Whether fragments change behavior inside `table`, `select`, `template`, or `SVG` contexts.

Do not test output strings alone. Inspect the live DOM after rendering and after hydration or mutation steps.

## 5. Reviewing Parsers

### 5.1. Parsers Are an Attack Surface

Parsers process complex grammars and often traverse numerous states. Crafted inputs can cause:

- CPU exhaustion or high-complexity algorithmic stalls.
- Memory exhaustion.
- Stack exhaustion from deep nesting.
- Entity expansion or external resource fetches.
- Decompression bombs.
- Buffer overflows or memory corruption in native code.
- Parser differentials altering structure.
- Path traversal during archive extraction.
- File reads or network access if external references are enabled.

Evaluate parsers based on data types, untrusted exposure, and the privileges of the parsing process.

### 5.2. Size and Complexity Limits

Apply limits at multiple layers:

- Request body size prior to parsing.
- File size and decompressed size.
- Node, element, attribute, or token counts.
- Nesting depth.
- Entity/reference counts or expansions.
- Frame, page, entry, or record counts.
- Total parse duration.
- CPU and memory quotas.
- Concurrent parse jobs.
- Redirect or external fetch counts if supported.

Capping input bytes is insufficient if the parser decompresses or expands data. Limit the representation after decoding/decompression as well.

### 5.3. XML Parsers

If the application does not require DTDs or external entities, disable them. Verify:

- External general/parameter entities.
- DTD loading.
- XInclude or similar mechanisms.
- External schema resolution.
- Parser network access.
- Entity expansion and nesting.
- Whether parser error messages leak paths or content.
- Limits on input, depth, entities, and execution time.

Do not allow XML parsers to access the filesystem or network simply because library defaults enable it. If schemas are needed, use managed local schemas and never resolve arbitrary URLs from documents.

### 5.4. JSON Parsers

JSON parsers also require limits:

- Body size.
- Object/array depth.
- Element count.
- String and key lengths.
- Numeric ranges and overflow behavior.
- Duplicate key handling.
- Invalid Unicode or encoding handling.
- Error messages and parse positions.

Runtimes can handle duplicate object keys differently. If data is signed, validated, or used in authorization, ensure the parser and serializer share consistent semantics. Never allow two components to interpret the same JSON differently.

### 5.5. HTML and URL Parsers

HTML parsers must be tested against malformed markup, namespaces, and browser compatibility. URL parsers must normalize schemes, hostnames, ports, userinfo, and percent-encoding per standards.

Never parse HTML/URLs manually using regex or string splitting. Never assume parser output is safe output; a parser merely builds syntax structures, whereas sanitizers and policies decide which structures are permitted.

### 5.6. Image, Archive, and Document Parsers

For file uploads:

- Choose actively maintained parsers.
- Verify formats via actual content and decoding.
- Cap pixels, frames, pages, entries, and decompressed bytes.
- Process inside least-privileged workers.
- Block parsers from fetching external resources unless strictly needed.
- Re-encode or convert to supported formats when appropriate.
- Quarantine files before publishing.
- Securely delete temporary files after processing.

Archive extraction must validate canonicalized paths, symlinks, absolute paths, path traversal, duplicate names, and total decompressed size. Never extract directly into directories holding executables or other tenants' data.

## 6. Evaluating Dependency Quality and Trustworthiness

### 6.1. Maintenance Status

Assess:

- Most recent release date and release cadence.
- Security issue response activity.
- Open issue and pull request backlogs.
- Number of maintainers with publish rights.
- Clarity of the security policy.
- Support for current runtime versions.
- Compatibility with supported browsers or platforms.
- Roadmap and deprecation plans.
- Any upstream-recommended forks or successors.

Do not rely solely on commit counts or popularity metrics. A low-churn project may simply be mature; however, security-critical parsers and sanitizers require clear vulnerability response processes.

### 6.2. Provenance and Supply Chain

Verify package sources and artifacts:

- Does the package match the official namespace and repository?
- Are there similarly named packages or typosquatting risks?
- Do release artifacts originate from the expected pipeline?
- Are there valid checksums, signatures, or provenance/attestations?
- Do install scripts execute arbitrary code or download extra binaries?
- Does the package carry unnecessary or suspicious dependencies?
- Are publishing privileges concentrated in a single account?
- Are maintainer accounts and release tokens protected?
- Are internal mirrors/caches and source controls enforced?

Lockfiles pin the dependency graph but do not prove a package is trustworthy or vulnerability-free. SBOMs aid inventory tracking but do not replace provenance and behavior reviews.

### 6.3. Licensing and Operational Viability

Confirm licenses align with organizational policies, distribution terms, and attribution requirements. Evaluate package size, native bindings, platform support, build reproducibility, and internal patching feasibility.

A library that is hard to upgrade due to unstable APIs or missing tests creates prolonged operational risk. Document migration costs and alternatives before the dependency becomes critical path.

### 6.4. APIs and Default Behaviors

Read documentation and source code as needed to understand:

- Whether the default policy is allowlist-based or permissive.
- Whether external entities, remote fetches, or plugins are enabled by default.
- Whether default resource limits exist.
- Whether the error mode is fail-open or fail-closed.
- Whether parse errors silently fall back.
- Whether APIs distinguish trusted vs. untrusted data.
- Whether context-specific encoding is supported.
- Whether unexpected mutations or normalizations occur.

Prefer APIs with explicit contracts, safe defaults, and minimal policy configuration surface. If numerous wrappers are required just to avoid dangerous behavior, evaluate whether the dependency is appropriate.

## 7. Tracking Advisories and Assessing Vulnerabilities

### 7.1. Monitoring Sources

Use sources suited to your ecosystem:

- Official project security advisories.
- Package registry and ecosystem advisory databases.
- CVE/NVD or trusted vulnerability databases.
- GitHub/GitLab security advisories published by the project.
- Release notes and changelogs.
- Vendor bulletins for runtimes or native dependencies.
- Organizational scanners and SBOM inventories.

Do not track only direct packages. A vulnerability can reside in a transitive parser used by a sanitizer or framework.

### 7.2. Do Not Rely Solely on Severity Scores

When an advisory arrives, evaluate:

- Affected versions and patched versions.
- Whether the component is actually deployed.
- Whether the vulnerable code path is reachable/invoked.
- Whether attackers can control the inputs.
- What privileges or network access the parser runs with.
- Whether exploitation is remote or requires prior privileges.
- Whether mitigations are currently active.
- Which data and tenants could be impacted.
- Whether public exploits or active exploitation evidence exist.
- Upgrade compatibility and which regression tests must run.

Severity scores assist triage but cannot replace reachability and application impact analysis.

### 7.3. Advisory Handling Workflow

A structured workflow may include:

1. Receive alert and identify package/version.
2. Cross-check lockfiles, SBOMs, and deployed artifacts.
3. Locate call sites and incoming data types.
4. Read the advisory, impact scope, and available patches.
5. Prioritize based on exploitability, impact, and exposure.
6. Choose to upgrade, configure mitigations, or replace the dependency.
7. Run functional, security regression, and performance tests.
8. Deploy via a rollback-capable rollout.
9. Verify the deployed version post-release.
10. Record decisions, evidence, and the next review date.

If an upgrade cannot proceed immediately, document the rationale, owner, mitigations, deadline, and risk acceptance terms. Never allow open-ended exceptions.

### 7.4. Handling Unmaintained Dependencies

When upstream stops maintaining a package:

- Assess criticality and exposure.
- Check for community- or upstream-recommended forks or successors.
- Estimate migration effort.
- Isolate the dependency inside a sandboxed worker during transition if needed.
- Restrict inputs and process privileges.
- Expand regression testing and monitoring.
- Set a replacement deadline.

An internal fork can serve as a temporary measure, yet it creates ongoing obligations for patching, reviewing, and releasing. Do not treat patching one CVE yourself as a long-term substitute for upstream maintenance.

## 8. Review Workflow for Encoders, Sanitizers, and Parsers

### 8.1. Step 1: Identify Use Case and Threat Model

Document data sources, attacker control, parser/context, output sinks, process privileges, and impact upon mishandling. Determine whether the application requires plain text, rich HTML, URLs, JSON, or file parsing.

### 8.2. Step 2: Confirm Dependency Suitability

Match required capabilities against official APIs. Never use a sanitizer in place of context-specific encoders everywhere; never use a parser to enforce security policies; never use a URL encoder to validate URLs.

### 8.3. Step 3: Review Version and Provenance

Check package name, version, lockfile, registry, provenance, license, transitive dependencies, and advisories. Identify the running artifact rather than relying solely on manifest declarations.

### 8.4. Step 4: Review Configuration

Inspect allowlists, defaults, parser features, external references, resource limits, error behaviors, trusted types, and context-specific APIs. Store policies in versioned configurations with assigned owners.

### 8.5. Step 5: Review Call Sites

Search all call sites, wrappers, and fallbacks. Trace source-to-sink data flows, post-encode decoding, raw HTML bypasses, and post-sanitization mutations. Identify all views or endpoints sharing the dependency.

### 8.6. Step 6: Security and Compatibility Testing

Execute tests covering contexts, malformed inputs, Unicode, boundaries, parser complexity, resource limits, browser behavior, and application regressions. Test across the supported runtime/browser matrix.

### 8.7. Step 7: Decision and Documentation

Record pass/fail status, residual risks, mitigations, owner, deadline, approved version, and triggers for the next review. If the dependency is unsuitable, create a replacement plan.

## 9. Minimum Test Suite by Library Type

### 9.1. Encoder

- HTML text and attributes containing quotes, ampersands, and angle brackets.
- Unicode, invalid sequences, and surrogate edge cases.
- Double-encoding and inconsistent decoding.
- JavaScript strings and data embedded inside HTML.
- URL components, with scheme and hostname validation separated.
- CSS values unable to inject properties or out-of-policy URLs.
- Error paths and fallbacks that do not bypass the encoder.
- Serialized output parsed within the target context.

### 9.2. Sanitizer

- Allowlisted tags and attributes.
- Out-of-allowlist tags and attributes.
- Event handlers and disallowed URL schemes.
- Malformed nesting, duplicate attributes, and entities.
- SVG/MathML namespaces if supported.
- External resources, `iframe`, `object`, and `embed`.
- `style` attributes and CSS URLs.
- Mutation XSS and parser differentials.
- Fragments rendered inside varied container contexts.
- Post-render DOM free of out-of-policy nodes/attributes.

### 9.3. Parser

- Empty, malformed, and truncated inputs.
- Large inputs, deep nesting, and high element counts.
- Entity expansion or external references.
- Decompression ratios and archive entry counts.
- Anomalous Unicode/encodings.
- Duplicate keys and numeric boundaries.
- Timeouts, memory quotas, and cancellation.
- Parser errors not leaking paths, secrets, or sensitive content.
- Workers lacking unauthorized network/filesystem access.
- Consistent parse and serialize outputs across components.

### 9.4. Post-Upgrade Regressions

Every version upgrade must re-run contract-based tests, not merely smoke tests. Check for behavior shifts in defaults, output serialization, error handling, parser recovery, URL policies, or resource limits.

If replacing a sanitizer, re-test the DOM inside browsers. If replacing a parser, test downstream consumers. If replacing an encoder, test actual rendering contexts rather than just encode-function unit tests.

## 10. Example Dependency Review Record

A review record should contain:

| Field | Example content |
|---|---|
| Dependency | Package name and ecosystem |
| Version | Resolved version and deployed version |
| Role | HTML sanitizer / XML parser / HTML encoder |
| Data handled | User-authored rich text |
| Call sites | Editor save, article render, admin preview |
| Trust boundary | User input to browser DOM |
| Upstream | Official repository and registry |
| Maintenance | Release activity, security policy, supported runtimes |
| Advisories | Scan results and affected scope |
| Configuration | Allowlists, parser features, resource limits |
| Tests | Unit, integration, browser, malformed inputs |
| Decision | Approved / approved with conditions / replace |
| Owner | Responsible team or individual |
| Review date | Next scheduled review date |
| Exception | Residual risk, mitigation, and expiration |

Example decision:

~~~text
Dependency: html-sanitizer-library
Role: Sanitize user-authored rich text
Input: Untrusted article body
Output: HTML fragment rendered in article and moderation views
Policy: Allowlisted tags and attributes; no script, event handlers,
        arbitrary iframe, object or embed
Parser: Maintained HTML parser; SVG disabled
Limits: Request size, fragment size, node count and processing timeout
Tests: Malformed HTML, URL schemes, namespace, browser DOM and regression
Decision: Approved with conditions
Conditions: Keep dependency current; review advisories monthly;
            re-run browser suite after parser or policy changes
Owner: Application Security / Content Platform
~~~

Records must reflect the real system; the example above only illustrates the record structure.

## 11. Version Management and Safe Upgrades

### 11.1. Lockfiles and Reproducibility

Commit lockfiles per ecosystem conventions to pin dependency graphs. Use deliberate version ranges and clear update rules. Never auto-upgrade production packages without tests.

Lockfiles do not prevent compromised packages or new vulnerabilities. They clarify exact resolved versions and improve build reproducibility.

### 11.2. Upgrade Workflow

- Read release notes and migration guides.
- Check security advisories for both old and new versions.
- Review changes to APIs, defaults, and parser behavior.
- Upgrade on a dedicated branch.
- Run unit, integration, and browser tests.
- Run performance and resource-limit tests for parsers.
- Inspect the SBOM and built artifacts.
- Roll out progressively by environment with a rollback plan.
- Verify deployed versions post-release.

Do not upgrade only direct packages if transitive dependencies still pin a vulnerable parser. Inspect the resolved graph.

### 11.3. Internal Patches and Version Pinning

Version pinning helps stabilize rollouts, but must never be used to delay security patches indefinitely. When pinning is required, document the reason, owner, deadline, and unpinning criteria.

Internal patches require:

- Clear source diffs.
- Security review.
- Tests reproducing the bug.
- Tests confirming valid behavior remains intact.
- Tracking for upstream fixes.
- A plan to drop the patch once an official release is available.

### 11.4. Rollback and Compatibility

Upgrading sanitizers/parsers can alter outputs and impact legacy content. Prepare:

- Data snapshots or versioning if transformations could modify stored content.
- Rollback artifacts.
- Monitoring for parse errors and rendering regressions.
- Plans for handling content that is no longer valid.
- Producer/consumer compatibility when multiple services share schemas.

Never automatically re-sanitize an entire database with a new version without assessing impact and ensuring backups/rollback plans exist.

## 12. Governance and Accountability

### 12.1. Ownership

Every critical dependency needs an owner responsible for:

- Tracking advisories and releases.
- Maintaining inventories/SBOMs.
- Reviewing configurations and call sites.
- Approving versions.
- Running regression tests.
- Managing exceptions and deadlines.
- Replacing the dependency if upstream ceases maintenance.

Do not leave security-critical dependencies without clear ownership.

### 12.2. Review Cadence

Schedule reviews:

- When adding a new dependency.
- Upon major/minor version or API changes.
- When updating parsers, sanitizer policies, or output contexts.
- Upon security advisories or incidents.
- When runtime/browser support matrices change.
- Periodically based on criticality.

Parsers processing untrusted files or sanitizers running on public content generally require tighter monitoring than build/test-only libraries.

### 12.3. Exceptions and Risk Acceptance

If a dependency cannot yet be replaced or upgraded, the exception must document:

- Technical/business justification.
- Version and usage scope.
- Affected data and endpoints.
- Exploitability.
- Active mitigations.
- Approving owner.
- Deadline and review triggers.
- Closure criteria.

Never record "accepted" without an owner and expiration date. If risk changes—for example, an endpoint starts accepting public input—re-evaluate immediately.

### 12.4. Audit Evidence

Store:

- Dependency inventories and SBOMs.
- Deployed versions.
- Advisory scan results.
- Review checklists and decision records.
- Configuration/policy versions.
- Test reports and regression results.
- Upgrade PRs or release references.
- Exceptions and approval records.
- Review dates and owners.

Evidence must clearly show how decisions were reached. Do not store secrets, sensitive raw payloads, or real uploaded files inside review records unnecessarily.

## 13. Common Mistakes

- **Checking only CVEs:** overlooks misused APIs, weak configurations, or unmaintained dependencies.
- **Checking only direct packages:** vulnerable parsers often hide inside transitive dependencies.
- **Trusting lockfiles for safety:** lockfiles pin versions but do not verify provenance or absence of bugs.
- **Using one encoder for all contexts:** HTML, JavaScript, URLs, and CSS have distinct semantics.
- **Using sanitizers instead of output encoding:** sanitizers fit rich-content policies; plain text output still needs encoding.
- **Using parsers as security policies:** parsers build structure; they do not decide which structures are allowed.
- **Relying on regex to sanitize HTML/URLs:** regexes cannot accurately emulate parser grammars.
- **Allowing excessive tags/attributes:** expands the attack surface unnecessarily.
- **Ignoring SVGs/namespaces:** sanitizers often need separate namespace policies.
- **Failing to bound parsers:** oversized or deeply nested inputs can exhaust resources.
- **Testing only output strings:** overlooks DOM/browser interpretation and parser differentials.
- **Modifying post-sanitization output:** can reintroduce dangerous structures.
- **Skipping call site reviews:** good libraries can still be misused or bypassed.
- **Upgrading without regression tests:** altered parser behaviors can break policies.
- **Pinning versions indefinitely:** keeps known vulnerabilities alive.
- **Forking without ownership:** creates sustained security patch maintenance burdens.
- **Lacking owners or review schedules:** advisories get missed.
- **Storing secrets in evidence:** review records themselves become leak vectors.

## 14. Review Checklist

Before approving or upgrading an encoder, sanitizer, or parser, verify:

- [ ] Inventory exists covering direct, transitive, and deployed artifacts.
- [ ] Each dependency has an assigned owner and explicit use case.
- [ ] Data sources, trust boundaries, parsers/contexts, and sinks are mapped.
- [ ] Encoders match exact contexts; no single generic encoder is reused blindly.
- [ ] Validation, canonicalization, sanitization, and encoding are clearly separated.
- [ ] Sanitizers use proper parsers, minimal allowlists, and explicit URL policies.
- [ ] SVG, namespaces, `iframe`, `object`, `embed`, and CSS are handled per use case.
- [ ] Post-sanitization output is never modified or decoded in ways that void guarantees.
- [ ] Parsers disable unnecessary external entities and references.
- [ ] Limits exist for bytes, depth, nodes, entries, decompressed size, CPU, memory, and time.
- [ ] Error handling avoids leaking paths, secrets, or sensitive raw inputs.
- [ ] Package names, registries, provenance, release artifacts, and licenses are reviewed.
- [ ] Maintenance, security policies, runtime support, and advisories are checked.
- [ ] Transitive dependencies and native components are included in scan scope.
- [ ] Tests cover malformed inputs, Unicode, context boundaries, parser differentials, and resource exhaustion.
- [ ] Regression tests run across supported browsers and runtimes.
- [ ] Lockfiles and deployed versions are verified.
- [ ] Upgrades include migration, rollout, and rollback plans.
- [ ] Exceptions specify owners, mitigations, deadlines, and review triggers.
- [ ] Review evidence, SBOMs, test reports, and decisions are stored securely.
- [ ] Re-review schedules exist when dependencies, runtimes, policies, or threat models change.

## 15. Conclusion

Reviewing encoder, sanitizer, and parser libraries is the governance of untrusted data boundaries. Start from use cases and data flows, choose tools by context, verify API contracts and default behaviors, inspect provenance and maintenance health, enforce parser limits, and review all call sites. Monitor advisories across the entire dependency graph, upgrade with regression tests, and record decisions with clear ownership. Encoders do not replace validation, sanitizers are not universal filters, and parsers are not policy engines; the application remains responsible for configuring and invoking each library properly.
