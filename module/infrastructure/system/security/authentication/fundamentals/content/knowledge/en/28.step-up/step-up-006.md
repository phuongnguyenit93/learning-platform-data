# Sensitive data access

## 1. Why does accessing sensitive data require step-up?

A user may already be logged in with a valid session, yet that does not mean all data or actions should remain unlocked throughout the session's lifetime. **Sensitive data access** refers to scenarios where an application requires stronger or fresher authentication before permitting users to view, download, export, or share data whose exposure carries high impact.

For example, a user may be allowed to view a standard dashboard using their current session, but when opening health records, financial information, HR data, trade secrets, or multi-person data exports, the system may require re-authentication via passkey or MFA. This decision is called **step-up authentication**.

Step-up is part of the authorization context: the system evaluates identity, permissions, resource sensitivity, purpose of use, authentication timestamp, and assurance level before disclosing data. It does not replace authorization. A strongly authenticated user is still only allowed to view data they are authorized to access.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson connects credentials, passwords, MFA, passkeys, authentication contexts, sessions, and trust boundaries. Proper design answers three questions: who is requesting the data, are they permitted to view that data, and is the current authentication evidence strong enough and fresh enough for this action?

After this lesson, learners can:

- Classify data and determine which actions require step-up.
- Distinguish authentication, authorization, freshness, and assurance.
- Design policies based on principal, resource, action, purpose, and risk context.
- Select appropriate step-up methods, prioritizing phishing-resistant methods when risk demands.
- Bind step-up results to specific data, actions, and transactions.
- Enforce policies in the backend/API and control returned data.
- Protect sessions, caches, exports, audits, and break-glass workflows.
- Test permitted cases, denials, replays, and expired contexts.

## 2. What is sensitive data?

Sensitive data is data whose disclosure, modification, or misuse can harm individuals, organizations, or systems. Sensitivity depends on context, applicable laws, contractual obligations, and real-world impact.

Examples:

- **Personal data:** home address, national ID numbers, date of birth, private contact details.
- **Financial data:** balances, transaction history, payment details, credit records.
- **Health data:** medical records, diagnoses, lab results, prescriptions.
- **HR data:** salary, performance reviews, disciplinary records, leave details.
- **Restricted organizational data:** business plans, contracts, investigation reports, customer data.
- **Technical secrets:** API keys, tokens, private keys, security configurations, and sensitive operational info.

Not every field in a record shares the same sensitivity. For example, a display name may be less sensitive than a national ID number or bank account details. Policies should classify by field or data group whenever the system supports it.

### 2.1. Classification by impact

An illustrative classification model:

| Level | Examples | Control direction |
| --- | --- | --- |
| **Public** | Public content, published documents | No step-up needed solely for reading data |
| **Internal** | Internal documents without sensitive personal data | Valid session and role-based permissions |
| **Confidential** | Customer records, contracts, HR data | May require fresher authentication, download limits, and auditing |
| **Restricted / Highly sensitive** | Health records, specialized financial data, admin secrets | Strong step-up, purpose checks, session access limits, export controls, and monitoring |

These are examples for policy building; exact tier names and requirements must align with the organization's data classification scheme. Do not apply a single fixed step-up threshold across all domains.

### 2.2. Viewing, downloading, exporting, and sharing carry different risks

Policies should not evaluate only page names or record types. The same data can be accessed in multiple ways:

| Action | Common risk | Policy considerations |
| --- | --- | --- |
| Viewing a single record | Disclosing data to unauthorized party | Authorization; step-up if data is highly sensitive or context is stale |
| Viewing records in bulk | Large-scale data exposure | Step-up, volume limits, purpose, and auditing |
| Downloading a file | Data leaves controlled environment | Step-up, watermarking, expiry, and download audit |
| Exporting a report | Aggregating multiple data sources | Strong step-up, approval, or dual control |
| Sharing with others | Expanding recipient audience | Reauth, recipient check, scope, and share expiration |
| Printing or copying | Creating hard-to-revoke copies | Policy restrictions, auditing, and device controls |
| Modifying or deleting | Impact on integrity and recoverability | Step-up, transaction confirmation, and separate permissions |

A single step-up allowing someone to view one record does not implicitly grant permission to export all data of that type.

## 3. Four decisions to separate

When a user requests sensitive data, the system must evaluate four aspects independently:

1. **Authentication:** which principal controls the session or credential?
2. **Authorization:** does that principal have permission for this resource and action?
3. **Freshness:** how long ago did the most recent trustworthy authentication occur?
4. **Assurance:** which method and confidence level did that authentication use?

Example: an employee is authorized to view customer records within their assigned scope. Their session is still valid, yet authentication occurred yesterday. Policy requires re-authentication within 10 minutes when opening financial records. The user must step up. After successful re-authentication, the system must still verify they are authorized to view that specific customer.

~~~mermaid
flowchart TD
    A[Sensitive data request] --> B{Principal authenticated?}
    B -- No --> X[401 / require login]
    B -- Yes --> C{Permitted on resource and action?}
    C -- No --> Y[403 / deny]
    C -- Yes --> D{Freshness and assurance meet policy?}
    D -- Yes --> E[Continue checking purpose and data limits]
    D -- No --> F[Require step-up]
    F --> G{Step-up valid and right context?}
    G -- No --> Z[Deny / keep data undisclosed]
    G -- Yes --> E
    E --> H{Other conditions met?}
    H -- No --> Y
    H -- Yes --> I[Return permitted data scope]
~~~

Step-up cannot fix a denied authorization decision. A user without permission on a record must still be denied, even right after completing passkey or MFA.

## 4. Building a sensitive data access policy

A sound policy considers multiple factors instead of merely checking a role or asking to re-enter a password.

Decision expression:

~~~text
allow_sensitive_access =
    authenticated_principal
    AND authorized_for_resource
    AND authorized_for_action
    AND purpose_is_allowed
    AND authentication_is_fresh_enough
    AND assurance_meets_requirement
    AND risk_policy_allows
~~~

This is a conceptual logic model. Production systems must define how to handle missing contexts, IdP failures, unknown risk signals, and exceptions.

### 4.1. Principal

The principal is the verified identity the system uses to make decisions. Bind principals to tenant, organization, groups, and account status. Never use display names or self-declared emails as authorization keys if they can change or collide.

### 4.2. Resource and action

Resources must be specifically identified: which record, which fields, which dataset, which tenant. Actions must distinguish read, export, download, share, update, delete, and others.

Do not check permissions in the UI and assume the backend is safe. APIs must independently check resource and action on every request.

### 4.3. Purpose of use

Some systems need to know why a user is accessing data: patient care, handling a support ticket, auditing, incident investigation, or performing HR duties.

Purpose can be a request attribute or an authorized workflow property. The system must determine whether the purpose is valid for the role, resource, and policy. A free-text box filled in by the user does not grant access permission by itself.

### 4.4. Authentication context

Context may include:

- Verified issuer and subject.
- Most recent authentication timestamp.
- Method used: password, passkey, security key, certificate, or MFA.
- ACR/AMR or assurance mapping per issuer contract.
- Timestamp when MFA or user verification completed.
- Session ID and authentication event ID.
- Risk level and recovery/credential change status if applicable.

Trust only context obtained from verified tokens/assertions or from integrity-protected internal backends. Never trust headers like `X-MFA-Verified` sent directly by a browser.

## 5. When should step-up be required?

A policy may require step-up when:

- Data belongs to confidential or restricted categories.
- User accesses the data for the first time in a session or from a new device.
- Authentication time exceeds the freshness window.
- Current context fails to meet required assurance.
- User requests bulk export, download, or sharing.
- Account recently underwent recovery, password change, email change, or MFA change.
- Access behavior is anomalous or risk signals escalate.
- An operation has major or irreversible impact.

Do not require step-up on every request regardless of risk. Doing so adds friction, causes MFA fatigue, and can condition users to accept prompts habitually. Apply based on data, action, context, and impact.

### 5.1. Freshness window

A freshness window is the maximum accepted age of an authentication event for an action. Illustrative examples:

| Action | Consider freshness |
| --- | --- |
| Viewing routine internal content | Valid session; new authentication not necessarily needed |
| Viewing sensitive personal records | Authentication within a shorter window per policy |
| Downloading financial records | Fresh authentication and appropriate assurance |
| Changing recovery methods | Very recent authentication, strong step-up |
| Bulk data export | Fresh authentication, purpose, and potentially additional approval |

Do not use example numbers as universal defaults. Data owners and security teams must set thresholds according to threat models, legal requirements, data value, and authentication capabilities.

### 5.2. Assurance window

Freshness and assurance are two independent dimensions. A recently entered password may be fresh yet fail phishing-resistant MFA requirements. A passkey used hours ago may be strong yet no longer fresh enough.

