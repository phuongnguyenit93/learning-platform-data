# Thiết kế tổng hợp theo cửa sổ và cập nhật kết quả

Một phép tổng hợp streaming thường tạo nhiều phiên bản kết quả cho cùng một khoảng thời gian. Kết quả đầu có thể xuất hiện khi dữ liệu còn chưa đầy đủ; sự kiện đến sau có thể làm tổng thay đổi; một lần đối soát lịch sử có thể bổ sung dữ liệu mà đường trực tuyến không còn nhận.

Thiết kế vì thế cần xác định cả phép tính và giao thức cập nhật. Nếu tổng bên trong được tính đúng nhưng sink cộng mọi bản snapshot, dashboard vẫn có thể sai. Nếu kết quả đã đóng được coi là bất biến trong khi hợp đồng cho phép sửa sau đó, dữ liệu muộn sẽ không có đường đi rõ ràng.

Bài học xây dựng một metric từ định nghĩa nghiệp vụ, chọn cửa sổ, quản lý state và thiết kế cách công bố kết quả. Ví dụ dùng dữ liệu học tập, không phụ thuộc một engine hoặc phiên bản công cụ cụ thể.

## 1. Định nghĩa metric trước khi chọn cửa sổ

Một yêu cầu như “tổng tiền năm phút gần nhất” còn thiếu nhiều quyết định:

- Tính giao dịch đã ghi nhận, đơn hàng tạo mới hay trạng thái hiện tại của đơn hàng?
- Dùng event time nghiệp vụ hay thời gian operator nhận bản ghi?
- Nhóm theo cửa hàng, sản phẩm, tenant hay một tổ hợp khác?
- Hai lần giao cùng Event ID được tính một hay hai lần?
- Khoảng thời gian là cửa sổ cố định, cửa sổ trượt hay một truy vấn nhìn lại từ hiện tại?
- Dữ liệu muộn có sửa kết quả không và sửa trong bao lâu?
- Kết quả được công bố là tạm thời, hoàn tất theo chính sách hay đã đối soát?

### 1.1. Một hợp đồng metric minh họa

Bài dùng metric cho các sự kiện thanh toán hợp lệ:

```text
Đơn vị ghi nhận:
    một sự kiện logic có danh tính (source, event_id)

Khóa nhóm:
    merchant_id

Trục thời gian:
    event_at, theo UTC

Phép tính:
    payment_count = số sự kiện thanh toán duy nhất
    amount_sum = tổng amount của các sự kiện đó
    average_amount = amount_sum / payment_count nếu count > 0
    customer_count = số customer_id khác nhau trong cửa sổ

Bản sao:
    cùng danh tính, cùng nội dung nghiệp vụ không tạo tác động thêm
```

`payment_count` không tự bằng số đơn hàng, số khách hàng hoặc số lần giao tới consumer. Các khái niệm này cần tên khác nếu được dùng trong báo cáo.

Mọi `amount` trong bộ dữ liệu bài học dùng cùng một đơn vị số tiền giả định; không gán tên loại tiền. Hệ thống thực cần tách đơn vị/loại tiền trong khóa nhóm hoặc có quy tắc chuyển đổi rõ, không cộng các đại lượng không cùng đơn vị.

### 1.2. Sự kiện, cập nhật và hoàn tiền cần mô hình riêng

Nếu nguồn phát các lần cập nhật cùng một giao dịch, không thể mặc định mỗi hàng là một khoản tiền mới. Cần xác định đó là ảnh trạng thái, sự kiện phát sinh độc lập hay điều chỉnh cho một sự kiện trước.

Nếu có hoàn tiền, metric có thể dùng một loại sự kiện riêng hoặc một đại lượng có dấu theo hợp đồng. Không tự đổi mọi cập nhật trạng thái hủy thành một phép trừ nếu không biết khoản nào đã được tính và danh tính điều chỉnh là gì.

Bộ dữ liệu trong bài chỉ có các sự kiện thanh toán với số tiền dương. Điều chỉnh do dữ liệu muộn là việc bổ sung sự kiện chưa được tính, không phải mô phỏng hoàn tiền.

## 2. Chọn loại cửa sổ theo câu hỏi nghiệp vụ

### 2.1. Cửa sổ cố định không chồng lấn

Tumbling window chia event time thành các khoảng có độ dài và mốc căn chỉnh cố định:

```text
[10:00, 10:05)
[10:05, 10:10)
[10:10, 10:15)
```

Dấu `[` gồm điểm đầu; dấu `)` không gồm điểm cuối. Một sự kiện đúng 10:05:00 thuộc cửa sổ thứ hai, không thuộc cả hai.

Cửa sổ này phù hợp khi người dùng muốn các ô thời gian tách rời, dễ đối soát và so sánh. Cần ghi rõ mốc căn chỉnh: “năm phút” không tự nói điểm đầu nằm ở phút nào.

### 2.2. Cửa sổ chồng lấn có bước trượt

Một cửa sổ dài năm phút, trượt mỗi một phút tạo nhiều khoảng chồng nhau. Sự kiện lúc 10:04:50 thuộc năm cửa sổ bắt đầu lúc 10:00, 10:01, 10:02, 10:03 và 10:04 theo cách căn chỉnh phút đang xét.

Điều này giúp tạo một chuỗi nhìn lại có độ cập nhật dày hơn, nhưng tăng số lần đóng góp của mỗi sự kiện vào state và đầu ra. Không cộng các tổng cửa sổ chồng lấn để suy ra tổng toàn kỳ, vì một sự kiện xuất hiện nhiều lần theo thiết kế.

Một truy vấn “năm phút gần nhất tính từ lúc xem dashboard” cũng cần định nghĩa mốc đánh giá và độ phân giải. Nó không tự tương đương với mọi cách tạo sliding window của một engine.

### 2.3. Cửa sổ phiên

Session window gom hoạt động theo khoảng gián đoạn cho phép. Ranh giới phụ thuộc dữ liệu, nên một sự kiện đến muộn có thể nối hai phiên trước đó nếu còn trong chính sách chấp nhận.

