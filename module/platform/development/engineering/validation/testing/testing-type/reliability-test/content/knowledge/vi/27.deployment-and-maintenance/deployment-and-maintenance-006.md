# Tương thích schema, cấu hình và định dạng message

## Mục tiêu

Một bản triển khai có thể làm service khởi động thành công nhưng phá vỡ giao tiếp giữa các phiên bản đang cùng chạy. Producer mới gửi một field mà consumer cũ không hiểu; consumer mới yêu cầu field mà message cũ chưa có; cấu hình được thêm nhưng giá trị mặc định làm thay đổi hành vi; hoặc một field đổi kiểu khiến quá trình deserialize thất bại. Trong rolling deployment, các phiên bản cũ và mới thường cùng tồn tại trong một khoảng thời gian, vì vậy tính tương thích phải được kiểm tra trên toàn bộ đường giao tiếp.

Schema, cấu hình và định dạng message tạo thành hợp đồng giữa các thành phần. Schema mô tả cấu trúc và ý nghĩa dữ liệu; message format xác định cách dữ liệu được mã hóa và truyền; configuration quyết định cách mỗi phiên bản diễn giải và xử lý dữ liệu đó. Một thay đổi riêng lẻ có vẻ nhỏ vẫn có thể phá hợp đồng nếu consumer, producer, deployment hoặc rollback không cùng được cập nhật.

Bài học này thuộc chương **Triển khai và bảo trì** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách phân loại backward/forward compatibility, thay đổi schema an toàn, quản lý version và format message, kiểm tra cấu hình giữa các phiên bản, triển khai theo expand-and-contract, và xác minh rollback/replay. Mục tiêu là chứng minh các thành phần có thể giao tiếp đúng trong suốt quá trình rollout, failover và phục hồi, kể cả khi hệ thống tạm thời chạy nhiều phiên bản.

## 1. Hợp đồng schema, cấu hình và message

Ba nhóm hợp đồng liên quan nhưng có phạm vi khác nhau:

| Hợp đồng | Mô tả | Ví dụ thay đổi | Lỗi có thể xảy ra |
|---|---|---|---|
| Schema | Cấu trúc, kiểu, ràng buộc và ý nghĩa dữ liệu | Thêm field, đổi kiểu, đổi enum | Parse lỗi, mất dữ liệu, hiểu sai ý nghĩa |
| Message format | Cách serialize, envelope, encoding và metadata truyền tải | JSON sang Avro, đổi field number, đổi content type | Consumer không deserialize được hoặc đọc sai field |
| Configuration | Giá trị điều khiển hành vi runtime | Thêm timeout, đổi default, đổi tên key | Service không khởi động, hành vi lệch giữa phiên bản |

Ví dụ, một message có field **retry_after_ms**:
- Schema xác định field này là integer, optional hay required.
- Message format xác định cách field được encode và phiên bản schema được tham chiếu.
- Configuration có thể quy định consumer có tôn trọng giá trị retry hay dùng một giới hạn runtime khác.

Nếu schema cho phép field nhưng consumer bỏ qua nó, đó có thể là hành vi hợp lệ. Nếu config bắt buộc field phải có nhưng producer cũ không gửi, rollout có thể gây lỗi dù serializer vẫn parse thành công.

### Compatibility là thuộc tính của cặp thành phần

Không thể kết luận một schema “compatible” nếu không nói rõ:
- Producer nào tạo dữ liệu.
- Consumer nào đọc dữ liệu.
- Phiên bản nào đang chạy đồng thời.
- Message cũ có thể còn trong queue bao lâu.
- Dữ liệu có được lưu và đọc lại sau nhiều ngày/tháng không.
- Có replay từ archive hoặc dead-letter queue không.
- Rollback có đưa consumer cũ trở lại không.

Hãy kiểm tra ma trận producer/consumer và dữ liệu lưu trữ, thay vì chỉ kiểm tra schema mới so với schema liền trước.

## 2. Phân biệt backward, forward và full compatibility

Các thuật ngữ này thường được dùng trong schema evolution, nhưng cách đặt tên có thể khác giữa registry và công cụ. Trong bài học này, dùng định nghĩa theo hướng consumer:

- **Backward compatibility:** consumer mới có thể đọc dữ liệu được tạo theo schema cũ.
- **Forward compatibility:** consumer cũ có thể đọc dữ liệu được tạo theo schema mới.
- **Full compatibility:** cả hai chiều đều được hỗ trợ: consumer mới đọc dữ liệu cũ và consumer cũ đọc dữ liệu mới.
- **Transitive compatibility:** kiểm tra tương thích với nhiều phiên bản trước đó trong phạm vi được cấu hình, không chỉ phiên bản ngay trước.

Ví dụ:

| Producer tạo | Consumer đọc | Câu hỏi |
|---|---|---|
| Schema v1 | Consumer v2 | Consumer mới có đọc được message cũ? |
| Schema v2 | Consumer v1 | Consumer cũ có chịu được message mới? |
| Schema v3 | Consumer v1 | Có tương thích xuyên nhiều lần thay đổi? |
| Schema v1 trong archive | Consumer v3 | Có replay dữ liệu lưu lâu dài được? |

