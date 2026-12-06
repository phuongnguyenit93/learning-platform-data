# Impact of Network Switching, Background Tabs, and Closing the Browser

RSocket running in a browser typically uses WebSocket as its transport. This connection is affected by network changes, battery-saving policies, timer throttling, page lifecycle events, and users closing tabs or the browser. An active connection does not mean it will stay alive continuously when a device switches from Wi-Fi to cellular, a tab moves to the background, or the operating system suspends the browser.

Web applications must treat an RSocket connection as an interruptible resource. When the connection drops, the client must determine whether the previous session can be resumed or a new session must be created, restore required subscriptions, and synchronize business state from a cursor/checkpoint. For commands with side effects, retries must keep the same idempotency key so they are not executed repeatedly.

## 1. RSocket in the Browser and Transport Limitations

JavaScript running in a browser cannot open arbitrary TCP sockets like a Java server application. Browsers provide the WebSocket API, so an RSocket client in the browser typically connects to an RSocket server via WebSocket or a gateway that supports WebSocket.

```text
Browser tab
  JavaScript application
       |
       v
  RSocket client library
       |
       v
  Browser WebSocket API
       |
       | WSS / TLS
       v
  WebSocket endpoint / gateway
       |
       v
  RSocket server
```

This has several consequences:

- The connection depends on the WebSocket handshake, the underlying TCP network, and proxy/firewall policies.
- HTTPS pages should connect using `wss://`; mixed content may be blocked by the browser.
- Browsers do not allow JavaScript to set arbitrary HTTP headers in the WebSocket handshake like a general HTTP client. Authentication typically requires protected cookies or RSocket authentication metadata depending on the system design.
- The browser and operating system decide when a tab is throttled or suspended. JavaScript cannot instruct the OS to keep a tab running at all times.
- Support for WebSocket, page lifecycle, and network-observation APIs varies across browsers, versions, and platforms.

Do not assume that because an RSocket server supports TCP, a browser can connect directly to that TCP port. The browser needs a transport supported by browsers, most commonly WebSocket.

## 2. When Switching Networks, the Existing WebSocket Can Drop

For example, a user opens a dashboard on Wi-Fi and then switches to cellular data. The IP address, network route, NAT mapping, or link may change. An existing WebSocket is typically bound to an established TCP connection; it does not automatically migrate to the new interface simply because the device regains Internet access.

```text
Before network switch:
Browser -- Wi-Fi / TCP connection A -- WebSocket -- RSocket server

Switching Wi-Fi to cellular:
Browser --X connection A is no longer operating reliably
        
Afterwards:
Browser -- cellular / TCP connection B -- new WebSocket -- server
```

In some cases, the old connection closes quickly and emits `close`; in other cases, it can become half-open: the client or server does not realize the peer is gone until keepalive or a timeout detects it. Therefore, the application must handle both immediate errors and silent connections that no longer transfer data.

If the network changes while the old link continues working, the application can keep using that connection. There is no need to close the connection merely because an API reports a network type change; rely on actual transport status and errors from the RSocket runtime.

## 3. `online` and `offline` Are Only Advisory Signals

Browsers emit `online` and `offline` events and expose `navigator.onLine`. These signals are useful for adjusting the user experience, but they do not prove that the application's RSocket endpoint is reachable.

For example:

```javascript
window.addEventListener("offline", () => {
  showConnectionHint("Device is offline");
});

window.addEventListener("online", () => {
  showConnectionHint("Network appears to be back");
  scheduleReconnect();
});
```

`navigator.onLine === true` may simply mean the browser has an active network interface. DNS, VPN, captive portals, proxies, or the target server may still be unreachable. Likewise, `offline` does not tell you the exact moment the RSocket connection broke.

The Network Information API such as `navigator.connection` can provide connection type or estimated performance info in some browsers, but support is uneven. Do not make this API a mandatory condition for the application to work. Treat it as a hint for UI or data quality selection.

**Rule:** `online` can trigger a connection attempt; mark the session as connected only after the WebSocket/RSocket handshake succeeds.

## 4. Background Tabs and Timer Throttling

When a user switches to another tab or minimizes the browser, the page typically transitions to the `hidden` state. The browser may throttle timer frequency, batch callbacks, or pause certain work to save battery and CPU.

