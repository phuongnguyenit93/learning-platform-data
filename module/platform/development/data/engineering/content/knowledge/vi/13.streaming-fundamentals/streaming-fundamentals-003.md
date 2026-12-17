# Phân tích dữ liệu đến muộn, sai thứ tự và lặp lại

Một hệ thống streaming nhận dữ liệu theo thứ tự mà hạ tầng vận chuyển và chương trình xử lý quan sát được. Thứ tự này có thể khác thứ tự sự kiện xảy ra trong nghiệp vụ. Một sự kiện cũng có thể được quan sát nhiều lần do gửi lại, khôi phục sau lỗi hoặc phát lại dữ liệu lịch sử.

Với kỹ sư dữ liệu, vấn đề không chỉ là đưa tất cả bản ghi vào một phép cộng. Cần xác định sự kiện nào được tính, thuộc khoảng thời gian nào, khi nào kết quả được công bố và kết quả đó có được sửa nữa hay không. Các quyết định này ảnh hưởng trực tiếp đến dashboard, bảng dữ liệu trong lakehouse, cảnh báo thời gian thực và kết quả đối soát theo lô.

Bài học trình bày cách nhận diện ba hiện tượng, xây dựng một chính sách xử lý nhất quán và phân tích tác động của chúng lên kết quả. Ví dụ không phụ thuộc một phiên bản công cụ streaming cụ thể.

## 1. Ba hiện tượng cần phân biệt

### 1.1. Sai thứ tự: thứ tự đến khác thứ tự đang xét

Dữ liệu đến sai thứ tự khi thứ tự quan sát không khớp với một thứ tự có ý nghĩa đã được xác định trước. Thứ tự đó có thể là thời gian nghiệp vụ, số thứ tự sự kiện của một nguồn hoặc phiên bản cập nhật của một thực thể.

Ví dụ, hai sự kiện của cùng đơn hàng có phiên bản 17 và 18. Nếu bộ xử lý nhận phiên bản 18 trước phiên bản 17, chúng đến sai thứ tự theo phiên bản. Hai giao dịch có thời gian nghiệp vụ 10:03 rồi 10:01 cũng đến sai thứ tự theo thời gian nghiệp vụ, ngay cả khi cả hai vẫn được phép tham gia phép tổng hợp đang mở.

Cần nói rõ phạm vi của thứ tự:

- Thứ tự trong một partition không đồng nghĩa với thứ tự trên toàn bộ nguồn.
- Thứ tự của một khách hàng không nhất thiết liên quan đến thứ tự của khách hàng khác.
- Thứ tự ghi vào broker không tự bảo đảm thứ tự phát sinh nghiệp vụ nếu bên gửi đã gửi sai thứ tự.
- Thứ tự thời gian không tự giải quyết trường hợp nhiều sự kiện có cùng timestamp; có thể cần số thứ tự nguồn hoặc một quy tắc phụ rõ ràng.

Vì vậy, câu “nguồn bảo đảm thứ tự” chưa đủ để thiết kế xử lý. Phải hỏi: bảo đảm theo khóa nào, tại ranh giới nào và trong tình huống gửi lại hoặc thay đổi partition nào?

### 1.2. Đến muộn: muộn so với một chính sách xử lý

Một sự kiện có độ trễ lớn từ lúc xảy ra đến lúc được xử lý chưa chắc bị xem là quá muộn để cập nhật kết quả. Khái niệm đến muộn trong xử lý cửa sổ cần gắn với tiến độ event time, thời điểm đóng cửa sổ và chính sách chấp nhận sửa kết quả.

Chẳng hạn, cửa sổ `[10:00, 10:05)` đã được công bố và đóng theo chính sách hiện hành. Một sự kiện có thời gian nghiệp vụ 10:02 xuất hiện sau đó thuộc cửa sổ đã đóng. Hệ thống phải chọn xử lý riêng, mở lại theo cơ chế được hỗ trợ, hoặc đối soát bằng một luồng khác.

Trong bài này, “quá muộn cho luồng trực tuyến” có nghĩa chính xác là **sự kiện thuộc một cửa sổ đã đóng theo quy tắc minh họa**. Đây không phải định nghĩa bắt buộc của mọi engine. Một số hệ thống dùng watermark và khoảng cho phép đến muộn theo cách khác; phải ánh xạ chính sách nghiệp vụ sang ngữ nghĩa thực tế của công cụ.

### 1.3. Lặp lại: nhiều lần giao cùng một sự kiện logic

Dữ liệu lặp lại khi nhiều bản ghi được nhận đại diện cho cùng một sự kiện logic. Số lần giao và số sự kiện nghiệp vụ là hai đại lượng khác nhau.

Ví dụ, một sự kiện thanh toán có `event_id = pay-102` được gửi lại vì bên gửi không nhận được xác nhận. Hai lần giao đều có thể hợp lệ ở tầng vận chuyển, nhưng phép tổng hợp doanh thu thường chỉ được tính sự kiện thanh toán đó một lần.

Ngược lại, hai giao dịch có cùng khách hàng, số tiền và timestamp chưa đủ để kết luận là bản sao. Chúng có thể là hai giao dịch thật, đặc biệt khi timestamp có độ chính xác thấp. Khóa khử trùng phải thể hiện danh tính nghiệp vụ hoặc danh tính sự kiện đã được thống nhất.

| Hiện tượng | Câu hỏi cần trả lời | Rủi ro điển hình |
|---|---|---|
| Sai thứ tự | Bản ghi đến có đi ngược thứ tự có ý nghĩa trong phạm vi đang xét không? | Trạng thái mới bị ghi đè bằng trạng thái cũ |
| Đến muộn | Bản ghi còn được phép cập nhật kết quả đích không? | Cửa sổ bị thiếu dữ liệu hoặc kết quả sửa không có kiểm soát |
| Lặp lại | Lần giao này có đại diện cho sự kiện đã được xử lý không? | Tổng, số lượng hoặc tác động bên ngoài bị nhân đôi |

Ba thuộc tính không loại trừ nhau. Một bản sao được gửi lại sau nhiều giờ có thể vừa lặp lại, vừa sai thứ tự theo event time, vừa thuộc cửa sổ đã đóng. Chúng ta vẫn cần nhận diện từng thuộc tính để chọn hành động và ghi nhận chỉ số đúng.

