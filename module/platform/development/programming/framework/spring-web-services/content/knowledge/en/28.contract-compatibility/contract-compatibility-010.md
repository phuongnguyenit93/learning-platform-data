# Change Notification, Deprecation, and Dependent Client Verification Workflow

## 1. Why Must SOAP Contract Changes Include a Consumer Plan?

In the **SPRING_WEB_SERVICES** module, SOAP services are built contract-first. XSD defines data structures and constraints; WSDL describes operations, messages, bindings, and endpoints; JAXB maps XML to Java; and Spring-WS provides endpoints and clients. The contract becomes the technical agreement between the provider and every dependent consumer.

When a provider changes schemas, operations, SOAP actions, namespaces, faults, WS-Addressing headers, security policies, or endpoints, those changes can impact clients across multiple teams and platforms. Clients are not necessarily built or deployed on the provider's schedule. Some old clients run untouched for months, monthly batches run only at month-end, external partners require change approvals, or integration appliances cannot update rapidly.

The workflow must answer:

- Is the change backward- and forward-compatible?
- Which consumers use the affected component?
- When does the provider announce, begin deprecation, and end support?
- How can consumers test and prove they have migrated?
- Can the provider run old and new versions in parallel, and how does rollback work?
- What evidence determines when retiring the old version is safe?

**The goal is avoiding breaking live consumers and gathering evidence before ending support.** Sending a notice or publishing a new WSDL does not prove clients are ready.

### Learning Objectives

1. Classify SOAP/WSDL/XSD changes as compatible, conditionally compatible, or breaking.
2. Distinguish backward compatibility, forward compatibility, and interoperability.
3. Build a consumer inventory with owners, versions, traffic, and dependencies.
4. Design versioning, parallel support, and deprecation timelines.
5. Write release/change notices stating effective dates, impacts, required actions, and support channels.
6. Build consumer-driven contract tests and provider compatibility gates.
7. Track migration through telemetry and technical evidence.
8. Roll out and roll back contract changes in phases.
9. Make go/no-go decisions when retiring old contracts.
10. Prepare migration playbooks for internal consumers and external partners.

## 2. Shared Terminology

| Term | Meaning |
|---|---|
| Provider | System publishing WSDLs/XSDs and serving SOAP operations |
| Consumer | Client calling operations or depending on schemas, faults, or security policies |
| Contract version | Managed version of WSDL/XSD and associated policies |
| Compatible change | Change that does not break consumers within committed bounds |
| Breaking change | Change that may prevent consumers from parsing, binding, or executing properly |
| Deprecation | Notice that a component is no longer recommended and scheduled for end of support |
| End of support | Milestone when the provider stops maintenance/support per policy |
| Sunset | Point at which the old endpoint/operation/version is actually shut down |
| Migration | Consumer moving onto the supported contract/behavior |
| Compatibility evidence | Tests, traffic observations, acknowledgements, or artifacts proving migration |

Deprecation, end of support, and sunset are three distinct milestones. Never mark something deprecated and immediately shut down the endpoint if policy promises a transition window.

### 2.1. Backward and Forward Compatibility

**Backward compatibility** generally asks whether a new provider continues serving old consumers.

**Forward compatibility** generally asks whether existing consumers tolerate new contracts or data.

Both concepts depend on change direction, parser/JAXB settings, and semantics. A change can be backward-compatible for one client group while forward-incompatible for another.

### 2.2. Compatibility Is More Than Parsing XML

Compatibility must cover XML structures/namespaces, WSDL bindings, SOAP version, `SOAPAction`/Action, XSD types/cardinality/facets/ordering, SOAP Fault semantics, WS-Addressing, WS-Security, authentication/authorization, operation semantics, idempotency, timeouts, payload size, and availability.

## 3. End-to-End Contract Change Workflow

~~~mermaid
flowchart TD
    A["Change request"] --> B["Classify schema, WSDL and behavior impact"]
    B --> C["Inventory affected consumers"]
    C --> D["Design compatibility and migration"]
    D --> E["Publish notice and migration artifacts"]
    E --> F["Run provider and consumer contract tests"]
    F --> G{"Evidence and approvals ready?"}
    G -->|"No"| H["Fix or extend transition"]
    H --> F
    G -->|"Yes"| I["Deploy parallel/new capability"]
    I --> J["Observe traffic and migration"]
    J --> K{"Exit criteria met?"}
    K -->|"No"| L["Support old path and resolve blockers"]
    L --> J
    K -->|"Yes"| M["Sunset old contract"]
