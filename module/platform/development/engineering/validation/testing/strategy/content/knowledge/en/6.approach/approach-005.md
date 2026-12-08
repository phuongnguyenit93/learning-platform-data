# Experience-Based and Error-Hypothesis Testing

Experience-based testing is a way of designing and executing tests by drawing on knowledge, professional intuition, product understanding, and lessons from past defects. Testers use experience to spot fault-prone areas, question unclear assumptions, and try situations that requirement documents or existing test suites may not address.

A representative technique of this approach is **error guessing**. Testers rely on understanding the system and common failure modes to anticipate what could go wrong, then design actions or data aimed at exposing that fault. For instance, when testing a login feature, a tester might submit the form repeatedly, enter very long strings, use a locked account, send concurrent requests, or drop the network right after submitting.

This approach is especially valuable when requirements are incomplete, systems are complex, testing time is tight, or the team has a rich defect history. It helps uncover issues difficult to capture as rules upfront. However, outcomes depend on the quality of the practitioner's experience and reasoning. Therefore, experience-based testing must be organized purposefully, produce traceable evidence, and complement other testing techniques.

## 1. The Nature of Experience-Based Testing

Specification-based testing techniques usually start from documented requirements, models, or rules. Experience-based testing adds another information source: what practitioners have learned from building, using, operating, and investigating defects in the system.

Sources of experience can come from:

- Understanding of the business domain, users, and real-world usage scenarios.
- Knowledge of architecture, technologies, frameworks, databases, and protocols.
- Defects that previously appeared in the product or similar systems.
- Operational incidents, customer support feedback, and user complaints.
- Recent changes, complex code areas, or hard-to-control dependencies.
- Patterns of common faults in UI design, data processing, authorization, and integration.
- Intuition built through repeated cycles of test design, execution, and analysis.

Experience is not merely years of tenure. Someone with many years of experience but little exposure to a specific domain may not predict domain-specific bugs well. Conversely, a new team member may spot confusing assumptions or odd behavior because old habits do not color their perspective.

Thus, the team should combine multiple viewpoints: domain specialists, developers, testers, operations staff, and actual product users. This diversity increases the ability to identify different classes of defects.

### When Does This Approach Add Value?

Experience-based testing is typically helpful in situations where:

- Requirements lack detail or do not describe all exception behaviors.
- A quick check is needed for a change or a new build.
- The product has many interactions and states difficult to enumerate completely.
- The team holds data on past defects or live incidents.
- A new feature has unfamiliar behavior needing exploration.
- Predefined test suites do not cover unusual assumptions or boundaries.
- Understanding the product is needed before finalizing a detailed test plan.

This approach is also valuable after fixing a defect. A tester can leverage the root cause and conditions that triggered the bug to find additional related cases, rather than re-running only the single scenario that reproduced it.

## 2. Distinguishing Experience-Based Testing from Other Approaches

Testing approaches complement each other. Experience should not be viewed as a replacement for requirements, test design, or automated testing.

| Approach | Primary Guiding Source | How Tests Are Selected |
|---|---|---|
| Specification-based | Requirements, acceptance criteria, models, and rules | Build cases from described behaviors |
| Structure-based | Source code, architecture, and control flow | Select tests to exercise required structures or branches |
| Experience-based | Knowledge, intuition, defect history, and practical understanding | Anticipate weak spots, explore behavior, and try fault-inducing scenarios |

For example, with a money transfer feature:

- Specification-based: the team checks valid amounts, limits, and balance rules.
- Structure-based: the team inspects handling branches in transfer code and error conditions.
- Experience-based: the tester tries submitting the same request multiple times, transferring concurrently from two sessions, dropping the network after confirmation, or entering amounts with unusual decimal precision.

A single test can originate from multiple approaches simultaneously. A tester may anticipate duplicate-submission bugs from experience, then convert that scenario into a reproducible, automated test case. What matters is understanding the origin of the hypothesis to know why the test was chosen and which risk is being checked.

## 3. What Is Error Guessing?

Error guessing is a technique where the tester uses experience and knowledge of likely mistakes to proactively craft test scenarios. Rather than waiting for a supplied list of cases, the tester asks: "What could go wrong here?" and "How can I interact with it to expose that problem?"