Policies can simultaneously require:
- Authentication age does not exceed the limit.
- ACR/AMR or internal events confirm the method meets requirements.
- User verification occurred if mandated by policy.
- Credential has not been revoked and account is not in a risky state.
- Step-up belongs to the exact session/transaction requesting the data.

## 6. Choosing a step-up method

Select methods according to risk level and user environment. Not all MFA offers the same phishing resistance.

| Method | Characteristics | When to consider |
| --- | --- | --- |
| **Passkey / WebAuthn** | Public key, bound to origin and RP ID; can require user verification | Preferred for modern web apps when supported by devices |
| **FIDO2 security key** | Hardware authenticator, strong phishing resistance | Highly sensitive data or privileged accounts |
| **TOTP authenticator app** | One-time codes based on secret and time | Common MFA option; still vulnerable to real-time phishing/relay |
| **Push approval** | User approves on device | Requires number matching and context details; avoid blind prompts |
| **SMS OTP** | Codes sent over telecom network | Limited option when better choices are unavailable; SIM swap/SS7 risks |
| **Password re-entry** | Re-entering current password | Confirms secret knowledge but lacks strong phishing resistance; insufficient for strong MFA policies |
| **Client certificate / mTLS** | Proves control of device/workload private key | Suitable for service access or managed environments |

### 6.1. Prioritize phishing resistance when needed

For high-impact data, consider passkey/WebAuthn or FIDO2 security keys. WebAuthn binds credentials to origin/RP ID, defending against phishing sites spoofing legitimate domains. Nevertheless, applications must still verify challenge, origin, RP ID hash, signature, user presence, and user verification per policy.

Never claim all passkeys provide identical assurance under all circumstances. Know whether credentials are synced or device-bound, whether devices enforce secure screen locks, and which context the issuer/IdP asserts.

### 6.2. MFA fatigue and push bombing

If an application sends too many push prompts or repeats step-up requests without clear cause, users may approve just to dismiss the prompt. Reduce risk by:

- Number matching or challenges displayed on screen.
- Clearly displaying the application, action, and data being accessed.
- Rate-limiting prompts and detecting repeated denials.
- Never sending automatic pushes for every API request.
- Using passkeys/security keys for particularly sensitive actions where appropriate.
- Providing alerts and handling procedures when users receive unsolicited prompts.

## 7. Step-up flow prior to data disclosure

A secure flow must keep sensitive data withheld until the entire policy passes.

~~~mermaid
sequenceDiagram
    participant U as User
    participant W as Web / Client
    participant API as Backend API
    participant P as Policy Engine
    participant I as Identity Provider
    participant D as Data Store
    U->>W: Open sensitive data
    W->>API: Request resource + action
    API->>P: Principal, resource, action, context
    P->>P: Check authorization, purpose, freshness, assurance
    alt Current context sufficient
        P-->>API: Allow within scope
    else Step-up needed
        P-->>API: Require step-up
        API-->>W: Challenge / redirect to IdP
        W->>I: Reauthentication or MFA
        I-->>W: Authentication result
        W->>API: Send result / resume transaction
        API->>P: Verify new context
        P-->>API: Allow or deny
    end
    API->>D: Read exact permitted resource and fields
    D-->>API: Restricted data
    API-->>W: Return response post-authorization
~~~

Key principles:

1. Backend checks permissions before disclosing data.
2. If step-up is required, return only a challenge or pending status—never pre-return partial sensitive data.
3. Authentication results must be verified on the server.
4. After step-up, re-run authorization and purpose policies.
5. Fetch only the necessary fields.
6. Challenges must expire and only apply to the appropriate transaction.
7. Side effects or data are returned only after the final decision is allow.

Never let the frontend decide the user has stepped up. The UI only renders the flow; the backend enforces policy.

## 8. Binding step-up to resources and transactions

A generic step-up result can be misused outside its intended scope. For instance, a user just authenticated to view record A; an attacker tries altering the request to record B or exporting the entire tenant using that same result.

Bind via scoped transactions or access grants:

- Specific principal.
- Specific session or authentication event.
- Specific resource ID or bounded resource set.
- Specific action: view, download, export, or share.
- Approved purpose if applicable.
- Specific audience/API.
- Short expiration.
- Single-use nonce/challenge or anti-replay mechanism.
- Critical transaction parameters, such as report type and data scope.

