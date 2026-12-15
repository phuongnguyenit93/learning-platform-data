# Out-of-Scope and Residual Risk

## 1. Excluding from Scope Does Not Eliminate Risk

A team implementing an invoice export feature writes: “The identity provider, storage repository, and legacy system are out of scope.” This sentence does not tell you what the team is excluding:

- Not modifying source code of those components?
- Not directly testing vendor systems?
- Not evaluating integration points?
- Not holding responsibility for monitoring related risks?

Different interpretations lead to very different obligations. The team might not manage identity provider source code, yet must still define identity acceptance conditions at its API. The team might not alter the storage repository, yet must still ensure invoice files cannot be downloaded by unauthorized users.

In the **Context and Scope** chapter, defining out-of-scope transparently bounds work. Managing residual risk explains what can still happen after protective measures, who decides, and when re-evaluation is required.

> **Out-of-scope** describes the boundaries of a defined activity or subject of analysis.
>
> **Residual risk** describes the risk that still remains after accounting for treatments and controls in the corresponding context.

The two concepts are related yet not synonymous. An out-of-scope item may harbor unassessed risks. An in-scope item may still carry risk after completing security requirements.

The lesson uses a hypothetical multi-tenant invoice service example. Illustrative IDs, durations, and measurements are not default policies for every project.

## 2. First State the Scope of What

“Out of scope” is meaningful only alongside a baseline scope.

| Scope Type | Question to Answer | Example Exclusion |
| --- | --- | --- |
| System scope | Which components and flows comprise the subject of analysis? | Not analyzing internals of the vendor's payment system |
| Change scope | What does this release modify? | Not modifying the existing account recovery procedure |
| Security assessment scope | Which assets and threats does the review examine? | Not yet assessing physical attacks at device locations |
| Testing scope | Which environments, interfaces, and scenarios do tests cover? | Not load-testing vendor systems in this test cycle |
| Responsibility scope | Which party implements and proves which obligation? | Platform team manages infra patching; app team manages permission policies |
| Time scope | Which version or phase do conclusions apply to? | Mobile app features are not in the current release |

A component can be outside code-modification scope yet inside impact-assessment scope. A system can be outside direct testing scope while its inbound/outbound requirements remain inside application testing scope.

### 2.1. Control Boundary Differs from Impact Boundary

For example, the application team cannot modify the identity provider's token issuance internals. However, the team can and must control:

- Accepted issuers and intended audiences.
- How credential validity is checked.
- How identities map to tenants and business permissions.
- Behavior when credentials fail verification.
- Conditions for using cached data or keys when the dependency is disrupted.

Not being able to alter a component does not mean being unable to mitigate its impact. Nor does it permit the team to claim they verified the internals of that component.

### 2.2. A Scope Should Be Clear Enough for Consistent Interpretation

A useful description should state:

- Objective of the activity.
- Functions, assets, data flows, and environments examined.
- Applicable version or timeframe.
- Principals and threat categories considered.
- Dependencies and assumptions having impact.
- Excluded items along with rationale.
- Boundary obligations that must still be fulfilled.

“No security for third parties” fails to provide those details. “Not inspecting internal code of the storage provider; still testing machine identities, file access permissions, and application download conditions” is far more concrete.

## 3. Concepts Easily Conflated

| Concept | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| Out-of-scope | A piece of work or subject excluded from a stated scope | Zero risk or no need to track impact |
| Assumption | Something treated as true for reasoning or design | Confirmation evidence already exists |
| Assessment limitation | Constraints of data, time, access, or methodology | Unexamined parts surely meet requirements |
| Unmet requirement | An established obligation the system does not yet satisfy or lacks evidence for | Automatically becomes out-of-scope |
| Deferred | A decision not to perform work in the current phase | Risk has been properly accepted by authority |
| Residual risk | Risk remaining after considering controls and treatments | Automatically an accepted risk |
| Risk acceptance | An authorized decision to retain risk under stated conditions | The system met the original requirement |
| Exception | A separately managed deviation from an obligation or policy | Indefinite blanket exemption for all cases |

