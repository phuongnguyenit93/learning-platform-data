# Đối soát số lượng, phiên bản và nội dung giữa hai hệ thống

Khi một ứng dụng lưu dữ liệu nghiệp vụ trong cơ sở dữ liệu và đồng thời đưa dữ liệu sang Elasticsearch để tìm kiếm, hai nơi có thể tạm thời hoặc lâu dài không còn giống nhau. Một sự kiện bị trễ, một lần Bulk thất bại một phần, một thao tác xóa không được chuyển tiếp hoặc một lần triển khai mapping sai đều có thể tạo ra sai lệch. Người dùng thường chỉ nhìn thấy triệu chứng như kết quả tìm kiếm thiếu, dữ liệu cũ hoặc số liệu thống kê không khớp.

Đối soát dữ liệu (reconciliation) là quy trình kiểm tra có hệ thống để xác định hai hệ thống đang khác nhau ở đâu, mức độ ảnh hưởng ra sao và cần sửa những bản ghi nào. Với mô hình cơ sở dữ liệu là nguồn dữ liệu chuẩn (source of truth) và Elasticsearch là bản chiếu phục vụ truy vấn (search projection), đối soát phải trả lời được ba câu hỏi:

- Hai bên có cùng tập bản ghi trong cùng một phạm vi hay không?
- Mỗi bản ghi ở hai bên có cùng phiên bản hay không?
- Với cùng một phiên bản, nội dung nghiệp vụ có thực sự giống nhau hay không?

Chỉ so sánh tổng số document chưa đủ để kết luận dữ liệu đã đồng bộ. Hai hệ thống có thể cùng có 10.000 bản ghi nhưng một bên thiếu bản ghi A và thừa bản ghi B. Tương tự, ID có thể khớp trong khi một số document vẫn chứa phiên bản cũ hoặc trường dữ liệu sai.

## 1. Xác định hợp đồng đối soát

Trước khi viết truy vấn hoặc chạy một đợt kiểm tra, cần xác định rõ dữ liệu nào được so sánh và điều kiện nào được xem là đúng.

### 1.1. Chọn nguồn dữ liệu chuẩn

Mỗi loại dữ liệu nên có một nguồn có quyền quyết định trạng thái cuối cùng. Ví dụ, cơ sở dữ liệu đơn hàng là nguồn chuẩn; Elasticsearch chỉ lưu bản sao đã biến đổi để phục vụ tìm kiếm. Khi phát hiện hai bên khác nhau, quy trình sửa chữa phải lấy trạng thái mới nhất từ nguồn chuẩn.

Nếu hai hệ thống đều cho phép ghi độc lập, cần có quy tắc giải quyết xung đột trước khi đối soát. Không thể tự động chọn bản ghi mới hơn chỉ dựa vào thời gian cập nhật nếu đồng hồ, quy tắc ghi hoặc ý nghĩa nghiệp vụ giữa hai hệ thống khác nhau.

### 1.2. Định nghĩa phạm vi so sánh

Hai truy vấn phải biểu diễn cùng một tập dữ liệu. Hợp đồng đối soát nên ghi rõ:

| Thành phần | Câu hỏi cần chốt |
|---|---|
| Định danh | Trường nào xác định duy nhất một thực thể nghiệp vụ? |
| Phạm vi tenant | Có giới hạn theo khách hàng, tổ chức hoặc vùng dữ liệu không? |
| Trạng thái | Có tính bản ghi đã xóa mềm, bị hủy hoặc lưu trữ không? |
| Thời gian | So sánh toàn bộ dữ liệu hay một khoảng thời gian? |
| Phiên bản | Phiên bản nào được xem là mới nhất tại thời điểm kiểm tra? |
| Trường nội dung | Những trường nào có ý nghĩa nghiệp vụ và phải giống nhau? |
| Biến đổi | Có trường nào được chuẩn hóa, đổi tên, tính toán hoặc loại bỏ khi lập chỉ mục không? |

Ví dụ, khi đối soát đơn hàng của tenant **tenant-7**, cả nguồn và Elasticsearch phải cùng lọc tenant này, cùng loại trừ đơn hàng đã xóa mềm và cùng dùng một mốc dữ liệu. Nếu một bên tính cả đơn hàng đã hủy trong khi bên kia loại trừ, chênh lệch là kết quả của điều kiện lọc chứ chưa chắc là lỗi đồng bộ.

Cần phân biệt định danh nghiệp vụ với **_id** của Elasticsearch. **_id** chỉ duy nhất trong phạm vi một index. Nếu một alias trỏ đến nhiều index, cùng một mã nghiệp vụ có thể xuất hiện ở nhiều index và tạo thành nhiều hit. Nên lưu thêm trường định danh ổn định, chẳng hạn **entity_id**, có mapping kiểu **keyword**, để so sánh trên toàn bộ phạm vi logic.

