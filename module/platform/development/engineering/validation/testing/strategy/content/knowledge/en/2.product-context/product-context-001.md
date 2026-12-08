# Identifying Users, Business Goals, and Critical Journeys

A validation testing strategy is only meaningful if it verifies whether the product solves the right problem for the right users and produces the outcomes the business needs. Therefore, before choosing testing methods, writing scenarios, or defining scope, the team needs to understand the product context: who uses the product, what they want to accomplish, what results the business expects, and which journeys have the greatest impact on those outcomes.

Within the scope of **VALIDATION_TESTING_STRATEGY**, defining the product context provides the foundation for selecting hypotheses to validate, suitable participants, representative situations, and sufficiently reliable evidence. Skipping this step makes it easy for the team to test features that are easy to see but have little value, or optimize a single metric without improving user experience and business outcomes.

## 1. Identify Who the Users Are and What They Need to Achieve

### Distinguish Between Users, Customers, and Stakeholders

In a product, the person who pays, the person who makes the purchasing decision, and the person who directly uses the product may be different people. The team needs to accurately name each party's role so it does not design research or test scenarios based on an overly simplified picture.

| Role | Meaning | Questions to Answer |
|---|---|---|
| Direct user | The person who interacts with the product to complete a task | What are they trying to do? What makes the interaction hard or easy? |
| Buyer or approver | The person who decides to purchase, renew, or allocate budget | What outcome makes them see the investment as worthwhile? |
| Administrator | The person who configures, assigns permissions, and manages accounts or data | What do they need to control and observe? |
| Affected party | Someone who does not interact directly with the product but is impacted by the outcome | How does the product affect their work or rights? |
| Operations and support | Personnel who handle deployment, customer care, or incident resolution | What information and tools do they need to support users? |

One person may hold multiple roles. Conversely, a single role may consist of multiple groups of people with different needs. Record differences that affect behavior, permissions, expectations, or risks; there is no need to create a separate persona for every minor variation.

### Segment Users by Needs and Context

Useful segmentation helps the team recognize people with different goals or usage conditions. The following dimensions can be considered:

- **Goals and jobs to be done:** which tasks users want to complete and what the end result is.
- **Frequency and proficiency:** whether they use the product daily or only occasionally; whether they are beginners or experienced users.
- **Usage context:** used in an office, in the field, on mobile devices, under unstable network conditions, or under time constraints.
- **Permissions and responsibilities:** which data they are allowed to view, create, edit, approve, or delete; who could be affected by mistakes.
- **Accessibility constraints:** language, accessibility needs, devices, network bandwidth, and other support requirements.

Avoid segmenting solely by age, job title, or demographics if those factors do not explain product-related behavior or needs.

### Describe Needs Using the Job the User Wants to Complete

A useful phrasing structure is:

> When [context or trigger], I want to [task to complete], so that [desired outcome or value].

For example: “When starting a new project, a team lead wants to assign tasks and track progress in one place so that the whole team knows what to do next.” This sentence describes the context, need, and outcome. It does not prescribe a solution upfront, such as “needs a screen with five buttons.”

For each primary user group, document:

1. The most important goal and why that goal matters.
2. What triggers the need.
3. How they are currently solving the problem, including manual workarounds or alternative tools.
4. Obstacles, risks, and conditions that prevent them from completing the job.
5. Signs indicating they have achieved the desired outcome.

This provides the basis for writing testable hypotheses. For example: “Administrators can invite colleagues and set up access permissions without asking support” is a hypothesis about self-service capability; the team can test it using task observation, completion rate, and the number of times assistance is needed.

### Rely on Evidence Instead of Assumptions

User profiles and needs must be built from data with clear sources. Commonly useful sources include:

- User and buyer interviews to understand goals, decisions, and how they frame the problem.
- Observing users perform work in real contexts to uncover workarounds, secondary tools, and exception handling.
- Analyzing usage data to find drop-off steps, completion times, error frequencies, and differences across segments.
- Reading support tickets, complaints, feature requests, and notes from sales or implementation teams.
- Usability testing prototypes to see whether users understand the proposal and can complete tasks.

