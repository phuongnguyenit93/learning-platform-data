# Đối soát inventory: Kiểm chứng dữ liệu được khai báo với dữ liệu thực tế

> **Chương:** Inventory dữ liệu  
> **Bối cảnh:** Thiết kế và vận hành chính sách phân loại, tối thiểu hóa dữ liệu: từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ đến masking, retention, xóa, bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **đối soát inventory dữ liệu** và phân biệt việc kiểm kê lần đầu với việc duy trì inventory chính xác khi hệ thống thay đổi.
2. Xây dựng một quy trình đối chiếu giữa **metadata đã khai báo** và **bằng chứng thu thập từ hệ thống thực**.
3. Nhận diện các sai lệch: tài sản chưa đăng ký, tài sản đã ngừng tồn tại, cột mới, nhãn sai, thiếu chủ sở hữu, luồng chia sẻ không được ghi nhận, thời hạn lưu giữ không khớp.
4. Ưu tiên sai lệch theo rủi ro và phối hợp với chủ dữ liệu để sửa đúng nguồn vấn đề.
5. Đối soát cả API, event, log, cache, data warehouse, backup và môi trường thử nghiệm; đồng thời hạn chế dữ liệu nhạy cảm phát sinh từ chính hoạt động đối soát.
6. Đề xuất chỉ số, bằng chứng và tiêu chí chấp nhận để chạy đối soát định kỳ hoặc theo sự kiện thay đổi.

## 1. Đối soát inventory là gì và vì sao cần thiết?

**Data inventory** (kiểm kê dữ liệu) là tập thông tin có cấu trúc mô tả những dữ liệu và tài sản liên quan mà tổ chức đang thu thập, tạo ra, xử lý, truyền, lưu giữ hoặc xóa. Inventory có thể ghi loại dữ liệu, nơi chứa, người sở hữu, mục đích, nhãn nhạy cảm, người nhận, dòng dữ liệu và chính sách vòng đời.

**Đối soát inventory (inventory reconciliation)** là hoạt động **so sánh inventory đã ghi nhận với thực tế quan sát được và các nguồn bằng chứng đáng tin cậy**, phân tích chênh lệch, xác nhận ý nghĩa nghiệp vụ rồi cập nhật metadata hoặc sửa chính hệ thống xử lý dữ liệu.

Một inventory chỉ được lập một lần có thể nhanh chóng sai lệch: ứng dụng thêm cột, một dịch vụ phát event mới, đội vận hành bật debug log, nhóm phân tích tạo bảng sao chép, hoặc môi trường test được khôi phục từ dữ liệu sản xuất. Nếu hệ thống dựa trên inventory cũ để masking, phân quyền hay xóa dữ liệu, những nơi mới có thể nằm ngoài kiểm soát.

**Đối soát không có nghĩa là tự sửa catalog để khớp với mọi thứ tìm thấy.** Một nguồn dữ liệu thực tế mới có thể là hoạt động hợp lệ chưa được ghi nhận, nhưng cũng có thể là bản sao trái chính sách cần loại bỏ. Cần phân biệt **sự thật kỹ thuật** với **sự cho phép theo nghiệp vụ và chính sách**.

### 1.1. Kết quả cần có

Một vòng đối soát nên tạo ra bốn nhóm đầu ra:

- **Danh sách tài sản và dòng dữ liệu đã xác minh:** đối tượng nào tồn tại, ở đâu, liên hệ tới nguồn nào, với bằng chứng và thời điểm quan sát.
- **Danh sách sai lệch có mức ưu tiên:** mục chưa đăng ký, thuộc tính khác catalog, nhãn/owner/mục đích/retention thiếu hoặc sai, bản sao phát sinh.
- **Quyết định xử lý:** cập nhật inventory, thay đổi cấu hình/hệ thống, giới hạn quyền, xóa bản sao hoặc mở yêu cầu đánh giá thêm.
- **Bằng chứng đóng sai lệch:** ai xác nhận, thay đổi gì, đã kiểm tra lại bằng cách nào và khi nào cần tái đánh giá.

## 2. Phải đối soát những gì?

Đơn vị kiểm kê không chỉ là một bảng cơ sở dữ liệu. Trong hệ thống hiện đại, dữ liệu có thể tồn tại theo nhiều hình thức và mức thời gian sống:

| Nhóm tài sản | Ví dụ | Cần kiểm tra khi đối soát |
| --- | --- | --- |
| **Nguồn nghiệp vụ** | Bảng khách hàng, hồ sơ tài khoản, đơn hàng | Schema, trường nhạy cảm, bản ghi, owner, mục đích, nơi lưu |
| **Giao diện dữ liệu** | REST/gRPC API, webhook, upload, download | Request/response field, consumer, quyền truy cập, dữ liệu thừa |
| **Dòng sự kiện** | Topic, queue, event schema, dead-letter queue (DLQ) | Payload, bên nhận, retry, thời gian giữ, bản sao |
| **Phân tích dữ liệu** | Data lake, warehouse, dashboard, export CSV | Dữ liệu dẫn xuất, lineage, khả năng liên kết và người xem |
| **Vận hành** | Application log, access log, trace, metrics, APM | Giá trị nhạy cảm lọt vào telemetry, nơi gửi, retention |
| **Bộ nhớ và bản sao tạm** | Redis cache, session store, staging table | Giá trị thực tế, TTL, replication, quyền và cơ chế xóa |
| **Dự phòng và phục hồi** | Snapshot, backup, archive, object version | Phạm vi chứa dữ liệu, chu kỳ giữ, khả năng phục hồi/xử lý sau restore |
| **Không sản xuất** | Dev, test, staging, artifact CI, bộ dữ liệu thử | Nguồn dữ liệu, có chứa dữ liệu thực, mức giảm định danh, thời hạn giữ |
| **Hệ thống bên ngoài** | Đối tác giao hàng, nhà cung cấp dịch vụ, SaaS | Tập trường được gửi, mục đích, nơi nhận, điều kiện chia sẻ/xóa |

Ngoài các kho lưu trữ cố định, cần ghi nhận **luồng dữ liệu có ý nghĩa về chính sách**, chẳng hạn từ `orders.delivery_address` sang dịch vụ vận chuyển hoặc từ API request sang log collector.

### 2.1. Mức chi tiết của bản ghi inventory

