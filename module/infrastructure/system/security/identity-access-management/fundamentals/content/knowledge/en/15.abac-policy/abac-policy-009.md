# Policy Evaluation

## 1. What Question Does Policy Evaluation Answer?

Policy evaluation is the process of applying policies to a specific access request to produce an evidence-backed decision. In IAM, knowing who the caller is only solves the authentication step. The system must also determine whether that identity may perform this action, on this resource, under the current circumstances.

For instance, Lan has logged into the invoicing system successfully. That does not prove Lan can read every invoice in the database. Which tenant owns the invoice, whether Lan is still active or locked, which department manages the invoice, and whether the current session meets MFA requirements can all affect the decision.

Under the ABAC model, decision inputs include attributes of the subject, object, operation, and possibly environmental conditions. This is how NIST describes ABAC's foundation in [SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final). This lesson builds a design example based on that model.

An evaluation can be represented as follows:

```text
evaluate(policySnapshot, attributeSnapshot, request)
    -> decision + reason + obligations + evaluationMetadata
```

`policySnapshot` is the exact policy version actually used. `attributeSnapshot` is the attribute set with its sources and observation times. `request` identifies who wants to do what to which object. Decisions are thus bound to a specific context; they are not timeless resource access rights.

After this lesson, learners should be able to trace a decision flow, distinguish lack of permission from evaluation errors, explain outcomes when multiple rules participate, and identify where decisions must be enforced in an application.

## 2. Constructing the Access Request Before Evaluation

### 2.1. Four Input Groups

| Group | Example in invoicing system | Question to answer |
| --- | --- | --- |
| Subject | `userId`, `tenantId`, `departmentId`, account status | Who is requesting and what are their current attributes? |
| Resource | `invoiceId`, owning tenant, managing department, sensitivity | Which real object is being accessed? |
| Action | `invoice.read`, `invoice.approve`, `invoice.export` | Which operation does the caller actually want to perform? |
| Environment | server-side time, session assurance, device posture | Do current circumstances satisfy conditions? |

Attribute names in this lesson are example conventions, not a mandatory schema of an IAM product. Another system might represent MFA inside session info or subject attributes; what matters is consistent meaning and provisioning sources.

The illustrative request below is data assembled by the backend after authentication and resource lookup:

```json
{
  "requestId": "req-2048",
  "subject": {
    "id": "user-lan",
    "tenantId": "tenant-a",
    "departmentId": "sales",
    "active": true
  },
  "resource": {
    "type": "invoice",
    "id": "inv-704",
    "tenantId": "tenant-a",
    "departmentId": "sales"
  },
  "action": "invoice.read",
  "environment": {
    "mfaVerified": true,
    "evaluatedAt": "2026-11-26T03:00:00Z"
  }
}
```

This JSON describes internal evaluation context. It does not mean the browser is allowed to send `active: true`, `tenantId`, or `mfaVerified: true` for the backend to trust.

### 2.2. Accurate Values Must Come with Trusted Sources

In the example, the backend takes `subject.id` from a verified session or token; account status and department come from a governed identity source; the invoice's tenant and department come from server-side records. `mfaVerified` must reflect authentication evidence verified by the server per the operation's requirements.

The client can provide the invoice code to access. The client does not decide which tenant truly owns that invoice. An `X-Tenant-Id` header may select a tenant to evaluate, yet the header itself proves neither membership nor permission in that tenant.

Also distinguish a valid token from fresh attributes. An unexpired token can still hold an old department or permissions already revoked at the source system. Designs must define which attributes can come from tokens, which must be re-checked, and what permission-change latency is acceptable.

### 2.3. Missing, Wrong-Type, and Expired Attributes

The following three situations have different meanings:

```text
active = false            -> known that account is inactive
active missing            -> lacking required information
active = "unknown"        -> data violates Boolean schema
```

In this lesson's illustrative design, missing or invalid required attributes lead to an evaluation error represented by `Indeterminate`. Do not replace a missing `tenantId` with a default tenant, or treat two empty tenant strings as proof of the same tenant.

