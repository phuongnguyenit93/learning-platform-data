# Identification failure

Identification failure is a weakness that prevents a system from accurately identifying the principal, account, workload, tenant, or object participating in an operation. Errors can arise when creating identities, looking up accounts, normalizing identifiers, linking identities across systems, handling duplicate accounts, changing email/phone numbers, recovering accounts, or mapping claims from an identity provider. When a system associates a request with the wrong principal, an attacker can impersonate someone else, access the wrong tenant, take over a recycled account, or corrupt audit attribution.

Identification, authentication, and authorization are three related yet distinct steps. Identification answers "which principal is this"; authentication verifies the requester controls an authenticator for that principal; authorization decides what the principal is permitted to do on a resource. A successful login does not prove the identity mapping is accurate, and a valid identifier does not prove the sender owns that identity.

Within the attack surface, trace identifiers from their entry point to where they select an account, tenant, session, credential, role, or resource. The goal is to ensure identifiers are unique within the proper namespace, normalized consistently, bound to verified identities, governed by a clear lifecycle, and cannot be arbitrarily swapped by a requester to switch to another principal.

## 1. What is identification failure?

Identification failure occurs when a system cannot accurately determine or preserve the identity of a subject in an activity. Causes may include non-unique identifiers, incorrect mappings, stale identifying data, inconsistent normalization, recycled accounts, overly broad federation trust, or lookup logic based on unverified input.

Examples:

- Two accounts share the same email after an import or migration.
- A system strips dots or changes letter casing using rules incompatible with the identity provider.
- A closed account's email/phone is reassigned to a new person while the old record remains.
- An API accepts a client-supplied tenant ID and uses it directly to select identity context.
- An OIDC/SAML subject is mapped using a mutable attribute instead of a stable identifier.
- Account recovery binds a new authenticator to the wrong account.
- Services share a single service account, making it impossible to identify the actual workload.

Identification flaws can lead to authentication bypass, account takeover, cross-tenant access, privilege confusion, or inaccurate audit attribution. Trace data flows and trust relationships to pinpoint the exact point of failure.

## 2. Distinguishing identification, authentication, and authorization

| Concept | Question | Example |
|---|---|---|
| Identification | Which principal is being referenced? | Account ID, subject identifier, workload identity |
| Authentication | With what does the requester prove control over the identity? | Password, passkey, certificate, token |
| Authorization | Which actions is the principal permitted to perform? | Role, scope, resource policy |
| Accountability | Can who performed the action be traced? | Audit actor, session, correlation |

A system can validate a password correctly yet still pick the wrong account if the identifier lookup is flawed. Conversely, it can identify the right account while authorization fails. When classifying a weakness, specify which step failed and the resulting consequence.

## 3. Identifiers are not authenticators

Identifiers are typically used to locate a record or principal; they are not proof of identity ownership.

Example identifiers:

- Username, email address, phone number.
- Immutable internal ID or subject ID.
- Tenant ID, organization ID, project ID.
- Service account name or workload subject.
- Device ID, certificate subject, or URI SAN.
- External identity key from an IdP.

Authenticators or proofs can be passwords, passkeys, private keys, certificates, tokens, or other factors. Never grant access merely because a requester knows an account ID, email, or username. Every sensitive operation must verify the authenticator and authorization per policy.

## 4. Identity namespaces and uniqueness

An identifier is unique only within a defined namespace. A username may be unique within a tenant yet not across the entire system; an account number may collide between two systems; an external subject is unique only within its issuer's scope.

Design:

- Define clear namespaces for each identifier.
- Use an immutable internal ID as the primary linkage key.
- Combine issuer/tenant with external subject when mapping federation.
- Enforce uniqueness at the database or identity store, not only in the UI.
- Define collision handling during imports/migrations.
- Do not assume emails are globally unique or immutable.
- Do not reuse deleted IDs if doing so could confuse audits or old references.

An identifier valid in namespace A may point to a different principal in namespace B. Every lookup must include the required context.

## 5. Immutable IDs and mutable attributes

