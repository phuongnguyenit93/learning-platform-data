# Batch result disclosure: controlling data disclosed from batch results

## 1. Lesson objectives

In the **Batch Operations** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), **batch result disclosure** is deciding what information about a processing batch may be returned to each caller.

A batch can contain many objects belonging to different scopes or states. Results consist not only of succeeded records, but also error codes, existence information, total amounts, counts, ordering, cursors, download links, and retry data.

If an application protects only the submit endpoint yet returns all internal results, the system can leak out-of-scope data even without performing any unauthorized mutations.

After this lesson, you will be able to:

- Distinguish permissions to submit a batch, execute each item, view progress, and read detailed results.
- Design per-item results without revealing the existence or state of out-of-scope objects.
- Keep summaries, pagination, metadata, and exports within the same permitted data boundary.
- Truthfully report commit, rollback, pending, and indeterminate outcomes.
- Handle permission changes after a batch has run without restoring old permissions through receipts/caches.
- Test batch results as an independent data-read surface.

## 2. Batch results are a separately authorized resource

Consider an API taking a list of `refundId`s to approve. The caller is permitted to act on some refunds, yet includes other IDs as well.

The server may have blocked invalid items. However, the following response can still leak data:

~~~json
{
  "results": [
    {
      "inputId": "refund-1",
      "status": "APPROVED",
      "amountMinor": 400000
    },
    {
      "inputId": "refund-2",
      "status": "FORBIDDEN",
      "ownerEmail": "owner@example.test",
      "tenantName": "Other Organization",
      "currentState": "PAID",
      "amountMinor": 9000000
    },
    {
      "inputId": "refund-3",
      "status": "NOT_FOUND"
    }
  ]
}
~~~

An unauthorized caller can learn that `refund-2` exists, which organization owns it, who is responsible, that it was already paid, and its amount. Even the difference between `FORBIDDEN` and `NOT_FOUND` alone can enable object enumeration if policy forbids revealing existence.

### 2.1. Not only data fields leak information

Other disclosure surfaces:

| Surface | Information that can be inferred |
|---|---|
| Per-item error codes | Existence, state, or prior stages completed |
| Summary | Paid item count, amounts, risk classifications |
| Ordering | Sorted by amount, tenant, or internal state |
| Row counts/pagination | Number of objects actually matching in out-of-scope data |
| Cursor/links | ID or query context of redacted objects |
| Headers/cache metadata | Whether redacted data has changed |
| Export files | Full raw results even when the UI filtered them |
| Retry hints | Whether an item ran, did not run, or could create further effects |
| Notifications | Names/values/objects belonging to the out-of-scope portion of the batch |

You cannot conclude a response is safe merely because an amount field was removed from JSON.

### 2.2. Batch owner is not automatically owner of every item

A batch creator usually needs to know how their job is progressing. That does not mean they are allowed to read every object whose ID they included.

A service may be delegated broad execution authority while the submitter may view only a narrow projection. Conversely, someone with read access to data may not be allowed to submit batch approvals or executions.

Each relationship must be defined separately.

## 3. Separate permission types

A model might define:

| Permission | Illustrative meaning |
|---|---|
| BATCH_SUBMIT | Create a batch of a permitted action type |
| BATCH_STATUS_READ | View job metadata/progress within scope |
| BATCH_ITEM_EXECUTE | Perform the action on an eligible item |
| BATCH_ITEM_RESULT_READ | View detailed item results per object/field scope |
| BATCH_RESULT_EXPORT | Export result datasets within granted scope |
| BATCH_OPERATE | Operational actions like pause or recovery under separate authority |

Permission names vary by product. The key point is not collapsing them into a single `isBatchOwner` flag.

### 3.1. Redacting results does not fix execution flaws

A proper pipeline protects both sides:

~~~text
Before effects:
  check tenant, action, object scope, state, and per-item invariants;
  check batch-wide aggregate constraints if any.

When returning results:
  check batch read permission;
  select item/field data permitted for disclosure;
  build summary, links, and exports under the same policy.
~~~

Never execute every item under a broad service account and simply hide results the caller is not allowed to see.

### 3.2. Permissions at runtime vs. permissions at read time

A batch may run while a reviewer still holds permissions. Later, the reviewer is revoked or moved out of scope before downloading results.

Distinguish:

- Internal evidence of permissions and data at execution time.
- Current permissions to read results.
- Retention/historical access rules explicitly granted by the product.

