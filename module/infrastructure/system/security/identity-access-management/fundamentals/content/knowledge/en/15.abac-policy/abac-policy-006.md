# Policy Condition — Conditions in ABAC Policies

## 1. What Question Does a Policy Condition Answer?

In Attribute-Based Access Control (ABAC), permission decisions are formed from attributes of the subject, resource, action, and environmental context. NIST describes ABAC in terms of these data groups and the policies, rules, or relationships used to evaluate them. Source: [NIST SP 800-162 — Guide to ABAC Definition and Considerations](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

A policy condition is a conditional expression that determines whether a rule satisfies the requirements to contribute its effect.

For example, an application has a policy for downloading internal reports:

> Allow downloading a department report when the user and membership are active, the user belongs to the report's tenant and department, the report is published, and the download time falls within the publication window.

In the sentence above:

- The operation to protect is downloading a report.
- The resource is a specific department report.
- The desired effect of the rule is permit.
- Requirements on status, tenant, department, and time form the condition.

A condition can be written concisely yet still have the wrong scope, rely on untrusted data, or carry semantics different from what the author intended. Therefore, input data, operators, error handling, and the condition's position in the overall policy must be clarified.

## 2. Distinguishing Rule Scope, Condition, Effect, and Final Decision

### 2.1. An Illustrative Rule

The structure below is YAML-like pseudocode to express the idea, not a runnable schema for a specific policy engine:

```yaml
ruleId: department-report-download
effect: PERMIT

target:
  action: report:download
  resourceType: department-report

condition: |
  subject.active == true
  AND membership.active == true
  AND subject.tenantId == resource.tenantId
  AND subject.departmentId == resource.departmentId
  AND resource.published == true
  AND environment.now >= resource.availableFrom
  AND environment.now < resource.availableUntil
```

`target` describes the group of requests the rule addresses. `condition` specifies additional requirements. `effect` indicates whether the rule intends to permit or deny when satisfied.

The rule's outcome must still be combined with other rules under the semantics chosen by the system. A true condition is not enough to conclude the request is allowed if other deny rules or mandatory requirements apply.

### 2.2. A False Condition Does Not Flip the Effect

Consider two rules:

```text
Rule P:
    effect = PERMIT
    condition = sameDepartment

Rule D:
    effect = DENY
    condition = documentIsBlocked
```

If `documentIsBlocked=false`, Rule D's condition is not satisfied to deny. That does not automatically create read permission. The request still needs an appropriate permitting source.

Similarly, `sameDepartment=false` does not mean Rule P turns into a DENY rule. It merely fails to provide a permit effect under that condition; the final decision depends on the overall policy.

XACML 3.0 clearly separates target, condition, and rule evaluation: when the target matches, a true condition yields Effect; a false condition yields NotApplicable; a condition error can yield Indeterminate. Source: [OASIS XACML 3.0, Sections 7.9 and 7.11](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html).

The exact names and results above belong to XACML. Do not assume every other library or policy language shares the same evaluation table.

### 2.3. A Mandatory Condition Must Be Placed in the Right Structure

Suppose the first rule permits downloading when tenant and department match. Later, a new rule is added:

```text
PERMIT if subject.role == SUPPORT_ADMIN
```

If the combining mechanism accepts any matching permit rule and there is no mandatory tenant guardrail elsewhere, the new rule can expand permissions beyond what the author of the first rule intended.

In this lesson's example, the same-tenant condition is a mandatory boundary. Department exceptions must not silently drop the tenant boundary. This requirement must be expressed in the overall structure, not only inside a permit branch that another branch can bypass.

## 3. Defining the Attribute Contract Before Writing Expressions

### 3.1. Field Names Do Not Prove Meaning or Trusted Sources

An attribute contract for the example:

| Attribute | Expected type | Illustrative meaning and source |
| --- | --- | --- |
| subject.active | Boolean | Principal status from an accepted identity management source |
| subject.tenantId | Tenant identifier | Active tenant verified for the request |
| subject.departmentId | Department identifier | Department within tenant scope from authoritative org data |
| membership.active | Boolean | Membership of the exact subject in the resource's exact tenant |
| resource.tenantId | Tenant identifier | Metadata of the exact requested report |
| resource.departmentId | Department identifier | Department assigned to the report per management workflow |
| resource.published | Boolean | Trustworthy publication state of the report |
| resource.availableFrom | Timestamp | Start of download window |
| resource.availableUntil | Timestamp | End of download window, exclusive |
| environment.now | Timestamp | Clock controlled by the evaluation system |

The field names are the example's design. Before using them, the application must specify which attributes are required, who may modify them, normalization rules, and freshness requirements.

NIST has a dedicated document on implementing attributes in access control systems. Reference: [NIST SP 800-205 — Attribute Considerations for Access Control Systems](https://csrc.nist.gov/pubs/sp/800/205/final).

### 3.2. Do Not Treat Self-Asserted Attributes as Evidence

A request might contain:

```json
{
  "reportId": "report-204",
  "subject": {
    "departmentId": "finance",
    "active": true
  },
  "environment": {
    "now": "2026-11-26T09:00:00+07:00"
  }
}
```

In this example, the client may only request an operation and supply identifiers per the API contract. The backend must not trust client-asserted department, status, or time to evaluate permissions.

Token signatures protect claim integrity within the verified mechanism's scope. They do not prove claims are sufficiently fresh, match the right tenant, or were issued by an authority authorized for the current purpose.

Resource metadata must also be protected. If someone not permitted to read a report can change the report's department label to their own department, a properly written comparison can still lead to an outcome failing security goals.

### 3.3. Identifiers Need the Right Namespace

Two tenants might both name a department "Finance." If a policy compares display names without checking tenant, two different departments could be treated as one.

In the example, tenant comparison is a separate condition, and department is represented by a stable ID within a defined namespace. Do not use capitalization or display names as proof of being the same unit.

## 4. Combining Conditions with AND, OR, and NOT

### 4.1. AND Intersects Conditions

The report rule simultaneously requires:

```text
sameTenant
AND sameDepartment
AND activeMember
AND published
AND withinAvailabilityWindow
```

One unmet condition suffices to stop this permit rule from granting access. For example, matching department does not compensate for a revoked membership.

Each line should not be read as an independent hint for the engine to pick optionally. In the pseudocode above, every line is a mandatory requirement.

### 4.2. OR Opens an Alternative Branch

Suppose the product allows someone with internal audit responsibility to view reports outside their department, while still requiring the same tenant and all remaining conditions.

A structure matching that requirement is:

```text
sameTenant
AND activeMember
AND published
AND withinAvailabilityWindow
AND (
    sameDepartment
    OR hasApprovedAuditResponsibility
)
```

The audit branch replaces only the department condition. It does not skip tenant, membership status, or time checks.

Compare two simplified expressions:

```text
A: (sameTenant AND sameDepartment) OR auditResponsibility
B: sameTenant AND (sameDepartment OR auditResponsibility)
```

| sameTenant | sameDepartment | auditResponsibility | A | B |
| --- | --- | --- | --- | --- |
| true | true | false | true | true |
| true | false | true | true | true |
| false | false | true | true | false |
| false | true | false | false | false |

The third row shows the critical scope difference. Use parentheses to express intent, rather than expecting readers to memorize operator precedence in a specific language.

### 4.3. NOT Must Distinguish "False" from "Unknown"

The following condition is error-prone:

```text
NOT subject.suspended
```

If the `suspended` attribute is missing, does the system truly know the subject is not suspended, or does it merely lack data? These two situations must not be treated identically.

Under the example's contract, use a verified positive state like `subject.active == true` and refuse to permit when required attributes are absent. That still requires ensuring the status data source is authoritative.

Do not apply one generic three-valued truth table to every engine. Evaluation order, short-circuiting, and error propagation are parts of engine semantics that must be verified.

## 5. Data Types and Comparisons

### 5.1. Numeric Comparison Is Not String Comparison

A policy extension might require:

```text
subject.trainingLevel >= resource.requiredTrainingLevel
```

If one side is the string `"10"` and the other is `"2"`, string ordering can differ from numeric comparison. Another engine might raise a type error instead of comparing.

The contract must specify a numeric type or a meaningful ordering relationship. Do not use label names like `"CONFIDENTIAL"` and `"INTERNAL"` for greater-than/less-than comparisons.

If document classifications exist, the system must define access-level relationships along with incomparable cases. Enum position or alphabetical order does not automatically create a valid classification policy.

### 5.2. Real Booleans Differ from Boolean-Like Strings

```json
{ "active": true }
```

differs from:

```json
{ "active": "true" }
```

In application code, coercing any non-empty value to true can cause `"false"` to be misinterpreted. Validate the schema and accept only Booleans per contract.

Do not fix type errors by defaulting to a value that grants permission. If data is malformed, that must be an observable and handled error state.

### 5.3. Equality Requires Valid Identifiers

In Java:

```java
Objects.equals(null, null)
```

evaluates to true. If used directly as `sameTenant`, having both tenant IDs missing could be treated as matching tenant.

For the example policy, required identifiers must hold valid values before comparison. A clear implementation checks for missing or blank values first, then performs equality.

Do not blindly lowercase or trim all identifiers unless the source contract permits it. Normalization must match the ID-issuing system, not be an arbitrary transformation to increase matches.

## 6. Conditions with Multi-Valued Attributes

### 6.1. Membership and Equality Are Different Operations

Suppose a user participates in multiple projects:

```text
subject.projectIds = { project-a, project-b }
resource.projectId = project-b
```

The condition to ask is whether the resource belongs to the set of projects the user may access:

```text
resource.projectId IN subject.projectIds
```

Comparing an entire set to a string does not mean the same thing. Nor should substring matching on a comma-joined list substitute for ID membership.

### 6.2. "At Least One" and "Every Element" Differ

For a resource requiring multiple certifications:

```text
resource.requiredCertificates = { safety, privacy }
subject.certificates = { safety }
```

Two requirements yield different results:

- Has at least one required certificate: satisfied in the example.
- Has all required certifications: not satisfied.

Choose the operation matching the business rule. Names like `contains`, `containsAny`, or `containsAll` must be checked against the actual data types and library used.

### 6.3. An Empty Set Is Not the Same as Lost Data

In mathematics and many programming APIs, "every element of the empty set satisfies P" evaluates to true. Thus:

```text
ALL certificate IN requiredCertificates SATISFIES hasCertificate(certificate)
```

can be true when `requiredCertificates` is empty.

If the business requires at least one mandatory certificate, add a non-empty check. If an empty set validly means the resource requires no certificates, that outcome may be acceptable.

However, if loading the required list fails and code substitutes `[]`, permissions could expand unintentionally. Separate "source returned a valid empty set" from "source failed or attribute missing."

## 7. Time Conditions

### 7.1. Time Intervals Need Both Endpoints Defined

The example uses a half-open interval:

```text
availableFrom <= now < availableUntil
```

If a report opens from 08:00 to 17:00 in the chosen time zone:

| Timestamp | Time condition result |
| --- | --- |
| Immediately before 08:00 | Not satisfied |
| Exact 08:00 | Satisfied |
| Within interval | Satisfied |
| Exact 17:00 | Not satisfied |

This convention defines exact boundaries. A product may pick another convention, but it must be consistent across policies, storage, and verification.

### 7.2. Absolute Instants and Local Wall-Clock Times

A timestamp like `2026-11-26T09:00:00+07:00` has an explicit offset. The standalone string `09:00` specifies neither date nor time zone.

For fixed publication milestones, convert to absolute instants for comparison. For recurring schedules like "business days from 08:00 to 17:00," add time zone, business-day calendar, and day-rollover rules. If applied in regions with seasonal time changes, specify handling for nonexistent or repeated times.

Overnight ranges, such as 22:00 to 06:00, cannot be expressed correctly as `hour >= 22 AND hour < 6`. Model a schedule or split the interval appropriately against relevant dates.

### 7.3. Clocks and Evaluation Time

`environment.now` should come from a clock controlled by the evaluating party. Use one consistent reference timestamp per evaluation rather than calling the clock repeatedly so boundary conditions do not observe different times.

If clock skew is tolerated, state the bound and meaning explicitly. Blindly adding tolerance time can extend access past the closing deadline.

A permit at start time also does not promise a long-running task stops right when time expires. For downloads or long jobs, specify at which points the condition must continue holding per product requirements.

## 8. Java Example: Distinguishing True, False, and Indeterminate

The code below evaluates only the condition of the stated report-download rule. Callers must identify the right target, bind facts to the right principal and report, and verify sources and freshness before use.

```java
import java.time.Instant;

public final class ReportCondition {

    public enum Result {
        TRUE,
        FALSE,
        INDETERMINATE
    }

    public record Input(
            String subjectTenantId,
            String resourceTenantId,
            String subjectDepartmentId,
            String resourceDepartmentId,
            Boolean subjectActive,
            Boolean membershipActive,
            Boolean reportPublished,
            Instant now,
            Instant availableFrom,
            Instant availableUntil) {
    }

    public static Result evaluate(Input input) {
        if (input == null
                || missing(input.subjectTenantId())
                || missing(input.resourceTenantId())
                || missing(input.subjectDepartmentId())
                || missing(input.resourceDepartmentId())
                || input.subjectActive() == null
                || input.membershipActive() == null
                || input.reportPublished() == null
                || input.now() == null
                || input.availableFrom() == null
                || input.availableUntil() == null) {
            return Result.INDETERMINATE;
        }

        if (!input.availableFrom().isBefore(input.availableUntil())) {
            return Result.INDETERMINATE;
        }

        if (!Boolean.TRUE.equals(input.subjectActive())
                || !Boolean.TRUE.equals(input.membershipActive())
                || !Boolean.TRUE.equals(input.reportPublished())) {
            return Result.FALSE;
        }

        if (!input.subjectTenantId().equals(input.resourceTenantId())
                || !input.subjectDepartmentId()
                        .equals(input.resourceDepartmentId())) {
            return Result.FALSE;
        }

        boolean withinWindow =
                !input.now().isBefore(input.availableFrom())
                && input.now().isBefore(input.availableUntil());

        return withinWindow ? Result.TRUE : Result.FALSE;
    }

    private static boolean missing(String value) {
        return value == null || value.isBlank();
    }
}
```

The code uses Java 17 records. This is a small evaluator defined by the example, not an implementation of the semantic tables of XACML, Cedar, or Rego.

### 8.1. Semantic Choices in the Example

The evaluator checks all required fields first. Consequently, if membership is false while department ID is missing, the outcome is still INDETERMINATE due to the example's input validation step.

An engine with short-circuiting or different error propagation rules might produce a different result for that combination. Do not use this Java snippet to reason mechanically about other engines.

Invalid intervals, such as equal endpoints or start after end, are treated as data errors in the example. The system does not auto-fix them by swapping the two timestamps.

### 8.2. Callers Must Separate Diagnostics from Enforcement

For the example's PERMIT rule:

```text
If target is out of scope:
    this rule provides no permission.

If condition = TRUE:
    this rule provides one permit result for further combining.

If condition = FALSE:
    this rule provides no permit.

If condition = INDETERMINATE:
    do not use this rule as sufficient evidence to grant permission;
    handle the error per the system contract.
```

The final decision must still satisfy mandatory constraints and the application's combining method. Do not write `return condition != FALSE`, as that can turn INDETERMINATE into allow.

Externally, operations may be denied in both false and missing-data cases, but internal logs should distinguish the causes. Evaluated lack of permission differs from an attribute source being temporarily down.

## 9. Do Not Mechanically Transfer Semantics Across Engines

### 9.1. XACML

XACML has a model of target, condition, effect, and rule outcomes such as Permit, Deny, NotApplicable, and Indeterminate. Outcomes are combined using the appropriate policy or policy set combining algorithm.

Therefore, reading a single condition alone is insufficient to deduce the final decision. One must know the target, effect, and combining mechanism in use.

### 9.2. Cedar

Cedar uses `when` and `unless` for additional conditions. For a policy to be satisfied, all `when` clauses must be true and all `unless` clauses must be false. Source: [Cedar — Basic Policy Construction](https://docs.cedarpolicy.com/policies/syntax-policy.html).

Cedar has skip-on-error semantics: a policy hitting an evaluation error does not contribute to the decision, and the error is recorded in diagnostics. An erroring forbid does not become a satisfied forbid; another permit can still decide allow under Cedar's algorithm. Source: [Cedar — How Authorization Works](https://docs.cedarpolicy.com/auth/authorization.html).

Hence, do not assert "any condition error automatically makes the engine deny the whole request." If an attribute is a mandatory product constraint, validation and integration must enforce that constraint alongside defined diagnostic behavior.

### 9.3. Rego in OPA

Rego has an undefined value when a document or expression is not defined. Referencing an undefined value in comparisons behaves differently from regular Boolean comparisons; `default` can supply a fallback value for a decision document when corresponding rules are all undefined. Source: [OPA — Policy Language](https://www.openpolicyagent.org/docs/policy-language).

Do not treat undefined as false in every expression and conclude its negation is definitely true the way another language handles null. Read the exact operator semantics and decision output contract.

The sections above highlight differences to note. They do not imply one policy can be copied verbatim in syntax across all three engines.

## 10. Right Conditions Still Need Right Data and Enforcement Points

### 10.1. Stale Data Can Make an Accurate Condition Reflect Outdated Reality

Suppose Lan belongs to Finance at 09:00. At 10:00, Lan moves to Operations. A token or cache still holding Finance can keep `sameDepartment` true when downloading Finance reports.

The equality operator is not broken; the input data fails to reflect changes within validity requirements.

The system must define authoritative attribute sources, maximum accepted freshness, and handling when requirements are unmet. OWASP distinguishes fetching data at evaluation time, syncing replicas, and embedding data, along with their latency bounds. Source: [Authorization Policy and Data Distribution](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Policy_And_Data_Distribution_Cheat_Sheet.html).

Do not cache permits only by user and report while forgetting action, tenant, policy revision, or relevant time conditions. A permit used at 16:59 must not be reused past 17:00 if the policy requires access to end at that boundary.

### 10.2. Decisions Must Be Applied Before Side Effects

Conceptual flow:

```mermaid
flowchart TD
    A["Receive request to download exact report"] --> B["Identify principal and collect trusted attributes"]
    B --> C["Verify schema, source, and freshness"]
    C --> D["Determine applicable rules and evaluate conditions"]
    D --> E["Combine outcomes per policy"]
    E --> F{"Valid permitting evidence?"}
    F -->|No| G["Stop and log appropriate reason code"]
    F -->|Yes| H["Enforce data limits and additional conditions"]
    H --> I["Provide data or produce side effect"]
```

A Policy Decision Point evaluates permissions; the enforcement point in the application must use that decision to block or allow execution. Do not send the file to the client and check the condition afterward.

If the decision requires returning only masked data or writing mandatory audit evidence before release, the enforcement point must handle that requirement. Do not skip mandatory work while treating the word permit as sufficient.

### 10.3. Changes Between Check and Use

After a report is evaluated as published, another transaction may unpublish it. The window between evaluation and file release must be handled per consistency requirements.

Versions, re-checks at release time, or revocation mechanisms may be needed depending on architecture. A database transaction does not automatically make an attribute snapshot from an IdP or another policy service always fresh.

Similarly, an already-issued download link may remain valid under the storage system's rules. Changing attributes in the application does not automatically revoke every previously issued access artifact.

## 11. Bringing Conditions into Queries and Batches

### 11.1. Do Not Drop Mandatory Constraints When Translating to Queries

Suppose a policy permits downloading reports in the same tenant, same department, and within the publication window. When building a list of visible reports, filters must preserve the corresponding conditions.

```text
tenantRestriction
AND policyRestriction
AND applicationSearchCriteria
```

Do not use OR between the tenant restriction and a permitting policy branch. An "always true" policy filter also must not remove other tenant-isolation predicates the application must keep.

In particular, SQL has specific NULL semantics. Translating policy to SQL must preserve the meaning of missing values, data types, and membership; do not assume identical operator names always yield identical results.

OWASP guides preserving filter semantics, combining predicates appropriately, and never silently dropping untranslatable parts. Source: [Authorization Decisions and Output Handling](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Decisions_And_Output_Handling_Cheat_Sheet.html).

### 11.2. A Batch Does Not Share Every Resource Attribute

If a request downloads three reports from three departments, the `sameDepartment` condition must apply per corresponding resource. Do not take the first report's metadata as representative of the entire batch.

The API must specify behavior when part of a batch is unauthorized: reject the whole batch or return per-item results under a data-safe contract. Either choice does not replace proper per-item authorization checks.

Lists, counts, exports, and direct download paths must maintain consistent semantics for their operation types. Being allowed to see a report in a list does not automatically grant every action on that report.

## 12. Writing Testable and Maintainable Conditions

### 12.1. Name the Intent

Instead of one very long expression, clearly named predicates can be used:

```text
sameTenant
sameDepartment
activeSubjectAndMembership
publishedReport
withinAvailabilityWindow
```

Each predicate needs a data contract and error handling. Extracting names must not disconnect conditions from enforcement or turn a client-sent value into a verified result.

Use pure expressions for decision logic whenever possible. Loading attributes or producing side effects must have clear boundaries; do not let a function appearing only to check conditions silently mutate data or send notifications.

### 12.2. Policy Versions and Decision Explanations

An illustrative diagnostic record:

```text
event_type: POLICY_EVALUATION
policy_id: department-report-download
policy_revision: report-policy-v3
subject_reference: internal-subject-reference
resource_reference: report-204
action: report:download
condition_result: INDETERMINATE
reason_code: REQUIRED_DEPARTMENT_ATTRIBUTE_MISSING
decision: NOT_ALLOWED
correlation_id: request-reference
```

This is an illustrative application schema. Full tokens, cookies, or entire HR profiles do not need to be logged to explain which attribute was missing. Reason codes and appropriate data versions are usually easier to govern than dumping full contexts.

External messages should not reveal resource info the caller is not permitted to know. Separate internal operational support data from client-facing responses.

### 12.3. Scenario Matrix for the Example

The table below sets verification criteria for a future implementation, not a test report from an actual application:

| Scenario | Outcome to verify |
| --- | --- |
| Same tenant, department, active states, and valid window | Condition TRUE |
| Different tenant despite identical department name | Condition FALSE |
| Same tenant but different department | FALSE unless a designed exception applies |
| Inactive user or membership | FALSE when remaining required attributes are valid |
| Unpublished report | FALSE when required data is valid |
| Missing tenant ID on one or both sides | Not treated as same tenant; Java example returns INDETERMINATE |
| Boolean sent as string | Handled as schema error, never coerced to allow |
| Exact availableFrom timestamp | Satisfies time condition |
| Exact availableUntil timestamp | Does not satisfy time condition |
| Reversed or zero-length publication window | INDETERMINATE per illustrative evaluator |
| One predicate false while another lacks data | Check against exact semantics of actual evaluator |
| Audit OR branch with mismatched tenant | Does not bypass mandatory tenant boundary |
| Valid empty required-certificate set | Follows defined empty-set policy |
| Certificate source errors and returns fake empty | Does not turn error into satisfying certificates |
| DENY rule has false condition | Does not generate permission |
| Policy engine reports error in a rule | Handled per exact engine semantics and integration contract |
| Department attribute changed while cache is stale | Meets defined freshness requirements |
| Batch with reports from multiple departments | Do not apply one report's decision to every item |
| Filter cannot translate fully to database | Do not silently drop condition and return extra data |
| Report unpublished after evaluation | Behaves within designed consistency boundaries |

Tests must cover allowed, denied, missing-data, wrong-type, and time-boundary cases. Testing only one valid request does not demonstrate that the policy preserves critical boundaries.

## 13. Design Exercise

An application has the expression:

```text
(subject.department == report.department AND report.published)
OR subject.isAdmin
```

Attributes come from client-sent JSON. When department is absent, code defaults both sides to an empty string. The policy caches permits for 30 minutes without considering publication end time.

Identify:

1. Which conditions is the admin branch bypassing?
2. Are two empty department values proof of the same department?
3. Which attributes must be fetched from authoritative sources?
4. In what structure should tenant, account status, and publication window be placed?
5. How must missing data or evaluation errors be distinguished from condition false?
6. Until what point in time can cached results remain valid per policy requirements?
7. How can you verify that list filters and direct download paths preserve identical semantics?

A sound approach is to define the attribute contract and mandatory boundaries first, then rewrite the condition with clear parentheses, explicit data types, and the chosen evaluator's missing/error handling. Access is executed only when both the decision and its underlying facts meet system requirements.
