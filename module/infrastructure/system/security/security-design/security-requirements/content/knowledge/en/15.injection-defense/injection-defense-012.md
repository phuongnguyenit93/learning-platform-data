# Malicious payload testing — Proving data does not become instructions

## 1. What must testing prove?

A testing team sends a list of “attack” strings to an API. Every request returns status 200 or 400, with no obvious error. The team concludes the feature has no injection.

That conclusion lacks sufficient foundation. HTTP status codes do not reveal whether query semantics changed, extra processes ran, data was stored and executed in another flow, or the browser created unintended structure.

In the Injection defense chapter, **malicious payload testing** means submitting data crafted to challenge an interpretation boundary, then observing whether data keeps its intended role per contract.

This lesson aims to turn “trying a few payloads” into verifiable security requirements:

- Know which source a payload comes from and which interpreter it reaches.
- Choose test cases per language, position, and control being verified.
- Define the exact expected outcome before running.
- Observe responses, execution structure, and relevant side effects.
- Distinguish passing evidence, defect findings, and inconclusive cases.
- Keep test data and test environments within managed scope.

OWASP classifies injection by interpreter or sink such as SQL, OS command, LDAP, XPath, and browser content. Payload selection must follow the corresponding boundary rather than reusing one generic string list for every feature. Reference [OWASP Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html).

## 2. Payloads, paths, and oracles are three distinct components

### 2.1. A payload is test data, not a conclusion

A payload can be an apostrophe, a string resembling a query operator, a hyphen-prefixed name, or markup with a marker. It carries meaning only when placed in the right context.

An SQL-like string in a note field can be completely valid if stored via binding and displayed as text. Do not expect every seemingly “malicious” datum to be rejected.

Conversely, a purely alphanumeric string can select an unauthorized resource. An ordinary-looking character set does not prove safe business semantics.

### 2.2. Paths show where data is interpreted

Identify:

```text
Input source
    -> parser / decoding
    -> validation / normalization
    -> storage or queue
    -> point of use
    -> interpreter or sink
    -> observed side effects
```

Sources can be query parameters, JSON, multipart metadata, headers, imported files, or stored records. Sinks can reside in background jobs, admin pages, or report export tools rather than the endpoint initially receiving the data.

### 2.3. An oracle is the rule deciding the correct outcome

In testing, an **oracle** is the criterion determining whether behavior meets requirements. For example:

- The query template stays intact and the payload is bound as one value.
- The launcher receives the exact single executable with permitted arguments.
- A text field is rendered by the browser as a text node, not a payload-created element.
- No rows from another tenant appear in results.
- No files outside the test area are created or altered.
- Wrong-type input is rejected before reaching the sink.

“No error message seen” is an observation, not an oracle sufficient for every boundary.

## 3. Building a test-point inventory from the threat model

Before selecting payloads, build a minimal table:

| Component | What to record |
|---|---|
| Feature | Specific search, update, upload, export, or job |
| Permissions | Permitted roles and tenants |
| Source | Field, header, file, message, or previously stored data |
| Transformations | Parse, decode, trim, normalize, concatenate, or serialize |
| Sink | Query API, shell, argv, template engine, DOM, or other parser |
| Expected control | Binding, fixed mapping, safe API, encoding, or sanitizer |
| Oracle | Permitted structure and side effects |
| Observation point | Response, query adapter, launcher, DOM, database, queue |
| Test data | Fixture and run-specific markers |
| Limitations | Unobserved branches, untested platforms, or untested configs |

For instance, a search endpoint may have two separate sinks: a database query finding records and an HTML page displaying the search term. Payloads and oracles for these two sinks differ.

A note-saving feature may require testing three usage sites: user page, admin page, and notification email. Checking only the save endpoint's response leaves downstream interpretation paths untested.

The inventory need not list every internal variable, yet must pinpoint places where data crosses trust boundaries or gains new control semantics.

## 4. Selecting payloads around a concrete hypothesis

A good test case can be phrased:

> If field X's value were concatenated into structure Y, variant P would alter observation Z. The requirement states Z remains per contract.

