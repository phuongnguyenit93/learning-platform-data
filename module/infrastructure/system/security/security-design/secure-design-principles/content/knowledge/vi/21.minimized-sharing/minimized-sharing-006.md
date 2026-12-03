# Tránh copy dữ liệu nhạy cảm

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích nguyên tắc **minimized sharing**: chỉ cho chủ thể khác tiếp cận đúng dữ liệu, đúng mục đích và đúng thời gian; hạn chế tạo bản sao không cần thiết.
2. Nhận diện các **bản sao dữ liệu nhạy cảm** ở API response, DTO, queue, cache, search index, audit/log, trace, file tạm, analytics, object storage, backup và hệ thống bên thứ ba.
3. Thiết kế cách trao đổi bằng **projection, tham chiếu tài nguyên, API do data owner kiểm soát và grant hẹp**, thay vì sao chép toàn bộ entity hoặc payload gốc qua nhiều boundary.
4. Phân biệt **masking, redaction, pseudonymization, tokenization, encryption, hashing và aggregation**, hiểu rõ chúng giải quyết những rủi ro khác nhau.
5. Đánh giá chi phí cần thiết của replication, backup, disaster recovery và lưu giữ theo yêu cầu nghiệp vụ, không đơn giản xóa tất cả bản sao.
6. Thiết kế vòng đời dữ liệu: phân loại, thu thập, sử dụng, phát hành, lưu trữ, hết hạn, xóa, thu hồi quyền, audit và ứng phó sự cố.
7. Kiểm thử rò rỉ dữ liệu chéo tenant và dữ liệu dư bằng **schema/contract tests, integration tests, quyền runtime thực và diễn tập xâm phạm**; lập ADR và checklist trước triển khai.

## 1. Tình huống mở đầu: một sự kiện, sáu bản sao

Một nền tảng SaaS quản lý hồ sơ khách hàng có ba module:

- **Documents** sở hữu hợp đồng, thông tin khách hàng và quyền đọc tài liệu.
- **Notifications** gửi thông báo khi hồ sơ đã được ký.
- **Analytics** thống kê số hợp đồng được ký theo từng ngày.

Để giảm công viết API, Documents gửi toàn bộ ORM entity lên message broker:

```json
{
  "eventType": "contract.signed",
  "tenantId": "tenant-A",
  "contractId": "contract-91",
  "customerName": "Khách hàng minh họa",
  "customerEmail": "sample@example.invalid",
  "nationalIdentifier": "SENSITIVE_IDENTIFIER",
  "bankAccount": "SENSITIVE_ACCOUNT",
  "signedDocumentBody": "SENSITIVE_DOCUMENT_CONTENT",
  "storageAccessUrl": "SENSITIVE_BEARER_LINK",
  "signedAt": "2026-12-03T04:00:00Z"
}
```

Broker lưu sự kiện; Notifications đưa payload vào dead-letter queue (DLQ) khi provider lỗi; Analytics lưu bản JSON gốc; tracing ghi message body; kỹ sư tải bản log để điều tra; một môi trường thử nghiệm copy dữ liệu production để tái hiện lỗi.

Một yêu cầu thông báo đơn giản đã tạo nhiều bản sao của những trường mà **Notifications và Analytics không thực sự cần**. Khi thông tin tài khoản ngân hàng bị lộ qua DLQ, xóa trường khỏi event tương lai không đủ: dữ liệu cũ có thể vẫn ở broker retention, snapshot, analytics, backup, log và máy cá nhân.

**Câu hỏi của thiết kế an toàn** không chỉ là “ai có thể đọc bảng Documents?” mà còn là:

> **Dữ liệu nhạy cảm đã được nhân bản đến đâu, ai có thể đọc các bản sao, chúng tồn tại trong bao lâu và làm sao biết đã thu hồi hoặc xóa hết những nơi cần thiết?**

Minimized sharing đề xuất **tránh tạo bản sao ngay từ đầu** khi nhu cầu có thể được đáp ứng bằng dữ liệu ít hơn hoặc bằng một thao tác có kiểm soát tại module sở hữu dữ liệu.

## 2. Bản sao nhạy cảm và “không copy” nghĩa là gì?

**Copy dữ liệu** là tạo thêm một biểu diễn hoặc một nơi lưu giữ thông tin đủ để đọc, tái tạo, tìm kiếm, suy ra hoặc tiếp tục sử dụng dữ liệu gốc. Bản sao không nhất thiết là một file giống hệt bản gốc.

| Dạng | Ví dụ | Điều có thể bị lộ |
| --- | --- | --- |
| **Sao chép nguyên bản** | Full JSON entity, file PDF, database dump | Toàn bộ nội dung nhạy cảm |
| **Bản sao chọn lọc** | DTO gồm email, tên, số điện thoại | Những trường đã chọn |
| **Bản sao dẫn xuất** | Search index, thumbnail, OCR text, embedding | Nội dung/metadata có thể truy hồi hoặc suy luận |
| **Bản ghi vận hành** | Log request, trace span, exception, DLQ | Payload, URL, ID hoặc credential trong thông điệp |
| **Bản sao tạm** | File export, thư mục render, buffer, worker cache | Nội dung còn sau khi job kết thúc |
| **Bản sao phục hồi** | Snapshot, database replica, backup ở vùng khác | Dữ liệu có thể sống lâu hơn bản ghi chính |
| **Bản sao bên thứ ba** | Email provider, CRM, analytics SaaS | Dữ liệu rời khỏi miền quản trị ban đầu |
| **Tham chiếu có quyền** | Signed URL, bearer token, export grant | Không chứa file nhưng có thể **mở đường lấy file** |

**Không phải mọi bản sao đều bị cấm.** Replication phục vụ sẵn sàng, backup chống mất dữ liệu, và một số hệ thống phân tích cần dataset theo mục đích hợp lệ. Điều phải chứng minh là **sự cần thiết, phạm vi, bảo vệ, vòng đời và chủ sở hữu** của bản sao.

### 2.1. Giảm copy không đồng nghĩa giảm mọi byte bằng mọi giá

Ví dụ chuyển cả hợp đồng từ Documents sang Notification Service để lấy một địa chỉ email tạo ra rủi ro không đáng có. Nhưng đưa cùng hợp đồng tới một kho backup có encryption, quyền tách biệt và kiểm thử restore có thể là yêu cầu phục hồi được phê duyệt.

Mục tiêu không phải “zero copies” tuyệt đối; mục tiêu là **mỗi bản sao có lý do tồn tại và không mở quyền lớn hơn nhu cầu**.

### 2.2. Bản sao logic khác bản sao vật lý

Một hệ thống lưu trữ có thể tự nhân bản block hoặc object để bảo đảm độ bền. Đó có thể là **bản sao vật lý dưới cùng một chính sách truy cập quản trị**; không nhất thiết là một tập quyền độc lập như gửi raw JSON cho service khác.

Tuy nhiên, replication qua vùng hoặc tài khoản khác vẫn cần đánh giá **quyền người quản trị, khóa mã hóa, thời gian giữ, quy tắc xóa và khả năng phục hồi**. Không bỏ qua một bản sao chỉ vì hạ tầng tự tạo.

### 2.3. Dữ liệu dẫn xuất vẫn có thể nhạy cảm

Một embedding không lưu nguyên văn hợp đồng nhưng vẫn có thể bộc lộ đặc điểm ngữ nghĩa hoặc giúp truy hồi nội dung. Một mã hash của email hay mã định danh có miền giá trị nhỏ có thể bị tra cứu/đoán lại. Việc thay raw data bằng **hash/embedding/token** không tự động làm dữ liệu trở thành công khai hoặc ẩn danh.

## 3. Minimized sharing trong Secure Design

Nguyên tắc này bổ sung cho các nguyên tắc an toàn khác của hệ thống:

| Nguyên tắc | Câu hỏi chính | Liên hệ với tránh copy |
| --- | --- | --- |
| **Least privilege** | Actor/workload có quyền làm gì? | Bên nhận không có quyền dữ liệu ngoài nhiệm vụ |
| **Least common mechanism** | Có cơ chế hoặc trạng thái dùng chung quá rộng không? | Không dồn dữ liệu của mọi tenant vào cùng kho truy cập rộng |
| **Encapsulation** | Có thể cho dùng thao tác thay vì lộ trạng thái nội bộ không? | Data owner trả kết quả/projection, không phát raw entity |
| **Complete mediation** | Mọi lần sử dụng dữ liệu có được kiểm tra ở điểm nhận không? | Tham chiếu/job ID vẫn phải kiểm AuthZ khi dereference |
| **Compartmentalization** | Một thành phần bị chiếm ảnh hưởng được những gì? | Giảm tập dữ liệu mà thành phần đó sở hữu và có thể đọc |
| **Secure defaults** | Mặc định công bố những trường nào? | Chỉ trường allowlist, không serialize mọi field mới |
| **Defense in depth** | Khi một lớp lỗi còn gì ngăn rò? | DTO, IAM, tenant scope, encryption, audit và lifecycle |
| **Fail securely** | Khi data owner/policy lỗi có mở quyền tạm không? | Không fallback sang bản raw/cache không phân quyền |

**Tối thiểu hóa dữ liệu là một quyết định kiến trúc**, không phải chỉ thay tên field, làm đẹp database schema hay chuyển một file từ máy A sang máy B.

## 4. Vẽ data-flow để phát hiện nơi dữ liệu bị nhân bản

```mermaid
flowchart LR
    USER["Người dùng<br/>request được xác thực"]
    DOC["Documents Service<br/>data owner + AuthZ"]
    DB[("Primary Database<br/>bản ghi nghiệp vụ")]
    BUS["Event Broker<br/>event tối thiểu"]
    NOTIFY["Notifications<br/>chỉ dữ liệu cần gửi"]
    ANALYTICS["Analytics<br/>dataset mục đích riêng"]
    LOG[("Logs / Tracing<br/>metadata tối thiểu")]
    BACKUP[("Backup / DR<br/>quyền và retention riêng")]
    EXT["External Provider<br/>recipient đã duyệt"]

    USER -->|"Request theo quyền"| DOC
    DOC -->|"Scoped read/write"| DB
    DOC -->|"contract.signed: id + eventId"| BUS
    BUS -->|"Event không chứa hồ sơ thô"| NOTIFY
    BUS -->|"Event không chứa PII dư"| ANALYTICS
    NOTIFY -->|"Get minimal details bằng grant"| DOC
    NOTIFY -->|"Notification cần thiết"| EXT
    DOC -. "Audit không chứa payload" .-> LOG
    NOTIFY -. "Kết quả gửi" .-> LOG
    DB -->|"Backup có kiểm soát"| BACKUP
```

Trong hình, **Documents vẫn là chủ sở hữu chính sách của dữ liệu**. Notifications có thể cần email của người nhận, nhưng không cần số tài khoản, văn bản hợp đồng hoặc link tải không giới hạn. Analytics có thể chỉ cần **đếm hợp đồng đã ký theo ngày**, không cần hồ sơ từng khách hàng.

### 4.1. Ghi danh sách bản sao trên từng cạnh

| Luồng | Thông tin tối thiểu | Điều kiện quyền | Thời gian tồn tại dự kiến |
| --- | --- | --- | --- |
| Browser → Documents | Resource ID + action + input đã validate | User, tenant, ACL, state | Vòng đời request |
| Documents → Broker | Event ID, contract ID, event type/version | Producer ACL, data owner policy | Retention broker được duyệt |
| Broker → Notifications | Event ID + job ID | Consumer identity, job grant | Hết job và retry window |
| Notifications → Documents | Job ID và identity | Tenant/resource/purpose/expiry | Vòng đời request |
| Notifications → Provider | Recipient/template fields cần thiết | Destination, consent/policy nghiệp vụ phù hợp | Theo chính sách provider/hợp đồng |
| Documents → Analytics | Aggregate hoặc projection được duyệt | Dataset-specific role, purpose | Retention analytics |
| Documents → Audit | Actor, action, resource ID, decision/outcome | Audit write, retention riêng | Theo chính sách audit |
| Primary DB → Backup | Bản sao cần phục hồi | Backup role, encryption, restore approval | Backup schedule/retention |