~~~

### 3.1. Proposal

The change owner records the reason, affected components, timing, impacted consumers, and deadlines. Never start from an ad-hoc edited XSD file without a change record.

### 3.2. Analysis

Determine WSDL/XSD/policy diffs, runtime behavior changes, consumer inventory, compatibility classification, and rollback options.

### 3.3. Migration Preparation

Deliver contracts, generated-client guidance, examples, a test endpoint, deprecation dates, and support channels.

### 3.4. Transition

Consumers update clients, run contract tests, verify in staging, and roll out by cohort. The provider monitors traffic, versions, and consumer states.

### 3.5. Sunset

Shut down the old contract only after published exit criteria are met, required sign-offs are recorded, and an exception process handles stragglers.

## 4. Classifying XSD Changes

XSD determines element/attribute names, namespaces, types, occurrences, order, facets, and substitution rules. Schema changes affect both JAXB generation and runtime validation.

| Change | Initial assessment | Risk |
|---|---|---|
| Add optional element to response | Potentially compatible | Strict validators/clients reject unknown elements |
| Add required element to request | Breaking | Old clients omit the new field |
| Remove response element | Breaking | Clients reading the field lose it |
| Change namespace URI | Breaking | QNames and generated classes change |
| Change element name/casing | Breaking | JAXB/XPaths fail to match |
| Relax `minOccurs` from 1 to 0 | Conditional | Clients assume field is always present |
| Tighten `maxLength`/pattern | Conditional/breaking | Previously valid payloads fail |
| Change `string` to `integer` | Usually breaking | XML lexical values and JAXB types change |
| Add enum value | Conditional | Generated enums / strict parsers may fail |
| Change sequence/order | Usually breaking | Schema validation and serializer order change |
| Add optional request field | Potentially compatible | New provider must handle absent field |
| Change `default`/`fixed` value | Conditional | Business semantics shift |

### 4.1. An Optional Response Element Is Not Automatically Safe

Old schema:

~~~xml
<xs:complexType name="OrderResponseType">
  <xs:sequence>
    <xs:element name="orderId" type="xs:string"/>
    <xs:element name="status" type="xs:string"/>
  </xs:sequence>
</xs:complexType>
~~~

New schema adding an optional field:

~~~xml
<xs:complexType name="OrderResponseType">
  <xs:sequence>
    <xs:element name="orderId" type="xs:string"/>
    <xs:element name="status" type="xs:string"/>
    <xs:element name="estimatedDelivery"
                type="xs:date" minOccurs="0"/>
  </xs:sequence>
</xs:complexType>
~~~

A JAXB client generated from the old XSD may ignore the unknown element if binding is lenient. Another client validating responses against the old schema will reject it. Test both.

### 4.2. An Optional Request Field Can Change Semantics

The new provider may accept an absent field, yet default behavior might violate business expectations. Optional in XSD does not mean optional in business logic.

### 4.3. Adding an Enum Value

Suppose a response status enum has `PENDING`, `COMPLETED`, and `REJECTED`. Adding `ON_HOLD` can cause old clients' generated enums or parsers to fail, or map the unknown value to `null`/an exception depending on bindings. Test real clients, not just XSD compilation.

## 5. WSDLs Change Even When XSDs Stay Identical

WSDL describes messages, `portType`/interfaces, bindings, SOAP version, operation actions, services/ports, and endpoint addresses.

| WSDL change | Risk |
|---|---|
| Change `targetNamespace` | QNames and interface identity change |
| Rename operation | Generated API changes |
| Change input/output message parts | Serialization mappings change |
| Switch SOAP 1.1 to SOAP 1.2 | Envelope, content-type, and protocol change |
| Change `SOAPAction` or WS-Addressing Action | Routing/dispatch fails |
| Change endpoint address | Consumers call the old URL |
| Change binding/style/use | Wire format and interoperability change |
| Remove port/service | Generated clients / runtime lookups fail |
| Change Fault message | Consumers fail to recognize errors |
| Add required policy assertion | Clients lacking capability get rejected |

### 5.1. Endpoint URL

Some consumers load endpoints from external config; others rely on the WSDL address during codegen/deployment. Inventory both endpoint configs and generated artifacts.

### 5.2. `SOAPAction` and WS-Addressing Action

The HTTP `SOAPAction` header in SOAP 1.1 and WS-Addressing `Action` are two separate mechanisms. Changing either can break dispatching even when the Body passes XSD validation.

