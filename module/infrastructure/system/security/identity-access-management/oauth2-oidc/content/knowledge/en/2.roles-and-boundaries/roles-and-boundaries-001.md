# Resource owner and protected resources

In OAuth 2.0, an application often needs to access data or functionality under a user's control. For example, a calendar app wants to read events from a personal calendar; a photo management app wants to upload photos to storage; or a service needs to call another service's API. OAuth 2.0 describes how to grant limited access to an application without forcing the user to hand over their password to that application.

To understand the authorization flow, it is first necessary to distinguish **resource owner** (the entity authorized to grant access), **protected resource** (the resource being protected), **client** (the application requesting access), **authorization server** (the server issuing authorization), and **resource server** (the server hosting the resource). These are logical roles in the OAuth model; an implementation may combine multiple roles into a single product or separate them into multiple services.

## Who is the resource owner?

According to the OAuth 2.0 model, the resource owner is an entity capable of granting access to a protected resource. In user-facing applications, the resource owner is typically the end user. That person can allow an application to read a calendar, view a profile, or upload files on their behalf.

The resource owner does not always have to be an individual. Depending on the business model, the authority to grant access may belong to an organization, a service account, or another entity recognized by the system. What matters is clearly identifying who or which entity has the authority to allow access to the resource. The term "owner" in OAuth describes the authorization-granting role in the protocol; it does not by itself determine legal ownership of the data.

The resource owner is also not synonymous with the client. A user may own or control data, while the client is the software seeking to perform operations on that data. The client is only allowed to act within the granted scope and the policies of the resource server.

In flows involving a user, the user authenticates with the authorization server using a login mechanism supported by the system. Afterward, the user reviews and approves the access request if needed. The client should not collect or store the user's password to log in to the resource system itself. Authenticating the user and granting authorization to the client are two distinct responsibilities.

## What is a protected resource?

A protected resource is data or functionality that the system only permits access to when the request satisfies security conditions. A resource can be:

- Personal data such as profiles, contacts, calendars, and photos.
- Documents, records, or objects in an organization's workspace.
- API functionality such as reading reports, creating orders, updating configurations, or starting a job.
- Datasets or operations belonging to an internal service.

The resource server is the component that stores, serves, or controls access to those resources. For example, a Calendar API is a resource server; each calendar and event provided by the API is a protected resource. A single resource server can manage many resource types and many endpoints. Conversely, the same resource can be exposed through multiple APIs or interfaces, provided that all access paths enforce the corresponding protection policies.

Distinguishing these two concepts helps avoid confusion: **the resource is what needs to be protected; the resource server is the component that enforces protection and serves the resource**. The authorization server issues a token representing the granted permissions, while the resource server decides whether to accept the token for a specific request.

## Four roles in the OAuth 2.0 model

| Role | Primary responsibility | Example in a calendar app |
|---|---|---|
| Resource owner | Has authority to permit access to the resource | User who controls a personal calendar |
| Client | Requests permission and uses granted access to call the API | Calendar app on a mobile phone |
| Authorization server | Authenticates the user when needed, collects consent, and issues tokens | Identity and authorization service |
| Resource server | Receives requests, checks tokens and policies, then returns or denies the resource | Calendar API |

These roles have distinct responsibility boundaries:

- **The resource owner decides whether to authorize.** This decision may be constrained by organizational or system policies.
- **The client represents the application.** The client must declare its identity in the manner required by the system, request only the permissions it needs, and protect issued tokens.
- **The authorization server manages authorization grants.** This server identifies the client, processes authorization requests, applies consent policies, and issues tokens.
- **The resource server protects data and functionality.** This server checks the token, permission scope, target audience, and resource access rules before executing the operation.

The authorization server and resource server may be operated by the same provider, but the two roles still need to be separated in terms of responsibility. The fact that a token was successfully issued does not mean every API must accept that token.

## How does permission flow from the resource owner to the resource server?

In a user-involved authorization flow, the client redirects the user to the authorization server to request permission. The authorization server authenticates the user via its login mechanism, displays the request, and records the authorization decision. If the request is approved, the authorization server grants authorization credentials to the client. The client uses the corresponding access token to call the resource server.

```mermaid
sequenceDiagram
    actor RO as Resource owner
    participant C as Client
    participant AS as Authorization server
    participant RS as Resource server
    RO->>C: Requests to use feature
    C->>AS: Requests authorization
    AS->>RO: Authenticates and requests consent when needed
    RO->>AS: Approves requested permissions
    AS-->>C: Issues authorization code
    C->>AS: Exchanges code for token
    AS-->>C: Access token
    C->>RS: Calls API with access token
    RS->>RS: Validates token and resource policy
    RS-->>C: Returns data or denies
```

