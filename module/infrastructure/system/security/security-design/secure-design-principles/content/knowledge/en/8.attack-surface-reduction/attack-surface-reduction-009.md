# Measuring Exposed Components by Boundary

## 1. Goal: Measure Exactly What Is Exposed Across Trust Boundaries

The **attack surface** is the set of points where an actor can interact with a system and create security risk: network interfaces, APIs, admin functions, data flows, accounts, integrations, file handlers, queues, and exploitable dependencies. In the **Attack Surface Reduction** chapter, **measuring exposed components by boundary** means identifying **which components accept requests or data crossing a trust boundary**, recording evidence of exposure scope, tracking changes, and finding ways to remove unnecessary access paths.

This belongs to the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module: applying secure design principles including **least privilege, secure defaults, defense in depth, and fail-secure error handling**. A useful measurement must help the team **identify trust boundaries, shrink the attack surface, and evaluate architectural decisions before deployment**.

An **exposed component** in this lesson is a deployed component or capability that has **at least one entry point** reachable by an actor on the less-trusted side of a boundary via an existing interaction path. "Reachable" can mean network connection, API request, event publication, file upload, or passing data through an intermediary gateway. It does not automatically mean "exploitable," "vulnerable," or "unauthenticated."

After this lesson, learners can:

1. Draw trust boundaries and distinguish source actor types and data paths crossing boundaries.
2. Build inventories of components, entry points, and reachability evidence per boundary.
3. Define metrics counting exposed components, entry points, and inventory coverage without double-counting or conflating counts with risk.
4. Distinguish **direct reachability**, **mediated reachability**, and **untrusted-input propagation into internal components**.
5. Evaluate attack surface reduction before and after config, policy, or architecture changes.
6. Write test criteria and architecture decision records grounded in measurable evidence.

## 2. What Is a Boundary and Why Count Per Boundary?

A **trust boundary** is where requests, data, or execution authority pass between two zones carrying different trust assumptions. The far side typically faces different threats or holds different controls. Examples:

| Boundary | Less-Trusted Side | Protected Side | Receiving Component Examples |
| --- | --- | --- | --- |
| B1: Internet → Edge | Browsers, clients, partners over the Internet | WAF, gateway, public services | Public API, website, webhook |
| B2: Edge → Private service | Requests from edge or client payloads | Services inside private app network | Order service, payment worker |
| B3: Private service → Data | App workloads that could bug out or be compromised | Data stores, queues, secret stores | DB, message broker, secret manager |
| B4: Management → Production | Admin workstations, CI/CD, or ops accounts | Production control plane | Admin API, deployment controller |
| B5: External partner → Integration | Partner-controlled webhooks or data | Integration handlers | Webhook receiver, import worker |

These boundaries are **illustrative examples**; not every system has exactly five layers. Define boundaries according to real architecture, identity types, network paths, and protective responsibilities. One service can touch **multiple boundaries**; therefore count per boundary before summarizing.

**The same component may be allowed from the management zone while disallowed directly from the Internet.** Moving an admin console off the public path onto a strongly authenticated management network lowers exposed components at B1, while B4 still holds an entry point. This result is meaningful; never claim the attack surface was "completely eliminated."

### End-to-End Scenario Diagram: Order Platform

Suppose a system includes a website, order API, webhook endpoint, admin console, business services, and data stores. Before improvement, the admin console was accidentally configured to be directly reachable from the Internet.

~~~mermaid
flowchart LR
    I[Internet / third party] -->|B1| WEB[Web frontend]
    I -->|B1| API[Public orders API]
    I -->|B1| WH[Payment webhook]
    I -->|B1: unnecessary| ADM[Ops console]
    API -->|B2| ORD[Order service]
    WH -->|B2| PAY[Payment worker]
    ADM -->|B2: admin path| CFG[Config service]
    ORD -->|B3| DB[(Orders DB)]
    ORD -->|B3| Q[(Event queue)]
    PAY -->|B3| DB
    CFG -->|B3| SEC[(Secret manager)]
~~~

In the diagram, a customer's **GET /orders/{id}** travels Internet → API → order service → DB. Each boundary has its **own control points**. You cannot measure only the Internet edge and assume the entire interior path is safe.

A "private" zone is never automatically unconditionally trusted. A compromised service can call the DB; external payloads can be forwarded by webhooks into the payment worker. Therefore **task- and resource-level authorization**, default deny, and defense in depth remain required at inner boundaries.

## 3. Distinguishing Components, Entry Points, Flows, and Resources

Without consistent counting units, numbers fluctuate based on DNS naming or how teams split microservices rather than reflecting real security changes.

