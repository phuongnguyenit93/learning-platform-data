# Write Operations Documentation and Security Limitations

## Project Objectives

In this project, you will build a set of operational documentation for a system that uses tokens for authentication and authorization. The documentation must enable the operations team to monitor, handle incidents, revoke tokens, rotate keys, and recover services. At the same time, the documentation must state clearly what the system protects against, what assumptions it relies on, and which security limitations remain to be accepted or mitigated.

Upon completion, you can:

- Map components, token flows, and responsibility boundaries across the Identity Provider, authorization server, gateway, and resource servers.
- Write runbooks with trigger conditions, accountable owners, procedural steps, and completion verification criteria.
- Explicitly publish token policies, key policies, cache behavior, revocation latency, and limitations of JWT/opaque tokens.
- Design alerts and operational evidence without logging tokens or secrets.
- Record residual risks, compensating controls, risk owners, and review dates.
- Test the documentation through tabletop exercises and drills in a test environment.

**Deliverable:** an operational documentation suite usable on-call and during incidents, not just an architecture overview. On-call responders must be able to locate the exact procedure, know whom to escalate to, know which commands or APIs are authorized, and verify that the system has returned to a safe state.

## 1. Scope and Audience

Token security operations documentation typically serves multiple groups:

| Reader | What They Need to Find |
| --- | --- |
| On-call/SRE | Service status, alerts, diagnostic steps, rollback, and escalation |
| Identity platform team | Issuer, client, token lifetime, key rotation, and grant configuration |
| Application/API team | How to validate tokens, audience, scope, tenant, and handle errors |
| Security operations | Investigating leaked tokens, revocation, key compromise, and evidence |
| Compliance/audit | Policies, owners, approvals, change history, and residual risks |
| Product/service owner | User impact, SLAs, and risk acceptance decisions |

Before writing, define:

- Which systems are in scope: issuer, authorization server, resource server, gateway, mobile/web clients, workload identities, or federation services.
- Which environments are covered: development, test, staging, production.
- Which tokens are used: access tokens, refresh tokens, ID Tokens, opaque tokens, JWTs, or token exchange outputs.
- Who owns each component and who has authority to perform sensitive actions.
- Out-of-scope dependencies the system relies on, such as KMS/HSM, DNS, time services, databases, caches, SIEM, and message brokers.

Do not write vague instructions like "contact an administrator" when you can name specific roles, escalation channels, and required details. Never put secrets, raw tokens, private keys, or sensitive production data into documentation.

## 2. System Description and Trust Boundaries

Start with a diagram that helps on-call engineers understand which components tokens traverse. Example:

~~~mermaid
flowchart LR
    U["User / Workload"] --> C["Client"]
    C -->|Authorization request| AS["Authorization Server / IdP"]
    AS -->|Access token| C
    C -->|Bearer token| GW["API Gateway"]
    GW --> RS["Resource Server"]
    RS --> DB["Protected resource"]
    AS --> KMS["KMS / HSM"]
    AS --> JWKS["JWKS endpoint"]
    RS -->|Fetch/cache public keys| JWKS
    RS --> OBS["Logs / Metrics / SIEM"]
    AS --> OBS
~~~

The diagram must match the real architecture. Mark trust boundaries, sensitive data flows, and enforcement points. Explicitly state:

- Who authenticates users or workloads?
- Who issues access tokens and refresh tokens?
- Who holds private signing keys?
- Who verifies signatures, issuers, audiences, expirations, and scopes?
- Who checks object-level and tenant permissions?
- Who stores refresh token, opaque token, session, and revocation state?
- Where do JWKS/introspection caches reside?
- When a component is unavailable, what policy do the remaining components follow?

### Responsibility Matrix

| Component | Primary Responsibility | Owner | Operational Evidence |
| --- | --- | --- | --- |
| Authorization server | Issues tokens, manages grants, refresh, and revocation | Identity team | Token issuance/revoke events |
| KMS/HSM | Protects private keys and controls signing operations | Platform/Security | Key audit logs, key state |
| JWKS endpoint | Publishes trusted public keys | Identity team | JWKS version, cache headers |
| API gateway | Validates or forwards tokens per design | API platform | Gateway metrics and policy version |
| Resource server | Validates tokens and resource-level permissions | Application team | Auth decision logs |
| Cache | Stores introspection/JWKS/authorization state | Platform team | TTLs, invalidation events |
| SIEM | Aggregates alerts and audit evidence | SecOps | Alert history, incident IDs |

