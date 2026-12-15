# Consent Record

## Learning Objectives

After this lesson, you can:

- Distinguish a consent record, an OAuth authorization grant, an access token, and records proving a legal basis for data processing.
- Identify the information that must be stored to prove who consented, what they consented to, for which client, at what time, and within what scope.
- Design a consent lifecycle covering grant, update, expiration, withdrawal, and change auditing.
- Link consent to scope, resource, purpose, tenant, and token issuance without turning access tokens into repositories of legal evidence.
- Test token issuance, scope changes, consent withdrawal, state synchronization, and audit evidence retrieval.

## 1. What Is a Consent Record?

A **consent record** is a structured record storing evidence of a subject's decision to grant, deny, or withdraw consent. In systems using OAuth 2.0/OIDC, this record helps the authorization server prove that a client was granted permissions within a specific scope, and helps the system determine whether consent remains valid or has changed.

For example, a user connects an expense-tracking app to their bank account. The app requests read access to balances and transaction history. The consent record must help answer:

- Who made the decision?
- Were they acting as an individual or on behalf of an organization?
- Which client received the permissions?
- Which data or resources are accessed?
- How were the purpose and scope of permissions explained?
- When did the user consent, and via which UI/notice version?
- Is the consent currently active, expired, or withdrawn?

A consent record is evidence and governance state. It is not an access token, not a refresh token, and does not enforce access control on its own. Resource servers must still verify the token, audience, scope, and policy on every request.

## 2. Distinguishing Consent, Authorization, and Authentication

These three concepts frequently appear in the same flow but carry distinct meanings:

| Concept | Question Answered | Example |
| --- | --- | --- |
| Authentication | Who is signing in? | The Identity Provider authenticates user-42 |
| Consent | What did the subject agree to, with whom, and under what notice? | User-42 agrees to let finance-app read balances |
| Authorization | Is the current request permitted to perform this action? | A valid token has scope `balance.read` and the right audience |

Successful user authentication does not mean they consented to share data with every client. Conversely, having a consent record does not mean every subsequent request is permitted: a token may be expired, revoked, have the wrong audience, lack sufficient scope, or permissions may have changed.

OAuth 2.0 defines authorization grants and scopes. Scopes represent the permission boundaries granted in the protocol, but **a scope string inside an access token is not complete evidence of consent**. To prove what notice was presented and what the user decided, the system must store consent evidence separately per its policy.

### Consent Is Not Always the Basis for Data Processing

Under personal data protection regulations, consent may be one legal basis for processing data, but it is not the only basis. Depending on the situation, an organization may rely on contract performance, legal obligation, legitimate interest, or another applicable basis. Do not force users to click consent if the actual processing relies on a different basis, or assume that granting an OAuth scope automatically satisfies all legal consent requirements.

For machine-to-machine / client credentials flows, permissions are typically configured by administrators or system owners under contracts and policies. Do not assume an end user always performs interactive consent. Record the decision type, the approving person/role, and the applicable basis.

## 3. What Should a Consent Record Contain?

A useful record needs enough information to prove the decision and reconstruct the permission scope at issuance time. The exact schema depends on the system; OAuth 2.0 and OIDC do not define a universal consent record structure.

| Data Category | Suggested Fields | Purpose |
| --- | --- | --- |
| Identifiers | `consent_id`, `grant_id` | Look up records and link authorization grants |
| Subject | `subject`, `subject_type` | Identify the user or represented principal |
| Decision maker | `actor`, `actor_role` | Record the user or administrator who made the decision |
| Tenant | `tenant_id` | Isolate consent by organization/customer |
| Client | `client_id`, `client_name/version` | Identify the application receiving permissions |
| Resource | `resource/audience` | Identify the API or data group accessed |
| Permissions | `scopes`, `authorization_details` | Record granted permissions at the necessary granularity |
| Purpose | `purpose`, `data_categories` | Record the explained purpose and data categories |
| Notice | `notice_id`, `notice_version`, `locale` | Identify the content presented to the user |
| Evidence | `decision`, `captured_at`, `capture_method` | Record the decision, timestamp, and capture method |
| Status | `status`, `expires_at`, `withdrawn_at` | Manage consent lifecycle |
| Provenance | `source`, `policy_version` | Identify the originating system/flow and applied policy |

