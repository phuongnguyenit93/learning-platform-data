# Selecting Work Products for Review Before Execution

Static testing helps uncover ambiguities, contradictions, omissions, and latent defects in work products before the software is executed. Work products can be requirements, user stories, acceptance criteria, designs, data models, API contracts, source code, test scripts, test data, or deployment configurations. Reviewing the right document at the right time can prevent defects from propagating to later stages, reduce rework costs, and establish a reliable foundation for dynamic testing.

Within the scope of **VALIDATION_TESTING_STRATEGY**, the team needs to select work products based on validation goals, risk, degree of change, and defect-detection capability. Not every document requires the same review type or level of rigor. A sound decision explains which products need to be reviewed, why, who participates, what is checked, and what evidence shows that issues have been addressed.

## 1. Understanding Work Products and Static Testing

### What is a work product?

A work product is any output created during the definition, design, construction, testing, deployment, or operation of a product. It can be a document, model, code, configuration, data, or analysis result.

Some common groups of work products include:

| Stage | Work product | Examples |
|---|---|---|
| Discovery and requirements | Goals, requirements, user stories, acceptance criteria | Business rules, user flows, completion conditions |
| Analysis and design | Architecture, flow diagrams, interface designs, data models | Sequence diagrams, ERDs, prototypes, access control |
| Integration | API specifications, schemas, event contracts, connection configurations | OpenAPI, JSON schema, webhook contracts |
| Development | Source code, migrations, scripts, configurations | Pull requests, SQL queries, feature flags |
| Testing | Strategies, plans, test cases, checklists, data | Test charters, test oracles, test data sets |
| Release and operations | Runbooks, deployment guides, alerts, support documentation | Rollback plans, dashboards, incident handling guides |

A single work product can be used by multiple teams. For example, acceptance criteria both guide development and serve as the basis for test design and acceptance. Therefore, a defect in a foundational document can propagate to many other outputs.

### What is static testing?

Static testing evaluates work products without executing the software under test. This activity can include:

- Manual review of documents, models, source code, or configurations.
- Walkthroughs where the author presents the content and participants analyze it together.
- Technical reviews or inspections following a structured process.
- Static source code analysis using tools to detect defect patterns, quality issues, or security risks.
- Automated checks of formatting, schemas, rules, and consistency.

Static testing can begin at the requirements stage and continue throughout the development lifecycle. It helps detect defects before creating executable builds, real data, or integration environments.

### Distinguishing static testing and dynamic testing

| Aspect | Static testing | Dynamic testing |
|---|---|---|
| Subject | Work products and their structure | Executing software |
| Method | Reading, analyzing, checking rules, or using analysis tools | Running software with inputs and observing results |
| Timing | Can be performed as soon as a work product is created | When an executable component exists in a suitable environment |
| Examples | Requirements review, code review, static analysis | Unit tests, API tests, system tests, UAT |
| Types of issues commonly detected | Ambiguity, missing requirements, contradictions, structural errors, code smells, dangerous data flows | Incorrect runtime behavior, integration errors, performance issues, environment-dependent failures |
| Limitations | Does not prove actual runtime behavior of the system | May not cover every path or every state |

The two approaches complement each other. A clear requirement can still be implemented incorrectly; source code with no static analysis warnings can still behave incorrectly in a real environment. Static review does not replace dynamic testing, and dynamic testing cannot fully compensate for missing or ambiguous requirements.

## 2. Why Work Products Must Be Selected for Review

### Optimizing defect detection timing

The cost of fixing a defect usually increases once the defect has propagated to multiple work products or is discovered after deployment. For example, if a fee-calculation rule is wrong in the requirements, the team can fix the criteria and design before writing code. If it is only discovered after building, integrating, creating data, and testing, the scope of rework can be much larger.

Early review helps:

- Clarify goals and criteria before implementation.
- Detect contradictions between requirements, designs, and contracts.
- Reduce rewriting code or scripts due to misunderstandings.
- Detect security, privacy, and operational risks early.
- Establish traceability from needs to testing and acceptance.

### Focusing on areas with high risk and impact

Review resources are limited. If every document is reviewed to the same depth, the team may spend time on low-importance outputs while high-risk products remain unexamined.

