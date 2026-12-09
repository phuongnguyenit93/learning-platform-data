# Chuyển đổi dữ liệu cùng đặc tả khi hợp đồng thay đổi

## 1. Vì sao hợp đồng dữ liệu phải tiến hóa có kiểm soát?

Một hệ thống khai báo thường có nhiều thành phần cùng phụ thuộc vào một hợp đồng: producer tạo dữ liệu, consumer đọc dữ liệu, query hoặc DSL mô tả cách biến đổi, engine thực thi và hệ thống đích lưu kết quả.

Khi hợp đồng thay đổi, chỉ sửa schema ở một nơi là chưa đủ. Producer mới có thể phát field mà consumer cũ không hiểu; query cũ có thể giả định một đơn vị đo khác; bảng đã được backfill nhưng stream vẫn phát event theo format cũ; hoặc desired state mới không thể được controller cũ diễn giải.

Tiến hóa hợp đồng cần trả lời:

- Thành phần nào đang đọc hoặc ghi phiên bản nào?
- Thay đổi có tương thích với producer/consumer đang chạy không?
- Dữ liệu lịch sử được chuyển đổi thế nào?
- Trong giai đoạn chuyển tiếp, hai phiên bản cùng tồn tại ra sao?
- Làm sao xác nhận dữ liệu và kết quả mới tương đương với ý định nghiệp vụ?
- Có thể rollback không, và rollback có làm mất dữ liệu mới không?

Mục tiêu là chuyển cả dữ liệu lẫn đặc tả sang hợp đồng mới mà không tạo khoảng thời gian hệ thống hiểu cùng một giá trị theo hai cách khác nhau.

## 2. Hợp đồng gồm nhiều hơn schema

Data contract thường gồm:

- Cấu trúc: tên field, kiểu, quan hệ và cardinality.
- Semantics: field biểu thị điều gì, đơn vị và miền giá trị.
- Quy tắc null/missing/default.
- Key, identity và ordering.
- Quy tắc tương thích và version.
- Quyền đọc/ghi và phạm vi tenant.
- Freshness, delivery và consistency expectation.
- Cách xử lý giá trị hoặc enum chưa biết.

Ví dụ field total có kiểu decimal vẫn chưa đủ. Consumer cần biết total là số tiền trước thuế hay sau thuế, thuộc currency nào, có scale bao nhiêu và refund được biểu diễn ra sao.

Thay đổi cấu trúc có thể tương thích về cú pháp nhưng vẫn phá vỡ ý nghĩa nghiệp vụ.

## 3. Phân biệt schema evolution và semantic evolution

Schema evolution thay đổi cách dữ liệu được biểu diễn:

- Thêm field.
- Đổi tên field.
- Đổi kiểu.
- Chia một field thành nhiều field.
- Thay đổi quan hệ hoặc key.

Semantic evolution thay đổi ý nghĩa:

- total từ trước thuế sang sau thuế.
- timestamp từ processing time sang event time.
- distance từ mile sang kilometer.
- status PAID từ “đã ghi nhận thanh toán” sang “đã đối soát”.
- null từ “chưa biết” sang “không áp dụng”.

Semantic evolution thường khó phát hiện hơn vì payload vẫn parse thành công. Mọi thay đổi contract cần có mô tả ý nghĩa và ví dụ trước/sau.

## 4. Xác định producer, consumer và ownership

Trước khi đổi hợp đồng, lập danh sách:

| Vai trò | Trách nhiệm |
| --- | --- |
| Producer | Tạo record, event hoặc desired-state document |
| Consumer | Đọc và diễn giải hợp đồng |
| Contract owner | Phê duyệt semantics và version |
| Data owner | Chịu trách nhiệm chất lượng và quyền dữ liệu |
| Migration owner | Điều phối backfill và cutover |
| Runtime owner | Bảo đảm engine/connector hỗ trợ version mới |

Một bảng hoặc event topic có thể có nhiều consumer với tốc độ nâng cấp khác nhau. Không thể giả định tất cả consumer được deploy đồng thời.

Hãy xác định consumer đang chạy thực tế, gồm batch job, dashboard, data export, webhook, replay worker và hệ thống ít được sử dụng.

## 5. Version hóa hợp đồng

Mỗi phiên bản contract nên có định danh ổn định:

~~~text
contract: payment
version: 3
owner: payments-platform
effective_from: 2026-12-01
~~~

Version giúp:

- Biết producer đã phát theo schema nào.
- Chọn reader hoặc adapter phù hợp.
- Tái lập dữ liệu lịch sử.
- Kiểm tra compatibility trước khi deploy.
- Xác định lúc nào có thể ngừng hỗ trợ version cũ.

Không suy ra version chỉ từ ngày deploy hoặc tên topic nếu nhiều phiên bản có thể cùng tồn tại.

## 6. Backward, forward và full compatibility

Các thuật ngữ compatibility cần nêu rõ đang xét theo phía reader/writer:

