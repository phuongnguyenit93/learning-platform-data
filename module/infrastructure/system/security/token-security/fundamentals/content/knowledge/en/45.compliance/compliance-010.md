# Separation of Duties in Token Administration

## 1. Objectives and Scope

In OAuth 2.0/OIDC systems, a token can unlock data access, authorize transactions, or let services invoke internal systems. If one individual or account can unilaterally create a client, grant privileged scopes, issue tokens, modify signing keys, and delete audit trails, the organization struggles to detect or prevent privilege abuse. **Separation of duties (SoD)** is the principle of dividing sensitive steps across independent roles or identities so no single subject can unilaterally complete an entire high-risk action.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, SoD applies across the entire token lifecycle: OAuth client registration, scope/audience assignment, permission approvals, token issuance and exchange, signing key management, introspection configuration, token revocation, incident response, and audit access. The goal is reducing privilege abuse, undetected errors, and unauthorized alterations to trust boundaries.

After this lesson, learners can:

- Explain SoD, least privilege, dual control, and maker-checker.
- Identify conflicting duties in administering OAuth clients, scopes, audiences, and signing keys.
- Design roles, permissions, and independent approval workflows for sensitive actions.
- Distinguish human identities, service accounts, and workload identities.
- Apply SoD to token issuance, token exchange, revocation, and auditing.
- Handle emergency situations while preserving controls and evidence.

## 2. What Is Separation of Duties?

SoD divides a sensitive workflow into tasks with distinct responsibilities. The requester (maker) is not simultaneously the approver (checker); the person deploying a change does not have permissions to delete evidence or self-confirm their own change. Depending on risk, this may require two independent people, two independent roles, or an automated approval gate driven by policies managed by another group.

For example, an engineer needs to add an administrative scope to an OAuth client:

1. The engineer creates a request stating business purpose, audience, scope, duration, and owner.
2. The API owner confirms the scope is genuinely needed.
3. A security or IAM approver evaluates risk, least privilege, and environment.
4. A pipeline/administrator permitted to deploy applies the change after required approvals complete.
5. The system writes audit events capturing requester, approver, policy version, before/after diff, and execution timestamp.

Requesters cannot approve their own requests. Deployers cannot alter audit history to hide changes. For low-risk actions, workflows can be automated if policies and ownership are independently governed.

### 2.1 SoD, Least Privilege, and Dual Control

| Principle | Core Question | Application |
| --- | --- | --- |
| Least privilege | What is the minimum permission needed for the task? | Grant only required scopes, audiences, roles, and durations |
| Separation of duties | Are conflicting duties controlled by the same subject? | Separate requester, approver, deployer, auditor |
| Dual control / two-person rule | Which actions require two independent people to confirm? | Approving signing key changes or granting privileged access |
| Maker-checker | Can the requester review/approve their own request? | System blocks self-approval |
| Privileged access management | How are privileged permissions granted and monitored? | Just-in-time access, session recording, time-bound elevation |

These principles reinforce one another but are not identical. Splitting roles where each role still holds overly broad permissions fails least privilege. Granting minimal permissions while letting one person create, approve, and deploy a privileged change still lacks SoD. Dual control is a concrete measure when two confirmations are warranted.

## 3. Identifying Conflicting Duties in the Token Lifecycle

To design SoD, first inventory assets, sensitive actions, and ways one subject could execute an entire chain alone. High-risk tasks typically include:

- Creating or modifying OAuth clients, redirect URIs, client authentication methods, and credentials.
- Granting privileged scopes, new audiences/resources, or impersonation/delegation rights.
- Modifying token exchange policies, token lifetimes, refresh-token rotation, and revocation rules.
- Creating, activating, rotating, or disabling JWT signing keys.
- Modifying introspection endpoints, issuer trust, JWKS configurations, or truststores.
- Granting audit read/export permissions or altering retention and integrity controls.
- Executing break-glass actions, mass token revocation, or disabling production clients.

Example conflict matrix:

| Duty A | Duty B | Risk If Controlled by One Subject |
| --- | --- | --- |
| Register OAuth client | Approve own client | Creating unauthorized clients outside process |
| Request scope/audience | Approve scope/audience | Self-granting permissions beyond need |
| Modify token exchange policy | Self-confirm that policy | Enabling exchange to privileged resources |
| Create signing key | Approve/trust that key | Forging or issuing uncontrolled tokens |
| Deploy IAM configuration | Administer audit trail | Hiding changes or deleting evidence |
| Revoke tokens/clients | Approve token-retention exceptions | Disabling controls or keeping improper access |
| Administer production | Independently review production access | Expanding own permissions unchecked |

Not every pair of duties requires absolute separation. Evaluate based on privilege level, potential damage, data impact, recoverability, organizational size, and legal/contractual requirements. Document results in an SoD matrix and conflict-checking policies.

## 4. Reference Roles and Responsibilities

An IAM model may divide roles as follows. Role names are examples; map them to your organization's structure:

| Role | Responsibility | Recommended Permissions | Permissions to Avoid |
| --- | --- | --- | --- |
| Application owner | Confirm business need, owner, and client scope | Read client configs for own app; request changes | Self-approving privileged scopes |
| OAuth client requester | Submit client registration/update requests | Submit requests, view own request status | Approving or deploying own requests |
| API/resource owner | Confirm API audiences and scopes | Approve permissions for own resources | Administering global signing keys |
| Security/IAM approver | Evaluate risk, policy, and SoD | Approve/reject within assigned scope | Self-deploying approved changes without independent checks |
| IAM operator | Execute configs per approved changes | Deploy exact approved artifacts/requests | Modifying approvals or deleting audits |
| Key custodian | Manage key ceremonies, HSM/KMS, and rotation | Execute key operations per policy | Unilaterally approving all trust changes |
| Auditor/compliance reviewer | Inspect evidence and access rights | Read-only audit, query history | Modifying configs or deleting audit records |
| Incident commander | Coordinate incident response | Trigger bounded emergency workflows | Bypassing all controls without justification |

One person may wear multiple hats in small organizations, yet systems must detect and govern high-risk conflicts. When independent staffing is limited, use manager approvals, automated policy checks, independent post-hoc reviews, or time- and scope-bounded permissions.

### 4.1 Human Identities and Workload Identities

Never mix human identities with machine identities:

- **Human identity:** an employee/administrator account, typically authenticated via SSO, MFA, and privileged access policies.
- **Workload identity:** an application, pod, service, or job identity used for service-to-service authentication and obtaining tokens.
- **OAuth client identity:** a client registered with the authorization server; the client ID identifies the application, not which individual approved changes.

A service account should never be shared as an administrative account among multiple people. Workload credentials should be provisioned automatically per environment, restricted by audience/scope, and rotated per policy. Approval for workload permission changes must tie to an authenticated requester, approver, and pipeline—not just a client ID.

## 5. SoD in Client Registration and Scope Assignment

### 5.1 Maker-Checker Workflow

OAuth client change requests should provide enough detail for approvers to evaluate:

- Client ID/owner and environment.
- Client type and client authentication method.
- Redirect URIs or callback endpoints where applicable.
- Target audiences/resources.
- Requested scopes and business justification per scope.
- Access token/refresh token lifetimes and rotation requirements.
- Whether impersonation, delegation, or token exchange is used.
- Start date, expiration date, or next review date.

Workflow:

~~~mermaid
flowchart TD
    A[Requester creates client/scope request] --> B[Automated schema and policy check]
    B --> C{SoD conflict?}
    C -->|Yes| X[Reject or route to independent approver]
    C -->|No| D[Resource owner evaluates audience/scope]
    D --> E[Security/IAM approver evaluates risk]
    E --> F{Sufficient approvals?}
    F -->|No| R[Reject and record reason]
    F -->|Yes| G[Pipeline deploys approved artifact]
    G --> H[Readback and verify live configuration]
    H --> I[Audit event and notify owner]
~~~

Pipelines must check that requester and approver are not the same identity when policy requires two people. Never accept approvals based solely on display names or self-asserted emails in a request body; extract identities from trusted authenticated sessions. Bind approvals to the exact approved content—such as the hash/version of a change artifact—to prevent scope changes after approval.

### 5.2 Least-Privilege Scopes and Audiences

