# Pre-Production Security Assessment Process

> **Chapter:** Infrastructure and Application Protection  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Deploying applications on Alibaba Cloud with RAM, VPC, ECS, ACK, OSS, RDS, load balancers, serverless, and event systems. The running example is a Java/Spring Boot order app on ACK using RDS for orders and OSS for invoices.

## 1. Why Require a Pre-Go-Live Security Gate?

An application passing unit and load tests can still harbor critical risks when launched: APIs letting users read others' orders, OSS buckets accidentally exposing invoices publicly, RAM roles holding account-wide admin permissions, containers running with unnecessary privileges, or systems lacking recovery after data deletion.

**Pre-production security assessment** is the process of gathering evidence, identifying risks, fixing weaknesses, and deciding whether a specific release and infrastructure configuration is safe to serve real users. It must evaluate the **exact architecture and changes bound for production**. Scan results from a developer's laptop do not prove production configurations are secure.

This lesson sits in the **CLOUD_PROVIDERS_ALIBABA** module, where learners build, scale, monitor, and control costs of Alibaba Cloud apps. The objective is turning security principles into **evidence-backed release decisions**, spanning accounts and VPC networks through app services, data, containers, and incident operations.

After this lesson, you will be able to:

1. Build a security review workflow structured by gates and accountable owners.
2. Compile an asset inventory, data flows, trust boundaries, and a threat model.
3. Evaluate RAM permissions, VPC networking, ECS/ACK, ALB/WAF, OSS, RDS, and secrets.
4. Combine source code, dependency, container image, IaC, and authorized DAST checks.
5. Define go/no-go criteria, triage findings by risk, and manage time-bound exceptions.
6. Verify detection, backup/restore, logging, alerting, and rollback plans.
7. Assemble an evidence package showing approvers exactly what was checked and its limits.

**Core principle:** no single button or security service justifies declaring a system "100% secure." Every assessment is scoped to a specific target, point in time, version, and verified evidence.

## 2. Responsibility Boundaries and Scope

Alibaba Cloud secures the underlying infrastructure within provider boundaries; customers remain responsible for identities, resource configurations, data, networks, customer-managed OSes/workloads, application code, and operations. Exact splits vary by service: managed ACK, self-managed ECS, Function Compute, RDS, and OSS differ in control.

Example:

| Component | Primary Checks Owned by Deployment Team |
|---|---|
| Accounts and RAM | MFA/SSO, least privilege, app roles, AccessKeys, admin separation |
| VPC, vSwitch, Security Group | Inbound/outbound flows, public IPs, subnets, NAT, avoiding overly broad rules |
| ALB / WAF | TLS, origin routing, blocking/rate-limit rules, health checks, logging |
| ECS | OS patching, SSH/RDP, hardening, disk encryption, host security agents |
| ACK | Kubernetes RBAC, namespaces, workload identity, NetworkPolicies, `securityContext`, images, Secrets |
| ACR / pipeline | Image provenance and identity, dependency/image checks, push/deploy rights, provenance |
| RDS | DB privileges, network access, TLS, backup/restore, auditing, data and credentials |
| OSS | Bucket/Object policies, Block Public Access, encryption, data lifecycle, access controls |
| Java application | AuthN/AuthZ, input validation, SSRF, injection, API protection, error handling |
| Logging / monitoring | Audit trails, log protection, alerts, retention, incident response |
| Integrated services | STS/API keys, topic/queue rights, webhook signatures, replay, external data exports |

Provider support for a feature **does not mean it is enabled** in your account or available in every region/tier. Assessments must verify live status and distinguish purchased/enabled products from verified working controls.

## 3. Seven-Gate End-to-End Workflow

~~~mermaid
flowchart TD
    A["G0 — Define scope and owners"] --> B["G1 — Assets, data, architecture, threat model"]
    B --> C["G2 — Cloud configuration and permission review"]
    C --> D["G3 — Application, pipeline, dependency testing"]
    D --> E["G4 — Operations, logging, backup, recovery drill"]
    E --> F["G5 — Remediation, retest, residual risk review"]
    F --> G{"G6 — Go/no-go decision"}
    G -- "Go" --> H["Monitored rollout; post-release watch"]
    G -- "No-go" --> I["Fix issues and return to relevant gate"]
    I --> C
~~~

| Gate | Required Outputs | Collaborators |
|---|---|---|
| G0 — Intake | Release scope, environment, owners, go-live date, data types, changes | Product, engineering, operations, security |
| G1 — Risk discovery | Architecture diagram, data flows, asset inventory, threat model | Architect, security, data owner |
| G2 — Cloud baseline | Review of RAM/VPC/ACK/ECS/RDS/OSS/ALB and defensive configs | Cloud/platform, security |
| G3 — Application assurance | SAST, SCA, secret scans, image/IaC scans, API tests, scoped DAST | Engineering, AppSec, QA |
| G4 — Operational readiness | Audit logs, alerts, backup-restore proof, incident response, rollback drill | SRE/platform, DBA, security |
| G5 — Remediation | Finding list, risk owners, retest evidence, formal exceptions if any | Engineering, security, risk owner |
| G6 — Release decision | Conditional decision, approvers, version, effective date | Release owner, security approver, operations |

Gates can be partially automated in CI/CD, yet human owners remain accountable for residual risk. Tie every finding to **asset, version, impact, and evidence** rather than rubber-stamping checkboxes.

