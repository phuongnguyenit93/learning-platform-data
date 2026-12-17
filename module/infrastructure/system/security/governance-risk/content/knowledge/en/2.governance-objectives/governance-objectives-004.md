# Ensuring Necessary Compliance

Ensuring compliance is a core governance objective: an organization must know which requirements apply to its operations, translate those requirements into concrete practices and controls, and maintain evidence showing that controls are operating. In information security risk governance, this directly connects to asset identification, defining scope and risk appetite, assessing impact, selecting response options, and monitoring residual risk. Clear policies, defined responsibilities, and reliable evidence help leadership make decisions and enable the organization to demonstrate accountability during assessments or audits.

## What Does Compliance Mean?

Compliance means meeting binding obligations and commitments that apply to an organization within a defined scope. Requirements can originate from multiple sources:

- **Laws and regulations:** obligations imposed by competent authorities, which may depend on jurisdiction, industry, data types, and the organization's role.
- **Contracts and commitments with customers and partners:** clauses covering data protection, incident notification timelines, audit rights, storage locations, or sub-processor requirements.
- **Adopted standards and frameworks:** such as ISO/IEC 27001 or an information security control framework. A standard can become mandatory when required by contract, regulation, or internal organizational policy; simply being widely used does not mean every organization is legally required to follow it.
- **Internal policies and rules:** rules approved by the organization, such as data classification, access management, device usage, record retention, and incident handling.

Not every requirement applies to every system. A requirement is meaningful only once the organization, operations, assets, data, locations, and timeframe within its scope are identified. Thus, the first question is not "which certification do we need?" but rather "what obligations do we have, to whom, within what scope, and on what basis?".

Compliance is also distinct from certification. A certification or assessment report typically attests only to a specific scope, criteria, and point in time. It does not automatically prove that all of the organization's legal, contractual, and policy obligations are satisfied. The organization must still manage requirements outside the assessment scope and sustain compliance over time.

## Why Is Compliance a Governance Objective?

Compliance helps an organization fulfill its duties to customers, employees, partners, and regulators. When obligations are identified and assigned to accountable owners, the organization reduces the risk of penalties, disputes, contract loss, service disruption, or erosion of trust. Requirements translated into operational controls also establish a consistent protection baseline across teams and systems.

From a governance perspective, compliance provides the basis to answer three questions:

1. **What must the organization meet?** Obligations are identified from authoritative sources and tied to their applicable scope.
2. **Who ensures it is carried out?** Accountability is assigned to individuals with authority, resources, and monitoring capability.
3. **What evidence proves execution?** Controls can be tested and results retained to support decisions, reviews, and audits.

Without answers to these three questions, an organization cannot clearly tell where its compliance stands or prioritize resources to close gaps.

## Identifying Applicable Requirements

An organization should maintain a compliance obligations register as a shared reference source. This register must be specific enough for implementers to know what to do and for assessors to verify the basis.

The identification process typically includes the following steps:

1. **Define context and scope:** record relevant services, processes, units, locations, user groups, data types, and third parties. Scope should align with risk governance scope and evaluated systems.
2. **Collect requirement sources:** review relevant laws and regulations, contracts, security addenda, service-level commitments, selected standards, and internal policies.
3. **Assess applicability:** identify conditions triggering the obligation, accountable parties, related systems or data, effective dates, and exceptions permitted by the source requirement.
4. **Interpret into verifiable outcomes:** state requirements in testable terms. For example, rather than writing vaguely "protect data," specify which data requires restricted access, under what conditions, who approves, and what evidence demonstrates access rights are reviewed.
5. **Approve and update:** an authorized party confirms the interpretation and applicable scope. Record the source, version, or review date so it can be revisited when requirements change.

A useful obligation record typically includes fields for: requirement ID; source and clause reference; obligation summary; applicable scope; owner; linked controls; required evidence; evaluation frequency; status; next review date; and links to risks or remediation plans if gaps exist.

Do not simply copy a lengthy legal text into the register and consider it complete. Keep a link to the official source and document the organization's approved interpretation. For complex legal or contractual obligations, compliance leads should collaborate with legal counsel or relevant specialists to confirm interpretation rather than inferring duties from an unverified summary.

## Translating Requirements into Operational Controls

