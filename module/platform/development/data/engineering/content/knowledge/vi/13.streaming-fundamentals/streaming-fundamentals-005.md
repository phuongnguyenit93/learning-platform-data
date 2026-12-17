# Thiết kế cửa sổ tumbling, sliding và session

Một luồng sự kiện không có điểm kết thúc tự nhiên để chạy một phép GROUP BY toàn bộ rồi chờ kết quả cuối. Cửa sổ chia phạm vi tính toán thành những nhóm có ý nghĩa theo thời gian hoặc hoạt động. Cùng một bộ sự kiện, cửa sổ năm phút, tổng mười phút cập nhật mỗi năm phút và phiên hoạt động của từng khách hàng sẽ trả lời ba câu hỏi khác nhau.

Chọn loại cửa sổ mới là bước đầu. Thiết kế còn phải xác định khóa nhóm, trường thời gian, biên cửa sổ, duplicate, dữ liệu đến muộn, cách sửa kết quả và thời điểm công bố. Bài này xây dựng các quyết định đó cho xử lý streaming vào warehouse/lakehouse, với ví dụ có thể triển khai bằng Spark hoặc một engine tương thích và tiếp tục mô hình hóa bằng SQL, dbt cùng thực hành DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Chọn tumbling, sliding hoặc session từ câu hỏi sản phẩm.
- Tính đúng membership của sự kiện tại biên thời gian.
- Giải thích ảnh hưởng của chiều dài cửa sổ, bước trượt và session gap.
- Tính kết quả trên một bộ sự kiện có duplicate và đến lệch thứ tự.
- Phân biệt kết quả tạm, điều kiện đóng cửa sổ và giới hạn dữ liệu muộn.
- Thiết kế khóa đầu ra, state, replay và tiêu chí nghiệm thu để không cộng trùng hoặc bỏ cập nhật.

Tên cấu hình và mã giả trong bài là mô tả logic, không khẳng định API hay semantics mặc định của một sản phẩm cụ thể.

## 2. Bắt đầu từ câu hỏi cần trả lời

### 2.1. Ba câu hỏi, ba cách nhóm

Giả sử có sự kiện giao dịch được chấp nhận, gồm customer_id, event_time, event_id và amount. Ta có thể hỏi:

| Câu hỏi | Cách nhóm phù hợp để xem xét |
|---|---|
| Mỗi khoảng năm phút cố định có bao nhiêu giao dịch? | Tumbling năm phút |
| Trong mười phút gần nhất tại mỗi mốc năm phút có bao nhiêu giao dịch? | Sliding dài mười phút, trượt năm phút |
| Mỗi đợt hoạt động liên tiếp của từng khách có bao nhiêu giao dịch? | Session theo khách với gap được định nghĩa |

Không gọi cả ba kết quả là “tổng theo thời gian” rồi để consumer tự suy nghĩa. Chúng có số dòng, độ trùng membership và nhịp cập nhật khác nhau.

### 2.2. Cửa sổ không xác định lại nghĩa của sự kiện

Nếu payload là ảnh trạng thái đơn hàng, cộng mọi amount trong cửa sổ có thể cộng nhiều phiên bản của cùng đơn. Nếu payload là các giao dịch độc lập đã được xác nhận và amount có tính cộng được, phép SUM có thể có nghĩa trong phạm vi đó.

Trước khi window, xác định đơn vị quan sát, event ID, duplicate, loại operation, currency và quy tắc điều chỉnh. Window không tự biến ảnh trạng thái thành dòng tiền hay tự bỏ retry.

### 2.3. Key là một phần của định nghĩa cửa sổ

Tổng theo toàn luồng khác tổng theo customer_id hoặc cửa hàng. Với session, key quyết định sự kiện nào có thể nối cùng phiên; hoạt động của khách B không nên kéo dài phiên của khách A nếu hợp đồng là session theo khách.

Một khóa logic có thể gồm nguồn, tenant và customer ID nếu mã chỉ duy nhất trong phạm vi đó. Không nhóm các customer ID trùng tên của nhiều tenant thành một người dùng chỉ vì đã chọn cùng loại cửa sổ.

## 3. Chọn trục thời gian và quy tắc biên

### 3.1. Event time và processing time

Event time diễn tả thời điểm nghiệp vụ được nguồn cung cấp theo hợp đồng. Processing time là thời điểm một thành phần xử lý sự kiện. Một giao dịch xảy ra lúc 10:09 có thể tới raw lúc 10:13.

Window theo event time đưa nó về phạm vi nghiệp vụ 10:09, với chính sách dữ liệu muộn tương ứng. Window theo processing time nhóm theo lúc xử lý; replay cùng raw vào ngày khác có thể tạo nhóm khác.

Không có lựa chọn đúng cho mọi mục tiêu. Nhưng phải đặt tên và giữ rõ lựa chọn để báo cáo nghiệp vụ không thay đổi chỉ vì consumer bị dừng rồi chạy lại, trừ khi đó chính là nghĩa được yêu cầu.

### 3.2. Dùng biên nửa mở trong ví dụ

Các cửa sổ cố định của bài dùng:

```text
[start, end)
start được tính vào; end không được tính vào
```

Với cửa sổ `[10:00, 10:05)`, sự kiện đúng 10:05 thuộc cửa sổ tiếp theo. Không thêm một khoảng “trừ một mili giây” để biểu diễn end, vì timestamp có thể có độ chính xác khác.

Quy ước này cần nhất quán trong streaming, SQL đối soát và bảng đích. Dùng `BETWEEN start AND end` theo nghĩa bao gồm cả hai đầu có thể khiến sự kiện ở biên bị tính hai lần.

### 3.3. Anchor và lịch nghiệp vụ

Chiều dài năm phút chưa đủ xác định cửa sổ: cần điểm căn chỉnh, chẳng hạn các mốc 10:00, 10:05, 10:10 theo chuẩn thời gian đã chọn. Nếu anchor lệch hai phút, cùng dữ liệu sẽ rơi vào các nhóm khác.

Cửa sổ thời lượng cố định cũng không tự là ngày/tháng nghiệp vụ theo lịch. Một báo cáo ngày cần quy tắc múi giờ, lịch và thời điểm bắt đầu ngày tương ứng.

Ví dụ bên dưới dùng ngày 15/06/2026, offset +07:00, nhưng mọi timestamp có thể được chuyển về UTC để xử lý theo thiết kế. Việc đổi biểu diễn phải giữ đúng thời điểm và anchor.

