# Áp dụng cập nhật và xóa theo phiên bản để bản ghi đến muộn không làm sống lại đơn đã xóa

Một đơn hàng đã bị xóa có thể xuất hiện trở lại nếu consumer nhận một upsert cũ và chỉ kiểm tra bảng đang hoạt động. Sau khi xóa, hàng không còn ở đó; một lệnh “không có thì insert” có thể nhầm dữ liệu cũ thành đơn mới.

Để ngăn tình huống này, consumer cần nhớ phiên bản nghiệp vụ cao nhất đã chấp nhận cho từng khóa, kể cả phiên bản của bản xóa. Dấu xóa này tiếp tục tham gia phép so sánh khi tombstone, dữ liệu phát lại hoặc một lần đọc lại sau lỗi xuất hiện.

Bài thực hành sử dụng tình huống `phat-lai-cdc`. Dữ liệu là các bản ghi mô phỏng sau bước chuyển đổi từ nguồn, không phải schema nguyên bản của một connector Debezium. Mục tiêu là thiết kế và kiểm chứng quy tắc cập nhật/xóa, với các mốc số học và vị trí đọc đúng dữ kiện được cung cấp.

## 1. Bất biến cần giữ

Với mỗi `order_id`, consumer phải giữ các điều kiện sau:

1. Version đã chấp nhận không bị hạ bởi một bản ghi cũ.
2. Upsert mới hợp lệ thay giá trị hiện tại, không cộng amount như một delta.
3. Cùng version và cùng nội dung không tạo thêm tác động.
4. Cùng version nhưng khác nội dung phải được báo là xung đột.
5. Delete mới hợp lệ loại đơn khỏi bảng hoạt động nhưng giữ mốc version đã xóa.
6. Tombstone của tình huống không xóa mốc kiểm soát phiên bản đó.
7. Dữ liệu upsert thấp version không được khôi phục đơn đã xóa.

Các điều kiện được kiểm tra theo từng đơn, không theo một số version chung cho toàn bộ topic. Version 4 của O1 không cho biết phải xử lý O2 thế nào.

### 1.1. Tới sau trong log không đồng nghĩa mới hơn về nghiệp vụ

Một bản ghi có offset lớn hơn trong cùng partition được ghi sau trong log đó. Nó vẫn có thể chứa một phiên bản nghiệp vụ cũ do phát lại.

Trong fixture, O1 version 4 delete nằm ở P0 offset 12. Upsert O1 version 3 bằng 120 nằm ở P0 offset 14. Bản upsert được đọc sau, nhưng phải bị bỏ tác động vì `3 < 4`.

Không dùng “bản đến sau thắng” nếu thứ tự có thẩm quyền được đề xác định là version nghiệp vụ. Cũng không lấy offset của partition này so với offset của partition khác để tạo một thứ tự chung.

### 1.2. Bản xóa là một trạng thái có phiên bản

Có hai câu hỏi khác nhau:

```text
O1 có đang hoạt động không?
    Sau delete: không.

Ta biết trạng thái mới nhất có thẩm quyền nào của O1?
    Sau delete: đã xóa ở version 4.
```

Xóa hàng khỏi bảng hoạt động chỉ trả lời câu thứ nhất. Muốn xử lý phát lại đúng, cần giữ câu trả lời cho câu thứ hai.

## 2. Dữ kiện cần dùng trong tình huống

### 2.1. Snapshot ban đầu

| Đơn hàng | Version | Amount |
|---|---:|---:|
| O1 | 2 | 100 |
| O2 | 1 | 60 |

O3 chưa có trong snapshot. Tổng bảng hoạt động ban đầu là 160.

Các amount dùng cùng đơn vị số tiền học tập; đề không nêu loại tiền. Không đổi số liệu, gán loại tiền hay coi amount trống của delete là số 0.

Snapshot khởi tạo cả giá trị và version đã biết. O1 version 2 bằng 100 đã có, nên một lần giao lại cùng nội dung không làm tăng tổng.

### 2.2. Tám bản ghi thay đổi

Đọc theo thứ tự dòng đã cho. `—` nghĩa là không có giá trị ở trường đó trong fixture.

| Dòng | Partition | Offset | Đơn hàng | Version | Op | Amount |
|---:|---:|---:|---|---:|---|---:|
| 1 | 0 | 10 | O1 | 2 | upsert | 100 |
| 2 | 1 | 20 | O2 | 2 | upsert | 75 |
| 3 | 0 | 11 | O1 | 3 | upsert | 120 |
| 4 | 1 | 21 | O3 | 1 | upsert | 40 |
| 5 | 0 | 12 | O1 | 4 | delete | — |
| 6 | 0 | 13 | O1 | — | tombstone | — |
| 7 | 0 | 14 | O1 | 3 | upsert | 120 |
| 8 | 1 | 22 | O2 | 3 | upsert | 90 |

Tombstone ở dòng 6 có **value thông điệp rỗng**. Cột op là cách bản ghi mô phỏng sau chuyển đổi mô tả trường hợp này; không giả định value gốc có một object với đầy đủ các cột trong bảng.

### 2.3. Kịch bản dừng và đọc lại

Sau ba dòng đầu, lưu offset đọc tiếp:

```text
P0 -> 12
P1 -> 21
```

Tiếp tục ghi O3 ở dòng 4 và xóa O1 ở dòng 5, rồi dừng trước khi cập nhật vị trí đã lưu. Lúc dừng, đích đã có tác động của hai dòng này; consumer khởi động lại vẫn đọc từ 12 và 21 theo từng partition.

Bài yêu cầu nộp trạng thái từng khóa, quyết định/lý do và vị trí đọc kế tiếp sau từng dòng. Kết quả cần được đối chiếu giữa lượt liên tục, lượt dừng rồi đọc lại và lượt dựng lại từ snapshot ban đầu.

Để tách phần tự thực hành khỏi đáp án, hãy dùng các quy tắc ở những mục tiếp theo để hoàn thành bảng của mình trước khi xem phần đối chiếu.

## 3. Mô hình dữ liệu giữ mốc xóa

