# Defense in Depth – Multi-Layered Defense Architecture and Verification

## Learning Objectives

After this lesson, you will be able to:

- Explain **defense in depth** and distinguish it from merely adding more security products or duplicating the same control.
- Build a protection architecture grounded in **assets, security objectives, threat scenarios, trust boundaries, and attack paths**.
- Allocate controls across layers: governance, supply chain, identity, network, application, data, runtime, detection/response, and recovery.
- Evaluate **independence, coverage, common-cause failure, bypass paths, and blast radius** across layers.
- Design a multi-tenant Java/Spring Boot architecture with an API gateway, service identity, database, queue, object storage, and cloud IAM.
- Translate the architecture into **security requirements, control mappings, positive/negative tests, runtime evidence, and audit findings**.
- Evaluate overall effectiveness through the chain **risk → objective → architecture → control → test → evidence → remediation/retest**, maintaining assurance as the system evolves.

## 1. What is Defense in Depth?

**Defense in depth** is a security design approach that arranges **multiple control layers with complementary roles** to reduce the likelihood that a single failure leads to a severe incident. If one layer is bypassed, the next layer can still prevent unauthorized actions, limit the scope of damage, detect behavior, or support recovery.

For example, a financial API does not rely solely on a firewall. The architecture may combine:

- Allowing deployments only from a controlled pipeline.
- Authenticating user and workload identities.
- Restricting network connectivity to the API and database.
- Enforcing authorization by **actor, action, resource, and tenant** in the application.
- Granting least-privilege database and object storage permissions.
- Encrypting data in transit and at rest as required.
- Auditing sensitive actions and detecting anomalous access.
- Maintaining containment, credential revocation, recovery, and investigation procedures.

If an attacker bypasses the network layer, application authorization and IAM permissions must still limit reachable data. If a credential is stolen, detection and revocation must reduce exposure time. If production is damaged, backup/restore and recovery plans mitigate the consequences.

In the **SECURITY_SECURITY_ASSURANCE** module, defense in depth is **an architectural decision that must be proven with evidence**. Drawing boxes labeled with security tools on a diagram is not enough; you must state which layer handles which scenario, what each layer depends on, how failure of one layer is tested, and what limitations remain.

### An operational definition

A sound defense-in-depth design answers:

1. **What needs protection?** Assets, data, identities, services, and business operations.
2. **Who or what can cause harm?** External actors, insiders, compromised workloads, misconfigurations, vendors, pipelines, or operational failures.
3. **Where are control layers placed?** Along trust boundaries and action paths.
4. **If the first layer fails, what continues to protect?** Which independent layer prevents or limits impact?
5. **How do we know the layer still works?** Tests, telemetry, reviews, evidence, and drift checks.
6. **What happens if multiple layers fail together?** Detection, response, containment, recovery, and residual-risk decisions.

**Defense in depth does not mean “the more tools, the safer.”** A firewall, WAF, and network ACL might all rely on the same flawed rule set or be modifiable by a single admin account. Overlapping controls with a shared failure point do not provide independent protection layers.

## 2. From Threat Scenario to Multi-Layered Architecture

Do not start with a product list. Start with a concrete **risk scenario**.

Example: a tenant A user accesses tenant B’s financial report.

- **Asset:** reports, transaction data, and customer identities.
- **Actor:** a tenant A user or an attacker hijacking that user’s session.
- **Entry point:** public API, export endpoint, queue job, or file download URL.
- **Weakness:** the API only checks that the user is logged in; it does not verify permissions on the specific report.
- **Attack path:** swap report ID → API returns tenant B data → worker generates file → object storage provides download URL.
- **Impact:** data disclosure, breach of protection obligations, and loss of customer trust.
- **Control objectives:** prevent cross-tenant access, limit worker permissions, restrict file downloads, detect anomalous activity, and enable investigation.

Only then select control layers:

| Layer | Question for the scenario | Example control |
| --- | --- | --- |
| Identity | Who is the caller; are the token/session trustworthy? | OIDC, risk-based MFA, workload identity |
| Network | Which call paths are allowed to exist? | Ingress policy, private service path, egress controls |
| Application | Does the actor have permission for this specific report? | Object-level authorization, tenant ownership |
| Data/storage | Which resources may the worker read/write? | Scoped IAM, bucket policy, object isolation |
| Runtime | Is abnormal export activity detected? | Rate/volume detection, audit events |
| Response/recovery | If data was exposed, how is it contained and handled? | Token revocation, containment, incident response, recovery |

### Threat models should show attack paths, not just components

~~~mermaid
flowchart TD
    A["Attacker hijacks tenant A user session"] --> B["Public API / Gateway"]
    B --> C["API only checks authenticated"]
    C --> D["Missing object-level / tenant authorization"]
    D --> E["Export job is created"]
    E --> F["Worker has overly broad storage permissions"]
    F --> G["Tenant B file is generated"]
    G --> H["Download URL / object storage"]
    H --> I["Data is disclosed"]
    C -. "Detection?" .-> J["Security monitoring"]
    F -. "Scoped IAM?" .-> K["Data boundary"]
~~~

The diagram shows two layers that can block the attack path **before impact occurs**: authorization at the API and IAM/resource policy at the worker/storage. Monitoring can detect it, but alerting only after the file has been downloaded is a **detective** layer, not a substitute for preventive controls.

## 3. Common Defense Layers

There is no single fixed layer diagram for every architecture. The following layers serve as a reference framework for organizing controls by objective and trust boundary.

### 3.1. Governance, risk, and security requirements

The governance layer sets **objectives, accountability, and acceptance criteria**:
- Security policies, architecture principles, and control standards.
- Asset/data inventory, classification, and risk assessment.
- Threat modeling and security reviews prior to material changes.
- Clear risk owner, control owner, approver, and independent assessor where required.
- Exceptions with scope, rationale, expiry, compensating controls, and residual risk.
- Assurance plan: which controls need testing, where evidence resides, cadence/triggers, and PASS/FAIL criteria.

If policies exist only in documents and are never translated into requirements, CI gates, runtime configurations, or review activities, the governance layer **has not demonstrated operating effectiveness**.

### 3.2. Supply chain and build/deployment

Protecting software provenance before workloads enter production:
- Source control, branch protection, and code review.
- Dependency/SCA, SAST, secret scanning, and artifact checks.
- Build provenance, artifact digests, and signing/verification processes where applied.
- Separating build, approval, and deploy permissions; restricting runners with production privileges.
- IaC/config reviews, policy-as-code, and admission controls.
- Image/runtime configuration checks and drift detection.

An application with strong authorization can still be undermined if deployed from a tampered artifact or compromised pipeline. Conversely, a signed image does not prove the application authorizes requests correctly.

### 3.3. Identity and access control

