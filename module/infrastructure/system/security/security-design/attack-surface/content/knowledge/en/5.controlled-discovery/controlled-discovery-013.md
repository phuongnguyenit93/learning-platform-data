# Discovery evidence

Discovery evidence is verifiable information collected while identifying assets, access points, services, communication flows, and system dependencies. Evidence answers what data a finding is based on, where and when it was recorded, how reliable it is, and what else must be verified before making a decision.

In attack surface management, a hostname appearing in DNS, a listener recorded in cloud inventory, a request in API gateway logs, or a service scan result are all observations. To become usable evidence, an observation must be placed in context: collection source, scope, timestamp, method, asset identifier, data limitations, and record preservation.

Good evidence helps security teams and asset owners distinguish factual events from assumptions, prioritize verification, explain decisions, and track remediation outcomes. Weak evidence or missing provenance can lead to wrong conclusions, unnecessary scope expansion, or missing an active access point.

## 1. Role of evidence in controlled discovery

Controlled discovery must both uncover assets and explain the basis of each finding. Evidence acts as the bridge between observational data and operational decisions.

Evidence supports:

- **Confirming assets:** proving a domain, endpoint, IP, workload, or service was recorded by a source.
- **Linking assets:** showing relationships between hostnames, certificates, load balancers, backends, owners, and services.
- **Assessing exposure:** indicating from which source or network zone an access point was observed.
- **Understanding behavior:** recording connection flows, requests, protocols, timestamps, and involved components.
- **Tracking changes:** comparing before and after states when an attribute or relationship changes.
- **Supporting risk triage:** providing a basis to assess data, privileges, reachability, and impact.
- **Proving remediation:** confirming a finding was inspected, fixed, or accepted per procedure.
- **Supporting investigations:** retaining sufficient data to reconstruct context when analyzing incidents.

Three concepts must be distinguished:

| Concept | Meaning | Example |
|---|---|---|
| Observation | A piece of data recorded by a source | DNS log shows a hostname query at a point in time |
| Evidence | Observation with provenance, scope, timestamp, and context sufficient for verification | DNS log record with query time, resolver, client, source ID, and retention limits |
| Finding | Conclusion or issue derived from one or more pieces of evidence | Hostname lacks an owner in the catalog and needs verification |

A single observation may be insufficient to create a finding. A finding may require multiple independent pieces of evidence. Never present an inference as a confirmed fact.

## 2. Types of discovery evidence

Evidence can come from configuration sources, operational sources, discovery activities, documentation, and owner confirmations. Each type proves a different aspect.

| Evidence type | Examples | What it helps verify |
|---|---|---|
| Declarative configuration | IaC, firewall rules, DNS zones, OpenAPI, Kubernetes manifests | Intended state or declared configuration |
| Platform state | Cloud resource inventory, API gateway config, endpoint manager | Assets and configs currently managed by the platform |
| Operational logs | DNS queries, firewall, proxy, WAF, audit logs, flow logs | Events or activity recorded during a timeframe |
| Network observations | Packet metadata, handshakes, service banners within permitted scope | Protocol or service observed at collection point |
| Active discovery results | Host, port, service, or certificate check results | Target response at test time and scope |
| Public data | Certificate Transparency, passive DNS, public docs | Footprints recorded by public sources |
| Architecture docs | Data flow diagrams, threat models, service catalogs | Design, purpose, and intended relationships |
| Owner confirmation | Ops team responses, handoff records, tickets | Purpose, ownership, and business status |
| Post-remediation evidence | Updated configs, verification logs, retest results | Effectiveness of remediation actions |

Explicitly note that declarative configurations reflect intent, whereas logs and platform state reflect what was recorded or deployed. The two can diverge. For instance, IaC may declare a security group permitting access only from the management network, while flow logs show actual connections from another subnet. This discrepancy is a lead requiring investigation.

## 3. Provenance and evidence context

Provenance reveals where evidence came from and how it was generated. Without provenance, reviewers struggle to evaluate directness, freshness, scope, and re-verifiability.

Each piece of evidence should store basic fields:

- Unique Evidence ID.
- Evidence type and brief description.
- Source or system that generated the data.
- Related asset or flow identifier.
- Collection scope: account, tenant, domain, subnet, environment, or region.
- Event time and collection time.
- Collection method: config export, log query, API read, passive observation, or approved scan.
- Person or service account executing collection.
- Time range covered by the data.
- Limitations regarding sampling, retention, latency, or visibility.
- Link to the original record or controlled storage location.
- Hash or integrity check mechanism if needed.
- Access permissions and retention period.

