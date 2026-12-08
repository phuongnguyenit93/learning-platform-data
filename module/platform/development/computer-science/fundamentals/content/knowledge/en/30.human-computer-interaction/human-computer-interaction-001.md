# Users, Tasks, Context, and Interface Goals

An application can run strictly according to its technical specification and still cause users to fail: the booking button is hard to find, error messages do not help fix mistakes, forms ask for information the user does not have on hand, or the interface only works well on large screens. To design a truly useful system, we need to understand **who uses it**, **what they need to accomplish**, **in what circumstances they use it**, and **what results the interface must achieve**.

That is the core of **Human–Computer Interaction (HCI)**. In the **Human-Computer Interaction** chapter of `COMPUTER_SCIENCE_FUNDAMENTALS`, this topic connects computer science with people: a program has algorithms, data structures, and internal state, while a user has goals, attention limits, experience, device constraints, and expectations. A good interface builds a clear bridge between **human goals** and **program behavior**, and can be verified through data and observation.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish direct users, different user groups, and stakeholders of a system.
2. Describe tasks based on the outcomes users want to achieve, rather than merely listing screens or buttons.
3. Analyze the context of use across physical, device, social, organizational, and temporal factors.
4. Translate information about users, tasks, and context into interface goals and requirements.
5. Construct usage scenarios, task flows, and verifiable success criteria.
6. Select appropriate interface research and evaluation methods while recognizing unverified assumptions.

## 2. Analytical Framework: Who – What – Where – To What End?

Let us start with an example: a person wants to book a medical appointment online. Their inherent need is not to "click a green button" or "fill in five input fields"; they need to **choose a suitable appointment slot, know that the appointment is confirmed, and arrive on time**.

| Question | HCI Component | Appointment Booking Example |
|---|---|---|
| **Who?** | Users | People booking for themselves, people booking on behalf of others, support staff |
| **What?** | Tasks | Finding a doctor or specialty, choosing a time, confirming the appointment |
| **In what situation?** | Context of use | Mobile phone, unstable connection, on the move or at home |
| **For what result?** | Interface goals | Booking the right appointment, few errors, easy to understand, accessible |

These components interact with one another. A tech-savvy user who is in a hurry may need a different interaction flow than the same user when they have plenty of time. A task that is simple on a desktop computer with a keyboard can become harder on a small screen using one hand. The same interface may succeed in a test lab yet fail in a real-world usage environment.

The thinking framework can be represented as:

~~~text
Users    ── needs, abilities, experience ──────┐
Tasks    ── outcomes, steps, risk level ───────┼─> Design requirements
Context  ── place, time, device, constraints ──┘          │
                                                          v
                                            Interface and system behavior
                                                          │
                                                          v
                                             Measure actual effectiveness
                                                          │
                                                          └──> Iterate & improve
~~~

You should not pick solutions like "add a chatbot" or "use a minimalist interface" before defining the needs and how results will be evaluated. A technology is only valuable when it serves a task in a concrete context.

## 3. Users: There Is No Single Average User

**Users** are the people who directly or indirectly accomplish work through the system. People using the same product may have different goals, permissions, experience, languages, and assistance needs.

### 3.1. Distinguishing User Groups and Stakeholders

| Group | Role | Example in an Appointment System |
|---|---|---|
| Primary users | Regularly perform core tasks | People booking an appointment for themselves |
| Secondary users | Use infrequently or handle supporting tasks | Family members booking on someone else's behalf |
| Operational users | Manage data, fix errors, or support workflows | Reception staff confirming or rescheduling appointments |
| Affected parties | Do not use the interface directly but are impacted by outcomes | Doctors who receive the appointment schedule |
| Other stakeholders | Have goals, resources, or responsibilities for the system | Operating organization, data security team |

These are **situational roles**, not fixed labels for a person. One person can be both a patient and someone booking on behalf of a relative. The interface needs to distinguish between "booking for myself" and "booking for someone else" if the required data and usage permissions differ.

### 3.2. Attributes That Can Change the Design

