# So sánh CSV, JSON, Avro, Parquet và ORC theo kiểu sử dụng

Một tệp có thể thuận tiện để con người mở xem nhưng tốn công phân tích kiểu; một định dạng giữ schema rõ có thể phù hợp cho trao đổi sự kiện nhưng chưa tối ưu truy vấn chỉ đọc vài cột; một định dạng theo cột có thể giảm I/O cho phân tích nhưng không tự cung cấp transaction của cả bảng.

Chọn định dạng vì vậy phải bắt đầu từ cách dữ liệu được tạo, đọc, sửa và quản lý. Trong một nền tảng dữ liệu, CSV hoặc JSON có thể xuất hiện ở ranh giới trao đổi, Avro có thể phục vụ dữ liệu bản ghi có schema, còn Parquet hoặc ORC thường được cân nhắc cho lưu trữ phân tích. Một pipeline có thể dùng nhiều định dạng ở những lớp khác nhau, với hợp đồng và phép đối soát bảo vệ ý nghĩa xuyên các bước.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt định dạng văn bản, nhị phân, theo bản ghi và theo cột.
- So sánh CSV, JSON, Avro, Parquet và ORC theo cấu trúc, schema, kiểu và cách truy cập.
- Nhận diện rủi ro mất mã có số 0 đầu, khác biệt null, số tiền và timestamp khi chuyển định dạng.
- Phân biệt Avro container file với cách mã hóa thông điệp, định dạng tệp với giao thức bảng lakehouse.
- Thiết kế phép thử tính đúng và benchmark đại diện thay vì kết luận từ kích thước tệp nhỏ.
- Chọn định dạng theo từng bước tiếp nhận, chuẩn hóa, phân tích và trao đổi trong pipeline dbt, Spark và DataOps.

## 2. Định dạng tệp quyết định gì và chưa quyết định gì?

Một định dạng quy định cách biểu diễn giá trị, cấu trúc và một phần metadata trong tệp. Nó ảnh hưởng việc đọc cột, phân tích bản ghi, nén, tìm phạm vi và trao đổi giữa công cụ.

Định dạng không tự xác định:

- Grain và khóa nghiệp vụ của tập dữ liệu.
- Múi giờ nghiệp vụ hoặc ý nghĩa đơn vị tiền.
- Những bản ghi nào được phép sử dụng.
- Cách áp dụng nhiều phiên bản, gửi lại hoặc xóa.
- Tập tệp nào tạo thành phiên bản bảng đã công bố.
- Tính nguyên tử và xử lý xung đột giữa nhiều writer của cả bảng.
- Người dùng được đọc hàng/cột nào.

Một thư mục Parquet không tự là một bảng lakehouse có giao dịch. CSV kèm manifest có thể tạo một gói trao đổi có kiểm soát, nhưng manifest đó vẫn cần hợp đồng và cơ chế công bố phù hợp.

### 2.1. Ba lớp cần phân biệt

```text
Định dạng tệp: CSV, JSON, Avro, Parquet, ORC

Schema/hợp đồng: tên trường, kiểu, nullability, grain, đơn vị,
                thời gian, khóa, quy tắc và phiên bản

Giao thức bảng/catalog: tập tệp, snapshot, commit, cập nhật/xóa,
                       metadata và quyền theo thiết kế
```

Một lựa chọn ở lớp đầu không tự hoàn tất hai lớp sau. Nhiều engine đọc được cùng tệp cũng chưa chứng minh cùng hiểu mọi logical type hoặc cùng ghi/cập nhật bảng an toàn.

## 3. Các trục so sánh quan trọng

### 3.1. Theo hàng và theo cột

Định dạng theo bản ghi đặt dữ liệu để xử lý từng bản ghi hoặc các khối bản ghi thuận tiện. Nó thường phù hợp với luồng đọc nhiều thuộc tính của từng đối tượng, trao đổi hoặc tuần tự hóa.

Định dạng theo cột tổ chức dữ liệu trong các khối có cấu trúc cột. Engine có thể đọc những cột cần thiết và dùng metadata để bỏ qua một phần dữ liệu khi được hỗ trợ. Nó thường phù hợp với truy vấn quét/tổng hợp trên nhiều dòng nhưng chỉ cần một số cột.

Đây là xu hướng theo tải, không phải tuyên bố mọi truy vấn theo cột đều nhanh hơn hoặc định dạng theo hàng không dùng được cho phân tích.

### 3.2. Schema có trong tệp, ngoài tệp hay được suy luận?

Có schema nhúng giúp reader biết tên và kiểu theo cơ chế định dạng. Tuy nhiên, ý nghĩa của `amount` là đồng hay xu vẫn có thể cần hợp đồng riêng.

Không có schema nhúng đầy đủ không có nghĩa không thể có schema: CSV có thể đi cùng một tài liệu hoặc catalog rất chặt. Ngược lại, một file có schema vẫn có thể sai kiểu nghiệp vụ hoặc sai giá trị.

Suy luận schema tiện cho khám phá, nhưng không phải bằng chứng hợp đồng nguồn. Một mẫu nhỏ có thể không có mã số 0 đầu, giá trị cực lớn, trường mới hoặc trạng thái null.

