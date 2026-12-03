# Purpose limitation — Giới hạn mục đích xử lý dữ liệu

## 1. Mục tiêu học tập và bối cảnh

Sau bài học, người học có thể:

- Giải thích nguyên tắc **purpose limitation** trong Privacy by Design và phân biệt nó với data minimization, giới hạn thời gian lưu trữ và kiểm soát truy cập.
- Biến một mục đích nghiệp vụ thành **quy tắc xử lý dữ liệu cụ thể**, đủ rõ để thiết kế API, dịch vụ, luồng sự kiện, kho dữ liệu và chính sách truy cập.
- Nhận diện việc **đổi mục đích sử dụng dữ liệu** khi dữ liệu đi qua trust boundary, được chia sẻ cho đối tác hoặc được tái sử dụng để phân tích, quảng cáo, huấn luyện mô hình.
- Thiết kế kiểm soát theo nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và fail securely**; xác minh hệ thống thực sự từ chối xử lý ngoài mục đích đã cho phép.
- Xây dựng kiểm thử, bằng chứng audit và quy trình xem xét mục đích thứ cấp trước khi triển khai.

**Phạm vi module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` hướng đến việc vận dụng các nguyên tắc thiết kế an toàn, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc. Trong chương **Privacy by design**, giới hạn mục đích là cầu nối giữa cam kết với người có dữ liệu và cơ chế kỹ thuật bảo đảm dữ liệu chỉ được xử lý cho những mục đích được phép.

Một hệ thống có thể mã hóa dữ liệu rất tốt nhưng vẫn xâm phạm quyền riêng tư nếu tự ý dùng dữ liệu đó cho mục đích mới. Bảo mật ngăn truy cập trái phép; **purpose limitation** còn yêu cầu kiểm soát cả **việc sử dụng của người hoặc dịch vụ vốn đã được cấp quyền truy cập**.

## 2. Nguyên tắc purpose limitation là gì?

**Giới hạn mục đích** yêu cầu tổ chức xác định các mục đích xử lý dữ liệu cá nhân **cụ thể, minh bạch, hợp pháp** trước hoặc tại thời điểm thu thập và tránh dùng dữ liệu đó về sau theo cách không tương thích với những mục đích đã xác định, trừ khi có căn cứ và điều kiện áp dụng phù hợp theo pháp luật liên quan.

Nói cách khác, câu hỏi không dừng ở “Hệ thống có được đọc trường này không?” mà còn là:

> **“Hệ thống được đọc trường này để thực hiện mục đích nào, trong bối cảnh nào, dựa trên căn cứ nào và bằng chứng nào?”**

Ví dụ: một ứng dụng giao hàng thu thập địa chỉ để đưa đơn hàng đến đúng người nhận. Việc dùng cùng địa chỉ đó để xây dựng hồ sơ quảng cáo theo khu dân cư là **mục đích xử lý khác**, cần được xác định, đánh giá và đáp ứng điều kiện riêng. Việc ứng dụng “đã có dữ liệu trong database” hoặc “người vận hành có quyền đọc” không phải là lý do đủ để tự động sử dụng cho mục đích mới.

**Lưu ý về pháp lý:** Ngôn ngữ của nguyên tắc xuất hiện trong nhiều khuôn khổ bảo vệ dữ liệu; quy định cụ thể về căn cứ xử lý, thông báo, đồng ý, xử lý tiếp cho mục đích khác và ngoại lệ sẽ phụ thuộc pháp luật áp dụng, vai trò các bên và loại dữ liệu. Phần dưới mô tả mẫu kiến trúc kiểm soát, không mặc định rằng mọi hoạt động đều cần sự đồng ý hoặc mọi mục đích thứ cấp đều bị cấm tuyệt đối.

### 2.1. “Cụ thể” đến mức nào?

Một mục đích đủ rõ phải mô tả **kết quả nghiệp vụ**, **nhóm dữ liệu cần dùng**, **người/chủ thể xử lý** và **phạm vi sử dụng**. Mục đích mơ hồ như “cải thiện dịch vụ”, “phục vụ hoạt động kinh doanh” hoặc “đảm bảo trải nghiệm tốt nhất” thường không đủ để lập chính sách có thể kiểm thử.

| Mô tả mơ hồ | Mô tả có thể triển khai | Dữ liệu và ranh giới ban đầu |
| --- | --- | --- |
| “Xử lý đơn hàng” | Xác nhận, đóng gói và giao đơn hàng người dùng đã đặt | ID đơn, địa chỉ giao, thông tin liên hệ cần thiết; chỉ đội fulfillment/đối tác giao hàng được phép |
| “Bảo vệ hệ thống” | Phát hiện đăng nhập bất thường và ngăn chiếm tài khoản | Sự kiện đăng nhập, thời điểm, tín hiệu thiết bị với thời hạn và quyền đọc giới hạn |
| “Phân tích kinh doanh” | Tính tỉ lệ hoàn tất đơn hàng theo tuần từ dữ liệu đã giảm định danh | Sự kiện trạng thái đơn; chỉ analyst/service được phân quyền theo chính sách |
| “Liên hệ khách hàng” | Gửi hóa đơn và cập nhật giao hàng của đơn hiện tại | Email/số điện thoại phục vụ giao dịch, không tự động cho phép gửi quảng cáo |
| “Cá nhân hóa” | Xếp hạng danh mục theo tương tác trong ứng dụng, khi điều kiện xử lý đã đáp ứng | Dữ liệu hành vi được giới hạn, chính sách sử dụng và lựa chọn của người dùng |

Một mục đích được mô tả rõ **không tự động hợp pháp**. Cần tách bước định nghĩa mục đích ra khỏi bước xác minh **căn cứ xử lý** và các yêu cầu khác. Ví dụ, một mục đích tiếp thị rất cụ thể vẫn cần đáp ứng quy định và lựa chọn của người dùng tại khu vực áp dụng.

### 2.2. Phân biệt các nguyên tắc liên quan

| Nguyên tắc | Câu hỏi chính | Ví dụ với địa chỉ giao hàng |
| --- | --- | --- |
| **Purpose limitation** | Được xử lý để làm gì? | Dùng địa chỉ để giao đơn đã đặt; đánh giá riêng trước khi dùng để nhắm quảng cáo |
| **Data minimization** | Cần bao nhiêu dữ liệu cho mục đích đó? | Chỉ yêu cầu trường địa chỉ cần để giao, không bắt nhập tọa độ chính xác khi không cần |
| **Storage limitation** | Giữ dữ liệu trong bao lâu? | Hết thời hạn theo lịch lưu giữ, xóa hoặc xử lý theo nghĩa vụ lưu trữ áp dụng |
| **Access control** | Ai được thao tác trên dữ liệu? | Shipper chỉ xem phần địa chỉ phục vụ đơn được phân công |
| **Transparency** | Người có dữ liệu được thông báo điều gì? | Giải thích địa chỉ được dùng để giao hàng và chia sẻ với đơn vị vận chuyển nào |
| **Security** | Dữ liệu được bảo vệ ra sao? | TLS, mã hóa lưu trữ, audit và phân quyền |

Các nguyên tắc **bổ trợ nhưng không thay thế nhau**. Mã hóa và RBAC có thể ngăn người lạ lấy địa chỉ; chúng không ngăn một dịch vụ marketing có quyền truy cập hợp lệ dùng địa chỉ trái mục đích nếu thiếu chính sách ở tầng nghiệp vụ.

## 3. Xác định mục đích ngay khi thiết kế

Mỗi nhóm dữ liệu được thu thập nên gắn với một bản mô tả có thể quản lý thay đổi, thường gọi là **purpose registry** hoặc sổ đăng ký mục đích. Đây là **mô hình thiết kế gợi ý**, không phải tên chuẩn bắt buộc của một công nghệ.

Một bản ghi mục đích nên trả lời:

1. **Purpose ID và phiên bản:** mã ổn định, ví dụ `ORDER_FULFILLMENT_V1`; tên hiển thị dễ hiểu cho người và hệ thống.
2. **Mục tiêu và phạm vi:** công việc được phép thực hiện, hoạt động nào không thuộc phạm vi; các endpoint, job và xử lý nền liên quan.
3. **Chủ thể và dữ liệu:** danh mục dữ liệu, mức độ nhạy cảm, chủ sở hữu, nguồn thu thập, nhóm chủ thể dữ liệu và giới hạn theo tenant/khu vực.
4. **Căn cứ và điều kiện xử lý:** căn cứ được bộ phận phụ trách xác minh, lựa chọn/đồng ý nếu cần, ràng buộc với hợp đồng/chính sách/thông báo hiện hành.
5. **Bên nhận và thời hạn:** dịch vụ nội bộ, bên xử lý thứ ba, quốc gia/khu vực nếu có, thời gian lưu và cách xóa.
6. **Chính sách thực thi:** những actor/service nào được đọc, ghi, xuất, tổng hợp; yêu cầu kiểm tra tại thời điểm xử lý.
7. **Chủ sở hữu và bằng chứng:** owner chịu trách nhiệm, bản đánh giá rủi ro, ngày xét duyệt và điểm liên hệ khi cần thay đổi mục đích.

Ví dụ một registry ở dạng YAML **minh họa kiến trúc**, không phải file cấu hình dùng trực tiếp:

```yaml
purpose_id: ORDER_FULFILLMENT_V1
title: Giao đơn hàng đã xác nhận
description: Dùng dữ liệu cần thiết để chuẩn bị và giao đơn người dùng đã đặt
data_categories:
  - recipient_name
  - shipping_address
  - order_reference