| Concept | Unit Example | How Can It Affect Counts? |
| --- | --- | --- |
| **Component** | Public orders API, admin console, orders DB | One component can have many endpoints yet counts as one component |
| **Entry point** | HTTP method + route pair, protocol port, message topic, import function | One component can have multiple entry points |
| **Exposure path** | Internet → gateway → API; workstation → VPN → admin API | One entry point can have multiple reachability paths |
| **Trust boundary** | Internet → Edge, Service → Data | Same component may appear across multiple boundaries |
| **Principal/actor class** | Anonymous user, authenticated customer, partner, operator, workload | Scope can differ by source class |
| **Resource/asset** | Orders, personal data, secret keys | One entry point can affect multiple assets |
| **Control** | Authn, authz, mTLS, firewall, rate limit, validation | Controls restrict access without necessarily erasing the entry point |

One hostname can resolve to many instances; multiple hostnames can point to the same gateway. A single component can scale to hundreds of replicas. **Do not count replicas or hostnames as new components** when measuring distinct interactive architectural components; record replica counts and hostnames as attributes instead.

Conversely, if two independent services sit behind one gateway handling separate routes, they may count as **two distinct components** if the structural map defines them that way. Identification rules must stay explicit and stable across measurement periods.

### Three Exposure Types to Report Separately

1. **Direct reachability:** Actor has a connection path to the component's listener or endpoint across the boundary, e.g., an admin port open to the Internet.
2. **Mediated reachability:** Actor traverses a legitimate intermediary like a gateway or API; requests still reach the downstream component, though it has no dedicated public listener.
3. **Untrusted-input propagation:** Actor cannot connect directly to the component, yet actor-controlled data passes through gateways, queues, or workers and is processed by it.

When measuring components **directly exposed to the Internet**, do not casually mark an inner DB "Internet reachable" just because the API queries it. However, the DB sits on the **Internet-input impact path** and is exposed across B3 to app workloads. Labeling exposure types avoids double-counting without hiding propagation risks.

**Authentication does not erase exposed status.** A public admin page requiring MFA still accepts Internet connections—it simply has stronger controls. Only changing reachability (e.g., removing the public route) lets you say the component is no longer directly exposed at B1.

## 4. Defining Repeatable and Verifiable Metrics

Suppose we examine a time window $T$ and a boundary $b$ against a normalized component catalog $C$. Define:

- **E(b,T):** Count of unique components with at least one entry point **reachable across $b$** during $T$; record source actor class and direct/mediated type.
- **P(b,T):** Count of unique **component–entry point** pairs across $b$; for HTTP, this can be component + method + normalized route.
- **F(b,T):** Count of defined **source-zone to target-component flows**, useful to distinguish one entry point reachable by multiple actor types.
- **U(b,T):** Count of components showing exposure signs yet **lacking verified owner, scope, or controls**; track separately as unmanaged exposure.

In set notation:

~~~text
Exposed(b,T) =
  { c in C | there exists entry point e of c,
    with evidence e is reachable across boundary b in T }

E(b,T) = cardinality of distinct elements in Exposed(b,T)

EntryPairs(b,T) =
  { (c,e) | e is an exposed entry point of component c across b }

P(b,T) = cardinality of distinct pairs in EntryPairs(b,T)

Delta_E = E_after - E_before
Reduction_E_percent =
  100 * (E_before - E_after) / E_before   if E_before > 0
~~~

**If E_before is 0**, percentage reduction is undefined; report "N/A" and state absolute counts. Never use percentages to mask tiny sample sizes or mid-measurement changes in component definitions.

Every record should include **exposure_type**: `direct`, `mediated`, or `propagated-input`. Present `E_direct`, `E_mediated`, and untrusted data flow counts separately; avoid summing dissimilar types into an ambiguous total.

### Why Is E Insufficient to Conclude About Risk?

Two systems both have $E(B1) = 3$, yet carry very different risk: one exposes a docs site, a limited read-only public API, and a verified webhook; the other exposes an admin console, a bulk data export API, and a debug endpoint. **Component counts do not reflect sensitivity, privilege strength, or control effectiveness.**

To prioritize remediation, record qualitative attributes:

| Attribute | Classification Hints | Why Helpful? |
| --- | --- | --- |
| Asset sensitivity | Public / internal / sensitive / highly sensitive | Distinguishes breach impact |
| Impact capability | Read-only / data write / admin / policy edit | Shows entry point power |
| Actor class | Anonymous / partner / logged-in user / operator / workload | Identifies who has opportunity to interact |
| Permission controls | No auth by design / authn / resource authz / step-up | Clarifies access restriction level |
| Blast radius | Single service / multi-tenant / platform-wide | Potential impact scope |
| Owner & lifecycle state | Owned / unowned / temporary / retired | Manageability and remediation readiness |
| Reachability evidence | Verified / inferred from config / unverified | Measurement quality |