For optional attributes, explicitly define meaning when absent. For instance, an optional tag list may default to an empty set if the data contract allows. That rule does not automatically apply to account status, tenant, or MFA evidence.

## 3. Who Evaluates and Who Blocks Access?

To organize authorization, responsibilities can be split into four logical roles:

| Role | Responsibility in the example |
| --- | --- |
| PAP — Policy Administration Point | Manages content, versions, and publishing of policies |
| PIP — Policy Information Point | Provides attributes from identity, resource, or environment sources |
| PDP — Policy Decision Point | Evaluates requests against policies and returns outcomes |
| PEP — Policy Enforcement Point | Blocks or allows execution per decisions and enforcement conditions |

These roles can reside in the same process, library, or separate services. Deploying four microservices is not mandatory. Separating roles clarifies who edits policies, who provides data, who computes decisions, and who protects resources.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Backend / PEP
    participant I as Attribute source / PIP
    participant D as Evaluator / PDP
    participant R as Invoice store
    C->>E: Request to read inv-704
    E->>I: Fetch identity and required attributes
    I-->>E: Attributes with versions
    E->>R: Read minimal metadata of inv-704
    R-->>E: Tenant, department, version
    E->>D: Normalized request
    D-->>E: Decision, reasons, obligations
    alt Permitted and enforcement conditions satisfied
        E->>R: Read data within checked scope
        R-->>E: Data permitted to return
        E-->>C: Result
    else Not executed
        E-->>C: Appropriate deny or error response
    end
```

Reading metadata to build context must happen inside the trusted backend without leaking data before permission checks. If a button is merely hidden in the UI while the endpoint remains directly callable, the PEP has not protected the operation.

## 4. What Steps Does an Evaluation Go Through?

### Step 1 — Identify Subject, Action, and Resource

The backend normalizes the business operation, such as `invoice.read`. Do not assume every HTTP GET request shares the same permission. Reading an invoice, downloading an attachment, and exporting all invoices have different scopes and consequences.

The resource identifier must lead to the exact object used afterward. If permission is checked for `inv-704` yet the repository reads another invoice ID from an unchecked parameter, the initial decision does not protect the actual query.

### Step 2 — Obtain Policy and Attribute Snapshots

Suppose a request is evaluated using `invoice-policy@17`, identity state version `identity-42`, and invoice metadata version `resource-8`. These values serve as the trace explaining the decision.

Do not read rules from different policy versions mid-evaluation of a single request. A valid policy bundle can be loaded and snapshots swapped atomically. Distributed attribute sources may not support shared transactional snapshots; in that case, document actual consistency guarantees and change-handling mechanisms.

### Step 3 — Identify Rules Within Evaluation Scope

Each rule must know which resource types and actions it targets. An invoice-reading rule does not automatically apply to approving invoices or editing workload identities.

Separate two questions: is the rule relevant to the request, and if relevant, is the rule's condition satisfied? Not being relevant and lacking data to determine relevance must also be distinguished.

### Step 4 — Compute Each Rule's Outcome

For the illustrative rule model, target determines scope, condition checks requirements, and effect determines the outcome when the condition is true. In a permitting rule, a false condition only says that rule does not grant permission; another rule may still grant permission.

For example, a rule allowing employees to read same-department invoices does not permit employees from other departments. That does not prove the request is strictly forbidden, as another rule for auditing might exist.

### Step 5 — Combine Outcomes

Policies need a clearly defined combining algorithm. A list of rules does not fully describe a policy without knowing what happens when one rule permits, one denies, and one errors.

### Step 6 — Enforce and Record the Outcome

The PEP checks the final outcome, fulfills mandatory obligations if any, and only then lets the operation execute. Logs must distinguish the PDP's outcome from final enforcement. The PDP returning `Permit` while the PEP fails a mandatory obligation can still block the request.

## 5. Four Useful States When Reading Outcomes

This lesson uses outcome names matching [XACML 3.0](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html) terminology:

| Outcome | Meaning |
| --- | --- |
| `Permit` | Permitted per evaluation outcome |
| `Deny` | Explicit denial |
| `NotApplicable` | No applicable outcome from the rule or policy under evaluation |
| `Indeterminate` | Unable to determine decision due to evaluation error |

Another engine may return a Boolean, a decision document, or an undefined value. During integration, read that engine's contract rather than assuming every product uses these four states.

In the invoice example, three situations may all result in returning no data yet require different operational handling:

- Lan is in a different tenant from the invoice: the tenant-boundary rule produces `Deny`.
- The request asks for `invoice.approve` while the evaluated policy bundle handles only `invoice.read`: this bundle returns `NotApplicable`.
- The account attribute source fails to return required data: the outcome may be `Indeterminate` under the example's contract.

Do not lump all three into a log `user_has_no_permission`. The first reflects a business decision; the last may be an infrastructure incident. However, internal error classification does not mean disclosing sensitive policy details or attributes to callers.

The illustrative application adopts deny-biased enforcement: proceed only upon receiving a valid `Permit` and meeting execution conditions. That handling corresponds to the deny-biased PEP role described in [XACML, Section 7.2.2](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html). Choosing HTTP status codes for system errors versus permission denials is a separate API decision; not every case must return the exact same code.

## 6. Target, Condition, and Effect Are Not Synonymous

Suppose a rule in pseudocode reads:

```text
rule permit_same_department_read:
    target:
        resource.type == "invoice"
        action == "invoice.read"
    condition:
        subject.departmentId == resource.departmentId
        environment.mfaVerified == true
    effect:
        Permit
