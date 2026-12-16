# Wrapping Third-Party Libraries by Needed Capabilities Instead of the Full API Surface

An SDK may expose hundreds of methods: creating email templates, managing contacts, sending notifications, tracking campaign stats, configuring webhooks, searching messages, and updating account settings. Yet a learning platform's Use Case may only need to **queue an issued-certificate notification**. If the entire SDK is pulled into Application, the Use Case learns far more than the business needs. Whenever the SDK changes versions, outer-ring churn ripples into policies that ought to remain stable.

In **Clean Architecture**, frameworks and third-party libraries are **outer-ring details**. The **Dependency Rule** requires source dependencies to point inward toward inner policies. Domain and Application should not import clients, request DTOs, exceptions, or enums from an email, payment, storage, or search vendor.

The solution is to define **ports around the capabilities genuinely required by the consumer (consumer-owned capabilities)**, then build **adapters/anti-corruption layers** translating between the application contract and the vendor API. "Wrapping a library" does not mean copying every SDK method under a new interface name.

This lesson belongs to the **Frameworks and Infrastructure** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. Per the module description, learners apply Clean Architecture to separate business policy from the UI, database, and frameworks under the Dependency Rule; and design Entities, Use Cases, boundaries, adapters, composition roots, and dependency tests to refactor systems for easier change. The lesson topic is **"Wrapping Third-Party Libraries by Needed Capabilities Instead of the Full API Surface."**

**Objectives:** distinguish technical wrappers from capability ports; design internal APIs around Use Case goals; translate vendor requests, responses, and errors; keep config and credentials in the outer ring; handle idempotency, indeterminate states, and security; test SDK adapters; and bound the level of abstraction.

## 1. Problem: an interface that renames the SDK without hiding the technology

Suppose the system sends an email notification after issuing a certificate. One team defines:

~~~typescript
// COUNTEREXAMPLE: wrapper nearly mirrors the SDK.
interface EmailSdkWrapper {
  request(
    method: "GET" | "POST" | "DELETE",
    path: string,
    headers: Record<string, string>,
    body?: unknown
  ): Promise<{ statusCode: number; data: unknown }>;

  createTemplate(args: unknown): Promise<unknown>;
  updateContact(args: unknown): Promise<unknown>;
  listMessages(args: unknown): Promise<unknown>;
  updateWebhook(args: unknown): Promise<unknown>;
}
~~~

The Use Case still has to call:

~~~typescript
// COUNTEREXAMPLE: Application knows routes, headers, templates.
const result = await email.request(
  "POST",
  "/v3/messages",
  { "X-Provider-Tenant": tenantId },
  {
    template_key: "certificate-issued-v7",
    recipient: learner.email,
    parameters: {
      recipient_name: learner.name,
      verification_url: verificationUrl
    }
  }
);

if (result.statusCode === 202) {
  // Easy to mistake 202 Accepted for "email was delivered."
}
~~~

The issue is not line count. This is an **SDK-shaped abstraction**: swapping providers forces Application to rewrite routes, headers, statuses, and payloads.

Consequences:

1. Application speaks the vendor's language instead of business language.
2. Unit tests must mock detailed HTTP/SDK responses.
3. Upgrading the SDK/version or adding another provider triggers cascading edits.
4. A Swiss-army-knife wrapper carries many methods irrelevant to the consumer.
5. Provider statuses get misinterpreted, such as treating "request accepted" as "email delivered."
6. Network exceptions, configuration mistakes, and business rejections get mixed together.
7. Token, template, and personal data details easily leak into logs or Output Models.

**The right question:** What **capability** does the Use Case need, not which SDK methods do we want to invoke.

## 2. "Needed capability" is a meaningful contract for the consumer

A capability expresses an action or piece of information required by the Use Case, with inputs/outputs sufficient for application decisions.

| Inner need | Port should express | Should NOT cross the port |
| --- | --- | --- |
| Send certificate notice | `CertificateNoticeSender.queueIssuedCertificate(...)` | HTTP endpoints, template keys, SDK message objects |
| Capture approved payment | `PaymentCaptureGateway.capture(...)` | Provider SDK charge args |
| Moderate content before publication | `ContentReviewGateway.reviewForPublication(...)` | Raw moderation JSON |
| Store certificate file | `CertificateArchive.save(...)` | Bucket SDK objects, ACL-specific requests |
| Look up exchange rate | `ExchangeRateReader.getRate(...)` | Provider API query schemas |
| Issue time-limited download link | `DownloadLinkIssuer.issueForDocument(...)` | Cloud signer SDK and credentials |

A good port typically:

- Has a name describing the **task**, not just technical mechanics.
- Accepts only needed fields with clear identifiers, units, and semantics.
- Returns the states the consumer actually needs to distinguish.
- Does not require callers to know SDK versions or provider-specific exceptions.
- Carries accurate guarantees: "accepted," "committed," and "delivered" are never conflated.
- Can be faked in unit tests without creating network or SDK clients.

An interface having a single method is not automatically good. **Cohesion by capability and consumer** matters more than method count.

## 3. Wrapper, Adapter, and Anti-Corruption Layer

Three terms are frequently confused:

A **Wrapper** encases a library to simplify calls, attach logging, or manage lifecycles. A wrapper can mirror an SDK without inverting any dependencies.

An **Adapter** implements an inner-owned interface by calling an outer library or system. It translates inputs and outputs in both directions.

An **Anti-Corruption Layer (ACL)** is a group of translators/adapters shielding the application's model from an external system's concepts. It can include parsers, enum mappers, error translators, and API-version policies.

Therefore:

- A `UniversalEmailClient` used **internally inside infrastructure** to share connections/logging can be appropriate.
- `CertificateNoticeSender` in Application must be designed around the goal of sending certificate notices.
- `SdkCertificateNoticeSender` lives in the adapter, calls the provider client, and returns application outcomes.

**Do not treat the name "Adapter" as decoration.** If Application still has to pass `templateId`, `path`, and `headers`, the boundary has not solved the core problem.

## 4. Source code dependency diagram

~~~mermaid
flowchart TB
    WORKER["Outbox Worker<br/>Input Adapter"] --> UC["DispatchCertificateNotice<br/>Use Case"]
    UC --> DOMAIN["Certificate<br/>Domain Entity"]
    UC --> READ["CertificateReader<br/>Application Port"]
    UC --> PORT["CertificateNoticeSender<br/>Application Port"]
    DB["SQL Certificate Reader<br/>Persistence Adapter"] --> READ
    DB --> DOMAIN
    ADAPTER["SdkCertificateNoticeSender<br/>Integration Adapter"] --> PORT
    ADAPTER --> TRANS["Provider Translator"]
    TRANS --> SDK["Email Provider SDK"]
    ROOT["Composition Root"] --> UC
    ROOT --> DB
    ROOT --> ADAPTER
~~~

Arrows represent **source code dependencies**, not execution order. The Use Case invokes the output port at runtime, yet never imports its implementation.

- Domain knows whether a certificate has been issued.
- Application decides when to send a notice and how to handle the outcome.
- Adapter translates provider types and errors into inner contracts.
- Composition root creates the SDK client, validates config, and injects the adapter.
- Worker orchestrates committed events, acks, retries, or reconciliation.
- Presenter never calls the SDK itself to "finish" business work.

### Syntactic leakage and semantic leakage

**Direct import leakage:**

~~~typescript
// COUNTEREXAMPLE: Application references vendor SDK types.
import type { VendorQueueRequest } from "email-provider-sdk";

