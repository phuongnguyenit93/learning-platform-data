# Distinguishing the Scope of a Change from Regression Scope

In the `VALIDATION_TESTING_STRATEGY` module, defining testing scope is deciding which behaviors, components, workflows, and risks must be validated before concluding a change is acceptable. When software changes, the team needs to verify both the newly requested behavior and existing behaviors that might be affected. These two scopes are related but serve different purposes.

**The scope of a change** focuses on the modified, added, or removed behavior and its corresponding acceptance criteria. **Regression scope** focuses on existing behaviors that need to be re-tested to detect unintended side effects caused by the change. Testing only the new part risks missing bugs spreading to existing features. Re-running every test without impact analysis can waste time while still failing to prioritize the right risks.

This lesson belongs to the **Testing Scope** chapter and guides how to define both scopes, perform impact analysis, select an appropriate regression level, and document the rationale for testing decisions.

## 1. Two Scopes Answer Two Different Questions

### 1.1. Scope of a Change

The change scope describes what the change is supposed to do and which directly related parts need validation. It is derived from requirements, bugs to fix, acceptance criteria, designs, and modified components.

This scope typically includes:

- New or fixed behaviors.
- Related business rules and input/output conditions.
- Modified states, data, and permissions.
- Success, rejection, error, and boundary branches of the changed feature.
- Interfaces or contracts introduced or adjusted by the change.
- Acceptance criteria and evidence needed to validate the requirement.

For example, a requirement to add customer-group discount codes can alter eligibility checks, final price calculation, discount display, and information saved on the order. Change testing scope must verify those exact rules, including valid codes, expired codes, ineligible cases, inapplicable cases, and canceled orders.

Change scope is primarily shaped by the question: **What must the system do differently after this change?**

### 1.2. Regression Scope

Regression scope is the set of existing behaviors that must be re-tested because the change could cause them to behave differently in unintended ways. Regression is not limited to modified lines of code. A small change can affect many features sharing data, rules, libraries, services, or interfaces.

Regression scope can include:

- Existing features using the same modified component or rule.
- Business flows passing through the affected component.
- Integrations receiving data or events from the modified part.
- User roles with access permissions to related features.
- Reports, notifications, stored data, or background jobs depending on the change's output.
- Quality attributes such as performance, security, compatibility, and stability if at risk of impact.

For instance, when changing order pricing logic to support discount codes, the team needs to re-check existing behaviors such as tax calculation, shipping fees, refunds, invoices, revenue reports, and payment processing. These behaviors may not be part of the new requirement, yet they can be impacted because they share the order total or pricing data.

Regression scope is shaped by the question: **What currently works properly that could be unintentionally altered by this change?**

### 1.3. Comparing the Two Scopes

| Aspect | Change scope | Regression scope |
|---|---|---|
| Objective | Validate new requirements or fixed behavior | Detect existing behaviors impacted unexpectedly |
| Starting point | Requirements, defects, acceptance criteria, and change design | Impact analysis, dependencies, and risks |
| Primary target | Behaviors added, modified, or removed | Existing behaviors related to the changed area |
| Expected outcome | Meets new requirements accurately | Preserves legacy behavior per specs and policies |
| Core question | What must change? | What must continue working properly? |
| Evidence | Results against acceptance criteria | Results consistent with previously validated behavior |

The two scopes can overlap. For example, a bug fix in fee calculation rules is both a changed behavior and an impact on existing billing flows. In a plan, a single scenario can be shared if it clearly demonstrates both the bug fix requirement and non-breakage of related behavior. However, both validation goals must be stated explicitly so neither is overlooked.

## 2. Why Change Scope Cannot Serve as Regression Scope

Source code or the list of changed files only shows where direct edits occurred. It does not reveal everything depending on that behavior. Conversely, running the entire test suite after every change can be expensive and is not always feasible.

Several reasons explain why regression scope is usually broader than the directly edited area:

1. **Shared components:** a function, library, or service can serve multiple features.
2. **Data dependencies:** changing data structures or calculations can affect reports, search, sync, and history.
3. **Flow dependencies:** one step changing in a workflow can alter outcomes in downstream steps.
4. **Integrations:** other systems may depend on the format, state, timing, or semantics of outgoing data.
5. **Permissions and security:** changing authentication or authorization can affect many roles and access points.
6. **Non-functional behavior:** changing queries, algorithms, or network calls can impact performance and stability.
7. **Configuration and deployment:** changing config variables, library versions, or initialization can affect different environments.

Therefore, running tests only on the modified code is insufficient to conclude there are no regression defects. The team needs to understand dependency relationships and select tests based on risk.

## 3. Defining the Testing Scope of a Change

Start from the requirement and precisely describe what is allowed to change. A vaguely described change leads to an incomplete or inconsistent testing scope.

### 3.1. Clarify Objectives and Acceptance Criteria

For each change, answer:

- What problem or need is being addressed?
- Who is affected and what outcome do they need to achieve?
- Which existing behaviors must stay unchanged, be fixed, or be removed?
- Under what conditions is the new behavior considered correct?
- Which cases must be rejected or handled via exception branches?
- Are there requirements for data, permissions, performance, security, or compatibility?

Acceptance criteria must describe observable and verifiable outcomes. "Discount codes work well" is not clear enough. It can be made specific: codes that are valid and match the customer group apply the discount according to rules; expired codes are rejected with an appropriate message; the post-discount total is non-negative and saved consistently on the order.

If a requirement conflicts with existing behavior or omits key rules, record the question and request confirmation from the authorized owner instead of guessing.

### 3.2. List Changed Elements

Examine the change from multiple angles, not just the file list:

| Angle | What to identify |
|---|---|
| Business logic | Which rules, conditions, states, and decisions change? |
| Interface | Which screens, APIs, messages, or contracts change? |
| Data | Which fields, structures, calculations, lifecycles, or data sources change? |
| Processing | Which algorithms, control flows, background jobs, or error handling change? |
| Permissions | Which roles or access rights are added, modified, or revoked? |
| Integration | Which services, events, formats, or exchange sequences change? |
| Operations | Which configurations, deployments, monitoring, or support processes are impacted? |

Combine information from requirements, designs, pull requests, database changes, configurations, and discussions with the development team. If discrepancies exist between requirement descriptions and actual implementation, record them for clarification.

### 3.3. Identify Direct Test Cases

For new or fixed behaviors, consider these scenario groups:

- Valid inputs and success flow.
- Invalid inputs, missing data, or wrong formats.
- Boundary values, limits, and transition conditions.
- Users or roles with insufficient permissions.
- States that do not allow performing the action.
- Error handling, timeouts, retries, and recovery.
- Duplicate requests, concurrent processing, or different event orders.
- Legacy data, new data, and compatibility if structural changes exist.

Not every change needs every scenario group. Choose cases based on actual rules and the consequences of failure. What matters is covering the change's acceptance criteria with clear evidence.

## 4. Impact Analysis to Determine Regression Scope

Impact analysis is the process of finding components, data, workflows, and behaviors that might be affected by a change. Its results form the basis for choosing regression scope.

### 4.1. Trace Direct and Indirect Dependencies

Starting from the changed component, find components that call it, are called by it, share data with it, or receive results from it. Consider both synchronous and asynchronous dependencies.

Example with a total price calculation change:

- Cart UI calls the pricing service.
- Order service stores the total price.
- Payment service uses the total price to create transactions.
- Invoicing service uses the total price to issue invoices.
- Refund service uses transaction and order data.
- Revenue reports aggregate completed order data.

Simple diagram:

```mermaid
flowchart TD
    A[Pricing rule change] --> B[Cart]
    A --> C[Order Service]
    C --> D[Payment]
    C --> E[Invoice]
    D --> F[Refund]
    C --> G[Revenue Report]
    E --> H[Reconciliation]
    F --> H
```

This diagram does not claim every system depends directly on the others. It illustrates how to map points requiring verification. In a real project, use architecture diagrams, interface documentation, source code, and confirmation from component owners to verify relationships.

### 4.2. Examine Impact Layers

Look beyond technical dependencies alone. A change can create impact across multiple layers:

| Impact layer | Analysis question | Regression scope example |
|---|---|---|
| Component | Which features share the modified code or library? | Screens and services sharing the pricing calculator |
| Data | Which data structures, values, or semantics change? | Legacy orders, reports, transaction history, and synced data |
| Workflow | Which business flows pass through the changed area? | Ordering, order cancellation, refunds, and reconciliation |
| Integration | Which consumers depend on the contract or events? | Payment gateway, invoicing, and shipping systems |
| Users and permissions | Which roles use or are affected by it? | Customers, support staff, and administrators |
| Non-functional | Which quality attributes could degrade? | Response time when the new calculation queries extra data |
| Environment and configuration | Which configurations or versions affect behavior? | Feature flags, tax configurations, and service versions |

### 4.3. Assess Proximity and Degree of Influence

Relationships to the change can be categorized as:

- **Direct impact:** components or flows used directly by the changed area.
- **Indirect impact:** components depending on outputs, data, or states of the changed area.
- **Shared impact:** multiple features using the same service, library, configuration, or data model.
- **Risk-based impact:** no obvious dependency, yet failure consequences would be severe or hard to detect.

Technical proximity does not equal risk level. A distant system on a diagram can suffer severe consequences if it receives bad data. A component close to the change may carry low risk if isolated and well-controlled.

### 4.4. Ask Questions to Uncover Missed Impacts

After building an initial dependency list, ask further:

- Are there features sharing the rule in a different repository or service?
- Are there reports or scheduled jobs using the changed data?
- Do external systems rely on event formats or ordering?
- Does legacy data need to remain readable after the change?
- Do cancellation, undo, or recovery flows use the same logic?
- Do specific roles use the feature differently from regular users?
- Could load limits or response time targets be affected?
- Do feature flags, customer-specific configurations, or environments alter behavior?

Include the answers in the impact analysis. Unclear points should be recorded as assumptions or questions to verify.

## 5. Selecting Regression Scope by Risk

Regression scope should be broad enough to control risk while fitting available time, resources, and change criticality. No single fixed test suite suits every change.

### 5.1. Factors Used for Prioritization

Evaluate each potentially affected behavior against these factors:

1. **Severity:** if the feature fails, how big is the impact on money, data, safety, rights, or core operations?
2. **Likelihood:** does the component change often, have high complexity, or frequently produce defects?
3. **Degree of dependency:** how many flows, systems, or roles use the component?
4. **Detectability:** are defects easy to observe or can they silently corrupt data?
5. **Recoverability:** can recovery happen safely or is manual data repair needed?
6. **Defect history:** has this area produced similar bugs or regressions before?
7. **Evidence reliability:** are existing tests stable and sufficiently representative?

A low, medium, high scale can be used for ranking. Scores aid discussion and comparison; they do not replace the judgment of business and technical owners.

### 5.2. Categorizing Test Scope

| Group | Content | When to run |
|---|---|---|
| Change tests | Cases directly validating new or fixed behavior | Any change with behavior needing validation |
| Local regression | Testing the component and nearest shared features | When changing a component with many consumers |
| Flow-based regression | Testing end-to-end workflows potentially affected | When the change sits on a key business flow |
| Risk-based regression | Testing features with high consequences or indirect dependencies | When time is limited or impact is widespread |
| Full regression | Running the broadest test suite feasible for the environment | Before major release milestones, major platform changes, or widespread risk |

These groups can be combined. A small change in a shared library may need local and flow-based regression. An architecture, data model, or authentication change may require a much wider regression scope.

### 5.3. Using Multiple Regression Tiers

Regression can be organized into tiers for early feedback:

- **Smoke test:** quick check of core features and system operability after deployment.
- **Targeted regression:** running scenarios directly related to identified components and dependencies.
- **Risk-based regression:** expanding to flows, roles, and integrations with major consequences.
- **Broad or full regression:** running a wide suite before release milestones when time and environments allow.

Smoke tests do not replace regression. A system that starts up and lets users log in can still miscalculate money, lose data, or break a less common business flow.

### 5.4. When to Expand Scope?

Expand regression scope when:

- The change affects shared components or integration contracts.
- Dependencies cannot be fully identified.
- There are data structure changes or data migrations.
- The change impacts authentication, authorization, payments, or core rules.
- Targeted tests reveal bugs outside the expected area.
- There is a history of regressions or current test quality is unreliable.
- Major platform, configuration, or foundational library changes occur.

