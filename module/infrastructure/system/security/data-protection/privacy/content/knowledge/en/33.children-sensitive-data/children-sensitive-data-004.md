# Children's Location and Behavioral Data: Risk Identification and Privacy-Preserving Design

> **Chapter:** Children and Sensitive Data  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy throughout the personal data lifecycle: purpose specification, collection reduction, transparent notice, exercising data subject rights, Privacy by Design, sharing management, retention, deletion, and privacy impact assessment.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **direct location data** from **behavioral data or inferred location** of children.
2. Explain why location history, schedules, and combined events can often reveal a child's school, home, caregivers, health conditions, or relationships even without containing the child's name.
3. Identify risks from **continuous tracking, behavioral profiling, re-identification, unauthorized access, third-party disclosure**, and abuse of child monitoring features.
4. Choose less intrusive designs for educational apps, wearables, student transit, games, and safety features.
5. Structure access control, notices, retention limits, deletion, and handling requests from children or valid representatives within legal context.
6. Build test scenarios, risk matrices, and acceptance criteria before releasing a product.

## 2. What Data Is Included in "Location and Habits"?

**Location data** describes where a device, account, or user is at a given time; **habit/behavioral data** reflects repeated actions, daily routines, choices, and activities over time. Location data can generate habit data, and vice versa: login schedules or bus-boarding times can help infer where a child is even if the app never uses GPS.

| Data Category | Examples | What Can Be Inferred |
|---|---|---|
| **Direct coordinates and positioning** | GPS, Wi-Fi/cellular positioning, timestamps, accuracy | Travel routes, origin, destination, current whereabouts |
| **Geographic zones** | District, neighborhood, pickup stop, geofence zones | Living/learning area; places a child regularly appears |
| **Timestamps and events** | School arrival time, bus boarding time, app-open times | School schedule, windows spent home alone, daily rhythm |
| **Movement data** | Step counts, distance, workout duration, wearable data | Sleep hours, exercise, physical activity; sometimes inferred health status |
| **In-app interactions** | Videos watched, games played, lessons, taps, searches | Interests, learning difficulties, usage habits, and sensitive topics |
| **Relationships and contacts** | Appointments, companions, meeting spots, activity groups | Social ties, caregivers, classroom, peer groups |
| **Device and network traits** | IP, nearby Wi-Fi/Bluetooth, device ID, connection metadata | Approximate area, visit frequency, linking across activity sessions |

**Example:** A school shuttle app stores only boarding/alighting times at fixed stops. Combined with school schedules and class rosters, the data can show during which hours a child is usually away from home. Even without a "GPS" column, location risk still exists.

### 2.1. Raw Data and Inferred Data

Some products store raw data; others transform raw data into labels like "at home," "arrived at school," "often leaves school late," "low physical activity," or "shows interest in topic X."

**Inferred data must also be assessed** because it can affect the child and may be wrong. Do not treat predicted labels as confirmed facts about a child, especially when used for grading, ranking, recommendations, or notifying others.

### 2.2. Do Not Equate "Nameless" Data with Anonymous Data

A sequence of regularly visited points at home, school, and clubs can be highly distinctive. Even if an account ID is replaced with a token, someone with external data can match schedules and places to identify the child. Once part of a sequence is linked, other destinations in that sequence can also be exposed.

## 3. Why Do Children Need More Cautious Protection?

Children may lack full capacity to understand all long-term consequences of sharing data; decision rights and usage conditions are also shaped by adults, schools, or platforms. Data accumulated from childhood can persist for years, enabling profiling as the child grows up.

Impacts to weigh:

- **Physical safety:** Leaking current location, school routes, or routine pickup points can help unauthorized people find a child.
- **Excessive monitoring and control:** Overly detailed activity history can be used for surveillance, pressure, or curtailing age-appropriate autonomy.
- **Discrimination or bias:** Labels like "frequently late," "inactive," or "weak learner" may lack context and be misused.
- **Disclosure of specially private information:** Visits to clinics, counseling, religious venues, or community spaces can reveal aspects a child does not wish to share.
- **Long-term effects:** Behavioral profiles may be retained and combined with ads, academic evaluations, or future account profiles.
- **Others' data:** A child's travel history can also reveal the whereabouts and activities of caregivers, siblings, or friends.

