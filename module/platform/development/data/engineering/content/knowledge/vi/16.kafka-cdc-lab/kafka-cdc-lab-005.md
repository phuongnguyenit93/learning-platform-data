# Phân biệt sự kiện xóa nghiệp vụ với tombstone của topic có compaction

Trong một pipeline CDC, sự kiện xóa và tombstone thường xuất hiện liền nhau nhưng không cung cấp cùng loại thông tin. Sự kiện xóa cho biết một hàng hoặc thực thể đã bị loại khỏi trạng thái nguồn. Tombstone là thông điệp Kafka có key và value null, được dùng trong cơ chế log compaction.

Sink cần hiểu cả hai lớp. Nếu xóa mất marker phiên bản khi thấy tombstone, một bản ghi cũ phát lại sau đó có thể làm đơn đã xóa xuất hiện trở lại. Nếu coi mỗi tombstone là một lần xóa nghiệp vụ mới, sink có thể bịa thêm version hoặc trừ tổng lặp.

Bài dùng tình huống **phat-lai-cdc — Khôi phục đơn hàng ở ranh giới snapshot và log**, tập trung vào delete O1 version 4, tombstone tiếp theo và upsert O1 version 3 được phát lại. Các bản ghi được cung cấp là mô phỏng sau chuyển đổi từ nguồn, không phải envelope nguyên bản của Debezium.

Sau bài học, bạn có thể:

- Phân biệt thao tác xóa của nguồn, delete envelope, Kafka tombstone và marker kiểm soát tại sink.
- Xử lý value null mà không làm mất phiên bản xóa nghiệp vụ.
- Giải thích vì sao compaction không thay thế quy tắc so version theo khóa.
- Phục hồi sau crash khi đích đã ghi delete nhưng vị trí đọc chưa được lưu.
- Đối chiếu trạng thái hoạt động, marker, tiến độ và nguồn dựng lại.

## 1. Tách bốn thứ cùng bị gọi là “dấu xóa”

| Thành phần | Chứa thông tin gì? | Vai trò |
| --- | --- | --- |
| Thay đổi xóa ở nguồn | Thực thể/hàng bị xóa theo mô hình của nguồn | Nguồn phát sinh thay đổi |
| Delete event sau chuyển đổi | Key, version xóa và ngữ nghĩa delete theo hợp đồng bài | Sink quyết định có chấp nhận trạng thái xóa không |
| Kafka tombstone | Key có giá trị, value null ở cấp record | Hỗ trợ biểu đạt xóa key trong compacted log |
| Marker tại sink | Version đã chấp nhận, trạng thái deleted và metadata cần thiết | Ngăn dữ liệu cũ ghi đè hoặc tạo lại khóa |

Một marker tại sink có thể là một hàng trong database:

```text
order_id=O1
version=4
is_deleted=true
amount=NULL
```

Hàng này không phải Kafka tombstone vì nó có nội dung. Có thể gọi nó là delete marker của ứng dụng, nhưng trong bài dùng từ **marker phiên bản** để tránh nhầm với record có value null.

View phục vụ chỉ lấy hàng chưa xóa:

```text
order_state: có O1 version 4, deleted
active_orders: không có O1
```

Việc người dùng không còn thấy O1 không có nghĩa hệ thống đã quên mọi thông tin của O1. Phần thông tin kiểm soát còn lại là thứ giúp replay an toàn.

### 1.1 Ngữ nghĩa xóa phải có hợp đồng

“Xóa nghiệp vụ” trong bài nghĩa là O1 không còn thuộc tập đơn đang hoạt động, còn bộ điều khiển phiên bản nhớ version 4. Nó không mặc định đồng nghĩa một trạng thái nghiệp vụ như CANCELLED. Hủy đơn, xóa vật lý ở database và loại khỏi báo cáo có thể là các thay đổi khác nhau.

Nếu nguồn gửi `status=CANCELLED` như một upsert, sink chỉ được biến nó thành delete khi hợp đồng quy định như vậy. Không suy từ tên trạng thái hoặc amount bằng 0 rằng một đơn phải bị xóa.

## 2. Dữ liệu thực hành phat-lai-cdc

Đọc dữ kiện và làm trace trước khi xem phần đáp án.

### 2.1 Snapshot ban đầu

```csv
order_id,version,amount
O1,2,100
O2,1,60
```

Snapshot có hai đơn hoạt động, tổng amount bằng 160. Không có O3.

Đề không cung cấp đơn vị của amount. Giữ nguyên các giá trị và tổng; không tự chuyển sang VND, nghìn đồng hoặc đơn vị khác.

### 2.2 Log sau chuyển đổi

Đọc theo thứ tự dòng:

```csv
partition,offset,order_id,version,op,amount
0,10,O1,2,upsert,100
1,20,O2,2,upsert,75
0,11,O1,3,upsert,120
1,21,O3,1,upsert,40
0,12,O1,4,delete,
0,13,O1,,tombstone,
0,14,O1,3,upsert,120
1,22,O2,3,upsert,90
```

Mốc đầu của phần log thực hành là `{p0:10,p1:20}`. Phạm vi được xét là p0 `[10,15)` và p1 `[20,23)`.

Các record là mô phỏng sau adapter. Trong CSV có trường `op=tombstone` để dễ đọc, nhưng Kafka tombstone thật không có một object value chứa trường op này: **value của nó là null**.

### 2.3 Quy tắc bắt buộc

- So version riêng cho từng order_id.
- Version nghiệp vụ độc lập với offset.
- Upsert chứa giá trị thay thế; O2 đổi từ 60 sang 75 thì amount mới bằng 75.
- Cùng version và cùng nội dung được bỏ qua như bản lặp.
- Cùng version nhưng khác nội dung phải báo.
- Version thấp hơn trạng thái đã giữ bị bỏ qua.
- Delete version 4 của O1 phải được giữ ở nơi kiểm soát phiên bản.
- Tombstone không làm mất mốc xóa 4.
- Đơn đã xóa không được phục hồi bởi upsert version 3.