Email, phone, username, display name, and department can change. Immutable subject/account IDs are designed to preserve stable links throughout the identity lifecycle.

Principles:

- Use an internal immutable ID as the primary key.
- Store email/phone as attributes with verification status and history.
- Store external issuer and subject when linking federated identities.
- Maintain a clear mapping table between internal IDs and external identities.
- Do not change the primary key when a user updates their email or name.
- Retain change history for auditing and account merge handling.
- Verify attribute ownership before using it for recovery or account linking.

Do not use email as the sole key merely because it is convenient for login. Emails can be changed, reassigned, or belong to domains managed by another party.

## 6. Normalization and canonicalization

Normalization converts identifiers into a standard form before comparison or lookup. If components normalize differently, the same input may be treated as two identities, or different inputs may collapse into one.

Review:

- Are case-folding rules consistent across UI, API, database, and IdP?
- Is Unicode normalization defined?
- Are whitespace, control characters, and invisible characters handled?
- Is the email local-part lowercased or altered under invalid assumptions?
- Are phone numbers normalized for country code and extensions?
- Do usernames contain visually similar (confusable) characters?
- Does database collation differ from application logic?

Do not apply one universal normalization rule to every identifier type. Follow each namespace's semantics and store both display and canonical values when needed. Avoid automatically merging two identities merely because strings look alike.

## 7. Unicode, confusables, and homoglyphs

Unicode allows visually similar characters or multiple equivalent representations. Attackers can register display names resembling real users, causing UI confusion or exploiting inconsistent comparison systems.

Measures:

- Choose appropriate character repertoires for usernames and identifiers.
- Use defined and tested Unicode normalization.
- Detect confusable or mixed-script characters per policy.
- Display domain/issuer and immutable IDs in sensitive administrative screens.
- Never use display names as proof of identity.
- Preserve raw input for auditing when needed.
- Check how identifiers render in logs, emails, and approval UIs.

Confusable detection helps spot spoofing but does not replace uniqueness, authentication, or review. Do not auto-merge accounts solely due to similar names.

## 8. Account enumeration and response information

Account enumeration occurs when responses or timing allow an attacker to determine which identifiers exist. Enumeration can aid phishing, credential stuffing, password spraying, or targeting privileged accounts.

Controls:

- Use appropriate, consistent responses for nonexistent accounts, wrong passwords, or restricted accounts.
- Avoid disclosing excessive detail in login, recovery, and invitation flows.
- Rate limit by account, IP, device, and risk signals.
- Detect probing patterns across multiple identifiers.
- Avoid noticeable timing differences across lookup branches.
- Keep detailed troubleshooting info in controlled internal audits.
- Balance privacy with legitimate users' ability to recover accounts.

Generic messages should not prevent helping legitimate users. Provide next-step guidance via a verified channel without revealing account existence to unauthenticated requesters.

## 9. Signup and identity proofing

Account registration must verify whether the requester is authorized to create an identity in the namespace. Proofing strength depends on the impact of the account and accessible data.

Review:

- Are email/phone verified before being used for recovery or notifications?
- Is organization/tenant membership verified by an owner rather than solely self-asserted by the requester?
- Are invitation reuse and enrollment token replay prevented?
- Are domain ownership and account claims controlled?
- Is there an approval process for privileged identities or vendor accounts?
- How are duplicate identities handled?
- Are creator, approver, and invitation source audited?

Do not treat entering an email in a company domain as proof of employment. Use authoritative sources or appropriate sponsor/approval workflows.

## 10. Login identifiers and account lookup

Login commonly accepts a username, email, phone, or external subject and looks up the corresponding account. Lookups must specify namespace and prevent input from altering queries outside scope.

Controls:

- Use parameterized queries or safe ORMs.
- Normalize according to the identifier type's rules.
- Restrict lookups within verified tenant/issuer context.
- Treat duplicate records as an error state rather than arbitrarily picking the first record.
- Never fall back to fuzzy matching for authentication.
- Do not use display names or ambiguous aliases as lookup keys.
- Audit login attempts and account resolution outcomes.