interface CertificateNoticeSender {
  queue(request: VendorQueueRequest): Promise<unknown>;
}
~~~

**Semantic leakage even without importing the SDK:**

~~~typescript
// STILL SUSPECT: a mirror of the provider's protocol.
interface EmailGateway {
  post(input: {
    endpoint: string;
    headers: Record<string, string>;
    templateId: string;
    variables: Record<string, unknown>;
  }): Promise<{ vendorStatus: string; code: number }>;
}
~~~

Code reviews must inspect **signatures and responsibilities** of ports, not rely solely on a linter checking import paths.

## 5. End-to-end scenario: notice of an issued certificate

After a learner completes a course:

1. The certificate-issuing transaction marks the Certificate as **ISSUED**.
2. In the same transaction, the system writes a `CertificateIssued` outbox event.
3. The outbox worker picks up the committed event with a stable `deliveryId`.
4. The worker calls `DispatchCertificateNotice`; the Use Case loads the Certificate and confirms eligibility.
5. The application port asks the provider to queue a notice, without building HTTP requests itself.
6. The adapter selects the template, constructs the verification URL on a trusted hostname, and calls the SDK.
7. The worker decides whether to ack, reschedule, or reconcile based on the outcome.

Outcome semantics:

- Provider **ACCEPTED** means the request was queued for processing; it does not prove the email was delivered.
- Provider confirming `invalid_recipient` is a definite rejection.
- Definite throttling differs from a timeout with lost response.
- When the outcome is unknown, do not blindly resend with a brand-new delivery ID.
- New provider statuses/codes must be evaluated, never defaulted to success.

**Scope of the example:** the email provider and response fields in this lesson are **illustrative assumptions**. There is no claim that a real vendor uses these exact `template_key`, `dedupe_key`, or `queued` fields. Check official documentation and sandboxes before integrating.

## 6. Domain Entity protects certificate state

~~~typescript
// domain/Certificate.ts
export type CertificateStatus = "DRAFT" | "ISSUED";

export type IssuedCertificateDetails = Readonly<{
  certificateId: string;
  recipientEmail: string;
  recipientName: string;
  courseTitle: string;
  verificationCode: string;
}>;

export class Certificate {
  constructor(
    readonly id: string,
    readonly status: CertificateStatus,
    readonly learnerEmail: string,
    readonly learnerName: string,
    readonly courseTitle: string,
    readonly verificationCode: string | null
  ) {
    if (!id.trim() ||
        !learnerEmail.trim() ||
        !learnerName.trim() ||
        !courseTitle.trim()) {
      throw new Error("INVALID_CERTIFICATE_DATA");
    }

    if (status !== "DRAFT" && status !== "ISSUED") {
      throw new Error("INVALID_CERTIFICATE_STATUS");
    }

    if (status === "ISSUED" &&
        (verificationCode === null ||
         !verificationCode.trim())) {
      throw new Error("ISSUED_CERTIFICATE_NEEDS_VERIFICATION_CODE");
    }
  }

  detailsForNotification(): IssuedCertificateDetails | null {
    if (this.status !== "ISSUED" ||
        this.verificationCode === null) {
      return null;
    }

    return Object.freeze({
      certificateId: this.id,
      recipientEmail: this.learnerEmail,
      recipientName: this.learnerName,
      courseTitle: this.courseTitle,
      verificationCode: this.verificationCode
    });
  }
}
~~~

This is an illustrative Domain Entity. It knows certificate state; it knows nothing about SDKs, templates, SMTP, HTTP 202, or API keys.

The verification code is data used to look up a certificate. Turning it into an email-channel URL belongs to the adapter/presentation boundary; the origin must be trusted. In a real system, add policies for revocation, verification-code protection, data privacy, and certificate delivery tracking.

## 7. Capability port: requesting a meaningful action

~~~typescript
// application/ports/CertificateNoticeSender.ts
export type IssueNoticeCommand = Readonly<{
  deliveryId: string;
  certificateId: string;
  recipientEmail: string;
  recipientName: string;
  courseTitle: string;
  verificationCode: string;
}>;

export type CertificateNoticeOutcome =
  | Readonly<{ kind: "ACCEPTED"; receiptId: string }>
  | Readonly<{
      kind: "PERMANENT_REJECTION";
      reason: "INVALID_RECIPIENT" | "PROVIDER_POLICY";
    }>
  | Readonly<{
      kind: "RETRYABLE_REJECTION";
      reason: "THROTTLED";
      retryAfterSeconds?: number;
    }>
  | Readonly<{ kind: "UNKNOWN" }>;

export interface CertificateNoticeSender {
  queueIssuedCertificate(
    command: IssueNoticeCommand
  ): Promise<CertificateNoticeOutcome>;
}
~~~

This port has **no** methods for managing campaigns, webhooks, templates, contacts, or the rest of the SDK. It returns only the outcomes the Use Case/worker actually needs.

| Outcome | Meaning | Must NOT be inferred |
| --- | --- | --- |
| `ACCEPTED` | Provider confirmed receipt for processing and gave a receipt | Email was delivered or read |
| `PERMANENT_REJECTION` | Provider returned a definite rejection; do not retry unconditionally | Certificate is invalid |
| `RETRYABLE_REJECTION` | Provider confirmed a temporary rejection | Unbounded arbitrary retries |
| `UNKNOWN` | Unknown whether the provider received the request | Definitely not sent |

**Port guarantees must be stated explicitly.** If a consumer needs delivery confirmation, that is an additional capability—never rename `ACCEPTED` to `DELIVERED`.

## 8. Use Case depends only on Domain and ports

~~~typescript
// application/DispatchCertificateNotice.ts
import { Certificate } from "../domain/Certificate";
import {
  CertificateNoticeSender,
  CertificateNoticeOutcome
} from "./ports/CertificateNoticeSender";

export interface CertificateReader {
  findById(certificateId: string): Promise<Certificate | null>;
}

export type DispatchCertificateNoticeInput = Readonly<{
  certificateId: string;
  deliveryId: string;
}>;

export type DispatchCertificateNoticeResult =
  | Readonly<{ kind: "QUEUED"; receiptId: string }>
  | Readonly<{
      kind: "NOT_SENT";
      reason:
        | "INVALID_JOB"
        | "CERTIFICATE_NOT_FOUND"
        | "CERTIFICATE_NOT_ISSUED"
        | "INVALID_RECIPIENT"
        | "PROVIDER_POLICY";
    }>
  | Readonly<{
      kind: "RETRY_LATER";
      retryAfterSeconds?: number;
    }>
  | Readonly<{ kind: "RECONCILE_PROVIDER_OUTCOME" }>;

function unreachable(value: never): never {
  throw new Error("UNHANDLED_SEND_RESULT: " + value);
}

export class DispatchCertificateNotice {
  constructor(
    private readonly certificates: CertificateReader,
    private readonly sender: CertificateNoticeSender
  ) {}

