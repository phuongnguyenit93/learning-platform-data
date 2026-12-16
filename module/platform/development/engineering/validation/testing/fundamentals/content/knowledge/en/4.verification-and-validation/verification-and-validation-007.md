# Distinguishing Product Validation from Input Validation

A consultation booking app has very strict form checks: emails match valid syntax, appointment times are not in the past, and durations come from an allowed list. Every invalid entry triggers clear feedback. Yet the app only allows booking between 9:00 and 17:00, whereas target users work day shifts and need counselors after 18:00. **Input data checks can be completely accurate, yet the product still fails real-world needs.**

Two distinct activities are both commonly called “validation” in technical conversation:

- **Product validation:** evaluating whether the product meets **intended needs and usage purpose** in real-world contexts.
- **Input validation:** checking whether incoming data satisfies **permitted rules** regarding type, structure, domain/range, cross-field relationships, and business constraints.

These are two different scopes. In the **VALIDATION_TESTING_FUNDAMENTALS** module, understanding this difference keeps learners from confusing **building the right product needed** with **filtering a field's input values**, enabling better choices of testing methods, test cases, data, and risk-based coverage.

## 1. Learning Objectives

After this lesson, you can:

1. Define product validation and input validation, identifying each one's target, basis, methods, and evidence.
2. Distinguish both uses of “validation” from **verification** (checking against specs) without conflating job titles, test levels, or testing techniques.
3. Recognize that a system can **validate inputs properly** yet **be unfit for usage needs**, or have a fitting product concept yet **handle inputs unsafely/incorrectly**.
4. Write testable data-check rules and analyze valid/invalid equivalence classes and boundary values.
5. Design product validation activities using realistic tasks, representative users, and qualitative/quantitative evidence.
6. Classify test outcomes and risks when data is rejected, business errors occur, or users miss their goals.

## 2. Three Questions Often Mixed Up

First, separate three questions:

| Concept | Core Question | Evaluation Target | Booking App Example |
|---|---|---|---|
| **Verification** | “Did we build it right according to specified requirements?” | Docs, designs, code, features, product attributes checked against specs | Spec says bookings are allowed up to 90 days ahead; does the system enforce that? |
| **Product validation** | “Does the solution meet intended usage needs in real contexts?” | Product/solution and outcomes users achieve | Can day-shift customers book counseling times fitting their lives? |
| **Input validation** | “Do incoming values satisfy permitted conditions?” | Data inside a request, form, file, event, or message | Does the time field have valid format, timezone offset, and non-past timestamp? |

**Verification and product validation** are two quality-evaluation purposes at the product or work-product level. **Input validation** is typically a feature/rule implemented inside software; that rule itself can undergo **verification** via tests. Strong input validation contributes to experience and safety, yet **is never sufficient on its own** to conclude product validation passed.

The word “validate” in APIs, forms, function names, or logs usually refers to **input validation**. The word “validation” in product requirements, user research designs, or needs confirmation usually refers to **product validation**. To be sure, ask: **what is being evaluated, against which criteria, and with what evidence?**

## 3. Product Validation: Does the Product Serve the Right Need?

### 3.1. Definition and Scope

**Product validation** confirms, with suitable evidence, that a product meets **intended usage needs** in a defined context. It typically examines:

- **Right problem:** does the user need truly exist and matter?
- **Right audience:** does it serve target user groups, including those with special usage constraints?
- **Right context:** does it work well on real devices, times, environments, skill levels, and workflows?
- **Achieved outcome:** do users finish tasks, understand results, avoid risks, and reach desired goals?
- **Overall fit:** is the blend of functionality, usability, performance, safety, reliability, and cost of use acceptable?

A team can accurately implement every written requirement and still build **a solution failing the real need**. When that happens, spec verification can succeed while product validation fails.

### 3.2. Basis and Evidence

Product validation must identify **needs, audience, and context** before concluding. Common evidence sources:

