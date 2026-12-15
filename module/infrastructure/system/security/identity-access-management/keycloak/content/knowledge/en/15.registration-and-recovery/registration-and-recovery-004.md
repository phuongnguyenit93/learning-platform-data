# Action Token Lifespans and Handling Expired Links

A user selects **Forgot Password**, receives an email, and opens the link two hours later. The password reset page does not appear because the permission to perform the action has expired. This may be correct protective behavior by Keycloak, yet the system still needs to guide the user back into recovery clearly and safely.

Within the Registration and Recovery chapter of the Keycloak centralized identity management platform, this lesson focuses on the lifecycle of action links: email verification, password recovery, and administrator-sent action requests. The concepts apply to web apps, mobile apps, internal portals, and multi-tenant systems, independent of application programming language or framework.

## 1. What action capability does an action token grant?

An action token is a signed token used by Keycloak in certain action links. Whoever holds the link can initiate the workflow permitted by the token, provided all validation checks remain satisfied. Therefore, treat the link like a sensitive credential.

Example link with the secret value redacted:

```text
https://sso.example.org/realms/workforce/login-actions/action-token?key=<REDACTED>
```

Do not construct this URL manually in an application. Let Keycloak generate links matching the realm, hostname, and requested action.

| Component | Purpose | On expiration |
|---|---|---|
| Action token in email | Authorizes starting or continuing verification, recovery, or updates per token type | Link is no longer accepted per token lifespan |
| OIDC access token | Authorizes calling protected resources within granted scope | API rejects expired token |
| OIDC refresh token | Requests new tokens within session and policy limits | Client must handle via corresponding authentication flow |
| Authentication session | Holds temporary state of a login or action workflow | Workflow may need to restart |
| SSO session | Maintains user's logged-in state | User may need to re-authenticate |

Increasing the access token or SSO session lifespan is not the way to fix an expired password reset link. Likewise, never use an email action token as a bearer token to call business APIs.

Under Keycloak's action token processing model, accepting a token includes checking signature, timestamps, token type, user, client, and action-specific conditions; single-use behavior also depends on token type and handler. See the workflow description in [Server Developer Guide: Action Token SPI](https://www.keycloak.org/docs/26.2.5/server_development/index.html#_action_token_spi). This lesson uses that model for operations and workflow design, without requiring server-side extensions.

## 2. Lifespan starts at issuance time

An issued token carries a specific expiration timestamp. In the JWT model, the `exp` field represents expiration in Unix time, measured in seconds. It is not the number of minutes remaining when the user opens the email.

Visualize it as:

```text
T_expire = T_issue + lifespan
Remaining time when opening mail = T_expire - T_open
```

Illustrative configuration example, not Keycloak defaults:

```text
09:00:00  Keycloak issues token, lifespan = 900 seconds
09:00:05  SMTP accepts email
09:07:00  Email appears in mailbox
09:12:00  User opens link, about 3 minutes left to use token
09:15:00  Token reaches expiration
09:18:00  Reopening same link creates no extra time
```

Delayed email arrival does not automatically extend the token. Forwarding the message, copying the link, opening another browser, or refreshing the page does not change the signed expiration time inside the token.

If the lifespan policy is changed after an email has been sent, do not expect old tokens to adopt the new lifespan. Configuration changes mainly govern newly issued tokens; for tokens already in circulation, verify actual invalidation mechanisms instead of treating a config edit as revocation.

### Token expiration and form expiration are two distinct milestones

Distinguish two situations:

1. The user opens the link after the token expires: Keycloak rejects token processing based on time conditions.
2. The user opens the link while the token is valid, then leaves the form idle too long: processing state now also involves the authentication session and flow timeout.

Do not assume an already-opened form will stay usable until `exp`, nor that it will close precisely at `exp`. The token is checked during token processing; subsequent steps follow separate session rules. When testing, observe both the link-open time and the form-submission time.

## 3. Locate the right configuration in Keycloak

In the Admin Console, check **Realm settings → Tokens** in the right realm. Labels and layout may vary by version. Administration documentation describes two baseline lifespans and per-action overrides:

| Setting | Practical meaning |
|---|---|
| User-Initiated Action Lifespan | Baseline lifespan for user-initiated actions |
| Default Admin-Initiated Action Lifespan | Baseline lifespan for administrator-initiated actions |
| Email Verification | Allows setting a dedicated lifespan for email verification |
| IdP account email verification | Allows setting a dedicated lifespan for email verification during identity linking |
| Forgot password | Allows setting a dedicated lifespan for the forgot-password workflow |
| Execute actions | Allows setting a dedicated lifespan for executing requested actions |

