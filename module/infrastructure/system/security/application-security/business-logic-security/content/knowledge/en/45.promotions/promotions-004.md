# Promotion geographic scope

## 1. Geographic scope is a benefit-granting condition

In the Promotions chapter, **promotion geographic scope** defines which regions a promotion applies to and which object's location serves as the basis. This condition can cap regional budgets, support store openings, or restrict offers to orders delivered inside a service zone.

This is a business logic security problem. If the system trusts a client-sent `region` field, checks the address at cart preview yet skips it at order placement, or retains the discount after the pickup point changes, users can obtain offers outside the approved scope.

This lesson focuses on geographic invariants, scope-editing authorization, pricing decision lifecycles, transactions, idempotency, and abuse test scenarios. The goal is to ensure discounts go only to eligible transactions based on data the server can explain and control.

### 1.1. Whose “location”?

A transaction involves several distinct locations:

| Location | Meaning | Appropriate policy example |
| --- | --- | --- |
| Shipping address | Where goods are delivered per the order | Shipping fee discount within a service area |
| Pickup store | System-managed pickup location | Offer for picking up at a newly opened branch |
| Billing address | Address bound to payment details | Used only when program terms explicitly specify this basis |
| Residence or verified profile | Subject information managed by a dedicated process | Program restricted to residents of a region |
| Device location or IP | Location reported by device or inferred from network | Content personalization, store suggestions, risk signals |
| Fulfillment warehouse or seller location | Origin of supply | Supporting orders shipped from a specific warehouse or branch |

Never substitute these bases for one another. A customer located in region A requesting delivery to B may not qualify for a delivery-to-A campaign. A customer on a network in B may still qualify if the actual shipping address lies inside A.

### 1.2. Running scenario

Suppose the business deploys `LOCAL15` with these illustrative conditions:

- 15% discount on eligible item value, capped at 80,000 VND per order.
- Eligible item value before discount must reach 400,000 VND.
- Applies only to **shipping addresses** within regions `ZONE_A` or `ZONE_B`.
- Excludes `ZONE_X`, even when that zone sits inside a broader covered region.
- Delivery fulfillment only; store pickup is excluded from this campaign.
- Uses geographic policy version 7, bound to region catalog version 12.

Zone names in the example are hypothetical internal codes, not real administrative boundaries. Monetary thresholds, precedence rules, and missing-data handling are choices of this illustrative scenario.

## 2. Expressing the policy before choosing positioning technology

A statement like “promotion in region A” lacks enough detail to implement safely. At least lock down:

| Question | Decision to record in policy |
| --- | --- |
| Based on which location? | Shipping address, pickup point, profile, or device location |
| Required granularity? | Country, administrative division, postal code, service zone, or polygon |
| Do allowed regions include sub-regions? | Per which geographic hierarchy and version |
| Are there excluded regions? | Precedence when an address matches both inclusion and exclusion |
| What if region cannot be determined? | Deny offer, require data correction, or handle authoritatively |
| When is it checked? | Preview, hold, checkout confirmation, address change, or pickup change |
| What about multi-destination orders? | All must qualify or discount only qualifying item groups |
| What if policy or maps change? | Apply to new transactions, void old quotes, or honor commitment within TTL |

Example business configuration, not a payload for customers to edit:

```yaml
policyId: LOCAL15-GEO
policyVersion: 7
locationBasis: SHIPPING_DESTINATION
fulfillmentMode: DELIVERY
scopeMode: RESTRICTED
regionCatalogVersion: 12
includeRegions:
  - ZONE_A
  - ZONE_B
excludeRegions:
  - ZONE_X
exclusionPrecedence: DENY_OVERRIDES
boundaryRule: INCLUDED
unknownLocationAction: REQUIRE_CORRECTION
multiDestinationRule: ALL_DESTINATIONS_REQUIRED
```

In this example, `RESTRICTED` must contain at least one allowed region. An empty list, `null`, nonexistent codes, or config load failures must never silently mean applying everywhere. If the product supports all configured markets, use an explicit `scopeMode` value and matching approval permissions.

“All” also requires a defined domain: all service zones of a tenant differs from every place on Earth.

## 3. Identifying authoritative data sources

### 3.1. Distinguishing raw input from eligibility conclusions

Customers may provide a desired delivery address. The server must still validate structure, normalize per country rules, verify component relationships, and bind that address to the current checkout. Entering an address does not make a user's `eligible=true` claim trustworthy.