Teams can build an internal **risk-weighted exposure score** using transparent weights, provided it is explicitly labeled a **team-defined prioritization heuristic** rather than an absolute risk standard. Assess exploitability, defensive controls, threats, and impact separately. Never declare safety solely because exposed component counts fell.

## 5. Building an Exposed Component Inventory by Boundary

The inventory should contain **one record per component–boundary–exposure path/scope**, retaining an entry point list for drill-down. In multi-tenant and multi-zone environments, split further by environment, zone, source, or actor class if needed.

| Inventory Field | Illustrative Example | Why Needed? |
| --- | --- | --- |
| inventory_time, environment | 2026-12-03, production | Anchors data to time and environment |
| component_id, owner | orders-api, team-orders | Stable ID and accountable owner |
| source_zone → target_zone | Internet → Edge | Defines boundary |
| exposure_type | direct or mediated | Avoids conflating direct access with mediated flows |
| entry_point | POST /orders | Counts and tests specific entry point |
| protocol, listener, route | HTTPS 443, gateway route | Path evidence |
| actor_class | Anonymous, customer, partner | Who can send requests to entry point |
| trust_controls | TLS, authn, resource authz, webhook signature | Current protective layers |
| allowed_purpose | Create customer order | Why this path exists |
| asset, impact | Orders, customer info | Impact assessment |
| observed_evidence | IaC, gateway config, access logs, reachability test | Auditable proof |
| validation_state | verified / unresolved / retired | Separates facts from assumptions |
| lifecycle/expiry | permanent / temporary until date X | Retires forgotten temporary paths |
| planned_action | keep, restrict, relocate, or remove | Links measurement to action |

**Define identification rules before measuring:** normalize hostname casing where appropriate, route parameters like `/orders/{id}`, HTTP methods, and cross-gateway overlaps. Two DNS aliases do not create two components. Conversely, **GET** and **DELETE** on the same route are two distinct action points with very different risk profiles.

### Evidence Sources to Combine

1. **Design/IaC:** Flow diagrams, service catalogs, load balancers, firewalls, security groups, ingress routes, service mesh, broker topics, and IAM policies.
2. **Deployment state:** Live listeners, published services, API gateway routes, DNS/TLS, active cloud resources, environment-specific configs.
3. **Observed data:** Sanitized access logs, network connections, flow logs, metrics, job/webhook records, admin access traces.
4. **Authorized verification:** Tests from the corresponding actor/zone verifying reachability, authn/authz, methods, and error responses.
5. **Owner catalog:** Business justification, assets, accountable owners, and exception expiry dates.

**Zero access logs does not prove an endpoint is unexposed**; it might simply have no traffic or missing logs. Likewise, a route in IaC that has not been deployed does not prove it is currently reachable. Reconcile multiple sources and tag evidence state.

Restrict verification to systems you own or are authorized to test; favor config audits and non-destructive tests. If a zone cannot be probed, mark it **unverified** rather than assuming zero exposure.

## 6. Before-and-After Measurement Example for Attack Surface Reduction

Assume four components initially accept Internet connections across B1. For simplicity, each **HTTP method + normalized route** counts as one entry point, with website routes counted as one aggregate entry point. Data below is an **educational example**, not live scan output.

| Component at B1: Internet → Edge | Illustrative Entry Points | Entry Point Count | Initial Status |
| --- | --- | ---: | --- |
| Web frontend | GET / | 1 | Needs to be public |
| Public orders API | GET /orders/{id}, POST /orders, POST /orders/{id}/cancel | 3 | Needs public access via API gateway & authz |
| Payment webhook | POST /payment/events | 1 | Needs partner events, must verify source |
| Ops console | GET /admin, POST /admin/restart | 2 | Unnecessarily Internet-exposed |
| **Total** | | **7** | **4 components directly reachable via B1** |

At baseline:

~~~text
E_direct(B1, before) = 4
P_direct(B1, before) = 1 + 3 + 1 + 2 = 7
~~~

After review, operations **completely removes public paths** to Ops console, shifts access onto the management network via B4 under approved conditions, and confirms the Internet can no longer reach admin listeners or routes.

~~~text
E_direct(B1, after) = 3
P_direct(B1, after) = 1 + 3 + 1 = 5
Delta_E = 3 - 4 = -1 component
Reduction_E_percent = 100 * (4 - 3) / 4 = 25%
Delta_P = 5 - 7 = -2 entry points
~~~

**Components directly exposed to the Internet dropped 25%** within this B1 definition and sample. This is **not** a claim that overall system risk dropped exactly 25%: one admin component can outweigh multiple public-read components. After relocation, Ops console still requires evaluation at **B4: Management → Production**.

### Distinguishing Outcomes Across Boundaries