### 3.1. Residual Risk Differs from Unknown Risk

Suppose exports are encrypted and download permissions are checked, yet authorized users can still take screenshots or share data after downloading. That may be a piece of residual risk needing description under the threat model.

Conversely, if it is unknown whether backups are encrypted, one should not write “residual risk is low.” First record missing information, assumptions, and impact if assumptions prove false.

One can evaluate:

- **Inherent (pre-treatment) risk:** context prior to considered measures.
- **Current risk:** context with measures actually in place today.
- **Projected post-treatment risk:** context assuming planned measures are implemented and operating.

Projected risk is not evidence that actual risk has dropped. An item stating “will add permission checks” does not permit reporting that an unauthorized-access defect is resolved.

### 3.2. Risk Acceptance Does Not Alter Technical Reality

If a requirement specifies revoked permissions expire within at most 60 seconds, yet the actual design can accept old permissions for 5 minutes, the requirement remains unmet.

An authorized decision-maker may approve a temporary exception within permitted authority. Reports must retain both facts:

1. Which technical obligation is not met.
2. Which governance decision permits proceeding under which conditions.

Do not flip test results to passed solely because a risk-acceptance decision exists.

## 4. Running Context: Multi-Tenant Invoice Export

Each tenant is a customer organization with separate data and permissions. A release adds functionality:

1. User requests an invoice export.
2. Server checks permissions and creates an export job.
3. Worker reads data to generate the file.
4. File is stored in an object store.
5. User downloads the file via a controlled access path.
6. Request, generation, and download events are recorded per audit policy.

Assets needing protection include invoice data, personal data on invoices, tenant access permissions, export files, credentials, and audit trails.

Relevant threat scenarios:

| ID | Scenario | Consequence |
| --- | --- | --- |
| R-EXP-01 | Tenant A user requests or downloads Tenant B's file | Cross-organization data leakage |
| R-EXP-02 | Download link shared or appears in logs | Others may obtain data depending on download mechanism |
| R-EXP-03 | Permission revoked after job creation yet before download | Principal continues accessing using stale permission state |
| R-EXP-04 | Files or copies not deleted per policy | Data persists beyond necessary duration |
| R-EXP-05 | Identity service or object store outage | Unable to serve or error handling weakens controls |
| R-EXP-06 | Restoring from old data revives files or access permissions | Reopens invalid access |

Not every measure for these scenarios fits into a single release. However, the team must clearly describe what is addressed, what controls already exist, what remains missing, and who decides.

## 5. How to Document an Out-of-Scope Item

A single line “not handling legacy system” is too broad. Record it as a structured decision.

| Field | Content |
| --- | --- |
| Item ID | Identifier used for linking |
| Baseline scope | Which release, review cycle, or test suite |
| Excluded portion | Specific component, flow, feature, or activity type |
| Rationale | Responsibility bounds, phase goals, access constraints, or business decision |
| Portion still in scope | Integrations, data, permissions, and failure behaviors needing control |
| Dependencies and assumptions | What must hold true so exclusion does not invalidate reasoning |
| Related risks | Threat scenarios and impacts needing monitoring |
| Owner | Item manager and owner of related portions |
| Evidence | Basis establishing existing controls or portions already evaluated |
| Re-evaluation conditions | Changes, incidents, deadlines, or findings invalidating the decision |

### Example OOS-01: Not Evaluating Storage Provider Internals

```text
ID: OOS-01
Baseline scope: Assessment of invoice export feature for release E1

Exclusion:
  Not testing source code and internal infrastructure operated by the
  object storage provider.

Rationale:
  Outside the application team's control and testing authorization.

Still in scope:
  - Permissions of machine identities used to read/write files.
  - Isolation of paths and objects across tenants.
  - Application conditions allowing file downloads.
  - Data sent to the store and file lifecycle policies.
  - Behavior when saving, reading, or deleting fails.
  - Recovery dependency on the store and encryption keys.

Assumption:
  The service's protection capabilities and data obligations align
  with the approved usage scope.

Needs verification:
  Evidence and commitments covering portions under provider responsibility.

Re-evaluate when:
  Changing providers, altering access permissions, changing data types,
  or experiencing incidents affecting assumptions.
```

