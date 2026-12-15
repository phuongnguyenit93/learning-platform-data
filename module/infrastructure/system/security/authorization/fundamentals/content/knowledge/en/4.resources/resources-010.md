# Derived resources and access control

In real-world systems, the data users read is often not the original record. A document is rendered into a PDF preview; multiple invoices are exported into a CSV file; order data is aggregated into a chart; a record is indexed for search. Outputs generated from one or more source resources like these can be considered **derived resources**.

The security issue is: **someone who is not authorized to view the source data should not be able to obtain that data simply by accessing the derived copy**. If an API checks permissions when opening a document yet skips checks when downloading a preview or export file, the entire authorization mechanism can be bypassed.

The **Derived resource** lesson belongs to the **Resource (Supplement 2)** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It connects the **subject – action – resource – context** model with RBAC, ABAC, object- and tenant-level permissions, server-side policies, data lifecycles, auditing, and testing for access vulnerabilities.

> **Terminology scope:** “Derived resource” here is an application-security design term for a resource generated or computed from other resources; it is not a standardized object type common to all frameworks. Applicable policies depend on the product, data sensitivity, and transformation type.

## 1. Learning objectives

After this lesson, learners can:

1. Identify source resources and derived resources across APIs, storage, caches, search, and reporting.
2. Analyze data sources, owners, tenants, actions, and context to determine access rights on derived outputs.
3. Distinguish **access scope inheritance**, **all-source checks**, **viewer-based filtering**, and **intentional publication**.
4. Design server-side permission enforcement for previews/exports, including when policies or source data change.
5. Write test cases guarding against IDOR/BOLA, leakage via download URLs, caching, search, and multi-tenant aggregation.

## 2. What is a derived resource?

A **resource** is an object the application wants to protect: a file, record, invoice, contract, dataset, query result, or API response. A **derived resource** is created from one or more other resources through transformation, extraction, re-representation, filtering, aggregation, or computation.

| Source resource | Transformation | Derived resource |
| --- | --- | --- |
| DOCX document | Render | PDF preview, thumbnail image |
| Invoices in database | Export multiple records | CSV/XLSX export file |
| Customer profiles | Index | Search index, result snippets |
| Multiple orders | Aggregate | Revenue dashboard, charts |
| Internal video | Transcode | Different video quality renditions |
| Multiple reports | Document generation | Automated summary report |
| Protected record | Temporary representation | Response cache or download file in object storage |

A derived resource may be **stored long-term** (such as a PDF in object storage), **cached**, or **exist only for the duration of a request** (such as JSON returned by an aggregation query). Not persisting it to a database **does not remove the authorization requirement**: information can still leak via responses, logs, URLs, caches, or networks.

### 2.1. Source and derived resource relationships

```mermaid
flowchart LR
    A[Invoice A - tenant T1] --> E[CSV Export]
    B[Invoice B - tenant T1] --> E
    C[Contract C - tenant T1] --> P[PDF preview]
    C --> I[Search index and snippet]
    E --> D[Download file]
    P --> S[Object storage / CDN]
    I --> Q[Search API]
```

Arrows represent **data flow**. Every path reaching an end user—download APIs, file URLs, CDNs, search endpoints—is an access path requiring corresponding policies. Checking permissions when creating a derived resource is insufficient if that resource can be downloaded later through a separate path.

### 2.2. A derived resource can be as sensitive as, or more sensitive than, its source

- A preview may retain the full content of the source document, including pages hidden in the UI.
- A CSV file may combine many individual records into a higher-value dataset.
- Metadata such as file names, labels, customer names, result counts, and snippets can also disclose restricted data.
- Aggregated statistics can allow inferring information about an individual if the dataset is too small or can be queried repeatedly across multiple filters.

Therefore, **never assume that “processed data” is public data**.

## 3. Authorization decisions for derived resources

The core model remains:

```text
authorize(subject, action, resource, context, policy) → ALLOW | DENY
```

The difference is that `resource` may now carry **dependency relationships on source resources**. The server needs to know where the derived object came from and which access policy applies to that relationship.

Suppose An belongs to tenant `T1`, has role `analyst`, and holds permission `report:read`. An requests to download report file `R-12`, generated from three invoices `I-1`, `I-2`, `I-3`.

