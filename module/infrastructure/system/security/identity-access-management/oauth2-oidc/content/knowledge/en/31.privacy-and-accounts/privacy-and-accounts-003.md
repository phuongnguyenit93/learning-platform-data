# Transparent Consent and Data Usage Purposes

## 1. Objectives and scope

This lesson belongs to the module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and covers authorization codes, PKCE, scopes, access tokens, ID tokens, token validation, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This lesson focuses on explaining and requesting transparent consent when an application wants to access data or perform actions on a user's behalf. Users need to understand which application is requesting permissions, what types of data it wants to access, for what purpose, within what scope, and how permissions can be withdrawn.

In OAuth 2.0, an authorization server may require the user to approve a client accessing resources with specific scopes. In OIDC, scopes can also request identity claim groups such as `profile` or `email`. However, a user approving scopes in a protocol flow does not automatically establish that every data processing activity has an appropriate lawful basis. Protocol consent, technical access permissions, and lawful bases for processing personal data are related but distinct concepts.

After this lesson, learners will be able to:

- Distinguish OAuth authorization consent from privacy consent / lawful basis for data processing.
- Design permission screens that clearly state the client, data, purpose, scope, and duration.
- Map technical scopes to user-friendly descriptions.
- Apply principles of data minimization and purpose limitation.
- Understand the role of OIDC scopes such as `openid`, `profile`, `email`, and `offline_access`.
- Distinguish interactive consent requests using `prompt=consent` and `prompt=none`.
- Store consent evidence with version, source, and timestamp.
- Handle purpose changes, scope expansion, expiration, and consent withdrawal.
- Coordinate consent withdrawal with authorization grants, token revocation, and session invalidation.
- Design auditing and connected-applications management pages.

The scope covers general protocols and security architecture for web apps, SPAs, BFFs, mobile apps, APIs, and services. Specific legal requirements depend on jurisdiction, data type, organizational role, and processing purpose; this lesson provides technical and design principles and does not replace legal evaluation. No Java-, Spring-, or Spring Security-specific guidance is used.

## 2. Three layers to distinguish

An OAuth/OIDC screen may display an "Allow" button, but that decision should not be interpreted as blanket approval for everything an application might do with the data.

| Layer | Question | Example |
|---|---|---|
| OAuth authorization | Which resources can the client call, and with which permissions? | The calendar app is granted calendar.read |
| OIDC authentication/claims | Who is the authenticated user, and which information groups does the client request? | The client requests openid and email |
| Privacy/data processing | Which data does the organization process, for what purpose, under which legal basis, and for how long? | Using the email address to send calendar notifications per the user's choice |

OAuth authorization consent is part of the access delegation workflow. The authorization server may display a consent UI, store selections, or apply established trust policies. The outcome is typically reflected in an authorization grant and tokens with appropriate scopes/audiences.

Privacy consent is one type of lawful basis that may be used for processing personal data, depending on applicable law. When an organization relies on consent as a lawful basis, that consent must meet corresponding legal conditions, typically including being informed, freely given, specific, and withdrawable. An organization may rely on other lawful bases besides consent; consent should not be requested mechanically for every activity.

Therefore:

- A granted OAuth scope does not by itself prove the user validly consented to every data processing purpose.
- A displayed privacy notice does not by itself prove the user took an affirmative action of consent.
- Clicking "Allow" once should not serve as perpetual approval for new purposes or new data categories.
- A valid access token only represents technical permissions under the token and policy; it does not replace transparency, purpose limitation, and data protection obligations.

## 3. Where does consent operate in OAuth 2.0?

OAuth 2.0 separates roles:

- Resource Owner: typically the user who owns the data.
- Client: the application wanting to access resources.
- Authorization Server: authenticates the client/user, enforces policy, and issues tokens.
- Resource Server: the API protecting data or functionality.

When a client requests access, the authorization server evaluates the request against client registration, user, scope, resource, stored consent, and policy. Depending on the system, the user may be prompted to approve, an administrator may pre-grant permissions, or the authorization server may apply first-party/trusted-client policies.

OAuth 2.0 does not prescribe a single consent UI for all products. However, if a UI is used to obtain a user's decision, it must accurately describe the permissions the authorization server will grant. Never display an explanation that is broader or narrower than the actual permissions.

Example:

1. The "Team Calendar" application requests `calendar.read` to display the user's calendar.
2. The authorization server identifies the client, resource, and scope.
3. The consent screen explains that the application will read calendar events to display the team calendar.
4. The user approves or denies.
5. The authorization server issues or withholds the grant according to the decision and policy.
6. The resource server allows only operations matching the token and the user's permissions.

Consent does not replace authorization at the resource server. Even after a client is granted a scope, the API must still verify the specific object, tenant, account status, and business permissions.

## 4. Scopes are technical permissions, not purpose explanations

A scope is a permission identifier string understood jointly by the authorization server and resource server. OAuth does not define a universal business meaning for every scope. For instance, `calendar.read` may carry different meanings between two providers.

Examples:

| Technical scope | Possible UI explanation |
|---|---|
| calendar.read | View your calendar events |
| calendar.write | Create or update calendar events |
| contacts.read | View contact information |
| files.read | Read authorized files |
| profile | Read certain basic profile details per OIDC/provider |
| email | Read email address and verification status if provided |

Do not show raw scope names as the sole explanation. Users rarely know what `calendar.read` or `offline_access` means. The UI should translate scopes into specific actions and data categories, without promising things the scope does not guarantee.

Scopes also do not define the entire processing purpose. For example, `calendar.read` might serve displaying a calendar, suggesting meeting times, or analyzing activity. If the purpose changes significantly, the organization must re-evaluate notices, lawful basis, consent, and access rights.

### 4.1. Scopes and resources/audiences

A scope should be bound to a specific resource or API. An `orders.read` scope for an Orders API should not be interpreted as permission to read all data across the system.

When multiple resource servers exist:

- Clearly identify target APIs and audiences.
- Explain the scope of data belonging to that API.
- Do not bundle unrelated permissions into one broad scope.
- Avoid issuing tokens usable across every API if the client only needs one resource.
- Resource servers verify scopes alongside audience and business authorization.

The consent UI should group permissions by resource or feature so users see where the application is requesting access.

## 5. Data usage purposes must be specific

A good purpose statement describes the action the application will perform and the benefit the user receives. "Improve our services", "personalize experience", or "system operations" are usually too vague on their own.

Phrasing examples:

- Clearer: "Read calendar events to find free slots and suggest meeting times."
- Too vague: "Access data to enhance your experience."
- Clearer: "Read your email address to send notifications about team calendar invitations."
- Too vague: "Use account information for related activities."

Each purpose should be linked to:

1. Categories of data processed.
2. Intended actions or operations.
3. Responsible client or entity.
4. Corresponding resource/API and technical scopes.
5. Categories of recipients if data is shared.
6. Retention period or deletion criteria.
7. How users can change choices or withdraw consent where applicable.

Do not use a catch-all purpose to justify collecting unrelated data.

## 6. Principle of data minimization

Data minimization requires collecting and processing only the data necessary for the defined purpose. In OAuth/OIDC design, this is reflected in requesting the smallest scopes, limiting audiences, reducing claims, and avoiding UserInfo calls if the application does not need them.

Calendar app example:

- If you only need to know the user is authenticated, the `openid` scope may suffice for OIDC authentication.
- If displaying a name is needed, consider `profile` and use only the claims genuinely required.
- If sending notifications is needed, `email` may be needed; do not request the entire `profile` or `contacts` because of that.
- If access is not needed while the user is absent, do not request `offline_access`.

Avoid asking for "all data", "full access", or broad read/write permissions purely for implementation convenience. Broad permissions increase the impact when a client is compromised, a token leaks, or data is misused.

### 6.1. Do not infer permissions from claims

An ID token or UserInfo response may contain identifying information according to scopes and policy. The presence of a claim does not grant the application permission to use it for any arbitrary purpose.

For example, having an email in an ID token does not automatically allow sending promotional messages. Processing that email must be evaluated against the stated purpose, notice, and applicable legal basis.

### 6.2. Minimal claims

OIDC Core defines standard scopes:

| Scope | Associated claim group |
|---|---|
| openid | Requires OIDC; establishes this as an OIDC authentication request |
| profile | Profile claims such as name, family_name, given_name, picture, locale, and related claims |
| email | email and email_verified |
| address | address |
| phone | phone_number and phone_number_verified |

The provider does not necessarily return every claim in every situation. Claims may appear in the ID token or be returned via UserInfo depending on policy and request. Clients must safely handle missing claims rather than requesting broader scopes just to avoid handling absent values.