## 4. Tumbling: các khoảng cố định không chồng nhau

### 4.1. Định nghĩa

Tumbling chia trục thời gian thành các cửa sổ liên tiếp có cùng độ dài W và cùng anchor. Trong một định nghĩa window duy nhất, mỗi sự kiện hợp lệ thuộc đúng một cửa sổ.

Với W = 5 phút và anchor ở 10:00:

```text
[10:00, 10:05)
[10:05, 10:10)
[10:10, 10:15)
[10:15, 10:20)
```

Nhóm theo key và window start/end rồi tính COUNT, SUM hoặc các phép tổng hợp được định nghĩa.

### 4.2. Công thức membership

Với timestamp t, anchor T0 và W theo cùng một đơn vị:

```text
start = T0 + floor((t - T0) / W) × W
end = start + W
```

Công thức mô tả cửa sổ thời lượng cố định của bài. Nếu dùng kiểu lịch như ngày/tháng theo vùng thời gian, cần quy tắc lịch và API tương ứng thay vì mặc định mọi khoảng đều là một số giây cố định.

### 4.3. Khi phù hợp

Tumbling phù hợp khi sản phẩm cần các kỳ rời nhau: số giao dịch mỗi năm phút, tổng sự kiện theo giờ hoặc một tập kỳ không chồng để đối chiếu.

Ưu điểm là kết quả dễ cộng theo những kỳ liền nhau khi metric có tính cộng được. Tuy nhiên, một đợt tăng mạnh trải qua biên 10:05 có thể bị chia giữa hai nhóm. Nếu muốn đo một khoảng nhìn lùi liên tục tại nhiều mốc, cần xem xét sliding.

## 5. Sliding: độ dài và bước trượt là hai tham số

### 5.1. Định nghĩa dùng trong bài

Trong bài, sliding là các cửa sổ thời lượng cố định L, có điểm bắt đầu cách nhau S và cùng anchor. Một số công cụ có thể dùng thuật ngữ hopping cho kiểu nhóm này; khi triển khai phải đọc đúng semantics công cụ.

Ví dụ L = 10 phút, S = 5 phút:

```text
[09:55, 10:05)
[10:00, 10:10)
[10:05, 10:15)
[10:10, 10:20)
[10:15, 10:25)
```

Các cửa sổ chồng nhau. Sự kiện 10:06 thuộc cả `[10:00, 10:10)` và `[10:05, 10:15)`.

### 5.2. Công thức membership

Một sự kiện t thuộc mọi cửa sổ có:

```text
start = T0 + k × S, với k là số nguyên
start <= t < start + L
```

Không chỉ lấy cửa sổ có start gần t nhất; như vậy sẽ bỏ membership của những cửa sổ chồng trước đó.

Trong ví dụ L bằng hai lần S, mỗi event thuộc đúng hai cửa sổ trên lưới thời gian đầy đủ. Với L/S không nguyên, số membership có thể khác nhau tùy vị trí của t; không mặc định luôn bằng phép chia làm tròn tùy ý. Nếu S lớn hơn L, giữa các cửa sổ có thể có khoảng không được bao phủ.

### 5.3. Không cộng các kết quả chồng nhau thành tổng duy nhất

Sliding phù hợp để quan sát xu hướng hoặc một khoảng nhìn lùi tại các mốc cố định. Nhưng cùng một sự kiện góp vào nhiều dòng kết quả.

Nếu cộng SUM của các sliding window chồng nhau rồi gọi là tổng giao dịch duy nhất trong toàn khoảng, dữ liệu sẽ bị đếm lặp. Cần chọn một cửa sổ đúng câu hỏi hoặc tính lại trên event duy nhất/phân đoạn không chồng phù hợp.

### 5.4. Step nhỏ làm tăng nhịp và khối lượng kết quả

Giữ L = 10 phút nhưng đổi S từ 5 phút xuống 1 phút làm kết quả được xác định tại nhiều mốc hơn và tăng số membership. Nó không tự làm dữ liệu nguồn đến nhanh hơn hoặc giải quyết late event.

Tỷ lệ L/S giúp hình dung mức fan-out trong trường hợp phù hợp, nhưng chi phí thực còn phụ thuộc thuật toán, state, key skew và sink. Không suy rằng chi phí hạ tầng luôn tăng tuyến tính đúng bằng tỷ lệ đó.

## 6. Session: biên được tạo từ hoạt động

### 6.1. Session không có anchor cố định

Session nhóm những hoạt động gần nhau của cùng key. Biên được suy ra từ dữ liệu, thay vì luôn bắt đầu ở phút 00, 05 hay 10.

Cần xác định gap G: khoảng im lặng dùng để tách phiên. G là một quyết định sản phẩm về cách hiểu “cùng đợt hoạt động”, không chỉ là một tham số kỹ thuật.

### 6.2. Quy tắc khoảng cách của bài

Để tránh mơ hồ tại biên, bộ ví dụ dùng quy tắc:

```text
Cùng key, sắp theo event time.
Hai hoạt động liên tiếp nối cùng session nếu khoảng cách < G.
Khoảng cách đúng bằng G tạo session mới.
G = 4 phút.
```

Có thể hình dung mỗi sự kiện t tạo khoảng `[t, t + G)`. Các khoảng có phần giao nhau được hợp nhất; chỉ chạm biên không hợp nhất theo quy tắc của bài.

Session kết quả có start là event time đầu tiên, last_event_at là event time cuối và end = last_event_at + G. End biểu diễn biên thời gian im lặng đang dùng, không phải một sự kiện có thật hoặc thời điểm khách đã thanh toán xong.

Một công cụ khác có thể định nghĩa điều kiện bằng G khác đi. Khi triển khai, phải kiểm chứng riêng ca đúng biên; không suy quy tắc ví dụ là mặc định mọi engine.

### 6.3. Session có thể nối dây chuyền

Các sự kiện 10:01, 10:04 và 10:06 cùng key có khoảng cách liên tiếp 3 và 2 phút, nên cùng một session với G = 4 phút. Tổng thời gian từ đầu đến cuối là 5 phút, lớn hơn G nhưng vẫn hợp lệ.

