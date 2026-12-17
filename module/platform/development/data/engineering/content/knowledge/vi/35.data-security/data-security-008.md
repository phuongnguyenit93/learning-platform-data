# Ghi audit log và theo dõi truy cập dữ liệu

## 1. Tại sao cần audit log trong nền tảng dữ liệu?

Trong một nền tảng **Data Engineering**, dữ liệu thường đi từ hệ thống nguồn qua các bước ingestion, xử lý theo lô (batch) hoặc thời gian thực (streaming), lưu ở warehouse/lakehouse rồi phục vụ dashboard, notebook và ứng dụng. Nhóm kỹ thuật phải trả lời được những câu hỏi như:

- Ai hoặc hệ thống nào đã đọc bảng chứa thông tin khách hàng lúc 10:15?
- Lần truy vấn đó được cấp quyền hay bị từ chối? Quyền nào đã được áp dụng?
- Có bản xuất dữ liệu nào được tạo, gửi đi hoặc tải về không?
- Ai đã thay đổi chính sách truy cập, cấp thêm quyền, tắt masking hoặc sửa cấu hình lưu log?
- Có thể chứng minh log không bị chỉnh sửa, không bị mất sự kiện và được lưu trong thời hạn đã quy định không?

**Audit log** là bản ghi có cấu trúc về hành động có ý nghĩa đối với bảo mật, tuân thủ và điều tra: chủ thể thực hiện, hành động, tài nguyên, thời gian, kết quả và ngữ cảnh cần thiết. **Theo dõi truy cập dữ liệu** là quá trình thu thập, liên kết, kiểm tra và phân tích những bản ghi đó để hiểu ai đã tương tác với tài sản dữ liệu, truy cập có phù hợp với chính sách hay không và có dấu hiệu bất thường nào.

Mục tiêu không chỉ là “ghi lại một dòng log” mà là xây dựng **chuỗi bằng chứng** đáng tin cậy từ danh tính → yêu cầu truy cập → quyết định cấp quyền → thao tác thực tế → lưu vết → phát hiện/cảnh báo → điều tra.

Bài học thuộc chương **Bảo mật dữ liệu** của module `DATA_ENGINEERING`. Các ví dụ liên hệ kho dữ liệu, kiến trúc lakehouse, dbt, Spark, công cụ điều phối và DataOps. Người học sẽ có thể:

1. Xác định nguồn log và ranh giới quan sát của từng lớp trong kiến trúc dữ liệu.
2. Thiết kế schema sự kiện audit đủ để truy vết mà không làm lộ dữ liệu nhạy cảm.
3. Xây pipeline thu nhận, chuẩn hóa, lưu trữ bất biến, truy vấn và giám sát audit log.
4. Liên kết danh tính người dùng qua BI, orchestrator, warehouse/lakehouse và service account.
5. Đặt kiểm soát phát hiện truy cập đáng ngờ, điều tra sự cố và đo chất lượng của chính hệ thống logging.

## 2. Phân biệt audit log với log vận hành và lineage

| Loại thông tin | Trả lời câu hỏi | Ví dụ | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Security/access audit log** | Ai đã yêu cầu và thực hiện hành động gì trên tài nguyên nào, khi nào, kết quả ra sao? | User `analyst_a` truy vấn `mart.sales`; role `finance_reader` được cấp | Nguồn sự kiện có thể không biết chính xác mọi hàng dữ liệu đã đọc |
| **Authentication/authorization log** | Danh tính được xác minh thế nào; chính sách cho phép/từ chối ra sao? | Principal đăng nhập; policy `deny` với `customers.email` | Được phép đọc không đồng nghĩa đã đọc dữ liệu |
| **Query history / access history** | Truy vấn nào chạy, sử dụng tài sản/cột nào, thành công hay thất bại? | Query ID, view/table được tham chiếu, số byte quét | Tùy engine; bảng được tham chiếu không nhất thiết có kết quả trả về |
| **Application/pipeline log** | Job làm gì, chạy có lỗi không? | Spark task retry; Airflow DAG thành công | Job thành công không chứng minh quyền và dữ liệu được truy cập |
| **Data lineage** | Tài sản nào phụ thuộc vào tài sản nào? | `raw.orders` → `silver.orders` → `mart.revenue` | Lineage mô tả phụ thuộc, không phải bằng chứng một user đã đọc |
| **Observability metric** | Hệ thống khỏe và đáp ứng kỳ vọng không? | Freshness, latency, error rate | Metric tổng hợp thường thiếu danh tính và ngữ cảnh điều tra |

**Audit event cần phân biệt “yêu cầu”, “quyết định” và “thực thi”.** Một bản ghi `permission_denied` chứng minh hệ thống từ chối yêu cầu tại điểm thực thi được quan sát; nó không chứng minh dữ liệu đã bị lộ. Ngược lại, `query_succeeded` chỉ chứng minh truy vấn hoàn tất theo semantics của nguồn log; để khẳng định dữ liệu đã được xuất hoặc chuyển ra ngoài cần bằng chứng từ download/export/network/storage phù hợp.

Ví dụ, dbt có thể cung cấp dependency của model và kết quả chạy test, Spark có thể tạo lineage runtime, Airflow cung cấp DAG/run/task, nhưng các nguồn này **không thay thế** audit log ở warehouse, storage và identity provider.

## 3. Xác định phạm vi truy cập phải giám sát

Một sơ đồ dữ liệu điển hình:

```mermaid
flowchart LR
    I["Người dùng / Ứng dụng / BI"] --> G["SSO / IAM / API Gateway"]
    G --> W["Warehouse, query engine, catalog"]
    O["Orchestrator"] --> S["Spark / dbt / ingestion job"]
    S --> W
    S --> L["Lakehouse / Object storage"]
    W --> L
    W --> X["Dashboard / Export / Data share"]
    L --> X
```

Có thể truy cập cùng một dữ liệu qua **nhiều đường**: query SQL qua warehouse, đọc file trực tiếp từ object storage, Spark đọc bảng trong lakehouse, BI truy vấn bằng tài khoản kỹ thuật, export ra file hoặc chia sẻ cho bên ngoài. Nếu chỉ bật audit ở SQL engine, các lần đọc trực tiếp từ object storage có thể nằm ngoài phạm vi quan sát.

Lập **ma trận bề mặt truy cập** trước khi triển khai:

| Lớp | Sự kiện đáng ghi | Nguồn log ưu tiên |
| --- | --- | --- |
| Danh tính/SSO/IAM | Đăng nhập, thất bại đăng nhập, cấp/thu hồi role, token/credential, hành động đặc quyền | Identity provider, IAM audit |
| Warehouse/query engine | Chạy/cancel query, truy cập bảng/view/cột nếu engine hỗ trợ, grant/revoke, tạo external share/export | Audit/query/access history gốc của engine |
| Lakehouse/table catalog | Tạo/sửa/xóa bảng, sửa ACL, đọc metadata, thay đổi chính sách | Engine/table catalog và control-plane log |
| Object storage | Get/Put/Delete object, thay quyền bucket, thay lifecycle, tải dữ liệu trực tiếp | Data-plane event và control-plane event của storage |
| Orchestrator | Trigger DAG, sửa lịch, chạy lại/backfill, thay connection, đổi quyền | Audit/control log của orchestrator |
| Spark/dbt | Job run, dataset input/output, code release, query có thể theo dõi | Engine/execution log kết hợp audit nguồn lưu trữ |
| BI/application | Người dùng cuối mở report, filter, tải xuống, xuất file, chia sẻ | Application audit, BI audit và API gateway |
| Secret/KMS | Đọc secret, đổi key policy, thất bại giải mã, rotate key | Secret manager/KMS audit |
| Hệ thống audit | Sửa cấu hình collector, tắt stream, xóa retention, thay quyền log | Hệ thống cấu hình/giám sát độc lập |

Không phải sản phẩm nào cũng hỗ trợ log đến mức **cột hoặc hàng**. Cần ghi rõ độ phủ thực tế thay vì suy diễn “truy cập bảng” thành “đã xem toàn bộ bản ghi trong bảng”.

### Ba nhóm hành động tối thiểu

1. **Data plane:** `read`, `write`, `delete`, `export`, `download`, `share`.
2. **Control plane:** `grant`, `revoke`, `create`, `alter`, `drop`, `change_policy`, `disable_logging`.
3. **Identity/session:** `login`, `assume_role`, `token_issue`, `authentication_failed`, `impersonation`.

Đối với mỗi nhóm, cần ghi cả **thành công và từ chối/thất bại** khi nền tảng hỗ trợ. Những thay đổi quyền và cấu hình log phải được ưu tiên giám sát vì chúng có thể thay đổi cách mọi sự kiện sau đó được ghi nhận.

## 4. Thiết kế sự kiện audit chuẩn hóa

Hệ thống khác nhau có schema và cách gọi khác nhau. Có thể định nghĩa một **mô hình sự kiện chuẩn nội bộ** để tập trung hóa; schema dưới đây là gợi ý kiến trúc, không phải chuẩn bắt buộc của bất kỳ cloud, warehouse hay sản phẩm SIEM nào.

| Nhóm trường | Trường ví dụ | Vai trò |
| --- | --- | --- |
| Định danh sự kiện | `event_id`, `schema_version`, `source_event_id` | Khử trùng và theo dõi evolution của format |
| Thời gian | `occurred_at`, `collected_at`, `ingested_at` | Tách lúc hành động xảy ra khỏi lúc pipeline ghi nhận |
| Danh tính | `principal_id`, `principal_type`, `effective_role` | Biết user/service account/role thực thi |
| Danh tính được ủy quyền | `on_behalf_of`, `delegation_chain` | Truy vết người dùng thật qua BI hoặc service |
| Hành động | `action`, `operation`, `outcome`, `reason_code` | Mô tả yêu cầu và kết quả thực tế |
| Tài nguyên | `resource_id`, `resource_type`, `environment`, `data_classification` | Ánh xạ về dataset, cột, bucket, topic hoặc policy |
| Ngữ cảnh | `source_system`, `source_region`, `client_app`, `network_context` | Phân tích nơi và cách truy cập |
| Tương quan | `request_id`, `query_id`, `job_run_id`, `trace_id` | Ghép log nhiều lớp trong cùng một luồng |
| Hoạt động dữ liệu | `rows_returned`, `bytes_scanned`, `bytes_exported` | Định lượng khi nguồn đo hỗ trợ, ghi rõ đơn vị |
| Bằng chứng | `policy_id`, `producer_version`, `source_record_ref` | Đối chiếu quyết định và bản ghi gốc |

### Những quy tắc quan trọng

- **Thời gian:** dùng UTC, kèm timezone/offset rõ ràng; hai sự kiện đến trễ không được sắp theo thời điểm ingestion nếu mục tiêu là thứ tự nghiệp vụ.
- **Danh tính:** `principal_id` phải đến từ danh tính đã xác thực tại hệ thống gốc; không lấy trực tiếp từ trường do người gọi tự khai.
- **Tài nguyên:** định danh bao gồm hệ thống, account/cluster, namespace, tên asset và môi trường; cùng tên bảng trong `dev` và `prod` là hai tài sản khác nhau.
- **Outcome:** tách `ALLOWED`, `DENIED`, `SUCCEEDED`, `FAILED`, `UNKNOWN` theo loại sự kiện; đừng xem “allowed” tương đương “succeeded”.
- **Các giá trị đo:** `bytes_scanned` không đồng nghĩa `bytes_exported`; `rows_returned` không đồng nghĩa số hàng nhìn thấy trong UI nếu có paging/cache.
- **Thông tin thiếu:** lưu `null` và metadata về nguồn/độ phủ, không điền giả thông tin. Đặc biệt, không suy ra `on_behalf_of` từ email trong SQL comment.
- **Phiên bản schema audit:** bản ghi cũ phải còn đọc được khi bổ sung trường mới; quản lý compatibility của chính pipeline audit.

### Ví dụ sự kiện JSON (giả lập)

```json
{
  "schema_version": "1.0",
  "event_id": "evt-20270408-000179",
  "source_event_id": "query-4bc9",
  "occurred_at": "2027-04-08T10:15:00Z",
  "collected_at": "2027-04-08T10:15:02Z",
  "source_system": "warehouse-prod",
  "environment": "prod",
  "principal": {
    "principal_id": "svc-bi-reader",
    "principal_type": "service_account",
    "effective_role": "finance_reader",
    "on_behalf_of": "user-142",
    "delegation_verified": true
  },
  "resource": {
    "resource_id": "warehouse.prod.finance.mart_revenue",
    "resource_type": "table",
    "data_classification": "internal"
  },
  "action": "query.read",
  "outcome": "SUCCEEDED",
  "query_id": "query-4bc9",
  "request_id": "req-b875",
  "bytes_scanned": 1048576,
  "bytes_exported": null,
  "policy_id": "finance-reader-policy-v3",
  "client_app": "bi-dashboard",
  "reason_code": null
}
```