### 5.3. SOAP Faults Are Contracts

Consumers may rely on Fault codes/details for retries or error display. Changing fault QNames, detail structures, HTTP statuses, or retry semantics can break integrations even when request/response XSDs stay unchanged.

## 6. Runtime Behavior and Security Policies Are Contracts Too

Changes requiring contract review include:

- Switching an operation from synchronous completion to asynchronous acceptance.
- Changing responses from final outcomes to `Accepted` + status polling.
- Changing timeout or retry policies.
- Changing duplicate-request handling or idempotency requirements.
- Changing authorization scopes.
- Changing WS-Security signature/encryption coverage or action ordering.
- Changing TLS/mTLS requirements or certificate trust.
- Changing `UsernameToken` types, Timestamp TTL, or security algorithms.
- Changing rate limits, payload limits, concurrency, or availability windows.

Security tightening can be breaking: requiring signatures on WS-Addressing headers causes old clients to be rejected. Still provide notice, a test endpoint, migration instructions, and coordination time; for urgent incidents, follow an audited emergency path.

## 7. Consumer Inventory

| Field | Purpose |
|---|---|
| Consumer ID/name | Application or partner |
| Owner/team/contact | Accountable party |
| Environment | Dev/test/staging/production |
| Contract version | Active WSDL/XSD/policy |
| Endpoints/operations | URLs, actions, operations |
| Client stack | Java/JAX-WS, .NET, ESB, manual |
| Generated artifact version | JAXB/client library version |
| Security profile | TLS, WS-Security, cert identity |
| Traffic / last seen | Frequency and most recent call |
| Criticality | Impact of disruption |
| Migration status | Not contacted / testing / migrated |
| Evidence | Test results, releases, sign-offs |

### 7.1. Inventory Sources

Combine gateway logs/metrics, endpoint telemetry, verified WS-Security signer identities, service registries/config repos, WSDL distribution records, partner registers, batch calendars, incident history, and consumer contract test registries.

Seeing zero traffic for seven days does not prove retirement: monthly/quarterly batches, disaster recovery, and seasonal jobs fire infrequently.

### 7.2. Unidentified Consumers

Never assume zero consumers. During transition, introduce authenticated identities, client certificate mappings, API client registrations, or gateway metadata.

### 7.3. Privacy

Store only metadata needed for lifecycle and auditing. Never collect raw SOAP payloads or credentials to identify consumers; use verified identities, operations, timestamps, versions, and aggregate metrics.

## 8. Change Classification and Versioning Decisions

| Level | Characteristics | Example | Governance |
|---|---|---|---|
| Documentation-only | No wire contract or semantic change | Fixing descriptions | Light review |
| Compatible additive | Tested optional capability added | Optional response field | Compatibility suite / notice |
| Conditionally compatible | Depends on parser/config | Adding enum value | Affected client tests |
| Breaking | Old clients may fail or semantics shift | Namespace/type/required field | Versioning / migration plan |
| Security-critical | Urgent change due to risk/compliance | Revoking cert / disabling weak algorithm | Incident / emergency process |

Security-critical changes are not exempt from governance. Transition windows may shrink, yet reason, affected consumers, mitigations, and decision owner must still be recorded.

### 8.1. Where to Version?

You can version at the XML namespace, WSDL service/port/binding, endpoint path, SOAP action/operation identity, client package, or security policy. You do not have to bump every dimension at once; establish identification rules both sides can verify and record.

### 8.2. Namespace Versioning

~~~text
urn:example:orders:v1
urn:example:orders:v2
~~~

A new namespace gives XML a fresh identity, allowing two schemas to coexist. It does not create compatibility on its own; mappings, endpoints, policies, generated classes, and business semantics still require management.

### 8.3. Endpoint Versioning

~~~text
/services/orders/v1
/services/orders/v2
~~~

Separate paths simplify parallel operations. You can also use virtual hosts, ports, or separate service deployments. Avoid dispatching on unqualified local names; use full QNames and bindings.

## 9. Consumer-Driven Contract Tests

**Consumer-driven contract testing (CDC)** captures actual consumer expectations, complementing provider-side schema validation and shared WSDL/XSD suites.

Consumer contracts can specify operations/actions, request XML, response XML, QNames/namespaces, fields consumed, Fault details, security headers/signatures, retry/idempotency expectations, and business semantics.

### 9.1. Consumer Expectation

~~~xml
<ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-100</ord:orderId>
  <ord:status>PROCESSING</ord:status>
</ord:GetOrderResponse>
~~~