```

Under this rule's illustrative contract:

```text
Target does not match             -> NotApplicable
Target or condition errors        -> Indeterminate
Target matches, condition false   -> NotApplicable
Target matches, condition true    -> Permit
```

`mfaVerified = false` is known information making the condition false. Missing `mfaVerified` is insufficient data for this rule under the chosen contract. The two cases must not be equated in diagnostics.

This is an illustrative convention for reading evaluation flow; exact semantics of missing values, short-circuiting, and negation must follow the actual engine. Specifically, do not infer that one comparison returning an error makes every enclosing expression return an error, because engine algorithms may determine results from remaining branches.

If the business requires locked accounts to be blocked regardless of any other permitting rules, model that constraint as a deny guard or mandatory condition at the right layer. Placing `active == true` inside a single permit rule does not ensure other permit rules check account status.

## 7. Combining Multiple Rules: Error Handling Must Also Be Declared

Names like deny-overrides, permit-overrides, or first-applicable describe different combining directions. Do not implement based solely on names or assume file ordering. Some algorithms depend on order; some consider the potential impact of erroring rules. XACML has extended `Indeterminate` variants, making the full algorithm more complex than a Boolean OR. See [Appendix C of XACML 3.0](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html).

For clarity, all subsequent examples use a custom-defined algorithm named `strict-combine-v1`:

```text
1. At least one Deny              -> Deny
2. Otherwise, any Indeterminate   -> Indeterminate
3. Otherwise, any Permit          -> Permit
4. Otherwise                      -> NotApplicable
```

This is not an implementation of standard XACML deny-overrides. It is a conservative choice for the example: an unresolved evaluation error blocks a permit outcome unless an explicit deny already exists.

| Child outcomes | Result per `strict-combine-v1` | Execute access? |
| --- | --- | --- |
| `Permit`, `NotApplicable` | `Permit` | Yes, if execution conditions hold |
| `Permit`, `Deny` | `Deny` | No |
| `Permit`, `Indeterminate` | `Indeterminate` | No |
| `Deny`, `Indeterminate` | `Deny` | No |
| `NotApplicable`, `NotApplicable` | `NotApplicable` | No |
| No rules | `NotApplicable` | No |

This algorithm surfaces data-error risks, though with an availability trade-off. A newly erroring rule can block a request previously permitted by another rule. Therefore, targets must be properly scoped, attribute requirements clear, and every policy change regression-tested.

Do not optimize by returning `Permit` immediately upon encountering the first permitting rule, because `Deny` or `Indeterminate` may follow. Under this algorithm, `Deny` allows early termination for decision value; full trace collection or obligation requirements might still require extra work.

## 8. End-to-End Example: Reading Invoices in a Multi-Tenant System

### 8.1. Policy Contract

Bundle `invoice-read@17` targets resource `invoice` and action `invoice.read`. If target does not match, the bundle returns `NotApplicable`. If target cannot be determined because required data errors, the bundle returns `Indeterminate` per the illustrative contract.

Within the bundle's scope, the following shared attributes must be valid before evaluating rules: subject and resource identifiers, both tenants, both departments, account status, and `mfaVerified`. This example validates required schema before rules; validation failure returns `Indeterminate` for the entire bundle.

Declaring this avoids scenarios where two missing departments are compared as equal. A large system may load attributes lazily per rule actually needed, provided it preserves policy semantics and error handling.

The bundle's four rules are:

| Rule | Condition after target match and valid schema | Result if true |
| --- | --- | --- |
| D1 | `subject.active == false` | `Deny` |
| D2 | `subject.tenantId != resource.tenantId` | `Deny` |
| D3 | `environment.mfaVerified == false` | `Deny` |
| P1 | Both departments match | `Permit` |

Each rule returns `NotApplicable` if its own condition is false. Outcomes combine via `strict-combine-v1`. The example chooses mandatory MFA for every invoice read; this is a business choice of the example, not a universal requirement for all invoicing systems.

D2 is the tenant boundary. D1 checks account status. D3 enforces the session condition. P1 expresses the granted case. Thanks to combining, P1 cannot bypass any of the three deny guards.

### 8.2. Hand-Tracing a Valid Request

Given Lan's JSON at the start of the lesson:

```text
Target: invoice + invoice.read                  -> match
Schema and required attributes                  -> valid
D1: active == false                             -> NotApplicable
D2: tenant-a != tenant-a                        -> NotApplicable
D3: mfaVerified == false                        -> NotApplicable
P1: sales == sales                              -> Permit
strict-combine-v1                               -> Permit
```

The PEP must still bind the decision to `user-lan`, `inv-704`, and `invoice.read`. If the request switches invoice ID after evaluation, the new object must be evaluated; do not reuse the old outcome.

### 8.3. Changing One Attribute to Observe Outcome Changes

| Change from original request | Bundle outcome | Explanation |
| --- | --- | --- |
| Unchanged | `Permit` | No guard denies and P1 grants permission |
| Invoice tenant becomes `tenant-b` | `Deny` | D2 wins even though department names still match |
| `active` becomes `false` | `Deny` | D1 blocks inactive account |
| `mfaVerified` becomes `false` | `Deny` | D3 blocks session not meeting requirements |
| Invoice department becomes `finance` | `NotApplicable` | No deny guard triggers, yet P1 does not grant |
| Remove subject `departmentId` | `Indeterminate` | Fails required attribute check |
| Change `active` to string `"true"` | `Indeterminate` | Wrong data type per schema |
| Action becomes `invoice.approve` | `NotApplicable` | Outside target of invoice-read bundle |

In rows varying tenant or MFA, remaining attributes are assumed valid. If the request schema itself is invalid, the example returns `Indeterminate` at the initial step before entering the guards. This ordering is part of the evaluation contract and must be documented when reading logs and writing tests.

### 8.4. Adding a Rule for Auditing

Suppose the business adds P2: subjects with verified permission `invoice.read.cross-department` may read invoices across departments. To leave the tenant boundary intact, P2 must be combined within the same guard structure or an equivalent tested structure.

P2 can change the cross-department outcome from `NotApplicable` to `Permit`. P2 must not turn cross-tenant cases into `Permit`. Schemas and data sources must also be updated for the new permission; do not read a permission list directly sent by the client.

## 9. Java Illustration of the Combining Algorithm

The Java snippet below illustrates only `strict-combine-v1`; it does not implement a full PDP, authentication, attribute collection, or the XACML standard. The example uses `record` and can be placed in `PolicyCombinationExample.java` with Java 17+.

```java
import java.util.List;
import java.util.Objects;

