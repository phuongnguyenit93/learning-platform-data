# Customer price visibility

## 1. Customer-visible prices are an authorization decision

In the **Pricing Rules** chapter, customer price visibility is deciding **who may view which type of price, belonging to which customer, for which product and context**. With contract prices, distributor prices, or negotiated prices, a number can be private data belonging to a customer account rather than a public attribute of the product.

Hypothetical example for the same product:

| Price data | Illustrative value | Who may view it |
| --- | ---: | --- |
| Public list price | 1,000,000 VND | Public catalog viewers |
| Customer A contract price | 850,000 VND | Users authorized to view prices in account A |
| Customer B contract price | 750,000 VND | Correspondingly authorized users in account B |
| Internal cost price | 600,000 VND | Internal roles permitted to view cost prices |

Customer A knowing a product code does not mean they may view B's price. An employee authorized to support orders also does not automatically have permission to view cost prices or every customer's full price list.

Business logic flaws commonly arise when the system:

- Lets the client pass `customerId`, `priceListId`, or `tier` and uses it directly to fetch prices.
- Sends all prices to the browser and merely hides unauthorized columns.
- Caches prices by product, causing a later customer to receive the previous customer's private price.
- Allows using another account's quote to place an order at a lower price.
- Displays a valid price when viewing without re-checking conditions at application time.

Within business logic security, this lesson must protect both **price confidentiality** and **integrity when using prices**. A price that has been viewed is not automatically authorized for placing orders in every situation.

## 2. Data classification and separating permission types

### 2.1. Not all price-related fields share the same publicity

| Data category | Examples | Risk if over-exposed |
| --- | --- | --- |
| Public prices | List price, published promotions | May be widely returnable per policy |
| Account-specific prices | Contract prices, distributor price lists | Leaks private commercial terms |
| Price eligibility conditions | Customer tier, discount rate, volume thresholds | Leaks negotiation info or enables price inference |
| Internal prices and policies | Cost price, profit margin, max discount | Leaks data outside customer needs |
| Drafts | Pending-approval prices, unpublished campaigns | Leaks plans or enables use of unapproved prices |
| Historical prices | Prices on old quotes, orders, documents | Wrong-customer access or misinterpretation of timing |

Contract names, price list IDs, or discount percentages can also be sensitive even if the response omits `unitPrice`. If the public list price is 1,000,000 VND and an API reveals B gets 25% off, a reader can already deduce the 750,000 VND price.

### 2.2. Viewing, applying, and editing permissions must be separate

| Action | Authorization question |
| --- | --- |
| `VIEW_CUSTOMER_PRICE` | May this person read prices for this account in this context? |
| `CREATE_CUSTOMER_QUOTE` | May this person create a quote for this purchasing subject? |
| `PLACE_ORDER` | May this person finalize a transaction under this quote and current conditions? |
| `APPROVE_PRICE_OVERRIDE` | Within what scope/limits may this person approve price exceptions? |
| `EDIT_PRICE_POLICY` | Who may change configurations or assign price lists? |
| `VIEW_INTERNAL_COST` | May this person read cost prices or profit margins? |

A buyer within an organization may view prices and submit requests without being authorized to approve orders. A sales representative may view prices in assigned customer catalogs without being allowed to change customer tiers to self-grant discounts.

Hiding order buttons or price columns is UI behavior. Corresponding permissions must be checked server-side for every object and every action.

## 3. View-permission decision model

A decision can be expressed as:

```text
CanViewPrice(actor, account, product, context, time)
  = actor is authenticated if required by policy
  AND actor may operate in the account's tenant
  AND actor holds a valid relationship/permission with the account
  AND product and store are within allowed scope
  AND price source is assigned to the exact account and context
  AND price version is permitted to be published at time
  AND returned fields fall within actor's read permissions
```

These are simultaneous conditions, not alternatives. Checking "logged in" or "same tenant" satisfies only part of the requirement. Within one tenant there may still be multiple purchasing accounts with separate contracts.

Context affecting prices may include store, sales channel, SKU/variant, quantity, currency, verified delivery zone, unit of measure, and timestamp. Use only dimensions actually defined by policy; each dimension needs an authoritative source or appropriate check.

### 3.1. Object-level authorization

The following request includes a client-chosen identifier:

```http
GET /accounts/account-B/products/product-17/price
```