Controlling who may initiate actions:
- User authentication, session lifecycle, and MFA per risk/policy.
- Service/workload identity, mTLS/OIDC, issuer/audience validation.
- Least privilege, role/attribute/resource policies, and separation of duties.
- Time-bounded, audited JIT/break-glass access.
- Joiner–mover–leaver processes, access reviews, credential rotation/revocation.
- Never trusting self-asserted identity/role/tenant headers from clients.

Strong identity is foundational, yet **authenticated ≠ authorized**. A validly logged-in user must still be prevented from reading another tenant’s report.

### 3.4. Network and communication

Restricting traffic paths and peers:
- Ingress/egress policies, firewalls/security groups, segmentation.
- TLS/mTLS and peer certificate/hostname verification.
- Private endpoints, service mesh policies, and management-plane protection.
- Inventory of DNS, proxies, routes, direct IPs, and bypass paths.
- Rate limiting and network abuse controls aligned with the threat model.
- Governing egress to vendors and metadata services.

Network segmentation reduces reachable paths, yet cannot replace application authorization or resource IAM. If a legitimate workload is compromised, it can still abuse any network and data permissions granted to it.

### 3.5. Application and API

Controlling business actions:
- Input validation, schema constraints, and safe parsing.
- Authentication and authorization by resource/action/tenant.
- Server-side business rules, workflow approvals, and SoD.
- CSRF/CORS/session protections matched to client type.
- Rate limits, anti-automation, idempotency, and replay controls where appropriate.
- Secure error handling, output encoding, and avoiding information leakage.
- Secure defaults, deny-by-default, and negative-path testing.

A WAF may block some malicious requests, but it does not fully understand **who owns a specific report**. Object-level authorization must reside where sufficient business context exists.

### 3.6. Data and cryptography

Protecting data across all states:
- Data minimization and purpose limitation.
- Encryption in transit/at rest and key lifecycle.
- Field-level protection, tokenization/pseudonymization where appropriate.
- Database authorization, row/tenant scoping, and storage policies.
- Retention, deletion, backup/restore, and copy inventory.
- Data export/download controls, signed URL TTLs, and auditing.

Encryption does not fix overly broad read permissions; access controls do not strip excess data from logs; encrypted backups still require separate permissions and lifecycles.

### 3.7. Runtime, detection, and observability

Detecting when preventive controls are insufficient:
- Audit events for sensitive operations.
- Runtime telemetry, EDR, container, and cloud activity monitoring.
- Detection rules for anomalous behavior, privilege escalation, and data exfiltration.
- Alert routing, on-call, health monitoring, and synthetic tests.
- Log pipeline integrity/coverage; alerting when sources stop reporting.
- Incident response, evidence preservation, and containment.

**No alerts does not mean no incidents.** The detector might not receive events, a rule may be disabled, or a log source may have gone silent. Test the entire detection path from source to recipient.

### 3.8. Resilience, recovery, and continuity

Limiting damage and recovering when prevention/detection fail:
- Backups with separate privileges, immutability, or tamper/deletion protections per risk.
- Restore testing, RTO/RPO, and DR exercises.
- Redundancy, failover, and capacity management.
- Incident playbooks, credential/key rotation, and isolation.
- Data integrity checks and post-restore reconciliation.
- Lessons learned, remediation, and retesting.

Green backup jobs do not prove data can be restored properly; run restore tests and verify the application and data afterward.

## 4. What attributes make a layer effective?

A control adds value only if it **addresses an identified risk**, is operable, and can be evidenced.

| Attribute | Evaluation question | Example |
| --- | --- | --- |
| **Coverage** | Which assets, endpoints, actors, regions, and modes does the control cover? | All export routes and workers are inventoried |
| **Effectiveness** | Does the control prevent/detect the action in the scenario? | Tenant B is denied at API and storage |
| **Independence** | Does it share an identity, policy, admin, or data source with another layer? | Database deny policy is independent of UI roles |
| **Failure behavior** | When the control is unavailable, does the system fail open or fail closed? | Unverifiable tokens deny sensitive APIs |
| **Bypass resistance** | Are there direct routes, alternate ports, legacy APIs, or other service accounts? | Backend cannot be reached directly via IP |
| **Observability** | Can we tell if the control is disabled, failing, or missing coverage? | Alert when policy agent falls out of sync |
| **Recoverability** | Can the control be restored after compromise or outage? | Rotate credentials, restore policy, and retest |
| **Evidence quality** | Is evidence bound to exact version, environment, scope, and time? | Runtime snapshot + negative test + deployment ID |
| **Ownership** | Who maintains it, reviews it, and accepts residual risk? | Clear control owner and risk owner |

### Independence does not mean zero shared infrastructure

A system may share an IdP, logging platform, or cloud control plane; that does not automatically invalidate the architecture. However, you must identify **common-cause failures**: if a single admin account can alter the IdP, disable monitoring, and change IAM policies, three layers can collapse simultaneously.

Key questions:
- Does the second layer verify from an independent source?
- Are permissions to modify a control separated from permissions to use it?
- Can changes to the control plane be detected?
- Is there a plan when the IdP, CA, KMS, or SIEM is unavailable or compromised?
- Are backups/evidence inside the same administrative domain where an attacker can delete them?

## 5. Defense in Depth and Related Concepts

| Concept | Focus | Relationship |
| --- | --- | --- |
| **Defense in depth** | Multiple complementary control layers along attack paths | Overall architectural organization |
| **Least privilege** | Reducing each principal’s privileges to what is needed | Limits damage when an identity is compromised |
| **Zero Trust** | Not trusting implicitly by network location; verifying via context/policy | Can serve as a design principle for identity/network/app layers |
| **Network segmentation** | Partitioning zones and restricting connections | One layer within defense in depth |
| **Fail-safe defaults** | Defaulting to deny when conditions are unmet | Property of individual controls |
| **Separation of duties** | Splitting potentially conflicting permissions | Reduces concentrated abuse or error risk |
| **Resilience** | Sustaining/recovering service before and after incidents | Complements recovery/continuity layers |
| **Security monitoring** | Observing and detecting behavior | Detective layer, not a replacement for prevention |
| **Redundancy** | Having multiple instances or fallback paths | Increases availability, does not automatically create security independence |

**Multiple layers do not automatically equal Zero Trust**, and Zero Trust is not a product. Both mindsets can be applied together: verify identity/context at each boundary and arrange complementary controls to limit impact when an authentication or authorization decision fails.

## 6. Multi-Layered Architecture Design for Multi-Tenant Java/Spring Boot

### 6.1. Illustrative architecture

A financial reporting platform consists of browser clients, an API gateway, Spring Boot services, a queue, a worker, PostgreSQL, object storage, and a SIEM.

