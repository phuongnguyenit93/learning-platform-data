# Federation boundary: trust boundaries in identity federation

## 1. Identity federation does not erase security boundaries

Federation enables one domain to consume assertions about identity provided by another domain, under an established trust relationship. The **federation boundary** is the boundary at which the receiving party must decide which assertions are accepted, in what context, and what permissions they lead to.

A domain here can be an organization, tenant, identity system, or administrative scope. The boundary does not necessarily align with firewalls, network zones, or DNS domains.

For example, An Binh lets partner employees sign into a contract portal using the partner's identity provider. An Binh does not directly manage those people's passwords, yet still owns the decision of who may view which contracts inside its system.

A federation relationship therefore does not mean "people from the partner are trusted like every internal account." It means the receiving party accepts a set of information from a specific source, under specific conditions.

Good design keeps two things distinct: trusting an assertion about identity and permitting an action on a resource.

## 2. Who asserts, who accepts, and who grants access?

A simple flow:

~~~mermaid
flowchart LR
    subgraph P[Partner domain]
        U[User]
        I[Identity provider]
        U --> I
    end
    subgraph A[An Binh domain]
        V[Federation verification point]
        M[Subject and attribute mapping]
        Z[Internal access policy]
        R[Contract resources]
        V --> M --> Z --> R
    end
    I -->|Evidence per trust relationship| V
~~~

An identity provider can assert that a subject authenticated and holds certain attributes. The receiving party must verify the evidence, map the subject, and apply its own policies.

| Responsibility | Question to clarify |
|---|---|
| Issuing party | Who manages the accounts and is accountable for the assertions? |
| Receiving party | Which applications or domains may consume this evidence? |
| Attribute source | Who has authority to assert each attribute? |
| Permission owner | Who decides permissions on internal resources? |
| Relationship operator | Who changes configuration and handles federation incidents? |

An organization can be trusted to confirm employee membership without holding authority to grant admin roles in another organization's systems.

Likewise, an intermediary service verifying signatures does not automatically hold enough context to grant business permissions. That decision also depends on the resource, tenant, ownership relationships, and workflow state.

## 3. Distinguishing federation, SSO, and provisioning

These capabilities often appear together yet have different scopes:

| Concept | Role |
|---|---|
| Federation | Establishes acceptance of identity assertions across domains |
| SSO | Reduces how often users must re-authenticate across supported flows |
| Provisioning | Creates and updates accounts or attributes in target systems |
| Authorization | Determines which actions are permitted on resources |
| Session management | Manages sessions and continued ability to use applications |

Successful federated sign-in does not prove the internal account has been properly provisioned or holds valid permissions.

Completed provisioning also does not prove the person signing in controls the provisioned identity properly.

If using account creation on first sign-in, clearly define who may create accounts, which tenant accounts are attached to, and what initial permissions apply. Do not let submitting an attribute containing an organization name become a way to self-join that organization.

Similar boundaries also appear with workloads receiving identities from one platform to access another system. However, workload contracts should not be treated as identical to interactive human login flows.

## 4. Building a scoped trust contract

A trust relationship needs more than a URL or a certificate.

Elements to establish include:

- Exact identifiers of the issuing and receiving parties.
- Accepted protocols, evidence types, and flows.
- How keys or metadata are bound to the issuer.
- Subject groups or tenants permitted to participate.
- Accepted attributes and authoritative source per attribute.
- Mapping rules to internal accounts and permissions.
- Authentication and freshness requirements per flow.
- Lifecycle of accounts, sessions, and relationship termination.
- Owners for operations, changes, and incident handling.

Example design document:

~~~yaml
relationshipId: partner-a-contract-access
owner: partner_identity_team
issuerReference: approved-partner-a-issuer
recipientReference: contracts-portal
allowedLocalTenant: partner-a
acceptedExternalAttributes:
  - subject_reference
  - display_name
  - partner_membership
mappingPolicyReference: partner-a-contract-mapping
sessionPolicyReference: external-contract-session
lifecyclePolicyReference: partner-access-lifecycle
~~~

This is an illustrative description, not a configuration that directly guarantees security.

An overly broad `"trusted = true"` flag obscures limits. It is necessary to know what types of information the issuer is trusted for and within what scope.

