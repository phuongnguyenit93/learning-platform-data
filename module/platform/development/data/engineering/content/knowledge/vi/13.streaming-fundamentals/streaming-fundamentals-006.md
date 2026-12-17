# Sử dụng watermark để quản lý dữ liệu trễ và trạng thái

Một phép tổng hợp streaming không có sẵn toàn bộ dữ liệu trước khi chạy. Nó nhận từng sự kiện, cập nhật kết quả và phải quyết định khi nào có thể ngừng chờ dữ liệu cũ. Nếu giữ mọi cửa sổ mãi mãi, trạng thái có thể tăng không giới hạn. Nếu xóa quá sớm, sự kiện đến sau sẽ không còn chỗ để cập nhật kết quả.

Watermark cung cấp một mốc tiến độ theo thời gian sự kiện để phối hợp việc phát kết quả, chấp nhận dữ liệu trễ và giải phóng trạng thái. Mốc này phải được kết hợp với hợp đồng dữ liệu, đặc điểm nguồn và chính sách của operator. Chỉ đặt một tham số “hai phút” chưa đủ để xác định kết quả cuối cùng của pipeline.

Bài học xây dựng một mô hình minh họa có quy tắc rõ ràng, sau đó theo dõi watermark trên hai partition và vòng đời của từng cửa sổ. Các công thức trong bài phục vụ phân tích; khi áp dụng với một engine cụ thể, cần ánh xạ sang đúng ngữ nghĩa của engine đó.

## 1. Watermark biểu diễn tiến độ nào?

### 1.1. Event time và processing time là hai trục khác nhau

`event_at` là thời điểm sự kiện xảy ra theo ngữ nghĩa nguồn đã thống nhất. Thời điểm operator quan sát bản ghi thuộc trục thời gian xử lý. Chúng có thể lệch nhau do thiết bị gửi bù, mạng, backlog hoặc quá trình phục hồi.

Một cửa sổ event time `[10:00, 10:05)` cần tổng hợp các sự kiện có `event_at` trong khoảng đó, kể cả khi chúng được quan sát sau 10:05 theo đồng hồ xử lý. Chờ đến 10:05 trên đồng hồ máy chạy job không tự chứng minh mọi sự kiện thuộc cửa sổ đã đến.

Watermark là một timestamp mô tả tiến độ event time mà hệ thống dùng để quyết định về dữ liệu cũ và trạng thái. Nó không phải bản thân đồng hồ hiện tại, không phải offset và cũng không phải số hàng đã xử lý.

### 1.2. Tiến độ dựa trên giả định nguồn

Một cách tạo watermark thường dùng để minh họa dữ liệu sai thứ tự có giới hạn là:

```text
M = event time lớn nhất đã quan sát ở nguồn đang xét
Δ = khoảng lùi được chọn theo giả định về mức sai thứ tự
watermark ứng viên = M - Δ
```

Ví dụ, `M = 10:08:00` và `Δ = 2 phút` cho watermark ứng viên 10:06:00. Điều đó cho phép operator dùng 10:06:00 làm mốc tiến độ theo chính sách đang áp dụng.

Nếu nguồn chỉ được quan sát thực nghiệm chứ không có cam kết cứng, watermark này là một quy tắc dựa trên giả định, không phải bằng chứng rằng tương lai tuyệt đối không có sự kiện trước 10:06:00. Thiết bị mất mạng lâu hoặc replay lịch sử vẫn có thể đưa sự kiện cũ tới sau đó. Vì vậy, một thiết kế đầy đủ luôn cần đường xử lý dữ liệu vượt ngoài giả định.

Nguồn có thể phát watermark theo cơ chế khác thay vì dùng `max(event_at) - Δ`, chẳng hạn dựa trên thông tin tiến độ do nguồn cung cấp. Không suy ra cách tạo watermark chỉ từ việc một hệ thống có hỗ trợ xử lý event time.

### 1.3. Watermark thường không đi lùi

Trong mô hình của bài, watermark đã công bố chỉ tăng hoặc giữ nguyên. Sự kiện cũ đến sau không kéo mốc thời gian trở lại để mở lại mọi trạng thái đã xóa.

```text
watermark mới = max(watermark trước, watermark ứng viên hợp lệ)
```

Tính đơn điệu giúp các quyết định dọn state có ý nghĩa. Nếu cho watermark tùy ý lùi, một operator có thể cần dữ liệu đã bị xóa ở lần tiến trước đó mà không còn khả năng tái tạo nó.

Watermark được dùng tại operator nào cũng cần được xác định. Sau khi ghép nhiều nguồn, đi qua operator hoặc trao đổi dữ liệu giữa các task, tiến độ quan sát tại một vị trí có thể khác mốc tại nguồn ban đầu.

## 2. Tách ba tham số dễ bị nhầm

Ba khái niệm sau giải quyết ba câu hỏi khác nhau:

| Khái niệm | Câu hỏi chính | Ví dụ trong bài |
|---|---|---|
| Khoảng lùi watermark `Δ` | Mốc tiến độ lùi bao nhiêu so với event time lớn nhất ở mỗi partition? | 2 phút |
| Kích thước cửa sổ | Sự kiện được gom theo khoảng event time nào? | 5 phút |
| Khoảng giữ thêm `L` | Sau khi watermark đạt cuối cửa sổ, còn giữ state để nhận cập nhật muộn đến đâu? | 3 phút theo watermark |

`Δ` và `L` không thay thế nhau. `Δ` ảnh hưởng thời điểm tiến độ đạt tới cuối cửa sổ. `L` trong mô hình này ảnh hưởng thời gian event time mà operator tiếp tục giữ state sau mốc phát kết quả đầu.

Một engine có thể gộp hoặc biểu diễn các hành vi này bằng các API khác nhau. Có engine có tham số riêng cho thời gian cho phép trễ; có engine dùng watermark cùng điều kiện dọn state của operator. Không sao chép tên và giá trị tham số giữa hai công cụ rồi mặc định chúng tương đương.

Cũng không thể cộng `Δ + L` để kết luận “job chắc chắn phát số cuối sau đúng năm phút đồng hồ”. Tiến độ còn phụ thuộc dữ liệu mới, đầu vào chậm, trạng thái nhàn rỗi, việc phát watermark, scheduling và ghi sink.