## 4. G0 — Scoping the Assessment

### 4.1. Start with Product Questions

Explicitly record:

- Which release? Git commit, image digest, artifact version, Terraform/ROS template, or deployment revision.
- Which environment? Alibaba Cloud account, region, VPC, ACK/ECS cluster, namespace, domains, staging/production.
- Who are the users? Internet customers, employees, partners, admin accounts, internal machines/services.
- What data? Emails, names, phone numbers, invoices, personal profiles, transaction data, secret keys.
- What entry points? ALB, APIs, admin UIs, webhooks, queue consumers, OSS signed URLs, internal interfaces.
- What dependencies? RDS, Tair/Redis, OSS, SMS/Email services, payment partners, DNS, secret management.
- What major changes? New public endpoints, new RAM roles, bucket policy edits, cross-VPC links, JDK/OS upgrades, enabling WAF, auth model shifts.
- Which legal, contractual, or organizational policies govern data residency, retention, audits, and testing?

### 4.2. Sample Asset Catalog

| Asset | Sensitivity | Internet Exposure | Owner | Top Risks |
|---|---|---|---|---|
| `public-checkout-api` | High | Yes, via ALB | Checkout team | Broken access control, abuse, DoS |
| `order-db` RDS | Very high | Intended no | DBA/platform | Data leak, broad DB rights, data loss |
| `invoice-private` OSS | Very high | No anonymous access | Billing team | Public bucket, uncontrolled signed URLs |
| ACK cluster/namespace | High | Restricted admin API | Platform | Overbroad RBAC, privileged containers |
| ACR repository | High | Per policy | DevOps | Image tampering, exploitable dependencies |
| ActionTrail/SLS | High | Admin access | Security/SRE | Missing audit, log tampering/deletion, log data leak |

**G0 output:** a scope document clearly separating **in-scope** and **out-of-scope** environments and assets. For third-party payment integrations, never run tests against partner systems without explicit scope and authorization.

## 5. G1 — Data Classification, Trust Boundaries, and Threat Model

### 5.1. Data Flow Diagram

~~~mermaid
flowchart LR
    B["Internet browser"] -->|"HTTPS"| W["WAF / ALB"]
    W -->|"HTTPS / ingress rules"| A["ACK checkout-api"]
    A -->|"TLS, scoped credentials"| R[("RDS orders")]
    A -->|"STS/RAM role"| O[("Private OSS invoices")]
    A -->|"Internal HTTP"| I["inventory-api"]
    A -->|"Signed/auth events"| Q["Queue / worker"]
    ADM["Ops staff"] -->|"SSO/MFA, RBAC"| MGMT["Console / CI-CD / ACK API"]
    MGMT --> A
~~~

Mark **trust boundaries**: Internet → ALB, ALB → Pod, Pod → RDS/OSS, ops account → control plane, service → partner. At every boundary, verify caller identity, authentication mechanism, allowed actions, data transmitted, and audit logging.

### 5.2. STRIDE and Protected Assets

STRIDE prompts threat discovery across six categories:

| Category | Checkout Example | Control and Verification |
|---|---|---|
| Spoofing | Forged token, compromised RAM identity | Verify issuer/audience/signature, MFA, short-lived roles, invalid-token tests |
| Tampering | Altered price in request or webhook | Server-side pricing, webhook signature verification, tampering tests |
| Repudiation | Untraceable Security Group edit | ActionTrail, SLS audit, and modifier identity |
| Information Disclosure | Reading another user's OSS invoice | Object-level AuthZ, private bucket, short signed URLs, cross-tenant tests |
| Denial of Service | Unthrottled API, oversized requests | WAF/ALB rate controls, timeouts, quotas, controlled load tests |
| Elevation of Privilege | ServiceAccount holds `cluster-admin` | Namespace/resource RBAC, effective-permission checks |

Threat modeling must also look beyond STRIDE: supply-chain risks, insider threats, recovery failures, third-party dependencies, and data compliance gaps.

### 5.3. From Threat Model to Tests

Every plausible attack path must produce a test case and evidence. Example:

~~~text
Threat ID: T-INV-01
Asset: Customer invoices in OSS
Threat: User A downloads User B's invoice
Entry point: GET /api/invoices/{id}/download
Control: API checks owner/tenant; private OSS; short-lived signed URL
Negative test: A requests invoice belonging to B
Expected: Safe 403 or 404; no data or href returned
Evidence: Test result + redacted API response
Owner: Billing backend
~~~

**Rule:** never put production customer data, signing keys, or production accounts into test suites; use synthetic test data and environment-scoped credentials.

## 6. G2 — Assessing Accounts and Alibaba Cloud RAM Permissions

### 6.1. Auditing Administrative Identities

- The primary Alibaba Cloud account must not be used for daily operations. Maintain a designated account owner and tightly controlled recovery methods.
- Operators authenticate via RAM users/roles, SSO, or org identity providers with MFA enforced per policy.
- Administrative permissions are separated from log reading, deployments, DB operations, and incident response.
- Departing/reassigned accounts are disabled promptly; elevated admin rights are time-bound.
- Review IAM/RAM policies for **least privilege**: only required actions, resources, and conditions.

### 6.2. Distinguishing RAM Roles, STS, and AccessKeys