allowed_operations:
  - fetch_for_assigned_order
  - dispatch_to_approved_carrier
service_owners:
  - fulfillment-service
allowed_recipients:
  - approved-shipping-provider
retention_rule_id: order-shipping-retention
processing_conditions_ref: order-processing-policy-v3
privacy_notice_ref: customer-order-notice-v4
policy_version: 1
status: approved
```

Registry thể hiện **chính sách có chủ đích**, chưa phải bằng chứng tự thân rằng xử lý hợp pháp. Những trường như `processing_conditions_ref` và `retention_rule_id` phải trỏ tới chính sách thực và được thực thi bởi các dịch vụ.

## 4. Mục đích phải đi cùng vòng đời dữ liệu

Một phép kiểm tra chỉ ở lúc thu thập là chưa đủ. Dữ liệu thường qua API, message broker, cache, data lake, backup, dashboard, hệ thống AI và đối tác. Mỗi bước có thể trở thành nơi **mục đích sử dụng bị mở rộng âm thầm**.

```mermaid
flowchart TD
  U["Người dùng / nguồn dữ liệu"] --> N["Thông báo và lựa chọn phù hợp"]
  N --> I["Thu thập qua API"]
  I --> C{"Mục đích, căn cứ và dữ liệu cần thiết hợp lệ?"}
  C -->|Không| D["Từ chối hoặc giảm dữ liệu"]
  C -->|Có| P["Gắn metadata nguồn gốc và chính sách"]
  P --> S["Lưu trữ có phân quyền và hạn lưu"]
  S --> A{"Tác vụ xử lý có mục đích được phép?"}
  A -->|Có| W["Xử lý đúng phạm vi"]
  A -->|Không| R["Chặn; ghi nhận sự kiện chính sách"]
  W --> E{"Chia sẻ hay xử lý tiếp?"}
  E -->|Có| V["Đánh giá mục đích, căn cứ, bên nhận, phạm vi"]
  V --> A
  E -->|Không| K["Giữ theo hạn lưu; xóa/hạn chế theo chính sách"]
  R --> K
