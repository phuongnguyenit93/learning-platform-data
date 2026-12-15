# Push Notifications Containing Personal Data

Push notifications allow mobile applications to alert users about messages, orders, appointments, transactions, or security events even when the app is closed. However, notifications can appear on the **lock screen**, smartwatches, car displays, notification history, and shared devices. If the title or body contains personal information, an unauthorized person can read it without unlocking the app.

In the **Mobile Applications and Devices** chapter of the **Data Protection and Privacy** module (`SECURITY_DATA_PROTECTION_PRIVACY`), this lesson applies **Privacy by Design** across the entire notification lifecycle: defining sending purposes, minimizing payload data, controlling display, respecting user choices, managing device identifiers, retention, deletion, and conducting privacy impact assessments.

After studying this lesson, you will be able to:

1. Identify leakage pathways for personal data through push notifications and receiving devices.
2. Design minimal payloads, post-authentication content retrieval flows, and sensitivity-based display policies.
3. Manage notification permissions, privacy preferences, push tokens, devices, and accounts across state changes.
4. Build test cases to detect data exposure when the device is locked, logged out, switched between accounts, or using secondary devices.

## 1. Why Are Push Notifications a Privacy Risk Surface?

An API may require login before returning personal data; however, **push content is delivered to the operating system before the app verifies who is looking at the screen**. This differs from UI screens displayed only after the user unlocks and authenticates.

Examples:

- A healthcare app sends: "Your [test name] lab result is ready". The test name alone can reveal highly sensitive information even without the numeric result.
- A finance app displays: "Account received 25,000,000 VND from [sender name]". Bystanders can see financial details and transaction relationships.
- A customer support app sends: "Nguyen A's claim regarding [private issue] has been approved". Content may appear on a shared staff device.
- A device is logged into sequentially by two accounts. The push token remains bound to the old account, causing the previous user's notifications to appear for the next user.

For better safety, the app can show a generic alert such as "You have a new update in the app", and fetch details only when the user opens the app with a valid session authorized for that specific object.

### Places Where Content May Appear

| Surface | What Can Be Exposed? | Design Implications |
|---|---|---|
| **Lock screen** | Title, preview body, app name, sender, timestamp. | Do not include sensitive data in title, body, or default preview text. |
| **Wearables / Car displays** | Content may be forwarded, read aloud, or shown on secondary devices. | Do not assume only the phone holder sees the notification. |
| **Notification center / history** | Notifications remain visible after business state changes or logout. | Clear notifications when possible; do not treat notification deletion as guaranteed data retraction after display. |
| **Shared device / Account switch** | Pushes from old account delivered to current user. | Bind tokens with binding versions to accounts; unbind tokens on logout/account switch. |
| **Push delivery infrastructure** | Payloads pass through backend, push providers, and operational layers. | Minimize fields, restrict logs and access, govern vendors. |
| **Testing and debugging** | Push content saved in logs, analytics, crash reports, or screenshots. | Use synthetic data; mask or omit payloads containing personal data. |

**Absence of direct identifiers does not equal harmlessness.** An app name, "New notification from Clinic", event type, or delivery timestamp is sometimes enough to infer personal information. Appropriate visibility must be based on **contextual sensitivity**, not merely whether the payload contains a full name or phone number.

## 2. Understanding the Push Notification Data Flow

A typical system includes the mobile app, business backend, notification orchestration service, push provider (e.g., APNs on Apple ecosystems, FCM on Google ecosystems), and the recipient's OS/device.

```mermaid
flowchart LR
    A[Business Service] -->|Business event| B[Notification Orchestrator]
    C[Preference / Policy Store] -->|Purpose, choices, sensitivity| B
    D[Device Registry] -->|Valid token and account binding| B
    B -->|Minimal payload| E[Push Provider]
    E -->|Notification transport| F[OS / Device]
    F -->|Generic alert| G[User]
    G -->|Opens app| H[Authenticated App]
    H -->|Authorized API| A
```