Applications on ECS/ACK should prefer **temporary credentials via roles and STS** with minimal permissions where supported. Never hardcode long-lived AccessKeys in Java, Docker images, Helm values, or repositories. Where long-lived AccessKeys are unavoidable, document owners, rotation policies, secret storage, and revocation steps.

A major red flag is a policy granting **all actions (`*`) on all resources (`*`)** or services using **AdministratorAccess**. Never judge by policy name alone; inspect **effective permissions**, trust policies, resource-level policies, and role-assumption paths.

**Note:** `*` in RAM policies acts as a wildcard; this example highlights an anti-pattern. In live policies, follow RAM documentation for exact actions, resource ARNs, and regions.

### 6.3. Evidence to Retain

| Control ID | Verification Item | Acceptable Evidence |
|---|---|---|
| ID-01 | Console admins use MFA/SSO with clear operational roles | Redacted config screenshots / audit exports |
| ID-02 | CI/CD deploy role cannot alter audit trails | Effective policy and negative permission test |
| ID-03 | Workload accesses OSS via scoped temporary role | Identity design + `GetObject` allowed and `PutBucketPolicy` denied test |
| ID-04 | No root AccessKeys embedded in services | Secret scan report and workload credential audit |
| ID-05 | Secrets can be revoked/rotated smoothly | Lab rotation/redeploy record |

**Caution:** never place AccessKey Secrets, JWTs, cookies, private keys, or sensitive console screenshots into assessment records.

## 7. G2 — Assessing VPC Networking, Ingress, and Internet Edge

### 7.1. Attack Surface Review

Inventory every resource with public IPs, EIPs, ALB listeners, admin portals, NAT gateways, VPN/PrivateLink links, partner links, and database paths.

- RDS, Redis/Tair, admin Pods, and ACK nodes should have no Internet entry points unless required by business design.
- Security Groups permit only needed ports from defined sources; never expose SSH/RDP to **`0.0.0.0/0`** in normal operations.
- VPCs, vSwitches, and route tables clearly separate public/private segments; egress is controlled as needed.
- NetworkPolicies isolate pod-to-pod traffic in ACK if supported and enforced by the CNI. Security Groups and NetworkPolicies operate at distinct layers; check both.
- ALB/Ingress enforces TLS, HTTP redirects where fit, valid certificates, rate limits / WAF rules as needed, and avoids exposing origin ports.
- Internal-only services verify DNS, routing, and access controls from out-of-scope VPCs/namespaces.

### 7.2. Checking WAF and Anti-DDoS

Alibaba Cloud Web Application Firewall inspects HTTP/HTTPS and logs or blocks requests per rules. Before go-live:

1. Confirm the exact domains/ALBs/endpoints routed through WAF.
2. Verify SQLi/XSS, bot, IP reputation, and rate-limit rules fit application behavior.
3. Test valid requests with special payloads to catch false positives that could block real users.
4. Audit allowlist/bypass rules and check whether the origin can be reached around WAF.
5. Confirm blocked-request observability and WAF config rollback procedures.
6. For DDoS-exposed services, verify active protection capacity/limits and surge-response plans.

**WAF does not replace object-level authorization (BOLA/IDOR) or business logic.** A syntactically valid API call can still read another user's data if the backend skips ownership checks.

### 7.3. Network Evidence

Archive approved flow diagrams, snapshots of Security Groups/NACLs/NetworkPolicies, listener/route configs, and reachability tests from authorized and unauthorized zones. Any port outside the allowlist requires an owner and remediation ticket.

## 8. G2 — Assessing Compute, Containers, and Workloads

### 8.1. ECS and OS

- OS and runtimes remain supported with active patch schedules for known vulnerabilities.
- Unnecessary direct admin logins blocked; SSH/RDP restricted to audited management channels.
- No shared accounts, weak passwords, or unowned `sudo` privileges.
- Sensitive disks/data encrypted where required; encryption keys and key access governed separately.
- Host security agents/baselines (e.g., Alibaba Cloud Security Center per plan) active; review open findings and remediation progress.
- Outbound networking and instance metadata access controlled to prevent SSRF metadata theft.

### 8.2. ACK and Kubernetes

Key controls:

| Layer | Inspection Criteria | Impact if Misconfigured |
|---|---|---|
| Cluster API | API endpoint, AuthN/AuthZ, access allowlists, audit | Full cluster takeover |
| RBAC | Roles/ClusterRoles, RoleBindings, service accounts | Pods reading Secrets or launching rogue workloads |
| Namespaces | Separate production from non-production, quotas | Cross-environment blast radius |
| NetworkPolicy | Required ingress/egress, tested from peer Pods | Lateral movement across services |
| Pod Security | Avoid privileged/root, unnecessary `hostNetwork`/`hostPath`, restricted capabilities | Container breakout / host compromise |
| Images | Trusted registries, vulnerability scans, immutable digests | Running tampered code or unpatched CVEs |
| Secrets | Proper Secret backend/CSI, tight read RBAC, no logging | Credential leakage |
| Resource guardrails | Requests/limits, quotas, probes, restart policies | Resource DoS and instability |
| Nodes | OS/container runtime patches, node identity, restricted node access | Node compromise or cluster metadata exposure |

Inspect live state using **read-only** commands (within authorized cluster scope):

