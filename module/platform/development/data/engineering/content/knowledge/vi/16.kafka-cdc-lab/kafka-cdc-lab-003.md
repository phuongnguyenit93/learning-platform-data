# Dựng lại bảng đích khi log phát lại sự kiện trùng với biên snapshot

Một snapshot có thể đã chứa giá trị mà luồng CDC sắp gửi lại. Ngoài ra, sink có thể đã ghi thay đổi nhưng consumer chưa lưu vị trí đọc tiếp. Cả hai tình huống đều làm dữ liệu xuất hiện lần nữa khi phục hồi.

Để dựng lại bảng đích đúng, phải phân biệt **phiên bản nghiệp vụ của từng khóa** với **vị trí vận chuyển trong từng partition**. Bản ghi có offset cao hơn vẫn có thể chứa phiên bản nghiệp vụ cũ hơn. Việc xóa cũng cần để lại đủ thông tin kiểm soát để dữ liệu cũ không tạo lại một đơn đã xóa.

Bài thực hành dùng tình huống **phat-lai-cdc — Khôi phục đơn hàng ở ranh giới snapshot và log**. Các bản ghi là dữ liệu mô phỏng sau bước chuyển đổi từ nguồn. Khi thực hành với Debezium, người học cần lưu thông điệp thật trong môi trường thử và giải thích ánh xạ; không coi CSV dưới đây là envelope nguyên bản của connector.

Sau bài học, bạn có thể:

- Xử lý sự kiện trùng với snapshot bằng quy tắc phiên bản theo từng khóa.
- Phân biệt upsert thay thế, delete nghiệp vụ và Kafka tombstone.
- Lưu vị trí đọc kế tiếp theo từng partition và mô tả trạng thái khi sink đi trước checkpoint.
- Phục hồi sau khi ghi đích nhưng chưa cập nhật tiến độ mà không làm sống lại khóa đã xóa.
- Đối chiếu một lần chạy liên tục, một lần crash/restart và một lần dựng lại từ snapshot ban đầu.

## 1. Mục tiêu và phạm vi bài thực hành

Bảng đích biểu diễn **trạng thái hiện hành của đơn hàng**, không phải bảng cộng dồn mọi sự kiện. Một upsert chứa giá trị thay thế của đơn. Nếu O2 đổi amount từ 60 thành 75, giá trị mới là 75; không cộng thành 135.

Bài có hai loại kết quả cần kiểm tra:

1. **Trạng thái nghiệp vụ:** khóa nào còn hoạt động, version và amount của chúng.
2. **Trạng thái phục hồi:** phiên bản xóa được giữ ở đâu, vị trí đọc tiếp của từng partition và điểm đã lưu bền vững.

Chỉ kiểm tra tổng amount là chưa đủ. Hai tập đơn sai có thể có tổng trùng nhau; bảng hoạt động đúng cũng chưa chứng minh marker xóa còn tồn tại để chống dữ liệu cũ.

### 1.1 Điều kiện của bộ dữ liệu

- Khóa nghiệp vụ trong bài là `order_id`.
- `version` tăng theo từng đơn, độc lập với Kafka offset.
- Upsert mang ảnh thay thế đầy đủ của các trường thuộc bài.
- Cùng version và cùng nội dung được bỏ qua như một lần lặp hợp lệ.
- Cùng version nhưng khác nội dung phải báo xung đột.
- Version thấp hơn trạng thái đã chấp nhận bị bỏ qua.
- Delete có version; version đó tiếp tục được giữ sau khi đơn không còn trong bảng hoạt động.
- Tombstone có value rỗng ở cấp thông điệp, không có version nghiệp vụ mới.
- Đọc theo đúng thứ tự dòng của bộ dữ liệu để lập trace thực hành.
- Offset chỉ so sánh trong cùng partition.

Bài không quy định đơn vị tiền của `amount`. Các số và tổng được giữ nguyên theo đề; không tự gán VND, nghìn đồng hoặc một đơn vị khác.

Nếu hệ thống thật có nhiều tenant hoặc nhiều bảng nguồn, khóa cần bao gồm phạm vi danh tính thích hợp. Không suy từ ví dụ rằng `order_id` luôn duy nhất trên mọi hệ thống.

### 1.2 Các điều kiện không được mặc định

Bài cung cấp snapshot và phần log để kiểm tra thuật toán. Nó không tự chứng minh:

- Snapshot thật đã nhất quán với log nguồn.
- Connector thật luôn cung cấp cột version nghiệp vụ.
- Kafka tombstone có đủ thông tin để tạo một version xóa mới.
- Một compacted topic còn giữ mọi record cần cho bài replay.
- Consumer-group offset, checkpoint của engine và bảng đích cùng nằm trong một giao dịch.

Khi chuyển sang triển khai, phải chứng minh riêng những điều kiện đó.

## 2. Hiểu ba trục thông tin

| Trục | Ví dụ | Dùng để làm gì |
| --- | --- | --- |
| Danh tính nghiệp vụ | order_id=O1 | Tìm trạng thái của đúng đơn |
| Phiên bản nghiệp vụ | O1 version 4 | Quyết định thay đổi mới hơn hay cũ hơn cho O1 |
| Vị trí vận chuyển | partition 0, offset 12 | Đọc lại và theo dõi tiến độ trong partition đó |

Offset 20 của partition 1 không “mới hơn” offset 12 của partition 0 theo một thứ tự chung. Hai con số thuộc hai dãy vị trí khác nhau.

Ngay trong partition 0, offset 14 chứa O1 version 3, còn offset 12 chứa delete version 4. Offset 14 được ghi vào topic sau nhưng dữ liệu nghiệp vụ của nó cũ hơn.

### 2.1 Vị trí đọc tiếp khác offset cuối đã xử lý

Kafka consumer lưu vị trí kế tiếp. Sau khi hoàn tất record offset 11 của partition 0, vị trí tiếp theo của phần log liên tiếp trong bài là 12. Consumer cũng phân biệt vị trí hiện tại với vị trí đã commit dùng khi khởi động lại. Offset trong Kafka không luôn liên tiếp ở mọi loại log. Xem [KafkaConsumer: offsets và consumer position](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html).

Trong trace của bài, mọi offset được liệt kê ở mỗi partition là liên tiếp. Ta dùng `offset + 1` để ghi mốc kế tiếp sau từng record.

Cần phân biệt thêm:

- **P — processed next:** vị trí kế tiếp theo những record đã hoàn tất xử lý bền vững ở lần chạy đang xét.
- **C — saved next:** vị trí kế tiếp đã lưu bền vững để chọn điểm bắt đầu khi restart.
- **Vị trí poll của thư viện:** có thể đã tiến sau một batch được lấy về, dù ứng dụng chưa hoàn tất từng record.

Các bảng trong bài dùng P và C, không coi vị trí sau `poll()` là bằng chứng đã ghi đích xong.

### 2.2 Upsert, delete và tombstone

| Loại | Nội dung bài cung cấp | Tác động lên trạng thái |
| --- | --- | --- |
| Upsert | Khóa, version, amount | Thay ảnh hiện hành nếu version cao hơn |
| Delete | Khóa, version, amount trống | Ghi trạng thái đã xóa ở version đó |
| Tombstone | Key ở cấp thông điệp, value null | Xử lý dấu dọn log; không xóa mốc version đã giữ |

Tombstone không phải object `{"amount":null}`, chuỗi `"null"` hay một upsert thiếu dữ liệu. Trong CSV, dòng `op=tombstone` là cách biểu diễn mô phỏng để bài có thể trình bày bằng bảng; một Kafka tombstone thật không có value JSON chứa trường op đó.

