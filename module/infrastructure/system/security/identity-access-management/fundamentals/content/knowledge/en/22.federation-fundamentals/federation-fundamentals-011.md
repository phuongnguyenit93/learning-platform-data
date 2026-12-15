# Attribute Release

## 1. Not Every Attribute Should Travel with Every Sign-In

A company lets employees sign in to a partner's learning portal using corporate accounts. The company's identity system holds extensive information: name, email, employee ID, department, manager, internal groups, and contract status. The learning portal may only need to identify the learner and know whether they are eligible to use the service.

If the entire profile and all internal groups are sent on every sign-in, the company has shared more than the application needs. Excess information may be stored in the partner's database, logs, or analytics systems, even though it serves no learning function.

**Attribute release** is the selection and authorization of providing identity attributes to a receiving party within a defined federation context. A release policy answers: which attributes are sent, about which subject, to which application, for what purpose, under what conditions, and from which data source.

This is part of the trust relationship between the identity provider and the receiving party. It is not merely renaming JSON fields or adding an entry to an assertion. Having an attribute stored in a system does not mean every federated application is permitted to receive that attribute.

## 2. Three Activities to Distinguish

### 2.1. Collecting and Managing Attributes at the Source

The organization must know where a piece of information comes from, who can modify it, what it means, and when it is updated. For example, a user-editable display name differs from contract status managed by the HR system.

Information present in a directory only reflects data availability. It does not determine whether the data is permitted to be shared externally or trusted enough for authorization.

### 2.2. Authorizing Attribute Sharing

The identity provider applies policies for the exact application and tenant. It may send only a subset of attributes, transform values, or deny part of an inappropriate request.

A partner application trusted to identify employees is not automatically permitted to receive the company's list of administrative groups. The same user may receive different sets of shared attributes when signing in to two different applications.

### 2.3. Consuming Attributes at the Receiving Party

The receiving party verifies the message, maps the right subject, and then uses the data according to its own policies. Receiving an attribute does not mean being permitted to use it for every purpose or automatically turn it into high-impact privileges.

| Activity | Core Question | Example |
|---|---|---|
| Source data management | Where does this value come from and is it accurate? | Employee status is updated from an authoritative source |
| Attribute release | Which subset of information is this application permitted to receive? | Send only learner identifier and learning portal eligibility |
| Mapping and authorization | What does the received value mean at the application? | Allow learning functions per portal policy; do not auto-grant admin rights |

The three activities may reside in the same platform yet still require separate accountability and controls.

## 3. Building an Attribute Contract

Before integrating, both parties must agree on enough details to avoid "same field name, different interpretation." An attribute contract may describe:

- Attribute name and the name transmitted over the protocol.
- Semantics, data type, multiplicity, and scope of applicability.
- Authoritative source, who may edit, and required freshness.
- Permitted recipients, tenants, and usage purposes.
- Whether the attribute is required or optional for specific functions.
- Behavior when a value is missing, sharing is denied, or data is invalid.
- Policies for storage, updates, onward sharing, and deletion at the receiving party.

For example, `department` could be a unit code or a display name; `groups` could be all memberships or only groups serving that application. A value `active=true` may indicate the source account is not locked, yet does not necessarily mean the contract is active or the subject is permitted into all resources.

The contract must clarify these distinctions. Applications should not infer permissions from a friendly-sounding string whose semantics were never agreed upon.

## 4. Minimal Sharing Per Receiving Party

### 4.1. Using an Allowlist

An easy-to-understand control is maintaining an allowlist of attributes permitted for sharing per integration relationship. New attributes added at the source do not automatically appear in every application.

The allowlist should bind to verified application and tenant identifiers, rather than just a display name or arbitrary parameter sent by the caller. A broad request from an application does not automatically expand the permitted scope.

NIST SP 800-63C emphasizes limiting exchanged data according to system needs and trust agreements. When applying this to design, specifically define the purpose and attribute set for each receiving party. [NIST SP 800-63C — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html).

### 4.2. Sending Derived Results Instead of Raw Data

If an application only needs to know whether a person is eligible to participate in a service, the source can supply a derived attribute computed per agreed rules, rather than sending all underlying details for the application to compute itself.

For example, the learning portal receives `trainingEligible=true` instead of contract start date, contract type, and internal unit list. This name is an illustrative attribute defined between the two parties, not a universal standard claim across all protocols.

A derived attribute still requires clear provenance, semantics, and freshness. It reduces raw data shared, yet does not automatically become an always-accurate or always-authorized result.

### 4.3. Stable Identifiers Are Also Shared Data

An application may need a stable identifier to recognize the same person across sessions. That does not mean it must receive an internal employee ID or a global ID shared across all partners.

