# Contact detail privacy: protecting contact information in account recovery

## 1. Why does contact information need a separate boundary?

Email addresses and phone numbers both help users recover accounts and can become data for looking up, tracking, or impersonating them. Recovery flows typically operate before the requester signs in, so it cannot be assumed that someone entering a valid account name has the right to view registered contact channels.

**Contact detail privacy** is controlling which contact information is collected, used, displayed, transmitted, and stored at each recovery step. The goal is to help legitimate users continue the workflow without turning the forgot-password feature into a personal data lookup tool.

For example, someone who knows Linh's username tries the recovery feature. If the system returns a work email, phone number suffix, and backup email address, they can link the account to Linh's workplace and identity without having proven any access rights.

Leaked information is not limited to full addresses. A rare email domain, country code, last few digits, number of recovery channels, or the fact that an account exists can all be useful when combined with external data.

## 2. Distinguishing four types of information

A clear design needs to separate data used for identification, data used for delivery, display hints, and verification evidence.

| Type | Example | Purpose | Limit |
| --- | --- | --- | --- |
| User-entered identifier | Declared username or email | Find the appropriate workflow | Does not prove the requester is the account owner |
| Delivery address | Full registered email or phone number | Send messages to an approved channel | Does not need to be returned in full to the browser |
| Recognition hint | Partially masked address | Help choose the right channel when permitted | Can still disclose information |
| Proof of control | Verification result of a valid challenge | Support the recovery decision | Only valid within policy and transaction scope |

Someone who reads the hint "phone number ending in 42" has not proven they control that number. Repeating back the exact address the system just disclosed does not create independent evidence either.

Conversely, a valid verification result does not automatically grant permission to view the entire contact profile. The user may only be permitted to complete a password reset action, not yet permitted to view or change all recovery channels.

## 3. Who gets to see what at each stage?

A disclosure policy can be built based on session state and purpose. The following table is an illustrative design that must be adjusted according to assurance level and account type.

| Context | Data that may need to be returned | Data to restrict |
| --- | --- | --- |
| Unverified, identifier only entered | Generic intake message and public instructions | Channel list, full addresses, private email domains, actual channel count |
| Authorized to continue a recovery transaction | Options permitted by policy within that transaction | Unrelated channels or other profile data |
| Verifying a selected channel | Method type, challenge status, and minimal hint if permitted | Remaining address list or channel owner details |
| Authenticated for security management | Information needed in the account's own settings page | Data exceeding the current purpose and permission |
| Support agent handling a case | Minimal information per role and assigned case | Bulk lookup, list export, or plaintext viewing without business justification |
| Delivery service | Full address of the message authorized to be sent | Full contact directory or unnecessary history |

"Passed a verification step" is not a state that grants all permissions. The backend should evaluate specific permissions such as VIEW_RECOVERY_OPTIONS, SEND_RECOVERY_CHALLENGE, or CHANGE_RECOVERY_CONTACT.

If policy requires independent evidence before displaying recovery options, generating a transactionId does not substitute for that evidence. A transaction identifier only helps locate the transaction; access rights still depend on its protection mechanisms and state.

## 4. Public responses must limit account enumeration

OWASP recommends consistent messages for existing and non-existing accounts, handling response timing to limit enumeration, and preventing excessive automated requests. This is the foundation for protecting the relationship between identifiers and contact information. [OWASP, Forgot Password Request](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request)

Example public response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If the information matches, instructions will be sent via a registered method."
}
~~~

This message describes request intake; it does not assert that a message was sent or that the account exists. The backend does not need to return extra fields like accountExists, contactCount, or recoveryEmail for the UI to display a generic message.

The behavior of related endpoints must also be examined. If the initial step returns a generic message but a status-check endpoint returns "email does not exist", data is still disclosed. Differences in error codes, redirects, JSON structure, or resend status can also leak lookup results.

Using asynchronous processing can help decouple the public response from lookup and delivery tasks. However, adding a fixed wait does not automatically give all processing paths the same timing distribution. Both error branches and background tasks need consistent design.

Rate limiting should help prevent enumeration without turning the per-account rate-limit response itself into a signal confirming account existence. It is also necessary to avoid allowing outsiders to flood an inbox or lock out legitimate users simply by sending many recovery requests.

## 5. Partial address masking is not enough to protect privacy

Suppose the illustrative address is linh.nguyen@example.net. The hint l***@example.net still reveals the domain and the first character. For an email at a small organization, the domain can be the most sensitive part.

Similarly, the last four digits of a phone number can help an outsider cross-reference leaked lists. A country code can also indicate the contact region. The risk depends on external data the observer already possesses.

Some hint design principles:

- Only display hints when the requester has met the conditions to view options.
- Disclose the minimum amount of information needed to distinguish necessary options.
- Do not assume emails must keep the full domain or phones must keep the country code.
- For short strings or data that cannot be safely masked, use a generic label such as "Registered recovery email".
- Do not use the number of asterisks to inadvertently reveal the exact length of the original address.
- Apply the same policy across web, mobile apps, and support channels.