Gap không phải giới hạn tổng độ dài session. Một key liên tục có hoạt động cách nhau dưới G có thể giữ phiên rất lâu. Nếu sản phẩm muốn giới hạn thời lượng tối đa, phải thêm quy tắc và đặt tên rõ cho biến thể đó.

### 6.4. Sự kiện đến muộn có thể hợp nhất hai session

Trước khi có sự kiện ở giữa, 10:06 và 10:12 có thể thuộc hai session khác nhau. Một event 10:09 đến muộn tạo hai khoảng cách 3 phút và nối hai nhóm, nếu state/chính sách còn cho phép.

Kết quả không chỉ tăng amount của một dòng: hai session cũ có thể phải được thay bằng một session mới với start/end khác. Sink và consumer phải hiểu cập nhật/hợp nhất, không chỉ append mọi bản tổng hợp rồi cộng.
## 7. Bộ dữ liệu tự chứa

### 7.1. Quy ước của tình huống

Dữ liệu dưới đây là giả định học tập, không phải kết quả đo một hệ thống thật. Có một nguồn, một scope, customer A và B. Mỗi event logic là một giao dịch được chấp nhận độc lập, có amount cộng được cho chỉ tiêu “giá trị giao dịch được chấp nhận”. Không có update, refund, delete, nhiều currency hoặc ảnh trạng thái trong bộ này.

Event ID là duy nhất trong nguồn. Delivery lặp cùng ID và nội dung không tạo giao dịch mới. Mọi thời điểm trong bảng là ngày 15/06/2026 theo offset +07:00; amount là VND nguyên.

Các phép tính tham chiếu dùng event time, key customer_id và toàn bộ event logic hợp lệ. Chúng mô tả kết quả sau khi biết đủ bộ dữ liệu hữu hạn, không khẳng định luồng live đã đóng tất cả cửa sổ ngay khi nhận dòng cuối.

### 7.2. Lịch tiếp nhận

| Delivery | Event ID | Customer | Event time | Ingested time | Amount |
|---|---|---|---|---|---:|
| D1 | E1 | A | 10:01:00 | 10:01:05 | 100000 |
| D2 | E2 | A | 10:04:00 | 10:04:05 | 200000 |
| D3 | E3 | B | 10:05:00 | 10:05:04 | 50000 |
| D4 | E4 | A | 10:06:00 | 10:06:02 | 150000 |
| D5 | E5 | B | 10:09:00 | 10:09:01 | 70000 |
| D6 | E6 | A | 10:12:00 | 10:12:02 | 80000 |
| D7 | E7 | A | 10:09:00 | 10:13:00 | 120000 |
| D8 | E2 | A | 10:04:00 | 10:13:05 | 200000 |
| D9 | E8 | A | 10:16:00 | 10:16:03 | 90000 |

D7 đến lệch thứ tự event time. D8 là retry của E2 với nội dung logic không đổi. Raw có thể giữ chín delivery, nhưng phép tổng hợp của bài nhận tám event logic sau dedup.

Tổng kiểm tra trên event duy nhất:

```text
A: 6 event, tổng 740000 VND
B: 2 event, tổng 120000 VND
Toàn bộ: 8 event, tổng 860000 VND
```

### 7.3. Thứ tự event time sau dedup

```text
A: 10:01 E1 → 10:04 E2 → 10:06 E4 → 10:09 E7 → 10:12 E6 → 10:16 E8
B: 10:05 E3 → 10:09 E5
```

Hai event E5 và E7 cùng event time 10:09 nhưng khác ID, khác customer và là hai giao dịch hợp lệ. Không dedup theo timestamp.

## 8. Tính tumbling năm phút

### 8.1. Định nghĩa cửa sổ

Dùng W = 5 phút, anchor tại các mốc phút chia hết cho 5 và biên `[start, end)`. Vì vậy E3 đúng 10:05 không thuộc cửa sổ kết thúc 10:05.

### 8.2. Kết quả tham chiếu

Bảng ghi 0 cho nhóm không có sự kiện để dễ đối chiếu; một engine có thể không tự sinh dòng cho nhóm rỗng.

| Cửa sổ | Count A | Amount A | Count B | Amount B | Tổng amount |
|---|---:|---:|---:|---:|---:|
| [10:00, 10:05) | 2 | 300000 | 0 | 0 | 300000 |
| [10:05, 10:10) | 2 | 270000 | 2 | 120000 | 390000 |
| [10:10, 10:15) | 1 | 80000 | 0 | 0 | 80000 |
| [10:15, 10:20) | 1 | 90000 | 0 | 0 | 90000 |

Mọi amount trong bảng là VND. Tổng các kỳ không chồng là 860000 VND, đúng tổng event duy nhất. Tổng COUNT của A và B qua các kỳ là tám.

### 8.3. E7 và retry tác động thế nào

E7 có event time 10:09, nên bổ sung 120000 vào nhóm A của `[10:05, 10:10)`, nếu chính sách late event còn cho phép. Nó không thuộc kỳ 10:10–10:15 chỉ vì ingest lúc 10:13.

Retry E2 không làm nhóm `[10:00, 10:05)` tăng từ 300000 lên 500000. Dedup phải được hiện thực đúng phạm vi và semantics, không chỉ được nêu trong mô tả.

## 9. Tính sliding mười phút, bước năm phút

### 9.1. Không bỏ cửa sổ bắt đầu trước sự kiện đầu tiên

Dùng L = 10 phút, S = 5 phút, cùng lưới anchor. Sự kiện 10:01 thuộc cả `[09:55, 10:05)` và `[10:00, 10:10)`.

Bộ kết quả tham chiếu bên dưới liệt kê mọi cửa sổ có ít nhất một event trong bộ dữ liệu, kể cả cửa sổ bắt đầu 09:55. Nếu sản phẩm chủ động chỉ lấy window start từ 10:00 trở đi, đó là một phạm vi đầu ra khác và phải ghi rõ.

### 9.2. Kết quả tham chiếu

| Cửa sổ | Count A | Amount A | Count B | Amount B | Tổng amount |
|---|---:|---:|---:|---:|---:|
| [09:55, 10:05) | 2 | 300000 | 0 | 0 | 300000 |
| [10:00, 10:10) | 4 | 570000 | 2 | 120000 | 690000 |
| [10:05, 10:15) | 3 | 350000 | 2 | 120000 | 470000 |
| [10:10, 10:20) | 2 | 170000 | 0 | 0 | 170000 |
| [10:15, 10:25) | 1 | 90000 | 0 | 0 | 90000 |