~~~mermaid
flowchart TB
    subgraph Edge["Edge / public layer"]
      CLIENT["Browser / Mobile"]
      WAF["WAF / Rate limit"]
      GW["API Gateway / OIDC"]
      CLIENT --> WAF --> GW
    end
    subgraph App["Application layer"]
      API["Spring Boot report-api"]
      POLICY["Authorization / Tenant policy"]
      JOB["Job service"]
      GW --> API
      API --> POLICY
      POLICY --> JOB
    end
    subgraph Async["Asynchronous layer"]
      Q["Message Broker"]
      WORKER["export-worker"]
      JOB --> Q --> WORKER
    end
    subgraph Data["Data layer"]
      DB[("PostgreSQL")]
      STORE[("Object Storage")]
      WORKER --> DB
      WORKER --> STORE
      API --> DB
    end
    subgraph Platform["Platform and operations layer"]
      IAM["IAM / Workload identity"]
      KMS["KMS / Key management"]
      OBS["Logs / Detection / SIEM"]
      BACKUP[("Backup / DR")]
    end
    IAM -. "Principal / policy" .-> API
    IAM -. "Principal / policy" .-> WORKER
    KMS -. "Key policy" .-> DB
    KMS -. "Key policy" .-> STORE
    DB --> BACKUP
    STORE --> BACKUP
    API --> OBS
    WORKER --> OBS
    GW --> OBS
~~~

The diagram depicts a logical architecture. During implementation, separately document **trust boundaries**, TLS termination points, secret/token flows, administrative privileges, and data flows; dashed lines are not evidence of correct configuration.

### 6.2. Seven layers addressing cross-tenant scenarios

| Layer | Control | What if the previous layer fails? |
| --- | --- | --- |
| Edge | WAF/rate limiting, blocking unnecessary routes | Malicious requests reach the API but still face authentication/authorization |
| Identity | OIDC token validation, session protection, workload identity | A compromised user remains bounded by object policies and data scope |
| Network | Gateway-only ingress, private service paths, egress restrictions | Direct paths are hard to reach; reaching the app still requires permission checks |
| Application | Resource/tenant authorization, job ownership, DTO allowlist | If role mapping has a flaw, data/IAM scope still limits blast radius |
| Data | DB row/tenant scoping, scoped IAM, bucket policy | A compromised worker cannot read every bucket |
| Detection | Export auditing, volume anomalies, source health | Actions slipping past preventive controls can be detected |
| Response/recovery | Revoke tokens, disable jobs, isolate worker, investigate, restore | Reduces exposure window/damage and supports post-incident remediation |

Note: the WAF layer provides no guarantee if an attacker uses valid API calls. Data policies cannot replace business authorization; they act as an added boundary at the data layer. Monitoring cannot stop data already downloaded before an alert fires, so detection and response latency must be measured.

### 6.3. Threat model by asset and principal

| Principal | Resource | Allowed actions | Actions that must be denied |
| --- | --- | --- | --- |
| Customer tenant A | Reports belonging to tenant A | Read/export per role | Read/export tenant B reports |
| Support agent | Assigned cases | View fields needed for the case | Export entire customer database |
| report-api workload | Job API, scoped database | Create authorized jobs, read needed metadata | Create jobs for unauthorized tenants |
| export-worker | Queue jobs, assigned bucket prefix | Generate files for verified jobs | Read out-of-scope buckets or tenants |
| CI runner | Registry/build/test | Build and publish artifacts per policy | Modify production IAM/trust without approval |
| Break-glass operator | Scoped emergency resources | Act under incident approval | Use standing privileges without audit |

This table must be turned into **IAM/application policies and tests**, not left solely in architecture documentation.

## 7. Every Layer Needs Measurable Security Requirements

A statement like “has multiple security layers” cannot be audited. Define requirements bound to actions, scope, and expected results.

| Requirement ID | Illustrative requirement | Layer | Evidence/verification |
| --- | --- | --- | --- |
| **DID-REQ-01** | All sensitive public routes require verified identity per policy | Edge/Identity | Route inventory, invalid-token tests |
| **DID-REQ-02** | Every data operation verifies resource ownership and tenant server-side | Application | Cross-tenant negative tests |
| **DID-REQ-03** | Backends cannot be accessed directly via routes outside approved boundaries | Network | Direct-IP/alternate-port tests |
| **DID-REQ-04** | Services/workloads hold IAM permissions only for needed actions/resources | Identity/Data | Effective permission snapshots, deny tests |
| **DID-REQ-05** | CI/build identities cannot self-grant production privileges outside workflow | Supply chain | CI IAM tests, approval/audit records |
| **DID-REQ-06** | Sensitive traffic is protected across in-scope hops | Network/Data | TLS/mTLS handshake and wrong-cert tests |
| **DID-REQ-07** | Data exports produce only authorized populations and columns | Application/Data | Export contract + object scope tests |
| **DID-REQ-08** | Security events are logged and detected; source loss triggers alerts | Detection | Synthetic event and collector health tests |
| **DID-REQ-09** | Backups/restores are verified and privileged separately from production where needed | Recovery | Restore exercises, access reviews |
| **DID-REQ-10** | Exceptions have owner, rationale, expiry, compensating controls, and reviews | Governance | Exception register, expiry alerts |
| **DID-REQ-11** | Changes to trust boundaries, identity, data flows, or controls trigger reviews | Governance/CI | PRs, threat-model updates, retests |
| **DID-REQ-12** | Evidence is bound to exact build, config, runtime, scope, and timestamp | Assurance | Evidence register, deployment and reviewer refs |

These IDs are **illustrative for this lesson**, not control IDs from an external standard. Organizations must map them to the frameworks/standards and versions they actually adopt.

## 8. Coverage Map: Which Layer Protects Which Asset?

Defense in depth is not just listing layers. You must know which controls protect each asset or attack path and where gaps remain.

| Asset / objective | Preventive controls | Detective controls | Recovery / corrective controls |
| --- | --- | --- | --- |
| User identity/session | OIDC/MFA/session policy | Login anomalies, session misuse alerts | Revoke sessions, reset credentials, investigate |
| Report/customer data | Object authZ, DB scope, encryption, export policy | Unusual reads/downloads, audit trail | Restrict access, incident response, data recovery |
| Workload identity | Short-lived credentials, issuer trust, IAM least privilege | Token/role change monitoring | Rotate/revoke identity, redeploy workload |
| CI/CD pipeline | Branch protection, build/deploy separation, artifact checks | Change/audit events, anomalous deploys | Disable runner/token, rollback, rebuild trusted artifact |
| Network/service path | Segmentation, TLS/mTLS, gateway policy | Flow monitoring, config drift | Isolate segment, restore trusted route/config |
| Keys/secrets | KMS/secret manager, access separation | Key use anomalies, expiry alerts | Rotate/revoke, re-encrypt where needed |
| Logs/evidence | Append/access controls, source integrity | Pipeline health, deletion/tamper alerts | Restore evidence copy, incident investigation |
| Backup/DR | Separate credentials, immutable/isolated copies where appropriate | Backup/restore monitoring | Restore test, reconcile, rotate secrets |