Relationships are also directional. An Binh accepting an identity provider does not create a reciprocal right for the partner to access all An Binh systems or use An Binh identities elsewhere.

## 5. Checking evidence at the right boundary

At the receiving boundary, verify evidence per the chosen protocol and contract. A valid signature is an important part, yet insufficient to answer every question.

| Question | Issue to prevent |
|---|---|
| Who actually issued this? | Accepting an unapproved source |
| Does the key belong to that source? | Using a valid key that does not belong to the trusted party |
| For whom is the evidence intended? | Using information intended for another system |
| Which flow is this evidence type for? | Confusing login tokens with API-calling evidence or other targets |
| Is it still valid and for the right transaction? | Replaying or mismatching evidence into a flow |
| Are subject and scope valid? | Mapping the wrong person or tenant |

For example, when verifying an ID token in OpenID Connect, the issuer must match the expected issuer and the audience must include the corresponding client per protocol rules. This is not a rule replacing all other checks. [OpenID Connect Core, ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation)

With JWTs, prevent using a token at an inappropriate recipient or purpose. RFC 8725 describes token substitution risks and confusion among JWT types, and requires audience checks in applicable scenarios. [RFC 8725, sections 2.7–2.8 and 3.8–3.12](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.9)

Timing checks, transaction bindings, and replay defenses must follow the exact flow. Do not write a minimal checker and reuse it across all protocols.

Use integration components suited to the protocol and configure trust scope explicitly. Integrating a library does not remove the responsibility to configure issuer, audience, and system conditions.

## 6. Metadata and keys also lie within the trust boundary

Evidence may reference a key or carry a source identifier. Sender-supplied data must not expand the set of trusted sources.

For instance, a token self-declaring a new issuer is no reason for the system to automatically fetch keys from an arbitrary address and accept that issuer.

Distinguish:

- Finding details of a source already in a trust relationship.
- Verifying metadata or keys belong to the expected source.
- Deciding to add a new trust relationship.

Those three are not a single automatic step.

Key lifecycles must also be designed: receiving new keys, transition periods, retiring old keys, and handling suspected key compromise. Clear responsibilities are needed among the issuer, intermediary components, and receiving applications.

When encountering an unknown key, the system may need to refresh metadata per a defined mechanism. Yet it should not skip verification or accept configuration data without a trusted source just to keep login working.

At the same time, do not keep stale metadata indefinitely just because the source is temporarily unreachable. The window for accepting stored data must tie to designed policies and failure scenarios.

## 7. Subject identifiers must preserve source scope

Two different providers can emit the same subject value. If an application stores only a subject string while dropping the source, identities can be conflated.

In OpenID Connect, the issuer-and-subject pair is the stable identification basis per specification scope. Email, display name, or login username do not share the same guarantees of uniqueness and stability. [OpenID Connect Core, Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability)

Illustrative internal mapping:

~~~text
Partner A source + subject 582
    -> external account A in partner A tenant

Partner B source + subject 582
    -> external account B in partner B tenant
~~~

Two identical subject values are not enough to merge two accounts.

Linking an external account to an existing internal account also needs its own workflow. Do not auto-link merely because emails match, because attributes can change, be reassigned, or have different semantics across sources.

If changing identity providers or switching tenants, a plan is needed to preserve subject relationships. Changing an issuer is not as simple as changing a display label.

Similarly, do not assume a subject always holds the same identifier across all applications. When receiver-scoped identifier mechanisms are used, mapping must respect that design and not create linkability broader than needed.

## 8. Attribute mapping must not turn into arbitrary privilege granting

One of the most dangerous mistakes is converting external groups or roles directly into internal permissions without checking source and scope.

For example, a partner has a group named "admin." That name might refer only to administering a working group on the partner side. It does not mean members get to administer the An Binh contract portal.

A scoped mapping table might look like:

| Accepted input data | Additional conditions | Internal result |
|---|---|---|
| Membership of partner A | Valid relationship and right tenant | May view features intended for partner A members |
| Contract processing group of partner A | Defined mapping and permissions on corresponding records | Bounded business permissions |
| Unmapped role | No acceptance rule | Creates no extra permissions |
| External admin attribute | No corresponding internal privilege | Does not auto-elevate to internal admin |