Factors that increase the need for review include:

- Errors can cause serious consequences for users or the business.
- The work product is an input for multiple teams or multiple stages.
- The content is complex, novel, hard to understand, or relies on many assumptions.
- There are major changes to requirements, architecture, data, or dependencies.
- The output involves money, access permissions, sensitive data, safety, or compliance obligations.
- Defects are hard to detect via dynamic testing or hard to recover from after release.

### Reviewing by validation objective

Not every work product needs to be reviewed to find the same type of issue. For example:

- Requirements review aims to detect ambiguity, missing conditions, contradictions, and unmeasurable criteria.
- Design review aims to detect missing flows, failure points, responsibility boundaries, and architectural issues.
- API contract review aims to detect schema errors, data semantics issues, and error rules.
- Source code review aims to detect obvious logic errors, complexity, security issues, and convention violations.
- Test case review aims to detect missing scenarios, unclear oracles, and unsuitable data.
- Runbook review aims to detect missing operational steps, ambiguous rollback conditions, and missing support contacts.

Review objectives must be tied to the specific work product and risks, rather than simply asking participants to "read through it and see if there are any issues."

## 3. Defining Selection Criteria

### Assessing importance to the product

First, determine how the work product affects goals and user journeys:

- Does it describe or determine a core journey?
- Does it define critical business rules, data, or permissions?
- Does it affect multiple components or owning teams?
- Is it used as a basis for development, testing, acceptance, or operations?
- If it is wrong, will the impact scope be a single component or the entire product?

Foundational work products generally deserve priority because errors in them can propagate. For example, an incorrect access-control model can affect APIs, interfaces, data, and test cases.

### Assessing the likelihood and consequence of defects

Use the risk assessment method agreed upon by the team. Consider:

- The likelihood that the work product contains defects or omissions.
- The impact if a defect goes undetected.
- The ability to detect the defect using other methods.
- How difficult it is to recover or fix after use.
- The level of uncertainty in existing evidence.

Complex scoring is not needed for every product. For small outputs, a simple checklist may suffice. For requirements or designs affecting sensitive data, payments, or access control, deeper evaluation and appropriate specialists are needed.

### Assessing complexity and novelty

A work product requires more thorough review when it has one or more of the following characteristics:

- New technology, architecture, or business model.
- Many states, conditions, and exception branches.
- Joint ownership by multiple teams or dependencies on external services.
- Complex data rules or permissions.
- Documentation created from unverified assumptions.
- Authors lacking experience with the business domain or technology.

Novelty does not automatically mean high risk, but it lowers confidence in past experience and historical data. The team should examine additional evidence and invite people with appropriate expertise.

### Assessing the degree of change

A product that was reviewed previously may still need re-review when it changes significantly. Indicators include:

- Changes to requirements or acceptance criteria.
- Changes to data structures, APIs, or event schemas.
- Changes to algorithms, permissions, or business flows.
- Changes to providers, versions, or integration configurations.
- Critical bug fixes or refactoring of sensitive areas.
- Changes affecting documentation, guides, or operational procedures.

The re-review scope should be based on the changed parts and dependent products. It is not always necessary to repeat the entire review if the change is small, but cascading impacts and related links must be checked.

### Considering detection capability by tools or other methods

Some errors are easy to detect automatically, such as invalid formatting, invalid schemas, lint rule violations, or missing references. Some issues require human judgment, such as whether a requirement fits the need, whether a message is misleading, or whether a design fits the usage context.

Selecting products and review methods should consider:

- What can tools check accurately?
- What false positives might tools generate, or what types of defects might they miss?
- Which specialists are needed to interpret results?
- Is additional manual review required?
- Can the same evidence be used for multiple objectives without reducing reliability?

A successful tool run should not be treated as proof that the entire work product is correct.

## 4. Work Products That Should Commonly Be Reviewed

### Requirements, user stories, and acceptance criteria

This is a critical input because it guides design, development, and testing. It should be reviewed when requirements are newly created, significantly changed, or used as the basis for an important journey.

Points to examine:

- Are the goals and target users clear?
- Are scope and out-of-scope conditions stated?
- Is terminology consistent and unambiguous?
- Are business rules, preconditions, and postconditions complete?
- Are error cases, exceptions, and access permissions described?
- Are acceptance criteria observable and verifiable?
- Are there contradictions with other requirements, policies, or flows?

For example, a requirement stating "the system sends notifications quickly" cannot be tested without defining the notification type, measurement start point, time threshold, error conditions, and handling when the provider is unavailable.

### Architecture, design, and data models

Reviewing these outputs before building helps catch decisions that could have broad impact:

- Are components and responsibilities clearly separated?
- Are data flows and control flows complete?
- Are trust boundaries, authentication, and authorization represented?
- Are there single points of failure, circular dependencies, or unrecoverable paths?
- Does the data model have appropriate keys, constraints, uniqueness, and lifecycle rules?
- Does the design meet required load, scalability, observability, and recovery needs?
- Is it compatible with currently supported systems and versions?

For diagrams, both accuracy and understandability must be checked. A clean-looking diagram that lacks error flows or ownership boundaries is still insufficient as a basis for test design.

### API specifications, schemas, and integration contracts

These products must be reviewed before consuming and providing teams implement independently. Check:

- Endpoints, methods, data types, and required fields.
- Field semantics, units, time zones, and default values.
- Error codes, retry conditions, timeouts, and usage limits.
- Authentication, authorization, data scope, and secret protection mechanisms.
- Idempotency, event ordering, webhooks, and duplicate handling.
- Versioning rules, backward compatibility, and change notifications.
- Whether request/response examples are consistent with the schema.

A contract missing timeout rules or asynchronous states can cause two teams to implement correctly according to their own interpretations yet fail to interoperate during integration.

### Source code, migrations, and configurations

Reviewing source code before merging or releasing can uncover logic errors, complexity, security issues, and maintenance risks. Common objectives include:

- Does the logic match requirements and acceptance criteria?
- Are untrusted inputs and boundary data handled?
- Are access permissions checked at appropriate boundaries?
- Is there a risk of exposing secrets, personal data, or sensitive information in logs?
- Are errors, timeouts, transactions, and resources handled properly?
- Do migrations preserve data and have an appropriate recovery plan?
- Do configurations have safe default values and contain no secrets?
- Is the code readable, testable, and compliant with project conventions?

Static analysis tools, secret scanning, dependency scanning, and linting can supplement human review. Tool results need to be triaged, false positives handled, and linked to quality policies.

### Test plans, test cases, and test data

Reviewing the test plan and test cases before execution helps avoid running a test suite that lacks clear objectives or clear oracles.

Check:

- Are test objectives linked to requirements and risks?
- Are scope, assumptions, environments, and dependencies clear?
- Are preconditions, execution steps, and expected results specific enough?
- Are normal, boundary, error, and recovery scenarios appropriately covered?
- Is the data representative and reproducible?
- Is unauthorized use of sensitive data avoided?
- Can results be observed, recorded, and traced?
- Are stop, pass, fail, and bug-reporting criteria consistent?

A test case stating "verify successful login" without specifying the account, state, execution steps, or success conditions will be difficult to execute consistently.

### Release, operations, and support documentation

Review operational work products before handover or release:

- Are deployment instructions in the right sequence with clear conditions?
- Are configurations, secrets, and permissions managed securely?
- Are appropriate rollback, backup, and restore procedures in place?
- Do dashboards and alerts indicate actionable signals?
- Do runbooks include diagnostic steps, contacts, and escalation conditions?
- Does support documentation describe states and remediation steps accurately?
- Are ways to handle backlogged data, transactions with unknown outcomes, or dependency incidents defined?

If a product has critical journeys, lacking a runbook or recovery guide can turn a controllable technical error into a prolonged incident.

## 5. Prioritizing Work Products with a Selection Matrix

### Using consistent criteria

The team can score review priority according to several criteria. For example, on a 1–5 scale:

| Criterion | Guiding question |
|---|---|
| Impact if wrong | What consequences could a defect in this product cause? |
| Likelihood of defects | Is the content complex, novel, ambiguous, or historically defect-prone? |
| Degree of change | Has the product changed significantly recently, or have its dependencies changed? |
| Propagation level | How many other components, teams, or documents rely on it? |
| Difficulty of late detection | If not reviewed now, will defects be hard to detect or fix later? |