Một bản ghi inventory tối thiểu đủ dùng cho đối soát nên chứa:

| Trường metadata | Ví dụ minh họa | Công dụng |
| --- | --- | --- |
| `asset_id` / `field_id` | `db://commerce/prod/orders/delivery_address` | Định danh ổn định cho việc so sánh |
| `asset_type` | `database_column` | Phân biệt bảng, cột, event, file, API, log |
| `environment` | `production` | Tránh nhầm cùng tên ở dev/test/prod |
| `system` / `location` | `commerce-db` | Xác định hệ thống thực chứa dữ liệu |
| `data_category` | `personal.location.address` | Loại dữ liệu để liên hệ kiểm soát |
| `sensitivity` | `confidential` | Nhãn mức độ nhạy cảm theo chính sách nội bộ |
| `business_purpose` | `delivery` | Giải thích sự cần thiết của dữ liệu |
| `owner` / `steward` | Nhóm nghiệp vụ giao hàng | Người xác nhận và chịu trách nhiệm |
| `source` / `downstream` | Cổng đặt hàng → shipping service | Truy dấu nơi sinh và nơi nhận |
| `allowed_recipients` | Dịch vụ vận chuyển được phê duyệt | Đối chiếu phạm vi chia sẻ |
| `retention_rule` | `delivery_record_schedule` | Liên kết chính sách giữ/xóa cụ thể |
| `observed_at` / `verified_at` | Thời điểm scan và xác nhận | Đánh giá độ mới của bằng chứng |
| `evidence_ref` | Mã kết quả scan/đánh giá | Có thể kiểm chứng kết luận |

Không cần lưu **giá trị dữ liệu cá nhân thô** vào catalog chỉ để giải thích một cột thuộc loại nào. Khi cần bằng chứng nội dung, giới hạn mẫu, bảo vệ và xóa mẫu theo quy định; ưu tiên metadata hoặc bằng chứng được rút gọn.

## 3. Hai phía phải được phân biệt: inventory khai báo và inventory quan sát

**Declared inventory** (inventory khai báo) phản ánh những gì tổ chức đã biết và chấp thuận: trường nào được lưu, mục đích, nhãn, owner, phạm vi sử dụng, lịch retention. **Observed inventory** (inventory quan sát) phản ánh những gì có thể phát hiện từ schema, cấu hình, luồng xử lý và bằng chứng vận hành.

```mermaid
flowchart TD
    A[Inventory khai báo: catalog, owner, mục đích, policy] --> C[Đối soát theo identity và phạm vi]
    B[Thực tế: schema, API, event, config, log, storage] --> C
    C --> D{Có chênh lệch?}
    D -->|Không| E[Đánh dấu đã xác minh và lưu bằng chứng]
    D -->|Có| F[Phân loại sai lệch và mức rủi ro]
    F --> G[Owner xác nhận nguyên nhân]
    G --> H{Hướng xử lý}
    H -->|Thực tế hợp lệ| I[Cập nhật metadata hoặc policy]
    H -->|Thực tế không hợp lệ| J[Sửa hệ thống, giảm chia sẻ, xóa bản sao]
    H -->|Chưa đủ bằng chứng| K[Điều tra và kiểm soát tạm]
    I --> L[Quét/kiểm tra lại]
    J --> L
    K --> L
    L --> E
```

Hai phía không phải lúc nào cũng có cùng mức chi tiết. Ví dụ, schema scan thấy cột `phone` nhưng không thể tự suy ra lý do nghiệp vụ. Một catalog ghi `purpose=customer_support` nhưng scanner chỉ xác nhận cột tồn tại. **Thiếu bằng chứng kỹ thuật về mục đích không có nghĩa là mục đích không tồn tại**; cần owner xác nhận và kiểm tra luồng sử dụng.

### 3.1. Chọn nguồn bằng chứng theo thuộc tính

| Thuộc tính muốn xác minh | Nguồn bằng chứng phù hợp | Điều nguồn đó chưa khẳng định được |
| --- | --- | --- |
| Bảng/cột tồn tại | Database catalog / schema metadata | Trường đó có cần thiết về nghiệp vụ hay không |
| Trường trong API | OpenAPI/IDL, gateway, contract, quan sát payload có kiểm soát | Mọi consumer thực tế và mọi đường lỗi |
| Event và queue | Schema registry, broker, config producer/consumer | Dữ liệu ẩn trong body tự do không có schema |
| File và object | Metadata storage, prefix, content classification có giới hạn | Quyền và mục đích hợp lệ khi chỉ nhìn tên file |
| Dòng dữ liệu | Lineage từ ETL, code/config, data access audit | Các bước thủ công hoặc tích hợp ngoài chưa được ghi |
| Độ nhạy cảm | Catalog đã duyệt, mẫu được quét an toàn, quy tắc nhận diện | Độ nhạy cảm trong mọi ngữ cảnh và khả năng liên kết |
| Owner / mục đích | Tài liệu quản trị và chủ quy trình xác nhận | Dữ liệu thực tế luôn đi đúng mục đích |
| Retention thực tế | TTL, lifecycle policy, job delete, cấu hình backup | Các bản sao nằm ngoài hệ thống được kiểm tra |
| Chia sẻ thực tế | Egress gateway, audit trail, hợp đồng tích hợp | Mọi thao tác xuất thủ công hoặc bên nhận tiếp tục chia sẻ |

Dùng **nhiều nguồn bằng chứng bổ trợ** ở nơi rủi ro cao. Một snapshot schema không thể đại diện cho toàn bộ dữ liệu đã đi qua hệ thống trong quá khứ.

## 4. Các loại sai lệch khi đối soát

Cần đặt tên rõ cho sai lệch vì mỗi loại có cách khắc phục khác nhau.