Configuration names and meanings align with [Server Administration Guide: Session and token timeouts](https://www.keycloak.org/docs/latest/server_admin/index.html#_timeouts). Do not treat a default value as a mandatory policy across all versions or realms.

When an email has an unexpected lifespan, answer in order:

- Did the email originate from a user clicking Forgot Password, an email verification step, or an administrative operation?
- Is there an override value for that action type?
- If triggered via the Admin REST API, did the request pass an explicit `lifespan`?
- Are the settings being viewed in the exact realm and environment that sent the mail?
- Was the token issued before or after the most recent configuration change?

Do not assume a blanket rule that every email link uses the same field. The issuance path and action type dictate which setting to check.

### Illustrative lifespan policies

| Need | Reference policy | Considerations |
|---|---|---|
| User just requested password reset | 15 minutes | Usually acts quickly, though mail delivery latency still matters |
| Email verification during registration | 30 minutes | User may need to switch devices or check spam folders |
| Admin requests completing account setup | Several hours per organizational workflow | User may be offline when mail is sent |
| High-privilege workflows | Shorter and paired with appropriate authentication steps | Increasing lifespan alone does not solve identity assurance |

These are examples for policy discussion. Operations teams must choose values based on risk, real email latency, user accessibility, and organizational requirements.

An email allowing authentication factor setup or changing sensitive data carries different consequences from an address verification email. Do not lump them into one policy solely because both travel over SMTP.

## 4. Issue emails from the Admin REST API with an explicit lifespan

When an administrator requires a user to update their password, the `execute-actions-email` endpoint can be used. The HTTP example below illustrates the API contract only, not an executed command:

```http
PUT /admin/realms/workforce/users/USER_ID/execute-actions-email?lifespan=900 HTTP/1.1
Host: sso.example.org
Authorization: Bearer <ADMIN_ACCESS_TOKEN>
Content-Type: application/json

["UPDATE_PASSWORD"]
```

On this endpoint, `lifespan=900` means **900 seconds**, or 15 minutes. UI values may display in other units, so check units at each place.

If redirecting users back to an application upon completion, the API supports `client_id` and `redirect_uri`; the URI must be valid for the corresponding client. Endpoint details, lifespan units, and redirect constraints are in [Keycloak Admin REST API: execute-actions-email](https://www.keycloak.org/docs-api/latest/rest-api/index.html#_users_resource).

Backend services permitted to call the Admin REST API must keep administrative credentials server-side with least privilege for the assigned task. Public browsers must never receive administrative access tokens to send recovery emails themselves.

Two operational points to distinguish:

- A successful send request does not prove the message reached the mailbox or that the user completed the action.
- `execute-actions-email` is an admin-initiated mechanism; it does not replace the public Forgot Password workflow with all of its conditions, rate limits, and messaging.

Never extract a user from an expired token decoded by the application and call this API to resend mail. Unaccepted data must never become the basis for issuing a new recovery capability.

## 5. Expired, used, and invalid are different states

A screen saying a link cannot be used is not enough to conclude the cause is expiration.

| State | What happened | Handling direction |
|---|---|---|
| Expired token | Processing time exceeded allowed lifespan | Start a new request through a valid flow |
| Already-used token | Action completed and token uses single-use enforcement | Verify prior outcome; do not re-execute action |
| Truncated URL or tampered token | Data integrity lost or signature invalid | Ask user to use complete link; do not try to repair token |
| User or client no longer valid | Account/client state changed | Handle per account policy, do not extend token |
| Processing session expired | Initial link may have been valid, yet temporary flow state can no longer continue | Restart appropriate authentication flow |
| Link opened against wrong realm or hostname | Processing context mismatches where it was issued | Fix URL/routing configuration and reissue from the right location |

**Expiration and anti-replay solve two different problems.** An unexpired token is not necessarily still usable; an unused token may already be expired.

Single-use behavior must be tested by token type and deployed version. Current Keycloak upgrade guides note tightening single-use enforcement for emails created by `execute-actions-email` once the user finishes the action. When upgrading, read the corresponding change notes rather than relying on older release behavior. Refer to [Upgrading Guide: Required actions are one-time actions by default](https://www.keycloak.org/docs/latest/upgrading/index.html).

Do not assume sending a new email immediately revokes all still-valid older links. If the product requires only the latest link to remain valid, identify and test the mechanism fulfilling that requirement; sending a new email by itself does not prove revocation.

## 6. Design the user journey when a link expires

The goal of the error page is to help users resume the proper workflow without turning the error page into a shortcut for altering accounts.

```mermaid
flowchart TD
    A[User opens email link] --> B[Keycloak validates token and context]
    B -->|Accepted| C[Perform action and complete flow]
    B -->|No longer usable| D[Display clear message]
    D --> E{User intent}
    E -->|Forgot password| F[Restart Forgot Password flow]
    E -->|Email verification| G[Return to registration or appropriate account flow]
    E -->|Admin request| H[Prompt user to ask admin for new request]
    F --> I[Check eligibility and limits before issuing]
    G --> I
    H --> I
    I --> J[Send new link with fresh lifespan]
```

This diagram illustrates the desired system design. Whether a resend button or app redirect link appears depends on flow, theme, and version; do not assume every default Keycloak error page includes all these branches.

### 6.1. User messaging

Suggested wording direction:

> This link has expired or is no longer valid. Please restart your request to receive a new link. If you have already completed the action, return to the login page.

The message need not show token contents, user ID, full email address, or signature verification details. For already-authenticated users with trusted context, the UI may provide more specific guidance.

Button labels should clearly state the action, such as **Request Password Reset**, **Back to Login**, or **Contact Administrator**. Avoid a **Continue** button leading to a form that can change credentials even though the token was rejected.

### 6.2. Re-request through a valid flow

For forgot password, route the user back to the normal recovery flow of the right realm. That flow must identify the account according to active policy; do not treat `sub` inside an expired token as proof of account ownership.

For email verification, require the user to resume registration or log into an appropriate context to resend the email. If changing the recipient address, enforce the email-change verification workflow; never let an error page redirect verification mail to an arbitrary address.

For admin-initiated emails, an administrator or support team may need to issue a fresh request. Support staff must not skip identity verification just because the caller reads back an old link.

### 6.3. Rate-limit resending

Resend design should include cooldowns, quotas, and anomaly monitoring. This may require implementation at the application portal, reverse proxy, orchestration service, or appropriate custom component. Do not assume brute-force login settings automatically cover every outbound email endpoint.

Illustrative product policy, not default settings:

```text
Cooldown between two requests for same account: 60 seconds
Per-account and time-window quota: defined by organization
Per-source quota: layered alongside others, not IP alone
Public notice: consistent even when account is not found
Internal result: log accepted / throttled / mail-failed explicitly for investigation
```

UI limits only help user experience; the server must enforce the policy. Across multiple service replicas, quotas must apply globally across the system rather than multiplying with instance count.

Never automatically send a new email every time an error URL is opened. That can create mail loops, spam mailboxes, or be triggered by link scanners.

## 7. Protect links throughout their lifecycle

### Never modify tokens to extend lifespan

Decoding a payload to inspect `exp` in a controlled investigation environment only shows data. It does not verify the signature, prove acceptance, or allow altering the expiration. Modifying the payload breaks the signed token's integrity.

Never paste real tokens into public decoders. Never include full links in tickets, screenshots, or support chats.

### Keep secrets out of logs and analytics

Links often carry tokens in query strings. Inspect access logs across proxies, gateways, servers, APMs, error trackers, and browser-side analytics. Mask the `key` value or strip query strings from records that do not need them.

Credential-handling pages should not embed unnecessary tracking scripts. Configure an appropriate referrer policy, such as `no-referrer` if compatible with UI and flow, and verify redirects. Setting a header alone does not replace checking everywhere URLs may be logged.

### Redirect only to permitted destinations

An invalid link must not justify forwarding to any `return_to` or `redirect_uri` supplied by the browser. Pick return targets from registered clients or an application allowlist.

In multi-tenant models, maintain strict tenant–realm–client alignment. Do not infer a trusted tenant from the payload of a rejected token, do not resend mail using a default realm when the original link belonged to a different realm, and do not use an arbitrary request hostname to generate recovery links.

### Do not bypass other protections

Link expiration is not a reason to disable email verification, disable MFA, or mark an action complete. For accounts federated with an external identity provider, policy may require changing the password at that provider. Support teams must distinguish where credentials are managed before instructing users to re-request.

## 8. How clocks, email, and Keycloak clusters affect lifespans

### Time synchronization across nodes

If node clocks drift, the same link may be accepted by one node and deemed expired by another. Use reliable time synchronization and monitor clock skew across all Keycloak nodes.

Changing the display timezone on a user's machine does not extend JWT lifespans. When comparing timestamps, use UTC or explicit timezone offsets. Do not try to mask clock skew by making token lifespans arbitrarily long.

### Mail delivery latency

Separate the milestones:

```text
Token issued → Keycloak sends SMTP → provider accepts mail
→ mail delivered to mailbox → user opens → action completed
```

SMTP accepting a message does not mean it has been delivered to the recipient. If emails routinely take ten minutes to arrive while links live only five minutes, adjust either policy or mail infrastructure based on evidence.

Measure latency using email provider telemetry and test accounts. Never add token-leaking tracking tools just to collect email open times.

### Anti-replay in multi-node environments

Single-use enforcement must hold even when a user hits different nodes with the same token. Test post-completion replay across a real cluster, especially after cache, topology, or version changes.

Also test with email security software that pre-scans links. An automated fetch can affect the flow depending on the handling mechanism; do not assume every scan consumes tokens, and do not disable token checks merely to avoid scanner side effects.

## 9. Investigation workflow for unusable link reports

Suppose a user reports: "I just opened a newly received email and the system says the link is invalid." Investigate in this order:

1. **Identify the action and environment.** Collect the realm, client if applicable, request type, and when the user requested the mail. Do not ask them to provide the token over regular support channels.
2. **Compare timestamps.** Compare issuance time, SMTP acceptance time, mail arrival time, and when the user opened it. If inspecting `exp` on a test token, do so locally with authorized tools and never log the token.
3. **Check effective policy.** Cross-check baseline lifespans, overrides, API parameters, and when settings last changed.
4. **Classify root cause.** Distinguish expired, already used, broken URL, disabled account, expired session, and misrouting. Event codes and log formats vary by version, so inspect actual data sources.
5. **Check infrastructure conditions.** Check clock skew, email latency, hostname/proxy, handling node, and link scanners if present.
6. **Recover via standard flow.** Guide creation of a fresh request; do not recover by editing tokens, reopening old forms, or setting credentials on the user's behalf without verification.
7. **Confirm outcome.** Verify action completion using trusted state or events, then confirm the user can proceed with login per realm policy.

An investigation record may include the following fields, with identifiers restricted or anonymized per operational needs:

```text
correlation_id: recovery-incident-2026-001
realm: workforce
flow: forgot-password
issued_at_utc: 2026-11-30T02:00:00Z
reported_open_at_utc: 2026-11-30T02:18:00Z
configured_lifespan_seconds: 900
observed_result: action-link-rejected
suspected_reason: expired
recovery_path: restart-forgot-password
```

This is a proposed orchestration log schema, not Keycloak's default field or event names. Never add verbatim tokens or full URLs to the record.

## 10. Key testing scenarios

Short lifespans can be configured in test environments to observe the lifecycle. Do not shorten production lifespans just to run tests.

| Scenario | What to observe |
|---|---|
| Open link with ample time left | Correct action opens for the right account |
| Open after expiration | Rejected with an appropriate path to re-request |
| Open while valid then leave form idle long | Distinguish authentication session timeout from token lifespan |
| Complete then reopen link | Single-use enforcement behaves per token type and version |
| Resend, then open old and new mail sequentially | Clearly know which link remains valid; do not guess revocation |
| Open on another device or browser | Flow behaves properly under applied session rules |
| Mail arrives later than lifespan | Latency problem recognized and user guided to fresh flow |
| Account disabled after mail sent | Disabled status cannot be bypassed using an old token |
| Disallowed redirect URI | Does not redirect to attacker-chosen address |
| Open link belonging to another realm | Does not execute action or resend mail for wrong tenant |
| Concurrent resend requests | Server-side quotas enforced consistently |
| Cross-node replay after completion | Anti-replay state holds across the cluster |
| Proxy/APM recording requests | Token values masked everywhere necessary |

Near boundary timestamps, use synchronized server time and clear test margins. Avoid writing tests that depend on clicking a button at a millisecond boundary, as network and processing latency make results ambiguous.

## 11. Operational decision example

An HR portal records high failure rates on forgot-password requests. The current policy is 5 minutes; email telemetry shows 95th-percentile delivery latency reaching 7 minutes.

The right analysis examines both sides:

- Is the mail system experiencing abnormal latency, or is this a steady characteristic of the delivery channel?
- Does the current lifespan fit realistic user behavior?
- Does the error page help users resend properly?
- Can the resend flow be spammed or leak account existence?

The team can fix mail queues, adjust the recovery policy to 15 minutes after assessment, and improve re-request guidance. After the change, issue fresh links and measure completion rates. Never claim old emails were extended just because the realm configuration changed.

If failures cluster on one node, investigate clocks, configuration, and cluster state next. If failures only happen when users click again after successfully resetting their password, single-use protection may be working properly; improve return-to-login guidance rather than increasing the lifespan.

Operators master this topic when they can point to the exact policy governing each email's lifespan, explain token vs. session milestones, distinguish expiration from reuse, and guide users back into a valid flow while preserving all identity protections.