An asset can have many controls and still suffer a **single point of failure**. For instance, if data, logs, and backups all reside in the same cloud account under one admin role, an attacker holding that admin privilege can read data, delete logs, and wipe backups. Evaluate administrative domains and privilege separation, not merely the layer count.

## 9. Checking Independence and Common-Cause Failure

### 9.1. Example of three layers, one failure point

An organization deploys:
- A WAF rule blocking dangerous requests.
- An API gateway policy blocking the same request class.
- An application filter blocking the same request class.

However, all three policies are updated by **one pipeline sharing an admin credential**, with no independent review. If the pipeline is compromised or the credential leaks, an attacker can modify all three layers. There are three controls, but only one failure domain.

### 9.2. Dependency matrix

| Shared component | Affected layers | Question to verify |
| --- | --- | --- |
| IdP/issuer | User auth, workload auth, admin access | If the issuer is compromised or down, which layers still protect? |
| Cloud admin role | Network, IAM, KMS, storage, logging | Are change privileges separated from usage privileges? |
| CI/CD signing/deploy key | Artifacts, deployments, policy rollouts | Who can build, sign, and deploy? |
| DNS/PKI/CA | TLS, service identity, egress | How many workloads are affected by root/issuer compromise? |
| Log pipeline | Detection, audit, incident evidence | Is source loss detected independently? |
| Backup account | Recovery, evidence preservation | Can a production admin delete backup copies too? |
| Shared secrets | Multiple services and environments | Which boundaries can one leaked credential cross? |
| Configuration repository | WAF, ingress, mesh, application policy | Are there approvals, signed history, and runtime drift detection? |

### 9.3. How to evaluate independence

1. Map **create/change/disable** permissions for each control, not just usage permissions.
2. Identify shared identities, keys, issuers, admin planes, networks, and configuration sources.
3. Assume a component is compromised; trace which layers fail simultaneously.
4. Verify detection has **independent sources or integrity protection** sufficient to catch control disabling.
5. Verify backups/evidence do not share deletion permissions with the protected system.
6. Record common-cause risks in the threat model with explicit mitigations or acceptance.

You do not need completely separate infrastructure for every control. Separation should match **severity, attack likelihood, cost, and continuity requirements**. Still, if a layer is claimed as a fallback when another fails, prove that the fallback does not depend on that same failure point.

## 10. Fail-Open, Fail-Closed, and Safe Degradation

When a security layer becomes unavailable, the system must follow a pre-designed behavior.

| Control/failure condition | Dangerous fail-open | Risk-appropriate safe handling |
| --- | --- | --- |
| Token/issuer validation unavailable | Accept unverified requests | Deny sensitive operations or use a vetted fallback |
| Authorization service timeout | Allow to preserve availability | Deny sensitive actions; use a bounded fallback if design permits |
| WAF/edge policy failure | Expose backend directly without controls | Failover to equivalent configuration without dropping the trust boundary |
| KMS/secret manager failure | Use hardcoded static keys | Pause/queue sensitive operations safely; restore secret service |
| Audit/log pipeline failure | Drop all audit events | Durable buffer, source-loss alert, enforce policy for critical actions |
| Rate limiter failure | Allow unlimited traffic | Conservative local limits or business-aligned degradation |
| Policy/config sync failure | Keep using stale policy blindly | Track age/version, deny sensitive changes or act per risk plan |

**Fail-closed is not always the only answer.** A medical or safety-critical control system may require a carefully engineered degraded mode. What matters is specifying **which actions are blocked, which are permitted, who approves, and what risk remains**—never letting a timeout accidentally turn into a bypass.

### Graceful degradation must have limits

For example, when the SIEM temporarily stops receiving logs:
- The application can buffer events into a durable, capacity-bounded store.
- An independent health monitor fires an alert when the collector stops receiving data.
- Highly sensitive operations can be throttled or paused if policy requires.
- Upon recovery, reconcile sequences/time windows and identify gaps.
- Log a finding if evidence loss exceeds thresholds; never count “the service stayed up” as a passing security control.

## 11. Distinguishing Preventive, Detective, and Corrective Controls

These three categories serve distinct roles in defense in depth:

| Category | Goal | Examples | Metrics to track |
| --- | --- | --- | --- |
| **Preventive** | Block bad actions before impact | MFA, authorization, IAM deny, TLS policy, schema validation | Bypass attempts, denied requests, coverage |
| **Detective** | Identify actions or deviations occurring/occurred | SIEM alerts, EDR, IAM drift, anomaly detection | Detection latency, source coverage, false negatives |
| **Corrective/recovery** | Limit damage and restore a trusted state | Revoke, isolate, patch, restore, rotate keys | Time to contain/recover, retest success, residual risk |

A program needs all three. However, never use a detective control to excuse a missing mandatory preventive control. For instance, an alert on cross-tenant reads does not replace authorization that blocks cross-tenant reads.

### Evaluating latency

- **Time to prevent:** at which point is the action blocked?
- **Time to detect:** from event occurrence to actionable alert?
- **Time to respond/contain:** from alert to disabled privilege or path?
- **Time to recover:** until the system operates in a verified state?
- **Evidence gap:** what time window cannot be verified due to lost logs/monitoring?

Thresholds must be defined by risk scenario and internal SLAs rather than a single default number for all incidents.

## 12. Defense in Depth in Java/Spring Boot Architecture

### 12.1. Multi-layer authentication and authorization

The gateway can perform baseline JWT validation, yet the application must still verify **issuer, audience, scope, and object permissions** per model. Service-to-service calls can use mTLS or workload tokens; databases and storage must enforce independent IAM policies.

Illustrative application policy example:

~~~java
import java.util.Objects;
import java.util.Set;

public final class ReportAccessPolicy {
    public record Actor(
            String principalId,
            String tenantId,
            Set<String> authorities) {}

    public record Report(
            String reportId,
            String tenantId,
            String ownerId,
            String classification) {}

    public boolean mayRead(Actor actor, Report report) {
        Objects.requireNonNull(actor, "actor");
        Objects.requireNonNull(report, "report");

        if (actor.principalId() == null || actor.tenantId() == null) {
            return false;
        }
        if (!actor.tenantId().equals(report.tenantId())) {
            return false;
        }
        return actor.authorities().contains("REPORT_READ")
                && ("INTERNAL".equals(report.classification())
                    || "CONFIDENTIAL".equals(report.classification()));
    }
}
~~~

This is only an **illustrative policy**, not a complete rule set for every data class. Real systems must address ownership, support access, delegated authority, deny rules, and policies per classification. `Actor` values must originate from an authenticated context, never from self-asserted headers or request bodies.

### 12.2. Unit tests for the application layer

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Set;
import org.junit.jupiter.api.Test;

