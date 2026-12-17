# Phân tích consistency, thao tác liệt kê và chi phí truy cập đối tượng

Một tác vụ đã ghi đủ các tệp không có nghĩa người đọc tự biết tập tệp nào tạo thành một phiên bản hoàn chỉnh. Một lần `LIST` trả về các khóa mới cũng không chứng minh dữ liệu đã qua kiểm tra. Ngược lại, một lần đọc không thấy đối tượng có thể liên quan đến thời điểm ghi, quyền, cache hoặc việc dùng sai khóa, tùy bảo đảm của dịch vụ.

Khi thiết kế data lake hoặc lakehouse, cần phân biệt ba vấn đề: tính nhất quán của thao tác đối tượng, khả năng xác định một tập dữ liệu đã công bố và chi phí của đường truy cập. Hiểu cả ba giúp pipeline theo lô hoặc liên tục hoạt động đúng khi chạy song song, retry, cập nhật và xử lý nhiều tệp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Đọc một bảo đảm consistency theo thao tác, phạm vi và thời điểm cụ thể.
- Phân biệt tính nguyên tử của một đối tượng với giao dịch trên nhiều đối tượng.
- Giải thích vì sao `LIST` không mặc định là manifest hay snapshot của một lô dữ liệu.
- Thiết kế cách đọc theo phiên bản, công bố manifest và kiểm soát nhiều writer.
- Ước lượng chi phí request, dung lượng và truyền dữ liệu bằng đơn vị rõ ràng.
- Kiểm chứng reader/writer, phân trang, retry, cache và dọn dữ liệu trong pipeline Spark, dbt cùng quy trình DataOps.

## 2. Mô hình thao tác trên object storage

Trong mô hình đơn giản, một đối tượng được nhận diện bởi tài nguyên chứa nó và một khóa. Đường dẫn như:

```text
raw/source=shop_a/date=2026-05-01/part-0001.jsonl
```

thường là một khóa có các prefix giúp tổ chức. Không nên tự gán cho nó toàn bộ ngữ nghĩa của thư mục trong hệ thống tệp cục bộ.

Các nhóm thao tác thường gặp:

| Thao tác khái niệm | Mục đích | Điều cần khảo sát |
|---|---|---|
| PUT/upload | Ghi một đối tượng | Khi nào hoàn tất, điều kiện ghi đè, multipart nếu dùng |
| GET | Đọc nội dung | Phiên bản, cache, range read, phản ứng khi thiếu hoặc bị chặn |
| HEAD/metadata read | Đọc metadata đối tượng | Có tính phí riêng không, cùng bảo đảm với GET không |
| LIST | Liệt kê khóa/metadata trong phạm vi | Consistency, phân trang, bộ lọc, giới hạn, có snapshot hay không |
| DELETE | Yêu cầu xóa theo cơ chế dịch vụ | Phiên bản, retention, lịch sử, cache và quyền |
| COPY/move | Sao chép hoặc hiện thực di chuyển | Có phải nhiều thao tác, nguyên tử ở phạm vi nào |
| Conditional write | Chỉ ghi nếu điều kiện trên trạng thái hiện tại đúng | Điều kiện nào được hỗ trợ và phản ứng khi xung đột |

Đây là tên khái niệm. API, đơn vị tính phí và bảo đảm chính xác phụ thuộc dịch vụ, loại tài nguyên, giao diện và cấu hình đang dùng.

Không có quy tắc rằng mọi object storage đều eventual consistent. Có dịch vụ cung cấp strong consistency cho nhiều thao tác. Cũng không được suy từ một lời mô tả chung rằng mọi API, replica, cache và thao tác nhiều đối tượng đều có cùng bảo đảm.

## 3. Đọc consistency theo một lịch thao tác cụ thể

### 3.1. Read-after-write đang nói về điều gì?

Xét lịch:

```text
t0: writer bắt đầu ghi key K
 t1: writer nhận xác nhận ghi thành công
  t2: reader bắt đầu GET K
```

Nếu dịch vụ bảo đảm strong read-after-write cho kiểu ghi và đường đọc này, một lần đọc bắt đầu sau xác nhận thành công phải phản ánh trạng thái đã ghi theo bảo đảm đó, trừ các thay đổi xảy ra sau hoặc điều kiện khác trong hợp đồng.

Điều quan trọng là xác định thao tác hoàn tất ở t1 là gì. Hoàn tất gửi một phần upload không tự là hoàn tất công bố đối tượng. Xác nhận của thư viện hoặc một lớp gateway cũng cần được hiểu so với xác nhận của dịch vụ lưu trữ thực sự.

Nếu GET bắt đầu khi PUT còn đang chạy, đó là lịch chồng lấn. Không thể dùng cùng kỳ vọng như lịch ghi đã hoàn tất trước lúc đọc; cần biết dịch vụ định nghĩa kết quả hợp lệ thế nào trong tình huống đồng thời.

### 3.2. Những loại thay đổi có thể có bảo đảm riêng