## 3. Định nghĩa vòng đời cửa sổ trước khi tính toán

Xét cửa sổ nửa mở `[S, E)`, gồm điểm bắt đầu `S` nhưng không gồm điểm kết thúc `E`. Sự kiện có timestamp đúng `E` thuộc cửa sổ tiếp theo.

Bài dùng chính sách sau, với `WM` là watermark tại operator:

| Điều kiện | Trạng thái cửa sổ | Hành vi trong mô hình |
|---|---|---|
| `WM < E` | Đang mở | Nhận sự kiện hợp lệ và cập nhật state |
| `E <= WM < E + L` | Đã phát kết quả đầu, còn giữ state | Nhận dữ liệu muộn thuộc cửa sổ và phát kết quả thay thế khi tổng đổi |
| `WM >= E + L` | Hết thời hạn giữ | Phát dấu hoàn tất theo chính sách, xóa state; sự kiện đến sau đi nhánh muộn riêng |

Quy tắc biên là một phần của chính sách. Tại đúng `WM = E + L`, bài không nhận thêm sự kiện vào state của cửa sổ. Đây là lựa chọn minh họa, không phải quy tắc mặc định của mọi framework.

Cần phân biệt hai mốc:

- **Phát kết quả đầu:** watermark đạt cuối cửa sổ, nhưng kết quả còn có thể được sửa trong thời hạn giữ.
- **Hoàn tất theo chính sách trực tuyến:** watermark đạt hạn dọn state; đường trực tuyến này ngừng cập nhật cửa sổ.

“Hoàn tất theo chính sách” không có nghĩa dữ liệu nghiệp vụ sẽ không bao giờ được bổ sung. Nếu một sự kiện hợp lệ xuất hiện sau thời hạn, hệ thống có thể cần đối soát hoặc công bố bản sửa qua một quy trình khác.

### 3.1. State là những gì cần nhớ để tiếp tục tính

Với tổng số tiền theo sản phẩm và cửa sổ, state tối thiểu về mặt nghiệp vụ có thể gồm:

```text
(product_id, window_start, window_end)
    -> tổng hiện tại
    -> đã phát kết quả đầu hay chưa
    -> phiên bản kết quả
    -> timer hoặc thông tin phục vụ dọn state
```

Sau khi phát kết quả đầu, operator vẫn cần tổng hiện tại để cộng một sự kiện muộn. Nếu đã xóa state nhưng vẫn cho phép cập nhật, việc tái tạo tổng từ một bản ghi muộn đơn lẻ sẽ làm mất phần dữ liệu trước đó.

Watermark giúp xác định thời điểm một phần state không còn cần thiết cho chính sách đã chọn. Nó không tự tạo cơ chế lưu trữ, giao dịch hay khôi phục nhất quán. State backend, checkpoint và sink vẫn phải phối hợp đúng khi tiến trình gặp lỗi.

### 3.2. Event time nằm sau hay trước watermark chưa đủ để quyết định

Trong mô hình này, khả năng cập nhật phụ thuộc hạn của **cửa sổ**, không chỉ phép so sánh `event_at < WM`.

Một sự kiện có `event_at = 10:03` có thể tới khi `WM = 10:05`. Nó thuộc cửa sổ `[10:00, 10:05)`. Với `L = 3 phút`, hạn giữ là 10:08; cửa sổ còn state nên sự kiện vẫn được nhận như một cập nhật muộn.

Nếu cùng sự kiện tới khi `WM = 10:08`, hạn giữ đã đạt và state bị dọn. Nó phải đi nhánh riêng. Cùng timestamp, khác tiến độ của operator và khác chính sách giữ sẽ tạo quyết định khác nhau.

## 4. Tính watermark trên nhiều partition

Giả sử một nguồn có hai partition P0 và P1, đều đang hoạt động. Bài dùng watermark từng partition:

```text
WM_P0 = max_event_time_P0 - 2 phút
WM_P1 = max_event_time_P1 - 2 phút
```

Watermark hợp nhất tại operator trong mô hình là:

```text
WM = min(WM_P0, WM_P1)
```

Operator chỉ bắt đầu có watermark hợp nhất khi cả hai partition đã có tiến độ khởi tạo. Trước đó, bài coi tiến độ chưa sẵn sàng và chưa phát kết quả dựa trên watermark. Trong phần thực hành không partition nào được đánh dấu nhàn rỗi.

Quy tắc lấy mốc chậm hơn bảo vệ trước việc một partition tiến rất nhanh còn partition kia chưa đi tới vùng thời gian tương ứng. Nếu chỉ lấy event time lớn nhất của toàn bộ dữ liệu rồi trừ hai phút, operator có thể dọn state trong khi một đầu vào vẫn đang chậm.

Ví dụ:

```text
P0: max event time = 10:08 -> WM_P0 = 10:06
P1: max event time = 10:02 -> WM_P1 = 10:00

Watermark hợp nhất = 10:00
```

Không thể dùng 10:06 làm tiến độ chung chỉ vì P0 đã tới đó. Tuy nhiên, cách truyền và hợp nhất watermark trong hệ thống thật còn phụ thuộc topo, operator và cơ chế nguồn. Công thức trên là hợp đồng cụ thể của mô hình đang học.

## 5. Bộ dữ liệu thực hành

Tất cả thời điểm dưới đây thuộc **ngày 2026-05-01, múi giờ UTC**. `observed_at` là lúc operator tổng hợp nhận bản ghi. Toàn bộ sự kiện hợp lệ, không lặp danh tính và cùng `product_id = A`. `amount` dùng một đơn vị số tiền giả định thống nhất, không gán tên loại tiền.

| Lần nhận | Partition | Event ID | `event_at` | `observed_at` | `amount` |
|---|---|---|---|---|---:|
| r1 | P0 | e1 | 10:01:00 | 10:01:05 | 100 |
| r2 | P1 | e2 | 10:02:00 | 10:02:05 | 50 |
| r3 | P0 | e3 | 10:08:00 | 10:08:05 | 20 |
| r4 | P1 | e4 | 10:07:00 | 10:08:10 | 30 |
| r5 | P0 | e5 | 10:03:00 | 10:08:20 | 40 |
| r6 | P1 | e6 | 10:10:00 | 10:10:05 | 10 |
| r7 | P0 | e7 | 10:11:00 | 10:11:05 | 60 |
| r8 | P1 | e8 | 10:04:00 | 10:11:10 | 25 |
| r9 | P1 | e9 | 10:12:00 | 10:12:05 | 15 |
| r10 | P0 | e10 | 10:13:00 | 10:13:05 | 5 |