### 1.3. Chọn một mốc dữ liệu nhất quán

Dữ liệu vẫn tiếp tục thay đổi trong lúc đối soát. Nếu đếm nguồn lúc 10:00:00 rồi đếm Elasticsearch lúc 10:00:10, một đơn hàng mới hoặc một cập nhật vừa phát sinh có thể làm hai con số khác nhau dù pipeline đang hoạt động đúng.

Với nguồn cơ sở dữ liệu có transaction log hoặc CDC, hãy gắn lần đối soát với một checkpoint có thể xác định, ví dụ LSN, binlog position hoặc offset của luồng sự kiện. Một quy trình snapshot và catch-up điển hình là:

1. Tạo snapshot nhất quán tại checkpoint **L0** và ghi nhận vị trí CDC tương ứng.
2. Nạp snapshot vào Elasticsearch.
3. Phát lại các sự kiện có vị trí sau **L0** theo đúng thứ tự và quy tắc phiên bản.
4. Chọn checkpoint đích **L1**; chờ consumer xử lý thành công đến **L1**.
5. So sánh trạng thái nguồn tại **L1** với trạng thái Elasticsearch đã xử lý đầy đủ đến **L1**.

Không nên chỉ dùng **updated_at** làm checkpoint nếu hệ thống không bảo đảm timestamp tăng đơn điệu, không trùng hoặc phản ánh đúng thứ tự commit. Timestamp có thể bị trùng, lệch đồng hồ hoặc thay đổi khi dữ liệu được nhập lại. Nếu hệ thống không hỗ trợ snapshot hoặc checkpoint đáng tin cậy, hãy giới hạn đối soát theo partition và chấp nhận một khoảng sai số thời gian được định nghĩa rõ; các bản ghi đang thay đổi cần được đọc lại trước khi kết luận.

## 2. Đối soát số lượng bản ghi

Đối soát số lượng là bước đầu tiên vì dễ triển khai và giúp khoanh vùng partition có dấu hiệu bất thường. Nó chỉ là tín hiệu tổng quan, không chứng minh tập ID giống nhau.

### 2.1. Đếm cùng điều kiện ở hai phía

Ví dụ phía nguồn là bảng **orders**:

~~~sql
SELECT COUNT(*) AS source_count
FROM orders
WHERE tenant_id = 'tenant-7'
  AND is_deleted = false;
~~~

Phía Elasticsearch, dùng Count API với bộ lọc tương đương:

~~~http
POST /orders-read/_count
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-7" } },
        { "term": { "is_deleted": false } }
      ]
    }
  }
}
~~~

Count API trả về số document khớp với query tại trạng thái dữ liệu mà Elasticsearch đang phục vụ tìm kiếm. Kết quả tìm kiếm của Elasticsearch có tính near-real-time: một lần ghi thành công chưa chắc đã xuất hiện ngay trong search cho đến khi refresh. Vì vậy, khi đối soát sau một đợt ghi, cần chờ pipeline hoàn tất và dữ liệu được refresh theo chính sách đã chọn.

Trong kiểm thử hoặc một đợt đối soát có checkpoint rõ ràng, có thể yêu cầu refresh có kiểm soát hoặc dùng **refresh=wait_for** ở thao tác ghi phù hợp. Không nên ép refresh sau từng document trong luồng tải lớn vì sẽ làm giảm hiệu suất indexing.

### 2.2. Tránh dùng nhầm số liệu thống kê index

API **_cat/indices** hữu ích cho quan sát vận hành, nhưng **docs.count** không phải lúc nào cũng bằng số thực thể nghiệp vụ. Ví dụ, nested object được Elasticsearch lập chỉ mục thành Lucene document riêng; do đó số document nội bộ có thể lớn hơn số bản ghi gốc. **docs.deleted** cũng phản ánh document đã bị đánh dấu xóa trong cấu trúc Lucene, không phải số bản ghi nghiệp vụ đang tồn tại.

Khi cần đối soát số đơn hàng, hãy đếm document gốc bằng query phù hợp với mô hình dữ liệu. Đừng so sánh trực tiếp số dòng SQL với số Lucene document nội bộ.

### 2.3. Chia nhỏ số lượng theo partition

Một tổng số toàn hệ thống có thể che khuất sai lệch cục bộ. Hãy phân nhóm theo các chiều có ý nghĩa vận hành, chẳng hạn:

- Tenant hoặc tổ chức.
- Ngày tạo, tháng nghiệp vụ hoặc khoảng thời gian.
- Loại thực thể hoặc trạng thái.
- Vùng dữ liệu hoặc partition nguồn.

Ví dụ, bảng đối soát có thể cho thấy tổng số hai bên đều là 1.000.000, nhưng tenant A thiếu 120 bản ghi và tenant B thừa 120 bản ghi. Đối soát theo tenant sẽ phát hiện vấn đề mà tổng số toàn cục bỏ sót.