If the gateway validates tokens and the resource server skips tenant/object-level authorization checks, the documentation must state clearly that this is an unsafe boundary requiring remediation. Never assume a gateway can replace all application-layer controls.

## 3. Build a Token Inventory and Policy

Operations documentation needs a token inventory table as a single source of truth:

| Token Type | Purpose | Who Issues/Verifies | State and Revocation |
| --- | --- | --- | --- |
| JWT access token | Calls APIs/resource servers | Signed by authorization server; verified by resource server | Can be stateless; early revocation requires denylist/introspection or key-level block |
| Opaque access token | Calls APIs when resource servers look up state | Stored by authorization server; introspected by resource server | Revoked in token store; must account for introspection cache |
| Refresh token | Requests new access tokens | Issued and managed by authorization server | Revoke token/family/session; verify rotation and reuse |
| ID Token | Conveys authentication result to OIDC client | Issued by OpenID Provider; verified by client | Never used as an access token for APIs |
| Service/workload token | Service-to-service calls | Issued by identity/workload platform | Revoked per workload identity, client/grant, and token policy |

For each type, document:

- Allowed issuers, audiences/resources, and clients/grants.
- Required claims, scopes, tenant context, and principal type.
- Signing algorithms and key ID policies.
- Maximum lifetime, clock skew, and refresh timing.
- Revocation mechanisms and state propagation delays.
- Storage locations on clients/servers and protection controls.
- Dependent APIs/services and their owners.

### Token Policy Example

~~~yaml
tokenPolicy:
  accessToken:
    format: jwt
    maxLifetimeSeconds: 600
    allowedClockSkewSeconds: 60
    requiredClaims:
      - iss
      - sub
      - aud
      - exp
    audienceRestricted: true
  refreshToken:
    rotation: enabled
    reuseDetection: enabled
    familyRevocation: enabled
  validation:
    issuerAllowlist: managed-configuration
    algorithmAllowlist: managed-configuration
    unknownKid: reject
  revocation:
    targetPropagationSeconds: 30
~~~

This is a structural documentation example, not a production configuration or universal threshold suitable for all systems. Values must be replaced with approved policies and measured figures. If a system does not support a field, explicitly write "not supported" and state compensating controls.

## 4. Write the Token Validation Contract

The documentation must describe the exact conditions under which a token is accepted. A common contract includes:

1. Token is received via the specified mechanism, typically the `Authorization: Bearer` header for bearer access tokens.
2. Token structure is valid and the algorithm belongs to a preconfigured allowlist.
3. Signature is verified using a key belonging to the configured issuer.
4. Issuer (`iss`) matches the trust configuration.
5. Audience (`aud`) includes the current resource server.
6. Token is unexpired (`exp`) and has reached its valid-from timestamp (`nbf`) if that claim is used.
7. Token type/use matches the API; never accept ID Tokens in place of access tokens.
8. Scopes/permissions suffice for the operation.
9. Tenant context is verified and the resource belongs to that tenant.
10. Token/session/grant is not revoked under the active state-checking mechanism.

Never extract claims from a merely decoded JWT to make decisions. Signature and trust checks must execute first. Never fetch keys dynamically from a URL provided in the token header; `kid` is used solely to select a key from the trusted issuer's JWKS.

### Distinguish Authentication and Authorization

A valid token confirms a principal and a set of granted permissions. It does not prove the principal may access every object. Every request must combine:

`principal + tenant context + action + resource`

For example, a token with `orders.read` and tenant `tenant-a` still does not permit reading an order belonging to `tenant-b`. Resource servers must enforce tenant isolation and object-level authorization.

## 5. Routine Operations Runbooks

Each runbook must share a consistent structure so on-call responders can scan it quickly:

- **Purpose:** which incident or procedure is covered.
- **Trigger:** alert, ticket, maintenance schedule, or approved request.
- **Impact scope:** affected users, APIs, tenants, regions, and token types.
- **Required permissions:** mandatory roles/approvals.
- **Execution steps:** ordered actions and authorized tools/APIs.
- **Verification:** metrics, state checks, or synthetic requests proving completion.
- **Rollback/escalation:** stop conditions, reversal steps, and escalation contacts.
- **Evidence:** incident/change ID and artifacts to retain.

### 5.1 Monitoring Token Service Health

Start of shift:

1. Check health of the authorization server, token endpoint, discovery, JWKS, and introspection if used.
2. Check KMS/HSM status, active keys, and signing errors.
3. Check error rates for token issuance, validation, refresh, and revocation.
4. Check system time and clock drift.
5. Check queues/event backlogs used to distribute revocations or key updates.
6. Review open alerts and recent policy changes.

Do not rely solely on health endpoints. Run synthetic transactions using a test client: obtain a token, call a test API, test expired or revoked tokens per scenario, and confirm the resource server responds accurately.

### 5.2 Handling Spikes in Token Validation Failures

**Trigger:** spike in `invalid_signature`, `unknown_kid`, `invalid_issuer`, `invalid_audience`, or unusual 401s.

**Diagnosis:**

- Group by issuer, `kid`, API, region, and application version.
- Inspect the JWKS endpoint, cache age, ETag, and last refresh timestamp.
- Determine whether the issuer recently rotated keys or updated discovery metadata.
- Check clocks on verifiers and issuers.
- Compare algorithm/issuer allowlist configurations across replicas.

**Remediation:**

- If the new key has not propagated yet, pause signing cutover per the change procedure.
- If a replica holds a stale cache, trigger invalidation/refresh using approved tooling.
- If tokens have wrong issuer/audience or invalid signatures, keep rejecting them and investigate the issuing source.
- Never disable signature validation or widen issuer/algorithm allowlists just to reduce 401s.

**Resolved when:** all replicas share consistent trust configuration, valid synthetic requests succeed, and tokens with wrong signature/issuer/audience are still rejected.

### 5.3 Handling Refresh Token Failures

Check:

- Has the token expired, been revoked, or been replaced by rotation?
- Did the client send the right client authentication and redirect/client binding per flow?
- Was reuse detection or token family revocation triggered?
- Is the authorization server experiencing state-store errors or clock drift?
- Were there recent policy, consent, or membership changes?

Never ask users to paste raw refresh tokens into tickets. Use request IDs, client IDs, subject references, and safe token fingerprints to investigate. If refresh token theft is suspected, switch to the incident runbook rather than simply asking the user to log in again.

## 6. Key Rotation Runbook

Planned key rotation must have a schedule, owner, change ID, and observation window. Documentation must distinguish three intervals:

- **Publish lead:** how early the new public key is published so all verifiers fetch it before the issuer begins signing.
- **Old-key verification window:** keeping the old public key to verify already-issued valid tokens.
- **Trust-cache convergence:** time for all verifiers to observe the removal once the old key is retired.

Procedure:

1. Confirm the new key is created in KMS/HSM with owner, `kid`, algorithm, and purpose.
2. Publish the new public key to JWKS alongside the current key.
3. Verify multiple verifiers/regions have received the new key.
4. Switch the issuer to sign with the new key and monitor validation errors.
5. Record the timestamp of the last token signed with the old key.
6. Retain the old key for verification until the last valid token expires, plus approved clock skew and margin.
7. Remove the old key, refresh caches, and verify new tokens continue working while expired old tokens are rejected.
8. Disable/delete the old private key per policy; retain metadata needed for auditing.

If a private key is compromised, do not use the normal overlap procedure. Switch to emergency rotation: halt signing, block the affected `kid`, purge caches, assess forged tokens, and verify every verifier. You may need to reject unexpired tokens signed with the old key for containment.

### Stop/Rollback Conditions

- Unknown key or signature failures exceed defined thresholds.
- One or more regions have not received the new public key.
- KMS/HSM reports an unknown key state.
- Issuer emits tokens with an unpublished `kid`.
- Audit events or approvals are incomplete.

Roll back to the old key only if that key remains safe, uncompromised, and permitted by policy. Never roll back to a compromised key.

## 7. Revocation and Token Compromise Runbook

**Trigger:** token appears in untrusted logs, replay detected, refresh reuse, leaked client secret, hijacked session, or suspected signing key compromise.

