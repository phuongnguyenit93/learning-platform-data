# Federated authentication in PAM

## Lesson Objectives

**Federated authentication** allows a system to rely on authentication results provided by a trusted identity system. In Privileged Access Management (PAM), an administrator can authenticate at an Identity Provider (IdP) and then access PAM without PAM needing to directly receive that person's login password in the federated flow.

This centralizes authentication, MFA, and part of the identity policy. However, PAM must still verify the evidence, map the identity accurately, and decide permissions for using special assets.

After this lesson, you will be able to:

- Distinguish federated authentication, SSO, account provisioning, and privileged access assignment.
- Explain the roles of the IdP, PAM, and target systems.
- Identify verification points in SAML or OpenID Connect flows.
- Design identity, group, and role mappings without unintended privilege expansion.
- Handle key rotation, account deactivation, multiple sessions, and IdP outages.
- Store evidence to trace from a federated identity to a privileged session or account on a target.

System names, claims, group IDs, and data structures in this lesson are illustrative. Configuration snippets describe design intent, not configuration that can be loaded directly into a specific product.

## 1. What does federated authentication change?

A direct login model may require users to submit passwords to PAM so PAM verifies them itself or delegates verification to an identity source.

In a federated model:

1. PAM redirects the user to the IdP or uses a configured federation flow.
2. The IdP authenticates the user and applies relevant policies.
3. PAM receives the result according to the established protocol.
4. PAM verifies the result and maps it to an internal identity.
5. PAM creates its own session if conditions are met.
6. Special permissions are evaluated separately when the user requests an asset or action.

PAM should not treat a self-declared "login succeeded" notice from the browser as evidence. The result must be verified against the protocol and trusted configuration.

### Example

Mai is an operations engineer. Mai signs in to the corporate IdP using an appropriate MFA method, then is redirected back to the PAM portal.

This result helps PAM identify who Mai is. It does not automatically grant Mai permission to read every secret in the vault or open every production session.

PAM may show Mai only assets within her job scope. To use an administrative role for one hour, Mai must still have approval, a JIT grant, and session conditions per policy.

## 2. Distinguishing easily confused concepts

| Concept | Meaning | What is not automatically guaranteed |
|---|---|---|
| Federation | A trust relationship to accept authentication results from another party | Does not automatically grant all permissions in the relying application |
| Single Sign-On (SSO) | Experience of using a login session to access multiple services | Does not necessarily create a fresh authentication at every service |
| Provisioning | Creating, updating, or disabling account objects | Does not prove a person is currently logging in validly |
| Authorization | Deciding which actions a user is allowed to perform | Does not rest solely on the IdP having authenticated successfully |
| JIT provisioning | Creating an account when a user logs in under defined conditions | Does not mean special permissions exist only temporarily |
| JIT privileged access | Granting special permissions within a controlled window or duration | Does not replace authenticating the human user |

A deployment may use federated authentication alongside a separate account synchronization mechanism. The two flows must coordinate but should not be treated as the same thing.

Similarly, PAM may use a directory to fetch groups or HR data. Verifying passwords directly over a directory protocol does not automatically become federated authentication under an assertion or token model.

## 3. Roles and trust boundaries

```text
                     HR / identity source
                              |
                              v
Administrator <------------> IdP
      |                       |
      | authentication result | auth policies, MFA,
      | per protocol          | signing keys, IdP session
      v                       |
PAM: Service Provider / Relying Party
  - verify evidence
  - map identity
  - create PAM session
  - evaluate permissions, JIT/JEA, and approvals
      |
      +----> Vault / credential or permission issuance mechanism
      |
      v
Session broker / access mechanism
      |
      v
Target assets: servers, databases, infrastructure
```

This is a functional diagram. Components may be integrated or deployed separately.

### 3.1. What is the IdP responsible for?

The IdP manages authentication per its policies, generates evidence, and protects signing keys or the issuance mechanism for that evidence. The IdP may also provide attributes such as identifiers, groups, or authentication methods.

Because PAM trusts results from the IdP, compromising the IdP or federation administration rights can directly impact privileged access. IdP admin accounts, signing keys, application configuration, and change processes must be protected.

### 3.2. What is PAM responsible for?

