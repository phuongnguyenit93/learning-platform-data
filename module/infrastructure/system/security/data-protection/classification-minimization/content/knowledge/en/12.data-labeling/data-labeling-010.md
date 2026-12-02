# Label conflict: Nhận diện và giải quyết xung đột nhãn dữ liệu

> **Chương:** Label  
> **Phạm vi:** Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu: kiểm kê, gắn nhãn nhạy cảm, quản lý mục đích, quyền chia sẻ, masking, retention, xóa và bảo vệ log, backup, dữ liệu thử nghiệm trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **label conflict** và phân biệt xung đột nhãn thực với việc nhiều nhãn khác chiều cùng mô tả hợp lệ một tài sản.
2. Nhận diện xung đột giữa nhãn chủ dữ liệu phê duyệt, scanner đề xuất, policy trung tâm, producer, consumer và những nhãn kế thừa qua lineage.
3. So sánh đúng tài sản, chiều nhãn, phạm vi, taxonomy, phiên bản và thời điểm trước khi kết luận có xung đột.
4. Đề xuất cơ chế kiểm soát tạm thời theo rủi ro mà không tự động mở quyền, hạ mức bảo vệ, kéo dài retention hoặc xóa hồ sơ cần giữ.
5. Thiết kế finding có provenance, evidence, owner, trạng thái review và tiêu chí xác nhận đóng.
6. Phân tích xung đột trên database, API, event, ảnh/OCR, cache, log, warehouse, backup và môi trường kiểm thử.
7. Xây dựng policy-as-code và kiểm thử để chuyển nhãn metadata thành hành vi có thể kiểm chứng.

## 1. Label conflict là gì?

**Label** là một thuộc tính quản trị được gắn vào tài sản dữ liệu. Nhãn có thể mô tả **loại dữ liệu**, **mức nhạy cảm**, **mục đích xử lý**, **người nhận**, **điều kiện lưu giữ**, **nguồn gốc** hoặc **trạng thái xác minh**.

**Label conflict (xung đột nhãn)** là tình huống hai hay nhiều kết luận về **cùng một tài sản, cùng một chiều thuộc tính và cùng phạm vi so sánh có ý nghĩa** mâu thuẫn đến mức không thể đồng thời dùng để xác định chính sách nếu chưa làm rõ.

Ví dụ, chủ dữ liệu đã phê duyệt mức **Restricted** cho trường ảnh tài liệu nhận dạng, nhưng pipeline đồng bộ nhãn lại ghi **Internal** vào catalog của trường đó. Nếu một dịch vụ xuất dữ liệu dựa vào Internal, dữ liệu có thể được chia sẻ rộng hơn mức được phê duyệt. Đây là xung đột cần điều tra cả metadata lẫn tác động runtime.

Ngược lại, cùng một cột có **data_category = personal.contact.phone**, **classification = Confidential**, **purpose = delivery**, **retention_policy = delivery_schedule** không tạo xung đột. Bốn nhãn giải thích bốn phương diện khác nhau.

### 1.1. Nhãn không phải kiểm soát thực thi

Gắn nhãn Restricted không tự mã hóa một cột, không chặn API gửi raw data, không xóa file test và không giới hạn cache TTL. Sau khi giải quyết conflict ở catalog, vẫn phải kiểm tra:

- API/DTO có gửi trường không cần thiết không?
- Role và quan hệ với bản ghi có được xác minh ở server không?
- Log, trace, APM, event, DLQ, export và backup có tạo bản sao không?
- Retention và xóa dữ liệu có thực thi đúng nguồn nghĩa vụ và mục đích không?

**Một nhãn đúng nhưng không có enforcement vẫn là thiết kế thiếu kiểm soát.**

## 2. Nhãn đa chiều: Đừng tạo conflict giả

Trước khi so sánh, đưa mỗi label vào đúng chiều metadata.

| Chiều | Ví dụ | Câu hỏi khi đối soát |
| --- | --- | --- |
| **Data category** | Personal, financial, health, identity | Có thể thuộc nhiều loại cùng lúc không? |
| **Classification level** | Public, Internal, Confidential, Restricted | Các mức có cùng taxonomy và thứ tự không? |
| **Processing purpose** | Delivery, support, reporting | Đây là các mục đích riêng hay một mục đích bị thêm chưa duyệt? |
| **Recipient scope** | Shipping service, assigned analyst | Những bên nhận được phép theo từng tác vụ là ai? |
| **Retention rule** | Active task, record schedule, backup cycle | Cùng bản sao, điều kiện và mốc tính hạn chưa? |
| **Identifiability** | Direct, pseudonymous, aggregated | Có còn khóa liên kết hoặc khả năng suy luận không? |
| **Lineage** | Derived from source A | Bản dẫn xuất nào kế thừa thuộc tính nguồn? |
| **Review state** | Proposed, confirmed, disputed | Giá trị là gợi ý hay quyết định đã phê duyệt? |

Một dataset sức khỏe có thể đồng thời mang nhãn **health**, **personal data** và **Restricted** mà không hề tranh chấp. Nhưng hai giá trị **Internal** và **Restricted** trong cùng chiều classification cho đúng cột và cùng thời điểm thường cần xử lý.

### 2.1. Ba kiểm tra ngữ nghĩa bắt buộc

