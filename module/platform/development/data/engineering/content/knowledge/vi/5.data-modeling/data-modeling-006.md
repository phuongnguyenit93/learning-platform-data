# Mô hình hóa lịch sử, trạng thái và dữ liệu có hiệu lực theo thời gian

Một khách hàng chuyển nhóm, đơn hàng đổi trạng thái hoặc dữ liệu được sửa với hiệu lực từ tháng trước đều làm xuất hiện nhiều cách nhìn hợp lệ về quá khứ. Nếu chỉ ghi đè giá trị mới nhất, hệ thống có thể không còn trả lời được câu hỏi tại thời điểm giao dịch, thực thể có thuộc tính nào hoặc người dùng từng nhìn thấy kết quả gì.

Mô hình lịch sử cần xác định **đối tượng nào thay đổi, thay đổi có hiệu lực khi nào, hệ thống ghi nhận khi nào và câu hỏi nào cần được trả lời**. Giữ nhiều dòng chưa tự tạo ra lịch sử dùng được; cần grain, khóa, khoảng thời gian và quy tắc truy vấn rõ ràng.

Trong chương mô hình dữ liệu của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Phân biệt trạng thái hiện hành, lịch sử thay đổi, sự kiện và snapshot.
- Tách thời gian có hiệu lực khỏi thời gian hệ thống ghi nhận.
- Thiết kế khoảng hiệu lực cùng khóa phiên bản.
- Nối giao dịch với thuộc tính có hiệu lực tại thời điểm cần xét.
- Xử lý sửa lịch sử, dữ liệu đến muộn và ảnh hưởng đến đầu ra.
- Xác định khi nào cần mô hình hai chiều thời gian.

Các ví dụ thời điểm trong bài được giả định đã chuẩn hóa về UTC. Khi ngày nghiệp vụ dùng múi giờ khác, cần chuyển đổi theo hợp đồng trước khi xác định mốc. Tên cột hoặc kiểu `TIMESTAMP` không tự thực hiện quy ước múi giờ.

## 1. Bắt đầu từ câu hỏi về quá khứ

Những câu hỏi dưới đây không tương đương:

| Câu hỏi | Thông tin cần có |
| --- | --- |
| Đơn hiện đang ở trạng thái nào? | Trạng thái hiện hành theo quy tắc chọn phiên bản |
| Đơn ở trạng thái nào lúc 10:07? | Lịch sử trạng thái có hiệu lực theo thời gian |
| Có bao nhiêu lần đơn chuyển trạng thái? | Sự kiện hoặc thay đổi được định danh và có thứ tự |
| Cuối mỗi kỳ có bao nhiêu đơn đang xử lý? | Trạng thái tại các mốc hoặc snapshot đủ phù hợp |
| Khách thuộc nhóm nào khi mua hàng? | Lịch sử thuộc tính theo thời gian giao dịch |
| Hôm nay tính lại tháng trước thì kết quả là gì? | Dữ liệu đã được điều chỉnh theo thông tin hiện biết |
| Tại lần công bố tháng trước, kết quả là gì? | Phiên bản công bố hoặc dữ liệu và logic đủ để tái hiện |

Một bảng hiện hành có thể đáp ứng câu đầu nhưng không tự đáp ứng các câu còn lại. Lịch sử thuộc tính cũng không tự giữ được mọi lần gửi thông điệp hoặc mọi phiên bản mã đã dùng để tính chỉ số.

Nên ghi câu hỏi được hỗ trợ và giới hạn của từng bảng. Điều này giúp tránh việc người dùng suy ra khả năng tái hiện mà hệ thống chưa thiết kế.

## 2. Trạng thái, sự kiện, thay đổi và snapshot

### 2.1. Trạng thái

Trạng thái mô tả thực thể tại một thời điểm hoặc trong một khoảng. Ví dụ, đơn O01 đang `PAID`, hoặc khách C01 thuộc nhóm `VIP` từ một mốc hiệu lực.

Một bản ghi trạng thái hiện hành thường có grain một dòng mỗi thực thể. Nếu cập nhật ghi đè, bản ghi cũ không còn trong bảng này; muốn giữ lịch sử phải có cơ chế khác.

### 2.2. Sự kiện và thay đổi nguồn

Sự kiện nghiệp vụ mô tả điều xảy ra, chẳng hạn đơn đã được thanh toán. CDC phản ánh thay đổi của dữ liệu nguồn theo hợp đồng của nó. Hai loại này có thể liên quan nhưng không mặc nhiên có cùng ý nghĩa.