Có thể dùng Elasticsearch aggregation để đếm theo trường keyword, nhưng cần kiểm soát kích thước bucket và giới hạn số nhóm. Với số lượng tenant rất lớn, hãy phân trang bucket bằng composite aggregation hoặc chạy từng partition thay vì tạo một aggregation có hàng trăm nghìn bucket trong một request.

### 2.4. Đọc kết quả số lượng đúng cách

| Kết quả | Diễn giải ban đầu | Việc cần kiểm tra |
|---|---|---|
| Nguồn nhiều hơn Elasticsearch | Có thể thiếu document ở đích | Bulk item lỗi, consumer lag, filter, alias, mapping hoặc sự kiện chưa xử lý |
| Elasticsearch nhiều hơn nguồn | Có thể còn document cũ hoặc thừa | Delete event, xóa mềm, phạm vi query, index cũ còn trong alias |
| Tổng số bằng nhau | Chưa chứng minh dữ liệu khớp | So sánh ID, phiên bản và hash nội dung |
| Chênh lệch thay đổi liên tục | Có thể đang đo hai thời điểm khác nhau | Checkpoint, refresh, luồng sự kiện đang chạy và transaction đang mở |

Một chênh lệch nhỏ trong lúc pipeline đang xử lý có thể là độ trễ tạm thời. Chênh lệch kéo dài sau checkpoint đã hoàn tất là tín hiệu cần điều tra.

## 3. Đối soát ID và phiên bản

Sau khi biết partition nào có dấu hiệu sai lệch, bước tiếp theo là xác định bản ghi thiếu, thừa hoặc cũ.

### 3.1. Lưu phiên bản nguồn trong document

Mỗi document nên mang một phiên bản nghiệp vụ do nguồn chuẩn cấp. Ví dụ:

~~~json
{
  "entity_id": "ORD-1001",
  "tenant_id": "tenant-7",
  "source_version": 42,
  "source_commit_seq": "0000000000123456",
  "is_deleted": false,
  "content_hash": "sha256:v1:...",
  "status": "PAID",
  "total_amount": 1250000
}
~~~

**source_version** cần tăng đơn điệu cho từng thực thể. Nó có thể là cột version được tăng trong transaction, revision number hoặc số thứ tự thay đổi đáng tin cậy. **source_commit_seq** có thể lưu checkpoint nguồn để truy vết tiến độ đồng bộ, tùy khả năng của hệ thống.

Không nên dùng **updated_at** làm phiên bản nếu timestamp không bảo đảm tính đơn điệu. Cũng không nên xem trường **_version** nội bộ của Elasticsearch là phiên bản nguồn. **_version** phục vụ quản lý cập nhật của Elasticsearch và không tự động mang cùng ý nghĩa với revision của cơ sở dữ liệu.

### 3.2. Dùng external versioning để chống sự kiện đến sai thứ tự

Một tình huống thường gặp là nguồn phát ra hai sự kiện cho cùng một bản ghi:

- Sự kiện phiên bản 41 bị giữ lại trong hàng đợi.
- Sự kiện phiên bản 42 được xử lý trước.
- Sau đó sự kiện 41 mới đến Elasticsearch.

Nếu consumer ghi đè vô điều kiện, dữ liệu phiên bản 42 sẽ bị thay bằng phiên bản 41. Có thể dùng external versioning để Elasticsearch chỉ chấp nhận thao tác có phiên bản nguồn hợp lệ.

Ví dụ Bulk API:

~~~http
POST /_bulk
Content-Type: application/x-ndjson

{ "index": { "_index": "orders-v1", "_id": "ORD-1001", "version": 42, "version_type": "external" } }
{ "entity_id": "ORD-1001", "source_version": 42, "tenant_id": "tenant-7", "status": "PAID" }
~~~

Với **version_type: external**, phiên bản gửi lên phải lớn hơn phiên bản hiện tại trong Elasticsearch. Nếu sự kiện cũ đến sau, thao tác bị từ chối do xung đột phiên bản và consumer có thể ghi nhận đó là sự kiện lỗi thời thay vì ghi đè dữ liệu mới.

**external_gte** cho phép phiên bản gửi lên bằng phiên bản hiện tại. Chỉ dùng khi xử lý lặp cùng một phiên bản là an toàn và nội dung của cùng phiên bản được bảo đảm bất biến. Nếu cùng một phiên bản nhưng payload khác nhau, **external_gte** có thể cho phép ghi đè một trạng thái không nhất quán.

External versioning bảo vệ thứ tự cập nhật tại Elasticsearch. Nó không thay thế việc thiết kế version ở nguồn, xử lý retry hoặc kiểm tra kết quả từng item trong Bulk response.

### 3.3. Phân biệt phiên bản nguồn với optimistic concurrency của Elasticsearch

