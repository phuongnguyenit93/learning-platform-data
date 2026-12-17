# Boundaries of the Secure Design Principles Module

> **Chapter:** Introduction to Secure Design  
> **Scope:** The `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module helps learners apply secure design principles, identify trust boundaries, reduce attack surfaces, and evaluate architectural decisions **before implementation**.

## 1. Why Define the Module's Boundaries?

A system can use strong cryptographic libraries and run on modern infrastructure yet remain insecure if the architecture lets a service read data it is not authorized to access. Conversely, a sound design decision must still be implemented, tested, and monitored properly to be effective. It is therefore necessary to distinguish **secure design** from the entirety of **building and operating a secure system**.

In this module, *secure design* is the process of choosing system structure, component responsibilities, data paths, access rights, and failure behaviors so that risks are constrained right from the design specification. The focus is not on memorizing slogans, but on answering: **"Which asset does this architectural decision protect, against which risk, and through which mechanism?"**

After this lesson, learners will be able to:

1. Distinguish topics **within the module's scope** from work belonging to coding, testing, incident response, and compliance stages.
2. Point out **trust boundaries** that require evaluation in a specific processing flow.
3. Connect least privilege, secure defaults, defense in depth, and fail-secure error handling to verifiable design decisions.
4. Describe a design deliverable ready to hand off to implementation and testing teams.

Two types of "boundaries" in this lesson must be distinguished:

- **Learning scope boundary:** Which problems the module analyzes and decides; which problems belong to other specialized disciplines.
- **Trust boundary:** Where data, commands, or identities cross from a zone with one level of trust or privilege to another. Crossing a boundary requires authentication, authorization checks, or appropriate data validation.

Scope boundaries keep learning focused; trust boundaries guide where protections belong.

## 2. Topics Within the Scope of Secure Design Principles

The module focuses on **architectural reasoning**, the rationale behind choosing a safeguard, and the consequences when that safeguard fails. Every principle must lead to a concrete decision:

| Core Topic | Design Question to Answer | Example Decision |
|---|---|---|
| **Least privilege** | Which permissions does a component need to perform its exact function? | An image-processing worker can read only the pending-images area and write outputs, not delete the entire data store. |
| **Secure defaults / default deny** | When unconfigured, ungranted, or missing information, does the system allow too broadly? | Newly created resources are private; only the owner or explicitly authorized users have access. |
| **Defense in depth** | If one control layer is bypassed, which independent layer still limits damage? | API authorization checks, restricted service permissions to the data store, and scoped download session permissions. |
| **Fail securely** | When authorization checks, dependency auth, or safety scans fail, what state does the system enter? | If the file-scanning service is unresponsive, the file stays quarantined and is never auto-published. |
| **Trust boundaries** | Who introduces data/commands into a new zone, and is that data verified at the handoff? | The API treats user-submitted files and metadata fields as untrusted, even if the UI already checked them. |
| **Attack surface reduction** | Which unnecessary ports, permissions, APIs, data formats, or access paths can be removed? | Do not expose the admin portal and do not grant Internet egress to the file-processing service if unnecessary. |
| **Evaluating architectural decisions** | What residual risk does the chosen solution leave, and what must be proven before release? | Document options, trade-offs, authorization tests, failure scenarios, and the approving owner. |

A principle is not actually applied merely because a document mentions its name. For example, writing "apply least privilege" is insufficient; the design must specify **which subject** can perform **which action** on **which resource**, under **which conditions**, and **who grants/revokes the permission**.

These topics apply across layers: user–API communication, inter-service interactions, data-access permissions, third-party integrations, background jobs, and admin interfaces. They apply equally to greenfield designs and modifications to existing architectures.

## 3. Adjacent Topics Not Fully Covered Within This Scope

Secure design works alongside other security disciplines without replacing them:

| Related Discipline | How This Module Uses It | Work Done in Other Specialized Stages or Modules |
|---|---|---|
| **Threat modeling** | States protected assets, data flows, trust boundaries, and meaningful abuse scenarios to evaluate designs. | Executing comprehensive threat analysis processes, risk scoring/ranking with formal methodologies. |
| **Secure coding** | Sets design constraints such as server-side authorization, input limits, and avoiding info leaks in errors. | Writing specific code, choosing library APIs, language-specific error handling, PR reviews, and fixing implementation bugs. |
| **IAM, cryptography, and protocols** | Decides where authentication, authorization, data protection, and role-based key management belong. | Detailed protocol design, algorithm selection, IdP/KMS configuration, key rotation, and certificate governance. |
| **Security testing** | Defines security invariants and verification cases derived from design decisions. | Running SAST/DAST, penetration testing, fuzzing, integration tests, and evaluating real test findings. |
| **Operations / incident response** | Plans behavior during dependency outages, event logging needs, and component isolation capability. | Setting up monitoring, alerting, backups, response playbooks, patching, incident handling, and drills. |
| **Compliance / auditing** | Provides design rationale, decisions, and evidence to prepare. | Proving full conformance with legal mandates, internal policies, or specific compliance standards. |

For example: this module requires sensitive data to be **protected in transit and at rest**, and identifies which components have decryption rights. Cryptography lessons address specific algorithms, modes of operation, key lifecycles, and library settings. Likewise, design may require per-object authorization checks on every profile read; testing verifies that the implemented code actually blocks cross-account access.

Do not view these boundaries as isolated silos. Secure design outputs serve as **verifiable inputs** for coding, testing, and operations; findings from later stages must feed back to revise architectural decisions when needed.

## 4. Target Audience, Abstraction Level, and Entry Questions

This module fits software engineers, architects, platform engineers, API designers, and technical review participants. Learners need basic familiarity with client/server architecture, APIs, databases, identities, access rights, and data flows.

The unit of analysis is a **design decision**, not a single line of code or standalone security product. A decision can be expressed via diagrams, permission matrices, business flow descriptions, security constraints, or an Architecture Decision Record (ADR).

Before evaluating a design, confirm at minimum:

1. **Assets:** Which data, functions, secrets, or business states need protection? Who owns them?
2. **Subjects and zones:** Who/what requests actions—users, admins, internal services, external providers? How much is each party trusted?
3. **Data flows:** Through which components do data and commands travel; where do privileges or trust assumptions change?
4. **Constraints:** Which business needs, latency, availability, and resource limits must the system support?
5. **Failure states:** When a security control or dependency fails, what state are access rights and data left in?

Without this information, comments like "add a firewall" or "turn on encryption" easily become measures detached from any concrete risk.

## 5. End-to-End Example: Designing a File Upload and Sharing Service

Suppose an application lets users upload files, a background worker scans files, and authorized users can download approved files. This is a **design-level** example for identifying boundaries and key decisions; it is not a coding tutorial for a complete file storage system.

```mermaid
flowchart LR
    subgraph UZ["External, untrusted zone"]
        U["User / browser"]
    end
    subgraph SZ["Application services zone"]
        A["Upload API"]
        W["File-scanning worker"]
        D["Download API"]
    end
    subgraph DZ["Private storage zone"]
        Q[("Quarantine store")]
        P[("Approved file store")]
    end
    U -->|"Requests, tokens, files"| A
    A -->|"Write file pending inspection"| Q
    Q -->|"Fetch file to process"| W
    W -->|"Move only when policy passes"| P
    U -->|"Download request"| D
    D -->|"Read per object permissions"| P