```

### 4.1. Thu thập: khai báo mục đích trước khi lấy dữ liệu

Tại form và API, hãy diễn đạt đúng mục đích và không yêu cầu thêm trường dữ liệu “để dùng sau”. Ví dụ, địa chỉ giao hàng được nhập để xử lý đơn, không mặc định dùng cho quảng cáo. Nếu có nhiều mục đích riêng biệt, thiết kế lựa chọn và trạng thái phù hợp với điều kiện pháp lý tương ứng; không gộp tùy tiện các mục đích độc lập thành một nút bắt buộc.

Phía server kiểm tra dữ liệu cần thiết. Việc frontend không hiển thị một trường không đủ bảo vệ: client có thể gửi thêm trường trong request. API nên dùng schema validation, danh sách trường được phép, kiểm tra kích thước và giới hạn từng loại dữ liệu.

### 4.2. Lưu trữ: giữ dấu vết nguồn và điều kiện xử lý

Dữ liệu nên có liên kết từ bản ghi đến nguồn thu thập và **mục đích đã xác định**, trực tiếp trên bản ghi hoặc qua metadata/lineage có thể truy vấn đáng tin. Ví dụ:

```json
{
  "record_id": "ship_7e91",
  "subject_ref": "customer_2ab4",
  "data_category": "shipping_address",
  "collected_for": ["ORDER_FULFILLMENT_V1"],
  "source_event_ref": "order_confirmed_8391",
  "collected_at": "2026-12-03T03:05:00Z",
  "policy_version": 1,
  "retention_rule_ref": "order-shipping-retention"
}
```

Đây là mô hình minh họa. Metadata cũng có thể nhạy cảm, vì vậy phải giới hạn quyền truy cập và tránh đưa thông tin định danh thật vào log hoặc trace. **Không tin các giá trị `collected_for` do client tự khai báo:** chỉ service thu thập đã được xác thực mới gán chúng theo registry và sự kiện thu thập thực tế.

### 4.3. Sử dụng nội bộ: xác minh cả vai trò và mục đích

RBAC trả lời “service có quyền đọc bảng này không”; **purpose-aware access** còn kiểm tra “tác vụ này có mục đích được cho phép trên nhóm dữ liệu này không”. Ví dụ `analytics-service` có thể được phép xem số lượng đơn hoàn tất theo ngày, nhưng không vì thế được phép đọc toàn bộ địa chỉ giao hàng để phân loại khách hàng.

Chính sách phải dựa trên **danh tính workload, thao tác, tài nguyên, tenant, căn cứ xử lý và trạng thái lựa chọn của người dùng khi có liên quan**, thay vì chỉ nhận một tham số `purpose=MARKETING` từ request rồi tin ngay.

### 4.4. Chia sẻ, xuất dữ liệu và xử lý tiếp

Trước khi chuyển dữ liệu sang một bên khác, cần xác định người nhận là ai, mục đích và vai trò của họ, tập dữ liệu tối thiểu, thỏa thuận và biện pháp bảo vệ áp dụng. Nếu đơn vị giao hàng chỉ cần tên người nhận và địa chỉ cho đơn được giao thì không được gửi thêm lịch sử mua hàng hoặc toàn bộ hồ sơ người dùng.

Đối với analytics, huấn luyện mô hình hoặc tích hợp mới, phải **đánh giá mục đích thứ cấp** trước khi mở đường truy cập. Việc pseudonymize (thay định danh bằng mã) giúp giảm nguy cơ nhận diện, nhưng không tự động biến dữ liệu thành vô danh hoặc cho phép dùng lại cho bất kỳ mục đích nào.

### 4.5. Hạn chế, xóa và thay đổi điều kiện

Khi mục đích đã hoàn tất, dữ liệu hết hạn lưu hoặc một điều kiện xử lý không còn đáp ứng, hệ thống phải thực thi chính sách tương ứng: dừng xử lý, hạn chế quyền truy cập, xóa, hoặc giữ lại trong phạm vi một nghĩa vụ pháp lý khác nếu có. Việc rút lại đồng ý, khi áp dụng, thường đòi chấm dứt các xử lý dựa trên sự đồng ý đó trong tương lai; **không mặc định mọi bản ghi đều phải xóa ngay nếu có căn cứ giữ lại độc lập hợp lệ**.

Cần có quy trình cập nhật derived data, cache, index, queue và bản xuất cho bên thứ ba theo chính sách. Backup cần lịch quản lý riêng và cơ chế ngăn việc phục hồi làm sống lại một xử lý đã phải chấm dứt.

## 5. Mô hình trust boundary cho mục đích xử lý

Xem một nền tảng bán hàng gồm các thành phần:

```mermaid
flowchart LR
  B["Ứng dụng khách hàng"] --> G["API / Identity Gateway"]
  subgraph T["Miền dịch vụ giao dịch"]
    G --> O["Order Service"]
    O --> F["Fulfillment Service"]
    O --> DB[("Kho đơn hàng")]
    F --> DB
  end
  F -->|Chỉ dữ liệu giao đơn| SH["Đối tác giao hàng"]
  DB -->|Dữ liệu đã qua kiểm soát| ETL["Data Pipeline"]
  ETL --> AN["Analytics Workspace"]
  ETL -.-> M["Marketing / ML"]
  M --> PC{"Cổng đánh giá mục đích mới"}
