# Managing Credential Replacement and Related Disruption Risks

> **Chapter:** Security Incidents  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Focus:** Manage the lifecycle of *credential replacement/rotation* in service operations: from identifying identities, dependencies, and exposure risks to issuing, distributing, cutting over, revoking old credentials, and verifying zero unexpected disruption. This lesson places these steps inside **Incident Command, Security Incident Response, evidence preservation, user-impact mitigation, communications, blameless postmortems, and drills**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **credential, secret, identity, token, session, certificate, and private key**, alongside actions **renew, replace, rotate, reissue, revoke, disable, and expire** in context.
2. Explain why **successfully issuing a new credential** does not mean **all services use the new credential**, and **deleting an old secret in a vault** does not guarantee all old sessions, tokens, or copies are invalidated.
3. Inventory **owners, consumers, distribution paths, caches, connection pools, lifetimes, permissions, and blast radius** before making changes.
4. Choose between *planned rotation* and *emergency revocation and replacement* based on security risk, disruption potential, and remaining time.
5. Design cutovers **with or without a dual-active overlap window**; understand why *overlap* helps maintenance yet can be unsafe during suspected compromise.
6. Coordinate Security Incident Lead, IAM/PKI/Secrets Owner, SRE, application/data owners, partners, and Incident Commander when a credential spans multiple services.
7. Preserve **audit evidence**, limit old-credential scope and lifetime, and never copy secrets through incident channels.
8. Monitor **authentication failures, authorization failures, connection errors, handshake/certificate errors, request success, queue lag, data correctness**, and user outcomes post-change.
9. Set rotation completion criteria: all consumers verified, old credential neutralized per policy, and monitoring paths active.
10. Build runbooks, case studies, exercises, and drills to reduce disruptions caused by incident response actions themselves.

## 2. Opening Scenario: Disabling One Key Breaks Three Services

An automation account shares an API key to call a payment partner, run end-of-day reconciliation, and verify webhooks. Security receives evidence that the key appeared on an unauthorized system. On-call immediately deletes the key in the secret manager and creates another.

Some pods loaded the old key into memory and **do not auto-reload**. One integration uses a copy placed in a private CI runner secret. A batch job holds an already-authenticated connection/session. The provider starts rejecting requests right after the old key is disabled.

Consequences may include:

- Checkout still returns `202 Accepted`, yet callbacks fail authentication.
- Webhook retries spike and build backlogs.
- Reconciliation jobs fail, delaying financial figures.
- Server metrics show normal CPU and `Ready` pods.
- Users may retry payment, risking duplicate transactions.
- Security thinks they are done because the old key says "deleted" in one UI, without checking related tokens/credentials.

**The real problem is not simply minting a new key.** It is replacing **a distributed access capability**, protecting against ongoing risk, and confirming **every affected journey stays accurate**.

### 2.1. Three Questions That Must Not Be Merged

| Question | Typical Owner | How to Confirm |
| --- | --- | --- |
| Does the old credential still permit unauthorized access? | Security/IAM/provider owner | Validity state, sessions/tokens, access audits, and safe probes |
| Have legitimate consumers switched to the new mechanism? | SRE/application/platform owner | Version/deployment state, secret-free logs, synthetics, valid access audits |
| Have user outcomes and data recovered? | Service/data/partner owner | E2E SLIs, queues/reconciliation, correctness, support reports |

Creating a new secret is only one step in a **verifiable replacement process**.

## 3. Identity and Credential Vocabulary

### 3.1. Common Objects

| Object | Function | Risks to Understand |
| --- | --- | --- |
| **Identity/principal** | Represents a user, workload, or service in authorization | An identity may own multiple credentials/roles |
| **Password/passphrase** | Secret proving ownership of an identity | May reside in configs, clients, or user stores |
| **API key / client secret** | Key or secret for apps calling APIs | May reside in runners, apps, proxies, integrations |
| **Access token** | Time- and scope-bounded authorization proof | Revocation mechanics depend on issuer, token type, and verifier |
| **Refresh token** | Used to request new access tokens per policy | Revoking refresh tokens does not auto-invalidate live access tokens |
| **Session** | Authenticated access state on client/server | Password changes do not always terminate active sessions |
| **Private key** | Asymmetric key for signing/decryption/identity proof | Exposure may require rotating keypairs and reviewing trust scope |
| **TLS certificate** | Binds public key identity to a subject in PKI | Renewing a cert does not always rotate the private key; trust chains and reloads matter |
| **SSH key** | Key-based authentication mechanism | Must check `authorized_keys`, agents, devices, and CAs if any |
| **Database credential** | Secret/identity for DB access | Connection pools, long-lived sessions, and write permissions |
| **Workload identity** | Identity issued to pods/VMs/CI jobs via trust | Reduces long-lived secrets, yet issuers/role bindings still require governance |
| **Signing key** | Signs artifacts, tokens, webhooks, or data | Rotation can break verifiers checking older signatures |

Not every "key" is a secret. Public keys or public certificates may be non-sensitive, whereas **private keys**, tokens, and shared secrets require protection. Classify before collecting or sharing evidence.

### 3.2. Verbs That Must Be Used Precisely

- **Renew:** extend validity or reissue per product lifecycle, possibly keeping or rotating the key.
- **Rotate/replace:** transition from old credential to new credential; normally includes updating consumers and decommissioning the old one.
- **Reissue:** generate a new credential/document, potentially under a new key/config depending on the system.
- **Revoke:** make a credential/certificate/token untrusted under **issuer and verifier mechanics**.
- **Disable:** deactivate an account/key/policy in the control plane; verify enforcement and lingering sessions.
- **Expire:** end validity by time; does not guarantee instant enforcement or absence of verifier caching.
- **Re-encrypt:** change data encryption or wrapping keys; can be independent of authentication secret rotation.

**Never declare "rotated" merely because a value changed in the secret manager.** Rotation finishes when consumers switch over, old permissions are neutralized, and outcomes are verified per policy.

## 4. Safe Lifecycle of a Credential

Good design manages the full cycle:

```mermaid
flowchart LR
    A[Propose identity and needed permissions] --> B[Approve + issue credential]
    B --> C[Secure storage and distribution]
    C --> D[Consumer authenticates + audits]
    D --> E[Monitor usage, expiry, anomalies]
    E --> F{Planned or emergency rotation?}
    F -- Planned --> G[Issue new + controlled cutover]
    F -- Emergency --> H[Security triage + authorized containment]
    G --> I[Verify consumers and data]
    H --> I
    I --> J[Revoke/disable old per policy]
    J --> K[Confirm old access no longer works]
    K --> L[Close change, update inventory/runbook]
    L --> E
```

This diagram shows the target flow; **issuing new before revoking** may be unsafe when a credential is confirmed actively abused. In that case, emergency containment per playbook takes priority while operations prepares replacements and manages controlled outages.

### 4.1. "Still Valid" Has Multiple Meanings

A key can:

1. Show active status in the issuing system.
2. Exist in a vault/config still readable by apps.
3. Be cached in RAM by a consumer.
4. Have minted still-valid tokens or sessions.
5. Retain permissions via another IAM/resource policy path.
6. Appear in builds, logs, config files, backups, or snapshots.
7. Still be accepted by a third party due to unsynced configuration.

Risk evaluation requires **credential state, effective permissions, and observed behavior**; deleting one copy does not eliminate every access capability.

## 5. Pre-Replacement Inventory: Credential Dependency Graph

### 5.1. Every Credential Needs an Ownership Record

| Field | Content |
| --- | --- |
| `credential_ref` | Secret-free reference ID |
| `type` | API key, secret, private key, cert, DB password, token... |
| `issuer_or_provider` | Identity provider, cloud, vault, partner, CA |
| `principal` | Identity holding permissions |
| `owner` | Accountable team, on-call |
| `environment` | Production/staging and regions |
| `scope` | Permitted actions, resources, and conditions |
| `consumers` | Services, pods, jobs, mobile/server, partners, CI runners |
| `distribution` | Secret manager, workload identity, mounts, env vars, CI config |
| `reload_model` | Per-request read, watch/reload, startup-only, connection pool |
| `lifetime` | Issued time, expiry, rotation window, policy |
| `revocation_semantics` | How provider enforces revoke, session/token handling |
| `evidence_refs` | Source audits, log references, changes/approvals |
| `recovery_owner` | Who verifies use cases and residuals |