### Ví dụ thêm field

Schema v1:

~~~json
{
  "order_id": "string",
  "amount": "number"
}
~~~

Schema v2 thêm field tùy chọn:

~~~json
{
  "order_id": "string",
  "amount": "number",
  "currency": "string"
}
~~~

Nếu consumer v1 bỏ qua field không biết và serializer hỗ trợ unknown fields, nó có thể đọc message v2. Consumer v2 cũng có thể đọc message v1 nếu currency có default hoặc được xử lý như optional. Nhưng nếu consumer v2 yêu cầu currency luôn có giá trị hợp lệ, message cũ có thể parse được mà vẫn thất bại ở validation hoặc business logic.

Do đó, parse compatibility chưa đủ. Cần kiểm tra semantic compatibility: consumer hiểu đúng ý nghĩa và có thể xử lý dữ liệu thiếu/khác phiên bản.

## 3. Phân biệt parse compatibility và semantic compatibility

Một message có thể deserialize thành công nhưng vẫn mang ý nghĩa sai.

Ví dụ:
- Field amount vẫn là number nhưng đổi đơn vị từ đồng sang xu.
- Field status vẫn là string nhưng thêm trạng thái mới mà consumer cũ xử lý mặc định thành PAID.
- Timestamp vẫn là integer nhưng đổi từ seconds sang milliseconds.
- Field customer_id được tái sử dụng cho external account ID thay vì internal ID.
- null được diễn giải thành “không thay đổi” ở phiên bản này nhưng “xóa giá trị” ở phiên bản khác.

Cần kiểm tra hai lớp:

1. **Structural compatibility:** dữ liệu có thể được parse, validate và map đúng field.
2. **Semantic compatibility:** giá trị được hiểu đúng, giữ invariant và tạo hành vi nghiệp vụ tương thích.

Schema registry hoặc compiler thường kiểm tra một phần cấu trúc. Contract test và integration test phải kiểm tra semantics, đặc biệt với tiền tệ, timestamp, trạng thái, identity, đơn vị đo và quy tắc null/default.

## 4. Những thay đổi schema thường an toàn và rủi ro

Không có quy tắc “thêm field luôn an toàn”. Tính an toàn phụ thuộc serializer, consumer behavior, validation và thời gian dữ liệu tồn tại.

| Thay đổi | Mức rủi ro thường gặp | Điều cần xác minh |
|---|---|---|
| Thêm field optional | Thấp đến trung bình | Consumer cũ bỏ qua được; consumer mới có default |
| Thêm field required | Cao | Producer cũ chưa gửi field sẽ làm consumer mới lỗi |
| Xóa field | Cao | Consumer cũ hoặc replay còn cần field |
| Đổi tên field | Cao | Reader/writer mapping, alias và thời gian chuyển đổi |
| Đổi kiểu dữ liệu | Cao | Parse, precision, range và semantics |
| Thêm enum value | Trung bình đến cao | Consumer cũ xử lý unknown value ra sao |
| Đổi default | Trung bình đến cao | Message thiếu field có đổi hành vi không |
| Nới giới hạn | Tùy hệ thống | Consumer, storage và downstream có chịu được giá trị mới |
| Siết validation | Cao | Dữ liệu cũ có còn hợp lệ không |
| Đổi meaning nhưng giữ tên | Rất cao | Có thể parse thành công nhưng gây sai nghiệp vụ |

### Thêm field optional

Một field mới thường an toàn hơn khi:
- Producer cũ không gửi field đó.
- Consumer mới có default hoặc nhánh xử lý khi thiếu.
- Consumer cũ bỏ qua field không biết.
- Schema format hỗ trợ unknown field theo đúng cách dự kiến.
- Không có logic downstream giả định field luôn hiện diện.

### Xóa hoặc đổi tên field

Thường nên dùng giai đoạn deprecation:
1. Thêm field mới.
2. Producer ghi cả field cũ và mới trong một thời gian.
3. Consumer đọc field mới, fallback field cũ.
4. Theo dõi mức sử dụng field cũ.
5. Chờ mọi consumer và replay window không còn cần field cũ.
6. Ngừng ghi field cũ.
7. Chỉ xóa field sau khi hết thời hạn tương thích đã xác định.

Không đổi tên bằng cách xóa field cũ và thêm field mới trong một release duy nhất nếu phiên bản cũ/mới cùng chạy hoặc message cũ còn tồn tại.

## 5. Quản lý enum và giá trị chưa biết

Enum thường tạo rủi ro khi producer thêm giá trị mới nhưng consumer cũ chỉ biết tập giá trị cũ.

Ví dụ consumer v1 biết:

~~~text
PENDING
APPROVED
REJECTED
~~~

Producer v2 thêm:

~~~text
REQUIRES_REVIEW
~~~

Consumer cũ có thể:
- Từ chối message khi deserialize.
- Map giá trị mới thành UNKNOWN.
- Bỏ qua event.
- Chọn nhánh default không an toàn.
- Làm crash worker và tạo retry loop.

### Quy tắc xử lý unknown enum

- Có một giá trị UNKNOWN/UNRECOGNIZED nếu format hỗ trợ.
- Không map unknown status sang một trạng thái thành công.
- Ghi log có cấu trúc và metric theo event type/version.
- Quarantine hoặc dead-letter nếu không thể xử lý an toàn.
- Không làm mất raw value nếu cần điều tra/replay.
- Kiểm tra các state transition và invariant.
- Có policy nâng cấp consumer trước hay producer trước.

Với protobuf, enum nên giữ các numeric value đã phát hành và không tái sử dụng số đã xóa; giá trị chưa biết cần được xử lý theo semantics của runtime và generated code. Với JSON, consumer nên có nhánh cho string chưa biết nếu contract cho phép. Quy tắc cụ thể phụ thuộc schema language và library đang dùng.

## 6. Đổi kiểu dữ liệu, precision và đơn vị

Đổi kiểu có thể phá dữ liệu hoặc tạo sai số dù quá trình parse không báo lỗi.

Ví dụ:
- Integer sang floating point có thể mất precision với số lớn.
- Seconds sang milliseconds làm thời gian tăng gấp 1.000 lần.
- Decimal sang binary floating point có thể gây sai số tiền tệ.
- String ID sang integer có thể làm mất leading zero.
- Signed sang unsigned có thể làm giá trị âm không còn biểu diễn được.
- Một field có range mới vượt giới hạn consumer cũ.

### Cách chuyển đổi an toàn

- Kiểm kê range và dữ liệu thực tế đang lưu.
- Xác định đơn vị và semantics chính xác.
- Thêm field mới với tên/đơn vị rõ ràng khi cần.
- Dual-write trong thời gian chuyển đổi.
- Dual-read với thứ tự ưu tiên được định nghĩa.
- Backfill dữ liệu cũ có thể kiểm chứng.
- So sánh giá trị cũ và mới bằng invariant.
- Chỉ xóa field cũ sau khi consumer và archive không còn cần.

Với dữ liệu tài chính, dùng kiểu decimal hoặc integer theo đơn vị nhỏ nhất với range được định nghĩa; không thay đổi đơn vị ngầm mà không version hóa contract.

## 7. Null, absent và default không giống nhau

Ba trạng thái có thể mang nghĩa khác:
- **Absent:** field không xuất hiện.
- **Null:** field xuất hiện nhưng giá trị null.
- **Default:** consumer hoặc schema gán giá trị khi field không có.

Ví dụ trong API cập nhật profile:
- Absent có thể nghĩa là giữ nguyên field.
- Null có thể nghĩa là xóa field.
- Empty string có thể nghĩa là đặt thành chuỗi rỗng.
- Default có thể được áp dụng khi tạo record mới nhưng không phải khi cập nhật.

Nếu serializer hoặc mapper gộp các trạng thái này, consumer có thể vô tình xóa dữ liệu hoặc ghi đè giá trị.

### Cần quy định rõ

- Field optional có cho phép null không?
- Absent được hiểu là không thay đổi hay dùng default?
- Default được áp dụng ở producer, schema, consumer hay database?
- Default có thay đổi theo version không?
- Khi đọc dữ liệu cũ, default nào được áp dụng?
- Khi patch/update, null có nghĩa xóa hay không cung cấp giá trị?

Contract test nên có case absent, null, empty và explicit default cho mọi field có semantics quan trọng.

## 8. Versioning schema và message envelope

Một message nên mang đủ metadata để consumer biết cách diễn giải nội dung. Có thể dùng schema ID, schema version hoặc content type có version.

Ví dụ envelope:

~~~json
{
  "message_id": "msg-91a",
  "event_id": "evt-72b",
  "event_type": "OrderUpdated",
  "schema_name": "order.updated",
  "schema_version": 4,
  "content_type": "application/json",
  "producer": "order-service",
  "occurred_at": "2026-12-10T04:20:00Z",
  "correlation_id": "journey-42",
  "payload": {
    "order_id": "order-1007",
    "status": "APPROVED"
  }
}
~~~

Đây là ví dụ minh họa. Hệ thống có thể dùng schema registry ID, media type parameter hoặc binary header thay cho field trong JSON.

### Versioning policy

Chọn và ghi rõ:
- Version thuộc message type, schema hay API.
- Version có tăng theo thay đổi cấu trúc hay semantic.
- Consumer chọn schema theo ID hay theo content type.
- Có hỗ trợ nhiều version đồng thời không.
- Bao lâu thì ngừng hỗ trợ version cũ.
- Archive giữ schema descriptor ở đâu.
- Replay tool chọn decoder theo version nào.