This bounds direct assessment activities; it is not a claim that the provider has zero risk or that the application bears no responsibility for integration configurations.

### Example OOS-02: Not Modifying the Account Recovery Procedure

Account recovery may lie outside release E1's change scope. However, invoice export still relies on identities issued after that procedure.

Record the risk that account takeover could lead to data downloads. If a severe weakness is already known in the recovery procedure, one cannot simply mark it out-of-scope and drop it from release review. An accountable party must assess impact, remediate, or decide risk under proper authority.

“Not fixing in E1” and “not assessing impact on E1” are two different decisions.

## 6. When Is an Exclusion Justified?

An item may be excluded from an activity when the boundary is clear, rationale is sound, and affected parts are managed. For example:

- A mobile app is not yet released, while the current review covers the deployed API and web UI.
- Vendor internals are not directly tested, yet interface obligations and assurance methods for the vendor portion exist.
- A feature unchanged in this release is still reviewed if new changes affect its permissions or data.
- An attack class belongs to a separate review scope with an identified owner.

Conversely, these reasons are insufficient to drop an obligation:

- “Didn't have time.”
- “This component has existed a long time.”
- “No incident has ever happened.”
- “Big vendor so probably secure.”
- “Hard to test so skipped.”
- “Another team manages it so no focal point needed.”

Lack of time or testing difficulty can be a real constraint. Record the limitation, missing evidence, and impact rather than renaming it zero risk.

### Questions Before Finalizing an Exclusion

1. Excluded from which activity?
2. Do any data flows, permissions, or dependencies connect that part to current work?
3. Do current security conclusions rely on assumptions about that part?
4. Who manages obligations on the other side of the boundary?
5. Are known risks documented and decided separately?
6. When assumptions fail or context shifts, what triggers re-evaluation?

An obligation arising from an authoritative obligation source cannot be erased by a team applying an out-of-scope label. Identify the proper body or role authorized to modify that obligation.

## 7. Identifying Residual Risk After Treatment

One way to describe risk:

> Within **context**, **actor or event** can exploit **weakness or condition**, causing **impact on asset**. Which portion of risk do existing controls reduce, and which portion still remains?

For example:

> After the system checks permissions at download time and excludes download links from logs, authorized users can still save local copies of files on devices and share them externally. The system reduces unauthorized server-side access, yet does not fully control copy usage after legitimate download.

This does not mean solving everything with a single technology. It clarifies control limits and informs decisions on data types, export permissions, user obligations, or usage conditions.

### 7.1. Separating Types of Risks and Gaps

| Situation | Appropriate Recording |
| --- | --- |
| Control implemented and verified yet a loss path still remains | Residual risk with rationale and evidence limits |
| Control exists only in plans | Current risk and projected post-treatment level recorded separately |
| Unknown whether control works | Unknown gap or missing evidence; requires evaluation |
| Mandatory requirement unimplemented | Non-compliance gap linked to risk and treatment decision |
| Portion outside review cycle | Limitation or exclusion; do not auto-assign low risk |
| Risk accepted by authorized party | Risk with acceptance decision under defined conditions |

Do not force every case into the same “residual risk” label. Keep statuses clear enough for decision-makers to understand known levels.

### 7.2. Assessing Likelihood and Impact in Context

Weigh:

- Data sensitivity and volume.
- Which principals can trigger the scenario.
- Prerequisites and attack paths.
- Scope of affected tenants or features.
- Detection, blast-radius containment, and recovery capabilities.
- Control effectiveness alongside existing evidence.
- Uncertainty and unverified assumptions.

If the organization uses rating scales or scoring models, apply consistent definitions. Do not multiply arbitrary tier labels and treat the product as a precise estimate.

