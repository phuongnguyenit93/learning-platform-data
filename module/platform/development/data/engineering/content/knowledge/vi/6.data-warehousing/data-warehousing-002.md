# Phân biệt fact giao dịch, periodic snapshot và accumulating snapshot

Một kho dữ liệu có thể cần trả lời cả ba câu hỏi: hôm nay có bao nhiêu đơn được tạo, tại mốc chụp còn bao nhiêu đơn đang chờ và mỗi đơn mất bao lâu để hoàn tất. Các câu hỏi dùng cùng quy trình nghiệp vụ nhưng nhìn dữ liệu theo những grain khác nhau.

**Fact giao dịch ghi nhận những sự kiện hoặc giao dịch tại mức chi tiết đã chọn. Periodic snapshot ghi trạng thái hoặc phép đo tại các mốc định kỳ. Accumulating snapshot gom các mốc của một phiên xử lý vào một dòng được cập nhật theo tiến trình.** Chọn đúng loại fact giúp truy vấn dễ hiểu, kiểm tra được và tránh cộng số liệu sai ý nghĩa.

Trong chương kho dữ liệu của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Chọn grain phù hợp cho ba loại fact.
- Phân biệt số phát sinh trong kỳ, trạng thái tại mốc và tiến trình tích lũy.
- Xác định quy tắc ghi mới, cập nhật và điều chỉnh lịch sử.
- Hiểu tính cộng được của các phép đo theo chiều thời gian.
- Kết hợp ba loại fact mà không tạo phép nối nhân số liệu.
- Xác định kiểm tra, lịch sử và yêu cầu vận hành bằng dbt, Spark cùng DataOps.

## 1. Bắt đầu từ grain và câu hỏi

| Loại fact | Grain điển hình | Câu hỏi điển hình |
| --- | --- | --- |
| Transaction fact, hay fact giao dịch | Một sự kiện hoặc giao dịch chi tiết được định danh | Có bao nhiêu sự kiện thanh toán xảy ra trong kỳ? |
| Periodic snapshot | Một đối tượng hoặc nhóm tại một mốc định kỳ | Tại mốc chụp ngày đó, còn bao nhiêu đơn đang xử lý? |
| Accumulating snapshot | Một phiên hoặc hồ sơ của quy trình | Hồ sơ đi qua những mốc nào và mất bao lâu? |

Từ “giao dịch” ở đây không chỉ nói đến giao dịch tiền. Một lần xuất kho, một sự kiện tạo đơn hoặc một lần chuyển trạng thái có thể là grain của transaction fact khi được mô hình hóa đúng.

Tên bảng có chữ `fact` hoặc `snapshot` không đủ để xác định loại. Cần xem một dòng đại diện cho gì, khi nào xuất hiện và khi nào bị thay đổi.

### 1.1. Ví dụ cùng một quy trình

Với quy trình tạo-thanh toán-gửi-giao đơn:

- Transaction fact có thể ghi từng sự kiện được chuẩn hóa.
- Periodic snapshot có thể ghi số đơn ở từng trạng thái tại mốc chụp hằng ngày.
- Accumulating snapshot có thể giữ một dòng mỗi hồ sơ đơn, gồm thời điểm tạo, thanh toán, gửi và giao.

Không bắt buộc phải triển khai đủ cả ba nếu sản phẩm không cần. Khi có nhiều cách nhìn, chúng nên dùng chung định danh, định nghĩa trạng thái và quy tắc thời gian phù hợp.

## 2. Fact giao dịch: ghi nhận điều đã xảy ra

Một transaction fact lưu dữ liệu ở grain sự kiện hoặc giao dịch được chọn. Ví dụ:

- Một dòng mỗi dòng hàng bán.
- Một dòng mỗi khoản thanh toán được định danh.
- Một dòng mỗi sự kiện vận chuyển.
- Một dòng mỗi biến động tồn kho.

Không nên trộn tùy tiện các grain này vào một bảng. Nếu bảng ghi sự kiện trạng thái, một dòng là sự kiện, không tự là một đơn hay một khoản thanh toán.

### 2.1. Cấu trúc thường gặp