In this lesson's illustrative policy, public results are constructed according to current viewing permissions. Internal audits preserve execution history and are never rewritten.

If a product intentionally grants independent historical receipt read access, model that permission source explicitly; never assume a batch creator retains access to all data forever.

## 4. Classify data before returning results

An internal structure may include:

~~~text
Batch:
  tenant, initiator, action, manifest, lifecycle, policy/evidence

Item:
  clientItemKey, input reference, canonical resource
  operationId, commit evidence, execution outcome
  domain state, amount, recipient, error details

Delivery:
  progress, summary, cursor, export artifact, retry links
~~~

Each component has its own sensitivity level and read permissions.

### 4.1. Client item key differs from canonical resource ID

`clientItemKey` helps callers correlate results with items they submitted. It proves neither that the item exists nor that the caller has permissions.

Input keys may be echoed back even when the canonical resource is not disclosed. However, constrain type/size, treat it as untrusted data, and never use it to select permissions.

Never echo a client-sent field as if it were an authoritative owner or tenant.

### 4.2. Echoing input data must not be mistaken for a lookup result

If the API returns `inputId` verbatim as the caller sent it, distinguish it from `canonicalResourceId` or `resolvedOwner`.

Canonicalizing aliases, returning canonical IDs, or adding object names can disclose facts the caller did not know. A placeholder keyed by `clientItemKey` is usually easier to control when hiding lookup outcomes.

### 4.3. Internal data is not automatically a response DTO

Never serialize an entire `BatchItemEntity` or exception down to the client and merely delete a few fields.

Build a public result model governed by policy. Fields needed by audits/workers do not automatically become fields permitted for download.

## 5. Design the result model around disclosure permissions

### 5.1. Separate disclosure state from execution outcome

Two distinct questions:

~~~text
What is the caller allowed to see about this item?
How far has this item actually been processed?
~~~

A model may include:

| Dimension | Illustrative value | Meaning |
|---|---|---|
| Disclosure | DETAILED | Permitted detailed projection may be returned |
| Disclosure | RECEIPT_ONLY | Only the receipt portion separately granted by policy may be known |
| Disclosure | UNAVAILABLE | Details not disclosed to this caller |
| Execution | SUCCEEDED | Effect confirmed succeeded per action contract |
| Execution | NOT_APPLIED | Not applied / rolled back with appropriate basis |
| Execution | FAILED | Operation ended without reaching goal per specific definition |
| Execution | PENDING | No final outcome yet |
| Execution | UNKNOWN | Outcome indeterminate; lookup/reconciliation required |

Never assign `outcome=FAILED` to every hidden item. An item that succeeded while the caller still had permission may still show `UNAVAILABLE` when read later.

`UNKNOWN` is execution outcome information for someone permitted to know; it does not mean missing read permission.

### 5.2. Example response based on submitted manifest

Suppose the caller can view the batch and knows the three `clientItemKey`s they submitted. Only the first item is permitted detailed return; existence/state of the remaining two must not be disclosed.

~~~json
{
  "batchId": "batch-31",
  "jobState": "COMPLETED",
  "submittedItemCount": 3,
  "summaryBasis": "DISCLOSED_ITEMS_ONLY",
  "visibleSummary": {
    "detailedItemCount": 1,
    "succeeded": 1,
    "notApplied": 0,
    "failed": 0,
    "pending": 0,
    "unknown": 0
  },
  "items": [
    {
      "clientItemKey": "row-1",
      "view": "DETAILED",
      "outcome": "SUCCEEDED",
      "resource": {
        "type": "REFUND",
        "id": "refund-1"
      },
      "result": {
        "state": "APPROVED"
      }
    },
    {
      "clientItemKey": "row-2",
      "view": "UNAVAILABLE",
      "message": "Detailed results are not available to display."
    },
    {
      "clientItemKey": "row-3",
      "view": "UNAVAILABLE",
      "message": "Detailed results are not available to display."
    }
  ]
}
~~~

In the example:

- `submittedItemCount` comes from the manifest the caller submitted, not from the count of resources found in the DB.
- `jobState=COMPLETED` only says the job finished processing per contract, not that all items succeeded.
- `visibleSummary` aggregates only disclosed outcomes within the defined scope.
- `UNAVAILABLE` neither confirms the resource exists, states it ran, nor instructs creating a new intent.

This is an illustrative schema, not a mandatory format.