A good guess usually rests on a testable hypothesis. For example:

- Hypothesis: the system handles double-clicking the submit button improperly.
- Action: send the same request consecutively or concurrently.
- Expected result: only one valid transaction is recorded, or the system returns the same result via idempotency.
- Evidence: API response, transaction records, and post-action data state.

A hypothesis does not have to be right. The goal is creating a test capable of confirming or refuting the claim. If no bug exists, the result still informs the team about system behavior under the tested conditions.

### Sources for Forming Error Hypotheses

**Past defects.** If an earlier version lost data when a user navigated away mid-save, recheck that situation across features sharing a similar save mechanism.

**Technology-common bugs.** Web systems often face session-state bugs, caching issues, input encoding flaws, or concurrent requests. Distributed systems face duplicate messages, out-of-order arrivals, timeouts, or partial failures.

**Domain characteristics.** Financial systems require attention to rounding, negative signs, currency units, and duplicate transactions. Scheduling systems require attention to time zones, daylight saving transitions, double booking, and adjacent time slots.

**Deployment characteristics.** Changes in configuration, access permissions, library versions, or deployment order can cause bugs appearing only in a specific environment.

**User behavior.** Users may click buttons repeatedly, enter unusual data, open multiple tabs, hit the browser back button, abandon workflows mid-way, or act in uncommon sequences.

**System signals.** Logs with recurring warnings, rising response times, errors affecting only one user segment, or inconsistent data states all suggest new hypotheses.

## 4. A Workflow for Conducting Error Guessing

Error guessing can occur freely during an exploratory session, yet still benefits from a structured process to keep focus and help the team learn from outcomes.

### Step 1: Understand the Feature's Goal and Boundaries

Learn what the feature does, who uses it, what data is processed, which states can change, and which components participate. Identify unclear assumptions or points that could cause severe consequences if faulty.

For example, with an update-shipping-address feature, understand whether the address is saved to the profile or the order, when the address becomes locked, which roles can edit it, and whether data syncs to a shipping service.

### Step 2: Gather Relevant Signals and Experience

Review past bugs, incidents, support feedback, code changes, logs, and common pitfalls in the technology stack. Speak with developers or domain experts to spot fault-prone areas.

There is no need to read every document. Focus on information capable of changing hypotheses or priorities.

### Step 3: List Error Hypotheses

Write brief, specific hypotheses. A hypothesis can state:

- Fault-inducing condition or action.
- Potential faulty behavior.
- Consequence to users or data.
- Reason for suspicion, such as similar past bugs or complex processing logic.

Example: "If a user submits profile update requests concurrently from two devices, the later update may overwrite newer data without warning."

### Step 4: Prioritize

Prioritize hypotheses by impact, likelihood, exposure, and detectability. Hypotheses involving data loss, information exposure, erroneous transactions, or unrecoverable states typically need early testing.

If time is short, pick tests likely to provide the greatest evidence. Do not try to execute every guess merely because it was listed.

### Step 5: Design Actions and Expected Results

Each hypothesis needs an executable check. Define input data, initial state, actions, environmental conditions, and evidence to observe.

Expected results must be clear enough to distinguish right from wrong behavior. If acceptable behavior is unknown, record it as a question to verify with product or technical owners.

### Step 6: Execute and Observe

Run the test; observe the UI, API responses, data state, logs, metrics, or inter-service messages. When anomalies appear, try reproducing under controlled conditions to distinguish product defects from environment or test-data glitches.

### Step 7: Record Results and Expand Selectively

If a defect is found, save reproduction steps, data, environment, actual results, expected results, and evidence. If no defect is found, record the tested conditions and limitations of the check.

From the findings, expand to related cases. For example, if duplicate submissions do not create duplicate transactions yet a late request overwrites state incorrectly, try additional message orderings and slow-response scenarios.

## 5. Common Categories of Error Hypotheses

A starter list helps testers ramp up faster. This list is not a mandatory checklist; select items fitting the feature and architecture.

### Input and Data