### 3.3. Con người đọc được khác với dễ vận hành

CSV/JSON có thể xem bằng công cụ văn bản, giúp điều tra nhỏ. Nhưng hàng triệu dòng, ký tự escape hoặc payload nhạy cảm vẫn khó đọc và cần quyền phù hợp.

Avro/Parquet/ORC cần thư viện hoặc công cụ hiểu định dạng để xem dữ liệu. Chúng có thể giảm công việc suy kiểu hoặc I/O ở những tải phù hợp. Khả năng vận hành phụ thuộc cả công cụ kiểm tra, metadata và runbook, không chỉ việc mở được bằng trình soạn thảo.

## 4. Bảng so sánh tổng quan

| Tiêu chí | CSV | JSON | Avro | Parquet | ORC |
|---|---|---|---|---|---|
| Biểu diễn chính | Văn bản các trường/bản ghi theo dialect | Văn bản có cấu trúc lồng | Nhị phân theo bản ghi với schema theo cơ chế dùng | Nhị phân theo cột | Nhị phân theo cột |
| Schema | Thường nằm ngoài tệp; header không đủ mô tả kiểu | Cấu trúc hiện trong tài liệu; hợp đồng/schema thường quản lý riêng | Schema writer là phần thiết yếu; container file có schema trong metadata | Có schema/metadata kiểu trong tệp | Có schema/metadata kiểu trong tệp |
| Dữ liệu lồng | Không trực tiếp tự nhiên; phải quy ước hoặc tách bảng | Object/array tự nhiên | Record/array/map và kiểu theo schema | Hỗ trợ cấu trúc lồng qua biểu diễn của định dạng | Hỗ trợ các kiểu phức hợp theo định dạng |
| Chọn ít cột | Thường vẫn phải đọc/phân tích dòng liên quan | Thường phải phân tích tài liệu liên quan | Thường xử lý bản ghi/khối, không như lưu theo cột | Có lợi thế khi engine chỉ đọc cột cần | Có lợi thế khi engine chỉ đọc cột cần |
| Khám phá bằng văn bản | Thuận tiện với dữ liệu phẳng đơn giản | Thuận tiện với payload cấu trúc | Cần công cụ | Cần công cụ | Cần công cụ |
| Thay đổi schema | Cần hợp đồng và parser chặt | Linh hoạt cú pháp, dễ trôi kiểu/hình dạng nếu không kiểm soát | Có quy tắc writer/reader schema cần kiểm chứng | Cần phối hợp schema tập tệp và engine | Cần phối hợp schema tập tệp và engine |
| Tải đáng cân nhắc | Trao đổi phẳng, xuất cho công cụ tương thích | API, sự kiện/tài liệu, raw bán cấu trúc | Tuần tự hóa có schema, trao đổi/lưu bản ghi | Phân tích warehouse/lakehouse nhiều engine phù hợp | Phân tích theo cột trong hệ sinh thái hỗ trợ phù hợp |

Các ô mô tả đặc tính khái quát. Tính năng codec, index, logical type và hỗ trợ đọc/ghi phụ thuộc thư viện, engine và phiên bản. Không chọn chỉ bằng một ô “có” trong bảng.

## 5. CSV: đơn giản khi hợp đồng đơn giản và rõ ràng

### 5.1. CSV không chỉ là tách chuỗi bằng dấu phẩy

Một tệp có thể quy định delimiter, quote, escape, encoding, header, kết thúc dòng và biểu diễn null. Có trường chứa dấu phân cách hoặc xuống dòng; parser phải hiểu quy tắc tương ứng.

Ví dụ học tập:

```csv
payment_id,sku,amount_vnd,region,note
P1,00123,100000,SOUTH,"Gói A, loại 1"
P2,00456,50000,,"Khách chưa xác định khu vực"
```

Tách mỗi dòng bằng `split(',')` sẽ tách sai trường note của P1. Chuỗi `00123` là mã SKU, không phải số lượng; suy luận thành số có thể làm mất số 0 đầu.

Ô region trống của P2 chưa nói rõ nó là SQL NULL, chuỗi rỗng hay dữ liệu chưa được nhận. Hợp đồng phải quy định. Dùng chuỗi `NULL` làm ký hiệu cũng cần escape khi giá trị thật có thể là chữ `NULL`.

### 5.2. Những điều cần ghi trong hợp đồng CSV

```text
Encoding và cách xử lý ký tự không hợp lệ
Delimiter, quote, escape và newline
Có header không, thứ tự cột và tên cột
Kiểu/đơn vị/định dạng của từng trường
Biểu diễn null và chuỗi rỗng
Trường có được chứa newline không
Phạm vi và grain của tệp
Schema version, số dòng/tập khóa kỳ vọng nếu có
Cơ chế nén và parser/engine đã kiểm tra
```

Dấu thập phân, phân cách hàng nghìn và định dạng ngày cần rõ. Chuỗi `1,234` có thể bị hiểu khác theo hợp đồng hoặc công cụ. Không để locale của máy chạy tự quyết định tiền và ngày nghiệp vụ.

### 5.3. Kiểu dữ liệu và dữ liệu lỗi