Ví dụ độc lập: dùng khoảng gián đoạn ba phút, có sự kiện lúc 10:00 và 10:05. Một sự kiện bổ sung lúc 10:02:30 tạo cầu nối giữa chúng theo quy tắc gom phiên này. Nếu còn được phép cập nhật, hai phiên có thể cần hợp nhất thành một.

Khi hợp nhất, khóa kết quả hoặc ranh giới phiên có thể đổi. Sink cần xóa/thu hồi kết quả cũ và công bố kết quả hợp nhất theo giao thức phù hợp; chỉ upsert một hàng mới có thể để lại hai hàng phiên cũ sai.

Ví dụ phiên không thuộc bộ dữ liệu tổng hợp cố định ở phần sau. Quy tắc chạm biên, hợp nhất và dữ liệu muộn của session phải theo engine triển khai.

### 2.4. Múi giờ và lịch nghiệp vụ

Cửa sổ năm phút UTC có ranh giới khác một “ngày kinh doanh” theo địa phương. Nếu metric dùng lịch địa phương, cần định nghĩa timezone, thời điểm chuyển ngày và cách xử lý ngày có thay đổi độ lệch giờ nếu có.

Lưu timestamp có ngữ nghĩa rõ và dùng một quy tắc thống nhất khi tính lại. Không để job streaming dùng UTC nhưng job đối soát theo timezone mặc định của máy chạy.

## 3. Tách gán cửa sổ, phát kết quả và dọn state

Ba quyết định này thường bị gộp làm một:

| Quyết định | Câu hỏi |
|---|---|
| Gán cửa sổ | Sự kiện thuộc khoảng event time nào? |
| Phát kết quả | Khi nào gửi một phiên bản kết quả tới sink? |
| Dọn state | Khi nào không còn giữ dữ liệu để sửa trực tiếp cửa sổ đó? |

Một sự kiện có thể đã thuộc cửa sổ từ khi được đọc, nhưng cửa sổ chưa được công bố. Một cửa sổ đã công bố vẫn có thể còn state và còn được sửa.

### 3.1. Watermark là tiến độ event time

Watermark tại operator là mốc tiến độ dùng cho các quyết định thời gian theo chính sách nguồn và runtime. Nó không phải đồng hồ hiện tại và không tự là cam kết tuyệt đối không còn dữ liệu cũ xuất hiện.

Một hệ thống có thể tạo watermark từ thông tin nguồn hoặc từ giả định về mức sai thứ tự. Trong nguồn nhiều partition, cách hợp nhất tiến độ cần bảo vệ trước đầu vào chậm. Không lấy timestamp lớn nhất toàn hệ thống làm bằng chứng mọi đầu vào đã tới đó nếu không có hợp đồng tương ứng.

Bài không cố định công thức tạo watermark. Bộ dữ liệu đưa trực tiếp các mốc watermark đã được operator quan sát để tập trung vào thiết kế tổng hợp và đầu ra.

### 3.2. Chính sách phát sớm và giữ thêm

Có thể phát sớm theo thời gian xử lý, số lượng sự kiện hoặc một trigger khác để người dùng xem kết quả tạm. Sau đó, watermark và thời hạn giữ quyết định lúc chuyển trạng thái và dọn state.

Phát càng thường xuyên thường tạo độ trễ cập nhật thấp hơn nhưng tăng lưu lượng kết quả và chi phí ghi sink. Một phiên bản sau có thể ghi đè nhiều phiên bản nhỏ trước đó; cần cân nhắc coalescing hoặc batch khi hợp đồng cho phép.

Nếu chỉ phát khi watermark tới cuối một cửa sổ năm phút, các sự kiện đầu cửa sổ có thể chờ nhiều phút. Cần kiểm tra yêu cầu độ mới thay vì mặc định rằng “streaming” có nghĩa mọi sự kiện sẽ xuất hiện ngay trên dashboard.

## 4. Bộ dữ liệu thực hành

Mọi timestamp dưới đây thuộc **ngày 2026-05-01, múi giờ UTC**. Tất cả sự kiện có `source = checkout`, `merchant_id = M1`, cùng đơn vị `amount` giả định và đều hợp lệ. `observed_at` là lúc operator tổng hợp nhận lần giao.

| Lần giao | Event ID | Khách hàng | `event_at` | `observed_at` | `amount` |
|---|---|---|---|---|---:|
| r1 | e1 | C1 | 10:00:10 | 10:00:12 | 100 |
| r2 | e2 | C2 | 10:01:20 | 10:01:22 | 60 |
| r3 | e3 | C1 | 10:04:50 | 10:04:52 | 40 |
| r4 | e4 | C3 | 10:05:00 | 10:05:02 | 80 |
| r5 | e2 | C2 | 10:01:20 | 10:05:10 | 60 |
| r6 | e5 | C4 | 10:03:00 | 10:05:20 | 50 |
| r7 | e6 | C5 | 10:02:10 | 10:08:00 | 30 |

r5 là bản sao cùng nội dung nghiệp vụ của r2. Danh tính sự kiện được giữ trong suốt phạm vi bài tập nên bản sao này được nhận diện trước khi tổng hợp.

Dùng tumbling window năm phút:

```text
W0 = [10:00:00, 10:05:00)
W1 = [10:05:00, 10:10:00)
```

Operator nhận hai tín hiệu tiến độ đã được xác định:

```text
Lúc quan sát 10:05:05, watermark đạt 10:05:00.
Lúc quan sát 10:07:05, watermark đạt 10:07:00.
```

Trước tín hiệu thứ nhất, watermark nhỏ hơn 10:05:00. Sau tín hiệu thứ hai tới hết bảng, watermark giữ ở 10:07:00. Không có mốc tiến độ khác làm thay đổi quyết định trong ví dụ.

### 4.1. Chính sách vòng đời của bài tập

Với một cửa sổ có điểm cuối E và thời hạn giữ thêm L = hai phút:

1. Gán cửa sổ bằng event time, khử trùng trước khi tạo tác động.
2. Khi watermark còn nhỏ hơn E, chỉ cập nhật state, chưa phát kết quả.
3. Khi watermark đạt E, phát snapshot đầu, còn cho phép sửa trực tiếp.
4. Khi `E <= watermark < E + L`, một sự kiện mới hợp lệ thuộc cửa sổ được nhận và làm phát snapshot thay thế nếu metric đổi.
5. Khi watermark đạt `E + L`, phát snapshot hoàn tất theo chính sách rồi dọn state cửa sổ.
6. Sự kiện đến sau khi watermark đã đạt hạn giữ đi sang đường đối soát, không tái tạo một tổng cửa sổ chỉ từ bản ghi đến muộn đó.

Bài chọn điều kiện biên rõ: tại đúng `watermark = E + L`, cửa sổ đã hết hạn giữ. Engine thực có thể biểu diễn mốc và timer khác; cần ánh xạ đúng ngữ nghĩa.

“Hoàn tất theo chính sách” nói về đường trực tuyến này. Nó không cấm một quy trình đối soát có thẩm quyền công bố bản sửa lịch sử sau đó.
## 5. Theo dõi state và phiên bản kết quả

### 5.1. Trước lần phát đầu

r1, r2 và r3 thuộc W0:

```text
payment_count = 3
amount_sum = 100 + 60 + 40 = 200
average_amount = 200 / 3
customer_set = {C1, C2}
customer_count = 2
```

Khách hàng C1 có hai sự kiện nên số khách khác nhau nhỏ hơn số thanh toán. r4 đúng 10:05:00 thuộc W1, không được cộng vào W0.

Ở thời điểm watermark đạt 10:05, W0 đủ điều kiện phát snapshot đầu. Bài hiển thị average của snapshot này là 66,67 khi làm tròn hai chữ số, nhưng state giữ sum và count để tính tiếp; không dùng 66,67 làm đầu vào cho lần cập nhật sau.

### 5.2. Bản sao và sự kiện muộn còn trong hạn

r5 là e2 đã được xử lý. Nó không đổi count, sum hoặc tập khách hàng; không tạo một revision kết quả mới trong chính sách của bài.

r6 là e5 mới, event time thuộc W0. Watermark lúc nhận là 10:05, nhỏ hơn hạn giữ 10:07, nên state vẫn nhận nó:

```text
payment_count = 4
amount_sum = 250
average_amount = 250 / 4 = 62,5
customer_set = {C1, C2, C4}
customer_count = 3
```

Sự kiện đến sai thứ tự theo event time không tự bị loại. Quyết định dựa trên danh tính, tính hợp lệ và trạng thái cửa sổ theo chính sách.

### 5.3. Hoàn tất trực tuyến và dữ liệu sau hạn

Khi watermark đạt 10:07, W0 đạt hạn giữ. Phát snapshot hoàn tất theo chính sách với cùng giá trị 250, count 4 và customer count 3, rồi dọn state cửa sổ theo cơ chế phục hồi nhất quán.

r7 là e6 mới, nhưng đến khi W0 đã hết hạn. Nó đi đường đối soát. Không được tạo lại W0 chỉ với sum 30 hoặc cộng vào một biến tổng đã không còn đủ state.

Các đầu ra trực tuyến của W0:

| Revision | Mốc logic phát kết quả | Count | Sum | Average hiển thị | Khách khác nhau | Trạng thái |
|---:|---|---:|---:|---:|---:|---|
| 1 | Watermark đạt 10:05 | 3 | 200 | 66,67 | 2 | Tạm thời |
| 2 | Nhận e5 còn trong hạn | 4 | 250 | 62,50 | 3 | Tạm thời |
| 3 | Watermark đạt 10:07 | 4 | 250 | 62,50 | 3 | Hoàn tất theo chính sách |

Mốc logic không phải timestamp sink đã commit. Hệ thống thực còn có thời gian truyền, batch và ghi đích. Nếu cần đo độ trễ tới người dùng, phải có ranh giới quan sát ở sink hoặc bảng phục vụ.

### 5.4. Kết quả đối soát từ toàn bộ dữ liệu hợp lệ

Khử trùng đầy đủ bộ dữ liệu cho W0:

```text
Sự kiện: e1, e2, e3, e5, e6
Count: 5
Sum: 100 + 60 + 40 + 50 + 30 = 280
Average: 280 / 5 = 56
Khách hàng: {C1, C2, C4, C5}
Customer count: 4
```

Đường trực tuyến hoàn tất với sum 250; đường đối soát bổ sung phần còn thiếu 30. Điều này được giải thích bởi e6 vượt hạn, không phải một phép cộng ngẫu nhiên khác nhau giữa hai engine.

W1 đang có e4, nên state gồm count 1, sum 80, average 80 và customer count 1. Watermark cuối ví dụ là 10:07, chưa đạt cuối W1 là 10:10; theo chính sách không phát sớm của bài, W1 chưa có snapshot đầu.

Toàn bộ bảng có bảy lần giao, sáu sự kiện logic và tổng số tiền sau khử trùng 360. Cộng mọi lần giao sẽ cho 420 do e2 bị tính hai lần. Những con số này mô tả các đơn vị đếm khác nhau.

## 6. Chọn state theo phép tổng hợp

### 6.1. Sum và count có thể ghép từ các phần

Với các tập sự kiện không bị tính chồng, có thể ghép:

```text
sum_total = sum_A + sum_B
count_total = count_A + count_B
average_total = sum_total / count_total
```

Điều kiện “không bị tính chồng” rất quan trọng. Nếu hai nhánh cùng chứa e2, cộng partial aggregate sẽ lặp tác động dù mỗi nhánh tự tính đúng.

Tính lũy đẳng hoặc khử trùng cần diễn ra ở đúng ranh giới trước khi tác động được ghép, hoặc giao thức ghép cần nhận diện từng phần có danh tính rõ.

### 6.2. Không lấy trung bình của các trung bình khi số phần tử khác nhau

Trong W0 còn trong hạn, giả sử phần A gồm ba sự kiện đầu, sum 200 và count 3; phần B chỉ có e5, sum 50 và count 1.

```text
Average đúng = (200 + 50) / (3 + 1) = 62,5

Trung bình hai average không có trọng số:
    (200 / 3 + 50 / 1) / 2 ≈ 58,33
```