This table illustrates the principle only. Actual outcomes must follow the application's permission model.

A signed attribute does not prove the issuer has authority to decide all of its meanings. Signatures identify the source and protect information per the mechanism used; the receiver still needs to evaluate the source's authority over the attribute.

For critical attributes such as tenant, relationship status, or membership, know who can edit them and when changes take effect. In particular, a user-editable field must not be used as a governance attribute merely because it appears in a token.

## 9. Do not treat trust relationships as automatically transitive

Suppose An Binh trusts an identity broker, and that broker accepts identities from multiple different sources. An Binh should not infer that every source behind the broker is accepted under the same conditions.

~~~text
Source A -> Broker -> An Binh
Source B -> Broker -> An Binh

An Binh trusting Broker for a scope
    does not automatically prove
Source A and Source B share the same permissions or trust level
~~~

A broker can verify incoming evidence and issue new evidence. The receiver needs to know what the broker is responsible for and which original source details must be preserved to apply policy.

If decisions depend on the original source, that context must be transmitted and protected per the trust contract. Do not accept a source field set by the end client.

Nor does a broker automatically fix problems in registration, recovery, or account management at external sources. A compromised account at the source can still produce protocol-valid evidence.

Therefore, limit what any source or relationship can affect. For sensitive functions, separately defined additional conditions may be required rather than treating every login path through a broker as equivalent.

## 10. Authentication methods and assurance levels must share consistent semantics

Receiving parties may need to know how a user authenticated or the assurance level asserted by the issuer.

However, a field saying "MFA" or an assurance label only has meaning when parties agree on the conditions under which it is produced.

Questions to clarify include:

- By what workflow do users enroll authenticators.
- Under what conditions can account recovery replace authenticators.
- Which steps a method or assurance label reflects.
- How fresh the authentication evidence is for the operation under consideration.
- Whether an extra step is required before sensitive actions.

Do not merely check whether a string appears and conclude all requirements are met.

Nor should requiring an extra authentication step be treated as solving all authorization issues. Stronger authentication does not replace tenant checks, resource relationships, or separation-of-duties conditions.

Which decisions can rely on federated authentication results and which require dedicated conditions must be decided on the side responsible for protecting the resource.

## 11. Account and session lifecycles must cross organizational boundaries

When someone leaves a partner organization, no longer receiving new login evidence does not necessarily end all access capabilities at An Binh immediately.

States that may remain active include:

| State | Issue to handle |
|---|---|
| Local account | Is it still active and what permissions does it hold? |
| Application session | Does it continue to be accepted? |
| Issued tokens | What are validity conditions and status checks? |
| Membership cache | When are source changes reflected? |
| Queued jobs | Do they continue under stored permissions? |
| Account linking relationships | Can they still be used for recovery or access? |

Federation relationships must coordinate with provisioning flows, reconciliation, or appropriate lifecycle signals. Do not treat a login connection as a complete solution for access termination.

An Binh also needs the ability to suspend an account or relationship locally during incidents, within its governance scope. The source still being able to authenticate the user does not mean the receiving side must continue granting access.

Ending collaboration with a partner may require handling trust configurations, accounts, sessions, permissions, integration credentials, and retained data. Deleting a key or disabling a login button does not automatically prove all of these states were addressed.

## 12. Distinguishing human permissions from service permissions

In workload federation, a platform or domain can provide evidence so workloads receive permissions in another system. Boundaries still need to constrain source, audience, workload type, and permission scope.

All workloads from a platform should not be treated as the same subject. Distinguish meaningful attributes such as environment, application, or execution context per the mechanism used.

If a service calls a resource on behalf of a user, the receiver needs to understand both workload permissions and delegation context. Knowing which service connected is not enough to infer which user is allowed to read data.

Similarly, do not use the same evidence across every resource just because services sit in the same enterprise. Audience scope and granted permissions must fit the call path.

Human federation relationships and workload authorization relationships may share infrastructure, yet should not share one overly broad policy that erases those distinctions.

## 13. Data boundaries and privacy

