# Duy trì tính idempotent khi chạy lại cùng một khoảng dữ liệu

Một lần tải tăng dần có thể ghi đích thành công rồi lỗi trước khi lưu tiến độ. Khi chạy lại, pipeline đọc đúng khoảng dữ liệu vừa xử lý. Nếu phép ghi cộng thêm hoặc append không nhận diện dữ liệu đã có, cùng một khoảng sẽ tạo tác động hai lần.

Tính idempotent cho phép áp dụng lại cùng một công việc mà không làm tăng thêm tác động nghiệp vụ ngoài kết quả đã định. Muốn có tính chất này, cần xác định công việc đang lặp là gì, giữ ổn định đầu vào và bảo vệ các thao tác đích. Chỉ đặt một cột `batch_id` hoặc dùng một câu lệnh MERGE chưa đủ để chứng minh toàn bộ lần tải có thể chạy lại an toàn.

Bài học xây dựng một lần tải hữu hạn với cập nhật, xóa, bản sao và phiên bản cũ. Từ đó, chúng ta thiết kế danh tính công việc, cách ghi state và aggregate, rồi phân tích các điểm lỗi và cạnh tranh giữa nhiều lần chạy. Dữ kiện, SQL và mã giả phục vụ học tập, chưa được thực thi trên một nền tảng cụ thể.

## 1. Idempotent ở ranh giới nào?

### 1.1. Cùng ý định công việc không tạo thêm tác động

Nếu một thao tác đặt trạng thái chuẩn của O1 thành version 3, amount 110, thực hiện lại đúng thao tác đó không nên làm O1 thành 220 hoặc tạo hai hàng O1.

Có thể diễn đạt trên trạng thái nghiệp vụ S và công việc cố định W:

```text
apply(W, apply(W, S)) = apply(W, S)
```

Công thức không yêu cầu số dòng audit hay số lần retry giữ nguyên. Log vận hành có thể ghi thêm lần thử; dữ liệu nghiệp vụ và tập kết quả đang phục vụ phải giữ đúng hợp đồng.

Một cột `processed_at = now()` có thể thay đổi sau mỗi lần chạy. Nếu cột đó làm downstream coi là một cập nhật mới, sinh trigger hoặc thay đổi phiên bản nghiệp vụ, nó không còn chỉ là metadata vô hại. Cần tách lịch sử attempt khỏi trường trạng thái chuẩn khi không muốn tác động lặp.

### 1.2. Giao lại dữ liệu là hành vi cần dự kiến

Những tình huống phổ biến gồm:

- Sink đã commit nhưng phía gửi không nhận xác nhận.
- Tiến độ nguồn hoặc checkpoint chưa được lưu sau khi đích đã thay đổi.
- Scheduler gửi lại một công việc sau timeout.
- Người vận hành chạy lại cùng khoảng để kiểm tra hoặc khôi phục.
- Hai worker vô tình cùng thực hiện một phạm vi.

Đọc lại không tự là lỗi dữ liệu. Điều cần bảo vệ là cùng một sự kiện, trạng thái hoặc phần điều chỉnh không bị áp dụng thêm ngoài ý nghĩa của nó.

### 1.3. Idempotent không đồng nghĩa mọi thứ tự chạy đều đúng

Một lệnh đặt tổng ngày D thành 110 có thể idempotent khi lặp liên tiếp. Nếu một job mới đã tính tổng D thành 150, job cũ chạy lại đặt 110 vẫn có thể làm lùi kết quả.

Vì vậy, cần kiểm tra hai thuộc tính riêng:

```text
Lặp cùng công việc:
    không tạo thêm tác động.

Cạnh tranh hoặc xen kẽ công việc khác:
    không cho kết quả cũ thay kết quả có thẩm quyền mới hơn.
```

Phiên bản, mốc đầu vào và quyền ghi giúp giải quyết câu hỏi thứ hai. Một upsert không điều kiện có thể đáp ứng một phần câu hỏi thứ nhất mà vẫn thất bại ở câu hỏi thứ hai.

## 2. Định nghĩa một khoảng dữ liệu có thể chạy lại

### 2.1. Biên đọc phải có quy ước

Một khoảng nguồn có thể được mô tả bằng `[L, U)`: gồm điểm bắt đầu, không gồm điểm kết thúc. Với nguồn phân vùng, L và U có thể là các vector vị trí, không phải một offset chung.

Khoảng số học chưa tự đủ nếu nguồn có thể thay nội dung bên trong khoảng. Cần biết dữ liệu đầu vào là một log bất biến, snapshot có phiên bản hay bảng hiện tại có thể đổi giữa hai lần đọc.

Nếu đọc lại cùng khoảng ngày trên một bảng hiện tại đã bị sửa, lần sau có thể là một công việc khác về dữ liệu dù chuỗi ngày trong tham số giống nhau. Ghi rõ mục tiêu là tái lập một input snapshot hay tính lại theo dữ liệu mới nhất.

### 2.2. Chốt cả phụ thuộc phép tính

Một công việc có thể phụ thuộc vào logic, schema, tham chiếu tỷ giá/phân loại, timezone và chính sách xóa. Khi các thành phần này đổi, kết quả có thể đổi dù khoảng raw không đổi.

Để tái lập, cần chốt các version liên quan hoặc giữ cơ chế đọc đúng bản. Để sửa theo định nghĩa mới, cần một lần tính mới với cách thay thế/điều chỉnh kết quả được kiểm soát, thay vì coi là một retry vô hại.

### 2.3. Tách danh tính công việc khỏi lần thử

| Danh tính | Ví dụ vai trò | Có thay qua retry cùng ý định không? |
|---|---|---|
| Event key | Nhận diện sự kiện nghiệp vụ | Không |
| Entity key | Nhận diện hàng state đích | Không |
| Work ID | Nhận diện phạm vi, input và phép tính đã chốt | Không, khi tiếp tục cùng công việc |
| Attempt ID | Nhận diện một lần thực thi | Có thể thay |
| Published version | Nhận diện bản kết quả có thẩm quyền | Theo giao thức công bố, không tự tăng vì mỗi lần gửi lại |

Work ID có thể liên kết với một manifest gồm nguồn, biên, snapshot, logic và reference version. Nếu tái dùng Work ID với nội dung manifest khác, phải phát hiện xung đột thay vì âm thầm trộn kết quả.

Một định danh ngẫu nhiên mới mỗi lần scheduler retry không ngăn được tác động trùng. Nó chỉ giúp ghi log các lần chạy nếu không có danh tính công việc ổn định ở lớp bảo vệ.