**Never put raw secret values into CMDBs, inventories, or incident cards.** Store only references, permissions, metadata, and links to approved management systems.

### 5.2. Mapping the Dependency Graph

```mermaid
flowchart TD
    A[Payment provider API credential] --> B[Checkout callback worker]
    A --> C[Refund service]
    A --> D[Daily reconciliation job]
    A --> E[CI release smoke test]
    B --> F[Order completion SLI]
    C --> G[Refund correctness]
    D --> H[Ledger freshness]
    E --> I[Deployment gate]
    A --> J[Current Secret Manager version]
    J --> K[Pods reading at startup]
    J --> L[Jobs reading per run]
```

One credential may serve many journeys, yet **not all** require identical permissions. Rotation incidents reveal coupling and generate action items to **split identities and enforce least privilege** once the emergency passes.

### 5.3. Distinguishing Known from Potential Consumers

- **Known consumers:** visible in deployments/IaC, logs, owner inventories.
- **Observed consumers:** present in auth audits or live requests to the provider.
- **Potential consumers:** config copies, scheduled jobs, DR environments, or external integrations that did not run inside the observation window.
- **Unknown consumers:** lacking owners, audits, or tooling coverage.

A rotation passing a one-hour test does not prove monthly batch jobs work. Verification plans must cover **real consumption cycles**, schedules, and DR scenarios.

## 6. How Do Planned Rotation and Emergency Replacement Differ in Decisions?

| Aspect | Planned Rotation | Replacement/Revocation for Suspected Incident |
| --- | --- | --- |
| **Trigger** | Expiry, compliance, secret-age reduction, provider change | Suspected exposure, unauthorized access, or untrusted permissions |
| **Starting facts** | Inventory, agreements, and maintenance windows known | Scope may be unclear; audits may be missing |
| **Speed** | Time for staging, canary, and advance notice | May require immediate containment based on severity |
| **Old–new overlap** | Often sensible if provider supports it, time-bounded | Can extend abuse window; requires Security approval |
| **Approval** | Risk-based change management | Security Incident Lead + emergency change authority if needed |
| **Evidence** | Standard audit/change logs | Adds preservation/chain of custody if investigated |
| **Rollback** | Can revert to old credential inside approved overlap | **Never** auto-revert to a suspected compromised credential |
| **Closure criteria** | Services healthy, consumers migrated, old key disabled | Plus containment checks, alternate paths/sessions, exposure scope |

### 6.1. Two Illustrative Sequences

**Planned, while old credential remains trusted:**

1. Inventory consumers, baselines, and permissions.
2. Issue new credential with minimal scope.
3. Distribute via secure channel, test one consumer.
4. Roll out in waves, monitoring app and provider.
5. Prove all consumers migrated, including scheduled batches.
6. Disable old credential per timebox/approval.
7. Verify old deny, new allow, user outcomes, and audits.

**During security incident, when old credential may be actively abused:**

1. Security assesses urgency, active privileges/activity, and cost of waiting.
2. Capture/record safely collectible evidence; engage Incident Commander and service owners.
3. Apply containment/revocation **under authority** if waiting is unsafe.
4. Issue new credential from a **trusted identity/issuer and distribution path**, narrowing permissions.
5. Distribute to consumers per recovery plan without reusing old secret copies.
6. Confirm old access fails across scope and equivalent sessions/paths.
7. Confirm SLIs, correctness, pending data, audits, and investigative scope.

Sequences vary across providers. **If emergency authority mandates revoking before a replacement is ready, temporary disruption may be an unavoidable trade-off** to protect users and data.

## 7. Incident Command Coordination: Authority and Accountability

A security-sensitive production rotation should never rely on one person deciding, swapping keys, and declaring stability without independent proof.

| Role | Responsibility |
| --- | --- |
| **Incident Commander (IC)** | Coordinates objectives, severity, cross-team decisions, cadence, and consequence ownership |
| **Security Incident Lead (SIL)** | Evaluates exposure/abuse risk, containment, scope, revocation terms, and clearance |
| **IAM/Secrets/PKI Owner** | Issuer mechanics, create/revoke, policies, sessions, distribution management, and audits |
| **SRE/Ops Lead** | Dependencies, runtime configs, rollout/reload, SLOs, failover, and monitoring |
| **Service Owner** | Verifies credential-using logic, E2E journeys, and failure handling |
| **Data/Domain Owner** | Pending transactions, correctness, replay/idempotency capability, and deadlines |
| **Forensics/Evidence Lead** | Evidence to preserve, provenance, and access history if investigated |
| **Privacy/Legal/Compliance** | Participates when risk touches regulated data/contracts/obligations |
| **Comms/Support/Partner Liaison** | Approved messaging, partner updates, and user guidance |
| **Scribe/Timeline Owner** | Logs sources, timestamps, decisions, approvers, outcomes, and unknowns |

### 7.1. Condensed Responsibility Matrix

| Decision / Step | IC | Security | IAM/PKI | SRE/Service | Data Owner |
| --- | --- | --- | --- | --- | --- |
| Assess suspected credential exposure | C | **A/R** | C | C | I |
| Inventory dependencies and SLOs | C | C | R | **A/R** | C |
| Select emergency containment | C/A coordination | **A** per policy | R/C | C | C |
| Issue new credential | I | C/A security | **R/A** per issuing rights | C | I |
| Migrate consumers and restart/reload | A/C coordination | C | C | **A/R** | C |
| Verify old key ineffective | I | **A** | **R** | C | I |
| Verify user outcomes & residuals | C | C | I | **R** | **A/R** for data |
| Allow relaxing restrictions/containment | A/C | **A** | R | C | C |
| Close incident | **A** per policy | Concurs security gates | C | Concurs service gates | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Multiple A's represent **distinct authority domains**; clarify conflict resolution before incidents happen.

### 7.2. Safety Rules

- Never post raw secrets in chat/pagers/tickets.
- Never mint permanent admin permissions just to speed up rotation.
- Never auto-roll back to a suspected compromised key.
- Never declare revocation successful solely from an admin API's HTTP 200.
- Never declare recovery while queues, ledgers, or users still have residual impacts.
- Never blame on-call engineers when system design lacks dual-key or auto-reload support; file action items instead.

## 8. Credential Replacement Record: Detailed Yet Secret-Free

```yaml
# Educational planning template; NOT a real API.
rotation_id: "SEC-ROT-2026-042"
incident_id: "SEC-2026-018"
mode: "emergency"
requested_at_utc: "2026-12-01T02:10:00Z"
credential:
  old_ref: "vault-reference://payments/provider-b/v1"
  new_ref: "vault-reference://payments/provider-b/v2"
  type: "partner_api_key"
  principal_ref: "payments-integration"
  issuer: "provider-b"
  scope: ["callback.read", "transaction.status"]
reason:
  observed: "Evidence credential appeared outside approved channels"
  suspected: "Credential may be used outside intended purpose"
  confidence: "investigation_in_progress"
dependencies:
  - "checkout-callback-worker"
  - "refund-status"
  - "daily-reconciliation"
provider_semantics_to_confirm:
  - "key_revoke_effective_time"
  - "active_session_behavior"
  - "maximum_active_keys"
decision:
  security_approver_role: "security-incident-lead"
  operations_owner_role: "payments-sre-lead"
  issuer_owner_role: "partner-integration-owner"
  revoke_before_full_migration: "decide_by_risk"
evidence_refs:
  - "restricted-evidence://SEC-2026-018/OBS-01"
validation:
  expected_denied: "old_key_cannot_authorize_test_action"
  expected_allowed: "new_key_can_authorize_test_action"
  business_outcomes: "checkout_and_refund_reconciliation"
review_at_utc: "2026-12-01T03:00:00Z"
reopen_old_credential: "prohibited_until_security_clearance"
```