| Trường | Vai trò |
| --- | --- |
| Khóa sự kiện hoặc giao dịch | Nhận diện và xử lý lần gửi lại |
| Khóa thực thể liên quan | Đơn, sản phẩm, khách, cửa hàng theo mô hình |
| Thời điểm sự kiện và khóa ngày | Xác định kỳ cần phân tích |
| Loại sự kiện | Khi bảng có một họ sự kiện cùng grain |
| Các phép đo | Số lượng, giá trị, trọng số hoặc cờ đếm theo hợp đồng |
| Metadata nguồn cần thiết | Truy vết, phiên bản và điều chỉnh |

Một bảng sự kiện có thể dùng `event_count = 1` để đếm sự kiện. Khi một đơn tạo ra bốn sự kiện, tổng `event_count` là bốn, không phải số đơn duy nhất.

### 2.2. Quy tắc cập nhật

Dữ liệu sự kiện thường được ghi thêm khi có sự kiện mới. Tuy nhiên, “transaction fact luôn chỉ append” không phải một quy tắc tuyệt đối. Có thể có sửa dữ liệu nguồn, điều chỉnh hoặc cơ chế cập nhật theo định danh sự kiện tùy hợp đồng.

Cần xác định:

- Lần gửi lại được nhận biết bằng khóa nào?
- Sự kiện sửa là thay bản cũ hay tạo bản điều chỉnh riêng?
- Có giữ lịch sử bản đã công bố không?
- Ngày sự kiện hay ngày tiếp nhận quyết định phân vùng và báo cáo?

Không nên ghi cả tổng tiền đơn trên mọi sự kiện rồi cộng tất cả. Cùng một giá trị có thể bị lặp theo số lần chuyển trạng thái. Phép đo phải gắn với grain và loại sự kiện được phép tính.

## 3. Periodic snapshot: đo tại những mốc định kỳ

Periodic snapshot lưu trạng thái hoặc các phép đo ở nhịp đã xác định, chẳng hạn mỗi giờ, mỗi ngày hoặc mỗi tháng. Grain có thể là:

- Một tài khoản-mốc chụp.
- Một sản phẩm-kho-ngày.
- Một cửa hàng-mốc chụp với số đơn đang chờ.

Snapshot có thể có grain tổng hợp hơn so với transaction fact. Quan trọng là mốc chụp cùng tập đối tượng được bao phủ phải rõ.

### 3.1. Phạm vi cần được xác định

Nếu bảng cam kết một dòng cho mọi sản phẩm-kho thuộc phạm vi mỗi ngày, cần tạo dòng kể cả khi không có biến động, theo quy tắc số dư và bao phủ. Không có dòng không tự nghĩa là số dư bằng 0.

Ngược lại, một sản phẩm chỉ công bố những đối tượng đang hoạt động có thể có grain và phạm vi khác. Cần ghi rõ điều kiện tham gia và ý nghĩa của việc không hiện diện.

### 3.2. Trạng thái tại mốc khác lượng phát sinh trong kỳ

Tồn kho cuối kỳ, số đơn đang chờ và số tài khoản đang hoạt động mô tả một trạng thái. Số hàng nhập trong ngày, số đơn tạo mới và số tài khoản mở mới là lượng phát sinh trong kỳ.

Một periodic snapshot có thể chứa cả loại trạng thái và số phát sinh nếu hợp đồng định nghĩa rõ. Không nên suy ra mọi phép đo trong bảng snapshot đều có cùng tính cộng được.

### 3.3. Snapshot cũng có thể bị điều chỉnh

Một thay đổi đến muộn có thể cho biết trạng thái tại mốc chụp trước đây khác với điều hệ thống đã biết. Nhóm phải chọn:

- Điều chỉnh snapshot lịch sử theo thông tin hiện biết.
- Giữ nguyên bản công bố cũ và tạo một phiên bản điều chỉnh.
- Giữ các cách nhìn riêng khi nhu cầu cần cả hai.

Chọn “chạy snapshot hằng ngày” chưa quyết định vấn đề này. Muốn tái tạo một mốc quá khứ còn cần dữ liệu lịch sử đủ dùng, không chỉ trạng thái hiện tại của nguồn.