Các cửa sổ năm phút liên quan:

```text
C0 = [10:00:00, 10:05:00)
C1 = [10:05:00, 10:10:00)
C2 = [10:10:00, 10:15:00)
```

Dùng `Δ = 2 phút`, `L = 3 phút`. Với C0:

```text
Mốc phát kết quả đầu: WM đạt 10:05:00
Hạn dọn state:       WM đạt 10:08:00
```

Để tránh mơ hồ về thứ tự thao tác, mỗi lần nhận diễn ra như sau:

1. Kiểm tra bản ghi và xác định cửa sổ từ event time.
2. Dùng watermark **trước bản ghi** để quyết định nhận vào state hay chuyển sang nhánh quá trễ.
3. Nếu được nhận, cập nhật tổng; nếu cửa sổ đã phát kết quả đầu thì phát bản thay thế khi tổng đổi.
4. Cập nhật event time lớn nhất của partition, watermark partition và watermark hợp nhất.
5. Chạy các quyết định phát kết quả đầu hoặc dọn state vừa đủ điều kiện.

Trong bài, khi dọn state, operator phát thêm một bản kết quả cùng giá trị nhưng có cờ hoàn tất theo chính sách. Các bản kết quả có phiên bản tăng dần trên cùng khóa cửa sổ. Đây là hành vi đầu ra được chọn để nhìn rõ vòng đời, không phải yêu cầu mọi hệ thống phải phát đúng các bản như vậy.

### 5.1. Theo dõi tiến độ từng partition

Bảng ghi watermark **sau khi** xử lý mỗi lần nhận. Dấu `—` nghĩa là partition chưa có tiến độ khởi tạo.

| Lần nhận | `WM_P0` | `WM_P1` | `WM` hợp nhất | Quyết định thời gian mới phát sinh |
|---|---|---|---|---|
| r1 | 09:59:00 | — | Chưa sẵn sàng | Chưa phát theo watermark |
| r2 | 09:59:00 | 10:00:00 | 09:59:00 | C0 còn mở |
| r3 | 10:06:00 | 10:00:00 | 10:00:00 | P1 đang giữ tiến độ chung |
| r4 | 10:06:00 | 10:05:00 | 10:05:00 | Phát kết quả đầu của C0 |
| r5 | 10:06:00 | 10:05:00 | 10:05:00 | Không tiến; C0 còn state |
| r6 | 10:06:00 | 10:08:00 | 10:06:00 | C0 vẫn trong thời hạn giữ |
| r7 | 10:09:00 | 10:08:00 | 10:08:00 | Hoàn tất theo chính sách và dọn C0 |
| r8 | 10:09:00 | 10:08:00 | 10:08:00 | Không tiến |
| r9 | 10:09:00 | 10:10:00 | 10:09:00 | C1 chưa đạt cuối cửa sổ |
| r10 | 10:11:00 | 10:10:00 | 10:10:00 | Phát kết quả đầu của C1 |

r5 và r8 có event time nhỏ hơn mốc lớn nhất đã thấy ở partition tương ứng, nên không kéo mốc lớn nhất hoặc watermark lùi lại.

### 5.2. Theo dõi C0 từ mở tới dọn state

- **r1 và r2:** e1 và e2 được nhận vào C0; tổng bằng `100 + 50 = 150`.
- **r3:** dữ liệu của P0 tiến xa hơn, nhưng watermark chung mới là 10:00. C0 chưa được phát kết quả đầu.
- **r4:** watermark chung đạt 10:05. Phát C0 phiên bản 1, tổng 150, chưa hoàn tất theo chính sách.
- **r5:** e5 thuộc C0. Watermark trước r5 là 10:05, còn nhỏ hơn hạn dọn 10:08. Nhận cập nhật muộn và phát phiên bản 2, tổng `150 + 40 = 190`.
- **r6:** watermark đạt 10:06; tiếp tục giữ state C0.
- **r7:** watermark đạt đúng 10:08. Phát phiên bản 3 với tổng 190 và cờ hoàn tất theo chính sách; sau đó dọn state C0 theo cơ chế ghi và khôi phục nhất quán.
- **r8:** e8 thuộc C0 nhưng watermark trước bản ghi đã là 10:08. Không tái tạo một state C0 chỉ có 25; chuyển e8 sang nhánh quá trễ để đối soát.

Ba bản đầu ra của C0 là:

| Khóa cửa sổ | Phiên bản | Tổng | Hoàn tất theo chính sách |
|---|---:|---:|---|
| A, C0 | 1 | 150 | Không |
| A, C0 | 2 | 190 | Không |
| A, C0 | 3 | 190 | Có |

Đây là các giá trị thay thế cho cùng khóa, không phải ba khoản cần cộng với nhau. Nếu bên tiêu thụ cộng cả 150, 190 và 190, nó sẽ hiểu sai giao thức đầu ra dù phép tổng hợp bên trong tính đúng.

### 5.3. Đối soát kết quả và nhận diện cửa sổ chưa hoàn tất

Nếu xét đầy đủ các sự kiện hợp lệ trong bộ dữ liệu, C0 gồm e1, e2, e5 và e8:

```text
Tổng C0 theo tập dữ liệu đầy đủ = 100 + 50 + 40 + 25 = 215
Kết quả hoàn tất trực tuyến theo chính sách = 190
Phần cần xử lý sau thời hạn = 25
```

C1 chứa e3 và e4, tổng bằng `20 + 30 = 50`. Tại r10, watermark đạt cuối C1 là 10:10 nên phát kết quả đầu. C1 chưa được dọn vì hạn giữ của nó là 10:13.

C2 chứa e6, e7, e9 và e10, tổng đang có là `10 + 60 + 15 + 5 = 90`. C2 chưa đạt mốc phát kết quả đầu vì watermark mới là 10:10, còn cuối cửa sổ là 10:15.