Một lần cập nhật cột ghi chú không phải là một lần thanh toán mới. Hai lần nhận cùng sự kiện cũng không phải hai sự kiện nghiệp vụ. Cần định danh, loại thao tác và thứ tự hoặc phiên bản cần thiết.

Nếu đầu vào chỉ là phần trường thay đổi, phải áp dụng lên một trạng thái nền để dựng thực thể đầy đủ. Chọn dòng nhận cuối cùng không đủ nếu dòng đó không chứa mọi trường.

### 2.3. Snapshot

Snapshot lưu trạng thái được chụp tại một mốc hoặc theo một phạm vi nhất quán đã xác định. Grain có thể là một thực thể-mốc chụp hoặc một nhóm-mốc chụp.

Snapshot định kỳ thuận tiện cho một số báo cáo nhưng không giữ mọi thay đổi giữa các lần chụp. Một đơn chuyển từ `CREATED` sang `PAID` rồi `CANCELLED` trong cùng ngày có thể chỉ xuất hiện là `CANCELLED` ở snapshot cuối ngày.

Cũng cần xác định snapshot là ảnh chụp nhất quán của nguồn hay chỉ là kết quả đọc nhiều phần ở các thời điểm khác nhau. Tên “snapshot” không tự cung cấp bảo đảm nhất quán.

## 3. Các trục thời gian cần phân biệt

| Trục thời gian | Ý nghĩa |
| --- | --- |
| Thời gian sự kiện | Lúc sự kiện xảy ra theo hợp đồng nguồn |
| Thời gian có hiệu lực | Lúc một trạng thái hoặc thuộc tính được xem là đúng trong nghiệp vụ |
| Thời gian nguồn ghi nhận | Lúc nguồn lưu hoặc cam kết thay đổi |
| Thời gian tiếp nhận | Lúc nền tảng nhận thông tin |
| Thời gian hệ thống ghi nhận phiên bản | Lúc phiên bản trở thành thông tin được mô hình lịch sử theo dõi |
| Thời gian xử lý hoặc công bố | Lúc tác vụ chạy hoặc đầu ra được đưa tới người dùng |

Các mốc có thể trùng trong một hệ thống đơn giản, nhưng không nên coi chúng luôn giống nhau.

Ví dụ, ngày 10/04 hệ thống nhận thông báo rằng khách đã thuộc nhóm VIP từ ngày 01/03. Thời gian có hiệu lực là 01/03; thời gian hệ thống biết thông tin là 10/04. Truy vấn đúng theo hiệu lực hôm nay và truy vấn điều đã biết vào ngày 01/04 sẽ có thể trả hai kết quả khác nhau.

### 3.1. Không dùng thời điểm nhận thay cho thứ tự nghiệp vụ

Phiên bản 5 có thể đến trước phiên bản 4 do truyền lại hoặc đường xử lý khác. Nếu quy tắc nguồn nói phiên bản 5 mới hơn, thời điểm tiếp nhận muộn của phiên bản 4 không làm nó trở thành trạng thái mới nhất.

Một sửa đổi có hiệu lực về quá khứ còn có thể làm thay đổi một đoạn lịch sử mà không đổi trạng thái đang có hiệu lực hôm nay. Vì vậy cần phân biệt thứ tự ghi nhận thay đổi và thứ tự các mốc hiệu lực.

## 4. Khoảng hiệu lực nửa mở

Một quy ước hữu ích là khoảng:

```text
[valid_from, valid_to)
```

Điểm bắt đầu được bao gồm, điểm kết thúc không được bao gồm. Nếu chưa biết kết thúc, ví dụ này dùng `valid_to = NULL` để biểu thị khoảng mở về phía sau.

Điều kiện truy vấn tại thời điểm t:

```sql
valid_from <= t
AND (t < valid_to OR valid_to IS NULL)
```

Hai khoảng liên tiếp có thể đặt:

```text
BASIC: [01/01 00:00, 01/03 00:00)
VIP:   [01/03 00:00, 01/06 00:00)
GOLD:  [01/06 00:00, vô hạn)
```

Tại đúng 01/03 00:00, chỉ phiên bản VIP có hiệu lực. Không cần trừ một giây hoặc một mili giây khỏi mốc kết thúc; cách trừ như vậy dễ sai khi độ chính xác thời gian thay đổi.

### 4.1. Tránh BETWEEN cho khoảng nửa mở

`BETWEEN` thường bao gồm cả hai đầu. Nếu dùng cho hai khoảng có chung mốc, một sự kiện ở ranh giới có thể khớp hai phiên bản.