```

The diagram partitions components by **trust level and privilege**; it does not imply that merely placing components on an internal network makes all communication among them safe. Incoming data must still be validated; each service still requires its own identity and permissions.

### Identifying Boundary Crossings

| Handoff Point | Risks to Consider | Decisions Within Module Scope |
|---|---|---|
| Browser → Upload API | Request spoofing, oversized uploads, or falsified metadata. | Authentication, context-based file creation checks, size/format limits, server-side input validation. |
| Upload API → Quarantine store | An account or service holding broader read/write permissions than required. | Grant service identity minimum write permissions; separate quarantine zone from release zone. |
| Quarantine store → Worker | Untrusted files processed by parsers or libraries. | Isolate worker, set resource limits, restrict filesystem/network access, keep file unapproved on processing error. |
| Worker → Approved store | Unscanned files or forged scan statuses. | Only authorized components may transition state; verify acceptance conditions before release. |
| User → Download API → Approved store | Reading another user's files, guessing IDs, or abusing overly long download URLs. | Server-side **per-object** permission checks, private-by-default storage, limited lifetime/audience for download access. |

From this table, four design decisions stand out:

**Least privilege:** Upload API does not need permission to read all released files; the worker does not need user-administration rights; Download API does not need permission to delete the store. A service identity with admin rights over the entire store amplifies damage if compromised.

**Secure defaults:** New files start in `PENDING` state and are accessible only to authorized processing components. Users must pass download authorization even when knowing the exact file ID. Public or shared access must be an explicit grant, never an implicit default.

**Defense in depth:** Authentication at the API gateway does not replace per-file authorization; per-file authorization does not replace storage access restrictions. Controls should mitigate risks at distinct points rather than repeating the exact same assumption.

**Fail securely:** If the file-scanning worker times out, errors, or gets an indeterminate result, the system keeps the file in quarantine for retry or manual review. Never automatically mark a file safe simply because scanning was interrupted. Design observable failure states so "staying safe" does not turn into silent, unalerted stalls.

An invariant ready for implementation and testing is:

```text
Return file contents only when:
  the requester is authenticated
  AND is authorized to read that exact file
  AND the file is in a releasable state.