| Kiểu | Ý nghĩa |
| --- | --- |
| Backward compatibility | Reader mới có thể đọc dữ liệu do writer cũ tạo |
| Forward compatibility | Reader cũ có thể đọc dữ liệu do writer mới tạo |
| Full compatibility | Cả hai chiều đều được hỗ trợ |
| Transitive compatibility | Kiểm tra với nhiều hoặc tất cả version trước, không chỉ version gần nhất |

Tên gọi và chi tiết kiểm tra có thể khác theo schema registry hoặc serialization format. Hãy đọc đúng contract của công cụ đang dùng.

Compatibility ở schema không bảo đảm semantic compatibility. Ví dụ reader cũ có thể parse số tiền mới nhưng vẫn diễn giải nhầm currency.

## 7. Thay đổi thường tương thích và thay đổi dễ phá vỡ

| Thay đổi | Rủi ro thường gặp |
| --- | --- |
| Thêm field optional | Consumer cũ có thể bỏ qua nếu format hỗ trợ unknown field |
| Thêm enum value | Consumer exhaustive có thể lỗi hoặc xử lý sai |
| Thêm field required | Reader cũ hoặc producer cũ có thể không đáp ứng |
| Xóa field | Consumer còn tham chiếu field sẽ lỗi |
| Đổi tên field | Có thể tương đương xóa và thêm theo schema |
| Thu hẹp miền/kiểu | Giá trị cũ có thể không còn hợp lệ |
| Đổi đơn vị | Payload vẫn hợp lệ nhưng ý nghĩa sai |
| Đổi key | Có thể phá partitioning, join và deduplication |

Không đánh giá compatibility chỉ bằng diff văn bản. Cần kiểm tra cách serializer, schema registry, database và consumer thực sự xử lý thay đổi.

## 8. Quy tắc cho field optional, null và default

Ba trạng thái thường bị nhầm:

- Field không xuất hiện.
- Field xuất hiện với giá trị null.
- Field có giá trị default.

Một consumer có thể xử lý ba trạng thái này khác nhau. Ví dụ discount_rate bị thiếu có thể nghĩa là producer cũ chưa gửi field; null có thể nghĩa là chưa xác định; 0 có thể nghĩa là không giảm giá.

Khi thêm field, xác định:

- Field có bắt buộc ngay từ đầu không?
- Default được áp dụng ở producer, schema reader hay database?
- Consumer cũ bỏ qua field mới có an toàn không?
- Null có thuộc domain không?
- Khi backfill, giá trị lịch sử được suy ra hay giữ unknown?

Không dùng default 0 để che dữ liệu thiếu nếu 0 mang ý nghĩa nghiệp vụ thực.

## 9. Thêm field không đồng nghĩa có thể bỏ qua mọi kiểm tra

Thêm field optional thường là một thay đổi cấu trúc ít rủi ro, nhưng vẫn cần kiểm tra:

- Consumer có từ chối unknown fields không?
- Parser có giới hạn kích thước payload không?
- Field mới có vô tình chứa dữ liệu nhạy cảm không?
- Có làm thay đổi lựa chọn overload hoặc mapping tự động không?
- Query dùng SELECT * có thay đổi shape đầu ra không?
- Downstream có phụ thuộc thứ tự cột hoặc số field không?

Đặc biệt, query và mapping dựa trên vị trí có thể bị ảnh hưởng dù schema theo tên vẫn tương thích.

## 10. Đổi tên field bằng chiến lược add–copy–switch–remove

Giả sử field customer_name được đổi thành display_name.

Không nên đổi tên trực tiếp khi còn consumer cũ. Một quy trình an toàn:

1. Thêm display_name, giữ customer_name.
2. Producer ghi cả hai field với cùng semantics.
3. Backfill display_name từ dữ liệu cũ.
4. Consumer mới ưu tiên display_name và có fallback tạm thời.
5. Theo dõi tỷ lệ đọc field cũ.
6. Chuyển toàn bộ consumer sang display_name.
7. Ngừng ghi customer_name.
8. Chỉ xóa customer_name sau khi hết consumer và replay dependency.

Nếu hai field có quy tắc chuẩn hóa khác nhau, không được copy máy móc. Cần định nghĩa mapping trước.

## 11. Thay đổi kiểu dữ liệu

Đổi kiểu cần xem xét cả miền giá trị và cách biểu diễn:

- Integer sang long có thể mở rộng miền số nhưng cần kiểm tra client và serializer.
- Decimal sang floating point có thể mất chính xác.
- String sang enum có thể làm từ chối giá trị mới.
- Timestamp sang date có thể làm mất thời gian và timezone.
- Nullable sang non-null có thể làm migration thất bại nếu còn dữ liệu thiếu.

Không chọn phép cast chỉ vì nó chạy được. Xác định giá trị nào được bảo toàn, giá trị nào bị làm tròn, overflow hoặc loại bỏ.

## 12. Đổi đơn vị hoặc scale số

Ví dụ cũ lưu distance theo mile, contract mới dùng kilometer.

Payload cũ:

~~~json
{
  "distance": 10.0
}
~~~

Payload mới:

~~~json
{
  "distance": {
    "value": 16.09344,
    "unit": "km"
  }
}
~~~