class ReportAccessPolicyTest {
    private final ReportAccessPolicy policy = new ReportAccessPolicy();

    @Test
    void sameTenantWithReadAuthorityCanReadAllowedClass() {
        var actor = new ReportAccessPolicy.Actor(
                "user-A", "tenant-A", Set.of("REPORT_READ"));
        var report = new ReportAccessPolicy.Report(
                "r-01", "tenant-A", "user-A", "CONFIDENTIAL");

        assertTrue(policy.mayRead(actor, report));
    }

    @Test
    void crossTenantAccessIsDenied() {
        var actor = new ReportAccessPolicy.Actor(
                "user-A", "tenant-A", Set.of("REPORT_READ"));
        var report = new ReportAccessPolicy.Report(
                "r-02", "tenant-B", "user-B", "CONFIDENTIAL");

        assertFalse(policy.mayRead(actor, report));
    }

    @Test
    void missingAuthorityIsDenied() {
        var actor = new ReportAccessPolicy.Actor(
                "user-A", "tenant-A", Set.of("REPORT_EXPORT"));
        var report = new ReportAccessPolicy.Report(
                "r-01", "tenant-A", "user-A", "INTERNAL");

        assertFalse(policy.mayRead(actor, report));
    }

    @Test
    void missingTenantContextIsDenied() {
        var actor = new ReportAccessPolicy.Actor(
                "user-A", null, Set.of("REPORT_READ"));
        var report = new ReportAccessPolicy.Report(
                "r-01", "tenant-A", "user-A", "INTERNAL");

        assertFalse(policy.mayRead(actor, report));
    }
}
~~~

Unit tests verify function logic against synthetic inputs. They **do not prove** tokens are validated, database filters are right, controllers lack bypass paths, or workers/storage lack excessive privileges. Integration and negative tests at other boundaries are required.

### 12.3. Separating response DTOs and data access

Do not return a full JPA Entity if an endpoint only needs status. Projections can limit fetched data and DTOs can limit returned fields, while server-side tenant/resource authorization must still run.

~~~java
public record ReportSummary(
        String reportId,
        String status,
        java.time.Instant updatedAt) {}
~~~

Illustrative query:

~~~sql
SELECT r.id, r.status, r.updated_at
FROM reports r
WHERE r.id = :reportId
  AND r.tenant_id = :trustedTenantId;
~~~

`trustedTenantId` must be derived from the authenticated principal and server-side policy, never taken directly from the client. Projections reduce processed data but **do not replace access control** and do not automatically cover other queries.

### 12.4. Data layer as a blast-radius limit

If the application policy has a bug, database/cloud IAM should still constrain:
- DB service identities access only required schemas/tables.
- Workers read/write only assigned buckets/prefixes.
- KMS key policies separate usage and administration where needed.
- Export URLs have TTLs and scopes; files have lifecycles.
- Backups have separate permissions and account boundaries matched to risk.
- Application credentials never hold admin privileges across the whole database or cloud account.

This is a **containment** layer, not a license for the application to skip authorization. Database policies rarely know full end-user business privileges, so the two layers complement each other.

## 13. Supply Chain and Runtime: Protection Before the Application Runs

A secure application can be undermined by an untrusted artifact or an overly powerful deployment identity.

### Control chain

~~~mermaid
flowchart LR
    SRC["Source / PR"] --> REVIEW["Code review"]
    REVIEW --> CI["CI: SAST / SCA / secret scan"]
    CI --> BUILD["Build artifact"]
    BUILD --> PROV["Digest / provenance / signing"]
    PROV --> GATE["Deploy approval / admission"]
    GATE --> RUN["Runtime workload"]
    RUN --> MON["Runtime monitoring"]
~~~

### Questions to evaluate

- Who can merge code, edit workflows, and issue runner credentials?
- Can a CI runner modify IAM or production deployment policies on its own?
- Does the running artifact digest match the verified artifact?
- Does admission/runtime verify image provenance per policy?
- Which ServiceAccount/role is attached to the workload, and what permissions does it hold?
- How are secrets/credentials provided, and can they appear in logs?
- Are out-of-pipeline configuration changes detected?
- If the pipeline or signing key is compromised, can deployments be halted and trust roots restored?

**Code review and artifact signing are different controls.** A signature proves an artifact was signed by a trusted key, not that the code is secure. SAST/SCA can catch certain issues, yet cannot prove runtime configuration and authorization are right.

## 14. Testing Defense in Depth via Controlled Failure Injection

A layered architecture is verified only when you know **how it behaves when one layer fails or is bypassed**. You do not have to trigger real production outages; use test environments or approved controlled exercises.

### Test scenarios

| Test ID | Scenario | Expected behavior |
| --- | --- | --- |
| **DID-T01** | Missing/invalid signature or wrong-issuer token | Edge or resource server denies |
| **DID-T02** | Tenant A user swaps report ID to tenant B | Application authorization denies, returns no data |
| **DID-T03** | Bypass gateway via direct backend IP/port | Network boundary blocks or backend enforces equivalent auth |
| **DID-T04** | Application policy test simulates permissive bug | Data/IAM scope still restricts out-of-scope resources |
| **DID-T05** | Worker attempts to read ungranted bucket/tenant | IAM/resource policy denies |
| **DID-T06** | WAF/edge service unavailable | Policy-aligned failover; no uncontrolled direct backend exposure |
| **DID-T07** | Identity/authorization service timeout | Sensitive actions do not fail-open against policy |
| **DID-T08** | Log collector stops receiving events | Source-health alert or buffer/escalation activates |
| **DID-T09** | Simulated workload credential compromise | Revoke/rotate/isolate and detect per runbook |
| **DID-T10** | CI runner uses test identity to alter production IAM | Denied and audited |
| **DID-T11** | Image/config altered outside pipeline | Admission/drift detection alerts or blocks per policy |
| **DID-T12** | Export exceeds approved volume/tenant | Rate/volume policy or authz blocks; appropriate alert |
| **DID-T13** | Backup restore in test environment | Restore verified; permissions and data reconciled |
| **DID-T14** | One policy layer disabled in controlled test | Complementary layer prevents/limits scenario or finding logged |
| **DID-T15** | IdP/CA/KMS common-cause dependency failure | Degraded mode works as designed; no silent auth/protection bypass |
| **DID-T16** | Synthetic security event flows source → collector → alert recipient | Event received accurately; latency/coverage recorded |
| **DID-T17** | Old direct object URL used after user revocation | URL expired or unauthorized per verified policy |
| **DID-T18** | Database/queue TLS or certificate verification error | Client refuses invalid connection; no plaintext fallback |
| **DID-T19** | Break-glass admin used outside workflow | Blocked or triggers alert/review per policy |
| **DID-T20** | Evidence source lacks permissions or loses coverage | Assessment marked INCONCLUSIVE/FAIL per criteria, never auto-PASS |

### Do not break production controls to prove a point