Cần viết rõ điều kiện bắt đầu bao gồm và kết thúc loại trừ. Nếu tổ chức dùng quy ước khác, quy ước đó phải nhất quán trong tạo dữ liệu, kiểm tra và truy vấn.

### 4.2. Khoảng mở không luôn là trạng thái hiện tại

Một phiên bản có `valid_to IS NULL` có thể chỉ là phiên bản cuối cùng trong lịch sử đang biết. Nếu `valid_from` nằm ở tương lai, nó chưa có hiệu lực hôm nay.

Muốn tìm trạng thái có hiệu lực tại một mốc, phải dùng đầy đủ điều kiện theo thời gian. Một cột tên `is_current` cần có định nghĩa rõ: đang có hiệu lực tại lúc nào hay chỉ là dòng cuối chưa có kết thúc.

## 5. Dựng lịch sử trạng thái từ những mốc thay đổi

Giả sử đầu vào đã được chuẩn hóa với grain một dòng mỗi mốc trạng thái có hiệu lực của một đơn, và mỗi dòng chứa trạng thái đầy đủ:

| order_id | effective_at | status |
| --- | --- | --- |
| O01 | 2026-05-10 10:00:00 | CREATED |
| O01 | 2026-05-10 10:05:00 | PAID |
| O01 | 2026-05-10 10:20:00 | CANCELLED |

Với hợp đồng mỗi đơn chỉ có một trạng thái hợp lệ tại một mốc hiệu lực, có thể dùng `LEAD` để tìm kết thúc:

```sql
SELECT
    order_id,
    status,
    effective_at AS valid_from,
    LEAD(effective_at) OVER (
        PARTITION BY order_id
        ORDER BY effective_at
    ) AS valid_to
FROM canonical_order_state_changes;
```

Kết quả:

| Trạng thái | valid_from | valid_to |
| --- | --- | --- |
| CREATED | 10:00:00 | 10:05:00 |
| PAID | 10:05:00 | 10:20:00 |
| CANCELLED | 10:20:00 | NULL |

Tại 10:07, O01 là `PAID`; tại đúng 10:20, trạng thái là `CANCELLED`.

### 5.1. Điều kiện trước khi dùng LEAD

- Đã xử lý lần gửi lại và mâu thuẫn theo khóa nguồn.
- Đã xác định trạng thái đầy đủ, không chỉ một phần trường thay đổi.
- Đã có thứ tự và quy tắc cho nhiều thay đổi cùng thời điểm.
- Không còn hai trạng thái mâu thuẫn ở cùng mốc hiệu lực mà chưa được giải quyết.
- Có đủ dữ liệu nền cho phần lịch sử được cam kết.

Nếu nguồn quy định nhiều phiên bản cùng mốc là các lần sửa của cùng trạng thái, có thể chọn phiên bản được chấp nhận trước khi tạo khoảng. Nếu chúng là các sự kiện riêng có ý nghĩa, không nên loại chỉ để làm cho `LEAD` có thứ tự dễ hơn.

Bảng cũng chưa nói gì về khoảng trước mốc đầu tiên. Nếu không có trạng thái nền, không nên tự kéo trạng thái đầu về vô hạn trong quá khứ.

### 5.2. Thời lượng trạng thái

Khoảng `PAID` của O01 dài 15 phút. Muốn tổng hợp thời lượng trong một ngày hoặc cửa sổ khác, cần lấy phần giao giữa khoảng trạng thái và cửa sổ cần tính.

Không được cộng toàn bộ khoảng đang mở đến vô hạn. Phải có mốc quan sát hoặc mốc chốt rõ. Cũng cần kiểm tra cách tính thời lượng theo kiểu thời gian và quy ước của bộ máy, nhất là khi dữ liệu chưa được chuẩn hóa múi giờ.

## 6. Lịch sử thuộc tính và Slowly Changing Dimension

Trong mô hình phân tích, thuộc tính của khách, sản phẩm hoặc cửa hàng có thể thay đổi. Hai cách làm thường được gọi là:

| Cách tổ chức | Hành vi | Câu hỏi đáp ứng |
| --- | --- | --- |
| Ghi đè, thường gọi Type 1 | Thay giá trị bằng thông tin mới | Thuộc tính hiện tại là gì? |
| Thêm phiên bản hiệu lực, thường gọi Type 2 | Giữ các dòng theo khoảng hiệu lực | Thuộc tính có hiệu lực tại thời điểm nào? |