Không suy version chỉ từ deployment build. Một build mới có thể vẫn phát message schema cũ; một consumer build cũ có thể đọc được nhiều schema version.

## 9. Những lưu ý theo định dạng message phổ biến

### JSON

- Field thường được nhận diện bằng tên.
- Consumer có thể bỏ qua field không biết, nhưng không phải library nào cũng mặc định như vậy.
- Cần kiểm tra required, nullable, default và additional properties.
- Kiểu number không phân biệt integer/decimal theo cùng cách ở mọi runtime.
- Enum thường được biểu diễn bằng string và cần xử lý unknown value.
- Thứ tự key không nên mang ý nghĩa.

### Protocol Buffers

- Field number là một phần của wire contract.
- Không đổi field number đã phát hành sang ý nghĩa khác.
- Khi xóa field, reserve số và tên nếu schema language hỗ trợ.
- Thêm field mới thường tương thích hơn nếu reader cũ bỏ qua unknown field.
- Không tái sử dụng enum numeric value đã phát hành.
- Kiểm tra generated code và behavior của runtime version.

### Avro

- Reader schema và writer schema có thể được dùng cùng nhau để resolve field.
- Default của reader schema ảnh hưởng cách đọc field vắng mặt trong writer schema.
- Field name, type promotion và union cần được kiểm tra theo resolution rules.
- Schema registry compatibility mode cần được cấu hình theo nhu cầu backward/forward/transitive.

### CSV hoặc định dạng positional

- Thứ tự cột có thể là một phần của contract.
- Thêm cột ở giữa có thể làm consumer đọc lệch field.
- Header, delimiter, quoting, encoding và null representation phải được quy định.
- Consumer cần xử lý cột mới/thiếu theo policy.
- Không suy schema từ vị trí cột nếu file không có header/version rõ.

Không có một quy tắc tương thích áp dụng giống nhau cho mọi serializer. Hãy chạy test với đúng library, runtime và cấu hình production-like.

## 10. Quản lý cấu hình như một hợp đồng versioned

Cấu hình có thể thay đổi hành vi của schema và message consumer. Một field config mới có thể làm thay đổi timeout, retry, batch size, validation mode, routing hoặc feature flag.

Ví dụ:

~~~yaml
consumer:
  max_batch_size: 100
  processing_timeout_ms: 3000
  retry:
    max_attempts: 5
    backoff_ms: 250
  unknown_enum_policy: quarantine
~~~

Khi phiên bản mới thêm unknown_enum_policy, các phiên bản cũ có thể không biết field này. Nếu parser từ chối unknown key, rolling deployment có thể làm process cũ restart hoặc không load được config mới. Nếu parser bỏ qua key, hành vi cũ vẫn chạy nhưng có thể không đạt policy mong muốn.

### Config schema nên mô tả

- Key name và type.
- Required/optional.
- Default value.
- Allowed range/enum.
- Unit và semantics.
- Scope: global, service, instance, tenant hoặc route.
- Secret/reference hay plain value.
- Có thể reload động hay cần restart.
- Version introduced/deprecated/removed.
- Dependency hoặc constraint giữa các key.

### Validation

Kiểm tra:
- Type và range.
- Enum value.
- Required key.
- Cross-field constraints.
- Dependency với version phần mềm.
- Giá trị secret reference có tồn tại mà không lộ secret.
- Default được áp dụng đúng.
- Unknown key theo policy.
- Config source precedence.

Không chấp nhận config sai rồi âm thầm dùng default nếu điều đó làm thay đổi semantics quan trọng. Với key critical, fail-fast có thông báo rõ thường an toàn hơn chạy với cấu hình không đúng.

## 11. Default, precedence và dynamic configuration

Một giá trị có thể đến từ nhiều nguồn:
- Built-in default.
- File cấu hình.
- Environment variable.
- Command-line argument.
- Secret/config service.
- Feature flag.
- Runtime override.

Cần quy định thứ tự precedence và cách quan sát giá trị hiệu lực. Hai instance cùng version có thể chạy khác hành vi nếu nhận config khác nhau.

### Kiểm tra default

Khi thêm key mới:
- Consumer cũ không biết key đó xử lý ra sao.
- Consumer mới khi key vắng mặt có dùng default đúng không.
- Config template cũ có tương thích với binary mới không.
- Config mới có được binary cũ chấp nhận không.
- Default có phù hợp production, staging và test không.
- Default có làm thay đổi hành vi so với phiên bản trước không.

### Dynamic reload

Nếu config reload không cần restart:
- Thay đổi có atomic không?
- Một request có thể đọc nửa cấu hình cũ và nửa cấu hình mới không?
- Có validation trước khi activate không?
- Nếu reload lỗi, process giữ config cũ hay chuyển trạng thái lỗi?
- Có version/digest và timestamp cho mỗi lần activate không?
- Rollback config có thể thực hiện nhanh và kiểm chứng được không?