## 7. OIDC scopes and consent

OIDC requires the `openid` scope in authentication requests. Other standard scopes can request groups of user claims.

### 7.1. openid

`openid` identifies the request as an OIDC authentication request. It enables the client to receive an ID token under the flow used. It is not permission to read the entire profile, nor is it a general privacy consent.

### 7.2. profile, email, address, and phone

These scopes request their corresponding claim groups. The consent UI should clearly state what types of information may be shared. If an application only needs an email to send notifications, it should not request `address` and `phone`.

### 7.3. offline_access

`offline_access` requests permission to receive a refresh token so the client can obtain new access tokens when the user is not present. This permission has longer-lasting impact than a short-lived access token.

Therefore, the UI should explain:

- The application can continue accessing resources within granted scopes when the user does not have the app open.
- Which data/resources can be accessed.
- How to disconnect or revoke permission.
- What happens to data previously downloaded by the application.

Per OIDC Core, requesting `offline_access` is tied to consent requirements and OP conditions; specific handling also depends on OP policy and configuration. Do not assume every provider always issues a refresh token solely because this scope is present.

## 8. Designing a transparent consent screen

A consent screen should help users quickly answer:

- Which application is requesting access?
- Who publishes or operates that application?
- Which data does the application want to access?
- What is the purpose of use?
- Do the permissions allow reading, creating, modifying, or deleting?
- Which resources do the permissions apply to?
- How long do permissions last, or are they maintained via refresh tokens?
- Where can the user deny or change their choices?

Reference layout:

    Application: Team Calendar
    Publisher: Example Collaboration

    The application would like to:
      [x] View your calendar events
          To suggest suitable meeting times.
      [ ] Create and update events
          Enable only if you want the app to schedule on your behalf.

    Access when you are not using the app:
      Not requested

    You can disconnect the app under
    Settings > Connected Apps.

    [Deny] [Allow]

This is an illustrative example. Whether permissions can be selected individually or must be approved as a bundle depends on authorization server policy, specifications, and design. Never show checkboxes that appear optional if the server actually grants all scopes or rejects the entire request.

### 8.1. Identifying the client

Display the client name and publisher from controlled registration metadata. Do not allow a client to submit an arbitrary brand name or logo and display it as a verified application.

If the client is a third party, provide enough information for users to distinguish it from official services. Do not use lookalike names or confusing icons.

### 8.2. Describing data in user language

Avoid standalone technical strings such as `contacts.read`, `user.profile`, or `offline_access`. Explain the data and actions:

- "View your profile name and photo."
- "Read your contacts to select invitation recipients."
- "Continue syncing your calendar when you do not have the app open."

Descriptions must match actual permissions. Never write "view only" if the scope allows modifications.

### 8.3. Denial must be a real choice

Do not hide the deny button, make it significantly harder to find, or use coercive wording. Do not pre-select optional permissions when that choice is unnecessary.

If a scope is mandatory to deliver a feature requested by the user, explain why. If core functionality can work with fewer permissions, allow the user to proceed with a narrower scope when the architecture supports it.

## 9. Granular consent and permission groups

Granular consent lets users decide per permission group or purpose instead of an all-or-nothing choice. It improves transparency, but is only meaningful if the choices are actually enforced.

Example:

| Group | Permission | Purpose | Can be declined separately? |
|---|---|---|---|
| Calendar | calendar.read | Suggest meeting times | Yes, if other features still work |
| Calendar | calendar.write | Create events on user's behalf | Optional depending on feature |
| Profile | profile | Display name/photo | Yes, if unnecessary |
| Notifications | email | Send notifications via email | May have alternative channel |

Not every authorization server supports partial consent or dropping some scopes and continuing. If the server only grants the entire request, the UI must not pretend to let users toggle individual permissions.

When granular consent is supported:

- Record each decision by scope or purpose as appropriate.
- Issue tokens containing only approved permissions.
- Do not reuse an approval choice for a different purpose.
- When a client requests additional permissions, re-prompt only for the new ones if policy permits.
- Never silently expand an existing grant.

## 10. OIDC prompt and requesting consent

OIDC defines the `prompt` parameter so clients can ask the OP to apply a specific interaction mode.

### 10.1. prompt=consent