A “low” rating requires justification. High uncertainty must also reach decision-makers rather than being hidden inside a single number.

### 7.3. Do Not Infer Zero Risk from Passing Tests

A test suite proves tested scenarios met criteria under stated conditions. It does not prove no scenarios outside the test set, dependency bugs, or subsequent config changes can exist.

Residual risk must be explained using the model, controls, and evidence limits. Do not merely write “tests pass so no risk remains.”

## 8. Choosing Treatments and Deciding What Remains

After understanding risk, select one or a combination of options:

| Treatment | Meaning | Example in Invoice Export Feature |
| --- | --- | --- |
| Avoid | Remove or alter the activity creating the risk | Do not offer export types containing data unapproved for external release |
| Reduce (Mitigate) | Lower likelihood or impact | Restrict exported fields, check permissions at download, protect files and logs |
| Share or partially transfer | Allocate portion of handling or loss via appropriate agreements | Use specialized service with confirmed data and support responsibilities |
| Accept | Retain risk within decided scope and conditions | Accept limits on controlling copies after legitimate user download, with specific conditions |

Outsourcing an activity to a vendor does not transfer all accountability and does not make all impacts vanish. The organization must still govern service usage, outbound data, and the risk portion it retains.

### 8.1. Who Can Accept Risk?

Authorized roles depend on organizational rules, risk level, and asset types. This may require business owners, data owners, information security, or appropriate management levels.

Developers can analyze, propose, and supply evidence. Self-marking “accepted” on a task does not create a valid decision.

Decision-makers must be provided:

- Scenario and potential impacts.
- Scope of data, features, tenants, and timeframe.
- Existing controls and evidence.
- Unknown gaps.
- Alternative options with costs and limitations.
- Which requirements or policies are unmet, if any.
- Maintenance conditions and re-evaluation triggers.

Risk acceptance authority also has limits. One role cannot exempt obligations outside its authority. Applicable obligation sources must be identified before concluding an exception can be granted.

### 8.2. Decisions Need Scope and Expiration

A sound decision should state:

```text
Which risk is accepted?
Which versions, data, and user groups does it apply to?
For how long?
Based on which evidence and assumptions?
Which controls must remain operational?
Who monitors and who holds decision authority?
What triggers early re-evaluation?
Upon expiration, what must be fixed, re-assessed, or halted?
```

Do not use “accepted until there is time to fix” as a meaningful duration. An expired decision does not auto-renew merely because remediation work is unfinished.

### 8.3. Risk Acceptance Differs from Requirement Sign-Off

A requirement can pass while risk remains in a broader threat model. Conversely, an exception decision can exist for an unmet requirement.

Therefore, track separately:

- Requirement compliance status.
- Current risk level.
- Risk treatment status.
- Acceptance or exception decision status and expiration.

Collapsing them into one “done” cell loses vital information for operators and release approvers.

## 9. What Should a Residual Risk Record Contain?

| Field | Purpose |
| --- | --- |
| Risk ID | Consistent link to requirements and decisions |
| Scenario description | State principal/event, conditions, assets, and impact |
| Applicable scope | Version, feature, data, tenant, or environment |
| Exclusion link | Point to related out-of-scope item, if any |
| Existing controls | Describe implemented measures without mixing with plans |
| Evidence | Scoped test, review, or drill results |
| Remaining risk portion | Limitations not eliminated by existing controls |
| Assessment and certainty | Rationale for likelihood, impact, and missing information |
| Linked requirements | Obligations met, unmet, or lacking sufficient evidence |
| Treatment plan | Reduce, avoid, share, or propose acceptance |
| Risk owner | Person tracking and coordinating treatment |
| Decision-maker | Authorized role along with decision reference |
| Conditions and duration | Constraints to maintain and review milestones |
| Change triggers | Incidents or changes forcing re-opening of assessment |

Risk records and out-of-scope lists should link together without needing to merge into one single table. One exclusion can relate to multiple risks; one risk can cross multiple components both inside and outside scope.

