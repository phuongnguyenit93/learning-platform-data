# Audience, Recipient, Destination, and Validity Periods

A SAML assertion with a valid signature can still be unauthorized for use at the application receiving it. That assertion might have been issued for a different SP, sent to a different endpoint, expired, or already used.

Therefore, SAML validation must simultaneously answer multiple questions: who sent the message, which system it is meant for, where it was delivered, whether it is valid right now, and whether it belongs to the exact pending login.

This lesson focuses on **Audience**, **Recipient**, **Destination**, and timing conditions in Keycloak integrations. Examples apply to SAML systems in general, independent of application language or framework.

## 1. Four distinct constraints

| Constraint | Question answered | Typical value |
|---|---|---|
| Audience | Which entity is the assertion intended for? | SP Entity ID |
| Recipient | Where is this subject confirmation intended to be presented? | SP's ACS in browser bearer flows |
| Destination | Which endpoint is the protocol message sent to? | IdP's SSO endpoint or SP's ACS, depending on message |
| Validity period | During what window is the assertion or subject confirmation accepted? | `NotBefore`, `NotOnOrAfter` in their respective locations |

These values can be closely related yet do not substitute for one another.

Example:

```text
SP Entity ID:
urn:example:applications:expense:prod

SP ACS:
https://expense.example.org/saml/acs

IdP Entity ID:
https://sso.example.org/realms/workforce

IdP SSO endpoint:
https://sso.example.org/realms/workforce/protocol/saml
```

In a response sent from the Keycloak IdP to the Expense SP:

- Expected Audience is Expense's Entity ID.
- Recipient of the bearer subject confirmation is usually Expense's ACS.
- Destination of the Response is the endpoint receiving the response per the flow, in this example that ACS.
- Issuer is the issuing IdP identity per trust configuration.

If an `AuthnRequest` travels in the opposite direction, its Destination is the IdP SSO endpoint. There is no single Destination value shared across all messages of a SAML relationship.

## 2. Audience: restricting who can consume the assertion

Audience appears inside the assertion's conditions, typically via:

```xml
<saml:Conditions
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    NotBefore="2026-11-30T04:00:00Z"
    NotOnOrAfter="2026-11-30T04:05:00Z">
  <saml:AudienceRestriction>
    <saml:Audience>urn:example:applications:expense:prod</saml:Audience>
  </saml:AudienceRestriction>
</saml:Conditions>
```

Audience is not a list of users or roles. It restricts which entities are permitted to rely on the assertion.

If an SP receives an assertion whose Audience targets a different application, a valid signature does not make that assertion valid for the current SP. This is a vital constraint to prevent authentication results for one application from being accepted at another application unintended by the IdP.

### 2.1. Audience is usually the Entity ID, not the response-receiving URL

If the SP Entity ID is a URN, Audience can be that URN even though the ACS is an HTTPS URL.

Common mistake:

```text
SP Entity ID:
urn:example:applications:expense:prod

Value mistakenly configured as Audience:
https://expense.example.org/saml/acs
```

Two values can only be treated as identical if the design genuinely uses the same string for Entity ID and endpoint. Never infer equivalence simply because both belong to one application.

Do not use substring matching, domain prefixes, or arbitrary trailing-slash stripping to decide whether Audience matches. Use the exact identifier agreed upon in the trust configuration.

### 2.2. Multiple AudienceRestriction elements have specific semantics

Within a single `AudienceRestriction`, multiple Audience values express acceptable target alternatives under that condition. When multiple `AudienceRestriction` elements exist, all restriction conditions must be satisfied simultaneously.

Think of it as:

```text
One AudienceRestriction containing A and B:
  entity must match A or B under this condition.

Two AudienceRestrictions, one containing A and one containing B:
  entity must satisfy both the first restriction and the second restriction.
```

Never flatten all Audiences across all restrictions into a single list and accept if any element matches. Doing so can weaken the condition expressed by the IdP.

Accepting multiple identifiers or aliases for an SP must be designed explicitly. Do not add another system's Audience just to make a configuration error go away.

## 3. Recipient: constraint on subject confirmation

In Web Browser SSO using bearer confirmation, Recipient typically appears in `SubjectConfirmationData`:

```xml
<saml:SubjectConfirmation
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    Method="urn:oasis:names:tc:SAML:2.0:cm:bearer">
  <saml:SubjectConfirmationData
      Recipient="https://expense.example.org/saml/acs"
      InResponseTo="_request-001"
      NotOnOrAfter="2026-11-30T04:05:00Z" />
</saml:SubjectConfirmation>
```

