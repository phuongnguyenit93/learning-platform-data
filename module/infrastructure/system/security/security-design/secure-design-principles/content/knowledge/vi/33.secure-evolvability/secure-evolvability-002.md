# Thay đổi mà không phá security invariant

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **security invariant** (bất biến bảo mật) là gì và tại sao một hệ thống có thể thay đổi công nghệ, cấu trúc, quy trình mà vẫn phải duy trì các thuộc tính an toàn cốt lõi.
- Chuyển các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, ranh giới tin cậy và xử lý lỗi an toàn** thành điều kiện có thể kiểm chứng.
- Xác định những thay đổi dễ phá bất biến: tách service, đổi thư viện xác thực, sửa schema, mở cache, thêm async job, thay policy, triển khai feature flag hoặc di chuyển dữ liệu giữa tenant.
- Thiết kế **migration, test, rollout, observability, rollback và quyết định phát hành** để không xuất hiện khoảng thời gian hệ thống chấp nhận hành vi trái chính sách.
- Phân tích trường hợp thay đổi kiến trúc, lập bảng rủi ro và đưa ra tiêu chí chấp nhận dựa trên bằng chứng thay vì chỉ dựa vào việc build hoặc các luồng nghiệp vụ thành công.

**Bối cảnh module:** Chủ đề thuộc chương *Secure evolvability* của mô-đun *Secure Design Principles*. Module hướng tới việc vận dụng nguyên tắc thiết kế an toàn, xác định trust boundary, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai. Tính tiến hóa an toàn có nghĩa là **hệ thống được phép thay đổi cách thực hiện, nhưng các bảo đảm an toàn đã cam kết không bị mất trong quá trình thay đổi**.

## 1. Security invariant là gì?

### 1.1. Bất biến mô tả điều luôn phải đúng

Một **security invariant** là một thuộc tính hoặc ràng buộc bảo mật mà hệ thống phải duy trì đối với mọi trạng thái và hành động thuộc phạm vi đã xác định. Nó cần tồn tại xuyên suốt các phiên bản phần mềm, thành phần hạ tầng, cơ chế tích hợp và giai đoạn chuyển đổi.

Ví dụ:

> Một người dùng thuộc tenant A không thể đọc hoặc sửa dữ liệu của tenant B nếu không có ủy quyền hợp lệ, bất kể yêu cầu đi qua API mới, service cũ, cache, worker hay luồng batch.

Ở đây, bất biến là **không truy cập chéo tenant trái quyền**. Cách thực hiện có thể thay đổi: phiên bản đầu dùng truy vấn SQL có lọc tenant, phiên bản sau dùng service riêng cùng policy engine, rồi thêm row-level security. Bất biến vẫn phải đúng.

Một ví dụ khác:

> Khi không xác minh được quyền thực hiện thao tác nhạy cảm, hệ thống không được tự động cho phép thao tác đó.

Đây là cách diễn đạt cụ thể của **fail securely**. Với thao tác không yêu cầu quyền, điều kiện khác có thể áp dụng; cần xác định phạm vi thay vì tuyên bố mọi request đều phải bị từ chối khi có lỗi bất kỳ.

### 1.2. Bất biến, yêu cầu, cơ chế và kiểm thử khác nhau

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| **Bất biến** | Không trả dữ liệu tenant khác cho chủ thể không được ủy quyền | Kết quả an toàn phải luôn đúng |
| **Yêu cầu bảo mật** | API phải kiểm tra tenant đã xác minh và quyền trên tài nguyên trước khi đọc dữ liệu | Điều kiện thiết kế được dẫn xuất từ bất biến |
| **Cơ chế** | Policy engine, bộ lọc tenant trong truy vấn, RLS, identity propagation | Cách triển khai để thực thi yêu cầu |
| **Kiểm thử** | Tài khoản tenant A thử đọc/sửa tài nguyên tenant B qua tất cả endpoint | Bằng chứng một tập hành vi đã được kiểm chứng |
| **Tín hiệu giám sát** | `authz.denied`, bất thường truy cập chéo tenant, lỗi policy engine | Bằng chứng vận hành và cảnh báo nguy cơ |

Không nên phát biểu bất biến dưới dạng phụ thuộc công nghệ, ví dụ “Mọi request đi qua thư viện X”. Thư viện X có thể được thay thế hợp lệ. Thuộc tính cần bảo vệ là “Mọi thao tác trong phạm vi phải được kiểm tra đúng quyền bằng nguồn danh tính đáng tin cậy”.

### 1.3. Một bất biến tốt có thể kiểm chứng

Bất biến cần xác định rõ:

1. **Đối tượng:** tài sản, dữ liệu hoặc thao tác nào được bảo vệ.
2. **Chủ thể:** người dùng, service account, job, quản trị viên hoặc bên thứ ba nào thực hiện.
3. **Phạm vi và ngoại lệ:** môi trường, loại tài nguyên, công việc công khai hoặc quyền đặc biệt nào áp dụng.
4. **Điều kiện:** khi nào hành động được phép và điều gì phải xảy ra nếu thiếu thông tin.
5. **Bằng chứng:** kiểm thử, điều kiện ở code, policy, log hoặc cấu hình nào chứng minh hệ thống tuân thủ.

Ví dụ phát biểu mơ hồ “Không lộ dữ liệu” khó đánh giá hơn “API xuất hóa đơn chỉ trả bản ghi của tenant đã xác minh, với các trường được cấp quyền; không chứa số tài khoản đầy đủ trong response, log hay trace”.

## 2. Những bất biến bảo mật điển hình

Dưới đây là danh mục mẫu. Mỗi hệ thống phải điều chỉnh phạm vi theo threat model và yêu cầu kinh doanh, không sao chép nguyên xi thành chính sách áp dụng cho mọi nơi.