1. **Contextual inquiry:** interviews, real-workflow observation, analyzing hurdles users face.
2. **Prototype trials:** having target users finish tasks on UI/flow models before full development.
3. **Usability testing:** observing users execute tasks, measuring completion, interaction errors, duration, and help needed.
4. **Field trials / pilots:** limited rollout to representative cohorts, capturing feedback and live usage data.
5. **Use-based acceptance testing:** realistic business scenarios assessed by authorized owners/user reps.
6. **Post-release observation:** task completion, abandonment rates, incidents, support tickets, and long-term effectiveness.

Depending on product type, validation may require domain evidence, field testing, or business proxies. A user saying once “looks nice” **cannot prove** fitness for needs; conversely, a high score must be interpreted alongside participant sampling and measurement conditions.

### 3.3. Product Criteria Must Tie to User Outcomes

Suppose a team building a booking app for day-shift workers hypothesizes: “Users can self-book after-hours counseling without calling by phone.”

They can build **illustrative study criteria**:

| ID | Intended Need | Product Validation Evidence | Example Criterion Agreed Pre-Trial |
|---|---|---|---|
| PV-01 | Find after-hours consultation times | Target participants find and pick 19:00–21:00 slots | At least 8/10 trial participants complete task unassisted |
| PV-02 | Understand time zones and appointment times | Observe users across two time zones, ask them to recall appointment time | Zero severe time-mismatch errors in trial tasks |
| PV-03 | Know for sure booking succeeded | Observe confirmation screen, email/alert, and ability to view booking again | Participants accurately state date, time, channel, and booking status |
| PV-04 | Reschedule/cancel when shifts change | Have users request reschedule/cancel in realistic situations | Task completes per policy without unreasonable manual workarounds |

**These thresholds are examples set by the team for a small trial**, not statistical benchmarks or mandatory industry standards. An 8/10 result does not prove an 80% success rate across the entire market. Assess sample representativeness, failure severity, and re-verify when needed.

## 4. Input Validation: Does Data Satisfy Permitted Rules?

### 4.1. Definition and Purpose

**Input validation** checks incoming data **before the system acts on it in ways that could cause side effects**. Its goal is catching wrong types, bad syntax, out-of-range values, missing fields, or violated constraints.

Targets of input validation include:

- Values entered in web/mobile forms.
- API JSON bodies, query strings, headers, or URL parameters.
- Rows read from CSV/Excel, imported datasets, or queue messages.
- Partner webhooks, synced records, or payloads returned from other services.
- Batch-processed data, including legacy data entering a new workflow.

**Every input crossing a trust boundary must be treated cautiously.** Having browser-side form checks does not allow the backend to trust inputs, since clients can bypass checks or craft raw requests directly.

### 4.2. Common Check Categories

| Check Category | Question | Example |
|---|---|---|
| **Presence** | Does a mandatory field have a value? | Email cannot be missing or whitespace-only |
| **Data type** | Is it the expected type? | Duration is an integer, not string `"30 minutes"` or boolean |
| **Structure / syntax** | Does the string parse per defined format? | ISO 8601 / RFC 3339 timestamp with timezone info |
| **Length / size** | Does it exceed allowed bounds? | Notes field ≤ 500 characters per spec |
| **Value domain** | Is value within permitted range/set? | Duration must be 30 or 60 minutes only |
| **Cross-field relation** | Are fields mutually consistent? | End time must be after start time |
| **Business rules** | Does current state allow the operation? | Cannot book an already-full or unsupported service slot |
| **Referential integrity** | Does ID exist and apply in this context? | Counselor ID must reference a counselor with open availability |

Separate **valid syntax** from **valid meaning**: string **2027-02-15T19:00:00+07:00** may be a valid timestamp, yet 19:00 may not be offered by the service. Conversely, a 19:00 slot **needed by users** yet missing from the product is a product validation problem, not automatically “bad input”.

### 4.3. Input Validation Relates to Yet Differs from Other Mechanisms