~~~mermaid
flowchart TD
    A["Detect exposed credential"] --> B["Identify token/key type and scope"]
    B --> C["Block new issuance"]
    C --> D["Revoke token, family, session, or client"]
    D --> E["Update denylist / JWKS / cache"]
    E --> F["Verify every resource server"]
    F --> G["Monitor replay and preserve evidence"]
    G --> H["Recovery and close incident"]
~~~

Steps:

1. Create an incident ID; identify issuer, subject/client, tenant, audience, token type, `jti`/fingerprint, and exposure time.
2. Never put raw tokens into tickets or chat; restrict access to evidence.
3. Block new token issuance from the compromised credential: disable client/grant, block refresh, or stop signing with a compromised key.
4. Revoke opaque tokens in the token store; revoke related refresh token families/sessions/grants.
5. For JWTs, update denylists/stateful validation if present; if a signing key is compromised, execute emergency rotation and block the old key.
6. Invalidate introspection/JWKS/authorization caches and propagate state to gateways, resource servers, workers, and regions.
7. Retry the revoked token against each resource server and verify refresh cannot issue new tokens.
8. Monitor replay attempts, refresh reuse, rejected requests, and nodes that have not received the updated state.

**Do not close an incident simply because the revoke API returned success.** Close it only after verifying that enforcement points reject affected credentials and revocation latency is within SLA.

## 8. Runbook for Identity Provider or Dependency Outages

Document how the system behaves when:

| Failing Dependency | Questions to Answer | Required Guidance |
| --- | --- | --- |
| Authorization server | Can users log in or refresh tokens? | Impact notice, retry policy, and recovery |
| JWKS endpoint | Do verifiers have keys cached? | Cache lifetime, stale-if-error, and fail-closed conditions |
| Introspection | What if token status cannot be queried? | Fail closed or approved fallback per resource class |
| KMS/HSM | Can new tokens still be signed? | Halt issuance or fail over to approved backup key |
| Revocation event bus | Has revocation failed to reach verifiers? | Queuing, retries, reconciliation, and SLA |
| Time service | Does clock drift exceed threshold? | Alerts, clock recovery, and token handling |
| Database/token store | Can grants/sessions not be read? | Denial rules, backup, and recovery |

Never apply a single fallback policy to every API. A public-data read endpoint and a money-transfer endpoint carry different risk levels. If a degraded mode exists, specify which resources remain accessible, maximum duration, activation criteria, and approver.

## 9. Explicitly Document Security Limitations

This section is often omitted. Operations documentation must clearly state known limitations so development, operations, and service owners do not misunderstand what tokens protect against.

### 9.1 Self-Contained JWTs Do Not Revoke Instantly

JWTs can be verified locally without calling the authorization server. If a verifier checks only signatures and claims, it does not know a token was just revoked. The token may remain accepted until `exp`. Compensating controls include short access token TTLs, denylists, introspection, or centralized state checks. State the actual revocation SLA.

### 9.2 Bearer Tokens Can Be Replayed

Anyone holding a bearer token can use it while valid and within its granted scope. TLS protects data in transit, but does not prevent tokens from being extracted from endpoints, browser storage, logs, crash dumps, or malware. Compensating controls include endpoint protection, minimizing token storage locations, avoiding secret logging, short token TTLs, and sender-constrained tokens such as mTLS/DPoP when appropriate.

### 9.3 Scopes Do Not Replace Object Authorization

Scopes typically describe action categories or relatively broad privileges. A token carrying `orders.read` does not mean the user may read every order. Resource servers must still check tenant ownership, object relationships, and business policies.

### 9.4 Claims Can Become Stale

Roles, groups, tenant memberships, or account statuses inside a JWT reflect the moment the token was issued. If permissions are revoked afterward, claims inside the token do not update automatically. Compensating controls include appropriate token lifetimes, online policy checks, revocation events, or introspection depending on freshness needs.

### 9.5 Clock Skew Creates a Tolerance Window

Verifiers may allow a clock skew margin to handle drifted clocks. Large margins widen the window during which tokens remain accepted around `exp`/`nbf` boundaries. Document allowed values, owner, and clock monitoring.