Even a generic label can reveal that an account has a recovery email. Therefore, the decision of which options may be displayed must precede applying any masking function.

There is no fixed number of characters that guarantees privacy in all cases. Design should start from the user's recognition needs and inference risks, rather than simply picking a familiar-looking masking pattern.

## 6. The backend decides what data is returned

A common mistake is for the API to return the full contact list and let JavaScript mask it before rendering. An observer can still read the data in the network response, application state, or initial HTML.

The privacy boundary needs to live on the server side:

~~~mermaid
flowchart LR
    A["Browser with limited permissions"] --> B["Recovery API"]
    B --> C["Permission and purpose check"]
    C --> D["Minimal data projection"]
    D --> A
    C --> E["Protected contact store"]
    E --> F["Authorized delivery service"]
    F --> G["Email or SMS provider"]
~~~

A data projection is an explicitly allowlisted set of fields returned. You should not serialize the account profile object directly and try to strip a few sensitive fields at the end.

Example response after meeting the conditions to view options:

~~~json
{
  "options": [
    {
      "optionHandle": "opaque-handle-for-this-transaction",
      "type": "EMAIL",
      "label": "Registered recovery email"
    }
  ]
}
~~~

In this example, optionHandle is an unpredictable identifier scoped only to the current transaction and time-limited. It does not contain a Base64-encoded email and is not a global ID that can be used to probe other accounts.

Field names or JSON structure do not create protection on their own. The backend must still verify transaction ownership, action scope, verification state, expiration, and the binding between the option and the account.

One way to describe response construction in pseudocode:

~~~text
getRecoveryOptions(recoveryContext):
    require context is valid and unexpired
    require policy permits VIEW_RECOVERY_OPTIONS
    account = loadAccountBoundToContext(recoveryContext)

    options = []
    for channel in channelsAllowedByPolicy(account, recoveryContext):
        options.add({
            optionHandle: issueTransactionScopedHandle(
                recoveryContext.id,
                account.id,
                channel.id,
                channel.version
            ),
            type: channel.type,
            label: buildPermittedLabel(channel, recoveryContext)
        })

    return options
~~~

This is pseudocode for disclosure permissions, not a complete implementation. Only call buildPermittedLabel after policy has permitted viewing the options; a proper masking function does not fix an access control flaw upstream.

## 7. Selecting the delivery channel with server-side binding

At the challenge-sending step, the browser should send the option issued for the transaction, rather than supplying an alternative destination address itself.

Example request:

~~~json
{
  "optionHandle": "opaque-handle-for-this-transaction"
}
~~~

The server validates the handle against the transaction, account, contactId, and channel version. The delivery service receives the full address only after those checks succeed.

If the endpoint allows sending to an arbitrary email supplied by the browser, the requester can redirect the recovery secret to their own address. If the endpoint only checks whether contactId exists without verifying it belongs to the right account and transaction, someone else's data can also be used out of scope.

A clear distinction should be made:

- **Verifying a new address:** proving the requester receives messages at that address.
- **Using a channel to recover an existing account:** requires an address validly bound to the account per policy.

Being able to receive a new email does not automatically prove the right to change the recovery email of an existing account.

When a channel changes between the time options are displayed and the time of sending, version binding helps detect stale decisions. The server can require starting over or re-evaluating per policy; do not silently redirect the message to an address different from the approved selection.

## 8. Protecting data at rest and during delivery

Contact records can be separated into fields serving distinct purposes:

~~~text
RecoveryContact
  contactId
  accountId
  type
  encryptedDestination
  lookupReference
  verifiedAt
  version
  state
~~~

encryptedDestination holds the address needed when sending recovery messages. lookupReference is a reference used for lookups per the chosen design, not data to be returned publicly. verifiedAt records a past verification timestamp and does not guarantee the channel is still secure now.

If a derived value is used to look up emails or phone numbers, keep in mind that the input space may be guessable. An unkeyed hash of a phone number can be matched against a candidate list. An approach using HMAC with a secret key can reduce matching ability when only a single data table is leaked, but the key still needs protection and it does not make the data anonymous.