Illustrative example record:

~~~json
{
  "consent_id": "consent-7f21",
  "grant_id": "grant-91a2",
  "subject": {
    "type": "user",
    "id": "user-42"
  },
  "actor": {
    "type": "user",
    "id": "user-42",
    "role": "account-holder"
  },
  "tenant_id": "tenant-a",
  "client": {
    "client_id": "finance-app",
    "display_name": "Finance App"
  },
  "resources": ["accounts-api"],
  "scopes": ["balance.read", "transactions.read"],
  "purpose": "personal-finance-dashboard",
  "data_categories": ["account-balance", "transaction-history"],
  "notice": {
    "notice_id": "bank-data-sharing",
    "version": "3.2",
    "locale": "vi-VN",
    "content_hash": "sha256:example-digest"
  },
  "decision": "GRANTED",
  "capture_method": "authenticated-web-consent",
  "captured_at": "2026-11-23T10:30:00Z",
  "status": "ACTIVE",
  "expires_at": "2027-11-23T10:30:00Z",
  "withdrawn_at": null,
  "policy_version": "consent-policy-5"
}
~~~

Values in the example are dummy data. The schema above is an illustrative application design, not a mandatory OAuth/OIDC schema. Do not store raw access tokens, refresh tokens, passwords, or unnecessary personal data in consent records. If the exact notice text must be preserved, reference a versioned content artifact and protect its integrity; a standalone content hash alone does not prove the user actually saw that text.

## 4. Capturing Verifiable Consent Evidence

### 4.1 Store What Was Presented

A consent record must link to the notice version presented to the user. That version should include:

- The client's name and data recipients.
- Clearly stated processing purposes.
- Requested data categories or resources.
- Specific scopes/permissions and their practical effect.
- Expiration duration or conditions, if any.
- How to withdraw consent and the effects of withdrawal.
- Language/locale and UI/notice version.

If wording changes significantly, do not overwrite the text under the same version and lose the ability to reconstruct prior wording. Keep notice versions immutable or store access-controlled snapshots.

### 4.2 Record Explicit Actions

Record the action performed by the user: grant, deny, withdraw, or update. Do not infer consent merely from continued service usage, lack of response, or closing a dialog. For checkboxes or consent buttons, the UI must clearly display the action and scope; do not pre-select options arbitrarily when policy requires affirmative action.

### 4.3 Record Timestamps and Provenance

Record timestamps in UTC with synchronized system clocks and store the event source. A request/session reference or audit correlation ID may be stored for investigation, but do not store full requests containing tokens or secrets.

### 4.4 Protect Integrity

Consent evidence may need protection against unauthorized modification. Common measures include:

- Restricting write/update permissions by service identity.
- Using an append-only event log or controlled audit store.
- Storing versions and correlation IDs to link grant/update/withdraw events.
- Tracking who accessed or changed governance metadata.
- Using signatures, MACs, or tamper-evident mechanisms when required by the threat model.

Not every field must be strictly immutable. Current state can be updated in a projection table while maintaining an append-only event history to trace decisions.

## 5. Consent Lifecycle

Consent is not a permanent state. The system should model explicit transitions:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACTIVE: Authorized party consents
    PENDING --> DENIED: Denied
    ACTIVE --> UPDATED: Scope/notice changed
    UPDATED --> ACTIVE: New version accepted
    ACTIVE --> WITHDRAWN: Consent withdrawn
    ACTIVE --> EXPIRED: Expired
    DENIED --> PENDING: New request
    WITHDRAWN --> PENDING: Re-consent requested
    EXPIRED --> PENDING: Re-consent requested
~~~

States may be designed differently depending on the domain. For example, updating consent can create a new record linked via `supersedes_consent_id` rather than mutating the old record. An event/version approach keeps history clear.

### Grant

When the subject consents, the server saves evidence, creates or updates the authorization grant, and only then issues tokens within the permitted scope. The transaction between the consent store and token issuance requires consistency: if saving consent succeeds but token issuance fails, the record must still reflect a valid state; if consent has not been durably saved, do not grant access based on an unrecorded decision.

