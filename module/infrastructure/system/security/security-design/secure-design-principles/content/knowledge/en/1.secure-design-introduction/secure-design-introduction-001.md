# What Problems Does Secure Design Solve?

## 1. Context: A Functionally Correct System Can Still Be Insecure

An application can satisfy all business requirements, pass functional testing, and operate reliably, yet still expose data or allow users to perform unauthorized actions. The root cause does not necessarily lie in a single buggy line of code: many vulnerabilities stem from **initial design decisions**, such as trusting data from the browser, concentrating too many privileges in one service, making resources public by default, or failing to define who may access which data.

**Secure design** is the process of embedding security requirements into how a system is organized and operated: identifying assets to protect, interacting actors, trust boundaries, permissions, data flows, and how the system responds to unexpected behavior or incidents. Secure design begins before coding and continues to be reviewed as the architecture evolves.

For example, in a learning platform:

- Students can view **their own** grades, instructors can view grades for the classes they are assigned to, and administrators are granted permissions according to their management scope.
- The UI hides the "View other class grades" button from students, yet the API returns data based on the class ID sent by the browser.
- A student modifies the class ID in the HTTP request and receives grades for another class. The UI works as functionally designed, but **server-side authorization design was missing**.

Changing button colors, hiding routes, or adding a UI filter does not fix the root problem. The system must decide and enforce access rights where the data is actually controlled.

### After This Lesson, You Will Be Able To

1. Explain the groups of risks that secure design addresses and distinguish architectural decisions from implementation measures.
2. Identify the assets, actors, trust boundaries, and attack paths of a feature.
3. Apply the principles of **least privilege, secure defaults, defense in depth, failing securely**, and minimizing attack surface.
4. Ask security questions about an architectural decision before implementation and propose ways to verify it.

## 2. What Does Secure Design Protect?

Secure design is not only about "stopping hackers." It protects data, business operations, and service continuity under both normal and adverse conditions.

| Goal | Question to Answer | Example in a Learning Platform |
| --- | --- | --- |
| **Confidentiality** | Who is allowed to read the information? | Students cannot read another person's grades or personal data. |
| **Integrity** | Who is allowed to create, modify, or delete; which changes are valid? | Students cannot raise their own grades; grade change records have an audit trail. |
| **Availability** | Can the system still serve users when errors occur or under abuse? | The grading API has resource limits and does not crash the entire service under overload. |
| **Authentication and Accountability** | Which identity owns an action; can it be traced? | A grade modification request is tied to an account, permission, timestamp, and processing outcome. |

These goals can conflict in certain decisions. For example, checking permissions through an external service enables centralized management but can cause disruptions if that service becomes unavailable. Secure design requires defining **how to handle errors without inadvertently granting access**, while planning the fault tolerance needed for business operations.

### Common Problems and the Role of Secure Design

| Problem | Design-Level Cause | Solution Approach |
| --- | --- | --- |
| Unauthorized access | Only authenticating login, missing per-resource authorization checks | Build a permission model by user, action, and resource; enforce checks on the server |
| Cross-organization/group data leakage | Queries not constrained by ownership scope | Design tenant isolation, bind data to the organization, and test cross-tenant access |
| Compromise of one component compromises the whole system | Service accounts have overly broad permissions, unrestricted connectivity between components | Least privilege, separation of roles, restricted connectivity, and blast-radius isolation |
| Newly created data is public | Default access permissions are too permissive | Private by default; grant access only through explicit authorization actions |
| System errors turn into vulnerabilities | When permissions cannot be resolved, the program allows execution to continue or returns sensitive details | Deny sensitive operations when permissions cannot be verified; return controlled error messages |
| Too many points open to attack | Experimental APIs, admin ports, excess permissions and integrations | Remove or restrict unnecessary access points right from the architecture |

Secure design **reduces the likelihood of systemic flaws and limits damage when one layer of defense is bypassed**. It does not guarantee immunity against every attack, nor does it replace secure coding, testing, patch management, or operational monitoring.

## 3. Why Is Secure Design Needed from the Start?

### 3.1. A Single Architectural Flaw Can Repeat Across Every Feature

If an application adopts the mechanism "any logged-in user can call any API," authorization flaws will appear across many screens even if each function is written very carefully. Fixing each endpoint afterward can take significant effort and still miss edge cases. Conversely, a **clear authorization policy** with consistent enforcement points allows new features to inherit the right rules from the start.