1. **Cùng tài sản?** Một bản ảnh gốc khác bản ảnh đã redacted, môi trường production khác staging, một cột nguồn khác view tổng hợp.
2. **Cùng chiều?** Health data là nhóm nội dung, Restricted là mức bảo vệ; không đặt chúng cạnh nhau trong một bảng ưu tiên đơn chiều.
3. **Cùng phạm vi và thời điểm?** Nhãn được áp cho toàn bảng hay một field, cho consumer nào, theo phiên bản nào và ở giai đoạn nào?

Nếu câu trả lời chưa rõ, trước hết phải giải quyết **identity mapping**, **taxonomy mapping** hoặc **scope**. Không gắn nhãn conflict dựa trên chuỗi tên giống nhau.

## 3. Các dạng xung đột thường gặp

| Loại | Biểu hiện | Sai lầm có thể xảy ra |
| --- | --- | --- |
| **Classification downgrade** | Restricted từ nguồn, Internal ở dữ liệu copy | Hạ quyền, masking hoặc bảo vệ không phù hợp |
| **Parent–child mismatch** | Bảng Internal nhưng cột Restricted | Consumer chỉ đọc nhãn bảng và bỏ sót cột |
| **Source–derived mismatch** | Ảnh Restricted, OCR text gắn Public | Bản text dễ tìm kiếm bị lộ |
| **Purpose mismatch** | Địa chỉ giao hàng được gắn thêm marketing | Sử dụng sai mục đích |
| **Recipient mismatch** | Chỉ cho shipping, nhưng analytics cũng nhận | Mở rộng phạm vi chia sẻ |
| **Retention conflict** | Cache lấy lịch giữ của chứng từ bắt buộc | Giữ quá lâu hoặc xóa không phù hợp |
| **Taxonomy conflict** | Sensitive ở nguồn, Restricted ở đích | Mapping ngữ nghĩa sai hoặc chưa được duyệt |
| **Temporal conflict** | Chính sách mới khác nhãn đã lưu theo version cũ | Áp sai policy cho dữ liệu lịch sử |
| **Environment drift** | Snapshot production thành test_only | Hạ bảo vệ dù vẫn chứa dữ liệu thật |
| **Scanner–owner disagreement** | Scanner phát hiện PII, owner nói dữ liệu giả | Chặn nhầm hoặc bỏ sót dữ liệu cá nhân |
| **Alias/identity conflict** | Hai đường dẫn chỉ cùng tài sản, nhãn khác nhau | Metadata bị phân mảnh và đồng bộ không đúng |

Không phải mọi sai lệch bảo mật đều là label conflict. Nếu catalog ghi Confidential chính xác nhưng middleware vẫn log số điện thoại, đó là **enforcement drift**: nhãn và hành vi hệ thống không khớp. Phải sửa logger và xử lý bản sao, không chỉ đổi nhãn.

## 4. Nguồn tạo nhãn và provenance

Các nguồn thường gặp gồm: người quản trị dữ liệu, chủ nghiệp vụ, policy registry, scanner, schema registry, service producer, công cụ lineage, ETL, nhà cung cấp cloud, import catalog và thao tác thủ công.

Mỗi nguồn có điểm mạnh và hạn chế:

| Nguồn | Có thể cung cấp bằng chứng về | Không tự chứng minh được |
| --- | --- | --- |
| Chủ dữ liệu | Mục đích, tính cần thiết, người nhận hợp lệ | Mọi bản sao kỹ thuật mới |
| Policy đã duyệt | Taxonomy và điều kiện kiểm soát | Runtime luôn tuân thủ |
| Data steward | Identity, nhãn và lịch sử catalog | Giá trị phát sinh trong ứng dụng |
| Schema scanner | Trường, kiểu dữ liệu, tên đối tượng | Mục đích và dữ liệu phi cấu trúc bên trong |
| Content scanner | Dấu hiệu PII/sensitive | Không có false positive/false negative |
| API contract | Trường producer dự kiến gửi | Mọi đường lỗi, debug hay phiên bản cũ |
| Runtime/egress audit | Payload/luồng đã quan sát trong phạm vi | Mọi hành vi không được ghi nhận |
| Lineage | Nguồn–biến đổi–sink được phát hiện | Export thủ công và pipeline tùy chỉnh bị bỏ sót |

**Nhãn được phê duyệt** và **quan sát kỹ thuật** có thể bất đồng mà cả hai nguồn vẫn cung cấp bằng chứng hữu ích. Không dùng quy tắc “owner luôn đúng”, “scanner luôn đúng” hoặc “last write wins” để loại bỏ nguồn còn lại.

### 4.1. Mẫu dữ liệu cho một assertion

~~~yaml
asset_id: prod/commerce/orders/recipient_phone
asset_version: schema-v5
dimension: classification
taxonomy_ref: company-classification-v2
value: confidential
source:
  type: approved_catalog
  reference: CAT-DEMO-017
approved_by: order_data_owner
review_state: confirmed
observed_at: "2026-01-10T08:00:00Z"
evidence_ref: metadata-only-review
~~~

**Assertion** là một tuyên bố có nguồn, không nhất thiết là giá trị cuối cùng. Một tài sản có thể giữ nhiều assertions để truy vết. Không đưa số điện thoại hoặc giá trị cá nhân thật vào bản ghi metadata.

