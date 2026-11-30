# Kiểm thử hồi quy sau thay đổi schema

## 1. Mục tiêu và lý do cần kiểm thử

Sau bài học, người học có thể:

- Giải thích kiểm thử hồi quy sau thay đổi schema là gì và vì sao **schema tương thích kỹ thuật** vẫn có thể gây rủi ro quyền riêng tư.
- Phân loại thay đổi schema của cơ sở dữ liệu, API, sự kiện, data warehouse, log và dữ liệu dẫn xuất.
- Xây dựng ma trận tác động từ **trường dữ liệu → mục đích xử lý → dịch vụ tiêu thụ → quyền truy cập → lưu giữ/xóa → kiểm thử**.
- Viết ca kiểm thử chứng minh không làm lộ trường cá nhân mới, không mở rộng quyền ngầm định và không phá các quy trình thực thi quyền của chủ thể dữ liệu.
- Thiết kế chiến lược migration, kiểm thử tương thích producer–consumer, phát hành từng bước, rollback và đối soát dữ liệu.
- Kiểm tra đầy đủ những đường đi thường bị bỏ sót: export, search, cache, webhook, analytics, backup, hàng đợi và hệ thống đối tác.
- Ghi bằng chứng, tiêu chí phát hành và kế hoạch giám sát schema drift sau triển khai.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, bảo vệ quyền riêng tư phải diễn ra trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư. Chương **Kiểm thử và xác minh** biến các nguyên tắc đó thành bằng chứng triển khai.

**Tình huống:** một nhóm bổ sung trường date_of_birth vào bảng customer để phục vụ một chức năng được phê duyệt. Migration chạy thành công, API cũ vẫn trả HTTP 200 và mọi bài kiểm thử chức năng đều xanh. Nhưng ứng dụng dùng cơ chế serialize toàn bộ đối tượng customer, khiến ngày sinh đi theo response, cache và webhook tới những client không cần biết. Đây là một **hồi quy về quyền riêng tư** dù về kỹ thuật API vẫn có thể chạy bình thường.

> **Nguyên tắc trọng tâm:** kiểm thử sau thay đổi schema không chỉ hỏi “dữ liệu có đọc/ghi được không?” mà còn hỏi “**ai có thể nhận trường nào, vì mục đích gì, trong bao lâu, và có xóa hoặc sửa đúng được không?**”.

## 2. Schema là gì và thay đổi ở những lớp nào?

**Schema** mô tả cấu trúc, kiểu, ràng buộc và/hoặc ý nghĩa dữ liệu ở một lớp hệ thống. Cùng một thuộc tính cá nhân có thể xuất hiện qua nhiều schema khác nhau.

| Lớp | Ví dụ schema | Thay đổi thường gặp | Rủi ro quyền riêng tư |
| --- | --- | --- | --- |
| Cơ sở dữ liệu | Bảng, cột, khóa, constraint, index | Thêm cột birth_date; tách bảng contact | Truy vấn hoặc quyền truy cập cũ mở rộng tới trường nhạy cảm. |
| API | OpenAPI, JSON Schema, GraphQL type | Thêm thuộc tính profile; thay field mặc định | Client cũ hoặc SDK vô tình nhận dữ liệu không cần. |
| Message/event | Avro, Protobuf, JSON event | Thêm property, thay optional thành required | Mọi subscriber, DLQ hoặc công cụ analytics nhận thêm dữ liệu. |
| Kho phân tích | Data warehouse table/view, ETL mapping | JOIN thêm nguồn, đổi khóa định danh | Liên kết dữ liệu xuyên mục đích, tái nhận dạng. |
| Log/telemetry | Event log schema, trace attributes | Thêm raw request hoặc user attributes | Log thành kho dữ liệu cá nhân thứ hai. |
| Cache/search | Document mapping, search index | Index thêm trường hồ sơ | Search hoặc cache có thể làm lộ dữ liệu. |
| Backup/export | File CSV, manifest, snapshot | Thêm cột vào report mặc định | Dữ liệu phát tán đến người nhận ngoài phạm vi. |

**Thay đổi schema không nhất thiết phải tạo phiên bản API mới**. Một schema database có thể thay đổi mà giao diện API giữ nguyên; ngược lại, một SDK có thể tự thêm telemetry làm thay đổi luồng dữ liệu mà không đổi database. Vì thế kiểm thử phải dựa trên **data flow**, không chỉ diff một file hợp đồng.

### 2.1. Phân biệt ba dạng lỗi

- **Regression chức năng:** client không đọc được vì trường đổi tên hoặc kiểu dữ liệu thay đổi.
- **Regression an ninh:** truy cập trái phép, BOLA/IDOR, mở rộng scope, nhầm tenant.
- **Regression quyền riêng tư:** thu thập, tiết lộ, dùng lại, lưu giữ hoặc không xóa được dữ liệu ngoài mục đích/điều kiện đã xác định; có thể xuất hiện dù không ai phá vỡ xác thực.

Một thay đổi có thể gây cả ba loại lỗi. Ví dụ thêm trường sensitive_note vào DTO có thể khiến API vẫn tương thích, nhưng vi phạm data minimization và cho phép người dùng có quyền xem hồ sơ chung nhận thông tin nhạy cảm không thuộc nhiệm vụ.

## 3. Từ schema diff đến đánh giá tác động dữ liệu

Khi tạo pull request hoặc đề xuất migration, cần xác định **trường nào thực sự thay đổi** và **hệ thống nào đọc/ghi/truyền nó**.

### 3.1. Danh mục thay đổi cần kiểm thử

| Kiểu thay đổi | Ví dụ | Câu hỏi kiểm thử |
| --- | --- | --- |
| **Additive** | Thêm optional field health_indicator | Trường có bị trả tự động, log hoặc gửi tới consumer cũ không? |
| **Breaking** | Đổi phone thành phone_number | Client cũ, job xóa hoặc export có còn hoạt động không? |
| **Semantic** | status chuyển nghĩa từ active_account sang marketing_opt_in | Có dùng sai mục đích dù type không đổi không? |
| **Type/precision** | date → timestamp có timezone | Có đổi suy luận về hành vi, thứ tự, retention hoặc sai lệch tính toán không? |
| **Nullability/default** | consent_state mặc định false → true | Có mở rộng xử lý mà chưa có điều kiện hợp lệ không? |
| **Constraint/index** | Bỏ unique tenant_id + record_id | Có phát sinh nhầm người hoặc truy cập chéo tenant không? |
| **Identifier** | Tạo user_id chung xuyên dịch vụ | Có làm tăng khả năng liên kết hồ sơ ngoài mục đích không? |
| **Data migration** | Sao chép dữ liệu cũ vào bảng phân tích | Dữ liệu lịch sử có được phép dùng cho mục đích mới không? |
| **Deletion/retention** | Tách bảng nhưng không cập nhật xóa | Có tạo bản sao khó xóa hoặc kéo dài thời hạn lưu không? |
| **Consumer contract** | Event bổ sung customer_email | Subscriber cũ có nhận trường dù không đọc không? |

### 3.2. Bản ghi thay đổi tối thiểu

Mỗi thay đổi có nguy cơ liên quan dữ liệu cá nhân nên có:

1. **Change ID / owner / phiên bản:** ai đề xuất và triển khai.
2. **Mục đích:** tại sao cần trường hoặc cấu trúc mới, chức năng nào sử dụng.
3. **Dữ liệu:** loại dữ liệu cá nhân, độ nhạy, nguồn tạo, giá trị mặc định.
4. **Luồng:** producer, consumer, API, database, cache, log, warehouse, đối tác.
5. **Phân quyền:** actor, resource, tenant, field-level policy, purpose.
6. **Vòng đời:** retention, quy trình sửa/xóa và dữ liệu lịch sử.
7. **Tương thích:** client/consumer đang chạy, cách xử lý schema cũ và mới.
8. **Rủi ro:** sự cố có thể xảy ra với cá nhân và các kiểm soát cần chứng minh.
9. **Kiểm thử:** phạm vi, điều kiện đạt và nguồn bằng chứng.
10. **Rollout:** canary, chỉ số giám sát, tiêu chí dừng và cách khôi phục.

**Một migration thành công không thay thế bước kiểm tra mục đích.** Copy dữ liệu hiện hữu sang kho mới để tiện phân tích có thể là hoạt động xử lý khác, cần đánh giá điều kiện áp dụng trước khi backfill.

## 4. Ma trận tác động trường dữ liệu và mục đích

Thay vì chỉ liệt kê endpoint, nên lập ma trận ở cấp **trường hoặc danh mục dữ liệu**.

| Trường | Mục đích đã xác định | Điểm lưu/nhận | Ai được truy cập | Negative test cần có |
| --- | --- | --- | --- | --- |
| customer_ref | Liên kết yêu cầu hỗ trợ | Support API, DB, audit metadata | Service hỗ trợ được phân quyền | Không thể đọc chéo tenant; ID không lộ ở public URL khi không cần. |
| phone_masked | Hiển thị liên hệ đã che | Support UI | Nhân viên có ticket hợp lệ | Response không có full phone. |
| phone_full | Thực hiện cuộc gọi khi có nhiệm vụ | Contact service | Vai trò và workflow được phép | Client analytics không nhận trường; truy cập ngoài nhiệm vụ bị từ chối. |
| date_of_birth | Chức năng xác minh được phê duyệt | Identity service | Nhóm xác minh cụ thể | Support/export/webhook v1 không nhận ngày sinh. |
| support_reason | Phân loại ticket | Support DB | Người được phân công | Raw nội dung yêu cầu không đi vào analytics/log. |
| analytics_event | Đếm bước hoàn tất | Kho sự kiện tối thiểu | Nhóm phân tích tổng hợp | Event không có email, ID bệnh án, URL/PII thô. |

**Không dùng một trường “allowed: true” cho mọi mục đích.** Thông tin được phép xuất hiện ở một dịch vụ không tự nhiên được phép truyền qua tất cả dịch vụ. Cần xem xét cả **dữ liệu suy luận hoặc kết hợp dữ liệu**, ví dụ một mã phân loại có thể tiết lộ tình trạng sức khỏe trong ngữ cảnh cụ thể.

### 4.1. Câu hỏi về dữ liệu lịch sử

Khi thêm trường hoặc đổi ý nghĩa:

- Dữ liệu cũ sẽ có null, giá trị mặc định hay được backfill?
- Giá trị mặc định có thể bị hiểu nhầm là sự lựa chọn/đồng ý thực sự không?
- Trường cũ có được sao chép sang đối tác/analytics không?
- Có tách được dữ liệu thu trước và sau khi thay đổi mục đích?
- Khi người dùng yêu cầu sửa/xóa, có biết mọi bản sao và mapping cũ không?

Ví dụ: nếu thêm cột marketing_consent với default true, hệ thống có thể biến trạng thái **chưa ghi nhận lựa chọn** thành **đã đồng ý**. Kiểm thử phải chứng minh trạng thái lịch sử được diễn giải đúng theo chính sách và điều kiện xử lý áp dụng, thay vì dựa vào mặc định thuận tiện cho code.

## 5. Mức tương thích schema và giới hạn của nó

**Tương thích ngược (backward compatibility)** thường được hiểu là consumer mới có thể đọc dữ liệu của producer cũ hoặc client cũ vẫn hoạt động với server mới, tùy ngữ cảnh; **tương thích tiến (forward compatibility)** thường liên quan consumer cũ đọc dữ liệu producer mới. Những thuật ngữ này phải được định nghĩa rõ cho loại hợp đồng cụ thể vì mỗi công cụ/schema registry có quy ước kiểm tra riêng.

| Tình huống | Vấn đề kỹ thuật | Vấn đề quyền riêng tư |
| --- | --- | --- |
| Producer v2 thêm optional field | Consumer cũ có bỏ qua unknown field không? | Consumer vẫn có thể **nhận và lưu** field ngoài mục đích. |
| Producer v2 xóa field | Consumer cũ có crash hoặc dùng giá trị mặc định sai? | Có bỏ qua bước kiểm tra quyền/consent vì field vắng mặt không? |
| Consumer v2 cần field mới | Event lịch sử có thiếu trường không? | Có backfill dữ liệu cũ ngoài mục đích ban đầu không? |
| Event version mới thêm identifier | Schema parser có chấp nhận không? | Có nối các tập dữ liệu trước đây tách biệt không? |
| API v2 mở rộng enum | Client cũ có hiểu enum mới không? | Một giá trị enum mới có dẫn đến cấp quyền rộng hơn không? |

**Bài học quan trọng:** hệ thống có thể đạt schema compatibility hoàn hảo mà vẫn vi phạm nguyên tắc giảm dữ liệu hoặc giới hạn mục đích. Do đó mọi schema diff có dữ liệu cá nhân phải đi qua **privacy review độc lập với compatibility check**.

### 5.1. Chính sách consumer hợp lý

- Producer chỉ phát **trường tối thiểu cần cho từng event/mục đích**.
- Không dùng một event chứa toàn bộ entity rồi hy vọng consumer tự bỏ field.
- Mỗi consumer chỉ đăng ký topic và quyền đọc cần thiết.
- Consumer kiểm kiểu, schema version, policy và nguồn dữ liệu đáng tin.
- Với sự kiện cũ, có kế hoạch đọc được hoặc từ chối có kiểm soát; tránh replay dữ liệu lịch sử cho mục đích mới chưa đánh giá.
- Có theo dõi consumer không nâng cấp và thời hạn chấm dứt phiên bản cũ.

## 6. Chiến lược migration: expand – migrate – contract

Một thay đổi phá vỡ hợp đồng nên triển khai theo giai đoạn để hạn chế downtime và kiểm chứng quyền riêng tư ở từng bước.

~~~mermaid
flowchart LR
    A["Expand: thêm cấu trúc mới an toàn"] --> B["Migrate: chuyển dữ liệu/consumer có kiểm soát"]
    B --> C["Verify: đối soát, quyền, retention và bản sao"]
    C --> D{"Đạt tiêu chí phát hành?"}
    D -->|"Có"| E["Contract: ngừng trường/đường cũ"]
    D -->|"Không"| F["Dừng rollout, sửa nguyên nhân, đối chiếu dữ liệu"]
    F --> B
    E --> G["Giám sát và dọn dữ liệu cũ"]
~~~

### 6.1. Expand

