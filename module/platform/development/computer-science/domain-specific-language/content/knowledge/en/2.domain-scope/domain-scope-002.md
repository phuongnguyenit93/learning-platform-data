# Identifying Stakeholders

When defining the domain scope for a Domain-Specific Language (DSL), it is necessary to clarify who understands the business domain, who will express rules using the DSL, who is affected by execution results, and who is responsible for maintaining the solution. These individuals or groups are collectively called **stakeholders**.

Identifying stakeholders is the step of finding the right people, the right roles, and the right concerns so that the DSL design solves real-world problems. If you communicate only with the project sponsor or the development team, the DSL may mismodel business rules, be difficult to use in daily work, or fail to meet operational and control requirements. Conversely, when all stakeholders are thoroughly understood, the design team has a solid basis for defining terminology, concepts, rules, syntax, semantics, and required tooling.

## 1. Who Are the Stakeholders in a DSL Project?

A stakeholder is an individual, group, or organization that can influence a DSL project, holds decision-making authority over the business domain, or is affected by how the DSL is designed and used. They do not necessarily write code or use a DSL editor directly.

For example, in a DSL describing an order fulfillment process, warehouse staff may be the ones executing a step of the process; domain experts explain inventory allocation rules; compliance staff define approval conditions; integration engineers connect to the warehouse system; and the operations team is responsible for deploying and monitoring the DSL runtime environment. All of them have concerns that need to be considered.

Some common stakeholder groups:

| Group | Common roles and concerns |
|---|---|
| Domain experts | Understand terminology, policies, processes, exceptions, and specialized rules. They help confirm whether the DSL model accurately reflects reality. |
| Business users | Use the DSL to describe configurations, rules, or workflows. They care about expressions being easy to understand, less error-prone, and suited to their work. |
| Business analysts or product owners | Gather requirements, set priorities, connect business goals with DSL requirements, and coordinate scope decisions. |
| DSL designers and language engineers | Build the domain model, syntax, semantics, validation checks, parser, interpreter, or compiler. |
| Application developers and integration teams | Integrate the DSL with applications, APIs, databases, or existing systems; care about data contracts, extensibility, and error handling. |
| Operations and platform administration teams | Deploy, configure, monitor, back up, manage permissions, and troubleshoot incidents for the DSL execution environment. |
| Information security, audit, and compliance | Define requirements for access control, data protection, traceability, record retention, and compliance with policies or regulations. |
| Sponsors and decision makers | Provide resources, set goals, accept risks, and approve key scope decisions. |
| Support, training, and affected users | Support users, create documentation, provide training, or absorb impacts when processes and tools change. |

The groups above are only suggestions. One person may fulfill multiple roles; one role may also be shared by multiple people. Therefore, **roles and responsibilities** should be recorded rather than only individual names or job titles.

### Distinguishing Stakeholders, Users, and Actors

These three concepts are related but not synonymous:

- **DSL users** are those who directly write, edit, validate, or run DSL content. Users may be business specialists, developers, or administrators.
- **Actors** are roles that interact with a system in a scenario or use case. Actors typically appear in process and interaction models.
- **Stakeholders** have a broader scope: they may not interact directly with the DSL yet still hold decision-making authority or bear its impact. For example, an audit department may not write DSL code but needs to trace change history and execution results.

An external system is also not automatically a stakeholder. It is necessary to identify the owner or responsible team for that system, because they are the ones who can explain integration contracts, technical limits, and operational responsibilities.

## 2. Why Identify Stakeholders Early?

A DSL represents a business domain using structured concepts and rules. Each stakeholder group views that domain from a different angle. Identifying them early helps the design team:

1. **Bound the domain scope accurately.** Domain experts clarify which activities belong to the domain, which lie outside the scope, and which adjacent domains need integration.
2. **Use the right language of the domain.** People working directly with the business help uncover terminology, synonyms, and words that carry different meanings across departments.
3. **Model rules and exceptions accurately.** Operators, approvers, and controllers can point out conditions, edge cases, and handling steps when a process fails.
4. **Design a DSL suited to its users.** DSL authors need readable syntax, meaningful error messages, and ways to validate before applying changes.
5. **Meet technical and operational requirements.** Integration, security, and operations teams clarify requirements for data, permissions, performance, observability, and recovery.
6. **Build consensus and adoption readiness.** Involving affected people early helps surface process changes, training needs, and rollout obstacles.