Các mã ID, ngày giờ và số byte chỉ để minh họa, không biểu diễn một log có thật. Trường `delegation_verified: true` chỉ được đặt khi hệ thống **xác minh** chuỗi ủy quyền (ví dụ assertion được tin cậy hoặc token có audience/phạm vi phù hợp); không tin giá trị người dùng tự gửi. `bytes_scanned: 1048576` nghĩa là 1 MiB theo đơn vị byte nhị phân, không chứng minh đã tải 1 MiB ra ngoài.

Không đưa SQL nguyên văn vào log chuẩn nếu SQL có thể chứa tên, số điện thoại, token hoặc dữ liệu trong literal. Có thể lưu **query ID, fingerprint truy vấn chuẩn hóa, tham chiếu có phân quyền** đến bản gốc để phục vụ điều tra cần thiết.

## 5. Từ sự kiện nguồn đến nền tảng audit tập trung

Kiến trúc tham khảo:

```mermaid
flowchart TD
    A["IAM / SSO / KMS logs"] --> C["Collectors / Native export"]
    B["Warehouse, BI, storage audit"] --> C
    P["Airflow / Spark / dbt / app audit"] --> C
    C --> D["Validate, redact, normalize"]
    D --> E["Durable queue / event stream"]
    E --> F["Append-only / immutable archive"]
    E --> G["Index truy vấn bảo mật / SIEM"]
    F --> H["Reconciliation, integrity verification"]
    G --> I["Rules, alert, investigation"]
    H --> I
    I --> J["Incident ticket / runbook / audit report"]
    D --> K["Dead-letter + replay có kiểm soát"]
```

**Nguồn sự kiện:** ưu tiên audit log gốc từ control/data plane của hệ lưu trữ và thực thi. Application log có ích để bổ sung ngữ cảnh nhưng không thể thay thế nguồn độc lập ghi nhận quyết định của database hoặc storage.

**Thu thập:** có thể pull qua API theo watermark hoặc nhận push theo stream; phải xử lý mất kết nối, phân trang, rate limit và chênh lệch thời gian. Với các nguồn chỉ xuất log theo lô, đừng cam kết phát hiện trong vài giây.

**Chuẩn hóa:** chuyển mã hành động và trạng thái sang taxonomy chung, kiểm tra schema, thêm metadata về nguồn và loại bỏ trường bí mật theo chính sách. Giữ bản ghi gốc trong vùng lưu trữ có quyền hạn chế nếu cần chứng minh nội dung ban đầu.

**Hàng đợi bền vững:** tách hệ sản xuất khỏi khả năng xử lý của SIEM hoặc kho tìm kiếm. Producer có thể retry mà không làm mất sự kiện; consumer phải idempotent. Đặt cảnh báo khi backlog hoặc dead-letter tăng.

**Kho lưu vết:** lưu bản ghi thô và bản chuẩn hóa theo partition thời gian/môi trường, có chính sách không sửa/xóa trái phép; phân biệt retention của log gốc, log đã redaction và index truy vấn.

**Lớp phát hiện:** dùng rule và điều tra kết hợp nhiều nguồn, giảm false positive bằng baseline, ngữ cảnh job được phê duyệt và phân loại dữ liệu.

### Các kiểu sự cố pipeline phải xử lý

| Sự cố | Nguy cơ | Cách đối phó |
| --- | --- | --- |
| Collector tạm ngừng | Mất hoặc chậm log | Retry, watermark, backfill từ nguồn, cảnh báo chênh lệch |
| Sự kiện đến trùng | Đếm sai hành động, cảnh báo giả | Khử trùng theo `source_system + source_event_id` hoặc khóa tương đương |
| Sự kiện đến muộn/khác thứ tự | Timeline sai | Dùng `occurred_at` và `ingested_at`; công bố cửa sổ trễ |
| Sự kiện không hợp lệ schema | Bỏ sót hành động quan trọng | Dead-letter, metric, sửa mapping, replay |
| Mất danh tính người dùng cuối | Chỉ thấy service account | Thêm audit từ BI/gateway; ánh xạ chuỗi ủy quyền |
| Thiếu data-plane event | Không thấy đọc file trực tiếp | Bật và kiểm chứng audit tại storage hoặc hạn chế đường bypass |
| SIEM không sẵn sàng | Mất khả năng truy vấn tức thời | Archive/queue riêng, retry, cảnh báo; có phương án truy xuất dự phòng |
| Log bị thay/xóa | Mất giá trị bằng chứng | Phân tách quyền, lưu bất biến, kiểm tra integrity và audit cấu hình log |

Sự kiện nhạy cảm không được rơi vào log ứng dụng dưới dạng unstructured debug do vô tình dump toàn bộ request body. Tại nguồn, chuẩn hóa danh sách trường được phép ghi và kiểm soát sample SQL, stack trace, payload lỗi.

## 6. Danh tính xuyên suốt BI, dbt, Spark và orchestrator

Trong kiến trúc dữ liệu, **người khởi phát thao tác không phải lúc nào cũng là tài khoản thực thi**.

Ví dụ:

```text
Người dùng thực (user-142)
    -> đăng nhập BI qua SSO
    -> BI gọi warehouse bằng svc-bi-reader
    -> warehouse chạy query-4bc9 với role finance_reader
    -> query đọc mart_revenue
```

Warehouse có thể chỉ thấy `svc-bi-reader`. Muốn xác định người dùng cuối, cần **liên kết có thể chứng minh** giữa BI request/session và query ID, kèm mapping identity được xác thực. Nếu không có, báo cáo phải thành thật: “tài khoản dịch vụ X đã truy vấn” thay vì khẳng định user Y thực hiện.

Tương tự:

- **Airflow** có thể chạy tác vụ bằng connection/role chung. DAG owner và người bấm trigger cần được ghi nhận riêng với principal truy cập storage.
- **Spark** có thể đọc dữ liệu bằng service principal của cụm, workload identity hoặc delegated identity. User trong notebook không nhất thiết là principal của lời gọi S3/warehouse.
- **dbt** thường truy cập qua credential của job/CD; tên model và commit giúp truy vết job nhưng không chứng minh người nào đã trực tiếp đọc bảng.
- **Streaming** consumer thường chạy lâu dài dưới một service identity. Audit log cần phân biệt `consumer_group`, `job_run_id`, `topic/partition` và hành động quản lý quyền.
- **BI cache** có thể phục vụ nội dung mà không phát sinh query mới tại warehouse; cần log từ lớp BI để biết ai xem/tải dữ liệu.