Offset chỉ so sánh được trong cùng partition. Không coi p1/22 “mới hơn” p0/14 theo một trật tự chung. Ngay trong p0, record offset 14 vẫn có version nghiệp vụ thấp hơn delete ở offset 12.

### 2.4 Kịch bản crash/restart

Thực hiện đúng trình tự:

1. Xử lý ba dòng đầu, đạt O1 amount 120 và O2 amount 75, tổng 195.
2. Lưu next offset p0=12, p1=21.
3. Ghi O3 version 1/amount 40 và delete O1 version 4 vào đích bền vững.
4. Dừng trước khi cập nhật vị trí đã lưu.
5. Lúc dừng, bảng hoạt động chỉ còn O2 và O3, tổng 115.
6. Restart từ hai vị trí đã lưu; giữ state đích đã commit.
7. Xử lý lại phần tương ứng, giữ marker O1 version 4 qua tombstone.
8. Hoàn tất với O2 version 3/amount 90, O3 version 1/amount 40, tổng 130.
9. Next offset cuối là p0=15, p1=23.

Nếu 15 và 23 cũng là hai điểm cuối log tại lần đo, lag vị trí của từng partition bằng 0. Đó là điều kiện cần đo, không tự suy ra từ việc fixture dừng ở hai vị trí này.

### 2.5 Sản phẩm cần nộp

Nộp bảng sau từng dòng gồm trạng thái khóa, quyết định áp dụng/bỏ qua, lý do và vị trí đọc tiếp. Đối chiếu:

- Chạy liên tục.
- Chạy có crash/restart đúng điểm.
- Dựng lại từ snapshot ban đầu vào đích mới.

Nếu thực hành Debezium thật, đính kèm một thông điệp thật từ môi trường thử và bảng ánh xạ từng trường. Nếu chỉ mô phỏng hoặc tính bằng tay, ghi rõ mức thực hành đó.

## 3. Nhìn vào bytes và envelope trước khi quyết định

### 3.1 Ba giá trị nhìn giống “rỗng” nhưng khác nhau

| Dạng | Có phải Kafka tombstone không? | Cách hiểu |
| --- | --- | --- |
| Record có key O1, value null ở cấp Kafka | Có | Không có value để giải mã JSON |
| Record value là chuỗi JSON `null` đã được serialize | Không tự động | Có bytes; cách converter/adapter diễn giải cần được kiểm tra |
| Record value là `{"amount":null}` | Không | Object có trường amount null |
| Record value là byte array dài 0 hoặc chuỗi rỗng | Không mặc định | Khác null value; có thể là lỗi giải mã |
| Delete envelope có `after=null` | Không chỉ vì after null | Toàn bộ value vẫn có thể là một envelope không null |

Bộ đọc phải kiểm tra null ở cấp record trước khi JSON-parse. Nếu parser nhận chuỗi rỗng rồi trả lỗi, không được tự chuyển mọi lỗi giải mã thành tombstone.

Một pipeline qua converter hoặc SMT có thể biến đổi/delete/filter thông điệp. Cần quan sát tại đúng ranh giới consumer đang đọc. Record trước SMT và record tới sink có thể không cùng hình dạng.

### 3.2 Delete envelope không phải value null

Một hình dạng minh họa đã rút gọn:

```json
{
  "before": {"order_id":"O1"},
  "after": null,
  "op": "d",
  "source": {"table":"orders"}
}
```

Toàn bộ object vẫn là một value có nội dung. Trường after null cho biết không có ảnh sau thao tác xóa; nó không biến cả record thành Kafka tombstone.