Không phải mọi thuộc tính đều cần giữ lịch sử. Cần chọn theo nhu cầu phân tích, quản trị và khả năng thu thập. Một mô hình cũng có thể giữ lịch sử cho một số thuộc tính và ghi đè một số thuộc tính khác theo quy tắc rõ.

### 6.1. Bảng lịch sử thuộc tính minh họa

```sql
CREATE TABLE customer_segment_history (
    customer_version_key BIGINT NOT NULL,
    customer_id VARCHAR(100) NOT NULL,
    segment_code VARCHAR(30) NOT NULL,
    valid_from TIMESTAMP NOT NULL,
    valid_to TIMESTAMP,
    PRIMARY KEY (customer_version_key),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
```

Khai báo là minh họa; phải xác minh bộ máy hỗ trợ và thực thi ràng buộc nào. Khóa chính định danh phiên bản, không thay thế quy tắc các khoảng của cùng khách không chồng lấn.

Ví dụ dữ liệu:

| customer_version_key | customer_id | segment_code | valid_from | valid_to |
| --- | --- | --- | --- | --- |
| 11 | C01 | BASIC | 2026-01-01 00:00 | 2026-03-01 00:00 |
| 12 | C01 | VIP | 2026-03-01 00:00 | 2026-06-01 00:00 |
| 13 | C01 | GOLD | 2026-06-01 00:00 | NULL |

C01 là định danh thực thể trong phạm vi nguồn của ví dụ; 11, 12 và 13 là định danh các phiên bản. Trong dữ liệu nhiều nguồn hoặc nhiều tenant, khóa thực thể phải giữ đủ phạm vi duy nhất.

## 7. Nối giao dịch với thuộc tính tại thời điểm phát sinh

Giả sử giao dịch có grain một dòng mỗi đơn, số tiền cùng đơn vị VND:

| order_id | customer_id | ordered_at | amount_vnd |
| --- | --- | --- | ---: |
| F01 | C01 | 2026-02-28 23:59:59 | 100 |
| F02 | C01 | 2026-03-01 00:00:00 | 200 |
| F03 | C01 | 2026-06-01 00:00:00 | 300 |

Để phân tích theo nhóm khách có hiệu lực khi đặt đơn:

```sql
SELECT
    f.order_id,
    f.ordered_at,
    f.amount_vnd,
    d.customer_version_key,
    d.segment_code
FROM fact_orders AS f
LEFT JOIN customer_segment_history AS d
    ON f.customer_id = d.customer_id
   AND f.ordered_at >= d.valid_from
   AND (f.ordered_at < d.valid_to OR d.valid_to IS NULL);
```

Kết quả mong đợi:

- F01 thuộc BASIC: 100 VND.
- F02 thuộc VIP: 200 VND.
- F03 thuộc GOLD: 300 VND.

Tổng vẫn là 600 VND nếu mỗi giao dịch khớp đúng một phiên bản như hợp đồng. Nếu chỉ nối với thuộc tính hiện tại GOLD, cả 600 VND sẽ bị quy vào GOLD. Cách đó có thể phù hợp câu hỏi “xem quá khứ theo phân loại hiện tại”, nhưng không phải câu hỏi lịch sử đang xét.

### 7.1. Không để phép nối làm mất trạng thái chưa khớp

`LEFT JOIN` giữ các đơn chưa tìm được phiên bản để kiểm tra. Thiếu tham chiếu có thể do chưa có lịch sử, dữ liệu đến muộn, sai khóa hoặc khoảng hiệu lực có lỗ.

Không nên tự gán nhóm hiện tại để làm hết `NULL`, vì điều đó thay đổi câu trả lời lịch sử. Có thể dùng một biểu diễn chưa biết nếu hợp đồng quy định, đồng thời theo dõi và bổ sung khi dữ liệu tham chiếu đến.

Nếu lịch sử bị chồng lấn, một đơn có thể khớp hai phiên bản và nhân số tiền. Vì vậy cần kiểm tra cả không khớp lẫn nhiều hơn một khớp theo grain giao dịch.

### 7.2. Lưu khóa phiên bản hay nối theo thời gian?

Có thể xác định phiên bản khi nạp fact rồi lưu `customer_version_key`, hoặc nối theo khóa thực thể cùng thời gian khi xây sản phẩm. Mỗi cách cần xem hiệu năng, khả năng cập nhật và ý nghĩa lịch sử.

Nếu lịch sử được sửa ngược thời gian, khóa phiên bản đã lưu trên fact có thể cần được ánh xạ lại để phản ánh lịch sử đã điều chỉnh. Nếu mục đích là giữ điều đã biết tại lần nạp, yêu cầu lại khác. Phải xác định chính sách thay vì mặc định khóa phiên bản luôn đúng cho mọi cách nhìn quá khứ.