Elasticsearch cung cấp **_seq_no** và **_primary_term** để bảo vệ cập nhật dựa trên trạng thái hiện tại của shard. Khi đọc một document rồi cập nhật dựa trên đúng trạng thái đã đọc, có thể gửi hai giá trị này để phát hiện document đã bị thay đổi giữa hai thao tác.

Cơ chế đó giải quyết xung đột ghi bên trong Elasticsearch. Nó không thay thế **source_version**, bởi **_seq_no** và **_primary_term** không biểu diễn revision của hệ thống nguồn và không thể dùng để kết luận hai hệ thống đang đồng bộ cùng một phiên bản nghiệp vụ.

### 3.4. Phân loại theo ID và phiên bản

Khi so sánh từng ID, có thể chia kết quả thành các nhóm:

| Trạng thái | Điều kiện | Hướng xử lý |
|---|---|---|
| Thiếu ở đích | ID có ở nguồn, không có ở Elasticsearch | Nạp lại bản ghi mới nhất |
| Thừa ở đích | ID có ở Elasticsearch, không còn trong phạm vi nguồn | Xác minh trạng thái xóa rồi xóa hoặc ghi tombstone |
| Đích cũ | **source_version** ở Elasticsearch nhỏ hơn nguồn | Cập nhật bằng phiên bản nguồn mới nhất |
| Đích mới hơn | Phiên bản Elasticsearch lớn hơn snapshot nguồn | Kiểm tra checkpoint; đọc lại nguồn trước khi sửa |
| Cùng phiên bản | Hai bên có cùng **source_version** | Tiếp tục so sánh nội dung |
| Cùng ID, cùng version nhưng khác hash | Nội dung đã lệch hoặc quy tắc hash khác nhau | Điều tra serializer, mapping và quá trình biến đổi |

Trường hợp Elasticsearch có phiên bản lớn hơn nguồn thường cho thấy hai phép đọc không cùng checkpoint hoặc nguồn đang đọc replica trễ. Không nên lập tức ghi đè đích bằng snapshot cũ.

## 4. Đối soát nội dung bằng checksum

So sánh ID và version phát hiện được nhiều lỗi nhưng chưa chứng minh nội dung giống nhau. Có thể hai document cùng ID và cùng version nhưng một trường bị biến đổi sai do serializer, mapping, pipeline hoặc lỗi cập nhật.

### 4.1. Tạo hash ổn định

Một cách hiệu quả là tính hash từ tập trường nghiệp vụ đã chuẩn hóa. Ví dụ:

~~~text
content_hash = SHA-256(canonicalize({
  entity_id,
  tenant_id,
  status,
  total_amount,
  currency,
  customer_id,
  items
}))
~~~

Hai bên phải dùng cùng quy tắc canonicalization. Cần thống nhất:

- Thứ tự key trong JSON; không phụ thuộc thứ tự serialize của map.
- Định dạng ngày giờ và múi giờ.
- Độ chính xác số thập phân; tránh so sánh số tiền qua biểu diễn floating point không ổn định.
- Cách xử lý **null**, trường bị thiếu và chuỗi rỗng.
- Chuẩn hóa Unicode và khoảng trắng nếu nghiệp vụ cho phép.
- Thứ tự phần tử trong mảng; chỉ sắp xếp nếu thứ tự không có ý nghĩa nghiệp vụ.
- Các trường bị loại khỏi hash, như thời điểm index, thời gian xử lý hoặc metadata chỉ tồn tại ở Elasticsearch.

Không nên hash toàn bộ JSON được trả về từ Elasticsearch nếu JSON đó có thêm metadata hoặc các trường do pipeline tự sinh. Hãy định nghĩa một schema hash có phiên bản, ví dụ **sha256:v1**, để có thể thay đổi quy tắc chuẩn hóa một cách có kiểm soát.

Ví dụ document có thể lưu **content_hash** và **hash_schema_version**. Khi thuật toán hoặc danh sách trường thay đổi, hệ thống có thể nhận biết hash được tạo theo quy tắc nào.

### 4.2. So sánh theo cấp độ

Có thể triển khai kiểm tra nội dung theo ba cấp:

1. **Cấp bản ghi:** so sánh hash của từng ID. Đây là cách chính xác để xác định bản ghi lệch.
2. **Cấp partition:** tính số bản ghi và digest tổng hợp cho một tenant hoặc khoảng ngày để phát hiện partition đáng nghi.
3. **Cấp toàn hệ thống:** dùng tổng số và digest để theo dõi nhanh xu hướng, sau đó khoanh vùng khi có sai lệch.

