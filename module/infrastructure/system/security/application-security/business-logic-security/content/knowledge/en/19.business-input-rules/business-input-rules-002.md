# Required Business Fields — Mandatory Fields Under Business Rules

## 1. Having Data Does Not Mean Meeting Business Conditions

An API may receive well-formed JSON with all fields non-`null`, yet the request still lacks information necessary for processing. A recipient code might point to another tenant. An uploaded document might not yet be verified. A string `"N/A"` might pass a non-empty check without satisfying the business justification requirement.

**Required business fields** are the pieces of information or evidence that must be present and usable for a business action to be accepted under the corresponding state, record type, and policy.

In business logic protection, validating required fields helps prevent abuse paths such as:

- Submitting a record missing supporting documents via the API even when the UI disables the submit button.
- Omitting a risk-classification field to evade additional requirements.
- Sending `approved=true` in place of an authoritative approval decision.
- Selecting a syntactically valid ID that is not permitted to be used.
- Saving an incomplete draft and calling the execution step directly.
- Clearing a required field after passing an earlier check.

What must be protected is the acceptance condition of the business action, not merely the shape of the request or asterisks on a form.

## 2. Four Validation Layers to Distinguish

| Validation layer | Question | Example |
| --- | --- | --- |
| Syntax and data type | Can the input be parsed and is it the right type? | An ID has a supported format |
| Presence | Is the field provided per the contract? | `invoiceId` is present, not just an empty object |
| Value range | Is the value within the acceptable range? | Positive amount, supported currency code |
| Business validity | Are the value and evidence sufficient for this action? | Invoice is verified, right tenant, usable, and matches the record |

A `@NotNull` annotation can help with the presence layer, but it does not prove that the invoice belongs to the caller or that the recipient is still permitted to receive payment.

Similarly, a foreign key proves the referenced record exists in the schema. It does not prove the record is in the right scope, in the right state, or usable by the current principal.

### 2.1. Defining "Sufficient" per Action

There is no single set of required fields for all operations on the same object.

```text
required_fields = policy(action, state, request_type, trusted_business_facts)
```

Saving a draft, submitting for approval, approving, and accepting for execution each have different conditions. Using a single `isValid` flag across the entire lifecycle usually erases these distinctions.

## 3. Running Example: Payment Request from an Invoice

Suppose a system has the workflow:

```text
DRAFT → SUBMITTED → APPROVED → EXECUTING → PAID
```

A user prepares a payment request with details such as an invoice, cost center, purpose, and supporting justification documents. The server derives the recipient, amount, and currency from the verified version of the invoice, per the example's contract.

Illustrative policy:

1. A draft is permitted to omit certain information.
2. Submission requires a usable invoice, an authorized cost center, and a valid purpose.
3. Certain categories or amount thresholds require additional accepted justification evidence.
4. Additional conditions are determined from server-verified data, not from a client-declared risk flag.
5. Submitted content is version-locked so approval decisions bind to the exact data.
6. The execution-acceptance step must have approval and conditions still valid per policy.

This is a design example, not a universal legal document checklist for every payment operation.

### 3.1. Information Matrix by Step

| Information | Save draft | Submit for approval | Accept for execution |
| --- | --- | --- | --- |
| Tenant, creator principal, version | Set by server | Must be consistent | Must be consistent |
| Referenced invoice | May be unselected | Required and must be usable | Must match approved content |
| Cost center | May be unselected | Required and within authority | Must satisfy applicability conditions |
| Payment purpose | May still be missing | Required per content rules | Must not be silently changed after approval |
| Amount, currency, recipient | May only be provisionally displayed | Server locks from verified source | Matches approval evidence and command |
| Additional justification | Per drafting needs | Required when conditional rule applies | Required evidence remains usable |
| Approval | Not yet required | No final decision yet | Required per policy, never taken from body |

Allowing an incomplete draft does not mean allowing an unqualified record to advance to the next state.

## 4. "Missing" Takes Many Forms

| Input form | Where it may appear | Decision needed |
| --- | --- | --- |
| Missing key | JSON or patch | Leave unchanged or missing data for the action? |
| `null` | JSON or data source | Allowed to clear the value or not? |
| Empty string | Forms, CSV | Treated as not entered? |
| Whitespace-only string | User-entered data | Which normalization and character checks apply? |
| Empty array | Evidence list | Is at least one usable item required? |
| Empty object | A nested structure | Which subfields are missing? |
| `0`, `false` | Numeric and boolean types | Valid value or fails a specific requirement? |
| Sentinel code like `UNKNOWN` | Enum or legacy import | Allowed in the current state? |
| Existing ID with wrong scope | Business reference | Must reject due to lack of permission or usability |

