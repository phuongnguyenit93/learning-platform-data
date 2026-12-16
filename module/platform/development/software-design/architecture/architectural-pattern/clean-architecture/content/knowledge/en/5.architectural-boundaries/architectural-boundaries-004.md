# Keeping Contracts Small, Meaningful, and Free from Mirroring Entire Provider APIs

## 1. Why Good Boundaries Start from Business Needs

A learning platform needs to issue PDF certificates when learners complete a course. After generating the certificate content, the system stores the file in an object storage service. The provider's SDK offers dozens of operations: create bucket, upload file, list objects, copy, modify ACLs, configure lifecycle rules, generate temporary download URLs, and manage versions.

Yet the **Issue Certificate** use case actually needs to know only one thing: *"Save the generated certificate and return an identifier so the system can reference it."*

If the application declares an interface containing every SDK operation, inner policies become exposed to details that belong strictly to infrastructure. When changing providers, switching protocols, or adding security controls, technical decisions will propagate back into the use case.

In Clean Architecture, **boundaries** isolate policy from external mechanisms. A port lives on the side needing the capability, while an adapter implements the contract using concrete technology. A good contract is **small around current needs**, **expressed in business language**, and **explicit about outcomes, errors, and key guarantees**. It is not a copy of the provider's interface.

> **Key takeaway:** Ask "What outcome must the use case achieve?" before asking "What methods does the SDK provide?" An interface that merely renames SDK methods while keeping the SDK's data types, statuses, and behaviors rarely creates a valuable architectural boundary.

## 2. Distinguishing External APIs from Inner Contracts

A **provider API** is designed to serve many customers and diverse use cases. It tends to expose:

- **Technical resources:** buckets, object keys, storage classes, regions, request tokens.
- **Protocols and mechanics:** HTTP statuses, pagination tokens, callbacks, multipart uploads, retry headers.
- **General capabilities:** upload, download, copy, list, delete, set metadata, update permissions.
- **Provider-specific return models:** SDK request/response types, exceptions, or enums.

An **application boundary contract** answers a different question: *which capability does the business logic ask for, what data truly needs to cross the boundary, and what outcome is meaningful to the use case?*

| Perspective | Storage provider API | Certificate issuance application port |
| --- | --- | --- |
| Verbs | `putObject`, `getObject`, `listObjects` | `saveIssuedCertificate` |
| Concepts | Bucket, key, blob, ACL, region | Issued certificate, certificate identifier |
| Inputs | Request containing SDK parameters | Certificate ID and PDF content |
| Outputs | ETag, version ID, provider response | Stable reference understood by application |
| Errors | HTTP 429/503, SDK exceptions, network timeout | Storage failure handleable in use case semantics |
| Owner | Provider or peripheral adapter | Application layer, where the storage need originates |

Inner contracts must still reflect system realities. For instance, if business rules require certificate download links to expire after 10 minutes, that may be a distinct capability with business meaning. But if the use case does not manage bucket lifecycles, the certificate storage port should not include `createBucket` merely because the SDK supports it.

### 2.1. The Dependency Rule Determines Who Owns the Contract

```mermaid
flowchart LR
    WEB["HTTP Controller"] --> UC["IssueCertificate<br/>Application Use Case"]
    STORE["ObjectStoreCertificateArchive<br/>Outbound Adapter"] --> PORT["CertificateArchive<br/>Application Port"]
    UC --> PORT
    UC --> POLICY["Certificate Policy<br/>Domain"]
    BOOT["Composition Root"] --> WEB
    BOOT --> UC
    BOOT --> STORE
```

The diagram shows **source-code dependencies**. The port is a concept defined by application, and the outer adapter imports that port. At runtime, the use case calls the adapter through the port; these two directions do not need to match.

What deserves checking is not the number of folders or layers: **does application still import the SDK, ORM, or HTTP framework?** If so, the boundary may be breached despite having interfaces.

## 3. A Wrong Kind of Abstraction: Copying the Entire SDK

Consider the following mock interface. `Vendor...` types simply represent data from an imaginary provider:

```ts
// application/storage-gateway.ts — DESIGN NEEDS REVIEW
interface StorageGateway {
  createBucket(name: string): Promise<void>;
  putObject(request: VendorPutObjectRequest): Promise<VendorPutObjectResponse>;
  getObject(request: VendorGetObjectRequest): Promise<VendorGetObjectResponse>;
  listObjects(request: VendorListObjectsRequest): Promise<VendorObjectList>;
  copyObject(request: VendorCopyObjectRequest): Promise<void>;
  deleteObject(request: VendorDeleteObjectRequest): Promise<void>;
  updateObjectAcl(request: VendorAclRequest): Promise<void>;
  createPresignedUrl(request: VendorSignedUrlRequest): Promise<string>;
}
```

This interface has three problems.

**First, the contract is too broad.** `IssueCertificate` only needs to save a file, yet sees an interface packed with unrelated operations. When the vendor expands the API or a team edits an administrative operation, a contract depended upon by every use case can be disrupted.

**Second, the language does not belong to the use case.** An issued certificate is represented through buckets, object keys, and SDK-specific requests. This forces the use case to know path conventions, content types, and protocol error handling.

**Third, the interface does not truly invert dependencies.** If `VendorPutObjectRequest` and `VendorPutObjectResponse` are imported from the provider's library, application still depends on that library through method signatures. Changing a concrete class into an interface does not remove this coupling.

### 3.1. A "Wrapper" Can Be Another Name for the Same Dependency

Renaming alone is not enough:

```ts
// Still brings infrastructure details into policy:
interface ICloudStorage {
  upload(bucket: string, key: string, bytes: Uint8Array): Promise<string>;
}

class IssueCertificate {
  constructor(private readonly storage: ICloudStorage) {}

  async save(pdf: Uint8Array): Promise<string> {
    return this.storage.upload("learning-prod", "certificates/latest.pdf", pdf);
  }
}
```

The signature no longer contains SDK types directly, yet the use case still knows the bucket name and storage path. Changing providers or changing storage key organization forces application edits. The contract above mirrors an upload operation rather than expressing the behavior **save an issued certificate**.

The solution is not hiding everything behind an interface named "Manager." We must define business semantics and ownership of data crossing the boundary.

## 4. Designing a Small Port Around What the Use Case Asks For

Assume a certificate ID has been established, the PDF content is generated, and the use case needs to persist that content. Application can define:

```ts
// application/ports/certificate-archive.ts
export type IssuedCertificateDocument = Readonly<{
  certificateId: string;
  pdfBytes: Uint8Array;
}>;

export type CertificateArchiveReference = Readonly<{
  certificateId: string;
}>;

export interface CertificateArchive {
  saveIssuedCertificate(
    document: IssuedCertificateDocument
  ): Promise<CertificateArchiveReference>;
}
```

The contract speaks only of certificates and persistence results—no buckets, regions, storage classes, or ETags. Inside application, `certificateId` can be treated as a durable identifier; turning it into an object key, download path, or provider URI belongs to the adapter.

**Rationale for each choice:**

1. **Action naming:** `saveIssuedCertificate` states the purpose clearly, avoiding a generic gateway devoid of meaning.
2. **Minimal inputs:** the ID and PDF bytes are the data needed to save. If the adapter requires extra metadata, it can derive it from the ID or accept purposefully added business metadata.
3. **Stable outcome:** application receives a reference by ID, independent of temporary URLs, ETags, or provider-internal paths.
4. **Separated capabilities:** do not include `deleteObject` or `listObjects` when the use case does not require deleting or searching certificates.
5. **No technical policy attached:** bucket config, timeouts, credentials, and SDK clients stay in the outer layer.

The example shows only the data needed for saving. In a real system, generating unique IDs, validating PDF format, controlling size limits, verifying authorization, and persisting issuance history must be designed per specific requirements.

### 4.1. Small Does Not Mean Underspecified Semantics

A single-method port that omits success criteria, error handling, or repeatability can still cause hidden coupling. For `saveIssuedCertificate`, the team must agree on:

- When the method completes, at what durability level has the storage system accepted the certificate?
- If called multiple times with the same `certificateId`, does it overwrite, return the prior result, or report a conflict?
- If saved successfully but the response is lost, is retrying safe?
- If saving fails, can the use case distinguish transient errors from permanent errors?
- Who owns deletion or retention rules and access policies for certificates?

These commitments are part of the **contract**, even when the signature has few parameters. Avoid an ambiguous `Promise<void>` if the business logic needs to determine save outcomes or handle duplicates.

### 4.2. Do Not Rush to Create a "One-Size-Fits-All" Contract

If certificate issuance and assignment attachment uploads use the same provider, there is no need to force them onto a shared `FileStorageGateway` carrying every feature. A `CertificateArchive` port and a `SubmissionAttachmentStore` port can have different semantics, retention, and access permissions, even if both adapters call the same underlying SDK.

This applies the **Interface Segregation Principle** around actual consumer groups: a consumer need not depend on operations it does not use.

## 5. Adapters Translate Semantics, Not Just Method Calls

The outer adapter implements the port and uses the vendor library. The example simulates a client with a `putObject` operation; this name and type are declared at the adapter level so readers do not need a specific SDK installed.

```ts
// adapters/object-store-certificate-archive.ts
import {
  type CertificateArchive,
  type IssuedCertificateDocument,
  type CertificateArchiveReference
} from "../application/ports/certificate-archive";

// Simulates an SDK-edge contract, not part of application.
type ObjectStoreClient = {
  putObject(input: {
    container: string;
    objectKey: string;
    body: Uint8Array;
    contentType: string;
  }): Promise<void>;
};

export class ObjectStoreCertificateArchive implements CertificateArchive {
  constructor(
    private readonly client: ObjectStoreClient,
    private readonly container: string
  ) {}

  async saveIssuedCertificate(
    document: IssuedCertificateDocument
  ): Promise<CertificateArchiveReference> {
    // Example accepts only normalized IDs to build safe keys.
    if (!/^[A-Za-z0-9_-]+$/.test(document.certificateId)) {
      throw new Error("Invalid certificate ID");
    }
    if (document.pdfBytes.byteLength === 0) {
      throw new Error("Empty certificate PDF");
    }

    const key = "issued-certificates/" + document.certificateId + ".pdf";
    await this.client.putObject({
      container: this.container,
      objectKey: key,
      body: document.pdfBytes,
      contentType: "application/pdf"
    });

    return { certificateId: document.certificateId };
  }
}
```

In the adapter, `certificateId` is mapped to a storage key, the content type is chosen, and the container comes from configuration. If the SDK or key naming rule changes later, application needs no edits as long as contract semantics hold.

The snippet assumes the client completes `putObject` only after upload succeeds per client guarantees. It **does not yet implement** overwrite protection, timeout handling, retries, encryption, or error mapping. Those must be added once storage/reliability rules are specified. In particular, deriving keys from IDs does not automatically ensure idempotency if the provider allows overwriting content.

### 5.1. Composition Root Keeps Wiring at the Edge

```ts
// bootstrap/main.ts — wiring illustration
const archive = new ObjectStoreCertificateArchive(
  storageSdkClient,
  storageConfig.certificateContainer
);

const issueCertificate = new IssueCertificate(
  completionReader,
  pdfRenderer,
  archive
);
```

`storageSdkClient`, `storageConfig`, `completionReader`, and `pdfRenderer` are created by the actual application during bootstrap; they are not imported into policies. The use case knows only the ports. The composition root is allowed to depend on both application and concrete adapters to assemble a runnable system.

## 6. How Does a Use Case Consume Business Contracts?

Suppose the issuance workflow is: verify the learner completed the course, render a PDF, and archive the certificate. An application use case can depend on three clear capabilities without depending on any of their SDKs:

```ts
// application/issue-certificate.ts
import {
  type CertificateArchive,
  type CertificateArchiveReference
} from "./ports/certificate-archive";

export interface CompletionReader {
  isCourseCompleted(
    learnerId: string,
    courseId: string
  ): Promise<boolean>;
}

export interface CertificatePdfRenderer {
  renderCertificate(input: {
    certificateId: string;
    learnerId: string;
    courseId: string;
  }): Promise<Uint8Array>;
}

export type IssueCertificateInput = Readonly<{
  certificateId: string;
  learnerId: string;
  courseId: string;
}>;

export type IssueCertificateResult =
  | Readonly<{ status: "INELIGIBLE" }>
  | Readonly<{
      status: "ISSUED";
      archive: CertificateArchiveReference;
    }>;

export class IssueCertificate {
  constructor(
    private readonly progress: CompletionReader,
    private readonly renderer: CertificatePdfRenderer,
    private readonly archive: CertificateArchive
  ) {}

  async execute(input: IssueCertificateInput): Promise<IssueCertificateResult> {
    const completed = await this.progress.isCourseCompleted(
      input.learnerId,
      input.courseId
    );
    if (!completed) {
      return { status: "INELIGIBLE" };
    }

    const pdfBytes = await this.renderer.renderCertificate(input);
    const reference = await this.archive.saveIssuedCertificate({
      certificateId: input.certificateId,
      pdfBytes
    });
    return { status: "ISSUED", archive: reference };
  }
}
```

The use case coordinates three steps: read completion status, render the certificate, and save the result. It does not need to know database names, PDF library rendering details, or SDK upload methods. The `CertificateArchive` port protects a real infrastructure boundary.

The example above is intentionally simplified to focus on contracts. A production issuance system also needs to determine **who is authorized to issue certificates**, reliable `certificateId` generation, course completion rules, duplicate issuance prevention, durability of issuance records, and recovery if the PDF uploads while the issuance record fails to update. Where data can change concurrently, the use case and persistence adapter must enforce appropriate consistency mechanisms.

### 6.1. Testing the Use Case via Fake Ports

```ts
// application/issue-certificate.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  IssueCertificate,
  type CompletionReader,
  type CertificatePdfRenderer
} from "./issue-certificate";
import {
  type CertificateArchive,
  type IssuedCertificateDocument
} from "./ports/certificate-archive";

test("only saves certificate when learner has completed the course", async () => {
  const progress: CompletionReader = {
    isCourseCompleted: async () => true
  };
  const bytes = new Uint8Array([37, 80, 68, 70]); // mock content bytes
  const renderer: CertificatePdfRenderer = {
    renderCertificate: async () => bytes
  };

  let saved: IssuedCertificateDocument | undefined;
  const archive: CertificateArchive = {
    saveIssuedCertificate: async (document) => {
      saved = document;
      return { certificateId: document.certificateId };
    }
  };

  const useCase = new IssueCertificate(progress, renderer, archive);
  const result = await useCase.execute({
    learnerId: "learner-7",
    courseId: "clean-architecture",
    certificateId: "cert-101"
  });

  assert.deepEqual(result, {
    status: "ISSUED",
    archive: { certificateId: "cert-101" }
  });
  assert.equal(saved?.certificateId, "cert-101");
  assert.equal(saved?.pdfBytes, bytes);
});

test("learner who has not completed does not generate or save PDF", async () => {
  const progress: CompletionReader = {
    isCourseCompleted: async () => false
  };
  let rendererCalled = false;
  let archiveCalled = false;
  const renderer: CertificatePdfRenderer = {
    renderCertificate: async () => {
      rendererCalled = true;
      return new Uint8Array([1]);
    }
  };
  const archive: CertificateArchive = {
    saveIssuedCertificate: async () => {
      archiveCalled = true;
      return { certificateId: "unexpected" };
    }
  };

  const result = await new IssueCertificate(
    progress,
    renderer,
    archive
  ).execute({
    learnerId: "learner-7",
    courseId: "clean-architecture",
    certificateId: "cert-102"
  });

  assert.deepEqual(result, { status: "INELIGIBLE" });
  assert.equal(rendererCalled, false);
  assert.equal(archiveCalled, false);
});
```