| Boundary | E Before | E After | Interpretation |
| --- | ---: | ---: | --- |
| B1 Internet → Edge, direct | 4 | 3 | Removed console from Internet, kept three needed public functions |
| B2 Public edge → Private service | 3 | 2 | Path from public console to config service left edge zone; only order service and payment worker remain |
| B3 Private service → Data | 3 | 3 | Orders DB, Event queue, Secret manager remain on data side; need separate workload rights |
| B4 Management → Production | Per management map | Per management map | Console moved onto protected admin path; must measure independently |

**Note:** B2 fell under the definition "public edge → private service." Since admin traffic now crosses an internal management network, the path to config service still exists at another boundary. Never merge boundaries and claim admin paths or dependencies were eliminated.

### A Change That Reduces P Without Reducing E

If Public orders API deletes **POST /orders/{id}/cancel** while keeping the other two routes, $P_{\text{direct}}(B1)$ drops by one while $E_{\text{direct}}(B1)$ stays unchanged because **the API remains exposed**. Both metrics capture different improvements; tracking only $E$ hides the value of removing dangerous methods.

## 7. Repeatable Measurement Process

To make before/after comparisons meaningful, execute within a **consistent measurement window**.

1. **Lock scope:** Environment, addresses/zones, trust boundaries, actor classes, component definition, direct/mediated rules, and timestamp.
2. **Map architecture:** List entry points, target components, data flows, data stores, and admin paths; mark mandatory controls.
3. **Build candidate inventory:** Merge IaC, runtime config, API gateway, service catalog, DNS, IAM, logs, and owner info; normalize IDs.
4. **Verify reachability:** Use config evidence and authorized tests from each boundary's source side; separate reachable from blocked and unverified.
5. **Attach attributes:** Purpose, assets, sensitivity, actors, authn/authz, owner, lifecycle, and exceptions.
6. **Count sets:** $E$ for unique components, $P$ for entry pairs, $F$ for flows, $U$ for unverified; split direct/mediated.
7. **Prioritize action:** Identify unneeded or over-privileged paths; choose disable, narrow, isolate, or shift boundary.
8. **Test post-change:** Verify unintended paths are unreachable or non-executable while legitimate flows still work.
9. **Archive baseline and evidence:** Version, timestamp, data sources, test outcomes, accountable owners, approved changes, and residual risks.

**Coverage gaps or shifting counting rules mid-stream** introduce severe bias. For example, measuring only IPv4 first and adding IPv6 and remote management next time can make exposure counts rise simply from better measurement rather than architectural regression. Document coverage changes and re-baseline when needed.

### Sample Measurement Data Structure (Illustrative)

~~~yaml
measurement:
  environment: production
  boundary_id: B1-internet-edge
  source_zone: internet
  target_zone: edge
  window: snapshot-2026-12-03
  exposure_type: direct
  counting_rule: distinct_component_id
  total_components: 4
  exposed_entry_pairs: 7
  unresolved_components: 0
components:
  - component_id: public-orders-api
    owner: team-orders
    reachable: true
    actor_classes: [anonymous, authenticated_customer]
    entry_points:
      - "GET /orders/{id}"
      - "POST /orders"
      - "POST /orders/{id}/cancel"
    evidence: [gateway-route, runtime-listener, authorized-reachability-test]
    purpose: customer-order-operations
    decision: keep-with-controls
  - component_id: ops-console
    owner: team-operations
    reachable: true
    entry_points: ["GET /admin", "POST /admin/restart"]
    evidence: [load-balancer-route, authorized-reachability-test]
    purpose: operations-only
    decision: remove-public-route
~~~

This YAML shows only **two of the four components** to illustrate schema; totals in `measurement` reflect the full earlier table. In real measurement tools, totals must compute automatically from **the complete list**, avoiding manual totals drifting from detailed records.

## 8. Multi-Dimensional Measurement: Who Reaches It, How, and What Is Affected?

Counting exposed components without recording **actor class** invites wrong conclusions. An endpoint reachable only by workloads holding valid mTLS identities differs starkly from one accepting anonymous Internet requests. Both cross a boundary, yet **reachable sources and required controls differ**.

Build a matrix:

| Component | Internet anonymous | Internet authenticated | Verified partner | Internal workload | Admin operator |
| --- | --- | --- | --- | --- | --- |
| Public website | Reachable, public content only | Reachable | No special privileges | Per design | Managed via separate channel |
| Orders API | Reaches endpoint; protected actions require auth | Acts only on authorized orders | No default privileges | Calls via scoped service identity | No wildcard permissions |
| Payment webhook | Reaches listener yet processes only verified events | Grants no customer rights | Allows valid source/signature events | Worker performs further business checks | Monitoring and scoped config only |
| Ops console post-fix | No public connection path | No public connection path | No public connection path | Approved internal paths only | Accessed via controlled management boundary |
| Orders DB | No direct Internet listener | No direct Internet listener | No direct path | Workloads with proper DB rights only | Controlled data-admin path |