The consumer contract should state that the client depends on `orderId` and `status` without assuming unrelated optional fields must appear.

### 9.2. CDC Does Not Replace Provider Verification

CDC can miss unregistered consumers, WS-Security processing, load, networking, parser quirks, and untested edge behaviors. Pair it with schema/WSDL, generated-client, security, and runtime monitoring checks.

### 9.3. CDC Is Not a Veto

Providers can still evolve services. CDC helps surface impact and design migrations/versioning; it does not freeze existing behavior forever.

## 10. Provider Compatibility Gates in CI

~~~mermaid
flowchart TD
    A["Pull request changes WSDL/XSD"] --> B["Normalize and diff artifacts"]
    B --> C["Classify breaking changes"]
    C --> D["Validate XSD/WSDL"]
    D --> E["Generate JAXB/client artifacts"]
    E --> F["Provider contract tests"]
    F --> G["Registered consumer contracts"]
    G --> H["SOAP/security interoperability tests"]
    H --> I{"Gate passed?"}
    I -->|"No"| J["Block release or approved exception"]
    I -->|"Yes"| K["Publish artifacts and change notice"]
~~~

### 10.1. Structural Diff

Compare normalized WSDLs/XSDs rather than raw text diffs. Prefixes and formatting can change without altering semantics. Tools should resolve namespaces, imports/includes, WSDL references, and schema dependencies.

### 10.2. JAXB Generation Gate

Generate classes using pinned toolchains/versions; build client fixtures to catch shifts in Java types, enums, packages, `ObjectFactory`, and element declarations.

### 10.3. Provider Conformance Gate

Test endpoint requests/responses/Faults, QNames, SOAP versions, action dispatch, headers, and security policies.

### 10.4. Registered Consumer Gate

Execute registered consumer suites. If a suite fails to run, mark it inconclusive rather than passing; only an explicit exception owner with a deadline may grant a controlled bypass.

### 10.5. Fixture Hygiene

Keep fixtures representative, free of production secrets, covering positive/negative cases, versioned, and owned. Consumer expectation edits must go through review.

## 11. Generated Clients and Compatibility Traps

Consumers may rely on generated JAXB/JAX-WS DTOs, enums, `ObjectFactory`, and `JAXBElement`; hand-written bindings; XPath/DOM/XSLT; shared libraries; ESB mappings; or custom SOAP headers/fault resolvers.

### 11.1. Regenerating Does Not Mean Migration Is Complete

A cleanly generated client may still call old endpoints/actions or serialize unexpected payloads. You need compilation, wire tests, staging integration, and rollout evidence.

### 11.2. Strict Schema Validation

Clients validating responses against the old XSD can reject a new optional element even when a lenient JAXB unmarshaller would ignore unknown elements. Verify exact parser behavior.

### 11.3. Enum Evolution

Adding an enum value without checking strict clients can break unmarshalling. Rely on unknown-value handlers only when both contract and consumers explicitly support them.

### 11.4. Absent, Nil, and Default Differ

An absent element, an element with `xsi:nil="true"`, and an element with `default`/`fixed` values are not always equivalent. JAXB and business logic may handle them differently. Test each state before changing `minOccurs`/`nillable`/`default`.

## 12. Contract Change Notifications

| Field | Content |
|---|---|
| Change ID | Unique identifier |
| Service/contract | Service name and WSDL/XSD/policy versions |
| Change summary | What is changing and why |
| Classification | Compatible / conditional / breaking / security-critical |
| Affected components | Operations, elements, actions, faults, endpoints |
| Consumer impact | Affected client versions and partners |
| Required action | Update, regenerate, reconfigure, retest, certify |
| Artifacts | WSDL/XSD, release notes, migration guide |
| Test environment | Endpoints, test credentials/certs, schedule |
| Dates | Announcement, deprecation, end-of-support, sunset |
| Rollback | How compatibility is maintained or restored |
| Owner/contact | Change owner and escalation path |

### 12.1. Sample Change Notice

~~~text
Change: ORD-SOAP-2026-04
Service: Orders SOAP
New contract: Orders v2
Change type: Breaking
Affected operations: SubmitOrder, GetOrder
Required action: Regenerate/update client and run v2 certification tests
Test endpoint: https://test.example.invalid/services/orders/v2
Deprecation notice: 2026-12-01
Old contract end of support: 2027-03-01
Planned sunset: 2027-04-01
Owner: Orders Integration Team
~~~