Phần A có ba sự kiện nhưng bị đối xử như một phần tử ngang phần B nếu lấy trung bình đơn giản. Lưu sum và count giúp ghép đúng và tránh sai do làm tròn sớm.

Với cửa sổ rỗng, average cần một giá trị quy ước, chẳng hạn null. Số 0 nghĩa là một giá trị khác; không tự dùng 0 nếu hợp đồng không quy định. Nếu không có sự kiện thì cũng cần quyết định có phát một hàng cửa sổ rỗng hay không.

### 6.3. Đếm distinct không phải cộng số distinct từng nhánh

Chia W0 còn trong hạn thành:

```text
Phần A: e1, e2 -> khách {C1, C2}
Phần B: e3, e5 -> khách {C1, C4}
```

Mỗi phần có hai khách, nhưng hợp nhất là `{C1, C2, C4}`, chỉ có ba. Cộng `2 + 2` cho kết quả sai.

Có thể giữ tập chính xác, cấu trúc đếm theo ID hoặc một cấu trúc xấp xỉ có khả năng hợp nhất phù hợp. Lựa chọn phụ thuộc độ chính xác, kích thước state và khả năng xử lý xóa/điều chỉnh cần thiết.

Nếu cần thu hồi một sự kiện của C1 trong khi C1 còn sự kiện khác, không được xóa C1 khỏi tập khách ngay. Một thiết kế exact có điều chỉnh có thể cần số lần xuất hiện hoặc khả năng tính lại. Không phải mọi cấu trúc distinct xấp xỉ đều hỗ trợ xóa theo cách metric yêu cầu.

### 6.4. Min, max và các phép tính khác có chi phí sửa khác nhau

Thêm một giá trị vào min/max có thể đơn giản. Nhưng nếu giá trị cần thu hồi đang là min, chỉ giữ một con số min sẽ không đủ để biết min kế tiếp. Có thể cần thêm cấu trúc dữ liệu hoặc tính lại từ nguồn chuẩn.

Các chỉ số phân vị, xếp hạng và phiên hoạt động cũng có yêu cầu state riêng. Chọn giao thức cập nhật nên dựa vào phép tính thực sự, không mặc định mọi metric đều sửa được bằng một delta số học.

## 7. Chọn giao thức cập nhật kết quả

### 7.1. Snapshot thay thế

Mỗi bản chứa giá trị đầy đủ hiện tại cho cùng khóa. Với W0, sum đi qua 200, 250 và 250; sink giữ revision hợp lệ mới nhất.

Không cộng ba snapshot để ra 700. Chúng là ba cách nhìn theo thời điểm của một kết quả, không phải ba khoản phát sinh.

Một envelope minh họa cho revision 2:

```json
{
  "metric_id": "merchant_payment_5m",
  "metric_definition_version": 1,
  "merchant_id": "M1",
  "window_start": "2026-05-01T10:00:00Z",
  "window_end": "2026-05-01T10:05:00Z",
  "amount_unit": "training_amount_unit",
  "result_revision": 2,
  "payment_count": 4,
  "amount_sum": 250,
  "customer_count": 3,
  "status": "PROVISIONAL"
}
```

Average có thể được suy ra từ sum/count theo quy tắc số học đã công bố. Nếu gửi cả average, các trường cần nhất quán và dùng cùng quy tắc precision/làm tròn.

### 7.2. Delta có định danh

Thay vì gửi toàn bộ snapshot, nhận e5 có thể tạo delta sum +50 và count +1. Delta cần mã điều chỉnh ổn định và cơ chế áp dụng hiệu quả một lần khi retry.

Không gửi “average +50” hoặc lấy average cũ cộng với average mới. Average được tính lại từ state sum/count đã cập nhật.

Distinct cũng không có delta +1 một cách mặc định cho mọi sự kiện mới. Nếu khách đó đã có trong cửa sổ, số khách không đổi. Với e5, C4 chưa có nên tăng một theo dữ kiện, nhưng đó là quyết định từ state, không phải công thức chung “mỗi thanh toán thêm một khách”.

Nếu sink thực hiện `sum = sum + 50` hai lần do cùng delta được giao lại, sum sai dù operator chỉ tính e5 một lần. Cần lưu danh tính delta cùng cập nhật trong ranh giới phù hợp hoặc một cơ chế tương đương.

### 7.3. Changelog trước–sau hoặc thu hồi

Một giao thức có thể biểu diễn bản cũ bị thu hồi và bản mới được thêm vào. Nó hữu ích khi khóa hoặc ranh giới thay đổi, chẳng hạn hợp nhất session.

Consumer phía sau phải hiểu semantics của từng loại bản ghi. Nếu coi cả before và after là hai hàng phát sinh để cộng, kết quả sẽ sai.

Khi dữ liệu đích hỗ trợ upsert nhưng không có xóa/thu hồi đúng phạm vi, cần thiết kế lại cách công bố hoặc lưu lịch sử phiên bản rồi tạo một view có quy tắc chọn rõ. Không mặc định một sink append-only hiểu được mọi loại cập nhật.

### 7.4. Chọn một hợp đồng cho từng đầu ra

Có thể có đầu ra snapshot phục vụ dashboard và đầu ra delta phục vụ một luồng khác. Mỗi đầu ra phải có schema và tài liệu riêng, tránh dùng cùng trường `amount` nhưng lúc là tổng, lúc là phần tăng mà không có kiểu bản ghi.

Bên tiêu thụ cần biết khóa, cách chọn phiên bản, cách xử lý retry, dữ liệu bị thu hồi và ý nghĩa trạng thái hoàn tất. Đó là một phần của API dữ liệu.

## 8. Khóa kết quả, phiên bản và quyền ghi

### 8.1. Khóa phải xác định đúng một kết quả

Khóa logic có thể gồm:

```text
(metric_id, metric_definition_version,
 merchant_id, amount_unit, window_start, window_end)
```

Nếu metric còn nhóm theo các chiều khác, phải thêm chúng. Không bỏ timezone/ranh giới cửa sổ hoặc dùng chuỗi thời gian được diễn giải khác nhau giữa producer và sink.