- **Parsing:** turning raw data into structured objects. Successful parsing **is not enough** to conclude domain or business validity.
- **Normalization:** standardizing representation per policy, e.g., trimming leading/trailing whitespace on emails. Avoid mutating data in ways that alter meaning like proper names or case-sensitive IDs.
- **Sanitization / encoding:** escaping or encoding data for display/usage contexts. Input validation **does not replace** output encoding against XSS or parameterized queries against SQL injection.
- **Authentication / authorization:** verifying identity and action permissions. A syntactically valid **appointment_id** does not grant permission to view/edit that booking.
- **Concurrency control and transaction consistency:** a time slot valid at check time may be taken before persistence. Requires constraints and atomic/transactional updates, not just input checks.
- **Error handling:** returning structured errors and helpful messages on invalid data without leaking internal details or sensitive data.

Input validation is a **necessary** defense layer, not a complete safety guarantee.

## 5. Core Comparison Table

| Criterion | Product Validation | Input Validation |
|---|---|---|
| Goal | Confirm product solves intended usage needs | Ensure data entering processing meets constraints |
| Level | Product, service, user journey, business outcomes | Field, message, request, file, event, cross-field rules |
| Basis | Target users, tasks, context, desired outcomes | Schemas, API contracts, approved domain and business rules |
| Question | “Can users accomplish what they need?” | “Does this value belong to the accepted set?” |
| Timing | Needs discovery, prototypes, pilots, live operations | Every time data crosses controlled boundaries/flows |
| Methods | User research, task trials, surveys, observation, pilots, usage data | Validation rules, parsers, schemas, unit/API tests, partitioning and boundaries |
| Evidence | Task results, user observations, feedback, usage metrics, field reports | Accepted/rejected inputs, field errors, API statuses, logs, and test results |
| Failure signs | Product fails key tasks or user needs | Bad data accepted, good data rejected, or poor error reporting |
| Participants | Product, UX, BA, domain experts, user reps, QA/testers | Developers, testers, backend/API owners, security specialists, BAs |
| What it **cannot** prove alone | All code tests pass or all input rules work | Product is the best fit for users |

**Contrasting example:** “User email is validly formatted” is input validation; “User receives and understands appointment confirmation under their usage conditions” is product validation. Both matter, yet their criteria and evidence differ.

## 6. End-to-End Scenario: Consultation Booking App

### 6.1. Context and Experimental Specification

Suppose the team aims to serve day-shift workers and multi-timezone users. Illustrative scope includes these technical rules:

| ID | Booking API Rule | Scope |
|---|---|---|
| **IV-01** | Email is a non-empty string matching minimal acceptable syntax per system policy | Input validation |
| **IV-02** | Start time is a timestamp with explicit timezone offset | Input validation |
| **IV-03** | Start time must be strictly after current time and at most 90 days ahead | Input validation |
| **IV-04** | Duration must be an integer equal to 30 or 60 minutes only | Input validation |
| **BR-01** | Requested slot must be free; chosen counselor must offer this service | Business rule and write consistency |
| **PV-01** | Day-shift workers can complete booking suitable after-hours times | Product validation |
| **PV-02** | Users understand appointment time and timezone, and know how to edit/cancel when needed | Product validation |

IV-01…IV-04 are **hypothetical lesson requirements**; a real system needs stricter email policies, scheduling rules, data security, double-booking prevention, and retention policies. **BR-01** is separated because checking slot availability normally combines live state and atomic booking mechanics. **PV-01/PV-02** are needs evaluated with users, not two syntax assertions.

### 6.2. Four Steps with Distinct Purposes

~~~text
Users need appointments fitting their work shifts
                    |
           [PRODUCT VALIDATION]
   Research needs, test tasks,
     evaluate usage outcomes
                    |
         Product receives request
                    |
            [INPUT VALIDATION]
   Check types, formats, boundaries
                    |
        [BUSINESS RULE + AUTH]
   Permissions, open slots, state
                    |
        Persist safely via transaction
                    |
               [VERIFICATION]
  Check behavior against approved specs
~~~

The diagram depicts **logical relationships**, not a strict one-way pipeline. Product validation can also occur **before** building, **during** trials, and **after** rollout; verification can start from design docs.

### 6.3. Syntactically Valid Data That Fails the Need

Suppose the API accepts **2027-02-15T19:00:00+07:00** because syntax, offset, and 90-day window all pass. Then availability logic rejects it saying “service hours are 9:00–17:00 only.”