### 3.2. Security Depends on Data Flows and Authorization

An API can validate input formats perfectly and still return data to the wrong person. A syntactically valid class ID does not mean the requester owns that class. It is essential to distinguish:

- **Authentication:** Which identity is making the request?
- **Authorization:** Does that identity have permission to perform this action **on this specific resource**?
- **Validation:** Does the submitted data match the required type, range, and business rules?

These three checks complement each other; one check does not replace the other two.

### 3.3. Structural Changes After Deployment Are Usually More Expensive

Adding multi-organization data isolation after database tables and all APIs have already been built may require rewriting queries, migrating data, separating permissions, and retesting many features. Defining boundaries and permission management early reduces the number of decisions that must be reworked. This does not mean predicting every threat upfront, but rather **proactively addressing high-impact assumptions**.

## 4. Viewing the System Through Trust Boundaries

A **trust boundary** is where data or requests cross between zones with different levels of control, identity, or privilege. Crossing this boundary typically requires authentication, authorization checks, data validation, or appropriate access restrictions.

A simple diagram:

```mermaid
flowchart LR
    U["User browser / application"] -->|"Untrusted requests, parameters"| API["API: authentication and data validation"]
    API -->|"Verified identity and request"| SVC["Business service: resource-level authorization check"]
    SVC -->|"Scope-constrained query"| DB[("Database")]
    SVC -->|"Authorized operation"| STORE[("File storage")]
```

The diagram illustrates points that require evaluation; it does not assume everything behind the API is safe. An internal service can be compromised; an authenticated request can still contain malicious data or request access to the wrong object. Each component needs controls commensurate with its privileges.

When reviewing an architecture, explicitly specify:

1. **Assets:** personal data, grades, accounts, access keys, uploaded files, the ability to modify data.
2. **Actors:** students, instructors, administrators, background services, integration providers, and attackers.
3. **Entry points:** public APIs, file upload URLs, webhooks, admin portals, queues, deployment tools.
4. **Boundaries:** from client to server; from one service to another; between organizations; from application to data stores.
5. **Assumptions and failures:** what happens if a user alters a resource ID, a token is stolen, the authorization service fails, or an internal account is compromised?

**Example of a cross-tenant data boundary:** School A and School B share the same platform. Even if both reside in the same database, queries for School A must only be allowed to read objects belonging to School A. This permission boundary must be reflected in the API, queries, and tests, rather than relying on the UI not displaying School B as an option.

## 5. Principles That Help Address Risks

### 5.1. Least Privilege

Each user or component is granted only the permissions necessary for its task, within an appropriate scope and duration.

For example: an email notification service only needs read access to information required to send notifications, not permission to update grades or delete users; an operations account viewing logs should not automatically be able to modify academic data. When an access key is leaked, the blast radius is smaller.

**Design question:** If this permission is abused, which objects can be affected? Can it be narrowed by resource, action, or time?

### 5.2. Secure Defaults / Default Deny

New resources and operations must remain in a safe state until an explicit authorization decision is made. Without an explicit allow rule, deny access.

For example: newly uploaded assignment files are private; admin endpoints are restricted to authorized roles; newly added permissions do not automatically apply to all users. Any "public sharing" feature, if offered, must be an intentional choice by an authorized user.

**Design question:** If a deployer forgets to configure a permission, parameter, or user group, does the system open access or keep access restricted?

### 5.3. Defense in Depth

Do not rely on a single layer of defense. Independent layers work together to limit the likelihood of attack and the extent of damage:

- The ingress gateway authenticates and rate-limits requests.
- Business services enforce permissions on each action and resource.
- Database connection accounts allow only necessary access; networks and services are appropriately segmented.
- Sensitive data is protected in transit and at rest; critical actions are logged for detection and investigation.

Layers do not substitute for one another. Encrypting data in transit does not fix an API that returns grades to the wrong person; a firewall does not replace business-level authorization checks.

**Design question:** If an account or component is compromised, what mechanisms still limit the damage?

### 5.4. Fail Securely / Fail Closed

When information is missing to authorize a sensitive operation, the system must not assume the operation is valid.

For example: if the authorization service experiences an outage, the grade modification API returns a controlled error or pauses the operation; it does not bypass authorization checks to "preserve user experience." Error messages shown to users must not contain secret keys, query statements, or internal structure; appropriate diagnostic details are written to a controlled logging channel.

