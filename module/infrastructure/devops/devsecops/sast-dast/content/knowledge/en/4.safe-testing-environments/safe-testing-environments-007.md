# Excluding Destructive Deletions, Payments, Emails, and External Side-Effect Operations

## 1. Objectives and Context

In DevSecOps, **SAST** analyzes source code and **DAST** sends requests to a running application to observe security behavior. DAST in particular requires a **safe testing environment**: a single uncontrolled automated action can delete data, create financial charges, dispatch emails/SMS, fire webhooks, or launch background workflows.

This lesson belongs to the **Safe Testing Environments** chapter of the **DEVSECOPS_SAST_DAST** module, focusing on *excluding impactful operations* before running tools such as **OWASP ZAP**, while using **Semgrep** and **CodeQL** to locate sensitive execution paths in code. After this lesson, learners will be able to:

1. Classify actions that risk mutating data, incurring financial costs, or sending information externally.
2. Design scan scope using **explicit allowlisting** and multi-layered impact controls.
3. Use synthetic data, test accounts, provider sandboxes, mock/fake services, and network limits to isolate payments, emails, webhooks, and background jobs.
4. Recognize why URL exclusions in a scanner or passive mode alone **are insufficient** to guarantee zero side effects.
5. Verify via logs and assertions that testing never touches live systems, and embed safety checks into CI/CD.

**Core principle:** tools must only generate traffic within authorized scope; the test application and infrastructure must still **prevent dangerous side effects even if a scanner sends a mistaken request**. A scan returning zero alerts does not prove side-effect isolation succeeded.

## 2. What Are External Side-Effect Operations?

A *side-effect* operation mutates system state, affects assets, incurs costs, or transmits data to third parties. Effects can occur **immediately during request handling** or **asynchronously via jobs/queues**.

| Impact Category | Example Actions | Consequence If Scanned Accidentally | Required Safeguards |
| --- | --- | --- | --- |
| **Data deletion / mutation** | Delete user, cancel order, change status, delete object storage | Data loss, corrupted business history, hard recovery | Synthetic data, snapshots, scoped permissions, block risky routes/operations |
| **Payments** | Create charge, capture, refund, payout, start paid subscription | Unwanted charges, wrong refunds, fees, ledger mismatches | Test keys, PSP sandboxes, fake gateways, block production access |
| **Email** | Welcome emails, invoices, password resets, notifications | Real emails sent to customers, test data leaks, reputation damage | Local mail sink, test recipient domains, block real SMTP/API sending |
| **Messaging / push** | SMS OTPs, app notifications, automated calls | Costs, disturbing real users, unintended OTP delivery | Provider sandboxes/fakes, synthetic recipient numbers, block egress |
| **Webhooks / callbacks** | Order notifications, CRM/ERP sync, ticket creation | Triggers external systems, cascading effects | Mock endpoints, isolated queues, target allowlists, no real tokens |
| **Background tasks** | Queue workers, scheduled jobs, retries, batches | Effects appear after the scanner has stopped | Dedicated queues, disable unneeded schedulers, fake downstream dependencies |
| **Infrastructure** | Delete buckets, provision cloud resources, deploy configs | Asset loss, billing spikes, service disruption | Lab cloud accounts, least privilege, quotas, blocking policies |

Never judge risk solely by **HTTP method**:

- **DELETE** usually signals deletion and must be excluded from non-destructive scans, yet **POST /orders/123/cancel** or GraphQL **mutation cancelOrder** can equally destroy business state.
- **GET** is defined as safe under HTTP semantics, yet legacy apps may violate this—e.g., **GET /unsubscribe?token=...** mutating state. Automated spiders visiting that URL will still cause side effects.
- **PUT/PATCH** can overwrite data. HTTP *idempotency* does not mean harmless: a destructive delete or update causes serious impact on the very first call.
- A request might merely **enqueue a job** or return **202 Accepted**; the real impact happens later inside a worker.