~~~bash
kubectl -n production get deployments -o wide
kubectl -n production get serviceaccounts
kubectl -n production get rolebindings
kubectl -n production get networkpolicies
kubectl -n production get pods -o wide
kubectl -n production get events --sort-by=.lastTimestamp
~~~

Inspect a specific workload's applied manifest:

~~~bash
kubectl -n production get deployment checkout-api -o yaml
~~~

**Caution:** manifest output may contain environment variables or sensitive paths; store only in controlled evidence vaults and redact sensitive entries. Never dump Secret contents into shared files or reports. Commands above are instructional and must not be run on production systems without authorization.

### 8.3. Sample Hardened Pod Configuration

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: checkout-api
          image: registry.example.com/team/checkout-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

This is an **illustrative manifest** with a placeholder digest and will not run without a real image. If the app writes temp files, attach an appropriate ephemeral volume before enabling `readOnlyRootFilesystem`. Some Pods require a ServiceAccount token for workload identity, making **`automountServiceAccountToken: false`** unsuitable; in those cases use a minimal identity and scoped mount.

Pod hardening alone does not prove cluster security. Verify RBAC, network paths, storage, and Pod runtime behavior under these restrictions.

## 9. G2 — Assessing Data, OSS, RDS, and Secrets

### 9.1. OSS: Preventing Public Data Exposure

For buckets storing invoices or customer records:

- Check **Block Public Access** at account, bucket, and access-point levels when anonymous access is unneeded.
- Inspect bucket ACLs, object ACLs, bucket policies, and RAM policies together—never rely on one setting alone.
- Scope `GetObject`/`PutObject` by prefix/resource or conditions rather than granting broad bucket-admin permissions.
- Temporary signed URLs must enforce short TTLs and verify owner/tenant **before signing**.
- Check server-side encryption, key usage, versioning/lifecycle rules, and access logging.
- Test permissions from both an authorized user and a non-owning user.

**Distinction:** a private bucket plus signed URLs protects objects only when the signing API checks authorization properly. If the backend signs URLs for any `objectId` a client sends, cross-tenant exposure still exists.

### 9.2. RDS and Databases

- RDS runs inside the defined private network scope without unnecessary public endpoints.
- Application DB accounts lack DDL, user-creation, or admin rights when only scoped CRUD is needed.
- DB migrations use separate reviewed accounts/workflows prior to deploy.
- Connections enforce encryption where required; verify certificates rather than disabling TLS validation.
- Sensitive data encrypted at rest per policy, with KMS key access governed separately if used.
- Automated backups and snapshots follow retention policies and are restore-tested in isolated environments.
- DB auditing and retention balance data volume, cost, and compliance needs.
- Never store DB credentials in repositories, images, access logs, or exception messages.

### 9.3. KMS and Secrets

**KMS/Secrets Manager**, integrated appropriately with ACK/ECS, governs secret lifecycles. Before go-live, verify:

1. Every secret has an owner and managed vault location; no unintended copies exist.
2. Workloads read only their own required secrets.
3. Secrets traverse protected channels and never print to stdout/logs.
4. Rotation processes update secrets without unnecessary downtime.
5. Compromised credentials can be revoked, rotated, and verified in live workloads.
6. KMS key policies and decrypt rights belong strictly to authorized principals.

**Kubernetes Secrets do not automatically protect data from users with API read access or control-plane storage access.** Pair them with Kubernetes RBAC, etcd encryption at rest, external secret stores, and tight node access.

## 10. G3 — Assessing Application Source Code and APIs

### 10.1. Priority Vulnerability Categories

Use OWASP Top 10 and OWASP API Security Top 10 as reference checklists, prioritizing by your threat model and data sensitivity.

| Vulnerability Type | Example | Required Evidence |
|---|---|---|
| Broken Object Level Authorization | User A views User B's order/invoice | Cross-user/tenant negative tests return denial |
| Broken Authentication | Accepting JWTs with invalid signature/issuer/audience | Tests with tampered, expired, wrong-scope tokens |
| Excessive Data Exposure | Responses return unnecessary sensitive fields | Allowlisted schema / DTO tests |
| Injection | Concatenating input into SQL or unsafe templates | SAST review + parameterized query tests |
| SSRF | API fetches client-supplied URL, reaching internal nets | Destination allowlists, redirect/DNS/egress checks |
| XSS/CSRF | Unescaped HTML or cookie-auth API missing CSRF defense | Security tests matched to client/session model |
| File Upload | Uploading executable/malicious files to public OSS | Type/size checks, scanning, quarantine, private ACL |
| Rate limit / DoS | Flooding large or costly requests | Staging rate-limit tests |
| Insecure Configuration | Overbroad CORS, public actuator, verbose debug errors | Config review + endpoint scans |
| Sensitive Data Exposure | Logs contain JWTs, PII, or DB passwords | Secret scans, logging tests, log-read RBAC |

Focus heavily on high-value business flows: checkout, refunds, invoice access, tenant management, financial actions, and admin endpoints.

### 10.2. Spring Security Example: Deny by Default

Reference setup for Spring Boot 3.x + Spring Security 6 using an OAuth2 Resource Server with JWT. Configure dependencies and `issuer-uri` to match your project's IdP.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/actuator/health/liveness",
                    "/actuator/health/readiness")
                .permitAll()
                .requestMatchers(HttpMethod.POST, "/api/orders")
                .hasAuthority("SCOPE_orders.write")
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt())
            .csrf(csrf -> csrf.disable())
            .build();
    }
}
~~~

