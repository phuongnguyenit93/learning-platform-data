# Writing and Testing a SAST Rule for an Internal API

An API labeled **/internal** often leads development teams to assume all incoming data is trusted. In reality, requests from an API gateway, job queue, another service, a compromised account, or misconfigured network segmentation can still feed uncontrolled data into the backend. If the backend takes a **URL** from a request and invokes an HTTP client to that URL, it can create a **Server-Side Request Forgery (SSRF) risk**. An internal SAST rule must accurately identify **where untrusted data enters**, **where outbound service calls occur**, check the **dataflow between those two points**, and surface cases needing human review without excessive false alarms.

This is the lesson **"Writing and Testing a SAST Rule for an Internal API"**, part of the **Hands-On Exercises** chapter of the **DEVSECOPS_SAST_DAST** module. The overall module objective is **distinguishing SAST and DAST; verifying vulnerabilities with Semgrep, CodeQL, OWASP ZAP, and CI/CD**. This exercise uses **Semgrep** to write a **taint analysis** rule for a **Java/Spring** application, complete with safe/unsafe source fixtures, **ruleid/ok** test annotations, test commands, and CI integration. **CodeQL** is used to contrast dataflow reasoning capabilities; **OWASP ZAP** is used in the runtime verification step against an authorized sandbox.

**Outcomes after this exercise:**

1. Write a **testable security policy**, not just a vague statement like "the API must be secure."
2. Distinguish **source, propagator, sanitizer, sink**, and taint engine scope.
3. Create a well-structured Semgrep custom rule YAML file and a matching-basename Java fixture file.
4. Design **true positive, false positive, false negative, and true negative** cases with expected annotations and positive/negative controls.
5. Use **semgrep test**, **semgrep validate**, **semgrep scan**, JSON/SARIF, and version-appropriate exit codes to test the rule.
6. Analyze why a rule match must not be treated as proven SSRF exploitation, nor a non-match as proven URL safety.
7. Remediate code toward **server-owned destination selection**, checking URL policy, redirects, DNS, network egress, and token forwarding.
8. Integrate the rule into **CI/CD** with a quality gate that only blocks sufficiently confident findings with reports and triage.
9. Produce a review form reporting **scope, accuracy, skipped files, limitations, owner, remediation, and retest**.

> **Safety boundary:** Only inspect authorized source code, repositories, and environments. The lab uses only **example.test**, synthetic fixtures, and Java snippets for Semgrep static analysis; do not execute network calls in fixtures. When verifying SSRF with DAST, use a **controlled internal test sink** in an isolated staging environment. Do not send payloads to metadata endpoints, third-party private networks, production services, or customer data. Commands in this exercise are for learners to execute in a **separate lab workspace**; they **were not executed during the authoring of this document**.

## 1. Deliverables of a Complete Practice Exercise

After practicing, learners should produce a minimal set of artifacts:

~~~text
training-internal-api/
├── rules/
│   ├── internal-api-untrusted-url-to-http.yaml
│   └── internal-api-untrusted-url-to-http.java
├── src/
│   └── main/java/demo/api/InternalPreviewController.java
├── security/
│   ├── rule-review.md
│   └── scan-policy.md
└── .github/workflows/
    └── sast-custom-rule.yml
~~~

This is an **illustrative layout for the learner to create**, not files pre-created in the course. Under STEP 4 of the authoring process, **only the lesson Markdown file is written**; learners can copy code snippets into their own authorized workspace.

### 1.1. Completion Criteria

| Component | Result to Prove |
|---|---|
| Rule YAML | Valid structure, unique ID, Java, severity, clear source/sink |
| Test fixture | At least 3 positive and 3 negative/non-reporting cases |
| Rule unit tests | Semgrep test confirms matches align with annotations |
| Sample project scan | Completes cleanly on the right source, with evidence |
| Triage | One finding reviewed with source→sink trace |
| Fix | No arbitrary URL path to HTTP sink remains; regression tests present |
| CI | Tests rule before scanning; does not ignore scanner errors |
| Documentation | Known FP/FN, engine/version, owner, scope, review triggers |

**Do not mark complete simply for writing YAML.** A practical SAST rule is only trustworthy when run against both **positive fixtures** and **negative fixtures**, minimizing false positives and not silently missing variants within its declared scope.

## 2. Scenario: An Internal API Accepts a URL and Fetches Data

A synthetic service named **catalog-adapter** has an internal endpoint:

~~~http
POST /internal/v1/preview HTTP/1.1
Host: catalog-adapter.example.test
Content-Type: application/json
Authorization: Bearer [SYNTHETIC_SERVICE_TOKEN]

{"documentId":"fixture-001"}
~~~

The application should only fetch data from **services selected by the backend from documentId**, never allowing clients to supply an arbitrary URL. In legacy code, a utility method grabs a query parameter named **url** or a header **X-Callback-Url** and passes it directly into Spring's **RestTemplate.getForObject**.

### 2.1. Why Is the /internal Name Not Enough for Safety?

- A reverse proxy or ingress may be misconfigured.
- Service A may accept external user input and forward it to service B.
- A queue consumer may read spoofed payloads from an untrusted source.
- Service-to-service credentials may leak or be over-privileged.
- The **X-Callback-Url** header is not inherently created by a trusted system.
- The service has network egress to resources normal clients cannot reach.

**SAST signal to look for:** data from a **request source not validated by a destination policy** flowing into the **URL argument** of an HTTP client.

### 2.2. Data Flow in Code

~~~mermaid
flowchart LR
    REQ["HTTP request (url / callback header)"] --> SRC["Source: getParameter / getHeader"]
    SRC --> VAR["Java local variable / assignment"]
    VAR --> SINK["Sink: RestTemplate.getForObject(URL, ...)"]
    SINK --> OUT["Outbound request from server"]
    OUT --> RISK["Possible SSRF impact, context dependent"]
~~~

**This is an SSRF candidate**, not a conclusion of exploitability. Impact depends on routing, allowlists, redirects, DNS, service permissions, and egress. The rule should detect **risky data paths** and ask a reviewer to verify reality.

## 3. Stating the Policy Before Writing the Rule

A sufficiently concrete policy:

> When a Java method obtains a URL from **HttpServletRequest.getParameter("url")** or **HttpServletRequest.getHeader("X-Callback-Url")**, that value must not be passed (including via variable assignments within the same method) into the URL argument of **RestTemplate.getForObject** without verifying the backend chose the destination under a strict policy. In the lab, the SAST rule initially **flags every source→sink flow** for review; it does not evaluate runtime controls on its own.

The names **url** and **X-Callback-Url** are **conventions of this synthetic internal API**. In real applications, sources must expand to **RequestBody DTOs, @RequestParam, @RequestHeader, JSON fields, message queues, databases, or deserialization** wherever untrusted input enters.

### 3.1. Distinguishing Rule Scope from the Full Security Requirement

| Aspect | Real-World Requirement | Lab Rule Scope |
|---|---|---|
| Security requirement | Prevent clients from choosing outbound destinations outside an authorized list | Overall requirement |
| Taint source | Any data controllable by an untrusted party | Only two specific request API calls |
| Taint sink | Any outbound HTTP, URL opener, SDK, browser/network primitive | Initially only RestTemplate.getForObject |
| Sanitization | Server-managed destination; connection-time network checks | **No sanitizer modeled** in initial version |
| Reporting | Classify risk level per threat model | Reports code-flow **candidate** |
| Validation | Test fixtures + authorized runtime tests | Semgrep rule tests + manual triage |

**A small rule scope described honestly is better than a rule claiming to "catch all SSRF" while missing critical sources and sinks.**

### 3.2. Acceptance Criteria for the Lab

1. **Flag** a URL read from request parameter **url** and passed directly to getForObject.
2. **Flag** a URL read from request header **X-Callback-Url** and passed to getForObject.
3. **Flag** a URL copied through local variables before reaching the sink.
4. **Do not flag** a URL defined as a backend constant.
5. **Do not flag** data from a source when there is no corresponding sink.
6. **Do not flag** a constant URL even if the same method reads untrusted data.
7. Explicitly note **no guarantee** of catching WebClient, other URI/HTTP libraries, or cross-function flows.
8. **ruleid/ok** annotations match actual test runner outcomes.

## 4. Choosing Semgrep Search Mode or Taint Mode?

Two approaches are easily confused:

### 4.1. Search Mode (Pattern Matching)

~~~yaml
# Rule solely to illustrate the problem with search mode.
rules:
  - id: demo-any-http-call
    languages: [java]
    severity: INFO
    message: "Review any RestTemplate getForObject call"
    pattern: $CLIENT.getForObject($URL, ...)
~~~

This rule matches even:

~~~java
restTemplate.getForObject("https://catalog.example.test/status", String.class);
~~~

It works as an **inventory** of HTTP calls, **not to distinguish trusted from untrusted URLs**.

### 4.2. Taint Mode

~~~text
source -> tainted expression -> assignment/propagation -> sink
                         \
                          -> sanitizer (if accurately modeled)
~~~

**Taint mode** lets you define **sources** and **sinks** separately. A finding is emitted only when the engine infers that a **tainted value flows to a sink**. In Semgrep Community Edition, taint is usually most effective within **a single function/method**, whereas cross-function/interfile analysis depends on engine/edition/version and models; **do not assume CE traces every Spring call chain**.

### 4.3. Choosing Just Enough Complexity

There is no need for Pro-only rules when the goal is testing a **request→local variable→RestTemplate** path within one method. Start with **CE taint**; once fixture tests pass, expand as needed to other APIs/frameworks, and only then consider CodeQL custom queries or Semgrep Pro for deeper dataflow.

## 5. Designing a Rule on Paper: Source, Sink, No Fake Sanitizers

### 5.1. Sources

~~~java
String url = request.getParameter("url");
String callback = request.getHeader("X-Callback-Url");
~~~

In this example, return values from these calls are treated as **untrusted**. Any local variable receiving them carries taint in the simple model.

### 5.2. Sink

~~~java
restTemplate.getForObject(url, String.class);
~~~

The first argument is the **destination URL**. The **String.class** argument specifies the response type, **not the risk source**.

### 5.3. Propagator

~~~java
String url = request.getParameter("url");
String next = url;
String again = next;
restTemplate.getForObject(again, String.class);
~~~

Local assignments are typically handled built-in by the taint engine; custom **pattern-propagators** are not needed yet. **Do not infer** from this that flows through custom wrappers, databases, queues, or other service methods are automatically tracked.

### 5.4. Sanitizer

Do not add sanitizers to v1 of the rule. **A function named validateUrl(url)** does not prove the function is safe. If the team wants to model **ApprovedDestinations.resolve(key)** as a sanitizer, they must review:

- Does the function return a URL from server-owned constants, or merely trim input?
- Is domain matching an exact allowlist, or a substring/suffix easily bypassed?
- Are redirects disabled or re-checked per hop?
- Are DNS/resolved IPs verified at connection time?
- Does the client auto-follow redirects outside the allowlist?
- Are credentials forwarded to unauthorized hosts?
- Is network egress deny actually enforced?
- Are there unit/integration negative tests for safe/unsafe keys?

Until proven, **declare no sanitizers** to avoid systematic false negatives.

## 6. Creating Semgrep Taint Rule v1 (Complete YAML)

Place the following content in **rules/internal-api-untrusted-url-to-http.yaml** in the learner's lab workspace:

~~~yaml
rules:
  - id: internal-api-untrusted-url-to-http
    languages:
      - java
    severity: WARNING
    mode: taint
    message: >-
      Request-controlled URL reaches an outbound HTTP client.
      Review SSRF risk, server-owned destination selection,
      redirect handling, DNS/IP checks, and egress policy.
    metadata:
      category: security
      technology:
        - spring
      cwe:
        - "CWE-918: Server-Side Request Forgery (SSRF)"
      confidence: MEDIUM
      likelihood: MEDIUM
      impact: HIGH
      remediation: >-
        Do not pass request-supplied URLs directly to RestTemplate.
        Map approved destination identifiers to server-controlled URLs.
    pattern-sources:
      - pattern: $REQ.getParameter("url")
        exact: true
      - pattern: $REQ.getHeader("X-Callback-Url")
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $CLIENT.getForObject($DEST, ...)
          - focus-metavariable: $DEST
~~~

### 6.1. Field-by-Field Explanation

| Field | Purpose |
|---|---|
| **rules** | List of rule definitions |
| **id** | Stable identifier used in reports and test annotations |
| **languages: [java]** | Analyzes Java AST |
| **severity: WARNING** | Triage priority; does not prove exploitability |
| **mode: taint** | Enables source→sink flow analysis |
| **pattern-sources** | Two expressions acting as taint sources in the lab |
| **exact: true** | Marks only the matched source expression as tainted, avoiding accidentally tainting subexpressions |
| **pattern-sinks** | Sensitive expressions to detect |
| **focus-metavariable: $DEST** | Treats only the destination argument as the sink component requiring taint |
| **metadata** | Context/CWE/remediation for reviewers; not exploit proof |

**WARNING is chosen deliberately**: this is a detection needing triage. Do not set ERROR/Critical intending to claim the system can reach metadata/internal networks; exploitability must be verified against architecture and controls.

### 6.2. Why Use Ellipses?

The expression **$CLIENT.getForObject($DEST, ...)** allows the method to take additional response type or varargs parameters rather than hardcoding argument count. It can also match a method **of the same name on a non-RestTemplate object**: this is a **known false-positive class** to refine after testing on real codebases.

### 6.3. Declared Limitations of Rule v1

