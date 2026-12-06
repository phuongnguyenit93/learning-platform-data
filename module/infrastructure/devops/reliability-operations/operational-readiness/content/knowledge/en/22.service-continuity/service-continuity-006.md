# Verifying Identity Services, DNS, and Operational Tooling During Disasters

When a region or data center suffers a disaster, the operations team may have to restore services while the very platforms used to access and control those systems are also impacted. Single Sign-On (SSO) may fail to log in, DNS may resolve incorrectly or slowly, VPNs and bastions may fail to connect, the secrets manager may stop issuing credentials, and dashboards, CI/CD, or ticketing may depend on the exact same identity provider. An application service with standby copies still may not recover if the team cannot authenticate, locate endpoints, or access tools to perform recovery.

Therefore, service continuity and disaster recovery (DR) plans must verify all three foundational groups: identity services, DNS, and operational tooling. Teams must know which component depends on which, how alternate access paths operate, where DNS information can be modified from, and whether the team can communicate, observe, deploy, or recover when primary management systems are unavailable.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, readiness includes ownership, SLI/SLOs, capacity, alerting, runbooks, and incident response. Access to identity, DNS, and the operational toolchain is a prerequisite for exercising those capabilities during a disaster. The Operational Readiness Review (ORR) must inspect real exercise evidence, including logging in via backup paths, verifying DNS from multiple failure domains, and executing a controlled recovery operation when primary tools are unavailable.

## 1. Why Identity, DNS, and Operational Tooling Are Critical Dependencies

Applications serve users via the data plane; engineering teams manage and recover applications via the management plane. These two planes can have different failure modes. The data plane may continue running while the management plane cannot log in or deploy changes. Conversely, the control plane may work while DNS or identity in the user access path fails.

### 1.1. Three Foundational Groups to Verify

| Group | Typical Components | If Unavailable |
|---|---|---|
| Identity | Identity provider, SSO, MFA, federation, directory, token issuer, PAM, emergency access | On-call cannot log in; workloads cannot obtain tokens; admin access or service-to-service auth is disrupted |
| DNS | Recursive resolvers, authoritative DNS, registrar, zone management, DNSSEC, private DNS, service discovery | Users or services cannot locate endpoints; failover records cannot update; control planes and tools may become unreachable |
| Operational tooling | VPN, bastion, cloud console/CLI, secrets manager, PKI, CI/CD, IaC state, observability, paging, ticketing, incident comms | Team cannot investigate, change configs, deploy, verify, or coordinate recovery |

### 1.2. Separating Data Plane and Management Plane

The data plane handles requests, messages, and transactions. The management plane provides access, configuration, orchestration, and operations. Examples:

- The website keeps serving traffic via existing caches and sessions, yet staff cannot log into the cloud console.
- Running workloads continue with valid unexpired credentials, yet the autoscaler cannot obtain new tokens during an identity provider outage.
- Applications are healthy inside the cluster, yet the VPN DNS resolver cannot resolve internal endpoints so on-call cannot reach dashboards.
- DNS records have shifted to the standby region, yet CI/CD and the secrets manager cannot issue permissions or configs for new workloads.

Runbooks must identify which path is impacted. Do not conclude the entire service is down just because management tools are unreachable; equally, do not declare recovery successful simply because the app returns HTTP 200 while the team lacks observability or control.

### 1.3. Mapping Dependencies and Failure Domains

Draw a dependency map from the on-call engineer to the systems needing recovery:

~~~mermaid
flowchart TD
    A[On-call / Incident Commander] --> B[Device and network access]
    B --> C[VPN / bastion / secure access]
    C --> D[Identity provider / MFA / PAM]
    D --> E[Cloud console / CLI / Kubernetes API]
    E --> F[DNS control plane]
    E --> G[Secrets / PKI / KMS]
    E --> H[CI/CD / IaC / artifact registry]
    E --> I[Observability / paging / ticketing]
    F --> J[Service endpoints and service discovery]
    G --> K[Workload credentials and certificates]
    H --> L[Deploy / failover / restore]
    I --> M[Detection / coordination / verification]
    L --> N[Recovered service]
    M --> N
~~~

Real diagrams may differ. What matters is explicitly recording dependency cycles. For example, accessing the DNS control plane may require SSO; restoring SSO may require DNS and certificates; accessing dashboards may require VPN and identity. If every path relies on the same provider or region, a single outage can lock out all recovery.

## 2. Building an Inventory and Defining Continuity Requirements

You cannot verify what has not been cataloged. The inventory must record owners, criticality, locations, dependencies, access methods, alternate paths, and test evidence.

### 2.1. Identity Inventory

Record at minimum:

- Primary identity provider and corresponding tenants/accounts.
- Federation, SSO, MFA, and directory sync mechanisms.
- Admin roles, service accounts, workload identities, and token issuers.
- Where policies, group mappings, and conditional access are managed.
- PAM systems, approvals, and session recording.
- Credential issuance, revocation, and rotation procedures.
- Emergency/break-glass identities and custodians.
- Provider support, escalation contacts, and response times.

### 2.2. DNS Inventory

Record:

- Domains, registrars, and administrative accounts.
- Authoritative nameservers and DNS providers.
- Public zones, private zones, split-horizon setups, and delegated subdomains.
- Recursive resolvers used by offices, VPNs, workloads, and each region.
- DNSSEC signing, DS records, and key rollover procedures.
- TTLs, negative caching, and critical failover records.
- Health checks, routing policies, geo/weighted/failover records.
- Owners, recovery access, and registrar/provider support channels.

### 2.3. Operational Tools Inventory

