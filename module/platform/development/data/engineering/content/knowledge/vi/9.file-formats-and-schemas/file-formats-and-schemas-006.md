# Đánh giá tương thích ngược, tương thích xuôi và thay đổi phá vỡ

Một producer có thể được nâng cấp trước consumer; một tác vụ mới có thể phải đọc dữ liệu đã lưu nhiều năm. Vì vậy, đổi schema không chỉ là kiểm tra bản ghi mới có hợp lệ với schema mới hay không. Cần đánh giá các cặp phiên bản cùng tồn tại và dữ liệu quá khứ còn phải sử dụng.

Hai câu hỏi nền tảng là: **reader mới có đọc được dữ liệu cũ không, và reader cũ có đọc được dữ liệu mới không?** Từ đó xác định tương thích ngược, tương thích xuôi, tương thích hai chiều và phạm vi những phiên bản cần kiểm tra.

Trong chương định dạng và schema của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Xác định đúng chiều tương thích giữa writer và reader.
- Phân biệt kiểm tra cặp gần nhất với kiểm tra những phiên bản lịch sử.
- Đánh giá thêm, bỏ, đổi tên, đổi kiểu và đổi miền giá trị.
- Hiểu khác biệt giữa nullable, optional và default.
- Nhận diện thay đổi vẫn đọc được nhưng làm sai ý nghĩa.
- Thiết kế phát hành, chuyển đổi và kiểm tra cho batch, streaming cùng lakehouse.

Các ví dụ có điều kiện theo định dạng và công cụ. Không có một bảng quy tắc chung áp dụng nguyên vẹn cho Avro, JSON Schema, Protobuf, file cột và mọi bộ máy SQL.

## 1. Gọi đúng writer schema và reader schema

- **Writer schema:** schema đã dùng để tạo hoặc mã hóa dữ liệu.
- **Reader schema:** schema hoặc hợp đồng mà bên đọc dùng để diễn giải dữ liệu.
- **Producer:** thành phần tạo dữ liệu; có thể có nhiều phiên bản cùng chạy.
- **Consumer:** thành phần đọc; có thể phải đọc cả dữ liệu mới và lịch sử.

Writer và reader không nhất thiết chạy trên cùng công nghệ. Một nguồn tạo sự kiện, một tác vụ Spark nạp và mô hình SQL phục vụ có thể tạo thành nhiều ranh giới schema nối tiếp nhau.

Schema còn có nhiều lớp: biểu diễn wire, schema file, schema bảng, kiểu trong engine và hợp đồng nghiệp vụ. Đạt một lớp không tự bảo đảm các lớp sau.

## 2. Định nghĩa bằng cặp đọc-ghi

Ký hiệu S1 là schema cũ và S2 là schema mới:

| Khái niệm | Cặp bắt buộc cần hoạt động | Cách nhớ bằng câu hỏi |
| --- | --- | --- |
| Tương thích ngược, backward | Reader S2 đọc dữ liệu do writer S1 tạo | Mã đọc mới có xử lý được dữ liệu cũ không? |
| Tương thích xuôi, forward | Reader S1 đọc dữ liệu do writer S2 tạo | Mã đọc cũ có xử lý được dữ liệu mới không? |
| Hai chiều, full | Cả hai cặp trên | Hai thế hệ đọc-ghi có thể cùng tồn tại trong phạm vi đã kiểm tra không? |

Đây là cách dùng thuật ngữ phổ biến trong quản lý schema, được trình bày tại [Confluent Schema Evolution and Compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html). Khi dùng một công cụ khác, vẫn nên ghi rõ cặp đọc-ghi để tránh cách hiểu mơ hồ.

```text
Backward:
Writer cũ S1 -> dữ liệu cũ -> Reader mới S2

Forward:
Writer mới S2 -> dữ liệu mới -> Reader cũ S1
```

Tên “ngược” không có nghĩa hạ phiên bản một bảng; tên “xuôi” không tự có nghĩa consumer mới đọc được mọi thứ.

### 2.1. Những cặp còn lại

Writer S1-reader S1 và writer S2-reader S2 cũng phải hợp lệ theo hợp đồng của chúng. Tuy nhiên, việc hai cặp cùng phiên bản hoạt động không chứng minh hai cặp chéo hoạt động.

Một kiểm tra chỉ tạo bản ghi bằng S2 rồi đọc bằng S2 mới kiểm tra đường mới với chính nó, chưa đánh giá evolution.