Both tests verify orchestration and the behaviors application actually needs. Fake ports here serve policy testing independently of cloud storage and PDF SDKs. To verify the real adapter works, test object key creation, content type, credential authentication, upload status, errors, and provider permissions separately.

The byte array in the test is only mock data to test call flow, not a complete PDF file. Testing PDF quality belongs to the document rendering adapter.

## 7. Contracts Should Be Small in Methods, Data, and Semantics

Do not judge a port's smallness merely by counting lines or functions. Three aspects should be examined:

### 7.1. Behavioral Surface

Each method needs a real usage scenario. If the use case only needs to **save a certificate**, do not simultaneously add methods to create buckets, change permissions, delete all records, paginate listings, and generate temporary URLs. When a certificate download use case arrives later, a separate port such as `CertificateContentReader` or `CertificateAccessLinkIssuer` can be added if business rules require it.

However, there is no need to go to extremes and create a single-method interface for every internal call. Multiple behaviors serving one subject, sharing a change lifecycle, and sharing the same consumer group can stay in one cohesive port.

### 7.2. Data Surface

A method with a single `VendorUploadRequest` parameter can still expose dozens of technical options. Conversely, a contract with a few clearly named business fields is usually easier to test and maintain.

Avoid passing `HttpRequest`, ORM entities, SDK responses, or schemaless JSON blobs directly across boundaries. Place type translation in adapters. If provider data contains many fields while the use case only needs `transactionId` and `status`, return exactly those two meaningful concepts with a normalized status.

### 7.3. Commitment Surface

Validity windows, timeouts, distinguishing success from uncertainty, command repeatability, event ordering, permissions, and error conditions can all create coupling. An interface with minimal parameters that forces application to "implicitly know" it must call `initialize`, wait several seconds, and interpret provider error codes is still a poor contract.

**A small interface must be specified precisely enough for adapter and use case to agree on behavior.** Reducing method count at the expense of clarity is not an architectural optimization.

## 8. Translating Data and Errors to Prevent Provider Semantic Leakage

A useful outbound adapter usually does more than forward a method call:

| External detail | Translation in adapter | What application sees |
| --- | --- | --- |
| HTTP status codes 429/503 | Interpret transient error category | Neutral business/technical transient error |
| SDK returns object key and ETag | Bind to stable certificate ID | `CertificateArchiveReference` |
| Monetary amount in cents | Convert to agreed currency unit and check rounding | `Money` or integer in internal units |
| Provider reports `paid`, `pending`, `failed` | Map supported statuses | Payment outcome in business model |
| Vendor returns timezone-dependent timestamp strings | Parse and normalize point in time | Consistent application time type |
| Provider uses page tokens | Manage pagination if genuinely needed | Query/page per business query contract |

This is often called an **anti-corruption layer**: interpretations, data types, and quirks of the external system stay on the adapter side.

### 8.1. Do Not Swallow Important Errors

Turning every SDK error into `false` or `null` leaves the use case unable to distinguish *missing data*, *permission denied*, and *provider outage*. That loses essential business information.

A contract can specify cases such as:

```ts
// application/ports/archive-errors.ts
export class ArchiveTemporarilyUnavailableError extends Error {
  constructor() {
    super("Certificate archive temporarily unavailable");
  }
}

export class ArchiveConflictError extends Error {
  constructor() {
    super("Certificate already exists with incompatible content");
  }
}
```

The adapter can translate specific vendor errors into these neutral errors, preserving the cause or provider details in controlled logs/telemetry. The use case decides whether to retry, enqueue for later, or return an unknown state per application policy. Avoid propagating raw `VendorHttpException` straight to domain.

**Distinguish transient errors from definitive failures:** a timeout can occur after the provider already saved the object. Retrying without an appropriate idempotency mechanism may create duplicates or overwrites. This case must be explicitly addressed in the contract; it cannot be handled safely by simply catching and retrying.

### 8.2. Business Conditions Can Exceed a Provider's Native Guarantees

Suppose business rules require "each certificate is issued once; duplicate calls with the same ID must return the same outcome." If the storage service allows overwriting by key, a plain `putObject` call does not guarantee that promise.