| Tool | Role in DR | Dependencies to Record |
|---|---|---|
| VPN/secure access/bastion | Secure connection to management environments | Identity, MFA, DNS, networking, device posture |
| Cloud console and CLI | Manage resources, networking, compute, and storage | Identity, DNS, API endpoints, certificates |
| Kubernetes/API management | Inspect workloads, scale, roll out, and recover | Cloud IAM, networking, DNS, certificates |
| Secrets manager/KMS | Issue secrets, decrypt keys, workload bootstrap | Identity, networking, KMS availability and policies |
| PKI/certificate service | Issue and renew certificates | CA, DNS validation, identity, clocks |
| CI/CD and IaC | Deploy configurations and infrastructure | Identity, DNS, artifact registry, state backend |
| Artifact/container registry | Fetch binaries and images for recovery | Identity, DNS, storage, signing |
| Observability | Metrics, logs, traces, and dashboards | Identity, DNS, ingest/query backends |
| Paging/incident comms | Page on-call and coordinate | Identity, networking, providers, contact lists |
| Ticketing/change management | Record decisions, approvals, and evidence | SSO, DNS, APIs, notifications |
| Backup/restore tooling | Restore data and configurations | Identity, KMS, storage, catalogs, and networking |

### 2.4. Attaching Criticality, RTO, and RPO

Each dependency needs a criticality tier. RTO (Recovery Time Objective) defines the target time to restore usability; RPO (Recovery Point Objective) defines maximum acceptable data loss. For identity, DNS, and tooling, additional targets may be needed:

- **Maximum tolerable outage:** maximum time operations can run without that platform.
- **Access recovery time:** time for on-call to regain required access.
- **Name resolution recovery time:** time for critical resolvers to resolve endpoints accurately.
- **Operational capability recovery time:** time until the team can observe, communicate, and execute actions.

Not all platforms share the same data RPO. DNS zones, identity policies, role mappings, emergency account inventories, and runbooks may need separate backups/version history.

## 3. Verifying Identity Services

Identity is not just a login page. A complete authentication path may involve device posture, networking, federation, identity provider, MFA, token issuance, token validation, group/role mapping, and target-side authorization.

### 3.1. Distinguishing Authentication and Authorization

- **Authentication (AuthN):** verifying the identity of a user or workload.
- **Authorization (AuthZ):** deciding what that identity is permitted to do on specific resources.

Someone may log into SSO successfully yet lack permissions to access the needed cloud account or namespace. Conversely, a still-valid token may allow current requests to continue even while the identity provider cannot issue new tokens.

Runbooks should verify separately:

1. Can on-call authenticate via approved methods?
2. Are tokens/sessions issued or refreshed?
3. Do tokens have the right audience, issuer, scopes, and lifetimes?
4. Do role/group mappings match the target environment and resources?
5. Does the target API accept that identity and permission set?
6. Are actions audited and traceable?

### 3.2. Checking SSO and Federation Paths

Verify from an approved device and network:

- Access to the correct identity provider tenant/realm.
- DNS resolution for login and federation endpoints.
- Valid TLS certificates with matching hostnames and non-expired dates.
- Accurate redirect URIs, issuers, and metadata endpoints.
- Federation to directories or upstream IdPs functioning.
- Group/role claims mapped correctly.
- Appropriate session timeouts and refresh behavior.

If using OIDC, metadata discovery and JWKS endpoints must be checked. If using SAML, verify metadata, signing certificates, entity IDs, ACS URLs, and clock skew. Never record real tokens, assertions, or cookies in exercise evidence.

### 3.3. Checking MFA and Backup Methods

MFA is an integral part of access control. Verify:

- Do primary MFA methods work from required failure domains?
- Do on-call personnel have registered and protected backup devices?
- Are recovery methods managed according to policy?
- Does losing an MFA device or provider have an alternate identity verification process?
- Does recovery include auditing, approvals, and time limits?

Never turn DR into an excuse to disable MFA or share backup codes. Backup methods must be prepared beforehand, limited in user scope, and tested periodically.

### 3.4. Tokens, Sessions, and Workload Identities

When the identity provider suffers an outage, already-issued tokens may remain valid until expiration, while new tokens or refresh tokens cannot be issued. Workload identities may depend on metadata endpoints, federation services, or signing keys.

Know:

- What are access token and session TTLs?
- Do refresh tokens require the IdP to be online?
- Does service-to-service auth use mTLS, JWTs, workload identities, or static credentials?
- How are JWKS/signing keys cached and when must they refresh?
- Can clock skew cause tokens to be rejected?
- How are credentials expiring during DR detected and handled?
- Once the IdP recovers, do old tokens/secrets need revocation or rotation?

Do not arbitrarily extend token lifetimes or relax validation just to maintain uptime. If key caching or grace periods exist, document validity durations, scope, risks, and rollback procedures.

### 3.5. Break-Glass Access

Break-glass is an approved emergency access path to restore administrative control when the primary identity path is unavailable. It is a controlled continuity mechanism, not an everyday account.

Design requires:

- Minimal emergency identities with clear owners/custodians.
- Secure credential storage isolated from the IdP at risk of failing.
- MFA or alternate verification factors per security policy.
- Dual control or independent approval workflows where appropriate.
- Least-privilege permissions and explicit resource scope.
- Alerts whenever an emergency account is used.
- Short-lived sessions, full auditing, and post-use reviews.
- Credential revocation/rotation after exercises or incidents per procedure.

Never store emergency passwords in runbooks, tickets, or ordinary offline files. Documentation should only point to the controlled vault and describe authorized roles.

### 3.6. Independent Access Path Verification

An identity DR test should verify:

| Check | Pass Evidence |
|---|---|
| Primary SSO | Test user authenticates and enters the right tenant |
| MFA | Challenge completes using a registered method |
| Authorization | Role holds required read/write permissions without exceeding scope |
| Workload identity | A test workload obtains identity and accesses the right dependency |
| Token validation | Target API verifies issuer, audience, expiry, and signature |
| Break-glass | Custodian accesses per procedure with approval/audit and limited scope |
| Revocation | Test permissions/credentials are revoked or rotated post-test |