- Leaving mandatory fields blank.
- Entering overly long or overly short strings.
- Using Unicode characters, Vietnamese diacritics, leading/trailing spaces, or control characters.
- Entering negative numbers, zero, very large numbers, decimals, or invalid formats.
- Using non-existent dates, leap days, different time zones, or timestamps right on boundaries.
- Sending wrong data types, missing fields, or extra fields.
- Using duplicate data, stale data, or references to deleted objects.
- Modifying data after the screen loads but before submitting.

### State and Operation Sequence

- Performing an operation when the object is in an inappropriate state.
- Clicking submit repeatedly or refreshing the page right after submitting.
- Navigating back to the previous page and resubmitting the form.
- Opening the same object across multiple tabs or devices.
- Performing two concurrent updates.
- Sending requests out of the expected order.
- Cancelling a workflow mid-way and resuming it later.
- Acting after the login session has expired.

### Permissions and Security

- Accessing another user's resources by altering identifiers.
- Calling APIs directly even when the UI hides the action button.
- Using locked, expired, or under-privileged accounts.
- Attempting to modify roles or sensitive attributes in requests.
- Reusing old tokens after logging out or having permissions revoked.
- Checking whether sensitive data leaks into messages, logs, or error responses.

Security checks must be performed in authorized environments and scopes using appropriate test data.

### Integration and Dependencies

- External service does not respond.
- Responses arrive late or out of order.
- Receiving the same message multiple times.
- Connection drops after the service processes the request but before the caller receives the response.
- Data between two services falls out of sync.
- One service succeeds while another fails.
- Timeouts, consecutive retries, or circuit breakers changing state.
- Dependent service returns missing, malformed, or incompatible data.

### UI and Experience

- Resizing the window or rotating the device during interaction.
- Using the keyboard instead of a mouse.
- Clicking buttons repeatedly while the UI is loading.
- Refreshing or closing the page mid-operation.
- Losing connectivity and reconnecting.
- Using supported browsers or versions.
- Entering long content that overflows layout or obscures action buttons.
- Checking whether error messages clearly guide recovery.

### Performance and Resources

- Creating many records or loading large datasets.
- Issuing many concurrent requests.
- Keeping sessions open long-term and repeating operations.
- Sending requests while the system is busy.
- Checking behavior when memory, connections, or storage approach limits.
- Testing sudden traffic spikes and sudden drops.
- Observing response times with cold caches versus warm caches.

Not every scenario in this list constitutes a defect. They are prompts for forming hypotheses; expected results must rely on system requirements, contracts, and design.

## 6. Practical Example: Error Guessing for Login Functionality

Suppose an application allows users to log in using email and password. Basic requirements state that valid users can log in and invalid users receive an error message.

Testing only one valid account and one wrong password may miss critical behaviors. An experienced tester forms additional hypotheses.

| Hypothesis | How to Test | Expected Result |
|---|---|---|
| Email is not normalized consistently | Enter email with uppercase letters or leading/trailing spaces | System handles per published rules and does not mistakenly create accounts |
| Multiple consecutive login requests can be sent | Click login repeatedly or send concurrent requests | No abnormal multiple sessions created; rate/attempt limits enforced properly |
| Error message reveals account existence | Try non-existent email and wrong password | Message does not disclose account details beyond policy |
| Old session stays active after logout | Log in, copy token, log out, and retry old token | Token is invalidated per session policy |
| Account lock is not enforced consistently | Try logging in with a locked account | System rejects and creates no session |
| Session gets recorded despite error response | Drop network during login then inspect session state | Session state is consistent and outcome is determinable |
| UI mishandles long input | Enter very long email or password | UI still validates data and responds appropriately |
| Rate limits can be bypassed across addresses | Test via simulated methods allowed by security policy | Limiting mechanism is enforced as designed |

The table illustrates turning intuition into testable hypotheses. Some outcomes, like email normalization or session invalidation policies, depend on product requirements. Testers must confirm rules before concluding a defect.

## 7. Practical Example: Error Guessing in Payment Transactions

For payment transactions, severe bugs often relate to duplicate processing, inconsistent states, or delayed provider results.

Hypotheses may include:

- User clicks pay twice, creating two transactions.
- Provider captures funds, yet the app times out and marks the transaction failed.
- Payment success notification is resent multiple times, updating the order repeatedly.
- Failure notification arrives after success notification, overwriting the state.
- User cancels the order while the transaction is processing.
- Order service updates successfully, yet inventory service misses the event.
- Amount sent to provider differs from displayed total due to rounding or discounts.
- An old request is resent after the order has moved to another state.

A hypothesis can be structured as:

~~~text
Hypothesis:
If the provider processed the payment but the response was lost,
the system may mark the order failed even though funds were charged.

Setup:
- Create a test order.
- Use a sandbox payment method.
- Ability to simulate timeout after the provider receives the request.

Execution:
1. Submit payment request.
2. Allow provider to process successfully.
3. Drop the response before the app receives the result.
4. Inspect order and transaction state.
5. Run polling or reconciliation mechanism per design.

Expected Result:
- No unintended second payment transaction is created.
- Final state accurately reflects the provider's outcome.
- Evidence exists for operations staff to investigate and reconcile.
~~~

This test checks more than a single API response. It examines cross-system consistency and how the product handles uncertain states. If issues arise, the team investigates idempotency, reconciliation, event handling, and state updates.

## 8. Combining Error Guessing with Exploratory Testing

Exploratory testing is an approach where the tester simultaneously learns the system, designs tests, and executes them. A tester can start from an objective or exploration session, then adjust direction based on observations.

Error guessing can supply starting hypotheses for an exploratory testing session. During the session, the tester runs scenarios, observes responses, and develops new hypotheses.

For instance, when exploring profile editing:

1. Goal is verifying users can update personal info safely.
2. Initial hypothesis is that two concurrent editing sessions can overwrite data.
3. Tester opens the same profile in two sessions and changes different fields.
4. Observes which data is saved and whether a conflict warning appears.
5. Based on results, expands to cases where one session expired or another user updates the same record.
6. Records findings and creates regression cases if bugs appear.

To prevent exploratory sessions from becoming aimless, use a **charter** defining objective, scope, duration, required data, and questions to answer.

Charter example:

~~~text
Objective:
Explore how the system handles concurrent profile updates.

Scope:
Profile update API and personal information edit UI.

Focus:
- Two sessions editing the same profile.
- One session saving after data has already changed.
- Login session expiring during editing.
- Slow responses or resubmitted requests.

Evidence:
- Data values before and after.
- API responses and UI messages.
- Update-related logs.

Duration:
45 minutes.
~~~

After the session, the team briefly debriefs on what was learned, newly discovered risks, untested hypotheses, and which scenarios need automation.

## 9. Recording and Converting Findings into Regression Tests

An experience-based finding generates lasting value only when the team records enough information for others to understand, reproduce, and act on it.

When logging a defect, include:

- Description of faulty behavior and impact.
- Ordered steps to reproduce.
- Input data and initial state.
- Relevant environment, version, and configuration.
- Actual result and expected result.
- Logs, screenshots, API responses, or other evidence.
- Reproduction frequency and triggering conditions.
- Cause hypothesis if evidence supports one.

Once the bug is fixed, determine the appropriate test level to prevent regression. If the bug lies in a calculation rule, add unit tests. If it occurs between two services, add contract or integration tests. If it surfaces only across a full user journey, a representative end-to-end test may be needed.

Not every exploratory finding needs its own automated test. Equivalent cases can be consolidated, tested at a lower level, or kept as a periodic exploratory charter. Weigh protective value against runtime and maintenance cost.

## 10. Limitations and Risks of Experience-Based Approaches

Experience is valuable, yet can also create blind spots.

### Confirmation Bias

Testers may look only for what confirms their initial guess and ignore contrary evidence. To mitigate this, write hypotheses before testing, look for both supporting and refuting evidence, and invite others to review key assumptions.

### Individual Dependency

If only one person knows past defects or hidden corners of the system, that knowledge can be lost when they change teams. Document lessons, hold sharing sessions, and have multiple team members conduct exploratory sessions.

### Oversight Due to Lack of Experience

