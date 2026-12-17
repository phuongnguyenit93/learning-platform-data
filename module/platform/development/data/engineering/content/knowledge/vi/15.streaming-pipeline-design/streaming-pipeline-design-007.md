# Xử lý sự kiện đến sau watermark theo chính sách nghiệp vụ

Một cửa sổ đã phát kết quả không có nghĩa mọi sự kiện ngoài đời đã đến đủ. Thiết bị có thể mất mạng, connector có backlog, bản ghi có thể được phát lại hoặc nguồn có thể sửa dữ liệu cũ. Khi một sự kiện đến sau watermark, câu hỏi cần trả lời không chỉ là “engine còn nhận không?” mà còn là **kết quả nào được phép thay đổi, trong thời hạn nào và người dùng sẽ thấy thay đổi ra sao**.

Bài này trình bày cách chuyển yêu cầu đó thành chính sách có thể thực thi: bỏ khỏi phép tính trực tuyến nhưng giữ bằng chứng, cập nhật kết quả, phát correction hoặc đưa vào backfill. Ví dụ dùng báo cáo sản lượng đóng gói, với số liệu tự chứa và không yêu cầu môi trường chạy cụ thể.

Sau bài học, bạn có thể:

- Phân biệt watermark, dữ liệu muộn, trạng thái cửa sổ và hạn chốt nghiệp vụ.
- Chọn đường xử lý cho bản ghi muộn theo tác động và khả năng phục hồi.
- Thiết kế revision, idempotency và hợp đồng đầu ra khi một cửa sổ có nhiều kết quả.
- Xây dựng backfill có phạm vi, phiên bản và cơ chế công bố rõ ràng.
- Đo phần dữ liệu và giá trị bị ảnh hưởng thay vì chỉ đếm record bị bỏ.

## 1. Watermark không phải lệnh chốt nghiệp vụ

Trong xử lý theo event time, watermark biểu diễn tiến độ thời gian theo chính sách của hệ thống. Engine dùng nó cùng quy tắc toán tử để phát kết quả, giới hạn state hoặc xử lý dữ liệu quá muộn.

Watermark không bảo đảm mọi nguồn đã gửi tất cả sự kiện cũ. Nó cũng không tự quyết định một báo cáo đã đóng về mặt nghiệp vụ hoặc một correction có được tiếp nhận hay không.

| Khái niệm | Ý nghĩa | Không nên suy ra |
| --- | --- | --- |
| Event time | Thời điểm sự kiện được xác định là xảy ra | Record đã đến pipeline vào thời điểm đó |
| Thời điểm nhận tin cậy | Khi hạ tầng đã nhận và lưu bền vững record | Engine đã xử lý và ghi đích xong |
| Processing time | Đồng hồ tại thời điểm thực thi | Thứ tự nghiệp vụ hoặc tính đầy đủ |
| Watermark | Tiến độ event time theo engine/chính sách | Sự thật tuyệt đối rằng không còn dữ liệu cũ |
| Hạn sửa trực tuyến | Ranh giới nghiệp vụ cho đường cập nhật nhanh | State chắc chắn còn đủ để cập nhật |
| Hạn backfill | Ranh giới tiếp nhận tính lại tự động | Dữ liệu sau hạn có thể bị xóa vô điều kiện |

Ví dụ, một doanh nghiệp có thể chấp nhận sửa báo cáo trong 24 giờ, trong khi engine chỉ giữ state trực tuyến một khoảng ngắn hơn. Phần còn lại cần một đường tính lại từ dữ liệu bền vững. Tăng watermark không phải cách duy nhất để đáp ứng yêu cầu.

### 1.1 “Sau watermark” phải gắn với ngữ cảnh

Cần biết đang nói tới watermark nào, ở toán tử nào và thời điểm quan sát nào.

Một record có `event_time` nhỏ hơn watermark đang quan sát có thể là record muộn theo mô tả vận hành. Nhưng quyết định nhận, bỏ hoặc phát lại còn phụ thuộc:

- Toán tử là tổng hợp cửa sổ, join, dedup hay xử lý state tùy biến.
- Cửa sổ còn tồn tại không.
- Có cấu hình allowed lateness, trigger hoặc đường side output không.
- Engine dùng tiến độ riêng hay phối hợp nhiều đầu vào.
- Hành vi cập nhật watermark giữa các batch hoặc task.

Trong Spark Structured Streaming, bảo đảm watermark có một chiều: dữ liệu trong ngưỡng chậm được bảo vệ theo điều kiện toán tử; dữ liệu chậm hơn ngưỡng có thể được xử lý hoặc không. Không dùng một ngưỡng để cam kết mọi record vượt nó đều bị loại chính xác. Xem [Spark: watermark và bảo đảm tổng hợp](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html).

Do đó, một chính sách nghiệp vụ phải có ranh giới riêng có thể kiểm chứng, thay vì phụ thuộc vào việc một record quá ngưỡng tình cờ vẫn được engine nhận.

### 1.2 Record muộn và cửa sổ đã qua lần phát chính là hai cách nhìn

Giả sử cửa sổ là [10:00,10:10), watermark hiện ở 10:07. Record event time 10:06 nằm sau tiến độ đã công bố, nhưng cửa sổ chưa qua mốc kết thúc 10:10.

Khi watermark đã vượt 10:10, cửa sổ có thể đã phát lần chính. Tùy engine và cấu hình, nó vẫn có thể giữ state để nhận thêm, hoặc đã bị dọn.

Luôn mô tả cả thời gian record và vòng đời cửa sổ. Không dùng một từ “late” để che sự khác nhau giữa “đến sau tiến độ”, “đến sau kết quả đầu tiên” và “đến sau khi state đã bị xóa”.

## 2. Tình huống: báo cáo sản lượng theo cửa sổ 10 phút

Một dây chuyền đóng gói L1 phát các quan sát sản lượng. Mỗi quan sát có định danh ổn định và giá trị số sản phẩm. Báo cáo cộng giá trị của các quan sát hợp lệ theo cửa sổ event time.

Đây là dữ kiện học tập, không phải cấu hình mặc định của một công cụ. Mọi thời điểm dưới đây thuộc **2026-11-12, UTC**, trừ khi ghi ngày khác.

### 2.1 Hợp đồng dữ liệu

- Khóa quan sát là `source_system + line_id + event_id`.
- `revision` tăng khi nguồn sửa chính quan sát đó.
- Mỗi revision là một ảnh đầy đủ của giá trị, không phải lượng cần cộng thêm.
- Cùng khóa và revision phải có cùng nội dung logic.
- Trong ví dụ, revision không được đổi line_id hoặc event_time.
- Quantity là số nguyên không âm, đơn vị “sản phẩm”.
- Bản sao cùng khóa/revision không đóng góp thêm vào tổng.
- Chỉ revision hợp lệ mới nhất của mỗi quan sát được dùng trong tập kết quả tương ứng.

Một record minh họa:

```json
{
  "source_system": "packaging",
  "line_id": "L1",
  "event_id": "E2",
  "revision": 2,
  "event_time": "2026-11-12T10:04:00Z",
  "quantity": 18,
  "first_received_at": "2026-11-12T10:20:00Z",
  "schema_version": 1
}
```

`first_received_at` là thời điểm hạ tầng tin cậy nhận **revision này** lần đầu, không lấy tùy ý từ đồng hồ thiết bị. Nếu retry hoặc replay cùng revision, định danh và bằng chứng thời điểm nhận đầu được giữ ổn định.

### 2.2 Bộ dữ liệu

Cửa sổ cần theo dõi là **W=[10:00,10:10)**. Đóng bên trái và mở bên phải.

| Lần nhận | Event | Revision | Event time | Quantity | Nhận tin cậy lần đầu |
| --- | --- | --- | --- | --- | --- |
| R1 | E1 | 1 | 10:01 | 10 | 10:01:02 |
| R2 | E2 | 1 | 10:04 | 20 | 10:04:03 |
| R3 | E3 | 1 | 10:08 | 5 | 10:09:00 |
| R4 | E4 | 1 | 10:06 | 7 | 10:13:00 |
| R5 | E4 | 1 | 10:06 | 7 | Giao lại lúc 10:14; lần đầu vẫn 10:13 |
| R6 | E2 | 2 | 10:04 | 18 | 10:20:00 |
| R7 | E5 | 1 | 10:09 | 3 | 11:05:00 |
| R8 | E6 | 1 | 10:10 | 4 | 10:11:00 |

R8 thuộc cửa sổ [10:10,10:20), không thuộc W. Bảng đánh số để tham chiếu dữ liệu; thứ tự hàng không dùng làm thứ tự nhận, vì R8 đến trước R4.

Để phân tích tình huống muộn, giả sử tại thời điểm xử lý R4, toán tử chính đã có watermark vượt 10:10 và đã phát kết quả của W từ R1–R3. Đây là trạng thái tiến độ được cho trước, không suy ra tự động từ vài record trong bảng. Các đầu vào khác hoặc metadata nguồn có thể góp phần tạo tiến độ đó.

### 2.3 Yêu cầu nghiệp vụ

Chủ sở hữu báo cáo chọn:

1. Công bố kết quả sớm khi đường xử lý chính đủ điều kiện.
2. Revision có lần nhận đầu **trước 10:40** được xét vào tập sửa trực tuyến của W.
3. Revision nhận từ 10:40 đến **trước 10:10 ngày 2026-11-13** được đưa vào backfill tự động.
4. Revision nhận từ mốc 24 giờ đó trở đi được giữ bằng chứng và chuyển xử lý ngoại lệ, không tự sửa báo cáo.
5. Một correction phải làm người đọc biết kết quả nào thay thế kết quả trước.
6. Mọi kết quả công bố cần có phạm vi đầu vào, phiên bản phép tính và trạng thái chất lượng.

Hạn sửa trực tuyến là `window_end + 30 phút`; hạn backfill là `window_end + 24 giờ`. Các mốc này là **hạn theo thời điểm nhận**, không phải allowed lateness theo watermark của engine.

## 3. Chọn chính sách theo nhu cầu, không theo thói quen của engine

| Chính sách | Phù hợp khi | Cần bảo đảm |
| --- | --- | --- |
| Bỏ khỏi kết quả trực tuyến, giữ audit | Đầu ra nhanh chấp nhận mất một phần theo hợp đồng | Biết phần bị bỏ và có bằng chứng |
| Nhận muộn vào kết quả còn sửa được | State hoặc nguồn tính lại còn đủ, sink hỗ trợ cập nhật | Khóa kết quả, revision, idempotency |
| Phát correction riêng | Kết quả đã phát hành cần giữ lịch sử | Liên kết kết quả cũ/mới và người đọc hiểu correction |
| Chuyển sang backfill | Không còn đủ state trực tuyến hoặc tính lại hiệu quả hơn | Archive, phạm vi, phiên bản và công bố có đối soát |
| Xử lý ngoại lệ | Đã qua hạn tự động hoặc tác động cần đánh giá | Người sở hữu, lý do và bằng chứng giải quyết |

Không có một chính sách đúng cho mọi dữ liệu. Một bảng theo dõi gần thời gian thực có thể chấp nhận bỏ phần rất muộn khỏi view nhanh, nhưng bảng lịch sử phải giữ đủ để tính lại. Một báo cáo có phiên bản có thể giữ bản cũ và phát hành bản sửa, thay vì âm thầm đổi dữ liệu mà người dùng đã tải.

“Drop” nên nói rõ bỏ khỏi đâu. Bỏ khỏi một toán tử không đồng nghĩa xóa bản ghi nguồn. Trong thiết kế dữ liệu có khả năng phục hồi, cần phân biệt log raw, tập hợp lệ và kết quả đang phục vụ.

### 3.1 Chính sách cho ví dụ

Áp dụng yêu cầu của W:

| Dữ liệu | Phân loại nghiệp vụ | Hành vi |
| --- | --- | --- |
| E1v1, E2v1, E3v1 | Trong hạn, trước lần phát chính | Đóng góp vào kết quả đầu |
| E4v1 | Sau watermark nhưng trong hạn sửa | Sửa kết quả trực tuyến |
| Bản sao E4v1 | Cùng quan sát và revision | Không cộng thêm |
| E2v2 | Revision mới trong hạn sửa | Thay đóng góp 20 bằng 18 |
| E5v1 | Sau hạn trực tuyến, trước hạn backfill | Tính vào thế hệ backfill |
| E6v1 | Thuộc cửa sổ tiếp theo | Không sửa W |

Việc E4 và E2v2 được nghiệp vụ chấp nhận chưa chứng minh toán tử tổng hợp ban đầu còn state. Kiến trúc phải có đường thực thi lời hứa đó.

### 3.2 Bản ghi không hợp lệ đi qua đường khác

Timestamp sai, quantity âm hoặc cùng định danh/revision nhưng khác nội dung là vấn đề chất lượng, không đơn giản là dữ liệu muộn.

Thứ tự hợp lý là:

```text
lưu bằng chứng raw
→ kiểm tra cấu trúc và ngữ nghĩa
→ xác định định danh/revision
→ phân loại thời gian theo chính sách
→ áp dụng hoặc đưa vào hàng đợi phù hợp
```

Không cho record có timestamp xa tương lai đẩy watermark rồi làm một loạt record bình thường trông như quá muộn. Cũng không thay timestamp lỗi bằng thời gian xử lý hiện tại để record vượt qua cửa kiểm tra.

## 4. Biến hạn nghiệp vụ thành quy tắc xác định

Một bộ phân loại khái niệm cho từng revision hợp lệ:

```text
window = event_time_window(record.event_time)
online_cutoff = window.end + 30 phút
backfill_cutoff = window.end + 24 giờ

if first_received_at < online_cutoff:
    policy_class = ONLINE_ELIGIBLE
else if first_received_at < backfill_cutoff:
    policy_class = BACKFILL_ELIGIBLE
else:
    policy_class = MANUAL_EXCEPTION
```