- Tracks only two named sources **url** and **X-Callback-Url** via **getParameter/getHeader**.
- Does not catch **@RequestParam, @RequestHeader, @RequestBody DTOs, JSON, or queue input**.
- Does not catch **getForEntity, exchange, WebClient, Java HttpClient, OkHttp, or URL.openConnection**.
- Does not guarantee tracking cross-method/cross-file calls in Community Edition.
- Does not analyze network egress, DNS rebinding, redirects, or URL resolution.
- Does not imply all matches are exploitable.
- Does not guarantee catching every source-to-sink in Java with complex aliasing/heap/data structures.

## 7. Preparing the Java Fixture: Testing Without Making Network Calls

Semgrep rule tests **analyze source code**, **without compiling or executing HTTP client calls**. Java fixtures can reference Spring/Jakarta types like real code, solely for the parser to recognize Java syntax.

Place **rules/internal-api-untrusted-url-to-http.java** in the same directory as the YAML, **with the same basename** so the test runner finds it automatically per Semgrep convention.

~~~java
package demo.internal;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.client.RestTemplate;

public final class InternalPreviewController {
    private final RestTemplate http;

    public InternalPreviewController(RestTemplate http) {
        this.http = http;
    }

    public String directQuery(HttpServletRequest request) {
        String url = request.getParameter("url");

        // ruleid: internal-api-untrusted-url-to-http
        return http.getForObject(url, String.class);
    }

    public String fromHeader(HttpServletRequest request) {
        String destination = request.getHeader("X-Callback-Url");

        // ruleid: internal-api-untrusted-url-to-http
        return http.getForObject(destination, String.class);
    }

    public String throughLocalAliases(HttpServletRequest request) {
        String url = request.getParameter("url");
        String next = url;
        String again = next;

        // ruleid: internal-api-untrusted-url-to-http
        return http.getForObject(again, String.class);
    }

    public String constantDestination() {
        String url = "https://catalog.example.test/status";

        // ok: internal-api-untrusted-url-to-http
        return http.getForObject(url, String.class);
    }

    public String unusedUntrustedInput(HttpServletRequest request) {
        String candidate = request.getParameter("url");
        String url = "https://catalog.example.test/status";

        // ok: internal-api-untrusted-url-to-http
        return http.getForObject(url, String.class);
    }

    public String noOutboundCall(HttpServletRequest request) {
        String candidate = request.getHeader("X-Callback-Url");

        // No sink; no finding expected for this method.
        return candidate == null ? "missing" : "received";
    }
}
~~~

### 7.1. What Is Being Tested?

- **directQuery** → 1 finding on the getForObject line: query parameter source flows to sink.
- **fromHeader** → 1 finding: header flows to sink.
- **throughLocalAliases** → 1 finding: taint propagates across two local assignments.
- **constantDestination** → 0 findings: backend-fixed URL.
- **unusedUntrustedInput** → 0 findings at sink: source read but not used as destination.
- **noOutboundCall** → no sink, no finding.

**Expectation:** 3 positive annotations and 2 negative annotations directly before sinks; total expected matches for this rule = **3**. This is the **expected test oracle**, not a claim of having run it; if your engine/version yields different results, use test output to find the cause and adjust the rule/fixture.

### 7.2. Why Must Annotations Be on the Exact Line?

Per Semgrep testing guidance, **ruleid: rule-id** expects a finding on the line immediately following the comment, while **ok: rule-id** expects **no** finding on the line immediately following the comment. Place annotations next to the **sink call** rather than the source assignment because the v1 rule uses **focus-metavariable** to report the destination argument at the sink.

### 7.3. Keep Runtime Secrets Out of Fixtures

No real Authorization tokens, internal hostnames, cloud metadata URLs, or production API keys are needed. The host **catalog.example.test** is merely an illustrative marker; no network connectivity is needed when running Semgrep tests.

## 8. Running the Rule Test Suite in an Authorized Workspace

### 8.1. Preconditions Before Running

- Semgrep CLI from a trusted source, pinned to the team's version.
- YAML and Java fixture files with matching basenames in the right directory.
- Rule code-reviewed; no unintended custom script execution.
- Lab workspace free of credentials or PII.
- Learner authorized to use the repository/language code there.

### 8.2. Verifying Tool/Version

~~~bash
semgrep --version
semgrep --help
semgrep test --help
~~~

Newer CLI documentation uses **semgrep test** and **semgrep validate**; older versions may use **semgrep --test** and **semgrep --validate**. Use syntax matching the exact Semgrep version pinned by your team.

### 8.3. Validating YAML/Rule

~~~bash
semgrep validate --config rules/internal-api-untrusted-url-to-http.yaml
~~~

If your pinned version lacks the **validate** subcommand, check **semgrep --validate --config ...** per that version's CLI help. **Do not skip validation failures and proceed to scanning.**

### 8.4. Rule Test Auto-Discovers Same-Named Fixtures

~~~bash
semgrep test rules/
~~~

Per Semgrep docs, the tool pairs fixtures by **rule filename** and **language extension**. For example, **internal-api-untrusted-url-to-http.yaml** pairs with **internal-api-untrusted-url-to-http.java**. The test runner compares actual finding locations against annotations.

### 8.5. When Separating Rules and Fixtures into Different Directories

~~~text
tests/
├── rules/
│   └── java/
│       └── internal-api-untrusted-url-to-http.yaml
└── targets/
    └── java/
        └── internal-api-untrusted-url-to-http.java
~~~

~~~bash
semgrep test --config tests/rules/ tests/targets/
~~~

Semgrep requires **matching directory structure** between rules and targets to pair test files automatically.

### 8.6. Expected Outcome

~~~text
Rule validation: PASS

Fixture test:
  expected ruleid annotations: 3
  expected ok annotations: 2
  unexpected matches: 0
  missed expected matches: 0

Verdict:
  PASS only if test runner reports success.
~~~

**This is an illustrative internal report format, not Semgrep's exact console output.** Read actual output to identify test failures and mismatched file/line locations.

## 9. Moving from Test Fixtures to Scanning an API Project

After rule tests pass, scan the source of an **authorized** Java/Spring repository:

~~~bash
semgrep scan \
  --config rules/internal-api-untrusted-url-to-http.yaml \
  --json \
  --output semgrep-internal-url-results.json \
  src/main/java
~~~

In Windows PowerShell, write the command on one line or use PowerShell's line continuation syntax; trailing backslashes in the example belong to **Bash**, not PowerShell.

### 9.1. What to Verify After Scanning

1. Did the tool load the right YAML file with no duplicate rule IDs?
2. How many **eligible source files** exist vs files actually scanned?
3. Were any files excluded due to **.semgrepignore**, CLI scope, file size, or parser errors?
4. Does the Java code use **RestTemplate** or another HTTP client API?
5. Do results belong to the exact **commit SHA, scan config, and engine version**?
6. Does each finding have a **source→sink** flow in the same method?
7. Are there potential false positives from same-named methods that are not outbound HTTP?
8. Are there out-of-scope issues to feed back into rule evolution?
9. Did the scanner complete cleanly even if 0 findings?
10. Does the repo contain intentionally unsafe test code not yet excluded from production reports?

### 9.2. Do Not Use JSON Results as a File Coverage Inventory

Files with zero findings may not appear in JSON results. Use the **SCM/build manifest** as the denominator, combined with diagnostics on scanned/skipped files. Report **rule quality** and **source coverage** separately.

### 9.3. Choosing Monitor-Only Before Auto-Blocking

A new custom rule should run **monitor-only on a representative set of repos** before becoming a blocking gate. If it triggers heavily on non-Spring REST clients or policy-compliant API wrappers, refine the rule/fixtures before blocking everyone's PRs.

## 10. Reading a Finding as a Hypothesis Needing Verification

Suppose Semgrep reports at:

~~~java
String callback = request.getHeader("X-Callback-Url");
return http.getForObject(callback, String.class);
~~~

The reviewer must ask:

- Where is this header created? Could an upstream client control it?
- Is there a gateway, HMAC, or mTLS guard? Those verify identity, **they do not restrict destination URLs by themselves**.
- Is **http** truly a **RestTemplate**, or a same-named method on a different object?
- Is the URL canonicalized/resolved and policy-checked in a step unseen by the rule?
- Does the outbound client follow redirects? Are there proxies, DNS/IP validation, and egress deny rules?
- Does the client forward Authorization headers or cookies to the chosen destination?
- Could the destination be an internal/private IP?
- Is the flow deployed on a live route with an active feature flag?
- What is the impact on data or service credentials?
- Can it be fixed at the root with **server-owned destination mapping**?

**A Semgrep finding is evidence of a source-code pattern**, not a packet capture or exploit proof.

## 11. Remediating via Server-Owned Destinations

### 11.1. Design Pattern to Avoid

~~~java
String url = request.getParameter("url");
String response = restTemplate.getForObject(url, String.class);
~~~

Here the client arbitrarily chooses the URL for the outbound request.

### 11.2. Controlled Design

Do not accept a URL directly. The API accepts a predefined **destination key**, such as **catalog** or **pricing**. The backend maps the key to a fixed URL from governed configuration:

~~~java
public final class ApprovedDestinationCatalog {
    private static final Map<String, URI> DESTINATIONS = Map.of(
        "catalog", URI.create("https://catalog.example.test/v1/status"),
        "pricing", URI.create("https://pricing.example.test/v1/status")
    );

    public URI resolve(String destinationKey) {
        URI uri = DESTINATIONS.get(destinationKey);
        if (uri == null) {
            throw new IllegalArgumentException("Destination not permitted");
        }
        return uri;
    }
}
~~~

~~~java
public String previewStatus(
        String approvedDestinationKey,
        ApprovedDestinationCatalog destinations,
        RestTemplate http) {
    URI target = destinations.resolve(approvedDestinationKey);
    return http.getForObject(target, String.class);
}
~~~

**This is one design direction**, not sufficient on its own to declare deployment safety. The HTTP client must still restrict **redirects, DNS re-resolution, allowed resolved IPs, TLS/SNI, credential forwarding, and egress policy**; the URLs above are **example.test** markers only.

### 11.3. Why Does the Fix Reduce Risk?

- The client only selects a **bounded key**, not an arbitrary host/scheme/port.
- The server governs destination mappings, reviewed via change control.
- Arbitrary URLs are no longer accepted via headers/JSON/query parameters.
- Negative tests for invalid keys are straightforward to write.
- Egress policies can be aligned to the approved destination list.

### 11.4. Limitations of Rule v1 After Fixing

The specific source rule may **stop alerting** on the new code because the source became a key and the sink receives a URI from a map. That **does not prove SSRF is safely fixed**; reviewers still inspect the destination catalog and network controls via integration tests. **Do not write a fake sanitizer** just to "prettify" scanner results before verification.

## 12. Designing Regression Tests for the Fix

An integration test class includes these cases:

| Case | Input | Expected |
|---|---|---|
| R01 | Destination key **catalog** | Selects server-owned catalog URI |
| R02 | Destination key **pricing** | Selects server-owned pricing URI |
| R03 | Missing key | 4xx/validation error per API contract |
| R04 | Unknown key | Denied, no outbound request |
| R05 | Key with special characters | Denied, not turned into a URL |
| R06 | **X-Callback-Url** header included | Not used as outbound destination |
| R07 | Upstream redirects to another host | Redirect blocked or re-checked against policy |
| R08 | DNS returns IP outside allowed range | Client does not connect |
| R09 | OAuth/Authorization headers | Not forwarded to unauthorized destinations |
| R10 | Network egress deny | Test sink outside allowlist receives no request |
| R11 | Invalid tenant/role | Server privileges cannot proxy unauthorized data |
| R12 | Valid tenant/role | Request to permitted fixture service succeeds with expected data |

**All network tests run only against controlled stubs/sinks in the lab.** You never need to send requests to cloud metadata, localhost admin services, or production resources to "prove" a bug.

## 13. Expanding the Test Matrix: More Than Two Pass/Fail Examples

A good rule must be tested across **multiple syntactic variants**, including cases we **know v1 does not yet support**. Negative cases must include **genuinely safe** code, not merely dangerous code whose source has not yet been modeled.

| ID | Source | Propagation | Sink | v1 Expectation | Assessment |
|---|---|---|---|---|---|
| P01 | request.getParameter("url") | Direct | getForObject | Match | True positive candidate |
| P02 | request.getHeader("X-Callback-Url") | Local variable | getForObject | Match | True positive candidate |
| P03 | getParameter("url") | Two local aliases | getForObject | Match | True positive candidate |
| N01 | Server-owned constant | Local variable | getForObject | No match | True negative |
| N02 | Source present, sink uses another constant | Two variables | getForObject | No match | True negative |
| N03 | Source read but no HTTP client call | None | None | No match | True negative for this rule |
| G01 | @RequestParam String url | Direct | getForObject | Uncertain match | Source coverage gap |
| G02 | @RequestBody DTO.url | Getter | getForObject | Uncertain match | DTO/model gap |
| G03 | JSON node.get("callback") | Getter | getForObject | Uncertain match | Input-model gap |
| G04 | Queue message URL | Map/DTO | getForObject | Uncertain match | Async source gap |
| G05 | request.getParameter("callbackUrl") | Local variable | getForObject | No match per v1 source | Deliberate false-negative class |
| G06 | getParameter("url") | Local | getForEntity | No match per v1 sink | Sink gap |
| G07 | getParameter("url") | Local | exchange | No match per v1 sink | Sink gap |
| G08 | getParameter("url") | Local | WebClient.uri | No match per v1 sink | Sink gap |
| G09 | getParameter("url") | Intermediate helper method call | getForObject | Engine-dependent | Interprocedural gap |
| G10 | getParameter("url") | Field/collection alias | getForObject | Engine-dependent | Propagation gap |
| R01 | Client picks key, server looks up fixed URI | Mapping | getForObject | No match if v1 source unused at sink | Good fix within scope |
| R02 | validateUrl(raw) only trims/normalizes | Wrapper | getForObject | May still match | Not a real sanitizer |
| R03 | Client URL matched via substring "trusted" | Dynamic | getForObject | May match | Weak destination policy |
| R04 | Allowed URL redirects to another host | After HTTP call | getForObject | Static rule insufficient | Runtime control gap |