| Data | Appropriate usage level |
| --- | --- |
| `region=ZONE_A` or `eligible=true` from client | Never use as benefit-granting conclusion |
| New address entered by customer | Input requiring validation, normalization, and snapshotting into checkout |
| Saved address ID | Requires ownership/access check and reading current content/version |
| Coordinates sent by customer | Tamperable input; not self-proving location evidence |
| Backend-invoked resolver output | Usable per quality contract, version, and data provenance |
| Store from internal catalog | Usable after checking tenant, active status, and store region |
| IP geolocation | Hint or risk signal per policy; not a default replacement for shipping address |

Address normalization ensures consistency, but does not prove the submitter resides or is physically present there. If an offer depends on residency, an appropriate subject-verification workflow is required rather than merely geocoding a self-declared address.

### 3.2. Limitations of IP and device location

IP addresses may belong to VPNs, proxies, mobile carriers, or corporate gateways. [MaxMind — Geolocation accuracy](https://support.maxmind.com/knowledge-base/articles/maxmind-geolocation-accuracy) notes that IP geolocation does not pinpoint a household or street address, and VPN locations can differ from the user's location. Therefore, do not use city-level IP results to assert a delivery point lies in a small zone.

If IP information is used for risk scoring, extract the IP through a trusted server-configured proxy chain. Never trust arbitrary `X-Forwarded-For` headers added by callers. Accurately identifying the source IP still does not turn that IP into proof of shipping destination.

Browser or app coordinates can help autocomplete addresses, yet backend requests remain tamperable. Any device-attestation mechanism protects only the attributes guaranteed by its contract; it does not imply verified residency or delivery location.

### 3.3. Using three states for evaluation outcomes

```text
ELIGIBLE       = Sufficient data to confirm geographic policy satisfaction.
INELIGIBLE     = Sufficient data to confirm policy non-satisfaction.
INDETERMINATE  = Insufficient data or unresolved contradiction.
```

An address outside defined regions is `INELIGIBLE`. Resolver timeouts, postal codes contradicting the country/division, or borderline results with insufficient precision may be `INDETERMINATE`.

For geographically restricted campaigns, `INDETERMINATE` must not default to allowed. The UI may prompt for address correction, retry, or proceeding at non-promotional pricing upon customer confirmation. There is no need to block all purchasing merely because one offer cannot be verified.

## 4. Threat model and business invariants

### 4.1. Abuse paths to anticipate

| Abuse path | Business flaw exploited |
| --- | --- |
| Altering `country`, `region`, or coordinates in request | Server trusts client geographic conclusions |
| Selecting an in-zone address to get the offer, then switching out of zone | Pricing decision not bound to address snapshot |
| Sending address-change and order-confirmation requests concurrently | Validation and usage operate on mismatched versions |
| Using another tenant's or user's address or store | Missing object-level authorization |
| Choosing pickup at an eligible store then switching to delivery | Location basis changes without invalidating price |
| Splitting an order so out-of-zone items receive discounts via in-zone items | Unclear multi-destination policy |
| Resending hold-offer requests with multiple keys | No unique constraint per checkout and pricing revision |
| Editing region lists or polygons after approval | Effective scope differs from approved configuration |
| Triggering resolver errors to activate global fallback | Error handling widens benefit entitlement |
| Reusing cached result from another address | Cache key omits decision inputs |

### 4.2. Proposed invariants

| ID | Invariant |
| --- | --- |
| G1 | Location used for evaluation matches the policy version's `locationBasis` |
| G2 | Checkout, promotion, region, and pickup point tenants are compatible under ownership model |
| G3 | Geographic decision binds to specific address/pickup content, fulfillment mode, and checkout revision |
| G4 | Never grant offers when outcome is `INELIGIBLE` or `INDETERMINATE` |
| G5 | Changes to geography-affecting data invalidate prior decisions before granting new benefits |
| G6 | Allowed regions, excluded regions, and map data are interpreted under the exact selected version |
| G7 | Editing approved scope requires matching permissions and approval workflow |
| G8 | Holding/committing offers checks version, quota, and state in a consistent protocol |
| G9 | Retries do not create additional reservations or consume regional quota again |
| G10 | Audits explain decisions without logging full raw addresses and coordinates everywhere |

Recommendations for server-side recalculation of critical values and workflow enforcement are detailed in [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html). Invariants G1–G10 concretize these principles for the lesson's promotion scope example.

## 5. Representing regions and combining conditions properly

### 5.1. Do not compare display names as identifiers

Region names can differ in diacritics, spelling, language, or change across catalog updates. Postal codes also require country namespaces and per-country normalization rules; never assume a code string is globally unique.

Store stable region codes in a versioned catalog. Parent/child region relationships must come from that catalog, not string prefixes or substring matches on free-form addresses.

Example catalog keys:

```text
RegionKey = (catalogVersion, countryCode, regionType, regionId)

ServiceZoneKey = (tenantId, zoneId, zoneVersion)
```

When using a shared administrative catalog alongside per-tenant service zones, separate these two namespaces. Never let a client reference another tenant's `zoneId` just because the code shares a name.

### 5.2. Clearly defining AND, OR, and exclusion regions

For `LOCAL15`, an illustrative expression is:

```text
geoEligible(context, policy) =
    context.fulfillmentMode = DELIVERY
    AND context.locationBasis = SHIPPING_DESTINATION
    AND context.locationQualityIsAcceptable
    AND exists z in policy.includeRegions: matches(context.location, z)
    AND NOT exists z in policy.excludeRegions: matches(context.location, z)
```

OR applies across `ZONE_A` and `ZONE_B` in the inclusion list. Independent conditions like fulfillment mode, country, and service zone typically combine with AND per terms. Never write `countryAllowed OR zoneAllowed` if the campaign requires both.

Under `DENY_OVERRIDES`, matching an excluded zone suffices to reject, even if the address also falls inside an allowed parent region. If adopting a “more specific region wins” policy, define specificity, tie-breakers, and tree version. Never let query return order dictate precedence.

When data is known only at country level while policy requires a granular delivery zone, lacking granularity is indeterminate; never assume all sub-regions qualify.

## 6. Address normalization and geometric evaluation

### 6.1. Server-coordinated address pipeline

```text
Address input
  → Structural and length validation
  → Country-specific normalization
  → Component relationship checks
  → Resolve against selected catalog/map
  → Evaluate quality and contradictions
  → Produce GeoContext with provenance, version, and timestamp
```

Maintain the link between raw address, normalized address, and resolver result inside appropriately access-controlled storage. Never store only a boolean `isInRegion=true`, since later you cannot tell which address and policy it belonged to.

For postal codes, do not arbitrarily strip leading zeros or cast to integers. Trim whitespace, adjust case, or normalize characters only per rules supported for that country.

If a resolver returns multiple candidate addresses, require confirmation or clear quality rules. Never silently pick whichever candidate yields the highest discount to “improve conversion.”

### 6.2. Polygons require boundary rules

When campaigns rely on polygons, decide whether points lying on the boundary count as inside. For boundary-inclusive semantics, PostGIS provides `ST_Covers`: a test covering both interior and boundary. Its documentation also warns against invalid geometries as results may be unexpected. See [PostGIS — ST_Covers](https://www.postgis.net/docs/ST_Covers.html).

Example solely illustrating fetching regions matching a backend-resolved point:

```sql
-- Assumes service_zone_version.geom is a valid MultiPolygon, SRID 4326.
-- :longitude and :latitude come from server-side GeoContext, never raw client trust.
SELECT zone_id, zone_version
FROM service_zone_version
WHERE tenant_id = :tenant_id
  AND catalog_version = :catalog_version
  AND ST_Covers(
        geom,
        ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)
      );
```

In `ST_MakePoint`, X is longitude and Y is latitude for geographic coordinates; see [PostGIS — ST_MakePoint](https://postgis.net/docs/ST_MakePoint.html). The example assumes input coordinates are already in WGS 84; assigning SRID in the statement does not transform an arbitrary coordinate system into WGS 84.

Before querying, check bounds, finite numbers, and coordinate reference system. When measuring distance or buffering in meters, use unit-appropriate representations and operations; do not treat longitude/latitude degrees as meters.

Queries may return multiple regions due to overlap or shared borders. Backend code must apply defined inclusion/exclusion rules rather than adding `LIMIT 1` and taking an arbitrary match.

### 6.3. Positioning error does not vanish after point-in-polygon

A centroid coordinate falling inside a polygon does not prove the delivery point is inside if the resolver only pinpointed a wide area. Distinguish policy-required precision from actual data quality.

If the uncertainty region crosses a boundary, request a more precise address or return `INDETERMINATE` per policy. Never silently pad boundaries with a large buffer so every borderline point gets discounted unless that buffer is an approved part of the campaign.

## 7. Scope governance and object-level authorization

### 7.1. Expanding regions is a business-impacting change

Adding a region, removing an exclusion zone, switching basis from shipping address to IP, or altering polygons can all widen discounted transactions. Such changes must belong to approved configuration content, not harmless display edits.

A staff member managing region A is not automatically allowed to add region B to a campaign. The server must check permission to edit the campaign, tenant, managed regions, and approval authority for the new impact level. Polygon import permissions must be similarly scoped.

For approved scope, create a new `policyVersion`; never silently overwrite old version content. If policy uses mutable maps, choose one of two explicit approaches:

- Pin the map/region version to preserve exact approved content.
- Allow dynamic updates under an approved rule with bounds, effective dates, and impact traceability.

A catalog update job must never become a backdoor expanding a campaign without accountable decision ownership.

### 7.2. Address and checkout read permissions must also be verified

When a request selects `addressId`, verify the address belongs to the authorized account or flow, then snapshot needed fields into checkout. Never treat guessing a UUID as proof of ownership.

Customer APIs must not accept `eligibleRegionIds`, `geoDecision=ELIGIBLE`, `policyVersionOverride`, or `approvedScope=true`. If supporting staff exceptions, provide a dedicated command with authorization, reason, limits, and audit; never share a `force` flag on the ordering API.

## 8. Binding geographic decisions to transaction snapshots

### 8.1. An address ID alone cannot prevent mutation

If a saved address can be edited in place, one `addressId` can hold two different contents at two points in time. A quote bound only to that ID cannot distinguish “in-zone address at pricing” from “out-of-zone address at order confirmation.”

Checkout should embed an address snapshot or reference an immutable address version. When editing info that affects delivery, region, pricing, or fulfillment allocation, increment the revision and invalidate related pricing decisions. Never automatically mutate the snapshot of a confirmed order merely because the user updated their address book.

### 8.2. Contents a GeoDecision may persist

```text
GeoDecision
  decisionId
  tenantId
  checkoutId
  checkoutRevision
  fulfillmentMode
  addressSnapshotId + addressSnapshotVersion
  locationFingerprint
  promotionId + promotionConfigVersion
  geoPolicyId + geoPolicyVersion
  regionCatalogVersion + resolverVersion
  matchedRegionReferences
  outcome = ELIGIBLE | INELIGIBLE | INDETERMINATE
  reasonCode
  evaluatedAt
```

`locationFingerprint` is generated server-side over canonicalized evaluation inputs. It aids mismatch detection and does not replace snapshots, authorization, or data protection. Hashing an address does not anonymize it; the data still requires protection matching its sensitivity.

When calculating discounts across multiple fulfillment groups, decisions must also bind to the relevant item groups and pickup points. Never apply one address's verdict to the whole cart without evaluating multi-destination rules.

### 8.3. Preview is not a permanent entitlement

Preview screens may use resolvers and caches to help customers pick addresses. At offer hold or order confirmation, the server must verify quote validity, matching snapshots, allowed campaign state, and effective-time policy.

If a price-lock mechanism exists for a time window, explicitly specify what is preserved and what voids the lock. Changing an address or delivery mode generally alters the pricing basis, not a retry of the same intent.

## 9. Protecting quote lifecycles and address changes

A minimal checkout lifecycle can be:

```mermaid
stateDiagram-v2
    [*] --> EDITABLE
    EDITABLE --> QUOTED: Server-side geo evaluation and pricing
    QUOTED --> EDITABLE: Change address, pickup, fulfillment mode, or cart
    QUOTED --> EDITABLE: Quote expired or requires re-evaluation
    QUOTED --> CONFIRMED: Verify quote and confirm order
    CONFIRMED --> CHANGE_REVIEW: Request destination change
    CHANGE_REVIEW --> CONFIRMED: Process change and valid price delta
```

Paths updating addresses, fulfillment modes, and item groups must share the same checkout protection mechanism. When changing the geographic basis of an unconfirmed checkout:

1. Lock or conditionally update the exact checkout revision.
2. Create a new snapshot instead of mutating historical content referenced by quotes.
3. Invalidate old quotes and GeoDecisions for new confirmations.
4. Release any old reservation via an exactly-once state transition.
5. Increment revision, return a recalculation-required signal, and log appropriate events/audits.

Never merely hide the “discounted” badge in the UI while the server still stores the old price.

For confirmed orders, address changes must go through a controlled order-modification workflow. Depending on policy, reject changes, re-quote for customer confirmation, or settle differences via payment/refund flows. Never silently charge more or retain an out-of-zone offer simply because payment already completed.

If asynchronous payment operations are in flight, define version ownership at each stage. A payment callback must not finalize a quote already invalidated after an address change.

## 10. Transactions and application service example

### 10.1. Preventing races between address change and offer hold

Vulnerable example:

```text
T1: Reads checkout revision 20, address is inside ZONE_A.
T1: Concludes eligible.
T2: Switches address out of zone, saves revision 21.
T1: Writes discounted quote without verifying revision.
```

The result is a geographic decision from revision 20 applied to revision 21. The fix binds conclusions to snapshots and revisions, verifying both inside the transaction before creating reservations or quotes.

Row locks on the checkout root or optimistic concurrency with conditional updates can be used. PostgreSQL row locks protect only the locked rows and conflicting locks; all write paths must participate in the same protocol. See [PostgreSQL 18 — Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

Geocoding may require external service calls and take time. Prepare that result outside the lock region, then inside the transaction verify that address content, revision, and catalog version still match. If they do not, discard the prepared result and recompute. Never hold database locks across an unbounded external resolver call.

### 10.2. API contracts must not let callers pick geographic conclusions

Example create-quote command:

```http
POST /checkouts/co_42/quotes
Authorization: Bearer <access-token>
Idempotency-Key: 3fa85f64-5717-4562-b3fc-2c963f66afa6
Content-Type: application/json

{
  "expectedCheckoutRevision": 20,
  "promotionCode": "LOCAL15"
}
```

Address and fulfillment mode already belong to the checkout and are updated via dedicated revision-incrementing commands. The quote API accepts neither an extra “promo-only address” distinct from actual delivery, nor `discountAmount`, `matchedZoneId`, or `eligible=true` as decision sources.

If the product allows submitting a new address inline in the same command, normalize, authorize, and atomically attach that snapshot to checkout; never let two different addresses represent the same pricing evaluation.

### 10.3. Java pseudocode

The following example focuses on creating a quote with an offer hold. This is pseudocode, not a standalone compilable class. `ServerGeoResult` is prepared server-side from an authorized checkout snapshot; it is not a DTO bound from external requests.

```java
QuoteResult createQuote(Actor actor,
                        AuthorizedTenant tenant,
                        UUID checkoutId,
                        QuoteCommand command,
                        String idempotencyKey,
                        ServerGeoResult preparedGeo) {
    requireAuthenticated(actor);
    validateCommand(command, idempotencyKey);

    Fingerprint requestHash = fingerprintOf(
        tenant.id(), checkoutId, command);

    // tx.required returns result to caller only after successful commit.
    return tx.required(() -> {
        CommandSlot slot = commands.claimOrLoadForUpdate(
            tenant.id(), actor.id(), "CREATE_QUOTE",
            idempotencyKey, requestHash);

        Checkout checkout = checkouts.lockByTenantAndId(
            tenant.id(), checkoutId).orElseThrow(NotFound::new);
        authorization.requireManageCheckout(actor, checkout);

        if (slot.hasCompletedResult()) {
            return slot.savedQuoteResult(); // fingerprint must match
        }

        checkout.requireRevision(command.expectedCheckoutRevision());
        checkout.requireState(EDITABLE);

        PromotionRoot promotion = promotions.lockByTenantAndCode(
            tenant.id(), command.promotionCode());
        PromotionVersion config = promotion.currentImmutableVersion();
        GeoPolicy policy = geoPolicies.loadImmutable(config.geoPolicyKey());

        // Includes checkout revision, location snapshot, fulfillment mode,
        // region catalog, and policy-accepted resolver source.
        preparedGeo.requireMatches(checkout, policy);

        Instant decisionTime = databaseClock.currentInstant();
        promotion.requireUsableAt(decisionTime);
        GeoDecision decision = geoEvaluator.evaluate(
            policy, checkout.fulfillmentPlan(), preparedGeo, decisionTime);
        decision.requireEligible();

        // Prices, item conditions, and discounts are retrieved/calculated on server.
        PriceBreakdown price = pricing.calculate(checkout, config, decision);
        QuotaLocks locks = quotas.lockRequiredResources(
            tenant.id(), promotion, decision);
        long boundRevision = checkout.revision() + 1;

        Quote quote = quotes.insertHeldQuote(
            checkout, boundRevision, config, decision, price);
        locks.reserveOnce(quote.id(), price.discountAmount());

        checkouts.markQuotedConditionally(
            checkout.id(), checkout.revision(), boundRevision, quote.id());
        geoDecisions.appendBoundToQuote(decision, quote, boundRevision);
        audit.appendQuoteDecision(actor, checkout, quote, decision);
        outbox.appendQuoteCreated(quote, boundRevision);

        QuoteResult result = QuoteResult.from(quote, boundRevision);
        commands.complete(slot, result);
        return result;
    });
}
```

Contracts that helpers must enforce:

- Lock request, checkout, promotion, and quotas in a consistent order across write paths. If multiple quotas are needed, use a deterministic ordering for locks of the same kind.
- `preparedGeo.requireMatches` does not merely compare address IDs; it verifies snapshot/version, revision, fulfillment mode, and relevant resolver catalog.
- Configurations and regions are loaded as immutable versions. Switching the promotion pointer or suspending the promotion uses a protection mechanism compatible with the locks held by this service.
- New quotes bind to `boundRevision`, the revision after transitioning to QUOTED. Quotes also store the source revision for traceability; never confuse the two when confirming an order.
- Conditional checkout update must affect exactly one row; failure at any step rolls back the quote, reservation, success audit, outbox, and new request result.
- `reserveOnce` must not call external services expecting a local transaction to roll them back. If quotas live in another service, a dedicated reserve/confirm/compensate protocol with idempotency and reconciliation is required.

At order confirmation, verify the quote belongs to the current checkout/tenant, revision and snapshot still match, hold deadline is still valid, and the reservation remains HELD. Campaign changes or suspensions are handled per published price-commitment rules. Do not check merely a pre-stored eligibility boolean.

## 11. Idempotency, regional quotas, and hold release

### 11.1. Retrying the same intent

A create-quote request may have committed while its response was lost. Use keys scoped by `(tenant, actor, operation, idempotencyKey)` and fingerprints containing checkout, source revision, promotion code, and other semantic parameters.

| Scenario | Expected outcome |
| --- | --- |
| Same key, same fingerprint, already succeeded | After checking current authorization, return original quoteId/result |
| Same key, different revision or promotion | Reject with key conflict |
| First request still running | Wait with bound or return retry response per contract |
| New key but same business intent already created quote | Do not create another reservation for the same pricing evaluation |
| Address changed then old key reused | Never return replayed response as a valid quote for the new address |

Replayed results may reflect historical records of an expired or invalidated quote. Callers must read current state or issue a new intent to recalculate; old responses do not automatically extend reservations.

In implementation, the successful replay path should be able to check authorization and retrieve the stored result before depending on a fresh geocoding call. That way, later resolver outages do not stop callers from confirming the outcome of a previously completed command.

Business constraints must outlive idempotency records: for example, one quote per tenant, checkout, and evaluated revision in this model, and one reservation per quote and relevant quota. Replacing a quote goes through explicit state transitions rather than merely inserting new quotes under new keys.

### 11.2. Regional quotas require atomic checks

Suppose a campaign has a separate budget for `ZONE_A`. Two checkouts can both pass a “80,000 VND remaining” check and both reserve 80,000 VND if merely reading then writing.

A conditional update pattern for held amounts, in unified currency units:

```sql
UPDATE promotion_region_budget
SET reserved_amount = reserved_amount + :discount_amount
WHERE tenant_id = :tenant_id
  AND promotion_id = :promotion_id
  AND quota_region_id = :quota_region_id
  AND currency = :currency
  AND :discount_amount > 0
  AND consumed_amount + reserved_amount + :discount_amount <= budget_limit;
```

Verify exactly one row was updated. Insert the uniquely identified reservation and update budget within the same transaction. If both campaign-wide and regional budgets exist, hold both using the same lock ordering and rollback rules.

If a point matches multiple regions, define a deterministic rule determining which quota bears the cost. Never charge two quotas for one offer or pick whichever quota has more money left simply because the query returned multiple rows.

### 11.3. Reservation lifecycle

```text
HELD → COMMITTED   on valid order confirmation
HELD → RELEASED    on address change, cancel, or quote replacement
HELD → EXPIRED     when hold window expires
```

Each state transition must be conditional on current state and adjust counters exactly once. Expiration jobs, cancel commands, and confirmation callbacks can race; losers must not release or consume the same funds again.

Idempotency does not replace per-customer benefit limits. If a campaign allows one use per person, that limit needs its own business lock on an appropriate identity. Addresses and IPs are not automatically unique identifiers of a person.

## 12. Caches, events, and cross-service consistency

### 12.1. Cache keys must include decision bases

Caching by `promotionCode` or `customerId` is usually insufficient, since one customer can ship to multiple regions. A geographic evaluation cache key may require:

```text
tenant
+ promotionConfigVersion + geoPolicyVersion
+ regionCatalogVersion + resolverVersion
+ fulfillmentMode + locationBasis
+ locationFingerprint + fulfillmentPlanVersion
```

If caching pricing decisions as well, also include inputs for items, quantities, customer, currency, and relevant pricing policy. A geographic evaluation cache does not prove budget remains or that the campaign has not been suspended.

TTLs bound staleness but do not replace checks at commitment time. CDN or UI caches may be used only within appropriate sharing scopes, avoiding returning one checkout's private result to another checkout.

### 12.2. Stale events must not restore old quotes

A sequence of changes may be:

```text
revision 21: Created quote for in-zone address.
revision 22: Changed address, invalidated quote.
```

A consumer receiving revision 21 after revision 22 must not mark the old quote valid again. Use `eventId` to deduplicate, revision to determine order, and reload authoritative state when needed data is missing.

When using an outbox, write checkout changes and outbox rows in the same transaction. Event delivery may repeat; consumers must tie local effects atomically to marking the event processed. External service effects continue to require idempotency or corresponding reconciliation.

### 12.3. Signed quote tokens still require state checks

If a quote travels via a signed token, the token should bind tenant, checkout, quoteId, revision, snapshot, policy versions, and expiration. Signatures only detect tampering within the signature design scope; old tokens can still be replayed.

The server must not ignore invalidated quotes, released reservations, or changed addresses merely because the token signature is still valid.

## 13. Geographic edge cases requiring explicit rules

### 13.1. Orders with multiple destinations

Under `ALL_DESTINATIONS_REQUIRED`, every relevant destination must qualify. In the `LOCAL15` example, one out-of-zone destination makes the order ineligible for the campaign.

If replaced by a policy discounting only eligible items, allocate item value, minimum spend thresholds, discount caps, and budgets using explicit rules. Out-of-zone portions must not be counted toward meeting the threshold to get discounts on in-zone portions if terms require the threshold over eligible items.

For example: an in-zone delivery group totals 300,000 VND and an out-of-zone group totals 200,000 VND. With a 400,000 VND threshold over eligible items, the 500,000 VND order total is insufficient for the in-zone group to qualify.

### 13.2. Store pickup and switching fulfillment mode

Pickup-based campaigns must derive the region from the server-managed store, verifying the store is in scope and active. Never use a home delivery address as the basis for a pickup order.

Switching from pickup to delivery or vice versa changes the evaluation basis. Require a new quote or the defined order-modification workflow, even when items and quantities are unchanged.

### 13.3. Freight forwarders, redirections, and intermediate hubs

A freight forwarder's warehouse sitting inside the zone does not prove the buyer resides in the zone. If the campaign only requires the first destination to be in-zone, enforce that exact rule. If it requires final destination or prohibits forwarding, verifiable data and processes are required; do not infer this from a single geocode lookup.

Carrier destination changes or customer redirection requests after order confirmation also belong in the model. If the system cannot control such changes, document those guarantee limits clearly rather than claiming the final receipt location is always verified.

### 13.4. Digital goods or services without a shipping address

Never invent a fake address solely to reuse physical-goods rules. Policy must pick an appropriate basis such as verified account or service delivery location, then define data quality and evaluation timing. UI locale, display currency, and IP do not automatically equate to residency.

## 14. Testing geographic scope abuse

This is a proposed test matrix for implementation, not a report that pseudocode or schemas in this lesson have been executed.

| Scenario | Action | Expected observation |
| --- | --- | --- |
| Valid region | Normalized address lies in allowed zone, not in excluded zone | Evaluates eligible and creates quote when other rules pass |
| Invalid region | Address definitely outside scope | No benefit granted |
| Insufficient granularity | Country only when policy requires granular zone | `INDETERMINATE`, not auto-allowed |
| Client-spoofed region | Send `region=ZONE_A`, `eligible=true` for out-of-zone address | Conclusion comes from server data, ignores client flags |
| IP differs from shipping address | Switch IP/VPN while keeping address unchanged | Does not alter outcome for delivery-based campaign |
| Wrong basis | Billing address in zone, shipping address out of zone | Does not substitute billing for shipping address |
| Contradictory postal code | Send postal code belonging elsewhere than country/division | Detected or set indeterminate per contract |
| Leading-zero postal codes | Normalize values with leading zeros or valid characters | Does not corrupt zone due to casting or arbitrary normalization |
| Boundary point | Test directly on polygon border | Matches published boundary rule |
| Overlapping regions | Point lies in both allowed and excluded zones | Exclusion wins per example policy |
| Invalid geometry | Invalid polygon configuration | Blocked before use, does not widen scope by default |
| Invalid coordinates | Swapped lat/lon, out-of-range, or wrong CRS | Not silently accepted as valid result |
| Resolver failure | Timeout, multiple candidates, or low quality | Does not fall back to global eligibility |
| Empty allowlist | Save RESTRICTED with empty include list | Invalid config cannot be activated |
| Cross-tenant | Reference another tenant's zone/store/checkout | Rejected, leaks no out-of-scope data |
| Someone else's address | Guess another account's `addressId` | Unauthorized usage prevented |
| Address change after quote | In-zone to out-of-zone before confirm | Old quote cannot confirm against new snapshot |
| Address book edit | Mutate same `addressId` after checkout took snapshot | Does not silently alter snapshot bound to quote |
| Mode switch | Pickup to delivery or vice versa | Invalidates old decision and recalculates on new basis |
| Multiple destinations | One destination in zone, one out of zone | Matches whole-order or eligible-slice policy |
| Concurrent changes | Two transactions changing address and creating/confirming quote | Does not bind old revision decision to new revision |
| Retry after lost response | Resend same key after commit | Same `quoteId`, no new reservation |
| Same key, different intent | Change revision or `promotionCode` | Key conflict |
| Two keys for same revision | Send two create-quote commands in parallel | Never creates two reservations for same business intent |
| Last regional quota | Two checkouts race for remaining regional budget | Total held and consumed does not exceed budget |
| Confirm vs. expiration race | Confirm callback races with expire-reservation job | Only one transition takes effect, counters stay accurate |
| Policy/map change | Version changes between preview and confirm | Obeys price-commitment policy, does not pick arbitrary version |
| Stale cache or event | Read stale cache or replay `QuoteCreated` after invalidation | Does not restore validity of old quote |
| Still-valid signed token | Replay token of cancelled or address-changed quote | Rejected at authoritative state check |
| Mid-transaction error | Inject failure after quote or reservation write | No partial success or orphaned budget holds |

For concurrency tests, use independent transactions/connections and barriers/latches to pin contention points. Never run a sequential loop of single requests and conclude race conditions were tested.

Beyond HTTP status, verify snapshot contents, revision, policy/catalog versions, quote state, reservation counts, quota counters, and outbox. Distinguish denial logs from audits confirming successful offer grants.

Some properties checkable across operation sequences:

```text
Every quote allowed to confirm:
    geographic outcome is ELIGIBLE
    snapshot and revision match checkout at confirmation point
    policy version satisfies effective/price-commitment contract
    required reservation remains valid

Every change to geographic basis before confirmation:
    prevents old quote from continuing to apply to new content

Every reservation:
    is committed or released exactly once per the state machine
```

## 15. Audit, observability, and key takeaways

### 15.1. Recording enough to explain decisions

Audits should link actor, tenant, checkout, quote, revision, location snapshot, program/policy/catalog versions, evaluation outcome, and reason code. Reason codes can include `OUTSIDE_ALLOWED_SCOPE`, `EXCLUDED_ZONE`, `LOCATION_UNRESOLVED`, `ADDRESS_CHANGED`, or `GEO_POLICY_VERSION_MISMATCH`.

Restrict read permissions on raw addresses and coordinates. Operational logs typically need only reference IDs and reason codes; detailed data stays in storage with appropriate access controls and retention periods. Never place full customer addresses into URLs, plaintext cache keys, or shared error logs.

Operational signals worth tracking include sudden spikes in `INDETERMINATE` rates, frequent resolver contradictions, address edits right after quoting, revision conflicts, abnormal retries, long-held quotas, and decision divergence across resolver versions. These signals assist investigation and do not by themselves prove user fraud.

### 15.2. Keeping policy, location, and transactions linked

Safe geographic scoping begins with identifying the exact **basis location** and **decision timestamp**. Shipping address, device location, store, and customer profile are distinct inputs requiring separate rules.

Benefit-granting decisions must bind to a specific transaction snapshot and policy version. When address, fulfillment mode, or item groups change, the system must recalculate or follow the defined order-modification workflow. Transactions, concurrency control, and idempotency prevent concurrent or retried requests from breaking those rules.

A region match is only one part of the decision. Final discount amounts must still be server-calculated and verified alongside campaign rules, object-level authorization, effective schedules, and corresponding quotas.
