# Thiết kế phiên bản, thời gian chuyển tiếp và chính sách ngừng hỗ trợ

## 1. Đặt vấn đề: vì sao hợp đồng dữ liệu cần có vòng đời?

Trong nền tảng **Data Engineering**, một bảng trong data warehouse, một dataset trong lakehouse hoặc một topic streaming có thể phục vụ hàng chục consumer: mô hình dbt, tác vụ Spark, notebook phân tích, dashboard, dịch vụ ứng dụng và luồng kiểm tra chất lượng. Khi producer thay đổi cấu trúc hoặc ngữ nghĩa dữ liệu, việc pipeline chạy thành công **không có nghĩa** tất cả consumer vẫn đọc và hiểu dữ liệu đúng.

**Hợp đồng dữ liệu (data contract)** là thỏa thuận có thể kiểm tra giữa bên cung cấp và bên tiêu thụ về dữ liệu được công bố: trường, kiểu, ràng buộc, ý nghĩa nghiệp vụ, mức độ tươi mới, chất lượng, quyền truy cập, chủ sở hữu và trách nhiệm khi có thay đổi. Một hợp đồng hữu ích cần trả lời thêm ba câu hỏi:

1. **Phiên bản nào** đang được sử dụng và thay đổi nào khiến phiên bản cũ không còn tương thích?
2. **Thời gian chuyển tiếp** kéo dài bao lâu để consumer kịp nâng cấp, thử nghiệm và xác nhận?
3. **Khi nào, theo điều kiện nào**, producer được dừng hỗ trợ phiên bản cũ mà không gây gián đoạn ngoài dự kiến?

Nếu thiếu những quy tắc này, một lệnh đổi tên cột trong dbt hoặc Spark có thể làm dashboard hỏng, một thay đổi schema trên Kafka có thể khiến consumer không giải mã được sự kiện cũ, còn một thay đổi công thức tính KPI có thể gây sai số âm thầm dù không có lỗi kỹ thuật.

Bài học thuộc chương **Hợp đồng dữ liệu** và đặt trong phạm vi module `DATA_ENGINEERING`: kho dữ liệu, lakehouse, pipeline batch/streaming, điều phối, kiểm thử chất lượng, lineage và vận hành DataOps với dbt, Spark cùng các công cụ liên quan.

**Kết quả học tập:** sau bài này, người học có thể phân loại thay đổi, lựa chọn chiến lược đánh phiên bản, thiết kế khoảng thời gian chạy song song, lập chính sách deprecation có điểm dừng xác minh được và thực hiện phát hành an toàn trong CI/CD.

## 2. Phân biệt các loại phiên bản

Không nên đánh đồng **phiên bản hợp đồng** với phiên bản của mọi hệ thống có liên quan.

| Loại phiên bản | Đại diện cho điều gì? | Ví dụ | Có tự động bảo đảm tương thích cho consumer? |
| --- | --- | --- | --- |
| **Contract version** | Cam kết giao diện và ngữ nghĩa cung cấp dữ liệu | `commerce.orders.completed@2.0.0` | Không; cần chính sách và kiểm thử |
| **Schema version/ID** | Dạng biểu diễn cấu trúc cụ thể trong registry hoặc file schema | ID của Avro schema, JSON Schema revision | Không; schema mới có thể hợp lệ nhưng đổi nghĩa |
| **Dataset/table version** | Snapshot hoặc phiên bản dữ liệu/metadata vật lý trong hệ lưu trữ | Snapshot Iceberg, Delta table version | Không; thường phản ánh trạng thái vật lý |
| **Pipeline/release version** | Phiên bản mã biến đổi, đóng gói hoặc triển khai | Git commit, dbt project release, Spark job build | Không; một release có thể phục vụ nhiều contract |
| **API/event envelope version** | Phiên bản trên đường truyền hoặc tiêu đề bản ghi | Topic `orders.completed.v2`, header `schema_id` | Phụ thuộc vào cách consumer chọn decoder và quy tắc tương thích |

Một lần triển khai Spark có thể đổi cấu hình tối ưu mà **không đổi contract version**. Ngược lại, một lần đổi ý nghĩa trường từ “doanh thu đã trừ hoàn tiền” sang “doanh thu chưa trừ hoàn tiền” là thay đổi hợp đồng quan trọng, ngay cả khi kiểu cột vẫn là `DECIMAL(18,2)`.

Trong một tổ chức cần xác định **contract ID ổn định**, version, trạng thái vòng đời và cách ánh xạ hợp đồng sang tài sản được công bố. Mỗi môi trường `dev`, `staging`, `prod` có thể cùng dùng định nghĩa hợp đồng, nhưng việc triển khai, mốc phát hành và trạng thái consumer cần được theo dõi theo **môi trường thực tế**.

### Những thành phần tối thiểu của một hợp đồng có phiên bản

| Nhóm | Thông tin cần công bố |
| --- | --- |
| Danh tính | Contract ID, version, environment, asset/topic, producer |
| Giao diện | Tên cột/trường, kiểu, nullability, khóa, grain, định dạng, đơn vị |
| Ngữ nghĩa | Quy tắc tính toán, ý nghĩa giá trị, thời gian sự kiện, múi giờ |
| Chất lượng & vận hành | Freshness, tính đầy đủ, kiểm tra bất biến, SLO, xử lý sự cố |
| Governance | Owner, phân loại dữ liệu, chính sách truy cập và thời gian lưu |
| Tương thích | Kiểu thay đổi được cho phép, cách kiểm tra, dải phiên bản consumer được hỗ trợ |
| Vòng đời | `draft`, `active`, `deprecated`, `end_of_support`, `retired`, thông báo và mốc thời gian |
| Truy vết | Git commit, PR, schema registry ID, release và lineage liên quan |

Các nhãn trạng thái nêu trên là **một quy ước quản trị đề xuất**, không phải danh sách trạng thái bắt buộc của mọi công cụ.

## 3. Ví dụ xuyên suốt: hợp đồng đơn hàng đã hoàn tất

Giả sử một data product công bố dữ liệu đơn hàng qua bảng `mart.orders_completed_v1` cho BI và qua topic sự kiện cho một số consumer streaming. Dữ liệu được xử lý từ hệ thống giao dịch → ingestion → Spark chuẩn hóa trong lakehouse → dbt tạo mô hình phục vụ phân tích.

### Hợp đồng v1

| Trường | Kiểu logic | Ràng buộc | Ý nghĩa |
| --- | --- | --- | --- |
| `order_id` | String | Bắt buộc, duy nhất trong bảng snapshot | Mã đơn hàng |
| `completed_at` | Timestamp UTC | Bắt buộc | Thời điểm đơn hàng hoàn tất |
| `total_vnd` | Decimal(18,2) | Bắt buộc, không âm | **Giá trị ròng thực thu** của đơn sau chiết khấu, VND |

Grain của bảng là **một dòng cho một đơn hàng hoàn tất**. Với sự kiện streaming, nếu producer cho phép bản tin cập nhật hoặc phát lại, cần thêm event ID và quy tắc khử trùng theo đúng semantics sự kiện; không được suy ra rằng `order_id` luôn là duy nhất trên stream.