Do not apply a blanket rule that every `0` or `false` is missing. A quantity of 0 may be invalid in a purchase line while a discount of 0 may be valid. A boolean choice of `false` may be a complete answer; a mandatory confirmation `accepted=true` has a different requirement.

### 4.1. Beware of Data Type Default Values

If a numeric field uses a primitive in a DTO and the deserializer sets a default value when the key is absent, the system cannot distinguish a user sending 0 from a user omitting the field.

For fields where this distinction matters, use a representation with explicit presence state or an appropriately validated nullable type. Do not pick a default value that effectively grants privileges, such as `riskLevel=LOW` or `approvalRequired=false` when data is missing.

### 4.2. A Non-Empty Value Is Not Necessarily Meaningful

Minimum lengths or blocklists of banned words only assist part of the check. They do not prove a justification paragraph is accurate or a document is actually relevant.

Turn verifiable requirements into explicit structures: reason category, related object, evidence reference number, and verification status. Content requiring domain judgment still needs an appropriate review step rather than assuming a long string guarantees quality.

## 5. A Required Field Does Not Mean a Client-Controlled Field

Some data must exist in the business record, yet should never be accepted from the client as an authoritative source.

| Data | Appropriate source in example | Input that must NOT substitute for it |
| --- | --- | --- |
| Tenant and creator | Authenticated and verified context | Arbitrary `tenantId`, `createdBy` |
| Record status | Server-side action and state machine | `state=APPROVED` in a patch |
| Payment amount and currency | Policy-accepted invoice version | Self-declared `totalAmount` to lower review threshold |
| Recipient | Invoice relationship and verified recipient profile | Arbitrary target account added by client |
| Approver and approval time | Genuine approval decision | `approvedBy`, `approvedAt`, `approved=true` |
| Qualifying evidence | Authoritative verification or acceptance data | A `documentVerified=true` flag |
| Version and content digest | Server-computed and stored per model | Unverified self-declared digest |

In another business domain, a proposed amount might be entered by the user. In that case, it is a proposal to validate and finalize under policy, not an authoritative value merely because it appeared in the request.

For item prices, discounts, or totals, you must define which business source governs the accepted value. Do not rely on the UI-displayed total as the sole basis for approval conditions.

## 6. Conditional Requirements Must Rely on Verified Data

For example, a high-value request requires additional justification evidence:

```text
if amount_from_verified_invoice >= threshold_for_currency
then usable HIGH_VALUE_JUSTIFICATION evidence is required
```

A dangerous implementation is:

```java
// Unsafe if the client is allowed to decide the condition.
if (request.isHighValue()) {
    require(request.justificationId());
}
```

An attacker can omit the flag or set it to `false`. The server must determine the condition from the verified amount and record type.

### 6.1. Data Used to Choose a Branch Is Also Required Data

If no invoice is selected or the amount has not been determined, the system cannot conclude that the record is not high-value. It must report that there is insufficient data to evaluate.

Do not use the inference pattern:

```text
no amount → no large amount observed → no justification needed
```

Similarly, recipient type, transaction region, or request type must come from a proper source. Leaving a classification field blank must not cause it to fall into the least restrictive branch.

### 6.2. Conditions Must Bind to the Actual Accepted Value

If a rule is evaluated on one amount while the final command executes a different amount, the required field failed to protect the real action.

Use the same candidate or content snapshot for evaluating conditions, validating data, and accepting the state transition. If data changes, increment the version and re-evaluate.

### 6.3. An Exemption Is a Grounded Conclusion

If a requirement does not apply, the server may record the reason by rule and policy version. Do not let the client send `notApplicable=true` to bypass all required evidence.

A permitted exemption requires its own action, authority, scope, and evidence. It is not a placeholder value like `"N/A"` that magically waives a rule.

## 7. Reference Fields: Having an ID Is Not Enough

For `invoiceId`, `costCenterId`, or `evidenceId`, more than format validation is required:

1. The referenced object exists within the allowed lookup scope.
2. It belongs to the right tenant and required business relationship.
3. The principal is permitted to use it for this record.
4. Its status still allows usage.
5. Its version or validity window meets policy.
6. Related data matches the content being submitted for approval.

