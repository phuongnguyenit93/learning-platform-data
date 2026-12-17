# Deleted or Transferred Provider Accounts

Applications often allow users to sign in using accounts managed by an external Identity Provider (IdP), such as a corporate account, social account, or partner platform identity. When a provider account is deleted, disabled, transferred to someone else, or recreated, the application must accurately determine which identity is signing in and which local permissions must stop. This is an identity lifecycle and account linking problem, not merely a failed login attempt.

In OpenID Connect (OIDC), the **issuer (`iss`) and subject (`sub`)** pair is the primary identifier an application uses to recognize a user at a provider. Email, display name, username, and domain can change or be reassigned; they are not secure identity linking keys. If a provider deletes an account and later lets someone else register with the same email, the application must not automatically assign the new identity to the old profile solely because the emails match.

In the module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, this lesson explains how to manage linked accounts when a provider deletes, disables, transfers, changes issuer, or alters subject; how to stop sessions and revoke permissions; and how to conduct controlled ownership transfers. These principles apply broadly to web, mobile, and service applications, independent of Java, Spring, or Spring Security.

## 1. Distinguishing provider accounts and local accounts

A person may hold accounts across multiple systems: an account at the IdP, an organizational application account, a tenant account, and a business profile. These accounts have linked relationships, not a single unified record.

| Concept | Managed by | Example | When provider account is deleted |
|---|---|---|---|
| Provider account | External IdP | Login account at `id.example.org` | The IdP decides login status and source identity |
| External identity mapping | Relying application | Issuer + subject pair linked to internal user | Mapping must be evaluated, disabled, or removed per policy |
| Local application account | Application | User profile, settings, permissions, and data | Not automatically deleted solely because the provider account disappears |
| Organization/tenant membership | Application or org governance system | Member of tenant `acme` with role `billing-admin` | Must be revoked separately per organizational policy |
| Resource ownership | Application/business logic | Owner of workspace, project, or data | Requires transfer or data retention workflow |

Deleting an identity at the provider does not automatically mean business data in the application must be deleted. Conversely, keeping a local profile does not mean continuing to allow sign-in using a revoked external identity. Separate the decisions: blocking authentication, revoking sessions, removing links, retaining/deleting data, and transferring ownership.

## 2. Using `iss` and `sub` as the linking key

In OIDC, `sub` is the subject identifier issued by the issuer. Per OIDC Core, this value is unique within the issuer's scope and must not be reassigned to another End-User. Applications should store the linking key as the pair:

```text
external_identity_key = (issuer, subject)
```

Example:

```json
{
  "iss": "https://id.example.org",
  "sub": "00u8f1a2b3c4d5e6",
  "email": "linh@example.org",
  "email_verified": true
}
```

In this example, the application uses `(https://id.example.org, 00u8f1a2b3c4d5e6)` to look up the external identity mapping. Email can be used for display or contact support workflows, but does not replace the linking key.

### Why is email not a stable identifier?

- Users can change their email or domain.
- Emails can be reused after an old account is deleted.
- Email aliases or forwarding addresses can cause multiple addresses to point to the same mailbox.
- A provider may not verify emails or may have different `email_verified` semantics.
- Two independent issuers can issue the same email for two different identities.
- Display names and usernames often change or collide.

Do not automatically link accounts solely because emails match, even when `email_verified=true`. That claim only indicates verification status according to the issuer and token issuance time; it does not prove two external identities belong to the same person or that an email will not be reassigned in the future.

### Public and pairwise subjects

OIDC may use public subject identifiers or pairwise subject identifiers. With pairwise subjects, the same person can receive different `sub` values across different sectors/clients to reduce cross-application activity correlation. Therefore, applications must not assume `sub` is identical across all clients or tenants.

When client registration, sector identifier, or provider changes, subjects may differ based on configuration. If mappings must be migrated, use a migration workflow with trustworthy evidence; do not infer that two differing `sub` values with the same email are definitely the same person.

## 3. Scenarios where a provider account changes

