# Đánh giá tác động khi nâng cấp framework và thay đổi nhà cung cấp hạ tầng

## 1. Khi một thay đổi “ở vòng ngoài” có thể làm hỏng cả hệ thống

Một nền tảng học tập đã áp dụng Clean Architecture: quy tắc hoàn thành khóa học được đặt trong domain; use case phát hành chứng chỉ làm việc qua các port; HTTP controller, database và dịch vụ lưu PDF được lắp ở composition root.

Nhóm kỹ thuật nhận hai đề xuất:

1. **Nâng phiên bản HTTP framework** từ bản A lên bản B để tiếp tục nhận cập nhật bảo mật, hỗ trợ runtime hiện hành và giảm công bảo trì.
2. **Chuyển nơi lưu file chứng chỉ** từ Object Storage X sang Object Storage Y để đáp ứng yêu cầu vận hành, vị trí lưu trữ và chi phí.

Nghe qua, cả hai đều thuộc nhóm **Framework và hạ tầng** — vòng ngoài của Clean Architecture. Có thể nảy sinh lập luận: “Ta có adapter rồi, thay framework hoặc vendor chỉ phải thay adapter.” Đây là **mục tiêu kiến trúc đáng theo đuổi**, nhưng **không phải kết luận được bảo đảm chỉ vì mã có một interface**.

Một phiên bản framework mới có thể thay đổi:

- Cách đăng ký route và parse tham số.
- Thứ tự chạy middleware xác thực, xử lý lỗi và streaming response.
- Cách propagate exception từ asynchronous handler.
- Cơ chế upload, giới hạn body, header hoặc timeout.
- Phiên bản runtime, bộ thư viện đi kèm và hành vi serialization.

Một nhà cung cấp hạ tầng mới có thể khác ở:

- Tính nguyên tử của thao tác ghi đối tượng và conditional write.
- Khi nào file được xem là đã ghi bền vững và đọc lại được.
- ETag/checksum, metadata và quyền truy cập.
- Cách tạo signed URL, thời hạn liên kết và domain tải file.
- Rate limit, timeout, error code, retry, quota và giới hạn kích thước.
- Định giá lưu trữ, API request, băng thông ra, backup và di chuyển dữ liệu.

Nếu bỏ qua những khác biệt đó, hệ thống vẫn **biên dịch thành công** nhưng có thể trả HTTP 200 sai, cấp hai chứng chỉ cho một yêu cầu, làm lộ PDF riêng tư hoặc mất dữ liệu khi cắt chuyển.

> **Mục tiêu bài học:** Đánh giá **tác động thật của một thay đổi framework/vendor** theo hợp đồng, phụ thuộc, dữ liệu, nhất quán, bảo mật, vận hành và kế hoạch chuyển đổi; xác định phần nào có thể được cô lập trong adapter, phần nào cần thay đổi use case/domain **vì yêu cầu nghiệp vụ thực sự đổi**, và dùng kiểm thử làm bằng chứng thay vì phỏng đoán.

### 1.1. Đầu ra của một đánh giá tác động

Sau khi phân tích, nhóm nên có ít nhất:

1. Bản đồ các thành phần và hợp đồng bị ảnh hưởng.
2. Bảng so sánh hành vi **hiện tại → mục tiêu** của framework/provider.
3. Danh sách rủi ro, giả định chưa được xác minh và mức nghiêm trọng.
4. Các test cần chạy tại boundary và trên môi trường gần production.
5. Phương án rollout, migration, quan sát và rollback.
6. Tiêu chí **go/no-go** có thể kiểm tra trước khi chuyển traffic thật.

Không nên đánh đồng “đã thay SDK/import” với “đã đánh giá tác động xong”.

## 2. Phân biệt ba loại thay đổi

| Loại thay đổi | Ví dụ | Câu hỏi đánh giá quan trọng |
| --- | --- | --- |
| **Nâng cấp phiên bản framework** | HTTP framework A v1 → v2 | Cùng thư viện nhưng contract/runtime/middleware có thay đổi hành vi không? |
| **Thay công nghệ trong cùng một loại hạ tầng** | ORM A → ORM B; SQL driver A → B | Transaction, mapping, isolation và error handling có tương đương không? |
| **Đổi nhà cung cấp hạ tầng** | Object Storage X → Y; broker X → Y | Cùng một khái niệm “lưu file/gửi message” nhưng consistency, durability, quyền và vận hành có giống không? |

Một thay đổi có thể kết hợp cả ba: đổi cloud provider kéo theo SDK và phiên bản runtime; nâng framework có thể buộc đổi middleware authentication hoặc session store.

**Thay công nghệ không đồng nghĩa thay nghiệp vụ.** Nếu chính sách “một học viên chỉ được cấp một chứng chỉ hợp lệ cho một kết quả hoàn thành” giữ nguyên, domain không nên import thư viện lưu trữ mới. Nhưng nếu doanh nghiệp đồng thời thay chính sách thời hạn chứng chỉ, domain **cần** thay đổi có chủ đích. Không cố giữ domain bất biến bằng mọi giá rồi giấu chính sách mới trong adapter.

### 2.1. Change surface và change propagation

**Change surface** là nơi thực tế phải thay mã, cấu hình, dữ liệu, kiểm thử hoặc thao tác vận hành. **Change propagation** là mức độ một thay đổi làm các phần khác phải sửa theo.

Mục tiêu của Clean Architecture là giới hạn propagation từ chi tiết vòng ngoài vào chính sách bên trong. Để kiểm chứng, cần quan sát **phụ thuộc mã nguồn và hợp đồng runtime**, không chỉ xem folder có tên `adapters`, `infrastructure` hay không.

## 3. Phân tích phạm vi theo Dependency Rule

Một kiến trúc có chủ đích có thể được phác họa:

```mermaid
flowchart LR
    CLIENT["Web/mobile"] --> SERVER["HTTP framework<br/>router / auth middleware"]
    SERVER --> CTRL["CertificateController<br/>inbound adapter"]
    CTRL --> INPUT["Input port<br/>IssueCertificate"]
    UC["Use-case interactor"] --> INPUT
    UC --> DOMAIN["Domain<br/>issuance invariants"]
    UC --> ARCHIVE["Output port<br/>CertificateArchive"]
    UC --> REPO["Output port<br/>CertificateRepository"]
    STORE["Storage Y adapter"] --> ARCHIVE
    DATABASE["SQL adapter"] --> REPO
    STORE --> SDK["Vendor SDK / storage API"]
    ROOT["Composition root"] --> SERVER
    ROOT --> CTRL
    ROOT --> UC
    ROOT --> STORE
    ROOT --> DATABASE
```

Các mũi tên hướng về thành phần **được import/phụ thuộc vào**. Trong lúc chạy, controller gọi interactor, interactor gọi output ports, các adapter thực thi port bằng framework và SDK cụ thể. Code của use case **không** import SDK; domain **không** biết signed URL hay HTTP status.

### 3.1. Ma trận “có lý do thay đổi hay không”

| Thành phần | Nâng HTTP framework | Đổi storage vendor | Khi nào core cũng phải đổi? |
| --- | --- | --- | --- |
| Domain entity/policy | Thường không | Thường không | Chính sách cấp chứng chỉ, quyền hoặc invariant thực sự thay đổi |
| Input/output models của use case | Không nếu contract giữ nguyên | Không nếu port giữ được cam kết | Contract hiện tại bỏ sót trạng thái nghiệp vụ cần phân biệt |
| HTTP controller/presenter | Có thể cần sửa mapping và lifecycle | Thường giữ nguyên, trừ biểu diễn tính năng mới | API public contract thay đổi có chủ ý |
| Authentication/session adapter | Cần review kỹ middleware/context | Có thể liên quan signed URL/IAM | Quyền sử dụng/chính sách bảo mật thay đổi |
| CertificateArchive port | Thường không | Chỉ sửa nếu cam kết cũ không thực hiện được hoặc nhu cầu đổi | Port mô tả sai capability cần thiết |
| Storage adapter | Thường không | **Có** | Không áp dụng: đây là lớp tích hợp provider |
| Composition root/config | **Có** | **Có** | Không nên làm domain phải đọc environment variables |
| Migration dữ liệu và vận hành | Thường ít, có thể liên quan session | **Thường nhiều** | Không chuyển logic migration vào entity |
| Unit test domain/use case | Giữ nếu chính sách không đổi | Giữ nếu port contract giữ nguyên | Sửa khi hành vi nghiệp vụ đổi |
| Adapter/integration/security tests | **Phải đánh giá/chạy lại** | **Phải đánh giá/chạy lại** | Test core không thay được kiểm chứng provider |

Từ **“thường”** rất quan trọng: nếu nâng framework làm định danh caller khác kiểu hoặc đổi storage khiến không thể bảo đảm lưu một lần, ta phải quay lại xét **hợp đồng hệ thống**, không khẳng định mọi thứ đều được che hoàn hảo.

### 3.2. Dấu hiệu một ranh giới chưa đủ tốt

- Application method nhận `FrameworkRequest` hoặc trả `FrameworkResponse`.
- Use case gọi `VendorObjectClient.upload()`, tự đọc bucket và tự phân loại error code.
- Domain lưu signed URL hết hạn làm thuộc tính vĩnh viễn của chứng chỉ.
- Output port trả nguyên `VendorUploadResult` gồm bucket, region và ETag provider.
- HTTP controller tự xét học viên đã hoàn thành khóa học theo quy tắc của mình.
- Composition root chỉ nằm trên giấy; interactor tự khởi tạo SDK bằng credentials.
- Một interface chỉ đổi tên phương thức nhưng mọi type/semantics vẫn phản chiếu SDK cũ.

Những dấu hiệu này không luôn làm hệ thống sai ngay, nhưng dự báo **phạm vi sửa lớn** và khó xây contract test độc lập khi thay provider.

## 4. Lấy mốc chuẩn trước khi nâng cấp hoặc di chuyển

Không thể đo tác động nếu không biết **hệ thống đang cam kết gì**. Trước khi đổi technology, hãy lập baseline:

| Nhóm baseline | Câu hỏi cần trả lời | Bằng chứng tối thiểu |
| --- | --- | --- |
| **Chức năng** | Phát hành, xem, tải chứng chỉ hoạt động thế nào? | API contract, use-case tests, user flows |
| **Quyền truy cập** | Ai được xem/tải? Signed URL sống bao lâu? | Policy, middleware tests, access logs đã kiểm soát |
| **Tính nhất quán** | Một yêu cầu lặp có tạo hai file không? Mất response sau commit xử lý thế nào? | Idempotency contract, concurrency tests |
| **Dữ liệu** | Có bao nhiêu đối tượng, checksum, metadata, retention? | Inventory và thống kê từ nguồn có thẩm quyền |
| **Hiệu năng** | p95 tải lên/tải xuống, kích thước phổ biến và lớn nhất? | Observability đã đo và load test |
| **Độ tin cậy** | SLO, timeout, retry, backup, khôi phục? | SLO/SLI, runbook, diễn tập phục hồi |
| **Vận hành** | Ai triển khai, đổi cấu hình, quản lý secrets và canary? | Quy trình release, quyền phê duyệt |
| **Chi phí** | Lưu trữ, egress, request, hỗ trợ, migration? | Hoá đơn/mô hình chi phí, giả định được ghi chú |