Chỉ đổi tên field hoặc giữ nguyên numeric value sẽ làm sai kết quả. Cần:

- Nêu đơn vị trong contract.
- Chọn precision và rounding policy.
- Chuyển đổi dữ liệu lịch sử.
- Đảm bảo consumer không chuyển đổi lần thứ hai.
- Gắn version hoặc unit metadata để phân biệt dữ liệu cũ/mới.

## 13. Chia một field thành nhiều field

Ví dụ amount trước đây vừa chứa số tiền vừa ngầm hiểu currency USD. Contract mới tách:

~~~json
{
  "amount": {
    "value": "125.00",
    "currency": "USD"
  }
}
~~~

Đây là thay đổi cấu trúc và semantics. Consumer cần biết:

- Currency có bắt buộc không?
- Decimal scale phụ thuộc currency thế nào?
- Có hỗ trợ currency chưa biết không?
- Có được cộng hai amount khác currency không?
- Tỷ giá và thời điểm quy đổi lấy từ đâu?

Không cộng trực tiếp amount khác currency chỉ vì chúng đều là decimal.

## 14. Đổi enum và trạng thái chưa biết

Producer mới có thể thêm enum value. Consumer cũ có thể:

- Parse thất bại.
- Rơi vào default branch.
- Bỏ qua event.
- Gán nhầm trạng thái.

Một consumer bền vững cần có chính sách unknown value:

~~~text
switch status:
  case CREATED: ...
  case PAID: ...
  case REFUNDED: ...
  default:
    preserve raw value
    mark as UNSUPPORTED
    emit metric
~~~

Không ánh xạ mọi giá trị lạ thành PAID hoặc một trạng thái thành công mặc định.

## 15. Thay đổi key và identity

Key có thể được dùng cho:

- Primary key.
- Join.
- Partitioning.
- Deduplication.
- Cache.
- Idempotency.
- Ordering.

Đổi customer_id sang composite key gồm tenant_id và customer_id có thể ảnh hưởng nhiều tầng hơn schema:

- Partition assignment thay đổi.
- State keyed operator cần chuyển.
- Cache key cần invalidate.
- Foreign key và materialized view cần cập nhật.
- Consumer cần biết key version.

Hãy xem key change là migration dữ liệu và trạng thái, không chỉ là rename column.

## 16. Expand–migrate–contract

Đây là mẫu triển khai hữu ích khi nhiều version cùng hoạt động:

~~~text
EXPAND
  Add new schema/field and compatibility path
       |
       v
MIGRATE
  Dual-write or adapt + backfill + validate
       |
       v
SWITCH
  Move consumers to the new contract
       |
       v
CONTRACT
  Stop old writes and remove old representation
~~~

Mỗi giai đoạn cần tiêu chí hoàn thành và điều kiện dừng. Không bước sang contract chỉ vì producer mới đã deploy; cần bằng chứng rằng consumer cũ, replay job và dữ liệu tồn đọng không còn phụ thuộc version cũ.

## 17. Giai đoạn expand

Expand chuẩn bị hệ thống để hiểu cả hợp đồng cũ và mới:

- Thêm cột hoặc field mới theo cách tương thích.
- Cập nhật schema registry.
- Triển khai reader có thể đọc cả hai dạng.
- Thêm adapter hoặc view chuyển đổi.
- Cập nhật catalog và documentation.
- Giữ nguyên đường ghi cũ trong thời gian chuyển tiếp.

Ở giai đoạn này, chưa xóa field cũ hoặc bắt buộc mọi producer phải gửi field mới.

## 18. Giai đoạn migrate

Migrate chuyển dữ liệu và consumer:

- Dual-write trong thời gian giới hạn nếu cần.
- Backfill dữ liệu lịch sử.
- Chuyển consumer theo từng nhóm.
- So sánh kết quả cũ và mới.
- Theo dõi lỗi parse, missing field và semantic mismatch.
- Xác nhận dữ liệu đến từ cả batch lẫn stream đã được xử lý.

Migrate phải có khả năng tiếp tục sau lỗi. Một job chạy lại không được nhân đôi dữ liệu hoặc áp dụng phép đổi đơn vị hai lần.

## 19. Giai đoạn switch

Switch là thời điểm consumer chính chuyển sang contract mới.

Có thể chuyển:

- Theo tenant.
- Theo phần trăm traffic.
- Theo consumer group.
- Theo partition hoặc shard.
- Theo thời điểm business boundary.

Giữ khả năng quan sát và rollback trong giai đoạn này. Một consumer có thể chạy phiên bản mới nhưng vẫn đọc dữ liệu cũ qua adapter; điều đó phải được đo để biết khi nào có thể contract.

## 20. Giai đoạn contract

Chỉ xóa representation cũ khi:

- Không còn producer ghi field cũ.
- Không còn consumer đọc field cũ.
- Backfill đã hoàn tất và được kiểm tra.
- Replay/archive policy đã xử lý dữ liệu cũ.
- Cache và materialized views đã được cập nhật.
- Dashboard và export không còn phụ thuộc.
- Rollback window đã kết thúc hoặc có kế hoạch roll-forward.