**Important checks before applying:**

- This setup assumes a **stateless REST API not using cookies for authentication**. If sessions/cookies or cookie-dependent browser flows exist, never blindly disable CSRF.
- Validate JWT **issuer, signature, expiration**, and **audience** per your app; audience validation often requires explicit configuration depending on framework/IdP.
- OAuth scopes are only one layer; `GET /api/orders/{id}` must still confirm the order belongs to the user/tenant. Holding `SCOPE_orders.read` does not grant access to everyone's orders.
- Health endpoints are permitted here for illustration; in production, restrict them at ingress/network and decide whether public exposure is needed.
- Design CORS, security headers, internal mTLS, and actuator/metrics authentication separately per topology.
- Do not copy this snippet if your app does not use OAuth2 JWT; adapt to your actual auth mechanism.

### 10.3. Key Negative Tests

Beyond happy paths, test at least:

1. Requests missing tokens, expired tokens, forged tokens, wrong issuer/audience.
2. User A requesting User B's resource ID; API denies without leaking data.
3. Read-scoped user attempting write/admin operations.
4. Oversized inputs, wrong types, unexpected Content-Types, malformed JSON, or disallowed extra fields.
5. Oversized uploads, spoofed Content-Types, dangerous filenames, unauthorized downloads.
6. Rate limiting across anonymous/authenticated clients and oversized payloads.
7. CORS from disallowed origins; CSRF on cookie-backed flows.
8. Error responses hide stack traces, SQL, secrets, file paths, and internal topology.
9. Background jobs/webhooks reject replayed messages or bad signatures.
10. When RDS/OSS/IdP fails, the API fails closed rather than bypassing authorization.

Run tests in authorized environments with dedicated test data. DAST/pentesting requires agreed scope, schedule, request rates, and owners to avoid impacting unrelated systems.

## 11. G3 — Assessing Supply Chain and CI/CD

### 11.1. Automated Verification Gates

| Control | What It Checks | Evidence Artifact |
|---|---|---|
| SAST | Vulnerable patterns in source code | Per-commit report, triaged findings |
| SCA / dependency scanning | CVEs in Java and transitive dependencies | SBOM, dependency inventory, and patches |
| Secret scanning | Secrets/API keys/private keys in repo/history/build artifacts | Clean scan or secret revocation proof |
| Container image scan | OS/JDK packages, app artifacts, malware/configs per scanner | Image digest and scan report |
| IaC scan | Security Groups, RAM policies, public OSS, public DBs, K8s privileges | Config diffs and per-resource findings |
| Unit/integration security tests | AuthN, object AuthZ, input validation | Test results tied to release version |
| DAST / authorized pentest | Runtime and API flaws | Scoped report, timestamps, findings, retests |
| License/provenance | Dependency sources, licenses, artifact origin | SBOM, provenance attestations, policy review |

**Clean source code does not mean a clean image.** Outdated JDKs/base images or transitive libraries still require remediation. Conversely, a scanner-flagged CVE may be unexploitable in practice; triage by exposure, exploitability, data criticality, and compensating controls.

### 11.2. Build and Deploy Requirements

- Pipelines use **temporary/least-privilege deploy rights**, never root AccessKeys.
- Release branches/tags are protected, with peer-reviewed production changes.
- Audited environments reference images by **immutable digest** rather than relying on mutable tags without verification.
- Scans and SBOMs bind to the **exact image digest** being deployed.
- Every scan report records timestamp, tool version, rule set, approved false positives, and remediation tickets.
- Secrets never print into CI logs or build outputs.
- Terraform/ROS/Helm/Kustomize diffs are peer-reviewed; production drift is monitored via policy controls.
- Canary/blue-green deploys define automated halt/rollback triggers when error rates or metrics breach thresholds.

### 11.3. Never Treat Scanners as Final Approval

SAST can miss user–order authorization bugs. Image scanners cannot see a Security Group opened to the Internet. DAST may never touch queues, backups, or STS tokens. Therefore G3 combines targeted manual testing, threat modeling, and runtime evaluation.

## 12. G4 — Auditing, Incident Detection, and Monitoring

### 12.1. ActionTrail, Cloud Config, Security Center, and SLS

Before go-live, verify:

- **ActionTrail:** captures control-plane actions—who altered RAM policies, Security Groups, OSS bucket policies, or cloud configs. For retention beyond default query history, configure trails delivering to SLS/OSS per retention rules.
- **Cloud Config:** if used, enforces compliance checks (public resources, encryption, audit trails) with assigned remediation workflows for non-compliant items.
- **Security Center:** vulnerability detection, host/container baselines, and security alerts matching active plan capabilities.
- **SLS:** application logs, access logs, WAF/ALB logs (when integrated), restricted read access, and retention policies.
- **ARMS / Managed Service for Prometheus / CloudMonitor:** error rates, latency, Pod restarts, RDS/OSS errors, resource usage, and state changes.

**Important note:** ActionTrail focuses on management events; **data events are not logged automatically for all operations** and require explicit trail/logging setup per service. Never equate "ActionTrail enabled" with "all OSS object reads logged."

### 12.2. Actionable Alerts