### Example RR-EXP-01: Legitimately Downloaded Data Shared Further

```text
ID: RR-EXP-01

Scenario:
  User with export permission legitimately downloads a file, then shares copies
  with unauthorized recipients.

Scope:
  E1 export feature and approved data field set.
  Does not apply to data types unapproved for export.

Existing controls:
  - Export and download permissions by tenant, action, and object.
  - Field-set restrictions.
  - Request/download audit events per policy.
  - Server-side file lifecycle management.

Required evidence:
  Tests of permissions, exported fields, events, and file lifecycle
  for version E1.

Remaining portion:
  Deleting server-side files does not claw back already downloaded copies.
  Auditing does not by itself prevent sharing after legitimate download.

Status:
  Proposed for review and decision; not automatically treated as accepted.

Factors to consider:
  Data types, user groups, usage rules,
  detection and violation-handling mechanisms fitting context.

Re-evaluate:
  When adding sensitive fields, opening export permissions to new groups,
  or observing evidence of abuse.
```

The example does not assign low or accepted by default. Risk level depends on actual data types and real consequences.

## 10. Examples Distinguishing Three Commonly Confused Situations

### 10.1. Not Evaluating Vendor Internals

The team does not inspect code inside the object store. This is an out-of-scope item for direct review activities.

The team must still inspect machine permissions, download policies, and stored data. If necessary info about the vendor portion is missing, record the limitation and assumption needing verification. One cannot conclude “residual risk is low” merely from placing that portion out of scope.

**Conclusion:** an assessment limitation accompanied by boundary responsibilities; risk level still requires justification.

### 10.2. Download Links Remaining Usable After Permission Revocation

Suppose the requirement states:

> After at most 60 seconds from when permission revocation is recorded successful, the principal shall not download files based on the revoked permission.

Yet the current design issues direct links valid for 10 minutes without re-checking permissions at download time. If the link acts as a bearer credential, anyone holding the link can keep downloading throughout that window.

The actual mechanism must be verified, yet if this behavior occurs, the 60-second requirement is not met.

The team may consider checking permissions at the download point, an appropriate revocation mechanism, or an alternate design. Simply changing link lifetime to 60 seconds also fails to satisfy the full obligation if an old job can still mint new links using stale permissions.

If proposing temporary continued use of the design, create a non-compliance record, risk assessment, and properly authorized exception decision. Do not simply relabel it “outside E1 scope.”

**Conclusion:** a concrete non-compliance gap; requirement status and risk decision must stay separate.

### 10.3. Authorized User Copying Downloaded Data

Suppose in-scope requirements cover server access control, exported fields, and server-side file lifecycle. Those requirements have evidence of being met under defined conditions.

Legitimate users can still save and share data after download. This is a risk needing evaluation against existing control limits. If the organization decides to accept within a defined scope, store the decision and maintenance conditions.

If additional obligations apply regarding post-download usage controls, bring those obligations into assessment. Never use this example to assume every system is allowed to skip them.

**Conclusion:** can be residual risk even when in-scope requirements pass; acceptance still requires a separate decision.

## 11. Turning Affected Portions into Requirements and Evidence

Out-of-scope labels must pair with boundary obligations. The table below illustrates linking context to specification.

| Portion Not Directly Controlled or Modified | Requirement on System Under Responsibility | Suitable Evidence |
| --- | --- | --- |
| Identity provider | Accept only identities matching issuer, audience, and validity per chosen protocol | Test right/wrong issuer, wrong audience, expired, and error conditions |
| Storage repository operated by another team | Deny file downloads when principal lacks tenant and object permissions | Test rightful permissions, wrong tenant, wrong file, and relevant direct download paths |
| Error-capture library | Do not send passwords, tokens, and prohibited data to error destinations | Trigger errors using test data containing secrets and inspect actual output |
| Recovery procedure run by platform team | Reopen sensitive functions only when data and permission states meet recovery conditions | Drill with real keys, identities, and permissions within defined scope |
| External notification mechanism | Send only permitted fields and recipients; error behavior does not leak data | Test wrong recipients, send failures, retries, and inspect queue/log data |