| Mã | Bất biến | Hậu quả nếu phá | Bằng chứng tối thiểu |
| --- | --- | --- | --- |
| **INV-01** | Thao tác được bảo vệ chỉ thành công sau xác thực và ủy quyền hợp lệ | Truy cập trái phép | Test request thiếu/hết hạn token, role không đủ, policy lỗi |
| **INV-02** | Không có truy cập chéo tenant trái quyền qua mọi đường đọc/ghi | Lộ hoặc thay đổi dữ liệu khách hàng khác | Test tenant isolation cho API, cache, job, export, search |
| **INV-03** | Quyền hiệu lực không lớn hơn quyền cần thiết của chủ thể và tác vụ | Leo thang đặc quyền | Review quyền token/service account, test thao tác ngoài quyền |
| **INV-04** | Bí mật không xuất hiện trong response, log, trace hoặc dữ liệu xuất không phù hợp | Lộ token, key, session | Test canary, kiểm tra telemetry, cấu hình secret handling |
| **INV-05** | Khi policy hoặc thành phần phân quyền không có kết quả đáng tin, thao tác nhạy cảm không chuyển thành `allow` | Bỏ qua bảo mật khi lỗi | Fault injection cho timeout, cache mất hiệu lực, kết nối đứt |
| **INV-06** | Thay đổi quyền/quy tắc quan trọng có thể truy vết với bằng chứng đủ tin cậy | Mất khả năng điều tra | Audit event, thử thay đổi và kiểm tra lưu/đọc đúng quyền |
| **INV-07** | Mọi đầu vào vượt ranh giới tin cậy được kiểm tra theo chính sách trước khi sử dụng cho quyết định an ninh | Giả mạo ngữ cảnh | Test header, message, metadata do client kiểm soát |
| **INV-08** | Tính toàn vẹn của cấu hình và mã triển khai được bảo vệ theo quy trình đã định | Chạy chính sách sai hoặc artifact bị thay thế | Artifact provenance, review cấu hình, kiểm tra deploy |
| **INV-09** | Thao tác có ảnh hưởng lớn được thực thi theo giới hạn, phê duyệt và điều kiện an toàn đã quy định | Hành động phá hủy/lạm dụng | Test giới hạn thao tác, phân quyền, xác nhận và rollback |

Cần tránh biến danh mục thành các khẩu hiệu. Với mỗi dòng, hãy xác định **owner, hệ thống chịu trách nhiệm, cách vi phạm có thể xảy ra, và nơi thực thi kiểm soát**.

## 3. Biểu diễn bất biến thành hợp đồng bảo mật

### 3.1. Diễn đạt điều kiện logic

Giả sử `r` là yêu cầu đọc tài nguyên riêng tư, `actor(r)` là chủ thể đã xác thực, `resource(r)` là tài nguyên đích.

Có thể mô tả bất biến:

```text
For every private-resource read request r:

allow(r) =>
    authenticated(actor(r))
    AND authorized(actor(r), "read", resource(r))
    AND tenantScopeVerified(actor(r), resource(r))
    AND policyDecisionIsValid(r)
```

Đây là **điều kiện cần** cho việc cho phép, không phải công thức khẳng định rằng đủ bốn điều kiện là chắc chắn phải cho phép. Hệ thống có thể có thêm ràng buộc: trạng thái đối tượng, nhãn dữ liệu, giới hạn địa lý, thời gian hiệu lực, quy tắc chống gian lận hoặc yêu cầu phê duyệt.

Một bất biến khác về bí mật:

```text
For each secret s and public response or telemetry export e:
    if not explicitly authorizedToReceive(e.destination, s):
        containsSecret(e, s) == false
```

Đây là phát biểu cần được cụ thể hóa theo các đường dữ liệu và độ nhạy cảm. Việc chỉ test một định dạng token hoặc một endpoint không chứng minh đã bao phủ toàn bộ trường hợp.

### 3.2. Hợp đồng nghiệp vụ và hợp đồng bảo mật phải cùng tồn tại

Một API có thể giữ hợp đồng nghiệp vụ “Trả hóa đơn theo ID” qua nhiều phiên bản, nhưng hợp đồng bảo mật còn yêu cầu:

- Danh tính và tenant dùng cho phân quyền đến từ ngữ cảnh được xác minh ở phía server.
- Không được phép đọc tài nguyên tenant khác dù biết ID có thật.
- Các trường trong kết quả bị giới hạn theo quyền và mục đích.
- Cache không trả nội dung thuộc phiên hoặc tenant khác.
- Mọi nhánh lỗi không tiết lộ thêm thông tin bị bảo vệ.

Nếu chỉ so sánh JSON schema đầu ra hoặc bộ test “200 OK”, ta có thể bỏ sót một API vẫn chạy đúng chức năng nhưng không còn an toàn.

### 3.3. Ma trận từ bất biến đến thực thi

| Bất biến | Điểm thực thi chính | Kiểm soát bổ sung | Kiểm thử hoặc phát hiện |
| --- | --- | --- | --- |
| Tenant isolation | Data access/policy ở service | RLS khi phù hợp, cache partition | Negative tests, kiểm tra truy vấn xuyên tenant |
| Không mở quyền khi lỗi | Authorization middleware/policy engine | Timeout, circuit breaker an toàn | Fault injection và integration test |
| Không lộ secret | SDK/app response và telemetry schema | Collector redaction, RBAC log | Canary và scan xuất dữ liệu |
| Quyền tối thiểu | IAM, workload identity | Review vai trò, giới hạn token audience | Kiểm tra thao tác ngoài quyền |
| Kiểm soát thay đổi | Build/deploy policy | Review, approval, artifact integrity | Kiểm tra cấu hình trước/sau deploy |

Mỗi bất biến nên có **nhiều điểm bảo vệ khi phù hợp**, nhưng phải ghi rõ nơi ra quyết định cuối cùng. Nhiều lớp chỉ hữu ích khi không cùng mắc lỗi giả định.

## 4. Thay đổi có thể phá bất biến bằng cách nào?

Thay đổi không chỉ là sửa code. Nâng cấp SDK, đổi cấu hình proxy, thêm sidecar, thay cache key, mở một endpoint quản trị hoặc dời job sang queue đều làm thay đổi đường dữ liệu và giả định tin cậy.

### 4.1. Những điểm thay đổi thường gây rủi ro