### 9.6 Opaque Tokens Depend on State Availability

Opaque tokens typically require introspection or a token store. When the dependency fails, resource servers must apply a defined fallback. Caching active results delays revocation; document TTLs and propagation.

### 9.7 Key Rotation Does Not Revoke All Old Tokens

During planned rotation, old public keys normally stay published to verify valid already-issued tokens. Deleting a private key does not make verifiers forget the public key. When a private key is compromised, emergency blocking and cache invalidation are required.

### 9.8 Tokens Do Not Prove Consent or User Intent

Scopes in an access token represent permissions granted per policy; they do not replace consent records, user notices, or legal proof. If the system must prove consent, store separate consent records linked to authorization grants.

### 9.9 Tokens Do Not Protect Compromised Endpoints

If a device or server holding tokens is compromised, attackers can extract tokens or use the application as the legitimate principal. Token validation does not replace endpoint protection, secure storage, MFA, workload hardening, and monitoring.

### 9.10 Vendor Dependencies and Observability Blind Spots

If the issuer, KMS, or introspection is operated by a third party, the organization depends on vendor SLAs, log export capabilities, and incident response times. If the vendor provides insufficient telemetry, document blind spots, alternative evidence, and residual risks.

## 10. Limitations and Residual Risk Register

Every limitation needs an owner and concrete actions. Never write "low risk" without explaining the basis.

| ID | Limitation/Risk | Impact | Compensating Controls | Residual Risk / Owner |
| --- | --- | --- | --- | --- |
| LIM-01 | JWT lacks instant revocation | Exposed token usable until `exp` | Short TTL, denylist for sensitive APIs | Document SLA and Identity owner |
| LIM-02 | Bearer tokens can be replayed | Attacker uses stolen token | TLS, secure storage, no token logging, DPoP/mTLS if appropriate | Client Security owner |
| LIM-03 | Stale role claims | Revoked permissions persist in token | Online policy checks or short TTL | Authorization owner |
| LIM-04 | Slow JWKS cache updates | Tokens signed with old key remain accepted | Bounded cache, purging, and verifier telemetry | Platform owner |
| LIM-05 | Introspection dependency outage | Unable to verify opaque token status | Fail-closed for sensitive APIs, HA, and alerts | Identity/SRE owner |
| LIM-06 | Missing vendor telemetry | Slows token misuse investigation | Audit APIs, SLA contracts, log correlation | Vendor owner |

Fields required in a full risk register:

- ID and description of the limitation.
- Affected assets, flows, and tenants.
- Threat scenario and exploitation conditions.
- Likelihood/impact per the organization's risk methodology.
- Existing controls and additional controls.
- Residual risk after controls.
- Owner, approver, and risk acceptance date.
- Review date, re-evaluation triggers, and remediation status.

A risk is considered accepted only when approved by an authorized person per organizational process. Documentation authors do not accept risks on behalf of business owners.

## 11. Logging, Metrics, and Alerting

### Safe Logging

Record sufficient events for investigation without logging credentials:

- UTC timestamp, request/correlation ID.
- Issuer, client ID, protected subject reference, and audience.
- `kid`, token type, decision, and reason code.
- Minimal scopes needed for analysis, following data minimization.
- API/resource, tenant reference, and region.
- Revocation, refresh reuse, key rotation, and policy change events.

Never log raw access tokens, refresh tokens, Authorization headers, private keys, client secrets, or session cookies. To correlate tokens, use a verified `jti` or an internally standardized fingerprint/hash; enforce log access controls and retention.

### Suggested Metrics

| Metric | Purpose |
| --- | --- |
| `token_issuance_total` | Track issued tokens by client/grant |
| `token_validation_failure_total` | Classify signature, issuer, audience, and expiration errors |
| `token_refresh_failure_total` | Track refresh failures and reuse detection |
| `token_revocation_total` | Track revoked tokens/grants |
| `revocation_propagation_seconds` | Measure time for revocations to reach the last verifier |
| `jwks_cache_age_seconds` | Detect verifiers using overly stale JWKS |
| `unknown_kid_total` | Detect flawed rollouts or forged tokens |
| `clock_offset_seconds` | Monitor clock sync across issuers/verifiers |
| `key_sign_operation_failure_total` | Track KMS/HSM errors |
| `post_revoke_accept_total` | Detect revoked tokens still being accepted |