- **Knowledge and experience:** beginners may need guidance, while experienced users may want fast operations with minimal repetition.
- **Goals and motivations:** one person wants the earliest available slot; another prioritizes the exact doctor they visited previously.
- **Language and terminology:** internal terms such as "intake subsystem" may be harder to understand than "Book an appointment".
- **Abilities and interaction modes:** users may use a keyboard, screen reader, text magnification, voice control, or touch interaction.
- **Attention capacity and working memory:** noise, notifications, and time pressure affect reading comprehension and decision-making.
- **Economic conditions, connectivity, and devices:** not everyone has a modern phone, stable network, or unlimited data plan.
- **Privacy concerns and trust levels:** users may not want to enter sensitive information in public places.

Do not infer needs solely from a group's age, occupation, or condition. Two people of the same age can use technology very differently. **Researching actual behavior and barriers** is more reliable than relying on social stereotypes.

### 3.3. Segmenting by Meaningful Differences

A useful segment is a group with **goals, behaviors, or constraints that affect design decisions**. For example:

| Situational Segment | Key Difference | Consequence to Consider |
|---|---|---|
| First-time self-booking | Unfamiliar with terminology and process | Explain current step, how to reschedule, and final outcome |
| Repeat booking | Already knows information and has history | Suggest verified details, reduce re-entry effort |
| Booking for someone else | Patient data differs from the operator's | Confirm identity/patient, verify appropriate permissions |
| Using a screen reader | Reads information sequentially via semantic structure | Clear labels, logical focus order, accessible status announcements |

One group can overlap with another: a person booking on behalf of someone else may also be a first-time user and rely on assistive technology. Therefore, designs must check **important combinations of situations**, rather than assuming each person belongs to strictly one group.

## 4. Tasks: Describe Outcomes Before Listing Actions

A **task** is the work a user needs to perform to achieve an outcome. **Interface actions** such as clicking a button, dragging and dropping, or typing text are how the system implements the task, not goals in themselves.

For example:

- **User goal:** book an appointment with a suitable doctor at a time they can attend.
- **Task:** review options, choose a slot, provide required details, confirm.
- **Interface actions:** tap filters, select a time slot, fill out a form, click a button.
- **Successful outcome:** a valid appointment is saved, and the user receives an accurate booking code and confirmation details.

If a requirement only states "the screen has a Submit button", we do not yet know whether the user can achieve their goal. Conversely, starting from a clear task allows designing multiple equivalent interfaces and testing which one performs better.

### 4.1. Attributes to Investigate for Each Task

| Attribute | Questions to Ask |
|---|---|
| Goal | What does the user consider complete? |
| Frequency | Performed daily, occasionally, or once? |
| Criticality | Does failure cause inconvenience, financial loss, or severe consequences? |
| Input preconditions | What data, documents, or access permissions are needed before starting? |
| Sequence and dependencies | Which steps must come first, and which can be flexible? |
| Interruptibility | Can the user be interrupted by calls, network loss, or need to switch devices? |
| Common errors | Mistyping, wrong selection, misunderstanding, expired data? |
| Recovery path | Can they edit, cancel, retry, or verify status? |
| Outcome and feedback | How does the user know for certain that it succeeded? |

Frequency and risk often shape design: frequent tasks demand speed and smooth repetition; rare but high-risk tasks require explanation, confirmation, and the ability to double-check details.

### 4.2. Task Analysis (Task Decomposition)

Task analysis can start from a high-level goal and break it down into subtasks. This is a conceptual model for understanding the work; it is not identical to the application's menu structure.

~~~text
Goal: Have a confirmed medical appointment
  1. Identify medical need
     1.1. Choose suitable specialty or doctor
     1.2. Check location, cost / essential information
  2. Find available time
     2.1. View open time slots
     2.2. Select a time the user can attend
  3. Provide valid information
     3.1. Specify who will be examined
     3.2. Verify contact information
  4. Confirm and verify outcome
     4.1. Review selected appointment
     4.2. Confirm
     4.3. Receive and save appointment details
~~~

**Exceptional cases:** the slot was just booked by someone else, connection drops during confirmation, the user wants to reschedule, or details are entered for another person. A good task model records these branches rather than describing only the "happy path".

### 4.3. Real-World Tasks Differ From Designed Tasks

A workflow that looks logical on paper may not reflect reality. Users might:

- Ask a family member before finalizing a time.
- Take a screenshot of information to view later.
- Start on a phone and continue on a desktop computer.
- Pause midway because they need to look up documents.
- Repeat an action when unsure whether the previous request was actually sent.

Observing these situations uncovers needs for **saving progress**, **providing clear status**, or **confirming single-execution actions**. These requirements are easily missed if you only list screens.

## 5. Context of Use: Interfaces Operate in Real Life

**Context of use** encompasses the users, tasks, equipment, and physical, social, and organizational environments in which interaction takes place. Context is not just screen size.

### 5.1. Five Important Factor Groups

| Context Factor | Examples | Potential Impact |
|---|---|---|
| **Physical** | Bright outdoor sunlight, crowded waiting room, hands occupied | Needs sufficient contrast, easy-to-hit touch targets, fast readability |
| **Technical** | Small screen, flaky network, older device, screen reader | Needs progress indicators, optimized loading, assistive technology support |
| **Temporal** | User is in a hurry or interrupted | Reduce unnecessary steps, preserve data, support resumption |
| **Social and privacy** | Used around strangers; booking for a family member | Limit exposure of sensitive info, distinguish account holder from service recipient |
| **Organizational and process** | Verification rules, staff-approved schedules, operating hours | Notification content and completion conditions must match the real process |

For example, a well-sized button can still be problematic if clicking it triggers an irreversible financial operation. In that case, a confirmation step or undo capability must be considered, not just layout tweaks.

### 5.2. Context Changes the Definition of "Easy to Use"

Even when performing the same information lookup, the experience on a desktop at a desk differs from using a phone while commuting. In the second context, users are easily interrupted, may use one hand, have unstable connectivity, and struggle to remember content from previous screens. Possible consequences include:

- Showing which step the user is on and what remains to be done.
- Avoiding forcing full re-entry after a brief connection drop.
- Avoiding forcing users to memorize codes or values from a previous screen.
- Indicating whether a request has been received, especially for data-creating actions.
- Allowing users to review information before confirming risky tasks.

These are reasonable design hypotheses grounded in context; observation and testing are needed to determine actual priorities.

### 5.3. Accessibility Is Part of Context

Users may interact using a keyboard, touch gestures, mouse, screen reader, or content magnification. Beyond long-term support needs, anyone can experience **temporary limitations**: an injured hand, a screen in bright sunlight, a slow connection, or a noisy environment.

Accessible design is not merely adding a special mode. Right from baseline requirements, consider:

- Meaningful content and labels when read by a screen reader.
- Keyboard operation and visible focus indicators.
- Important information not conveyed by color alone.
- Contrast, text zoom, and layout adaptation when display sizes change.
- Error messages explaining how to fix issues; context-appropriate time limits.
- Limiting distracting motion and supporting reduced-motion preferences when needed.

For web products, guidelines such as **WCAG** provide testable accessibility criteria. However, passing a technical checklist still needs to be supplemented by task testing with people who use assistive technologies.

## 6. Interface Goals: From "Pretty" to Verifiable Value

An **interface goal** describes a quality the system must support when users perform a task in a defined context. Avoid writing only "modern", "friendly", or "easy to use" without stating how to verify it.

In HCI, **usability** is commonly analyzed along three dimensions:

1. **Effectiveness:** how accurately and completely users achieve their goals.
2. **Efficiency:** how much time, effort, or resources they need to achieve the result.
3. **Satisfaction:** the user's perception, comfort, and acceptability in that context.

These three dimensions align with the view of usability in **ISO 9241-11**. Additionally, depending on the product, learnability, memorability, error prevention and recovery, accessibility, trustworthiness, security, and privacy should also be considered.

| Goal | Verification Question | Example Metric |
|---|---|---|
| Accurate completion | Did the user book the right doctor, time, and patient? | Accurate task completion rate |
| Fast with low effort | How long and how many meaningful actions did it take? | Completion time, number of backtracks/edits |
| Understand status | Does the user know whether the request is pending or confirmed? | Accuracy rate on status comprehension questions |
| Prevent errors | How many wrong selections or invalid entries occurred? | Critical errors per task |
| Recoverable | Can the user fix an error without starting over? | Successful recovery rate |
| Accessible | Can required interaction modes complete the task? | Completion using keyboard/screen reader |
| Trustworthy and safe | Does the user understand what data is sent or shared? | Comprehension rate for confirmations/data permissions |
| Satisfaction | How is the experience rated, and why? | Post-task ratings and qualitative feedback |