PAM determines which IdPs are trusted, what evidence is valid, and which identities are accepted. PAM must verify conditions such as issuer, recipient/audience, validity period, and correlation with the login transaction.

Afterward, PAM decides permissions within its own domain. Having the IdP issue a group claim does not mean that group is allowed to create PAM administrators without an explicit mapping.

### 3.3. Do target systems automatically recognize federated identities?

Not necessarily. A legacy server might only understand local accounts or a different authentication protocol.

PAM can hold credentials in a vault, establish sessions, and map Mai's personal identity to a technical account on the target machine. That flow requires separate credential and evidence controls.

Do not forward the PAM portal login ID token or assertion to a target machine and assume the target must accept it. Each piece of evidence has its own designed audience, purpose, and scope.

## 4. SAML and OpenID Connect at the level needed for PAM

Two common mechanisms are SAML and OpenID Connect (OIDC). They have different ways of representing, exchanging, and verifying evidence; their rules should not be mixed.

### 4.1. SAML

In a SAML flow, PAM typically acts as the Service Provider (SP), while the IdP provides messages or assertions about the user.

Conceptually:

1. PAM initiates the login request.
2. The browser is redirected to the IdP.
3. The IdP authenticates or evaluates an existing session.
4. The SAML result is sent back to PAM's configured endpoint.
5. PAM verifies the message using a library and trusted configuration.
6. PAM maps the identity and then evaluates session creation.

Relevant checks may include issuer, signature on the component that needs to be trusted, trust key, audience, recipient, destination, validity period, and correlation with the original request.

PAM must use the exact content that was verified when processing the identity. A valid signature on one part of a message does not allow the application to trust all other parts.

For flows expected to be SP-initiated, correlation with a pending request must be checked. If IdP-initiated flows are supported, separate configuration and evaluation are required so that messages not bound to a transaction are not accidentally accepted solely because the signature is valid.

Processing XML and signatures has many security subtleties. Use maintained libraries with appropriate configuration; do not write a signature verifier from scratch.

### 4.2. OpenID Connect

OIDC is an authentication layer built on top of OAuth 2.0. OAuth 2.0 serves authorization; an arbitrary access token is not by itself valid OIDC login evidence.

PAM is usually the Relying Party or client. An authorization code flow can be described as follows:

1. PAM creates a login transaction and redirects the user to the IdP.
2. The IdP authenticates the user according to policy.
3. The IdP returns an authorization code to the registered callback.
4. The appropriate PAM component exchanges the code via the configured mechanism.
5. PAM verifies the ID token and transaction bindings.
6. PAM maps the identity, evaluates conditions, and creates a session.

PKCE helps protect the use of authorization codes. Client secret management depends on the client type; do not embed confidential client secrets into browser-executed code.

PAM must verify relevant protocol properties such as issuer, audience, validity period, signature or protection mechanism per configuration, along with original request constraints.

Values such as `state` and `nonce` play different roles in transaction binding and flow protection. They must be generated, stored, and verified according to the library and deployment model; do not assume having a parameter in the URL provides complete protection.

An ID token intended for client login is not a universal substitute for access tokens across all APIs. APIs must check evidence matching their specific purpose and audience.

### 4.3. Common configuration points to clarify

| Configuration point | Purpose |
|---|---|
| Trusted IdP/issuer | Avoid accepting identities from out-of-scope issuers |
| Audience and application | Avoid accepting evidence intended for another application |
| Callback or message-receiving endpoint | Deliver results to the right place and restrict bad redirects |
| Keys and metadata sources | Use only trusted information to verify evidence |
| Allowed algorithms | Avoid accepting arbitrary signing or protection methods |
| Validity period and transaction correlation | Limit stale, replayed, or mis-bound evidence |
| Identity claims and mapping | Correctly translate external identities into PAM users |

Do not fetch verification keys arbitrarily from a URL specified by an untrusted message itself. Key and metadata sources must belong to a configured trust relationship with controlled updates.

## 5. Identity mapping: where permissions are easily misassigned

### 5.1. Use stable identifiers within the right trust domain

Display names and emails can change or be reused. They should not be used as the sole key to automatically link a new identity to an existing privileged PAM account.

