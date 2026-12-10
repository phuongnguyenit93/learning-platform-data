# Giữ hợp đồng nhỏ, có ý nghĩa và không phản chiếu toàn bộ API của nhà cung cấp

## 1. Vì sao ranh giới tốt bắt đầu từ nhu cầu nghiệp vụ?

Một nền tảng học tập cần phát hành chứng chỉ PDF khi học viên hoàn tất khóa học. Sau khi tạo nội dung chứng chỉ, hệ thống lưu tệp vào dịch vụ lưu trữ đối tượng. Nhà cung cấp có SDK với hàng chục thao tác: tạo bucket, tải tệp, liệt kê đối tượng, sao chép, sửa ACL, thiết lập lifecycle, tạo đường dẫn tải tạm thời và quản lý phiên bản.

Nhưng use case **Phát hành chứng chỉ** thực tế chỉ cần biết một điều: *“Hãy lưu chứng chỉ đã tạo và trả về định danh để hệ thống có thể tham chiếu đến chứng chỉ đó.”*

Nếu application khai báo interface có đủ mọi thao tác của SDK, các chính sách bên trong sẽ phải hiểu nhiều chi tiết vốn chỉ thuộc về hạ tầng. Khi đổi nhà cung cấp, đổi giao thức hoặc thêm khả năng bảo mật, những quyết định kỹ thuật sẽ lan ngược vào use case.

Trong Clean Architecture, **boundary** giúp cô lập chính sách khỏi cơ chế bên ngoài. Port được đặt ở phía cần năng lực, còn adapter hiện thực hợp đồng bằng công nghệ cụ thể. Hợp đồng tốt là hợp đồng **nhỏ theo nhu cầu hiện tại**, **diễn đạt bằng ngôn ngữ nghiệp vụ** và **xác định rõ kết quả, lỗi và các cam kết quan trọng**. Nó không phải bản sao của giao diện nhà cung cấp.

> **Thông điệp chính:** Hãy hỏi “Use case cần đạt kết quả gì?” trước khi hỏi “SDK có những phương thức nào?” Một interface chỉ đổi tên phương thức của SDK mà vẫn mang nguyên kiểu dữ liệu, trạng thái và hành vi của SDK chưa chắc tạo ra ranh giới kiến trúc có giá trị.

## 2. Phân biệt API bên ngoài với hợp đồng bên trong

Một **API nhà cung cấp** được thiết kế để phục vụ nhiều khách hàng và nhiều tình huống sử dụng. Nó có xu hướng thể hiện:

- **Tài nguyên kỹ thuật:** bucket, object key, storage class, region, request token.
- **Giao thức và cơ chế:** HTTP status, pagination token, callback, multipart upload, retry header.
- **Khả năng tổng quát:** upload, download, copy, list, delete, set metadata, update permissions.
- **Mô hình trả về riêng:** kiểu request/response, exception hoặc enum của SDK.

Một **hợp đồng ở ranh giới ứng dụng** trả lời câu hỏi khác: *nghiệp vụ đang yêu cầu năng lực nào, dữ liệu nào thực sự cần truyền qua ranh giới và kết quả nào có ý nghĩa với use case?*

| Góc nhìn | API nhà cung cấp lưu trữ | Port ứng dụng phát hành chứng chỉ |
| --- | --- | --- |
| Động từ | `putObject`, `getObject`, `listObjects` | `saveIssuedCertificate` |
| Đối tượng | Bucket, key, blob, ACL, region | Chứng chỉ đã phát hành, định danh chứng chỉ |
| Đầu vào | Request chứa tham số theo SDK | ID chứng chỉ và nội dung PDF |
| Đầu ra | ETag, version ID, provider response | Tham chiếu ổn định mà application hiểu |
| Lỗi | HTTP 429/503, SDK exception, network timeout | Lỗi lưu trữ có thể xử lý theo ngữ nghĩa use case |
| Chủ sở hữu | Nhà cung cấp hoặc adapter ngoại vi | Tầng application, nơi có nhu cầu lưu chứng chỉ |

Hợp đồng bên trong vẫn cần phản ánh sự thật của hệ thống. Ví dụ, nếu nghiệp vụ yêu cầu liên kết tải chứng chỉ hết hạn sau 10 phút, đó có thể là một năng lực riêng, có ý nghĩa nghiệp vụ. Nhưng nếu use case không cần quản lý lifecycle của bucket, port lưu chứng chỉ không nên đưa `createBucket` vào chỉ vì SDK hỗ trợ.

### 2.1. Quy tắc phụ thuộc quyết định ai sở hữu hợp đồng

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