No single metric represents overall quality. Low completion time with a high rate of wrong selections is not success; fewer clicks while users fail to understand the status is also problematic.

### 6.1. Distinguishing User Goals, Organizational Goals, and Technical Goals

These three goal types are related but do not overlap completely:

- **User goal:** book a suitable and clear appointment.
- **Organizational goal:** reduce manual verification work or lower no-show rates.
- **Technical goal:** respond within latency limits, ensure availability, and protect data.

Design must balance and make trade-offs explicit. For instance, reducing steps can improve speed, but removing a confirmation screen on a high-risk operation may increase error rates. Adding many data fields may serve operations but prevent users from completing the task.

**User experience (UX)** is broader than single-screen usability: it can include expectations before use, perceptions during use, trust, and consequences after completion. A usable form still creates a poor experience if the booking succeeds yet arrival instructions are vague.

### 6.2. Writing Scoped Goals With Measurable Thresholds

Instead of:

> "The booking interface must be simple, intuitive, and fast."

Use a testable statement:

> "In a test with first-time self-booking users on mobile phones, at least 9/10 participants complete booking the right date, time, and patient without assistance; median time does not exceed 4 minutes. When the server cannot confirm, the interface must not falsely display that the booking succeeded."

The **9/10** and **4 minutes** thresholds here are **hypothetical targets to illustrate how to write goals**, not universal standards or actual test results. In practice, task difficulty, sampling method, baseline data, and business constraints should determine reasonable thresholds.

## 7. Needs Research: Observe Before Asserting

A design team's assumptions can easily diverge from real behavior. User research helps uncover **why** users act as they do, where difficulties arise, and which conditions change outcomes.

| Method | Best Used When | Key Caveats |
|---|---|---|
| Interviews | Needing goals, mental models, experience, and motivations | What participants report may differ from actual behavior |
| Contextual observation | Needing to understand actions, interruptions, external tools, and environment | Requires consent and minimizing capture of sensitive data |
| Task analysis | Needing to map steps, conditions, branches, and errors | Validate the model with people doing the real work |
| Diary study | Behavior spans days/weeks, hard to observe in one session | Results depend on participant logging and retention |
| Surveys | Assessing distribution of opinions or needs across a larger sample | Leading questions and biased samples can skew results |
| Product analytics | Seeing aggregate behavior and drop-off points | Cannot explain underlying motivations or internal experience alone |
| Usability testing | Determining whether users can complete tasks on an interface prototype | Tasks and conditions must be realistic enough |

### 7.1. Ask About Concrete Experiences Rather Than General Opinions

Useful questions include:

- "How did the last time you booked an appointment go, from start to receiving confirmation?"
- "What do you need to know before deciding on a time slot?"
- "Was there a time you weren't sure whether an action succeeded? What did you do?"
- "When the connection drops midway, do you usually retry or contact support directly?"
- "What external information or tools outside the app did you use?"

Avoid leading questions such as "Would you like a big green booking button?". A like/dislike answer does not tell you whether that solution helps complete the task.

### 7.2. Distinguishing Data, Interpretation, and Hypotheses

Example after observation:

- **Observation:** 4 out of 6 participants went back to the time-selection screen to re-read the clinic location.
- **Possible interpretation:** users need to verify time and location together before confirming.
- **Design hypothesis:** displaying the location directly on the summary screen may reduce backtracking.
- **How to test:** compare backtrack rate and wrong-location selection rate in the next test round.

Six participants can reveal issues, but are not enough to infer an exact rate for the entire user population. Always report sample size, recruitment source, and context.

During research, collect **the minimum necessary data**, protect personally identifiable and sensitive information, obtain proper consent, and allow participants to stop testing. In healthcare domains, avoid storing real patient records in prototypes or screen recordings without appropriate legal basis and safeguards.

## 8. From Research to Personas, Scenarios, and Jobs to Be Done

Research findings are often voluminous and fragmented. Models such as personas, scenarios, and journey maps help the design team stay focused on real usage situations.