CSV thường lưu biểu diễn văn bản, nên reader cần schema rõ để chuyển kiểu. Ngày sai, số vượt phạm vi hoặc cột lệch phải có phản ứng: từ chối, cách ly hoặc xử lý theo một ngoại lệ được định nghĩa.

Không tự biến số tiền không đọc được thành 0. Nếu parser trả NULL khi lỗi, giữ chỉ báo để phân biệt lỗi với giá trị thiếu hợp lệ.

### 5.4. Đánh đổi truy cập

CSV phù hợp khi bên nhận cần dữ liệu phẳng và hệ sinh thái hỗ trợ tốt. Chi phí có thể tăng khi phải quét/phân tích nhiều dòng hoặc suy lại kiểu ở mỗi truy vấn.

Một tệp CSV nén ở lớp ngoài có thể làm khả năng chia đọc song song khác với tệp không nén, tùy codec/parser/engine. Không kết luận “CSV luôn chia được” hoặc “mọi tệp nén đều không chia được”. Cần thử đúng hình thức tệp dự định dùng.

## 6. JSON: cấu trúc lồng thuận tiện, schema vẫn cần quản lý

### 6.1. Một tài liệu có thể chứa nhiều cấp

```json
{
  "schema_version": 1,
  "payment_id": "P1",
  "sku": "00123",
  "amount_vnd": 100000,
  "event_time": "2026-05-01T09:00:00+07:00",
  "region": "SOUTH",
  "items": [
    {"line_id": "L1", "quantity": 2}
  ]
}
```

JSON có number, string, boolean, object, array và null. Timestamp ở ví dụ là string cho đến khi được phân tích theo hợp đồng. `amount_vnd` là number, nhưng quy tắc số nguyên, phạm vi và đơn vị vẫn cần kiểm tra.

Hệ sinh thái parser/ngôn ngữ có thể có giới hạn biểu diễn số khác nhau. Không mặc định mọi số nguyên lớn hoặc thập phân đi qua mọi reader mà giữ chính xác. Với ID, dùng string khi ngữ nghĩa là mã; với tiền, chọn quy tắc và kiểu chuẩn hóa phù hợp.

### 6.2. JSON Lines khác một mảng JSON lớn

Một tệp chứa một mảng tài liệu lớn:

```json
[
  {"payment_id": "P1", "amount_vnd": 100000},
  {"payment_id": "P2", "amount_vnd": 50000}
]
```

khác với một quy ước mỗi dòng là một tài liệu hoàn chỉnh:

```jsonl
{"payment_id":"P1","amount_vnd":100000}
{"payment_id":"P2","amount_vnd":50000}
```

JSON Lines là quy ước đóng gói nhiều tài liệu, không phải một tài liệu JSON đơn chứa hai object đứng liền nhau. Nó có thể thuận tiện cho tiếp nhận từng bản ghi khi parser hỗ trợ, nhưng cần ghi encoding, newline, tài liệu nhiều dòng và cơ chế nén.

Không mặc định bật một tùy chọn multiline là tối ưu hoặc đúng với mọi bộ tệp. Cách đóng gói ảnh hưởng parallelism, lỗi cục bộ và bộ nhớ reader.

### 6.3. Thiếu trường, null và mảng rỗng khác nhau

```text
Không có items: trường vắng mặt
items: null: trường có giá trị JSON null
items: []: mảng có 0 phần tử
items: {}: object, khác kiểu array
```

Hợp đồng có thể chọn một cách chuẩn hóa, nhưng không nên gộp chúng ngầm. Với cập nhật từng phần, thiếu trường có thể nghĩa là giữ nguyên, null có thể nghĩa là xóa; đó là quy tắc nguồn phải xác nhận.

Bung mảng cần giữ khóa cha, khóa phần tử và grain. Bung hai mảng độc lập có thể tạo tích số dòng và làm tổng tiền bị nhân; đổi định dạng tệp không sửa được lỗi mô hình đó.

### 6.4. Khi nào giữ JSON lâu hơn?

Raw có thể giữ payload được phép cùng metadata để xử lý lại hoặc điều tra. Những trường dùng thường xuyên nên được chuẩn hóa thành kiểu và mô hình dùng chung khi có lợi.

Không cần bung mọi trường ít dùng ngay từ đầu. Cũng không nên để mọi dashboard tự phân tích JSON và ép kiểu khác nhau cho cùng một chỉ tiêu quan trọng.

## 7. Avro: tuần tự hóa bản ghi với writer/reader schema

### 7.1. Schema là phần của cách hiểu dữ liệu

Avro dùng schema để mã hóa/giải mã kiểu và cấu trúc. Một schema minh họa:

```json
{
  "type": "record",
  "name": "PaymentEvent",
  "namespace": "learning.commerce",
  "fields": [
    {"name": "payment_id", "type": "string"},
    {"name": "sku", "type": "string"},
    {"name": "amount_vnd", "type": "long"},
    {
      "name": "event_time",
      "type": {"type": "long", "logicalType": "timestamp-micros"}
    },
    {"name": "region", "type": ["null", "string"], "default": null}
  ]
}
```