**Not every location feature for children is inappropriate.** Tracking school buses or offering emergency alerts can be helpful. The question is whether the system has a **genuinely necessary purpose, proportionate scope, proper access control, and clear limits**.

## 4. Typical Risks When Collecting Location and Habits

| Risk | Mechanism | Potential Impact |
|---|---|---|
| **Direct location exposure** | Real-time map sharing or guessable/forwardable links | Strangers or unauthorized people know where the child is |
| **Home/school address inference** | Analyzing repeated dwell points over multiple days | Pinpoints home, school, commute routes even without an address in profile |
| **Re-identification** | Joining timestamps, locations, school/class, photos, or public data | Links pseudonymous records to a specific child |
| **Behavioral profiling** | Aggregating travel history, app screen time, sleep/study hours | Over-inference, inaccurate labeling, restricted opportunities |
| **Abuse of guardian permissions** | Roles viewing all locations anytime, shared or compromised accounts | Unwanted surveillance, family conflict, or harm from abusive actors |
| **Notification leakage** | Push notifications showing detailed locations on lock screens | Anyone holding or glancing at a device learns the child's schedule |
| **Third-party access** | Analytics/ad SDKs, map providers, partners receiving full logs | Using data for purposes outside explained features |
| **Excessive retention** | Keeping coordinate history indefinitely for "debugging" or "product improvement" | Risk grows over time; hard to fulfill deletion requests |
| **Erroneous inference** | Faulty sensors, lent devices, shared accounts | False alerts, misjudging the child's behavior |

One system can face **multiple risks simultaneously**. For instance, a "late for school" alert pushed to an adult may both rely on inaccurate location and reveal that the child has not reached school if the recipient's phone is seen by others.

## 5. Granularity, Frequency, and Retention Heavily Shape Risk

Not just data content, but **collection density** matters too.

| Design | Example | Risks to Examine |
|---|---|---|
| **No device location** | User manually selects a school or place on a map | Sufficient for many search features; avoids sensor access |
| **One-time, approximate** | Identify neighborhood to show nearby educational facilities | Lower risk than long-term tracking, yet sharing still needs governance |
| **Status events** | "Bus arrived at pickup point" or "Trip completed" | Less detailed than GPS tracks, though timestamps/events can still be sensitive |
| **Session-bounded location** | Updates during an active shuttle trip | Requires session limits, viewer limits, accuracy limits, and auto-termination |
| **Continuous background location** | Logging coordinates all day, even outside school hours | Can build deep travel profiles; requires strong justification of necessity |
| **Multi-year full history** | Travel data kept for future analytics | Easily linked, repurposed, leaked, and hard to delete |

**Illustration:** Suppose an app only needs to notify "shuttle arrived at pickup point." A status event from a verified vehicle system may suffice; polling precise GPS from every student's phone every 5 seconds all day is a completely different scope. The seconds count is illustrative, not a technical or legal threshold.

### 5.1. Lowering Precision Does Not Automatically Anonymize

Rounding coordinates, converting to grid cells, or widening areas reduces location exposure, yet can still identify a child in small groups, especially paired with **precise timestamps, class, or stable accounts**. Assess the entire data combination, auxiliary sources, and access scope.

### 5.2. Repeated Events Can Become Schedule Data

A daily flag `arrived_at_school=true` may seem minimal. Stored with detailed timestamps and a stable identifier over months, it builds an attendance movement log. Evaluate event retention and aggregation separately for each purpose.

## 6. Define Purpose Before Deciding Collection

Privacy by Design starts by asking: **What need of the child, family, or school is this feature solving?**

| Feature | Actual Need | Lower-Data Design to Consider |
|---|---|---|
| Find nearby extracurricular activities | Show results in an area | Manual area entry; do not store raw coordinates |
| School shuttle alerts | Know whether bus is approaching/arrived at stop | Track **vehicle** location, show stop status, do not collect child's phone path |
| Student attendance | Confirm presence in class | Record attendance via valid event; avoid logging routes before/after class |
| Emergency location sharing | Support during an urgent window | Temporary sharing, verified recipients, automatic expiration |
| Study time statistics | Provide minutes studied in-app | Log aggregated session counts only; no location needed |
| Health/sports wearables | Track chosen activity | Compute metrics on-device, keep needed results, limit raw sensor streams |
| Study content recommendations | Use completed lesson history | Collect signals tied to learning goals, not geolocation traces |