## 3. Bộ dữ liệu thực hành

Nguồn là một log `checkout` bất biến có vị trí sequence. Bài giả định nguồn xác nhận prefix đầy đủ tới end position đã chốt, không có bản ghi sequence thấp mới xuất hiện sau đó. Không suy bảo đảm này từ mọi cột số tự tăng trong hệ thống thật.

Mọi ngày nghiệp vụ dùng UTC năm 2026. Amount có cùng một đơn vị số tiền học tập; không gán loại tiền. Upsert là ảnh giá trị thay thế và version tăng theo từng order.

### 3.1. State đích trước lần tải

| Order | Version | Created date | Trạng thái | Amount hoạt động |
|---|---:|---|---|---:|
| O1 | 1 | 2026-05-01 | Đang hoạt động | 100 |
| O2 | 1 | 2026-05-01 | Đang hoạt động | 60 |

Tổng amount hoạt động ban đầu là 160. State đầu tương ứng với vị trí đọc tiếp đã lưu 201. Chưa có O3 hoặc O4.

Metric phục vụ là count và tổng amount của các order đang hoạt động, nhóm ngày tạo đơn UTC. Đây là metric snapshot trạng thái, không phải tổng các sự kiện upsert hoặc số tiền giao dịch đã thu.

### 3.2. Khoảng tải `[201, 208)`

| Seq | Event ID | Order | Version | Op | Created date | Amount |
|---:|---|---|---:|---|---|---:|
| 201 | E201 | O1 | 2 | upsert | 2026-05-01 | 120 |
| 202 | E202 | O3 | 1 | upsert | 2026-05-02 | 40 |
| 203 | E203 | O2 | 2 | delete | 2026-05-01 | — |
| 204 | E204 | O1 | 3 | upsert | 2026-05-01 | 110 |
| 205 | E202 | O3 | 1 | upsert | 2026-05-02 | 40 |
| 206 | E206 | O4 | 1 | upsert | 2026-05-02 | 50 |
| 207 | E207 | O1 | 2 | upsert | 2026-05-01 | 120 |

Seq 205 là lần giao lại cùng sự kiện E202, cùng nội dung nghiệp vụ. Seq 207 là một lần ghi mới của dữ liệu nghiệp vụ cũ: Event ID E207 khác nhưng O1 version 2 thấp hơn version 3 đã được chấp nhận.

Hai hiện tượng cần hai quy tắc: nhận diện cùng sự kiện và từ chối state thấp version. Khử trùng chỉ theo Event ID không tự chặn seq 207.

Delete của O2 phải giữ marker version 2 dù không còn hàng hoạt động. Dấu `—` không phải amount 0; delete không cung cấp một amount mới để cộng.

### 3.3. Công việc và đề thực hành

Chốt một work manifest:

```text
Nguồn: checkout, log fixture bất biến
Biên: start inclusive 201, end exclusive 208
State khởi đầu: snapshot đã cho, tiến độ next = 201
Logic: thay state theo version; giữ marker delete
Metric: active order count/amount theo ngày tạo UTC
Tác động ngoài: không có trong fixture
```

Tự tính state sau từng dòng, các ngày metric cần tính lại và kết quả cuối. Sau đó chạy lại cùng khoảng trên state đã có, rồi mô tả một lỗi sau seq 203 khi sink đã ghi nhưng tiến độ chưa lưu.

Lượt tái lập từ state khởi đầu phải được cách ly khỏi lượt retry trên state đã tiến. Chúng là hai cách kiểm chứng khác nhau; không cộng kết quả của chúng vào cùng một tổng.

## 4. Chọn loại đầu ra trước khi chọn cách ghi

| Đầu ra | Khóa và ngữ nghĩa cần bảo vệ | Mẫu ghi phù hợp để phân tích |
|---|---|---|
| Tập sự kiện chuẩn | Một hàng cho mỗi source/Event ID | Insert có ràng buộc duy nhất, so payload khi trùng |
| Current state | Một ảnh có thẩm quyền cho mỗi order | Ghi có điều kiện version, giữ marker xóa |
| Aggregate snapshot | Một bộ metric cho mỗi nhóm/phạm vi | Thay thế đầy đủ, có version/quyền công bố |
| Delta điều chỉnh | Một tác động có định danh | Ledger cùng transaction cập nhật hoặc giao thức tương đương |
| Tập file | Một tập dữ liệu được commit | Staging file và manifest/snapshot công bố có danh tính |

Không dùng cùng một quy tắc append cho mọi đầu ra. Một hàng snapshot tổng 110 có nghĩa khác delta +110 dù cùng tên cột amount.

Một pipeline có thể lưu raw append-only để audit, nhưng reader phục vụ phải biết tập file/batch nào đã commit và lớp nào cung cấp sự kiện hoặc state duy nhất. Không coi mọi file attempt là dữ liệu nghiệp vụ mới.
## 5. Ghi current state theo version thay vì cộng mỗi lần gặp

### 5.1. Giữ state hoạt động và marker xóa

Một schema logic cho fixture:

```text
order_state:
    source, order_id                 -> khóa duy nhất
    latest_version
    deleted
    created_date
    amount                          -> chỉ có giá trị hoạt động khi chưa xóa
    nội dung/lineage đủ để so cùng version
```

Có thể giữ bảng hoạt động riêng, nhưng marker version xóa phải còn trong một nơi có thẩm quyền và được cập nhật nhất quán. Sau seq 203, O2 không thuộc tập hoạt động nhưng vẫn có deleted version 2.

Nếu chỉ xóa hàng và quên marker, một upsert O2 version 1 trong replay khác có thể được coi là khóa chưa có. Tính lặp an toàn của delete phụ thuộc vào thông tin còn giữ sau khi xóa.

### 5.2. Quy tắc trên một khóa

```text
apply_state(change):
    kiểm tra khóa, kiểu dữ liệu, op và version
    bắt đầu thao tác có bảo vệ cạnh tranh tại sink

    current = đọc state có thẩm quyền của khóa

    nếu current chưa có hoặc incoming.version > current.version:
        nếu upsert: đặt ảnh hoạt động mới
        nếu delete: đặt marker deleted, giữ version và lineage cần thiết
        trả APPLIED

    nếu incoming.version == current.version:
        nếu cùng trạng thái nghiệp vụ: trả ALREADY_PRESENT
        nếu khác nội dung: trả CONFLICT

    nếu incoming.version < current.version:
        trả STALE_IGNORED

    hoàn tất theo transaction/conditional-write protocol
```