`prompt=consent` asks the OP to display the consent step, even if the user previously approved according to OP-stored state. It can be used when the client needs the user to review permissions or when policy requires reconfirmation.

Example:

    GET /authorize?
      response_type=code
      &scope=openid%20profile%20email
      &client_id=calendar-client
      &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
      &state=RANDOM_STATE
      &nonce=RANDOM_NONCE
      &prompt=consent

The OP handles this per OIDC Core and policy. A client cannot use `prompt=consent` to force the OP to grant permissions; the user can still deny and the OP still enforces its controls.

### 10.2. prompt=none

`prompt=none` asks the OP not to display any interactive UI. If sign-in, account selection, or consent is required and cannot be completed silently, the OP returns an appropriate error such as `login_required`, `consent_required`, or `interaction_required`.

The client must handle these errors by initiating an appropriate interactive flow. Never ignore errors or assume the user has approved.

### 10.3. prompt is not proof of consent

Sending `prompt=consent` is only a request to display consent; it does not prove the user approved. Evidence must come from the authorization server result and a trustworthy consent record.

Similarly, `prompt=none` does not mean consent already exists. The OP may return `consent_required` if interaction is needed.

## 11. When must consent be re-asked?

Do not re-prompt on every sign-in if nothing significant has changed and policy allows remembering consent. Asking too often causes fatigue and trains users to click approve habitually.

Situations that may require re-evaluation:

- The client requests new scopes or stronger permissions.
- A new audience/resource is added.
- The data usage purpose changes significantly.
- Duration or access type changes, such as switching to offline access.
- Policies, publisher details, or data recipients change.
- Prior consent expires or is revoked.
- Legal requirements or organizational policy require reconfirmation.

The authorization server decides whether a consent UI is needed based on existing grants and policy. The application processing data must separately evaluate whether the change requires a new notice or new lawful basis.

Never use past consent to infer permission for scopes never approved.

## 12. Storing consent evidence

A consent record needs enough information to explain who decided, for which client, for which data/purposes, under which information version, and at what time.

Conceptual record:

    consent_record:
      consent_id
      subject_reference
      client_id
      issuer
      resource_or_audience
      granted_scopes
      purpose_ids
      data_categories
      notice_version
      consent_ui_version
      decision
      captured_at
      expires_at
      withdrawn_at
      source
      policy_version

These fields are design suggestions, not a mandatory OAuth schema. Choose subject identifiers and storage consistent with privacy policy, retention, and internal access control.

### 12.1. Records must accurately reflect the decision

Store:

- Verified user or subject reference.
- Client ID and issuer.
- Approved resource/audience.
- Scopes actually granted.
- Explained purposes and data categories.
- Notice/consent UI version.
- Timestamp, source, and decision outcome.
- Current status and withdrawal details if applicable.

Do not store just a boolean `consent=true` if the system needs to distinguish clients, resources, scopes, purposes, or versions.

### 12.2. Do not store credentials in consent records

Never store access tokens, refresh tokens, authorization codes, session cookies, or client secrets in consent records. If linking to a grant/token family is needed, use an internal identifier or non-credential reference.

Consent records may contain personal data and must be protected with access control, encryption, retention policies, and auditing. Not all operations staff need to view every user's consent details.

## 13. Scope and purpose changes

When a client requests additional scopes, the authorization server must evaluate the new permissions. For example, an app that previously had `contacts.read` now requests `contacts.write` to edit contacts.

Good workflow:

1. Identify the new feature and why permissions are needed.
2. Identify the related data, operations, and resources.
3. Update purpose descriptions and permission notices.
4. Request the new scopes via an authorization request.
5. Display consent for the new permissions when required by policy.
6. Issue tokens matching the scopes actually approved.
7. Store the new consent/grant version and audit the change.

Do not request all old scopes plus all new scopes if only one feature needs supplemental permissions. You may construct an authorization request with appropriate scopes per grant and policy, while ensuring you do not accidentally drop or over-expand existing permissions.

If the processing purpose changes while technical scopes remain unchanged, notice obligations and lawful basis must still be evaluated. Scopes do not fully describe all data processing activities.

## 14. Consent withdrawal and permission revocation

Users need an easy-to-find way to disconnect apps or withdraw choices when consent is the applicable basis. The system must identify which states need updating:

- Consent record.
- Authorization grant at the authorization server.
- Refresh tokens and token families.
- Currently valid access tokens.
- RP session or application session.
- Data previously downloaded by the client.
- Data copies or downstream recipients under data processing workflows.

Withdrawing consent for a data processing purpose does not automatically delete all data copies at the client. The organization needs separate processes to halt processing, delete, or retain data according to applicable bases and obligations.

### 14.1. Token revocation

OAuth Token Revocation (RFC 7009) provides an endpoint for clients to ask the authorization server to revoke tokens. Clients can submit refresh tokens or access tokens if the server supports revoking that token type.

When a user disconnects:

1. Mark the consent/grant invalid per policy.
2. Revoke related refresh tokens or token families.
3. Revoke access tokens if supported by the server and necessary.
4. Invalidate the application session if that session relies on the withdrawn permissions.
5. Halt background jobs and sync schedules using that grant.
6. Record an audit event without tokens.

### 14.2. Revocation does not necessarily take immediate effect across all APIs

If an access token is a self-contained JWT and resource servers only check the signature and `exp`, an already issued token may continue to be accepted until expiration. Revoking a refresh token prevents issuing new tokens, but does not automatically make existing JWT access tokens disappear from every resource server instantly.

To shrink this window, the system can:

- Use short-lived access tokens.
- Use opaque tokens with introspection and appropriate cache TTLs.
- Use a denylist or synchronized revocation state if required by architecture.
- Invalidate sessions at the API/BFF.
- Check authorization grants or entitlements on sensitive operations.

The UI must not claim "all access has stopped immediately" if the system lacks mechanisms guaranteeing that. Explain the actual status and remaining validity window when appropriate.

## 15. Connected applications management page

Users should have a place to view and manage authorized clients. This page can show:

- Application name and publisher.
- Most recent connection date or grant date.
- Resources/APIs the application can access.
- Approved data categories and scopes.
- Disclosed usage purposes.
- Offline/refresh access status if applicable.
- Option to disconnect or revoke permissions.

Example:

| Application | Current permissions | Status |
|---|---|---|
| Team Calendar | View calendar events | Connected |
| Photo App | View selected photos | Connected |
| Reporting Tool | Read reports, no edit permissions | Connected |

Do not display raw tokens or session IDs on this page. If the user chooses to disconnect, clearly confirm which client will lose access and perform server-side revocation.

## 16. Admin consent and enterprise applications

In organizational environments, administrators can grant permissions to a client on behalf of users or a tenant per policy. This is commonly called admin consent.

Admin consent requires:

- Identifying the tenant and scope of affected users.
- Displaying the permissions requested by the app and their sensitivity level.
- Distinguishing delegated permissions on behalf of users from application permissions running under app identity.
- Verifying publisher/client registration and approval workflows.
- Auditing approver, timestamp, scopes, resources, and policy version.
- Having revocation and periodic review procedures.

Admin consent does not mean every user has freely given privacy consent for all purposes. Organizations must still determine roles, lawful bases, notices, and data subject rights under applicable regulations.

### 16.1. Delegated permissions and application permissions

Delegated permissions allow a client to call APIs on behalf of a signed-in user; effective permissions usually depend on both the user's permissions and granted scopes.

Application permissions allow a workload to call APIs using the application's identity, with no user signed in per request. These have broad impact and typically require administrator approval.

Consent UIs and permission governance must reflect this difference. Never describe an application permission as if an individual user were granting permission for an action in their own session.

## 17. Service-to-service and user consent

Client Credentials typically involve no end user at token issuance time. Therefore, there is no OAuth end-user consent screen on every token acquisition.

That does not mean a workload is allowed to process arbitrary data. Workload permissions must be governed via client registration, workload identity, governance, contracts, policies, and relevant data processing bases.

For services calling APIs on behalf of a user, preserve subject/actor context and apply appropriate delegated authorization. Do not switch to broad application permissions just to avoid implementing consent or delegation.

## 18. Privacy notices and consent

A privacy notice explains how an organization processes data. Consent is an affirmative choice when consent serves as the lawful basis or when the protocol requires user approval. Both components can appear together, but they are not identical.

Information should be easy to find and understand:

- Entity responsible for data processing.
- Data categories and collection sources.
- Processing purposes.
- Recipients or categories of recipients if applicable.
- Retention period or criteria used to determine it.
- User rights and how to exercise them.
- How to withdraw consent if applicable.
- Practical consequences of refusing or withdrawing.