`metric_definition_version` mô tả công thức và phạm vi metric. `result_revision` mô tả lần cập nhật của một kết quả dưới định nghĩa đó. `computation_run_id` phục vụ lineage của job. Ba trường này không thay thế nhau.

Nếu đưa run ID vào khóa nghiệp vụ chỉ để tránh xung đột, cùng một cửa sổ có thể xuất hiện thành nhiều hàng mà dashboard không biết phải chọn hàng nào. Có thể lưu các lần chạy riêng, nhưng phải có lớp công bố kết quả có thẩm quyền.

### 8.2. Bản cũ không được ghi đè bản mới

Khi revision 3 đã được ghi, một lần giao lại revision 2 không nên làm kết quả quay lại trạng thái tạm thời. Sink cần so sánh phiên bản hoặc dùng giao thức bảo đảm tương ứng.

Phiên bản phải phục hồi nhất quán sau lỗi. Bộ đếm trong RAM khởi tạo lại từ 1 có thể làm thứ tự không còn đúng. Nếu dùng epoch và revision, epoch cần được điều phối với quyền ghi; một UUID ngẫu nhiên không tự có ý nghĩa “mới hơn”.

Timestamp `computed_at` hữu ích để audit nhưng chưa chắc đủ để chọn kết quả có thẩm quyền: đồng hồ có thể lệch và hai job có thể tính từ các phạm vi dữ liệu khác nhau.

### 8.3. Luồng trực tuyến và job đối soát cần phối hợp

Đối soát W0 ra 280 trong khi snapshot trực tuyến hoàn tất là 250. Bản đối soát cần được công bố bằng giao thức có thể nhận diện là bản sửa được phép, kèm phạm vi dữ liệu và lineage.

Không để một job trực tuyến cũ ghi lại 250 sau khi 280 đã được công bố. Có thể cần điều kiện phiên bản, hàng rào ghi, chuyển snapshot hoặc một lớp chọn kết quả có thẩm quyền.

Nếu source còn tiếp tục phát sự kiện W0 sau mốc chốt của job đối soát, kết quả 280 chỉ đầy đủ theo tập dữ liệu đã chốt đó. Cần giữ mốc đầu vào, chẳng hạn snapshot hoặc vector vị trí nguồn, và chính sách sửa tiếp. “Đã đối soát” cũng phải có phạm vi.
## 9. Đối soát bằng một truy vấn trên tập hữu hạn

Giả sử bảng `raw_deliveries` chứa đúng bảy lần giao trong bộ dữ liệu, với các cột `source`, `event_id`, `delivery_id`, `merchant_id`, `customer_id`, `event_at`, `observed_at`, `amount`.

Timestamp có timezone và đã được hiểu đúng là UTC. Mọi hàng cùng danh tính sự kiện đã được kiểm tra là cùng nội dung nghiệp vụ; các trường bắt buộc đều hợp lệ. Truy vấn không dùng `ROW_NUMBER()` để che xung đột payload.

SQL minh họa:

```sql
WITH ranked AS (
    SELECT
        source,
        event_id,
        delivery_id,
        merchant_id,
        customer_id,
        event_at,
        amount,
        ROW_NUMBER() OVER (
            PARTITION BY source, event_id
            ORDER BY observed_at, delivery_id
        ) AS delivery_rank
    FROM raw_deliveries
    WHERE source = 'checkout'
), unique_events AS (
    SELECT merchant_id, customer_id, event_at, amount
    FROM ranked
    WHERE delivery_rank = 1
), bucketed AS (
    SELECT
        merchant_id,
        customer_id,
        amount,
        CASE
            WHEN event_at < TIMESTAMP WITH TIME ZONE
                 '2026-05-01 10:05:00+00:00'
            THEN TIMESTAMP WITH TIME ZONE
                 '2026-05-01 10:00:00+00:00'
            ELSE TIMESTAMP WITH TIME ZONE
                 '2026-05-01 10:05:00+00:00'
        END AS window_start,
        CASE
            WHEN event_at < TIMESTAMP WITH TIME ZONE
                 '2026-05-01 10:05:00+00:00'
            THEN TIMESTAMP WITH TIME ZONE
                 '2026-05-01 10:05:00+00:00'
            ELSE TIMESTAMP WITH TIME ZONE
                 '2026-05-01 10:10:00+00:00'
        END AS window_end
    FROM unique_events
    WHERE event_at >= TIMESTAMP WITH TIME ZONE
          '2026-05-01 10:00:00+00:00'
      AND event_at < TIMESTAMP WITH TIME ZONE
          '2026-05-01 10:10:00+00:00'
)
SELECT
    merchant_id,
    window_start,
    window_end,
    COUNT(*) AS payment_count,
    SUM(amount) AS amount_sum,
    CAST(SUM(amount) AS DECIMAL(18, 2))
        / NULLIF(COUNT(*), 0) AS average_amount,
    COUNT(DISTINCT customer_id) AS customer_count
FROM bucketed
GROUP BY merchant_id, window_start, window_end
ORDER BY merchant_id, window_start;
```

Cách viết timestamp và precision phép chia cần điều chỉnh theo hệ quản trị đích. Phép gán hai cửa sổ được viết tường minh cho bộ dữ liệu, không phải hàm bucket tổng quát cho mọi ngày.

Kết quả mong đợi theo dữ kiện:

| Cửa sổ | Count | Sum | Average | Customer count |
|---|---:|---:|---:|---:|
| W0 | 5 | 280 | 56 | 4 |
| W1 | 1 | 80 | 80 | 1 |

Đây là kết quả từ tập dữ liệu đã có, không tái hiện lịch phát snapshot trực tuyến. Truy vấn không có watermark và không chứng minh nguồn sẽ không phát thêm dữ liệu lịch sử trong tương lai.

Nếu `customer_id` có thể null, cần định nghĩa metric muốn đếm thế nào rồi hiện thực rõ. Không để hành vi mặc định của hàm distinct quyết định ngầm ý nghĩa “số khách”. Bài tập giả định mọi Customer ID hợp lệ và không null.

## 10. Duy trì tính đúng khi gặp lỗi và replay