## 4. Accumulating snapshot: theo dõi các mốc của một quy trình

Accumulating snapshot thường có một dòng cho mỗi phiên hoặc hồ sơ của một quy trình có những mốc nhận diện được. Dòng có thể được tạo khi quy trình bắt đầu và cập nhật khi đạt các mốc tiếp theo.

Ví dụ:

```text
Một dòng mỗi hồ sơ xử lý đơn
    created_at
    paid_at
    shipped_at
    delivered_at
    cancelled_at
    process_status
```

Các khóa ngày đóng vai trò khác nhau có thể đi cùng timestamp: ngày tạo, ngày thanh toán, ngày gửi và ngày giao. Cần phân biệt rõ khi người dùng phân tích theo từng vai trò.

### 4.1. Grain là phiên quy trình, không nhất thiết là đơn

Một đơn có thể tách thành nhiều lần giao. Nếu mỗi lần giao có thời gian khác nhau, một dòng mỗi đơn với một cột `shipped_at` không giữ được toàn bộ chi tiết.

Cần xác định sản phẩm muốn:

- Mốc gửi đầu tiên của đơn.
- Mốc gửi đủ đơn.
- Một hồ sơ riêng cho mỗi lần giao.
- Kết hợp một accumulating snapshot ở mức đơn với transaction fact chi tiết.

Tương tự, một yêu cầu mở lại nhiều lần có thể cần grain gồm chu kỳ xử lý. Không nên tự chọn thời điểm đầu hoặc cuối bằng `MIN` hay `MAX` mà chưa có định nghĩa.

### 4.2. Phù hợp với quy trình có mốc rõ

Cách tổ chức này hữu ích khi có thể đặt tên những mốc chính và dùng chúng để phân tích thời gian xử lý hoặc điểm đang chờ. Quy trình có vòng lặp và nhiều nhánh vẫn có thể được tóm tắt, nhưng cần chọn mốc cùng grain đủ rõ.

Nếu phải tạo hàng loạt cột `step_1`, `step_2`, `step_3` không có ý nghĩa ổn định, một lịch sử sự kiện hoặc mô hình chu kỳ riêng có thể phù hợp hơn.

### 4.3. Không tự giữ mọi trạng thái trong quá khứ

Một dòng được cập nhật từ `PAID` sang `SHIPPED` thường không còn nói trực tiếp trước đó nó được công bố như thế nào. Các cột mốc giúp tái dựng một phần diễn tiến nếu quy trình đơn giản, nhưng không nhất thiết giữ mọi lần đổi trạng thái, sửa mốc hoặc mở lại.

Nếu cần biết tập hồ sơ đang chờ tại nhiều mốc trước đây hoặc điều hệ thống đã biết khi đó, phải có lịch sử, snapshot định kỳ hoặc cơ chế phiên bản đáp ứng yêu cầu.

## 5. Một bộ dữ liệu xuyên suốt

Ví dụ sau là giả định học tập. Tất cả hồ sơ thuộc cửa hàng S01 và mỗi hồ sơ tương ứng một đơn với tối đa một lần thanh toán, gửi và giao trong phạm vi ví dụ. Không có giao một phần hoặc mở lại. Thời gian đều theo UTC.

| Hồ sơ | Tạo | Thanh toán | Gửi | Giao | Hủy |
| --- | --- | --- | --- | --- | --- |
| O01 | 01/11/2026 09:00 | 01/11 09:05 | 02/11 11:00 | 03/11 15:00 | Chưa có |
| O02 | 01/11/2026 10:00 | 01/11 10:10 | 03/11 14:00 | Chưa có | Chưa có |
| O03 | 02/11/2026 08:00 | Chưa có | Chưa có | Chưa có | 02/11 09:00 |
| O04 | 03/11/2026 08:00 | 03/11 08:05 | Chưa có | Chưa có | Chưa có |

Trong ví dụ, `DELIVERED` và `CANCELLED` kết thúc hồ sơ. Đơn đã thanh toán nhưng chưa gửi là `PAID`; đã gửi nhưng chưa giao là `SHIPPED`. “Chưa có” chỉ nói chưa xảy ra trong dữ liệu đầy đủ của tình huống, không phải một lỗi mất timestamp.