All URIs in the template are **hypothetical references**, containing no real credentials. `new_ref` may be unknown when opening the record: mark `pending` and update via audits rather than inventing values.

## 9. Issuing New Credentials: Least Privilege, Trusted Path, Safe Distribution

### 9.1. Preconditions Before Issuance

- Are the issuer/IAM/PKI inside suspected compromise scope?
- Can the replacement identity be split out from shared identities?
- Can new permissions be narrowed by action/resource/tenant/environment?
- Does the issuing path enforce auditing, approval, creator authentication, and private-key protection?
- Where will secrets live, with what encryption/access controls/retention?
- Will consumers fetch via identity/secret-manager APIs or manual copying?
- Must allowlists, trust stores, certificate chains, or partners be updated?
- Are there active-credential limits, rate limits, or issuer propagation delays?

### 9.2. Minimal Distribution

Prefer organization-approved solutions such as managed secrets, workload identities, short-lived credentials, or KMS/key management. Avoid:

- Putting tokens in repositories, CI logs, Docker build args persisted in image history, or public manifests.
- Sending private keys via email/chat.
- Printing credentials in exception stack traces, metric labels, or annotations.
- Copying secrets onto personal laptops to "compare."
- Storing raw secrets directly in incident trackers/CMDBs.
- Using shared accounts where no audit distinguishes who read/edited the secret.

If a legacy system forces less secure handling, Security and owners must log **compensating controls, remediation deadlines, and accountable owners** rather than accepting it indefinitely.

### 9.3. Two Layers of Checks Are Needed

1. **Access-control check:** new credential holds only minimal permissions and fails out-of-purpose actions.
2. **Business-flow check:** under the new permissions, consumers still finish E2E journeys like checkout → callback → order confirmed, not merely "login OK."

## 10. Distribution Does Not Mean Consumers Loaded the New Version

Updating a secret in a vault does not guarantee running processes immediately switch. Common patterns:

| Consumption Pattern | Expected Behavior | Rotation Risk |
| --- | --- | --- |
| Read secret **per request** | Updates fast, subject to caches/throttling | Secret manager throttling or outages cause downtime |
| Read at **startup** | Changes only on process/pod reload or restart | Old instances keep using revoked secret |
| Sidecar/agent file sync | Secret file updates periodically | App may not watch/reopen the file |
| Env variable | Fixed for running process lifetime | Updating a Kubernetes Secret does not update env vars in running pods |
| Client pool/DB connection | Existing sessions stay open | Revoke breaks new connections while old sessions live on |
| Serverless/concurrency pool | Warm invocations/containers keep cached value | Old and new versions run concurrently for a period |
| Scheduled job | Skipped during canary window | Errors surface only at end of day/month |
| Edge/mobile application | User-controlled clients update slowly | Cannot embed long-lived server secrets in clients |
| Third-party integration | Independent validation and propagation | Provider may allow only one active key, unpredictable switchover lag |

### 10.1. Kubernetes: Two Semantics That Must Not Be Confused

- **Secrets injected as environment variables:** running containers generally do not pick up changes when the Secret object updates; controlled rollout/recreation is required.
- **Secrets mounted as volumes:** contents may update after kubelet sync delay, **yet the application must actively re-read the file**; `subPath` mounts carry specific update limitations.
- **External secrets/CSI:** behavior depends on controller/driver, secret store, caching, and configuration.

Therefore, **verify consumers actually switched referenced versions**, never assuming success from an updated Secret command.

### 10.2. Example Version-Referenced Config Without Exposing Secrets

```yaml
# Example version-referenced config containing no real keys.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-callback-worker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-callback-worker
  template:
    metadata:
      labels:
        app: checkout-callback-worker
      annotations:
        credential-version: "v2-reviewed"
    spec:
      containers:
        - name: worker
          image: registry.example.invalid/checkout-worker:approved-digest-ref
          env:
            - name: PAYMENT_API_KEY
              valueFrom:
                secretKeyRef:
                  name: payment-provider-b-current
                  key: api-key
```

**Do not deploy verbatim.** Registry names, images, and references are placeholders. Version annotations can trigger rollouts when changing the pod template, yet **do not prove** every pod holds the right secret or the issuer accepted the key. Production requires verified real image digests, rollout strategies, outcome-based readiness, namespace permissions, and end-to-end verification.

## 11. Dual-Credential Overlap: A Maintenance Tool, Not a Mandatory Rule

In planned rotation, systems may accept **old and new keys concurrently for a brief window**, letting consumers roll over gradually. Yet when the old key may be compromised, overlap widens the **abuse window**.

### 11.1. Comparing Three Strategies

| Strategy | Pros | Risks | When to Consider |
| --- | --- | --- | --- |
| **Revoke old first, then issue/switch new** | Stops old fast if revocation enforces immediately | Can cause immediate outage | Suspected active abuse where cost of waiting is high |
| **Create new, migrate consumers, then revoke old** | Easy canary, minimizes downtime | Old stays active during overlap | Scheduled rotation while old remains trusted |
| **Contain old permissions/scope, deploy new, then fully revoke** | Balances access risk and continuity | Must verify restrictions blocked the right behavior | Risk can be scoped by action/resource with Security approval |

Not every provider permits two active keys or per-key scoping. Some revoke the old key upon generating a new one; others issue concurrently yet enforce revocation separately. **Always confirm semantics and test in a safe environment beforehand.**

### 11.2. Never Turn a Grace Period Into a "Revert Right" During Exposure

A grace period aids client upgrades, yet if the old key is suspected exposed with sensitive data permissions, Security IR must decide whether overlap risk is tolerable. If not, choose immediate containment and **manage the outage as a mitigated impact**, rather than keeping an exposed key live just for clean availability KPIs.

## 12. Tokens, Sessions, and Caches: True Invalidation Timing

Common flawed assumptions:

- "Changing the password signs out all devices."
- "Revoking the refresh token instantly cancels all access tokens."
- "Deleting the API key in the vault stops the issuer from accepting it."
- "Rotating to a new private key stops verification of previously signed tokens."
- "An unexpired token (`exp`) can always be instantly revoked server-side."

Reality depends on **token type, issuer, verifier, revocation lists/introspection, session stores, caches, and TTLs**.

### 12.1. Two Common Token-Check Models

1. **Stateful/online validation:** verifier queries session/issuer or revocation state; detects revocation subject to propagation/caching.
2. **Offline/stateless validation:** verifier checks signature and claims; issued tokens can remain valid until expiry unless extra invalidation mechanisms exist.

For example, if access tokens live up to 15 minutes, a credential leaked at 09:00, and the refresh token was revoked at 09:02, **never assume all access tokens expired at 09:02**. Security must assess session/issuer semantics, token audiences, scopes, and session-cutting options per policy.

### 12.2. Multi-Level Confirmation

| Level | Question | Proof |
| --- | --- | --- |
| Issuer | Can the old credential still mint new tokens? | Issuance/refresh behavior post-revoke |
| Verifier | Is a safe probe with the old credential denied? | Effective deny in test scope |
| Session store | Were related sessions/tokens handled? | Mechanism-specific state and audits |
| Resource policy | Are alternate paths open via other roles/keys? | Effective permissions/trust graph |
| Data plane | Does suspect activity continue? | Fresh independent logs with full source coverage |
| Business flow | Does the new key keep transactions accurate/complete? | Synthetics, ledgers, domain outcomes |

If the old key cannot be safely and lawfully tested, use official status/effective-policy tools alongside audits; note limitations rather than sending destructive requests or spreading credentials.

## 13. TLS Certificates and Private Keys: Different from Swapping API Keys

TLS rotation adds **PKI trust, hostnames, expiry, chains, and reloads**.

### 13.1. Scenario Types