| Loại sai lệch | Biểu hiện | Cách xác minh tiếp theo |
| --- | --- | --- |
| **Missing in catalog** | Bảng, cột, topic, log hoặc file mới chưa được đăng ký | Xác minh chủ sở hữu, nguồn gốc, mục đích và nhãn |
| **Missing in system** | Catalog ghi có tài sản nhưng không còn tìm thấy | Kiểm tra đổi tên, chuyển vùng, quyền quét, trạng thái tạm thời |
| **Attribute mismatch** | Kiểu dữ liệu, tên trường, phân loại khác metadata | So lịch sử migration và quy tắc phân loại |
| **Owner/purpose gap** | Tài sản không rõ người chịu trách nhiệm hoặc mục đích | Giao chủ quy trình xác nhận hoặc hạn chế dùng theo chính sách |
| **Sharing mismatch** | API/event/export chuyển trường ngoài allowlist | Kiểm tra hợp đồng, consumer và căn cứ nghiệp vụ |
| **Label drift** | Nhãn không theo kịp trường mới hoặc phép biến đổi | Quét lại, rà soát lineage và mức nhạy cảm |
| **Retention mismatch** | Thời hạn thực tế, TTL hoặc backup vượt lịch đã duyệt | So policy, cấu hình, bản ghi thực thi job và ngoại lệ |
| **Unexpected replica** | Copy dữ liệu sản xuất sang test, CSV tạm, cache, DLQ | Xác minh nguồn, quyền, sự cần thiết, hướng thu hồi/xóa |
| **Duplicate / alias** | Một tài sản bị tính hai lần do tên hoặc nguồn khác nhau | Chuẩn hóa định danh, tìm mapping giữa bí danh |
| **Evidence gap** | Scanner không thấy tài sản vì thiếu quyền hoặc connector lỗi | Xác nhận độ bao phủ; không kết luận tài sản không tồn tại |

### 4.1. Ba nhóm kết quả khuyến nghị

Đối với mỗi sai lệch, tách:

1. **Lỗi metadata:** thực tế hợp lệ, catalog thiếu hoặc sai → sửa inventory và bằng chứng.
2. **Lỗi thực thi chính sách:** catalog mô tả đúng kỳ vọng, thực tế xử lý ngoài phạm vi → sửa ứng dụng, job, quyền, retention hoặc bản sao.
3. **Chưa xác định:** bằng chứng thiếu/xung đột → điều tra và kiểm soát tạm theo mức rủi ro.

Không tự động biến mọi tài sản mới quan sát được thành dữ liệu “được phép xử lý”. Cũng không tự động xóa tài sản chỉ vì không còn trong catalog, bởi nó có thể thuộc nghĩa vụ lưu giữ hay quy trình đang hoạt động.

## 5. Xác định khóa so khớp và phạm vi đối soát

Đối soát dễ sai nếu dùng **tên cột** làm khóa duy nhất. Nhiều hệ thống có `email`, `id`, `address`; tên giống nhau không chứng minh đó là cùng tài sản.

Khóa đối chiếu có thể xây dựng từ:

```text
tenant / environment / platform / system / database-or-namespace /
schema-or-topic / object / field-or-version
```

Ví dụ mang tính minh họa:

```text
prod / commerce / postgres / orders / public / delivery_orders / recipient_phone
prod / analytics / warehouse / reports / mart / monthly_orders / region_code
test / commerce / postgres / orders_test / public / delivery_orders / recipient_phone
```

Các chuỗi này là **định danh nội bộ do thiết kế quy định**, không phải đường dẫn bắt buộc của bất kỳ công cụ nào. Khi đối tượng đổi tên, chuyển schema hoặc được tách thành nhiều trường, cần mapping migration và lineage để tránh tạo ra một sai lệch “mất đối tượng” kèm một sai lệch “xuất hiện đối tượng mới” sai bản chất.

Một vòng đối soát phải có phạm vi công khai:

- Hệ thống và môi trường nào nằm trong lần chạy?
- Loại tài sản nào được connector phát hiện?
- Mức chi tiết: bảng, cột, field JSON, file hay luồng?
- Thời gian snapshot hoặc khoảng thời gian quan sát?
- Connector nào quét thành công, lỗi, bị chặn hoặc không có quyền?
- Nơi nào nằm ngoài phạm vi hiện tại?

**Không nên báo cáo “100% khớp inventory” nếu chưa ghi mẫu số tài sản và phạm vi thực sự quét được.**

## 6. Quy trình đối soát từng bước

### Bước 1. Chốt baseline

Lấy snapshot inventory đã duyệt tại một thời điểm: tài sản, owner, loại dữ liệu, nhãn, mục đích, người nhận và retention. Ghi phiên bản metadata để quá trình so sánh có thể tái lập.

### Bước 2. Thu thập bằng chứng thực tế

Dùng các connector và nguồn phù hợp: schema metadata, API contract, schema registry, object storage metadata, cấu hình TTL, lịch backup, job logs đã lọc, quyền truy cập và lineage. Với hệ thống lớn, chia đợt để tránh ảnh hưởng hiệu năng.

Ưu tiên **quét metadata**. Chỉ quét nội dung dữ liệu khi cần để phân loại và đã có quyền, giới hạn, biện pháp bảo vệ.

### Bước 3. Chuẩn hóa identity và taxonomy

Quy đổi tên hệ thống, môi trường, định danh tài sản, field path và nhóm nhãn sang từ điển chung. Giữ nguồn và giá trị gốc của metadata để kiểm tra sai chuẩn hóa. Không gộp hai tài sản chỉ vì tên hiển thị giống nhau.

### Bước 4. So sánh có ngữ nghĩa

Phân biệt thuộc tính có thể so trực tiếp (`column_exists`, `data_type`, `ttl_config`) với thuộc tính đòi hỏi đánh giá (`purpose`, `necessity`, `legal_retention_exception`). Không dùng kết quả scanner để tự suy mục đích hợp lệ.

### Bước 5. Phân loại và ưu tiên sai lệch

Ghi mã sai lệch, loại, tài sản, bằng chứng, độ tin cậy, tác động, phạm vi lộ dữ liệu, môi trường, chủ sở hữu và hạn xử lý. Các luồng ra ngoài, thông tin nhạy cảm trong log và bản sao test của production thường cần xem xét sớm.

### Bước 6. Xác nhận với owner

Chủ hệ thống xác nhận thực trạng kỹ thuật; chủ dữ liệu/chủ quy trình xác nhận mục đích, tính cần thiết và điều kiện lưu giữ; nhóm bảo mật/quyền riêng tư hỗ trợ quyết định kiểm soát.

### Bước 7. Khắc phục đúng nguồn

Nếu thực tế hợp lệ thì hoàn thiện inventory và policy. Nếu thực tế không hợp lệ thì sửa luồng thu thập/chia sẻ, projection, masking, retention, log hoặc bản sao. Nếu thiếu bằng chứng, xử lý tình trạng không chắc chắn theo chính sách rủi ro.