A total score or matrix can be used to sort the list, but score levels and thresholds must be defined. Ordinal scales should not be multiplied or added and treated as exact probabilities. Scores only support discussion and decision-making.

### Example priority matrix

| Work product | Impact if wrong | Complexity / change | Propagation level | Review decision |
|---|---|---|---|---|
| Fee and tax calculation rules | High | Medium | High | Business and technical review before implementation |
| Access control model | Very high | High | High | In-depth review with security owner |
| Payment webhook contract | Very high | High | High | Cross-team review and automated schema validation |
| Help content for secondary feature | Low | Low | Low | Informal review or sampling |
| Test cases for registration journey | High | Medium | Medium | Review before execution and oracle confirmation |
| Service recovery runbook | High | High | Medium | Operations review and rehearsal where appropriate |

The levels in the table are illustrative examples. The team must adjust them based on the product, users, obligations, and actual defect history. An output with very high impact may still require mandatory review even if other criteria are low.

### Selecting review scope when the product is large

For large work products, you can divide by section, sample, or focus on high-risk areas. Sampling must have a sound rationale:

- Select sections with complex logic or major changes.
- Select flows handling sensitive data or critical permissions.
- Select integration and handoff points between teams.
- Select parts with a history of defects or difficulty in dynamic testing.
- Include representative cases and several exception branches.

Sampling is inappropriate when policies or consequences require full inspection, such as certain security controls, financial rules, or mandatory acceptance conditions. If only a portion is reviewed, the reviewed parts and the limitations of the conclusion must be clearly stated.

## 6. Choosing the Right Review Type for the Product

### Informal review

Informal review fits small outputs, low-risk changes, or discovery stages. The author can ask a colleague to read and provide direct feedback. This approach is fast and easy to organize, though it usually yields less evidence and lower control.

At minimum, clarify the reading objective, reviewers, and how important issues are recorded. A casual chat should not be used as the sole evidence for high-consequence products.

### Walkthrough

In a walkthrough, the author guides participants through the work product, explaining context, decisions, and usage. This format is useful when content is new, complex, or needs input from multiple perspectives.

For example, an architect presents an integration diagram so development, QA, and operations teams can trace data flows, find omissions, and agree on error scenarios. Participants can ask questions, raise scenarios, and log issues during the session.

### Technical review

A technical review focuses on evaluating technical suitability, correctness, maintainability, compliance with standards, or requirement fulfillment. Reviewers need relevant expertise and an understanding of evaluation criteria.

For example, the security team reviews the authorization model; the platform team reviews API contracts; the data team reviews migrations and consistency.

### Inspection or structured review

Inspection typically follows a stricter process: defining objectives, roles, independent preparation, defect logging, classification, rework, and re-verification. This format suits critical, complex, or compliance-regulated work products.

Not every product needs a formal inspection. Choose a level of rigor commensurate with the consequences of an undetected defect and the organization's evidence requirements.

### Automated static analysis

Automated tools can check source code, configurations, schemas, documentation, or dependencies against predefined rules. Examples include:

- Linters and formatters to check conventions and code structure.
- Static application security testing (SAST) to find code patterns with security risks.
- Secret scanning to detect credentials that may have been committed to the repository.
- Dependency scanning to find libraries with known vulnerabilities or licenses requiring review.
- Type checkers and compiler analysis to detect type errors or invalid references.
- Schema validators to verify data and contracts.
- Link checkers or documentation validators to detect broken links and invalid structure.

Tools only check the rules and scope they understand. Teams must manage configurations, versions, severity levels, false positives, and exceptions. Automated results do not replace semantic evaluation or assessment of user needs.

## 7. Determining Review Timing and Conditions

### Reviewing when the work product is mature enough

Reviewing too early may lack enough content to evaluate; reviewing too late allows defects to propagate to other outputs. Choose timing appropriate for the product type:

| Work product | Suggested timing | Readiness conditions |
|---|---|---|
| Requirements and acceptance criteria | Before designing or developing based on the requirements | Goals, scope, and relevant users are defined |
| Architecture and design | Before building components dependent on those decisions | Main flows, boundaries, and assumptions are present |
| API / schema contracts | Before parties implement independently | Versions, data fields, and error rules are defined |
| Source code | Before merging or releasing | Changes are sufficiently complete, with description and related tests |
| Test plans / test cases | Before executing the test campaign | Objectives, environment, data, and oracles are ready |
| Runbooks and deployment docs | Before handover or deployment | Execution steps, conditions, and support contacts are present |

Some products require multiple review rounds. For example, architecture may be reviewed at a conceptual level first, then reviewed in detail once contracts and designs become clearer.

### Defining entry and exit criteria

Before starting, agree on:

- The work product version and scope to be reviewed.
- Objectives, criteria, or checklists used for evaluation.
- Participants and their roles.
- Preparation time and how comments are recorded.
- Authoritative reference documents.
- How issues are classified and who decides in case of disagreement.

After the review, clear outcomes are needed: logged issues, severity, assignees, deadlines, and the decision to accept or require re-review. For critical products, maintain an audit trail confirming the reviewed version.

### Re-reviewing when changes occur

When a work product changes after a review, assess the impact of the changes on earlier conclusions. A minor wording edit may not require a full re-review; a change to a schema, permissions, or fee-calculation rules may require an in-depth review and additional testing.

Record the version, changed sections, approver, and dependent products needing re-examination. Avoid continuing to use old review results as evidence for a different version without impact assessment.

## 8. Organizing Effective Reviews

### Selecting participants for needed perspectives

Reviewers should be selected based on knowledge and objectives, not just job titles. You may need:

- Someone who understands requirements and business goals.
- A domain expert to verify rules and exceptions.
- An architect or developer to evaluate design and code.
- QA to evaluate testability, oracles, and coverage.
- Security, privacy, or compliance specialists when relevant data and obligations apply.
- Operations and support to evaluate deployability, monitoring, and recovery.
- User representatives to evaluate language, journeys, and fitness for work.

One person can cover multiple perspectives, but do not assume one individual can evaluate every area in depth.

### Independent preparation before the review meeting

Participants need sufficient time to read the work product and reference documents. The author should send the specific version, objectives, and key questions to focus on. Effective reviews generally avoid having people read the document for the first time during the meeting.

In structured reviews, participants can log issues independently beforehand, then classify and discuss them together. This reduces the risk of an early opinion overly influencing the rest of the group.

### Logging actionable issues

A finding should describe:

- The relevant location or section.
- The observed issue.
- Why it is an issue or which criterion is violated.
- Potential consequences or risks.
- A proposed fix or question needing clarification.
- Priority level and assignee.

For example: "In section 4.2, the criterion only states 'notifications are sent quickly' without specifying a time threshold or measurement start point. QA cannot determine pass/fail; the business owner needs to define the threshold and behavior when the provider is slow."

Distinguish defects from questions, improvement suggestions, and personal preferences. Not every comment is a defect requiring a fix. Use the agreed criteria to decide.

### Tracking fixes and closing issues

After the review, the author or assignee must address each finding. Reviewers or authorized personnel verify that critical issues have been resolved. If not fixed, document the rationale and who accepted the risk.

An item should not be marked closed simply because a response was posted. Verify that the updated content meets the criteria, or that a documented exception approval exists.

## 9. Example: Selecting Work Products for a SaaS Onboarding Journey

Suppose a SaaS product allows an administrator to create a workspace, invite members, assign permissions, and start work. The journey depends on identity, email, and internal authorization platform services.

### Identifying work products to review

| Work product | Risk if wrong | Review type | Timing |
|---|---|---|---|
| User stories and acceptance criteria | Users do not know invitation status or completion conditions | Walkthrough with business and QA | Before design |
| Permission model | Members view or edit out-of-scope data | Technical review with security specialist | Before implementation |
| Member-invitation API contract | Two services interpret states and errors differently | Cross-team review and schema validation | Before integration |
| Invitation-handling code | Duplicate sends, missed sends, or wrong permission grants | Code review, SAST, and unit tests | Before merge |
| Journey test cases | Missing expiration, resend, or insufficient-permission cases | Review with QA and business owner | Before execution |
| Support runbook | Unable to identify stuck invitations or safely reprocess them | Operations review and walkthrough | Before release |