An appropriate mechanism is needed: conditional writes, locks/transactions in an authoritative data store, tracking via unique IDs, or coordinating a consistent workflow. If it cannot be guaranteed, modify the contract or workflow. **A port does not magically create atomicity or exactly-once semantics.**

If document download permissions must be granted, the certificate download contract must also state access permissions and expiry. Vendor temporary URLs should not become the certificate's durable identity in domain.

## 9. Second Example: Payment Gateways Need Purpose-Expressing Contracts

A payment SDK may support creating payment intents, capture, void, refund, transaction lookup, customer management, and dozens of other options. A course-fee collection use case may only need to **request charging an amount with a defined idempotency key**.

**Example mirroring the provider API:**

```ts
interface PaymentSdkFacade {
  createPaymentIntent(options: ProviderPaymentIntentOptions):
    Promise<ProviderPaymentIntent>;
  capturePayment(intentId: string): Promise<ProviderCaptureResponse>;
  createRefund(request: ProviderRefundOptions): Promise<ProviderRefundResponse>;
}
```

The contract above forces the use case to understand `payment intent` and the provider's specific operation lifecycle. If the business genuinely requires multi-step payment authentication, an intent model might be the right concept; however, do not inject it into every use case simply because the SDK uses that term.

**Example port in application language when the need is simply requesting a charge:**

```ts
// application/ports/course-payment.ts
export type ChargeCourseFeeRequest = Readonly<{
  enrollmentId: string;
  amountVnd: number;
  idempotencyKey: string;
}>;

export type ChargeCourseFeeResult =
  | Readonly<{ outcome: "SUCCEEDED"; transactionId: string }>
  | Readonly<{ outcome: "REQUIRES_ACTION"; actionReference: string }>
  | Readonly<{ outcome: "DECLINED"; reason: "PAYMENT_REJECTED" }>;

export interface CourseFeeCharger {
  chargeCourseFee(
    request: ChargeCourseFeeRequest
  ): Promise<ChargeCourseFeeResult>;
}
```

Here `amountVnd` is the amount in the application-defined unit; the adapter is responsible for converting to the provider's unit and controlling rounding errors. `idempotencyKey` has clear business/operational meaning: preventing duplicate processing of one fee charge request. The `REQUIRES_ACTION` status acknowledges that some payment methods require a follow-up verification step.

This example is directional: in a real product, you must clarify who generates the idempotency key, amount validity, `PENDING` or indeterminate timeout states, webhook verification, refund permissions, and consistency between ledger and payment gateway. If the real payment flow requires separating **authorize/capture/refund**, model corresponding capabilities with clear semantics instead of forcing the whole flow into one `chargeCourseFee` function.

**Lesson:** an interface need not mirror the SDK, yet must not hide states that the business logic has to handle. Compactness must accompany honesty about workflow behavior.

## 10. When Should You Not Force a Port to Be "Too Small"?

A broader contract is reasonable in several cases:

1. **The application itself is a cloud resource manager.** If the actual business is creating buckets, granting permissions, and listing objects, those operations are no longer implementation details to hide; users need to see them. A contract closer to cloud resources may fit, as long as the domain model does not accidentally depend on a specific SDK.
2. **A group of behaviors forms an inseparable workflow.** For example, a payment gateway supporting authorize/capture/void within a unified workflow. Keeping them in one cohesive port avoids scattering into countless tiny interfaces.
3. **Non-functional requirements are core to correctness.** Retention, encryption, audit, or durability rules may need representation in contracts or application-owned configuration policies when they directly affect correctness.
4. **Multiple consumers share one stable capability.** A dedicated library with a moderately broad contract can be maintainable if it already has real clients, versioning, and clear ownership.

At the same time, avoid the opposite extreme: designing hyper-specialized ports for every tiny I/O call so the use case must orchestrate a chain of vendor-specific technical steps. If that logic only describes how to perform multipart upload, it belongs to the adapter, not application.

## 11. Process for Designing a Practical Boundary

### Step 1. Write the Need Statement Without SDK Names