Each source has its own limitations. Interviews reveal what users think and remember, but do not always accurately reflect behavior. Analytics data shows what happens, but often does not fully explain why. Combine multiple sources and clearly note what is observation, what is interpretation, and what is an assumption that needs testing.

## 2. Define Business Goals and the Value to Be Created

### Connect Business Goals to User Value

Business goals describe the outcomes the organization wants to achieve, such as increasing recurring revenue, reducing support costs, expanding the customer base, or lowering operational risk. Product goals explain how the product will contribute to those outcomes. User value explains why users will choose and continue using the product.

These three layers need to align with one another. For example:

- The business wants to increase the conversion rate from trial customers to paid plans.
- The product needs to help new customer cohorts realize value in a shorter time.
- Users need to set up a workspace, invite colleagues, and complete their first task easily.

If the team only sets a goal like “increase clicks on the sign-up button,” it might improve clicks without improving whether users actually receive value. A good goal expresses the outcome, target audience, and measurement timeframe or scope.

### Translate Goals into Observable Metrics

It is helpful to distinguish outcome metrics from leading indicators:

- **Outcome metrics** reflect the ultimate goal, such as renewal rate, recurring revenue, task completion rate, or support cost per customer.
- **Leading indicators** reflect behaviors likely to contribute to the outcome, such as successful setup rate, rate of inviting a first team member, or time to first task completion.
- **Guardrail metrics** help detect when improving one metric causes harm elsewhere, such as error rate, support tickets, service cancellations, access violations, or response time.

When selecting a metric, clearly define:

- How the numerator and denominator are calculated.
- Which user groups, customers, or transactions are included.
- The measurement window and when tracking begins.
- The data source and how missing or duplicate events are handled.
- The current baseline and the change threshold considered meaningful.

For example, “increase activation rate” is not specific enough. The team must agree on which action constitutes activation, whether it is calculated across all registered accounts or only eligible accounts, and over what duration from sign-up it is measured.

| Business Goal | User Value to Deliver | Trackable Metrics | Guardrail Metrics |
|---|---|---|---|
| Increase trial-to-paid conversion rate | Users recognize the product's value before the trial ends | Core task completion rate; conversion rate by customer segment | Early churn rate; number of support requests |
| Reduce support costs | Users resolve common tasks on their own | Self-service completion rate; support contacts per account | Task failure rate; satisfaction level |
| Increase regular usage | Users have a clear reason to return and complete work | Weekly retention rate; repeat task completion rate | Disabled notifications; churn rate |

The metrics above are examples. Each product must select metrics suited to its business model, stage of maturity, and actual user behavior. Avoid choosing too many primary metrics, as that dilutes decision-making. Identify one primary outcome, a few leading indicators, and the necessary guardrail metrics.

### Frame Goals as Testable Hypotheses

A good hypothesis clearly states the user group, the change or solution, the expected outcome, and the evidence used to evaluate it. You can use the following structure:

> We believe that [change or solution] will help [user group] [fulfill need], thereby improving [outcome or metric]. We will test this hypothesis using [method and evidence]; the hypothesis is supported when [evaluation criteria].

For example: “We believe that a step-by-step setup guide will help new administrators invite team members and create their first task without assistance, thereby reducing time to first value. We will observe new users performing the task and track completion rate, completion time, and the number of help requests.”

Before testing, define what will cause the team to keep, adjust, or reject the hypothesis. Without decision criteria, results are easily interpreted in favor of initial expectations.

## 3. Map Journeys and Identify Critical Journeys

### What Is a Journey?

A user journey describes the sequence of steps from the moment a need arises until the user achieves the outcome, including touchpoints with the product, people, and related systems. A journey may begin before the user opens the application and end after they finish interacting with the application.

A UI flow usually describes steps inside a single feature. A journey is broader: it encompasses goals, context, expectations, emotions, touchpoints, handoffs between parties, and how problems are handled. Therefore, testing a UI flow successfully is not enough to conclude that the journey meets the user's need.

### Define Starting and Ending Points

Before mapping a journey, answer:

- What need or event initiates the journey?
- Who initiates it and who participates in subsequent steps?
- What outcome does the user consider complete?
- Does the journey have off-product touchpoints or dependencies on third-party systems?
- What happens after completion: confirmation, notification, payment, support, or a follow-up action?