- Thêm trường/bảng mới nhưng không mở quyền đọc hoặc tự xuất field trong response.
- Giữ schema cũ hoạt động trong thời gian chuyển tiếp cần thiết.
- Định nghĩa validation, ràng buộc tenant, policy field-level và quy tắc dữ liệu mặc định.
- Đánh giá liệu ghi song song có tạo thêm bản sao nhạy cảm hoặc kéo dài retention không.

### 6.2. Migrate

- Nâng cấp service theo thứ tự phù hợp với dependency thực tế.
- Chỉ backfill dữ liệu cần thiết và phù hợp mục đích/điều kiện xử lý.
- Chạy migration theo lô có checkpoint, idempotency và kiểm tra phạm vi.
- Bảo vệ log/temporary table/CSV dump; không lưu raw PII vào thư mục debug hoặc công cụ chia sẻ.
- Đối soát số lượng, kiểu, null, tenant, mapping danh tính và kết quả xóa.
- Chỉ bật consumer mới khi phần data-flow và quyền đã được kiểm chứng.

### 6.3. Contract

- Xác nhận không còn client/job/consumer cần field cũ hoặc đường cũ.
- Ngừng khả năng đọc/ghi vào cột cũ; giải quyết dữ liệu còn tồn và bản sao.
- Xóa hoặc xử lý schema cũ theo kế hoạch, không để nơi lưu dư thừa kéo dài.
- Cập nhật data catalog, retention, quyền và các quy trình đáp ứng quyền chủ thể.
- Kiểm tra rollback không vô tình phục hồi cấu hình sai hoặc dữ liệu đã xóa hợp lệ.

**Không rút gọn expand–migrate–contract thành “thêm cột rồi xóa cột”**: mục đích là đồng bộ client, policy, dữ liệu và vòng đời trong một lộ trình kiểm chứng được.

## 7. Ví dụ database migration và hồi quy quyền riêng tư

Giả định bảng customer_profile trước đây chỉ có customer_id, tenant_id, phone_masked. Nhóm sản phẩm cần trường contact_preference cho tính năng được phê duyệt.

### 7.1. Thay đổi minh họa

~~~sql
-- Ví dụ khái niệm; cú pháp/lock và transaction phụ thuộc DBMS.
ALTER TABLE customer_profile
  ADD COLUMN contact_preference VARCHAR(32) NULL;

-- Không tự backfill bằng "marketing_opt_in".
-- Cần phân biệt trạng thái chưa biết với lựa chọn được xác nhận.
~~~

Một trường mới có thể có giá trị null để phản ánh **chưa ghi nhận**. Tuy nhiên điều này cũng không có nghĩa cứ null thì cho phép một hành động mặc định. Luồng xử lý cần áp dụng quy tắc purpose/consent phù hợp.

### 7.2. Các lỗi cần kiểm thử

| Rủi ro | Cách tái hiện kiểm thử |
| --- | --- |
| Mặc định sai | Bản ghi trước migration không bị diễn giải thành đã đồng ý với mục đích mới. |
| Phản hồi dư trường | API v1 hoặc client không liên quan không nhận contact_preference khi không cần. |
| Quyền sai tenant | Tài khoản thuộc tenant A không sửa preference của tenant B. |
| Log rò dữ liệu | Log SQL/app/audit không chứa raw hồ sơ, token hoặc giá trị nhạy cảm không cần thiết. |
| Backfill sai | Migration không sao chép lựa chọn từ dữ liệu không cùng mục đích hoặc không có nguồn chứng minh. |
| Xóa không toàn diện | Khi xóa hồ sơ hợp lệ, bản sao trong bảng mới/read model/queue được xử lý theo policy. |
| Dữ liệu cũ bị tái tạo | Restore/replay không tạo lại bản ghi đã xóa hoặc quyền đã thu hồi mà không qua quy trình đúng. |

### 7.3. Đối soát dữ liệu, không chỉ đếm số dòng

Ví dụ truy vấn kiểm tra khái niệm:

~~~sql
-- Các con số là ví dụ, truy vấn chỉ dùng dữ liệu thử nghiệm.
SELECT COUNT(*) AS missing_tenant
FROM customer_profile
WHERE tenant_id IS NULL;

SELECT tenant_id, COUNT(*) AS rows_per_tenant
FROM customer_profile
GROUP BY tenant_id;
~~~

Đếm số dòng không đủ nếu mục đích là bảo đảm đúng chủ thể, tenant và trạng thái. Cần kiểm tra cả **mapping của từng định danh thử nghiệm**, tính nhất quán giữa bảng cũ/mới, trường nhạy cảm không xuất qua API, và hệ thống xử lý yêu cầu xóa hoạt động trên schema mới.

Nếu dùng dữ liệu production cho kiểm chứng, phải có quy trình kiểm soát quyền, tránh xuất danh sách định danh thật vào báo cáo kiểm thử. Ưu tiên fixture tổng hợp và dữ liệu giả được thiết kế để tái hiện ca rủi ro.

## 8. API contract tests: phát hiện trường bị tiết lộ ngoài ý muốn

Một lỗi phổ biến là dùng ORM entity để serialize trực tiếp JSON. Khi database có cột mới, API có thể tự xuất trường đó.

### 8.1. Dùng DTO/projection và allowlist

**Không nên:**

~~~typescript
// Ví dụ minh họa rủi ro: entity có thể tự chứa trường mới.
async function getCustomerResponse(id: string) {
  const customer = await repository.getCustomer(id);
  return customer; // Có thể làm lộ mọi field khi model thay đổi.
}
~~~

**Nên thiết kế:**

~~~typescript
type SupportSummary = {
  customer_ref: string;
  phone_masked: string;
  ticket_status: "open" | "closed";
};

function toSupportSummary(record: {
  customer_ref: string;
  phone_masked: string;
  ticket_status: "open" | "closed";
  date_of_birth?: string;
  internal_notes?: string;
}): SupportSummary {
  return {
    customer_ref: record.customer_ref,
    phone_masked: record.phone_masked,
    ticket_status: record.ticket_status
  };
}
~~~

Projection bằng cách tạo object mới giảm nguy cơ làm lộ field. Không dùng spread toàn bộ record hoặc lựa chọn kiểu “loại hai trường nhạy cảm đã biết”, vì khi thêm trường mới có thể lại bị phát tán.

### 8.2. Negative test cho dữ liệu không được có

~~~typescript
// Mã giả theo phong cách Jest; cần thay bằng test runner thực tế.
test("support summary never exposes restricted fields", async () => {
  const response = await callAsSupportAgent("tenant_A", "customer_A");
  expect(response.status).toBe(200);

  expect(Object.keys(response.body).sort()).toEqual(
    ["customer_ref", "phone_masked", "ticket_status"].sort()
  );
  expect(response.body).not.toHaveProperty("date_of_birth");
  expect(response.body).not.toHaveProperty("internal_notes");
});

test("support agent cannot read a customer from another tenant", async () => {
  const response = await callAsSupportAgent("tenant_A", "customer_B");
  expect([403, 404]).toContain(response.status);
  expect(response.body).not.toHaveProperty("date_of_birth");
});
~~~