  async execute(
    input: DispatchCertificateNoticeInput
  ): Promise<DispatchCertificateNoticeResult> {
    if (typeof input.certificateId !== "string" ||
        !input.certificateId.trim() ||
        typeof input.deliveryId !== "string" ||
        !input.deliveryId.trim()) {
      return { kind: "NOT_SENT", reason: "INVALID_JOB" };
    }

    const certificate = await this.certificates.findById(
      input.certificateId
    );
    if (!certificate) {
      return { kind: "NOT_SENT", reason: "CERTIFICATE_NOT_FOUND" };
    }

    const details = certificate.detailsForNotification();
    if (!details) {
      return { kind: "NOT_SENT", reason: "CERTIFICATE_NOT_ISSUED" };
    }

    const outcome: CertificateNoticeOutcome =
      await this.sender.queueIssuedCertificate({
        deliveryId: input.deliveryId,
        ...details
      });

    switch (outcome.kind) {
      case "ACCEPTED":
        return { kind: "QUEUED", receiptId: outcome.receiptId };
      case "PERMANENT_REJECTION":
        return { kind: "NOT_SENT", reason: outcome.reason };
      case "RETRYABLE_REJECTION":
        return {
          kind: "RETRY_LATER",
          retryAfterSeconds: outcome.retryAfterSeconds
        };
      case "UNKNOWN":
        return { kind: "RECONCILE_PROVIDER_OUTCOME" };
      default:
        return unreachable(outcome);
    }
  }
}
~~~

The Use Case instantiates no SDK client, sets no HTTP headers, and picks no template keys. You can swap providers without touching the rule "send notice only when the certificate is issued."

**Job input security:** `deliveryId` must be a stable identifier from a verified event or outbox store, never an arbitrary client-chosen value used to email random recipients. In multi-tenant setups, resolve tenant and owner from trusted sources.

**Technical errors differ from business outcomes:** database disconnects, broken credentials, or a provider returning a new schema must never turn into `NOT_SENT: INVALID_RECIPIENT`. Those route through error boundaries and worker failure handling.

## 9. The adapter's job is translation, not policy decisions

An SDK adapter is allowed to:

- Build requests matching the provider's API version.
- Select the email template from validated configuration.
- Construct verification URLs on a trusted origin.
- Translate enums and fields back and forth without leaking vendor DTOs into the core.
- Validate provider responses at runtime.
- Classify known SDK errors and unknown outcomes.
- Manage timeouts, connection reuse, tracing, rate limits, and safe retries.
- Control PII in logs and restrict credential permissions.

An SDK adapter must NOT:

- Decide on its own that `DRAFT` certificates can also be emailed.
- Mutate Domain Entities or evaluate certificate-issuance eligibility.
- Query the DB directly for extra data outside its contract.
- Return raw SDK responses to the Use Case.
- Treat timeout errors as business rejections or silent successes.

**An adapter can be technically complex, while its contract with the Use Case stays simple and semantically stable.**

## 10. Illustrative provider-specific requests and outcomes

Hypothetical provider accepts:

~~~json
{
  "recipient": "learner@example.edu",
  "template_key": "certificate-v2",
  "parameters": {
    "recipient_name": "Minh",
    "course_title": "Clean Architecture",
    "verification_url": "https://verify.example.edu/certificates/VERIFY123"
  },
  "dedupe_key": "delivery-1"
}
~~~

A queued confirmation response:

~~~json
{
  "status": "queued",
  "message_id": "msg-8821"
}
~~~

Other statuses **under the hypothetical contract**:

| Provider | Application outcome | Meaning to preserve |
| --- | --- | --- |
| `queued + message_id` | `ACCEPTED + receiptId` | Received, not necessarily delivered |
| `rejected + invalid_recipient` | `PERMANENT_REJECTION: INVALID_RECIPIENT` | Definite rejection |
| `rejected + policy_blocked` | `PERMANENT_REJECTION: PROVIDER_POLICY` | Provider policy |
| `rate_limited` | `RETRYABLE_REJECTION: THROTTLED` | Can be rescheduled |
| Timeout losing response after send | `UNKNOWN` | Needs reconciliation or idempotent retry |
| Unknown status or missing field | Contract error | Do not guess success |

This is not a universal standard across email SDKs. **Verify real provider docs and sandboxes** before applying any mapping.

## 11. Translator decouples SDK request/response shapes from the port

~~~typescript
// adapters/email/ProviderTranslator.ts
import {
  CertificateNoticeOutcome,
  IssueNoticeCommand
} from "../../application/ports/CertificateNoticeSender";

export type VendorQueueRequest = Readonly<{
  recipient: string;
  template_key: string;
  parameters: Readonly<{
    recipient_name: string;
    course_title: string;
    verification_url: string;
  }>;
  dedupe_key: string;
}>;

export class ProviderContractError extends Error {
  constructor() {
    super("UNRECOGNIZED_EMAIL_PROVIDER_RESPONSE");
  }
}

function record(value: unknown): Record<string, unknown> {
  if (value === null ||
      typeof value !== "object" ||
      Array.isArray(value)) {
    throw new ProviderContractError();
  }
  return value as Record<string, unknown>;
}

export function toVendorQueueRequest(
  input: IssueNoticeCommand,
  templateKey: string,
  verifiedOrigin: string
): VendorQueueRequest {
  return {
    recipient: input.recipientEmail,
    template_key: templateKey,
    parameters: {
      recipient_name: input.recipientName,
      course_title: input.courseTitle,
      verification_url:
        verifiedOrigin + "/certificates/" +
        encodeURIComponent(input.verificationCode)
    },
    dedupe_key: input.deliveryId
  };
}

export function fromVendorQueueResponse(
  response: unknown
): CertificateNoticeOutcome {
  const row = record(response);

  if (row.status === "queued") {
    if (typeof row.message_id !== "string" ||
        !row.message_id.trim()) {
      throw new ProviderContractError();
    }
    return { kind: "ACCEPTED", receiptId: row.message_id };
  }

  if (row.status === "rejected") {
    if (row.reason_code === "invalid_recipient") {
      return {
        kind: "PERMANENT_REJECTION",
        reason: "INVALID_RECIPIENT"
      };
    }
    if (row.reason_code === "policy_blocked") {
      return {
        kind: "PERMANENT_REJECTION",
        reason: "PROVIDER_POLICY"
      };
    }
    throw new ProviderContractError();
  }

  if (row.status === "rate_limited") {
    const retryAfter = row.retry_after_seconds;
    if (retryAfter === undefined) {
      return {
        kind: "RETRYABLE_REJECTION",
        reason: "THROTTLED"
      };
    }

    if (typeof retryAfter !== "number" ||
        !Number.isSafeInteger(retryAfter) ||
        retryAfter < 0 || retryAfter > 86_400) {
      throw new ProviderContractError();
    }

    return {
      kind: "RETRYABLE_REJECTION",
      reason: "THROTTLED",
      retryAfterSeconds: retryAfter
    };
  }

  throw new ProviderContractError();
}
~~~

Key points:

- The translator takes Application-owned inputs and returns Application outcomes.
- `template_key`, `dedupe_key`, and `message_id` appear only inside the adapter.
- The response is typed as `unknown` because runtime data from a vendor is untrusted.
- Unrecognized codes **are never automatically mapped to `ACCEPTED`**.
- `retryAfter` is validated for type, finiteness, and bounds.
- Error messages contain no raw payloads or PII.

`verifiedOrigin` must be validated as a trusted HTTPS hostname in bootstrap/adapter config, never taken from a `Host` header or an arbitrary client-supplied URL.

## 12. SDK adapter implements exactly one capability

~~~typescript
// adapters/email/SdkCertificateNoticeSender.ts
import {
  CertificateNoticeSender,
  CertificateNoticeOutcome,
  IssueNoticeCommand
} from "../../application/ports/CertificateNoticeSender";
import {
  VendorQueueRequest,
  toVendorQueueRequest,
  fromVendorQueueResponse
} from "./ProviderTranslator";