Một digest tổng hợp chỉ có ý nghĩa khi hai phía dùng cùng tập ID, thứ tự và quy tắc canonicalization. Không nên lấy phép cộng các hash làm bằng chứng mạnh vì phép cộng dễ che khuất thay đổi hoặc bù trừ. Với dữ liệu lớn, có thể xây cây Merkle: mỗi leaf đại diện cho một bản ghi hoặc một nhóm ID, các node cha kết hợp hash của node con. Khi root hash khác nhau, tiếp tục so sánh nhánh để tìm vùng sai lệch mà không phải tải lại toàn bộ nội dung.

### 4.3. Khi hash khác nhau

Hash khác nhau là tín hiệu cần mở rộng kiểm tra, không phải kết luận rằng nguồn đã sai. Hãy đọc lại các trường nghiệp vụ của bản ghi từ cả hai bên và xác định khác biệt cụ thể. Một số nguyên nhân thường gặp:

- Ingest pipeline đổi kiểu hoặc chuẩn hóa giá trị ngoài dự kiến.
- Mapping làm mất độ chính xác hoặc thay đổi cách biểu diễn.
- Ứng dụng tạo hash trước khi áp dụng quy tắc biến đổi, còn Elasticsearch lưu kết quả sau biến đổi.
- Một trường không thuộc nghiệp vụ nhưng vô tình được đưa vào hash.
- Hai bên dùng phiên bản thuật toán canonicalization khác nhau.
- Một cập nhật chỉ thay đổi một phần document và vô tình xóa trường cũ.

Nếu Elasticsearch cố ý lưu một dạng dữ liệu đã biến đổi, cần có hàm chiếu (projection) xác định từ dữ liệu nguồn sang document tìm kiếm. Khi đó phải so sánh hash của cùng một biểu diễn logic, thay vì so sánh JSON thô của hai hệ thống.

## 5. Quy trình đối soát dữ liệu lớn

Với vài nghìn bản ghi, có thể tải danh sách ID về bộ nhớ rồi so sánh. Với hàng triệu hoặc hàng tỷ bản ghi, cách đó tốn bộ nhớ, mạng và thời gian. Nên phân vùng công việc và đọc tuần tự theo trang.

### 5.1. Phân vùng và giới hạn phạm vi

Chọn partition sao cho có thể chạy độc lập và retry, ví dụ theo tenant hoặc theo dải ngày. Mỗi partition cần lưu trạng thái: checkpoint nguồn, checkpoint consumer, thời điểm bắt đầu, số bản ghi đã kiểm tra và số sai lệch đã phát hiện.

Không nên chạy toàn bộ đối soát trong một request dài. Một partition nhỏ giúp giới hạn tải lên cluster và cho phép tiếp tục sau lỗi.

### 5.2. Phân trang Elasticsearch bằng PIT và search_after

Đối với lượt quét dài, Point in Time (PIT) giúp các trang đọc từ cùng một ảnh chụp dữ liệu Elasticsearch. Kết hợp **search_after** để tránh chi phí lớn của **from/size** ở các trang sâu.

Mở PIT:

~~~http
POST /orders-read/_pit?keep_alive=2m
~~~

Đọc trang đầu:

~~~http
POST /_search
Content-Type: application/json

{
  "size": 1000,
  "pit": {
    "id": "<pit-id>",
    "keep_alive": "2m"
  },
  "sort": [
    { "entity_id": "asc" }
  ],
  "_source": [
    "entity_id",
    "source_version",
    "content_hash",
    "is_deleted"
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-7" } },
        { "term": { "is_deleted": false } }
      ]
    }
  }
}
~~~

Ở trang tiếp theo, giữ nguyên **query**, **sort** và **_source** của request đầu, sau đó thêm **search_after** bằng nguyên mảng **sort** của hit cuối cùng. Khi dùng PIT, Elasticsearch bổ sung **_shard_doc** làm tie-breaker ổn định; vì vậy mảng sort trong response có thể có thêm giá trị này. Hãy sao chép toàn bộ mảng do Elasticsearch trả về thay vì tự dựng lại:

~~~json
{
  "search_after": ["ORD-1001", 4294967298]
}
~~~

Giá trị trên chỉ minh họa cấu trúc mảng; trong request thật, dùng đúng các giá trị sort của hit cuối cùng ở trang trước và gửi lại cùng PIT ID còn hiệu lực.

Trường **entity_id** cần có kiểu **keyword**, có doc values và duy nhất trong phạm vi so sánh. Nếu khóa sắp xếp không duy nhất, cần thêm một khóa phụ ổn định để thứ tự giữa các trang không bị nhập nhằng. Sau khi hoàn tất, đóng PIT để giải phóng tài nguyên:

~~~http
DELETE /_pit
Content-Type: application/json

{
  "id": "<pit-id>"
}
~~~

PIT giữ các segment cần thiết trong thời gian tồn tại. Không nên đặt **keep_alive** quá dài hoặc mở quá nhiều PIT đồng thời; hãy gia hạn vừa đủ theo tiến độ và đóng ngay khi xong.

### 5.3. So sánh hai luồng đã sắp xếp