Mốc periodic snapshot được chọn là **23:00 UTC mỗi ngày**. Nó không phải ảnh chụp cuối ngày lịch; nếu cần cuối ngày, phải có quy ước riêng. Sự kiện có thời điểm đúng mốc được tính là đã xảy ra theo quy tắc ví dụ.

## 6. Biểu diễn bằng transaction fact

Grain của `fct_order_events` là một dòng mỗi sự kiện đã được chuẩn hóa, có định danh duy nhất. Bộ dữ liệu có:

| Ngày sự kiện | Loại | Số sự kiện |
| --- | --- | ---: |
| 01/11 | CREATED | 2 |
| 01/11 | PAID | 2 |
| 02/11 | CREATED | 1 |
| 02/11 | SHIPPED | 1 |
| 02/11 | CANCELLED | 1 |
| 03/11 | CREATED | 1 |
| 03/11 | PAID | 1 |
| 03/11 | SHIPPED | 1 |
| 03/11 | DELIVERED | 1 |

Tổng là 11 sự kiện của bốn hồ sơ. Đếm sự kiện `CREATED` cho biết bốn hồ sơ được tạo trong phạm vi này. Đếm mọi dòng không cho số đơn.

Một truy vấn minh họa:

```sql
SELECT
    event_business_date,
    event_type,
    COUNT(*) AS event_count
FROM fct_order_events
GROUP BY event_business_date, event_type;
```

`event_business_date` phải có quy tắc suy ra từ thời gian sự kiện; trong ví dụ dùng UTC. Đổi sang ngày nghiệp vụ ở múi giờ khác là thay đổi cần được xác định, không chỉ đổi định dạng hiển thị.

### 6.1. Điểm mạnh và giới hạn

Bảng sự kiện phù hợp để đếm số phát sinh, xem chuỗi diễn tiến và tái xử lý khi còn đủ dữ liệu. Nó có thể giữ thông tin chi tiết hơn các snapshot tổng hợp.

Tuy vậy, hỏi số hồ sơ đang mở tại một mốc đòi dựng trạng thái theo thứ tự, áp dụng hủy và dữ liệu đến muộn. Không nên chỉ đếm số sự kiện gần mốc rồi gọi đó là trạng thái hiện hành.

## 7. Biểu diễn bằng periodic snapshot

Giả sử `fct_daily_store_order_backlog` có grain một dòng mỗi ngày snapshot-cửa hàng thuộc phạm vi. Các phép đo là:

- `created_unpaid_count`: đã tạo, chưa thanh toán, chưa kết thúc.
- `paid_unshipped_count`: đã thanh toán, chưa gửi, chưa kết thúc.
- `shipped_undelivered_count`: đã gửi, chưa giao, chưa kết thúc.
- `open_order_count`: tổng ba nhóm trên theo quy tắc trạng thái loại trừ nhau.

Tại 23:00 UTC mỗi ngày:

| Ngày snapshot | CREATED chưa thanh toán | PAID chưa gửi | SHIPPED chưa giao | Tổng đang mở |
| --- | ---: | ---: | ---: | ---: |
| 01/11 | 0 | 2 | 0 | 2 |
| 02/11 | 0 | 1 | 1 | 2 |
| 03/11 | 0 | 1 | 1 | 2 |

Giải thích:

- Ngày 01/11: O01 và O02 đã PAID.
- Ngày 02/11: O01 đã SHIPPED, O02 còn PAID; O03 đã hủy nên không mở.
- Ngày 03/11: O01 đã giao nên không mở; O02 đang SHIPPED, O04 còn PAID.

### 7.1. Tính cộng được theo thời gian

Cộng `open_order_count` qua ba mốc cho kết quả 6. Đây là tổng số lần hiện diện ở các snapshot theo grain đã chọn, không phải sáu đơn khác nhau và không phải số đơn đang mở tại mốc cuối.

Với các mốc đều nhau và phạm vi đầy đủ, trung bình số đang mở qua ba mốc là `6 / 3 = 2`. Đây là trung bình tại ba lần chụp, không tự là trung bình liên tục theo mọi thời điểm trong ba ngày.