URLs and dates above are examples, not real schedules. Real notices must include timezones, environments, contacts, and approved dates.

### 12.2. Multiple Notification Channels

Use integration portals, email lists, release notes, partner portals, support tickets, and change boards per plan. A single email is insufficient if owner lists are unverified or notices go unacknowledged.

### 12.3. Consumer Acknowledgement

For major breaking or security changes, require owners to acknowledge receipt, assign a point of contact, and share a migration plan. Acknowledgement does not prove migration is done; test and production evidence is still required.

## 13. Deprecation Timeline

~~~mermaid
gantt
    title SOAP contract migration lifecycle (illustrative)
    dateFormat YYYY-MM-DD
    section Provider
    Publish notice and v2 artifacts :a1, 2026-12-01, 14d
    Run parallel v1 and v2 :a2, 2026-12-15, 60d
    Review migration evidence :a3, 2027-02-01, 28d
    End v1 support :milestone, m1, 2027-03-01, 0d
    Sunset v1 :milestone, m2, 2027-04-01, 0d
    section Consumer
    Impact assessment :b1, 2026-12-01, 21d
    Client update and tests :b2, 2026-12-15, 45d
    Production migration :b3, 2027-02-01, 28d
~~~

Milestones are illustrative and must be tailored to business criticality, partner SLAs, release cadences, batch windows, freeze periods, and approvals.

### 13.1. Distinct Milestones

- Announcement date: notice published.
- Deprecation effective date: component formally marked deprecated.
- Migration deadline: target completion for consumer upgrades.
- End-of-support date: maintenance/support stops per policy.
- Sunset date: old endpoint/operation/version disabled.

### 13.2. Choosing the Transition Window

Factor in criticality, number and types of consumers, external partners, release cadences, certificate/security approvals, seasonal batches, contractual/regulatory notice periods, and time for parallel testing and rollback.

### 13.3. Emergency Security Changes

If a certificate is compromised or an algorithm becomes unacceptable, the provider may need early revocation/removal. Follow an emergency path with an incident owner, risk rationale, affected consumers, mitigations, urgent notice, and audit trail. Never use routine timelines to delay containment.

## 14. Versioning and Parallel Support

~~~text
Orders provider
  /services/orders/v1 -> schema v1 and behavior v1
  /services/orders/v2 -> schema v2 and behavior v2
~~~

### 14.1. Sharing the Business Core

The provider can map v1 and v2 into a shared domain service and map outputs back per contract. Keep behavioral semantics distinct where they differ; never let v1 accidentally inherit v2 semantics.

### 14.2. Parallel Support Requires More Than Two WSDL Files

It requires endpoints/bindings, JAXB/schema validation, Fault/security policies, contract tests, traffic attribution, monitoring/runbooks, support dates, and rollback plans.

### 14.3. Version Routing

Use endpoint paths, namespaces, WSDL ports, separate deployments, or routing configs. Dispatching must rely on explicit QNames and bindings.

### 14.4. Preventing Drift

When fixing core business logic, decide whether v1 and v2 both receive the fix. Older versions may freeze wire contracts while still requiring security or critical bug fixes under support commitments.

## 15. Consumer Migration Playbook

1. **Inventory/owner:** confirm application, team, contact, environment, operations, and contract version.
2. **Impact assessment:** review WSDL/XSD diffs, migration guides, and security policies.
3. **Regenerate/update:** pin codegen tools and review generated API diffs.
4. **Adapt application:** update mappings, enums, optional/nil handling, `SOAPAction`, Faults, timeouts, and security.
5. **Contract tests:** verify QNames, cardinality, Faults, and behavior.
6. **Integration tests:** test endpoints, TLS/WS-Security, actions, timeouts, and retries.
7. **Staging/certification:** obtain provider/partner compatibility confirmation.
8. **Production rollout:** canary/cohort rollout, monitor errors/latency/version, keep rollback ready.
9. **Evidence/closeout:** record build IDs, test results, observation window, traffic drain, and owner sign-off.

## 16. Tracking Migration with Telemetry

| Metric | Purpose |
|---|---|
| SOAP request count by contract version | Usage per version |
| Requests by verified consumer identity | Which consumers still depend on old version |
| Operation count by version | Which legacy operations remain active |
| Last-seen per consumer | Most recent activity per consumer |
| SOAP Fault rate by client/version | Regressions |
| Schema validation failures | Payload incompatibilities |
| WS-Security validation failures | Security policy mismatches |
| HTTP/SOAP latency/errors | Runtime health |
| v1/v2 traffic ratio | Migration progress |
| Unknown consumer traffic | Unidentified dependencies |

