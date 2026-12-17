# Phân loại thay đổi tương thích và thay đổi phá vỡ

Một producer thêm cột mới vào sự kiện, nhóm Data Engineering cập nhật schema, pipeline vẫn chạy và dữ liệu vẫn được nạp. Tuy nhiên, một consumer dùng bộ kiểm tra JSON nghiêm ngặt có thể từ chối sự kiện mới; một báo cáo khác vẫn chạy nhưng cho kết quả sai vì đơn vị tiền tệ đã thay đổi. Do đó, câu hỏi “schema có hợp lệ không?” khác với câu hỏi **“thay đổi này có phá vỡ hợp đồng dữ liệu đối với người đang sử dụng không?”**.

Bài học thuộc chương **Hợp đồng dữ liệu** của module **DATA_ENGINEERING**. Trong bối cảnh thiết kế kho dữ liệu và lakehouse, xây dựng pipeline batch/streaming, biến đổi bằng dbt/Spark và vận hành DataOps, việc phân loại thay đổi giúp quyết định thứ tự triển khai, mức phiên bản, kiểm thử hồi quy, backfill và cách thông báo tới các nhóm phụ thuộc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt *backward*, *forward*, *full compatibility* và *breaking change* bằng quan hệ giữa producer, consumer, schema cũ và schema mới.
2. Đánh giá thay đổi ở các lớp cấu trúc, ngữ nghĩa, quy tắc chất lượng, vận hành và truy cập thay vì chỉ so sánh kiểu dữ liệu.
3. Phân loại các tình huống thêm, xóa, đổi tên, đổi kiểu, mở rộng enum, sửa đơn vị đo và thay đổi thời hạn cung cấp dữ liệu.
4. Chọn cách triển khai an toàn cho thay đổi tương thích, tương thích có điều kiện hoặc phá vỡ; biết khi nào cần phát hành song song và migration.
5. Thiết kế cổng kiểm tra tự động cùng bằng chứng để phê duyệt một thay đổi data contract.

## 2. Nền tảng: một thay đổi luôn có bên ghi và bên đọc

**Data contract** là thỏa thuận được công bố giữa phía tạo/cung cấp dữ liệu (*producer*) và phía tiêu thụ (*consumer*), thường gồm cấu trúc, kiểu, tên, ràng buộc, ý nghĩa trường, khóa, cách diễn giải thời gian, độ mới, trách nhiệm và chính sách thay đổi.

Các thành phần liên quan:

| Thành phần | Vai trò trong kiểm tra thay đổi |
|---|---|
| **Producer / writer** | Tạo sự kiện hoặc bảng theo hợp đồng/schema v1 hay v2. |
| **Consumer / reader** | Đọc, xác thực và diễn giải dữ liệu. Có thể dùng Spark, dbt, ứng dụng hoặc dashboard. |
| **Schema registry** | Lưu phiên bản schema, áp dụng luật tương thích **cấu trúc** theo định dạng và cấu hình cụ thể. |
| **Data catalog và lineage** | Xác định owner, dữ liệu downstream, trường được dùng, lịch sử thay đổi và tác động. |
| **Contract test** | Kiểm tra consumer thực sự xử lý được dữ liệu và ý nghĩa của phiên bản mới/cũ. |

Giả sử `W1` là writer tạo dữ liệu theo **v1**, `W2` là writer theo **v2**; tương tự `R1`, `R2` là hai phiên bản reader. Khi đó:

| Phân loại ở mức đọc schema | Cặp phải đọc được | Diễn giải trực quan |
|---|---|---|
| **Backward compatible** | **R2 đọc W1** | Consumer mới vẫn đọc được dữ liệu cũ. |
| **Forward compatible** | **R1 đọc W2** | Consumer cũ vẫn đọc được dữ liệu mới. |
| **Full compatible** | Cả **R2 đọc W1** và **R1 đọc W2** | Hai hướng cùng tương thích. |
| **Không tương thích** | Ít nhất một chiều bắt buộc bị lỗi | Có nguy cơ phá vỡ khi triển khai lệch phiên bản. |