Recipient-scoped identifier mechanisms can be used if supported by systems and protocols, reducing the ability to correlate the same person across services. How identifiers are generated and managed must follow a designed mechanism, not merely ad-hoc hashing of a guessable value.

Scoped identifiers do not create complete anonymity. If the exact same email or internal code is simultaneously shared with every service, parties still have signals to correlate data belonging to the same subject.

## 5. Illustrative Policy for a Learning Portal

Suppose the partner portal has an agreed purpose of identifying learners and granting access to training programs for eligible employees.

| Information at Source | Illustrative Sharing Decision | Reason |
|---|---|---|
| Subject identifier | Send federated identifier scoped appropriately for recipient | Identify the right account across sessions |
| Display name | Send only if UI features need it and policy permits | Display learner's name |
| Work email | Send only when an accepted contact purpose exists | Not needed by default for all learning functions |
| Internal employee ID | Do not send in this example contract | Not needed for the portal to identify learners |
| Salary details | Do not send | Does not serve the defined purpose |
| All internal groups | Do not send | Easily leaks unrelated structure and permissions |
| Training eligibility | Send derived result with clear semantics | Sufficient for the application to evaluate service eligibility |

A conceptual policy model can be written as follows:

```yaml
policyId: training-partner-release-example
recipient:
  client: training-partner-example
  tenant: tenant-A
purpose: Identify learners and check service eligibility
businessAttributes:
  allow:
    - displayName
    - trainingEligible
  denyByDefault: true
groupRelease:
  mode: NONE
missingEligibility:
  action: DENY_PROTECTED_TRAINING_ACCESS
```

This is a model illustrating policy, not a product configuration schema. Mandatory protocol identification and protection fields are handled separately; the example does not imply real assertions or tokens contain only the business fields listed here.

`denyByDefault` requires that business attributes outside the list are not sent automatically. It does not replace verifying the recipient, checking source conditions, or protecting the message.

If the portal later wants to receive email as well to send notifications, both parties must review purpose, scope, and policy, and then update the contract under control. The application adding a parameter requesting email does not override that decision.

## 6. Attribute Release in SAML and OIDC

### 6.1. SAML