## 2. Những nguyên nhân thường gặp và giới hạn suy luận

Dữ liệu có thể đi qua ứng dụng nguồn, mạng, broker, consumer, phép biến đổi và đích lưu trữ. Mỗi đoạn có thể gây chậm hoặc thay đổi thứ tự quan sát.

| Tình huống | Hiện tượng có thể xuất hiện | Dữ kiện hữu ích để điều tra |
|---|---|---|
| Thiết bị mất kết nối rồi gửi bù | Sự kiện cũ đến sau sự kiện mới | Thời gian thiết bị, thời gian nhận tại nguồn, trạng thái kết nối |
| Consumer dừng rồi đọc lại backlog | Chậm so với thời gian thực | Offset, checkpoint, tuổi bản ghi tại broker, tốc độ đọc |
| Các partition được xử lý với tốc độ khác nhau | Sai thứ tự khi hợp nhất luồng | Partition, offset, khóa phân vùng, tiến độ từng partition |
| Bên gửi thử lại khi chưa rõ kết quả lần gửi trước | Bản sao của cùng sự kiện | Event ID ổn định, mã lần gửi, log xác nhận |
| Bộ xử lý phục hồi từ checkpoint | Đọc lại một đoạn đã quan sát | Checkpoint, offset và cơ chế commit của sink |
| Replay một khoảng lịch sử | Sự kiện cũ và bản sao trên diện rộng | Replay run ID, phạm vi dữ liệu, danh tính sự kiện gốc |
| Đồng hồ nguồn sai hoặc đơn vị timestamp sai | Độ trễ âm, timestamp xa tương lai | Đồng bộ đồng hồ, timezone, đơn vị giây/mili giây |

Không thể kết luận nguyên nhân chỉ từ một khoảng chênh lệch timestamp. Chẳng hạn, chênh lệch giữa event time và thời điểm quan sát có thể gồm thời gian thiết bị giữ dữ liệu, truyền mạng, lưu tại broker và chờ xử lý. Nó không tự động bằng thời gian CPU thực thi của operator.

Trước khi phân tích, cần xác nhận các timestamp dùng chung múi giờ, đúng đơn vị và có ý nghĩa tại cùng ranh giới đã công bố. Không lấy trị tuyệt đối của độ trễ âm để làm dữ liệu trông hợp lý; hãy kiểm tra đồng hồ, trường thời gian và phép chuyển đổi.

## 3. Hợp đồng dữ liệu tối thiểu để phân tích

Một bản ghi thực hành có thể dùng cấu trúc sau:

```json
{
  "source": "checkout",
  "event_id": "e002",
  "entity_id": "order-42",
  "event_type": "payment_captured",
  "event_at": "2026-05-01T10:03:00Z",
  "amount": 50,
  "schema_version": 1
}
```

Khi bản ghi đi vào hệ thống phân tích, có thể bổ sung `delivery_id`, partition, offset, thời điểm tiếp nhận và thời điểm một operator quan sát. Các trường bổ sung này phục vụ truy vết; chúng không nhất thiết thuộc danh tính sự kiện nghiệp vụ.

### 3.1. Khóa sự kiện và khóa lần giao

Trong ví dụ, khóa khử trùng là `(source, event_id)`. Tất cả lần giao của một sự kiện giữ nguyên khóa này. `delivery_id` khác nhau để phân biệt các lần quan sát.

Nếu tạo `event_id` mới sau mỗi lần retry, bên nhận sẽ khó biết hai bản ghi là một sự kiện. Nếu dùng offset làm khóa khử trùng, một sự kiện được ghi lại tại offset mới có thể vượt qua kiểm tra. Offset rất hữu ích cho truy vết và tiến độ đọc, nhưng phạm vi nhận diện của nó không tự đồng nhất với phạm vi sự kiện nghiệp vụ.

Trường `source` cũng có ý nghĩa: hai nguồn độc lập có thể cùng dùng `event_id = 123`. Bỏ namespace nguồn có thể làm hệ thống loại nhầm một sự kiện hợp lệ.

### 3.2. Phân biệt bản sao, cập nhật và xung đột

Có thể gặp ba trường hợp:

1. **Cùng khóa sự kiện, cùng nội dung nghiệp vụ:** thường là bản sao có thể bỏ tác động lặp lại.
2. **Cùng thực thể, khác sự kiện hoặc phiên bản hợp lệ:** có thể là cập nhật thật, không nên xóa chỉ vì trùng `entity_id`.
3. **Cùng khóa sự kiện, khác nội dung nghiệp vụ:** là xung đột danh tính hoặc vi phạm hợp đồng cần xử lý rõ.

Để so sánh nội dung, cần thống nhất phần payload được coi là nghiệp vụ. Hai lần giao có thể khác `delivery_id` hoặc thời điểm quan sát nhưng vẫn là cùng sự kiện. Nếu dùng fingerprint, cần chuẩn hóa trường dữ liệu và xác định cách xử lý schema; không băm toàn bộ envelope rồi mặc định mọi giá trị băm khác nhau đều là sự kiện mới.

Với xung đột cùng khóa nhưng số tiền khác nhau, không nên âm thầm giữ bản đến trước hoặc bản đến sau nếu hợp đồng không cho phép. Có thể đưa vào luồng cách ly và yêu cầu xác định phiên bản có thẩm quyền. Nếu hệ thống cho phép sửa sự kiện, cần mô hình phiên bản hoặc sự kiện điều chỉnh riêng và quy tắc áp dụng tương ứng.

## 4. Bộ dữ liệu thực hành

Xét một operator tổng hợp số tiền theo cửa sổ event time dài năm phút. Các bản ghi dưới đây được quan sát lần lượt từ `r1` đến `r8` trong cùng một luồng minh họa.

Toàn bộ timestamp thuộc **ngày 2026-05-01, múi giờ UTC**. `observed_at` là thời điểm operator này quan sát bản ghi. `amount` dùng cùng một đơn vị số tiền giả định cho bài tập, không gán cho một loại tiền cụ thể. Tất cả bản ghi có `source = checkout`.