For example, a cost center in the same tenant that the employee is not authorized to charge against still fails the requirement. A canceled or superseded invoice does not become usable just because its foreign key still exists.

### 7.1. Multi-Level Relationships Must Match

If evidence is attached via a request ID, checking that the user can edit the request and then loading evidence by a global ID is insufficient. The evidence must belong to the right tenant and be permitted for attachment to that specific record or business type.

A document belonging to another record does not satisfy the requirement merely because it has the same filename or the same uploader.

### 7.2. Having an Invoice Does Not Solve All Deduplication Rules

Requiring `invoiceId` does not prevent two records from paying the same invoice. If policy allows only one payment obligation per source, a uniqueness constraint or corresponding business reservation mechanism is needed.

If partial payments are permitted, protect the total amount already accepted for processing and already executed. That is an additional invariant, not an automatic consequence of checking a non-null field.

## 8. Required Evidence Must Be Usable Evidence

An uploaded file does not necessarily meet the requirement. It might be:

- Not yet finished processing or not yet accepted.
- Not belonging to the record being submitted.
- Not the evidence type required by the rule.
- Revoked or expired per policy.
- Merely a user-supplied name or description without required verification.

A suitable predicate could be:

```text
has_usable_evidence(type, request, t) =
    exists evidence with matching tenant and request relationship
    AND system-accepted type matches requirement
    AND status meets eligibility condition
    AND matches content version or scope needing proof
    AND still valid at the gate if policy requires
```

Naming a file `approval.pdf` does not create an approval decision. Uploading a signature image does not prove an authorized person approved the exact current content.

If evidence requires asynchronous verification, the record must remain in an appropriate waiting state. An ACK indicating the file was received or queued for verification does not mean the evidence is eligible to advance to the next step.

## 9. Saving Drafts, PATCH, and Post-Submission Changes

### 9.1. Saving a Draft Need Not Complete Every Field

Allowing incomplete saves may be necessary so users can prepare requests incrementally. What matters is that the `DRAFT` state is never treated as proof that the record is ready to submit or execute.

Separate the contracts:

```text
saveDraft: data may be incomplete, but provided values must still be safe
submit: candidate must satisfy all submission-step requirements
approve: evaluates exact locked content and approval conditions
execute: possesses sufficient authorization evidence and execution invariants
```

A draft must also never accept client-set privilege-granting fields such as another tenant, an approved state, or a fake approver.

### 9.2. Distinguish Omitting vs. Clearing a Value in a Patch

With PATCH, three states may be needed:

```text
Unchanged      : do not modify field
Clear          : request to remove current value
Set(value)     : request to set new value
```

Do not treat an omitted key and a key with `null` identically if the contract needs to distinguish them. Also do not assume a deserializer or an arbitrary `Optional` type preserves these three states automatically.

When allowing multiple fields to be edited together, validate the candidate after applying the full patch. Do not check that the old record was complete and then apply a patch that makes data missing.

### 9.3. After Submission or Approval

Fields affecting decisions must be locked or modified only via actions that invalidate related evidence and require re-evaluation.

Do not let a generic update endpoint remove the invoice, swap the recipient, or drop the justification after `SUBMITTED` has been recorded. If the business allows withdrawing back to draft, that is a separate transition with its own conditions and audit, not a way to stealthily alter approved data.

## 10. Java Example: Complete Validation on Submission

### 10.1. Assumptions

The example uses a single database and a Spring transaction. Data requiring stable reads or freshness checks is protected by appropriate locking or versioned snapshots:

- Local permissions and policies have corresponding decision guards.
- The draft is locked before constructing the candidate.
- Verified invoice versions and evidence are retrieved from authoritative sources.
- The usability status of references cannot change outside the chosen protocol.
- No external network calls occur inside this transaction.

Lock ordering across related paths must be consistent. If an external source does not participate in the transaction, an explicit evidence, version, and freshness-limit model is needed rather than claiming cross-system atomicity.

### 10.2. Illustrative Service

The repositories, validators, and types below require real implementations. Constructor injection is omitted; this example is not a standalone runnable application.