Ví dụ nhóm A của `[10:05, 10:15)` gồm E4 150000, E7 120000 và E6 80000, tổng 350000 VND.

### 9.3. Tổng các dòng không phải tổng giao dịch duy nhất

Tổng amount của năm cửa sổ là 1720000 VND, bằng hai lần 860000. Tổng membership là 16, bằng hai lần tám event.

Đây là kết quả đúng của định nghĩa L = 2 × S trên đầy đủ các cửa sổ có dữ liệu, không phải lỗi duplicate delivery. Mỗi event logic cố ý xuất hiện trong hai cửa sổ.

Nếu D8 chưa được dedup, E2 còn bị cộng thêm vào hai cửa sổ mà nó thuộc. Cần phân biệt sự chồng lấn có chủ đích của sliding với xử lý lặp không mong muốn.

## 10. Tính session với gap bốn phút

### 10.1. Session theo từng customer

Dùng quy tắc khoảng cách liên tiếp nhỏ hơn bốn phút thì nối; đúng bốn phút thì tách. Kết quả tham chiếu:

| Customer | Start | Last event | End = last + 4 phút | Event | Count | Amount, VND |
|---|---|---|---|---|---:|---:|
| A | 10:01 | 10:12 | 10:16 | E1, E2, E4, E7, E6 | 5 | 650000 |
| A | 10:16 | 10:16 | 10:20 | E8 | 1 | 90000 |
| B | 10:05 | 10:05 | 10:09 | E3 | 1 | 50000 |
| B | 10:09 | 10:09 | 10:13 | E5 | 1 | 70000 |

Hai event của B cách nhau đúng bốn phút nên là hai session. E8 của A cũng cách E6 đúng bốn phút nên không nối vào session trước, dù start của phiên mới bằng end của phiên trước.

Tổng amount các session là 860000 VND. Trong định nghĩa session của bộ dữ liệu này, mỗi event hợp lệ thuộc một phiên của key tương ứng.

### 10.2. Trước khi E7 tới

Nếu mới có D1 tới D6, nhóm A có hai session tạm:

```text
[10:01, 10:10): E1, E2, E4; 3 event; 450000 VND
[10:12, 10:16): E6; 1 event; 80000 VND
```

E7 ở 10:09 tạo khoảng `[10:09, 10:13)`, giao với cả hai khoảng trên. Nếu được tiếp nhận vào state, nó hợp nhất chúng thành:

```text
[10:01, 10:16): E1, E2, E4, E7, E6; 5 event; 650000 VND
```

Không chỉ cập nhật phiên thứ nhất thành 570000 rồi để phiên thứ hai tồn tại như một phiên độc lập. Điều đó bỏ qua việc bridge đã thay định nghĩa nhóm.

### 10.3. Session end không phải thời điểm công bố

Session A có end 10:16 không nghĩa phải xuất kết quả cuối vào đúng 10:16 theo đồng hồ máy xử lý. Cần tiến độ event time, chính sách late event, state retention và cơ chế phát kết quả tương ứng.

Tương tự, first event 10:01 và last event 10:12 không chứng minh người dùng liên tục thao tác trong 11 phút. Session chỉ diễn tả cách nhóm các loại event đã chọn theo gap của sản phẩm.

## 11. Kết quả tạm, watermark và chính sách dữ liệu muộn

### 11.1. Watermark là thành phần của chính sách tiến độ

Kết quả tham chiếu dùng đủ bộ hữu hạn. Trong luồng đang chạy, không biết chắc mọi event cũ đã đến chỉ vì đã thấy một event mới.

Watermark có thể được engine dùng để quyết định tiến độ event time và các hành động như phát kết quả/giải phóng state theo cấu hình. Nó không tự bảo đảm nguồn không bao giờ phát một sự kiện cũ hơn.

Cần phân biệt: điều kiện kích hoạt xuất kết quả, khoảng còn cho phép sửa kết quả và thời điểm dọn state. Các khái niệm này có thể liên quan nhưng không nhất thiết là cùng một tham số hoặc cùng một mốc trong mọi engine.

### 11.2. Một mô hình minh họa cụ thể

Để tự tính, xét chính sách giả định cho một scope đầu vào, không phải mặc định của Spark hay công cụ khác:

```text
M = event time lớn nhất đã được xác nhận hợp lệ trong scope
Wm = M - D, không giảm qua thời gian
D = 5 phút trong nhánh chính

Khi nhận event:
  kiểm tra schema/thời gian và dedup
  event có event_time < Wm hiện tại đi đường quá muộn, không vào aggregate trực tiếp
  event còn lại được bổ sung vào aggregate/state
  cập nhật M và Wm theo chính sách

Trong mô hình này, cửa sổ có end <= Wm đủ điều kiện kết thúc ở đường xử lý chính.
Raw vẫn giữ event theo chính sách riêng để điều tra hoặc correction.
```

Điều kiện đúng bằng Wm được chấp nhận trong mô hình này. Việc áp watermark, cập nhật theo batch, output và cleanup của engine thật cần được kiểm chứng riêng; không chuyển mã giả thành khẳng định API.

### 11.3. E7 với D = 5 phút

Sau D6, M = 10:12 và Wm = 10:07. E7 có event time 10:09, không nhỏ hơn Wm, nên được nhận vào aggregate theo mô hình.

Session A đầu có end tạm 10:10, còn lớn hơn Wm 10:07, nên chưa bị kết thúc theo điều kiện này. State hai session còn đó để E7 tạo bridge.

E7 đến lệch thứ tự và có độ trễ tiếp nhận bốn phút, nhưng chưa vượt chính sách watermark năm phút trong tình huống cụ thể. “Đến muộn theo đồng hồ” và “bị chính sách coi là quá muộn” không phải hai cách nói thay thế nhau.

### 11.4. Nhánh khác với D = 2 phút

Đây là nhánh độc lập, không cộng kết quả vào nhánh D = 5. Sau D6, Wm = 10:10. Khi E7 ở 10:09 tới, nó nhỏ hơn watermark hiện tại nên đi đường quá muộn của mô hình.

Session A đầu có end 10:10 đã đủ điều kiện kết thúc theo chính sách. Nếu không có đường correction/khôi phục state, bridge không được áp vào các kết quả trực tiếp đó.