Conceptual grant example:

~~~json
{
  "subject": "user-4821",
  "resource": "customer-record-731",
  "action": "view_sensitive_fields",
  "purpose": "customer_support_case",
  "auth_event": "evt-91a2",
  "assurance": "phishing-resistant-mfa",
  "authenticated_at": "2026-11-22T09:15:00Z",
  "expires_at": "2026-11-22T09:20:00Z",
  "nonce": "single-use-value"
}
~~~

This is an illustrative model, not a standard schema. Issuing a separate token is not strictly necessary; the system can store grants server-side bound to the session. What matters is that scope and lifetime are enforced by the backend.

### 8.1. Do not turn step-up into broad access

After a user completes MFA, do not set a global flag like `mfa_recent=true` that opens all sensitive data indefinitely. Grants should be scoped by resource/action and policy. If a product needs a broader freshness window, permissions and purpose must still be re-checked on every request.

### 8.2. One-time challenges and anti-replay

Step-up challenges must bind to session, principal, and transaction. Upon success, the server consumes the challenge atomically. A replayed callback or assertion must not issue another grant or execute an action a second time.

If a challenge expires, the session switches principal, or the transaction is edited, require a new flow. Never accept an old authentication response merely because its signature is valid.

## 9. Enforcement at the API and data layers

Frontend controls are insufficient. APIs can be invoked directly via mobile clients, scripts, browser consoles, or other services.

The backend must:

- Verify access token/session and issuer.
- Check audience, expiry, scope, and token purpose.
- Resolve principal and tenant from trusted sources.
- Enforce resource/action permissions server-side.
- Evaluate authentication freshness and assurance.
- Check purpose, case assignment, or work relationship.
- Retrieve only permitted fields; never return full records and hide fields in the frontend.
- Audit decisions and accessed data per policy.
- Apply pagination, bulk access, export, and rate limits.

### 9.1. Field-level authorization

A user may be permitted to view contact details but not national ID numbers or payment info. Therefore, authorization should support field-level rules or data projections.

Examples:
- Customer support can view order name and status.
- Only assigned staff view the full shipping address.
- Payment info is masked; full access requires step-up and specialized permissions.
- HR only views salary records within their assigned employee scope.

Never send sensitive data in JSON and merely mask it with CSS or JavaScript. Data delivered to the client can be read via DevTools, caches, extensions, or logs.

### 9.2. Bulk access and export

Bulk access carries higher risk than opening individual records. Policy may require:
- Separate step-up for exports.
- Explicit purpose and data scope.
- Record-count thresholds.
- Secondary approval for large datasets.
- Encrypted files or short-lived download links.
- Watermarking or tagging the exporter.
- Auditing record counts, data types, and recipients.
- Rate-limiting repeated downloads and detecting anomalous behavior.

Never permit a grant for viewing a single record to be used to download an aggregated file.

## 10. Sessions, caching, and access duration

Sensitive data can persist after the server stops honoring new requests: browser caches, back-forward caches, service workers, CDNs, proxies, temporary files, or client apps may retain copies.

Consider:

- Using appropriate `Cache-Control`, typically `no-store` for highly sensitive responses.
- Never putting sensitive data in URLs or query strings.
- Avoiding storing session IDs, access tokens, or record contents in `localStorage` when safer options exist.
- Controlling service workers and offline caches.
- Using short-lived download links with appropriate audience/scope, avoiding long-lived bearer URLs.
- Revoking grants upon logout, session revocation, credential change, or risk events per policy.
- Considering absolute timeouts even during continuous session activity.
- Clearing data from UI when the session expires or switches users.

`HttpOnly` cookies help prevent JavaScript from reading session cookies, yet do not prevent XSS scripts from making requests in the page's context. CSP, output encoding, dependency hygiene, and CSRF defenses remain vital.

## 11. Purpose limitation and privacy

Step-up does not itself establish a lawful basis to view data. A user may authenticate strongly yet still lack a valid purpose to access a record.

Systems should:
- Request only data necessary for the task.
- Restrict purpose by role and workflow.
- Display access rationale to users when appropriate.
- Avoid storing sensitive data in audit logs.
- Log data type, resource ID, action, and purpose rather than copying contents.
- Enforce retention limits on grants, audits, and temporary data.
- Separate read, export, and share permissions.
- Maintain monitored emergency access procedures.

Never use a user's MFA completion to justify collecting or processing data beyond permitted purposes.