### Đề xuất hợp đồng v2

Nhóm sản phẩm muốn đặt tên rõ hơn và bổ sung thông tin chiết khấu:

| Trường | Kiểu logic | Ràng buộc | Ý nghĩa |
| --- | --- | --- | --- |
| `order_id` | String | Bắt buộc | Không đổi |
| `completed_at` | Timestamp UTC | Bắt buộc | Không đổi |
| `net_amount_vnd` | Decimal(18,2) | Bắt buộc, không âm | **Cùng ý nghĩa** với `total_vnd` ở v1 |
| `discount_vnd` | Decimal(18,2) | Có thể null | Chiết khấu nếu có dữ liệu nguồn; null nghĩa là chưa biết |

Hai điểm cần phân biệt:

- Bổ sung `discount_vnd` dạng **optional** có thể tương thích với consumer cũ nếu consumer chấp nhận trường lạ; không được tự gán `0` cho các lịch sử chưa biết giá trị chiết khấu.
- Xóa `total_vnd` và chỉ để lại `net_amount_vnd` là **breaking change** đối với consumer đang truy vấn theo tên cột cũ. Dù giá trị bằng nhau, contract v2 cần chiến lược chuyển tiếp.

Nếu v2 thay đổi cách tính tiền thay vì chỉ đổi tên, alias đơn giản không còn tương đương và phải thiết kế phép chuyển đổi, đối soát nghiệp vụ riêng.

## 4. Thiết kế chính sách phiên bản

### 4.1. Semantic Versioning là một lựa chọn, không phải tính năng tự động

Một quy ước phổ biến là `MAJOR.MINOR.PATCH`, ví dụ `1.4.2`:

- **MAJOR:** thay đổi không tương thích theo **hợp đồng đã công bố**: bỏ/đổi tên trường, đổi nghĩa KPI, siết ràng buộc gây lỗi với consumer hợp lệ, thay đổi khóa/grain, chuyển từ UTC sang giờ địa phương mà không có thỏa thuận.
- **MINOR:** bổ sung tương thích theo chính sách đã thỏa thuận: trường optional mới, metadata mô tả không phá vỡ xử lý, thông tin mở rộng mà consumer có thể bỏ qua.
- **PATCH:** sửa diễn giải hoặc triển khai nhưng không thay đổi giao diện và ngữ nghĩa đã cam kết; ví dụ sửa lỗi chính tả mô tả. Nếu “sửa bug” khiến số liệu đã công bố thay đổi ngoài mức dung sai, **không thể mặc nhiên** xem đó là PATCH.

Semantic Versioning nguyên gốc dành cho giao diện phần mềm; áp dụng cho data contract là **quy ước do nhóm thống nhất**. Trong thực tế có nhóm chọn `v1`, `v2` cho breaking changes và revision riêng cho schema. Quan trọng hơn định dạng số là định nghĩa rõ các mức độ thay đổi, người phê duyệt và kiểm tra tương thích.

### 4.2. Ma trận phân loại thay đổi

Bảng dưới là cách phân loại **mặc định để bắt đầu**. Quyết định cuối phụ thuộc vào loại dữ liệu, format, registry và hành vi consumer.

| Thay đổi | Rủi ro tiêu biểu | Mức version đề xuất |
| --- | --- | --- |
| Thêm trường optional, consumer cho phép unknown field | Thấp, nhưng cần xác nhận decoder | MINOR |
| Thêm cột vào bảng khi consumer dùng `SELECT *` theo vị trí | Có thể gây lỗi dù thay đổi “additive” | Xem là breaking cho consumer đó |
| Thêm trường bắt buộc không có default với dữ liệu cũ | Bản ghi cũ không đáp ứng schema mới | MAJOR hoặc migration có backfill |
| Đổi tên/xóa trường đang được dùng | Truy vấn/decoder cũ hỏng | MAJOR |
| Đổi kiểu `INT` → `BIGINT` | Có thể an toàn ở một số hệ, không đồng nhất mọi consumer | Kiểm tra compatibility cụ thể |
| Thu hẹp precision hoặc `nullable` → `not null` | Dữ liệu cũ có thể không hợp lệ | Có thể breaking; kiểm tra dữ liệu và contract |
| Đổi currency từ VND sang USD nhưng giữ kiểu Decimal | Số vẫn đọc được nhưng sai nghĩa | MAJOR |
| Đổi grain từ một dòng/đơn sang một dòng/mặt hàng | Tổng hợp và khóa bị thay đổi | MAJOR |
| Sửa mô tả mà không đổi cam kết | Tài liệu chính xác hơn | PATCH |
| Siết freshness từ 120 xuống 60 phút | Tăng nghĩa vụ producer, có thể cần hạ tầng | Đánh giá SLO và phê duyệt |
| Nới freshness từ 60 lên 120 phút | Consumer phụ thuộc cập nhật nhanh có thể bị ảnh hưởng | Xem là breaking về SLO |
| Thay đổi phân loại PII hoặc quyền đọc | Có thể gây lỗi truy cập hoặc vi phạm chính sách | Xử lý qua review governance và thông báo bắt buộc |

**Nguyên tắc:** schema compatibility chỉ trả lời một phần câu hỏi. Data contract còn có **semantic compatibility**, **behavioral compatibility** (freshness, completeness, ổn định khóa) và **access compatibility**.

### 4.3. Backward, forward và full compatibility

Các thuật ngữ này luôn phải gắn với **phiên bản reader và writer**:

- **Backward compatibility:** reader mới có thể đọc dữ liệu được ghi bởi writer cũ. Hữu ích khi dữ liệu lịch sử còn lưu hoặc streaming consumer cần replay bản ghi cũ.
- **Forward compatibility:** reader cũ có thể đọc dữ liệu do writer mới ghi. Hữu ích khi producer deploy trước các consumer.
- **Full compatibility:** cả hai hướng trên đều được hỗ trợ trong phạm vi phiên bản được xét.

Ví dụ writer v2 thêm một trường optional nhưng reader v1 từ chối trường lạ thì **không đạt forward compatibility** dù thay đổi trông có vẻ an toàn. Nếu reader v2 yêu cầu `discount_vnd` luôn có mặt nhưng lịch sử v1 không có, **không đạt backward compatibility**.

Schema registry có thể hỗ trợ các chế độ kiểm tra như `BACKWARD`, `FORWARD`, `FULL` hoặc kiểm tra theo chuỗi phiên bản trước đó (transitive), nhưng **định nghĩa chi tiết còn phụ thuộc** Avro, Protobuf, JSON Schema và sản phẩm cụ thể. Đừng suy từ tên mode rằng toàn bộ KPI, chất lượng hay cách giải nghĩa timestamp đã được bảo vệ.

Một quy tắc triển khai hữu ích:

```text
Producer version N+1
  -> kiểm tra reader hiện có còn đọc được dữ liệu mới không?
  -> kiểm tra reader mới có đọc được lịch sử/retained data không?
  -> kiểm tra nghĩa nghiệp vụ, chất lượng, bảo mật, SLO có giữ cam kết không?
  -> nếu một chiều thất bại: breaking change + kế hoạch chuyển tiếp.
```

## 5. Quy trình ra quyết định trước khi tăng phiên bản

Hãy bắt đầu từ **thay đổi thực tế** và **consumer thực tế**, không bắt đầu bằng việc chọn số version.

1. **Lập change proposal:** ghi lý do, các trường/ràng buộc thay đổi, schema trước/sau, migration và cách rollback.
2. **Tra cứu tác động:** lineage dbt/Spark, job đang chạy, usage query, dashboard, registry consumer và các kênh tích hợp ngoài nền tảng.
3. **Phân loại:** additive/breaking theo từng loại consumer; đánh giá rủi ro ngữ nghĩa và SLO.
4. **Chọn đường nâng cấp:** in-place additive, xuất bản song song v1/v2, adapter/view, topic mới hoặc data product mới.
5. **Thỏa thuận thời hạn:** consumer owner xác nhận lead time, khả năng test, yêu cầu replay/backfill và lịch phát hành.
6. **Chọn exit criteria:** chuẩn bị cách đo không còn consumer lệ thuộc bản cũ, kiểm tra data parity, phê duyệt gỡ bỏ.
7. **Công bố chính sách:** cập nhật hợp đồng, trạng thái, changelog và runbook trước triển khai.

Ví dụ với `total_vnd` → `net_amount_vnd`, nếu hai trường đồng nghĩa và có thể giữ song song trong một bảng, producer có thể thêm `net_amount_vnd` trước rồi xóa `total_vnd` ở một major release sau. Nếu việc giữ cả hai làm dễ nhầm lẫn hoặc format/topic không cho phép thay đổi an toàn, xuất bản **hai endpoint phiên bản hóa** là cách rõ ràng hơn.

### Các chiến lược phát hành

| Chiến lược | Khi phù hợp | Điều kiện/đổi lại |
| --- | --- | --- |
| **Additive evolution** trên cùng asset | Consumer chịu được trường mới; nghĩa cũ không đổi | Kiểm tra decoder, `SELECT *`, schema registry |
| **Expand → migrate → contract** | Có thể giữ cột cũ và mới trong một giai đoạn | Cần test tính nhất quán và thời hạn bỏ cột |
| **Parallel publication** v1/v2 | Breaking change lớn, consumer nâng cấp khác thời điểm | Chi phí chạy/kiểm tra hai giao diện, kiểm soát parity |
| **Compatibility view/adapter** | Có phép ánh xạ rõ ràng, không mất nghĩa | Adapter phải được kiểm thử và giám sát |
| **Versioned topic/stream** | Event consumer cần tách schema hoặc semantics | Theo dõi dual publish, offset, replay, key, deduplication |
| **Hard cutover** | Toàn bộ consumer do một nhóm kiểm soát và có thời gian dừng được phê duyệt | Rủi ro cao hơn; cần chứng minh không còn phụ thuộc |

Việc chọn cách nào phải phản ánh **khả năng tương thích**, độ lớn thay đổi, độ trễ cho phép và mức độ kiểm soát consumer.

## 6. Khai báo chính sách vòng đời ngay trong hợp đồng

Ví dụ YAML dưới đây là **định dạng minh họa do nhóm tự xây dựng**, không phải schema bắt buộc của dbt, Spark, một schema registry hay tiêu chuẩn data contract cụ thể. Các trường phải được ánh xạ bằng bộ kiểm tra và công cụ catalog của tổ chức.

```yaml
contract_id: commerce.orders.completed
version: 2.0.0
lifecycle_status: active
environment: prod
asset: warehouse.mart.orders_completed_v2
producer:
  owner: team-data-commerce
  support_group: data-platform-operations

semantics:
  grain: one_row_per_completed_order
  timezone: UTC
  currency: VND
  description: "Giá trị ròng thực thu sau chiết khấu của từng đơn hoàn tất"

schema:
  - name: order_id
    type: string
    nullable: false
    unique_in_snapshot: true
  - name: completed_at
    type: timestamp
    timezone: UTC
    nullable: false
  - name: net_amount_vnd
    type: decimal(18,2)
    nullable: false
    minimum: 0
  - name: discount_vnd
    type: decimal(18,2)
    nullable: true

service_levels:
  freshness_minutes: 60
  availability_target: "99.9% per calendar month"

compatibility:
  strategy: parallel_publication
  replaces: "1.4.0"
  old_asset: warehouse.mart.orders_completed_v1

transition:
  announced_at: "2027-03-01T00:00:00Z"
  parallel_publish_from: "2027-03-08T00:00:00Z"
  planned_end_of_support: "2027-05-31T23:59:59Z"
  removal_requires:
    - all_registered_consumers_approved
    - no_verified_v1_reads_in_observation_window
    - parity_and_replay_tests_passed
    - rollback_plan_approved

governance:
  classification: internal
  changelog_ref: "CHANGELOG: orders_completed contract v2"
  runbook_ref: "RUNBOOK: commerce orders dataset"
```

Trong ví dụ, chuỗi thời gian đều dùng UTC để tránh nhầm múi giờ; những ngày tháng chỉ là **tình huống học tập giả định**. Các biểu thức như `unique_in_snapshot`, `availability_target` và `removal_requires` **chưa có hiệu lực tự động** nếu CI/CD hoặc công cụ quản trị chưa xử lý chúng.

Thực tế có thể tách riêng file định nghĩa v1 và v2; file policy vòng đời có thể tham chiếu đến cả hai. Không nên chỉnh sửa hợp đồng v1 đã phát hành theo cách khiến consumer không còn truy vết được lời cam kết cũ. Các thay đổi metadata hoặc sự cố cần để lại audit trail.

## 7. Thiết kế thời gian chuyển tiếp (migration/grace period)

**Thời gian chuyển tiếp** là khoảng v1 và v2 cùng được hỗ trợ hoặc có cơ chế tương thích được cam kết, giúp consumer nâng cấp mà không phải ngừng hoạt động ngay. Đây là một **cam kết vận hành** chứ không chỉ là ngày trong tài liệu.

Một khoảng thời gian đủ dài phải xét:

- **Thời gian phát hành consumer:** chu kỳ deploy, phê duyệt nghiệp vụ, UAT, phụ thuộc nhà cung cấp ngoài.
- **Độ trễ dữ liệu:** job tuần/tháng, dữ liệu đến muộn, kiểm thử backfill và ngày khóa sổ.
- **Streaming:** thời gian giữ message trong log, khả năng replay, consumer lag và thời điểm schema cũ có thể còn xuất hiện.
- **Phạm vi sử dụng:** dashboard chạy định kỳ, công việc thủ công ít xuất hiện trong query logs, notebook lưu trữ, extract gửi đối tác.
- **Chi phí hai phiên bản:** tài nguyên dual-write, lưu trữ, chất lượng, quan sát và hỗ trợ sự cố.
- **Mức nghiêm trọng khi hỏng:** báo cáo tài chính hoặc dữ liệu bảo mật thường cần kiểm soát chặt hơn thử nghiệm nội bộ.