### 3.1. Một hàng kiểm soát cho mỗi khóa

Một mô hình có thể giữ state như sau:

```text
OrderState:
    order_id
    latest_version
    deleted
    active_amount
    dấu nhận diện nội dung nghiệp vụ tại latest_version
```

Quy ước:

- `deleted = false`: đơn đang hoạt động; amount là giá trị thay thế hiện hành.
- `deleted = true`: đơn đã xóa; không có amount hoạt động để cộng vào tổng.
- Chưa có hàng kiểm soát khác với đã có hàng nhưng `deleted = true`.

Sau delete O1 version 4:

```text
order_id = O1
latest_version = 4
deleted = true
active_amount = không có
```

Một view hoặc phép lọc `deleted = false` tạo bảng hoạt động. Với cách này, hàng kiểm soát không biến mất khi hàng nghiệp vụ bị loại khỏi view.

### 3.2. Nếu dùng hai bảng

Có thể tách:

```text
order_version_control:
    order_id -> latest_version, deleted, nội dung để đối chiếu

active_orders:
    order_id -> version, amount của đơn đang hoạt động
```

Khi xóa phải cập nhật hai phần nhất quán. Xóa `active_orders[O1]` nhưng không lưu marker version 4 có thể làm dữ liệu cũ khôi phục O1. Lưu marker mới rồi chưa sửa bảng hoạt động có thể làm lần đọc lại bị bỏ qua trong khi giá trị hiển thị còn cũ.

Hai bảng trong cùng database có thể được phối hợp bằng giao dịch phù hợp. Nếu chúng ở các hệ khác nhau, cần một giao thức có trạng thái hoặc một nguồn kiểm soát có thẩm quyền rồi dựng bảng phục vụ từ đó. Không giả định hai lần ghi độc lập có tính nguyên tử.

### 3.3. Schema minh họa cho state một bảng

```sql
CREATE TABLE order_state (
    order_id       VARCHAR(100) PRIMARY KEY,
    latest_version BIGINT NOT NULL,
    is_deleted     BOOLEAN NOT NULL,
    amount         DECIMAL(20, 2),
    CHECK (
        (is_deleted = TRUE  AND amount IS NULL)
        OR
        (is_deleted = FALSE AND amount IS NOT NULL)
    )
);
```

Đây là schema ý tưởng cho các trường trong fixture. Kiểu dữ liệu, cách viết constraint và hỗ trợ đồng thời cần được điều chỉnh theo database thực. Không coi câu `CREATE TABLE` là một hiện thực đầy đủ của bộ xử lý CDC.

Tập đơn hoạt động và tổng có thể được truy vấn:

```sql
SELECT order_id, latest_version AS version, amount
FROM order_state
WHERE is_deleted = FALSE;

SELECT COALESCE(SUM(amount), 0) AS active_amount_total
FROM order_state
WHERE is_deleted = FALSE;
```

Tổng 0 trong truy vấn thứ hai là quy ước khi tập đơn hoạt động rỗng; nó không biến một delete thành đơn hoạt động amount 0.

## 4. Quy tắc áp dụng theo version

### 4.1. Xử lý tombstone trước nhánh cần version

Tombstone không có version trong dữ kiện, nên phải nhận diện nó trước khi yêu cầu version cho upsert/delete.

```text
Nếu là tombstone:
    giữ nguyên marker phiên bản nghiệp vụ
    không tạo/sửa amount hoạt động
    đánh dấu bản ghi đã được giải quyết theo giao thức tiến độ

Nếu là upsert hoặc delete:
    yêu cầu khóa và version hợp lệ
    so với state kiểm soát của chính khóa đó
```

Không gán version 0, không tăng version bằng bộ đếm cục bộ và không dùng offset 13 làm version cho tombstone. Nó không cung cấp một bản trạng thái nghiệp vụ mới để thay mốc 4.

### 4.2. Bảng quyết định

| State hiện có | Bản ghi nhận | Quyết định |
|---|---|---|
| Chưa có mốc | Upsert/delete hợp lệ có version | Chấp nhận trạng thái theo bản ghi, tạo mốc version |
| Có mốc v | Version nhận lớn hơn v | Áp dụng thay thế hoặc xóa, nâng mốc |
| Có mốc v | Cùng version và cùng trạng thái nghiệp vụ | Bỏ tác động lặp |
| Có mốc v | Cùng version nhưng khác trạng thái nghiệp vụ | Báo xung đột, không ghi đè âm thầm |
| Có mốc v | Version nhận thấp hơn v | Bỏ tác động dữ liệu cũ, giữ mốc |

“Cùng trạng thái nghiệp vụ” phải xét loại hành động. Một upsert có amount và một delete cùng version không tự là cùng nội dung. Metadata lần giao như offset hoặc thời điểm nhận không nên làm một bản sao nghiệp vụ trở thành trạng thái mới.

Nếu chưa có khóa mà nhận delete hợp lệ, việc lưu marker vẫn có ý nghĩa: nó ngăn một upsert cũ quay lại sau đó. Không cần tìm thấy hàng hoạt động trước thì mới được ghi nhận phiên bản xóa.

### 4.3. Version lớn hơn không phải amount lớn hơn

Quyết định mới/cũ dựa vào version, không dựa vào việc số tiền tăng hay giảm. Upsert giá trị thay thế mới có thể nhỏ hơn giá trị cũ theo nghiệp vụ, nhưng vẫn là trạng thái mới hơn nếu version hợp lệ cao hơn.

Bộ dữ liệu hiện tại có O2 đổi 60 thành 75 rồi 90; đó là dữ kiện, không phải quy tắc rằng amount chỉ được tăng.

Cũng không yêu cầu version luôn tăng đúng một đơn vị nếu hợp đồng chỉ yêu cầu so sánh theo khóa và ảnh giá trị thay thế. Nếu nguồn thật cần mọi bước chuyển, phải có mô hình xử lý khoảng trống riêng thay vì áp dụng máy móc quy tắc snapshot.
## 5. Áp dụng có điều kiện tại sink

### 5.1. Không chỉ kiểm tra trong bộ nhớ rồi ghi vô điều kiện