If a feature works with lower-granularity data, require **clear justification** before opting for precise data or long-term history.

## 7. Just-in-Time, Scoped Collection and Handling Refusals

### 7.1. OS Permissions and Processing Choices

Android/iOS may offer location permission states such as **precise/approximate, while using the app, one-time, or background access**, depending on platform and version. This is a technical permission to call an API, **not automatic authorization for all data uses and sharing**.

Beyond checking OS permissions, products must examine:

- Processing basis fitting applicable rules and the child's maturity level.
- Roles of the child, parents/valid guardians, and educational institutions in decisions.
- Understandable privacy notices and ways to adjust choices contextually.
- Limits on data the app actually processes after technical permission is granted.

Never apply a single **age threshold or consent model** across all countries. Ages, representative rights, service conditions, and exceptions can vary by law and purpose.

### 7.2. Recommended Design Flow

~~~mermaid
flowchart TD
    A["User selects feature needing location"] --> B{"Is a less intrusive approach available?"}
    B -->|Yes| C["Manual area entry / trip status / on-device processing"]
    B -->|No| D["Clearly explain purpose, scope, and duration"]
    D --> E["Check permissions, choices, and valid processing basis"]
    E --> F{"Allowed to proceed?"}
    F -->|No| G["Deny access, offer alternative or support"]
    F -->|Yes| H["Fetch minimal data, only during needed session"]
    H --> I["Reduce granularity and restrict recipients"]
    I --> J["Stop collection upon completion"]
    J --> K["Retain/delete per limits, verify access rights"]
    C --> K
~~~

The diagram illustrates principles, not a complete legal workflow. Handle revocations mid-session, account switching, network loss, or OS-enforced permission throttling.

### 7.3. Do Not Penalize Declining Unnecessary Permissions

If a child only wants to view homework or schedules, that feature must not be locked because the child/representative declined unneeded background location tracking. For features strictly requiring location, explain specifically why and provide a less intrusive alternative if available.

## 8. Designing Access Controls Appropriate for Children and Guardians

An app may involve **children, parents, guardians, teachers, transport staff, system admins, and support partners**. Each role needs access strictly by **duty and time**.

| Example Role | Data That May Be Needed | Restrictions Required |
|---|---|---|
| **Child** | Know what data is shared and with whom, matched to comprehension level | Do not completely hide routine monitoring the child may need to know about |
| **Valid guardian** | Trip status, safety alerts concerning the child | Does not inherently need 24/7 GPS tracks or unlimited history |
| **Teacher** | Attendance, status needed for learning activities | Do not expose off-campus travel history unrelated to duties |
| **Transport staff** | Pickup list and status needed for assigned route | Cannot view maps of all students or data outside shift |
| **Support staff** | Incident codes, transaction states, reduced diagnostic data | Should not view locations or personal profiles by default for tickets |
| **Admin / security** | Operational or investigative data within approved scope | Never use broad technical access for unapproved bulk personal queries |

### 8.1. Verify Relationships and Per-Record Authorization

Never simply check `guardian` role and allow viewing any child. Servers must verify an **active relationship with that exact child**, granted permissions, current context, and any special restriction conditions.

For example, if custody, guardianship, or caregiver status changes, location viewing rights must be updated promptly via appropriate workflows. An old share link or previously authorized account must not remain valid forever by default.

### 8.2. Protecting Children Against Risks from Authorized Persons

Do not treat every adult labeled "parent" as a safe recipient in every situation. Location data can be misused to stalk or control a child amid family conflict or risk of harm.

Design must support **permission scoping, revocation, valid guardianship checks, and child-protection handling**; never automatically grant live location to everyone added to a family group. Emergency workflows may require separate handling yet still need limits, logging, and oversight.

### 8.3. Respecting a Child's Evolving Autonomy

A child's capacity to participate in decisions evolves with age and context. Interfaces should explain in suitable language and let the child know **when location is shared, who sees it, and why** whenever feasible and safe. Representative consent does not justify covert, prolonged surveillance.

## 9. Limiting Real-Time Location Visibility and Sharing