```java
@Service
public class PaymentRequestSubmissionService {
    private final SubmissionDecisionGuard decisionGuard;
    private final PaymentRequestRepository requests;
    private final VerifiedInvoiceRepository invoices;
    private final CostCenterRepository costCenters;
    private final BusinessEvidenceRepository evidence;
    private final SubmissionPolicyRepository policies;
    private final SubmissionAuthorization authorization;
    private final RequiredBusinessFields requiredFields;
    private final SubmissionCandidateFactory candidates;
    private final DatabaseTimeSource databaseTime;
    private final IdempotencyRepository idempotency;
    private final WorkflowAuditRepository audits;
    private final OutboxRepository outbox;
    private final CommandFingerprint fingerprints;

    @Transactional(rollbackFor = Exception.class)
    public SubmissionReceipt submit(
            VerifiedActor actor,
            SubmitPaymentRequestCommand command) {

        actor.requireAuthenticated();
        command.validateSyntaxAndLimits();

        decisionGuard.lockForSubmission(actor.tenantId());

        PaymentRequest draft = requests.lockForUpdate(
                actor.tenantId(), command.requestId())
            .orElseThrow(PaymentRequestNotFoundException::new);

        // Object-level authorization, not just endpoint-level permission.
        // State guard for a new submission is below.
        authorization.requireSubmissionAuthority(actor, draft);

        CommandScope scope = new CommandScope(
                actor.tenantId(), draft.id(),
                actor.canonicalSubjectId(),
                "SUBMIT_PAYMENT_REQUEST", command.idempotencyKey());
        String fingerprint = fingerprints.forSubmission(command);

        var previous = idempotency.find(scope);
        if (previous.isPresent()) {
            if (!previous.get().fingerprint().equals(fingerprint)) {
                throw new IdempotencyConflictException();
            }
            return previous.get().receipt();
        }

        draft.requireDraft(command.expectedVersion());

        // Check baseline conditions before using IDs to pick policy branches.
        SubmissionBaseline baseline =
                requiredFields.requireSubmissionBaseline(draft);

        VerifiedInvoiceSnapshot invoice = invoices.lockUsableSnapshot(
                actor.tenantId(), baseline.invoiceId())
            .orElseThrow(BusinessReferenceNotUsableException::new);

        CostCenterSnapshot costCenter = costCenters.lockForSubmission(
                actor.tenantId(), baseline.costCenterId())
            .orElseThrow(BusinessReferenceNotUsableException::new);

        EvidenceBundle proof = evidence.loadForSubmissionUnderGuard(
                actor.tenantId(), draft.id(), draft.evidenceReferences());

        authorization.requireCanUseReferences(
                actor, draft, invoice, costCenter, proof);

        Instant checkedAt = databaseTime.currentInstant();
        SubmissionRuleSet ruleSet = policies.resolveFor(
                actor.tenantId(), draft.requestType(),
                invoice, costCenter, checkedAt);

        SubmissionCandidate candidate = candidates.build(
                draft, invoice, costCenter, proof, checkedAt);

        ValidationResult validation = requiredFields.validateForSubmission(
                candidate, ruleSet);
        if (!validation.isValid()) {
            throw new SubmissionRequirementsNotMetException(
                    validation.safeViolations());
        }

        int changed = requests.markSubmitted(
                actor.tenantId(), draft.id(), draft.version(),
                candidate.snapshot(), ruleSet.revision(), checkedAt);
        if (changed != 1) {
            throw new ConcurrentPaymentRequestChangeException();
        }

        audits.appendPaymentRequestSubmitted(
                actor, draft, candidate, ruleSet, checkedAt);
        outbox.appendPaymentRequestSubmitted(
                UUID.randomUUID(), actor.tenantId(),
                draft.id(), draft.version() + 1);

        SubmissionReceipt receipt = new SubmissionReceipt(
                draft.id(), PaymentRequestState.SUBMITTED,
                draft.version() + 1, ruleSet.revision());
        idempotency.insert(scope, fingerprint, receipt);
        return receipt;
    }
}
```

The `final` fields must be initialized via constructor in real code. With standard proxy-based Spring transactions, calls must go through a managed bean and repositories must use the same transaction manager.

`requireSubmissionBaseline()` checks foundational fields such as a valid record type, invoice, cost center, and purpose before using them to construct the candidate. It does not auto-fill fake values to make the record look complete.

`validateForSubmission()` must check evidence by type and applicable conditions, not just count attachments. If the policy cannot be resolved or required sources are not yet usable, the record must not be considered ready to submit.

`markSubmitted()` must perform a conditional update checking `DRAFT` state, version, and corresponding guard conditions while incrementing the version. It saves the exact validated snapshot, including source data and the policy revision needed by subsequent steps.