Đây là **bản thiết kế mẫu**, không phải một thời gian lưu giữ áp dụng chung. TTL, quyền và lý do lưu phải do owner xác định theo mục đích, nghĩa vụ và quy tắc dữ liệu thực tế.

### 4.2. Vẽ cả luồng ngoài “happy path”

Một sơ đồ chỉ có API → database bỏ sót nhiều bản sao được tạo khi:

- Một lỗi validation làm logger in raw request.
- Broker chuyển message sang DLQ và lưu toàn bộ payload.
- Search index giữ lại từ ngữ đã bị xóa ở bản gốc.
- Export worker để file ở thư mục tạm sau crash.
- Browser hoặc CDN cache response riêng tư.
- BI engineer tải CSV xuống laptop.
- CI dùng database dump production để chạy integration test.
- Backup snapshot và bản phục hồi thử nghiệm được tạo mà không có lịch xóa.

Hãy **đi theo dữ liệu**, không chỉ đi theo tên module.

## 5. Năm chiều tối thiểu hóa dữ liệu

Đánh giá một lần chia sẻ dựa trên năm chiều:

1. **Trường/nội dung:** Bên nhận cần chính xác thuộc tính nào? Có cần toàn bộ nội dung hay chỉ trạng thái/đếm?
2. **Số lượng bản ghi:** Có cần mọi hợp đồng, hay chỉ document ID/job ID liên quan?
3. **Số nơi nhận:** Những service/người dùng/provider nào thực sự cần nhận?
4. **Thời gian:** Bản sao còn cần sau khi request, job, lịch sử retry hoặc phiên làm việc kết thúc không?
5. **Quyền và mục đích:** Bên nhận được phép đọc/sử dụng/chuyển tiếp dữ liệu theo action, tenant, resource và purpose nào?

| Thiết kế hiện tại | Thiết kế giảm chia sẻ | Điều cần tiếp tục kiểm tra |
| --- | --- | --- |
| Phát full CustomerEntity | Trả CustomerSummary theo quyền | Summary có thật sự được phép cho recipient? |
| Gửi full PDF qua queue | Gửi job ID, worker lấy file qua Data API | Job grant, broker ACL, truy cập file |
| Sao chép production DB sang test | Sinh synthetic fixtures hoặc dataset đã xử lý | Dataset có còn tái định danh không? |
| Mọi service dùng chung cache user | Cache riêng theo purpose/tenant và kiểm AuthZ | ACL thay đổi và cache invalidation |
| Log request body | Log loại hành động, kết quả, correlation ID | Metadata cũng có thể nhạy cảm |
| Gửi toàn bộ hợp đồng cho email provider | Chỉ gửi recipient + template attributes | Provider retention, recipient policy |
| Gửi customer list để thống kê số lượng | Aggregate tại nguồn, chỉ gửi count khi phù hợp | Nhóm quá nhỏ có thể lộ thông tin |

**Càng ít trường, bản ghi, recipient, thời gian và quyền thì thường càng ít diện rò rỉ**, nhưng vẫn phải bảo vệ các dữ liệu còn lại.

## 6. Data classification: biết thứ gì cần hạn chế copy

Không thể tối thiểu hóa hiệu quả nếu không xác định dữ liệu nhạy cảm nằm ở đâu, kể cả dữ liệu dẫn xuất.

### 6.1. Một ví dụ phân loại theo mục đích

| Dữ liệu | Nhạy cảm vì sao | Consumer có thể cần | Điều tránh sao chép |
| --- | --- | --- | --- |
| Tên hiển thị | Có thể là dữ liệu cá nhân | UI/Notification | Không phát sang mọi topic analytics |
| Email | Có thể định danh hoặc liên hệ cá nhân | Email gateway cho đúng job | Không ghi trong metrics label |
| Định danh công dân/tax ID | Định danh nhạy cảm theo bối cảnh | Nghiệp vụ xác minh được ủy quyền | Không gửi toàn bộ vào search, debug |
| Nội dung hợp đồng | Bí mật kinh doanh hoặc dữ liệu cá nhân | Documents/Export theo quyền | Không đưa raw vào notification event |
| Bank account | Có rủi ro lạm dụng và riêng tư | Payment workflow có quyền | Không copy sang marketing analytics |
| API token/private key | Cấp khả năng hành động | Chính thành phần phải sử dụng | Không gửi queue, log, DTO hoặc client |
| Contract ID | Có thể giúp liên kết dữ liệu | Broker/worker | Không coi public ID là bằng chứng quyền |
| OCR text/embedding | Chứa hoặc suy ra nội dung tài liệu | Search được kiểm soát | Không xem là dữ liệu vô hại vì đã biến đổi |
| Export URL | Bearer capability truy cập file | Đúng user/recipient | Không log hoặc gửi nhiều recipient |

Một trường không phải secret vẫn có thể **nhạy cảm trong ngữ cảnh**. Tên khách hàng kết hợp timestamp và giá trị hợp đồng có thể tiết lộ giao dịch; một số metadata nên được kiểm soát như nội dung chính.

### 6.2. Dữ liệu phái sinh vẫn có owner và retention

Thumbnail, đoạn OCR, index token, embedding, machine-learning features, bảng aggregate chi tiết và audit record có thể chứa thông tin suy ra từ hồ sơ chính.

Không ghi “đã xóa bản gốc” khi bản sao có thể đọc hoặc tái tạo nội dung còn tồn tại ở các hệ thống phái sinh. Cần **data lineage** nối bản gốc tới những nơi dẫn xuất, với chính sách retention/xóa riêng cho từng loại.

## 7. Contract theo use case, tránh serialize nguyên entity

### 7.1. Phản ví dụ: phát một object dư

```ts
type ContractRow = {
  id: string;
  tenantId: string;
  status: "draft" | "signed";
  signedAt: Date | null;
  title: string;
  recipientEmail: string;
  privateBody: string;
  bankAccount: string;
  storageObjectKey: string;
  accessToken: string | null;
};

// KHÔNG AN TOÀN: đưa tất cả trường nội bộ qua boundary.
async function publishContractSigned(contractId: string) {
  const row = await contractRepository.findById(contractId);
  await broker.publish("contract.signed", {
    eventType: "contract.signed",
    ...row
  });
}
```

Một trường `secret` mới thêm vào bảng trong tương lai có thể **tự động xuất hiện trong event** dù người viết Notification Service không hề yêu cầu. Cách tiếp cận này làm coupling giữa schema nội bộ và hợp đồng dữ liệu trở thành rủi ro bảo mật.

### 7.2. Projection/DTO allowlist

```ts
type ContractSignedEventV1 = {
  eventType: "contract.signed.v1";
  eventId: string;
  contractId: string;
  occurredAt: string;
};

function toContractSignedEvent(
  row: ContractRow,
  eventId: string
): ContractSignedEventV1 {
  if (row.status !== "signed" || !row.signedAt) {
    throw new Error("Invalid contract state");
  }
  return {
    eventType: "contract.signed.v1",
    eventId,
    contractId: row.id,
    occurredAt: row.signedAt.toISOString()
  };
}

// Đây là ví dụ map sự kiện, chưa bao gồm kiểm tra quyền publish
// và outbox/transaction cho trạng thái + event.
```

**Cố ý không dùng `...row`.** Event chỉ chứa những trường cần để consumer tra cứu đúng nghiệp vụ.

Lưu ý: ID trong event vẫn có thể tiết lộ sự tồn tại tài nguyên. Nếu cần tenant/routing ID, có thể thêm theo contract đã review; không cần giấu một trường bằng mọi giá nhưng phải biết **ai được nhận và dùng nó**.

### 7.3. Consumer không được đọc dữ liệu ngoài quyền bằng ID

Một event tối thiểu không tự tạo an toàn nếu Notifications có DB admin password và tự query theo `contractId`. Khi consumer cần email, nên gọi một API do Documents sở hữu với **workload identity, action, job/tenant scope và audit**.

```ts
type AuthorizedNotificationJob = {
  jobId: string;
  contractId: string;
  tenantId: string;
};

type NotificationDetails = {
  recipientEmail: string;
  templateId: "contract-signed";
  displayTitle: string;
};

async function getNotificationDetails(
  caller: VerifiedWorkloadIdentity,
  verifiedJob: AuthorizedNotificationJob
): Promise<NotificationDetails> {
  // Policy service chứng minh job đang được phép, cùng caller.
  await notificationPolicy.requireActiveJob(caller, verifiedJob);

  const row = await documentRepository.findInTenant(
    verifiedJob.tenantId,
    verifiedJob.contractId
  );
  if (!row || row.status !== "signed") {
    throw new NotFoundOrForbiddenError();
  }
  return {
    recipientEmail: row.recipientEmail,
    templateId: "contract-signed",
    displayTitle: row.title
  };
}
```

Đây là **pseudocode cấu trúc**: trong triển khai, repository có thể trả một view hẹp chỉ chứa những trường cần thiết thay vì toàn bộ `ContractRow`. Quan trọng hơn, TypeScript type `AuthorizedNotificationJob` **không chứng minh job có quyền** nếu caller tự tạo object; phải xác minh nguồn và scope tại service có thẩm quyền.

### 7.4. Đúng dữ liệu đầu ra không thay thế đúng quyền

DTO có ba trường vẫn có thể làm lộ email của tenant B nếu API tin `tenantId` trong request không được xác minh. Minimized sharing phải đi cùng:

- Xác thực principal/workload.
- Kiểm action, tenant, resource, grant, trạng thái và thời hạn.
- Repository có scope và DB/IAM policy phù hợp.
- Audit ghi actor/job/executor và outcome khi cần.
- Không có đường bypass qua raw repository, cache hoặc object storage.

## 8. Query dữ liệu tối thiểu ngay tại nguồn

Khi API chỉ cần tên và trạng thái, tránh tải toàn bộ binary hoặc cột nhạy cảm rồi mới lọc ở controller.

```sql
SELECT contract_id, title, status
FROM contracts
WHERE tenant_id = :verified_tenant_id
  AND contract_id = :requested_contract_id
LIMIT 1;
```

Truy vấn này giảm dữ liệu đi qua database client, bộ nhớ ứng dụng và các logger vô tình ghi object. Nó **không tự xác minh quyền** trên hợp đồng; nếu ACL chia sẻ theo user, cần áp dụng chính sách tài nguyên phù hợp, có thể bằng điều kiện query, view hoặc service policy tại điểm nhận.

### 8.1. Projection giảm dữ liệu trong bộ nhớ, không chỉ băng thông

Một endpoint `GET /contracts/{id}/summary` nên lấy đúng cột summary, thay vì `SELECT *` và bỏ field nhạy cảm sau đó. Điều này giảm:

- Khả năng log toàn bộ row do exception.
- Dữ liệu sống trong heap và snapshot của process.
- Chi phí serialization và network.
- Nguy cơ consumer thêm spread object rồi phát field dư.
- Phạm vi dữ liệu mà một bug xử lý summary có thể tiếp cận.

### 8.2. Nhưng projection không phải sandbox

Nếu process giữ database credential `SELECT` mọi bảng, một RCE có thể chạy query khác. Để giảm blast radius trước code execution, cần DB role hạn chế, Data API, RLS (khi phù hợp) hoặc phân vùng dữ liệu.

Mỗi ranh giới cần được kiểm chứng **với quyền runtime thật**, không chỉ bằng một interface TypeScript.