A **persona** is a synthesized archetype representing an evidence-backed group of needs/behaviors; it is not a real person and should not be invented purely from guesswork.

Example of an **illustrative, unvalidated** persona:

| Attribute | Content |
|---|---|
| Role | First-time self-booking user |
| Goal | Be certain of the right doctor, location, and appointment time |
| Barriers | Unfamiliar with specialty terms; unsure whether appointment is confirmed or just pending |
| Context | Mobile phone, possibly on the move and interrupted |
| Support needed | Plain wording, booking summary, clear status messages, and a way to edit details |

A persona should not be interpreted as "every beginner is like this". To avoid designing around narrow assumptions, supplement it with data and edge cases that challenge the initial persona.

A **scenario** tells a story with a goal, context, and outcome:

> "Minh needs to book a morning appointment for her mother. Minh is using her phone at work and only has a few minutes. Minh needs to know whose details she is entering, pick an open slot, and double-check the patient's name before confirming."

**Jobs to be done** describe the "job" the user hires the system to accomplish, for example:

> "When scheduling a checkup amid a busy workday, I want to immediately see slots I can attend and receive a clear confirmation, so I can plan ahead without calling to verify."

The three descriptions complement one another:

- Persona: **who** has what kinds of needs and barriers.
- Scenario: **what happens** in a concrete situation.
- Job to be done: **progress/outcome** the user is trying to achieve.

Not every project needs all three artifacts; create only the modeling tools that genuinely support decision-making.

## 9. Task Flows and System State

A **task flow** describes the key steps a user takes to reach a goal. When moving from needs to design, system states and exceptions must be specified clearly, because the same "Confirm" button can lead to multiple outcomes.

~~~mermaid
flowchart TD
    A["Start: need to book an appointment"] --> B["Choose doctor / specialty"]
    B --> C["View available slots"]
    C --> D["Select time slot and patient"]
    D --> E["Review summary"]
    E --> F{"Information correct?"}
    F -->|"Incorrect"| D
    F -->|"Correct"| G["Submit booking request"]
    G --> H{"Processing outcome?"}
    H -->|"Confirmed"| I["Display booking code, time, location"]
    H -->|"Slot taken / validation error"| J["Explain and allow choosing another slot"]
    J --> C
    H -->|"Unknown result / timeout"| K["Look up request status"]
    K --> L{"Result available?"}
    L -->|"Confirmed"| I
    L -->|"Cannot determine yet"| M["Clear notice and safe way to continue"]
~~~

This diagram exposes two critical requirements:

1. A slot becoming unavailable is a **business case** that must be explained so the user can choose another option.
2. A client-side timeout **does not prove** the system failed to record the appointment. Blindly resending a creation request can cause duplicate bookings; status lookup or an appropriate request-identification mechanism is required.

This is where HCI connects to computer science: interface design depends on the underlying **state machine**, **data transactions**, **consistency**, and **error handling**. A "Success" message must rely on genuinely confirmed state, not merely on the user having clicked a button.

### 9.1. Translating User Requirements Into a State Model

Example simple data model for a booking request:

~~~json
{
  "requestId": "req_example_001",
  "patientDisplayName": "Nguyen A",
  "doctorId": "doctor_12",
  "slotId": "slot_2027_03_04_0900",
  "status": "pending"
}
~~~

States may include `draft`, `pending`, `confirmed`, `rejected`, and `cancelled` according to the real workflow. The interface must translate each state into language users understand, such as "Awaiting confirmation" instead of "Pending". Field names and structure are illustrative, not a universal standard.

A user action may require:

- **Input validation:** data is valid before sending.
- **Server confirmation:** knowing whether the action was saved successfully.
- **Progress feedback:** preventing repeated clicks when nothing appears to happen.
- **Error recovery:** preserving entered data, offering a way to fix it or contact support.
- **Post-task state:** user has confirmation code, location, time, and how to reschedule/cancel.

For creation or payment operations, deduplication mechanisms and recovery logic must be solved on the **system side**, not only by disabling a button in the UI.

## 10. Turning User, Task, and Context Information Into Design Requirements

A good requirement can be traced back to evidence or a hypothesis, specifies the applicable situation, and has a verification method.