**Tại sao kiểm đúng danh sách keys?** Kiểm riêng “không có date_of_birth” không đủ nếu lần sau developer thêm diagnosis_code hoặc biometric_ref. Với endpoint cần giới hạn trường, phép kiểm allowlist phát hiện trường thừa chưa biết trước.

Một API có thể cố ý cho client bỏ qua unknown field để tương thích, nhưng **phía producer vẫn phải chủ động quyết định trường nào được tiết lộ**.

### 8.3. Điều phải kiểm ngoài JSON body

- HTTP headers, error details, GraphQL introspection và field resolver.
- Response export CSV/PDF, endpoint search/list, pagination và bulk read.
- Cache key theo actor/tenant/version/policy để tránh lộ response giữa ngữ cảnh.
- API gateway logging, tracing, error tracking và session replay.
- SDK client hoặc mobile cache và database offline.
- Documentation/OpenAPI và code generation có vô tình tạo public getter cho trường hạn chế không.

## 9. Schema registry và kiểm thử producer–consumer

Trong kiến trúc microservices, một event mới có thể được ghi vào broker và được nhiều consumer đọc. Trường nhạy cảm **đã đi vào kho dữ liệu của consumer** ngay cả khi code hiện tại chưa sử dụng trường.

### 9.1. Ví dụ sự kiện dễ phát tán dư

~~~json
{
  "event_type": "support_ticket_closed",
  "schema_version": 2,
  "ticket_ref": "tkt_123",
  "tenant_ref": "tenant_05",
  "customer_email": "test.person@example.invalid",
  "resolution_time_seconds": 7200,
  "internal_message": "Nội dung trao đổi có thể nhạy cảm"
}
~~~

Nếu analytics-service chỉ cần đo thời gian hoàn thành, event nên được **thu hẹp tại producer**:

~~~json
{
  "event_type": "support_ticket_closed",
  "schema_version": 3,
  "ticket_category": "technical",
  "resolution_time_bucket": "1_3_hours",
  "channel": "web"
}
~~~

Cấu trúc tối thiểu vẫn cần xem xét metadata broker, quyền truy cập và khả năng liên kết trong dữ liệu tổng hợp. Không mặc định một event không có email là hoàn toàn ẩn danh.

### 9.2. Ma trận kiểm thử tương thích

| Producer | Consumer | Kỳ vọng | Bài kiểm tra bổ sung về riêng tư |
| --- | --- | --- | --- |
| v1 | v1 | Hoạt động theo hợp đồng cũ. | Không có dữ liệu ngoài danh mục v1. |
| v1 | v2 | Consumer mới đọc được lịch sử hoặc xử lý thiếu trường an toàn. | Không tự suy diễn “đã đồng ý” từ missing field. |
| v2 | v1 | Nếu tương thích, consumer cũ không lỗi do field mới. | Không nhận/lưu trường nhạy cảm mà v1 không có mục đích. |
| v2 | v2 | Đủ tính năng mới. | Quyền, purpose, retention và data minimization hoạt động. |
| v2 replay lịch sử | Consumer mới | Replay theo quy trình rõ ràng. | Không dùng dữ liệu cũ cho mục đích mới khi chưa đủ điều kiện. |

Cơ chế tương thích của Avro, Protobuf, JSON Schema hoặc registry cụ thể có thể khác nhau; phải dùng đúng công cụ và quy tắc được tổ chức chọn. **Kiểm tương thích schema không thể tự đánh giá tính hợp lệ của mục đích xử lý.**

## 10. Test dữ liệu trước và sau migration

Một bộ regression test phải có fixture đại diện cho dữ liệu **được tạo trước thay đổi**, **đang chuyển đổi** và **tạo mới sau thay đổi**.

### 10.1. Tập fixture tối thiểu

| Nhóm | Dữ liệu thử nghiệm | Điều cần xác minh |
| --- | --- | --- |
| Bản ghi cũ | Chưa có trường mới; consent/preference chưa biết | Không gán giá trị mặc định mở rộng quyền, không crash. |
| Bản ghi mới | Có trường hợp lệ và trường bị từ chối | Validation và policy hoạt động đúng. |
| Trường rỗng/null | Không có giá trị | Ứng dụng phân biệt “không biết” với “đồng ý” hoặc “đã xử lý”. |
| Trường chứa dữ liệu nhạy cảm giả | Email giả, số điện thoại giả, ghi chú sức khỏe giả | Không xuất sai response/log/event. |
| Nhóm đa tenant | Tài nguyên A/B, cùng ID cục bộ nếu kiến trúc cho phép | Không đọc/ghi/xóa chéo tenant. |
| Dữ liệu đã xóa/đang chờ xóa | Tombstone hoặc trạng thái theo workflow | Migration/restore/replay không tái sinh dữ liệu ngoài quy trình. |
| Quyền đại diện thay đổi | Người chăm sóc bị thu hồi quyền | Client/schema mới không tái mở quyền. |
| Bản ghi ở ranh giới | Chuỗi dài, enum mới, timestamp/timezone, ký tự Unicode | Không ghi log thô hoặc mất dữ liệu sai cách. |

Không sử dụng hồ sơ sức khỏe hoặc sinh trắc học thật chỉ để “test đủ tình huống” nếu không thật sự cần và không có điều kiện bảo vệ phù hợp. Có thể tạo dữ liệu kiểm thử tổng hợp với mẫu giúp phát hiện lỗi schema.

### 10.2. Phân biệt chuyển dữ liệu và mở rộng mục đích

Chạy migration để đảm bảo tính toàn vẹn của tính năng hiện có khác với **backfill dữ liệu đã thu cho một mục đích phân tích mới**. Trước khi đưa dữ liệu lịch sử tới consumer/destination mới, phải xác định:

1. Mục đích ban đầu của dữ liệu và mục đích mới.
2. Điều kiện xử lý, thông báo, lựa chọn hoặc quyền có liên quan theo quy định áp dụng.
3. Sự cần thiết và khả năng giảm lượng dữ liệu lịch sử.
4. Retention và khả năng đáp ứng yêu cầu xóa ở hệ thống đích.
5. Cách chứng minh dữ liệu được chọn đúng phạm vi và không vượt quyền.

**Không coi backfill là một bước kỹ thuật mặc định** khi có schema mới.

## 11. Regression test cho quyền truy cập và mục đích xử lý

Đổi schema có thể thay đổi logic chọn dữ liệu hoặc cách policy được ánh xạ. Ví dụ tách bảng contact sang contact_details nhưng API cũ vẫn gọi JOIN không có điều kiện tenant.

### 11.1. Ma trận quyền cần bao phủ

| Actor | Tài nguyên | Hành động | Mục đích | Kỳ vọng |
| --- | --- | --- | --- | --- |
| Nhân viên hỗ trợ A | Ticket được phân công thuộc tenant A | read summary | CUSTOMER_SUPPORT | Cho phép đúng các trường tối thiểu. |
| Nhân viên hỗ trợ A | Ticket không được phân công thuộc tenant A | read contact | CUSTOMER_SUPPORT | Từ chối nếu chính sách yêu cầu phân công. |
| Nhân viên hỗ trợ A | Hồ sơ thuộc tenant B | read/export | CUSTOMER_SUPPORT | Từ chối, không trả chi tiết nhạy cảm. |
| Service analytics | Hồ sơ cá nhân đầy đủ | read | PRODUCT_ANALYTICS | Từ chối nếu chỉ cần dữ liệu tổng hợp. |
| Người dùng | Hồ sơ của chính mình | update preference | ACCOUNT_SETTINGS | Kiểm danh tính và phạm vi tài nguyên. |
| Người chăm sóc | Hồ sơ trẻ không thuộc quyền hợp lệ | read | CARE_MANAGEMENT | Từ chối và ghi metadata audit phù hợp. |