### 8.3. Tình huống cần xử lý tổng hợp ngay tại DB

Analytics chỉ cần số hợp đồng ký theo ngày, có thể tránh đưa từng row qua pipeline:

```sql
SELECT CAST(signed_at AS DATE) AS signed_day,
       COUNT(*) AS signed_contracts
FROM contracts
WHERE tenant_id = :verified_tenant_id
  AND status = 'signed'
  AND signed_at >= :start_time
  AND signed_at < :end_time
GROUP BY CAST(signed_at AS DATE);
```

Cần đánh giá giới hạn nhóm nhỏ, truy vấn phân biệt và tổ hợp kết quả có thể suy ra thông tin cá nhân. **Aggregation không đồng nghĩa ẩn danh tuyệt đối**; một count bằng 1 trong nhóm hiếm có thể nhạy cảm.

## 9. Message queue, event stream và CDC: copy có thể tồn tại lâu

Hệ thống bất đồng bộ thường lưu message nhiều lần: broker partition, consumer offset/retry, dead-letter queue, replay, snapshot và pipeline downstream. Việc gửi dữ liệu nhạy cảm vào event stream có thể khiến nó khó kiểm soát hoặc xóa đúng hạn.

### 9.1. Event notification khác data replication event

| Loại sự kiện | Nội dung tiêu biểu | Đánh đổi |
| --- | --- | --- |
| **Notification event** | `eventId`, `contractId`, `signedAt` | Ít dữ liệu, consumer phải gọi API khi cần |
| **Domain event có projection** | Các trường cần cho một nhóm consumer được duyệt | Tránh call bổ sung nhưng tăng dữ liệu đi qua broker |
| **Full entity event** | Toàn bộ row/tài liệu mỗi lần thay đổi | Dễ tạo bản sao nhạy cảm tại mọi consumer |
| **Change Data Capture (CDC)** | Trước/sau row hoặc thay đổi cột từ DB log | Hữu ích cho đồng bộ, nhưng quyền và retention có thể mở rộng đáng kể |
| **Replication stream được quản trị** | Dữ liệu theo phạm vi phục hồi/đồng bộ | Có thể cần full fidelity, phải bảo vệ như dữ liệu gốc |

Không phải `notification event` luôn tốt hơn `projection`. Với hệ thống latency cao hoặc có yêu cầu offline, projection giới hạn theo use case có thể là lựa chọn phù hợp. **Điều cần tránh** là coi một full entity event là “hợp đồng chung” vì tiện cho mọi consumer chưa xác định.

### 9.2. Chỉ gửi tham chiếu không có nghĩa là hết rủi ro

Một event `{ contractId: "contract-91" }` không mang nội dung nhạy cảm. Nhưng nếu consumer có credential DB admin và có thể lấy bất kỳ `contractId`, ranh giới dữ liệu thực chất chưa được giới hạn.

Lựa chọn tốt hơn:

1. Producer xác minh trạng thái và quyền publish.
2. Broker giới hạn quyền publish/subscribe theo topic, environment và workload.
3. Consumer xác thực bằng identity riêng, xin dữ liệu từ **owner API** theo purpose/tenant/job.
4. Owner API kiểm tra resource/action ở **lúc dereference**, không tin ID hoặc header do consumer tự khai.
5. Consumer chỉ giữ dữ liệu tạm đúng thời gian cần thiết.
6. Event và payload lỗi không sao chép thông tin dư vào DLQ/trace.

### 9.3. Thiết kế event theo version và policy

```json
{
  "eventType": "contract.signed.v1",
  "eventId": "evt-2141",
  "contractId": "contract-91",
  "occurredAt": "2026-12-03T04:00:00Z"
}
```

Lúc xử lý, Notifications có thể gọi:

```text
POST /internal/notifications/resolve-job
Authenticated workload: notifications-prod
Body: { "eventId": "evt-2141", "jobId": "job-477" }

Response: { "recipientEmail": "...", "templateId": "...", "title": "..." }
```

Đây là **giao diện minh họa**, chưa chỉ rõ cách xác minh job. Trong hệ thống thật, service nhận phải tự lấy scope từ nguồn đáng tin, xác minh `jobId`/`eventId`, thời hạn, audience và tenant. Việc message chỉ mang ID không ngăn người gửi sửa ID tùy ý.

### 9.4. Retention, replay và DLQ

- Broker có retention cần thiết cho vận hành; không kéo dài vô hạn chỉ để debug.
- DLQ là **một kho dữ liệu khác**, cần ACL, encryption, TTL và quy trình xóa riêng.
- Replay một event chứa PII nhiều tháng sau có thể tạo **bản sao mới** tại consumer vừa triển khai.
- Retry không nên đính kèm full request/response hoặc secret trong stack trace.
- Consumer có thể dùng `eventId` và trạng thái idempotency bền vững để tránh nhân đôi side effect.
- Nếu hệ thống yêu cầu lưu payload lịch sử để đối soát, phải phân loại và quản lý nơi lưu theo mức nhạy cảm tương ứng.

### 9.5. CDC cần chính sách theo bảng và cột

Một connector CDC dùng credential đọc mọi bảng có thể biến một thay đổi schema mới thành dữ liệu được xuất ngoài ý muốn. Nếu dùng CDC:

1. Kiểm kê bảng/cột được phép đồng bộ, loại trường không cần ở nơi có thể.
2. Ràng buộc consumer, topic, schema registry và storage sink.
3. Kiểm soát dữ liệu **before image**, bản ghi tombstone, delete events và log retention.
4. Theo dõi khi bảng thêm cột nhạy cảm; schema change phải qua security review.
5. Có chính sách cho dữ liệu đã đồng bộ và bản sao của sink, không chỉ tại source DB.

CDC phù hợp với một số kiến trúc; minimized sharing yêu cầu **minh bạch về phạm vi và vòng đời**, không phải cấm CDC.

## 10. Cache, search index, CDN và những bản sao “để nhanh hơn”

Cache hoặc chỉ mục giúp giảm độ trễ nhưng dễ trở thành một đường truy cập **khác với hệ thống sở hữu quyền**.

### 10.1. Cache key không phải AuthZ

```ts
// Rủi ro: response của tenant/user A có thể bị dùng cho B.
const unsafeKey = "contract:" + contractId;

// Chỉ giảm nhầm tenant nếu dữ liệu không khác nhau theo user:
const tenantScopedKey =
  "tenant:" + verifiedPrincipal.tenantId +
  ":contract:" + contractId;
```

Nếu hai user cùng tenant có ACL khác nhau, thêm tenant vào key **chưa đủ**. Một số chiến lược:

- Cache raw data trong một backend có quyền kiểm soát, **kiểm AuthZ lại khi trả**.
- Cache kết quả theo actor/policy version khi cần và chấp nhận tradeoff về bộ nhớ.
- Invalidate sau thay đổi ACL/membership; xác định thời gian stale tối đa được chấp nhận.
- Không cache response có bearer URL/credential trong cache dùng chung.
- Đặt `Cache-Control` và cấu hình CDN theo loại dữ liệu và quyền; test hành vi caching thực tế.

### 10.2. Tìm kiếm và snippet là kênh phát dữ liệu

Một search index có thể chứa tên, snippet, OCR text, embeddings và cả metadata từng document. Nếu API chính đã chặn quyền nhưng search endpoint trả preview của tenant khác thì **minimized sharing thất bại**.

Thiết kế cần:

- Chỉ đưa vào index những field cần cho tính năng search.
- Áp dụng security trimming theo document/tenant/actor tại nơi trả kết quả hoặc cơ chế index hỗ trợ an toàn.
- Không coi metadata “không phải body” là mặc nhiên public.
- Xác định policy xóa/reindex khi tài liệu bị xóa hoặc quyền bị thu hồi.
- Đánh giá cả autocomplete, facets, total counts, spelling suggestions và logs của truy vấn.

### 10.3. OCR, thumbnail và embedding vẫn là bản sao

OCR tái tạo văn bản; thumbnail có thể chứa thông tin nhận diện; embedding có thể bảo tồn đặc trưng ngữ nghĩa. Nếu nguồn nhạy cảm, các artifact này phải được phân loại và kiểm soát tương ứng.

Không kết luận “chỉ là vector” nên có thể đưa sang mô hình hoặc kho chung. Cần xét khả năng suy luận, mục đích sử dụng, quyền của provider và chính sách retention.

### 10.4. CDN và signed URL

Một link được ký và sống một giờ là **bearer capability** dù không chứa nội dung file. Nếu xuất vào email/log/chat không có kiểm soát, người nhận link có thể tải dữ liệu trong giới hạn TTL và scope.

Khi cấp link:

1. Xác thực user/job được quyền tải **đúng object**.
2. Giới hạn action và thời hạn đủ ngắn cho use case.
3. Không phát link tới người/consumer ngoài phạm vi.
4. Xác định cache behavior, referrer leak, redirect và logs chứa URL.
5. Nếu cần thu hồi ngay, cân nhắc gateway kiểm tra quyền khi tải hoặc cơ chế vô hiệu hóa được provider hỗ trợ.

**Không thể thu hồi file đã bị tải về** chỉ bằng cách làm signed URL hết hạn. Tránh copy là chính sách phải áp dụng **trước khi phát file**.

## 11. Logging và observability: không biến công cụ giám sát thành kho dữ liệu

Log, trace và metrics cần thiết để chẩn đoán, nhưng thường có **nhiều người hoặc nhà cung cấp bên ngoài được quyền xem** hơn hệ thống dữ liệu gốc.

### 11.1. Phản ví dụ

```ts
// KHÔNG NÊN: request/response có thể mang dữ liệu nhạy cảm.
logger.info("Incoming request", request);
logger.debug("Fetched contract", contractEntity);
logger.error("Notification failed", {
  job,
  providerResponse,
  rawPayload: originalMessage
});
```

Khi service xảy ra sự cố, chính error path thường ghi dữ liệu nhiều hơn happy path. Một thư viện HTTP có thể gắn `Authorization` header, request body hoặc URL có token vào exception object; log nguyên object có thể làm lộ credential dù code không chủ động thêm field đó.

### 11.2. Event được ghi có allowlist

```ts
type ContractAudit = {
  eventId: string;
  action: "contract.signed" | "contract.exported";
  actorId: string;
  tenantId: string;
  resourceId: string;
  decision: "ALLOW" | "DENY";
  outcome: "SUCCEEDED" | "FAILED";
  requestId: string;
};

function writeContractAudit(event: ContractAudit): void {
  securityAudit.record({
    eventId: event.eventId,
    action: event.action,
    actorId: event.actorId,
    tenantId: event.tenantId,
    resourceId: event.resourceId,
    decision: event.decision,
    outcome: event.outcome,
    requestId: event.requestId
  });
}
```

Ngay cả actor/resource ID có thể là **metadata nhạy cảm** trong một số nghiệp vụ. Audit cần đủ để điều tra nhưng quyền đọc, retention và nơi gửi phải được kiểm soát. Việc có schema allowlist không thay thế xác minh actor ID và decision tại thành phần có thẩm quyền.

### 11.3. Phân biệt log phục vụ vận hành và dữ liệu nghiệp vụ

| Luồng | Nên có | Nên tránh |
| --- | --- | --- |
| **Access log** | Request ID, route template, status, latency | Full query string chứa token, raw body |
| **Security audit** | Principal đã xác minh, action/resource, decision/outcome | Raw credential, nguyên văn hồ sơ |
| **Trace** | Span, service, duration, error category, correlation | Gắn full document/PII lên span attribute |
| **Metrics** | Count/latency theo nhãn ít nhạy cảm | Email, tên khách hàng hoặc secret làm labels |
| **Error report** | Stack trace đã lọc, loại lỗi, module/version | Local variables chứa credential và request body |
| **DLQ monitoring** | Số message, reason code, event ID | Hiển thị full payload cho mọi operator |