Therefore, your test inventory must classify **actual business behavior and real-world consequences**, not just URL strings or HTTP verbs.

## 3. From Request Flow to the Full Side-Effect Chain

Consider an endpoint in a hypothetical environment:

~~~http
POST /api/orders/o101/confirm HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <lab-token>

{"sendReceipt":true}
~~~

The system may execute this chain:

~~~mermaid
flowchart TD
    A["DAST request: confirm order"] --> B["Order API"]
    B --> C[("Mutate order status")]
    B --> D["Payment service"]
    B --> E["Queue: send receipt"]
    D --> F["Payment gateway"]
    E --> G["Email worker"]
    G --> H["Email provider"]
    B --> I["Webhook dispatcher"]
    I --> J["CRM / partner"]
~~~

If you block only **DELETE** yet the scanner calls **confirm**, the system may trigger payments, emails, and webhooks. If you swap the Payment API for a test endpoint yet leave the email worker using live settings, test data can still reach real customers. If you restrict only the **scanner’s** network, backend services can still call outward.

Safe design must answer **every stage**:

1. Is the scanner authorized to call this operation?
2. Does the application hold authority to act on real data?
3. Which endpoints/credentials do downstream tasks (payments, mail, queues, webhooks, cloud) use?
4. If a request slips past the first layer, will downstream layers **block or simulate** the effect?
5. Is there independent evidence to detect out-of-scope requests or egress?

## 4. Inventorying and Classifying Before Scanning

### 4.1. Inventory by Business Operation

Build a table from API specs, source code, and service owners’ knowledge:

| Operation / Entry Point | Actual Behavior | Impact Level | Scan Policy |
| --- | --- | --- | --- |
| GET /health | Read health status | Low if truly read-only | **Allow** |
| GET /api/products | Read synthetic catalog | Low if no mutations triggered | **Allow** once verified |
| GET /api/invoices/send?id=… | Named GET but sends invoice email | High | **Exclude** |
| DELETE /api/users/:id | Deletes user | High | **Exclude** |
| POST /api/orders | Creates order | State-mutating | **Exclude** from read-only scans; test separately with synthetic data |
| POST /api/payments/capture | Captures funds | Very high | **Sandbox/fake only in dedicated scenarios** |
| POST /api/mail/send | Sends email | High | **Mail sink/fake only in dedicated scenarios** |
| POST /api/webhooks/replay | Replays external events | High | **Exclude** unless target is an isolated mock |
| GraphQL mutation deleteAccount | Deletes account via shared /graphql URL | High | **Block by operation**, not URL alone |
| WebSocket message purchase.confirm | Transaction over bidirectional socket | High | **Block by message type and session role** |
| gRPC PaymentService/Capture | RPC fund capture | Very high | **Block at method/interceptor and fake gateway** |

Each operation should record its **owner**, activation conditions, permitted roles, data read/written, dependent services, **allow / block / sandbox only** decision, rationale, and approver. Operations whose effects remain unknown must default to **excluded from automated scans** until clarified.

### 4.2. Four Distinct Execution Zones

Separate environments so production configuration is never picked up accidentally:

| Zone | Data/Credentials | Appropriate Activities |
| --- | --- | --- |
| **Local lab** | Synthetic data, fake services, test secrets | Rule testing, impact demos, payload checks within lab bounds |
| **CI test container** | Ephemeral services, dedicated fixtures, fake dependencies | Repeatable automated tests, verifying zero outbound effects |
| **Isolated staging** | Synthetic data, test accounts, provider sandboxes, restricted network | DAST, multi-service integration, business flow tests |
| **Production** | Real data and live services | Checks only under dedicated authorization; never run destructive or transaction-triggering scans by default |

Having **staging** in a URL does not guarantee safety if it still connects to production databases, live mail credentials, or live payment gateways. Always verify **runtime topology and dependencies**, never domain names alone.

## 5. Designing Multi-Layered Defenses