SAML has `AttributeStatement` to represent attributes and values in an assertion. The protocol structure specifies how data is conveyed; integration policy decides which attribute set is actually supplied to an SP. [OASIS SAML 2.0 Core — AttributeStatement](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

Renaming an attribute from the directory to the name expected by the receiving party is mapping. It does not answer whether the application is permitted to receive the data. Similarly, declaring attribute needs in integration configuration is not a license to pull every value from the source.

### 6.2. OpenID Connect

OIDC allows requesting claim groups via scopes such as `profile` and `email`. Requesting does not guarantee all claims are returned. Attributes may be supplied via UserInfo depending on flow and requests; do not assume all profile claims live inside the ID Token. [OIDC — Requesting Claims using Scope Values](https://openid.net/specs/openid-connect-core-1_0.html#ScopeClaims).

When using UserInfo, the RP must verify that `sub` in the result exactly matches `sub` of the ID Token before using those values. This checks that the data binds to the right subject, and does not replace other protocol checks. [OIDC — Successful UserInfo Response](https://openid.net/specs/openid-connect-core-1_0.html#UserInfoResponse).

In application design, separate requesting data, receiving data, and using data. A sent scope is not proof the application received complete information, and a present claim does not decide all local permissions on its own.

## 7. Sharing Decision Workflow

The following diagram depicts data responsibilities at a conceptual level. It does not replace the message sequence of a specific protocol:

```mermaid
flowchart TD
    A[Identify subject, application, and tenant] --> B[Read appropriate sharing policy]
    B --> C[Evaluate requested and permitted attributes]
    C --> D[Read data from authoritative source]
    D --> E[Validate, filter, and transform values]
    E --> F[Apply user sharing decision if workflow requires]
    F --> G[Generate result per protocol and right recipient]
    G --> H[Recipient verifies and maps data]
    H --> I[Apply application policy]
```

The workflow must also handle missing, uncertain, or stale data. Source errors should not be bypassed by sending a seemingly valid value that is actually just a default hardcoded by an integrator.

Rules may be enforced at sign-in time or when the application calls an attribute API via an allowed mechanism. Every data-delivery path needs a matching policy; filtering assertions while leaving an API returning full profiles can still defeat sharing minimization goals.

## 8. Role of Notice and Consent

Users need a way to understand which information is shared with whom under the applied model. Depending on agreements and workflows, release decisions may be organization-managed or include a user decision step at usage time.

A consent screen should not be treated as authorizing an application to request any data. Source policies, agreed scopes, and recipient entitlements still bound what can be shared. Conversely, not prompting every time does not mean data is sent without any policy.

Distinguish attributes mandatory for functionality from optional attributes. If a user declines an optional display name, the application can use a generic UI label. If an attribute needed to verify access to a protected area is missing, the application must handle it per policy for that function rather than assuming the user meets the condition.

When a system remembers sharing decisions, changes in purpose or attribute sets must go through corresponding workflows. An old decision for a small dataset must not automatically turn into acceptance of a larger dataset.

## 9. Data Quality and Attribute Trustworthiness

### 9.1. A Valid Signature Does Not Make Every Value Authoritative

A properly protected message can indicate it came from an accepted source and was not altered under the verification mechanism. That is insufficient to confirm every attribute was verified to the same level.

For example, if users can self-edit a profile field named `department`, the application should not use that field as the sole basis to grant read access to a sensitive department's data. One must know which source manages an attribute, who can edit it, and what a source is trusted to assert.

In particular, a partner attribute carrying `role=admin` does not automatically grant admin privileges at the receiving party. Mapping requires clear policies by issuer, tenant, attribute semantics, and resource scope.

### 9.2. Missing, Empty, and False Are Not the Same State

An unsent attribute might be due to not being requested, not permitted to be shared, missing data at the source, or processing errors. It does not automatically equate to a business value of `false`.

The application must distinguish unknown data from a negative value when making decisions. For a mandatory condition, insufficient evidence may result in denying the operation or requesting additional verification; do not assign a favorable value just to let the user proceed.

Data types and value multiplicity must also be aligned. The string `"false"`, boolean `false`, an empty list, and an omitted field should not be handled by the same ad-hoc string check.

### 9.3. Attributes Can Change After Being Sent

A value accurate at sign-in time may no longer hold when a user switches groups or ends a contract. The application's copy does not automatically update merely because the source changed.

Cache lifetimes, synchronization mechanisms, or re-evaluation schedules appropriate to risk must be defined. For attributes involved in authorization, update latency can become revocation latency. A value saved from the initial sign-in should not be treated as permanent grounds.

## 10. Sharing Limits Must Cover the Entire Data Lifecycle

### 10.1. Protecting Transit and Limiting Recipients

Messages must be protected and verified per protocol. The receiving party must verify source, intended recipient, and context before using attributes. Do not reuse a response for another application merely because field names match.

Signing messages and encrypting contents address different goals. Signed data can still be viewed by anyone with access to read the message. Consider every point data traverses, potential exposure via browsers, intermediaries, and actual transport channels.

### 10.2. Controls After the Receiving Party Holds the Data

An already-sent copy cannot be recalled merely by omitting the attribute from subsequent messages. The receiving party needs update, retention, and deletion policies aligned with the agreed purpose.

A broker or federation gateway may receive data from a source and then issue new information to applications. Each hop must know which party asserted the value, what transformations occurred, and which recipients are authorized to consume it. A broker should not automatically expand data to all downstream applications merely because it received it upstream.

### 10.3. Logs Are Also a Place Where Oversharing Can Happen

Do not write full assertions, ID Tokens, access tokens, or user profiles into logs just to inspect mapping behavior. Logs may only need correlation IDs, receiving application, policy version, allowed or filtered attribute names, and reason codes.

Even attribute names or subject IDs can be sensitive in certain contexts. Access to logs must be controlled, retaining only information required for investigation, operations, and accountability per system policy.

## 11. Scenarios to Verify in Integration

| Scenario | Desired Behavior in the Example Model |
|---|---|
| Learning portal requests all groups in addition | Do not automatically send data beyond the permitted contract |
| A new attribute is added to the directory | Does not automatically appear in every application |
| Two tenants share the same application name | Policy is selected using exact identifiers and tenant context |
| Source fails to return eligibility condition | Do not automatically assume the subject qualifies for protected functions |
| Optional display name is declined | Features not depending on the name behave per defined policy |
| Group or employment status changes | Dependent copies and decisions are updated per designed mechanisms |
| Partner sends a privileged role value | Do not elevate permissions lacking matching mapping and source authority |
| UserInfo data belongs to another subject | Must not be used to populate the current session's profile |
| An attribute is dropped from a new sign-in | Do not assume old data has been deleted everywhere |
| Error-handling mode is enabled | Do not leak full credentials or profiles into logs |

Tests should include what must not be sent, not only checking fields that send successfully. An integration that works for sign-in can still overshare data if one looks only at whether the user gets into the application.

## 12. Points to Remember

Attribute release controls the subset of identity information crossing trust boundaries to each receiving party. Design must start from usage purpose, authoritative sources, and minimal dataset, before mapping into protocol fields.

Application requests, attribute presence at the source, and a validly signed message are distinct factors. The provider decides what is shared; the receiving party verifies the exact subject, context, and usage policy. Attributes participating in authorization must also be evaluated for freshness and lifecycle so access permissions do not continue relying on outdated grounds.