Do not use a link to a long privacy notice to replace a concise description right on the consent screen. The screen should summarize the decision being asked; the notice supplies additional detail.

## 19. Dark patterns and consent fatigue

Dark patterns are interface designs that mislead or pressure users into making choices favoring the provider. Examples include:

- Highlighting "Allow" while hiding "Deny".
- Using fear-inducing wording or implying the account will be locked if an optional permission is declined.
- Pre-checking unnecessary permissions.
- Bundling unrelated purposes into a single approval.
- Making withdrawal significantly harder than granting permission.
- Re-prompting so often that users approve out of habit.

Good design:

- Presents two clear, balanced choices.
- Requests permissions only when the user initiates a feature needing them.
- States concrete reasons and related benefits.
- Allows declining optional permissions.
- Re-prompts only when permissions/purposes change or policy requires it.
- Provides an easily accessible management and revocation page.

Consent fatigue degrades decision quality. Asking less frequently, at the right moment, and with accurate explanations is usually better than showing a lengthy screen on every use.

## 20. Auditing, logging, and protecting consent evidence

Audits must prove decisions and state changes without exposing credentials.

An audit event can record:

- Subject reference or pseudonymized identifier.
- Client ID, issuer, and tenant.
- Resource/audience and scopes.
- Purpose ID and notice version.
- Decision: grant/deny/withdraw.
- Timestamp and interaction source.
- Consent ID or authorization grant reference.
- Revocation result and synchronization status.

Do not log:

- Raw access tokens or refresh tokens.
- Authorization codes or PKCE verifiers.
- Session cookies, session IDs, or client secrets.
- Full UserInfo payloads unless required for auditing.

Audit records require integrity protection, access control, retention, and retrieval workflows. Logging only "user clicked allow" without storing client/scope/purpose/version may be insufficient to account for granted permissions.

## 21. End-to-end example

Suppose a user connects the "Team Calendar" application to an OIDC account.

1. The application requests `openid` and `calendar.read` scopes.
2. The authorization server verifies the client, redirect URI, `state`, PKCE, and policy.
3. The consent screen shows that "Team Calendar" wants to view events to suggest meeting times.
4. The user approves.
5. The authorization server stores the grant per client, subject, resource, and scope, and issues an authorization code.
6. The client exchanges the code for tokens; the tokens have the appropriate audience and granted scopes.
7. Team Calendar calls the Calendar API; the API verifies the token and per-event access rights.
8. The user opens their account page and chooses to disconnect Team Calendar.
9. The authorization server invalidates the grant/consent per policy, revokes refresh tokens, and emits a revocation signal.
10. Team Calendar stops syncing; the API enforces revocation state or waits for short-lived access tokens to expire per design.
11. Copied data is handled according to retention/deletion policies and applicable obligations.

This flow shows that consent UI, token issuance, API authorization, and data lifecycle are coordinated parts. No single step replaces all the others.

## 22. Common implementation mistakes

| Mistake | Risk | Fix |
|---|---|---|
| Treating OAuth consent as privacy consent for all purposes | Failing to properly assess lawful bases and processing obligations | Separate authorization decisions from privacy/legal assessments |
| Displaying only raw scopes | Users do not understand permissions | Use specific action and data descriptions |
| Requesting overly broad scopes | Amplified impact if tokens/clients are compromised | Least privilege and granular scopes |
| Using vague purposes | Users do not understand how data is used | State concrete purposes linked to data categories |
| Requesting offline_access by default | Unnecessarily maintaining access while user is absent | Request only with a clear feature and separate explanation |
| Showing optional checkboxes while server grants everything | UI fails to reflect actual decision | Show only choices that are supported and enforced |
| Not storing notice/consent versions | Unknown what content the user saw | Store `notice_version` and `consent_ui_version` |
| Storing only `consent=true` | Unknown which client/scope/purpose was approved | Store scoped, timestamped records |
| Adding new scopes without re-evaluation | Unexpected permission expansion | Assess scopes, purposes, and prompt new consent |
| Withdrawing consent without revoking grants/tokens | Client continues calling APIs | Coordinate consent status, grant revocation, token revocation, and API policy |
| Claiming immediate JWT revocation | APIs may accept JWTs until `exp` | Use short lifetimes, introspection, or revocation state |
| No connected-apps management page | Users struggle to inspect and revoke access | Provide connected-apps management |
| Conflating admin consent with user consent | Confusing approver and impact scope | Clearly state delegated/application permissions and tenant scope |
| Logging full token responses | Credential and data leakage | Redact tokens and store audit references |

