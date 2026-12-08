# Check output when objects have special states

An object may be legitimately accessible, yet not every attribute of it is permitted to appear in responses in every state. For example, a customer has permission to view their own order, yet when the order is under fraud investigation, the API must not return internal notes from the risk team; when a document is pending approval, the submitter can view its content but must not see the reviewer's private remarks; when an account is locked, some support information can be displayed while recovery tokens or verification data must remain confidential.

Therefore, output filtering must evaluate the viewer's identity, object permissions, property permissions, and the object's current state. This is **state-aware output filtering**: determining the response projection based on state and business context rather than serializing the entire entity or using one fixed DTO for every case.

In API Security, an object having a special state does not automatically mean all access is prohibited. Partial data may still be readable, a generic status may be returned, or only a specialized group may view certain fields. What matters is that the policy is explicit, enforced on the server, and consistent across detail, list, search, export, cache, and other APIs accessing the same object.

After this lesson, readers can:

- Identify object states that alter data visibility permissions.
- Distinguish object access permissions from state-dependent per-property read permissions.
- Design response DTOs/projections suited to the viewer and current state.
- Avoid data leaks through list, search, export, cache, error, and side-channel paths.
- Handle concurrent state changes so responses do not use stale policies.
- Write tests verifying permitted fields, hidden fields, and behavior across state transitions.

## 1. Why does object state affect output?

State describes an object's current position in its business lifecycle. The same object can display different attributes depending on its state and the viewer.

Examples of common states:

| State | Example | Risk when returning inappropriate output |
|---|---|---|
| `DRAFT` | Unsubmitted profile or report | Exposes unpublished content or internal drafts |
| `PENDING_REVIEW` | Submission awaiting approval | Exposes internal remarks, reviewer identity, or unverified data |
| `SUSPENDED` / `LOCKED` | Temporarily locked account | Exposes risk signals, investigation details, or defense mechanism specifics |
| `UNDER_INVESTIGATION` | Transaction under investigation | Exposes fraud flags, evidence, or detection rules |
| `ARCHIVED` | Archived record | Returns expired data or serves data to users who no longer have access |
| `DELETED` / `SOFT_DELETED` | Soft-deleted object | Exposes data that policy requires hiding or removing from normal APIs |
| `QUARANTINED` | Quarantined file | Allows downloading malware or unscanned content |
| `LEGAL_HOLD` | Data held under legal order | Exposes legal details or permits unauthorized deletion |
| `EXPIRED` | Expired token, session, or offer | Continues returning expired data or entitlements |

Not every special state requires hiding the entire object. For example, a customer may need to know their order is on hold along with a support code, without seeing internal investigation notes. For a quarantined file, the API might return safe metadata such as display name and `UNAVAILABLE` status while withholding the download URL.

## 2. Four layers to check before building a response

A secure response must evaluate at least four factors:

1. **Subject/viewer:** who is viewing, which tenant do they belong to, and what roles/scopes or relationships do they hold?
2. **Object authorization:** is the viewer allowed to access this object? Does the object belong to the owner, tenant, group, or assigned scope?
3. **Property authorization:** which attributes may the viewer read? Do read permissions differ among public, personal, and internal data?
4. **Object state/context:** does the current state alter the set of permitted attributes, display conditions, or accessibility?

The decision can be described as:

```text
response = project(object, viewer, action, context)

1. Authenticate viewer.
2. Verify viewer has permission to read the object.
3. Read state and attributes needed for policy.
4. Determine field mask from viewer + object + state.
5. Build response solely from permitted fields.
6. Check cache/audit and return result.
```

Object state does not replace viewer permissions. A document in `PUBLISHED` state may still be visible only to a specific user group; an order in `PENDING_REVIEW` state may be visible to the submitter yet hidden from users outside the tenant.

| Viewer | Object/state | Potentially permitted output |
|---|---|---|
| Order owner | `PROCESSING` | Order details, items, total, and delivery progress |
| Order owner | `UNDER_INVESTIGATION` | Generic status and contact instructions; hide risk score/investigation notes |
| Assigned risk analyst | `UNDER_INVESTIGATION` | Evidence, risk flags, and notes per specialized permissions |
| Document submitter | `PENDING_REVIEW` | Submitted content and pending status; hide reviewer's private comments |
| Assigned reviewer | `PENDING_REVIEW` | Content, review history, and comments within granted scope |
| Any user | `QUARANTINED` file outside scope | Do not expose private metadata or file content |