Three data categories must be distinguished in this flow:

1. **Routing data:** push tokens, app/device identifiers, and delivery registration details. A token does not necessarily contain a username, yet becomes personal data when linked to an identifiable account or device; protect contextually.
2. **Orchestration data:** event type, internal notification ID, expiry time, priority, channel preference. Even metadata can reveal an individual's behavior or status.
3. **Display data:** title, body, images, sender name, and preview content. This is most exposed while the screen is locked.

**HTTPS/TLS does not solve the entire problem.** Transport encryption protects messages in transit but does not prevent legitimate notifications from showing to onlookers, being stored in OS history, or forwarding to companion devices. Do not assume push services provide end-to-end encryption for application personal data.

## 3. Classify Notifications by Risk Before Designing

Not all notifications need the same display behavior. Classify **what information is actually revealed** and the impact if a stranger sees it.

| Illustrative Group | Example | Recommended Approach |
|---|---|---|
| **General, low-sensitivity info** | "New app version available". | Can display general content if serving a legitimate purpose. |
| **User-linked events** | Order delivered, appointment changed. | Default to neutral reminders; allow details only per appropriate user preference and risk policy. |
| **Private or sensitive data** | Health record contents, balances, ID numbers, message contents, legal matters. | Do not embed details in default pushes; open app and authenticate to view. Consider not sending pushes at all if the app/event name alone reveals info. |
| **Security information** | Unusual login alert, transaction confirmation request. | Use clear yet minimal alerts; open a separate authentication flow. Never put passwords, OTPs, or recovery secrets in preview notifications. |

Sensitivity must be assessed alongside **social and device context**. "Your appointment tomorrow" may be relatively low sensitivity in a personal calendar app, yet highly sensitive in a specialty clinic app. Options allowing detailed content display should be clearly explained and must not inadvertently bypass mandatory product safety policies.

## 4. Designing Payloads Using Data Minimization

### 4.1. Example to Avoid

Sending a payload like the one below to push infrastructure places personal data where it is easily displayed and copied:

```json
{
  "notification": {
    "title": "Appointment for Nguyen Van A",
    "body": "Specialty X visit at 09:00 on 03/12 in Room 12"
  },
  "data": {
    "fullName": "Nguyen Van A",
    "appointmentType": "Specialty X",
    "patientCode": "PAT-000123",
    "phoneNumber": "0900000000"
  }
}
```

This example uses **synthetic data**. The issue is not limited to the displayed `notification` fields: `data` fields also reach the device and can enter memory, logs, extensions, or other app code. Hiding UI notification content does not erase data already delivered in the payload.

### 4.2. Data-Minimized Example

A minimal message can contain a neutral reminder and an opaque reference ID revealing no content:

```json
{
  "notification": {
    "title": "You have a new update",
    "body": "Open the app to view details."
  },
  "data": {
    "eventType": "secure_inbox_update",
    "notificationRef": "n_8d4f3a1c"
  }
}
```

`notificationRef` is a random, unguessable reference with an appropriate lifecycle, **not proof of authorization**. The app uses it solely to navigate/locate the record; the backend must verify the auth token, object-level authorization, current account, and access purpose before returning details. If someone copies the reference ID, having that ID alone must never grant read access.

This example illustrates **logical structure**; field names, notification/data delivery, and rendering vary across platforms, SDKs, and app states. Do not rely on the app intercepting and modifying payloads before OS display: notifications are often presented directly by the OS when the app is backgrounded or terminated.

### 4.3. Choosing Between Display Notifications and Data-Only