| Loại thay đổi | Rủi ro điển hình | Bất biến dễ bị ảnh hưởng |
| --- | --- | --- |
| Tách monolith thành microservices | Service mới tin header `user_id`/`tenant_id` từ client hoặc nội bộ không xác thực | INV-01, INV-02, INV-07 |
| Thêm cache phân tán | Cache key thiếu tenant, vai trò hoặc phạm vi dữ liệu | INV-02, INV-03 |
| Thay hệ thống IAM / JWT library | Bỏ kiểm tra audience, issuer, thuật toán hoặc thời hạn | INV-01 |
| Thay schema database | Cột tenant được phép null; truy vấn mới quên điều kiện tenant | INV-02 |
| Thêm worker/queue | Worker xử lý message giả mạo như quyền đã được ủy quyền | INV-01, INV-07 |
| Dời sang API gateway mới | Đường nội bộ bỏ qua auth middleware; proxy mở route quản trị | INV-01, INV-03 |
| Thêm observability/analytics | Ghi token, cookie, nội dung hồ sơ vào log và trace | INV-04 |
| Thay logic retry/timeout | Lỗi policy được chuyển thành kết quả mặc định allow | INV-05 |
| Thêm feature flag | Bật nhánh mới chưa kiểm tra quyền, tạo ngoại lệ vô hạn | INV-01, INV-02 |
| Chuyển kho dữ liệu hoặc đổi nhà cung cấp | Tài khoản migration quyền quá rộng, mất audit hoặc chia sẻ dữ liệu vượt chính sách | INV-03, INV-04, INV-06 |

**Không có thay đổi “chỉ là kỹ thuật” nếu nó tác động đường dữ liệu hoặc nơi ra quyết định bảo mật.** Một refactor có thể đổi thứ tự kiểm tra quyền, khiến kiểm tra trước đây diễn ra trước khi đọc dữ liệu nay lại thực hiện sau khi đã nạp dữ liệu nhạy cảm vào cache.

### 4.2. Rủi ro từ đường đi song song

Trong giai đoạn chuyển đổi, một hệ thống thường duy trì nhiều đường xử lý:

```mermaid
flowchart LR
    U["Client"] --> G["Gateway"]
    G -->|Route cũ| O["Monolith API"]
    G -->|Route mới| N["New Service"]
    O --> P["Policy/Identity"]
    N --> P
    O --> D[("Dữ liệu chung")]
    N --> D
    N --> C[("Cache mới")]
```

Dù `New Service` áp dụng chính sách tốt, bất biến vẫn có thể bị phá qua route cũ còn public, hoặc `Cache mới` không phân tách dữ liệu. Khi migration có hai hệ thống cùng tồn tại, phải kiểm chứng **hợp của mọi đường được phép gọi**, không chỉ đường mới mong muốn.

### 4.3. Rủi ro từ trạng thái quá độ

Trong triển khai rolling deployment, có thể xuất hiện:

- Service A phiên bản mới, service B phiên bản cũ.
- Schema mới với code cũ, hoặc code mới với schema cũ.
- Policy version mới nhưng cache quyền còn lưu quyết định cũ.
- Phiên đăng nhập và token được phát trước khi quyền bị thu hồi.
- Message cũ được retry sau khi đã thay schema hoặc thay quyền.

Một thiết kế đúng ở trạng thái cuối vẫn có thể **không an toàn trong 10 phút chuyển đổi**. Vì vậy phải kiểm tra invariant trên cả các trạng thái được phép tồn tại trong quá trình triển khai.

## 5. Quy trình phân tích thay đổi theo bất biến

### 5.1. Bước 1: Ghi mục tiêu và phạm vi thay đổi

Ví dụ yêu cầu: “Tách endpoint xuất hóa đơn sang `Billing Export Service` để tăng khả năng mở rộng”. Ghi rõ:

- Endpoint, message, database, cache và service bị tác động.
- Chủ thể gọi: người dùng tenant, nhân viên hỗ trợ, service account, scheduler.
- Danh sách dữ liệu ra/vào và trường nhạy cảm.
- Trạng thái trước/sau và các trạng thái migration có thể xuất hiện.
- Phương án bật/tắt rollout và phạm vi ảnh hưởng theo tenant.

Một thay đổi không có bản đồ luồng dữ liệu rất dễ bỏ sót ranh giới tin cậy mới.

### 5.2. Bước 2: Lập danh sách các bất biến bị tác động

Từ từng luồng, nối ngược đến danh mục INV:

| Điểm thay đổi | Bất biến | Câu hỏi bắt buộc |
| --- | --- | --- |
| Gateway route tới service mới | INV-01, INV-07 | Service mới có xác minh nguồn danh tính hay tin header tự khai? |
| Worker tạo file xuất | INV-02, INV-03 | Worker có lấy quyền từ message không đáng tin? |
| Object storage nhận file | INV-02, INV-04 | File xuất có bị đọc bằng URL quá rộng hoặc lâu hạn? |
| Cache quyền mới | INV-01, INV-05 | Thu hồi quyền có làm mất cache hợp lệ không? Timeout xử lý ra sao? |
| Audit pipeline | INV-06 | Có ghi được ai xuất dữ liệu, phạm vi và kết quả hay không? |

Nếu một bất biến không thể kiểm chứng với kiến trúc mới, đó là **khoảng trống cần giải quyết trước khi triển khai**, không phải việc để người vận hành “quan sát thêm” sau phát hành.

### 5.3. Bước 3: Phân tích giả định tin cậy

Hãy ghi rõ điều gì **trước đây đúng nhưng có thể không còn đúng**:

- Monolith trước đây dùng session nội bộ; service mới nhận lệnh từ queue có producer khác.
- Request ban đầu đã được kiểm tra quyền, nhưng job chạy sau 30 phút khi vai trò có thể bị thu hồi.
- Code cũ luôn truy vấn tenant đã đăng nhập; code mới dùng ID tài nguyên trong message.
- Cache trước đây chỉ sống trong một process, nay dùng chung nhiều tenant.
- Log trước đây nằm nội bộ, nay export đến dịch vụ bên ngoài.

Các giả định này cần được thay thế bằng **bảo đảm cụ thể**: xác thực workload, kiểm tra quyền tại lúc thực thi khi cần, cách giới hạn cache, chính sách dữ liệu và telemetry.

### 5.4. Bước 4: Chọn kiến trúc rồi định nghĩa bằng chứng

Đối với từng quyết định:

1. **Điểm thực thi chính:** nơi có đủ ngữ cảnh để ra quyết định đúng quyền.
2. **Lớp bổ sung:** nơi phát hiện hoặc giảm tác động khi một lớp thất bại.
3. **Bằng chứng trước deploy:** test hoặc review cấu hình cụ thể.
4. **Bằng chứng trong deploy:** chỉ số, log và điều kiện dừng rollout.
5. **Đường phục hồi:** cách tắt đường mới hoặc triển khai bản sửa mà không mở thêm quyền.

Đừng dùng một bộ unit test làm bằng chứng duy nhất cho invariant liên quan tới IAM, database, cache và queue.