**Đừng bịa số liệu baseline.** Nếu chưa đo p95, tỷ lệ lỗi hoặc dung lượng dữ liệu, đánh dấu là **chưa biết** và bổ sung phép đo. Một ô “chưa xác minh” hữu ích hơn câu khẳng định không có bằng chứng.

### 4.1. Xác định invariants không được đánh đổi

Trong ví dụ, giả định sản phẩm đã xác nhận:

1. Chỉ người đủ điều kiện được phát hành chứng chỉ.
2. Không cấp hai chứng chỉ có hiệu lực cho cùng một định danh phát hành vì request lặp.
3. Một chứng chỉ được thông báo là **sẵn sàng** phải có PDF truy xuất được theo hợp đồng.
4. Dữ liệu chứng chỉ của học viên khác không được lộ qua API, bucket hoặc URL.
5. Kết quả không chắc đã commit phải được đối soát, không bị coi chắc chắn là “chưa lưu”.
6. Tác dụng phụ như gửi email chỉ phát sau khi trạng thái nghiệp vụ phù hợp đã được cam kết.

Những điều kiện này thuộc domain/application hoặc contract xuyên boundary; thay vendor phải **duy trì hoặc có thay đổi nghiệp vụ được phê duyệt**. Framework upgrade cũng không được vô tình cho client vượt qua authentication/authorization.

## 5. Một quy trình đánh giá tác động có thể lặp lại

Thay vì lập danh sách file cần sửa theo cảm tính, dùng một chuỗi câu hỏi:

1. **Define:** Thay đổi cái gì, tại sao, khi nào và trong môi trường nào?
2. **Inventory:** Liệt kê hệ thống, adapter, port, middleware, job và dữ liệu liên quan.
3. **Compare:** So hợp đồng hiện tại và mục tiêu theo từng khía cạnh chức năng/phi chức năng.
4. **Classify:** Phân loại thay đổi tương thích, cần adapter mapping, cần migration hay cần quyết định nghiệp vụ.
5. **Prove:** Gán test/experiment cụ thể cho từng giả định và rủi ro trọng yếu.
6. **Stage:** Phân pha triển khai, chuyển dữ liệu, chuyển traffic và xác định rollback.
7. **Observe:** Đo sai lệch trong canary/production rồi mới tăng phạm vi.
8. **Decide:** Chấp nhận, hoãn hoặc chọn phương án khác dựa trên tiêu chí go/no-go.

### 5.1. Một ô đánh giá rủi ro đủ dùng

Với mỗi thay đổi, ghi:

| Trường | Ví dụ minh họa |
| --- | --- |
| Thành phần | Adapter lưu chứng chỉ PDF |
| Thay đổi | Storage X → Storage Y |
| Hành vi hiện tại | Chỉ ghi nếu object chưa tồn tại, có receipt bền vững |
| Hành vi mục tiêu | Provider Y có conditional create hay không: **chưa xác minh** |
| Mức ảnh hưởng | Cao nếu không có nguyên tử tại điểm ghi |
| Xác suất | Chưa biết, phụ thuộc concurrency/workload |
| Cách phát hiện | Contract test ghi song song cùng certificate ID |
| Giảm thiểu | Conditional write được xác minh hoặc DB coordination |
| Chủ sở hữu | Nhóm adapter/platform và owner nghiệp vụ chứng chỉ |
| Go/no-go | Không cắt chuyển nếu chưa chứng minh chống ghi trùng |

Có thể chấm xác suất × tác động theo thang đã định nghĩa; không nên tạo một điểm số chính xác giả khi chưa có dữ liệu. Với rủi ro rò rỉ chứng chỉ, **mức tác động cao** có thể đủ để chặn rollout ngay cả khi chưa biết xác suất.

## 6. Nâng HTTP framework: đánh giá sự thay đổi hành vi, không chỉ API

Thay framework phiên bản có vẻ là việc đổi import/định nghĩa route. Trên thực tế, một framework cung cấp **nhiều hợp đồng runtime** mà HTTP controller dựa vào.

### 6.1. Các bề mặt cần kiểm tra

| Bề mặt | Câu hỏi sau nâng cấp | Test/bằng chứng |
| --- | --- | --- |
| Route matching | Params, wildcard, trailing slash, URL decoding có giữ ngữ nghĩa? | Route contract tests |
| Body parser | JSON lỗi, content-type, body quá lớn được xử lý thế nào? | Negative HTTP tests, upload size limits |
| Authentication | Middleware auth có chạy trước handler và không cấp principal giả? | 401/403/security integration tests |
| Error propagation | Rejected promise/async exception có được chuyển tới handler chung? | Integration test intentional failures |
| Request lifecycle | Client disconnect/cancel, abort signal, timeout có thay? | Network fault tests |
| Serialization | JSON shape, header, cookie, encoding, status 204 có đúng? | Golden-response/contract tests |
| Streaming/upload | Backpressure, multipart parsing, max size và kết thúc stream? | Upload/download tests với file lớn |
| Session/CORS/CSRF | Cookie attribute, credentials, origin policy có tương thích? | Browser integration/security tests |
| Dependency/runtime | Runtime và middleware plugin có được hỗ trợ? | Dependency inventory, build matrix |
| Logging/tracing | Request ID, error cause, span context có được giữ? | Telemetry smoke test |

Không mặc định **bất kỳ phiên bản framework cụ thể nào** đã đổi một hành vi trong bảng. Đây là **danh sách cần xác minh** bằng changelog/compatibility guide của bản đích và test với ứng dụng thật, không phải khẳng định mọi nâng cấp đều gặp tất cả vấn đề.

### 6.2. “Compile pass” không chứng minh runtime tương đương

TypeScript có thể chấp nhận một handler được đổi kiểu nhưng:

- Middleware chạy sai thứ tự, khiến một route bỏ qua xác thực.
- Một promise rejection không còn được xử lý như nhóm kỳ vọng.
- Một route percent-encoded bị decode khác.
- Response 204 vô tình có body hoặc mất header validator.
- Multipart upload bị buffer toàn bộ, gây sử dụng bộ nhớ tăng khi tệp lớn.

Test phải chạy **qua router/middleware/serializer của framework thật**, không chỉ gọi controller bằng object giả. Unit test controller vẫn có giá trị: nó chứng minh mapping bên trong không đổi; integration test chứng minh **framework binding** vẫn đúng.

### 6.3. Tách API framework khỏi controller để giảm phạm vi sửa

Ta có thể thiết kế controller thuần request/response model:

```ts
// certificates/adapters/http/certificate-http-contract.ts
export type CertificateHttpRequest = Readonly<{
  principal: Readonly<{ learnerId: string }> | null;
  certificateId: unknown;
}>;

export type CertificateHttpReply = Readonly<{
  statusCode: number;
  headers?: Readonly<Record<string, string>>;
  body: unknown;
}>;

export interface CertificateHttpController {
  get(request: CertificateHttpRequest): Promise<CertificateHttpReply>;
}
```

Framework binding được đặt ở vòng ngoài:

```ts
// Pseudocode: chỉ minh họa vị trí mapping, không là API thật
// của một framework đã chỉ định.
function bindCertificateRoute(
  framework: FrameworkRouter,
  controller: CertificateHttpController
): void {
  framework.registerGet(
    "/certificates/:certificateId",
    async (rawRequest, rawResponse) => {
      // trustedPrincipal() chỉ được sinh sau middleware auth.
      const response = await controller.get({
        principal: trustedPrincipal(rawRequest),
        certificateId: rawRequest.params.certificateId
      });
      rawResponse.send(response.statusCode, response.headers, response.body);
    }
  );
}
```

Các tên `FrameworkRouter`, `registerGet`, `trustedPrincipal` và `send` là **pseudocode** để chỉ chỗ cần thay framework; không mô tả API chính xác của bất kỳ phiên bản nào. Không được dùng wrapper này như bằng chứng bảo mật: principal chỉ đáng tin khi middleware xác thực thật đã chạy và có test kiểm chứng.

### 6.4. Vẫn có công việc ngoài controller

Nâng cấp framework có thể buộc sửa:

- Composition root và container binding.
- Authentication/session plugin.
- Logging/tracing integration.
- Global exception handler.
- Startup/shutdown và graceful draining.
- Health/readiness endpoints, reverse proxy settings.
- Test harness, request injection, runtime và pipeline CI/CD.

Do đó nhận định “nâng framework chỉ sửa controller” cũng có thể sai. **Ranh giới tốt làm phạm vi sửa có thể dự đoán hơn**, không làm công việc migration biến mất.

## 7. Đổi nhà cung cấp lưu trữ: so sánh cam kết, không chỉ tên API

Giả sử Storage X và Storage Y đều có API “upload object”. Hai API trông giống nhau nhưng **hành vi quan sát được** có thể khác. Ta phải liệt kê từng cam kết mà use case phát hành chứng chỉ đang phụ thuộc.

### 7.1. Ma trận so sánh provider

| Khía cạnh | Câu hỏi về Storage X hiện tại | Cần xác minh với Storage Y | Hệ quả nếu khác |
| --- | --- | --- | --- |
| **Conditional create** | Có thể ghi chỉ khi key chưa tồn tại? | Có thao tác tạo duy nhất nguyên tử hoặc điều kiện tương đương không? | Nguy cơ ghi trùng/ghi đè |
| **Durability** | “Upload thành công” có nghĩa dữ liệu đã được cam kết theo mức nào? | Trạng thái phản hồi nào có thể trả `STORED`? | Báo hoàn tất khi file chưa bền vững |
| **Read-after-write** | Sau khi ghi, HEAD/GET có thấy ngay file và metadata? | Có bảo đảm tương đương trong vùng/đường đọc dùng thực tế? | Đối soát/readback có thể báo sai |
| **Checksum** | Tên trường và thuật toán hash nào? | ETag có thật là digest nội dung không? Có checksum API riêng không? | Kiểm toàn vẹn sai |
| **Object identity** | Key, version ID, metadata định danh ra sao? | Key/version có bền vững; có thể giữ logical certificate ID? | Thay ID nghiệp vụ theo storage |
| **Overwrite/delete** | Ghi đè và xóa có điều kiện không? | Retention, soft delete, object lock có tương đương? | Mất file hoặc không đáp ứng lưu giữ |
| **Signed URL** | Ai có thể tạo URL; sống bao lâu? | Permission, TTL, hostname, cách ký, revocation? | URL bị lộ hoặc hết hạn bất ngờ |
| **Encryption/IAM** | Mã hóa khi lưu/truyền và quyền truy cập ra sao? | Service identity, key management, private defaults? | Rò rỉ tài liệu cá nhân |
| **Timeout/retry** | Lỗi nào là retryable và khi nào commit không rõ? | Mã lỗi, throttling, retry-after và giới hạn? | Upload lặp hoặc hiểu lỗi thành “không tồn tại” |
| **Object limits** | Size/chunk/multipart hiện tại? | Max size, metadata length, parts, cleanup? | File lớn lỗi giữa chừng |
| **Region/replication** | Dữ liệu lưu ở đâu; RPO/RTO hiện tại? | Region, backup/restore, data residency? | Vi phạm yêu cầu vận hành hoặc tuân thủ |
| **Billing/egress** | Lưu trữ, read/write, truy xuất, băng thông? | Chi phí trực tiếp và di chuyển dữ liệu? | Tiết kiệm phí lưu nhưng tăng chi phí thực |