If a lookup returns multiple records, the system must handle the collision through a governance workflow. Picking the first or latest record can bind authentication to the wrong principal.

## 11. Account linking and identity merging

Account linking connects multiple identity providers or sign-in methods to the same internal account. Merging combines two account records into one. These are sensitive operations because they can transfer privileges, data, and history.

Requirements:

- Authenticate both the existing account and the identity being linked.
- Never link solely based on matching email.
- Require user confirmation through an authenticated session and step-up authentication.
- Verify tenant, issuer, and subject.
- Evaluate conflicts in roles, ownership, and data classification.
- Log before/after audit records and the acting actor.
- Provide rollback or support procedures for mistaken links.

Do not allow users to link an external identity already bound to another account without an ownership resolution workflow. Merging must preserve provenance and avoid implicit privilege transfer.

## 12. Reusable emails, phones, and attributes

Email addresses and phone numbers can change owners or be recycled. If a system uses them as long-term identifiers, an old account can become bound to a new person.

Measures:

- Separate immutable account IDs from email/phone.
- Verify ownership before adding or changing attributes.
- Require re-authentication or step-up for sensitive changes.
- Notify changes via previously verified channels where appropriate.
- Revoke old recovery methods and update sessions per policy.
- Apply a grace period or review when changing critical recovery factors.
- Handle domain/email recycling and phone number reassignment.

The current email is not necessarily the email used when the account was created. Systems must manage history and verification state rather than inferring from current values.

## 13. Identifier lifecycle: create, change, disable, and delete

Identities have lifecycles; each state requires explicit lookup and access rules.

| State | Requirement |
|---|---|
| Pending | Must not be used for sensitive privileges before proofing completes |
| Active | Identifier bound to a verified principal |
| Suspended | Disallow authentication or access per policy |
| Renamed | Preserve immutable ID and audit alias history |
| Merged | Store source/target mapping and provenance |
| Disabled | Revoke related sessions, tokens, and assignments |
| Deleted/retired | Keep tombstones or necessary references to prevent accidental reuse |

Do not immediately purge records when a user leaves if other systems still reference that ID. Design retention and tombstones so new accounts do not inadvertently inherit permissions or history of old accounts.

## 14. Identifier reuse and stale references

Identifier reuse occurs when a value formerly belonging to principal A is assigned to principal B. Stale references occur when systems retain mappings to changed or deactivated identities.

Risks:

- Old email/username reassigned to a new person.
- External subject changes after migration while old mapping persists.
- Caches retain stale account resolution.
- Foreign keys or ACLs reference a reused ID.
- Old tokens carry claims mapped to a new account.

Controls:

- Never reuse immutable IDs.
- Manage aliases and tombstones.
- Version identity mappings.
- Invalidate caches on identity changes.
- Check old tokens/sessions after merges, renames, or disables.
- Reconcile across IdP, applications, and directories.

## 15. Federation mapping and external identities

Federation links identities across organizations or systems. An external subject must map accurately to an internal principal within the right issuer and tenant.

Review:

- Is the issuer strictly allowlisted?
- Is the subject identifier stable under the IdP's contract?
- Do audience and client match the application?
- Which claims are used to link accounts?
- Can email/UPN change or be recycled?
- Is tenant mapping verified server-side?
- When a user is disabled at the IdP, how are application sessions and assignments revoked?
- Who can modify federation configuration?

Do not use `email` or display name as the federation key if the issuer does not guarantee stability and uniqueness. Typically, an `issuer + subject` pair or an immutable mutually agreed identifier is required.

## 16. OIDC subject and claim validation

With OpenID Connect, clients must validate tokens and claims before creating or looking up local accounts. Subject (`sub`) is defined within the issuer's scope; never compare `sub` across different issuers as the same namespace.

Checks:

- Signature and allowed algorithms.
- Issuer (`iss`) matching trusted configuration.
- Audience (`aud`) matching the client.
- Presence of subject (`sub`) and mapping scoped by issuer.
- Expiry (`exp`) and validity timestamps.
- Nonce matching the request if used.
- Clear source and semantics for tenant/organization claims.
- Email verification claims used strictly per issuer policy.

Never automatically link accounts merely because an ID token contains an email matching an existing account. Ownership verification and collision protection workflows are mandatory.

## 17. SAML NameID and attribute mapping

SAML assertions may carry `NameID` and attributes to identify users. The format and persistence of `NameID` affect mapping stability over time.

Review:

- Issuer, audience, recipient, destination, and signature.
- `NameID` format and stability.
- Whether attribute mappings have clear namespaces and sources.
- Whether `InResponseTo`, timestamps, and replay protection are checked.
- Handling of account renames and duplicate attributes.
- Susceptibility to XML Signature Wrapping or parser ambiguity.
- How old mappings are reconciled when the IdP changes attributes.

Do not pick an unstable attribute as a primary key merely because it is human-readable. Use a maintained SAML library and validate the entire assertion per protocol.

## 18. Tenant and organization identification

In multi-tenant systems, tenant context defines data and privilege boundaries. If tenant is taken from client-supplied headers or query parameters without binding to the authenticated identity, cross-tenant confusion can occur.

Controls:

- Derive tenant from the verified identity/session or check membership server-side.
- Verify the principal holds an active membership in the tenant.
- Bind resource ownership to tenant context.
- Never trust `tenant_id` in payloads as the sole source.
- Check tenant during token exchange and service-to-service delegation.
- Preserve tenant context across queues, caches, and background jobs.
- Never fall back to a default tenant when lookup fails.

A principal may belong to multiple tenants. The system must identify the active session tenant and verify permissions on each request.

## 19. Resource identifiers and object ownership

Resource IDs identify objects, but do not prove the requester owns or is permitted to access those objects. This is where identification is frequently confused with authorization.

Review:

- Are resource IDs globally unique or only unique within a tenant?
- Do lookups include tenant/owner context?
- Can changing an ID in the URL/body select another object?
- Do background jobs preserve actor and tenant provenance?
- Do cache keys include tenant and authorization context?
- Are export/download links bound to the right principal and expiration?

Do not treat hard-to-guess UUIDs as authorization. After identifying the resource, ownership and policy must still be checked for the specific action.

## 20. Service identity and workload identification

Workload identities must distinguish service, deployment, environment, namespace, cluster, and tenant. Pod names or hostnames can change and are not stable identities.

Design:

- Use platform-issued identities with clear issuer and subject.
- Bind identities to service accounts, namespaces, workload attributes, or deployments.
- Separate dev/staging/prod and unrelated workloads.
- Do not share one service account across multiple applications.
- Verify identity at the resource server.
- Revoke mappings when workloads are decommissioned.
- Maintain audits of workload identities and deployed versions.

Do not rely on client-sent `X-Service-Name` headers to identify workloads. Use verified mTLS, signed tokens, or identity assertions.

## 21. Device identity and device enrollment

Device IDs can be used for device trust, session risk, or access policies. App-generated or resettable device identifiers should not be treated as strong proof of a device.

Review:

- By what process are devices enrolled?
- How are device certificates or attestations verified?
- Can device IDs be cloned or reset?
- How are ownership changes or lost devices handled?
- Can old device records still be treated as compliant?
- Can users self-register unlimited devices?
- Are device identities bound accurately to users and organizations?

Device signals should serve as policy attributes rather than replacing user authentication or workload identity.

## 22. Directories, SCIM, and identity synchronization

Directories and SCIM synchronize users, groups, attributes, and lifecycles between IdPs and applications. Faulty mappings or sync delays can create duplicate accounts, retain old rights, or assign wrong identities.

Controls:

- Identify the source of truth for each attribute.
- Use immutable external IDs to correlate records.
- Check uniqueness and collisions during provisioning.
- Handle disable/deprovision events, not only create/update.
- Audit group and role mapping changes.
- Implement retries/reconciliation on sync failures.
- Prevent stale group memberships from retaining elevated privileges.
- Scope SCIM tokens per application and operation.