### Thiết kế chuỗi tương quan

Một chuỗi điều tra lý tưởng:

| Bước | Định danh | Bằng chứng |
| --- | --- | --- |
| Người dùng mở report | `user_id`, `session_id`, `report_id` | BI/SSO audit |
| BI gọi engine | `request_id`, `query_id`, `service_principal` | BI request và query history |
| Engine quyết định quyền | `principal`, `role`, `policy_id`, `resource_id` | Authorization/audit event |
| Engine thực thi | `query_id`, `status`, `bytes_scanned` | Query execution/access log |
| Người dùng export | `export_id`, `target`, `actor` | BI export/download log |

Cần chính sách **tin cậy dữ liệu tương quan**: chỉ dịch vụ được xác thực có quyền gắn `on_behalf_of`; kiểm tra request ID duy nhất, chống spoofing và giới hạn thời gian nối sự kiện. Việc join đơn thuần bằng IP hoặc timestamp chỉ tạo **giả thuyết**, không đủ bằng chứng chắc chắn để quy trách nhiệm cho một cá nhân.

## 7. Theo dõi quyền truy cập: chính sách và thực thi

Trong audit truy cập, cần thu cả hai góc nhìn:

- **Quyền được cấu hình:** ai có role gì, role có quyền trên tài nguyên nào, policy row/column masking ra sao.
- **Truy cập đã xảy ra:** yêu cầu nào được cho phép, thực thi có thành công, có truy xuất/đưa dữ liệu ra ngoài không.

Một user được grant `SELECT` nhưng không bao giờ dùng quyền đó cần được đánh giá theo nguyên tắc **least privilege**. Một user bị từ chối 20 lần có thể là cấu hình sai, credential quá hạn hoặc dấu hiệu dò tài nguyên; phải xem ngữ cảnh trước khi kết luận tấn công.

### Matrix phân quyền minh họa

| Principal/role | `mart_sales` (internal) | `dim_customer` (PII) | Tạo export | Sửa IAM policy |
| --- | --- | --- | --- | --- |
| `analyst_reader` | Đọc | Chỉ view đã masking (nếu cấp) | Không | Không |
| `etl_writer` | Ghi qua job | Đọc cột cần thiết | Theo job được duyệt | Không |
| `security_auditor` | Xem metadata/log | Chỉ truy cập có kiểm soát theo nhiệm vụ | Không mặc định | Không |
| `platform_admin` | Quản trị hạ tầng | Không mặc định có quyền đọc PII | Theo quy trình | Có, nhưng phải audit |
| `break_glass` | Theo phê duyệt khẩn cấp | Chỉ trong phạm vi và thời hạn được phê duyệt | Ghi rõ lý do | Ghi nhận và cảnh báo |

Đây là ma trận học tập, không phải một policy áp dụng sẵn. Với RLS/CLS, masking hoặc dynamic policy, event cần ghi `policy_id`/phiên bản chính sách nếu hệ thống hỗ trợ. Không tự kết luận user nhìn thấy giá trị chưa mask chỉ vì query tham chiếu cột PII.

### Theo dõi thay đổi chính sách

Các hành động nên đặt ưu tiên cao:

1. Cấp role có thể đọc dữ liệu nhạy cảm cho principal mới.
2. Tắt/mở audit logging, đổi nguồn đích log hoặc giảm thời hạn lưu.
3. Tắt masking, thay row filter hoặc đổi principal chạy pipeline.
4. Tạo external stage/share, signed URL, export hoặc chuyển dữ liệu sang bucket khác.
5. Tạo credential/service account, sửa trust policy hoặc thay KMS key policy.

Nên giữ cả **giá trị trước/sau** khi an toàn và có quyền ghi, ai phê duyệt, mã ticket/PR, thời điểm hiệu lực. Không đưa giá trị secret hay token vào log diff.

## 8. Bảo vệ chính audit log

Audit log là dữ liệu bảo mật: chứa danh tính, IP, tên tài nguyên, thời điểm hoạt động, thậm chí có thể lộ nội dung query. Vì vậy, log phải được bảo vệ như một tập dữ liệu nhạy cảm.

### 8.1. Tính toàn vẹn và chống chỉnh sửa

- **Append-only/immutable storage:** dùng cơ chế hạn chế overwrite/delete trong giai đoạn retention khi nền tảng hỗ trợ; cấu hình theo đúng chế độ khóa và thời hạn được phê duyệt.
- **Tách vai trò:** tài khoản tạo dữ liệu hoặc quản trị pipeline không được mặc định có quyền xóa/sửa audit log liên quan đến hành động của mình.
- **Audit trên chính hệ logging:** ghi nhận thay đổi retention, quyền bucket, collector, key và policy; gửi cảnh báo về kênh giám sát độc lập.
- **Kiểm tra integrity:** có thể ký từng lô sự kiện, lưu hash/manifest và kiểm chứng định kỳ; **hash đơn thuần** chỉ giúp phát hiện thay đổi khi giá trị chuẩn được giữ ở nơi đáng tin.
- **Đồng hồ và nguồn:** đồng bộ thời gian, giữ timestamps gốc, nguồn sự kiện và dấu vết ingestion để tái dựng timeline.

Không nên khẳng định dữ liệu đã “chống giả mạo” chỉ vì lưu ở bucket có versioning: quyền xóa, sửa lifecycle hoặc xóa key vẫn có thể phá chuỗi bằng chứng nếu không được kiểm soát.

### 8.2. Quyền đọc và riêng tư

Tách ít nhất các nhóm: collector được **ghi**, dịch vụ phân tích được **đọc index đã lọc**, security investigator được **đọc phần log cần thiết**, và quản trị retention/key theo cơ chế riêng. Chỉ cho phép xem SQL đầy đủ hoặc ngữ cảnh nhạy cảm qua quy trình phân quyền, ghi lý do truy cập và lưu audit lại thao tác đó.

Mã hóa dữ liệu khi truyền và khi lưu; bảo vệ khóa bằng chính sách độc lập. Retention cần dựa trên mức nhạy cảm, nhu cầu điều tra, hợp đồng và quy định áp dụng; không có một số ngày lưu log chung phù hợp mọi tổ chức. Khi có legal hold hoặc yêu cầu điều tra, cần quy trình phê duyệt và kiểm soát riêng.

### 8.3. Quy trình ứng phó khi logging thất bại

Phân biệt hai kiểu sai hỏng:

- **Hệ truy vấn chạy bình thường nhưng log phân tích/SIEM chậm:** có thể dùng durable queue/archive, cảnh báo, replay và thời hạn xử lý.
- **Nguồn bắt buộc phải ghi audit nhưng không còn ghi được:** chính sách bảo mật có thể yêu cầu chặn hoạt động nhạy cảm (**fail closed**), dùng cơ chế ghi cục bộ có bảo đảm hoặc kích hoạt chế độ sự cố. Quyết định phải được thiết kế/kiểm thử trước.

Không mặc định “fail open” cho hoạt động truy cập dữ liệu bị ràng buộc kiểm toán nghiêm ngặt; cũng không tự chặn mọi job chỉ vì dashboard SIEM tạm ngừng nếu sự kiện đã được lưu an toàn ở nguồn.

## 9. Dùng audit log để phát hiện truy cập đáng ngờ

Các luật cảnh báo cần gắn với **ngữ cảnh dữ liệu**, **principal**, **baseline** và độ tin cậy của nguồn log.

| Tín hiệu | Ví dụ quy tắc | Nguy cơ sai lệch | Hướng điều tra |
| --- | --- | --- | --- |
| Nhiều lần bị từ chối | ≥5 sự kiện `DENIED` vào tập PII trong 10 phút | Job deploy thiếu grant | So role, release, principal, tài nguyên |
| Truy cập ngoài giờ thường lệ | User tương tác bảng nhạy cảm ngoài cửa sổ đã thống nhất | Nhân sự trực ca, timezone | So lịch trực, yêu cầu công việc, thiết bị |
| Đọc tài sản hiếm gặp | Principal lần đầu đọc dataset `restricted` | Nhiệm vụ phân tích mới | Kiểm tra approval, role, change ticket |
| Export tăng bất thường | Lượng `bytes_exported` cao hơn baseline đã hiệu chỉnh | Backfill hợp lệ | Phân biệt quét dữ liệu và xuất dữ liệu thực |
| Cấp quyền đặc biệt | Grant role nhạy cảm ngoài quy trình | Khắc phục khẩn cấp được duyệt | Kiểm tra ticket, người phê duyệt, TTL |
| Tắt log/giảm retention | Sửa cấu hình audit hoặc quyền xóa | Bảo trì có phép | Đối chiếu thay đổi IaC và cảnh báo độc lập |
| Service account đổi hành vi | ETL đọc dataset không thuộc luồng đăng ký | Pipeline version mới | So lineage, workload identity, commit |
| Thiếu log đột ngột | Nguồn ngừng gửi sự kiện dù workload vẫn chạy | Lỗi collector hoặc thay policy | Reconcile nguồn, kiểm tra heartbeat và IAM |

**Ngưỡng ≥5 trong 10 phút** chỉ là giá trị minh họa để học cách thiết kế rule; phải tune theo traffic, môi trường và mức độ quan trọng. Nên gom sự kiện theo `principal + resource/domain + khoảng thời gian`, có rate limit để tránh bão cảnh báo, nhưng vẫn lưu dấu vết từng sự kiện.

### Ví dụ SQL giám sát từ bảng chuẩn hóa

Giả sử nền tảng đã chuẩn hóa vào bảng `security.audit_events` với cột `occurred_at` (timestamp UTC), `principal_id`, `resource_id`, `action`, `outcome`, `event_id`. Truy vấn minh họa tìm nhiều lần từ chối với tài nguyên nhạy cảm trong một cửa sổ cố định:

```sql
-- SQL minh họa: thay bảng mapping tài nguyên nhạy cảm theo hệ thực tế.
SELECT
    principal_id,
    resource_id,
    COUNT(DISTINCT event_id) AS denied_attempts
FROM security.audit_events
WHERE occurred_at >= TIMESTAMP '2027-04-08 10:00:00'
  AND occurred_at <  TIMESTAMP '2027-04-08 10:10:00'
  AND action = 'query.read'
  AND outcome = 'DENIED'
  AND resource_id IN (
      'warehouse.prod.crm.customer_private',
      'warehouse.prod.hr.employee_sensitive'
  )
GROUP BY principal_id, resource_id
HAVING COUNT(DISTINCT event_id) >= 5;
```

Cú pháp `TIMESTAMP` và cách định danh bảng cần chỉnh theo engine. Với hệ lưu sự kiện at-least-once, `COUNT(DISTINCT event_id)` giúp loại trùng trong ví dụ; nhưng chỉ đúng khi `event_id` được tạo ổn định ở nguồn hoặc từ khóa dedup tin cậy. Truy vấn trong sản xuất cần xử lý watermark, sự kiện đến muộn và khoảng thời gian trượt; **không dùng toàn bộ log mỗi lần** khi kích thước lớn.

### Chất lượng của rule

Theo dõi tỉ lệ cảnh báo đúng, thời gian phát hiện, thời gian xác nhận owner, thời gian điều tra và mức độ bỏ sót. Kết hợp rule với nhãn dữ liệu từ catalog; một query bất thường vào dataset công khai có thể ưu tiên thấp hơn một thay đổi quyền trên bảng `restricted`, dù lượng query tương đương.

Không dùng audit log làm công cụ giám sát đời sống cá nhân ngoài mục đích bảo mật được công bố. Quy trình đánh giá hành vi nhân sự cần có chính sách riêng, giới hạn quyền và mục đích xử lý rõ ràng.

## 10. Điều tra sự cố: từ cảnh báo đến bằng chứng

Giả sử vào **10:15 UTC ngày 08/04/2027**, hệ thống ghi sự kiện `DENIED` đối với principal `user-142` khi truy vấn `warehouse.prod.crm.customer_private`. Lúc 10:18, SIEM phát cảnh báo do nhiều lần bị từ chối. Đây là **tình huống giả lập**.

Quy trình đề xuất:

1. **Xác minh sự kiện nguồn:** kiểm tra event ID, nguồn warehouse, timestamp, quyết định deny, query ID và chính sách bị áp dụng. Đảm bảo cảnh báo không do duplication.
2. **Xác định phạm vi:** cùng principal còn đọc tài sản nào trong thời gian liên quan? Có thao tác export/share được cho phép hay chỉ có yêu cầu thất bại?
3. **Đối chiếu danh tính:** kiểm tra SSO/session, role có hiệu lực, dấu vết assume-role, thiết bị và ứng dụng đã xác thực. Với service account, kiểm tra chuỗi `on_behalf_of`.
4. **Kết nối thay đổi:** có PR, deployment, ticket cấp quyền, backfill hoặc xử lý sự cố hợp lệ cùng thời điểm không?
5. **Đánh giá bằng chứng truy cập thực:** `DENIED` không đủ để kết luận rò rỉ. Tìm các event `SUCCEEDED`, export/download và truy cập trực tiếp storage cùng định danh tin cậy.
6. **Ứng phó phù hợp:** khóa credential/giảm quyền hoặc cô lập job khi đủ căn cứ; duy trì bằng chứng theo quy trình ứng cứu; liên hệ owner và security.
7. **Kết thúc và phòng ngừa:** lập timeline, kết luận chắc chắn/không chắc chắn, cập nhật policy, kiểm thử truy cập, rule phát hiện và runbook.

### Một timeline tối thiểu nên thể hiện

| Thời điểm (UTC, giả định) | Nguồn | Sự kiện | Kết luận có thể rút ra |
| --- | --- | --- | --- |
| 10:12 | SSO | Session user-142 được xác thực | Có danh tính/session đã xác minh tại SSO |
| 10:15 | Warehouse | Query `q-31` bị từ chối tại bảng PII | Yêu cầu đó không được engine chấp nhận |
| 10:16 | Warehouse | Query `q-32` vào bảng `mart.sales` thành công | Có query thành công ở tài sản khác |
| 10:17 | Storage | Một object trong vùng export được đọc bởi service principal | Cần correlation để biết có liên quan cùng user hay không |
| 10:18 | SIEM | Rule từ chối liên tiếp kích hoạt | Cảnh báo được tạo, không phải bằng chứng mới về rò rỉ |

**Không được nối sự kiện ở 10:17 vào user-142 chỉ vì gần thời gian.** Cần request ID, xác thực ủy quyền, log ứng dụng hoặc bằng chứng độc lập khác.

Phân biệt rõ `occurred_at` và `ingested_at` trong báo cáo. Nếu sự kiện storage được gửi trễ 20 phút, dựng timeline theo thời điểm xảy ra tại nguồn sau khi đã đánh giá độ chính xác đồng hồ.

## 11. Vận hành audit như một data product

Hệ thống audit cũng là một pipeline dữ liệu, nên cần tiêu chuẩn chất lượng, owner, kiểm thử và khả năng truy xuất:

| Chỉ số | Ý nghĩa | Cách đo gợi ý |
| --- | --- | --- |
| **Coverage** | Bao nhiêu nguồn và hành động trọng yếu thực sự phát log? | Danh mục nguồn bắt buộc so với nguồn có kiểm tra canary thành công |
| **Completeness** | Số sự kiện audit nhận được so với số sự kiện nguồn kỳ vọng | Reconcile theo sequence/batch/provider count khi có |
| **Timeliness** | Độ trễ từ hành động đến khi log sẵn sàng điều tra | Phân vị của `ingested_at - occurred_at`, tách theo nguồn |
| **Attribution quality** | Bao nhiêu sự kiện có principal và chuỗi ủy quyền đủ tin cậy? | Tỉ lệ event có ID được xác minh, phân tầng user/service |
| **Deduplication** | Sự kiện được xử lý lặp bao nhiêu lần? | Tỉ lệ duplicate theo source ID và chính sách upsert |
| **Integrity** | Archive có thay đổi hoặc thiếu segment không? | Kết quả verify manifest/hash, retention config audit |
| **Alert effectiveness** | Rule có phát hiện được hành vi cần thiết không? | Kiểm thử rule bằng sự kiện tổng hợp có kiểm soát |
| **Auditability** | Có tái dựng được một hành động quan trọng không? | Diễn tập truy vết end-to-end với bằng chứng nguồn |

### Ví dụ tính completeness

Giả sử một nguồn warehouse trong ngày báo cáo có **10.000 event** trên hệ xuất log gốc (đã loại các record retry theo khóa nguồn). Pipeline tập trung nhận được **9.850 event duy nhất** tương ứng sau khi kết thúc watermark và xử lý trễ. Khi đó:

```text
completeness = 9.850 / 10.000 * 100% = 98,5%
missing = 10.000 - 9.850 = 150 event
```

Không được tuyên bố `98,5%` nếu số `10.000` chỉ là ước đoán chưa có nguồn xác nhận. Cũng không dùng “số truy vấn thành công” làm mẫu số cho audit nếu nguồn còn ghi grant/revoke, denied, statement metadata, export hoặc các hành động khác. Reconciliation phải thống nhất **đơn vị đếm, taxonomy, thời gian và phạm vi nguồn**.

Nếu chương trình DataOps đặt mục tiêu nội bộ: “99,9% sự kiện bắt buộc có thể truy vấn trong 5 phút, 100% thao tác `disable_logging` được ghi nhận độc lập”, phải công bố cách đo, các nguồn không đạt, quy trình xử lý ngoại lệ và bằng chứng kiểm tra. Đây là **SLO minh họa**, không phải con số bắt buộc chung.

### Kiểm thử từ đầu đến cuối

Một kịch bản canary có thể:

1. Dùng tài khoản thử nghiệm được phép đọc một dataset tổng hợp an toàn trong `staging`.
2. Thực hiện thêm một truy vấn bị từ chối có chủ đích trên tài sản test, không chứa dữ liệu thật.
3. Ghi lại request/query ID của hai thao tác, timestamp, actor và environment.
4. Kiểm tra cả hai event có trong nguồn gốc và trong kho tập trung, đúng outcome, không bị trộn staging với production.
5. Đối chiếu độ trễ và toàn vẹn bản ghi; gây thử nghiệm mất kết nối collector để kiểm tra retry/replay.
6. Xác minh chỉ đúng role được phép mới có thể đọc bản audit và không ai có thể sửa trái phép archive.

Nên chạy canary sau thay đổi connector, schema chuẩn, policy retention hoặc bản phát hành engine có ảnh hưởng đến audit; không chỉ kiểm thử một lần khi triển khai ban đầu.

## 12. Tích hợp audit vào Git, CI/CD, dbt, Spark và DataOps

### Trong thiết kế và code review

- Đưa quy tắc bắt buộc bật audit của warehouse, storage, identity và export vào IaC/policy-as-code.
- Gắn data classification từ catalog với mức độ logging, retention, access review và alert phù hợp.
- Định nghĩa **ai được tắt logging**, điều kiện phê duyệt và kênh audit độc lập khi phải bảo trì.
- Quản lý các trường log được phép, tránh SQL/data payload thô chứa PII, token hoặc secret.
- Yêu cầu contract cho schema sự kiện audit; đánh giá thay đổi khi nâng version connector.