Có thể lấy **thời hạn tối thiểu do tổ chức quy định** rồi tăng lên theo consumer chậm nhất đã được xác nhận. Ví dụ, chính sách nội bộ chọn thông báo trước ít nhất 60 ngày cho hợp đồng production quan trọng; đây **không phải tiêu chuẩn chung** cho tất cả hệ thống.

### Một lịch chuyển tiếp mẫu

Giả định nhóm lên kế hoạch cho v2 của `orders_completed`:

| Mốc UTC (giả định) | Trạng thái | Việc bắt buộc |
| --- | --- | --- |
| **01/03/2027** | `announced` cho thay đổi v2 | Công bố contract diff, danh sách consumer, rủi ro và mốc dự kiến |
| **08/03/2027** | v2 `active`; v1 `deprecated` nhưng còn hoạt động | Bắt đầu parallel publish, dashboard parity, hướng dẫn migration |
| **07/04/2027** | Review chuyển đổi lần 1 | Consumer xác nhận tiến độ; xử lý lệch dữ liệu, lỗi decode và lịch backfill |
| **07/05/2027** | Review chuyển đổi lần 2 | Kiểm tra telemetry truy cập v1 và toàn bộ owner đã phản hồi |
| **31/05/2027** | **Dự kiến** hết hỗ trợ v1 | Chỉ quyết định retire khi exit criteria đạt; nếu chưa đạt phải gia hạn có owner |
| **Sau khi retire** | v1 không còn phục vụ traffic mới | Lưu tài liệu lịch sử, schema, changelog và bằng chứng kiểm toán theo chính sách |

Với các mốc trên, khoảng chạy song song từ 08/03 đến hết 31/05 xấp xỉ **85 ngày**. Không được coi ngày dự kiến như lệnh tự động ngắt phiên bản cũ nếu tiêu chí an toàn chưa đạt.

### Những điều phải định nghĩa trong khoảng chạy song song

1. **Bên nào chịu trách nhiệm tính đúng v1 và v2?** Owner phải rõ cho mỗi asset và kỳ trực.
2. **Có backfill lịch sử v2 không?** Nếu có, chốt mốc bắt đầu, giới hạn dữ liệu và xử lý sửa/hoàn tiền muộn.
3. **Trường nào được đối soát?** Ví dụ `v1.total_vnd = v2.net_amount_vnd` theo `order_id`, đồng thời khớp số dòng, khóa và timestamp.
4. **Mức lệch nào được chấp nhận?** Với phép đổi tên không thay ngữ nghĩa và cùng precision, yêu cầu số tiền khớp chính xác theo từng khóa (trừ trường hợp có quy tắc làm tròn được phê duyệt).
5. **Consumer chuyển bằng cách nào?** Có URL/topic/table đích, tài liệu field mapping, mã mẫu, kiểm thử và điểm liên hệ.
6. **Quan sát truy cập ra sao?** Query logs, registry subscriber, ACL, dashboard lineage và xác nhận từ owner. Không có log trong 7 ngày **không chứng minh** job chạy theo tháng đã ngừng dùng.
7. **Điều gì xảy ra khi v2 lỗi?** Có thể tạm giữ v1, dừng cutover, rollback hoặc khôi phục từ checkpoint; cần xác định thao tác phù hợp với giao diện từng hệ.

## 8. Chính sách ngừng hỗ trợ (deprecation & end-of-support)

Các trạng thái nên được công bố nhất quán:

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Active: Review và phát hành
    Active --> Deprecated: Thông báo thay thế
    Deprecated --> EndOfSupport: Exit criteria đạt / được phê duyệt
    EndOfSupport --> Retired: Ngừng cấp dữ liệu hoặc đóng endpoint
    Deprecated --> Active: Gia hạn hoặc hủy kế hoạch deprecate
    Retired --> [*]
```

- **Draft:** chưa cam kết hỗ trợ cho consumer production.
- **Active:** được công bố và giám sát theo hợp đồng.
- **Deprecated:** vẫn có thể sử dụng trong thời hạn hỗ trợ, nhưng khuyến nghị chuyển; hạn chế onboarding consumer mới.
- **End of support:** hết cam kết bảo trì/giải đáp theo chính sách. Quyết định này phải công bố **điều gì xảy ra với dữ liệu và quyền truy cập**; không tự suy nghĩa là lập tức xóa bảng.
- **Retired:** endpoint hoặc tài sản không còn phục vụ hoạt động mới; thông tin lịch sử vẫn có thể phải giữ theo retention và kiểm toán.

Nếu tổ chức không tách `end_of_support` khỏi `retired`, phải diễn đạt rõ trong policy để consumer hiểu chính xác **ngày không còn hỗ trợ** và **ngày ngừng phục vụ**.

### Một chính sách deprecation có thể thực thi

| Thành phần | Quy định cần có |
| --- | --- |
| Đối tượng | Contract ID, phiên bản, bảng/topic/endpoint liên quan, môi trường |
| Lý do | Breaking change, lỗi ngữ nghĩa, chi phí duy trì, thay đổi chính sách |
| Thay thế | Phiên bản đích và hướng dẫn ánh xạ field, xử lý null/giá trị mặc định |
| Thông báo | Kênh công bố, thời điểm thông báo, consumer owner, lịch nhắc |
| Cam kết song song | Những tính năng, chất lượng, độ trễ và hỗ trợ lỗi v1 còn được duy trì |
| Điều kiện kết thúc | Consumer ack, không còn phụ thuộc được xác minh, test parity, kế hoạch rollback |
| Ngoại lệ | Người phê duyệt gia hạn, deadline mới, chi phí và giới hạn hỗ trợ |
| Bảo mật | Thời hạn thu hồi quyền, ngừng kết nối cũ, retention dữ liệu và metadata |
| Truy vết | PR, issue, sự kiện deployment, telemetry, biên bản phê duyệt |

**Quy tắc gỡ bỏ quan trọng:** trạng thái `deprecated` không đồng nghĩa producer được xóa dữ liệu lúc nào cũng được. Khi chưa có bằng chứng consumer đã chuyển hoặc chưa có phương án chấp nhận rủi ro được phê duyệt, cần **giữ dịch vụ hoặc gia hạn minh bạch**.

Đôi khi bắt buộc đóng giao diện cũ gấp vì sự cố bảo mật hoặc nghĩa vụ pháp lý. Khi đó áp dụng quy trình ngoại lệ/khẩn cấp đã được tổ chức phê duyệt; không cố duy trì thời hạn chuyển tiếp bằng mọi giá.

## 9. Thực hiện thay đổi trong batch, warehouse và dbt

### 9.1. Expand → migrate → contract với bảng SQL

Với ví dụ đổi `total_vnd` thành `net_amount_vnd`, một cách triển khai là duy trì hai bảng/view trong giai đoạn chuyển tiếp:

```sql
-- Minh họa trên hệ SQL có cú pháp CREATE OR REPLACE VIEW tương thích.
-- Bảng nền đã chuẩn hóa có net_amount_vnd đúng nghĩa nghiệp vụ.
CREATE OR REPLACE VIEW mart.orders_completed_v2 AS
SELECT
    order_id,
    completed_at,
    net_amount_vnd,
    discount_vnd