## 8. Kiểm tra khoảng thời gian

### 8.1. Khoảng không hợp lệ

```sql
SELECT customer_version_key, customer_id
FROM customer_segment_history
WHERE valid_from IS NULL
   OR (valid_to IS NOT NULL AND valid_to <= valid_from);
```

Khoảng bằng 0 hoặc kết thúc trước bắt đầu không đáp ứng hợp đồng đang dùng. Nếu hệ thống cần lưu sự kiện tức thời, nên mô hình như sự kiện thay vì ép nó thành khoảng trạng thái không có độ dài.

### 8.2. Khoảng chồng lấn

Hai khoảng nửa mở giao nhau khi mỗi khoảng bắt đầu trước kết thúc của khoảng kia, với kết thúc mở được xử lý riêng:

```sql
SELECT
    a.customer_id,
    a.customer_version_key AS version_a,
    b.customer_version_key AS version_b
FROM customer_segment_history AS a
JOIN customer_segment_history AS b
    ON a.customer_id = b.customer_id
   AND a.customer_version_key < b.customer_version_key
   AND (a.valid_to IS NULL OR b.valid_from < a.valid_to)
   AND (b.valid_to IS NULL OR a.valid_from < b.valid_to);
```

Điều kiện so sánh khóa phiên bản tránh trả cả hai thứ tự của một cặp. Truy vấn giả định khóa phiên bản duy nhất và các khoảng đã qua kiểm tra tính hợp lệ.

Hai khoảng tiếp giáp tại một mốc không bị đánh dấu vì chúng không có phần thời gian chung theo quy ước nửa mở.

### 8.3. Khoảng trống và phiên bản mở

Có thể dùng `LAG(valid_to)` theo `valid_from` để kiểm tra khoảng trước kết thúc trước khoảng sau bắt đầu. Tuy nhiên, khoảng trống có phải lỗi hay không phụ thuộc cam kết bao phủ.

Một khách đã ngừng hoạt động có thể không cần phiên bản mở. Ngược lại, nếu hợp đồng nói mọi khách đang hoạt động phải có đúng một trạng thái tại mọi mốc trong phạm vi hỗ trợ, cần kiểm tra tính bao phủ tương ứng.

Không nên yêu cầu đúng một dòng `valid_to IS NULL` cho mọi thực thể nếu mô hình cho phép kết thúc vòng đời hoặc có nhiều loại thuộc tính độc lập.

## 9. Sửa lịch sử và dữ liệu đến muộn

Xét một tình huống độc lập: ban đầu hệ thống biết C01 là BASIC từ 01/01 đến 01/04 và VIP từ 01/04 trở đi. Ngày 10/04, nguồn xác nhận khách thực ra đã là VIP từ 01/03.

Theo cách nhìn lịch sử được điều chỉnh, cần:

```text
Trước điều chỉnh:
BASIC [01/01, 01/04)
VIP   [01/04, vô hạn)

Sau điều chỉnh:
BASIC [01/01, 01/03)
VIP   [01/03, vô hạn)
```

Đoạn bị thay đổi về ý nghĩa là từ 01/03 đến trước 01/04. Những giao dịch trong đoạn đó có thể phải đổi nhóm. Không thể chỉ cập nhật dòng mới nhất rồi coi lịch sử đã đúng.

### 9.1. Quy trình xử lý tham khảo

1. Xác minh định danh, phiên bản và thẩm quyền của thông tin sửa.
2. Xác định khoảng hiệu lực cùng những phiên bản đang bị tác động.
3. Tạo lại hoặc điều chỉnh đoạn lịch sử theo hợp đồng.
4. Kiểm tra không chồng lấn và tính bao phủ cần thiết.
5. Tìm fact, mô hình và sản phẩm dẫn xuất bị ảnh hưởng bằng quan hệ thời gian và lineage.
6. Tính lại hoặc ánh xạ lại theo chính sách của từng sản phẩm.
7. Công bố điều chỉnh với metadata cùng khả năng truy vết cần thiết.

Nếu còn cần giữ điều hệ thống đã biết trước ngày 10/04, chỉ cập nhật bảng hiệu lực như trên sẽ không đủ. Đó là một lý do xem xét hai chiều thời gian hoặc lưu phiên bản công bố phù hợp.

### 9.2. Xử lý tăng dần phải mang đủ ngữ cảnh