OWASP recommends protecting private information in transit and at rest using appropriate cryptographic mechanisms alongside access control. Encryption must be paired with authorization: a service authorized to decrypt all data can still leak data if its endpoints are misused. [OWASP, User Privacy Protection — Strong Cryptography](https://cheatsheetseries.owasp.org/cheatsheets/User_Privacy_Protection_Cheat_Sheet.html#strong-cryptography)

In a queue-based architecture, contactId and channel version can be sent to the delivery service instead of copying the address into every event. The delivery service must re-check permissions and status before resolving the address. This design must clearly specify handling when a channel changes or a retry arrives late.

Email or SMS providers still need the destination data to perform delivery. It is necessary to limit the data sent to them, dashboard access scope, returned logs, and backups in integrated systems. An address already excluded from application logs can still appear in SDK errors or queue payloads.

## 9. Logs, traces, analytics, and support tools

Contact information is often replicated through side channels: request logs, error trackers, UI session replay, support tickets, or screenshots.

OWASP notes that tokens, session information, and personal data need to be excluded or handled appropriately before logging; emails and phone numbers may also require special handling. Therefore, logging raw recovery API requests or responses is a choice to avoid when that data is not needed. [OWASP, Logging — Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude)

Example of a minimal operational event:

~~~json
{
  "event": "RECOVERY_CHALLENGE_REQUESTED",
  "interactionId": "opaque-interaction-reference",
  "contactReference": "restricted-contact-reference",
  "channelType": "EMAIL",
  "result": "ACCEPTED",
  "policyVersion": "contact-policy-v3"
}
~~~

References can still be linked to an individual through other systems. They need authorization controls and retention management; this data should not be called completely anonymous.

Do not put email addresses or phone numbers into metric labels. Doing so both expands personal data into observability systems and can create high cardinality. Aggregated metrics by channel type and outcome are usually sufficient for basic operational needs.

Support tools should display restricted labels by default. When plaintext viewing is genuinely required, that access must be tied to role, active case, reason, and an access audit trail. Supporting one account does not mean an agent is allowed to look up any address or export entire lists.

In support interactions, avoid reading out full backup emails or phone numbers to an unverified person. Do not use the very data an agent just disclosed as the next verification question.

## 10. Disclosure paths easily overlooked

### 10.1. URLs and tokens

Do not put email addresses, phone numbers, or backup addresses in query strings just for convenient page navigation. URLs can appear in browser history, server logs, analytics tools, or intermediate components.

A signed token does not inherently hide its contents. If a recovery capability needs to be represented, limit data inside the token and choose an appropriate security mechanism. Random identifiers referencing server-side state often help avoid carrying contact information directly to the client side.

### 10.2. Caches and UI state

Responses containing recovery information need appropriate cache policies, such as Cache-Control: no-store. Data in application memory, localStorage, service workers, and session replay tools must also be managed; a single header does not erase copies stored separately by the application.

On shared devices, the recovery page should not leave contact channel lists in navigation history or on screen after the session ends. The UI needs to clearly handle expiration states and closing limited sessions.

### 10.3. Accessibility and multiple interfaces

If on-screen text is masked but the aria-label attribute contains the full address, the information is still sent to the client. Hidden fields, tooltips, HTML attributes, and page-rendering data must follow the same policy.

Do not let the mobile app return full emails while the web only returns generic labels. The disclosure level is a decision of the service and current permissions, not a preference of each interface.

### 10.4. Channel change notifications

Confirmation notifications for email or phone changes may need to go to both the old and new channels per security policy. However, there is no need to send the full old address to whoever controls the new address, or list all other channels in a single notification.

Notification content should help the recipient recognize the action and know how to respond if they did not request the change, while avoiding disclosing additional unnecessary personal associations.

## 11. Design scenario: lost phone while still having a security key

Linh lost the phone with the MFA app, but still has a registered security key. The account has a primary email and a backup email.

An illustrative flow can proceed as follows:

1. The unverified user enters an identifier and receives a generic message.
2. The system provides a continuation path using the remaining available security method without listing private contact data.
3. Linh verifies using the security key according to account policy.
4. The server grants limited permission to manage the lost method.
5. If a contact channel must be chosen, the server returns only permitted options with minimal labels.
6. The message is sent to the channel bound in server data.
7. Upon completion, the limited recovery permission ends and changes are notified per policy.

In this flow, the security key does not automatically bypass all requirements to replace MFA. Policy still determines the evidence and permissions required for that action. The privacy point is that the system does not need to expose addresses just to begin processing the request.

If Linh has no independent method left, the system needs an appropriate support or alternative verification path. A user's difficulty is not a reason to publish the entire contact list to anyone who knows the username.

## 12. Data boundary analysis exercise

An API accepts a username and returns:

~~~json
{
  "accountExists": true,
  "email": "linh.nguyen@example.net",
  "backupEmail": "linh.private@example.org",
  "phoneHint": "Phone number ending in 42",
  "canRemoveMfa": true
}
~~~

The UI only displays "Instructions have been sent" and masks both emails before rendering on screen.

Analyze:

1. What data does an unverified requester actually receive?
2. Does UI masking prevent reading the data via the API response?
3. Which fields are unnecessary for the generic intake message?
4. In what state should viewing recovery options be permitted?
5. Which objects and versions does the backend need to bind optionHandle to?
6. If the email changed right before sending the challenge, how should the delivery task handle it?
7. What logs are sufficient to investigate the request without recording addresses and tokens?
8. What restrictions do support tools need to avoid reading private information to an impersonator?

A complete design proposal must specify data viewing permissions at each step, minimal data returned, and copies residing outside the UI. Protecting contact information is an end-to-end control across the recovery flow, from public APIs to delivery services and operational tools.