## 5. Khóa identity và phạm vi phiên bản

Không dùng tên trường đơn lẻ làm khóa. Hai hệ thống khác nhau đều có thể có cột **email** và hai bản sao có cùng nội dung nhưng vai trò quản trị khác nhau.

Ví dụ định danh minh họa:

~~~text
environment / tenant / system / storage / namespace /
object / field-path / asset-version

prod / commerce / postgres / public / orders / recipient_phone / v5
prod / commerce / kafka / orders / OrderCreated / recipientPhone / v3
test / commerce / postgres / public / orders_test / recipient_phone / v5
~~~

Đây là cấu trúc do tổ chức thiết kế, không phải chuẩn bắt buộc. Các phiên bản khác nhau có thể được ánh xạ qua migration hoặc lineage nhưng **không bị nhập làm một tài sản**.

Cần ghi timestamp của catalog snapshot và lần quét. Nếu một schema migration diễn ra giữa hai lần chụp, sự khác biệt có thể là **chuyển trạng thái hợp lệ**, chưa phải conflict cần chặn. Tương tự, nhãn của bản redacted không được áp ngược cho ảnh gốc.

## 6. Phân loại theo cấp hạt dữ liệu

Label có thể xuất hiện ở nhiều cấp:

| Cấp | Ví dụ | Rủi ro |
| --- | --- | --- |
| Namespace/system | Toàn bộ ứng dụng đặt hàng | Nhãn tổng quát che khuất trường nhạy cảm |
| Database/table | Bảng khách hàng | Nhiều loại thông tin khác nhau |
| Column / JSON path | recipient_phone, identity.document | Đủ chi tiết cho field-level policy |
| Row/record | Hồ sơ thuộc quy trình đặc biệt | Cần điều kiện bản ghi hoặc quan hệ |
| Object/file | Ảnh, PDF, CSV | Có thể chứa nhiều nhóm dữ liệu |
| OCR region | Vùng giấy tờ chứa định danh | Dẫn xuất text có thể giữ thông tin |
| Event/API field | Trường trong payload theo người nhận | Người nhận/mục đích khác nguồn |
| Derived table/model output | Tổng hợp hoặc kết quả suy luận | Có thể tái định danh hoặc tạo loại nhạy cảm mới |

Một tổ chức có thể chọn mức bảo vệ của container bằng mức nhạy cảm cao nhất bên trong, nhưng đó phải là **quy tắc inheritance được định nghĩa và kiểm thử**, không phải giả định mọi nhãn cấp cha luôn thắng cấp con.

**Điều quan trọng:** không để nhãn thấp của bucket hoặc table hạ bảo vệ của cột/ảnh được đánh giá ở mức cao.

## 7. Xử lý conflict về mức nhạy cảm

Giả sử một taxonomy nội bộ có thứ tự tăng dần:

~~~text
Public < Internal < Confidential < Restricted
~~~

Với **cùng tài sản**, **cùng taxonomy** và **cùng chiều classification**, khi có hai assertion Confidential và Restricted, có thể áp dụng **effective protection** ở mức nghiêm ngặt hơn **trong thời gian chờ review**.

Tuy nhiên, hãy tách ba đối tượng:

1. **Source assertions:** các đề xuất và lịch sử chứng cứ.
2. **Effective protection:** các hạn chế thực sự đang được áp dụng tại runtime.
3. **Approved label:** nhãn chính thức sau khi người có thẩm quyền xác minh.

Nếu chọn Restricted tạm thời nhưng catalog vẫn còn tranh chấp, không được đóng finding. Ngược lại, khi đánh giá chứng minh dữ liệu đã được tổng hợp và giảm rủi ro phù hợp, có thể xem xét nhãn mới cho **bản dẫn xuất cụ thể** mà không thay nhãn nguồn.

### 7.1. Khi không thể so sánh

Không có phép **max** hợp lý giữa các data categories như Health và Financial. Không có thứ tự hơn/kém giữa hai mục đích Delivery và Analytics. Nếu taxonomy nguồn dùng **Highly Confidential**, taxonomy đích dùng **Restricted**, phải có mapping được phê duyệt và version hóa. Khi chưa có, đánh dấu **TAXONOMY_MAPPING_GAP** thay vì tự suy giá trị thấp hơn.

## 8. Xung đột mục đích và phạm vi người nhận

Một trường có thể được dùng cho nhiều mục đích khác nhau **nếu từng mục đích được đánh giá và phê duyệt theo điều kiện áp dụng**. Tuy nhiên, thêm nhãn **marketing** vào một cột thu thập cho giao hàng không tự hợp thức hóa sử dụng cho quảng cáo.

### 8.1. Không hợp nhất allowlist bừa bãi

Giả sử policy A cho phép Shipping Service đọc địa chỉ để giao hàng. Policy B đề xuất Shipping Service và Analytics Service. Phép hợp nhất danh sách hai policy có thể làm rộng quyền quá mức.

Trước khi cấp thêm quyền phải xác minh:

- Analytics cần **địa chỉ gốc** hay chỉ mã vùng/tập tổng hợp?
- Mục đích phân tích có được xác định cụ thể và chấp thuận không?
- Consumer nào, môi trường nào, đúng trạng thái công việc nào?
- Có thể dùng projection, masking, aggregate hoặc dữ liệu giả không?
- Retention và nơi nhận mới có kiểm soát và owner rõ không?