Too narrow a scope may miss the real root cause of a problem. Too broad a scope makes the map difficult to use for decision-making. Choose a specific goal and trace far enough to confirm the user truly achieves that goal.

### Document Steps, Touchpoints, and Obstacles

For each step, document at a minimum:

| Element | What to Describe |
|---|---|
| Stage | Major phase in the journey |
| Actor | User, administrator, support staff, or system |
| Step goal | What the actor wants to achieve |
| Actions and touchpoints | Actions in the app, email, website, phone call, or internal process |
| Data and state | Input data, access permissions, state before and after the action |
| Expected outcome | Condition to move to the next step |
| Obstacles and risks | Confusion, errors, waiting, data loss, wrong permissions, or external dependencies |
| Improvement opportunities | Ways to reduce effort, increase clarity, or support recovery |

Map both the happy path and likely branches. Commonly overlooked branches include invalid data, insufficient permissions, undelivered emails, network interruptions, unresponsive external services, duplicate submissions, and users needing to resume after dropping off mid-way.

In particular, describe how users recognize failures and continue their work. An error message may be technically accurate yet still cause the journey to fail if it does not indicate the cause or recovery step.

### Select Critical Journeys

Not every journey requires the same level of validation investment. Prioritize based on these factors:

1. **Business value:** does the journey directly impact revenue, customer retention, costs, or strategic objectives?
2. **Importance to users:** if it fails, do users lose the ability to complete core work?
3. **Frequency and reach:** does the journey occur frequently or affect many users or customers?
4. **Severity of consequences:** could failures cause data loss, incorrect transactions, information exposure, permission violations, or severe disruption?
5. **Uncertainty:** does the team still lack evidence about needs, comprehension, usability, or feasibility?
6. **Dependencies:** does the journey involve multiple systems, operations teams, or third parties?

Each factor can be scored on a consistent scale to support discussion, though scores are only a comparison tool. Journeys with serious security, privacy, safety, or compliance risks require priority review even if their frequency is low.

A good priority list explains why a journey was selected, who is affected, and what evidence is missing. Avoid ranking solely by traffic volume: an infrequent journey with severe consequences can still be critical.

## 4. Example: Setting Up a SaaS Workspace

Suppose a team is validating a SaaS product that helps teams collaborate on work. This is an illustrative example showing how to connect users, business goals, and journeys; actual metrics and hypotheses should be tailored to the product's real data.

### Users and Goals

| Group | Primary Need | Related Business Outcome |
|---|---|---|
| Team administrator | Set up the workspace, invite members, and assign permissions correctly | Trial account is activated; onboarding effort is reduced |
| Team member | Understand what needs to be done and complete the first task | Team realizes value early and is likely to return |
| Buyer or manager | Know whether the team is using the product effectively and meeting requirements | Increases conversion and renewal likelihood |
| IT or security department | Control access and handle data according to policy | Reduces risk and supports organizational rollout |

### Critical Journey

| Stage | User Goal | What Needs Validation |
|---|---|---|
| Create account and workspace | Start using the product without getting stuck at registration | Users understand required information; input errors provide guidance to fix |
| Initial configuration | Set up appropriate teams and permissions | Default permissions are understandable; admins know who can view or edit data |
| Invite members | Bring the right people into the workspace | Invitations are sent and received; invitation status is clear; a resend option exists |
| Create first task | Transition from setup to real work | Members understand how to create, assign, and update tasks |
| Return and collaborate | Continue working with the team | Notifications are helpful; state updates consistently; users can find pending work |

From this map, the team can select several hypotheses:

- New administrators can configure permissions and invite members without assistance.
- New members can understand and complete their first task after accepting an invitation.
- Teams can return to the product to continue work without recreating data or spending too long searching.

Evidence can include task observation with representative users, invitation acceptance rate, rate of teams creating their first task, time to first value, number of support requests, and retention rate. Edge cases must also be tested, such as expired invitations, recipients who already have an account, users lacking sufficient permissions, and members leaving the team.