## 23. Consent design checklist

- [ ] Distinguish OAuth authorization consent from privacy consent / lawful basis for data processing.
- [ ] Clearly identify client, publisher, issuer, resource, and audience.
- [ ] Map each scope to understandable data and actions.
- [ ] Describe specific purposes; avoid overly generic phrases.
- [ ] Request only scopes needed for the current feature.
- [ ] Separate read, create, edit, delete, and offline access permissions.
- [ ] Use OIDC `openid` properly; request `profile`/`email`/`address`/`phone` only when needed.
- [ ] Explain `offline_access` and request it only when genuinely required.
- [ ] UI does not promise narrower access than the actual scopes.
- [ ] Deny and allow buttons are presented fairly.
- [ ] Granular consent is offered only when the server actually enforces partial grants.
- [ ] Establish a re-evaluation process when scopes, resources, or purposes change.
- [ ] Store consent records with subject/client/resource/scope/purpose/version/time/decision.
- [ ] Never store tokens, codes, cookies, or secrets in consent records.
- [ ] Provide a page to view and disconnect authorized apps.
- [ ] Withdrawal coordinates grant revocation, refresh/access tokens, sessions, and background jobs.
- [ ] Explain revocation timing limits if self-contained access tokens remain valid.
- [ ] Admin consent is distinguished from individual user decisions.
- [ ] Service-to-service permissions have separate governance policies.
- [ ] Audits have integrity, access control, retention, and redaction.

## 24. Practice exercises

1. An application requests `openid`, `profile`, `email`, and `contacts.read` but only uses email to send notifications. Propose minimal scopes and explain why.
2. Distinguish an OAuth decision granting `calendar.read` from privacy consent for analyzing daily lifestyle habits from calendar data.
3. Design a consent screen for an app that needs to read contacts to send invitations. State client, data, purpose, permissions, and the option to decline.
4. An application adds `offline_access` after the user already granted `calendar.read`. Identify what must be evaluated and what needs to be explained again.
5. A user withdraws consent while a JWT access token still has 10 minutes left before expiration. Describe measures to reduce the access window and how to inform the user accurately.
6. An enterprise grants admin consent for an application permission to read all files in a tenant. List necessary governance controls and audits.
7. Design a versioned consent record demonstrating the user approved specific scopes and purposes without storing tokens.
8. A consent UI hides its deny button in a secondary link. Analyze why this undermines voluntariness and how to fix it.

## 25. Key terms to remember

| Term | Meaning |
|---|---|
| OAuth authorization consent | Decision allowing a client to access resources per scope/policy |
| Privacy consent | Consent that may serve as a lawful basis for processing personal data under applicable law |
| Legal basis | Lawful basis for a data processing activity |
| Scope | Technical permission identifier in OAuth |
| Purpose limitation | Restricting data processing to defined purposes |
| Data minimization | Processing only necessary data |
| Granular consent | Allowing decisions per permission group/purpose |
| offline_access | OIDC scope requesting offline access/refresh tokens per policy |
| prompt=consent | Requests the OP to display the consent step |
| prompt=none | Requests the OP not to display interactive UI |
| Consent record | Record of a consent decision and relevant context |
| Withdrawal | Withdrawing previously given consent or choices |
| Token revocation | Revoking tokens via authorization server mechanisms |
| Admin consent | Permission grant decision at the administrative/organizational level |
| Delegated permission | Permission a client exercises on behalf of a user |
| Application permission | Permission a workload exercises using the application's identity |
| Consent fatigue | Fatigue caused by being prompted for approval too frequently |
| Dark pattern | Misleading or pressuring UI design steering users toward choices favored by the provider |

Transparent consent must accurately connect technical permissions to the data and usage purposes. OAuth/OIDC helps express the client, scope, resource, and grant; it does not automatically determine the lawful basis for all data processing activities. Request minimal permissions, explain in user language, store versioned evidence, and provide an easy-to-find withdrawal path. When permissions are withdrawn, coordinate grants, tokens, sessions, background tasks, and data lifecycles, while honestly describing the system's revocation timing limits.