This affects realtime applications:

- JavaScript-managed heartbeats may run later than expected.
- Message processing and UI updates may be delayed.
- Reconnect/backoff timers do not fire at exact scheduled intervals.
- Some mobile browsers may suspend the entire page when another app takes the foreground.
- When the page resumes, callback queues or connection state may already be stale.

Do not set a heartbeat too short under the assumption that browser timers are always accurate. If the server closes connections for missing keepalive within a window shorter than background tab throttling, the application may trigger unnecessary reconnects.

Use the Page Visibility API to detect whether the page is visible or hidden:

```javascript
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "hidden") {
    pauseExpensiveUiWork();
  } else {
    refreshVisibleData();
    verifyRSocketConnection();
  }
});
```

You do not necessarily have to close RSocket every time a tab becomes hidden. If the connection remains useful and the server allows it, you can keep the connection open while reducing UI work. When the tab returns to `visible`, verify the transport and resynchronize data before presenting realtime state as current.

## 5. Mobile Background and OS Browser Suspension

On mobile devices, when the user switches to another app, locks the screen, or enables battery saver mode, the OS may freeze or terminate the browser process. The page may not get enough time to run cleanup, send a close frame, or save its latest state.

You cannot rely on JavaScript timers to guarantee that an RSocket connection stays alive continuously while the browser is in the background. If the product must deliver notifications when the page is inactive, consider platform-appropriate background mechanisms such as push notifications; WebSocket/RSocket inside a suspended tab is not a reliable background service.

When the browser is reopened:

1. Check whether the current connection object is still valid.
2. If the transport is closed or unresponsive, transition to reconnect.
3. Attempt resume if both runtime and server support it and the session is still within its retention window.
4. If resume does not succeed, create a new RSocket session.
5. Restore subscriptions and cursors at the application layer.
6. Reconcile pending commands using idempotency keys.

## 6. Page Lifecycle: `hidden`, `pagehide`, `pageshow`, and `freeze`/`resume`

Lifecycle events provide signals about document state. They can help applications throttle activity, save checkpoints, or restore UI, though not all are supported uniformly across browsers.

| Event/state | Meaning | Appropriate usage |
|---|---|---|
| `visibilitychange` | Document transitions between visible and hidden. | Pause heavy polling/UI work; verify connection when visible again. |
| `pagehide` | Page is leaving the document or entering the back-forward cache. | Perform synchronous cleanup, mark local state; do not rely on long async work. |
| `pageshow` | Page is displayed, either fresh load or restored from BFCache. | Check `event.persisted`, verify connection, and refresh data. |
| `freeze` / `resume` | Some browsers emit signals when a page is frozen and resumed. | Pause background work and re-verify session on resume; check browser support. |
| `beforeunload` | Page is about to unload in some scenarios. | Use only to warn before leaving when truly needed; do not use as reliable network cleanup. |

Example using `pagehide` and `pageshow`:

```javascript
window.addEventListener("pagehide", (event) => {
  saveLocalCheckpoint();
  markConnectionAsPossiblyStale();

  // event.persisted indicates the page may enter BFCache.
  // Do not wait for an async network request here.
});

window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    verifyRSocketConnection();
    refreshVisibleData();
  }
});
```

On normal tab closure, `pagehide` may fire; if the browser crashes, the process is killed, or power is lost, no handler is guaranteed to run. Server design must independently detect dead connections via timeout/keepalive and clean up sessions afterward.

## 7. Why Not Rely on `beforeunload` to Close RSocket?

`beforeunload` is not a reliable hook for asynchronous work. Browsers may skip firing the event in several process-termination scenarios; even when it runs, execution time is restricted and network operations are not guaranteed to finish.

Avoid writing critical logic like:

```javascript
window.addEventListener("beforeunload", async () => {
  await rsocketRequester.rsocket().then(socket => socket.dispose());
});
```

Browsers do not wait for arbitrary promises to settle before closing a document. Calling `dispose()` can help in an intentional cleanup flow while the application still has time, but `beforeunload` cannot serve as a guarantee that the server always receives a close signal.

If you want to close the connection when the user explicitly logs out or leaves a screen, do so in the UI handler while the page is still active. When a tab is killed unexpectedly, let the server detect it via keepalive timeout and apply its session cleanup policy.