### Required Alerts

- Spikes in token validation failures by issuer or `kid`.
- Refresh token reuse or refreshes from anomalous locations/clients.
- Signing operation failures or key state changes outside change windows.
- JWKS cache age exceeding limits.
- Revocation propagation exceeding SLA.
- Successful requests using revoked tokens.
- Unexpected changes to admin roles, issuers, redirect URIs, audiences, or signing policies.

Set thresholds based on baselines and API criticality. Alerts must identify an owner, linked runbook, and severity; avoid unowned alerts.

## 12. Change Management and Documentation Governance

Operations documentation must be governed as part of the system:

- Every page has an owner, reviewer, version, last-updated date, and next review date.
- Changes to token lifetimes, issuers, audiences, scopes, keys, JWKS caches, or revocation semantics must update docs alongside the change record.
- Sensitive runbooks require read access control; production actions require separate permissions and auditing.
- Never put secrets or sensitive config values directly in documentation; reference controlled secret manager paths.
- Links to dashboards, alerts, admin consoles, and API docs must be checked periodically.
- Outdated documents must be marked deprecated and point to the current version.

### Triggers Requiring Documentation Updates

| Change | Documentation to Review |
| --- | --- |
| Change issuer/JWKS | Trust configuration, validation, rotation runbook |
| Change access token TTL/clock skew | Token policy, revocation latency, client behavior |
| Enable refresh rotation | Refresh runbook, reuse detection, recovery |
| Change introspection/cache TTL | Availability, revocation SLA, failure modes |
| Add API/audience/scope | Resource inventory, authorization contract |
| Add tenant or IdP | Trust boundary, isolation, federation mapping |
| Change vendor/KMS/HSM | Shared responsibility, key lifecycle, incident contacts |

## 13. Operations Documentation Template

Use the following structure as a root page:

~~~markdown
# Token Security Operations

## Document control
- Owner:
- Reviewer:
- Version:
- Last reviewed:
- Next review:

## Service overview
- Purpose and scope:
- Environments:
- Issuers and resource servers:
- Trust boundaries:
- Dependencies:

## Token and key inventory
- Token types and audiences:
- Claims and scopes:
- Token lifetimes:
- Signing algorithms and key IDs:
- JWKS/introspection cache:

## Validation contract
- Signature and issuer:
- Audience and token type:
- exp/nbf and clock skew:
- Scope, tenant and object authorization:
- Revocation check:

## Runbooks
- Daily health check:
- Validation failure:
- Refresh failure:
- Planned key rotation:
- Emergency key compromise:
- Token/session revocation:
- Identity provider outage:

## Security limitations
- Known limitations:
- Assumptions:
- Compensating controls:
- Residual risk owners:

## Monitoring and evidence
- Dashboards and alerts:
- Log fields:
- Metrics and SLAs:
- Incident evidence:

## Change and recovery
- Approval:
- Rollback:
- Backup/restore:
- Escalation contacts:
~~~

The template must be populated with verified system facts. If a value is not yet known, mark `TBD` with an owner and due date; never fill in guesses.

## 14. Hands-on Exercise

Assume you operate a system with:

- An authorization server issuing JWT access tokens.
- Refresh token rotation enabled.
- Three resource servers: Orders, Billing, and Files.
- JWKS cached at each resource server.
- Several APIs requiring revocation checks via a denylist.

Complete the deliverables:

1. Draw the architecture diagram and mark trust boundaries.
2. Build the inventory of tokens, issuers, audiences, scopes, lifetimes, and owners.
3. Write the access token validation contract.
4. Write the planned key rotation runbook and calculate publish lead and old-key verification window from cache TTL, token lifetime, and clock skew.
5. Write an emergency runbook for private signing key compromise.
6. Write a runbook for stolen refresh tokens and specify how to handle descendant access tokens.
7. Document at least five security limitations, each with compensating controls and an owner.
8. Define metrics, alerts, and the revocation propagation SLA.
9. Run a tabletop exercise for a token replay incident.
10. Update the documentation after recording exercise results and open ambiguities.

### Tabletop Scenario