- **Display push:** suitable for neutral prompts requiring the user to open the app for details. Content may still reveal that the user uses the app.
- **Data-only / silent push:** can signal the app to sync state, but is not a secret channel for transferring sensitive data. Platforms may throttle, delay, or decline to wake the app depending on configuration, battery, and system state.
- **Locally generated notifications after fetching data:** still risk appearing on the lock screen or companion devices. Apply the same content minimization and display rules.
- **Not sending a push:** a valid option if the mere existence of a notification harms privacy or if the user disabled the channel.

For sensitive data, the reliable pattern is **neutral alert → user actively opens app → authentication/authorization → fetch details from server**, rather than pushing full content to the device and trying to mask it afterward.

## 5. Display Policy: Lock Screen, Previews, and Companion Devices

Operating systems offer settings such as allowing notifications, lock screen visibility, summaries, hiding previews, or forwarding to wearables. However, option names and scope vary by OS version and user configuration.

Therefore, app design should:

1. **Default to safe:** lock screen content must be neutral; sensitive data appears only inside authorized app screens.
2. **Explain options:** if the product lets users enable detailed previews, clearly describe bystander exposure risks; restrict this option based on data policy and sensitivity.
3. **Do not rely on lock state:** backends usually cannot know for sure who is looking at a device when a push renders. Do not assume a device is "safe" because biometrics are enrolled.
4. **Account for paired devices:** test with smartwatches, hands-free kits, car screens, and notification sync modes if supported by the product/platform.
5. **Watch grouped notifications:** group counts and labels, images, sounds, icons, or sender names can still create privacy inferences; reduce context exposure when needed.
6. **Evaluate action buttons:** do not place sensitive actions such as "Approve Transfer", "View Record", or "Consent to Data Sharing" solely as notification actions without identity and processing checks.

For instance, an app may offer an "Open App" button on a transaction alert, while confirming or editing the transaction must occur inside an authenticated and authorized flow. **A single tap on a notification is not valid consent for arbitrary downstream data processing.**

## 6. Notification Permissions, User Choices, and Processing Bases

Separate three concepts:

- **OS notification permission:** allows the app to display notifications on the device per platform mechanisms.
- **In-app preferences:** users choose notification categories (reminders, transaction updates, marketing...), delivery channels, and appropriate preview levels.
- **Personal data processing basis/conditions:** determined by purpose and applicable regulations; may include consent where required, alongside transparency and data subject rights obligations.

A user tapping "Allow Notifications" **does not automatically mean** they consent to using data for advertising, profiling, or third-party sharing. Conversely, enabling an in-app preference does not guarantee OS display permission. Send only when applicable conditions are met and the channel can receive.

A clear design should provide:

| Preference | Purpose | Design Requirement |
|---|---|---|
| Service-essential notifications | Report request status, transactions, task reminders. | Minimal content; clear categorization; consider fallback channels if push is off. |
| Marketing notifications | Promotions or personalized content. | Separate from other groups; check usage conditions and user choice before each send. |
| Preview content | Allow richer detail in notifications if policy allows. | Safe default and clear explanation of lock screen/companion device risks. |
| Manage receiving devices | View or stop sending to registered devices. | Allow unbinding devices and reflect state updates promptly. |

If processing conditions change—e.g., user withdraws consent where consent is the applicable basis—the system must enforce it per effective policy: update server-side preferences, halt pending jobs when required, and handle queued tasks. **Never label marketing notifications as "transactional" to bypass user preferences.**

## 7. Push Tokens, Multi-Device, and Account Switching

A push token is a routing address issued by a provider/OS for an app installation on a device. Tokens can rotate; never use them as permanent user identifiers or authentication credentials. When mapping tokens to accounts, protect tokens and bindings as personal-linkable data.

### Device Registration Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Unregistered
    Unregistered --> Registered: Valid login and registration
    Registered --> Rotated: Platform issues new token
    Rotated --> Registered: Update binding, invalidate old token
    Registered --> Paused: Category disabled / condition revoked
    Paused --> Registered: Re-enabled under valid conditions
    Registered --> Revoked: Logout / remove device / switch account
    Paused --> Revoked: Remove device
    Revoked --> Unregistered: Stop routing and purge binding