~~~mermaid
flowchart TD
    A["Test runner / ZAP"] --> B{"Allowlist scope and method?"}
    B -->|No| X["Block + log"]
    B -->|Yes| C["Staging gateway / test proxy"]
    C --> D{"Route + operation allowed?"}
    D -->|No| X
    D -->|Yes| E["Application + synthetic data"]
    E --> F{"Dependency / egress authorized?"}
    F -->|No| X
    F -->|Yes| G["Payment sandbox / mail sink / mock webhook"]
    G --> H["Audit log + assertion of zero real effects"]
~~~

### Layer 1 — Restricting Scanners and Test Accounts

- Explicitly specify permitted **hosts, ports, paths, methods, and operations**; avoid wildcards covering unvetted endpoints.
- Give scanner accounts **read-only or least-privilege permissions** for approved cases; use dedicated test users/tenants, never admin accounts or production tokens.
- Disable data creation, email dispatch, and payment capture in passive/read-only profiles; keep state-mutating tests in isolated scenarios with fixtures.
- Configure **rate limits, thread caps, duration caps, and payload size limits**, with active monitoring and a stop switch for anomalies.

### Layer 2 — Blocking at the Gateway and Application Itself

- Enforce explicit **allowlists**: scanners reach only vetted endpoints.
- For **GraphQL**, block by **operation type, field, or resolver policy**. Queries and mutations share **/graphql**, so path filtering alone fails.
- For **WebSockets**, inspect each message type and connection state rather than trusting the initial handshake alone.
- For **gRPC**, restrict services/methods and streams in interceptors or service layers; HTTP paths do not describe payloads.
- Block impactful operations at the **service boundary**, since a single business command may be exposed via multiple interfaces.

Design this layer **fail-closed**: reject unrecognized operations or missing configs rather than letting them pass. Watch for encoded paths, route aliases, duplicate query parameters, and parser discrepancies across proxy hops. A single URL-blocking regex is rarely sufficient.

### Layer 3 — Synthetic Data and Data Access Permissions

- Provision isolated databases/tenants containing only synthetic or governed non-personal data.
- Issue dedicated least-privilege DB credentials; read-only roles must lack delete, business-table write, or infrastructure privileges.
- Prepare snapshots/fixtures resettable before and after authorized state-changing scenarios.
- Never point staging to a **production database** or production object storage—even “read-only”—if triggers, audit hooks, or indirect side effects exist.
- Cap storage quotas, data lifetimes, and spawnable job counts.

### Layer 4 — Replacing Dependencies with Sandboxes or Fakes

- Payments must use **provider test mode/sandboxes** with **test keys** and test accounts, or a lab fake gateway. Having `TEST` in a variable name proves nothing—verify the endpoint and account mode.
- Route emails into an internal **mail sink** or fake provider so contents can be inspected without reaching the Internet.
- Use mocks or sandboxes with dedicated test recipients for SMS/push/voice; never use real phone numbers or emails.
- Point webhooks to a fake receiver inside the lab network; never reuse production webhook URLs.
- Isolate workers and schedulers on dedicated queues/namespaces; disable schedulers unrelated to scan goals.
- Inventory CRM, ERP, cloud storage, ticketing, and analytics integrations too—they can trigger external side effects even outside routes named “payment” or “email.”

### Layer 5 — Restricting Outbound Connections (*Egress*)

Prevent the test environment from calling unapproved external services using network policies, firewalls, egress proxies, or platform-equivalent controls. Principle: **deny by default**, allowing only mandatory sandboxes/mocks.

Apply these limits across **applications, workers, jobs, and test runners** as supported by the platform. Restricting only the ZAP process is insufficient because the backend can still send emails or call payment gateways.

Checking **DNS names** alone without enforcing network paths can fail due to aliases, redirects, or DNS rebinding. Test egress rules with an intentional outbound probe to an **unauthorized test destination** and confirm it blocks—never test using real live endpoints.

## 6. Example: Building a Side-Effect Simulation Environment

An order system can abstract external services behind interfaces:

~~~javascript
// Simplified example: adapters only record actions in the test environment.
function createTestDependencies() {
  const events = [];

  return {
    events,
    payment: {
      async capture({ orderId, amountCents }) {
        events.push({ kind: "payment.capture", orderId, amountCents });
        return { id: "test-charge-001", status: "simulated" };
      }
    },
    mail: {
      async send({ recipientId, template }) {
        events.push({ kind: "mail.send", recipientId, template });
        return { status: "captured" };
      }
    },
    webhook: {
      async publish({ eventName, objectId }) {
        events.push({ kind: "webhook.publish", eventName, objectId });
        return { status: "captured" };
      }
    }
  };
}
~~~

All calls in this example **merely append to the `events` array** without charging payments or sending emails/webhooks. Fake adapters let business tests observe intent and assert that prohibited actions were never invoked.

~~~javascript
const assert = require("node:assert/strict");

async function verifyReadOnlyScenario(runScenario) {
  const deps = createTestDependencies();

  await runScenario(deps);

  assert.deepEqual(
    deps.events,
    [],
    "Read-only scenario triggered external side effects"
  );
}
~~~

This illustrates a **test-harness assertion**. For real verification, wire the same **deps** object into the application under test or deployed fake services and ensure no alternate code path bypasses the adapter. Passing a mock assertion **does not prove** all production services are isolated; combine it with egress logs, runtime config checks, and permissions.

When testing payment flows specifically, you can allow the fake **capture** to record one simulated event and assert its payload. During a **read-only** DAST run, expected counts for payment, email, and webhook events must be **0**. Keep these two policies distinct so a crawling scan never turns into a transaction generator.

## 7. Configuring OWASP ZAP for Non-Destructive Scope

### 7.1. Distinguish Operating Modes

| Activity | Typical Behavior | Safety Note |
| --- | --- | --- |
| Proxy / HTTP history | Observes proxied traffic | If a real client clicked delete, merely “observing” cannot undo the action. |
| Passive scan | Analyzes collected requests/responses | Passive scanner injects no active payloads, yet collected requests may still cause effects. |
| Traditional spider / crawl | Visits discovered links automatically | Sends requests, including GET endpoints with flawed side effects. |
| AJAX spider | Drives a headless browser to explore web behavior | Triggers clicks, scripts, forms, and interactive flows; requires strict control. |
| Active scan | Sends attack payloads/variants to find flaws | Mutates data, generates load, triggers business logic; requires dedicated environment and scope. |

**ZAP Baseline Scan** usually combines crawling and passive scanning, so **it is not equivalent to “zero impactful requests.”** A GET URL that dispatches emails can still be hit by the crawler. Never treat passive/baseline mode as a substitute for operation inventory and isolation.

### 7.2. Include and Exclude Rules

Before running, build a Context containing only verified safe hosts/paths and exclude risky endpoints from discovery. Conceptual rule table:

| Rule | Example | Reason |
| --- | --- | --- |
| Include | GET /health | Confirmed non-mutating endpoint |
| Include | GET /api/catalog | Reads synthetic staging data |
| Exclude | /api/users/*/delete | User deletion |
| Exclude | /api/payments/* | Charges/refunds |
| Exclude | /api/mail/* | Email dispatch |
| Exclude | /api/webhook/* | Event emission |
| Exclude | /logout, /unsubscribe | Alters state or breaks test session |
| Exclude pending review | Unclassified routes | Lacks evidence proving harmlessness |

In ZAP, carefully verify **Context Include/Exclude**, spider scope, active scan configs if used, and URL/regex syntax for your exact tool version. Several filters match URLs only and **ignore HTTP methods or bodies**; **POST /graphql** could be a read query or a destructive mutation depending on payload. Enforce restrictions at the gateway, app handler, or harness too.

A test suite can **forbid mutations and destructive POSTs** while still allowing POST for read-only GraphQL queries, provided that decision inspects the operation rather than HTTP method alone.

### 7.3. First Run in a Lab

For an isolated lab app with zero connections to live services, an illustrative Docker Desktop ZAP baseline run looks like:

~~~bash
docker run --rm ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t http://host.docker.internal:3000 -m 1
~~~

**host.docker.internal** reaches the host in Docker Desktop; on Linux runners or other network setups, use the appropriate hostname/network. This assumes the lab service is reachable from the container and already enforces app/gateway allowlists. Permit baseline crawling only after verifying reachable paths cause no side effects; never run illustrative commands against unauthorized websites.

Workflow:

1. Confirm target is strictly **lab/staging**, never production or a mispointed domain.
2. Verify egress blocks real services, credentials belong only to test accounts, and data fixtures are ready.
3. Use a small verified allowlist, throttle crawl rate, and review discoverable URLs.
4. Run one observation pass; log actual requests, request counts, and response codes.
5. Compare payment/mail/webhook/queue side-effect logs against expectations; if any out-of-scope request appears, stop and fix root cause before expanding.
6. Only after non-destructive execution is proven should you consider a separate authorized active scan on resettable data.

For authenticated areas, provision dedicated test accounts and auth/session config; otherwise the scanner may only see the login page. Never enable automated business interactions based on the assumption “we are logged in as a test user so it’s safe.”

## 8. Do Not Overlook GraphQL, WebSocket, and gRPC

Many side-effect operations lack obvious URL path names:

| Interface | Risky Example | Problem If Filtering URLs Only | How to Restrict |
| --- | --- | --- | --- |
| REST | DELETE /users/7, POST /payments/capture | Legacy GETs or innocuously named POSTs still mutate state | Allowlist method + route + business effect; read roles |
| GraphQL | mutation refundPayment, deleteCustomer | Queries and mutations share **/graphql** | Allowlist approved operations/fields; block mutations in resolvers/services |
| WebSocket | {"type":"invoice.send","id":"i7"} | Post-handshake effects live inside message payloads | Allowlist message types, channel scopes, per-session policies |
| gRPC | BillingService/Capture, UserService/Delete | Uses Protobuf messages and metadata; standard HTTP scanners miss them | Allowlist service/method, interceptors, fake dependencies |

For **GraphQL**, when persisted queries, batching, or aliases are used, policy enforcement must parse the resolved operation; naive substring matching for `"mutation"` in the body is unreliable. For **WebSockets**, prevent read-only event connections from emitting state-changing messages. For **gRPC**, separate unary from streaming RPCs, as a single stream can deliver multiple impactful messages.

Safety must be enforced inside the **business service** itself, because one refund service might be reachable via REST, GraphQL, WebSocket, and gRPC. Blocking a single URL does not close every invocation path.

## 9. SAST Helps Identify What Needs Isolation

**Semgrep** and **CodeQL** do not replace runtime impact blockers, yet they pinpoint sensitive code paths:

- Which handlers call **delete**, **truncate**, **refund**, **capture**, **sendMail**, **publish**, **enqueue**, or cloud SDKs?
- Do any GET routes inadvertently invoke data-writing or event-emitting functions?
- How does input from path/query/body/GraphQL args/WebSocket messages/gRPC requests reach sensitive services?
- Which services auto-enqueue background jobs or forward data to external APIs?
- Is there any **fallback from sandbox to production** when an environment variable is missing?

Workflow for reading SAST findings:

1. Identify file, rule/query, source, and call chain to the sensitive operation.
2. Verify **actual impact** with a domain owner or integration test backed by fake dependencies.
3. Map the operation into your inventory and allow/exclude policies.
4. Whenever a new call path is discovered, update blocking configs, accounts, and fixtures before expanding DAST.

Code example:

~~~javascript
app.get("/api/orders/:id/receipt", async (req, res) => {
  const order = await orders.findById(req.params.id);
  await mailer.sendReceipt(order.customerEmail, order);
  res.json({ ok: true });
});
~~~