| Lần giao | Event ID | `event_at` | `observed_at` | `amount` | Ghi chú |
|---|---|---|---|---:|---|
| r1 | e001 | 10:00:20 | 10:00:25 | 100 | Lần giao đầu |
| r2 | e002 | 10:03:00 | 10:03:05 | 50 | Lần giao đầu |
| r3 | e003 | 10:01:30 | 10:03:20 | 30 | Đến sau e002 dù event time nhỏ hơn |
| r4 | e002 | 10:03:00 | 10:03:30 | 50 | Bản sao có cùng nội dung nghiệp vụ của r2 |
| r5 | e004 | 10:06:20 | 10:06:25 | 20 | Thuộc cửa sổ kế tiếp |
| r6 | e006 | 10:08:10 | 10:08:15 | 60 | Tiếp tục đẩy tiến độ event time |
| r7 | e005 | 10:02:00 | 10:08:30 | 40 | Đến khi cửa sổ đầu đã đóng |
| r8 | e002 | 10:03:00 | 10:08:40 | 50 | Bản sao tiếp theo của r2 |

Hai cửa sổ liên quan là:

- `W0 = [10:00:00, 10:05:00)`.
- `W1 = [10:05:00, 10:10:00)`.

Dấu `[` bao gồm điểm đầu; dấu `)` loại điểm cuối. Một sự kiện lúc đúng 10:05:00 thuộc W1. Cửa sổ được xác định bằng `event_at`, không phải bằng `observed_at`.

### 4.1. Chính sách minh họa

Để có thể tự tính từng bước, bài dùng mô hình đơn giản sau:

1. Kiểm tra schema, danh tính và timestamp hợp lệ trước khi cập nhật trạng thái thời gian.
2. Khử trùng theo `(source, event_id)`; cùng khóa và cùng nội dung chỉ được tạo tác động một lần. Lưu danh tính sự kiện hợp lệ trong 24 giờ tính từ lần quan sát đầu, kể cả khi nó được chuyển sang luồng dữ liệu muộn. Tất cả lần giao trong bảng nằm trong khoảng giữ này.
3. Gọi `M` là event time lớn nhất đã quan sát trong các sự kiện hợp lệ, không lặp. Watermark minh họa là `WM = M - 2 phút`; nó chỉ tiến lên khi `M` tăng.
4. Trước khi nhận một sự kiện mới vào tổng hợp, kiểm tra cửa sổ của nó với watermark hiện tại. Nếu `window_end <= WM`, cửa sổ đã đóng và sự kiện đi sang luồng dữ liệu muộn. Nếu `window_end > WM`, cửa sổ còn mở và có thể nhận sự kiện.
5. Sau khi xử lý sự kiện hợp lệ, cập nhật `M`, tính watermark và đóng những cửa sổ đang mở có `window_end <= WM`.
6. Kết quả cửa sổ đã đóng không được cập nhật trực tiếp bởi luồng này. Dữ liệu muộn được giữ lại để đối soát và công bố bản sửa có kiểm soát.

Đây là quy tắc của bài tập, không phải mã cấu hình dùng chung cho mọi engine. Đặc biệt, bài chọn điều kiện đóng `window_end <= WM` và không có khoảng giữ thêm sau đóng. Khi triển khai, cần kiểm tra chính xác quy tắc biên, thời điểm phát watermark, cách cập nhật kết quả và dọn state của công cụ sử dụng.

Khử trùng được đặt trước phân loại dữ liệu muộn để r8 được ghi nhận là bản sao đã biết. Hệ thống vẫn có thể gắn thêm thuộc tính “thuộc cửa sổ đã đóng” cho bản sao này trong log chẩn đoán. Nếu muốn cộng các nhóm chỉ số thành tổng số lần giao, các nhóm hành động chính phải loại trừ nhau.

### 4.2. Theo dõi watermark và cửa sổ

Ở đầu luồng chưa có watermark. Bảng dưới dùng watermark sau khi xử lý từng lần giao; riêng kiểm tra cửa sổ của sự kiện mới sử dụng watermark trước lần giao đó.

| Lần giao | Xử lý chính | Watermark sau xử lý | Trạng thái tổng W0 |
|---|---|---|---:|
| r1 | Nhận e001 vào W0 | 09:58:20 | 100, đang mở |
| r2 | Nhận e002 vào W0 | 10:01:00 | 150, đang mở |
| r3 | Nhận e003 vào W0 dù sai thứ tự | 10:01:00 | 180, đang mở |
| r4 | Bỏ tác động bản sao e002 | 10:01:00 | 180, đang mở |
| r5 | Nhận e004 vào W1 | 10:04:20 | 180, đang mở |
| r6 | Nhận e006 vào W1, watermark tiến qua cuối W0 | 10:06:10 | 180, đã đóng |
| r7 | Chuyển e005 sang luồng dữ liệu muộn | 10:06:10 | 180, đã đóng |
| r8 | Bỏ tác động bản sao e002 | 10:06:10 | 180, đã đóng |

Điểm cần phân tích:

- **r3 sai thứ tự nhưng vẫn được tính.** Event time của e003 nhỏ hơn e002, nhưng W0 còn mở. Không có lý do loại bỏ e003 chỉ vì nó đến sau một sự kiện mới hơn.
- **r5 chưa đóng W0.** Watermark mới là 10:04:20, còn nhỏ hơn cuối W0 là 10:05:00. Không dùng event time lớn nhất 10:06:20 thay cho watermark để kết luận cửa sổ đã đóng.
- **r6 làm W0 đóng.** Watermark đạt 10:06:10, vượt cuối W0. Kết quả trực tuyến được công bố theo chính sách là 180.
- **r7 là sự kiện duy nhất bị chuyển muộn trong ví dụ.** Trước r7, W0 đã đóng. Số tiền 40 chưa xuất hiện trong kết quả 180.
- **r8 không được cộng thêm.** Nó vẫn là e002 đã biết dù đến khi W0 đóng. Đưa r8 vào đối soát như một sự kiện mới sẽ làm sai kết quả.