In this matrix, **reachable** describes whether requests reach the entry point, while **authorized** describes whether actions are permitted. Test both: an endpoint returning `401` proves *reachability* yet not data disclosure; a public `200` can be valid if content was intentionally classified public.

**Indirect paths matter too:** outsiders submit fields into Orders API, which travel through queues to a worker. The worker lacks a direct Internet listener yet still receives **externally controlled data**. Input risks, deserialization, integrity checks, and action rights must be evaluated at the worker's boundary. Reports should therefore track a **data-origin boundary** column alongside reachability.

### Categorizing Exposure by Impact

A simple taxonomy:

- **No access path:** Source side of boundary cannot reach entry point per verified config and network paths.
- **Reachable, no execution rights:** Listener or route accepts requests yet PEP rejects operations lacking identity/permissions.
- **Reachable with permitted function:** E.g., customer reads own order after authentication and authorization.
- **Reachable with excessive unintended privileges:** E.g., public debug or admin API outside approved scope.
- **Insufficient evidence:** Untested or conflicting source data.

Never lump the last category into "not exposed." Assign an owner to verify with a deadline, especially for sensitive assets.

## 9. Attack Surface Reduction Patterns by Boundary

Once you know which components are exposed and why, pick suitable mitigations. **Cutting counts** is one option, yet **narrowing capabilities, actor classes, and permission scopes** is equally valuable when components must remain.

| Finding | Architectural Change | Impacted Metric | Verification |
| --- | --- | --- | --- |
| Admin console direct from Internet | Remove public route/listener, place in strongly authenticated admin zone | `E_direct` and `P_direct` at B1 decrease | Internet tests fail to reach console; valid admin path still works |
| Test API still published | Remove deployment/ingress and routes | `E` or `P` drops depending on other endpoints | Runtime routes, listeners, and real paths gone |
| Public API exposes too many methods | Keep only needed business methods, deny undeclared methods | `P` drops, `E` may stay unchanged | Unneeded DELETE/PUT blocked; valid routes still work |
| DB directly exposed to user network | Remove public listener, restrict to private data zone | `E_direct` on user boundary drops | Check listeners and network rules from permitted/unpermitted sources |
| Webhook accepts any event type | Restrict event types, verify signatures and idempotency | Processing scope shrinks, `E` unchanged | Forged, unsigned, or off-list events change no state |
| Cloud role grants wildcard rights | Narrow policy by resource and action | Effective scope/privilege drops, network `E` unchanged | Test least privilege and revoked permissions |
| Shared service account across workloads | Split identities per workload, revoke excess keys | Lateral privilege and impact paths shrink | Legacy workloads cannot reuse out-of-scope keys/roles |
| Import worker reads from any source | Accept only approved topics, buckets, file types, sources | `F` or untrusted data scope shrinks | Messages from unknown sources are rejected |
| Campaign support feature | Set expiry, owner, and removal date | Exposure hours and stale entry points drop | Auto-closes or revoked on expiry with evidence |

**Secure defaults:** New routes or methods do not auto-publish; new workloads do not inherit full DB rights. **Least privilege:** Even exposed components perform only needed tasks. **Defense in depth:** A gateway mistake cannot leak data if the API checks resource permissions and the DB enforces scoped rights. **Fail secure:** When policies, keys, or protective configs are missing, sensitive flows halt.

### Shifting Boundaries Does Not Erase Risk

In the Ops console example, moving onto a management network shrinks Internet exposure, yet still requires assessing:

1. Who can enter the management network and use the console?
2. Can it be reached from an overly broad VPN or unneeded workloads?
3. Does the console enforce action-level authorization and auditing?
4. If an operator account or workstation is compromised, what stops sensitive changes?
5. If the management path fails, could an emergency mechanism become a permanent public port?

That is why **boundary-level reporting** conveys real improvement better than a single system-wide exposure total.

## 10. Common Measurement Biases