## 12. Break-glass and emergency access

Some environments require emergency access when primary authentication systems or the IdP suffer outages. For example, healthcare staff needing minimal info to handle a medical emergency. This mechanism is commonly called **break-glass access**.

A break-glass policy should:
- Restrict to specific roles and scenarios.
- Require a reason and case or incident ID.
- Use the strongest authentication available under emergency conditions.
- Restrict resources, fields, and access duration.
- Display a clear warning that access is logged and reviewed.
- Notify owners or monitoring teams.
- Mandate full auditing and post-incident review.
- Revoke grants once the emergency ends.

Break-glass must not be shared accounts, static passwords, or unlogged bypasses. Never let emergency exceptions become routine access paths. If a system must remain operational during an IdP outage, design and test it beforehand with explicit boundaries and controls.

## 13. Risks and mitigations

| Threat | How it occurs | Control |
| --- | --- | --- |
| **Session theft** | Attacker steals cookie/token to access data | TLS, secure cookies, revocation, freshness, and risk-based step-up |
| **MFA fatigue** | User approves unsolicited push prompts | Number matching, rate limits, clear action details |
| **Phishing / AiTM** | Attacker relays password/OTP via spoofed site | Passkey/security key, origin binding, avoid relying solely on OTP |
| **Step-up replay** | Reusing successful assertion/challenge | Nonce, transaction binding, expiry, and consume-once |
| **Privilege escalation** | System-wide permissions unlocked post-step-up | Keep authorization separate, resource/action scope |
| **IDOR/BOLA** | Altering resource ID in request to read other records | Object-level authorization at API |
| **Bulk exfiltration** | Using view permissions to export at scale | Separate export policy, quotas, approvals, and auditing |
| **XSS** | Malicious script calls API using user's session | Output encoding, CSP, secure development; step-up does not replace XSS defense |
| **CSRF** | Browser automatically sends requests with cookies | Appropriate SameSite, CSRF tokens, Origin/Fetch Metadata |
| **Cache leakage** | Data remains in cache after logout | `Cache-Control`, client cache controls, and state clearing |
| **Recovery abuse** | Attacker exploits weak recovery to get fresh context | Re-proofing, delays, notifications, and session revocation |
| **Insider misuse** | Authorized employee views data outside duties | Purpose enforcement, least privilege, auditing, and review |
| **Break-glass abuse** | Emergency exception abused | Small scope, time limit, alerting, and post-event review |

## 14. Example: accessing financial records

Suppose a support representative is permitted to view account details of customers in an assigned case. Data includes name, account status, balance, and transaction history.

A policy might work as follows:

1. User logs in and holds a valid session.
2. API checks that the principal is an active employee in the appropriate support group.
3. API checks that the case is assigned to the employee and the customer falls within case scope.
4. Policy classifies balance and transactions as sensitive data; current session's authentication time is too old.
5. Backend requests step-up via passkey or a policy-accepted method.
6. IdP returns result; backend verifies issuer, audience, authentication time, ACR/AMR, and transaction binding.
7. Backend re-runs object-level authorization and purpose checks.
8. API returns only fields needed for the case, masks unneeded details, and writes an audit entry.
9. If the employee requests exporting the entire transaction history, policy treats it as a distinct action requiring separate permissions/step-up/approval.

In this example, step-up verifies a fresher authentication context. It does not replace the requirement that the employee be assigned to the case with a valid work purpose.

~~~mermaid
flowchart TD
    A[Employee opens financial record] --> B[Verify employee and case assignment]
    B --> C{Permitted to view record?}
    C -- No --> X[Deny]
    C -- Yes --> D[Evaluate sensitivity and purpose]
    D --> E{Auth freshness + assurance met?}
    E -- No --> F[Passkey / MFA step-up]
    F --> G{Valid context, right transaction?}
    G -- No --> X
    G -- Yes --> H[Re-check authorization]
    E -- Yes --> H
    H --> I[Return permitted fields, mask rest]
    I --> J[Audit resource, action, purpose]
~~~

## 15. Testing sensitive data access

Testing must confirm that data is never disclosed prior to full policy satisfaction.