Xóa field cũ là thao tác có thể phá vỡ tương thích. Cần migration review và xác nhận từ owner của các consumer.

## 21. Dual-write: lợi ích và rủi ro

Dual-write ghi cùng một thay đổi vào cả representation cũ và mới:

~~~text
Business update
      |
      +----> old_amount
      |
      +----> amount.value + amount.currency
~~~

Dual-write giúp consumer cũ và mới cùng hoạt động, nhưng tạo nguy cơ hai bản ghi lệch nhau nếu một write thành công còn write kia thất bại.

Giảm rủi ro bằng cách:

- Ghi trong cùng transaction nếu cùng database.
- Dùng transactional outbox nếu phát event.
- Có idempotency key.
- Ghi nhận trạng thái đồng bộ.
- Có reconciliation job tìm bản ghi lệch.
- Xác định nguồn nào là source of truth trong giai đoạn chuyển tiếp.

Không coi hai write độc lập là atomic.

## 22. Dual-read và adapter

Dual-read cho phép consumer đọc field mới nếu có, nếu không thì chuyển đổi từ field cũ:

~~~text
if new_amount exists:
  use new_amount
else:
  adapt legacy_amount using legacy_currency
~~~

Adapter cần:

- Có version và owner.
- Xử lý null/missing rõ ràng.
- Không áp dụng conversion hai lần.
- Ghi metric số lần fallback.
- Có ngày hoặc điều kiện hết hiệu lực.

Nếu cả field cũ và mới cùng tồn tại nhưng mâu thuẫn, cần quy định field nào authoritative và ghi nhận conflict.

## 23. Backfill dữ liệu lịch sử

Backfill chuyển dữ liệu đã lưu sang contract mới:

~~~text
Read old records
      |
      v
Validate source version
      |
      v
Transform to new schema
      |
      v
Validate transformed record
      |
      v
Write new representation
      |
      v
Record checkpoint/progress
~~~

Backfill cần xác định:

- Phạm vi thời gian hoặc partition.
- Snapshot hoặc watermark đầu vào.
- Thứ tự xử lý.
- Retry và checkpoint.
- Error/quarantine handling.
- Tốc độ để không ảnh hưởng workload online.
- Cách đối soát số lượng và giá trị.

Không chạy backfill trên dữ liệu đang thay đổi mà không có chiến lược đồng bộ phần phát sinh sau snapshot.

## 24. Đồng bộ snapshot và change stream

Khi cần chuyển cả lịch sử và thay đổi mới, một cách phổ biến:

1. Chụp snapshot nhất quán tại vị trí S.
2. Backfill snapshot.
3. Đọc change stream bắt đầu sau S.
4. Áp dụng thay đổi theo thứ tự hoặc version.
5. Đối soát tới một watermark/offset mục tiêu.

Nếu snapshot và change stream không có ranh giới nhất quán, có thể bỏ sót hoặc áp dụng hai lần một thay đổi.

CDC connector cần cung cấp semantics về offset, transaction boundary, ordering và delete/tombstone.

## 25. Idempotent migration

Migration idempotent có thể chạy lại mà không làm dữ liệu sai thêm.

Ví dụ:

~~~text
if record.schema_version < 3:
  transform record from v2 to v3
  persist schema_version = 3
~~~

Không chỉ kiểm tra field mới có tồn tại. Cần version hoặc migration marker để biết record đã được chuyển theo quy tắc nào.

Với phép biến đổi không idempotent như nhân số tiền theo tỷ giá, chạy lại có thể tạo sai lệch lớn. Hãy lưu source version, transformation version và kết quả có thể xác minh.

## 26. Không ghi đè dữ liệu gốc khi chưa có đường khôi phục

Trong migration quan trọng, cân nhắc:

- Giữ raw source hoặc immutable event.
- Lưu mapping từ record cũ sang record mới.
- Ghi migration version.
- Lưu số lượng và checksum theo partition.
- Giữ snapshot trước cutover.

Raw source giúp chuyển đổi lại khi phát hiện mapping sai. Tuy nhiên, nó cần retention, quyền truy cập và bảo vệ dữ liệu theo chính sách.

## 27. Version hóa event

Event thường tồn tại lâu hơn một lần deploy. Mỗi event nên có schema version hoặc metadata tương đương:

~~~json
{
  "event_id": "evt-501",
  "event_type": "PaymentCaptured",
  "schema_version": 3,
  "occurred_at": "2026-12-09T10:15:00Z",
  "data": {
    "amount": {
      "value": "125.00",
      "currency": "USD"
    }
  }
}
~~~

Consumer dùng version để chọn decoder hoặc upcaster. Không đoán schema version từ việc field nào tình cờ có mặt nếu nhiều dạng payload có thể chồng lấn.

Event đã phát thường nên được xem là immutable. Khi ý nghĩa event thay đổi, phát event version mới hoặc event type mới và giữ khả năng đọc lịch sử.

## 28. Upcaster và adapter lịch sử

Upcaster chuyển event cũ thành model nội bộ mới khi đọc:

~~~text
PaymentCaptured v1
      |
      v