Chỉ tiêu đường aggregate trực tiếp có thể thiếu 120000 VND của E7 so với tham chiếu đầy đủ. Việc hệ thống tuân thủ chính sách không tự nghĩa số liệu đã đủ toàn bộ nghiệp vụ. Cần giữ dấu vết quá muộn, owner và cách xử lý phần thiếu theo hợp đồng.

Một engine khác có thể quyết định lateness theo từng window còn mở hoặc có grace period riêng. Quy tắc loại mọi event có time nhỏ hơn Wm là lựa chọn minh họa đã nêu, không phải luật chung cho mọi cửa sổ.

### 11.5. Nhận D9 chưa đóng mọi cửa sổ

Ở nhánh D = 5, sau E8 tại 10:16, M = 10:16 và Wm = 10:11. Tumbling kết thúc 10:10 đã đủ điều kiện theo mô hình, nhưng session A kết thúc 10:16 và sliding kết thúc 10:25 chưa đủ điều kiện.

Không dùng giờ máy đang là 10:30 để tự kết luận watermark đã vượt 10:25, vì mô hình trên chỉ tiến theo M. Khi nguồn im lặng, watermark có thể không tự tiến theo đồng hồ nếu không có cơ chế khác.

Với input hữu hạn được xác nhận đã kết thúc theo cơ chế engine hỗ trợ, có thể hoàn tất kết quả cuối theo semantics đó. Với luồng live, cần chính sách idle/heartbeat/completeness rõ; không bịa thêm event nghiệp vụ chỉ để đẩy watermark.

## 12. Thiết kế đầu ra cho kết quả thay đổi

### 12.1. Chọn nghĩa của mỗi dòng kết quả

Một dòng có thể là ảnh tổng hợp mới nhất, một delta so với lần trước hoặc một bản ghi trong changelog. Consumer phải biết đang nhận kiểu nào.

Nếu lần đầu tổng là 150000 và lần sau ảnh tổng mới là 270000, append rồi SUM cả hai sẽ thành 420000 dù giá trị đúng hiện hành chỉ 270000. Cách ghi đích phải phù hợp với chế độ cập nhật, không chỉ với khả năng xuất dữ liệu của engine.

### 12.2. Khóa cho cửa sổ cố định

Có thể thiết kế khóa logic gồm:

```text
metric_id
window_definition_version
business key theo phạm vi nguồn/tenant cần thiết
window_start
window_end
```

Version định nghĩa window cần gắn với loại window, L/W, S, anchor, trường thời gian và chính sách liên quan. Đổi từ event time sang processing time hoặc đổi anchor mà vẫn ghi vào cùng nghĩa cũ có thể trộn hai sản phẩm khác nhau.

Dữ liệu đi kèm có thể gồm count, sum, revision, trạng thái provisional/final theo chính sách, thời điểm cập nhật và phạm vi nguồn. Các trường đó phải có định nghĩa, không tự tạo cờ FINAL chỉ vì đã ghi sink thành công.

### 12.3. Session merge cần thay thế nhóm cũ

Trước E7, có hai ảnh session A: 450000 và 80000. Sau E7, phải biểu diễn một nhóm hợp nhất 650000, đồng thời các ảnh cũ không còn là hai session hiện hành độc lập.

Nếu chỉ append dòng mới theo `(customer, start, end)` và giữ hai dòng cũ như current, tổng sẽ thành `450000 + 80000 + 650000 = 1180000 VND` cho phần hoạt động này, sai so với 650000.

Các hướng hiện thực có thể là changelog có retraction/delete và upsert, một projection biết lineage/phiên bản session hoặc chỉ công bố tập đã chốt theo hợp đồng phù hợp. Phải xác minh năng lực engine và sink cụ thể.

Một session ID tự cấp cũng cần quy tắc khi merge. Có thể cần quan hệ ID cũ → ID mới hoặc một tập phiên bản; không coi start/end luôn bất biến ngay khi sự kiện đầu tiên tới.

### 12.4. Cập nhật đích phải chịu được retry

Nếu engine ghi thành công rồi chết trước khi lưu tiến độ, một bản cập nhật tổng hợp có thể được gửi lại. Upsert/revision, operation identity hoặc giao thức commit phù hợp cần ngăn tạo thêm hiệu ứng ngoài hợp đồng.

Bảo đảm của phần tính toán không tự bao phủ mọi tác vụ append bên ngoài. Với delta, gửi lại cùng phép cộng đặc biệt dễ nhân tổng nếu thiếu danh tính cập nhật và cơ chế chống lặp ở đích.
## 13. Phép tổng hợp và đối soát membership

### 13.1. Không phải metric nào cũng cộng được qua cửa sổ

SUM amount của các tumbling không chồng có thể cộng thành tổng khoảng lớn hơn trong bộ dữ liệu có cùng đơn vị và semantics. Nhưng trung bình không được lấy trung bình của các trung bình nếu số event khác nhau; cần giữ SUM và COUNT tương ứng.

Distinct customer giữa hai cửa sổ cũng không bằng tổng distinct của từng cửa sổ nếu một customer xuất hiện ở cả hai. Với sliding, ngay SUM amount đã có membership chồng nên càng không được cộng các dòng như các kỳ độc lập.

Các phép xấp xỉ như distinct hoặc quantile cần nêu thuật toán/sai số theo công cụ được chọn. Không gắn nhãn “chính xác” chỉ vì window được tính đúng biên.

### 13.2. Đối chiếu cửa sổ cố định bằng định nghĩa membership

Một cách kiểm tra logic offline là dựng danh sách cửa sổ cần xuất và join với event đã dedup. SQL dưới mô tả ý tưởng, không tự tạo bảng nguồn hoặc danh sách cửa sổ:

```sql
SELECT
    e.customer_id,
    w.window_start,
    w.window_end,
    COUNT(*) AS event_count,
    SUM(e.amount_vnd) AS total_amount_vnd
FROM unique_events AS e
JOIN window_definitions AS w
  ON e.event_time >= w.window_start
 AND e.event_time <  w.window_end
WHERE w.definition_id = 'SLIDING_10M_STEP_5M_V1'
GROUP BY
    e.customer_id,
    w.window_start,
    w.window_end;
```

Trong bộ này chỉ có một scope nguồn. Khi có nhiều nguồn/tenant, phải giữ đủ khóa phạm vi ở input và GROUP BY. `unique_events` đã thỏa hợp đồng dedup; truy vấn không tự giải quyết xung đột cùng ID.