### 5.3. Placeholders must not carry internal errors

If policy requires hiding even existence, cases like non-existent, out-of-scope, or ineligible for disclosure must remain indistinguishable across:

~~~text
public error code
message
canonical resource ID
owner/tenant
state, amount, or operation link
granularity of nested errors
~~~

Never strip `ownerEmail` yet still return `code=ALREADY_PAID` for an unauthorized object.

`RECEIPT_ONLY` is used only when policy genuinely grants visibility into that receipt portion. It is not a workaround to disclose the outcome of a resource whose existence the caller may not know.

### 5.4. Other policies are possible, but semantics must be clear

Options can include:

- Returning one row per input with safe placeholders.
- Returning only disclosed rows, with pagination/summary scoped to that set.
- Rejecting the entire request with a generic error under an all-or-nothing contract.

Do not mix options ad hoc per internal reason without control. If an item is omitted from the response, the client must not infer the item did not run or needs a retry.

An input syntax error can be indicated by the position the caller sent. That differs from disclosing facts looked up from an unauthorized resource.

## 6. Results must be truthful about transactions

### 6.1. Do not disclose provisional success before commit

In an all-or-nothing batch:

~~~text
Item A passes checks and is modified inside the transaction.
Item B causes the transaction to roll back.
~~~

Final results must never retain `A=SUCCEEDED` from a list built prior to commit.

Disclosed items may receive `NOT_APPLIED`/`BATCH_ROLLED_BACK` per contract. There is no need to reveal that an unauthorized resource triggered the rollback if doing so exceeds policy.

### 6.2. Partial batches need per-item outcomes

Under a partial contract, some items may have committed while others were rejected or are pending.

Never say the whole batch "did nothing" just because the response contains errors. Also never say "every item succeeded" just because the job finished looping.

Each item's outcome must tie to evidence of the right operation/transaction, not be inferred from processing order or a shared boolean.

### 6.3. External effects may remain unknown

A worker calling a provider and timing out has no basis to record `NOT_APPLIED`. Someone allowed to view details may see `PENDING`/`UNKNOWN`/`RECONCILING` per contract.

That does not permit returning full provider, account, or recipient details. Both truthfulness and disclosure boundaries must hold.

## 7. Summaries are separately authorized data queries

### 7.1. Aggregate from the right set and right fields

One approach for the sample policy:

~~~text
Internal results
    → evaluate disclosure per item/field
    → public item views
    → summary over permitted views
~~~

Never compute `totalAmount` over all items and only afterward remove `amount` from each row.

If some amounts are not disclosed, even summarizing visible rows needs a separate policy for the amount field. Permission to view state does not automatically grant permission to view amount.

### 7.2. Avoid subtraction attacks that leak redacted parts

For example, the caller sees:

~~~text
Global batch total = 100 million.
Total of visible rows = 20 million.
~~~

They can deduce 80 million belongs to the hidden portion.

Similarly, global counts by `PAID`, `REJECTED`, risk level, or tenant can reveal states even when individual rows are redacted.

If independent aggregate reporting is permitted, grant and control it explicitly. Never assume aggregate data is automatically safe; narrow filters or repeated queries can infer individual objects.

### 7.3. Counting inputs is not counting existing resources

A caller who sent 100 items may know `submittedItemCount=100` under job policy.

That does not automatically permit returning `matchedResourceCount=87`, `forbiddenCount=10`, and `notFoundCount=3` if those numbers disclose out-of-scope facts.

Name and document the basis accurately: submitted manifest, disclosed rows, current page, or a separately granted reporting set.

Never let the UI use `visibleSummary.failed=0` to display "entire batch succeeded" when `UNAVAILABLE` items exist.

## 8. Ordering, pagination, and metadata must follow disclosure too

### 8.1. Keep correlation without using secret attributes

If the response still includes a placeholder per input, manifest order or `clientItemKey` order can be preserved.

Never sort all items by amount/owner/risk before redacting fields. Row positions can leak information about the sort key.

If sorting/filtering by business data is allowed, permit it only over attributes the caller is authorized to use per policy.

### 8.2. Cursors must be bound to a valid view

Cursors must be validated per contract, optionally binding:

~~~text
batch and tenant
caller or granted view scope
query/filter/sort
result snapshot/version
permission/projection version if needed
purpose and expiration
~~~

A cursor received by a broadly privileged operator must never unlock that page of data for someone else.