### 16.1. Consumer Identity

Prefer verified certificate identities, gateway client identities, or partner registrations. Standalone IPs or `User-Agent` strings can change or be shared.

### 16.2. Last-Seen Alone Does Not Prove Retirement

Consumers run weekly, monthly, or quarterly batches, DR drills, and seasonal jobs. Account for business cycles and observation windows.

### 16.3. Falling Traffic Is Not Enough to Sunset

Combine owner sign-off, deployment records, certification, traffic drain, support tickets, and observation windows. Investigate any remaining unknown traffic or obtain a risk-approved exception.

## 17. Release Gates

- Contract artifact versions and checksums verified.
- XSD compilation and schema validation pass.
- WSDL parses and resolves all imports/includes.
- JAXB generation and build pass.
- Provider request/response/Fault tests pass.
- Registered consumer contract suites pass.
- SOAP 1.1/1.2 and Action dispatch tests pass per binding.
- WS-Security/TLS/certificate tests pass if policies changed.
- Negative tests for Fault and security behavior pass.
- Performance, payload size, and timeout tests pass.
- Deployment, monitoring, rollback, and support owners ready.

### 17.1. Gates by Change Type

| Change type | Minimum gates |
|---|---|
| Documentation-only | Review, artifact consistency |
| Compatible additive | Schema/WSDL, representative consumer tests |
| Conditionally compatible | Inventory, strict parser/codegen tests |
| Breaking | Versioning/parallel support, migration evidence, rollback |
| Security-critical | Security review, interoperability, emergency communications |

Never downgrade a breaking change to compatible just because internal happy-path tests pass.

## 18. Rollout and Rollback

### 18.1. Canary by Consumer Cohort

Roll out v2 to internal consumers or pilot partners first. Measure schema errors, security failures, Faults, latency, and business outcomes before expanding cohorts.

### 18.2. Dual-Run Without Triggering Duplicate Side Effects

Never send two `SubmitOrder` or `ChargePayment` commands just to compare outputs if both cause side effects. Shadow using read-only operations, isolated test tenants, synthetic fixtures, or sanitized replays.

### 18.3. Rollback Is More Than Swapping WSDLs

Consumers may already have adopted v2 semantics. Test the compatibility matrix across old/new providers and old/new clients.

### 18.4. Forward Fix vs. Rollback

If v2 has already persisted data or emitted events in a new schema, v1 binaries may fail to read them. You may need dual-reads, migrations, forward fixes, or dedicated routing. Evaluate data compatibility before deploying.

## 19. Exit Criteria for Sunsetting an Old Contract

1. Every critical consumer has an owner and migration disposition.
2. Supported consumers have completed certification.
3. Production traffic has shifted to the new version.
4. Zero v1 traffic remains over the observation window, or an owner-approved exception exists.
5. Batch and seasonal workloads have passed their check cycles.
6. Fault/error metrics are stable with no open migration incidents.
7. Partner approvals and contractual notice periods are satisfied.
8. Rollback and traffic rerouting plans are verified.
9. Support, security, and product owners approve.
10. Final notice and support contacts have been sent.

### 19.1. Unresponsive Critical Consumers

Silence is not consent. Escalate, locate the business owner, and assess impact. You may grant a temporary exception or throttle traffic under a formal risk decision with an owner and expiry date.

### 19.2. Zero Traffic Despite Active Configuration

Verify schedulers, DR/contingency deployments, and artifact references with owners. Never rely solely on dashboards.

### 19.3. Sunset Decision Record

Document version/endpoint, last-seen timestamp, consumers, exceptions, tests, approvals, shutdown timestamp, rollback path, and post-sunset monitoring.

## 20. Managing WSDL/XSD Artifacts and Generated Packages

~~~text
contracts/
  orders/
    v1/
      orders.wsdl
      schemas/orders.xsd
      policy/ws-security-policy.xml
      examples/
    v2/
      orders.wsdl
      schemas/orders.xsd
      policy/ws-security-policy.xml
      examples/
~~~

This is an illustrative layout. Artifacts must be immutable per release version and checksum.

### 20.1. Pin the Code Generation Toolchain

Record plugin, JDK, JAXB runtime, binding file, and catalog versions. Never generate production clients from a mutable WSDL URL without recording artifact identity.

### 20.2. WSDL Import/Include Closure