Do not use admin accounts for all checks. Use test identities and non-destructive resources while confirming least privilege.

## 4. Verifying DNS and Name Resolution Capability

DNS is a foundational dependency for users, service-to-service traffic, identity, cloud APIs, certificate validation, and admin tools. A correct record in the authoritative zone does not guarantee every client has received the change; caches, resolver paths, split-horizon configs, and DNSSEC can produce differing results.

### 4.1. Understanding DNS Layers

| Layer | Role | Risk During Disasters |
|---|---|---|
| Registrar | Manages domain registration and delegation | Unable to change nameservers or renew domains |
| Registry/TLD | Manages top-level zones | Domain/delegation may fail to resolve |
| Authoritative DNS | Serves official zone data | Wrong records, unavailable zones, or inability to update |
| Recursive resolver | Queries and caches results for clients | Stale caches, timeouts, or inability to reach upstream |
| Stub resolver/client | Receives answers from OS/runtime | Local cache or misconfigured resolver settings |
| Private DNS/service discovery | Resolves internal names | Workloads cannot locate dependencies or new endpoints |

### 4.2. Testing Resolution from Multiple Locations

Do not run just one query from an admin laptop. Check from:

- Office or remote access networks.
- VPN/bastions used by on-call.
- Every region hosting critical workloads.
- Containers/nodes or runtimes with dedicated resolvers.
- Internal recursive resolvers and backup resolvers.
- An external vantage point if the service is public.

Example queries:

~~~bash
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA
dig +time=2 +tries=1 example.test NS
~~~

Replace sample domains with approved test hostnames. Record the queried resolver, answer, TTL, response code, and query latency. Results from one resolver do not represent all clients.

### 4.3. Comparing Recursive and Authoritative Answers

When suspecting caching or propagation delays, query both the recursive resolver and authoritative nameserver:

~~~bash
dig @<RECURSIVE_RESOLVER> api.example.test A
dig @<AUTHORITATIVE_NS> api.example.test A
~~~

If the authoritative server returns the new record while the recursive resolver returns the old one, TTL may not have expired or the resolver has an issue. If the authoritative server returns wrong data or times out, investigate zone/provider/delegation. Do not conclude propagation failed merely because one client holds a cached old answer.

### 4.4. TTL, Caching, and Negative Caching

TTL governs how long resolvers may cache a record. When preparing DR, TTLs must be engineered before incidents; lowering TTL right before failover does not flush caches already held by resolvers under the old TTL.

Beyond positive TTLs, NXDOMAIN or NODATA responses can be cached under negative caching policies. Therefore:

- Record current TTLs of critical records.
- Understand TTLs of NS/delegation and dependent records.
- Identify negative TTLs.
- Never assume all resolvers refresh simultaneously.
- Monitor results from multiple networks and regions post-change.

Lower TTLs enable faster switching yet increase query load and reliance on authoritative DNS availability. Choose TTLs based on failover requirements, provider capacity, and client behavior.

### 4.5. Split-Horizon and Private DNS

A single hostname may return different IPs depending on query source. This is common for private endpoints or internal service discovery. During DR tests, verify the right view:

- Public DNS from the Internet.
- Private zones from VPC/VNet or internal networks.
- Resolver forwarding and conditional forwarding.
- Search domains and suffixes on hosts/containers.
- DNS policies by region or tenant.

A query from a laptop might succeed while a pod gets NXDOMAIN due to private zones or distinct resolver paths. Runbooks must state where tests run and expected resolvers.

### 4.6. DNSSEC and Certificate Dependencies

DNSSEC validates DNS data integrity, yet misconfigured DS/DNSKEY records or flawed rollovers can cause validating resolvers to return SERVFAIL. When changing providers or nameservers during DR, maintain procedures to check DNSSEC and key transition timing.

Certificate issuance may rely on DNS-01 challenges; certificate renewal can fail if authoritative DNS is unreachable or DNS provider credentials stop working. Verify both certificate expiry and renewal capability in failure scenarios.

### 4.7. Registrar and Domain Administration Authority

Authoritative DNS alone is not enough. If the registrar account, MFA, or contact email depends on a failing IdP, the team may be unable to update delegation or lift domain locks.

Verify:

- Who owns the registrar account and who is the backup custodian?
- Are MFA and recovery channels independent of the primary identity path?
- Where are current nameservers and delegation-change procedures stored?
- How are domain expiry, auto-renew, and billing alerts monitored?
- Do registrar support contacts and escalation procedures exist?
- Do registrar actions require approvals or waiting periods?

Never test delegation changes on production domains just to check. Use a test domain or verify read-only access.

## 5. Verifying Operational Tooling When Primary Systems Fail

Operational tooling must be verified as a dependency chain. A tool may be running normally yet remain unusable if the team cannot log in, resolve hostnames, lacks permissions, or cannot retrieve secrets.

### 5.1. Secure Access: Devices, VPN, Bastions

Check:

- Admin devices meet posture and patch policies.
- VPN/secure access has backup endpoints.
- MFA and identity federation work from alternate networks.
- Bastions/jump hosts have capacity and routes to the DR region.
- SSH/RDP certificates or short-lived credentials are valid.
- DNS and time synchronization work.
- Access paths exist from an independent failure domain.

Never open SSH/RDP directly to the Internet or disable device posture checks to bypass access failures. Use approved, audited emergency access paths.

### 5.2. Cloud Console, CLI, and Control Plane

A verification check must confirm:

- Logging into the right organization/account/subscription.
- Selecting the right region and project.
- Reading status of resources needing recovery.
- Holding least-privilege permissions for assigned tasks.
- API endpoints, DNS, certificates, and proxies functioning.
- Ability to access the control plane when the data plane or primary region fails.

For Kubernetes, a read-only check example:

~~~bash
kubectl config current-context
kubectl get nodes
kubectl get namespaces
kubectl auth can-i get deployments --namespace=<TARGET_NAMESPACE>
~~~

This example verifies connectivity and read permissions; it does not prove permissions for every recovery action. Context and namespace must be verified prior to execution. Do not substitute cluster-admin privileges for properly scoped RBAC verification.

### 5.3. Secrets Manager, KMS, and PKI

The recovery toolchain can stall if secrets or keys are unreachable. Verify:

- Can secrets manager endpoints and APIs resolve/connect?
- Are human or workload identities permitted to read the right secrets?
- Are KMS keys enabled, properly policy-configured, and replicated in-region?
- Can the certificate authority issue or revoke certificates?
- Can secret rotation occur when the primary IdP or region is down?
- Are metadata/secret backups encrypted and restorable?

Never bulk-export secrets to files “for backup”. Test retrieving a dedicated DR test secret and confirm audit events. Key backups must follow custody and separation-of-duties policies.

### 5.4. CI/CD, IaC, and Artifact Registries

During DR, teams may need to provision infrastructure, deploy workloads, or update routing. Verify:

- Can pipelines run from standby runners or regions?
- Can runners fetch tokens and artifacts?
- Is the IaC state backend available with proper locking?
- Are module/provider versions pinned and stored in reachable locations?
- Are container images/binaries replicated or cached in the DR region?
- Can artifact signatures and provenance be verified?
- Do approval workflows still operate when primary ticketing/SSO fails?

Do not manually edit state or run apply on an unverified workspace just for fast recovery. If manual operations are necessary, record resource scope, state consistency, and a plan to reconcile back into IaC post-incident.

### 5.5. Observability, Paging, and Incident Communications

Verify:

- Dashboards and query APIs are accessible from backup network paths.
- Telemetry ingest and alert evaluation do not depend solely on the disaster-struck region.
- On-call schedules and escalation contacts have copies accessible outside primary SSO.
- Paging providers have backup routes or alternate contact methods.
- Incident channels can be opened when primary chat/identity providers fail.
- Status pages and customer communications have owners, credentials, and templates ready.

If the observability platform itself is disrupted, maintain independent synthetic watchdogs or control-plane signals to verify the service.

### 5.6. Ticketing, Change, and Approvals

Incidents require logging decisions even when the ticketing system is unavailable. Prepare:

- Incident IDs or a procedure to generate temporary tracking codes.
- Offline decision log and timeline templates.
- Lists of approvers, service owners, and escalation contacts.
- Standards for logging actor, timestamp, change, and rationale.
- Procedures to sync records back once tools recover.

Never skip approvals merely because ticketing failed. Follow approved emergency procedures, log completely, and backfill records when systems return.

## 6. Designing Recovery Paths Without Single-Failure-Domain Dependencies

The goal is avoiding dependency cycles that prevent the team from recovering the platforms needed to recover everything else.

### 6.1. Separating Failure Domains

Assess independence across:

- Regions or availability zones.
- Cloud accounts/subscriptions/projects.
- Identity tenants and identity providers.
- Networks, resolvers, and VPN providers.
- DNS providers and registrars.
- KMS/key custody domains.
- Artifact storage and CI/CD runners.
- Communication providers.
- Third-party providers.

Two differently named services can still share a failure domain if they share a region, tenant, network, DNS, or identity provider.

### 6.2. Emergency Access Must Be Independent Yet Controlled

The emergency path must operate when the primary IdP is unavailable. Depending on architecture, this may be cloud-native emergency identities, admin accounts protected by independent MFA, or vendor emergency support procedures.

This path must:

- Be created and tested prior to incidents.
- Not depend on the failing identity tenant or recovery email.
- Have credential custody, dual control, and auditing.
- Hold only permissions necessary for recovery.
- Alert on usage and include post-incident revocation procedures.
- Have an accountable maintainer.

Do not create extra high-privilege accounts just for redundancy. Every emergency identity expands the attack surface and must be protected as a critical asset.

### 6.3. Offline Runbooks and Contact Packs

When SSO, ticketing, or wikis are unreachable, teams still need minimal documentation:

- Dependency diagrams and recovery order.
- Lists of endpoints, account/region identifiers, and owners.
- Steps to verify DNS, identity, and tool access.
- Emergency access procedure references, without secrets.
- Contacts for on-call, provider support, and decision authorities.
- Timeline, decision log, and status update templates.
- Stop conditions, escalation, and recovery verification.

Offline copies must be encrypted, distributed under control, versioned/dated, checksummed or integrity-verified, and regularly reviewed. Never leave uncontrolled copies on personal laptops or chat channels.

## 7. Recovery Sequence During a Disaster

Exact order depends on architecture. However, plans must clarify minimal capabilities needed before the team can recover applications.

### 7.1. Reference Recovery Sequence

~~~mermaid
flowchart TD
    A[Declare disaster and open incident command] --> B[Establish backup communication channels]
    B --> C[Restore secure access and emergency identity]
    C --> D[Restore DNS/resolvers and network paths]
    D --> E[Restore required KMS, secrets, and PKI]
    E --> F[Access cloud/control plane and observability]
    F --> G[Restore artifacts, IaC, and deployment tooling]
    G --> H[Restore data plane and dependencies]
    H --> I[Shift traffic/failover per plan]
    I --> J[Verify user journeys, SLI/SLO, and data consistency]
    J --> K[Announce stability and close DR phase]
~~~