Mã giả này không có nghĩa mọi record ONLINE_ELIGIBLE phải đi vào cùng một stateful operator. Nếu state không còn, hệ thống có thể sửa từ kho fact hoặc tạo một lần tính lại nhanh.

### 4.1 Quy tắc ở điểm biên

Trong ví dụ:

- Nhận lúc 10:39:59.999 thuộc hạn trực tuyến.
- Nhận đúng 10:40:00 thuộc backfill.
- Nhận đúng 10:10:00 ngày hôm sau thuộc ngoại lệ.
- Event time đúng 10:10 thuộc cửa sổ tiếp theo.

Hợp đồng cần thống nhất độ chính xác timestamp và cách so sánh. “Khoảng nửa giờ” là mô tả quá mơ hồ cho dữ liệu ở biên.

### 4.2 Vì sao dùng thời điểm nhận đầu, không dùng lúc job xử lý?

Giả sử revision đã được nhận bền vững lúc 10:39, nhưng backlog khiến job chỉ xử lý lúc 10:45. Theo hợp đồng của bài, nó vẫn thuộc tập trực tuyến.

Nếu dùng `now()` khi retry, cùng revision có thể được phân loại ONLINE ở lần đầu, BACKFILL ở lần sau. Kết quả trở nên phụ thuộc sự cố vận hành.

Ngược lại, nếu nguồn tự gắn “đã gửi lúc 10:30” nhưng hạ tầng chỉ nhận lúc 11:00, không được tự coi là đã nhận trước cutoff. Cần chọn mốc có độ tin cậy phù hợp và lưu bằng chứng.

### 4.3 Đến cutoff chưa có nghĩa đã xử lý hết

Muốn chốt kết quả trực tuyến của W, cần xử lý hết phạm vi revision đủ điều kiện đã nhận trước cutoff, không chỉ đợi đồng hồ qua 10:40.

Cần một frontier hoặc barrier chứng minh:

- Các record trong phạm vi tiếp nhận đã được đọc.
- Kiểm tra, dedup và revision đã hoàn tất đến phạm vi đó.
- Các ghi kết quả và lỗi liên quan đã được xác nhận.
- Không còn tác vụ đang chờ có thể thay đổi tập trực tuyến theo hợp đồng.

Nếu backlog chưa xử lý hết, có thể hiển thị `CLOSING_PENDING` hoặc trạng thái tương đương. Không gắn nhãn “đã chốt đủ” chỉ vì timer đã chạy.

## 5. Chọn kiến trúc để lời hứa sửa dữ liệu thực hiện được

Có ba hướng chính. Có thể kết hợp chúng cho các giai đoạn khác nhau.

### 5.1 Giữ state trực tuyến lâu hơn

Engine giữ dữ liệu hoặc bộ tích lũy đủ lâu để nhận thêm sự kiện, rồi phát kết quả mới.

Ưu điểm là sửa nhanh khi state còn. Chi phí gồm state lớn hơn, checkpoint lâu hơn và tải ghi kết quả nhiều hơn. Một ngưỡng lớn vẫn không xử lý được mọi trường hợp: correction đến sau khi state đã dọn hoặc replay cũ có thể cần đường khác.

Trong Flink DataStream event-time windows, allowed lateness giữ cửa sổ sau lần phát chính; late element còn trong hạn có thể gây late firing. Dữ liệu quá muộn có thể được thu qua side output khi cấu hình. Đó là tính năng của window operator, không phải một chính sách nghiệp vụ chung cho mọi toán tử. Xem [Flink: allowed lateness và late data](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/operators/windows/).

Điểm cần phân biệt:

```text
Allowed lateness của engine:
  thường gắn với watermark và vòng đời cửa sổ.

Hạn 10:40 trong bài:
  gắn với first_received_at của từng revision.
```

Hai ranh giới không tự đồng nhất. Nếu muốn engine thực thi yêu cầu nghiệp vụ, cần thiết kế và kiểm chứng cách chúng ghép với nhau, kể cả backlog, nguồn idle và tiến độ nhiều partition.

### 5.2 Giữ fact chuẩn rồi sửa kết quả từ fact

Mọi revision hợp lệ được lưu bền vững. Với một phạm vi hữu hạn như L1/W, hệ thống chọn revision đúng theo chính sách rồi tính lại tổng.

Ưu điểm:

- Không phụ thuộc hoàn toàn vào state đã dọn của query đầu tiên.
- Dễ đối chiếu tập revision đã dùng.
- Phù hợp cả correction và backfill.

Chi phí là đọc lại dữ liệu, công bố phiên bản và kiểm soát cạnh tranh với đường trực tuyến.

Một kiến trúc khái niệm:

```mermaid
flowchart LR
    S[Nguồn quan sát] --> RAW[Raw có bằng chứng tiếp nhận]
    RAW --> V[Kiểm tra và định danh revision]
    V --> F[Fact chuẩn lưu các revision]
    V --> Q[Vùng lỗi chất lượng]
    F --> O[Tập đủ điều kiện trực tuyến]
    F --> B[Tập đủ điều kiện backfill]
    O --> C[Tính hoặc sửa kết quả nhanh]
    B --> R[Tính lại có phạm vi]
    C --> P[Bộ công bố kết quả]
    R --> P
    P --> CUR[View kết quả đang phục vụ]
    P --> H[Lịch sử kết quả và lineage]
```

Raw, fact và kết quả là ba tầng có ý nghĩa khác nhau. Raw giữ bằng chứng nhận; fact biểu đạt revision hợp lệ; kết quả áp dụng chính sách sử dụng revision.

### 5.3 Phát correction tách khỏi kết quả gốc

Một báo cáo đã phát hành có thể cần giữ nguyên artifact cũ. Correction ghi quan hệ thay thế:

```json
{
  "correction_id": "L1-W-g1-r3",
  "result_key": "L1|2026-11-12T10:00:00Z|10m|policy-v1",
  "replaces_result": "L1-W-g1-r2",
  "new_result": "L1-W-g1-r3",
  "reason": "SOURCE_REVISION",
  "affected_event": "E2",
  "old_quantity": 20,
  "new_quantity": 18
}
```

Tên định danh ở đây là ký hiệu minh họa. Một hệ thống thật cần quy tắc tạo định danh ổn định và lưu artifact mà chúng trỏ tới.

Correction có thể công bố giá trị thay thế đầy đủ hoặc chênh lệch. Người đọc phải biết loại nào. Nếu chỉ gửi một thông điệp “-2” mà không nói nó điều chỉnh kết quả nào, người dùng dễ áp dụng hai lần hoặc áp dụng vào sai phiên bản.

## 6. Tính đúng đóng góp khi có bản sao và revision

### 6.1 Không cộng mọi revision

Trong W, tập đầu tiên gồm:

```text
E1v1 = 10
E2v1 = 20
E3v1 = 5
Tổng đầu = 35
```