Do not use email as the sole correlation key if the source system provides an immutable identifier. Verify how migrations, renames, and rehires are handled.

## 23. Duplicate accounts and identity collisions

Duplicate accounts can arise from imports, repeated signups, federation, migrations, or account recovery. Collisions can authenticate credentials against the wrong record or merge data erroneously.

Handling workflow:

1. Detect duplicate records across multiple attributes and namespaces.
2. Verify ownership via authoritative sources or appropriate proofing.
3. Inspect roles, resource ownership, sessions, and credentials of each record.
4. Select the canonical account under an audited policy.
5. Migrate data/permissions in a controlled manner.
6. Revoke old sessions and credentials.
7. Retain aliases/tombstones and provenance.
8. Verify downstream mappings and access reviews.

Never auto-merge purely because emails or names match. Accounts may belong to two different people or two independent tenants.

## 24. Impersonation and confused identity

Impersonation lets one principal act on behalf of another. It can be legitimate for support or delegation, but must clearly reflect both the original actor and the represented subject.

Controls:

- Grant impersonation only to specific roles and purposes.
- Require approval or justification when sensitive.
- Restrict tenant, resource, action, and duration.
- Log both the actor and the effective subject in audits.
- Never allow clients to supply actor/subject headers.
- Clearly display in UI when support is impersonating a user.
- Provide the ability to terminate sessions and revoke delegation.

Auditing only the final subject loses attribution. Maintain the actor chain to distinguish the real user from an acting administrator/service.

## 25. Error handling and account discovery

Error messages can disclose account state or mappings. For example, disabled, pending, federated-only, locked, or nonexistent states may be distinguishable through responses.

Design:

- Standardize public responses for sensitive states.
- Never return stack traces, internal IDs, or directory paths.
- Limit information in password reset and invitation flows.
- Log details in internal audits with appropriate access controls.
- Return correlation IDs for support lookups.
- Check timing and rate limits.
- Never expose tenant membership to unauthenticated requesters.

Do not make messages so vague that legitimate users cannot complete recovery. Provide guidance through verified channels.

## 26. Logging and identity attribution

Logs must accurately identify actor, subject, issuer, tenant, and session. If identifiers are altered or mis-mapped, audits may attribute actions to the wrong person.

Log:

- Immutable principal ID and issuer/namespace.
- Actor and effective subject if delegated.
- Verified tenant/organization context.
- Authentication method and session reference.
- Identifier resolution result or mapping version.
- Resource ID, action, and authorization decision.
- Identity link/merge/rename/disable events.
- Correlation ID, timestamp, and source system.

Never log passwords, tokens, private keys, or unnecessary full PII. Mask identifiers where full values are unneeded; protect log integrity and retention.

## 27. Privacy and identifier minimization

Identifiers can constitute personal data or reveal organizational relationships. Collecting and using them purposefully reduces enumeration, correlation, and unintended tracking risks.

Measures:

- Collect only identifiers required for authentication, routing, and auditing.
- Avoid using email/phone as public identifiers if unnecessary.
- Use opaque internal IDs for URLs or external references when appropriate.
- Restrict who can query identity mappings.
- Separate display data from internal linkage keys.
- Maintain retention and deletion policies.
- Pseudonymize identifiers in analytics and telemetry.

Opaque IDs do not replace authorization. Users must still not access objects merely because they guess or obtain an ID.

## 28. Identity migration and account recovery

Migrations and recovery often alter mappings or authenticators, risking misbound identities.

Review:

- Do migrations preserve immutable IDs and issuer provenance?
- Are collision reports generated before migrating data?
- Does recovery require proof strong enough for account value?
- Who is authorized to change primary email, phone, or external identity?
- Are old sessions/tokens revoked after recovery?
- Are changes notified over verified channels?
- Does rollback restore old mappings without reopening revoked privileges?