Điều kiện và ghi phải được cưỡng chế cùng nhau. Hai worker cùng đọc một state cũ rồi ghi vô điều kiện vẫn có thể làm lùi version dù code có một nhánh so sánh trước đó.

Khi khóa chưa có, thao tác tạo cũng cần ràng buộc duy nhất hoặc cơ chế nguyên tử phù hợp. Một câu kiểm tra “chưa có” tại ứng dụng không đủ chịu cạnh tranh.

### 5.3. Cùng version phải so cả nội dung

O1 version 2/120 được gặp ở seq 201 và seq 207. Nếu state vẫn ở version 2/120, đó là cùng trạng thái. Nếu state đã ở version 3/110, bản version 2 là cũ và không được áp dụng.

Một bản có cùng version nhưng amount khác không được xem là retry thành công. Cần giữ bằng chứng source position, key, payload và version, rồi xử lý xung đột theo chính sách trước khi báo hoàn thành phạm vi.

Metadata attempt hoặc thời điểm nhận khác không tự là payload nghiệp vụ khác. Các trường được so phải có hợp đồng và cách chuẩn hóa rõ.

### 5.4. Không dùng amount làm delta của ảnh thay thế

O1 đổi từ amount 100 sang 120 rồi 110. Current state cuối phải là 110, không phải `100 + 120 + 110`.

Nếu duy trì một tổng tăng dần, phần chênh lệch cần được suy từ trạng thái trước và sau trong ranh giới được bảo vệ. Với fixture:

```text
O1 v1/100 -> v2/120: delta +20
O1 v2/120 -> v3/110: delta -10
O2 v1/60 -> deleted v2: delta -60
```

Khi gặp lại version đã có hoặc một version cũ, delta bằng 0. Không lấy riêng payload mới rồi cộng như một giao dịch phát sinh.

Bài ưu tiên tính lại aggregate từ current state chuẩn của phạm vi, vì cách này làm rõ việc retry. Với hệ thống dùng delta, cần thêm ledger tác động hoặc giao thức tương đương như phần sau.

## 6. Ghi aggregate bằng phép thay thế đầy đủ

### 6.1. Tập ngày bị ảnh hưởng

Các thay đổi trong batch liên quan hai ngày tạo đơn:

```text
G = {2026-05-01, 2026-05-02}
```

Sau khi current state đã có thẩm quyền, đọc toàn bộ order hoạt động thuộc G để tính candidate:

```sql
SELECT
    created_date,
    COUNT(*) AS active_order_count,
    SUM(amount) AS active_order_amount
FROM order_state
WHERE deleted = FALSE
  AND created_date IN (:day_1, :day_2)
GROUP BY created_date;
```

Cú pháp tham số danh sách/ngày cần điều chỉnh theo hệ quản trị. Đối với nguồn lớn, tập G có thể nằm trong bảng work scope để join thay vì nối chuỗi SQL.

Trong fixture, state đầu đã liệt kê toàn bộ các order trong phạm vi. Với hệ thật, candidate phải đọc cả order không đổi nhưng cùng nhóm ngày, không chỉ các order xuất hiện trong batch.

### 6.2. Thay phạm vi không phải cộng candidate vào kết quả cũ

Một cách ở mức ý tưởng:

```text
Trong một ranh giới công bố nhất quán:
    thay các nhóm trong G bằng candidate đầy đủ của G
    giữ nguyên các nhóm ngoài G
```

Nếu database hỗ trợ transaction phù hợp, có thể xóa các hàng aggregate trong G rồi insert candidate trong cùng transaction. Nếu dùng lakehouse, có thể dùng snapshot/replace-scope theo khả năng nền tảng.

Không xóa G rồi để người dùng nhìn thấy trạng thái rỗng giữa chừng nếu hợp đồng không cho phép. Không tự giả định hai lệnh SQL trên hai hệ khác nhau có transaction chung.

Chạy lại với cùng state nguồn của candidate sẽ tạo cùng count/sum. Trái lại, `existing_total = existing_total + candidate_total` sẽ cộng lại toàn bộ đóng góp đã có.

### 6.3. Candidate rỗng vẫn có ý nghĩa

Nếu một ngày bị xóa hết order hoạt động, GROUP BY không trả hàng cho ngày đó. Chỉ upsert những hàng hiện diện trong candidate sẽ để aggregate cũ tồn tại.

Cần thay đúng phạm vi G, hoặc phát hành hành động xóa/ghi 0 theo hợp đồng. Việc không có hàng mới không có nghĩa ngày đó không bị tác động.

Nếu chiều nhóm thay đổi, G cần gồm cả nhóm cũ và nhóm mới. Đọc chỉ payload sau thay đổi có thể không đủ biết nhóm nào cần loại đóng góp cũ, nhất là delete không chứa đầy đủ thuộc tính.

### 6.4. Một candidate phải có mốc đầu vào

Tính lại aggregate từ current state đang bị nhiều job sửa đồng thời có thể tạo một hỗn hợp dữ liệu không gắn với mốc được báo cáo. Cần snapshot/giao dịch hoặc một giao thức chốt đầu vào thích hợp.

Nếu candidate đại diện state tới end position 208, phải có cách chứng minh phạm vi state đó. Không ghi nhãn `input_end = 208` cho một bảng đã trộn thêm các thay đổi sau 208 mà không nói rõ.

Khi dùng state mới nhất để sửa mart bị chậm, có thể chọn một mốc mới được xác nhận thay vì tái tạo đúng candidate 208. Đó là một công việc được định nghĩa lại, cần quyền công bố và lineage tương ứng.

## 7. Sổ công việc không được trở thành dấu thành công sớm

### 7.1. Tách kế hoạch, đang chạy và hoàn tất

Một sổ điều khiển có thể lưu:

```text
work_id và manifest bất biến
attempt_id, owner/lease/epoch nếu có
start/end boundary và input snapshot
staging reference, quality status
state commit reference
aggregate candidate/publication reference
progress commit status
uncertain operations và lỗi cần tiếp tục
```

Một hàng `RUNNING` không phải bằng chứng đã có tác động. Nếu tiến trình chết sau khi giành công việc, worker tiếp theo phải có cơ chế nhận lại/kiểm tra và tiếp tục, không bỏ qua vĩnh viễn vì “work ID đã tồn tại”.