Một đặc tả nên được đọc theo từng trường hợp:

- Tạo khóa mới rồi đọc.
- Ghi đè khóa đã có rồi đọc.
- Xóa rồi đọc hoặc liệt kê.
- Liệt kê prefix sau tạo/ghi đè/xóa.
- Đọc một phiên bản cụ thể so với đọc trạng thái hiện tại.
- Đọc qua endpoint, vùng sao chép hoặc cache khác.
- Đọc metadata so với đọc nội dung.

Không dùng kết quả thử tạo một khóa mới để kết luận đã kiểm chứng overwrite, delete hoặc đọc qua replica khác.

### 3.3. Eventual consistency không tạo ra một hạn trễ tùy ý

Nếu một đường truy cập chỉ có bảo đảm hội tụ về sau, không được tự coi “đợi hai giây là chắc chắn thấy”. Muốn có một giới hạn thực tế cần căn cứ từ hợp đồng hoặc phép đo, và vẫn phải thiết kế timeout, retry và trạng thái chưa sẵn sàng phù hợp.

Ngược lại, retry không nên được dùng để che mọi lỗi `not found`. Khóa sai sẽ không tự đúng sau một thời gian. Lỗi quyền hoặc đường dẫn cũng cần được phân loại thay vì thử mãi.

### 3.4. Consistency khác độ bền và tính sẵn sàng

| Thuộc tính | Câu hỏi |
|---|---|
| Consistency | Các lần đọc quan sát những lần ghi như thế nào? |
| Độ bền | Dữ liệu đã được chấp nhận có được giữ theo mức bảo vệ nào? |
| Tính sẵn sàng | Có thể thực hiện thao tác khi cần với tỷ lệ thành công nào? |
| Độ trễ | Thao tác hoàn tất nhanh đến đâu? |
| Tính đầy đủ dữ liệu | Tập dữ kiện nghiệp vụ kỳ vọng đã có đủ chưa? |

Một lần GET rất nhanh và nhất quán vẫn có thể đọc một bảng nghiệp vụ thiếu giao dịch vì pipeline chưa tiếp nhận đủ. Không dùng thuộc tính storage để thay cho chất lượng đầu ra.

## 4. Nguyên tử một đối tượng không phải giao dịch của một bộ tệp

Giả sử một lô gồm ba tệp A, B và C. Dù từng lần PUT có bảo đảm tốt, vẫn có khoảng thời gian A đã có, B đang ghi và C chưa được tạo.

```text
Writer: PUT A hoàn tất → PUT B hoàn tất → PUT C hoàn tất
Reader:                  LIST và bắt đầu đọc
```

Nếu reader đọc mọi tệp đang thấy, nó có thể nhận A hoặc A/B tùy lịch thao tác. Không cần một lỗi consistency nào để xảy ra tình trạng này: reader đang quan sát một lô chưa hoàn tất.

Cần một cơ chế xác định rằng toàn bộ lô đã đủ điều kiện, như manifest được công bố sau kiểm tra hoặc giao thức commit bảng được hỗ trợ.

### 4.1. Ghi mạnh nhất quán không làm nhiều writer hết xung đột

Hai writer có thể cùng đọc con trỏ phiên bản V10, tự xây V11a/V11b rồi lần lượt ghi con trỏ mới. Nếu không có kiểm soát, lần ghi sau có thể che kết quả của lần ghi trước theo hành vi dịch vụ.

Strong consistency giúp quan sát trạng thái theo bảo đảm; nó không tự hiểu rằng chỉ một writer được phép công bố hoặc rằng hai thay đổi phải được hợp nhất.

Có thể cần:

- Một writer có thẩm quyền cho phạm vi.
- Điều phối không cho chạy chồng phần cần ghi.
- Conditional write dựa trên revision/generation/token mà dịch vụ hỗ trợ.
- Giao thức bảng hoặc dịch vụ metadata điều phối commit.

Token đối chiếu phải có ngữ nghĩa phù hợp. Không mặc định ETag là số phiên bản, thứ tự thời gian hoặc checksum nội dung có thể so xuyên mọi kiểu upload. Dùng nó theo bảo đảm API cụ thể; nếu có generation/version token chuyên dụng, cần hiểu đúng vai trò của nó.

### 4.2. Không tự xóa dữ liệu writer thua xung đột vừa tạo

Một lần commit bị từ chối có thể để lại tệp không được tham chiếu. Cần có quy trình nhận diện và dọn phù hợp, biết reader hoặc lần retry nào còn có thể sử dụng chúng.

Xóa theo suy đoán “không thấy trong con trỏ hiện tại nên chắc là rác” có thể phá snapshot cũ hoặc một tác vụ đang chuẩn bị. Quản lý tệp thừa cần dựa trên metadata và thời hạn an toàn của thiết kế.

## 5. LIST thực sự chứng minh điều gì?

### 5.1. Danh sách khóa không phải danh sách giao dịch kỳ vọng

`LIST` có thể cho biết các khóa tồn tại trong phạm vi theo bảo đảm dịch vụ. Nó không tự biết:

- Nguồn phải gửi bao nhiêu tệp.
- Những tệp nào cùng một lần chạy.
- Schema và code đã tạo chúng.
- Tệp có qua kiểm tra hay chưa.
- Có bản ghi trùng, thiếu hoặc sai bên trong không.
- Một tệp cũ đã được thay thế về mặt nghiệp vụ hay chưa.

Muốn biết lô đủ, cần đối chiếu manifest nguồn, vị trí nguồn hoặc một cơ chế phạm vi khác. Đếm được mười tệp không chứng minh đã nhận đúng mười tệp cần thiết.

### 5.2. Prefix chỉ có ý nghĩa đúng với quy tắc tên khóa

Liệt kê `date=2026-05-01/` không tìm được sự kiện ngày 01/05 nếu raw được tổ chức theo ngày nhận và sự kiện đó đến ngày 03/05.

Cũng cần tránh prefix không đúng ranh giới, chẳng hạn tìm `batch=1` trong một quy tắc tên có cả `batch=10`. Dùng quy ước rõ và delimiter khi API hỗ trợ, thay vì suy ra bằng những chuỗi gần giống.

Một số API trình bày “thư mục con” bằng common prefix; đó chưa chắc là một đối tượng chứa dữ liệu có thể GET. Cần phân biệt khóa thật với thành phần phân nhóm mà giao diện hiển thị.

### 5.3. Phân trang không mặc định tạo snapshot của cả danh sách

Một lần liệt kê lớn thường cần nhiều request:

```text
LIST trang 1 → continuation token → LIST trang 2 → ...
```

Ngay cả khi mỗi request có strong consistency, nếu writer tiếp tục tạo/xóa khóa trong lúc phân trang, toàn bộ quá trình chưa chắc đại diện một snapshot tại cùng thời điểm, trừ khi API có bảo đảm đó.

Cần xác minh:

- Token có gắn với snapshot hay chỉ là vị trí tiếp tục?
- Thứ tự trả về có được bảo đảm không?
- Chèn/xóa trong khi phân trang có thể ảnh hưởng phạm vi tiếp theo thế nào?
- Có phải lặp lại request khi nhận trang chưa đầy không?
- Token hết hạn hoặc phạm vi thay đổi phải xử lý thế nào?

Không tự suy tính snapshot từ việc danh sách trông có thứ tự. Không dừng sớm chỉ vì một trang có ít khóa nếu API yêu cầu dựa vào trạng thái tiếp tục riêng.

### 5.4. LIST phù hợp ở đâu?

LIST hữu ích cho khám phá ban đầu, kiểm kê, phát hiện tệp dư hoặc công việc vận hành có kiểm soát. Với consumer cần đọc chính xác một phiên bản, manifest/catalog hoặc metadata bảng thường tạo hợp đồng rõ hơn việc quét mọi khóa đang tồn tại.

Không cần loại bỏ mọi LIST khỏi kiến trúc. Cần biết nơi nào dùng để khám phá, nơi nào dùng như bằng chứng nghiệp vụ và cái gì được phép thay đổi trong thời gian liệt kê.

## 6. Đọc theo manifest hoặc snapshot

Một thiết kế theo phiên bản có thể là:

```text
prepared/product=cash_daily/version=V001/data/part-0001.parquet
prepared/product=cash_daily/version=V001/data/part-0002.parquet
prepared/product=cash_daily/version=V001/manifest.json
```

Manifest minh họa:

```json
{
  "product": "cash_daily",
  "version": "V001",
  "business_scope": ["2026-05-01", "2026-05-02"],
  "schema_version": 1,
  "code_version": "example-revision-1",
  "objects": [
    {"key": "data/part-0001.parquet", "row_count": 2},
    {"key": "data/part-0002.parquet", "row_count": 2}
  ],
  "validation_status": "PASS"
}
```

Đây là cấu trúc học tập, không phải một giao thức chuẩn. Cần quy định cách giải quyết khóa tương đối, định danh đối tượng/phiên bản khi có overwrite, quyền và điều kiện chấp nhận manifest.

### 6.1. Trình tự công bố

1. Ghi dữ liệu vào một phiên bản chưa được consumer sử dụng.
2. Xác nhận các thao tác ghi hoàn tất theo cơ chế dịch vụ.
3. Kiểm tra schema, tập khóa, giá trị và phạm vi nguồn cần thiết.
4. Tạo manifest hoặc commit phù hợp với tập đối tượng đã kiểm tra.
5. Công bố tham chiếu đến phiên bản bằng một cơ chế có kiểm soát đồng thời.
6. Reader lấy tham chiếu đã công bố rồi đọc đúng tập đối tượng đó.

Nếu đọc qua một đường có bảo đảm khác với đường ghi, phải kiểm chứng sự phối hợp đó. Không coi tên trạng thái `PASS` tự là bằng chứng nếu bất kỳ writer nào cũng sửa được manifest sau công bố.