Do đó, “đã xử lý hết mười bản ghi trong bảng” không đồng nghĩa “mọi cửa sổ đã hoàn tất”. Muốn phát hoặc dọn những cửa sổ còn lại cần có tiến độ phù hợp, tín hiệu kết thúc được hỗ trợ hoặc một quy trình riêng; không giả định thời gian đồng hồ tự làm watermark tăng.
## 6. Thiết kế xử lý gắn với vòng đời state

Sơ đồ dưới đây mô tả state của một khóa cửa sổ, không mô tả vòng đời toàn bộ job:

```mermaid
stateDiagram-v2
    [*] --> DangMo: Nhận sự kiện còn trong hạn
    DangMo --> DangMo: Cập nhật tổng
    DangMo --> GiuDeSua: WM đạt cuối cửa sổ
    GiuDeSua --> GiuDeSua: Nhận sự kiện muộn còn trong hạn
    GiuDeSua --> HetHan: WM đạt cuối cửa sổ cộng L
    DangMo --> HetHan: WM nhảy qua cả hai mốc
    HetHan --> [*]: Công bố hoàn tất và dọn state
```

Nếu watermark nhảy qua cả mốc phát đầu và mốc dọn trong cùng một lần cập nhật, operator cần hành vi được xác định rõ. Có thể phát ngay một kết quả hoàn tất thay vì bắt buộc phát hai bản trung gian có cùng giá trị. Bộ dữ liệu thực hành không có bước nhảy như vậy đối với C0.

### 6.1. Mã giả cho quyết định tiếp nhận và dọn state

Mã giả sau dùng đúng quy tắc của bài, chưa triển khai giao dịch, kiểm tra trùng hay cơ chế checkpoint:

```text
on_event(event):
    validate_schema_identity_and_timestamp(event)
    handle_duplicate_or_conflict_before_aggregation(event)

    window = five_minute_window(event.event_at)
    key = (event.product_id, window.start, window.end)
    expiry = window.end + L

    if current_watermark >= expiry:
        route_to_too_late_stream(event, current_watermark, expiry)
        return

    state = get_or_create_window_state(key)
    state.total += event.amount

    if current_watermark >= window.end:
        publish_replacement(key, state, final_for_policy=false)
        state.has_emitted = true

on_watermark(candidate):
    current_watermark = max(current_watermark, candidate)

    for each eligible window state:
        if current_watermark >= state.window.end + L:
            publish_replacement(key, state, final_for_policy=true)
            remove_window_state(key)
        else if current_watermark >= state.window.end:
            if not state.has_emitted:
                publish_replacement(key, state, final_for_policy=false)
                state.has_emitted = true
```

Các bản sao hoặc bản ghi xung đột phải kết thúc nhánh xử lý thích hợp trước phép cộng; dòng xử lý đó trong mã giả không có nghĩa chúng tiếp tục chạy tới `state.total += amount`. Sau khi xử lý một bản ghi hợp lệ, cơ chế nguồn mới cập nhật tiến độ và có thể phát ứng viên tới `on_watermark`, theo thứ tự thao tác đã nêu trong bài.

Một cửa sổ có thể chưa từng có state, rồi sự kiện đầu tiên của nó tới trong khoảng `E <= WM < E + L`. Mô hình vẫn cho tạo state và phát kết quả đầu ngay cho cửa sổ đó. Ngược lại, khi `WM >= E + L`, phải kiểm tra hạn **trước khi** tạo state. Nếu không, sự kiện quá trễ có thể làm sống lại một cửa sổ đã hết hạn với tổng bị thiếu.

Ở quy mô lớn, hệ thống thường dùng timer, cấu trúc chỉ mục hoặc cơ chế backend để tìm state đủ điều kiện thay vì quét toàn bộ mọi cửa sổ tại mỗi watermark. Chi tiết này không thay đổi điều kiện nghiệp vụ, nhưng ảnh hưởng chi phí và độ trễ thực thi.

### 6.2. Event-time timer không phải thao tác ngủ

Một event-time timer được kích hoạt theo tiến độ event time mà engine quan sát. Nếu watermark đứng yên, timer tương ứng có thể chưa đủ điều kiện dù đồng hồ thực đã trôi qua lâu.

Processing-time timer phục vụ một mục đích khác: thực hiện hành động khi đồng hồ xử lý đạt mốc đã hẹn, chẳng hạn kiểm tra một yêu cầu đã chờ lâu. Dùng nó để ép xóa state có thể là một quyết định nghiệp vụ hợp lệ, nhưng đó là chính sách bổ sung với rủi ro mất cơ hội nhận dữ liệu cũ; không thể gọi nó là tương đương với dọn state bằng watermark.

Các API có thể khác nhau về độ chính xác timestamp và điều kiện biên của timer. Vì thế cần kiểm tra thời điểm thực tế mà engine coi mốc `E` và `E + L` là đã vượt, thay vì suy luận chỉ từ tên hàm.

### 6.3. Giữ state sau phát đầu là một chi phí có chủ đích

Trong ví dụ, sau r4 đã có kết quả C0 nhưng state chưa được giải phóng. Khoảng giữ thêm là lý do e5 tại r5 có thể sửa tổng từ 150 lên 190.

Đổi lại, càng nhiều khóa sản phẩm và cửa sổ còn trong hạn, số mục state càng lớn. State còn có thể chứa timer, metadata phiên bản, cấu trúc khử trùng và bộ đệm của các operator khác. Không thể ước tính tổng bộ nhớ chỉ từ kích thước một biến tổng.

Tại cuối bảng thực hành, với đúng một sản phẩm A, phần state tổng hợp theo mô hình còn C1 và C2; C0 đã được dọn. Điều này không có nghĩa kho raw, bảng kết quả, checkpoint lịch sử và log cũng bị xóa. Chúng có thời hạn lưu và trách nhiệm khôi phục riêng.

Dọn một khóa khỏi state logic cũng không bảo đảm dung lượng file trên đĩa giảm ngay. Backend có thể cần compaction, còn các snapshot hoặc checkpoint giữ lại vẫn tham chiếu dữ liệu cũ. Cần phân biệt số mục state đang sống với dung lượng lưu trữ vật lý.

## 7. Không phải mọi loại state đều dọn theo cùng công thức

### 7.1. Tổng hợp theo cửa sổ hữu hạn