- **Expiring certificate:** planned renewal extends validity, though policy dictates whether the private key rotates too.
- **Suspected private key compromise:** renewing a cert on the same private key **does not fix key exposure**; rotate the key and manage trust/revocation per PKI.
- **Certificate chain/CA change:** consumers/clients may lack the root/intermediate trust.
- **Mutual TLS:** both sides may need to accept/rotate identities or trust bundles, minding rollout timing.
- **Signing certificates/keys:** may need to verify historical signatures or unexpired tokens per policy without unnecessarily breaking verification.

### 13.2. Pre-Cutover Checks

| Item | Verification Check |
| --- | --- |
| Subject/SAN | Host/service names accurate |
| Validity | `notBefore`/`notAfter` and client clocks aligned |
| Trust chain | Intermediate/root accepted by relevant clients |
| Private key | Minimal access permissions; fresh key if required, absent from logs |
| Termination points | LB, reverse proxy, ingress, service mesh, app endpoints |
| Reload | New config genuinely loaded across every replica |
| Client cohorts | Do mobile/legacy/partner cohorts hold different trust stores? |
| Revocation semantics | Specific behavior and lag of OCSP/CRL or provider mechanisms |
| Synthetic | Handshake, hostname validation, and E2E business flows |
| Audit/expiry monitoring | Cert inventory, sources, and expiry alerts working |

Never look solely at an engineer's browser loading the site: systems serve **diverse clients/regions/mTLS peers** with differing trust stores.

### 13.3. Managing Lead Time Before Expiry

A 30-day alert helps only if enough time remains for approvals, issuance/deployment, partner checks, and rollback prep. Avoid a single hardcoded lead time for all certs; size **lead time** to provider, dependencies, and change complexity.

## 14. Database Credentials: Connection Pools and In-Flight Data

Rotating a DB password or service credential can trigger:

- Old connections staying alive per server/session semantics.
- New connections failing immediately because apps cache old values.
- Pool retry loops driving up DB load.
- In-flight transactions rolling back or timing out.
- Workers erroring after writing partial side effects to external systems.
- Batch jobs missing the test window and failing hours later.

### 14.1. Cutover Plan

1. Inspect DB roles, permissions, consumers, and actual auth mechanics.
2. Assess old-credential risk (planned versus suspected compromise).
3. Check schemas and transaction semantics; never call revocation "zero-disruption" without knowing pool behavior.
4. Issue new least-privilege identity/credential via safe DB/provider practices.
5. Roll consumers in waves with real health checks, testing valid reads/writes with test data.
6. Watch login failures, connection churn, pool saturation, transaction rollbacks, and query latency.
7. Revoke old per policy and check lingering sessions/equivalent roles.
8. Reconcile pending jobs, idempotency, and data accuracy post-cutover.

**Never paste live production password-change commands into learning materials for uncontextualized execution.** Follow official runbooks tailored to the engine and topology, especially replication/failover.

## 15. CI/CD, Cloud IAM, and Workload Identity

### 15.1. When CI Tokens/Runner Credentials Are Suspected Exposed

- Pause or restrict the **affected release path** per Security decision.
- Scope how far source/build/runners/artifacts/registries/provenance are affected.
- Never mint new credentials using the **same untrusted runner** and assume safety.
- Use a controlled emergency release path if hotfixes are needed.
- Inspect every consumer of the old credential: artifact publishing, deploys, IaC, secret retrieval, signing.
- Verify new credentials are permission-scoped and running artifacts match approved sources.

### 15.2. Cloud IAM Roles and Temporary Sessions

An IAM principal can assume multiple roles or mint sessions/tokens. Restricting one access key is insufficient if:

- The principal created another key.
- Trust policies allow a related identity.
- Issued sessions remain valid under provider rules.
- Resource policies grant another access path.
- Control-plane propagation lags.

Security decisions must therefore evaluate **remaining harm capability**, not just counts of revoked keys. SRE must assess impact of permission changes on services and recovery paths.

### 15.3. Workload Identity Reduces Long-Lived Secrets, Not Responsibility

Managed/workload identities avoid baking static keys into pods/runners, yet still require:

- Managing issuer/trust configurations.
- Scoping roles, audiences, and resources.
- Auditing token issuance and usage.
- Monitoring for out-of-purpose privilege expansion.
- Rotating trusts/credentials if issuers or signing keys face risk.
- Ensuring services do not silently fall back to legacy static secrets.

These are post-incident architectural improvements, not mandatory steps during emergency mitigation.

## 16. Signing, Webhooks, and Legacy Signature Verification Windows

Webhook or message-signing setups often rely on shared secrets. A naive key swap can cause:

- Receivers rejecting valid in-transit webhooks signed with the old key.
- Provider and consumer cutting over out of sync.
- Retried events carrying mismatched signatures/formats.
- Signature middleware caching keys.
- Replay/idempotency mishandling creating duplicate events.

### 16.1. Separating Verifier and Signer Rotation

If the old secret **is not compromised**, systems may support a bounded dual-key verification window for in-transit events—subject to Security and owner architectural sign-off.

If **the secret is compromised**, continuing to accept signatures under it lets unauthorized actors forge valid-looking events. You may need to **block old signatures immediately** and handle pending events via verified reconciliation/redelivery rather than trusting old signatures for convenience.

### 16.2. Correctness Conditions

- Event IDs and idempotency semantics stay intact across rotation.
- Clear cutoffs define which pre/post timestamps follow which verification mode.
- Authoritative final-state reconciliation exists from provider/business systems.
- Never treat webhook HTTP 200 alone as proof a payment/booking completed.
- When blocking old events, assign queues/DLQs and safe retry ownership.
- Test only with approved fixtures/test events; never trigger live payments to test secrets.

## 17. Reducing Disruption Risk With Controlled Rollouts

For **planned rotation** or security-approved overlap, wave rollouts cut risk:

| Wave | Goal | Gate Before Advancing |
| --- | --- | --- |
| **W0 — Inventory/baseline** | Know consumers, lag, SLIs, logs, provider contracts | Clear owners and emergency response path |
| **W1 — Non-production** | Verify issuance, auth, permissions, and reloads | Deny/allow tests, valid synthetics |
| **W2 — Limited canary** | Shift one replica/region/test job to new key | Auth success, user outcomes, fresh audits |
| **W3 — Production expansion** | Remaining cohorts by failure domain | No error spikes, normal latency/backlog, correctness |
| **W4 — Low-frequency consumers** | Batches, scheduled jobs, DR/partner flows | Executed live or contract-verified |
| **W5 — Old decommission** | Disable old key and equivalent paths | Security sign-off, effective deny, zero legacy usage |
| **W6 — Post-change verification** | Confirm business/recovery and residuals | SLIs/SLOs, reconciliation, security audit, closure |

**In emergency compromise, W1–W4 must not delay revocation.** Security may require containment first, using waves afterward for safe, time- and risk-bounded recovery.

### 17.1. Rollout Halt Gates

Pause or narrow rollout expansion when:

- New auth failures rise on migrated consumers.
- Providers return unexplained signature/key invalid errors.
- Journey SLIs fail despite healthy HTTP gateways.
- Queue age/backlogs breach business deadlines.
- Missing audits or notifications blind observability.
- A service cannot reload credentials without data loss.
- Old principals/sessions still use the key out of scope.

Some cases call for **maintaining containment while pausing recovery rollout**—never "rolling back" to a dangerous credential.

## 18. Distinguishing Authentication, Authorization, and System Error Signals

### 18.1. Authentication Differs from Authorization

- **Authentication (401 or equivalent):** identity proof rejected; protocols/providers may use other codes.
- **Authorization (403 or equivalent):** identity recognized, yet lacks permission; never infer solely from HTTP status across all APIs.
- **Provider throttling/5xx/timeouts:** can coincide with rotation without being credential bugs.
- **TLS handshake/certificate errors:** may stem from trust chains, hostnames, key/cert pairs, client policies, or clocks.
- **Application/domain failures:** authenticated, yet business operation misses deadlines or corrupts data.

Keep `error_class`, `operation`, `provider`, `credential_version_ref` (not the secret), `environment`, and `region` at bounded cardinality for triage; avoid putting tokens, session IDs, or dynamic request IDs into metric labels.