### 6.2. Hạn chế overwrite các khóa của phiên bản đã công bố

Dùng các khóa dữ liệu bất biến theo phiên bản giúp giảm việc reader nhận một tập nội dung thay đổi dưới cùng danh sách khóa. Nếu vẫn cho overwrite, cần version ID/generation hoặc cơ chế đảm bảo reader gắn đúng nội dung đã được kiểm tra.

Một manifest có tên tệp không đủ nếu nội dung từng tệp có thể bị thay tùy ý sau công bố. Quyền ghi và chính sách vòng đời là một phần hợp đồng phiên bản.

### 6.3. Giao thức bảng lakehouse có thể hiện thực nhiều việc trên

Một bảng lakehouse được quản lý có cơ chế metadata/commit/snapshot riêng. Reader nên dùng API/engine tương thích để hiểu tập tệp thuộc phiên bản bảng.

Không tự thêm một marker cạnh các tệp rồi bỏ qua giao thức bảng đang được dùng. Cũng không sửa hoặc xóa tệp bằng thao tác đối tượng trực tiếp nếu điều đó làm metadata bảng mất hiệu lực.

Cần phân biệt snapshot nhất quán của một bảng với công bố cả sản phẩm gồm nhiều bảng, báo cáo và cache. Những bước phía sau vẫn cần điều kiện sẵn sàng riêng.

## 7. Cache, replica và kết quả đọc khó giải thích

Một đường đọc có thể đi qua thư viện, gateway, cache của engine, cache kết quả hoặc bản sao. Kỳ vọng consistency cần xét đúng đường đó.

Ví dụ storage gốc đã có phiên bản mới, nhưng dashboard vẫn hiển thị kết quả truy vấn được cache. Đây không tự là lỗi read-after-write của storage. Ngược lại, chỉ xóa cache dashboard cũng không sửa được một tệp thật sự chưa được ghi.

Khi điều tra, ghi:

```text
Khóa/tên bảng, version ID hoặc snapshot nếu có
Writer và thời điểm xác nhận ghi
Reader, endpoint và thời điểm bắt đầu đọc
Kết quả/metadata quan sát được
Danh tính và quyền
Các lớp cache hoặc replica liên quan
Request ID và mã lỗi thích hợp
```

Không ghi thông tin truy cập hoặc payload hạn chế vào log chung.

Một mã lỗi hoặc trạng thái không đủ để suy nguyên nhân trên mọi dịch vụ. Có hệ thống cố ý hạn chế việc tiết lộ đối tượng có tồn tại cho người không có quyền. Cần hiểu phản ứng API và kiểm tra bằng danh tính được phép, tránh diễn giải mọi lỗi đọc như dữ liệu chưa hội tụ.

## 8. Chi phí truy cập: đếm hành vi trước khi nhân đơn giá

### 8.1. Các khoản có thể áp dụng

| Thành phần | Ví dụ yếu tố tạo chi phí |
|---|---|
| Dung lượng | Dữ liệu hiện tại, lịch sử phiên bản, snapshot, bản sao, tệp thừa |
| Ghi | Số PUT/upload/copy và các thao tác có cấu trúc tính phí tương ứng |
| Đọc | GET, metadata read, range request và retry tùy dịch vụ |
| Liệt kê | Số trang/request LIST, tần suất khám phá |
| Truy xuất theo lớp lưu | Phí lấy dữ liệu, thời gian chờ hoặc yêu cầu tối thiểu nếu áp dụng |
| Truyền dữ liệu | Tuyến giữa vùng, mạng hoặc hệ thống theo mô hình phí thực tế |
| Tính toán | Parse, join, shuffle, quét, compaction, cache và công bố |
| Metadata/dịch vụ nền | Catalog, điều phối, quản lý bảng và giám sát nếu có tính phí |

Không phải mọi khoản đều được tính riêng. Một phần có thể đã nằm trong đơn giá gộp; phải xác nhận để tránh cộng hai lần.

Không dùng số tệp làm số GET trong mọi engine. Một tệp có thể cần nhiều request range, metadata, mở lại hoặc retry. Ngược lại, cache có thể tránh một số lần đọc từ object storage. Số đo request thực tế cần được đối chiếu với cách engine truy cập.

### 8.2. Công thức khái niệm

```text
Chi phí request loại X
    = số request được tính phí loại X / đơn vị request báo giá
      × đơn giá loại X
```

Ví dụ đơn giá trên 1000 request thì phải chia số request cho 1000, không nhân trực tiếp số request với đơn giá. Các mức làm tròn, phân tầng hoặc hạn mức, nếu có, phải được đưa vào mô hình thực tế.

Với dung lượng trung bình:

```text
Chi phí dung lượng trong kỳ
    = dung lượng trung bình được tính phí trong kỳ
      × đơn giá theo đơn vị/thời gian tương ứng
```

Nêu rõ GB/TB theo hệ thập phân hay GiB/TiB theo hệ nhị phân nếu cần so sánh. Không trộn byte đầu vào chưa nén với byte lưu được tính phí rồi coi là cùng đại lượng.