Một cửa sổ có điểm cuối xác định tạo ra điều kiện dọn tương đối rõ: khi watermark đi qua phạm vi thời gian còn được phép cập nhật, state của khóa cửa sổ không còn cần cho chính sách đó.

Với cửa sổ trượt, một sự kiện có thể thuộc nhiều cửa sổ, nên có nhiều state và hạn dọn tương ứng. Với cửa sổ phiên, sự kiện đến muộn có thể nối các vùng hoạt động trước khi hết hạn; việc hợp nhất và dọn state phải tuân theo ngữ nghĩa phiên của operator. Không thay chúng bằng một công thức cửa sổ cố định nếu mô hình thực tế khác.

### 7.2. Join giữa hai luồng

State của join thường giữ các bản ghi đang chờ bản ghi phía đối diện. Khi điều kiện join có giới hạn event time, có thể suy ra lúc một bản ghi không còn cơ hội ghép với đầu vào hợp lệ tương lai.

Ví dụ, một bản ghi trái chỉ được ghép với bản ghi phải trong một khoảng thời gian hữu hạn quanh nó. Việc dọn bản ghi trái cần xem tiến độ **phía phải** đã đi qua phạm vi có thể ghép hay chưa, cùng khoảng chấp nhận trễ. Watermark phía trái đơn lẻ không chứng minh phía phải đã hoàn thành.

Nếu join không có giới hạn thời gian hoặc điều kiện khác để chặn khả năng ghép trong tương lai, chỉ bật watermark chưa đủ để bảo đảm state hữu hạn. Cần thay đổi hợp đồng join, dùng tra cứu trạng thái có chính sách lưu riêng hoặc chấp nhận một giới hạn nghiệp vụ được công bố rõ.

### 7.3. Khử trùng và trạng thái hiện tại

State khử trùng cần nhớ danh tính sự kiện trong một phạm vi bảo vệ. Thời hạn đó có thể được thiết kế theo event time, processing time hoặc một kho danh tính dài hạn. Chọn dọn theo watermark phải trả lời được điều gì xảy ra với bản sao tới sau khi state danh tính đã mất.

State “trạng thái hiện tại của khách hàng” cũng không tự có điểm cuối cửa sổ. Khách hàng có thể phát một cập nhật hợp lệ sau nhiều ngày. Dùng watermark để xóa mọi khách hàng không có hoạt động gần đây có thể phá khả năng xử lý tiếp nếu không có nguồn để tái tạo hoặc một chính sách lưu khác.

Vì vậy, watermark là thông tin tiến độ để suy ra thời điểm không cần một phần state; điều kiện suy ra phụ thuộc loại phép tính. Nó không phải lệnh dọn chung cho mọi bảng khóa–giá trị.

## 8. Partition chậm, nhàn rỗi và watermark đứng yên

### 8.1. Nhận diện nguồn đang chậm

Trong bộ dữ liệu, sau r3 P0 đã có watermark 10:06 nhưng P1 mới ở 10:00. Cách xử lý cần dựa vào tình trạng của P1:

- Nếu P1 còn backlog, cần xem khả năng đọc và xử lý, phân bố tải hoặc lỗi của consumer.
- Nếu P1 không có sự kiện mới vì đặc tính nguồn, có thể cần cơ chế nhận diện đầu vào nhàn rỗi.
- Nếu P1 đang gặp lỗi kết nối, đánh dấu nhàn rỗi chỉ để tiến độ đi tiếp có thể che giấu rủi ro dữ liệu quay lại rất cũ.

Chỉ nhìn watermark hợp nhất sẽ khó phân biệt các trường hợp. Cần quan sát tiến độ và hoạt động riêng của từng đầu vào.

### 8.2. Đánh dấu idle thay đổi tập đầu vào đang được chờ

Một cơ chế idle có thể tạm loại một đầu vào khỏi phép hợp nhất tiến độ. Nếu chỉ còn P0 hoạt động, tiến độ chung có thể đi theo P0. Hành vi cụ thể phải dựa trên khả năng và ngữ nghĩa của nguồn cùng engine sử dụng.

Đây là lựa chọn có hệ quả. Khi P1 trở lại với dữ liệu cũ, watermark hợp nhất đã công bố không được mặc định sẽ lùi để phục hồi state. Các sự kiện của P1 có thể rơi vào khoảng còn cho cập nhật hoặc vượt hạn và phải đối soát.

Không nên giảm thời gian chờ idle chỉ để dashboard có số sớm hơn mà không đánh giá dữ liệu quay lại. Cần xác định mức gián đoạn bình thường, nguồn có thể gửi bù bao lâu và trách nhiệm sửa kết quả sau đó.

### 8.3. Không có bản ghi mới chưa chắc có tiến độ mới

Với cách tạo watermark bằng event time lớn nhất, nếu dữ liệu dừng thì mốc lớn nhất không tự tăng. Engine có thể phát lại watermark hiện tại định kỳ nhưng giá trị đó vẫn không tiến.

Nguồn hữu hạn có thể có tín hiệu hoàn thành giúp operator xử lý các cửa sổ cuối, tùy cơ chế engine. Một nguồn vô hạn ngừng phát trong chốc lát không đồng nghĩa đã kết thúc dữ liệu nghiệp vụ.

Không chèn một sự kiện giả có timestamp xa tương lai chỉ để ép xả state. Nó có thể khiến dữ liệu thật quay lại bị chuyển quá trễ. Nếu cần tín hiệu điều khiển hoặc quy trình kết thúc, hãy thiết kế và xử lý riêng thay vì trộn nó vào sự kiện nghiệp vụ không có thật.

## 9. Timestamp lỗi có thể làm dọn nhầm state

Giả sử một nguồn vô tình gửi thời gian năm 2099. Nếu timestamp này được dùng để cập nhật mốc lớn nhất, watermark của partition đó có thể tiến rất xa. Khi các điều kiện hợp nhất khác cho phép, operator có thể dọn nhiều cửa sổ vẫn cần dữ liệu thật.

Các kiểm tra nên đặt trước việc đưa dữ liệu vào tính tiến độ:

- Trường timestamp tồn tại và phân tích được theo định dạng đã công bố.
- Múi giờ được hiểu thống nhất; đơn vị giây và mili giây không bị nhầm.
- Timestamp nằm trong phạm vi hợp lệ của nguồn và của chế độ chạy.
- Độ lệch tương lai bất thường được phát hiện theo hợp đồng phù hợp.

