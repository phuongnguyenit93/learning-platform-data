# Chọn thang đo định danh, thứ bậc, khoảng hoặc tỷ lệ cho từng biến

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **bốn thang đo**: định danh (nominal), thứ bậc (ordinal), khoảng (interval) và tỷ lệ (ratio).
2. Xác định thang đo từ **ý nghĩa của câu hỏi và giá trị được đo**, không chỉ từ kiểu dữ liệu hoặc cách mã hóa trong Python, R hay bảng tính.
3. Chọn phép so sánh, thống kê mô tả và biểu đồ phù hợp: tỷ lệ, mode, median, mean, độ lệch, phép chia tỷ số.
4. Thiết kế các câu hỏi khảo sát có nhãn rõ ràng, phương án trả lời bao phủ và không chồng lắp, đồng thời xử lý **không biết, không áp dụng và bỏ trống**.
5. Nhận diện những trường hợp dễ nhầm như **mã số khách, điểm Likert, NPS 0–10, nhóm thu nhập, nhiệt độ °C, số lần mua và số tiền chi tiêu**.
6. Dùng Python hoặc R kiểm tra dữ liệu khảo sát, tính các chỉ số có căn cứ và ghi rõ giới hạn khi suy luận từ mẫu sang quần thể.

Trong module **DATA_ANALYTICS**, người phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Trong chương **Đo lường trong khảo sát**, chọn đúng thang đo là bước tiền đề: cùng một cột chứa các con số 1, 2, 3 có thể biểu diễn **mã kênh**, **ba mức hài lòng có thứ tự** hoặc **số đơn đã mua**, và mỗi trường hợp cho phép những phép phân tích khác nhau.

**Thông điệp trọng tâm:** Thang đo là **thuộc tính của khái niệm và quy tắc đo lường**, không phải chỉ là kiểu dữ liệu của cột. Đổi chữ thành số không làm dữ liệu danh nghĩa tự trở thành biến định lượng.

## 1. Thang đo là gì và vì sao quan trọng?

Một cuộc khảo sát có thể gồm các câu hỏi rất khác nhau:

- “Bạn sử dụng kênh nào nhiều nhất?” — các nhãn **web, app, cửa hàng**.
- “Bạn hài lòng đến mức nào?” — các mức **rất không hài lòng → rất hài lòng**.
- “Nhiệt độ phòng lúc khảo sát là bao nhiêu °C?” — có thể so sánh **chênh lệch độ**, nhưng 20°C không phải “nóng gấp đôi” 10°C về nhiệt độ tuyệt đối.
- “Bạn đã mua bao nhiêu đơn trong 30 ngày?” — **0, 1, 2, 3... đơn**, với 0 đơn có nghĩa thật và 4 đơn gấp đôi 2 đơn về số lượng.

Về mặt dữ liệu, cả bốn câu trả lời có thể được lưu thành chuỗi hoặc số. Nhưng câu hỏi nào có thể lấy trung bình? Câu hỏi nào chỉ nên thống kê tỷ lệ từng hạng mục? Câu hỏi nào có thể nói “gấp đôi”?

Chọn sai thang đo có thể dẫn tới các lỗi:

1. Tính **trung bình mã bưu chính hoặc mã kênh** rồi diễn giải như một chỉ số kinh doanh.
2. Cho rằng khoảng cách giữa **mức hài lòng 1 và 2** chắc chắn bằng khoảng cách giữa **4 và 5**.
3. Nói **40°C cao gấp đôi 20°C** về nhiệt độ tuyệt đối.
4. Gộp **không trả lời** với giá trị 0, khiến số lần mua trung bình bị kéo thấp giả tạo.
5. So sánh một **tỷ lệ phản hồi của mẫu tự chọn** như tỷ lệ của toàn bộ khách hàng.

### 1.1. Bốn thang đo theo lượng thông tin được thể hiện

| Thang đo | Nhận diện bằng câu hỏi nào? | Điều có ý nghĩa | Điều không nên tự suy ra |
| --- | --- | --- | --- |
| **Định danh — nominal** | “Các giá trị có chỉ là những loại khác nhau?” | Bằng/khác nhau; đếm, tỷ trọng, mode. | Không có thứ tự hơn/kém vốn có; cộng và trung bình mã loại vô nghĩa. |
| **Thứ bậc — ordinal** | “Có thứ tự nhưng khoảng cách các mức chưa chắc bằng nhau?” | Xếp hạng; lớn hơn/nhỏ hơn; median, phân vị theo thứ tự, tỷ trọng từng mức. | Không tự khẳng định khoảng cách giữa các mức bằng nhau hoặc mức 4 gấp đôi mức 2. |
| **Khoảng — interval** | “Thứ tự và **chênh lệch bằng nhau** có ý nghĩa, nhưng mốc 0 tùy ước?” | So sánh chênh lệch, mean, độ lệch chuẩn khi các điều kiện thống kê phù hợp. | Không coi tỷ lệ giữa **giá trị gốc** là “gấp đôi” khi 0 không phải vắng hoàn toàn đại lượng. |
| **Tỷ lệ — ratio** | “Có khoảng cách bằng nhau **và số 0 có ý nghĩa vắng hoàn toàn đại lượng đo**?” | Chênh lệch, trung bình, tổng và **tỷ số** trên cùng đơn vị khi mẫu số khác 0. | Không chia cho 0 hoặc suy ra mọi tỷ số đều phù hợp với quyết định kinh doanh. |

Trong cách phân loại kinh điển, mỗi thang sau có thêm cấu trúc so với thang trước: định danh → thứ bậc → khoảng → tỷ lệ. Tuy nhiên, **không thể biến dữ liệu lên một thang cao hơn chỉ bằng phép mã hóa**: một mức đánh giá 1–5 không trở thành thang khoảng được xác thực chỉ vì đã ép cột thành số nguyên.

## 2. Quy trình chọn thang đo cho từng biến

Hãy xét **biến và câu hỏi đo**, không xét tên cột một mình.

~~~text
Các giá trị chỉ phân biệt NHÓM/LOẠI hay mã định danh?
    ├── Có, không có thứ tự nghiệp vụ  → ĐỊNH DANH
    └── Có thứ tự có ý nghĩa
          │
          ├── Khoảng cách giữa hai mức liên tiếp
          │   chưa được xác định bằng nhau → THỨ BẬC
          │
          └── Khoảng cách bằng nhau có ý nghĩa
                │
                ├── Mốc 0 tùy quy ước, không có nghĩa
                │   "không còn đại lượng"    → KHOẢNG
                │
                └── Mốc 0 là không có đại lượng;
                    tỷ số có ý nghĩa         → TỶ LỆ
~~~

Các bước thực tế:

1. **Viết rõ câu hỏi:** “Khách chọn kênh nào?”, “Mức hài lòng ra sao?”, “Đợi bao lâu?”.
2. **Xác định đối tượng và kỳ đo:** một người trả lời, một giao dịch, một lần tiếp xúc hay số lần mua trong 30 ngày.
3. **Kiểm tra thứ tự:** Có thể nói mức A cao hơn B theo định nghĩa không, hay chỉ là hai nhãn?
4. **Kiểm tra khoảng cách:** Chênh lệch giữa hai giá trị có được đo bằng cùng một đơn vị và mang cùng ý nghĩa không?
5. **Kiểm tra mốc 0:** Số 0 là **vắng đại lượng** hay chỉ là điểm được chọn để đánh số thang?
6. **Ghi ngoại lệ và quy ước:** cách mã hóa, thiếu dữ liệu, tính hợp lệ, chiều tăng của thang, thay đổi phiên bản bảng hỏi.

**Ví dụ cực ngắn:**

- Biến **channel_code** có giá trị 1 = web, 2 = app, 3 = cửa hàng: vẫn là **định danh**.
- Biến **satisfaction_1to5** có mức 1 = rất không hài lòng đến 5 = rất hài lòng: thông thường là **thứ bậc**.
- Biến **temperature_c** đo °C: **khoảng**.
- Biến **waiting_minutes** đo thời lượng đợi: **tỷ lệ** khi 0 phút là không có thời lượng đợi.

## 3. Thang định danh (nominal): phân biệt loại, không xếp hạng

### 3.1. Định nghĩa và ví dụ

Một biến định danh phân các quan sát thành các **hạng mục khác nhau** nhưng không đặt thứ tự hơn/kém theo bản chất phép đo:

- Kênh được sử dụng nhiều nhất: **web, app, cửa hàng**.
- Loại phương thức thanh toán: **thẻ, ví điện tử, chuyển khoản**.
- Mã đơn, mã khách, mã bưu chính hoặc mã vùng: dù lưu dưới dạng **số**, vẫn là **định danh** nếu số chỉ đóng vai trò nhận dạng.
- Câu trả lời **Có/Không**: là **biến định danh nhị phân**; có thể mã hóa thành 1/0 để tính tỷ lệ “Có” nếu quy tắc mã hóa minh bạch.

Hãy xem mã kênh:

| Mã lưu | Nhãn thực | Thang đo |
| ---: | --- | --- |
| 1 | web | Định danh |
| 2 | app | Định danh |
| 3 | cửa hàng | Định danh |

Mean của các mã (1 + 2 + 3)/3 = 2 **không có nghĩa** “kênh trung bình là app”. Nếu đổi mã web thành 99, bản chất kênh không thay đổi nhưng mean của mã sẽ biến động vô lý.