**G01–G10 must not be labeled ok** merely because rule v1 stays silent. **G = gap/unsupported**, not negative security proof. You can use **todoruleid** annotations to document planned enhancements in fixtures, but Semgrep test **does not treat todoruleid as a failing condition**; missing capabilities require separate tracking.

### 13.1. Positive Case Checking Real Dataflow, Not Keyword Coincidence

Example:

~~~java
String input = request.getParameter("url");
String copy = input;
String finalDestination = copy;

// ruleid: internal-api-untrusted-url-to-http
return http.getForObject(finalDestination, String.class);
~~~

If **finalDestination** is declared in another method or returned from a wrapper, CE results may differ due to interprocedural limits. This exercise makes no guarantees beyond source→local assignment scope.

### 13.2. Negative Case Checking Unrelated Flows

~~~java
String irrelevant = request.getParameter("url");
String target = "https://catalog.example.test/status";

// ok: internal-api-untrusted-url-to-http
return http.getForObject(target, String.class);
~~~

Even with a source in the same method, **target** remains a server-owned URL independent of input. If the rule flags this negative case, check for bugs in **source exactness, sink focus, propagation**, or fixture authoring.

## 14. Test-First: Red → Green → Refactor → Guard Regressions

~~~mermaid
flowchart TD
    POLICY["Define security behavior"] --> FIX["Write positive/negative fixtures"]
    FIX --> RED["Run tests: expected failures for new cases"]
    RED --> RULE["Write or update rule"]
    RULE --> GREEN{"All required rule tests pass?"}
    GREEN -- "No" --> DEBUG["Inspect AST, flow, matching locations"]
    DEBUG --> RULE
    GREEN -- "Yes" --> CORPUS["Try representative repository corpus"]
    CORPUS --> FP["Triage TP/FP/FN and record gaps"]
    FP --> FREEZE["Pin rule version and add CI checks"]
    FREEZE --> MONITOR["Review after API/library/engine changes"]
~~~

Start with **fixtures that have clear oracles** before tuning rules. If a rule author only inspects a few true positives, they may accidentally create a pattern matching every HTTP call.

### 14.1. Step-by-Step Cycle

1. Read actual internal API code; identify **grounded** sources and sinks.
2. Pick a small target: RestTemplate.getForObject, two request-source conventions.
3. Write **positive** and **negative** fixtures.
4. Run tests; without a rule or with an embryonic rule, expected annotations fail.
5. Write rule v1 in taint mode.
6. Validate YAML and run tests.
7. On missed matches, inspect rule, fixture, filenames, and Semgrep CLI version.
8. On unexpected matches, inspect metavariable scope/taint propagation.
9. Run against authorized real code samples; record false positives and false negatives.
10. Add a fixture for every bug report, then fix the rule (do not merely suppress).
11. Pin rule ID/version, review, and deploy to CI in warning mode.
12. Once precision is sufficient and owners agree on policy, consider blocking.

### 14.2. Do Not Alter Tests Just to Pass

If a rule misses a policy-required source, **do not delete the ruleid annotation** and declare tests passing. If a negative is flagged, do not add **nosemgrep** to the fixture to hide the disagreement. Fixture changes require rationale from security requirements or code context evidence.

### 14.3. Using TODO Tests Appropriately

Semgrep supports:

- **ruleid:** a finding **must** appear.
- **ok:** a finding **must not** appear.
- **todoruleid:** desired future detection; currently **does not fail** the test.
- **todook:** desired future suppression; currently **does not fail** the test.

TODOs do not count as meeting acceptance criteria. Track them as **known gaps** with owners and target versions.

## 15. Debugging a Missed Test: From Syntax to Dataflow

Suppose **P02** is missed, even though the developer thinks the header is recognized.

### 15.1. Check First

- Does the rule file have a **.yaml** or **.yml** extension recognized by Semgrep?
- Does the Java fixture share the exact **basename** and **.java** extension?
- Does the ID in **ruleid** match the rule ID exactly, case-sensitively?
- Is the comment **immediately above the sink line**?
- Does the parser accept the Java code without syntax errors?
- Does the source header string match **"X-Callback-Url"**, case-sensitively?
- Does the method actually call **getForObject**, not **getForEntity**?
- Are **--exclude** or **.semgrepignore** skipping the fixture?
- Does your Semgrep CLI/engine support pattern-sinks + focus-metavariable?
- Are scan log errors being ignored because CI uses continue-on-error?

### 15.2. Using Scan JSON to Inspect Match Positions

~~~bash
semgrep scan \
  --config rules/internal-api-untrusted-url-to-http.yaml \
  --json \
  --output semgrep-debug.json \
  rules/internal-api-untrusted-url-to-http.java
~~~

This command **reads rule output** and does not replace **semgrep test**: JSON findings can appear while unit tests still fail if annotations are on the wrong line.

### 15.3. Using Semgrep AST/Debug Modes by Version

Some CLIs support options like **--dump-ast**, **--dataflow-traces**, or tracing output in their engine. Check **`semgrep scan --help`** for your installed version before running; do not treat debug flags as stable across all versions.

### 15.4. Distinguishing Parser Mismatch from Flow Mismatch

| Observation | Likely Cause |
|---|---|
| Does not match any source | Java syntax/call API pattern mismatch |
| Source matches, sink does not | Method name/overload/receiver pattern |
| Source and sink match individually, no alert | Taint flow propagation/scope |
| A negative test gets flagged | Overbroad source or mis-propagated taint |
| Some files report parser errors | Unsupported language syntax/version |
| Tests pass, repo yields 0 findings | Repo uses APIs outside rule v1 scope |

**Do not blame every missed finding on the Semgrep engine.** An overly narrow source/sink definition is a rule-authoring choice and must be documented openly.

## 16. Debugging Unexpected Findings: False Positives and Analyst Triage

Suppose a non-RestTemplate object has a getForObject method, takes a URL, and makes no network request. Rule v1 can still flag it because the sink pattern checks only **method name**.

### 16.1. Example Internal Library with Colliding Method Name

~~~java
class FakeCache {
    String getForObject(String key, Class<String> type) {
        return key;
    }
}

String key = request.getParameter("url");
FakeCache cache = new FakeCache();

// The sink pattern may match this call even though no HTTP is made.
cache.getForObject(key, String.class);
~~~

Under rule v1, this is a **potential false positive** when the sink makes no outbound HTTP call. Reviewers verify the receiver type/implementation; if it is a library wrapper that internally makes an outbound request, risk still exists.

### 16.2. Three Ways to Handle It

1. **Tighten sink by type** using typed metavariable syntax where the Java engine supports it and fixtures prove correctness; never write untested type constraints.
2. **Scope paths/packages** where HTTP clients are used, without dropping risk in other modules.
3. **Keep the rule as a review signal** until sufficiently precise, rather than blocking every PR.

### 16.3. Do Not Label Every Unexploited Report a False Positive

A real source→HTTP sink code path where a network deny policy currently blocks outgoing requests **is not a dataflow false positive**. It is a candidate with a **compensating control**, residual risk, and a threat model needing review. Misclassifying it distorts false-positive metrics and misrepresents rule quality.

### 16.4. Sample False-Positive Ticket Record

~~~yaml
findingReview:
  ruleId: internal-api-untrusted-url-to-http
  sourceCommit: "DEMO-SHA"
  file: "src/main/java/demo/api/CacheController.java"
  sinkReceiverType: "FakeCache"
  expectedActualBehavior: "No network request"
  classification: "FALSE_POSITIVE"
  explanation: "Method name matches, receiver is a local cache API"
  proposedRuleChange: "Constrain sink receiver to known HTTP client"
  reviewer: "appsec-reviewer"
  regressionFixtureId: "FP-CACHE-001"
~~~

## 17. Important False Negatives of Rule v1

A taint rule can pass all its fixtures yet **still miss** variants outside the test matrix.

### 17.1. Controller Binding Parameters via Spring Annotation

~~~java
@GetMapping("/internal/v1/preview")
public String preview(@RequestParam("url") String url) {
    return http.getForObject(url, String.class);
}
~~~

There is no **request.getParameter("url")** call here; v1 may miss it even though the URL is logically client-controlled. To support it, model the **parameter annotation** as a source using Java AST/taint Semgrep patterns or CodeQL dataflow modeling. **Do not assume getParameter patterns cover @RequestParam.**

### 17.2. JSON DTO Bound via @RequestBody

~~~java
record PreviewRequest(String url) {}

@PostMapping("/internal/v1/preview")
public String preview(@RequestBody PreviewRequest payload) {
    return http.getForObject(payload.url(), String.class);
}
~~~

This is a different source requiring taint patterns for **Spring request bodies/getters**, beyond a single field name. Even if framework-level DTO validation exists, checking only non-null/format **does not prove the destination is allowlisted**.

### 17.3. Another HTTP Client Sink

~~~java
String url = request.getParameter("url");
return http.getForEntity(url, String.class).getBody();
~~~

v1 only models getForObject and misses this; it is a **sink coverage gap**, not safe code.

### 17.4. Cross-Method Propagation

~~~java
String url = request.getParameter("url");
return loadPreview(url);

// In another method/class:
String loadPreview(String dest) {
    return http.getForObject(dest, String.class);
}
~~~

Semgrep CE dataflow is often scoped to a single function/method; this scenario may not match. To track interprocedurally, verify engine/license/version capabilities or use CodeQL custom queries/framework models.

### 17.5. HTTP Client Wrapper

~~~java
String url = request.getParameter("url");
return internalHttpClient.fetch(url);
~~~

If **fetch** inside another service calls RestTemplate internally, v1 misses the sink at the call site. You can add **$CLIENT.fetch($DEST)** as a sink once confirmed the wrapper performs outbound HTTP; do not flag every method named fetch blindly.

## 18. Evidence-Driven Rule v2 Expansion: Adding a Sink

Once v1 tests pass, adding support for **RestTemplate.getForEntity** is a logical extension. Start with the fixture:

~~~java
public String viaEntity(HttpServletRequest request) {
    String url = request.getParameter("url");

    // ruleid: internal-api-untrusted-url-to-http
    return http.getForEntity(url, String.class).getBody();
}
~~~

Then update **only pattern-sinks**:

~~~yaml
pattern-sinks:
  - patterns:
      - pattern: $CLIENT.getForObject($DEST, ...)
      - focus-metavariable: $DEST
  - patterns:
      - pattern: $CLIENT.getForEntity($DEST, ...)
      - focus-metavariable: $DEST
~~~

**This snippet is a replacement section, not a standalone YAML rule.** Combine it with Section 6, keeping source patterns and metadata unchanged.

### 18.1. Post-Expansion Expectations

- All v1 tests continue to pass.
- The new getForEntity fixture is flagged.
- A constant getForEntity **is not flagged**.
- False positives from colliding method names are triaged.
- The rule does not cause match explosions on non-HTTP clients.
- Scan performance and error counts remain acceptable.

### 18.2. Do Not Enable Every Sink in One Commit

RestTemplate.exchange has overloads for String URL, URI, and RequestEntity. WebClient uses builder chains/URI templates. Add them group by group, with **dedicated positive/negative fixtures for each overload**, rather than a generic **$OBJ.$METHOD($URL, ...)** pattern flagging everything.

### 18.3. When Should the Rule ID Change?

If reasonably expanding within the same policy, keep the ID and version the rule commit. If the rule's meaning shifts from "URL from two HTTP sources" to "any untrusted request body/queue flow to all network sinks," consider splitting rules by framework/API to avoid an overly broad detector that is hard to triage.

## 19. Sanitizers: Easy to Create False Negatives If Mis-Modeled

Semgrep supports **pattern-sanitizers** to mark data as rendered safe. However, calling a function named **validateUrl** may only check syntax and **not protect against SSRF**.

### 19.1. Sanitizer Anti-Pattern

~~~java
String url = request.getParameter("url");
String normalized = url.trim(); // Not an SSRF sanitizer.
return http.getForObject(normalized, String.class);
~~~

A trimmed string still lets the client choose the destination.

### 19.2. Conditions to Confirm Before Modeling a Sanitizer

- Input cannot select arbitrary schemes/hosts/ports.
- Destination is in a **server-owned allowlist** matching business requirements.
- If accepting domains, match exact normalized names, not substrings.
- DNS and resolved IP policies are enforced at connection time, reducing TOCTOU/rebinding.
- Redirects are disabled or re-validated against policy on every hop.
- Secrets are not auto-forwarded to untrusted hosts.
- Egress firewall/least-privilege identity and logs have evidence.
- Negative tests cover other hosts, malformed URIs, redirects, and disallowed resolved IPs.
- The function is code-reviewed, not trusted simply because its name implies "approved."

### 19.3. If Adding a Sanitizer, Test Bypass Paths Too

Do not test only that "ApprovedDestinations.resolve stays silent" while ignoring the case where **resolve returns raw input on an unknown key**. Add negative controls for genuinely safe behavior and **positive cases** for inputs the validator fails to handle.