**Redaction downstream** chỉ là phòng vệ bổ sung: secret/PII đã tới platform log ngoài ranh giới ban đầu thì dashboard che giá trị chưa chứng minh các bản sao đã biến mất.

### 11.4. Đánh giá APM/telemetry SDK

Một SDK có thể tự thu thập URL, header, cookie, exception, session recording hoặc form input. Cần kiểm tra cấu hình và dữ liệu thực tế được phát đi **từ process và browser**. Các tính năng capture tự động phải được giới hạn theo mục đích và quyền dữ liệu, không chỉ bật mặc định cho thuận tiện.

## 12. Worker, file tạm và export: bản sao sống sau job

Một luồng export thường buộc phải tạo tài liệu đầu ra, nhưng điều đó không cho worker quyền giữ bản sao vô thời hạn hoặc copy toàn bộ kho dữ liệu.

### 12.1. Luồng xuất dữ liệu đúng phạm vi

```mermaid
sequenceDiagram
    participant U as User
    participant D as Documents API
    participant J as Job Service
    participant W as Export Worker
    participant S as Scoped Data API
    participant O as Object Storage

    U->>D: Yêu cầu export(documentId)
    D->>D: AuthN + AuthZ trên document
    D->>J: Tạo job có tenant/resource/TTL
    J-->>W: Event chứa jobId tối thiểu
    W->>J: Claim job bằng workload identity
    J-->>W: Grant hẹp và output key
    W->>S: Đọc đúng document theo grant
    S-->>W: Dữ liệu tối thiểu cho export
    W->>O: Ghi đúng object/prefix được cấp
    W->>J: Hoàn tất hoặc báo lỗi idempotent
    D-->>U: Link tải có hạn sau khi kiểm quyền
```

Worker có thể phải chứa plaintext tài liệu trong bộ nhớ để render. Đây là bản sao tạm phục vụ nghiệp vụ, cần giới hạn **job isolation, resource quota, filesystem access, network egress, lifetime và cleanup**.

### 12.2. Những điểm lưu tạm thường bị bỏ quên

- Thư mục `/tmp` hoặc workspace của worker có thể tồn tại lâu hơn job nếu process crash.
- File xuất ra có thể còn trong object storage sau khi người dùng đã tải.
- Image/PDF parser có thể tạo file trung gian, thumbnail, OCR text hoặc dump.
- Retry có thể tạo nhiều object cùng nội dung nếu output key không idempotent.
- CI job có thể lưu file xuất làm test artifact.
- Hệ thống backup của volume tạm có thể vô tình lưu dữ liệu đã giải mã.
- Các core dump, heap snapshot hoặc crash report có thể mang bản rõ.

Không tuyên bố “xóa file bằng API filesystem” bảo đảm mọi byte trên SSD/snapshot bị hủy vật lý. Cần đánh giá **storage lifecycle, encryption, quyền truy cập và chính sách xóa/crypto-erasure khi phù hợp**.

### 12.3. Hướng lưu file tạm theo job

Một cơ chế được cân nhắc:

1. Tạo workspace dành riêng cho job, tên sinh bởi server và không lấy trực tiếp từ client.
2. Mount volume/đường dẫn có quyền tối thiểu, hạn chế sidecar/process đọc.
3. Hạn chế kích thước, thời gian xử lý, số lượng file và các chương trình parser được chạy.
4. Không dùng chung DB/admin secret hoặc signing key trong worker xử lý input không đáng tin.
5. Ghi output theo object ID/prefix được Job Service cấp; không tin `outputPath` tự khai.
6. Cleanup khi hoàn tất/thất bại và có **periodic janitor** xử lý file tồn dư sau crash.
7. Đặt storage retention/delete rule cho kết quả và quyền tải theo nghiệp vụ.
8. Audit job/outcome bằng metadata tối thiểu; không đẩy file vào log hoặc DLQ.

### 12.4. Fail securely khi export service lỗi

Nếu Data API không khả dụng, worker không được tự mở đường dùng DB admin password để đọc dữ liệu. Nếu policy/grant hết hạn, không được tiếp tục chỉ vì đã có bản cache cũ trừ khi kiến trúc có **quy tắc xử lý quyền dài hạn** được phê duyệt rõ ràng.

Một job thất bại có thể giữ trạng thái để retry, nhưng không cần giữ bản rõ vô hạn. Thiết kế nên tách **job metadata/retry state** khỏi **payload nhạy cảm** để việc theo dõi không tạo thêm bản sao.

## 13. Third-party sharing: dữ liệu rời miền quản trị

Đưa dữ liệu sang email provider, analytics SaaS, OCR service, AI inference, CRM hoặc ticket system tạo **ranh giới tin cậy mới**. Dữ liệu có thể được lưu trong log, queue, backup hoặc công cụ hỗ trợ của nhà cung cấp.

### 13.1. Gửi đúng dữ liệu cho đúng dịch vụ

Giả sử email provider chỉ cần người nhận và tham số template:

```json
{
  "template": "contract-signed",
  "recipient": "recipient@example.invalid",
  "variables": {
    "displayTitle": "Hợp đồng đã được ký"
  }
}
```

Không gửi nguyên nội dung hợp đồng, định danh ngân hàng hoặc raw access token chỉ để render lời nhắc. Nếu người dùng cần đọc tài liệu, có thể gửi **link đến ứng dụng có AuthN/AuthZ**, thay vì đính kèm hợp đồng; link cần tránh mang bearer capability không kiểm soát và phải phù hợp trải nghiệm nghiệp vụ.

### 13.2. Bảng câu hỏi trước khi thêm provider

| Câu hỏi | Vì sao quan trọng |
| --- | --- |
| Provider cần trường nào và vì mục đích gì? | Tránh phát dữ liệu dư và mục đích phụ |
| Có thể thay raw document bằng metadata/projection không? | Giảm khối lượng rò nếu provider bị chiếm |
| Dữ liệu đi tới đích/region nào? | Hiểu vùng lưu trữ và đường xử lý |
| Ai của provider có quyền truy cập? | Đánh giá ranh giới quản trị và hỗ trợ |
| Provider giữ payload, logs và backup bao lâu? | Lập kế hoạch retention và xóa |
| Có kiểm soát subprocessors/forwarding không? | Phát hiện các lần chia sẻ tiếp |
| Có API xóa và bằng chứng xóa phù hợp không? | Hỗ trợ vòng đời dữ liệu và xử lý sự cố |
| Có dùng dữ liệu để huấn luyện/cải thiện dịch vụ không? | Đánh giá mục đích ngoài yêu cầu |
| Có rate limit, retry, audit và quyền nhận riêng? | Tránh copy lại nhiều lần hoặc gửi sai người |
| Khi hợp đồng dịch vụ kết thúc, data export/deletion xử lý ra sao? | Không bỏ lại bản sao ngoài owner |

Quy tắc pháp lý/hợp đồng tùy tổ chức, ngành và khu vực; bài này tập trung vào **điều kiện kỹ thuật và trách nhiệm thiết kế**, không coi một câu trả lời “provider đạt chuẩn” là thay thế cho việc kiểm tra quyền và dữ liệu thật.

### 13.3. Không để outbound data bị điều khiển tùy ý

Một API `sendToUrl(url, fullDocument)` cho consumer tự chọn URL có thể trở thành đường exfiltration hoặc SSRF. Egress gateway nên kiểm:

- Destination/host và redirect theo allowlist/purpose, không tin URL tùy ý.
- Payload schema theo use case, loại bỏ field không cần.
- Caller identity, tenant, resource và actor/job grant.
- Quota, retry budget, audit và xử lý lỗi không log full body.

**HTTPS** bảo vệ dữ liệu trên đường tới một endpoint, nhưng không chứng minh endpoint đó **được phép nhận dữ liệu**.

## 14. Analytics, BI và machine learning: bản sao vì mục đích mới

Analytics có thể cần dữ liệu lịch sử và mẫu thống kê, nhưng cách copy một database production sang data lake thường mở rộng quyền của nhiều team và công cụ không thuộc luồng giao dịch gốc.

### 14.1. Chọn mức dữ liệu nhỏ nhất cho câu hỏi

Ví dụ yêu cầu “đếm hợp đồng đã ký mỗi ngày” có các phương án:

1. Trả một count aggregate từ Documents Data API.
2. Duy trì materialized aggregate theo ngày/tenant nếu tốc độ là trọng tâm.
3. Cấp một view hẹp với `tenantId, signedDate, status` và aggregate ở sink.
4. Copy full contract entity chứa PII vào warehouse.

Phương án 4 thường không cần thiết cho câu hỏi đơn giản. Nếu use case thực sự cần dữ liệu chi tiết, hãy **ghi lại mục đích, chủ thể được xem, trường, retention và quyền truy vấn**.

### 14.2. Pseudonymization và re-identification

Thay email bằng một ID pseudonymous có thể giảm khả năng nhận diện trực tiếp trong dataset, nhưng dữ liệu vẫn có thể được nối với nhau hoặc tái định danh nhờ bảng ánh xạ, dữ liệu công khai hoặc những thuộc tính hiếm.

Ví dụ:

```text
Source:   customerEmail + contractValue + signedDate + region
Dataset:  customerToken + contractValue + signedDate + region
```

Nếu `customerToken` ổn định giữa nhiều dataset, các bảng có thể được join để xây dựng hồ sơ chi tiết. Nếu token có thể tra ngược qua mapping table, ai có quyền bảng ánh xạ **vẫn có thể tái định danh**. Cần tách quyền, mục đích, TTL và đánh giá inference.

### 14.3. Feature store, embeddings và prompt/context

Hệ thống ML/AI có thể tạo features, embeddings, cached prompts, logs và evaluation samples. Những artifact này cần được kiểm kê tương tự search index hoặc analytics:

- Chỉ gửi dữ liệu tối thiểu cho tác vụ đã duyệt.
- Không mặc định đưa hợp đồng/PII vào prompt debug, training dataset hoặc evaluation log.
- Xác định nơi provider/model/runtime giữ input/output và retention.
- Phân quyền kho feature, vector search và file đính kèm.
- Khi dữ liệu nguồn bị xóa, xác định ảnh hưởng và quy trình đối với derived artifacts.

Không coi embedding hoặc model output **mặc nhiên đã ẩn danh**, cũng không tuyên bố có thể “rút lại” tất cả ảnh hưởng của một dữ liệu đã từng dùng trong huấn luyện chỉ bằng cách xóa record nguồn.

### 14.4. Dữ liệu test nên có nguồn tách biệt

Tránh dùng full production dump trong development/test nếu không có nhu cầu đặc biệt được duyệt. Ưu tiên:

- Synthetic fixtures sinh theo schema, không dùng thông tin khách hàng thật.
- Dataset nhỏ được xử lý và đánh giá rủi ro tái định danh nếu cần tính thực tế.
- Mock provider, contract tests và deterministic test cases.
- Test environment có IAM, network, retention và access control riêng.

“Thay tên và email” nhưng giữ định danh, địa chỉ, giao dịch hoặc nội dung hợp đồng có thể vẫn là dữ liệu nhạy cảm. **De-identification cần đánh giá toàn bộ dataset**, không chỉ một vài cột.

## 15. Backup, replication và disaster recovery: những bản sao cần được bảo vệ

Nguyên tắc minimized sharing **không có nghĩa dừng backup** hoặc bỏ high availability. Một bản sao được quản lý đúng có thể giúp khôi phục sau ransomware, lỗi người dùng hoặc sự cố vùng hạ tầng. Vấn đề nằm ở việc tạo bản sao **không có chủ sở hữu, retention, quyền hoặc phương án xóa**.