This example shows that a single journey can involve multiple roles and multiple metrics. Testing only that the “Send Invitation” button returns success still leaves the team unaware of whether the recipient receives the invitation, can join, or can complete a task.

## 5. Turn Product Context into a Validation Testing Strategy

After identifying users, goals, and journeys, connect them into a traceable chain:

**User Group → Need → Business Goal → Journey → Hypothesis → Evidence → Decision.**

Each hypothesis should link to a specific journey and a specific outcome. From there, the team selects appropriate methods:

| Question to Validate | Suitable Method | Evidence to Collect |
|---|---|---|
| Do users have this problem and is it important enough? | Interviews, job observation, support ticket analysis | Real-world scenarios, frequency, current workarounds, and consequences |
| Do users understand the proposal or prototype? | Concept testing, usability testing | Interpretation, confusion points, task completion level |
| Can users complete the journey using the product? | End-to-end task testing, field trials | Completion rate, time, errors, steps requiring help |
| Does the change improve behavior or outcomes? | Controlled experiments where appropriate, cohort analysis | Metric differences, uncertainty, and guardrail metrics |
| Is the journey reliable under real-world conditions? | Integration testing, failure and recovery testing, permission testing | System state, data consistency, ability to resume after failure |

Product validation testing and technical testing complement each other. User research may show that a solution is easy to understand, yet the system may still save incorrect data. Functional testing may prove that a button behaves as specified, yet fail to prove users can complete meaningful work. The strategy must combine evidence of value, usability, and system behavior according to the risk of the journey.

When designing research or testing, select participants who match the identified user groups. Clearly specify recruitment criteria, usage context, devices, permissions, and experience level. Inviting only power users or internal staff may yield results that do not represent new users or groups with different usage conditions.

Before starting, agree on how results will be recorded. For instance: what counts as successful completion, when assistance is counted, how severe errors are classified, and who has authority to decide whether to continue, adjust, or stop a hypothesis. This helps the team interpret evidence consistently.

## 6. Common Mistakes

- **Equating buyers with users:** the needs and success criteria of the two groups may differ; identify their roles and influence separately.
- **Treating assumed personas as facts:** any claim lacking evidence must be marked as an assumption and included in the validation plan.
- **Choosing easy-to-measure metrics over meaningful ones:** clicks or logins do not by themselves prove users received value.
- **Mapping only the happy path:** ignoring errors, access permissions, waiting times, and recovery leads to underestimating real-world risk.
- **Testing only screen by screen:** one successful step does not guarantee the entire journey completes.
- **Ignoring guardrail metrics:** improving conversion while increasing errors, complaints, or data risk can worsen business outcomes.
- **Not defining decision criteria upfront:** teams easily interpret ambiguous results according to expectations rather than evidence.

## 7. Required Outputs Before Test Planning

A sufficient product context summary should contain the following:

1. **Product scope:** the problem the product solves, scope boundaries, and key systems or stakeholders.
2. **User groups:** roles, needs, context, priority levels, and evidence sources.
3. **Business goals:** desired outcomes, primary metric, leading indicators, and guardrail metrics.
4. **Critical journeys:** start point, end point, steps, touchpoints, dependencies, failure branches, and recovery paths.
5. **Hypotheses to validate:** user group, need, change, expected outcome, and evaluation criteria.
6. **Evidence gaps:** what is known, what is assumed, and questions needing further research.
7. **Priorities and rationale:** which journeys or hypotheses need testing first, based on value, frequency, consequences, and uncertainty.

The summary can be reviewed using the following questions:

- Can the team clearly explain who the primary users are and what job they want to accomplish?
- Are business goals directly linked to user value?
- Do the metrics have sufficiently clear definitions and data sources to be measured?
- Do journeys include off-UI touchpoints and critical failure branches?
- Has the team selected priority journeys based on impact and risk?
- Does each hypothesis have an evidence-collection method and decision criteria?
- Have unvalidated assumptions been clearly documented?

Once these answers are sufficiently clear, the team can move on to designing the test plan: defining research questions, participants, methods, scenarios, data to record, and decision criteria. Product context needs to be updated when new evidence emerges, when user groups change, or when business goals shift. It is a living input to the validation strategy, not a one-off document to be created and forgotten.