**Không tự điền “có” vào cột Storage Y vì API có tên giống Storage X.** Mỗi cam kết trọng yếu cần nguồn xác minh: tài liệu đúng sản phẩm/phiên bản, điều khoản dịch vụ và **contract test trên môi trường phù hợp**.

### 7.2. “ETag” ở các dịch vụ không phải luôn là hash nội dung

Một hệ thống có thể từng dùng ETag trả từ storage như thể đó là SHA-256 của PDF. Khi đổi backend, ETag có thể phản ánh thuật toán khác, cấu trúc multipart upload, metadata hoặc một validator riêng.

Do đó không nên:

```ts
// Phản ví dụ: giả định không được bảo đảm bởi mọi provider.
const sha256 = providerResponse.etag;
```

Nếu nghiệp vụ cần chứng minh hai PDF có cùng byte, hệ thống phải **tính hash với thuật toán được xác định trên byte đáng tin** hoặc dùng checksum API có hợp đồng phù hợp. Chỉ so chuỗi ETag không đủ nếu vendor không cam kết ngữ nghĩa checksum đó.

### 7.3. Các vấn đề nằm ngoài chức năng upload

Một dịch vụ lưu chứng chỉ còn cần:

- Quyền truy cập chỉ đọc cho PDF của đúng học viên; tránh bucket public vô tình.
- Chính sách giữ/xóa dữ liệu tương thích yêu cầu lưu giữ.
- Lịch sử và khả năng khôi phục khi chuyển provider hoặc xóa nhầm.
- Metadata phục vụ đối soát nhưng không chứa secret.
- Logging không lưu URL ký hoặc token có khả năng truy cập file.
- Một đường xuất toàn bộ dữ liệu ra khỏi vendor khi cần rời đi.

Đây là **hệ quả kiến trúc và vận hành**, không phải trách nhiệm domain tự gọi SDK mới.

## 8. Thiết kế hợp đồng ổn định trước khi thay provider

Chúng ta cần một output port mô tả **năng lực nghiệp vụ mà application thật sự yêu cầu**: lưu một PDF cho một chứng chỉ đã có ID một cách không ghi đè, có thể nhận diện request lặp và xung đột nội dung.

### 8.1. Port ở phía application

```ts
// certificates/application/ports/certificate-archive.ts
export type ArchiveCertificateInput = Readonly<{
  certificateId: string;
  pdfBytes: Uint8Array;
}>;

export type ArchiveReceipt =
  | Readonly<{ kind: "STORED"; archiveId: string }>
  | Readonly<{ kind: "ALREADY_STORED"; archiveId: string }>
  | Readonly<{ kind: "CONFLICTING_CONTENT" }>;

export interface CertificateArchive {
  // Cùng certificateId + cùng nội dung: idempotent.
  // Cùng certificateId + khác nội dung: không tự ghi đè.
  storeOnce(input: ArchiveCertificateInput): Promise<ArchiveReceipt>;
}

export class ArchiveUnavailableError extends Error {
  constructor() {
    super("Certificate archive is temporarily unavailable");
  }
}

export class ArchiveCommitUnknownError extends Error {
  constructor() {
    super("Certificate archive commit status is unknown");
  }
}
```

**Hợp đồng thực tế cần được viết rõ hơn tên method:**

1. `STORED` chỉ khi dữ liệu đã được nhà cung cấp cam kết theo tiêu chuẩn durability của hệ thống.
2. `ALREADY_STORED` chỉ khi có đủ bằng chứng một object thuộc đúng chứng chỉ và có **cùng nội dung** theo phép so sánh đã được quy định.
3. `CONFLICTING_CONTENT` khi cùng logical ID đã có object hợp lệ nhưng nội dung khác.
4. Kết nối lỗi, schema lỗi hoặc commit chưa rõ **không được** đổi thành `ALREADY_STORED`, `CONFLICTING_CONTENT` hay `STORED`.
5. Tên bucket, region, provider object key, ETag vendor và credentials **không** đi vào hợp đồng use case.

Port này không quyết định học viên đủ điều kiện nhận chứng chỉ hay không. **Điều kiện cấp chứng chỉ** vẫn ở use case/domain; input được giả định là PDF của một chứng chỉ đã được xác thực trong workflow.

### 8.2. Chính sách phát hành không được nằm trong adapter

Một quy trình hợp lệ có thể là:

1. Use case xác minh học viên đủ điều kiện và quyền gọi thao tác.
2. Domain cấp một định danh chứng chỉ/issuance nhất quán theo invariant nghiệp vụ.
3. PDF generator adapter tạo tài liệu từ thông tin đã được xác thực.
4. Application gọi `CertificateArchive.storeOnce`, nhận receipt.
5. Workflow ghi/truy xuất trạng thái phát hành và outbox theo cơ chế phù hợp, chỉ thông báo “sẵn sàng” khi các cam kết đã được đáp ứng.

**Lưu ý tính nguyên tử xuyên dịch vụ:** Ghi PDF lên object storage và ghi trạng thái chứng chỉ vào SQL **không tạo một transaction nguyên tử phân tán**. Một use case production cần thiết kế trạng thái trung gian (ví dụ `ISSUING`, `ARCHIVED`), receipt, idempotency, reconciliation và quy trình khôi phục. Adapter lưu trữ có thể che API vendor nhưng không tự giải quyết sự nhất quán giữa SQL, object storage và email.

### 8.3. Quyền sở hữu định danh

`certificateId` là định danh của hệ thống học tập. Dù backend dùng bucket/object key khác, application vẫn nên trả một **logical archive ID** ổn định; adapter ánh xạ logical ID sang key lưu trữ. Không lưu URL tải xuống có thời hạn vào domain như một danh tính vĩnh viễn của chứng chỉ.

## 9. Ví dụ TypeScript: adapter hiện thực hợp đồng trên provider mới

Giả định đã **xác minh** Storage Y có operation conditional create nguyên tử trên một object key, HEAD trả metadata có thể dùng để đối soát và client phân biệt được lỗi chưa rõ commit với lỗi chắc chắn. Nếu những giả định đó không đúng, **không được dùng nguyên implementation này**; cần thêm coordination ở database hoặc đổi chiến lược.

### 9.1. Hợp đồng driver bên ngoài, tách khỏi application port

```ts
// certificates/adapters/storage/storage-y-client.ts
export type StoredObjectInfo = Readonly<{
  sha256Hex: string; // metadata do adapter đã ghi và đối soát
  byteLength: number;
}>;

export type PutIfAbsentReply =
  | Readonly<{ kind: "CREATED" }>
  | Readonly<{ kind: "EXISTS" }>;

export interface StorageYClient {
  putIfAbsent(input: Readonly<{
    key: string;
    bytes: Uint8Array;
    sha256Hex: string;
    byteLength: number;
    contentType: "application/pdf";
  }>): Promise<PutIfAbsentReply>;

  head(key: string): Promise<StoredObjectInfo | null>;
}

export interface PdfDigest {
  // Implementation nằm ở vòng ngoài; hash phải tính trên byte thực.
  sha256Hex(bytes: Uint8Array): Promise<string>;
}

// Hai lỗi kỹ thuật này thuộc adapter.
export class StorageYTemporarilyUnavailableError extends Error {}
export class StorageYCommitIndeterminateError extends Error {}
export class StorageYProtocolError extends Error {}
```

Trong triển khai thật, `StorageYClient` phải ánh xạ chính xác operation/response từ SDK vendor. `putIfAbsent` **không được tự làm** `head(key)` rồi `put(key)` vô điều kiện, vì hai request có thể cùng vượt qua phép kiểm tra và ghi đè.

### 9.2. Adapter áp dụng điều kiện, mapping và lỗi có ngữ nghĩa

```ts
// certificates/adapters/storage/storage-y-certificate-archive.ts
import {
  type CertificateArchive,
  type ArchiveCertificateInput,
  type ArchiveReceipt,
  ArchiveUnavailableError,
  ArchiveCommitUnknownError
} from "../../application/ports/certificate-archive";
import {
  type StorageYClient,
  type PdfDigest,
  StorageYTemporarilyUnavailableError,
  StorageYCommitIndeterminateError,
  StorageYProtocolError
} from "./storage-y-client";

function keyFor(certificateId: string): string {
  // Ví dụ ID đã được domain/application kiểm soát định dạng.
  if (!/^[A-Za-z0-9_-]{1,80}$/.test(certificateId)) {
    throw new Error("Invalid archive certificate ID");
  }
  return "certificates/" + certificateId + ".pdf";
}

export class StorageYCertificateArchive
  implements CertificateArchive {
  constructor(
    private readonly client: StorageYClient,
    private readonly digest: PdfDigest
  ) {}

  async storeOnce(
    input: ArchiveCertificateInput
  ): Promise<ArchiveReceipt> {
    const key = keyFor(input.certificateId);
    // Chụp bản byte ổn định cho cả hash và upload, tránh caller
    // sửa cùng Uint8Array giữa hai thao tác bất đồng bộ.
    const bytes = Uint8Array.from(input.pdfBytes);
    const sha256Hex = await this.digest.sha256Hex(bytes);
    const byteLength = bytes.byteLength;

    try {
      const write = await this.client.putIfAbsent({
        key,
        bytes,
        sha256Hex,
        byteLength,
        contentType: "application/pdf"
      });

      if (write.kind === "CREATED") {
        // Theo contract đã xác minh: CREATED = committed/durable.
        return {
          kind: "STORED",
          archiveId: input.certificateId
        };
      }
      if (write.kind !== "EXISTS") {
        throw new StorageYProtocolError();
      }

      // Provider xác nhận đối tượng tồn tại: phải kiểm tra cùng nội dung,
      // không suy đoán request lặp là an toàn.
      const existing = await this.client.head(key);
      if (existing === null) {
        throw new ArchiveCommitUnknownError();
      }
      if (!/^[a-f0-9]{64}$/.test(existing.sha256Hex) ||
          !Number.isSafeInteger(existing.byteLength) ||
          existing.byteLength < 0) {
        throw new ArchiveUnavailableError();
      }
      if (existing.sha256Hex !== sha256Hex ||
          existing.byteLength !== byteLength) {
        return { kind: "CONFLICTING_CONTENT" };
      }
      return {
        kind: "ALREADY_STORED",
        archiveId: input.certificateId
      };
    } catch (error) {
      if (error instanceof ArchiveCommitUnknownError ||
          error instanceof ArchiveUnavailableError) {
        throw error;
      }
      if (error instanceof StorageYCommitIndeterminateError) {
        throw new ArchiveCommitUnknownError();
      }
      if (error instanceof StorageYTemporarilyUnavailableError ||
          error instanceof StorageYProtocolError) {
        throw new ArchiveUnavailableError();
      }
      // Lỗi lập trình/khác chưa phân loại không được biến thành
      // kết quả nghiệp vụ “đã lưu” hoặc “trùng nội dung”.
      throw error;
    }
  }
}
```