If a regression bug is found, update the impact analysis and expand to areas sharing the same dependency. Do not just fix the failing case and re-run that single test without reviewing root cause and impact scope.

### 5.5. When Can Scope Be Narrowed?

Targeted regression can be chosen when reliable evidence shows:

- The change is isolated within a single component.
- Dependencies have been identified and can be verified.
- Other features do not share the modified data or behavior.
- Stable automated tests cover critical risks.
- No configuration, data, or integration changes expand scope.
- Residual risks are documented and accepted by the authorized owner.

Narrowing scope is an evidence-based decision. If dependency data is missing, do not treat "no impact found yet" as proof of no impact.

## 6. Example: Changing Order Pricing Rules

Suppose the product adds customer-group discounts. Before the change, order price was calculated from item prices, quantity, taxes, and shipping fees. After the change, the system must check the customer group and apply the matching discount.

### 6.1. Scope of the Change

Behaviors needing direct validation:

- Customers in eligible groups receive the right discount amount.
- Customers not in eligible groups receive no discount.
- Expired or invalid discount codes are rejected per policy.
- Rules for combining multiple discount types apply in the right order.
- Total amount is non-negative and rounded per rules.
- Discount values are saved and displayed consistently.
- When the customer changes quantity or customer group, price recalculates properly.
- When an order is canceled or refunded, the discounted amount is handled per policy.

These cases demonstrate that the new requirement works properly.

### 6.2. Regression Scope

Existing behaviors that could be affected:

| Existing behavior | Regression risk | Suggested regression tests |
|---|---|---|
| Tax calculation | Tax calculated on the wrong price base | Test orders with and without discounts per tax rules |
| Shipping fees | Free-shipping eligibility unexpectedly altered | Test free-shipping thresholds and regional fees |
| Payment | Amount sent to payment gateway differs from order total | Reconcile order total, payment request, and transaction |
| Invoicing | Pre-discount amount, discount, and post-discount total inconsistent | Check invoice content and stored data |
| Refunds | Refund amount does not match collected amount | Test full and partial refunds |
| Revenue reports | Revenue double-counted or computed on wrong value | Reconcile reports against representative orders |
| Cart | Total changes incorrectly when updating quantities | Test adding, removing, and updating item quantities |
| Order history | Legacy order data interpreted under new rules | Check readability and display of orders created before the change |

### 6.3. Deciding Regression Depth

If the change only modifies one pricing function, yet that function is used by the cart, orders, payments, and refunds, regression must cover those critical flows. If data structure or tax service changes are also present, expand scope accordingly.

A reasonable plan could include:

1. Run direct tests for all discount acceptance criteria.
2. Run unit and integration tests for pricing, tax, and shipping calculators.
3. Run representative end-to-end ordering, payment, and refund flows.
4. Reconcile order, transaction, and report data.
5. Run broader regression before release if the change touches shared services or foundational data.

Final scope must be based on the product's actual architecture and dependencies. The example above illustrates reasoning, not a mandatory list for every commerce system.

## 7. Example: Changing the User Authentication Mechanism

Suppose the system migrates from standard login sessions to a token refresh mechanism. Direct changes include token issuance, token refresh, expiration, and session revocation. Regression scope must examine existing behaviors using login state:

- Login, logout, and re-login.
- Navigating across pages requiring authentication.
- Role-based authorization and per-resource permissions.
- API calls from browsers and mobile apps.
- Behavior when multiple tabs or multiple devices are open.
- Session expiration while the user is actively working.
- Session revocation after password change or account lockout.
- Background tasks or integrations using identity information.
- Compatibility with supported browsers, devices, and app versions.

If only new token issuance is tested, the team could miss scenarios where a logged-out user can still access endpoints with an old token, or a role receives excess permissions. Because the change involves security and many shared flows, regression scope usually needs to expand and include evidence from both UI and API.

## 8. Managing Test Cases and Traceability

Scope is useful only when translated into test lists, owners, and evidence. Link each case to the change requirement or regression risk it validates.

### 8.1. Traceability Matrix