| Evidence / Hypothesis | Problem to Solve | Interface Requirement | How to Verify |
|---|---|---|---|
| Users must compare time and location | Easy to pick the wrong clinic location | Display time, doctor, and location in one summary before confirmation | Observe wrong-location errors during task |
| Users may lose connectivity | Unsure whether request was saved | Distinguish sending, confirmed, and unknown outcome | Simulate timeout after server processing |
| Users may book for someone else | Risk of mixing up personal details | Clearly display patient name; verify appropriate permissions | Proxy-booking test, check identity mix-ups |
| Users use a keyboard | Hard to reach touch-only components | Logical focus order, controls, and semantic labels | Keyboard-only completion test |
| Users may be interrupted | Having to re-enter data | Safely preserve progress within an appropriate time window | Reload/resume task test |

### 10.1. Example of a Verifiable Requirement

**Requirement:** "When a user submits an appointment, the system must display a processing state, show confirmation only upon verified confirmation from the server, and provide a status lookup mechanism if the request times out."

**Verification:** inject a lost-response failure after the server creates the appointment; the interface must not show a definite failure while the outcome is unknown, must not automatically create a second booking, and must guide the user to check status.

This requirement connects the goal "know for sure the appointment is booked" with **interaction design** and **server-side state correctness**.

### 10.2. Example From Accessibility Goal to HTML Structure

For a web interface, an input field should have an explicitly associated label and error messages readable by assistive technology. Abbreviated snippet:

~~~html
<label for="appointment-date">Appointment date</label>
<input
  id="appointment-date"
  name="appointment-date"
  type="date"
  required
  aria-describedby="date-help"
/>
<p id="date-help">Select a date with available appointments.</p>
~~~

This example illustrates **the association between a label and an input field**; it is not yet sufficient as a complete form. In a real product, add data validation, error messages linked to invalid fields, keyboard support, focus management, and confirmation announcement. The usability of date inputs also needs testing on target devices and with target user groups.

## 11. Measurement: Knowing Whether the Interface Meets Its Goals

A design can be evaluated through **qualitative observation** (where users get confused and why) and **quantitative data** (how many complete it, how long it takes). Both types of data answer different questions.

### 11.1. Defining Tasks, Test Samples, and Calculations

Suppose we test the task "book an appointment for a relative on a phone" with 12 participants. Definitions:

- **Accurate completion:** creating exactly one appointment for the right person, doctor, date, and time.
- **Unassisted completion:** without the facilitator hinting at UI locations or next steps.
- **Time:** measured from task start until the user recognizes the confirmed outcome.
- **Critical error:** booking the wrong patient, wrong time, or creating a duplicate without the user noticing.

Hypothetical example where 9/12 participants complete accurately without assistance:

\[
\text{Accurate completion rate} = \frac{9}{12}\times 100\% = 75\%.
\]

The figure **75% only illustrates the calculation**, not real research data or a default quality threshold. With a sample of 12 people, observed rates carry high uncertainty and should not be used alone to generalize to all customers.

### 11.2. Metrics Work Together

| Metric | What It Helps Reveal | Limitations to Remember |
|---|---|---|
| Accurate completion rate | Whether the task achieves its goal | Must define "accurate" beforehand |
| Completion time | Effort level, speed | Fast but wrong is not good |
| Error rate & critical errors | Confusion points, consequence risks | Do not treat all errors as equal |
| Assistance rate | Where the interface fails to be self-explanatory | Facilitators must follow consistent help rules |
| Backtracks and edits | Workflow friction or missing information | May be reasonable checking behavior; inspect context |
| Post-task feedback | Perception, trust, and causes of difficulty | Users may rate positively even after making an error |
| Drop-off rate in product analytics | Actual abandonment points in the flow | Does not explain why without complementary research |

Do not rely solely on **click-through rate** or **page views** to claim user success. Users may click repeatedly because the interface is confusing; conversion rates can also fluctuate due to pricing, traffic sources, or backend services.

### 11.3. Writing Conditional Acceptance Criteria

Example pre-test goals, marked as **hypothetical**:

| Goal | Test Context | Illustrative Target Threshold |
|---|---|---|
| Accurate, unassisted booking | New users, common mobile phones | At least 10/12 participants |
| No duplicate booking on lost response | Simulated network failure after processing | 0 duplicate bookings across test cases |
| Read confirmation status | After submitting confirmed/pending request | All testers distinguish the two states accurately |
| Keyboard-only completion | Users operating without a mouse | Every core step can be completed |

These thresholds should be adjusted based on risk and real data. For security, safety, or severe financial impact, a good average rate does not compensate for an unresolved critical flaw.

## 12. A Human-Centered Design Process

The process below keeps needs discovery connected with outcome evaluation:

~~~mermaid
flowchart LR
    A["Understand users and context"] --> B["Describe real tasks"]
    B --> C["Define goals and requirements"]
    C --> D["Sketch interface / prototype"]
    D --> E["Test with users and measure"]
    E --> F{"Goals met?"}
    F -->|"Not yet"| A
    F -->|"Met within test scope"| G["Deploy and monitor in practice"]
    G --> A
~~~

### Step 1 — Define Scope and Unknowns

State core tasks, relevant user groups, error risks, technical constraints, and unverified assumptions. For example: "Users can read the booking summary before confirming" is an assumption to verify if the current flow only has a single submit button.

### Step 2 — Gather Evidence

Observe or interview in suitable situations. Pay attention to rare but high-risk cases: network drops, wrong patient selection, rescheduling, and assistive technology usage.

### Step 3 — Define Tasks and Success Criteria

Define user goals, starting conditions, main steps, exceptions, end states, and metrics. Do not turn the first UI concept into the definition of the task.

### Step 4 — Create Sketches or Prototypes

Use paper sketches, simple flows, or interactive prototypes. Detail should only be sufficient to answer the question being tested. Before writing extensive code, check labels, step order, confirmation details, and error recovery paths.

### Step 5 — Test With Concrete Tasks

Give participants a **goal**, avoiding instructions on how to operate the UI. For example: "Book a Friday morning appointment for your relative using this sample information", rather than "Click the Book button in the top corner". Observe pauses, how messages are interpreted, and final outcomes.

### Step 6 — Refine and Re-Measure

Prioritize issues that block completion or cause severe consequences. Re-test across key groups and contexts, then monitor data in live deployment. Behavior can shift over time, with data volume, and on new devices.

**Note on research:** a few test sessions often uncover concrete defects; no fixed participant count guarantees finding every problem. Choose sample size and methods according to whether your goal is exploratory discovery or quantitative estimation.

## 13. Trade-Offs Must Be Made Explicit

You cannot maximize every goal simultaneously; good decisions are grounded in real tasks and consequences.

| Trade-Off | Question to Resolve | Consideration |
|---|---|---|
| Speed vs. confirmation | Does skipping a confirmation step increase critical errors? | Add confirmation only when risk justifies it; allow pre-submit editing |
| Providing info vs. cognitive overload | How much information should appear at once? | Prioritize decision-critical info, expand details on demand |
| Personalization vs. privacy | What should be stored to save effort? | Collect the minimum needed; keep transparent and user-controlled |
| Automation vs. user agency | Should the system auto-select doctor/time? | Suggest with explanation, let users inspect and change |
| Simplicity vs. recoverability | Does the fast path skip error cases? | Keep the main path concise while still handling exceptions |
| Common standards vs. specific context | Can one interface serve every group? | Apply common principles, test key groups and contexts |

For example, automatically picking the "earliest slot" saves clicks, but picking the wrong location or an unavailable time causes trouble. A better solution can be **recommending with a clear reason** and letting the user confirm rather than deciding silently.

## 14. Common Mistakes When Defining Interface Goals

| Mistake | Why It Causes Problems | Better Practice |
|---|---|---|
| Designing by the product team's preferences | Does not represent all users and situations | Gather evidence from target groups |
| Calling users "everyone" | Cannot prioritize needs or resolve conflicts | Specify concrete roles, tasks, and situations |
| Describing tasks using buttons and screens | Mixes goals with one implementation | Start with the outcomes users need |
| Studying only the happy path | Lacks error-fixing or recovery mechanisms | Document interruptions and failure cases |
| Guessing ability from age | Creates false stereotypes, misses needs | Ask about actual experience, behavior, and tools |
| Testing only on developers' machines | Ignores real networks, devices, and conditions | Choose realistic test contexts |
| Setting an unmeasurable "easy to use" goal | Hard to tell if changes improved anything | Define tasks, metrics, and reasonable thresholds |
| Using one conversion metric for everything | Can miss errors or poor experience | Combine effectiveness, efficiency, errors, and qualitative feedback |
| Treating accessibility as a final step | Hard to fix interaction structure once built | Bake accessibility criteria into initial requirements |
| Confusing click count with outcomes | May reduce clicks while increasing confusion | Measure accurate completion and actual effort |