### 9.3. Đọc ví dụ này như một hợp đồng, không như một SDK đã sẵn có

Ví dụ cố tình tách `StorageYClient` khỏi interface application để người học nhìn thấy **chỗ cần xác minh với vendor**:

- `putIfAbsent` có thật là **nguyên tử** không?
- `CREATED` có thật bảo đảm object đã durable và metadata đã cam kết không?
- `head` có thể đọc metadata ngay sau khi object tồn tại không?
- Metadata `sha256Hex` do adapter quản lý có thể bị sửa độc lập với content không?
- Trường hợp provider timeout sau commit được phân biệt bằng lỗi nào?
- Provider có cam kết tính toàn vẹn dữ liệu/chống overwrite cần thiết không?

Ở một sản phẩm có yêu cầu toàn vẹn mạnh, chỉ so metadata do adapter từng ghi **chưa đủ** nếu provider cho phép metadata hoặc bytes bị sửa độc lập. Cần đối soát checksum thực, object immutability/versioning và quyền chỉnh sửa để bảo đảm rằng cùng ID thật sự tương ứng với cùng PDF.

Nếu Storage Y **không có conditional create** phù hợp, không được giả lập bằng một cặp `HEAD` rồi `PUT` cạnh tranh. Có thể dùng một bản ghi có unique constraint/CAS ở SQL làm điểm phối hợp, lưu trạng thái đang upload và đối soát file; thiết kế lại workflow trước khi khẳng định vẫn đáp ứng `CertificateArchive.storeOnce`.

Việc copy `Uint8Array` trong ví dụ bảo đảm cùng một bộ byte được dùng để tính hash và upload, nhưng cũng tốn thêm bộ nhớ. Với chứng chỉ lớn hoặc luồng streaming, implementation cần cơ chế **snapshot/stream bất biến, checksum và backpressure** có giới hạn tài nguyên tương đương; không giữ toàn bộ file trong memory chỉ để làm đúng giao diện mẫu.

### 9.4. Lỗi “commit chưa rõ” khác với xung đột

Khi request upload đã gửi, connection đứt trước khi trả result, object **có thể đã được lưu**. Adapter không nên trả `CONFLICTING_CONTENT` hay `STORED` khi chưa có bằng chứng. `ArchiveCommitUnknownError` cho phép application đưa yêu cầu vào trạng thái cần **reconcile**, dùng logical ID/idempotency key để kiểm tra lại.

Chuyển đổi provider có thể làm **tỷ lệ trạng thái chưa rõ** thay đổi; cần đo và thiết kế phục hồi, không che nó bằng retry vô hạn.

## 10. Composition root là điểm chuyển nhà cung cấp

Nếu các port giữ nguyên, việc chọn adapter nên nằm ở composition root hoặc cơ chế wiring tương đương.

```ts
// bootstrap/certificate-wiring.ts — minh họa lắp ghép
import { type CertificateArchive } from
  "../certificates/application/ports/certificate-archive";
import { StorageYCertificateArchive } from
  "../certificates/adapters/storage/storage-y-certificate-archive";

export function buildArchive(
  config: Readonly<{ provider: "storage-x" | "storage-y" }>,
  clients: Readonly<{
    storageX: StorageXClient;
    storageY: StorageYClient;
    digest: PdfDigest;
  }>
): CertificateArchive {
  if (config.provider === "storage-y") {
    return new StorageYCertificateArchive(
      clients.storageY,
      clients.digest
    );
  }
  return new StorageXCertificateArchive(
    clients.storageX,
    clients.digest
  );
}
```

Các class `StorageXClient` và `StorageXCertificateArchive` là **khái niệm minh họa** cho implementation hiện hữu; không có sẵn trong ví dụ. Ý chính: **application nhận `CertificateArchive`**, không biết cờ `provider`; composition root chịu trách nhiệm chọn và cấu hình concrete implementation.

### 10.1. Không biến flag thành nhánh nghiệp vụ ở domain

Phản ví dụ:

```ts
// KHÔNG NÊN: domain/use case biết tên cloud provider.
if (process.env.STORAGE_PROVIDER === "storage-y") {
  await storageYSdk.put(...);
} else {
  await storageXSdk.upload(...);
}
```

Thứ tự khởi tạo client, credentials, region, connection pool, retry config, shutdown hooks và health checks là trách nhiệm **bootstrap/infrastructure**. Nếu phải thử hai provider cùng lúc trong migration, có thể có **composite adapter** ở vòng ngoài, nhưng phải định nghĩa semantics khi một phía thành công và phía kia thất bại — không giả vờ hai thao tác ngoài hệ thống được commit nguyên tử.

### 10.2. Kiểm tra đường phụ thuộc, không chỉ constructor

Một yêu cầu review tốt:

- Từ `domain/` và `application/`, có import trực tiếp `StorageYClient` hoặc framework router không?
- Port có trả về response type của provider mới không?
- Có production code test bằng cách bắt buộc khởi tạo cloud SDK trong unit test domain không?
- Có dependency inversion thật hay chỉ đổi tên class adapter?

Có thể dùng import-boundary linting hoặc dependency graph trong CI. Dù dùng container DI hay lắp bằng constructor, **hướng import** vẫn phải đúng.

## 11. Biến các giả định thành contract tests

Khi nâng cấp framework hoặc đổi vendor, unit test core giữ nguyên là **một tín hiệu tốt nhưng chưa đủ**. Ta phải chứng minh implementation mới **giữ được hành vi của các port** bằng test không phụ thuộc private method của SDK.

### 11.1. Test matrix theo cấp

| Cấp test | Nâng HTTP framework | Đổi Storage X → Y |
| --- | --- | --- |
| **Domain unit** | Quy tắc cấp chứng chỉ không bị chỉnh sai | Quy tắc cấp chứng chỉ giữ nguyên |
| **Use-case unit** | Input/output ports và phân loại result không đổi | Use case xử lý `STORED/ALREADY_STORED/CONFLICTING_CONTENT` đúng |
| **Adapter unit** | Parse request, status, header, mapping lỗi | Chuyển client reply/metadata/lỗi đúng |
| **Contract test** | Endpoint có response và bảo mật đúng contract | `storeOnce` giữ tính duy nhất/không overwrite trên Y |
| **Integration** | Router, middleware, async errors, streaming với runtime mới | Client thật, IAM, checksum, timeout và retrieval |
| **Concurrency/fault** | Request bị hủy, kết nối ngắt | Hai conditional creates, commit unknown, duplicate/reconciliation |
| **E2E** | Học viên đăng nhập, tải chứng chỉ qua web/mobile | Phát hành và tải chứng chỉ thật qua Y |
| **Operational smoke** | Startup, readiness, shutdown, tracing | Secrets, network policy, metrics, retry, backup/restore |

**Cùng một test suite nên chạy với cả implementation cũ và mới** nếu có thể. Khi test chung cho `CertificateArchive` pass trên X nhưng fail trên Y, đó là bằng chứng hợp đồng hoặc implementation khác nhau, không chỉ là “chưa mock đúng”.

### 11.2. Unit test adapter bằng client giả

Ví dụ sau không sử dụng SDK cụ thể. Nó kiểm tra adapter hiểu đúng hợp đồng `putIfAbsent` và `head`:

```ts
// certificates/adapters/storage/storage-y-certificate-archive.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  ArchiveCommitUnknownError
} from "../../application/ports/certificate-archive";
import {
  type PdfDigest,
  type StorageYClient,
  type StoredObjectInfo,
  StorageYCommitIndeterminateError
} from "./storage-y-client";
import {
  StorageYCertificateArchive
} from "./storage-y-certificate-archive";

// Fake digest có tính quyết định, KHÔNG phải SHA-256 thật.
const fakeDigest: PdfDigest = {
  sha256Hex: async (bytes) =>
    bytes[0] === 1 ? "a".repeat(64) : "b".repeat(64)
};

class FakeStorageYClient implements StorageYClient {
  private readonly objects = new Map<string, StoredObjectInfo>();
  putCalls = 0;

  async putIfAbsent(input: {
    key: string;
    bytes: Uint8Array;
    sha256Hex: string;
    byteLength: number;
    contentType: "application/pdf";
  }) {
    this.putCalls++;
    if (this.objects.has(input.key)) {
      return { kind: "EXISTS" } as const;
    }
    this.objects.set(input.key, {
      sha256Hex: input.sha256Hex,
      byteLength: input.byteLength
    });
    return { kind: "CREATED" } as const;
  }

  async head(key: string): Promise<StoredObjectInfo | null> {
    return this.objects.get(key) ?? null;
  }
}

test("cùng ID và PDF: request lặp được nhận diện", async () => {
  const client = new FakeStorageYClient();
  const archive = new StorageYCertificateArchive(client, fakeDigest);
  const input = {
    certificateId: "cert-11",
    pdfBytes: new Uint8Array([1, 2, 3])
  };

  assert.deepEqual(await archive.storeOnce(input), {
    kind: "STORED", archiveId: "cert-11"
  });
  assert.deepEqual(await archive.storeOnce(input), {
    kind: "ALREADY_STORED", archiveId: "cert-11"
  });
  assert.equal(client.putCalls, 2);
});

test("cùng ID nhưng PDF khác: không ghi đè", async () => {
  const client = new FakeStorageYClient();
  const archive = new StorageYCertificateArchive(client, fakeDigest);
  await archive.storeOnce({
    certificateId: "cert-11",
    pdfBytes: new Uint8Array([1, 2])
  });

  assert.deepEqual(await archive.storeOnce({
    certificateId: "cert-11",
    pdfBytes: new Uint8Array([2, 3])
  }), { kind: "CONFLICTING_CONTENT" });
});

test("commit chưa rõ không được trả STORED giả", async () => {
  const unstable: StorageYClient = {
    putIfAbsent: async () => {
      throw new StorageYCommitIndeterminateError();
    },
    head: async () => null
  };
  const archive = new StorageYCertificateArchive(
    unstable, fakeDigest
  );

  await assert.rejects(
    archive.storeOnce({
      certificateId: "cert-11",
      pdfBytes: new Uint8Array([1])
    }),
    ArchiveCommitUnknownError
  );
});
```