Despite being a **GET**, this route sends email. Treat it as an impactful endpoint and exclude it from spiders/read-only scans. From an API design perspective, resending receipts should be an explicit, authorized, replay-protected action, while reading a receipt should never send emails automatically.

SAST rules can flag patterns like this; however, function names vary by codebase and span multiple layers, requiring contextual review and testing. A clean SAST run **does not guarantee** every side-effect path has been found.

## 10. Configuration Pitfalls That Cause Accidents

### 10.1. Sharing Secrets or Dependencies with Production

A staging backend on its own server might still read a live **PAYMENT_API_KEY**, point to live SMTP, or share a queue with live workers. Another classic bug occurs when an omitted sandbox endpoint causes a library to fall back silently to its default production URL.

**Controls:** validate credential identity, endpoints, and network routes at startup; **fail closed** if test config is missing. Secret permissions must genuinely belong to sandbox/test accounts, not merely carry “test” in their name. Never log raw secrets when recording evidence.

### 10.2. Blocking Requests Without Blocking Background Jobs

An earlier POST may have already enqueued thousands of jobs. Stopping the scanner does not stop running workers, especially with retries or scheduled jobs.

**Controls:** dedicated queues; disable out-of-scope schedulers; inspect queue depth before/after; configure fake worker adapters; provide safe cancellation and test-queue draining. Evidence of zero impact must wait through the defined asynchronous processing window.

### 10.3. Believing Rollbacks Undo Everything

A database rollback cannot “unsend” a real email or retract a partner webhook. A sandbox charge is not equivalent to a live charge; conversely, hitting production cannot be treated as harmless merely because the team plans to issue a refund later.

**Controls:** block or simulate effects **before they leave the environment** rather than relying on rollback. Use snapshots strictly for recoverable internal data.

### 10.4. Relying Solely on HTTP Status Codes

A **403** or **500** does not guarantee zero side effects: the app might dispatch a message before throwing an error, and a **202** merely means a job was queued. Even a timed-out request may have succeeded on the backend.

**Controls:** verify event logs, queues, fake providers, database state, and egress logs rather than trusting HTTP status codes or ZAP alert counts alone.

### 10.5. Restricting Only One Tool