With OIDC, the issuer and subject pair is typically a critical basis for distinguishing identities within an application context. Subject should not be treated as a global identifier independent of issuer. Some models issue different subjects for different clients, so changing applications or issuance models requires a mapping plan.

With SAML, choose a stable, unique identifier suitable for the IdP domain, and understand the semantics of the attribute or NameID used. Not all NameIDs share the same lifecycle or stability.

A conceptual mapping might include:

```yaml
identity_mapping:
  trusted_issuer: corp-idp
  external_subject: subject-7258
  local_principal_id: pam-person-041
  display_name: Mai Nguyen
  status: active
```

This is an illustrative record. `trusted_issuer` in a real system must tie to a specific verified issuer configuration, not just an arbitrary user-supplied name.

### 5.2. Account linking must be controlled

If someone already has an internal PAM account and starts using federation, linking must prove the exact subject and follow a defined process.

Automatically linking accounts solely because emails match can cause account takeover if:

- Another IdP can issue the same email address.
- An email is reused after former staff leave the organization.
- An attribute is unverified or outside the expected administrative domain.
- Multiple tenants or organizations have different naming rules.

A migration must record pre- and post-mappings, check for duplicates, handle locked accounts, and provide controlled recovery. Do not bypass the locked state of a local account when creating a new link.

### 5.3. Multiple tenants and external users

If accepting multiple IdPs or tenants, each trust domain must be clearly bounded. Do not accept an arbitrary issuer simply because the token has a valid signature under some key.

Vendor personnel may authenticate at their own organization, but access into the asset owner's PAM still requires onboarding conditions and an appropriate sponsor.

An external IdP authenticating a technician does not mean that technician can self-register as a PAM administrator.

## 6. Mapping claims to least privilege

### 6.1. Claims are inputs, not arbitrary grant commands

An IdP may issue groups or attributes. PAM should use only defined claims from permitted issuers with explicit mapping rules.

Example:

```yaml
federation_access_policy:
  issuer_reference: corp-idp-trust-01
  accepted_subjects: governed_workforce_identities
  unknown_identity: deny_until_onboarded
  default_privileged_role: none
  allowed_group_mapping:
    - external_group_id: group-platform-ops-stable-id
      pam_role: request-platform-maintenance
  privileged_activation:
    require_approval: true
    require_jit_grant: true
    enforce_asset_scope: true
```

This example illustrates the intent: group members may be allowed to request a type of work, but do not automatically receive standing administrative permissions.

If the organization allows JIT provisioning, new accounts should receive only a defined initial level of access. Creating an account at login does not equate to pre-granting vault access or system administration permissions.

### 6.2. Use group identifiers and sufficiently narrow rules

Group display names can change or collide. Whenever possible, use stable group identifiers within the trust domain and manage mappings as security configuration.

It is necessary to understand:

- Who can add people to the source group.
- How nested groups are handled.
- How frequently attributes are updated.
- When a user belongs to multiple groups, how permissions combine.
- How missing, truncated, or reference-represented claims are handled.

Do not treat a missing group claim as a reason to assign a broad default role. If additional information must be fetched, an authenticated and appropriately authoritative source must be used.

### 6.3. Protecting mapping policies

Someone with permission to edit group-to-role mappings can alter the permission scope of many people without editing individual accounts. Therefore, these changes require privileged control, testing, appropriate approval, and audit evidence.

If a source group can create PAM administrators, membership management for that group becomes part of the privileged control path. Do not protect only the PAM UI while ignoring groups at the IdP.

PAM administration roles, secret-usage roles, and audit-viewing roles should also be separated according to organizational goals. Federated login does not require merging them into a single shared role.

## 7. MFA, authentication freshness, and policies in PAM

Federation can help PAM consume MFA results from the IdP, but it is necessary to know what those results actually mean.

Questions to clarify:

- Which method was used for the relevant authentication?
- When did that authentication occur?
- Was the evidence issued by a trusted source and properly verified?
- Does the assurance level satisfy the requested PAM action?
- Did the IdP merely reuse an old SSO session without generating fresh evidence?

A new token or new redirect does not by itself prove the user just performed interactive authentication. If operations such as credential reveal require fresher or stronger evidence, PAM must prompt appropriately and verify the result.