**Chú ý hướng nhìn:** tên “backward” và “forward” thường dùng theo quy ước của hệ thống schema registry, tập trung vào *reader đọc dữ liệu writer đã ghi*. Nếu hệ thống giao tiếp là API, bảng SQL hoặc file CSV, cần mô tả cặp writer–reader và điều kiện kiểm tra rõ ràng vì công cụ có thể gọi tên hoặc áp dụng chính sách khác nhau.

### 2.1. Minh họa qua thứ tự triển khai

```mermaid
flowchart TD
    A["Đề xuất contract v2"] --> B["R2 đọc được dữ liệu W1?"]
    B -- Có --> C["Đạt chiều backward"]
    B -- Không --> D["Không đạt backward"]
    A --> E["R1 đọc được dữ liệu W2?"]
    E -- Có --> F["Đạt chiều forward"]
    E -- Không --> G["Không đạt forward"]
    C --> H["Xét cả hai chiều và hợp đồng nghiệp vụ"]
    D --> H
    F --> H
    G --> H
    H --> I["Phân loại, thử consumer, chọn kế hoạch rollout"]
```

- Nếu **backward** được bảo đảm và consumer mới còn hiểu cả dữ liệu v1/v2, có thể cân nhắc nâng cấp consumer trước producer.
- Nếu **forward** được bảo đảm và consumer v1 đọc đúng dữ liệu v2, có thể cân nhắc cập nhật producer trước consumer.
- Nếu **full** được bảo đảm, thứ tự linh hoạt hơn ở lớp schema; vẫn phải kiểm tra ngữ nghĩa và hành vi ứng dụng.
- Nếu có chiều không đạt trong thời gian hai phiên bản cùng tồn tại, cần đồng bộ triển khai hoặc tạo đường chuyển tiếp, ví dụ phát hành song song v1/v2.

Tính tương thích **không tự động là thuộc tính bắc cầu** giữa nhiều phiên bản. Một registry có thể chỉ kiểm tra v3 với v2 (*non-transitive*) hoặc kiểm tra v3 với **mọi phiên bản còn được hỗ trợ** (*transitive*). Khi dữ liệu lịch sử v1 vẫn được replay, chỉ kiểm tra v3 với v2 có thể chưa đủ.

## 3. Phân loại ở năm lớp của hợp đồng dữ liệu

Một thay đổi có thể **tương thích ở schema** nhưng **phá vỡ hợp đồng tổng thể**. Để tránh kết luận thiếu, kiểm tra ít nhất năm lớp:

| Lớp | Câu hỏi đánh giá | Ví dụ phá vỡ dù việc nạp dữ liệu có thể vẫn thành công |
|---|---|---|
| **Cấu trúc / serialization** | Tên, kiểu, nullable, trường bắt buộc, ID trường, thứ tự cột và enum có đọc được? | Reader dự kiến `order_id` nhưng producer đổi thành `id`. |
| **Ngữ nghĩa / business** | Đơn vị, công thức, phạm vi bản ghi, thời gian và trạng thái có còn ý nghĩa cũ? | `amount` vẫn là số nhưng đổi từ *trước chiết khấu* sang *sau chiết khấu*. |
| **Chất lượng và tính toàn vẹn** | Các cam kết unique, not-null, độ đầy đủ, liên kết và chính xác có được giữ? | Khóa `order_id` trước đây duy nhất theo đơn, nay lặp theo từng dòng hàng. |
| **Vận hành / phân phối** | Tần suất, độ mới, độ trễ, tính sẵn sàng, vị trí và cơ chế replay có đổi? | Bảng Gold từng sẵn sàng trước 08:00 nay chuyển sang 10:00. |
| **Quản trị / truy cập** | Phân loại nhạy cảm, ACL, giữ dữ liệu và nơi sử dụng có thay đổi? | Một cột mới chứa dữ liệu cá nhân nhưng bảng vẫn được chia sẻ theo quyền cũ. |

Một hệ thống có thể báo “compatible” vì Avro/JSON Schema/Protobuf cho phép đọc payload, nhưng vẫn cần đánh giá **ngữ nghĩa và kỳ vọng của consumer**. Ví dụ đổi `total_amount` từ USD thành số cent mà giữ kiểu `DECIMAL` có thể qua bước kiểm tra schema nhưng tạo sai lệch gấp 100 lần.