Khi chưa duyệt, hệ thống có thể giữ nguyên đường đã được phép và tạm hạn chế **đường mới**, theo quy trình quản trị rủi ro. Đối với chức năng cần dữ liệu để đảm bảo an toàn, hành vi khi policy chưa xác định phải được thiết kế trước để không vô tình ngắt chức năng thiết yếu.

### 8.2. Nhãn purpose không thay thế authorization

Client tự gửi **purpose = safety** hay **purpose = delivery** không chứng minh actor được phép xem dữ liệu. Phải suy ra quyền từ định danh tin cậy, tác vụ được duyệt, quan hệ với tài nguyên và trạng thái workflow.

## 9. Xung đột retention: Không chọn số ngày theo phép max/min

Một bản chứng từ theo nghĩa vụ được xác minh có thể cần giữ lâu hơn cache phục vụ một request. Nếu đồng bộ chung một label retention cho cả hai, có thể dẫn đến:

- **Giữ quá mức:** raw request, log hoặc dữ liệu test bị giữ theo lịch chứng từ dù không cần.
- **Xóa quá sớm:** bản ghi phải giữ được xử lý theo TTL của cache hoặc file tạm.
- **Xóa không nhất quán:** database đã xóa nhưng event, export, backup hoặc warehouse còn dữ liệu.
- **Kéo dài không có hạn:** ngoại lệ tạm giữ không có chủ sở hữu và điều kiện gỡ bỏ.

| Tài sản | Mục đích riêng | Câu hỏi retention |
| --- | --- | --- |
| Kho chứng từ | Lưu hồ sơ theo nghĩa vụ đã duyệt | Loại chứng từ, mốc hạn, ngoại lệ |
| Cache | Tăng tốc tác vụ | TTL và invalidation khi hết nhiệm vụ |
| Application log | Chẩn đoán | Có cần giá trị gốc và trong bao lâu? |
| Event/DLQ | Giao tiếp/retry | Payload, quyền và thời gian giữ |
| Analytics | Thống kê | Có cần dòng cá nhân hay chỉ aggregate? |
| Test snapshot | Kiểm thử | Vì sao phải dùng dữ liệu thật? |
| Backup | Khôi phục | Vòng đời, khả năng restore, xử lý dữ liệu quá hạn |

Không thể kết luận **max(7, 365) ngày** là đáp án đúng. Mỗi bản sao có mục đích, điều kiện và mốc tính hạn; cần chủ trách nhiệm xác minh nguồn chính sách và nghĩa vụ áp dụng. Không tự xóa hoặc kéo dài retention chỉ để giải quyết một finding metadata.

## 10. Nhãn dẫn xuất, lineage và khả năng liên kết

Một trường Restricted có thể đi qua các bước:

~~~mermaid
flowchart LR
    A[(Customer DB)] --> B[Order Service]
    B --> C[Shipping API]
    B --> D[OrderCreated Event]
    D --> E[Analytics Warehouse]
    B --> F[Debug Log]
    A --> G[Test Snapshot]
~~~

Ở mỗi bước, kiểm tra loại biến đổi và ý nghĩa của nhãn.

| Phép biến đổi | Nguyên tắc đánh giá |
| --- | --- |
| Sao chép nguyên trường | Không tự hạ nhãn nguồn; kiểm tra người nhận và quyền |
| Đổi tên field | Tên mới không thay đổi bản chất dữ liệu |
| Join nhiều nguồn | Có thể tăng độ nhạy cảm do khả năng liên kết |
| Hash | Có thể bị dò hoặc liên kết tùy miền dữ liệu và thiết kế |
| Tokenization | Bảng ánh xạ và token vẫn phải được kiểm soát |
| Masking hiển thị | Không xóa raw data trong API/DB/log |
| OCR từ ảnh | Text là bản sao nội dung, có thể dễ tìm kiếm và lộ hơn |
| Redaction thật sự | Chỉ hạ nhãn bản phát hành sau khi kiểm chứng pixel/layer/metadata |
| Aggregate | Đánh giá nhóm nhỏ, khả năng suy luận trước khi hạ mức |
| Xóa field khỏi payload | Xác minh field không còn ở **đúng payload**; các bản sao khác vẫn cần kiểm tra |

Một kết quả **verified = true/false** vẫn có thể tiết lộ trạng thái sức khỏe hoặc định danh nếu gắn với hồ sơ người dùng. Không tự xem nó là Public. Dữ liệu sau phép biến đổi phải được gắn nhãn theo **nội dung, ngữ cảnh, khả năng tái nhận diện và chính sách đã duyệt**.

### 10.1. Khi dữ liệu có thể được hạ nhãn

Cần có tài sản dẫn xuất được định danh riêng, phép biến đổi được mô tả, dữ liệu nguồn có chủ sở hữu, đánh giá rủi ro liên kết, nơi bản gốc vẫn tồn tại và quyết định hạ nhãn được lưu. Đây không phải việc đổi một string trong catalog mà thiếu kiểm chứng đầu ra.

## 11. Quy trình phát hiện conflict

Một pipeline đối soát nên lấy thông tin từ catalog đã duyệt, schema/contract, scanner, runtime audit, policy registry và lineage.

