# Trust Relationship

## 1. What Is a Trust Relationship in Federation?

A **trust relationship** is a relationship in which one party accepts certain information or evidence provided by another party, within a defined scope and under defined conditions. In federation, an application can rely on authentication results from an Identity Provider — IdP to recognize users without receiving their passwords itself.

For example, company A's application lets partner B's employees sign in using B's IdP. A is accepting B to authenticate a set of identities per agreement. That does not mean everyone belonging to B can enter all of A's resources, or that any attribute B sends becomes administrative permission.

A trust relationship must answer:

- Which party is trusted, under what specific identifier?
- What is that party trusted to do or confirm?
- What kind of evidence is accepted and how is it verified?
- For which applications, organizations, and resources is the evidence used?
- What are the limits regarding time, authentication, and lifecycle?
- Who has authority to create, modify, and terminate the relationship?

Trust here is a decision enforced through configuration, protocol checks, and operational governance. It is not merely a statement that two organizations "trust each other."

## 2. Trust Is Directional and Scoped

Suppose A's RP application accepts identities from B's IdP:

```text
A's RP Application
    -- accepts identity evidence within configured scope -->
B's IdP
```

The arrow above depicts the party placing trust in the issuing party, not the direction of message flow. Actual evidence typically travels from the IdP to the receiving party via the protocol flow.

That relationship does not automatically mean B's IdP also accepts A's identities. If federation in the reverse direction is needed, both parties must establish corresponding conditions.

The scope of trust can vary:

| Scope | Example | Boundary to Preserve |
|---|---|---|
| Authentication | Accept B authenticating B's employees | Does not automatically prove they have duties in A's system |
| Attributes | Accept employee IDs or departments from an agreed source | Do not trust user-editable fields |
| Assurance level | Accept authentication context meeting specific requirements | Do not equate all sign-ins or all MFA labels |
| Intended recipient | Accept evidence intended for the partner application | Do not reuse for another administrative application |
| Organization or tenant | Allow identities belonging to connected organization B | Do not allow all tenants using the same IdP platform |
| Time and lifecycle | Accept while the relationship is active and evidence is valid | Do not extend indefinitely once the contract or account ends |

An IdP may be trusted to confirm a username yet have no authority to decide administrative roles in the receiving party's application. Attributes must be evaluated by origin and semantics, not merely by appearing inside a signed message.

## 3. Three Layers Forming a Trust Relationship

### Technical Layer

The technical layer defines how to identify the issuer, distribute keys, and verify evidence. It includes issuer identifiers or entity IDs, endpoints, application registrations, message types, trusted keys, and protocol conditions.

This layer helps prevent scenarios such as tampered messages, evidence from the wrong source, tokens intended for another application, or responses outside the current transaction.

### Policy Layer

The policy layer defines which information is accepted and how it will be used. For example:

- Allow only a specific set of users or organizations to sign in.
- Require an appropriate authentication level for sensitive resources.
- Accept only necessary attributes.
- Map a partner group to a narrowly scoped internal role.
- Deny if a valid organization or usage authorization cannot be determined.

### Governance and Operational Layer

This layer defines owners, change approvals, key rotation, monitoring, incident response, and link termination. Signatures can still validate while a business agreement has expired or permission mappings have been altered improperly.

A design with signing keys but no owner and no revocation method is hard to control. Conversely, a thorough business agreement where the application fails to verify the audience can still accept evidence intended for the wrong target.

## 4. Starting Point of Trust: Issuer, Metadata, and Keys

### Do Not Let Evidence Decide Whom to Trust

A token or assertion can self-declare an issuer and key information. Those fields are untrusted data until matched and verified against an appropriate configuration.

The application must start from an established trust source, such as a configured issuer and a managed metadata source. Do not take an arbitrary key-fetch URL from an incoming message, download a key there, and treat a passing signature check as sufficient.

Doing so lets a sender supply both the message and their own key, stripping "signature verification" of any meaning regarding trusted origin.

### Metadata Describes the Relationship, Yet Still Requires Protection

Metadata can describe issuer identifiers, endpoints, and verification keys. Mechanisms to fetch, verify, and update metadata must reside within the trust design.