Sơ đồ mô tả **phụ thuộc ở mức mã nguồn**. Port là khái niệm do application định nghĩa, và adapter bên ngoài import port đó. Trong lúc chạy, use case gọi adapter qua port; hai hướng này không cần trùng nhau.

Điều đáng kiểm tra không phải số thư mục hay số lớp: **application có còn import SDK, ORM hoặc HTTP framework không?** Nếu còn, boundary có thể đang bị xuyên thủng dù đã có interface.

## 3. Một kiểu trừu tượng hóa sai: sao chép toàn bộ SDK

Hãy xem interface giả lập sau. Những kiểu `Vendor...` chỉ đại diện dữ liệu của một nhà cung cấp tưởng tượng:

```ts
// application/storage-gateway.ts — THIẾT KẾ CẦN XEM LẠI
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

Interface này có ba vấn đề.

**Thứ nhất, hợp đồng quá rộng.** `IssueCertificate` chỉ cần lưu tệp nhưng phải biết một interface chứa nhiều thao tác không liên quan. Khi nhà cung cấp mở rộng API hoặc khi nhóm sửa một thao tác quản trị, hợp đồng mà mọi use case phụ thuộc vào có thể bị ảnh hưởng.

**Thứ hai, ngôn ngữ không thuộc về use case.** Chứng chỉ đã phát hành bị biểu diễn bằng bucket, object key và request riêng của SDK. Điều này khiến use case phải tự biết cách đặt đường dẫn, chọn content type và xử lý lỗi giao thức.

**Thứ ba, interface chưa thật sự đảo chiều phụ thuộc.** Nếu các kiểu `VendorPutObjectRequest` và `VendorPutObjectResponse` được import từ thư viện nhà cung cấp, application vẫn phụ thuộc vào thư viện đó qua chữ ký hàm. Việc đổi class concrete thành interface không loại bỏ coupling này.

### 3.1. “Wrapper” có thể là tên khác cho cùng một sự phụ thuộc

Một cách sửa chưa đủ là đổi tên:

```ts
// Vẫn đưa chi tiết hạ tầng vào chính sách:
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

Chữ ký không trực tiếp chứa kiểu của SDK, nhưng use case vẫn biết tên bucket và đường dẫn lưu trữ. Thay nhà cung cấp hoặc thay tổ chức khóa lưu trữ sẽ kéo theo sửa application. Hợp đồng trên phản chiếu hoạt động upload nhiều hơn là diễn đạt hành vi **lưu chứng chỉ đã phát hành**.

Giải pháp không phải giấu tất cả dưới một interface tên “Manager”. Cần xác định ngữ nghĩa nghiệp vụ và quyền sở hữu dữ liệu đi qua boundary.

## 4. Thiết kế port nhỏ theo lời yêu cầu của use case

Giả định có một ID chứng chỉ đã được xác lập, nội dung PDF đã tạo xong và use case cần lưu nội dung này. Application có thể định nghĩa:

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

Hợp đồng chỉ nói tới chứng chỉ và kết quả lưu, không có bucket, region, storage class hoặc ETag. Bên trong application có thể xem `certificateId` là định danh bền vững; việc biến nó thành object key, đường dẫn tải hay URI nhà cung cấp thuộc về adapter.

**Giải thích từng lựa chọn:**

1. **Tên hành vi:** `saveIssuedCertificate` nói rõ mục đích, giúp tránh xây một gateway tổng quát không có ngữ nghĩa.
2. **Đầu vào tối thiểu:** ID và nội dung PDF là dữ liệu cần để lưu. Nếu adapter bắt buộc thêm metadata, nó có thể suy ra từ ID hoặc nhận metadata nghiệp vụ được bổ sung có chủ đích.
3. **Kết quả ổn định:** application nhận tham chiếu bằng ID, không phụ thuộc URL tạm, ETag hay đường dẫn nội bộ của nhà cung cấp.
4. **Tách khả năng:** không đưa `deleteObject` hoặc `listObjects` vào khi use case chưa yêu cầu xóa hoặc tìm chứng chỉ.
5. **Không gắn chính sách kỹ thuật:** cấu hình bucket, thời gian timeout, credentials và client SDK nằm ở tầng ngoài.

Ví dụ chỉ thể hiện phần dữ liệu cần cho thao tác lưu. Trong hệ thống thực tế, việc tạo ID duy nhất, xác thực định dạng PDF, kiểm soát dung lượng, xác thực quyền và lưu lịch sử phát hành cần được thiết kế theo yêu cầu riêng.

### 4.1. Nhỏ không có nghĩa thiếu ngữ nghĩa

Một port một phương thức nhưng không nêu rõ điều kiện thành công, cách xử lý lỗi hay tính lặp lại vẫn có thể gây coupling ngầm. Với `saveIssuedCertificate`, nhóm cần thống nhất:

- Khi phương thức hoàn thành, chứng chỉ đã được hệ thống lưu trữ chấp nhận ở mức độ bền vững nào?
- Nếu cùng một `certificateId` được gọi nhiều lần, kết quả là ghi đè, trả kết quả cũ hay báo xung đột?
- Trường hợp đã lưu thành công nhưng phản hồi bị mất, retry có an toàn không?
- Nếu lưu thất bại, use case có thể phân biệt lỗi tạm thời với lỗi vĩnh viễn không?
- Bên nào sở hữu quy tắc xóa hoặc giữ chứng chỉ và chính sách truy cập?

Các cam kết này là một phần của **contract**, ngay cả khi không có nhiều tham số trong chữ ký. Tránh dùng một `Promise<void>` mơ hồ nếu nghiệp vụ cần xác định kết quả lưu hoặc xử lý trùng lặp.

### 4.2. Không nên vội tạo một hợp đồng “dùng cho mọi nơi”

Nếu tính năng phát hành chứng chỉ và tính năng tải tài liệu nộp bài cùng sử dụng một nhà cung cấp, không nhất thiết phải ép chúng dùng một `FileStorageGateway` chung với mọi chức năng. Một port `CertificateArchive` và một port `SubmissionAttachmentStore` có thể có ngữ nghĩa, retention và quyền truy cập khác nhau, dù cả hai adapter cùng gọi một SDK phía dưới.

Đó là cách áp dụng **Interface Segregation Principle** theo nhu cầu thực tế của từng nhóm sử dụng: bên tiêu thụ không cần phụ thuộc vào các thao tác mà nó không sử dụng.

## 5. Adapter chuyển ngữ nghĩa, không chỉ chuyển lời gọi

Adapter phía ngoài hiện thực port và sử dụng thư viện nhà cung cấp. Ví dụ mô phỏng một client có thao tác `putObject`; tên và kiểu này được khai báo tại adapter để độc giả không cần cài SDK cụ thể.

```ts
// adapters/object-store-certificate-archive.ts
import {
  type CertificateArchive,
  type IssuedCertificateDocument,
  type CertificateArchiveReference
} from "../application/ports/certificate-archive";

// Mô phỏng contract ở rìa SDK, không thuộc application.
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
    // Ví dụ chỉ chấp nhận ID đã chuẩn hóa để tạo khóa an toàn.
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

Tại adapter, `certificateId` được ánh xạ thành khóa lưu trữ, content type được chọn và container được lấy từ cấu hình. Nếu sau này đổi SDK hoặc thay quy tắc đặt khóa, application không phải sửa miễn là ngữ nghĩa hợp đồng vẫn được giữ.

Đoạn mã giả định client chỉ hoàn thành `putObject` khi thao tác upload đã thành công theo cam kết của client. Nó **chưa triển khai** kiểm soát ghi đè, xử lý timeout, retry, encryption hay ánh xạ lỗi. Những điều này phải được bổ sung khi quy tắc lưu trữ/độ tin cậy được xác định. Đặc biệt, việc chọn khóa theo ID không tự bảo đảm idempotency nếu nhà cung cấp cho phép ghi đè nội dung.

### 5.1. Composition root giữ việc lắp ghép ở biên

```ts
// bootstrap/main.ts — minh họa phần wiring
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

`storageSdkClient`, `storageConfig`, `completionReader` và `pdfRenderer` do ứng dụng thực tế tạo ra tại bootstrap; chúng không được import vào chính sách. Use case chỉ biết các port. Composition root là nơi được phép phụ thuộc vào cả application lẫn adapter cụ thể để lắp hệ thống chạy được.

## 6. Use case dùng hợp đồng nghiệp vụ như thế nào?

Giả sử quy trình phát hành là: xác nhận học viên đã hoàn tất khóa học, dựng PDF và lưu chứng chỉ. Một use case ở application có thể phụ thuộc vào ba năng lực rõ ràng, không phụ thuộc SDK của từng năng lực:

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

Use case phối hợp ba việc: đọc trạng thái hoàn thành, kết xuất chứng chỉ, lưu kết quả. Nó không cần biết tên database, cách dựng PDF của thư viện hay phương thức upload của SDK. Port `CertificateArchive` bảo vệ đúng một boundary hạ tầng có thật.

Ví dụ trên được cố ý giản lược để tập trung vào hợp đồng. Hệ thống phát hành chính thức còn cần xác định **ai có quyền tạo chứng chỉ**, cách cấp `certificateId` đáng tin cậy, điều kiện hoàn tất khóa học, chống phát hành trùng, tính bền vững của bản ghi phát hành và cách khôi phục nếu PDF đã upload nhưng dữ liệu ghi nhận phát hành chưa cập nhật. Trường hợp dữ liệu có thể đổi đồng thời, use case và persistence adapter phải có cơ chế nhất quán phù hợp.