### 10.1. Khử trùng, aggregate và đầu ra cần cùng mô hình phục hồi

Một bản ghi có thể được đọc lại sau lỗi. Nếu dấu “đã thấy Event ID” đã bền vững nhưng aggregate chưa cập nhật, đọc lại có thể bị bỏ qua và gây thiếu. Nếu aggregate đã cập nhật nhưng danh tính chưa được giữ, đọc lại có thể gây cộng thừa.

Cần checkpoint/giao dịch phù hợp hoặc cơ chế lũy đẳng có thể chứng minh được. Trong cửa sổ chồng lấn, một sự kiện còn có thể cần cập nhật nhiều state; lỗi giữa chừng không được làm một số cửa sổ có sự kiện và một số cửa sổ mất nó mà không có khả năng phục hồi.

Tương tự, phát kết quả rồi xóa state có thể gặp lỗi trước khi checkpoint hoàn tất. Đầu ra có thể được phát lại khi khôi phục; giao thức sink cần chấp nhận điều đó mà không nhân đôi hoặc lùi phiên bản.

### 10.2. Thời hạn khử trùng không tự bằng thời hạn cửa sổ

Dọn state W0 không nhất thiết có nghĩa mọi dấu nhận diện sự kiện W0 đều phải bị xóa cùng lúc. Khử trùng bảo vệ một phạm vi retry/replay, còn state cửa sổ phục vụ một phép tính thời gian cụ thể.

Nếu giữ danh tính ngắn hơn khoảng bản sao có thể quay lại, một bản sao cũ có thể trông như một sự kiện mới. Đường đối soát cần có quy tắc danh tính đủ cho phạm vi lịch sử; không chỉ dựa vào TTL của operator trực tuyến.

Nếu một bản quá hạn đi nhánh riêng, vẫn cần nhận diện bản sao của nó khi nhánh đó bị gửi lại. Nếu không, đối soát có thể tính một sự kiện muộn hai lần dù đường trực tuyến khử trùng tốt.

### 10.3. Replay lịch sử cần state và tiến độ phù hợp

Đưa dữ liệu W0 vào một job trực tuyến có watermark đã đi xa có thể khiến nó bị xem là quá hạn. Một job replay cách ly hoặc một phép tính theo lô có thể phù hợp hơn cho mục tiêu tái tạo từ đầy đủ sự kiện.

Giữ event time gốc, Event ID và phiên bản định nghĩa metric. Ghi thêm run ID phục vụ lineage thay vì tạo danh tính nghiệp vụ mới chỉ vì đang replay.

Nếu mục tiêu là tái hiện lịch sử dashboard từng công bố, cần thêm thứ tự quan sát, watermark và trigger gốc. Nếu mục tiêu là tổng đối soát đầy đủ, có thể chủ đích không giữ các quyết định loại muộn của đường cũ. Hai mục tiêu khác nhau phải được đặt tên rõ.

### 10.4. Dữ liệu điều chỉnh cần định danh và nguồn có thẩm quyền

Với e6, một đường sửa có thể phát delta sum +30 và count +1, hoặc ghi snapshot W0 thay thế bằng 280 và count 5. Cả hai cần giao thức phối hợp với kết quả 250 đã có.

Không gửi một thông điệp “cộng 30” không có mã điều chỉnh rồi coi như đã sửa xong. Cũng không chỉ ghi đè sum mà quên count, average và customer count liên quan.

Việc sửa một tập dữ liệu có thể thay đổi hoặc xóa một khóa kết quả. Cơ chế công bố cần xử lý cả trường hợp candidate không còn hàng cho một khóa cũ, thay vì chỉ upsert những hàng hiện diện.

## 11. Quản lý độ trễ, lưu lượng đầu ra và state

### 11.1. Độ trễ có nhiều thành phần

Độ trễ tới kết quả có thể gồm thời gian sự kiện tới operator, thời gian chờ trigger/watermark, thời gian batch và thời gian sink commit. Một chỉ số trung bình gộp khó cho biết phần nào đang chậm.

Với chính sách chỉ phát khi watermark tới cuối cửa sổ, e1 xảy ra đầu W0 không được công bố ngay. Nếu yêu cầu là thấy xu hướng nhanh, cần cân nhắc phát sớm có nhãn tạm thời hoặc một metric/cửa sổ khác.

Không đổi event time sang processing time chỉ để dashboard trông mới hơn nếu báo cáo cần phản ánh lúc nghiệp vụ xảy ra. Đó là thay đổi định nghĩa metric, không phải tối ưu không ảnh hưởng kết quả.

### 11.2. Gom cập nhật cần giữ trạng thái có ý nghĩa

Khi hàng nghìn sự kiện cùng cập nhật một khóa cửa sổ, phát snapshot sau từng sự kiện có thể tạo nhiều ghi đích. Có thể gom một số thay đổi và chỉ phát snapshot mới nhất theo nhịp phù hợp SLA.

Cần bảo đảm không bỏ dấu hoàn tất, không để bản snapshot cũ được flush sau bản mới và không mất lineage cần cho đối soát. Nếu người dùng cần mọi lần thay đổi, có thể giữ changelog riêng thay vì bắt bảng phục vụ lưu mọi bản trung gian.

Gom delta cũng cần giữ danh tính và ngữ nghĩa retry. Một batch delta đã áp dụng một phần không được xử lý như chưa áp dụng gì nếu sink không có giao dịch tương ứng.

### 11.3. State phụ thuộc số khóa và số cửa sổ còn sống

State tổng hợp thường tăng theo số tổ hợp khóa–cửa sổ còn cần giữ, cùng cấu trúc dữ liệu của từng phép tính. Distinct chính xác có thể chiếm nhiều hơn đáng kể so với sum và count.

Cửa sổ năm phút trượt mỗi một phút trong ví dụ làm mỗi sự kiện thuộc năm cửa sổ. Đây là chi phí theo thiết kế, không phải năm bản sao nghiệp vụ. Giữ thêm thời gian sau phát đầu làm nhiều cửa sổ cùng tồn tại lâu hơn.