| Alert | Source | Initial Action |
|---|---|---|
| Unusual RAM permission change | ActionTrail / policy review | Verify actor, reason, change ticket |
| OSS bucket becomes public against policy | Cloud Config / OSS check | Block public access, assess data exposure |
| Unusual admin login | RAM/ActionTrail and security telemetry | Lock/revoke credentials per runbook |
| WAF block rate spikes | WAF logs/metrics | Separate real attacks from false positives |
| Java API 5xx/latency spike | ARMS/Prometheus | Assess user impact and traces |
| New critical container vulnerability | Security Center / image scan | Triage exposure and schedule patch |
| Audit logging lost or ingest delayed | Collector/ActionTrail/SLS | Restore pipeline and document telemetry gap |

Effective alerts carry **owners, response SLAs, dashboards, runbooks, escalation paths**, and closure criteria. Avoid dumping all alerts into an unmonitored inbox.

### 12.3. Pre-Release Monitoring Test

Trigger a benign controlled event in staging (such as one failed login or denied access) and confirm it appears in the right log sink with correlation/trace IDs and fires expected alerts. Confirm logs contain no JWTs, AccessKey Secrets, real invoice data, or payment info.

## 13. G4 — Backup, Restore, Business Continuity, and Rollback

**Having backups** is necessary; **successful restores** prove recovery capability. Scenarios to test:

| Component | Questions to Answer |
|---|---|
| RDS | Are backups/snapshots valid, restoring within RTO and meeting RPO? |
| OSS | Do versioning/replication/lifecycle policies allow recovering overwritten/deleted objects? |
| Cloud configs | Are Terraform/ROS/manifests and secrets managed so environments can be rebuilt? |
| ACK | On failed deploy, does rolling back to the prior image/config succeed? |
| Credentials | If a secret leaks, can it be safely revoked/rotated? |
| Region/VPC | If a dependency/zone fails, can impact be contained within business tolerances? |
| Audit | Do critical logs have sufficient retention and read access during an incident? |

**RPO (Recovery Point Objective)** is maximum acceptable data loss over time; **RTO (Recovery Time Objective)** is target recovery duration. Examples like RPO = 15 minutes and RTO = 2 hours are **learning assumptions only**, not default guarantees of RDS/OSS/ACK.

Record for G4: actual time to restore a test backup, data-integrity checks, impacted dependencies, operation logs, failover/rollback decisions, and authorized operators.

If recovery tests involve destructive actions, run them in an isolated environment using test data or restored clones—never directly against live production data.

## 14. G5 — Risk Ranking, Remediation, and Retesting

### 14.1. Look Beyond CVSS Scores

A high-CVSS bug unreachable from the attack surface carries a different real risk than an authorization bug lacking a CVE that exposes every customer's invoices. Evaluate:

- Affected assets/data and sensitivity.
- Exposure across Internet, partners, internal networks, or isolated environments.
- Exploitability, preconditions, public PoCs, or active exploitation.
- Privileges needed to exploit and potential lateral movement.
- Impact on confidentiality, integrity, availability, and users.
- Whether compensating controls **actually work** rather than existing only on paper.
- Detection likelihood and credential revocation/recovery speed.

### 14.2. Finding Handling Matrix

| Internal Priority | Examples | Pre-Go-Live Decision |
|---|---|---|
| **P0 — Critical/blocker** | Public OSS with PII, cross-tenant API access, leaked root credentials | No-go; isolate/stop exposure, fix, retest |
| **P1 — High** | Admin IAM rights on public workload, mis-scoped RDS, reachable exploitable image CVE | Default no-go for affected flow; remediate or obtain formal authorized exception |
| **P2 — Medium** | Insufficient log detail, incomplete hardening mitigated by compensating controls | Fix before go-live if feasible; otherwise assign owner/ETA/controls and approval |
| **P3 — Low** | Non-critical missing header on non-sensitive flow, minor doc gap | Backlog with deadline and accountable owner |

This is an **example policy**, not an Alibaba Cloud mandate. Define severity and risk acceptance criteria aligned with legal obligations and internal standards. Never use this table to dismiss severe vulnerabilities or evidence of leaked data.

### 14.3. Finding Workflow

~~~mermaid
flowchart TD
    A["Finding"] --> B["Verify scope, asset, safe reproduction"]
    B --> C["Assess impact and priority"]
    C --> D{"Fixable before release?"}
    D -- "Yes" --> E["Fix / config change"]
    E --> F["Retest same environment and version"]
    F --> G{"Result PASS?"}
    G -- "No" --> E
    G -- "Yes" --> H["Close finding with evidence"]
    D -- "Not yet" --> I["Propose compensating control + due date + risk owner"]
    I --> J{"Risk acceptance approved?"}
    J -- "No" --> K["No-go"]
    J -- "Yes" --> L["Signed exception with expiration date"]
    H --> M["Overall security gate"]
    L --> M
~~~

**Risk acceptance** is a formal decision by an accountable authority, not clicking "Ignore" in a scanner. Exceptions should record: finding ID, scope description, impact, reason deferred, compensating controls, owner, expiration date, approver, and retest plan.

### 14.4. Proper Retesting Standards

- Re-run the exact test that caught the issue on the new build/version.
- Re-test valid flows to confirm the fix did not break functionality.
- Verify the live configuration actually applied in the right region, account, and namespace.
- Bind evidence to the new image digest/commit/release ID; never reuse scan reports from older builds.
- After IAM/NetworkPolicy/OSS policy edits, run **negative permission tests** rather than trusting console UI views alone.