`sku` là string để giữ mã. `amount_vnd` là long theo hợp đồng VND nguyên của ví dụ; vẫn cần kiểm tra không âm/phạm vi nghiệp vụ nếu yêu cầu. Kiểu `timestamp-micros` biểu diễn thời điểm theo đơn vị microsecond kể từ epoch theo semantics logical type; việc chuyển chuỗi có offset của nguồn sang giá trị đó phải được thực hiện đúng.

Không lấy một long bất kỳ rồi gắn nhãn timestamp nếu chưa biết đơn vị. Microsecond khác millisecond theo hệ số 1000.

Schema này chỉ minh họa kiểu dữ liệu, không chứa toàn bộ khóa, trạng thái, grain hay quyền của một hệ thống thanh toán.

### 7.2. Container file khác payload thông điệp

Avro Object Container File có cấu trúc để lưu các khối bản ghi và metadata, trong đó có writer schema theo cơ chế định dạng. Các khối/sync marker hỗ trợ những cách đọc tệp phù hợp khi thư viện/engine sử dụng chúng.

Một thông điệp mã hóa Avro trên một hệ thống truyền tin không tự là một container file hoàn chỉnh. Nó có thể dùng envelope, schema ID hoặc cơ chế trao đổi schema riêng do hệ thống chọn.

Vì vậy cần biết reader lấy writer schema ở đâu: từ container, registry, cấu hình hay một giao thức đóng gói được xác nhận. Chỉ có bytes và tên “Avro” chưa đủ để vận hành một consumer.

### 7.3. Schema evolution có quy tắc, không phải tự chấp nhận mọi thay đổi

Avro có cơ chế phân giải writer schema và reader schema. Thêm trường, bỏ trường, đổi kiểu, tên hoặc enum cần được xét theo quy tắc tương thích và đường dùng thực tế.

Ví dụ, một reader mới muốn đọc bản ghi cũ chưa có trường mới có thể cần default phù hợp theo quy tắc schema. Default không có nghĩa writer được phép tùy ý bỏ mọi trường khi mã hóa theo schema hiện hành.

Union có thứ tự nhánh và quy tắc default cần được kiểm chứng với thư viện đang dùng. Ví dụ đặt null ở nhánh đầu và default null giúp mô tả ý định cho trường tùy chọn trong nhiều hệ sinh thái, nhưng vẫn phải thử writer/reader thật.

Không dùng thay đổi schema để âm thầm đổi `amount_vnd` thành tiền tệ khác mà vẫn giữ tên và kiểu. Tương thích cú pháp không chứng minh tương thích ý nghĩa.

### 7.4. Kiểu sử dụng đáng cân nhắc

Avro phù hợp để xem xét khi cần bản ghi có schema, trao đổi qua pipeline hoặc giữ dữ liệu theo khối bản ghi với khả năng phân giải schema. Nó không có cùng bố cục theo cột với Parquet/ORC để tối ưu đọc vài thuộc tính trên nhiều dòng.

Chọn codec và cấu trúc container theo khả năng reader/writer. Không khẳng định một codec hoặc định dạng luôn nhỏ/nhanh hơn nếu chưa đo dữ liệu và tải cụ thể.

## 8. Parquet: tổ chức cột cho quét phân tích

### 8.1. Bố cục khái niệm

Một tệp Parquet gồm các row group; trong mỗi row group, dữ liệu được tổ chức thành những column chunk và các page theo cấu trúc định dạng. Metadata mô tả schema và các thông tin phục vụ đọc.

```text
Tệp Parquet
├── Row group 1
│   ├── Cột payment_id
│   ├── Cột business_date
│   └── Cột amount_vnd
├── Row group 2
│   ├── Cột payment_id
│   ├── Cột business_date
│   └── Cột amount_vnd
└── Metadata/footer theo cấu trúc tệp
```

Khi chỉ cần ngày và tiền, engine có thể tránh đọc các cột không cần theo khả năng triển khai. Thống kê và những cấu trúc tùy chọn có thể giúp bỏ qua phần dữ liệu không phù hợp bộ lọc.

Không phải mọi điều kiện đều giúp bỏ qua row group/tệp. Cần xem kế hoạch và byte thực đọc; bộ lọc xuất hiện trong SQL chưa chứng minh engine đọc ít dữ liệu hơn.

### 8.2. Encoding và compression khác nhau

Encoding biểu diễn giá trị hiệu quả theo đặc tính dữ liệu; compression nén các đơn vị dữ liệu theo codec. Lưu theo cột thường tạo điều kiện khai thác các giá trị cùng kiểu hoặc lặp, nhưng kết quả phụ thuộc dữ liệu và cấu hình.

Một bảng có nhiều chuỗi ngẫu nhiên dài sẽ có đặc tính khác bảng mã phân loại lặp. Không lấy tỷ lệ nén của một mẫu đơn giản làm ước lượng chung.

### 8.3. Dữ liệu lồng vẫn giữ được nhưng cần kiểm tra đọc/ghi

Parquet hỗ trợ biểu diễn cấu trúc lồng theo cơ chế của định dạng. Engine có thể đọc thành struct/array hoặc dạng tương ứng.

Cần kiểm tra null của cả cấu trúc, mảng rỗng, phần tử null, kiểu decimal và timestamp xuyên các engine. Những khác biệt về logical type, độ chính xác hoặc chế độ tương thích có thể làm cùng một tệp được hiểu khác với mong muốn.

