# Single Logout

**Single Logout (SLO)** in SAML is a mechanism for coordinating the termination of sessions belonging to the same federated sign-in relationship. When a user signs out at an application or at the Identity Provider (IdP), participating parties exchange messages to terminate related sessions, rather than each application retaining an independent session unknown to the user.

For example, Mai signs in through the company IdP and opens both the HR portal and the time-tracking app. In the browser, there is an IdP session and separate sessions at each application. If the HR portal only deletes its own session, Mai can still use the time-tracking app. Reopening the HR portal while the IdP session remains valid may also sign Mai back in without entering a password.

In an IAM platform, SLO helps manage session termination across systems. However, its scope covers participating sessions in the federation flow that can be identified and processed; it does not automatically include every device, every application, or every type of user credential.

## 1. Identifying where the user is signing out from

Before designing a "Sign out" button, clarify the outcome the application commits to:

| Action | Outcome to understand accurately |
|---|---|
| Local sign-out at an SP | Ends that application's session within the chosen scope |
| Ending session at IdP | Ends the session managed by the IdP; existing SP sessions must be handled separately or via SLO |
| SAML Single Logout | Coordinates terminating related sessions across federation participants |
| "Sign out of all devices" | Broader session management function; must be supported by the system with clearly defined scope |
| Disabling account | Blocks account usage per policy; should not assume all existing sessions have been immediately revoked |

In Mai's example, the product might offer two options: sign out of the HR portal or sign out of federated applications in the current session. Labels and messages must reflect the actual behavior of the implementation.

Deleting cookies in the browser must also accompany invalidating the appropriate session state on the server. If the session record remains accepted, merely making the current cookie disappear is insufficient to ensure a copy of the session identifier cannot continue to be used.

## 2. Protocol participants