From the application's perspective, several distinct events may look identical if observing only failed logins. They must be distinguished because their security impacts and handling differ.

| Scenario | Possible symptoms | Meaning to verify |
|---|---|---|
| Account disabled | Provider denies login or emits deprovisioning event | Identity may still exist but is no longer allowed to sign in |
| Account deleted | Provider deletes subject or stops providing identity | Old external identity can no longer be used |
| Account temporarily locked | Login fails, risk/locked status | May be a temporary measure; do not auto-delete mapping |
| Email changed | `email` differs, `sub` remains unchanged | May still be the same external identity; update attributes per policy |
| Email reassigned to someone else | Email matches old profile but `sub` differs | New identity; do not auto-attach to old account |
| Account transferred to someone else | Provider or org swaps who controls credentials | Risk of the new person inheriting old permissions if app relies only on old mapping |
| Tenant/domain transferred | Domain or governing organization changes | Must evaluate membership, issuer, tenant, and admin permissions |
| IdP migration | `iss`, `sub`, endpoints, or keys change | Requires verified identity migration |
| Provider revokes consent | Tokens or API access revoked | May affect provider API access, not necessarily deleting local account |

Do not infer account status merely from a `login_required`, `invalid_grant`, or network error. Use authoritative signals from the provider, SCIM/deprovisioning, admin events, or administrative verification per integration contract.

## 4. When a provider account is deleted

When receiving a reliable event that an external account was deleted, the application must process it according to its defined account lifecycle. The workflow typically includes:

1. Verify the source and integrity of the deletion/deprovisioning event.
2. Accurately identify the external identity using issuer + subject or linked provisioning identifier.
3. Transition the external identity mapping to disabled/revoked status; block new logins through that identity.
4. Revoke local sessions tied to the identity or flag for reauthentication per policy.
5. Handle refresh tokens and provider API grants via revocation mechanisms supported by the provider.
6. Assess issued access tokens: self-contained JWTs may remain valid until `exp` if APIs do not perform online status checks.
7. Revoke dependent memberships/roles/entitlements per organizational policy.
8. Retain or delete local data per retention, legal hold, and business rules.
9. If the account owns resources, place resources into an ownership transfer workflow or ownerless state.
10. Record an audit event with timestamp, source, outcome, and incomplete steps.

```mermaid
flowchart TD
    A[Receive provider account deleted event] --> B{Event source trusted?}
    B -- No --> C[Route for review; do not auto-delete mapping]
    B -- Yes --> D[Resolve issuer + subject]
    D --> E[Disable external identity mapping]
    E --> F[Revoke local sessions and refresh grants per policy]
    F --> G[Reconcile memberships, roles, and entitlements]
    G --> H{Owned resources remain?}
    H -- Yes --> I[Transfer/hold per business workflow]
    H -- No --> J[Apply retention/deletion policy]
    I --> K[Audit and confirm completion]
    J --> K
```

### Do not delete local data immediately

A deleted provider account may stem from employee offboarding, vendor migration, or accidental action. Local data may need to be retained for auditing, transaction completion, owner transfer, or archival obligations. Separate **disable login**, **revoke access**, **transfer ownership**, and **delete data** to avoid unintended irreversible deletion.

## 5. Disabled accounts vs. deleted accounts

Providers may support a disabled/suspended state prior to deletion. If received over a trusted administrative channel, the application can block new logins and revoke sessions based on risk level. However, do not assume every IdP emits the same event types or semantics.

With provisioning via SCIM, the `active` attribute typically represents the active status of a User resource. Deprovisioning may be represented by updating `active=false` or a DELETE operation depending on implementation and policy. Applications must verify actual provider behavior, including retries, ordering, pagination, soft deletes, and recoverability.

Do not treat an account temporarily locked by a risk engine as deleted. Local status should distinguish `ACTIVE`, `SUSPENDED`, `DEPROVISIONED`, `DELETED`, or equivalent states so recovery follows proper workflows without unconditionally reopening old permissions.

## 6. When a provider account is transferred to someone else