The diagram illustrates the roles and authorization relationships at a high level. In the modern Authorization Code flow, PKCE binds the authorization code exchange to the client that initiated the request. How redirects, token storage, and session protection work will differ across web, mobile, or service applications, but the boundary between client, authorization server, and resource server remains the same.

An access token is an access credential intended for the resource server. A token can represent permissions such as reading events or updating a profile. The resource server must validate the token according to the format and policy agreed upon with the authorization server. For JWT tokens, validation typically includes signature, issuer, audience, and expiration; for opaque tokens, the resource server may use an introspection mechanism. Even after that, the server must still check the scope and permissions on the specific requested resource.

## Scopes do not replace per-resource permissions

A scope describes a group of operations that a client is permitted to request, such as `calendar.events.read` or `files.upload`. The meaning and naming of scopes are defined by the API system. The authorization server may grant fewer permissions than the client requested, or reject the request based on policy. The resource server must enforce the granted scope; it must not treat the fact that a client sent a scope in the request as proof that the scope was approved.

Scopes are usually coarse-grained. A token with a scope to read calendar events does not automatically allow reading every user's calendar. The resource server still has to check permissions on the specific object, the relationship between the caller and the resource, the tenant or workspace, account status, and other business rules. For example, a token with permission to read events can still be rejected when the client requests events from a calendar that the user is not allowed to view.

Consent also needs to be understood properly. Consent is the decision to allow a client to perform a set of operations in the context shown to the user. Consent does not replace per-request authorization checks, does not guarantee that the resource will always exist, and does not disable the resource server's protection policies. The system may restrict or revoke permissions based on account changes, organizational policies, or security decisions.

## Example: a calendar app reading events

Suppose user An connects a third-party calendar app to their calendar account:

1. An is the resource owner because An has the authority to grant the app access to An's calendar.
2. The calendar app is the client. The app requests a read-only events scope because the current feature does not need to edit or delete data.
3. The authorization server authenticates An and records An's approval of the request according to consent policy.
4. The authorization server issues an access token to the client. The token is scoped to the client, resource server, lifetime, and granted permissions according to system configuration.
5. The client sends the access token to the Calendar API. The Calendar API validates the token, the read-events scope, and An's permissions on the requested calendar.
6. If all conditions are valid, the API returns the events that An is permitted to view. If the token is valid but the calendar belongs to someone else or lies outside An's access scope, the API must still deny it.

This example shows that access control is formed from multiple layers: the authorization granted to the client, the scope of the token, and the policy on the specific resource. None of those layers can be skipped simply because another layer succeeded.

## Security boundaries to maintain

- **Do not let the client decide permissions on behalf of the resource owner.** The client can request scopes, but the authorization server and grant policies decide which permissions are issued.
- **Do not let an access token go to the wrong recipient.** An access token is sent to the resource server matching the token's audience. An ID token in OpenID Connect provides authentication information to the client; it is not an access token for calling APIs.
- **Do not validate tokens only at a general level.** The resource server needs to check token validity, scope, and access permissions for the specific object. Skipping the final step can lead to direct object access vulnerabilities (IDOR/BOLA).
- **Do not grant broader scopes than the feature requires.** Least privilege reduces the impact if the client or token is exposed.
- **Do not assume every flow has an interactive user.** With client credentials, the client can act on its own behalf or under preconfigured service permissions; in that case, there is no interactive consent step from a human resource owner on each token issuance.
- **Do not treat authentication as authorization.** OpenID Connect adds an identity authentication layer on top of OAuth 2.0. Knowing that a user is logged in does not automatically prove that the user or client has permission to access a specific resource.

These principles apply to web applications, mobile applications, and service-to-service communication. Technologies or frameworks may provide supporting libraries, but the responsibility for protecting resources remains with the components performing the corresponding roles in the architecture.

## Self-check

1. An application wants to read a user's calendar. Who is the resource owner, who is the client, and which component protects the calendar events?
2. Why is an access token with a valid calendar-read scope still insufficient to allow reading every calendar in the system?
3. Once the authorization server has issued a token, what else must the resource server check before returning data?
4. In the client credentials flow, why should you not assume that an end user is directly approving each request?

If you can answer these questions, you have grasped the fundamental boundaries between the authorizing entity, the application requesting permission, and the component responsible for protecting resources in OAuth 2.0/OIDC.