Một config snapshot cần gắn với instance và thời điểm có hiệu lực. Chỉ lưu file mong muốn trong repository không chứng minh process đã dùng giá trị đó.

## 12. Expand-and-contract cho thay đổi không tương thích

Khi cần xóa field, đổi tên hoặc đổi semantics, dùng migration nhiều giai đoạn để tránh yêu cầu mọi producer/consumer được nâng cấp đồng thời.

Một trình tự điển hình:

~~~text
Giai đoạn 1: EXPAND
  - Thêm field/format mới
  - Consumer chấp nhận cả cũ và mới
  - Producer vẫn giữ dữ liệu cũ

Giai đoạn 2: MIGRATE
  - Producer ghi field mới (có thể dual-write)
  - Consumer ưu tiên field mới, fallback field cũ
  - Theo dõi usage và mismatch

Giai đoạn 3: VERIFY
  - Backfill dữ liệu lưu trữ
  - Xác minh mọi consumer đã hỗ trợ field mới
  - Kiểm tra replay và rollback window

Giai đoạn 4: CONTRACT
  - Ngừng ghi field cũ
  - Chờ hết retention/replay window
  - Xóa field cũ trong release sau
~~~

### Ví dụ đổi customer_name thành display_name

1. Thêm display_name nhưng giữ customer_name.
2. Consumer mới đọc display_name, fallback customer_name.
3. Producer ghi cả hai field với cùng semantics.
4. So sánh giá trị và theo dõi consumer version.
5. Backfill record cũ.
6. Ngừng ghi customer_name sau khi consumer cũ không còn hoạt động.
7. Chờ archive và replay window kết thúc.
8. Xóa field cũ trong một thay đổi riêng.

Nếu dual-write hai field không thể bảo đảm nhất quán, cần chọn một nguồn truth và quy tắc xử lý mismatch. Không để hai field có thể mang hai giá trị khác nhau mà không có cách phát hiện.

## 13. Rolling deployment với producer và consumer khác phiên bản

Trong rolling deployment, các instance không đổi phiên bản cùng lúc. Vì vậy, có thể tồn tại các cặp:
- Producer cũ → consumer cũ.
- Producer cũ → consumer mới.
- Producer mới → consumer cũ.
- Producer mới → consumer mới.

Cần xác định cặp nào có thể cùng tồn tại và trong bao lâu.

### Ma trận compatibility

| Producer | Consumer | Điều kiện cần |
|---|---|---|
| P1 | C1 | Baseline cũ hoạt động |
| P1 | C2 | Consumer mới đọc được message cũ |
| P2 | C1 | Consumer cũ chịu được message mới hoặc producer chưa bật field mới |
| P2 | C2 | Cặp phiên bản đích hoạt động |
| P2 | C1 sau rollback | Rollback vẫn đọc được message đã phát trong rollout |
| P1 | C2 sau failback | Consumer mới tiếp tục đọc dữ liệu cũ còn trong queue |

Kiểm tra P2→C1 thường bị bỏ sót. Một bản triển khai producer mới có thể phát message mà consumer cũ chưa hiểu trước khi toàn bộ consumer được nâng cấp.

### Thứ tự triển khai thường an toàn

Với thay đổi additive:
1. Triển khai consumer có thể đọc cả schema cũ và mới.
2. Xác minh consumer mới với dữ liệu cũ.
3. Triển khai producer hỗ trợ schema mới nhưng chưa bật field mới nếu cần.
4. Bật phát field mới theo canary hoặc feature flag.
5. Quan sát lỗi parse, unknown field và business outcome.
6. Chỉ loại bỏ hỗ trợ cũ sau khi hết rollback/replay window.

Thứ tự cụ thể phụ thuộc ai tạo và ai đọc dữ liệu. Nếu consumer cũ không thể đọc format mới, producer không được phát format mới cho tới khi mọi consumer liên quan đã nâng cấp hoặc có routing tách biệt.

## 14. Rollback và mixed-version recovery

Rollback binary không tự động rollback dữ liệu hoặc message đã phát. Producer mới có thể đã ghi schema v2 vào queue; sau rollback, consumer v1 quay lại và không đọc được message đó.

Cần kiểm tra:
- Binary rollback có đọc được message đang tồn tại không?
- Config rollback có chứa key mà binary cũ không hiểu không?
- Database migration có thể đảo ngược không?
- Field mới đã được ghi vào dữ liệu bền vững chưa?
- Feature flag đã bật cho một phần traffic chưa?
- Message v2 đã được publish hoặc lưu archive chưa?
- Consumer cũ có thể xử lý unknown field/value an toàn không?
- Rollback có làm mất field mới hoặc ghi đè dữ liệu mới hơn không?

### Rollback compatibility window

Giữ khả năng đọc cả dữ liệu cũ và mới trong thời gian rollback có thể xảy ra. Nếu không thể duy trì, cần một kế hoạch forward-fix hoặc chuyển đổi dữ liệu trước khi rollback. Không giả định rollback chỉ là deploy lại image cũ.

### Failback sau DR