Do not use security questions or current email as sole proof for high-privilege accounts. Recovery requires assurance commensurate with initial authentication.

## 29. Threat modeling for identification failure

When analyzing, map identifier sources and every place they are consumed:

1. Identify principals, namespaces, and authoritative identity sources.
2. List identifiers accepted from users, tokens, directories, APIs, or workloads.
3. Trace normalization, lookup, mapping, caching, and persistence.
4. Identify where identifiers influence accounts, tenants, sessions, roles, or resources.
5. Check collisions, reuse, stale mappings, and cross-issuer ambiguity.
6. Determine which identifiers or attributes attackers can modify.
7. Assess consequences if the system selects the wrong principal.
8. Record existing controls, evidence, and gaps.

Common threat scenarios include account enumeration, account-linking takeover, tenant confusion, external subject collision, identifier reuse, recovery misbinding, and workload identity spoofing.

## 30. Control design and prevention

Core control layers:

- Immutable internal IDs and explicit namespaces.
- Uniqueness constraints at the data store.
- Normalization per identifier type.
- Identity proofing for signup, recovery, and privileged identities.
- Issuer/subject/audience validation for federation.
- Server-side tenant membership and resource ownership checks.
- Secure account linking and merge workflows.
- Lifecycle synchronization and stale mapping cleanup.
- Rate limits and privacy-preserving error handling.
- Auditing of mapping changes and privileged identity operations.

Do not fix only the lookup function. Inspect every consumer of identifiers: APIs, background jobs, caches, search indexes, exports, event consumers, and integrations.

## 31. Inventory for identity identifiers and mappings

The inventory should link identifiers to principals and issuing sources without storing authenticators.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Principal | Immutable ID, type, status | Internal identification |
| Namespace | Tenant, issuer, directory, domain | Define uniqueness scope |
| Identifier | Type, canonical form, verified state | Know value and verification status |
| Source | IdP, HR, SCIM, application, device platform | Authoritative source |
| Mapping | External issuer/subject to internal ID | Trace federation |
| Lifecycle | Created, renamed, merged, disabled, retired | Track changes |
| Authentication | Allowed methods, assurance, session policy | Distinguish proofs |
| Tenant | Membership and context source | Protect isolation |
| Ownership | Identity owner, business owner, approver | Accountability |
| Governance | Link/merge approval, recovery evidence | Control |
| Monitoring | Enumeration, collision, mapping drift | Detection |
| Evidence | Last verified, review date, audit reference | Verification |

Example record:

```yaml
identity_mapping_id: workforce-user-4821
principal:
  internal_id: usr-immutable-4821
  type: human
  status: active
namespace:
  tenant: corporate-workforce
  issuer: approved-workforce-idp
identifier:
  type: external_subject
  value_reference: identity-directory-record
  verified: true
mapping:
  issuer: https://idp.example.invalid
  subject_reference: stable-subject-4821
  key_strategy: issuer-and-subject
attributes:
  email:
    verified: true
    mutable: true
  display_name:
    mutable: true
lifecycle:
  last_reconciled: recorded-in-evidence
  reuse_policy: prohibited-for-internal-id
governance:
  owner: identity-platform
  review_date: scheduled-date
```

Values are illustrative only. Never store passwords, tokens, or authenticators in the inventory. References may point to protected records; store only needed identifiers and verification metadata.

## 32. Scoped testing for identification failure

Testing must define the tenants, IdPs, accounts, namespaces, and identifier types in scope. Use test accounts, canary emails/phones, and synthetic federation claims.

The plan should record:

- Applications, tenants, issuers, and directories in scope.
- Identifier types tested.
- Account lifecycle states and expected mappings.
- Tests for lookup, normalization, collision, link/merge, recovery, or deprovisioning.
- No attempts to take over real users' accounts or link production identities without approval.
- No harvesting real user lists for enumeration.
- Request rate limits to avoid locking out accounts.
- Stop conditions, owners, rollback, and contacts.
- Evidence stores mapping metadata, never authenticators.

Safe verification steps:

1. Check uniqueness constraints and namespace definitions.
2. Test case/Unicode/whitespace normalization using test identifiers.
3. Verify duplicate records are rejected or routed to a review workflow.
4. Check login/recovery does not expose account state outside policy.
5. Verify unverified emails/phones cannot link or reset accounts.
6. Test federation tokens with wrong issuer/subject/audience in a sandbox.
7. Verify tenant context cannot be altered via client input.
8. Verify rename/disable/merge updates sessions, caches, and downstream mappings.
9. Verify resource lookups still enforce ownership/authorization after identification.
10. Verify audits preserve immutable principal, actor, and mapping changes.
11. After remediation, repeat tests and update the inventory.

Do not enumerate real accounts in bulk, link others' identities, or alter production recovery factors during routine testing.

## 33. Responding to mis-mapped or compromised identity mappings

When account collisions, faulty mappings, or unauthorized identity links are discovered, determine which principals and resources are affected.

Procedure:

1. Identify internal ID, issuer, external subject, tenant, and timeframe.
2. Preserve directory history, mapping audits, login events, and account-link records.
3. Pause suspected mapping or linking paths per runbook.
4. Revoke affected sessions, refresh tokens, and authenticators.
5. Verify ownership using authoritative sources and independent proofing.
6. Identify resources, roles, groups, and data accessed via the faulty mapping.
7. Fix the mapping, split, or merge accounts through an approved workflow.
8. Revoke erroneously granted rights and check downstream caches/tokens.
9. Check for persistence such as newly added external identities or unfamiliar recovery methods.
10. Notify and assist affected subjects per policy.
11. Update detection, lifecycle, and inventory.

Do not merely change an email or username if the internal mapping was compromised. Revoke derived sessions and credentials, verify ownership, audit permissions, and preserve audit records.

## 34. Risk prioritization and management metrics

Prioritize based on identity source trustworthiness, identifier stability, mapping impact, and ability to switch accounts/tenants.

| Factor | Assessment question |
|---|---|
| Identifier stability | Can the identifier change or be reused? |
| Namespace | Within what scope is uniqueness enforced? |
| Proofing | Is ownership verified? |
| Federation | Are issuer/subject/audience bound? |
| Tenant | Is tenant context derived from a trusted identity? |
| Lifecycle | Are rename, merge, disable, and delete synchronized? |
| Recovery | Can another party attach a new authenticator? |
| Enumeration | Do responses disclose account state? |
| Attribution | Do audits retain actor and immutable principal ID? |
| Downstream | Are caches, tokens, and resource mappings updated? |

Cases typically requiring high priority:

- Reusable email/phone is the sole identity key.
- Federation mapping relies on unstable display name or email.
- Duplicate accounts are handled by picking the first record.
- Client-controlled tenant ID without membership verification.
- Account linking based solely on matching email.
- Recovery allows changing authenticators without strong proof.
- Disabling an account fails to revoke sessions/tokens or group memberships.
- Resource lookup treats an ID as proof of access rights.

Metrics to track:

| Metric | Meaning |
|---|---|
| Percentage of principals with immutable ID and clear namespace | Measures identity integrity |
| Count of unresolved duplicates/collisions | Highlights mapping risk |
| Percentage of external mappings using issuer + stable subject | Measures federation quality |
| Percentage of account links/merges with approval and evidence | Measures governance |
| Time from deprovision to session/assignment revocation | Measures lifecycle |
| Enumeration anomaly and recovery abuse counts | Measures detection |
| Percentage of identifiers with verified state and source | Measures proofing |
| Count of blocked tenant mismatches | Measures isolation |
| Stale mapping/cache counts after rename or disable | Measures consistency |
| Percentage of identity changes with audited actor | Measures accountability |

Each metric needs scope, denominator, data source, and cadence defined. Do not evaluate identity integrity solely by unique account counts; verify mappings, namespaces, lifecycles, and verification sources.

## 35. Practical example: account linking after email change