Một cách xử lý không đủ an toàn khi có nhiều writer:

```text
Worker A đọc O1 version 3.
Worker B cũng đọc O1 version 3.
Worker A ghi delete version 4.
Worker B ghi upsert version 3 dựa trên dữ liệu đã đọc trước đó.
```

Nếu bước ghi của B không kiểm tra trạng thái hiện tại ở đích, O1 có thể bị khôi phục sai dù cả hai worker đều có câu lệnh so version trong code.

Điều kiện so sánh phải được bảo vệ cùng thao tác ghi, thông qua giao dịch/khóa phù hợp, compare-and-set, conditional write hoặc một cơ chế nguyên tử tương đương mà nơi lưu trữ hỗ trợ. Khóa primary key chỉ ngăn hai hàng cùng ID, không tự ngăn ghi đè version mới bằng version cũ.

Phân vùng theo khóa giúp các sự kiện cùng đơn về cùng miền xử lý khi routing được giữ đúng. Tuy nhiên, retry, task cũ sau rebalance hoặc job đối soát vẫn có thể tạo cạnh tranh ở sink. Ràng buộc tại đích là một phần của thiết kế.

### 5.2. Mã giả cho một lần áp dụng

```text
handle(record):
    origin = require_source_position(record)
    key = require_order_key(record)

    if record.is_null_value_tombstone:
        handle_without_removing_business_version_marker(key)
        return HANDLED_TOMBSTONE

    change = normalize_and_validate(record)
    require_version(change)

    begin protected_update_for_key(key)
        current = read_authoritative_state(key)

        if current exists and change.version < current.latest_version:
            decision = STALE_IGNORED

        else if current exists and change.version == current.latest_version:
            if same_business_state(current, change):
                decision = DUPLICATE_IGNORED
            else:
                decision = VERSION_CONFLICT

        else if change.op == UPSERT:
            replace_state(
                key,
                latest_version = change.version,
                deleted = false,
                amount = change.amount
            )
            decision = APPLIED_UPSERT

        else if change.op == DELETE:
            replace_state(
                key,
                latest_version = change.version,
                deleted = true,
                amount = absent
            )
            decision = APPLIED_DELETE

        else:
            decision = INVALID_CHANGE

        persist_decision_or_conflict_using_chosen_protocol(decision, origin)
    end protected_update

    advance_source_progress_only_when_result_is_protected(origin, decision)
```

Mã giả không chỉ định một API database cụ thể. `protected_update_for_key` phải bao phủ được trường hợp chưa có hàng: hai writer cùng thấy khóa vắng mặt không được ghi đè nhau theo cách bỏ qua điều kiện version.

Nhánh xung đột cần một quy trình rõ. Có thể dừng miền liên quan hoặc lưu ngoại lệ bền vững trước khi tiếp tục theo hợp đồng. Không coi một thông báo in ra console là đã bảo vệ dữ liệu xung đột rồi commit nguồn vô điều kiện.

### 5.3. Đọc state có thẩm quyền

Một cache cũ có thể nói O1 chưa bị xóa, trong khi database đã có marker version 4. Nếu dùng kết quả cache để ghi vô điều kiện, ứng dụng lại mở đường cho bản cũ.

Có thể dùng cache để tăng tốc, nhưng quyết định ghi cuối cần dựa trên điều kiện được cưỡng chế tại đích hoặc giao thức nhất quán tương ứng. Nếu cập nhật có điều kiện thất bại do state đã đổi, đọc lại và phân loại lại; không tự ép ghi để vượt lỗi cạnh tranh.

Tương tự, nếu một replica đọc còn trễ, kết quả “chưa thấy marker” chưa chứng minh marker không tồn tại. Đường đọc/ghi cần có mức nhất quán đủ cho hợp đồng.

### 5.4. Retry sau khi commit mất xác nhận

Sink có thể đã áp dụng O1 delete version 4, nhưng consumer bị lỗi trước khi biết giao dịch thành công. Khi đọc lại cùng delete:

```text
version nhận = 4
version lưu = 4
trạng thái cả hai = deleted
quyết định = bỏ tác động lặp
```

Không xóa thêm một lần theo nghĩa nghiệp vụ và không trừ lại amount cũ khỏi một tổng. Dấu xóa giữ được trong state khiến retry trở thành một phép không đổi trạng thái.

Điều đó vẫn không tự giải quyết mọi tác động ngoài transaction. Nếu handler còn phát thông báo hoặc gọi API, tác động đó cần danh tính và cơ chế lũy đẳng riêng; việc hàng đơn hàng đã đúng không chứng minh mọi thao tác khác chỉ xảy ra một lần.

## 6. Duy trì tổng từ trạng thái hoạt động

### 6.1. Tính tổng từ view hoạt động là cách đối chiếu trực tiếp

Tổng của bài chỉ lấy các đơn hiện hoạt động. Marker delete không đóng góp amount. Sau mỗi dòng, có thể cộng lại các hàng trong view `is_deleted = false` để kiểm tra phép áp dụng.

Đối với bộ dữ liệu nhỏ, cách này làm rõ ngữ nghĩa hơn việc chỉ nhìn một biến tổng. Với hệ thống thật, có thể materialize tổng để phục vụ nhanh, nhưng cần bảo vệ nó cùng state hoặc tái tính qua một nguồn chuẩn.

### 6.2. Nếu cập nhật tổng tăng dần

Với upsert được chấp nhận, suy ra phần chênh lệch từ trạng thái trước và sau:

```text
Đơn chưa hoạt động -> upsert mới hợp lệ:
    delta = amount mới

Đơn đang hoạt động -> upsert mới hợp lệ:
    delta = amount mới - amount cũ

Đơn đang hoạt động -> delete mới hợp lệ:
    delta = -amount cũ

Đơn đã xóa -> delete mới hơn:
    delta = 0, nhưng mốc version vẫn được nâng

Bản sao / bản cũ / tombstone của bài:
    delta = 0
```