Watermark đứng do một đầu vào chậm có thể trì hoãn cleanup. Đồng hồ xử lý trôi qua không tự bảo đảm state event time được dọn trong mọi mô hình.

Cần quan sát số mục state, kích thước vật lý, timer, checkpoint và thời gian khôi phục. Xóa logic một mục state chưa chắc làm file lưu trữ giảm ngay nếu backend và snapshot còn giữ dữ liệu theo vòng đời riêng.

### 11.4. Cửa sổ rỗng cần chính sách phát riêng

Nếu một cửa hàng không có sự kiện trong một khoảng, operator chỉ tạo state khi có sự kiện có thể không phát hàng nào cho khoảng đó. “Không có hàng” và “count bằng 0 đã hoàn tất” không phải luôn cùng ý nghĩa với dashboard.

Nếu cần một chuỗi thời gian liên tục, có thể dùng lịch và tập khóa được quản lý để tạo các ô rỗng ở lớp phù hợp. Cần xác định khi nào một ô 0 được xem là đủ dữ liệu và có được cập nhật nếu sự kiện đến muộn không.

Không tự điền 0 vào mọi khoảng thiếu khi một pipeline đang lỗi hoặc nguồn chưa gửi dữ liệu. Cần phân biệt không có hoạt động với chưa có dữ liệu đáng tin cậy.

## 12. Kiểm chứng và quan sát theo hợp đồng metric

Các tình huống nên được kiểm chứng trong môi trường phát triển gồm:

- Timestamp đúng đầu và đúng cuối cửa sổ để xác nhận quy tắc nửa mở.
- Bản sao trước và sau phát đầu để xác nhận không tạo tác động thêm.
- Sự kiện sai thứ tự còn trong hạn và sự kiện sau cleanup.
- Sink nhận snapshot cũ sau snapshot mới hoặc nhận lại cùng delta.
- Khôi phục sau lỗi giữa cập nhật state, phát đầu ra và checkpoint.
- Job đối soát ghi một bản sửa khi luồng trực tuyến còn khả năng ghi cùng khóa.

Các tiêu chí số học có thể gồm count không âm, customer count không lớn hơn payment count theo định nghĩa của bài, average nhất quán với sum/count và bản ghi đã khử trùng không tạo đóng góp mới. Với metric khác, các bất biến phải được điều chỉnh; không áp quy tắc số tiền dương cho metric có hoàn tiền hợp lệ.

Trong bộ dữ liệu, các hành động chính theo lần giao là năm sự kiện nhận vào aggregate trực tuyến, một bản sao và một sự kiện mới đi đối soát. Chúng cộng thành bảy lần giao. W1 vẫn chưa phát đầu nên không thể suy số sự kiện đã nhận chỉ từ các snapshot W0 đang nhìn thấy.

| Nhóm quan sát | Dữ liệu cần xem | Câu hỏi |
|---|---|---|
| Đầu vào | Số lần giao, sự kiện logic, lỗi/xung đột | Tập dữ liệu có đúng danh tính không? |
| Thời gian | Watermark, độ trễ sự kiện, cửa sổ đang mở | Vì sao kết quả chưa phát hoặc state chưa dọn? |
| Dữ liệu muộn | Nhận sau phát đầu, vượt hạn, số tiền liên quan | Kết quả trực tuyến còn thiếu gì đã biết? |
| State | Khóa–cửa sổ, distinct, timer, checkpoint | Chi phí và khả năng khôi phục ra sao? |
| Đầu ra | Snapshot/delta, revision, lỗi ghi, độ trễ commit | Sink có hiểu và áp đúng giao thức không? |
| Đối soát | Chênh lệch theo khóa, sự kiện bổ sung, mốc chốt | Bản sửa có giải thích và truy vết được không? |

Một pipeline DataOps có thể điều phối đối soát, kiểm tra mô hình SQL/Spark hoặc dbt và công bố snapshot lakehouse có phiên bản. Các công cụ nên dùng cùng định nghĩa metric, đơn vị, timezone và danh tính sự kiện, dù cách thực thi streaming và batch khác nhau.

Không đặt điều kiện “snapshot tạm luôn bằng đối soát” nếu hợp đồng cho phép dữ liệu muộn. Điều kiện có ích hơn là chênh lệch được giải thích và bản đã đối soát khớp tập sự kiện hợp lệ trong phạm vi đã công bố.
## 13. Bài tập tự thực hành

Dùng bộ dữ liệu và chính sách ở mục 4. Các tình huống bổ sung là độc lập; không tự cộng sự kiện từ ví dụ session vào bộ dữ liệu thanh toán.

### Bài 1: Biên cửa sổ

e4 có event time đúng 10:05:00. Nó thuộc W0 hay W1? Nếu một truy vấn dùng điều kiện bao gồm cả điểm cuối 10:05 cho W0, rủi ro gì xảy ra khi đồng thời tính W1?

### Bài 2: Ba phiên bản trực tuyến

Tính count, sum, average và số khách khác nhau cho W0 ở lần phát đầu, sau e5 và lúc hoàn tất theo chính sách. Bản sao r5 có tạo revision mới trong quy tắc bài tập không?

### Bài 3: Bổ sung sau thời hạn

Vì sao e6 không cập nhật trực tiếp state W0 trong bài? Tính bốn metric của W0 sau đối soát đầy đủ. Nếu dùng delta để sửa, ngoài sum +30 cần xem những đại lượng nào khác?

### Bài 4: Trung bình của các phần

Phần A có sum 200 và count 3; phần B có sum 50 và count 1. Tính average hợp nhất đúng và giải thích vì sao lấy trung bình hai average không trọng số là sai.

### Bài 5: Distinct qua hai nhánh

Nhánh A có khách `{C1, C2}`, nhánh B có `{C1, C4}`. Có thể cộng hai số distinct không? Nếu phải thu hồi một sự kiện của C1 nhưng C1 còn sự kiện khác, state cần biết thêm điều gì?

### Bài 6: Hiểu giao thức đầu ra

Sink nhận ba snapshot W0 có sum 200, 250 và 250. Giá trị trực tuyến cần hiển thị sau revision 3 là bao nhiêu? Nếu revision 2 được giao lại sau đó, sink phải xử lý thế nào? Có thể cộng các snapshot thành tổng không?

