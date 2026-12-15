# Provider data minimization: minimizing data sent to providers in account recovery flows

## 1. Objectives and scope

An account recovery system may use email, SMS, identity verification, fraud evaluation, or customer support providers. Each integration creates another place where user data can be processed, stored, copied, or accessed.

**Provider data minimization** is designing so that each provider receives, generates, and retains only the data necessary for the defined task. This principle applies to outbound data, inbound data, and copies arising in logs, queues, admin dashboards, or support systems.

In the account recovery module, the design question is:

> What exactly does the provider need to know to perform this step, and can the rest stay inside our own system?

For example, an SMS provider needs the destination phone number and the content to deliver. It typically does not need to know whether the account has an admin role, its balance, passkey list, or full sign-in history. A fraud evaluation service may need certain contextual features, but does not thereby need to receive passwords or recovery tokens.

NIST SP 800-63A-4 states the principle of collecting and processing only personal information necessary for identity proofing and related defined tasks. Its privacy considerations section also explains that reducing data shrinks the information susceptible to unauthorized access or misuse. [Source: NIST — Privacy Considerations](https://pages.nist.gov/800-63-4/sp800-63a.html#privacy-considerations).

This article focuses on technical design and data boundaries. Retention periods, data fields, and illustrative flows must be adjusted according to the purpose, policy, and actual capabilities of each integration.

## 2. Minimization differs from encryption or UI masking

The following measures solve different problems:

| Measure | What it solves | What it does not solve |
| --- | --- | --- |
| Send only necessary data | Reduces the amount of data crossing the provider boundary | Sent data still requires protection |
| Encryption in transit or at rest | Reduces unauthorized reading risk at certain locations | A provider with decryption access can still read the data |
| Partial UI masking | Reduces screen viewers seeing full data | Full copies may remain in APIs, logs, or exports |
| Substituting identifiers with correlation IDs | Reduces direct exposure of internal identifiers | Data can still be linked to an individual via context |
| Deleting after necessary period | Reduces how long data persists | Copies, derived data, and backups still need handling |

For example, sending an entire profile over HTTPS is still sending the entire profile. Masking a document number on a support page does not remove the full number from the API response or request history.

A design should reduce data before transmission, then protect the remaining required data. Do not use encryption to justify sending everything.

## 3. Mapping data by task

### 3.1. Name the task before selecting data fields

Tasks need to be clearly separated:

- Sending a recovery notification.
- Sending a code or link for a verification step.
- Checking identity evidence according to a chosen method.
- Evaluating a set of fraud signals.
- Assisting in handling an exception case.

A single provider may perform multiple tasks, yet each task still needs its own scope. Already using a provider for notifications does not justify also sending them ID documents or security history.

The following matrix can serve as a starting point for design:

| Integration type | Data that may be needed | Data not sent by default |
| --- | --- | --- |
| Email delivery | Destination address, template, required content variables | Full account profile, password, refresh token |
| SMS delivery | Destination phone number, content or code to deliver | Other emails, authenticator list, financial details |
| Identity verification | Evidence required for the selected verification method | Extra documents just "in case", unrelated app history |
| Fraud evaluation | Features actually used for the defined decision | Full request, full sign-in history, authentication secrets |
| Manual support | Case ID, status, data needed for the assigned task | Usable tokens, session keys, profile copies not serving the decision |

"May be needed" does not mean every integration must receive that entire column. Every field still requires a specific justification.

### 3.2. Do not confuse required data with optional data

A provider's API may support dozens of attributes. That does not prove the product needs to populate all of them.

For each field, answer:

1. Which step does this field serve?
2. If this field is omitted, which task becomes impossible or significantly less accurate?
3. Can it be replaced with less granular data?
4. Does it need to be sent immediately, or only when a processing branch genuinely needs it?
5. Does the provider retain or use this field for other purposes?

For example, if you only need to decide whether a user meets an age condition, a condition confirmation result may be preferable to returning the full date of birth. If the provider must read the date of birth to perform the check, returning less data still reduces copies in the receiving system.

## 4. Reducing data in both directions

### 4.1. Outbound direction

A common mistake is passing domain objects directly into an SDK:

```text
provider.send(accountEntity)
```

That object may contain email, roles, phone number, organization relationships, MFA configuration, and data added later. When the entity changes, the outbound payload can expand without anyone intentionally selecting fields.

There should be a dedicated mapper that includes only allowlisted fields:

```text
recovery request
    -> data needed for task
    -> dedicated DTO
    -> schema and purpose validation
    -> provider adapter
```

Do not use a rule to "serialize everything then delete known sensitive fields". That approach easily misses newly added fields. An allowlist of fields ensures unevaluated fields are not transmitted by default.

### 4.2. Inbound direction

An identity verification provider may return more data than the system needs: processed images, OCR text, facial features, addresses, or document details.

If the system only needs verification status and an evidence reference, map to a minimal result and discard extra fields from ordinary storage.

Example internal result:

```json
{
  "recoveryRequestId": "rr_502",
  "providerTransactionRef": "pv_tx_91",
  "verificationMethod": "DOCUMENT_AND_HOLDER_CHECK",
  "result": "VERIFIED",
  "completedAt": "2026-11-23T08:40:00Z",
  "evidenceReference": "evidence_308",
  "mappingVersion": "identity-result-v2"
}
```

The method name in the example is an illustrative description, not the API name of a specific service. This result still needs protection because it relates to a recovery case.

Do not store raw responses just because they are available. If investigation or dispute handling requires a portion of detailed evidence, clearly define that portion, its storage location, accessors, and separate retention period.

### 4.3. Verification results do not automatically grant recovery permission

A provider may verify that the person holding a document is the person shown on the document. That does not automatically prove that person owns a specific account.

The backend needs to check the link to the account, valid evidence, request purpose, and recovery policy. An account not originally linked to a real-world identity may have no basis to use ID documents as proof of ownership.

Therefore, a `VERIFIED` callback only updates the result of a defined step; it does not automatically remove MFA, change email, or create a full sign-in session.

## 5. Designing identifiers and data linkage

### 5.1. Prefer per-transaction correlation IDs

If a provider only needs to match a request with a callback, a transaction-specific random code can be used:

```text
Internal:
recoveryRequestId -> providerCorrelationId -> providerTransactionRef

Sent to provider:
providerCorrelationId
```

The correlation ID should not contain emails, phone numbers, usernames, tenants, or privilege semantics in human-readable form. Avoid names like:

```text
admin-nguyen-a-reset-mfa
```

A random code is also not an authentication secret simply because it is hard to guess. The callback endpoint must still authenticate the sender and check state.

The mapping table resides in the internal system, authorized on a need-to-know basis. There is no need to send primary account keys to the provider just for lookup convenience.

### 5.2. Stable identifiers require a separate justification

Some anti-fraud methods genuinely need to link multiple transactions. In such cases, a single-use code may not fulfill the task. Clearly define the required linkage scope rather than defaulting to a system-wide stable identifier.

An identifier generated via HMAC with a secret key and context separated by provider, tenant, purpose, and version can be considered. This is a technical option requiring careful key and lifecycle management.

Limitations to understand:

- Plain hashes of emails or phone numbers can be probed against guessable value sets.
- Substitute identifiers still allow a provider to link transactions if they remain stable.
- Accompanying metadata or contact addresses can reveal the user.
- Key loss or rotation can affect matching capability.
- Do not create cross-tenant or cross-provider linkability when the task does not require it.

Replacing direct identifiers reduces certain risks, but does not automatically make data anonymous.

## 6. Example minimal payload for an evaluation step

Suppose the system needs a provider to evaluate a set of signals for a request to replace a lost authenticator. An illustrative payload could look like this:

```json
{
  "correlationId": "pc_7b2f",
  "purpose": "RECOVERY_RISK_REVIEW",
  "schemaVersion": "risk-review-v1",
  "action": "REPLACE_LOST_AUTHENTICATOR",
  "features": {
    "networkNovelty": "NEW",
    "recentRecoveryChannelChange": true,
    "attemptBand": "ELEVATED"
  }
}
```

This example is only suitable if the provider's evaluation method can use those features. You cannot drop raw IPs if a specific service must use IPs to perform the selected function and still assume equivalent results.

The decision approach is:

1. Identify the data truly needed for the method.
2. Compute features internally when possible and appropriate.
3. If more granular data must be sent, document the reason and scope.
4. Do not send additional data that does not help complete the task.

The payload does not contain passwords, TOTP seeds, backup codes, session cookies, or the full account. Nor does the mapper automatically attach "convenience metadata" like admin roles or support notes.

Aggregated features can still disclose information about a user. Reducing granularity needs to be paired with purpose and retention limits.

## 7. Recovery secrets and limitations of messaging providers

### 7.1. Code-delivery providers can see the code

If a provider delivers emails or SMS containing tokens, verification codes, or tokenized links, it must receive the corresponding content to deliver to the user. You cannot claim the provider "does not know the secret" simply because the token is a random string or inside a URL.

This boundary must be recorded in the threat model:

- The provider can see the recipient and the content to deliver.
- A link containing a bearer token can grant privileges to whoever holds the link.
- Content may appear in delivery history, logs, error handling systems, or the provider's support UI.
- Code expiration in the application does not automatically delete copies of the message.

Therefore, messaging integrations require tight data scoping, appropriate access controls, and clear secret lifecycles.

### 7.2. Include only content needed for the message

A send request can include the destination address, template ID, language, correlation ID, and required variables. There is no need to attach the entire recovery history to explain why it was sent.

Notification content should be clear enough for the user to understand the action and how to respond, without exposing extra unnecessary information. For instance, a notification about a recovery request usually does not need to contain full addresses, document numbers, or names of all registered devices.

Pay attention to auxiliary features:

- Open or click tracking can generate additional data.
- Link rewriting can route tokens through another domain or system.
- Some security tools may visit links before the recipient does.
- Delivery success reports do not prove the account owner read or approved it.

For recovery links, consider template settings that disable unnecessary tracking features. Opening a link via GET should not automatically complete a sensitive change; the server needs to confirm the action and check permissions at the corresponding step.

### 7.3. Keep verification authority at the backend

A messaging provider returning `DELIVERED` only indicates delivery status according to that service's semantics. The backend remains responsible for checking codes, expiration, attempt counts, purpose, and usage state.

Do not take a successful delivery callback as sufficient proof to replace MFA. Also do not send new passwords, refresh tokens, or full sign-in sessions just so the provider can "sync state".

## 8. The adapter as the minimization enforcement boundary

An architecture can separate responsibilities as follows:

```mermaid
flowchart LR
    R[Recovery service] --> M[Purpose-based data selector]
    M --> D[DTO with allowlisted fields only]
    D --> A[Provider adapter]
    A --> P[Provider]
    P --> C[Verified callback]
    C --> N[Minimal result mapper]
    N --> E[Internal evidence and state]
    E --> R
```

The recovery service should not depend on the entire SDK response model. The adapter translates data into a dedicated schema and returns a restricted internal result.

Pseudocode:

```text
startProviderStep(recoveryRequest, providerPurpose):
    require providerPurpose is allowed for this recovery action
    require this step is authorized and still needed

    correlationId = createRandomTransactionReference()

    selectedData = selectAllowedFields(
        purpose = providerPurpose,
        source = recoveryRequest
    )

    require selectedData meets the purpose-specific schema

    persistInternalMapping(
        recoveryRequest.id,
        correlationId,
        providerPurpose,
        currentMappingVersion
    )

    sendThroughConfiguredProviderAdapter(
        correlationId,
        selectedData
    )


acceptProviderResult(providerEvent):
    verify provider authenticity and event integrity
    reject replay or invalid transaction binding
    load internal mapping by provider and correlation reference

    require mapping.purpose matches the expected step
    require recovery request still accepts a result for this step

    minimalResult = mapAllowedResultFields(providerEvent)
    save scoped verification result

    continue recovery policy evaluation
```

The illustrative code focuses on data boundaries. An implementation must also handle durability, concurrent requests, and appropriate retries.

### 8.1. Callbacks must match the right sender and right transaction

A callback with a valid signature must still be bound to the right provider, environment, tenant, transaction, and processing step. Do not allow an event from case A to update account B.

Depending on mechanisms supported by the provider, verification may involve signatures over the raw payload, timestamps, event IDs, and anti-replay windows. Do not invent signature verification methods different from the provider's contract.

Accept only event types that are actually used. Extra fields in a callback do not mean the application must store all of them. A result arriving after a request was canceled must not automatically reopen recovery either.

### 8.2. File attachments need narrow access permissions

If a provider needs to read a document, avoid granting access to an entire bucket or folder containing many users.

Document retrieval permissions can be restricted by:

- Exactly one object.
- Exactly the required operation.
- Short duration suitable for the task.
- Recipient and access mechanism controllable by the system.
- Ability to revoke or end access when no longer needed.

A signed URL can still be an access secret. Do not log it verbatim or send it to systems that do not need to know.

If a provider handles direct uploads, the system may reduce some document copies on its own side. However, the provider still receives the data and on-page SDKs may collect additional metadata. Examine the entire actual flow rather than assuming direct upload achieves minimization automatically.

Endpoints and callback addresses also need controlled configuration. Do not let user input arbitrarily choose where the system sends cases or where the adapter fetches documents.

## 9. Do not let logs, traces, and queues break data boundaries

Even when business payloads are lean, auxiliary systems can create full copies:

- HTTP clients logging request and response bodies.
- APMs storing span attributes or exceptions.
- Queues storing payloads across multiple retries.
- Dead-letter queues retaining data indefinitely.
- Support pages exporting full responses for convenient debugging.
- Agents pasting payloads into a ticket or chat thread.

OWASP recommends not logging data such as access tokens, passwords, and sensitive personal information directly; they must be excluded or appropriately protected. [Source: OWASP — Logging, Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

Log design can prioritize fields such as:

```text
recoveryRequestRef
providerName
providerTransactionRef
purpose
schemaVersion
eventType
normalizedStatus
durationBand
errorCode
```

Even these references still need authorization because they can link to internal cases. If detailed data is needed to investigate a specific incident, use a controlled evidence store rather than enabling body logging for all users.

Queue messages should also use references when appropriate. However, using references merely moves data to another location; that location still requires access controls, expiration, and deletion mechanisms.

A retry task should not hold an expired recovery code and continue emitting it. Check request state and message necessity before redelivery.

## 10. Retention, deletion, and handling copies

### 10.1. Each data layer has its own lifecycle

Verification expiration, evidence retention period, and log retention period are distinct concepts.

| Data layer | Purpose | Question that needs an answer |
| --- | --- | --- |
| Recovery token or code | Proving permission in a single step | When does it expire or get invalidated? |
| Raw evidence | Performing verification per chosen method | How long must it be kept after the outcome, and why? |
| Minimal verification result | Tracking decisions and handling disputes | Which fields are needed and for how long? |
| Operational logs | Monitoring errors and incidents | Can references be kept instead of full data? |
| Derived data | Supporting evaluation or anti-fraud | Is it still linkable to an individual or transaction? |
| Backups | System recovery | When do copies expire and what happens upon restore? |

Specific timeframes must have a rationale. Do not set a short TTL on a token and declare all recovery data has been deleted.

### 10.2. Deletion is a stateful job

Provider deletion jobs can be managed through a lifecycle:

```text
SCHEDULED
    -> REQUESTED
    -> CONFIRMED
    or RETRY_PENDING / REQUIRES_REVIEW
```

Store appropriate job references and confirmations, avoiding copying sensitive content into the deletion record itself.

An HTTP 202 may only mean the request was received. If the provider contract requires checking the outcome afterward, do not treat the intake acknowledgment as proof deletion finished.

Also understand the confirmation scope:

- Does it delete original documents and processed copies?
- Does it include OCR or derived biometric data if generated?
- Do copies remain in logs, caches, or support systems?
- What lifecycle governs backups?
- Are sub-processors or related services included in scope?

Do not assume a transaction deletion API means every copy across every system vanishes immediately. Base expectations on the service's actual semantics and document limitations.

### 10.3. Data restored from backups must be handled further

If an old backup is restored, expired data can resurface. Restore designs should re-apply deletion or restriction decisions before data returns to normal processing.

Where part of evidence must be retained under a defined exception policy, restrict the exact data, purpose, and accessors. Exceptions should not become a reason to retain entire recovery cases indefinitely.

## 11. Retries and provider failover must not unintentionally duplicate data

Suppose a request to provider A times out. The application does not yet know whether A created a transaction.

If the same document packet is immediately sent to provider B, the system may create two cases in two places while the user thinks there is only one verification step.

A design needs to determine:

- Does the provider support idempotency, and within what scope?
- Can status be queried using a transaction reference?
- When is creating a new transaction permitted?
- If duplicates were created, which one continues and which must be terminated?
- Does switching providers change the data type or processing purpose?

Idempotency reduces duplicate transactions when implemented properly, but does not automatically guarantee deleting duplicates or reconciling outcomes between two providers.

Do not use "fallback" to silently expand data scope. If a backup provider requires more detailed data, the system needs an appropriate workflow before collecting or forwarding more.

## 12. End-to-end example

Nam lost the phone with the MFA app. He still has a policy-supported recovery method, but the current request requires an additional verification step per defined procedure.

### Step 1: Select branch before collecting

The backend determines which step is truly necessary. If existing evidence is already sufficient per policy, the system does not ask for ID documents just because a verification SDK is integrated.

If a provider is needed, the system selects the specific purpose and data fields for that branch.

### Step 2: Send data by task

The notification provider receives only the destination address and content to deliver. It does not receive the identity verification file.

The verification provider receives only the evidence needed for the selected method along with a correlation ID. It does not receive passwords, TOTP seeds, or access to other documents.

### Step 3: Receive restricted results

The backend verifies the callback, matches the transaction, and saves a minimal result. The result is used as scoped evidence in the recovery decision.

The backend does not automatically create a full session just because the provider returned `VERIFIED`. It still checks account linkage, request status, and remaining conditions.

### Step 4: Conclude and handle lifecycle

After the request concludes, temporary tokens and permissions are handled per their lifecycles. Evidence, results, and logs are retained or deleted according to each defined purpose.

If the provider only acknowledged deletion without confirming completion, the job continues to be tracked. Deletion failures must be handled further; do not mark success simply because the business recovery finished.

## 13. Common design mistakes

| Mistake | Consequence | Appropriate design direction |
| --- | --- | --- |
| Serializing the entire account entity | New fields may automatically be sent externally | Purpose-based DTO with an allowlist of fields |
| Populating every optional SDK field | Increases data without task justification | Populate only fields needed for the selected method |
| Using email as correlation ID | Exposes identifier directly and enables easy linkage | Random transaction code, mapped internally |
| Using one system-wide pseudonym | Creates linkability beyond purpose | Separate scopes when stable identifiers are needed |
| Assuming HTTPS equals sufficient minimization | Provider still receives all data | Reduce content before transmission |
| Storing the entire verification response | Creates extra copies of documents and derived data | Map minimal results, separate evidence needing retention |
| Successful callback automatically removes MFA | Single-step result is elevated to recovery authority | Check account binding and internal policy |
| Logging request bodies in APM | Data spills into observability systems | Log events and references per restricted schema |
| Treating expired tokens as deleted data | Copies of messages or cases still persist | Manage expiration and retention separately |
| Switching providers immediately on timeout | Creates duplicate cases in multiple places | Reconcile status and design explicit fallback |
| Sending deletion request then stopping tracking | Actual deletion outcome is unknown | Stateful deletion jobs, retries, and confirmation |
| Collecting extra data "for possible future use" | Expands purpose and leak surface | Determine need before collecting |

## 14. Self-check questions

1. What does an SMS provider genuinely need to know? Why can we not say the provider does not see the code if it delivers that very code?
2. When is a per-transaction correlation ID enough, and when does a stable identifier require separate justification?
3. If a provider returns document images and OCR data while the system only needs verification outcome, which parts should be kept?
4. Why does passing document verification not automatically prove ownership of a pseudonymous account?
5. To which auxiliary systems can even a minimal payload still be copied?
6. How can a timeout before receiving a transaction ID cause data duplication?
7. How does a "deletion request received" response differ from confirmed deletion completion?
8. After restoring a backup, what must the system do with expired data?

An integration meeting minimization goals must specify purpose, minimal data in each direction, access permissions, lifecycle, and deletion confirmation scope. Data unnecessary for the task should remain outside the provider boundary from the start.