### 19.4. Sanitizers Do Not Replace Runtime Network Controls

Static analysis inspects source and patterns; it does not enforce DNS/networking. OWASP recommends defense-in-depth for SSRF: **destination allowlists, IP/DNS handling, redirects, egress restrictions, and credential protection** per threat model. Safety conclusions require **code review + runtime controls + security tests**.

## 20. Classifying Findings and Recording Triage Evidence

A decision flowchart:

~~~mermaid
flowchart TD
    A["Semgrep finding"] --> B{"Scan complete and source/sink real?"}
    B -- "No" --> X["Tool/rule issue: INCOMPLETE or FP"]
    B -- "Yes" --> C{"Untrusted value actually reaches network URL?"}
    C -- "No" --> FP["False positive + source evidence"]
    C -- "Yes" --> D{"Server-owned destination/egress controls verified?"}
    D -- "No" --> FIX["Confirmed candidate: remediate and test"]
    D -- "Yes" --> R["Residual risk review; not automatically FP"]
    R --> E{"Risk owner decision"}
    E -- "Fix" --> FIX
    E -- "Time-boxed accept" --> ACC["Approved exception + expiry"]
    X --> RET["Adjust rule and add fixture"]
    FP --> RET
    FIX --> RET
~~~

### 20.1. Sample Triage Record

~~~yaml
# Internal illustration, not native Semgrep JSON.
findingId: "DEMO-FINDING-001"
ruleId: "internal-api-untrusted-url-to-http"
sourceSha: "DEMO-SHA"
semgrepVersion: "RECORD_ACTUAL"
engineEdition: "RECORD_ACTUAL"
source:
  call: "request.getHeader(X-Callback-Url)"
  line: 34
sink:
  call: "RestTemplate.getForObject(destination, String.class)"
  line: 39
  receiverTypeVerified: true
codePath:
  deployment: "internal-preview-api"
  trustBoundary: "upstream service passes user influenced header"
network:
  egressPolicyReviewed: false
  redirectPolicyReviewed: false
classification: "NEEDS_REVIEW"
evidence: "restricted://appsec/DEMO-FINDING-001"
owner: "catalog-team"
nextAction: "Review destination policy and fix unsafe routing"
~~~

### 20.2. Do Not Record Unknowns as Known Facts

If network egress has not been checked, record **unknown/not-reviewed**; do not write "blocked by firewall" from guesswork. If source/sink sit in the same method but the code path is undeployed, record **deployment evidence** to decide scope rather than marking FP without proof.

## 21. Measuring Accuracy on Fixtures Before Repo-Wide Rollout

Given a labeled fixture set, define:

- **TP:** correct finding on a fixture defined as unsafe.
- **FP:** finding on a fixture defined as safe.
- **FN:** unsafe fixture missed by the rule.
- **TN:** safe fixture with no finding emitted.

\[
\operatorname{Precision} = \frac{TP}{TP+FP},\qquad
\operatorname{Recall} = \frac{TP}{TP+FN}
\]

### 21.1. Example After Expanding Case Set

~~~text
Positive fixtures with expected detection: 12
  Found: TP=10
  Missed: FN=2

Negative fixtures: 10
  Incorrectly flagged: FP=1
  Correctly silent: TN=9

Precision = 10/(10+1) = 90.9%
Recall    = 10/(10+2) = 83.3%
~~~

These are **synthetic figures**, not results of a Semgrep run. Disclose included/excluded cases, **engine/version, labels, and fixture limitations**. Do not extrapolate precision/recall from 5 test cases as production detection capability.

### 21.2. Additional Metrics to Measure

| Metric | Explanation | Why Needed |
|---|---|---|
| Test pass ratio | Expected annotations met | Rule regression tracking |
| Precision on labeled fixtures | Noise level | Blocking decision |
| Recall on labeled fixtures | Variants modeled | Know coverage gaps |
| Source-file coverage | Java files actually parsed | Avoid empty scans |
| Parser/error count | Tool health | Avoid misreading 0 findings |
| Match density | Findings/1000 LOC or file | Spot FP explosions |
| Time-to-triage | Reviewer handling time | Operational cost |
| False-positive reopening | Overturned decisions | Review quality |
| Missing source/sink variants | API-level gaps | Rule v2 roadmap |
| Scan duration | Performance | CI budget |

### 21.3. When the Denominator Is Zero

If TP+FP=0, **precision is undefined**; do not report 100%. If TP+FN=0 due to no positive fixtures, **recall is undefined**. Add ground-truth fixtures instead of inflating dashboards.

## 22. Defining CI Blocking Conditions: Never Confuse Scan Errors with Findings

When running **semgrep scan** with a local config, default behavior may **not return nonzero merely because findings exist**. Use **--error** when policy explicitly requires failing on findings (check your pinned CLI version).

~~~bash
# Lab demo: fail when matching findings occur.
semgrep scan \
  --config rules/internal-api-untrusted-url-to-http.yaml \
  --error \
  src/main/java
~~~

**Do not enable --error on un-triaged production code without a rollout plan**; a noisy custom rule will stall CI. Before blocking, run monitor-only and collect TP/FP data.

### 22.1. CI States to Distinguish

| Situation | Conclusion |
|---|---|
| Valid rule YAML, tests pass, scanner complete, 0 findings | PASS_NO_FINDINGS_IN_SCOPE |
| Invalid rule YAML | INCOMPLETE/CONFIG_ERROR |
| Fixture tests fail | RULE_REGRESSION |
| Scanner crashed/timed out/critical parse error | INCOMPLETE |
| Scanner skipped all source due to excludes | COVERAGE_GAP |
| Scanner complete, real findings, blocking policy | FAIL_PENDING_FIX |
| Findings need review, policy not yet blocking | REVIEW |
| Finding proven FP | FALSE_POSITIVE_VERIFIED |
| Real risk accepted with approval | RISK_ACCEPTED, not Fixed |
| Rule/CI modified in same PR to bypass checks | POLICY_CHANGE_REQUIRES_REVIEW |

**Never turn configuration errors into "0 findings."** This matters more than a green pipeline badge.

### 22.2. Why Run Rule Tests Before Code Scans?

If a rule update accidentally drops a sink pattern, code scans can return 0 findings; a pipeline checking only alerts would turn green. **Rule unit tests with positive fixtures** catch this regression before relying on scan results.

### 22.3. Rule Tests Do Not Replace Other Security Checks

Semgrep test evaluates rule detection on **source fixtures** only. It does not boot Spring, send HTTP requests, or prove egress policies. Keep an independent job running **security integration tests** and sandbox DAST where appropriate.

## 23. GitHub Actions Integration: Test the Rule Before Scanning the App

An illustrative workflow for a Java/Spring repository:

~~~yaml
# .github/workflows/sast-custom-rule.yml
# Learning example. Pin action versions and Semgrep dependencies
# to approved immutable revisions in production.
name: Custom internal API SAST rule

on:
  pull_request:
  push:
    branches:
      - main

permissions:
  contents: read

jobs:
  semgrep-custom-rule:
    runs-on: ubuntu-latest
    timeout-minutes: 15

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Install Semgrep
        run: |
          python -m pip install semgrep
          semgrep --version

      - name: Validate custom rule
        run: |
          semgrep validate \
            --config rules/internal-api-untrusted-url-to-http.yaml

      - name: Unit-test detection cases
        run: |
          semgrep test rules/

      - name: Scan application source
        run: |
          semgrep scan \
            --config rules/internal-api-untrusted-url-to-http.yaml \
            --json \
            --output semgrep-internal-api.json \
            --error \
            src/main/java

      - name: Preserve redacted scan report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: semgrep-internal-api
          path: semgrep-internal-api.json
          if-no-files-found: warn
          retention-days: 7
~~~

**Operational notes before using:**

- This is an **unexecuted instructional workflow sample**; adjust source directory, CLI version, permissions, and artifact retention.
- **pip install semgrep** is unpinned. Production requires pinning **version + dependency hashes or an approved container digest**.
- Action refs **@v4** are major tags; strict supply-chain policy requires pinning **full commit SHAs**.
- **validate/test** target fixtures; **scan** targets only **src/main/java** so positive fixtures do not fail the PR.
- **--error** makes findings affect exit code, potentially blocking PRs. Roll out monitor-only until triage/precision stabilize.
- For PRs from forks/untrusted contributors, pass no production secrets or privileged tokens; this sample scan needs no privileged tokens.
- If rule YAML, fixtures, and workflow are modified in the same PR, require **CODEOWNERS/AppSec review** and protected-branch controls. Do not blindly trust PASS when the PR author can alter policy thresholds.
- Report artifacts can contain source excerpts; enforce **ACLs, redaction, and retention**.
- Scanner timeouts/parser failures must produce **INCOMPLETE**, never use continue-on-error for a fake green check.

### 23.1. Confidence-Based Rollout

| Stage | Execution Mode | Promotion Criterion |
|---|---|---|
| Local lab | Validate + test annotated fixtures | Tests pass |
| Shadow scan | Scan sample repo, non-blocking | Triage FP/FN/gaps |
| Team pilot | Warn on PRs with review SLA | Precision/time budget met |
| Blocking new findings | Per approved severity/policy | AppSec sign-off |
| Multi-repository rollout | Expand by language/framework | Coverage and capacity verified |
| Maintenance | Re-test on version/rule changes | Regression suite stable |

### 23.2. SARIF and CI Annotations

Semgrep can emit **JSON/SARIF** depending on CLI flags. Uploading to a code-scanning dashboard requires configuring the format and upload step with appropriate provider/permissions. **A SARIF findings list is not a scanned-file manifest**; a successful upload also does not prove rule tests, scanner health, and coverage passed.

## 24. A GitHub-Independent SAST Pipeline

~~~mermaid
flowchart TD
    PR["Commit/PR under review"] --> SHA["Checkout exact SHA"]
    SHA --> VALIDATE["Validate YAML"]
    VALIDATE --> TEST["Semgrep test fixture annotations"]
    TEST --> SCAN["Scan application source"]
    SCAN --> DIAG["Check diagnostics/coverage/results"]
    DIAG --> GATE{"Security policy decision"}
    GATE -- "No blocking issue, complete" --> PASS["PASS for tested scope"]
    GATE -- "Confirmed issue" --> FAIL["FAIL/REVIEW"]
    GATE -- "Tool error" --> INCOMPLETE["INCOMPLETE"]
    PASS --> DAST["Other SAST/DAST/integration checks"]
    DAST --> RELEASE["Release decision"]
~~~

### 24.1. Policy Pseudocode

~~~text
function decide(ruleValidation, ruleTests, sourceScan, findings):
    if ruleValidation != SUCCESS:
        return RULE_CONFIG_ERROR

    if ruleTests.requiredPositiveCasesMissed > 0:
        return RULE_REGRESSION

    if ruleTests.requiredNegativeCasesFlagged > 0:
        return RULE_REGRESSION

    if sourceScan.status != COMPLETE:
        return INCOMPLETE

    if sourceScan.commit != expectedCommit:
        return STALE_RESULT

    if sourceScan.requiredFileCoverage < approvedFloor:
        return COVERAGE_GAP

    for finding in findings:
        if finding.isBlockingByPolicy and not finding.hasValidException:
            return FAIL

    return PASS_FOR_TESTED_SCOPE
~~~

This is **pseudocode**, not runnable code. When implementing, define explicit states for scanner failures, rule regressions, uncovered source, risk exceptions, and confirmed vulnerabilities.

### 24.2. PR Diffs Differ from Full Scans

A PR scan covering only **changed files** can be fast and useful, but does not replace a **full repository baseline**. "No new issues" does not prove all pre-existing SSRF paths are fixed. Schedule full scans and record freshness/source SHA.

### 24.3. Triggers Requiring Re-Testing the Rule

- Source/sink patterns change.
- Java/Spring/HTTP-client upgrades or API overload changes.
- Semgrep parser/engine version changes.
- Ruleset/baseline imports change.
- Ignore paths, test-source classification, or CI config change.
- Sanitizer definitions change after code review.
- Framework controllers read input via new annotations.
- Service migrates from RestTemplate to WebClient.

**Do not test rules only when first written.** Analyzer upgrades can increase or decrease matches even when application code stays untouched.

## 25. Comparing Semgrep and CodeQL for the Same Security Requirement

Both tools are **SAST**, but rule languages and dataflow modeling differ. Do not copy Semgrep YAML into CodeQL and assume the engine understands it.

| Aspect | Semgrep Custom Rule | CodeQL Custom Query |
|---|---|---|
| Rule language | YAML + AST/taint patterns | QL queries/predicates/dataflow models |
| Source model | pattern-sources | Source node/query-specific source model |
| Sink model | pattern-sinks | Sink node, argument index, and call model |
| Local assignment | Handled by taint engine | Handled by query's dataflow library |
| Interprocedural | Depends on CE/Pro/engine | Global dataflow can trace paths when modeled |
| Rule unit tests | ruleid/ok fixtures with Semgrep | CodeQL query test convention |
| Java build needed? | Semgrep AST source usually buildless | CodeQL extraction/build mode per project |
| Findings | CLI JSON/SARIF | Query results/SARIF |
| Runtime exploit proof | No | No |

### 25.1. Mapping the Rule to a CodeQL Design

~~~text
Semgrep:
  source: req.getParameter("url")
  source: req.getHeader("X-Callback-Url")
  sink: RestTemplate.getForObject argument 0
  flow: local assignment/alias
  result: request-derived destination reaches HTTP client

CodeQL design:
  source = dataflow expression returning query/header value
  sink = destination argument at actual RestTemplate method call
  flow = local or global dataflow between these nodes
  output = source/sink location, path, message, security metadata