```

Các trust boundary cần xét:

| Ranh giới | Dữ liệu nào có thể bị lạm dụng? | Quyết định thiết kế |
| --- | --- | --- |
| Client → API | Người dùng/SDK gửi trường dư, tự đặt `purpose_id` hoặc consent flag | Không tin input làm bằng chứng căn cứ xử lý; xác minh theo phiên và bản ghi nguồn |
| Order → Fulfillment | Từ toàn bộ hồ sơ khách hàng sang luồng giao đơn | Dùng DTO chỉ chứa thuộc tính phục vụ đơn; kiểm tra mục đích và order assignment |
| Fulfillment → đối tác | Dữ liệu ra khỏi miền kiểm soát của tổ chức | Hợp đồng mục đích, hạn lưu, dữ liệu tối thiểu, bảo vệ đường truyền và cơ chế đánh giá bên nhận |
| Transaction DB → Analytics | Dữ liệu giao dịch sang không gian báo cáo | Kiểm soát lineage, purpose, phân tách danh tính, giảm định danh và quyền truy cập |
| Analytics → Marketing/ML | Dữ liệu có thể được tái sử dụng không tương thích | Cổng duyệt mục đích thứ cấp và chính sách dữ liệu mới trước khi xử lý |
| Pipeline → log/telemetry | Thuộc tính cá nhân có thể vô tình xuất hiện trong trace/log | Masking tại nguồn, allowlist thuộc tính, hạn chế retention và quyền truy vấn |

Không có ranh giới nào chỉ vì cùng một VPC hoặc cùng một tài khoản cloud mà nghiễm nhiên đáng tin. Dịch vụ xử lý chung dữ liệu của nhiều tenant, môi trường phát triển, nhà cung cấp và người quản trị phân tích là các phạm vi quyền khác nhau.

## 6. Thiết kế chính sách thực thi mục đích

Mục tiêu là **cho phép một hoạt động xử lý khi tất cả điều kiện cần đều được đáp ứng**, và từ chối hoặc giảm dữ liệu nếu thiếu bằng chứng. Đây là cách áp dụng **fail securely** và **least privilege** vào privacy.

### 6.1. Những thông tin chính sách cần kiểm tra

| Thuộc tính | Nguồn tin cậy | Kiểm soát |
| --- | --- | --- |
| `actor` và `workload_id` | Identity provider, service mesh, token được xác thực | Định danh service/user chịu trách nhiệm xử lý |
| `operation` | Endpoint/job đã đăng ký, không chỉ payload | Phân biệt đọc, xuất, chia sẻ, tổng hợp, huấn luyện |
| `requested_purpose` | Mapping tác vụ → purpose registry đã phê duyệt | Chặn việc tự điền purpose tùy ý để vượt policy |
| `data_category` và `collected_for` | Metadata server gắn tại thời điểm thu thập | Đối chiếu mục đích ban đầu và mục đích mới |
| `tenant` và `subject_ref` | Session được xác minh và ownership trong hệ thống | Ngăn truy cập dữ liệu chéo tenant/người |
| `processing_conditions` | Hệ thống chính sách/consent/contract áp dụng | Kiểm tra căn cứ và lựa chọn có hiệu lực tại thời điểm xử lý |
| `retention_state` | Dịch vụ lưu giữ và lifecycle | Không tái kích hoạt bản ghi đã hết hạn/hạn chế |
| `recipient` | Registry nhà cung cấp và hợp đồng | Chỉ chia sẻ cho bên nhận và phạm vi được duyệt |

**Các lớp phải đồng thời có hiệu lực:** service được cấp permission kỹ thuật, policy purpose cho phép, dữ liệu còn được dùng, đối tượng đúng phạm vi và recipient hợp lệ. Không cho phép một header, claim chưa kiểm chứng hoặc cột do người gọi tùy ý ghi quyết định toàn bộ các điều kiện.

### 6.2. Pseudocode ở tầng dịch vụ

Ví dụ sau mô tả **trình tự kiểm soát**, không phải API của framework hay engine chính sách cụ thể:

```python
def can_process(auth_context, operation, record, recipient=None):
    # auth_context được xác thực bởi middleware, không lấy từ raw client body.
    policy = purpose_registry.for_operation(
        auth_context.workload_id, operation
    )

    if policy is None or policy.status != "approved":
        return deny("unapproved_purpose")

    if not iam.allowed(auth_context, operation, record.resource):
        return deny("insufficient_permission")

    if not tenant_policy.in_scope(auth_context, record):
        return deny("cross_tenant")

    if record.is_restricted or retention.expired(record):
        return deny("restricted_or_expired")

    decision = processing_conditions.evaluate(
        purpose=policy.purpose_id,
        source_purposes=record.collected_for,
        subject=record.subject_ref,
        data_category=record.data_category,
        context=auth_context,
    )
    if not decision.allowed:
        return deny("purpose_or_conditions_not_met")

    if recipient is not None and not sharing_registry.allowed(
        policy.purpose_id, recipient, record.data_category
    ):
        return deny("recipient_not_approved")

    return allow(
        fields=policy.allowed_fields_for(operation),
        audit_context=policy.purpose_id,
    )