### 8.4. Parquet không tự quản lý một bảng cập nhật

Nhiều tệp Parquet chỉ tạo một tập tệp. Để update/delete/merge, snapshot và nhiều writer an toàn, cần giao thức bảng hoặc một cơ chế quản lý phù hợp.

Không sửa/xóa trực tiếp vài tệp của bảng lakehouse chỉ vì chúng là Parquet. Metadata có thể vẫn tham chiếu các tệp đó, còn reader lịch sử đang sử dụng chúng.

## 9. ORC: lưu theo cột với stripe và metadata phục vụ đọc

ORC cũng là định dạng theo cột cho tải phân tích. Tệp được tổ chức thành stripe, với các cấu trúc dữ liệu và metadata/index theo định dạng; các thống kê hỗ trợ engine bỏ qua phần dữ liệu khi điều kiện và khả năng đọc phù hợp.

ORC hỗ trợ kiểu và cấu trúc phức hợp trong hệ sinh thái tương thích. Các cách encoding, compression, index hoặc tối ưu cụ thể cần được kiểm chứng theo thư viện và cấu hình.

### 9.1. So Parquet với ORC bằng hệ sinh thái và tải

Những câu hỏi hữu ích:

- Các engine đọc/ghi mục tiêu hỗ trợ định dạng và logical type nào ổn định?
- Công cụ nào hỗ trợ nested type, decimal, timestamp và schema evolution theo yêu cầu?
- Query cần những cột, bộ lọc và cách nhóm nào?
- Metadata/index thực sự được writer tạo và reader sử dụng ra sao?
- Kích thước stripe/row group, file size và codec được thử ở cấu hình nào?
- Giao thức bảng/catalog định dùng hỗ trợ tổ hợp định dạng và thao tác nào?

Không tuyên bố ORC luôn nhanh hơn Parquet hoặc ngược lại. Benchmark phải cùng dữ liệu logic, cùng đầu ra và cấu hình có thể giải thích; kết quả của một engine không tự áp dụng cho engine khác.

### 9.2. Định dạng ORC không tự là giao dịch bảng

Một số hệ sinh thái có các cơ chế quản lý giao dịch hoặc cập nhật dựa trên tệp ORC. Những bảo đảm đó thuộc tổ hợp hệ thống, metadata và giao thức, không tự có chỉ từ phần mở rộng `.orc`.

Cũng như Parquet, cần quản lý tập tệp hiện hành, lịch sử, commit, quyền và bảo trì theo thiết kế bảng thực tế.

## 10. Một hợp đồng dữ liệu đi qua nhiều định dạng

Giả sử nguồn cần chuyển ba bản ghi học tập:

| payment_id | sku | amount_vnd | event_time | region |
|---|---|---:|---|---|
| P1 | 00123 | 100000 | 2026-05-01T09:00:00+07:00 | SOUTH |
| P2 | 00456 | 0 | 2026-05-01T10:00:00+07:00 | NULL hợp lệ |
| P3 | 00123 | 50000 | 2026-05-02T08:00:00+07:00 | NORTH |

Quy tắc:

- Một dòng là một payment; payment_id duy nhất trong nguồn SHOP_A.
- SKU là mã chuỗi, giữ số 0 đầu.
- Tiền VND nguyên không âm; 0 hợp lệ, NULL tiền không hợp lệ.
- event_time là thời điểm có offset; ngày nghiệp vụ được tính theo Asia/Ho_Chi_Minh.
- region thiếu được phép và phải phân biệt với chuỗi rỗng nếu hợp đồng nguồn có cả hai.
- Chưa có sửa, gửi lại hoặc hoàn trong bộ chuẩn.

Kết quả kiểm chứng qua mọi bước:

```text
Tập payment: P1, P2, P3
Số dòng: 3
SKU của P1/P3: chuỗi 00123
Tiền tổng: 150000 VND
Ngày 01/05: 100000; ngày 02/05: 50000
P2 có số tiền 0, region SQL NULL sau chuẩn hóa
```

Tổng 150000 không phát hiện được việc SKU bị đổi thành 123. Số dòng 3 không phát hiện event_time lệch múi giờ. Cần kiểm tra đúng thuộc tính và ý nghĩa tương ứng.

### 10.1. Chọn theo từng bước

Một kiến trúc minh họa có thể:

```text
API JSON hoặc bộ CSV đối tác
→ vùng raw giữ dữ liệu được phép cùng manifest/schema
→ chuẩn hóa khóa, tiền, thời điểm và null
→ bảng phân tích dùng Parquet hoặc ORC theo hệ sinh thái phù hợp
→ đầu ra CSV/JSON theo hợp đồng bên nhận
```

Avro có thể là một lựa chọn ở bước trao đổi/lưu bản ghi có schema khi nhu cầu và hệ thống phù hợp. Không cần buộc cả năm định dạng vào một pipeline chỉ để thể hiện danh mục công nghệ.

### 10.2. Không có định dạng nào sửa dữ liệu thiếu

Nếu P3 chưa được nguồn gửi, đổi CSV sang Parquet không làm P3 xuất hiện. Nếu nguồn gửi P1 hai lần, ghi ra ORC không tự quyết định đó là gửi lại hay hai giao dịch thật.