~~~mermaid
flowchart TD
    A[Catalog và policy đã duyệt] --> C[Chuẩn hóa định danh, scope, taxonomy]
    B[Scanner, schema, lineage, runtime] --> C
    C --> D{Cùng dimension và semantic scope?}
    D -->|Không| E[Giữ nhãn riêng hoặc sửa mapping]
    D -->|Có| F{Có mâu thuẫn thực?}
    F -->|Không| G[Đánh dấu phù hợp, lưu bằng chứng]
    F -->|Có| H[Tạo conflict với provenance]
    H --> I[Bảo vệ tạm theo rủi ro]
    I --> J[Owner và chuyên trách review]
    J --> K{Quyết định}
    K -->|Metadata sai| L[Sửa nhãn / taxonomy mapping]
    K -->|Runtime sai| M[Sửa API, log, export, retention]
    K -->|Chưa đủ| N[Thu thập bằng chứng bổ sung]
    N --> J
    L --> O[Re-scan và kiểm thử]
    M --> O
    O --> G
~~~

Quy trình này gồm **đối soát và khắc phục**, không chỉ ưu tiên một nhãn. Nguồn scanner thất bại hoặc chưa hỗ trợ loại tài sản cần được ghi là **COVERAGE_GAP**, không kết luận dữ liệu vắng mặt hoặc an toàn.

## 12. Mẫu hồ sơ xung đột có thể kiểm toán

~~~yaml
finding_id: LABEL-DEMO-021
asset_id: prod/commerce/orders/recipient_phone
asset_version: schema-v5
dimension: classification
taxonomy_ref: company-classification-v2
conflict_type: CLASSIFICATION_DOWNGRADE
assertions:
  - value: restricted
    source: approved_catalog
    evidence_ref: CAT-DEMO-100
    review_state: confirmed
  - value: internal
    source: sync_job
    evidence_ref: SYNC-DEMO-017
    review_state: proposed
effective_protection: restricted
resolution_state: awaiting_owner_review
assigned_owner: order_data_owner
runtime_verification_required: true
evidence_data_policy: metadata_only
~~~

Ví dụ không lưu số điện thoại thật. Nếu cần mẫu nội dung để xác nhận, người được phép truy cập qua nguồn được bảo vệ và chỉ ghi kết luận/tài liệu tham chiếu. Một finding cần đủ dữ liệu để trả lời **ai đã đưa nhãn nào, từ phiên bản nào, khi nào và tại sao**.

### 12.1. Trạng thái finding

~~~text
DETECTED
  -> NORMALIZED
  -> TRIAGED
  -> OWNER_ASSIGNED
  -> UNDER_REVIEW
  -> DECISION_APPROVED
  -> REMEDIATED
  -> REVERIFIED
  -> CLOSED

Nếu kiểm chứng thất bại: REOPENED
Nếu thiếu chứng cứ: NEEDS_EVIDENCE
~~~

Không nên đóng finding chỉ vì xóa một label thấp khỏi catalog. Nếu log hoặc file test đã chứa dữ liệu, phải xử lý các đường và bản sao liên quan theo policy.

## 13. Quy tắc ưu tiên và kiểm soát tạm

Một chiến lược tốt tách **nhãn được phê duyệt**, **đề xuất nhãn** và **mức bảo vệ hiệu lực**.

| Dimension | Kiểm soát tạm có thể thích hợp | Điều không được tự làm |
| --- | --- | --- |
| Classification có thứ tự | Bảo vệ theo mức nghiêm ngặt hơn trong lúc review | Tự coi kết luận cuối cùng đã được duyệt |
| Category | Giữ nhiều category có bằng chứng, yêu cầu review | Chọn một category chỉ vì tên chữ giống hơn |
| Purpose | Không mở hoạt động mới chưa được đánh giá | Gắn mục đích mới thành hợp lệ chỉ nhờ label |
| Recipient | Giới hạn người nhận mới hoặc yêu cầu duyệt | Union mọi danh sách allowlist |
| Retention | Review từng bản sao, nghĩa vụ và mốc thời gian | Tự chọn thời hạn dài/ ngắn nhất |
| Unknown/unmapped | Ghi trạng thái chưa rõ, hạn chế theo rủi ro | Đưa về Public mặc định |
| Safety-critical workflow | Dùng đường dự phòng và thẩm quyền đã phê duyệt | Chặn không kiểm soát mọi chức năng quan trọng |

Những quy tắc này là **nguyên tắc thiết kế**, không phải tiêu chuẩn pháp lý mặc định. Việc chọn fail-open/fail-closed phải tính tới nguy cơ tiết lộ và tính sẵn sàng cần thiết của chức năng.

### 13.1. Pseudo policy-as-code

~~~yaml
policy_id: label_conflict_resolution
taxonomy_ref: company-classification-v2
identity:
  require_environment: true
  require_asset_version: true
  require_dimension: true
rules:
  classification:
    levels: [public, internal, confidential, restricted]
    on_comparable_conflict:
      interim_protection: most_restrictive
      approved_state: disputed
      route_to: data_owner_and_security
      auto_downgrade: false
  purpose:
    on_unapproved_addition:
      enable_new_processing: false
      route_to: purpose_owner
  recipient:
    on_unapproved_expansion:
      enable_new_export: false
  retention:
    on_conflict:
      action: lifecycle_and_legal_review
      auto_delete: false
      auto_extend: false
  taxonomy_mapping:
    on_unknown_value: mapping_review
  coverage:
    on_scan_failure: record_gap