When permissions/views change, require restarting or issuing a new cursor. Never fall back to querying all items when a cursor becomes unusable.

### 8.3. Pagination counts must use the right basis

For views returning only permitted rows, `total`/`count` must reflect the disclosed set or a separately granted contract, not every match in the raw result store.

For manifest-based views with placeholders, page counts can rely on the manifest the caller already knows. They must never accidentally vary based on whether secret resources exist.

Never fetch a broad page, filter arbitrarily, and still return the broad set's total as if it were the view's total.

### 8.4. Headers and cache metadata must not derive from raw policy-restricted data

If the public view must not disclose changes in redacted parts, do not build `ETag` or last-modified timestamps from the entire internal result and assume it is harmless.

Cache/public metadata must correspond to the permitted representation or a lifecycle field explicitly granted by policy.

This is not a promise that all response timings are identical. Identify and control observable signals within the system's contract.

## 9. Build the public projection on the server

### 9.1. Separate internal results from public views

A read pipeline might be:

~~~text
Authenticate caller and tenant.
Check permission to read the batch envelope/manifest.
Verify query and cursor.
Load manifest/result page in the right batch and tenant.
Retrieve current permission facts per system commitment.
Select view and fields for each item.
Build summary/links/metadata from permitted data.
Return public DTO.
~~~

Never allow the client to pass `allowedFields`, `isAdmin`, or `canViewAll` and use them as authorization decisions.

A caller-requested query may narrow the view, never widen the granted scope.

### 9.2. Java illustration

The code below is an outline with hypothetical services, not a standalone program. The sample policy paginates over the manifest the caller may see and returns placeholders for undisclosed items.

~~~java
PublicBatchView readResults(
        Actor actor, BatchResultQuery query) {

    var batch = batches.findInTenant(
            actor.tenantId(), query.batchId())
            .orElseThrow(NotFound::new);

    batchAccess.requireCanReadResultEnvelope(actor, batch);

    var disclosureContext = disclosureFacts.requireForRead(
            actor, batch);
    var page = manifests.readAuthorizedPage(
            batch, query, disclosureContext);

    var internalResults = results.findForManifestKeys(
            batch.tenantId(), batch.id(), page.itemKeys());

    var publicItems = new ArrayList<PublicItemView>();

    for (var entry : page.entries()) {
        var internal = internalResults.forEntry(entry);
        var viewSpec = disclosure.chooseView(
                actor, batch, entry,
                internal, disclosureContext);

        var itemView = switch (viewSpec.kind()) {
            case DETAILED -> projector.allowedDetails(
                    entry, internal, viewSpec);
            case RECEIPT_ONLY -> projector.allowedReceipt(
                    entry, internal, viewSpec);
            case UNAVAILABLE -> PublicItemView.unavailable(
                    entry.clientItemKey());
        };

        publicItems.add(itemView);
    }

    var summary = summaries.fromDisclosedViews(
            publicItems, disclosureContext.summaryPolicy());
    var nextCursor = cursors.forPublicContinuation(
            page, batch, disclosureContext);

    return batchProjector.publicEnvelope(
            batch, page, publicItems,
            summary, nextCursor, disclosureContext);
}
~~~

### 9.3. Helpers must uphold the contract

- Envelope read permission covers returned manifest/key/metadata portions; never assume every caller knows the full manifest.
- Queries/cursors cannot transfer from one batch to another or widen scope.
- `chooseView` relies on authoritative permission data and policy, not a flag self-declared by item/input.
- `allowedDetails` also checks fields and error reasons; never return the raw entity when an item satisfies one boolean condition.
- `allowedReceipt` discloses only the separately granted receipt portion.
- `unavailable` contains no out-of-scope outcome or canonical resource.
- Summary uses the exact basis, never reading back all amounts from `internalResults`.
- `batchProjector` discloses only job lifecycle/counts allowed by envelope permissions.

Insufficient permission facts to conclude must result in an error or restricted view per contract, never defaulting to full access.

### 9.4. Never mutate entities to redact

The pattern "set `amount=null` on the entity and serialize" can destroy internal data or cause unintended mutations if the entity is persistence-tracked.

Construct a separate public DTO. Internal results keep execution evidence under the system's storage permissions.

Redaction is a data-disclosure operation, not rewriting batch history.

### 9.5. Permission snapshots for a read must have a clear point in time

A page of results must be built from a permission context consistent enough for the contract.