**Đừng nhầm các test trên với chứng minh storage Y thật atomic.** Fake sử dụng `Map` trong một process; nó không mô phỏng hai service instance cạnh tranh, timeout sau commit, consistency của metadata hoặc chính sách IAM. Những cam kết đó phải được test ở provider/adapter thật.

### 11.3. Contract test chung cho Storage X và Storage Y

Một test suite dùng factory trả về `CertificateArchive` trên môi trường isolated và kiểm chứng cùng invariant:

```ts
// Pseudocode test harness: mỗi provider implementation phải
// tạo namespace/bucket thử nghiệm riêng và dọn dữ liệu.
function archiveContractSuite(
  name: string,
  createFixture: () => Promise<ArchiveTestFixture>
) {
  test(name + ": một ID không bị ghi đè", async () => {
    const fixture = await createFixture();
    try {
      const a = fixture.pdf([1, 2, 3]);
      const b = fixture.pdf([5, 6, 7]);

      const first = await fixture.archive.storeOnce({
        certificateId: fixture.uniqueId,
        pdfBytes: a
      });
      const second = await fixture.archive.storeOnce({
        certificateId: fixture.uniqueId,
        pdfBytes: b
      });

      assert.equal(first.kind, "STORED");
      assert.equal(second.kind, "CONFLICTING_CONTENT");
      await fixture.assertStoredBytes(fixture.uniqueId, a);
    } finally {
      await fixture.cleanup();
    }
  });
}

// archiveContractSuite("Storage X", xFixture);
// archiveContractSuite("Storage Y", yFixture);
```

Đoạn trên **không chạy độc lập** vì `ArchiveTestFixture`, `fixture.pdf` và các factory là những phần test harness dự án phải xây. Test khi chạy với provider Y cần được giới hạn chi phí, quyền xóa test data và tránh dùng bucket production.

### 11.4. Bổ sung test concurrency thật

| Kịch bản | Cần chứng minh |
| --- | --- |
| Hai request **cùng ID, cùng byte** | Không overwrite; receipt hợp lệ; object cuối đúng |
| Hai request **cùng ID, byte khác nhau** | Chỉ một nội dung được giữ; request còn lại không báo STORED |
| Timeout trước lệnh gửi | Không khẳng định đã lưu; retry theo contract |
| Timeout **sau** thao tác có thể commit | Không trả “chắc chắn chưa lưu”; reconciliation hoạt động |
| Metadata HEAD chậm/không có ngay | Không coi là object không tồn tại rồi overwrite |
| Object lớn/multipart | Không báo durable trước khi finalize; phát hiện checksum sai |
| Quyền truy cập sai | Không lộ file qua URL/bucket public |
| Throttling/429 hoặc lỗi tương đương | Backoff được kiểm soát, không retry storm |

### 11.5. Test HTTP framework sau khi upgrade

Một bộ integration test cần gửi request **qua framework thật** và xác minh:

```text
GET /certificates/cert-11 với principal hợp lệ
  → response của contract công khai, không lộ object key

GET /certificates/cert-11 khi thiếu token
  → 401, KHÔNG gọi use case có quyền truy cập

GET /certificates/cert-11 của học viên khác
  → bị từ chối theo policy; không rò rỉ metadata

POST body JSON sai hoặc vượt kích thước
  → lỗi giao thức phù hợp; không đi vào use case

Interactor ném lỗi không dự kiến
  → global error handler xử lý; không lộ stack trace

Client ngắt kết nối giữa khi tải PDF
  → stream được dọn tài nguyên; không giữ connection vô hạn
```

Trong test, cần dùng auth middleware thật hoặc test double được kiểm soát rõ, rồi có test security integration riêng. **Test controller bằng fake principal không chứng minh framework đã xác thực token đúng.**

## 12. Đổi storage có dữ liệu cũ: thiết kế migration trước khi cutover

Đổi vendor không chỉ thay chỗ **ghi dữ liệu mới**. Hệ thống còn lưu những chứng chỉ đã phát hành, link cũ, bản ghi metadata và event lịch sử. Một bản migration phải trả lời:

- Có bao nhiêu object? Tổng byte, kích thước lớn nhất, số lượng theo region/tenant?
- Object key có ổn định hoặc chứa thông tin nhạy cảm không?
- Metadata, content type, encryption, retention có cần giữ?
- SHA-256/checksum nguồn nào được tin và có cần tính lại?
- Các PDF còn được ghi lên X trong lúc đang copy không?
- Nếu cắt chuyển giữa chừng, nơi nào là **source of truth**?
- Có thể trở về X sau khi đã có ghi mới trên Y không?
- Có yêu cầu pháp lý hoặc bảo mật đối với nơi dữ liệu được chuyển đến không?

### 12.1. Ba chiến lược phổ biến

| Phương án | Lợi thế | Rủi ro/giới hạn | Khi xem xét |
| --- | --- | --- | --- |
| **Maintenance window / đóng ghi ngắn hạn** | Dễ định nghĩa snapshot và kiểm đếm | Gián đoạn tính năng, khó với dataset lớn | Khối lượng nhỏ và có khoảng dừng được chấp nhận |
| **Copy nền + catch-up** | Giảm thời gian cắt chuyển, copy dữ liệu lớn theo đợt | Cần theo dõi thay đổi mới và đối soát | Sản phẩm phải tiếp tục hoạt động |
| **Read fallback hoặc dual-read tạm thời** | Có thể đọc từ X khi Y chưa có file | Phức tạp về consistency, latency, quyền, logging | Migration nhiều giai đoạn với chính sách ưu tiên rõ |

**Dual-write** (ghi cả X và Y) có thể hữu ích để kiểm chứng, nhưng không nguyên tử giữa hai dịch vụ. Nếu một bên thành công, bên kia thất bại, workflow phải có trạng thái **partial**, retry/reconcile và nguồn sự thật được xác định. Không được báo `STORED` theo port cũ nếu lời hứa của port đòi cả hai hoàn thành mà thực tế chỉ một bên đã commit.

### 12.2. Một state machine migration cho mỗi certificate

Có thể lưu metadata migration riêng, không nhét cờ provider vào domain entity:

```mermaid
stateDiagram-v2
    [*] --> X_ONLY
    X_ONLY --> COPYING: Bắt đầu sao chép
    COPYING --> VERIFIED_ON_Y: Checksum + metadata + access pass
    COPYING --> COPY_FAILED: Copy/check lỗi
    COPY_FAILED --> COPYING: Retry có kiểm soát
    VERIFIED_ON_Y --> Y_PRIMARY: Cutover được phép
    Y_PRIMARY --> CLEANUP_ELIGIBLE: Hết thời hạn fallback
    CLEANUP_ELIGIBLE --> [*]: Dọn X theo retention policy
```

Các tên state chỉ là ví dụ. Một object được đánh dấu `VERIFIED_ON_Y` cần **bằng chứng**: byte/checksum khớp, metadata cần thiết đủ, quyền đọc đúng, retention được cấu hình. Không chỉ dựa vào việc SDK trả “upload success”.

### 12.3. Copy không được bỏ sót object mới

Với copy nền, một snapshot object list ở T0 có thể bỏ sót chứng chỉ phát hành ở T1. Một quy trình an toàn cần:

1. Inventory ban đầu và chọn cách track changes (event log/outbox, version/timestamp đáng tin hoặc một cơ chế phát hiện khác).
2. Copy dữ liệu theo batch, giới hạn throughput để không làm gián đoạn production.
3. Kiểm checksum, metadata và access trên Y.
4. Chạy catch-up cho object mới/sửa sau snapshot, có dấu mốc nhất quán.
5. Tại cutover, kiểm tra **backlog về 0 hoặc ở ngưỡng được chấp nhận rõ** và read policy không bỏ dữ liệu.
6. Sau cutover tiếp tục đối soát độc lập; chưa xóa X trước khi tiêu chí retention/rollback được đáp ứng.

Nếu source X cho phép overwrite, cần xử lý phiên bản object hoặc checksum để tránh copy bản cũ sau khi bản mới đã phát hành. Chỉ dùng timestamp “last modified” không chắc đủ nếu nhiều bản/cơ chế đồng hồ khác nhau.

### 12.4. Không tự động suy ra rollback là chỉ đổi cờ

Trước cutover, rollback có thể đơn giản là tiếp tục đọc/ghi X. Sau khi đã ghi PDF mới lên Y, việc đổi cờ về X có thể khiến **chứng chỉ mới biến mất khỏi view** vì X chưa chứa chúng.

Vì vậy, kế hoạch rollback phải chỉ rõ:

- Có một chiều đồng bộ ngược Y → X không?
- Có giữ X ghi song song và đối soát không?
- Khi rollback, người dùng có bị chặn tính năng phát hành trong lúc catch-up không?
- Có ngưỡng dữ liệu mới khiến rollback không còn an toàn không?
- Ai có quyền chấp thuận forward fix thay vì rollback?

**Rollback của code, rollback của traffic và rollback của dữ liệu là ba công việc khác nhau.** Một lệnh deploy lại phiên bản cũ không khôi phục được object đã ghi thiếu ở storage cũ.

## 13. Nâng framework an toàn: thử tương thích và triển khai từng nấc

Một nâng cấp framework có thể thực hiện theo các nấc:

1. Chốt mục tiêu kỹ thuật, phiên bản runtime, plugin/middleware tương thích, ngày phải hoàn thành và chính sách bảo mật.
2. Chạy CI/build với framework mới **không đổi nghiệp vụ**; sửa lỗi compile/lint ở vòng ngoài.
3. Chạy unit suite cho domain/application để chứng minh chính sách còn ổn.
4. Chạy HTTP contract/security tests với router, middleware và serialization mới.
5. Chạy load/fault tests cho routes trọng yếu và streaming/upload nếu có.
6. Triển khai canary hoặc môi trường shadow phù hợp; tránh thực thi side effect hai lần khi shadow traffic.
7. Đo error rate, p95 latency, memory, authentication failures, request cancellation và tracing.
8. Tăng traffic theo từng nấc khi tiêu chí đạt; rollback **ứng dụng/runtime** nếu tín hiệu xấu.

### 13.1. Canary không có nghĩa mọi lỗi đều tự phát hiện

