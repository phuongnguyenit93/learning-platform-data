# Sử dụng schema registry và kiểm soát phiên bản thông điệp

Một producer thêm trường mới không nhất thiết làm consumer cũ hỏng. Một producer giữ nguyên schema nhưng đổi số tiền từ đơn vị nhỏ sang đơn vị lớn lại có thể làm mọi phép tính sai mà hệ thống vẫn đọc được. Kiểm soát phiên bản thông điệp cần giải quyết cả khả năng giải mã và hợp đồng ngữ nghĩa.

Schema registry giúp quản lý schema, định danh, phiên bản và những quy tắc tương thích được cấu hình. Trong Data Engineering, nó có thể hỗ trợ luồng thu thập sự kiện hoặc dữ liệu thay đổi trước khi chuẩn hóa vào kho dữ liệu hay lakehouse. Spark, các engine biến đổi được dbt sử dụng, bộ điều phối, kiểm tra chất lượng, lineage và DataOps vẫn cần nhận diện đúng schema của từng thông điệp và giữ quy tắc nghiệp vụ xuyên suốt đường xử lý.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Giải thích registry quản lý điều gì và những kiểm soát nào phải được thực thi ở nơi khác.
- Phân biệt schema ID, phiên bản đăng ký, phiên bản hợp đồng và định danh sự kiện.
- Đọc các hướng tương thích bằng quan hệ reader–writer rõ ràng.
- Thiết kế quy trình đăng ký, kiểm chứng và triển khai thay đổi.
- Xử lý thông điệp không biết schema hoặc không đạt hợp đồng mà không mất dấu dữ liệu.
- Giữ khả năng replay khi có nhiều schema và các phụ thuộc còn trong thời hạn lưu giữ.

## 2. Schema registry nằm ở đâu trong hệ thống?

Một registry thường lưu các schema đã đăng ký, thông tin nhóm hoặc họ schema, các phiên bản và cấu hình tương thích trong phạm vi của dịch vụ. Tùy sản phẩm, nó có thể hỗ trợ nhiều ngôn ngữ schema, tham chiếu giữa schema, quyền và audit.

```mermaid
flowchart LR
    A[Hợp đồng thông điệp và mã nguồn] --> B[Kiểm tra thay đổi trong CI]
    B --> C[Schema registry]
    C --> D[Producer và serializer]
    D --> E[Luồng hoặc nơi lưu thông điệp]
    E --> F[Consumer và deserializer]
    C --> F
    F --> G[Chuẩn hóa và kiểm tra nghiệp vụ]
    G --> H[Kho dữ liệu hoặc lakehouse]
```

Trong đường xử lý thực tế, client có thể dùng cache thay vì truy cập registry cho từng thông điệp. Giao diện đóng gói, cách mang schema ID và điều kiện cache phụ thuộc serializer, connector và cấu hình đang dùng.

### 2.1. Registry cung cấp cơ chế, không tự kiểm soát mọi producer

| Trách nhiệm | Registry có thể hỗ trợ | Phần vẫn cần thiết kế |
|---|---|---|
| Lưu schema | Định danh và truy xuất schema đã đăng ký | Sao lưu, quyền và phạm vi định danh |
| Phiên bản | Lưu các phiên bản trong một họ schema | Quy tắc nhóm, chủ sở hữu và vòng đời |
| Tương thích | Kiểm tra theo ngôn ngữ schema và chính sách | Consumer thật, semantics và cách triển khai |
| Đọc/ghi | Client lấy schema để serialize/deserialize | Buộc những đường được phép dùng đúng giao thức |
| Quản trị | Quyền, metadata và audit theo khả năng dịch vụ | Ai được đổi chính sách, xóa schema hoặc triển khai producer |

Một producer vẫn có thể gửi byte theo một đường không dùng serializer được quản lý nếu kiến trúc cho phép. Broker hoặc nơi lưu thông điệp cũng không mặc nhiên xác minh payload chỉ vì registry tồn tại. Phải biết cơ chế thực thi nằm ở client, cổng tiếp nhận, nền truyền hay một tổ hợp cụ thể.

## 3. Những loại định danh không được dùng thay nhau