Một job replay lịch sử và một job phục vụ dữ liệu trực tiếp có thể cần tiêu chí khác nhau. Sự kiện nhiều tháng trước là dữ liệu cũ hợp lệ trong replay; không nên bị coi là timestamp hỏng chỉ vì khác đồng hồ hiện tại.

Nếu watermark đã tiến sai và state đã bị xóa, sửa timestamp của một bản ghi không tự khôi phục các tổng đã mất. Có thể cần phục hồi từ checkpoint phù hợp hoặc tính lại phạm vi bị ảnh hưởng từ dữ liệu gốc. Quyết định phụ thuộc cả state, offset và các đầu ra đã công bố, không chỉ một cấu hình thời gian.
## 10. Ghi kết quả và dọn state phải đi cùng cơ chế khôi phục

Một cửa sổ có thể phát nhiều bản kết quả. Sink cần hiểu đầu ra là giá trị thay thế, phần chênh lệch hay một giao thức cập nhật có trước–sau. Không thể tự quyết định bằng cách nhìn thấy cột `total`.

Với giao thức thay thế của bài, khóa kết quả có thể gồm:

```text
(metric_name, product_id, window_start, window_end)
```

Mỗi bản mang tổng hiện tại, phiên bản tăng dần và cờ hoàn tất theo chính sách. Sink cần ngăn bản cũ tới sau ghi đè bản mới. Phiên bản phải được phục hồi nhất quán; tạo lại bộ đếm từ đầu sau lỗi có thể phá thứ tự cập nhật.

Nếu dùng phần chênh lệch, r5 có thể phát điều chỉnh +40. Khi bản điều chỉnh bị giao lại, sink phải nhận diện cùng một điều chỉnh để không cộng hai lần. Cả ghi giá trị thay thế lẫn ghi chênh lệch đều cần một hợp đồng retry và khôi phục rõ ràng.

Việc phát bản hoàn tất rồi xóa state cũng có thể gặp lỗi giữa chừng:

- Nếu đầu ra đã ghi nhưng checkpoint chưa xác nhận, khôi phục có thể phát lại đầu ra đó.
- Nếu state bị coi là đã xóa nhưng đầu ra chưa được ghi bền vững, kết quả có thể bị mất.

Engine và sink cần cơ chế nhất quán hoặc phép ghi lũy đẳng phù hợp để xử lý các tình huống này. Watermark chỉ xác định lúc cửa sổ đủ điều kiện hoàn tất; nó không tự bảo đảm giao nhận đúng một lần trên mọi hệ thống đích.

### 10.1. Dữ liệu quá trễ cần đủ thông tin để sửa

Nhánh riêng của e8 nên giữ được tham chiếu dữ liệu gốc và ngữ cảnh quyết định, chẳng hạn:

```json
{
  "event_id": "e8",
  "product_id": "A",
  "event_at": "2026-05-01T10:04:00Z",
  "amount": 25,
  "window_start": "2026-05-01T10:00:00Z",
  "window_end": "2026-05-01T10:05:00Z",
  "watermark_at_decision": "2026-05-01T10:08:00Z",
  "state_expiry": "2026-05-01T10:08:00Z",
  "reason": "window_retention_reached"
}
```

Trong hệ thống thật còn cần namespace nguồn, schema, partition, offset hoặc tham chiếu lưu trữ để truy vết. Bản ghi hợp lệ nhưng quá trễ không cùng loại lỗi với bản ghi sai schema. Nếu đưa chung vào một kho cách ly, vẫn nên giữ lý do để quy trình xử lý không đánh đồng chúng.

Đối soát có thể tính lại C0 từ tập sự kiện chuẩn, khử trùng và công bố 215 bằng phiên bản có thẩm quyền. Nếu đọc cả raw và nhánh quá trễ, cần tránh tính e8 hai lần. Nếu phát điều chỉnh +25 vào kết quả 190, phải bảo vệ điều chỉnh khỏi tác động lặp khi retry.

Cờ hoàn tất của phiên bản trực tuyến phải được diễn giải cùng chính sách: nó ngừng nhận cập nhật từ đường trực tuyến sau hạn giữ. Khi có đối soát lịch sử, hệ thống có thể phát một bản sửa với nguồn tính và phiên bản riêng được phối hợp rõ. Không để hai job cùng ghi một khóa mà không có quy tắc ưu tiên hoặc so sánh phiên bản.

### 10.2. Giữ raw giúp tính lại mà không phụ thuộc state còn sống

State tổng hợp phục vụ xử lý đang chạy; kho raw hoặc tập sự kiện chuẩn phục vụ khả năng tái tạo và truy vết lâu hơn. Dọn state C0 không nên bị hiểu là phải xóa dữ liệu gốc của C0.

Một quy trình DataOps có thể điều phối tính lại các khoảng có dữ liệu quá trễ, kiểm tra khóa và tổng, rồi công bố kết quả mới vào kho dữ liệu hoặc lakehouse. Các mô hình biến đổi theo lô có thể đọc cùng danh tính sự kiện và định nghĩa cửa sổ với đường streaming để hạn chế sai khác ngữ nghĩa.

Điểm cần thống nhất là định nghĩa phép tính, không nhất thiết là cùng một cách thực thi. Một truy vấn theo lô trên dữ liệu đã có không cần tái hiện nguyên xi nhịp watermark để tạo tổng đã đối soát; nó cần tập sự kiện đúng, khử trùng đúng và cùng quy tắc phân cửa sổ.

## 11. Chọn khoảng lùi và thời hạn giữ bằng bằng chứng

Một cấu hình cần cân đối ít nhất bốn yếu tố: mức nhanh của kết quả đầu, tỷ lệ dữ liệu còn sửa được trực tuyến, dung lượng state và chi phí đối soát sau hạn.