A live map feature easily creates a sense of security, yet creates major risks if available beyond the necessary window.

Measures to apply:

1. **Session limits:** Enable only during an active trip or user-triggered event; auto-disable upon completion or reasonable timeout.
2. **Viewer limits:** Authorized guardians or staff see only data within their responsibility.
3. **Accuracy limits:** Show status or broad zones when exact coordinates are unneeded.
4. **Frequency limits:** Update only as required by the task, not indefinite background syncing.
5. **Link limits:** If sharing via links, avoid public URLs; use short-lived, unguessable, revocable tokens bound to authorization where appropriate.
6. **Notification limits:** Lock-screen alerts should say "Shuttle arrived" rather than exposing the child's name, home address, and coordinates.
7. **History limits:** People allowed to view live status do not automatically gain rights to download months of location history.
8. **Sensitive access logging:** Audit views, exports, and shares by purpose without logging raw coordinates unnecessarily.

**Note on "emergency sharing":** Emergency workflows must be defined upfront: who can trigger them, verification criteria, minimal info, duration, auditing, and termination. Never use the "safety" label to bypass all controls.

## 10. Privacy by Design Architecture for Location and Habits

Design can separate information into three tiers:

- **Short-lived raw data:** Coordinates, timestamps, or sensor signals used to execute an operation.
- **Minimal business outcomes:** "Arrived at pickup point," "On shuttle trip," "Active minutes today."
- **Longer-retained data when justified:** Purpose-fit aggregations, required event logs, or policy-governed records.

Separating these tiers reduces the chance of sensitive data leaking into secondary purposes.

~~~mermaid
flowchart LR
    A["Child's device or vehicle device"] --> B["Capture signals strictly for permitted session"]
    B --> C["Process / reduce detail at source when feasible"]
    C --> D["API checking identity, purpose, and permissions"]
    D --> E["Status needed for business logic"]
    E --> F["Role-based interface"]
    D --> G["Bounded storage with deletion policy"]
    E --> H["Minimal telemetry events, no raw location"]
    G --> I["Delete / redact per retention and applicable rights"]
~~~

### 10.1. Identifiers and Data Linkage

Even when a child's name is replaced with `student_42`, data can still link back via mapping tables, class schedules, or pickup stops. Pseudonymous identifiers must be managed separately, access-controlled, and kept stable only within necessary scopes. Never treat tokenizing or hashing student IDs as anonymization.

### 10.2. Prevent Analytics from Becoming Another Tracking Store

Example event:

~~~json
{
  "event_name": "route_viewed",
  "screen": "trip_status",
  "result": "success",
  "duration_ms": 120
}
~~~

This may suffice for screen performance evaluation. Avoid automatically attaching `child_name`, `home_lat`, `home_lon`, `school_address`, or travel histories to every event. If regional analysis is needed, assess whether aggregated or reduced-precision data meets the purpose and what re-identification risks remain.

## 11. Implementation Pattern: Shuttle Trip Status Instead of Child GPS History

**Problem:** Parents need to know whether the school shuttle is arriving and whether their child reached school.

**Minimal-data implementation:** Track shuttle trip status from the transit system; update verified boarding/alighting events; return required status to **authorized guardians**, instead of requiring every child to keep 24/7 GPS enabled.

Example TypeScript pseudocode for a status API:

~~~ts
type Viewer = {
  id: string;
  roles: string[];
};

type TripStatus = "scheduled" | "approaching" | "boarded" | "arrived" | "ended";

type TripAccess = {
  guardianId: string;
  childId: string;
  tripId: string;
  isActive: boolean;
};

type TripRecord = {
  childId: string;
  tripId: string;
  status: TripStatus;
  updatedAt: string;
};

type VisibleTrip = {
  tripId: string;
  status: TripStatus;
  updatedAt: string;
};

// Illustrates control flow only; record data comes from a trusted system
// post-authentication, never accepting arbitrary childId.
function visibleTripForGuardian(
  viewer: Viewer,
  access: TripAccess,
  record: TripRecord
): VisibleTrip {
  const allowed =
    viewer.roles.includes("guardian") &&
    access.isActive &&
    access.guardianId === viewer.id &&
    access.childId === record.childId &&
    access.tripId === record.tripId;

  if (!allowed) {
    throw new Error("ACCESS_DENIED");
  }

  return {
    tripId: record.tripId,
    status: record.status,
    updatedAt: record.updatedAt
  };
}