**Scope OAuth, vai trò hoặc header purpose không đủ nếu chỉ là giá trị do client tự khai.** Server cần xác minh actor, workflow, tenant, resource và điều kiện xử lý đã áp dụng. Các bài test phải chạy qua đúng điểm thực thi quyền của hệ thống, không chỉ mock việc authorize trả true.

### 11.2. Đặc biệt với schema đổi khóa và quan hệ

Khi đổi primary key, foreign key, tenant_id hoặc quan hệ đại diện, kiểm thử:

- JOIN không mất điều kiện tenant.
- Truy vấn by ID không được phép đọc record cùng ID ở tenant khác.
- Policy dựa trên resource owner và trạng thái quan hệ không bị bỏ qua.
- Cache, search index, export job và audit không dùng mapping đã lỗi thời.
- Delete cascade và retention không xóa nhầm hồ sơ người khác hoặc để sót bản sao.

## 12. Hồi quy về lưu giữ, xóa và quyền của chủ thể dữ liệu

Sau khi tách bảng hoặc thêm sự kiện mới, workflow xử lý quyền có thể không biết dữ liệu đang tồn tại ở đâu.

### 12.1. Mỗi thay đổi schema cần cập nhật data lineage

~~~mermaid
flowchart TD
    A["Bản ghi dữ liệu nguồn"] --> B["Bảng mới / Read model"]
    A --> C["API / Cache"]
    A --> D["Event bus / DLQ"]
    D --> E["Analytics / Warehouse"]
    E --> F["Đối tác được phép"]
    A --> G["Backup"]
    H["Yêu cầu truy cập / sửa / xóa"] --> A
    H --> B
    H --> C
    H --> D
    H --> E
    H --> F
    H --> G
~~~

Sơ đồ là khung kiểm kê; nghĩa vụ cụ thể của từng bản sao phụ thuộc loại dữ liệu, mục đích, vai trò của bên xử lý và điều kiện giữ lại hợp lệ.

### 12.2. Các ca kiểm thử quyền cần chạy lại

- **Truy cập:** phạm vi dữ liệu mới có được nhận diện khi chủ thể yêu cầu thông tin?
- **Đính chính:** khi trường gốc thay đổi, read model, search index và báo cáo dẫn xuất có phản ánh đúng không?
- **Xóa:** dữ liệu trong bảng mới, event, cache và vendor có được xử lý theo workflow đã xác định?
- **Giới hạn/rút lại lựa chọn khi áp dụng:** một consumer mới có tiếp tục dùng dữ liệu cũ qua hàng đợi không?
- **Khả năng xuất:** nếu có nghĩa vụ cung cấp thông tin hoặc dữ liệu, export schema có thiếu trường cần thiết hoặc lộ dữ liệu người khác không?
- **Bằng chứng xử lý:** audit log ghi mã yêu cầu, hệ thống đích và trạng thái mà không sao chép toàn bộ hồ sơ nhạy cảm.

### 12.3. Ví dụ test xóa xuyên schema

~~~text
Given:
  subject_A có record trong customer_profile, support_cache và analytics_index
  subject_B có record độc lập trong cùng tenant
  Một yêu cầu xóa subject_A đã được xác minh và chấp nhận xử lý
When:
  chạy workflow xóa trong schema mới
Then:
  mọi data store thuộc phạm vi phải xử lý đều có trạng thái đã xác minh
  không có bản sao subject_A bị tái sinh do replay hoặc restore sai
  subject_B không bị thay đổi ngoài phạm vi
  các bản ghi bắt buộc giữ lại (nếu có) được giới hạn quyền/mục đích/retention
  audit không lưu raw thông tin nhạy cảm của subject_A
~~~

Với backup hoặc hệ thống đối tác không thể xóa tức thời theo kiến trúc hoặc nghĩa vụ áp dụng, cần định nghĩa lộ trình, biện pháp hạn chế và kiểm chứng sau đó; không coi đó là “xóa hoàn tất mọi nơi” nếu chưa đủ bằng chứng.

## 13. Test log, analytics và các hệ thống phụ trợ

Schema mới có thể làm lộ dữ liệu ở những nơi developer không quan sát trong unit tests.

### 13.1. Những đường rò rỉ thường gặp

- Logger serialize toàn bộ request, response hoặc entity sau migration.
- Error tracking chứa câu SQL cùng tham số, message tự do hoặc token.
- APM/tracing tự thu HTTP header, URL query, baggage hoặc custom attributes.
- Analytics SDK nhận field từ data layer hoặc tự ghi page title/referrer.
- Session replay/DOM autocapture ghi dữ liệu từ trường mới của giao diện.
- Search index chứa trường nhạy cảm và bị truy vấn từ một API phổ biến.
- CSV export dùng SELECT * hoặc ORM list tất cả thuộc tính.
- Webhook phát entity mới cho bên nhận cũ dù schema vẫn “tương thích”.
- Dead-letter queue giữ payload lỗi có PII dài hơn nơi lưu chính.
- Bản backup hoặc staging chứa dữ liệu production không được xử lý thích hợp.

### 13.2. Kiểm thử bằng chuỗi nhận dạng giả

Sử dụng **dữ liệu giả an toàn**, ví dụ email test.person@example.invalid, token giả và chuỗi placeholder cho thông tin sức khỏe, để kiểm:

1. Gửi dữ liệu qua API hoặc giao diện thử nghiệm.
2. Quan sát request/response, event bus, log, trace, analytics và kho export.
3. Xác nhận trường chỉ xuất hiện ở nơi và trong phạm vi đã duyệt.
4. Nếu phát hiện rò rỉ, ghi **tên trường, điểm phát sinh, đích nhận, mã test**; không đẩy raw dữ liệu thật vào ticket.
5. Bổ sung negative test để lỗi không tái diễn.

PII scanner theo regex chỉ là lớp hỗ trợ; trường có tên nội bộ, giá trị được mã hóa theo định dạng riêng hoặc khả năng liên kết gián tiếp có thể vượt qua bộ quét. **Schema allowlist và review luồng dữ liệu vẫn là biện pháp nền tảng.**

## 14. Thiết kế test suite theo ma trận thay đổi

Không nhất thiết chạy lại tất cả kiểm thử thủ công, nhưng phải xác định đúng phạm vi ảnh hưởng.