Việc cập nhật order state và tổng cần cùng một ranh giới nhất quán nếu muốn dựa vào tổng tăng dần. Nếu tổng ở hệ khác, có thể dùng một giao thức điều chỉnh có định danh hoặc dựng tổng từ trạng thái chuẩn rồi công bố theo snapshot.

Trong fixture, O1 trước delete đang có amount 120. Chỉ lần delete được chấp nhận đầu tiên làm tổng giảm 120. Delete version 4 đọc lại thấy cùng trạng thái đã xóa nên không giảm thêm 120.

### 6.3. Không lấy amount rỗng làm số để áp dụng

Delete không mang một amount mới để cộng hoặc trừ trực tiếp. Số cần loại khỏi tổng là amount hoạt động cũ mà state đang giữ.

Nếu xóa state amount trước khi xác định phần ảnh hưởng tới tổng, ứng dụng có thể không biết cần giảm bao nhiêu. Một giao dịch hoặc nguồn state có thẩm quyền cần cung cấp cả trạng thái trước và sau theo thiết kế.

Tombstone không phải “delete amount 0”. Bỏ qua khác biệt đó có thể khiến consumer vừa làm mất marker, vừa không biết tổng nào đã được điều chỉnh.

## 7. Tombstone và việc giữ mốc xóa

### 7.1. Phân biệt ba biểu diễn rỗng

| Biểu diễn | Ý nghĩa cần phân biệt trong bài |
|---|---|
| Delete có version 4 và không có amount | Thay đổi nghiệp vụ xóa đơn, nâng mốc version |
| Value thông điệp rỗng cho key O1 | Tombstone, không làm mất marker nghiệp vụ của tình huống |
| Upsert có amount bằng 0 | Một giá trị hoạt động nếu hợp đồng cho phép; không phải dữ kiện đã có trong fixture |

Chuỗi ký tự `"null"`, object có trường null và một value thật sự rỗng không tự là cùng trường hợp. Adapter cần nhận diện theo thông điệp đã quan sát, không chỉ theo cách công cụ in ra màn hình.

### 7.2. Rỗng ở log không bắt buộc rỗng ở kho kiểm soát version

Tombstone có vai trò trong mô hình log/key của hệ thống nguồn và cách lưu giữ tương ứng. Consumer xây dựng trạng thái nghiệp vụ có thể cần giữ một marker riêng để chống replay cũ.

Trong tình huống này, quy tắc đã được chỉ rõ: tombstone không làm mất version xóa 4. Không dùng một thao tác xóa map khi thấy value rỗng nếu map đó là nơi duy nhất nhớ version cao nhất.

Nếu một nhánh downstream khác cũng cần biết đơn bị xóa, hãy xác định giao thức đầu ra cho nhánh đó. Việc consumer giữ marker không đồng nghĩa nó phải gửi marker như một đơn hoạt động vào bảng phân tích.

### 7.3. Giữ marker bao lâu?

Marker cần tồn tại trong toàn bộ ba lượt đối chiếu của bài, kể cả sau khi dừng và khởi động lại. Không có TTL cho marker trong dữ kiện, nên không tự thêm thời hạn xóa vào phép giải.

Trong hệ thống thực, thời hạn phải phù hợp với cửa sổ replay, việc sao chép dữ liệu lịch sử, nguồn snapshot và các nơi có thể gửi lại bản cũ. Nếu marker bị dọn nhưng vẫn có thể gặp dữ liệu trước delete, phải có một lớp khác đủ để quyết định bản nào cũ.

Tăng thời hạn sau khi marker đã bị xóa không tự khôi phục bằng chứng version cũ. Tương tự, log được lưu giữ theo một chính sách không tự bảo đảm consumer luôn dựng lại được mọi version marker theo một cách tùy ý. Cần xác định nguồn khôi phục có thẩm quyền và ranh giới dữ liệu.

### 7.4. Nguồn version phải thật sự so sánh được

Bài dùng version số tăng theo đơn và giữ qua các lần phát lại. Nếu nguồn thật có thể đặt lại version sau khi tái sử dụng ID hoặc có nhiều hệ cùng tự cấp version cho một khóa, phép so sánh đơn giản có thể không còn đủ.

Khi đó cần một danh tính đầy đủ hơn, thế hệ thực thể hoặc cơ chế thứ tự có thẩm quyền được nguồn cung cấp. Không sửa fixture bằng cách thêm thế hệ; hãy ghi đó là điều kiện cần kiểm tra khi chuyển bài mô phỏng sang môi trường thật.

## 8. Phần tự thực hành

Hãy tạo bảng trước khi xem đáp án ở các mục sau. Mỗi dòng cần có:

```text
địa chỉ nguồn và khóa
version/trạng thái trước
op, version, amount nhận
quyết định: áp dụng, bỏ trùng, bỏ cũ, giữ marker tombstone hoặc xung đột
lý do so sánh
O1/O2/O3 và tổng hoạt động sau dòng
vị trí đọc kế tiếp theo P0, P1
vị trí đã lưu tại mốc của kịch bản dừng
```

Làm ba lượt độc lập:

1. Chạy liên tục từ snapshot qua đủ tám dòng theo thứ tự đề.
2. Lưu `(12, 21)` sau ba dòng, ghi tiếp O3 và delete O1 rồi dừng trước cập nhật tiến độ; giữ đích đã ghi và khởi động lại từ mốc đã lưu.
3. Dựng lại sạch từ đúng snapshot ban đầu và đọc toàn bộ fixture, không tái sử dụng state cuối của lượt trước.

Các lượt có thể được tính tay hoặc thực hiện trong môi trường thử cách ly. Phần bài học này không yêu cầu chạy thao tác reset/xóa state trên một pipeline đang phục vụ.
## 9. Tự đối chiếu: áp dụng liên tục từng dòng

Ký hiệu:

```text
2/100: đang hoạt động, version 2, amount 100
D4: không hoạt động, giữ marker deleted version 4
—: chưa có state cho khóa
N = (N0, N1): offset đọc kế tiếp của lượt xử lý theo từng partition
```

Với fixture này, vị trí bắt đầu là `(10, 20)`. Các offset nhìn thấy được là liên tiếp trong từng partition, nên vị trí đọc tiếp sau một dòng tăng tới offset kế tiếp tương ứng. Đây là quy ước dữ kiện, không suy rộng thành số hàng của mọi log thật.