Transfers can happen in many ways: an employee hands over a work account, an organization transfers tenant admin rights, an email/domain moves to a new person, a service account changes owner, or a provider account is reused. This is a sensitive scenario because the new person can inherit credentials or identities that the application previously bound to old permissions.

### Do not transfer personal identity by changing email

If a provider account is genuinely transferred from person A to person B, the application should not treat them as the same individual. Identities of A and B must remain separate. Person B should authenticate with their own identity and receive new permissions per policy. If the provider keeps `sub` unchanged while changing who controls credentials, this is a high-impact ownership change; the application needs reliable administrative signals to revoke the old mapping and require re-provisioning.

No standard OIDC claim guarantees a provider account never changes real-world control. The rule against reassigning `sub` to another End-User is a constraint on issuer identifiers; it does not replace account governance, compromise handling, or HR processes.

### Transferring organization/resource ownership

Transferring ownership of a workspace, project, tenant, or business resource is an application operation. It should not be done by editing `sub` in a database record or swapping the owner email. The process requires:

- Authenticating the requester and checking administrative permissions.
- Identifying the resources, scope, and permissions to transfer.
- Verifying the recipient using an independent active account.
- Requiring extra approval/step-up authentication for sensitive resources.
- Determining which permissions transfer, which must be re-granted, and which must be revoked.
- Auditing transferor, recipient, resource, timestamp, and approvals.
- Having rollback or dispute resolution procedures per policy.

Never pass raw refresh tokens, session cookies, private keys, or credentials from the departing person to the recipient. The recipient must have their own sessions and credentials.

## 7. Reassigned emails or transferred domains

A common risk is organizations reusing email addresses of former employees. For example, `alex@company.example` previously belonged to employee A, and is later assigned to employee B. If the application automatically links accounts by email, B could access A's profile, data, or permissions.

Mitigations:

- Use `(iss, sub)` as the external identity key.
- Never auto-link or merge local accounts solely on matching email.
- Check `email_verified` when using email for contact, without treating it as continuous proof of account ownership.
- When email changes while `sub` stays unchanged, update attributes per policy and audit.
- When `sub` changes, require a link/migration workflow with additional evidence.
- Domain verification must be bound to the current organization/tenant, not just the domain string.
- When a domain changes ownership, review tenant ownership, domain claims, and admin permissions.
- Separate account recovery from email-only verification for privileged accounts.

If someone loses control of an old email, the application still needs an email update workflow based on authenticating the current account or controlled support procedures. Never use the new email as grounds to auto-merge two external identities.

## 8. Provider migration: issuer or subject changes

When an organization migrates from an old IdP to a new IdP, `iss` will certainly change; `sub` may also change due to differing identifier namespaces. If an application stores only email, migration may accidentally merge two identities or cause users to lose permissions.

A migration workflow should include:

1. Inventory existing mappings by issuer + subject.
2. Identify old and new identity sources, tenants, client registrations, and subject types.
3. Obtain official mappings from admin exports, authenticated provisioning feeds, or approved identity verification processes.
4. Never use email alone to bridge old subjects to new subjects.
5. Verify the user or admin authorized to request migration.
6. Create new mappings in `PENDING` state before switching over.
7. Test sign-in, authorization, auditing, logout, token revocation, and account recovery.
8. Cut over mappings in batches; monitor duplicates, orphans, and account collisions.
9. Revoke old mappings/credentials once migration completes.
10. Retain audit trails and time-bounded rollback plans.

If a provider supports subject migration assertions or verified linking mechanisms, use them strictly per specification and verify issuer/audience/signature/expiry. Never compile an email-to-email CSV table and treat it as sufficient proof for all accounts, especially admin and financial accounts.

## 9. Re-linking accounts securely

Users may want to link a new provider after an old account is deleted or when switching organizations. This is a sensitive security action because it alters how a local account is accessed.

A secure workflow typically includes:

1. The user authenticates into their existing local account using a still-trusted method.
2. For sensitive actions, require step-up authentication or extra confirmation.
3. The user starts a new OIDC flow to the new provider using Authorization Code + PKCE (if public client).
4. The application verifies issuer, signature, audience, `nonce`, and OIDC claims.
5. The application identifies the new external identity via `(iss, sub)`.
6. Verify the new identity is not linked to another local account.
7. Require explicit confirmation of the link and display the provider/identity clearly without exposing sensitive data.
8. Create the new mapping in active status per policy.
9. Revoke or mark the old mapping retired; do not delete audit history.
10. Send a security notification and record an audit event.

If the user has no remaining method to access the old local account, use a strongly verified account recovery process with social-engineering protections. Support staff must not rely solely on a new email, display name, or guessable information to swap external identities.

### Do not auto-link during sign-in

If a previously unseen external identity signs in with an email matching a local account, do not automatically attach it to that profile. Require the user to sign into the existing local account and complete an explicit linking workflow, or apply an approved admin-managed mapping workflow.

## 10. State model for external identity mappings

Applications should manage mapping states rather than having a single record unaware of lifecycle status.

| State | Meaning | Allow sign-in with this identity? |
|---|---|---|
| `PENDING` | Awaiting verification/linking | No |
| `ACTIVE` | Verified mapping permitted for use | Yes, if local account and policy are also active |
| `SUSPENDED` | Paused due to risk, admin, or provider signal | No |
| `DEPROVISIONED` | Provider/organization revoked usage rights | No |
| `REVOKED` | Mapping proactively revoked | No |
| `REPLACED` | Replaced with a new identity via controlled migration/link | No |
| `DELETED` | Mapping deleted per retention policy | No |

These state names are a suggested model, not a mandatory OIDC/SCIM standard. Systems may use different enums, but must distinguish temporary suspension, revocation, replacement, and permanent deletion.

Example state transitions:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACTIVE: verification and link succeeded
    PENDING --> REVOKED: verification failed/canceled
    ACTIVE --> SUSPENDED: risk/admin hold
    ACTIVE --> DEPROVISIONED: provider disable/delete
    ACTIVE --> REVOKED: user/admin unlink
    SUSPENDED --> ACTIVE: approved restoration
    SUSPENDED --> REVOKED: confirmed compromise
    DEPROVISIONED --> REPLACED: verified new identity linked
    DEPROVISIONED --> DELETED: retention expired
    REVOKED --> DELETED: retention expired
    REPLACED --> DELETED: retention expired