Example: "The system stores issued certificates and provides a durable identifier." If you cannot describe the need without saying "call `putObject`," clarify the business goal before writing an interface.

### Step 2. Identify Who Owns the Semantics

Which use case needs this operation? Which data does application/domain own? Which policy must remain true even if the provider changes? Place the port in the module owning that need. The adapter implements the need; it does not define the system's business policy.

### Step 3. Separate Passed Data from Technical Configuration

What crosses the port: certificate ID, PDF bytes, policy-specific storage rules. What usually belongs in adapter configuration: container, region, credentials, endpoint, SDK client, encoding, and technical object naming. If application genuinely decides retention or security level, express that decision via business concepts rather than defaulting to vendor enums.

### Step 4. Define Outcomes and Failure Scenarios

Agree on what success means, whether references are durable, which errors are handleable, and which states are indeterminate. Pay special attention to repeatability and the case where a command took effect while the response was lost.

### Step 5. Write a Fake Port to Test the Use Case

A simple fake immediately reveals if the port demands too much data or auxiliary steps. If testing "save certificate" requires mocking `listBuckets`, `createMultipartUpload`, and `setAcl`, application likely knows too much about the SDK.

### Step 6. Implement the Adapter and Verify Mapping

The adapter handles input/output conversion, calling the SDK, normalizing errors, managing encoding, resources, and timeouts. Write integration/contract tests at the boundary to check assumptions that fakes cannot prove.

### Step 7. Test Against a Hypothetical Provider Swap

Try replacing an object storage API with another service. Should all edits remain confined to the adapter, bootstrap configuration, and integration tests? If domain/use case must change due to `VendorRequestOptions`, `S3Key`, or vendor error codes, the port is leaking external details.

You do not need to actually support every future provider to validate your design. The goal is to keep **existing external dependencies** out of policies, not to build factories/strategies for myriad nonexistent scenarios.

## 12. Common Antipatterns in Clean Architecture

| Sign | Consequence | Fix |
| --- | --- | --- |
| Port directly inherits an SDK interface | Use case couples to SDK version and types | Define application-side contract in business language |
| Port has dozens of unused CRUD/administration methods | Wide coupling, hard to test and maintain compatibility | Split by capability/cohesion and actual consumers |
| Returning object key or temporary URL as business identifier | Coupled to storage layout and URL expiration | Return stable reference; generate download URLs via a separate capability if needed |
| Adapter forwards arguments without translating types or errors | Provider leakage, valueless abstraction | Map inputs/outputs/errors at the boundary |
| Every SDK error becomes `null` | Use case cannot tell missing data from system outages | Define meaningful outcomes/errors and classify accurately |
| Automatically retrying every side-effecting operation | Risk of double charges or overwriting data | Define idempotency, timeouts, and reconciliation mechanisms |
| Grouping all integrations into `ExternalService` | Destroys cohesion, creates huge shared dependency | Design ports around specific behaviors of each use case |
| Creating a new interface for every pure function | Adds code without inverting any dependency | Call domain/policy functions directly where suitable |
| Using a provider's API as the contract between business modules | Vendor swap forces simultaneous edits across modules | Business-oriented public API; map inside the adapter-owning module |

One commonly overlooked issue: **operational coupling**. Even when source code imports no SDK, a use case can still depend on the provider's latency, quotas, delayed events, or rate limits. Contracts should describe conditions the business logic must know about; adapters and infrastructure handle monitoring technical metrics. When choosing deployment boundaries, also consider latency, retries, consistency, and partial failures.

## 13. Practice Exercise: Fixing a Notification Port

The learning system sends notifications when a learner completes a course. The team currently uses an imaginary email port with these methods:

```ts
interface VendorMessagingClient {
  createSenderDomain(domain: string): Promise<void>;
  addRecipientToList(listId: string, email: string): Promise<void>;
  sendEmail(request: VendorEmailRequest): Promise<VendorEmailResponse>;
  queryDeliveryEvents(messageId: string): Promise<VendorDeliveryEvent[]>;
  updateTemplate(templateId: string, html: string): Promise<void>;
}
```