`navigator.sendBeacon()` sends small HTTP payloads on a best-effort basis; it does not send RSocket frames over WebSocket and does not replace the close/resume protocol. `fetch(..., { keepalive: true })` is likewise an HTTP request, not a way to continue a WebSocket session.

## 8. Impact on RSocket KEEPALIVE

RSocket uses `KEEPALIVE` frames for peers to check connection liveness and optionally confirm received positions in sessions with resumption. The RSocket runtime typically manages keepalive per client/server configuration.

In a browser, keepalive can be affected when the JavaScript event loop is throttled or suspended. If the runtime relies on JavaScript timers to emit keepalive frames, frames may fail to fire on schedule while the tab is frozen. The server may conclude the peer is lost once the timeout expires.

When choosing keepalive interval and lifetime, consider:

- How long background tabs may be throttled.
- How long mobile OSes may suspend browsers.
- Cellular network latency and brief signal dropouts.
- Proxy/load balancer/WebSocket gateway timeouts.
- Battery and bandwidth cost if keepalive is too frequent.

Do not extend `lifetime` indefinitely to mask dead connections. Overly long timeouts force the server to hold sessions and resources longer; overly short timeouts increase spurious reconnects. Measure on target browsers and devices.

## 9. Resuming an RSocket Session After Transport Interruption

When the transport drops, a new connection does not automatically continue the previous session. Connection resumption only works if:

1. Both client and server support, enable, and negotiate resumption.
2. The client has the resume token/state required to identify the session.
3. The server still retains the session and replay buffer within the allowed window.
4. Exchanged positions allow replaying the missing frames.
5. The client runtime can execute resume over the new transport.

High-level sequence:

```text
Browser tab                         RSocket server
    |                                      |
    | WebSocket drops due to network change|
    X                                      X
    |                                      |
    | open new WebSocket                   |
    |                                      |
    | RESUME (token + receive position) -->|
    |                                      | locate session and replay buffer
    |<------------- RESUME_OK -------------|
    |                                      |
    | replay missing frames                |
    |<========== session continues =======>|
```

If resume succeeds, the runtime can restore active streams at the protocol state level. If the session expired, the replay buffer lacks enough data, or the token is invalid, resume is rejected and the application must start a new session.

Not every RSocket JavaScript version or browser client supports resumption in the same way. Verify the capabilities of the specific library, server configuration, and transport-reconnect behavior; do not infer from the RSocket protocol defining `RESUME` that your client library implements it completely.

## 10. Resume Does Not Replace Application State Recovery

Even when RSocket resume succeeds, UI state and business data still need management at the application layer. If resume fails or the user reloads the tab, the client may need to reopen subscriptions.

A useful mental model:

```text
Transport/session state
  - WebSocket connection
  - RSocket session / resume token
  - stream state and frame positions

Application state
  - subscription intent
  - last processed event cursor
  - pending commands + idempotency keys
  - current view/model state
```

Transport state can vanish on page reload or session expiration. Important application state should be persisted separately, for instance in IndexedDB or a server-side session store. When starting a new session, the client uses the cursor to request subsequent events after the processed position.

Example subscription request with cursor:

```javascript
const cursor = await loadLastProcessedCursor("device-42");

const subscription = await openRSocketStream({
  route: "devices.events",
  data: {
    deviceId: "device-42",
    afterCursor: cursor
  }
});
```

This is pseudocode illustrating the application contract; actual APIs depend on the RSocket JavaScript client and codec in use. The server must support querying events by cursor or an equivalent business replay mechanism.

Update the cursor only after an event has been processed successfully on the client. If you save the cursor before UI updates or local persistence finish, a crash can lose unprocessed events. If you save the cursor afterward, an event may be replayed on a mid-flight crash; consumers must be idempotent to handle duplicates safely.

## 11. Reconnecting with Exponential Backoff and Jitter

When resume is unavailable or rejected, the client creates a new connection/session. Do not reconnect continuously in a tight loop; doing so can trigger connection storms when the server or network is struggling.

Exponential backoff progressively increases wait time between attempts:

\[
delay_n = \min(maxDelay, baseDelay \times 2^n) + jitter
\]