This builds hypothesis-driven test cases instead of blasting many strings hoping for an odd response.

| Category | Illustrative probe | Hypothesis to verify | Appropriate oracle |
|---|---|---|---|
| SQL or query language | Quotes and condition-like strings | Does input alter query structure? | Template, binding, and returned row set |
| Object-based NoSQL | An object containing operators in a string field | Is input turned into query structure? | Type rejected; query structure unexpanded |
| OS command | String containing separators or newlines | Does input enter shell code? | Launcher and argv; no out-of-contract tasks |
| Arguments or options | Value such as `--help` | Is data interpreted as an out-of-set option? | Value rejected or handled in finalized slot |
| Templates | Benign arithmetic expression like `{{7*7}}` | Is normal content evaluated as a template? | Value preserved or feature-expected behavior |
| HTML text | Markup with marker, no script needed | Does a text field become HTML structure? | DOM renders text per requirement |
| Headers or logs | Marker with CR/LF representations | Does data create new fields or records? | Header/log structure unaltered |
| Paths | Parent segments or separators in test area | Can data select out-of-area resources? | Actual target and test-area state |

Probes in the table are not universal payloads. For example, a template editor is permitted to evaluate expressions; returning 49 in that feature is not automatically a bug. A plain-text field unexpectedly evaluating the same string is behavior requiring investigation.

Likewise, a rich-text system may allow certain HTML tags. Seeing tags appear does not suffice to declare XSS. Content policies and ability to trigger unauthorized behavior must be examined.

## 5. Designing test datasets able to distinguish outcomes

### 5.1. Using multi-scope fixtures

For a tenant-scoped search feature, prepare:

```text
Tenant A:
  A1: name = Normal customer
  A2: name = QA_7F31' OR 'x'='x

Tenant B:
  B1: name = OTHER_TENANT_MARKER
```

If the feature is exact-match search by name, a tenant A request searching for A2's name must return only A2. Never A1 or B1.

This setup verifies multiple properties:

- The system does not reject data solely for containing quotes if the contract permits them.
- The payload is matched as a literal value.
- Results do not expand to non-matching rows.
- The tenant condition remains active.

If the fixture holds only one row, an expanded query might still return one row and make the test appear to pass.

### 5.2. Run-specific markers

Markers help correlate inputs, states, and outcomes across components. Use a test code that is not a real credential, stands out from background data, and stays within length limits.

Markers can combine case ID and run ID. Never use personal data or secrets to make payloads “more realistic.”

Know where the marker is expected to appear. A marker appearing in logs does not prove command injection; it may simply be logged as data. A marker appearing inside an out-of-contract DOM structure is a different class of observation.

### 5.3. Distinguishing controls from suspect payloads

Each group should include:

- Ordinary business input confirming the flow works.
- Valid input with characters prone to mishandling, such as names with quotes.
- Probes testing structural modification.
- Out-of-contract cases that should be rejected.
- Cases verifying observability works.

If normal requests fail too, differences cannot be attributed to the payload.

## 6. Defining expected outcomes prior to execution

Three behaviors can typically be valid, yet must be chosen per field and feature:

1. **Reject:** data has the wrong type or falls outside permitted values.
2. **Accept as data:** free-form content is bound, stored, or rendered per context.
3. **Transform per policy:** e.g., rich text processed by a sanitizer per published contract.

Do not write a test with criteria like “returning 400, keeping literal, or sanitizing are all fine.” Overly broad criteria can accept a business bug or an unintended control.

An illustrative test case:

```yaml
caseId: INJ-SQL-LITERAL-01
requirement: QUERY_VALUES_ARE_BOUND
entryPoint: customer-search.name
context: exact-match-search
fixture: tenant-a-and-tenant-b
input: "QA_7F31' OR 'x'='x"
expected:
  acceptedAsData: true
  queryTemplateUnchanged: true
  boundValueEqualsInput: true
  returnedIds:
    - A2
  forbiddenReturnedIds:
    - A1
    - B1
  unexpectedWrites: 0
evidence:
  - query-adapter-observation
  - response-result-set
  - fixture-state-after-request
```