Với Debezium PostgreSQL, thông điệp thay đổi dùng các thao tác như `r` cho snapshot read, `c/u` cho tạo/cập nhật và `d` cho xóa. Delete có thể được theo sau bởi tombstone cùng key, value null tùy cấu hình. Xem [Debezium PostgreSQL: change events và tombstones](https://debezium.io/documentation/reference/stable/connectors/postgresql.html).

Bộ adapter cần phát hiện value null trước khi cố giải mã envelope.

## 3. Dữ kiện thực hành phat-lai-cdc

Hãy hoàn thành phần thực hành trước khi xem mục tự đối chiếu ở cuối bài.

### 3.1 Snapshot ban đầu

```csv
order_id,version,amount
O1,2,100
O2,1,60
```

Hai đơn đang hoạt động, tổng amount ban đầu là 160. Không có O3 trong snapshot.

### 3.2 Log mô phỏng sau chuyển đổi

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

Để bắt đầu phần log này, mốc đọc của bài là `{p0:10, p1:20}`. Đây là điểm đầu fixture được giao, không phải mốc tự suy ra từ amount hoặc version trong snapshot.

Phần dữ liệu được xét là:

```text
partition 0: [10,15)
partition 1: [20,23)
```

Đó là phạm vi fixture. Chỉ được gọi 15 và 23 là điểm cuối log thật nếu đã đo chúng là hai vị trí cuối tương ứng tại thời điểm đối soát.

### 3.3 Điểm lưu tiến độ và điểm dừng

Thực hiện đúng kịch bản:

1. Xử lý ba dòng đầu. Sau đó O1=120, O2=75, tổng 195.
2. Lưu vị trí kế tiếp:
   - partition 0: 12;
   - partition 1: 21.
3. Xử lý dòng O3 version 1 và delete O1 version 4.
4. Dừng sau khi trạng thái đích của hai dòng đó đã bền vững, **trước khi cập nhật C**.
5. Lúc dừng, bảng hoạt động còn O2=75 và O3=40, tổng 115.
6. Restart từ C=`{p0:12,p1:21}`, giữ nguyên trạng thái đích bền vững, bao gồm marker xóa O1 version 4.
7. Đọc lại các record đủ điều kiện từ hai vị trí, theo thứ tự dòng tương ứng trong fixture.
8. Hoàn tất, lưu mốc tiếp theo của cả hai partition và đối soát.

Trong hệ thống thật, consumer có thể giao các partition theo thứ tự khác nhau. Bài cố định thứ tự dòng để trace có thể so sánh. Thuật toán bảo vệ theo khóa vẫn phải chịu được retry và cạnh tranh theo hợp đồng triển khai.

### 3.4 Sản phẩm cần nộp

Nộp ba lần chạy độc lập:

- Một lần liên tục từ snapshot ban đầu qua toàn bộ tám dòng.
- Một lần có crash/restart đúng điểm chỉ định.
- Một lần dựng lại vào đích mới từ snapshot ban đầu rồi đọc toàn bộ log fixture.

Với từng dòng được xử lý, ghi:

| Trường | Nội dung |
| --- | --- |
| Lần chạy và số lần thử | Phân biệt dòng đầu với dòng replay |
| Partition/offset | Vị trí vận chuyển |
| Trạng thái trước và sau của khóa | Version, live/deleted và amount |
| Quyết định | Apply, duplicate, stale, tombstone hoặc conflict |
| Lý do | So sánh cụ thể với trạng thái đã giữ |
| Bảng hoạt động và tổng | Các đơn còn hiệu lực |
| P | Vị trí kế tiếp theo xử lý ở lần chạy |
| C | Vị trí đã lưu để restart |

Đính kèm truy vấn hoặc phép so sánh trạng thái cuối, marker xóa, frontier và bản ghi thật/ánh xạ Debezium nếu thực hành trên môi trường connector.

## 4. Mô hình đích giữ được phiên bản xóa

Cách dễ quan sát nhất trong bài là một bảng trạng thái duy nhất và một view hoạt động.

SQL minh họa:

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

Cú pháp cần điều chỉnh theo database thực tế. Kiểu decimal chỉ minh họa cách lưu amount chính xác; bài không định nghĩa thêm quy tắc làm tròn hoặc đơn vị.

Snapshot được nạp thành:

```text
order_state:
O1 → version 2, live, amount 100
O2 → version 1, live, amount 60
```

Sau delete:

```text
order_state:
O1 → version 4, deleted, amount NULL

active_orders:
không có O1
```

“Không có O1 trong bảng hoạt động” không đồng nghĩa không còn bản ghi kiểm soát O1. Chính bản ghi kiểm soát version 4 ngăn upsert version 3 phục hồi sai đơn.

### 4.1 Một bảng khác cũng được, nhưng phải nhất quán

Có thể tách bảng hoạt động và bảng kiểm soát version. Khi đó delete cần:

- Xóa O1 khỏi bảng hoạt động.
- Ghi marker O1/version 4 vào bảng kiểm soát.
- Giữ hai thao tác trong một giao thức nguyên tử thích hợp.

Nếu xóa hoạt động xong nhưng chưa ghi marker rồi crash, replay bản cũ có thể tạo lại O1. Nếu marker được ghi nhưng dữ liệu hoạt động chưa xóa, người dùng có thể tiếp tục thấy đơn đã xóa.

Một bảng trạng thái với view giảm số phần cần đồng bộ trong bài. Nó vẫn cần bảo vệ thao tác so sánh version và ghi dưới các writer cạnh tranh.

### 4.2 Snapshot phải đi cùng metadata của nó

Trong môi trường thật, lưu ít nhất:

```text
snapshot_id
source_identity
schema/adapter version
phạm vi bảng và bộ lọc
bằng chứng điểm nhất quán hoặc giao thức nối với log
frontier/manifest cần để tiếp tục
thời điểm tạo và artifact có thể đọc lại
```

Snapshot chỉ có các hàng dữ liệu không tự chứng minh tail không thiếu. Version theo khóa có thể chống lùi trạng thái nhưng không tự phát hiện mọi sự kiện bị mất ở giữa.

Nếu snapshot mới được nạp đè vào đích hiện có mà bỏ qua version, O1 đã xóa có thể bị dựng lại từ snapshot cũ. Trong bài, lần “dựng lại từ snapshot ban đầu” dùng **đích mới**, không phải rollback bảng đang phục vụ rồi tiếp tục tùy ý.

## 5. Thuật toán hợp nhất theo version

Với upsert/delete, trước tiên chuẩn hóa một trạng thái ứng viên:

```text
upsert(O1,3,120)
→ {version:3, is_deleted:false, amount:120}

delete(O1,4)
→ {version:4, is_deleted:true, amount:null}
```

Tombstone được tách trước bước này vì nó không có version nghiệp vụ.

### 5.1 Quy tắc quyết định

| So sánh với trạng thái hiện có | Quyết định |
| --- | --- |
| Chưa có trạng thái, ứng viên hợp lệ | Áp dụng ứng viên |
| Version ứng viên lớn hơn | Thay trạng thái bằng ứng viên |
| Cùng version, cùng trạng thái logic | Bỏ qua bản lặp, vẫn coi record đã xử lý |
| Cùng version, khác trạng thái logic | Báo xung đột, không ghi đè tùy ý |
| Version ứng viên thấp hơn | Bỏ qua dữ liệu cũ, không làm lùi trạng thái |
| Tombstone | Xử lý thông điệp nhưng giữ nguyên mốc version |
| Không đọc được khóa/version của thao tác cần version | Theo đường lỗi, không tự tạo phiên bản |

Nội dung logic để so cùng version gồm `is_deleted` và `amount` đã chuẩn hóa, cùng khóa tương ứng. Metadata giao nhận như partition/offset không tham gia phép so nội dung nghiệp vụ.

Một upsert version 4 có amount null không được coi giống delete version 4 nếu nó vi phạm hợp đồng. Cần kiểm tra dữ liệu trước khi so.

### 5.2 Mã giả

```text
handle(record):
    validate key and transport metadata

    if record is a Kafka tombstone:
        durably record or account for this transport decision
        keep existing version control unchanged
        return TOMBSTONE_HANDLED

    candidate = normalize and validate upsert/delete

    atomically for this order_id:
        current = read durable order state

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

        report identity/version conflict
        return CONFLICT
```

“Atomically” là yêu cầu cần triển khai tại sink, không phải lời đảm bảo của mã giả. Phép đọc–so sánh–ghi phải được bảo vệ bằng giao dịch, khóa, conditional write hoặc cơ chế tương đương phù hợp với database.

Khi hai writer cùng xử lý một khóa chưa tồn tại, kiểm tra “chưa có” trong bộ nhớ không đủ. Khóa duy nhất và cách xử lý cạnh tranh phải bảo đảm chỉ trạng thái hợp lệ được chấp nhận.

### 5.3 Không dùng offset thay version

Một thuật toán sai:

```text
nếu offset lớn hơn offset từng thấy thì ghi đè amount
```

Ở partition 0, nó sẽ cho upsert O1 version 3 tại offset 14 thắng delete version 4 tại offset 12. Kết quả là đơn bị tạo lại.

Offset có thể tham gia chống xử lý lặp một record vận chuyển và lưu tiến độ. Nó không thay quy tắc nghiệp vụ đã cho về version.

Cũng không lấy version lớn nhất toàn bảng để loại các đơn khác. O1 version 4 không làm O3 version 1 trở nên cũ. Mỗi khóa có một dãy version riêng.

### 5.4 Delete lặp vẫn là duplicate hợp lệ

Khi restart, delete O1 version 4 được đọc lại. Trạng thái hiện có cũng là O1 version 4/deleted/amount null.

Đây là cùng version và cùng nội dung. Không xóa marker, không tăng version lên 5 và không tạo một lần giảm tổng mới. View hoạt động vẫn không có O1.

Nếu tổng được materialize riêng, hãy tính thay đổi dựa trên trạng thái cũ/mới hoặc tái tính từ view. Không trừ 120 mỗi khi thấy một delete lặp; thao tác lặp không được làm tổng giảm lần nữa.

Trong bài nhỏ, truy vấn `SUM(amount)` trên active_orders là cách đối chiếu đơn giản và tránh thêm một state tổng độc lập.

### 5.5 Tombstone không có version không được hạ mốc xóa

Dòng p0/13 không có version. Ứng dụng không được:

- Gán version bằng 0.
- Gán version bằng offset 13.
- Xóa O1 khỏi bảng kiểm soát vì value rỗng.
- Đánh đồng “không có value” với “không còn cần lịch sử xóa”.

Trong bộ dữ liệu này, delete version 4 đã được xử lý trước tombstone cùng partition. Mốc 4 tiếp tục tồn tại.

Nếu một hệ thống chỉ thấy tombstone mà không có marker xóa trước đó, nó không biết phiên bản nghiệp vụ cần giữ chỉ từ null value. Cần chính sách cho trường hợp thiếu thông tin, chẳng hạn ghi nhận và đối soát với nguồn có thẩm quyền; không tự suy một version.

## 6. Ghi đích trước, lưu tiến độ sau và lý do phải chịu được replay

Kịch bản thực hành cố ý làm đích đi trước checkpoint.

```mermaid
sequenceDiagram
    participant L as Log theo partition
    participant W as Bộ xử lý
    participant D as order_state bền vững
    participant C as Vị trí đã lưu
    W->>C: Lưu next p0=12, p1=21
    L->>W: p1/21 O3 v1 upsert 40
    W->>D: Ghi O3 v1 live 40
    L->>W: p0/12 O1 v4 delete
    W->>D: Ghi O1 v4 deleted
    Note over W,C: Dừng trước khi cập nhật C
    W->>C: Restart đọc lại next p0=12, p1=21
    C-->>W: Các mốc cũ vẫn hợp lệ
    W->>D: Replay O3/delete: cùng version, cùng nội dung
    Note over D: Giữ O1 v4 deleted
```

### 6.1 Trạng thái sau ba dòng đầu

Sau khi upsert O1 version 3 hoàn tất:

```text
order_state:
O1: v3, live, 120
O2: v2, live, 75

P = {p0:12, p1:21}
C = {p0:12, p1:21}
Tổng active = 195
```

O1 version 2 ở dòng đầu trùng với snapshot nên không thay số liệu. O2 được thay từ 60 sang 75, O1 từ 100 sang 120.

### 6.2 Trạng thái ngay trước crash

Hai thao tác tiếp theo đã bền vững:

```text
order_state:
O1: v4, deleted, NULL
O2: v2, live, 75
O3: v1, live, 40

P = {p0:13, p1:22}
C = {p0:12, p1:21}
Tổng active = 115
```

P mô tả những record ứng dụng đã hoàn tất ở lần chạy đang dừng. C vẫn chưa ghi nhận chúng. Khi restart từ C, việc đọc lại O3 và delete O1 là điều được dự kiến, không phải dấu hiệu log bị lỗi.

### 6.3 Không khôi phục đích về trạng thái cũ một cách tùy ý

Sau crash, giả định của bài là order_state bền vững còn nguyên như trên. Khởi động lại chỉ đặt điểm đọc về C; không nạp đè snapshot ban đầu hoặc thay state đích bằng một bản checkpoint cũ không đồng bộ.

Nếu một kiến trúc lưu state trong engine và sink ngoài, cần giải thích engine state, checkpoint và sink được phối hợp ra sao. Mã xử lý không được khôi phục tổng cũ trong engine rồi tiếp tục cộng vào đích vốn đã nhận phần mới mà không có bảo vệ tương ứng.

### 6.4 Hai phương án quản lý tiến độ

**Sink idempotent, checkpoint theo sau:** ghi trạng thái theo version trước, rồi lưu tiến độ. Lỗi giữa hai bước tạo replay; sink chịu được replay như fixture.

**Dữ liệu và tiến độ cùng miền giao dịch:** nếu kho đích hỗ trợ, có thể lưu chúng cùng một transaction để tránh trạng thái commit một bên. Cách này cần thực thi đúng quyền xử lý partition và cơ chế restore tương ứng.

KafkaConsumer cho phép ứng dụng lưu offset ngoài Kafka để phối hợp nguyên tử với kết quả khi hệ lưu trữ phù hợp; việc dùng assignment/rebalance cần xử lý đúng. Xem [KafkaConsumer: lưu offset cùng kết quả](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html).

Phần thực hành chính dùng phương án thứ nhất và cố ý tạo khoảng đích đã ghi nhưng C chưa đổi. Không tự sửa kịch bản thành một transaction duy nhất rồi bỏ qua tình huống cần học.

### 6.5 Commit chỉ sau một đoạn đã hoàn tất theo partition

Nếu xử lý song song, không commit qua một record trước đó còn đang ghi. Ví dụ trong cùng partition, offset 12 xong nhưng offset 11 chưa xong không cho phép báo toàn bộ prefix đã hoàn tất đến 13.

Trong fixture, đọc và hoàn tất từng dòng theo thứ tự đã cho nên dễ xác định P. Hệ thống thật cần theo dõi đoạn đã hoàn tất liên tục và quyền sở hữu partition trong lúc rebalance.

Record được bỏ qua vì duplicate, stale hoặc tombstone vẫn là record đã có quyết định xử lý. Sau khi quyết định đã bền vững theo hợp đồng, tiến độ của partition có thể đi qua nó. Không để consumer kẹt vĩnh viễn ở một record stale hợp lệ.

Xung đột cùng version cần chính sách lỗi riêng. Mặc định của bài là dừng và báo, không âm thầm đẩy C qua record chưa có cách xử lý được chấp thuận.

## 7. Quy trình thực hành có thể tái hiện

### 7.1 Chuẩn bị ba đích độc lập

Đặt ba scope hoặc bộ bảng riêng, chẳng hạn:

```text
continuous: chạy liên tục
restart:   có crash/replay
rebuild:   dựng lại từ snapshot
```

Tên trên là ký hiệu tổ chức bài, không phải tài nguyên đã được tạo sẵn.

Mỗi scope cần:

- Nạp đúng snapshot O1 v2=100, O2 v1=60.
- Không có marker hoặc hàng dư từ lần thử trước.
- Có manifest chỉ rõ input, mapping và thuật toán.
- Có nơi ghi P/C và quyết định từng record.
- Chỉ có writer thuộc đúng lần thử.

Đừng dùng chung một checkpoint cho các lần chạy độc lập. Đừng sao chép marker/ledger của đích restart vào một đích rebuild rỗng rồi bỏ qua việc dựng dữ liệu tương ứng.

### 7.2 Lần chạy continuous

1. Khởi tạo state từ snapshot.
2. Bắt đầu tại p0=10, p1=20 của fixture.
3. Xử lý tám dòng theo thứ tự.
4. Sau dòng 3 có thể ghi C={12,21} để đối chiếu, nhưng không dừng.
5. Sau toàn bộ phạm vi, xác nhận C={15,23} theo giao thức.
6. Lưu state cuối, view hoạt động và trace từng dòng.

### 7.3 Lần chạy restart

1. Khởi tạo lại từ snapshot trong scope restart.
2. Xử lý ba dòng đầu và lưu C={12,21}.
3. Ghi O3 v1 và delete O1 v4; kiểm tra hai trạng thái đã bền vững.
4. Chèn lỗi trước ghi C mới.
5. Ghi bằng chứng lúc dừng: active tổng 115, marker O1 v4, C cũ.
6. Restart từ C; giữ order_state đã commit.
7. Đọc lại p1/21, p0/12 rồi các dòng còn lại theo lịch của fixture.
8. Xác nhận state và frontier cuối.

Đặt failpoint theo sự kiện đã commit, không đoán “đợi một giây rồi tắt”. Nếu failpoint không được chạm sau delete O1, ca thử chưa chứng minh tình huống được yêu cầu.

### 7.4 Lần chạy rebuild

1. Tạo scope mới với cùng schema và quy tắc merge.
2. Nạp lại snapshot ban đầu đúng hai hàng.
3. Dùng lại toàn bộ fixture [p0:10..14, p1:20..22].
4. Ghi trace và frontier.
5. So sánh nội dung nghiệp vụ cuối với continuous và restart.

Rebuild ở đây sử dụng snapshot ban đầu kèm log còn đầy đủ. Nó không có nghĩa đọc từ một topic đã bị compact tùy ý và mặc định sẽ ra cùng kết quả.

### 7.5 Mô phỏng và kiểm tra tích hợp là hai mức khác nhau

Có thể trước hết lập bảng bằng tay hoặc viết một bộ mô phỏng in-memory để học quy tắc merge. Mô phỏng cho thấy đáp án thuật toán, nhưng không chứng minh:

- Transaction của database thật đã nguyên tử.
- Process crash thực sự giữ state qua restart.
- Kafka consumer thật đã seek/commit đúng.
- Connector thật phát key/value theo giả định.

Khi làm trên môi trường Kafka và database, thu bằng chứng từ dữ liệu bền vững, không chỉ log của tiến trình trước khi chết. Đối với tombstone, lưu key và metadata vận chuyển cùng bằng chứng value null mà không cố JSON-parse value đó.

## 8. Khi chuyển từ CSV mô phỏng sang Debezium thật

Bộ dữ liệu đã được rút gọn sau chuyển đổi để kiểm tra quy tắc. Bài nộp trên Debezium cần lưu một thông điệp thật từ môi trường thử và chỉ ra mapping, không tự dựng một envelope rồi gọi là đã quan sát.

### 8.1 Bảng ánh xạ cần hoàn thành

| Trường chuẩn của bài | Nguồn dữ liệu cần kiểm tra trong môi trường thật |
| --- | --- |
| partition, offset | Metadata ConsumerRecord hoặc giao diện đọc tương ứng |
| order_id | Key thông điệp và/hoặc trường khóa trong envelope |
| version | Cột nghiệp vụ của nguồn hoặc một hợp đồng phiên bản khác đã được chứng minh |
| op=upsert | Quy tắc chuyển snapshot read/create/update thành ảnh hợp lệ |
| amount | Ảnh dữ liệu sau thay đổi, với quy tắc kiểu số và null rõ ràng |
| op=delete | Delete envelope và cách lấy được version xóa |
| tombstone | Value null ở cấp Kafka cùng key; không có payload JSON |
| nguồn gốc | Định danh connector/database/table và metadata nguồn được lưu riêng |

Delete trong nguồn thật là điểm cần chú ý. Một thao tác xóa vật lý không mặc định tạo ra version nghiệp vụ mới nằm trong ảnh trước đó. Nếu thông điệp chỉ có khóa hoặc version cũ, không được tự ghi rằng nó có delete version 4 như fixture.

Muốn áp dụng chính thuật toán của bài, cần một giao thức nguồn cung cấp version xóa đáng tin cậy, hoặc chọn một mô hình thứ tự khác đã được đặc tả. Việc đó có thể đến từ thiết kế nguồn, outbox, soft delete hoặc một cơ chế phù hợp khác; phải chứng minh bằng thông điệp thật và hợp đồng, không chỉ dựa vào tên công cụ.

### 8.2 Bằng chứng tối thiểu khi thu thông điệp thật

Ghi:

```text
Phiên bản connector và serializer/converter:
Các cấu hình ảnh hưởng key, tombstone và envelope:
Topic/source identity:
Key, value và metadata được quan sát:
Snapshot/create/update/delete/tombstone thuộc loại nào:
Mapping từng trường sang mô hình chuẩn:
Trường nào không có hoặc chưa đủ tin cậy:
Cách giữ dữ liệu nhạy cảm theo quyền truy cập:
```

Tránh chép thông tin xác thực vào bài nộp. Nếu cần rút gọn hoặc che giá trị dữ liệu thật, giữ cấu trúc và nêu rõ phần đã che.

Nguồn đọc lại cũng cần được kiểm tra. Connector restart, snapshot lại và sink replay là các cơ chế khác nhau. Bảng thực hành đang kiểm tra merge ở sink với một tập input cố định; nó không chứng minh mọi chế độ snapshot của mọi connector có cùng cách hoạt động.

## 9. Những giới hạn dễ làm sai bài dựng lại

### 9.1 Compaction theo offset không hiểu version trong payload

Kafka compaction rút gọn theo key trong partition, giữ bản ghi cuối theo thứ tự log và không đánh lại offset; nó không phân tích cột version của ứng dụng để chọn giá trị lớn nhất. Xem [Kafka: log compaction](https://kafka.apache.org/44/design/design/).

Với O1:

```text
p0/12: delete version 4
p0/13: tombstone
p0/14: upsert version 3
```

Bản ghi cuối theo log là upsert version 3. Vì vậy, nếu chỉ còn một raw compacted log đã loại mất delete/version trước đó, một đích mới có thể không biết mốc 4 từng tồn tại. Không được tuyên bố “topic compact luôn đủ để dựng lại quy tắc max-version này”.

Các hướng bảo toàn nguồn phục hồi gồm:

- Giữ lịch sử raw đầy đủ trong phạm vi cần hoặc archive có manifest.
- Duy trì một changelog trạng thái chuẩn sau bước merge, chỉ công bố trạng thái nghiệp vụ đã được chấp nhận.
- Tạo snapshot trạng thái bao gồm marker version và ghép với tail đầy đủ, nhất quán.

Các hướng đó phải được kiểm chứng theo chính sách lưu giữ thực tế. Một bảng hiện hành đúng hôm nay chưa đủ chứng minh archive sẽ dựng lại đúng sau nhiều tháng.

### 9.2 Không dọn marker chỉ vì active row đã mất

Marker O1/version 4 cần tồn tại chừng nào còn có khả năng nhận lại bản cũ mà không có bằng chứng khác chặn nó.

Trước khi dọn marker, cần biết:

- Nguồn online, retry và archive có thể đưa lại version cũ tới đâu.
- Mọi consumer/writer đã vượt ranh giới an toàn nào.
- Snapshot hoặc cơ chế epoch có thay thế vai trò của marker không.
- Trường hợp tái sử dụng order_id có version tăng tiếp hay một danh tính mới.

Chỉ đặt TTL cho marker mà không xét replay horizon có thể làm O1 sống lại khi bản version 3 tới sau TTL. Trong bài không dọn marker.

### 9.3 Không chấp nhận cùng version khác nội dung

Ví dụ biến thể để kiểm tra, không thêm vào tám dòng chính:

```text
O2, version 3, upsert, amount 91
```

Khi O2 version 3/amount 90 đã được chấp nhận, bản 91 phải báo xung đột. Không tự chọn offset lớn hơn, thời gian nhận muộn hơn hoặc amount lớn hơn.

Trace chính vẫn dùng O2 version 3/amount 90 và tổng cuối 130. Nếu thử biến thể, dùng một ca riêng với đáp án chất lượng riêng; không trộn dữ liệu rồi giữ nguyên kết luận “không có xung đột”.

### 9.4 Tổng đúng không chứng minh đầy đủ lịch sử

Thuật toán giữ version cao nhất có thể dựng trạng thái hiện hành ngay cả khi thiếu một số phiên bản trung gian, nếu ảnh mới là đầy đủ. Nó không tái tạo mọi sự kiện đã từng xảy ra.

Nếu yêu cầu là lịch sử thay đổi, audit hoặc phép tính dựa trên từng lần chuyển trạng thái, cần kiểm tra tính đầy đủ của log và lưu các sự kiện phù hợp. Không dùng bảng current-state làm bằng chứng lịch sử hoàn chỉnh.

### 9.5 Độ trễ 0 không chứng minh dữ liệu nghiệp vụ đúng

Nếu `end_next[p]` và `C[p]` là hai vị trí có cùng ý nghĩa theo nguồn đã chọn, có thể tính độ lệch vị trí:

```text
lag[p] = end_next[p] - C[p]
```

Nếu cuối log là p0=15, p1=23 và C cũng là 15,23, độ trễ vị trí của từng partition bằng 0.

Nhưng consumer sai thuật toán vẫn có thể đọc hết và làm O1 sống lại. Vì vậy cần đồng thời kiểm tra:

- Lag/frontier.
- Nội dung từng khóa hoạt động.
- Marker xóa.
- Quyết định duplicate/stale/tombstone.
- Lỗi chất lượng và phạm vi nguồn.

Nếu log tiếp tục nhận record, lag có thể thay đổi sau phép đo. Bài cần ghi thời điểm và frontier đối soát, không nói “luôn bằng 0” từ một lần quan sát.

## 10. Đối soát bằng truy vấn và bằng chứng

### 10.1 Bảng hoạt động

```sql
SELECT order_id, version, amount
FROM active_orders
ORDER BY order_id;

SELECT COUNT(*) AS active_count, SUM(amount) AS total_amount
FROM active_orders;
```

Kiểm tra count và sum là lớp bổ sung; vẫn cần so đúng các hàng. View phải loại `is_deleted=true`, không chỉ dựa vào việc amount có null hay không.

### 10.2 Marker và toàn bộ bảng kiểm soát

```sql
SELECT order_id, version, is_deleted, amount
FROM order_state
ORDER BY order_id;

SELECT order_id, version, is_deleted, amount
FROM order_state
WHERE order_id = 'O1';
```

O1 phải còn marker version 4/deleted. Một kết quả active rỗng cho O1 chưa đủ để nói bài đã đạt nếu marker đã bị mất.

Đối chiếu hai scope bằng khóa và nội dung logic, bỏ các trường vận hành có thể khác như run_id, attempted_at hoặc số lần đọc lại. Audit restart có thể dài hơn continuous vì có những record được xét lại.

### 10.3 Tiến độ theo partition

Lưu rõ nguồn của các mốc:

```text
P: mốc hoàn tất xử lý theo harness/ứng dụng
C: mốc bền vững được dùng khi restart
end_next: mốc cuối nguồn được đo tại lần đối soát
```

Không lấy vị trí đã poll tới của client để tự thay C. Không dùng một số max chung cho cả hai partition. Nếu ứng dụng do một streaming engine quản lý, phải xác định checkpoint/metadata nào có thẩm quyền chọn điểm đọc lại; không mặc định consumer-group offset ngoài engine là toàn bộ sự thật.

### 10.4 Biên bản kết quả của mỗi lần chạy

```text
Practice context: phat-lai-cdc
Run mode: continuous / restart / rebuild
Snapshot: đúng O1 v2=100, O2 v1=60
Input ranges: p0 [10,15), p1 [20,23)
Adapter và merge version:
Sink schema / transaction protocol:
C đã lưu trước lỗi:
Failpoint đã chạm sau thao tác nào:
State bền vững ngay trước dừng:
Các dòng được đọc lại:
State và active view cuối:
P/C/end_next khi đối soát:
Khác biệt với continuous:
Bằng chứng marker O1 version 4:
Lỗi hoặc giới hạn chưa giải quyết:
```

Một biên bản mô phỏng không được ghi như đã chạy Kafka thật. Nếu chỉ tính bằng tay hoặc chạy merge in-memory, ghi đúng mức đó.

## 11. Bài tập và yêu cầu thực hành

Không xem phần tự đối chiếu cho đến khi đã hoàn thành trace của mình.

### Bài 1 — Lập bảng liên tục

Dùng snapshot ban đầu và tám dòng log.

Với từng dòng, ghi:

- Trạng thái trước/sau của order_id.
- Quyết định và lý do.
- Các khóa đang hoạt động và tổng amount.
- P của cả hai partition.

Đánh dấu điểm lưu C sau dòng 3 và điểm lưu cuối. Không so offset giữa hai partition để sắp lại dữ liệu.

### Bài 2 — Lập bảng crash/restart

Dừng sau khi O3 và delete O1 đã ghi bền vững, trước cập nhật C.

a. Ghi state đầy đủ, active view, P và C ngay trước dừng.

b. Khi restart, đặt P theo mốc đọc được khôi phục và giữ nguyên state đích.

c. Lập bảng cho từng dòng được đọc lại hoặc đọc mới từ C.

d. Chỉ ra những dòng không làm đổi dữ liệu dù đã được xử lý thành công.

### Bài 3 — Dựng lại từ snapshot

Tạo đích mới từ snapshot ban đầu rồi áp dụng toàn bộ fixture.

a. So sánh active view với continuous và restart.

b. So sánh marker version, không chỉ tổng.

c. Giải thích vì sao không nên lấy một ledger/marker trạng thái cuối mà áp vào bảng dữ liệu snapshot cũ một cách không nhất quán.

### Bài 4 — Phát hiện thuật toán sai

Ba đề xuất:

1. “Offset 14 lớn hơn 12 nên O1 version 3 ở offset 14 là mới nhất.”
2. “Tombstone value rỗng nghĩa có thể xóa luôn mọi state kiểm soát O1.”
3. “Cùng version thì lấy amount của record đến sau cho đơn giản.”

Với mỗi đề xuất, chỉ ra dữ liệu hoặc biến thể nào làm nó sai và quy tắc cần thay thế.

### Bài 5 — Tiến độ và lag

a. Sau ba dòng đầu, vì sao C là p0=12, p1=21?

b. Sau khi O3 và delete đã ghi nhưng chưa lưu mốc mới, P và C khác nhau thế nào?

c. Sau hoàn tất, nếu end_next đúng là 15 và 23, lag mỗi partition là bao nhiêu?

d. Lag bằng 0 có chứng minh O1 không bị sống lại không?

### Bài 6 — Mapping từ Debezium

Thu một record thật trong môi trường thử do bạn được phép sử dụng. Giải thích:

- Key và metadata Kafka.
- Loại thao tác và cách đưa về upsert/delete/tombstone.
- Nguồn của version nghiệp vụ.
- Amount ở đâu, có đủ để làm giá trị thay thế không.
- Delete có cung cấp được version xóa theo yêu cầu không.
- Trường nào của fixture chưa thể ánh xạ từ record đã thu.

Không tự điền các trường còn thiếu rồi mô tả như dữ liệu thật của connector.

### Bài 7 — Nguồn phục hồi còn đủ không?

Giả sử raw topic đã compact và O1 chỉ còn upsert version 3 ở offset 14. Đích mới không có marker version 4.

a. Có thể chứng minh dựng lại đúng trạng thái O1 chỉ từ phần còn lại đó không?

b. Cần loại artifact hoặc nguồn bổ sung nào?

c. Điều kiện nào cần xem trước khi dọn marker version trong đích?

## 12. Tự đối chiếu: trace và hướng dẫn đáp án

Các bảng dưới đây là đáp án suy ra từ dữ kiện thực hành, không phải log của một pipeline thật đã được chạy.

Ký hiệu:

- `v2/100`: khóa hoạt động, version 2, amount 100.
- `DEL@v4`: marker xóa version 4, amount null.
- `—`: chưa có trạng thái cho khóa.
- P ghi dạng `(p0,p1)`.
- Tổng chỉ tính các khóa hoạt động.
- Quyết định bỏ qua vẫn cho phép hoàn tất record hợp lệ và cập nhật P.

### 12.1 Đáp án Bài 1: chạy liên tục

Trạng thái ban đầu:

```text
O1=v2/100; O2=v1/60; O3=—
Tổng=160; P=(10,20)
```

| Dòng | Partition/offset | Trạng thái khóa trước → sau | Quyết định và lý do | Trạng thái hoạt động sau dòng | Tổng | P |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | p0/10 | O1 v2/100 → v2/100 | Duplicate: cùng v2 và amount 100 với snapshot | O1 v2/100; O2 v1/60 | 160 | (11,20) |
| 2 | p1/20 | O2 v1/60 → v2/75 | Apply: version 2 lớn hơn 1; thay amount | O1 v2/100; O2 v2/75 | 175 | (11,21) |
| 3 | p0/11 | O1 v2/100 → v3/120 | Apply: version 3 lớn hơn 2 | O1 v3/120; O2 v2/75 | 195 | (12,21) |
| 4 | p1/21 | O3 — → v1/40 | Apply: khóa mới hợp lệ | O1 v3/120; O2 v2/75; O3 v1/40 | 235 | (12,22) |
| 5 | p0/12 | O1 v3/120 → DEL@v4 | Apply delete: version 4 lớn hơn 3; giữ marker | O2 v2/75; O3 v1/40 | 115 | (13,22) |
| 6 | p0/13 | O1 DEL@v4 → DEL@v4 | Tombstone handled: không có version mới; giữ mốc 4 | O2 v2/75; O3 v1/40 | 115 | (14,22) |
| 7 | p0/14 | O1 DEL@v4 → DEL@v4 | Stale: upsert v3 thấp hơn mốc xóa v4 | O2 v2/75; O3 v1/40 | 115 | (15,22) |
| 8 | p1/22 | O2 v2/75 → v3/90 | Apply: version 3 lớn hơn 2; thay 75 bằng 90 | O2 v3/90; O3 v1/40 | 130 | (15,23) |

Sau dòng 3, lưu C=(12,21). Nếu dùng lịch commit theo đề để dễ đối chiếu, C giữ nguyên qua các dòng 4–8 cho đến khi toàn bộ phạm vi hoàn tất, rồi lưu C=(15,23). Một lịch commit khác có thể hợp lệ, nhưng không được thay điểm lưu/dừng đã quy định cho ca restart.

Các thay đổi tổng đáng chú ý:

```text
Snapshot: 100 + 60 = 160
Dòng 2: 100 + 75 = 175
Dòng 3: 120 + 75 = 195
Dòng 4: 120 + 75 + 40 = 235
Dòng 5: 75 + 40 = 115
Dòng 8: 90 + 40 = 130
```

### 12.2 Đáp án Bài 2a: ngay trước crash

```text
State bền vững:
O1 = {version:4, is_deleted:true, amount:null}
O2 = {version:2, is_deleted:false, amount:75}
O3 = {version:1, is_deleted:false, amount:40}

Active: O2 và O3
Tổng active: 115
P trước dừng: (13,22)
C còn lưu:   (12,21)
```

Đích đã đi trước C ở cả hai partition. Đây là khoảng khiến O3 và delete được đọc lại.

### 12.3 Đáp án Bài 2b–2d: trace sau restart

Tại lúc khởi động lại, P bắt đầu từ C=(12,21). State đích vẫn như ngay trước crash.

Đọc các dòng có offset từ mốc đã lưu của từng partition. Theo thứ tự fixture, dòng O3/p1/21 được xét trước delete/p0/12; không có bước “sắp mọi partition theo offset nhỏ nhất”.

| Lượt sau restart | Partition/offset | Trạng thái khóa trước → sau | Quyết định và lý do | Trạng thái hoạt động | Tổng | P sau xử lý |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | p1/21 | O3 v1/40 → v1/40 | Duplicate: đã ghi trước crash, cùng nội dung | O2 v2/75; O3 v1/40 | 115 | (12,22) |
| 2 | p0/12 | O1 DEL@v4 → DEL@v4 | Duplicate delete: cùng v4 và trạng thái đã xóa | O2 v2/75; O3 v1/40 | 115 | (13,22) |
| 3 | p0/13 | O1 DEL@v4 → DEL@v4 | Tombstone handled: không xóa marker | O2 v2/75; O3 v1/40 | 115 | (14,22) |
| 4 | p0/14 | O1 DEL@v4 → DEL@v4 | Stale: upsert v3 không thắng delete v4 | O2 v2/75; O3 v1/40 | 115 | (15,22) |
| 5 | p1/22 | O2 v2/75 → v3/90 | Apply: nhận version mới | O2 v3/90; O3 v1/40 | 130 | (15,23) |

Trong lịch thực hành, C vẫn là (12,21) trong lúc xử lý lại; sau khi hoàn tất phạm vi và xác nhận ghi đích, lưu C=(15,23).

Bốn lượt đầu không đổi state nghiệp vụ nhưng đều có quyết định xử lý hợp lệ. Nếu chỉ tăng P khi có thay đổi amount, consumer có thể bị kẹt ở duplicate hoặc stale.

### 12.4 Đáp án Bài 3: so sánh ba lần chạy

| Chỉ tiêu | Continuous | Crash/restart | Rebuild từ snapshot ban đầu |
| --- | --- | --- | --- |
| O1 trong active | Không | Không | Không |
| Kiểm soát O1 | DEL@v4 | DEL@v4 | DEL@v4 |
| O2 | v3/90 | v3/90 | v3/90 |
| O3 | v1/40 | v1/40 | v1/40 |
| Số đơn hoạt động | 2 | 2 | 2 |
| Tổng amount | 130 | 130 | 130 |
| Next p0 | 15 | 15 | 15 |
| Next p1 | 23 | 23 | 23 |

Rebuild áp dụng lại tám dòng với cùng snapshot và quy tắc nên có trace logic giống continuous. Crash/restart có nhiều lần xét record hơn nhưng kết quả cuối tương đương.

Nếu chỉ sao chép mốc version cuối mà không sao chép trạng thái dữ liệu tương ứng, đích có thể bỏ qua các upsert cần dựng. Ví dụ, giữ metadata “O2 đã ở v3” nhưng dữ liệu hoạt động vẫn là snapshot O2 v1/60 sẽ tạo trạng thái không nhất quán. Snapshot của dữ liệu và bảng kiểm soát phải đi cùng nhau hoặc được dựng lại bằng một quy trình đã định nghĩa.

### 12.5 Đáp án Bài 4: ba đề xuất sai

1. Offset 14 là lần giao nhận sau trong p0 nhưng chứa version 3 cũ hơn delete version 4. So version theo khóa, không lấy offset thay version.
2. Xóa marker ở tombstone làm mất bằng chứng O1 từng ở version 4. Bản upsert v3 sau đó có thể bị coi là khóa mới và tạo lại đơn.
3. Cùng version khác nội dung là xung đột. Với biến thể O2 v3/91 sau O2 v3/90, phải báo và giữ bằng chứng; không tự chọn bản đến sau.

Nếu thuật toán sai làm O1 v3/120 xuất hiện lại, cuối bài có thể thành O1=120, O2=90, O3=40, tổng **250**, dù consumer vẫn đọc hết log. Đây là một ca phản ví dụ rõ cho việc chỉ nhìn lag.

### 12.6 Đáp án Bài 5: tiến độ

a. Sau ba dòng, p0 đã hoàn tất offset 10 và 11 nên next là 12; p1 đã hoàn tất offset 20 nên next là 21.

b. Ngay trước dừng, đã thêm p1/21 và p0/12 nên P=(13,22), nhưng C chưa đổi và vẫn (12,21).

c. Nếu end_next=(15,23), sau lưu C=(15,23):

```text
lag[p0] = 15 - 15 = 0
lag[p1] = 23 - 23 = 0
```

d. Không. Lag chỉ thể hiện mức chênh vị trí theo phép đo. Cần xem O1 không có trong active, marker vẫn v4 và upsert v3 bị bỏ qua đúng lý do.

### 12.7 Hướng dẫn Bài 6: mapping thật

Không có một đáp án envelope duy nhất cho mọi phiên bản connector và converter. Bài nộp đạt khi:

- Có thông điệp thật và metadata từ môi trường thử, nêu rõ phần đã che.
- Phân biệt Kafka key/value với phần envelope.
- Mapping thao tác có giải thích.
- Version được truy về dữ liệu hoặc cơ chế nguồn có hợp đồng.
- Amount được kiểm tra về kiểu và ảnh thay thế.
- Delete/tombstone được phân biệt.
- Trường còn thiếu được báo là thiếu, không bịa giá trị để khớp fixture.

Nếu không có version xóa đáng tin cậy, ghi rõ đây là hạn chế khi áp dụng chính thuật toán bài học. Không đánh dấu đã thực hiện đầy đủ kịch bản O1 delete v4 chỉ từ một tombstone không version.

### 12.8 Đáp án Bài 7: khả năng dựng lại

a. Không thể chứng minh đúng chỉ từ upsert O1 v3 còn lại và một đích không có marker. Thông tin delete v4 đã không có trong tập nguồn đang xét.

b. Cần lịch sử raw/archive đủ phạm vi, snapshot trạng thái có marker kèm tail phù hợp hoặc một nguồn thẩm quyền khác có thể xác nhận trạng thái/phiên bản đúng.

c. Xem mọi đường có thể phát lại dữ liệu cũ, thời hạn giữ nguồn và archive, frontier của các consumer, cách tái sử dụng khóa và cơ chế thay thế marker. Chỉ dọn khi đã có bằng chứng phiên bản cũ không thể làm trạng thái lùi theo hợp đồng mới.