Số đang mở có thể cộng qua các cửa hàng không chồng lấn tại **cùng mốc**. Nó thường không cộng qua thời gian để tạo số dư cuối kỳ. Loại tính chất này thường được gọi là bán cộng được, hay semi-additive, đối với chiều thời gian đang xét.

### 7.2. Mất một snapshot không phải là 0

Nếu thiếu snapshot 02/11, tự điền 0 sẽ làm sai trung bình. Cần biết đó là không có hồ sơ trong phạm vi, không có dữ liệu hay tác vụ chưa công bố.

Có thể dùng một lịch snapshot cùng phạm vi cửa hàng để kiểm tra đủ cặp khóa. Nếu có chiến lược điền tiếp trạng thái, phải xác định liệu thông tin còn hợp lệ và thể hiện giới hạn; không mặc định ngày không có dòng bằng ngày không có việc.

## 8. Biểu diễn bằng accumulating snapshot

Grain của `fct_order_lifecycle` trong tình huống là một dòng mỗi hồ sơ đơn, gồm những mốc đã xảy ra và trạng thái hiện hành tại thời điểm dữ liệu được phản ánh.

Tại 23:00 UTC ngày 03/11:

| Hồ sơ | Mốc tạo | Mốc thanh toán | Mốc gửi | Mốc giao | Mốc hủy | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| O01 | Có | Có | Có | Có | NULL | DELIVERED |
| O02 | Có | Có | Có | NULL | NULL | SHIPPED |
| O03 | Có | NULL | NULL | NULL | Có | CANCELLED |
| O04 | Có | Có | NULL | NULL | NULL | PAID |

Các trường ngày tham chiếu có thể có vai trò riêng: `created_date_key`, `paid_date_key`, `shipped_date_key`, `delivered_date_key`, `cancelled_date_key`. Cần đặt tên và tài liệu để người dùng chọn đúng vai trò.

### 8.1. Thời lượng hoàn tất và tuổi hồ sơ đang mở

- O01 từ tạo lúc 01/11 09:00 đến giao lúc 03/11 15:00: **54 giờ**.
- O02 chưa giao; tại mốc 03/11 23:00, tuổi từ lúc tạo là **61 giờ**.
- O04 chưa giao; tại cùng mốc, tuổi là **15 giờ**.
- O03 đã hủy sau **1 giờ**, không được tự coi là một hồ sơ giao thành công trong 1 giờ.

Thời lượng từ tạo đến giao của những hồ sơ chưa giao là chưa xác định, không phải 0. Nếu chỉ có O01 hoàn tất giao và dùng 0 cho ba hồ sơ còn lại, trung bình thành `54 / 4 = 13,5 giờ`, khác chỉ số thời lượng giao của hồ sơ đã hoàn tất là 54 giờ.

Tuổi hồ sơ đang mở phụ thuộc mốc quan sát. Nếu tính lại lịch sử, cần truyền mốc rõ ràng thay vì dùng đồng hồ hiện tại một cách ẩn.

### 8.2. NULL cần có ngữ nghĩa

`delivered_at IS NULL` có thể hợp lệ khi chưa giao. Nhưng nếu trạng thái là `DELIVERED` mà mốc giao vẫn thiếu, đó có thể là lỗi hợp đồng.

Không nên thay mọi mốc thiếu bằng thời điểm tạo hoặc thời điểm chạy để thuận tiện tính chênh lệch. Cần phân biệt chưa xảy ra, không áp dụng và chưa nhận được dữ liệu khi sản phẩm cần đến.

## 9. Tạo các mốc từ dữ liệu sự kiện

Với giả định mỗi loại mốc xảy ra tối đa một lần trong mỗi hồ sơ và dữ liệu sự kiện đã chuẩn hóa, có thể tóm tắt các mốc bằng tổng hợp có điều kiện:

```sql
SELECT
    order_key,
    MIN(CASE WHEN event_type = 'CREATED' THEN event_at_utc END)
        AS created_at_utc,
    MIN(CASE WHEN event_type = 'PAID' THEN event_at_utc END)
        AS paid_at_utc,
    MIN(CASE WHEN event_type = 'SHIPPED' THEN event_at_utc END)
        AS shipped_at_utc,
    MIN(CASE WHEN event_type = 'DELIVERED' THEN event_at_utc END)
        AS delivered_at_utc,
    MIN(CASE WHEN event_type = 'CANCELLED' THEN event_at_utc END)
        AS cancelled_at_utc
FROM canonical_order_events
GROUP BY order_key;
```