| Component | Information to evaluate |
| --- | --- |
| **Subject** | An is authenticated; current role/permissions in `T1` |
| **Action** | `report:download` (may differ from `report:read` or `report:create`) |
| **Resource** | `R-12`, owning tenant, file type, sources `I-1..I-3`, file generation state |
| **Context / Environment** | Session still valid, request from allowed channel, timestamp, and sharing state |
| **Policy** | What conditions allow downloading `R-12`? Is read access to all source invoices required? |

**Having `report:read` does not implicitly grant `report:download`**, and permission to download one report does not implicitly grant permission to download every other report. Rights also depend on data sources, tenant, owner, policy, and sensitivity level.

## 4. Four common access control models

There is no single formula for all derived resources. Choose and document **inheritance/publication rules** depending on how the resource is created and used.

### 4.1. Single-source permission inheritance

For a PDF preview, thumbnail, or transcoded video from **a single** source document, the usual rule is: to read the derived copy, the user must be authorized to read the source document; if the operation is downloading or sharing, a separate permission may also be required.

```text
ALLOW preview:read IF
    canRead(subject, originalDocument, context)
    AND subject.canPerform(preview:read)
```

For example, `DOC-42` belongs to tenant `T1` and only its owner may read it. Preview `PREVIEW-42` may likewise be served only to subjects permitted to read `DOC-42`, even if the preview file sits at a predictable storage path.

### 4.2. Multi-source derivation: all-sources policy

If an export file contains **complete** data from multiple objects, a safe policy is permitting download only when the subject can read **all sources** (*intersection* rule), in addition to the file download/export permission:

```text
ALLOW export:download IF
    canDownloadExport(subject)
    AND every(source in export.sources, canRead(subject, source))
```

If out of five invoices one is unreadable, **you cannot allow downloading a file containing all five merely because four are readable**. An “authorized if at least one source is readable” (*union*) rule typically causes leaks when exports retain full contents.

This is an **illustrative policy** for artifacts containing full input data. Some systems construct a derived output that **filters out unauthorized parts** before returning results; in that case, an appropriate policy and output-construction approach as in the next section is required.

### 4.3. Viewer-filtered derived resources

Search results or lists can be built **specifically for the requester**: select only permitted records first, then generate snippets, totals, and returned representations.

```text
Existing documents:  A, B, C, D
An can read:         A, C
Results for An:      data/snippets of A, C
```

In this model, the condition is that **every part actually appearing in the response must be permitted**; An does not need read access to B and D because they do not appear. However, `totalCount`, facets, autocomplete, highlights, and snippet contents must also be controlled, otherwise metadata can still disclose forbidden objects.

Avoid caching responses per generic query across all users when results depend on permissions; cache keys and reuse policies must properly factor in tenant, subject/permission group, policy version, and sensitivity level.

### 4.4. Intentionally published data

Sometimes an enterprise wants to publish an aggregated, redacted, or de-identified report to a broader audience than the source resources. This is a **separate publication/declassification decision**, requiring a policy, accountable owner, approval workflow, and inference-risk checks; it is not an automatic property of every aggregation.

For example, a “company-wide monthly total revenue” report may be shared with the board even though individual invoices remain restricted to accounting. Broadening access must be **explicitly authorized** and governed by sample size thresholds, filters, granularity limits, or appropriate data-protection rules.

| Output type | Baseline access rule | When broadening access |
| --- | --- | --- |
| Single-document preview | Inherit source read permission | Only per an approved separate sharing policy |
| Export of multiple intact records | Download permission and read access to all sources | Filter sources before generation or use an explicit data-export policy |
| Viewer-scoped list/search response | Return only permitted items | Do not disclose counts/snippets of forbidden items |
| Widely shared statistical report | Dedicated reporting policy, limit inference | Publication approval workflow and defined permitted granularity |

## 5. Tenant, owner, and source relationships must be preserved

In multi-tenant applications, a common risk is **cross-tenant data leakage** when systems build reports or index data using queries that omit tenant constraints.

Suppose every invoice includes `tenantId`. If an export job receives an ID list from the client:

```text
POST /exports
{ "invoiceIds": ["I-T1-100", "I-T2-200"] }
```

The server **must not** trust that all client-sent IDs belong to the caller's tenant. For a tenant-scoped export, verify all sources exist and belong to the permitted tenant, then check permissions on each source. Similarly, a client declaring `ownerId` or `tenantId` for an export file does not prove ownership.

Useful metadata for a derived resource might include:

```json
{
  "id": "EXPORT-12",
  "kind": "invoice_csv_export",
  "tenantId": "T1",
  "createdBy": "usr_an",
  "sourceIds": ["I-1", "I-2"],
  "sourcePolicyVersions": {
    "I-1": 7,
    "I-2": 3
  },
  "status": "ready",
  "storageKey": "tenants/T1/exports/EXPORT-12.csv"
}
```

These fields are design examples, not a mandatory schema. `storageKey` is an **internal storage address**, not authorization proof; a path containing `T1` does not itself create a security boundary if the backend/storage allows improper access.

> **Principle:** The *lineage/provenance* of derived data must be sufficient for the system to apply the right policy, investigate incidents, handle source deletions or permission changes, and enforce tenant scope.

## 6. TypeScript example: authorizing multi-source export download

The following function illustrates **an authorization decision at download time**. It requires a server-authenticated principal, tenant-verified roles/permissions, and source data fetched from a trusted repository. Under this illustrative policy, the file contains intact invoices so **all** source invoices must be readable, plus an `invoice:export` permission for the download operation.

```ts
type Principal = Readonly<{
  userId: string;
  tenantId: string; // Active membership of the tenant being processed
  active: boolean;
  permissions: readonly string[];
}>;

type Invoice = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  aclVersion: number;
}>;

type ExportArtifact = Readonly<{
  id: string;
  tenantId: string;
  status: "generating" | "ready" | "expired";
  sourceIds: readonly string[];
  sourceAclVersions: Readonly<Record<string, number>>;
}>;

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

function canReadInvoice(subject: Principal, invoice: Invoice): boolean {
  if (!subject.permissions.includes("invoice:read")) return false;
  if (subject.tenantId !== invoice.tenantId) return false;
  return invoice.visibility === "tenant" || invoice.ownerId === subject.userId;
}

function authorizeExportDownload(
  subject: Principal | null,
  exportFile: ExportArtifact,
  sourceInvoices: readonly Invoice[],
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });

  if (!subject || !subject.active) return deny("UNAUTHENTICATED_OR_INACTIVE");
  if (subject.tenantId !== exportFile.tenantId) return deny("TENANT_MISMATCH");
  if (!subject.permissions.includes("invoice:export")) return deny("NO_EXPORT_PERMISSION");
  if (exportFile.status !== "ready") return deny("EXPORT_NOT_READY");

  // Export must have at least one source and no duplicate IDs.
  const expectedIds = new Set(exportFile.sourceIds);
  if (expectedIds.size === 0 || expectedIds.size !== exportFile.sourceIds.length) {
    return deny("INVALID_SOURCE_LIST");
  }

  // Sources must be completely fetched by the server; never skip a forbidden source.
  const byId = new Map(sourceInvoices.map(invoice => [invoice.id, invoice]));
  if (byId.size !== expectedIds.size || sourceInvoices.length !== expectedIds.size) {
    return deny("SOURCE_SET_MISMATCH");
  }

  for (const id of expectedIds) {
    const invoice = byId.get(id);
    if (!invoice) return deny("SOURCE_NOT_FOUND");
    if (!canReadInvoice(subject, invoice)) return deny("SOURCE_ACCESS_DENIED");

    // Sample policy does not serve exports when source ACLs have changed.
    if (exportFile.sourceAclVersions[id] !== invoice.aclVersion) {
      return deny("EXPORT_POLICY_STALE");
    }
  }

  return { effect: "ALLOW" };
}
```

In this example, `invoice:export` represents **permission to perform the action**, `canReadInvoice` checks **object-level permission**, and `sourceAclVersions` is a condition detecting artifacts out of sync with source policy. In production applications, every permission change must reliably update the ACL version; otherwise, **you cannot rely on `aclVersion` alone**. Beyond ACLs, changes to content, processing status, or source lists may also require invalidating or regenerating exports.

### 6.1. Wiring the decision into the server API

The pseudocode below illustrates the processing flow; `request.principal`, `exportRepository`, `invoiceRepository`, and `objectStorage` must be implemented by real application components:

```ts
app.get("/exports/:id/download", requireAuthentication, async (req, res) => {
  // Principal and tenant come from server-verified session/membership.
  const subject: Principal = req.principal;
  const exportFile = await exportRepository.findById(req.params.id);
  if (!exportFile) return res.sendStatus(404);

  const sourceInvoices = await invoiceRepository.findAllByIds(
    exportFile.sourceIds,
  );
  const decision = authorizeExportDownload(subject, exportFile, sourceInvoices);
  if (decision.effect !== "ALLOW") {
    auditAuthorizationDecision(subject, exportFile, decision);
    return res.sendStatus(403);
  }

  auditAuthorizationDecision(subject, exportFile, decision);
  return objectStorage.streamPrivateFile(exportFile.id, res);
});
```

**Note:** This is pseudocode for API structure. In production, `findById` and source reads should apply tenant filters at the query layer where appropriate; `streamPrivateFile` must use a **storage key taken from verified internal metadata**, never a client-specified path. Handle `401` before the handler when unauthenticated; return `403` or `404` on denial per existence-disclosure policies. For export creation/write actions, check permissions before the job starts and before exporting data, while addressing permission changes across steps.

### 6.2. Why checking permissions at creation time is not enough

Example: An generates an export file on Monday while still an accountant in tenant `T1`. On Tuesday, An's invoice access is revoked. If `/exports/EXPORT-12/download` checks only who **created the file**, An can still download stale data despite current permissions being revoked.

A strict protective policy requires **re-checking permissions at download time** and/or **invalidating/deleting artifacts** when source permissions change. If a product intends to allow users to own a “snapshot” authorized independently from source data, explicitly define snapshot policies, expiration, tenant scope, retention rights, and revocation; never treat that as default behavior.

## 7. Leakage channels specific to derived resources

### 7.1. Direct URLs, object storage, and CDNs

A preview stored in a private bucket may be accessed via an authorization-enforced API, yet a non-expiring public link or misconfigured bucket can bypass that check entirely. With time-limited **signed URLs**, anyone holding the URL can typically use it until expiration per storage mechanics; it is a **bearer capability** that can be forwarded or leaked.

Practical controls include: private buckets; short-lived, narrowly scoped signed URLs; issuing URLs **only after** authorization checks; appropriate cache limits; managing revocation or proxying streams through the server when immediate revocation is required. Signed URLs do not automatically reflect membership/ACL changes after issuance, so lifetimes and revocation scenarios must be treated as security decisions.

### 7.2. Caching and per-user content

A response cache filtered for An can be served wrongly to Binh if the key contains only `/reports?month=11`. Cache only under **conditions sufficient to determine both output and permissions**; for sensitive data, configure proper `Cache-Control`, separate private/public caches, and invalidate when memberships/ACLs change. Caching across client, CDN, reverse proxy, and backend must all be reviewed.

### 7.3. Search indexes, snippets, and result counts

Indexing private data does not make the index public. Before returning **titles, snippets, autocomplete, highlights, facets, counts**, or downloads from search results, the server must ensure source record policies are enforced. Even if indexes are sharded per tenant, object-level authorization inside the tenant and handling source permission changes before the index updates remain necessary.

### 7.4. Aggregated reports and data inference

A report of “total invoice amount for a customer” can reveal a single invoice's amount when only one invoice exists; two queries with nearly identical filters can infer an individual's value by subtraction. When reports are shared more broadly than sources, dedicated policies are needed for **query permissions, granularity, minimum group sizes, query rate limits, and data approvals**. An aggregated number is not automatically harmless.

### 7.5. Stale files, copies, and source deletion

Deleting a source resource or revoking permissions does not always remove generated PDFs, CSVs, thumbnails, indexes, caches, or exported copies. Systems must decide lifecycle rules: **expiration, deletion, regeneration, link revocation, invalidation, retention**. Especially for mandatory data deletion, a lineage list of derived resources helps locate all copies needing action.

## 8. Policy governance and auditing

When designing derived resources, each type should have a clear **authorization contract**:

1. **Sources and lineage:** from which objects is the artifact generated? Can it contain multi-tenant data?
2. **Separate actions:** do `create`, `view`, `download`, `share`, and `delete` use the same permission?
3. **Access rules:** source permission inheritance, intersection of all sources, filtered output, or independent publication policy?
4. **Enforcement timing:** at job creation, source reading, file creation, URL issuance, re-download, sharing, cache lookup, and source revocation.
5. **Trusted data sources:** where are memberships, tenants, source permissions, public/private flags, and artifact metadata retrieved from?
6. **Lifecycle and audit:** how do artifacts expire/delete; which policy version drove the decision?

Example audit event when denying a report download:

```json
{
  "subjectId": "usr_an",
  "tenantId": "T1",
  "action": "invoice_export:download",
  "resourceId": "EXPORT-12",
  "resourceKind": "invoice_csv_export",
  "decision": "DENY",
  "reason": "SOURCE_ACCESS_DENIED",
  "policyVersion": "exports-v3",
  "sourceCount": 2
}
```

Audits should record enough detail for incident investigation without logging raw tokens, active signed URLs, confidential document contents, or unnecessary personal data. For sensitive systems, restrict who can view logs and manage retention links between source and derived data per compliance rules.

## 9. Testing access vulnerabilities

Alongside unit tests for policy functions, write integration tests traversing **APIs, storage, and caches** to verify no uncontrolled data-download paths exist.

| Case | Test action | Expected |
| --- | --- | --- |
| Valid preview | User permitted to read `DOC-42` opens its preview | `ALLOW` |
| IDOR/BOLA via preview | Swap `previewId` to someone else's private document | **DENY**; return no content |
| Authorized export | Holds `invoice:export` and can read all same-tenant sources | `ALLOW` |
| Missing one source permission | Permitted on four of five invoices in CSV | **DENY** if file contains all five |
| Missing export permission | Can read all sources but lacks `invoice:export` | **DENY** |
| Cross-tenant source | Include another tenant's invoice ID in export request | **DENY**; no cross-tenant data read |
| Client-forged metadata | Body fakes `tenantId`, `createdBy`, `sourceIds`, `visibility` | Cannot bypass server policy |
| Missing source | A source was deleted while old export file remains | **DENY** or handle per approved snapshot policy |
| Source ACL changed | Role revoked or `aclVersion` mismatches | Do not serve export under inheritance policy |
| Stale signed URL | Use expired link or link revoked under supported mechanism | Cannot download once revocation/expiry takes effect |
| Cross-user cache | An and Binh query same URL with different permissions | Never serve An's results to Binh |
| Search leakage | User searches for others' private records | No forbidden titles, snippets, counts, or facets leaked |
| Unready state | Download export while generating or expired | Do not serve content |
| Inference-risk aggregate | Query very small group or subtract between two filters | Restrict or deny per publication policy |
| Revocation between create and download | Created while permitted, downloaded after revocation | Re-check; disallow download under inheritance policy |

In particular, test **every access path to the same artifact**: download endpoints, CDN paths, signed URLs, shared links, job-sent attachments, search APIs, and caches. Correct checks on one endpoint **do not prove** all other paths are safe.

### Scenario exercise

Tenant `T1` has three invoices `I-10`, `I-11`, `I-12`. An holds `invoice:read` and `invoice:export`, can read `I-10` and `I-11`, but cannot read `I-12`. A job creates file `EXPORT-A` containing **all three invoices**. Meanwhile, a search page builds a personalized list for An displaying only `I-10` and `I-11`.

**Question:** May An download `EXPORT-A`? May An view the search list? If `I-12` is shared with An a day later, what must the server consider before allowing the export download?

**Answer:** Under the *all-sources intersection* policy in this lesson, An **may not download `EXPORT-A`** while lacking read access to `I-12`. An **may view** the filtered list containing only the two readable invoices, provided metadata like counts and snippets do not expose the forbidden invoice. Once An is granted access to `I-12`, the server must still verify membership/tenant, **current** permissions on all three sources, artifact state/version, and export permission. If the artifact is stale or contains invalid content, regenerate it per policy.

## 10. Key takeaways

- A **derived resource** is a resource generated from one or more sources: preview, export, report, search index, thumbnail, cache, or computed data.
- **Source policies do not automatically apply** to new files, URLs, caches, and endpoints. Every read or download path needs an appropriate authorization enforcement point on the server or trusted storage layer.
- For outputs containing complete data from multiple sources, the standard rule requires read access to **all sources**. For viewer-scoped lists, return only **permitted items**. Broadening access beyond sources requires an **independent publication policy**.
- Always verify **role/permission, object-level access, tenant, context, and lifecycle**; never trust client-asserted `sourceIds`, owners, or tenants.
- Check **at both creation and usage time**, especially after permissions are revoked, source data changes, or artifacts/caches/signed URLs expire.
- Maintain **lineage, policy versions, and audits** to investigate incidents, invalidate stale artifacts, and test against IDOR/BOLA, metadata leakage, cross-user caching, and cross-tenant access.