### 10.3. Why Can the Submission Command Be Very Small?

In this model, the user edits data via draft-saving actions; the submission command only identifies the record, expected version, and submission intent. The server re-reads authoritative data instead of trusting a full copy from the browser.

Another API might allow updating and submitting in the same request. Even then, the final candidate must be built and validated under the same protocol—never validate one version and persist another.

## 11. Annotations, Domain Validation, and Data Constraints

### 11.1. Annotations Are Useful at the Appropriate Layer

In Java, constraints such as `@NotNull`, `@NotBlank`, `@NotEmpty`, `@Positive`, and nested structural checks can catch many errors early when properly configured and invoked.

They do not replace:

- Permission checks for using an invoice or cost center.
- Conditions based on a verified amount.
- Evidence status and record lifecycle checks.
- Consistency against concurrently changing data.

Action-based validation groups can be used, provided every business entry point invokes the right group. If only the web controller runs the submission group while consumers or imports skip it, the same action ends up with weaker protection.

### 11.2. Database Constraints Support Defense in Depth

Example minimum check for states beyond draft:

```sql
CHECK (
    state NOT IN ('SUBMITTED', 'APPROVED', 'EXECUTING', 'PAID')
    OR (
        invoice_id IS NOT NULL
        AND verified_invoice_snapshot_id IS NOT NULL
        AND cost_center_id IS NOT NULL
        AND purpose IS NOT NULL
        AND char_length(trim(purpose)) > 0
        AND amount_minor IS NOT NULL
        AND amount_minor > 0
        AND currency IS NOT NULL
    )
)
```

This illustrates part of a schema; `state` also needs a not-null constraint and an appropriate domain check. In SQL, a simple check like `amount_minor > 0` does not substitute for `IS NOT NULL` due to unknown-value (NULL) semantics.

Database `trim()` checks may differ from application whitespace or Unicode rules. Canonicalization policy must be aligned, and this illustrative check should not be treated as exhaustive validation for all seemingly blank strings.

Local checks also cannot evaluate rules requiring reads from other tables or external sources. Tenant-scoped composite foreign keys, amount constraints, and domain validations still need proper design.

### 11.3. Do Not Force Draft Schemas into Fake Complete Records

If every column is `NOT NULL` upon draft creation while the business allows gradual preparation, developers are tempted to insert empty strings, default IDs, or zero amounts just to pass the schema.

Model the incomplete state properly, or separate the draft structure from the submission snapshot. Do not use fake data to mask the difference between drafting and ready.

## 12. Normalize Data Without Silently Changing Meaning

Normalization helps detect whitespace-only strings, unintended spaces in identifiers, or inconsistent numeric representations. However, a single transformation should not be applied blindly to every field.

For example:

- A description may have whitespace normalized per policy.
- A reference code or external identifier may be character-sensitive or follow its own rules.
- Document contents need to keep the original alongside extracted results if the business requires reconciliation.
- Monetary amounts must be parsed and represented per currency rules, not by truncating strings to get a plausible-looking number.

Do not silently replace an unrecognized field with an allowed value. An unsupported enum must return an error or follow a defined compatibility handler rather than defaulting to the least restrictive category.

If generating content digests or idempotency fingerprints, use a stable, suitably versioned canonicalization. Two representations considered the same intent must be handled consistently; two contents with different meanings must never be collapsed by overly aggressive normalization.

## 13. Error Responses Should Help Fix Data Without Opening Bypass Paths

An illustrative response:

```json
{
  "code": "SUBMISSION_REQUIREMENTS_NOT_MET",
  "requestId": "request-123",
  "violations": [
    {
      "field": "purpose",
      "code": "REQUIRED_FOR_SUBMISSION"
    },
    {
      "field": "evidence.HIGH_VALUE_JUSTIFICATION",
      "code": "USABLE_EVIDENCE_REQUIRED"
    }
  ]
}
```

The client can use field paths and reason codes to guide the user in fixing inputs. The backend remains the authority deciding requirements; the client cannot send back an "all fixed" checklist as proof.

### 13.1. Do Not Leak Out-of-Scope Objects via Detailed Errors

For an ID belonging to another tenant or without usage permission, a code like `REFERENCE_NOT_USABLE` may be more appropriate than revealing that the invoice exists, whom it belongs to, and what state it is in. Response policy must align with the caller's read permissions.