Một region có thể chạy phiên bản mới trong khi region dự phòng còn phiên bản cũ. Khi failback, message và database state có thể mang schema mới. Cần xác minh consumer ở region quay lại tương thích trước khi nhận traffic hoặc replay backlog.

## 15. Database schema migration và message schema không đồng bộ

Database schema và event/message schema thường được triển khai ở các thời điểm khác nhau. Một service có thể ghi database mới nhưng vẫn phát event cũ, hoặc phát event mới trong khi consumer downstream chưa nâng cấp.

### Quy tắc migration database

- Dùng migration additive trước: thêm cột nullable/default an toàn.
- Triển khai code đọc được cả schema cũ và mới.
- Backfill theo batch có giới hạn và quan sát được.
- Chuyển write sang field mới.
- Xác minh dữ liệu và index.
- Chỉ drop field cũ sau khi mọi binary và job không còn truy cập.
- Có backup/restore và rollback strategy.

### Transactional consistency

Nếu một transaction cập nhật database và ghi outbox event, đảm bảo hai hành động nằm trong cùng transaction khi kiến trúc hỗ trợ. Publisher phát event theo schema version đã định. Nếu migration đổi dữ liệu trong khi publisher đang chạy, phải xác định event nào được tạo từ dữ liệu cũ/mới và consumer cần xử lý ra sao.

Không chạy destructive migration trước khi tất cả ứng dụng và job liên quan đã tương thích.

## 16. Contract test và kiểm tra compatibility tự động

Kiểm thử compatibility nên được thực hiện trước khi deploy và trên các artifact thực tế.

### Consumer-driven contract test

Consumer công bố những field, value và semantics mà nó cần. Producer kiểm tra message phát ra có đáp ứng contract đó không. Cần bao gồm:
- Required field.
- Optional field và default.
- Enum values.
- Null/absent behavior.
- Type/range/precision.
- Ordering và event identity.
- Version metadata.
- Error behavior khi gặp unknown value.

Contract test cần có fixture của các message cũ còn nằm trong retention hoặc archive. Chỉ sinh fixture mới từ code hiện tại sẽ không kiểm tra khả năng đọc dữ liệu lịch sử.

### Compatibility test trong CI

Pipeline có thể:
1. Lấy schema hiện tại và schema candidate.
2. Chạy backward/forward/transitive compatibility theo policy.
3. Compile hoặc generate code với runtime mục tiêu.
4. Serialize bằng producer version cũ/mới.
5. Deserialize bằng consumer version cũ/mới.
6. Chạy semantic assertions và invariant.
7. Kiểm tra config cũ/mới với binary tương ứng.
8. Tạo report và chặn release nếu vi phạm.

### Ma trận test tối thiểu

| Producer fixture | Consumer | Kỳ vọng |
|---|---|---|
| Message cũ | Consumer mới | Đọc và xử lý đúng |
| Message mới additive | Consumer cũ | Bỏ qua/giữ semantics theo contract |
| Message mới có enum mới | Consumer cũ | Unknown policy an toàn |
| Message thiếu optional field | Consumer mới | Default/fallback đúng |
| Message có null | Consumer mới | Semantics null chính xác |
| Message cũ trong archive | Consumer hiện tại | Replay thành công |
| Config cũ | Binary mới | Default và migration đúng |
| Config mới | Binary cũ | Từ chối rõ hoặc bỏ qua theo policy |
| Mixed-version rollout | Producer/consumer hỗn hợp | Không mất message hoặc sai dữ liệu |

## 17. Kiểm thử cấu hình và feature flag trong rollout

Feature flag thường được dùng để bật schema hoặc message mới dần dần. Flag tạo thêm một chiều compatibility: cùng một binary có thể chạy hai hành vi khác nhau.

Cần kiểm tra:
- Flag mặc định ở trạng thái nào.
- Flag có đồng bộ giữa các instance không.
- Flag change có atomic không.
- Producer và consumer có dùng cùng rollout cohort không.
- Flag rollback có tương thích với dữ liệu đã phát không.
- Config cache có thể stale không.
- Có thể xác định instance nào đã bật flag không.
- Flag có được xóa sau khi migration hoàn tất không.

Không bật producer phát schema mới nếu consumer ở cohort nhận message chưa hỗ trợ. Có thể dùng routing theo topic, queue hoặc versioned endpoint để tách cohort khi cần.

### Config validation theo phiên bản

Một config nên khai báo minimum/maximum application version nếu một key chỉ có ý nghĩa từ release nhất định. Khi deploy binary cũ, config service cần biết key nào phải bỏ qua, key nào khiến startup fail. Không để hành vi phụ thuộc vào thứ tự đọc key hoặc default ngầm.

## 18. Kiểm thử replay, dead-letter và dữ liệu lưu lâu dài

Message có thể tồn tại lâu hơn vòng đời của một deployment. Replay sau vài tuần hoặc vài tháng có thể chạy consumer mới với schema cũ, hoặc consumer cũ với message mới.