In OIDC, provider configuration and JWKS can assist in locating protocol details and public keys. In SAML, metadata can describe the IdP, SP, endpoints, and related keys. Specific distribution and verification methods depend on the profile and deployment.

A domain with HTTPS does not automatically mean every IdP on that domain is accepted by the application. HTTPS protects the connection to an endpoint verified via TLS mechanisms; the application still must match the exact issuer, tenant, metadata, and relationship policies.

Similarly, a certificate containing a SAML signing key must be accepted per the configured trust mechanism. Do not equate verifying a website's TLS certificate with the entire process of establishing signing keys for federation messages.

### Do Not Share Private Keys to Express Trust

In an asymmetric signing model, the issuer holds the private key and the verifier uses the corresponding public key. The receiving party does not need to hold the IdP's identity-signing private key.

If an application has a private key for signing requests or credentials for client authentication, they serve that application's responsibilities. Do not share credentials across multiple clients merely to make integration more convenient.

OIDC includes both public clients and clients capable of protecting secrets. A trust relationship does not mean every client must hold a secret. Client authentication mechanisms and protections like PKCE must fit the client type and deployed flow.

## 5. Verifying Evidence in the Right Context

Evidence acceptance can be pictured as sequential gates:

```mermaid
flowchart TD
    A[Receive response or evidence] --> B[Select permitted trust configuration]
    B --> C[Verify right protocol and evidence type]
    C --> D[Verify signature with accepted key]
    D --> E[Match issuer and intended recipient]
    E --> F[Verify time, transaction, and anti-replay]
    F --> G[Verify organization, attributes, and authentication requirements]
    G --> H[Map internal identity]
    H --> I[Enforce authorization at resource]
    C -->|Invalid| R[Reject and record appropriately]
    D -->|Invalid| R
    E -->|Invalid| R
    F -->|Invalid| R
    G -->|Invalid| R
```

This is a conceptual model, not a fixed processing order for every library. Each protocol has specific validation details. What must be preserved is never using attributes to create a session or grant permissions before completing mandatory checks.

| Condition | Meaning | Example Flaw to Prevent |
|---|---|---|
| Right evidence type | Evidence is used for its intended purpose | Accepting an ID token as an access token for an API |
| Right source | Message belongs to accepted issuer and key | Trusting another issuer merely for sharing the same platform |
| Right recipient | Evidence is intended for this application or resource | Using application A's token to enter application B |
| Right time | Validity conditions are met | Accepting expired evidence |
| Right transaction | Response binds to the flow the application is executing | Accepting an out-of-context sign-in result |
| Appropriate replay protection | Evidence cannot be reused outside protocol rules | Reusing an assertion in another sign-in session |
| Right policy | Organization, subject, and context satisfy requirements | Letting someone outside a tenant scope into internal data |

In OIDC, validating an ID token includes profile requirements regarding issuer, audience, signature, timestamps, and other constraints. State, nonce, PKCE, and client authentication protect different aspects of the flow; do not treat one mechanism as a complete replacement for the others.

In SAML, the SP must verify the message and consumed assertion, issuing source, conditions, audience, receiving details, and flow-appropriate request binding. Do not apply JWT validation logic mechanically to an XML assertion.

If IdP-initiated flows are supported, they must be designed according to profiles and policies dedicated to those flows. Do not simply drop all transaction-binding checks just to get an unsolicited message accepted.

Implementation should rely on an appropriate protocol library. The following pseudocode only illustrates responsibility boundaries:

```text
function establishApplicationSession(response, loginTransaction):
    trust = loadApprovedTrustFor(loginTransaction)

    require trust.isEnabled
    identityEvidence = validateUsingConfiguredProtocolProfile(
        response, loginTransaction, trust
    )

    require identityEvidence.organization in trust.allowedOrganizations
    require evidenceMeetsAuthenticationPolicy(identityEvidence, trust)

    internalIdentity = mapValidatedExternalIdentity(identityEvidence, trust)
    require localAccountMaySignIn(internalIdentity)

    return createLocalSession(internalIdentity, trust.configurationVersion)
```

Protocol validation must never be replaced by a function that only decodes the payload. Per-resource authorization continues to be enforced after the session is established.