Một chi tiết quan trọng: trong chính sách này, `event_at < WM` chưa đủ để kết luận sự kiện phải bị loại khỏi tổng hợp. Nếu sau r5 xuất hiện một sự kiện mới lúc 10:04:00, nó nằm trước watermark 10:04:20 nhưng W0 vẫn mở vì cuối cửa sổ là 10:05:00. Quy tắc tiếp nhận của bài vẫn cho phép tính nó. Phải phân biệt dấu mốc tiến độ event time với điều kiện đóng và chấp nhận dữ liệu của cửa sổ cụ thể.

### 4.3. Tách kết quả trực tuyến khỏi kết quả đối soát

Nếu bỏ qua bản sao và xét đầy đủ các sự kiện hợp lệ trong bộ dữ liệu, W0 có bốn sự kiện:

```text
W0: e001 + e002 + e003 + e005
  = 100  + 50   + 30   + 40
  = 220
```

So sánh ba cách tính W0:

| Cách tính | Tổng W0 | Giải thích |
|---|---:|---|
| Cộng mọi lần giao thuộc W0 | 320 | e002 bị tính ba lần |
| Khử trùng và chỉ giữ kết quả trực tuyến khi đóng | 180 | Chưa tính e005 đến sau đóng |
| Đối soát toàn bộ dữ liệu hợp lệ, khử trùng | 220 | Bốn sự kiện logic khác nhau |

Hai bản sao của e002 tạo phần cộng thừa `50 + 50 = 100` nếu không khử trùng. Sự kiện e005 tạo phần thiếu 40 nếu chỉ giữ kết quả trực tuyến và không sửa sau đối soát.

Trên toàn bộ bảng có tám lần giao, sáu sự kiện logic và tổng sau khử trùng bằng 300. Trong đó W0 là 220 và W1 là 80. Tại cuối chuỗi minh họa, W1 **vẫn đang mở** vì watermark 10:06:10 chưa đạt 10:10:00. Số 80 là tổng đang có cho W1, không phải bằng chứng cửa sổ này đã đầy đủ và được đóng.
## 5. Chọn chính sách dữ liệu muộn theo mục đích sử dụng

Không có một thời hạn chờ phù hợp cho mọi luồng. Chờ lâu hơn thường giữ được nhiều dữ liệu đến chậm hơn, nhưng có thể tăng thời gian công bố kết quả và dung lượng state. Đóng sớm giúp phục vụ nhanh, đồng thời làm tăng nhu cầu điều chỉnh hoặc đối soát.

| Nhu cầu | Cách tiếp cận có thể chọn | Điều phải công bố rõ |
|---|---|---|
| Dashboard giám sát gần thời gian thực | Phát kết quả tạm, cho phép cập nhật khi có dữ liệu bổ sung | Kết quả có thể thay đổi, mốc cập nhật và trạng thái hoàn tất |
| Báo cáo cần số liệu đã đối soát | Lưu dữ liệu gốc, tính lại theo lịch hoặc khi đủ điều kiện | Mốc dữ liệu, phiên bản kết quả, nguồn điều chỉnh |
| Cảnh báo cần phản ứng nhanh | Xử lý sớm và xác định cách xử lý tín hiệu đến sau | Cảnh báo có được rút lại hoặc bổ sung không |
| Phân tích lịch sử | Replay hoặc xử lý theo lô với khử trùng nhất quán | Quy tắc danh tính sự kiện và phạm vi dữ liệu đầy đủ |
| Trạng thái mới nhất của một thực thể | Áp dụng phiên bản hoặc số thứ tự có thẩm quyền | Cách xử lý phiên bản cũ, khoảng trống và xung đột |

Có thể thiết kế hai đường xử lý dùng chung danh tính sự kiện:

```mermaid
flowchart LR
    A[Nguồn sự kiện] --> B[Lưu lần giao gốc]
    B --> C[Kiểm tra và nhận diện sự kiện]
    C --> D[Khử trùng]
    D --> E[Cửa sổ đang mở]
    D --> F[Sự kiện muộn cần đối soát]
    D --> G[Bản sao đã biết]
    E --> H[Kết quả trực tuyến]
    F --> I[Đối soát theo event time]
    B --> I
    I --> J[Kết quả có phiên bản]
```

Sơ đồ diễn tả trách nhiệm, không bắt buộc mỗi hộp là một dịch vụ riêng. Nhánh đối soát có thể đọc toàn bộ dữ liệu gốc trong phạm vi cần tính lại hoặc một tập dữ liệu sự kiện chuẩn đã khử trùng. Nếu nó đọc cả dữ liệu gốc và nhánh muộn, phải khử trùng để không tính cùng sự kiện hai lần.

### 5.1. Sửa bằng giá trị thay thế hay bằng phần chênh lệch?

Với W0, kết quả trực tuyến là 180 và kết quả đối soát là 220. Có hai cách biểu diễn phổ biến:

- Ghi giá trị thay thế 220 cho khóa cửa sổ, kèm phiên bản kết quả mới.
- Phát phần điều chỉnh +40, kèm mã điều chỉnh duy nhất và liên kết tới sự kiện e005 hoặc lần đối soát.

Cách thay thế đòi hỏi sink có quy tắc để bản kết quả cũ không ghi đè bản mới. Cách chênh lệch đòi hỏi phần điều chỉnh không được áp dụng hai lần khi retry. Chỉ gửi thông điệp “cộng thêm 40” mà không có danh tính điều chỉnh sẽ biến một thao tác sửa đúng thành nguồn dữ liệu lặp mới.

Với khóa tổng hợp, cần giữ đủ chiều nghiệp vụ, ví dụ:

```text
(source, metric_name, window_start, window_end, group_key)
```

Kết quả có thể mang thêm `result_version`, `computed_at`, `data_cutoff`, `is_final_for_policy` và nguồn đối soát. Phiên bản phải có quy tắc so sánh nhất quán; thời điểm hoàn thành job đơn thuần chưa đủ nếu hai lần tính lại chạy chồng nhau với phạm vi dữ liệu khác nhau.

Từ “hoàn tất” cần có phạm vi. Hoàn tất theo watermark của luồng không phải cam kết rằng tương lai tuyệt đối không bao giờ xuất hiện dữ liệu bổ sung. Nếu hợp đồng cho phép điều chỉnh sau đó, bên tiêu thụ phải biết cách nhận phiên bản mới.

### 5.2. Không chọn thời hạn chỉ bằng một con số trung bình