Claim names or how assurance levels are represented depend on the protocol and integration contract. Do not infer "strong MFA" merely from an arbitrary string without an agreed semantic mapping.

Strong authentication also does not replace device conditions, approvals, JIT, or session monitoring capabilities.

## 8. Three session lifecycles to coordinate

After federated login, multiple separate states may exist:

| Layer | Example |
|---|---|
| IdP session | Cookie or login state at the identity provider |
| PAM session | Web session or token for the PAM portal |
| Target permissions and sessions | JIT grant, SSH/RDP connection, database session, or related tokens |

Logging out of one layer does not automatically guarantee all remaining layers end.

### 8.1. Logout does not mean full revocation

Federated logout capabilities depend on protocols, configuration, and the capabilities of participating parties. They must be verified rather than assumed.

An already-created PAM session may continue along its lifecycle even after the IdP session ends. Issued tokens may also remain valid until expiration or rejection via actual enforcement mechanisms.

An administrative connection opened through PAM may exist independently of the login web page. Know who can terminate the connection and what state remains on the target machine afterward.

### 8.2. Disabling a user

When staff leave or are emergency-locked, a handling procedure is required:

1. Block new authentication or session creation from the relevant identity source.
2. Disable or restrict the PAM account via lifecycle mechanisms.
3. Terminate PAM sessions or tokens when supported by the system and required by policy.
4. Revoke temporary grants, administrative sessions, and related target permissions.
5. Handle revealed or issued credentials according to secret type and dependencies.
6. Verify the actual outcome and remaining latency.

Locking the account at the IdP is an important step, but does not automatically delete all existing permissions or sessions. Events, synchronization, re-checks, or appropriate revocation mechanisms must be coordinated.

Similarly, removing someone from a group does not guarantee a PAM session using an old permission snapshot will update immediately. Define validity durations, caches, and re-evaluation points.

### 8.3. Machine and workload identities

An automated task should not use an administrator's SSO cookie or share MFA methods to run long-term.

Workload identities require authentication and authorization mechanisms suited to the platform, along with lifecycle-managed credentials. User federation at the PAM portal is not automatically an authentication design for every backend service.

## 9. Operating trust relationships and handling incidents

### 9.1. Key and metadata lifecycle

An IdP may rotate signing keys or endpoint details. PAM needs a way to update trust sources in an authenticated and controlled manner.

A key-rotation plan should define:

- Which metadata sources or key sets are permitted.
- How sources are authenticated and configurations protected.
- Cache durations and how new keys are discovered.
- Overlap windows with old keys, if designed.
- Pre-testing and error monitoring.
- How to stop trusting a key suspected of compromise.

Do not retain old keys indefinitely merely to avoid disruption. Conversely, removing old keys too early can break flows in a valid transition window.

If signing key compromise is suspected, rotating the key may not be enough. Assess evidence or sessions created under that trust relationship, consider revocations, and review related privileged access.

### 9.2. IdP unavailability

If PAM does not receive valid evidence, do not automatically fall back to bypassing authentication.

An organization may need an independent emergency access path for IdP outages, but that path must be designed, protected, and tested beforehand. Define accounts, accountable owners, asset limits, credentials, time bounds, and evidence.

Do not let a SAML or OIDC error automatically activate a default broad-permission account. An emergency path must be a controlled operational decision, not an accidental consequence of a broken integration.

### 9.3. Clock skew, attestation, and configuration errors

Time drift can cause evidence to appear not yet valid or already expired. Synchronize clocks and define explicit allowed skew limits.

Misconfigured issuer, audience, callback, or keys can cause login rejections. When troubleshooting, compare configuration sources and secure logs; do not "quick-fix" by disabling signatures, skipping audience checks, or accepting all issuers.

Messages shown to users should be helpful enough for support without exposing tokens or sensitive details. Support logs must be filtered to avoid keeping raw assertions or tokens in unprotected locations.

### 9.4. Risks to monitor