Failure injection must have proper **scope, approval, rollback, observers, stop conditions, and test data**. Do not disable production WAFs, revoke live keys, or delete production backups solely to test. Use:
- Fault injection in staging or test accounts.
- Mock services/chaos tests with non-real credentials and assets.
- Negative API tests using dedicated test identities.
- Tabletop exercises and runbook reviews for scenarios not safely simulatable.
- Read-only production verification to reconcile config and routes.

If a scenario cannot yet be tested, record **INCONCLUSIVE/untested**, document the alternative evaluation method, and note residual risk. Never present a tabletop exercise as runtime proof that an attack path is blocked.

## 15. Assurance Case: Proving Layers Complement Each Other

### Example for RISK-DID-01

| Link | Content |
| --- | --- |
| **Risk** | Tenant A user or hijacked session reads tenant B report. |
| **Objective** | Protect confidentiality and limit account/workload blast radius. |
| **Architecture** | Gateway → Spring Boot API → authorization policy → DB; separate worker and scoped bucket. |
| **Requirements** | Token validation, object authorization, network boundary, IAM least privilege, export audit. |
| **Controls** | OIDC, gateway policy, app policy, DB tenant scope, IAM, monitoring, and incident response. |
| **Tests** | Wrong token, cross-tenant, direct route, bucket deny, log/alert, revoke/retest. |
| **Evidence** | Source/build/deployment, runtime config, IAM snapshot, test reports, synthetic event. |
| **Finding** | Wildcard worker role or API route bypass if discovered. |
| **Remediation** | Narrow policy, close route, deploy, and run negative retest. |
| **Residual risk** | Untested regions/vendors/legacy paths or shared IdP dependency. |

### Sample YAML evidence register

Values inside `<...>` are placeholders, **not verified test results**:

~~~yaml
assessment_id: DID-ASSURANCE-001
module: SECURITY_SECURITY_ASSURANCE
service: report-platform
environment: production
risk_ids:
  - RISK-DID-01
  - RISK-DID-02
objective_ids:
  - OBJ-CONFIDENTIALITY
  - OBJ-INTEGRITY
  - OBJ-ACCOUNTABILITY
requirement_ids:
  - DID-REQ-01
  - DID-REQ-02
  - DID-REQ-03
  - DID-REQ-04
  - DID-REQ-08
architecture:
  diagram_ref: "<APPROVED_DFD_VERSION>"
  trust_boundaries: ["public-edge", "service-network", "data-plane", "admin-plane"]
  shared_dependencies: ["<IDP>", "<PKI>", "<LOGGING>", "<CLOUD_CONTROL_PLANE>"]
  known_bypass_paths: "<INVENTORY_OR_NONE_WITH_EVIDENCE>"
controls:
  - control_id: CTRL-IDENTITY
    owner: "<OWNER>"
    policy_ref: "<EFFECTIVE_POLICY_VERSION>"
  - control_id: CTRL-APP-AUTHZ
    owner: "<OWNER>"
    policy_ref: "<APPLICATION_POLICY_VERSION>"
  - control_id: CTRL-DATA-IAM
    owner: "<OWNER>"
    policy_ref: "<EFFECTIVE_IAM_SNAPSHOT>"
  - control_id: CTRL-DETECTION
    owner: "<OWNER>"
    policy_ref: "<DETECTION_RULE_VERSION>"
implementation:
  source_commit: "<COMMIT_ID>"
  artifact_digest: "<IMAGE_DIGEST>"
  deployment_id: "<RUNTIME_DEPLOYMENT_ID>"
  config_snapshot_ref: "<ACTUAL_CONFIG>"
verification:
  assessment_time: "<ISO_8601_UTC>"
  test_refs:
    - "<CROSS_TENANT_NEGATIVE_TEST>"
    - "<DIRECT_ROUTE_BYPASS_TEST>"
    - "<IAM_DENY_TEST>"
    - "<SYNTHETIC_ALERT_TEST>"
  failure_scenarios: ["<CONTROL_FAILURE_EXERCISE>"]
  result: "<PASS_FAIL_INCONCLUSIVE>"
  reviewer: "<AUTHORIZED_ASSESSOR>"
findings: ["<FINDING_IDS_IF_ANY>"]
exceptions: ["<APPROVED_EXCEPTION_IDS_IF_ANY>"]
residual_risk: "<REVIEWED_RISK_RATIONALE>"
limitations: "<UNTESTED_PATHS_REGIONS_VENDORS_OR_DEPENDENCIES>"
reassessment_triggers:
  - "New trust boundary, endpoint, service or data flow"
  - "Identity, IAM, network, key or CI/CD policy change"
  - "Security incident, drift, finding or exception expiry"
~~~

Do not store secrets, raw tokens, private keys, or full customer records in evidence. Evidence requires **source, scope, version, timestamp, integrity, owner, and access controls**. If diagrams do not reflect runtime, mark a limitation and add actual-state artifacts.

### Design, implementation, and operating effectiveness

| Evaluation tier | Question | Example evidence |
| --- | --- | --- |
| **Design effectiveness** | Do layers address risk scenarios and failure modes? | Threat model, DFD, policies, architecture review |
| **Implementation** | Are controls in code/IaC/builds and approved? | PRs, CI results, IaC, artifact digests |
| **Operating effectiveness** | Does runtime enforce, cover, and resist bypass? | Actual IAM/routes/config, negative tests, telemetry |
| **Recovery effectiveness** | Can the system recover when preventive/detective controls fail? | Restore/incident exercises, key rotation, retests |

**One passing control does not make the whole architecture pass.** For example, TLS, WAF, and MFA may all work while object authorization remains broken; the confidentiality claim for multi-tenant data still FAILS.

## 16. Evaluating Effectiveness and Avoiding Checkbox Counting

### 16.1. Coverage is not just quantity

Useful metrics include:
- % of critical assets with owners, threat models, and control mappings.
- % of attack paths with preventive + detective + response/recovery coverage.
- % of public/internal endpoints inventoried and covered by negative tests.
- % of workload identities with least-privilege evidence.
- Number of unresolved direct/bypass routes.
- Number of common-cause dependencies lacking fallback/detection.
- Detection latency, containment time, recovery time, and retest success rate.
- Number of overdue findings/exceptions by criticality.
- Evidence freshness and source completeness.

Do not interpret **“having 5 layers”** as “stronger than 3 layers.” One tight identity layer with proper resource authorization and minimal data permissions can be worth far more than several overlapping appliances.

### 16.2. How can defense in depth fail?