If any condition is missing or indeterminate:
  deny delivering the contents;
  return an appropriate error message without disclosing sensitive data;
  record an appropriate event for investigation if needed.
```

This rule does not assert that "scanned clean" means absolutely harmless. The design must also account for file-type restrictions, how browsers render content, download paths, retention periods, and business-specific risks.

### When Does the Example Step Outside This Module?

Writing file-signature validation code, configuring cloud-provider-specific IAM syntax, selecting an anti-malware vendor, or building API exploit suites belong to implementation or specialized tracks. Within this lesson, learners must **correctly specify requirements, control placement, least privilege, failure cases, and how to prove requirements are satisfied**.

## 6. How to Evaluate an Architectural Decision Within the Module's Scope

A concise workflow for a design review:

1. **Describe the decision:** Which component, flow, or permission is being added or changed? What happens with the current option?
2. **Identify assets and boundaries:** Point out protected assets and where data/commands move from less-trusted parties to higher-privilege ones.
3. **Examine abuse and failure scenarios:** What happens when users bypass permissions, a service is compromised, inputs are malformed, or dependencies fail?
4. **Apply principles:** Can permissions be narrowed, defaults turned off, components isolated, unnecessary interfaces removed, or independent controls added?
5. **Compare options:** Evaluate impact on security, usability, availability, complexity, cost, and operability; document residual risks.
6. **Lock verification criteria:** Write invariants, failure behaviors, and evidence implementation/testing must provide; assign a decision owner.

Example condensed decision record:

| Item | Content |
|---|---|
| Context | Users upload files; file scan results arrive asynchronously. |
| Assets | User file contents, cross-account access control, file release state. |
| Risk | Unscanned files might be downloaded; a compromised service might read all files. |
| Option A | Write straight to the shared store, try to scan afterward. |
| Option B (chosen) | Write to a separate quarantine store; release only when criteria pass; grant task-scoped service permissions. |
| Trade-off | Adds latency, pending state, and error handling when the worker fails. |
| Invariant | Files in `PENDING` or `REJECTED` state cannot be downloaded via the release path. |
| Required Evidence | Tests denying downloads prior to approval; per-file authorization checks; service permission scope verification; worker failure tests. |
| Residual Risk | File scanners cannot detect every malicious payload; additional controls are needed by file type and usage. |

Recording decisions in this format helps future teams understand **why** a component or permission was designed that way. Avoid saving only the final diagram without the assumptions and trade-offs behind it.

## 7. Completion Criteria and Assurance Limits

A design section has sufficient input to move to implementation when reviewers can answer:

- [ ] Are functions, assets, subjects, and trust assumptions clearly described?
- [ ] Are system ingress/egress paths and trust boundary crossings marked?
- [ ] Does every permission specify subject, resource, action, and grant conditions?
- [ ] Have unnecessary resources, interfaces, and functions been removed or restricted?
- [ ] Are default behaviors and fail-secure control failure behaviors defined?
- [ ] Are there independent measures to limit impact if one control fails?
- [ ] Have options, trade-offs, residual risks, and owners been recorded?
- [ ] Have testable criteria and operational monitoring requirements been handed off?

Completing these items **does not mean the system is 100% secure**. Designs rely on current assumptions and knowledge; implementation bugs, misconfigurations, business changes, and emerging threats can shift risk. Verification must continue in code, live environments, operations, and periodic architectural reviews.

## 8. Self-Check on Scope

Determine which requirements sit **within the module's core focus** and which belong to another specialized activity:

| Requirement | Classification and Reason |
|---|---|
| "Which roles may the admin API accept, across which boundary, and how does it deny by default?" | **In scope:** decisions on permissions, control points, and secure defaults. |
| "Write the entire authorization middleware using a specific framework." | **Implementation:** must execute according to established design constraints. |
| "If the external authentication system goes down, should temporary permissions be granted?" | **In scope:** defining fail-secure states and availability trade-offs. |
| "Run penetration testing to uncover existing authorization bypass paths." | **Security testing:** needs design criteria as a baseline to detect deviations. |
| "Does the data-processing service need access to the entire store and the Internet?" | **In scope:** evaluating least privilege and attack surface. |
| "Certify that the system meets every clause of a specific compliance standard." | **Compliance / auditing:** requires evidence and procedures beyond this lesson's goal. |

**Bridge to upcoming lessons:** Once the scope is clear, continue applying each principle to real architectural decisions: define who has rights to what, what is permitted by default, what state failures lead to, which protective layers are truly independent, and which exposure points can be eliminated before writing code.