### 15.1. Phân biệt các loại bản sao

| Loại | Mục đích | Những điều phải kiểm soát |
| --- | --- | --- |
| Read replica | Tăng hiệu năng/khả năng đọc | Role, network, query scope, đồng bộ và bảo vệ tenant |
| Synchronous/asynchronous replica | Sẵn sàng/khôi phục nhanh | Replica credentials, vùng lưu, vận hành failover |
| Point-in-time backup | Phục hồi trạng thái dữ liệu | Encryption, quyền restore, thời hạn và chính sách snapshot |
| Immutable/offline backup | Tăng khả năng chống xóa dữ liệu ác ý | Quyền tách biệt, retention, kiểm thử restore và xóa đúng hạn |
| Test restore | Kiểm chứng khôi phục | Môi trường sandbox và dọn bản sao sau thử nghiệm |
| Data warehouse snapshot | Phân tích lịch sử | Mục đích nghiệp vụ khác backup; cần policy riêng |
| Local engineer dump | Debug tạm | Dễ mất kiểm soát, thường không phải phương án backup chính thức |

Một read replica mà analytics account có quyền `SELECT *` trên mọi bảng **không có ranh giới dữ liệu hẹp** chỉ vì được gọi là “replica”. Ngược lại, backup được mã hóa và chỉ khôi phục qua quy trình có kiểm soát là bản sao có **mục đích và quyền khác**.

### 15.2. Ma trận kiểm soát backup/DR

1. **Phạm vi:** Backup chứa tenant nào, bảng/cột/secret nào? Có thể tách nhóm dữ liệu nhạy cảm đặc biệt không?
2. **Encryption:** Dữ liệu được bảo vệ at rest/in transit theo kiến trúc; khóa và người có quyền giải mã/restore thuộc ai?
3. **Access separation:** App runtime thường không cần quyền liệt kê, tải xuống hoặc xóa backup.
4. **Retention:** Lưu bao lâu, theo chính sách nào, điều kiện legal hold hoặc recovery window nào?
5. **Restore:** Ai phê duyệt, dữ liệu được phục hồi tới môi trường nào, identity/network có bị mở rộng không?
6. **Audit:** Có ghi hành động tạo, đọc, xuất, restore, sửa retention và xóa không?
7. **Geography/provider:** Bản sao nằm vùng/account/nhà cung cấp nào, ai vận hành?
8. **End of life:** Khi hết retention, cơ chế xóa/lifecycle có được kiểm tra không?

### 15.3. Xóa ở primary DB không xóa ngay trong backup

Một bản ghi bị xóa lúc 10:00 vẫn có thể nằm trong snapshot trước đó cho tới khi snapshot hết retention. Điều này không nhất thiết là lỗi nếu chính sách backup cho phép và dữ liệu trong bản sao **không được sử dụng lại tùy tiện**.

Thiết kế cần mô tả trung thực:

- Những nơi hỗ trợ xóa gần thời gian thực và những nơi chỉ xóa sau retention.
- Cách xử lý bản ghi đã bị xóa khi **restore** backup cũ: cần áp dụng lại deletion/tombstone theo chính sách trước khi đưa hệ thống phục hồi vào phục vụ.
- Cơ chế tách quyền để backup không trở thành kho đọc hồ sơ ngoài policy của ứng dụng.
- Ảnh hưởng của immutable backup/legal hold và các yêu cầu lưu giữ khác nếu có.

Không hứa “xóa toàn bộ bản sao ngay lập tức” nếu nền tảng và chính sách không thực hiện được.

### 15.4. Encryption không tự thay data minimization

Mã hóa backup giúp bảo vệ khi truy cập trái phép vào storage, nhưng người có quyền restore/decrypt vẫn có thể thấy dữ liệu. Nếu developer được phép tải file backup và key, bảo mật không thể dựa vào câu “backup đã mã hóa”.

Mã hóa, phân quyền, audit, retention và giảm phạm vi backup là các biện pháp **bổ sung cho nhau**.

## 16. Vòng đời dữ liệu: thu thập → dùng → chia sẻ → hết hạn → xóa

Minimized sharing phải có **lifecycle**; không thể dừng ở lúc thiết kế DTO.

```mermaid
flowchart TD
    IN["Thu thập và phân loại<br/>data owner + purpose"]
    STORE["Lưu nguồn chính<br/>tenant/resource policy"]
    USE["Sử dụng hợp lệ<br/>AuthZ tại điểm nhận"]
    DERIVE["Tạo bản sao dẫn xuất<br/>đã duyệt + lineage"]
    RETAIN["Retain có hạn<br/>trạng thái và TTL"]
    DELETE["Delete / expire / revoke<br/>theo loại bản sao"]
    VERIFY["Đối chiếu và audit<br/>kiểm tra các hệ thống liên quan"]

    IN --> STORE
    STORE --> USE
    USE --> DERIVE
    STORE --> RETAIN
    DERIVE --> RETAIN
    RETAIN --> DELETE
    DELETE --> VERIFY
```

### 16.1. Data lineage: biết những nơi đã nhận bản sao

Một bản ghi nguồn có thể đi qua:

```text
contract-91
  ├─ Contract Database (canonical source)
  ├─ Search Index (OCR + snippet)
  ├─ Notification Event / DLQ
  ├─ PDF Export Object
  ├─ Analytics Dataset
  ├─ Provider Notification Request
  ├─ Backup Snapshot
  └─ Observability / Debug Artifact
```

**Data lineage** không nhất thiết phải có bảng liệt kê từng byte được copy. Nhưng hệ thống cần đủ metadata để biết **loại bản sao**, **owner**, **nguồn**, **sink**, **chính sách lưu/xóa**, **đường truy cập** và **bằng chứng xử lý**.

Ví dụ một bản đồ quản trị:

| Copy category | Owner | Access policy | Retention trigger | Xử lý khi nguồn bị xóa |
| --- | --- | --- | --- | --- |
| Document record | Documents | Tenant/resource ACL | Nghiệp vụ hoàn tất/chính sách dữ liệu | Xóa hoặc giữ theo điều kiện đã duyệt |
| Search index | Search owner | Security trimming | Document change/delete | Remove/reindex có kiểm chứng |
| Notification payload | Notifications | Job-scoped | Job complete + retry window | Expire/remove theo policy |
| Export object | Export Service | Job/recipient-scoped | TTL hoặc hết nhu cầu | Object lifecycle/delete |
| Analytics projection | Analytics owner | Dataset-specific | Dataset retention | Purge/recompute khi cần |
| Audit event | Security audit owner | Restricted audit role | Audit retention | Theo chính sách audit/điều kiện giữ |
| Backup | Platform/DR owner | Restore-only role | Backup schedule/retention | Không tự hứa xóa tức thì |
| Provider copy | Integration owner | Provider agreement/controls | Provider retention | Gửi yêu cầu xóa và đối chiếu khi được hỗ trợ |

### 16.2. Deletion event cũng cần được thiết kế

Khi tài liệu bị xóa hoặc quyền truy cập thay đổi, có thể phát **event trạng thái tối thiểu** tới những sink cần cập nhật. Consumer cần xử lý tombstone/delete idempotently.

```json
{
  "eventType": "contract.deleted.v1",
  "eventId": "evt-991",
  "contractId": "contract-91",
  "occurredAt": "2026-12-03T05:00:00Z"
}
```

Event không chứa bản raw hồ sơ. Nhưng nó cũng cần broker ACL, nguồn đáng tin và thứ tự/phiên bản hợp đồng. Một delete event đến trước create/update event do xử lý out-of-order có thể khiến bản sao xuất hiện trở lại.

### 16.3. Chống “data resurrection”

Các tình huống dữ liệu quay trở lại sau khi xóa:

- Một consumer xử lý lại message create/update cũ.
- Cache repopulate từ snapshot đã cũ.
- Restore DB backup không áp dụng lại deletion records.
- Indexer đồng bộ lại từ data lake còn bản sao.
- Job đã enqueue trước khi xóa vẫn xuất file sau khi tài liệu bị thu hồi.

Tùy kiến trúc, có thể dùng:

- Tombstone/version hoặc deletion registry từ nguồn có thẩm quyền.
- Thứ tự sự kiện/monotonic version và idempotency logic.
- Kiểm tra trạng thái tài nguyên tại lúc phát hành dữ liệu.
- Quá trình reconcile sau restore/replay.
- Kế hoạch xóa downstream cùng **test tái tạo dữ liệu**.

Không bảo đảm thứ tự tuyệt đối của tất cả hệ thống phân tán chỉ bằng cách thêm timestamp vào event. Cần cơ chế consistency rõ ràng.

### 16.4. Deletion khác revocation

**Deletion** cố làm bản ghi hoặc bản sao không còn tồn tại theo chính sách. **Revocation** làm quyền sử dụng một credential/link/grant không còn được hệ thống chấp nhận.

Thu hồi signed URL không xóa bản PDF còn trong storage; xóa file storage không thu hồi bản đã gửi email; revoke token không xóa dữ liệu đã tải về máy khác. Các bước này phải được **kết hợp theo phạm vi dữ liệu thực tế**.

## 17. Masking, hashing, tokenization và pseudonymization

Những kỹ thuật biến đổi dữ liệu là **biện pháp hỗ trợ**, không phải phép chứng minh mọi bản sao đã an toàn.

| Kỹ thuật | Cơ chế | Giúp gì | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Redaction** | Loại hoặc thay thế trường nhạy cảm khỏi một output | Giảm dữ liệu bị công bố | Các bản sao khác có thể vẫn giữ bản gốc |
| **Masking** | Hiển thị một phần như 4 ký tự cuối | Giảm lộ trực tiếp trên UI/log | Không phù hợp nếu phần còn lại đủ định danh |
| **Hashing** | Hàm một chiều theo giả định mật mã | So khớp mà không phải giữ plaintext trong một số use case | Dữ liệu miền nhỏ/dễ đoán có thể bị brute force/lookup |
| **Salted password hash** | Hàm password-hashing với salt và chi phí phù hợp | Lưu verifier mật khẩu thay plaintext | Không dùng cho mục đích mã hóa hoặc khôi phục giá trị cũ |
| **Pseudonymization** | Thay identifier bằng giả danh | Giảm việc lộ danh tính trực tiếp | Có thể tái định danh qua mapping/context |
| **Tokenization** | Thay giá trị bằng token và giữ map an toàn | Tách consumer khỏi giá trị gốc | Token vault và quyền detokenize là ranh giới nhạy cảm |
| **Encryption** | Mã hóa dữ liệu để bên có khóa giải mã | Bảo vệ bí mật khi lưu/truyền | Recipient/actor có decrypt permission vẫn thấy bản rõ |
| **Aggregation** | Tổng hợp count/sum theo nhóm | Có thể tránh gửi record-level data | Nhóm nhỏ và query kết hợp vẫn có thể lộ |
| **Anonymization** | Xử lý nhằm không còn định danh được theo tiêu chí/rủi ro áp dụng | Có thể giảm yêu cầu truy cập dữ liệu cá nhân | Rất khó chứng minh trong nhiều tình huống; cần đánh giá |

### 17.1. Hash trực tiếp email không tự làm email trở nên ẩn danh

Email có thể bị đưa vào dictionary để hash rồi đối chiếu với dataset nếu dùng một fast hash cố định. Ngay cả mã hash có salt có thể vẫn cho phép liên kết hoặc suy luận tùy cách sử dụng.

Nếu mục tiêu chỉ là đếm user hoặc deduplicate, hãy chọn thiết kế phù hợp với threat model: aggregate ngay nguồn, mã token có mapping được kiểm soát, pseudonymous ID với scope phù hợp hoặc kỹ thuật khác. **Không đưa ra kết luận ẩn danh chỉ vì chuỗi trông không đọc được**.