## 3. Determine field masks by state

A field mask is the set of attributes permitted to appear in a specific response. A practical approach is to classify properties before writing mappers:

- **Public:** visible to anyone authorized to access the endpoint, such as a short order code or public status.
- **Owner-visible:** visible only to the owner or shared users, such as shipping address or personal notes.
- **Role-restricted:** visible only to specialized roles/groups, such as moderation comments or internal processing details.
- **State-restricted:** displayed only in certain states, such as `publishedAt` once published or `reviewComment` after review completion and per policy.
- **Never-return:** never returned directly over normal APIs, such as password hashes, secrets, reset tokens, or encryption keys.

Example order object:

| Property | `PROCESSING` - owner | `UNDER_INVESTIGATION` - owner | `UNDER_INVESTIGATION` - risk analyst |
|---|---|---|---|
| `orderNumber` | Yes | Yes | Yes |
| `items` | Yes | Yes per policy | Yes |
| `total` | Yes | Potentially yes | Yes |
| `deliveryStatus` | Yes | Potentially only generic status | Yes |
| `riskScore` | No | No | Yes if authorized |
| `investigationNotes` | No | No | Yes if assigned |
| `internalRuleId` | No | No | Only when genuinely needed for specialized work |
| `paymentToken` | No | No | Never return directly |

Do not use a single broad boolean like `isAdmin` to decide every field. Specialized permissions such as `risk:case:read`, assignment relationships, and tenant scope may be required. Permission to view a field can also depend on processing state and intended purpose.

## 4. Create response DTOs instead of serializing entities

Serializing entities directly makes it easy to leak fields as models evolve. Entities can contain lazy relationships, internal flags, notes, tokens, or new fields added for an admin flow. When responses automatically mirror entities, persistence model changes can accidentally alter the public API.

Use dedicated DTOs/projections for each response purpose. Example:

```java
public record OrderCustomerResponse(
        UUID id,
        String orderNumber,
        OrderStatusView status,
        BigDecimal total,
        List<OrderItemResponse> items,
        String supportMessage) {
}

public record OrderRiskResponse(
        UUID id,
        String orderNumber,
        OrderStatusView status,
        BigDecimal total,
        Integer riskScore,
        List<String> investigationNotes) {
}
```

Both DTOs may share some fields yet serve different purposes and read permissions. `OrderRiskResponse` is constructed only after verifying the risk analyst's permission on that specific case; never return this DTO to a customer expecting the frontend to hide fields.

The service can construct a projection based on policy:

```java
public Object getOrderResponse(UUID orderId, ApiPrincipal viewer) {
    Order order = orderRepository
            .findByIdAndTenantId(orderId, viewer.tenantId())
            .orElseThrow(OrderNotFoundException::new);

    authorizationService.requireCanReadOrder(viewer, order);

    if (order.getStatus() == OrderStatus.UNDER_INVESTIGATION
            && authorizationService.canReadRiskCase(viewer, order)) {
        return orderMapper.toRiskResponse(order);
    }

    return orderMapper.toCustomerResponse(order, viewer);
}
```

This is a condensed example. Real applications should use explicit response types, such as a shared DTO with a field mask or a sealed response hierarchy, rather than returning `Object` when clients need a stable contract. The core principle is checking object permissions first and only then selecting the projection; state conditions must never grant access in place of authorization.

### 4.1. Shared DTO with a field mask

When an API requires one stable response schema, a shared DTO can be used and populated only with permitted fields:

```java
public record OrderResponse(
        UUID id,
        String orderNumber,
        OrderStatusView status,
        BigDecimal total,
        String supportMessage,
        Integer riskScore,
        List<String> investigationNotes) {
}
```

The mapper accepts the evaluated policy result:

```java
OrderResponse toResponse(Order order, OrderViewPolicy policy) {
    return new OrderResponse(
            order.getId(),
            order.getOrderNumber(),
            policy.publicStatus(order),
            policy.canReadTotal() ? order.getTotal() : null,
            policy.supportMessage(order),
            policy.canReadRiskScore() ? order.getRiskScore() : null,
            policy.canReadInvestigationNotes()
                    ? List.copyOf(order.getInvestigationNotes())
                    : List.of());
}
```

If `null` is used to indicate a hidden field, the contract must clearly distinguish among "not permitted to view", "truly null value", and "field not applicable". Some APIs should omit fields entirely via `JsonView`/serializers or separate DTOs; however, serializer controls must be tested so fields do not accidentally leak through another response path.

### 4.2. Do not let mappers decide permissions via simple roles

Mappers should accept a policy result or field mask produced by the authorization layer. Avoid scattering logic such as `if (user.isAdmin()) includeEverything`. A tenant admin may not view objects in another tenant; a risk analyst may view only assigned cases; certain secrets must never appear even to admins.

## 5. Special states and safe response patterns

### 5.1. Draft and pending review

For unpublished objects, the creator can view their draft, assigned reviewers can view content for evaluation, and other users must not discover the object via list or search.

When an object is in `PENDING_REVIEW`, responses to the submitter can include `status`, submission timestamp, and revision instructions if returned. Private reviewer remarks, internal scores, or moderation notes require a separate field policy. If business rules allow publishing remarks upon completion, return them only when both state and permissions align.

### 5.2. Locked, suspended, and under investigation

For locked accounts or transactions under investigation, the API can return a generic status so users know to contact support. Do not return internal reasons such as risk scores, rule IDs, device signals, or evidence that could help attackers adjust behavior to evade detection.

Messages should be helpful without disclosing defensive mechanisms. For instance, `ACCOUNT_RESTRICTED` with a support code is preferable to returning `blocked because device fingerprint matched rule R-17`.

### 5.3. Archived and soft-deleted

Archived objects may be accessible only through archive endpoints or by groups holding retention permissions. Soft-deleted objects must be excluded from default list/search queries; detail endpoints must enforce the appropriate hide/show policy. Never let exports, autocomplete, or counts accidentally return deleted data.

If restoration is supported, responses may show only metadata needed by users authorized to restore. Do not return full deleted content to ordinary users merely because the record still exists in the database.

### 5.4. Quarantined files or unscanned content

For files in `QUARANTINED` state, safe metadata such as `status: UNAVAILABLE` and support instructions can be returned. Do not return download URLs, signed URLs, preview content, or thumbnails that could contain unverified content. File download endpoints must re-verify state immediately before streaming.

Once scanning completes and the file transitions to `AVAILABLE`, downloads still require authentication and object authorization. A clean scan status does not mean everyone is authorized to read the file.

### 5.5. Legal hold and retention states

Objects under `LEGAL_HOLD` may be barred from deletion or modification, while certain personnel can still view them per duty. Output should not disclose legal details or the identity of the hold requester without permission. Export/restore/delete endpoints must enforce the same policy and audit thoroughly.

## 6. Return the state or conceal the object?

Sometimes an API must decide whether a user is allowed to know an object exists. For instance, user A calls the ID of a record belonging to user B. Returning `403` confirms the object exists. If policy requires non-disclosure, returning `404` matches the not-found case.

For special states, the disclosure level must also be decided:

- **Show generic status:** appropriate when the user is a subject entitled to know the object is on hold or pending processing.
- **Hide existence:** appropriate when confirming the object exists is itself sensitive data.
- **Show detailed state by role:** intended for specialized staff or assigned personnel.

Apply this consistently across detail, list, search, count, export, webhooks, and errors. If detail returns `404` while search returns the object name or count increments, the concealment policy has been broken.

## 7. Avoid leaks through list, search, export, and secondary APIs

Output filtering must be applied across every access path to the same data:

- **Detail:** filter fields by viewer and state.
- **List:** include an object in results only if the viewer is allowed to know it exists; apply field masks to each item.
- **Search/filter/sort:** do not allow inferring hidden field values via filter conditions, ordering, or facets unless policy permits.
- **Count/aggregation:** do not include hidden objects in totals shown to the viewer.
- **Export/report:** use the same policy or a dedicated export permission; never export full entities.
- **Nested resources:** check permissions on both parent and child objects, as well as the states of both when they affect output.
- **GraphQL:** every sensitive resolver/field must apply policy; DataLoaders must not use shared caches that leak fields across viewers.
- **Webhooks/events:** emit only fields permitted for the subscriber; internal states must not be sent to partners by default.