Vì vậy, trong bài học này phân biệt:

- **Tương thích hoàn toàn trong phạm vi đã kiểm chứng:** mọi consumer và dữ liệu lịch sử thuộc phạm vi hỗ trợ đều hoạt động đúng, đồng thời các cam kết nghiệp vụ và vận hành vẫn được giữ.
- **Tương thích có điều kiện:** chỉ an toàn khi đáp ứng điều kiện cụ thể, chẳng hạn reader bỏ qua trường lạ, có giá trị mặc định hợp lệ, tất cả consumer đã nâng cấp hoặc chỉ dữ liệu sau một thời điểm được dùng.
- **Thay đổi phá vỡ (breaking):** ít nhất một consumer hoặc một cam kết đang được hỗ trợ sẽ sai/hỏng nếu chuyển đổi trực tiếp mà không migration, song song phiên bản hay thỏa thuận lại hợp đồng.

“Breaking” luôn phải gắn với **phạm vi**: hệ thống nào, consumer nào, phiên bản nào, lịch sử đến đâu và giai đoạn nâng cấp nào. Chỉ kết luận “không breaking” sau khi phạm vi này được xác định.

## 4. Bảng phân loại các kiểu thay đổi phổ biến

Các nhận định dưới đây là **điểm khởi đầu để kiểm thử**, không phải luật đúng cho mọi định dạng và engine. Cột “kết luận ban đầu” giả định consumer đang có được liệt kê trong hợp đồng; câu trả lời cuối cùng phụ thuộc hành vi thật của reader.

| Thay đổi từ v1 sang v2 | Kết luận ban đầu | Điều kiện hoặc rủi ro cần kiểm chứng |
|---|---|---|
| Thêm trường **tùy chọn**, ví dụ `promotion_code` | Thường tương thích về phía reader mới; có thể đạt cả hai chiều | Reader mới xử lý được dữ liệu v1 thiếu trường; reader cũ phải chấp nhận trường lạ. |
| Thêm trường **bắt buộc** không có giá trị hợp lệ cho dữ liệu cũ | Thường **breaking theo chiều backward** | Reader mới không thể giải mã/xác thực dữ liệu lịch sử nếu không có default hoặc migration phù hợp. |
| Xóa trường không consumer nào dùng và hợp đồng đánh dấu tùy chọn | Có thể tương thích có điều kiện | Phải xác minh reader cũ có chấp nhận thiếu trường và mọi consumer đã ngừng phụ thuộc. |
| Xóa trường đang được đọc hoặc được contract yêu cầu | **Breaking** | Reader, truy vấn, test hoặc dashboard còn tham chiếu sẽ lỗi hoặc sai. |
| Đổi tên trường `gross_amount` thành `total_amount` | Thường **breaking** | Một số định dạng có cơ chế alias/field ID, nhưng phải kiểm tra cả serializer và code ứng dụng. |
| Nới kiểu số, ví dụ 32-bit sang 64-bit | Tùy định dạng và reader | Có thể đọc được theo một chiều; chiều ngược lại có thể tràn số hoặc bị từ chối. |
| Thu hẹp kiểu số/độ dài hoặc siết `NULLABLE → NOT NULL` | Thường **breaking** với dữ liệu lịch sử | Cần kiểm tra dữ liệu cũ, giá trị ngoại lệ, ép kiểu và default. |
| Cho phép thêm `NULL` cho trường vốn bắt buộc | Có thể tương thích cấu trúc theo một chiều nhưng **breaking với consumer cũ** | Consumer cũ có thể giả định luôn có giá trị. |
| Thêm giá trị enum `refunded` vào `status` | Thường backward có điều kiện, **forward có nguy cơ breaking** | Reader cũ dùng tập enum đóng, `switch` không có nhánh dự phòng hoặc rule `accepted_values` không chấp nhận giá trị mới. |
| Đổi chuẩn timestamp từ UTC ISO 8601 sang epoch milliseconds | **Breaking** trừ khi có cơ chế đọc kép | Kiểu chuỗi/số và đơn vị thời gian thay đổi; dễ làm sai thứ tự sự kiện. |
| Đổi ngữ nghĩa `amount` trước thuế thành sau thuế, giữ nguyên tên và kiểu | **Breaking về ngữ nghĩa** | Schema registry có thể không phát hiện; ảnh hưởng KPI và hợp đồng kế toán. |
| Đổi khóa một bản ghi từ “mỗi đơn hàng” thành “mỗi dòng sản phẩm” | **Breaking** | Cardinality, khóa duy nhất, phép join và phép đếm thay đổi. |
| Đổi thứ tự cột trong file CSV có reader theo vị trí | **Breaking** với reader theo vị trí | Định dạng có tên trường rõ ràng có thể ít bị ảnh hưởng hơn. |
| Đổi topic/đường dẫn dataset, quyền truy cập hoặc SLO | **Breaking đối với consumer phụ thuộc** | Cấu trúc hàng có thể giữ nguyên nhưng tích hợp vận hành ngừng hoạt động. |