```

At minimum, each binding requires an account ID, app installation ID, token, status, registration/update timestamps, and a binding version or equivalent concurrency key. Avoid storing unneeded device identifiers or using device fingerprinting to track outside stated purposes.

**On login:** bind the token to the account only after the backend authenticates the session and checks registration policy. Never let the client declare a token "belongs to account B" via an unverified `accountId`.

**On token rotation:** update the mapping, unbind the old token, and handle provider responses indicating invalid tokens. Never blindly broadcast to every token historically associated with an account.

**On logout or account switch:** revoke the old account's token binding **before** allowing the new account to use the current registration; stop scheduled sends, clear relevant in-app caches, and remove local notifications where the platform permits. In offline cases, the server must detect invalid binding/account versions.

**On lost or replaced device:** users should have a way to manage registered receiving devices. Revocation workflows must update the backend and stop sending to the corresponding token.

**Important limitation:** revoking a token stops future sends once the change is processed; it cannot guarantee recall of notifications already accepted by the provider, delivered to the device, or read by someone else. Therefore, **safe payload design from the start** is a mandatory control that cannot be replaced by post-incident deletion.

### Preventing Misdelivery From Delayed Jobs

A job created while account A was logged in may be processed by a worker after the device switched to account B. If the queue embeds the old token directly, delayed delivery causes a leak.

Solutions include:

1. When creating jobs, store **target account, event type, purpose, reference ID**; avoid embedding personal data payloads or treating tokens as static.
2. Immediately before sending, re-verify preferences, processing conditions, account status, and **current** token bindings.
3. For each send, use the binding version to detect token reassignment; abort sending if conditions no longer match.
4. Set appropriate expiry (TTL) for notifications; avoid delivering stale alerts after days offline. Provider TTL, collapsing, and cancellation depend on platform/provider and do not replace app-side controls.
5. Verify at notification open time: does the current session still have permission to view the record, does the record still exist, and is the usage purpose valid?

## 8. Designing a Privacy-by-Design Delivery Service

Each notification type should have a **privacy contract** stating purpose, sensitivity, allowed fields, recipients, channels, preview level, sending conditions, and retention/deletion duties. Business services emit notification type codes and business references to the orchestrator rather than manually assembling personal content into payloads.

Illustrative contract example:

```yaml
notification_type: secure_document_ready
purpose: notify_user_of_requested_document
recipient: authenticated_document_owner
sensitivity: high
allowed_push_fields:
  - generic_title
  - generic_body
  - opaque_notification_ref
disallowed_push_fields:
  - full_name
  - document_title
  - document_contents
  - identification_number
default_preview: generic
requires_current_device_binding: true
requires_pre_send_preference_check: true
detail_access: authenticated_api_with_object_authorization
audit_mode: metadata_only
retention_policy_ref: NOTIFY-RETENTION-01
owner: notification-platform-team
```

Keys in this example are **design conventions**, not standard APNs/FCM schemas. `NOTIFY-RETENTION-01` is an illustrative ID pointing to an approved organizational retention policy.

### Safe Sending Flow

```mermaid
sequenceDiagram
    participant S as Business Service
    participant N as Notification Service
    participant P as Privacy / Preference Policy
    participant R as Device Registry
    participant X as Push Provider
    participant A as App
    S->>N: Event type + object + recipient
    N->>P: Check purpose, rights, sensitivity, choices
    P-->>N: Decision and allowed template
    N->>R: Lookup active token bindings
    R-->>N: Token + binding version
    N->>N: Re-verify conditions just before send
    N->>X: Neutral payload + reference
    X-->>A: Display generic notification
    A->>S: User opens app, authenticates, accesses object
    S-->>A: Details after authorization check