Danh tính, phiên bản, độ đầy đủ và công bố vẫn là trách nhiệm của pipeline và hợp đồng dữ liệu.

## 11. Chuyển đổi định dạng phải có đường lỗi và provenance

### 11.1. Giữ nguyên nguồn khi có mục đích và được phép

Lưu đầu vào được phép cùng định danh lô, thời điểm tiếp nhận, schema và vị trí nguồn giúp xử lý lại khi parser hoặc logic sai. Raw không có nghĩa được thu thập mọi trường hoặc giữ vô hạn.

Nếu đầu vào đã được loại trường/che trước khi lưu, ghi rõ khả năng tái xử lý bị giới hạn ra sao. Một tệp JSON gốc có thông tin nhạy cảm không nên được chép vào log hoặc fixture phát triển.

### 11.2. Phân loại lỗi

```text
Lỗi đóng gói: tệp thiếu, nén hỏng, encoding không đọc được
Lỗi cú pháp: CSV quote lệch, JSON sai cú pháp, dữ liệu nhị phân không hợp lệ
Lỗi schema: thiếu trường, sai kiểu hoặc logical type không hỗ trợ
Lỗi nghiệp vụ: khóa trùng, tiền âm ngoài hợp đồng, thời gian không hợp lệ
Lỗi phạm vi: thiếu bản ghi/tệp kỳ vọng hoặc chọn nhầm phiên bản
```

Phản ứng có thể là từ chối lô, cách ly tài liệu/bản ghi hoặc công bố tạm theo hợp đồng. Không bỏ dòng lỗi rồi gắn nhãn đầu ra đầy đủ mà không đo phần ảnh hưởng.

### 11.3. Đồng nhất kiểu ở lớp chuẩn hóa

Một schema chuẩn hóa có thể quy định payment_id/SKU là string, amount_vnd là số nguyên hoặc decimal đủ phạm vi, event_time là kiểu thời điểm theo quy ước engine và business_date là ngày đã tính đúng múi giờ.

Kiểu hiện thực có thể khác tên giữa engine nhưng phải giữ giá trị, độ chính xác và ý nghĩa. Không lấy tên kiểu gần giống làm bằng chứng tương đương, nhất là timestamp và decimal.

Khi bổ sung schema mới, kiểm tra cả đọc dữ liệu cũ bằng reader mới và đường trao đổi reader cũ/writer mới nếu còn cần hỗ trợ. Tương thích một chiều không chứng minh tương thích mọi chiều.

## 12. Benchmark đúng kiểu sử dụng

### 12.1. Chọn tải đại diện

Nên thử những kiểu đọc liên quan:

| Tải | Câu hỏi cần đo |
|---|---|
| Đọc toàn bản ghi để trao đổi | Parse/serialize, throughput, CPU và byte |
| Tổng hợp ít cột trên nhiều dòng | Column pruning, byte quét, thời gian và chi phí |
| Lọc khoảng ngày | Metadata/partition/layout có giúp bỏ dữ liệu không? |
| Đọc cấu trúc lồng | Cột con được đọc thế nào, bung mảng làm tăng dòng bao nhiêu? |
| Đọc nhiều tệp nhỏ | Listing/metadata/open overhead và parallelism |
| Ghi/cập nhật theo lô | Throughput, kích thước tệp, schema và commit theo hệ thống |
| Truy vấn đồng thời | Thời gian chờ, p95/p99, tỷ lệ lỗi và tài nguyên |

Không gọi một lookup theo khóa trên một tệp lớn là bằng chứng cho mọi truy vấn phân tích. Định dạng tệp cũng không thay thế chỉ mục hay hệ thống phục vụ có yêu cầu truy cập riêng.

### 12.2. Giữ cùng dữ liệu logic và đầu ra

Trước khi đo tốc độ, đối chiếu schema, tập khóa, giá trị, ngày nghiệp vụ, nested/null và các bất biến. Một phương án nhanh vì bỏ trường hoặc bỏ bản ghi lỗi không tương đương phương án giữ đủ hợp đồng.

Ghi engine, thư viện, phiên bản, codec, file size, row group/stripe và layout. Không buộc mọi định dạng dùng cấu hình giống hệt nếu cấu trúc khác nhau, nhưng phải giải thích lựa chọn và dùng mức tối ưu hợp lý tương ứng.

### 12.3. Không suy tỷ lệ tiết kiệm chỉ từ số cột

Một bảng có 200 cột, query đọc 5 cột không tự bảo đảm byte giảm đúng 40 lần. Các cột có độ rộng/nén khác nhau; metadata, vị trí dòng, nested data và kế hoạch đọc còn ảnh hưởng.

Tương tự, bộ lọc chọn 1% dòng không tự làm chỉ đọc 1% byte. Điều đó phụ thuộc dữ liệu được bố trí, thống kê và engine có loại bỏ được các phần không cần hay không.

Đo byte thực đọc, request, CPU, bộ nhớ và thời gian đầu cuối. Phân biệt cache lạnh/ấm, thời gian cấp compute, lập kế hoạch và thực thi.

### 12.4. Tính cả chi phí xây và bảo trì