## 6. Giữ bất biến tại điểm thực thi phân quyền

### 6.1. Kiểm tra quyền dựa trên ngữ cảnh đã xác minh

Ví dụ một refactor đưa logic đọc báo cáo từ monolith sang service mới.

**Cách dễ mắc lỗi:**

```typescript
// Ví dụ phản diện: caller có thể tự đặt tenantId.
async function getReportUnsafe(request: Request) {
  const tenantId = request.headers["x-tenant-id"];
  return db.findReportById(request.params.reportId, tenantId);
}
```

Đoạn này giả định header là đáng tin. Dù gateway bình thường có ghi `x-tenant-id`, một route phụ, đường nội bộ mở nhầm hoặc hệ thống queue có thể chuyển giá trị do caller tự kiểm soát.

**Mẫu an toàn hơn:**

```typescript
type VerifiedPrincipal = {
  actorId: string;
  tenantId: string;
  permissions: ReadonlySet<string>;
};

// Các giá trị này phải được xây dựng bởi lớp xác thực đáng tin cậy.
async function getReport(
  principal: VerifiedPrincipal,
  reportId: string
) {
  const canRead = principal.permissions.has("report:read");
  if (!canRead) throw new PublicNotFoundError();

  // Điều kiện tenant là một phần của câu truy vấn có thẩm quyền.
  const report = await db.findReportWithinTenant({
    reportId,
    tenantId: principal.tenantId
  });
  if (!report) throw new PublicNotFoundError();

  // Đối với tài nguyên cần kiểm tra thêm, gọi policy tại đây.
  return approvedReportFields(report);
}
```

Ví dụ trên chỉ minh họa điều kiện quyền và tenant. Trong sản phẩm thực, `VerifiedPrincipal` không được tạo từ header client không xác minh; `permissions` phải dựa trên dữ liệu ủy quyền hiệu lực, có chiến lược thu hồi hợp lý. Đối với tác vụ đặc quyền cao, cần kiểm tra chính sách chi tiết ngay trước hành động và phân quyền cả trên loại dữ liệu được trả về.

### 6.2. Không đồng nhất propagation với authorization

Khi chuyển sang microservice hoặc async job, các trường `trace_id`, `tenant_id`, `role` hay `purpose` trong HTTP header/message không tự động có thẩm quyền. Chúng là dữ liệu cần kiểm tra. Cần phân biệt:

- **Correlation context:** dùng nối trace/log giữa các hop; không dùng để cấp quyền.
- **Authentication context:** danh tính từ token/phiên hoặc chứng thực workload đã được xác minh.
- **Authorization context:** quyền gắn với tài nguyên, tenant, thao tác và điều kiện hiện hành.
- **Execution context:** job ID, thời gian, idempotency key và phiên bản yêu cầu; chưa chắc hợp lệ để tiếp tục thao tác.

Nếu worker được yêu cầu xóa dữ liệu sau nhiều giờ, một lựa chọn là tái đánh giá quyền khi thực thi; lựa chọn khác là dùng một ủy quyền có phạm vi/hạn sử dụng được ký và kiểm soát chặt. Thiết kế cụ thể tùy nghiệp vụ, nhưng phải chứng minh job không thực thi bằng quyền rộng vô hạn chỉ vì đã nằm trong queue.

## 7. Duy trì bất biến khi đổi database, schema và cache

### 7.1. Thay đổi schema theo expand–migrate–contract

Giả sử bảng `documents` trước đây chưa có `tenant_id` bắt buộc; phiên bản mới cần cô lập tenant. Đổi schema ngay lập tức có thể làm code cũ lỗi hoặc khiến ứng dụng ghi record không tenant.

Một chuỗi triển khai có kiểm soát gồm:

1. **Expand:** thêm cấu trúc tương thích, giữ các kiểm soát quyền hiện hữu; chuẩn bị code ghi tenant từ ngữ cảnh xác thực.
2. **Migrate/backfill:** gán tenant cho bản ghi cũ bằng nguồn dữ liệu đáng tin cậy, xác minh các bản ghi không thể phân loại; tuyệt đối không tự gán tenant tùy ý cho dữ liệu mơ hồ.
3. **Enforce:** đưa kiểm tra quyền và ràng buộc dữ liệu mới vào đường ghi/đọc; xác minh code cũ và code mới vẫn đáp ứng invariant khi cùng chạy.
4. **Contract:** chỉ loại bỏ cột/đường cũ khi không còn phiên bản cần nó, đã xử lý dữ liệu tồn đọng và xác nhận rollback phù hợp.

Ở mỗi bước, đánh giá trạng thái quá độ. Nếu record chưa được gán tenant, API nhạy cảm nên **từ chối/ẩn record đó** hoặc đưa vào hàng chờ xử lý kiểm soát, không trả nó cho tenant “mặc định” một cách không có căn cứ.

### 7.2. Database là lớp bảo vệ bổ sung

Khi phù hợp, có thể dùng row-level security, ràng buộc khóa ngoại bao gồm tenant hoặc repository API chỉ chấp nhận ngữ cảnh đã xác minh. Nhưng cần nhớ:

- Nếu service account có thể bỏ qua RLS hoặc kết nối có quyền quá rộng, lớp đó có thể không bảo vệ như dự kiến.
- Nếu ứng dụng thiết lập tenant session variable từ dữ liệu client tự khai, database cũng bị dẫn tới quyết định sai.
- Migration job và công cụ quản trị thường có quyền cao, cần phạm vi và audit riêng.
- Kiểm soát dữ liệu tại database không tự động bảo vệ response cached từ nơi khác.

Không để “đã có RLS” trở thành lý do bỏ kiểm tra chính sách theo hành động hoặc loại trường ở tầng ứng dụng.

### 7.3. Cache phải thuộc phạm vi quyết định bảo mật

Cache là điểm thường phá bất biến khi refactor. Ví dụ:

```text
UNSAFE cache key:
  report:{reportId}

SAFER cache scope:
  report:{tenantId}:{reportId}:{policyRelevantScope}
```

Dùng key có thêm tenant là cần thiết trong nhiều tình huống nhưng chưa chắc đủ: quyền có thể khác giữa actor, vai trò, mục đích hoặc thay đổi theo thời gian. Với dữ liệu cá nhân hoặc nhạy cảm, cần mô tả ai có quyền xem response cached, cơ chế invalidation khi thu hồi quyền, TTL, policy version và kiểm soát trên đường đọc.