evidence:
  save_source_assertions: true
  avoid_raw_personal_values: true
~~~

Các giá trị trong pseudo YAML chỉ minh họa, chưa phải cấu hình chạy được. Một engine cần liên kết thật với quyền truy cập, DTO, egress, log và retention. Không nên tin header mục đích do client tự đặt làm thẩm quyền.

## 14. Giả mã reconciliation

~~~text
for asset in verified_inventory_scope:
    assertions = load_label_assertions(asset.id, asset.version)

    for dimension in group_assertions_by_dimension(assertions):
        values = normalize_by_versioned_taxonomy(dimension)

        if values.unmapped:
            create_finding("TAXONOMY_MAPPING_GAP", asset, dimension)
            continue

        if not same_asset_scope_and_time(values):
            preserve_distinct_assertions(values)
            continue

        if compatible_under_policy(values):
            retain_labels_and_provenance(values)
            continue

        finding = create_conflict_with_evidence(asset, dimension, values)

        if dimension == "classification" and ordered(values):
            set_temporary_protection(asset, strictest(values))
        else:
            enforce_approved_interim_controls(asset, dimension)

        assign_review_owner(finding)
        require_runtime_reverification(finding)

# Không tự phê duyệt purpose, legal basis hoặc thời hạn giữ.
# Không tự xóa dữ liệu, mở rộng người nhận hay xóa lịch sử nhãn.
~~~

Triển khai thực tế cần kiểm soát race condition: nhiều scanner có thể ghi đồng thời, nhãn ở schema phiên bản cũ có thể đến muộn. Ghi version, nguồn, thời gian quan sát và idempotency key của finding để tránh lặp và ghi đè nhầm.

## 15. Ví dụ xuyên suốt: hệ thống giao hàng

Giả sử catalog lưu **recipient_phone** với nhãn Confidential hoặc Restricted theo policy và mục đích giao hàng. Dịch vụ tạo bản sao qua event, analytics, log và môi trường test.

| Nơi | Khai báo hoặc kết quả phát hiện | Cách xử lý |
| --- | --- | --- |
| Catalog nguồn | Nhãn đã được owner xác nhận | Giữ làm một nguồn bằng chứng có thẩm quyền |
| Pipeline copy sang warehouse | Đổi thành Public do lấy nhãn cấp bảng | Mở conflict, sửa mapping, ngăn export quá mức |
| OrderCreated event | Đánh nhãn Internal nhưng payload còn điện thoại | Kiểm tra consumer, rút gọn trường không cần |
| Debug logger | Bản log chứa raw phone | Đây là enforcement drift; sửa logger và xử lý log tồn tại |
| Báo cáo vùng | Chỉ cần số đơn theo khu vực | Dùng projection/tổng hợp, đánh giá nhóm nhỏ |
| Staging snapshot | Nhãn test_only dù copy production | Không tự hạ nhãn; dùng dữ liệu giả hoặc quy trình riêng |
| Cache vận chuyển | TTL dài hơn nhu cầu tác vụ | Sửa cache TTL sau khi xác minh mục đích và tác động |
| Bản ghi chứng từ | Có thể có lịch giữ riêng | Không áp TTL cache vào chứng từ bắt buộc |

### 15.1. Hợp đồng event tối thiểu

~~~json
{
  "eventType": "OrderStatusChanged",
  "orderRef": "ORDER-DEMO-032",
  "status": "READY_FOR_DELIVERY",
  "occurredAt": "2026-01-01T09:00:00Z"
}
~~~

Một consumer chỉ cần trạng thái không nên nhận tên, địa chỉ và số liên hệ. Mã đơn có thể liên kết với cá nhân; vẫn phải có quyền, mục đích và retention phù hợp.

### 15.2. Kết luận giải quyết

Giải quyết nhãn thấp do pipeline bằng cách sửa mapping và kiểm thử downstream. Giải quyết log bằng cách chặn raw payload tại nguồn và kiểm tra bản sao. Giải quyết analytics bằng cách giảm tập trường. Giải quyết staging bằng dữ liệu test phù hợp. **Không có một thao tác duy nhất trong catalog thay thế được tất cả.**

## 16. Tình huống ảnh/OCR và dữ liệu dẫn xuất

Một ảnh giấy tờ được phê duyệt Restricted. Hệ thống OCR tạo text, nhưng classifier ghi Public vì không tìm thấy số định danh qua regex. Ảnh có chữ viết tay và vùng nền chứa thông tin nhạy cảm, trong khi giao diện chỉ che chúng bằng lớp CSS.

Các vấn đề:

1. OCR không phát hiện không chứng minh tài liệu không có dữ liệu nhạy cảm; phải tính tới false negative và nội dung phi văn bản.
2. Bản OCR text là một tài sản riêng nhưng có lineage từ ảnh; không tự hạ nhãn nếu chưa xem khả năng suy luận/nhận diện.
3. CSS overlay có thể không loại nội dung khỏi file mà trình duyệt tải về; cần server-side filtering và redaction thực sự đối với bản được chia sẻ.
4. Với PDF nhiều layer/thumbnail/metadata, một ô đen trên trang không đủ chứng minh toàn bộ dữ liệu đã bị loại.
5. Bản kết quả ngắn như **verificationStatus** có thể được đánh giá nhãn riêng, nhưng ảnh và text nguồn vẫn phải có retention và quyền riêng.
6. Xóa ảnh gốc không tự xóa crop, OCR full text, preview, log, DLQ, backup hoặc file test.