## 3. Tương thích với phiên bản nào?

Một thay đổi có thể được kiểm tra với schema ngay trước đó hoặc với những schema lịch sử còn nằm trong phạm vi hỗ trợ.

| Phạm vi | Điều được kiểm tra |
| --- | --- |
| Cặp gần nhất | S3 với S2 |
| Kiểm tra xuyên lịch sử được chọn | S3 với S2, S1 hoặc các phiên bản phải hỗ trợ |
| Chế độ transitive của registry | Theo định nghĩa công cụ, thường mở kiểm tra tới các schema đã đăng ký trước đó trong phạm vi tương ứng |

Không được suy từ “S2 phù hợp S1” và “S3 phù hợp S2” rằng mọi cặp S3-S1 chắc chắn phù hợp. Quy tắc resolution và default có thể làm mất tính suy luận đó trong cách evolution được chọn.

### 3.1. Ví dụ Avro về kiểm tra forward chỉ với phiên bản gần nhất

Giả sử cùng một record có `order_id`, còn `channel` thay đổi như sau:

| Schema | Trường channel |
| --- | --- |
| S1 | string, không có default |
| S2 | string, default là UNKNOWN |
| S3 | Không còn trường channel |

Theo quy tắc reader-writer được giả định của ví dụ:

- Reader S1 đọc writer S2: trường channel vẫn có nên đọc được.
- Reader S2 đọc writer S3: trường thiếu được reader S2 điền default UNKNOWN.
- Reader S1 đọc writer S3: trường thiếu và reader S1 không có default nên không đọc được.

Hai kiểm tra forward liền kề đạt chưa bảo đảm consumer S1 còn chạy sẽ đọc được S3. Default UNKNOWN ở đây chỉ là một giá trị minh họa cho resolution; nó không tự phù hợp ý nghĩa nghiệp vụ.

### 3.2. Dữ liệu lưu trữ quyết định phạm vi cần thử

Nếu consumer mới phải backfill ba năm, chỉ kiểm tra schema tuần trước là chưa đủ. Nếu consumer cũ còn hoạt động trong một thời gian chuyển đổi, nó phải được xét với các payload mới có thể nhận.

Phạm vi cần dựa trên vòng đời thực: dữ liệu còn giữ, producer/consumer đang chạy, replay, snapshot, tệp lưu trữ và những bản xuất liên quan. Không chỉ dựa phiên bản gần nhất trong mã nguồn.

## 4. Tương thích cấu trúc và tương thích ý nghĩa

| Lớp | Câu hỏi |
| --- | --- |
| Giải mã | Có parse hoặc decode được payload không? |
| Resolution và kiểu | Có ánh xạ đúng các trường và miền giá trị không? |
| Ứng dụng | Mã consumer có xử lý giá trị mới hoặc thiếu không? |
| Ngữ nghĩa | Kết quả có còn cùng định nghĩa, đơn vị, grain và thời gian không? |
| Vận hành | Backfill, checkpoint, quyền, hiệu năng và phục hồi còn đáp ứng không? |

Một schema registry có thể phát hiện những vi phạm trong phạm vi nó kiểm tra. Nó không tự biết amount đổi từ VND sang đơn vị khác nếu kiểu vẫn là số nguyên và metadata không được dùng trong chính sách tương ứng.

### 4.1. Những thay đổi có thể phá vỡ mà không đổi kiểu

- Số tiền đổi đơn vị hoặc phạm vi tính.
- Timestamp giữ cùng kiểu nhưng đổi từ instant UTC sang giờ địa phương.
- Một dòng đổi từ trạng thái đầy đủ thành bản vá một phần.
- `customer_id` đổi phạm vi duy nhất.
- `NULL` từ “không áp dụng” thành “chưa được nguồn giao”.
- Ngày phân nhóm đổi từ ngày tạo sang ngày thanh toán.
- Trạng thái cũ giữ tên nhưng điều kiện bao gồm thay đổi.

Consumer có thể tiếp tục chạy và tạo số sai, nên lỗi không phải lúc nào cũng biểu hiện bằng exception.

## 5. Nullable, optional và default

| Khái niệm | Ý nghĩa cần phân biệt |
| --- | --- |
| Nullable | Trường cho phép giá trị null theo schema hoặc kiểu |
| Optional | Trường có thể vắng mặt theo hợp đồng biểu diễn cụ thể |
| Default | Giá trị dùng trong một tình huống được cơ chế quy định, không mặc định là dữ liệu thật từ nguồn |