Đây là phép tạo mốc theo giả định tình huống, chưa mô tả đầy đủ cách xác định trạng thái, ghi tăng dần hoặc điều chỉnh lịch sử.

Nếu nguồn có ba sự kiện SHIPPED hợp lệ, `MIN` chỉ giữ lần đầu. Nó không tự biểu thị gửi đủ, lần cuối hay mỗi lần gửi riêng. Cần quyết định grain và quy tắc trước khi dùng hàm tổng hợp.

### 9.1. Xử lý tăng dần

Một batch mới chỉ có sự kiện giao không chứa mốc tạo trước đó. Nếu tính trên delta rồi ghi đè cả dòng, các mốc cũ có thể bị mất.

Có thể tái tính các hồ sơ bị ảnh hưởng từ lịch sử đầy đủ còn giữ, hoặc cập nhật cùng trạng thái nền theo quy tắc được kiểm tra. Cần xử lý sự kiện đến muộn, sửa hoặc hủy sự kiện, không chỉ điền cột đang `NULL`.

Nếu một mốc đã được sửa, dùng mã “chỉ điền khi chưa có” sẽ không áp dụng được điều chỉnh. Ngược lại, nhận một phiên bản cũ sau phiên bản mới không được làm lùi mốc sai hợp đồng.

## 10. So sánh ba loại fact

| Khía cạnh | Fact giao dịch | Periodic snapshot | Accumulating snapshot |
| --- | --- | --- | --- |
| Một dòng | Một sự kiện hoặc giao dịch | Một đối tượng/nhóm-mốc chụp | Một phiên quy trình |
| Nhịp xuất hiện | Khi có sự kiện hoặc dữ liệu được nạp | Theo lịch snapshot đã định | Khi bắt đầu hồ sơ; tiếp tục cập nhật |
| Cách nhìn chính | Điều đã phát sinh | Trạng thái tại các mốc | Tiến trình và các mốc của hồ sơ |
| Phép đo điển hình | Số lượng phát sinh, giá trị giao dịch | Số dư, tồn, lượng đang chờ; có thể có số phát sinh được định nghĩa | Mốc thời gian, thời lượng, cờ đạt mốc |
| Cập nhật lịch sử | Sửa theo định danh hoặc ghi điều chỉnh theo hợp đồng | Điều chỉnh hoặc tạo phiên bản snapshot | Cập nhật mốc/trạng thái; cần chính sách lưu lịch sử |
| Lưu trạng thái từng ngày | Cần dựng lại nếu đủ dữ liệu | Có tại các mốc chụp | Không tự giữ mọi trạng thái đã có |
| Cộng qua thời gian | Có thể với phép đo phát sinh phù hợp | Phải xét từng phép đo, thường không cộng số dư | Phải xét grain và phép đo; không đếm cùng hồ sơ nhiều lần |

Cả ba đều cần định danh, lịch sử nguồn và quy tắc dữ liệu đến muộn phù hợp. Chọn loại fact không tự giải quyết lỗi nguồn, trùng lặp hoặc thiếu tham chiếu.

## 11. Truy vấn đúng grain và tránh nối fact trực tiếp

Nếu nối mọi sự kiện của một đơn với mọi snapshot của đơn đó, số dòng có thể bằng số sự kiện nhân số lần chụp. Giá trị hoặc số đếm sẽ bị lặp nếu tổng hợp không đúng.

Khi cần so sánh số phát sinh và lượng đang chờ theo ngày-cửa hàng, nên tổng hợp từng fact về grain chung được chấp nhận rồi nối kết quả:

```text
Transaction fact
    -> số CREATED theo ngày-cửa hàng

Periodic snapshot
    -> lượng đang mở tại mốc của ngày-cửa hàng

Hai kết quả có đúng một dòng mỗi khóa chung
    -> kết hợp phục vụ báo cáo
```