// This technical interface belongs solely to the ADAPTER.
interface VendorMessageClient {
  queueMessage(request: VendorQueueRequest): Promise<unknown>;
}

// Example error classified by a lower integration layer.
// Real implementations map from concrete SDK error classes.
export class ProviderTransportFailure extends Error {}

export class SdkCertificateNoticeSender
  implements CertificateNoticeSender {
  private readonly verifiedOrigin: string;

  constructor(
    private readonly sdk: VendorMessageClient,
    private readonly templateKey: string,
    verificationBaseUrl: string
  ) {
    if (!templateKey.trim()) {
      throw new Error("EMAIL_TEMPLATE_KEY_NOT_CONFIGURED");
    }

    const url = new URL(verificationBaseUrl);
    if (url.protocol !== "https:" ||
        url.username || url.password ||
        url.search || url.hash ||
        url.pathname !== "/") {
      throw new Error("INVALID_VERIFICATION_ORIGIN");
    }

    this.verifiedOrigin = url.origin;
  }

  async queueIssuedCertificate(
    command: IssueNoticeCommand
  ): Promise<CertificateNoticeOutcome> {
    const request = toVendorQueueRequest(
      command,
      this.templateKey,
      this.verifiedOrigin
    );

    let response: unknown;
    try {
      response = await this.sdk.queueMessage(request);
    } catch (error) {
      if (error instanceof ProviderTransportFailure) {
        // Request may already have been received by the provider.
        return { kind: "UNKNOWN" };
      }
      // Do not mask config/programming/unauthorized errors.
      throw error;
    }

    return fromVendorQueueResponse(response);
  }
}
~~~

The Use Case has no idea how many methods the SDK client has. The adapter exposes one small capability port with meaningful states.

**Why not catch every exception as `UNKNOWN`?** Because a broken API key, validation bug, or misconfiguration exception is not the same as a disconnect after sending. A catch-all hides programming bugs and creates endless retry loops. Classify only verified SDK transport errors.

**Regarding idempotency:** the request carries `dedupe_key` in this example, yet that **does not guarantee** the provider actually deduplicates. Check the vendor spec for key scope, retention window, conflicting-payload handling, and timeout behavior.

## 13. Composition root owns provider configuration

~~~typescript
// main/compositionRoot.ts — illustrative, not standalone runnable.
import { DispatchCertificateNotice }
  from "../application/DispatchCertificateNotice";
import { SdkCertificateNoticeSender }
  from "../adapters/email/SdkCertificateNoticeSender";
import { SqlCertificateReader }
  from "../adapters/persistence/SqlCertificateReader";

// Factories, configuration, and dbConnection are supplied by bootstrap.
const sdk = createEmailProviderSdk({
  apiKey: configuration.email.apiKey,
  timeoutMs: configuration.email.timeoutMs
});

const sender = new SdkCertificateNoticeSender(
  { queueMessage: request => sdk.messages.queue(request) },
  configuration.email.certificateTemplateKey,
  configuration.application.verificationOrigin
);

export const dispatchCertificateNotice =
  new DispatchCertificateNotice(
    new SqlCertificateReader(dbConnection),
    sender
  );
~~~

Those factories, `configuration`, and `dbConnection` are hypothetical bootstrap dependencies. The composition root is permitted to know both adapters and SDKs.

Bootstrap responsibilities:

- Validate API keys, templates, and origins before accepting traffic.
- Provision SDK permissions under **least privilege**.
- Configure verified timeouts, connection reuse, and retry policies.
- Manage credentials via secret management rather than Use Case inputs.
- Select sandbox/fake/production implementations per environment.
- Attach tracing, metrics, and concurrency caps for the provider.
- Never log secrets or full requests containing learner data.

A Use Case should need zero edits when the email provider upgrades its SDK version as long as the capability semantics remain intact.

## 14. Accepted, Delivered, and Outcome Unknown are three distinct concepts

Suppose a provider returns `queued` as soon as the message enters its pipeline. The recipient still might not receive the email because:

- The provider processes asynchronously.
- The email bounces or is blocked by spam filters.
- Recipient quotas or policies reject it.
- The mailbox is locked or the address became invalid.
- Latency exists between queueing and delivery.

**`ACCEPTED`** means the provider **received the request**. **`DELIVERED`** requires a separate verification mechanism: provider status queries, webhooks, or a reconciliation workflow with matching reliability.

**`UNKNOWN`** commonly occurs when connectivity drops after sending the request. Two possibilities exist: the provider received it and the response was lost, or it never received it. Never assume either one by default.

If the UI or worker needs to know "the email was delivered," design an additional capability:

~~~typescript
export type DeliveryStatus =
  | Readonly<{ kind: "IN_TRANSIT" }>
  | Readonly<{ kind: "DELIVERED"; deliveredAtEpochMs: number }>
  | Readonly<{ kind: "BOUNCED" }>
  | Readonly<{ kind: "UNKNOWN" }>;

export interface CertificateDeliveryStatusReader {
  queryByDeliveryId(deliveryId: string): Promise<DeliveryStatus>;
}
~~~

This is an **optional extension contract when needed**, not mandatory upfront. Real providers may not support querying by `deliveryId`; if so, adapt the reconciliation approach rather than promising a nonexistent capability.

## 15. Side effects outside the database: use an outbox when appropriate

A DB transaction issuing a Certificate **cannot roll back an email**. Sending before `COMMIT` risks emailing a learner about a Certificate that does not exist yet.

Proper flow:

~~~mermaid
sequenceDiagram
    participant U as IssueCertificate Use Case
    participant DB as Database
    participant W as Outbox Worker
    participant G as CertificateNoticeSender
    participant P as Email Provider

    U->>DB: BEGIN
    U->>DB: INSERT / UPDATE Certificate ISSUED
    U->>DB: INSERT Outbox CertificateIssued
    U->>DB: COMMIT
    DB-->>U: Commit confirmed
    W->>DB: Claim pending outbox event
    W->>G: queueIssuedCertificate(deliveryId)
    G->>P: SDK-specific queue request
    P-->>G: queued / rejected / unknown
    G-->>W: Capability result
    W->>DB: Ack / retry / reconcile
~~~

The outbox guarantees **the event and the Certificate change persist in the same DB transaction**. The worker executes external side effects **after commit**.

Limitation: the worker may send successfully and crash before acking; restarting can cause a duplicate send. Stable delivery IDs and provider idempotency (if supported) reduce risk, yet **never assume exactly-once delivery**.

The `CertificateNoticeSender` port does not need to import Outbox tables or database Units of Work. The worker and persistence adapter keep separate responsibility for claiming, retrying, and event state.

## 16. An idempotency key does not automatically guarantee once-only delivery

In our example, `deliveryId` is placed into `dedupe_key`. That is merely **a field in the request** if the real provider does not publish a deduplication guarantee.

Distinguish three cases:

| Provider capability | Handling strategy | Must NOT claim |
| --- | --- | --- |
| Supports idempotency keys with explicit contract | Retry with same key and payload within published TTL | Email was delivered exactly once |
| Stores only reference/metadata ID | Use ID for lookup/reconciliation if API exists | Metadata prevents duplicate requests |
| No reliable dedup or lookup | Hold `UNKNOWN`, cap retries, or use manual reconciliation | Blind retries are safe |

Check:

1. Is the key scoped to account, tenant, or endpoint?
2. Does reusing the same key with a different payload get rejected?
3. How long does the provider retain the key?
4. On timeout, is there an API to query the outcome by key?
5. When retrying, does the SDK auto-generate a fresh request ID?
6. Does the provider deduplicate **queue calls**, or guarantee no **duplicate deliveries**?
7. Can webhooks arrive multiple times or out of order?

Safe retries are not just "calling the same method again." They must respect the provider's contract, outcome model, and worker state machine.

### One outbox event does not automatically equal one delivered email

An outbox protects **event creation alongside DB mutations**. It normally yields at-least-once processing rather than solving all external side effects. Use stable `eventId`/`deliveryId` values, attempt logs, retry policies, and consumer/provider deduplication where genuinely supported.

## 17. Classifying errors by what the Application needs to decide

An SDK can throw exceptions for HTTP 400, 401, 403, 429, 5xx, timeouts, dropped connections, or invalid response schemas. Do not collapse all of them into a single boolean.

| Situation | Where handled? | Appropriate contract |
| --- | --- | --- |
| Certificate is not yet `ISSUED` | Domain/Application | `NOT_SENT: CERTIFICATE_NOT_ISSUED` |
| Provider confirms invalid recipient | Adapter -> Application outcome | `PERMANENT_REJECTION` |
| Provider confirms throttling | Adapter -> Application outcome | `RETRYABLE_REJECTION` |
| Timeout after request may have gone out | Adapter | `UNKNOWN`, needs reconciliation |
| Provider returns unrecognized status | Translator | `ProviderContractError` |
| Expired/broken API key | Bootstrap/Adapter | Config/operational error, alert |
| Database cannot load Certificate | Persistence adapter | Infrastructure error, do not fake `NOT_FOUND` |
| SDK logic error due to caller misuse of schema | Adapter and integration tests | Technical error, do not fake invalid recipient |
| Webhook invalid signature | Webhook inbound adapter | Reject processing external event |

**Never map HTTP 5xx automatically to "not sent."** If the provider processed the request and then failed sending the response, side effects may exist. Use knowledge of the specific API to classify accurately.

Adapters can return union outcomes for cases Application must decide on. Configuration or programming faults can throw exceptions for the operational error boundary to handle. There is no need to turn every HTTP error code into a huge Domain enum.

### Never catch-all and return a business rejection

~~~typescript
// COUNTEREXAMPLE: timeout, provider bug, and config error are masked.
try {
  await sdk.queueMessage(request);
  return { kind: "ACCEPTED" as const, receiptId: "unknown" };
} catch {
  return {
    kind: "PERMANENT_REJECTION" as const,
    reason: "INVALID_RECIPIENT" as const
  };
}
~~~

In the correct version, `ACCEPTED` requires a valid receipt, and `UNKNOWN` is distinct from `PERMANENT_REJECTION`.

## 18. Data boundary: always treat provider responses as untrusted

TypeScript SDK types check at compile time only; they do not validate runtime payloads. An external API can:

- Introduce a new enum or status.
- Return an empty body when rate-limited.
- Rename fields across API versions.
- Return a broken JSON schema on 5xx errors.
- Wrap payloads in a different envelope across SDK versions.
- Have null fields or numbers serialized as strings.
- Have mocks/test doubles drifting from the real contract.

An unverified cast:

~~~typescript
// COUNTEREXAMPLE: compiles, zero runtime validation.
const response = await sdk.queueMessage(request)
  as { status: "queued"; message_id: string };

return {
  kind: "ACCEPTED" as const,
  receiptId: response.message_id
};
~~~

The translator in Section 11 takes `unknown`, checks types, enums, and required fields. If the provider returns an unverified `status: "deferred"`, **never silently treat it as success**.

**Fail closed** here means not guessing a critical outcome when the contract is unclear. It does not mean "every provider error is a business rejection." On a new status, alert on contract drift, review documentation, and execute a controlled migration.

## 19. Balancing narrow ports against overly fragmented abstractions

The opposite mistake from "wrapping the whole SDK" is creating an interface for every single technical step:

~~~typescript
// COUNTEREXAMPLE: caller has to drive the SDK like a state machine.
interface TemplateSetter {
  setTemplate(templateKey: string): void;
}

interface RecipientSetter {
  setRecipient(email: string): void;
}

interface MessageFlusher {
  flush(): Promise<unknown>;
}
~~~

The Use Case still knows templates and provider operation ordering. Interface count grows while the boundary gets no cleaner.

A capability port can have multiple methods if they are genuinely cohesive:

~~~typescript
export interface CertificateNotificationGateway {
  queueIssuedCertificate(
    input: IssueNoticeCommand
  ): Promise<CertificateNoticeOutcome>;

  // Add only when the consumer needs reconciliation:
  // queryDeliveryStatus(deliveryId: string):
  //   Promise<CertificateDeliveryStatus>;
}
~~~

**Cohesion criteria:**

- Does the same consumer need those operations?
- Do they share the same outcome/guarantee model?
- Would swapping the vendor change them together?
- Does it violate Interface Segregation by forcing a caller to know unrelated tasks?
- Does it expose vendor config/endpoints the consumer does not need?

A shared HTTP library, SDK retry helper, or logger can sit inside **infrastructure internals** for technical reuse without becoming an application port.

## 20. When multiple Use Cases share the same provider

The learning platform might also send enrollment emails, study reminders, and support confirmations. Two extremes to avoid:

**Extreme A:** each Use Case imports the SDK and formats requests itself, causing duplication and coupling.

**Extreme B:** a single `UniversalNotificationProvider` in Application with 80 methods from the marketing/email SDK, coupling every consumer to a bloated interface.

Balanced approach:

- Ports per **real business task** such as `CertificateNoticeSender`, `EnrollmentConfirmationSender`, and `ReminderScheduler` when their contracts differ.
- Share a port only if outcomes and guarantees truly align.
- Share client authentication, retry helpers, observability, JSON parsers, and connection pools **inside adapters**.
- Reuse template mappings only when they change for the same reason.
- Never push arbitrary `templateId + Record<string, unknown>` into Use Cases just to make an endpoint "flexible."

**Semantic reuse beats technical signature reuse.**

## 21. If the provider changes, what should change?

Suppose Provider A is replaced with Provider B. The `CertificateNoticeSender` contract can stay intact if both providers offer the same capability with equivalent semantics.

**Expected to change:**

1. SDK client factory.
2. Provider request/response translator.
3. Error classes and rate-limit/timeout bounds.
4. Idempotency/lookup mechanism if the provider supports it differently.
5. Test fixtures and sandbox contract tests.
6. Token, template, and webhook configuration.
7. Concrete adapter implementation.

**Should stay unchanged if business rules stay unchanged:**

- `Certificate` domain entity and its `ISSUED` status.
- Use Case checking that the Certificate has been issued.
- The capability contract meaning "queue notice."
- Policy unit tests using the fake sender.
- Application outcome codes, **provided** the new provider supports equivalent guarantees.

You cannot promise zero-effort provider swaps in all cases. If Provider B lacks status lookup or only returns "request received" with no receipt, revisit the contract, provider choice, or workflow design. The real benefit of adapters is **exposing semantic gaps at one clear boundary** instead of letting them leak into every Use Case.

## 22. Unit testing the Use Case with a fake capability

A narrow port lets us test Use Case logic with no network or SDK.