Accurate conclusions per perspective:

- **Input validation:** the time value is **valid**; do not report a “bad date format” bug.
- **Business rule:** booking 19:00 is **disallowed under current policy**.
- **Verification:** if specs state 9:00–17:00 only and software rejects properly, spec checking **passes**.
- **Product validation:** if target users cannot book because they are only free 19:00–21:00, **the product fails an important need**.

The team must decide whether to change policies, target audience, scheduling options, or product solution. Simply “loosening API input validation” **solves nothing** if no counselors actually work at 19:00.

### 6.4. Bad Data Accepted Even When Users Like the Feature

Conversely, an app offers evening hours and a friendly UI, yet the API accepts **-30 minutes** duration or timezone-less timestamps guessed from server local time. The product idea may suit users, yet **input validation is defective** and risks corrupting schedules. Fix input rules and retest; never cite “users like the app” to pretend technical specs passed.

## 7. Server-Side Input Validation Implementation Example

The snippet below uses standard Python to illustrate **one request data-check layer**. It separates validated data from per-field errors, injects current time for repeatable tests, and rejects timestamps missing offsets.

~~~python
from datetime import datetime, timedelta


def validate_booking_input(payload: object, *, now: datetime):
    """Return (normalized_data, errors).

    Educational example, not a full email verification library
    or complete booking system.
    """
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must include a timezone")

    if not isinstance(payload, dict):
        return None, {"body": "Payload must be a JSON object"}

    errors = {}

    email_raw = payload.get("email")
    if not isinstance(email_raw, str):
        errors["email"] = "Email is a required string field"
        email = None
    else:
        email = email_raw.strip()
        # Minimal illustrative syntax check, does not verify mailbox existence.
        if (
            not email
            or len(email) > 254
            or any(ch.isspace() for ch in email)
            or email.count("@") != 1
            or "." not in email.split("@", 1)[1]
        ):
            errors["email"] = "Email does not meet input rules"

    duration = payload.get("duration_minutes")
    if type(duration) is not int or duration not in (30, 60):
        errors["duration_minutes"] = "Duration must be 30 or 60 minutes"

    start_raw = payload.get("start_at")
    start_at = None
    if not isinstance(start_raw, str):
        errors["start_at"] = "Start time must be a timestamp string"
    else:
        try:
            start_at = datetime.fromisoformat(
                start_raw.replace("Z", "+00:00")
            )
        except ValueError:
            errors["start_at"] = "Timestamp could not be parsed"
        else:
            if start_at.tzinfo is None or start_at.utcoffset() is None:
                errors["start_at"] = "Timestamp must include a timezone"
            elif not now < start_at <= now + timedelta(days=90):
                errors["start_at"] = "Appointment time must be within the next 90 days"

    if errors:
        return None, errors

    return {
        "email": email,
        "duration_minutes": duration,
        "start_at": start_at,
    }, {}
~~~

**Intentional scope limits of this example:** this is a minimal type, format, and domain check. The email check only illustrates acceptance constraints and **does not replace** standard email parsers, mailbox verification, system length limits, or anti-abuse policies. Strict timestamp compliance (e.g., enforcing RFC 3339 and rejecting shorthand variants) requires raw-syntax validation via a suitable parser/schema. Checking **permissions, open slots, counselors, per-user booking caps, rate limiting, and anti-double-booking transactions** belongs to other layers.

In real implementations, API responses may use HTTP **400/422** for invalid inputs per organizational contract; **409 Conflict** may fit state conflicts like a slot just taken. No single error code fits every API; what matters is **contract consistency** and clear info for users to act on.

### 7.1. Illustrative Assertion Checks

To decouple tests from the live system clock, pass a fixed timestamp:

~~~python
from datetime import datetime

FIXED_NOW = datetime.fromisoformat("2027-01-10T10:00:00+07:00")

valid = {
    "email": "an@example.com",
    "start_at": "2027-01-10T19:00:00+07:00",
    "duration_minutes": 30,
}

data, errors = validate_booking_input(valid, now=FIXED_NOW)
assert errors == {}
assert data is not None