Chuyển JSON sang định dạng cột tạo compute, đọc/ghi và storage dẫn xuất. Compaction, giữ raw, lịch sử snapshot và xuất dữ liệu tạo thêm chi phí.

Lợi ích phải được đánh giá trong tần suất đọc/ghi thực tế. Một bản chuẩn hóa được dùng nhiều lần có thể có giá trị khác với một tệp chỉ đọc một lần rồi xóa.

## 13. Phối hợp Spark, dbt và kiến trúc lakehouse

### 13.1. Spark cần schema và tùy chọn parser có chủ đích

Spark có thể đọc/ghi nhiều định dạng theo các khả năng và cấu hình được hỗ trợ. Cần xác định schema, encoding, delimiter, multiline, compression và chế độ xử lý dữ liệu lỗi phù hợp nguồn.

Không mặc định schema inference luôn gặp đủ mọi biến thể. Kiểm tra trạng thái lỗi, trường bị chuyển thành NULL và số bản ghi trước/sau. Khi ghi, kiểm soát số tệp/partition, nhưng không dùng một số task cố định cho mọi khối lượng.

Logical type và tính tương thích phải thử với những reader thật sự dùng sau đó. Ghi thành công không chứng minh engine khác hiểu cùng timestamp, decimal hoặc nested type.

### 13.2. dbt tổ chức mô hình trên engine đích

dbt có thể tổ chức nguồn/mô hình/kiểm tra trong môi trường được hỗ trợ. Việc engine đọc external files, quản lý bảng hoặc chuyển kiểu phụ thuộc adapter/connector và nền tảng.

Không xem CSV/JSON/Parquet như các “phương ngữ dbt” có cùng semantics. Cần chuẩn hóa ở ranh giới phù hợp, rồi để các mô hình nghiệp vụ dùng schema ổn định.

Kiểm tra quan trọng gồm khóa, null theo điều kiện, tổng/đơn vị và thời gian; chỉ kiểm tra một file đọc được là chưa đủ.

### 13.3. Lakehouse bổ sung quản lý bảng

Chọn Parquet/ORC hoặc một định dạng được giao thức hỗ trợ là một phần thiết kế. Cần thêm catalog, commit, snapshot, schema evolution, update/delete và quyền theo tổ hợp thực tế.

Không dùng công cụ đọc tệp trực tiếp để bỏ qua metadata bảng khi bảng có cấu trúc thay đổi/xóa cần được áp dụng. Cũng không dọn tệp cũ theo tuổi nếu snapshot còn tham chiếu.

### 13.4. DataOps quản lý hợp đồng và bằng chứng

Lưu phiên bản schema, parser options, code, thư viện/engine và fixture. Khi đổi codec, định dạng hoặc logical type, chạy lại các ca có khả năng phát hiện mất ý nghĩa tương ứng.

Lineage nên nối đầu ra với tệp/lô/snapshot nguồn, phạm vi và code chuyển đổi. Chỉ giữ thông tin cần thiết với quyền và vòng đời phù hợp; không tạo thêm bản sao hạn chế trong log chung.

Công bố đầu ra sau khi dữ liệu đủ và qua kiểm tra. Tập tệp mới xuất hiện không tự là phiên bản bảng hoàn chỉnh cho người dùng.

## 14. Những nhầm lẫn thường gặp

### “CSV không có schema nên có thể đổi cột tùy ý”

Schema có thể nằm ngoài tệp. Consumer vẫn cần biết thứ tự, kiểu, null và ý nghĩa; đổi tùy ý sẽ phá hợp đồng.

### “JSON hợp lệ thì dữ liệu đúng”

JSON string `"100000"` và number `100000` khác kiểu; một quantity -5 có thể đúng cú pháp nhưng sai nghiệp vụ. Cần kiểm tra nhiều tầng.

### “Avro có schema nên mọi thay đổi đều tương thích”

Phân giải writer/reader có quy tắc. Cần kiểm tra các đường nâng cấp và ý nghĩa, không chỉ tên trường.

### “Parquet/ORC tự là bảng ACID”

Đó là định dạng tệp. Bảo đảm của bảng thuộc giao thức và hệ thống phối hợp đọc/ghi.

### “Định dạng theo cột luôn tốt nhất”

Cách đọc toàn tài liệu, trao đổi nhỏ hoặc yêu cầu của bên nhận có thể khiến định dạng khác phù hợp. Đánh giá đúng tải và chi phí toàn vòng đời.

### “Đổi định dạng không làm thay đổi dữ liệu”

Parser, kiểu suy luận, precision, timezone và null có thể thay đổi giá trị. Cần fixture và đối chiếu theo khóa/thuộc tính.

## 15. Bài tập tự kiểm tra

### Bài 1: Chọn theo hai ranh giới

Một đối tác chỉ nhận bảng phẳng bằng công cụ đọc CSV. Nội bộ cần phân tích nhiều năm dữ liệu, thường chỉ đọc một số cột và lọc ngày.

Có cần ép cả hai dùng cùng định dạng không? Hãy nêu hợp đồng cho đầu ra đối tác và những năng lực cần kiểm chứng cho lớp lưu trữ phân tích.

### Bài 2: Mất số 0 đầu