Nếu dùng lease, cần hiểu điều gì xảy ra khi lease hết hạn nhưng worker cũ vẫn chạy. Có thể cần fencing tại đích để từ chối quyền cũ. Lease trong scheduler không tự hủy một request đã gửi.

### 7.2. Hai thứ tự ghi độc lập đều có rủi ro

```text
Ghi work COMPLETED trước:
    lỗi trước khi cập nhật đích -> lần retry thấy hoàn tất và bỏ công việc thiếu.

Ghi đích trước:
    lỗi trước khi ghi work COMPLETED -> lần retry có thể áp dụng lại.
```

Với thứ tự thứ hai, sink idempotent giúp chấp nhận việc áp dụng lại. Nếu có transaction chung đúng phạm vi, có thể gắn kết quả và dấu hoàn thành trong cùng ranh giới. Nếu không, cần xác minh kết quả theo commit reference hoặc chạy lại an toàn trước khi chốt sổ.

Một marker ghi ở hệ A không tự bảo vệ tác động ở hệ B. Cần chỉ ra bước nào có thể đọc lại, bước nào cần tra cứu và dữ liệu nào cho biết kết quả trước đã có.

### 7.3. Chốt tiến độ nguồn sau trách nhiệm bắt buộc

Quy ước của fixture là mốc đọc tiếp chỉ được công bố 208 khi state, metric bắt buộc và tiến độ được bảo vệ theo giao thức. Nếu source tiến trước mà delete chưa áp dụng, lần chạy sau có thể không đọc lại phần bị thiếu.

Có kiến trúc tách extract watermark sau raw bền vững với watermark của các bước biến đổi. Khi đó, các bước sau phải có sổ công việc/đầu vào bền vững riêng để không mất batch. Không lấy watermark extract mới để nói mart đã cập nhật xong.

Tên tiến độ cần gắn với trách nhiệm, ví dụ raw persisted, state applied hoặc serving published. Một cột chung `last_success_time` dễ che chênh lệch giữa các giai đoạn.

## 8. Nếu cần dùng delta, giữ ledger cùng tác động

### 8.1. Ledger theo danh tính tác động ổn định

Một delta nên có effect key nhận diện cùng ý định thao tác, chẳng hạn:

```text
(metric_definition, source_event_identity, effect_kind)
```

Khóa cụ thể tùy mô hình. Không thêm attempt ID để retry biến thành một effect mới. Nếu hiệu ứng được tạo từ một chuyển đổi state, phải xác định đủ điều kiện để không phát lại delta của một bản đã bị version mới thay thế.

### 8.2. Marker và phép cộng cần cùng ranh giới

Mã giả:

```text
begin transaction
    thử tạo effect key theo ràng buộc nguyên tử
    nếu mới:
        áp dụng delta vào đúng aggregate
        lưu nội dung/kết quả tác động cần đối chiếu
    nếu đã có:
        xác nhận cùng nội dung; không cộng lại
        khác nội dung -> xung đột
commit
```

Nếu marker commit trước rồi tổng chưa tăng, retry có thể bị bỏ và gây thiếu. Nếu tổng commit trước rồi marker chưa có, retry có thể cộng thêm và gây thừa.

Cần một transaction hoặc một giao thức có thể chứng minh tương đương. Hai thao tác riêng lẻ vào hai kho không cùng giao dịch không đáp ứng mã giả chỉ vì chúng được gọi liền nhau.

### 8.3. Batch-level và event-level bảo vệ khác nhau

Đánh dấu work `[201,208)` đã hoàn tất có thể tránh áp lại nguyên batch trong một số giao thức. Nó không tự khử E202 bị giao hai lần ngay trong batch, hoặc cùng sự kiện xuất hiện trong hai khoảng đọc chồng.

Ngược lại, dedup theo Event ID không tự chặn E207 mang O1 version cũ, và không tự bảo đảm candidate aggregate cũ không ghi đè bản mới. Cần chọn các lớp bảo vệ theo tác động thực tế.

Thời hạn lưu ledger phải phù hợp retry/replay. Nếu xóa marker sau một ngày rồi replay một tháng trước, cùng event/effect có thể không còn được nhận diện. Tăng TTL về sau không tự phục hồi các marker đã mất.
## 9. Tự đối chiếu lượt áp dụng đầu tiên

Trong bảng, `v/a` là order đang hoạt động với version v và amount a; `D2` là marker đã xóa version 2. Tổng chỉ tính order hoạt động.

| Mốc | Quyết định | O1 | O2 | O3 | O4 | Count hoạt động | Tổng | Vị trí xử lý kế tiếp |
|---|---|---|---|---|---|---:|---:|---:|
| Ban đầu | Nạp state đã cho | 1/100 | 1/60 | — | — | 2 | 160 | 201 |
| Seq 201 | O1 v2 thay 100 bằng 120 | 2/120 | 1/60 | — | — | 2 | 180 | 202 |
| Seq 202 | Thêm O3 v1/40 | 2/120 | 1/60 | 1/40 | — | 3 | 220 | 203 |
| Seq 203 | Xóa O2, giữ D2 | 2/120 | D2 | 1/40 | — | 2 | 160 | 204 |
| Seq 204 | O1 v3 thay 120 bằng 110 | 3/110 | D2 | 1/40 | — | 2 | 150 | 205 |
| Seq 205 | Bỏ bản sao E202, không thêm O3 lần nữa | 3/110 | D2 | 1/40 | — | 2 | 150 | 206 |
| Seq 206 | Thêm O4 v1/50 | 3/110 | D2 | 1/40 | 1/50 | 3 | 200 | 207 |
| Seq 207 | Bỏ O1 v2 vì thấp hơn v3 | 3/110 | D2 | 1/40 | 1/50 | 3 | 200 | 208 |

Có năm lần thay state trong lượt đầu, một bản giao lại và một bản thấp version không đổi state. Tám trạng thái trong bảng gồm cả trạng thái khởi đầu, không phải tám bản ghi input.

Bảy lần giao có sáu Event ID khác nhau vì E202 xuất hiện hai lần. Tuy nhiên, sáu sự kiện riêng không đồng nghĩa sáu tác động state mới: E207 khác Event ID nhưng vẫn không được áp dụng vào current state vì version cũ.

### 9.1. Candidate aggregate cuối

| Ngày tạo UTC | Order hoạt động | Count | Tổng amount |
|---|---|---:|---:|
| 2026-05-01 | O1 | 1 | 110 |
| 2026-05-02 | O3, O4 | 2 | 90 |