| Dòng | Bản ghi | Quyết định và lý do | O1 | O2 | O3 | Tổng | N sau dòng |
|---:|---|---|---|---|---|---:|---|
| Khởi đầu | Snapshot | Nạp cả giá trị và version | 2/100 | 1/60 | — | 160 | (10, 20) |
| 1 | P0:10, O1 v2 upsert 100 | Bỏ trùng: cùng version 2 và cùng amount 100 | 2/100 | 1/60 | — | 160 | (11, 20) |
| 2 | P1:20, O2 v2 upsert 75 | Áp dụng: v2 lớn hơn v1, thay 60 bằng 75 | 2/100 | 2/75 | — | 175 | (11, 21) |
| 3 | P0:11, O1 v3 upsert 120 | Áp dụng: v3 lớn hơn v2, thay 100 bằng 120 | 3/120 | 2/75 | — | 195 | (12, 21) |
| 4 | P1:21, O3 v1 upsert 40 | Áp dụng: chưa có state O3, tạo bản hoạt động | 3/120 | 2/75 | 1/40 | 235 | (12, 22) |
| 5 | P0:12, O1 v4 delete | Áp dụng: v4 lớn hơn v3, loại khỏi tập hoạt động, giữ D4 | D4 | 2/75 | 1/40 | 115 | (13, 22) |
| 6 | P0:13, O1 tombstone | Không đổi state nghiệp vụ, giữ D4 | D4 | 2/75 | 1/40 | 115 | (14, 22) |
| 7 | P0:14, O1 v3 upsert 120 | Bỏ cũ: v3 thấp hơn marker xóa v4 | D4 | 2/75 | 1/40 | 115 | (15, 22) |
| 8 | P1:22, O2 v3 upsert 90 | Áp dụng: v3 lớn hơn v2, thay 75 bằng 90 | D4 | 3/90 | 1/40 | 130 | (15, 23) |

### 9.1. Hai bước quyết định của O1

Ở dòng 5, O1 đang 3/120 nên delete version 4 có hiệu lực. State đổi từ hoạt động sang đã xóa và tổng giảm 120.

Ở dòng 7, O1 không còn trong tập hoạt động, nhưng tra cứu state kiểm soát thấy D4. Chính mốc đó làm điều kiện `3 < 4` đúng và ngăn tạo lại hàng 3/120.

Một lệnh upsert vô điều kiện ở dòng 7 sẽ làm O1 sống lại sai. Khi đó tổng cuối có thể thành `120 + 90 + 40 = 250` thay vì 130. Đây là hậu quả của lỗi quy tắc, không phải kết quả được chấp nhận của fixture.

### 9.2. Chuỗi tổng để đối chiếu giá trị thay thế

```text
Snapshot:                              160
Dòng 1: cùng giá trị/version             +0 -> 160
Dòng 2: O2 60 thành 75                  +15 -> 175
Dòng 3: O1 100 thành 120                +20 -> 195
Dòng 4: thêm O3                         +40 -> 235
Dòng 5: xóa O1                        -120 -> 115
Dòng 6: tombstone không đổi nghiệp vụ     +0 -> 115
Dòng 7: bỏ upsert cũ                     +0 -> 115
Dòng 8: O2 75 thành 90                  +15 -> 130
```

Dãy này cũng cho thấy vì sao không thể cộng amount của mỗi upsert như một giao dịch mới. O2 được thay hai lần, còn O1 cuối cùng không còn đóng góp vào tổng.

### 9.3. Các loại quyết định trong lượt liên tục

Tám dòng được chia theo hành động chính:

```text
4 upsert được áp dụng: dòng 2, 3, 4, 8
1 delete được áp dụng: dòng 5
1 bản cùng version và nội dung: dòng 1
1 tombstone giữ marker: dòng 6
1 bản thấp version bị bỏ: dòng 7
```

Không có xung đột cùng version khác nội dung trong tập dữ liệu. Tombstone và bản thấp version có cùng delta tổng bằng 0 nhưng không có cùng lý do xử lý.

## 10. Tự đối chiếu: dừng sau khi đích đã ghi

### 10.1. Hai loại tiến độ tại lúc dừng

Gọi C là vector vị trí đọc **đã lưu bền vững** dùng khi khởi động lại. N là vector đọc kế tiếp mà lượt xử lý hiện tại đã đạt sau khi giải quyết các dòng.

Sau dòng 3, lưu C bằng `(12, 21)`. Sau dòng 4 và 5, chưa cập nhật C:

| Mốc | Trạng thái đích | Tổng | N đã xử lý | C đã lưu |
|---|---|---:|---|---|
| Sau dòng 3 | O1 3/120; O2 2/75; chưa có O3 | 195 | (12, 21) | (12, 21) |
| Sau dòng 4 | O1 3/120; O2 2/75; O3 1/40 | 235 | (12, 22) | (12, 21) |
| Sau dòng 5 rồi dừng | O1 D4; O2 2/75; O3 1/40 | 115 | (13, 22) | (12, 21) |

Bài giả định tác động đích đã bền vững: O3 tồn tại, O1 không hoạt động và marker D4 vẫn giữ được sau khởi động. Không dùng N chưa lưu để thay C khi phục hồi.

### 10.2. Trạng thái khởi động lại

Lượt mới bắt đầu đọc từ:

```text
P0 offset 12
P1 offset 21
```

State đích không quay lại snapshot đầu. Nó vẫn là O1 D4, O2 2/75 và O3 1/40, tổng 115.

Các dòng chưa nằm trước C là dòng 4, 5, 6, 7, 8. Theo thứ tự thực hành đã cho, đọc lại tập con này từ dòng 4. P1:21 và P0:12 là hai bản đã có tác động trước khi dừng nhưng vẫn xuất hiện lại theo điểm đọc đã lưu.

### 10.3. Bảng xử lý sau khởi động