Cần kiểm tra phạm vi cửa hàng, múi giờ và ranh giới kỳ. Snapshot 23:00 không tự đồng nhất với tổng phát sinh của cả ngày lịch. Một bảng trạng thái tại mốc và một bảng phát sinh trong kỳ trả hai phép đo khác nhau ngay cả khi cùng gắn nhãn ngày.

### 11.1. Đối soát số đang mở

Trong một quy trình đơn giản với phạm vi ổn định, có thể kiểm tra:

```text
Số mở tại mốc sau
    = số mở tại mốc trước
      + số bắt đầu giữa hai mốc
      - số kết thúc giữa hai mốc
```

Với các mốc 23:00 của tình huống:

- Từ 01/11 đến 02/11: `2 + 1 - 1 = 2`, vì O03 được tạo rồi hủy.
- Từ 02/11 đến 03/11: `2 + 1 - 1 = 2`, vì O04 được tạo và O01 giao xong.

Phép đối soát cần bổ sung các yếu tố như mở lại, đổi phạm vi, gộp/tách hồ sơ và điều chỉnh nếu nghiệp vụ có chúng. Không nên áp công thức thiếu thành phần rồi coi mọi chênh lệch là lỗi.

## 12. Thiết kế lưu giữ và tái tạo

Ba loại fact có nhu cầu đầu vào khác nhau:

| Nhu cầu tái tạo | Đầu vào cần xem xét |
| --- | --- |
| Đếm lại sự kiện trong kỳ | Sự kiện đúng định danh, thời điểm và phiên bản cần thiết |
| Tạo lại backlog tại mốc quá khứ | Trạng thái nền và lịch sử thay đổi đủ tới mốc, hoặc snapshot đáng tin cậy |
| Sửa mốc của accumulating snapshot | Lịch sử hoặc nguồn có mốc đã được xác nhận và quy tắc chọn |
| Xem số đã công bố trước đây | Phiên bản đầu ra hoặc đủ trạng thái cùng logic của lần công bố |

Nếu chỉ giữ dòng accumulating mới nhất, có thể không tái dựng được snapshot mà hệ thống đã biết sáu tháng trước, nhất là khi có sửa lịch sử. Nếu chỉ giữ periodic snapshot tổng hợp, có thể không truy tìm được đơn nào góp vào một số đếm cũ.

Thời hạn giữ dữ liệu phải gắn với nhu cầu truy vết và tái xử lý, cùng chính sách quản trị. Không nên giữ ba bản sao dài hạn chỉ vì mô hình có ba loại fact; cần mục đích và chủ sở hữu cho từng sản phẩm.

## 13. Kiểm tra và vận hành

| Loại fact | Kiểm tra quan trọng |
| --- | --- |
| Transaction fact | Khóa sự kiện, phiên bản, gửi lại, thời gian, loại thao tác, grain và tính cộng được |
| Periodic snapshot | Đủ mốc và phạm vi, khóa snapshot, trạng thái tại đúng mốc, giá trị chưa biết và điều chỉnh |
| Accumulating snapshot | Khóa hồ sơ, mốc bắt buộc theo trạng thái, thứ tự hợp lệ, nhiều chu kỳ và cập nhật đến muộn |
| Liên kết giữa các fact | Cùng định danh, cùng phạm vi và quy tắc; đối soát số phát sinh với thay đổi trạng thái |

Trong tình huống không cho phép bỏ qua các bước, nếu đã `DELIVERED` nhưng không có `SHIPPED`, cần điều tra. Một quy trình khác có thể cho phép giao trực tiếp mà không có bước gửi riêng; kiểm tra phải theo hợp đồng thật.

Cũng cần thử chạy lại và lỗi giữa chừng. Một snapshot đã tồn tại không nên bị append thêm thành hai dòng cùng grain. Một accumulating snapshot không được mất mốc cũ khi chỉ nhận delta. Một transaction fact không được tăng số đếm chỉ vì nhận lại cùng sự kiện.

### 13.1. Vị trí của dbt, Spark và DataOps