| Thay đổi trong cùng mô hình | Tác động thường cần đánh giá |
|---|---|
| Tăng `Δ` | Watermark tiến chậm hơn theo dữ liệu; phát đầu và dọn state có thể muộn hơn |
| Giảm `Δ` | Kết quả có thể ra sớm hơn; nhiều sự kiện rơi vào vùng cập nhật muộn hoặc quá hạn hơn |
| Tăng `L` | Giữ thêm cơ hội sửa sau phát đầu, đồng thời giữ state lâu hơn |
| Giảm `L` | Dọn state sớm hơn; tăng trách nhiệm đối soát ngoài đường trực tuyến |
| Thay đổi chính sách idle | Có thể giải phóng tiến độ bị giữ, nhưng thay đổi số dữ liệu cũ khi đầu vào trở lại |

Các tác động trên mô tả chiều thay đổi cần xem xét; mức độ thực tế phụ thuộc phân phối dữ liệu và topo. Một cửa sổ đang bị partition khác giữ không nhất thiết phát sớm chỉ vì giảm `Δ` ở một partition.

### 11.1. Chọn theo phân phối, phạm vi nguồn và giá trị nghiệp vụ

Không chọn thời hạn chỉ từ độ trễ trung bình. Cần xem đuôi phân phối, thời điểm tải cao, hành vi gửi bù và lỗi kéo dài. Cũng cần phân biệt:

- Độ trễ giữa event time và thời điểm operator quan sát.
- Mức sai thứ tự so với event time lớn nhất của cùng nguồn.
- Độ lệch giữa tiến độ các partition.
- Giá trị nghiệp vụ của sự kiện bị chuyển quá trễ.

Các đại lượng này liên quan nhưng không thay thế nhau. Một nguồn có thể gửi dữ liệu tuần tự, nhưng toàn bộ dữ liệu đang chậm nhiều giờ so với thời gian thực. Mức sai thứ tự nhỏ không có nghĩa dashboard đang cập nhật mới.

Với nguồn trực tiếp có clock đáng tin cậy, chênh lệch giữa thời gian hiện tại và watermark có thể giúp quan sát độ mới của kết quả. Với replay lịch sử, con số đó có thể rất lớn một cách chủ đích; phải phân tích tiến độ trong phạm vi replay thay vì dùng cùng ngưỡng cảnh báo của luồng trực tiếp.

Một quyết định nghiệp vụ có thể chấp nhận kết quả đầu nhanh, sau đó đối soát các sự kiện hiếm nhưng có giá trị lớn. Quyết định khác có thể ưu tiên chờ lâu hơn. Cần diễn đạt bằng yêu cầu dữ liệu cụ thể, không chỉ “tăng watermark cho an toàn”.

### 11.2. Ước lượng và quan sát state

Với cửa sổ cố định, số khóa nghiệp vụ hoạt động và số cửa sổ còn sống là hai yếu tố lớn ảnh hưởng số mục state. Thời hạn giữ dài hơn làm nhiều cửa sổ có thể cùng tồn tại; một event-time watermark đứng yên cũng làm trì hoãn việc dọn.

Ước lượng ban đầu nên tính cả metadata, timer, cấu trúc backend và checkpoint. Sau đó quan sát số mục state thực, dung lượng vật lý, thời gian checkpoint và thời gian phục hồi trong tải đại diện. Không dùng riêng phép nhân “số sự kiện mỗi giây × vài phút” để kết luận dung lượng cho một phép tổng hợp đã nén nhiều sự kiện thành một mục tổng.

Nếu state tăng, hãy phân biệt tăng số khóa mới, tăng số cửa sổ chưa dọn, đầu vào giữ watermark và vấn đề dọn ở backend. Chỉ tăng bộ nhớ có thể kéo dài thời gian trước khi lỗi mà không giải quyết nguyên nhân tiến độ bị đứng.

## 12. Chỉ số vận hành gắn với quyết định watermark

| Nhóm theo dõi | Dữ liệu nên quan sát | Cách dùng |
|---|---|---|
| Tiến độ đầu vào | Watermark từng partition hoặc nhánh, thời điểm hoạt động gần nhất | Tìm đầu vào đang giới hạn tiến độ |
| Tiến độ operator | Watermark nhận được, watermark phát ra | Xác định đoạn topo đang giữ tiến độ |
| Cửa sổ | Số cửa sổ mở, đã phát nhưng còn giữ, đủ điều kiện dọn | Kiểm tra vòng đời và nhu cầu state |
| Dữ liệu trễ | Số sự kiện được nhận sau phát đầu, số quá hạn, giá trị liên quan | Đánh giá chính sách `Δ` và `L` |
| State và checkpoint | Dung lượng, số khóa, timer, thời gian chụp và phục hồi | Đánh giá chi phí cùng khả năng vận hành |
| Chất lượng timestamp | Thiếu thời gian, lỗi múi giờ, xa tương lai | Bảo vệ tiến độ khỏi dữ liệu lỗi |
| Kết quả | Số phiên bản, thời gian phát đầu, thời gian hoàn tất, chênh lệch đối soát | Cho biết chất lượng đầu ra với người dùng |

Theo chính sách bài tập, e5 là một sự kiện được nhận sau phát kết quả đầu; e8 là một sự kiện bị chuyển quá hạn. Không gộp cả hai rồi gọi tất cả là “bị loại”. Một phần dữ liệu muộn đã được tính đúng trong phiên bản 190.

Trạng thái của ba cửa sổ tại cuối bảng là: C0 đã dọn, C1 đã phát đầu còn giữ và C2 đang mở. Đây là ví dụ một bộ chỉ số trạng thái có thể giải thích được kết quả quan sát, thay vì chỉ hiển thị tổng số hàng.

Khi cảnh báo watermark đứng, cần kèm nguồn giới hạn tiến độ, backlog và hoạt động đầu vào. Khi cảnh báo số sự kiện quá hạn tăng, cần xem thay đổi nguồn, clock, partition, replay hoặc chính sách idle trước khi thay đổi thời hạn.
## 13. Bài tập tự thực hành

Dùng bộ dữ liệu ở mục 5, trừ khi câu hỏi nói rõ một thay đổi. Mỗi tình huống thay đổi là độc lập; không cộng dồn chúng vào nhau.

### Bài 1: Tính tiến độ sau r3

Tính watermark của P0, P1 và watermark hợp nhất sau r3. Giải thích vì sao C0 chưa được phát kết quả đầu dù P0 đã nhận sự kiện lúc 10:08.

### Bài 2: Hai sự kiện cùng thuộc C0