| Anti-pattern | Why multiple layers fail to protect | How to evaluate |
| --- | --- | --- |
| All policies share one admin credential | One credential can disable every layer | Privilege map, admin-plane tests |
| All layers depend on one IdP/issuer without fallback | Common compromise/outage hits everything | Common-cause analysis, degraded-mode exercise |
| WAF and app both trust a client header | Attacker spoofs identity and bypasses both | Negative header-spoofing tests |
| Database trusts private network only | Compromised workload reads overly broad data | Effective IAM/DB grants, deny tests |
| SIEM loses source while dashboard stays green | Detective layer is blind | Synthetic events and source health |
| Backups share account/role with production | Attacker can delete both data and recovery copies | Permission separation, restore exercise |
| Multiple controls check the same bad attribute | Bad input corrupts every decision | Independent source/completeness validation |
| Unbounded exceptions | Weak layer becomes permanent primary path | Expiry, owner, review, and compensating tests |
| Testing happy path only | Misses bypasses and failure modes | Negative/fault tests |
| Evidence is only a config screenshot | Does not prove runtime or coverage | Deployment-bound runtime evidence |

### 16.3. Evidence quality

Evidence is valuable when:
- Tied to **asset/service/environment/version/time**.
- Source is identified with completeness/health verified.
- Test method specifies expected results and actual records.
- Reviewed with stated limitations.
- Protected against creation/modification/deletion by the same actor who could attack the control.
- Stored with proper access and retention controls.
- Reconcilable against findings, remediation, and retests.

A green dashboard screenshot is a single data point, not an assurance case.

## 17. Findings, Remediation, and Multi-Layer Retesting

When one layer is found to fail, do not patch only that component. Evaluate **the attack path and related layers** to check if the flaw repeats elsewhere.

### Example: worker has permission to read all buckets

1. **Confirm finding:** collect effective IAM policies, identity mappings, bucket list, and running workloads.
2. **Determine blast radius:** data types, tenants, read/write/delete capability, other services sharing the role.
3. **Incident triage:** if exploitation signs exist, coordinate with incident response and preserve evidence.
4. **Fix preventive control:** dedicated role, restricted actions/resources, job-level authorization.
5. **Check network/identity:** can the worker reach storage directly outside the API? Who can assign the role?
6. **Check detective control:** are bucket-access events ingested and alerted? Is source coverage complete?
7. **Check recovery:** do exposed or modified files/data need restoration? Which credentials/keys must rotate?
8. **Deploy and retest:** allowed bucket passes, other buckets deny, cross-tenant jobs deny, runtime policy matches digest.
9. **Common-cause review:** can CI/admins widen IAM again silently? Are drift alerts enabled?
10. **Close finding:** only when acceptance criteria and evidence are met, and limitations/residual risk are approved.

### Separating decisions

- **Remediation complete:** change has been deployed.
- **Retest passed:** post-fix testing met criteria within scope.
- **Finding closed:** reviewer confirmed closure criteria and evidence.
- **Residual risk accepted:** risk owner accepted remaining risk within authority.

A “Done” ticket does not automatically prove all four conclusions.

## 18. Responsibilities in a Defense-in-Depth Program

| Role | Responsibility | Evidence/output |
| --- | --- | --- |
| **Business/System Owner** | Define critical assets, impact, protection goals, and risk appetite | Asset inventory, impact analysis, risk decisions |
| **Solution Architect** | Build DFDs, trust boundaries, defense layers, dependency/common-cause maps | Architecture decision records, threat models |
| **Security Architect/AppSec** | Define security requirements, review designs, inspect attack paths | Threat models, control mappings, security reviews |
| **Developer/Tech Lead** | Implement app controls, safe defaults, tests, and fixes | Source/PRs, unit/integration tests |
| **Platform/Network/SRE** | IAM, ingress/egress, mesh, KMS, logging, backups, and runtime health | Config snapshots, access policies, monitoring |
| **SOC/Incident Response** | Detection, triage, containment, forensic evidence, and lessons learned | Alert tests, incident timelines, runbooks |
| **GRC/Control Owner** | Maintain control register, cadence, exceptions, and evidence | Control register, assessments, exception records |
| **Risk Owner** | Approve treatments/exceptions and residual risk within authority | Risk acceptances, expiry, action plans |
| **Assessor/Audit** | Evaluate design/operating effectiveness and perform independent retests when needed | Assessment reports, findings, review trails |

One team may wear multiple hats, yet **who is ultimately accountable** for each control and who holds authority to accept risk must be clear. Implementers should not self-approve exceptions for their own controls where independence applies.

## 19. Case Study: Multi-Tenant Financial Reporting Platform

### Context

A Java/Spring Boot platform includes:
- Browser and mobile clients calling an API gateway.
- `report-api` handling user requests and creating export jobs.
- A message broker distributing jobs.
- `export-worker` reading PostgreSQL and writing files to object storage.
- Workload identity federation issuing cloud credentials.
- A SIEM receiving audit events.
- Backup/DR in a separate cloud account.
- CI/CD building and deploying services.

### Initial findings

1. The gateway validates JWTs, but a legacy endpoint only checks whether the user is logged in.
2. `report-api` trusts `tenantId` from a request header.
3. The worker uses a shared cloud role allowed to read all buckets.
4. The broker exposes a plaintext listener on the internal network.
5. The CI runner has permissions to alter production ServiceAccount bindings.
6. The log collector stopped receiving worker audit events, while the dashboard only displays finding counts.
7. Backups and production share an admin role capable of deleting both.

### Mapping attack paths and layers

| Finding | Missing/weak layer | Added control | Retest |
| --- | --- | --- | --- |
| Legacy endpoint lacks object authZ | Application | Server-side tenant/resource policy, remove/guard legacy route | Cross-tenant negative test |
| Trusts tenant header | Identity/Application | Derive trusted tenant context from principal/relationship | Spoofed-header test |
| Worker IAM wildcard | Data/Identity | Dedicated worker role scoped to bucket/prefix | Allowed/denied storage tests |
| Broker plaintext | Network | TLS/mTLS and peer verification for producers/consumers | Plaintext listener and wrong-cert tests |
| CI runner alters production SA | Supply chain/Governance | Separate build/deploy privileges, approval/admission | CI identity denied-change test |
| Collector lost source | Detection | Source-health alert, end-to-end synthetic event | Event → collector → alert test |
| Backup shares admin | Recovery/Governance | Separate backup admin boundary, immutable/isolated copies as appropriate | Permission review and restore exercise |

### Assurance case after remediation

Do not write “defense in depth implemented.” Instead, bound the claim clearly:

> Within the evaluated scope of production user report-read/export flows and worker storage, tokens and callers are verified; the API denies cross-tenant access; the worker has permissions only for approved job buckets/prefixes; producers/consumers use baseline TLS; CI test identities cannot modify production bindings; audit source loss is detected; and backup admins are separated from production privileges per policy. Untested legacy, vendor, and regional paths are documented separately.

This claim holds only with **runtime evidence and retests** for each stated condition. Closing configuration tickets alone does not establish evidence for the entire claim.

## 20. Hands-On Exercise