// This DTO intentionally omits childHomeAddress, GPS, or route history.
~~~

**Example limitations:** This code is not a complete production implementation. You need session authentication, guardian-relationship checks from trusted sources, tenant management, trip expiration conditions, safe error codes, bulk-query API protections, and post-trip data governance. If displaying overly granular `updatedAt` timestamps could reveal exact boarding/alighting times, assess the level of timestamp precision actually required.

### 11.1. What If a Live Map Is Needed?

Some routes may require real-time vehicle location. In that case, consider **vehicle location** rather than each child's device coordinates; define who can view, for which trip, display duration, and termination behavior. Vehicle location can still reveal a child's schedule when tied to a specific trip, so access controls remain mandatory.

## 12. Habit Data: Risks of Inference and Automated Decisions

Behavioral data often stems from seemingly benign actions:

- Time spent opening a learning app.
- Periods of inactivity.
- Frequency of viewing a lesson topic.
- Number of sports workouts.
- Bedtime inferred from a wearable.
- "Late arrival" events at school or shuttle stops.

### 12.1. A Behavioral Label Can Be Wrong or Lack Context

If an app sees no activity between 20:00 and 06:00, labeling it **"slept 10 hours"** is an inference, not a direct sleep measurement. Likewise, "arrived late" data might result from a broken device, lost signal, changed school schedule, or vehicle delay—not the child's fault.

When generating automated scores, labels, or alerts:

- Clearly distinguish **observed data** from **inferences**.
- Never make adverse decisions solely on weak or context-free signals.
- Provide review, correction, and feedback mechanisms suitable for age and applicable rules.
- Avoid reusing transit-safety data for behavioral/academic grading without a separate basis and purpose evaluation.
- Check for unfair impacts on children with different circumstances or technology access.

### 12.2. Do Not Default Child Behavior Tracking to Advertising

Combining location, daily routines, and interests to infer advertising profiles increases manipulation and privacy risks. If a product includes analytics or commercial features, inventory separate purposes and apply statutory, platform, or sector restrictions relating to children. Never automatically funnel operational data into marketing.

## 13. Data Leakage via SDKs, Logs, and Third Parties

An app with well-restricted UI permissions can still transmit unexpected data through integrated libraries.

| Surface | Example Risk | Controls |
|---|---|---|
| **Analytics SDK** | Auto-collects device IDs, coordinates, or child activity events | Inventory SDKs, restrict configuration, send minimal events only, inspect payloads |
| **Map SDK** | Sends precise coordinates to provider upon screen open | Load maps only when needed, reduce precision, understand sharing terms |
| **Crash reporting** | Attaches local variables with child location or name to errors | Scrub sensitive data at source; never dump raw objects or requests |
| **Access logs** | Logs coordinates in query strings or map image URIs | Use route templates, avoid PII in URLs, restrict queries |
| **Push notifications** | Sends school name, address, or child location to wrong device / former recipient | Verify relationships, manage device tokens, minimize content |
| **Email / messaging** | Details exposed on devices that may be forwarded | Send brief status only; use links requiring authenticated login |
| **CSV / PDF exports** | Teachers export entire student trip histories | Purpose-based permissions, limit columns and time range, audit exports |
| **Transit partners** | Retaining student rosters after contract/trip ends | Processing clauses, data limits, scheduled deletion, and verification |
| **Compromised accounts** | Attackers view child schedules via parent accounts | Strong authentication, anomaly detection, session revocation, sensitive-access alerts |

### 13.1. Do Not Use Exact Coordinates as Correlation Keys

Random trace IDs or request IDs are usually far better than placing `student_id + latitude + longitude` into logs for troubleshooting. When investigating a sensitive event, use a separate authorized workflow with scoped data visibility.

### 13.2. When Sharing Data with Third Parties

Determine which recipients genuinely need the data, authorized uses, retention limits, onward-transfer restrictions, processing locations, security, and rights-request mechanisms. Never assume a vendor "only providing an SDK" lacks access to personal information; inspect live traffic and actual contracts.