### 13.2. Distinguish Data Errors from Version Conflicts

A missing purpose is different from a draft modified by someone else. The client needs to know when to supply data, when to reload the current version, and when to wait for evidence verification.

Do not infinitely auto-retry a business error caused by missing fields. Network retries reuse the same command identifier; editing content or changing the expected version must follow the defined idempotency contract.

## 14. Policy Changes, Old Clients, and Historical Data

### 14.1. Old Drafts May Need Additions Upon Submission

A draft created before policy added a new evidence requirement is not automatically exempt when submitted later. The server must determine which revision applies to the action and return the missing requirements accordingly.

The UI can fetch metadata to display the right fields per version, but the API must still enforce them independently. Old clients or scripts lacking the new field must not pass by default simply because their form did not know the requirement.

### 14.2. Do Not Silently Rewrite Historical Evidence

A record validly accepted under an older policy must retain the revision and snapshot it used. If a new policy requires re-verification before the next step, that is an explicitly defined process—not editing timestamps or injecting fake evidence into old records.

Do not use a `legacy=true` branch as a blanket bypass for all checks. Compatibility mechanisms must have explicit scope and conditions.

### 14.3. All Entry Points Must Enforce the Same Business Semantics

Web, mobile, CSV imports, batch jobs, support APIs, and queues may have different request structures, but the submission action must satisfy the same mandatory policy conditions.

An "internal-only" import must never directly insert submitted or approved states with placeholder fields to bypass the business service.

## 15. Concurrency, Retries, and Auditing

### 15.1. Validation and Transition Acceptance Must Protect the Same Candidate

Races to consider:

```text
T1 verifies the draft has complete data.
T2 removes the invoice or changes the purpose.
T1 sets state=SUBMITTED based on the stale read.
```

Or:

```text
T1 evaluates rules on an invoice version with a small amount.
T2 replaces the source version with a large amount.
T1 accepts the record without additional evidence.
```

Locks, versions, and source snapshots must ensure the accepted data is the exact data evaluated, or force concurrent modifications to fail so they can be re-evaluated.

### 15.2. Idempotency Does Not Replace Prerequisite Checks

A new key does not allow submitting an incomplete record. Reusing the key of an already-committed submission can return the old receipt after appropriate read or access checks, without submitting again.

If the submission fails and the transaction rolls back, no success receipt is recorded. If the request committed but the response was lost, retries must recognize the existing outcome per contract.

### 15.3. Audits Must Record Why the Record Was Deemed Sufficient

Audits can record the action, actor, tenant, request ID, before/after versions, policy revision, source snapshots, and accepted evidence references.

Do not log just `validationPassed=true` without being able to determine which data and rules were used. At the same time, there is no need to copy entire sensitive documents into logs; immutable references and proper access controls are generally easier to manage.

A rejected attempt must be distinguished from a successfully submitted record. If the transaction rolls back, audit entries in the same transaction may also be lost; failed attempt logging paths need separate design if tracking is required.

## 16. Testing Logic Attack Scenarios

### 16.1. Presence, Value Ranges, and State

| Scenario | Result to prove |
| --- | --- |
| Save draft missing a field allowed to be deferred | Draft is saved but not treated as ready to submit |
| Submit missing each required field | State does not transition and no success event is emitted |
| Send `null`, empty string, or whitespace-only | Handled per each field's definition |
| Sub-object present but subfields missing | Does not pass just because the object is non-null |
| Non-empty evidence array with no usable items | Still rejected when rule requires evidence |
| Valid `0` or `false` value for a specific field | Not falsely flagged missing by an overly broad check |
| Invalid `0` for a positive payable amount | Blocked by value range rules |
| Body injects `approved=true`, `createdBy`, or target state | Does not override authority or state machine |

### 16.2. References and Conditional Requirements

1. Syntactically valid invoice belonging to another tenant.
2. Existing cost center that the actor is not authorized to charge against.
3. Canceled, superseded, or unaccepted invoice.
4. Evidence belonging to another record or only freshly uploaded.
5. Omitting the field used to select the branch with extra requirements.
6. Setting a low-risk flag while the source amount falls into the justification branch.
7. Changing record type to seek a less demanding branch without meeting type-change conditions.
8. Submitting a file named like approval evidence without a genuine decision.
9. Altering client-declared currency or exchange rate to evade threshold conditions.

What must be verified is that policy relies on authoritative data and genuinely usable evidence, rather than merely a list of fields present in JSON.