Example schedule:

| Attempt | Illustrative base delay |
|---:|---:|
| 1 | 500 ms |
| 2 | 1 s |
| 3 | 2 s |
| 4 | 4 s |
| 5+ | Up to 30 s |

Random jitter prevents clients from reconnecting simultaneously once the network or server recovers.

A reconnect strategy should:

- Cap maximum delay and consecutive attempts if the product requires it.
- Reset backoff only after the connection remains stable for a period, not immediately after a brief handshake.
- Cancel old reconnect timers once a new connection succeeds.
- Use `online` as a signal to try early while still verifying via handshake.
- When the tab is hidden, allow timers to be throttled and avoid bursty catch-up loops when the tab becomes visible again.
- Distinguish authentication/authorization errors from network errors; do not retry invalid credentials indefinitely.

## 12. Managing Subscriptions After Reconnect

When creating a new RSocket session, streams from the old session do not automatically exist in the new session. The application must know which subscriptions to reopen and with which parameters.

Store subscription intent rather than runtime subscription objects:

```javascript
const subscriptions = new Map();

function rememberSubscription(id, request) {
  subscriptions.set(id, request);
}

async function restoreSubscriptions() {
  for (const [id, request] of subscriptions) {
    await openSubscription(id, request);
  }
}
```

This snippet is pseudocode for state management. In real implementations, avoid reopening duplicate subscriptions when resume already restored previous streams. Only run `restoreSubscriptions()` when creating a new session or after confirming old streams no longer exist.

For each stream, store the server-issued cursor or sequence number. If a stream can emit duplicate events after reconnect, the client should deduplicate by event ID or cursor and commit the cursor only after processing finishes.

## 13. Pending Commands When a Tab Closes

If a tab closes while a command is in flight, JavaScript may lose the response. The server may have already executed side effects. When the user reopens the application, the client needs to know which commands lack a confirmed outcome.

For critical commands:

1. Generate an idempotency key once when creating the command.
2. Persist the command and key to IndexedDB/outbox before sending.
3. Send the command over RSocket.
4. Upon receiving a receipt, mark the command completed and clear/close the outbox record per policy.
5. On restart, query status or resend the same command with the same key.
6. The server deduplicates and returns the stored outcome if the command was already processed.

Do not rely on tab closure to assume a command was cancelled. Closing a WebSocket does not roll back server transactions. If a user needs to cancel a submitted command, design an explicit cancel command with clear authorization and business semantics.

## 14. Multiple Tabs and Multiple Windows

A user may open the same application in multiple tabs. Each tab usually has its own JavaScript context and WebSocket unless the application intentionally shares a connection via an architecture such as `SharedWorker` or a supported intermediary service.

Consequences:

- Each tab may create its own RSocket session and subscriptions.
- The same command could be submitted from two tabs if the UI does not coordinate.
- The server must deduplicate using idempotency keys on the backend; do not rely on a single tab's memory.
- You can use `BroadcastChannel` or a suitable synchronization mechanism to propagate state across tabs, though this is not durable delivery.
- If using `SharedWorker` to share a WebSocket, verify browser support, worker lifecycle, and behavior when all tabs close.

Do not assume `localStorage` events or `BroadcastChannel` act as a safe distributed lock for business operations. The authoritative decision for side effects must live in the shared server/datastore.

## 15. Connection State Should Be Represented Explicitly

The UI should not have only two states: `connected` and `disconnected`. A state machine prevents displaying stale data as live realtime data:

```text
DISCONNECTED
     |
     v
CONNECTING
     |
     +---- handshake OK ----> CONNECTED
     |                          |
     |                          | network/page interruption
     |                          v
     +<---- failure -------- RECONNECTING
                                |
                                +--> RESUMING
                                |       |
                                |       +-- success --> CONNECTED
                                |       |
                                |       +-- rejected --> CONNECTING (new session)
                                |
                                +--> AUTH_REQUIRED / FAILED
```

Suggested states:

| State | UI meaning |
|---|---|
| `CONNECTING` | Establishing WebSocket/RSocket. |
| `CONNECTED` | Transport/session is active and required streams are ready. |
| `RECONNECTING` | Connection lost; waiting for next retry. |
| `RESUMING` | Attempting to continue the previous session if supported. |
| `SYNCING` | Connected, currently replaying or synchronizing application data. |
| `AUTH_REQUIRED` | Login or credential refresh needed before connecting. |
| `FAILED` | Retry policy exhausted or unrecoverable error encountered. |