### 18.2. Observed Signals Table

| Signal | Could Indicate | What to Cross-Check |
| --- | --- | --- |
| 401 spike post-cutover | Consumer still sending old key, issuer rejects new, clock skew | Live config versions, logs, provider audits |
| 403 spike | New permissions too narrow or resource policy/trust changed | Effective policies and valid use cases |
| TLS handshake fails | Trust chain/cert reload/hostname, client version | Synthetics across peers, SAN/chain |
| Queue lag rises | Auth issues stalling workers from finishing jobs | Brokers, callbacks, domain completion, retries |
| Global SLI green | Only small/low-traffic cohort failing | SLIs segmented by provider/version/region and sample size |
| Secret manager 200 | Secret written/read at store | Did consumers adopt new? Does issuer accept it? |
| No audit events | Zero new activity **or** broken collection pipeline | Presence, freshness, expected source coverage |
| Old key usage appears | Unmigrated consumer or ongoing suspect access | Principal, source, permissions; never expose key |

### 18.3. Illustrative PromQL: Post-Cutover Auth Failures

Suppose metric counter `outbound_requests_total{service,provider,result}` has bounded `result` values:

```promql
sum by (service, provider) (
  rate(outbound_requests_total{
    environment="production",
    result="authentication_failed"
  }[5m])
)
/
sum by (service, provider) (
  rate(outbound_requests_total{
    environment="production"
  }[5m])
)
```

Handle zero denominators, uninitialized counters, absent `authentication_failed` series, low traffic, sampling, and missing metrics. This expression only illustrates tracking **error ratios**; production alerts must pair E2E SLIs/outcomes, sample counts, and independent sources—never reading "empty series" as zero errors.

### 18.4. Illustrative PromQL: Collector Data Loss

```promql
absent_over_time(
  credential_usage_audit_heartbeat_timestamp_seconds{
    environment="production",
    source="identity-provider"
  }[10m]
)
```

If some regions still emit metrics, a broad selector returns samples and **misses one dark region**. Maintain expected inventory per source/account/region and verify freshness, completeness, and paging delivery.

## 19. Counting Consumers That Actually Switched

Do not watch only `Ready` pods. Track **verified migration coverage** against inventory:

\[
\mathrm{migration\ coverage} =
\frac{\text{inventory consumers verified using new}}
{\text{expected consumers in scope}}.
\]

Example with 20 inventory consumers:

- 16 pods/services verified running with the new credential.
- 2 scheduled batches completed successfully with new.
- 1 DR integration not yet tested.
- 1 third-party webhook consumer unconfirmed.

That yields **18/20 = 90% coverage** by inventory consumer count; it does not mean 90% of requests are safe or 10% of users fail. Those two unverified consumers may be the highest-impact paths and cannot be ignored.

### 19.1. Avoiding False Coverage

- Deployed consumers have not necessarily **authenticated successfully** with new.
- Counting replicas can double-count one logical consumer or omit batches/DR.
- Hidden consumers may sit outside inventory.
- Old keys may still run in unlogged workloads when logs are missing.
- Identical services across regions may receive config differently.

Keep **denominators and verification criteria** explicit, listing unknowns instead of rounding to 100% to close changes.

## 20. Preserving Evidence When Credential Exposure Is Suspected

A security incident may require determining:

- When the credential was created/issued, and who accessed the store?
- Did the secret appear outside approved channels?
- Which identities/roles/sessions used it?
- Which read/modify/delete actions actually succeeded?
- Could the credential mint new keys or alter audits?
- Which time windows, regions, or accounts lost logs?
- Was sensitive data accessed or integrity impacted?

### 20.1. What to Retain

| Evidence Type | What to Keep | Avoid |
| --- | --- | --- |
| Identity/issuer audit | Creation, usage, permission edits, revocation, sources, timestamps | Pasting tokens/raw secrets into incidents |
| Secret store audit | Who read/edited and referenced versions | Exporting raw secret values just to compare |
| Cloud/IAM audit | Related actions/resources/roles/trusts/sessions | Deleting roles/events before recording |
| CI/CD provenance | Commits, runners, builds, artifacts, approvals | Deleting runners before forensic evaluation |
| Application logs | Auth/permission errors, timestamps, operation classes | Logging headers with `Authorization` |
| Partner reports | Usage timestamps, safe key identifiers, revocation status | Emailing real secrets |
| Domain events | Pending/confirmed/refunded transactions and idempotency | Clearing DLQs/retry state and erasing traces |

Evidence requires provenance, timestamps, access controls, retention, and chain of custody per process. **If ongoing risk demands immediate revocation**, never stall containment waiting for complete logs; record potential losses and decision rationale.

### 20.2. Timeline Without Backdating Detection

```text
02:07Z OBSERVED:
  Secret-store audit logged credential read by unfamiliar principal.
  Data exposure not yet concluded.

02:10Z DETECTED:
  Security on-call received actionable signal; candidate opened.

02:12Z DECISION:
  SIL assessed high risk, requested emergency revocation per policy.

02:15Z ACTION:
  Issuer acknowledged command to disable old credential.

02:18Z SECURITY_CHECK:
  Checking old usage and sessions per provider mechanics;
  one audit source lagging, marked UNKNOWN.

02:25Z RECOVERY:
  Service owner rolled new credential into trusted pool.

02:40Z BUSINESS_CHECK:
  New checkouts completing; callback backlog remains.

03:05Z RECONCILED:
  Pending items cleared via idempotency, zero double charges in
  verified scope.

04:10Z RECONSTRUCTED:
  Late audit reveals earlier activity at 02:02Z.
  Updated activity estimate; did not rewrite detected_at=02:10Z.
```

These are training milestones. In practice, "Issuer acknowledged command" differs from "revocation effective," and "no observed key usage" depends on audit-source reliability.

## 21. Revocation Options During Suspected Secret Exposure

### 21.1. Decision Model

```mermaid
flowchart TD
    A[Credential suspected exposed / expiring / rotation needed] --> B{Evidence/risk of ongoing unauthorized use?}
    B -- Yes or high consequence --> C[Security IR evaluates emergency containment]
    B -- No and still trusted --> D[Planned rotation: test + canary + controlled overlap]
    C --> E{Can harmful capability be restricted effectively, fast, and verifiably?}
    E -- Yes --> F[Narrow restriction + issue/replace new]
    E -- No or uncertain --> G[Emergency revoke/disable per authority; accept service impact]
    D --> H[Migrate consumers in waves + test]
    F --> H
    G --> I[Recover from trusted identity/issuer]
    I --> J[Verify old denied + new allowed + business outcomes]
    H --> J
    J --> K{Security and service gates met?}
    K -- No --> L[Escalate / extra containment / investigate blind spots]
    L --> J
    K -- Yes --> M[Decommission old, assign investigation/residuals, close per policy]
```

**Time, overlap support, or per-session issuer revocation are not always available.** When absent, record them as **technical limitations**, never pretending such features exist.

### 21.2. When the Issuer or Secret Store Is Also Suspected Untrusted

Issuing new keys from a suspected compromised system may simply hand adversaries fresh credentials. Security/IAM must assess trust boundaries; you may need a **controlled backup issuing/approval path** with out-of-band identity verification.

Never spin up unaudited temp admin accounts or bypass key-generation source controls.

## 22. Recovery Gates: Security, Reliability, and Data

| Gate | Acceptance Condition | Owner |
| --- | --- | --- |
| **G1 — Issuer trust** | Issuing path, permissions, and audits sufficiently trusted | Security/IAM |
| **G2 — New scope** | New credential holds only needed rights, no excess privilege | IAM/Security |
| **G3 — Consumer migration** | Inventory consumers authenticated with new or owned follow-up plan | Service/SRE |
| **G4 — Old containment** | Old credentials/related sessions handled and harmful behavior blocked in scope | SIL/IAM |
| **G5 — Business availability** | E2E synthetics and SLIs/SLOs per provider/region/cohort meet criteria | SRE/Service owner |
| **G6 — Data correctness** | No missing/duplicate operations; pending and DLQs have outcomes/owners | Data/Domain owner |
| **G7 — Observability** | Audits, metrics, logs, notifications meet presence/freshness/coverage | Security/Observability |
| **G8 — Evidence and obligations** | Evidence, timeline, disclosure duties, and remaining limits managed | Forensics/Privacy/IC |
| **G9 — Residual and follow-up** | Batch/DR/low-frequency consumers, temporary access, and action items owned | IC/Service owners |

