# Unexpected region access

Unexpected region access is a situation where an operation related to a cryptographic key appears from a region inconsistent with the deployment model, workload identity, data policy, or approved operational schedule. For example, a workload running solely in Singapore issues a `Decrypt` request against an endpoint in another region; a production key is called from a development region; or a principal accesses a key in a region not authorized by the organization.

In module SECURITY_KEY_MANAGEMENT_FUNDAMENTALS, detecting access from unexpected regions is part of key lifecycle auditing and monitoring. This signal may indicate compromised credentials, breached workloads, altered policies, or routing misconfigurations. However, an unusual region does not automatically prove an attack: multi-region keys, failovers, global services, NATs, proxies, and legitimate backup flows can all produce regional discrepancies. Region must be combined with principal, action, key resource, network source, timestamp, and business context.

## 1. What is Unexpected region access?

A key access event may be considered anomalous when the observed region differs from the expected region for that principal, key, or operation. "Region" can refer to several distinct concepts:

- **Request region:** region of the KMS/HSM endpoint or service receiving the API request.
- **Key region:** region where the key was created, is managed, or holds a copy/replica.
- **Workload region:** region where the application, VM, pod, or job is running.
- **Source region:** geographic region inferred from the request's IP address or network egress.
- **Data residency region:** region where data is permitted to be stored or processed by policy.

These regions do not necessarily match. An application in region A may call a KMS endpoint in region B per an approved architecture; a global endpoint may route to regional services; a multi-region key may hold replicas across multiple places. Therefore, events must specify which region is being referenced.

For example, a payment workload running in the Singapore region calling a production key via the Singapore endpoint is normal baseline behavior. If the same principal suddenly calls `Decrypt` through an endpoint in a non-allowlisted region, the event must be investigated. If the architecture configured DR in that region and a valid change request exists, the same behavior may be approved activity.

## 2. Why is key access from unexpected regions a concern?

An attacker holding workload credentials or IAM permissions can attempt to use the KMS from another environment to decrypt data keys, sign data, or access key resources outside expected scope. A request from an unfamiliar region can be the first clue that credentials were copied or a workload is being driven from elsewhere.

Monitoring region access supports:

- Detecting credentials or machine identities used outside their normal environment.
- Detecting overly broad policies permitting workloads to access keys from unapproved regions.
- Detecting unplanned architecture changes, failovers, or deployments.
- Verifying data residency requirements and data processing boundaries.
- Detecting sensitive operations such as `Decrypt`, `Sign`, `GenerateDataKey`, or key policy changes from anomalous sources.
- Supporting investigations by linking region with actor, key, action, source IP, and change records.

Anomalous access can carry higher impact if it involves production keys, sensitive data, or operations capable of revealing plaintext. Priority must account for key type and action, not region name alone.

## 3. Legitimate vs. suspicious causes

| Situation | Potentially legitimate when | Indicators warranting investigation |
|---|---|---|
| Disaster recovery/failover | Backup region was configured, approved, and tested | Failover lacks change/incident record or unfamiliar principal runs it |
| Multi-region key | Key replicas and cross-region permissions are explicitly designed | Requests target a region without replicas or outside policy |
| Global endpoint/service routing | Service docs confirm endpoint routes via another region | Actual region mismatches configuration or appears abruptly |
| NAT/proxy/VPN | Valid egress IP managed by the organization | New IP, unfamiliar proxy, or uncontrolled egress path |
| Backup/restore | Backup/restore job runs inside approved window | Off-schedule job, wrong principal, or overly broad key reads |
| Cloud provider maintenance | Authenticated operational notice and event exist | No notice exists or accompanied by unusual permission changes |
| Compromised credential | Not legitimate activity without approval | Same credential used simultaneously from multiple regions or devices |

Do not automatically allowlist a region simply because it appeared once. Every exception needs an explicit owner, purpose, principal, key resource, action, and expiration.

## 4. Data to collect from key access events

To analyze region access, audit events should provide sufficient context:

| Field | Meaning |
|---|---|
| Event ID and timestamp | Event identifier and occurrence time |
| Principal/workload identity | Authenticated identity calling the service |
| Action | Encrypt, Decrypt, GenerateDataKey, Sign, GetPublicKey, or policy change |
| Key ID and key version | Accessed key resource |
| Request region | Region of the endpoint processing the request |
| Key region/replica | Region managing the key or associated replica |
| Source IP/network | Observed IP, VPC endpoint, subnet, gateway, or network path |
| Workload metadata | Cluster, namespace, service account, instance, or job identity |
| Result | Success, denied, or error |
| User agent/client | SDK, service, or client version if available |
| Correlation/change ID | Link to deployment, failover, incident, or change request |