In the typical case, the IdP acts as the **session authority**, while Service Providers (SPs) are **session participants**. SLO uses `LogoutRequest` and `LogoutResponse`; the IdP coordinates sending requests to relevant parties. The flow can be initiated at an SP or at the IdP. Corresponding endpoints are described by `SingleLogoutService`, with a binding supported by both sides. Profile rules are in [OASIS SAML Profiles, Section 4.4](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

The following values help implementations identify the right message and session:

- **Issuer:** the entity issuing the message, which must be matched against a trusted partner.
- **NameID and its context:** the subject identifier across parties; value, format, and related qualifiers must be handled properly.
- **SessionIndex:** links the request to the corresponding SAML authentication session.
- **ID and InResponseTo:** correlate a response with a pending request.
- **IssueInstant, NotOnOrAfter when present:** provide timing information for processing per protocol and policy.

The SP should not look up who to sign out solely by an email sent by the browser. When creating a session after a successful SAML sign-in, the SP needs to retain sufficient information linking to the verified partner and authentication session.

An illustrative data model for the HR portal might be:

```text
IdP partner + NameID with context + SessionIndex
    -> set of corresponding local session identifiers
```

This is a design model, not a storage format mandated by SAML. It shows that SessionIndex is not the application's cookie, and should not be processed as a global identifier independent of Issuer and subject.

## 3. SP-initiated flow

Suppose Mai chooses federated sign-out from the HR portal. The diagram below illustrates the case where both the HR portal and the time-tracking app support SLO:

```mermaid
sequenceDiagram
    participant U as Mai's browser
    participant HR as HR Portal (SP)
    participant I as Corporate IdP
    participant T as Time-tracking (SP)
    U->>HR: Choose federated sign-out
    HR->>HR: End local session, retain logout transaction context
    HR->>I: LogoutRequest R1
    I->>I: Identify related sessions and participants
    I->>T: LogoutRequest R2
    T->>T: Verify request and invalidate matching sessions
    T-->>I: LogoutResponse for R2
    I->>I: End IdP session per requested scope
    I-->>HR: LogoutResponse for R1
    HR-->>U: Display verified result
```

Arrows between systems represent protocol exchanges. Depending on the binding, messages may traverse the browser or server-to-server connections; the diagram does not prescribe that every arrow is a direct HTTP call.

R1 and R2 are two distinct requests. The IdP uses the session information corresponding to the time-tracking app when issuing R2; it does not forward the exact identifier meant for the HR portal to every SP. This requires special attention when SPs receive different NameIDs for the same person.

Retaining logout transaction context also differs from keeping an active application session. The HR portal can invalidate the business-usage session while still storing the request ID, expected partner, and response timeout to complete the protocol.

If SLO starts from the IdP interface, the IdP determines the scope to terminate and initiates exchanges with relevant SPs. When no SP sent an initial request, there is no final step returning a response to an initiating SP as in the diagram above.

## 4. SessionIndex determines session scope

A user may hold multiple sessions at the same application, such as one on a laptop and one on a phone. The design must distinguish ending one federated authentication session from ending all sessions of the account.

Per the SLO profile and clarification E38, when an SP is the requester acting as a session participant, the request must contain at least one `SessionIndex`. The session authority may omit these elements when requesting termination of all applicable sessions of the subject. See [OASIS SAML Errata 05, E38](https://docs.oasis-open.org/security/saml/v2.0/errata05/os/saml-v2.0-errata05-os.html).

Therefore, do not deduce from `SessionIndex` being an optional element in the schema that an SP can arbitrarily omit it in every flow. The schema describes general structure; the profile adds requirements for the usage context.

For Mai's example, the implementation team must answer:

1. Which HR portal sessions are linked to the SessionIndex received at sign-in?
2. If multiple local sessions share that context, which sessions does the request apply to?
3. Within what subject and partner scope is a request from the IdP without a SessionIndex processed?
4. Do sessions on other devices actually fall within the identified scope?

Do not replace the SAML identifier with the internal account ID and delete all sessions of the account while ignoring the constraints above. Conversely, do not delete only the session tied to the current cookie if a valid request targets multiple linked sessions.

## 5. Example of reading a LogoutRequest

The self-authored XML below illustrates a request sent from the HR portal to the IdP:

```xml
<samlp:LogoutRequest
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_logout_hr_example_001"
    Version="2.0"
    IssueInstant="2026-11-26T08:00:00Z"
    Destination="https://login.example.com/saml/slo"
    NotOnOrAfter="2026-11-26T08:02:00Z"
    Reason="urn:oasis:names:tc:SAML:2.0:logout:user">
  <saml:Issuer>https://hr.example.com/saml/sp</saml:Issuer>
  <saml:NameID
      Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent"
      NameQualifier="https://login.example.com/saml/idp"
      SPNameQualifier="https://hr.example.com/saml/sp">mai-opaque-7f2</saml:NameID>
  <samlp:SessionIndex>session-hr-example-42</samlp:SessionIndex>
</samlp:LogoutRequest>
```

Addresses, identifiers, and timestamps above are illustrative data only. Real systems must generate new IDs per transaction and use current timestamps per policy; never reuse sample messages verbatim.

The example does not yet show signatures or binding packaging. For HTTP-Redirect, the binding signature covers query parameters according to binding rules; for HTTP-POST, Base64-encoded XML cannot be treated as integrity protection. Implementation requires a SAML library that properly handles signing and verification mechanisms, rather than manually concatenating strings and checking with one generic rule for all bindings.

The `Reason` attribute describes the reason; it does not prove the sender has authority to log out a session. The message must still be authenticated and matched against the appropriate session relationship.

## 6. Front-channel and back-channel

Two common transport methods have different operational characteristics:

| Transport | Example | Characteristics to account for |
|---|---|---|
| Front-channel | HTTP-Redirect or HTTP-POST via browser | Depends on the browser continuing the flow; can be interrupted if tabs close or navigation fails |
| Back-channel | SOAP server-to-server | Requires network connectivity and mutual authentication; recipient must locate sessions without relying on current browser cookies |

Binding options for SLO are presented in [OASIS SAML Technical Overview, Section 5.3](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html). Not every product or every connection already working with SSO supports the same SLO method.

In the HR portal deployment, the sign-in receiving endpoint and logout receiving endpoint must be distinguished. A valid ACS configuration does not automatically produce a valid `SingleLogoutService` configuration. Integration teams must verify bindings, request-receiving address, response-receiving address if different, and each party's capabilities.

Back-channel can invalidate server-side session state even while an old cookie remains in the browser. When the browser sends that cookie on the next request, the application must reject the invalidated session. If the application cluster runs multiple nodes, every node must observe the session termination via an appropriate storage or synchronization mechanism.

With front-channel, test across actually supported browsers and cookie configurations. Do not assume all redirect chains, POST forms, or iframe embeddings behave identically. Similarly, do not promise that back-channel can always replace an SP that only supports front-channel.

## 7. Verify messages before affecting sessions

SLO modifies access state, so it must be processed with a protocol library and appropriate trust policy. With POST or Redirect in this profile, messages must be signed; other bindings must provide corresponding authentication and integrity protection. This requirement is stated in [OASIS SAML Profiles, Sections 4.4.3–4.4.4](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

The HR portal development team should verify the following condition groups in library configuration and integration:

1. **Right partner:** Issuer belongs to a trusted connection; verification key comes from accepted config or metadata, not an arbitrary key inside the message.
2. **Right message and destination:** parser receives the expected message type; Destination when present and the processing endpoint are matched per protocol rules.
3. **Right session scope:** NameID, qualifiers, and SessionIndex are linked to the corresponding authentication session of that partner.
4. **Right transaction:** LogoutResponse is correlated to a pending request via InResponseTo and expected partner; do not take an arbitrary response to mark another transaction successful.
5. **Right timing:** apply message time conditions, allowed clock skew, and implementation wait limits.
6. **Anti-replay and safe idempotency:** manage processed IDs; duplicate requests must not cause out-of-scope effects or resurrect sessions.

RelayState should only carry controlled navigation state or an unpredictable reference to server-side stored state. Do not redirect to arbitrary URLs supplied by the sender. Internal UI endpoints allowing users to initiate logout also need appropriate protection against forged requests; do not disable all application CSRF protection just to make one SAML endpoint work.

XML parser controls such as disabling DTD and external entity resolution remain necessary. Parsing XML and finding the string "LogoutRequest" is not protocol verification.

## 8. Local success and PartialLogout

Because SLO traverses multiple systems, it may only complete partially. In SAML Core, a top-level status `Success` from the session authority reflects ending the session at the authority itself; when confirmation is not received from all involved parties, the response carries a second-level status `PartialLogout`. Therefore, the entire status structure must be read. See [OASIS SAML Core, Section 3.7.3.2](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

The self-authored status snippet below illustrates that case:

```xml
<samlp:Status xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol">
  <samlp:StatusCode Value="urn:oasis:names:tc:SAML:2.0:status:Success">
    <samlp:StatusCode Value="urn:oasis:names:tc:SAML:2.0:status:PartialLogout"/>
  </samlp:StatusCode>
</samlp:Status>
```

This is only a fragment of LogoutResponse, not a complete response that can be sent standalone.

Suppose the IdP ends Mai's session and the HR portal has ended its own session, but the time-tracking app lost connectivity. The UI can display: "You have signed out of the HR portal. Sign-out could not be confirmed for some federated applications." It should not display "Safely signed out of all applications" when evidence does not support that conclusion.

Timeouts can also produce indeterminate outcomes: the SP processed the request, yet the response never arrived. Operational logs must distinguish not yet sent, sent without confirmation, and error response received. Retry design must obey protocol and idempotency rules, never retrying infinitely or restoring sessions to mask errors.

## 9. State management and race conditions

Real applications have multiple tabs, concurrent requests, and may run on multiple nodes. A design for the HR portal must consider both business session state and SLO transaction state.

For example, after Mai clicks logout, a request to read payroll from an old tab may still be in flight on the network. Session invalidation must take effect on subsequent requests per the application's session-checking mechanism; switching the UI to a "Signed out" page cannot cancel tasks already accepted by the server earlier.

Another scenario is sign-in and logout messages arriving out of order. SAML Core has rules for applying logout to matching assertions arriving while the logout request remains valid. Libraries and state storage must handle this case. Do not simply treat "no session found currently" as a reason to discard all information from a valid request. See [OASIS SAML Core, Section 3.7.3.1](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

In storage design, a time-bounded session-termination marker, a set of processed IDs, and pending request context may be needed. These records must have bounded lifecycles and be protected like session-related data. They must not become a permanent block on all future legitimate authentications by Mai just because it is the same account.

When SLO times out or completes only partially, a local session that has ended must not be re-enabled automatically. A user wanting back in must go through creating a new session per the system's authentication policy.

## 10. Verifying behavior during integration

The following scenarios are verification suggestions for the company example, not proof that a specific product supports all features:

| Scenario | What to observe |
|---|---|
| Logout initiated at HR portal | Local session is invalidated and SLO transaction has context to correlate response |
| Logout initiated at IdP | Related SPs process requests from IdP without requiring the user to have open tabs at each SP |
| One SP does not respond | Result reflects incomplete status; already-ended sessions stay ended |
| NameID or SessionIndex outside partner context | Does not affect someone else's session or another environment by mistake |
| Invalid signature or untrusted Issuer | Message is not used to change session state |
| LogoutResponse with mismatched InResponseTo | Does not mark another request successful |
| Replaying an already-processed message | Produces no out-of-scope effects and does not reactivate sessions |
| Access from another node after logout | That node rejects the invalidated session identifier |
| Two devices with two separate sessions | Termination scope matches request and policy, not guesswork |
| Matching assertion arrives after logout request | Does not re-establish session contrary to active logout rules |

Investigation logs should include internal transaction ID, partner, timestamp, verification result, and status of each required leg. Do not write full assertions, session cookies, or personal identifiers into routine logs. If event correlation is needed, use internal references or protected values compliant with data policy.

## 11. Placing SLO in the access lifecycle

When Mai actively finishes work, SLO is an appropriate tool to coordinate closing managed federated sessions. When handling lost devices, offboarding, or suspected account compromise, the IAM team must also evaluate revoking sessions on other devices, disabling accounts, rotating credentials, and updating access rights according to incident scope.

An API token or session of an application not participating in SAML does not disappear automatically because an SLO transaction succeeded. Those access paths need separate revocation mechanisms or designed expirations. Similarly, SLO does not delete accounts, remove RBAC roles, or revoke all long-term user privileges.

The operational contract between IdP and SP should explicitly state which side supports SLO, which bindings are used, how sessions map, timeout limits, and how incomplete outcomes are reported. Once these are verified, the sign-out button reflects behavior that is explainable and auditable within the IAM system.