Nguồn cũng nên đọc theo keyset pagination trên cùng khóa định danh. Khi cả hai luồng đã được sắp xếp theo **entity_id**, có thể dùng thuật toán merge tuyến tính:

~~~text
while source còn bản ghi và destination còn document:
    nếu source.id < destination.id:
        ghi nhận MISSING_IN_DESTINATION
        đọc bản ghi source tiếp theo
    nếu source.id > destination.id:
        ghi nhận EXTRA_IN_DESTINATION
        đọc document destination tiếp theo
    nếu source.id == destination.id:
        so sánh source_version
        nếu version bằng nhau:
            so sánh content_hash
        ghi nhận kết quả
        đọc cả hai bản ghi tiếp theo

phần còn lại của luồng source:
    ghi nhận MISSING_IN_DESTINATION

phần còn lại của luồng destination:
    ghi nhận EXTRA_IN_DESTINATION
~~~

Độ phức tạp của lượt so sánh là tuyến tính theo số bản ghi đã đọc và chỉ cần giữ một số lượng nhỏ bản ghi trong bộ nhớ. Có thể ghi kết quả sai lệch ra bảng hoặc hàng đợi riêng để sửa theo batch.

Không dùng **from/size** để quét sâu vì Elasticsearch phải giữ và bỏ qua nhiều hit ở các trang sau. Cũng không nên sắp xếp trực tiếp theo **_id** cho một lượt quét lớn; hãy lưu khóa nghiệp vụ vào trường keyword có doc values để phục vụ sort và phân trang.

## 6. Sửa sai lệch an toàn

Đối soát chỉ có ích khi kết quả có thể dẫn đến sửa chữa có kiểm soát. Mỗi loại sai lệch cần một chính sách riêng.

| Sai lệch | Hành động sửa | Điều kiện trước khi sửa |
|---|---|---|
| Thiếu document | Đọc trạng thái mới nhất từ nguồn và index lại | Xác nhận ID còn tồn tại trong nguồn |
| Document thừa | Xóa hoặc ghi tombstone | Xác nhận bản ghi thực sự đã bị xóa hoặc ra khỏi phạm vi |
| Phiên bản đích cũ | Index bản mới nhất bằng external version | Đọc được version nguồn hiện tại |
| Cùng version, khác nội dung | Tính lại projection và hash rồi index | Xác định quy tắc biến đổi đúng |
| Bulk item lỗi | Retry có giới hạn hoặc đưa vào DLQ | Phân biệt lỗi tạm thời và lỗi dữ liệu |
| Đích mới hơn snapshot | Đọc lại nguồn hoặc chạy lại tại checkpoint mới | Không ghi đè bằng dữ liệu cũ |

### 6.1. Xử lý xóa bằng tombstone

Một bản ghi biến mất khỏi kết quả truy vấn nguồn chưa chắc đã bị xóa. Nó có thể không thuộc tenant, trạng thái hoặc khoảng thời gian đang kiểm tra. Vì vậy, trước khi xóa document thừa, phải xác minh bản ghi không còn tồn tại trong nguồn chuẩn theo cùng phạm vi.

Trong hệ thống CDC, sự kiện xóa nên mang ID và phiên bản. Có thể giữ một tombstone trong Elasticsearch với **is_deleted: true** và **source_version** tương ứng. Query phục vụ người dùng lọc bỏ tombstone, trong khi bộ đồng bộ vẫn có thể dùng phiên bản đó để ngăn sự kiện cũ làm sống lại dữ liệu đã xóa.

Nếu xóa vật lý ngay lập tức, cần tính đến sự kiện cũ được phát lại sau đó. Cơ chế lưu thông tin phiên bản của thao tác delete trong Elasticsearch có thời hạn; nó không phải kho lưu lịch sử xóa vĩnh viễn. Với yêu cầu chống tái tạo dữ liệu trong thời gian dài, hãy giữ tombstone hoặc một sổ ghi nhận xóa ở nguồn đủ lâu so với thời hạn replay và khôi phục sự cố.

### 6.2. Xử lý Bulk response theo từng item

Bulk API có thể trả HTTP thành công trong khi một số item bên trong thất bại. Consumer phải kiểm tra trường **errors** và kết quả của từng item, rồi phân loại:

- Lỗi tạm thời như quá tải, timeout hoặc shard đang phục hồi: retry với exponential backoff và giới hạn số lần.
- Xung đột version do sự kiện cũ: ghi nhận là stale event, đọc lại trạng thái hiện tại nếu cần; không retry mù quáng cùng payload cũ.
- Lỗi mapping hoặc dữ liệu không hợp lệ: đưa vào dead-letter queue (DLQ), lưu nguyên nhân và thông tin truy vết để xử lý.
- Lỗi xác thực hoặc quyền: cảnh báo vận hành và dừng luồng phù hợp, tránh retry liên tục.