```

Server-side pseudocode example:

```text
function sendPush(event):
    contract = catalog.get(event.type)
    assert contract is approved

    recipient = resolveAuthorizedRecipient(event, contract)
    if recipient is none:
        return SKIPPED

    for each binding in deviceRegistry.activeBindings(recipient):
        decision = privacyPolicy.evaluate(
            recipient, event, contract, currentPreferences(recipient)
        )
        if decision != ALLOW:
            continue

        if not deviceRegistry.isCurrent(binding, recipient):
            continue

        payload = renderGenericPayload(contract, createOpaqueReference(event))
        assert payload.fields subset_of contract.allowed_push_fields
        sendToProvider(binding.token, payload, safeExpiry(contract))
        auditMetadata(event.type, recipient, binding.id, contract.version)
```

This pseudocode illustrates the concept and does not cover all concurrency, network error, or provider differences. Production implementations must handle **race-safe state transitions and version invalidation** across logout, preference updates, and notification workers. Never log full tokens or sensitive data in error messages/traces; use protected internal IDs for observability and investigation.

## 9. Logs, Push Providers, and Retention Limits

Beyond what renders on the device, review data recorded at backends, brokers, queues, token stores, observability systems, and external providers.

| Location | Collect Minimally | Do Not Store by Default |
|---|---|---|
| **Notification Service** | Event ID, notification type, delivery status, policy version, timestamp, correlation ID. | Bodies containing names/addresses/event details, raw payloads in logs. |
| **Device Registry** | Routing tokens in protected form, necessary account bindings, status, update times. | Detailed device fingerprints unneeded for delivery. |
| **Queue / DLQ** | Event references and minimal data for safe retry, expiration time. | Full customer profile copies or sensitive content stored indefinitely. |
| **Metrics / Analytics** | Total sent, failures, latency, aggregated trends by notification type. | Identifying info tied to every view/click when not strictly necessary. |
| **Push Provider** | Minimal payload/routing per platform capabilities. | Detailed personal data unnecessary for delivering the alert. |

When assessing push providers, identify data processing roles, accessible data, data transfer scope, safeguards, retention, logs, and request/incident response procedures per agreements and applicable law. **Never claim a provider deletes every copy immediately** without evidence from service specifications and binding agreements.

Retention periods differ across active tokens, pending jobs, operational logs, aggregated reports, and incident evidence. Policies must state start/end triggers, access rights, deletion or masking mechanisms, and valid exceptions; do not apply an arbitrary single TTL to all data classes.

## 10. Real-World Scenario: Switching Accounts on a Family Phone

**Context:** A phone is shared alternately by two family members. Account A previously logged into a health app. After A logs out, B logs in. A "Lab results ready" notification job created earlier is only now dispatched. We must ensure B never sees A's content.

**Risk Analysis:**

1. If the queued job holds a token bound to A without re-checking, the notification may appear while B uses the phone.
2. If the body contains a condition, test name, or record content, even a single lock screen display constitutes a significant data breach.
3. Even with a neutral body, the app name and notification frequency can sometimes allow observers to infer A's activity.

**Design Approach:**

- When A logs out, the server revokes A's token binding; when B logs in, a new binding is verified for B.
- Workers look up active tokens **at send time**, verifying account ownership and binding version.
- Notifications default to generic reminders; particularly sensitive cases may suppress pushes entirely per preference/policy.
- When B taps an old notification remaining in history, the app checks authorization under account B and refuses to load A's data.
- Clear local notifications upon account switch if supported by the platform, while recognizing that previously displayed alerts cannot be "recalled" from viewers' memories or screenshots.

**Expected Outcome:** A no longer receives pushes on the revoked device binding; B cannot use old notifications to open A's data; late sends are detected and dropped. Offline scenarios where the device disconnected before revocation require separate testing, as delivery can occur after a send request has left the server.

## 11. Privacy Testing for Push Notifications

Testing cannot stop at verifying notifications appear on time. Test across **device, account, permission, network, and data states**.

| Test Scenario | What to Verify |
|---|---|
| Lock screen, unlocked device, app backgrounded/terminated | No sensitive fields in title, body, preview, sound, image, or displayed content. |
| Smartwatch / car / paired devices (if applicable) | Reveals no more info than permitted by app display policy. |
| OS notification permission disabled | App handles state properly without claiming notifications were seen. |
| Marketing notifications disabled in-app | No marketing sends after preference takes effect; queued jobs handled properly. |
| Account A logs out, Account B logs in on same device | No further pushes for A routed to current binding; tapping old alert cannot access A's data. |
| Token refreshed or reported invalid by provider | Registry updates/unbinds routing accurately without duplicate wrong bindings. |
| Device offline, worker retries, TTL expires | Does not deliver stale data at the wrong time; avoids excessive duplicates and respects policy. |
| Preferences changed or basis revoked pre-send | Re-checked right before send; does not trust stale decisions in queue. |
| Attempting to guess reference ID or use another session | API refuses details when unauthorized despite holding notification reference. |
| Network/SDK error, debug enabled, crash report triggered | Tokens, payloads, and personal data are not copied into logs/crash reports. |
| Data edited/deleted after send was scheduled | Push does not re-expose old content; opening app shows current state per permissions. |

For test automation, use synthetic accounts and test data, configuring filters to detect forbidden fields (e.g., IDs, emails, phone numbers) in payloads. Regex checks catch only part of the issue: "Your specialty record" can still leak context without containing phone/email patterns.

### Useful Operational Metrics

- **Schema-violating notification rate:** payloads containing non-allowlisted fields divided by total checked payloads.
- **Post-revocation send rate:** evidenced sends to invalidated token bindings, requiring investigation and an extremely low control target.
- **Preference propagation latency:** time from user preference change until sending jobs reflect the new state.
- **Stale job drop rate:** events exceeding TTL or mismatched account ownership dropped before send.
- **Display surface test coverage:** lock screen, multi-account, companion devices, offline, notification history, and background modes.

Metrics are valuable only if they avoid creating excessive user behavioral tracking. Prefer aggregated counts and store details solely for authorized investigations.

## 12. Pre-Release Practice Checklist

- [ ] Each notification type has a defined purpose, owner, sensitivity level, and display policy.
- [ ] Payloads exclude full names, phone numbers, addresses, financial/health data, or private content unless strictly necessary.
- [ ] `data` fields are scrutinized just like `notification` fields; data-only is not treated as automatically safe.
- [ ] Notifications carry only minimal references; target APIs authenticate and enforce object-level authorization when opened.
- [ ] OS display permission is distinguished from in-app preferences and data processing conditions.
- [ ] Mechanisms exist to handle logout, account switching, token rotation, lost devices, and preference revocation.
- [ ] Queued/retry jobs re-verify account binding, authorization, and expiry before sending.
- [ ] Lock screen, notification history, wearables, and terminated-app rendering have been assessed.
- [ ] Tokens, payloads, logs, queues, and provider copies are protected, access-controlled, and retention-managed.
- [ ] Test scenarios exist for misdelivery or notification exposure, along with investigation and remediation procedures.

### Self-Check Questions

1. Does a user allowing OS notifications mean they consented to personalized marketing pushes? Why or why not?
2. Why is hiding lock screen content insufficient if the payload still carries sensitive data inside the `data` field?
3. When Account A logs out and B logs in on the same phone, what must the push worker verify right before sending?
4. Why must a reference code inside a push never be treated as proof of authorization to access data?
5. What details can still expose private context even when a notification displays neither a name nor a phone number?

Push notifications are a convenient touchpoint, yet sit outside the full control of in-app screens. Effective privacy protection therefore starts **before sending**: choose the right purpose, minimize payload data, verify device bindings and recipient permissions, and ensure details are only viewed through authenticated and authorized app flows.