Event time and collection time can differ. An export taken today may contain configurations created months ago. A log queried today may reflect a request from last week. Record both timestamps when they differ.

Timestamps should be normalized, e.g., ISO 8601 with timezone or UTC. When multiple sources have unsynchronized clocks, note potential skew. This is especially important when correlating DNS, cloud audit logs, firewalls, and applications to reconstruct event order.

## 4. Preserving evidence integrity

Evidence can be altered, overwritten, lost to retention, or stripped of context. Integrity assures users that data still matches the originally collected record.

Appropriate measures include:

1. Store originals in a controlled location and restrict modifications.
2. Create separate working copies for normalization, filtering, or analysis.
3. Record who or which process collected and processed the data.
4. Use checksums or hashes such as SHA-256 to detect unexpected changes on artifacts requiring preservation.
5. Record hash creation time and bind the hash to the exact file version.
6. Enable audit logs for read, export, modify, or delete operations on the evidence store.
7. Apply least privilege, encryption at rest, and encryption in transit.
8. Maintain backups and retention periods aligned with purpose.

Hashes detect content changes, yet do not prove the initial data was accurate or the collection source trustworthy. An erroneous log can still have a valid hash. Therefore, combine integrity with provenance, source access controls, and independent verification.

Do not directly edit originals to strip sensitive information. If tokens, cookies, personal addresses, or payloads must be sanitized, create a derivative copy, document sanitization rules, and retain the original under appropriate access policies. Derivative copies must link back to the source Evidence ID.

## 5. Evaluating evidence confidence

Confidence depends on more than whether a source is well-known. Check whether the source directly manages the asset, data is fresh, scope is complete, and results are corroborated by other sources.

Evaluate across these dimensions:

| Dimension | Question |
|---|---|
| Directness | Does the source manage the asset or only observe indirectly? |
| Authenticity | Is the system or creator of the record known? |
| Freshness | What point in time does the evidence reflect? |
| Coverage | Are there sampling, regional limits, or missing data? |
| Independence | Are corroborating sources independent or inheriting from one source? |
| Integrity | Is the original preserved or checked for tampering? |
| Relevance | Does the evidence support the exact claim being concluded? |
| Reproducibility | Can others re-query or re-verify within the same scope? |

Reference rating tiers can be used:

- **High:** direct management source, clear identifiers, appropriate timestamps, known scope, and re-verifiable.
- **Medium:** relevant data yet carrying a limitation, such as indirect observation only or lacking owner confirmation.
- **Low:** stale source, indirect, missing scope, or unclear provenance.
- **Unknown:** insufficient information to evaluate.

This is a qualitative classification, not statistical probability. Recording the rationale behind a rating helps others understand why evidence is trusted or needs further verification.

A source may be reliable for one type of conclusion yet insufficient for another. For example, CT logs can confirm a hostname appeared in a public certificate, yet do not prove the hostname currently points to an organizational service. Assess confidence per supported claim.

## 6. Linking evidence to assets and findings

Evidence should link to stable asset IDs rather than relying solely on display names or IPs. Domains can change IPs; IPs can be reused; multiple hostnames can point to one load balancer; one service can have multiple instances.

When linking, record:

- Primary asset referenced by the evidence.
- Related assets or components.
- Observed relationship: resolves-to, connects-to, routes-to, hosted-on, authenticated-by, or depends-on.
- Timestamp when the relationship was confirmed.
- Evidence source supporting the relationship.
- Confidence level and limitations.

A finding can be supported by multiple Evidence IDs. For instance, the finding "preview API lacks an owner in the catalog" may rely on WAF logs confirming the hostname received requests, cloud inventory linking the hostname to an in-account load balancer, and catalog reconciliation showing no corresponding entry.

Distinguish supporting evidence from contradicting evidence. If the owner confirms a hostname belongs to a vendor or a decommissioned test environment, record both that response and verification evidence. Do not retain only data supporting the initial hypothesis.

## 7. Evidence record template

A record can use the following schema:

| Field | Description |
|---|---|
| evidence_id | Unique identifier |
| title | Short title of the evidence |
| evidence_type | Log, config, observation, scan result, owner confirmation |
| source_system | System or source generating the evidence |
| asset_ids | Related assets |
| scope | Observed scope |
| event_time | Timestamp when the event occurred |
| collected_at | Timestamp of collection |
| collected_by | Person or service identity executing collection |
| method | Collection method |
| source_reference | Link to original or reproducible query |
| integrity_hash | Hash of artifact if applicable |
| confidence | High, Medium, Low, or Unknown |
| limitations | Sampling, retention, missing fields, or visibility |
| handling | Classification, access group, and retention |
| related_findings | Supported Finding IDs |
| status | Collected, reviewed, accepted, superseded, or archived |

Example JSON record:

~~~json
{
  "evidence_id": "EVD-2026-11-28-0042",
  "title": "Preview hostname observed in WAF logs",
  "evidence_type": "operational-log",
  "source_system": "edge-waf",
  "asset_ids": ["candidate-hostname-018"],
  "scope": "production-edge",
  "event_time": "2026-11-28T08:30:00Z",
  "collected_at": "2026-11-28T09:10:00Z",
  "collected_by": "security-discovery-reader",
  "method": "approved-log-export",
  "source_reference": "log-query-reference-0042",
  "integrity_hash": "sha256:example-digest",
  "confidence": "medium",
  "limitations": ["retention-window-limited"],
  "handling": {
    "classification": "internal",
    "retention": "according-to-policy"
  },
  "related_findings": ["FND-2026-0018"],
  "status": "reviewed"
}
~~~

IDs and values in this example are illustrative only. Do not store tokens, passwords, private keys, cookies, or sensitive payloads in records. Links to evidence stores must be protected with appropriate access controls.

## 8. Evidence package for a finding

When routing a finding to an owner or remediation team, assemble an evidence package sufficient for recipients to understand and re-verify. A basic package can include:

1. **Finding description:** what was observed, which assets are involved, and why it matters.
2. **Scope:** domain, account, subnet, endpoint, or environment examined.
3. **Timing:** event time, collection time, and data coverage range.
4. **Source:** data-generating system, Evidence ID, and link to original.
5. **Concrete observation:** hostname, resource ID, flow, route, or related configuration.
6. **Interpretation:** which conclusions are supported and which remain hypotheses.
7. **Limitations:** sampling, missing telemetry, stale data, or unverified ownership.
8. **Confidence level:** High, Medium, Low, or Unknown with rationale.
9. **Recommended action:** verify owner, check configuration, restrict exposure, or update catalog.
10. **Handling status:** assignee, response deadline, decision, and post-remediation evidence.

The evidence package must be detailed enough to re-verify yet free of unnecessary data. When recipients lack access to source systems, provide approved extracts or instructions for requesting access through official channels.

## 9. Evidence across discovery phases

Required evidence types change with the objective.

| Activity | Useful evidence | Question to answer |
|---|---|---|
| Domain discovery | DNS zones, CT logs, passive DNS | Where and when was the hostname recorded? |
| Cloud asset discovery | Resource inventory, audit events, tags | Which account owns the resource ID, and what are its status and owner? |
| Service discovery | Listener configs, flow logs, service telemetry | Which services are communicating and over which protocol? |
| API discovery | API gateway routes, OpenAPI, WAF logs | Which endpoints are declared or received requests? |
| Identity discovery | IAM policies, audit logs, identity directories | Which identities hold permissions and when were they granted? |
| Network discovery | Firewall rules, route tables, flow records | Which sources and destinations can connect or have connected? |
| Change detection | Before/after snapshots, audit events, deployment records | Which attributes changed and by whom? |
| Validation | In-scope check results, current configs, owner confirmation | Does the finding still hold and has it been remediated? |

One piece of evidence can support multiple activities, yet must preserve the context of its collection run. Do not use an old snapshot to assert current state if the asset may have changed.

## 10. Protecting, sharing, and retaining evidence

Discovery evidence can expose network structure, service names, administrative addresses, identities, software versions, and trust relationships. This is valuable data both for security teams and potential attackers.

Apply these principles:

- Classify evidence by sensitivity and intended use.
- Grant access only to people needing it to perform their duties.
- Encrypt at rest and in transit between systems.
- Enable audit logs for access, downloads, modifications, and deletions.
- Separate raw storage from working or sanitized copies.
- Set retention per policy and relevant obligations.
- Maintain legal hold or preservation processes when investigations require them.
- Control data exports and sharing with vendors or partners.
- Delete or anonymize data once purpose and authorized retention periods expire.