So sánh e5 tại r5 và e8 tại r8. Nêu watermark trước từng bản ghi, hạn giữ C0 và hành động tương ứng. Tại sao việc cả hai cùng có event time nhỏ hơn watermark không làm chúng có cùng kết quả xử lý?

### Bài 3: Đọc đầu ra đúng giao thức

Bên tiêu thụ nhận ba bản C0 có tổng 150, 190 và 190. Hãy cho biết giá trị cần hiển thị sau bản cuối, phiên bản nào được giữ và lý do không cộng ba số này.

### Bài 4: Không giữ thêm sau phát đầu

Giữ nguyên dữ liệu, `Δ = 2 phút` và quy tắc biên, nhưng đặt `L = 0`. C0 được hoàn tất theo chính sách ở bước nào, có tổng bao nhiêu và còn thiếu bao nhiêu so với tập dữ liệu đầy đủ của C0?

### Bài 5: Giữ lâu hơn

Giữ nguyên dữ liệu và `Δ`, nhưng đặt `L = 5 phút`. e8 còn được nhận vào C0 không? C0 đạt hạn dọn tại bước nào trong bảng, nếu có?

### Bài 6: Luồng dừng sau r4

Quay lại `L = 3 phút`. Giả sử không còn bản ghi mới sau r4 và không có tín hiệu kết thúc hay cơ chế tiến độ bổ sung. Sau mười phút đồng hồ xử lý, có thể tự kết luận C0 đã được dọn không?

### Bài 7: Dùng sai watermark toàn cục

Tại sau r3, một người lấy event time lớn nhất của mọi partition rồi trừ hai phút, thu được 10:06 và dùng làm watermark chung. Cách này bỏ qua dữ kiện nào? Nó sẽ thay đổi quyết định phát đầu của C0 như thế nào so với mô hình đúng?

### Bài 8: Ghi lại dữ liệu quá hạn

Thiết kế tối thiểu thông tin cần giữ để đối soát e8. Nếu tính lại từ cả bảng raw và nhánh quá hạn, cần tránh lỗi gì? Nêu kết quả C0 sau đối soát đúng.

## 14. Tự đối chiếu

**Bài 1.** `WM_P0 = 10:08 - 2 phút = 10:06`; `WM_P1 = 10:02 - 2 phút = 10:00`; watermark chung là 10:00. C0 có cuối cửa sổ 10:05 nên chưa đủ điều kiện phát đầu. P1 đang giới hạn tiến độ chung.

**Bài 2.** Trước r5, watermark là 10:05 và hạn C0 là 10:08, nên e5 được nhận như cập nhật muộn; tổng tăng từ 150 lên 190. Trước r8, watermark đã là 10:08, đạt hạn giữ nên e8 đi nhánh quá trễ. Điều kiện tiếp nhận của bài xét hạn cửa sổ chứ không chỉ so event time với watermark.

**Bài 3.** Giữ phiên bản 3 cho cùng khóa C0 và hiển thị 190, kèm trạng thái hoàn tất theo chính sách. Các hàng là bản thay thế, không phải khoản phát sinh độc lập. Nếu phiên bản 2 bị giao lại sau phiên bản 3, sink vẫn phải bảo vệ phiên bản 3.

**Bài 4.** C0 hoàn tất và dọn tại r4 khi watermark đạt 10:05. Tổng là 150. e5 và e8 đều không còn được nhận vào state của C0 khi đến, nên chênh lệch với tổng đầy đủ 215 là `40 + 25 = 65`. Đây là thay đổi trách nhiệm giữa đường trực tuyến và đối soát, không có nghĩa hai sự kiện trở thành sai về nghiệp vụ.

**Bài 5.** Hạn C0 mới là 10:10. Trước r8, watermark là 10:08, nên nhận e8 và tổng C0 đạt 215. Tại r10, watermark đạt 10:10 và C0 được hoàn tất, dọn theo chính sách đã thay đổi. Mốc phát kết quả đầu của C0 vẫn là r4 vì `Δ` và cuối cửa sổ không đổi.

**Bài 6.** Không. Sau r4, watermark giữ ở 10:05 nếu không có cơ chế nào làm nó tiến. Đồng hồ xử lý trôi qua mười phút không tự đưa watermark tới hạn 10:08. C0 đã phát đầu nhưng còn state trong mô hình này.

**Bài 7.** Cách tính bỏ qua việc P1 mới có tiến độ 10:00. Nó sẽ phát kết quả đầu C0 ngay sau r3 thay vì r4. Điều đó vi phạm quy tắc hợp nhất đã chọn; các quyết định về thời gian sau đó cũng có thể bị đẩy sớm. Không dùng mốc nhanh nhất để đại diện tiến độ của mọi đầu vào.

**Bài 8.** Cần giữ danh tính nguồn/sự kiện, thời gian nghiệp vụ, số tiền, khóa cửa sổ, watermark và hạn tại lúc quyết định, cùng thông tin truy vết tới lần giao gốc. Nếu đọc raw và nhánh quá hạn, e8 có thể xuất hiện ở cả hai nơi nên phải nhận diện cùng một sự kiện để không cộng hai lần. Tổng đúng theo toàn bộ dữ liệu hợp lệ là 215.

## 15. Áp dụng vào một pipeline dữ liệu

Trước khi cấu hình watermark, hãy viết rõ timestamp nghiệp vụ, phạm vi bảo đảm thứ tự của nguồn và cách xử lý timestamp lỗi. Sau đó xác định cách tạo tiến độ từng đầu vào, cách hợp nhất khi đầu vào chậm hoặc nhàn rỗi, cùng hành vi khi nguồn quay trở lại.

Với mỗi operator có state, cần trả lời state phục vụ phép tính gì, điều kiện nào chứng minh có thể dọn, sau khi dọn dữ liệu cũ đi đâu và ai chịu trách nhiệm sửa kết quả. Cuối cùng, thống nhất giao thức đầu ra, cơ chế khôi phục và danh tính của mọi phần điều chỉnh.

Trong ví dụ, watermark hợp nhất quyết định khi nào C0 được phát; thời hạn giữ thêm cho phép e5 sửa tổng; hạn dọn giới hạn state và đẩy e8 sang đối soát. Ba quyết định này phối hợp để tạo một đường trực tuyến có chi phí hữu hạn và một đường sửa lịch sử có thể truy vết.