### Bước 8. Đối soát lại và đóng sai lệch

Chạy lại kiểm tra phù hợp. Lưu kết quả trước/sau, thay đổi cấu hình hoặc pull request, người xác nhận và thời điểm. Chỉ đóng khi tiêu chí chấp nhận đạt; tránh đóng chỉ vì đã cập nhật một ticket.

```mermaid
flowchart LR
    A[Baseline đã duyệt] --> C[Chuẩn hóa và so khớp]
    B[Bằng chứng quan sát] --> C
    C --> D[Phân loại sai lệch]
    D --> E[Owner và rủi ro]
    E --> F[Cập nhật metadata hoặc sửa hệ thống]
    F --> G[Đối soát lại]
    G --> H[Bằng chứng đóng và giám sát]
```

## 7. Thuật toán đối soát: ví dụ ở mức thiết kế

Ví dụ sau dùng giả mã độc lập với công cụ. Hai đầu vào gồm inventory đã duyệt và tập tài sản quan sát từ scanner; bước thực tế phải ghi trạng thái thành công của từng connector.

```text
declared = load_approved_inventory(snapshot_id)
observed = load_scanner_results(run_id)

scope = validated_coverage(run_id)
declared = select_assets_in_scope(declared, scope)
observed = normalize_identity_and_attributes(observed)

for asset in observed:
    if asset.id not in declared:
        create_finding("MISSING_IN_CATALOG", asset.id, asset.evidence)
        continue

    expected = declared[asset.id]
    compare_verifiable_attributes(expected, asset)
    compare_declared_fields_with_observed_schema(expected, asset)

    if asset.label_conflicts_with(expected):
        create_finding("LABEL_REVIEW", asset.id, asset.evidence)

    if asset.known_recipients_exceed(expected.approved_recipients):
        create_finding("SHARING_REVIEW", asset.id, asset.evidence)

for asset in declared:
    if asset.id not in observed:
        if coverage_confirms_asset_was_tested(scope, asset.id):
            create_finding("MISSING_IN_SYSTEM", asset.id, scope.evidence)
        else:
            create_finding("COVERAGE_GAP", asset.id, scope.evidence)

send_findings_to_responsible_owners()
# Không tự duyệt purpose, không tự xóa tài sản, không tự hạ nhãn.
```

Điểm quan trọng là điều kiện `coverage_confirms_asset_was_tested`. Nếu scanner lỗi quyền hoặc không hỗ trợ một kiểu tài sản, **không quan sát thấy** không tương đương với **không tồn tại**.

Đối soát nội dung thực (chẳng hạn một cột có chứa số điện thoại hay không) là bước riêng, cần phương thức lấy mẫu hoặc nhận diện có kiểm soát. Kết quả nhận diện phải có độ tin cậy, phiên bản quy tắc và đường xử lý dương tính giả/âm tính giả.

### 7.1. Một truy vấn metadata để minh họa

Với cơ sở dữ liệu có hỗ trợ `information_schema.columns`, có thể lấy cấu trúc cột thay vì đọc mọi bản ghi:

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'delivery_orders'
ORDER BY ordinal_position;
```

Cú pháp, quyền và tên schema thay đổi giữa các hệ quản trị; truy vấn này chỉ minh họa nguyên tắc. Dù an toàn hơn quét giá trị, **metadata vẫn có thể tiết lộ cấu trúc hệ thống** và phải được giới hạn quyền xem.

## 8. Ví dụ xuyên suốt: đối soát dữ liệu giao hàng

Giả sử đội vận hành quản lý dịch vụ đặt hàng và vận chuyển. Catalog ban đầu ghi:

- `orders.order_ref`: mã tham chiếu phục vụ tra cứu và giao hàng.
- `orders.delivery_address`: địa chỉ phục vụ giao kiện hàng, nhãn dữ liệu cá nhân, có owner.
- `orders.delivery_region`: mã vùng phục vụ tính phí.
- Dịch vụ báo giá chỉ nhận `delivery_region`, khối lượng và loại kiện.
- Dịch vụ vận chuyển được phê duyệt nhận địa chỉ của đơn đang giao.
- Log ghi `correlation_id`, mã lỗi, thời điểm; không chứa địa chỉ.
- Lịch lưu dữ liệu giao hàng liên kết tới một chính sách vòng đời có chủ sở hữu.

Sau một vòng kiểm tra, nhóm đối soát nhận những bằng chứng giả lập:

| Phát hiện | Khai báo | Quan sát | Kết luận sơ bộ |
| --- | --- | --- | --- |
| Cột `recipient_phone` | Chưa có trong catalog | Có trong bảng production | **MISSING_IN_CATALOG**; xác minh lý do và phân loại |
| API báo giá | Chỉ mã vùng và thông tin kiện | Response không chứa dữ liệu cá nhân nhưng log debug có `delivery_address` | **LOG_DATA_LEAKAGE**; kiểm tra interceptor và masking tại nguồn |
| Event `OrderCreated` | Chỉ mã tham chiếu và trạng thái | Payload chứa `delivery_address` | **SHARING_MISMATCH**; xác nhận consumer và thu hẹp event nếu không cần |
| Cache giao hàng | TTL 1 giờ theo policy nội bộ ví dụ | Cấu hình thực 30 ngày | **RETENTION_MISMATCH**; phân tích ảnh hưởng rồi sửa |
| Kho báo cáo vùng | Nhận `region_code` và số đơn | Có thêm file CSV chứa địa chỉ từng đơn | **UNEXPECTED_COPY**; xem xét việc tạo file và xóa/giảm chi tiết |
| Môi trường test | Chỉ dùng dữ liệu giả lập | Có snapshot nguồn production | **UNAPPROVED_REPLICA** nếu không có căn cứ phê duyệt |
| Catalog cho `legacy_addresses` | Trạng thái đang dùng | Không tìm thấy bảng trong lần scan thành công | **MISSING_IN_SYSTEM**; kiểm tra migration trước khi retire |

Không kết luận ngay mọi trường mới là vi phạm: `recipient_phone` có thể phục vụ một loại giao hàng thực sự cần liên lạc. Vấn đề cần xác minh là **mục đích, điều kiện thu thập, người nhận, nhãn, thời hạn và việc dùng trong các luồng khác**.

### 8.1. Mẫu hồ sơ sai lệch

```yaml
# Metadata tình huống minh họa, không phải mẫu cấu hình bắt buộc.
finding_id: REC-DEMO-017
asset_id: prod/commerce/orders/recipient_phone
finding_type: MISSING_IN_CATALOG
observed:
  source: schema_scan
  scan_run: SCAN-DEMO-2026-01
  field_type: varchar
  detected_at: "2026-01-10T09:00:00Z"