## 14. Retention, Deletion, and Exercising Data Subject Rights

### 14.1. Distinguish Session-Needed Data from Retained Data

Example design matrix (specific durations must be decided by purpose and applicable law):

| Data | Operational Need | Post-Completion Handling |
|---|---|---|
| Live location during trip | Dispatch, showing active trip status | Stop updating; delete or reduce raw granularity per policy |
| Boarding / alighting events | Confirm pickup/dropoff, handle related situations | Keep for a justified period; limit viewers |
| Multi-day GPS history | Only if a distinct necessary purpose is proven | Avoid collecting by default; assess retention, rights, and impact |
| Active study minutes | Progress reports for educational purpose | Consider aggregated figures; do not retain every behavioral timestamp |
| Operational logs | Detect system faults | Omit raw location and direct identifiers unless needed |
| Partner exports / shares | Execute specific functionality | Bind purpose, duration, copy control, and deletion |

**There is no universal retention period** for all children's apps. Document data owners, purpose, retention rationale, handling of copies, backups, and mandatory exceptions.

### 14.2. Revoking Location Permission Does Not Automatically Delete Collected Data

When a user disables OS location permission, the app must honor the granted access scope; that is **distinct from** requesting deletion of previously stored history. Maintain a dedicated workflow for historical data—including vendor-held data if any—covering access and deletion rights under rules, alongside valid exceptions.

### 14.3. Does the Requester Hold Valid Authority?

For children's data, access/deletion/sharing requests may come from the child, guardian, or authorized organization. Systems must **verify identity and authority under applicable rules**, while weighing safety, best interests, and age-appropriate autonomy of the child. Never automatically hand over full sensitive histories merely because a requester knows some details about the child.

## 15. Privacy Impact Assessment (DPIA/PIA)

Features collecting location or profiling children's habits at **large scale, over long durations, with high precision, or tied to consequential decisions** can create high risk. Check whether an impact assessment is required by law and organizational policy, and proactively assess risks during design.

### 15.1. Minimum Question Set

1. **Purpose:** Why does the feature need location/habits, and what is the real benefit to the child?
2. **Child group:** Age, comprehension, vulnerable situations, and representative roles?
3. **Data:** Are there precise coordinates, real-time tracking, history, inferred labels, or data about friends/caregivers?
4. **Scope:** Number of children, sampling frequency, background mode, operating duration, and retention period?
5. **Recipients:** Who sees maps, downloads data, which vendors receive telemetry, and is data onward-transferred?
6. **Threats:** Can home/school, commute routes, co-residents, or vulnerable statuses be inferred?
7. **Abuse:** What happens if an account is compromised, share links forwarded, old guardian rights persist, or staff misuse data?
8. **Mitigations:** Can status events, on-device processing, aggregation, data separation, access limits, and TTLs be used?
9. **Rights and transparency:** What do children/representatives understand, and how can they change choices or request access/deletion under rules?
10. **Residual risk:** After controls, are impact and likelihood at an approved level? Who is accountable?

A qualitative assessment table can be used:

| Scenario | Likelihood | Impact | Priority Controls |
|---|---|---|---|
| Outsiders access public location link | Depends on sharing design | Can be very severe | No public links, per-request auth, fast expiration |
| SDK receives precise location history | Depends on integration | High as data accumulates | Strip data at source, inspect requests and contracts |
| Teacher accidentally views off-class schedules | Depends on authorization | Can be severe | Per-record authorization checks, field limits, audit |
| False "late arrival" label from GPS | Likely to occur | Affects child evaluation | Never use for automated conclusions; review/correction mechanism |

These ratings are **qualitative examples**, not verified risk measurements for a specific system.

## 16. Practical Case Study: School Shuttle App

**Hypothetical scenario:** A school deploys an app featuring a bus map, pickup/dropoff alerts, and school arrival reports. The initial proposal installs the app on every student's phone, grants 24/7 precise location, retains data for three years, gives parents a journey-tracking link, and lets teachers export all CSV files.

### 16.1. Problems with the Initial Proposal