### 4.1. Vì sao “thêm cột” không mặc nhiên an toàn?

Giả sử v1:

```json
{
  "order_id": "O-1001",
  "gross_amount": 19.90,
  "currency": "USD"
}
```

v2 bổ sung:

```json
{
  "order_id": "O-1001",
  "gross_amount": 19.90,
  "currency": "USD",
  "promotion_code": null
}
```

Reader mới có thể xử lý sự kiện v1 bằng cách hiểu `promotion_code` vắng mặt là “không được cung cấp”. Nhưng nếu reader cũ xác thực JSON bằng schema có `additionalProperties: false`, payload v2 vẫn bị từ chối. Khi đó thay đổi có thể **backward compatible** nhưng **không forward compatible**.

Tương tự, gắn một giá trị mặc định như `"UNKNOWN"` chỉ hợp lệ nếu nghiệp vụ chấp nhận nghĩa “không có thông tin”. Không tự giả định mã khuyến mãi, quốc gia hay tiền tệ mặc định khi nguồn dữ liệu không bảo đảm điều đó.

### 4.2. Vì sao “không đổi schema” vẫn có thể breaking?

Đối chiếu hai cách hiểu của cùng trường `gross_amount`:

| Phiên bản | Giá trị mẫu | Định nghĩa |
|---|---:|---|
| v1 | `19.90` | Giá trị đơn hàng trước chiết khấu, đơn vị USD |
| v2 | `17.90` | Giá trị đơn hàng sau chiết khấu, đơn vị USD |

Cả hai đều là `DECIMAL(18,2)` nhưng tổng doanh thu và các dashboard sẽ thay đổi ý nghĩa. Một phép kiểm tra chỉ xét tên/kiểu có thể trả “pass”, trong khi **data contract đã bị phá vỡ về mặt nghiệp vụ**. Cách an toàn là công bố trường mang tên mới như `net_amount`, giữ `gross_amount` theo định nghĩa cũ trong giai đoạn chuyển đổi và kiểm thử đối soát.

## 5. Những khác biệt theo định dạng và nền tảng

Phân loại phải dựa vào **cách định dạng thực sự giải mã** chứ không dựa vào một bảng quy tắc chung:

- **Avro:** thông thường reader giải quyết khác biệt bằng cả *writer schema* và *reader schema*. Giá trị mặc định của trường có thể hỗ trợ reader mới khi dữ liệu cũ không chứa trường đó; cần kiểm tra luật schema resolution và loại default. Default trong schema **không đồng nghĩa** producer sẽ tự ghi giá trị ấy vào payload cũ.
- **Protocol Buffers:** định danh trường bằng *field number* trong định dạng nhị phân. Đổi tên trường có thể không phá wire format nhị phân nhưng vẫn phá code sinh ra, JSON mapping hoặc hợp đồng nghiệp vụ; không được tái sử dụng field number đã xóa cho nghĩa mới.
- **JSON và JSON Schema:** JSON thường gắn trường theo tên; chính sách `required`, `additionalProperties`, `enum` và các điều kiện validation quyết định reader có chấp nhận dữ liệu mới hay không. JSON tự thân không bảo đảm cơ chế evolution.
- **CSV/TSV:** reader theo vị trí thường nhạy với thứ tự cột; reader theo header nhạy với tên cột; cần kiểm tra cả ký tự phân cách, quoting và cách mã hóa giá trị thiếu.
- **Bảng SQL / lakehouse:** thêm, đổi tên hoặc xóa cột còn phụ thuộc engine, phiên bản, tính năng schema evolution/column mapping và view downstream. DDL chạy thành công **không chứng minh** mô hình dbt, job Spark, truy vấn BI hay file lịch sử vẫn đọc đúng.