For example, a `DRAFT` document must not appear in public lists. Filtering after pagination can expose record counts or produce abnormal empty pages; it is better to put permission and state conditions into the query before pagination.

## 8. Caching and state-dependent responses

Caching can cause leaks when a response built for one viewer or state is served to another viewer or after a state change.

Example:

1. A risk analyst reads an `UNDER_INVESTIGATION` case, and the response containing `riskScore` and `investigationNotes` is cached under URL `/orders/42`.
2. The customer reads the same URL.
3. If the cache does not distinguish principals/policies, the customer can receive the administrative response.

Or an object transitions from `DRAFT` to `PUBLISHED` while the cache retains the old response, or vice versa. Consider:

- Private responses use `Cache-Control: private` or `no-store` depending on sensitivity.
- Cache keys must reflect every factor that changes the response, such as viewer/tenant/role or policy version; avoid putting raw tokens into cache keys/logs.
- Cached authorization decisions require TTLs and invalidation when owners, assignments, roles, shares, or states change.
- When an object changes state, invalidate caches for affected representations.
- Check permissions before returning cached data if permissions can change rapidly.
- Never cache error responses or sensitive data in a way shared across callers.

`ETag`/conditional GET must also represent the projection the viewer is allowed to see. If the same object has multiple projections, a shared ETag can cause clients to receive `304 Not Modified` even when their authorized representation has changed. Generate validators per representation/policy scope or disable caching for sensitive responses.

## 9. Concurrent state changes while building a response

A subtle bug occurs when the application reads state, computes the field mask, and the object changes state before data is returned. For example, a file is `AVAILABLE` when checked, yet the scanner flips it to `QUARANTINED` right before download begins.

For sensitive output, establish the decision point and consistency guarantees needed:

- Read state and data within the same appropriate transaction/snapshot when constructing responses.
- For long downloads/streams, check state before granting access and consider revoking URLs/streams if state changes.
- Use versions/ETags or query predicates to detect object changes between check and use.
- For critical operations, let queries fetch data only when both state and permissions satisfy conditions.
- If current state cannot be determined or the policy service fails, never return sensitive fields using stale decisions.

Example query fetching only downloadable files:

```sql
SELECT f.id, f.storage_key, f.content_type
FROM files f
WHERE f.id = :fileId
  AND f.tenant_id = :trustedTenantId
  AND f.owner_id = :trustedUserId
  AND f.status = 'AVAILABLE';
```

This query scopes owner, tenant, and state for a simple policy. If sharing or assignment permissions exist, add the permitted relationship predicates. Do not use this query in place of overall authorization if the policy is more complex.

## 10. Do not let output create side channels

Even when sensitive fields are omitted from JSON, the API can still disclose information via:

- Significant differences in response time between existing and non-existent objects.
- Differences in status codes or error messages revealing investigation, lock, or deletion states.
- Counts, pagination, facets, or search results.
- Headers, ETags, filenames, content length, redirect URLs, or file metadata.
- Logs, traces, metric labels, or webhook notifications sent to inappropriate recipients.
- Cache hits/misses or response sizes that allow inferring hidden fields.

Not every timing difference needs to be equalized; the goal is avoiding unintended signals that leak sensitive data within the threat model. Use generic error responses, scoped queries, proper cache policies, and bounded metadata. Never put `riskScore`, `internalStatus`, or rule names into headers merely to keep them out of the body.

## 11. Auditing and monitoring output decisions

For sensitive data, record who viewed an object, what category of data was returned, and the policy decision at the needed level:

- Authenticated actor/viewer and tenant scope.
- Object ID/type and state at access time.
- Action such as `read`, `download`, or `export`.
- Policy/field mask version or permitted field group.
- Allow/deny and request ID to correlate across layers.

Do not record full responses or secret values in audit logs. If you need to prove a field was accessed, log the data category or appropriate event, restrict log read permissions, and protect audit trail integrity.