### 6.1. Kiểm thử use case qua fake port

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

test("chỉ lưu chứng chỉ khi học viên đã hoàn thành khóa học", async () => {
  const progress: CompletionReader = {
    isCourseCompleted: async () => true
  };
  const bytes = new Uint8Array([37, 80, 68, 70]); // minh họa byte nội dung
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

test("học viên chưa hoàn tất thì không tạo và không lưu PDF", async () => {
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

Hai test xác nhận luồng điều phối và các hành vi mà application thật sự cần. Fake port ở đây phục vụ kiểm thử chính sách độc lập với cloud storage và PDF SDK. Muốn xác nhận adapter thật hoạt động, phải kiểm thử riêng việc tạo object key, content type, xác thực credentials, trạng thái upload, lỗi và quyền truy cập của nhà cung cấp.

Byte array trong test chỉ là dữ liệu giả lập để kiểm tra luồng gọi, không phải tệp PDF hoàn chỉnh. Việc kiểm thử chất lượng PDF thuộc về adapter kết xuất tài liệu.

## 7. Hợp đồng cần nhỏ ở cả phương thức, dữ liệu lẫn ngữ nghĩa

Không nên đánh giá độ nhỏ của port bằng cách đếm số dòng hoặc số hàm đơn thuần. Có ba mặt cần xem:

### 7.1. Bề mặt hành vi

Mỗi phương thức cần có một tình huống sử dụng thực sự. Nếu use case chỉ cần **lưu chứng chỉ**, đừng tạo cùng lúc các phương thức tạo bucket, đổi quyền truy cập, xóa tất cả bản ghi, liệt kê trang dữ liệu và tạo URL tạm. Khi có use case tải chứng chỉ mới, có thể bổ sung một port riêng như `CertificateContentReader` hoặc `CertificateAccessLinkIssuer` nếu nghiệp vụ cần.

Tuy nhiên, cũng không cần cực đoan tạo một interface chỉ có một hàm cho mọi lệnh gọi nội bộ. Nhiều hành vi cùng phục vụ một chủ thể, cùng vòng đời thay đổi và có cùng nhóm tiêu thụ có thể được giữ trong một port cohesive.

### 7.2. Bề mặt dữ liệu

Một phương thức có một tham số kiểu `VendorUploadRequest` vẫn có thể lộ hàng chục lựa chọn kỹ thuật. Ngược lại, hợp đồng với vài trường nghiệp vụ được đặt tên rõ ràng thường dễ kiểm thử và duy trì hơn.

Hãy tránh chuyển trực tiếp `HttpRequest`, ORM entity, SDK response hoặc JSON blob không có schema qua boundary. Đặt việc dịch các kiểu ấy tại adapter. Nếu dữ liệu từ nhà cung cấp có nhiều trường nhưng use case chỉ cần `transactionId` và `status`, trả đúng hai khái niệm có ý nghĩa, kèm trạng thái đã được chuẩn hóa.

### 7.3. Bề mặt cam kết

Thời gian hiệu lực, timeout, phân biệt thành công và chưa xác định, tính lặp lại của lệnh, thứ tự sự kiện, quyền truy cập và các điều kiện lỗi đều có thể tạo coupling. Một interface có rất ít tham số nhưng bắt application “biết ngầm” rằng phải gọi `initialize`, chờ vài giây và tự diễn giải mã lỗi provider vẫn là hợp đồng kém.

**Giao diện nhỏ phải được mô tả đủ chính xác để adapter và use case thống nhất về hành vi.** Giảm số lượng phương thức mà hy sinh tính rõ ràng không phải là tối ưu kiến trúc.

## 8. Chuyển đổi dữ liệu và lỗi để ngăn rò rỉ ngữ nghĩa nhà cung cấp

Một outbound adapter hữu ích thường làm nhiều hơn việc gọi một phương thức:

| Chi tiết bên ngoài | Chuyển đổi ở adapter | Điều application nhìn thấy |
| --- | --- | --- |
| Mã trạng thái HTTP 429/503 | Diễn giải loại lỗi tạm thời | Lỗi tạm thời có tên nghiệp vụ/kỹ thuật trung lập |
| SDK trả object key và ETag | Gắn với ID chứng chỉ ổn định | `CertificateArchiveReference` |
| Giá tiền theo đơn vị cent | Đổi sang đơn vị tiền đã quy định và kiểm tra làm tròn | `Money` hoặc số nguyên theo đơn vị nội bộ |
| Provider ghi `paid`, `pending`, `failed` | Ánh xạ trạng thái được hỗ trợ | Kết quả thanh toán theo mô hình nghiệp vụ |
| Vendor trả timestamp dạng chuỗi tùy múi giờ | Parse và chuẩn hóa thời điểm | Kiểu thời gian nhất quán của ứng dụng |
| Provider áp dụng page token | Quản lý phân trang nếu thật sự cần | Query/page theo hợp đồng truy vấn nghiệp vụ |

Việc này thường được gọi là **lớp chống ô nhiễm ngữ nghĩa (anti-corruption layer)**: cách hiểu, kiểu dữ liệu và những thay đổi riêng của hệ thống ngoài được giữ ở phía adapter.

### 8.1. Đừng nuốt mất lỗi quan trọng

Đặt mọi lỗi SDK thành `false` hoặc `null` khiến use case không phân biệt được *không có dữ liệu*, *từ chối quyền* và *nhà cung cấp đang lỗi*. Đó là mất thông tin nghiệp vụ cần thiết.

Một hợp đồng có thể quy định các trường hợp, ví dụ:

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

Adapter có thể dịch những lỗi vendor cụ thể sang lỗi trung lập này, giữ cause hoặc chi tiết nhà cung cấp trong log/telemetry có kiểm soát. Use case quyết định có thử lại, đưa vào hàng đợi xử lý hay trả trạng thái chưa xác định theo chính sách ứng dụng. Không nên phát tán thẳng `VendorHttpException` cho domain.

**Phân biệt lỗi tạm thời và chắc chắn thất bại:** một timeout có thể xảy ra sau khi phía nhà cung cấp đã lưu đối tượng. Gọi lại mà không có cơ chế idempotency thích hợp có thể tạo bản ghi trùng hoặc ghi đè. Trường hợp này phải được quy định rõ trong contract, không thể xử lý an toàn chỉ bằng cách catch rồi retry.

### 8.2. Điều kiện nghiệp vụ có thể vượt qua khả năng của một nhà cung cấp

Giả sử nghiệp vụ yêu cầu “mỗi chứng chỉ chỉ được phát hành một lần; các lần gọi trùng ID phải trả cùng kết quả”. Nếu dịch vụ lưu trữ cho phép ghi đè theo key, một lời gọi `putObject` đơn thuần chưa bảo đảm cam kết đó.

Ta cần một cơ chế phù hợp: ghi có điều kiện, khóa/transaction trong nguồn dữ liệu có thẩm quyền, lưu dấu vết bằng ID duy nhất hoặc phối hợp theo một quy trình nhất quán. Nếu không thể bảo đảm, phải sửa hợp đồng hoặc quy trình. **Port không tự tạo ra atomicity hay exactly-once semantics.**

Nếu cần cấp quyền tải tài liệu, contract tải chứng chỉ cũng phải nói rõ quyền và thời hạn truy cập. URL tạm thời của vendor không nên trở thành danh tính bền vững của chứng chỉ trong domain.

## 9. Ví dụ thứ hai: cổng thanh toán cần hợp đồng diễn đạt mục đích

Một SDK thanh toán có thể hỗ trợ tạo payment intent, capture, void, refund, lookup transaction, quản lý customer và hàng chục cấu hình khác. Use case thu phí học phần có thể chỉ cần **yêu cầu thu một khoản tiền với mã idempotency được xác định**.

**Ví dụ phản chiếu API nhà cung cấp:**

```ts
interface PaymentSdkFacade {
  createPaymentIntent(options: ProviderPaymentIntentOptions):
    Promise<ProviderPaymentIntent>;
  capturePayment(intentId: string): Promise<ProviderCaptureResponse>;
  createRefund(request: ProviderRefundOptions): Promise<ProviderRefundResponse>;
}
```

Hợp đồng trên buộc use case hiểu khái niệm `payment intent` và chu trình thao tác riêng của provider. Nếu nghiệp vụ thật sự cần xác thực thanh toán nhiều bước, một mô hình intent có thể là khái niệm đúng; nhưng không nên đưa nó vào mọi use case chỉ vì SDK dùng thuật ngữ đó.

**Ví dụ port theo ngôn ngữ ứng dụng khi yêu cầu chỉ là yêu cầu thu tiền:**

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

Ở đây `amountVnd` là số tiền theo đơn vị được application quy định; adapter có trách nhiệm đổi sang đơn vị provider và kiểm soát sai số. `idempotencyKey` có ý nghĩa nghiệp vụ/vận hành rõ: hạn chế xử lý trùng một yêu cầu thu phí. Trạng thái `REQUIRES_ACTION` thừa nhận một số phương thức thanh toán cần bước xác thực tiếp theo.

Ví dụ chỉ mang tính định hướng: trong sản phẩm thật phải làm rõ ai tạo idempotency key, tính hợp lệ của số tiền, trạng thái `PENDING` hoặc timeout chưa xác định, xác thực webhook, quyền hoàn tiền và cam kết giữa ledger với cổng thanh toán. Nếu quy trình thanh toán thực tế đòi hỏi tách **authorize/capture/refund**, hãy tạo các năng lực tương ứng có ngữ nghĩa rõ thay vì ép cả quy trình vào một hàm `chargeCourseFee`.

**Bài học:** interface không cần phản chiếu SDK nhưng cũng không được giấu các trạng thái mà nghiệp vụ phải xử lý. Tính nhỏ gọn phải đi cùng sự trung thực về luồng công việc.

## 10. Khi nào không nên ép port “quá nhỏ”?

Có một số trường hợp hợp đồng rộng hơn là hợp lý:

1. **Ứng dụng chính là trình quản trị tài nguyên cloud.** Nếu nghiệp vụ thật sự là tạo bucket, cấp quyền, liệt kê đối tượng, thao tác ấy không còn thuần túy là chi tiết bị che; người dùng cần nhìn thấy chúng. Một hợp đồng gần với tài nguyên cloud có thể phù hợp, miễn domain model không vô tình phụ thuộc SDK riêng.
2. **Một nhóm hành vi tạo thành một quy trình không thể tách rời.** Ví dụ cổng thanh toán hỗ trợ authorize/capture/void trong một workflow được xác nhận. Có thể giữ các thao tác cùng một port cohesive thay vì chia ra vô số interface nhỏ.
3. **Yêu cầu phi chức năng là phần cốt lõi.** Quy định retention, encryption, audit hoặc độ bền có thể phải được thể hiện trong hợp đồng hoặc chính sách cấu hình do ứng dụng sở hữu, nếu chúng ảnh hưởng trực tiếp đến tính đúng đắn.
4. **Nhiều consumer cùng dùng một năng lực ổn định.** Một thư viện riêng có hợp đồng rộng vừa đủ có thể đáng bảo trì nếu đã có khách hàng thực, cơ chế versioning và quyền sở hữu rõ.

Đồng thời, tránh điều ngược lại: thiết kế một port cực kỳ chuyên biệt cho từng câu lệnh I/O nhỏ khiến use case phải điều phối một chuỗi thao tác kỹ thuật của vendor. Nếu logic đó chỉ nói về cách upload multipart, nó thuộc adapter chứ không thuộc application.

## 11. Quy trình thiết kế một boundary thực tế

### Bước 1. Viết câu mô tả nhu cầu mà không dùng tên SDK

Ví dụ: “Hệ thống lưu chứng chỉ đã phát hành và cung cấp định danh bền vững.” Nếu không thể mô tả nhu cầu mà phải nói “gọi hàm `putObject`”, cần làm rõ mục tiêu nghiệp vụ trước khi đặt interface.

### Bước 2. Xác định bên sở hữu ngữ nghĩa

Use case nào cần thao tác này? Dữ liệu nào do application/domain sở hữu? Chính sách nào phải đúng dù nhà cung cấp thay đổi? Đặt port ở module sở hữu nhu cầu đó. Adapter là phía hiện thực nhu cầu, không phải phía định nghĩa chính sách nghiệp vụ của cả hệ thống.

### Bước 3. Tách thông tin cần truyền với cấu hình kỹ thuật

Những gì cần qua port: ID chứng chỉ, nội dung PDF, yêu cầu lưu theo chính sách cụ thể. Những gì thường thuộc cấu hình adapter: container, region, credentials, endpoint, SDK client, encoding và tên đối tượng kỹ thuật. Nếu application thật sự quyết định retention hoặc mức bảo mật, biểu diễn quyết định ấy bằng khái niệm nghiệp vụ, không dùng enum vendor một cách mặc định.

### Bước 4. Định nghĩa kết quả và tình huống thất bại

Thống nhất thành công nghĩa là gì, reference có bền vững không, lỗi nào có thể xử lý và lỗi nào chưa xác định. Đặc biệt chú ý tính lặp lại và tình huống một lệnh đã có tác dụng nhưng phản hồi bị mất.

### Bước 5. Viết fake port để thử use case

Một fake đơn giản giúp lộ ngay việc port có yêu cầu quá nhiều dữ liệu hoặc thao tác phụ. Nếu để kiểm thử “lưu chứng chỉ” phải mock `listBuckets`, `createMultipartUpload` và `setAcl`, có thể application đang biết quá nhiều về SDK.

### Bước 6. Hiện thực adapter và kiểm tra mapping

Adapter chịu trách nhiệm chuyển input/output, gọi SDK, chuẩn hóa lỗi, kiểm soát encoding, tài nguyên và timeout. Viết integration/contract test tại boundary để kiểm tra những giả định không thể chứng minh bằng fake.

### Bước 7. Kiểm tra bằng thay đổi nhà cung cấp giả định

Hãy thử thay một API object storage bằng dịch vụ khác. Những phần cần sửa có nên chỉ nằm ở adapter, cấu hình bootstrap và test tích hợp hay không? Nếu domain/use case vẫn phải đổi vì `VendorRequestOptions`, `S3Key` hoặc mã lỗi vendor, port đang rò rỉ chi tiết bên ngoài.

Không cần thực sự hỗ trợ mọi nhà cung cấp tương lai để kiểm tra hướng thiết kế. Mục tiêu là giữ **những phụ thuộc bên ngoài hiện hữu** khỏi chính sách, không tạo factory/strategy cho hàng loạt kịch bản chưa có.

## 12. Các phản ví dụ dễ gặp khi áp dụng Clean Architecture

| Dấu hiệu | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Port kế thừa trực tiếp interface SDK | Use case lệ thuộc phiên bản và kiểu SDK | Định nghĩa hợp đồng phía application bằng ngôn ngữ nghiệp vụ |
| Port có hàng chục CRUD/administration method mà consumer không dùng | Coupling rộng, khó kiểm thử và duy trì tương thích | Chia theo năng lực/cohesion và consumer thực tế |
| Trả về object key hoặc URL tạm như định danh nghiệp vụ | Bị gắn với cấu trúc lưu trữ và thời hạn URL | Trả tham chiếu ổn định; tạo URL tải qua năng lực riêng nếu cần |
| Adapter chỉ forward đối số mà không chuyển đổi kiểu hay lỗi | Rò rỉ provider, abstraction không mang giá trị | Mapping input/output/error tại biên |
| Lỗi SDK nào cũng biến thành `null` | Use case không phân biệt trạng thái không có dữ liệu và hệ thống lỗi | Định nghĩa kết quả/lỗi có nghĩa và phân loại chính xác |
| Retry tự động mọi thao tác gây tác dụng phụ | Dễ thu tiền hai lần hoặc ghi chồng dữ liệu | Xác định idempotency, timeout và cơ chế hòa giải |
| Gộp mọi tích hợp vào `ExternalService` | Phá cohesion, tạo phụ thuộc chung lớn | Port theo hành vi cụ thể của từng use case |
| Tạo một interface mới cho mỗi hàm thuần túy | Thêm mã mà không đảo chiều phụ thuộc nào | Gọi trực tiếp chính sách/domain function khi phù hợp |
| Dùng API của nhà cung cấp làm hợp đồng giữa các module nghiệp vụ | Việc đổi vendor làm nhiều module sửa đồng thời | Public API theo nghiệp vụ, mapping tại module sở hữu adapter |

Một vấn đề thường bị bỏ sót: **coupling vận hành**. Dù mã nguồn không import SDK, use case vẫn có thể phụ thuộc vào độ trễ, quota, sự kiện trễ hoặc giới hạn tốc độ của nhà cung cấp. Hợp đồng nên mô tả những điều kiện nghiệp vụ cần biết; adapter và hạ tầng chịu trách nhiệm giám sát các thông số kỹ thuật. Khi chọn ranh giới triển khai, cần xét thêm latency, retry, consistency và khả năng xử lý lỗi từng phần.

## 13. Bài tập ứng dụng: sửa một port gửi thông báo

Hệ thống học tập gửi thông báo khi học viên hoàn tất khóa học. Nhóm đang dùng cổng email giả định có những hàm:

```ts
interface VendorMessagingClient {
  createSenderDomain(domain: string): Promise<void>;
  addRecipientToList(listId: string, email: string): Promise<void>;
  sendEmail(request: VendorEmailRequest): Promise<VendorEmailResponse>;
  queryDeliveryEvents(messageId: string): Promise<VendorDeliveryEvent[]>;
  updateTemplate(templateId: string, html: string): Promise<void>;
}
```

Use case hiện tại chỉ cần **gửi thông báo hoàn tất khóa học qua email**. Không có yêu cầu quản lý template, sender domain hoặc danh sách người nhận trong nghiệp vụ này.

**Yêu cầu:**

1. Viết một port ở application có tối đa các hành vi thật sự cần cho use case gửi thông báo.
2. Chọn đầu vào theo ngôn ngữ nghiệp vụ: ID học viên, ID khóa học, email người nhận hoặc dữ liệu cần thiết khác. Giải thích dữ liệu nào nên giữ ngoài port.
3. Thiết kế kết quả trả về để phân biệt thông báo **đã được chấp nhận gửi** với **đã đến hộp thư**. Không tự đồng nhất hai trạng thái này.
4. Chỉ ra nơi đặt việc ánh xạ template, message ID, lỗi rate-limit và retry.
5. Mô tả một test use case sử dụng fake sender và một integration test adapter.

### Gợi ý lời giải

Một port tối thiểu có thể diễn đạt **yêu cầu gửi thông báo**:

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

`notificationId` là định danh theo hệ thống của ứng dụng, có thể phục vụ đối chiếu/retry nếu hợp đồng và adapter hỗ trợ. `ACCEPTED` chỉ có nghĩa phía gửi đã chấp nhận xử lý theo cam kết, **không chứng minh email đã được người nhận nhận hoặc đọc**. Nếu sản phẩm cần theo dõi giao nhận, đó là một năng lực bổ sung: có thể nhận delivery event qua adapter riêng rồi chuyển sang trạng thái nghiệp vụ.

Adapter email hiện thực `CourseCompletionNotifier`; nó chọn template tương ứng, tạo request provider, ánh xạ receipt/lỗi và xử lý cấu hình sender. Use case có thể test với fake sender để bảo đảm chỉ gửi sau khi học viên hoàn tất. Integration test adapter xác nhận template/mapping, credentials, lỗi provider và đặc biệt là các trạng thái bất đồng bộ nếu nhà cung cấp trả về chúng.

Nếu muốn chắc chắn không gửi nhiều email vì retry, cần thiết kế cơ chế idempotency hoặc outbox/notification record có quyền sở hữu rõ. Chỉ thêm trường `notificationId` không tự tạo bảo đảm gửi đúng một lần.

## 14. Checklist review hợp đồng ở boundary

Trước khi chấp nhận một port mới, hãy kiểm tra:

1. **Tình huống sử dụng:** Tôi có thể mô tả mục tiêu mà không dùng tên SDK/HTTP/SQL không?
2. **Chủ sở hữu:** Interface thuộc bên thực sự cần năng lực này, hay bị kéo vào từ infrastructure?
3. **Bề mặt hành vi:** Mỗi phương thức có consumer thật và cùng một lý do thay đổi không?
4. **Dữ liệu:** Có lộ DTO của vendor, database row, bucket, object key, error code hoặc HTTP request không?
5. **Kết quả:** Giá trị trả về diễn đạt kết quả nghiệp vụ, hay chỉ chép nguyên provider response?
6. **Cam kết:** Thành công, lỗi, timeout, retry, idempotency và tính nhất quán có đủ rõ cho use case không?
7. **Khả năng kiểm thử:** Có thể viết fake port ngắn gọn, kiểm thử policy/use case mà không cần khởi tạo SDK không?
8. **Khả năng thay đổi:** Khi đổi provider mà nghiệp vụ không đổi, domain/application có cần sửa không?
9. **Độ gắn kết:** Các thao tác có thuộc cùng một năng lực, hay đang gom mọi tính năng ngoại vi vào một gateway lớn?
10. **Chi phí:** Port có thực sự cách ly phụ thuộc hoặc làm rõ hợp đồng, hay chỉ thêm một lớp chuyển tiếp?

Không có quy định “mỗi interface tối đa một phương thức”. Mục tiêu là giảm những kiến thức và cam kết **không cần thiết** mà tầng trong phải mang, đồng thời giữ đầy đủ những điều kiện **thật sự cần thiết** cho tính đúng đắn của nghiệp vụ.

## 15. Tổng kết

Trong Clean Architecture, boundary là nơi chính sách xác định năng lực cần dùng và adapter chịu trách nhiệm triển khai năng lực ấy bằng công nghệ cụ thể. Một port tốt được thiết kế từ use case, có ngôn ngữ nghiệp vụ, đầu vào/đầu ra nhỏ và cam kết rõ ràng. Nó không sao chép toàn bộ API của database, cloud storage, payment gateway hay email provider.

Hợp đồng **quá rộng** khiến application phụ thuộc vào các khả năng và kiểu dữ liệu nó không cần. Hợp đồng **quá mơ hồ** giấu lỗi, trạng thái và tác dụng phụ quan trọng. Cả hai đều làm hệ thống khó thay đổi. Thiết kế hữu ích nằm ở giữa: chỉ bộc lộ **đúng những điều use case cần biết để quyết định chính xác**, còn các chi tiết giao thức, SDK và triển khai nằm ở adapter cùng composition root.

Khi review một port, hãy tự hỏi: **“Nếu ngày mai đổi nhà cung cấp nhưng nghiệp vụ giữ nguyên, tôi có phải sửa mã chính sách không?”** Nếu câu trả lời là có vì những chi tiết kỹ thuật như request type, bucket, status code hoặc SDK exception, đó là tín hiệu cần xem lại hợp đồng tại ranh giới.