The current use case only needs to **send a course-completion notification via email**. There is no business requirement here to manage templates, sender domains, or recipient lists.

**Tasks:**

1. Write an application port containing at most the behaviors truly required by the notification use case.
2. Choose inputs in business language: learner ID, course ID, recipient email, or other necessary data. Explain what data should stay outside the port.
3. Design the return outcome to distinguish **accepted for delivery** from **arrived in inbox**. Do not equate these two states.
4. Identify where template mapping, message IDs, rate-limit errors, and retries belong.
5. Describe one use case test using a fake sender and one adapter integration test.

### Solution Hint

A minimal port can express the **request to send a notification**:

```ts
export type CourseCompletionNotice = Readonly<{
  learnerId: string;
  courseId: string;
  recipientEmail: string;
  notificationId: string;
}>;

export type SubmissionReceipt = Readonly<{
  notificationId: string;
  status: "ACCEPTED";
}>;

export interface CourseCompletionNotifier {
  submitCourseCompletionNotice(
    notice: CourseCompletionNotice
  ): Promise<SubmissionReceipt>;
}
```

`notificationId` is an application-level identifier useful for correlation/retries if supported by the contract and adapter. `ACCEPTED` only means the sending service accepted the job per its commitment; **it does not prove the recipient received or read the email**. If the product needs delivery tracking, that is an additional capability: delivery events can be received through a separate adapter and mapped into business state.

The email adapter implements `CourseCompletionNotifier`; it picks the corresponding template, builds the provider request, maps receipts/errors, and handles sender config. The use case can be tested with a fake sender to verify it only sends after course completion. Adapter integration tests verify templates/mapping, credentials, provider errors, and especially asynchronous statuses if the provider returns them.

If you must ensure no duplicate emails are sent on retries, design an idempotency mechanism or outbox/notification record with clear ownership. Merely adding a `notificationId` field does not automatically guarantee once-only delivery.

## 14. Boundary Contract Review Checklist

Before accepting a new port, check:

1. **Usage scenario:** Can I state the goal without using SDK/HTTP/SQL names?
2. **Owner:** Does the interface belong to the side genuinely needing the capability, or was it pulled in from infrastructure?
3. **Behavioral surface:** Does every method have a real consumer and the same reason to change?
4. **Data:** Does it expose vendor DTOs, database rows, buckets, object keys, error codes, or HTTP requests?
5. **Outcomes:** Do return values express business results rather than copying raw provider responses?
6. **Commitments:** Are success, errors, timeouts, retries, idempotency, and consistency clear enough for the use case?
7. **Testability:** Can a concise fake port be written to test policies/use cases without initializing SDKs?
8. **Modifiability:** If the provider changes while business logic stays unchanged, must domain/application be edited?
9. **Cohesion:** Do the operations belong to one capability, or are unrelated external features bundled into one large gateway?
10. **Cost:** Does the port genuinely isolate dependencies or clarify a contract, or does it just add a pass-through layer?

There is no rule saying "at most one method per interface." The goal is to eliminate **unnecessary** knowledge and commitments from inner layers while retaining all conditions **genuinely required** for business correctness.

## 15. Summary

In Clean Architecture, a boundary is where policies specify required capabilities and adapters take responsibility for implementing them with concrete technology. A good port is designed from the use case outward, uses business language, has small inputs/outputs, and states explicit commitments. It does not copy the entire API of a database, cloud storage service, payment gateway, or email provider.

A contract that is **too broad** forces application to depend on unneeded capabilities and data types. A contract that is **too vague** hides critical errors, statuses, and side effects. Both make the system harder to change. Useful design lies in the middle: expose **only what the use case needs to know to decide accurately**, while protocol, SDK, and implementation details remain inside adapters and the composition root.

When reviewing a port, ask yourself: **"If the provider changes tomorrow while business logic stays the same, will I have to modify policy code?"** If the answer is yes because of technical details like request types, buckets, status codes, or SDK exceptions, that is a sign to revisit the boundary contract.