```

Do not automatically transition `DEPROVISIONED` back to `ACTIVE` merely because the provider allows sign-in again. Verify it is the same identity, same individual, and the organization still permits access. If the account was transferred to someone else or the mapping was revoked due to compromise, require a new identity and separate linking workflow.

## 11. Revoking sessions, refresh tokens, and access tokens

When a provider account is deleted or transferred, the application must examine all related credentials:

| Credential | Typical action to consider | Limitation |
|---|---|---|
| Local session cookie | Revoke server-side session, clear browser cookie | Copied cookies must be invalidated server-side |
| Refresh token | Call revocation endpoint or mark grant/token family revoked | Depends on provider support and revocation semantics |
| Opaque access token | Introspection or AS status can show token is no longer active | Introspection caching may introduce delay |
| JWT access token | Denylist/status check if available; shorten lifetime; revoke keys only in appropriate incidents | Self-contained JWTs may remain valid until `exp` if APIs check only signatures/claims |
| OP session | Use logout protocol/events if provider supports | Logout does not mean local data deletion or deprovisioning |
| API key/service credential | Rotate/revoke if credential belonged to transferred account or workload | Must separate personal credentials from service credentials |

Do not assume deleting a provider account automatically revokes all issued tokens. Nor assume RP-initiated logout or back-channel logout is an account deletion signal. Logout primarily handles sessions; deprovisioning handles permission to use an identity/account.

### Tokens issued prior to deletion

A signed JWT access token may be accepted by resource servers until expiration if APIs verify only signatures and time claims. If fast blocking is required, the architecture can use short access token lifetimes, introspection, `jti` denylists, account/session version checks, or event-driven authorization state. Each option carries latency, availability, and consistency trade-offs.

Never revoke an issuer's entire signing key just because one user was deleted; that would break every other user's tokens. Only rotate/revoke signing keys during key compromise incidents or scheduled issuer key rotation.

## 12. SCIM and deprovisioning events

In enterprise environments, System for Cross-domain Identity Management (SCIM) can synchronize user and group lifecycles between identity governance systems and applications. SCIM 2.0 defines User/Group resources and HTTP provisioning operations.

A common workflow:

- HR or directory marks an employee inactive.
- Identity governance/IdP sends a SCIM update to the application.
- The application verifies request origin, client permissions, and payload validity.
- The application transitions the local account/membership to suspended or deprovisioned.
- Sessions and permissions are revoked per policy.
- User-owned resources are transferred or placed on hold.

### `active=false` and DELETE

SCIM User includes the `active` attribute to represent operational status. Depending on policy and implementation, deprovisioning may use PATCH/PUT setting `active=false` or a DELETE operation. Never assume every provider uses the same method, ordering, or recoverability.

Applications should verify:

- Does the SCIM endpoint require strong authentication and TLS?
- Is the client authorized only for permitted tenants/resources?
- Are duplicate events and retries handled idempotently?
- Are out-of-order or delayed events handled?
- Is periodic reconciliation supported to catch missed events?
- Is the external SCIM ID stored separately from OIDC `sub`?
- Are actor, operation, resource, timestamp, and outcome audited?

SCIM ID and OIDC `sub` are two identifiers across two different protocols. A mapping between them can be stored if clearly defined by the provider contract, but never treat them as the same value or namespace.

## 13. Transferring resources when an owner departs

A deleted provider account can leave the application with no valid owner for workspaces, projects, tenants, or documents. Deleting the local user immediately may destroy governance and auditability. Instead, the application needs an ownership transfer workflow.

Recommended steps:

1. Inventory resources owned or administered by the user.
2. Classify resources: personal, organizational, legal, financial, or shared.
3. Define default policy when an owner is no longer active: hold, backup owner, or transfer to admin.
4. Verify the recipient is eligible and active in the right tenant.
5. Transfer ownership via a dedicated business operation without altering subjects in historical records.
6. Review memberships, API credentials, webhooks, automations, and service accounts created by the user.
7. Revoke personal credentials and rotate shared secrets if exposure risk exists.
8. Keep an audit trail showing old owner, new owner, approver, and reason.
9. Notify relevant stakeholders per policy.
10. Verify no orphaned resources or credentials remain.

Never automatically transfer all resources to someone with the same email domain or the first administrator in a list. New owners must be selected by governance rules with proper approval.

## 14. Service accounts and owner transfers

Service accounts/workload identities differ from user accounts. A workload may be created by employee A, yet must keep running when A leaves the organization. Never tie service credential lifecycles directly to the creator's personal account.

Practices:

- Assign ownership to a responsible team or operations group, not just a single individual.
- Manage credentials in KMS/HSM/secret managers, never in personal accounts.
- Use dedicated client registrations for workloads with minimal scopes/audiences.
- Maintain at least two people/groups with operational authority under internal control rules.
- When an individual owner leaves, revoke their administrative access without deleting the workload before mapping dependencies.
- Rotate secrets/keys if the departing person could access credentials or devices holding keys.
- Audit all changes to owners, credentials, redirect URIs, grants, and scopes.
- Periodically verify service accounts remain necessary, owned, and tied to a clear purpose.

Never hand over a private key or client secret from a departing individual to a new individual. Generate or rotate credentials in the key management system, then update the workload via deployment workflows.

## 15. Account recovery and ownership disputes

When users report losing access to a provider account, the application must distinguish:

- User genuinely lost account due to provider deletion/lock.
- User lost control of email or device.
- Account takeover occurred.
- Provider migration altered issuer/subject.
- Someone else controls the linked account.
- User wants to link a new provider.

Recovery workflows must rely on evidence independent of lost credentials. Depending on sensitivity, require verification via pre-registered factors, admin approval, identity proofing, or controlled support workflows. Never allow support staff to change `sub`/external identity based solely on email, name, or unverifiable screenshots.

For administrative, financial, or sensitive data accounts, require step-up authentication, dual control, or multi-role approval. Every link/unlink/recovery action must be audited and notified to previously verified contact channels when possible.

## 16. Privacy and data minimization

When a provider account is deleted, the application should review personal data received via OIDC/UserInfo or provisioning. Retain only data needed for legitimate, operational, and audit purposes.

- Do not store full ID tokens or UserInfo responses if only a few claims are needed.
- Store the external identity key and minimal attributes required for linking.
- Separate profile data, authentication data, audit logs, and business data.
- Maintain retention policies for revoked/replaced mappings.
- Establish deletion or anonymization workflows once retention ends and no legal hold applies.
- Do not use email/phone to track users across providers outside disclosed purposes.
- Restrict claims in access tokens; avoid spreading PII to APIs that do not need it.
- Audit deletion/transfer events without storing tokens or credentials.

Data erasure rights and obligations to retain audit/transaction records may vary under laws and contracts. Applications need organization-approved policies; never wipe all history merely because an IdP deleted an account.

## 17. Event handling and consistent synchronization

Deprovisioning events may be duplicated, delayed, or arrive out of order. A secure system needs idempotent processing and reconciliation.

### Idempotency

If the same disable/delete event arrives multiple times, repeated processing must not produce inconsistent states or transfer ownership multiple times. Use event IDs, resource versions, or idempotency keys per source contract.

### Ordering and stale events

An older `active=true` event may arrive after a newer `active=false` event. Processing purely by arrival order could accidentally reopen a deprovisioned account. Use versions, trusted timestamps, or source sequence numbers; reject events older than already processed state. Never use untrusted client timestamps to determine order.

### Reconciliation

Periodically compare authoritative user/group/membership lists against local state. Reconciliation catches missed events, orphaned mappings, or lingering permissions after a provider account is deleted. The process must include rate limiting, pagination, checkpointing, and auditing.

### Fail-safe

If an event cannot be verified, do not irreversibly delete mappings or data from untrusted payloads. For high-risk accounts, temporarily suspend or require administrative verification. Balance availability and security through clear policy without automatically restoring permissions when state origin is unclear.

## 18. Example mapping data and audit

A conceptual data model can store external identities separately from local accounts:

```json
{
  "local_account_id": "acct-10027",
  "external_identity": {
    "issuer": "https://id.example.org",
    "subject": "00u8f1a2b3c4d5e6",
    "provider": "enterprise-idp",
    "status": "DEPROVISIONED",
    "linked_at": "2025-08-12T09:30:00Z",
    "revoked_at": "2026-12-04T10:00:00Z"
  },
  "local_account_status": "REVIEW_REQUIRED"
}
```

This is an illustrative example. Multiple external identities can link to one local account per policy, but enforce a unique constraint on `(issuer, subject)` and ensure one external identity cannot simultaneously link to multiple local accounts unauthorizedly.

An audit event may record:

```json
{
  "event_type": "external_identity.deprovisioned",
  "issuer": "https://id.example.org",
  "subject_fingerprint": "sha256:REDACTED_FINGERPRINT",
  "local_account_id": "acct-10027",
  "source": "scim-provisioning-client",
  "reason": "provider_user_inactive",
  "occurred_at": "2026-12-04T10:00:00Z",
  "processed_at": "2026-12-04T10:00:02Z",
  "result": "sessions_revoked_memberships_reviewed"
}
```

Never log raw access tokens, refresh tokens, ID tokens, session cookies, or raw SCIM bearer credentials in audits. If linking events to a subject is needed, use an identifier protected under logging and privacy policies.

## 19. Common mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using email as linking key | Recipient of reassigned email can enter old account | Use `(iss, sub)`; email is only an attribute |
| Auto-linking on email match | Account takeover / cross-provider account merge | Require local account auth and explicit linking flow |
| Treating provider logout as account deletion | Local accounts/memberships may be wrongly deleted | Distinguish logout, consent revocation, disable, and delete |
| Assuming IdP deletion automatically revokes JWTs | Old tokens may remain valid until `exp` | Short token lifetimes, introspection/status, or appropriate denylist |
| Deleting only the local user record | Loss of audits and orphaned resources | Separate disable login, revoke access, ownership transfer, and retention |
| Ignoring refresh tokens | Clients can still obtain new access tokens | Revoke grants/token families and detect reuse per provider support |
| Changing `sub` when email changes | Mis-linking two identities | Keep mappings stable; verified migration |
| Assuming `sub` matches across all clients | Pairwise subjects may differ | Account for issuer, client/sector, and provider configuration |
| Trusting unauthenticated SCIM events | Attackers can disable or hijack accounts | Client authentication, TLS, authorization, and auditing |
| Non-idempotent event handling | Retries corrupt state or repeat owner transfers | Event ID/version and idempotent operations |
| Stale events reopening accounts | Revoked permissions get restored | Version/sequence checks and reconciliation |
| Handing private keys/service secrets to new owner | Old credentials can be abused | Rotate credentials via KMS/secret manager |
| Deleting resources when owner leaves | Data and audit loss | Ownership transfer/hold per policy |
| Support changing identities by email alone | Social engineering and account takeover | Strongly verified recovery, dual control when needed |

## 20. Implementation checklist

- Are external identities keyed by `(iss, sub)` rather than unstable email/username?
- Does the application understand public/pairwise subjects and avoid assuming `sub` matches across clients?
- Do disabled, deleted, locked, and transferred provider accounts have distinct handling states?
- Do deprovisioning events have authenticated sources, tenant binding, and auditing?
- Are SCIM `active=false`/DELETE handled according to verified provider semantics?
- Are duplicate, out-of-order, delayed, and missed events handled via idempotency and reconciliation?
- When an external identity is revoked, is the mapping disabled and new login blocked?
- Are local sessions, refresh grants, memberships, and entitlements handled separately per policy?
- Is it well understood that JWT access tokens may remain valid until `exp`?
- Is there a re-linking workflow for new providers based on local account auth and trustworthy evidence?
- Is auto-merging accounts solely on matching email or `email_verified=true` prevented?
- Does provider migration have approved, audited old/new subject mappings?
- Does resource ownership transfer verify the recipient, transfer scope, and approval?
- Do service accounts have team owners, independent credentials, and rotation workflows?
- Does recovery for sensitive accounts enforce step-up/dual control?
- Do retention and deletion policies distinguish business data, identity mappings, and audits?
- Are logs free of tokens, cookies, secrets, or raw SCIM credentials?
- Are email reassignment, issuer changes, subject changes, stale events, and tokens still valid after deprovisioning tested?

## 21. Reference standards

- **OpenID Connect Core 1.0:** semantics of `iss`, `sub`, public/pairwise subject identifiers, ID tokens, and UserInfo.
- **System for Cross-domain Identity Management (SCIM) 2.0 – RFC 7643:** User/Group resources, `active` attribute, and provisioning schemas.
- **SCIM Protocol – RFC 7644:** operations to create, update, search, and delete SCIM resources.
- **OAuth 2.0 Token Revocation – RFC 7009:** revoking refresh tokens and access tokens at the authorization server.
- **OAuth 2.0 Token Introspection – RFC 7662:** checking token state at resource servers.
- **OpenID Connect Back-Channel Logout 1.0:** back-channel logout notifications from OP to relying parties.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** protecting tokens, clients, and authorization lifecycles.

Deleted or transferred provider accounts must be treated as identity lifecycle events. Use issuer and subject to identify external identities; never use email as a linking key; revoke mappings, sessions, and grants per policy; and retain or transfer local data through separate workflows. During provider migration or account re-linking, require reliable evidence, conflict checks, and audits so a new user never inherits a former user's permissions.