If an imported XSD changes, the contract changed even if the root WSDL file stayed identical. Releases must capture the complete dependency closure and avoid pointing to mutable or unversioned URLs.

### 20.3. XML Catalogs and External Resolution

Use XML catalogs/offline resolution for reproducible builds. Restrict uncontrolled external schema fetching and harden XML parsers.

## 21. Case Study: Adding a Required Field to `SubmitOrder`

Contract v1:

~~~xml
<xs:element name="SubmitOrderRequest">
  <xs:complexType>
    <xs:sequence>
      <xs:element name="orderId" type="xs:string"/>
      <xs:element name="customerId" type="xs:string"/>
    </xs:sequence>
  </xs:complexType>
</xs:element>
~~~

The provider wants to add a required `salesChannel` field for auditing.

### 21.1. Why Editing v1 Directly Is Risky

Clients generated from the old schema omit `salesChannel`. The new provider validates requests and rejects them. That is a breaking change.

### 21.2. Design Options

- **Option A — Optional first:** add `salesChannel` with `minOccurs="0"`, define behavior when absent, and have the provider accept both old and new requests. After migration, enforce it as required in v2.
- **Option B — v2:** publish namespace/WSDL v2 with the required field and run v1/v2 in parallel.
- **Option C — Server-side derivation:** if `salesChannel` can be determined reliably from verified caller identity or routing, derive it server-side with transparent, trusted mappings.

### 21.3. Tests

- v1 requests omitting `salesChannel` continue working on v1.
- v2 requests with a valid field succeed on v2.
- v2 requests missing the field are rejected per Fault/schema contract.
- v1 endpoint never accidentally dispatches to v2.
- Generated clients across supported stacks compile and pass wire tests.
- Callers cannot spoof unauthorized `salesChannel` values.

## 22. Sample Partner Change Notice

~~~text
Subject: Planned migration — Orders SOAP contract v1 to v2
Change ID: ORD-SOAP-2026-04
Reason: Add required salesChannel and align payment status semantics.
Affected: Orders WSDL/XSD v1, SubmitOrder and GetOrder
Classification: Breaking
Artifacts: Orders v2 WSDL/XSD, WS-Security policy, examples, migration guide
Required actions: Regenerate client, update mapping, run certification tests, deploy v2
Announcement: 2026-12-01
Deprecation: 2026-12-15
End of support v1: 2027-03-01
Planned sunset v1: 2027-04-01
Test environment: Separate partner endpoint and credentials
Support: Named integration owner and escalation channel
Rollback: Continue v1 routing during approved transition
~~~

This is an illustrative template; real notices need verified contacts, endpoints, timezones, and approved dates.

## 23. Common Governance Mistakes

| Anti-pattern | Consequence | Prevention |
|---|---|---|
| Editing public XSDs in place | Consumers fail unexpectedly | Versioning, diff gates, notices |
| Testing only new clients | Misses old client regressions | Inventory / CDC |
| Adding enums without testing | JAXB/client parsing fails | Strict client tests |
| Assuming optional is always compatible | Strict validators reject | Test parser modes |
| Silently changing `SOAPAction` | Dispatch fails | Action regression tests |
| Ignoring Fault details | Broken retries and error handling | Fault contract tests |
| Sending one email without tracking acks | Owners remain unaware | Change register / evidence |
| Treating last-seen 0 as retired | Breaks batch/DR jobs | Seasonal/owner checks |
| Sunsetting with active critical consumers | Outages / SLA breaches | Exit criteria / exceptions |
| Dual-running side-effect calls | Duplicate charges/orders | Read-only shadows / isolated data |
| Rolling back without checking v2 data | New records unreadable | Compatibility matrix |
| Mutable WSDL URLs | Non-reproducible builds | Immutable artifacts |

## 24. Practical Exercise: Governing a Breaking SOAP Change

Context: Orders SOAP v1 has `SubmitOrder`/`GetOrder`. The provider wants to add a required `salesChannel`, update status semantics to `Accepted`/`Completed`, require signing WS-Addressing `Action`, and move to a v2 endpoint.

### Tasks