Do not switch the UI to a fully realtime state as soon as the WebSocket opens. Wait for RSocket SETUP, authentication, and critical subscriptions to complete; after reconnect, there may also be a cursor-synchronization step.

## 16. Lifecycle and Reconnect Coordination Pattern in the Browser

The following example illustrates combining browser signals with an RSocket management layer. Functions like `connectRSocket`, `tryResume`, `openNewSession`, `closeRSocket`, and `restoreSubscriptions` are application adapters, not a standard API across all RSocket JavaScript clients.

```javascript
let state = "DISCONNECTED";
let reconnectTimer;
let retryAttempt = 0;
let activeConnection;

function setState(next) {
  state = next;
  renderConnectionState(next);
}

function scheduleReconnect() {
  if (reconnectTimer || state === "CONNECTING") return;

  const base = 500;
  const max = 30_000;
  const exponential = Math.min(max, base * (2 ** retryAttempt));
  const jitter = Math.random() * Math.min(1_000, exponential * 0.25);
  const delay = exponential + jitter;

  retryAttempt += 1;
  setState("RECONNECTING");

  reconnectTimer = setTimeout(async () => {
    reconnectTimer = undefined;
    await reconnect();
  }, delay);
}

async function reconnect() {
  setState("CONNECTING");

  try {
    const resumed = await tryResume(activeConnection);
    if (!resumed) {
      activeConnection = await openNewSession();
      await restoreSubscriptions();
    }

    retryAttempt = 0;
    setState("SYNCING");
    await synchronizeApplicationState();
    setState("CONNECTED");
  } catch (error) {
    if (isAuthenticationError(error)) {
      setState("AUTH_REQUIRED");
      return;
    }
    scheduleReconnect();
  }
}

window.addEventListener("online", scheduleReconnect);

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") {
    verifyRSocketConnection().then(healthy => {
      if (!healthy) scheduleReconnect();
    });
  }
});

window.addEventListener("pagehide", () => {
  saveLocalCheckpoint();
  // Do not rely on async close completing during pagehide.
});
```

In production code, add `close`/`error` handling from WebSocket or the RSocket client, cancel timers on component unmount, prevent concurrent reconnects, and check connection generation so stale callbacks cannot overwrite the state of a newer connection. Only use `tryResume(...)` when the library truly supports resumption and valid session state exists.

## 17. Security During Reconnect

A reconnect may trigger a new handshake. If the token has expired, the server can reject SETUP or the first request. The client must refresh credentials via a secure flow and then create a new connection.

Principles:

- Use `wss://` exclusively in production when pages run over HTTPS.
- Do not store passwords or long-lived bearer tokens in `localStorage` merely for reconnection.
- If using access tokens, keep lifetimes short and refresh through the application's security flow.
- Re-authenticate when creating a new session; do not assume the old security context remains valid.
- Re-verify authorization when reopening subscriptions or querying data after reconnect.
- Validate `Origin` at the WebSocket endpoint and enforce authentication independently; Origin is not user authentication.
- Never write resume tokens, access tokens, or authentication metadata to logs.

A resume token may allow continuing an authenticated session, so treat it as sensitive data. If it must persist across page reloads, evaluate the XSS threat model, keep lifetimes short, and bind the token to identity/session. Do not store tokens in persistent storage if the library or server design does not require it.

## 18. Cross-Browser Compatibility

Modern browsers generally support WebSocket, but lifecycle and background behaviors vary by browser, version, and operating system. Do not rely on a single lifecycle event to determine with certainty that a page is about to close.