| ID | Requirement or behavior | Scope type | Related risk | Test | Evidence |
|---|---|---|---|---|---|
| CHG-01 | Apply discount to eligible groups | Change | Wrong discount price | Test eligible group | Total amount and discount breakdown |
| CHG-02 | Reject expired codes | Change | Wrong promo applied | Test expired code | Rejection result and message |
| REG-01 | Tax calculated right after discount | Regression | Wrong tax amount | Test discounted order | Tax breakdown and order total |
| REG-02 | Payment uses exact order total | Regression | Undercharging or overcharging | Reconcile order and transaction | Order record and transaction record |
| REG-03 | Refund matches eligible amount | Regression | Wrong refund amount | Test full and partial refunds | Refund record and reconciliation |

Additional fields like priority, environment, data, execution status, executor, and version can be added. What matters is tracing forward from change to tests and backward from risks to evidence.

### 8.2. Impact Analysis Template

Before finalizing regression scope, record:

| Field | Content |
|---|---|
| Change | Description of requirement, defect, or modified component |
| Direct components | Code, services, data, UI, or configurations changed |
| Dependencies | Components calling, called by, sharing, or receiving data |
| Business flows | Workflows potentially affected |
| Risks | Consequences if legacy behavior is altered |
| Proposed tests | Change and regression scenarios to run |
| Priority | Rationale based on impact and likelihood |
| Gaps | Unverified dependencies or evidence |
| Scope decision | Items included, deferred, or excluded |
| Approver | Person accountable for accepting scope and residual risks |

### 8.3. Explicitly Recording Test Exclusion Rationale

Not every test in the repository needs to run every time. When excluding a case from scope, record a rationale such as:

- No dependency relationship with the changed area per verified analysis.
- Covered by another scenario providing equivalent evidence.
- No longer applicable to the current version or feature.
- Deferred due to environment limits, with risk and handling plan.
- Already tested at another layer with appropriate evidence.

Avoid writing "not related" without justification. When the change or architecture changes, exclusion decisions must be reviewed.

## 9. Common Mistakes

1. **Equating change scope with regression scope:** testing only what was requested to change and ignoring dependent legacy behaviors.
2. **Relying solely on changed code files:** overlooking business flows, data, configuration, and integrated systems.
3. **Running the full suite out of habit:** wasting time without considering quality, relevance, and risk of each case.
4. **Running only smoke tests:** treating system startup and login as sufficient evidence of quality.
5. **Skipping data and background jobs:** failing to check reports, syncs, history, or asynchronous processing.
6. **Not checking recovery branches:** omitting cancellations, refunds, retries, and error handling after changes.
7. **Not tracing requirements to tests:** making it hard to know which criteria lack validation or why a test was chosen.
8. **Excluding tests without rationale:** assuming an area is unaffected simply because it is absent from the changed file list.
9. **Not updating scope when bugs appear:** continuing with the old plan even when new evidence shows wider impact.
10. **Not documenting residual risks:** approvers do not know which behaviors remain untested.

## 10. Checklist Before Finalizing Scope

- [ ] Objectives, requirements, and acceptance criteria of the change are understood.
- [ ] Directly changed behaviors, data, interfaces, and configurations are listed.
- [ ] Success, error, boundary, and recovery cases for the change are defined.
- [ ] Direct, indirect, and shared dependencies are analyzed.
- [ ] Impacts on workflows, data, integrations, roles, and quality attributes are reviewed.
- [ ] Severity, likelihood, and detectability are evaluated.
- [ ] Regression scope is chosen by risk and appropriate test tiers.
- [ ] Critical business flows have representative tests.
- [ ] Excluded or deferred tests are explicitly documented with rationale.
- [ ] Requirements, risks, test cases, and evidence are linked.
- [ ] Scope approver and residual risk acceptor are identified.
- [ ] Conditions exist to expand or re-review scope when new evidence emerges.

The scope of a change tells you what must be proven to be added or fixed correctly. Regression scope tells you which working behaviors must be protected from unintended side effects. By clearly distinguishing the two objectives, analyzing dependencies, and prioritizing by risk, the team can choose a test set that is both justified and proportional to the change's impact.