1. Gather v1 WSDL/XSD/policies and archive artifact versions/checksums.
2. Produce structural diffs across schemas, WSDLs, actions, faults, and security policies.
3. Classify changes as compatible, conditional, breaking, or security-critical.
4. Build a consumer inventory with owners, stacks, environments, traffic, and criticality.
5. Design v2 namespaces/endpoints and parallel support.
6. Specify request/response/Fault semantics in v2.
7. Write CDC expectations for consumers.
8. Add JAXB generation/compile gates.
9. Write provider tests for SOAP version, QNames, Actions, and Faults.
10. Write WS-Security negative tests for clients omitting signed Actions.
11. Draft a change notice with actions, artifacts, dates, and owner.
12. Publish a test endpoint and migration guide.
13. Certify/stage the initial cohort.
14. Run a canary rollout and monitor errors/traffic per consumer.
15. Rehearse rollback if v2 hits schema/security issues.
16. Set distinct deprecation, end-of-support, and sunset dates.
17. Define exit criteria covering traffic, owner evidence, and seasonal jobs.
18. Establish an exception path for critical consumers.
19. Record the sunset decision.
20. Verify post-sunset monitoring and runbooks.

**Acceptance criteria:** Critical consumers are identified; v1/v2 compatibility tests exist; migration evidence is auditable; sunset occurs only after approved exit criteria are satisfied.

### 24.1. Scenarios

**A:** Dashboards show zero v1 traffic for 10 days, yet a partner runs a month-end batch. Can you sunset now? What evidence is required?

**B:** Adding an optional response element passes new JAXB clients yet breaks a strict XSD old client. How do you classify and handle it?

**C:** The provider mandates signing WS-Addressing `Action` due to a security finding; some clients lack support. When is the emergency path used?

**D:** Provider v2 has written new data; is rolling back to v1 binaries safe? Which data compatibility checks are required?

## 25. Pre-Notification and Pre-Sunset Checklist

- [ ] Change request has an owner, rationale, and scope.
- [ ] WSDL/XSD imports/includes/policies fully diffed.
- [ ] Compatibility classification includes rationale.
- [ ] Runtime semantics, Actions, Faults, auth, and timeouts reviewed.
- [ ] Consumer inventory lists owners, versions, operations, and criticality.
- [ ] Consumer identities are reliably verified.
- [ ] Artifacts are versioned/checksummed with pinned codegen toolchains.
- [ ] CDC/provider suites registered and passing.
- [ ] Change notice includes actions, artifacts, test environment, and contacts.
- [ ] Announcement, deprecation, end-of-support, and sunset dates separated.
- [ ] Parallel endpoints and policies tested.
- [ ] Migration backed by certification and production evidence.
- [ ] Traffic observation accounts for batch, seasonal, and DR workloads.
- [ ] Canary, rollback, data compatibility, and runbooks ready.
- [ ] Exceptions have owners, risk acceptance, and expiry dates.
- [ ] Sunset exit criteria signed off and auditable.

## 26. Key Takeaways

- WSDLs/XSDs are provider–consumer contracts; changes must evaluate both **wire format and business semantics**.
- Optional response elements can still break strict validators; new enums can break generated clients.
- `SOAPAction`, WS-Addressing `Action`, SOAP version, Faults, and WS-Security policies all belong in compatibility reviews.
- Without a consumer inventory, there is no safe basis for sunsetting.
- Deprecation, end-of-support, and sunset are separate milestones.
- CDC and provider gates should run alongside schema, codegen, security, and integration tests.
- Migration requires owners, test evidence, and production observation.
- Parallel support spans endpoints, policies, faults, monitoring, and rollback.
- Short-term silence in traffic does not prove clients are retired.
- Sunset only after meeting exit criteria, critical consumer sign-offs, and exception reviews.

**Self-check question:** A provider adds a required element to XSD v1, changes `SOAPAction`, and mandates signing WS-Addressing `Action`. Dashboards show zero v1 traffic over 10 days, yet the inventory lists a partner running monthly batches. Classify the changes, explain breaking risks, design the notice/timeline, specify consumer tests/evidence, and propose exit criteria before sunsetting v1.

## 27. References for Verification

- W3C XML Schema 1.0/1.1: element/type/occurrence/facet rules and schema composition.
- W3C WSDL 1.1 Note and SOAP 1.1/1.2 specifications: services, bindings, operations, and message exchange.
- Spring Web Services Reference: WSDL publishing, endpoint mappings, client/server testing, and SOAP transports.
- Jakarta XML Binding (JAXB) specification/API: XML-to-Java mapping, schema generation, and binding behavior.
- Consumer-driven contract testing documentation and provider-specific compatibility tooling.
- Organizational change-management, partner SLAs, and certificate/security policies.

Tool defaults and behavior vary by JDK, JAXB, Spring-WS, and SOAP stack. Pin toolchains, capture all WSDL/XSD imports, and verify against real clients of every supported consumer.