Đối soát cần dùng cùng anchor, timezone, độ chính xác timestamp và danh sách window. Nếu bên streaming có `[09:55, 10:05)` mà truy vấn chỉ dựng từ 10:00, chênh lệch không tự là lỗi tổng hợp.

### 13.3. Đối chiếu session theo khoảng cách liên tiếp

Với dữ liệu hữu hạn đầy đủ, có thể kiểm tra session của bài bằng quy trình:

```text
Cho từng customer trong đúng scope:
  sắp event duy nhất theo event_time
  bắt đầu session đầu
  với mỗi event kế tiếp:
    nếu event_time - previous_event_time >= 4 phút:
      bắt đầu session mới
    ngược lại:
      nối session hiện tại
  lấy start=min(event_time), last=max(event_time), end=last+4 phút
  tổng hợp count và amount từng nhóm
```

Đây là tham chiếu offline cho quy tắc `< G`, không phải thuật toán streaming bắt buộc phải lưu/sắp toàn bộ lịch sử. Trong streaming, engine có thể quản lý session state và merge theo cơ chế khác nhưng cần cho kết quả tương ứng khi đủ dữ kiện và cùng chính sách.

Nếu hai event cùng timestamp, cần giữ cả hai event ID khác nhau. Một thứ tự kỹ thuật ổn định có thể giúp tái lập việc xử lý, nhưng không biến timestamp thành danh tính sự kiện.

## 14. State, hiệu năng và giới hạn tài nguyên

### 14.1. State không chỉ gồm con số tổng

Pipeline có thể cần giữ:

- Aggregate của các cửa sổ còn có thể thay đổi.
- Ranh giới/session đang mở và metadata cần merge.
- Danh tính dedup theo phạm vi replay.
- Tiến độ nguồn, watermark và checkpoint của engine.
- Bản cập nhật chờ commit hoặc thông tin phục hồi theo thiết kế.

Một COUNT/SUM có thể chỉ cần state aggregate nhỏ cho mỗi nhóm, nhưng số key và số nhóm cùng hoạt động vẫn có thể rất lớn. Một phép aggregate cần giữ tập giá trị còn có chi phí khác.

### 14.2. Sliding tăng số nhóm cần quản lý

L dài, S nhỏ và thời hạn cho late event lớn thường làm nhiều window cùng tồn tại hoặc cùng cần sửa. Theo dõi số nhóm state, kích thước, thời gian checkpoint, khả năng phục hồi và lưu lượng ghi sink.

Đừng chỉ giảm step để có dashboard cập nhật thường xuyên hơn mà chưa đo tác động. Nếu sản phẩm cần nhịp hiển thị nhanh, phải xem cả nguồn, trigger, commit sink và cache; một step nhỏ không tự làm đầu cuối nhanh.

### 14.3. Session có thể kéo dài và tạo tải lệch

Một customer liên tục có event dưới gap có thể giữ session sống rất lâu. Với aggregate đơn giản, không nhất thiết phải giữ mọi event trong RAM, nhưng lifetime của nhóm, merge metadata và state liên quan vẫn cần được tính.

Một key nóng có thể tập trung công việc vào một miền thứ tự. Tách key ngẫu nhiên có thể làm hiệu năng tăng nhưng phá định nghĩa session theo customer. Nếu phải chia nhỏ rồi hợp nhất, cần thuật toán bảo toàn semantics và khả năng merge tương ứng.

Dynamic gap hoặc giới hạn session tối đa có thể là lựa chọn sản phẩm, nhưng tạo một định nghĩa khác. Không thay ngầm từ gap cố định sang biến thể đó để xử lý tài nguyên.

### 14.4. State retention phải khớp chính sách correction

Nếu hệ thống nói còn cho phép sửa window cũ nhưng state đã bị dọn và không có đường dựng lại, cam kết đó chưa được hiện thực.

Ngược lại, giữ mọi state vô hạn không phải giải pháp mặc định. Xác định khoảng sửa trực tiếp, đường correction/backfill và retention raw cần thiết, rồi đo khả năng phục hồi sau sự cố.

Thay window width, gap, key hoặc schema state có thể làm checkpoint cũ không còn tương thích. Dùng cơ chế chuyển đổi/khởi tạo được hỗ trợ và có phạm vi đối soát, không sửa file state để thử cho tiến trình chạy.

## 15. Chọn thiết kế theo sản phẩm

| Nhu cầu | Lựa chọn để xem xét | Điều phải nói rõ |
|---|---|---|
| Các kỳ đều, rời nhau và dễ đối chiếu | Tumbling | Width, anchor, timezone và late policy |
| Quan sát một khoảng nhìn lùi tại nhiều mốc | Sliding | Length, step, phạm vi start và membership chồng |
| Nhóm từng đợt hoạt động của một thực thể | Session | Key, gap, điều kiện bằng gap và merge |
| Kết quả thay đổi ngay khi có dữ kiện | Output cập nhật/changelog phù hợp | Ảnh hay delta, khóa, revision và chống lặp |
| Chỉ muốn xuất khi đủ điều kiện chốt | Đường công bố theo điều kiện hoàn tất | Điều kiện event-time/completeness và cách sửa ngoại lệ |
| Cần sửa lịch sử rất muộn | Correction/backfill có quản trị | Raw đủ, phạm vi dựng lại và consumer nhận phiên bản mới |

Một sản phẩm có thể dùng nhiều loại window cho các câu hỏi khác nhau. Ví dụ kỳ tumbling để đối chiếu và sliding để theo dõi xu hướng. Cần metric_id/định nghĩa riêng để người dùng không cộng hai sản phẩm như hai tập dữ liệu không giao nhau.

Khi yêu cầu còn mơ hồ như “session hết sau bốn phút”, hãy viết các ví dụ ở biên: event cách đúng bốn phút có nối không, late event có thể merge không, end là last event hay last + gap, và khi nào được công bố. Ví dụ cụ thể thường làm rõ quyết định hơn một tên tham số.

## 16. Phối hợp Spark, dbt, lakehouse và DataOps

### 16.1. Triển khai bằng engine có semantics đã kiểm chứng

Trước khi ánh xạ thiết kế sang Spark hoặc engine khác, xác minh hỗ trợ của phiên bản/chế độ chạy: loại window, watermark, session merge, cách phát cập nhật và năng lực sink.