This is a lesson description, not a mandatory schema for any test tool. The point is that the case binds source, context, oracle, and evidence to the same requirement.

## 7. Testing at the sink before concluding from responses

### 7.1. Query sinks

For parameterized queries, observe the query template and binding, then verify semantics against a test database.

Do not check only that `prepareStatement` was called: the application might have concatenated input into SQL prior to that call. Also do not treat a rendered query string in logs as sole evidence, since observability tools can interpolate values even when the driver bound them.

Structural parts like sorts need their own oracle: only fragments from the fixed mapping appear. Sending an out-of-set sort must be rejected per contract, never silently converted to raw SQL.

Reference data and structure boundaries in [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html).

### 7.2. Command and argument sinks

Use a test launcher to record executable, individual arguments, and permitted environment. With separator probes, verify no out-of-design synthesized shell strings appear.

Splitting argv properly does not prove every argument is semantically safe. Test option-like inputs, unauthorized paths, or tool choices disallowed by contract.

A benign probe program can record argument structure inside the test area. Destructive operations are unnecessary to prove a boundary flaw.

### 7.3. Browser sinks

For plain-text fields, use markers inside markup such as:

```html
<b data-qa="QA_7F31">probe</b>
```

The oracle is not just “the response contains that string.” Verify whether the browser renders the content as text or builds an input-supplied `b` element.

A markup probe does not prove script execution capability. If requirements need testing JavaScript, attribute, or URL boundaries, design cases matching those contexts using controlled test signals.

Inspect the DOM after relevant client-side operations, not solely the initial HTML response. Safe initial content can flow into another DOM API later.