| Hạng mục | Bộ kiểm thử | Ngưỡng/điều kiện đạt |
| --- | --- | --- |
| Schema database | Migration forward, constraint, dữ liệu cũ/mới | Không mất dữ liệu ngoài dự kiến, tenant và khóa liên kết đúng. |
| API contract | OpenAPI diff, response keys, backward compatibility | Không có trường ngoài allowlist, client cũ hoạt động theo phạm vi công bố. |
| Authorization | Vai trò/tenant/đối tượng/purpose | Trường hợp không đủ quyền đều bị từ chối tại server. |
| Event contract | Producer–consumer matrix, registry checks | Không consumer ngoài phạm vi nhận/lưu dữ liệu mới. |
| Analytics | Payload SDK/collector, schema whitelist | Không gửi trường nhạy cảm hoặc định danh không cần. |
| Rights workflow | Truy cập, sửa, xóa, hạn chế và export khi áp dụng | Dữ liệu mới và bản sao được xử lý đúng; không ảnh hưởng người khác. |
| Retention | TTL, job xóa, queue, backup và vendor | Trường/bảng mới có thời hạn, bằng chứng thực thi. |
| Audit | Actor, resource, mục đích, quyết định và kết quả | Có metadata đủ điều tra; không chứa hồ sơ/secret. |
| Resilience | Retry, replay, partial migration, rollback | Không tái tạo dữ liệu đã xóa hoặc mở lại quyền sai. |
| Release | Canary và production monitoring | Không thấy tín hiệu rò rỉ/quyền sai; số liệu trong ngưỡng được phê duyệt. |

### 14.1. Rủi ro ưu tiên cao

Ưu tiên thêm test trước khi phát hành khi thay đổi:

- Trường dữ liệu sức khỏe, sinh trắc, tài chính hoặc dữ liệu trẻ em.
- Cột hoặc quan hệ quyết định quyền: tenant_id, resource_owner, caregiver, policy_ref.
- Trạng thái consent, preference, purpose, legal hold hoặc deletion marker.
- Định danh dùng xuyên nguồn; field giúp liên kết người dùng với tập dữ liệu khác.
- Export, webhook, event bus, backfill hoặc data sharing với bên thứ ba.
- Retention, batch purge, backup/restore hoặc workflow đáp ứng quyền chủ thể.

## 15. Tích hợp kiểm thử vào quy trình CI/CD

Một pipeline nên chặn phát hành khi kiểm thử trọng yếu thất bại hoặc review bắt buộc chưa hoàn tất.

~~~mermaid
flowchart TD
    A["Pull request: schema diff"] --> B["Phân loại dữ liệu và data-flow impact"]
    B --> C{"Có trường/luồng cá nhân mới hoặc mục đích đổi?"}
    C -->|"Có"| D["Privacy review + cập nhật data inventory"]
    C -->|"Không"| E["Contract/migration/rights tests"]
    D --> E
    E --> F{"Bộ kiểm thử trọng yếu đạt?"}
    F -->|"Không"| G["Chặn merge/deploy và sửa"]
    F -->|"Có"| H["Triển khai có kiểm soát / canary"]
    H --> I["So sánh payload, quyền, log và metric"]
    I --> J{"Không có dấu hiệu hồi quy?"}
    J -->|"Không"| K["Dừng rollout, cô lập luồng và xử lý dữ liệu đã phát tán"]
    J -->|"Có"| L["Mở rộng rollout, lưu bằng chứng, giám sát"]
~~~

### 15.1. Các bước tự động hóa có giá trị

1. Diff DDL, OpenAPI và event schema được quản lý.
2. Phân loại field mới theo data catalog; bắt buộc người phụ trách xác nhận trường chưa phân loại.
3. Chạy lint/schema compatibility tests và migration trên dữ liệu tổng hợp.
4. Chạy negative tests response/event: **không có field dư**.
5. Kiểm test BOLA/IDOR, tenant, scope và purpose đối với resource bị ảnh hưởng.
6. Chạy test rights/retention với fixture dùng schema cũ và mới.
7. Quét biến động payload ở log, analytics, webhook và dead-letter queue trong môi trường kiểm thử.
8. Tạo báo cáo bằng chứng gắn commit, schema version, test và owner phê duyệt.

### 15.2. Những việc không nên tự động phê duyệt

Một schema checker không thể tự quyết định rằng việc dùng ngày sinh cho marketing có phù hợp với mục đích ban đầu không. Một kết quả all tests passed cũng không tự chứng minh rằng mục đích xử lý đã được thông báo, rằng đối tác được phép nhận dữ liệu hoặc rằng đánh giá tác động quyền riêng tư không còn cần thiết.

**CI/CD là cơ chế thực thi kiểm soát đã được quyết định**, không thay thế quyết định về mục đích, điều kiện xử lý và rủi ro đối với con người.

## 16. Triển khai canary, quan sát và rollback

Đổi schema trên production có thể gây hồi quy chỉ xuất hiện với dữ liệu thật, lưu lượng lớn hoặc một consumer chưa được biết đến. Vì vậy cần có kế hoạch quan sát theo phiên bản.

### 16.1. Cần đo gì?

| Tín hiệu | Phát hiện |
| --- | --- |
| Trường JSON/event mới ở client/consumer cũ | Lộ field hoặc hợp đồng sai. |
| Tỷ lệ truy cập DENY/ALLOW theo tenant | Quyền sai hoặc policy chưa áp dụng. |
| Export/download volume bất thường | Dữ liệu đang bị trích xuất ngoài dự kiến. |
| Schema validation failures | Producer/consumer lệch phiên bản hoặc mapping sai. |
| Dữ liệu nhạy cảm trong log/telemetry | Hồi quy do logger, SDK hoặc error tracking. |
| Lỗi workflow xóa/retention | Bản sao mới chưa được đưa vào xử lý vòng đời. |
| Queue lag và DLQ volume | Bản ghi migration/replay bị kẹt hoặc có nguy cơ phát lại. |
| Dữ liệu/null distribution | Backfill sai, mất giá trị hoặc mặc định không đúng. |
| Consumer/version adoption | Client cũ còn hoạt động hoặc đích nhận chưa nâng cấp. |

Giám sát nên dùng **số đếm, mã tham chiếu và metadata cần thiết**, không sao chép dữ liệu cá nhân vào dashboard để “kiểm thử nhanh”.

### 16.2. Rollback không phải quay ngược thời gian dữ liệu

Rollback code không tự:

- Thu hồi response đã gửi cho client.
- Xóa field đã đưa vào kho của vendor.
- Gỡ raw dữ liệu khỏi log, queue, backup hoặc export.
- Hoàn tác dữ liệu đã backfill hoặc schema migration phá hủy.
- Khôi phục quyền chủ thể dữ liệu nếu đã tạo thêm bản sao.

Do đó hãy phân biệt:

- **Rollback code/config:** trả lại phiên bản ứng dụng hoặc policy an toàn.
- **Rollback/forward-fix schema:** khôi phục compatibility mà không phá dữ liệu.
- **Data remediation:** xử lý bản sao, field và quyền liên quan đã phát sinh.
- **Incident response:** nếu đã có tiết lộ hoặc xử lý không phù hợp, đánh giá tác động và nghĩa vụ liên quan.

Đối với migration có khả năng phá hủy dữ liệu, cần chuẩn bị phương án **roll-forward** và backup/restore có kiểm soát thay vì mặc định đảo ngược DDL an toàn. Trước khi restore phải kiểm trường hợp dữ liệu đã xóa hợp lệ, thay đổi quyền và retention.

## 17. Tình huống thực hành: thêm trường dữ liệu sức khỏe