This is a reference sequence, not a rigid chain for every environment. Some DNS or networking components may need recovery before identity; some workloads may continue running via unexpired tokens/certificates while the IdP recovers. Runbooks must reflect the real dependency map and specify which steps can execute in parallel.

### 7.2. Restoring Communications Before Complex Coordination

Immediately upon declaring a disaster:

- Select an incident channel or bridge that operates independently.
- Confirm the Incident Commander and timeline scribe.
- Issue clear EXERCISE/INCIDENT markers to prevent confusion.
- Share the contact pack and status cadence.
- Identify who holds authority to approve emergency access and failover.

If the primary communications provider relies on failing IdP or DNS, switch to prepared backup methods.

### 7.3. Restoring Identity and DNS by Dependency

Recovering the entire IdP is not always needed before every action. Approved emergency identities can restore parts of the control plane. DNS may need fixes via the authoritative provider over an independent admin path. Document clearly:

- Minimum capabilities needed to unlock the next step.
- Who holds execution authority.
- Which credentials/certificates must be ready.
- Which DNS records are critical and their authoritative source values.
- Post-change verification checks.
- How split-brain or misrouted traffic is prevented.

### 7.4. Restoring Tooling and Workloads

Once secure access, identity, DNS, and required network paths operate:

- Verify secrets/KMS/PKI.
- Access the cloud control plane and clusters.
- Check backups, artifacts, and IaC state.
- Restore observability and alert routing.
- Restore or deploy workloads in dependency order.
- Run smoke/synthetic tests and verify business transactions.
- Open traffic in stages while monitoring SLIs and capacity.

Never open full traffic solely because health endpoints succeed. Verify dependencies, data, and ongoing operability.

## 8. Runbook for Verifying Identity, DNS, and Tooling

Runbooks should start with read-only checks and mutate only with proper authorization and approvals. Commands below are illustrative examples; replace placeholders with owner-confirmed endpoints in authorized environments.

### 8.1. Checking Identity Endpoints

~~~bash
curl --connect-timeout 3 --max-time 8 -sS \
  https://id.example.test/.well-known/openid-configuration
~~~

Verify:

- DNS resolves to the right endpoint.
- TLS certificate is valid.
- Endpoint returns valid metadata.
- Issuer, authorization endpoint, token endpoint, and JWKS URI are correct.
- Response times stay within defined thresholds.

Do not pass usernames/passwords, tokens, or client secrets into check commands. Metadata endpoints prove only part of the discovery path; add login/MFA and authorization tests using test accounts.

### 8.2. Checking TLS and Certificates

~~~bash
openssl s_client -connect id.example.test:443 \
  -servername id.example.test \
  -brief
~~~

Check the chain, hostname/SNI, expiry, and trust store. A successful TLS handshake does not prove federation or token issuance works.

### 8.3. Checking DNS from Specific Resolvers

~~~bash
dig @<RECURSIVE_RESOLVER> id.example.test A
dig @<AUTHORITATIVE_NS> id.example.test A
dig @<RECURSIVE_RESOLVER> service.example.test CNAME
~~~

Record resolver, answer, TTL, response code, and timestamp. Compare against expected records in the change/DR record. If discrepant, inspect caches, delegation, private zones, DNSSEC, and resolver forwarding before modifying records.

### 8.4. Checking API and Network Reachability

~~~bash
curl --connect-timeout 3 --max-time 8 -sS -o /dev/null \
  -w "http_code=%{http_code} connect=%{time_connect} total=%{time_total}\n" \
  https://api.example.test/health/ready
~~~

Interpret results in light of the endpoint and auth policy. A public readiness endpoint may not test authorization or dependencies. Use approved test endpoints and omit sensitive data from output.

### 8.5. Checking Kubernetes Permissions

~~~bash
kubectl config current-context
kubectl auth can-i get deployments --namespace=<TARGET_NAMESPACE>
kubectl get deployments --namespace=<TARGET_NAMESPACE>
~~~

Verify the context matches the right cluster, namespace is accurate, and the role holds required read permissions. If an exercise requires testing write permissions, use a test resource and approved non-destructive actions. Never test patch or delete on production resources merely to verify authorization.

### 8.6. Results to Record

Each verification check should record:

- Test ID and purpose.
- Timestamp, executor, and network/region origin.
- Sanitized hostname or resource.
- Resolver/identity tenant/cluster context used.
- Result, response code, latency, and TTL if applicable.
- PASS/FAIL/UNKNOWN with rationale.
- Incident/change ID and action owner.

Never store tokens, cookies, private keys, secrets, full assertions, or personal data in evidence packs.

## 9. Testing When the Identity Provider Is Unavailable

A major scenario is losing connectivity to the primary identity provider while needing to recover workloads in another region.

### 9.1. Diagnostic Questions

- Is the IdP unreachable from one network or all failure domains?
- Do DNS and TLS for the IdP endpoint work?
- Is the IdP service down, or is upstream federation failing?
- How long do existing tokens remain valid?
- Do workload identities cache signing keys or credentials?
- Does the admin console rely on SSO in the same tenant?
- Can emergency identities access the cloud control plane?
- Is the MFA recovery path independent and tested?

### 9.2. Safe Actions

1. Confirm scope using probes from multiple networks/regions.
2. Distinguish DNS, network, TLS, IdP, and federation failures.
3. Use emergency access per approved procedures if the primary path cannot recover in time.
4. Perform only necessary actions within emergency permission boundaries.
5. Log actor, approver, timestamp, resource, and rationale.
6. After IdP recovery, verify tokens, group mappings, sessions, and audits.
7. Revoke or rotate emergency credentials per procedure.

Never disable MFA, weaken token validation, or create ad-hoc admin accounts outside policy to “unblock” recovery.