## 6. Trusting Identity Does Not Mean Delegating Full Authorization

Suppose partner B's IdP issues a group attribute with the value `admin`. A's application should not automatically map this string to full system administration.

A controlled mapping must consider at least the issuer, organization, stable group identifier if available, business semantics, and target resource scope.

Illustrative policy example:

```yaml
trustId: partner-b-portal
configurationVersion: 3
enabled: true
identitySource:
  protocol: OIDC
  expectedIssuer: "https://identity.partner-b.example.org"
  clientId: "partner-portal-a"
allowedOrganizations:
  - partner-b
identityMapping:
  externalKey:
    - issuer
    - subject
authorization:
  defaultRole: partner-pending
  permittedRoleMappings:
    - externalGroup: project-a-readers
      localRole: project-a-reader
      resourceScope: project-a
```

This is a learning structure, not a complete configuration or a product schema. It does not fully describe token validation, key sources, sign-in transactions, or organization verification.

The meaning of the example is that the trust scope is bounded: one approved issuer, one receiving application, and one read mapping in project A. The `partner-pending` role is understood as having no resource read permissions until application conditions are satisfied; do not default every federated identity to usage permissions.

Internal identities should also not be matched solely by email. With OIDC, the issuer and subject pair places the identifier within the exact issuing source. With other protocols, an identifier contract with clear scope, stability, and change handling is needed.

When changing identity sources, do not treat a matching username or email as sufficient evidence to attach to an existing privileged internal account.

## 7. Brokers and Indirect Trust

Suppose application A trusts broker B, while B can accept identities from IdP C:

```text
Application A
  -> trusts evidence issued by broker B
       -> broker B has a separate relationship with IdP C
```

A does not automatically have a direct trust relationship with C. A receives evidence from B and needs to understand which sources B accepts, how B processes attributes, and how B ensures authentication conditions.

If B adds a new IdP without appropriate source restrictions, the set of identities able to reach A can change even though A's issuer configuration remains unchanged. This is a change affecting the trust boundary, not merely an operational detail of B.

The contract between A and B may need to specify:

- Permitted upstream identity sources.
- How to distinguish organizations and attribute provenance.
- How authentication assurance levels across sources are handled.
- Stability of identifiers issued by B.
- Obligations to notify on changes and handle upstream incidents.

One must not inflate the assurance level of a sign-in merely because it passes through multiple federation layers. A broker issuing a new token also does not automatically prove the user just performed fresh authentication or completed MFA per the application's requirements.

## 8. Establishing and Modifying a Trust Relationship

An onboarding workflow may include:

1. **Confirm purpose and owner:** identify the issuer, recipient, identity population, and resources being opened.
2. **Agree on identity contract:** align on identifiers, attributes, authentication levels, lifecycle responsibilities, and sharing scope.
3. **Verify initial configuration:** obtain issuer, endpoints, and metadata via controlled channels; cross-check with authorized parties.
4. **Register parties:** specify client or entity IDs, redirect URIs, or appropriate receiving endpoints.
5. **Apply least-privilege mapping:** do not add privileged roles merely to test connectivity.
6. **Test both acceptance and rejection:** include valid cases alongside wrong-source, wrong-target, and invalid-condition evidence.
7. **Approve and release configuration:** record version, implementer, approver, and test evidence.
8. **Monitor post-deployment:** watch for errors, key changes, attribute drift, and unexpected account or permission creation.

Modifying redirect URIs, issuers, metadata sources, or group mappings can alter the trust boundary. Administrative access control, appropriate step-up authentication, change history, and rollback readiness before faults occur are necessary.

Rolling back technical configuration does not automatically undo accounts or permissions created during misconfiguration. Impacts that occurred must be reconciled and handled per policy.

### Key Rotation and Compromised Keys Are Two Distinct Scenarios

Planned key rotation may require a transition window so parties receive the new key and process still-valid evidence per policy. The transition window must be managed; do not keep all old keys indefinitely.

When a signing key is compromised, do not continue trusting the key simply because it remains in cache or an old transition plan. Incident response must decide on key removal, relationship restrictions, handling of related evidence and sessions, and coordination with affected parties.