Có thể dùng phân phối độ trễ quan sát để cân nhắc thời hạn, nhưng phải biết dữ liệu đang đo gồm những gì. Chỉ đo các bản ghi đã được chấp nhận có thể bỏ mất chính nhóm rất muộn. Một giá trị trung bình cũng che khuất đuôi phân phối.

Nên xem độ trễ theo nguồn, loại sự kiện, partition và giai đoạn tải; đồng thời xem số lượng cùng giá trị nghiệp vụ của dữ liệu bị chuyển muộn. Với bài tập, chỉ một sự kiện e005 bị chuyển muộn nhưng làm W0 thiếu 40 so với tổng 220. Số sự kiện nhỏ không tự đồng nghĩa tác động nhỏ.

Thay đổi từ hai phút sang một thời hạn lớn hơn cần được cân nhắc cùng thời gian công bố, state, khả năng khôi phục và kết quả đối soát. Không chọn tham số dựa riêng vào việc một bộ mẫu nhỏ vừa đủ chứa mọi sự kiện.

## 6. Watermark trong hệ thống có nhiều partition

Mô hình `max(event_at) - 2 phút` của ví dụ chỉ mô tả một luồng đã được xác định rõ. Trong hệ thống phân tán, mỗi partition hoặc nhánh đầu vào có thể có tiến độ riêng. Nhiều engine phối hợp tiến độ theo cách bảo thủ, thường bị giới hạn bởi đầu vào chậm nhất còn được coi là hoạt động; chi tiết phụ thuộc engine và operator.

Vì vậy, lấy event time lớn nhất trên toàn bộ dữ liệu rồi trừ hai phút có thể đóng cửa sổ quá sớm đối với một partition đang chậm. Ngược lại, một partition không có dữ liệu mới có thể làm tiến độ chung dừng lại nếu không có cách nhận diện trạng thái nhàn rỗi.

Ba tình huống cần quan sát riêng:

1. **Đầu vào đang chậm:** vẫn có dữ liệu chưa được xử lý; đánh dấu nhàn rỗi chỉ để watermark tiến lên có thể làm dữ liệu quay lại bị coi là muộn.
2. **Đầu vào thực sự không hoạt động:** có thể cần cơ chế idle theo công cụ, nhưng phải hiểu điều gì xảy ra khi nó phát dữ liệu trở lại.
3. **Timestamp xa tương lai:** một bản ghi lỗi có thể kéo tiến độ quá xa nếu được đưa vào tính watermark trước khi kiểm tra.

Watermark không phải đồng hồ đếm ngược hai phút sau mỗi sự kiện. Trong mô hình của bài, nếu luồng ngừng sau r5 thì `M` không tăng, watermark giữ ở 10:04:20 và W0 chưa đóng. Một engine có thể dùng cơ chế phát watermark định kỳ, tín hiệu kết thúc hoặc chính sách khác, nhưng không thể suy ra cơ chế đó chỉ từ biểu thức minh họa.

Để tránh timestamp lỗi làm hỏng tiến độ, có thể kiểm tra trường bắt buộc, phạm vi hợp lệ theo nguồn và độ lệch tương lai cho phép trước khi đưa dữ liệu vào tính watermark. Ngưỡng cần dựa trên hợp đồng; một sự kiện lịch sử thật không nên bị loại chỉ vì nó khác đồng hồ hiện tại của job replay.

## 7. Khử trùng là quản lý state và tác động

### 7.1. Thời hạn giữ danh tính quyết định phạm vi bảo vệ

Khử trùng phải nhớ những sự kiện đã thấy. Nếu giữ tất cả khóa mãi mãi trong state trực tuyến, dung lượng có thể tăng không giới hạn. Nếu xóa quá sớm, một bản sao đến sau khi hết hạn có thể bị coi là sự kiện mới.

Trong bài, thời hạn là 24 giờ từ lần quan sát đầu. Đó là giả định minh họa, không phải khuyến nghị dùng cho mọi hệ thống. Với e002, lần đầu là 2026-05-01 10:03:05 UTC. Nếu state hết hạn tại 2026-05-02 10:03:05 UTC thì một lần replay đến 10:04:00 cùng ngày hôm sau có thể không còn được nhận diện bởi state đó.

Có thể cần kết hợp:

- State khử trùng hữu hạn cho đường xử lý nhanh.
- Khóa duy nhất hoặc phép ghi có tính lũy đẳng tại đích chuẩn, trong phạm vi lưu trữ yêu cầu.
- Kho dữ liệu gốc đủ lâu để đối soát và tính lại.
- Chính sách riêng cho replay nằm ngoài khoảng bảo vệ trực tuyến.

Cũng cần ghi rõ TTL được tính theo thời gian xử lý, event time hay quy tắc dọn state riêng. Nếu TTL được làm mới sau mỗi bản sao thì phạm vi giữ sẽ khác TTL cố định từ lần quan sát đầu. Chuyển từ một cách sang cách khác có thể thay đổi cả chi phí state lẫn hành vi xử lý.

### 7.2. Đặt khử trùng trước phép tổng hợp cần tránh cộng lặp

Nếu tính tổng trước rồi mới khử trùng các hàng kết quả, số tiền lặp đã đi vào state tổng hợp. Xóa bản sao ở lớp hiển thị không tự sửa phép cộng trước đó.

Với các phép tổng hợp kiểu cộng dồn, nên nhận diện sự kiện trước khi tạo tác động. Tuy nhiên, việc ghi “đã xử lý” và việc ghi kết quả cần có quan hệ khôi phục đúng. Nếu lưu dấu đã xử lý thành công nhưng kết quả chưa được ghi rồi tiến trình chết, lần đọc lại có thể bị bỏ qua và làm mất tác động. Nếu ghi kết quả trước nhưng chưa lưu dấu, khôi phục có thể gây tác động lặp.

Mã giả dưới đây chỉ mô tả quyết định nghiệp vụ; nó chưa cung cấp cơ chế giao dịch, checkpoint hay khôi phục:

```text
on_record(record):
    validate_schema_identity_and_time(record)

    key = (record.source, record.event_id)
    existing = seen.lookup_unexpired(key)

    if existing exists:
        if same_business_payload(existing, record):
            record_duplicate_delivery(record)
        else:
            quarantine_identity_conflict(record)
        return

    window = event_time_window(record.event_at)
    seen.remember(key, business_payload(record), first_observed_at)

    if window.end <= current_watermark:
        route_unique_late_event(record)
    else:
        add_event_once_to_window(window, record)

    update_event_time_progress(record.event_at)
    close_eligible_windows()
```

`seen.remember`, thay đổi aggregate và gửi nhánh muộn không nên được hiểu là các lệnh ghi độc lập đã an toàn khi gặp lỗi. Thiết kế chạy thật cần phục hồi state và đầu ra nhất quán, hoặc dùng sink lũy đẳng cùng cơ chế điều phối phù hợp. Bản thân nhánh muộn cũng cần chống tác động lặp nếu thông điệp bị gửi lại.

### 7.3. Tính lũy đẳng của sink phải đúng với phép ghi

Một thao tác có tính lũy đẳng khi thực hiện lại với cùng định danh thao tác không tạo tác động thêm ngoài kết quả đã định. Ví dụ, ghi sự kiện vào bảng có khóa `(source, event_id)` và xử lý trùng phù hợp có thể ngăn tạo hai hàng cho cùng sự kiện.

Điều đó không tự bảo vệ một bảng tổng dùng câu lệnh `total = total + amount`. Nếu cùng câu lệnh được thực hiện hai lần, tổng vẫn tăng hai lần. Cần giao dịch gắn việc nhận diện sự kiện với cập nhật tổng, ghi giá trị tổng có phiên bản, hoặc một thiết kế khác bảo đảm hiệu quả tương đương.

Tương tự, ghi đè cùng khóa cửa sổ chưa đủ nếu một kết quả cũ đến sau có thể thay thế kết quả đã đối soát mới hơn. Khóa, phiên bản và điều kiện cập nhật phải cùng thể hiện quy tắc mong muốn.

Các nhãn bảo đảm giao nhận như “ít nhất một lần” hay “đúng một lần” cần được hiểu trong phạm vi thành phần được bảo vệ. Bảo đảm bên trong engine không tự mở rộng sang mọi lệnh HTTP, email, cơ sở dữ liệu hoặc tác động ngoài giao dịch của nó. Cần theo dõi đường đi từ nguồn, state đến sink để xác định nơi còn có thể tạo tác động lặp hoặc mất tác động.

## 8. Sai thứ tự trong cập nhật trạng thái khác với tổng giao dịch

Giả sử một đơn hàng phát các sự kiện:

| Phiên bản | Trạng thái | Thứ tự đến |
|---:|---|---:|
| 18 | Đã thanh toán | 1 |
| 17 | Chờ thanh toán | 2 |

Nếu sink dùng quy tắc “bản đến sau thắng”, nó có thể đưa đơn hàng từ đã thanh toán về chờ thanh toán. Với mô hình phiên bản tăng dần theo đơn hàng, phép cập nhật trạng thái hiện tại cần so sánh phiên bản có thẩm quyền trước khi ghi.

```text
incoming.version > stored.version  -> cập nhật trạng thái
incoming.version = stored.version  -> kiểm tra bản sao hoặc xung đột
incoming.version < stored.version  -> giữ trạng thái hiện tại, lưu dấu xử lý phù hợp
```

Quy tắc này có điều kiện: phiên bản phải thực sự so sánh được trong cùng phạm vi thực thể. Nếu hai hệ thống nguồn tự tăng phiên bản độc lập, không thể mặc định phiên bản lớn hơn luôn mới hơn về nghiệp vụ.

Cũng không được dùng quy tắc trên để loại mọi giao dịch có timestamp cũ. Một giao dịch thanh toán khác đến trễ vẫn có thể là sự kiện cần cộng vào báo cáo lịch sử. Cần phân biệt **xây dựng trạng thái hiện tại** và **ghi nhận tập sự kiện nghiệp vụ**.

Nếu quá trình chuyển trạng thái bắt buộc áp dụng lần lượt và không được bỏ qua bước, chỉ giữ phiên bản lớn nhất có thể chưa đủ. Khi đó cần nhận diện khoảng trống số thứ tự, giữ đệm có giới hạn, yêu cầu bổ sung hoặc xây dựng lại trạng thái từ nguồn có thẩm quyền. Không giữ đệm vô thời hạn mà không có timeout và đường xử lý ngoại lệ.

## 9. Dùng SQL để đối soát bộ dữ liệu

Giả sử bảng `raw_deliveries` chứa đúng tám lần giao của ví dụ, với các cột `source`, `event_id`, `delivery_id`, `event_at`, `observed_at`, `amount`. Các timestamp được lưu theo kiểu có múi giờ và có giá trị UTC như đã nêu.

Trước truy vấn dưới đây, đã kiểm tra rằng các hàng cùng khóa sự kiện có cùng nội dung nghiệp vụ. Trong dữ liệu thật, phải tách xung đột trước khi áp dụng quy tắc giữ một hàng; không dùng `ROW_NUMBER()` để âm thầm che giấu xung đột.

```sql
WITH ranked AS (
    SELECT
        source,
        event_id,
        delivery_id,
        event_at,
        observed_at,
        amount,
        ROW_NUMBER() OVER (
            PARTITION BY source, event_id
            ORDER BY observed_at, delivery_id
        ) AS delivery_rank
    FROM raw_deliveries
    WHERE source = 'checkout'
), unique_events AS (
    SELECT source, event_id, event_at, amount
    FROM ranked
    WHERE delivery_rank = 1
)
SELECT
    COUNT(*) AS unique_event_count,
    COALESCE(SUM(amount), 0) AS reconciled_amount
FROM unique_events
WHERE event_at >= TIMESTAMP WITH TIME ZONE '2026-05-01 10:00:00+00:00'
  AND event_at <  TIMESTAMP WITH TIME ZONE '2026-05-01 10:05:00+00:00';
```

Kết quả mong đợi theo dữ kiện là `unique_event_count = 4` và `reconciled_amount = 220`. Cú pháp kiểu timestamp cần được điều chỉnh nếu hệ quản trị đích dùng dạng khác. Không thay hai điều kiện biên bằng phép lọc bao gồm cả 10:05:00, vì như vậy sẽ phá quy ước cửa sổ nửa mở.