A gate may be **transitioned to long-term investigation responsibility per policy**, never deleted merely because dashboards turned green. Reopening traffic with major unknowns requires IC-logged authorized risk acceptance and compensating monitoring.

### 22.1. Distinct Timestamps

- `credential_replacement_requested_at`: when requested.
- `new_credential_issued_at`: when issuer minted the new credential.
- `new_credential_first_accepted_at`: first successful auth with new per audit.
- `consumer_migration_verified_at`: when consumer scope was proven migrated.
- `old_credential_revoked_at`: when issuer processed revocation.
- `old_credential_effectively_denied_at`: when verified scope stopped accepting old.
- `security_contained_at`: when related risk paths were controlled per Security.
- `service_impact_ended_at`: when user journeys stopped seeing new errors.
- `residual_cleared_at`: when pending items and backlogged jobs finished.
- `incident_closed_at`: closure decision per policy.

Order differs between planned and emergency rotations; never replace all of them with one `done` timestamp.

## 23. Case Study A: Exposed Payment Key While Checkout Stays Green

### 23.1. Hypothetical Background

An e-commerce platform integrates provider P. Servers return `202` on request acceptance; callbacks and reconciliation produce final outcomes. An API key able to read transaction status and verify webhooks is found in an unauthorized temporary store. All timestamps and numbers below **are hypothetical for training**.

| UTC Milestone | Signal | Decision and Verification |
| --- | --- | --- |
| **08:00** | Checkout gateway SLIs green, callback completion normal | Provider baseline |
| **08:05** | Security alerted that key appeared outside approved secret store | Suspected exposure; log reference |
| **08:07** | Usage audit shows same key making requests from unfamiliar runtime | Reinforces suspicion; check provider logs |
| **08:09** | SIL and Payments on-call ACK; IC activated | Assign roles and assess ongoing risk |
| **08:11** | Owner confirms 3 consumers and 1 end-of-day batch use key | Dependency graph not yet fully proven |
| **08:13** | SIL mandates emergency revocation due to risk without waiting for batch | Log risk/authority and potential evidence loss |
| **08:15** | Provider processes revoke; old key begins failing checks | Distinguish issuer ACK from effective deny |
| **08:17** | One callback worker sends cached old key and hits auth failures | App not yet switched; do not roll back to old |
| **08:20** | New credential issued from trusted path with narrowed scope | Keep credential out of tickets/chats |
| **08:24** | One canary worker succeeds with new; synthetic checkout completes | Auth capability + domain outcome |
| **08:30** | Remaining workers switch to new; provider status API stabilizes | Count consumer coverage and regions |
| **08:38** | Pending callbacks drop; one reconciliation batch has not run yet | Do not claim full migration yet |
| **08:55** | Pending callbacks reconciled; zero double charges in verified scope | Data integrity verified |
| **09:20** | Partner confirms old denied and zero new usage across fresh audits | Security validation noting scope limits |
| **Later** | Security reviews sessions, logs, and data impact; batch gets test owner | Ongoing investigation and residual follow-up |

### 23.2. Why Are Green Gateway SLIs Insufficient?

When APIs return 202 before completion, HTTP success does not measure **completed transactions**. A revoked key breaks callbacks while ingress looks fine. SLIs must reflect due outcomes, e.g.:

\[
\text{completion success rate} =
\frac{\text{valid transactions completed on time}}
{\text{total valid transactions due}}.
\]

Define the denominator clearly, excluding operations not yet due and accounting for idempotency. Never claim recovery solely from 2xx ingress.

### 23.3. Deliberate Trade-Off

Waiting 25 minutes for all consumers to migrate before revoking lets a suspected leaked key stay live. Revoking immediately causes brief checkout impact. **SIL and IC must explicitly document** why temporary outage is accepted, who owns pending transactions, and update cadence for support/partners.

### 23.4. Post-Incident Actions

- Split keys per consumer and scope (callback/refund/report).
- Replace long-lived keys with short-lived identities where feasible.
- Automate controlled rotation, version inventories, and canaries.
- Add completion SLIs, provider auth error alerts, and queue watermarks.
- Test recovery when revocation occurs **before all pods reload**.
- Keep secrets out of pipeline logs, staging artifacts, and temp files.
- Assign owners to low-frequency/DR batches.
- Conduct blameless postmortems focused on systems rather than individuals.

## 24. Case Study B: DB Password Swap Causes Delayed Post-Deploy Errors

### 24.1. Hypothetical Background

A company performs scheduled DB password rotation. The database allows multiple active sessions per app account; app pools hold long-lived connections. Most traffic over existing connections succeeds, keeping dashboards green initially. During scale-out, new replicas open connections with the old password and fail.

| Milestone | Observation | Lesson |
| --- | --- | --- |
| **10:00** | New DB credential issued and config store reference updated | Only issuer/store state changed so far |
| **10:05** | One replica restarted; auth with new succeeds | Narrow canary verified |
| **10:10** | Old replicas keep using pooled connections so stay healthy | Does not prove reload occurred |
| **10:20** | Old password revoked on schedule | Exposes unmigrated consumers |
| **10:28** | Autoscaler spawns replicas; DB connections fail | Testing missed scale-out |
| **10:30** | API error rate spikes in one cohort; SRE detects | Add event to timeline |
| **10:35** | SRE finds env config still references old and image did not reload properly | Fix distribution/restart policy |
| **10:42** | Rollout with new secret and connection tests complete | Never restore old unless Security permits |
| **10:50** | API SLIs and DB pool metrics stabilize; batches checked | Recovery by cohort |
| **11:10** | Hourly job succeeds; audits show zero old usage | Higher migration coverage |

This is a **planned rotation** example with no conclusion of compromise. Prevention measures: canary **new connections**, test scale-ups, verify all replicas carry right versions, perform controlled pool resets/drains, and verify scheduled jobs.

### 24.2. Safe Recovery Order

Because the old credential was not suspected compromised here, rollback **may** be an option under change policy and provider semantics. However, if Security declared the old key unsafe, never re-enable it just to cut 5xxs. Fix issuance/rollout of the new key, manage service impact, and communicate appropriately.

## 25. Case Study C: Timely Certificate Swap Breaks Legacy Clients

### 25.1. Hypothetical Background

An edge proxy installed a new TLS certificate with accurate SANs and valid dates. Desktop browsers connect cleanly; some legacy clients and partners hold older trust stores and fail handshakes.

| Observation | Possible Explanation | Verification Check |
| --- | --- | --- |
| Desktop browsers succeed | Browsers trust the new chain | Does not represent mobile/partners |
| Legacy clients fail handshake | Missing intermediate/root or TLS policy mismatch | Client cohort, trust chain, error class |
| One region still serves old cert | Rollout/cache drift across termination points | Check every LB/ingress |
| Server reports new cert active | One node config changed | Verify all live endpoints |
| Synthetic HTTP 200 | Probe uses different trust store than real clients | Multi-client approved synthetics |
| Old cert nears expiry | Must complete cutover before deadline | Owners, provider SLA, rollback guard |

The fix is not blindly **enabling weak TLS** or disabling certificate checks. Evaluate trust chains, client compatibility, upgrade paths, or rollout adjustments approved by Security/PKI.

## 26. Quantifying Impact and Risk Windows

### 26.1. Calculating Cohort Downtime

Suppose a provider handles 1,200 valid transactions per 10 minutes. During 4 minutes post-revocation, only 30% of callbacks finish on time with no fallback; steady-rate assumptions give:

\[
120\ \text{transactions/minute}\times4\text{ minutes}=480
\]

If 30% complete, roughly this many fail to complete on time in the window:

\[
480\times(1-0.30)=336.
\]

**336 is an estimate of operations missing timely completion**, not 336 lost records, double charges, or still-pending items at inspection time. Reconcile by operation ID and actual final outcomes.

### 26.2. Window Where Old Key Remains Accepted

Planned rotation example:

- New issued 09:00.
- Canary passes 09:10.
- Last consumer migrates 09:40.
- Old revocation effective 09:45.

Both new and old may be acceptable for **45 minutes** starting 09:00 assuming the issuer allows overlap from issuance; this is a **risk-management window**, not proof of 45 minutes of abuse.

In emergencies, the goal may be cutting old as early as **safely required by severity**. Never trade a "nice overlap window" against ongoing data exposure risk.

### 26.3. Time Budgeting for Rotation

Total time from decision to verification approximates:

\[
T_{\mathrm{total}} =
T_{\mathrm{approval}} + T_{\mathrm{issuance}} +
T_{\mathrm{distribution}} + T_{\mathrm{rollout}} +
T_{\mathrm{verification}}.
\]

This models **sequential steps**; parallel execution reduces linear addition. For planned rotation, start well ahead of expiry; for emergencies, risk may force skipping standard overlap/rollout to contain first, then recover.

## 27. Communicating When Credential Changes Impact Users

### 27.1. Internal IC Update Template

```text
Incident: SEC-... / INC-...
Detected at: [UTC] via [source + reference]
State:
  Security: [suspected / containment active / investigation ongoing]
  Credential: [old risk, new issued, effective revoke status]
  Service: [healthy / degraded / recovering]
  Evidence: [secured / gaps]

Observed:
- [Issuer/IdP audit, principal, action, and outcome]
- [Which consumers/regions use which credential version]
- [User-facing SLIs, callback completion, backlog]

Unknown:
- [Other credentials/sessions still active?]
- [DR/batch consumers not yet run?]
- [Which audit sources are missing?]

Decisions:
- [Approver, emergency revoke/overlap, scope, timestamps]
- [Service recovery plan, owner, and expansion gates]

Next:
- Security: [verify old deny, scope, and audits]
- SRE: [new allow, rollout, user outcomes]
- Data: [reconcile pending/duplicates]
Next update: [UTC/offset]
```

### 27.2. Customer and Partner Guidance

Updates must separate:

- **Verified impact:** e.g., delayed payment confirmations.
- **Ongoing work:** team verifying transaction outcomes and integration channels.
- **User actions:** e.g., do not re-submit pending payments before checking status.
- **Next update:** timestamp and timezone.
- **Under investigation:** never assert a data breach solely because a credential rotated.

Security, Privacy/Legal as needed, communications, and relevant owners approve security/partner wording. Never disclose secrets, internal issuer details, customer data, or uncontained vulnerabilities.

## 28. Anti-Patterns to Avoid

| Anti-Pattern | Why It Is Dangerous | Replace With |
| --- | --- | --- |
| "New key minted, so we're done" | Consumers haven't loaded it; old may stay active | Coverage, new allow, old deny, audits |
| Swap secret in vault and expect pods to auto-update | Env/startup caches do not auto-reload | Tested reload/rollout strategy |
| Broad revoke with no dependency map when time allowed assessment | Outage, broken backups, CI, and telemetry | Clear scope; emergency authority if risk demands |
| Keep suspected leaked key until all batches finish | Extends abuse capability | SIL evaluates priority revoke/containment |
| Auto-roll back to compromised old key | Reopens risk path | New/trusted identity and recovery plan |
| Give new key admin permissions "so it works" | Expands blast radius | Least privilege, owner, and policy tests |
| Paste tokens in chat/CI logs to "quick-test" | Creates extra exposure | References and approved secret delivery |
| Test only one `/health` request | Misses domain outcomes/partner callbacks | E2E synthetics, data reconciliation |
| Skip checking access/refresh tokens and sessions | Incomplete revocation | Provider-specific revocation validation |
| Skip checking legacy clients/trust chains | Localized TLS failures | Multi-client/region validation |
| Omit scheduled jobs/DR from inventory | Failures emerge days later | Low-frequency consumer plan |
| Broadly silence 401/403 post-rollout | Blinds security and outage alerts | Context-aware alerts, owner, narrow expiry |
| Treat "no audit events" as proof | Collector might be broken | Expected-source health and independent sources |
| Relax permissions to recover without approval | Reopens threat | Security clearance + change control |
| Skip logging decisions and trade-offs | Hard investigation, unclear accountability | Timeline, decision log, blameless postmortem |

## 29. Exercise: Emergency Rotation of a Shared Service Account

### 29.1. Prompt

An organization runs three production services—`checkout`, `refund`, `reporting`—sharing partner credential `integrations-prod`. At 13:00 UTC:

| ID | Evidence | Limitations |
| --- | --- | --- |
| **A** | Secret-store audit: credential read by principal lacking change ticket | Could be an unlogged emergency job |
| **B** | Provider audit: old key sent requests from out-of-inventory runtime | Unauthorized actor not yet confirmed |
| **C** | Checkout gateway 2xx normal, yet callback completion down 8% | Domain impact needing verification |
| **D** | Refund job runs only every 4 hours, next at 15:00 | Cannot prove completion inside 10-min canary |
| **E** | Reporting batch of 600 records pending, deadline 13:30 | Immediate revocation risks delay |
| **F** | Provider allows 2 active API keys, yet revocation effect on live sessions is unconfirmed | Semantics remain unknown |
| **G** | SRE confirms 6/8 replicas read secrets at startup | Two other consumers have separate reload behavior |
| **H** | Region-b audit collector lags 12 minutes | Cannot conclude zero new usage from empty logs |
| **I** | Security on-call alerted 13:00, SRE ACK 13:03, IC declared 13:06 | Timestamps must stay distinct |

Security Incident Lead assesses likely ongoing secret exposure risk. Two proposals emerge:

- **A:** Keep old active for 30 minutes so all consumers migrate.
- **B:** Revoke immediately under emergency policy, accept service impact, and recover via new/trusted identity.

**Exercise Tasks:**

1. List observed, suspected, unknown, and evidence-backed user/data impacts.
2. Draw the dependency graph or consumer table, including low-frequency batches and lagging audit regions.
3. State conditions that disqualify A or prioritize B.
4. Build an authorized sequence for issuing new, distributing, reloading, and testing.
5. Write `old denied`, `new allowed`, token/session, and equivalent trust-path tests.
6. Define recovery gates for callbacks, refunds, reporting, and pending data.
7. Estimate operations at risk if callback completion drops 8% at 500 ops/10 min over 20 minutes under steady rate.
8. Explain how to capture evidence without dangerously delaying containment.
9. Draft a 90-second handoff for IC.
10. Propose at least four action items and one tabletop drill.

### 29.2. Suggested Solutions

**Question 1:** A and B are suspicious audit events; C is likely ongoing domain impact beyond availability. D–H are dependencies/unknowns: unrun refund batch, unverified provider session semantics, startup caches, `region-b` collector lag. Full key compromise or data exfiltration is unconfirmed, yet risk warrants urgent security triage.

**Question 2:** Consumer table includes checkout callback workers (all replicas/regions), refund scheduled job, reporting batch, and CI/DR tests if inventory lists them. Each row tracks version, reload model, auth test, business outcome, owner, deadline, and confirmed/unknown status.

**Question 3:** If the old key may be actively abused to read/modify data, **a 30-minute overlap may be impermissible**. SIL may select B immediately per policy despite disruption. Consider A only if Security verifies waiting risk is acceptable and the provider supports bounded overlap—never solely for SLO targets.

**Question 4:** IC coordinates; SIL approves containment; IAM/partner owner mints new key via trusted path; SRE rolls new reference across apps per reload model; service/data owners check callbacks/refunds/reporting. Under B, execute authorized revocation before/concurrently with recovery, banning rollback to old.