Một trường có thể bắt buộc hiện diện nhưng cho phép `null`. Một trường có thể được phép vắng mặt nhưng nếu có phải là chuỗi, không chấp nhận `null`. Vai trò default khác nhau giữa các công nghệ.

### 5.1. Default không tự là sự thật lịch sử

Nếu thêm `currency_code` và dùng default VND cho dữ liệu cũ, cần bằng chứng dữ liệu cũ thực sự có cùng đơn vị. Nếu không, default tạo một giả định có thể làm sai báo cáo.

Nếu thêm kênh bán mà dữ liệu cũ không có, default UNKNOWN hoặc null có thể là cách diễn đạt phần chưa biết nếu được chấp nhận. Không nên điền WEB chỉ vì đó là giá trị phổ biến hiện nay.

### 5.2. Không dùng giá trị thiếu như một thao tác cập nhật mơ hồ

Trong một bản vá, trường vắng mặt có thể nghĩa là “giữ nguyên”, còn null có thể nghĩa là “xóa giá trị”. Nếu consumer biến cả hai thành null, nó có thể làm mất thuộc tính cũ.

Cần ghi rõ ngữ nghĩa ở ranh giới sự kiện hoặc API. Một schema cho phép cả hai hình thức chưa đủ để consumer biết tác dụng.

## 6. Ví dụ Avro: thêm trường có default phù hợp

Schema S1 minh họa:

```json
{
  "type": "record",
  "name": "OrderEvent",
  "namespace": "course.sales",
  "fields": [
    {"name": "order_id", "type": "string"},
    {"name": "amount", "type": "long"}
  ]
}
```

Schema S2 giữ tên record và thêm channel:

```json
{
  "type": "record",
  "name": "OrderEvent",
  "namespace": "course.sales",
  "fields": [
    {"name": "order_id", "type": "string"},
    {"name": "amount", "type": "long"},
    {"name": "channel", "type": ["null", "string"], "default": null}
  ]
}
```

Theo quy tắc resolution của ví dụ:

| Cặp | Kết quả mong đợi |
| --- | --- |
| Writer S1 -> Reader S2 | Hai trường cũ được đọc, channel nhận default null |
| Writer S2 -> Reader S1 | Reader lấy các trường cũ và không dùng channel mới |

Sự thay đổi cụ thể này có cơ sở tương thích hai chiều ở mức Avro resolution, với tên và kiểu còn lại giữ nguyên, thư viện áp dụng đúng quy tắc. Logic ứng dụng mới cũng phải chấp nhận channel chưa biết khi đọc dữ liệu cũ.