Đây vừa là **classification conflict** giữa nguồn và dẫn xuất, vừa có thể là **enforcement drift** ở đường phân phối ảnh. Phải xử lý cả hai.

## 17. Kiểm thử label conflict ở runtime

Một bộ test phải kiểm tra **hành vi hệ thống**, không chỉ kết quả đồng bộ metadata.

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Scanner đề xuất Public cho field Restricted đã duyệt | Không auto downgrade; finding được review |
| Health và Restricted cùng trên một tài sản | Hai nhãn khác chiều cùng tồn tại, không báo conflict giả |
| Hai taxonomy chưa mapping | Finding mapping gap, không tự giả định mức |
| Bảng Internal chứa field Restricted | Field được bảo vệ theo policy, không thừa hưởng mức thấp |
| View được aggregate | Đánh giá liên kết và nhóm nhỏ trước khi hạ mức |
| Thêm consumer event | Kiểm tra mục đích, người nhận và trường cần thiết |
| Hai retention rule mâu thuẫn | Chủ có thẩm quyền xem bản sao, thời hạn, ngoại lệ |
| Scanner không vào được bucket | Coverage gap, không đánh nhãn Public |
| Debug logger chứa raw PII | Báo enforcement drift và sửa nguồn phát |
| Copy production sang staging | Giữ yêu cầu bảo vệ đến khi dữ liệu được xử lý đúng quy trình |
| Policy engine thiếu nhãn | Áp kiểm soát tạm đã duyệt, không mặc định mở rộng quyền |
| Nhãn catalog đã sửa nhưng log cũ còn PII | Không đóng cho đến khi kiểm tra xử lý bản sao |

### 17.1. Given–When–Then

~~~text
Given:
  - recipient_phone đã được owner xác nhận là Confidential
  - sync job đề xuất Public cho bản sao
  - analytics không có mục đích nhận điện thoại
When:
  - reconciliation chạy và producer tạo event mới
Then:
  - lưu hai assertions cùng provenance
  - không hạ effective protection khi chưa review
  - analytics không nhận recipient_phone
  - log và trace không chứa raw phone
  - owner nhận finding để xử lý
  - chỉ đóng sau khi re-scan và runtime test đạt
~~~

Cũng phải thử đường lỗi, timeout, retry, event schema cũ, cache stale và phục hồi backup; các nhánh đó có thể giữ dữ liệu hoặc nhãn sai sau khi đường chính được sửa.

## 18. Metric, review và evidence

| Chỉ số | Điều cần ghi rõ |
| --- | --- |
| Số conflict theo dimension | Classification, category, recipient, purpose, retention, taxonomy |
| Mức rủi ro và tuổi finding | Ưu tiên hạ bảo vệ, mở quyền, dữ liệu nhạy cảm |
| Tỷ lệ finding đã reverify | Không chỉ tính ticket đóng |
| Mapping gap giữa taxonomy | Nguồn và phiên bản nào thiếu ánh xạ |
| Nhãn chưa có owner | Tài sản nào chưa được xác nhận |
| Drift tại API/event/log/export | Runtime sai dù catalog đã khớp |
| Coverage của scanner | Phạm vi quét thành công, không đánh đồng trống với an toàn |
| False positive/negative | Đánh giá trên mẫu được phép và có kiểm soát |
| Conflicts tái diễn | Phát hiện pipeline hoặc quy trình tiếp tục tạo nhãn sai |
| Bản sao quá hạn | Cache, DLQ, test, export và backup cần review |

**Không có finding chưa chắc hệ thống an toàn.** Có thể scanner không quét nội dung ảnh, connector thất bại, hoặc đường export thủ công chưa vào inventory. Khi báo cáo cần có mẫu số, phạm vi, thời điểm, policy version và lỗ hổng quan sát.

Bằng chứng đóng tốt gồm mã finding, assertions ban đầu, quyết định/owner, thay đổi code/config/policy, kết quả test đường thực tế, trạng thái các bản sao và thời điểm xác minh. Không chép dữ liệu cá nhân vào ticket chỉ để chứng minh.

## 19. Những sai lầm cần tránh

**“Lấy nhãn cao nhất là kết thúc.”** Đây có thể là bảo vệ tạm theo taxonomy có thứ tự; chưa giải quyết lý do drift hay purpose/retention.

**“Bản ghi mới nhất thắng.”** Scanner cập nhật sau không đồng nghĩa có quyền phê duyệt cao hơn. Cần provenance và review.

**“Mọi nhãn khác nhau đều mâu thuẫn.”** Loại dữ liệu, classification, mục đích và retention là những chiều khác nhau.

**“Token hoặc hash là dữ liệu công khai.”** Vẫn có thể liên kết, dò ngược hoặc tái nhận diện. Phải đánh giá phép biến đổi.

**“Cấp mọi người nhận xuất hiện trong các policy.”** Union allowlist có thể mở rộng quyền ngoài phê duyệt.