declared:
  catalog_snapshot: CAT-DEMO-004
  field_present: false
assessment:
  potential_category: personal.contact
  severity: pending_review
  status: awaiting_owner
remediation:
  assigned_to: shipping_data_owner
  decision: pending
evidence:
  reference: metadata-only-scan-result
```

Không đưa **số điện thoại thật** vào finding hay ticket. Metadata như ID tài sản và nguồn phát hiện thường đủ cho bước phân công điều tra ban đầu.

### 8.2. Cách xử lý ba sai lệch trọng tâm

**Sai lệch về trường mới:** Xác nhận nguồn tạo `recipient_phone`, mục đích có điều kiện, quyền đọc, nơi nhận và vòng đời. Nếu hợp lệ, cập nhật catalog/nhãn và chính sách. Nếu không còn cần, sửa quá trình thu thập và xây kế hoạch xử lý giá trị đã tồn tại theo nghĩa vụ áp dụng.

**Sai lệch về log:** Kiểm tra ứng dụng, middleware, proxy và APM; loại trường nhạy cảm trước khi phát log, không chỉ che trên giao diện xem log. Xác định kho log nào đã nhận bản sao, thời gian giữ và phương án xử lý dữ liệu quá mức.

**Sai lệch về retention:** TTL cấu hình dài hơn kỳ vọng không chỉ là lỗi tài liệu. Cần xác minh lý do nghiệp vụ, các ngoại lệ hợp lệ, khả năng xóa, bản sao và ảnh hưởng phục hồi trước khi điều chỉnh TTL và thực hiện kiểm chứng sau thay đổi.

## 9. Đối soát mục đích và khả năng tối thiểu hóa

Inventory chỉ liệt kê vị trí dữ liệu là chưa đủ cho bài toán phân loại và tối thiểu hóa. Cần đối chiếu **tập dữ liệu được xử lý** với **mục đích đã phê duyệt**.

Có thể dùng ma trận:

| Tác vụ / người nhận | Trường được phép theo mục đích | Quan sát thực tế | Quyết định |
| --- | --- | --- | --- |
| Tính phí theo vùng | Mã vùng, đặc tính kiện | Truyền cả địa chỉ chi tiết | Rút gọn projection / payload |
| Giao hàng | Địa chỉ đủ giao, mã đơn; liên hệ nếu cần | Có dữ liệu phù hợp | Xác minh quyền/retention và giữ đúng phạm vi |
| Thống kê theo thành phố | Mã vùng, số liệu tổng hợp | Truy xuất họ tên và địa chỉ | Rút gọn truy vấn / pipeline |
| Theo dõi lỗi | Mã tương quan, loại lỗi, độ trễ | Ghi nguyên request | Sửa logger / quan sát, xử lý bản sao |
| Kiểm thử chức năng | Dữ liệu giả đủ các ca nghiệp vụ | Bản production copy | Dùng dữ liệu tổng hợp hoặc xem xét quy trình đặc biệt có kiểm soát |

Đối soát **dữ liệu có cần thiết không** cần người hiểu nghiệp vụ; scanner không thể kết luận chỉ dựa vào tên cột hay số lượng truy vấn. Một trường có thể cần cho tác vụ khác nhưng không cần được chuyển cho tác vụ đang xét.

### 9.1. Phân loại nhạy cảm và masking

Nhãn `confidential` gắn trên địa chỉ là đầu vào để kiểm tra masking, phân quyền và điều kiện xuất. Nếu màn hình chỉ hiển thị một phần nhưng API response vẫn chứa nguyên địa chỉ, có sai lệch **giữa kiểm soát mong muốn và đường xử lý thực tế**.

Bởi vậy cần đối soát cả:

- nhãn được đăng ký và nhãn của dữ liệu dẫn xuất;
- điểm thực thi masking so với vị trí dữ liệu rời hệ thống;
- quyền xem dữ liệu đầy đủ so với actor/role thực tế;
- nơi dữ liệu gốc vẫn tồn tại sau khi đã mask ở UI.

Masking không thay thế yêu cầu hạn chế thu thập hoặc xóa dữ liệu không còn cần.

## 10. Đối soát dòng dữ liệu và các bản sao

Một bảng được catalog chính xác vẫn có thể có nhiều bản sao ngoài phạm vi.

```mermaid
flowchart LR
    A[(Orders DB: delivery_address)] --> B[Shipping Service]
    B --> C[Đối tác vận chuyển]
    B --> D[Log collector]
    A --> E[Data Warehouse]
    E --> F[CSV export]
    A --> G[Snapshot / Backup]
    A --> H[Môi trường test]
    B --> I[Event / Retry / DLQ]