Một lần nạp chỉ chứa thay đổi mới có thể cần những phiên bản trước và sau để chèn đúng khoảng. Chạy `LEAD` chỉ trên phần delta sẽ không tự biết điểm bắt đầu hoặc kết thúc ở ngoài tập delta.

Có thể tái tính lịch sử của các thực thể bị ảnh hưởng từ dữ liệu đủ dùng, hoặc dùng một cơ chế cập nhật khoảng được thiết kế và kiểm tra. Cần phối hợp với luồng đang chạy để không ghi đè trạng thái mới hơn bằng đầu ra cũ.

## 10. Mô hình hai chiều thời gian

Mô hình hai chiều thời gian, thường gọi bitemporal, giữ cả:

- **Khoảng hiệu lực nghiệp vụ:** thông tin được xem là đúng cho thời điểm nào.
- **Khoảng hệ thống ghi nhận:** thông tin đó là phiên bản được mô hình biết trong khoảng nào.

Tên `recorded_from`, `recorded_to` dưới đây biểu thị thời gian ghi nhận trong hệ thống mô hình hóa của ví dụ. Nó không tự đồng nghĩa lúc nguồn biết thông tin hoặc lúc mọi người dùng đã đọc được thông tin.

### 10.1. Ví dụ ba phiên bản ghi nhận

Đây là một tình huống độc lập để minh họa cách nhìn hai chiều:

| Dòng | Khách | Nhóm | Hiệu lực từ | Hiệu lực đến | Ghi nhận từ | Ghi nhận đến |
| --- | --- | --- | --- | --- | --- | --- |
| B1 | C01 | BASIC | 01/01/2026 00:00 | NULL | 02/01/2026 09:00 | 10/04/2026 09:00 |
| B2 | C01 | BASIC | 01/01/2026 00:00 | 01/03/2026 00:00 | 10/04/2026 09:00 | NULL |
| B3 | C01 | VIP | 01/03/2026 00:00 | NULL | 10/04/2026 09:00 | NULL |

Ban đầu, hệ thống tin khách là BASIC không có kết thúc đã biết. Tại 10/04 09:00, niềm tin đó được thay bằng lịch sử BASIC đến 01/03 và VIP từ 01/03. B1 được đóng theo thời gian ghi nhận, không bị sửa lại khoảng hiệu lực để xóa điều trước đây hệ thống đã biết.

Hai câu hỏi:

- Khách thuộc nhóm nào vào 15/03, theo thông tin hệ thống có tại 01/04? Kết quả là BASIC, từ B1.
- Khách thuộc nhóm nào vào 15/03, theo thông tin hệ thống có tại 15/04? Kết quả là VIP, từ B3.

### 10.2. Truy vấn hai mốc

Giả sử bảng có tên `customer_segment_bitemporal` với các cột tương ứng:

```sql
SELECT customer_id, segment_code
FROM customer_segment_bitemporal
WHERE customer_id = 'C01'
  AND valid_from <= TIMESTAMP '2026-03-15 12:00:00'
  AND (
      TIMESTAMP '2026-03-15 12:00:00' < valid_to
      OR valid_to IS NULL
  )
  AND recorded_from <= TIMESTAMP '2026-04-01 12:00:00'
  AND (
      TIMESTAMP '2026-04-01 12:00:00' < recorded_to
      OR recorded_to IS NULL
  );
```

Truy vấn chọn cả mốc nghiệp vụ lẫn mốc kiến thức. Nếu chỉ lọc `valid_from`, nhiều dòng thuộc các lần ghi nhận khác nhau có thể cùng khớp và tạo kết quả sai.

### 10.3. Kiểm tra chồng lấn phải xét cả hai chiều

Trong bảng hai chiều, các khoảng hiệu lực của B1 và B3 có phần giao nhau nhưng khoảng ghi nhận của chúng không giao. Đây là cách lưu lịch sử kiến thức hợp lệ trong ví dụ.

Không được áp dụng nguyên xi kiểm tra “mọi khoảng hiệu lực cùng khách không chồng nhau” trên toàn bộ bảng hai chiều. Cần kiểm tra rằng tại một mốc ghi nhận, các phiên bản hiệu lực đáp ứng hợp đồng; hoặc phát hiện cặp dòng giao nhau đồng thời ở cả hai chiều khi điều đó bị cấm.

### 10.4. Khi nào đáng dùng?

Hai chiều thời gian có ích khi cần giải thích lịch sử đã được sửa và điều hệ thống biết tại những thời điểm trước. Nó làm tăng độ phức tạp của nạp dữ liệu, truy vấn, kiểm tra và lưu giữ.