### 3.2. Phân tích phù hợp

Với biến định danh, thường dùng:

- **Số lượng và tỷ lệ** từng hạng mục.
- **Mode:** hạng mục phổ biến nhất, có thể đồng hạng.
- **Bảng chéo** hai biến định danh và tỷ lệ theo hàng/cột nếu cần.
- **Biểu đồ cột**; độ dài cột phản ánh số người hoặc tỷ lệ được mô tả.

Nếu từng người chỉ được chọn **một kênh chính**, các nhóm loại trừ nhau; tỷ lệ của các kênh (với cùng mẫu số trả lời hợp lệ) cộng thành 100%.

### 3.3. Trường hợp cho chọn nhiều đáp án

Câu “Bạn đã dùng những kênh nào trong tháng qua? Chọn tất cả đáp án phù hợp” khác “Bạn dùng kênh nào nhiều nhất? Chọn một”.

Nếu một người chọn cả web và app:

- Mỗi kênh có thể được mã hóa thành **cờ Có/Không** riêng ở **grain một người**.
- Tỷ lệ người chọn web và tỷ lệ người chọn app **có thể cộng lớn hơn 100%** do các nhóm chồng lắp.
- Không được coi ba checkbox như một biến danh nghĩa **chỉ có một nhãn duy nhất**.

Đối với biến định danh, **kiểu chuỗi** không tự bảo đảm dữ liệu sạch: “App”, “app ”, “ứng dụng” có thể bị tách thành ba nhóm nếu không chuẩn hóa bằng từ điển giá trị được phê duyệt.

## 4. Thang thứ bậc (ordinal): có thứ tự, chưa có khoảng cách bằng nhau

### 4.1. Ví dụ từ khảo sát mức hài lòng

Câu hỏi: “Bạn hài lòng thế nào với trải nghiệm vừa qua?”

| Mã lưu | Nhãn trả lời | Ý nghĩa thứ tự |
| ---: | --- | --- |
| 1 | Rất không hài lòng | Thấp nhất |
| 2 | Không hài lòng | Thấp |
| 3 | Trung lập | Giữa |
| 4 | Hài lòng | Cao |
| 5 | Rất hài lòng | Cao nhất |

Ta có thể nói **5 cao hơn 4**, và **4 cao hơn 2** theo cảm nhận đã quy định. Nhưng không có bảo đảm rằng bước từ **1 lên 2** lớn bằng bước từ **4 lên 5** trong trải nghiệm của mọi người trả lời.

Vì vậy:

- **Median và mode** thường diễn giải trực tiếp trên các mức.
- **Tỷ lệ top-two-box** = phần trăm trả lời **4 hoặc 5**; hữu ích nếu ngưỡng được đặt trước.
- **Phân bố đầy đủ theo từng mức** tránh làm mất tín hiệu phân cực.
- Mean của các **mã 1–5** có thể được dùng trong một số quy trình như **xấp xỉ thang khoảng**, nhưng cần nói rõ giả định khoảng cách gần bằng nhau, tính phù hợp của câu hỏi/nhóm và tránh diễn giải chênh lệch rất nhỏ như khoảng cách tâm lý chính xác.

**Không nói** “khách hài lòng mức 4 gấp đôi mức 2”: số 0 không có mặt như điểm “không có hài lòng” và khoảng cách các mức không được xác thực bằng nhau.

### 4.2. Thứ bậc không đồng nghĩa định lượng liên tục

Những biến sau thường là thứ bậc:

- Mức độ ưu tiên: **thấp / trung bình / cao**.
- Tần suất tự báo cáo theo nhóm: **không bao giờ / hiếm khi / đôi khi / thường xuyên / luôn luôn**.
- Nhóm thu nhập: **dưới 5 triệu / 5–10 triệu / 10–20 triệu / trên 20 triệu VND**.
- Bậc thành viên: **đồng / bạc / vàng**, **nếu** chính sách xác lập thứ tự bậc.
- Thứ hạng sản phẩm 1, 2, 3 trong khảo sát sắp hạng.

Khoảng thu nhập **10–20 triệu** rộng hơn **5–10 triệu**; lấy mean của các mã 1/2/3/4 không cho “thu nhập trung bình” có ý nghĩa. Nếu biết khoảng thực tế, muốn ước lượng thu nhập trung bình phải dùng một mô hình hoặc giả định phân phối **trong từng khoảng**, đặc biệt với nhóm **không có cận trên**.

### 4.3. Điểm Likert và thang đo nhiều câu

Một câu trả lời kiểu Likert **1–5** thường được xem là **thứ bậc**. Một **thang tổng hợp** từ nhiều câu hỏi được kiểm tra về độ tin cậy, cấu trúc và tính bất biến đo lường đôi khi được xử lý xấp xỉ như biến khoảng trong thực hành; việc đó cần có **lý do và kiểm định thích hợp**, không tự nâng thang đo bằng phép cộng.

Ví dụ, ba câu hỏi đo “niềm tin vào dịch vụ” có thể được gộp nếu cùng đo một khái niệm và các mục đảo chiều đã được xử lý. Nhưng việc cộng ba số thứ bậc chưa chứng minh thang tổng hợp đã đo niềm tin tốt. Cần đánh giá **tính hợp lệ (validity)** và **độ tin cậy (reliability)** của công cụ.

### 4.4. Điểm khuyến nghị 0–10 và NPS

Câu hỏi “Khả năng bạn giới thiệu dịch vụ cho người khác?” với lựa chọn **0 đến 10** được ghi thành số nguyên. Một câu hỏi đánh giá kiểu này thường được hiểu là **các mức có thứ tự**; tính khoảng cách tâm lý 0→1 và 9→10 bằng nhau là một **giả định**, không phải hệ quả của cách mã hóa.

Chỉ số **NPS** được xây từ ba nhóm được định nghĩa trước:

- **Detractor:** điểm **0–6**.
- **Passive:** điểm **7–8**.
- **Promoter:** điểm **9–10**.

\[
\mathrm{NPS}
=100\left(
\frac{\text{số Promoter}}{\text{số trả lời hợp lệ}}
-
\frac{\text{số Detractor}}{\text{số trả lời hợp lệ}}
\right).
\]

NPS có thể từ **−100 đến +100 điểm NPS**; đó là **chênh lệch hai tỷ trọng**, không phải một thang ratio để nói “NPS 20 gấp đôi NPS 10 về sự hài lòng”. Điểm **0** trên câu hỏi khuyến nghị là mức trả lời thấp nhất, không phải số 0 mang nghĩa “không tồn tại xác suất” hay “không có khách”.

## 5. Thang khoảng (interval): chênh lệch có ý nghĩa, tỷ số giá trị gốc không

### 5.1. Định nghĩa

Với biến thang khoảng, những **chênh lệch bằng nhau** biểu thị lượng thay đổi bằng nhau trên đơn vị đo được quy định. Nhưng mốc **0 có tính quy ước**, không phải sự vắng hoàn toàn của đại lượng.

Ví dụ điển hình:

- **Nhiệt độ theo °C hoặc °F:** chênh lệch **10°C** là cùng độ tăng nhiệt độ ở những khoảng khác nhau của thang.
- **Năm lịch** hoặc mốc thời gian được biểu diễn trên một trục thời gian phù hợp: có thể nói hai thời điểm cách nhau 10 năm, nhưng **năm 2020 không gấp đôi năm 1010** về thời gian.

Với °C:

\[
20^\circ C - 10^\circ C = 10^\circ C
\]

và

\[
30^\circ C - 20^\circ C = 10^\circ C.
\]

Hai **chênh lệch** bằng nhau có ý nghĩa, nhưng khẳng định **20°C nóng gấp đôi 10°C** theo nhiệt độ tuyệt đối là **sai** vì 0°C không phải “không có năng lượng nhiệt”. Với nhiệt độ tuyệt đối theo **Kelvin**, 0 K có ý nghĩa vật lý khác, cho phép các so sánh tỷ số nhiệt độ nhiệt động học trong điều kiện thích hợp.

### 5.2. Phép tính thích hợp

Trên các số đo thang khoảng, có thể có ý nghĩa khi tính:

- **Mean/median** và độ lệch chuẩn, nếu phép đo có chất lượng và câu hỏi phù hợp.
- **Chênh lệch** giữa hai giá trị.
- **Chênh lệch trung bình** giữa hai nhóm khi có thiết kế đo và phân tích phù hợp.

Không nên dùng **tỷ số của chính các mức giá trị gốc** làm kết luận như “gấp đôi”. Đổi mốc hoặc thang đo nhiệt độ có thể thay đổi tỷ số các số đo mà không thay đổi hiện tượng vật lý.

### 5.3. Thời điểm khác thời lượng

- **Thời điểm ghi nhận**: một mốc trong lịch/timeline, có thể có thứ tự và tính khoảng thời gian giữa hai mốc; số 0 phụ thuộc cách biểu diễn, không phải vắng thời gian.
- **Thời lượng chờ 10 phút**: 0 phút nghĩa là không phải chờ; 10 phút **dài gấp đôi** 5 phút. Đây là **ratio**.
- **Giờ trên đồng hồ trong ngày** (23:50 và 00:10): là dữ liệu **vòng chu kỳ**; không lấy hiệu 00:10 − 23:50 bằng phép trừ số giờ đơn giản rồi diễn giải khoảng cách. Cần xử lý ngày, múi giờ và tính vòng qua nửa đêm.