Một API nhận được các tham số không tự chứng minh mọi tổ hợp đều hỗ trợ cùng semantics. Dùng tài liệu/cơ chế của nền tảng đang triển khai và các ca biên của hợp đồng để kiểm tra.

Bài này không đưa cú pháp engine cụ thể nhằm giữ ví dụ logic độc lập. Các bảng tham chiếu là dữ liệu kiểm chứng mong đợi khi hiện thực, không phải kết quả benchmark hoặc tuyên bố đã chạy code.

### 16.2. Lakehouse giữ đúng ảnh hiện hành hoặc changelog

Nếu ghi ảnh aggregate hiện hành, đích cần upsert/thay thế phù hợp và điều phối revision để bản cập nhật cũ không ghi đè bản mới. Nếu ghi changelog, consumer phải đọc được insert/update/delete/retraction theo hợp đồng.

Đặc biệt với session merge, bảng append chỉ chứa mọi ảnh từng phát cần thêm logic xác định tập session hiện hành. Không đọc trực tiếp tất cả ảnh rồi SUM.

Commit nhiều bảng hoặc nhiều metric không tự tạo một phiên bản sản phẩm nhất quán. Nếu công bố cùng phạm vi, cần metadata/manifest hoặc cơ chế phiên bản phù hợp với thiết kế.

### 16.3. dbt và biến đổi tiếp theo

Mô hình dbt cần biết input là event duy nhất, ảnh aggregate hiện hành hay changelog. Một mô hình incremental append mọi ảnh cập nhật sẽ cộng trùng nếu không có quy tắc hợp nhất.

Với backfill hoặc correction, chọn phạm vi thay đổi từ metadata/commit/khóa window phù hợp, không chỉ lọc `window_start` lớn hơn lần chạy trước. Window start cũ vẫn có thể vừa nhận một kết quả sửa.

Không cộng các sliding window chồng nhau để dựng tổng ngày rồi cho rằng dbt đã khử trùng. Tổng ngày cần dữ liệu gốc hoặc các phân đoạn/mô hình có semantics phù hợp.

### 16.4. Giám sát tiến độ và chất lượng

Theo dõi input rate, event-time delay, duplicate, quá muộn, xung đột ID, số cửa sổ/session mở, merge count, state size, watermark, commit sink và tuổi phần pending.

Đặt sự kiện đổi cấu hình, restart, backfill và thay phiên bản định nghĩa cạnh các chỉ số. Watermark nhảy do một timestamp tương lai sai có thể làm state bị kết thúc sớm theo chính sách; cần kiểm tra timestamp trước khi dùng nó để tiến watermark.

Khi có nhiều partition/nguồn, không mặc định lấy event time lớn nhất của nguồn nhanh làm bằng chứng mọi nguồn đã đủ. Cơ chế kết hợp watermark và xử lý partition idle phải tương thích với bảo đảm, phạm vi dữ liệu và yêu cầu sản phẩm.

### 16.5. Lineage và điều phối

Lưu phiên bản định nghĩa window, key, trường thời gian, anchor/gap, late policy, input scope và phiên bản biến đổi. Như vậy một dòng tổng có thể được giải thích từ event nào và quy tắc nào.

Bộ điều phối cần tránh hai run live/backfill ghi cùng phạm vi mà không có cơ chế phối hợp. Khi dựng lại lịch sử, quy định cách thay phiên bản đầu ra và thông báo consumer đã dùng kết quả cũ.

Một run hoàn tất về mặt tác vụ không tự nghĩa dữ liệu nghiệp vụ đầy đủ. Nếu có event quá muộn hoặc pending, trạng thái sản phẩm phải phản ánh đúng ảnh hưởng đó.

## 17. Bộ tình huống nghiệm thu

Dùng dữ liệu tổng hợp và tài nguyên thử có phạm vi rõ. Mỗi ca cần input, cấu hình thời gian, lịch delivery, kỳ vọng và cách đưa môi trường thử về trạng thái ban đầu.

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Event đúng start/end tumbling | Start được nhận, end thuộc kỳ kế tiếp theo quy tắc của bài |
| Sliding có window bắt đầu trước event đầu | Không bỏ membership nếu phạm vi sản phẩm có window đó |
| L không chia hết cho S | Membership theo bất đẳng thức, không dùng hệ số làm tròn tùy ý |
| Retry cùng event ID | Không tạo thêm giao dịch trong aggregate |
| Hai ID khác cùng timestamp | Cả hai vẫn được tính nếu hợp lệ |
| Session gap nhỏ hơn/đúng/lớn hơn G | Quy tắc biên được hiện thực và nhất quán với tham chiếu |
| Event muộn nối hai session | Kết quả cũ được thay/retract đúng, không để ba nhóm current |
| Event vượt chính sách lateness | Có dấu vết, phạm vi ảnh hưởng và đường correction theo hợp đồng |
| Nguồn im lặng | Không tự coi clock processing là watermark event time |
| Một partition nhanh, một partition chậm | Không chốt dữ liệu bắt buộc từ tiến độ nguồn nhanh nhất |
| Sink commit rồi worker restart | Retry cập nhật không nhân tổng hoặc sinh phiên current trùng |
| Backfill sửa một window start cũ | Incremental downstream nhận được bản sửa |
| Đổi anchor/gap/field thời gian | Có version/cutover rõ, không trộn nghĩa cũ và mới |
| Session rất dài hoặc key rất nóng | State, checkpoint và recovery đáp ứng giới hạn được đặt |

Với bộ dữ liệu tham chiếu, kiểm tra số event duy nhất là tám và tổng là 860000 VND. Tumbling và session không chồng trong định nghĩa này bảo toàn tổng; sliding L = 10, S = 5 trên đầy đủ window có dữ liệu tạo tổng membership amount 1720000 VND.

Các kỳ vọng đó là phép tính của bộ giả định. Kiểm thử thực tế cần được thực hiện ở bước triển khai; kết quả hữu hạn không thay bảo đảm của engine hoặc chứng minh mọi lịch concurrency đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Biên tumbling

Một event có time đúng 10:05:00. Với window năm phút ở bộ dữ liệu, nó thuộc `[10:00, 10:05)` hay `[10:05, 10:10)`? Vì sao không dùng điều kiện bao gồm cả hai đầu?