### Example findings from review

Suppose the acceptance criteria only state "administrators can invite members." During review, the team notices there are no specifications for:

- Email addresses already existing in the system.
- Expired invitations and resending.
- Recipients who are already members.
- Administrators lacking invitation permissions.
- Email sent successfully but status-update webhook delayed.

The team clarifies the states and expected results before implementation. From there, the API contract can define invitation states; test cases can cover the branches; and the runbook can guide handling stuck invitations.

This example shows how a requirements review can prevent omissions from cascading into design, code, testing, and operations. Reviewing upstream work products yields significant leverage when done before multiple teams rely on them.

## 10. Measuring Review Effectiveness

### Choosing metrics that reflect outcomes

You can track:

- Number and severity of issues detected by product type.
- Percentage of issues detected before execution or before release.
- Number of defects found in later stages that could have been caught earlier in review.
- Time from detection to resolution and verification.
- Rate of recurring issues in the same type of work product.
- Rate of automated alerts confirmed as real issues.
- Review cost and time compared to the value of defects prevented.

Do not optimize solely for the number of defects found. A review with few findings is not necessarily ineffective; the product may have been well prepared. Conversely, a high defect count may reflect a thorough review or problems in the product-creation process.

### Evaluating both effectiveness and cost

A review that is too shallow can miss issues; a review that is too heavy can create bottlenecks. Consider:

- Was the product reviewed at the right time?
- Did participants have the right expertise?
- Were the findings useful and actionable?
- Were issues resolved before causing impact?
- Is there duplication between manual reviews and automated tools?
- Can checklists or guides be improved to reduce repeat defects?

Data should be analyzed by product type, risk level, and stage. Do not use a single metric to evaluate individual productivity or pressure people into generating many findings.

## 11. Common Mistakes

- **Reviewing all products equally:** fails to reflect risk level, complexity, and consequences.
- **Reviewing only source code:** overlooks requirements, designs, contracts, test cases, and operational docs.
- **Reviewing too late:** defects have already spread across outputs and become costly to fix.
- **Not defining review objectives:** participants read without knowing what types of issues to look for.
- **Choosing unsuitable participants:** missing business, security, QA, or operations perspectives.
- **Relying solely on tools:** tools do not fully understand semantics and user context.
- **Confusing suggestions with defects:** reviews turn into preference debates and lose focus.
- **Not tracking findings:** issues are logged without an owner or verification.
- **Not re-reviewing after major changes:** old conclusions no longer hold for the current version.
- **Using defect count as the sole measure:** can encourage trivial findings or distorted reporting.

## 12. Required Outputs Before Moving a Work Product to Execution

A sufficient selection and review plan should contain:

1. **Work product catalog:** type, version, author, consumers, and stage.
2. **Review objectives:** types of issues to detect and evaluation criteria.
3. **Priority assessment:** impact, defect likelihood, degree of change, propagation, and late-detection difficulty.
4. **Scope decision:** selected products, sampled sections, and rationale.
5. **Review type:** informal, walkthrough, technical review, inspection, or automated analysis.
6. **Participants:** expertise, roles, and responsibilities.
7. **Timing and conditions:** version, reference documents, preparation time, and entry criteria.
8. **Review outcomes:** findings, severity, assignees, deadlines, and verification status.
9. **Exceptions and residual risks:** unreviewed parts, rationale, approver, and follow-up actions.

Before moving a work product to the next step, review:

- Does the product affect critical goals or journeys?
- Have consequences if wrong been evaluated?
- Have novelty, complexity, and changes been considered?
- Were the right method and reviewers selected?
- Are criteria and reference documents clear?
- Have critical findings been resolved or accepted by the proper authority?
- Has the post-review version been identified and recorded?
- Have review limitations been documented so dynamic testing can continue verification?

Selecting the right work products enables static testing to catch defects when they can be addressed at low cost and prevents defects from propagating to later stages. The catalog and review rigor must be updated when goals, risks, architecture, or ways of working change. As a result, review activities produce usable evidence within the validation strategy and support decisions to proceed to development, test execution, or release.