Ví dụ `SELECT *` trong job Spark hoặc SQL có thể âm thầm kéo thêm cột, làm thay đổi thứ tự hay shape mà bước sau mong đợi. Trong các giao diện dùng chung lâu dài, nên chỉ rõ các trường được cam kết và có kiểm thử schema đầu ra.

Mỗi tổ chức cần ghi rõ **định dạng, chế độ tương thích, công cụ và phiên bản, cùng quy ước reader** trong hợp đồng hoặc metadata liên kết. Tránh ghi chung chung “backward compatible” nếu không nói hệ thống nào đã kiểm tra và với những phiên bản nào.

## 6. Phiên bản hợp đồng và cách triển khai

Có thể dùng nhãn `v1`/`v2` hoặc SemVer `MAJOR.MINOR.PATCH` làm quy ước nội bộ:

| Loại thay đổi | Gợi ý nhãn | Điều kiện áp dụng |
|---|---|---|
| Sửa mô tả/metadata không đổi hành vi | PATCH | Không làm đổi nghĩa đã cam kết. |
| Mở rộng tương thích đã kiểm chứng | MINOR | Consumer trong phạm vi hỗ trợ vẫn chạy và diễn giải đúng. |
| Thay đổi phá vỡ | MAJOR | Cần migration hoặc giao diện mới; có chính sách loại bỏ phiên bản cũ. |

Đây là **quy ước phiên bản đề xuất**, không phải luật bắt buộc của mọi registry. Tăng `MINOR` hay `MAJOR` chỉ giúp thông báo thay đổi; nó không thay thế kiểm thử tương thích.

### 6.1. Quy trình cho thay đổi tương thích

1. Định nghĩa rõ sự khác biệt v1→v2, producer/consumer và phạm vi phiên bản được hỗ trợ.
2. Kiểm tra schema ở cả hai chiều cần thiết, bao gồm cả phiên bản lịch sử còn được replay.
3. Chạy contract tests với payload mẫu v1/v2 và job Spark/dbt/dashboard quan trọng.
4. Thử dữ liệu thực tế trong môi trường staging hoặc shadow path; giám sát tỷ lệ bản ghi bị từ chối, độ trễ và chất lượng.
5. Triển khai theo thứ tự phù hợp với **chiều tương thích đã được chứng minh**, rồi ghi cập nhật vào catalog và changelog.

Khi chỉ đạt backward, *consumer first* thường hợp lý vì reader v2 phải đọc được dữ liệu v1 trước khi producer phát v2. Tuy nhiên, vẫn phải kiểm tra reader v2 đọc được W2 và khả năng hai phiên bản dữ liệu cùng xuất hiện. Với forward, *producer first* chỉ an toàn nếu reader v1 thật sự đọc và hiểu đúng W2. Mọi kế hoạch đều cần phương án rollback và giới hạn thời gian rollout.

### 6.2. Quy trình cho breaking change: mở rộng → chuyển đổi → thu hẹp

Với việc thay `gross_amount` bằng `net_amount` hoặc đổi khóa nghiệp vụ, một quy trình phổ biến là:

1. **Expand:** công bố v2 với trường mới hoặc topic/view mới trong khi vẫn duy trì v1; gắn owner và thời hạn hỗ trợ.
2. **Migrate:** cập nhật consumer, sửa mô hình dbt/Spark, thực hiện backfill nếu dữ liệu nguồn đủ để tính đúng, đối soát kết quả và kiểm tra consumer còn đọc v1.
3. **Observe:** theo dõi độ mới, số bản ghi lỗi, tỷ lệ dùng v1/v2, các chỉ số kinh doanh và log truy cập.
4. **Contract:** sau khi consumer đã chuyển và hết thời gian hỗ trợ, ngừng giao diện v1 theo thông báo, đánh dấu deprecated rồi retired trong catalog.