wrong_duration = {**valid, "duration_minutes": -30}
_, errors = validate_booking_input(wrong_duration, now=FIXED_NOW)
assert "duration_minutes" in errors

# Python treats bool as a subclass of int, so check type(...) is int.
bool_duration = {**valid, "duration_minutes": True}
_, errors = validate_booking_input(bool_duration, now=FIXED_NOW)
assert "duration_minutes" in errors

missing_offset = {
    **valid,
    "start_at": "2027-01-10T19:00:00",
}
_, errors = validate_booking_input(missing_offset, now=FIXED_NOW)
assert "start_at" in errors

past_time = {**valid, "start_at": "2027-01-09T19:00:00+07:00"}
_, errors = validate_booking_input(past_time, now=FIXED_NOW)
assert "start_at" in errors
~~~

Here, **“valid passed” only confirms input checks IV-01…IV-04 passed in this run**. It does not prove 19:00 is available, the user has booking permissions, the system can persist transactions, or the product meets needs.

## 8. Test Case Design: Two Goals, Two Evidence Sets

### 8.1. Testing Input Validation with Equivalence Classes and Boundary Values

With the same baseline anchored at **2027-01-10 10:00 UTC+07**, build a test suite:

| Test ID | Data Change Relative to Valid Request | Expected Result | Constraint |
|---|---|---|---|
| IV-T01 | Email **an@example.com**, time **2027-01-10 19:00+07**, duration 30 | Accepted by input validation layer | IV-01…IV-04 |
| IV-T02 | Missing email | Rejected, email field error | IV-01 |
| IV-T03 | Whitespace-only email | Rejected, email field error | IV-01 |
| IV-T04 | Duration **-30** | Rejected, duration field error | IV-04 |
| IV-T05 | Duration **True** (JSON boolean) | Rejected for wrong type/domain | IV-04 |
| IV-T06 | Timestamp **2027-01-10T19:00:00** without offset | Rejected for missing timezone | IV-02 |
| IV-T07 | Start time **equal to** FIXED_NOW | Rejected because not in future | IV-03 |
| IV-T08 | Start time right before FIXED_NOW | Rejected because in past | IV-03 |
| IV-T09 | Start time **exactly 90 days after** FIXED_NOW | Accepted if other fields valid | IV-03 at upper boundary |
| IV-T10 | Start time **90 days + 1 second** after FIXED_NOW | Rejected for exceeding limit | IV-03 past boundary |
| IV-T11 | Body is a JSON array, not an object | Rejected, body error | Structural type |
| IV-T12 | Email exceeds 254 characters | Rejected, email length error | IV-01 |

When testing live APIs, record exact request, response, HTTP status, error payload schema, build version, and data state. **A test expecting rejection that gets rejected properly is a PASS**, not a software failure.

To raise coverage quality, add controlled fuzzing, Unicode inputs, special characters, very long strings, deeply nested payloads, and unexpected JSON types; also enforce body size caps at the infrastructure layer to prevent resource exhaustion.

### 8.2. Testing Business Rules and Consistency

A request can pass **all input validation** yet still require rejection for violating business state:

| Test ID | Scenario | Expected Result |
|---|---|---|
| BR-T01 | Valid timestamp syntax, yet counselor does not work at that hour | Do not book; return “hour unavailable” or suggest alternatives per spec |
| BR-T02 | Valid timestamp syntax, yet someone just booked that slot | Do not create duplicate bookings; return conflict and suggest alternatives |
| BR-T03 | User A requests modifying User B's booking | Reject per authorization without leaking B's booking info |
| BR-T04 | Same request resent after timeout | Handle duplicate per idempotency policy; do not double-book |

These tests should not be lumped under “email/date validation”. They check **business logic, authorization, and transactional consistency**. If the API allows double-booking, tweaking date regexes will not fix the bug.

### 8.3. Designing Product Validation Activities

For PV-01/PV-02, you cannot merely fire mock requests and check HTTP codes. You must evaluate **end-to-end tasks** with representative users.

**Illustrative study:** recruit 10 real day-shift workers (e.g., small study sample), give the prompt “You want to meet a counselor at 19:30 on the chosen day; book the appointment and confirm the time.” Facilitators observe without guiding.