Recipient is neither the IdP's Entity ID nor the user's email. It is a constraint telling the receiver whether this confirmation may be presented at the current endpoint.

During verification, check one complete, profile-compliant subject confirmation. Do not take a valid Recipient from a first confirmation and a valid expiration from a second confirmation to fabricate a pass that no single confirmation actually meets.

### 3.1. Recipient and ACS must be consistent

If the registered ACS is:

```text
https://expense.example.org/saml/acs
```

but Recipient is:

```text
https://expense.example.org/saml/acs-old
```

then investigate the configuration instead of disabling Recipient verification. The IdP may be using stale metadata, the SP may be advertising the wrong endpoint, or a proxy may make the public address differ from the configured one.

### 3.2. InResponseTo does not replace Recipient

`InResponseTo` correlates the confirmation or response with a pending `AuthnRequest`. It answers a different question than Recipient.

A matching request ID does not mean any endpoint is allowed to receive the assertion. Conversely, a matching Recipient does not prove the response belongs to the login the browser is currently performing.

For SP-initiated flows, verify request correlation per policy and profile. For IdP-initiated flows with no corresponding request, dedicated configuration and controls are needed; never fabricate a fake request ID or skip all other checks to accept the response.

## 4. Destination: target of the protocol message

Destination typically appears on protocol messages such as `AuthnRequest` or `Response`:

```xml
<samlp:Response
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    ID="_response-001"
    Version="2.0"
    IssueInstant="2026-11-30T04:00:10Z"
    Destination="https://expense.example.org/saml/acs"
    InResponseTo="_request-001">
  <!-- Contents omitted -->
</samlp:Response>
```

Destination helps the receiver detect when a message was delivered to an address different from the issuer's intent.

Distinguish:

- Destination on `AuthnRequest` points to the IdP endpoint.
- Destination on `Response` points to the SP endpoint receiving the response.
- Recipient belongs to subject confirmation inside the assertion.

In a simple flow, Response's Destination and Recipient may both be the ACS. Even with identical values, they sit at different layers and are not a reason to skip a check required by profile or policy.

Mandatory presence rules and how Destination is validated depend on message type, binding, profile, and applicable policy. Never treat a missing value as meaning "deliverable anywhere." Use product-supported behavior that satisfies the integration policy.

## 5. A Response illustrating full context

The example below highlights the fields to read. Signatures and several details are omitted, so this is not a message to accept in a real system.

```xml
<samlp:Response
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_response-001"
    Version="2.0"
    IssueInstant="2026-11-30T04:00:10Z"
    Destination="https://expense.example.org/saml/acs"
    InResponseTo="_request-001">
  <saml:Issuer>https://sso.example.org/realms/workforce</saml:Issuer>
  <samlp:Status>
    <samlp:StatusCode Value="urn:oasis:names:tc:SAML:2.0:status:Success" />
  </samlp:Status>
  <saml:Assertion
      ID="_assertion-001"
      Version="2.0"
      IssueInstant="2026-11-30T04:00:10Z">
    <saml:Issuer>https://sso.example.org/realms/workforce</saml:Issuer>
    <saml:Subject>
      <saml:NameID Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent">
        opaque-user-reference
      </saml:NameID>
      <saml:SubjectConfirmation Method="urn:oasis:names:tc:SAML:2.0:cm:bearer">
        <saml:SubjectConfirmationData
            Recipient="https://expense.example.org/saml/acs"
            InResponseTo="_request-001"
            NotOnOrAfter="2026-11-30T04:05:10Z" />
      </saml:SubjectConfirmation>
    </saml:Subject>
    <saml:Conditions
        NotBefore="2026-11-30T03:59:40Z"
        NotOnOrAfter="2026-11-30T04:05:10Z">
      <saml:AudienceRestriction>
        <saml:Audience>urn:example:applications:expense:prod</saml:Audience>
      </saml:AudienceRestriction>
    </saml:Conditions>
    <saml:AuthnStatement
        AuthnInstant="2026-11-30T03:57:00Z"
        SessionIndex="_idp-session-example"
        SessionNotOnOrAfter="2026-11-30T12:00:00Z">
      <saml:AuthnContext>
        <saml:AuthnContextClassRef>
          urn:oasis:names:tc:SAML:2.0:ac:classes:PasswordProtectedTransport
        </saml:AuthnContextClassRef>
      </saml:AuthnContext>
    </saml:AuthnStatement>
  </saml:Assertion>
</samlp:Response>
```