```

Khi phát hiện một trường nhạy cảm tại nguồn, quá trình đối soát phải đặt câu hỏi liệu trường đó có hiện diện trong các nhánh còn lại hay không, và ở dạng nào.

### 10.1. Lineage cần cả kỳ vọng lẫn quan sát

Inventory có thể khai báo: `orders.delivery_address → shipping_service → approved_carrier`. Nhưng log debug, data warehouse và DLQ đôi khi không xuất hiện trong tài liệu nghiệp vụ. Thu thập thêm hợp đồng event, cấu hình logging, metadata ETL, cấu hình export và audit phù hợp để kiểm tra.

**Giới hạn:** lineage tự động có thể thiếu phép biến đổi viết bằng mã tùy chỉnh, thao tác thủ công, tệp tải xuống hoặc SaaS bên ngoài. Việc **không thấy cạnh trên sơ đồ không chứng minh không có đường truyền dữ liệu**.

### 10.2. Bản sao không có thời gian sống như dữ liệu nguồn

| Nơi chứa | Dấu hiệu cần kiểm tra | Hành động khi không phù hợp |
| --- | --- | --- |
| Cache/session | TTL và phạm vi người dùng không khớp | Rút gọn giá trị, chỉnh TTL, xử lý invalidation |
| Log/tracing | Trường nhạy cảm hoặc body thô xuất hiện | Chặn phát sinh tại nguồn; xử lý log theo khả năng và policy |
| Event/DLQ | Payload nhiều trường, thời gian giữ lâu | Giảm schema, giới hạn retry/retention, kiểm soát replay |
| Export và warehouse | Bản dòng chi tiết khi chỉ cần tổng hợp | Đổi projection, giảm chi tiết, hạn chế chia sẻ |
| Backup/archive | Lịch giữ và quyền phục hồi khác kỳ vọng | Điều chỉnh lịch vòng đời, truy cập và quy trình xử lý sau restore |
| Dev/test | Sao chép dữ liệu thật, artifact CI chứa mẫu nhạy cảm | Ưu tiên dữ liệu giả, giảm định danh có kiểm soát, xóa bản sao dư |
| Đối tác | Nhận thêm field hoặc còn lưu quá mục đích | Rà soát hợp đồng dữ liệu, quyền và quy trình xử lý kết thúc |

Không hứa rằng một thao tác xóa ở DB chính sẽ xóa ngay mọi dữ liệu khỏi backup bất biến. Cần ghi rõ điều kiện lưu, vòng đời backup và cơ chế tránh tái đưa dữ liệu quá hạn vào hệ thống đang hoạt động sau phục hồi.

## 11. Đối soát retention và xóa dữ liệu

Retention thường có ba lớp khác nhau:

1. **Quy tắc đã duyệt:** lý do giữ, thời điểm bắt đầu tính hạn, thời hạn, điều kiện gia hạn, nghĩa vụ lưu giữ và chủ sở hữu.
2. **Cấu hình thực thi:** TTL cache, object lifecycle, cron/job xóa, partition expiry, backup rotation, quyền archive.
3. **Trạng thái đã quan sát:** bản ghi đến hạn còn tồn tại không, job có chạy không, có lỗi không, bản sao bị bỏ sót không.

Một trường `retention_rule=delivery_schedule` không chứng minh rằng tất cả bản sao đều được xóa đúng hạn. Đối soát cần kiểm tra **chính sách → cấu hình → kết quả thực thi → bằng chứng**.

Ví dụ minh họa:

```text
Kỳ vọng:
  dữ liệu giao hàng được giảm/xóa theo lịch đã duyệt
Quan sát:
  - job DB: thành công
  - object export: không có lifecycle policy
  - DLQ: giữ payload quá thời hạn thiết kế
  - backup: có vòng đời riêng và quy trình restore
Kết luận:
  không đánh dấu toàn bộ mục đích đã kết thúc an toàn
  trước khi xử lý và xác minh các bản sao liên quan
```

Quy tắc xóa phải kiểm tra ngoại lệ hợp lệ như nghĩa vụ lưu trữ, tranh chấp hoặc yêu cầu đang xử lý. **Không chạy xóa tự động chỉ vì một metadata suy đoán là “quá hạn”**.

## 12. Đối soát không được tạo thêm rủi ro dữ liệu

Chính hoạt động kiểm kê có thể đọc rất nhiều metadata hoặc dữ liệu nhạy cảm. Cần thiết kế quyền, bảo mật và lưu giữ cho công cụ đối soát.

### 12.1. Nguyên tắc giảm dữ liệu trong khâu đối soát

- **Metadata trước:** sử dụng schema, object metadata, config và audit phù hợp trước khi quét nội dung thực.
- **Chỉ đọc khi có thể:** tài khoản discovery không có quyền sửa/xóa dữ liệu, tách quyền điều tra và quyền remediation.
- **Lấy mẫu có kiểm soát:** nếu nội dung là cần thiết để phân loại, giới hạn số mẫu, trường, quyền và thời hạn; tránh xuất giá trị thô vào ticket.
- **Không lưu bí mật:** không chụp token, khóa, số giấy tờ hay toàn bộ request vào kết quả scan.
- **Giảm dữ liệu trong bằng chứng:** dùng ID tài sản, vị trí trường, loại phát hiện, mã lỗi, thời điểm và phiên bản scanner.
- **Kiểm soát tốc độ và tải:** quét theo lô, tránh gây ảnh hưởng tới database production hoặc dịch vụ nhạy cảm.
- **Bảo vệ kho inventory:** metadata về đường truyền, tài sản nhạy cảm, owner và topology cũng có giá trị đối với người không được phép truy cập.
- **Có thời hạn giữ:** kết quả scan thô, báo cáo sai lệch và artifact điều tra cần chính sách lưu phù hợp.

Nếu cần chứng minh “cột chứa số liên lạc”, một kết quả tổng hợp như loại mẫu được phát hiện, tỷ lệ khớp trên mẫu đã kiểm tra, mức tin cậy và tham chiếu bằng chứng thường hữu ích hơn việc sao chép số điện thoại của khách hàng vào báo cáo.

### 12.2. Quyền và bảo mật khi tự động khắc phục

Cần tách **quyền quan sát** khỏi **quyền thay đổi hệ thống**. Scanner có thể phát hiện cột ngoài catalog; job remediation chỉ nên hành động theo rule có phê duyệt và ngữ cảnh phù hợp. Việc tự động xóa, thu hồi quyền hoặc đổi nhãn trên hệ thống production có thể ảnh hưởng nghiệp vụ và nghĩa vụ giữ dữ liệu.

## 13. Khi nào và với tần suất nào cần đối soát?

Phối hợp **đối soát theo sự kiện** và **đối soát định kỳ**.

| Tác nhân kích hoạt | Nội dung cần đối soát |
| --- | --- |
| Thêm bảng/cột hoặc migration | Asset mới, nhãn, owner, mục đích, retention |
| Đổi hợp đồng API/event | Trường mới, người nhận, khả năng chia sẻ dữ liệu thừa |
| Bật công cụ log/APM hoặc debug | Header/body được ghi, nơi nhận, quyền và thời hạn lưu |
| Tạo pipeline analytics/export | Nguồn, phép biến đổi, sink, bản sao và lineage |
| Đổi nhà cung cấp hoặc đối tác | Trường chuyển giao, điều kiện cho phép, việc kết thúc chia sẻ cũ |
| Thay đổi retention/backup | Cấu hình TTL, job xóa, bản sao và khôi phục |
| Tạo môi trường test từ bản sao | Dữ liệu thật/giả, giảm định danh, thời hạn lưu |
| Sự cố, nghi ngờ rò rỉ dữ liệu | Khoảng thời gian bị ảnh hưởng, nơi nhận, trường nhạy cảm và remediate |
| Lịch định kỳ dựa trên rủi ro | Phát hiện các thay đổi ngoài quy trình hoặc nguồn bị quên |

Tần suất do quy mô, độ nhạy cảm, tốc độ thay đổi và năng lực kiểm soát quyết định; không có một khoảng cố định phù hợp cho mọi tài sản. Những đường xuất dữ liệu nhạy cảm có thể cần kiểm tra gần thời điểm triển khai, trong khi kho lưu trữ ít thay đổi có thể được rà soát theo chu kỳ dài hơn có giải trình.

### 13.1. Tính nhất quán thời điểm

Nếu snapshot catalog được chụp lúc 09:00 còn schema scan diễn ra lúc 10:00 khi migration đang triển khai, so sánh có thể tạo ra sai lệch giả. Lưu **timestamp/phiên bản**, cửa sổ thay đổi và trạng thái connector. Có thể trì hoãn phân loại cuối cùng đến sau khi migration ổn định hoặc so sánh với đúng phiên bản deployment.

## 14. Vai trò và quy trình xử lý sai lệch

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data owner / chủ nghiệp vụ** | Xác nhận mục đích, trường thật sự cần, giới hạn chia sẻ và điều kiện giữ |
| **Data steward / người quản trị catalog** | Chuẩn hóa metadata, identity, chất lượng nhãn, phân công finding |
| **Chủ hệ thống / ứng dụng** | Xác minh schema, API, log, cache, backup, config; sửa luồng thực thi |
| **Security / privacy** | Hỗ trợ phân loại rủi ro, điều kiện kiểm soát và sai lệch nghiêm trọng |
| **Data platform / DevOps** | Vận hành scanner, lineage, pipeline đối soát, kiểm soát bằng chứng và remediation |
| **Đơn vị nhận/đối tác** | Xác minh dữ liệu nhận thực tế và cam kết xử lý theo phạm vi áp dụng |

Với một finding, cần có **một chủ sở hữu chịu trách nhiệm đóng** dù nhiều đội cùng tham gia. Quy trình có thể là:

```text
DETECTED -> TRIAGED -> OWNER_ASSIGNED -> UNDER_INVESTIGATION
         -> FIX_PLANNED -> REMEDIATED -> REVERIFIED -> CLOSED
                                  \-> REOPENED (nếu kiểm chứng thất bại)