### Update

If a client requests additional scopes, resources, or new purposes, the system must re-evaluate consent. Do not silently expand an existing grant simply because the user previously approved another scope. A new consent can be requested for the added permissions while preserving the still-valid portion of the grant.

### Withdraw

When a user withdraws consent, record a withdraw event with timestamp, actor, and scope. Update the authorization grant, revoke related refresh tokens/sessions, and block new token issuance based on the withdrawn consent. For still-valid access tokens, provide revocation/introspection/denylist mechanisms or TTL policies to bound continued access.

Withdrawing consent does not automatically dictate that all previously processed data must be deleted immediately in every case. Obligations to retain, delete, or restrict data depend on the processing basis, legal obligations, and applicable regulations. The system must separate **withdraw consent**, **revoke authorization grant**, and **data deletion request** as related but distinct actions.

### Expire

When consent expires, do not issue new tokens based on that record. Handle tokens issued prior to expiration under a clear policy; do not assume tokens automatically expire with consent if token `exp` is longer. Set token TTLs aligned with grant lifetimes and use status checks when rapid revocation enforcement is required.

## 6. Linking Consent to OAuth 2.0/OIDC

### 6.1 Consent Before Token Issuance

An authorization server can use this flow:

1. Authenticate the resource owner.
2. Identify the registered client and redirect URI.
3. Evaluate requested scopes/resources.
4. Look up existing consent/grants, verifying subject, client, tenant, purpose, and status.
5. If needed, present the consent screen and save the new decision.
6. Create an appropriate authorization code or grant.
7. Issue access tokens with permitted audiences/scopes.

The authorization server must not treat the `scope` parameter sent by the client as proof of user consent. The client only requests a scope; the server decides whether to grant it based on policy and the corresponding consent/authorization.

### 6.2 Scope and Resource

Scopes should have clear semantics, such as `balance.read` or `payments.initiate`. Avoid overly broad scopes like `all` without concrete permission boundaries. When resource-granular permissions are needed, OAuth 2.0 Rich Authorization Requests (RFC 9396) defines the `authorization_details` parameter to express structured authorization requests. This helps link consent to specific resources/actions, though it still does not provide a universal consent record schema.

Illustrative structured authorization request (abbreviated):

~~~json
{
  "type": "account_information",
  "actions": ["read"],
  "locations": ["accounts-api"],
  "identifier": "account-123"
}
~~~

The consent store can reference the approved authorization details. When tokens are issued, the resource server must still verify the token and enforce corresponding permissions.

### 6.3 Tokens Are Not Consent Receipts

Access tokens may contain scope, audience, subject, client, and certain application claims. Do not stuff full consent contents, notice text, IP addresses, interaction history, or PII into JWTs. Tokens pass through multiple services and can appear in logs if systems are misconfigured.

If consent lookup is needed, a token can carry an opaque grant ID or consent reference per policy. Resource servers should not blindly trust an unchecked consent ID; the authorization server or policy service must confirm the grant remains active when high freshness is required.

## 7. Consent Withdrawal and Revocation Synchronization

A withdrawal event must propagate to permission-enforcing components:

~~~text
User withdraw
      |
      v
Consent service ----> Consent event/audit log
      |
      +----> Authorization grant disabled
      |
      +----> Refresh token/session revoked
      |
      +----> Access token status / denylist updated
      |
      +----> Resource server / gateway cache invalidated
~~~

Event design should include:

- A unique Event ID so consumers process idempotently.
- Consent ID, grant ID, and state version.
- Actor, timestamp, and affected scope.
- Event type: `granted`, `updated`, `withdrawn`, `expired`.
- Correlation ID to trace distribution.

Consumers must handle duplicate and out-of-order events. For example, a version 5 `withdrawn` event must not be overwritten by an older version 4 `active` event. Use versions/sequences and monotonic rules so revocation state cannot be reverted by stale messages.

Measure the time from withdrawal recording until every resource server rejects related tokens. If JWTs are verified completely statelessly, the system must explicitly accept the validity window until `exp` or add a stateful check.