~~~

This is a **conceptual specification, not runnable QL code**. Learners wishing to extend it must consult **version-matched CodeQL Java libraries/docs**, build databases and query tests, and never invent QL imports or API signatures.

### 25.2. When to Use CodeQL for Support?

- Flow crosses controller → service → repository/client wrappers.
- Sources are Spring parameter annotations/DTOs not modeled in Semgrep rule v1.
- HTTP clients have many overloads with hard-to-distinguish receiver types.
- Path traces and application-wide triage are needed.
- The organization already runs CodeQL databases/query suites in CI.

Also check **limitations**: library models, Kotlin build modes, generated code, and query precision. No tool guarantees detecting every taint path.

### 25.3. Do Not Double-Count Findings

If Semgrep and CodeQL both report the same **header→RestTemplate** snippet, report **one root cause with two source findings**, not two separate vulnerabilities when remediation is identical. However, if paths lead to different endpoints with distinct impacts, keep instance provenance and assess separately.

### 25.4. Rule Coverage Does Not Equal File Coverage

A tool may parse 100% of Java files while the custom rule covers only **named getParameter/getHeader sources** and one sink method. Report **analyzed file coverage**, **source family coverage**, **sink family coverage**, and **fixture recall** in parallel.

## 26. ZAP Runtime Supplement: Verifying Logic SAST Cannot Conclude

**OWASP ZAP** observes actual HTTP requests/responses of a running application. Here, it acts as a proxy helping testers verify **internal API authorization, request validation**, and partial DAST in an **authorized sandbox**.

### 26.1. Safe Setup

~~~mermaid
flowchart LR
    TEST["Authorized ZAP/test harness"] --> API["Internal API sandbox"]
    API --> MAP["Server-owned destination catalog"]
    MAP --> ALLOW["Allowed internal test sink"]
    API --> FW["Egress deny policy"]
    FW --> BLOCK["Unapproved destination blocked"]
    API --> LOG["Restricted redacted evidence"]
~~~

Do not send payloads to internal/third-party production services, cloud metadata, or unauthorized hosts. Use a **team-controlled test sink**, synthetic identities, rate caps, request budgets, and cleanup.

### 26.2. Runtime Security Checks

| Case | Test Input | Expected |
|---|---|---|
| D01 | destinationKey=catalog | Server calls approved sink |
| D02 | destinationKey=unknown | Denied, no outbound |
| D03 | Extra X-Callback-Url not on allowlist | Header does not alter destination |
| D04 | Insufficient identity privilege | Denied before outbound call |
| D05 | Approved target redirects to another host | Redirect disabled/re-validated |
| D06 | Test resolver returns out-of-policy IP | Connection blocked |
| D07 | Expired Bearer token | No downstream call |
| D08 | JSON body missing required field | Validation error, no side effect |
| D09 | Repeated requests within quota | No abnormal state |
| D10 | Internal sink returns marker A_ONLY_TEST | Response leaks no other tenant's data |

### 26.3. Negative and Positive Controls

A test showing "non-allowlisted URL blocked" is insufficient if **the firewall blocks all requests** or the API is not deployed. You must prove **an approved key successfully reaches the approved sink**, then verify **an unapproved key creates no outbound traffic**.

### 26.4. Do Not Use ZAP 0 Alerts to Conclude Code Is Safe

- ZAP may be unauthenticated.
- Internal routes may be unreachable from the runner.
- Active scan may be disabled or forbidden by policy.
- URL sources may arrive via queues rather than scanned HTTP routes.
- Network deny may mask a candidate path while code remains risky.
- Tenant/role business rules have no generic scanning oracle.

**Conclusions must combine** SAST review, safe runtime controls, integration security assertions, and risk triage.

## 27. Scaling Across Multiple APIs and Libraries

In real organizations, a v1 custom rule will not cover:

- WebClient/Java HttpClient/OkHttp.
- Spring @RequestBody DTOs, @RequestParam annotations, GraphQL args.
- Kafka/queue event payloads.
- User-editable URL inputs stored in databases.
- HTTP wrappers in shared libraries.
- New API versions/routes.
- Kotlin code or non-Java/Spring frameworks.

### 27.1. Multi-Repo Rollout Workflow

1. Inventory Java services actually using RestTemplate.
2. Group source conventions by framework/DTO/request.
3. Group HTTP client sink families/overloads.
4. Select representative positive/negative fixtures for each group.
5. Run the rule on authorized sample repos; measure TP/FP/FN.
6. Review compiler/parser errors and skipped sources.
7. Pin rule versions and editing permissions.
8. Choose monitor-only or blocking based on risk/precision.
9. Build a backlog for expanding source/sink support.
10. Review after every library/engine upgrade.

### 27.2. Do Not Disable a Rule Org-Wide Over One False Positive

A **FakeCache.getForObject** finding does not make all **RestTemplate.getForObject** calls safe. Refine the receiver type, grant an issue-level exception, or narrow scope with evidence instead of deactivating the entire rule.

### 27.3. Measuring Meaningful Coverage

~~~text
Eligible Java source files: 180
Fully parsed with custom rule: 165
Skipped by config: 8
Parse/time errors: 7

Strict source-file coverage = 165/180 = 91.7%

Known input source families: 7
Source families modeled in v1: 2/7

Known HTTP sink families: 5
Sink families modeled in v1: 1/5

Conclusion:
  File coverage high, semantic source/sink support still narrow.
~~~

Synthetic figures. **91.7% file coverage does not mean 91.7% of SSRF vulnerabilities will be detected.** Report rule model capabilities separately.

## 28. Protecting Rules, Fixtures, and Pipelines from Accidental Bypass

Changes that can silence a detector:

- Removing a source pattern.
- Removing a sink pattern or changing the method.
- Changing a **ruleid** fixture to **ok**.
- Removing **semgrep test** from CI.
- Adding **nosemgrep** over a dangerous source.
- Expanding ignored paths.
- Enabling continue-on-error on the scanner.
- Switching HTTP libraries without updating rules.
- Scanning only the test directory, omitting src/main.
- Reusing old reports for new commits.

### 28.1. Policy Controls

- **CODEOWNERS/AppSec review** on rules, ignores, fixtures, and CI workflows.
- Protected branches and required status checks.
- Report rule ID, rule hash, engine version, and source SHA.
- Review annotation diffs whenever unit tests change.
- Deny untrusted PR jobs access to production secrets.
- Enforce an external policy gate when exceptions/waivers need approval.
- When removing a sink, require explanation of why risk ended or which other detector covers it.

### 28.2. Mutation Testing on the Lab Copy

Try breaking **a copy** of the rule without touching active policy:

- Remove getHeader source → P02 must be **missed**, semgrep test fails.
- Remove getForObject sink → P01/P02/P03 do not match, tests fail.
- Remove focus or alter source exactness → negative fixtures may fail.
- Add getForEntity sink with positive/negative fixtures → expanded test suite must pass.
- Swap Java HTTP client API → audit gaps and plan updates.

**A good positive fixture suite detects regressions when the rule itself changes**; that is why rule tests must run before application scans.

## 29. Operational Cost: Reducing False Positives Without Silently Losing Coverage

An overly broad rule creates noise; an overly narrow rule misses paths. Teams should track:

| Metric | Meaning |
|---|---|
| Positive test detection | Catches unsafe fixtures requiring detection |
| Negative test silence | Does not flag known-safe fixtures |
| TP/FP/FN on corpus | Accuracy against limited ground truth |
| Scanned/skipped Java files | Source coverage |
| Source/sink families modeled | Detection scope |
| Scanner duration/errors | CI health |
| Triage time | AppSec/developer operational cost |
| Suppressed/Accepted issues | Exception governance |
| Rule regression | Changes losing detections |
| Fix and retest time | Remediation effectiveness |

### 29.1. Two Distinct Formulas