Tổng count là 3 và amount là 200. Marker O2 D2 tồn tại trong state kiểm soát nhưng không được cộng vào aggregate hoạt động.

Nếu sink chỉ append một hàng cho mỗi upsert nhận được, cùng O1/O3 có thể xuất hiện nhiều lần. Một aggregate trên mọi hàng append đó không đại diện cho snapshot state của metric đã định nghĩa, dù raw vẫn có ích cho audit.

### 9.2. Tổng giống nhau chưa chứng minh state giống nhau

State đầu có tổng 160 và count 2. Sau seq 203 cũng tổng 160/count 2, nhưng dữ liệu đã khác: O2 bị xóa và O3 được thêm, O1 có amount mới.

Vì vậy, chỉ so count/sum có thể bỏ qua cả cập nhật và xóa đã xảy ra. Expected phải bao gồm key, version, trạng thái và amount của từng hàng, cùng marker delete.

## 10. Tự đối chiếu chạy lại cùng khoảng trên state cuối

Giả sử lượt đầu đã tạo đủ state và aggregate cuối. Lượt retry đọc lại `[201,208)` với cùng input và logic.

Nếu xem riêng quy tắc state có điều kiện version:

| Seq | State có thẩm quyền liên quan | Quyết định khi đọc lại |
|---:|---|---|
| 201 | O1 đã v3/110 | Bỏ v2 thấp hơn v3 |
| 202 | O3 đã v1/40 | Cùng version/nội dung, không đổi |
| 203 | O2 đã D2 | Delete cùng version/trạng thái, không đổi |
| 204 | O1 đã v3/110 | Cùng version/nội dung, không đổi |
| 205 | O3 đã v1/40 | Không tạo thêm state; Event ID E202 cũng đã biết |
| 206 | O4 đã v1/50 | Cùng version/nội dung, không đổi |
| 207 | O1 đã v3/110 | Bỏ v2 thấp hơn v3 |

Nếu có một ledger Event ID đứng trước state rule, một số lần đọc lại có thể được nhận diện là đã xử lý sớm hơn. Bảng này minh họa điều kiện cuối tại state; không yêu cầu mọi hiện thực ghi đúng cùng reason code cho mọi tầng.

Tính lại G từ cùng state tạo đúng hai dòng candidate 110 và 90. Thay đầy đủ G một lần nữa không làm tổng thành 400. Marker O2 vẫn D2 và bảng hoạt động vẫn chỉ có O1/O3/O4.

Một work ledger có thể xác nhận W đã hoàn tất rồi trả lại commit reference thay vì thực thi lại toàn bộ, nếu reference và trạng thái hoàn tất còn có thẩm quyền. Khi kết quả trước chưa rõ, cần tra cứu hoặc chạy lại theo giao thức; không chỉ thấy work ID là tự bỏ qua.

### 10.1. Những gì có thể thay sau một retry hợp lệ

Có thể có attempt log mới, thời gian đo hoặc bộ đếm `ALREADY_PRESENT` tăng. Những thay đổi vận hành này không được diễn giải thành một event/order/delta mới.

Nếu bảng phục vụ lưu metadata lần công bố, cần định nghĩa liệu retry có tạo một snapshot tương đương mới hay giữ reference cũ. Trong cả hai cách, consumer không được cộng cả hai snapshot như hai khoản đóng góp nghiệp vụ.

## 11. Tự đối chiếu khôi phục sau seq 203

### 11.1. Điểm lỗi đã có tác động đích

Sau seq 203, đích đã có:

```text
O1 -> active version 2, amount 120
O2 -> deleted version 2
O3 -> active version 1, amount 40
O4 -> chưa có
Count hoạt động = 2
Tổng amount hoạt động = 160
```

Vị trí xử lý cục bộ đã tới 204, nhưng vị trí đã lưu vẫn 201. Đây là tình huống giả định sink đã bảo vệ ba tác động, không phải một transaction toàn batch chưa commit bị rollback.

Khởi động lại từ 201 trên state đó:

| Seq | Quyết định của lượt phục hồi | Tổng sau bước |
|---:|---|---:|
| 201 | O1 v2/120 đã có, không đổi | 160 |
| 202 | O3 v1/40 đã có, không đổi | 160 |
| 203 | O2 đã D2, không trừ thêm 60 | 160 |
| 204 | O1 nâng v3, thay 120 bằng 110 | 150 |
| 205 | Bỏ lần giao lại E202 | 150 |
| 206 | Thêm O4 v1/50 | 200 |
| 207 | Bỏ O1 v2 cũ | 200 |

Sau đó tính lại/công bố G và xác nhận các đầu ra bắt buộc. Mốc đọc tiếp cuối mới được lưu 208 theo giao thức.

Nếu aggregate đã được ghi một phần trước lỗi, cần tái tính/thay G hoặc tiếp tục bằng một giao thức delta có ledger. Không dựa vào việc current state bỏ trùng để suy aggregate riêng đã được sửa đúng.

### 11.2. Đối chiếu với lượt tái lập từ đầu

Một phép thử độc lập nạp state khởi đầu O1 1/100, O2 1/60, vị trí 201 và chạy toàn khoảng. Nó phải tạo cùng state cuối và aggregate như hai lượt trên.

| Lượt kiểm chứng | Tập hoạt động cuối | Marker O2 | Tổng | Ngày 01-05 | Ngày 02-05 |
|---|---|---|---:|---:|---:|
| Áp dụng lần đầu | O1, O3, O4 | D2 | 200 | 110 | 90 |
| Lặp cùng khoảng trên state cuối | O1, O3, O4 | D2 | 200 | 110 | 90 |
| Phục hồi sau seq 203 | O1, O3, O4 | D2 | 200 | 110 | 90 |
| Dựng lại từ state đầu | O1, O3, O4 | D2 | 200 | 110 | 90 |

Các bảng expected được suy từ fixture, không phải báo cáo các phép thử đã chạy. Khi thực hành cần điền actual và giữ bằng chứng commit/tiến độ, không sao chép expected vào cột kết quả rồi coi là đã xác minh.

## 12. Phân tích các điểm lỗi của một lần tải