Một tỷ lệ canary nhỏ có thể không gặp:

- Request multipart lớn.
- Session cũ của người dùng chưa đăng xuất.
- Một tổ hợp quyền role/tenant hiếm.
- Route deep link ít truy cập.
- Một loại lỗi mạng chỉ xuất hiện khi tải file từ vùng địa lý khác.

Vì vậy, **canary bổ sung cho contract/fault tests**, không thay được danh sách tương thích có chủ đích. Chỉ số tổng thể “HTTP 2xx vẫn cao” có thể che một route bảo mật bị sai nếu không có metric theo endpoint và nhóm lỗi.

### 13.2. Khi nào cần tách hai dự án migration?

Nâng HTTP framework **đồng thời** đổi storage provider làm tăng số biến thay đổi. Nếu triển khai cùng release mà xảy ra lỗi tải chứng chỉ, khó biết do router/streaming, IAM, signed URL hay data migration.

Một cách giảm rủi ro:

- Giữ storage cũ, nâng framework và xác minh HTTP contract trước.
- Sau khi ổn định, đổi adapter/storage theo các pha có kiểm soát.

Tuy nhiên, khi có deadline phụ thuộc hoặc ràng buộc runtime, nhóm có thể cần phối hợp. Khi đó phải có **test matrix tổ hợp** và rollback từng chiều, không chỉ một cờ “migrate all”.

## 14. Bảo mật, quyền riêng tư và tuân thủ trong impact assessment

Không có lý do nào để xem security là phần “sẽ kiểm sau” chỉ vì thay đổi nằm ở vòng ngoài. Trong hệ thống lưu chứng chỉ, PDF có thể chứa họ tên và thông tin học tập.

### 14.1. Checklist bảo mật dành cho framework upgrade

- Middleware xác thực vẫn chạy trước route có dữ liệu riêng tư.
- Không thể giả principal bằng header/body do client gửi.
- Session cookie, CSRF/CORS, SameSite/Secure/HttpOnly giữ chính sách cần thiết.
- JSON/body parser giới hạn kích thước và không chấp nhận định dạng ngoài contract.
- Global error handler không lộ stack trace, nội bộ SQL hoặc secret.
- Tầng streaming/download không mở path traversal hay bypass authorization.
- Không mất audit trail, correlation ID và rate limiting ở các endpoint nhạy cảm.

### 14.2. Checklist bảo mật dành cho provider mới

- Bucket/container mặc định private; quyền runtime được giới hạn tối thiểu.
- IAM/service identity/role binding và key rotation có quy trình rõ.
- Encryption in transit/at rest và key ownership đáp ứng yêu cầu.
- Signed URL được tạo **sau khi** use case đã xác minh quyền; TTL và scope được giới hạn.
- URL ký, token và metadata nhạy cảm không bị log vào telemetry.
- Lifecycle/retention không tự xóa tài liệu trước hạn hoặc lưu quá hạn được phép.
- Có bằng chứng vị trí lưu trữ/replication phù hợp ràng buộc dữ liệu.
- Bản sao thử nghiệm và migration được quản lý quyền, không gửi dữ liệu thật vào môi trường test không phù hợp.

### 14.3. Không coi signed URL là quyền nghiệp vụ

Signed URL thường là **khả năng truy cập kỹ thuật trong thời hạn nhất định**. Nó không xác định học viên có quyền xem chứng chỉ ngay từ đầu. Use case/controller phải xác minh quyền theo identity và chính sách sản phẩm **trước khi** cấp URL. Một URL đã phát có thể tiếp tục được dùng cho đến khi hết hạn theo khả năng provider; cần thiết kế TTL/revocation phù hợp yêu cầu.

Không lưu signed URL có thời hạn như khóa định danh bền vững trong domain. Lưu logical certificate ID và tạo URL ở adapter giao diện/hạ tầng khi cần.

## 15. So sánh chi phí và năng lực phi chức năng

Một provider mới có thể có cùng tính năng cơ bản nhưng khác ở **chi phí và đặc tính vận hành**. Không chỉ so chi phí mỗi GB lưu trữ:

```text
Tổng chi phí kỳ đánh giá
  = lưu trữ dữ liệu hiện hữu và dữ liệu mới
  + số lượt đọc/ghi/list/metadata request
  + băng thông tải ra / liên vùng
  + replication, backup, encryption và observability
  + chi phí vận hành/hỗ trợ
  + chi phí một lần để copy, xác minh và cắt chuyển
  + rủi ro downtime hoặc cần rollback (phải đánh giá riêng)
```

Các hạng mục là khung đánh giá, không phải công thức kế toán duy nhất. Giá, hạn mức và chính sách egress có thể thay đổi; nhóm phải tra **đúng region, tier, thời hạn và hợp đồng hiện hành** trước khi ra quyết định mua hoặc cắt chuyển.

### 15.1. Đo theo workload thật

Thay vì “provider Y có thông số cao hơn”, hãy đo:

| Đặc tính | Thử nghiệm cần làm |
| --- | --- |
| **Upload latency p50/p95/p99** | PDF nhỏ, trung bình, lớn; tải bình thường và giờ cao điểm |
| **Download time** | Người học từ vùng địa lý sử dụng thật và qua CDN nếu có |
| **Throughput** | Nhiều worker cùng phát hành chứng chỉ |
| **Retry amplification** | Mất kết nối/throttling có làm số request tăng quá mạnh? |
| **Memory/CPU app** | SDK có buffer file toàn bộ hay hỗ trợ streaming? |
| **Quota/concurrency** | Giới hạn request và connections khi migration chạy song song production |
| **Recovery time** | Phục hồi object hoặc metadata khi cấu hình nhầm/xóa nhầm |
| **Observability** | Request IDs, error categories và latency có truy vết được? |

SLO phải dựa trên **đường đi end-to-end** mà người dùng cảm nhận, không chỉ latency của một request SDK. Ví dụ việc tải chứng chỉ gồm xác thực, tìm metadata trong SQL, tạo URL, truy xuất file, có thể qua CDN; giảm thời gian `PUT` không đảm bảo giảm thời gian người học tải PDF.

### 15.2. Data residency và “lock-in”

Khả năng xuất dữ liệu, metadata và cấu hình bảo mật là thành phần quan trọng của chi phí thoát vendor. Một service có giá lưu trữ thấp nhưng khó bulk export hoặc không cho bảo toàn metadata/retention có thể tạo chi phí migration lớn sau này.

Trong Clean Architecture, **port nhỏ và trung lập** giúp giảm lock-in ở mã nguồn; nhưng dữ liệu, định dạng sao lưu, chính sách IAM và quy trình vận hành vẫn là những điểm cần thiết kế khả năng di chuyển.

### 15.3. Không thêm abstraction chỉ vì có thể đổi cloud

Một wrapper cho từng lệnh SDK có thể làm tăng lượng mã mà không bảo vệ use case. Chỉ tạo port cho **khả năng có ý nghĩa của ứng dụng**, ví dụ “lưu PDF chứng chỉ một lần”, chứ không sao chép toàn bộ danh sách `listBuckets()`, `setAcl()`, `getObjectTagging()` vào application.

Nếu một tính năng provider đặc biệt là lý do sản phẩm chọn vendor, có thể cô lập nó trong adapter hoặc một port hẹp. Không buộc mọi nhà cung cấp giả vờ hỗ trợ khả năng mà họ không có; đó là **trừu tượng hóa sai**, khó phát hiện hơn phụ thuộc trực tiếp.

## 16. Quan sát và xử lý lỗi sau rollout

Một migration có thể pass test nhưng chỉ lỗi khi gặp traffic, dữ liệu hoặc quyền production. Do đó đánh giá tác động cần có **metrics, logs, traces và runbook** từ trước khi bật traffic.

### 16.1. Lỗi cần phân loại thay vì gom vào một nhãn

| Sự cố | Ví dụ | Ứng xử đúng |
| --- | --- | --- |
| **Validation/request** | ID chứng chỉ sai định dạng | 400 hoặc lỗi contract, không gọi storage |
| **Authorization** | User không sở hữu chứng chỉ | Từ chối theo policy, không cấp URL |
| **Business conflict** | ID đã có PDF với byte khác | Kết quả `CONFLICTING_CONTENT`, không overwrite |
| **Storage unavailable** | Throttling/timeout trước hoặc trong request | Lỗi hạ tầng, retry có giới hạn khi an toàn |
| **Commit unknown** | Đứt mạng sau khi upload có thể hoàn tất | Đối soát; không khẳng định STORED/NOT_STORED |
| **Data corruption** | Checksum không khớp hoặc metadata hỏng | Chặn công bố, điều tra, phục hồi |
| **Framework binding** | Route không còn được match đúng | HTTP contract test/canary, rollback hoặc fix |
| **Security regression** | Middleware auth bị bypass | Stop rollout ngay, khoanh vùng và khắc phục |
| **Migration lag** | Object chưa có trên Y | Read policy/fallback có giám sát và catch-up |

**Rủi ro lớn:** nếu code mới bắt `catch (_) { return null; }` khi storage timeout, use case có thể hiểu “không tồn tại” rồi thử phát hành lại, tạo kết quả sai. Phải chuẩn hóa lỗi kỹ thuật thành error type khác với kết quả hợp lệ âm tính.

### 16.2. Metrics đề xuất

- HTTP request success/error rate **theo route**, phân biệt 4xx nghiệp vụ và 5xx hạ tầng.
- Authentication reject rate, 401/403 spikes sau nâng framework.
- p95/p99 latency của route xem/tải chứng chỉ; số request bị cancel.
- Storage `putIfAbsent` success/existing/conflict/unknown commit.
- Lượng object đang chờ migration; byte chưa xác minh; checksum mismatch.
- Tỷ lệ fallback đọc X và lượng read miss trên Y.
- Retry rate và timeout theo provider/operation, không gộp mọi SDK error.
- Số certificate ở trạng thái cần reconcile, tuổi của bản ghi lâu nhất.
- Chi phí request/egress và throughput khi copy batch.
- Worker backlog, outbox lag và số lần gửi lại event.

Không log bytes PDF, token, signed URL hoặc dữ liệu cá nhân chỉ để đếm metrics. Sử dụng identifier/trace reference theo chính sách privacy và retention đã được phê duyệt.

### 16.3. Runbook xử lý sự cố

Một runbook ngắn nên có:

1. Dấu hiệu nào buộc **dừng tăng traffic** ngay?
2. Ai có quyền tắt tính năng phát hành, chuyển read path hoặc rollback runtime?
3. Khi lỗi chỉ ở storage Y, có thể đọc file đã xác minh từ X không?
4. Nếu commit chưa rõ, ai chạy reconciliation và bằng chứng nào xác nhận trạng thái?
5. Làm sao tránh retry tự động tạo side effect trùng?
6. Metrics nào chứng minh lỗi đã hết và dữ liệu đã đồng bộ?
7. Điều kiện nào cho phép bật lại và khi nào phải báo sự cố bảo mật?