| Dòng gốc | Bản ghi đọc lại | Quyết định và lý do | O1 | O2 | O3 | Tổng | N của lượt mới |
|---:|---|---|---|---|---|---:|---|
| Trước đọc | — | Giữ state đích, bắt đầu từ C | D4 | 2/75 | 1/40 | 115 | (12, 21) |
| 4 | P1:21, O3 v1 upsert 40 | Bỏ trùng: O3 đã v1 và amount 40 | D4 | 2/75 | 1/40 | 115 | (12, 22) |
| 5 | P0:12, O1 v4 delete | Bỏ trùng: O1 đã deleted v4 | D4 | 2/75 | 1/40 | 115 | (13, 22) |
| 6 | P0:13, O1 tombstone | Giữ D4, không xóa state kiểm soát | D4 | 2/75 | 1/40 | 115 | (14, 22) |
| 7 | P0:14, O1 v3 upsert 120 | Bỏ cũ: v3 nhỏ hơn mốc xóa v4 | D4 | 2/75 | 1/40 | 115 | (15, 22) |
| 8 | P1:22, O2 v3 upsert 90 | Áp dụng thay thế: O2 từ 75 thành 90 | D4 | 3/90 | 1/40 | 130 | (15, 23) |

Trong lượt đọc lại, chỉ dòng 8 làm thay đổi trạng thái nghiệp vụ. Dòng 4 và 5 không gây cộng hoặc trừ thêm. Các bản bị bỏ tác động và tombstone vẫn được giải quyết để vị trí đọc tiếp đi qua chúng.

Sau khi lưu tiến độ cuối thành công, C trở thành `(15, 23)`. Nếu dừng trước khi lưu, lần đọc lại tiếp theo vẫn có thể xảy ra và cùng quy tắc phải giữ được kết quả.

### 10.4. Vì sao dấu xóa phải bền vững cùng trạng thái?

Nếu lúc dừng chỉ xóa hàng hoạt động nhưng marker còn trong RAM, khởi động lại có thể không biết O1 đã ở version 4. Dòng 7 khi đó có thể được nhận như một khóa chưa có.

Nếu vẫn giữ marker nhưng cập nhật tổng bị tách ra và chưa bảo vệ, retry có thể bỏ dòng delete trong khi tổng còn tính O1. State theo khóa đúng chưa tự chứng minh một bảng tổng độc lập cũng đúng.

Vì vậy, ranh giới phục hồi cần bao gồm những dữ liệu mà quyết định “đã áp dụng” dựa vào. Với mô hình một bảng, trạng thái hoạt động được dựng từ cùng hàng kiểm soát giúp giảm một phần chênh lệch. Với nhiều đích, cần giao thức phối hợp hoặc đối soát tương ứng.

## 11. Tự đối chiếu: dựng lại từ snapshot ban đầu

Tạo một đích thử độc lập với state:

```text
O1 -> version 2, active, amount 100
O2 -> version 1, active, amount 60
O3 -> chưa có
N bắt đầu -> (10, 20)
```

Đọc đủ tám dòng theo thứ tự fixture, áp dụng cùng bộ quy tắc. Lượt này cho đúng bảng mục 9, bao gồm dòng 1 bỏ trùng với snapshot và dòng 7 bỏ cũ sau delete/tombstone.

Kết quả cuối cần đối chiếu theo cả dữ liệu hoạt động và marker:

| Khóa | Version cao nhất được giữ | Trạng thái | Amount hoạt động |
|---|---:|---|---:|
| O1 | 4 | Đã xóa | Không có |
| O2 | 3 | Đang hoạt động | 90 |
| O3 | 1 | Đang hoạt động | 40 |

| Lượt thử | Tổng cuối | Vị trí đọc kế tiếp | O1 có bị khôi phục không? |
|---|---:|---|---|
| Liên tục | 130 | (15, 23) | Không, giữ D4 |
| Dừng rồi khởi động lại | 130 | (15, 23) | Không, giữ D4 |
| Dựng lại từ snapshot | 130 | (15, 23) | Không, giữ D4 |

Chỉ so tổng chưa đủ vì những sai lệch khác nhau có thể bù trừ. Hãy kiểm tra từng khóa, marker xóa, lý do xử lý dòng cũ và vector vị trí cuối.

Dựng lại từ snapshot khác với giữ nguyên state cuối rồi đọc lại từ đầu. Phép thứ nhất kiểm tra khả năng tái tạo từ điểm khởi đầu; phép thứ hai kiểm tra khả năng lặp trên state đã tiến. Không trộn trạng thái khởi đầu khi báo kết quả.

## 12. Kết luận tiến độ cuối theo từng phân vùng

Bản ghi cuối của fixture ở P0 là offset 14, ở P1 là offset 22. Sau giải quyết đủ dữ liệu, vị trí kế tiếp là:

```text
N0 = 15
N1 = 23
```

Nếu đây cũng là hai end position của log, cùng quy ước offset tiếp theo sau dữ liệu cuối:

```text
E0 = 15 -> lag_P0 = E0 - N0 = 0
E1 = 23 -> lag_P1 = E1 - N1 = 0
```

Kết luận lag bằng 0 chỉ đúng theo điều kiện đó. Một topic thật có thể đã nhận thêm dữ liệu sau mốc cuối của bản mẫu. Cần đo end position và loại tiến độ đang dùng ở cùng phạm vi.

Nếu N đã đạt cuối nhưng C còn `(12, 21)`, lag theo vị trí đã lưu chưa thể gọi bằng 0. Nếu client mới fetch tới cuối nhưng sink chưa hoàn tất, đó cũng chưa phải kết quả đích đã bắt kịp.

Không so offset 15 với 23 để tạo thứ tự giữa P0 và P1. Không đổi lag offset thành số giây khi đề không cung cấp timestamp/đo lường thời gian. Fixture chỉ hỗ trợ kết luận về trạng thái và vị trí đã định nghĩa.
## 13. Chuyển quy tắc sang thông điệp Debezium thật

Fixture là dữ liệu mô phỏng sau chuyển đổi. Khi thực hành Debezium, lưu một thông điệp thật từ môi trường thử và chỉ rõ cách ánh xạ từng trường, như yêu cầu của tình huống `phat-lai-cdc`.