An enterprise application lets users sign in via local accounts or SSO. Local accounts were created using email as the lookup key. After an employee changed emails, the IdP updated the new email; later, someone else was assigned the old email. The application automatically linked the SSO identity with the local account by email without distinguishing issuers or requiring confirmation.

| Observation | Risk | Remediation approach |
|---|---|---|
| Email is the primary identity key | Recycled email binds the wrong account | Use an immutable internal ID |
| Linking based on matching email | Account takeover via identity collision | Require ownership verification and approval |
| Issuer/subject not stored | Ambiguous external identity mapping | Use issuer + stable subject |
| Old sessions persist after link | Old credentials retain access | Revoke sessions and refresh tokens |
| Audits only record email | Cannot trace the real account | Log immutable principal and actor |

The team switched to internal immutable IDs, stored federation mappings by issuer and stable subject, required the user to authenticate both accounts before linking, and sent notifications over verified channels. They added collision review, session revocation after link/merge, and sandbox tests with recycled emails. Testing confirmed duplicate emails can no longer transfer ownership automatically.

This example shows that identifiers convenient for contact must not serve as proof of identity. Separate mutable attributes from principal IDs and tightly govern linking workflows.

## 36. Common mistakes

- **Treating username/email as an authenticator:** knowing an identifier does not prove ownership.
- **Using email as a permanent primary key:** emails can change or be reassigned.
- **Comparing subjects across different issuers:** ignores federation namespaces.
- **Auto-linking accounts by email:** enables account takeover during collisions or recycling.
- **Picking the first record on duplicates:** can authenticate into the wrong principal.
- **Normalizing all identifiers identically:** can merge two distinct identities.
- **Trusting client-supplied tenant ID:** enables tenant confusion.
- **Disabling accounts only in the directory:** sessions/tokens or downstream mappings persist.
- **Using display name as a key:** display names are unstable and non-unique.
- **Relying on hard-to-guess UUIDs for authorization:** identifiers do not replace authorization.
- **Omitting actor in impersonation audits:** loses attribution.
- **Overly detailed login/recovery responses:** aids account enumeration.
- **Merging accounts without storing provenance:** complicates investigation and rollback.
- **Failing to reconcile SCIM/federation:** stale mappings and group memberships persist.

## 37. Identification failure management checklist

- [ ] Identification, authentication, and authorization are clearly distinguished.
- [ ] Identifiers have namespaces and uniqueness constraints.
- [ ] Immutable internal IDs serve as primary linkage keys.
- [ ] Email, phone, username, and display name are treated as mutable attributes.
- [ ] Normalization/canonicalization is defined per identifier type.
- [ ] Unicode confusables and mixed-script strings are handled per policy.
- [ ] Login, signup, and recovery restrict account enumeration.
- [ ] Identity proofing matches account sensitivity.
- [ ] Account linking/merging verifies ownership and preserves provenance.
- [ ] Identifier reuse, tombstones, and stale references have lifecycle policies.
- [ ] Federation mappings bind to issuer and stable subject.
- [ ] OIDC/SAML validation completes fully before mapping local identities.
- [ ] Tenant context is verified server-side.
- [ ] Resource IDs are never treated as proof of ownership or authorization.
- [ ] Workload/device identities have clear issuing sources and trust boundaries.
- [ ] SCIM/directory sync handles create, update, disable, and reconciliation.
- [ ] Impersonation records both actor and effective subject.
- [ ] Logs capture immutable principal, issuer, tenant, and mapping events.
- [ ] Identifier privacy minimization and retention are defined.
- [ ] Testing uses canary accounts/identifiers without bulk probing of real accounts.
- [ ] Incident response revokes sessions, credentials, and downstream mappings.
- [ ] Inventories track source, owner, verified state, review date, and evidence.

Identification failure happens when a system binds a request, session, or resource to the wrong principal or namespace. When organizations use stable identifiers, verify sources and ownership, manage mappings/federation by issuer, govern lifecycles and tenant context, and maintain attributable audits, they reduce the risk of account collisions, impersonation, and cross-tenant confusion across the entire attack surface.