```mermaid
flowchart LR
    A["v1 đang phục vụ"] --> B["Expand: công bố v2 song song"]
    B --> C["Migrate: consumer + kiểm thử + backfill"]
    C --> D{"Tất cả consumer trong phạm vi đã chuyển và đối soát đạt?"}
    D -- Chưa --> C
    D -- Rồi --> E["Contract: ngừng v1 theo lịch"]
```

Đối với đổi tên **thuần túy**, một view tương thích có thể duy trì tên cũ nếu ý nghĩa và kiểu không đổi:

```sql
-- Minh họa SQL; cú pháp triển khai tùy data warehouse.
CREATE VIEW reporting.orders_v1_compat AS
SELECT
    order_id,
    total_amount AS gross_amount,
    currency
FROM reporting.orders_v2;
```

Trong ví dụ này, giả sử `orders_v2.total_amount` có **cùng định nghĩa** với `orders_v1.gross_amount` (tổng trước giảm giá). Nếu v2 đã đổi sang tổng sau giảm giá, chỉ dùng alias sẽ tạo báo cáo sai dù câu SQL chạy được. View tương thích phải được test trên cả **dữ liệu và ý nghĩa**.

Trong streaming, producer có thể phát song song hai topic khi cần migration; cần kiểm soát idempotency và tránh consumer đếm hai sự kiện như hai đơn hàng. Trong batch/lakehouse, đôi khi giữ hai view ổn định hoặc hai phiên bản bảng là phù hợp; luôn kiểm soát chi phí backfill, consistency snapshot và thời điểm cắt chuyển.

## 7. Quy trình ra quyết định và tự động hóa kiểm tra

Một thay đổi cần hồ sơ có thể kiểm tra lại. Mẫu sau là **YAML minh họa cho quy trình nội bộ**, không phải cú pháp bắt buộc của một sản phẩm data contract:

```yaml
change_id: DC-2026-017
dataset: orders.completed
owner: orders-domain
from_version: 1
to_version: 2
changes:
  - field: promotion_code
    operation: add
    required: false
    missing_value_meaning: "not_provided"
compatibility_scope:
  formats: ["JSON"]
  supported_writer_versions: [1, 2]
  supported_reader_versions: [1, 2]
  historical_replay: true
  consumers:
    - spark-order-loader
    - dbt-daily-revenue
    - partner-event-api
checks:
  structural_schema: pending
  backward_read: pending
  forward_read: pending
  consumer_contract_tests: pending
  semantic_invariants: pending
  quality_and_slo: pending
  classification_and_access: pending
rollout:
  strategy: "consumer-first-or-parallel"
  rollback_owner: orders-domain
  deprecation_notice: "required-if-breaking"
```

### 7.1. Cổng kiểm tra trong CI/CD

| Bước kiểm tra | Bằng chứng cần lưu | Tiêu chí chấp nhận |
|---|---|---|
| **Schema diff** | Danh sách trường/kiểu/required/enum thay đổi, schema v1/v2 | Không có thay đổi không được khai báo. |
| **Registry compatibility** | Kết quả đối chiếu theo đúng mode và định dạng | Đạt các chiều và phiên bản đã cam kết. |
| **Reader/writer contract tests** | Payload v1 và v2 chạy qua reader thật; test JSON strict, Avro/Protobuf hoặc SQL khi phù hợp | Consumer trả kết quả đúng, không chỉ parse thành công. |
| **Semantic regression** | Mốc đối soát trước/sau: KPI, unit, timezone, grain, enum mapping | Không đổi nghĩa ngoài phần đã được duyệt. |
| **Quality/data reconciliation** | Kết quả test not-null, unique, accepted-values, quan hệ và tổng hợp | Các rule critical đạt trên phạm vi và snapshot đã xác định. |
| **Impact & rollout review** | Lineage, danh sách consumer/owner, lộ trình migrate/rollback | Consumer bị ảnh hưởng có kế hoạch chuyển đổi và phê duyệt. |