Cần kiểm tra:
- Schema descriptor/version được lưu cùng message hoặc có thể tra cứu.
- Registry giữ schema trong suốt archive/replay retention.
- Replay tool chọn decoder theo schema ID.
- Unknown enum và field được xử lý an toàn.
- Dedup/idempotency vẫn hoạt động sau replay.
- Dead-letter payload giữ nguyên đủ metadata.
- Migration của payload có thể lặp lại và có audit.
- Reprocess không tạo side effect trùng.
- Config replay có thể tái tạo hoặc được version hóa.

Nếu sửa payload trong DLQ, lưu bản gốc, bản đã chuyển đổi, lý do và tool version. Không ghi đè bằng chứng gốc.

## 19. Ma trận kiểm thử deployment và compatibility

| Scenario | Cách kiểm thử | Tiêu chí đạt |
|---|---|---|
| Consumer-first rollout | Consumer mới đọc message cũ | Không parse/semantic error |
| Producer-first rollout | Producer mới gửi tới consumer cũ | Unknown field/value được xử lý đúng hoặc producer chưa bật format mới |
| Mixed version | Chạy đồng thời nhiều build | Mọi cặp trong rollout matrix tương thích |
| Config expansion | Thêm key config | Binary cũ/mới xử lý theo policy |
| Config default change | Bỏ key để dùng default | Hành vi được phát hiện và có chủ đích |
| Schema rename | Dual-read/write theo giai đoạn | Không mất field hoặc lệch dữ liệu |
| Type migration | Ghi field mới và backfill | Precision/range/invariant đúng |
| Rollback | Deploy lại binary cũ | Đọc được data/message đã tạo |
| Failback | Region cũ nhận lại traffic | Consumer/config/schema tương thích |
| Replay archive | Đọc message lịch sử | Decoder và semantics đúng |
| DLQ replay | Reprocess payload lỗi đã sửa | Không duplicate effect |
| Unknown enum | Consumer gặp giá trị mới | Quarantine/unknown policy đúng |
| Partial deployment | Một số instance chưa nâng cấp | Producer không gửi dữ liệu không tương thích tới chúng |
| Config reload | Thay đổi động khi có traffic | Reload atomic hoặc rollback về config cũ |

## 20. Ví dụ thực hành: thêm field bắt buộc vào event

Giả sử producer muốn thêm fulfillment_region vào event OrderCreated. Consumer mới dùng field này để định tuyến xử lý. Nếu field được đánh dấu required ngay lập tức, message cũ trong queue hoặc archive có thể làm consumer mới thất bại.

### Phương án an toàn

1. Thêm fulfillment_region dưới dạng optional.
2. Consumer mới đọc field nếu có, nếu thiếu dùng fallback có quy tắc rõ hoặc quarantine nếu không thể suy ra an toàn.
3. Deploy consumer mới tới mọi instance và kiểm tra fixture cũ.
4. Producer bắt đầu dual-write hoặc phát field mới sau khi consumer sẵn sàng.
5. Theo dõi tỷ lệ message thiếu field và kết quả định tuyến.
6. Backfill hoặc xử lý message cũ còn tồn.
7. Chờ queue, DLQ và archive nằm ngoài thời hạn hỗ trợ cũ.
8. Chỉ sau đó mới cân nhắc chuyển field thành required trong version contract mới.

### Điều kiện đạt

- Consumer mới đọc message cũ mà không sai semantics.
- Consumer cũ không nhận message mới ngoài khả năng hỗ trợ.
- Mọi event mới có region hợp lệ sau thời điểm cutover.
- Message cũ được xử lý theo fallback/quarantine đã định.
- Không có order bị route sai hoặc mất.
- Rollback vẫn đọc được message đã phát.
- Dashboard thể hiện schema version và tỷ lệ message theo version.

## 21. Quan sát và bằng chứng compatibility

Cần theo dõi compatibility ở runtime, không chỉ ở CI.

### Metrics

- Message parse/deserialization failure.
- Schema version theo producer và consumer.
- Unknown field/enum count nếu instrumentation hỗ trợ.
- Validation failure theo field.
- Config load/reload failure.
- Config version/digest theo instance.
- Consumer lag và DLQ depth.
- Retry rate và replay count.
- Business invariant violation.
- Mixed-version replica count.
- Old field usage và migration progress.

Không dùng message ID hoặc transaction ID làm metric label. Dùng log/trace cho correlation chi tiết và metric theo schema version, service, consumer, event type hoặc deployment cohort với cardinality có kiểm soát.

### Log và trace

Ghi:
- Message type và schema version.
- Producer/consumer build.
- Config version/digest.
- Correlation/event ID.
- Parse/validation outcome.
- Unknown value policy result.
- Retry/DLQ decision.
- Migration/dual-write mismatch.
- Deployment cohort và instance.

Không log payload nhạy cảm hoặc secret. Giữ payload reference/hash khi cần đối soát.