Upcaster v1 -> current model
      ^
      |
PaymentCaptured v2
      |
      v
Upcaster v2 -> current model
~~~

Upcaster nên:

- Thuần và xác định nếu có thể.
- Có test fixture cho từng version.
- Giữ lại thông tin không thể suy ra.
- Không tự bịa dữ liệu thiếu.
- Có thể chạy lại khi model nội bộ tiến hóa.

Nếu conversion cần dữ liệu bên ngoài như tỷ giá tại thời điểm giao dịch, phải lưu hoặc tham chiếu đúng snapshot của dữ liệu đó.

## 29. Schema registry và compatibility gate

Schema registry giúp quản lý schema version và kiểm tra compatibility trước khi producer phát hành.

Một CI gate có thể:

1. Lấy schema mới.
2. So sánh với version đang dùng.
3. Chạy compatibility rule đã chọn.
4. Chạy contract tests với consumer đại diện.
5. Từ chối deploy nếu có breaking change chưa được phê duyệt.

Compatibility gate chỉ kiểm tra những gì schema format mô tả. Nó không tự phát hiện đổi đơn vị, đổi timezone hay thay đổi nghĩa của status.

## 30. Quy tắc riêng của serialization format

Mỗi format có quy tắc evolution riêng:

- JSON thường cho phép consumer bỏ qua field lạ nếu parser được cấu hình như vậy.
- Avro dùng writer/reader schema resolution và default theo quy tắc của Avro.
- Protocol Buffers dựa trên field number; field number đã xóa không được tái sử dụng và nên reserve.
- Database schema có DDL, constraint, view và transaction semantics riêng.

Không áp một quy tắc compatibility chung cho mọi format. Với Protobuf, đổi tên field nhưng giữ field number có thể tương thích wire-format, nhưng source code/API name vẫn có thể cần migration. Không tái sử dụng field number đã bỏ.

## 31. Database schema migration

Đổi schema database cần tính tới application version đang chạy đồng thời.

Một ví dụ thêm cột:

~~~sql
ALTER TABLE payments
ADD COLUMN currency CHAR(3);
~~~

Tiếp theo:

- Deploy application có thể đọc cả cột cũ và mới.
- Ghi currency cho bản ghi mới.
- Backfill dữ liệu lịch sử theo quy tắc đã xác nhận.
- Validate null và domain.
- Chuyển query/view sang cột mới.
- Thêm NOT NULL hoặc constraint sau khi dữ liệu đạt yêu cầu.
- Chỉ xóa cột cũ sau giai đoạn contract.

DDL có thể khóa bảng hoặc làm thay đổi execution plan. Cần kiểm tra khả năng online migration của database cụ thể.

## 32. Migration và declarative specification

Không chỉ dữ liệu thay đổi; query, rule, DSL và desired-state document cũng cần version.

Một specification có thể khai báo:

~~~text
specification: revenue-report
version: 4
input_contract: payment-v3
output_contract: revenue-v2
~~~

Runtime cần biết:

- Spec được viết cho contract nào.
- Adapter nào có thể chuyển đổi input.
- Output có version nào.
- Engine version nào hỗ trợ grammar và operator.
- Policy nào áp dụng.

Không tự động diễn giải spec cũ theo semantics mới nếu điều đó làm thay đổi kết quả.

## 33. DSL grammar evolution

DSL cũng có thể tiến hóa:

- Thêm syntax mới.
- Đổi keyword.
- Thêm type hoặc operator.
- Thay quy tắc precedence.
- Thay semantics của default.
- Loại bỏ cú pháp cũ.

Compiler nên có grammar version hoặc migration tool cho source. AST/IR có thể được normalize sang canonical form, nhưng cần giữ source mapping để diagnostics và review.

Khi cú pháp cũ còn được hỗ trợ, warning deprecation nên nêu:

- Cú pháp nào sắp bị loại.
- Cách viết mới.
- Phiên bản cuối còn hỗ trợ.
- Công cụ kiểm tra hoặc tự động chuyển đổi.

## 34. Không nhầm AST compatibility với semantic compatibility

Một DSL source cũ có thể parse được bằng compiler mới nhưng kết quả khác vì:

- Operator overload được resolve khác.
- Null semantics thay đổi.
- Default timezone thay đổi.
- Optimizer có rewrite mới.
- Function implementation thay đổi.
- Type coercion thay đổi.

Do đó, test migration cần so sánh output trên fixture đại diện, không chỉ xác nhận parser thành công.

Nếu semantics cần giữ nguyên, gắn version cho language semantics hoặc function library và chọn behavior tương ứng khi chạy spec cũ.

## 35. Desired-state contract evolution

Desired-state document mô tả trạng thái đích. Khi field hoặc resource model thay đổi, controller cũ và mới có thể diễn giải cùng document khác nhau.

Ví dụ:

~~~yaml
apiVersion: platform.example/v1
kind: WorkerPool
spec:
  replicas: 4
~~~

Version mới có thể thay replicas bằng autoscaling policy:

~~~yaml
apiVersion: platform.example/v2
kind: WorkerPool
spec:
  scaling:
    min: 2
    max: 8
~~~

Không thể tự động chuyển replicas=4 thành min=2, max=8 nếu ý định nghiệp vụ chưa được xác định. Cần mapping hoặc yêu cầu người sở hữu spec quyết định.

## 36. Reconciliation trong thời gian chuyển version

Trong rollout, có thể tồn tại:

- Spec v1.
- Spec đã được convert sang v2.
- Controller v1.
- Controller v2.
- Observed resource được tạo từ generation cũ.

Controller nên công bố:

- Generation mong muốn.
- Generation đã quan sát hoặc reconcile.
- Contract version.
- Condition và lỗi conversion.
- Resource version đã áp dụng.

Không báo Ready chỉ vì document parse thành công. Cần xác nhận trạng thái thực tế thỏa desired state theo semantics version mới.

## 37. API versioning và adapter boundary

API có thể duy trì version theo path, header hoặc media type:

~~~text
/api/v1/payments
/api/v2/payments
~~~

Adapter ở boundary chuyển request/response của version bên ngoài sang model nội bộ:

~~~text
API v1 ----\
            +--> Canonical payment model --> Domain logic
API v2 ----/
~~~

Canonical model giúp domain logic không phải hiểu mọi version bên ngoài. Nhưng adapter không nên xóa thông tin cần thiết hoặc tự gán default làm thay đổi semantics.

## 38. Anti-corruption layer

Anti-corruption layer bảo vệ domain model khỏi khái niệm và quy tắc riêng của hệ thống tích hợp.

Nó có thể:

- Đổi tên field.
- Chuyển enum.
- Chuẩn hóa đơn vị.
- Map identity.
- Chuyển lỗi và retry semantics.
- Tách transaction model của đối tác khỏi domain model nội bộ.

Adapter nên có test riêng và telemetry để biết version cũ còn được dùng bao nhiêu. Không để mapping phức tạp bị rải khắp mọi consumer.

## 39. Migration giữa hai hệ thống có consistency khác nhau

Khi tích hợp hai hệ thống, có thể một bên hỗ trợ transaction còn bên kia chỉ hỗ trợ eventual consistency.

Không thể giả định một transaction database bao phủ cả:

- Database nội bộ.
- Message broker.
- HTTP API của đối tác.
- Object storage.

Thiết kế cần xác định consistency boundary và trạng thái trung gian. Dùng outbox, inbox, idempotency và reconciliation để xử lý trường hợp một bước thành công còn bước khác thất bại.

## 40. Transactional outbox khi thay đổi event contract

Nếu database update và publish event phải nhất quán, transactional outbox ghi thay đổi nghiệp vụ và event record trong cùng transaction:

~~~text
Database transaction
  - update payment row
  - insert outbox event v3
          |
          v
Outbox publisher
          |
          v
Message broker
~~~

Publisher có thể gửi lặp sau lỗi. Consumer cần idempotency theo event ID hoặc inbox deduplication.

Khi đổi event schema, outbox record cần lưu version và payload đúng contract. Không serialize lại event lịch sử bằng schema mới nếu điều đó làm thay đổi nội dung hoặc semantics của sự kiện đã xảy ra.

## 41. Retry, ordering và idempotency trong migration

Migration job và consumer có thể retry. Hãy định nghĩa:

- Stable migration key.
- Event ID và source offset.
- Idempotency key cho write.
- Ordering theo aggregate hoặc partition.
- Version check để từ chối update cũ.
- Dead-letter và replay policy.

Nếu hai version cùng ghi một entity, cần quy định version nào authoritative. Một event cũ đến trễ không được ghi đè trạng thái mới hơn chỉ vì consumer xử lý sau.

## 42. Data validation trước và sau chuyển đổi

Validation trước migration:

- Schema và type có hợp lệ không?
- Có null/missing ngoài dự kiến không?
- Domain value có nằm trong giới hạn không?
- Key có unique không?
- Relationship có toàn vẹn không?
- Dữ liệu có đúng tenant và source snapshot không?

Validation sau migration:

- Số record có khớp không?
- Tổng hoặc aggregate quan trọng có được bảo toàn không?
- Key mapping có bijective hoặc theo cardinality đã định không?
- Không còn record ở trạng thái chuyển dở?
- Consumer mới có đọc được dữ liệu?
- Constraint mới có được thỏa?

Không chỉ kiểm tra số row. Một migration có thể giữ nguyên cardinality nhưng thay đổi sai giá trị.

## 43. Reconciliation giữa nguồn cũ và mới

Reconciliation so sánh hai representation:

~~~text
Legacy source
     |
     v
Transform to canonical form
     |
     +------------------+
                        |
New representation ----+--> Compare by stable key
                             |
                             v
                       Match / Mismatch
~~~

So sánh theo stable key và quy tắc normalization đã công bố.

Các kết quả cần phân loại:

- Match.
- Missing in new.
- Missing in old.
- Value mismatch.
- Duplicate key.
- Invalid source record.
- Not comparable.

Không gom mọi trường hợp vào một checksum mismatch chung nếu cần tìm nguyên nhân.