Trong dbt, có thể tổ chức những mô hình riêng cho sự kiện chuẩn hóa, trạng thái, snapshot định kỳ và vòng đời, cùng kiểm tra và tài liệu tương ứng. Cần phân biệt một cơ chế chụp thay đổi của công cụ với periodic snapshot được định nghĩa theo nghiệp vụ; chúng không tự có cùng grain hoặc nhịp.

Spark có thể dùng để xử lý lịch sử lớn, dựng trạng thái theo mốc hoặc tái tính những hồ sơ bị ảnh hưởng. Phải xác định dữ liệu nền, phạm vi, bộ máy ghi và cách công bố, không chỉ phép biến đổi.

DataOps kết nối phiên bản logic, điều phối, kiểm tra, lineage và quan sát. Lớp phục vụ cần cho người dùng biết mốc snapshot, phạm vi dữ liệu và phiên bản công bố thay vì chỉ hiển thị một nhãn “cập nhật mới nhất”.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Mọi fact có một dòng mỗi đơn | Grain tùy sự kiện, mốc chụp hoặc phiên quy trình |
| Transaction fact luôn chỉ ghi thêm và không sửa | Hành vi điều chỉnh phụ thuộc hợp đồng |
| Cộng snapshot hằng ngày ra số thực thể | Có thể đếm lặp cùng đối tượng qua nhiều mốc |
| Snapshot thiếu có nghĩa là số dư 0 | Cần kiểm tra bao phủ và trạng thái công bố |
| Accumulating snapshot giữ mọi lịch sử | Nó thường tóm tắt và cập nhật các mốc, không tự giữ mọi lần biết trước đây |
| NULL ở mốc chưa đạt là lỗi | Có thể hợp lệ; cần xét trạng thái và ý nghĩa thiếu |
| Chọn MIN hoặc MAX tự xác định mốc đúng | Phải có định nghĩa lần đầu, lần cuối, đầy đủ hoặc chu kỳ |
| Một đơn có nhiều lần giao vẫn chỉ cần một mốc gửi | Có thể cần grain hoặc mô hình chi tiết hơn |
| Dùng một công cụ snapshot là đã có đúng periodic snapshot | Cần kiểm tra grain, nhịp và ngữ nghĩa thực tế |

## 15. Bài tập tự đánh giá

Một nhóm hỗ trợ xử lý yêu cầu khách hàng. Mỗi yêu cầu có sự kiện mở, phân công, phản hồi, đóng và có thể mở lại. Người dùng muốn:

- Số yêu cầu mở mới trong ngày.
- Số yêu cầu chưa đóng tại 18:00 mỗi ngày.
- Thời gian từ mở đến phản hồi đầu tiên.
- Thời gian xử lý của từng chu kỳ mở-đóng, kể cả mở lại.

Hãy trả lời:

1. Những loại fact nào phù hợp với từng câu hỏi?
2. Grain của accumulating snapshot nên là yêu cầu hay chu kỳ? Cần xác minh điều gì?
3. Vì sao một cột `closed_at` trên một dòng hiện hành chưa chắc đủ?
4. Cần làm gì khi snapshot 18:00 bị thiếu?
5. Có được cộng số chưa đóng của bảy ngày để gọi là số yêu cầu khác nhau không?
6. Nêu hai kiểm tra về dữ liệu đến muộn, gửi lại hoặc thứ tự mốc.

**Gợi ý tự đối chiếu:** transaction fact có thể ghi các sự kiện để đếm phát sinh và giữ diễn tiến. Periodic snapshot phù hợp lượng chưa đóng tại những mốc đã định. Nếu đo từng chu kỳ mở-đóng, cần định danh chu kỳ hoặc mô hình tương đương; một dòng mỗi yêu cầu có một `closed_at` có thể làm mất nhiều lần đóng. Phản hồi đầu tiên phải được định nghĩa theo toàn yêu cầu hay từng chu kỳ. Snapshot thiếu cần được phát hiện và tái tạo nếu đủ lịch sử, hoặc biểu thị chưa có dữ liệu; không tự điền 0. Tổng số chưa đóng qua bảy mốc không là số yêu cầu duy nhất. Kiểm tra cần nhận biết cùng sự kiện gửi lại, cập nhật muộn và mốc không phù hợp với vòng đời được chấp nhận.