E4v1 được nghiệp vụ chấp nhận sửa trực tuyến:

```text
35 + 7 = 42
```

Bản sao E4v1 không tạo đóng góp mới:

```text
42 + 0 = 42
```

E2v2 thay quantity 20 bằng 18:

```text
42 - 20 + 18 = 40
```

Nếu cộng thêm 18, kết quả sai thành 60. Dedup theo `event_id + revision` chỉ giúp không áp dụng lại cùng revision; nó chưa tự loại đóng góp của revision cũ.

Khi backfill nhận E5v1:

```text
40 + 3 = 43
```

R8 không đóng góp vào W vì event time ở đúng 10:10. Kết quả trực tuyến theo tập nhận trước 10:40 là **40 sản phẩm**. Kết quả backfill theo dữ kiện đang có là **43 sản phẩm**.

### 6.2 Chọn revision theo phạm vi chính sách

Nếu muốn tái tạo bản chốt trực tuyến, chọn revision mới nhất **trong tập đủ điều kiện trực tuyến**, không chọn revision mới nhất vô điều kiện từ toàn kho.

Ví dụ, giả sử E2v3 nhận lúc 12:00. Nó có thể được xét vào backfill, nhưng không được làm thay đổi câu trả lời “bản trực tuyến được chốt theo cutoff 10:40 đã dùng gì?”.

Một phép tính hữu hạn khái niệm:

```text
eligible =
  valid revisions
  with event_time in W
  and first_received_at < selected_cutoff
  and received-source frontier included in the run

for each logical event key:
    reject identity/revision conflicts
    choose the greatest valid revision in eligible

sum chosen quantities
```

Nếu nghiệp vụ muốn một correction đặc biệt vượt qua cutoff, cần ghi quyết định và thế hệ kết quả mới. Không âm thầm đổi quy tắc chọn của bản cũ.

### 6.3 Mã giả cho cập nhật tăng dần

Giả sử sink hoặc kho trạng thái có giao dịch bao phủ đóng góp và tổng:

```text
apply_revision(record, result_scope):
    begin atomic operation

    previous = accepted contribution for
               (result_scope, record.logical_event_key)

    if record.revision < previous.revision:
        return STALE

    if record.revision == previous.revision:
        if same logical content:
            return DUPLICATE
        else:
            record durable conflict
            return CONFLICT

    old_quantity = previous.quantity if previous exists else 0
    delta = record.quantity - old_quantity

    replace accepted contribution with record
    update result by delta
    record application evidence

    commit all changes together
```

Đây là giao thức khái niệm, không phải mã dùng được cho mọi database. Nó đòi hỏi thao tác nguyên tử thực sự trong phạm vi đã nói.

Nếu ghi đóng góp và tổng vào hai hệ thống độc lập, đặt chúng cạnh nhau trong một hàm không tạo giao dịch chung. Có thể dùng changelog có idempotency, outbox phù hợp hoặc tính lại từ fact để tránh hai phần lệch nhau khi lỗi.

Revision thấp hơn đến sau không được làm lùi đóng góp. Hai nội dung khác nhau cùng revision không được giải quyết bằng “lấy bản đến sau”; đó là xung đột nguồn.

### 6.4 Các phép tính không đều sửa được bằng một delta đơn giản

| Phép tính | Thông tin cần giữ hoặc cách sửa |
| --- | --- |
| Sum | Đóng góp cũ/mới để tính chênh lệch |
| Count | Quy tắc sự tồn tại và lọc; revision không mặc nhiên là record mới |
| Average | Ít nhất tổng và mẫu số; không lấy trung bình của các trung bình tùy ý |
| Min/Max | Nếu giá trị cực trị bị sửa/xóa, có thể cần tập ứng viên hoặc tính lại |
| Distinct | Cần biết phần tử còn đóng góp từ sự kiện khác không |
| Percentile/median | Khả năng cập nhật/xóa phụ thuộc cấu trúc dữ liệu; thường cần phương án tính lại |
| Session | Sự kiện muộn có thể nối hai session, làm đổi cả ranh giới và khóa kết quả |
| Join | Một sự kiện muộn có thể tạo nhiều cặp hoặc đổi kết quả chưa ghép |

Với dữ liệu xóa hoặc correction làm thay đổi điều kiện lọc, cả tổng lẫn mẫu số có thể đổi. Hợp đồng của ví dụ không cho đổi event time/line_id. Nếu mở rộng để cho phép, một correction có thể phải gỡ đóng góp ở cửa sổ cũ và thêm vào cửa sổ mới trong cùng quy trình nhất quán.

## 7. Một cửa sổ có nhiều kết quả: sink phải hiểu ý nghĩa mỗi lần phát

### 7.1 Snapshot kết quả và delta kết quả khác nhau

Hai dạng thông điệp:

```text
Dạng snapshot:
  L1/W: tổng mới = 42

Dạng delta:
  L1/W: thay đổi cần áp dụng = +7
```

Nếu engine phát snapshot 35 rồi snapshot 42 mà sink cộng cả hai, tổng sai thành 77. Nếu engine phát delta +7 mà sink thay tổng bằng 7, kết quả cũng sai.