At 09:15, SecOps discovers an access token belonging to a Tenant A user appearing in logs of an external system. The token has 8 minutes remaining, carries scope `orders.read`, and has audience `orders-api`. One unfamiliar request succeeded against the Orders API. It is unknown whether the user's refresh token was also exposed.

The operations team must answer:

- Who is the incident commander and who owns the authorization server and Orders API?
- Which token ID/fingerprint should be used for tracing without spreading the raw token?
- Can the specific token be revoked, or must the session/refresh family be revoked?
- Do JWTs have a denylist? If so, how long until all replicas receive the updated state?
- How do we verify post-revocation requests are rejected and no side effects occurred?
- Should Billing/Files APIs or other tokens of the subject be checked?
- What evidence is retained, who has access, and when can the incident be closed?

After the drill, record decisions, step timings, bottlenecks, unverified assumptions, and action items with owners/deadlines. Never turn a simulated drill into a real production incident.

## 15. Acceptance Criteria

| Item | Passing Condition |
| --- | --- |
| Architecture | Diagram shows issuers, verifiers, key stores, caches, and trust boundaries |
| Inventory | Every token type lists purpose, issuer, audience, lifetime, revocation, and owner |
| Validation | Contract covers signature, issuer, audience, expiration, scope, tenant, and revocation state |
| Runbooks | Every procedure lists triggers, permissions, execution steps, verification, rollback/escalation |
| Security limitations | Lists limitations, impacts, compensating controls, and residual risk owners |
| Observability | Defines metrics, alerts, dashboards, log fields, and secret-redaction rules |
| Incident response | Covers token theft, refresh compromise, and signing-key compromise |
| Review | Lists owner, version, approval, and review schedule |
| Exercise | Tabletop executed and action items tracked |

## 16. Pre-Publication Checklist

- [ ] Document clearly defines scope, audience, and owner.
- [ ] Diagram illustrates trust boundaries and token flows.
- [ ] Token inventory includes issuer, audience, scope, lifetime, and revocation semantics.
- [ ] Validation contract separates authentication, scope, and object-level authorization.
- [ ] Runbooks include trigger conditions, permissions, execution steps, and completion criteria.
- [ ] Planned rotation and emergency rotation are documented separately.
- [ ] Procedures cover refresh token theft, token replay, and key compromise.
- [ ] Failure modes for authorization server, JWKS, introspection, KMS, and time service are documented.
- [ ] Security limitations list impacts, compensating controls, and owners.
- [ ] Metrics/alerts have thresholds and assigned responders.
- [ ] No raw tokens, secrets, private keys, or sensitive production data appear.
- [ ] Production actions have approvals, auditing, and rollback/escalation paths.
- [ ] Tabletop exercise has been run with assigned action items.
- [ ] Document has a version, review date, and update triggers.

## Key Takeaways

**Good operations documentation turns security policy into executable and verifiable actions.** State who does what, under which conditions, using which tools, and what evidence proves completion. The security limitations section must candidly state what tokens do not guarantee—such as JWTs not revoking instantaneously, bearer tokens being replayable, and claims going stale. When limitations are documented alongside compensating controls, owners, and residual risks, operations teams can handle incidents consistently and service owners have a sound basis for decisions.

### References

- IETF RFC 7519 — JSON Web Token (JWT): https://www.rfc-editor.org/rfc/rfc7519
- IETF RFC 7517 — JSON Web Key (JWK) and JWKS: https://www.rfc-editor.org/rfc/rfc7517
- IETF RFC 6749 — The OAuth 2.0 Authorization Framework: https://www.rfc-editor.org/rfc/rfc6749
- IETF RFC 7009 — OAuth 2.0 Token Revocation: https://www.rfc-editor.org/rfc/rfc7009
- IETF RFC 7662 — OAuth 2.0 Token Introspection: https://www.rfc-editor.org/rfc/rfc7662
- IETF RFC 9700 — Best Current Practice for OAuth 2.0 Security: https://www.rfc-editor.org/rfc/rfc9700
- NIST SP 800-61 Rev. 2 — Computer Security Incident Handling Guide: https://csrc.nist.gov/pubs/sp/800/61/r2/final
- NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management: https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final
- OWASP Logging Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- OWASP Secrets Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html