Trong khảo sát, việc hỏi **“Bạn chờ bao nhiêu phút?”** đo thời lượng ratio, trong khi ghi **“Bạn đến lúc mấy giờ?”** là mốc thời gian. Hai cột đều có thể lưu dưới dạng số nhưng không phải cùng khái niệm đo.

## 6. Thang tỷ lệ (ratio): có mốc 0 thực và tỷ số có ý nghĩa

Biến ratio có thứ tự, có đơn vị chênh lệch, và có **mốc 0** nghĩa là **không có đại lượng được đo** theo định nghĩa.

Ví dụ:

- **Số đơn trong 30 ngày:** 0 là không có đơn, 4 đơn gấp đôi 2 đơn về số lượng.
- **Thời gian chờ (phút):** 0 phút là không chờ, 20 phút gấp đôi 10 phút về thời lượng.
- **Số lượt truy cập**, **số lần liên hệ hỗ trợ** trong một kỳ thống nhất.
- **Số tiền chi tiêu trong 30 ngày** nếu là tổng tiền mua không âm, định nghĩa 0 là không chi tiêu; 200.000 VND gấp đôi 100.000 VND về số tiền.
- **Tuổi tính bằng thời lượng** (ví dụ số năm kể từ sinh) có mốc 0 mang ý nghĩa, mặc dù độ chính xác của dữ liệu tuổi tự báo cáo cần đánh giá.

Thang ratio cho phép tính **tổng, mean, median, phân vị, tỷ số và các phép phân tích định lượng khác** khi quy tắc thống kê phù hợp.

### 6.1. Không phải mọi con số có 0 đều là ratio

| Biến | Có giá trị 0? | Vì sao vẫn không phải ratio? |
| --- | --- | --- |
| Điểm khuyến nghị 0–10 | Có | 0 chỉ là nhãn đầu thang; “8 điểm gấp đôi 4 điểm” không phản ánh lượng khuyến nghị gấp đôi. |
| Mã kênh 0 = web, 1 = app | Có | Chỉ là **nhãn định danh**. |
| Nhiệt độ °C | Có | 0°C là mốc quy ước, không phải “không có nhiệt độ”. |
| Năm lịch hoặc mã ngày | Có thể | Số gốc biểu diễn thời điểm theo quy ước, không phải lượng thời gian kể từ một số 0 tự nhiên. |

Ngược lại, số **0 đơn** hoặc **0 VND chi tiêu** có thể là **giá trị hợp lệ**, không được tự chuyển thành dữ liệu thiếu.

### 6.2. Một lưu ý về tiền có giá trị âm

**Tổng chi tiêu mua hàng không âm** là biến ratio phù hợp. Nhưng một cột **lãi/lỗ ròng** có thể âm, bằng 0 hoặc dương; ý nghĩa của tỷ số thay đổi có thể không trực quan, đặc biệt khi mẫu số bằng 0 hoặc đổi dấu. Không áp dụng máy móc mọi phép chia hay phát biểu “lợi nhuận gấp đôi” mà không xác định lại KPI và điểm gốc.

Thang đo cho biết **những phép biến đổi có thể có ý nghĩa**; nó không cho phép bỏ qua giả định nghiệp vụ hoặc sự ổn định của đơn vị tiền và kỳ đo.

## 7. Bảng tra cứu: chọn thang cho các biến khảo sát thường gặp

| Biến và câu hỏi thực tế | Thang đo phù hợp | Vì sao? | Thống kê thường dùng |
| --- | --- | --- | --- |
| **respondent_id** — mã R001, R002... | **Định danh** | Dùng để nhận diện người; thứ tự mã không là mức độ. | COUNT DISTINCT ID, kiểm tra khóa. |
| **channel** — web/app/store | **Định danh** | Các kênh là loại, không có thứ tự hơn/kém cố hữu. | Số người, %, mode. |
| **payment_method** — thẻ/ví/chuyển khoản | **Định danh** | Tên loại phương thức. | Tần suất, bảng chéo. |
| **used_coupon** — Có/Không | **Định danh nhị phân** | Hai loại câu trả lời. | % Có, số Có/Không; mã 1/0 chỉ để tính tỷ lệ. |
| **tier** — Free/Basic/Plus | **Thứ bậc nếu hợp đồng sản phẩm xếp bậc như vậy** | Có mức bậc, không mặc định khoảng cách giá trị bằng nhau. | Phân bố bậc, median/mode bậc. |
| **satisfaction_1to5** | **Thứ bậc** | Trật tự rõ; chênh lệch trải nghiệm giữa mức chưa được xác thực. | % theo mức, top-two-box, median. |
| **recommend_0to10** | **Thứ bậc đối với câu trả lời gốc** | Thứ tự từ ít đến nhiều; chênh lệch tâm lý chưa chắc bằng nhau. | Phân bố, NPS theo nhóm 0–6/7–8/9–10. |
| **income_band** — dưới 5m/5–10m/10m+ | **Thứ bậc** | Khoảng có thứ tự, độ rộng không bằng nhau và cận trên mở. | % theo band, median band. |
| **temperature_c** | **Khoảng** | Chênh lệch °C có nghĩa, 0°C không phải vắng nhiệt độ. | Mean, chênh lệch, phân tán. |
| **survey_timestamp** | **Mốc thời gian; chênh lệch kiểu khoảng** | Các thời điểm có thể cách nhau bao lâu; gốc biểu diễn tùy quy ước. | Chênh lệch thời điểm, xu hướng theo thời gian. |
| **waiting_minutes** — số phút chờ | **Tỷ lệ** | 0 là không chờ; chênh lệch và tỷ số thời lượng có nghĩa. | Mean, median, p90, tỷ lệ vượt ngưỡng. |
| **orders_30d** — số đơn trong 30 ngày | **Tỷ lệ, rời rạc** | 0 đơn là không mua; 4 đơn gấp đôi 2 đơn. | Tổng, mean, phân bố, % không mua. |
| **spend_vnd_30d** — chi tiêu trong 30 ngày | **Tỷ lệ** theo hợp đồng không âm | 0 VND là không chi tiêu; các số tiền cùng đơn vị có thể so tỷ số. | Tổng, mean, median, phân vị, phân khúc. |
| **age_years** — tuổi tính theo thời lượng | **Tỷ lệ** | 0 tuổi là mốc bắt đầu thời lượng từ khi sinh. | Mean/median/phân bố; kiểm tra độ chính xác. |
| **age_band** — 18–24, 25–34... | **Thứ bậc** | Đã nhóm tuổi thành các khoảng, mất giá trị tuổi chính xác. | Số người, %, median band. |
| **postal_code** — mã bưu chính gồm các chữ số | **Định danh** | Số chỉ là mã địa bàn; không lấy mean hay so tỷ số. | Tần suất, nhóm địa lý. |

**Chú ý:** Thang đo phụ thuộc cách **đặt câu hỏi và quy tắc vận hành**, không chỉ tên biến. Chẳng hạn **tier** là thứ bậc nếu Free < Basic < Plus được định nghĩa và ổn định; nếu ba tên chỉ các **gói chức năng khác nhau không có thứ hạng thống nhất**, hãy coi chúng là **định danh**. Đối với một timestamp, cần dùng thao tác thời gian chuyên dụng, không trừ các chuỗi ngày hay lấy mean các mã ngày tùy tiện.

## 8. Bộ dữ liệu khảo sát giả định

Giả sử nhóm phân tích khảo sát **12 người trả lời hợp lệ** về trải nghiệm một dịch vụ. Mỗi dòng là **một người trả lời**, respondent_id duy nhất. Dữ liệu và các ngưỡng trong bài đều **giả định**, chỉ dùng để thực hành; mẫu 12 người **không đại diện cho toàn bộ khách hàng** và không đủ để khẳng định tác động của kênh hoặc gói sản phẩm.

Định nghĩa các trường:

- **channel:** kênh người trả lời dùng chủ yếu, chọn một trong web/app/store.
- **tier:** thứ bậc gói dịch vụ theo quy tắc **Free < Basic < Plus**.
- **satisfaction:** một câu hỏi hài lòng **1 đến 5** đã gắn nhãn như mục 4.
- **recommend:** điểm sẵn sàng giới thiệu **0 đến 10**.
- **wait_min:** thời lượng chờ gần nhất (phút), từ 0 trở lên.
- **orders_30d:** số đơn trong 30 ngày gần nhất.
- **spend_vnd:** tổng chi tiêu mua hàng 30 ngày, VND, không âm; người không mua có giá trị **0 hợp lệ**.

| respondent_id | channel | tier | satisfaction | recommend | wait_min | orders_30d | spend_vnd |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| R01 | web | Free | 2 | 4 | 12 | 0 | 0 |
| R02 | app | Basic | 4 | 8 | 5 | 2 | 150.000 |
| R03 | web | Plus | 5 | 10 | 3 | 3 | 300.000 |
| R04 | store | Basic | 3 | 7 | 8 | 1 | 80.000 |
| R05 | app | Plus | 4 | 9 | 6 | 4 | 420.000 |
| R06 | web | Free | 1 | 2 | 20 | 0 | 0 |
| R07 | app | Basic | 4 | 8 | 4 | 2 | 180.000 |
| R08 | store | Free | 3 | 6 | 10 | 1 | 50.000 |
| R09 | web | Plus | 5 | 10 | 2 | 5 | 600.000 |
| R10 | app | Free | 2 | 5 | 15 | 0 | 0 |
| R11 | store | Basic | 4 | 9 | 7 | 2 | 200.000 |
| R12 | app | Plus | 5 | 10 | 3 | 4 | 500.000 |