## 8. Privacy, Storage, and Retention

Consent records are data linkable to individuals. Store only fields needed to prove and enforce decisions. Avoid copying entire profiles, transaction data, or token contents into audit records.

Design principles:

- **Data minimization:** store subject references instead of duplicating excess identifying data.
- **Purpose limitation:** use records for consent governance, auditing, and enforcing disclosed permissions.
- **Access control:** only authorized services/roles may read or modify records.
- **Retention:** define retention periods by purpose, obligations, and applicable policies.
- **Deletion/anonymization:** process expired data upon valid requests while preserving mandatory audit elements if a proper basis applies.
- **Encryption:** protect sensitive data at rest and in transit; manage keys separately.
- **Audit:** log access to and changes on consent evidence.

Under GDPR, when processing is based on consent, the organization must be able to demonstrate that consent was given; users have the right to withdraw consent, and withdrawing must be as easy as giving it. GDPR also sets accountability principles and requirements regarding data storage/erasure. Specific application depends on controller/processor roles, data types, and the legal basis of each activity.

Do not use one default retention period for all consent records. Determine retention according to applicable regulations, evidentiary purposes, complaint limitation periods, and approved internal policies. When subject data deletion is required, evaluate the consent store, audit store, backups, and downstream replicas.

## 9. Examples of Consent Record Testing

### 9.1 Consent Grant Test

Scenario:

1. User A is authenticated and holds membership in Tenant A.
2. Client `finance-app` requests `balance.read` for `accounts-api`.
3. The authorization server presents notice version 3.2.
4. The user chooses to grant consent.
5. The consent record is saved with subject, tenant, client, resource, scope, purpose, notice version, and timestamp.
6. The authorization server issues a grant/token within the exact approved scope.

Assertions:

- The record has status `ACTIVE` and decision `GRANTED`.
- Client/resource/scope match the approved values.
- No unrequested scopes or resources are automatically added.
- The token has the correct audience and scope not exceeding the grant.
- The audit event contains the consent ID and correlation ID, without raw tokens.

### 9.2 Scope Escalation Test

The user has approved `balance.read`. The client sends a new request for `transactions.read` or `payments.initiate`. The system must not silently expand the old grant. A new decision must be presented and saved per policy; if the user denies, the token must not include the additional scopes.

### 9.3 Withdrawal Test

After consent is `ACTIVE`:

- The user withdraws consent.
- The consent record generates a `WITHDRAWN` status/event.
- The grant is disabled; related refresh tokens/sessions are revoked.
- Subsequent token issuance based on that grant is rejected.
- Resource servers reject old access tokens per the published revocation mechanism.
- Reprocessing the same event by an event consumer does not corrupt state.

### 9.4 Multi-Tenant and Actor Test

User A cannot withdraw consent belonging to Tenant B simply by changing a consent ID. Tenant administrators may only modify consent within their assigned role scope. If an admin grants consent on behalf of an organization, the record must log the actor and representative role; do not misrecord the admin as the individual data subject who consented.

### 9.5 Versioning and Audit Test

- Notice version 3.2 remains retrievable after version 3.3 is published.
- New records reference the correct locale and notice version.
- Editing notice content does not alter evidence of prior consents.
- Unauthorized actors cannot modify decisions/timestamps.
- Stale events do not overwrite newer states.
- Retention jobs do not delete records still within their defined retention period.

## 10. Illustrative Java Model

The code below illustrates checking consent before issuing a grant. This is illustrative domain logic, not a complete OAuth server library.

~~~java
import java.time.Instant;
import java.util.Set;

record ConsentRecord(
        String consentId,
        String subjectId,
        String tenantId,
        String clientId,
        Set<String> scopes,
        Set<String> resources,
        String purpose,
        String noticeVersion,
        String status,
        Instant expiresAt) {}

record TokenRequest(
        String subjectId,
        String tenantId,
        String clientId,
        Set<String> requestedScopes,
        Set<String> requestedResources,
        String purpose) {}