Một nền tảng đặt lịch khám thêm trường chronic_condition_flag vào hồ sơ để hỗ trợ một workflow y tế được phê duyệt. Hệ thống hiện có appointment API, notification service, analytics, report CSV và backup.

### 17.1. Rủi ro tiềm ẩn

- API appointment trả toàn bộ entity và làm lộ trường mới cho người dùng chỉ cần xem lịch.
- Notification service nhận event kèm chronic_condition_flag, dù chỉ cần thời gian nhắc.
- Analytics tự nối field mới với user ID và tạo hồ sơ hành vi.
- CSV report xuất field mới cho nhân viên hành chính không có nhiệm vụ chuyên môn.
- Log lỗi ghi raw request khi một giá trị bị invalid.
- Xóa dữ liệu có yêu cầu hợp lệ chỉ xử lý bảng cũ, không xử lý bảng dẫn xuất mới.
- Retention không phân biệt dữ liệu dùng để chăm sóc với thống kê tổng hợp.

### 17.2. Ma trận kiểm thử đề xuất

| Case | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| T01 | Bản ghi cũ không có cờ bệnh lý | Không gán giá trị có nghĩa sai; UI và API xử lý theo policy. |
| T02 | Người dùng tự xem lịch | Chỉ có trường lịch hẹn; không có chronic_condition_flag trong response. |
| T03 | Nhân viên y tế được phân công truy cập đúng workflow | Trường chỉ hiển thị nếu quyền, resource và mục đích thực sự cho phép. |
| T04 | Nhân viên khác hoặc tenant khác | Không nhận trường, không dùng lỗi để đoán giá trị. |
| T05 | Tạo event nhắc lịch | Không chứa chronic_condition_flag trong event, queue, DLQ và thông báo. |
| T06 | Export CSV dành cho hành chính | Header và nội dung không chứa trường sức khỏe mới. |
| T07 | Trigger lỗi validation có giá trị thử nghiệm | Error/log không chứa plaintext trường nhạy cảm. |
| T08 | Yêu cầu xóa hợp lệ | Xử lý theo policy trong bảng nguồn, read model, export và các bản sao liên quan. |
| T09 | Replay event v1 và v2 | Không tự gửi trường mới cho consumer cũ hoặc mục đích không phù hợp. |
| T10 | Rollback/canary | Không hồi sinh quyền truy cập sai hoặc bản dữ liệu đã xóa. |

### 17.3. Tiêu chí mở rộng rollout

Chỉ tiếp tục triển khai khi:

1. Tất cả test trường nhạy cảm và phân quyền trọng yếu đạt.
2. Có xác nhận data flow và purpose của trường mới.
3. Consumer và export được kiểm theo schema allowlist.
4. Retention, xóa, các bản sao và trách nhiệm vendor đã được rà soát.
5. Canary không phát hiện rò field trong response, log, analytics hoặc webhook.
6. Nhóm chịu trách nhiệm có bằng chứng và xử lý được các điểm chưa chắc chắn.

**Quan trọng:** việc triển khai schema cho chức năng y tế không tự cho phép sử dụng dữ liệu đó cho nghiên cứu, quảng cáo hoặc mô hình AI. Những mục đích mới cần đánh giá riêng.

## 18. Ví dụ báo cáo regression test có thể kiểm toán

Báo cáo tốt không chỉ ghi “test passed”. Nó nêu rõ phạm vi và phiên bản của bằng chứng.

~~~yaml
change_id: SCH-2026-011
schema_changes:
  - customer_profile.contact_preference
  - support_ticket_closed.v3
change_type:
  - database_additive
  - event_contract_change
data_categories:
  - account_preferences
  - support_activity_metadata
affected_components:
  - customer-api
  - support-service
  - notification-consumer
  - analytics-consumer
privacy_review:
  purpose_confirmed: true
  data_flow_reviewed: true
  historical_backfill_approved: false
tests:
  - name: api_response_allowlist
    status: passed
  - name: tenant_authorization
    status: passed
  - name: event_consumer_matrix
    status: passed
  - name: deletion_propagation
    status: pending
release_decision: blocked
reason: "Deletion propagation has not been verified"
evidence_refs:
  - build-report-reference
  - schema-diff-reference
owner: data-platform-team
~~~

Dữ liệu trên là ví dụ minh họa; một hệ thống thật cần ghi đúng phiên bản/commit, môi trường, người duyệt và nơi bằng chứng được lưu. **Không được ghi release_decision: approved nếu test trọng yếu đang pending** mà không có quyết định theo quy trình và điều kiện được phép cụ thể.

### 18.1. Checklist bằng chứng

- Đúng schema diff và mục đích thay đổi đã được phê duyệt.
- Có kết quả chạy test trên cả dữ liệu cũ và mới.
- Bằng chứng trường dư không xuất qua API/event/export.
- Bằng chứng quyền tenant, resource, purpose hoạt động đúng.
- Xác nhận log, analytics, cache, queue và vendor trong phạm vi.
- Kết quả workflow xóa, retention và dữ liệu lịch sử.
- Các ngoại lệ hoặc điểm chưa biết được ghi rõ người phụ trách.
- Phiên bản code, config, schema, test và trạng thái rollout nhất quán.

## 19. Lỗi thường gặp khi kiểm thử hồi quy schema

| Lỗi | Hệ quả | Biện pháp |
| --- | --- | --- |
| Chỉ kiểm migration chạy thành công | Không thấy trường rò ra API, event, export hoặc log. | Kết hợp data-flow và end-to-end negative tests. |
| Cho rằng thêm field optional luôn an toàn | Consumer cũ vẫn nhận dữ liệu không cần. | Kiểm phân quyền theo field và mục đích ở producer. |
| Chỉ kiểm JSON Schema cho response bắt buộc | Không phát hiện trường thừa. | Kiểm chính xác allowlist và behavior runtime. |
| Backfill mặc định dữ liệu cũ | Có thể thay đổi mục đích hoặc diễn giải consent sai. | Review điều kiện dữ liệu lịch sử và mapping. |
| Bỏ qua schema cũ khi migration | Client/event cũ lỗi hoặc dùng giá trị sai. | Fixture v1/v2, compatibility matrix. |
| Chỉ test UI | API trực tiếp, search, batch, export vẫn lộ dữ liệu. | Test tại server, broker, storage và đường truy cập phụ. |
| Ghi raw payload để debug | Tạo bản sao dữ liệu nhạy cảm trong log. | Test data giả, metadata tối thiểu, masking/allowlist. |
| Không test cross-tenant sau đổi khóa | Rò bản ghi giữa khách hàng tổ chức. | Test authorization khi JOIN, cache và mapping thay đổi. |
| Không đưa bảng mới vào workflow xóa | Yêu cầu xóa không còn đầy đủ. | Data lineage và deletion propagation tests. |
| Không biết consumer nào đang dùng event | Đẩy dữ liệu thêm tới bên nhận chưa được duyệt. | Inventory producer/consumer, registry và permissions. |
| Chạy test với dữ liệu thật không cần thiết | Tạo nguy cơ mới trong môi trường test. | Fixture tổng hợp, kiểm soát test environment. |
| Rollback chỉ chuyển code | Dữ liệu đã chia sẻ hoặc backfill còn ở nơi nhận. | Data remediation và kế hoạch xử lý bản sao. |
| Coi kết quả test xanh là đủ cho mục đích mới | Thiếu điều kiện xử lý, minh bạch hoặc đánh giá tác động. | Privacy review cùng kỹ thuật, không tự phê duyệt bằng CI. |