Quy tắc trường thiếu, trường dư và default được mô tả trong [Avro 1.12 Schema Resolution](https://avro.apache.org/docs/1.12.0/specification/#schema-resolution). Default của field phục vụ tình huống đọc thiếu trường theo schema evolution; nó không tự biến field thành tùy ý bỏ qua ở mọi cách encoding của writer.

### 6.1. Thêm nullable nhưng không có default

Nếu reader mới yêu cầu một field mà writer cũ không có, việc type có chứa null không tự cung cấp giá trị để resolution. Phải xét quy tắc default cùng thư viện thực tế.

Không chỉ kiểm tra dữ liệu S2 có `channel = null`. Cần thực sự tạo dữ liệu bằng writer schema S1 rồi đọc bằng reader schema S2.

### 6.2. Alias và đổi tên

Avro có cơ chế alias trong schema, nhưng cần kiểm tra đúng hướng reader-writer và khả năng thư viện. Một consumer SQL hoặc mã ứng dụng truy cập tên trường cũ có thể vẫn cần chuyển đổi riêng.

Không mặc định đổi tên record, namespace hoặc field chỉ là một sửa văn bản không ảnh hưởng định danh schema.

## 7. JSON Schema: default không tự điền giá trị

Xét schema S2 minh họa theo draft được chỉ định:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "order_id": {"type": "string"},
    "channel": {"type": ["string", "null"], "default": null}
  },
  "required": ["order_id"],
  "additionalProperties": false
}
```

Payload chỉ có `order_id` được phép thiếu channel vì channel không nằm trong `required`. Nếu payload có channel, giá trị phải thỏa type. Nếu đưa channel vào `required`, payload thiếu nó không tự hợp lệ chỉ nhờ type nullable hoặc default.

Tài liệu [JSON Schema về object](https://json-schema.org/understanding-json-schema/reference/object) phân biệt hiện diện thuộc tính với giá trị; [Annotations](https://json-schema.org/understanding-json-schema/reference/annotations) giải thích default không tự điền trường thiếu trong quá trình validation chuẩn.

Một thư viện hoặc ứng dụng có thể có bước điền dữ liệu riêng, nhưng đó là hành vi phải được ghi cùng kiểm tra, không suy ra chỉ từ từ khóa default.

### 7.1. Thêm field có thể làm reader cũ từ chối

Giả sử schema S1 chỉ cho `order_id` và cũng có `additionalProperties: false`. Payload mới gồm channel có thể bị validator S1 từ chối.

Dù schema S2 chấp nhận payload S1, chưa có nghĩa chiều forward đạt. Cần xem cả chính sách trường dư, không chỉ chính sách trường thiếu.

### 7.2. Mở schema cũng cần giới hạn

Cho phép field dư có thể hỗ trợ một số evolution, nhưng consumer cần biết sẽ bỏ qua, giữ nguyên hay xử lý chúng thế nào. Nếu chuyển payload qua một mô hình chỉ giữ các field đã biết rồi ghi lại, dữ liệu mới có thể bị mất trong round-trip.

Không chọn strict hoặc mở như một giá trị mặc định cho mọi hệ. Phải gắn với nhu cầu phát hiện lỗi, tốc độ phát triển và hợp đồng giữa các bên.

## 8. Protobuf: định danh field và đường biểu diễn

Với Protobuf binary, field number có vai trò định danh trên wire. Không đổi hoặc tái sử dụng số cũ cho một ý nghĩa mới chỉ vì tên field đã được bỏ khỏi mã.

Tài liệu [Protobuf Language Guide](https://protobuf.dev/programming-guides/proto3/) hướng dẫn reserve field number đã loại; tên cũng cần được xét khi có JSON hoặc TextFormat.

Ví dụ minh họa bảo lưu định danh đã bỏ:

```proto
message OrderEvent {
  reserved 2;
  reserved "legacy_amount";

  string order_id = 1;
  string note = 3;
}
```

Ví dụ không khẳng định xóa field là an toàn cho logic của mọi consumer. Một consumer cũ vẫn có thể cần giá trị đó để tính chỉ số; default hoặc absence trong API ngôn ngữ không thay thế nhu cầu nghiệp vụ.

### 8.1. Binary khác JSON

Một evolution có thể có quy tắc khác khi payload đi qua ProtoJSON hoặc một bước chuyển đổi văn bản. Không lấy kết quả binary round-trip làm bằng chứng mọi đường JSON cũng giữ trường và hành vi tương đương.

Các kiểu có wire encoding liên quan cũng không tự an toàn cho mọi giá trị hoặc ngôn ngữ. Cần xem miền số, presence, enum, oneof hoặc cấu trúc đang dùng theo hướng dẫn đúng phiên bản.

## 9. Bảng định hướng những thay đổi thường gặp

| Thay đổi | Câu hỏi cần kiểm tra |
| --- | --- |
| Thêm field | Reader mới lấy gì từ dữ liệu cũ? Reader cũ có chấp nhận field dư không? |
| Bỏ field | Reader cũ có cần field và có default/resolution phù hợp không? |
| Đổi tên | Cơ chế dựa trên tên, số, field ID hay alias? Mã sử dụng tên có phải đổi không? |
| Mở rộng kiểu số | Có promotion đúng hướng không? Reader cũ có biểu diễn mọi giá trị mới không? |
| Thu hẹp kiểu | Dữ liệu lịch sử và dữ liệu mới có vượt miền không? Hành vi lỗi/làm tròn là gì? |
| Đổi precision/scale | Quy tắc logical type có cho phép không? Giá trị còn cùng ý nghĩa không? |
| Bỏ nullability | Dữ liệu cũ có null không và consumer xử lý thế nào? |
| Cho phép null | Reader cũ có chấp nhận hoặc có logic bị phá không? |
| Thêm enum/status | Reader cũ có mã mới, fallback hay nhánh lỗi? |
| Đổi cấu trúc lồng | Field con, map/array và đường truy cập có tương thích không? |
| Đổi grain hoặc đơn vị | Có còn cùng hợp đồng nghiệp vụ dù schema vật lý giống không? |

Không điền bảng bằng một chữ “an toàn” khi chưa chọn định dạng cùng hướng đọc-ghi. Một thay đổi có thể hợp lệ ở Avro resolution, không hợp lệ với JSON validator đóng và vẫn phá mã SQL đang dùng tên cột.

### 9.1. Ví dụ mở rộng số

Trong một cơ chế hỗ trợ promotion từ int sang long, reader long có thể đọc dữ liệu int cũ. Chiều ngược không tự đạt vì schema hoặc miền giá trị mới có thể không phù hợp reader int.

Chỉ thử những giá trị nhỏ chưa chứng minh reader cũ xử lý được toàn miền mà producer mới có thể tạo. Cần kiểm tra giá trị biên theo contract và quy tắc resolution của định dạng.

### 9.2. Enum và trạng thái mới

Nếu bổ sung `REFUNDED`, consumer có thể parse được chuỗi nhưng không có nhánh xử lý. Một công thức đếm “mọi trạng thái khác CANCELLED” có thể bắt đầu tính thêm loại chưa được chủ sở hữu chấp nhận.

Cần kiểm tra ở cả lớp schema lẫn logic. Fallback sang UNKNOWN chỉ hợp lệ khi ứng dụng biết cách xử lý và phản ánh phạm vi chưa hiểu.

## 10. File cột và bảng lakehouse có ranh giới riêng

Parquet hoặc một định dạng file có schema không tự cung cấp cùng quy tắc writer-reader như Avro record resolution. Reader có thể có cấu hình hợp nhất schema hoặc ánh xạ theo những cách riêng.

Trong lakehouse, metadata bảng còn quản lý định danh trường, version/protocol, partition và biểu diễn update/delete theo định dạng. Một đổi tên có thể được hỗ trợ qua metadata nhưng reader hoặc connector cũ vẫn không đáp ứng một feature liên quan.

Cần kiểm tra:

- Dữ liệu cũ và mới trên cùng logical table.
- Những reader cùng writer thực tế.
- Field ID, column mapping hoặc cơ chế tương ứng được dùng.
- Tính năng được bật và yêu cầu protocol.
- Dữ liệu lịch sử, feed và backfill sau evolution.

Không “sửa” schema bằng cách tự đổi tên hoặc di chuyển tệp bên dưới bảng quản lý. Mọi thay đổi phải qua cơ chế mà bảng và các engine hỗ trợ.

### 10.1. Tương thích schema khác tương thích engine

Schema có thể phù hợp nhưng engine không hỗ trợ codec hoặc table feature. Ngược lại, engine hỗ trợ định dạng đầy đủ vẫn có thể tạo số sai nếu ứng dụng đổi đơn vị hay grain.

Cần giữ cả ma trận phiên bản client và hợp đồng dữ liệu, không dùng một kết quả registry thay cho mọi kiểm tra nền tảng.

## 11. Lập ma trận kiểm tra có dữ liệu thật của từng writer

Một ma trận cho hai phiên bản:

| Dữ liệu được tạo bởi | Reader cũ R1 | Reader mới R2 |
| --- | --- | --- |
| Writer cũ W1 | Đường cơ sở | Kiểm tra backward |
| Writer mới W2 | Kiểm tra forward | Đường mới |

Phải dùng schema đã ghi dữ liệu hoặc thông tin định danh schema thực tế. Không lấy byte được mã hóa bằng W1 rồi tự khai báo nó đã được ghi bằng W2 để làm phép thử trông thành công.

Trong một cơ chế cần registry hoặc writer schema khi đọc, dữ liệu lịch sử còn phải truy được schema gốc theo thiết kế. Giữ payload mà mất cách giải mã không tạo khả năng replay đáng tin cậy.

### 11.1. Bộ trường hợp nên có

- Bản ghi lịch sử thật theo các phiên bản nằm trong cam kết.
- Field mới vắng mặt, null và có giá trị hợp lệ.
- Field dư theo chính sách reader cũ.
- Giá trị biên kiểu số và precision/scale.
- Enum hoặc trạng thái mới.
- Chuỗi rỗng, Unicode và mã có số 0 đầu.
- Timestamp cùng độ chính xác và quy ước múi giờ.
- Cấu trúc lồng và payload đi qua bước chuyển đổi nếu có.
- Bản ghi bị sửa hoặc xóa theo ngữ nghĩa của sản phẩm.

Cần kiểm tra giá trị sau đọc, không chỉ việc không phát sinh lỗi. Một reader âm thầm bỏ field mà ứng dụng cần vẫn chưa hoàn thành yêu cầu.

### 11.2. Đối chiếu ngữ nghĩa

Gắn những ví dụ với chỉ số hoặc hành động cần thực hiện. Chẳng hạn, thêm trạng thái mới phải có kết quả mong đợi trong tổng số đơn đủ điều kiện, không chỉ có một chuỗi parse được.

Nếu dùng default, cần ghi rõ đó là thiếu thông tin hay một giá trị nghiệp vụ đã được xác nhận. Đừng để default làm biến mất thống kê phần dữ liệu chưa biết.

## 12. Chọn thứ tự nâng cấp theo bảo đảm đã có

### 12.1. Chỉ có backward

Reader mới đã được chứng minh đọc dữ liệu cũ trong phạm vi, còn reader cũ chưa được bảo đảm đọc dữ liệu mới. Một trình tự phù hợp có thể là nâng các consumer cần thiết trước, xác nhận chúng xử lý dữ liệu cũ, rồi mới để producer phát dữ liệu mới.

Phải xét mọi consumer còn hoạt động, không chỉ consumer chính. Backfill cũng cần đủ phạm vi schema lịch sử đã được kiểm chứng.

### 12.2. Chỉ có forward

Reader cũ đọc được dữ liệu mới trong phạm vi đã thử. Có thể phải nâng producer trước, nhưng điều đó chưa tự làm reader mới đọc được dữ liệu cũ còn trong hàng đợi hoặc lưu trữ.

Trước khi chuyển reader, cần bảo đảm nó không phải đọc dữ liệu cũ không tương thích, hoặc có adapter/chuyển đổi cùng chiến lược khởi tạo phù hợp. Không đưa ra quy tắc “producer trước” rồi bỏ quên replay và backlog.

### 12.3. Có full

Cả hai hướng cấu trúc trong phạm vi đều được hỗ trợ nên có thêm linh hoạt trong phát hành. Tuy nhiên, việc bật một chức năng nghiệp vụ mới có thể vẫn cần thứ tự, cờ tính năng hoặc chuyển đổi riêng.

Full không bảo đảm mã chưa được viết biết sử dụng một field mới. Nó cũng không có nghĩa có thể bỏ mọi kiểm tra nội dung, quyền và vận hành.

## 13. Thay đổi phá vỡ: dùng giai đoạn chuyển tiếp

Một hướng thường hữu ích là mở rộng, chuyển người dùng rồi mới thu hẹp giao diện:

```text
Xác định nghĩa mới
    -> thêm giao diện hoặc field mới có hợp đồng
    -> writer cung cấp dữ liệu theo kế hoạch
    -> consumer chuyển sang cách đọc mới
    -> kiểm tra lịch sử và dữ liệu còn chờ
    -> ngừng giao diện cũ khi đạt điều kiện