### 17.2. Tokenization phải phân quyền giải token

Ví dụ Payment Service lưu một tài khoản thanh toán và trả token tham chiếu cho các module khác. Nếu bất kỳ service nào đều gọi `detokenize(token)` thành công, token đã trở thành một đường đọc dữ liệu gốc.

Token service cần kiểm:

- Caller/workload identity, tenant, mục đích và action.
- Token thuộc resource/record nào, còn hiệu lực hay không.
- Ai được tạo/giải token, quota và audit.
- Hạn dùng/revocation của token theo nghiệp vụ.
- Quyền truy cập vault/mapping và việc sao chép bản rõ trong log.

Đừng dùng token có thể đoán hoặc raw database ID làm **bằng chứng quyền**.

### 17.3. Encryption at rest và envelope encryption

Mã hóa storage có thể rất quan trọng, nhưng không sửa được một API lộ dữ liệu plaintext cho sai người. Một service có quyền giải mã mọi tenant vẫn tạo blast radius lớn nếu bị RCE.

Trong envelope encryption, Data Encryption Key có thể được giải mã trong process có quyền sử dụng; đây vẫn là một vùng chứa raw key/plaintext cần giới hạn. Thiết kế tốt có thể kết hợp key scope, IAM, KMS policy, data API và dataset retention.

### 17.4. Dùng bản tổng hợp ở độ chi tiết hợp lý

Aggregate `COUNT(*)` có thể đủ cho dashboard tổng quan. Nhưng nếu một nhóm chỉ có một người, hoặc cho phép filter lặp để suy ra một bản ghi, vẫn có rủi ro tiết lộ.

Biện pháp có thể bao gồm minimum group size, hạn chế truy vấn quá chi tiết, rate limiting, kiểm tra mục đích hoặc kỹ thuật tăng riêng tư phù hợp. Mức độ bảo vệ phải được **đánh giá theo yêu cầu và threat model**, không tự khẳng định một phép tổng hợp đơn giản luôn bảo đảm riêng tư.

## 18. Quyền và danh tính: copy ít không đồng nghĩa mặc nhiên đúng quyền

Một DTO tối thiểu chứa đúng email vẫn có thể là rò rỉ nếu **recipient không được phép xem email đó**.

### 18.1. Tại mọi điểm nhận và dùng dữ liệu

1. **Xác thực nguồn** và identity của actor/workload.
2. **Phân quyền** theo action, tenant, resource, trạng thái và mục đích.
3. **Giới hạn dữ liệu** thành trường/bản ghi cần cho use case.
4. **Kiểm tra destination** và quyền người nhận khi phát dữ liệu.
5. **Giới hạn thời gian** access/copy và TTL phù hợp.
6. **Ghi audit có kiểm soát**, không log raw data.
7. **Xử lý lỗi an toàn** nếu policy/destination không khả dụng.

### 18.2. Không lấy tenant từ một field client tự khai

Một request `GET /contracts/contract-91?tenantId=tenant-B` có thể có ID đúng cú pháp nhưng không có quyền. Tenant scope phải lấy từ principal/grant đã xác minh và được kiểm tra ở **điểm nhận dữ liệu**.

Tương tự, một worker có token xác thực identity chỉ chứng minh worker là ai. Token đó không tự chứng minh user khởi tạo job có quyền đọc hợp đồng. Cần job authorization và grant theo resource.

### 18.3. Shared credential tạo đường bypass

Notifications có thể chỉ nhận event tối thiểu nhưng vẫn có DB admin password của Documents. Khi bị RCE, nó có thể bỏ qua public API và đọc mọi dữ liệu. Minimized sharing cần đi cùng:

- Service account và DB role riêng, quyền tối thiểu.
- IAM/KMS, broker ACL và network limits theo nhiệm vụ.
- Data API hoặc policy ở nơi lưu trữ có khả năng cưỡng chế độc lập.
- Tách control plane và runtime để consumer không tự cấp quyền.

**Ranh giới code và ranh giới quyền thực thi là hai việc khác nhau.**

## 19. Fail securely khi nguồn hoặc policy không khả dụng

| Sự cố | Hành vi an toàn | Đường lỗi dễ rò |
| --- | --- | --- |
| Documents API timeout | Retry có hạn hoặc báo lỗi, giữ job metadata | Gửi toàn bộ document từ backup/debug cache |
| AuthZ/Job Service không phản hồi | Không cấp dữ liệu mới thiếu chứng cứ | Worker tự tin `tenantId` ở message |
| Search index stale | Không trả snippet ngoài quyền hiện tại | Trả kết quả toàn cục vì index chưa cập nhật |
| Provider gửi thất bại | Retry với payload tối thiểu/idempotent | Dump nguyên request chứa PII vào log/DLQ |
| Worker crash | Cleanup/tự thu gom file tạm và đánh dấu job rõ | File plaintext nằm vô hạn ở volume dùng chung |
| Backup restore | Tái áp dụng policy/deletions và kiểm tra môi trường | Dữ liệu bị xóa xuất hiện trở lại trên production |
| Data masking lỗi | Không phát output nhạy cảm nếu masking bắt buộc | Fallback trả raw entity |
| Secret/token bị lộ | Revoke/rotate tại nơi thực thi, điều tra bản sao | Chỉ xóa giá trị khỏi UI |
| Storage lifecycle lỗi | Cảnh báo, giới hạn quyền và xử lý tồn dư | Coi dữ liệu đã hết TTL là đã bị xóa chắc chắn |
| Analytics pipeline error | Dừng hoặc cách ly dataset theo policy | Copy full production snapshot sang máy cá nhân để debug |

**Tính sẵn sàng không phải lý do để bỏ giới hạn dữ liệu.** Những tác vụ công khai không phụ thuộc ranh giới nhạy cảm có thể tiếp tục, nhưng một fallback không được mở quyền rộng hơn luồng chuẩn.

### 19.1. Bản sao có thể có consistency khác nguồn

Một quyền bị thu hồi ở database chính có thể chưa cập nhật tại CDN, search index, read replica hoặc cache. Thiết kế phải công bố **độ trễ chấp nhận được** và cơ chế kiểm AuthZ lại ở điểm phát dữ liệu khi cần.

Không coi dữ liệu “đã từng được phép” là quyền vĩnh viễn. Trong một số use case có thể cấp snapshot theo thỏa thuận pháp lý/nghiệp vụ; trường hợp đó cần quyền **phát snapshot** được phê duyệt riêng, không tự động kế thừa từ việc quyền đọc tạm thời đã tồn tại.

## 20. Checklist cho mỗi quyết định tạo bản sao

Trước khi một module, team hoặc provider tạo bản sao, cần trả lời:

| Nhóm kiểm tra | Câu hỏi |
| --- | --- |
| **Purpose** | Bản sao hỗ trợ use case nào? Có thể đạt mục tiêu mà không copy không? |
| **Fields/rows** | Có thể giảm trường, số record, độ chính xác hoặc dùng aggregate không? |
| **Owner** | Ai quản trị dữ liệu gốc, ai sở hữu bản sao? |
| **Recipient** | Ai thực sự có quyền nhận? Có chia sẻ tiếp không? |
| **Boundary** | Dữ liệu qua process, network, tenant, provider, region và account nào? |
| **Storage** | Những nơi nào giữ raw, derived, cached, retry và backup copy? |
| **Access** | IAM/DB/Network/ACL thực tế có đúng phạm vi không? |
| **Protection** | Encryption, isolation, key management, quota và audit phù hợp chưa? |
| **Retention** | Khi nào không còn cần? TTL và deletion trigger là gì? |
| **Deletion** | Có phát sự kiện, purge, reindex, cleanup và đối chiếu được không? |
| **Failure** | Retry, crash, outage, restore có sinh bản sao mới hoặc hồi sinh bản cũ không? |
| **Evidence** | Có bài test và telemetry đủ để chứng minh policy được thực thi? |

Một bản sao chỉ nên được thêm khi lý do **cụ thể và có thể kiểm chứng**. Các yêu cầu “để tiện debug”, “sau này biết đâu cần” hoặc “cho mọi consumer khỏi gọi API” không phải justification đủ mạnh khi dữ liệu nhạy cảm.

## 21. Kiểm thử: chứng minh không phát tán dữ liệu ngoài mục đích

Chỉ đọc sơ đồ và thấy “event đã tối thiểu” không chứng minh hệ thống không còn bản sao khác. Cần test từ **đường dữ liệu thực tế**, gồm cả error path, retry, change of permissions và restoration.

### 21.1. Ma trận kiểm thử bảo mật

| Boundary/kho dữ liệu | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **API DTO** | Thêm trường `bankAccount` vào entity nguồn | HTTP response không tự thêm trường |
| **Broker schema** | Producer cố publish `signedDocumentBody` | Contract/schema guard chặn hoặc không serialize trường này |
| **Consumer job** | Notifications nhận event của tenant khác | Owner API từ chối đọc thông tin ngoài grant |
| **DB role** | Notifications dùng workload identity truy vấn Documents DB thô | DB/Data API từ chối theo ranh giới kiến trúc |
| **DLQ** | Provider trả lỗi làm message đi vào DLQ | Không chứa raw contract/credential hoặc trường không được duyệt |
| **Tracing** | HTTP timeout sau khi fetch tài liệu | Trace không chứa raw body/PII nhạy cảm |
| **Error logger** | Thư viện HTTP ném exception có `Authorization` | Log không phát raw header/token |
| **Search** | User thiếu quyền tìm `contract-91` | Không lộ snippet, title hoặc metadata ngoài policy |
| **Cache** | User B truy cập cache được tạo cho user A | Không nhận bản riêng tư của A |
| **ACL change** | Owner thu hồi quyền của user A | Cache/CDN/search không phát thêm dữ liệu ngoài thời gian chính sách |
| **Worker output** | Export worker được giao job A, thử ghi object B | Storage policy từ chối |
| **Worker crash** | Job lỗi trước cleanup | File tạm được janitor xử lý trong retention |
| **Object retention** | Export object hết TTL | Lifecycle xóa hoặc báo lỗi nếu xóa chưa thành công |
| **Signed URL** | Link hết hạn hoặc bị thu hồi theo thiết kế | Không tải mới ngoài hiệu lực được cam kết |
| **Analytics** | Dashboard chỉ cần count | Không xuất row chứa email, bank account hoặc document body |
| **Small-group inference** | Filter đến nhóm một khách hàng | Chính sách privacy/reporting có kết quả bảo vệ phù hợp |
| **Provider egress** | Notification gửi dữ liệu template | Provider request không chứa full contract hoặc secret |
| **Test fixture** | Build/test chạy trên dataset | Không dùng production PII ngoài đường được phê duyệt |
| **Replay** | Event create cũ chạy sau delete | Không hồi sinh bản sao trái chính sách |
| **Backup restore** | Restore snapshot có record đã xóa | Deletion/tombstone reconciliation áp dụng trước phục vụ |
| **Access separation** | Runtime user thử đọc backup snapshot | Bị từ chối |
| **Rotation** | Secret cũ được thử tại provider sau revoke | Bị từ chối ở nơi chấp nhận credential |
| **Audit integrity** | Workload cố xóa log hành động của mình | Quyền audit store từ chối |
| **Positive path** | User hợp lệ ký và gửi notification | Hoạt động đúng với projection tối thiểu |

### 21.2. Contract test cho dữ liệu event

```ts
// Pseudocode kiểm tra JSON schema/hợp đồng; điều chỉnh theo test runner.
const event = toContractSignedEvent(sampleSignedContract, "evt-1");

expect(Object.keys(event).sort()).toEqual([
  "contractId",
  "eventId",
  "eventType",
  "occurredAt"
]);
expect(JSON.stringify(event)).not.toContain(
  sampleSignedContract.bankAccount
);
expect(JSON.stringify(event)).not.toContain(
  sampleSignedContract.privateBody
);
```