Mỗi thao tác sửa nên idempotent: chạy lại cùng một yêu cầu không làm dữ liệu sai thêm. Dùng ID ổn định, phiên bản nguồn và payload xác định để đạt được đặc tính này.

### 6.3. Chạy thử trước khi sửa hàng loạt

Một đợt đối soát nên hỗ trợ chế độ chỉ báo cáo (dry run). Kết quả cần cho biết số lượng từng loại sai lệch, số bản ghi dự kiến sửa, partition bị ảnh hưởng và một số ví dụ có thể truy vết. Sau khi xác nhận quy tắc sửa, chạy theo batch nhỏ, giới hạn tốc độ và theo dõi tải cluster.

Không nên sửa đồng loạt chỉ dựa trên tổng số chênh lệch. Một partition có thể đang lệch do query filter hoặc alias; sửa bằng cách nạp lại toàn bộ có thể làm tăng tải và tạo thêm xung đột.

## 7. Ví dụ luồng đối soát từ cơ sở dữ liệu sang Elasticsearch

Giả sử bảng **orders** là nguồn chuẩn và alias **orders-read** phục vụ tìm kiếm. Một luồng vận hành có thể thực hiện như sau:

~~~mermaid
flowchart TD
    A["Chọn partition và checkpoint nguồn"] --> B["Chờ Elasticsearch xử lý đến checkpoint"]
    B --> C["Đếm hai phía với cùng bộ lọc"]
    C --> D{"Số lượng có khớp?"}
    D -->|Không| E["Khoanh vùng theo tenant hoặc thời gian"]
    D -->|Có| F["Quét ID theo trang"]
    E --> F
    F --> G["So sánh ID và source_version"]
    G --> H["So sánh content_hash"]
    H --> I["Phân loại sai lệch"]
    I --> J["Dry run và lập kế hoạch sửa"]
    J --> K["Sửa theo batch có kiểm soát"]
    K --> L["Đối soát lại và lưu báo cáo"]
~~~

Các bước triển khai cụ thể:

1. **Tạo phiên đối soát:** sinh **reconciliation_run_id**, ghi module dữ liệu, alias hoặc index, partition, checkpoint nguồn và thời điểm bắt đầu.
2. **Xác nhận độ trễ:** kiểm tra consumer đã xử lý đến checkpoint đích và không còn lỗi Bulk chưa được phân loại.
3. **Đếm:** chạy truy vấn cùng điều kiện ở nguồn và Elasticsearch; lưu số lượng theo partition.
4. **Quét khóa:** đọc danh sách ID, version và hash từ hai phía theo thứ tự ổn định.
5. **Phân loại:** ghi từng sai lệch vào kết quả có ID, loại lỗi, version hai bên và checkpoint.
6. **Sửa:** lấy bản ghi mới nhất từ nguồn, tạo projection, ghi bằng external version và kiểm tra từng Bulk item.
7. **Xác minh:** chạy lại trên các ID đã sửa; chỉ đánh dấu hoàn tất khi điều kiện đối soát đạt.
8. **Lưu dấu vết:** lưu số liệu, lỗi, thao tác sửa và người hoặc service thực hiện để có thể kiểm tra lại.

Báo cáo có thể có cấu trúc như sau:

~~~json
{
  "run_id": "recon-2026-11-29-tenant-7",
  "source_checkpoint": "0000000000123456",
  "destination_alias": "orders-read",
  "scope": {
    "tenant_id": "tenant-7",
    "is_deleted": false
  },
  "counts": {
    "source": 125000,
    "destination": 124997
  },
  "mismatches": {
    "missing_in_destination": 2,
    "extra_in_destination": 1,
    "stale_version": 14,
    "content_hash_mismatch": 3
  },
  "repair": {
    "planned": 20,
    "succeeded": 19,
    "failed": 1
  },
  "verification": "PENDING"
}
~~~

Các con số trên chỉ minh họa định dạng báo cáo. Trong hệ thống thật, cần lưu thêm thời lượng, số trang đã quét, lỗi theo nguyên nhân, checkpoint consumer và trạng thái xác minh sau sửa.

## 8. Theo dõi và vận hành định kỳ

Đối soát nên là một năng lực vận hành có lịch chạy và có thể truy vết, thay vì một script chỉ chạy khi người dùng báo thiếu dữ liệu.

Các chỉ số hữu ích gồm:

- Số bản ghi đã kiểm tra theo partition.
- Số sai lệch theo loại: thiếu, thừa, stale version và hash mismatch.
- Độ trễ từ checkpoint nguồn đến checkpoint Elasticsearch.
- Số Bulk item lỗi, số lần retry và số bản ghi trong DLQ.
- Thời gian đối soát và thời gian sửa.
- Tỷ lệ sai lệch còn tồn tại sau lần xác minh lại.