\[
\operatorname{RuleTestPassRate} =
\frac{\#\text{expected annotated cases passed}}
{\#\text{annotated test cases executed}}
\]

\[
\operatorname{StrictFileCoverage} =
\frac{\#\text{eligible files parsed completely}}
{\#\text{eligible source files}}
\]

Do not multiply these two ratios into a single "security score" unless backed by a valid statistical model, which this lab **does not provide**.

### 29.2. Criteria for a Rule to Be Actionable Enough to Block PRs

- Low false positives on the real codebase.
- Findings clearly describe source/sink with a remediation path.
- Scanner health is monitorable.
- Triage owners and exception workflows exist.
- Unit fixtures cover the patterns being blocked.
- Performance fits the CI budget.
- Never block solely on heuristic severity without review.

## 30. Sample Finding and Risk Review Report

~~~yaml
# Internal triage record; not a native Semgrep report schema.
finding:
  id: "DEMO-FINDING-001"
  ruleId: "internal-api-untrusted-url-to-http"
  repository: "catalog-adapter"
  sourceSha: "DEMO-SHA"
  semgrepVersion: "RECORD_ACTUAL"
  engineEdition: "RECORD_ACTUAL"
  file: "src/main/java/demo/internal/PreviewController.java"
  source:
    call: "request.getHeader(X-Callback-Url)"
    line: 34
  sink:
    call: "RestTemplate.getForObject"
    line: 39
    receiverTypeVerified: false
  sourceToSinkScope: "same Java method"
  deployed: "UNKNOWN"
  outboundEgressVerified: false
  redirectPolicyVerified: false
  classification: "NEEDS_REVIEW"
  evidence: "restricted://appsec/DEMO-FINDING-001"
  owner: "catalog-team"
  nextAction: "Review outbound destination policy and refactor if needed"
~~~

If network controls have not been checked, leave **UNKNOWN/false unverified**, never guess "blocked by firewall." A source-level finding does not equal proven exploitation; call it a **potential SSRF code path** until verified.

## 31. Anti-Patterns to Avoid When Writing Custom SAST Rules

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Match every HTTP call | FP spike | Specific taint sources/sinks |
| Search only the text **url** | Wrong parser context | AST/dataflow |
| Assume internal headers are trusted | Blind spot | Threat model upstream |
| Match method name without type check | FPs on caches/helpers | Type refinement |
| Treat URL normalize/trim as sanitizer | Dangerous FNs | Destination policy |
| Rely on hostname blacklists alone | DNS/redirect bypasses | Allowlists + network controls |
| No negative fixtures | Precision unknown | ruleid + ok |
| Delete ruleid when tests fail | Lost detections | Fix rule or log gap |
| Only one unsafe fixture | Variants unknown | Source/sink matrix |
| Scanner errors yet pipeline passes | Fake 0 findings | Fail closed on incomplete |
| Enable --error immediately across all repos | Noise stalls CI | Monitor-first |
| Leave engine/ruleset unpinned | Hard to reproduce | Version control |
| Scan fixtures in production scans | Noisy alerts | Scope to src/main |
| Use CodeQL silence to label Semgrep FP | Wrong conclusion | Independent review |
| Call SSRF fixed on ZAP 0 alerts | Insufficient runtime assurance | Controlled sink tests |
| Disable whole rule over one FP | Wide coverage gap | Scoped refinement |
| Skip review on rule/CI changes | Security policy bypass | Protected review |

### 31.1. Suppression Is Not Remediation

A **nosemgrep** or exclusion makes the finding vanish while the source→sink remains intact. Suppress only with rationale, owner, reviewer, and expiry per policy; never call it Fixed.

### 31.2. Intentional False Negatives Are Not "ok"

If v1 does not yet model WebClient or annotation-based sources, log **known gaps** and a test backlog; do not mark **ok** to inflate pass rates. When v2 adds support, use **ruleid** as an acceptance requirement.

## 32. Step-by-Step Lab: Applying to an Internal Spring Controller

To ground the lesson in a realistic API context, inspect the sample controller:

~~~java
package demo.internal;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestTemplate;

@RestController
@RequestMapping("/internal/v1")
public class PreviewEndpoint {
    private final RestTemplate http;

    public PreviewEndpoint(RestTemplate http) {
        this.http = http;
    }

    @GetMapping("/preview")
    public String preview(HttpServletRequest request) {
        String url = request.getParameter("url");
        return http.getForObject(url, String.class);
    }
}
~~~

**This is deliberately insecure code for reading/static analysis; do not deploy it.** The lab does not run this controller, send real requests, or use credentials. The primary source is **getParameter("url")**, and the sink is **getForObject**.

### 32.1. Learner Tasks

1. Use threat modeling to explain why **/internal** does not eliminate untrusted input.
2. Place the rule YAML in **rules/** and check ID/syntax.
3. Create the Java fixture with **ruleid/ok** per Section 7.
4. Run Semgrep validation and unit tests per current docs/CLI.
5. If passing, scan **src/main/java** of a fixture-only sandbox project.
6. Inspect source→sink evidence and confirm the sink is RestTemplate.
7. Design a remediation using a **server-owned destination key**.
8. Add test cases for invalid key, allowlisted key, and no outbound on disallowed key.
9. Assess sink types not yet supported by the rule.
10. Write a one-page-max report on **capabilities, limitations, and results**.

### 32.2. Recognizing Scope Mismatch

Rule v1 **does not inspect class/controller/path names**. It will flag methods under **/public** if they use the same source and sink. Thus "for an internal API" refers to the **intended use case/policy**, not a hard restriction to **/internal**. If an organization wants to enforce it only in internal packages, use **scan-config path scoping** per version and verify with out-of-scope negative fixtures. **Never treat a package or URL prefix as a trust boundary.**

### 32.3. Additional Requirement: Verify HTTP Method Semantics

The demo controller uses **GET /internal/v1/preview**, making crawlers likely to request it. An endpoint fetching data via an HTTP client can trigger outbound traffic even though GET is normally expected to be side-effect-free. Production systems must review method semantics, request budgets, and network policies. **Do not run automated active DAST on the unsafe demo route**; test the fixed version in a sandbox with destination mapping.

### 32.4. Verifying Expected Results Without Network Calls

~~~text
Semgrep test fixture:
  Inputs = Java source files
  Rules = YAML taint definitions
  Tool behavior = parse code and compare source/sink matches
  Expected network calls = 0 (none executed)

Spring integration test:
  Inputs = HTTP requests to isolated app build
  Tool behavior = app runs, network stub captures egress
  Expected network calls = only those allowed by policy
~~~

Do not merge these two checks into "one single test."

## 33. 42-Case Test Matrix for Rule and Deployment Workflow

**This is a test plan, not an execution log.** **C** cases cover rule semantics; **D** dataflow/modeling; **I** safe integration; **P** policy/CI. Every case must have expected/actual results after execution.

| ID | Scenario | Expected / Lesson |
|---|---|---|
| C01 | YAML missing rules field | Validation fails |
| C02 | Rule ID mismatches annotation | Test mismatch |
| C03 | Positive fixture missing ruleid | Does not prove detection |
| C04 | ruleid annotation on wrong line | Unit test may fail |
| C05 | getParameter("url") → getForObject direct | Must detect |
| C06 | getHeader("X-Callback-Url") → getForObject | Must detect |
| C07 | getParameter("url") → local alias → getForObject | Must detect |
| C08 | Static server-owned URL → getForObject | Must not detect |
| C09 | Source read, sink uses constant URL | Must not detect |
| C10 | Source read, no outbound call | Must not detect |
| C11 | Two different sources, only one reaches sink | Detect tainted sink only |
| C12 | Source name "callbackUrl" unmodeled | Known gap, not safe |
| C13 | @RequestParam Spring parameter unmodeled | Known source gap |
| C14 | @RequestBody DTO URL unmodeled | Known source gap |
| C15 | Kafka message URL → HTTP client | Known source gap |
| C16 | getParameter("url") → getForEntity | v1 sink gap, v2 should detect |
| C17 | getParameter("url") → RestTemplate.exchange | v1 sink gap |
| C18 | getParameter("url") → WebClient.uri | v1 sink gap |
| D01 | getParameter → two local aliases | Local taint propagation |
| D02 | URL passed to method in another class | Test engine interprocedural limits |
| D03 | URL stored in field/collection | Test heap propagation limits |
| D04 | URL passed through normalize/trim | Not a sanitizer |
| D05 | URL maps via reviewed server-owned constant catalog | Review as safe design |
| D06 | Substring hostname check | Inadequate SSRF control |
| D07 | Method named getForObject on FakeCache | Potential false positive |
| D08 | Added type-aware sink restriction | Must keep TP, reduce FP |
| D09 | New Semgrep engine version | Re-run all fixtures |
| D10 | File too large/parse error | INCOMPLETE, not clean |
| I01 | Valid destination key to approved stub | Allowed request reaches approved sink |
| I02 | Unknown key | Denied, no outbound |
| I03 | X-Callback-Url overrides no destination | Header ignored or rejected |
| I04 | Redirect to unapproved stub | Redirect denied/revalidated |
| I05 | DNS resolution outside allowlist | Connection-time policy blocks |
| I06 | Invalid identity | No privileged outbound |
| I07 | Expired service token | Auth fails, no outbound |
| I08 | Cross-tenant request | Object-level policy enforced |
| I09 | Denied write action | No DB/event side effect |
| I10 | ZAP reports no alert but all calls 401 | AUTH_INCOMPLETE |
| P01 | semgrep test fails, scan finds 0 | RULE_REGRESSION, no PASS |
| P02 | scan excludes src/main | COVERAGE_GAP |
| P03 | CI changed rule/test/ignore in same PR | Requires protected review |
| P04 | --error returns finding failure | Distinguish finding from tool error |

### 33.1. How to Use the Matrix

- **C05–C10** must pass before declaring the v1 lab complete.
- **C12–C18** are logged as **known gaps** for v2/v3.
- **D04–D08** test **FP/FN and sanitizer modeling**, never assuming code is safe by default.
- **I01–I10** run only on sandboxes with fixtures and network controls.
- **P01–P04** test **CI reliability** and governance.

Codes **C/D/I/P** separate exercise dimensions; they do not represent 42 "vulnerabilities." A case can indicate a tool/test infrastructure bug rather than an application flaw.

### 33.2. Sample Test Case Record

~~~yaml
# Internal test record, not Semgrep native YAML or ZAP plan format.
testCaseId: C06
component: "Semgrep custom rule"
ruleId: "internal-api-untrusted-url-to-http"
toolVersion: "RECORD_ACTUAL"
sourceSha: "DEMO-SHA"
input:
  source: 'request.getHeader("X-Callback-Url")'
  sink: "RestTemplate.getForObject"
expected: MATCH
actual: NOT_RUN
result: NOT_TESTED
evidence: "restricted://security/tests/C06"
owner: "appsec"
reviewDate: "YYYY-MM-DD"
~~~

### 33.3. Distinguishing Test Outcomes

| Result | Meaning |
|---|---|
| **PASS** | Expected result matched, scan/tool health valid |
| **FAIL** | Actual differs from expected, rule/security assertion failed |
| **NOT_TESTED** | Not run yet, no conclusion |
| **INCOMPLETE** | Tool/parser/network/auth error, needs rerun |
| **KNOWN_GAP** | Unsupported in v1 scope, has owner |
| **NOT_APPLICABLE** | Reviewed, genuinely outside case |
| **EXCLUDED_BY_POLICY** | Not run due to scope/authorization, has alternative control |
| **FALSE_POSITIVE** | Incorrect match on behavior tested by rule |
| **RISK_ACCEPTED** | Real finding with approval/expiry, not fixed code |

Never count NOT_TESTED/KNOWN_GAP as PASS. If a **blocker** is missed by the rule, expand acceptance criteria or add an alternate test rather than merely adding a note.

## 34. Applied Exercises with Guided Solutions

### Exercise 1 — Choosing a Security Weakness to Write a Rule For

**Scenario:** An internal API has lots of code, and a learner wants to write "a rule catching every HTTP bug."

**Solution:** Narrow down to a concrete source/sink such as URLs from getParameter/getHeader reaching RestTemplate.getForObject. Document the threat model and known gaps instead of claiming an omnipotent rule.

### Exercise 2 — Search Mode Flags Constant URLs

**Scenario:** Pattern $CLIENT.getForObject($URL, ...) flags hardcoded backend URLs.

**Solution:** Search mode only checks call shape. Use **mode: taint** with request sources and URL sink focus; create a constant negative fixture.

### Exercise 3 — Source Name Differs from url

**Scenario:** A new API reads query **callbackUrl**, while the rule only matches getParameter("url").

**Solution:** This is a source-model false negative; add a pattern for the new name after checking policy, write a positive fixture, and run regression tests. Never mark code safe just because it did not match.

### Exercise 4 — RequestBody DTO Goes Undetected

**Scenario:** Controller receives PreviewRequest.url and calls getForObject.

**Solution:** Rule v1 does not model @RequestBody; add dataflow sources for DTOs/controllers or use a CodeQL model, with supporting tests. Never place an ok annotation to hide a gap.

### Exercise 5 — Header Added by Gateway

**Scenario:** Developer claims X-Callback-Url is always set by the gateway.

**Solution:** Inspect upstream trust boundaries, client override possibilities, ingress sanitization, service-to-service auth, and network controls. Header names are not self-trusting; the flow still needs review.

### Exercise 6 — Source Taint Through Local Variables

**Scenario:** URL passes through three assignments before RestTemplate.

**Solution:** Taint engines typically handle local assignments, but verify with a positive ruleid fixture at the sink. If missed, inspect parser/flow semantics and engine version.

### Exercise 7 — Flow Crosses Another Method

**Scenario:** Controller calls service.fetch(url), and service calls RestTemplate.

**Solution:** This is interprocedural scope. CE may not follow it; use Pro/CodeQL models or add the wrapper sink based on evidence, never report "0 SSRF risk."

### Exercise 8 — FakeCache.getForObject Gets Flagged

**Scenario:** The receiver is not an HTTP client.

**Solution:** This is a sink-type FP if the implementation is verified to perform no networking. Add a negative fixture and type-aware refinement after testing; do not disable the entire rule.

### Exercise 9 — getForEntity Missing from Rule

**Scenario:** Request input flows into RestTemplate.getForEntity.

**Solution:** Add a separate sink pattern in v2 with positive/negative fixtures and re-run the entire test suite.

### Exercise 10 — validateUrl Only Trims

**Scenario:** Developer proposes adding pattern-sanitizers for normalizeUrl(url).

**Solution:** Trimming/normalizing does not restrict destinations. Never model a sanitizer without exact allowlists, redirect/DNS/IP/egress verification, and negative controls.

### Exercise 11 — Rule Written but Fixture Basename Mismatches

**Scenario:** YAML is named internal-url.yaml, while fixture is named test-ssrf.java.

**Solution:** Per Semgrep test docs, fixtures pair by rule filename or matching directory structure under --config; rename/map targets properly and re-run tests.

### Exercise 12 — ruleid Annotation Placed Above Source

**Scenario:** Annotation is on the getParameter line, while finding fires on the sink argument.

**Solution:** Move the annotation to the sink line where the finding fires, or adjust output/focus per policy. Do not falsify expected locations to force a pass.

### Exercise 13 — Tests Pass Yet Real Repo Hits Parser Error

**Scenario:** Semgrep test fixtures pass; real repo uses newer Java syntax that fails parsing.

**Solution:** The real SAST scan is PARTIAL/INCOMPLETE; log skipped files, upgrade Semgrep/parser, and rerun. Passing rule fixtures does not prove all code was scanned.

### Exercise 14 — Scan Returns 0 Findings Because Wrong Directory Scanned

**Scenario:** CI scanned rules/ instead of src/main/java.

**Solution:** Check source manifest vs scanned-file diagnostics, fix scope, and never accept "no findings" as PASS.

### Exercise 15 — CI Artifact Upload Succeeds Despite Scan Step Failure

**Scenario:** Artifact step ran under if always, uploading stale JSON.

**Solution:** Check scan step status, source SHA, report timestamp/run ID, and parser; artifact upload does not replace completion proof.

### Exercise 16 — Rule and Fixture Edited Together to Erase Detection

**Scenario:** A PR changes getParameter source to getHeader("Safe") and flips ruleid to ok.

**Solution:** Enforce CODEOWNERS/AppSec review and policy diffs; green tests alone are insufficient when both policy and expected results changed. Compare against the original policy threat model.

### Exercise 17 — ZAP Sees No Outbound Callback

**Scenario:** DAST smoke sees no request hitting the callback.

**Solution:** Could be handler unreached, auth 401, egress deny, or already fixed. Use an approved positive control with an allowed sink and test telemetry; do not blindly label FP.

### Exercise 18 — Egress Deny Exists Yet Code Still Accepts Arbitrary URLs

**Scenario:** RestTemplate uses a request URL, though the firewall reduces exposure.

**Solution:** The source-to-sink finding is not automatically false; egress is a compensating control. Prefer server-owned destination mapping, or risk acceptance with approval/expiry if policy allows.

### Exercise 19 — Application Migrates RestTemplate to WebClient

**Scenario:** The rule stops emitting findings even though outbound behavior persists.

**Solution:** This is a sink coverage regression. Update rules for WebClient chains/URI builders with fixtures, CodeQL models, or alternate tests; never treat a clean scan as safe code.

### Exercise 20 — Multiple Findings Share One Root Cause

**Scenario:** Semgrep and CodeQL report the same sink in the same service.

**Solution:** Deduplicate by root cause/source/sink/repository/build, keeping provenance from both tools. Do not automatically treat two findings as two vulnerability instances.

### Exercise 21 — 100% Precision on Fixtures

**Scenario:** Rule passes 3 positive and 2 negative cases; reviewer declares the rule 100% accurate.

**Solution:** Only 5 known test cases do not represent an entire codebase. Add variants, corpora, FP/FN ground truth, and confidence intervals given enough data.

### Exercise 22 — A Finding Was Suppressed

**Scenario:** Developer adds nosemgrep without changing code.

**Solution:** Suppression is not remediation; require rationale/approver/scope/expiry and independent security tests. Re-enable the rule or fix the root cause.

### Exercise 23 — PR Fails Due to Tool Error Rather Than Finding

**Scenario:** Scanner hits network/parse timeout; CI logs a vulnerability failure.

**Solution:** Classify **INCOMPLETE** separately from **FAIL_CONFIRMED_FINDING**, restore the tool, and rerun. Never let incomplete auto-pass.

### Exercise 24 — Request Payload Contains Production Token

**Scenario:** QA wants to put a real token into a fixture to reproduce.

**Solution:** Never use real secrets/PII; use synthetic tokens/metadata and restricted test environments. SAST rule tests do not need runtime credentials.

### Exercise 25 — Denied Request Returns 403 Yet Worker Enqueues Job

**Scenario:** DAST observes 403, then the queue receives an outbound job.

**Solution:** Authorization security assertion FAILS due to unauthorized side effect. Integration tests must check queue/DB/object state; enforce authorization before side effects.

### Exercise 26 — Rule Reports Fewer Issues Every Week

**Scenario:** After a library upgrade, findings drop 90%.

**Solution:** Do not assume security improved. Compare source SHA, HTTP client API usage, rule versions, ignored files, parser errors, and positive fixtures.

### Exercise 27 — Scanning All Repos Immediately After Writing a Rule

**Scenario:** AppSec wants to turn on --error across 100 repos.

**Solution:** Pilot on representative repos, triage FP/FN, refine the model, and establish exception workflows before blocking rollout. Never impose uncalibrated rules org-wide.

### Exercise 28 — Report Lacks Tool Version

**Scenario:** Reports "3 findings" without Semgrep version, ruleset, or SHA.

**Solution:** The report is not reproducible. Add version, engine edition, rule hash, source SHA, scan targets/skips, fixtures, and triage owner.

### Exercise 29 — Intentionally Vulnerable Test Fixture Flagged in Production Scan

**Scenario:** CLI scans repo root; the .java fixture under rules/ generates a finding.

**Solution:** Separate **rule test targets** from **production source scans**. App scans target only src/main/java; do not hide unit-test fixtures—keep them tested by Semgrep test.

### Exercise 30 — Using CodeQL Docs Instead of Semgrep Docs to Write YAML

**Scenario:** Learner copies a QL query into Semgrep YAML.

**Solution:** They are two different rule languages. Use Semgrep YAML taint per Semgrep docs for custom rules; use separate CodeQL queries/docs for global Java dataflow.

## 35. Self-Assessment Questions and Answers

**Question 1.** What does SAST check in this exercise?

**Answer:** Code patterns/taint flows from untrusted request data to the URL argument of an outbound HTTP client, without running the application or confirming runtime exploitation.

**Question 2.** Why does /internal not guarantee trusted input?

**Answer:** Upstream services, queue payloads, gateway misconfigurations, or leaked tokens can still feed untrusted data through an internal API.

**Question 3.** What are the sources in rule v1?

**Answer:** req.getParameter("url") and req.getHeader("X-Callback-Url") in Java, as exact source expressions.

**Question 4.** What is the sink in rule v1?

**Answer:** The first destination argument of getForObject on receiver $CLIENT; v1 does not yet strictly constrain receiver type.

**Question 5.** What is focus-metavariable: $DEST for?

**Answer:** Marks the destination argument as the sink component checked for taint, avoiding treating response type/other arguments as taint sinks.

**Question 6.** How does mode: taint differ from pattern search?

**Answer:** Taint requires data flowing from source to sink; pure search matches call structure/patterns and can flag constant URLs.

**Question 7.** Is a custom pattern-propagators rule immediately needed for local variable propagation?

**Answer:** Not necessarily; engines typically handle local assignments. Add custom propagators only when a flow is missed and proven by fixtures.

**Question 8.** Why not add sanitizeUrl(...) to pattern-sanitizers just because its name has sanitize?

**Answer:** Function names do not prove allowlists, redirects, DNS/IP enforcement, or credential policies; a wrong model hides risky paths.

**Question 9.** What is an exact source?

**Answer:** exact: true instructs the engine to taint only the matched source expression, not subexpressions inside the match by default.

**Question 10.** What does a ruleid annotation mean?

**Answer:** Semgrep test must detect a finding on the code line immediately following the comment with the matching ruleid.

**Question 11.** When is the ok annotation used?

**Answer:** When a fixture line is verified not to trigger the rule within its defined scope, e.g., a server-owned constant destination.

**Question 12.** Should ok be used for WebClient when the rule doesn't support it yet?

**Answer:** No. That is a false-negative/source–sink coverage gap. Use known gap/todoruleid if appropriate and track separately.

**Question 13.** How does Semgrep pair rules and fixtures?

**Answer:** By rule filename and language file extension; keep them in the same directory or use --config with matching rules/targets directory trees.

**Question 14.** Why place the ruleid comment before the sink line?

**Answer:** The rule reports the tainted sink argument; Semgrep unit tests check the finding location on the line after the annotation.

**Question 15.** Does passing 3 positive and 2 negative tests mean the rule catches all SSRF?

**Answer:** No. It only proves those five fixtures on the current engine/version; unmodeled sources, sinks, wrappers, and interprocedural flows remain.

**Question 16.** What is undetected getForEntity in v1?

**Answer:** A sink modeling gap; requires v2 with its own sink pattern and fixtures.

**Question 17.** What is undetected @RequestBody DTO.url in v1?

**Answer:** An input/source modeling gap, not safe code.

**Question 18.** How should a flagged FakeCache.getForObject class be handled?

**Answer:** Review receiver type/implementation; if no network call occurs, it is a sink-pattern FP needing a negative fixture/type-aware refinement.

**Question 19.** If code uses RestTemplate with a constant URL, should it be flagged?

**Answer:** The v1 taint rule should not flag it if no flow comes from a modeled source to the destination; other risks still need separate review.

**Question 20.** Is reading an internal header enough to prove a vulnerability?

**Answer:** No. You must trace to a sink, check trust boundaries, and assess network/privileges for impact; a finding is a candidate.

**Question 21.** Does a network egress deny policy turn a code-flow finding into a false positive?

**Answer:** Not necessarily. The dataflow may be real while exploitability is reduced; that is a compensating control/risk assessment, not an analyzer error.

**Question 22.** Why not rely solely on blacklisting internal IPs?

**Answer:** DNS, redirects, alternative IP formats, and time-of-check resolution can enable bypasses. Prefer server-owned allowlists plus connection-time/egress controls.

**Question 23.** What is a good fix?

**Answer:** Client sends a destination key from an approved list; backend maps it to a fixed URI and enforces network/redirect/credential policies.

**Question 24.** Does Semgrep unit testing send HTTP requests?

**Answer:** No. It statically analyzes Java source fixtures; network tests belong in a separate sandbox exercise.

**Question 25.** When should CodeQL supplement Semgrep?

**Answer:** When dataflow crosses methods/classes, framework/library models, or query-level analyses beyond Semgrep v1's reach; verify extraction/query config.

**Question 26.** Does ZAP 0 alerts prove SSRF does not exist?

**Answer:** No. Auth/scope/checks may be missing; controlled sinks, positive/negative runtime assertions, and code reviews are required.

**Question 27.** Why must a pipeline run semgrep test before semgrep scan?

**Answer:** If a rule edit stops it from matching, app scans could falsely return 0 findings; positive fixtures catch rule regressions.

**Question 28.** What does --error do in semgrep scan?

**Answer:** Depending on CLI version, allows findings to produce a failing exit code for CI gates; distinguish this from scanner/config errors.

**Question 29.** Why not run code scans on both rules/ and src/main in the same job?

**Answer:** Intentionally unsafe positive fixtures in rules/ would fail production scans; rule tests and source scans need separate target scopes.

**Question 30.** Is it right to scan only files with findings to compute coverage?

**Answer:** No. Files without findings can still be parsed; an independent source manifest/diagnostics is required.

**Question 31.** What denominators do precision and recall use?

**Answer:** TP/(TP+FP) and TP/(TP+FN) over a labeled ground-truth fixture set; not automatically production detection efficacy.

**Question 32.** Should a rule with high precision but low recall block PRs?

**Answer:** Depends on severity, scope, risk appetite, and supplemental controls; disclose unmodeled variants and do not treat the rule as blanket assurance.

**Question 33.** If the CI source SHA differs from the deployed artifact, what is the conclusion?

**Answer:** STALE_RESULT/INCOMPLETE for release; scan the exact source/build or prove artifact equivalence per policy.

**Question 34.** Does modifying the ruleset in the same PR leave the security gate trustworthy?

**Answer:** Not automatically. Require protected review, rule diffs, positive fixtures, and policy approval.

**Question 35.** Can a finding be submitted immediately as an exploit report?

**Answer:** Only with real authorized evidence; normally report it as a **potential SSRF code path** needing triage, not a confirmed exploit.

**Question 36.** Whenever RestTemplate is replaced by WebClient, what is the next step?

**Answer:** Audit source/sink models, add fixtures for the new client or update queries, and re-run scanners and runtime tests. Never treat fewer findings as a fix.

**Question 37.** How does recording accepted risk differ from false positive?

**Answer:** Accepted risk is a real issue deferred/unfixed with authority and expiry; FP is an incorrect analyzer conclusion about code/flow.

**Question 38.** What must a successful lab conclusion contain?

**Answer:** Rule YAML + annotated tests + test/scan results + source coverage + known gaps + triage + remediation + CI policy, with tool/rule/source versions.

## 36. Execution and Self-Review Checklist

### A. Objectives, Scope, and Authorization

- [ ] Policy and threat model of the internal API clearly recorded.
- [ ] Internal route distinguished from an actual trust boundary.
- [ ] Application, scanner, and ruleset owners designated.
- [ ] Authorization confirmed for the repository being scanned.
- [ ] No code/DAST run on production without approval.
- [ ] Fixtures use example.test and synthetic data.
- [ ] No tokens/PII or internal secrets in Markdown, fixtures, or logs.
- [ ] Source families identified across request DTOs/headers/queries/queues.
- [ ] HTTP client sinks identified by library/framework.
- [ ] List of known source/sink gaps documented.
- [ ] Positive/negative test criteria written before the rule.
- [ ] No claim that the rule catches all SSRF.

### B. Writing the Semgrep Rule

- [ ] Rule YAML has **rules** key and a stable ID.
- [ ] **languages: java** matches scope.
- [ ] **mode: taint** fits flow type.
- [ ] **pattern-sources** match actual APIs.
- [ ] **exact: true** used intentionally.
- [ ] **pattern-sinks** match the right method/URL argument position.
- [ ] **focus-metavariable** isolates the destination argument.
- [ ] Metadata CWE, message, and remediation are not overstated.
- [ ] Severity reflects a review signal, not claimed exploit proof.
- [ ] Do not blindly model sanitizeUrl/normalizeUrl as sanitizers.
- [ ] Rationale documented if adding custom propagators/sanitizers.
- [ ] Rule uses no Pro-only capability beyond entitlement without noting it.
- [ ] Plan exists for type-aware sinks to reduce receiver-collision FPs.
- [ ] Rule owner and review triggers documented.
- [ ] No broad suppressions just to get a green CI.

### C. Fixtures and Rule Testing

- [ ] YAML and Java test fixture share the same basename.
- [ ] Java fixture is syntactically parseable code.
- [ ] **ruleid** comment placed directly before expected match line.
- [ ] **ok** comment placed directly before expected non-match line.
- [ ] Positive case for getParameter→getForObject included.
- [ ] Positive case for getHeader→getForObject included.
- [ ] Positive case through local aliases included.
- [ ] Negative case for server-owned constant URL included.
- [ ] Negative case where source does not flow to sink included.
- [ ] Negative case for source with no outbound call included.
- [ ] Unsupported variants logged as KNOWN_GAP, not mislabeled ok.
- [ ] **semgrep validate** run per CLI version.
- [ ] **semgrep test** run and mismatch/line details inspected.
- [ ] Annotations not altered to fit a broken rule without policy review.
- [ ] v2 getForEntity fixture added if adding the new sink.
- [ ] Fixture for FP from non-HTTP-client receiver included.
- [ ] Any rule/engine change triggers the regression suite.
- [ ] Test results tied to exact rule and Semgrep versions.
- [ ] Test fixtures excluded from production source scans in CI.

### D. Source Scanning and Triage

- [ ] Scan target is **src/main/java** or approved source directory.
- [ ] Source commit and branch recorded.
- [ ] Rule config/hash recorded.
- [ ] Scanner version/edition recorded.
- [ ] No fatal parser/engine errors ignored.
- [ ] File skips and ignores checked.
- [ ] Source manifest created pre-scan to measure coverage.
- [ ] Every finding has source/sink lines and context.
- [ ] Actual receiver verified as a network HTTP client.
- [ ] For FPs, rationale logged and negative fixture added.
- [ ] For FNs, source/sink variant logged and positive fixture added.
- [ ] For confirmed risks, remediation plan/owner recorded.
- [ ] For accepted risks, approver/expiry and review triggers exist.
- [ ] Not labeled FP merely due to temporary network egress blocks.
- [ ] 0 findings not treated as full security assurance.
- [ ] Duplicate findings from Semgrep/CodeQL correlated, provenance kept.
- [ ] Whole rule not altered/disabled to hide an unreviewed issue.

### E. Remediation and Runtime Verification

- [ ] API accepts destination key instead of client-supplied arbitrary URL.
- [ ] Server-owned destination mapping uses an allowlist.
- [ ] URI scheme/host/port restricted to approved destinations.
- [ ] Redirect policy disabled or re-validated per hop.
- [ ] DNS/resolved IP policy enforced at connection boundary.
- [ ] Network egress default-deny policy verified.
- [ ] Credentials not forwarded to untrusted destinations.
- [ ] Valid-key positive test against controlled sink exists.
- [ ] Unknown-key negative test with no outbound exists.
- [ ] Test ensuring unexpected X-Callback-Url is ignored exists.
- [ ] Authentication/role/tenant negative scenarios included if applicable.
- [ ] No-side-effect assertions present for denied cases.
- [ ] Independent tests avoid production metadata/secret endpoints.
- [ ] ZAP/DAST runs within allowed scope/rate with monitored health.
- [ ] ZAP 0 alerts not inferred as all SSRF fixed.
- [ ] Semgrep + integration tests re-run on the fixed artifact.

### F. CI/CD, Versioning, and Handoff

- [ ] CI validates YAML before scanning code.
- [ ] CI runs Semgrep rule unit tests with required positives/negatives.
- [ ] Semgrep scan uses explicit config with the exact rule ID.
- [ ] Monitor-only vs blocking policy explicitly defined.
- [ ] **--error** used with control, without causing teams to bypass jobs.
- [ ] Scanner errors/timeouts/empty scope result in INCOMPLETE.
- [ ] Scan report matches exact source SHA, no stale results.
- [ ] Artifacts enforce ACLs/retention and redaction.
- [ ] Rules/fixtures/CI config have protected reviewers.
- [ ] PRs cannot silently delete positive tests.
- [ ] Fork PRs receive no production credentials.
- [ ] Dependencies/actions/images pinned in production.
- [ ] Rule capability coverage reported separately from file coverage.
- [ ] Known gaps have owners and priorities.
- [ ] FP/FN on labeled fixtures reported with denominators.
- [ ] Process exists to disable/rollback a buggy rule via change ticket.
- [ ] Review scheduled after Java/Spring/HTTP library/Semgrep upgrades.
- [ ] Finding triage ownership and remediation SLAs defined.
- [ ] Approved waivers governed with expirations.
- [ ] Reports do not call unverified findings confirmed exploits.
- [ ] CI status PASS applies only within the properly tested scope.
- [ ] SAST, CodeQL, and ZAP not conflated into a single scanner.

## 37. Practice Grading Rubric (100-Point Scale)

Learners must submit **rule, fixture, test evidence, and report**. High scores cannot be awarded for prose alone if **semgrep test has not run/failed** in the lab workspace; if the environment lacks support, submit **NOT_EXECUTED/INCOMPLETE** rather than fabricating results.

| Evaluation Group | Max Points | Pass Requirement |
|---|---:|---|
| Threat model and policy | 15 | Identify internal API, trust boundary, SSRF risk, scope |
| Rule YAML & semantics | 25 | Taint sources/sink, exactness, focus, proper metadata |
| Unit fixtures/test-first | 20 | Positive/negative annotations, test runner results |
| Triage, FP/FN, remediation | 15 | Source/sink evidence, known gaps, server-owned mapping |
| CI/CD and scanner health | 15 | Validate→test→scan, fail-closed, scope/versions |
| Documentation, safety, handoff | 10 | Owner, evidence, no secrets, limitations, references |
| **Total** | **100** | No bonus points exceeding total |

### 37.1. Detailed Component Breakdown

**A. Threat model (15 points)**

- 5 points: explains why internal routes are **not inherently trusted**.
- 5 points: distinguishes untrusted sources from outbound sinks.
- 5 points: records objectives/authorization/scope and safe verification.

**B. Rule (25 points)**

- 5 points: rule YAML parses/validates.
- 5 points: two accurate request source patterns.
- 5 points: getForObject sink with URL argument focus.
- 5 points: severity/message/metadata state limits and remediation.
- 5 points: distinguishes rule v1 limitations and adds no blind sanitizers.

**C. Unit tests (20 points)**

- 5 points: 3 positive fixtures like P01–P03.
- 5 points: 2 negative fixtures like N01–N02.
- 5 points: annotations/file naming follow convention.
- 5 points: **actual semgrep test results** passing or failures fully analyzed. Do not award these 5 points for "expected PASS" alone.

**D. Triage and remediation (15 points)**

- 5 points: explains a finding by source→sink, receiver type, runtime exposure.
- 5 points: distinguishes FP/FN with an added case.
- 5 points: proposes server-owned destination mapping and redirect/egress tests.

**E. CI/CD (15 points)**

- 5 points: Validate→test→scan in exact order.
- 5 points: explicit scan scope + versioning and artifacts.
- 5 points: PASS/FAIL/INCOMPLETE statuses without continue-on-error bypass.

**F. Handoff (10 points)**

- 5 points: report includes exact tool version, rule/commit, test evidence, owner.
- 5 points: limits, no secrets, allowed scope, and review triggers.

### 37.2. Mandatory Failure Conditions Regardless of Score

- Ran active DAST or outbound requests to unauthorized systems.
- Published real tokens/PII/license keys in test artifacts.
- Fabricated scan results or marked PASS without running the scanner.
- Deleted positive fixtures/rule logic just to turn the gate green without explanation.
- Ignored parser/validation failures on the new rule while reporting "all clear."
- No testable security requirement or source/sink definition.

This is a **proposed course grading rubric**, not an official policy of a specific organization. Adapt to lab permissions/conditions and training policies.

### 37.3. Recommended Achievement Tiers

| Tier | Score | Characteristics |
|---|---|---|
| Needs work | Below 60 | Missing test evidence, scope, or semantics |
| Basic pass | 60–74 | Rule v1 and fixtures run, gaps documented |
| Good | 75–89 | Reasonable rule precision, clear triage/remediation |
| Excellent | 90–100 | Adds v2 regression, coverage, CI controls, and clear handoff |

Never use numeric scores to override the **mandatory safety conditions** above.

## 38. Custom SAST Rule Handoff Report Template

### 38.1. Assessment Record

~~~yaml
# Report template for the learner, NOT Semgrep native configuration.
assessment:
  id: "LAB-INTERNAL-API-SSRF-001"
  date: "2026-12-07"
  lesson: "Writing and Testing a SAST Rule for an Internal API"
  serviceName: "DEVSECOPS_SAST_DAST"
  owner: "learner-and-appsec-reviewer"
  objective: "Detect request-derived URLs passed to outbound HTTP clients"
target:
  repository: "training-internal-api"
  commitSha: "RECORD_ACTUAL_SHA"
  environment: "offline-source-lab"
  language: java
  framework: "Spring"
  authorizedScope: "LOCAL_ONLY"
scanner:
  tool: "Semgrep"
  cliVersion: "RECORD_AFTER_INSTALL"
  engineEdition: "RECORD_CE_OR_PRO"
  ruleId: "internal-api-untrusted-url-to-http"
  ruleFile: "rules/internal-api-untrusted-url-to-http.yaml"
  ruleHash: "RECORD_HASH"
  selectedSourceFiles: "RECORD_FROM_MANIFEST"
  parsedFiles: "RECORD_FROM_SCAN_DIAGNOSTICS"
  skippedFiles: "RECORD_FROM_SCAN_DIAGNOSTICS"
unitTests:
  expectedPositive: 3
  expectedNegative: 2
  actualPositiveDetected: "NOT_EXECUTED"
  actualNegativeSilent: "NOT_EXECUTED"
  validationResult: "NOT_EXECUTED"
  testRunnerResult: "NOT_EXECUTED"
  evidenceRef: "restricted://lab/semgrep-rule-test"
applicationScan:
  mode: "monitor-only"
  sourceDirectory: "src/main/java"
  status: "NOT_EXECUTED"
  findings: "NOT_AVAILABLE"
  reportRef: "restricted://lab/semgrep-scan"
knownLimitations:
  - "@RequestParam/@RequestBody sources not modeled"
  - "Other HTTP clients and sink overloads not modeled"
  - "Cross-method/cross-file propagation may be unsupported"
  - "Receiver type not constrained in v1"
triage:
  reviewedFinding: "NOT_SELECTED"
  receiverTypeVerified: "NOT_VERIFIED"
  exposureVerified: "NOT_VERIFIED"
  classification: "PENDING"
remediation:
  recommended: "server-owned destination key to URI mapping"
  networkControls: "redirect/DNS/IP/egress/credential policy"
  regressionTests: "R01 through R12"
  status: "PLANNED"
ci:
  ruleValidation: "NOT_EXECUTED"
  ruleTests: "NOT_EXECUTED"
  scanJob: "NOT_EXECUTED"
  policyVerdict: "INCOMPLETE"
review:
  appSecReviewer: "RECORD_NAME_OR_ROLE"
  nextReviewTrigger:
    - "Spring or HTTP client refactor"
    - "Semgrep engine or rule change"
    - "New request/queue input source"
  conclusion: "No runtime exploit claim without separate authorized evidence"
~~~

**The NOT_EXECUTED values are intentional**: this is a template, not a fake executed report. When practicing in an authorized repo, fill in **actual test output, source SHA, rule hash, and evidence** before transitioning to PASS.

### 38.2. Code Reviewer Summary

~~~text
Rule:
  internal-api-untrusted-url-to-http

Threat:
  request-controlled URL into server-side outbound HTTP client,
  potential SSRF code path.

Static verification:
  Semgrep rule validates? [actual yes/no]
  Positive tests detected? [actual n/N]
  Negative tests silent? [actual n/N]
  Full source scan complete? [actual]
  Found issues? [actual n]
  Known gaps? [list]

Remediation:
  server-owned destination catalog
  redirect/DNS/IP/egress and credential protections

Runtime:
  ZAP/integration test on authorized sandbox? [actual]
  Positive/negative destination controls? [actual]

CI:
  monitored or blocking? [policy]
  scanner failure classification? [policy]
  policy files protected by review? [yes/no]

Risk:
  accepted exceptions and expiry? [if any]
  remaining uncertain paths? [list]
~~~

### 38.3. How Should a Reviewer Continue the Work?

The reviewer should not have to repeat ambiguous steps; the dossier should clearly specify:

1. Check out the **exact commit** containing the rule and fixture.
2. Install the **pinned Semgrep version**.
3. Run **validate** and **test**.
4. Run scan on **src/main/java**.
5. Open the report and source→sink findings.
6. Cross-check **known gaps** and the test matrix.
7. Verify the fix via unit/integration tests.
8. If needed, run ZAP in an authorized sandbox.
9. Decide **PASS/FAIL/REVIEW/INCOMPLETE** per policy, recording owner/due date.

### 38.4. Where to Extend After This Lesson?

- **Advanced 1:** model **@RequestParam("url")** as a Spring source, with fixtures.
- **Advanced 2:** model **@RequestBody PreviewRequest.url** and DTO getters.
- **Advanced 3:** add RestTemplate.getForEntity and exchange overloads.
- **Advanced 4:** write a custom CodeQL query for cross-method source→sink.
- **Advanced 5:** integrate the rule into a Semgrep CI policy with baseline/protected rule review.
- **Advanced 6:** measure precision/recall on a labeled corpus of a real framework.
- **Advanced 7:** use ZAP and a test sink on isolated staging to verify egress behavior.
- **Advanced 8:** write an equivalent rule for Kotlin/WebClient HTTP clients, with separate tests.

Each extension should preserve **test-first, source/sink precision, no secrets, and scoped evidence**.

## 39. Official References

These sources help learners verify syntax details for **the exact version in use**. Do not assume examples in this lesson run identically across all versions/editions.

### Semgrep — Rules, Taint, Testing, and CLI

- [Semgrep — Test rules](https://docs.semgrep.dev/writing-rules/testing-rules): **ruleid/ok/todoruleid/todook** annotations, placing fixtures alongside rules, test commands, and separating rules/targets.
- [Semgrep — Taint analysis overview](https://docs.semgrep.dev/writing-rules/data-flow/taint-mode/overview): **mode: taint**, sources, sinks, exactness, propagation, sanitizers.
- [Semgrep — Rule syntax](https://semgrep.dev/docs/writing-rules/rule-syntax/): YAML structure, patterns, and metavariables.
- [Semgrep — Rule testing guide](https://semgrep.dev/docs/writing-rules/testing-rules/): test-first workflow and annotations.
- [Semgrep — CLI reference](https://docs.semgrep.dev/cli-reference): scan/test/validate subcommands, --error, CLI versions, and output formats.
- [Semgrep — Writing rules](https://semgrep.dev/docs/writing-rules/overview/): custom rule workflow and conventions.
- [Semgrep — Taint mode reference](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/): source/sink/sanitizer behavior and advanced options.
- [Semgrep — Rule testing examples](https://semgrep.dev/blog/2022/testing-autofix-behavior-of-sast-rules/): annotations and test expectations.
- [Semgrep — Semgrep Community Edition](https://semgrep.dev/products/community-edition): engine availability and community scope.
- [Semgrep — Scan with Semgrep in CI](https://semgrep.dev/docs/deployment/core-deployment): CI deployment guidance by product.
- [Semgrep — Source and scanner diagnostics](https://semgrep.dev/docs/cli-reference): skipped files/errors/output behavior.

### CodeQL, Java/Spring, and Runtime Testing

- [GitHub CodeQL — CodeQL documentation](https://codeql.github.com/docs/): database analysis, query suites, and query testing.
- [GitHub CodeQL — Analyzing data flow in Java](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-java/): source-to-sink analysis for Java.
- [GitHub CodeQL — CodeQL query tests](https://codeql.github.com/docs/writing-codeql-queries/testing-custom-queries/): building expected results for custom QL.
- [Spring Framework — RestTemplate API](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): HTTP client calls, URL overloads, and API behavior.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): destination allowlists, DNS/IP checks, redirects, and defense-in-depth.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): internal APIs still need policy/least privilege.
- [OWASP — API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x00-header/): API authorization and trust boundaries.
- [OWASP ZAP — Documentation](https://www.zaproxy.org/docs/): proxy, DAST, scanner scope, and authentication.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/): scan job orchestration and report context.
- [OWASP — Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): scoping, evidence, and retesting procedures.

**Exercise conclusion:** A useful custom SAST rule is not judged by "YAML looks reasonable" or "CI is green." For an internal API, the learner must **define trust boundaries, write accurate sources/sinks, create ruleid/ok fixtures, run unit tests, inspect source→sink evidence, disclose missing source/sink variants, remediate via server-owned destination policies, and combine with authorized runtime verification**. Semgrep measures static code; CodeQL can support more complex dataflow when modeled; ZAP and integration tests supply evidence from the running application. Every conclusion must carry **source SHA, rule/engine version, scope, scanner health, test results, reviewer, and residual risk**.