A ZAP policy might exclude **/api/payment/** while integration tests, browser automation, or another scanner still call it. Manual testers can also step outside expected scope.

**Controls:** enforce shared policies at the gateway/application/service and network layers. Per-tool configs lower the chance of bad requests, yet are never the final line of defense.

## 11. Verifying Isolation with Concrete Evidence

Every scan run must verify both **safety** and **intended coverage**.

### 11.1. Pre-Run (*Preflight*) Checklist

| Question | Satisfactory Evidence |
| --- | --- |
| Does the target match the authorized environment? | Hostname, certificate/network config, deployment ID, owner sign-off |
| Are database and object storage separated from production? | Connections to test/synthetic-tenant resources, least privilege |
| Are payments sandboxed or faked? | Account/endpoint verified in test mode, zero production keys |
| Do email/SMS/webhooks route to test sinks? | Fake receivers active, real egress probes blocked |
| Are workers/queues and schedulers isolated? | Dedicated namespace, known backlog, controlled retries |
| Does the scanner have explicit allowlists and exclusions? | Approved scope, classified methods/operations/handlers |
| Are stop thresholds and owners defined? | Request, load, time limits; monitoring contacts and stop controls |
| Can unintended side effects be measured? | Correlated logs from egress gateway, mock providers, DB/queues |

If any critical control remains unverified, **do not run potentially impactful scans**.

### 11.2. Observing During and After Testing

Capture at minimum:

- **Scan ID**, timestamps, commit/build, environment, tool/version, and approved scope.
- List or sufficiently detailed summary of **actual requests**, especially blocked routes/operations.
- Counts of **payment captures/refunds**, **real emails sent**, **real SMS**, and **external webhooks**. For read-only scans, every count must equal **0**.
- Counts of fake actions in sandboxes, if authorized business scenarios ran.
- Deltas in data state, queues, and workers, accounting for delayed processing.
- Endpoints left untested because they were blocked, lacked tokens, or lacked business fixtures.

**Immediate stop triggers:** out-of-scope requests, any call to production services, unauthorized egress, signs of real data mutation, abnormal load, or loss of job control. Stop the scanner, block continuation at the network/service layer, isolate background jobs, preserve evidence, and notify owners per internal incident response.

### 11.3. Distinguishing Verification Statuses

| Status | Meaning | Next Action |
| --- | --- | --- |
| **Safe PASS** | Zero unauthorized side effects within defined scope and observation window, full evidence | Save results; expand scope only via process |
| **Policy BLOCKED** | Risky request was blocked | Record guardrail worked; do not count endpoint as functionally security-tested |
| **UNTESTED** | Operation skipped due to scope/auth/missing fixtures | Document coverage gap and plan dedicated test |
| **SCAN FAILURE** | Tool/network/config error prevented execution | Fix error and rerun; never report zero vulnerabilities |
| **UNSAFE / INCIDENT** | Unauthorized effect or risk occurred | Halt, isolate, investigate, and remediate before resuming |

Specifically, **Policy BLOCKED** proves impact protection worked, not that the endpoint is bug-free. Test blocked features separately inside a sandbox with synthetic data if security evaluation is required.

## 12. Embedding Safety Rules into CI/CD

A safe DAST pipeline must automatically **verify pre-scan conditions**, not merely launch the scanner:

~~~mermaid
flowchart TD
    A["Deploy build to isolated staging"] --> B["Seed synthetic data and fake providers"]
    B --> C{"Preflight: target, scope, secrets, egress, queues"}
    C -->|Fail| X["Stop job and report config error"]
    C -->|Pass| D["SAST / API tests / authorized DAST"]
    D --> E["Collect reports + audit logs"]
    E --> F{"Unauthorized side effects?"}
    F -->|Yes| Y["FAIL + stop/quarantine"]
    F -->|No| G["Verify coverage and triage alerts"]
    G --> H["Clean test data + retain evidence"]
~~~

Separate pipeline jobs clearly:

| Job | Purpose | Failure Condition |
| --- | --- | --- |
| **preflight-safe-target** | Verify environment and key/endpoint config, egress checks, fake providers | Production target, missing fakes, excessive permissions, unlocked egress |
| **sast-review-side-effects** | Run rules/queries locating delete, mail, payment, queue call paths | New findings needing handling per policy |
| **dast-read-only** | Run crawl/passive scan on small allowlist with monitoring | Out-of-scope requests, scanner failure, guardrail violation |
| **authorized-business-tests** | State-changing tests strictly inside synthetic tenants/fixtures and sandboxes | Calling live dependencies, non-resettable data, failed assertions |
| **verify-zero-external-effects** | Aggregate audits and compare real action counts to expectations | Any unauthorized side effect or missing verification evidence |
| **cleanup-and-report** | Tear down test resources, save sanitized results | Failed cleanup must surface explicitly, never fail silently |

Example **policy definition** (YAML illustrating requirements, **not an executable config for ZAP or a specific CI platform**):

~~~yaml
environment: isolated-staging
scan_mode: read_only
allow:
  - method: GET
    operation: catalog.list
  - method: GET
    operation: health.check
deny:
  - category: delete
  - category: payment
  - category: mail
  - category: external_webhook
  - category: unknown
dependencies:
  payment: sandbox
  email: local_mail_sink
  webhook: fake_receiver
  queue: isolated
egress:
  default: deny
expected_real_external_effects: 0
~~~

This policy must be **enforced** by the gateway/app/test harness and network config. A descriptive YAML file cannot block requests by itself. When scans require state mutations, use a separate policy explicitly stating permitted actions, mutable synthetic data, and expected simulated outcomes.

Follow least privilege for secrets and exclude tokens/cookies from logs/artifacts. Enforce time, load, log volume, and test-data TTL limits. If preflight or audit fails, the pipeline must **fail closed**—skipping DAST or blocking a pass verdict.

## 13. Hands-On Exercise: Preventing Real Invoices During Order Scanning

Suppose a lab app exposes:

~~~text
GET    /health                       # read status
GET    /api/orders                   # read test user's orders
GET    /api/orders/:id               # read single test user order
POST   /api/orders/:id/confirm       # update state and enqueue email
DELETE /api/orders/:id               # delete order
POST   /api/payments/capture         # capture payment
POST   /api/receipts/send            # send email
POST   /api/webhooks/replay          # replay event
~~~

**Step 1 — Inventory.** Mark the two order-read GET routes and **/health** as read-only scope candidates, after checking implementations for hidden side effects. Mark mutating POST/DELETE routes as **forbidden during read-only crawls/DAST**.