The server must verify the actor has permission to view prices in `account-B`, not merely that they can call the `/price` endpoint. Random IDs or UUIDs do not replace authorization checks.

OWASP describes substituting IDs to access unauthorized objects as Broken Object Level Authorization. Checks must apply to the exact requested object and action. See [OWASP API1:2023 — Broken Object Level Authorization](https://github.com/OWASP/API-Security/blob/master/editions/2023/en/0xa1-broken-object-level-authorization.md).

In B2B models, checking `actor.userId == accountId` is often wrong: one person may represent multiple organizations, and one organization may have multiple buyers. Verify actual membership, delegation, or management scope.

### 3.2. Property-level authorization

Someone permitted to view a product may still be forbidden from seeing `contractPrice`, `costPrice`, `margin`, or other customers' pricing info. DTOs must reflect field-level permissions.

OWASP API3 addresses returning or allowing edits to properties the user is not authorized to access, recommending explicit selection of exposed fields rather than serializing whole objects. See [OWASP API3:2023 — Broken Object Property Level Authorization](https://github.com/OWASP/API-Security/blob/master/editions/2023/en/0xa3-broken-object-property-level-authorization.md).

### 3.3. Invariants to maintain

1. No prices or price-inferable data belonging to another subject appear in unauthorized responses, caches, errors, or export channels.
2. Price lists/customer tiers are selected from authoritative relationships, never self-declared by the caller.
3. All read paths enforce the same object and property policies.
4. Every price result remains bound to the right account, product, quantity, currency, and version.
5. Lack of permission or missing prices must never be implicitly represented as a price of 0.
6. Permission to apply a price is checked separately at steps with business effects.

## 4. Designing APIs to expose only authorized data

### 4.1. Client proposes context, server determines authorization

An account-scoped price-read API may accept:

```http
GET /accounts/account-A/products/product-17/price
    ?storeId=store-1&quantity=2&currency=VND
```

`accountId`, `storeId`, product, quantity, and currency are all untrusted inputs requiring validation. The server derives the actor from authenticated identity, verifies rights on account/store, and resolves entitled price lists and conditions.

Do not expose parameters like `tier=VIP`, `priceListId=contract-B`, or `includeInternalCost=true` to regular clients and treat them as approved settings. If an internal API supports selecting a price list, selection rights must be verified separately by scope and purpose.

Typical read flow:

```text
Authenticate identity and tenant scope
  → Verify actor may view prices for the chosen account
  → Validate product/store/quantity/currency context
  → Resolve published price source from authoritative configuration
  → Read/compute projection for the exact customer and version
  → Select fields permitted to be returned
  → Apply cache policy and return result
```

### 4.2. Responses with clear semantics

An illustrative response for line-item price, excluding shipping and downstream components:

```json
{
  "accountId": "account-A",
  "productId": "product-17",
  "quantity": 2,
  "status": "AVAILABLE",
  "price": {
    "amountMinor": "1700000",
    "currency": "VND",
    "unitScale": 0,
    "basis": "ITEMS_ONLY"
  },
  "priceVersion": "customer-price-v8",
  "validUntil": "2026-12-01T00:00:00Z"
}
```

The timestamp is illustrative of an active version, not a promise that all rights will be preserved until that date. Access and price usability still follow each step's policy.

The response must not include B's prices, full internal price tiers, cost price, profit margins, or customer tiering rationale unless those belong to the API contract. The `basis` field informs consumers whether this is merchandise-only or a complete payable total.

If the business does not publish a price, it can return a status like `REQUEST_QUOTE` for subjects otherwise authorized to view that information. If the caller lacks object permission, return an access-denied or not-found response per API policy without revealing prices or the existence of private contracts.

Never use `amountMinor="0"` for "unauthorized", "no price list", or "pricing service error". A valid free price must be an explicitly calculated and published result, not a fallback default for missing data.

### 4.3. Restrict data from source to output

Whenever possible, queries/repositories should read only the projection needed for the response within the verified scope. Loading all prices and filtering just before serialization increases the risk of excess data entering logs, caches, or error branches.

Filtering at the repository does not replace property-level authorization at the presentation layer. Conversely, a safe DTO cannot fix a query executed against the wrong account. Both layers need a consistent contract.

## 5. Java example: reading prices through an authorized scope

The Java 17 example below illustrates the boundary between authorization, price source, and published DTO. The interfaces are contracts to implement according to the system's membership/delegation model; no single ID comparison replaces full policy.

```java
import java.math.BigInteger;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

final class CustomerPriceReadService {
    record Actor(UUID actorId, UUID tenantId) {}

    record Query(
        UUID accountId, UUID storeId, UUID productId,
        int quantity, String currency
    ) {}

    record ReadScope(
        UUID tenantId, UUID accountId, UUID storeId,
        String assignmentVersion, String permissionVersion
    ) {}

    record PriceProjection(
        BigInteger amountMinor, String currency, int unitScale,
        String priceVersion, Instant validUntil
    ) {}

    record MoneyView(
        String amountMinor, String currency, int unitScale, String basis
    ) {}

    record PriceView(
        UUID accountId, UUID productId, int quantity, String status,
        MoneyView price, String priceVersion, Instant validUntil
    ) {}

    interface AccessPolicy {
        ReadScope requirePriceRead(Actor actor, Query query, Instant asOf);
    }

    interface PriceRepository {
        PriceProjection resolvePublished(
            ReadScope scope, UUID productId,
            int quantity, String currency, Instant asOf
        );
    }

    private final AccessPolicy access;
    private final PriceRepository prices;
    private final Clock clock;

    CustomerPriceReadService(
        AccessPolicy access, PriceRepository prices, Clock clock
    ) {
        this.access = Objects.requireNonNull(access);
        this.prices = Objects.requireNonNull(prices);
        this.clock = Objects.requireNonNull(clock);
    }

    PriceView read(Actor actor, Query query) {
        Objects.requireNonNull(actor);
        Objects.requireNonNull(query);
        Objects.requireNonNull(query.accountId());
        Objects.requireNonNull(query.storeId());
        Objects.requireNonNull(query.productId());
        if (query.quantity() < 1 || query.quantity() > 1000
                || query.currency() == null
                || !query.currency().matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("INVALID_PRICE_QUERY");
        }

        Instant asOf = clock.instant();
        ReadScope scope = access.requirePriceRead(actor, query, asOf);
        if (!scope.tenantId().equals(actor.tenantId())
                || !scope.accountId().equals(query.accountId())
                || !scope.storeId().equals(query.storeId())) {
            throw new IllegalStateException("INVALID_AUTHORIZED_SCOPE");
        }

        PriceProjection price = prices.resolvePublished(
            scope, query.productId(), query.quantity(), query.currency(), asOf
        );
        if (price == null) {
            throw new IllegalStateException("PRICE_UNAVAILABLE");
        }
        if (!query.currency().equals(price.currency())
                || price.amountMinor().signum() < 0
                || price.amountMinor().toString().length() > 30
                || price.unitScale() < 0 || price.unitScale() > 9
                || !price.validUntil().isAfter(asOf)) {
            throw new IllegalStateException("INVALID_PRICE_PROJECTION");
        }

        return new PriceView(
            scope.accountId(), query.productId(), query.quantity(), "AVAILABLE",
            new MoneyView(
                price.amountMinor().toString(), price.currency(),
                price.unitScale(), "ITEMS_ONLY"
            ),
            price.priceVersion(), price.validUntil()
        );
    }
}
```

Preconditions that must hold when applying this:

- `Actor` is built from authenticated identity and verified tenant context. Never bind this record directly from JSON or arbitrary headers.
- `requirePriceRead` checks active relationships, price-read permissions, store scope, and required conditions. It derives assignments from trusted sources.
- `resolvePublished` uses the entire scope to select a published and effective price. Never query by `productId` alone and take the first row in the table.
- Quantity, scale, and length limits are example choices. Production must align with product and monetary contracts.
- Projections contain neither cost prices nor other customers' prices. DTOs never serialize internal entities and never expose assignment/permission versions simply because they exist in the scope.
- Zero can be a valid free price; missing-data cases take a separate error branch rather than turning into 0.
- HTTP error mapping must uphold non-disclosure policies. `IllegalStateException` in the example is not a complete error response.

`ReadScope` is an internal type representing an authorization decision; having a record does not create a security boundary if other code lets clients construct scopes themselves. Other read paths must go through corresponding policies.

The example only returns a preview price for line items. It does not yet create a usable quote, hold promotional budgets, place an order, or ensure atomicity with a subsequent purchase.

## 6. Enforce policy across every access path

### 6.1. Queries must preserve full scope

A customer-specific price table may require a logical key covering tenant, account or assignment, store/channel, product, currency, unit of measure, quantity tier, and effective version. A query missing one dimension can return a row with a valid number belonging to another customer.

Do not resolve multiple matching prices using `LIMIT 1` or "lowest price" unless policy defines that. Explicit precedence is required across public, contract, campaign, and exception prices; conflicting data must be detected rather than accidentally picking the most favorable price.

If using database row-level security, configure connection session roles and scopes properly. It helps restrict rows, but does not automatically strip sensitive fields or check full price-application conditions. Services still need authorization and projection contracts.

### 6.2. Multi-account members and delegated users

Users may choose a purchasing account if they hold corresponding permissions, yet that choice is only a context proposal. The server must verify an active relationship with the selected account.

Support staff or sellers acting on behalf of customers need scoped delegation permissions. Audits should record both the real actor and the represented account/subject. Never replace the actor's entire identity with the customer's and lose track of who read or created a quote.

Product administration rights do not automatically include permission to view every customer contract. If privileged support or exception access exists, it needs a dedicated purpose, scope, and logging; never rely on a request-sent `isInternal=true` flag.

### 6.3. Lists, batches, and GraphQL

Endpoints fetching multiple products or multiple accounts must check every scope. One valid item in a request does not authorize the remaining items.

Depending on the API contract, one may fail the whole request or return partial results, but rejected items must not carry prices, contract IDs, or information distinguishing other customers. Total row counts, total sums, or sort rankings must also not inadvertently reflect filtered-out prices.

In GraphQL, resolvers for prices and sensitive fields need dedicated policies. Someone allowed to read `Product.name` is not automatically allowed to read `Product.customerPrices`. Aliases, nested queries, or DataLoaders must not drop each item's account/tenant; a loader caching only by product ID can return the wrong price.

Export APIs, mobile apps, and legacy endpoints are also publication paths. Fixing only one web screen leaves remaining read paths open.

## 7. Caches, CDNs, and account switching

### 7.1. Distinguish calculation caches from response caches

There are different cache types:

| Cache type | May contain | Safety conditions |
| --- | --- | --- |
| Internal data/rule cache | Published price lists, rule versions | Does not grant read permission; lookups preserve scope and validity |
| Calculation result cache | Price by assignment and full affecting context | Strictly identical context; never reused when conditions change |
| Customer response cache | Published price, account ID, and metadata | Bound to authorized viewer and permission checked before serving |

Two customers happening to get the same amount does not mean they may share a response. The body may contain account IDs, conditions, or private price sources; permissions still must be checked.

Cache keys must include every dimension determining the result, such as tenant, account/assignment, product, quantity tier, store/channel, currency, price version, and validity rules. If caching authorization decisions as well, handle permission versions, revocation, and clear acceptance windows.

Omitting one dimension can be a security bug: caching by `productId` leaks A's price into B's response; caching by `accountId` without store/currency can apply prices under wrong conditions.

### 7.2. HTTP caching requires active configuration

A private-price endpoint may choose a policy disallowing HTTP caching of responses:

```http
Cache-Control: private, no-store
```

Per RFC 9111, `private` forbids shared caches from storing the response when used in its unqualified form; `no-store` instructs caches not to store the response per the directive's rules. These headers do not replace authorization or guarantee copied data disappears. See [RFC 9111: Cache-Control response directives](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2).

If the product deliberately uses client-side private caching or a personalized CDN design, an appropriate isolation and revocation model is needed. Never enable `public`/`s-maxage` on responses containing private prices solely to reduce load. Cookie-based authentication also does not automatically make every CDN configuration safe.

`Vary` can distinguish representations by header, but does not verify a user's relationship to an account. `Vary: Accept-Language` does not isolate contract prices; a single cache key with multiple variants can still serve unauthorized data.

If using ETags/conditional requests, the origin must verify authorization before returning content or confirming reuse of a private copy. Never use the same validator for different-scoped representations and let clients reuse inappropriate bodies.

### 7.3. Application caches and frontend state

HTTP headers do not automatically clear query caches, local storage, service workers, or custom app caches. These components need identity/account-scoped policies and cleanup on logout or account switching.

A common race condition:

```text
+ User is viewing account A; price request for A has not returned yet
+ User switches to account B
+ Response for A's price arrives late
+ B's UI displays A's price if state is keyed only by productId
```

The frontend should tag requests and responses with current account/version context, discard stale responses, and update account labels, prices, currencies, and actions atomically. Canceling old requests helps, yet checking context upon receipt remains necessary.

Upon logout or permission loss, clear private data in application-controlled state per policy. This reduces wrong-data display on the client; the server must still re-check permissions on new requests. Knowledge already read and copied by an authorized user cannot be retroactively erased.

## 8. From view permission to price application permission

### 8.1. Reading a price does not grant an unlimited right to use it

A preview result may depend on quantity, store, currency, and time. Users must not hold that figure and apply it to another SKU, quantity, or account.

A quote may store:

```text
+ tenant / account / authorized subject
+ product, variant, quantity, and unit of measure
+ currency, amount, and meaningful components
+ price source, policy version, and applicability conditions
+ store/channel and relevant transaction conditions
+ expiration, status, and usage-count rules
```

Knowing `quoteId` does not automatically grant permission to read or use the quote. If sharing via bearer links exists, it must be an explicitly designed authorization mechanism with scope and expiration; never infer permission simply because a URL holds an unguessable UUID.

### 8.2. Order-finalization flow must re-verify invariants

A narrow order-creation API might accept:

```http
POST /accounts/account-A/orders
Idempotency-Key: order-command-key
Content-Type: application/json

{
  "quoteId": "quote-A-17",
  "expectedQuoteVersion": 3
}
```

The server does not take `unitPrice`, `tier`, `discountPercent`, or `approved=true` from the request to replace finalized data.

```text
+ Authenticate actor and account scope
+ BEGIN
+   Claim idempotency key or return old result after permission check
+   Lock/version-check quote and required source objects
+   Verify order-placement permission for account, not just price-view permission
+   Verify quote belongs to the authorized subject
+   Verify state, expiration, product, quantity, and currency
+   Verify contract/price conditions per policy at finalization
+   Verify approval or limits if required by business logic
+   Hold/consume capped entitlements atomically
+   Create order from accepted money snapshot
+   Write idempotency result and outbox if needed
+ COMMIT
```

Rules for quotes remaining valid after price list changes must be defined: honor the committed snapshot or require re-quoting/re-confirmation. Never silently use a different price from the confirmed content.

If policy requires immediate blocking when buying rights are revoked, the finalization decision must reference active permissions at an authoritative boundary. Storing only a `permissionVersion` inside the quote does not prevent races with revocation operations.

### 8.3. Idempotency and usage limits

Idempotency keys need scoping matching tenant/account/operation type and command fingerprint. Same key with a changed account or quote must be rejected, never returning another subject's order result.

Beyond request locking, constrain quote or entitlement usage counts per contract. A single-use quote must be consumed atomically; changing keys must not create another order. If a quote permits multiple uses, still enforce limits and conditions each time.

Viewing prices or reloading pages must not consume coupons, discount budgets, or quote usage counts. Those effects belong to defined business operations; read-audit logging must not be confused with executing a purchase.

Hiding prices from the UI is also insufficient to stop users from guessing and submitting low prices. The integrity guardrail is the server selecting valid prices and matching source objects at order creation.

## 9. Lifecycle of prices, permissions, and approvals

### 9.1. Publish only authorized versions

An illustrative price lifecycle:

```text
+DRAFT → IN_REVIEW → APPROVED → PUBLISHED → RETIRED
```

Roles permitted to view pending-approval prices may differ from buyers viewing published prices. Customer endpoints must not expose drafts via a parameter like `preview=true` without dedicated preview permissions.

Changes assigning price lists, making private prices public, upgrading customer tiers, or adding products to contracts all impact entitlements and commercial confidentiality. Edit permissions must be checked by exact scope; where approval applies, bind approvals to specific content/versions.

Do not protect only the amount column. An employee forbidden from editing prices who edits `customerTier=VIP` or assigns an account to a better price list can achieve the same discount effect.

### 9.2. Permission revocation and relationship changes

A membership can be suspended, expire, or be revoked while caches are warm. A contract may stop applying to new transactions while historical documents still need separate read policies.

Define clearly:

- Which permissions terminate for new requests and from what point in time.
- Under what conditions already-issued quotes remain usable.
- Whether pending export jobs may continue running or be downloaded.
- How authorization decision caches are invalidated or version-checked.
- Under which policy historical order/document reads are evaluated.

Reading permissions from a short-TTL cache still introduces lag. If revocation is promised at a strict boundary, use a sufficiently strong check/synchronization protocol at that boundary; never describe an eventually consistent mechanism as if permissions vanished immediately across all replicas.

Revocation blocks subsequent accesses per policy, without erasing knowledge previously received by an authorized user. Therefore minimize returned data from the outset while controlling export/copy channels provided by the system.

### 9.3. When pricing service or configuration is unavailable

Failing to obtain a reliable private pricing decision does not justify picking the lowest price, the previous customer's price, or 0.

If the product allows displaying public prices as a separate option, fetch them from an authorized public source and label their role clearly. Never masquerade them as the viewed account's contract price. Whether orders can be placed at public prices or require re-quoting must follow the price-application flow.

If exact permissions or price sources cannot be determined, stop exposing private portions and return an appropriate status/error. Availability must never be achieved by opening read access to other customers' data.

## 10. Leakage paths outside the main price response

### 10.1. HTML, hydration data, and public assets

Never send all prices in HTML and use CSS/JavaScript to hide private columns. Recipients can inspect page source, hydration state, network responses, or JavaScript variables.

With server-side rendering, data used to render the page must also be an authorized projection. Page caches or bootstrap payloads must preserve corresponding context. Never embed real contract price lists in frontend bundles or publicly served sample data.

Search-engine structured data, social preview tags, and product feeds should contain only publicly releasable data. `robots.txt` or `noindex` may affect discovery/indexing, but are not access controls for private prices.

### 10.2. Search, filtering, sorting, and statistics

Systems can leak prices indirectly without returning them directly via queries such as:

```text
+ Does the product cost less than 800,000 for account B?
+ Sort all customers by discount rate and return names/IDs
+ Compute min/max contract price across unreadable accounts
+ Return the count of customers in a narrow price range
```

Filters, sort orders, and aggregations are also data outputs. Restrict the evaluated dataset or enforce dedicated aggregate-disclosure policies. Never merely strip the `price` field after using secret prices to rank the response.

Blocking bulk probing, rate limiting, and behavior monitoring can assist, yet proper authorization per request remains the primary requirement. Rate limits do not legitimize leaking B's price to A once.

### 10.3. Exports and downloadable files

Export jobs must bind the actor, account scope, field set, and permission conditions. Enforce checks at job creation, execution, and file download; never run with a broad-privilege service account that drops the requester's scope.

Output files must reside behind access controls or defined time-bounded sharing mechanisms. A download URL with an unguessable ID does not solve permission revocation. Multi-customer files or files with internal fields may only be generated for correspondingly authorized subjects.

### 10.4. Errors, logs, and analytics data

Rejection errors must not include messages like "Contract B price is 750,000 but you may only use 850,000." Error codes, paths, and trace details should also avoid leaking full private pricing conditions.

Do not dump full price entities into debug logs or error trackers. Analytics, session replay, and support tooling must be treated as publication channels with separate audiences; send only necessary fields with appropriate masking/limits.

Business audits may record actor, account, action, outcome, permission/price versions, and decision source for investigation. Sensitive values should be stored only where access controls and retention are appropriate, not repeated by default in every access log.

## 11. Testing abuse scenarios

### 11.1. Authorization and read-path matrix

| Scenario | Result to prove |
| --- | --- |
| Guest views product with public price | Receives only public data per policy |
| User lacks price permission but may view catalog | Receives no private amounts; never uses 0 as placeholder |
| Customer A swaps account ID to B in same tenant | Cannot view B's prices or contract terms |
| Swaps tenant or store to another scope | Rejected by object-level authorization |
| Uses another customer's quote/price list UUID | Cannot read or use merely by knowing the ID |
| Injects `tier=VIP`, `includeCost=true`, or another assignment | Does not alter exposed scope or price source |
| Authorized delegate within valid scope | Receives right data; audit keeps real actor and represented account |
| Delegation permission expires or is revoked | New requests handled under current permission policy |
| Permitted to view prices but not place orders | Views projection, cannot bypass order-creation permission |
| Draft/pending price or unstarted campaign | Does not appear on regular customer endpoints |
| Permitted to view selling price only | Response lacks cost, margin, other customer lists, or inferable conditions |
| Batch mixes permitted and unauthorized items | No data leaked for rejected items via body, totals, counts, or errors |
| GraphQL aliases, nested resolvers, or cached DataLoader | Every price preserves exact scope; no extra properties returned |
| Legacy endpoints, mobile, or exports | Enforce corresponding read policies consistently |
| Cache warmed by A then B reads same product | B does not receive A's private prices or metadata |
| Price or permission cache expires while new requests arrive | Never reuses decisions outside validity policy |
| Conditional request with ETag from another account | Validator does not enable unauthorized reuse of private body |
| Logout/account switch while old response is in flight | Old price never displayed in new account context |
| Inspect HTML, hydration state, JSON-LD, scripts, or feeds | No private data hidden solely by UI |
| Search/sort/filter by unreadable prices | Cannot infer secret prices from results |
| Pricing service fails or no valid assignment | Never falls back to 0 or prior customer's price |
| Validly configured free price | Clearly distinguished from missing price/lack of permission |
| Swaps SKU, quantity, or currency after viewing price | Cannot apply old price outside finalized conditions |
| Uses A's quote to create an order for account B | Rejected; no wrong order or monetary effect |
| Changes price/conditions after approval | Requires versioning and proper confirmation/approval workflow |
| Two attempts to consume single-use quote, different keys | Only one accepted per business constraint |
| Retry after order commit with lost response | Returns old result after permission check, creates no extra order |
| Repeated price previews/reloads | Does not consume quotas/coupons or place orders |
| Export created before losing permission, downloaded afterward | Outcome matches permission policy at defined stages |
| Reading historical documents when new sales contract expires | Evaluated under historical policy, does not open all current prices |

Tests must observe raw responses and side effects, not merely what is visible in the UI. For property-overexposure flaws, a frontend test that does not see a cost column may still miss `costPrice` in JSON.

Cache tests should run both subjects in both warm-up orders and across different currency/store/quantity contexts. Account-switch tests must force out-of-order responses. Permission-revocation or quote-consumption races require synchronization points and corresponding DB mechanisms.

### 11.2. Properties to preserve

In a model with independent customer price lists, one can verify:

```text
+ Changing B's private price does not alter A's response
+ when A is authorized to read and A's conditions stay unchanged.
+
+ Without permission to read a field, that field and equivalent data
+ do not appear via serializer, errors, exports, or unauthorized stats.
+
+ Same product with different accounts does not by default share responses.
+
+ Permission to view prices does not create permission to edit or order.
+
+ Replaying a command does not create additional entitlement uses or orders.
```

Do not rely solely on a denylist of fields like `costPrice`: renaming to `baseCost` can still leak the same data. Define an allow-listed field schema and verify provenance/semantics of every sensitive field.

For access denials, verify that no amounts, contract IDs, or unnecessary distinguishing details appear in bodies and headers. Inference via counts, error codes, and processing timing may be evaluated per sensitivity level, without claiming that a "uniform 404" eliminates every inference channel.

## 12. Designs to re-examine

| Red flag | Risk | Remediation |
| --- | --- | --- |
| Price is a field always attached to the Product entity | Every product API may over-expose private prices | Projection by subject, purpose, and property permissions |
| Client chooses customer tier or price list directly | Self-selects better prices or reads other contracts | Server derives assignment from verified relationships |
| Checks only same tenant | Leaks prices across accounts in large organizations | Check authorization by account and action |
| Loads all prices then hides via CSS | Data already reached unauthorized recipients | Never expose data outside permitted projections |
| Caches by product ID | Serves prior customer's price to next customer | Key caches by full context and scope |
| Failed price returned as 0 | Interpreted as free and may create wrong orders | Separate statuses/errors for missing price and missing permission |
| View permission allows using any quote | Uses another customer's or different-condition price | Authorize application and bind quotes at finalization |
| Regular API safe, but export uses full-privilege service account | Leaks data via downloadable files | Propagate and check requester scope end-to-end |
| Edits customer tier outside price controls | Alters prices indirectly without touching amounts | Protect all data granting price entitlements |
| Price list approved, but assignments edited arbitrarily | Valid prices granted to wrong subjects | Approval and edit permissions for assignment content/scope |

A customer price visibility mechanism meets requirements when it can explain **who is viewing, which account they represent, which fields they may see, which price sources they may use, and which conditions still require verification at order placement**. Those decisions must hold across queries, serializers, caches, and every data-publishing channel.