| Bias | Example | How to Avoid |
| --- | --- | --- |
| Counting hostnames as components | Two DNS aliases pointing to Orders API | Use stable `component_id`; store aliases separately |
| Counting every replica | 20 API replicas counted as 20 components | Count replicas only if measuring per-instance exposure |
| Counting only network ports | One HTTPS port serving many sensitive routes | Measure both components and method + route |
| Looking only at route paths | GET and DELETE on same path counted as one | Normalize method + route pairs |
| Skipping IPv6 or other zones | IPv4 blocked while IPv6 stays open | Define source scope, protocols, and all deployed stacks |
| Relying only on design diagrams | Debug route enabled at runtime | Reconcile live state against IaC |
| Relying only on traffic logs | Rarely used endpoint has zero log lines | Check routes and reachability; treat "unobserved" as limited evidence |
| Confusing 401/403 with unreachable | API receives requests, then denies them | Separate reachability from authorization |
| Marking all DBs Internet-exposed | DB accepts connections only from services | Report propagated input and service → data boundary, not false direct Internet |
| Ignoring queue data paths | Worker lacks an Internet listener | Map data origins and multi-boundary flows |
| Measuring staging and assuming production | Network policies differ | Tag environment and verify target environment |
| Changing component definitions mid-stream | Splitting microservices raises `E` despite identical functions | Log model changes, evaluate via entry points, and re-baseline |
| Counting only owned assets | Shadow service with no owner skipped | Track in unresolved, investigate origin and ownership |
| Relying on one-off checks | Firewall or gateway changes post-measurement | Combine snapshots, drift detection, and event-driven re-measurement |

**Metrics with partial coverage must carry caveats.** Verification rate over *known candidates* can be computed as:

~~~text
Known_candidate_verification_rate =
    verified_candidate_count / all_known_candidate_count * 100%
    (if all_known_candidate_count > 0)
~~~

This is the **verification rate of the known catalog**, not proof every real-world asset was found. Also document **inventory sources**, untested zones, and conflicting evidence counts. A "100% verified" report still does not guarantee zero shadow assets.

## 11. Point-in-Time vs. Continuous Measurement

A snapshot $E(b,T)$ helps architecture reviews, yet the attack surface can shift within hours from deployments, autoscaling, experiments, admin tools, or temporary routes. Pair **point-in-time snapshots** with **change detection over time**.

### Metrics to Track

| Metric | Question Answered | Caveat |
| --- | --- | --- |
| Exposed component count by boundary | How many components are reachable? | Always state direct/mediated and normalization rules |
| Exposed entry-pair count | How many methods/routes/listeners are open? | Useful for tracking endpoint removal |
| Newly exposed components | Did any new component open across a boundary? | Triggers pre-deploy review or drift alert |
| Unapproved exposure count | How many exposures lack owner/purpose/approval? | Triage by sensitivity rather than waiting for quarter-end |
| Exposure duration | How long was a sensitive entry point open? | Define start/stop timestamps and observation gaps |
| Remediation verification | How many "removed" items were verified from source side? | Close issues only with proof |
| Inventory verification coverage | How many candidates are verified? | Not equal to 100% coverage of real assets |
| Failed authorization attempts | Signs of abuse on exposed endpoints? | Operational signal, not component count |

If an admin endpoint accidentally opens for 20 minutes and closes, a midnight snapshot might show $E=0$, hiding the event. Track **exposure duration**:

~~~text
Exposure_duration_for_entry =
  Total known time entry point was reachable in measurement window

Unapproved_exposure_hours =
  Sum of exposure hours across unapproved entry points
  (define clearly how overlapping intervals on the same component add)
~~~

This is not a measure of compromise likelihood. A brief exposure can still be abused, while a long-lived well-controlled public service serves valid business needs.

### Re-Measurement Triggers

Refresh inventories on changes to ingress, listeners, gateway routes, API versions, networks, IAM, service mesh policies, new integrations, new data stores, feature flags, debug configs, or tenant boundaries. Scheduled runs catch drift; checks **in pipelines / pre-deployment** prevent accidental exposure upfront.

A deployment policy might stipulate: "Opening a new Internet-to-production entry point requires an owner, rationale, controls, tests, and approval." If evidence is missing or verification fails, pipelines must not auto-approve sensitive endpoints.

## 12. Verifying Safety From Each Boundary's Source Side

To confirm an access path was removed, test **from the actual source side of the boundary** using representative network and identity conditions. Checking only one modified security group can miss routes via load balancers, VPNs, IPv6, or other configs.

### Good Evidence for the Ops Console Change

- **Before:** Public route/listener existed to console; authorized Internet-side connection test succeeded.
- **Change:** Public route removed; admin config moved onto management zone with dedicated identity and permissions.
- **After:** From the Internet zone, no path reaches console across known in-scope hostnames/IPs; authorized management-zone access succeeds.
- **Additional:** Insufficiently privileged users inside management zone are denied by PEP; sensitive admin actions enforce authorization and audit trails.
- **Ongoing:** Checks detect if future deploys accidentally reopen a public route.

**A single probe can never prove "no path exists anywhere."** Combine routing/firewall/IaC inspection with source-side probes, DNS inventories, and config monitoring. State scope and limits clearly in reports.

### Suggested Test Scenarios