Một nút “rollback” nhưng không có runbook với dữ liệu mới trên Y **không phải kế hoạch phục hồi hoàn chỉnh**.

## 17. Go/no-go gates: quyết định dựa trên bằng chứng

Không nên cắt chuyển chỉ vì đến ngày release. Có thể đặt **các cổng quyết định**:

### Gate A — Hợp đồng và Dependency Rule

- Không có SDK/framework type mới lọt vào domain/application.
- Những output ports quan trọng được định nghĩa theo nhu cầu use case.
- Không thiếu khả năng thiết yếu: conditional write, checksum, permission, durability.
- Các ngoại lệ vendor được phân loại thành lỗi application có nghĩa.

### Gate B — Chức năng, bảo mật và nhất quán

- Domain/use-case tests giữ nguyên hành vi nghiệp vụ.
- HTTP framework integration tests pass trên runtime/route/middleware mới.
- Storage Y contract tests pass, gồm ghi cùng ID song song và commit unknown.
- Authentication, tenant isolation, signed URL và retention được xác minh.
- Không có migration object nào chưa đối soát mà read path vẫn tuyên bố sẵn sàng.

### Gate C — Dữ liệu và vận hành

- Inventory dữ liệu nguồn hoàn chỉnh và có cơ chế catch-up.
- Checksum và metadata của object đã copy đạt ngưỡng chấp nhận rõ ràng.
- Logs/metrics/traces, alerting, secret rotation và backup/restore sẵn sàng.
- Runbook rollback/forward fix có người chịu trách nhiệm.
- Chi phí/latency/capacity đáp ứng tiêu chí đã thống nhất.

### Gate D — Rollout thực tế

- Canary đủ đa dạng request/tenant/file size.
- Không phát hiện regression bảo mật hay sai invariant.
- Error rate, p95 latency và reconciliation lag trong giới hạn cho phép.
- Có người trực vận hành trong thời gian cutover và kế hoạch theo dõi sau đó.

**Ví dụ quyết định:** nếu Storage Y chưa chứng minh được conditional create nguyên tử, **không thể ghi “Gate B PASS”** chỉ vì test upload một tệp thành công. Cần đổi thiết kế hoặc chọn provider khác trước khi cutover.

## 18. Bảng đánh giá tác động điền mẫu

Giả định nhóm đã khảo sát các thành phần sau; những dữ kiện chưa xác minh được ghi nguyên trạng:

| Thành phần | Thay đổi dự kiến | Ảnh hưởng | Bằng chứng cần có | Hành động |
| --- | --- | --- | --- | --- |
| HTTP router | Framework mới và runtime tương thích | Route/headers có thể khác | API contract test | Adapt binding + canary |
| Authentication middleware | Plugin cập nhật | Nguy cơ thay đổi trust boundary | Security integration test | Không rollout nếu 401/403 sai |
| Async error handler | Cách propagate lỗi có thể thay | Lộ 500/stack hoặc request treo | Fault injection | Update global handler |
| Use case cấp chứng chỉ | Giữ contract | **Không cần đổi theo kế hoạch** | Unit test và dependency scan | Freeze business behavior |
| CertificateArchive port | Yêu cầu atomic storeOnce | Nguy cơ adapter không đáp ứng | Capability review + concurrent contract tests | Block hoặc thiết kế coordination |
| Storage adapter | SDK X → SDK Y | Thay API, lỗi, metadata | Unit + integration | Viết implementation riêng |
| Object metadata | Chuyển checksum/retention | Sai toàn vẹn hoặc mất retention | Readback + audit | Migration mapping |
| Dữ liệu cũ | Copy X → Y | Mất object mới/đối soát thiếu | Reconciliation report | Copy + catch-up |
| Signed URL | Ký bằng Y | Quyền, TTL, domain khác | Access/expiry test | URL adapter + policy review |
| CI/CD | Runtime và secrets mới | Build/deploy/startup có thể lỗi | Build matrix + smoke test | Update pipeline |
| Observability | Metrics và traces theo provider | Không thấy lỗi cutover | Dashboard drill | Instrument trước migration |
| Rollback | Data có thể chỉ có trên Y | Code rollback không đủ | Restore rehearsal | Reverse sync/fallback plan |

Bảng này là **mẫu đánh giá**, không phải biên bản đã xác nhận Storage Y cụ thể. Owner của từng dòng phải cung cấp bằng chứng theo sản phẩm/version thật trước khi đổi trạng thái từ “chưa xác minh” sang “đạt”.

### 18.1. Phân loại tác động để không sửa nhầm vòng

Mỗi dòng nên được gán một loại thay đổi:

- **Adapter-only:** chỉ đổi integration ở vòng ngoài; port semantic được giữ.
- **Bootstrap/config:** thay cách xây dựng phụ thuộc, secrets, deployment.
- **Data migration:** thay state tồn tại bên ngoài chương trình.
- **Public API change:** tác động tới client, cần versioning/compatibility và truyền thông.
- **Port contract change:** do capability thực tế hoặc nhu cầu ứng dụng đổi, cần cập nhật test/use case có chủ đích.
- **Domain policy change:** có yêu cầu nghiệp vụ mới, không được trá hình như sửa framework.

Đây là phân loại **lý do thay đổi**, không phải tên thư mục. Một dòng có thể ảnh hưởng nhiều loại, nhưng việc chỉ rõ giúp reviewer hỏi đúng chuyên môn và kiểm soát phạm vi.

## 19. Ghi quyết định kiến trúc (ADR) ngắn gọn

Với thay đổi lớn, nên ghi một **Architecture Decision Record** đủ để người sau hiểu vì sao chọn phương án. Một ADR có thể gồm:

**Tiêu đề:** Chuyển lưu trữ PDF chứng chỉ sang Storage Y, giữ `CertificateArchive` port.

**Bối cảnh:** Storage X có ràng buộc chi phí/vị trí lưu trữ; yêu cầu nghiệp vụ không thay đổi. Dataset chứa tài liệu cá nhân và trạng thái phát hành đã lưu trong SQL.

**Phương án:**

1. Giữ X, chỉ cập nhật chính sách vận hành.
2. Đổi sang Y bằng adapter cùng hợp đồng, copy nền và đối soát.
3. Dùng SQL làm authority cho idempotency khi Y không có atomic conditional create.

**Tiêu chí:** bảo vệ tính duy nhất, durability, quyền truy cập, data residency, chi phí dài hạn, khả năng thoát vendor, độ phức tạp vận hành và khả năng rollback.

**Quyết định có điều kiện:** chỉ chọn phương án 2 nếu Y chứng minh được các cam kết của port và kế hoạch migration đạt các gate. Nếu không, chọn phương án 3 hoặc hoãn. **Không tuyên bố đã chọn** khi capability còn chưa xác minh.

**Hệ quả:** viết storage adapter mới, test provider, migration/catch-up, dashboard và runbook; domain/use case giữ nguyên nếu contract không đổi. Nếu cần đổi port, phải có ADR cập nhật về thay đổi ngữ nghĩa.

**Các câu hỏi còn mở:** conditional create, HEAD consistency, checksum thực, legal retention, quota và chi phí egress. Gán owner/ngày cần kết luận, không để “TBD” vĩnh viễn.

### 19.1. Khi nào cần quyết định khác?

Nếu tổ chức thay luôn **chính sách cấp chứng chỉ** từ “một chứng chỉ cho mỗi lượt học đủ điều kiện” thành “một chứng chỉ theo mỗi kỳ đánh giá”, đó là **quyết định domain**: ID/invariant có thể thay, test use case phải cập nhật. Không ghi chung thay đổi đó dưới nhãn “migrate storage”; việc tách ADR giúp xác định trách nhiệm và nguyên nhân regression.

## 20. Bài tập thực hành: thay message broker và nâng framework cùng lúc

Một nền tảng đào tạo đang nhận completion events từ hệ thống học liệu và gửi thông báo cho người học. Nhóm muốn đổi **Message Broker A → Broker B** đồng thời nâng HTTP framework. Use case hoàn thành bài học và domain policy phải tiếp tục giữ nguyên.

Thông tin đã xác nhận trong **bài tập giả định**:

1. Học viên hoàn thành một bài; database ghi trạng thái tiến độ cùng event vào transactional outbox.
2. Worker đọc outbox rồi publish `LessonCompleted`.
3. Consumer cập nhật thống kê tổng hợp và gửi thông báo.
4. Một event có thể được giao lặp; consumer phải chống tác dụng phụ trùng.
5. Thứ tự các event của **cùng một enrollment** có ý nghĩa với read model tiến độ.
6. Broker B yêu cầu explicit acknowledgement; cách phân vùng, ordering, retry và dead-letter **chưa được xác minh**.
7. Framework mới thay cách binding HTTP request và global error handler **cần xác minh bằng test**.

### 20.1. Nhiệm vụ

1. Vẽ Dependency Rule cho domain/application, outbox publisher, broker adapter và HTTP controller.
2. Liệt kê những capability nào của Broker B phải xác minh trước khi chuyển: delivery semantics, ack, ordering, partitioning, message size, retries, redelivery, DLQ, retention, auth, quota.
3. Thiết kế một interface output/transport đủ nhỏ phục vụ publisher, không sao chép toàn bộ SDK Broker A.
4. Quy định event ID, aggregate ID, aggregate version và schema version; chỉ ra nơi mapping thành message có header/topic của Broker B.
5. Đề xuất contract test chứng minh một event giao hai lần không cập nhật thống kê **hai lần**.
6. Đề xuất kiểm thử nếu event thứ hai đến trước event thứ nhất trong cùng aggregate.
7. Xác định cách xử lý nếu broker nhận message nhưng publisher mất acknowledgement.
8. Lập bảng ảnh hưởng riêng cho HTTP framework, broker adapter, consumer, deployment config, metrics và data migration/backlog.
9. Xác định một chiến lược cutover/rollback với outbox chưa gửi, message đang nằm ở Broker A và message mới vào Broker B.
10. Viết một quyết định go/no-go có tiêu chí đo được, không chỉ “build pass”.

### 20.2. Hướng giải tham khảo: hợp đồng trung lập

```ts
// messaging/application/ports/outbox-event-transport.ts
export type OutboxEvent = Readonly<{
  eventId: string;
  aggregateId: string;
  aggregateVersion: number;
  eventType: "LessonCompleted";
  schemaVersion: number;
  payload: Readonly<{
    learnerId: string;
    courseId: string;
    lessonId: string;
  }>;
}>;

export interface OutboxEventTransport {
  // Chấp nhận một event với ID đã biết.
  // Lỗi transport phải được phân biệt với kết quả đã publish.
  publish(event: OutboxEvent): Promise<void>;
}
```