Kiểm tra allowlist theo **trường được phép** quan trọng hơn chỉ tìm chuỗi của một secret mẫu; mẫu có thể không xuất hiện do dữ liệu khác nhưng một field mới vẫn bị leak. Nếu schema có trường linh hoạt, cần review rõ những trường nào được truyền.

### 21.3. Test egress thực tế

Trong môi trường test có quyền, thay provider thật bằng một **mock receiver** ghi các trường và độ dài payload đã nhận, không cần giữ full PII. Đối chiếu:

- Email provider chỉ nhận trường đã duyệt.
- Egress endpoint không bị consumer tự sửa thành URL bất kỳ.
- Retry không thêm raw exception hoặc nội dung tài liệu vào payload.
- Có ràng buộc quota và không gửi trùng ngoài hợp đồng.

Khi test dùng dữ liệu nhạy cảm thật vì yêu cầu đặc biệt, không tạo một kho thử nghiệm ít bảo vệ hơn nguồn. Ưu tiên synthetic data.

### 21.4. Test xóa và restore

Một chuỗi test quan trọng:

1. Tạo contract thử nghiệm và chờ index/analytics cập nhật.
2. Tạo export object có TTL ngắn trong test.
3. Yêu cầu xóa hoặc thu hồi quyền ở nguồn.
4. Kiểm search/cache/object access bị ngăn theo policy đã định.
5. Replay một event cũ và xác nhận dữ liệu không bị hồi sinh.
6. Restore từ snapshot test, áp dụng reconciliation rồi xác minh trạng thái xóa được bảo toàn.
7. Kiểm các artifact job cũ, DLQ và audit theo retention tương ứng.

**Không được dùng dữ liệu production thật để diễn tập xóa/restore trái quy trình.** Làm trong sandbox hoặc môi trường test với tài nguyên được phép.

### 21.5. Mutation test và kiểm tra giới hạn thực

Thử tạm, trong phạm vi được cho phép:

- Thêm `privateBody` vào DTO: schema test phải thất bại.
- Bật log toàn bộ request body: log redaction test phải phát hiện.
- Bỏ predicate `tenant_id`: test truy cập chéo tenant phải thất bại.
- Cho Notifications đọc DB role rộng: IAM/database permission test phải phát hiện.
- Bỏ deletion tombstone khi replay: test data resurrection phải thất bại.

Một unit test kiểm `canRead()` trả `false` chưa đủ nếu một worker có thể query shared database bằng admin password mà không gọi helper. **Cần test ở đúng nơi quyền được thực thi**.

## 22. Đo lường hiệu quả của minimized sharing

Không nên đo chất lượng chỉ bằng số byte giảm hoặc số field được xóa. Có những bản sao ít byte nhưng cực kỳ nhạy cảm, ví dụ một access token hoặc signed URL.

### 22.1. Chỉ số gợi ý

| Chỉ số | Ý nghĩa và cách dùng |
| --- | --- |
| Số data sinks có full entity | Giảm những nơi có bản sao vượt use case |
| Số event schemas chứa PII không cần | Phát hiện schema drift và tiêu dùng không kiểm soát |
| Số service có read access vào bảng/backup nhạy cảm | Đo phạm vi truy cập thực tế |
| Số dataset có owner và retention được duyệt | Mức độ biết và quản lý vòng đời |
| Tuổi trung bình/tối đa của export files | Phát hiện file tồn dư |
| Tỷ lệ xóa/reindex thành công | Kiểm soát bản sao sau thay đổi nguồn |
| Độ trễ revoke quyền tại cache/CDN/search | Đảm bảo cam kết thu hồi |
| Số log/trace/DLQ violations | Phát hiện đường rò do quan sát và lỗi |
| Số bản sao test dùng dữ liệu production | Đánh giá quy trình dev/test |
| Số consumer dùng shared credential admin | Đo blast radius khi một component bị chiếm |
| Số dataset được phục hồi thử rồi chưa cleanup | Tránh bản sao backup trở thành kho shadow |
| Số provider nhận dữ liệu raw ngoài yêu cầu | Rà soát egress và mục đích |

Không gửi chính dữ liệu nhạy cảm vào hệ thống metrics để đo những chỉ số này. Một bộ đếm kèm ID khách hàng làm label có thể biến giải pháp giám sát thành **một bản sao mới**.

### 22.2. Đánh giá theo mức độ nhạy cảm

Ví dụ:

- 1000 sự kiện trạng thái chứa `eventId` có thể ít rủi ro hơn một sự kiện chứa private key.
- Một bản backup toàn DB có encryption và quyền restore chặt có thể ít rủi ro hơn một CSV nhỏ chứa PII đặt trong shared chat.
- Một signed URL sống dài có thể là đường lấy file dù bản thân URL ngắn.

**Ưu tiên theo tác động và khả năng truy cập**, không chỉ dung lượng hoặc số bản sao.

## 23. Migration: thay event và kho sao chép legacy

Trong hệ thống cũ, nhiều consumer có thể đã quen với full entity event, API trả raw DTO hoặc analytics pipeline copy cả database. Cần thay đổi theo giai đoạn để không làm gián đoạn nghiệp vụ hoặc mất dữ liệu cần phục hồi.

### 23.1. Quy trình đề xuất

1. **Inventory:** Lập bản đồ source, sink, schema, quyền, consumer, retention, owner và backup.
2. **Phân loại:** Xác định trường nhạy cảm, credential, tài liệu, metadata và derived artifacts.
3. **Chọn use case ưu tiên:** Ví dụ contract notification và dashboard count — hai luồng chỉ cần rất ít thông tin.
4. **Thiết kế contract mới:** Event v2 có allowlist, owner API với projection, data grant theo purpose.
5. **Cấp quyền hẹp:** Tách service identity, DB roles, broker ACL, storage prefix và quyền đọc backup.
6. **Chuyển consumer:** Dùng dual-read hoặc shadow testing có kiểm soát mà **không nhân đôi PII vào thêm nhiều nơi**.
7. **Dừng phát bản sao mới:** Khóa producer/event schema legacy; bỏ `SELECT *` và raw entity serialization.
8. **Xử lý bản sao cũ:** Theo retention/tombstone/deletion plan, purge DLQ/search/cache/export và đối chiếu provider theo khả năng.
9. **Thu hồi credential/đường bypass:** Bỏ shared DB password, endpoint tải raw secret hoặc quyền truy cập object store dư.
10. **Kiểm chứng:** Negative tests, actual IAM permissions, telemetry, replay/restore tests và audit.
11. **Vận hành:** Alert schema drift, retention failure, data sink mới và thay đổi policy không duyệt.

### 23.2. Lưu ý khi duy trì hai phiên bản event

Nếu cùng lúc phát `contract.signed.v1` chứa full entity và `contract.signed.v2` tối thiểu, khả năng rò vẫn tồn tại trên luồng v1. Cần owner, consumer inventory, deadline, retention và kế hoạch dừng phiên bản cũ.

Với quá trình migrate cần backfill, hãy tạo **backfill projection** thay vì copy toàn nguồn nếu có thể. Khi bắt buộc dùng raw data, phải tách quyền/kho, encryption, audit, retention và cleanup rõ.

### 23.3. Không làm “reduced schema” thành fail-open

Một consumer cũ có thể không chạy với event mới. Không nên fallback sang tải full contract hoặc dùng database admin credential để tránh sửa consumer. Thay vào đó, bổ sung đúng contract/adapter, tạm trả lỗi hoặc trì hoãn xử lý có kiểm soát cho tới khi tương thích.

## 24. Bài thực hành: giải quyết tình trạng copy dữ liệu của Document Platform

### 24.1. Hiện trạng

```text
Client -> Document API -> Documents DB
               |
               +-> broker: event chứa full ContractEntity
               |       |
               |       +-> Notifications -> Email Provider
               |       +-> Analytics -> Data Lake
               |       +-> DLQ (retention 90 ngày)
               |
               +-> request/response logs -> APM provider
               +-> Export Worker -> temp PDF -> Object Storage
               +-> Search Index (full OCR text)
               +-> QA uses full production DB dumps

Quyền triển khai:
  - Notifications và Analytics dùng chung DB_USER=app_shared
  - app_shared có SELECT mọi tenant và UPDATE tài liệu
  - Export Worker có thể đọc mọi storage bucket và mọi secret
  - Log tracing tự capture full request/response
  - Backup có encryption nhưng mọi CI deploy job được quyền restore

Thay đổi dữ liệu:
  - Khi tài liệu bị xóa ở DB chính, index và analytics không xử lý delete
  - Export file còn trong bucket nếu job crash
  - Signed URL tải file tồn tại 7 ngày
  - Provider email có retry history riêng, không có owner theo dõi retention
```

### 24.2. Nhiệm vụ

1. **Vẽ data-flow** và đánh dấu ít nhất mười nơi có bản sao hoặc bản dẫn xuất, phân biệt source, sink và backup/DR.
2. **Phân loại dữ liệu:** PII, nội dung hợp đồng, credential, metadata, OCR và bearer URL; xác định mức nhạy cảm theo use case.
3. **Xây ma trận sharing:** mỗi consumer cần những field/record nào, quyền nhận, thời gian lưu và owner?
4. **Thiết kế event v2:** chỉ gửi thông tin cần kích hoạt nghiệp vụ, tránh full entity; nêu cách consumer xin projection khi cần.
5. **Giới hạn data owner API:** kiểm AuthN/AuthZ, tenant, resource, job grant và DB role tại lúc dùng.
6. **Thiết kế dữ liệu analytics:** đếm hợp đồng ký theo ngày mà không copy PII không cần; nêu rủi ro inference của nhóm nhỏ.
7. **Giảm telemetry:** xác định những field được phép log/trace và kiểm thử error path.
8. **Tạo lifecycle:** cleanup temp/export, retention DLQ, purge/reindex search và dữ liệu tại provider; giải thích backup exception.
9. **Đánh giá deletion:** khi hợp đồng bị xóa, thiết kế tombstone/version và xử lý replay/restore để tránh data resurrection.
10. **Viết test:** ít nhất tám negative tests, ba positive tests, và một kịch bản worker bị chiếm.
11. **Lập kế hoạch migration** theo giai đoạn với fallback không mở quyền và phương án xử lý dữ liệu cũ.
12. **Ghi ADR:** lựa chọn giữa full event, projection và owner API; tradeoff về latency, availability, consistency và retention.

### 24.3. Hướng giải tham khảo

**Các bản sao cần kiểm kê:** primary DB, broker retention, Notifications memory, DLQ, provider payload, Analytics data lake, APM logs/traces, OCR search index, PDF temp folder, export object, signed URL, QA production dump, backup snapshot và restore environment.

**Thiết kế mới:** Documents sở hữu dữ liệu, policy và projection. Event chỉ mang contract ID/event ID cần cho consumer, không mang full entity. Notifications gọi API bằng identity riêng và grant theo job; Analytics nhận aggregate hoặc view được duyệt. Search index chỉ giữ trường cần thiết, có security trimming. Export Worker đọc qua Data API, giới hạn object/prefix/TTL và dọn file tạm sau job.

**Quyền runtime:** Bỏ `app_shared` và quyền DB/secret rộng; tách identity Notifications, Analytics, Export Worker, Backup/DR và CI build/deploy. Runtime bình thường không có quyền restore snapshot hoặc xóa audit.

**Lifecycle:** Tạo retention và owner cho broker/DLQ/analytics/export/provider; deletion event có version/tombstone; sink xử lý idempotent, reindex và reconciliation khi replay/restore. Backup được bảo vệ và giữ theo chính sách được duyệt, không tuyên bố xóa tức thì nếu snapshot còn hạn.