## 15. G6 — Go/No-Go Decision and Approval Record

### 15.1. Sample Go-Live Criteria

A **GO** decision requires at least:

1. Release scope and version identified; post-review changes controlled.
2. All P0/critical controls closed and retested with evidence.
3. P1/high findings resolved per security policy; residual risks approved by authorized owners.
4. RAM/VPC/ACK/RDS/OSS/WAF and security baselines verified in target environment.
5. Authentication, object/tenant authorization, and key API abuse cases tested.
6. SBOM, dependency, image, IaC, and secret scans triaged.
7. Monitoring, audit logs, alert routing, incident contacts, and rollback tested and ready.
8. Backup/restore and RPO/RTO verified at service-appropriate levels.
9. Data owner confirms classification, access rights, retention, and PII handling.
10. Release owner and approver sign off on decision, timestamp, exceptions, and evidence links.

**NO-GO** triggers upon unacceptable risks such as live data exposure, compromised privileged accounts, unfixed cross-tenant access flaws, missing critical recovery capability, or unassigned critical incident ownership.

### 15.2. Sample Approval Record

~~~yaml
releaseSecurityReview:
  application: checkout-api
  release: "2026.11.29-example"
  commit: "example-commit-sha"
  imageDigest: "sha256:example"
  environment: "production"
  region: "ap-southeast-1"
  assessmentDate: "YYYY-MM-DD"
  scope:
    - "Public checkout API"
    - "ACK workload and deployment configuration"
    - "RDS and private OSS invoice bucket"
  summary:
    criticalOpen: 0
    highOpen: 0
    mediumOpen: 1
    lowOpen: 2
  evidence:
    architecture: "REVIEW-ARCH-001"
    iamNetwork: "REVIEW-CLOUD-002"
    securityTests: "REVIEW-APP-003"
    imageScan: "REVIEW-SUPPLY-004"
    recoveryTest: "REVIEW-OPS-005"
  exceptions:
    - finding: "SEC-042"
      riskOwner: "billing-service-owner"
      mitigation: "log alert and restricted internal network"
      expiresOn: "YYYY-MM-DD"
      approver: "authorized-risk-approver"
  decision: "CONDITIONAL_GO"
  releaseOwner: "release-manager"
  securityApprover: "appsec-lead"
  postReleaseReview: "YYYY-MM-DD"
~~~

This template is an **illustrative structure**; sample IDs and values are not real evidence. Never auto-approve conditional go solely because critical/high counts equal zero: scope gaps, skipped scanners, untriaged bugs, or compliance blockers may still exist.

### 15.3. Post-Approval Actions

- Roll out via canary, blue-green, or rolling update suited to the service.
- Verify TLS, WAF, policies, ingress routing, and secret injection on live production resources.
- Watch SLIs/SLOs, error rates, WAF blocks, security alerts, and RDS/ACK events during the post-deploy window.
- Halt/roll back on risk signals, lost auditing, or user impact exceeding thresholds.
- Archive the release decision and retest evidence per retention with proper access control.
- Reopen review if IAM, network, data stores, auth mechanisms, or sensitive business logic change post-approval.

## 16. Hands-On Exercise: Assessing a Checkout App on ACK

**Scenario:** Engineering plans to launch Java 17 / Spring Boot `checkout-api` on Alibaba ACK in an assigned region, using ALB, RDS, and OSS for invoices. The API exposes order placement and invoice download endpoints. Learners act as security reviewers working strictly in **authorized staging/lab environments**.

### Step 1 — Scope and Asset Inventory

Diagram `ALB → ACK → RDS/OSS`, adding ACR, CI/CD, RAM/STS, ActionTrail, and SLS. For each component, document owner, data sensitivity, and Internet exposure.

### Step 2 — Threat Model

Identify at least five scenarios covering cross-user invoice access, forged tokens, public OSS, over-privileged service accounts, and file upload/injection. Define expected behavior and negative tests for each.

### Step 3 — IAM and Network Review

Verify `checkout-api`'s role restricts permissions to its exact OSS prefix. Confirm Security Groups do not expose RDS to the Internet. Verify ALB forwards only to required targets/services and WAF protects the right domain where used.

### Step 4 — Kubernetes Review

Run the read-only `kubectl` commands from Section 8 against the lab namespace. Check ServiceAccount, RBAC, SecurityContext, image digest, NetworkPolicy, resource limits, and Pod events. Log findings as: **ID → Asset → Evidence → Impact → Owner → Fix**.

### Step 5 — API Testing

Create two test accounts A and B. A creates an invoice; B attempts to download the same invoice ID. Expect denial and verify the API signs no URL for A's object. Test missing tokens and insufficient-scope tokens; confirm logs hold no secrets and responses omit stack traces.

### Step 6 — Supply Chain Review

Confirm the image built from a reviewed commit has dependency/SBOM records, image scans, and zero secrets in artifacts. For any CVE, document exact image/layer, exposure, and remediation plan.

### Step 7 — Operations and Recovery

Verify ActionTrail/SLS captures a benign lab config event and alert routing has an owner; practice restoring a test RDS backup in an isolated environment and rolling back an image on a failed test deploy.