- Tracks children **outside trip hours**, disproportionate to shuttle transport purposes.
- Phone GPS does not reliably prove the child is on the bus: the device could be left at home or lent out.
- Journey-tracking links can be forwarded, saved in browser history, or used by others.
- CSVs containing lists of many children facilitate out-of-scope sharing.
- Three-year retention lacks justification by business need or regulation.
- "Late arrival" info could be used to judge the child even when the vehicle caused the delay.

### 16.2. Improved Design

1. Use **vehicle location** during shuttle sessions; do not collect children's GPS by default.
2. Show guardians **ETA and trip status**; show vehicle location only during the genuinely needed window.
3. Generate pickup/dropoff events confirmed through an appropriate workflow; do not treat phone coordinates as sole proof of boarding.
4. Only guardians with active relationships can view relevant trips; transport staff see only on-shift rosters.
5. Access links require proper authentication, carry expiration, and support revocation.
6. Technical logs record event codes/error states rather than child names, coordinates, or addresses.
7. Design separate retention periods for temporary vehicle location, pickup/dropoff events, and operational logs; review retention obligations before deletion.
8. Ensure families and children clearly understand how data is used; provide contact points for exercising rights and child-protection issues.
9. Assess lost devices, route changes, guardians losing custody, and emergency scenarios.

### 16.3. Success Criteria

The system still lets guardians know **where the shuttle is and whether the child was picked up/dropped off**, while reducing who accesses routes, reducing data collected from children's devices, and shortening the lifespan of detailed coordinates. Success metrics should include **accurate alert rate, leakage risk, and error-handling capability**—not merely GPS collection counts.

## 17. Security and Privacy Testing

### 17.1. Acceptance Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Child/user opens feature not needing location | No location prompt and no off-purpose location collection |
| User denies location | Lower-data alternative available when feasible; app does not crash or capture covertly |
| Only approximate location granted | Feature adapts or clearly explains which task truly needs high precision |
| Permission revoked while running | Stops disallowed access; does not continue queued location uploads post-revocation |
| Trip-scoped feature ends | Stops polling location, revokes live-view rights, triggers appropriate deletion lifecycle |
| Guardian opens unauthorized child's data | Server-side API denies even if `childId` or `tripId` is known |
| Guardian authority expires | Cannot view new location/history; tokens and sessions handled per policy |
| Support staff runs bulk queries | Views only role-assigned data; activity rate-limited and audited |
| Analytics SDK / logs / crash reports | No raw coordinates, child names, school/grade, or history beyond approved catalog |
| CSV files, notifications, screenshots, share links | Exposes no more data than main UI authorization permits |
| Data reaches deletion deadline | Source records, copies, indexes, and partners processed per applicable workflow |
| Location event is wrong or delayed | Alerts and inferred labels state uncertainty; never automatically trigger adverse conclusions |

### 17.2. Testing for Data Leaks with Synthetic Data

In staging, create **fictitious** accounts and simulated routes; use synthetic canary strings such as:

~~~text
CHILD_TEST_ALIAS_NO_REAL_PERSON
SIMULATED_SCHOOL_LOCATION_ONLY
SIMULATED_TRIP_EVENT_001
~~~

Inspect API payloads, notifications, exports, logs, telemetry, caches, third-party requests, and queues. For location, check representation variants too (numeric coordinates, geohashes, area codes, map URLs), as searching a single text string can miss transmission paths.

### 17.3. Proving Both Functionality and Privacy

A test passes when **essential transit/educational events still process properly** without opening extra permissions or off-purpose data. Checking merely that "no GPS appears in logs" is insufficient if APIs still return location history to unauthorized users.

## 18. Hands-On Exercises

### Exercise A — Choosing Minimal Data

A student library app proposes collecting GPS location every minute to recommend books matching a child's interests.

**Prompt:** State the relevance of location to the feature and propose a GPS-free approach.

**Hint:** Book recommendations can rely on topics chosen by the child or previously read genres under a clear purpose; if nearby library suggestions are needed, users can enter an area manually. Precise GPS history is unnecessary for book recommendations.

### Exercise B — Guardian Permissions

A school allows everyone in a class chat group to view a live shuttle map containing the roster of students aboard.

**Prompt:** Identify at least four risks and propose an appropriate permission scope.

**Hint:** Chat group membership does not equal guardianship over every child; links can be forwarded; exposes student lists and schedules; lacks session boundaries. Provide scoped stop status only, require authentication, and scope permissions per trip/child.