Một cách giảm rủi ro là cache **dữ liệu gốc được phân vùng rõ** rồi kiểm tra quyền trước khi tạo response, thay vì cache một response đã được cá nhân hóa cho mọi người cùng tenant.

### 7.4. Rollback database không được hồi sinh lỗ hổng cũ

Giả sử phiên bản mới giới hạn quyền truy cập một cột nhạy cảm. Rollback code về phiên bản trước khi có giới hạn đó có thể phục hồi lỗ hổng; rollback schema có thể bỏ ràng buộc tenant.

Vì vậy, cần phân biệt:

- **Rollback chức năng:** tắt đường mới, giữ các hàng rào bảo mật đã được nâng cấp.
- **Rollback code:** chỉ khi bản cũ vẫn đáp ứng mọi invariant hiện hành.
- **Data migration reversal:** phải kiểm chứng tính toàn vẹn và không trộn dữ liệu tenant.
- **Roll forward:** phát hành bản sửa tương thích khi quay lại không an toàn.

Không mặc định “quay về version N−1” là cách an toàn nhất.

## 8. Thay đổi cấu hình, feature flag và triển khai dần

### 8.1. Feature flag là đầu vào cho quyết định, không phải cơ chế ủy quyền

Feature flag giúp kiểm soát việc bật chức năng mới theo tenant, người dùng hoặc tỷ lệ traffic. Nhưng:

- Client có thể cố sửa flag hoặc gọi endpoint trực tiếp.
- Một flag chỉ bật giao diện không bảo vệ API backend.
- Cấu hình flag có thể stale giữa nhiều replica.
- Nhánh “legacy” bị giữ lâu có thể không có kiểm soát mới.

Mọi nhánh vẫn phải qua những kiểm tra xác thực, phân quyền và cô lập dữ liệu bắt buộc.

```text
request
  -> authenticate
  -> authorize operation and resource
  -> choose implementation by validated feature flag
  -> execute with the same security contract
```

Thứ tự có thể thay đổi chi tiết theo hệ thống, nhưng **việc chọn nhánh không được tạo một đường bỏ qua kiểm soát**.

### 8.2. Canary và progressive rollout

Triển khai theo tỷ lệ nhỏ hoặc theo tenant giúp giảm phạm vi ảnh hưởng. Tuy nhiên, canary không chứng minh an toàn chỉ vì không có lỗi 5xx. Cần kiểm tra:

- Kết quả kiểm tra quyền của đường mới có khác đường cũ với cùng actor/resource không?
- Có tăng số lượt truy xuất bị từ chối, xuất dữ liệu hoặc thay đổi quyền bất thường không?
- Dữ liệu nhạy cảm có xuất hiện trong log mới không?
- Có trường hợp cache trả tenant khác hay không?
- Phiên bản code cũ/mới khi cùng tồn tại có tạo kết quả khác chính sách không?

Nếu có bằng chứng vi phạm invariant, điều kiện dừng rollout phải được ưu tiên hơn mục tiêu tỷ lệ chuyển đổi hoặc hiệu năng.

### 8.3. Không dùng metric thay cho kiểm soát chủ động

Observability có thể phát hiện dấu hiệu bất thường nhưng không ngăn ngay hành động trái quyền. Một lỗi lộ dữ liệu chỉ xảy ra một lần vẫn có thể nghiêm trọng. Phải thực thi kiểm soát tại điểm quyết định và dùng telemetry để kiểm chứng, cảnh báo, điều tra.

## 9. Kiểm thử invariant thay vì chỉ kiểm thử happy path

### 9.1. Ma trận kiểm thử âm tính và trạng thái lỗi

Đối với bất biến tenant isolation, các trường hợp tối thiểu:

| Trường hợp | Đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| Đúng quyền | Actor tenant A, tài nguyên A, permission hợp lệ | Cho phép theo phạm vi trường đã duyệt |
| Sai tenant | Actor A, tài nguyên B | Từ chối, không lộ dữ liệu/quan hệ của B |
| Thiếu danh tính | Không có/không hợp lệ credential | Từ chối, không chuyển thành anonymous admin |
| Hết hạn hoặc bị thu hồi | Token cũ, quyền đã bị rút | Không cho phép nếu không còn quyền hiệu lực theo chính sách |
| Policy timeout | Không nhận được quyết định phân quyền đáng tin | Không mặc định `allow` |
| Cache trước khi thu hồi quyền | Cache tạo khi actor còn quyền, sau đó bị thu hồi | Không dùng cache để vượt qua quyết định hiện hành |
| Job async cũ | Message tạo trước khi thay đổi quyền | Thực thi theo chính sách kiểm tra quyền/ủy quyền đã quy định |
| Đồng thời nhiều tenant | Cùng resource ID dạng local, khác tenant | Không trộn dữ liệu/cached response giữa tenant |
| Phiên bản hỗn hợp | Replica cũ và mới hoạt động cùng lúc | Cả hai vẫn thực thi invariant |
| Cố giả mạo context | Header `x-tenant-id`/message tự khai | Không thay đổi quyền theo giá trị không đáng tin |

Các test này có thể được thực thi ở mức unit, integration và end-to-end tùy quyền được xác minh nằm ở đâu. Một mock luôn trả `allow` không phải bằng chứng rằng route mới an toàn khi policy engine thật lỗi.

### 9.2. Property-based và metamorphic testing

Một số invariant có thể kiểm thử bằng tính chất áp dụng cho nhiều dữ liệu, thay vì vài ví dụ cố định.

Ví dụ tính chất:

> Đổi `tenantId` trong request client mà không đổi principal đã xác minh **không được** làm kết quả đọc chuyển sang dữ liệu tenant khác.

Đây là một **metamorphic relation**: thay một biến đầu vào không đáng tin và kiểm tra một thuộc tính đầu ra vẫn phải giữ nguyên.

Ví dụ pseudocode:

```typescript
for (const attackerTenant of generatedTenantIds) {
  const result = await api.getReport({
    auth: verifiedActorFromTenantA,
    reportId: reportOwnedByTenantB,
    headers: { "x-tenant-id": attackerTenant }
  });

  assert(result.status === 404 || result.status === 403);
  assert(!result.body.includes(reportSecretFromTenantB));
}
```