A client should receive only scopes serving its exact use case. For example:

| Client | Audience | Appropriate Scopes |
| --- | --- | --- |
| `orders-web` | `orders-api` | `orders.read`, `orders.create` |
| `orders-worker` | `inventory-api` | `inventory.read` |
| `billing-worker` | `billing-api` | `billing.invoice.read`, `billing.payment.create` |
| `audit-console` | `audit-api` | `audit.read` |

Do not grant administrative scopes just because a client "might need them later." When expansion is required, the requester states the justification and the resource owner approves. Sensitive scopes such as refunds, data exports, user administration, or impersonation require stricter controls, potentially two independent approvers.

Token exchange must also be constrained by client, subject/actor, audience, and scope. The STS must not let clients freely request any audience/scope and trust that the source token held those rights. Policy must restrict issuable audiences/scopes, and modifying that policy requires separate SoD.

## 6. SoD in Signing Key and Trust Management

JWT signing keys authorize minting tokens trusted by resource servers. Permissions to create, activate, distribute public keys, and revoke keys therefore carry high impact.

A key management workflow may divide duties:

1. Security/key owner proposes rotation or new key creation on schedule.
2. Key custodian generates the key in HSM/KMS under controlled procedures; private keys are never exported in plaintext.
3. Independent approver confirms key ID, algorithm, purpose, and issuer scope.
4. Operator updates JWKS/trust configuration per the approved change.
5. System verifies resource servers fetch the new public key and validate test tokens.
6. Key owner monitors the overlap window and approves retiring the old key.
7. Auditor inspects operation logs, approvals, and verification evidence.

No single individual should generate a key, add it to trust, issue privileged tokens, and delete audits. Depending on the HSM/KMS, use quorum or dual authorization so sensitive key operations require multiple people.

### 6.1 Do Not Confuse TLS Certificates with JWT Signing Keys

TLS certificates protect transport channels and authenticate peers. JWT signing keys sign tokens. They may be managed by different systems with different lifecycles. SoD must cover both categories if within organizational scope, without mechanically applying identical approvals or runbooks.

For instance, renewing a TLS certificate on an introspection endpoint involves the endpoint owner and deployer; rotating a JWT signing key involves key custodians, approvers, and JWKS/resource-server verification. When a CA or trust anchor changes, assess impact across dependent clients and services.

## 7. SoD in Token Issuance, Exchange, and Revocation

Routine token issuance is automated by policy; humans do not approve individual tokens. SoD focuses on **who can change policies and credentials governing token issuance**, without slowing down business requests.

| Activity | Recommended SoD Controls |
| --- | --- |
| Issuing access tokens per approved flows | STS/Authorization Server enforces policy automatically; applications cannot self-sign tokens with issuer keys |
| Issuing refresh tokens | Policies define clients, rotation, reuse detection, and lifetimes; policy changes require independent owner/approver |
| Token exchange | Clients allowlisted for audience/scope; changing allowlists and delegation policies requires approval |
| Impersonation/delegation | Distinguish subject and actor; require justification, time bounds, and risk-tiered approval |
| Revoking a single token | Execution permissions scoped by issuer/client/resource; auditing mandatory |
| Mass revocation or disabling a client | May require two-person confirmation; incident processes include controlled emergency exceptions |
| Changing introspection/JWKS trust | Separate requester, approver, and deployer |

An administrator may need permission to revoke tokens during incidents, yet should lack permission to alter policies to keep their own tokens active or erase revocation trails. Separate revocation rights from audit-retention editing and signing-key administration.

## 8. Auditing and Approval Evidence

SoD is effective only when you can prove who requested, who approved, who deployed, and that the live result matches what was approved.

A change audit event may include:

| Field | Meaning |
| --- | --- |
| `change_id` | Change request identifier |
| `requester_id` | Authenticated initiating human identity |
| `approver_ids` | Independent approving identities |
| `executor_id` | Deploying operator or pipeline identity |
| `resource` | Modified client, audience, scope, policy, or key |
| `before/after` | Necessary configuration diff, free of secrets |
| `artifact_hash` | Hash/version of the approved content |
| `approval_time` / `execution_time` | Timestamps in UTC |
| `policy_version` | SoD evaluation policy version |
| `outcome` | `approved`, `rejected`, `deployed`, `failed`, or `rolled_back` |
| `correlation_id` | Links related logs/traces |