~~~typescript
// tests/DispatchCertificateNotice.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Certificate } from "../domain/Certificate";
import {
  DispatchCertificateNotice
} from "../application/DispatchCertificateNotice";
import {
  CertificateNoticeSender
} from "../application/ports/CertificateNoticeSender";

function issued(): Certificate {
  return new Certificate(
    "cert-1", "ISSUED", "learner@example.edu", "Minh",
    "Clean Architecture", "VERIFY123"
  );
}

test("DRAFT Certificate does not call provider port", async () => {
  const calls: string[] = [];

  const sender: CertificateNoticeSender = {
    queueIssuedCertificate: async () => {
      calls.push("send");
      return { kind: "ACCEPTED", receiptId: "msg-1" };
    }
  };

  const useCase = new DispatchCertificateNotice(
    {
      findById: async () => new Certificate(
        "cert-1", "DRAFT", "learner@example.edu",
        "Minh", "Clean Architecture", null
      )
    },
    sender
  );

  assert.deepEqual(
    await useCase.execute({
      certificateId: "cert-1",
      deliveryId: "delivery-1"
    }),
    {
      kind: "NOT_SENT",
      reason: "CERTIFICATE_NOT_ISSUED"
    }
  );
  assert.deepEqual(calls, []);
});

test("Use Case passes stable deliveryId and receives QUEUED", async () => {
  const received: string[] = [];

  const sender: CertificateNoticeSender = {
    queueIssuedCertificate: async command => {
      received.push(command.deliveryId);
      assert.equal(command.certificateId, "cert-1");
      return { kind: "ACCEPTED", receiptId: "msg-1" };
    }
  };

  const useCase = new DispatchCertificateNotice(
    { findById: async () => issued() },
    sender
  );

  assert.deepEqual(
    await useCase.execute({
      certificateId: "cert-1",
      deliveryId: "delivery-1"
    }),
    { kind: "QUEUED", receiptId: "msg-1" }
  );
  assert.deepEqual(received, ["delivery-1"]);
});

test("UNKNOWN must not be interpreted as email delivered", async () => {
  const useCase = new DispatchCertificateNotice(
    { findById: async () => issued() },
    {
      queueIssuedCertificate: async () => ({
        kind: "UNKNOWN"
      })
    }
  );

  assert.deepEqual(
    await useCase.execute({
      certificateId: "cert-1",
      deliveryId: "delivery-1"
    }),
    { kind: "RECONCILE_PROVIDER_OUTCOME" }
  );
});
~~~

These tests need **no** API key, internet, or full SDK mocks. They prove the Use Case requests only the capability and handles outcomes properly.

**Limitation:** fake tests do not prove the real provider has the exact enums or idempotency contract we assumed. Separate adapter tests and sandbox contract tests are required.

## 23. Adapter unit tests verify requests and translators

~~~typescript
// tests/SdkCertificateNoticeSender.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  SdkCertificateNoticeSender,
  ProviderTransportFailure
} from "../adapters/email/SdkCertificateNoticeSender";
import {
  ProviderContractError
} from "../adapters/email/ProviderTranslator";

const command = {
  deliveryId: "delivery-1",
  certificateId: "cert-1",
  recipientEmail: "learner@example.edu",
  recipientName: "Minh",
  courseTitle: "Clean Architecture",
  verificationCode: "VERIFY123"
};

test("provider queued maps to ACCEPTED", async () => {
  let requestSent: unknown;

  const sender = new SdkCertificateNoticeSender(
    {
      queueMessage: async request => {
        requestSent = request;
        return { status: "queued", message_id: "msg-1" };
      }
    },
    "certificate-v2",
    "https://verify.example.edu"
  );

  assert.deepEqual(
    await sender.queueIssuedCertificate(command),
    { kind: "ACCEPTED", receiptId: "msg-1" }
  );

  assert.deepEqual(requestSent, {
    recipient: "learner@example.edu",
    template_key: "certificate-v2",
    parameters: {
      recipient_name: "Minh",
      course_title: "Clean Architecture",
      verification_url:
        "https://verify.example.edu/certificates/VERIFY123"
    },
    dedupe_key: "delivery-1"
  });
});

test("provider unknown status raises contract error", async () => {
  const sender = new SdkCertificateNoticeSender(
    { queueMessage: async () => ({ status: "deferred" }) },
    "certificate-v2",
    "https://verify.example.edu"
  );

  await assert.rejects(
    () => sender.queueIssuedCertificate(command),
    ProviderContractError
  );
});

test("lost network response returns UNKNOWN", async () => {
  const sender = new SdkCertificateNoticeSender(
    {
      queueMessage: async () => {
        throw new ProviderTransportFailure("network disconnected");
      }
    },
    "certificate-v2",
    "https://verify.example.edu"
  );

  assert.deepEqual(
    await sender.queueIssuedCertificate(command),
    { kind: "UNKNOWN" }
  );
});
~~~

**Additional cases to cover:** `invalid_recipient`, `policy_blocked`, `rate_limited`, negative/non-integer/huge `retryAfter`, missing `message_id`, null responses, invalid API keys, non-HTTPS hostnames, and empty template IDs.

Note: a fake client checks translator logic **against our assumptions**. It does not verify that the real SDK uses `queueMessage` or returns statuses as expected.

## 24. Contract/sandbox tests confirm assumptions about the real SDK

A third-party library can change APIs and behavior even while TypeScript types still compile. Verify at the integration boundary.

| What to verify | Approach |
| --- | --- |
| Request format is valid | Contract fixtures + SDK/sandbox tests |
| What `queued` means | Provider docs + sandbox runs |
| Rejection states | Test responses/exceptions against contract |
| Under-privileged API key | Controlled integration test |
| Where `RetryAfter` is returned | Inspect documented SDK errors/responses |
| How idempotency keys behave | Retry same key and payload in sandbox |
| Could a timed-out request have been received? | Fault injection, provider docs |
| Webhook signatures/duplicates | Verify signed test webhooks |
| Can one send emit multiple events? | Test state transitions, deduplication |
| SDK version upgrades | Pin versions, read changelogs, run regressions |
| Does PII leak into logs? | Inspect structured logs with test data |
| Does client silently auto-retry? | SDK configuration + instrumentation |

An SDK upgrade procedure:

1. Record current pinned version and critical contracts.
2. Upgrade in an isolated branch/env and review breaking changes.
3. Run unit/adapter/contract tests.
4. Check retry/timeout semantics and any changed defaults.
5. Test in sandbox with proper quotas and test credentials.
6. Deploy with monitoring on accepted/rejected/unknown outcomes.
7. Keep an adapter rollback path if the provider breaks contract.

**Never use production learner email addresses as bulk test data.** Prefer sandboxes, test accounts, and synthetic data.

## 25. Security at the third-party library boundary

The outer ring connects the system to a vendor with credentials and user data, so strong controls are essential:

**Data minimization:** send only the email, name, course title, and verification link needed. Never send the entire Certificate Entity, ORM row, session tokens, or unrelated grade data.

**Least privilege:** an API key for queueing messages does not need permissions to delete contacts, export recipient lists, or administer the account if the provider supports narrow scopes.

**Trusted verification origin:** build verification URLs from system-owned HTTPS configuration, never from a `Host` header or arbitrary request hostname (phishing risk).

**Template escaping:** never inject unescaped raw HTML into provider templates; check the provider engine's escaping rules.

**Tenant isolation:** in multi-organization setups, adapters select credentials/scopes from trusted context rather than letting clients supply arbitrary tenant IDs and infrastructure privileges.