## 44. Canary migration và progressive rollout

Không nhất thiết chuyển toàn bộ dữ liệu hoặc consumer cùng lúc.

Có thể:

1. Chọn một tenant hoặc partition nhỏ.
2. Chạy transform và dual-read.
3. So sánh output.
4. Theo dõi error rate, latency và mismatch.
5. Tăng dần phạm vi.
6. Dừng rollout nếu vượt ngưỡng.

Canary cần chọn nhóm đại diện, gồm dữ liệu biên và các trường hợp đặc biệt. Chỉ chọn dữ liệu đơn giản có thể bỏ sót lỗi ở null, currency, timezone hoặc duplicate.

## 45. Rollback và roll-forward

Rollback quay về version trước. Nó an toàn khi:

- Dữ liệu mới vẫn có thể biểu diễn bằng schema cũ.
- Writer mới chưa tạo giá trị mà reader cũ không hiểu.
- Migration có bản sao hoặc mapping đảo ngược.
- Side effect có thể được bù trừ.

Nếu đã ghi dữ liệu không thể biểu diễn ở schema cũ, rollback code có thể làm mất thông tin. Khi đó roll-forward thường an toàn hơn: sửa version mới để đọc và xử lý đúng dữ liệu đã tạo.

Kế hoạch cần nói rõ:

- Điều kiện rollback.
- Thời gian rollback window.
- Dữ liệu nào sẽ bị mất hoặc không thể đảo ngược.
- Cách khôi phục consumer.
- Cách xử lý event đã phát.

## 46. Backward compatibility của output và consumer

Không chỉ input contract cần tương thích. Output cũng có consumer:

- API response.
- Event downstream.
- Materialized view.
- Export file.
- Dashboard.
- Rule hoặc model khác.

Thêm field vào output có thể ảnh hưởng consumer parse nghiêm ngặt. Đổi thứ tự hoặc tên cột có thể phá mapping theo vị trí.

Hãy kiểm thử consumer-driven contract và công bố deprecation trước khi xóa field hoặc event type.

## 47. Consumer-driven contract testing

Consumer-driven contract test ghi lại kỳ vọng thực tế của consumer:

- Endpoint hoặc event type được dùng.
- Field bắt buộc.
- Kiểu và semantics cần thiết.
- Error behavior.
- Authentication scope.
- Version được hỗ trợ.

Producer chạy test với các contract này trước khi deploy.

Không để một consumer tự ý áp đặt mọi implementation detail lên producer. Contract nên mô tả hành vi mà consumer thực sự phụ thuộc, tránh khóa chặt những chi tiết không thuộc interface.

## 48. Contract tests cho declarative specification

Với query, DSL hoặc rule, fixture nên kiểm tra:

- Source contract version.
- Field và type resolution.
- Null/missing semantics.
- Operator và function version.
- Output schema.
- Invariant nghiệp vụ.
- Kết quả trên dữ liệu cũ và mới.

Một query parse thành công chưa đủ. Test cần xác nhận semantics trên các version contract được hỗ trợ.

Nếu engine tối ưu query, có thể chạy differential test giữa plan reference và optimized plan trên cùng snapshot.

## 49. Kiểm thử migration theo ma trận version

Tạo ma trận producer/consumer:

| Producer | Consumer | Kỳ vọng |
| --- | --- | --- |
| v1 | v1 | Baseline |
| v1 | v2 | New reader đọc old data |
| v2 | v1 | Old reader đọc new data nếu forward-compatible |
| v2 | v2 | Target behavior |

Không phải mọi cặp đều cần được hỗ trợ. Nhưng các cặp có thể cùng tồn tại trong rollout phải được kiểm thử.

Với nhiều version lịch sử, kiểm tra transitive compatibility và replay từ dữ liệu archive.

## 50. Observability trong quá trình chuyển đổi

Theo dõi:

- Số record theo schema version.
- Tỷ lệ producer/consumer dùng version cũ.
- Số lần adapter fallback.
- Backfill progress và lag.
- Số record invalid/quarantine.
- Mismatch theo field và partition.
- Retry và duplicate.
- Consumer lag.
- Error rate và latency.
- Số request còn gọi API version cũ.

Đặt ngưỡng dừng rollout và điều kiện contract dựa trên số liệu. Không xóa compatibility path chỉ vì metric trong một khoảng ngắn bằng 0 nếu còn replay hoặc batch job chạy theo lịch dài.

## 51. Deprecation và thông báo thay đổi

Thông báo deprecation nên nêu:

- Contract/version bị deprecate.
- Lý do và tác động.
- Version thay thế.
- Mapping hoặc migration guide.
- Ngày bắt đầu warning.
- Ngày ngừng hỗ trợ dự kiến.
- Cách kiểm tra consumer còn sử dụng.
- Owner để xử lý ngoại lệ.

Deprecation không phải là xóa ngay. Cần thời gian để consumer nâng cấp và dữ liệu cũ được xử lý.

## 52. Ví dụ end-to-end: chuyển payment amount sang amount + currency

### Contract cũ