| Định danh | Trả lời câu hỏi nào? | Điều không tự nói được |
|---|---|---|
| Schema ID | Dùng schema đăng ký nào để giải mã theo giao thức? | Không nhận diện một sự kiện nghiệp vụ duy nhất |
| Phiên bản trong họ schema | Schema này ở vị trí nào trong lịch sử đăng ký của họ đó? | Không nhất thiết là phiên bản triển khai ứng dụng |
| Phiên bản hợp đồng | Quy tắc cấu trúc và nghĩa nào được công bố? | Không tự là ID mà serializer cần |
| Event ID | Đây là lần phát sinh nghiệp vụ nào? | Không cho biết schema nếu không có quy tắc bổ sung |
| Phiên bản thực thể | Thay đổi nào mới hơn cho cùng đơn/khách? | Không thay thế event ID hay schema ID |
| Mã lần chạy | Tác vụ kỹ thuật nào đã xử lý dữ liệu? | Không phải khóa chống trùng nghiệp vụ |

Schema ID thường có phạm vi của registry hoặc môi trường theo dịch vụ đang dùng. Không giả định số 42 ở môi trường thử nghiệm và sản xuất luôn trỏ cùng schema. Việc di chuyển thông điệp, schema và ID cần một cơ chế được hỗ trợ hoặc ánh xạ được quản lý.

Phiên bản mới trong một họ cũng không nhất thiết tạo ID mới theo cùng quy tắc ở mọi hệ thống. Kiến trúc nên dựa trên hợp đồng định danh thực tế, không suy quan hệ số học giữa version và ID.

Không dùng từ “version” chung trong metadata rồi để consumer đoán đó là loại nào.

## 4. Nhóm schema và phạm vi kiểm tra tương thích

Các registry có thể dùng khái niệm subject, artifact, group hoặc tên khác để quản lý một họ schema. Bài dùng từ **họ schema** cho trách nhiệm này, không chỉ định một API sản phẩm.

### 4.1. Chọn họ theo giao diện thực sự có quan hệ

Có thể tổ chức theo kênh/topic và phía key/value, theo loại record hoặc theo sự kết hợp phù hợp. Mỗi cách ảnh hưởng những schema nào được đem ra so với nhau.

Nếu nhiều loại sự kiện khác nhau dùng cùng kênh, cần biết chúng chia một họ schema theo union/envelope hay có định danh loại riêng. Không tự đăng ký tất cả vào một họ rồi tắt tương thích khi chúng không giống nhau.

Ngược lại, tách mỗi lần đổi schema thành một họ hoàn toàn mới có thể làm mất ích lợi kiểm tra lịch sử. Nếu đó là một giao diện mới có chủ đích, cần kế hoạch consumer và đường chuyển rõ ràng.

### 4.2. Key và value có trách nhiệm khác nhau

Schema key có thể quyết định cách phân vùng, compact hoặc nhận diện đối tượng trong nền truyền. Đổi biểu diễn key có thể làm cùng thực thể được nhận thành một khóa byte khác, dù schema value còn tương thích.

Do đó kiểm tra key riêng, cùng định danh và thứ tự xử lý liên quan. Không chỉ kiểm tra phần value vì nó chứa nhiều cột hơn.

### 4.3. Chủ sở hữu và phạm vi môi trường

Mỗi họ nên có chủ sở hữu, mô tả loại sự kiện, chính sách tương thích, quyền và vòng đời. Phân biệt môi trường bằng cách tổ chức được quản lý; không để schema thử nghiệm vô tình trở thành hợp đồng sản xuất.

Nếu schema có tham chiếu tới schema khác, cần quản lý định danh và phiên bản phụ thuộc. Một schema gốc còn tồn tại nhưng tham chiếu không đọc được có thể chưa đủ để giải mã.

## 5. Hiểu tương thích bằng reader và writer

### 5.1. Định nghĩa hướng trước khi dùng tên gọi

Trong bài, dùng các hướng sau:

| Hướng | Câu hỏi |
|---|---|
| Backward | Reader mới có đọc được dữ liệu do writer/schema cũ tạo không? |
| Forward | Reader cũ có đọc được dữ liệu do writer/schema mới tạo không? |
| Full | Có đáp ứng cả hai hướng theo chính sách được xét không? |

Ngôn ngữ schema, serializer và registry quyết định cụ thể điều gì được xem là tương thích. Tên chế độ không thay thế việc hiểu chiều và tập phiên bản đang kiểm tra.