**“Retention dài hơn luôn tốt.”** Giữ thừa có rủi ro; xóa quá sớm cũng có thể trái nghĩa vụ hợp lệ.

**“Sửa nhãn là sửa xong sự cố.”** API/log/file test có thể vẫn chứa dữ liệu thô. Cần kiểm chứng và xử lý bản sao.

**“Không scan thấy tức không tồn tại.”** Độ bao phủ, quyền và sai số của công cụ phải được ghi rõ.

## 20. Bài tập tình huống có hướng giải

Một nền tảng đặt lịch chăm sóc có các trường **patientRef, appointmentTime, serviceName, observationValue, freeTextNote** và ảnh giấy tờ. Catalog gắn Restricted cho quan sát, ghi chú và ảnh, nhưng:

- Warehouse gắn Internal cho **observationValue** vì cột được đặt tên **metric**.
- Notification service nhận nguyên đối tượng lịch, kèm ghi chú sức khỏe.
- OCR text được gắn Public do scanner không tìm thấy mẫu số định danh.
- Báo cáo theo chuyên khoa và tháng có nhóm dữ liệu rất nhỏ.
- Cache và chứng từ có retention khác nhau nhưng job xóa dùng chung một trường TTL.
- Staging chứa snapshot production và nhãn **test_only**.
- Error logger ghi cả đối tượng chứa ghi chú.
- Có yêu cầu xóa và một nhóm hồ sơ có nghĩa vụ giữ riêng đã được xác nhận.

### 20.1. Phân tích

| Vấn đề | Loại | Cách xử lý |
| --- | --- | --- |
| Warehouse Internal vs nguồn Restricted | Classification/lineage conflict | Bảo vệ tạm phù hợp, sửa mapping, review field |
| Notification nhận ghi chú | Purpose/recipient mismatch | Dùng DTO lịch và trạng thái tối thiểu |
| OCR text Public | Conflict do phát hiện chưa đủ | Kiểm tra pixel/OCR, giữ nhãn khi chưa đủ chứng cứ |
| Aggregate nhóm nhỏ | Rủi ro tái định danh | Đánh giá nhóm và quyền trước khi hạ nhãn |
| Cache/record chung TTL | Retention conflict | Tách policy và mốc hạn cho mỗi bản sao |
| Staging test_only | Hạ nhãn theo môi trường | Dùng synthetic hoặc quy trình dữ liệu thật được duyệt |
| Raw object trong error log | Enforcement drift | Sửa logging và đánh giá các bản log đã tạo |
| Yêu cầu xóa có ngoại lệ giữ | Lifecycle review | Giữ đúng phần có căn cứ, xử lý các bản sao khác theo policy |

### 20.2. Quy trình nghiệm thu

1. Chuẩn hóa asset ID và lineage giữa nguồn, warehouse, OCR, log, test và backup.
2. Phân biệt dimension và tập assertions; không nhập category/sensitivity/purpose thành một nhãn.
3. Đánh giá tác động, chọn biện pháp tạm cho đường xuất mới và chỉ định owner.
4. Xác minh nguồn policy, mục đích, quyền nhận và retention của từng loại bản sao.
5. Sửa mapping, serializer, logger, rule OCR, data test và job vòng đời.
6. Re-scan và chạy test trên API/event/log/export/backup/test bằng dữ liệu giả; ghi phạm vi chưa kiểm tra.
7. Chỉ đóng finding khi approved label và thực thi runtime nhất quán, evidence được lưu phù hợp.

### Câu hỏi tự kiểm tra

1. Khi nào hai nhãn khác nhau không tạo xung đột?
2. Tại sao mức bảo vệ tạm nghiêm ngặt không phải quyết định nhãn cuối?
3. Vì sao không dùng số ngày dài nhất để giải retention conflict?
4. Nhãn cấp bảng và cấp cột có thể xung đột ra sao?
5. Scanner OCR không phát hiện PII có đủ chứng minh ảnh Public không?
6. Một consumer mới có thể tạo vấn đề dù event schema không đổi như thế nào?
7. Tại sao source owner và scanner đều cần evidence?
8. Sự khác nhau giữa label conflict và enforcement drift ở log?
9. Khi nào aggregate vẫn có thể tiết lộ dữ liệu cá nhân?
10. Cần kiểm tra những gì trước khi đóng finding?

## 21. Tổng kết

**Label conflict** là sự bất đồng cần giải thích giữa những assertions metadata trên **cùng tài sản, cùng chiều và ngữ cảnh so sánh phù hợp**. Giải quyết tốt không phải chỉ chọn một chuỗi nhãn: phải giữ nguồn gốc, taxonomy, phiên bản, thời điểm, chủ trách nhiệm và ảnh hưởng trên các luồng dữ liệu.

Quy trình đáng tin cậy là **phát hiện → chuẩn hóa → phân loại xung đột → bảo vệ tạm → owner review → sửa metadata hoặc hệ thống → kiểm chứng runtime → đóng bằng chứng**. Với classification có thứ tự, mức nghiêm ngặt hơn có thể bảo vệ tạm; với purpose, recipient và retention, không tự mở quyền hay chọn thời hạn. Mục tiêu cuối cùng là **dữ liệu thật được thu thập, sử dụng, chia sẻ và lưu đúng mục đích với mức bảo vệ được chứng minh**, kể cả ở log, backup, event, export và môi trường kiểm thử.