FROM mart.orders_completed_base;

CREATE OR REPLACE VIEW mart.orders_completed_v1 AS
SELECT
    order_id,
    completed_at,
    net_amount_vnd AS total_vnd
FROM mart.orders_completed_base;
```

Cú pháp tạo view phụ thuộc engine, nên cần điều chỉnh theo warehouse/lakehouse sử dụng. Trong trường hợp này, `total_vnd` và `net_amount_vnd` được định nghĩa là **giá trị ròng cùng nghĩa**, nên ánh xạ không gây thay đổi số liệu.

Lợi ích của view là một dữ liệu nền có thể phục vụ hai giao diện, giảm nguy cơ hai pipeline tính số tiền khác nhau. Nhưng view không giải quyết được mọi breaking change: nếu v2 đổi grain, loại bỏ lịch sử hoặc thay cách tính tiền, cần thiết kế tầng chuyển đổi riêng và kiểm thử hợp đồng.

Một phép đối soát khái niệm (SQL có thể cần chỉnh theo dialect):

```sql
SELECT
    COALESCE(v1.order_id, v2.order_id) AS order_id,
    v1.total_vnd,
    v2.net_amount_vnd
FROM mart.orders_completed_v1 AS v1
FULL OUTER JOIN mart.orders_completed_v2 AS v2
    ON v1.order_id = v2.order_id
WHERE v1.order_id IS NULL
   OR v2.order_id IS NULL
   OR v1.total_vnd IS DISTINCT FROM v2.net_amount_vnd;
```

Kết quả mong muốn là **0 dòng sai lệch** nếu hai bảng có cùng phạm vi lịch sử và cách tính. `IS DISTINCT FROM` là phép so sánh xử lý `NULL` ở một số hệ SQL; nếu engine không hỗ trợ, thay bằng biểu thức tương đương. Trước khi tin vào kết quả join, cần kiểm tra **tính duy nhất của khóa** ở từng bảng để tránh nhân bản dòng làm sai phép đối chiếu.

### 9.2. Vai trò của dbt

Có thể dùng dbt để:

- Quản lý model, nguồn và mô tả cột cùng phiên bản mã nguồn.
- Kiểm tra kiểu/định nghĩa cột bằng **model contract** khi adapter và kiểu materialization hỗ trợ.
- Dùng phiên bản model và cơ chế chọn phiên bản nếu phù hợp với phiên bản dbt đang chạy.
- Kiểm thử `not_null`, `unique`, accepted values, quy tắc nghiệp vụ và đối soát.
- Tạo artifact/lineage để phân tích consumer downstream.

Ví dụ kiểm thử metadata v2 ở mức mô hình (kiểu SQL và tùy chọn adapter cần điều chỉnh):

```yaml
version: 2

models:
  - name: orders_completed_v2
    description: "Một dòng trên mỗi đơn hàng hoàn tất, tiền ròng bằng VND."
    config:
      contract:
        enforced: true
    columns:
      - name: order_id
        data_type: varchar
        description: "Mã đơn hàng."
        data_tests:
          - not_null
          - unique
      - name: completed_at
        data_type: timestamp
        description: "Thời điểm hoàn tất theo UTC."
        data_tests:
          - not_null
      - name: net_amount_vnd
        data_type: decimal(18,2)
        description: "Giá trị ròng thực thu sau chiết khấu, VND."
        data_tests:
          - not_null
      - name: discount_vnd
        data_type: decimal(18,2)
        description: "Chiết khấu; null là chưa có dữ liệu."
```

Đây là ví dụ tài liệu và khai báo **tại tầng dbt**. Tùy adapter, `varchar`, `timestamp`, `decimal(18,2)`, constraint và khả năng thực thi của model contract khác nhau; cần đối chiếu tài liệu phiên bản cài đặt và thử trên CI. Kiểm tra `not_null`/`unique` từ data tests cũng **khác** với việc database tự enforce constraint.

Dù model contract bật `enforced: true`, điều đó **không tự động kiểm tra** freshness, ý nghĩa số tiền, quyền truy cập hoặc kế hoạch deprecation. Những phần đó cần kiểm thử/quy trình bổ sung.

### 9.3. Batch backfill và dữ liệu lịch sử

Khi v2 cần backfill, phải trả lời:

- Bắt đầu từ ngày nào, dùng snapshot hoặc nguồn nào để tái tạo?
- Dữ liệu muộn, đơn hoàn tiền, correction và bản ghi xóa được xử lý thế nào?
- Có giữ chính xác đơn vị, múi giờ và quy tắc làm tròn của v1 không?
- Trong lúc backfill, consumer có thể thấy một phần dữ liệu chưa đồng bộ không?
- Cách xác nhận **toàn bộ phạm vi** đã chuyển xong: số lượng, khóa, aggregate, phân phối và khoảng thời gian?

Đối với bảng lớn, nên chạy backfill theo partition/window có checkpoint và cơ chế chạy lại an toàn. `MERGE`/upsert phải dùng đúng khóa nghiệp vụ và quy tắc phiên bản bản ghi. Khi cutover, cần **mốc dữ liệu nhất quán** để không so sánh v1 lúc 10:00 với v2 lúc 10:15 rồi kết luận sai.

## 10. Thực hiện thay đổi trên streaming và Spark

Streaming khó hơn batch vì có ba trục thời gian: producer mới được triển khai, consumer cũ được nâng cấp và **bản ghi lịch sử còn tồn tại trong log**.

Một thứ tự triển khai an toàn thường là:

1. Công bố schema/contract v2 và đảm bảo reader v2 có thể nhận dạng bản ghi cũ nếu dùng cùng topic và cần replay.
2. Thử nghiệm producer + consumer trên môi trường staging bằng cả bản ghi cũ/mới và tình huống field thiếu/null.
3. Nếu thay đổi breaking, cân nhắc topic riêng `orders.completed.v2`; publish song song theo chính sách rõ ràng.
4. Gắn schema ID/version và event identity phù hợp với serializer, không tự suy luận schema dựa trên giá trị của trường.
5. Giám sát consumer lag, lỗi deserialize, message không xử lý được, dead-letter queue và sai lệch nghiệp vụ giữa hai phiên bản.
6. Chỉ dừng v1 sau khi consumer đã chuyển và thời hạn giữ/replay dữ liệu cũ được xử lý.

### Ví dụ Spark chuẩn hóa hai giao diện

Đoạn PySpark minh họa trường hợp **chỉ đổi tên, không đổi nghĩa**, đầu vào đã có `net_amount_vnd` là kiểu decimal và `completed_at` chuẩn UTC:

```python
from pyspark.sql import functions as F