Denying access when permissions cannot be verified can affect availability. Therefore, fault tolerance, safe permission caching policies, and proper recovery procedures must be designed **without turning failure scenarios into unintended access**.

**Design question:** What happens if authentication, permission lookup, or database connectivity times out?

### 5.5. Complete Mediation

Every access to a sensitive resource must pass through appropriate authorization controls. Permissions can change between two requests; having viewed a previous page does not automatically grant access to another resource.

For example: the exam grade PDF download route, the Excel export API, and the grade viewing page must all apply the same authorization rules, even if a URL is guessed or called directly outside the UI.

### 5.6. Minimize Attack Surface

Every endpoint, network port, administrative function, service permission, library, and integration can create additional attack paths. Keep only what has a business need; restrict access and maintain controls over what is strictly required.

For example: disable debug endpoints in production, do not leave private storage buckets public, separate administrative portals from public access paths, and narrow the scopes of API keys.

**Design question:** Does this component need to be present in production? Who actually needs to call it?

### 5.7. Simple, Verifiable Design

An overly complex security mechanism is hard to review, easy to misconfigure, and prone to exception paths. Prefer proven mechanisms, transparent permission policies, and a controlled number of exceptions. Do not invent custom cryptographic algorithms when suitable standard solutions exist.

For example: instead of scattering different authorization conditions across dozens of APIs, standardize how users, resources, actions, and scopes are determined; write negative tests for unauthorized access cases.

## 6. End-to-End Example: Designing a Grade Viewing API

### 6.1. A Design Prone to Data Exposure

Suppose **GET /api/courses/:courseId/grades** returns the grade list for a class. The following handler only checks that the caller is logged in:

```ts
// Illustrates an authorization vulnerability, not production code.
app.get("/api/courses/:courseId/grades", requireLogin, async (req, res) => {
  const grades = await gradesRepo.findByCourse(req.params.courseId);
  res.json(grades);
});
```

If a student changes **courseId** to another class ID and still receives data, the system suffers from an **object-level access control** flaw. A class ID is not proof of permission. Relying on UI protection, login authentication, or merely checking that the class ID exists is insufficient.

### 6.2. Design with Resource and Scope Constraints

Conceptually, the API must proceed sequentially: identify the caller, verify the class belongs to a valid organization scope, check which grade types the caller is authorized to view, and query only the data permitted to be returned.

```ts
// Pseudocode illustrating control flow; function names depend on the actual system.
app.get("/api/courses/:courseId/grades", requireLogin, async (req, res) => {
  const user = req.user;
  const course = await coursesRepo.findInTenant(
    req.params.courseId,
    user.tenantId
  );
  if (!course) return res.sendStatus(404);

  const scope = await policy.resolveGradeReadScope(user, course);
  if (!scope) return res.sendStatus(403);

  const grades = await gradesRepo.findWithinScope({
    tenantId: user.tenantId,
    courseId: course.id,
    scope
  });
  return res.json(grades);
});
```

In this example, **scope** must be determined by the system from the identity and permission rules: students see only their own grades; instructors see only grades for classes assigned to them; administrative roles view only data within their management scope. Do not take `scope` from a client-supplied parameter. The functions in the snippet above are illustrative only: an actual system must implement and test policies and queries according to its data model.

### 6.3. Related Protection Layers

| Location | Required Design | Scenarios to Test |
| --- | --- | --- |
| Client | Hide out-of-scope actions to reduce confusion | Call the API directly with an HTTP tool, bypassing the UI |
| API | Authentication; input and rate limits; do not trust client-sent resource IDs | Valid ID belonging to another user |
| Business Logic | Check action on resource; enforce role, class, and tenant constraints | Student viewing the whole class; instructor viewing an unassigned class |
| Data Access | Query only within granted scope; service uses appropriate DB privileges | Cross-tenant query, query missing filter |
| Operations | Sensitive access logs, anomaly alerting, administrative access controls | Repeated denied requests, abused tokens |

Valuable tests here are not just "instructor can view grades," but also **"student cannot view another student's grades," "instructor cannot view another class," and "user in tenant A cannot view tenant B's data."** Denial test cases directly reflect the boundaries the architecture must protect.

## 7. Evaluating an Architectural Decision Before Implementation

A practical approach is right-sized threat modeling for a feature, rather than just asking "are we using HTTPS?"