| Điểm lỗi | Rủi ro | Yêu cầu phục hồi |
|---|---|---|
| Sau chốt manifest, trước trích xuất | Work đã tồn tại nhưng chưa có input staging | Có thể tiếp tục đúng biên/snapshot, không coi là completed |
| Sau staging bền vững | Source có thể không cần đọc lại nếu staging được xác nhận đủ | Giữ manifest, kiểm tra input rồi tiếp tục từ staging |
| Sau state ghi một phần | State đã tiến nhưng work chưa xong | Đọc lại/tiếp tục với version và marker bền vững |
| Sau state xong, trước aggregate | Mart cũ có thể không khớp state | Tính lại đúng phạm vi, không bỏ bước vì work ID đã có |
| Sau ghi aggregate, trước xác nhận | Không biết lần ghi trước đã công bố chưa | Tra commit reference hoặc công bố lặp an toàn |
| Sau đích xong, trước lưu tiến độ nguồn | Nguồn có thể giao lại | Giữ cùng danh tính, kiểm tra trạng thái và chốt tiến độ đúng |
| Tiến độ nguồn đã vượt tác động chưa có | Dữ liệu có thể không được đọc lại tự động | Cần sửa ranh giới thiết kế và tái dựng phạm vi thiếu |

Nếu muốn đảm bảo người dùng không thấy state và aggregate của hai mốc khác nhau, cần công bố chúng như một tập snapshot có ranh giới thích hợp hoặc cung cấp giao diện chỉ đọc dữ liệu đã phát hành. Không mặc định mọi hệ có thể transaction chung nhiều bảng/kho.

Một quy trình bù hoặc tính lại cũng cần idempotent. “Sửa bằng cách cộng thêm phần thiếu” mà không có định danh và kiểm tra tác động đã có có thể tạo lỗi kép khi chính bước sửa bị retry.

## 13. Ngăn công việc cũ ghi đè kết quả mới

### 13.1. Current state và aggregate có rủi ro khác nhau

Giả sử một work mới đã đưa O1 lên version 4. Khi work `[201,208)` chạy lại, state rule có thể từ chối các ảnh O1 version 2/3. Tuy nhiên, một candidate aggregate 200 đã lưu từ work cũ vẫn có thể ghi đè kết quả mới nếu sink chỉ upsert không điều kiện.

Đó là lý do version ở current state không tự bảo vệ mọi bảng phía sau. Candidate cần mốc đầu vào và một giao thức công bố phù hợp với lịch sử phục vụ.

### 13.2. Các phương án điều phối

Có thể dùng một writer có quyền cho phạm vi, hàng rào/epoch được nơi ghi thực thi, transaction kiểm tra phiên bản kỳ vọng hoặc chuyển một tham chiếu snapshot theo điều kiện.

Trong nguồn một log của fixture, mốc prefix 208 có thể là một phần bằng chứng về input coverage. Nó không tự tạo tổng thứ tự cho kết quả khi logic đổi hoặc khi nhiều nguồn có vector mốc không so được hoàn toàn.

Không dùng UUID run ID hoặc thời điểm hoàn thành làm quy tắc “mới hơn” nếu chúng không thể hiện thẩm quyền đầu vào. Job cũ có thể hoàn thành sau job mới.

Một lease hết hạn ở scheduler cũng chưa chắc ngăn request cũ tại sink. Nếu thiết kế yêu cầu từ chối writer cũ, token/epoch cần được kiểm tra ở ranh giới có thể tạo tác động.

### 13.3. Khoảng chồng lấn và nhóm dùng chung

Hai work có biên log khác nhau vẫn có thể cập nhật cùng ngày tạo đơn. Chỉ khóa theo cặp start/end của work không ngăn chúng tranh ghi cùng nhóm aggregate.

Cần điều phối theo tài nguyên/nhóm bị tác động, hoặc dùng một giao thức snapshot/transaction cho phép phát hiện xung đột đúng. Tập nhóm trước/sau và input coverage phải được lưu đủ để xác định candidate nào được phép công bố.

Có thể gộp nhiều thay đổi rồi tạo một candidate mới nhất thay vì phát hành mọi candidate đã cũ. Đây là thay đổi ở lịch công bố, không phải lý do bỏ danh tính hoặc tiến độ của các input đã nhận.
## 14. Ghi file và lakehouse mà không công bố mỗi attempt như dữ liệu mới

### 14.1. Tên file xác định chỉ là một thành phần

Một attempt ghi file F1 rồi lỗi trước checkpoint; attempt sau ghi cùng nội dung vào F2. Nếu reader quét cả hai như file chính, dữ liệu bị lặp.

Tên file xác định theo work/partition có thể hỗ trợ nhận diện, nhưng vẫn cần xử lý file dở, cạnh tranh writer và nội dung khác nhau dưới cùng một tên. Không coi “tên giống nhau” là bằng chứng nội dung đã hoàn chỉnh.

Một mô hình trách nhiệm có thể là:

```text
ghi vào vùng staging có danh tính work/attempt
    -> kiểm tra file hoàn chỉnh và schema/nội dung phù hợp
    -> commit một manifest/snapshot tham chiếu đúng tập file
    -> reader chỉ đọc phần đã được công bố
```

Retry kiểm tra manifest/commit reference để biết work đã được công bố chưa. Tính nguyên tử hoặc conditional commit phải dựa vào khả năng thực tế của nền tảng, không mặc định object storage có rename thư mục nguyên tử.

### 14.2. Dọn file mồ côi theo giao thức

File chưa được snapshot công bố có thể cần cleanup sau lỗi. Tuy nhiên, một file còn được snapshot/checkpoint giữ lại không phải mồ côi chỉ vì attempt hiện tại không dùng nó.

Cần xác định khả năng có commit đang chạy, thời hạn giữ và các snapshot còn tham chiếu trước khi dọn. Cơ chế cleanup cũng không được xóa dữ liệu của một worker hợp lệ đang hoàn tất.

### 14.3. Commit batch không tự khử sự kiện trùng xuyên batch

Một giao thức ngăn công bố cùng work hai lần không tự nhận diện E202 nếu nó còn xuất hiện ở một work khác có khoảng chồng. Tập sự kiện chuẩn hoặc state đích vẫn cần danh tính/version theo hợp đồng.

Tương tự, một câu MERGE vào bảng lakehouse cần input một quyết định trên mỗi key, điều kiện cập nhật và xử lý ghi cạnh tranh phù hợp. Không phải mọi hệ cưỡng chế unique key giống database quan hệ.

Nếu bảng nguồn hiện tại thay đổi giữa hai retry, cần biết đang đọc cùng snapshot hay tạo một candidate mới. Một batch ID cố định với nội dung đổi nhưng không kiểm tra manifest là xung đột công việc, không phải retry đã được bảo vệ.

## 15. Giữ phép tính có thể tái lập