| Scenario | Controls to consider |
|---|---|
| Login result intended for another application | Audience checks and application configuration |
| Evidence replayed outside a transaction | Correlation, validity period, and protocol-appropriate replay protection |
| Out-of-scope issuer or tenant | Explicit trust lists and onboarding conditions |
| Claims mapped to overly broad roles | Least-privilege rules, change control, and testing |
| Post-login cookie or session stolen | Session protection, device checks, auth freshness, and revocation |
| IdP or federated app administration compromised | Protection of admin rights, keys, configuration, and monitoring |
| Old identity mis-linked to a new account | Stable identifiers and account-linking workflows |

MFA at the IdP protects part of the authentication path, but does not eliminate risks of session theft, misconfigured trust, or overly broad granted permissions.

## 10. Practical scenario: operations engineer entering PAM

### 10.1. Context

Mai belongs to the platform operations team and needs to read logs on `app-prod-02` under ticket `INC-842`.

Scenario design:

- PAM trusts only a defined corporate IdP configuration.
- External identities map to a PAM principal using a stable identifier.
- The source group allows Mai to request a maintenance role, without auto-granting admin.
- Production work requires approval per policy.
- PAM opens the session through a broker and keeps target credentials in a vault where supported.
- Permissions and sessions must be time-bound and evidenced.

### 10.2. Valid flow

```text
Mai requests PAM login
  -> PAM creates federated transaction
  -> IdP authenticates and applies policies
  -> PAM verifies the result intended for it
  -> Maps to Mai's principal
  -> Creates PAM session with initial scope
  -> Mai requests to read app-prod-02 logs
  -> Approvals and JIT conditions satisfied
  -> PAM grants permission / opens restricted session
  -> Work finishes, revoke and reconcile
```

At each step, the previous step's result is a necessary condition in this flow, but does not replace all conditions of subsequent steps.

### 10.3. Variations to handle

| Variation | Appropriate behavior |
|---|---|
| Someone from another IdP has the same email as Mai | Do not auto-map to Mai's privileged account |
| Result has a valid signature but a different audience | Reject per protocol checks |
| Mai has a valid identity but is not onboarded to PAM | Deny or follow onboarding policy, do not assign broad permissions |
| Group claim is missing | Do not infer default special permissions |
| Old SSO session does not satisfy freshness for checkout | Require appropriate evidence and verify the result |
| Mai is locked while a PAM session is still open | Trigger revocation workflows across relevant layers |
| IdP rotates keys as planned | PAM updates trust source and verifies transition |
| IdP is down | Apply failure behavior or designed emergency path |
| User logs out of PAM portal | Separately check IdP, token, and admin session states per policy |

### 10.4. A high-impact mapping bug

Suppose configuration uses a rule: anyone with a group name claim containing the string `admin` receives the PAM administrator role.

An unrelated group such as `training-admin-assistants` could accidentally match. If an external provider also emits a similarly named group, the blast radius can be even wider.

Replace this with specific group-ID mappings within the right trust domain, identify who manages the groups, avoid granting roles beyond intended scope, and test disallowed cases.

After fixing the configuration, review accounts, grants, or sessions created under the old rule. Merely fixing configuration does not automatically revoke all existing permissions.

## 11. Verification before going into production

Test in permitted environments, with authorized identities and assets. Beyond successful login flows, confirm the cases that must be blocked.

| Test | Expected result |
|---|---|
| Result from an out-of-scope issuer or tenant | No PAM session created |
| Evidence for a different audience | Rejected |
| Invalid signature or protocol protection | Rejected, do not proceed to trust mapping |
| Expired or not-yet-valid evidence | Handled per configured time checks |
| Result not matching a pending transaction | Do not create or mis-attach a session |
| Callback or redirect path outside configuration | Do not forward results to arbitrary destinations |
| Old login evidence replayed against design | Cannot be reused outside permitted conditions |
| Duplicate email from another identity | Does not take over an existing PAM account |
| Missing, colliding, or unlisted groups | Do not generate default special permissions |
| Source group membership change | Permissions updated or revoked within defined bounds |
| Source account locked | New access blocked and session/grant layers verified per procedure |
| Planned key rotation | Proper transition while maintaining trust checks |
| Unrecognized key appearing in message | Do not dynamically fetch or trust unconfigured keys |
| IdP failure | Do not automatically bypass authentication |
| Single-layer logout | Observe and confirm behavior of remaining layers |
| Direct PAM API call after permission change | API still enforces appropriate permissions and status |