1. **Identify goals and assets.** What does the feature do? Which data and actions cause harm if leaked, altered, or disrupted?
2. **Map data flows and trust boundaries.** Who sends requests, to which components, where is data stored; does data cross organizations or external providers?
3. **Identify abuse cases.** What happens if a user changes an ID, uses a leaked token, spoofs a webhook, sends a malicious file, floods the API, or exploits a service error?
4. **Choose principle-driven controls.** Design least privilege, default deny, boundary checks, impact limits, and error-handling paths.
5. **Assess residual risk and trade-offs.** Consider impact, likelihood, and control cost. For high risks, prioritize changing the design or adding protective layers.
6. **Document decisions and test criteria.** Record assumptions, the chosen option, rationale, and verification conditions. A short Architecture Decision Record (ADR) can be used.
7. **Re-evaluate when the system changes.** Adding new APIs, roles, integrations, or data flows can alter trust assumptions and permission scopes.

### Illustrative Design Decision

**Requirement:** Allow instructors to download a class grade report.

| Question | Decision Considered |
| --- | --- |
| Who can download? | Only instructors assigned to the class or roles granted report-export permission |
| Who decides permission? | The server looks up permissions by identity, class, and tenant; not based on a UI download button |
| Where is the report stored? | Private storage; no permanent public URL |
| What if temporary download URLs are used? | Short-lived, narrowly scoped URLs; avoid writing them into logs or uncontrolled channels |
| What if permission checks fail? | Do not generate or return the report; record an appropriate error for handling |
| How to prove correctness? | Test cross-class/cross-tenant access, permission revocation after report creation, and expired URL downloads |

This design clarifies **permissions on both report generation and file retrieval**. If only the report generation API is protected while the resulting file is left permanently public, a vulnerability still exists at another boundary.

## 8. Common Misconceptions

**"The system is inside an internal network, so it is trustworthy."** Internal accounts and services can still be compromised or misconfigured. Identities, permissions, and data flows between services must be defined and controlled based on risk.

**"Having login is secure enough."** Login answers who is calling, not what they are permitted to do with a specific object. Permissions must be bound to actions and resources.

**"Using HTTPS or data encryption prevents unauthorized access."** Encryption protects data in transit or at rest under specific conditions; it does not fix authorization bugs in the application.

**"We only need a security check before release day."** A flaw in how resources are shared, tenants are isolated, or service permissions are granted may require architectural changes. Early detection prevents the flaw from spreading across many features.

**"Default deny will make the system unusable when errors occur."** This is an availability risk that must be designed for upfront: redundancy, scoped permission caching, and recovery procedures can be used. It should not be solved by automatically bypassing authorization controls.

## 9. Self-Check When Reviewing a Design

Use these questions during an architecture review or before implementing a feature:

- [ ] Have critical data, operations, and accessible actors been identified?
- [ ] Have data flows been mapped and trust boundaries marked?
- [ ] Does every sensitive operation check **permissions on the specific resource** on the server side?
- [ ] Are user, service, data store, and environment permissions limited to what is needed?
- [ ] When configuration is missing or permissions cannot be verified, does the system remain in a safe state?
- [ ] Are there multiple appropriate control layers to limit consequences if one layer is bypassed?
- [ ] Are there any unnecessary endpoints, network ports, integrations, access keys, or debug features?
- [ ] Do unauthorized access, cross-tenant, and dependency failure scenarios have test criteria?
- [ ] Have key security assumptions and trade-offs been documented for review when the system changes?

### Thought Exercise

An application stores student submissions in object storage. The API checks that the user is logged in before uploading a file, then returns a file access URL. Identify: (1) assets and trust boundaries; (2) ways the URL or file could be abused; (3) least privilege for the service; (4) default file configuration; (5) behavior when permission checks or file scanning fail.

**Reference guidance:** Submission files and student-associated data are assets to protect; the browser, API, and file store are distinct control zones. Authorization is needed for both upload and download, along with business-appropriate file type/size limits, never trusting client-declared filenames or content, keeping files private by default, granting read access only within the needed scope, and handling failed checks according to a fail-secure policy. If temporary access URLs are required, their scope and expiration must be controlled.

---

**Key takeaway:** Secure design addresses risks originating from a system's **structure, trust boundaries, permission scopes, and operational assumptions**. Good design makes valid paths clear, denies out-of-scope behavior, narrows attack entry points, and limits the impact of an incident. This provides the foundation for secure coding, testing, and operations to be effective.