| ID | Scenario | Outcome to Prove |
| --- | --- | --- |
| V01 | Public orders API works properly | Valid users invoke only authorized actions/orders |
| V02 | User swaps order ID to another tenant's order | No data leaked or modified; resource authz holds |
| V03 | Attempt reaching Ops console from Internet post-fix | No public path to console within verified scope |
| V04 | Approved operator accesses from management network | Valid admin tasks work with identity/privilege controls |
| V05 | Under-privileged user in management network | Cannot perform sensitive operations |
| V06 | Legacy admin route alias or hostname | Creates no alternate path to console |
| V07 | Check all deployed protocols/address families | No unexpected public listeners, including IPv4/IPv6 in scope |
| V08 | Deprecated endpoint or method | Route gone or removed method does not execute |
| V09 | Webhook with invalid signature | Does not transition payment state |
| V10 | Internet data entering queue/worker | Verified source, schema, permissions, and idempotency |
| V11 | App workload calls DB out of scope | Denied by data privileges and network controls |
| V12 | API added in new deployment | Unapproved routes do not auto-expose publicly |
| V13 | Unowned component spotted at runtime | Flagged unresolved and assigned for resolution, never ignored |
| V14 | Gateway/PDP/secret config missing | Does not open access on error; stays fail-secure |
| V15 | Compare baseline and after metrics | Counting rules constant; counts trace back to detailed inventory |
| V16 | IaC and runtime metrics disagree | Discrepancy logged and investigated before concluding |
| V17 | Staging features differ from production | Not mixed into production counts |
| V18 | Temporary event route expires | Evidence route closed and stayed closed |

For security tests, verify **business impact**: no sensitive data returned, no state altered, no unauthorized jobs spawned; for network checks, document source, destination, protocol, time, and verification method. Active tests must stay strictly within authorized assets, scopes, and environments.

## 13. Hands-On Exercise: Inventorying and Reducing Exposure of an Order Platform

### Given Facts

The architecture team is reviewing an order system release. Initial observations:

1. Public website and Orders API sit behind a public gateway.
2. Payment webhook is sent by a partner from the Internet.
3. Ops console has two admin routes still reachable from the Internet.
4. Orders service calls Orders DB and Event queue using dedicated accounts.
5. A worker consumes webhook data and updates payment state.
6. A new debug endpoint appeared in runtime config without an owner.
7. Dev team plans to move Ops console to the management network and remove the debug endpoint pre-release.

**Tasks:**

1. **Draw boundaries:** Identify at least Internet → Edge, Edge → Private, Private → Data, and Management → Production. Mark external data flowing via queue/worker.
2. **Build inventory:** For each component state owner, entry points, actors, exposure type, boundary, assets, business rationale, and evidence.
3. **Define counting rules:** Explain when two hostnames merge, when two methods on one route split, and how staging-only endpoints are handled.
4. **Compute baseline:** Count $E$ and $P$ at B1 pre-fix; place the debug endpoint in scope with explicit assumptions on whether it belongs to a new component or existing route.
5. **Prioritize:** Analyze Ops console and debug endpoint by privilege, asset sensitivity, actor reach, and defenses.
6. **Design improvements:** Specify changes across gateway, network policy, authn, authz, DB permissions, and deployment config.
7. **Recompute post-change:** Report not just absolute numbers, but which boundary exposure shifted to and how untrusted data still reaches the worker.
8. **Test:** Write at least eight cases covering retained public path, removed public admin, valid management admin, unauthorized access, debug removed, IPv6/alias, invalid webhook signature, and least-privilege DB.
9. **Gather evidence:** List IaC/runtime sources, test results, timestamps, and sign-off owners.
10. **Write ADR:** Record architectural choice, ops trade-offs, residual risks, and release gates.

### Sample Output Table

| Boundary | Component | Exposure Type | Decision | Acceptance Evidence |
| --- | --- | --- | --- | --- |
| B1 Internet → Edge | Orders API | Direct, needed public endpoint | Keep, enforce order/tenant authz | Valid requests work, cross-tenant blocked |
| B1 Internet → Edge | Ops console | Direct, unneeded | Remove public route | No longer reachable from Internet |
| B4 Management → Production | Ops console | Via approved admin path | Keep with least privilege & audit | Authorized operators succeed, others denied |
| B2 Edge → Private | Payment worker | Receives webhook events | Keep, verify events and state | Bad signature/replayed webhook does not corrupt payments |
| B3 Private → Data | Orders DB | Permitted workloads only | Keep least-privilege DB rights | Out-of-scope workloads denied |
| Unresolved | Debug endpoint | Needs route, owner, env check | Track in unresolved then remove if unneeded | Runtime no longer exposes post-change |

**Passing criteria:** Learners produce a consistent per-boundary count, separate direct exposure from propagated data flows, provide exposure reduction proof, and verify legitimate flows keep working. Proposals must cite residual risks—specifically admin privilege compromise via the management zone and untrusted input reaching workers.