Automating metadata updates aids operations, but does not replace trust-source governance. There must be ways to detect failed updates, unreachable sources, or improper changes, along with a cache policy with clear bounds.

## 9. Revoking Trust and Handling the Access Lifecycle

When a partnership ends or an incident occurs, disabling a trust relationship typically aims to stop the application from accepting new evidence under that relationship. However, it does not guarantee all access has ceased.

Separate consideration is needed for:

| Target | Actions That May Be Required |
|---|---|
| New sign-in flows | Disable the corresponding trust configuration or acceptance conditions |
| Existing application sessions | Identify and terminate per the application's mechanisms |
| Issued tokens or credentials | Revoke or enforce validity controls per system capabilities |
| Local accounts and granted permissions | Deprovisioning, permission revocation, and reconciliation |
| Sync jobs or JIT provisioning | Prevent automatic recreation of accounts or permissions |
| Metadata, key, and policy caches | Update per revocation procedures to avoid continuing to accept stale configs |
| History and evidence | Retain data needed for audit and investigation |

An application may continue permitting local sessions after an issuer is disabled if there is no mechanism linking and terminating sessions. It is necessary to know which session was established from which relationship so response actions have accurate scope.

Conversely, disabling an entire shared IdP can impact multiple organizations or applications. If the issue belongs to a single tenant, group, or key, scoping appropriate to the architecture and risk level must be evaluated. Do not assume a broad-scope measure is required in every incident.

When a metadata source is temporarily unreachable, the system must not disable signature verification or expand the issuer list on its own. Using cached data must follow explicit validity policies and existing verification capabilities.

## 10. Verifying the Trust Boundary with Concrete Scenarios

A single successful sign-in only proves the happy path works. Cases where the system must reject also need verification.

| Scenario | Outcome Required |
|---|---|
| Evidence with right issuer, audience, and transaction, meeting policy | Proceed to internal account mapping and permission checks |
| Valid signature but audience belongs to another application | Reject use for the current application |
| Evidence from an unapproved issuer | Reject; do not fetch config dynamically to expand trust |
| Expired token or assertion | Reject per profile time conditions |
| Response fails required transaction binding | Reject per supported flow |
| Another tenant using the same IdP platform | Reject if outside the permitted organization set |
| Group claim lacks an approved mapping | Do not grant permissions from that claim |
| Identities share email but come from different sources | Do not merge accounts automatically |
| Relationship has been disabled | Block new sign-ins under that relationship |
| New key during a valid key rotation | Accept once updated and verified against trust configuration |

Additionally, lifecycle changes must be tested: blocked upstream accounts, departed users, changed role mappings, and terminated relationships. Results must reflect actual session and token limits, not only new sign-in status.

Audits should record relationship ID, configuration version, check outcomes, and transaction IDs sufficient for investigation. Do not log intact tokens, credentials, or all sensitive attributes merely for debugging convenience.

## 11. Example: Partner Permitted to Read One Project's Data

Company A opens a project portal for partner B's employees. The goal is to let assigned personnel from B read project P data, without opening portal administration rights.

Relationship design includes:

- A accepts one specific issuer from B for the project portal application.
- Only organization B and eligible users are accepted.
- Federated identifiers carry clear source scope; no automatic email matching.
- The agreed group maps to project P's read role.
- Portal administration rights are managed separately by A and never derived directly from arbitrary group claims.
- Both sides have contacts for key changes, incident notifications, and partnership termination.

When B sends valid evidence intended for another application, A rejects it. When B sends a `global-admin` group without an approved mapping, A grants no administrative permissions.

When the partnership ends, A disables the federation link for new sign-ins, handles related sessions and tokens per architecture, revokes project permissions, and reconciles accounts. Deleting a single issuer configuration line is not enough to prove all access from B has ended.

## 12. Self-Check

1. Why does trusting an IdP not mean trusting every attribute and every role it issues?
2. Why cannot a key self-designated by an untrusted message be used to establish a trust source?
3. How must a valid signature with the wrong audience be handled?
4. If a broker adds an upstream IdP, how can that affect the trust boundary of downstream applications?
5. Why is disabling a federation relationship insufficient to conclude all sessions have ended?
6. What evidence should be preserved when changing a partner group mapping to an internal role?