### Exercise C — Habit Profiling and Inference

A learning app logs inactive minutes and automatically pushes "Your child was lazy studying today" to parents.

**Prompt:** Distinguish observation from inference, state why the conclusion could be wrong, and redesign the alert.

**Hint:** "No app interaction during period X" does not mean the child was not studying elsewhere. Notifications can stick to completed lesson progress, include context and correction options, and avoid judging character.

### Exercise D — Deletion and Partners

A wearable app collected location history and sent it to a third-party analytics platform. A guardian revokes OS permission.

**Prompt:** What steps remain beyond stopping GPS? Who must be involved?

**Hint:** Check upload queues, server-side data, partners, exports, retention limits, subject rights requests, and deletion workflows. Coordinate product owners, operations, security/privacy, and vendors per rules.

## 19. Pre-Release Checklist

- [ ] Specific purpose documented for every location and behavioral data field.
- [ ] Considered **no GPS, manual entry, status events, approximate location, or on-device processing**.
- [ ] Defined precision, frequency, background mode, active window, and retention limits.
- [ ] OS permissions requested just-in-time; restricted, one-time, and revoked states handled.
- [ ] Verified processing basis, age rules, and representative roles under applicable law.
- [ ] Children/representatives receive clear info on purpose, viewers, and how to change choices.
- [ ] Guardians, teachers, drivers, support, and partners hold distinct permissions by record, duty, and time.
- [ ] Mechanisms exist for expired guardianship and protecting children from harmful surveillance.
- [ ] No public maps or location URLs outside authorized scope.
- [ ] Logs, analytics, crash reports, notifications, and CSVs contain no excess location/habit data.
- [ ] Inventoried SDKs, vendors, outbound data, and sharing restrictions.
- [ ] Evaluated re-identification potential from coordinates, timestamps, history, and accompanying info.
- [ ] Inferred data communicates uncertainty and is never used groundlessly for adverse judgments on children.
- [ ] Policies cover retention, deletion, handling shared data, and fulfilling subject rights.
- [ ] Privacy impact assessment commensurate with risk and approval ownership completed.
- [ ] Tested per-record permissions, emergency events, session expiration, revocation, synthetic data, and background flows.
- [ ] Re-assessment plan in place when adding continuous tracking, behavioral inference, or new partners.

## 20. Key Takeaways

**Children's location and habit data can reveal far more than what an app directly asks.** Regularly visited places, bus-boarding times, and app usage rhythms can build a highly detailed profile, even when names are replaced by codes.

Privacy-preserving design must begin with the child's interests and purpose: collect the least data possible, favor events or zones over continuous coordinates when sufficient, limit viewers and duration, prevent surveillance abuse, scrutinize inferred labels, and govern collected data through deletion. This is direct practical application of **Privacy by Design**, processing transparency, data subject rights protection, and impact assessment in the SECURITY_DATA_PROTECTION_PRIVACY module.

### Reference Guidance

- **UN Committee on the Rights of the Child — General Comment No. 25 (2021), Children's rights in relation to the digital environment:** children's rights and best interests in digital spaces; see the UN Committee on the Rights of the Child document. https://www.ohchr.org/en/documents/general-comments-and-recommendations/general-comment-no-25-2021-childrens-rights-relation
- **ICO — Age appropriate design code (Children's code):** guidance on designing children's online services, data minimization, default privacy, location, and profiling within applicable scope. https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/childrens-information/childrens-code-guidance-and-resources/
- **NIST Privacy Framework:** methodology for identifying and governing privacy risks across the data lifecycle. https://www.nist.gov/privacy-framework
- **GDPR (EU) 2016/679:** Articles 5 (processing principles), 8 (specific conditions relating to child's consent for covered services), 25 (data protection by design), 35 (impact assessment). https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **Android Developers — Location permissions:** location permission models and grant states on Android. https://developer.android.com/develop/sensors-and-location/location/permissions
- **Apple Developer — Core Location:** location permissions and APIs on Apple platforms. https://developer.apple.com/documentation/corelocation

References serve educational understanding of principles and engineering. Applicable legal rules for children's data, ages, representative rights, and retention periods must be verified by country, service type, and deployment timing; do not infer universal obligations from a single example.