Với dbt, kiểm thử `not_null`, `unique`, `accepted_values` và các phép kiểm tra SQL nghiệp vụ giúp bảo vệ hợp đồng bảng; với Spark, nên kiểm tra parser của cả payload cũ/mới và những schema được suy luận lúc đọc dữ liệu. Trong DataOps, lưu kết quả theo **commit, contract version, schema hash, môi trường, thời điểm và dataset snapshot** để biết chính xác phiên bản nào đã được đánh giá.

Một phép kiểm tra thực tế cho lớp ngữ nghĩa có thể là:

```sql
-- Test minh họa trong dbt: trả về các dòng vi phạm.
-- Contract yêu cầu total_amount >= 0 với mọi bản ghi đã thanh toán.
SELECT order_id, total_amount
FROM {{ ref('fct_orders') }}
WHERE status = 'paid'
  AND (total_amount IS NULL OR total_amount < 0);
```

Kiểm thử này giúp bắt lỗi dữ liệu bất thường nhưng **không đủ** phát hiện việc chuyển nghĩa từ tổng trước thuế sang tổng sau thuế. Phải bổ sung kiểm thử đối chiếu công thức trên tập dữ liệu có số tiền gốc, thuế và giảm giá đã biết.

### 7.2. Quy tắc quyết định khi các kết quả mâu thuẫn

- Schema registry báo **pass**, consumer contract test **fail**: coi là có nguy cơ **breaking** đối với consumer đó; không phát hành theo đường tự động.
- Registry báo **fail**, nhưng thiết kế có đường chuyển tiếp v1/v2 rõ ràng: phân loại là **breaking được quản lý** và bắt buộc chạy lộ trình migration.
- Hai chiều đọc schema đều đạt nhưng ý nghĩa field, tính bảo mật hoặc SLO bị thay đổi: **breaking ở lớp tương ứng** cho đến khi được cập nhật hợp đồng và consumer chấp nhận.
- Không có thông tin về consumer hoặc dữ liệu lịch sử: kết luận **chưa đủ bằng chứng**, không gắn nhãn “fully compatible” chỉ dựa trên giả định.

## 8. Bài thực hành: phân loại đề xuất thay đổi

Một nhóm vận hành sự kiện `orders.completed` theo **contract v1**:

| Trường | Khai báo v1 | Cam kết nghiệp vụ |
|---|---|---|
| `order_id` | String, bắt buộc | Mỗi sự kiện ứng với một đơn hàng; mã không rỗng. |
| `gross_amount` | Decimal(18,2), bắt buộc | Tổng giá trị trước giảm giá, tính bằng USD. |
| `status` | Enum: `paid`, `cancelled` | Chỉ hai trạng thái đã công bố. |
| `occurred_at` | ISO 8601 UTC, bắt buộc | Thời điểm sự kiện xảy ra. |

Hai consumer hiện hữu:

- **Consumer A:** job Spark nhận JSON có kiểm tra nghiêm ngặt và **từ chối trường không khai báo**; đang đọc v1.
- **Consumer B:** mô hình báo cáo dbt đọc những trường v1 đã nêu, chấp nhận trường lạ nhưng **không chấp nhận enum ngoài hai giá trị**; đang đọc v1.

Nhóm producer đề xuất bốn thay đổi **độc lập** (xem mỗi thay đổi là một đề xuất v1→v2 riêng, không cộng dồn):

1. **A – Thêm `promotion_code` tùy chọn:** v2 chấp nhận vắng mặt/`NULL`, nghĩa là chưa có thông tin khuyến mãi; không thay đổi bốn trường v1.
2. **B – Bổ sung `refunded` cho `status`:** consumer v2 hiểu cả ba trạng thái, producer có thể gửi `refunded` ngay sau triển khai.
3. **C – Đổi tên `gross_amount` thành `total_amount`:** giữ nguyên định nghĩa và kiểu nhưng bỏ trường cũ trong payload.
4. **D – Giữ nguyên schema nhưng đổi nghĩa `gross_amount`:** giá trị trở thành tổng **sau giảm giá**, vẫn tính bằng USD.