Federation is also a channel transferring attributes between parties. Each receiver should obtain only the information needed for its defined purpose.

A contract application may need an identifier, display name, and organizational relationship. It does not necessarily need government ID numbers, all internal groups, or user recovery details.

Both sending and receiving sides must be controlled:

- Issuers select which data is provided to each application.
- Receivers limit what they store and forward.
- Brokers do not automatically become repositories collecting all attributes.
- Logs avoid storing raw tokens or full profiles.
- Rights to correlate data across multiple sources are defined separately.
- When relationships end, remaining data follows corresponding lifecycles.

Identifiers transformed or encrypted in some way may still be linkable to individuals via other data. Do not treat simply changing an identifier as enough to drop all usage restrictions.

Consent in one flow also does not automatically open data scope for all future recipients. Changing recipients or purposes must be treated as changing the relationship, not merely editing a mapper.

## 14. Incidents and isolating trust relationships

A relationship can experience misconfiguration, source outages, key compromise, or compromised admin accounts.

The architecture needs ways to limit impact:

| Scenario | Capability needed |
|---|---|
| A partner source has an incident | Identify and handle the affected relationship specifically |
| Key suspected compromised | Rotate/change trust and evaluate previously created states |
| Mis-mapped attributes | Narrow or disable mapping, reconcile related permissions |
| External account compromised | Suspend at target and review related sessions, tokens, or jobs |
| Broker adds another source | Have a control point before new sources are accepted |
| Source temporarily unavailable | Designed degraded behavior, never auto-skipping verification |

Rotating keys does not automatically terminate all previously created local sessions. Incident handling must look at both new evidence and post-login state.

If an emergency access option exists, it needs dedicated scope, permissions, duration, and audit. Do not turn a federation outage into an excuse for using an uncontrolled shared admin account.

Observability should separate evidence verification errors, subject mapping errors, authorization denials, and business errors. These error groups point to different investigation paths.

## 15. Design example at An Binh

Partner A is permitted to bring employees into tenant A's contract portal. An Binh establishes a relationship with explicit issuer, audience, and mapping rules.

Someone who signs in successfully can be mapped to a partner account, yet can read only the contracts permitted by An Binh's policies.

Different cases are handled distinctly:

| Scenario | Interpretation |
|---|---|
| Right source, right evidence, right permissions | Allow performing the action within scope |
| Right source but evidence meant for another application | Reject for the current flow |
| Right source, group named "admin" but unmapped | Create no An Binh admin permissions |
| Email matches an internal account | Do not auto-link accounts |
| User from partner A requests tenant B contract | Check and deny if lacking appropriate permissions |
| Broker adds source B | Do not treat source B as belonging to partner A's relationship |
| Partner reports user left | Apply lifecycle workflow and inspect remaining active states |
| Relationship suspected compromised | Isolate relationship per procedure and assess impact |

This design retains federation benefits: An Binh does not need to manage passwords for each partner employee. At the same time, it keeps resource administration and access scope where responsibility belongs.

## 16. Scenarios to test

| Test scenario | What to ensure |
|---|---|
| Validly signed evidence from unaccepted source | Does not self-establish a trust relationship |
| Key not belonging to expected source | Does not confirm source solely from cryptographic pass |
| Wrong audience or wrong evidence type | Not usable for other applications or flows |
| Expired evidence or transaction mismatch | Handled per checks of the corresponding protocol |
| Two sources share the same subject | Identities are not conflated |
| Email matches existing account | Does not auto-link outside workflow |
| Unmapped role attribute | Does not create permissions automatically |
| User modifies attribute on source side | Does not exceed established authority scope |
| Broker has multiple sources | Enforces limits by source and relationship |
| Permissions revoked while session persists | Behavior reflects published lifecycle design |
| Workload receives external evidence | Receives only granted permission scope |
| One relationship is isolated | Does not widen trust via another path |
| Key or metadata change | Does not skip verification and progress is observable |
| Inspect claims and logs | No identity data shared beyond need |

A federation boundary is effective when each assertion is accepted with the right source, scope, and semantics, then translated into bounded access decisions at the receiver. Federation helps domains coordinate identity; the boundary keeps that coordination from turning into uncontrolled access.