Do not store all logs indefinitely simply because they might be useful someday. Retention periods must balance investigative capability, cost, privacy, and retention obligations. When evidence used in an incident requires longer preservation, document the rationale, approver, and review date.

## 11. Workflow for handling evidence and findings

A simple, repeatable workflow:

1. **Collect:** gather from authorized sources, preserving metadata and originals.
2. **Register:** assign an Evidence ID and record provenance.
3. **Normalize:** standardize timestamps, identifiers, and fields in working copies.
4. **Validate:** verify completeness, integrity, and scope.
5. **Correlate:** link to assets, relationships, and other evidence.
6. **Assess:** evaluate confidence, limitations, and supported claims.
7. **Create finding:** describe finding, risk, scope, and next actions.
8. **Review:** owner or reviewer confirms, responds, or supplies additional evidence.
9. **Remediate:** implement approved changes.
10. **Verify and close:** collect post-remediation evidence, update inventory, and record decision.

If evidence is missing, inconsistent, or insufficiently fresh, findings should stay in needs-verification status. Do not raise certainty merely because multiple people repeat a conclusion derived from the same single data source.

## 12. Common pitfalls

- **Omitting provenance:** not knowing who collected it, from where, and how.
- **Confusing timestamps:** treating export time as when the event occurred.
- **Relying on a single source:** ignoring limits of logs, configs, or public data.
- **Treating hashes as proof of correctness:** hashes only help detect content modification.
- **Failing to keep originals:** filtered or edited copies lose cross-checking ability.
- **Missing scope:** not knowing which account, subnet, or timeframe data reflects.
- **Omitting limitations:** sampling and retention make conclusions appear more certain than reality.
- **Keeping only supporting evidence:** ignoring contradicting data or owner confirmations.
- **Putting secrets in records:** increases credential exposure risk.
- **Closing findings upon ticket creation:** lacking verification or post-remediation evidence.
- **Retaining too long or sharing too broadly:** turns inventories and evidence stores into information leakage vectors.

## 13. Metrics for evaluating evidence quality

Trackable metrics include:

- **Percentage of evidence with complete provenance:** records containing source, scope, time, and method out of total evidence.
- **Percentage of evidence linked to asset IDs:** indicates ability to connect findings to assets.
- **Percentage of evidence with confidence and limitations:** reflects whether quality assessment is performed.
- **Percentage of artifacts with integrity checks:** applies to evidence types requiring content preservation.
- **Time from collection to review:** measures speed of putting evidence into action.
- **Percentage of findings with multiple appropriate supporting sources:** must account for source independence, not merely count.
- **Percentage of findings with post-remediation evidence:** measures ability to verify remediation outcomes.
- **Percentage of retention-expired evidence handled:** reflects data governance discipline.
- **Count of findings whose conclusions changed due to incomplete evidence:** helps improve collection methods.

Metrics should be analyzed by asset type, source, and criticality. Do not optimize by demanding hashes for every log line or generating excessive low-value artifacts. Choose controls based on risk and re-verification needs.

## 14. Practical checklist

When collecting or reviewing discovery evidence, check:

- [ ] Is the data source authorized and within defined scope?
- [ ] Does the evidence have an Evidence ID and clear description?
- [ ] Are source, method, collector, and timestamps recorded?
- [ ] Is event time distinguished from collection time?
- [ ] Are scope, environment, and sampling or retention limits stated?
- [ ] Is the evidence linked to appropriate asset IDs and findings?
- [ ] Are originals preserved and separated from working or sanitized copies?
- [ ] Are hashes or integrity checks applied where needed?
- [ ] Is confidence explained based on directness, freshness, and coverage?
- [ ] Are supporting evidence, contradicting evidence, and unverified parts all recorded?
- [ ] Have unnecessary secrets, tokens, payloads, and personal data been stripped from shared copies?
- [ ] Are access controls, encryption, retention, and audit logs established?
- [ ] Does the finding have an owner, next action, and handling deadline?
- [ ] Post-remediation, are verification evidence and a closure decision recorded?

Discovery evidence turns isolated observations into verifiable information usable for decision-making. When every piece of evidence has clear provenance, timestamps, scope, confidence, and links to assets, organizations can explain why a finding was raised, verify it within proper scope, and prove remediation outcomes.