Newer members may not recognize technology- or domain-specific failure modes. Support them with incident-based checklists, paired testing, and defect-review sessions. Checklists should stay updated and not become rigid lists replacing thought.

### Hard-to-Reproduce Results

An exploratory sequence may depend on timing, data, environment state, or step order. When issues appear, narrow down the conditions and record enough detail to reproduce. If unreproducible yet, state the confidence level rather than asserting a cause.

### Unsystematic Coverage

Freeform testing may spend too much time on familiar areas and neglect less-noticed features. Combine charters, risk matrices, journey maps, and specification-based techniques to track gaps.

### Wrong or Excessive Guessing

Not every imagined possibility is worth testing. If the hypothesis list grows too long, the team loses focus. Prioritize by consequence, likelihood, and test cost; drop or separately note low-relevance hypotheses.

### Mistaking Unexpected Behavior for a Bug

Strange behavior does not automatically violate requirements. Verify expectations against specifications, business owners, or agreed designs. If requirements are unclear, log it as a clarification item rather than inventing rules.

## 11. Improving Error-Guessing Quality Across the Team

Error-guessing capability improves by turning personal experience into shared team knowledge.

**Hold defect retrospectives.** After incidents, do not just patch the bug—ask why it escaped detection, which assumptions failed, and where similar scenarios might exist.

**Maintain a failure-pattern catalog.** Document common defect categories by product or technology, such as duplicate data, broken authorization, timeouts, time zone conversions, currency rounding, and asynchronous state handling.

**Pair knowledge sharing.** Pair domain experts with technical specialists or experienced members with newcomers to co-create hypotheses and execute tests.

**Use multiple perspectives.** Developers can predict bugs from code structure; testers from behavior and defect history; operations from logs and incidents; users from real-world usage habits.

**Update checklists selectively.** When a defect pattern recurs, add prompts to relevant checklists. Periodically retire obsolete items or convert them into automated checks when possible.

**Measure effectiveness by outcomes.** Track types of discovered defects, severity, time to detect issues, and reproducibility. Never use hypothesis count or bug count as a standalone target; that encourages checking many low-value scenarios.

## 12. Error-Guessing Hypothesis Record Template

Teams can use the following template during planning or exploratory sessions:

| Field | Content |
|---|---|
| Feature or flow | Area under test |
| Error hypothesis | What could go wrong and under what conditions |
| Basis for guess | Past bug, domain insight, recent change, or technical characteristic |
| Impact | Consequence if hypothesis occurs |
| Priority | High, medium, or low based on risk |
| Setup | Environment, data, and initial state |
| Actions | Steps used to verify |
| Expected result | Correct behavior per confirmed requirement or rule |
| Actual result | What was observed |
| Evidence | Logs, responses, screenshots, data, or error codes |
| Next action | Log bug, clarify requirement, add regression, or monitor further |

Short record example:

| Field | Example |
|---|---|
| Feature or flow | Update shipping address |
| Error hypothesis | Two concurrent update sessions may overwrite data without conflict warning |
| Basis for guess | New feature uses full-record overwrite |
| Impact | Order may ship to the wrong address |
| Priority | High |
| Setup | One account, two sessions, same test order |
| Actions | Open two sessions, edit different address fields, save sequentially |
| Expected result | System protects updates per rules, detects conflict, or intentionally applies latest version |
| Actual result | Recorded after execution |
| Evidence | API responses, order data, and update logs |
| Next action | Investigate update mechanism and add regression test if buggy |

Expected results in the example must be confirmed against product design. One system may reject conflicting updates while another applies a controlled overwrite policy; what matters is that behavior is explicit and prevents unintended data loss.

## Conclusion

Experience-based testing helps teams leverage domain, technical, user, and defect-history knowledge to uncover situations that specifications or predefined test suites might miss. Error guessing turns experience into testable hypotheses: defining what could go wrong, setting conditions to test it, observing evidence, and expanding when relevant signals appear.

For this approach to generate lasting value, teams need to prioritize hypotheses by risk, record reproducible outcomes, share knowledge, and convert significant findings into appropriate regression tests. When combined with specification-based, structure-based, and exploratory testing, experience becomes a powerful complement making the testing strategy more grounded in reality.