The example has differing timestamps because they describe different events and limits. Never use one future timestamp to excuse another condition that has already expired.

## 6. Understanding time fields accurately

| Field | Meaning | Should not be misread as |
|---|---|---|
| Response or Assertion `IssueInstant` | Time the corresponding message was issued | Default expiration of all components |
| Conditions `NotBefore` | Timestamp before which the assertion may not be used per this condition | Time the user entered a password |
| Conditions `NotOnOrAfter` | Timestamp from which the assertion is no longer valid per this condition | An inclusive end bound |
| SubjectConfirmationData `NotOnOrAfter` | Time limit of the corresponding confirmation | A value automatically overriding all Conditions |
| AuthnStatement `AuthnInstant` | Time the described authentication event occurred | Time the assertion was just issued |
| AuthnStatement `SessionNotOnOrAfter` | Limit related to the described session when applicable | Permission to reuse the assertion until that time |

In the example, the user authenticated at 03:57 while the assertion was issued at 04:00:10. This can happen when the IdP reuses an existing session. Do not automatically infer that issuing a fresh assertion means the user just performed fresh MFA.

If the application requires recent authentication or a specific assurance level, design requests and check authentication context, authentication time, and relevant policies. Assertion age and authentication event age are two different concepts.

### 6.1. Time intervals have an exclusive upper bound

Without clock skew, a `Conditions` interval is checked as:

```text
NotBefore <= current time < NotOnOrAfter
```

At the exact instant `NotOnOrAfter`, the condition is no longer valid.

Example:

```text
NotBefore:     2026-11-30T04:00:00Z
NotOnOrAfter:  2026-11-30T04:05:00Z
```

| Receiver time | Result for above interval alone, excluding skew |
|---|---|
| 03:59:59Z | Not yet valid |
| 04:00:00Z | Within interval |
| 04:04:59Z | Within interval |
| 04:05:00Z | Expired |

### 6.2. Must satisfy all applicable limits

If `Conditions` permits up to 04:05 yet confirmation permits only up to 04:03, you cannot use 04:05 to accept confirmation at 04:04.

Conversely, a still-valid confirmation cannot extend expired `Conditions`. The receiver must enforce all applicable conditions for the assertion and confirmation it uses.

For bearer subject confirmation in Web Browser SSO, do not manually add `NotBefore` to `SubjectConfirmationData` just to mirror `Conditions`. The profile has specific rules on bearer confirmation attributes; general XML schema allowing something does not mean every attribute fits every profile.

## 7. Clock skew: controlled clock tolerance

Machines can drift slightly in time. Receivers may support a small tolerance called **clock skew**.

A conceptual way to express the check with tolerance `δ` is:

```text
current time + δ >= NotBefore
and
current time - δ < NotOnOrAfter
```

This is a model for understanding tolerance impact. Exact application must be verified against the product and version in use.

With a window from 04:00 to before 04:05 and 30 seconds of skew, the acceptance window extends on both ends per that mechanism. This absorbs minor drift while also widening the window during which a message can be accepted.

### 7.1. Do not use large skew to mask infrastructure problems

Responses frequently rejected as stale can stem from:

- Wrong IdP or SP clock.
- Machine lacking proper time synchronization.
- User lingering too long on an intermediate page.
- Queues or network introducing delay.
- Testing tools replaying an old message.
- Timestamps generated or interpreted incorrectly.

Increasing skew to many minutes or hours masks root causes and weakens timing policies. Fix clock sync, latency, or lifetime settings before considering tolerance adjustments.

### 7.2. Use UTC when comparing

The `Z` suffix in examples denotes UTC. Operational dashboards may show local time, whereas assertions use UTC.

When comparing, normalize to the same time standard using timezone-aware data types. Never compare local time strings or manually add/subtract a fixed hour offset in SAML handling code.

With multi-node clusters, verify time across the entire cluster. One drifting node can cause intermittent errors depending on how the load balancer routes requests.

## 8. Assertion lifetime is not the lifetime of all sessions

A single login can involve multiple lifecycles:

```mermaid
flowchart LR
    A[Session at Keycloak IdP] --> B[Issue SAML assertion]
    B --> C[SP validates assertion within validity window]
    C --> D[Create application session]
    D --> E[Apply SP idle, max, and logout policies]
```