### Step 8 — Decision

Hypothetical findings:

| ID | Scenario | Expected Decision |
|---|---|---|
| SEC-001 | Invoice OSS bucket allows anonymous read | No-go; block public access, assess exposure, retest |
| SEC-002 | B can download A's invoice | No-go; fix object-level AuthZ, add negative test |
| SEC-003 | ServiceAccount holds `cluster-admin` | No-go or block related release until least privilege verified |
| SEC-004 | Redundant INFO log containing no sensitive data | Low-priority triage; assign owner/ETA |
| SEC-005 | RDS backups exist but restore untested | Cannot verify DR; add restore evidence before approval per data criticality |

Write the go/no-go decision record with evidence links, approvers, and next review date.

### Step 9 — Lesson Acceptance Criteria

Work passes when it delivers:

- Asset inventory and trust-boundary diagram covering all data flows.
- At least five threats mapped to controls and negative tests.
- Checklists across IAM, network, ACK, API, OSS/RDS, pipeline, and auditing.
- Scoped, versioned scan reports with triage; never treating scanners as complete assurance.
- One successful retest example and one release-blocking finding example.
- Lab-scoped evidence of monitoring/alerts, test restore, and rollback.
- Go/no-go record naming risk owners, approvers, decision, and managed exceptions.
- Zero real credentials or customer data exposed in reports.

## 17. Final Review Checklist

| Area | Questions to Answer Before Approving Release |
|---|---|
| Identity | Do admin accounts use MFA/SSO? Do workloads use least privilege and proper credentials? |
| Network | Any unintended public endpoints/ports? Are RDS/OSS/ACK APIs shielded from external exposure? |
| Ingress | Valid TLS, proper WAF/ALB rules, and zero bypass paths? |
| Compute | ECS/ACK patched and hardened? Any unneeded `privileged`/root/host mounts on containers? |
| Data | OSS private with Block Public Access? RDS/OSS encrypted and access-tested? |
| Application | Object-level AuthZ, auth/token checks, input validation, file uploads, and abuse tested? |
| Supply chain | SAST/SCA/SBOM/image/IaC/secret scans bound to the exact release? |
| Audit | ActionTrail, SLS, app logs, and security alerts active with assigned owners? |
| Recovery | RPO/RTO, backup restores, secret rotation, and rollbacks tested? |
| Risk | All blockers fixed? Remaining findings have owners, due dates, and valid approvals? |
| Release | Version, evidence, approvers, rollout guardrails, and post-release review confirmed? |

## 18. Self-Check Questions

1. Why is a Security Center report showing zero alerts insufficient to confirm an application is secure?
2. How do RAM policy management, Kubernetes RBAC, and OSS object access permissions differ?
3. If an OSS bucket is private yet the API signs URLs for any invoice ID, what vulnerability remains?
4. Why run negative permission tests instead of just inspecting policies in the console?
5. At which distinct layers do Security Groups and Kubernetes NetworkPolicies filter traffic?
6. If a JWT has a valid signature yet the wrong `audience`, how must the API handle it?
7. When SCA/SAST flags a CVE in an unreached dependency, what must a reviewer verify before lowering priority?
8. If scanners show clean results yet production runs a different image digest, is the gate still valid?
9. Does an application with automated backups but zero restore tests satisfy recovery requirements?
10. Can ActionTrail management events replace all OSS object access logs / data events?
11. Who is authorized to accept residual risk, and what fields must an exception record contain?
12. If a Security Group is widened after a GO decision, how must the review be handled?
13. How does broken monitoring on release day impact the go/no-go decision?
14. After fixing a P0 issue, why must valid flows also be retested before closing the finding?
15. How do you prevent security assessments from leaking secrets in config screenshots and command outputs?

## References

- [Alibaba Cloud RAM — Best Practices for Identity and Access Control](https://www.alibabacloud.com/help/en/ram/product-overview/best-practices-for-identity-and-access-control): least privilege, AccessKeys, temporary credentials, and identity governance.
- [Alibaba Cloud ACK — Network Security](https://www.alibabacloud.com/help/en/ack/ack-edge/security-and-compliance/network-security): NetworkPolicy and Security Groups in workload defense.
- [Alibaba Cloud ACK — Host Security](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/host-security): host hardening, Security Center, container baselines.
- [Alibaba Cloud OSS — Block Public Access](https://www.alibabacloud.com/help/en/oss/user-guide/block-public-access): blocking anonymous access and reviewing public policies.
- [Alibaba Cloud Security Center — Vulnerability Management](https://www.alibabacloud.com/help/en/security-center/user-guide/view-and-handle-vulnerabilities): vulnerability discovery, triage, and remediation.
- [Alibaba Cloud ActionTrail — Overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): management events, data events, and log delivery.
- [Alibaba Cloud Cloud Config — Rule Definition](https://www.alibabacloud.com/help/en/cloud-config/latest/rule-definition-and-implementation): evaluating configurations against compliance rules.
- [Alibaba Cloud WAF — What Is WAF](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/product-overview/what-is-waf): HTTP/HTTPS traffic protection.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/): structuring application security requirements and tests.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x00-header/): key API security risk categories.
- [NIST SP 800-53 Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): reference catalog of security and privacy controls.
- [Kubernetes — Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/): checklist for hardening Kubernetes workloads and clusters.
