# Resource Owner

In IAM, an application may need to read a calendar, fetch documents, or update a profile on behalf of a user. The fact that a user has an account does not yet answer which application is allowed to perform what action. The concept of **resource owner** helps identify the party with authority to grant access in that delegation relationship.

This lesson belongs to the OAuth and OIDC overview topic, focusing on how to identify the resource owner, the limits of permissions they can delegate, and common confusions that easily cause authorization bugs.

## 1. Who Is the Resource Owner?

A resource owner is an entity capable of granting access to a protected resource. When this entity is a person, OAuth refers to them as an end-user. The definition is based on the authority to grant access; the resource owner does not necessarily have to be the person who created the data or owns the server. [RFC 6749, Section 1.1](https://www.rfc-editor.org/rfc/rfc6749.html#section-1.1)

Running example throughout the lesson: Lan has a personal calendar in CalendarHub. She wants the MeetingPlanner application to view busy time slots to suggest meeting times. In this example, CalendarHub's policy allows Lan to grant read access to her calendar to a registered application.

Lan is the resource owner in that delegation. MeetingPlanner is the party authorized by Lan to access; the application does not become the resource owner merely because it displays the calendar in its UI.

A useful question when analyzing a system is: "Who is allowed to authorize this application to access this resource, under the currently applicable policy?"

## 2. Placing the Resource Owner in the Right Relationships

The four OAuth roles are resource owner, client, authorization server, and resource server. They describe responsibilities; one product can fulfill multiple roles. [RFC 6749, Section 1.1](https://www.rfc-editor.org/rfc/rfc6749.html#section-1.1)

In the hypothetical CalendarHub system, they can be mapped as follows:

| Component in the example | Role | What it does |
| --- | --- | --- |
| Lan | Resource owner | Authorizes MeetingPlanner to read her personal calendar within policy limits |
| MeetingPlanner | Client | Requests permissions and calls the API to suggest meeting times |
| CalendarHub authorization service | Authorization server | Processes authorization grants and issues tokens to the application |
| CalendarHub Calendar API | Resource server | Receives calendar read requests and enforces access control |

The browser Lan uses to sign in is an interaction tool. The browser itself has no authority to decide on Lan's behalf. Similarly, the CalendarHub operations team may manage infrastructure, but server administration rights are not the same as Lan consenting to let MeetingPlanner read her calendar.

Separating roles helps explain a concrete incident. If MeetingPlanner reads the wrong calendar, one must ask which policy the API enforced; one cannot rely solely on the fact that Lan once clicked an allow button.

## 3. Tracing One Authorization Grant by Lan

The diagram below illustrates the flow at a conceptual level, omitting protocol parameters and protective mechanisms. This is not a guide to implementing OAuth from scratch.

```mermaid
sequenceDiagram
    actor Lan as Lan - Resource owner
    participant App as MeetingPlanner - Client
    participant AS as CalendarHub - Authorization server
    participant API as Calendar API - Resource server

    Lan->>App: Choose to connect personal calendar
    App-->>Lan: Redirect to CalendarHub UI
    Lan->>AS: Authenticate as required by CalendarHub
    AS-->>Lan: Display application and requested calendar read permission
    Lan->>AS: Approve permitted scope
    AS-->>App: Return authorization result via configured flow
    App->>AS: Complete step to obtain access token
    AS-->>App: Issue limited access token
    App->>API: Request calendar read with access token
    API-->>App: Return readable calendar data
```

In this example, three decisions must be distinguished:

1. CalendarHub determines whether the interacting person is Lan.
2. CalendarHub determines whether Lan is permitted to grant read access to the selected calendar to MeetingPlanner.
3. Calendar API determines whether MeetingPlanner's specific request is allowed to execute.

The three decisions may be related, but they do not substitute for one another. If Lan authenticates successfully while her account is prohibited from connecting external apps, the connection request is still denied. If Lan has granted calendar read permission and the application requests to delete an appointment, the API must still reject the delete operation under the example's policy.

Names such as `calendar.read` in this lesson are illustrative permission names defined by the hypothetical system, not a standard scope shared across all providers.

## 4. Resource Owner Does Not Mean Business Owner

The word "owner" easily leads readers to think that simply having data associated with them grants full rights to share that data. In IAM design, business relationships must be separated before deciding who may delegate.

Suppose the company has a meeting room calendar. Lan is the person who created an appointment, Minh is the room manager, and the company is the organization managing the resource. Looking only at a `created_by=lan` column is not enough to conclude Lan is allowed to let an external application read the entire room calendar.

A hypothetical business policy might state:

- Employees may read room calendars to find availability.
- Room managers may edit room settings.
- Only administrators may approve external integrations for shared calendars.

Under that policy, Lan's read permission does not include the right to let MeetingPlanner pull room data. Minh has room management permissions, yet may still lack integration approval rights. The approver and the actor operating on behalf of the organization must be explicitly defined in the model.

Do not mechanically attach the resource owner label to any account with an `ADMIN` role. An administrator account may configure policies or approve an integration for the organization without representing the personal consent of every employee.

To clarify the situation, write it out as a sentence with full subject and scope: "Under company policy, the integration administrator may approve MeetingPlanner to read free/busy information of room calendars, but may not grant permission to read the contents of employees' personal calendars."

## 5. Consent Does Not Create Permissions Beyond Policy

The consent screen, meaning the screen asking for permission approval, is where a decision in the workflow is expressed. An "Allow" button does not spontaneously generate permissions that the person clicking it was never granted.

In the MeetingPlanner example, suppose:

```text
Application requests:              calendar.read, calendar.write
Lan can delegate:                  calendar.read
Organization policy for app:       calendar.read
Approved result:                   calendar.read
```

This is an illustration of permission-limiting reasoning, not a standard formula applied by every authorization server. A system may reject the entire request instead of narrowing it down; behavior must be explicitly specified.

In particular, `calendar.read` does not necessarily express "read every calendar in the system". Calendar API still needs to know which calendar is being requested and which policy applies to that calendar.

For example, Lan allows reading her personal calendar `cal-lan`. If MeetingPlanner changes the resource identifier in the path to `cal-minh`, permission to read one type of data is not enough to prove the application is allowed to read Minh's calendar.

A conceptual checking model:

```text
allow_read_calendar =
    token_verified
    AND application_context_appropriate
    AND calendar_read_permission_granted
    AND resource_policy_allows_requested_calendar
```

This model does not replace token verification algorithms. Its purpose is to show that identifying the resource owner and checking permissions on the specific resource are two related parts, not a simple comparison against `owner_id`.

The example's policy may also allow Lan to read a calendar shared with her while prohibiting Lan from further delegating that calendar to another application. Access rights and delegation rights need to be modeled separately.

## 6. Resource Owner in OAuth and End-User in OIDC

OIDC adds an authentication layer over OAuth 2.0; a client can receive authentication information about the End-User via an ID Token. In OIDC terminology, an End-User is a human participant. [OpenID Connect Core 1.0, Introduction and Terminology](https://openid.net/specs/openid-connect-core-1_0.html#Introduction)

When Lan uses MeetingPlanner with OIDC, the same person can appear in two different questions:

| Question | View in the example |
| --- | --- |
| Who is signing in to MeetingPlanner? | Lan is the End-User in the authentication process |
| Who has authority to permit reading Lan's personal calendar? | Lan is the resource owner in the delegation relationship described |
| What is MeetingPlanner allowed to do with the calendar? | Depends on granted permissions and Calendar API policy |

The fact that both roles are filled by Lan does not merge the two questions into one. Successfully signing in to MeetingPlanner is not enough to give the application write access to the calendar.

An ID Token is used in the client's authentication context; do not substitute it in place of an access token when calling Calendar API. OIDC does not turn every piece of identity information into resource access permissions. [OpenID Connect Core 1.0, Section 2](https://openid.net/specs/openid-connect-core-1_0.html#IDToken)

A design flaw in the example would be taking the string `lan@example.test` submitted by a browser and treating it as proof that the user has allowed calendar reads. An email address string does not replace a verified authentication result or an authorization decision.

## 7. Not Every API Call Has an Interactive Resource Owner

In integrated systems, there are scheduled tasks running without a human clicking a button at execution time. Do not create a fake user just to explain every API call using Lan's sign-in model.

With client credentials, a client can access resources on its own behalf or based on pre-arranged permissions; this flow does not involve an interactive user granting permission on the spot. [RFC 6749, Section 4.4](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.4)

Hypothetical automation example: an internal service aggregates room booking counts from statistical data permitted by the company. The service needs a workload identity and an appropriate policy for that task itself. One cannot conclude the service is allowed to read Lan's personal calendar merely because it runs on the corporate network.

Similarly, do not interpret an arbitrary access token as "Lan consented" without knowing the grant flow and context of the token. During audits, determine whether a task is running under application permissions or a user-bound delegation relationship.

### Avoid Confusing with Resource Owner Password Credentials

Resource owner is the name of a role. Resource Owner Password Credentials is the name of a legacy grant; the two concepts are not synonymous.

RFC 9700 states that this grant must not be used because it exposes user credentials to the client and is incompatible with many modern authentication methods. [RFC 9700, Section 2.4](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.4)

Therefore, learning about the resource owner does not mean designing a form in MeetingPlanner to collect Lan's CalendarHub password.

## 8. When Lan Revokes Permission, What Changes?

Suppose after a month, Lan stops using MeetingPlanner and chooses to disconnect it in CalendarHub. To describe the result accurately, distinguish:

| State | Question to answer |
| --- | --- |
| MeetingPlanner sign-in session | Is Lan still signed in to the application? |
| Integration authorization | Is MeetingPlanner still permitted to connect to Lan's calendar? |
| Issued tokens | Which tokens are still accepted and until when? |
| Data MeetingPlanner already fetched | What data has the application stored, and under what policy? |

Signing out of an application and revoking integration permissions are different operations. Do not describe a sign-out button as "blocking all access" if the system has not implemented the corresponding mechanism.

OAuth has a token revocation mechanism; how related tokens are invalidated and when components become aware of revocation depend on policy and deployment architecture. With locally verified tokens, it cannot be assumed that a change at the authorization server is immediately known to every API. [RFC 7009, Sections 2.1 and 3](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.1)

In the hypothetical CalendarHub, the development team needs to explicitly define disconnect behavior: stop issuing new tokens, handle still-valid tokens, and inform the user when access actually terminates. A concrete, measurable commitment is more useful than a vague notice saying "all permissions deleted".

Revoking future access also does not automatically delete appointments that MeetingPlanner copied earlier. The lifecycle of collected data requires its own policy alongside the access permission lifecycle.

## 9. Recording Who Authorized and Who Executed

To investigate a "MeetingPlanner read calendar" event, the example's logs should distinguish the user identity from the executing application. If only `actor=Lan` is logged, an investigator can hardly tell whether Lan viewed the calendar herself on CalendarHub or a background integration accessed it.

An illustrative business log record:

```json
{
  "event": "calendar.read",
  "clientId": "meeting-planner",
  "delegatingUserId": "user-lan",
  "resourceId": "cal-lan",
  "tenantId": "company-a",
  "decision": "ALLOW",
  "authorizationReference": "grant-example-42"
}
```

This is a custom log schema defined by the example, not a standard token claim set. Values must come from server-verified context; the application must not freely send `delegatingUserId` to turn itself into Lan. `authorizationReference` is an internal reference ID, not a token or secret.

If an administrator approved an organization-level integration, the logging model needs to distinguish the approver from the affected users or resources. Do not change the approver's identity to Lan just to make the record look like personal consent.

## 10. Check Your Understanding

**Scenario 1:** Lan is allowed to read a room calendar, but the company prohibits employees from granting third-party integration access. Can Lan let MeetingPlanner read that calendar?

No, under this hypothetical policy. Being able to read a calendar oneself does not imply the ability to let another application access it.

**Scenario 2:** MeetingPlanner has a token allowing it to read Lan's calendar. The application changes the calendar ID to Minh's personal calendar. Why must the API still check?

Operation permissions must be applied against the exact resource in the request. A read permission does not prove every calendar is within the approved scope.

**Scenario 3:** Lan signs in to MeetingPlanner using OIDC. Can we conclude the application is allowed to delete calendar events?

No. An identity authentication result does not by itself create permission to delete resources.

**Scenario 4:** Lan disconnects MeetingPlanner. Can we claim every copy of the data has disappeared?

No. Revoking permissions and handling already-copied data are two different matters; the system must have corresponding mechanisms and policies.

When identifying the resource owner, always tie the role to a specific resource, a specific application, and a specific policy. Phrasing it as "Lan authorizes MeetingPlanner to read her personal calendar within the approved scope" is clearer and more verifiable than "the application has Lan's permissions".