### 16.3. PATCH, Versions, and Concurrency

Use independent transactions with barriers or latches to control scheduling; do not use `sleep` as proof of concurrency testing.

```text
A. One request submits for approval while another clears a required draft field.
   Result: cannot commit an unqualified SUBMITTED state.

B. One request submits for approval while the source invoice changes version or amount.
   Result: candidate and rules match the same protected source,
   or the operation is rejected for re-evaluation.

C. A patch omits a field vs. a patch explicitly clears a field.
   Result: the two intents are distinguished per the PATCH contract.

D. Rules change while a preview is open.
   Result: commit uses the authoritative revision per policy,
   never treating preview as an exemption from checks.
```

Also test generic update endpoints after submission to prove foundational data cannot be cleared or content altered while retaining old approvals.

### 16.4. Transaction Failures, Retries, and Alternative Entry Points

| Scenario | Result to prove |
| --- | --- |
| Mandatory audit or outbox write fails | State, snapshot, and receipt do not partially commit |
| Response lost after commit | Retry with same key does not create another submission |
| Same key but changed intent or expected version per contract | Conflict, does not reinterpret the old request |
| Old client unaware of a new field | Not automatically exempted from current applicable policy |
| CSV or batch missing fields | Does not directly insert submitted records with placeholders |
| Queue invokes equivalent action | Same domain validation and object-level permissions |
| Policy unresolvable or verification source fails | Does not default to treating the record as complete |
| Data missing for only one item in a batch | Atomic or per-item behavior per contract, never falsely reporting full success |

### 16.5. Single-Factor Mutation Testing

Starting from a valid candidate, remove, empty, or invalidate one required piece of data at a time. The result must block the corresponding submission step without producing success side effects.

Then test optional fields or valid `0`/`false` values to catch over-rejection. The goal is policy accuracy, not maximizing validation errors.

Inspect state, version, source snapshots, evidence, audit, and outbox. Mocking repositories does not prove real database locks, constraints, and commit boundaries.

## 17. Design Mistakes to Avoid

| Practice | Why it creates a logic flaw | Alternative approach |
| --- | --- | --- |
| Putting `required` only in the UI | Callers can send HTTP requests directly | Validate in the service accepting the action |
| Treating non-null as sufficient for every field | Fails to check meaning, scope, or status | Business validator over an authoritative candidate |
| Missing branch-selection data falls into lightest branch | Conditional requirements can be evaded | Report insufficient information to evaluate |
| Client self-declares approved or verified | Turns input data into authorization evidence | Server-verified decision and verification sources |
| Accepting an ID because it is a valid UUID | Can reference wrong tenant or wrong relationship | Lookup and authorize per object |
| Counting files instead of checking evidence | Files may be unrelated or unqualified | Evidence type, relationship, status, and version |
| Filling placeholders to pass schema | Record looks complete without real data | State-based draft model or snapshot separation |
| Validating old version then saving new version | Accepted candidate never passed rules | Validate exact final data under concurrency protocol |
| Allowing generic update to clear fields after approval | Retains old evidence over new content | Separate amendment or withdrawal action with conditions |
| Assuming idempotency eliminates business constraints | New keys can still create duplicate obligations | Uniqueness constraints by source or intent when policy requires |
| Allowing internal imports to skip validation | Creates a shortcut into protected states | Same invariants across all entry points |
| Letting new policy auto-fill historical data | Rewrites evidence instead of re-verifying | Transparent revisions and migration workflows |

## 18. Design Exercise

Design the submission feature for a payment request from a verified invoice. Drafts may omit data; submission requires an invoice, cost center, purpose, and additional evidence when policy by record type or amount applies.

Describe:

1. Which fields are proposed by the user, and which data must be determined by the server?
2. How do sufficiency conditions differ between saving a draft, submitting, approving, and executing?
3. If classification data or source amount is missing, may policy choose the least demanding branch?
4. What checks must an evidence ID pass to satisfy the requirement?
5. How does PATCH distinguish leaving unchanged vs. clearing a value?
6. How are the candidate, source invoice, and rule revision kept consistent under concurrent changes?
7. After submission or approval, which fields are locked and which modifications force re-evaluation?
8. What tests prove that web, import, batch, and queue paths cannot submit an unqualified record?

A sound design clearly defines which information is truly mandatory for each action, which source proves that information, and what prevents the system from accepting a business step on missing, out-of-scope, or expired data.