| Capability | Usage | Compatibility notes |
|---|---|---|
| WebSocket | RSocket transport in browsers. | Verify endpoint, TLS, proxies, and target browsers. |
| `online` / `offline` | Hint of network status changes. | Does not prove the RSocket server is reachable. |
| Page Visibility API | Detect visible/hidden tab state. | Widely supported, though callback timing remains subject to scheduling. |
| `pagehide` / `pageshow` | Track navigation and BFCache. | Not guaranteed to run when browser/process is killed. |
| `beforeunload` | Warn users before leaving the page. | Do not rely on it to complete async cleanup or send data. |
| `navigator.connection` | Estimated network type/performance info. | Limited and inconsistent support; use only as a hint. |
| `freeze` / `resume` | Page lifecycle signals in some browsers. | Not universal; always fall back to visibility and connection health. |
| SharedWorker / BroadcastChannel | Share or coordinate across tabs. | Support and lifecycle vary; does not replace backend coordination. |

Test on the product's real browser/OS combinations, especially Safari on iOS, Chrome/Edge on desktop, and Android browsers. Test prolonged background tabs, screen locks, network switching, and returning after browser suspension.

## 19. Behavior and Recovery Matrix

| Event | Possible impact | Application response |
|---|---|---|
| Switch Wi-Fi to cellular | Old TCP/WebSocket resets or hangs. | Detect close/timeout, attempt resume if supported, otherwise open a new session. |
| Brief signal loss | Connection temporarily stops transferring data. | Backoff with jitter, avoid tight reconnect loops. |
| Tab moves to `hidden` | Timers and UI work get throttled. | Reduce UI work; keep/close socket per product policy. |
| Tab is frozen | JavaScript and keepalive may stop. | On resume, verify connection and resynchronize. |
| Mobile OS suspends browser | Socket may time out or process may be killed. | Do not rely on cleanup; server times out and client reconnects on reopen. |
| Page reload | Old JavaScript context and connection object are destroyed. | Start a new session or resume if state/token is saved and supported; restore cursor. |
| Normal tab close | Browser may close WebSocket and fire lifecycle events. | Best-effort cleanup; server still needs timeout fallback. |
| Browser crash / force kill | No reliable cleanup callbacks run. | Server detects dead peer; client recovers state from durable storage on restart. |
| Token expired during reconnect | SETUP/authentication is rejected. | Refresh credentials then open a new connection; do not retry old tokens forever. |

## 20. Testing Network Switching, Backgrounding, and Browser Closure

Do not test only by calling `socket.dispose()` in a unit test. Simulate events across the browser, transport, and server layers.

Recommended scenarios:

1. **Network switch:** during an active request-stream, disable the Wi-Fi interface or switch networks; verify close/timeout, reconnect, and resume/fallback.
2. **Offline then online:** trigger `offline`, then `online`; verify only one reconnect is scheduled and state becomes connected only after handshake.
3. **Background tab:** switch to another tab for an extended period; verify timer throttling does not cause a reconnect storm and data syncs when visible.
4. **Mobile sleep:** lock the screen, wait for OS suspension, unlock; verify connection health check and subscription recovery.
5. **BFCache:** navigate away and back; verify `pageshow` with `persisted` does not create duplicate subscriptions.
6. **Tab close:** close the tab normally; verify server cleanup after close or keepalive timeout.
7. **Force kill/crash:** terminate the browser process; verify the server does not depend on `beforeunload`.
8. **Resume success:** verify runtime supports resume, server session is still valid, and unacknowledged frames recover.
9. **Resume failure:** retention expired or replay buffer insufficient; verify the client opens a new session and recovers the application cursor.
10. **Pending command:** disconnect after sending a command but before the response; restart and resend with the same idempotency key, verifying side effects occur once.
11. **Authentication expiry:** token expires while tab is in background; verify refresh and re-authentication before reopening subscriptions.
12. **Multiple tabs:** open the app in two tabs; verify nothing assumes a single shared connection and the server still deduplicates commands.

During testing, record lifecycle event timestamps, WebSocket close codes, RSocket errors, reconnect counts, resume outcomes, session ID/correlation ID, sync duration, and replayed event counts. Never log credentials or resume tokens.

## 21. Production Observability and Diagnostics

Recommended metrics:

| Metric | Meaning |
|---|---|
| `rsocket.browser.connect.success` | Number of successful browser session establishments. |
| `rsocket.browser.connect.failure` | Number of handshake or SETUP failures. |
| `rsocket.browser.disconnect` | Number of connection closures/drops. |
| `rsocket.browser.reconnect.attempt` | Number of reconnect attempts. |
| `rsocket.browser.resume.success` | Number of successful resumes. |
| `rsocket.browser.resume.rejected` | Number of rejected resumes. |
| `rsocket.browser.sync.duration` | Time to synchronize cursors/subscriptions after reconnect. |
| `rsocket.browser.pending.commands` | Number of commands without a final outcome. |