### Evidence cho mỗi run

- Experiment ID và Run ID.
- Schema trước/sau và compatibility report.
- Config snapshot/digest.
- Producer/consumer build và image digest.
- Fixture message cũ/mới.
- Kết quả contract/integration test.
- Deployment timeline.
- Parse/validation/DLQ metrics.
- Rollback/replay outcome.
- Business reconciliation.

## 22. Những sai lầm thường gặp

**Cho rằng thêm field luôn backward-compatible.** Consumer mới có thể yêu cầu field ngay trong validation. Kiểm tra default, optional và semantics.

**Chỉ kiểm tra schema compile.** Parse thành công không bảo đảm business meaning đúng. Chạy semantic contract tests.

**Deploy producer mới trước consumer.** Consumer cũ có thể không đọc message mới. Kiểm tra rollout matrix và thứ tự triển khai.

**Xóa field cũ ngay khi field mới xuất hiện.** Message cũ, consumer cũ và replay vẫn có thể cần field. Dùng expand-and-contract.

**Đổi meaning nhưng giữ tên/kiểu.** Parser không phát hiện lỗi semantics. Version hóa contract hoặc field mới.

**Không xử lý unknown enum.** Consumer có thể crash hoặc map nhầm trạng thái. Có policy UNKNOWN/quarantine.

**Coi null và absent giống nhau.** Có thể vô tình xóa dữ liệu hoặc áp dụng default sai. Test riêng từng trường hợp.

**Chỉ lưu config mong muốn.** Runtime override có thể khác. Ghi effective config version/digest theo instance.

**Rollback binary nhưng không rollback message.** Queue có thể còn schema mới. Giữ compatibility window hoặc có migration/replay plan.

**Không giữ schema descriptor cho archive.** Replay lịch sử không thể decode hoặc diễn giải đúng. Lưu schema ID/version bền vững.

**Không kiểm tra config cũ với binary mới.** Deployment có thể khởi động bằng default khác dự kiến. Test config compatibility trong CI.

**Đánh giá compatibility chỉ với phiên bản liền trước.** Dữ liệu cũ hơn có thể vẫn còn trong archive. Kiểm tra transitive compatibility theo retention horizon.

## 23. Checklist tương thích schema, cấu hình và định dạng message

### Hợp đồng và version

- [ ] Schema, message format và config contract được phân biệt.
- [ ] Backward, forward, full và transitive compatibility được định nghĩa theo hướng cụ thể.
- [ ] Producer, consumer và version matrix được liệt kê.
- [ ] Message có schema ID/version và event identity ổn định.
- [ ] Semantic compatibility được kiểm tra bên cạnh parse compatibility.
- [ ] Unknown field, enum và version có policy rõ.
- [ ] Null, absent, empty và default có semantics riêng.

### Schema evolution

- [ ] Thêm field mới có optional/default phù hợp.
- [ ] Field rename/remove dùng expand-and-contract.
- [ ] Type/unit/precision migration có kế hoạch dual-read/write và backfill.
- [ ] Enum numeric value hoặc field identifier không bị tái sử dụng trái contract.
- [ ] Dữ liệu lịch sử và archive được kiểm tra.
- [ ] Schema descriptor được giữ trong suốt replay horizon.

### Configuration và deployment

- [ ] Config schema có type, range, default, scope và version.
- [ ] Precedence và effective config được ghi nhận.
- [ ] Config mới/cũ được kiểm tra với binary tương ứng.
- [ ] Dynamic reload có validation và rollback behavior.
- [ ] Feature flag không bật producer trước consumer hỗ trợ.
- [ ] Rolling deployment kiểm tra mọi cặp producer/consumer.
- [ ] Rollback và failback đọc được dữ liệu/message đã phát.
- [ ] Database migration theo expand-and-contract và không drop field sớm.

### Kiểm thử và bằng chứng

- [ ] CI chạy backward/forward/transitive compatibility theo policy.
- [ ] Contract test dùng fixture message lịch sử.
- [ ] Integration test chạy serializer/runtime thực tế.
- [ ] Replay và DLQ được kiểm tra.
- [ ] Parse error, unknown enum, config failure và DLQ được quan sát.
- [ ] Build, schema version và config digest có thể truy nguyên.
- [ ] Business invariant đúng trong mixed-version rollout.
- [ ] Acceptance criteria và rollback trigger được chốt trước deploy.

Tương thích schema, cấu hình và định dạng message là điều kiện để hệ thống duy trì hoạt động khi nhiều phiên bản cùng tồn tại, dữ liệu cũ tiếp tục được đọc và deployment có thể cần rollback hoặc failback. Khi hợp đồng được version hóa, thay đổi được triển khai theo từng giai đoạn, consumer xử lý dữ liệu cũ/mới có chủ đích và compatibility được kiểm tra bằng fixture cùng hành trình nghiệp vụ, nhóm có thể giảm nguy cơ gián đoạn và sai dữ liệu do thay đổi không đồng bộ.