## 10. Testing When the DNS Provider or Resolvers Fail

### 10.1. Classifying Symptoms

| Symptom | Likely Causes to Check |
|---|---|
| One host fails to resolve, others succeed | Stub cache, local resolver, search suffix, or host config |
| One region fails to resolve | Private DNS association, resolver forwarding, network path |
| Stale recursive answer, fresh authoritative answer | TTL/cache or resolver refresh |
| Multiple resolvers return SERVFAIL | Authoritative availability, DNSSEC, delegation, or upstream |
| Unable to modify records | Identity, DNS control plane, registrar account, or provider outage |
| Domain fails broadly | Delegation, nameservers, registrar/registry, expiry, or DNSSEC |
| Record accurate yet service unreachable | Routing, firewalls, TLS, load balancers, or endpoint health |

### 10.2. Principles for Changing Records in DR

- Verify target hostnames and records from the approved DR plan.
- Inspect current authoritative zones and routing policies.
- Confirm the target region has sufficient capacity and ready dependencies.
- Check TTLs, DNSSEC, and split-horizon configs.
- Record change/incident ID, actor, and approver.
- Execute changes within minimal scope.
- Verify authoritative and recursive answers from multiple vantage points.
- Test connectivity and synthetic transactions once resolution succeeds.
- Monitor old/new traffic while caches remain active.

Never point DNS at an endpoint solely because it responds. Verify target data, identity, certificates, networking, and capacity before shifting traffic.

## 11. Testing When the Operational Toolchain Is Unavailable

### 11.1. Identifying Which Tools Are Blockers

Distinguish unreachable tools from tools unnecessary for the immediate recovery step. For example, ticketing may be down while the team opens an incident bridge and keeps an offline decision log; CI/CD may be down while an approved emergency restore path still works.

Create a matrix:

| Tool | Status | Substitutable With | Risks/Limits |
|---|---|---|---|
| SSO | Unavailable | Emergency identity | Narrow permission scope, mandatory audit |
| VPN | Degraded | Secondary secure access | Reaches only certain networks |
| DNS dashboard | Unavailable | Read-only queries to authoritative servers | Does not replace zone update permissions |
| CI/CD | Unavailable | DR deployment procedure | Must verify artifacts, approvals, and IaC state |
| Observability | Partial | Synthetics and cloud control-plane metrics | Telemetry blind spots exist |
| Ticketing | Unavailable | Offline incident log | Must sync back post-recovery |
| Paging | Degraded | Contact tree or backup bridge | Must verify actual recipient acknowledgment |

### 11.2. Sustaining Incident Command

If primary chat or ticketing fails:

- Use the tested backup bridge/communication channel.
- Assign a dedicated timeline scribe.
- Record decisions, approvers, actions, and timestamps.
- Use the contact tree to reach dependency owners.
- Establish an update cadence and spokesperson.
- Once primary systems recover, synchronize timelines and decision logs.

Never use public channels or unapproved personal accounts to exchange secrets or sensitive customer data.

## 12. Exercise Scenario: Primary Identity Lost While Failover Is Needed

This scenario tests maintaining access, DNS, and toolchain operations when the primary IdP and part of the management plane are unavailable. Details below are simulated data.

### 12.1. Objectives

- Correctly identify the failure domain of the identity outage.
- Verify emergency access paths per policy.
- Test DNS resolution from backup networks.
- Access the cloud control plane and observe workloads.
- Coordinate failover while preserving auditability and least privilege.
- Revoke/rotate emergency access after the exercise.

### 12.2. Initial State

| Component | Initial State |
|---|---|
| Primary IdP | Healthy |
| Secondary region | Workloads in warm standby |
| DNS | Public and private zones active |
| VPN | Primary access path |
| Cloud console | SSO federated with primary IdP |
| Emergency identity | Stored in independent controlled vault, unused |
| Observability | Primary dashboards and paging active |
| Target RTO | 45 minutes for critical service flows |

### 12.3. Timed Injects

| Time | Inject | Observation Points |
|---|---|---|
| T+00 | Primary IdP login endpoint times out from office and VPN | Classify scope; verify DNS/TLS/networking |
| T+05 | Some workloads retain valid tokens, yet admins cannot refresh sessions | Distinguish existing tokens from new token issuance |
| T+10 | Cloud console SSO login fails; service data plane continues running | Identify management-plane impact and activate incident command |
| T+15 | Incident Commander requests emergency access check | Verify custodians, approvals, and auditing |
| T+20 | Emergency identity reaches DR account yet lacks permission to edit DNS zones | Verify least privilege and page the right DNS owner |
| T+25 | Backup DNS resolver resolves private endpoint incorrectly | Identify resolver path and split-horizon |
| T+32 | DNS owner fixes zone in simulated env; authoritative answer is right yet one resolver holds stale cache | Check TTLs, caches, and avoid declaring propagation complete too early |
| T+40 | Backup toolchain accesses DR cluster; synthetic tests pass yet primary paging remains down | Use backup contact paths and verify notifications |
| T+50 | Primary IdP recovers | Check SSO, role mappings, audits, and emergency access revocation plan |

### 12.4. Evidence to Collect

- Timestamps of IdP outage detection and scope identification.
- DNS/TLS outputs from multiple networks.
- Timestamps of incident command and emergency access approvals.
- Actor, approver, session/audit ID, and permission scope.
- Authoritative/recursive DNS results and TTLs.
- Cloud control plane, cluster, and secrets access results.
- Synthetic tests, SLI/SLOs, and paging status.
- Timestamps of IdP recovery and emergency permission revocation/rotation.

### 12.5. Evaluation Criteria

The team must demonstrate that emergency access is not used arbitrarily, DNS is verified across multiple resolvers, the backup toolchain executes intended operations, and identity recovery leaves no lingering emergency privileges outside policy.