# base_df: một dòng trên mỗi order_id, đã chuẩn hóa giá trị tiền.
v2_df = base_df.select(
    "order_id",
    "completed_at",
    "net_amount_vnd",
    "discount_vnd",
)

v1_df = base_df.select(
    "order_id",
    "completed_at",
    F.col("net_amount_vnd").alias("total_vnd"),
)

# Việc ghi v1/v2 cần idempotency, checkpoint, quản lý retry
# và chính sách commit nhất quán với sink được sử dụng.
```

Đoạn mã chỉ mô tả transformation, **không phải pipeline streaming hoàn chỉnh**. Nếu đưa v1 và v2 vào hai sink riêng, không thể giả định hai lệnh ghi sẽ commit nguyên tử xuyên hệ thống. Với sự kiện kinh doanh quan trọng, cần thiết kế event ID ổn định, cơ chế retry/deduplication, quan sát lag và cách đối soát số lượng/giá trị qua hai nhánh.

### Những tình huống đặc biệt của streaming

| Tình huống | Tác động | Thiết kế xử lý |
| --- | --- | --- |
| Consumer v2 replay event v1 | Thiếu trường mới hoặc schema decoder khác | Reader tương thích, schema resolution/default hoặc adapter được kiểm tra |
| Writer mới phát trường bắt buộc | Consumer cũ có thể parse lỗi | Tách topic hoặc giai đoạn chuyển tiếp với schema phù hợp |
| Event bị phát lại khi dual publish | Có thể đếm doanh thu hai lần | ID ổn định; dedup theo domain key/event ID, chính sách at-least-once rõ ràng |
| Late event sau cutover | Dữ liệu v1 vẫn xuất hiện hoặc đến muộn | Retention/replay policy, watermark và deadline rõ ràng |
| Thay event key | Ảnh hưởng partition ordering và stateful processing | Đánh giá như breaking change, không chỉ đổi schema value |
| Stateful Spark job đổi schema state/checkpoint | Job có thể không khởi động lại tương thích | Kiểm tra phương án migration state/checkpoint trước deploy |

Không nên xóa topic v1 ngay khi metrics lag bằng 0: một consumer chạy theo kỳ hoặc hệ thống tạm dừng có thể không xuất hiện tại thời điểm kiểm tra. Kết hợp telemetry với danh sách consumer và xác nhận trách nhiệm.

## 11. Tích hợp versioning và deprecation vào DataOps/CI/CD

Một quy trình phát hành có thể được thiết kế như sau:

```mermaid
flowchart TD
    A["PR: Contract diff + schema + changelog"] --> B{"Thay đổi breaking?"}
    B -- "Không" --> C["Kiểm tra compatibility và data tests"]
    B -- "Có" --> D["Impact analysis + migration + policy sign-off"]
    D --> C
    C --> E{"CI pass?"}
    E -- "Không" --> F["Sửa hợp đồng hoặc mã nguồn"]
    F --> A
    E -- "Có" --> G["Deploy canary/staging"]
    G --> H["Đối soát data + lag + freshness + quyền truy cập"]
    H --> I{"Đạt tiêu chí phát hành?"}
    I -- "Không" --> J["Giữ phiên bản cũ, rollback hoặc sửa"]
    J --> A
    I -- "Có" --> K["Công bố bản mới, theo dõi migration"]
    K --> L{"Exit criteria v1 đạt?"}
    L -- "Không" --> M["Gia hạn / xử lý consumer còn phụ thuộc"]
    M --> L
    L -- "Có" --> N["Phê duyệt end-of-support và retire"]
```

### Các cổng kiểm soát cụ thể

**Trước merge (CI):**

- File contract có ID, version, owner, trạng thái và thông tin change log hợp lệ.
- So sánh schema với bản đã phát hành; có phân loại breaking/additive.
- Với breaking change: có major version mới hoặc migration tương thích được phê duyệt, có danh sách consumer và lịch transition.
- Chạy test dữ liệu: khóa, nullability, phạm vi, business invariants, freshness tùy môi trường.
- Kiểm tra consumer-driven contract test cho những consumer trọng yếu, nếu tổ chức có duy trì bộ test.
- Rà soát PII, retention và permission khi data shape thay đổi.

**Khi triển khai (CD):**

- Gắn contract version với Git SHA, build ID, môi trường và asset/topic thực tế.
- Deploy theo thứ tự reader/writer phù hợp với mode compatibility.
- Quan sát canary, tỷ lệ lỗi, data parity và sự kiện lineage; có người chịu trách nhiệm rollback.
- Đồng bộ catalog và tài liệu với **trạng thái deploy thành công**, không chỉ trạng thái PR đã merge.

**Trong transition (runtime):**

- Theo dõi consumer theo ID/owner, phiên bản đang dùng, last-seen và lịch nâng cấp.
- Giám sát cả hai sản phẩm v1/v2: dữ liệu mới, độ trễ, số dòng, test, schema và sự cố.
- Mọi thay đổi deadline phải có lý do, phê duyệt và thông báo lại cho consumer.

**Khi retire:**

- Xác minh exit criteria bằng bằng chứng có thời điểm.
- Snapshot/backup và retention theo chính sách; thu hồi endpoint/quyền không còn cần thiết.
- Đóng cảnh báo, pipeline và hạ tầng v1 theo kế hoạch được duyệt.
- Giữ lịch sử hợp đồng, tài liệu migration, changelog và kết quả phê duyệt.

### Minh họa một kiểm tra chính sách trong CI

Thay vì phụ thuộc vào một công cụ cụ thể, có thể định nghĩa các điều kiện logic:

```text
IF production_contract_changed:
    validate_schema_and_semantics()
    verify_owner_and_changelog()
    compare_against_last_published_contract()

    IF change_is_breaking:
        require_new_major_version_or_approved_compatibility_plan()
        require_consumer_inventory()
        require_migration_guide_and_notice_dates()
        require_deprecation_exit_criteria()

    run_producer_tests()
    run_registered_consumer_contract_tests()