Beam phân biệt accumulating và discarding panes; trigger quyết định khi phát, accumulation mode quyết định dữ liệu được giữ qua các lần phát. Phải hiểu thông điệp đầu ra trước khi thiết kế sink. Xem [Beam: triggers và accumulation modes](https://beam.apache.org/documentation/programming-guide/).

Không dùng tên “update” chung chung. Hợp đồng nên ghi rõ thông điệp là tổng thay thế, chênh lệch, retraction hay changelog có cặp before/after.

### 7.2 Định danh kết quả

Khóa nghiệp vụ của tổng ví dụ gồm:

```text
line_id
window_start
window_end
metric_definition_version
policy_version
```

Không chỉ dùng ngày hoặc line_id vì sẽ làm các cửa sổ ghi đè nhau. Cũng không đưa một `run_id` ngẫu nhiên vào khóa bảng hiện hành rồi kỳ vọng upsert sẽ thay thế phiên bản cũ.

Tách:

- **Result key:** nhận diện câu hỏi nghiệp vụ.
- **Publication generation:** nhận diện một thế hệ tính/công bố có quyền phục vụ.
- **Result revision:** thay đổi trong một thế hệ.
- **Run_id:** lần thực thi, phục vụ audit.
- **Input manifest/frontier:** phạm vi dữ liệu được phép tham gia kết quả.

### 7.3 Lịch sử kết quả của W

| Thế hệ/Revision | Quantity | Ý nghĩa |
| --- | --- | --- |
| g1/r1 | 35 | Kết quả sớm từ E1v1, E2v1, E3v1 |
| g1/r2 | 42 | Đã thêm E4v1 |
| g1/r3 | 40 | Đã thay E2v1 bằng E2v2 |
| g2/r1 | 43 | Backfill có thêm E5v1 |

Không cộng 35, 42, 40 và 43 để ra sản lượng. Đây là bốn phiên bản trả lời cho cùng phạm vi theo hai thế hệ công bố.

Một dòng kết quả có thể chứa:

```json
{
  "line_id": "L1",
  "window_start": "2026-11-12T10:00:00Z",
  "window_end": "2026-11-12T10:10:00Z",
  "metric_definition_version": 1,
  "policy_version": 1,
  "generation": 2,
  "result_revision": 1,
  "quantity": 43,
  "status": "BACKFILL_PUBLISHED",
  "input_manifest": "L1-W-backfill-manifest-2",
  "transform_version": "production-count-v4",
  "published_at": "2026-11-12T11:10:00Z"
}
```

Ví dụ không khẳng định đã có các artifact hoặc đã triển khai job. Các tên dùng để minh họa những metadata cần lưu.

### 7.4 Ngăn một writer cũ ghi đè kết quả mới

Sau khi g2 được công bố, một task g1 retry không được ghi quantity 40 đè quantity 43. Chỉ so sánh revision trong từng job là chưa đủ, vì g1/r100 vẫn thuộc thế hệ cũ.

Cần một cơ chế phân quyền công bố cho từng scope, chẳng hạn:

1. Xây kết quả thế hệ mới trong staging.
2. Đối soát và tạo manifest hoàn chỉnh.
3. Chuyển con trỏ phiên bản đang phục vụ bằng thao tác nguyên tử hoặc compare-and-set.
4. Ngăn writer thế hệ cũ cập nhật vào scope hiện hành sau bàn giao.
5. Giữ artifact cũ để giải thích và quay về khi có lý do.

Generation không được gán tùy ý theo giờ máy của worker. Cần một bộ điều phối hoặc kho metadata quản lý quyền công bố và thứ tự. Đây là vấn đề fencing writer, không chỉ là thêm một cột số.

### 7.5 Trạng thái “final” phải có phạm vi

Có thể dùng vòng đời:

```text
PROVISIONAL
→ ONLINE_CLOSING
→ ONLINE_CLOSED
→ BACKFILL_PUBLISHED
→ AUTO_CLOSED
```

Các trạng thái không nhất thiết là một chuỗi tăng tuyến tính duy nhất. Một cửa sổ có thể chưa có backfill hoặc có nhiều lần phát hành backfill.

`ONLINE_CLOSED` nói tập trực tuyến đã chốt theo cutoff và frontier, không nói không có correction nữa. `AUTO_CLOSED` nói hạn xử lý tự động đã kết thúc và các phạm vi được chấp nhận đã xử lý xong, không xóa quyền ghi nhận ngoại lệ hoặc phát hành bản sửa theo quyết định mới.

Khi người dùng tải báo cáo, lưu generation/revision họ đã nhận. Nếu chỉ lưu đường dẫn `current`, khó giải thích vì sao một con số đã đổi sau đó.

## 8. Đường dữ liệu muộn phải bền vững và có thể đối soát

Một hàng đợi dữ liệu muộn nên giữ:

```text
logical_event_key, revision
event_time, first_received_at
window_key
policy_version, classification
watermark_observed và operator_id nếu có
raw_reference, source_position
reason_code
processing_status, attempt_count
resolved_result_reference
```

`watermark_observed` là bằng chứng quan sát, không dùng để tái tạo tùy tiện mọi quyết định của engine. Nếu không lấy được giá trị thật, không tự suy một giá trị rồi gán như telemetry đã đo.

### 8.1 Bỏ ở engine không tự tạo một kho dữ liệu muộn

Một số API có side output cho record bị loại; một số query chỉ cung cấp metric hoặc không có luồng per-record tiện dùng. Cần kiểm tra đúng toán tử và phiên bản.

Nếu yêu cầu phải giữ mọi revision, thiết kế tầng raw/fact trước stateful operator hoặc một đường tiếp nhận bền vững tương đương. Không đợi đến sau khi record đã bị toán tử bỏ mới tìm cách khôi phục nội dung.

Một nhánh phân loại nghiệp vụ có thể xác định ONLINE/BACKFILL/EXCEPTION theo cutoff. Nó không tự biết chính xác engine đã áp dụng record hay chưa. Muốn đối soát phần thực sự có trong kết quả, cần manifest, ledger đóng góp hoặc phép tính lại từ tập fact.

### 8.2 Hàng đợi muộn không phải nơi dữ liệu nằm vô thời hạn

Cần có:

- Người sở hữu chính sách và người vận hành hàng đợi.
- Thời hạn xử lý, mức ưu tiên và ngưỡng cần can thiệp.
- Quy tắc retry, chống trùng và giải quyết xung đột.
- Điều kiện được đánh dấu đã xử lý.
- Bằng chứng kết quả hoặc lý do không áp dụng.

Một record được lưu bền vững vào hàng đợi có thể cho phép tiến độ tiếp nhận tiếp tục, nhưng báo cáo chất lượng phải phản ánh nó chưa được áp dụng. Không gộp trạng thái “đã giữ để xử lý” thành “đã có trong kết quả”.

### 8.3 Quyền truy cập và dữ liệu nhạy cảm

Lưu đủ bằng chứng phục hồi theo nhu cầu được phép, không phát tán toàn bộ payload qua log cảnh báo. Raw reference, error_id và result key thường phù hợp hơn việc sao chép mọi trường vào một kênh vận hành.

Thời hạn lưu raw, revision, metadata quyết định và kết quả có thể khác nhau. Cần bảo đảm nguồn phục hồi còn tồn tại trong suốt thời gian chính sách cho phép sửa, cộng thời gian phát hiện, xử lý và kiểm chứng.

## 9. Backfill có phạm vi và cơ chế công bố

Backfill không chỉ là “chạy lại tất cả record bị muộn”. Nó là một lần tính có tập đầu vào, quy tắc chọn revision, phiên bản logic và scope kết quả xác định.

### 9.1 Chốt manifest đầu vào

Một manifest khái niệm:

```yaml
scope:
  line_id: L1
  window_start: 2026-11-12T10:00:00Z
  window_end: 2026-11-12T10:10:00Z

calculation:
  metric_definition_version: 1
  policy_version: 1
  revision_rule: greatest-valid-revision-within-eligible-set

input:
  fact_snapshot: production-facts-snapshot-17
  receipt_cutoff_exclusive: 2026-11-13T10:10:00Z
  source_frontier_manifest: receipt-frontiers-batch-28

publication:
  target_generation: 2
  previous_generation: 1
  mode: replace-scope-after-validation
```

Các artifact phải trỏ đến dữ liệu hoàn chỉnh, truy cập được và có kiểm chứng. `receipt_cutoff` chỉ xác định record đủ điều kiện; một snapshot chụp lúc 11:10 ngày đầu chưa chứa dữ liệu sẽ nhận vào buổi tối. Vì vậy một lần backfill sớm không thể tự nhận đã chốt toàn bộ hạn 24 giờ.

Nếu g2 được công bố lúc 11:10 với dữ kiện hiện có, quantity 43 là kết quả của manifest lúc đó. Một revision đủ điều kiện đến sau có thể cần g3. Chỉ kết luận hoàn tất hạn tự động khi thời hạn tiếp nhận đã qua và frontier chứng minh mọi record trong phạm vi đủ điều kiện đã được xử lý.

### 9.2 Tính lại từ fact đã chuẩn hóa

Một SQL hữu hạn minh họa cho bản trực tuyến của W:

```sql
WITH eligible AS (
    SELECT
        source_system,
        line_id,
        event_id,
        revision,
        quantity,
        first_received_at
    FROM validated_unique_revisions
    WHERE line_id = 'L1'
      AND event_time >= TIMESTAMP '2026-11-12 10:00:00'
      AND event_time <  TIMESTAMP '2026-11-12 10:10:00'
      AND first_received_at < TIMESTAMP '2026-11-12 10:40:00'
),
ranked AS (
    SELECT *,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, line_id, event_id
            ORDER BY revision DESC
        ) AS rn
    FROM eligible
)
SELECT
    line_id,
    SUM(quantity) AS quantity,
    COUNT(*) AS contributing_events
FROM ranked
WHERE rn = 1
GROUP BY line_id;
```

Giả định của SQL:

- Session và cột thời gian đã thống nhất UTC.
- `validated_unique_revisions` đã loại bản sao cùng nội dung và xử lý xung đột định danh.
- Dữ liệu được đọc từ snapshot và frontier của manifest, không từ bảng đang thay đổi không kiểm soát.
- Quy tắc revision không đổi line_id/event_time như hợp đồng ví dụ.

Một xung đột chưa giải quyết phải làm trạng thái chất lượng phản ánh chưa đầy đủ; không dùng `ROW_NUMBER` chọn ngẫu nhiên giữa hai nội dung cùng revision rồi báo đã chuẩn hóa thành công.

Để tính thế hệ backfill, thay tập cutoff và manifest đúng theo chính sách. Không chỉ đổi timestamp trong query rồi dùng dữ liệu nguồn không chứng minh đầy đủ.

Bản trực tuyến có 4 quan sát đóng góp và tổng 40. Với E5v1, bản backfill có 5 quan sát và tổng 43. Số revision lưu trong fact lớn hơn số quan sát đóng góp vì E2 có hai revision.

### 9.3 Đối soát trước công bố

Các kiểm tra có ý nghĩa:

1. Key cửa sổ, line và phiên bản định nghĩa có đúng scope không?
2. Revision được chọn có đúng cutoff và frontier không?
3. Có event bị chọn nhiều hơn một lần không?
4. Bản sao và revision cũ đã được xử lý đúng không?
5. Có lỗi chất lượng hoặc khoảng thiếu nguồn chưa giải quyết không?
6. Chênh lệch với bản đang phục vụ được giải thích bởi những event/revision nào?
7. Kết quả staging và manifest có bền vững trước khi đổi con trỏ công bố không?

Với ví dụ, chênh lệch g2 so với g1/r3 là +3 do E5v1, không phải do E6 ở cửa sổ sau. Nếu chỉ kiểm tra tổng g2 lớn hơn g1, chưa đủ phát hiện việc gán sai cửa sổ.

Khi tính lại có kết quả 0 hoặc không còn hàng đóng góp, cần hợp đồng cho scope đó: ghi tổng 0, dấu xóa hay trạng thái rỗng. Không để một hàng tổng cũ tồn tại chỉ vì query mới không sinh ra hàng nào để ghi đè.

### 9.4 Công bố và lỗi giữa chừng

Một quy trình phù hợp:

```text
PREPARE:
  chốt manifest và quyền tạo thế hệ mới

COMPUTE:
  ghi kết quả staging có định danh bất biến

VALIDATE:
  đối soát phạm vi, số liệu và chất lượng

PUBLISH:
  đổi phiên bản phục vụ bằng thao tác có kiểm soát

RECORD:
  lưu quan hệ thay thế, lý do và bằng chứng

RETRY:
  nhận diện cùng publication để không công bố trùng
```

Nếu job dừng sau khi staging hoàn tất nhưng trước publish, người dùng vẫn thấy bản cũ. Nếu publish thành công nhưng job chưa ghi “hoàn tất” trong bộ điều phối, retry phải nhận ra publication đã tồn tại.

Không xóa bản cũ trước khi bản mới đã có thể phục vụ. Quay về bản cũ là một quyết định có thể làm người dùng thấy dữ liệu kém đầy đủ hơn; cần lưu lý do và metadata công bố.

## 10. Chọn ngưỡng từ dữ liệu và tác động

### 10.1 Đo độ trễ tiếp nhận khác với độ muộn theo watermark

Một thước đo:

```text
receipt_delay = first_received_at - event_time
```

Nó giúp hiểu thiết bị, mạng và connector, nhưng không bằng quyết định lateness của một toán tử cụ thể. Watermark có thể bị giữ bởi nguồn chậm, hoặc bị ảnh hưởng bởi record có event time rất mới.

Nên đo theo:

- Nguồn, thiết bị, line, tenant và loại sự kiện.
- Khoảng bình thường và khoảng có sự cố.
- Revision đầu và correction.
- Độ trễ từ tiếp nhận đến xử lý, tách khỏi độ trễ từ sự kiện đến tiếp nhận.
- Phần đuôi phân bố, không chỉ trung bình.

Giá trị âm hoặc quá lớn bất thường cần kiểm tra timestamp và đồng hồ nguồn. Không loại mọi ngoại lệ khỏi thống kê rồi dùng kết quả đó để thiết kế ngưỡng “đủ cho mọi dữ liệu”.

### 10.2 Tỷ lệ record tốt không đồng nghĩa tác động nhỏ

Giả sử một tập **1 triệu quan sát mới, không có revision**, có phân bố tiếp nhận:

| Nhóm | Số quan sát |
| --- | --- |
| Chậm không quá 5 phút | 995000 |
| Trên 5 đến 30 phút | 4800 |
| Trên 30 phút | 200 |

Có 99,98% quan sát đến trong 30 phút. Nhưng 200 quan sát cuối có tổng quantity 100000 sản phẩm, trong khi tổng toàn tập là 10000000 sản phẩm. Phần rất muộn chỉ chiếm 0,02% số quan sát nhưng chiếm **1% sản lượng**.

Không thể kết luận “bỏ 0,02% record là không đáng kể” nếu báo cáo cần độ chính xác sản lượng cao hơn.

Với correction, tác động có thể âm. Nên đo cả chênh lệch có dấu và độ lớn tuyệt đối của thay đổi, phân theo scope. Không lấy tỷ lệ net gần 0 do các sai lệch bù nhau để nói không có rủi ro.

### 10.3 Đánh đổi giữa độ nhanh, tài nguyên và mức sửa

Một lựa chọn chính sách cần xem:

- Người dùng cần kết quả đầu sớm đến đâu.
- Bao nhiêu sai lệch chấp nhận được trước khi sửa.
- Bao lâu họ còn chấp nhận thay đổi kết quả.
- Chi phí state, checkpoint, đọc lại và công bố.
- Khả năng của sink và người đọc khi một kết quả có nhiều phiên bản.
- Phạm vi raw/schema/reference còn giữ để phục hồi.

Giữ state lâu hơn có thể giảm số backfill nhưng tăng chi phí và thời gian phục hồi. Một thiết kế giữ state ngắn, fact bền vững và backfill tốt có thể phù hợp hơn một query phải giữ toàn bộ lịch sử.

Không tăng watermark delay chỉ để che số record quá muộn trong dashboard. Cần kiểm tra độ trễ đầu ra, kích thước state và việc chính sách nghiệp vụ có thực sự được đáp ứng.

## 11. Quan sát và vận hành đường xử lý muộn

### 11.1 Các chỉ số cần tách

| Nhóm | Chỉ số hoặc câu hỏi |
| --- | --- |
| Tiếp nhận | Số event/revision mới, bản sao và phạm vi nguồn |
| Chất lượng | Timestamp lỗi, quantity sai, xung đột định danh |
| Chính sách | ONLINE, BACKFILL, EXCEPTION theo phiên bản chính sách |
| Engine | Watermark, state, record quá muộn theo metric có sẵn |
| Áp dụng | Revision đã đóng góp, stale ignored, duplicate accepted |
| Kết quả | Scope có revision mới, mức thay đổi quantity, trạng thái công bố |
| Hàng đợi | Backlog, tuổi mục cũ nhất, thời gian giải quyết và lỗi retry |
| Phục hồi | Frontier raw/fact/result, phạm vi không còn đọc lại được |

Tỷ lệ dữ liệu được tiếp nhận không đồng nghĩa tỷ lệ được áp dụng. Tỷ lệ record thuộc ONLINE không chứng minh engine đã đưa tất cả chúng vào tổng.

Nên có phép đối soát định kỳ giữa tập fact đủ điều kiện và các đóng góp/result manifest. Khi một record đã nhận trước cutoff nhưng bị toán tử bỏ do state, cơ chế này phải tìm ra khoảng thiếu.

### 11.2 Cảnh báo gắn với hành động

Ví dụ:

- Backlog trực tuyến tăng gần cutoff: ưu tiên xử lý, tránh công bố chốt khi còn việc.
- Tăng dữ liệu muộn ở một line: kiểm tra thiết bị, connector và clock.
- Nhiều correction cùng revision khác nội dung: dừng tự chọn và liên hệ chủ nguồn.
- Backfill không theo kịp hạn giữ fact/raw: xử lý trước khi mất nguồn phục hồi.
- Writer thế hệ cũ vẫn cố ghi: kiểm tra fencing và cấu hình triển khai.
- Chênh lệch quantity vượt mức được phép: giữ staging, chưa chuyển phục vụ và điều tra.

Mỗi cảnh báo cần chủ sở hữu và runbook tương ứng. Một metric chỉ đẹp trên dashboard nhưng không có cách xử lý chưa giúp bảo đảm chính sách.

### 11.3 Sự cố watermark bị đẩy sai

Nếu record timestamp tương lai làm watermark tiến quá xa, sửa timestamp hoặc cấu hình sau đó không tự đưa state đã bị dọn trở lại.

Cần:

1. Xác định thời điểm, toán tử và phạm vi bị ảnh hưởng.
2. Giữ bằng chứng timestamp và quyết định đã xảy ra.
3. Chặn record không hợp lệ theo hợp đồng đã xác định.
4. Tính lại từ raw/fact cho phạm vi bị thiếu.
5. Công bố thế hệ sửa và giải thích chênh lệch.
6. Kiểm tra lại giả định về watermark và chất lượng thời gian nguồn.

Không xóa checkpoint rồi đọc tùy ý từ “mới nhất”. Cách đó có thể làm mất thêm phạm vi và phá khả năng đối soát.

### 11.4 Replay sau nhiều ngày

Một record có event time cũ không nhất thiết là lỗi. Nó có thể đến từ một lần replay có chủ đích. Replay cần một mode và manifest rõ để không bị trộn với đường tiếp nhận trực tuyến.

Giữ mốc nhận revision đầu tiên và lịch sử quyết định giúp tái hiện bản cũ. Nếu muốn tính theo chính sách mới, tạo một thế hệ mới có policy_version mới; không ghi lại metadata để khiến record trông như vừa nhận trong hạn cũ.

Tác động bên ngoài như gửi thông báo hoặc ra lệnh thiết bị cần một cơ chế phát hành riêng. Một backfill dữ liệu không tự được phép lặp các hành động đã diễn ra.

## 12. Diễn tập trước khi tin vào chính sách

Một bộ kiểm tra có ý nghĩa cần bao gồm:

| Tình huống | Kết quả cần chứng minh |
| --- | --- |
| E4 sau lần phát chính | Được áp dụng đúng theo hạn nghiệp vụ, dù đường chính có thể đã dọn state |
| E4 giao lại | Tổng không tăng lần nữa |
| E2v2 sửa giá trị | Thay 20 bằng 18, không cộng thêm 18 |
| Revision cũ sau revision mới | Không làm lùi đóng góp |
| Cùng key/revision khác payload | Có xung đột, không chọn ngẫu nhiên |
| Record nhận trước cutoff nhưng xử lý sau | Phân loại ổn định theo lần nhận đầu |
| Record ở đúng cutoff | Đi đúng nhánh theo quy tắc biên |
| Backfill publish rồi writer cũ retry | Kết quả mới không bị ghi đè |
| Dừng sau ghi sink trước xác nhận tiến độ | Retry không nhân đôi |
| Record timestamp tương lai | Không âm thầm gây mất phạm vi dữ liệu bình thường |
| Backfill scope rỗng | Kết quả cũ được xử lý theo hợp đồng zero/delete |
| Revision sau hạn 24 giờ | Có bằng chứng và quy trình ngoại lệ |

Cần điều khiển cả thứ tự record và tiến độ watermark trong môi trường kiểm tra. Đợi một khoảng wall clock không đủ mô phỏng mọi vòng đời event-time state.

Lưu input fixture, timeline watermark, cấu hình, phiên bản query, manifest và kết quả mong đợi. Kiểm tra kỹ thuật trên tập nhỏ xác nhận ngữ nghĩa; đo tải thật xác nhận khả năng giữ state, xử lý hàng đợi và công bố đúng hạn.

Bài học cung cấp thiết kế và dữ liệu thực hành; không khẳng định đã triển khai hoặc chạy một pipeline thật.

## 13. Bài tập

Làm bài trước khi xem phần gợi ý đáp án.

### Bài 1 — Phân biệt các mốc

Một engine đã dọn state của W, nhưng doanh nghiệp vẫn chấp nhận revision nhận trước 10:40.

a. Record nhận lúc 10:35 có tự mất quyền được xét không?

b. Tăng watermark delay có phải cách duy nhất để đáp ứng yêu cầu không?

c. Cần những nguồn hoặc artifact gì để sửa nếu state không còn?

### Bài 2 — Tính chuỗi kết quả

Dùng R1–R8.

a. Tổng sau R1–R3 là bao nhiêu?

b. E4v1 và bản sao của nó làm tổng thay đổi thế nào?

c. Khi E2v2 thay E2v1, tổng trực tuyến là bao nhiêu?

d. Backfill thêm E5v1 cho tổng bao nhiêu?

e. Vì sao E6v1 không được cộng vào W?

### Bài 3 — Cutoff và backlog

Ba revision hợp lệ thuộc W:

- X nhận lần đầu lúc 10:39, xử lý lúc 10:45.
- Y nhận lần đầu đúng 10:40.
- Z nhận lần đầu đúng 10:10 ngày 2026-11-13.

a. Phân loại theo chính sách bài học.

b. Nếu X retry lúc 11:00, có đổi lớp không?

c. Khi đồng hồ qua 10:40 mà X chưa xử lý, có thể tuyên bố bản trực tuyến đã chốt đầy đủ chưa?

### Bài 4 — Sink hiểu sai thông điệp

Engine phát tổng thay thế lần lượt là 35, 42 và 40. Sink cộng mọi thông điệp vào tổng đang có.

a. Kết quả sink nhận là bao nhiêu nếu bắt đầu từ 0?

b. Vì sao sai?

c. Nêu hai hợp đồng đầu ra hợp lệ để tránh nhầm snapshot với delta.

### Bài 5 — Bảo vệ thế hệ backfill

g2/r1 có quantity 43 đã được công bố. Task cũ g1/r9 retry và muốn ghi quantity 40.

a. Chỉ so sánh result_revision có an toàn không?

b. Cần quản lý generation và quyền công bố thế nào?

c. Nếu job chết sau publish nhưng trước khi bộ điều phối ghi hoàn tất, retry phải làm gì?

### Bài 6 — Chọn ngưỡng theo tác động

Tập 1 triệu quan sát ở mục 10.2 có 200 quan sát đến sau 30 phút, đóng góp 100000 trong tổng 10000000 sản phẩm.

a. Tỷ lệ muộn theo số quan sát là bao nhiêu?

b. Tỷ lệ sản lượng thuộc phần đó là bao nhiêu?

c. Vì sao chỉ xem percentile của số record chưa đủ chọn chính sách?

### Bài 7 — Tìm lỗi trong thiết kế

Một nhóm đề xuất:

```text
- Sau watermark, xóa record để tiết kiệm.
- Mọi revision được cộng như một sự kiện mới.
- Khi retry, dùng now() để xác định còn trong hạn không.
- Ghi kết quả theo line_id, không có cửa sổ và phiên bản.
- Backfill ghi trực tiếp cùng bảng với writer online.
- Gắn final khi timer qua cutoff.
```

Chỉ ra các vấn đề và đề xuất một thiết kế có thể đối soát.

## 14. Gợi ý đáp án

### Bài 1

a. Không. Theo hợp đồng của bài, quyền xét dựa trên thời điểm nhận đầu trước cutoff, không dựa hoàn toàn vào state của toán tử ban đầu.

b. Không. Có thể sửa từ fact bền vững, dùng đường tính lại nhanh, correction hoặc backfill phù hợp. Mỗi đường cần đáp ứng thời hạn và cách công bố đã cam kết.

c. Cần raw/fact đủ revision, schema, định danh ổn định, bằng chứng tiếp nhận, scope cửa sổ, policy/transform version và manifest/frontier. Đích phải có cách thay thế hoặc sửa kết quả mà không nhân đôi.

### Bài 2

a. `10 + 20 + 5 = 35`.

b. E4v1 thêm 7 thành 42; bản sao thêm 0.

c. `42 - 20 + 18 = 40`.

d. `40 + 3 = 43`.

e. Event time 10:10 thuộc cửa sổ [10:10,10:20). W kết thúc mở tại 10:10.

### Bài 3

a. X là ONLINE_ELIGIBLE; Y là BACKFILL_ELIGIBLE; Z là MANUAL_EXCEPTION.

b. Không. Giữ bằng chứng first_received_at của revision đó. Thời gian retry không thay mốc nhận đầu.

c. Không. Cần frontier/barrier chứng minh các revision đủ điều kiện đã được xử lý, cùng xác nhận ghi và trạng thái lỗi. Có thể hiển thị đang chốt thay vì đã chốt đầy đủ.

### Bài 4

a. `35 + 42 + 40 = 117`, trong khi tổng trực tuyến đúng là 40.

b. Ba thông điệp là ba snapshot của cùng một kết quả, không phải ba đóng góp độc lập.

c. Có thể dùng snapshot thay thế theo result key và generation/revision, hoặc delta có định danh áp dụng duy nhất và quan hệ rõ với kết quả nền. Cả hai đều cần idempotency và quy tắc xử lý retry/xung đột.

### Bài 5

a. Không. r9 thuộc g1 cũ, không được thắng g2 chỉ vì số revision lớn hơn.

b. Quyền công bố phải quản lý theo scope và generation; công bố thế hệ mới có kiểm soát, fencing writer cũ và giữ artifact lịch sử. Có thể dùng con trỏ phiên bản cùng compare-and-set hoặc giao thức tương đương.

c. Nhận diện publication đã thành công và hoàn tất metadata/audit tương ứng, không tạo một lần công bố hoặc một lần cộng dữ liệu mới.

### Bài 6

a. `200 / 1000000 = 0,02%`.

b. `100000 / 10000000 = 1%`.

c. Các quan sát có đóng góp khác nhau. Cần xem độ lớn ảnh hưởng, loại metric, correction, phân bố theo nguồn và yêu cầu người dùng. Tỷ lệ record nhỏ có thể tạo sai lệch báo cáo đáng kể.

### Bài 7

Các vấn đề chính:

- Xóa dữ liệu sau watermark làm mất bằng chứng và nguồn phục hồi; tách việc bỏ khỏi toán tử với lưu raw/fact.
- Cộng mọi revision làm đếm cả bản cũ và bản sửa; chọn revision hợp lệ mới nhất hoặc áp dụng chênh lệch an toàn.
- Dùng now() làm phân loại thay đổi theo retry; dùng mốc nhận đầu tin cậy và policy version.
- Chỉ key theo line_id làm các cửa sổ ghi đè; dùng grain đầy đủ và metadata phiên bản.
- Hai writer cạnh tranh có thể làm kết quả mới bị lùi; dùng staging, generation và quyền công bố rõ ràng.
- Timer không chứng minh backlog đã xử lý hết; chốt theo cutoff cộng frontier, kiểm tra và xác nhận ghi.

Một thiết kế phù hợp lưu raw, chuẩn hóa revision, phân loại ONLINE/BACKFILL/EXCEPTION, giữ tập đóng góp hoặc tính từ fact, công bố snapshot kết quả có version và đối soát từng scope. Các lỗi chưa xử lý phải xuất hiện trong trạng thái chất lượng và hàng đợi có chủ sở hữu.