Debezium PostgreSQL mô tả delete event và một tombstone có cùng key/value null theo cấu hình phát tombstone. Ảnh before phụ thuộc cấu hình nguồn, nên không mặc định có đủ cột version. Xem [Debezium: delete events và tombstones](https://debezium.io/documentation/reference/stable/connectors/postgresql.html).

Hình dạng trên chỉ minh họa cách phân biệt envelope với null value, không phải thông điệp đã thu thật và không chứa đầy đủ trường của connector.

### 3.3 Mapping phải chứng minh được delete version

Trong fixture, p0/12 có version 4. Trong một nguồn thật, delete vật lý không tự tăng cột version rồi đặt giá trị đó vào envelope.

Nếu trước khi xóa hàng có version 3, không được lấy 3 rồi ghi rằng connector đã cung cấp delete version 4. Cũng không được lấy Kafka offset 12 làm version.

Để dùng chính thuật toán bài học, cần hợp đồng tạo version xóa đáng tin cậy, chẳng hạn một sự kiện thay đổi được nguồn quản lý, soft delete có tăng version hoặc một thiết kế khác được chứng minh. Nếu dùng thứ tự từ log nguồn thay version nghiệp vụ, phải mô tả phạm vi so sánh và khả năng phục hồi; đó là hợp đồng khác với dữ kiện bài.

Bảng mapping cần ghi rõ:

```text
Trường chuẩn       Nguồn thực tế và quy tắc
order_id           key/envelope được kiểm chứng
version            cột/cơ chế nghiệp vụ, kể cả version xóa
op                 ánh xạ loại thay đổi, không đoán từ amount
amount             giá trị thay thế và kiểu số
partition/offset   metadata Kafka
tombstone          record.value == null trước giải mã
```

Thiếu version xóa là một hạn chế cần báo trong bài tích hợp, không phải chỗ được tự điền cho khớp CSV.

## 4. Sink phải giữ được mốc xóa

Một mô hình dễ kiểm chứng là lưu trạng thái có version và phục vụ qua view:

```sql
CREATE TABLE order_state (
    order_id VARCHAR(100) PRIMARY KEY,
    version BIGINT NOT NULL,
    is_deleted BOOLEAN NOT NULL,
    amount DECIMAL(18, 2),
    CHECK (
        (is_deleted = TRUE AND amount IS NULL)
        OR
        (is_deleted = FALSE AND amount IS NOT NULL)
    )
);

CREATE VIEW active_orders AS
SELECT order_id, version, amount
FROM order_state
WHERE is_deleted = FALSE;
```

SQL cần điều chỉnh theo database dùng trong môi trường thử. Kiểu decimal minh họa cách lưu chính xác amount; nó không bổ sung đơn vị hoặc quy tắc nghiệp vụ ngoài đề.

Sau delete O1:

```text
order_state:
  O1 | 4 | true | NULL

active_orders:
  không có O1
```

Sau tombstone O1, cả hai kết quả trên giữ nguyên.

### 4.1 Nếu tách hai bảng, phải giữ chúng nhất quán

Một thiết kế khác có bảng active và bảng version_control riêng. Khi đó delete cần cập nhật marker và xóa active row theo một giao thức nguyên tử phù hợp.

Nếu xóa active row trước rồi crash trước marker, bản cũ có thể tạo lại hàng. Nếu ghi marker trước nhưng active row vẫn còn, người dùng tiếp tục thấy dữ liệu đã xóa.

Không coi việc đặt hai câu lệnh cạnh nhau trong mã là đã có transaction. Cần kiểm tra giao dịch và mức bảo vệ cạnh tranh của sink thật.

### 4.2 Tổng amount không được trừ theo mỗi lần giao nhận delete

Tổng hoạt động có thể được đối chiếu bằng SUM từ view. Nếu materialize tổng riêng, nó chỉ thay khi trạng thái chấp nhận thật sự đổi.

Delete v4 lần đầu gỡ amount 120 của O1. Delete v4 lặp sau restart không gỡ thêm 120 lần nữa. Tombstone không tạo một lần gỡ amount nữa.

Với bài nhỏ, tính tổng từ active_orders giúp tránh thêm một state tổng phải giữ nhất quán với marker.

## 5. Thuật toán xử lý delete và tombstone

### 5.1 Chuẩn hóa record có nội dung

Trong bài:

```text
upsert O1 v3 amount 120
→ candidate {version:3, is_deleted:false, amount:120}

delete O1 v4
→ candidate {version:4, is_deleted:true, amount:null}
```

Tombstone không được chuyển thành candidate có version. Nó được xử lý ở nhánh riêng.

| Tình huống | Quyết định |
| --- | --- |
| Chưa có state, candidate hợp lệ | Ghi trạng thái mới |
| Candidate version cao hơn | Thay trạng thái |
| Candidate version thấp hơn | Bỏ qua stale |
| Cùng version, cùng nội dung logic | Bỏ qua duplicate |
| Cùng version, khác nội dung logic | Báo conflict |
| Value null có key hợp lệ | Xử lý tombstone, giữ state phiên bản hiện có |
| Upsert/delete thiếu version | Lỗi hợp đồng, không tự tạo version |

Nội dung logic để so cùng version gồm khóa, loại trạng thái live/deleted và amount chuẩn hóa. Offset, thời điểm giao nhận hoặc run_id khác nhau không biến cùng một trạng thái nghiệp vụ thành nội dung mới.

### 5.2 Mã giả

```text
handle(record):
    validate transport metadata and key

    if record.value is null:
        account for tombstone at transport layer
        keep current business-version state unchanged
        return TOMBSTONE_HANDLED

    candidate = decode, map and validate upsert/delete

    atomically for candidate.order_id:
        current = read durable version state

        if current is absent:
            store candidate
            return APPLIED_NEW_KEY

        if candidate.version > current.version:
            replace current with candidate
            return APPLIED_NEWER

        if candidate.version < current.version:
            return STALE_IGNORED

        if candidate.logical_content == current.logical_content:
            return DUPLICATE_IGNORED

        record a durable conflict
        return CONFLICT
```

Thao tác đọc–so sánh–ghi phải nguyên tử theo khóa. Nếu task A đọc O1 v3, task B ghi delete v4 rồi task A ghi v3 không điều kiện, marker vẫn có thể bị mất dù mã có một câu if so version.

Cần dùng khả năng thật của sink: giao dịch/khóa, conditional write hoặc cơ chế tương đương. Trường hợp hai task cùng tạo khóa mới cũng cần khóa duy nhất và xử lý race.

### 5.3 Bỏ qua nghiệp vụ vẫn phải xử lý record vận chuyển

Tombstone không thay trạng thái nghiệp vụ trong hợp đồng này. Consumer vẫn cần:

- Xác định đúng key và loại record.
- Hoàn tất quyết định theo chính sách audit/transport.
- Cho phép tiến độ đi qua record sau khi các điều kiện bền vững đạt.
- Phản ánh record trong trace thực hành.

Nếu chỉ cập nhật offset khi amount thay đổi, consumer có thể bị kẹt ở tombstone, duplicate hoặc stale.

Việc consumer không sửa order_state khi thấy tombstone không ngăn Kafka cleaner dọn log. Cleaner xử lý dữ liệu topic theo cấu hình của broker, không chờ một ứng dụng xác nhận đã xóa marker database.

### 5.4 Vì sao không xóa marker khi xử lý null value?

Giả sử sau p0/12 state là O1 v4/deleted. Một thuật toán sai xử lý p0/13 bằng cách xóa hàng order_state:

```text
p0/12: lưu O1 DEL@v4
p0/13: xóa mọi state O1
p0/14: không còn state → chấp nhận O1 v3/120 như khóa mới
```

Kết quả là O1 xuất hiện trở lại. Xóa active row có thể đúng với người dùng, nhưng xóa luôn bằng chứng version làm thay đổi khả năng chống bản cũ.

Không giải quyết bằng cách gán version tombstone là “vô hạn”. Một version bịa có thể chặn cả thay đổi hợp lệ trong tương lai. Cần giữ version đã được nguồn/hợp đồng cung cấp.

### 5.5 Tombstone không có marker trước đó

Trong fixture, delete v4 đứng trước tombstone cùng partition và được xử lý đúng thứ tự. Nếu một đích mới chỉ nhận tombstone mà không có state:

- Có thể ghi nhận record transport đã xử lý.
- Không thể suy version 4 từ null value.
- Không được kết luận lịch sử nghiệp vụ đã đầy đủ.
- Cần quy trình bootstrap, snapshot hoặc đối soát thích hợp.

Một state cache thuần túy theo thứ tự append có thể xóa key khi nhận tombstone. Nhưng hợp đồng max-version của bài còn cần chặn replay một phiên bản cũ được append sau đó. Hai hợp đồng có thể dùng cùng key nhưng yêu cầu state khác nhau.

## 6. Compaction bảo toàn điều gì trong trường hợp này?

Kafka compaction rút gọn theo key **trong một partition**, duy trì thứ tự và offset của record còn lại. Nó chạy nền; không phải mọi bản cũ đều biến mất ngay. Cleaner không chọn version lớn nhất bên trong payload. Xem [Kafka: thiết kế log compaction](https://kafka.apache.org/44/design/design/).

Đây là lý do phải tách hai phép chọn:

```text
“Record được append sau cùng cho key O1”
và
“Trạng thái nghiệp vụ có version cao nhất của O1”
```

Với fixture:

```text
p0/12 → delete, business version 4
p0/13 → value null
p0/14 → upsert, business version 3
```

Record sau cùng là upsert v3. Trạng thái nghiệp vụ được sink chấp nhận vẫn là deleted v4.

### 6.1 Bản cũ sau tombstone có nghĩa gì với log?

Tombstone không phải rào chắn cấm mọi value sau đó cho cùng key. Một value được append sau tombstone có thể trở thành giá trị cuối của key theo hợp đồng log.

Trong nhiều ứng dụng, tạo lại một key sau xóa là hợp lệ. Nhưng fixture quy định p0/14 là bản nghiệp vụ cũ phát lại, không phải một lần tái tạo O1 hợp lệ. Broker không tự biết sự khác nhau này.

Vì thế không trông chờ cấu hình compaction ngăn O1 v3. Lớp hiểu version phải quyết định và giữ bằng chứng.

### 6.2 Một hình dạng log sau dọn có thể thiếu marker v4

Nếu lịch sử trước p0/14 không còn trong nguồn đang đọc, một đích rỗng có thể chỉ thấy:

```text
O1 v3 upsert 120
```

Nó không thể suy từ record này rằng từng có delete v4. Đây là giới hạn thông tin, không phải lỗi có thể sửa bằng một câu if trong consumer.

Một sink đã có marker v4 vẫn có thể bỏ qua v3. Một sink mới không có marker không có cùng căn cứ. Vì vậy, phải ghi rõ bài dựng lại bắt đầu từ nguồn nào và state nào.

### 6.3 Raw topic và changelog trạng thái chuẩn

Một kiến trúc có thể tách:

```mermaid
flowchart LR
    R[Raw CDC có lịch sử và lineage] --> M[Merge theo business version]
    M --> S[order_state có marker phiên bản]
    S --> A[active_orders]
    M --> C[Changelog trạng thái đã chấp nhận]
    R --> H[Archive có manifest]
```

Nếu M bỏ qua upsert O1 v3, nó không xuất record đó như trạng thái hiện hành hợp lệ vào C. Với thiết kế giữ marker, C có thể biểu diễn O1 bằng value không null:

```json
{"version":4,"is_deleted":true,"amount":null}
```

Value trên vẫn có nội dung nên có thể giữ version 4 theo hợp đồng trạng thái. Nó khác Kafka tombstone.

Nếu C cũng được thiết kế phát tombstone và dọn hết marker, phải có phương án riêng bảo vệ bootstrap/replay; không mặc định cả hai mục tiêu cùng được đáp ứng.

Một changelog chuẩn vẫn cần bảo vệ thứ tự ghi, partitioning, writer cũ và công bố. Không chỉ đặt tên topic là “current” rồi coi nó đã có bảo đảm max-version.

## 7. Thời hạn tombstone và thời hạn marker là hai chính sách

Trong Kafka, `delete.retention.ms` liên quan thời gian giữ tombstone của compacted topic và điều kiện hoàn tất quét để còn thấy dấu xóa. Nếu dùng cả `compact` và `delete`, việc xóa segment theo tuổi/dung lượng vẫn áp dụng cho phần log được giữ. Xem [Kafka: cleanup policy và delete.retention.ms](https://kafka.apache.org/44/configuration/topic-configs/).

Các cấu hình đó không tự đặt TTL cho marker trong database của ứng dụng.

| Đối tượng | Chủ thể quản lý | Câu hỏi cần trả lời |
| --- | --- | --- |
| Kafka tombstone | Chính sách topic/cleaner | Consumer còn quan sát dấu xóa trong quá trình đọc không? |
| Marker O1 v4 tại sink | Ứng dụng và kho state | Version cũ còn có thể được phát lại từ đâu? |
| Raw archive | Nền tảng lưu trữ dữ liệu | Có đủ input để tái dựng lịch sử/marker không? |
| Snapshot state | Quy trình tạo snapshot | Marker có nằm trong ảnh nhất quán kèm frontier không? |

Không gán một con số retention chính xác cho bài vì đề không cung cấp tốc độ, tải dọn hoặc thời gian phục hồi. Khi làm thật, phải đo thời gian bootstrap và xem phần dữ liệu thực còn đọc được.

### 7.1 Dựng từ rỗng và tiếp tục state cũ khác nhau

Giả sử một topic trạng thái hợp lệ không còn key O1 sau khi dấu xóa được dọn:

- Dựng một map rỗng có thể để O1 vắng mặt.
- Một database cũ còn O1 live không tự xóa O1 chỉ vì một lần đọc không thấy key.
- Một database theo max-version còn phải chống stale upsert được phát lại từ đường khác.

Đừng coi việc quét không thấy một khóa trong vài phút là bằng chứng phải xóa khóa đó ở đích cũ. Chỉ sau một ảnh đầy đủ có frontier và hợp đồng đối soát rõ mới có thể kết luận theo tập khóa.

### 7.2 Điều kiện trước khi dọn marker

Xem ít nhất:

1. Mọi đường online, retry, archive và backfill có thể phát lại dữ liệu cũ tới đâu?
2. Có snapshot/changelog chuẩn nào giữ thông tin tương đương không?
3. Có ranh giới epoch hoặc thế hệ nguồn ngăn dữ liệu cũ không?
4. Tái sử dụng order_id tạo danh tính mới hay tiếp tục cùng dãy version?
5. Writer cũ còn quyền ghi vào scope không?
6. Nếu marker bị dọn nhầm, có thể dựng lại từ nguồn nào?

Trong bài, giữ O1 marker v4 suốt cả ba lần chạy và lúc đối soát. Không thêm bước TTL ngoài dữ kiện.

## 8. Phục hồi khi đích đã ghi xóa nhưng checkpoint còn cũ

Cần phân biệt:

- **P:** next offset theo các record đã xử lý bền vững ở lần chạy hiện tại.
- **C:** next offset đã lưu và dùng khi restart.
- **Vị trí của poll:** có thể tiến trước phần ứng dụng thực sự hoàn tất.

KafkaConsumer phân biệt vị trí đọc hiện tại với vị trí đã commit. Vị trí next được dùng để tiếp tục; ứng dụng cần chọn mốc sau phần đã xử lý đúng. Xem [KafkaConsumer: offsets và consumer position](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html).

### 8.1 Trước điểm dừng

Sau ba dòng đầu:

```text
O1=v3/120; O2=v2/75
Tổng=195
P=C=(12,21)
```

Sau ghi O3 và delete O1, trước cập nhật C:

```text
O1=DEL@v4; O2=v2/75; O3=v1/40
Active tổng=115
P=(13,22)
C=(12,21)
```

C là vector theo partition, không phải một offset chung. Record O3 đã ghi và delete đã ghi sẽ được đọc lại sau restart.

### 8.2 Sau restart

P được đặt về C theo điểm đọc khôi phục, còn state đích giữ phần đã commit. Theo thứ tự fixture, xử lý lại O3 p1/21 rồi delete p0/12.

- O3 v1/40 trùng state: không thêm đơn lần nữa.
- Delete O1 v4 trùng marker: không trừ tổng nữa.
- Tombstone p0/13: giữ marker v4.
- Upsert O1 v3 p0/14: stale, không tạo active row.
- O2 v3/90 p1/22: áp dụng thay 75 bằng 90.

Đó là idempotency theo nội dung nghiệp vụ, không cần giả vờ record vận chuyển chưa từng được đọc.

### 8.3 Tiến độ phải đi qua record không thay amount

Một record được bỏ qua đúng vì duplicate/stale hoặc được xử lý như tombstone vẫn có quyết định. Sau khi hoàn tất theo giao thức, P có thể tiến qua nó.

Ngược lại, một record cùng version nhưng khác nội dung không phải bản lặp an toàn. Cần chính sách conflict; không tự commit vượt qua rồi báo mọi dữ liệu đúng.

Nếu xử lý song song, chỉ lưu frontier sau đoạn đã hoàn tất liên tục của từng partition. Không dùng max offset của task đã xong khi record nhỏ hơn còn đang ghi.

### 8.4 Chọn điểm lỗi có bằng chứng

Điểm dừng của đề yêu cầu:

```text
O3 đã commit
delete O1 v4 đã commit
C vẫn là (12,21)
```

Đặt failpoint sau khi kiểm tra commit, trước ghi C. Một lệnh dừng sạch có thể lưu checkpoint mới và làm mất tình huống cần kiểm tra. Nếu failpoint không được chạm, không báo đã chứng minh ca restart.

Khi crash, không nạp snapshot cũ đè lên state đích. Khi rebuild, dùng một đích mới bắt đầu từ snapshot. Hai quy trình có trạng thái đầu khác nhau.

## 9. Kiểm chứng trên môi trường thực hành

### 9.1 Các bước trước khi chạy

- Nạp đúng snapshot và ghi checksum/manifest nếu có.
- Ghi nhận phạm vi log p0 [10,15), p1 [20,23).
- Kiểm tra mapping cho upsert/delete/tombstone.
- Cô lập ba scope continuous/restart/rebuild.
- Kiểm tra nguồn fixture còn đủ tám record; không để cleaner làm mất record trước ca mô phỏng.
- Ghi rõ nơi giữ C và nơi giữ marker.
- Tắt hoặc cô lập tác động ngoài không thuộc bài thực hành.

### 9.2 Quan sát marker bằng SQL

```sql
SELECT order_id, version, is_deleted, amount
FROM order_state
WHERE order_id = 'O1';

SELECT order_id, version, amount
FROM active_orders
ORDER BY order_id;

SELECT COUNT(*) AS active_count, SUM(amount) AS total_amount
FROM active_orders;
```

Điều cần chứng minh là O1 có marker v4 và không có trong active; O2/O3 đúng nội dung. Count/sum chỉ bổ sung, không thay so sánh từng hàng.

### 9.3 Audit đúng tầng

Có thể giữ audit quyết định:

```text
run_id, attempt
source_identity, partition, offset
order_id
record_kind: versioned_change | tombstone
business_version: giá trị thật hoặc null
decision: applied | duplicate | stale | tombstone | conflict
state_version_before, state_version_after
saved_frontier_reference
```

Tombstone có business_version null trong audit nhưng state_version_after vẫn có thể là 4. Hai cột không mâu thuẫn: một cột mô tả record, cột kia mô tả state được giữ.

Không ghi một value giả vào audit để làm tombstone trông như delete v4. Có thể tham chiếu marker hiện có nhưng phải giữ nguồn gốc hai loại thông tin.

### 9.4 Mức kết luận cần phù hợp bằng chứng

- Trace bằng tay chứng minh cách áp dụng quy tắc trên dữ kiện.
- Mô phỏng in-memory chứng minh triển khai thuật toán trong phạm vi mô phỏng.
- Kafka/database thật cùng failpoint mới kiểm tra connector, commit và restart của môi trường đó.
- Compaction drill riêng kiểm tra hình dạng log sau cleaner, không tự chứng minh đầy đủ nghiệp vụ.

Lưu cấu hình, phiên bản công cụ và artifact tương ứng. Bài học không khẳng định các bài thử đó đã được chạy.

## 10. Bài tập và hồ sơ cần nộp

Làm các bài trước khi xem phần tự đối chiếu ở mục 11. Giữ nguyên tám dòng của phat-lai-cdc cho trace chính; các biến thể là ca riêng.

### Bài 1 — Nhận diện đúng loại thông điệp

Với mỗi trường hợp sau, cho biết có phải Kafka tombstone không và có thể suy version xóa từ nó không:

a. Key O1, toàn bộ value null.

b. Key O1, value là envelope có `op=d` và `after=null`.

c. Key O1, value là `{"amount":null}`.

d. Key O1, value chứa `{"version":4,"is_deleted":true,"amount":null}`.

e. Key O1, value là byte array dài 0.

Nêu thứ tự kiểm tra null/giải mã phù hợp trong adapter.

### Bài 2 — Trace liên tục theo fixture

Từ snapshot ban đầu, lập bảng cho đủ tám dòng:

- Trạng thái trước/sau của khóa.
- Apply/duplicate/stale/tombstone và lý do.
- Các khóa hoạt động cùng amount.
- Tổng active.
- P sau mỗi dòng.
- C sau mốc lưu dòng 3 và mốc hoàn tất.

Chỉ ra chính xác dòng làm O1 rời active và dòng nào không được xóa marker.

### Bài 3 — Crash rồi nhận lại delete

Thực hiện điểm dừng đã cho:

a. Viết state đầy đủ, active view, P và C ngay trước dừng.

b. Restart từ C, giữ state đã commit và lập bảng từng record được xét tiếp.

c. Giải thích vì sao delete lặp không làm tổng từ 115 giảm thêm 120.

d. Giải thích vì sao tombstone có version rỗng nhưng state O1 vẫn có version 4.

### Bài 4 — Compaction và khả năng dựng lại

Giả sử phần raw log còn đọc được cho O1 chỉ có upsert v3 tại p0/14; một đích mới không có marker.

a. Cleaner có vi phạm quy tắc max-version của ứng dụng không?

b. Có thể dựng lại O1 deleted v4 chỉ từ record còn lại không?

c. Đề xuất hai nguồn hoặc artifact bổ sung để phục hồi đúng.

d. Vì sao việc tăng retention sau khi delete đã mất không tự giải quyết thiếu thông tin?

### Bài 5 — Xung đột và key được tái sử dụng

Tách khỏi fixture chính, xét hai ca:

- Sau O2 v3/90, nhận O2 v3/91.
- Sau O1 deleted v4, hệ thống thật muốn tạo một đơn mới dùng lại tên O1.

a. Ca đầu phải xử lý thế nào?

b. Ca sau cần làm rõ điều gì về danh tính và version?

c. Vì sao xóa marker ở tombstone rồi coi mọi upsert tiếp theo là một đơn mới không đủ?

### Bài 6 — Mapping và bằng chứng Debezium

Trong môi trường thử được phép dùng, thu một record thật và nộp:

- Connector/version/converter/SMT liên quan.
- Key, value, topic/partition/offset với thông tin nhạy cảm đã che phù hợp.
- Bảng mapping sang order_id, op, version, amount.
- Cách phân biệt delete envelope và tombstone.
- Bằng chứng version xóa hoặc tuyên bố rõ phần chưa có.
- Giới hạn khi áp dụng fixture.

Không tự tạo một object JSON rồi gọi là record thật đã thu.

### Bài 7 — Đánh giá kết luận phục hồi

Một nhóm báo:

```text
Đọc hết cả hai partition; next=(15,23).
Tổng active=130.
Consumer không còn lỗi.
Vì vậy delete và tombstone đều đã được xử lý đúng.
```

Nêu những bằng chứng còn thiếu. Đưa ra tiêu chí để continuous, restart và rebuild được coi tương đương theo hợp đồng của bài.

## 11. Tự đối chiếu và hướng dẫn đáp án

Các bảng dưới đây được suy ra từ dữ kiện. Chúng không phải log của một lần chạy Kafka/Debezium thật.

Ký hiệu:

- `v2/100`: version 2, live, amount 100.
- `DEL@v4`: version 4, deleted, amount null.
- `—`: chưa có state.
- P/C viết theo thứ tự `(p0,p1)`.
- Tổng chỉ tính active orders.

### 11.1 Đáp án Bài 1: value null nằm ở tầng nào?

a. Là Kafka tombstone nếu có key hợp lệ và value thật sự null ở cấp record. Không thể suy version 4 chỉ từ nó.

b. Không phải tombstone chỉ vì after null. Toàn bộ envelope vẫn có nội dung; cần đọc hợp đồng để lấy được version xóa nếu có.

c. Không phải tombstone. Nó là object có trường amount null; có thể không hợp lệ với upsert của bài.

d. Không phải tombstone. Đây có thể là một marker ứng dụng đã được serialize thành value không null. Version 4 xuất hiện trong value nhưng độ tin cậy còn phụ thuộc nguồn và hợp đồng.

e. Không mặc định là tombstone. Value dài 0 khác null; không tự chuyển lỗi giải mã thành thao tác xóa.

Adapter kiểm tra null ở cấp record trước. Nếu value không null, giải mã theo định dạng rồi phân loại thao tác, kiểm tra cấu trúc và ngữ nghĩa.

### 11.2 Đáp án Bài 2: chạy liên tục

Ban đầu:

```text
O1=v2/100; O2=v1/60; O3=—
active tổng=160
P=(10,20)
C khởi đầu của run fixture=(10,20)
```

Bảng dùng lịch C lưu sau dòng 3 và sau hoàn tất để dễ đối chiếu với ca restart.

| Dòng | Record | State khóa trước → sau | Quyết định và lý do | Active sau dòng | Tổng | P | C |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | p0/10 O1 v2 upsert 100 | O1 v2/100 → v2/100 | Duplicate: trùng snapshot cùng version/nội dung | O1=100, O2=60 | 160 | (11,20) | (10,20) |
| 2 | p1/20 O2 v2 upsert 75 | O2 v1/60 → v2/75 | Apply: version 2 cao hơn 1 | O1=100, O2=75 | 175 | (11,21) | (10,20) |
| 3 | p0/11 O1 v3 upsert 120 | O1 v2/100 → v3/120 | Apply: version 3 cao hơn 2 | O1=120, O2=75 | 195 | (12,21) | (12,21) |
| 4 | p1/21 O3 v1 upsert 40 | O3 — → v1/40 | Apply: khóa mới hợp lệ | O1=120, O2=75, O3=40 | 235 | (12,22) | (12,21) |
| 5 | p0/12 O1 v4 delete | O1 v3/120 → DEL@v4 | Apply: version xóa 4 cao hơn 3 | O2=75, O3=40 | 115 | (13,22) | (12,21) |
| 6 | p0/13 O1 tombstone | O1 DEL@v4 → DEL@v4 | Tombstone: giữ nguyên marker phiên bản | O2=75, O3=40 | 115 | (14,22) | (12,21) |
| 7 | p0/14 O1 v3 upsert 120 | O1 DEL@v4 → DEL@v4 | Stale: v3 thấp hơn v4 dù offset cao hơn | O2=75, O3=40 | 115 | (15,22) | (12,21) |
| 8 | p1/22 O2 v3 upsert 90 | O2 v2/75 → v3/90 | Apply: thay 75 bằng 90 | O2=90, O3=40 | 130 | (15,23) | (15,23) sau lưu cuối |

Dòng 5 làm O1 rời active view. Dòng 6 không được xóa marker. Dòng 7 là phép thử cho giá trị của marker đó.

Các tổng được kiểm tra:

```text
Snapshot: 100 + 60 = 160
Sau dòng 3: 120 + 75 = 195
Sau O3: 120 + 75 + 40 = 235
Sau delete O1: 75 + 40 = 115
Sau O2 v3: 90 + 40 = 130
```

Một lịch commit dày hơn có thể phù hợp trong hệ thống thật; ca restart của đề vẫn phải giữ C=(12,21) tại điểm dừng đã yêu cầu.

### 11.3 Đáp án Bài 3: ngay trước dừng

Sau hai ghi bền vững kể từ checkpoint:

```text
order_state:
O1 = {version:4, is_deleted:true, amount:null}
O2 = {version:2, is_deleted:false, amount:75}
O3 = {version:1, is_deleted:false, amount:40}

active_orders:
O2=75
O3=40

total=115
P=(13,22)
C=(12,21)
```

Khi restart, P khởi đầu từ C=(12,21). Order_state giữ nguyên như trên.

Theo thứ tự dòng fixture, phần đọc lại được xét là O3 p1/21 rồi delete O1 p0/12, sau đó tombstone, stale upsert và O2 mới. Không sắp cả hai partition thành một dãy offset chung.

| Lượt sau restart | Record | State trước → sau | Quyết định và lý do | Active | Tổng | P | C |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | p1/21 O3 v1/40 | O3 v1/40 → v1/40 | Duplicate: đã commit trước crash | O2=75, O3=40 | 115 | (12,22) | (12,21) |
| 2 | p0/12 O1 delete v4 | O1 DEL@v4 → DEL@v4 | Duplicate delete: cùng version và trạng thái | O2=75, O3=40 | 115 | (13,22) | (12,21) |
| 3 | p0/13 O1 tombstone | O1 DEL@v4 → DEL@v4 | Tombstone: không có version mới, giữ marker | O2=75, O3=40 | 115 | (14,22) | (12,21) |
| 4 | p0/14 O1 upsert v3/120 | O1 DEL@v4 → DEL@v4 | Stale: 3 thấp hơn marker 4 | O2=75, O3=40 | 115 | (15,22) | (12,21) |
| 5 | p1/22 O2 upsert v3/90 | O2 v2/75 → v3/90 | Apply: version cao hơn | O2=90, O3=40 | 130 | (15,23) | (15,23) sau lưu cuối |

Delete lặp không tạo chuyển trạng thái từ live sang deleted nữa nên tổng không giảm thêm. Tombstone có version rỗng trong input, nhưng state_version của O1 vẫn là 4 được giữ từ delete trước đó.

Bốn lượt đầu đều có xử lý hợp lệ dù không đổi amount. Chỉ lượt cuối làm tổng từ 115 thành 130.

### 11.4 Dựng lại từ snapshot ban đầu

Tạo đích mới rỗng và nạp đúng snapshot:

```text
O1=v2/100
O2=v1/60
```

Áp dụng toàn bộ tám dòng cho trace logic giống continuous. Kết quả cuối:

```text
order_state:
O1=DEL@v4
O2=v3/90
O3=v1/40

active_orders:
O2=v3/90
O3=v1/40

total=130
next=(15,23)
```

So sánh ba lần chạy:

| Chỉ tiêu | Continuous | Crash/restart | Rebuild |
| --- | --- | --- | --- |
| O1 trong active | Không | Không | Không |
| Marker O1 | Version 4, deleted | Version 4, deleted | Version 4, deleted |
| O2 | v3/90 | v3/90 | v3/90 |
| O3 | v1/40 | v1/40 | v1/40 |
| Số đơn active | 2 | 2 | 2 |
| Tổng active | 130 | 130 | 130 |
| Next p0 | 15 | 15 | 15 |
| Next p1 | 23 | 23 | 23 |

Audit của restart có thêm lần xét O3 và delete, nhưng trạng thái nghiệp vụ không đổi vì chúng được nhận diện là duplicate.

Không cần trace vận hành byte-for-byte giống nhau để coi kết quả nghiệp vụ tương đương. Cần đúng trạng thái, marker, phạm vi và chính sách đã định.

### 11.5 Đáp án Bài 4: compaction và giới hạn thông tin

a. Cleaner không có hợp đồng chọn business version lớn nhất. Nó không “vi phạm max-version” vì quy tắc đó do ứng dụng thực thi.

b. Không thể suy delete v4 từ một upsert v3 đơn lẻ và đích rỗng không marker.

c. Có thể dùng raw archive chứa delete v4 và các record cần thiết; hoặc snapshot/changelog trạng thái chuẩn có marker, kèm tail và frontier nhất quán. Một nguồn thẩm quyền khác cũng có thể hỗ trợ đối soát nếu cung cấp đúng ảnh/phiên bản.

d. Tăng retention chỉ ảnh hưởng chính sách giữ từ thời điểm áp dụng; nó không tự tạo lại thông tin đã bị dọn.

Đây là lý do một pipeline có current state đúng không tự chứng minh topic raw compacted sẽ dựng lại được cùng kết quả.

### 11.6 Đáp án Bài 5: xung đột và danh tính

a. O2 v3/91 khác nội dung O2 v3/90 ở cùng version: báo conflict, giữ bằng chứng, không ghi đè tùy thứ tự nhận.

b. Cần xác định đây là cùng thực thể tiếp tục dãy version hay một thực thể mới trùng tên hiển thị. Nếu cùng danh tính và hợp đồng cho tái tạo, một version mới lớn hơn 4 có thể được xử lý theo quy tắc đã thỏa thuận. Nếu là danh tính mới, cần key/epoch phân biệt.

c. Xóa marker khiến không phân biệt stale replay v3 với một lần tạo mới hợp lệ. Bản cũ có thể đi vào đích như thể chưa có lịch sử xóa.

Một hệ thống cần quy tắc lifecycle rõ; tombstone không tự định nghĩa lifecycle nghiệp vụ.

### 11.7 Hướng dẫn Bài 6: bài tích hợp Debezium

Bài nộp đạt về bằng chứng khi:

- Có record thật và metadata thật, ghi rõ phần đã che.
- Phân biệt key, value Kafka và các trường bên trong envelope.
- Mapping dựa vào cấu hình/connector thực tế.
- Xác định chính xác null value và không chỉ kiểm tra after null.
- Version nghiệp vụ, đặc biệt version xóa, được truy về một nguồn có hợp đồng.
- Trường chưa có được đánh dấu chưa có, không tự điền.
- Có đối chiếu với quy tắc fixture và giới hạn của môi trường.

Một record upsert thật chưa đủ chứng minh hình dạng delete/tombstone thật. Nếu chỉ thu được một loại, ghi rõ phạm vi bằng chứng và phần chưa thử. Không biến ví dụ minh họa thành lời khẳng định đã quan sát.

### 11.8 Đáp án Bài 7: bằng chứng còn thiếu

Next=(15,23) và tổng 130 chưa đủ. Cần thêm:

- Input đúng snapshot và tám dòng, phạm vi nguồn còn đủ.
- State cuối của từng khóa: O2 v3/90, O3 v1/40.
- O1 không có trong active nhưng marker deleted v4 vẫn có.
- Quyết định cho p0/12, p0/13 và p0/14.
- C trước crash vẫn (12,21), state trước crash đã commit.
- Trace replay chứng minh O3/delete được bỏ qua đúng, tombstone giữ marker.
- Bằng chứng lưu C cuối sau khi xử lý bền vững.
- Kết quả continuous/rebuild trên các scope độc lập.
- Lỗi xung đột/chất lượng còn mở và giới hạn thực hành.

Lag chỉ bằng 0 nếu end_next đo được cũng là 15 và 23:

```text
lag[p0] = 15 - 15 = 0
lag[p1] = 23 - 23 = 0
```

Một thuật toán làm O1 sống lại vẫn có thể đọc tới cuối. Với O1=120, O2=90, O3=40, tổng sẽ sai thành 250. Nhưng ngay cả khi một sai lệch khác tình cờ làm tổng trở về 130, kiểm tra từng khóa và marker vẫn phát hiện vấn đề.

## 12. Mẫu biên bản thực hành

```text
Practice context: phat-lai-cdc
Run mode:
Snapshot/source identity:
Input ranges: p0 [10,15), p1 [20,23)
Connector/adapter/merge versions:
Sink schema và cơ chế atomic compare-and-write:
Nơi giữ marker version:
Nơi giữ C và cách seek khi restart:

C sau ba dòng đầu:
State ngay trước crash:
Bằng chứng O3 và delete O1 đã commit:
Bằng chứng C chưa được cập nhật:
Các record được đọc lại:

State cuối O1/O2/O3:
Active view và tổng:
P/C/end_next khi đối soát:
Bằng chứng p0/13 không xóa marker:
Quyết định cho p0/14:
So sánh với continuous/rebuild:

Nếu có compaction drill:
Cấu hình topic và phạm vi đã quan sát:
Record còn đọc được trước/sau cleaner:
Nguồn bổ sung để dựng lại max-version:
Giới hạn và lỗi chưa giải quyết:
```

Kết luận của biên bản cần nói rõ đã chứng minh thuật toán trên fixture, đã kiểm tra commit/restart thực hay đã diễn tập compaction. Các mức bằng chứng đó bổ sung cho nhau và không tự thay thế nhau.