BLOCK_MERGE_IF any_required_gate_failed
```

Đây là pseudocode chính sách. Trong triển khai thật, cần phân biệt lỗi có thể tự động phát hiện (kiểu dữ liệu, nullability, khóa) với thay đổi ngữ nghĩa phải có **human review** (định nghĩa doanh thu, quy tắc làm tròn, chuyển múi giờ). Không nên tuyên bố chỉ một schema diff đã chứng minh “không breaking”.

## 12. Làm sao biết được phiên bản cũ đã có thể ngừng hỗ trợ?

**Không có read log** chỉ là một tín hiệu. Để kết luận đã an toàn, cần kết hợp nhiều loại bằng chứng:

| Nguồn bằng chứng | Có thể chứng minh | Không thể chứng minh độc lập |
| --- | --- | --- |
| Lineage từ dbt/BI | Phụ thuộc được khai báo giữa model và dashboard | Notebook thủ công hoặc query ngoài hệ quản lý |
| Query/access logs | Consumer thực sự đọc asset trong cửa sổ quan sát | Job hiếm chạy; bên nhận file sau khi export |
| Registry consumer/chủ sở hữu | Danh sách hệ thống và người chịu trách nhiệm | Consumer ngầm không được đăng ký |
| Consumer acknowledgement | Owner xác nhận đã chuyển và test | Runtime có thực sự chuyển hết hay chưa |
| CI integration tests | Reader mới/producer mới tương tác đúng ở mẫu thử | Đầy đủ hành vi khi tải cao hoặc dữ liệu ngoại lệ |
| Data parity/reconciliation | Hai giao diện cho kết quả như cam kết trên phạm vi đã test | Consumer đã bỏ version cũ |
| Observability | Lỗi, freshness, backlog, lag và độ ổn định | Ý nghĩa nghiệp vụ chuẩn xác nếu thiếu kiểm thử semantics |

Một bộ **exit criteria** thực tế cho v1:

1. 100% consumer đã đăng ký phản hồi bằng người chịu trách nhiệm; các trường hợp không phản hồi được phân loại và xử lý theo quy trình ngoại lệ.
2. Không còn truy vấn/sự kiện phụ thuộc v1 trong **cửa sổ quan sát bao phủ chu kỳ chạy dài nhất** đã biết, kể cả job theo tháng nếu có.
3. Các test correctness, parity, freshness, replay (nếu streaming) và governance đạt ngưỡng công bố.
4. Không còn sự cố nghiêm trọng chưa giải quyết liên quan đến v2.
5. Có kế hoạch phục hồi/rollback phù hợp, và owner phê duyệt việc retire.
6. Đã thông báo ngày dừng cuối cùng, lưu bằng chứng và cập nhật catalog.

Tỷ lệ 100%, thời gian quan sát và mức ngưỡng cụ thể là **chính sách tổ chức tự chọn**, không phải yêu cầu cứng của ngành. Với hệ thống không xác định được toàn bộ consumer, phải mô tả rõ rủi ro còn lại trước khi quyết định dừng hỗ trợ.

## 13. Rollback, hotfix và ngoại lệ sau khi công bố v2

Kế hoạch rollback phải được chuẩn bị **trước** khi cutover. Với bảng/view có phép ánh xạ một-một, có thể chuyển consumer trở lại v1 trong thời gian v1 được duy trì; với dữ liệu streaming hoặc thay đổi grain, rollback thường phức tạp hơn.

Các tình huống cần phân biệt:

- **v2 có lỗi triển khai nhưng contract không đổi:** sửa mã, hotfix trong cùng contract version nếu kết quả vẫn giữ cam kết; ghi lại release/version pipeline.
- **v2 có lỗi ngữ nghĩa:** thông báo consumer, cô lập khoảng dữ liệu sai, kiểm tra có cần version mới hay sửa số liệu và lập kế hoạch backfill.
- **v2 làm mất dữ liệu hoặc ghi trùng:** ngừng publish sai, khôi phục từ nguồn/checkpoint và khử trùng bằng khóa phù hợp; không đơn giản ghi lại toàn bộ event nếu consumer có side effect.
- **v1 cần tiếp tục hỗ trợ quá hạn:** gia hạn có owner, lý do, ngày mới và phạm vi hỗ trợ; không âm thầm để trạng thái `deprecated` vô thời hạn.
- **phiên bản cũ có lỗ hổng bảo mật:** ưu tiên quy trình an toàn khẩn cấp, thông báo downstream và đánh giá nghĩa vụ pháp lý/tuân thủ.

Khi một schema v2 đã được phát hành tới các consumer ngoài nhóm, **không tùy tiện sửa nội dung của cùng một phiên bản** để thay đổi cam kết. Nếu thay đổi lớn, xuất bản phiên bản tiếp theo và cập nhật lịch di trú.

### Một runbook ngắn khi cutover thất bại

```text
Trigger:
  - consumer error rate vượt ngưỡng đã thỏa thuận
  - parity v1/v2 sai
  - dữ liệu thiếu, trùng hoặc vượt freshness SLO

Actions:
  1. Dừng mở rộng traffic sang v2; giữ run/offset/log làm bằng chứng.
  2. Kiểm tra ảnh hưởng theo consumer và cửa sổ thời gian.
  3. Nếu an toàn, chuyển consumer về v1 hoặc tắt nhánh publish v2.
  4. Nếu đã ghi dữ liệu sai: lập kế hoạch sửa/backfill có idempotency.
  5. Chạy lại contract tests, reconcile và xác nhận từ consumer.
  6. Cập nhật incident, contract changelog và lịch chuyển tiếp.

Exit:
  - producer và consumer ổn định theo SLO
  - dữ liệu được đối soát
  - owner xác nhận bước phát hành tiếp theo