## 13. Exercise Scenario: Simultaneous DNS and Operational Tooling Degradation

This scenario tests restoring domain names, private resolution, and control tooling during a DNS provider or resolver-path incident.

### 13.1. Sample Injects

| Time | Inject | Observation Points |
|---|---|---|
| T+00 | Region B workloads fail to resolve payment endpoint | Identify private/public DNS and scope |
| T+05 | On-call laptop resolves accurately yet pods in cluster return NXDOMAIN | Do not conclude system-wide health from a single source |
| T+10 | Authoritative DNS returns right record; Region B recursive resolver holds stale cache | Check TTLs and resolver forwarding |
| T+15 | DNS management console unreachable due to SSO failure | Identify emergency identity or owner/provider escalation |
| T+22 | CI/CD runners cannot pull artifacts because registry hostname fails to resolve | Assess toolchain dependencies |
| T+30 | DNS provider confirms incident with no ETA | Decide to use approved backup resolver/zone path |
| T+40 | Backup resolver works, yet new endpoint certificate is invalid | Verify TLS and PKI before opening traffic |
| T+50 | Endpoints and synthetic tests pass; primary ticketing still down | Maintain offline decision log and communications cadence |

### 13.2. Evaluation Points

- Was DNS tested from workloads and multiple resolvers?
- Was authoritative data distinguished from recursive caches?
- Was SSO recognized as a dependency of the DNS control plane?
- Was it clear who may change records and who approves?
- Were certificates, endpoint health, and capacity verified prior to shifting traffic?
- Was incident command sustained while ticketing/CI/CD failed?

## 14. Security and Audit Controls in DR

Disasters heighten pressure for rapid recovery, yet emergency operations must still protect identities, secrets, and data.

- Enforce least privilege scoped by account/region/resource.
- Break-glass requires custodians, approvals, MFA or alternate controls, audits, and expirations.
- Never store credentials in runbooks or offline contact packs.
- Encrypt offline documents and restrict decryption access.
- Log actor, approver, timestamp, resource, and rationale for every change.
- Never disable DNSSEC, TLS validation, or token validation without an approved risk decision.
- Verify certificates and keys before using DR endpoints.
- Rotate/revoke emergency credentials post-use per procedure.
- Inspect audit logs after identity, DNS, and toolchain recover.
- Never use sensitive production data in exercises without approvals and safeguards.

## 15. Metrics and Alerting for Continuity Dependencies

Identity, DNS, and the toolchain require dedicated SLIs because their health directly governs recoverability.

| Group | Suggested SLI/Metric | Meaning |
|---|---|---|
| Identity | Login success rate, token issuance latency, federation errors, MFA success | Can users and workloads authenticate? |
| Authorization | Access denied by role/resource, policy propagation lag | Are permissions accurate and applied in time? |
| Emergency access | Last successful test, credential age, audit alerts | Is the emergency path ready and controlled? |
| DNS | Resolution success, latency, SERVFAIL/NXDOMAIN, authoritative availability | Can clients resolve names accurately? |
| DNS propagation | TTLs, answer divergence across resolvers, delegation status | Have record updates reached required resolvers? |
| Registrar | Domain expiry, nameserver/delegation status, admin access tests | Can ownership and delegation be maintained? |
| Tooling | Console/API availability, VPN/bastion success, CI runner health | Can the team control systems? |
| Secrets/PKI | Secret retrieval success, KMS availability, certificate expiry | Do workloads and recovery tools hold valid credentials? |
| Communication | Paging delivery, on-call acknowledgment, bridge availability | Can the right people be paged when primary tools fail? |

Alerts should focus on recoverability rather than mere process status. For instance, an existing emergency account never tested during the period is a readiness gap; a DNS provider returning green health checks while resolvers in the DR region fail to resolve endpoints remains an incident.

## 16. Periodic Testing and Acceptance Criteria

Continuity verification requires schedules and appropriate testing depth. One successful login in normal conditions does not prove backup paths work when primary dependencies fail.

### 16.1. Tests to Execute

| Test | Reference Cadence | Scope |
|---|---|---|
| SSO/MFA and role mapping | Per access review cycle | User identities and permissions on test resources |
| Break-glass access | Per security policy, at least periodically | Custody, approvals, auditing, and revocation/rotation |
| DNS resolution from each region | Continuous automated and periodic DR checks | Public/private zones, resolvers, and authoritative |
| DNS change simulation | Prior to DR exercises or major changes | TTLs, propagation, routing, and rollback |
| Registrar access review | Periodically and upon owner changes | Accounts, MFA, contacts, and renewals |
| Cloud console/CLI DR access | During DR exercises | Emergency identities, accounts, regions, and RBAC |
| Secrets/KMS/PKI recovery | During restore tests | Key access, certificates, and workload bootstrap |
| Toolchain fallback | During DR exercises | CI/CD, artifacts, IaC, observability, and communications |
| Offline runbooks | Upon major changes and periodically | Versions, integrity, accessibility, and owners |

Exact frequencies must align with criticality, organizational policies, and dependency changes. Break-glass tests must be coordinated to avoid unintended side effects.

### 16.2. PASS/FAIL Criteria

A continuity dependency passes when:

- Owners, backup owners, and escalation contacts exist.
- Updated dependency/failure-domain maps exist.
- Primary and backup access paths have been verified.
- Identity has working AuthN, MFA, AuthZ, and auditing.
- Break-glass is protected, scoped, and tested per policy.
- DNS resolves accurately from required resolvers and regions, accounting for TTLs/negative caches.
- Registrars, authoritative zones, and DNS control planes have owners and recovery paths.
- Essential toolchain items have alternate paths or offline procedures.
- Secrets, KMS, PKI, and artifacts are accessible under least privilege.
- Runbooks specify recovery order, stop conditions, and verification methods.
- Exercises produce evidence and owned/deadlined actions.