Không viết lại sáu cột CSV thành JSON rồi gọi đó là thông điệp Debezium đã quan sát. Cần giữ bằng chứng key, value và metadata Kafka từ công cụ đọc, cùng thông tin connector, phiên bản, serialization và các bước biến đổi có liên quan.

### 13.1. Bảng ánh xạ tối thiểu

| Trường/khái niệm chuẩn hóa | Bằng chứng cần ghi từ mẫu thật | Điều phải xác nhận |
|---|---|---|
| `order_id` | Đường dẫn trường key/payload thực sự được dùng | Khóa vẫn lấy được khi value rỗng không? |
| `partition`, `offset` | Metadata Kafka của đúng topic | Không nhầm với vị trí log tại nguồn hoặc version nghiệp vụ |
| `version` | Trường có ý nghĩa phiên bản nghiệp vụ theo đơn | Tăng trong phạm vi nào, có cho delete không? |
| `upsert` | Biểu diễn thay đổi thật và quy tắc chuẩn hóa | Amount là giá trị thay thế hay delta? |
| `delete` | Thông tin xác định bản xóa và mốc version dùng để áp dụng | Có giữ được marker so sánh sau khi xóa không? |
| `tombstone` | Value rỗng thực tế cùng key | Không biến nó thành upsert version 0 hoặc xóa marker |
| `amount` | Trường nguồn và cách giải mã kiểu/đơn vị | Phân biệt không có trường, null và giá trị bằng 0 |
| Metadata nguồn CDC | Trường nguồn thực sự có trong mẫu, nếu có | Giữ riêng với địa chỉ Kafka và version nghiệp vụ |

Một thông điệp mẫu có thể chỉ thuộc một loại thay đổi. Với loại chưa quan sát, ghi rõ chưa có bằng chứng và thu thêm mẫu tương ứng khi thực hiện phần đó của lab. Không suy ra chi tiết delete/tombstone chỉ từ một mẫu upsert.

Nếu mẫu thật không có trường version nghiệp vụ đáp ứng hợp đồng, hãy ghi nhận điều kiện còn thiếu. Không lấy offset Kafka đổi tên thành version, vì dòng phát lại ở offset cao có thể mang trạng thái nghiệp vụ cũ như fixture đã minh họa.

### 13.2. Không bỏ metadata cần để giải thích quyết định

Kết quả chuẩn hóa nên giữ tham chiếu về nguồn/topic, partition, offset và phiên bản adapter. Khi một dòng bị bỏ vì cũ hoặc xung đột, cần tìm lại được bản gốc cùng mốc version mà consumer đã so sánh.

Một log quyết định có thể lưu:

```text
origin, order_id, incoming_version
stored_version_before, stored_deleted_before
decision, reason
stored_version_after, stored_deleted_after
source_next_position_when_protected
```

Không cần sao chép mọi payload hoặc bí mật vào từng log. Có thể dùng tham chiếu bền vững và quyền truy cập phù hợp. Các credential kết nối Kafka hoặc database không thuộc bằng chứng cần đưa vào bài nộp.

Bản ghi quyết định giúp đối soát nhưng không tự là giao dịch cập nhật state. Nếu cần dựa vào nó để phục hồi, nó cũng phải thuộc giao thức nhất quán được thiết kế rõ.

### 13.3. Ranh giới snapshot và log trong môi trường thật

Bài cung cấp sẵn snapshot và dãy log cần đọc. Khi triển khai, việc phối hợp hai nguồn này cần một ranh giới nhất quán: không bỏ thay đổi phát sinh trong khi snapshot, cũng không tính chồng dữ liệu trùng như một tác động mới.

Quy tắc cùng version/cùng nội dung xử lý được phần trùng của fixture, nhưng không tự chứng minh mọi cách lấy snapshot tùy ý là đúng. Cần biết connector/runtime tạo snapshot và tiếp tục log theo giao thức nào, rồi ghi nhận metadata tương ứng khi thực hành.

Tương tự, nguồn cần cung cấp version có ý nghĩa như đã dùng. Một lỗi logic ở adapter có thể làm delete mất version hoặc tombstone mất key, khiến bộ xử lý đích không còn đủ thông tin để áp dụng đúng.

## 14. Bài tập củng cố

Các câu hỏi dựa trên đúng tám dòng của tình huống. Câu hỏi tổng quát được ghi riêng và không bổ sung dòng vào kết quả chính.

### Bài 1: Vì sao phải nhớ bản xóa?

Sau P0:12, O1 không còn trong bảng hoạt động. Nếu consumer cũng xóa mọi state version của O1, dòng P0:14 có thể gây điều gì? Nêu state cần tồn tại để ngăn kết quả đó.

### Bài 2: So sánh offset và version

P0:14 được đọc sau P0:12 nhưng mang version 3 thay vì 4. Hãy viết phép so sánh quyết định tác động. Có thể dùng P1:22 để kết luận nó mới hơn về nghiệp vụ so với P0:14 không?

### Bài 3: Cùng version và nội dung

Tại snapshot, O1 đã có version 2 bằng 100. Vì sao dòng 1 không làm tăng tổng lên 260? Khi đọc lại delete version 4 sau dừng, vì sao không giảm tổng thêm 120?

### Bài 4: Tombstone

Nêu hành động với dòng P0:13. Nó có cung cấp version mới không? Có thể coi value rỗng là upsert amount 0 hoặc dùng offset 13 làm version không?

### Bài 5: Tổng và vị trí ở ranh giới dừng

Tính trạng thái hoạt động, tổng, N và C sau khi đã ghi O3 và xóa O1 nhưng chưa lưu tiến độ mới. Khi bắt đầu lại từ C, hai dòng đã tạo tác động được xử lý như thế nào?

### Bài 6: Kết quả cần nộp

Nêu state cuối O1/O2/O3, tổng và vị trí đọc kế tiếp của mỗi partition. Nếu hai end position cũng là 15 và 23, lag tương ứng bằng bao nhiêu? Có thể chỉ dùng tổng để chứng minh ba lượt giống nhau không?