**Yêu cầu:**

1. Lập bảng cho từng đề xuất: `R2 đọc W1`, `R1 đọc W2` đối với A và B, tình trạng consumer A/B, mức tương thích cấu trúc và kết luận contract tổng thể. Nêu giả định reader v2 trong mỗi đề xuất.
2. Chỉ ra thay đổi nào **có khả năng** đạt backward nhưng không đạt forward; thay đổi nào phá vỡ ngữ nghĩa dù schema giống hệt.
3. Chọn chiến lược triển khai phù hợp cho từng thay đổi: consumer first, bổ sung nhánh xử lý, hỗ trợ song song hai trường, phiên bản topic/view mới hoặc rollback.
4. Đề xuất ít nhất ba phép kiểm thử tự động và hai bằng chứng cần ghi vào catalog trước khi tuyên bố phát hành thành công.

### Gợi ý tự đối chiếu

| Đề xuất | Nhận định cần giải thích |
|---|---|
| **A** | Reader v2 xử lý được bản ghi v1 thiếu `promotion_code` nên **có thể đạt backward**; consumer A cũ từ chối trường lạ nên **forward không đạt** trong phạm vi này. Cần nâng cấp A trước khi producer gửi trường. |
| **B** | Reader v2 hỗ trợ enum cũ nên **có thể đạt backward**; consumer B cũ không biết `refunded` nên **forward không đạt** khi producer phát giá trị mới. Cần bổ sung nhánh xử lý và kiểm thử KPI. |
| **C** | Reader và SQL còn tham chiếu tên cũ sẽ lỗi nếu không có alias/khả năng đọc song song. **Breaking** cho consumer v1; nên expand–migrate–contract. |
| **D** | Kiểm tra schema có thể đạt cả hai chiều vì tên/kiểu giữ nguyên, nhưng hợp đồng **breaking về ngữ nghĩa**; cần trường mới, định nghĩa mới và kiểm thử đối soát. |

Với A và B, các kết luận backward giả định **reader v2 được thiết kế và kiểm thử** để xử lý dữ liệu v1. Điều này không tự xảy ra chỉ vì producer khai báo v2. Với C, có thể duy trì tương thích nếu ứng dụng và định dạng dùng alias phù hợp, nhưng **không được giả định** alias tồn tại. Với D, đổi tên phiên bản mà không đổi nơi consumer lấy số liệu sẽ không ngăn sai KPI.

## 9. Checklist trước khi duyệt thay đổi

- [ ] Có bản diff v1→v2 ghi cả cấu trúc, đơn vị, nghĩa nghiệp vụ, grain, quy tắc chất lượng và SLO.
- [ ] Xác định rõ writer/reader còn được hỗ trợ, khả năng replay dữ liệu cũ và mode tương thích (có/không transitive).
- [ ] Đánh giá từng thay đổi bằng các cặp `R2/W1` và `R1/W2`; nêu giả định về serializer/parser.
- [ ] Tìm tất cả consumer quan trọng qua lineage, contract registry, truy vấn và thỏa thuận owner.
- [ ] Chạy contract test và semantic regression với cả dữ liệu mẫu biên, dữ liệu cũ và dữ liệu mới.
- [ ] Với breaking change, có lộ trình phát hành song song/migration, thời hạn deprecation, rollback và đối soát backfill.
- [ ] Kết quả kiểm tra gắn với phiên bản, timestamp, môi trường, dữ liệu thử nghiệm và người phê duyệt.
- [ ] Cập nhật catalog, changelog và thông báo consumer trước khi cắt chuyển giao diện.

**Điểm cần nhớ:** “Tương thích” là một kết luận **theo chiều đọc, phạm vi phiên bản và consumer đã kiểm chứng**. Việc payload parse được chỉ chứng minh một phần. Thay đổi thực sự an toàn khi dữ liệu vẫn được đọc **và diễn giải đúng**, đáp ứng các cam kết chất lượng, vận hành và quản trị của hợp đồng; nếu không, đó là thay đổi phá vỡ cần được quản lý bằng phiên bản và lộ trình chuyển đổi rõ ràng.