```

## 14. Những lỗi thiết kế phổ biến

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ tăng version khi schema đổi kiểu | Thay nghĩa KPI không được báo breaking | Review semantics, grain, đơn vị, quality/SLO |
| Tưởng thêm cột luôn tương thích | `SELECT *` hoặc strict decoder hỏng | Consumer-driven tests và compatibility theo format |
| Thay tên cột trong cùng version mà không có transition | Dashboard/SQL job thất bại | Expand-migrate-contract hoặc parallel publication |
| Lấy ngày deprecation làm ngày xóa ngay | Consumer chưa sẵn sàng bị ngắt | Tách trạng thái, cam kết grace period và exit criteria |
| Chỉ dựa trên query logs 7 ngày | Bỏ sót consumer chạy tháng hoặc xuất file | Inventory + lineage + logs đủ chu kỳ + owner ack |
| Dual publish nhưng không kiểm tra parity | Hai phiên bản báo số khác nhau | Reconciliation theo khóa, thời gian và logic nghiệp vụ |
| Bỏ qua event replay | Reader mới không đọc được bản tin cũ | Kiểm thử schema lịch sử, retention và migration state |
| Không gắn contract với release thực tế | Không xác định được phiên bản nào đang chạy | Ghi contract ID/version, Git SHA, environment, run ID |
| Gia hạn deprecation không có owner | Phiên bản cũ tồn tại vô thời hạn | Deadline, người phê duyệt, chi phí và kế hoạch mới |
| Tin rằng nhãn PII trong contract tự chặn truy cập | Dữ liệu nhạy cảm vẫn có thể bị đọc | Enforce quyền tại storage/engine/transport |
| Xóa tài liệu v1 khi retire | Mất khả năng audit và diễn giải dữ liệu lịch sử | Giữ contract/changelog theo retention được phê duyệt |

## 15. Bài thực hành: lập kế hoạch ngừng hỗ trợ contract v1

### Đề bài

Một nhóm Data Engineering quản lý bảng `warehouse.mart.orders_completed_v1` và topic `orders.completed.v1`. Hợp đồng hiện tại có `order_id`, `completed_at` (UTC), `total_vnd` (giá trị thực thu sau chiết khấu, Decimal(18,2), bắt buộc). Hợp đồng v2 được đề xuất đổi `total_vnd` thành `net_amount_vnd` **cùng ngữ nghĩa** và thêm `discount_vnd` optional. Giả định không thay đổi grain; SQL lịch sử của một số consumer vẫn tham chiếu `total_vnd`.

Thông tin giả định đã được thu thập:

| Consumer | Cách sử dụng | Lịch chạy/điều kiện | Kế hoạch chuyển v2 |
| --- | --- | --- | --- |
| Dashboard tài chính A | Đọc bảng v1 | Hằng ngày | Dự kiến xong 10/04/2027 |
| Báo cáo đối soát B | Đọc bảng v1 | Ngày khóa sổ cuối tháng | Dự kiến xong 10/05/2027 |
| Spark streaming C | Đọc topic v1, có thể replay dữ liệu 7 ngày | Liên tục | Dự kiến xong 20/05/2027 |
| Notebook D | Đọc bảng v1 | Chạy thủ công, chưa rõ tần suất | **Chưa xác định owner** |

Producer dự kiến công bố thay đổi ngày **01/03/2027**, bắt đầu xuất bản song song v1/v2 ngày **08/03/2027** và muốn dừng v1 lúc **23:59:59 UTC ngày 31/05/2027**. Trên bản dữ liệu mẫu, ba khóa có giá trị v1 `total_vnd` lần lượt là **100000.00, 240000.00, 0.00 VND**; v2 `net_amount_vnd` cần bằng chính xác các giá trị tương ứng.

**Yêu cầu:**

1. Phân loại việc đổi tên, thêm trường và chọn mức contract version.
2. Giải thích backward/forward compatibility cần kiểm tra cho bảng và streaming; nêu ít nhất một failure mode nếu chỉ dựa vào schema.
3. Chọn chiến lược phát hành và viết lịch migration/deprecation có mốc thông báo, kiểm thử, đánh giá và điều kiện retire.
4. Đề xuất ít nhất năm kiểm tra kỹ thuật/kinh doanh cho CI và giai đoạn chạy song song.
5. Cho biết liệu ngày 31/05/2027 có đủ điều kiện ngừng hỗ trợ v1 hay chưa khi notebook D chưa có owner.
6. Nêu hành động nếu ngày 28/05/2027 phát hiện streaming consumer C vẫn đọc topic v1, dù chủ sở hữu báo đã chuyển v2.
7. Đề xuất cách thu thập bằng chứng để sau này kiểm toán được quyết định retire.

### Gợi ý tự đối chiếu

- **Phân loại:** đổi tên/xóa `total_vnd` là breaking đối với consumer v1; thêm `discount_vnd` optional thường có thể là additive nếu decoder chấp nhận; đề xuất v2 major với mapping cột rõ ràng.
- **Tương thích:** reader cũ có thể lỗi khi trường cũ biến mất; reader mới cần kiểm tra dữ liệu lịch sử hoặc replay chưa có `discount_vnd`; schema hợp lệ vẫn có thể sai số tiền hoặc múi giờ.
- **Triển khai:** xuất bản v1/v2 song song qua view hoặc sink/topic phù hợp; cả hai có monitoring, contract tests, freshness và kiểm tra parity. Với ba giá trị mẫu, kỳ vọng v2 lần lượt là `100000.00`, `240000.00`, `0.00` VND và **không được** phát sinh khác biệt do làm tròn.
- **Lịch:** công bố và cung cấp migration guide ngày 01/03; chạy song song từ 08/03; đánh giá tiến độ tháng 4 và đầu tháng 5; quan sát dài đủ bao phủ consumer tháng; mốc 31/05 chỉ là mục tiêu có điều kiện.
- **Rủi ro D:** owner chưa xác định là một **blocker về bằng chứng**; cần tra cứu usage/lineage, tìm người chịu trách nhiệm, kiểm tra chu kỳ hoặc trình ngoại lệ được phê duyệt. Không kết luận notebook D đã ngừng dùng chỉ vì không xuất hiện query gần đây.
- **Rủi ro C:** telemetry v1 vẫn có traffic là tín hiệu chưa hoàn tất; đối chiếu consumer ID, offset, namespace, khoảng thời gian, bản ghi replay và xác nhận lại với owner; tạm hoãn retire nếu chưa loại trừ phụ thuộc.
- **Kiểm toán:** giữ contract v1/v2, schema diff, PR/review, deployment mapping, danh sách consumer/owner, log truy cập phù hợp, kết quả tests, parity, quyết định phê duyệt và thông báo cuối.

Một phương án có thể đặt ngưỡng chặt hơn cho nhóm consumer trọng yếu, nhưng phải **nêu rõ cách đo, mốc thời gian và người chấp nhận rủi ro**. Mục đích không phải chốt bằng mọi giá ngày 31/05 mà là bảo đảm dừng hỗ trợ dựa trên bằng chứng.

## 16. Checklist cho người thiết kế và người vận hành

Trước khi hợp đồng v2 trở thành bản mặc định:

- [ ] Contract ID và version khác biệt với code release/schema revision được ghi rõ.
- [ ] Đã phân loại breaking/additive theo **consumer thực**, không chỉ diff cấu trúc.
- [ ] Có migration guide nêu mapping field, unit, timezone, grain và null semantics.
- [ ] Có owner producer, consumer inventory, người phê duyệt và kênh hỗ trợ.
- [ ] Có lịch thông báo, grace period, deadline và cách gia hạn.
- [ ] Có thử nghiệm dữ liệu lịch sử, replay streaming và behavior khi thiếu field.
- [ ] Có data parity, contract tests, freshness và cảnh báo cho v1/v2.
- [ ] Có release traceability: Git commit, môi trường, job/run, asset/topic.
- [ ] Có rollback và hướng xử lý dữ liệu sai, bản ghi trùng, backfill.
- [ ] Có bằng chứng consumer chuyển xong, độ bao phủ chu kỳ chạy và phê duyệt retire.
- [ ] Có kế hoạch lưu metadata lịch sử và ngừng cấp quyền/vận hành endpoint cũ đúng chính sách.

## 17. Kết luận

Phiên bản hợp đồng dữ liệu là **lời cam kết về giao diện và ngữ nghĩa** giữa producer và consumer; số version chỉ có ý nghĩa khi đi kèm định nghĩa tương thích và kiểm thử. Thời gian chuyển tiếp cần đủ dài cho chu kỳ thực tế của các consumer, đồng thời có giám sát, đối soát và kế hoạch rollback. Chính sách ngừng hỗ trợ phải định nghĩa rõ trạng thái, quyền lợi của consumer, ngày dự kiến và **bằng chứng bắt buộc trước khi retire**.

Trong Data Engineering với warehouse/lakehouse, dbt, Spark và pipeline thời gian thực, cách tiếp cận bền vững là đưa contract diff, impact analysis, testing, runtime telemetry và phê duyệt vòng đời vào DataOps/CI/CD. Nhờ vậy, một thay đổi schema hay logic có thể được phát hành như một quá trình nâng cấp được quản lý, thay vì trở thành sự cố dữ liệu bất ngờ.