### 8.1. Kết quả kiểm tra nền

| Đại lượng | Kết quả trên mẫu |
| --- | --- |
| Số người trả lời hợp lệ | **12** |
| Kênh chính | **app 5**, **web 4**, **store 3** |
| Gói dịch vụ | **Free 4**, **Basic 4**, **Plus 4** |
| Phân bố hài lòng 1/2/3/4/5 | **1 / 2 / 2 / 4 / 3** người |
| Median mức hài lòng | **Mức 4 — Hài lòng** |
| Top-two-box hài lòng (4 hoặc 5) | **7/12 = 58,33%** |
| NPS: promoter/passive/detractor | **5 / 3 / 4** |
| NPS | **+8,33 điểm NPS** |
| Tổng thời gian chờ | **95 phút** trên 12 quan sát |
| Mean thời gian chờ | **95/12 ≈ 7,92 phút** |
| Median thời gian chờ | **6,5 phút** |
| Tổng số đơn 30 ngày | **24 đơn** |
| Tổng chi tiêu 30 ngày | **2.480.000 VND** |
| Người không mua trong kỳ | **3/12 = 25%** |

Đừng suy ra “app tốt hơn web” chỉ vì 5 người chọn app và 4 người chọn web: đó chỉ là **tần suất của một mẫu rất nhỏ**, không phải mức độ hiệu quả theo số người dùng hay lượng truy cập của từng kênh.

## 9. Phân tích đúng theo từng thang đo

### 9.1. Với định danh: tần suất, tỷ lệ và mode

Biến channel có:

\[
P_{\text{mẫu}}(\text{app})=\frac{5}{12}\approx41{,}67\%,
\]

\[
P_{\text{mẫu}}(\text{web})=\frac{4}{12}=33{,}33\%,
\quad
P_{\text{mẫu}}(\text{store})=\frac{3}{12}=25\%.
\]

Tổng tỷ trọng của ba kênh = **100%** vì mỗi người chỉ có **một kênh chính** và không ai thiếu câu trả lời trong bộ dữ liệu mẫu.

**Mode = app**. Không tính **median** hoặc **mean** của mã kênh; nếu muốn so sánh kênh nào được chọn nhiều hơn, hãy dùng **số người và tỷ lệ phần trăm**.

### 9.2. Với thứ bậc: phân bố và tỷ lệ vượt ngưỡng

Phân bố satisfaction trong 12 người:

| Mức hài lòng | Số người | Tỷ lệ |
| --- | ---: | ---: |
| 1 — Rất không hài lòng | 1 | 8,33% |
| 2 — Không hài lòng | 2 | 16,67% |
| 3 — Trung lập | 2 | 16,67% |
| 4 — Hài lòng | 4 | 33,33% |
| 5 — Rất hài lòng | 3 | 25,00% |
| **Tổng** | **12** | **100%** |

Sắp xếp các mức thu được:

\[
1,\ 2,\ 2,\ 3,\ 3,\ 4,\ 4,\ 4,\ 4,\ 5,\ 5,\ 5.
\]

Hai giá trị giữa là vị trí 6 và 7, đều là mức 4, nên **median = mức 4**. **Mode cũng là mức 4** vì có bốn người chọn.

Top-two-box:

\[
\frac{\#(\text{satisfaction}\in\{4,5\})}
{\#(\text{trả lời satisfaction hợp lệ})}
=\frac{7}{12}\approx58{,}33\%.
\]

Đây là **tỷ lệ người chọn hai mức hài lòng cao nhất**, không phải “mức hài lòng trung bình bằng 58,33%”. Nếu tính mean của mã 1–5 và báo như một KPI phụ, cần công bố **giả định khoảng cách các mức** và cung cấp phân bố hoặc các tỷ lệ ngưỡng kèm theo.

### 9.3. Với điểm khuyến nghị: NPS khác tỷ lệ promoter

Trong 12 người:

- **Promoter (9–10):** R03, R05, R09, R11, R12 = **5 người**.
- **Passive (7–8):** R02, R04, R07 = **3 người**.
- **Detractor (0–6):** R01, R06, R08, R10 = **4 người**.

\[
\begin{aligned}
\mathrm{NPS}
&=100\left(\frac{5}{12}-\frac{4}{12}\right)\\
&=\frac{100}{12}\\
&\approx +8{,}33\ \text{điểm NPS}.
\end{aligned}
\]

**Tỷ lệ promoter = 5/12 ≈ 41,67%**; **NPS = +8,33 điểm**. Đây là **hai đại lượng khác nhau**; không gọi NPS +8,33 là “8,33% người hài lòng”. Tỷ lệ promoter và detractor đều có mẫu số là người **trả lời câu hỏi khuyến nghị hợp lệ**.

Nếu một người bỏ qua câu hỏi khuyến nghị, không tự cho người đó điểm **0**: điểm 0 là một câu trả lời hợp lệ thuộc **detractor**, còn bỏ trống là **missing** và phải được quản lý riêng.

### 9.4. Với ratio: tổng, trung bình và tỷ lệ có mẫu số rõ

Thời gian chờ:

\[
\overline{\text{wait\_min}}=\frac{95}{12}
\approx7{,}92\ \text{phút}.
\]

Khi sắp xếp:

\[
2,\ 3,\ 3,\ 4,\ 5,\ 6,\ 7,\ 8,\ 10,\ 12,\ 15,\ 20.
\]

Median = \((6+7)/2=6{,}5\) phút. Mean cao hơn median vì các thời gian chờ **15 và 20 phút** kéo trung bình lên, nhưng điều đó **không chứng minh** 15 hay 20 phút là lỗi nhập liệu.

Số đơn 30 ngày:

\[
\text{Mean số đơn/người trả lời}
=\frac{24}{12}=2\ \text{đơn/người trong 30 ngày}.
\]

**Ba người không mua** có orders_30d = 0 hợp lệ và vẫn thuộc mẫu số 12 khi câu hỏi là “trung bình trên mọi người trả lời”.

Chi tiêu:

\[
\text{Mean chi tiêu/người trả lời}
=\frac{2.480.000}{12}
\approx206.666{,}67\ \text{VND/người}.
\]

Nếu đổi câu hỏi thành “trung bình trên **người đã mua**” thì mẫu số là **9**:

\[
\frac{2.480.000}{9}
\approx275.555{,}56\ \text{VND/người đã mua}.
\]

Hai giá trị đều có phép tính hợp lệ, nhưng trả lời **hai câu hỏi khác nhau**. Không được tự loại người có chi tiêu **0 thật** rồi vẫn gắn nhãn “trung bình mọi khách”.

### 9.5. So sánh theo kênh không tự chứng minh quan hệ nhân quả

Top-two-box hài lòng theo kênh của bộ mẫu:

| Kênh | Người có satisfaction 4 hoặc 5 | Số người trả lời | Tỷ lệ |
| --- | ---: | ---: | ---: |
| app | 4 | 5 | 80,00% |
| web | 2 | 4 | 50,00% |
| store | 1 | 3 | 33,33% |

Đây là **mô tả 12 người**; có thể khác do gói dịch vụ, tình huống hỗ trợ hoặc cách người dùng tự chọn kênh. Không kết luận “dùng app làm hài lòng hơn” nếu chưa có thiết kế phù hợp để xét các yếu tố gây nhiễu.

## 10. Thiết kế câu hỏi để thang đo thực sự có ý nghĩa

### 10.1. Hỏi một khái niệm mỗi câu

Không hỏi: **“Bạn có hài lòng với giá và tốc độ hỗ trợ không?”** bằng một thang 1–5. Người trả lời có thể hài lòng với giá nhưng không hài lòng với tốc độ; câu hỏi gộp hai khái niệm khiến câu trả lời khó diễn giải.

Nên tách:

- **“Bạn hài lòng với giá dịch vụ ở mức nào?”**
- **“Bạn hài lòng với thời gian phản hồi hỗ trợ ở mức nào?”**

Hai câu có thể dùng cùng năm nhãn trả lời nhưng đo **hai cấu trúc khác nhau**. Không tự cộng hoặc lấy mean mà gọi là một chỉ số chất lượng chung nếu chưa có định nghĩa và kiểm định.

### 10.2. Đặt nhãn và chiều thang nhất quán

Thang hài lòng 1–5 nên có nhãn rõ, ít nhất ở hai đầu và lý tưởng là toàn bộ mức:

| Điểm | Nhãn |
| ---: | --- |
| 1 | Rất không hài lòng |
| 2 | Không hài lòng |
| 3 | Trung lập |
| 4 | Hài lòng |
| 5 | Rất hài lòng |

Giữ cùng chiều **điểm càng cao → hài lòng càng cao** qua các câu để giảm nhầm lẫn. Nếu một câu được đảo chiều có chủ đích, phải **đảo mã có kiểm soát** trước khi xây chỉ số tổng hợp và giữ metadata phiên bản bảng hỏi.

Không đưa **“Không biết/Không áp dụng”** vào chung mã 3 = Trung lập. Trung lập nghĩa là có đánh giá ở giữa; **không biết** nghĩa là không đủ thông tin để đánh giá, còn **không áp dụng** nghĩa là câu hỏi không liên quan.

### 10.3. Các phương án trả lời phải đủ và không chồng lắp

Đối với nhóm thu nhập, các mức như:

- **Dưới 5 triệu VND/tháng**.
- **Từ 5 đến dưới 10 triệu**.
- **Từ 10 đến dưới 20 triệu**.
- **Từ 20 triệu trở lên**.

phải quy định rõ biên, để người có thu nhập đúng **10 triệu** không thuộc cả hai nhóm. Nếu khảo sát có quyền từ chối, thêm **“Không muốn trả lời”** như **mã thiếu có lý do**, không gộp thành một band thu nhập thấp.

Nếu cần mean thu nhập thực tế, hãy hỏi **giá trị số và đơn vị** nếu phù hợp về trải nghiệm/quyền riêng tư. Khi chỉ có band, có thể tính tỷ trọng theo band; không tự lấy mean các mã band 1–4 làm tiền thu nhập trung bình.

### 10.4. Có kỳ hồi tưởng và đơn vị đo rõ

Câu “Bạn có thường mua không?” dễ dẫn đến diễn giải khác nhau giữa người trả lời. Nếu mục tiêu là đếm chính xác, hỏi:

> “Trong **30 ngày gần nhất**, bạn đã hoàn tất bao nhiêu **đơn hàng** trên dịch vụ này?”

Trường trả lời là số nguyên không âm, thang **ratio**. Nếu mục tiêu chỉ là cảm nhận về tần suất, dùng các mức **chưa bao giờ / hiếm khi / thỉnh thoảng / thường xuyên** với định nghĩa rõ; khi ấy là **ordinal**.

Tương tự, hỏi “Bạn phải đợi bao lâu?” cần ghi **phút** và điểm bắt đầu/kết thúc đợi. Nếu một người bỏ qua trường thời gian vì không nhớ, đó không phải 0 phút.

### 10.5. Tránh dẫn dắt và tác động của thứ tự

“Dịch vụ của chúng tôi rất nhanh, bạn có đồng ý không?” có thể khiến câu trả lời bị dẫn dắt. Cách trung tính hơn:

> “Bạn đánh giá tốc độ phản hồi của dịch vụ vừa qua như thế nào?”

Thứ tự các lựa chọn, ngữ cảnh câu hỏi trước đó và khác biệt giữa ngôn ngữ/thiết bị cũng có thể ảnh hưởng đến cách dùng thang. Với nghiên cứu quan trọng, nên **thử nghiệm bảng hỏi (pilot)**, phỏng vấn nhận thức (*cognitive interviewing*) và ghi nhận thay đổi phiên bản.

## 11. Thiếu dữ liệu, logic bỏ qua và mã hóa: không nhầm với thang đo

### 11.1. Phân biệt ba trường hợp không có câu trả lời

| Tình huống | Ví dụ | Cách xử lý gợi ý |
| --- | --- | --- |
| **Không biết / không nhớ** | Người dùng không nhớ phút đợi. | Missing có lý do, không gán 0 phút. |
| **Không áp dụng (N/A)** | Người chưa từng liên hệ hỗ trợ không được hỏi thời gian chờ hỗ trợ. | Logic bỏ qua; không đưa vào mẫu số của câu hỏi chỉ áp dụng cho người đã liên hệ. |
| **Từ chối trả lời** | Người dùng không muốn khai thu nhập. | Missing riêng, bảo đảm quyền riêng tư; đánh giá khả năng sai lệch không phản hồi. |

Một giá trị **0 hợp lệ** rất khác:

- 0 đơn trong 30 ngày = có trả lời, không mua.
- 0 phút đợi = không phải chờ, nếu định nghĩa thời gian cho phép.
- Điểm khuyến nghị 0/10 = câu trả lời thấp nhất, không phải missing.

Không đưa các nhãn **“Không biết”**, **“Khác”**, **“Không áp dụng”** vào cùng một số chung như −1 rồi tính mean trực tiếp. Nếu phải lưu mã kỹ thuật, cần tách **giá trị đo** và **lý do không có giá trị**, kèm quy tắc loại trừ khỏi phép tính.

### 11.2. Data type và measurement scale là hai lớp khác nhau

| Cột | Kiểu lưu có thể dùng | Thang đo thực |
| --- | --- | --- |
| channel | string, factor, category, hoặc int mã hóa | Nominal |
| tier | ordered category hoặc nhãn string | Ordinal nếu bậc được xác định |
| satisfaction | integer 1–5 hoặc ordered category | Ordinal |
| temperature_c | float | Interval |
| orders_30d | integer | Ratio |
| wait_min | integer/float | Ratio |
| respondent_id | string hoặc integer | Nominal |

Đổi từ **string sang integer** không biến ordinal thành interval. Đổi **0/1** của một câu Có/Không thành kiểu int chỉ giúp tính tỷ lệ Có bằng mean của cờ nhị phân, không có nghĩa câu hỏi ban đầu đã trở thành phép đo liên tục có đơn vị.

### 11.3. Quy tắc tính mẫu số

Khi báo tỷ lệ hài lòng:

\[
\text{Top-two-box}
=\frac{\text{số người trả lời hợp lệ chọn 4 hoặc 5}}
{\text{số người trả lời hợp lệ câu hài lòng}}.
\]

Không lấy mọi người được mời khảo sát làm mẫu số mà không nói đó là **tỷ lệ trên người được mời**, một chỉ số khác. Trong khảo sát thật, **số người mời**, **số mở khảo sát**, **số hoàn tất**, **số trả lời mỗi câu** có thể khác nhau và cần trình bày riêng.

Nếu 12 người hoàn tất khảo sát nhưng chỉ 10 trả lời câu thời gian chờ, mean thời gian chờ phải xử lý **10 giá trị hợp lệ** và đánh giá hai câu thiếu, không mặc định chia cho 12 hoặc điền 0.

## 12. Chọn phép thống kê và biểu đồ theo thang đo

| Thang | Mô tả thường dùng | Biểu đồ thường dùng | Điều cần tránh |
| --- | --- | --- | --- |
| **Nominal** | COUNT, %, mode, bảng chéo | Biểu đồ cột, cột nhóm/stack | Mean/median của mã loại; diễn giải thứ tự không có thật. |
| **Ordinal** | Tỷ lệ từng mức, median, mode, % trên/dưới ngưỡng | Cột xếp hạng, stacked Likert, biểu đồ tỷ lệ | Khẳng định khoảng cách mã bằng nhau hoặc “gấp đôi cảm xúc”. |
| **Interval** | Mean, median, chênh lệch, độ lệch chuẩn | Histogram, boxplot, điểm/đường theo thời gian | Tỷ lệ của chính giá trị gốc nếu 0 là quy ước. |
| **Ratio** | Tổng, mean, median, phân vị, tỷ số có ý nghĩa | Histogram, boxplot, scatter, đường theo thời gian | Chia cho 0; sai đơn vị/kỳ đo; coi null là 0. |

Ví dụ **biểu đồ hài lòng** nên thể hiện tỷ lệ mức 1, 2, 3, 4, 5 hoặc gộp top-two-box với nhãn rõ. Còn **thời gian chờ** có thể dùng histogram hoặc boxplot để nhìn thấy đuôi dài. Nếu kết hợp hai biến, hãy chọn biểu đồ theo **từng biến** và câu hỏi: chẳng hạn boxplot thời gian chờ (ratio) theo kênh (nominal).

**Không phải cứ biến ratio là phân phối chuẩn:** thời gian chờ và chi tiêu thường lệch phải. Mean hữu ích nhưng nên đi cùng median, các phân vị và số quan sát. Đối với ordinal, hãy cho người đọc xem phân bố thay vì chỉ duy nhất một chỉ số được làm tròn.

## 13. Thực hành Python/pandas: lưu đúng ý nghĩa và tính đúng chỉ số

Đoạn mã dưới đây **tự tạo toàn bộ 12 dòng** của bộ khảo sát ở mục 8, không cần tệp ngoài. Có thể chạy tuần tự trong Python với **pandas** và **NumPy**. Tên và giá trị là giả định, không chứa thông tin của người dùng thật.

### 13.1. Tạo bảng và kiểm tra hợp đồng dữ liệu

~~~python
import pandas as pd
import numpy as np

survey = pd.DataFrame([
    ("R01", "web",   "Free",  2,  4, 12, 0,      0),
    ("R02", "app",   "Basic", 4,  8,  5, 2, 150000),
    ("R03", "web",   "Plus",  5, 10,  3, 3, 300000),
    ("R04", "store", "Basic", 3,  7,  8, 1,  80000),
    ("R05", "app",   "Plus",  4,  9,  6, 4, 420000),
    ("R06", "web",   "Free",  1,  2, 20, 0,      0),
    ("R07", "app",   "Basic", 4,  8,  4, 2, 180000),
    ("R08", "store", "Free",  3,  6, 10, 1,  50000),
    ("R09", "web",   "Plus",  5, 10,  2, 5, 600000),
    ("R10", "app",   "Free",  2,  5, 15, 0,      0),
    ("R11", "store", "Basic", 4,  9,  7, 2, 200000),
    ("R12", "app",   "Plus",  5, 10,  3, 4, 500000),
], columns=[
    "respondent_id", "channel", "tier", "satisfaction",
    "recommend", "wait_min", "orders_30d", "spend_vnd"
])

assert len(survey) == 12
assert survey["respondent_id"].notna().all()
assert survey["respondent_id"].is_unique
assert survey.notna().all().all()  # Chỉ với dữ liệu mẫu đầy đủ.
assert survey["channel"].isin(["web", "app", "store"]).all()
assert survey["tier"].isin(["Free", "Basic", "Plus"]).all()
assert survey["satisfaction"].between(1, 5).all()
assert survey["recommend"].between(0, 10).all()
assert survey["wait_min"].ge(0).all()
assert survey["orders_30d"].ge(0).all()
assert survey["spend_vnd"].ge(0).all()

# Lưu thứ tự thật của bậc dịch vụ, không tự sắp alphabet.
survey["tier"] = pd.Categorical(
    survey["tier"],
    categories=["Free", "Basic", "Plus"],
    ordered=True
)

print(survey.head())
~~~

**Kiểm tra khóa** rất quan trọng: một dòng là **một người trả lời**. Nếu respondent_id bị lặp do gửi biểu mẫu hai lần, không nên đếm cả hai như hai người; cần có quy tắc xử lý bản ghi lặp và phiên bản khảo sát phù hợp.

### 13.2. Định danh và thứ bậc

~~~python
# Nominal: đếm, tỷ lệ và mode của kênh.
channel_counts = survey["channel"].value_counts()
channel_share = survey["channel"].value_counts(normalize=True)
print(channel_counts)
print((100 * channel_share).round(2))

assert channel_counts.to_dict() == {
    "app": 5, "web": 4, "store": 3
}
assert survey["channel"].mode().tolist() == ["app"]

# Ordinal: tần suất từng mức và top-two-box.
satisfaction_counts = (
    survey["satisfaction"]
    .value_counts()
    .reindex([1, 2, 3, 4, 5], fill_value=0)
)
top_two = survey["satisfaction"].ge(4).mean()
median_level = survey["satisfaction"].median()
mode_levels = survey["satisfaction"].mode().tolist()

assert satisfaction_counts.tolist() == [1, 2, 2, 4, 3]
assert np.isclose(top_two, 7 / 12)
assert median_level == 4
assert mode_levels == [4]
print("Top-two-box:", f"{top_two:.2%}")
~~~

**Vì sao dùng mean của cờ True/False được?** Trong biểu thức satisfaction >= 4, mỗi người tạo **một cờ** True/False; khi chuyển ngầm sang 1/0, mean của cờ chính là **tỷ trọng đáp ứng ngưỡng**. Điều này **không** đồng nghĩa ta đã coi chính bản thân thang hài lòng 1–5 là thang khoảng.

### 13.3. Tính NPS đúng mẫu số

~~~python
survey["nps_group"] = np.select(
    [
        survey["recommend"].between(0, 6),
        survey["recommend"].between(7, 8),
        survey["recommend"].between(9, 10),
    ],
    ["Detractor", "Passive", "Promoter"],
    default="INVALID"
)
assert not survey["nps_group"].eq("INVALID").any()

nps_counts = survey["nps_group"].value_counts()
promoters = int(nps_counts["Promoter"])
passives = int(nps_counts["Passive"])
detractors = int(nps_counts["Detractor"])
valid_n = len(survey)

nps = 100 * (promoters - detractors) / valid_n
assert (promoters, passives, detractors) == (5, 3, 4)
assert np.isclose(nps, 100 / 12)

print("Promoter / Passive / Detractor:",
      promoters, passives, detractors)
print(f"NPS: {nps:+.2f} điểm")
~~~

Nếu dữ liệu thật có recommend **null**, hãy **lọc người trả lời hợp lệ** trước khi phân loại; không chuyển null thành Detractor. Nếu câu trả lời ngoài phạm vi 0–10, cần giữ trạng thái lỗi để điều tra, không tự cắt về cận gần nhất.

### 13.4. Ratio: tổng và trung bình đúng cấp

~~~python
wait_mean = survey["wait_min"].mean()
wait_median = survey["wait_min"].median()
total_orders = survey["orders_30d"].sum()
total_spend = survey["spend_vnd"].sum()
mean_spend_all = survey["spend_vnd"].mean()

purchasers = survey.loc[survey["orders_30d"].gt(0)]
mean_spend_purchasers = purchasers["spend_vnd"].mean()

assert survey["wait_min"].sum() == 95
assert np.isclose(wait_mean, 95 / 12)
assert wait_median == 6.5
assert total_orders == 24
assert total_spend == 2_480_000
assert survey["orders_30d"].eq(0).sum() == 3
assert len(purchasers) == 9
assert np.isclose(mean_spend_all, 2_480_000 / 12)
assert np.isclose(mean_spend_purchasers, 2_480_000 / 9)

print("Mean chờ:", round(wait_mean, 2), "phút")
print("Median chờ:", wait_median, "phút")
print("Tổng chi:", total_spend, "VND")
print("Mean chi / người trả lời:", round(mean_spend_all, 2))
print("Mean chi / người mua:", round(mean_spend_purchasers, 2))
~~~

Tập **người mua** ở đây được xác định bằng **orders_30d > 0**. Vì hợp đồng mẫu có số đơn và chi tiêu nhất quán, có 9 người mua. Với dữ liệu thật, phải kiểm tra các trường hợp **có đơn nhưng amount thiếu** hoặc **hoàn tiền làm giá trị ròng bằng 0**, thay vì tự suy luận người không mua từ spend = 0 trong mọi định nghĩa.

### 13.5. So sánh tỷ lệ theo nhóm và tránh ngầm nhân dòng

~~~python
by_channel = (
    survey.assign(top_two=survey["satisfaction"].ge(4))
    .groupby("channel", as_index=False)
    .agg(
        respondents=("respondent_id", "nunique"),
        satisfied=("top_two", "sum"),
        total_spend_vnd=("spend_vnd", "sum"),
        mean_wait_min=("wait_min", "mean"),
    )
)
by_channel["top_two_share"] = (
    by_channel["satisfied"] / by_channel["respondents"]
)

print(by_channel.sort_values("channel"))
assert by_channel["respondents"].sum() == 12
assert by_channel["satisfied"].sum() == 7
assert by_channel["total_spend_vnd"].sum() == 2_480_000
~~~

Kết quả số người hài lòng top-two-box phải là **app 4/5**, **web 2/4**, **store 1/3**. Khi phân tích dữ liệu khảo sát thật, có thể có nhiều câu trả lời trên một respondent_id hoặc cùng người trả lời nhiều đợt; trước khi nhóm phải chốt **một lần trả lời mỗi người hay mỗi đợt** làm grain.

## 14. Thực hành R: factor không quyết định thang đo thay nhà phân tích

Đoạn R sau tạo cùng **12 quan sát**. Sử dụng **base R**, không bắt buộc cài gói bổ sung.

~~~r
survey <- data.frame(
  respondent_id = sprintf("R%02d", 1:12),
  channel = c(
    "web", "app", "web", "store", "app", "web",
    "app", "store", "web", "app", "store", "app"
  ),
  tier = c(
    "Free", "Basic", "Plus", "Basic", "Plus", "Free",
    "Basic", "Free", "Plus", "Free", "Basic", "Plus"
  ),
  satisfaction = c(2, 4, 5, 3, 4, 1, 4, 3, 5, 2, 4, 5),
  recommend = c(4, 8, 10, 7, 9, 2, 8, 6, 10, 5, 9, 10),
  wait_min = c(12, 5, 3, 8, 6, 20, 4, 10, 2, 15, 7, 3),
  orders_30d = c(0, 2, 3, 1, 4, 0, 2, 1, 5, 0, 2, 4),
  spend_vnd = c(
    0, 150000, 300000, 80000, 420000, 0,
    180000, 50000, 600000, 0, 200000, 500000
  ),
  stringsAsFactors = FALSE
)

# channel là nominal: dùng factor không có thứ tự.
survey$channel <- factor(
  survey$channel,
  levels = c("web", "app", "store")
)

# tier là ordinal vì quy tắc sản phẩm định nghĩa thứ bậc.
survey$tier <- factor(
  survey$tier,
  levels = c("Free", "Basic", "Plus"),
  ordered = TRUE
)

stopifnot(nrow(survey) == 12L)
stopifnot(!anyDuplicated(survey$respondent_id))
stopifnot(!anyNA(survey))
stopifnot(all(survey$satisfaction %in% 1:5))
stopifnot(all(survey$recommend %in% 0:10))
stopifnot(all(survey$wait_min >= 0))
stopifnot(sum(survey$orders_30d) == 24)
stopifnot(sum(survey$spend_vnd) == 2480000)
~~~

Đếm và tính thước đo:

~~~r
# Nominal: tần suất kênh.
print(table(survey$channel))
# web 4, app 5, store 3.

# Ordinal: tần suất, median mã đã được định nghĩa và top-two.
print(table(survey$satisfaction))
stopifnot(median(survey$satisfaction) == 4)
top_two <- mean(survey$satisfaction >= 4)
stopifnot(isTRUE(all.equal(top_two, 7 / 12)))

# NPS: hai tỷ lệ trên cùng mẫu hợp lệ, đổi ra điểm.
promoter <- survey$recommend >= 9
detractor <- survey$recommend <= 6
nps <- 100 * (mean(promoter) - mean(detractor))
stopifnot(sum(promoter) == 5)
stopifnot(sum(detractor) == 4)
stopifnot(isTRUE(all.equal(nps, 100 / 12)))

# Ratio: thời lượng, đơn và chi tiêu.
stopifnot(sum(survey$wait_min) == 95)
stopifnot(isTRUE(all.equal(mean(survey$wait_min), 95 / 12)))
stopifnot(median(survey$wait_min) == 6.5)

mean_spend_all <- mean(survey$spend_vnd)
mean_spend_buyers <- mean(
  survey$spend_vnd[survey$orders_30d > 0]
)

print(c(
  top_two_share = top_two,
  NPS_points = nps,
  mean_spend_all = mean_spend_all,
  mean_spend_buyers = mean_spend_buyers
))
~~~

Trong R, **factor** có thể biểu diễn category không thứ tự; **ordered factor** có thể lưu thứ tự nhóm. Nhưng thao tác **as.numeric(factor(...))** thường trả **mã mức**, không phải số đo thật; không được tính mean của mã factor và gọi là giá trị tiền hoặc khoảng cách tâm lý.

Một lưu ý nữa: hàm **mode() của base R** trả **kiểu lưu trữ** chứ không phải “mode thống kê”. Nếu muốn hạng mục phổ biến nhất, dùng **table()**, xem tần suất lớn nhất và xử lý trường hợp có nhiều hạng mục đồng hạng.

## 15. Thang đo đúng chưa đủ: tính hợp lệ, độ tin cậy và thiết kế mẫu

### 15.1. Validity: biến có đo đúng khái niệm không?

Một câu hỏi satisfaction 1–5 có thể **được mã hóa đúng là ordinal** nhưng chưa chắc đo đúng **mức hài lòng tổng thể** nếu câu hỏi chỉ nói về tốc độ của một lần hỗ trợ.

Các câu hỏi cần kiểm tra:

- **Content validity:** nội dung câu hỏi có bao phủ khái niệm cần đo không?
- **Construct validity:** câu trả lời có phản ánh đúng cấu trúc lý thuyết, thay vì đo một biến khác?
- **Criterion validity:** thang đo có liên hệ với một tiêu chuẩn bên ngoài thích hợp theo dự kiến không?

Ví dụ, NPS là thước đo **ý định giới thiệu tự báo cáo** theo một cách đặt câu hỏi; nó **không trực tiếp đo số lượt giới thiệu thực tế**, giá trị vòng đời khách hoặc quan hệ nhân quả với doanh thu.

### 15.2. Reliability: phép đo có ổn định không?

Nếu cùng một khái niệm được hỏi bằng nhiều mục, có thể đánh giá **độ nhất quán giữa các mục** và khả năng lặp lại theo điều kiện đo phù hợp. Tuy nhiên, một thang đo có thể cho kết quả ổn định mà vẫn **không đúng khái niệm**. Độ tin cậy và tính hợp lệ là hai yêu cầu khác nhau.

Khi gộp nhiều mục Likert, cần lưu ý:

- Mỗi mục có cùng chiều giá trị cao/thấp không?
- Có mục đảo chiều cần mã hóa lại không?
- Các mục có thật sự thuộc cùng cấu trúc không?
- Các nhóm ngôn ngữ, thiết bị hoặc phân khúc có hiểu các nhãn giống nhau không (**measurement invariance**)?

Không coi việc tính được một mean là chứng minh thang đo đã hợp lệ.

### 15.3. Tỷ lệ trong mẫu khảo sát khác tỷ lệ quần thể

Bộ 12 người ở bài là **mẫu giả định**, không có thiết kế lấy mẫu ngẫu nhiên hay cơ chế trọng số. Top-two-box **7/12** chỉ là tỷ lệ trong chính bộ dữ liệu ấy. Không được công bố rằng “58,33% toàn bộ khách hàng hài lòng” nếu những người có xu hướng trả lời khác người không trả lời.

Các nguồn sai lệch:

- **Coverage bias:** khảo sát chỉ xuất hiện trong app, bỏ qua người chủ yếu dùng web hoặc cửa hàng.
- **Nonresponse bias:** người rất hài lòng hoặc rất bất mãn có thể trả lời nhiều hơn.
- **Self-selection:** người chủ động mở khảo sát không đại diện cho toàn bộ khách.
- **Recall bias:** người dùng nhớ sai số lần mua/thời gian chờ 30 ngày.
- **Response bias:** câu hỏi dẫn dắt, thiên hướng chọn mức giữa hoặc chọn cực trị.

Trước khi suy rộng, cần biết **quần thể đích**, cách mời và chọn mẫu, tỷ lệ phản hồi, cơ chế thiếu dữ liệu và mục tiêu dùng trọng số.

### 15.4. Trọng số khảo sát: ví dụ độc lập

Giả sử quần thể có **80% nhóm A**, **20% nhóm B**, nhưng mẫu được lấy **50% mỗi nhóm**. Trong mẫu, tỷ lệ hài lòng top-two-box là **40% ở A** và **80% ở B**.

Tỷ lệ không trọng số trên mẫu cân bằng:

\[
\frac{40\%+80\%}{2}=60\%.
\]

Nếu hai tỷ lệ trong từng nhóm có thể đại diện cho quần thể con tương ứng và tỷ trọng dân số 80/20 là đúng, tỷ lệ chuẩn hóa theo cơ cấu quần thể:

\[
0{,}8\times0{,}40+0{,}2\times0{,}80
=0{,}48=48\%.
\]

**60% và 48% trả lời hai cách gộp khác nhau.** Không thể sửa thiên lệch không phản hồi chỉ bằng trọng số cơ cấu nếu **ngay trong mỗi nhóm**, người trả lời vẫn khác có hệ thống với người không trả lời. Bài này **không** áp bộ trọng số giả định ấy vào 12 người ở mục 8.

### 15.5. Một tỷ lệ có thể có nhiều cách trình bày hợp lệ

Khi công bố một chỉ số khảo sát, nên nêu:

| Thành phần báo cáo | Câu hỏi cần trả lời |
| --- | --- |
| **Kỳ và quần thể** | Khảo sát ai, ở giai đoạn nào? |
| **Câu hỏi và nhãn thang** | Đã hỏi chính xác điều gì, các mức có nghĩa gì? |
| **Số người mời / số phản hồi** | Mẫu số ban đầu và số trả lời từng câu là bao nhiêu? |
| **Đơn vị phân tích** | Một người, một lượt khảo sát hay một câu trả lời? |
| **Thiếu và N/A** | Người không biết, từ chối hoặc không áp dụng có bị loại không, vì sao? |
| **Trọng số và thiết kế mẫu** | Có được thiết kế để suy rộng không, trọng số theo quần thể nào? |
| **Chỉ số trình bày** | %, median, NPS, mean hay phân bố đầy đủ; vì sao hợp với thang đo? |
| **Giới hạn suy luận** | Có thể kết luận điều gì, chưa thể kết luận điều gì? |

## 16. Checklist chọn thang đo trước khi phân tích

1. **Tên biến có gắn với câu hỏi gốc?** Không chỉ đọc tên cột hoặc số mã.
2. **Khóa và grain được xác định?** Một người có thể gửi nhiều lần khảo sát hay không?
3. **Các giá trị chỉ là loại hay có thứ tự?** Tránh mean của mã định danh.
4. **Khoảng cách giữa mức có nghĩa và bằng nhau không?** Nếu chưa chắc, ưu tiên xem mức như ordinal.
5. **Số 0 có nghĩa thật hay chỉ là nhãn?** Phân biệt ratio với interval/ordinal/nominal.
6. **Đơn vị và thời hạn rõ không?** VND trong 30 ngày, phút của lần chờ gần nhất, năm tuổi hay nhóm tuổi.
7. **Thang có hướng và cận rõ ràng không?** 1 là thấp hay cao; mức nào gồm giá trị đúng cận?
8. **Missing được phân loại?** 0 thật, không nhớ, từ chối, bỏ qua do không áp dụng là những trạng thái khác nhau.
9. **Phép tính và biểu đồ phù hợp?** Mode/% cho nominal; median/phân bố cho ordinal; chênh lệch cho interval; tổng/ratio cho ratio.
10. **Mẫu số và cơ chế lấy mẫu được công bố?** Tỷ lệ trong người trả lời không mặc định là tỷ lệ của tất cả người dùng.
11. **Thang đo đã được kiểm tra chất lượng?** Câu hỏi có đo đúng khái niệm, ổn định và nhất quán giữa các nhóm không?
12. **Có diễn giải vượt quá bằng chứng không?** Khác biệt giữa các nhóm khảo sát không tự là tác động nhân quả.

## 17. Bài tập thực hành

Các bài A–C dùng **12 người trả lời giả định** ở mục 8. Bài D và E có tình huống được nêu riêng, không gộp vào bộ 12 người.

### Bài A — Phân loại biến

Hãy gán **định danh, thứ bậc, khoảng hoặc tỷ lệ** và giải thích ngắn cho các biến:

1. Mã người trả lời R01.
2. Kênh chính web/app/store.
3. Tier Free/Basic/Plus khi có thứ tự bậc được định nghĩa.
4. Mức hài lòng một câu 1–5.
5. Điểm sẵn sàng giới thiệu 0–10.
6. Nhiệt độ phòng đo bằng °C.
7. Số phút chờ.
8. Số đơn trong 30 ngày.
9. Tổng tiền mua trong 30 ngày.
10. Nhóm tuổi 18–24, 25–34, 35–44, 45+.
11. Mã bưu chính lưu dưới dạng số.
12. Ngày/giờ thực hiện khảo sát.

Cho biết biến nào có thể dùng **mode**, biến nào có thể diễn giải **median**, biến nào có thể tính **mean** theo đơn vị đo, và biến nào có thể dùng phát biểu **“gấp đôi”**.

### Bài B — Chọn phép thống kê phù hợp

Từ 12 người ở mục 8:

1. Đếm web, app, store và tính tỷ lệ từng kênh.
2. Tìm **median, mode và top-two-box** cho satisfaction.
3. Tính số promoter, passive, detractor và NPS; phân biệt NPS với tỷ lệ promoter.
4. Tính mean và median thời gian chờ.
5. Tính số đơn trung bình, tổng chi tiêu và mean chi tiêu trên **mọi người trả lời**.
6. Tính mean chi tiêu trên **chỉ người có ít nhất một đơn**. Vì sao hai mean khác nhau?

### Bài C — Tình huống thiếu dữ liệu

Giả sử thêm **ba người mới** ngoài bộ mẫu gốc (đây là tình huống phân tích riêng):

- Người X **không mua đơn nào** trong kỳ và trả lời orders_30d = **0**.
- Người Y **không nhớ** thời gian chờ và để trống wait_min.
- Người Z **không liên hệ hỗ trợ**, vì vậy câu thời gian chờ được bỏ qua theo logic bảng hỏi (**N/A**).

Hãy giải thích:

1. Trường nào có **0 thật**, trường nào cần giữ **missing/N/A**?
2. Có nên thay mọi ô trống bằng 0 để tính mean thời gian chờ không?
3. Với một câu Likert 1–5, có nên gán **“Không biết” = 3 — Trung lập** không?
4. Cần công bố mẫu số thế nào nếu những người không liên hệ hỗ trợ không được hỏi thời gian chờ?

### Bài D — Chọn thang đo và kiểm soát sai lệch

Một đồng nghiệp nói:

> “Chúng ta mã hóa channel web = 1, app = 2, store = 3, vậy cứ dùng mean để theo dõi kênh trung bình. Mức satisfaction 4 gấp đôi mức 2, còn 20°C gấp đôi 10°C. Khách không mua cứ bỏ khỏi tính chi tiêu trung bình.”

Hãy chỉ ra **ít nhất bốn vấn đề** và nêu cách thay thế phù hợp với từng câu hỏi đo lường.

### Bài E — Trọng số và tính đại diện

Trong tình huống riêng ở mục 15.4, quần thể có **80% nhóm A**, **20% nhóm B**, trong khi mẫu có **50/50**. Tỷ lệ top-two-box theo nhóm lần lượt là **40%** và **80%**.

1. Tỷ lệ không trọng số trong mẫu cân bằng là bao nhiêu?
2. Tỷ lệ chuẩn hóa theo cơ cấu quần thể 80/20 là bao nhiêu?
3. Khi nào con số chuẩn hóa có thể là một ước lượng hợp lý cho quần thể?
4. Trọng số cơ cấu có tự sửa được thiên lệch do người bất mãn thường trả lời khảo sát hơn trong từng nhóm không?

### Tự đối chiếu

<details>
<summary>Đáp án và gợi ý</summary>

**Bài A:** 1 respondent_id **định danh**; 2 channel **định danh**; 3 tier **thứ bậc** nếu đã xác lập Free < Basic < Plus; 4 satisfaction **thứ bậc**; 5 recommend 0–10 **thứ bậc đối với câu trả lời gốc**; 6 nhiệt độ °C **khoảng**; 7 phút chờ, 8 số đơn, 9 chi tiêu VND **tỷ lệ**; 10 nhóm tuổi **thứ bậc**; 11 mã bưu chính **định danh**; 12 thời điểm khảo sát là **mốc thời gian** có chênh lệch ý nghĩa, xử lý tương tự thang khoảng khi so sánh khoảng cách giữa hai thời điểm. Mode dùng được với các nhóm phân loại và các giá trị có tần suất; median thích hợp với ordinal trở lên khi có thứ tự; mean có đơn vị đo rõ với interval/ratio và một số thang tổng hợp ordinal chỉ khi có giả định đã được nêu. Phát biểu “gấp đôi” có ý nghĩa trực tiếp với các lượng ratio cùng đơn vị, mẫu số khác 0; không với mã loại, hài lòng hoặc °C.

**Bài B:** app **5/12 = 41,67%**, web **4/12 = 33,33%**, store **3/12 = 25%**. Satisfaction có tần suất 1/2/3/4/5 là **1/2/2/4/3**; median **4**, mode **4**, top-two **7/12 ≈ 58,33%**. NPS: **5 promoter**, **3 passive**, **4 detractor**; \(100(5/12-4/12)\approx+8,33\) **điểm NPS**, khác tỷ lệ promoter \(5/12\approx41,67\%\). Mean chờ **95/12 ≈ 7,92 phút**, median **6,5 phút**. Tổng đơn **24**, mean **2 đơn/người trả lời**; tổng chi **2.480.000 VND**, mean mọi người **206.666,67 VND**. Có **9 người mua**, mean riêng người mua **275.555,56 VND**. Hai mean khác do **mẫu số và quần thể phân tích**; không được tự bỏ người mua 0 khi KPI nói về mọi người.

**Bài C:** X có **0 đơn hợp lệ**; Y có **thời gian chờ chưa biết**; Z có **câu thời gian chờ không áp dụng**. Không điền 0 cho Y hoặc Z. “Không biết” không phải “Trung lập”; phải quản lý lý do missing riêng. Mẫu số thời gian chờ chỉ gồm **những người thuộc đối tượng câu hỏi và có câu trả lời hợp lệ**, đồng thời công bố số người không áp dụng và thiếu trong những người đủ điều kiện.

**Bài D:** Mã kênh chỉ là **nhãn định danh**, không có kênh “trung bình”; dùng số người, tỷ lệ hoặc mode. Satisfaction là **thứ bậc**, mức 4 không phải gấp đôi mức 2. °C là **khoảng**, 0°C không phải vắng nhiệt độ, nên 20°C không gấp đôi 10°C về nhiệt độ tuyệt đối. Loại người không mua làm đổi mẫu số chi tiêu; nếu hỏi mean trên **mọi người**, phải giữ **0 thật**. Nếu câu hỏi chỉ dành cho người mua thì có thể lọc nhưng phải đổi nhãn KPI. Có thể bổ sung sai sót nếu đồng nghiệp còn nhầm null với 0 hoặc không kiểm tra chất lượng khảo sát.

**Bài E:** Không trọng số: **(40% + 80%)/2 = 60%**. Theo cơ cấu quần thể: **0,8 × 40% + 0,2 × 80% = 48%**. Con số 48% hợp lý khi cơ cấu đích đúng và tỷ lệ hài lòng đo được **đại diện cho từng nhóm** theo quy trình chọn mẫu/điều chỉnh thích hợp. Trọng số cơ cấu **không tự sửa** thiên lệch không phản hồi còn tồn tại trong nội bộ từng nhóm.

</details>

## Ghi nhớ

- **Nominal:** phân loại không thứ tự; dùng tần suất, tỷ lệ, mode. **Mã số không có nghĩa là đại lượng số.**
- **Ordinal:** có thứ tự, nhưng chưa chắc khoảng cách bằng nhau; ưu tiên phân bố, median, mode và tỷ lệ theo ngưỡng.
- **Interval:** so sánh chênh lệch có ý nghĩa, nhưng **mốc 0 tùy quy ước** nên không kết luận tỷ lệ “gấp đôi” từ giá trị gốc.
- **Ratio:** có số 0 mang nghĩa vắng đại lượng; phép cộng, mean, chênh lệch và tỷ số có ý nghĩa khi đúng đơn vị, quần thể và mẫu số.
- **Một câu Likert 1–5 khác một chỉ số đo lường nhiều câu đã được thẩm định.** Không tự coi mã trả lời là khoảng bằng nhau.
- **NPS là chênh lệch tỷ lệ promoter và detractor, đo bằng điểm**, không phải % hài lòng hoặc thang ratio.
- **Không biết, không áp dụng, từ chối và số 0 thật phải được phân biệt.** Chọn thang đo đúng nhưng sai mẫu số vẫn cho KPI sai.
- **Thang đo chỉ là nền tảng:** cần kiểm tra chất lượng câu hỏi, thiết kế mẫu, sự đại diện và giới hạn suy luận trước khi khuyến nghị kinh doanh.

Trước khi tính một chỉ số khảo sát, hãy hỏi: **“Tôi đang đo loại, thứ tự, chênh lệch hay một lượng có mốc 0 thật; và phép tính này có giữ đúng ý nghĩa của câu trả lời, mẫu số và quần thể không?”**