### Bài 7: Cửa sổ chưa được phát

Tại cuối ví dụ, W1 đã có e4 nhưng watermark chỉ là 10:07. Theo chính sách không phát sớm, có thể kết luận W1 bằng 0 hoặc đã hoàn tất không? Nếu dashboard cần dữ liệu sớm, cần thay quyết định thiết kế nào?

### Bài 8: Chồng lấn và session

Một sự kiện 10:04:50 thuộc bao nhiêu cửa sổ dài năm phút, trượt mỗi phút theo mốc căn chỉnh của bài? Vì sao không cộng các tổng cửa sổ chồng nhau để ra tổng kỳ? Với session hợp nhất, vì sao chỉ thêm hàng mới có thể chưa đủ?

### Bài 9: Công bố bản đối soát

Job đối soát công bố W0 bằng 280, nhưng một job trực tuyến cũ vẫn có thể gửi snapshot hoàn tất 250. Chỉ dùng `computed_at` để chọn bản mới nhất có đủ không? Nêu những thông tin hoặc cơ chế cần có.

### Bài 10: Cửa sổ không có hàng

Một cửa hàng không có hàng kết quả cho một khoảng thời gian. Nêu hai nguyên nhân có ý nghĩa khác nhau và giải thích vì sao tự điền 0 mà không biết trạng thái nguồn có thể gây hiểu nhầm.

## 14. Tự đối chiếu

**Bài 1.** e4 thuộc W1. Với quy tắc nửa mở, điểm cuối W0 bị loại. Nếu W0 cũng bao gồm 10:05 và W1 bao gồm điểm đầu đó, e4 có thể bị tính trong cả hai cửa sổ không chồng lấn theo ý định.

**Bài 2.** Snapshot đầu: count 3, sum 200, average `200/3` và hai khách khác nhau. Sau e5: count 4, sum 250, average 62,5 và ba khách. Khi hoàn tất theo chính sách, các giá trị giữ nguyên nhưng trạng thái chuyển sang hoàn tất. r5 là bản sao đã biết, không tạo revision mới trong chính sách đã chọn.

**Bài 3.** Watermark đã đạt hạn giữ 10:07, nên state W0 không còn nhận trực tiếp. Đối soát cho count 5, sum 280, average 56 và bốn khách. Delta cần xử lý count +1; average phải tính lại; customer count tăng một trong dữ kiện vì C5 chưa có, nhưng không được mặc định mọi sự kiện bổ sung đều làm distinct tăng.

**Bài 4.** Average đúng là `(200 + 50)/(3 + 1) = 62,5`. Hai phần có số phần tử khác nhau, nên trung bình đơn giản của `200/3` và `50/1` gán trọng số sai. Giữ sum và count giúp hợp nhất đúng.

**Bài 5.** Không, vì C1 xuất hiện ở cả hai. Hợp nhất chỉ có ba khách. Khi hỗ trợ thu hồi, cần biết C1 còn đóng góp nào khác, chẳng hạn số lần xuất hiện hoặc khả năng tái tạo từ sự kiện chuẩn; không xóa khách khỏi tập ngay khi xóa một sự kiện.

**Bài 6.** Hiển thị 250 với trạng thái hoàn tất theo chính sách. Revision 2 giao lại không được làm lùi revision/trạng thái đã có. Ba snapshot là giá trị thay thế cho cùng khóa, không phải ba phần có thể cộng thành 700.

**Bài 7.** Không thể gọi bằng 0 hoặc hoàn tất. State W1 đang có count 1, sum 80, nhưng chưa đạt mốc phát đầu 10:10. Muốn thấy sớm cần thêm/chọn trigger phát tạm phù hợp SLA hoặc thay metric/cửa sổ có chủ đích, đồng thời giải thích kết quả còn thay đổi.

**Bài 8.** Sự kiện thuộc năm cửa sổ đã nêu. Tổng các cửa sổ sẽ đếm cùng sự kiện nhiều lần theo thiết kế. Với session, kết quả hợp nhất có thể thay ranh giới/khóa; cần thu hồi hoặc xử lý các hàng phiên cũ theo giao thức, tránh để chúng tồn tại cùng hàng hợp nhất.

**Bài 9.** Không đủ. Hai job có thể dùng phạm vi dữ liệu khác và đồng hồ khác; thời điểm hoàn thành không tự quyết định bản có thẩm quyền. Cần khóa đúng, phiên bản/epoch có ý nghĩa, mốc đầu vào, lineage và cơ chế chống writer cũ ghi đè, hoặc một lớp công bố snapshot được điều phối.

**Bài 10.** Có thể thực sự không có hoạt động, hoặc dữ liệu chưa đến/luồng đang lỗi/chưa tạo state và chưa phát hàng. Cần trạng thái độ mới và tiến độ nguồn để diễn giải. Số 0 đã hoàn tất là một khẳng định dữ liệu, không chỉ là một cách điền ô trống.

## 15. Những quyết định cần chốt trước khi vận hành

Một bản thiết kế nên ghi rõ đơn vị sự kiện, khóa nhóm, đơn vị số học, trục thời gian, loại cửa sổ và quy tắc biên. Tiếp đó là trigger, thời hạn giữ state, xử lý bản sao và đường đi của dữ liệu sau thời hạn.

Đầu ra cần có hợp đồng snapshot, delta hoặc changelog; khóa và phiên bản phải đủ để sink áp dụng retry và ngăn bản cũ ghi đè. Đường đối soát cần dùng cùng định nghĩa metric và có quyền công bố bản sửa theo phạm vi dữ liệu đã chốt.

Trong ví dụ, W0 đi từ sum 200 tới 250 trên đường trực tuyến, rồi 280 sau đối soát. Các giá trị đều có ý nghĩa khi gắn với tập sự kiện, mốc tiến độ và trạng thái hoàn tất tương ứng. Thiết kế rõ các mối quan hệ đó giúp người dùng hiểu số liệu và giúp kỹ sư tái tạo, sửa kết quả khi dữ liệu đến theo cách khác dự kiến.