### Trong CI/CD

Kiểm tra cấu hình audit có tồn tại theo môi trường, collector có đúng đích, quyền service account đủ nhưng tối thiểu, policy retention không bị nới tùy tiện. Với thay đổi cấp quyền, tạo bảng nhạy cảm hoặc external export, thêm bước review bảo mật và kiểm tra cập nhật danh mục tài sản.

Có thể cài một **gate**: thay đổi tạo nguồn dữ liệu PII production sẽ bị chặn nếu chưa có phương án audit truy cập và đường xuất dữ liệu. Điều này cần được cụ thể hóa thành rule có thể kiểm tra và người phê duyệt ngoại lệ.

### Trong runtime

- **dbt:** liên kết model, release/commit, run ID và job identity với warehouse query ID; tránh tin rằng manifest dbt tự chứng minh truy cập người dùng cuối.
- **Spark:** thu thập job/run, principal thực thi và audit từ engine hoặc storage; việc Spark liệt kê input dataset chỉ là ngữ cảnh lineage.
- **Airflow hoặc orchestrator:** ghi ai trigger/chỉnh DAG/connection, kết nối tới workload identity và các nguồn dữ liệu bị tác động.
- **Streaming:** giám sát quyền subscribe/publish/alter topic, consumer group, principal và truy cập thực ở broker/storage theo khả năng nền tảng.
- **Catalog:** lưu liên kết owner, nhãn phân loại, hệ thống nguồn và lineage để hỗ trợ xác định tác động của sự cố; phân quyền phù hợp khi cho người dùng tra cứu access history.

### Trong vận hành và thay đổi

Sau deploy, cần kiểm tra **sự kiện audit thật** của version mới, không chỉ thấy pipeline CI xanh. Khi di chuyển từ warehouse cũ sang lakehouse mới, kiểm tra lại từng đường query và truy cập file trực tiếp. Một migration thành công về dữ liệu nhưng làm mất audit coverage là một lỗi vận hành cần được xử lý.

## 13. Thiết kế thực tế: logging tối thiểu và logging quá mức

Thu càng nhiều log chưa chắc càng an toàn. Logging quá mức gây chi phí lưu trữ, khó điều tra và có thể tạo kho thông tin nhạy cảm mới.

### Tối thiểu cần có

- Hành động liên quan đến quyền và truy cập dữ liệu nhạy cảm, kể cả bị từ chối.
- Danh tính thực thi được xác thực, môi trường, tài nguyên, thời gian và nguồn sự kiện.
- Request/query ID để tương quan, outcome, thông tin policy hoặc lý do từ chối khi có.
- Export/download/share và thay đổi cấu hình log/retention.
- Cơ chế đo độ phủ, độ trễ, lỗi ingestion và bảo vệ archive.

### Tránh ghi bừa bãi

- Mật khẩu, token, private key, chuỗi kết nối hoặc thông tin xác thực đầy đủ.
- Giá trị PII trong SQL literal, request payload hoặc sample row nếu không thật sự được phép.
- Toàn bộ hàng dữ liệu trả về ở mỗi truy vấn chỉ để “phục vụ audit”.
- IP, định danh cá nhân hoặc vị trí chính xác nếu không cần thiết cho mục đích được phê duyệt.
- Nội dung thông báo lỗi, HTTP header hoặc stack trace chưa redaction.

Với luật bảo vệ dữ liệu cá nhân và quy tắc ngành, phải xác định **mục đích xử lý, người được xem, thời gian lưu, việc chuyển dữ liệu qua khu vực lưu trữ và quy trình xóa/hạn chế truy cập** theo chính sách pháp lý áp dụng. Bài học này cung cấp thiết kế kỹ thuật, không thay thế đánh giá pháp lý cho từng hệ thống.

## 14. Bài thực hành: truy vết truy cập một bảng PII

### Bối cảnh

Nhóm Data Engineering vận hành:

```text
PostgreSQL CRM (nguồn)
  -> Spark ingest -> lakehouse.silver.customers
  -> dbt -> warehouse.mart.customer_segment
  -> BI dashboard
```

Bảng `warehouse.prod.crm.customer_private` chứa cột `customer_email` được phân loại `restricted`. Dashboard tổng hợp dùng tài khoản `svc-bi-reader`; người dùng cuối được xác thực qua SSO. Một job Spark dùng `svc-spark-etl` để xử lý dữ liệu; object storage có thể được truy cập trực tiếp theo các policy riêng.

**Dữ kiện giả định** trong ngày 08/04/2027, toàn bộ timestamp UTC:

| ID | Thời điểm | Nguồn | Principal | Tài nguyên/hành động | Outcome |
| --- | --- | --- | --- | --- | --- |
| E01 | 10:00 | SSO | `user-142` | Đăng nhập BI | SUCCEEDED |
| E02 | 10:01 | BI | `svc-bi-reader` | Report `sales_summary`, `on_behalf_of=user-142` đã xác minh, request `r-91` | SUCCEEDED |
| E03 | 10:01 | Warehouse | `svc-bi-reader` | Query `q-91`, đọc `mart.customer_segment`, liên kết `r-91` | SUCCEEDED |
| E04 | 10:15 | Warehouse | `user-142` | Query `q-101` vào `crm.customer_private` | DENIED |
| E05 | 10:16 | Warehouse | `user-142` | Query `q-102` vào `crm.customer_private` | DENIED |
| E06 | 10:17 | Warehouse | `user-142` | Query `q-103` vào `crm.customer_private` | DENIED |
| E07 | 10:18 | Object storage | `svc-spark-etl` | Đọc object thuộc vùng silver, request `s-21` | SUCCEEDED |
| E08 | 10:20 | IAM | `platform-admin` | Cấp role `crm_data_reader` cho `user-142` | SUCCEEDED |
| E09 | 10:22 | Warehouse | `user-142` | Query `q-104` vào `crm.customer_private` | SUCCEEDED |
| E10 | 10:23 | Collector | `audit-collector` | Retry khi gửi lại event E09 | SUCCEEDED |

Giả định E10 **không phải một truy cập dữ liệu mới** mà là trạng thái pipeline gửi lại bản ghi E09 với cùng khóa nguồn. Bản ghi này chỉ nhằm mô phỏng ít nhất một event được giao lại. Hiện chưa có dữ kiện về việc query `q-104` trả về bao nhiêu dòng hoặc có export hay không. Cũng chưa có ticket phê duyệt cho thay đổi quyền ở E08.