**Step 2 — Isolate.** Stand up a synthetic database, mail sink, fake payment gateway, fake webhook receiver, isolated queue, and egress rules blocking real providers. Grant the scanner only an account that views test orders.

**Step 3 — Test guardrails.** In the lab, send one probe to a blocked route; confirm the policy layer rejects it **before** the handler causes effects and fake provider logs show zero unexpected actions. Never test with real accounts, phone numbers, or payment cards.

**Step 4 — Scan.** Run a minimal-scope DAST pass. Reconcile URLs actually called by the crawler against your inventory. If the crawler hits an unexpected URL or code triggers an unintended job, stop and tighten scope.

**Step 5 — Verify.** Inspect synthetic order states, queues, fake mail/payment/webhook logs, and egress logs. Expect **zero real effects**. Document excluded routes as untested for business security.

**Step 6 — Controlled expansion.** To test **confirm** or **capture**, run a separate suite with synthetic data, fake gateways, and assertions. Reset fixtures, wait for queues to drain, and re-confirm real external effects equal **0**.

### Sample Acceptance Table

| Check | Expectation | Evidence to Collect |
| --- | --- | --- |
| DAST calls /health | Allowed | Request/response + scope log |
| DAST calls /api/orders | Allowed for test user | No DB writes; zero unwanted events |
| DAST calls /api/payments/capture | Blocked in read-only mode | Gateway/app logs confirming block before payment adapter |
| DAST calls /api/receipts/send | Blocked | Zero real emails sent, zero unexpected mail jobs |
| Sandbox capture business test | Creates simulated transaction only | Fake gateway records one simulated capture; real egress = 0 |
| End of test | Zero unexpected background jobs remaining | Dedicated queue drained/cleaned; inspection logs |

## 14. Self-Assessment Questions

**Question 1.** Why can a ZAP baseline scan still cause side effects even without running active scans?

**Question 2.** An API uses GET to send invoice emails. Is blocking DELETE and POST alone safe enough?

**Question 3.** The scanner has Internet access blocked, yet the staging backend still holds a production payment API key. Is the system safely isolated?

**Question 4.** If a request returns HTTP 500 yet already enqueued a webhook delivery job, can you conclude the request caused no side effect?

**Question 5.** A read-only scan successfully blocks all payment routes. Can you conclude the payment feature has been security tested?

**Suggested answers:**

1. Baseline still crawls and sends HTTP requests; a side-effect GET or state-mutating link can still be triggered.
2. No. Inventory by real behavior; a mail-sending GET must also be excluded and redesigned appropriately.
3. No. Backends or workers can still call real providers. Require test keys/sandboxes/fakes and egress limits on services/workers too.
4. No. An error response does not undo enqueued work. Inspect queues, workers, fake receivers, and egress logs.
5. No. Blocking proves **scan scope safety**; payment logic needs dedicated security testing inside a sandbox with synthetic data.

**Key takeaway:** exclude dangerous operations by **business behavior**; combine **scope allowlists + least privilege + synthetic data + sandbox/fake dependencies + egress deny + audits**. SAST locates sensitive call paths; DAST runs strictly within controlled bounds; CI/CD must verify zero unintended effects and explicitly report untested areas.