**Question 5:** Check revoke status, run permitted auth probes in test/fixture environments, monitor provider audits; check cached tokens, sessions, and equivalent keys/roles. Old key fails safely, new key executes minimal valid actions; audits remain fresh across regions.

**Question 6:** E2E checkout completion and zero duplicates; refund correctness post-scheduled run or controlled test; reporting cutoff, pending jobs, and deadline; SLIs/queues, audit health, security gates. If refund cannot test until schedule, log owner and verification terms per policy rather than claiming 100% migration.

**Question 7:** 500 ops/10 min equals 50/min. Over 20 minutes, 1,000 eligible ops under steady rate; 8% missing timely completion ≈ **80 operations**. Do not assume 80 lost payments or double charges; reconcile actual outcomes.

**Question 8:** Capture references and issuer audits, secret read logs, principals, timestamps, actions, sources, and provider statements per playbook; store originals/metadata with access controls. Under high ongoing risk, never delay revocation for full forensics; record evidence gaps.

**Question 9 — Sample Handoff:**

```text
Incident candidate: integrations-prod credential suspected exposure.
Detected 13:00Z via security alert; Ops ACK 13:03Z, IC 13:06Z.
Observed: out-of-change secret-store read; provider usage from unfamiliar
runtime; checkout callback completion dropped in cohort needing check.
Unknown: actor, session revocation semantics, region-b audit delay,
scheduled refund job, and full consumer list.
Security decision: SIL approving/approved containment per policy.
Ops plan: new least-privilege credential; rollout per reload semantics;
no rollback to suspected compromised old key.
Verification: old effectively denied; new allowed; payment/refund/report
outcomes, pending/duplicates, and audit coverage.
Next update: [UTC, owner].
```

**Question 10:** Split keys per consumer, automate inventory/version/reload tracking, support emergency revoke/clean recovery, monitor domain completion, verify audit freshness, test low-frequency jobs, and drill pending callbacks when revocation happens earlier than planned.

### 29.3. Exercise Evaluation Rubric

| Dimension | Needs Improvement | Meets Expectations |
| --- | --- | --- |
| Security priority | Keep old just to avoid outage | Weighs exposure risk, issuer/session mechanics, and policy |
| Ownership | One engineer runs every step | Clear SIL/IC/IAM/SRE/Data owner authorities |
| Consumers | Sees only running pods | Covers batches/DR/partners and unknowns |
| Effectiveness | Checks only secret store edit | Old deny, new allow, tokens/sessions, audits |
| Correctness | Checks only HTTP 2xx gateway | Domain completion, idempotency, reconciliation |
| Evidence | Pastes key in chat or wipes audit | References, provenance, preservation per playbook |
| Recovery | Auto-rolls back old key | Trusted credential, least privilege, security clearance |
| Communication | Claims breach or safety without data | Observed/suspected/unknown, update cadence |

## 30. Runbook: Controlled Credential Replacement and Disruption Response

```text
TRIGGER
- Key/token/secret/cert suspected exposed, abused, or nearing expiry.
- Security IR requires revoke/rotate where production has dependencies.
- Auth failures/handshake errors spike after credential swap.
- Shared credential spans multiple services/partners.

INTAKE
1. Log source, UTC event/received/detected_at, actor/action/resource.
2. Classify planned vs emergency; observed/suspected/unknown.
3. Identify owner, issuer, principal, scope, and consumers.
4. Check audit health and evidence to preserve per playbook.
5. Page SIL/IC/IAM/SRE/Data/Partner as appropriate.

ASSESS
6. Is risky behavior ongoing? What is the cost of delaying revocation?
7. How does the provider handle revoke, overlap, and active sessions?
8. Inventory: pods, jobs, DB pools, CI, DR, regional/legacy clients.
9. SLIs, E2E completion, batch deadlines, queues, and correctness?
10. Do trusted issuer/distribution paths and safe rollback exist?

DECIDE
11. Security approves revoke/containment/overlap by risk level.
12. IC aligns goals, accountability, cadence, and trade-offs.
13. IAM/PKI owner issues new credential with least privilege.
14. Ops defines rollout/reload plan and valid tests.
15. If urgent: early containment per authority, accept impact.

EXECUTE
16. Never send raw secrets in tickets/chats/CI logs.
17. Swap references through approved secrets system.
18. Update consumers per true reload model; canary if safe.
19. Verify issuer accepts new, auth succeeds, business flows pass.
20. Revoke old per Security decision; never resurrect compromised keys.

VERIFY
21. Verify old effectively denied, plus related sessions/tokens and trusts.
22. Audit consumer coverage including low-frequency, partner, and DR.
23. Monitor 401/403, TLS errors, latency, SLIs, synthetics, and queues.
24. Reconcile pending/duplicate/missing business operations.
25. Confirm logs, audit source coverage, and notifications remain intact.
26. Record issuer/revoke/effective denial/user recovery milestones separately.

CLOSE / LEARN
27. SIL confirms containment; Service/Data confirm recovery.
28. Residuals owned; risk acceptance/legal handled per policy.
29. Update inventories, expiry alerts, runbooks, and change records.
30. Blameless postmortem; drill emergency revoke and batches/DR.
```

## 31. Operational Readiness Checklist

- [ ] Credential inventory tracks principal, issuer, owner, scope, environment, and consumers.
- [ ] List exists for low-frequency consumers, scheduled jobs, DR, and external partners.
- [ ] Secret/token/cert types, expiries, and provider-specific revocation semantics documented.
- [ ] Issuance, usage, secret reads, sessions, and revocation audits have full coverage.
- [ ] Escalation paths cover Security IR/IC/SRE/IAM/PKI/Service/Data with backups.
- [ ] Clear planned/emergency approval paths avoid dangerous containment delays.
- [ ] Safe planned-rotation overlap distinguished from emergency exposure risk.
- [ ] Trusted issuer/distribution paths ready for minting new credentials.
- [ ] New credentials enforce least privilege; avoid shared unbounded admin keys.
- [ ] No real secrets in source code, chats, tickets, metrics, logs, or Docker layers.
- [ ] Reload behavior mapped for every consumer (startup, per-request, cache, sidecar, volume).
- [ ] Tested reload/rollout, scale-out, pool reconnect, and consumer adoption.
- [ ] Handling defined for sessions, access/refresh tokens, and equivalent roles/trusts.
- [ ] For TLS: SAN/chain/private key, multi-termination-point reload, and client cohorts tested.
- [ ] For DB: connection pools, transactions, batches, and failover tested.
- [ ] For webhooks/payments: idempotency, reconciliation, and safe cutoffs defined.
- [ ] Non-destructive **old denied + new allowed** verification tests exist.
- [ ] E2E SLIs tracked per provider/region/cohort, not just 2xx gateways.
- [ ] Monitoring tracks 401/403/handshake failures, queue lag, and business completion.
- [ ] Audit health/expected inventory and fallback checks exist for telemetry loss.
- [ ] Recovery gates span security, consumer coverage, correctness, observability, and residuals.
- [ ] Never auto-roll back to a suspected compromised credential on service errors.
- [ ] Drilled early revocation, version skew across pods, and unrun batches.
- [ ] Change/incident timeline logs approver, issuer, effective time, impact, and outcome.
- [ ] Postmortem action items carry owners, deadlines, and acceptance tests.

## 32. Key Takeaways

**Replacing credentials means replacing a distributed access capability used across systems, not merely swapping a secret string in storage.** Before deciding, map identities, permissions, sessions, consumers, reload mechanics, dependencies, and business consequences. In planned rotation, phased cutovers with approved overlap windows work well; during suspected exposure, keeping the old key alive may be unacceptable and **Security IR may require immediate revocation**, even at the cost of temporary disruption. Incident Command aligns accountability; IAM/PKI governs issuers and permission state; SRE/Service Owners verify live consumer adoption; Data Owners reconcile incomplete operations; Forensics preserves evidence. Finish only when **old credentials can no longer cause harm in verified scope, new credentials hold least privilege, consumers and user journeys work accurately, audits remain trustworthy, and residual impacts have owners**. Through blameless postmortems and drills, organizations strengthen both security and operational continuity.