Segment metrics by browser family/version, OS, transport endpoint, and network type where data collection is permitted. Avoid placing full IP addresses or personally identifiable data into high-cardinality metric labels.

When investigating a flaky connection, distinguish:

- WebSocket handshake failed.
- WebSocket opened, but RSocket SETUP/authentication failed.
- RSocket session timed out due to keepalive.
- Resume was rejected due to token/session/position/buffer.
- Resume succeeded, but application cursor/subscription recovery failed.
- Server processed a command, but the client lost the response.

Each case has a different root cause and remedy; a generic "network error" message is insufficient for diagnostics.

## 22. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `navigator.onLine` as server reachability | UI reports connected even when endpoint is unreachable. | Mark connected only after WebSocket and RSocket SETUP succeed. |
| Keeping heartbeat too short | Background tab throttling triggers server timeouts and constant reconnects. | Choose interval/lifetime suited to real browsers and infrastructure. |
| Assuming WebSocket migrates automatically to a new network | Old TCP connection may already be broken. | Reconnect transport; resume only if runtime and server support it. |
| Relying on `beforeunload` to send close/commands | Async cleanup may not finish or may not run. | Clean up proactively while UI is active; use server timeout as fallback. |
| Assuming hidden tabs always close sockets | May cause unnecessary reconnects when users switch tabs. | Use visibility to throttle UI work and check health. |
| Assuming background tabs always keep sockets alive | Browser/OS may suspend the page. | Design reconnect and app-level resync. |
| Treating resume as full UI state recovery | Protocol resume does not replace cursors and business state. | Persist subscription intent, cursors, and pending commands separately. |
| Reopening all subscriptions after a successful resume | Creates duplicate streams and receives events twice. | Restore only on a new session or when old streams are gone. |
| Retrying commands with a new key | Side effects may repeat. | Persist and reuse the logical command's idempotency key. |
| Using `sendBeacon` to close RSocket | Beacon is HTTP, not a WebSocket/RSocket frame. | Use best-effort lifecycle cleanup and server timeouts. |
| Assuming every browser supports `navigator.connection` or `freeze` | Code may fail on target browsers. | Feature-detect and provide fallbacks. |
| Assuming `pagehide` always runs | Browser crash/force kill may skip callbacks. | Server must detect dead connections on its own. |

## 23. Browser RSocket Application Design Checklist

Before deploying to production, confirm:

- Browser client uses the WebSocket transport and an appropriate `wss://` endpoint.
- `online`/`offline` are hints only; connection status relies on real handshake/health.
- Visibility and page lifecycle only throttle work and are not treated as guaranteed cleanup.
- Keepalive/lifetime fit timer throttling, mobile sleep, and proxy timeouts.
- Reconnect uses exponential backoff, jitter, and prevents concurrent reconnect loops.
- Resume is used only when both client library and server support it and the session remains valid.
- Fallback creates a new session and restores subscriptions/cursors at the application layer.
- Pending commands are durably stored if they must survive browser reload/closure.
- Commands with side effects use stable idempotency keys across retries.
- Authentication is refreshed on reconnect; resume tokens and credentials are protected.
- Multiple tabs do not rely on local state to guarantee business uniqueness.
- Tested on target browsers/OSes with network switching, background tabs, mobile suspend, and force kill.
- Separate metrics track WebSocket, SETUP, resume, and application resync.

## Conclusion

Network switching can break the current WebSocket/TCP connection; background tabs can be throttled or frozen; mobile OSes and browser closures can terminate a page without giving JavaScript enough time for cleanup. `online`, `beforeunload`, and lifecycle events are best-effort signals, not guarantees of connectivity or successful delivery. RSocket browser applications need sensible keepalive values, reconnect with backoff/jitter, resume when supported by runtime and server, and always a fallback to open a new session. Cursors, subscription intent, and pending commands must be managed at the application layer; idempotency keys protect side effects on retry. Testing on real browsers and devices is the way to verify behavior matches the deployment environment.