Tính tổng của `[10:05, 10:10)` cho A, B và toàn bộ sau khi nhận đủ event duy nhất.

### Bài 2: Membership sliding

Với L = 10 phút, S = 5 phút, E4 ở 10:06 thuộc những window nào? E1 ở 10:01 có thuộc cửa sổ bắt đầu 09:55 không?

Tổng sliding amount của toàn bộ bảng là bao nhiêu? Vì sao con số lớn hơn tổng event duy nhất mà không tự nghĩa dữ liệu bị retry sai?

### Bài 3: Retry và số đếm

Có chín delivery nhưng chỉ tám event logic. Nếu bỏ dedup, retry E2 tăng amount bao nhiêu ở một tumbling window và bao nhiêu trên tổng membership sliding?

Nếu hai ID khác nhau cùng timestamp 10:09 thì có được gộp thành một event không?

### Bài 4: Biên session

G = 4 phút, nối khi khoảng cách nhỏ hơn G. Vì sao hai event B ở 10:05 và 10:09 không cùng session? Vì sao chuỗi A từ 10:01 tới 10:12 lại có thể cùng session dù dài hơn bốn phút?

Nếu sản phẩm đổi quy tắc sang khoảng cách không quá G, kết quả session nào của bộ dữ liệu có thể thay đổi?

### Bài 5: Bridge đến muộn

Trước E7, hai session A tạm có start/end và amount như thế nào? Sau E7, nhóm hợp nhất có giá trị gì?

Một sink append dòng 650000 rồi vẫn coi hai dòng cũ 450000 và 80000 là current sẽ báo tổng bao nhiêu cho phần này? Cần semantics đầu ra nào để tránh lỗi?

### Bài 6: Hai watermark policy

Sau D6, max event time là 10:12. Với D = 5 phút, watermark là gì và E7 10:09 có được nhận theo mô hình không? Với D = 2 phút thì sao?

Sau D9 với D = 5, watermark là bao nhiêu? Session A end 10:16 và sliding end 10:25 đã đủ điều kiện kết thúc theo mô hình chưa?

### Bài 7: Chọn loại cửa sổ và downstream

Sản phẩm thứ nhất cần các kỳ năm phút không chồng để đối chiếu; sản phẩm thứ hai cần tổng mười phút tại mỗi mốc năm phút; sản phẩm thứ ba cần nhóm hoạt động liên tiếp theo khách.

Chọn loại window và nêu ít nhất ba quyết định ngoài tên loại window. Một mô hình dbt cộng mọi ảnh tổng hợp append hoặc cộng mọi sliding window thành tổng ngày có thể sai thế nào?

## 19. Gợi ý tự đối chiếu

**Bài 1:** Event đúng 10:05 thuộc `[10:05, 10:10)`. Biên nửa mở tránh tính hai lần ở điểm chạm. Nhóm này có A = E4 150000 + E7 120000 = 270000; B = E3 50000 + E5 70000 = 120000; toàn bộ 390000 VND.

**Bài 2:** E4 thuộc `[10:00, 10:10)` và `[10:05, 10:15)`. E1 thuộc cả `[09:55, 10:05)` và `[10:00, 10:10)` trên phạm vi đầy đủ của bài. Tổng membership amount là 1720000 VND, gấp hai vì mỗi event thuộc hai cửa sổ. Đây là chồng lấn theo định nghĩa; duplicate delivery là một lỗi riêng nếu không dedup.

**Bài 3:** Retry E2 thêm sai 200000 VND vào tumbling `[10:00, 10:05)`. Trên sliding đầy đủ, nó thêm sai 200000 vào mỗi hai cửa sổ mà E2 thuộc, tổng thêm 400000 VND. Hai ID khác có cùng timestamp vẫn là hai event nếu hợp đồng xác nhận chúng độc lập; timestamp không là event key.

**Bài 4:** B cách đúng G nên tách theo quy tắc `< G`. Chuỗi A có các khoảng liên tiếp 3, 2, 3, 3 phút nên nối dây chuyền, dù tổng thời gian dài 11 phút. Nếu đổi thành `<= G`, hai session B sẽ nối và event A ở 10:16 sẽ nối với chuỗi trước. Khi đó bộ này có một session cho A và một cho B, là một định nghĩa khác cần version/kiểm chứng lại.

**Bài 5:** Trước E7 là `[10:01, 10:10)` tổng 450000 và `[10:12, 10:16)` tổng 80000. E7 120000 nối thành `[10:01, 10:16)` tổng 650000, năm event. Giữ cả ba dòng như current tạo 1180000 VND, sai. Cần retraction/delete và upsert hoặc một cơ chế phiên bản/projection chỉ chọn tập session hiện hành theo hợp đồng được engine/sink hỗ trợ.

**Bài 6:** D = 5 cho Wm 10:07, E7 10:09 được nhận và có thể merge state còn giữ. D = 2 cho Wm 10:10, E7 nhỏ hơn Wm nên đi đường quá muộn của mô hình. Sau D9 với D = 5, Wm là 10:11; end 10:16 và 10:25 còn lớn hơn Wm, chưa đủ điều kiện kết thúc theo quy tắc này. Nhận dòng cuối của bảng minh họa không tự đóng mọi window trong luồng live.

**Bài 7:** Lần lượt xem xét tumbling, sliding và session. Cần xác định key, event-time field, anchor/width hoặc length/step/gap, quy tắc biên, dedup, late policy, cách cập nhật sink và điều kiện công bố. Append mọi ảnh tổng hợp rồi SUM có thể cộng cùng giá trị qua nhiều revision; cộng sliding chồng nhau có thể tính một giao dịch nhiều lần. Downstream phải biết input là event, ảnh current hay changelog và dùng mô hình phù hợp.

## 20. Ghi nhớ

Tumbling tạo kỳ cố định không chồng, sliding tạo các khoảng nhìn theo lưới có thể chồng, session nhóm theo khoảng cách hoạt động của từng key. Width, step, gap, anchor và quy tắc biên đều là một phần của định nghĩa sản phẩm.

Kết quả đúng còn phụ thuộc event identity, thời gian nghiệp vụ, dữ liệu muộn, state và cách ghi đích. Giữ bộ tham chiếu có event đúng biên, retry và bridge muộn để kiểm chứng rằng cửa sổ được tính đúng và các bản cập nhật được công bố đúng nghĩa.