public class PolicyCombinationExample {
    enum Decision {
        PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE
    }

    record RuleResult(String ruleId, Decision decision) {
        RuleResult {
            Objects.requireNonNull(ruleId, "ruleId");
            Objects.requireNonNull(decision, "decision");
        }
    }

    static Decision combineStrict(List<RuleResult> input) {
        List<RuleResult> results = List.copyOf(input);
        boolean sawPermit = false;
        boolean sawIndeterminate = false;

        for (RuleResult result : results) {
            switch (result.decision()) {
                case DENY -> {
                    return Decision.DENY;
                }
                case INDETERMINATE -> sawIndeterminate = true;
                case PERMIT -> sawPermit = true;
                case NOT_APPLICABLE -> {
                    // This rule provides no applicable decision.
                }
            }
        }

        if (sawIndeterminate) {
            return Decision.INDETERMINATE;
        }
        return sawPermit ? Decision.PERMIT : Decision.NOT_APPLICABLE;
    }

    public static void main(String[] args) {
        System.out.println(combineStrict(List.of(
                new RuleResult("P1", Decision.PERMIT),
                new RuleResult("D2", Decision.DENY))));

        System.out.println(combineStrict(List.of(
                new RuleResult("P1", Decision.PERMIT),
                new RuleResult("D3", Decision.INDETERMINATE))));

        System.out.println(combineStrict(List.of()));

        System.out.println(combineStrict(List.of(
                new RuleResult("P1", Decision.PERMIT),
                new RuleResult("D1", Decision.NOT_APPLICABLE))));
    }
}
```

Expected output in order:

```text
DENY
INDETERMINATE
NOT_APPLICABLE
PERMIT
```

`List.copyOf` creates a structurally immutable list and rejects null elements. The record here holds only strings and enums, making it convenient for illustrating a result snapshot. That does not automatically turn a context object containing mutable collections into a deep snapshot.

In real integration, invalid inputs or engine exceptions must be handled by the caller as non-permitting outcomes per the error contract. Do not wrap all exceptions and return `true`. Nor infer `PERMIT` from an empty result list.

The code does not collect reasons or obligations. If adding those fields, define how they are selected and combined; do not merge all metadata from every rule and treat all of it as belonging to the final decision.

## 10. Permit and Obligation Execution

In some designs, decisions come with mandatory obligations. For example, a data-read bundle may require masking a sensitive field or using a guaranteed audit channel before returning data. Advice is informational guidance and must be distinguished from mandatory obligations. Under deny-biased enforcement in [XACML 3.0, Section 7.2.2](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html), the PEP permits only when it understands and can execute the attached obligations.

The illustrative response below is a custom schema, not a standard XACML or specific product response:

```json
{
  "decision": "Permit",
  "decisionId": "dec-2048",
  "policyVersion": "invoice-read@17",
  "obligations": [
    {
      "type": "mask-field",
      "field": "bankAccount"
    }
  ]
}
```

If the PEP does not recognize `mask-field`, it must not return the raw bank account and treat the rest of the decision as valid. If guaranteed audit logging is required, specify concretely what completion means: durable write to an outbox, confirmed delivery to the log store, or another designed mechanism.

Do not return data first and discover afterward that the obligation cannot be fulfilled. For post-operation effects like audit logging, the design needs suitable execution guarantees; an untracked callback provides no guarantee.

MFA can be modeled as a condition on the current request or a flow requiring step-up authentication. In this lesson's example, MFA is a precondition. Once the user completes MFA, the backend builds a new request and re-evaluates; do not allow the operation first and wait for the user to authenticate later.

## 11. The Gap Between Check Time and Use Time

A right policy can still protect wrongly if data changes between check time and use time, commonly called TOCTOU — time of check to time of use.

```text
T0: Invoice inv-704 belongs to sales department, version 8.
T1: PDP permits Lan to read based on metadata version 8.
T2: Admin transfers invoice to finance, version 9.
T3: Backend reads and returns new data using the T1 decision.
```

The risk lies in the T3 operation no longer using the evaluated state. Depending on architecture, read and check inside an appropriate transaction, bind the operation to the checked version, use conditional queries, or re-evaluate when a version change is detected.

For example, a write path might require `WHERE id = :id AND version = :evaluatedVersion AND tenant_id = :tenantId`, then check affected row count. This is a consistency guardrail for that record; it does not automatically ensure identity status in another service has not changed either.

For read operations, snapshot control or checking the version of the object actually read before returning it can be used. Do not continue relying on the old outcome after a version check fails. For distributed permission changes, define supported consistency levels and permission revocation latency bounds.

## 12. Decision Caching Must Preserve Request Meaning

Caching can lower latency but can also prolong revoked permissions. A key containing only `(userId, resourceId)` ignores action, tenant, session assurance, and data version.

An illustrative key structure for this lesson is:

```text
subjectId + subjectAttributeVersion
+ tenantId + resourceId + resourceVersion
+ action + sessionAssuranceContext
+ policyVersion
```

Not every system has all versions needed to use that exact structure. When versions or invalidation signals are lacking, TTL is a storage-duration limit, not a guarantee of immediate revocation. You must prove every input able to alter the decision is reflected in the key or validity conditions.

Current time needs special handling. If a permission is valid only before 17:00, a `Permit` cached at 16:59 must not survive until 17:04 simply because the configured TTL is five minutes. An outcome's expiration must be capped by policy time boundaries.

Also account for revoked sessions, locked accounts, membership changes, resources changing tenants, and newly published policies. Caching denials too long can keep newly authorized users blocked; caching permits too long can sustain stale permissions.

For side-effect obligations such as auditing, the decision portion may be cached when the contract allows, yet every access must still execute the corresponding obligation. Do not cache an audit event and treat it as serving every subsequent request.

## 13. Performance and Availability

Total authorization time comprises attribute lookup, data transport, policy processing, and obligation execution. Optimizing a few comparisons inside the PDP helps little if every request must sequentially call multiple slow attribute sources.

Design approaches to consider include loading policies by snapshot, using targets to scope relevant rules, loading independent attributes in parallel when appropriate, trimming data passed to the PDP, and setting timeouts on external sources. Every optimization must preserve evaluation semantics.

For instance, if the request is determined not to be `invoice.read`, the invoice-read bundle does not need to call the MFA source just to return `NotApplicable`. Conversely, if the bundle truly requires account status and that source times out, do not switch status to `active = true` to avoid errors.

Fail-closed accepts that some outages block operations. To operate well, separate legitimate permission-denial rates from indeterminate rates, measure per-source latency separately, and specify where still-valid snapshots may be used under published policy.

If an emergency access mechanism exists, it needs dedicated conditions, identities, expiration, and auditing approved in the design. Do not turn PDP errors into temporary admin privileges or self-grant permissions from disallowed caches.

## 14. Recording Sufficient Traceability to Explain Decisions

A useful decision record in the example might contain:

```json
{
  "decisionId": "dec-2049",
  "requestId": "req-2049",
  "subjectId": "user-lan",
  "resourceId": "inv-704",
  "action": "invoice.read",
  "decision": "Deny",
  "policyVersion": "invoice-read@17",
  "combiningAlgorithm": "strict-combine-v1",
  "reasonCodes": ["TENANT_BOUNDARY"],
  "matchedRuleIds": ["D2"],
  "subjectAttributeVersion": "identity-42",
  "resourceVersion": "resource-8",
  "enforcementOutcome": "BLOCKED"
}
```

`matchedRuleIds` here are rules that produced recorded applicable outcomes in the example. If the engine terminates early, logs must indicate whether the trace is complete or covers only what was actually evaluated; do not claim every rule ran.

Do not log access tokens, passwords, OTP codes, or entire invoices. Authorization attributes can also be sensitive data. Restrict fields, control log read permissions, mask info appropriately, and apply retention periods matching practical needs.

Reproducing a past decision requires more than a timestamp. Policies may have changed and current attributes may differ from decision time. Versions, source traces, and snapshots stored under controlled mechanisms aid investigation; hashes support verification only if valid original data remains retrievable.

## 15. Designing Tests for Policy Evaluation

Authorization testing must cover permitted, denied, and evaluation-error cases. OWASP recommends checking permissions on every request, defaulting to deny, and testing authorization logic in the [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). The matrix below is a test proposal for this lesson's example.

| Category | Scenario to construct | What to assert |
| --- | --- | --- |
| Granting | Same tenant, same department, active, and valid MFA | Receives `Permit` per chosen policy |
| Tenant boundary | Same department, different tenant | No permission granted despite matching department name |
| Identity status | Inactive account | Guard D1 blocks |
| Session assurance | MFA false and MFA missing | False is denied; missing reports data error per contract |
| Scope | Change `invoice.read` to `invoice.approve` | Read bundle does not grant approval permission |
| Conflict | `Permit` with `Deny` or `Indeterminate` | Follows exact precedence of `strict-combine-v1` |
| Schema | Empty tenant, wrong-type Boolean, missing required field | Does not create permission from default values |
| Infrastructure | PDP or attribute source timeout | Operation not executed without a valid outcome |
| Enforcement | Obligation unsupported or fails | Does not return data violating decision conditions |
| Consistency | Resource changes version after check | Does not reuse outcome for different state |
| Cache | Lock account or publish new policy | Old permissions expire within system commitments |
| Integration | Call endpoint directly, bypassing UI | Verify backend still blocks |

Beyond example-based tests, invariants can be written for this policy bundle:

```text
With valid context, mismatched tenant is not permitted.
With valid context, inactive is not permitted.
Empty result list does not yield Permit.
Adding Deny to a result set does not create Permit.
Permuting results does not change strict-combine-v1 decision value.
Changing object or action requires evaluating the new context.
```

The permutation invariant here refers only to the decision value of the illustrative algorithm; do not apply it arbitrarily to ordered algorithms or obligation ordering. For real policies, use the test tools and semantics of the deployed engine. For instance, OPA provides policy testing support presented in the [Policy Testing documentation](https://www.openpolicyagent.org/docs/policy-testing).

## 16. Design Mistakes That Easily Lead to Wrong Authorization

| Mistake | Consequence | Fix in design |
| --- | --- | --- |
| Trusting client-asserted tenant or MFA attributes | Caller constructs permitting context | Fetch attributes from server-verified sources |
| Treating a false condition as an absolute denial | Misunderstands permissions with multiple rules | Separate rule non-granting from final combined outcome |
| Permitting immediately on first rule returning Permit | Skips deny guards or errors later in set | Implement chosen combining algorithm faithfully |
| Turning errors into favorable default values | Data source failure becomes privilege-bypass path | Validate schema and handle errors explicitly |
| Checking role while ignoring specific resource | User reads objects of another tenant | Bind subject, action, and object to every decision |
| Checking only on UI or gateway | Other call paths bypass controls | Place PEP on every path executing protected operations |
| Reusing Permit after changing resource or session | Decision no longer matches context | Re-evaluate or verify validity conditions |
| Logging all non-permit outcomes as lack of permission | Hard to spot PDP or PIP outages | Separate decision, error, and enforcement outcomes |

## 17. Self-Check Exercises

1. Lan is in the same tenant and department as the invoice, yet `active = false`. Under this lesson's policy bundle, can P1 return `Permit`? What is the final decision?
2. Why are deleting `departmentId` and setting `departmentId` to another department not the same case?
3. If the algorithm changed to return `Permit` immediately upon hitting P1, how could rule ordering break the tenant boundary?
4. Between which requests could a cache using only `userId` and `invoiceId` wrongly reuse results?
5. The PDP returns `Permit` with an obligation to mask the bank account, yet the PEP does not support masking. How must the PEP handle this before returning data?
6. If an account is locked after a token was issued, what data or events help the system reflect that change when evaluating the next request?

Reference hints: in question 1, P1 can still permit per its own department condition, yet D1 makes the combined outcome `Deny`. In question 2, missing required data causes `Indeterminate`, whereas a mismatched department with valid data makes P1 return `NotApplicable`. The remaining questions require examining the combining algorithm, all inputs affecting permissions, mandatory obligations, and attribute freshness.

The essential point when reading or building a policy is the link among trustworthy input data, individual rule semantics, combining rules, and enforcement points. Only when that entire chain is well defined can a permit outcome protect the exact operation the user is requesting.