### 8.3. Metadata cũng có thể tạo nhiều request

Một engine có thể phải đọc footer, lấy metadata hoặc kiểm tra tồn tại trước khi xử lý. Chạy `HEAD` cho mọi object ở mỗi lần đọc có thể làm tăng request ngay cả khi dữ liệu ít.

Manifest giảm một số nhu cầu khám phá, nhưng không tự loại mọi request metadata mà engine thực sự cần. Khi đánh giá tối ưu, xem log/metrics theo loại request thay vì suy toàn bộ từ số dòng code.

## 9. Ví dụ tính phí với dữ kiện minh họa

Các số sau chỉ phục vụ học tập, không phải bảng giá của nhà cung cấp. Giả sử tháng có **30 ngày**, không có mức làm tròn hay bậc giá. Chỉ tính các request đã nêu; chưa tính dung lượng, truyền dữ liệu, compute hoặc dịch vụ nền.

### 9.1. Phương án đọc bằng LIST mỗi ngày

Mỗi ngày:

- Writer tạo **120000 object dữ liệu**.
- Có **4 consumer**, mỗi consumer đọc toàn bộ tập ngày đó một lần.
- Một trang LIST trả đúng **1000 khóa dữ liệu** trong phạm vi đã cố định; mọi consumer đọc hết 120 trang.
- Mỗi object dữ liệu được đọc bằng đúng **1 GET** cho một consumer trong mô hình đơn giản này.
- Không có HEAD, range request, retry hoặc cache trong bài toán tính.

Đơn giá giả định:

```text
PUT: 0,005 đơn vị tiền / 1000 request
GET: 0,001 đơn vị tiền / 1000 request
LIST: 0,005 đơn vị tiền / 1000 request
```

| Request | Số trong 30 ngày | Chi phí giả định |
|---|---:|---:|
| PUT dữ liệu | 120000 × 30 = 3600000 | 18 |
| GET dữ liệu | 120000 × 4 × 30 = 14400000 | 14,4 |
| LIST | 120 × 4 × 30 = 14400 | 0,072 |
| Tổng ba khoản | Không cộng số request thành một đơn giá chung | 32,472 |

Số object rất lớn không làm riêng LIST trở thành khoản lớn nhất trong mô hình này. Cần tính từng loại trước khi khẳng định tối ưu nào tiết kiệm nhiều nhất.

### 9.2. Phương án dùng một manifest ngày

Giả sử writer tạo thêm một manifest mỗi ngày. Consumer được cung cấp khóa manifest đã công bố bằng cơ chế ngoài phạm vi tính request của bài; mỗi consumer GET đúng manifest đó một lần. Không cần LIST cho đường đọc này. Giữ nguyên số PUT/GET của dữ liệu.

```text
PUT manifest: 30 request → 30 / 1000 × 0,005 = 0,00015
GET manifest: 4 × 30 = 120 request → 0,00012
LIST: 0 trong đường đọc đã mô tả
Tổng request được tính: 18 + 14,4 + 0,00015 + 0,00012
                     = 32,40027 đơn vị tiền
```

Chênh lệch là `32,472 - 32,40027 = 0,07173` đơn vị tiền cho phần request trong bài. Manifest còn tạo lợi ích xác định chính xác tập dữ liệu, nhưng không làm 14,4 triệu GET dữ liệu biến mất.

Nếu cần GET một con trỏ, đọc nhiều manifest hoặc retry, phải bổ sung đúng số request đó. Không gọi kết quả trên là tổng chi phí nền tảng.

### 9.3. Gộp tệp cần tính cả đường xây và đường đọc

Gộp object nhỏ có thể giảm số lần mở tệp và request của consumer, đồng thời cải thiện thời gian lập kế hoạch. Nhưng compaction cần đọc đầu vào, ghi đầu ra, dùng compute và giữ dữ liệu chuyển tiếp theo chính sách.

Nếu engine dùng range request, tệp lớn hơn chưa chắc chỉ cần một GET. Nếu consumer chỉ cần một phần nhỏ dữ liệu, tổ chức tệp quá lớn hoặc không phù hợp có thể tăng byte đọc.

Vì vậy, không lấy mức giảm số tệp làm mức giảm hóa đơn toàn hệ thống. Cần đo request, byte, compute, độ trễ và lịch sử lưu trước/sau.

## 10. Tình huống công bố: ba object và một phiên bản dữ liệu

Tình huống sau độc lập với bài tính phí. Nguồn công bố một manifest cho lô B1, gồm A/B/C. Mỗi object chứa các sự kiện theo hợp đồng; các khóa sự kiện đã được kiểm tra sau tiếp nhận.

| Object | Số sự kiện hợp lệ | Số tiền, VND |
|---|---:|---:|
| A | 2 | 300000 |
| B | 1 | 150000 |
| C | 1 | 50000 |
| Tổng | 4 | 500000 |