A requirement is managed effectively only when translated into concrete actions. The following linkage chain can be used:

```mermaid
flowchart TD
    A[Obligation Source] --> B[Applicable Requirement]
    B --> C[Desired Outcome]
    C --> D[Controls and Processes]
    D --> E[Owner and Frequency]
    E --> F[Execution Evidence]
    F --> G[Assessment, Findings, and Remediation]
    G --> H[Update Compliance Status and Residual Risk]
```

Examples of translation:

| Topic | Desired Outcome | Control Example | Verifiable Evidence |
|---|---|---|---|
| Access management | Only authorized personnel access data and functions matching their duties | Access provisioning approval, periodic access reviews, revocation upon role change or offboarding | Approval tickets, permission lists, review results, revocation logs |
| Data protection | Data is handled per classification level and applicable requirements | Encryption in transit and at rest where required, export limits, retention and deletion rules | System configurations, test results, deletion history, data processing records |
| Activity monitoring | Required events are recorded and traceable | Enable logging on critical systems, restrict log modification rights, time synchronization | Logging configuration, log samples, completeness and retention period checks |
| Supplier management | Third-party risks and obligations are controlled | Pre-engagement due diligence, security clauses, service change and performance reviews | Due diligence files, contracts, assessment reports, review minutes |
| Incident response | Incidents are received, handled, and reported within assigned duties and timelines | Triage procedures, on-call contacts, drills, and notification approval mechanisms | Incident logs, drill results, handling decisions, and notification records |

One control can support multiple obligations; conversely, one obligation may require several coordinated controls. Organizations should maintain a mapping between requirements and controls to detect unmet obligations, redundant controls, or a single control being used to justify too many commitments.

Control design must consider risk and operational context. Automation levels, review frequency, and evidence depth may differ between test systems and systems processing sensitive data. However, a risk-based approach does not allow ignoring a mandatory obligation. If a requirement mandates a specific outcome or deadline, the organization must meet it or handle it through a valid legal, contractual, or formal waiver mechanism if one exists.

## Assigning Responsibilities and Decision Rights

Compliance involves multiple roles. Information security can design or advise on controls, yet cannot replace every process owner in taking operational responsibility. A typical assignment model includes:

- **Leadership or governance body:** approves policies, risk appetite, resources, and oversight mechanisms; reviews issues exceeding operational unit authority.
- **Obligation owner or compliance function:** maintains the requirements register, coordinates assessments, tracks changes, and reports status.
- **Asset, system, or process owners:** implement controls within their scope, supply evidence, and remediate findings.
- **Information security and operations teams:** build technical guidelines, monitor controls, detect deviations, and support remediation.
- **Legal, HR, procurement, and specialist functions:** confirm obligations within their domains, such as contract terms, personnel lifecycle, or supplier management.
- **Internal audit or independent assessors:** objectively evaluate control design and effectiveness within assigned scope.

Each obligation needs one ultimately accountable owner. Control operators, exception approvers, and effectiveness assessors should be appropriately separated to reduce conflicts of interest. A RACI matrix can help clarify who executes (Responsible), who holds ultimate accountability (Accountable), who is consulted (Consulted), and who is informed (Informed).

## Evidence and Compliance Assessment

Organizations should define evidence when designing controls. Waiting until just before an audit to gather records often leaves evidence incomplete, inconsistent, or unrepresentative of actual operations.

Good evidence answers: which control operated; who executed or approved it; when it occurred; which systems or subjects it covered; what the result was; and whether the data is reliable enough to inspect. Depending on control type, evidence may include configurations, system logs, approval tickets, meeting minutes, test results, training records, contracts, or supplier reports.

When collecting and storing evidence, protect integrity, restrict access, manage retention periods, and avoid placing unnecessary sensitive data into audit files. A point-in-time configuration screenshot proves state when captured, but does not necessarily prove continuous control operation. For periodic controls, evidence must cover the right cycle and scope.

Assessments can combine control owner self-assessments, sample testing, automated monitoring, compliance reviews, and independent audits. Assessors must check both dimensions:

- **Design:** does the control adequately address the requirement and risk?
- **Operating effectiveness:** was the control executed consistently over the required period and scope?