### 15.1. Tránh các phụ thuộc ngầm thay đổi theo lần chạy

Các yếu tố có thể làm cùng raw tạo kết quả khác gồm thời gian `now()`, một dimension hiện tại đã đổi, một lookup API trả giá trị mới hoặc lựa chọn hàng không có thứ tự xác định.

Không phải mọi trường vận hành đều cần bất biến, nhưng các trường ảnh hưởng khóa, metric hoặc quyết định phải có hợp đồng. Ghi metadata mới vào audit không nên vô tình thay business key hoặc điều kiện chọn bản có thẩm quyền.

Nếu dùng `ROW_NUMBER()` để chọn state, cần kiểm tra xung đột trước khi phá hòa kỹ thuật. Một thứ tự tùy ý chỉ làm output có vẻ duy nhất, không giải quyết hai payload khác nhau cùng version.

### 15.2. Thay logic cần kế hoạch thay kết quả

Một bản logic sửa lỗi có thể cần tái tính lịch sử. Nếu dùng cùng work key nhưng bỏ kiểm tra manifest để chạy logic khác, sổ hoàn thành cũ có thể làm công việc mới bị bỏ qua. Nếu chỉ tạo effect key mới rồi cộng lại vào tổng cũ, dữ liệu có thể bị nhân.

Có thể tạo candidate mới với phiên bản logic/input rõ, kiểm chứng rồi thay đúng phạm vi có thẩm quyền. Hoặc tạo các phần điều chỉnh có định danh khi mô hình hỗ trợ. Chọn cách cần biết đầu ra cũ nào được thay và ai còn có thể ghi nó.

### 15.3. Tác động ngoài cần ranh giới riêng

Fixture không gửi email hoặc gọi API tác nghiệp. Nếu pipeline thật có những tác động đó, replay dữ liệu không tự có nghĩa phải lặp tác động người dùng.

Một outbox có thể giữ quyết định phát trong cùng giao dịch với dữ liệu, nhưng publisher vẫn có thể gửi lại sau thành công chưa được đánh dấu. Bên nhận cần hỗ trợ idempotency/tra cứu hoặc một giao thức tương đương để bảo vệ tác động cuối.

Khi kết quả request chưa rõ và bên nhận không có khả năng nhận diện/tra cứu, không thể chỉ dựa vào retry để chứng minh tác động một lần. Cần nêu giới hạn và thiết kế quy trình đối soát hoặc giao thức khác.

## 16. Kiểm chứng theo kết quả và điểm lỗi

Các kiểm chứng có giá trị trong môi trường phát triển gồm:

| Tình huống | Điều cần đối chiếu |
|---|---|
| Chạy cùng work hai lần liên tiếp | Cùng state, marker, key và metric nghiệp vụ |
| Lỗi sau seq 203 rồi đọc từ 201 | Không cộng lại O3, không xóa/trừ O2 thêm |
| Cùng khoảng được hai worker nhận | Điều kiện tại sink và quyền ghi chịu được cạnh tranh |
| Cùng key/version khác payload | Có xung đột, không coi là thành công đã có |
| Công việc cũ quay lại sau công việc mới | Không lùi state hoặc aggregate |
| Nhóm trở thành rỗng | Kết quả nhóm cũ được xóa/ghi 0/thay đúng hợp đồng |
| Hết thời hạn ledger hoặc mất marker xóa | Giới hạn bảo vệ được nhận diện, không hứa quá phạm vi |
| Ghi file xong nhưng chưa commit manifest | Reader không thấy tập dữ liệu dở hoặc cả hai attempt |

Đây là các tình huống đề xuất, không phải báo cáo đã thực thi. Khi thực hành, gây lỗi ở đúng ranh giới commit và xác nhận, rồi lưu actual theo key thay vì chỉ kiểm tra job kết thúc không exception.

### 16.1. Bằng chứng của fixture

Bộ expected cuối cần có:

```text
Active keys: {O1,O3,O4}
O1: version 3, amount 110, created 2026-05-01
O2: deleted version 2, không hoạt động
O3: version 1, amount 40, created 2026-05-02
O4: version 1, amount 50, created 2026-05-02
Metric: ngày 01-05 count 1/sum 110; ngày 02-05 count 2/sum 90
Committed next: 208, sau khi xác nhận đủ giao thức
```

Kiểm tra key thiếu/thừa/trùng trước khi so count/sum. Phép so state cần cả version và trạng thái xóa; không chỉ amount của hàng đang hoạt động.

Với nguồn đang tiếp tục tăng, `committed_next = 208` chỉ xác nhận phần tới mốc đã chốt. Nó không tự có nghĩa đã bắt kịp đầu nguồn hiện tại nếu end position đã tiến xa hơn.

### 16.2. Quan sát công việc và tác động riêng

Có thể theo dõi attempt count, applied/already-present/stale/conflict, vị trí đọc/commit và trạng thái candidate/publication. Log nên giữ work ID, source boundary, key hoặc tham chiếu cần thiết và commit reference, tránh sao chép bí mật hoặc toàn payload vào mọi nơi.

Tỷ lệ `ALREADY_PRESENT` tăng khi retry có thể là bảo vệ đang hoạt động đúng, đồng thời gây thêm tải cần điều tra. Không gọi mọi lần giao lại là sự kiện nghiệp vụ mới.

Current state đã đúng nhưng mart chưa phát hành là trạng thái cần thấy rõ. Độ mới dữ liệu phục vụ phải dựa vào bản đã công bố, không lấy giờ attempt bắt đầu mới nhất để che một candidate còn lỗi.

Các phép đối soát SQL, Spark hoặc dbt có thể kiểm tra tập khóa, phiên bản và metric xuyên lớp. Cần dùng cùng phạm vi input và định nghĩa metric, cùng snapshot tham chiếu khi có, để khác biệt không bị quy nhầm cho retry.

## 17. Bài tập củng cố

Dùng đúng fixture `[201,208)`. Các tình huống ngoài fixture là độc lập, không tự bổ sung dữ liệu vào tổng expected.

### Bài 1: Đơn vị lặp

Phân biệt Event ID, order ID, Work ID và Attempt ID. Những định danh nào cần giữ qua retry? Vì sao Work ID mới ngẫu nhiên cho mỗi attempt không tự ngăn cộng trùng?

### Bài 2: Bản sao và bản cũ

Tại seq 205 và 207, mỗi bản có quan hệ gì với dữ liệu trước đó? Khử trùng chỉ theo Event ID có đủ ngăn cả hai tạo tác động sai vào current state không?