If a group is missed, critical requirements may surface only after the DSL has already been built. At that point, adding them may force the team to alter the domain model, semantics, or DSL program structure.

## 3. Starting from Domain Boundaries and Workflows

Do not build a stakeholder list merely by asking who is currently participating in the project. Start from the defined domain goals and boundaries, then trace actual work to find those who hold knowledge, decision-making power, or bear impact.

### 3.1. Clarify Goals and Boundaries

First, write concisely:

- The business problem the DSL needs to solve.
- The objects, processes, rules, or configurations the DSL will represent.
- What is included in scope and what is excluded from scope.
- Other systems, departments, or domains that exchange data with the domain under consideration.

The clearer the boundary, the more targeted stakeholder discovery becomes. For instance, if the DSL only describes warehouse allocation rules, the team needs to find those responsible for inventory, storage locations, and priority policies. The team also needs to identify who supplies order data and who receives allocation results.

### 3.2. Map Processes and Decision Points

Draw or describe the main steps of the process from start to finish. For each step, ask:

- Who initiates the work?
- Who executes or approves it?
- Who provides input data?
- Who receives the output or is impacted?
- Who monitors, handles exceptions, and resolves disputes?
- Who changes the rules when business policies or conditions change?
- Who operates the system supporting this step?

Do not examine only the happy path. Situations such as missing data, rejected transactions, out-of-stock items, canceled requests, timeouts, or extra approvals often expose stakeholders who do not appear in normal workflows.

### 3.3. Find Owners of Rules, Data, and Decisions

Every important concept in the domain should have a person or group who can explain and confirm it. For example:

- Who defines what makes an order valid?
- Who owns fee calculation rules or refund conditions?
- Who is responsible for inventory data quality?
- Who has the authority to change the status of a request?
- Who approves exceptions and who audits those decisions?

These questions help distinguish people who know how to perform the work from people who hold authority to confirm policy. Both roles may belong to the same person, but this should not be assumed.

## 4. Stakeholder Discovery Techniques

No single technique fits every domain. Combine multiple approaches to cross-check information from different perspectives.

| Technique | How it is conducted | Information that can be obtained |
|---|---|---|
| Interviews | Talk with each role about goals, tasks, decisions, data, pain points, and exceptions. | Deep expertise, actual responsibilities, undocumented rules. |
| Business workshops | Invite relevant groups to jointly describe processes, align on terminology, and discuss scenarios. | Differences in interpretation, cross-department handoff points, and decisions requiring consensus. |
| Job shadowing / observation | Observe users performing tasks in their working environment. | Manual steps, auxiliary tools, exceptions, and needs unspoken in interviews. |
| Document analysis | Read procedures, forms, policies, reports, data contracts, and system documentation. | Official terminology, approved rules, existing responsibilities, and constraints. |
| Tracing a concrete case | Pick one case end to end, ask who participates at each step, and what happens when errors occur. | Dependency chains, indirect actors, handoff points, and exception handling. |
| Snowball sampling / referrals | Ask interviewees which other roles need to participate or confirm. | Groups rarely visible on org charts who hold knowledge or bear impact. |

Some useful open-ended interview questions:

- What work do you need to complete in this process?
- What information or rules do you rely on to make decisions?
- What situations typically cause the process to stop or require manual handling?
- Who has authority to change rules? Who needs to be notified when rules change?
- To whom or which system is the output of this step passed?
- What risks arise if the DSL expresses or executes a rule incorrectly?
- What information do you need to see in order to trust and verify the results?

Ask about concrete work and scenarios rather than just asking participants which features they want. Interviewees often describe familiar solutions; the design team's job is to uncover the problem and need behind those proposals.

## 5. Creating a Stakeholder Register

After discovery, record the information in a **stakeholder register**. This document helps the team know whom to consult, why to consult them, and which decisions require their confirmation.

Fields that should be included:

| Field | Content to record |
|---|---|
| Role or group | Name of the business role or responsible group. |
| Scope of responsibility | Work, rules, data, or systems owned by the role. |
| Goals and concerns | Outcomes they need to achieve and what they want to ensure. |
| Domain expertise | Terminology, policies, or processes they can explain. |
| Decision authority | What they can approve, reject, or change. |
| Impact from DSL | How the DSL or its rollout affects their work. |
| Level of influence and interest | Basis for determining mode and frequency of engagement. |
| Mode of engagement | Interviews, workshops, model reviews, scenario testing, or receiving updates. |
| Representative and contact | Appropriate point of contact for coordination, if identified. |