Backward hữu ích khi consumer mới phải replay dữ liệu cũ. Forward hữu ích khi producer mới bắt đầu ghi trong khi consumer cũ còn chạy. Những nhu cầu này có thể cùng tồn tại.

### 5.2. Phiên bản gần nhất và toàn lịch sử cần đọc

Một chính sách có thể chỉ kiểm tra với phiên bản trước hoặc kiểm tra với nhiều phiên bản lịch sử, thường được mô tả theo hướng transitive khi xét toàn chuỗi trong phạm vi chính sách.

So với phiên bản gần nhất không tự chứng minh đọc được dữ liệu rất cũ. Nếu consumer cần replay 180 ngày, cần biết những schema nào thực sự có trong 180 ngày và kiểm tra phạm vi tương ứng.

Việc V2 tương thích với V1 và V3 tương thích với V2 không được dùng như một suy luận chung rằng mọi tổ hợp V3/V1 đều an toàn với mọi ngôn ngữ, thay đổi và chế độ. Dùng kiểm tra đúng tập phiên bản mà sản phẩm cần hỗ trợ.

### 5.3. Tương thích cấu trúc không đồng nghĩa tương đương nghiệp vụ

Registry có thể chấp nhận một schema vì trường và kiểu vẫn phù hợp. Nó không tự biết:

- Amount vừa đổi đơn vị nhưng giữ tên và kiểu.
- `customer_id` vừa đổi namespace.
- Event time đang bị thay bằng thời điểm nhận.
- Mã trạng thái mới có làm thay định nghĩa chỉ số không.
- Một trường được thêm có chứa dữ liệu cần hạn chế quyền không.

Cần hợp đồng ngữ nghĩa, kiểm tra và quản lý thay đổi ngoài so cấu trúc.

## 6. Ví dụ Avro: thêm trường có giá trị mặc định

### 6.1. Writer schema V1