CSV có SKU `00123`. Sau suy luận schema, engine lưu 123; tổng tiền vẫn đúng 150000.

Phép kiểm tra tổng có phát hiện không? Cần khai báo kiểu và fixture nào? Vì sao thêm số 0 lại theo độ dài đoán không phải cách sửa tổng quát?

### Bài 3: JSON null và lỗi parse

Một tài liệu có region null hợp lệ; tài liệu khác có cú pháp hỏng. Parser cấu hình trả NULL khi không đọc được payload.

Vì sao không nên gộp hai trạng thái? Cần giữ những chỉ báo, khóa và số đo nào trước khi công bố đầu ra?

### Bài 4: Avro schema nằm ở đâu?

Một consumer nhận bytes của thông điệp được gọi là Avro nhưng không có container metadata, schema ID hay cấu hình writer schema.

Vì sao chỉ có tên Avro chưa đủ? Cần chốt giao thức đóng gói/schema retrieval và các ca tương thích nào?

### Bài 5: Định dạng cột và giao dịch

Hai writer cùng cập nhật một thư mục Parquet bằng cách tự xóa/ghi tệp. Nhóm kết luận an toàn vì Parquet lưu kiểu và footer.

Những năng lực bảng nào còn thiếu? Reader, snapshot và nhiều writer cần một giao thức hoặc cơ chế phối hợp nào trước khi coi đây là bảng cập nhật đáng tin cậy?

### Bài 6: Benchmark quá hẹp

Một thử nghiệm dùng một tệp nhỏ, đọc toàn bộ dữ liệu một lần và thấy CSV nhanh hơn Parquet. Nhóm muốn suy ra CSV tốt hơn cho dashboard lịch sử nhiều năm chỉ đọc 5/200 cột.

Kết luận vượt bằng chứng ở đâu? Hãy đề xuất bộ thử về tính đúng, layout, bộ lọc, cache, đồng thời và chi phí phù hợp hơn.

## 16. Gợi ý tự đối chiếu

**Bài 1:** Không cần cùng định dạng. CSV đầu ra cần encoding, delimiter/quote, header, kiểu/đơn vị, null và quy tắc thời gian rõ. Lớp phân tích có thể thử Parquet/ORC hoặc lựa chọn phù hợp hệ sinh thái, với column pruning, bộ lọc, schema, logical type và quản lý bảng được kiểm chứng. Chuyển đổi phải giữ cùng hợp đồng dữ liệu và quyền.

**Bài 2:** Tổng không phát hiện mất mã. Khai báo SKU là string và kiểm tra chính xác `00123`, cùng mã có chữ, độ dài khác hoặc số 0 đầu. Không tự pad theo độ dài đoán vì các mã khác nhau có thể bị gộp hoặc đổi ngoài hợp đồng. Khi đã mất thông tin, cần nguồn có thẩm quyền để sửa.

**Bài 3:** Null thuộc tính hợp lệ khác với cả tài liệu không phân tích được. Giữ trạng thái parse/schema, nguồn/lần nhận và đủ định danh xử lý lại trong phạm vi cho phép. Đếm tài liệu nhận, parse thành công, bị lỗi và đầu ra được chấp nhận; không dùng NULL chung để biến lỗi thành dữ liệu thiếu hợp lệ.

**Bài 4:** Reader cần biết writer schema và cách giải mã bytes. Chốt đó là container hay encoding thông điệp với envelope/schema ID/cấu hình nào, cách truy cập schema và phản ứng khi không có. Thử reader mới với dữ liệu cũ, reader cũ với writer mới nếu còn cần, cùng logical type, default và các thay đổi thực sự áp dụng.

**Bài 5:** Footer/schema không tạo atomic commit của tập tệp, snapshot, xử lý xung đột, update/delete hoặc quyền xuyên đường truy cập. Cần giao thức bảng/catalog/engine tương thích hoặc cơ chế tập tệp hữu hạn có công bố và điều phối đủ bảo đảm cho phạm vi. Không tự xóa tệp khi reader/lịch sử còn dùng.

**Bài 6:** Đã đo một tải nhỏ đọc toàn bộ, chưa đại diện dữ liệu lớn và đọc ít cột. Giữ cùng fixture đúng kiểu/giá trị, thử dữ liệu và truy vấn đại diện, cấu hình file size/row group/stripe/codec, filter/layout, cache lạnh/ấm, tải đồng thời và tỷ lệ lỗi. Đo byte/request/CPU/bộ nhớ/thời gian cùng chi phí chuyển đổi/bảo trì, không chỉ một lần elapsed time.

## 17. Ghi nhớ

CSV và JSON thuận tiện ở những ranh giới văn bản và trao đổi phù hợp; Avro cung cấp tuần tự hóa bản ghi có schema; Parquet và ORC tổ chức theo cột để phục vụ nhiều tải phân tích. Không có một định dạng thắng cho mọi bước của nền tảng.

Chọn theo kiểu truy cập, schema, khả năng engine và vòng đời. Giữ khóa, null, tiền và thời gian qua mỗi lần chuyển; kiểm chứng bằng fixture và tải đại diện; bổ sung giao thức bảng, công bố, quyền và DataOps để các tệp trở thành dữ liệu có thể vận hành trong warehouse hoặc lakehouse.