```

Ví dụ, nếu `amount` đổi từ một đơn vị sang đơn vị khác, có thể cần trường hoặc phiên bản mới với đơn vị rõ. Ghi đồng thời chỉ phù hợp khi có ánh xạ đúng và nguồn đủ thông tin; không tự suy ra giá trị cũ từ mới nếu đã mất dữ liệu.

### 13.1. Đổi tên

Có thể giữ alias, view hoặc field chuyển tiếp nếu cơ chế và ý nghĩa phù hợp. Cần quy tắc khi cả tên cũ lẫn mới có mặt, những giá trị phải đồng nhất và phía nào có thẩm quyền.

Một alias không bảo toàn hợp đồng nếu tên mới còn đổi công thức, đơn vị hoặc thời điểm.

### 13.2. Bắt buộc một field trước đây có thể thiếu

Có thể cần các bước:

1. Bổ sung field theo một chính sách chấp nhận thiếu phù hợp giai đoạn đầu.
2. Cập nhật producer và đo mức bao phủ.
3. Xử lý lịch sử hoặc giới hạn phạm vi mà field được bảo đảm.
4. Chuyển consumer và công bố điều kiện mới.
5. Chỉ siết ràng buộc khi dữ liệu cùng các đường ghi đáp ứng.

Không tự điền một giá trị tùy ý để làm cho kiểm tra NOT NULL đạt rồi coi yêu cầu nghiệp vụ đã được đáp ứng.

## 14. Dữ liệu lịch sử và tái xử lý

Cần biết mỗi phiên bản còn ở đâu:

- Log hoặc luồng nguồn còn trong thời hạn.
- File raw và dữ liệu đã chuẩn hóa.
- Bảng với nhiều phiên bản schema.
- Snapshot, bản công bố và tệp đã giao.
- Checkpoint hoặc trạng thái của consumer.

Tái xử lý có thể phải đọc những schema rất cũ, rồi chuẩn hóa về một mô hình logic hiện hành. Adapter theo phiên bản có thể giữ khác biệt ở ranh giới nguồn, còn phần nghiệp vụ sử dụng một hợp đồng đã rõ.

### 14.1. Không mất dấu dữ liệu đã chuyển đổi

Khi chuẩn hóa, nên giữ metadata nguồn và phiên bản đủ để giải thích phép chuyển. Nếu không biết amount 100 thuộc đơn vị nào ở schema đó, một kiểu long hợp lệ không giúp sửa lại đúng.

Không ghi đè toàn bộ raw bằng phiên bản đã chuẩn hóa chỉ để mọi thứ có cùng schema, trừ khi chính sách cùng nhu cầu truy vết đã xác định rõ một cách thay thế đủ dùng.

### 14.2. Khả năng rollback

Quay lại consumer cũ chỉ khả thi nếu nó còn đọc được dữ liệu producer mới đã phát trong phạm vi cần xử lý. Quay lại writer cũ cũng cần xét schema, protocol bảng và dữ liệu đã thay.

Kế hoạch rollback phải bao phủ dữ liệu và trạng thái, không chỉ phiên bản mã. Một thay đổi phá vỡ đã phát ra không được làm như chưa từng tồn tại chỉ bằng đổi một biến cấu hình.

## 15. Registry, hợp đồng và kiểm tra tự động

Schema registry hoặc kho schema có thể hỗ trợ quản lý ID, phiên bản và kiểm tra compatibility theo quy tắc được cấu hình. Cần xác định:

- Phạm vi đăng ký và định danh schema.
- Hướng kiểm tra cùng tập phiên bản lịch sử.
- Những format, policy và thư viện được sử dụng.
- Cách lấy schema khi đọc hoặc replay.
- Quyền đăng ký và thay đổi chính sách.
- Điều kiện ngoại lệ và cách chuyển phiên bản phá vỡ.

Không thay chế độ sang bỏ kiểm tra chỉ để một thay đổi khó được nhận vào mà chưa có kế hoạch cho consumer. Nếu cần một hợp đồng mới, phải thể hiện đó là thay đổi có chủ sở hữu và đường chuyển.

### 15.1. Hai lớp kiểm tra bổ sung nhau

| Kiểm tra schema | Kiểm tra dữ liệu và ứng dụng |
| --- | --- |
| Cấu trúc cùng resolution theo format | Giá trị thực cùng hành vi consumer |
| Thêm/bỏ/đổi kiểu theo hướng | Đơn vị, grain, thời gian, status và giá trị thiếu |
| Tập phiên bản được policy yêu cầu | Dữ liệu lịch sử và đường chuyển thực tế |
| Đăng ký phiên bản hợp lệ | Thực thi, quyền, hiệu năng và phục hồi |

Một hệ thống có thể dùng thêm chính sách logic hoặc hợp đồng chuyên biệt. Phải biết nó kiểm tra gì và giới hạn ở đâu, không mặc định mọi công cụ chỉ dừng ở byte hoặc mọi công cụ đều hiểu toàn bộ nghiệp vụ.

## 16. Tổ chức trong dbt, Spark và DataOps

Spark có thể đọc những file hoặc sự kiện theo schema cụ thể, rồi chuẩn hóa sang bảng đích. Cấu hình suy schema, ép kiểu hoặc hợp nhất không được dùng như cách tự quyết mọi evolution. Cần kiểm tra dữ liệu cũ, kiểu được ánh xạ và những bản ghi không hợp lệ.

Trong dbt, mô hình phụ thuộc tên, kiểu và grain đầu vào. Một schema nguồn mới có thể vẫn parse nhưng làm logic mô hình hoặc kiểm tra sai. SQL biên dịch, hợp đồng mô hình và những ví dụ nghiệp vụ cần được xem cùng nhau.

DataOps nên đưa vào quy trình:

1. So sánh schema cùng phân loại tác động.
2. Kiểm tra hướng và phạm vi phiên bản cần hỗ trợ.
3. Kiểm tra dữ liệu cùng hành vi ứng dụng.
4. Phân tích lineage và chủ sở hữu bị ảnh hưởng.
5. Triển khai theo thứ tự cùng điều kiện đã định.
6. Quan sát dữ liệu thiếu, lỗi schema, trạng thái mới và thay đổi kết quả.
7. Giữ metadata phiên bản cùng kế hoạch phục hồi.

Tên phiên bản hoặc một số SemVer không tự cưỡng chế các điều kiện này. Phải có quy tắc và bằng chứng đi cùng.

## 17. Hồ sơ kết luận tương thích

Một kết luận cần có phạm vi cụ thể:

```text
Schema mới: S2
Format và cơ chế resolution: được nêu rõ
Reader mới phải hỗ trợ: những writer schema còn trong cam kết
Reader cũ còn hoạt động: danh sách hoặc nhóm phiên bản
Hướng đạt: backward, forward hoặc cả hai trong phạm vi đã thử
Giới hạn: field, kiểu, đường chuyển hoặc phiên bản chưa được hỗ trợ
Ngữ nghĩa: đơn vị, grain, thời gian và giá trị thiếu đã kiểm tra
Triển khai: thứ tự, điều kiện chuyển và khả năng phục hồi
```

Không nên chỉ viết “schema tương thích” mà không nói với ai, dữ liệu nào và theo cơ chế nào.

## 18. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Backward nghĩa là reader cũ đọc dữ liệu mới | Theo quy ước trong bài, đó là forward |
| Đọc S2 bằng S2 là kiểm tra evolution | Cần các cặp chéo với writer schema cũ/mới |
| Hai thay đổi liền kề đạt thì mọi phiên bản đạt | Cần kiểm tra tập lịch sử hoặc chế độ transitive phù hợp |
| Nullable đồng nghĩa được phép vắng mặt | Presence và giá trị null là những điều kiện khác |
| Có default nghĩa là validator tự điền | Hành vi phụ thuộc công nghệ; JSON Schema default không tự điền khi validation chuẩn |
| Thêm field luôn an toàn | Reader cũ có thể từ chối field dư hoặc ứng dụng có giới hạn |
| Đổi tên chỉ là sửa nhãn | Có thể ảnh hưởng wire identity, field mapping và mã sử dụng |
| Kiểu lớn hơn luôn tương thích hai chiều | Cần hướng promotion, miền giá trị và reader cũ |
| Registry chấp nhận nghĩa là số liệu nghiệp vụ không đổi | Đơn vị, grain và thời gian có thể bị đổi ngoài kiểm tra |
| Rollback mã làm dữ liệu mới biến mất | Payload, schema, trạng thái và protocol có thể đã thay |

## 19. Bài tập tự đánh giá

Một sự kiện cũ có `order_id` và `amount`, trong đó amount là số nguyên theo một đơn vị đã thống nhất. Nhóm muốn đồng thời:

- Thêm channel nullable.
- Đổi tên amount thành total.
- Đổi đơn vị của total nhưng giữ kiểu số nguyên.
- Thêm trạng thái REFUNDED.
- Siết schema JSON để từ chối mọi trường dư.

Consumer cũ vẫn chạy thêm hai tuần, còn tác vụ backfill mới cần đọc dữ liệu sáu tháng.

Hãy thực hiện:

1. Viết các cặp writer-reader cần kiểm tra cho hai khoảng nhu cầu trên.
2. Phân biệt thay đổi cấu trúc với thay đổi ngữ nghĩa.
3. Giải thích vì sao nullable chưa đủ kết luận thêm channel an toàn.
4. Nêu tác động của đổi tên, default và chính sách field dư theo format được chọn.
5. Đề xuất kế hoạch chuyển mà không làm consumer cũ hoặc backfill đọc sai.
6. Viết một kết quả kiểm tra nghiệp vụ cho đơn vị mới hoặc trạng thái mới.

**Gợi ý tự đối chiếu:** consumer cũ đòi kiểm tra forward với dữ liệu mới có thể nhận, còn backfill mới đòi backward với các schema lịch sử sáu tháng. Đổi đơn vị là thay đổi ý nghĩa dù kiểu giống. Nullable, optional, default và field dư phải theo format cùng hành vi ứng dụng. Có thể cần giao diện hoặc field phiên bản mới, quy tắc chuyển đơn vị có bằng chứng, cập nhật consumer theo hướng tương thích và một adapter cho dữ liệu lịch sử. REFUNDED cần được định nghĩa trong chỉ số hoặc hành động, không chỉ parse được như một chuỗi. Không nên trộn mọi thay đổi rồi chỉ kiểm tra một payload mới đọc bằng schema mới; cần tách tác động và bằng chứng cho từng hợp đồng bị ảnh hưởng.