## 15. Practice Exercises

### Exercise 1 — Distinguish Users, Tasks, Context, and Goals

A student needs to submit an assignment in an online learning system on a phone with a weak connection. After tapping "Submit", the screen freezes and the student does not know whether the work was received.

**Prompt:** Fill in the four HCI components and propose two interface changes.

**Suggested answer:**

- Users: the student submitting work; the instructor is the recipient and may need to view status.
- Task: send the right assignment file and receive submission confirmation before the deadline.
- Context: mobile phone, weak network, possibly rushed near the deadline.
- Goal: know status reliably, avoid duplicate submissions or lost data.
- Changes: display sending progress/status and server confirmation feedback; provide a way to check submission history or safely resume after interruption.

### Exercise 2 — Rewrite Vague Goals

A brief states: "The payment app must be pretty, have few steps, and be friendly."

**Prompt:** Rewrite this into at least two verifiable criteria.

**Suggested answer:** Define the payment task and test user group; measure accurate completion rate and critical error count. Add a post-confirmation requirement: must display accurate transaction status when response is lost, preventing duplicate execution. Choose appropriate thresholds after research rather than using one default number for every product.

### Exercise 3 — Define Tasks Instead of Actions

A design team writes: "The user's task is to open the menu, click the Schedule tab, select a filter, and click the green button."

**Prompt:** Point out the issue and rewrite by goal.

**Suggested answer:** This is an action sequence for the current UI, not the value to be achieved. It can be written: "The user needs to view upcoming appointments and accurately identify time and location." Only afterward consider interaction designs to achieve that goal.

### Exercise 4 — Analyze an Exception Case

A ticketing system lets users click "Buy" and shows an error message when the server responds slowly. Afterward, some users end up purchasing duplicate tickets.

**Prompt:** Explain both the HCI issue and the underlying system issue.

**Suggested answer:** The interface led users to misinterpret an unknown state as a definite failure, so they retried. On the system side, transaction verification, operation identifiers, and proper deduplication are needed. The interface must distinguish "processing", "confirmed", and "unknown", along with safe lookup/continuation paths.

### Exercise 5 — Sketch a Research Plan

You are designing a course registration interface for a school. Name three stakeholder groups, two key contexts, one research method, and three evaluation metrics.

**Suggested answer:** Direct users are students; course managers and academic staff are also involved. Key contexts could be registration opening hour under heavy load and mobile phone usage. Observe a mock registration session or interview about the most recent experience to uncover difficulties. Measure accurate registration rate, schedule-conflict error rate, and completion time; add evaluation under system overload.

## 16. Self-Check Questions

1. Why can an interface that works correctly in code still fail to meet user needs?
2. What is the difference between a **user goal**, a **task**, and an **interface action**?
3. Can one user belong to multiple role groups or need profiles at the same time?
4. Which contextual factors can make phone usage differ from desktop office usage?
5. If a user clicks confirm and the response is lost, how should state be displayed and handled?
6. Why are low click counts or short completion times insufficient to conclude an interface is good?
7. When a speed goal conflicts with data safety or preventing critical errors, what should guide prioritization?

## 17. Key Takeaways

Interface design begins with **real users**, **tasks with clear outcomes**, **concrete contexts of use**, and **measurable goals**. That process prevents layout or technology choices from becoming ends in themselves. In computer science, program state, networking, data, and failure cases directly determine whether users understand and complete their work.

Armed with knowledge of these four components, the development team can turn them into requirements, build prototypes, observe users performing tasks, and iterate on the design based on evidence. An interface succeeds when users **achieve exactly what they need**, under the conditions they actually face, at an acceptable cost and risk.