Nên đặt ngưỡng cảnh báo theo loại dữ liệu và độ trễ cho phép. Một index phân tích có thể chấp nhận vài phút trễ; dữ liệu tồn kho hoặc trạng thái thanh toán có thể cần ngưỡng chặt hơn. Không nên gắn ID khách hàng hoặc ID document làm label metric vì sẽ tạo cardinality rất lớn. Hãy đưa ID cụ thể vào log hoặc báo cáo có kiểm soát truy cập.

Mỗi lần chạy cần lưu checkpoint và trạng thái để có thể tiếp tục sau lỗi. Nếu một partition thất bại, chỉ retry partition đó. Nếu mapping hoặc projection thay đổi, ghi nhận phiên bản cấu hình để giải thích vì sao hash giữa hai lần chạy khác nhau.

Đối soát định kỳ cũng cần phối hợp với rollover và thay đổi alias. Khi alias trỏ đến nhiều backing index, hãy xác nhận phạm vi index thực tế và chính sách giữ dữ liệu cũ. Nếu một lần reindex đang chạy, hai bản sao có thể cùng tồn tại trong thời gian chuyển đổi; quy trình phải biết index nào là nguồn đọc chính và cách loại bỏ bản ghi trùng.

## 9. Các tình huống cần kiểm thử

Trước khi đưa quy trình vào vận hành, hãy kiểm tra ít nhất các tình huống sau:

| Tình huống | Kết quả mong đợi |
|---|---|
| Một sự kiện tạo bị mất | Đối soát phát hiện ID thiếu và có thể nạp lại |
| Sự kiện phiên bản cũ đến sau phiên bản mới | External versioning ngăn dữ liệu bị lùi |
| Sự kiện được gửi lặp | Xử lý idempotent, không tạo sai lệch |
| Sự kiện xóa đến trước sự kiện cập nhật cũ | Tombstone hoặc version ngăn bản ghi bị tái tạo |
| Bulk thành công một phần | Chỉ item lỗi được phân loại và xử lý lại |
| Refresh bị trễ | Báo cáo phân biệt độ trễ hiển thị với thiếu dữ liệu thực sự |
| Alias trỏ đến nhiều index | Phạm vi đếm và khóa nghiệp vụ không bỏ sót bản sao |
| Nested object được lập chỉ mục | Đối soát số thực thể không dùng nhầm số Lucene document |
| Mapping hoặc projection thay đổi | Hash schema version chỉ ra quy tắc biến đổi đang dùng |
| Job bị dừng giữa partition | Có thể tiếp tục từ checkpoint mà không sửa trùng gây lỗi |

Các kiểm thử này giúp xác nhận cả khả năng phát hiện lẫn khả năng phục hồi. Một hệ thống chỉ phát hiện được sai lệch nhưng không có cách sửa an toàn sẽ nhanh chóng tích lũy công việc vận hành thủ công.

## 10. Checklist cho một đợt đối soát

Trước khi chạy:

- [ ] Đã xác định nguồn dữ liệu chuẩn và phạm vi dữ liệu.
- [ ] Hai phía dùng cùng bộ lọc tenant, trạng thái và thời gian.
- [ ] Có checkpoint hoặc snapshot nhất quán.
- [ ] Consumer đã xử lý đến checkpoint cần đối chiếu.
- [ ] Trường ID, version và hash có mapping phù hợp.

Trong khi chạy:

- [ ] Đếm theo partition và dùng Count API với query tương đương.
- [ ] Quét theo trang bằng PIT và **search_after** khi dữ liệu lớn.
- [ ] Phân loại ID thiếu, ID thừa, version cũ và hash khác nhau.
- [ ] Kiểm tra mọi item trong Bulk response.
- [ ] Giới hạn tốc độ, retry có backoff và lưu lỗi vào DLQ.

Sau khi chạy:

- [ ] Chỉ sửa các bản ghi đã xác minh với nguồn chuẩn.
- [ ] Dùng version nguồn để ngăn cập nhật cũ ghi đè dữ liệu mới.
- [ ] Đối soát lại các bản ghi đã sửa.
- [ ] Lưu báo cáo, checkpoint và lịch sử thao tác.
- [ ] Đóng PIT và giải phóng tài nguyên của job.

Một quy trình đối soát đáng tin cậy kết hợp số lượng, tập ID, phiên bản và hash nội dung trên cùng một mốc dữ liệu. Số lượng giúp khoanh vùng; ID chỉ ra bản ghi thiếu hoặc thừa; phiên bản phát hiện dữ liệu cũ; hash xác nhận nội dung. Khi kết hợp các lớp kiểm tra này với checkpoint, external versioning, tombstone và sửa chữa idempotent, Elasticsearch có thể duy trì bản chiếu tìm kiếm nhất quán với hệ thống nguồn ngay cả khi pipeline gặp trễ, retry hoặc lỗi từng phần.