~~~json
{
  "payment_id": "P-100",
  "amount": "125.00"
}
~~~

Contract cũ ngầm giả định mọi amount đều là USD.

### Contract mới

~~~json
{
  "payment_id": "P-100",
  "amount": {
    "value": "125.00",
    "currency": "USD"
  },
  "contract_version": 2
}
~~~

Không thể dual-write hai kiểu khác nhau vào cùng một field amount trong cùng payload. Trong giai đoạn chuyển tiếp, giữ amount dạng chuỗi cho consumer cũ và thêm field tạm amount_v2 cho consumer mới:

~~~json
{
  "payment_id": "P-100",
  "amount": "125.00",
  "amount_v2": {
    "value": "125.00",
    "currency": "USD"
  },
  "contract_version": 1,
  "schema_revision": 2
}
~~~

Sau khi consumer cũ ngừng hoạt động, contract chính thức v2 có thể dùng cấu trúc amount dạng object như ví dụ phía trên và loại bỏ field chuyển tiếp amount_v2.

Trong payload chuyển tiếp, contract_version vẫn là 1 vì semantics cũ còn được duy trì; schema_revision tăng để biểu thị field bổ sung. Contract chính thức v2 đổi cấu trúc và semantics của amount.

Payload chuyển tiếp chỉ phù hợp nếu consumer v1 bỏ qua field lạ. Nếu consumer v1 từ chối unknown fields, cần dùng topic/endpoint version riêng hoặc adapter ở boundary thay vì gửi chung payload.

### Kế hoạch chuyển đổi

1. Expand: thêm amount_v2, giữ amount dạng chuỗi; reader mới hiểu cả contract cũ và field chuyển tiếp.
2. Producer dual-write với currency được xác định từ nguồn nghiệp vụ.
3. Backfill record cũ bằng USD chỉ khi contract cũ thực sự bảo đảm giả định này.
4. Reconcile theo payment_id, so sánh decimal value và currency.
5. Chuyển consumer mới sang amount_v2.value + amount_v2.currency.
6. Theo dõi fallback và consumer version cũ.
7. Ngừng ghi field cũ sau khi không còn consumer.
8. Contract: công bố cấu trúc amount object của v2, bỏ amount dạng chuỗi và field chuyển tiếp amount_v2 sau deprecation và rollback window.

### Các trường hợp cần xử lý

- Record cũ không có bằng chứng currency: quarantine hoặc giữ UNKNOWN, không tự gán USD.
- Currency không hợp lệ: từ chối hoặc đưa vào dead-letter theo policy.
- Decimal scale không hợp lệ: không làm tròn ngầm.
- Consumer cũ chỉ đọc amount dạng chuỗi; không gửi cấu trúc object vào field đó trước khi consumer được nâng cấp.
- Event replay: dùng schema_version và upcaster tương ứng.

### Tiêu chí hoàn tất

- Không còn producer ghi field cũ.
- Không còn consumer đọc field cũ.
- Backfill và reconciliation đạt ngưỡng đã thống nhất.
- Không còn record có currency chưa xác định ngoài danh sách xử lý.
- Query và report mới cho kết quả đúng trên dữ liệu lịch sử lẫn dữ liệu mới.

## 53. Checklist thiết kế một migration contract

Trước khi triển khai, hãy xác minh:

- Contract owner và consumer inventory đã rõ chưa?
- Structural và semantic changes đã được tách chưa?
- Version và compatibility direction được định nghĩa chưa?
- Null, missing, default, unit và timezone có semantics rõ không?
- Key và ordering có thay đổi không?
- Có adapter hoặc upcaster cho dữ liệu cũ không?
- Expand–migrate–switch–contract có tiêu chí từng bước không?
- Dual-write có transaction/outbox và idempotency không?
- Snapshot và CDC có ranh giới nhất quán không?
- Backfill có checkpoint, retry và quarantine không?
- Validation có so sánh value, key và invariant không?
- Spec/query/rule có version theo input/output contract không?
- API/event/database/DSL/desired-state consumers có contract tests không?
- Rollback có thực sự đảo ngược được không?
- Có metric cho fallback, lag, mismatch và old-version usage không?
- Điều kiện contract có được xác nhận bởi các consumer owner không?

## Kết luận

Khi hợp đồng thay đổi, hệ thống phải tiến hóa đồng thời cách biểu diễn dữ liệu và cách đặc tả diễn giải dữ liệu đó. Expand–migrate–switch–contract tạo một lộ trình để nhiều version cùng tồn tại; adapter, upcaster, backfill, CDC và reconciliation giúp chuyển dữ liệu có kiểm soát.

Hãy đánh giá cả cấu trúc lẫn semantics. Một payload mới có thể parse thành công nhưng vẫn sai nếu đơn vị, timezone, key hoặc ý nghĩa trạng thái thay đổi. Version hóa contract, kiểm tra compatibility, giữ source of truth rõ ràng, làm migration idempotent và xác nhận bằng contract tests sẽ giúp producer, consumer và declarative engine cùng chuyển sang mô hình mới mà không làm sai dữ liệu hoặc kết quả.