Giả sử đường ghi/đọc trực tiếp được xác nhận strong read-after-write và LIST cho các thao tác đang dùng. Điều đó vẫn không công bố B1 thay writer.

### 10.1. Lịch xử lý

```text
09:00:00 A ghi hoàn tất
09:00:10 B ghi hoàn tất
09:00:15 reader R1 LIST prefix
09:00:20 C ghi hoàn tất
09:00:25 kiểm tra đủ A/B/C và tổng 500000 hoàn tất
09:00:30 manifest phiên bản V1 được ghi hoàn tất
09:00:35 V1 được công bố cho consumer
```

R1 có thể thấy A/B lúc 09:00:15 vì C chưa được ghi. Đọc 450000 từ A/B không chứng minh storage vi phạm consistency; R1 đã dùng sai ranh giới hoàn tất của sản phẩm.

Reader theo hợp đồng bắt đầu từ V1 đã công bố và chỉ dùng tập A/B/C được chỉ định. Nó vẫn phải xử lý lỗi mạng/quyền theo chính sách; không đổi sang “đọc được bao nhiêu thì tính bấy nhiêu” mà tiếp tục gắn nhãn đầy đủ.

### 10.2. Khi sửa dữ liệu

Nếu cần sửa một object sau công bố, có thể tạo phiên bản dữ liệu V2 với các khóa hoặc version ID được quản lý, kiểm tra rồi chuyển tham chiếu. Giữ V1 theo thời hạn cần thiết để giải thích hoặc phục hồi.

Không ghi đè A của V1 nhưng giữ manifest/phiên bản tên V1 như cũ rồi mong mọi consumer nhìn cùng dữ liệu. Consumer đã cache, đang đọc hoặc cần tái hiện V1 có thể có những quan sát khác nhau vì nội dung dưới tên phiên bản không còn ổn định.

### 10.3. Khi một lần công bố cũ hoàn tất muộn

Writer W1 xây từ phạm vi cũ, W2 xây từ phạm vi mới. Nếu W1 hoàn tất sau W2, không mặc định nó được chuyển con trỏ chỉ vì là thao tác cuối.

Cần quy tắc phiên bản sản phẩm, thứ tự nguồn hoặc quyền công bố phù hợp. Một phép ghi có điều kiện chỉ bảo vệ điều kiện kỹ thuật mà nó kiểm tra; ứng dụng vẫn phải xác định thế nào là phiên bản được phép thay thế.

## 11. Thiết kế retry và phân loại lỗi

| Tình huống | Câu hỏi trước khi retry |
|---|---|
| Timeout khi PUT | Dịch vụ đã nhận ghi chưa; đọc/metadata theo khóa/version có giúp xác minh; retry ghi cùng khóa có an toàn không? |
| GET báo không có | Khóa đúng chưa, writer đã hoàn tất chưa, quyền và đường đọc có đúng không? |
| Lỗi giới hạn tốc độ hoặc tạm thời | Chính sách retry/backoff, mức đồng thời và deadline là gì? |
| Conditional write thất bại | Có writer khác commit không; cần đọc lại trạng thái và tính lại thay vì ghi đè không? |
| Upload nhiều phần chưa hoàn tất | Phần nào đã tồn tại, có tiếp tục được không, vòng đời phần thừa ra sao? |
| LIST bị ngắt ở giữa | Có token tiếp tục hợp lệ không, tập khóa đang thay đổi không, cần bắt đầu lại theo phạm vi nào? |

Retry có giới hạn, backoff và độ lệch thời gian phù hợp có thể giảm áp lực khi lỗi tạm thời. Không retry mù quáng lỗi quyền, sai schema hoặc xung đột nghiệp vụ.

Retry cũng có thể được tính phí và làm tăng số request. Theo dõi số lần thử, lý do và kết quả cuối, đồng thời tránh để log chứa bí mật trong URL hoặc header.

Tính lặp an toàn phải được xác định ở mức cần thiết. Ghi lại cùng object có thể không làm đổi nội dung nhưng vẫn tạo phiên bản lưu trữ hoặc request tính phí; append lại cùng sự kiện vào bảng lại có thể làm đổi chỉ tiêu. Hai điều này không đồng nghĩa.

## 12. Phối hợp với Spark, dbt và lakehouse

### 12.1. Spark: hiệu năng và correctness cùng phụ thuộc cách đọc/ghi

Một tác vụ Spark có thể tạo nhiều tệp, chạy lại task hoặc có các lần thử ghi. Cần dùng connector và cơ chế commit phù hợp với storage/giao thức bảng thực tế.

Không mặc định thao tác vốn thiết kế cho hệ thống tệp cục bộ có cùng bảo đảm trên object storage. Cũng không tự thay cơ chế commit chỉ vì một phép LIST thấy tất cả tệp trong một lần thử thuận lợi.

Theo dõi số tệp, số request, thời gian liệt kê/lập kế hoạch, byte đọc, retry và tệp tạm. Cấu hình số partition ghi cần dựa trên dữ liệu và tải; tăng số task quá nhiều có thể tạo tệp nhỏ và tăng chi phí truy cập.