An approved policy only proves the organization issued a policy. It does not prove employees understood it, systems are configured correctly, or processes were followed. Therefore, evaluations must examine corresponding operational evidence.

## Handling Gaps and Residual Risk

When non-compliance or insufficient evidence is found, record the issue, affected scope, root cause, related obligation, and potential impact. The owner then creates a remediation plan specifying actions, assignee, resources, deadline, and completion verification criteria.

If full controls cannot be deployed immediately, compensating controls may be considered to reduce exposure during remediation. For example, when an aging system cannot yet be modified, the organization might increase monitoring, restrict network connections, require extra approvals, and set a retirement deadline. Compensating controls must be evaluated for effectiveness and never assumed automatically equivalent to the original requirement.

Residual risk acceptance must follow approved authority, risk appetite, and governance workflows. Records must state the risk, impact, reason remediation is not yet possible, interim controls, approver, and next review date. However, internal risk acceptance does not erase legal obligations or contractual commitments. If an obligation permits no exceptions, the organization must meet the requirement or seek a valid resolution with the competent party.

A finding should be closed only when evidence shows actions are complete and controls meet defined criteria. Merely updating status in a tracker without verifying outcomes can mask risk instead of reducing it.

## Tracking Changes to Maintain Compliance

Compliance is continuous because obligations and operational scope evolve. Organizations should trigger reviews on events such as:

- Enactment or amendment of relevant regulations;
- Signing new contracts, renewals, or changes to service terms;
- Launching new products, locations, processes, or data types;
- Changing suppliers, infrastructure, architecture, or data flows;
- Incidents, audit findings, or shifts in risk levels;
- Changes in organizational structure, accountable leads, or system scope.

Alongside event-driven reviews, maintain a periodic review cadence aligned with each obligation's criticality and rate of change. Review outcomes must update the requirements register, control mappings, owners, evidence, and linked risk assessments.

Leadership needs decision-ready reporting, such as the percentage of obligations with assigned owners, failing controls, overdue findings, residual risks above thresholds, recurring trends, and pending approvals. A single aggregate metric can obscure critical unmet obligations; reports should highlight scope, severity, and root causes of gaps.

## Example: SaaS Service Processing Customer Data

A company provides a SaaS platform storing customer information and signs contracts committing to protect data, restrict authorized access, notify of incidents within agreed deadlines, and delete data upon service termination under contractual terms.

The company must identify relevant systems, backups, personnel groups, and sub-processors. Each commitment is then translated into controls: role-based access control and periodic reviews; data encryption per applicable requirements; access logging; incident detection and notification procedures; sub-processor management; and data retention, return, or deletion workflows upon contract termination.

Each control has an owner and corresponding evidence. For instance, access review records prove access checks occurred in that period; incident logs and notification timestamps verify adherence to contractual deadlines; deletion confirmation records and backup scope logs substantiate end-of-service workflows. If a sub-processor falls short of requirements, the company must assess impact, contain risk, plan remediation, and act per contract terms and internal authority.

This example illustrates that compliance connects obligations to systems, people, processes, and evidence. A generic security policy alone is insufficient to prove individual commitments were fulfilled.

## Common Mistakes

- **Listing only standards or certifications:** such lists can omit actual applicable legal, contractual, and internal policy obligations.
- **Treating policies as sufficient evidence:** written rules must be translated into controls backed by operational evidence.
- **Failing to define scope:** requirements may be applied too broadly, causing waste, or too narrowly, leaving relevant systems, data, and suppliers uncovered.
- **Lacking assigned owners:** when accountability is vague, findings stall and no one holds decision rights to resolve them.
- **Collecting evidence at the last minute:** records lack period coverage, scope coverage, or verifiable provenance.
- **Using risk acceptance to override obligations:** internal decisions do not invalidate mandatory laws or signed commitments.
- **Failing to update when context changes:** outdated registers no longer reflect current operations, systems, or obligations.

## Self-Check on How the Organization Manages Compliance

When examining a specific obligation, verify whether the organization has identified the source and applicable scope; translated the requirement into testable outcomes and controls; assigned an owner and decision authority; defined evidence and review frequency; and established mechanisms to handle findings, valid exceptions, and changes. If any link is missing, record compliance status conservatively and convert the gap into an action with a clear owner, deadline, and completion criteria.