| Observation to Collect | Example Evaluation Question | Evidence |
|---|---|---|
| Discovering suitable times | Did the participant find the 19:30 slot? | Number who found it, steps taken, friction |
| Task completion | Did they finish booking and know it succeeded? | Completion rate, duration, consented video/notes |
| Time awareness | Did they accurately understand local time and timezone? | Participant restates appointment time |
| Error recovery | If they picked the wrong time, could they edit/cancel? | Recovery steps, support-assistance rate |
| Life fit | Do available times fit work shifts and contact channels? | Post-task interview, feedback themes |

Before testing, set criteria defining what counts as **unacceptable** (e.g., users confirming the wrong hour, zero after-hours slots). Afterward, analyze **why users failed tasks** and propose product changes.

**Interpretation conditions:** 10 people is an illustrative sample size to surface issues, not a basis for confident statistical claims across all users. Participants must represent target segments; results depend on prototype version, guidance level, environment, and context. Follow up with larger samples or live pilots when needed.

### 8.4. Sample Evidence Matrix

| Goal / Requirement | Method | Required Evidence | Illustrative Status |
|---|---|---|---|
| IV-01…IV-04 | Unit/API tests IV-T01…IV-T12 | Test run, request/response, field errors | Not run |
| BR-01 | Integration & concurrency tests BR-T01…BR-T04 | Stored booking state, transaction logs, permission results | Not run |
| PV-01 | Usability test with day-shift workers | Executed tasks, ability to book after-hours, feedback | Not studied |
| PV-02 | Test timezone comprehension & edit/cancel | Time to comprehend, success rate, observed issues | Not studied |

These statuses **are not real measurements**. They highlight the need for two distinct evidence streams. A report saying “IV-T01…IV-T12 pass” cannot substitute for PV-01/PV-02 evidence.

## 9. Four Scenarios to Prevent Misguided Inferences

Picture two independent axes: **input rules implemented right vs. wrong** and **product meets intended needs vs. misses**.

| | Product Validation: Meets Needs | Product Validation: Misses Needs |
|---|---|---|
| **Input Validation Right** | Users book evening slots; times and data properly controlled | Form rejects bad inputs accurately yet offers no evening slots for day-shift users |
| **Input Validation Wrong** | Users find suitable slots, yet API accepts negative durations or timezone-less times | No suitable slots exist and API also has input-checking bugs |

This matrix shows **both outcomes can coexist independently**; concluding any cell for a real product still requires matching data and evidence.

Commonly confused statements:

1. **“API rejects emails missing @, so product validation passed.”** Fallacy: only input validation evidence exists for one rule.
2. **“Users can't book 19:00, so input validation is broken.”** Not necessarily: inputs may be valid while product policy lacks needed service hours.
3. **“A test sending duration -30 got HTTP 422, so the test failed.”** Wrong if expected behavior is clean rejection: that test PASSED.
4. **“Users liked the prototype, so the system is safe.”** Insufficient: still must verify permissions, data integrity, reliability, and security per specs.
5. **“We implemented the spec accurately, so no need to ask users.”** Wrong: specs can omit real needs or usage contexts.

## 10. Connecting Error, Defect, Failure, and Issue Logging

Suppose on the backend, a developer checks **duration_minutes** for “is integer” yet forgets the 30/60 restriction:

- **Error:** human oversight omitting the allowed value set.
- **Defect:** validation code lacks membership check in `{30, 60}`.
- **Failure:** sending duration -30 causes the API to accept the request despite IV-04 requiring rejection.

In the product validation example, the app lacks evening slots even though target users need them. There need not be a **code defect**: software may follow the 9:00–17:00 spec faithfully while product requirements miss the need. Determine whether it is a **requirement/design gap** or a defect against committed specs, then decide the right change.

### 10.1. Technical Bug Report for Input Validation