### 11.1. Write Observable Outcomes Clearly

“Trust the identity system” is too broad an assumption. “Reject wrong-audience tokens and create no application session” is a concrete obligation.

“Secure storage repository” is also insufficient. Know who may read files, via which paths, for how long, and the outcome when permissions are invalid.

Requirements may need quantification if risk depends on time or data volume, such as revocation bounds, audit event latency, or recovery targets. Do not invent numbers solely to make documents look precise.

### 11.2. Choose the Right Type of Evidence

- Permission tests must observe both responses and data effects.
- Log data checks must inspect actual outputs in scope, including errors and auto-collected attributes.
- Latency requirements need measurement points, load, time sources, and handling of failed samples.
- Recovery requirements need recoverable data and business-reopening conditions.
- Portions untestable directly must record substitute evidence alongside its limitations.

Vendor documentation can support an argument, yet does not replace testing the application's integration configuration. Lacking authority to review vendor internals also does not allow reporting that part was tested.

## 12. Pre-Release Scope and Risk Reporting

A useful report helps recipients separate what was done, what is unknown, and what has been decided.

It can be structured into parallel information blocks:

| Content | What to Show |
| --- | --- |
| Scope | Version, features, environments, assets, and flows examined |
| Exclusions | What was omitted, rationale, and obligations retained at boundaries |
| Requirements | Met, unmet, insufficient evidence, or justified not-applicable |
| Assessment limitations | Unrun tests, missing data, unverified assumptions |
| Risks | Current level, rationale, remaining portion, and owner |
| Decisions | Treatment, acceptance, exceptions, conditions, and duration |
| Next steps | Remediation items, owners, and re-evaluation triggers |

### 12.1. Expressing Conclusions Within Accurate Scope

An appropriate conclusion might be:

> Verified authorization criteria of the file generation and download flow for version E1 in the described test environment. Did not assess internal code of the object storage provider. In-scope integration and access configurations were tested. Post-legitimate-download data usage risk awaits a separate decision.

Avoid replacing all of this with “system is secure” or “meets all requirements” when gaps remain.

### 12.2. “Not Applicable” Also Requires Justification

A requirement may be not applicable if its premise genuinely does not exist in scope. For example, a requirement dedicated to payment features does not apply to a system lacking payment flows or dependencies.

However, never mark not applicable merely because a control has not been implemented yet. If the system holds files with sensitive data, file-protection requirements do not vanish just because the team has not added authorization yet.

Retain rationale so others can re-verify when features change.

### 12.3. Conditional Release Needs Observable Conditions

If a decision permits release within a limited scope, conditions must be actionable and monitorable, such as:

- Enabled only for the approved set of data fields.
- Enabled only for user groups with defined permissions.
- Feature kill-switch and incident-response ownership exist.
- Clear re-evaluation deadline and remediation items exist.
- Controls serving as the decision basis remain operational.

This illustrates condition structure, not proof that any release option is acceptable. Suitability must be decided based on actual risk and authority.

## 13. When Must Assessment Be Re-opened?

Scope and risk are not fixed over time. Re-evaluate when:

- Adding sensitive data or increasing export data volume.
- Opening features to new tenants, roles, or access channels.
- Changing providers, machine permissions, authentication mechanisms, or storage.
- Changing lifetimes of files, sessions, links, or permission caches.
- Incidents, new findings, or evidence that controls are not operating occur.
- Restoring from backups alters permission states or data.
- Acceptance or exception decisions expire.
- Underlying assumptions no longer hold or cannot be verified as planned.

### Example: Changing Data Types

Initially files contained only invoice IDs and totals. Later the team added payment account details.

Risk acceptance decisions for the old field set do not carry over automatically to the new set. Sharing impact, data requirements, logging, and export permissions may change. Update scope, threat model, requirements, and related decisions.

### Example: A Control Supporting the Decision Is Disabled