## 14. Architecture Decision Record (ADR) Template

~~~text
ADR-SEC-EXPOSURE-01 — Reduce Exposed Components at Internet Boundary

Context:
  Orders API, website, webhook, and Ops console currently have public paths.
Assets:
  Order records, customer data, production configs, and secrets.
Boundaries:
  B1 Internet -> Edge; B2 Edge -> Private;
  B3 Private -> Data; B4 Management -> Production.
Measurement Scope:
  Production, point-in-time snapshot, direct reachable;
  counting distinct component_ids and component-method-route pairs.
Illustrative Baseline:
  E_direct(B1)=4; P_direct(B1)=7.
Decision:
  Remove public routes for Ops console.
  Maintain admin interface via controlled management zone.
  Keep required public API and webhook with proper authn and authz.
  Require review gate for all new production entry points.
Target Outcome:
  E_direct(B1)=3; P_direct(B1)=5, holding scope and counting rules constant.
Trade-offs:
  Admins need a dedicated access path; ops maintains extra network policies.
Residual Risks:
  Operator identities could be compromised; route aliases, IPv6, or new
  configs could reopen paths; external data still traverses webhooks/queues.
Evidence:
  Path maps, gateway/network configs, probes from Internet and management,
  tenant authz tests, webhook/DB tests.
Owners:
  Platform, application security, service owners, and operations.
Release Conditions:
  No remaining public admin routes within verified scope;
  valid business flows pass, all unresolved paths have owners.
~~~

ADRs must use **numbers from the project's live environment**, never copying illustrative numbers when the architecture map differs. A sound decision records both quantitative shifts **and** privilege, operational, data-flow, and verification impacts.

## 15. Checklist for Measuring Exposed Components by Boundary

- [ ] Defined source zones, target zones, actors, environment, and measurement window clearly.
- [ ] Mapped components, entry points, data flows, and primary boundaries.
- [ ] Established stable rules for merging hostnames/replicas and splitting methods/routes.
- [ ] Distinguished direct, mediated, and untrusted-input propagation across layers.
- [ ] Never used "authenticated," 401/403, or WAF as proof a component is no longer exposed.
- [ ] Inventoried from multiple sources: design, IaC, runtime, API gateway, logs, and owners.
- [ ] Tracked unowned apps, unverified routes, and measurement coverage.
- [ ] Computed $E$, $P$, $F$, or suitable metrics per boundary; never summed dissimilar types unexplained.
- [ ] Reported counts alongside sensitivity, impact, actors, and privilege scope.
- [ ] Retained before/after evidence under consistent methods, noting any scope changes.
- [ ] Tested from appropriate source zones across in-scope hostnames, address families, protocols, and methods.
- [ ] When narrowing/removing entry points, confirmed zero unauthorized side effects while permitted flows pass.
- [ ] Evaluated workload, DB, webhook, and policy privileges at inner boundaries separately.
- [ ] Put mechanisms in place to spot new routes, drift, and expired temporary endpoints post-deploy.
- [ ] Assigned accountable owners for residual risks, exceptions, and relocated management paths.
- [ ] Recorded architecture and metrics in an ADR with explicit acceptance conditions.

## 16. Self-Review Questions

1. How does an exposed component differ from an entry point and an exposure path? Why state counting units clearly?
2. An API has five public routes and narrows to three after a change. How can $E$ and $P$ change?
3. Why is an endpoint requiring MFA still considered directly exposed on the Internet?
4. When a public API queries a private DB, should the DB be counted as directly Internet-exposed? How should the data flow be recorded?
5. A component has two DNS aliases and three replicas. How many distinct components should be counted and why?
6. When removing Ops console from the Internet and moving it to a management VPN, which boundary drops exposure and which still needs measurement?
7. Why does a 25% drop in $E$ not mean exploitation risk dropped by exactly 25%?
8. Which evidence sources must combine to confirm a debug route is genuinely unreachable?
9. Why can an end-of-day snapshot miss an endpoint exposed for 20 minutes? Which metric helps track this?
10. If yesterday measured only IPv4 and today added IPv6, can you compare $E$ directly?
11. A webhook receives events with valid signatures. What else must be verified to protect business data and state?
12. Which tests are required to prove reducing exposed components preserves valid flows while protecting inner assets?

**Key Takeaway:** To achieve **verifiable attack surface reduction**, first measure accurately **which components are exposed, to whom, at which boundary, through which entry points, and over what duration**. Counts $E$ and $P$ track progress; privileges, assets, data flows, and test evidence explain security meaning. Every change must preserve **secure defaults, least privilege, defense in depth, and fail-secure error handling**.