| Field | Illustrative Content |
|---|---|
| Title | Booking API accepts duration_minutes = -30 violating IV-04 |
| Basis | IV-04: duration accepts only integers 30 or 60 |
| Preconditions | Authorized user; all other fields valid |
| Steps | Send booking request with duration_minutes = -30; record response and stored state |
| Expected | Reject value, create no booking, return duration field error per API contract |
| Actual | Record **exact observed HTTP status/response and persisted records**; do not guess |
| Evidence | Redacted request/response, build ID, timestamp, logs, and DB state |
| Impact | Risk of nonsense bookings, bad duration math, and corrupted data |
| Status | Awaiting triage/prioritization per defect workflow |

**Never include tokens, passwords, raw personal info, or sensitive data in bug reports.** Upon first seeing a failure, the cause might sit in schema, type casting, API gateway, or business logic; assert defect location only with evidence.

### 10.2. Logging a Product Validation Gap

For the finding “8/10 day-shift users could not book suitable times due to no slots after 18:00”, a research report should include:

- Participant group and sampling criteria.
- Task scenario, product version, test conditions, and observation method.
- Completion/non-completion counts, specific behaviors, and consented representative quotes.
- Confirmed root causes or hypotheses needing further testing.
- Impact on target needs and proposals to test changes (open evening hours, adjust booking flow, offer alternative consultation modes).

An accurate conclusion could be **“the current solution is not yet validated as fit for after-hours booking needs of the study group”**. This is a product and needs finding that may drive requirement, experience, or operational changes—not automatically a programming bug.

## 11. Prioritization and Coverage Based on Risk

Both validation scopes carry distinct risks, requiring separate yet coordinated test plans.

| Risk | If Only Checking Inputs | If Only Validating Product Needs | Evidence to Add |
|---|---|---|---|
| Users lack suitable appointment times | Valid data still fails to solve the problem | Likely spotted via task trials | Target-group research, slot demand and drop-off analysis |
| Wrong appointment timezone | Requiring an offset does not ensure users read displayed times right | Users may notice anomalies yet miss technical boundaries | ISO timestamp, timezone, DST tests (if applicable), UI/alerts, time-comprehension checks |
| Negative duration or oversized payloads | Good input tests catch these | Small pilots rarely send extreme inputs | Unit/API domain and boundary tests, size limits, controlled persistence |
| Double-booking on retries | Type/field checks cannot solve state races | Users only hit this in rare cases | Integration/concurrency tests and atomic persistence checks |
| User data leaks | Input validation alone never enforces authorization | Users cannot fully detect leaks on their own | Authorization tests, threat modeling, security testing |
| Awkward edit/cancel flow | Valid data flows can still frustrate users | Usability tests and pilots expose friction | Edit/cancel scenarios, completion rate and support tracking |

Prioritize using **likelihood, impact magnitude, and consequence of missing it**. Input bugs causing data leaks or financial loss warrant high priority even if hard to trigger. Unmet core needs can sink the entire product even when every technical test passes.

### 11.1. Metrics Not to Equate

- **Input rejection correctness:** share of valid/invalid inputs accurately accepted or rejected over a test dataset, stating scope and oracle.
- **Code/test coverage:** execution or test-condition coverage; does not prove constraints are right or defect-free.
- **Task success rate:** share of study participants completing tasks, stated alongside sample size and success criteria.
- **Conversion/retention:** post-launch usage and behavior; influenced by pricing, marketing, user mix, and factors beyond product quality.

Never substitute **100% unit test pass** for product validation, nor substitute **high task completion** for testing invalid inputs and security.

## 12. Practice Exercises and Suggested Solutions

### Exercise 1 – Classify Concepts

State the primary focus of each activity:

1. Backend returns an **email** field error when input is an empty string.
2. A day-shift user tries booking at 19:30 yet the app has no matching hours.
3. Tester compares API error responses against the approved contract.
4. Researcher observes older adults finishing a booking task on smartphones.
5. API checks whether the user is allowed to edit this booking before updating.
6. Reviewer notices design omits timezone rules stated in the specification.

**Answer:** (1) input validation; (2) finding related to product validation; (3) verification via dynamic testing of the input-check feature; (4) product validation via usability testing; (5) authorization, distinct from syntax/format checking; (6) design verification, catching deviation between design and spec.