Truy vấn này tính lại từ tập dữ liệu đang có. Nó không mô phỏng watermark theo thứ tự đến và không chứng minh rằng nguồn dữ liệu đã đầy đủ ngoài phạm vi bài tập. Việc bảng hiện tại cho ra một tổng không đồng nghĩa sẽ không còn sự kiện muộn đến trong tương lai.

Trong ví dụ, `ORDER BY observed_at, delivery_id` giúp chọn một lần giao xác định. Nó không phải quy tắc chọn phiên bản nghiệp vụ mới nhất. Nếu dữ liệu là các lần cập nhật hợp lệ với nội dung khác nhau, cần một mô hình khác thay vì coi mọi hàng cùng event ID là bản sao.
## 10. Quan sát vận hành và chất lượng dữ liệu

Một pipeline không nên chỉ có biểu đồ “số hàng xử lý mỗi giây”. Có thể xử lý rất nhanh nhưng liên tục bỏ dữ liệu muộn, hoặc ghi đúng số hàng nhưng cộng sai vì bản sao.

Các nhóm thông tin hữu ích gồm:

| Nhóm | Ví dụ chỉ số hoặc dữ liệu truy vết | Câu hỏi giải quyết |
|---|---|---|
| Lần giao | Số lần nhận, số bản sao, lần gửi lại | Có bao nhiêu lưu lượng không tạo sự kiện mới? |
| Sự kiện logic | Số khóa mới hợp lệ, số xung đột danh tính | Danh tính dữ liệu có ổn định không? |
| Tiến độ | Watermark, tuổi dữ liệu đầu vào, backlog theo partition | Luồng chậm vì nguồn hay xử lý? |
| Dữ liệu muộn | Số sự kiện muộn duy nhất, tổng giá trị liên quan | Kết quả trực tuyến thiếu bao nhiêu dữ liệu đã biết? |
| State | Số khóa dedup, dung lượng, thời gian giữ, cửa sổ mở | Thời hạn có phù hợp chi phí và phạm vi bảo vệ không? |
| Kết quả | Chênh lệch trực tuyến–đối soát, số lần sửa, phiên bản | Người dùng đang xem số liệu ở mức hoàn tất nào? |
| Thời gian | Phân phối độ trễ, timestamp thiếu hoặc bất thường | Dữ liệu chậm thật hay đồng hồ/trường thời gian bị lỗi? |

Với chính sách phân loại hành động chính của bài, tám lần giao được chia thành:

```text
5 sự kiện được nhận vào tổng hợp trực tuyến
1 sự kiện duy nhất chuyển sang nhánh muộn
2 lần giao bản sao bị bỏ tác động
-------------------------------------------
8 lần giao, không có hàng không hợp lệ hoặc xung đột
```

Tỷ lệ lần giao bản sao là `2/8 = 25%`. Tỷ lệ sự kiện muộn trên số sự kiện logic hợp lệ là `1/6`, xấp xỉ 16,67%. Hai tỷ lệ dùng mẫu số khác nhau; cần đưa định nghĩa vào tài liệu chỉ số. Nếu một dashboard đếm thuộc tính chồng lấp, chẳng hạn r8 vừa là bản sao vừa thuộc cửa sổ đã đóng, không cộng các bộ đếm thuộc tính đó rồi so với tổng số lần giao.

Với dữ liệu nhạy cảm về kích thước hoặc riêng tư, log vận hành có thể lưu tham chiếu đến bản ghi gốc, danh tính sự kiện và lý do xử lý thay vì sao chép toàn bộ payload ở mọi nơi. Cần giữ đủ bằng chứng để lần từ kết quả sai về sự kiện và lần giao gây ra nó.

### 10.1. Đối soát như một phần của DataOps

Một quy trình thực tế có thể điều phối việc tính lại các khoảng thời gian cần đối soát, kiểm tra tính duy nhất, so sánh tổng và công bố phiên bản đã sửa. Mô hình SQL trong kho dữ liệu hoặc lakehouse có thể đảm nhận phần khử trùng và tổng hợp theo lô, trong khi đường streaming phục vụ độ trễ thấp.

Các kiểm tra dữ liệu hữu ích gồm khóa sự kiện sau chuẩn hóa là duy nhất, các cửa sổ không chồng lấn theo định nghĩa, timestamp hợp lệ và kết quả công bố có khóa cùng phiên bản nhất quán. Với chênh lệch giữa trực tuyến và đối soát, cần lưu sự kiện bổ sung và lý do; chỉ cảnh báo “khác tổng” không giải thích được sai số.

Không nên đặt điều kiện “trực tuyến luôn bằng đối soát” nếu hợp đồng vốn cho phép dữ liệu muộn. Điều kiện phù hợp hơn có thể là chênh lệch được giải thích đầy đủ và phiên bản đã đối soát khớp tập sự kiện hợp lệ trong phạm vi dữ liệu đã xác định.

### 10.2. Replay cần giữ danh tính và có phạm vi riêng

Khi phát lại dữ liệu, giữ event ID gốc để không biến cùng sự kiện thành một sự kiện mới. Thêm `replay_run_id` vào metadata vận hành, không đưa nó vào khóa sự kiện chỉ để tất cả bản ghi replay vượt qua khử trùng.

Đồng thời, không mặc định rằng đưa toàn bộ lịch sử vào luồng đang chạy sẽ cho kết quả mong muốn. Watermark hiện tại có thể khiến lịch sử bị chuyển muộn, trong khi TTL khử trùng có thể đã hết. Đường replay nên có tiến độ, state và kế hoạch ghi đích được xác định rõ; có thể dùng một job riêng để tính lại phạm vi cần sửa.

Nếu ghi thay thế một partition hoặc hợp nhất kết quả vào lakehouse, cần xác định dữ liệu đầu vào của lần tính, khóa đích và cách xử lý khi job bị chạy lại. Chỉ hoàn thành job không đủ để bảo đảm người dùng không nhìn thấy kết quả dở dang hoặc bản cũ ghi đè bản mới; việc công bố phải phù hợp khả năng giao dịch và cơ chế cập nhật của nền tảng đích.

## 11. Bài tập tự thực hành