### Bài 7: Hai writer cạnh tranh

Tình huống tổng quát độc lập: một worker đã đọc state cũ trước khi worker khác ghi version xóa mới. Vì sao so version trong ứng dụng rồi ghi vô điều kiện không đủ? Nêu yêu cầu tại nơi lưu trữ.

### Bài 8: Cùng version nhưng khác trạng thái

Tình huống tổng quát độc lập: cùng một khóa và version nhưng amount hoặc loại hành động khác với state hiện có. Cần làm gì thay vì chọn bản đến sau? Tiến độ nguồn phải gắn với việc bảo vệ thông tin lỗi ra sao?

### Bài 9: Marker trong bộ nhớ

Một chương trình giữ version xóa chỉ trong RAM, còn database chỉ có bảng đơn hoạt động. Nó vượt qua lượt liên tục nhưng có đủ điều kiện vượt qua lượt dừng/khởi động lại không? Phần nào cần được khôi phục bền vững?

### Bài 10: Kiểm chứng mẫu thật

Mẫu thật có một value rỗng và một key, nhưng công cụ xuất CSV đã làm mất key. Có thể dùng dòng CSV đó để áp dụng quy tắc tombstone theo từng đơn không? Bài nộp cần giữ bằng chứng gì?

## 15. Tự đối chiếu phần củng cố

**Bài 1.** Khi không có marker, consumer có thể coi upsert O1 version 3 là một đơn chưa có và insert lại. Cần giữ O1 ở trạng thái deleted với version cao nhất 4. Sự vắng mặt trong bảng hoạt động không thay cho bằng chứng đã xóa.

**Bài 2.** So `incoming version 3 < stored version 4`, nên bỏ tác động và giữ D4. Offset chỉ so trong cùng partition; không dùng P1:22 và P0:14 để suy ra một thứ tự nghiệp vụ chung. Version cũng chỉ so theo đúng khóa.

**Bài 3.** Dòng 1 cùng version và nội dung với snapshot nên giữ tổng 160. Delete đọc lại cùng version 4 và cùng trạng thái đã xóa nên là tác động lặp; O1 không còn amount hoạt động để trừ thêm. Tổng trước cập nhật O2 cuối vẫn 115.

**Bài 4.** Giải quyết bản ghi tombstone và giữ nguyên marker D4. Nó không cung cấp version mới. Không gán amount 0, version 0 hoặc offset 13 vào version nghiệp vụ. Ba loại giá trị đó có ngữ nghĩa khác nhau.

**Bài 5.** Bảng hoạt động có O2 2/75 và O3 1/40, tổng 115; O1 có marker D4. N đã đạt `(13, 22)` nhưng C vẫn `(12, 21)`. Khi đọc lại, O3 v1/40 và delete O1 v4 đều là cùng trạng thái đã được chấp nhận, nên không cộng hoặc trừ lần nữa.

**Bài 6.** O1 deleted v4, không hoạt động; O2 active v3/90; O3 active v1/40. Tổng 130, vị trí tiếp theo P0 15 và P1 23. Với end position tương ứng và cùng loại tiến độ đã đạt, lag từng partition bằng 0. Cần so cả từng khóa, marker và vector tiến độ, vì tổng bằng nhau có thể che lỗi bù trừ.

**Bài 7.** State đã đổi sau lần đọc của worker cũ, nên kiểm tra trước đó không còn đủ để cho phép ghi. Cần điều kiện version và thao tác thay state được bảo vệ cùng nhau tại sink bằng giao dịch, khóa/conditional write phù hợp; trường hợp chưa có hàng cũng cần chịu được cạnh tranh.

**Bài 8.** Báo xung đột, giữ bằng chứng nội dung cũ/mới hoặc tham chiếu nguồn cùng version; không ghi đè âm thầm. Có thể dừng hoặc chuyển nhánh theo chính sách, nhưng phải bảo vệ thông tin cần xử lý trước khi coi vị trí đã giải quyết theo giao thức.

**Bài 9.** Chưa đủ. Sau restart, RAM mất marker và một upsert cũ có thể khôi phục đơn. Mốc version xóa cần lưu/khôi phục từ nơi có thẩm quyền, nhất quán với trạng thái đích và ranh giới đọc lại; cache chỉ là phần tăng tốc.

**Bài 10.** Không đủ để quyết định theo đơn vì không còn biết tombstone thuộc khóa nào. Cần giữ key gốc, value rỗng thực tế và metadata topic/partition/offset, rồi chỉ ra cách adapter nhận diện và ánh xạ chúng. Một dòng CSV đã mất dữ kiện không thay bằng chứng thông điệp gốc.

## 16. Tiêu chí hoàn thành bài thực hành

Bài nộp cần có bảng sau từng dòng cho lượt liên tục và lượt đọc lại, cùng kết quả dựng lại độc lập từ snapshot. Mỗi quyết định cần giải thích bằng version/state, không chỉ ghi một tổng cuối.

Các mốc phải đối chiếu được là tổng 195 sau ba dòng đầu; C `(12, 21)` trước phần ghi thêm; tổng 115 lúc dừng sau O3 và delete O1; cuối cùng O2 v3/90 và O3 v1/40 cho tổng 130. Marker O1 deleted v4 vẫn tồn tại và upsert cũ không làm đơn hoạt động trở lại.

Vị trí cuối là `(15, 23)` theo từng partition. Kết luận lag bằng 0 phải kèm điều kiện end position đúng bằng các mốc đó và loại tiến độ đang đo đã được lưu/xử lý như mô tả.

Khi thực hành với Debezium, bổ sung mẫu thật và bảng ánh xạ từng trường. Nếu mẫu không đáp ứng điều kiện của mô hình, ghi rõ phần còn thiếu thay vì gán một ý nghĩa khác cho offset hoặc value rỗng.

Việc áp dụng đúng một delete cần giữ được cả kết quả “không còn hoạt động” và bằng chứng “đã xóa ở phiên bản nào”. Trong tình huống này, chính cặp thông tin đó làm các lượt chạy hội tụ, dù có tombstone, phát lại dữ liệu cũ và đọc lại sau dừng.