**Webhook security:** status callbacks from providers must verify signatures, timestamps, replay protection, and idempotency; never trust anonymous POST payloads.

**Supply chain:** manage versions, scan vulnerabilities, limit transitive dependencies, and verify package provenance where suitable.

**PII logging:** avoid logging raw requests/responses or `verificationCode`. Log `correlationId`, protected `deliveryId`, and general status codes instead of copying raw email bodies.

Wrapping an SDK does not automatically solve authorization. The Use Case and input boundary must still protect who is allowed to send notices to which addresses.

## 26. Where do performance, timeouts, and retries belong?

Separate responsibilities by meaning:

- **SDK adapter:** technical timeouts, connection reuse, serialization, request validation, low-level metrics, response mapping.
- **Application/worker:** overall job deadline, outcome-based retry policy, attempt counts, reconciliation, and failed-event handling.
- **Domain:** eligibility conditions for notification, unaware of socket timeouts.
- **Composition root:** environment config, credentials, rate limits, and client setup.

Key notes:

1. Never hold a DB transaction open while waiting on the email provider.
2. Never let an SDK auto-retry infinitely on side-effecting calls.
3. When a worker retries, keep the **same `deliveryId`** for the same intent and check idempotency contracts.
4. On provider rate limits, use bounded backoff with jitter.
5. On lost responses, prefer querying status if supported before resending.
6. With high message volume, bound concurrency to stay within quotas.
7. Never share a mutable SDK request builder across concurrent requests, as recipients can mix.

**Should ports accept `timeoutMs`?** Only when a deadline is meaningful to the consumer's policy. Socket/SDK timeout parameters usually should not traverse into Application. You can use a framework-independent deadline/cancellation abstraction if the Use Case genuinely needs work cancellation.

## 27. When is a dedicated capability wrapper NOT needed?

Not every external package needs a class or interface. Avoid abstraction overhead that creates zero value.

Cases where direct use may make sense:

- **Pure, deterministic, I/O-free libraries** like small, stable string utilities.
- **Arithmetic/decimal libraries** when the team deliberately accepts the library type as part of the core model.
- **One-off migration scripts** in infrastructure with no long-lived Use Case depending on them.
- **Pure helpers used strictly inside an adapter**, never leaking into Domain/Application.
- A library with a tiny, domain-fitting API whose replacement cost is lower than adapter maintenance.

Conversely, a wrapper usually provides high value when:

- The library performs network I/O, uses secrets, or triggers side effects.
- Its API is broad or vendor-specific, full of custom enums/DTOs.
- You need to fake it in Use Case tests without initializing the SDK.
- Timeouts/retries can cause duplicate side effects.
- Provider changes or breaking upgrades are plausible.
- A boundary is needed to protect PII, tenant scope, or sensitive data.

**Do not enforce "every external package import in Domain is wrong" dogmatically.** Evaluate function, ownership, and dependency stability. An explicit, tested decision beats a useless wrapper that merely renames methods.

## 28. Roadmap to refactor direct SDK usage inside a Use Case

If a system already calls an SDK directly, migrate one Use Case at a time without a full rewrite:

1. **List the SDK methods actually invoked**, along with key payloads and errors.
2. **Identify the consumer's capability**, rather than starting from the vendor's API catalog.
3. **Write characterization tests** capturing current behavior.
4. **Define a narrow port in Application** with meaningful inputs/outputs.
5. **Create an adapter and translator** wrapping the current SDK.
6. **Replace direct SDK calls in the Use Case with port injection.**
7. **Move config, API keys, templates, hostnames, and timeouts into the composition root/adapter.**
8. **Audit side effects:** separate external calls from DB transactions; add outbox/idempotency if needed.
9. **Write unit tests** for the Use Case using a fake port.
10. **Write adapter/contract tests** with a fake client and the SDK sandbox.
11. **Migrate other entry points** onto the same boundary so no path calls the SDK directly.
12. **Add architecture rules** and track SDK migration via metrics.
13. **Expand ports only on concrete need**, never cloning the rest of the SDK "just in case."

~~~mermaid
flowchart LR
    OLD["Use Case imports SDK"] --> NEED["Identify true capability"]
    NEED --> PORT["CertificateNoticeSender port"]
    PORT --> CORE["Pure Use Case"]
    EXT["Sdk Adapter + Translator"] --> PORT
    EXT --> SDK["Vendor SDK"]
    ROOT["Composition Root"] --> EXT
    ROOT --> CORE
    CORE --> UNIT["Unit tests with fakes"]
    EXT --> CONTRACT["Adapter / Sandbox contract tests"]
~~~

The intent is to **shrink the blast radius of change**, not add files or rename namespaces cosmetically.

## 29. Architecture tests block inward-violating imports

Reference rules:

~~~text
domain/
  ALLOW: domain/
  FORBID: application/, adapters/, provider_sdk/, http/, orm/

application/
  ALLOW: application/, domain/
  FORBID: adapters/, provider_sdk/, http/, orm/

adapters/email/
  ALLOW: application ports, provider SDK, translator

adapters/persistence/
  ALLOW: application ports, domain, ORM / SQL

main/
  ALLOW: application/, adapters/, provider SDK, framework
~~~

Example imports that **must not** appear in Domain or Application:

~~~typescript
import { EmailClient } from "email-provider-sdk";
import { ProviderSendRequest } from "email-provider-sdk";
import {
  SdkCertificateNoticeSender
} from "../adapters/email/SdkCertificateNoticeSender";
~~~

Use `dependency-cruiser`, ESLint import restrictions, ArchUnit, or stack-appropriate tooling. Supplement with **reviews for semantic leakage**, because a port shaped like `post(path, headers, body)` passes linters even without importing the SDK.

## 30. Design decision matrix

| Situation | Usually appropriate choice | Reason |
| --- | --- | --- |
| Use Case only needs certificate notice | Narrow `CertificateNoticeSender` | Tied to needed capability |
| Multiple Use Cases send different notices | Capability ports sharing an SDK client inside adapter | Avoid forcing one universal interface |
| Provider response changes enums/fields | Translator/contract tests | Isolate contract drift |
| SDK returns untrusted data | Runtime parser from `unknown` | Prevent false successes |
| Provider times out after send | `UNKNOWN` + reconciliation | Do not assume unsent |
| Email after DB commit | Outbox + worker | Avoid side effects on transaction rollback |
| Stable pure library | Consider direct usage | Avoid pointless abstraction |
| SDK in a one-off migration script | Direct use in infrastructure can be fine | No long-lived core policy |
| Switching Provider A to B | Swap adapter/config and check semantic gaps | Shrink blast radius without promising zero effort |
| Port returns raw SDK objects | Create Application-owned DTOs/outcomes | Avoid leaking provider models |
| Use Case tests hit real network | Inject fake capability port | Separate policy from infrastructure |
| Complex quotas and retries | Tested adapter + worker retry policy | Prevent unbounded retries creating duplicates |

## 31. Common anti-patterns