Monitor indicators such as users repeatedly probing hidden objects, downloads of files that just moved to quarantine, exports with unusual field counts, cached responses differing across viewers, or spikes in `403`/`404` rates. Alerts should correlate with actor, endpoint, tenant, and data category, while avoiding personal data/secrets as metric labels.

## 12. Testing output when objects have special states

Tests must cover multiple viewers and multiple states of the same object. Do not test only one response for one role.

| Object/state | Viewer | Expected output check |
|---|---|---|
| `DRAFT` | Creator | Sees needed draft fields; no system secrets exposed |
| `DRAFT` | Other user | Object not found or denied per policy |
| `PENDING_REVIEW` | Submitter | Sees pending status; does not see reviewer private notes |
| `PENDING_REVIEW` | Assigned reviewer | Sees content and authorized review fields |
| `UNDER_INVESTIGATION` | Transaction owner | Sees only generic status/instructions |
| `UNDER_INVESTIGATION` | Unassigned risk analyst | Does not see case details if assignment is required |
| `UNDER_INVESTIGATION` | Assigned risk analyst | Sees risk fields within scope |
| `QUARANTINED` | File owner | May see safe metadata; no download URL/content |
| `QUARANTINED` | Others | Existence or metadata not disclosed if policy requires |
| `ARCHIVED` | Regular user | Does not appear in default list/search |
| `LEGAL_HOLD` | Admin without retention permission | Cannot view legal fields or act against policy |

Required test categories:

1. **Field allowlist:** verify permitted fields are present and prohibited fields are absent.
2. **State transition:** change state and call the API again, verifying the projection updates properly.
3. **Object authorization:** use object IDs from other users/tenants and verify no leakage.
4. **List/search/export:** verify hidden objects do not appear through secondary paths and counts do not leak.
5. **Cache isolation:** read the same URL with two differently privileged viewers; neither receives the other's response.
6. **Race condition:** change state during response/download creation; verify data is not returned under a stale policy.
7. **Error/side channel:** check status, body, headers, filename, ETag, and metadata.
8. **Regression:** maintain tests for every previously discovered leak.

Example MockMvc test verifying a quarantined file does not return a download URL:

```java
@Test
@WithMockUser(username = "file-owner", authorities = "file:read")
void quarantinedFileDoesNotExposeDownloadLocation() throws Exception {
    mockMvc.perform(get("/api/files/{id}", TestFiles.QUARANTINED_ID))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.status").value("UNAVAILABLE"))
        .andExpect(jsonPath("$.downloadUrl").doesNotExist())
        .andExpect(jsonPath("$.storageKey").doesNotExist())
        .andExpect(jsonPath("$.scanDetails").doesNotExist());
}
```

The example assumes the owner may view safe metadata for a quarantined file. If policy requires concealing the entire object, the test must expect `404` and verify list/search also do not disclose the file. Tests should load fixtures in the exact state and verify actual responses rather than relying solely on mapper unit tests.

## 13. Pre-release review checklist

- [ ] Object states that alter data visibility have been cataloged.
- [ ] Object access permissions are verified before constructing responses.
- [ ] Field masks evaluate viewer, tenant, action, object state, and permitted relationships.
- [ ] DTOs/projections are separated from entities; entities are not serialized directly.
- [ ] Secrets and never-return fields do not appear in responses even for ordinary admins.
- [ ] Detail, list, search, count, export, GraphQL, download, and webhook paths enforce the same policy.
- [ ] Special states disclose only the information level needed for each viewer.
- [ ] Cache keys, TTLs, invalidation, and ETags do not expose another viewer's projection.
- [ ] State and data are read consistently; races during state transitions are handled.
- [ ] Errors, headers, filenames, metadata, and timing do not create unintended side channels.
- [ ] Audits record subject, object, state, and action as needed without storing secrets.
- [ ] Tests cover multiple viewers, multiple states, list/search/export, caching, and race conditions.

## Conclusion

When objects have special states, the API must decide not only whether the caller may view the object, but also which fields are permitted to appear at that moment. Combining object authorization, property authorization, and state-aware response projection keeps output aligned with roles and business workflows. Dedicated DTOs, cache isolation, side-channel controls, and viewer/state matrix testing prevent a secure primary endpoint from being undermined by another access path leaking data.