Nếu chỉ cần xem trạng thái hiện tại hoặc lịch sử đã điều chỉnh, một mô hình đơn giản hơn có thể đủ. Nếu chỉ cần giữ một số báo cáo đã chốt, snapshot công bố có thể là lựa chọn phù hợp. Phải xác định câu hỏi và mức tái hiện cần thiết trước khi chọn.

## 11. Những điều một mô hình lịch sử chưa tự bảo đảm

### 11.1. Phiên bản bảng vật lý khác lịch sử nghiệp vụ

Một tính năng truy cập phiên bản trước của bảng có thể giúp khôi phục hoặc xem trạng thái lưu trữ trong phạm vi nền tảng còn hỗ trợ. Nó không tự tạo thời gian có hiệu lực nghiệp vụ và không thay thế mọi yêu cầu lịch sử dài hạn.

Ngược lại, bảng lịch sử nghiệp vụ không tự giữ bản mã, cấu hình hoặc tỷ giá đã dùng cho một lần công bố. Muốn tái hiện đầy đủ kết quả, phải giữ những phụ thuộc tương ứng.

### 11.2. Sự kiện chỉ giữ được từ lúc bắt đầu thu thập

Nếu bắt đầu thu thập hôm nay và nguồn chỉ còn trạng thái hiện hành, không thể tự biết mọi trạng thái trước đây. Có thể có snapshot nền cùng các thay đổi sau đó, nhưng giới hạn trước snapshot phải được công bố.

### 11.3. Lịch sử vẫn chịu chính sách quản trị

Giữ lịch sử không có nghĩa dữ liệu tồn tại vô thời hạn hoặc mọi phiên bản đều được truy cập rộng rãi. Cần chính sách lưu, quyền và xử lý dữ liệu phải được loại bỏ trong các bảng dẫn xuất, snapshot và cơ chế phục hồi liên quan.

Một bản ghi xóa trong nguồn cũng cần ngữ nghĩa rõ: thực thể không còn tồn tại, ngừng hoạt động hay chỉ bị loại khỏi một giao diện? Việc giữ dấu xóa và lịch sử phải phù hợp yêu cầu đã được chấp nhận.

## 12. Tổ chức xử lý bằng dbt, Spark và DataOps

Những năng lực cần có không phụ thuộc vào một công cụ duy nhất:

| Năng lực | Yêu cầu thiết kế |
| --- | --- |
| Thu thập | Giữ khóa, thời gian, phiên bản, thao tác và trạng thái nền cần thiết |
| Chuẩn hóa | Phân biệt các trục thời gian, xử lý lần gửi lại và mâu thuẫn |
| Tạo lịch sử | Grain, khóa phiên bản, quy tắc khoảng và cập nhật đến muộn |
| Phục vụ | Giao diện hiện hành, as-of hoặc hai chiều có định nghĩa rõ |
| Quan sát | Kiểm tra khoảng, mức khớp fact, độ mới và phạm vi được bao phủ |
| Tái xử lý | Đủ đầu vào, logic, tham chiếu và cách công bố lại |

Trong dbt, có thể tổ chức các mô hình lịch sử, kiểm tra và tài liệu theo khả năng môi trường. Một cơ chế chụp thay đổi không tự biết hiệu lực nghiệp vụ nếu dữ liệu đầu vào hoặc cấu hình chưa biểu thị điều đó.

Với Spark, các phép cửa sổ và biến đổi phân tán có thể hỗ trợ tạo khoảng hoặc tái tính các thực thể bị ảnh hưởng. Thiết kế vẫn cần kiểm soát dữ liệu đầu vào, mức độ lệch khóa, ghi đồng thời và trạng thái công bố.

DataOps giúp quản lý phiên bản logic, kiểm tra thay đổi và theo dõi các lần chạy lại. Khi thay đổi chính sách lịch sử, cần phân tích lineage để biết những mô hình, chỉ số và người dùng nào có thể bị tác động.

## 13. Tiêu chí kiểm tra một mô hình lịch sử

Một bộ tình huống đại diện có thể gồm:

- Thực thể chỉ có một trạng thái và khoảng mở.
- Hai phiên bản tiếp giáp tại cùng một mốc.
- Giao dịch xảy ra đúng `valid_from` hoặc `valid_to`.
- Thay đổi đến sai thứ tự hoặc được gửi lại.
- Hai nội dung mâu thuẫn cùng định danh phiên bản.
- Sửa hiệu lực về quá khứ và một fact trong đoạn bị sửa.
- Thực thể ngừng tồn tại hoặc bị xóa theo hợp đồng.
- Giao dịch không có phiên bản tham chiếu hoặc khớp nhiều phiên bản.
- Phiên bản có hiệu lực tương lai.
- Với hai chiều thời gian, cùng một mốc nghiệp vụ được hỏi ở hai mốc ghi nhận khác nhau.