Not every field needs full detail from the start. You can begin with role, responsibility, concerns, and engagement mode, then fill in more as domain understanding deepens.

### Example: DSL for Order Fulfillment Workflow

Suppose a team builds a DSL to describe the order fulfillment workflow from payment confirmation to delivery or order cancellation. An initial list might look like this:

| Stakeholder | Concerns to confirm | Impact on DSL design |
|---|---|---|
| Order processing specialist | Order validity conditions, states, and cancellation cases. | Define data types, valid states, and state transition rules. |
| Warehouse staff | Physical inventory, stock reservation, picking, and stockout handling. | Represent inventory check step, stock reservation, and insufficient-stock branch. |
| Payments department | Payment confirmation, refunds, and reconciliation. | Model payment conditions, execution permissions, and transaction outcomes. |
| Customer care | Address changes, cancellation requests, and customer notifications. | Represent events, conditions allowing changes, and notification actions. |
| Integration team | Data exchange with order, warehouse, and shipping systems. | Define exchange data types, field mappings, and integration error handling. |
| Security and audit team | Approval permissions, change history, and traceability. | Add authorization rules, logs, and audit information to retain. |
| Platform operations team | Workflow deployment, monitoring, error handling, and recovery. | Define runtime config, execution states, logs, and failure-handling mechanisms. |

The DSL snippet below only illustrates how concerns can lead to language requirements; it is not standard syntax:

~~~text
workflow FulfillOrder {
    when order.paymentConfirmed
    reserve inventory

    if inventory.available {
        create shipment
        notify customer
    } else {
        request replenishment
        notify order team
    }
}
~~~

Order specialists must confirm when the workflow starts. Warehouse staff must confirm the meaning of reserving stock and how availability is determined. Customer care must confirm which notifications are sent in each branch. The integration team must define the data and systems executing the actions. The audit team may require recording the result of each decision. A DSL construct is considered appropriate only after responsible parties confirm the relevant rules.

## 6. Assessing Influence and Engagement Approach

After compiling the list, the team needs to determine who must participate regularly, who needs consultation on specific decisions, and who only needs to be informed. A **power-interest matrix** can be used as a guiding tool:

| | High interest | Low interest |
|---|---|---|
| High influence | Collaborate closely; involve in scope, priority, and approval decisions. | Keep satisfied; provide timely information and consult when decisions affect their responsibilities. |
| Low influence | Update regularly and provide opportunities for feedback; they may clearly understand practical operational impacts. | Monitor level of influence; provide appropriate information when relevant changes occur. |

This matrix is not a tool for ignoring groups with less formal power. A front-line operator may lack approval authority yet thoroughly understand the exceptions that the DSL must support. The design team must weigh degree of impact, domain knowledge, and the risk of missing that group's input.

An **influence-impact matrix** can also be used if one wants to identify people with little decision-making power who experience major impact. For each stakeholder, choose an appropriate form of participation:

- **Responsible:** directly provides information or produces work outputs.
- **Accountable:** holds authority to confirm or approve results.
- **Consulted:** provides expertise or critique before a decision is made.
- **Informed:** receives information about relevant decisions and changes.

A RACI matrix can help clarify responsibilities for each activity. RACI typically distinguishes Responsible, Accountable, Consulted, and Informed. RACI should be created for specific activities such as confirming domain terminology, approving business rules, or accepting scenarios; a single broad label should not be assigned to an individual across the entire project.

## 7. Handling Differences and Conflicts Among Parties

Stakeholders may use the same word with different meanings or hold conflicting goals. For example, the business team wants flexibility to change offer conditions; finance wants tight limits to control costs; operations wants rules that are stable and easy to monitor.

When differences arise, the design team should:

1. Record the statement, scenario, and role raising the point; avoid turning an individual remark into a general rule.
2. Clarify the requirement type: mandatory regulation, internal policy, business goal, usage preference, or technical limitation.
3. Ask parties to provide concrete examples, including normal cases, boundary cases, and exception cases.
4. Identify who holds decision-making authority for each rule type. Do not let the development team decide business policies on its own.
5. Compare alternatives by impact, risk, cost, and feasibility; record the decision along with its rationale.
6. Translate agreed decisions into verifiable terms, rules, or constraints in the DSL model.