### Bài 3: State và metric cuối

Tính state từng order, marker xóa, tập key hoạt động và hai dòng metric. Vì sao count 2/sum 160 sau seq 203 không chứng minh state chưa đổi so với khởi đầu cũng count 2/sum 160?

### Bài 4: Đọc lại sau lỗi

Sink đã áp dụng tới seq 203, tiến độ vẫn 201. Giải thích các quyết định khi đọc lại seq 201–203 và kết quả cuối sau đủ phạm vi. Nếu aggregate tách biệt chưa cập nhật, có được bỏ luôn bước tính metric vì current state đã thấy các version đó không?

### Bài 5: Ghi marker trước hoặc sau tổng

Với một delta, nêu lỗi có thể xảy ra nếu marker commit trước phép cộng hoặc phép cộng commit trước marker. Cần ranh giới nào để retry không gây thiếu/thừa?

### Bài 6: Thay nhóm bằng candidate

Tập G gồm hai ngày. Tại sao candidate phải chứa mọi đóng góp hiện tại của G, không chỉ các order trong batch? Nếu một nhóm trở thành rỗng, chỉ upsert hàng hiện diện có đủ không?

### Bài 7: Job cũ hoàn thành sau

Một job mới đã công bố kết quả từ dữ liệu mới hơn, nhưng candidate 200 của work cũ tới sau. Vì sao phép đặt tổng 200 có thể idempotent mà vẫn sai? Cần loại kiểm soát nào ngoài chống lặp cùng work?

### Bài 8: File và input thay đổi

Một attempt để lại file staging rồi lỗi; retry ghi file khác. Reader có nên quét cả vùng staging không? Nếu cùng khoảng ngày được đọc từ một bảng mutable ở hai thời điểm, có thể tự coi đó là cùng input cố định không?

### Bài 9: Ledger hết hạn

Nếu marker sự kiện hoặc effect key bị dọn trước khi replay lịch sử, rủi ro là gì? Tăng thời hạn sau khi marker đã mất có tự khôi phục phạm vi bảo vệ không?

## 18. Tự đối chiếu

**Bài 1.** Event ID nhận diện sự kiện; order ID nhận diện state; Work ID nhận diện ý định công việc/phạm vi và phụ thuộc cố định; Attempt ID nhận diện lần thực thi. Ba danh tính đầu không tự đổi chỉ vì retry, còn Attempt ID có thể đổi. Một ID attempt mới không cho sink biết tác động nào đã có.

**Bài 2.** Seq 205 lặp E202 cùng payload; seq 207 có Event ID khác nhưng O1 version 2 cũ hơn version 3. Dedup sự kiện chặn giao lại nhưng không tự chặn state thấp version. Cần quy tắc version ở đích hoặc giao thức tương đương.

**Bài 3.** Cuối cùng O1 v3/110, O3 v1/40, O4 v1/50 hoạt động; O2 giữ D2. Ngày 01-05 count 1/sum 110; ngày 02-05 count 2/sum 90; tổng count 3/sum 200. Sau seq 203, O2 đã xóa và O3 đã thêm, O1 cũng đã đổi amount, dù tổng/count tình cờ bằng ban đầu. Phải so theo key/version/nội dung.

**Bài 4.** Ba bản đọc lại đều cùng trạng thái đã áp dụng nên không tăng amount hoặc trừ delete lần nữa. Sau các seq còn lại đạt tổng 200 và state như trên. Không bỏ bước metric chỉ vì state đã có: phải kiểm tra commit/publication của aggregate hoặc tính lại/thay G theo giao thức.

**Bài 5.** Marker trước có thể khiến retry bỏ tác động chưa có; tổng trước có thể bị cộng thêm vì marker chưa được lưu. Cần cùng transaction hoặc một giao thức phục hồi chứng minh hiệu quả tương đương, với effect key ổn định và kiểm tra payload khi trùng.

**Bài 6.** Thay cả nhóm bằng một tập chỉ có thay đổi sẽ làm mất order không đổi vẫn thuộc nhóm. Candidate cần đầy đủ cho phạm vi G. Nhóm rỗng cần xóa/ghi 0 hoặc thay phạm vi theo hợp đồng; không có hàng candidate không tự làm mất hàng aggregate cũ.

**Bài 7.** Đặt cùng giá trị hai lần không tạo tác động thêm trong trường hợp lặp liên tiếp, nhưng đặt 200 sau bản mới có thể làm lùi kết quả. Cần input coverage, phiên bản có thẩm quyền, quyền writer/fencing hoặc conditional publication; thời điểm job hoàn thành không tự quyết định bản nào đúng.

**Bài 8.** Reader chỉ đọc tập đã công bố qua manifest/snapshot theo giao thức, không coi file staging là dữ liệu phục vụ. Hai lần đọc bảng mutable có thể chứa dữ liệu khác trong cùng khoảng ngày. Cần snapshot/manifest cố định hoặc định nghĩa lần sau là một phép tính mới có lineage và cách thay kết quả riêng.

**Bài 9.** Replay có thể bị coi là công việc chưa từng áp dụng và tạo tác động lại, hoặc dữ liệu cũ phục hồi hàng đã xóa nếu marker version mất. Tăng TTL không hồi sinh marker đã bị dọn. Cần nguồn danh tính/state dài hạn, tái dựng có kiểm soát hoặc giới hạn replay được công bố rõ.

## 19. Hợp đồng chạy lại có thể review

Một thiết kế nên ghi được: khoảng nguồn nào cố định, input/phụ thuộc nào bất biến, danh tính nào ổn định, phép ghi nào nguyên tử và mốc hoàn thành được xác nhận ở đâu. Nó cũng cần chỉ rõ công việc cũ bị ngăn ghi đè công việc mới ra sao.

Trong fixture, chạy lại an toàn không đến từ việc tránh đọc E202 lần nữa. Nó đến từ việc nhận diện tác động đã có, so version của state, giữ marker O2 và thay aggregate theo phạm vi đầy đủ. Sổ công việc và tiến độ cuối xác nhận những phần đó đã được bảo vệ, thay vì chỉ ghi rằng vòng xử lý đã chạy tới cuối.

Khi cùng khoảng có thể được thực hiện lại qua các điểm lỗi mà state, marker và metric vẫn hội tụ đúng hợp đồng, pipeline có cơ sở để khôi phục và tái xử lý mà không biến một lần thử mới thành một tác động nghiệp vụ mới.