`Conditions` restricts assertion usage, especially at authentication intake. It does not automatically reset the application's entire session policy to the same timestamp.

`SessionNotOnOrAfter`, if present and enforced, provides a session-related constraint inside the authentication statement. The application must still handle it per its profile and policy.

Key consequences to remember:

- An expired assertion must not be reused to create a new session.
- A validly created application session is not necessarily deleted the instant `Conditions` expires.
- The Keycloak session and the application session are two distinct states.
- Changing assertion lifetime does not automatically implement global logout or permission revocation in the application.

Separately design idle timeouts, maximum lifetimes, Single Logout if used, and permission revocation handling per system requirements.

## 9. Replay protection needs more than a short lifetime

A still-valid assertion can be re-submitted within the permitted window. Therefore, short lifetimes reduce exposure yet do not replace replay protection.

In SP-initiated flows, mechanisms that usually work together include:

- Unpredictable Request IDs stored in pending login state.
- Checking `InResponseTo` matches the request and browser context.
- Ensuring a response or assertion is used only once per policy.
- Recording used markers scoped appropriately by issuer and ID.
- Atomic handling so two concurrent requests cannot both accept the same message.

Replay caches must work properly across clusters. If two nodes maintain completely isolated caches without compensation, the same message could be attempted against different nodes.

Marker retention time must cover the entire window during which the message could still be accepted, including policy skew. Do not purge markers prematurely while the assertion could still be valid.

Never mark an account logged in merely because a request ID matches before completing verification. State consumption and session creation must be designed to both prevent replay and avoid inconsistent state when checks fail.

## 10. Verification responsibilities when using Keycloak

### 10.1. Keycloak is the IdP for an application

Keycloak generates responses per SAML client and realm policy. The SP application is where received message conditions are verified.

Verify:

- Whether the SP Entity ID in client settings matches expected Audience.
- Whether ACS, binding, and public URLs match Destination and Recipient.
- Which timestamps in actual XML are produced by the relevant lifetime settings.
- Whether the SP has appropriate clock skew and accurate clocks.
- Whether the SP implements replay protection and pending request management.

Do not assume an option named similarly to token or session lifespan affects every SAML field. Setting names and how they map into messages can vary by version; consult documentation for the deployed version and inspect test XML.

### 10.2. Keycloak is the SP when brokering to an external IdP

Keycloak receives responses at the broker relationship's ACS. In that case, confirm:

- The external IdP uses the exact Entity ID Keycloak publishes as SP for that relationship.
- Recipient and Destination point to the public broker endpoint for the exact alias.
- Signature and issuer verification policies are configured properly.
- Clock skew, if configurable, has clear units and scope.
- Keycloak nodes have consistent time.

An Audience error in a broker relationship should not be fixed by editing the Entity ID of an unrelated SAML client in the realm. First identify the right direction and trust relationship.

## 11. Proxies and multiple ACS endpoints cause subtle errors

Suppose users access:

```text
https://expense.example.org/saml/acs
```

yet the application behind the proxy sees itself as:

```text
http://expense-internal:8080/saml/acs
```

If the handler uses the wrong URL to validate Recipient or Destination, a response matching the public address can be rejected.

The fix is properly configuring public addresses, hostnames, and proxy trust mechanisms per platform. Trust headers only from authorized proxies; never construct verification URLs from arbitrary client-supplied headers.

If an SP has multiple ACS endpoints, each must be explicitly registered with its corresponding binding. Never relax the check to "same domain is fine," because different paths can belong to different applications or trust levels.

Redirecting from an old ACS to a new ACS also does not make the message valid for the new address. Update metadata and partner configurations instead of relying on out-of-protocol redirects.

## 12. Workflow for inspecting a rejected response

### Step 1: Identify who is rejecting

An application rejecting Keycloak's response differs from Keycloak's broker rejecting an external IdP's response. Record realm, client or alias, versions, and actual endpoints.

### Step 2: Inspect the message using authorized data

Collect test messages and appropriate logs. Protect SAML Responses because they can contain personal data and still-valid authentication data. Never put real messages onto unapproved public decoding tools.

### Step 3: Cross-check identifiers and endpoints

Build a small table:

```text
Received Issuer      ↔ Trusted IdP Entity ID
Received Audience    ↔ Accepted SP Entity ID
Received Recipient   ↔ Valid confirmation ACS
Received Destination ↔ Flow receiving endpoint
InResponseTo         ↔ Pending AuthnRequest, when applicable
```