### 12.2. dbt: bảng nguồn phải có trạng thái đủ điều kiện

Trong nền tảng được hỗ trợ, dbt tổ chức mô hình, phụ thuộc và kiểm tra trên engine đích. Nếu engine đọc một external table trỏ vào prefix đang ghi, việc mô hình SQL chạy thành công không chứng minh tập đầu vào hoàn chỉnh.

Cần định nghĩa nguồn theo snapshot/manifest hoặc trạng thái công bố phù hợp. Mô hình tăng dần cần xét dữ liệu muộn và phạm vi bị thay thế, không chỉ những object vừa có ngày tạo mới.

Tính năng và câu lệnh phụ thuộc adapter/engine; kiểm tra thật sự engine dùng metadata nào để xác định tập tệp và cache metadata được làm mới ra sao.

### 12.3. Lakehouse: dùng metadata bảng thay vì suy từ file listing

Trong bảng được quản lý, tập tệp đang tồn tại có thể gồm tệp của snapshot cũ, lần ghi lỗi hoặc tệp chưa được commit. Reader cần giao thức bảng để biết tệp nào thuộc snapshot được chọn.

Không cộng mọi tệp trong prefix rồi so với kết quả truy vấn bảng và kết luận engine mất dữ liệu. Hai cách đọc có thể đang dùng hai phạm vi khác nhau về thiết kế.

Nhiều engine cần tương thích phiên bản giao thức và các tính năng đã bật. Khả năng đọc tệp dạng cột không tự chứng minh hiểu commit, xóa, lịch sử hay quyền của bảng.

### 12.4. DataOps: ghi bảo đảm và bằng chứng theo phiên bản

Lưu hồ sơ storage/connector/engine, cấu hình consistency liên quan, chính sách retry, commit, vòng đời và công bố. Khi nâng phiên bản hoặc đổi đường đọc, kiểm chứng những ranh giới bị ảnh hưởng.

Lineage nên nối sản phẩm dữ liệu với phạm vi nguồn, snapshot/manifest, code và các đối tượng liên quan theo cấp độ cần thiết. Metadata tốt giúp điều tra mà không cần LIST toàn lake trong mỗi sự cố.

## 13. Các phép thử cần có trước khi vận hành

| Phép thử trong môi trường được kiểm soát | Điều cần quan sát |
|---|---|
| Tạo rồi GET/LIST sau xác nhận hoàn tất | Hành vi đúng với bảo đảm của đường truy cập đã chọn |
| Overwrite/delete và đọc qua các đường liên quan | Phiên bản, cache, replica và metadata quan sát được |
| Dừng writer sau một phần lô | Consumer không công bố phần lô như kết quả đầy đủ |
| LIST nhiều trang khi có thay đổi đồng thời | Hành vi API được ghi rõ; không suy snapshot khi không có bảo đảm |
| Hai writer cùng công bố | Xung đột được phát hiện/phối hợp, không mất commit âm thầm |
| Timeout rồi retry PUT/commit | Không nhân hiệu ứng nghiệp vụ; nhận diện phần đã ghi |
| Reader giữ phiên bản cũ | Dọn dữ liệu không phá các phiên bản còn được giữ hợp lệ |
| Dữ liệu muộn vào prefix ngày nhận khác | Không bỏ sự kiện vì nhầm ngày nhận với ngày nghiệp vụ |
| Đổi quyền | Reader chỉ dùng đường được phép, không vượt bằng GET trực tiếp |
| Tải thực tế | Đo request/byte/độ trễ/compute, không suy chỉ từ số object |

Các phép thử hữu hạn không thay thế hợp đồng dịch vụ. Chúng xác nhận tích hợp và có thể phát hiện giả định sai trong cấu hình đã thử. Không tuyên bố đã chứng minh một giới hạn tuyệt đối chỉ vì không quan sát lỗi trong vài lần chạy.

Bộ thử nên có trạng thái đầu vào xác định và tài nguyên tách biệt, tránh xóa hoặc gây xung đột trên dữ liệu phục vụ thật chỉ để kiểm tra một giả thuyết.

## 14. Bài tập tự kiểm tra

### Bài 1: Strong consistency có công bố lô không?

Một lô gồm A/B/C. Reader LIST sau khi A/B đã ghi hoàn tất nhưng trước khi writer bắt đầu ghi C. Đường đọc có strong consistency theo bảo đảm của dịch vụ.

Reader nhận A/B có phải lỗi consistency không? Cần cơ chế nào để reader biết đúng tập đã công bố, và vì sao phải kiểm tra cả nội dung lẫn phạm vi?

### Bài 2: Phân trang và snapshot

Một API LIST trả nhiều trang, mỗi request có bảo đảm nhất quán nhưng tài liệu chưa xác nhận snapshot cho toàn chuỗi. Writer tiếp tục thêm/xóa khóa giữa các trang.