**Kiểm thử:** Event/HTTP/log không chứa privateBody/bankAccount; Analytics không truy vấn được PII ngoài quyền; Notifications không đọc DB Documents; user tenant B không nhận cache/search của A; job crash không để file tạm vô hạn; replay không làm sống lại dữ liệu; signed URL bị xử lý theo TTL; restore test tái áp dụng deletion.

**Rủi ro còn lại:** Một worker đang xử lý job hợp lệ có thể xem dữ liệu của chính job nếu bị RCE; backup và provider có bản sao được phép nhưng vẫn cần bảo vệ và khả năng xử lý sự cố. Owner API có thể thành điểm phụ thuộc availability, cần timeout, quota, retry/idempotency và policy lỗi **không được mở dữ liệu**.

## 25. Architecture Decision Record mẫu

```text
ADR-089: Giảm bản sao dữ liệu nhạy cảm giữa các module

Bối cảnh:
- Documents chứa thông tin nhiều tenant, hợp đồng và metadata nhạy cảm.
- Legacy event/DTO/CDC và logging đang nhân bản full entity.
- Consumer có DB credential rộng; deletion ở nguồn không lan tới sink.
- Backup/DR cần giữ dữ liệu theo chính sách phục hồi riêng.

Quyết định:
- Documents là data/policy owner; mọi consumer xác thực và được
  phân quyền theo use case, tenant, resource, job, action và thời hạn.
- Event chỉ phát trường cần thiết theo schema/version đã duyệt.
- Notifications lấy notification projection qua owner API; không đọc DB
  hoặc nhận raw contract trong event/queue/DLQ.
- Analytics ưu tiên aggregate hoặc dataset hẹp có owner và retention;
  không copy full production entity chỉ để thống kê cơ bản.
- API response và logs/traces dùng allowlist; không spread raw ORM entity.
- Search/cache/index/embedding được quản lý như bản sao dẫn xuất,
  có quyền, TTL và cơ chế cập nhật/xóa theo nguồn.
- Worker có identity/grant hẹp, file tạm có cleanup và output TTL.
- Provider nhận dữ liệu tối thiểu, destination đã duyệt, quyền và
  retention được kiểm soát theo hợp đồng/quy trình.
- Backup/DR tiếp tục tồn tại vì mục đích phục hồi, có IAM/encryption,
  retention, restore approval và reconciliation sau restore.
- Data deletion/tombstone, replay protection và reconciliation là
  một phần của hợp đồng đồng bộ các bản sao.
- CI kiểm schema drift, leak tests, runtime IAM và lifecycle policy.

Phương án không chọn:
- Gửi full ContractEntity cho mọi consumer để tránh API calls.
- Copy database production nguyên bản cho analytics hoặc test mặc định.
- Chỉ mã hóa các bản sao rồi cho mọi service quyền decrypt.
- Tin rằng xóa source row là mọi index/backup/provider copy đã biến mất.

Đánh đổi:
- Thêm owner API/projection, AuthZ khi dereference và latency.
- Consumer phải xử lý timeout, retry, schema version và consistency.
- Cần catalog/lineage, ownership, TTL, delete pipeline và kiểm thử.
- Backup immutable và provider có retention riêng cần mô tả trung thực
  thay vì hứa xóa tức thì vượt khả năng kỹ thuật.

Kiểm thử chấp nhận:
- Event/HTTP/DLQ/trace không phát trường nhạy cảm ngoài contract.
- Consumer không đọc chéo tenant và không có DB admin bypass.
- Search/cache/export không trả dữ liệu khi quyền bị thu hồi theo policy.
- Replay/delete/restore không làm hồi sinh dữ liệu trái chính sách.
- Export job crash được cleanup; provider nhận payload tối thiểu.
- Backup restore vẫn đáp ứng phục hồi nhưng runtime không được tải backup.
- Positive path notification, export, analytics và restore được duy trì.

Rủi ro còn lại:
- Bản sao phục hồi và dữ liệu đã phát tới recipient/provider vẫn tồn tại
  theo thời hạn và quyền được duyệt, có nguy cơ bị chiếm.
- Những bản dẫn xuất có thể cho phép suy luận/tái định danh; cần review.
- Data owner API/IdP/DR control plane là phụ thuộc chung cần hardening
  và phản ứng sự cố độc lập.
```

## 26. Checklist thiết kế và vận hành

- [ ] Đã phân loại dữ liệu nguồn, các trường nhạy cảm, credential và dữ liệu dẫn xuất.
- [ ] Có sơ đồ data flow gồm cả queue, DLQ, logs, traces, search, cache, export, analytics, backup và provider.
- [ ] Mỗi bản sao có owner, mục đích rõ, phạm vi dữ liệu và người nhận được duyệt.
- [ ] Chỉ thu thập và trả những trường/bản ghi cần thiết; không dùng `SELECT *` hoặc full entity khi không cần.
- [ ] DTO, event và outbound payload sử dụng allowlist và schema/version được review.
- [ ] Trường nhạy cảm thêm vào entity không tự xuất hiện trong contract công khai.
- [ ] Event broker/CDC chỉ phát bảng/cột/record theo chính sách; consumer ACL có phạm vi hẹp.
- [ ] Consumer dùng identity riêng và Data API có AuthZ, không dùng shared DB admin credential.
- [ ] Queue message và DLQ không chứa raw secret, PII hoặc document body ngoài mục đích được duyệt.
- [ ] Search/OCR/vector index có security trimming, data owner và quy trình xóa/reindex.
- [ ] Cache/CDN phân biệt actor/tenant/resource phù hợp; không dùng cache key làm bằng chứng AuthZ.
- [ ] Signed URL được xử lý như bearer capability, giới hạn object/action/TTL và không ghi vào log dư.
- [ ] Logs/metrics/traces/error reporter không ghi raw payload, token hoặc PII không cần thiết.
- [ ] Browser/client-side telemetry và SDK không thu thập nội dung nhạy cảm ngoài mục đích.
- [ ] Export worker được cô lập theo job, không giữ secret/DB/storage quyền rộng.
- [ ] File tạm, PDF export, thumbnail và output objects có lifecycle cleanup và retention rõ.
- [ ] Analytics ưu tiên aggregate/projection; dữ liệu test ưu tiên synthetic fixtures.
- [ ] Pseudonymization/hash/tokenization/aggregation có đánh giá rủi ro tái định danh.
- [ ] Provider nhận dữ liệu tối thiểu ở destination được duyệt, có kiểm soát retry và retention.
- [ ] Backup/replica có encryption, IAM, restore approval, retention và owner độc lập với runtime thường.
- [ ] Không hứa xóa tức thì dữ liệu trong backup immutable nếu thực tế phải chờ hết retention.
- [ ] Data lineage biết những sink cần xóa/expire/reconcile khi nguồn thay đổi hoặc bị xóa.
- [ ] Có tombstone/version/idempotency ngăn replay hoặc restore làm hồi sinh dữ liệu.
- [ ] Deletion và revocation được phân biệt, xử lý cả storage, cache, signed link và bản bên ngoài khi có thể.
- [ ] Khi policy hoặc data owner API lỗi, không fallback sang bản raw/credential toàn quyền.
- [ ] Tách quyền truy cập dữ liệu, quyền sửa IAM/trust policy và quyền đọc/xóa audit.
- [ ] Có negative/positive tests ở HTTP, DB, broker, storage, egress, search, cache và log.
- [ ] Đã kiểm tra permission thực tế bằng workload identity, không chỉ mock một helper.
- [ ] Có test crash/retry, revoke, replay và restore theo đúng chính sách retention.
- [ ] CI/observability phát hiện schema drift, copy sink mới, lifecycle failure và quyền mở rộng ngoài phê duyệt.
- [ ] Đã ghi quyết định, đánh đổi, ngoại lệ, rủi ro còn lại và kế hoạch migration trong ADR.

## 27. Câu hỏi tự đánh giá

1. Vì sao một full entity event có thể gây rủi ro dù broker được mã hóa khi truyền và lưu?
2. Một bản sao logic khác một bản replica vật lý ở điểm nào? Chúng có cùng chính sách quyền không?
3. Minimized sharing khác least privilege và encapsulation ở điểm nào?
4. Năm chiều tối thiểu hóa dữ liệu là gì? Vì sao chỉ giảm field count chưa đủ?
5. Vì sao truyền `contractId` thay full entity có thể vẫn chưa an toàn nếu consumer có shared DB admin credential?
6. Tại sao DTO/event nên sử dụng field allowlist thay vì spread ORM entity?
7. Vì sao việc lấy đúng cột bằng SQL projection có ích dù HTTP response đã lọc dữ liệu?
8. Một contract được gửi sang queue có thể bị copy ở những nơi nào ngoài consumer chính?
9. Tại sao một trường như `eventId` hoặc `contractId` có thể vẫn là metadata nhạy cảm?
10. Trong search index, snippet, count, OCR text và embedding có thể làm lộ dữ liệu như thế nào?
11. Thêm `tenantId` vào cache key đã đủ kiểm soát quyền khi các user trong tenant có ACL khác nhau chưa?
12. Vì sao một signed URL có thể là bản sao của **quyền truy cập** dù không chứa file?
13. Error logging và APM có thể làm lộ dữ liệu ngoài request thành công ra sao?
14. Worker export có thể tạo những loại bản sao nào tồn tại sau khi job crash?
15. Khi gửi email thông báo, tại sao provider không cần nhận full nội dung hợp đồng?
16. Analytics chỉ cần count có những lựa chọn gì để tránh copy record-level PII?
17. Hash email trực tiếp có bảo đảm ẩn danh tuyệt đối không? Vì sao?
18. Tokenization giải quyết điều gì và quyền detokenize cần được bảo vệ ra sao?
19. Vì sao encryption at rest không thay thế data minimization hoặc AuthZ?
20. Xóa một row ở primary database có đồng nghĩa row ấy biến mất ngay khỏi backup không?
21. Data resurrection có thể xảy ra sau replay, cache refresh hoặc restore như thế nào?
22. Deletion và revocation khác nhau ra sao khi có export object và signed URL?
23. Những test nào chứng minh log/DLQ không phát PII khi downstream provider lỗi?
24. Nếu Notifications chỉ dùng DTO tối thiểu nhưng có quyền đọc Documents DB, blast radius khi RCE còn gì?
25. Bạn sẽ đo hiệu quả của minimized sharing bằng chỉ số nào mà không tạo thêm dữ liệu nhạy cảm trong metrics?
26. Nếu consumer cũ yêu cầu full entity để hoạt động, migration nào tránh fallback mở quyền?
27. Một bản sao phục hồi được phê duyệt cần điều kiện nào để không thành kho dữ liệu dùng chung không kiểm soát?
28. Nếu một đối tác hoặc người dùng đã tải dữ liệu, điều gì giới hạn khả năng “thu hồi” bản sao đã phát?

**Ghi nhớ:** **Tránh copy dữ liệu nhạy cảm** không phải mục tiêu xóa mọi replica, mà là **chỉ tạo và chia sẻ bản sao có mục đích, quyền, phạm vi và vòng đời rõ ràng**. Hãy ưu tiên projection, DTO allowlist, aggregate, owner API và job grant thay cho full entity; kiểm soát broker, log, cache, index, export, analytics, provider và backup như những nơi dữ liệu thật sự có thể tồn tại. Encryption và masking là lớp hỗ trợ, không thay thế phân quyền và retention. Khi kết hợp least privilege, encapsulation, complete mediation, data lineage, xóa/thu hồi có kiểm chứng và kiểm thử âm tính ở runtime, một sự cố tại một module sẽ khó làm lộ những dữ liệu mà module đó vốn không cần nắm giữ.