```

Các trạng thái này chỉ là ví dụ quy ước. Đối với sai lệch được chấp nhận có thời hạn, cần ghi căn cứ, người chấp thuận, kiểm soát thay thế và ngày rà soát lại. Không đóng sai lệch bằng cách đổi nhãn tùy tiện để máy quét ngừng báo.

## 15. Đo lường độ tin cậy của inventory

Chỉ số cần giúp phát hiện khu vực chưa biết, không tạo cảm giác chắc chắn giả.

| Chỉ số | Cách hiểu và điều kiện đo |
| --- | --- |
| **Coverage theo phạm vi** | Tỷ lệ tài sản/hệ thống *trong phạm vi xác định được* đã quét thành công; công bố mẫu số |
| **Độ đầy đủ metadata** | Tỷ lệ bản ghi có owner, nhãn, mục đích, retention và nguồn bằng chứng |
| **Drift rate** | Tỷ lệ tài sản đã đối soát có sai lệch được xác nhận, phân theo mức độ |
| **Tài sản không owner** | Số asset chưa xác định người chịu trách nhiệm |
| **Finding quá hạn** | Số sai lệch chưa được xử lý trong thời hạn đã xác định theo mức rủi ro |
| **Reverification pass rate** | Tỷ lệ finding có bằng chứng kiểm chứng sau sửa đạt yêu cầu |
| **Lineage coverage** | Tỷ lệ các luồng trọng yếu đã kiểm tra và có bằng chứng đường đi |
| **Retention compliance** | Tỷ lệ tập dữ liệu được kiểm tra có cấu hình và kết quả thực thi phù hợp |
| **Phát hiện bản sao ngoài inventory** | Số nơi lưu mới ở log, backup, data test, export hoặc DLQ cần review |
| **Evidence freshness** | Thời gian từ lần xác minh gần nhất, phân theo độ nhạy cảm/rủi ro |

Các chỉ số về tỷ lệ cần phân biệt **chưa kiểm tra**, **đã kiểm tra nhưng thiếu bằng chứng**, **đã xác nhận phù hợp** và **đã xác nhận sai lệch**. Một chỉ số “0 finding” có thể do hệ thống hoàn toàn phù hợp, nhưng cũng có thể vì connector không chạy được.

### 15.1. Tiêu chí đóng một vòng đối soát

Một đợt đối soát có thể xem là hoàn tất về mặt vận hành khi:

1. Phạm vi, phiên bản, thời điểm và các connector đã chạy được ghi nhận.
2. Các nguồn thất bại hoặc nằm ngoài phạm vi được nêu rõ.
3. Sai lệch có loại, bằng chứng và owner, được ưu tiên theo rủi ro.
4. Hướng xử lý metadata hoặc hệ thống đã được phê duyệt đúng thẩm quyền.
5. Những thay đổi đã thực hiện được kiểm chứng lại; finding còn mở có lý do và thời hạn.
6. Kết quả lưu giữ được và có thể truy xuất khi đánh giá, nhưng không chứa dữ liệu thô dư thừa.

## 16. Các nhầm lẫn thường gặp

**“Scan không thấy thì tài sản chắc chắn đã được xóa.”**  
Có thể scanner mất quyền, không hỗ trợ loại tài sản, quét sai namespace hoặc chụp ảnh hệ thống khi đang migration. Kiểm tra độ bao phủ trước khi kết luận.

**“Catalog và schema khớp 100% nghĩa là đạt tối thiểu hóa.”**  
Schema không nói một trường có mục đích hợp lệ hay bị sao chép vào log, CSV, cache và test. Phải đối soát cả *mục đích, người nhận và vòng đời*.

**“Chỉ cần sửa inventory cho giống production.”**  
Thực tế sản xuất có thể đang vi phạm chính sách. Phải tìm nguyên nhân và sửa hệ thống khi một luồng thu thập hoặc chia sẻ là không phù hợp.

**“Tên bảng khác nhau là hai tài sản độc lập.”**  
Alias, đổi tên, migration, view và replica có thể chỉ tới cùng nguồn dữ liệu. Dùng identity có ngữ cảnh và lineage để tránh đếm sai.

**“Mỗi cột chỉ cần một nhãn nhạy cảm.”**  
Tối thiểu hóa còn cần mục đích, mức chi tiết, phạm vi chia sẻ, chủ sở hữu và retention. Một cột có thể nhạy cảm nhưng vẫn cần trong tác vụ cụ thể; một cột ít nhạy cảm vẫn có thể thừa.

**“Kết quả scanner là sự thật cuối cùng.”**  
Tự động phát hiện có sai số và giới hạn kỹ thuật; các quyết định về mục đích, ngoại lệ lưu giữ hoặc hạ mức nhãn cần bằng chứng cùng vai trò chịu trách nhiệm.

**“Xóa dữ liệu ở bảng chính là kết thúc vòng đời.”**  
Cần xem xét index, cache, log, event, export, backup, data warehouse và môi trường test. Phạm vi xử lý từng bản sao phải được mô tả và kiểm chứng.

## 17. Bài tập thực hành có hướng giải

Một nền tảng học trực tuyến đã đăng ký ba trường `learner_id`, `course_id`, `progress_percent` để báo cáo tỷ lệ hoàn thành khóa học. Catalog ghi báo cáo chỉ cần thống kê theo khóa. Một kiểm tra mới cho thấy:

- Bảng analytics thêm `learner_email`.
- Job export tạo CSV hằng ngày chứa cả `learner_email` và `last_login_ip`.
- Trên dashboard chỉ hiển thị tỷ lệ hoàn thành tổng hợp.
- Access log của API báo cáo ghi nguyên query string với email.
- Một bản sao CSV được dùng cho môi trường staging và chưa có lịch xóa.
- Scanner của object storage bị lỗi xác thực trong đợt quét vừa rồi.

**Yêu cầu:** Phân loại sai lệch, xác định bằng chứng còn thiếu, lựa chọn hướng xử lý và tiêu chí xác nhận đóng.

**Hướng giải gợi ý:**

1. **Chốt mục đích.** Nếu yêu cầu chỉ là tỷ lệ hoàn thành theo khóa, output có thể là `course_id`, số người học đạt/được tính và tỷ lệ. Kiểm tra quy tắc tính mẫu số và cách ngăn suy ra cá nhân từ nhóm nhỏ.
2. **Phân loại tài sản mới.** `learner_email` ở analytics là `MISSING_IN_CATALOG` nếu chưa ghi nhận; cũng có thể là `PURPOSE_MISMATCH` nếu không cần cho pipeline. Xác minh owner và nguồn.
3. **Xác định bản sao.** CSV chứa email/IP là `UNEXPECTED_COPY` hoặc `SHARING_MISMATCH` tùy phạm vi đã duyệt. Tham chiếu metadata export, schema, quyền và nơi nhận, tránh đính kèm dữ liệu thật vào ticket.
4. **Kiểm tra log.** Query string chứa email cho thấy đường logging cần sửa; không chỉ masking trên dashboard. Rà soát API/proxy/APM và các bản log đã lưu.
5. **Xử lý staging.** Ưu tiên dữ liệu tổng hợp/giả; nếu dùng dữ liệu thật phải có mục đích, quyền, cơ chế giảm định danh và thời hạn giữ được phê duyệt.
6. **Xử lý lỗi scanner.** Ghi `COVERAGE_GAP` cho vùng object storage chưa quét. Không tuyên bố vùng đó không có bản sao hoặc đã sạch dữ liệu.
7. **Khắc phục.** Thu hẹp truy vấn, schema export, quyền truy cập, log và luồng test; cập nhật inventory cho các tài sản hợp lệ, xử lý bản sao không phù hợp theo chính sách.
8. **Đối soát lại.** Chạy lại connector lỗi, so sánh đúng snapshot, kiểm tra payload/log/export thực tế và xác nhận không còn trường thừa trong các đường đã rà soát. Lưu bằng chứng ở mức metadata.

Đây là tình huống điển hình cho thấy giao diện báo cáo có ít thông tin **chưa đủ** để kết luận rằng đường dữ liệu phía sau đã tối thiểu hóa.

### Câu hỏi tự kiểm tra

1. Khi cùng một cột xuất hiện ở ba schema khác nhau, làm sao tránh gộp nhầm thành một tài sản?
2. Vì sao không thể kết luận “không tồn tại” từ kết quả một connector bị lỗi?
3. Phải làm gì nếu một cột mới có trong production nhưng chủ hệ thống chưa chứng minh được mục đích xử lý?
4. Khác biệt giữa `retention_rule` trong catalog và bằng chứng job xóa đã chạy là gì?
5. Khi nào nên cập nhật metadata và khi nào phải sửa luồng dữ liệu thực tế?
6. Làm sao chứng minh một bản sao CSV đã được xử lý đúng chính sách mà không lưu toàn bộ nội dung CSV vào bằng chứng?

## 18. Kết luận kiến thức

**Đối soát inventory** là hoạt động duy trì sự nhất quán có bằng chứng giữa **những gì tổ chức đã khai báo, cho phép và có trách nhiệm quản trị** với **những gì hệ thống đang thực sự lưu trữ, xử lý và truyền đi**.

Giá trị của đối soát nằm ở việc phát hiện kịp thời tài sản chưa biết, nhãn/mục đích/owner sai, luồng chia sẻ dư thừa và bản sao vượt vòng đời; đồng thời xác nhận các sửa đổi đã hiệu lực. Một inventory đáng tin cậy phải có **phạm vi quan sát rõ, bằng chứng cập nhật, sai lệch có owner, quy trình xử lý phù hợp và khả năng kiểm chứng lại**. Đây là nền tảng để tự động hóa phân loại, masking, giới hạn thu thập, retention và xóa dữ liệu xuyên suốt hệ thống.