Never log client secrets, private keys, access tokens, refresh tokens, or raw credentials in audits. When credentials must be identified, use secret references or fingerprints protected per policy. Audit records must reside in a system with restricted write access, tamper resistance, and appropriate retention.

### 8.1 Binding Approvals to Exact Changes

A dangerous failure occurs when a requester submits scope A, an approver approves A, and an operator or pipeline deploys scope B. To prevent this:

- Canonicalize change contents into an immutable artifact.
- Compute the artifact's hash/version and bind it into the approval.
- Pipelines deploy only artifacts carrying a valid approval for that exact hash.
- Post-deployment, read back live configuration and compare against the artifact.
- If drift occurs, block or roll back per policy and emit a security event.

Never let deployers edit artifacts after approval without triggering a new approval cycle.

## 9. Break-Glass and Emergency Procedures

During incidents, compromised clients may need immediate disablement, tokens revoked, or keys rotated. Emergency workflows cannot always wait for standard multi-person queues, yet still require bounds and post-incident review:

1. Restrict break-glass activation to an approved roster.
2. Require strong authentication (MFA/equivalent) and issue short-lived JIT access.
3. Grant only permissions required for the incident—such as revoking one client or token group.
4. Record justification, ticket/incident ID, scope, and start time.
5. Notify the incident commander/security owner immediately.
6. Perform independent post-hoc review within the defined deadline; add retroactive approval or confirmation.
7. Revoke break-glass access, inspect changes, and preserve audit evidence.

Never use break-glass accounts for daily operations. Emergency accounts must be monitored, periodically tested for recovery, and generate alerts whenever used. If the audit pipeline is down, use a controlled fallback evidence log and resynchronize once systems recover.

## 10. Detecting and Handling SoD Conflicts

Conflicts can be caught at access provisioning, change-request creation, or periodic reviews. Automated checks include:

- Requester and approver share the same immutable user ID.
- Executor is also the approver for a privileged change.
- One identity holds both signing-key management and audit-deletion rights.
- A service account holds admin permissions beyond required audiences/resources.
- One person can create OAuth clients, assign scopes, and deploy to production alone.
- Break-glass identities used outside incidents or past expiration.
- Approval invalidated because the artifact hash changed.

Illustrative pseudo-policy:

~~~text
rule: privileged_client_scope_change
require:
  requester_authenticated: true
  resource_owner_approval: true
  security_approval: true
  artifact_hash_bound_to_approval: true
deny_if:
  requester_id == resource_owner_approver_id
  requester_id == security_approver_id
  executor_id == security_approver_id
  requested_scope not_in approved_scope_catalog
  target_environment == production and approval_expired
audit:
  record_request_approval_execution_and_readback: true
~~~

This pseudo-policy illustrates logic only; exact schemas and expressions must follow the organization's IAM/change management platform. With multiple approvers, verify independence across requester, approvers, and executor. Never compare only display names; use immutable identity IDs and evaluate account/group relationships that could introduce conflicts.

## 11. Testing Separation of Duties

SoD testing must cover both compliant flows and conflicting cases. Do not test only the approval UI; test backing APIs and pipelines to prevent bypassing via direct requests.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| SOD-01 | Requester self-approves a privileged scope request | Rejected |
| SOD-02 | Requester and approver are two independent, authorized identities | Can be approved |
| SOD-03 | Approver is not the resource owner | Rejected or routed to correct approver |
| SOD-04 | Artifact modified after approval | Approval invalidated; deployment blocked |
| SOD-05 | Executor deploys an unapproved artifact | Pipeline blocks |
| SOD-06 | One person holds both signing-key edit and audit-delete permissions | Conflict detected / dual grant blocked |
| SOD-07 | Service account requests an audience outside allowlist | STS denies |
| SOD-08 | Token exchange requests higher scope than policy allows | Excess-privilege token not issued |
| SOD-09 | Mass revocation without policy-required approval | Blocked or requires dual control |
| SOD-10 | Break-glass activated under valid conditions | Short-lived JIT granted, audited, and alerted |
| SOD-11 | Break-glass expires | Permissions automatically revoked |
| SOD-12 | Read-only auditor | Cannot edit clients, policies, keys, or audits |
| SOD-13 | Approval logs edited/deleted | Integrity control detects or blocks |
| SOD-14 | User disabled after approving but before deployment | Pipeline re-checks status/authorization per policy |