### Exercise 2 – Design Boundary Tests

Spec: “consultation duration must be 30 or 60 minutes only; appointment time cannot be in the past, max 90 days from check time.” List:

- Two valid tests.
- Three invalid tests.
- Two time-boundary tests.

**Hint:** Valid: 30 and 60 with time in window. Invalid: 29, 61, string `"30"`, or boolean **true** in duration. Time: **equal to current time** must be rejected; **exactly 90 days later** must be accepted if other fields valid; **90 days + 1 second** must be rejected. Always freeze the clock in tests and use timezone-aware timestamps.

### Exercise 3 – Analyze Conflicting Results

A booking service only offers business hours. All API tests checking types, timestamps, and durations pass; 9/10 target participants cannot book because they work during the day.

**Question:** What can be concluded? What is a reasonable next step?

**Hint:** Evidence shows input validation rules **within test scope** pass; product validation for after-hours booking needs **failed**. Clarify target segment and evening staffing capacity, test offering evening slots or other consultation options, then re-verify. Writing more regex tests will not close this gap.

### Exercise 4 – Distinguish Test Failure from Rejected Data

A test sends **duration_minutes = -30**; the API returns an error per contract and creates no booking. The framework marks the test **PASS**.

**Explanation:** Rejecting the input is **correct behavior** per IV-04, so the rejection test must pass. A test only fails when actual differs from expected: API accepts the bad value, returns the wrong code/schema per spec, or still creates a booking.

### Exercise 5 – Propose a Combined Test Plan

You are building a booking app for users in two countries. Propose:

1. Two input validation rules for timestamps.
2. Two integration tests for appointment times.
3. One product validation activity with real users.
4. One risk that neither input validation nor user research alone can fully detect.

**Reference Solution:** Timestamps must have explicit offsets and fall within the booking window; integration tests verify the same instant displays accurately across two timezones and retries do not double-book; run usability tests with representative users in both locations measuring time comprehension and task completion; concurrency/double-booking risk requires dedicated technical tests, never inferred from valid form syntax or a few manual user sessions.

## 13. Application Checklist When Building and Testing New Features

### Product Validation

- [ ] Clearly identified **target users**, needs, context, and critical tasks.
- [ ] Value hypotheses and usage-outcome criteria defined prior to testing.
- [ ] Appropriate evidence methods: interviews, prototypes, usability tests, pilots, or operational data.
- [ ] Participants or data sufficiently reflect target segments; sample and environment limits recorded.
- [ ] Analyzed reasons users failed tasks and made product improvement decisions.

### Input Validation and Technical Testing

- [ ] Clear contracts/schemas for required fields, types, formats, lengths, domains, and cross-field conditions.
- [ ] Rules enforced at **server side / trust boundaries**, not solely in the UI.
- [ ] Tests cover valid, invalid, empty, wrong-type, boundary, oversized payloads, and time/timezone cases.
- [ ] Field-level error messages and API statuses are consistent without leaking secrets; bad requests trigger no unintended writes.
- [ ] Do not confuse input validation with authorization, output encoding, parameterized queries, or transaction control.
- [ ] Verified business rules, access permissions, state conflicts, and retries at appropriate layers.
- [ ] Captured actual/expected evidence, versions, environments, and test-to-approved-requirement traceability.
- [ ] Conclusions clearly distinguish **passing input checks** from **product validated as fit for usage needs**.

## 14. Key Takeaways

**Product validation** asks: **“Does the product meet real usage needs of the target user group?”** It needs evidence from contexts, tasks, feedback, and usage outcomes. **Input validation** asks: **“Does data entering the system have the right type, format, bounds, and permitted rules?”** It needs schemas, clear rules, and repeatable input checks.

**Verification** checks outputs against specs: we can verify input validation was implemented right, yet that result **does not replace** confirming the product fits needs. Conversely, a useful product must still handle valid data, permissions, states, and security properly.

Whenever a team says “validation is done”, ask them to clarify: **validation of what, against which criteria, at which level, and with what evidence?** Distinguishing both meanings prevents over-claiming, sharpens test case design, and prioritizes risks directly impacting software quality.