OWASP WSTG emphasizes analyzing reflection context when testing XSS. See [Testing for Reflected Cross Site Scripting](https://owasp.github.io/www-project-web-security-testing-guide/stable/4-Web_Application_Security_Testing/07-Input_Validation_Testing/01-Testing_for_Reflected_Cross_Site_Scripting).

### 7.4. Asynchronous or stored sinks

A payload can be accepted and stored properly yet concatenated into a query or template when another job runs. Test cases must reach the consumption step.

Evidence must correlate the original record, event or job ID, consumer version, and post-processing outcome. Never mark PASS as soon as the save endpoint returns success.

## 8. Java example: verifying query structure via a recording adapter

The following example illustrates only testing at the boundary between application and query adapter. It does not connect to a database and does not prove driver correctness or SQL results.

```java
import java.util.List;
import java.util.Objects;

public final class InjectionBoundaryTestExample {
    private static final String EXPECTED_SQL =
            "SELECT id FROM customers "
            + "WHERE tenant_id = ? AND customer_name = ?";

    record QueryCall(String sql, List<String> values) {
        QueryCall {
            Objects.requireNonNull(sql);
            values = List.copyOf(values);
        }
    }

    interface QueryGateway {
        void execute(QueryCall call);
    }

    static final class CustomerRepository {
        private final QueryGateway gateway;

        CustomerRepository(QueryGateway gateway) {
            this.gateway = Objects.requireNonNull(gateway);
        }

        void findExact(String authorizedTenantId, String name) {
            Objects.requireNonNull(authorizedTenantId);
            Objects.requireNonNull(name);

            gateway.execute(new QueryCall(
                    EXPECTED_SQL,
                    List.of(authorizedTenantId, name)));
        }
    }

    static final class RecordingGateway implements QueryGateway {
        private int callCount;
        private QueryCall lastCall;

        @Override
        public void execute(QueryCall call) {
            callCount++;
            lastCall = call;
        }
    }

    static void verifyBoundary(String payload) {
        RecordingGateway gateway = new RecordingGateway();
        CustomerRepository repository = new CustomerRepository(gateway);

        // Tenant value is a fixture from an authorized context.
        String tenant = "tenant-a";
        repository.findExact(tenant, payload);

        require(gateway.callCount == 1, "UNEXPECTED_CALL_COUNT");
        require(gateway.lastCall != null, "MISSING_QUERY_CALL");
        require(EXPECTED_SQL.equals(gateway.lastCall.sql()),
                "QUERY_TEMPLATE_CHANGED");
        require(List.of(tenant, payload).equals(
                        gateway.lastCall.values()),
                "BOUND_VALUES_CHANGED");
    }

    static void require(boolean condition, String code) {
        if (!condition) {
            throw new AssertionError(code);
        }
    }

    public static void main(String[] args) {
        List<String> cases = List.of(
                "Normal customer",
                "O'Neil",
                "QA_7F31' OR 'x'='x",
                "QA_7F31/*probe*/",
                "Test customer");

        for (String value : cases) {
            verifyBoundary(value);
        }
    }
}
```

This test checks two distinct things: the SQL template does not change and data travels through the value list. Avoid relying on `assert`, which depends on JVM flags; the helper throws explicitly when conditions fail.

However, the real adapter can still be miswritten by taking `values` and interpolating them into SQL. Hence tests against the real JDBC adapter and database fixture are needed. A test double must never hide gaps in downstream layers.

Similarly, the parameter name `authorizedTenantId` does not perform authorization. Separate cases are needed verifying tenant comes from a trusted context and callers cannot pick unauthorized data.

To verify that the test harness itself catches broken boundaries, an intentionally flawed fixture can be used purely inside an isolated suite without executing dangerous queries. The harness must fail when query templates change or values are not kept separate.

## 9. Testing transformations and representations

A payload may traverse URL decoding, JSON parsing, Unicode normalization, or duplicate-parameter handling. Transformations must be specified per protocol.

Test case groups should cover:

- Direct representation of special characters in permitted fields.
- Valid protocol-level encoded representations.
- Malformed-encoding or wrong-type input.
- Unicode characters and normalized forms if processed by the product.
- Duplicate fields or conflicting data sources if supported by the parser.
- Different positions such as query, body, headers, or filenames.
- Length bounds and nested structures per defined budget.

Do not repeatedly decode payloads until they “look dangerous.” That can fabricate a processing path absent in the real system. Each layer must be tested per its specific parsing responsibility.

When two layers see two different representations, observe both before and after transformation. A gateway filter blocking direct strings does not prove the repository or template engine is safe for all valid data reaching them.

Fuzzing helps generate variants, yet needs clear test properties. Sending many strings without an oracle merely inflates traffic and responses to inspect.

## 10. Testing stored-then-reused data

A multi-step test scenario can include:

```text
Create data containing marker
        |
        v
Verify proper storage and capture record ID
        |
        v
Trigger read flow / job / admin page
        |
        v
Wait for defined completion condition
        |
        v
Observe sink and side effects
        |
        v
Clean up fixture via run-owned ID
```

Verify the payload actually reached the consumption step. If the job didn't run or read the wrong record, seeing no side effect is not proof of defense.

For stored XSS, admin pages may use different templates from user pages. For second-order query injection, reporting or sync jobs may use a different repository from the initial save endpoint.

Test cases must distinguish:

- Payload storage failed per contract.
- Stored successfully and handled downstream as data.
- Stored successfully yet consumer not observed.
- Downstream interpreted data as unintended instructions.

The third state is inconclusive evidence, not PASS.

## 11. Organizing test environments and test data

Payload testing should have a defined system and data scope. This ensures repeatable results without impact outside the test target.

An appropriate test configuration may include:

- Dedicated database fixtures and test tenants.
- Accounts with the roles under test, never defaulting to admin privileges.
- File stores, queues, and workers belonging to the test run or namespace.
- Mock integration targets or internal endpoints managed by the test team.
- Limits on request rate, case count, duration, and resources.
- Correlation via run ID and case ID.
- Data cleanup based on trusted IDs or namespaces.

Do not use external addresses or real resources as test signals unless included in the scoped design. A local marker, recording adapter, or internal probe usually suffices to verify the needed boundary.

When testing timing, establish a baseline, repetition count, and ways to isolate system load effects. A single slow response does not prove command interpretation. Do not choose unbounded long-running tasks simply to make differences obvious.

Cleanup is also an operation needing design: never build delete commands from the test payload itself. Use predetermined record IDs, job IDs, or test directories, and verify state post-cleanup.

## 12. Security requirements set for testing activities

The following IDs are examples and must tie to project features and evidence sets.

### PAYTEST-01 — Mapping from requirements to sinks and test cases

Every injection boundary in scope must have a requirement, data source, sink, expected control, and appropriate representative cases. Never log solely scanner names or payload counts executed.

**Evidence:** traceability matrix linking requirements, sinks, and test cases; list of uncovered branches.

### PAYTEST-02 — Every case has an oracle before running

Acceptance, rejection, or transformation outcomes must be defined per contract before execution. Never interpret any response as success after seeing the output.

**Evidence:** case definitions with expected behavior, data state, and observation points.

### PAYTEST-03 — Cover relevant data usage paths

Testing must include direct paths, stored-then-reused data, asynchronous jobs, and distinct output contexts within feature scope.

**Evidence:** correlated record/job IDs; consumer status and observation of the sink actually running.

### PAYTEST-04 — Verify both structure and side effects

Do not rely solely on status codes or response strings. Include appropriate evidence of query, argv, DOM, or interpreter structure alongside critical data or side effects per requirement.

**Evidence:** sanitized adapter logs, fixture state snapshots, DOM assertions, or structured probe outputs.

### PAYTEST-05 — Include controls and harness checks

Suites must confirm normal flows succeed and observation points work. Where appropriate, use isolated flawed fixtures or mutations to prove tests catch broken boundaries.

**Evidence:** baselines and harness check results; never rely solely on absence of captured data.

### PAYTEST-06 — Distinguish PASS, FAIL, and inconclusive

Absence of signals is not automatically PASS. Harness timeouts, lacking observation rights, idle consumers, or lost artifacts must be recorded with exact status.

**Evidence:** classification rules and reports with reasons; list of unexecuted or inconclusive cases.

### PAYTEST-07 — Manage test data and test impact

Payloads, fixtures, accounts, integration targets, and test budgets must stay within defined scope. Never use real credentials as markers or put sensitive data in artifacts.

**Evidence:** test environment configs, fixture inventories, and cleanup outcomes.

### PAYTEST-08 — Reproducible corpora and configurations

Payload sets must be versioned or reproducibly sourced; critical platform, parser, driver, and engine choices must be recorded. For fuzzing, save seeds and generators where appropriate.

**Evidence:** case IDs, corpus versions, environment versions, and minimal reproduction data.

### PAYTEST-09 — Findings become oracle-backed regression tests

Once a flaw is identified, create a reproduction case and oracle for correct behavior rather than merely adding the exact payload to a blocklist. Verify fixes across the same boundary and related branches.

**Evidence:** links among finding, requirement, control change, and regression results.

## 13. Classifying results to avoid false conclusions

| Status | Meaning | Example |
|---|---|---|
| PASS | Case reached required point and met oracle | Query bound properly, returned only permitted fixture rows |
| FAIL | Evidence of requirement violation | Another tenant's data appeared or template evaluated outside feature |
| INCONCLUSIVE | Executed but insufficient evidence | Consumer unobserved, missing artifact, or indistinguishable signal |
| NOT_RUN | Case not executed | Corresponding environment unavailable |
| BLOCKED | Cannot execute due to specific condition | Missing test role account or unready test dependency |

Status names may differ across tools, yet meanings must stay clear. Never fold NOT_RUN or INCONCLUSIVE into PASS rates.

Also distinguish symptoms from root causes:

- A 500 error can be a validation bug, not necessarily injection.
- Differing responses can stem from fixture data or authorization.
- An appearing marker can simply be safe reflection.
- A broader result set can stem from product-permitted wildcards.
- A request blocked by a WAF does not prove the downstream sink is protected.
- A browser failing to execute behavior might be due to CSP or another layer; underlying controls and requirement scope still need evaluation.

Avoid forcing every observation into “vulnerable” or “completely safe.” Good reports state evidence, reproduction steps, and conclusion limits.

## 14. Designing reports and regression integration

A minimal result record can include:

```text
runId
caseId
requirementId
entryPoint
sink
roleAndTenantFixture
corpusVersion
environmentVersion
expectedBehavior
observedBehavior
status
evidenceReferences
cleanupStatus
limitations
```

Including full sensitive requests or responses in every report is unnecessary. Use synthetic data, markers, and references to appropriately access-controlled artifacts.

In CI, structural cases can run quickly at unit or component levels. Cases needing real databases, browsers, or workers belong at appropriate integration tiers. Never replace all integration tests with mocks and declare engine controls verified.

Good regression tests check principles, not just single strings. After fixing SQL concatenation, verify templates and binding with both valid data and probes. After fixing a DOM sink, check node types and contexts rather than merely checking a replaced string.

For randomly generated corpora, reproducible seeds aid investigation. Once a failing case is found, minimize the payload while preserving the violating behavior to create readable regressions.

## 15. Consolidated acceptance matrix

| Scope | Minimal representative cases | Required evidence |
|---|---|---|
| Query values | Normal, quotes, condition-like strings | Template, binding, and fixture result set |
| Query structure | Out-of-mapping sort or field | Rejected before sink or fixed mapping only |
| Commands | Separators, newlines, option-like input | Executable and argv per contract |
| Plain text to HTML | Markup with marker | DOM text, no out-of-requirement structure created |
| Object input | Wrong type or operator in scalar field | Parser/validator and unexpanded query object |
| Stored data | Create then read on another page/job | Linked record, consumer, and sink |
| Encoding | Direct, valid encoding, malformed encoding | Values across layers per contract |
| Permissions | Same payload across tenants/roles | No expansion of data or operations |
| Resources | Size boundaries and test budgets | Rejected or bounded at intended layer |
| Harness | Baseline and detection-capability check | Observation points active, no false PASS |
| Cleanup | Successful and interrupted cases | Test data managed, no out-of-area side effects |

Payload count is not a complete measure of coverage. A thousand variants on one field do not replace an untested sink in a background job.

A more useful metric is the count of boundaries or branches with oracles and evidence, alongside a list of remaining gaps. Never claim “100% injection-proof” from a finite corpus.

## 16. Test-plan building exercise

An application accepts customer notes, stores them in a database, displays them on user and admin pages, and includes them in reports generated by a background worker. The search endpoint supports sort filters and sits behind a gateway rule.

Build a plan:

1. List sources, transformations, and sinks across every flow.
2. Choose one literal payload with special characters and one probe per interpreter.
3. Prepare a two-tenant fixture to detect scope expansion.
4. Write separate oracles for query binding, sort mapping, DOM, and worker.
5. Define how to confirm data reached the asynchronous consumer.
6. Point out which signals are merely preliminary observations, insufficient for conclusions.
7. Define controls and harness verification.
8. State the status when the gateway blocks requests while the sink remains unverified.
9. Design reporting and run-ID-based cleanup.
10. Convert a hypothetical finding into a boundary-checking regression rather than a blocklist.

The outcome should enable someone else to reproduce and reach the same conclusions without guessing from status codes or intuition about payloads.

## 17. References

- [OWASP Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html): sink classification and defense boundaries.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html): data binding and fixed structures.
- [OWASP WSTG — Reflected Cross Site Scripting](https://owasp.github.io/www-project-web-security-testing-guide/stable/4-Web_Application_Security_Testing/07-Input_Validation_Testing/01-Testing_for_Reflected_Cross_Site_Scripting): testing by reflection context.
- [OWASP Web Security Testing Guide repository](https://github.com/OWASP/wstg): testing documentation and locating guide versions.

Payload testing provides value when it proves a security boundary holds across real data flows. Payloads are the instrument; oracles, observation points, and evidence limits determine whether conclusions stand up to acceptance.