Depending on the protocol, a test may need adaptation to the supported flow. Do not assume all products share the same logout, replay protection, or group update mechanisms.

Configuration recovery and emergency paths should also be tested. A procedure that exists only on paper may fail when the IdP or trust keys actually experience an outage.

## 12. Operational evidence and auditing

To trace a federated privileged access event, it must be possible to connect:

```text
Issuer + external identifier
    -> PAM Principal
    -> Login event and associated auth evidence
    -> Permission decision and approvals
    -> JIT grant or vault request
    -> PAM session and target account
    -> Activity, termination, and revocation
```

Useful information includes:

- Trust relationship configuration and applied version.
- Stable user identifier, session ID, and correlation ID.
- Timestamp, verification result, and log-safe error category.
- Applied claim/group-to-role mapping.
- Approval outcomes, grants, and accessed assets.
- Changes to issuer, endpoint, key, or mapping configuration.
- Lifecycle events such as account lockouts and revocations.
- Target execution results when confirming impact is needed.

Do not log passwords, private keys, session cookies, authorization codes, or raw tokens in standard logs. Assertions may also contain personal data or sensitive enough information to warrant protection.

References or sensitivity-reduced data can be used for correlation. Log stores must have appropriate access controls, retention periods, and modification/deletion controls.

Time synchronization and explicit timezone recording help reconcile IdP, PAM, vault, and target machines. When sync delays or log gaps occur, note the limitation rather than concluding immediate revocation without evidence.

## 13. Common mistakes

**Treating federation as automatic authorization.** It helps identify users from a trusted domain; PAM permissions still require separate policies.

**Treating any access token as login evidence.** Tokens and assertions must match the protocol, purpose, audience, and corresponding checks.

**Using email as the sole account-linking key.** Emails can change, be reused, or collide across trust domains. Strict identifiers and linking procedures are required.

**Trusting a group claim without knowing who manages the group.** Group management permissions can become an indirect privileged grant path.

**Equating JIT provisioning with JIT access.** An account created at login can still receive standing permissions if poorly designed.

**Disabling signature or audience checks to troubleshoot errors.** This undermines the trust relationship itself; fix the configuration or use a proper emergency path instead.

**Assuming IdP logout ends all target sessions.** Each layer's lifecycle must be verified and backed by actual revocation mechanisms.

**Keeping user sessions to run long-lived automated tasks.** Workloads need their own identities and credential lifecycles.

## 14. Self-check

1. What does PAM trust when accepting a result from an IdP?
2. Why is someone who succeeds at federated login not allowed to read all secrets in the vault?
3. How does SSO differ from a fresh authentication?
4. Why are issuer and stable identifiers more important than display names when mapping accounts?
5. How does JIT provisioning differ from JIT privileged access?
6. If the IdP locks an account, what additional states need to be checked?
7. When the IdP rotates keys, why shouldn't all keys be accepted to avoid errors?
8. What evidence helps trace from a federated user to an administrative account on a target?

### Suggested answers

1. PAM accepts an authentication result within the scope of a trust relationship after verifying protocol, configuration, and context.
2. Authentication establishes identity; vault access also depends on roles, assets, approvals, JIT, and usage conditions.
3. SSO may reuse an old IdP session; only when evidence satisfies freshness requirements can a new authentication be concluded.
4. Names and emails can change or collide; identifiers must be interpreted within the right trust domain and lifecycle.
5. One mechanism creates accounts upon login; the other limits how long special permissions exist.
6. PAM sessions/tokens, grants, target sessions, temporary permissions, and issued or revealed credentials.
7. Keys are part of the trust basis. Accepting keys arbitrarily could allow externally forged evidence.
8. Issuer-subject mapping to the PAM principal, session ID, requests/approvals, grants, target asset and account, along with execution logs.

## Conclusion

Federated authentication enables PAM to use a centrally governed authentication source while establishing a trust boundary that must be protected and verified. Correct protocol configuration, accurate identity mapping, and claim restrictions form the foundation of that boundary.

Special permissions still require least privilege, JIT/JEA, a vault, session controls, and evidenced revocation. By thoroughly managing IdP sessions, PAM sessions, and target states, an organization can trace from the authenticated human to the permissions actually used and when those permissions ended.