## 20. Danh sách kiểm tra trước khi phát hành

- [ ] Đã xác định loại schema thay đổi: database, API, event, log, index, warehouse, export hay nhiều lớp.
- [ ] Có data-flow diff: nguồn, dịch vụ xử lý, consumer, đối tác, cache, queue, backup.
- [ ] Trường dữ liệu mới/đổi nghĩa được phân loại, có owner và mục đích rõ.
- [ ] Đã đánh giá điều kiện xử lý, minimization, minh bạch và quyền nếu thay đổi mục đích/phạm vi.
- [ ] Schema compatibility được kiểm với producer–consumer và client phiên bản cũ/mới.
- [ ] Mọi API/DTO/event chỉ phát các field được phép; negative tests tìm trường thừa.
- [ ] Các điểm thực thi phân quyền kiểm actor, action, resource, tenant, purpose và policy.
- [ ] Database migration/backfill có checkpoint, idempotency và đối soát dữ liệu cũ/mới.
- [ ] Không tạo consent/preference giả từ default hoặc dữ liệu lịch sử không rõ trạng thái.
- [ ] Export, search, cache, webhook, log, trace, SDK, analytics và DLQ được kiểm thử dữ liệu nhạy cảm.
- [ ] Retention và quy trình quyền chủ thể được cập nhật cho bảng, event và bản sao mới.
- [ ] Yêu cầu xóa/sửa/truy cập đã được thử xuyên data flow theo quy định áp dụng.
- [ ] Fixture dùng dữ liệu giả, bao gồm dữ liệu trước schema thay đổi và nhóm nhạy cảm khi cần.
- [ ] Canary có giám sát schema drift, field leaks, quyền sai và bất thường export.
- [ ] Có tiêu chí chặn rollout, rollback/roll-forward, data remediation và owner phê duyệt.
- [ ] Báo cáo kiểm thử ghi rõ phiên bản code/schema, bằng chứng và các điểm chưa xác minh.

## 21. Câu hỏi tự kiểm tra

**Câu hỏi 1.** Một API v1 tiếp tục chạy bình thường sau khi thêm cột health_note. Vì sao chỉ kiểm 200 OK và JSON parse thành công là chưa đủ?

*Gợi ý:* response serialization, field-level authorization, cache, export và mục đích của client cũ.

**Câu hỏi 2.** Một event v2 có thêm trường customer_email dưới dạng optional. Consumer v1 có thể bỏ qua trường mới mà không lỗi. Vì sao vẫn có rủi ro quyền riêng tư?

*Gợi ý:* broker, DLQ, lưu trữ của consumer và các đích nhận dữ liệu ngoài mục đích.

**Câu hỏi 3.** Trường marketing_preference vừa được thêm với default true và được backfill cho tài khoản cũ. Những ca kiểm thử và bước đánh giá nào là bắt buộc phải xem xét trước rollout?

*Gợi ý:* ý nghĩa của trạng thái chưa biết, điều kiện xử lý, lịch sử lựa chọn và việc dùng dữ liệu ngoài mục đích.

**Câu hỏi 4.** Quy trình xóa hồ sơ vẫn xóa bảng customer_profile, nhưng migration thêm bảng customer_contact_cache. Làm sao xây ca kiểm thử để phát hiện hồi quy này?

*Gợi ý:* data lineage, quyền truy cập vào bảng mới, job xóa, cache, restore và quyền của người khác.

**Câu hỏi 5.** Khi rollback phiên bản ứng dụng có lỗi xuất trường nhạy cảm, còn điều gì phải kiểm tra ngoài mã nguồn?

*Gợi ý:* dữ liệu đã truyền, đối tác, log, queue, cache, export, thông báo và trách nhiệm xử lý sự cố.

## 22. Bài tập thực hành: hồi quy schema của hệ thống nhiều tenant

Một nền tảng quản lý lịch hẹn cho nhiều tổ chức hiện có:

- Bảng appointment(id, tenant_id, subject_ref, start_time, status).
- API GET /appointments/{id} và danh sách tìm kiếm.
- Event appointment_created gửi tới notification-service.
- Analytics-service nhận số lượt hoàn thành.
- Cơ chế xóa dữ liệu và retention áp dụng theo từng tổ chức.

Đề xuất thay đổi:

- Thêm cột health_reason và caregiver_ref.
- Cập nhật DTO cho API bằng cách serialize toàn bộ entity.
- Thêm health_reason vào event để “consumer nào cần thì dùng”.
- Backfill caregiver_ref từ hồ sơ lịch sử.
- Thay đổi search index nhưng chưa cập nhật workflow xóa.

**Yêu cầu:**

1. Lập bảng schema diff và phân loại dữ liệu mới; mô tả ít nhất sáu rủi ro quyền riêng tư.
2. Xác định mục đích thật sự cần health_reason và caregiver_ref, cùng đối tượng được quyền truy cập.
3. Vẽ data-flow từ API/DB tới cache, event, notification, analytics, index, backup và đối tác nếu có.
4. Viết **ma trận consumer v1/v2** và nêu cách xử lý field lạ, dữ liệu lịch sử và replay.
5. Đề xuất DTO/projection và event schema thay thế không phát tán thông tin sức khỏe.
6. Viết tối thiểu tám ca kiểm thử gồm field allowlist, quyền chéo tenant, đại diện chăm sóc, backfill, log, export, xóa và restore.
7. Thiết kế lộ trình expand–migrate–contract và tiêu chí canary/rollback.
8. Xác định những vấn đề cần nhóm quyền riêng tư/pháp chế đánh giá độc lập với test kỹ thuật.
9. Nêu bằng chứng nào cho phép tuyên bố hệ thống đã sẵn sàng và trường hợp nào phải chặn phát hành.

**Tiêu chí hoàn thành:** trả lời được **thay đổi schema ảnh hưởng ai, dữ liệu nào, luồng nào, điều kiện xử lý nào**, chứng minh không mở rộng truy cập và chia sẻ trái mục đích, đồng thời bảo toàn khả năng lưu giữ, sửa, xóa và đáp ứng quyền của chủ thể dữ liệu.

## 23. Kết luận

**Kiểm thử hồi quy sau thay đổi schema** là hoạt động xác minh cả **tính đúng đắn của hệ thống** lẫn **giới hạn xử lý dữ liệu cá nhân** sau mỗi thay đổi cấu trúc hoặc ngữ nghĩa dữ liệu. Thêm một trường optional, đổi một khóa, mở một consumer hoặc backfill bảng cũ đều có thể làm thay đổi khả năng nhận diện, truy cập, chia sẻ, lưu giữ và xóa dữ liệu.

Một quy trình hiệu quả kết hợp **schema diff, data-flow review, contract test, negative privacy tests, migration kiểm soát, kiểm thử quyền chủ thể, canary và bằng chứng vận hành**. Chỉ khi dữ liệu tiếp tục được xử lý đúng mục đích, đúng người nhận, đúng thời hạn và có thể kiểm chứng, thay đổi schema mới thực sự an toàn theo tinh thần **Privacy by Design**.