Not every provider supplies all fields. Store raw audit records under appropriate access controls, then normalize available fields. Never infer key region from source IP or workload region from principal name.

## 5. Building region baselines by principal and key

Baselines describe normal access regions and paths per workload, key, and operation type. A useful baseline does not merely say "this service is in region X"—it also documents fallback cases.

Example:

| Principal | Key/resource | Action | Expected region | Exceptions |
|---|---|---|---|---|
| payment-api-prod | payment-data-key | GenerateDataKey, Decrypt | Singapore | DR region only during approved incident |
| invoice-signing-prod | invoice-signing-key | Sign | Singapore | Disallowed from other regions |
| backup-worker-prod | backup-wrapping-key | Encrypt, Decrypt | Singapore | DR region during backup/restore window |
| reporting-job-stage | reporting-stage-key | Decrypt | Staging region | Disallowed from accessing production keys |

Baselines should be built from:

- Approved deployment architectures and data-flow diagrams.
- Key inventory, key policies, and supported replica/region lists.
- Workload identities and where workloads are authorized to run.
- Managed network egress, VPC endpoints, NAT gateways, and proxies.
- Backup, restore, rotation, deployment, and DR test schedules.
- Real audit logs across a sufficiently representative period.

Do not learn baselines automatically from all observed behavior. If an attacker already holds access and produces anomalous behavior, auto-adding that region to the baseline turns an attack into "normal". Baseline updates require review and change records.

## 6. Detecting anomalous access using multiple signals

Region is one signal, not standalone evidence. Detection rules should combine multiple attributes:

- Does the principal match the expected workload identity and audience/subject?
- Is the action within the workload's permitted scope?
- Does the key resource belong to the workload's environment, tenant, and data domain?
- Is the request region in the allowlist for that principal and key?
- Do source IP, VPC endpoint, or network egress match expectations?
- Does timing align with deployment, backup, or DR schedules?
- Were policy, grant, or credential changes made immediately beforehand?
- Is there a spike in `Decrypt`/`Sign` calls or distinct keys accessed?

Conceptual rule example:

~~~text
IF
  action IN (Decrypt, Sign, GenerateDataKey)
  AND request_region NOT IN approved_regions(principal, key, action)
  AND NOT has_valid_change_or_dr_window(event)
THEN
  create_alert("UnexpectedRegionKeyAccess")
  severity = risk_score(principal, key, action, source, context)
~~~

The rule must look up allowlists by `(principal, key, action)` tuples or equivalent policies. A workload allowed to use key A in Singapore is not thereby allowed to use key B there, or use key A from every region.

## 7. Evaluating network location trustworthiness

IP addresses can hint at location, yet geolocation is not exact proof of where a workload or data is processed. IPs may belong to NAT gateways, VPNs, proxies, cloud egresses, or intermediary services. Geolocation databases can also be stale.

Priority order when determining access origin should rely on high-trust metadata:

1. Endpoint region and resource recorded by the KMS control plane.
2. Workload identity and metadata authenticated by the cloud/container platform.
3. Organization-managed VPC endpoints, private links, subnets, or network routes.
4. Source IP and ASN reconciled against managed egress lists.
5. IP geolocation as supplementary signal, never sole conclusion.

If requests traverse a proxy, record both the authenticated workload origin and proxy egress. Never trust `X-Forwarded-For` headers unless overwritten and protected by a trusted proxy.

## 8. Region policies and data residency

Organizations may restrict key access by region for security, legal, contractual, or data residency mandates. Policies should clearly specify:

- Which keys may be used in which regions.
- Which workloads/principals may call keys from which regions.
- Which actions are allowed per region.
- Whether cross-region replication or failover is permitted.
- Where plaintext, ciphertext, data keys, and metadata may be processed/stored.
- Who approves exceptions, how long they last, and how they are revoked.

The KMS endpoint region does not necessarily indicate where all data is stored or processed. For example, decrypting a data key can return a plaintext data key to a workload in another region; this can affect residency obligations even though key material stays protected in the KMS. Evaluate where plaintext is created, used, cached, and stored.