Hãy sử dụng bộ dữ liệu và chính sách ở mục 4. Không cộng các bản sao như sự kiện mới. Các câu bổ sung là tình huống độc lập, không làm thay đổi đáp án của bảng gốc.

### Bài 1: Phân loại và giải thích

Với r3, r7 và r8, hãy xác định hành động chính của pipeline. Giải thích vì sao không thể dùng chung quy tắc “timestamp nhỏ hơn sự kiện trước thì bỏ”.

### Bài 2: Tính ba kết quả cho W0

Tính tổng nếu cộng mọi lần giao, tổng trực tuyến khi đóng và tổng sau khử trùng đầy đủ. Nêu số tiền cộng thừa do bản sao và số tiền cần bổ sung sau đối soát.

### Bài 3: Một sự kiện nằm trước watermark

Giả sử ngay sau r5 và trước r6 có thêm một sự kiện mới, danh tính chưa từng thấy, `event_at = 10:04:00`, `amount = 10`. Theo chính sách bài tập, nó có bị chuyển muộn không? Chỉ giải thích quyết định tại thời điểm đó, không tính lại toàn bộ bảng.

### Bài 4: Hết hạn khử trùng

State của e002 hết hạn sau 24 giờ từ lần quan sát đầu, không gia hạn khi gặp bản sao. Một lần giao lại đến lúc 2026-05-02 10:04:00 UTC. State đó có đủ để kết luận đây là bản sao không? Nêu một biện pháp bảo vệ kết quả lịch sử khi chạy replay.

### Bài 5: Đọc độ trễ đúng phạm vi

Tính chênh lệch từ event time tới thời điểm operator quan sát cho e003 tại r3 và e005 tại r7. Hai con số này có chứng minh consumer là nguyên nhân gây chậm không?

### Bài 6: Trạng thái đơn hàng sai thứ tự

Một thực thể có phiên bản 18 đã được ghi thành công. Sau đó đến phiên bản 17, rồi lại phiên bản 18 có payload giống hệt lần trước. Nêu cách xử lý nếu hợp đồng quy định phiên bản tăng dần trên chính thực thể đó. Nếu lần phiên bản 18 thứ hai có payload khác, cần làm gì?

### Bài 7: Thiết kế ghi phần điều chỉnh

Luồng đối soát phát phần điều chỉnh +40 cho W0. Do lỗi mạng, cùng phần điều chỉnh được giao hai lần. Hãy chỉ ra điều kiện để tổng đích dừng ở 220 thay vì tăng thành 260.

## 12. Tự đối chiếu

**Bài 1.** r3 được nhận vào W0 vì cửa sổ còn mở; đây là dữ liệu sai thứ tự theo event time. r7 là một sự kiện mới hợp lệ nhưng thuộc W0 đã đóng nên đi sang nhánh muộn. r8 là bản sao e002 đã biết và không tạo tác động mới. Loại mọi timestamp cũ hơn sẽ làm mất cả những sự kiện hợp lệ như e003.

**Bài 2.** Ba tổng lần lượt là 320, 180 và 220. Hai bản sao e002 gây cộng thừa 100 nếu tính mọi lần giao. e005 làm cần bổ sung 40 so với kết quả trực tuyến khi đóng.

**Bài 3.** Sự kiện được nhận. Sau r5, watermark là 10:04:20 nhưng cuối W0 là 10:05:00, nên cửa sổ chưa đóng. Việc event time của bản ghi nhỏ hơn watermark không thay thế được điều kiện `window_end <= WM` mà bài đã chọn.

**Bài 4.** Không đủ, vì lần giao lại nằm ngoài thời hạn state của e002. Có thể dùng tập sự kiện chuẩn với khóa duy nhất và phép ghi lũy đẳng, hoặc tính lại phạm vi lịch sử trong một job khử trùng đầy đủ rồi công bố kết quả có phiên bản. Cần giữ nguyên danh tính sự kiện gốc.

**Bài 5.** e003 có chênh lệch 1 phút 50 giây, tức 110 giây. e005 có chênh lệch 6 phút 30 giây, tức 390 giây. Chúng là độ trễ đến ranh giới operator đã định, không đủ để quy nguyên nhân cho consumer; cần thêm timestamp và chỉ số ở các đoạn đường đi khác.

**Bài 6.** Không cho phiên bản 17 ghi đè trạng thái phiên bản 18. Lần phiên bản 18 có cùng nội dung là một lần lặp không làm đổi trạng thái. Cùng phiên bản nhưng nội dung khác phải được coi là xung đột theo hợp đồng và đi qua quy trình phân giải, thay vì âm thầm lấy bản đến sau.

**Bài 7.** Phần điều chỉnh cần định danh ổn định và cơ chế áp dụng một lần về mặt tác động, chẳng hạn giao dịch gắn việc ghi nhận mã điều chỉnh với cập nhật tổng. Một lựa chọn khác là ghi giá trị thay thế 220 với phiên bản kết quả được kiểm soát. Retry cùng phần điều chỉnh không được tạo thêm phép cộng +40.

## 13. Những quyết định cần ghi lại khi thiết kế pipeline

Trước khi vận hành, người thiết kế phải trả lời được các câu hỏi cụ thể: thế nào là một sự kiện, khóa nhận diện có ổn định qua retry và replay không, thứ tự cần bảo vệ nằm trong phạm vi nào, cửa sổ dựa trên timestamp nào và điều kiện nào làm kết quả ngừng nhận cập nhật trực tiếp.

Tiếp đó cần xác định thời hạn giữ state, cách xử lý dữ liệu muộn và xung đột, cơ chế sửa kết quả, cũng như mối liên hệ giữa checkpoint với sink. Các quyết định này nên được kiểm chứng bằng những tình huống như bản sao, đổi thứ tự, phục hồi sau lỗi, replay ngoài TTL và timestamp bất thường trong môi trường phát triển.

Trong bộ dữ liệu của bài, nhận diện đúng sự kiện giúp loại hai lần giao thừa; chấp nhận sai thứ tự có kiểm soát giữ được e003; đối soát sau đóng bổ sung được e005. Ba trách nhiệm bổ sung cho nhau để kết quả nhanh có giới hạn rõ ràng và kết quả lịch sử có thể truy vết tới tập sự kiện đã tạo ra nó.