Đoạn sau là schema Avro cho ví dụ. Amount là số nguyên ở đơn vị nhỏ nhất của loại tiền được trường `currency` chỉ định; quy tắc các loại tiền hợp lệ do hợp đồng riêng xác định. Ví dụ không dùng số thực để biểu diễn amount.

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "training.orders",
  "fields": [
    {"name": "event_id", "type": "string"},
    {"name": "order_id", "type": "string"},
    {"name": "amount_minor", "type": "long"},
    {"name": "currency", "type": "string"},
    {"name": "occurred_at", "type": "string"}
  ]
}
```

`occurred_at` là chuỗi nên schema trên chưa xác minh nó là một instant hợp lệ có offset. Tương tự, `currency` là chuỗi không tự giới hạn mã, `order_id` là chuỗi không tự bắt không rỗng và `event_id` không tự duy nhất.

Hợp đồng ví dụ yêu cầu nguồn giữ đúng namespace, định dạng thời gian đã thống nhất và tính duy nhất của sự kiện. Những điều đó cần validator/kiểm tra phù hợp.

### 6.2. Reader/writer schema V2

V2 giữ các trường V1 và thêm trường cuối:

```json
{
  "name": "sales_channel",
  "type": ["null", "string"],
  "default": null
}
```

Đây là phần thêm vào mảng `fields`, không phải một schema record độc lập. Nhánh null và default null được chọn có chủ đích cho trường chưa biết ở dữ liệu cũ.

Với quy tắc phân giải Avro trong ví dụ:

- Reader V2 đọc dữ liệu V1 có thể dùng default null cho `sales_channel` vốn chưa được writer V1 ghi.
- Reader V1 đọc dữ liệu V2 không yêu cầu trường mới, nên phần đó không cần xuất hiện trong kết quả reader cũ.

Cần dùng đúng writer schema của dữ liệu và reader schema theo cơ chế của thư viện. Không thử giải mã mọi byte V1 bằng cách giả định chúng vốn được writer V2 ghi.

### 6.3. Default không có nghĩa producer tự được bỏ mọi trường

Default trong quy tắc phân giải reader không phải một cam kết rằng mọi thư viện producer sẽ tự điền trường bị thiếu khi serialize theo V2. Producer vẫn cần tạo bản ghi hợp lệ theo writer schema và hành vi thư viện đang dùng, chẳng hạn gửi `sales_channel = null` khi chưa biết theo hợp đồng.

Cần kiểm tra serializer thực tế; không coi khai báo default đã thay thế kiểm tra payload producer.

### 6.4. Hợp đồng mới vẫn có thể không đáp ứng nhu cầu báo cáo

Consumer V2 đọc được dữ liệu V1 với channel null, nhưng nếu báo cáo mới yêu cầu mọi đơn phải có kênh, nó chưa có đủ dữ liệu lịch sử. Tương thích giải mã không tự tạo giá trị channel cho quá khứ.

Nhóm phải chọn backfill có nguồn, trạng thái chưa xác định hoặc giới hạn phạm vi báo cáo. Không tự gán mọi đơn cũ thành một kênh phổ biến để loại null.

## 7. Những thay đổi cần đánh giá riêng

| Thay đổi | Vì sao cần thận trọng |
|---|---|
| Thêm trường bắt buộc không có cách đọc dữ liệu cũ | Reader mới có thể không có giá trị cho dữ liệu cũ |
| Bỏ trường mà reader cũ yêu cầu | Consumer chưa nâng cấp có thể không đọc được dữ liệu mới |
| Đổi tên trường | Cơ chế alias/ánh xạ và reader/writer phải được hỗ trợ; không chỉ sửa chữ |
| Đổi kiểu số | Promotion hoặc tương thích khác theo ngôn ngữ schema và chiều đọc |
| Đổi tập giá trị enum | Reader cũ có thể chưa hiểu giá trị mới; hành vi phụ thuộc schema/thư viện |
| Đổi đơn vị nhưng giữ kiểu | Có thể qua kiểm tra cấu trúc mà sai mọi phép tính |
| Đổi record/type hoặc namespace | Có thể ảnh hưởng nhận diện và cách chọn schema |
| Đổi key | Có thể thay phân vùng, compact, join hoặc chống trùng |

Không chuyển các quy tắc Avro sang JSON Schema hay Protocol Buffers một cách máy móc. Mỗi ngôn ngữ có cơ chế riêng về trường, giá trị mặc định, tên/số định danh và phân giải. Registry còn có phạm vi kiểm tra tùy sản phẩm và cấu hình.

Khi dùng nhiều định dạng, xây ma trận phép thử theo giao thức thực sự sử dụng. Câu “chế độ FULL đã bật” không đủ để cam kết mọi consumer có hành vi nghiệp vụ tương đương.

## 8. Wire format và envelope thông điệp

### 8.1. Schema ID phải tới được deserializer theo giao thức

Một cơ chế có thể đặt schema ID trong phần đầu nhị phân, header hoặc envelope. Không có một wire format chung cho mọi registry/serializer.

Các bên phải thống nhất serializer, vị trí định danh, cách tìm schema và schema của phần key/value. Một payload JSON có trường `schema_version` không tự tương đương với giao thức nhị phân mà consumer đang chờ.

### 8.2. Envelope có thể giữ ngữ cảnh nghiệp vụ

Một envelope khái niệm có thể gồm:

```text
event_id
 event_type
 contract_version
 source_namespace
 entity_id
 entity_version, nếu nguồn cung cấp
 occurred_at
 payload