Do not treat region restrictions as a substitute for encryption, IAM policies, network controls, or per-tenant authorization. These layers must work together to establish protective boundaries.

## 9. Multi-region keys and failover

Some systems support multi-region keys or replica keys to improve availability and support DR. In such cases, access from multiple regions may be legitimate by design. However, clearly define:

- Primary region and permitted replica regions.
- How key metadata, policies, and disable/revoke states synchronize.
- Which principals may use replicas in each region.
- Which data and ciphertexts may cross regions.
- How to respond if one region is compromised or disconnected.
- Failover, failback, and periodic testing procedures.

Do not assume policy or revocation states propagate instantaneously across replicas. Verify service semantics, replication latency, and behavior when a region loses connectivity to the control plane.

DR exceptions should link to a change/incident ID, start-end timestamps, owner, and key/action scope. Once failover finishes, revoke temporary permissions and verify workloads returned to expected state.

## 10. Alert classification examples

| Observed event | Context | Suggested severity | Action |
|---|---|---|---|
| Production `Decrypt` from never-used region | Both principal and IP unfamiliar, no DR | Critical/High | Verify immediately, consider blocking principal and investigating credentials |
| `Sign` from another region | Production signing key allowed in one region only | High | Check principal, endpoint, certificate, and policy |
| `GenerateDataKey` from DR region | Approved incident and change window exist | Informational/Low | Record exception, monitor expiration |
| `Decrypt` from new IP but right request region | Workload just switched NAT gateway | Medium | Reconcile network change and workload identity |
| Staging key accessed by production principal | Same region but wrong environment | High | Inspect policies and cross-environment permissions |
| Surge in `Decrypt` from valid region | Valid principal yet anomalous volume | High | Check for credential abuse or application bug |

Final severity must follow the organization's risk taxonomy. A denied request from an unfamiliar region may be probing or misconfiguration; a successful `Decrypt` from a compromised principal may demand emergency response.

## 11. Workflow for investigating unexpected region access alerts

Upon receiving an alert:

1. Verify the event came from a trusted audit source; check event ID, request ID, and timestamp.
2. Separately determine request region, key region, workload region, and source network.
3. Inspect principal, credential type, action, key ID/version, and success/failure outcome.
4. Compare against allowlists, key policies, IAM policies, grants, and current context conditions.
5. Check deployments, DR tests, backups, maintenance, or change requests in the same time window.
6. Reconcile source IP, VPC endpoint, NAT, proxy, and cloud service principal.
7. Search for related preceding/subsequent events: credential creation, policy changes, grant creation, other key access, or volume spikes.
8. Assess whether data could have been decrypted, data keys returned, and plaintext left the workload.
9. Decide whether to allow an exception, block requests, revoke credentials, or restrict the principal based on risk.
10. Document conclusion, owner, evidence, and next steps in the incident/change record.

Do not disable a key immediately solely over a single region alert. Disabling a key can disrupt multiple workloads and break decryption. Determine dependency scope and consider blocking the affected principal or region path first, unless evidence indicates key material was compromised and emergency measures are required.

## 12. Responding to confirmed unauthorized access

If confirmed that a principal used a key from an unauthorized region:

- Block new requests from the affected principal or credential by revoking tokens, disabling credentials, revoking grants, or updating policies.
- Restrict the compromised network path or workload if needed.
- Account for session/token caches and policy propagation latency.
- Inspect all `Decrypt`, `Sign`, `GenerateDataKey`, `Export`/`Import`, or policy changes that occurred.
- Determine which plaintext data keys or plaintext may have been returned to the workload.
- If key material or data keys were exposed, evaluate key rotation, rewrapping, or re-encryption.
- If only unauthorized access occurred without evidence of key material exposure, revoking identity/permissions may be more appropriate than destroying the key.
- Preserve audit evidence, coordinate incident response, and verify consumers applied updated policies.

Revoking permissions does not erase plaintext already taken. Replacing keys likewise does not automatically invalidate copies of plaintext or ciphertext already exfiltrated. Separately assess data impact and notify per organizational incident procedures.

## 13. Integration with auditing, SIEM, and alerting

A region access monitoring pipeline typically includes:

~~~mermaid
flowchart TD
    A[KMS/HSM audit events] --> D[Collector]
    B[Cloud identity/workload events] --> D
    C[Network flow/VPC logs] --> D
    D --> E[Normalize and enrich]
    E --> F[Region baseline and policy]
    F --> G[Detection rules / risk scoring]
    G --> H[SIEM alert]
    G --> I[Case management]
    I --> J[Investigation and response]
    J --> K[Update baseline or policy with approval]
~~~

Sources must be time-synchronized and preserve correlation IDs where available. Pipelines should store raw events for comparison against enriched data. Enrichment with geolocation or inventory must record lookup source and lookup time to avoid treating inferred metadata as raw facts.

Metrics to track:

| Metric | Meaning |
|---|---|
| Key requests by request region | Distribution of key operations by endpoint region |
| Unexpected region events | Events failing to match baseline/policy |
| Successful unexpected Decrypt/Sign | Sensitive operations succeeding from unusual regions |
| Region policy denials | Requests denied by policy |
| New principal-region pairs | Principal appearing in a region for the first time |
| Mean time to detect/respond | Detection and response speed |
| DR exception expiry | Region exceptions nearing or past expiration |

Alerts need an owner, severity, affected key/principal, rule trigger reason, and link to audit events. Avoid putting secrets, tokens, or plaintext key material into the SIEM.

## 14. Managing exceptions and reducing false positives

Region exceptions should be managed as time-bounded permissions:

- Bound to specific principal, key/resource, and action.
- Record reason, change/incident ID, approver, and owner.
- Specify permitted source/target regions and network paths.
- Set explicit start and expiration timestamps.
- Monitor usage count and alert if exceeding expectations.
- Automatically or manually revoke upon expiration.
- Review after every DR test or architectural change.

False positives commonly arise from new NATs/proxies, SDKs calling global endpoints, route changes, DR tests, or new replica keys. To reduce noise, enrich events with inventory and change management, but never auto-allowlist new behaviors. Any baseline update requires review, evidence, and an owner.

## 15. Risks and common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Treating IP geolocation as exact workload location | False alerts or missed proxies/NATs | Combine request region, workload identity, and trusted network metadata |
| Confusing request region with key region | Misjudges multi-region access | Record each region type separately in events |
| Allowlisting an entire region for all principals | Expands permissions beyond need | Allowlist by principal, key, action, and duration |
| Auto-learning every new region into baseline | Attack behavior becomes "normal" | Require review and change approval |
| Ignoring DR and replica semantics | Blocks legitimate traffic or misses propagation bugs | Verify replica configs, failover, and actual policies |
| Monitoring only denied requests | Misses anomalous operations that succeeded | Alert separately on successful Decrypt/Sign from unfamiliar origins |
| Disabling key immediately on one alert | Causes outages and lost decryption capability | Assess scope, block principal/path before deciding |
| Failing to track expired exceptions | Temporary cross-region rights persist long-term | Set owners, TTLs, and expiry alerts |
| Not correlating with policy changes | Misses attackers widening permissions before access | Track grant, IAM/key policy, and credential events |
| Logging secrets into investigative logs | Creates new leakage points for credentials/key material | Store only non-secret references and metadata |

## 16. Implementation checklist

- [ ] Clearly define request region, key region, workload region, source region, and data residency.
- [ ] Record region alongside principal, action, key ID/version, source network, and request outcome.
- [ ] Build baselines by principal-key-action and environment.
- [ ] Verify region metadata sources; never rely solely on IP geolocation.
- [ ] Combine region with identity, network, volume, timing, and policy changes.
- [ ] Define allowlists and exceptions for multi-region keys, backups, and DR.
- [ ] Every exception has an owner, approval, scope, and expiration.
- [ ] Alert separately for successful Decrypt/Sign from unexpected regions.
- [ ] Monitor denied requests, policy changes, and new credentials in the same window.
- [ ] Have procedures to investigate and revoke principals/credentials upon confirmed unauthorized access.
- [ ] Assess plaintext data keys and potentially exposed data before deciding to re-encrypt.
- [ ] Test failover, caching, replicas, and policy propagation.
- [ ] Store raw audit events, detection results, and incident evidence with access controls.

Unexpected region access is a valuable signal for catching key usage outside expected boundaries, meaningful only when regions are clearly defined and analyzed alongside identity, action, key resource, network path, and change context. Good monitoring distinguishes legitimate failover from abused credentials, enables proportional response, and preserves trustworthy audit evidence.