**Scenario:** a Spring Boot e-commerce system has an API gateway, order service, payment service, queue, worker, PostgreSQL, object storage, SIEM, and backups. The review team observes:

- The API gateway has WAF and OIDC, yet the backend still exposes a direct port.
- The application checks roles but does not check order ownership.
- Payment service and order service share one database account.
- The worker has read permissions across all object storage.
- Service-to-service traffic uses TLS at ingress, with no inventory of internal hops.
- The SIEM does not alert when the collector stops receiving logs.
- The CI runner can modify production network/IAM policies.
- Backups are encrypted but share the same cloud admin role as production.
- A break-glass admin exists with no expiry or post-use review.

### Tasks

1. Draw a DFD marking trust boundaries, entry points, admin plane, data plane, and TLS termination.
2. Write at least **five risk scenarios** specifying asset, actor, attack path, weakness, and impact.
3. Categorize existing controls into preventive, detective, and corrective/recovery; identify missing layers.
4. Design a layered architecture for **order ownership**, **payment isolation**, **worker storage scope**, and **backup protection**.
5. Identify at least **five common-cause failures**, including shared database account, CI admin, logging, IdP, and backups.
6. Write at least **eight negative/failure tests**, covering direct-port bypass, cross-order access, worker bucket deny, missing logs, CI privilege, break-glass expiry, and restore.
7. Author 5–8 security requirements with owners, acceptance criteria, and evidence.
8. Construct an evidence register for a specific claim, including version, deployment, runtime config, test results, reviewer, and limitations.
9. Propose finding/remediation/retest steps for the two most critical issues.
10. Explain why “having WAF + OIDC + TLS + encryption at rest” is still insufficient for a PASS.

### Solution guidance

| Finding | Remediation direction | Evidence |
| --- | --- | --- |
| Direct backend port | Block route or enforce equivalent AuthN/AuthZ; test from network zones | Route inventory, bypass test |
| Role without ownership check | Object-level policy by order/tenant | Cross-order negative tests |
| Shared DB account | Separate service identities/DB grants, reduce privileges | Effective DB grants, denied query tests |
| Worker storage wildcard | Scoped role per bucket/prefix/job | IAM snapshot, positive/negative access |
| Missing internal TLS inventory | Map every hop and verify at runtime | DFD, handshake, wrong-cert tests |
| SIEM source loss | Source health and synthetic event path | Collector health/alert test |
| Overbroad CI admin | Separate build, approval, and deploy; policy guard | CI IAM negative test, audit |
| Backup shares admin | Separate roles/accounts and test restore | Permission evidence, restore exercise |
| Break-glass without expiry | JIT/time-bound, approval, and post-use review | Expiry/revoke test, review record |

### Advanced question

An organization deploys a WAF, API gateway, mTLS service mesh, database encryption, and SIEM. All are configured via one cloud admin role; an attacker compromises that role and can disable the WAF, alter trust policies, read keys, modify IAM, and delete logs.

**How many independent protection layers does the architecture have?** Which administrative boundaries, audit sources, backups, and recovery mechanisms must be added? What evidence proves an admin compromise cannot erase all detection and recovery capability?

**Direction:** counting products does not reflect independence. Build a dependency/common-cause map, separate privileges, protect audit/backups behind an independent boundary where appropriate, detect control-plane changes, and test recovery runbooks. No single configuration replaces threat modeling and verification.

## 21. Common Mistakes

| Misconception | Why it is dangerous | Recommended practice |
| --- | --- | --- |
| “More security tools are always better.” | Tools can share flaws, overlap coverage, or add complexity | Choose controls by attack path and incremental value |
| “The WAF blocks SQL injection, so parameterized queries are unnecessary.” | WAFs do not replace coding controls and can be bypassed | Edge defense + safe queries + tests |
| “A logged-in user can read any record.” | Authentication does not replace object/tenant authorization | Verify principal/action/resource/context |
| “A private network means trusted.” | Compromised workloads/insiders can move laterally | Segmentation, identity, service authZ |
| “mTLS means a service can call every API.” | Peer authentication differs from business authorization | Map identities to actions/resources |
| “Database encryption protects against all data exposure.” | App/DB users read plaintext during processing | Least privilege, minimization, access tests |
| “No SIEM alerts means no incidents.” | Sources, rules, or recipients may be broken | Synthetic events, source health, detection tests |
| “Green backup jobs mean recovery works.” | Backups can have logical corruption, missing keys, or fail restore | Restore exercises and data reconciliation |
| “Three layers sharing one admin are still independent.” | One credential can disable all three | Common-cause analysis and privilege separation |
| “A private subnet replaces TLS.” | Does not verify peers or protect every trust boundary | TLS/mTLS per threat model and requirements |
| “Fail-open for availability is always right.” | Can turn outages into security bypasses | Risk-based degraded modes, explicit policies |
| “Fail-closed is always safe.” | Can break critical functions or create operational/safety hazards | Design fail-safe per action and safety needs |
| “One happy-path test proves the architecture.” | Fails to test bypasses and failure modes | Negative/fault tests, coverage maps |
| “One passing control passes the whole architecture.” | Other layers may fail or lack evidence | Conclude per individual requirement/claim |
| “An approved exception means the flaw is fixed.” | Risk acceptance does not change technical state | Track residual risk and expiry separately |
| “Config deployed means the finding can close.” | Runtime may drift or not use the new config | Actual-state verification and retesting |
| “The architecture diagram reflects production.” | May omit legacy routes, regions, admin paths, and vendors | Reconcile DFD with asset/route/runtime inventory |
| “No bypass found means none exists.” | Scanners/tests may lack coverage | Record source health, test scope, and INCONCLUSIVE if needed |

## Takeaways

- **Defense in depth** means **complementary control layers capable of limiting impact when another layer fails**, organized around risk scenarios and trust boundaries.
- A layer is valuable only with **coverage, effectiveness, ownership, failure behavior, bypass resistance, and evidence**; product count does not reflect security.
- Distinguish **preventive, detective, and corrective/recovery** controls; post-incident detection does not replace a control meant to block the action upfront.
- Check **common-cause failures**: identity, admin, CI/CD, CA/KMS, configuration, logging, and backups can serve as shared failure points collapsing multiple layers together.
- In Java/Spring Boot, gateway/WAF, workload identity, application authorization, database/IAM, TLS, logging, incident response, and recovery must work together yet be evaluated against individual objectives.
- Security assurance requires **positive/negative/failure tests** at boundaries, tied to exact artifacts, deployments, runtime configs, environments, timestamps, and reviewers.
- **A PASS on one control does not mean a PASS on the entire architecture**; gaps in coverage must be recorded as INCONCLUSIVE/limitations, and findings require remediation and retesting.
- Architecture must be reassessed when adding services/routes/data flows, changing IAM/network/CI, shifting trust boundaries, detecting drift, or experiencing incidents.