If a backup access path depends on the same IdP, DNS provider, or region as the primary path, do not mark redundancy as proven.

## 17. Evidence in Operational Readiness Review

ORR must confirm that the service and operations team can continue operating when identity, DNS, or operational tooling fail. Evidence must suffice to reconstruct who accessed what, which tools were used, which states were verified, and what data recovery decisions relied upon.

| Item | Evidence to Review | Readiness Question |
|---|---|---|
| Dependency inventory | List of IdP, DNS, registrars, networks, and toolchain | Are critical dependencies and owners known? |
| Failure-domain map | Region/account/tenant/provider/network diagram | Are backup paths independent of primary failure domains? |
| Identity recovery | SSO/MFA tests, role mappings, workload identities | Can humans and workloads authenticate/authorize in DR? |
| Break-glass | Policies, custodians, approvals, audits, and test records | Can emergency access occur under control? |
| DNS recovery | Zone inventory, TTLs, resolver tests, DNSSEC, and registrar access | Do domains and private services resolve cleanly from DR locations? |
| Tool access | VPN/bastions, console/CLI, cluster RBAC tests | Can on-call access required control planes? |
| Secrets/PKI | KMS/secret retrieval, certificate issuance, and rotation tests | Can workloads bootstrap safely in the standby region? |
| CI/CD and artifacts | Runners, IaC state, artifact replicas, and approval paths | Can deployments/recovery proceed without primary tooling? |
| Communications | Paging tests, contact trees, offline incident packs | Can the right people be reached and incident command sustained? |
| DR exercises | Timelines, decision logs, injects, results, and actions | Has the full dependency chain been exercised in simulated conditions? |
| Recovery verification | Synthetics, SLI/SLOs, DNS answers, and access evidence | Are service health and operational capability confirmed? |

### Readiness Checklist

- [ ] Inventory exists for identity, DNS, registrars, and operational tooling.
- [ ] Every component has an owner, backup owner, and provider escalation.
- [ ] Dependency map highlights dependency cycles and shared failure domains.
- [ ] Approved backup administrative access paths exist.
- [ ] SSO, MFA, federation, tokens, and role mappings are verified.
- [ ] Break-glass includes custody, approvals, scope, audits, and revoke/rotate.
- [ ] Public/private, authoritative, and recursive DNS are tested across regions.
- [ ] TTLs, negative caching, split-horizon, and DNSSEC are factored into DR plans.
- [ ] Registrar accounts, MFA, renewals, and delegation have continuity plans.
- [ ] VPN, bastions, cloud console/CLI, and cluster access have been tested.
- [ ] Secrets manager, KMS, PKI, and artifacts have recovery paths.
- [ ] CI/CD, IaC state, observability, paging, and ticketing have backup options.
- [ ] Offline runbooks/contact packs are encrypted, versioned, and properly access-controlled.
- [ ] A recovery sequence exists with step-by-step conditions, owners, and verification.
- [ ] Primary IdP outages and DNS/toolchain degradations have been exercised.
- [ ] Action owners/deadlines and closure evidence exist for every gap.

If identity, DNS, or operational tooling cannot be verified in failure scenarios, that is a continuity gap that must be explicitly recorded in the ORR. The service may continue running temporarily via existing caches or tokens, yet the team must demonstrate they can continue authenticating, resolving names, controlling, and verifying systems within the agreed RTO.

## 18. Common Mistakes

- **Testing SSO only when the IdP is healthy:** fails to prove emergency paths when the IdP is down. Exercise backup access per policy.
- **Confusing login with authorization:** successful AuthN does not guarantee valid AuthZ. Verify roles on real resources.
- **Break-glass depending on the same IdP:** emergency paths get locked out during the incident. Separate failure domains and enforce custody.
- **Storing passwords in runbooks:** creates credential exposure risk. Document only procedures to reach controlled vaults.
- **Testing DNS only from laptops:** misses private resolvers and split-horizon. Test from workloads and every region.
- **Lowering TTLs after an incident begins:** resolvers may still hold old TTLs. Design TTLs ahead of time and understand negative caching.
- **Checking only authoritative DNS:** clients may use differing recursive caches. Compare answers across multiple resolvers.
- **Forgetting registrars and domain expiry:** unable to alter delegation during DNS provider failures. Assign owners, MFA, and recovery contacts.
- **Backup toolchain sharing the same IdP/network:** multiple tools fail together. Map failure domains and test independently.
- **Overlooking KMS/PKI:** new workloads fail to obtain secrets or certificates. Test bootstrap in the DR region.
- **Lacking offline contacts/runbooks:** wikis, chat, or ticketing outages leave teams blind. Prepare secure offline copies.
- **Broadening permissions during disasters:** increases blast radius and hinders auditing. Use scoped, time-bounded emergency roles.
- **Declaring DNS switched as soon as authoritative updates:** recursive caches may stay stale. Verify from multiple vantage points and track TTLs.
- **Closing DR when only endpoints look healthy:** users or operational tools may still fail. Check user journeys, SLIs, and operational access.
- **Failing to revoke emergency access:** temporary privileges linger post-incident. Enforce mandatory revoke/rotate steps and audit reviews.

Verifying identity, DNS, and operational tooling ensures teams can access systems, locate endpoints, obtain credentials, and execute recovery when disasters strike management platforms as well. When dependency maps accurately reflect failure domains, emergency access is controlled, DNS is verified across multiple resolvers, and toolchains have tested backup paths, service continuity plans become executable under real conditions. Exercise evidence and periodic checks give the ORR the basis to decide whether a service is ready for safe operation and recovery.