final class ConsentPolicy {
    boolean permits(
            ConsentRecord consent,
            TokenRequest request,
            Instant now) {
        if (consent == null || !"ACTIVE".equals(consent.status())) {
            return false;
        }
        if (consent.expiresAt() != null
                && !now.isBefore(consent.expiresAt())) {
            return false;
        }
        if (!consent.subjectId().equals(request.subjectId())
                || !consent.tenantId().equals(request.tenantId())
                || !consent.clientId().equals(request.clientId())) {
            return false;
        }
        if (!consent.purpose().equals(request.purpose())) {
            return false;
        }
        return consent.scopes().containsAll(request.requestedScopes())
                && consent.resources().containsAll(
                        request.requestedResources());
    }
}
~~~

In a real application, verify the principal and tenant context before constructing `TokenRequest`; do not accept these fields as self-asserted client input. Handle concurrency between consent withdrawal and token issuance using transactions, version checks, or appropriate synchronization. If consent is withdrawn concurrently with a token issuance request, the system must have consistent rules determining which request may complete.

## 11. Common Mistakes

1. **Treating scope as consent evidence:** scope describes token permissions; it cannot store the notice content or the user's action.
2. **Storing only a boolean `consented=true`:** loses who consented, for which client, which scopes, which notice version, and when.
3. **Not storing notice versions:** prevents reconstructing what was presented at issuance time.
4. **Allowing automatic scope expansion:** clients can receive extra permissions the user never approved.
5. **Withdrawing consent without revoking grants/tokens:** old requests continue working while the UI shows consent withdrawn.
6. **Sharing consent across tenants:** one organization's permissions get misapplied to another organization.
7. **Recording an admin as the subject:** conflates the approving representative with the data subject.
8. **Storing raw tokens in audit records:** turns the consent store into a repository of sensitive credentials.
9. **Deleting records immediately upon withdrawal:** can destroy necessary evidence; apply proper retention and data protection policies instead.
10. **Letting stale events overwrite newer events:** `ACTIVE` state can reappear after `WITHDRAWN`.

## 12. Implementation Checklist

- [ ] Define consent records and distinguish them from OAuth grants, access tokens, and refresh tokens.
- [ ] Record subject, actor, tenant, client, resource, scope, purpose, and decision.
- [ ] Store notice ID/version/locale and retrievable notice content.
- [ ] Record UTC timestamps, capture method, and correlation ID.
- [ ] Do not store raw tokens, secrets, or unnecessary PII.
- [ ] Define explicit state transitions for grant, deny, update, withdraw, and expire.
- [ ] Additional scopes/resources/purposes trigger new consent evaluation per policy.
- [ ] Withdrawal invalidates related grants and tokens within the defined SLA.
- [ ] Event consumers process idempotently and prevent stale events from overwriting newer state.
- [ ] Tenant and actor authorization are enforced when reading, modifying, or withdrawing consent.
- [ ] Apply retention, access control, encryption, and auditing to consent evidence.
- [ ] Test grant, deny, update, withdraw, expire, scope escalation, and concurrency.

## Key Takeaways

**A consent record must prove a specific decision within a specific scope.** Record who decided, for which client, on which resource/scope/purpose, under which notice version, and at what time. Link records to authorization grants to govern token issuance, while keeping consent evidence in a separate store. When consent changes or is withdrawn, update grants, refresh tokens/sessions, access token status, and caches, while retaining audit history under an appropriate retention policy.

### References

- IETF RFC 6749 — The OAuth 2.0 Authorization Framework, authorization grants and scope: https://www.rfc-editor.org/rfc/rfc6749
- IETF RFC 7009 — OAuth 2.0 Token Revocation: https://www.rfc-editor.org/rfc/rfc7009
- IETF RFC 7662 — OAuth 2.0 Token Introspection: https://www.rfc-editor.org/rfc/rfc7662
- IETF RFC 9396 — OAuth 2.0 Rich Authorization Requests (RAR): https://www.rfc-editor.org/rfc/rfc9396
- Regulation (EU) 2016/679 (GDPR), especially Articles 5, 7, and 17: https://eur-lex.europa.eu/eli/reg/2016/679/oj
- European Data Protection Board — Guidelines 05/2020 on consent under Regulation 2016/679: https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-052020-consent-under-regulation-2016679_en