Lựa chọn 403 hay 404 phụ thuộc chính sách về việc có được tiết lộ sự tồn tại tài nguyên; phải nhất quán giữa trường hợp không có quyền và không tồn tại khi cần che sự tồn tại. Test còn phải kiểm tra đường cache, export, error response và telemetry theo phạm vi.

### 9.3. Contract test giữa service

Khi tách service, định nghĩa contract không chỉ cho schema dữ liệu mà còn cho:

- Identity nào được truyền, ai xác minh và khi nào hết hạn.
- Service nào quyết định quyền và nguồn policy.
- Quy tắc khi thiếu/không parse được context.
- Hành vi khi token bị thu hồi hoặc policy engine lỗi.
- Bảo vệ dữ liệu nhạy cảm trong response, log và message.
- Trách nhiệm audit cho hành động đặc quyền.

Contract test phải kiểm chứng cả **consumer mới với producer cũ** và **consumer cũ với producer mới** trong giới hạn cấu hình triển khai hỗn hợp được hỗ trợ.

### 9.4. Fault injection và chaos testing có kiểm soát

Tạo lỗi mô phỏng ở môi trường thử nghiệm:

- Policy engine chậm, timeout hoặc trả kết quả không hợp lệ.
- IAM/identity service không khả dụng, token hết hạn trong quá trình xử lý.
- Message trùng, đến muộn hoặc out-of-order.
- Replica mới triển khai nhưng cache chưa được invalidated.
- Collector lỗi hoặc đường audit không ghi được.
- Database read replica chậm, chính sách mới chưa đồng bộ.

Đối với mỗi sự cố, kiểm tra **hành vi bảo mật** chứ không chỉ latency hoặc lỗi hệ thống. Ví dụ lỗi collector không được làm phân quyền biến thành allow; với thao tác bắt buộc có audit bền vững, thiết kế cần quy định rõ phải dừng/từ chối khi không thể ghi audit.

## 10. Ví dụ chi tiết: tách xuất hóa đơn sang worker bất đồng bộ

### 10.1. Trước thay đổi

Hệ thống ban đầu có endpoint `POST /invoices/export` trong monolith:

1. Gateway xác thực người dùng.
2. Monolith kiểm tra actor có quyền export trong tenant hiện tại.
3. Truy vấn hóa đơn được lọc theo tenant.
4. File được tạo và trả trực tiếp với quyền phù hợp.
5. Ghi audit cho thao tác xuất.

Các bất biến mong muốn: không export chéo tenant; chỉ actor có quyền mới được xuất; file tải xuống chỉ cho người nhận hợp lệ; audit đủ để điều tra; token và dữ liệu nhạy cảm không lọt vào log.

### 10.2. Thiết kế mới và lỗ hổng có thể xuất hiện

Nhóm phát triển chuyển việc export sang queue để giảm thời gian chờ:

```mermaid
flowchart LR
    U["Actor"] --> G["Gateway"]
    G --> A["Export API"]
    A --> Q[("Queue")]
    Q --> W["Export Worker"]
    W --> D[("Invoice DB")]
    W --> S[("Object Storage")]
    A --> L["Audit"]
    W --> L
```

Đề xuất ban đầu cho phép API gửi message:

```json
{
  "tenant_id": "tenant_A",
  "actor_id": "user_42",
  "all_invoices": true,
  "result_path": "exports/tenant_A/all.csv"
}
```

Worker chỉ đọc các trường này và chạy với tài khoản DB có thể xem tất cả tenant. Nếu một producer khác đăng message hoặc message bị chỉnh sửa, worker có thể xuất dữ liệu ngoài quyền. Ngay cả khi API gốc đã kiểm tra quyền, **đường queue mới tạo trust boundary** cần biện pháp kiểm soát riêng.

### 10.3. Thiết kế lại để giữ invariant

Một thiết kế mạnh hơn có thể:

1. Xác thực producer và giới hạn topic/queue bằng workload identity và ACL.
2. Tạo `job_id` nội bộ, lưu job record ở nguồn đáng tin, gắn tenant và phạm vi export đã được phê duyệt.
3. Chỉ gửi tham chiếu `job_id` trong message; các trường trong message không tự cấp quyền.
4. Worker tải job record từ kho có quyền phù hợp, kiểm tra trạng thái, phạm vi, thời hạn và chính sách ủy quyền đã chọn.
5. Nếu nghiệp vụ yêu cầu quyền hiện hành, worker tái đánh giá quyền ngay khi xuất; nếu dùng ủy quyền snapshot, phải có phạm vi và hạn rõ ràng được phê duyệt.
6. Truy vấn DB giới hạn tenant và các hóa đơn đã được cho phép; worker không mặc định xuất “tất cả” theo flag do client cung cấp.
7. Đặt file vào khu lưu trữ có quyền hẹp; link tải về hạn ngắn, gắn người nhận hoặc dùng backend kiểm tra quyền trước khi cấp URL.
8. Ghi audit có cấu trúc từ cả API và worker, không ghi nội dung hóa đơn vào telemetry.
9. Xử lý message trùng hoặc replay bằng idempotency/job state; không cho phép tạo nhiều bản xuất ngoài phạm vi.
10. Xóa file tạm theo retention, kiểm tra hoạt động rollback và failure path.

Pseudocode worker minh họa:

```typescript
async function handleExportMessage(message: QueueMessage) {
  const trustedJobId = validateOpaqueJobId(message.job_id);

  // Xác thực nguồn message ở hạ tầng queue; job record mới
  // là nguồn thẩm quyền về tenant và phạm vi dữ liệu.
  const job = await jobs.loadAuthorizedJob(trustedJobId);
  if (!job || job.status !== "QUEUED") return;

  const authorized = await exportPolicy.validateExecution({
    approvedActor: job.actorId,
    tenantId: job.tenantId,
    resourceScope: job.approvedScope,
    approvalVersion: job.approvalVersion
  });
  if (!authorized) {
    await jobs.markDenied(job.id);
    return;
  }

  const rows = await invoices.queryWithinTenantAndScope({
    tenantId: job.tenantId,
    scope: job.approvedScope
  });
  const artifact = await protectedStorage.writeScopedExport(rows, job);
  await audit.recordExportCompleted(job.id, artifact.safeReference);
  await jobs.markCompleted(job.id, artifact.safeReference);
}
```