If membership/scope changes, the server needs freshness and revocation mechanisms accordingly. A local read transaction does not automatically lock external permission sources.

For long streams, define when permissions are evaluated and how to abort/downgrade the view if revocation is requested mid-stream. Never promise revoking data already transmitted to the caller.

## 10. Caches, receipts, and subsequent reads

### 10.1. Never return a cached overly broad response

Someone may have been allowed to view full details when the batch completed, then later lost scope.

If policy requires current read permissions, never serve the old JSON verbatim just because `batchId` and `userId` are unchanged.

Caches must reflect dependencies such as tenant, caller/view scope, query/projection, permission version, and results; or cache source data and construct the view under current policy.

Even having the same role name is insufficient to share a response cache between two users with different object scopes.

### 10.2. Effect idempotency does not require an immutable view

A receipt can link to a stable internal command outcome. When the caller reads again, the projection may be narrower due to changed permissions.

This does not cause the business effect to re-execute. Idempotency protects intent/effects, not indefinite read access to the entire prior body.

If the contract grants independent historical receipt read access, evaluate that grant properly. Never treat knowing a key as permission.

### 10.3. Operation links and detail endpoints must share the same scope

It is not enough for the batch page to hide an item if it still includes:

~~~text
/internal-operations/{id}
errorDetailUrl
downloadRawResultUrl
retryToken with decodable data
~~~

Endpoints behind links must enforce their own checks. If the caller must not know an item exists, the link or related ID itself can be a partial disclosure.

Never let a cursor or `operationId` become a shortcut bypassing tenant/batch/item checks.

## 11. Exports and notifications must follow the same policy

### 11.1. A filtered UI does not protect a raw file

A file containing every internal item, amount, owner, and exception still leaks data even when the UI table shows placeholders.

`BATCH_RESULT_EXPORT` requires export permission and matching row/column scope. Export permission does not inherently carry platform-wide scope.

Files can be built from the same public projection or a separately granted export projection. If export is broader than the UI, that permission must be explicitly modeled.

### 11.2. Check at generation time and download time per contract

A file may be generated while the caller has permissions and downloaded after permissions are revoked.

Options can include:

- Verifying current permissions still cover the artifact's manifest/fields.
- Rebuilding the file per the current view.
- Rejecting the stale artifact and requiring a fresh export.
- Using time-limited/revocable download capabilities per specified policy.

Do not merely check that the user is the batch owner and serve every related file.

If issued links lack immediate revocation, do not claim removing UI permissions instantly invalidates every link copy.

### 11.3. File names and notifications are also outputs

File names, notification subjects, storage paths, and progress messages can contain out-of-scope customer names, tenants, or amounts.

Apply the same need-to-know principle. Never send full details about redacted items just to announce "batch finished."

Notifications should link to an authenticated view rather than attaching broad raw results by default.

## 12. Retrying from results without creating unintended new effects

### 12.1. Do not retry every row that does not display SUCCEEDED

An item may be:

~~~text
UNAVAILABLE because policy does not disclose it.
PENDING because it is processing.
UNKNOWN because the effect is indeterminate.
SUCCEEDED though details are no longer viewable.
~~~

If a client selects every item "without success" to create a new batch, it can resubmit already-executed intents.

Retry UIs must rely on permitted visible outcomes and recovery contracts. The server must still independently verify internal state, current permissions, and idempotency.

### 12.2. Retry endpoints must not trust client-resubmitted results

Do not accept a JSON item with `outcome=FAILED` or `canRetry=true` and re-execute simply because the client says so.

Clients only propose the original target/operation per contract. The server loads authoritative outcomes and state, checking action, scope, retryability, and effect identifiers.

A retry token, if used, must match tenant/batch/item/purpose and validity; it does not replace all business checks.

### 12.3. Preserve the original intent's identity

An indeterminate operation must be queried/resumed with a stable identifier per protocol. Changing `batchId` or generating a new key does not prove the prior attempt never occurred.

If the business has a cross-batch deduplication business key, preserve and enforce it. Deduplicating only within a single batch fails to cover a new batch containing the same intent.

When a valid retry creates a new attempt, outcomes and audits must link the prior attempt rather than overwriting history as if no timeout or rollback ever occurred.

## 13. Disclosure audits differ from execution audits

Two evidence trails may be needed:

~~~text
Execution:
  who was permitted to do what,
  on which snapshot,
  what commit/operation outcome occurred.