Kết quả mong đợi phải được viết trước hoặc được chủ sở hữu chấp nhận theo ngữ nghĩa. Không nên chỉ kiểm tra rằng số dòng sau xử lý lớn hơn 0.

Có thể theo dõi số khoảng chồng lấn, số fact không khớp, số fact nhiều khớp, phạm vi lịch sử hỗ trợ và độ trễ cập nhật. Ngưỡng cùng cách xử lý phải gắn với hợp đồng sản phẩm, tránh âm thầm bỏ những bản ghi khó xử lý để làm chỉ số chất lượng đẹp hơn.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Giữ nhiều dòng là đã có lịch sử | Cần grain, khóa, thứ tự và ngữ nghĩa thời gian |
| Nhận sau luôn là phiên bản nghiệp vụ mới hơn | Cần quy tắc nguồn và phân biệt hiệu lực với ghi nhận |
| Snapshot hằng ngày giữ mọi chuyển trạng thái | Nó chỉ giữ trạng thái tại những mốc được chụp |
| `valid_to IS NULL` nghĩa là đang có hiệu lực hôm nay | Còn phải kiểm tra `valid_from` và mốc truy vấn |
| Dùng BETWEEN thuận tiện cho mọi khoảng | Hai đầu bao gồm có thể tạo nhiều khớp ở ranh giới |
| Nối với nhóm khách hiện tại sẽ đúng lịch sử | Chỉ đúng nếu đó chính là cách nhìn được yêu cầu |
| Chọn phiên bản theo LEAD trên delta là đủ | Có thể thiếu trạng thái trước, sau và dữ liệu nền |
| Sửa bảng lịch sử không ảnh hưởng fact | Khóa phiên bản hoặc phép phân loại lịch sử có thể cần tính lại |
| Hai chiều thời gian chỉ cần lọc ngày hiệu lực | Cần lọc cả mốc hệ thống ghi nhận theo câu hỏi |

## 15. Bài tập tự đánh giá

Một cửa hàng có lịch sử vùng quản lý ban đầu:

```text
Vùng A: [01/01/2026 00:00, 01/05/2026 00:00)
Vùng B: [01/05/2026 00:00, vô hạn)
```

Ngày 15/05, hệ thống nhận thông tin được xác nhận rằng cửa hàng đã thuộc vùng B từ 01/04. Các giao dịch gồm:

| Giao dịch | Thời điểm | Giá trị VND |
| --- | --- | ---: |
| X01 | 20/03/2026 12:00 | 100 |
| X02 | 01/04/2026 00:00 | 200 |
| X03 | 20/04/2026 12:00 | 300 |
| X04 | 01/05/2026 00:00 | 400 |

Tất cả thời gian cùng quy ước. Hãy trả lời:

1. Sau điều chỉnh, các khoảng hiệu lực phải như thế nào?
2. Tổng theo vùng theo lịch sử đã điều chỉnh là bao nhiêu?
3. Những giao dịch nào đổi vùng so với lịch sử ban đầu?
4. Nếu fact đã lưu khóa phiên bản cũ, cần xem xét điều gì?
5. Muốn trả lời “báo cáo ngày 10/05 đã biết gì” thì bảng chỉ có hiệu lực được sửa lại đã đủ chưa?
6. Viết một tình huống kiểm tra đúng ranh giới hoặc chồng lấn.

**Gợi ý tự đối chiếu:** lịch sử đã điều chỉnh là A từ 01/01 đến trước 01/04 và B từ 01/04 trở đi. X01 thuộc A với 100 VND; X02, X03 và X04 thuộc B với tổng `200 + 300 + 400 = 900 VND`. X02 và X03 đổi vùng so với lịch sử ban đầu. Fact giữ khóa phiên bản có thể cần ánh xạ lại trong cách nhìn lịch sử đã điều chỉnh, theo chính sách được chấp nhận. Bảng hiệu lực đã ghi lại không tự giữ điều hệ thống biết vào 10/05; cần dữ liệu ghi nhận hai chiều hoặc phiên bản công bố cùng phụ thuộc đủ phù hợp. Một giao dịch đúng 01/04 phải khớp B một lần, không khớp cả A và B theo quy ước nửa mở.