Đây là mô hình nguyên tắc, không phải code triển khai hoàn chỉnh. Trong thực tế, cần xử lý transaction, idempotency, retry, expiry và tình huống audit/storage thất bại theo phân loại rủi ro. **Không** coi một hàm `loadAuthorizedJob` có tên phù hợp là bằng chứng đủ: phải kiểm thử xem nguồn job có được bảo vệ khỏi sửa và worker có giới hạn quyền thực sự hay không.

### 10.4. Kiểm thử trước rollout

| Test | Bảo đảm cần có |
| --- | --- |
| User A yêu cầu export tenant B | API từ chối và không tạo job hợp lệ |
| Producer không có quyền gửi message | Queue chặn hoặc worker từ chối |
| Message tự sửa `tenant_id` | Worker không thay đổi phạm vi export |
| Actor bị thu hồi quyền giữa lúc queue và chạy | Hệ thống thực thi đúng mô hình ủy quyền đã công bố; không vô tình cho phép |
| Worker gửi message trùng/replay | Không tạo xuất trái phạm vi và không đổi job state sai |
| Object URL bị chia sẻ | Người ngoài phạm vi không truy cập được; hết hạn đúng |
| Audit hoặc policy service lỗi | Hành vi theo chính sách fail securely, có trạng thái lỗi rõ |
| Cũ và mới cùng hoạt động | Không có endpoint bypass, mọi đường đáp ứng invariant |
| Thử rollback | Quay lại đường cũ không mở quyền hoặc bỏ ràng buộc mới |

## 11. Quan sát tính đúng của invariant sau phát hành

Kiểm thử trước deploy không thể mô phỏng hết dữ liệu production và tương tác thực tế. Cần có tín hiệu để phát hiện vi phạm hoặc kiểm soát bị suy yếu.

### 11.1. Tín hiệu nên theo dõi

- Số request bị từ chối theo policy version và loại thao tác; thay đổi đột ngột có thể báo policy hoạt động khác.
- Số lần service bỏ qua hoặc timeout khi đánh giá quyền; cảnh báo nếu xuất hiện đường default allow ngoài thiết kế.
- Truy vấn hoặc job truy cập nhiều tenant ngoài phạm vi thông thường.
- Sự kiện cấp quyền mới, thay đổi role, bypass mode và thay đổi policy.
- Số file export, dung lượng và phạm vi dữ liệu theo tenant/actor/job.
- Kích thước/số trường telemetry, tín hiệu token hoặc dữ liệu nhạy cảm xuất hiện.
- Sự kiện từ collector và pipeline khi audit ngừng hoạt động, rơi event hoặc tăng độ trễ.

Nên dùng metric tổng hợp cho xu hướng, audit event có cấu trúc cho điều tra và trace có chọn lọc cho mối liên hệ giữa dịch vụ. Không đưa token, dữ liệu cá nhân hay ID cardinality cao vào metric label không cần thiết.

### 11.2. Cảnh báo cần có đường xử lý

Một cảnh báo chỉ hữu ích khi kèm: quy tắc nào phát hiện, thời điểm, phiên bản code/policy, actor và tenant tham chiếu đã kiểm soát, loại tác động, ID liên kết bằng chứng và runbook. Người trực phải biết cách tạm dừng rollout, khóa route hoặc thực hiện xử lý sự cố mà vẫn duy trì auth và audit.

**Không đánh đồng “chưa thấy cảnh báo” với “bất biến được chứng minh”.** Cần kiểm tra độ bao phủ telemetry và khả năng phát hiện chính quy tắc đang dùng.

## 12. Quyết định rollback và trạng thái an toàn khi thất bại

### 12.1. Điều kiện dừng rollout

Các dấu hiệu nên dừng hoặc tạm dừng mở rộng rollout:

- Có bằng chứng một thao tác bị từ chối theo policy lại thành công trên đường mới.
- Tenant A nhận được dữ liệu của tenant B.
- Một token/secret xuất hiện trong response hoặc telemetry.
- Service mới thực thi hành động nhạy cảm khi không có quyết định quyền hợp lệ.
- Route cũ hoặc endpoint debug mở rộng phạm vi công khai.
- Audit bắt buộc bị mất mà thiết kế không có cơ chế xử lý chấp nhận được.

Với chỉ số kỹ thuật như latency, tỷ lệ lỗi hoặc cache hit, cũng cần SLO cụ thể nhưng không dùng SLO để hợp thức hóa vi phạm bảo mật.

### 12.2. Runbook xử lý khi phát hiện vi phạm

1. **Xác minh tín hiệu:** xác định endpoint, actor, tenant, version, phạm vi và bằng chứng.
2. **Giảm tác động:** giới hạn truy cập, tắt đường mới hoặc ngừng job theo playbook đã phê duyệt.
3. **Giữ invariant khi chuyển trạng thái:** không bật đường cũ thiếu kiểm soát chỉ để khôi phục dịch vụ.
4. **Bảo tồn bằng chứng:** giữ log/audit đúng phân quyền và thời hạn phục vụ điều tra; không chép bí mật vào kênh công khai.
5. **Khắc phục:** sửa policy/code/config, kiểm thử lại cả đường cũ/mới và dữ liệu đã bị ảnh hưởng.
6. **Tiếp tục triển khai có điều kiện:** chỉ khi tiêu chí phát hành và kiểm chứng vận hành được đáp ứng.
7. **Rút kinh nghiệm:** cập nhật threat model, invariant register, test và ADR để tránh tái phạm.

Rollback cần được chuẩn bị trước, nhưng có thể không phải là con đường an toàn trong mọi trường hợp. Một thay đổi nâng cấp chính sách chống truy cập trái phép không nên bị đảo ngược nếu bản cũ sẽ mở lại lỗ hổng. Khi đó cần **roll forward** hoặc giảm phạm vi chức năng trong trạng thái từ chối an toàn.

## 13. Ghi nhận quyết định kiến trúc để thay đổi tiếp

Tính tiến hóa an toàn phụ thuộc vào trí nhớ tổ chức: vì sao một hàng rào bảo mật được đặt ở đó, nó bảo vệ bất biến nào và giả định nào đang đúng.

Một **Architecture Decision Record (ADR)** có thể có nội dung mẫu:

```markdown
# ADR: Chuyển export hóa đơn sang worker

- Trạng thái: Proposed
- Bối cảnh: Export đồng bộ gây timeout, cần xử lý hàng đợi
- Bất biến: INV-01, INV-02, INV-03, INV-04, INV-06
- Ranh giới mới: API -> queue -> worker -> DB -> storage
- Quyết định:
  - Job record nội bộ lưu phạm vi đã được duyệt
  - Worker xác thực producer, tải job và kiểm tra quyền thực thi
  - Query và object storage đều giới hạn tenant
  - Audit ở API và worker
- Phương án khác: giữ export trong monolith có giới hạn kích thước
- Rủi ro còn lại: token/job đã tạo trước khi thu hồi quyền
- Bằng chứng:
  - Test tenant isolation
  - Test replay, quyền bị thu hồi và policy timeout
  - Diễn tập rollback khi phiên bản hỗn hợp
- Tiêu chí rollout: không phát hiện vi phạm invariant;
  canary được kiểm tra với telemetry và audit đủ
- Chủ sở hữu: Billing và Security
```

ADR không nên chỉ ghi “Sử dụng queue để tối ưu hiệu năng”. Nó phải chỉ ra các **hợp đồng an toàn được giữ lại**, những giả định mới và cách kiểm chứng trong các lần nâng cấp tiếp theo.

## 14. Bài tập thực hành: thêm cache vào hệ thống nhiều tenant

Một SaaS có endpoint:

```text
GET /api/reports/{reportId}
```

Phiên bản hiện tại:

- Xác thực actor qua token và đối chiếu tenant từ nguồn server đáng tin.
- Truy vấn báo cáo theo `report_id` và `tenant_id`.
- Trả các trường phù hợp với permission.
- Không cache response.

Nhóm phát triển đề xuất thêm Redis:

```typescript
// Đề xuất chưa an toàn:
const cacheKey = "report:" + reportId;
const cached = await redis.get(cacheKey);
if (cached) return JSON.parse(cached);

const report = await db.getById(reportId);
await redis.set(cacheKey, JSON.stringify(report));
return report;
```

**Yêu cầu:**

1. Chỉ ra ít nhất ba cách invariant về tenant, quyền và dữ liệu có thể bị phá.
2. Đề xuất vị trí kiểm tra quyền trước/sau cache và chính sách cache key.
3. Giải thích hành vi khi quyền của actor bị thu hồi nhưng dữ liệu cache chưa hết TTL.
4. Thiết kế test khi cùng một `reportId` xuất hiện ở hai tenant và khi cùng tenant có actor với quyền khác nhau.
5. Xác định điều kiện rollback nếu canary phát hiện response sai phạm vi.

### 14.1. Hướng giải quyết

- Đoạn code mới bỏ điều kiện tenant ở câu truy vấn, trả toàn bộ object và dùng cache key thiếu scope. Một request được xử lý trước có thể làm request sau nhận dữ liệu người khác.
- Khôi phục kiểm tra danh tính/quyền từ nguồn đã xác minh trước khi trả dữ liệu. Query phải giới hạn tenant, và DTO đầu ra chỉ gồm trường được phép. Key cache phụ thuộc tenant, tài nguyên và những yếu tố policy cần thiết; nếu quyền theo actor thay đổi thường xuyên, có thể cache dữ liệu nền được phân tách rồi áp dụng policy mỗi lần đọc.
- Khi thu hồi quyền, hệ thống cần invalidation/versioning hoặc kiểm tra quyền hiện hành trước khi dùng cache; TTL đơn lẻ có thể để tồn tại cửa sổ lộ dữ liệu.
- Test các actor A/B, report cùng local ID, token cũ, cache hit/miss, role thay đổi, cache stale và chạy song song nhiều replica. Kiểm tra cả response, log và telemetry.
- Nếu phát hiện sai tenant, tắt đường cache mới và phục hồi luồng đọc có phân quyền; **không** đơn giản xóa key rồi tiếp tục rollout khi chưa xác định nguyên nhân và phạm vi dữ liệu đã bị trả nhầm.

## 15. Checklist kiểm tra thay đổi trước khi phát hành

- [ ] Đã liệt kê bất biến bảo mật liên quan bằng câu có thể kiểm chứng, cùng owner và phạm vi.
- [ ] Có sơ đồ data flow, trust boundary và đầy đủ đường cũ/mới trong giai đoạn chuyển đổi.
- [ ] Có kiểm tra danh tính, quyền, tenant và mục đích trên mọi đường thực thi được phép, kể cả cache, batch và queue.
- [ ] Quyết định nhạy cảm dựa trên nguồn đã xác thực; không tin header, message hoặc trace context do caller tự khai.
- [ ] Schema migration và deployment hỗn hợp không tạo trạng thái dữ liệu thiếu ràng buộc hoặc tự cấp quyền.
- [ ] Thay đổi IAM, token, policy, feature flag, service account và secret được review theo đặc quyền tối thiểu.
- [ ] Có negative test, integration/contract test và fault injection cho các invariant quan trọng.
- [ ] Response, log, trace, audit và dữ liệu export không lộ secret hoặc dữ liệu tenant khác.
- [ ] Khi dependency bảo mật lỗi, hệ thống không chuyển sang allow; các thao tác cần audit bắt buộc được xử lý đúng yêu cầu.
- [ ] Có điều kiện canary, tín hiệu phát hiện vi phạm, chủ thể ứng trực và runbook.
- [ ] Rollback/roll forward đã được thử với quyền và dữ liệu hiện hành, không hồi sinh lỗ hổng cũ.
- [ ] ADR, invariant register và bằng chứng được cập nhật để người thay đổi tiếp theo hiểu được quyết định trước.

## 16. Kết luận

**Thay đổi mà không phá security invariant** là năng lực duy trì các bảo đảm an toàn trong suốt quá trình hệ thống tiến hóa, từ một dòng code đến việc di chuyển dữ liệu hoặc tách kiến trúc. Điều quan trọng là mô tả rõ thuộc tính nào phải luôn đúng, ranh giới tin cậy nào thay đổi và bằng chứng nào chứng minh mọi đường thực thi vẫn đáp ứng thuộc tính đó.

Bằng cách biến đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giảm bề mặt tấn công và xử lý lỗi an toàn thành **hợp đồng kiểm chứng được**, nhóm phát triển có thể refactor, nâng cấp, triển khai dần và phục hồi mà vẫn bảo vệ dữ liệu cùng quyền của người dùng. Việc phát hành chỉ nên tiếp tục khi bất biến còn được giữ ở **trạng thái cuối, trạng thái quá độ và đường phục hồi**.