```

Các trường này không bắt buộc nằm trong cùng một object với schema ID. Điều quan trọng là reader tìm và kiểm chứng được chúng theo hợp đồng, không dựa vào đoán từ nội dung.

Không dùng contract version để sắp xếp cập nhật cùng thực thể. Một OrderCreated V2 không tự mới hơn một thay đổi trạng thái OrderUpdated V1 chỉ vì số phiên bản schema lớn hơn.

### 8.3. Snapshot và raw cần giữ ngữ cảnh giải mã

Khi lưu thông điệp raw, cần giữ đủ byte/header hoặc tham chiếu để xác định writer schema đúng. Có thể cần bản lưu schema cùng phụ thuộc theo chính sách để phục hồi khi registry không còn truy cập được.

Không xóa header có schema ID khi chuyển thông điệp sang tệp rồi giả định một schema hiện tại sẽ đọc được toàn bộ lịch sử. Nếu chuyển sang biểu diễn chuẩn hóa khác, ghi rõ phiên bản chuyển đổi và khả năng giữ nghĩa/giá trị.

## 9. Quy trình thay đổi có kiểm chứng

### Bước 1: Mô tả thay đổi và tác động

Nêu cấu trúc, đơn vị, nghĩa, quyền, consumer và yêu cầu replay. Dùng lineage hoặc danh sách consumer để tìm những nơi cần kiểm tra, kể cả job ít chạy và bản xuất.

### Bước 2: So schema và hợp đồng trong CI

Kiểm tra cấu trúc theo chính sách registry, các phiên bản lịch sử cần hỗ trợ và những bất biến ngữ nghĩa. Không tắt kiểm tra chỉ vì schema mới bị từ chối; cần hiểu đó là thay đổi phá vỡ hay cách phân nhóm sai.

### Bước 3: Thử reader/writer thật

Dùng fixture cũ/mới, payload thiếu trường, null, enum, số lớn và timestamp có offset. Serialize rồi deserialize bằng đúng thư viện, connector và cấu hình được triển khai.

Một API registry trả “compatible” là một bằng chứng cấu trúc; bộ thử ứng dụng chứng minh những hành vi sử dụng cụ thể mà API đó không bao phủ.

### Bước 4: Đăng ký theo quyền và chính sách

Đăng ký schema được chấp nhận, giữ liên kết với mã, phiên bản hợp đồng và bằng chứng. Có thể dùng cơ chế đăng ký trước hoặc cơ chế tự đăng ký được quản lý, tùy phạm vi.

Tự đăng ký trong sản xuất không nên đồng nghĩa bất kỳ producer nào cũng được tạo họ schema, đổi chính sách hoặc đưa cấu trúc ngoài kiểm soát. Cần quyền và cách phát hiện thay đổi phù hợp.

### Bước 5: Triển khai theo chiều tương thích

Nếu chỉ bảo đảm reader mới đọc dữ liệu cũ, việc nâng consumer trước có thể là một phần kế hoạch phù hợp. Nhưng nó không tự chứng minh consumer cũ đọc được dữ liệu producer mới, nên phải đánh giá phía còn lại trước khi đổi producer.

Không có thứ tự triển khai chung an toàn cho mọi thay đổi. Chọn thứ tự, giao diện song song hoặc kênh phiên bản mới dựa trên ma trận reader–writer đã thử, cùng kế hoạch quay lại.

### Bước 6: Theo dõi và kết thúc giao diện cũ

Đo lỗi giải mã, schema không biết, schema drift, giá trị thiếu và tác động lên đầu ra. Xác nhận consumer cũ đã ngừng hoặc vẫn được hỗ trợ trước khi kết thúc tương thích.

Quay lại mã producer không xóa những thông điệp mới đã được ghi. Kế hoạch rollback cần xem consumer còn đọc được các thông điệp đó và lịch sử replay không bị cắt ngang.

## 10. Xử lý lỗi mà không làm mất dữ liệu âm thầm

### 10.1. Phân biệt các loại lỗi

| Loại | Ví dụ | Phản ứng cần thiết kế |
|---|---|---|
| Không lấy được schema | Registry/mạng/quyền tạm không sẵn sàng | Thử lại có giới hạn, backoff và theo dõi tồn đọng |
| Schema ID không biết | Sai môi trường, schema bị xóa hoặc producer dùng ID sai | Điều tra provenance/định tuyến; không tự dùng schema mới nhất |
| Byte không giải mã được | Wire format sai hoặc dữ liệu hỏng | Giữ bằng chứng được bảo vệ và xử lý theo chính sách |
| Đọc được nhưng sai hợp đồng | Amount sai đơn vị, khóa rỗng, thời gian không hợp lệ | Kiểm tra nghiệp vụ, cách ly/chặn công bố theo tác động |
| Consumer chưa hỗ trợ loại mới | Event type mới chưa có nhánh xử lý | Định tuyến hoặc dừng có kiểm soát theo hợp đồng |

Không tự fallback sang schema mới nhất vì schema ID không lấy được. Một schema khác có thể giải mã sai hoặc khiến dữ liệu nhìn hợp lệ nhưng đổi nghĩa.

### 10.2. Cache có giới hạn

Schema đã cache có thể giúp client tiếp tục với ID đã biết trong một số điều kiện. Producer hoặc consumer gặp schema mới, tiến trình mới khởi động hoặc cache hết hiệu lực có thể vẫn cần registry.

Phải thử hành vi thực tế, bao gồm xác thực, retry và phục hồi. Không khẳng định registry lỗi thì toàn hệ thống luôn dừng ngay hoặc luôn tiếp tục được.

### 10.3. Vùng cách ly và tiến độ nguồn

Cần lưu tham chiếu hoặc payload/header đủ để điều tra, cùng topic/kênh, vị trí nguồn, schema ID, lỗi và phiên bản deserializer. Quyền và retention áp dụng cho cả dữ liệu lỗi.

Việc tiến độ nguồn có được xác nhận sau khi đưa vào vùng lỗi hay phải chờ xử lý phụ thuộc hợp đồng giao nhận và điều kiện đầy đủ của sản phẩm. Chỉ chuyển lỗi ra khỏi luồng chính không tự có nghĩa dữ liệu nghiệp vụ đã được xử lý thành công.

## 11. Replay, sao lưu schema và vòng đời

### 11.1. Payload còn nhưng schema không còn

Nếu consumer không tìm được writer schema hoặc phụ thuộc cần thiết, byte cũ có thể không đọc được đúng. Cần quản lý vòng đời schema theo nhu cầu replay, không chỉ theo những producer hiện còn chạy.

Một schema không còn ghi mới vẫn có thể cần cho lịch sử. Thao tác xóa hoặc thay đổi quyền truy xuất phải được đánh giá cùng thời hạn giữ thông điệp, raw và snapshot.

### 11.2. Di chuyển môi trường hoặc registry

Giữ ngôn ngữ schema, họ schema, phiên bản, tham chiếu và ánh xạ định danh theo cơ chế dịch vụ hỗ trợ. Thử đọc dữ liệu cũ bằng cấu hình sau di chuyển, không chỉ so số schema đã sao chép.

Nếu ID mới không giống ID cũ, cần một kế hoạch ánh xạ hoặc giữ ngữ cảnh cũ. Không sửa byte schema ID hàng loạt theo một quy tắc số học tự đặt.

### 11.3. Replay không chỉ là deserialize

Sau giải mã, còn cần logic, tham số, dữ liệu tham chiếu và cơ chế ghi idempotent. Cùng event ID được đọc lại không được tự tạo fact mới nếu mô hình chỉ giữ sự kiện duy nhất.

Với cập nhật trạng thái, cần thứ tự phiên bản thực thể; schema version không thay vai trò đó. Với tác động bên ngoài như thông báo, phải có cách không lặp hành động ngoài chủ đích.

## 12. Phối hợp Spark, dbt, catalog và DataOps

Spark hoặc connector của nền truyền có thể lấy schema và giải mã theo giao thức được hỗ trợ. Cần kiểm tra mọi executor/tiến trình có đúng quyền, thư viện và cách tra schema; driver đọc được một mẫu không tự chứng minh toàn bộ đường chạy.

Sau chuẩn hóa, dbt có thể quản lý mô hình, tài liệu và kiểm tra trên engine phù hợp. Một cột đã thành chuỗi hoặc decimal ở bảng đích không tự giữ được chứng cứ loại wire gốc nếu bước trước đã ép kiểu/bỏ thông tin đó.

Catalog lakehouse quản lý định danh và metadata bảng; schema registry quản lý hợp đồng thông điệp theo phạm vi của nó. Hai bên không tự đồng bộ chỉ vì cùng dùng từ schema. Cần ánh xạ rõ từ writer schema tới schema chuẩn hóa và phiên bản mô hình đầu ra.

DataOps nên giữ hợp đồng, kiểm tra, cấu hình registry, mã serializer/deserializer và kế hoạch triển khai cùng phiên bản. Metadata lần chạy có thể nối schema ID/họ schema với capture, snapshot và logic để lineage hỗ trợ truy ngược sự cố.

## 13. Bài tập kiểm soát phiên bản

### 13.1. Đề bài

Dùng V1/V2 Avro ở phần 6 và đúng hợp đồng của ví dụ. Xét các tình huống độc lập:

1. Consumer V2 cần replay dữ liệu V1, trường `sales_channel` chưa được ghi ở quá khứ.
2. Producer V2 hoạt động khi một số consumer V1 còn chạy.
3. Producer giữ schema nhưng đổi `amount_minor = 100` từ nghĩa 100 đơn vị nhỏ sang 100 đơn vị lớn.
4. Consumer gặp một schema ID không tồn tại trong registry mà nó đang kết nối; kỹ sư muốn dùng schema mới nhất thay thế.
5. Nhóm muốn xóa V1 vì không còn producer V1, nhưng raw 90 ngày vẫn có thông điệp do V1 tạo.
6. Consumer mới đọc được thông điệp nhưng nạp lại cùng event ID thành một fact mới.

Hãy:

- Chỉ ra chiều tương thích cần kiểm chứng trong câu 1 và 2.
- Mô tả kết quả kỳ vọng của channel khi reader V2 đọc V1.
- Giải thích giới hạn của kiểm tra registry trong câu 3.
- Nêu cách xử lý phù hợp cho câu 4 và 5.
- Phân biệt lỗi schema với lỗi idempotency ở câu 6.
- Liệt kê ít nhất bốn bằng chứng trước khi triển khai một phiên bản mới.

### 13.2. Phần tự đối chiếu

**Câu 1:** Cần reader mới đọc dữ liệu cũ, tức backward theo định nghĩa bài. Với phân giải Avro đã nêu, channel nhận default null. Điều đó không tạo dữ liệu kênh thật cho lịch sử; báo cáo cần kênh phải có chính sách riêng.

**Câu 2:** Cần reader cũ đọc dữ liệu writer mới, tức forward. V1 không yêu cầu trường thêm nên có thể bỏ qua nó trong ví dụ với quy tắc phân giải đúng. Vẫn phải thử thư viện và hành vi ứng dụng thật; một thay đổi khác chưa chắc có cùng tính chất.

**Câu 3:** Schema giữ nguyên có thể qua kiểm tra cấu trúc nhưng nghĩa số thay đổi. Cần hợp đồng đơn vị, kiểm tra giá trị/đối soát và một kế hoạch thay đổi được công bố. Không được gọi đây là tương thích nghiệp vụ chỉ vì deserializer đọc được số long.

**Câu 4:** Không tự dùng schema mới nhất. Kiểm tra môi trường, registry, quyền, wire format, mapping và provenance; giữ thông điệp có dấu vết theo chính sách khi chưa giải mã đúng. Có thể thử lại nếu lỗi tạm, nhưng không che lỗi bằng giải mã theo schema khác.

**Câu 5:** Cần giữ V1 hoặc một phương án phục hồi đủ để đọc thông điệp cùng phụ thuộc trong thời hạn replay được cam kết. Không xóa chỉ dựa vào danh sách producer đang hoạt động. Thử phục hồi và giải mã lịch sử trước khi kết thúc một đường truy cập schema cũ.

**Câu 6:** Giải mã có thể đúng, nhưng việc ghi fact vi phạm grain/idempotency. Event ID và cơ chế chống trùng phải được quản lý riêng; schema ID không nhận diện sự kiện duy nhất.

Bằng chứng triển khai có thể gồm kết quả so schema với tập phiên bản cần hỗ trợ; thử reader/writer cũ/mới thật; kiểm tra nghĩa đơn vị, thời gian và null; quyền/định tuyến; replay và retry; quan sát lỗi; kế hoạch chuyển đổi/rollback. Chọn những bằng chứng liên quan phạm vi sản phẩm, không chỉ một phản hồi compatible từ registry.

## 14. Câu hỏi tự kiểm tra

- Vì sao schema ID không nên được dùng làm phiên bản thực thể hoặc khóa chống trùng?
- Một default giúp reader đọc dữ liệu cũ khác việc producer tự điền trường thế nào?
- Khi nào kiểm tra với phiên bản gần nhất chưa đủ cho replay?
- Vì sao đổi key có thể tác động nhiều hơn khả năng giải mã value?
- Catalog bảng và registry thông điệp phải liên kết metadata nào để truy vết đầu cuối?
- Khi registry không sẵn sàng, cần thử những trường hợp nào ngoài client có cache nóng?

Schema registry giúp biến schema thành một giao diện được quản lý và có lịch sử. Để thông điệp tiếp tục sử dụng được, nhóm phải giữ rõ chiều tương thích, định danh, semantics và vòng đời; đồng thời kiểm chứng các reader/writer thật, đường replay và cách ghi đầu ra. Khi đó thay đổi schema trở thành một phần của quy trình phát triển dữ liệu có thể quan sát và kiểm soát.