Compare values strictly, including scheme, hostname, and path per policy. Never strip mismatching parts manually just to make them look alike.

### Step 4: Cross-check timestamps

Record `IssueInstant`, `Conditions`, `SubjectConfirmationData`, and UTC time at the receiving node. Determine the actual skew applied.

If multiple confirmations exist, verify one complete confirmation per profile. If multiple conditions exist, do not overlook conditions not highlighted prominently by a tool.

### Step 5: Inspect request correlation and replay

Check whether the request is still pending, was already consumed, matches the browser session, and whether the same assertion already hit another node.

### Step 6: Fix the root cause and re-test

Update metadata, endpoints, Entity ID, clock sync, or configuration at the right layer. Never drop Audience, Recipient, Destination, or timing checks as a generic fix.

## 13. Designing independent tests for each constraint

| Test case | Expected outcome |
|---|---|
| Valid signature, Audience, endpoint, time, and request | Accepted per policy and creates session for right user |
| Audience belongs to another SP | Rejected |
| Recipient outside allowed ACS | Rejected per profile and policy |
| Destination wrong endpoint | Rejected per applicable constraint |
| Time before NotBefore beyond skew | Rejected |
| Time at or after NotOnOrAfter beyond skew | Rejected |
| Conditions still valid yet confirmation expired | Invalid confirmation rejected |
| Confirmation still valid yet Conditions expired | Assertion rejected |
| InResponseTo mismatches request in SP-initiated flow | Rejected |
| Replaying an already consumed message | Does not create an extra session violating policy |
| Same message sent to two nodes concurrently | Does not bypass replay protection due to different nodes |
| IdP-initiated when system disallows it | Not treated as response to a valid request |

When modifying a field inside signed XML, the signature can also become invalid. A signature rejection does not prove that the Audience or timing validator was tested independently.

To test each condition, use authorized test environments and tools to generate properly signed messages for each scenario, or use product test capabilities. Never disable signatures in production to create test conditions.

Boundary time tests require controlling test clocks or verification time via appropriate tools. Never alter production server clocks to test an expired assertion.

## 14. Common misconceptions

### "If the signature is valid, the other fields don't matter"

A signature proves the message was not altered against the signer's intent under the chosen trust model. It does not prove the message is meant for every SP or valid forever.

### "Audience and Recipient must always be equal"

Audience is usually the Entity ID, while Recipient is usually an endpoint. They match only when a design happens to use the same string for both.

### "Assertion expiration logs the user out"

Assertion validity and application session lifecycles serve different roles. Session and logout policies must be implemented separately.

### "A recent IssueInstant means the user just typed a password"

An IdP can issue assertions based on an existing authentication session. Inspect `AuthnInstant` and authentication context when freshness or authentication assurance is required.

### "Increasing skew solves all expiration errors"

Large skew widens the acceptance window and can mask clock errors or replay. Measure and fix root causes first.

### "Redirecting to the new endpoint is enough after changing ACS"

Endpoints in messages must still match new policies and settings. HTTP redirects do not replace updating SAML relationships.

## 15. Exercise in reading and evaluating conditions

An SP has Entity ID `urn:example:reporting:prod` and ACS `https://reports.example.org/saml/acs`. It receives an assertion with:

```text
Audience:                         urn:example:reporting:prod
Recipient:                        https://reports.example.org/saml/acs
Response Destination:             https://reports.example.org/saml/acs
Conditions NotBefore:             2026-11-30T08:00:00Z
Conditions NotOnOrAfter:          2026-11-30T08:05:00Z
Confirmation NotOnOrAfter:        2026-11-30T08:03:00Z
AuthnInstant:                     2026-11-30T07:30:00Z
SessionNotOnOrAfter:              2026-11-30T16:00:00Z
Current time at SP:               2026-11-30T08:04:00Z
Clock skew:                       30 seconds
```

Assuming the signature is valid and request correlation matches, answer:

1. Does Audience match the SP? Why is it not compared against the ACS?
2. Is the confirmation still valid at the current time?
3. Does a distant `SessionNotOnOrAfter` allow the assertion to be accepted again?
4. Would a recent `IssueInstant`, if present, prove the user just authenticated at 08:04?
5. What checks must be performed if this same message was already used previously?
6. If a proxy makes the application see an internal hostname, which layer needs fixing?

Evaluation must rely on all applicable conditions. A message should only be used to establish a session when it comes from the right issuer, targets the right audience, lands at the right endpoint, arrives at the right time, and fits the right login context.