### 11.1 Checking Permission Matrices

Role-permission matrices can be reviewed systematically:

| Permission | Requester | Resource Owner | Security Approver | Operator | Auditor |
| --- | ---: | ---: | ---: | ---: | ---: |
| Submit client change | Yes | Possibly | Possibly | Not needed | No |
| Approve resource scope | Not for own request | Yes | Possibly | No | No |
| Approve security policy | No | No | Yes | No | No |
| Deploy approved change | No | No | Not by default | Yes | No |
| Manage signing keys | No | No | Per key policy | Key custodian | Read-only |
| Read audit | Scoped | Scoped | Yes | Scoped | Yes |
| Delete/alter audit | No | No | No | No | No |

This matrix is illustrative guidance. Audit read access may be granted to multiple roles as needed; audit modification/deletion must be tightly restricted with dedicated controls. Permissions may be split more granularly in production systems.

## 12. Operations and Periodic Reviews

SoD does not stop at design time. When staff switch teams, workloads are replaced, or projects end, lingering permissions create new conflicts.

Review cycles should:

- Inspect memberships of IAM, security, key custodian, and approver groups.
- Reconcile effective permissions against the SoD matrix and client/scope catalog.
- Identify unused accounts, expired JIT permissions, and unowned service accounts.
- Verify change requests, approvals, artifact hashes, deployments, and readbacks.
- Inspect break-glass usage and any missing post-hoc reviews.
- Verify audit access permissions, retention, and integrity.
- Review SoD exceptions, owners, justifications, compensating controls, and expiration dates.

Every exception needs an owner, justification, scope, expiration, and compensating controls. Exceptions must never become permanent entitlements. When personnel change roles, revoke prior approver/operator rights and confirm pending workflows no longer rely on invalid approvals.

## 13. Implementation Checklist

- [ ] Inventory sensitive actions across the token lifecycle.
- [ ] Maintain a conflicting-duties matrix and accountable roles.
- [ ] Requesters cannot self-approve privileged requests.
- [ ] Resource owners confirm audiences/scopes belonging to their APIs.
- [ ] Security/IAM approvers review high-risk changes.
- [ ] Pipelines deploy only artifacts matching exact approved hashes/versions.
- [ ] Signing-key, trust-configuration, and audit management permissions are separated.
- [ ] Workload identities are never shared with human admin accounts.
- [ ] Token exchange restricts audiences/scopes via allowlists and policies.
- [ ] Token/client revocations and emergency changes include clear audits, scopes, and owners.
- [ ] Break-glass enforces MFA, JIT, expiration, alerts, and post-hoc review.
- [ ] Auditors hold independent read-only access and cannot modify/delete evidence.
- [ ] Periodic reviews address expired SoD exceptions.
- [ ] API/pipeline tests prove approvals cannot be bypassed via direct requests.

## References

- **NIST SP 800-53 Rev. 5 — AC-5 Separation of Duties:** separation of duties control to reduce privilege abuse risks.
- **NIST SP 800-53 Rev. 5 — AC-6 Least Privilege:** restricting permissions to assigned duties.
- **NIST SP 800-53 Rev. 5 — IA-2 / IA-5:** identification, authentication, and authenticator management.
- **NIST SP 800-57:** cryptographic key management and lifecycle guidance.
- **OAuth 2.0 Security Best Current Practice (RFC 9700):** recommendations for protecting OAuth clients, tokens, and authorization flows.
- **RFC 8693 — OAuth 2.0 Token Exchange:** subject/actor tokens, audiences, and scopes in token exchange.

Separation of duties ensures privileged decisions involve independent requesters, reviewers, deployers, and evidence appropriate to the risk level. Combined with least privilege, workload identity governance, and durable auditing, organizations reduce the chance that a single account or individual can unilaterally alter the token system's trust boundaries.