Đây là **transport port để worker outbox sử dụng**, không phải một lệnh để domain entity trực tiếp gửi lên broker. Adapter Broker B có thể:

- Map `aggregateId` thành partition/routing key khi **provider thực sự hỗ trợ ordering như yêu cầu**.
- Chuyển `eventId` sang message ID/header theo contract.
- Serialize payload với schema version.
- Ánh xạ timeout, quota và broker-unavailable thành lỗi hạ tầng có nghĩa.
- Không cho phép domain import message consumer, SDK hoặc tên topic.

**Không đủ chỉ gọi `publish()`.** Nếu publish thành công nhưng ACK mất, worker có thể gửi lại cùng event; consumer cần dedup theo `eventId` bằng storage/idempotency thật hoặc thao tác idempotent. Nếu thứ tự bắt buộc, consumer có thể dùng `aggregateVersion` để phát hiện gap/out-of-order và tạm giữ hoặc xử lý theo policy. Cơ chế này cần được thiết kế trên dữ liệu có thẩm quyền, không dựa vào giả định Broker B “chắc giữ thứ tự”.

### 20.3. Test matrix tham khảo cho broker migration

| Scenario | Kỳ vọng | Cần kiểm nơi nào |
| --- | --- | --- |
| Một event được publish một lần | Consumer xử lý đúng dữ liệu | Contract/integration test |
| Event được giao lặp sau ACK mất | Không gửi email/thống kê hai lần | Consumer idempotency integration |
| Hai event cùng aggregate đến ngược thứ tự | Được giữ/reject/reconcile đúng policy, không đảo trạng thái sai | Consumer + read model test |
| Broker timeout | Outbox còn khả năng retry, không mất event | Fault injection |
| Consumer không parse được schema mới | Dead-letter hoặc quarantine, có alert | Schema compatibility test |
| Topic/permissions sai | Deployment bị chặn/readiness thất bại, không mất message | Operational smoke |
| Cutover khi A còn backlog | Có phương án drain hoặc chuyển tiếp không trùng | Migration rehearsal |
| Nâng HTTP framework | Route/auth/error semantics vẫn đúng | HTTP security integration test |

### 20.4. Hướng giải: đặt ranh giới đúng

Sơ đồ trách nhiệm hợp lý:

```mermaid
flowchart LR
    CLIENT["HTTP client"] --> HTTP["HTTP adapter / framework mới"]
    HTTP --> UC["Application use case"]
    UC --> DOMAIN["Domain"]
    UC --> TX["Persistence output port"]
    SQL["SQL adapter + transactional outbox"] --> TX
    WORKER["Outbox publisher worker"] --> TRANSPORT["OutboxEventTransport port"]
    B["Broker B adapter"] --> TRANSPORT
    B --> SDK["Broker B SDK"]
    CONSUMER["Event inbound adapter"] --> APPLY["Application consumer use case"]
    APPLY --> DEDUP["Dedup / projection port"]
```

Các event chỉ được đưa vào outbox sau khi domain/application xác định thay đổi nghiệp vụ hợp lệ. Worker và broker adapter là chi tiết bên ngoài. Consumer nhận thông điệp qua inbound adapter, xác thực schema và ID rồi gọi application; không để domain phụ thuộc broker topic hoặc callback.

### 20.5. Hướng giải: kế hoạch rollout có kiểm soát

Một phương án có thể:

1. Giữ Broker A làm primary; xây adapter Broker B và chạy contract tests.
2. Kiểm kê topic, backlog, offsets, consumer groups và event schema đang dùng.
3. Bổ sung event ID/dedup nếu còn thiếu **trước** khi chuyển producer.
4. Triển khai consumer B ở chế độ kiểm chứng phù hợp, không phát side effect thực hai lần.
5. Chọn cách drain backlog A hoặc chuyển tiếp có tracking và chống trùng.
6. Chuyển publisher theo cờ cấu hình ngoài core; theo dõi publish success, lag, DLQ và gap.
7. Chỉ tăng tỷ lệ traffic nếu không có event mất/trùng tác dụng phụ, read model giữ trạng thái đúng.
8. Giữ khả năng khôi phục khi broker B lỗi; rollback cần bao gồm message tồn ở B, không chỉ đổi client về A.

Đây là **hướng giải tham khảo**, không phải quy trình bắt buộc cho mọi broker. Nếu A và B có semantics khác nhau hoặc không có đường chuyển backlog khả thi, nhóm có thể cần lịch dừng ghi, một relay trung gian hoặc thiết kế lại consumer trước khi cắt chuyển.

### 20.6. Tiêu chí hoàn thành bài tập

Một bài làm đạt yêu cầu khi:

- Chỉ rõ **bằng chứng** cần để xác minh từng giả định broker/framework.
- Không dùng lời hứa “exactly once” nếu không định nghĩa được **đúng một lần đối với tác dụng phụ nào**.
- Có test redelivery, ordering, lỗi schema, unavailable và backlog cutover.
- Giữ domain/use case độc lập từ framework và broker SDK.
- Phân biệt rollback code, topic routing, event backlog và trạng thái consumer.
- Có tiêu chí quyết định trước khi rollout, không dựa vào cảm giác an toàn.

## 21. Checklist review trước khi chấp nhận thay đổi framework/vendor

### 21.1. Về kiến trúc và hợp đồng

- **Phạm vi:** Đã liệt kê các đường giao tiếp và bên gọi bị ảnh hưởng chưa?
- **Dependency Rule:** Domain/application có tiếp tục không import framework/SDK mới không?
- **Port semantics:** Port hiện có có diễn đạt đúng năng lực cần thiết thay vì mirror API vendor không?
- **Chính sách:** Một yêu cầu nghiệp vụ mới có được tách khỏi migration kỹ thuật không?
- **Khả năng thay thế:** Hai implementation có vượt cùng contract tests không?
- **Error semantics:** Not found, conflict, unavailable và commit unknown có còn tách biệt không?
- **Composition root:** Concrete client và config có được gắn ngoài core không?

### 21.2. Về dữ liệu và tính nhất quán

- **Data inventory:** Biết số lượng, kích thước, metadata, retention và nguồn sự thật chưa?
- **Atomicity:** Có điểm ghi nguyên tử/unique constraint cho invariant chống trùng không?
- **Idempotency:** Request/event lặp có bị thực thi tác dụng phụ hai lần không?
- **Durability:** Định nghĩa “đã lưu thành công” có giữ nguyên không?
- **Checksum:** Có kiểm toàn vẹn bytes thay vì mặc định ETag là hash không?
- **Commit unknown:** Có reconcile khi phản hồi lỗi sau thao tác có thể commit không?
- **Copy/catch-up:** Dữ liệu mới tạo trong lúc migration có được theo dõi không?
- **Rollback dữ liệu:** Dữ liệu chỉ nằm ở provider mới có được xử lý nếu quay lại provider cũ không?
- **Outbox:** State và ý định phát event có được lưu nhất quán theo contract không?

### 21.3. Về bảo mật và vận hành

- **Authentication:** Middleware/runtime mới có thực thi chính sách auth đúng không?
- **Authorization:** Signed URL/đường truy xuất có bị cấp khi thiếu quyền không?
- **Secrets/IAM:** Quyền tối thiểu, key rotation, secret injection và audit đã sẵn sàng chưa?
- **Data residency:** Vị trí lưu, retention, encryption và yêu cầu bảo vệ dữ liệu đã được kiểm chưa?
- **SLO:** p95/p99, error rate, throughput và recovery time có baseline và mục tiêu không?
- **Cost:** Request, storage, egress, migration, backup và support đã được tính chưa?
- **Alerting:** Có phát hiện mismatch, backlog, retry storm, timeout và unauthorized access không?
- **Incident response:** Có runbook và owner xử lý rollback/forward fix không?
- **Rollout:** Có canary và tiêu chí dừng tăng traffic dựa trên số liệu không?
- **Thử nghiệm:** Unit, contract, concurrency, security, migration rehearsal và rollback rehearsal đã được phân vai chưa?

### 21.4. Về quyết định và bằng chứng

- Các giả định chưa xác minh có được ghi rõ, thay vì ngầm coi là đúng?
- Mọi rủi ro tác động cao có owner, test chứng minh và phương án giảm thiểu?
- Gate go/no-go có thực sự chặn được rollout khi một cam kết trọng yếu không đạt?
- ADR ghi phương án đã cân nhắc, lý do chọn, hệ quả và điều kiện quay lại đánh giá?
- Sau cutover có kế hoạch đo, đối soát và loại bỏ cơ chế fallback cũ theo thời hạn không?

## 22. Kết luận

Trong Clean Architecture, framework, database driver, broker và cloud storage là **chi tiết ở vòng ngoài**, còn entity, use case và các chính sách cốt lõi là phần cần được bảo vệ. Dependency Rule giúp giảm ảnh hưởng của việc nâng phiên bản framework hoặc thay nhà cung cấp hạ tầng; nhưng **một interface đúng tên không tự bảo đảm hành vi, dữ liệu, bảo mật hay vận hành tương đương**.

Đánh giá tác động phải bắt đầu bằng **invariants và hợp đồng đã có**, sau đó xác định đường phụ thuộc, so capability/hành vi giữa công nghệ cũ và mới, chứng minh qua test, đánh giá dữ liệu cần migration, thiết kế rollout và khả năng khôi phục. Nâng HTTP framework yêu cầu kiểm tra route, middleware, error handling và runtime thật. Đổi storage hoặc broker yêu cầu kiểm tra atomicity, durability, ordering, idempotency, permissions, lỗi commit chưa rõ và chi phí/độ tin cậy, không chỉ thay package/endpoint.

**Domain không cần sửa khi nghiệp vụ không đổi; adapter có thể phải thay nhiều khi công nghệ đổi; port cần xét lại khi cam kết mới không tương thích.** Điều quan trọng là tách **thay đổi kỹ thuật**, **thay đổi hợp đồng** và **thay đổi chính sách nghiệp vụ** thành những quyết định rõ ràng có bằng chứng.

Sau một lần migration thành công, thước đo không phải số lượng lớp wrapper đã thêm, mà là: **người học vẫn được bảo vệ bởi những quy tắc và quyền truy cập cũ, dữ liệu được đối soát đầy đủ, hệ thống đạt chỉ số vận hành đã thống nhất, và lần thay đổi hạ tầng tiếp theo có thể được đánh giá có hệ thống**.

**Câu hỏi tự kiểm cuối cùng:** “Nếu ngày mai framework hoặc nhà cung cấp này thay đổi, chúng ta có biết chính xác hợp đồng nào phải giữ, giả định nào cần kiểm chứng bằng test, dữ liệu nào cần di chuyển và điều kiện nào khiến ta quyết định không triển khai hay không?”