If risk was accepted on condition that download events are logged and reconciled, disabling logging or losing reconciliation means the condition is no longer maintained.

Do not wait for a scheduled review cycle to record it. Handle per defined monitoring and decision mechanisms, including considering restricting or halting related features where appropriate.

## 14. Common Errors

| Practice | Issue | Fix |
| --- | --- | --- |
| “Third parties are out of scope” | Unclear which activities are excluded; integration obligations left blank | Record excluded portion and portion still needing control |
| “No code change so no review needed” | New changes may affect old data and permissions | Assess impact along flows and dependencies |
| “Untested so mark not applicable” | Turns missing evidence into groundless exclusion | Record limitation and unverified requirement |
| “Will add control so risk is already lowered” | Mixes projected level with current level | Separate plans, implementation, and evidence |
| “Risk accepted so requirement passes” | Blends governance decision with technical result | Keep two independent statuses and link them |
| “Using outsourced service transfers all risk” | Drops configuration, data, and retained losses | Allocate responsibilities obligation by obligation |
| “Exception until fixed” | No manageable re-evaluation milestone | Set deadline and action upon expiration |
| “Tests pass so zero risk remains” | Concludes beyond evidence scope | State limits and residual risk |
| “No incident yet so level is low” | Lacks evidence of likelihood and impact | Assess by context, controls, and uncertainty |

## 15. Self-Check Exercises

### Exercise 1: Distinguishing Exclusion from Non-Compliance Gap

A release does not modify the account recovery procedure. The team discovers this procedure could allow taking over an account with data export permissions.

Can they simply write “out of scope” and stop?

**Hint:** Distinguish change scope from security impact. They might not fix the procedure in the current release, yet risk to the export feature must still be recorded, assigned an owner, and treated or decided under proper authority.

### Exercise 2: Reading an Exception Decision Properly

The 60-second permission revocation requirement is unmet. A temporary decision permits using the current design for 14 days, with defined usage scope and compensating controls.

Does the requirement status become met?

**Hint:** No. Record the requirement as unmet, link the exception, conditions, decision-maker, and expiration date. Action is required at expiration; no auto-renewal.

### Exercise 3: Rewriting a Vague Exclusion

Original sentence:

> “Not responsible for storage repository security.”

Rewrite with fields: baseline scope, unreviewed portion, rationale, integration portion still reviewed, assumptions, owner, and re-evaluation conditions.

**Hint:** Not reviewing provider-operated infrastructure internals; still reviewing machine account permissions, download conditions, tenant isolation, outbound data, and failure behavior within application scope.

### Exercise 4: Identifying Residual Risk

An authorized user downloads an authorization-checked file and shares copies externally. The team satisfied server control requirements within set scope.

Can risk still remain?

**Hint:** Yes. Post-download data usage risk must be assessed per assets and applicable obligations. Passing in-scope requirements does not prove every loss path has been eliminated.

### Exercise 5: Distinguishing Unknown from Low

Backups are managed by another team. The app team does not know who holds decryption permissions yet writes “low risk because out of scope.”

**Hint:** This is missing info needing verification. Determine responsibilities, key usage permissions, data scope, and recoverability; do not infer low from non-assessment.

## 16. Questions to Finalize Scope and Handover

1. Does every out-of-scope statement clearly state the scope type?
2. Is any exclusion hiding an applicable obligation or a known defect?
3. Which obligations remain at boundaries for data, identity, authorization, logging, and recovery?
4. Which assumptions have evidence and which are missing?
5. Is current risk separated from projected post-treatment level?
6. Are unmet requirements reported accurately?
7. Who owns the risk, who holds decision authority, and until when is the decision valid?
8. Which conditions must be maintained and which changes force re-evaluation?
9. Does the report bound conclusions by version, environment, and actual evidence?

A clear scope makes work executable and acceptable. A clear risk record helps accountable parties understand achieved protection, unknowns, and remaining decisions. When the two link to requirements and evidence, exclusions become transparent decisions rather than gaps in security design.