### Yêu cầu

1. Phân biệt những bản ghi nào là đăng nhập, truy cập dữ liệu, thay đổi quyền và sự kiện kỹ thuật collector.
2. Mô tả bằng chứng cần dùng để quy thao tác E03 về người dùng cuối; giải thích vì sao E07 không tự động quy về `user-142`.
3. Cho biết có thể kết luận gì về ba lần DENIED (E04–E06); có thể kết luận **đã rò rỉ dữ liệu** hay chưa?
4. Đánh giá E08 và E09: sự kiện nào cần ưu tiên điều tra, cần tra log nào để xác minh một lần cấp quyền hợp lệ và truy cập sau cấp quyền?
5. Đề xuất schema audit tối thiểu (không chứa payload PII) để theo dõi các sự kiện đó.
6. Thiết kế một rule cảnh báo, một kiểm tra coverage, một kiểm tra integrity và một bài test canary.
7. Nếu query `q-104` được ghi trong warehouse nhưng không xuất hiện ở SIEM sau thời hạn ingestion cho phép, mô tả các bước kiểm tra và khôi phục.
8. Nêu cách lưu sự kiện nguồn/chuẩn hóa phục vụ điều tra nhưng vẫn bảo vệ danh tính và quyền truy cập.

### Hướng tự đối chiếu

- **Nhóm sự kiện:** E01 là authentication; E02/E03 liên kết BI và query; E04–E06 là denied; E07 là storage read của service account; E08 thay IAM; E09 là query thành công; E10 là retry của collector.
- **Attribution:** E02 có `on_behalf_of` được xác minh và liên kết request `r-91` với query `q-91`, nên có thể liên kết E03 đến user-142 nếu nguồn BI/warehouse thực sự tin cậy. E07 chỉ cho biết `svc-spark-etl` đã đọc object; không có cơ sở quy cho user-142.
- **Đánh giá dữ liệu bị lộ:** E04–E06 là thao tác bị từ chối, chưa chứng minh rò rỉ. E09 là query thành công sau grant; cần kiểm tra query/access history, schema, dữ liệu trả về, quyền thực thi, hành động export và các đường truy cập khác trước khi kết luận mức ảnh hưởng.
- **Điều tra thay đổi quyền:** xác minh người quản trị E08, ticket/phê duyệt, role trước/sau, lý do, mốc hết hiệu lực, việc sử dụng role để thực hiện E09; ưu tiên xử lý nếu grant ngoài chính sách.
- **Khử trùng:** hệ chuẩn hóa không đếm E10 thành lượt truy cập thứ hai; dùng `source_system` và khóa event gốc ổn định. Metric pipeline retry được theo dõi riêng.
- **Chất lượng:** đối chiếu event E09 có trong nguồn và kho tập trung; canary truy cập test (allowed/denied) có query ID; kiểm tra WORM/quyền sửa archive; cảnh báo khi IAM grant nhạy cảm ngoài ticket hoặc có chuỗi denied rồi succeeded gần nhau.
- **Khôi phục:** kiểm tra collector watermark, API rate limit, DLQ, queue, mapping schema và retention của nguồn; replay idempotent bản E09, kiểm tra timeline và log nội bộ của hệ audit.
- **Quyền riêng tư:** chỉ lưu danh tính cần thiết đã được xác thực, hạn chế quyền xem từng trường nhạy cảm, không dump SQL hoặc hàng dữ liệu cá nhân.

Một lời giải tốt cần nêu **giới hạn bằng chứng** thay vì khẳng định quá mức. Ví dụ `E09=SUCCEEDED` nghĩa là thao tác được ghi nhận thành công tại engine, nhưng không tự chứng minh dữ liệu đã được tải xuống khỏi tổ chức.

## 15. Checklist triển khai audit truy cập dữ liệu

### Thiết kế

- [ ] Liệt kê đầy đủ đường truy cập dữ liệu (warehouse, storage, Spark, BI, streaming, export/share).
- [ ] Xác định nguồn audit tin cậy cho data plane, control plane và danh tính.
- [ ] Có taxonomy sự kiện, schema version, request/query ID, môi trường, phân loại dữ liệu.
- [ ] Mô tả rõ chỗ nào thiếu column-level, row-level hoặc end-user attribution.
- [ ] Gắn asset với catalog và owner để tìm được đơn vị chịu trách nhiệm.

### Bảo vệ và vận hành

- [ ] Audit log có phân quyền, mã hóa, retention và bảo vệ chống sửa/xóa phù hợp.
- [ ] Việc đổi cấu hình logging hoặc xóa quyền truy cập được audit và cảnh báo độc lập.
- [ ] Không ghi secret, SQL literal chứa PII hoặc payload dữ liệu trái chính sách.
- [ ] Collector có retry, deduplication, dead-letter, backfill và reconciliation.
- [ ] Có metric coverage/completeness/timeliness/integrity và hành động khi SLO không đạt.

### Phát hiện và kiểm chứng

- [ ] Có rule cho denied bất thường, export nhạy cảm, grant đặc quyền và tắt logging.
- [ ] Có danh tính người dùng cuối khi hệ thống hỗ trợ delegation xác thực.
- [ ] Có kiểm thử canary allowed/denied và xác minh truy vết nhiều lớp.
- [ ] Có runbook điều tra, liên kết incident và phương án bảo toàn bằng chứng.
- [ ] Có rà soát định kỳ nguồn chưa được giám sát khi thêm công cụ hoặc luồng dữ liệu mới.

## 16. Ghi nhớ cốt lõi

Audit log đáng tin phải cho thấy **ai**, **đã yêu cầu hoặc làm gì**, **với tài nguyên nào**, **khi nào**, **được cho phép hay bị từ chối**, và **bằng chứng đến từ nguồn nào**. Sự kiện truy cập, chính sách cấp quyền, kết quả query và hoạt động export cần được phân biệt, liên kết có kiểm chứng.

Trong Data Engineering, dbt, Spark, orchestrator và lineage tạo ngữ cảnh quan trọng nhưng không thay thế log từ lớp thực thi dữ liệu. Một hệ audit tốt có **độ phủ được đo**, **danh tính được xác thực**, **khả năng chống mất/sửa log**, **quyền truy cập hạn chế** và **quy trình điều tra rõ ràng**. Khi những điều đó được vận hành như một data product trong DataOps, audit mới trở thành bằng chứng có giá trị cho bảo mật, xử lý sự cố và quản trị dữ liệu.