| Sign | Risk | Fix |
| --- | --- | --- |
| `IEmailSdkWrapper` exposes all SDK methods | Interface pollution; upgrades leak into core | Consumer-owned capability port |
| Use Case passes `template_id` and vendor URL | Technical coupling | Config/translator in adapter |
| Gateway only has `post(path, headers, body)` | Semantic leakage | Goal-oriented methods |
| Port returns `VendorResponse` or SDK exceptions | Core must know SDK | Meaningful inner outcomes and errors |
| Catching all errors as `false` | Loses timeout/permission/config distinction | Typed outcomes + technical errors |
| Mapping `queued` to `delivered` | Misleading status | Separate receipt from delivery |
| Retrying with a fresh `deliveryId` | Duplicate sends | Stable key + idempotency contract |
| Sending email before committing certificate | Email for non-existent certificate | Transactional outbox |
| Casting raw response `as DomainType` | Silent schema drift | Runtime validation |
| API key flowing from HTTP request into Use Case | Credential leak/abuse | Secrets and bootstrap |
| Verification URL built from `Host` header | Phishing/link tampering | HTTPS trusted origin |
| Sharing mutable client state holding recipient | Cross-request data mixing | Immutable per-operation requests |
| One interface per SDK method | Boilerplate without decoupling | Group by capability |
| Skipping sandbox contract tests | Unverified provider assumptions | Contract/integration tests |
| Upgrading SDK without checking retry defaults | Duplicated side effects | Pin versions + regressions |
| Wrapping tiny stable pure libraries | Overengineering | Pick abstractions with real value |

## 32. Practice exercises

**A.** An Application wrapper has 50 methods matching 50 email SDK endpoints. A Use Case uses only one method to send certificates. How should you improve it?

*Answer:* Define a narrow capability port for sending certificate notices; keep the SDK/technical wrapper inside the integration adapter.

**B.** A team renames `VendorEmailArgs` to `EmailInput` while keeping `template_id`, `headers`, and `endpoint`. Have they truly inverted dependencies?

*Answer:* Not really. Even without importing vendor types, it still mirrors SDK semantics. Redesign the input around the Use Case's needs.

**C.** The provider returns `queued` yet omits the message ID required by contract. What should the adapter do?

*Answer:* Raise a contract/invalid-response error; never fabricate a `receiptId` or pretend it succeeded.

**D.** A timeout occurs after an email send request goes out. Can we return a permanent failure and retry with a new ID?

*Answer:* No. The provider may already have accepted the command. Use `UNKNOWN`, reconciliation, or retry with the same idempotency key per verified contract.

**E.** There are 12 email types with 12 templates. Should we put a generic `send(templateId, variables)` in Domain?

*Hint:* Consider semantics and capability cohesion. Use task-specific ports and share the SDK/helpers inside adapters rather than pushing provider templates into Domain.

**F.** A mail-sending client only needs send permission, yet its API key has rights to delete contacts and export all recipients. Is that reasonable?

*Answer:* No, if the provider supports narrower scopes. Apply least privilege and protect secrets in infrastructure.

**G.** The outbox worker sends successfully yet dies before acking. Can duplicate emails occur?

*Answer:* Yes. An outbox typically gives at-least-once processing; idempotency, deduplication, and reconciliation keyed by event ID are required.

**H.** A pure string-processing library is used in one place in Domain, is stable, and does no I/O. Is creating a `StringGateway` mandatory?

*Answer:* No. Weigh the real decoupling benefit against boilerplate cost.

**I.** The provider adds a new status `deferred`. The adapter defaults it to `ACCEPTED`. Is that valid?

*Answer:* No. Check what the status means, deliberately update the translator and contract tests, and never fabricate success.

**J.** Use Case unit tests with a fake port all pass; is that enough to upgrade a major SDK version?

*Answer:* Not yet. Run adapter tests, sandbox contract tests, and inspect error, retry, and idempotency semantic changes.

**K.** A worker needs to know whether an email reached the mailbox, yet the port only returns `ACCEPTED`. Can we rename `ACCEPTED` to `DELIVERED`?

*Answer:* No. Add a status query or webhook capability to verify delivery and represent separate states.

**L.** Two SDKs both have a `send()` method. Does that prove the two providers are completely interchangeable?

*Answer:* No. Request schemas, timeouts, delivery guarantees, retries, quotas, and idempotency can differ. Adapters isolate differences; they do not invent guarantees.

**M.** An API key is passed from an HTTP request down into a Use Case to construct an SDK client. Which boundary is broken?

*Answer:* Credentials belong to infrastructure/configuration, never supplied arbitrarily by clients or passed as business input.

**N.** A generic SDK HTTP helper lives strictly inside infrastructure without leaking into Application. Is that an anti-pattern?

*Answer:* Not automatically. That can be sensible technical reuse as long as application ports stay aligned with real capabilities.

## 33. Code review checklist

- [ ] Can you name the capability the Use Case needs without mentioning SDKs or HTTP endpoints?
- [ ] Does the port belong to the consumer using Application-owned input/output types?
- [ ] Are Domain and Application free of provider SDK and external DTO imports?
- [ ] Does the interface avoid extra methods included solely because the SDK has them?
- [ ] Does the adapter parse runtime responses from `unknown` and reject unrecognized statuses?
- [ ] Do new enums/errors avoid defaulting to success or permanent rejection?
- [ ] Are accepted, delivered, rejected, and unknown outcomes clearly distinguished?
- [ ] Are retries/idempotency grounded in verified contracts rather than a random `requestId`?
- [ ] Do credentials, templates, endpoints, and technical timeouts live in outer configuration?
- [ ] Do verification URLs and tenant contexts come from trusted sources?
- [ ] Does the adapter avoid making authorization or certificate-issuance policy decisions?
- [ ] Are external side effects separated from DB transactions using an outbox where appropriate?
- [ ] Are raw Entities, ORM rows, and unnecessary personal data kept from being sent to providers?
- [ ] Are logs free of API keys, verification codes, and sensitive payloads?
- [ ] Do Use Case unit tests use fake ports without requiring network access?
- [ ] Do adapter tests cover mapping and abnormal failure states?
- [ ] Do contract/sandbox tests verify the real API and idempotency behavior?
- [ ] Do architecture rules block inward-violating imports alongside reviews for semantic leakage?
- [ ] Do SDK upgrades verify error classes, retry defaults, and response schemas?
- [ ] Are unnecessary wrappers avoided for small pure libraries?

## 34. Summary

**Wrapping third-party libraries by needed capabilities** turns a broad technological dependency into a small, stable, meaningful contract for the consumer:

- **Domain** protects invariants; knows nothing of SDKs or vendor-specific fields.
- **Application** defines capability ports such as `CertificateNoticeSender.queueIssuedCertificate()` and handles required outcomes.
- **Integration adapters** translate vendor requests, responses, statuses, and errors into inner contracts.
- **Composition root** holds credentials, client lifecycles, template config, HTTPS origins, timeouts, and wiring.
- **Never mirror an entire SDK** into an interface that still forces Application to know routes, headers, or vendor enums.
- **Never treat `queued` as `delivered`**, timeouts as business rejections, or `requestId` presence as automatic idempotency.
- **Outboxes, retries, and reconciliation** must be designed when external side effects need reliability.
- **Test by boundary:** fake ports for Use Cases, translator/adapter tests for mapping, sandbox contract tests for vendor assumptions, and architecture tests for the Dependency Rule.
- **Do not overengineer:** stable pure deterministic libraries or infrastructure-internal helpers may not need dedicated ports.

Before writing a wrapper, ask yourself: **"If we swap SDKs tomorrow, will the Use Case still express the exact same business capability? If the provider returns an ambiguous result, will the adapter preserve accurate meaning instead of letting SDK errors leak into the core?"** If yes, the abstraction genuinely isolates change rather than merely renaming an SDK.