```

Hàm `processing_conditions.evaluate` là **điểm ra quyết định cần triển khai thật**, có thể bao gồm xem xét tương thích mục đích, căn cứ xử lý, thông báo, lựa chọn của chủ thể dữ liệu và yêu cầu pháp lý khác. Không thể thay hàm đó bằng so sánh chuỗi duy nhất `requested_purpose == collected_for`: một số xử lý tiếp có thể hợp lệ theo điều kiện riêng, còn một lần trùng tên mục đích vẫn có thể trái phạm vi.

Hàm `allow` nên trả về **danh sách trường được phép** thay vì chỉ boolean. Query/data access layer phải dùng danh sách này để giới hạn kết quả; không tin ứng dụng sẽ tự loại bỏ dữ liệu dư sau khi đã tải toàn bộ.

### 6.3. Trạng thái và thay đổi quyền theo mục đích

Hệ thống có thể ghi nhận `approved`, `suspended`, `retired` cho purpose policy; mọi thay đổi cần owner, phê duyệt và lịch sử phiên bản. Khi mục đích bị ngừng, các job nền, export token, báo cáo định kỳ và pipeline sử dụng mục đích đó phải được đánh giá lại. Việc đổi nhãn trên UI không tự động thu hồi quyền của service account.

## 7. Ngăn mục đích thứ cấp không được kiểm soát

**Purpose creep** là việc sử dụng dữ liệu ban đầu vượt dần khỏi mục đích đã xác định mà không có đánh giá, thông báo hoặc điều kiện phù hợp. Nó thường xuất hiện dưới các câu “dữ liệu có sẵn”, “chỉ dùng nội bộ” hoặc “vẫn cùng một khách hàng”.

Các ví dụ cần kiểm tra:

- Dữ liệu định vị chỉ dùng cho giao hàng được dùng để suy đoán địa điểm làm việc nhằm phân khúc quảng cáo.
- Log xác thực dùng để phát hiện chiếm tài khoản được dùng để đo năng suất nhân viên mà không xem xét mục đích và điều kiện khác.
- Dữ liệu chăm sóc khách hàng được đưa vào hệ thống huấn luyện mô hình tổng quát dù người dùng chỉ trao đổi để giải quyết yêu cầu hỗ trợ.
- Dữ liệu một tenant được đưa vào báo cáo benchmark bên ngoài khi có thể suy ra thông tin của tenant đó.

### 7.1. Cổng review cho xử lý tiếp

Khi nhóm sản phẩm đề xuất cách sử dụng mới, quy trình nên có các bước:

1. **Ghi rõ đề xuất:** mục đích mới là gì, khác mục đích ban đầu ở đâu, dữ liệu và bên nhận nào có liên quan.
2. **Đánh giá tương thích và căn cứ:** bộ phận chuyên trách xem xét quy định áp dụng, mối liên hệ giữa hai mục đích, bối cảnh thu thập, kỳ vọng hợp lý, bản chất dữ liệu, hệ quả với cá nhân và các biện pháp bảo vệ.
3. **Tìm phương án ít xâm lấn hơn:** số liệu tổng hợp, dữ liệu vô danh đúng nghĩa, giảm độ chính xác hoặc không cần dữ liệu cá nhân.
4. **Cập nhật thông báo, lựa chọn và hợp đồng** khi có yêu cầu; lưu bằng chứng phiên bản và thời điểm có hiệu lực.
5. **Cập nhật policy, lineage, retention và cơ chế chia sẻ** rồi kiểm thử các request được phép và bị từ chối.
6. **Phê duyệt và theo dõi vận hành:** có owner, thời điểm review lại, chỉ số kiểm soát và kế hoạch dừng xử lý.

Quy trình không nên cấp phép tự động chỉ vì mục đích mới đem lại lợi ích thương mại. Ngược lại, cũng không nên giả định mọi việc xử lý tiếp đều bắt buộc có một consent mới; phải đánh giá đúng điều kiện pháp lý, căn cứ xử lý và tính tương thích trong bối cảnh thực.

### 7.2. Đồng ý, từ chối và rút lại

Trong những trường hợp sử dụng đồng ý làm căn cứ, hệ thống cần quản lý bằng chứng và phạm vi: mục đích nào, thời điểm nào, phiên bản thông báo nào, trạng thái nào. Một thao tác đồng ý nhận thông tin khuyến mãi không được mặc định là đồng ý chia sẻ dữ liệu cho mọi đối tác phân tích.

Thiết kế phải có đường thay đổi lựa chọn hợp lệ, truyền trạng thái đến các dịch vụ xử lý liên quan và chặn các job tiếp theo khi điều kiện không còn hợp lệ. Các dữ liệu đã được xử lý trước đó, nghĩa vụ lưu trữ và quyền xóa/hạn chế xử lý cần được đánh giá theo quy định áp dụng, không dùng một nút “Xóa mọi thứ” thiếu kiểm soát.

## 8. Defense in depth khi dữ liệu đi qua nhiều hệ thống

Một policy engine ở gateway có thể bị bỏ qua bởi batch job đọc database trực tiếp. Vì vậy phải đặt các kiểm soát tại những đường xử lý thật:

| Lớp | Kiểm soát | Lỗi cần ngăn |
| --- | --- | --- |
| Form/API | Mô tả purpose, schema validation, chỉ nhận trường cần thiết | Thu thập thừa dữ liệu “phòng khi cần” |
| Identity/authorization | Workload identity, RBAC/ABAC, scope tenant | Dịch vụ không liên quan truy cập dữ liệu |
| Domain service | Purpose-aware decision, projection theo trường | Dùng dữ liệu đúng quyền nhưng sai mục đích |
| Database/query layer | View có giới hạn, row/column security khi phù hợp, audit truy vấn | Bypass service qua SQL/batch |
| Event broker | Topic ACL, hợp đồng schema, metadata nguồn và mục đích | Consumer mới dùng mọi event cho mục đích chưa duyệt |
| Data platform | Data catalog, lineage, chính sách dataset, giới hạn export | Tái sử dụng trong dashboard/ML ngoài phạm vi |
| Third-party integration | DPA/hợp đồng phù hợp, field allowlist, access scope | Đối tác nhận dữ liệu vượt mục đích giao dịch |
| Observability | Không log PII mặc định, lọc secret, retention, RBAC | Thông tin cá nhân bị dùng/lộ qua debug pipeline |
| Deletion/lifecycle | TTL, delete/restrict propagation, kiểm soát backup restore | Dữ liệu đã hết mục đích tiếp tục sống trong cache/export |

**Thiết kế an toàn mặc định:** nếu service không xác định được mục đích được phê duyệt, trạng thái điều kiện xử lý hoặc quyền của bên nhận, nó phải **từ chối hoạt động xử lý đang được yêu cầu**, hoặc giảm về tập dữ liệu an toàn được phép. Cần tránh lỗi hệ thống policy khiến toàn bộ API mở quyền.

Đồng thời, hệ thống có thể cần phương án dự phòng đối với hoạt động thiết yếu đã được xác định trước. Ví dụ kiểm tra thanh toán không thể chờ vô hạn khi purpose registry tạm mất kết nối; có thể dùng policy snapshot đã ký, còn hạn và giới hạn chặt, với audit và cơ chế thu hồi rõ ràng. Không tự biến lỗi policy server thành quyền “được sử dụng dữ liệu cho mọi mục đích”.

## 9. Threat modeling cho purpose limitation

| Kịch bản rủi ro | Tác nhân và lỗ hổng | Tác động | Kiểm soát/kiểm thử |
| --- | --- | --- | --- |
| Tự gán purpose | Client gửi `purpose=SUPPORT` để truy cập trường nhạy cảm | Vượt phạm vi và kiểm soát lựa chọn | Purpose lấy từ mapping workload–operation server; test request giả mạo |
| Lạm dụng quyền đọc | Analyst có SQL access nhưng export thông tin nhận dạng để tiếp thị | Dùng dữ liệu khác mục đích | Column/row policy, purpose-bound access, truy vết export |
| Consumer mới trên event bus | Dịch vụ ML subscribe topic đơn hàng và hút payload | Mở rộng mục đích âm thầm | Topic ACL, schema registry, onboarding có phê duyệt purpose |
| Data lake không có lineage | Bản sao dữ liệu mất metadata nguồn và điều kiện xử lý | Không kiểm tra được quyền dùng tiếp | Kế thừa metadata/lineage, từ chối ingest khi thiếu policy |
| Nhầm tenant | Job phân tích kết hợp dữ liệu hai tenant sai phạm vi | Lộ chéo tổ chức | Kiểm tra tenant server side ở mọi tầng; test join và export |
| Bên thứ ba giữ và tái sử dụng | Đối tác vận chuyển dùng số điện thoại để quảng cáo | Tác động quyền riêng tư và rủi ro hợp đồng | Hợp đồng, giảm dữ liệu, kiểm soát thời hạn, giám sát và xử lý vi phạm |
| Rút lại lựa chọn không lan truyền | UI báo đã tắt quảng cáo nhưng batch job vẫn chạy | Tiếp tục xử lý khi điều kiện không còn hợp lệ | Event cập nhật có idempotency, trạng thái có thể kiểm chứng và test job nền |
| Log chứa dữ liệu cá nhân | Debug xuất body/profile vào trace vendor | Dữ liệu đi sang mục đích quan sát thiếu kiểm soát | Redact tại nguồn, policy telemetry và rà soát exporter |

**Đánh giá bề mặt tấn công** phải bao quát đường truy cập của admin, notebook, support tool, backup, export CSV và job định kỳ. Người dùng ngoài Internet không phải tác nhân duy nhất có thể gây sai mục đích xử lý.

## 10. Kiểm thử chính sách như kiểm thử quyền truy cập

Test phải chứng minh cả **hành vi cho phép hợp lệ** và **hành vi từ chối an toàn**. Ví dụ:

| Kiểm thử | Đầu vào/tác vụ | Kết quả mong đợi |
| --- | --- | --- |
| Giao đơn hợp lệ | Fulfillment service đọc địa chỉ của đơn được phân công | Chỉ trả các field cần giao và ghi audit theo purpose đúng |
| Marketing đọc địa chỉ | Marketing service xin shipping address với mục đích quảng cáo chưa được duyệt | Từ chối, không trả dữ liệu trong response hoặc log |
| Giả mạo metadata | Client tự gửi `collected_for=["MARKETING"]` | Bỏ hoặc từ chối input điều khiển policy; server quyết định từ registry |
| Chuyển dữ liệu cho đối tác | Adapter gửi đơn sang carrier đã duyệt | Chỉ name/address/reference cần thiết; không kèm lịch sử đơn |
| Đối tác ngoài danh sách | Export sang endpoint/vendor chưa được phê duyệt | Chặn export và ghi sự kiện chính sách tối thiểu |
| Hết thời hạn | Batch đọc bản ghi đã hết hạn theo rule | Từ chối hoặc xử lý theo chính sách lưu giữ hợp lệ; không “hồi sinh” dữ liệu |
| Điều kiện xử lý thay đổi | Rút lại đồng ý nơi có áp dụng, job chưa chạy | Job kiểm tra trạng thái mới, không tiếp tục xử lý dựa trên đồng ý đã rút |
| Purpose registry lỗi | Policy service timeout/mất kết nối | Hoạt động mới bị chặn hoặc chỉ dùng phương án dự phòng được phê duyệt |
| Chéo tenant | Actor tenant A truy vấn data tenant B | Từ chối bất kể cùng purpose ID |
| Đường vòng truy cập | Data analyst truy vấn trực tiếp view hoặc data lake | Không thể truy xuất trường ngoài scope; quyền audit đầy đủ |

Trong automation test, cần kết hợp kiểm tra **response và các side effect**: không có export được phát ra, không có event gửi tới đối tác, không có bản sao được tạo trong cache, không có dữ liệu nhạy cảm xuất hiện ở log. Một HTTP 403 từ gateway chưa đủ nếu job đã ghi dữ liệu ra hệ thống khác trước đó.

### 10.1. Audit hữu ích nhưng vẫn bảo vệ riêng tư

Bản ghi audit có thể gồm: `actor_id`, `workload_id`, `operation`, `purpose_id`, `resource_ref` dạng tối thiểu, thời điểm, policy version và quyết định allow/deny. Cần bảo vệ toàn vẹn, quyền xem và thời hạn lưu audit theo chính sách. Không ghi toàn bộ dữ liệu cá nhân bị truy cập hoặc các bí mật vào audit “để tiện điều tra”.

Các chỉ số gợi ý: tỉ lệ hoạt động bị từ chối do purpose, số pipeline chưa có owner/lineage, tỉ lệ export có recipient approved, độ trễ lan truyền trạng thái xử lý, số policy hết hạn review và số trường hợp dùng dữ liệu ngoài scope được phát hiện. Tỉ lệ deny bằng 0 không chứng minh an toàn; có thể chính sách đang quá rộng.

## 11. Bài thực hành: có thể dùng dữ liệu giao hàng để dự đoán quảng cáo không?

**Bối cảnh:** Nền tảng thương mại điện tử lưu `shipping_address` và `order_status` để giao hàng và xử lý đơn. Nhóm tăng trưởng muốn cung cấp một mô hình phân khúc marketing dựa trên địa chỉ và giá trị đơn trong 12 tháng gần nhất. Pipeline dự kiến sao chép tất cả dữ liệu sang warehouse mới vì “đã thu thập hợp lệ”.

**Câu hỏi:**

1. Mục đích ban đầu và mục đích được đề xuất khác nhau thế nào?
2. Có thể cho marketing đọc dữ liệu vì data engineer có quyền SQL không?
3. Cần làm gì trước khi mở pipeline?
4. Có giải pháp nào ít xâm lấn hơn dữ liệu địa chỉ đầy đủ?
5. Kiểm chứng triển khai thế nào nếu đề xuất được phê duyệt theo các điều kiện phù hợp?

**Phân tích tham khảo:**

1. Dữ liệu địa chỉ ban đầu phục vụ **giao đơn**; dùng để suy đoán phân khúc khách hàng là **xử lý thứ cấp**. Cần đánh giá tương thích với mục đích ban đầu, căn cứ xử lý, kỳ vọng của chủ thể dữ liệu và điều kiện áp dụng.
2. Không. **Quyền kỹ thuật đọc dữ liệu không đồng nghĩa quyền dùng cho mục đích mới**. Phải kiểm tra policy của purpose, role, tenant, nhóm dữ liệu, điều kiện xử lý và bên nhận.
3. Lập bản đề xuất có owner, mục đích đủ cụ thể, bản đánh giá privacy, thông báo/lựa chọn khi cần, chính sách dataset, hạn lưu và kiểm soát export. Chỉ vận hành sau khi đủ điều kiện và được duyệt.
4. Cân nhắc số liệu thống kê theo vùng đủ rộng, dữ liệu tổng hợp không nhận dạng, feature được giảm độ chính xác hoặc một mô hình không cần địa chỉ. Phải đánh giá rủi ro tái nhận diện; pseudonymization một mình không giải quyết mục đích sử dụng.
5. Thử hành vi deny trước phê duyệt; kiểm thử quyền theo tenant, field allowlist, version chính sách, cập nhật lựa chọn của người dùng, lineage và giám sát event/export sau khi bật pipeline.

Nếu không có căn cứ/điều kiện hợp lệ cho mục đích mới, giải pháp đúng là **không thực hiện xử lý được đề xuất**. Việc kinh doanh có thể hưởng lợi không tự thay thế được quy trình đánh giá.

## 12. Checklist review trước khi triển khai

Khi review một kiến trúc xử lý dữ liệu cá nhân, hãy yêu cầu bằng chứng cho các câu hỏi:

- **Mục đích:** Có mô tả cụ thể và owner rõ ràng cho từng luồng xử lý không? Có phân biệt xử lý chính và xử lý tiếp không?
- **Căn cứ và thông báo:** Điều kiện áp dụng đã được đánh giá và thể hiện đúng trong nội dung cung cấp cho chủ thể dữ liệu chưa?
- **Đúng dữ liệu:** Mỗi trường được thu thập có cần thiết cho mục đích không? Có thể giảm độ chính xác hoặc loại bỏ trường không?
- **Nguồn và lineage:** Có xác định được bản ghi đến từ đâu, thu cho mục đích gì, theo chính sách phiên bản nào không?
- **Thực thi:** Hệ thống kiểm tra identity, role, tenant, operation và purpose tại mọi đường đọc, xử lý, batch và export không?
- **Ranh giới tin cậy:** Đối tác, pipeline phân tích, ML và telemetry có hợp đồng dữ liệu, field allowlist và quyền truy cập phù hợp không?
- **Thay đổi:** Có quy trình xem xét mục đích mới, thay đổi lựa chọn của người dùng, cập nhật policy và xử lý dữ liệu đã sao chép không?
- **Thời gian và kết thúc:** Hạn lưu, hạn chế, xóa và xử lý backup đã được quy định và kiểm chứng không?
- **Fail securely:** Thiếu purpose, thiếu bằng chứng điều kiện xử lý hoặc lỗi policy server có bị từ chối đúng cách không?
- **Kiểm chứng:** Có thử đường vòng qua database/event bus, sai tenant, export trái phép và job chạy khi mục đích không còn hiệu lực không?

Đầu ra mong đợi của một buổi review là **bản đồ dữ liệu và mục đích**, danh sách các trust boundary, chính sách xử lý có người chịu trách nhiệm, test trường hợp được phép/bị từ chối và kế hoạch giám sát. Các trường hợp chưa xác minh phải được ghi rõ, không suy đoán là an toàn.

## 13. Ghi nhớ cốt lõi

**Purpose limitation bảo vệ người có dữ liệu khỏi việc dữ liệu bị sử dụng vượt khỏi mục đích xác định và điều kiện cho phép**, kể cả khi người thực hiện có quyền truy cập hệ thống. Vì vậy, privacy by design cần xuất hiện trong thiết kế dữ liệu, phân quyền, API, sự kiện, analytics, hợp đồng đối tác và cả quy trình vận hành.

Những nguyên tắc xuyên suốt là:

- **Mục đích cụ thể và kiểm chứng được:** mô tả xử lý bằng hành động và phạm vi thực tế, không bằng khẩu hiệu mơ hồ.
- **Quyền tối thiểu theo mục đích:** có quyền đọc một bảng không có nghĩa được phép dùng toàn bộ dữ liệu cho mọi sản phẩm.
- **Mặc định an toàn:** thiếu căn cứ, policy hoặc lineage thì không tự nới phạm vi xử lý.
- **Phòng vệ chiều sâu:** kiểm soát tại thời điểm thu thập, trên dịch vụ, query, queue, xuất dữ liệu và lifecycle.
- **Đánh giá trước khi đổi mục đích:** đề xuất mới phải qua review, đáp ứng điều kiện áp dụng và được kiểm thử trước khi dữ liệu chảy qua ranh giới mới.

Khi một yêu cầu xử lý có thể trả lời được **“ai, dùng dữ liệu gì, cho mục đích nào, dựa trên điều kiện nào, đi đến đâu và dừng khi nào”**, nhóm thiết kế mới có đủ thông tin để xây dựng một hệ thống bảo vệ riêng tư có thể kiểm tra trong thực tế.