For example, two departments might disagree on whether a paid order can be canceled after the warehouse has started picking. The team needs to identify who owns the cancellation policy, which state counts as "picking started," and how payment or inventory should be handled. Once agreed, the rule must be described with examples and tests so everyone shares the same interpretation.

Not every wish can go into the DSL. A request may lie outside domain boundaries, contradict mandatory policy, or be technically infeasible. The team should explain why, record the decision, and point out where that requirement belongs if it falls under another system or process.

## 8. Checking List Coverage

The stakeholder list should be checked against the domain's processes and decisions rather than relying only on the number of people interviewed. The following questions can be used:

- Does every core concept and rule have someone with sufficient expertise to explain and confirm it?
- For every key step, have the executor, approver, and outcome recipient been identified?
- Do exceptions, error cases, and situations requiring manual handling have responsible stakeholders?
- Have owners of data and integrated systems been identified?
- Do security, audit, operations, and support requirements have designated points of contact?
- Have those who will directly write or use the DSL had an opportunity to test expressions and give feedback?
- Have those affected by process changes been involved or informed?
- For each important decision, is it clear who makes the final call and who needs to be consulted?

Next, hold a validation session for the list with business representatives and the technical team. Ask them to point out missing roles, duplicate roles, people without confirmation authority, or unrepresented concerns. The list must be updated when domain scope changes or when the team discovers additional related processes and systems.

## 9. Expected Outputs After Stakeholder Identification

The output of this step is not just a list of names. A useful set of deliverables usually includes:

1. **Stakeholder register:** roles, responsibilities, concerns, decision authority, and mode of engagement.
2. **Stakeholder map:** showing relationships among groups, information flows, handoff points, and related systems.
3. **List of concerns:** recording what each group needs the DSL to ensure, including constraints and risks.
4. **Glossary and concept owners:** identifying who explains or confirms each key domain term.
5. **Responsibility matrix and engagement plan:** specifying who is responsible, accountable, consulted, and informed for each activity.
6. **Open issues and decisions log:** recording unresolved differences, owners, and next steps.

These outputs serve as inputs for domain modeling, requirements specification, and DSL design. They help the team turn each stakeholder's concerns into reviewable items, such as data types, rules, conditions, events, permissions, error messages, integration capabilities, or operational requirements.

## 10. Common Mistakes

- **Asking only sponsors or managers.** They may understand goals yet miss daily operations, exceptions, and friction points.
- **Equating stakeholders with DSL users.** Auditors, data owners, or affected parties may not write DSL directly yet still hold critical requirements.
- **Relying solely on the org chart.** Actual roles and decision flows may differ from titles or reporting lines.
- **Ignoring exception cases.** Lists often omit people handling errors, disputes, cancellations, rollbacks, and abnormal situations.
- **Recording opinions without establishing authority.** An experienced person is not necessarily the person authorized to approve policy.
- **Letting one group dictate terminology for the entire domain.** Word usage across departments must be cross-checked and clear definitions agreed upon.
- **Treating the list as static.** When domain boundaries, processes, or integrated systems change, stakeholders may also change.
- **Inviting many people without a clear engagement goal.** Every discussion should state clearly what needs confirmation and what decisions must be reached.

## 11. Recommended Execution Process

Stakeholder identification can be carried out in the following sequence:

1. Write down the DSL's goals and domain boundaries.
2. Describe workflows, decisions, data, and exception scenarios within scope.
3. List roles that execute, approve, supply data, receive results, operate, and control.
4. Interview, observe, and cross-check documentation to validate the initial list.
5. Record concerns, decision authority, influence level, and engagement mode in the register.
6. Clarify conflicts, identify authoritative decision makers, and document decisions.
7. Confirm the list with group representatives and update it as domain understanding evolves.

The quality of this step is shown by whether the team can clearly answer: **who understands and owns each rule of the domain, who will express or use the DSL, who is affected by the outcomes, and who has authority to confirm related decisions**. Once those questions have answers and are documented, the team has a reliable foundation to continue defining concepts, requirements, and the scope of the Domain-Specific Language.