Disclosure:
  who read the batch/result/export,
  under which view/policy,
  which categories of data were disclosed.
~~~

Never write raw tokens or entire sensitive files to logs just to prove an export occurred.

Internal reasons like `OUTSIDE_SCOPE` or `RESOURCE_ABSENT` may be needed for investigation, but only within granted scope. Never let a loosely controlled support endpoint expose reasons redacted in the main API.

Signals worth monitoring include probing many `batchId`/`itemKey` values, using another user's cursor, downloading raw results after scope changes, or repeatedly creating new batches from indeterminate items.

## 14. Testing disclosure as a data-read surface

### 14.1. Fixtures with both existing and non-existing data

Prepare a batch with a manifest of three items:

~~~text
row-1:
  caller is permitted to know the outcome and a specific set of fields.

row-2:
  resource exists but is outside disclosure scope.

row-3:
  reference does not resolve to any resource.
~~~

The caller is permitted to view the envelope and input keys of this batch under the sample policy.

Also create a broader-view operator and someone completely barred from viewing the batch to test cross-privilege cursors/caches/exports.

### 14.2. Scenario matrix

| Scenario | What must be verified |
|---|---|
| Caller only has BATCH_SUBMIT | Does not automatically get all item details or raw export |
| Allowed to view batch but not whether an item exists | Placeholder/error/metadata does not confirm that item |
| Non-existent item and out-of-scope item | Same chosen public disclosure policy |
| Allowed to view state, not amount | Amount appears in no row, error, summary, or unauthorized file |
| Summary computed on internal results before redaction | Test detects totals/counts leaking hidden parts |
| COMPLETED job has UNAVAILABLE/FAILED items | UI/envelope does not claim every item succeeded |
| All-or-nothing batch rollback | No provisional SUCCEEDED retained |
| Partial batch with committed items | Does not label all outcomes NOT_APPLIED |
| External system timeout | Permitted visible outcome reflects indeterminate level |
| Redacted outcome | Not converted to FAILED/retryable merely due to missing details |
| Using another tenant's/user's batchId | Cannot read envelope, manifest, or unauthorized artifacts |
| Cursor from a broader view/another user | Does not unlock data via cursor as an out-of-contract capability |
| Query requests broader fields/scope | Does not expand beyond server permissions |
| Sort by forbidden field | Does not produce ordering leaking secret attributes |
| Pagination/count | Uses right basis, does not leak out-of-scope match counts |
| Cache created before revocation | Never serves prior broad body against effective policy |
| Retry same command after read permissions changed | Does not re-execute; view/receipt obeys granted permissions |
| Export after UI filtered | File contains no raw results broader than export policy |
| Old link/artifact | Validity matches download/revocation contract, never exceeds granted scope |
| Batch completion notification | Does not leak hidden items via name, amount, or attachment |
| Projector runs on managed entity | Does not mutate internal data merely to redact |
| Client sends outcome=FAILED/canRetry=true | Retry endpoint still reads authoritative state |
| Same intent moved to new batch | Business key/idempotency and state guards still apply |
| Failure loading permission facts | Never falls back to returning all data |

### 14.3. Mutate the hidden portion and compare public views

Keep `row-1`, manifest, caller, and current permissions identical. Change only internal facts of `row-2`, such as:

~~~text
different amount
different owner or tenant name
different state
different detailed internal error
~~~

Under the sample policy not disclosing those facts, the public representation must not differ based on them: identical placeholder, no extra codes/states/totals/sorts/headers revealing the change.

When comparing, ignore only explicitly identified legitimately public volatile fields, such as request ID. Never broadly ignore all metadata and accidentally mask `ETag`/count leaks.

This test does not prove every timing side channel is eliminated, yet catches many direct and metadata disclosures.

### 14.4. Swap out-of-scope case with non-existent case

With the same item key and chosen disclosure method, compare responses when the reference points to an out-of-scope resource vs. when it cannot resolve.

One branch must never return owner, `operationId`, `status=PAID`, or canonical ID while the other only returns `NOT_FOUND`.

If policy allows the caller to know existence without viewing data, another defined view can be used. Test expectations must reflect that policy rather than forcing every product into the same concealment level.

### 14.5. Testing summaries and inference

For example, the public view has only one detailed row and two placeholders.

Verify the absence of:

~~~text
globalSucceeded / globalPaid covering hidden items
totalAmount of the entire internal batch
breakdown by out-of-scope tenant/owner/risk
matchedResourceCount distinguishing existing from non-existent
~~~