| Test case | Expected result |
| --- | --- |
| Valid session, valid permissions, sufficiently fresh context | Return scoped data |
| Expired session | Require re-login |
| Valid session but stale authentication | Require step-up before returning data |
| User lacks permission on resource | Deny even if step-up succeeds |
| ACR/AMR fails policy | Deny or require appropriate method |
| Wrong token issuer/audience | Deny |
| Expired step-up response | Deny and require new flow |
| Reused challenge or callback | Reject replay |
| Changed resource ID after step-up | Deny if outside grant |
| Switched action from view to export | Evaluate separate export policy |
| Changed purpose after authentication | Deny or require new transaction |
| User recently recovered or changed MFA | Enforce restrictions/step-up per policy |
| XSS or CSRF test | Corresponding controls remain effective |
| API called directly bypassing frontend | Backend still performs full checks |
| Browser cache/back-forward after logout | No data leakage per policy |
| Break-glass activated | Enforces scope, expiry, alerts, and post-review |
| Bulk request exceeds quota | Rate limit or require approval |
| Audit event generated | Free of tokens, session IDs, or raw sensitive data |

### 15.1. Checking data before challenge

A common bug is when the frontend fetches the entire record first and then displays a step-up modal to unlock sensitive fields. If the data is already inside the response, hiding it in the UI provides zero security.

Inspect the Network tab and API responses: prior to step-up, the server may only return data the current session is permitted to view. Fields requiring step-up must not appear in responses, caches, or preloaded payloads.

## 16. Policy review checklist

| Question | Sign of good design |
| --- | --- |
| Is data classified? | Has owner, sensitivity, and exposure impact |
| Are actions distinguished? | View, export, download, share, and modify have separate policies |
| Are principal/resource/tenant clear? | Object-level authorization in backend |
| Is purpose valid? | Tied to workflow/role, not just free-text input |
| Is freshness evaluated? | Based on reliable authentication events |
| Is assurance met? | Methods/ACR/AMR mapped and verified |
| Is step-up phishing-resistant when needed? | Passkey/FIDO2 or risk-appropriate method |
| Does context have transaction binding? | Principal, resource, action, purpose, and expiry bound |
| Is challenge one-time? | Replays rejected via consume-once |
| Does backend enforce policy? | Independent of frontend or hidden fields |
| Is field-level access applied? | Only necessary data returned |
| Do exports have separate policy? | Quotas, approvals, watermarks, and auditing |
| Are sessions/caches secure? | Idle/absolute timeouts, `no-store` where appropriate |
| Is recovery considered? | Session/credential changes affect policy |
| Is break-glass controlled? | Reason, scope, expiry, alerts, and post-review |
| Do audits avoid leaking data? | Sufficient metadata for investigation without storing secrets or sensitive payloads |
| Are negative tests present? | Replay, IDOR, stale context, wrong audience, and cache leakage |

### Self-check scenarios

**Scenario 1:** An employee just completed a passkey. Can they be allowed to view all financial records in the system?

**Answer:** No. Passkey step-up only improves authentication context. The backend must still check permissions per resource, action, tenant, and purpose.

**Scenario 2:** Frontend loads the whole record and uses CSS to mask the account number until the user completes MFA. Is this design secure?

**Answer:** No. The data was already transmitted to the client and can be read via Network/DevTools. The backend must withhold sensitive fields and only return them after policy passes.

**Scenario 3:** User steps up to view record A, then swaps the ID to record B. Can the result be reused?

**Answer:** Not if the grant is bound to record A. The server must check resource/action and transaction binding.

**Scenario 4:** Session just sent a heartbeat so last activity is recent. Does that prove fresh authentication?

**Answer:** No. A heartbeat is only session activity; it does not create a new authentication event.

**Scenario 5:** User lacks permission to view data yet completes strong MFA. Are they granted access?

**Answer:** No. Authentication and authorization are two separate decisions. Missing resource permissions must result in denial.

**Scenario 6:** An employee uses break-glass for emergency record access. Can auditing be skipped because it is an exceptional case?

**Answer:** No. Emergency access requires even stricter auditing and post-event review, alongside bounded scope and duration.

## 17. Takeaways

**Sensitive data access requires evaluating both access permissions and the quality of the authentication context at the time data is requested.** Step-up is used when the current session is too old, assurance is insufficient, or risk/action demands stronger authentication. It does not grant broad permissions and does not replace checking principal, resource, action, and purpose.

Secure design classifies data, sets risk-based policies, prefers phishing-resistant methods when required, binds step-up to transactions, and enforces controls in the backend prior to data disclosure. Control field-level access, exports, caches, sessions, audits, and break-glass so data cannot leak through side paths.