Có thể coi kết quả gộp là ảnh của prefix tại lúc bắt đầu không? Cần xác minh gì về continuation token và cách thiết kế tập đầu vào ổn định?

### Bài 3: Đọc đúng bài tính phí

Dùng dữ kiện 120000 object/ngày, bốn consumer, 30 ngày và các đơn giá giả định của bài.

Có bao nhiêu GET dữ liệu trong tháng? Chuyển sang manifest có làm số GET dữ liệu đó giảm không? Tổng request ở hai phương án lần lượt là bao nhiêu đơn vị tiền, trong phạm vi đã nêu?

### Bài 4: ETag và nhiều writer

Hai writer dùng ETag như token cho một phép ghi có điều kiện, nhưng người thiết kế còn dùng nó làm số phiên bản tăng dần và checksum MD5 của mọi object.

Những giả định nào cần bỏ hoặc kiểm chứng? Vì sao so điều kiện thành công chưa tự quyết định phiên bản nghiệp vụ nào nên được công bố?

### Bài 5: Cache hay storage?

Writer xác nhận một phiên bản mới ở storage, truy vấn trực tiếp theo phiên bản đó trả nội dung mới, nhưng dashboard vẫn trả số cũ từ cache.

Có đủ bằng chứng kết luận storage vi phạm read-after-write không? Cần ghi và kiểm tra những mốc/đường đọc nào để phân biệt các ranh giới?

### Bài 6: Gộp tệp và chi phí

Nhóm giảm số object xuống một phần mười bằng compaction rồi kết luận tổng chi phí nền tảng sẽ giảm 90%.

Nêu các thành phần còn cần đo và những lý do tỷ lệ giảm object không bằng tỷ lệ giảm tổng chi phí. Việc dọn bản gốc cần tôn trọng những metadata và phiên bản nào?

## 15. Gợi ý tự đối chiếu

**Bài 1:** Không có bằng chứng vi phạm: C chưa được ghi nên reader có thể quan sát đúng trạng thái hiện có. Cần manifest/snapshot và quy tắc công bố đủ điều kiện để đọc cả A/B/C của phiên bản. Sự tồn tại của các khóa không chứng minh dữ liệu đã đầy đủ theo nguồn hoặc giá trị đã đúng.

**Bài 2:** Chưa được coi là snapshot nếu API không bảo đảm. Cần hiểu token, thứ tự, xử lý thay đổi và dấu hiệu hết trang. Có thể dùng một phạm vi phiên bản không còn ghi, manifest hoặc metadata bảng để xác định tập đọc. Không suy bảo đảm toàn chuỗi từ consistency của từng request riêng.

**Bài 3:** GET dữ liệu là `120000 × 4 × 30 = 14400000`. Manifest không đổi số đó trong mô hình; nó thay LIST bằng thêm 30 PUT và 120 GET manifest. Hai tổng request tính theo đơn giá tương ứng là 32,472 và 32,40027 đơn vị tiền. Đây chưa gồm storage, compute, truyền dữ liệu hoặc các request ngoài giả định.

**Bài 4:** ETag không tự có nghĩa số thứ tự hoặc MD5 cho mọi dịch vụ/kiểu ghi. Dùng token theo điều kiện API đã xác nhận; cần generation/version riêng khi phù hợp. Conditional write chỉ bảo vệ điều kiện kỹ thuật; vẫn cần quy tắc thẩm quyền, phạm vi đầu vào và thứ tự phiên bản nghiệp vụ để ngăn công bố kết quả cũ sau kết quả mới.

**Bài 5:** Chưa có cơ sở đó; dữ kiện cho thấy đường đọc trực tiếp theo phiên bản đã thấy nội dung mới, còn dashboard có lớp cache riêng. Ghi khóa/snapshot, xác nhận writer, thời điểm đọc, engine/cache, phiên bản công bố và thời gian làm mới. Điều tra từng ranh giới trước khi quy nguyên nhân cho storage.

**Bài 6:** Cần đo GET/HEAD/range/LIST, byte đọc, compute compaction, PUT đầu ra, dữ liệu giữ song song, truyền và tải consumer. Một tệp có thể có nhiều request; tệp lớn hơn cũng có thể khiến đọc dư. Dọn bản gốc phải xét snapshot, manifest, reader, chính sách lịch sử và giao thức bảng; không xóa theo số tệp hoặc tuổi đơn thuần.

## 16. Ghi nhớ

Consistency mô tả cách thao tác quan sát trạng thái đối tượng; nó không tự tạo giao dịch nhiều tệp, một lô đầy đủ hay sản phẩm dữ liệu đã công bố. LIST giúp khám phá khóa theo bảo đảm API, nhưng không mặc định là manifest hoặc snapshot nghiệp vụ.

Hãy dùng phạm vi phiên bản và cơ chế commit/công bố phù hợp, kiểm soát writer/retry/cache, rồi đo request, byte và compute thực tế. Những quyết định đó giúp data lake, lakehouse, Spark, dbt và DataOps giữ được tính đúng cùng khả năng giải thích chi phí truy cập.