If the summary covers only the disclosed portion, its name/basis must state so accurately.

Unviewable amount fields must not silently turn into `0` and be interpreted as the real total amount. Omit them, mark projection unavailable, or use a metric with explicit permissions and basis per contract.

Inspect export files, response headers, dashboards, and notifications too, not just item JSON.

### 14.6. Testing permission changes after execution

Let the caller view details once the batch finishes. Then revoke object scope or field permissions and read again.

Under the current-permission-check policy:

- Internal outcome/audit is untouched.
- Public view is built under the new permissions.
- Caches/receipts do not serve old detailed bodies against policy.
- Old cursors do not expand subsequent pages beyond the current view.
- Operation/export endpoints still enforce corresponding permissions.

If an independent historical right remains, tests must verify that exact right and its projection, rather than assuming every former viewer loses all data in every model.

### 14.7. Testing that redaction causes no mutation

Record internal item data prior to reading a restricted public view. Then re-read from storage:

~~~text
amount and state unchanged
error evidence not erased
canonical resource/operation still intact
execution audit not rewritten
~~~

This test catches projectors setting null/deleting fields directly on persistence-tracked entities.

Disclosure audits may log an authorized read event; they never alter internal business outcomes.

## 15. Practical scenario: total amount still leaks even with hidden rows

A batch has 10 items. The caller can view only 2 items, whose amounts total 20 million.

The UI hides the other 8 items, yet the API returns:

~~~text
totalAmount = 100 million
visibleRowsAmount = 20 million
forbiddenCount = 5
notFoundCount = 3
~~~

Those figures allow inferring much of what the placeholders tried to hide:

- The unviewable portion totals 80 million if the total definition covers those items.
- At least one group of resources exists but is unauthorized.
- Unresolvable reference count differs from blocked resource count.

Redefine the public contract:

1. Return only metrics granted by policy.
2. If using a view summary, state the basis explicitly and never compute from raw results.
3. If the caller already knows the manifest has 10 items, `submittedCount` may be returned under that permission without turning it into existing resource counts.
4. Use a consistent undisclosed public status instead of breaking down internal reasons.
5. Exports and metadata must obey the same decision.

If the product genuinely grants broader aggregate reporting, evaluate and authorize that separately, including inference risks from narrow filters. Never assume renaming `totalAmount` to `statistics` hides the data.

### 15.1. "Not visible" must not be interpreted as "not run"

An owner who loses scope after a batch succeeds may see only `UNAVAILABLE`.

If the client creates a new batch for every row not showing `SUCCEEDED`, it can repeat already-occurred intents. The server must enforce operation/business keys and retry authorization; the public view must also clarify that `UNAVAILABLE` is not a failed outcome.

Less information must never become an authoritative instruction to take further action.

## 16. Batch result disclosure specification template

~~~text
Who may submit and who may read the batch envelope:
Which manifest/input metadata the caller may see:
Per-item execution permissions and aggregate constraints:

Per-item disclosure policy:
Which fields/errors/outcomes/links are disclosed:
How existence is hidden and disclosure is separated from execution:
All-or-nothing or partial-result semantics:

Basis for summary/count/amount:
Ordering, filters, pagination, and cursors:
Header/cache metadata:
Receipts and viewing permissions at re-read time:

Export projections, download check timing, and capabilities:
Notifications and auxiliary operation endpoints:
Retry/recovery for pending/unknown/unavailable:
Internal storage/audits and disclosure audits:
Tests varying hidden data, changing permissions, cursors, and exports:
~~~

## 17. Self-check questions

1. What is the batch owner permitted to know about each item?
2. Are submit/execute permissions mistakenly used as permission to read all results?
3. How does `UNAVAILABLE` differ from `UNKNOWN` or `FAILED`?
4. Do public error codes disclose whether an out-of-scope item is `PAID` or pending approval?
5. Are summaries computed from raw results or from policy-permitted sets/fields?
6. Do total amounts, counts, ordering, or `ETag`s leak changes in hidden parts?
7. Do cursors, operation links, or export files open a wider view than the main page?
8. How are permission changes after batch execution handled when re-reading receipts?
9. Will clients retry every row not showing success, and how does the server prevent duplicate effects?

A secure batch result must disclose **the right data, to the right person, and at the right level of execution certainty**, across both individual items and aggregate information. Redacting a row's JSON is only one part of that boundary.
