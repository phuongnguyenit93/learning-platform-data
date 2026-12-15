# Attribute authority — Authoritative sources asserting attributes

## 1. Why knowing an attribute's value is not enough

An application receives data:

```json
{
  "department": "Finance",
  "employmentStatus": "ACTIVE",
  "approvalLimit": 500000000
}
```

The values appear sufficient to evaluate permission to approve an expenditure. Yet before using them, the application must answer: who asserts these values, is that party authorized to confirm them for the evaluated identity, and what point in time does the data reflect?

If department was entered by the user themselves, it may suit displaying an unverified profile, yet it is insufficient to grant financial permissions. If approvalLimit is published by a limit-management service under an approved integration, it can become evidence for an authorization condition.

**Attribute authority** is the role of a party issuing or providing assertions about attributes. For a relying party to use those assertions in IAM, the relying party must establish which attributes, subjects, and specific scopes this source holds authority over. Merely calling something an authority does not create global trust.

In this lesson, the concept is used to analyze identity data sources and trust relationships between systems. In the SAML context, Attribute Authority is also a specific protocol term: an entity that generates attribute assertions. [OASIS — SAML 2.0 Glossary](https://docs.oasis-open.org/security/saml/v2.0/saml-glossary-2.0-os.pdf)

The critical question is not just "what value does the attribute have?" but also "on what authority and evidence is this value accepted?"

## 2. Roles that must be distinguished

One system may simultaneously manage data, issue tokens, and decide permissions. That is an implementation choice; in terms of responsibilities, roles must be separated to prevent confusion.

| Role | Responsibility | Example |
| --- | --- | --- |
| Canonical data source in a scope | Manage values recognized by the organization as canonical | HR system managing employment status |
| Attribute authority | Assert attributes within a scope accepted by receivers | Service supplying HR status to apps |
| Authentication party | Confirm authentication event or credential control | IdP confirming a user logged in |
| Message issuer | Issue tokens or assertions carrying data | Broker aggregating data and signing tokens |
| Synchronizer or mapper | Copy, transform, or map data | Connector from HR to directory |
| Policy information provider | Supply attributes needed for decisions | Service looking up groups and limits |
| Policy decision point | Evaluate policies | Service deciding whether an expense is approved |
| Policy enforcement point | Enforce allow or deny | API checking decisions before committing transactions |

In XACML, the PIP supplies attribute values, the PDP evaluates policies, and the PEP enforces decisions. These roles distinguish supplying facts from deciding permissions. [OASIS — XACML 3.0](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html)

A PIP may query or aggregate from multiple authorities. Data passing through a PIP does not automatically make every upstream source authoritative. Similarly, a token signer may re-issue data from another system; you must know to what extent that party verifies or simply relays the data.

### 2.1. Successful authentication does not confirm all attributes

What a user's successful login proves depends on the authentication mechanism and federation contract. That result does not by itself prove the user belongs to Finance, administers production servers, or holds a high approval limit.

In SAML, Authentication Authority and Attribute Authority are two distinct roles regarding the kinds of assertions created. One deployment may fulfill both roles, yet attribute authority should not be inferred merely from providing login. [OASIS — SAML 2.0 Glossary](https://docs.oasis-open.org/security/saml/v2.0/saml-glossary-2.0-os.pdf)

### 2.2. Providing facts is not the same as granting final access

An HR service saying "Lan is active" does not mean Lan may view all payroll records. A limit service saying "Lan has limit X" does not decide Lan may approve an expense she created herself.

The application must still combine facts with action, resource, tenant scope, and business constraints.

## 3. Authority is tied to attributes and scope

One source can have authority over one attribute yet lack authority over another.

Example assignment table designed by an organization:

| Attribute | Accepted source | Scope | Cannot be replaced by |
| --- | --- | --- | --- |
| Employment status | HR system | Organization-managed personnel | User-editable profile |
| App group membership | Entitlement management service | Groups mapped into the app | Client-sent group list |
| Approval limit | Financial delegation system | Defined transaction types and tenant | Job title in email |
| Device posture | Device management system | Registered devices | `deviceCompliant` flag from browser |
| Document owner | Document management service | Exact queried document | `ownerId` in document-edit request |
| Display language | User | That exact user's preference | Need not be used to grant privileges |

This table is a responsibility-design example, not a mandatory rule that every enterprise must use HR for the exact same attribute set.

A trust relationship can be expressed as:

```text
Application accepts:
  source = hr-core
  attribute = employmentStatus
  target = personnel linked to internal profile
  scope = organization A
  semantics = employment status per agreed catalog
  condition = valid evidence and fresh enough for operation
```

Avoid overly broad relationships like "trust all attributes from source X." An internal source granted too broad a scope can assert privileges it has no business responsibility to manage.

### 3.1. Authority is a relationship with the receiver

A partner may be the canonical source for its own employees. The enterprise's application must still decide which partner attributes it recognizes and for which permissions they are used.

A partner confirming "this person is a system administrator of the partner" does not create platform administration rights for the enterprise. The two "administrator" concepts across two domains can have completely different meanings and scopes.

### 3.2. Identical attribute names do not guarantee identical meaning

Two sources both returning `status: ACTIVE` may be talking about:

- Account is not locked.
- Employment contract is active.
- Project member is active.
- Device just passed a check.
- Temporary privilege was activated.

Collapsing everything into `active = true` can cause policies to mis-evaluate. Clear attribute names or namespaces, data types, and agreed value catalogs are needed.

## 4. Attribute quality and data contracts

An integration needs more description than API URLs and field names. NIST SP 800-205 focuses on considerations when deploying attributes for access control systems, where standardizing and managing attributes are responsibilities that must be defined. [NIST SP 800-205](https://csrc.nist.gov/pubs/sp/800/205/final)

For an attribute used in authorization, the contract should answer:

| Item | Question |
| --- | --- |
| Definition | What exact event or state does the attribute reflect? |
| Subject | Which user, account, device, or workload does it belong to? |
| Data type | String, number, timestamp, or multi-valued set? |
| Units | Which currency for limits, which unit for measurements? |
| Value set | How are `ACTIVE` and `SUSPENDED` interpreted? |
| Source | Who manages it, who may edit it, and who issues assertions? |
| Scope | Which org, tenant, or resource types does it hold for? |
| Timing | When observed, when effective, and when expired? |
| When missing | How does missing data differ from negative values? |
| Conflicts | Which source is chosen and when must conflicts be reported? |
| Transformation | Is it mapped or computed from other data? |
| Lifecycle | How are error corrections, revocations, and source changes handled? |

For example, `approvalLimit = 500000000` is insufficient without knowing whether it is VND or another currency, which transaction types it applies to, and whether it is tenant-scoped.

### 4.1. Self-declaration can be valid for the right purpose

Not every user-declared attribute is useless. Users can be an appropriate source for display language or preferred UI name, if the application permits it.

What must be avoided is promoting a self-declared attribute to a purpose requiring stronger evidence without a verification step. A company name on a personal profile does not prove an employment relationship to grant enterprise data access.

### 4.2. Management metadata does not create control by itself

Writing `authoritative: true` in JSON or a connector description does not make data canonical. Actual controls over the source, edit rights, message verification, and receiver-accepted scope are required.

Similarly, marking a field read-only on an API describes only a write rule on that interface. It does not prove the value cannot be altered from another source or is always business-accurate.

## 5. Attaching attributes to the right subject

A trusted authority can still provide data that the application attaches to the wrong person. Therefore, source authority must accompany accurate subject correlation.

Suppose there are two systems:

```text
IdP:
  issuer = login-company-a
  subject = user-145

HR:
  employeeId = employee-820
```

The application needs a managed linking relationship between the two keys. Never conclude they are the same person solely from matching display names or an email address the user can change.

Error-prone situations:

- Two organizations have accounts with the same local identifier portion.
- Emails are changed or reassigned.
- One person holds both an employee account and a guest account.
- A service account is named similarly to an employee.
- Synced data uses the wrong foreign key.

For example, a valid response from HR about employee-820 does not prove employee-820 is the person calling the API. This link must be verified per the integration model.

### 5.1. Distinguishing the subject from the caller

A service may call an attribute API on behalf of a user. The direct caller is the service; the subject the data describes is the user.

The API must check whom and which attributes that service is allowed to look up. Requiring only that the caller be logged in and then allowing lookup of anyone's attributes permits overly broad data collection.

### 5.2. Distinguishing user attributes from session attributes

"This person is an employee" and "this session satisfied a required authentication method" are not the same type of fact. A session attribute should not be copied into a permanent user attribute.

Similarly, device posture needs binding to the exact device or access session. Using one machine's check result to accept every session of that person can defeat the protection policy intended to require.

## 6. Attribute evidence and provenance

An internal structure can retain values alongside source info:

```json
{
  "subjectKey": {
    "issuer": "https://login.example.test",
    "subjectId": "user-145"
  },
  "attributeKey": "urn:example:workforce:employment-status",
  "value": "ACTIVE",
  "sourceAuthority": "hr-core",
  "scope": "organization-a",
  "observedAt": "2026-11-26T02:00:00Z",
  "validFrom": "2026-11-01T00:00:00Z",
  "evidenceRef": "hr-observation-582",
  "state": "AVAILABLE"
}
```

This is an illustrative application model, not a standard schema of SAML, OIDC, or SCIM. Fields carry security value only when created and controlled by trusted architectural components.

Distinguish:

- `sourceAuthority`: the source the system confirmed holds responsibility for the attribute.
- Token or response publisher: the component producing the message the application directly receives.
- `observedAt`: observation time per contract, not necessarily when the attribute first became true.
- `validFrom`: when the value begins applying, if the source provides this meaning.
- `evidenceRef`: investigation reference, not self-validating cryptographic proof.
- `state`: present, missing, unverifiable, or conflicting outcome per defined model.

A string `sourceAuthority = hr-core` sent by a client does not prove data came from HR. Even inside a signed message, the receiver must know under what trust relationship the signer may assert that provenance.

Provenance metadata helps trace data through copies and transformations. It does not replace source controls and verification duties.

## 7. A verification chain before using attributes

Do not pass every received datum straight into authorization functions. Processing can be separated into steps:

```mermaid
flowchart TD
    A["Message or lookup result"] --> B["Verify per protocol and trusted channel"]
    B --> C["Bind to exact subject and scope"]
    C --> D["Check source permitted to assert attribute"]
    D --> E["Validate type, semantics, and freshness"]
    E --> F["Build internal evidence with provenance"]
    F --> G["Evaluate policy on action and resource"]
    G --> H["Enforce and record decision"]
```

Detailed execution order may vary, yet each responsibility must be addressed. For example:

1. Verify the message using the integration's exact mechanism, rather than merely decoding payloads.
2. Confirm data refers to the exact identity or resource under evaluation.
3. Check the source is recognized for that exact attribute and scope.
4. Parse values per defined schema.
5. Check whether values meet the operation's timing requirements.
6. Only then use them as policy facts.

### 7.1. Channel protection and data authority are two different things

A TLS connection to an authenticated service protects and identifies the channel per configuration. It does not prove that service has authority to grant every attribute.

Similarly, a valid token signature proves authenticity and integrity under the verification mechanism used. It does not guarantee the value is business-accurate, still fresh, or accepted by the receiver for the evaluated permission.

For instance, a partner login provider signs `platformAdmin = true`. The application may verify the partner's signature accurately yet still reject using that claim for platform-wide admin access if no approved mapping exists.

### 7.2. Trust does not begin with self-declared data

Applications need managed configuration or trust-establishment mechanisms to know which sources are accepted. Never let a message choose an arbitrary issuer, supply its own key, and treat verification with that key as sufficient.

A new issuer or source must be onboarded via a system-appropriate workflow. Reachability of a public endpoint does not mean the application recognizes that endpoint's authority.

## 8. Attribute authority in SAML

SAML has statements describing different types of information. `AttributeStatement` represents attributes about an assertion's subject; the protocol also has `AttributeQuery` to query attributes. [OASIS — SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf)

In one deployment, the IdP may send attributes alongside login results. Another deployment may run a separate authority service for queries. Not every application needs an independent AA server just to manage attribute sources clearly.

When receiving SAML attributes, applications must attend both to validating assertions per applicable profile and to the semantics of trusted attributes:

| Check group | Example item to confirm |
| --- | --- |
| Message | Do issuer and protection mechanisms match established trust? |
| Recipient | Is the assertion used for the right application and flow? |
| Subject | Do attributes bind to the exact logged-in or queried identity? |
| Timing and conditions | Are the assertion's acceptance conditions satisfied? |
| Attributes | Do names, name formats, value types, and scopes match contract? |
| Authority | Is this source authorized to assert those attributes for this receiver? |

These items are an analytical framework; detailed checks must follow the actually deployed SAML profile. Never replace a protocol-verification library by parsing a few XML fields and finding the expected attribute name.

An assertion can carry contributions from multiple backend systems. If an application trusts only the final issuer, define what responsibility that final issuer assumes: verifying provenance, merely relaying, or performing approved mappings. That responsibility must belong to the integration contract.

## 9. Claims Provider and attribute sources in OIDC

OIDC has claims directly asserted by the OpenID Provider. It also describes aggregated claims and distributed claims from other Claims Providers; the latter two are optional capabilities. Data can be bundled alongside or referenced for retrieval from another source. [OpenID Connect Core — Claim Types](https://openid.net/specs/openid-connect-core-1_0.html#ClaimTypes)

This illustrates that the issuer of login information and the source of every attribute do not necessarily coincide.

When designing integrations, resolve:

- Which Claims Providers are accepted for needed attributes.
- Linking relationships between identifiers across sources.
- Verification and retrieval mechanisms required by the profile.
- What the application does when a requested claim is not returned.

Do not assume local identifiers at two Claims Providers can be compared directly. Applications must correlate subjects per contract rather than matching arbitrarily by email.

### 9.1. Scopes requesting data do not create business permissions

Being permitted to receive a claim does not mean that claim grants resource rights. Consent to share profile details does not grant the profile source authority over the application's privileges.

For example, a client may fetch name and department for display. To use department for accessing confidential documents, the receiver must additionally evaluate source, trustworthiness, and corresponding policies.

### 9.2. Right token type and right purpose

Data received through a login flow should not be used arbitrarily in place of API authorization info. Follow the roles of ID tokens, access tokens, and endpoints in the integration.

Nor should one assume every token carries full provenance for every attribute. If a token carries only normalized values without provenance, receivers must rely on agreed issuer responsibilities or use another lookup path when operations demand stronger evidence.

## 10. SCIM, synchronization, and data replicas

SCIM defines schemas for exchanging resources such as User and Group. Passing data over SCIM does not prove the sending system is the canonical source for every field. Write rights and responsibilities of each party must be governed by integration contracts. [IETF — RFC 7643](https://www.rfc-editor.org/rfc/rfc7643.html)

Suppose data flows along the chain:

```text
HR system
  -> directory
  -> provisioning connector
  -> application local profile
```

The application receives data from the connector, yet the canonical source for employment status may remain HR. Directory and connector are responsible for transport, mapping, and updating per design.

Questions to clarify:

1. Which fields are owned by external sources?
2. May application administrators edit those fields on the local copy?
3. If edited, does the next sync overwrite, flag conflict, or preserve a specific value?
4. What does a missing field mean per operation type?
5. When the canonical source removes or edits data, which copies must update?
6. How are version and timestamp trails stored at each step?

A value in a local database does not become a canonical source simply because policies read it directly. If it is a lagging replica, that property must be factored into decisions.

### 10.1. Avoid multiple writers without rules

If both HR and users edit department without defined ownership, values can flip with the last write. If department drives automatic group grants, data conflicts become permission conflicts.

Display attributes chosen by users can be separated from HR attributes used for permissions. Specific separation depends on the product, yet each field's purpose and authority must remain clear.

## 11. Derived attributes must preserve computation accountability

An attribute need not be stored verbatim at one authority; it can be computed from multiple facts.

Example created by an application:

```text
invoiceApprovalEligible =
    employmentStatus is ACTIVE from HR source
    AND has approval permission confirmed by delegation system
    AND limit satisfies the evaluated transaction type
```

The source producing the derived attribute is responsible for the logic, input data, and scope of the result. It should not be represented as though the entire conclusion were asserted by a single upstream source.

A provenance record might store:

```json
{
  "attributeKey": "urn:example:finance:approval-eligibility",
  "value": true,
  "producedBy": "approval-eligibility-service",
  "ruleVersion": "eligibility-rule-7",
  "scope": "tenant-a/invoice-approval",
  "inputEvidenceRefs": [
    "employment-observation-582",
    "delegation-observation-910",
    "limit-observation-235"
  ]
}
```

This is an illustrative structure, not an identity federation standard. It separates who confirmed facts from who holds responsibility for authorizing the transformation.

Common mistakes:

- Converting self-declared values into permission claims while dropping source labels.
- Collapsing multiple status types into one boolean.
- Dropping currency units when forwarding limits.
- Expanding groups without retaining derivation info.
- Renaming attributes so receivers think they carry wider scope.
- Reusing derived results after a critical input has expired.

Not every provenance detail needs sending to every client. Systems must keep sufficient trails at responsible components for investigation and permission governance.

### 11.1. Consistency across inputs

Data from multiple sources can reflect different points in time. Policies must specify when such skew is acceptable and when re-reading or extra checks are required.

Do not mechanically demand identical timestamps across all inputs. What must be protected are business invariants—such as ensuring someone whose duty ended cannot continue using a cached delegation right.

## 12. Handling conflicting sources

Suppose:

```text
HR source: employmentStatus = TERMINATED
App profile: employmentStatus = ACTIVE
```

If HR is designated the canonical source and the app profile is only a replica, do not merge both values and pick `ACTIVE` for convenience.

A resolution mechanism can distinguish:

| Situation | Handling direction per design |
| --- | --- |
| Canonical source and replica differ | Check lag, update, or stop using replica if overdue |
| Two sources manage different subject types | Choose source per defined subject domain |
| Two sources have different scopes | Preserve scope; never merge into global rights |
| Canonical source unreachable | Handle missing evidence per operation requirements |
| Two equally authorized sources disagree | Report conflict or apply approved resolution rule |
| Self-declared source conflicts with verified source | Never promote self-declared source to replace protected attribute |

### 12.1. Why a newer timestamp may not win

A less-authoritative source can return fresher data. A recent timestamp from a user profile cannot override financial limits confirmed by a delegation-management source.

Even within one source, know what the timestamp represents: observation time, message issuance time, or effective time. If version numbers exist, compare only per source guarantees; never compare two independent systems' counters as if they share one scale.

### 12.2. Do not use a weaker fallback source to open permissions

A fallback source can be appropriate if approved with identical semantics and assurance. Yet when HR fails, substituting a user-entered department is not an equivalent fallback.

When an operation requires mandatory evidence that is unavailable, handle that missing state explicitly rather than swapping sources to keep allowing access.

## 13. Freshness, validity windows, and revocation

Separate at least three timestamps:

- When an event or state begins taking effect.
- When a component observes the value.
- When a token or response containing the value is issued.

Hypothetical example:

| Time | Event |
| --- | --- |
| 09:00 | Directory replica observes employee is active |
| 09:05 | HR source records effective termination |
| 09:08 | IdP issues token based on un-updated replica |
| 09:10 | Application receives new token and evaluates permissions |
| 09:12 | Directory receives change from HR source |

A token issued at 09:08 does not make the 09:00 observation fresher. If an operation requires HR status near execution time, the application must know which source and mechanism meet that requirement.

### 13.1. Freshness depends on the operation

A long-cached display name may only delay UI updates. Stale privilege status or approval limits can let an operation succeed after rights were removed.

Systems can set different freshness requirements by attribute type and action. You do not need direct source lookups on every page view, yet you must design authorization paths for sensitive operations.

### 13.2. Token expiration and attribute revocation do not coincide

An unexpired token can contain changed attributes. Conversely, an expired token must be handled per protocol even if business data inside happens to remain accurate.

Effective revocation requires accounting for replicas, tokens, sessions, caches, and stored decisions. Revocation goals must state which access paths must stop within what window and how results are verified.

Reading a cache entry must not replace `observedAt` with read time to extend freshness. Only a fresh observation via a trusted mechanism can produce fresh evidence per contract.

## 14. When a source does not respond or data is unusable

Not every response reduces to true or false. Internal states may be needed:

| State | Meaning |
| --- | --- |
| AVAILABLE | Value exists meeting the evidence contract |
| ABSENT | Verified absence of value within queried scope |
| UNAVAILABLE | Could not obtain required data |
| INVALID | Data or message failed validation |
| STALE | Evidence too old for evaluated decision |
| CONFLICT | Unresolved conflict under policy |

This is an illustrative application catalog, not a universal code set for every protocol.

If `employmentStatus` cannot be fetched, never flip the error into `ACTIVE` to keep approvals running. If needing to verify a user is not on a restricted list, a source timeout does not prove the negative condition either.

The application may reject evidence-requiring operations or ask to retry while keeping policy-independent features operational. One attribute error need not halt the entire system.

### 14.1. Controlling authority dependencies

Attribute sources can become critical dependencies. Designs must balance freshness needs with availability:

- Select only attributes genuinely needed for each decision type.
- Use caching within accepted freshness bounds.
- Rate-limit and monitor queries to avoid overloading sources.
- Define clear rules when sources fail or lack data.
- Monitor update events and reconcile to detect drift.

Never turn fallback mechanisms into bypasses around controls. If an emergency mode is permitted by the organization, it needs its own permissions, scope, expiration, and logging rather than silently treating missing data as satisfied.

## 15. End-to-end example: multi-tenant expense approval

An application receives a request from Lan to approve an expense for tenant A. Sources allocated by the organization:

| Fact | Accepted source in the example |
| --- | --- |
| Logged-in identity | Linked IdP |
| Employment status | Corresponding organization's HR authority |
| Approval-workflow rights | Delegation management service |
| Limits | Financial authority per tenant and transaction type |
| Tenant, amount, and expense creator | Application business store |
| Session conditions | Session management component per defined integration |

Authorization flow:

```text
1. Verify request and caller identity.
2. Read expense from business store within appropriate access context.
3. Determine policies and attribute sources permitted for the expense's tenant.
4. Correlate identity with subject keys across sources.
5. Fetch and verify evidence for each mandatory attribute.
6. Evaluate employment status, delegation rights, limits, and session conditions.
7. Verify approver violates no business constraints.
8. Execute update with appropriate concurrency controls.
9. Record decision and evidence sources needed for investigation.
```

Tenant B's financial source must not be used to confirm limits for a tenant A expense merely because both return the same field name.

If Lan is an active employee without delegated approval permission, the application denies per policy. If Lan holds permission and limit yet created the expense herself, separation-of-duties constraints can still block the operation.

### 15.1. Example evidence verification in Java

The code below illustrates only checking evidence already verified by a trusted adapter. Records do not self-authenticate data; never build them straight from user requests and call them valid evidence.

```java
import java.time.Duration;
import java.time.Instant;

public final class AttributeAuthorityExample {

    record SubjectKey(String issuer, String subjectId) {}

    record SourceKey(String publisherId, String authorityId) {}

    record ValidatedAttribute(
            SubjectKey subject,
            String attributeKey,
            String scope,
            SourceKey source,
            String value,
            Instant observedAt,
            Instant acceptUntil) {}

    record TrustRule(
            String attributeKey,
            String scope,
            SourceKey acceptedSource,
            Duration maxAge) {}

    static boolean canUseEvidence(
            ValidatedAttribute attribute,
            TrustRule rule,
            SubjectKey expectedSubject,
            String targetScope,
            Instant now) {

        if (!expectedSubject.equals(attribute.subject())) {
            return false;
        }

        if (!rule.attributeKey().equals(attribute.attributeKey())
                || !rule.scope().equals(attribute.scope())
                || !rule.scope().equals(targetScope)) {
            return false;
        }

        if (!rule.acceptedSource().equals(attribute.source())) {
            return false;
        }

        if (rule.maxAge().isNegative() || rule.maxAge().isZero()) {
            return false;
        }

        if (!now.isBefore(attribute.acceptUntil())) {
            return false;
        }

        Duration age = Duration.between(attribute.observedAt(), now);
        return !age.isNegative() && age.compareTo(rule.maxAge()) < 0;
    }
}
```

The sample assumes required data was checked non-null. Upstream adapters handled protocol validation, schema checks, subject linking, and validity conditions per integration. `TrustRule` is managed by server configuration.

`publisherId` is the direct publisher; `authorityId` represents the attribute source confirmed by the integration. A string written into `authorityId` does not prove that relationship on its own. For brokered paths, adapters must know which sources the broker is permitted to confirm or relay.

`acceptUntil` is an evidence acceptance limit in the internal model, derived from contract and policy. It does not require every external source to share the same field name or always supply an expiration timestamp.

The method returning true only confirms the evidence matches the rule in the sample. Policy must still inspect `value`—such as `employmentStatus` being `ACTIVE`—and resource conditions. Valid evidence carrying `TERMINATED` must never turn into permission merely because it passed source checks.

In real implementations, preserve distinct failure reasons to distinguish wrong subject, wrong scope, unaccepted source, and stale evidence. Also protect data between evaluation and execution per business requirements.

## 16. Authority governance and rights to modify trust relationships

### 16.1. Onboarding a new source

Before using a new source for authorization, clarify:

- Which attributes the source manages.
- Which subjects and scopes the source holds authority over.
- Verification, update, and error-correction workflows.
- How communication is protected and publishers are identified.
- Semantics, schemas, and timing requirements.
- Rules for resolving missing data and conflicts.
- Query permissions and disclosure limits.
- Ability to revoke trust or replace the source.

In identity federation, trust relationships and agreements are vital parts of relying parties consuming assertions from other systems. Do not treat technical configuration to receive tokens as the entirety of that agreement. [NIST SP 800-63C — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html)

### 16.2. Who can edit authority configuration?

Someone allowed to change the canonical source for `approvalLimit` can indirectly change approval privileges for many people. Someone editing group mappings or transformation rules can have similar impact.

Permissions to manage:

| Change type | Potential impact |
| --- | --- |
| Add trusted issuer or endpoint | Accept data from a new party |
| Expand attributes asserted by a source | Increase authority scope |
| Expand tenant or subject groups | Allow data to affect another domain |
| Change mappings or derivation rules | Alter data meaning in policies |
| Extend cache usage windows | Prolong usage of stale state |
| Change source-failure fallback behavior | Can create unintended allow paths |

These are access-control administration privileges, not routine integration settings. They require change history and review mechanisms matching their impact.

### 16.3. Key rotation does not mean changing authority

Keys and certificates have technical lifecycles. Updating a key per trust workflow should not automatically grant a source additional attributes or tenants.

Conversely, revoking a source's business authority may require updating trust policies even while its keys remain technically valid.

### 16.4. Correcting errors and retiring a source

When faulty data is found, do not fix only at the source and assume all systems are cleared of its effects. Identify copies, derived results, caches, and permissions granted from that data.

When replacing an authority, manage transition scope cleanly, verify subject mappings, and compare decisions on key cases. Having two simultaneously active sources must not cause applications to auto-merge values or take broader permissions.

## 17. Observing and investigating decisions

A decision record should help answer:

```text
Who requested which action on which resource?
Which attributes participated in the decision?
Which sources were recognized for those attributes?
When was the data observed and through which transformation steps?
Which policy or mapping version was used?
What was the outcome and reason?
```

Evidence references can be stored instead of copying full profiles, tokens, or sensitive details into every log. Read access to logs and source data must also be controlled.

### 17.1. Distinguishing data errors from policy errors

| Observation | Investigation direction |
| --- | --- |
| Value correct at source yet wrong in app | Sync, mapping, cache, and observation timestamps |
| Source returned right person yet app checked wrong person | Subject linking and lookup keys |
| Token accepted yet permissions too broad | Trust scope, mappings, and resource policies |
| External source granted internal privileges | Attribute assertion authority and tenant bounds |
| Data rejected despite valid signature | Scope, authority, schema, freshness, and token purpose |
| Revoked at source yet permissions persist | Replicas, sessions, tokens, local rights, or derived results |

Do not handle every rejection by disabling issuer checks or pulling from whichever source responds. Investigations must identify which condition failed and whether that aligns with policy intent.

### 17.2. Minimizing disclosed information

An authority does not need to send every attribute it holds to every application. Systems should supply the data slice needed for the approved purpose.

If a decision only needs to know whether a delegation is valid, there is no need to release an entire HR profile. However, a minimized result still needs clear creator, scope, derivation rules, and lifecycle so receivers use it correctly.

## 18. Verification matrix

The following table lists cases to verify during implementation, not a test report run on a specific system:

| Case | Outcome to verify |
| --- | --- |
| Right source, attribute, subject, and scope | Data evaluated under business policy |
| Valid login source lacking authority over limits | Claim not used to grant limits |
| Valid signature from unaccepted issuer | Trust not automatically established |
| Same subjectId in different identifier domains | Data not attached to wrong person |
| Tenant B authority asserts data for tenant A | Does not exceed granted scope |
| Client sends desired `sourceAuthority` field | Not treated as source evidence |
| Self-declared attribute matches protected attribute name | Does not self-elevate trust level |
| Newly issued token with stale input observation | Freshness evaluated per contract, not token time alone |
| Data has different unit or type than contract | Not used directly for limit comparisons |
| Canonical source conflicts with replica | Handled per ownership and conflict rules |
| Mandatory source times out | Error never turned into allow evidence |
| Derived attribute cached after input removed | Not kept past revocation policy |
| Keys rotated per workflow | Managed authority scope stays unchanged |
| Trust revoked while technical token unexpired | Trust revocation takes effect within target bounds |

Also check decision reasons. A request denied because the resource does not exist does not prove authority controls work. A request allowed via an independent admin role does not prove authority data is being used properly.

## 19. Analytical exercises

### Scenario 1: Partner IdP issues platformAdmin

An application federated login with a partner. A valid token carries `platformAdmin = true`, and the API immediately grants platform administration.

**Analysis:** the application confused authentication trust with authority to grant internal privileges. Define which attributes each source may assert and map them to the right scope. Valid signatures do not replace this decision.

### Scenario 2: User edits their own department

The directory receives department from HR, yet the app lets users edit the same field in their local profile. A policy grants finance data warehouse access when department is Finance.

**Analysis:** two write paths with different trust levels were merged into one permission attribute. Define ownership, control edit rights, and split purposes if needed. Storing data in an internal DB does not make it a verified HR attribute.

### Scenario 3: Fresh token carrying stale limit

Financial authority lowers a limit at 11:00. A broker issues a token at 11:05 from a cache holding 10:30 data. The app uses the token timestamp to treat the limit as fresh.

**Analysis:** message issuance time was confused with attribute observation time. Define evidence freshness, manage caches, and build update mechanisms for limit-requiring actions.

### Scenario 4: Falling back to any source when canonical source fails

The HR service is unreachable. The app falls back to reading employment status from a public directory profile and keeps permitting approvals.

**Analysis:** the fallback source has not been proven to share equivalent authority and semantics. When mandatory evidence is absent, handle missing state per policy instead of swapping sources to grant access.

### Scenario 5: Right authority yet linked to wrong person

HR API accurately returns status for employee-820. The application links the data to another user account sharing the same display name.

**Analysis:** a trusted source is not enough when subject binding is wrong. A managed and verified identity mapping is required, never relying on display names.

## 20. What learners should be able to do

Learners must be able to distinguish authentication party, message publisher, attribute authority, and policy decision point. For each attribute used in IAM, clearly state its definition, subject, source, scope, and timing requirements.

When evaluating an integration, trace data from the managing source through sync, broker, token, and cache to policy. Each transformation or copy step must have clear accountability so data never silently escalates in trust or expands beyond intended scope.

Attribute authority helps systems answer who is permitted to assert what about whom. Access rights form only when the application verifies those facts and applies appropriate policies to the exact action and resource.
