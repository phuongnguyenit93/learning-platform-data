# Ghi lại giới hạn khi suy rộng từ nhóm tự nguyện trả lời

> **Chương:** Đo lường trong khảo sát  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Bài toán: người tự nguyện trả lời có đại diện cho mọi khách không?

Một nền tảng cho thuê gửi khảo sát hài lòng cho khách hàng. Trong nhóm **tự nguyện trả lời**, **72%** chọn mức hài lòng 4 hoặc 5 trên thang 1–5. Người quản lý định viết vào báo cáo:

> “72% khách hàng của nền tảng hài lòng.”

Câu kết luận này **chưa có căn cứ**. Từ dữ liệu ta biết tỷ lệ trong **nhóm đã trả lời khảo sát**, nhưng chưa biết tỷ lệ của **toàn bộ khách thuộc quần thể mục tiêu**. Người tự nguyện trả lời có thể khác người không trả lời về nhu cầu, trải nghiệm, mức gắn bó, thời gian rảnh, kênh thu hút hoặc khả năng nhìn thấy lời mời.

Không thể suy rằng “mẫu đủ lớn nên chắc chắn đại diện”. Ngay cả hàng nghìn câu trả lời cũng có thể phản ánh sai toàn bộ quần thể nếu cơ chế chọn người trả lời không phù hợp.

**Nội dung trọng tâm của bài** không chỉ là nhận diện sai lệch mà là **ghi lại giới hạn suy rộng trong một bản phân tích có thể kiểm toán**:

- **Đã quan sát ở ai?** Có đủ khung người được mời, đúng điều kiện tham gia và đúng thời điểm không?
- **Muốn kết luận về ai?** Nhóm tự nguyện trả lời, toàn bộ người được mời đủ điều kiện, hay toàn bộ khách đang hoạt động?
- **Những ai chưa được quan sát?** Có biết quy mô và đặc điểm nào của người không trả lời không?
- **Hiệu chỉnh được đến đâu?** Có phân bổ theo nhóm/trọng số, giả định gì và rủi ro còn lại là gì?
- **Có thể viết kết luận gì?** Mức khẳng định, khoảng thời gian, hạn chế và khuyến nghị hành động phải nhất quán với bằng chứng.

### Sau bài học, người học có thể

1. Phân biệt **quần thể mục tiêu**, **khung khảo sát**, **người được mời**, **người có trả lời hợp lệ** và **người không trả lời**.
2. Tính tỷ lệ quan sát, mức tham gia và chênh lệch cơ cấu giữa người trả lời với khung khảo sát.
3. Phân biệt **lấy mẫu xác suất**, **lời mời khảo sát có người tự nguyện tham gia** và **mẫu thuận tiện/opt-in không rõ khung**.
4. Diễn giải **selection bias, coverage bias, nonresponse bias, measurement error** mà không khẳng định những điều dữ liệu chưa chứng minh.
5. Tính hiệu chỉnh trọng số theo kênh ở mức minh họa, đồng thời ghi rõ giả định để tránh coi trọng số là giải pháp thần kỳ.
6. Lập **hồ sơ giới hạn suy rộng** gồm phát hiện, bằng chứng, tác động tiềm tàng, điều chưa xác định và bước kiểm chứng tiếp theo.
7. Viết kết luận kinh doanh bằng ngôn ngữ có giới hạn, không đánh đồng mô tả với suy luận hoặc tác động nhân quả.

## 2. Năm lớp đối tượng không được dùng lẫn

Một báo cáo khảo sát thường có ít nhất năm tập người:

| Lớp | Định nghĩa | Câu hỏi cần chứng minh |
| --- | --- | --- |
| **Quần thể mục tiêu (target population)** | Tất cả đơn vị mà tổ chức muốn đưa ra kết luận | “Khách nào, của kỳ nào, với trải nghiệm nào?” |
| **Khung khảo sát (sampling frame)** | Danh sách hồ sơ có thể tiếp cận theo nguồn và tiêu chí đã chốt | “Có bỏ sót người không dùng app, người không có liên hệ?” |
| **Tập được mời/được đưa cơ hội tham gia** | Các đơn vị thực sự đã được gửi hoặc hiển thị lời mời theo bằng chứng | “Có log gửi và trạng thái giao lời mời không?” |
| **Người trả lời (respondents)** | Những đơn vị đã gửi phản hồi theo quy tắc đợt khảo sát | “Một người có được đếm nhiều lần không?” |
| **Người có câu trả lời hợp lệ cho metric** | Respondents có giá trị đúng thang, đúng câu, đúng thời điểm, thuộc tập đủ điều kiện | “Điểm 4–5 có được ghi đúng, các câu từ chối xử lý thế nào?” |

Các tập này **không tự đồng nhất**. Một khảo sát đặt trong ứng dụng có thể chỉ được nhìn thấy bởi người thường xuyên đăng nhập, dù quần thể mục tiêu còn gồm người ít hoạt động. Một chiến dịch email có thể có danh sách gửi đủ nhưng không biết người nhận đã thực sự nhìn thấy email hay chưa.

### Độ hạt (grain) phải rõ

Trong bài, đơn vị tính là **một khách hàng duy nhất**, không phải một lượt mở biểu mẫu, một sự kiện click, một đơn thuê hay một câu trả lời sửa nhiều lần.

Nếu một người gửi khảo sát hai lần, cần quy tắc chọn bản có hiệu lực theo **wave_id + customer_id + thời điểm chốt**, lưu lịch sử bản nguồn và không đếm hai người. Nếu chỉ có mã thiết bị mà không ghép được danh tính, không được tự gọi số thiết bị là số khách.

### Hai tỷ lệ có tên gần giống nhưng khác ý nghĩa

- **Mức tham gia trong người được mời đủ điều kiện:** người có phản hồi hợp lệ / người được mời đủ điều kiện theo định nghĩa cụ thể.
- **Tỷ lệ hài lòng trong người đã phản hồi hợp lệ:** số người chọn 4–5 / số người có điểm hợp lệ.

Tỷ lệ đầu đo **độ bao phủ phản hồi**, tỷ lệ sau đo **phân phối điểm trong tập người đã trả lời**. Không đem tỷ lệ đầu làm trọng số tùy tiện mà không xác định mô hình.

Cần thận trọng khi dùng thuật ngữ **response rate chuẩn hóa**: các tiêu chuẩn nghiên cứu khảo sát có quy định riêng về trạng thái tiếp xúc, điều kiện đủ, phỏng vấn hoàn tất/một phần và trường hợp chưa rõ. Nếu chưa có đủ disposition, nên dùng tên mô tả như **“tỷ lệ có điểm hợp lệ trên người được mời đủ điều kiện”**, không tự gắn nhãn là response rate theo một chuẩn bên ngoài.

## 3. Chốt câu hỏi kinh doanh và ví dụ xuyên suốt

Giả sử nhóm DATA_ANALYTICS muốn trả lời:

> Trong số khách **có ít nhất một đơn thuê COMPLETED được tạo trong tháng 9/2026 theo giờ Việt Nam**, tỷ lệ đánh giá trải nghiệm thuê ở mức **4–5/5** là bao nhiêu?

**Bộ dữ liệu dưới đây hoàn toàn giả định**, chỉ dùng để thực hành; không phản ánh khách hàng thực tế của Rental App hay nền tảng nào khác.

**Quy ước cụ thể:**

| Trường | Quy tắc giả định |
| --- | --- |
| `wave_id` | `SAT_2026_10` |
| Quần thể mục tiêu gần | 1.000 khách có đơn đủ điều kiện trong kỳ tháng 9/2026 |
| Khung khảo sát | Danh sách 1.000 `customer_id` duy nhất, chốt ngày 02/10/2026 |
| Trục thời gian xác định kỳ | `created_at` theo Asia/Ho_Chi_Minh, từ 01/09 00:00 đến trước 01/10 00:00 |
| Cơ chế mời | Giả định đã gửi lời mời hợp lệ cho cả 1.000 người ngày 03/10/2026 |
| Kết thúc nhận phản hồi | 17/10/2026 theo mốc chốt đã ghi |
| Cơ chế tham gia | Người nhận **tự quyết định có trả lời hay không** |
| Câu đo lường | “Bạn hài lòng ở mức nào với trải nghiệm thuê vừa qua?” |
| Thang đo | Điểm nguyên 1–5; trong ví dụ mọi respondent đều có 1 điểm hợp lệ |
| `satisfied` | Điểm 4 hoặc 5; điểm 1–3 là không thuộc nhóm `satisfied` của metric này |
| Nhóm có trong khung | Kênh thu hút `organic` và `paid`, hai nhóm không chồng lấn |
| Mục tiêu gần cần phân tích | 1.000 khách đủ điều kiện trong khung, **không tự động** mọi người dùng mọi thời kỳ |
| Kiểm thử mức suy rộng | So cơ cấu, tính hiệu chỉnh theo kênh và phân tích độ nhạy |

Câu hỏi **không phải** “khách hàng trung bình của cả nền tảng có hài lòng hay không” nếu ngoài khung còn có người không thuê trong tháng 9, người không dùng kênh có thể mời hoặc người chưa từng hoàn tất thuê.

**Kết luận cho khách đủ điều kiện trong khung** vẫn cần các giả định suy luận; mở rộng sang **mọi khách hoạt động** còn thêm vấn đề **coverage và định nghĩa đối tượng**.

## 4. Bảng dữ liệu giả định nhất quán

Trong khung 1.000 khách, có **100** người tự nguyện gửi câu trả lời hợp lệ, **900** người không gửi điểm.

| Kênh | Khách đủ điều kiện trong khung | Người trả lời hợp lệ | Trả lời điểm 4–5 | Trả lời điểm 1–3 | Không trả lời |
| --- | ---: | ---: | ---: | ---: | ---: |
| organic | **600** | **80** | **64** | 16 | **520** |
| paid | **400** | **20** | **8** | 12 | **380** |
| **Tổng** | **1.000** | **100** | **72** | **28** | **900** |

Các giá trị được thiết kế để kiểm tra rõ ba điều:

1. Cơ cấu khung là **60% organic, 40% paid**.
2. Cơ cấu người tự nguyện trả lời là **80% organic, 20% paid**.
3. Tỷ lệ hài lòng **trong những người đã trả lời** là **80% organic** và **40% paid**.

**Điểm 4–5** là một tiêu chí phân loại đã được chốt, không chứng minh người đó sẽ tái thuê hoặc mang lại doanh thu. Một người đánh giá 3 vẫn được tính là **đã trả lời hợp lệ**, chỉ không thuộc nhóm `satisfied`.

### 4.1. Bảng đối chiếu các mẫu số

| Metric | Tử số | Mẫu số | Kết quả |
| --- | ---: | ---: | ---: |
| Tỷ lệ có điểm hợp lệ trong nhóm được mời đủ điều kiện | 100 | 1.000 | **10,00%** |
| Tỷ lệ có điểm hợp lệ — organic | 80 | 600 | **13,33%** |
| Tỷ lệ có điểm hợp lệ — paid | 20 | 400 | **5,00%** |
| Tỷ lệ hài lòng **trong người trả lời** — organic | 64 | 80 | **80,00%** |
| Tỷ lệ hài lòng **trong người trả lời** — paid | 8 | 20 | **40,00%** |
| Tỷ lệ hài lòng **trong tất cả người trả lời** | 72 | 100 | **72,00%** |
| Tỷ lệ hài lòng trong **1.000 người đủ điều kiện** | **Chưa biết** | 1.000 | **Chưa xác định** |

**Dòng cuối tuyệt đối không được điền “72%” chỉ vì dòng trước là 72%.** Ta chưa quan sát mức hài lòng của 900 người không trả lời.

Tỷ lệ có phản hồi organic cao hơn paid trong bộ giả định. Điều này là bằng chứng **cơ cấu tham gia khác giữa hai kênh**; chưa chứng minh cơ chế tự lựa chọn theo **mức hài lòng** có hướng nào, cũng chưa đủ chứng minh tỷ lệ hài lòng của cả khung thấp hay cao hơn 72%.

## 5. Kết quả 72% đang ước lượng cái gì?

Gọi:

- \(Y_i=1\) nếu khách \(i\) đánh giá 4–5, ngược lại \(Y_i=0\).
- \(R_i=1\) nếu khách gửi câu trả lời hợp lệ đúng kỳ, ngược lại \(R_i=0\).
- \(G_i\) là kênh thu hút, ở đây `organic` hoặc `paid`.

**Tỷ lệ quan sát được trong nhóm tự nguyện trả lời:**

\[
\hat p_{\mathrm{respondents}}
=\frac{\sum_{i=1}^{1.000}R_iY_i}{\sum_{i=1}^{1.000}R_i}
=\frac{72}{100}=\boxed{72\%}.
\]

**Tỷ lệ thực trong quần thể 1.000 người đủ điều kiện:**

\[
p_{\mathrm{frame}}
=\frac{\sum_{i=1}^{1.000}Y_i}{1.000}.
\]

Trong dữ liệu khảo sát, \(\sum_iY_i\) **chưa biết** vì thiếu kết quả của 900 người. Đây là một **vấn đề nhận dạng (identification)**, không chỉ là thiếu vài dòng để tính toán.

Nếu mục tiêu là cả người dùng chưa thuê trong tháng 9, \(p_{\mathrm{target}}\) lại có thể còn khác \(p_{\mathrm{frame}}\), vì nhóm người dùng ấy không thuộc khung trong bài.

### Kết luận chính xác được phép viết

> “Trong 100 khách đủ điều kiện tự nguyện gửi điểm hợp lệ cho đợt khảo sát, có 72 khách chấm trải nghiệm thuê ở mức 4–5/5 (72%). Chưa có cơ sở coi 72% là tỷ lệ của toàn bộ 1.000 khách đủ điều kiện.”

Không nên viết:

> “72% khách hàng hài lòng” hoặc “Cứ 10 khách thì có hơn 7 người hài lòng” nếu người đọc sẽ hiểu là **mọi khách thuộc quần thể**, không chỉ **100 respondents**.

## 6. Vì sao tự nguyện tham gia dễ gây sai lệch chọn mẫu?

Một người phản hồi hay không có thể liên quan đến:

- **Mức độ sử dụng sản phẩm:** người hay mở ứng dụng nhìn thấy biểu mẫu nhiều hơn.
- **Trải nghiệm tích cực/tiêu cực:** người rất hài lòng hoặc rất bức xúc có thể muốn bày tỏ hơn người trung tính.
- **Kênh giao tiếp:** organic và paid có tỷ lệ mở app, mở email và tiếp xúc lời mời khác nhau.
- **Đặc điểm chưa đo:** thời gian rảnh, mức độ tin tưởng, khả năng dùng ngôn ngữ khảo sát, cảm nhận về quyền riêng tư.
- **Thiết kế form:** độ dài, thời điểm hiển thị, lời kêu gọi hành động, thiết bị, lỗi hiển thị.
- **Chính sách thưởng/phần quà:** có thể thay đổi động lực trả lời và cấu trúc mẫu.

Một mô hình nhân quả khái quát:

~~~mermaid
flowchart TD
    G["Kênh/đặc điểm quan sát được G"] --> R["Khả năng tham gia R"]
    G --> Y["Mức hài lòng Y"]
    U["Đặc điểm chưa đo U"] --> R
    U --> Y
    Y -. "có thể liên quan tới động lực trả lời" .-> R
    R --> O["Kết quả Y được quan sát"]
~~~

**Lưu ý:** Sơ đồ mô tả các **khả năng**, không khẳng định bộ khảo sát giả định thực sự có mọi mũi tên. Khi chỉ phân tích những người có \(R=1\), việc lựa chọn vào mẫu có thể làm phân phối đặc điểm và kết quả khác quần thể.

### Các nguồn sai lệch phải phân biệt

| Vấn đề | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Coverage bias** | Khung có bao phủ quần thể mục tiêu không? | Người không có kênh liên hệ không vào danh sách mời |
| **Selection/voluntary-response bias** | Ai có xu hướng quyết định trả lời? | Người rất hài lòng hoặc rất khó chịu chủ động gửi điểm |
| **Unit nonresponse** | Người đã được mời nhưng không gửi khảo sát? | 900/1.000 không gửi điểm |
| **Item nonresponse** | Người gửi khảo sát nhưng bỏ riêng câu đo lường? | Không có trong bộ số chính, có thể phát sinh thực tế |
| **Measurement error** | Điểm phản ánh đúng khái niệm muốn đo? | Câu hỏi dẫn dắt, thang đo không nhất quán |
| **Duplicate/identity error** | Một người có bị đếm nhiều lần? | Một khách gửi từ nhiều thiết bị |
| **Temporal mismatch** | Đợt khảo sát và trải nghiệm thuộc đúng kỳ? | Người trả lời về đơn khác tháng, hoặc trễ hạn |

**Không thể suy hướng thiên lệch từ tỷ lệ có phản hồi thấp một cách cơ học.** Có thể nhóm tự nguyện trả lời hài lòng hơn, ít hài lòng hơn hoặc xấp xỉ toàn bộ khung. Dữ liệu và giả định bổ sung mới giúp đánh giá.

## 7. Phân biệt mẫu xác suất, lời mời toàn khung và mẫu thuận tiện

### 7.1. Mẫu xác suất đúng nghĩa

Trong **probability sampling**, cơ chế chọn từ quần thể/khung cho từng đơn vị có xác suất lựa chọn **được biết hoặc tính được** theo thiết kế. Khi đủ điều kiện, có thể dùng trọng số thiết kế, suy luận theo thiết kế và tính sai số lấy mẫu phù hợp.

**Nhưng chọn ngẫu nhiên để mời không làm mất rủi ro nonresponse.** Nếu một mẫu xác suất có người tự nguyện không trả lời, bước phản hồi vẫn có thể gây thiên lệch cần xử lý.

### 7.2. Mời toàn khung nhưng trả lời tự nguyện

Trong ví dụ, giả định **đã gửi lời mời cho cả 1.000 khách**; không có bước rút mẫu ngẫu nhiên từ khung. Tuy nhiên, chỉ 100 người tự quyết định trả lời.

Vì vậy, **100 respondents không trở thành một mẫu ngẫu nhiên 100 người từ 1.000**, dù lời mời đã gửi đến tất cả. Xác suất trả lời của từng người **không được biết**, và phân phối điểm của người không trả lời chưa quan sát.

Đây là lý do một “cuộc tổng điều tra được mời” vẫn có **nonresponse** và khả năng sai lệch.

### 7.3. Mẫu opt-in không có khung đáng tin

Nếu chỉ đặt đường dẫn khảo sát trên mạng xã hội, không biết ai có thể nhìn thấy và số người đủ điều kiện thực sự là bao nhiêu:

- Có thể mô tả **đặc điểm trong những người trả lời**.
- Không được tự tính **response rate trên toàn người dùng** nếu mẫu số/điều kiện tiếp cận không xác định.
- Hiệu chỉnh hậu phân tầng cần **biết hoặc ước lượng đáng tin phân bố quần thể** và các giả định mạnh hơn; không thể bảo đảm đại diện chỉ bằng số lượng phản hồi.

**Mục tiêu ghi giới hạn:** nêu chính xác cơ chế thu thập, không dùng từ “random”, “đại diện” hoặc “toàn bộ khách” nếu không có căn cứ thiết kế.

## 8. Chênh lệch cơ cấu nhìn thấy được: 60/40 thành 80/20

Ta biết phân bổ theo kênh:

| Nhóm | Tỷ trọng trong khung | Tỷ trọng trong người trả lời | Chênh lệch |
| --- | ---: | ---: | ---: |
| organic | 60% | 80% | **+20 điểm phần trăm** |
| paid | 40% | 20% | **−20 điểm phần trăm** |

Đây là một **kiểm tra cơ cấu**, không phải bằng chứng trực tiếp về hướng thiên lệch trong điểm hài lòng.

Vì organic trong respondents có tỷ lệ hài lòng 80% còn paid 40%, việc organic **chiếm quá nhiều** trong respondents khiến tỷ lệ gộp của respondents thiên về mức organic.

Ta có thể **mô phỏng** điều gì xảy ra khi đưa tỷ trọng kênh về tỷ trọng của khung, nhưng **chưa thể suy rằng đã sửa hết sai lệch**: người không trả lời **bên trong cùng kênh** vẫn có thể khác respondents.

### 8.1. Không dùng tổng số nhóm không thống nhất

Chênh lệch cơ cấu chỉ có ý nghĩa khi:

- Khung và respondents dùng **cùng mốc kỳ**, **cùng định nghĩa customer_id**.
- Hai nhóm organic/paid **loại trừ nhau** và bao hết khung; mã kênh thiếu phải có xử lý riêng nếu tồn tại.
- Một người không bị nhân bản trong dữ liệu phản hồi.
- Kênh được lấy từ **nguồn độc lập có cùng phiên bản**, không suy từ bản thân câu trả lời.
- Mỗi người trong 1.000 thuộc đúng định nghĩa đủ điều kiện; không trộn khách ngoài cohort.

Nếu bảng khung chỉ có **đơn hàng** còn respondents có **người**, chia cơ cấu ở hai bảng sẽ dẫn tới so sánh sai grain.

## 9. Hiệu chỉnh hậu phân tầng theo kênh: tính được gì, không tính được gì?

**Post-stratification** dùng tỷ trọng đã biết của khung/dân số để điều chỉnh đóng góp của respondents theo nhóm.

Trong bộ mẫu:

- Organic: \(N_o=600\), \(n_o=80\), \(\hat p_o=64/80=80\%\).
- Paid: \(N_p=400\), \(n_p=20\), \(\hat p_p=8/20=40\%\).
- Khung: \(N=1.000\).

Tỷ lệ sau hiệu chỉnh **theo cơ cấu kênh**:

\[
\begin{aligned}
\hat p_{\mathrm{post}}
&=\frac{600}{1.000}\cdot\frac{64}{80}
  +\frac{400}{1.000}\cdot\frac{8}{20}\\
&=0{,}6(0{,}8)+0{,}4(0{,}4)\\
&=\boxed{64\%}.
\end{aligned}
\]

Tỷ lệ 64% thấp hơn 72% quan sát được trong respondents vì organic **bị lấy quá tỷ trọng** trong nhóm phản hồi và có tỷ lệ 4–5 cao hơn paid.

### 9.1. Trọng số tương đương ở cấp respondent

Có thể gán:

\[
w_o=N_o/n_o=600/80=7{,}5,
\qquad
w_p=N_p/n_p=400/20=20.
\]

Mỗi respondent organic được gán trọng số **7,5**, mỗi respondent paid được gán **20**. Khi đó:

\[
\frac{64(7{,}5)+8(20)}
     {80(7{,}5)+20(20)}
=\frac{480+160}{600+400}
=\boxed{64\%}.
\]

**Không diễn giải “mỗi người paid thực sự là 20 người”.** Đây là trọng số tính toán nhằm tái cân bằng **một chiều kênh**, không phải bằng chứng khôi phục được điểm của từng người không trả lời.

### 9.2. Các giả định cần ghi cùng con số 64%

Ít nhất cần:

1. **Khung đầy đủ và đúng nhóm:** tỷ trọng 600/400 phản ánh đúng **1.000 khách mục tiêu gần**.
2. **Tính nhất quán đo lường:** thang điểm, câu hỏi, thời điểm và cách định nghĩa 4–5 là như nhau giữa nhóm.
3. **Có phản hồi trong mỗi nhóm cần hiệu chỉnh:** \(n_g>0\) khi \(N_g>0\); nếu một nhóm có 0 respondents, không thể ước lượng \(\hat p_g\) trực tiếp.
4. **Tính đại diện trong từng nhóm**, hoặc giả định tương đương: sau khi đã biết kênh, kết quả của người trả lời không còn lệch có hệ thống so với người không trả lời. Đây là **giả định mạnh và chưa được chứng minh**.
5. **Không có nhiễu do bản ghi trùng/khác wave:** trọng số áp cho đúng người, đúng dữ liệu và đúng thời điểm.
6. **Mọi biến quan trọng cho chọn mẫu và kết quả** hoặc đã được điều chỉnh, hoặc sai lệch còn lại được đánh giá qua độ nhạy.

Con số 64% vì vậy phải được gọi là **ước lượng hậu phân tầng theo kênh trên respondents, phụ thuộc giả định**, **không** là tỷ lệ hài lòng thật đã quan sát của 1.000 người.

### 9.3. Trọng số không tự sửa selection bias

Nếu trong nhóm organic, người rất hài lòng trả lời nhiều hơn người trung tính, thì \(\hat p_o=80\%\) có thể vẫn sai so với toàn bộ 600 organic. Tương tự với paid.

Hiệu chỉnh từ 72% về 64% chỉ xử lý **một khác biệt cơ cấu đã quan sát**. Nó không chữa được sai lệch theo biến chưa đo hoặc cơ chế tự chọn liên quan tới chính kết quả.

## 10. Hai thế giới dữ liệu khác nhau, cùng tạo ra 100 câu trả lời

Cách rõ nhất để ghi lại giới hạn là đưa ra **những kịch bản đối nghịch đều phù hợp với dữ liệu đã nhìn thấy**.

Ta đã quan sát:

- Organic: **64** người hài lòng trên **80** respondents, còn **520** người không trả lời.
- Paid: **8** người hài lòng trên **20** respondents, còn **380** người không trả lời.

Không có điểm của 900 người chưa trả lời, nên có nhiều giá trị quần thể tương thích.

### Kịch bản A — người không trả lời giống respondents trong từng kênh

**Giả định minh họa, chưa được kiểm chứng:**

- Organic nonrespondents: \(80\%\times520=\boxed{416}\) người hài lòng.
- Paid nonrespondents: \(40\%\times380=\boxed{152}\) người hài lòng.

Tổng khách hài lòng trong 1.000 người:

\[
64+8+416+152=640
\quad\Rightarrow\quad
p_{\mathrm{frame}}=\boxed{64\%}.
\]

Kịch bản này **tương thích** với ước lượng hậu phân tầng ở mục 9.

### Kịch bản B — người không trả lời ít hài lòng hơn trong cùng kênh

Một khả năng khác cũng **tương thích với đúng 100 câu trả lời quan sát được**:

- Organic nonrespondents: **260/520 = 50%** hài lòng.
- Paid nonrespondents: **76/380 = 20%** hài lòng.

Khi đó:

\[
64+8+260+76=408
\quad\Rightarrow\quad
p_{\mathrm{frame}}=\boxed{40{,}8\%}.
\]

| Thành phần | Dữ liệu đã quan sát | Kịch bản A | Kịch bản B |
| --- | ---: | ---: | ---: |
| Respondents hài lòng | **72** | 72 | 72 |
| Nonrespondents hài lòng | **Chưa biết** | 568 | 336 |
| Tổng hài lòng trong 1.000 | **Chưa biết** | 640 | 408 |
| Tỷ lệ trong khung | **Chưa biết** | **64,0%** | **40,8%** |

Hai kịch bản có **cùng respondents, cùng kênh, cùng tỷ lệ tham gia, cùng điểm đã quan sát**. Chúng khác nhau chỉ ở mức hài lòng của 900 người không trả lời. Vì vậy, **chỉ từ dữ liệu khảo sát này không thể xác định tỷ lệ hài lòng thực của 1.000 người**.

**Không gọi 40,8% hoặc 64% là sự thật quan sát**, và không dùng chúng như dự báo chắc chắn. Chúng là **kịch bản độ nhạy** để truyền đạt lượng thông tin mà mẫu tự nguyện **không cung cấp**.

## 11. Giới hạn cực trị khi không biết gì về 900 người không trả lời

Giả sử **mọi người trong khung đều có một trạng thái hài lòng nhị phân được xác định** và ta không có bất kỳ giả định nào về 900 nonrespondents. Đã biết **72 người hài lòng** và **28 người không hài lòng** trong respondents.

- Nếu tất cả 900 người không trả lời **không hài lòng**, quần thể có tối thiểu **72/1.000 = 7,2%** hài lòng.
- Nếu tất cả 900 người không trả lời **đều hài lòng**, quần thể có tối đa **(72+900)/1.000 = 97,2%** hài lòng.

\[
\boxed{7{,}2\%\ \le p_{\mathrm{frame}}\le\ 97{,}2\%}
\]

Đây là **giới hạn cực trị theo dữ liệu đã biết**, không phải **khoảng tin cậy 95%** hay dải dự báo hợp lý. Dải rất rộng vì dữ liệu thiếu đối với 90% khung.

Nó nhắc một điều: **thiếu kết quả của người không trả lời là một vấn đề nhận dạng**, không thể giải quyết đơn thuần bằng công thức sai số chuẩn của 100 responses.

Để thu hẹp bằng chứng, có thể:

- Thu thập một **mẫu kiểm chứng** từ nonrespondents với cơ chế chọn được kiểm soát.
- Có thêm các biến có độ phủ cao cho toàn bộ khung và xây mô hình/hiệu chỉnh được kiểm chứng.
- Đặt các **giả định độ nhạy có căn cứ** từ khảo sát bổ sung hoặc nghiên cứu trước đó, rồi báo kết quả ở nhiều mức giả định.
- Đối chiếu với các hành vi nguồn như hỗ trợ, tái thuê hoặc khiếu nại, nhưng **không tự coi hành vi này tương đương điểm hài lòng**.

## 12. Vì sao không thể lấy “biên sai số ±x%” của mẫu ngẫu nhiên rồi áp vào?

Một công thức quen thuộc cho mẫu ngẫu nhiên độc lập từ quần thể lớn dùng sai số chuẩn xấp xỉ:

\[
\operatorname{SE}(\hat p)\approx
\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Nhưng áp công thức này để nói “**72% ± một biên sai số** nên đại diện cho 1.000 khách” là **không có căn cứ thiết kế** trong trường hợp 100 người **tự nguyện trả lời**.

Lý do:

1. 100 người **không được chọn ngẫu nhiên với xác suất đã biết từ khung**; không thể coi họ là mẫu xác suất chỉ vì `n=100`.
2. Xác suất phản hồi có thể liên quan tới **kênh, mức độ hoạt động và mức hài lòng**.
3. Công thức thông dụng phản ánh **dao động lấy mẫu theo giả định**, **không** bao phủ sai lệch chọn mẫu không được mô hình hóa.
4. Sau khi hiệu chỉnh trọng số, các quan sát không còn đóng góp đều và cấu trúc phương sai cần phương pháp phù hợp.
5. Những người đã trả lời có thể vẫn không đại diện trong từng phân khúc.

**Bootstrap 100 respondents** cũng không tự làm mất selection bias: lấy mẫu lại từ chính tập người tự nguyện chỉ mô tả độ biến động **bên trong tập quan sát**, không tạo thêm thông tin về 900 nonrespondents.

Nếu có **thiết kế xác suất và dữ liệu disposition/weight phù hợp**, có thể xây khoảng tin cậy theo thiết kế và công bố giả định. Nếu không, hãy tập trung vào **thống kê mô tả, đối chiếu cơ cấu, độ nhạy và giới hạn suy rộng**.

### Cỡ mẫu theo nhóm

Organic có **80** respondents, paid chỉ **20**. Hai tỷ lệ 80% và 40% không có cùng độ ổn định; thêm vài phản hồi có thể làm tỷ lệ nhóm paid thay đổi đáng kể. Cần báo **tử số/mẫu số** và chính sách ngưỡng nhóm nhỏ, không chỉ hiển thị phần trăm có hai chữ số thập phân.

## 13. Một chỉ số chẩn đoán: độ tập trung trọng số

Nếu dùng trọng số theo kênh \(w_o=7{,}5\), \(w_p=20\), trọng số paid lớn hơn do mỗi respondent paid đại diện tính toán cho nhiều người trong khung hơn.

Một chỉ số thường dùng để mô tả độ tập trung trọng số là **Kish effective sample size**:

\[
n_{\mathrm{eff}}
=\frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

Trong bộ mẫu:

\[
\sum_iw_i=80(7{,}5)+20(20)=1.000,
\]

\[
\sum_iw_i^2
=80(7{,}5^2)+20(20^2)
=4.500+8.000=12.500,
\]

\[
n_{\mathrm{eff}}=\frac{1.000^2}{12.500}
=\boxed{80}.
\]

Số **80** cho biết trọng số không đều làm giảm một chỉ số kích thước mẫu hiệu dụng so với 100 câu trả lời có trọng số ngang nhau.

**Không diễn giải:** “Vậy ta có 80 người được lấy mẫu ngẫu nhiên” hoặc “có thể gắn biên sai số của mẫu ngẫu nhiên n=80”. Kish `n_eff` không bảo đảm sự độc lập, không nhận dạng nonresponse và không thay thế giả định thiết kế.

Nếu nhiều nhóm có `N_g>0` nhưng `n_g=0`, trọng số \(N_g/n_g\) là **không xác định**. Không được tự đặt trọng số 0 và bỏ nhóm ra khỏi quần thể mục tiêu rồi vẫn gọi kết quả đại diện đầy đủ.

## 14. Python/pandas: kiểm tra khung, respondents, trọng số và kịch bản

Ví dụ Python dưới đây dùng **các số lượng tổng hợp giả định** của mục 4. Không có dữ liệu cá nhân hoặc tệp ngoài. Mục tiêu là kiểm chứng số học, **không** dùng code để tuyên bố đã loại bỏ selection bias.

~~~python
import numpy as np
import pandas as pd

segments = pd.DataFrame(
    {
        "channel": ["organic", "paid"],
        "eligible_n": [600, 400],
        "respondents_n": [80, 20],
        "satisfied_n": [64, 8],
        # Chỉ cho phân tích độ nhạy, KHÔNG phải số liệu quan sát:
        "scenario_a_nonresp_satisfied": [416, 152],
        "scenario_b_nonresp_satisfied": [260, 76],
    }
)

assert segments["channel"].is_unique
assert (segments["eligible_n"] > 0).all()
assert (
    (segments["respondents_n"] > 0)
    & (segments["respondents_n"] <= segments["eligible_n"])
).all()
assert (
    (segments["satisfied_n"] >= 0)
    & (segments["satisfied_n"] <= segments["respondents_n"])
).all()

segments["nonrespondents_n"] = (
    segments["eligible_n"] - segments["respondents_n"]
)
segments["invited_completion"] = (
    segments["respondents_n"] / segments["eligible_n"]
)
segments["observed_satisfied_rate"] = (
    segments["satisfied_n"] / segments["respondents_n"]
)
segments["frame_share"] = (
    segments["eligible_n"] / segments["eligible_n"].sum()
)
segments["respondent_share"] = (
    segments["respondents_n"] / segments["respondents_n"].sum()
)

N = int(segments["eligible_n"].sum())
n = int(segments["respondents_n"].sum())
s = int(segments["satisfied_n"].sum())
missing = int(segments["nonrespondents_n"].sum())

assert (N, n, s, missing) == (1000, 100, 72, 900)

observed_rate = s / n
invited_completion = n / N

assert np.isclose(observed_rate, 0.72)
assert np.isclose(invited_completion, 0.10)
assert np.allclose(
    segments["invited_completion"],
    [80 / 600, 20 / 400],
)
assert np.allclose(
    segments["observed_satisfied_rate"],
    [0.80, 0.40],
)
assert np.allclose(
    segments["frame_share"],
    [0.60, 0.40],
)
assert np.allclose(
    segments["respondent_share"],
    [0.80, 0.20],
)

# Hiệu chỉnh cơ cấu kênh: kết quả phụ thuộc giả định
# respondents đại diện cho nonrespondents TRONG TỪNG KÊNH.
segments["weight"] = (
    segments["eligible_n"] / segments["respondents_n"]
)

poststrat_rate = (
    (segments["frame_share"] * segments["observed_satisfied_rate"])
    .sum()
)

weighted_rate = (
    (segments["satisfied_n"] * segments["weight"]).sum()
    / (segments["respondents_n"] * segments["weight"]).sum()
)

assert np.isclose(poststrat_rate, 0.64)
assert np.isclose(weighted_rate, 0.64)
assert np.allclose(segments["weight"], [7.5, 20.0])

# Chỉ số mô tả mức tập trung trọng số, KHÔNG bảo đảm đại diện.
sum_w = (segments["respondents_n"] * segments["weight"]).sum()
sum_w_sq = (
    segments["respondents_n"] * segments["weight"] ** 2
).sum()
kish_neff = sum_w ** 2 / sum_w_sq
assert np.isclose(kish_neff, 80.0)

for col in (
    "scenario_a_nonresp_satisfied",
    "scenario_b_nonresp_satisfied",
):
    assert (
        (segments[col] >= 0)
        & (segments[col] <= segments["nonrespondents_n"])
    ).all()

scenario_a_rate = (
    s + segments["scenario_a_nonresp_satisfied"].sum()
) / N
scenario_b_rate = (
    s + segments["scenario_b_nonresp_satisfied"].sum()
) / N

lower_bound = s / N
upper_bound = (s + missing) / N

assert np.isclose(scenario_a_rate, 0.64)
assert np.isclose(scenario_b_rate, 0.408)
assert np.isclose(lower_bound, 0.072)
assert np.isclose(upper_bound, 0.972)

print(segments[[
    "channel", "eligible_n", "respondents_n",
    "satisfied_n", "nonrespondents_n",
    "invited_completion", "observed_satisfied_rate",
    "frame_share", "respondent_share", "weight"
]])
print({
    "observed_respondents_satisfied": observed_rate,
    "poststrat_channel_assumption": poststrat_rate,
    "scenario_a_population": scenario_a_rate,
    "scenario_b_population": scenario_b_rate,
    "extreme_bounds": (lower_bound, upper_bound),
    "kish_neff_diagnostic": kish_neff,
})
~~~

### Các điểm kiểm soát trong code

- Tử số **72** đi với mẫu số **100 respondents**, không với 1.000.
- Tử số của `poststrat_rate` là phép **ước lượng theo cơ cấu khung**, không phải tổng điểm quan sát từ 1.000 người.
- Hai trường `scenario_*_nonresp_satisfied` là **giả định được đặt tên rõ**, không được đưa vào bảng nguồn như số đo thật.
- `kish_neff` là chẩn đoán phân phối trọng số, không xác định độ đúng của `poststrat_rate`.
- Nếu có `channel` thiếu trong frame thật, phải lập nhóm **MISSING_KEY** và xử lý quy tắc hiệu chỉnh; không dùng `groupby` mặc định làm mất người thiếu kênh.

**Không nên viết code** tự gán `satisfied=False` cho mọi người không trả lời rồi công bố `72/1.000=7,2%` như tỷ lệ thật. Đó chỉ là một **kịch bản cực trị**, không phải kết quả khảo sát.

## 15. R: tính lại bằng dữ liệu tổng hợp và giữ giả định riêng

Đoạn R sau tái lập cùng bộ số giả định, giúp người học kiểm tra công thức bằng `data.frame` và `stats::weighted.mean`.

~~~r
groups <- data.frame(
  channel = c("organic", "paid"),
  eligible_n = c(600, 400),
  respondents_n = c(80, 20),
  satisfied_n = c(64, 8),
  scenario_a_nonresp_satisfied = c(416, 152),
  scenario_b_nonresp_satisfied = c(260, 76),
  stringsAsFactors = FALSE
)

stopifnot(
  sum(groups$eligible_n) == 1000,
  sum(groups$respondents_n) == 100,
  sum(groups$satisfied_n) == 72
)

groups$nonrespondents_n <- (
  groups$eligible_n - groups$respondents_n
)
groups$sample_satisfied_rate <- (
  groups$satisfied_n / groups$respondents_n
)
groups$weight <- groups$eligible_n / groups$respondents_n

observed_rate <- (
  sum(groups$satisfied_n) / sum(groups$respondents_n)
)

# Gộp tỷ lệ theo kênh với trọng số là số người trong khung.
poststrat_rate <- weighted.mean(
  x = groups$sample_satisfied_rate,
  w = groups$eligible_n
)

# Mẫu số phản ánh tổng trọng số respondent của từng kênh.
weighted_rate <- (
  sum(groups$satisfied_n * groups$weight)
  / sum(groups$respondents_n * groups$weight)
)

scenario_a <- (
  sum(groups$satisfied_n) +
  sum(groups$scenario_a_nonresp_satisfied)
) / sum(groups$eligible_n)

scenario_b <- (
  sum(groups$satisfied_n) +
  sum(groups$scenario_b_nonresp_satisfied)
) / sum(groups$eligible_n)

sum_w <- sum(groups$respondents_n * groups$weight)
sum_w2 <- sum(groups$respondents_n * groups$weight^2)
kish_neff <- sum_w^2 / sum_w2

stopifnot(
  isTRUE(all.equal(observed_rate, 0.72)),
  isTRUE(all.equal(poststrat_rate, 0.64)),
  isTRUE(all.equal(weighted_rate, 0.64)),
  isTRUE(all.equal(scenario_a, 0.64)),
  isTRUE(all.equal(scenario_b, 0.408)),
  isTRUE(all.equal(kish_neff, 80))
)

print(groups)
~~~

`weighted.mean` chỉ giúp thực hiện **phép gộp số học có trọng số**. Nó không kiểm chứng khả năng đại diện của mẫu tự nguyện. Khi báo cáo, phải viết **“ước lượng sau hiệu chỉnh theo kênh, với giả định...”** chứ không viết **“đã loại bỏ sai lệch chọn mẫu”**.

## 16. SQL: tạo mẫu số từ frame, không từ bảng người đã trả lời

Nếu một tổ chức có:

- `survey_frame(wave_id, customer_id, eligible, invited, channel)`: một dòng trên mỗi khách trong khung của đợt.
- `survey_answers_final(wave_id, customer_id, score)`: tối đa một điểm cuối hợp lệ/khách/đợt theo quy tắc dữ liệu.

Để tính tỷ lệ có điểm và tỷ lệ hài lòng trong respondents theo kênh, phải **giữ toàn bộ khung đủ điều kiện** bằng `LEFT JOIN`, không `INNER JOIN`.

~~~sql
-- PostgreSQL, minh họa nguyên tắc trên bảng nghiệp vụ thật.
-- Mọi bảng phải dùng cùng wave_id và một snapshot đã chốt.
WITH frame AS (
    SELECT
        wave_id,
        customer_id,
        COALESCE(channel, 'MISSING_KEY') AS channel_group
    FROM survey_frame
    WHERE wave_id = 'SAT_2026_10'
      AND eligible = TRUE
      AND invited = TRUE
),
joined AS (
    SELECT
        f.wave_id,
        f.customer_id,
        f.channel_group,
        a.score,
        CASE
            WHEN a.score BETWEEN 1 AND 5 THEN 1
            ELSE 0
        END AS valid_answer,
        CASE
            WHEN a.score IN (4, 5) THEN 1
            ELSE 0
        END AS satisfied
    FROM frame AS f
    LEFT JOIN survey_answers_final AS a
      ON a.wave_id = f.wave_id
     AND a.customer_id = f.customer_id
)
SELECT
    channel_group,
    COUNT(*) AS invited_eligible_n,
    SUM(valid_answer) AS respondents_n,
    SUM(satisfied) AS satisfied_n,
    ROUND(
        100.0 * SUM(valid_answer)
        / NULLIF(COUNT(*), 0), 2
    ) AS invited_completion_pct,
    ROUND(
        100.0 * SUM(satisfied)
        / NULLIF(SUM(valid_answer), 0), 2
    ) AS satisfied_among_respondents_pct
FROM joined
GROUP BY channel_group
ORDER BY channel_group;
~~~

**Yêu cầu bắt buộc để câu SQL phản ánh đúng ý nghĩa:**

1. `survey_frame` có một dòng trên mỗi `(wave_id,customer_id)`, không phải mỗi lượt gửi hoặc mở email.
2. `survey_answers_final` đã xử lý nhiều lần submit, giới hạn thời gian và thang điểm; nếu nhiều dòng/khách, JOIN sẽ nhân cả tử và mẫu.
3. Tập đủ điều kiện không được suy từ việc người đó **đã trả lời**.
4. Một khách có điểm 1–3 vẫn là **respondent**, chỉ không thuộc `satisfied`.
5. Cột `channel` phải có cùng quy tắc/phiên bản ở frame; `MISSING_KEY` khác mã kênh chưa được duyệt (`UNMAPPED_CODE`).
6. Đối với khách đã gửi form nhưng điểm không hợp lệ, phải báo riêng số form gửi và số điểm hợp lệ; truy vấn này dùng **người có điểm 1–5** làm respondents theo quy ước bộ ví dụ.
7. Nếu `eligible` hoặc `invited` là NULL, phải tạo báo cáo **trạng thái chưa rõ** riêng; `WHERE ... = TRUE` chỉ giữ những người đã xác minh, không chứng minh người khác không đủ điều kiện.

**Không dùng `SUM(satisfied)/COUNT(*)` rồi gọi là tỷ lệ hài lòng của khung**. Tỷ số đó sẽ coi người không trả lời như điểm không hài lòng, một giả định chưa có bằng chứng.

## 17. Hồ sơ giới hạn suy rộng: các trường phải ghi rõ

Một bản báo cáo kết quả khảo sát nên đi kèm một **limitation register** hoặc phần “Phạm vi và giới hạn”, đủ để người đọc hiểu **cái gì đã được quan sát, cái gì là giả định, cái gì chưa biết**.

| Trường cần ghi | Giá trị minh họa của bài | Vì sao cần? |
| --- | --- | --- |
| **Câu hỏi quyết định** | Ưu tiên nghiên cứu trải nghiệm thuê | Không đo rộng hơn mục tiêu |
| **Đối tượng muốn kết luận** | 1.000 khách có đơn hoàn tất tạo trong tháng 9 | Chốt đích suy rộng |
| **Khung và mốc chốt** | 1.000 ID duy nhất, chốt 02/10/2026 | Tái lập denominator |
| **Tuyển chọn** | Mời toàn khung, khách tự nguyện phản hồi | Không phải mẫu ngẫu nhiên respondents |
| **Kênh mời/tiếp xúc** | Có log gửi, chưa khẳng định mọi người nhìn thấy | Khả năng coverage/response khác nhau |
| **Thời gian thu thập** | 03–17/10/2026 | Giới hạn hiệu lực thời gian |
| **Câu hỏi/thang điểm** | Điểm 1–5, satisfied = 4–5 | Định nghĩa biến đo |
| **Khung/đáp ứng** | 1.000 / 100 | Chất lượng bao phủ và missingness |
| **Tỷ lệ quan sát** | 72/100 = 72% | Metric thật sự có dữ liệu |
| **Cơ cấu lệch** | Organic 60% khung, 80% respondents | Bằng chứng selection theo biến quan sát |
| **Điều chỉnh** | 64% hậu phân tầng theo kênh | Phương pháp và giả định |
| **Giới hạn còn lại** | Không biết điểm của 900 người, kể cả trong cùng kênh | Không thể khẳng định đại diện |
| **Nhạy cảm giả định** | Kịch bản A 64%; B 40,8% | Minh họa tính không nhận dạng |
| **Độ chính xác suy luận** | Không gán MOE mẫu ngẫu nhiên | Tránh ngụy chính xác |
| **Giới hạn mục tiêu rộng** | Không gồm người không thuê tháng 9 | Tránh suy rộng sai quần thể |
| **Hệ quả cho quyết định** | Dùng tín hiệu thăm dò, chưa đặt KPI toàn nền tảng | Điều chỉnh mức chắc chắn |
| **Hành động tiếp theo** | Khảo sát bổ sung nonrespondents theo thiết kế | Cải thiện bằng chứng |

Có thể thêm **chủ sở hữu vấn đề**, **mức độ rủi ro**, **thời hạn xử lý**, **data version**, **metric version** và liên kết báo cáo chất lượng nguồn khi dùng trong tổ chức.

### 17.1. Nêu cả điều đã biết và điều chưa xác định

Ví dụ:

- **Đã biết:** số khung, số respondents, điểm 4–5 trong respondents và kênh của từng khách.
- **Giả định:** người trả lời đại diện trong từng kênh khi tính 64%.
- **Chưa biết:** điểm của nonrespondents, yếu tố chọn mẫu không quan sát, tỷ lệ người thực sự đọc lời mời.
- **Không nên kết luận:** tỷ lệ hài lòng của toàn bộ 1.000 hoặc mọi khách của nền tảng bằng 72% hay chắc chắn bằng 64%.

**Một giới hạn hữu ích phải chỉ rõ tác động lên diễn giải**, không chỉ ghi chung chung “có thể có bias”.

## 18. Mẫu đoạn ghi chú giới hạn để đưa vào báo cáo

Đây là ví dụ cách diễn đạt có thể áp dụng vào một báo cáo phân tích **sau khi thay bằng số liệu đã kiểm chứng**, không phải thông báo chính thức về doanh nghiệp thật:

> **Phạm vi số liệu.** Khảo sát `SAT_2026_10` mời 1.000 khách có đơn thuê hoàn tất thuộc cohort tháng 9/2026; 100 khách tự nguyện gửi điểm 1–5 hợp lệ trong thời gian thu thập. Trong nhóm trả lời, 72/100 (72%) chọn mức hài lòng 4–5. Tỷ lệ có điểm hợp lệ trên người được mời đủ điều kiện là 10%, với organic 80/600 và paid 20/400.
>
> **Giới hạn suy rộng.** Người trả lời không được chọn ngẫu nhiên; tỷ trọng organic là 80% trong nhóm phản hồi so với 60% của khung. Chưa quan sát điểm hài lòng của 900 khách còn lại, nên 72% không thể coi là tỷ lệ hài lòng của toàn bộ khung. Hiệu chỉnh cơ cấu kênh cho kết quả minh họa 64%, **chỉ có ý nghĩa dưới giả định người trả lời đại diện cho người không trả lời trong từng kênh**, chưa được xác minh. Kết quả nên dùng để **nhận diện vấn đề cần tìm hiểu thêm**, không để đưa ra kết luận đại diện hoặc tác động nhân quả.
>
> **Bước tiếp theo.** Đối chiếu khung/mời khảo sát, kiểm tra khác biệt respondents–nonrespondents theo các biến nguồn, thực hiện khảo sát bổ sung có thiết kế tới nonrespondents và cập nhật đánh giá độ nhạy trước khi ra quyết định dựa trên tỷ lệ toàn quần thể.

Đoạn trên gồm **số đo, giả định, giới hạn, phạm vi khuyến nghị và hành động kiểm chứng**. Không có các từ “đảm bảo”, “chính xác cho toàn bộ khách”, “sai số chỉ ±…” khi chưa có bằng chứng phù hợp.

### 18.1. Ghi chú ngắn cho biểu đồ

Một nhãn gọn nhưng đủ quan trọng có thể là:

> “Tỷ lệ 4–5 trong **100 người tự nguyện trả lời** (72/100); không suy rộng cho 1.000 khách đủ điều kiện. Nhóm organic chiếm 80% respondents nhưng 60% khung.”

Tốt nhất đặt ghi chú **ngay cạnh biểu đồ/số liệu** hoặc trong chú thích không dễ bị bỏ qua. Không chỉ giấu ở phụ lục sau nhiều trang, nhất là khi người đọc có thể chia sẻ riêng hình.

## 19. Những câu không nên viết và cách sửa

| Câu thiếu căn cứ | Vì sao rủi ro? | Cách diễn đạt phù hợp |
| --- | --- | --- |
| “72% khách hàng hài lòng” | Lẫn respondents với mọi khách | “72/100 respondents chấm 4–5” |
| “100 câu trả lời đủ để đại diện” | Cỡ mẫu không tự loại selection bias | “100 người tự nguyện tham gia; chưa xác nhận đại diện” |
| “Biên sai số ±x%” | Chưa có thiết kế xác suất phù hợp | “Chưa công bố MOE mẫu ngẫu nhiên cho tập opt-in” |
| “Đã hiệu chỉnh nên tỷ lệ thật là 64%” | Cần giả định đại diện trong từng kênh | “Ước lượng hậu phân tầng theo kênh: 64%, có điều kiện” |
| “Paid chỉ hài lòng 40%” | 8/20 chỉ ở respondents paid | “8/20 respondents paid đánh giá 4–5” |
| “Người không trả lời là không hài lòng” | Không có quan sát `Y` của họ | “Chưa xác định mức hài lòng của nonrespondents” |
| “Kênh organic làm khách hài lòng hơn” | So sánh mô tả không chứng minh nhân quả | “Tỷ lệ 4–5 của respondents organic cao hơn trong mẫu này” |
| “Tỷ lệ tham gia 10% chứng minh thiên lệch X%” | Mức tham gia không định lượng hướng/mức bias | “Mức tham gia 10%, cần đánh giá khác biệt responders” |
| “64% là ngưỡng KPI mới” | Ước lượng điều chỉnh chưa được thẩm định | “Chỉ dùng cho phân tích độ nhạy, chưa dùng làm KPI đại diện” |
| “Kết quả đúng với toàn bộ người dùng” | Khung chỉ gồm người đã hoàn tất thuê tháng 9 | “Phạm vi gần là khách đủ điều kiện của cohort tháng 9” |

### Nêu giới hạn không có nghĩa phủ nhận dữ liệu

72% trong respondents **là một thống kê mô tả có thật của bộ ví dụ**. Nó vẫn hữu ích để tìm hiểu **vì sao người trả lời đánh giá như vậy**, chọn vấn đề cần đào sâu hoặc xây giả thuyết. Sai lầm nằm ở **mở rộng ý nghĩa vượt quần thể quan sát**, không phải ở phép chia 72/100.

## 20. Thiết kế bước tiếp theo để giảm mù thông tin

Một nhà phân tích nên chuyển giới hạn thành **kế hoạch kiểm chứng**.

### 20.1. Đối chiếu khung và quy trình mời

- Kiểm tra 1.000 khách đủ điều kiện đã được xác định bằng **một định nghĩa cố định**; không có khách test, duplicate ID hoặc người ngoài kỳ.
- Kiểm tra có bằng chứng gửi tới từng khách; tách **sent**, **delivered**, **seen/opened** nếu log có ý nghĩa, tránh suy việc “gửi” là “đã đọc”.
- Kiểm tra kết quả khảo sát là một điểm cuối/khách/wave, không trùng do gửi nhiều lần.
- Kiểm tra người tham gia không thuộc khung, giá trị điểm ngoài 1–5, timestamp ngoài cửa sổ và sự thay đổi form.
- Ghi `data_as_of`, phiên bản mapping kênh và định nghĩa satisfied.

### 20.2. So respondents và nonrespondents trên biến biết cho cả hai

Ngoài kênh, có thể dùng **biến đã tồn tại trong khung**: vùng, loại tài sản, tần suất thuê, giá trị đơn, thời điểm hoàn tất, số lần liên hệ hỗ trợ, thiết bị và nhóm tuổi **nếu được phép và phù hợp với quyền riêng tư**.

Mỗi biến chỉ giúp kiểm tra **một chiều khác biệt quan sát được**. Cần lưu ý:

- Biến có thể liên quan cả phản hồi lẫn hài lòng; nên đánh giá mức độ bao phủ và chất lượng.
- Biến chỉ có ở respondents **không thể dùng để đối chiếu với nonrespondents** nếu thiếu giá trị ở khung.
- Có thể cần gộp nhóm nhỏ để tránh làm lộ thông tin riêng tư.
- Có quá nhiều chiều sẽ tạo ô rất ít respondents, khiến trọng số bất ổn hoặc không tính được.

### 20.3. Thu thập dữ liệu bổ sung với cơ chế có kiểm soát

Một lựa chọn là **lấy một mẫu xác suất từ 900 nonrespondents** rồi thử tiếp cận bằng phương thức bổ sung có quy trình đo rõ. Cần:

- Xác định xác suất chọn, mốc thời gian và phạm vi.
- Ghi trạng thái tiếp xúc/kết quả; người tiếp cận bổ sung vẫn có thể không trả lời.
- Không gây áp lực, quấy rối hay vi phạm lựa chọn liên hệ của khách.
- Duy trì cùng câu hỏi/thang đo khi so với wave gốc, hoặc ghi rõ thay đổi phương thức có thể ảnh hưởng câu trả lời.
- Ước lượng với phương pháp phù hợp thiết kế, không đơn giản cộng tất cả câu trả lời với trọng số 1 nếu xác suất chọn khác nhau.

**Mục tiêu không chỉ tăng n**, mà là thu thêm thông tin về **nhóm đang thiếu** và kiểm tra các giả định ảnh hưởng tới suy rộng.

### 20.4. Quyết định có cần hành động ngay không?

Có những phản hồi mang tính an toàn hoặc lỗi nghiêm trọng có thể cần xử lý vận hành **dù chưa có mẫu đại diện**. Ví dụ vài khách báo lỗi thanh toán, nhóm chăm sóc có thể kiểm tra giao dịch thực. Nhưng **xử lý tín hiệu cụ thể** khác với khẳng định **tỷ lệ lỗi trên toàn bộ người dùng** từ mẫu tự nguyện.

Với quyết định lớn như phân bổ ngân sách, thay đổi KPI hay công bố tỷ lệ hài lòng toàn nền tảng, nên yêu cầu bằng chứng bổ sung và đánh giá độ nhạy theo mức rủi ro.

## 21. Các bẫy kỹ thuật khi tính báo cáo tự nguyện trả lời

| Sai sót | Hệ quả | Kiểm soát |
| --- | --- | --- |
| Lấy bảng respondents làm khung | Không nhìn thấy người không trả lời | Bảo toàn `survey_frame` độc lập |
| Không chốt cohort theo kỳ | Tập khách thay đổi khi chạy lại | Lưu snapshot và eligibility version |
| INNER JOIN frame–answers | Người không trả lời biến mất | LEFT JOIN từ frame, đối soát số dòng |
| Hai bản submit trên một khách | Tử/mẫu bị nhân | Chốt `wave+customer` một phản hồi hợp lệ |
| Đếm điểm 1–3 là “không trả lời” | Thổi phồng satisfied rate | Điểm 1–3 là trả lời hợp lệ nhưng không satisfied |
| Coi NA điểm = không hài lòng | Gán outcome chưa quan sát | Tách `nonresponse`, `invalid`, `refusal` |
| Quên `wave_id` trong JOIN | Trộn phản hồi các đợt | Khóa theo wave và cutoff |
| Groupby bỏ channel NULL | Sai cơ cấu và tổng theo nhóm | MISSING_KEY, kiểm tra mã lạ riêng |
| Tự gán trọng số khi nhóm có 0 respondents | Chia 0 hoặc bỏ một phần quần thể | Báo thiếu positivity, xem lại thiết kế |
| Trung bình không trọng số các tỷ lệ kênh | Bỏ qua tỷ trọng khung | Chọn rõ estimand; poststrat theo N_g nếu phù hợp |
| Làm tròn mỗi nhóm trước khi gộp | Sai số số học/khó đối soát | Giữ tử/mẫu đầy đủ, làm tròn lúc hiển thị |
| Chỉ ghi “có selection bias” | Không biết tác động hoặc bước sửa | Ghi bằng chứng, giả định, hướng chưa biết, độ nhạy |
| Coi n lớn là đảm bảo đại diện | Sai lầm suy luận | Kiểm tra cơ chế lấy mẫu/không trả lời |
| Gắn CI mẫu ngẫu nhiên cho opt-in | Ngụy chính xác | Chỉ công bố CI khi có phương pháp/phạm vi hợp lệ |
| Gọi tỷ lệ khác nhau là do kênh gây ra | Đánh đồng liên hệ với nhân quả | Mô tả theo nhóm, không kết luận tác động |
| Gộp người khác kỳ, không cùng câu hỏi | Thay đổi estimand và khung đo | Chốt questionnaire version và thời gian |

## 22. Bài tập thực hành

### Đề bài

Dựa trên đúng **bảng 1.000 khách đủ điều kiện / 100 người trả lời** ở mục 4. Các kịch bản A/B ở mục 10 chỉ là giả định về người không trả lời, **không cộng vào bảng quan sát**.

1. Hãy phân biệt **quần thể 1.000 khách đủ điều kiện**, **100 người trả lời**, và **900 người chưa có điểm**. Đối tượng nào có đủ dữ liệu để tính tỷ lệ hài lòng trực tiếp?
2. Tính tỷ lệ có điểm hợp lệ trên người được mời đủ điều kiện ở toàn khung, organic và paid.
3. Tính tỷ lệ hài lòng 4–5 trong respondents của organic, paid và gộp.
4. So tỷ trọng kênh của khung với tỷ trọng kênh trong respondents. Hãy nêu chênh lệch bằng **điểm phần trăm**.
5. Một người ghi “72% khách hàng của nền tảng hài lòng”. Nêu hai lý do khiến câu này chưa đủ căn cứ.
6. Tính trọng số hậu phân tầng theo kênh. Tính tỷ lệ sau hiệu chỉnh và giải thích giả định quan trọng nhất.
7. Tính Kish `n_eff` từ hai mức trọng số 7,5 và 20. Vì sao không được gọi đây là cỡ mẫu ngẫu nhiên đã bảo đảm đại diện?
8. Trong kịch bản A, bao nhiêu nonrespondents được giả định hài lòng ở từng kênh? Tỷ lệ khung là bao nhiêu?
9. Trong kịch bản B, con số hài lòng của nonrespondents là bao nhiêu? Tại sao kịch bản ấy vẫn khớp với 100 responses đã thấy?
10. Không đặt giả định về 900 nonrespondents, biên dưới và biên trên cực trị của tỷ lệ hài lòng trong 1.000 khách là gì? Đây có phải khoảng tin cậy 95% không?
11. Nếu khung có thêm một kênh `partner` gồm 50 người nhưng **không ai trả lời**, có thể tính poststrat cho toàn khung bằng công thức đơn giản trên không?
12. Một bảng khảo sát chỉ có 100 dòng `score`, không còn frame. Có thể tính response rate hoặc kết luận về toàn bộ 1.000 khách không? Vì sao?
13. Nếu điểm của người trả lời có tương quan với động lực tự nguyện trả lời **ngay trong từng kênh**, liệu hiệu chỉnh theo kênh có loại hết bias không?
14. Hãy soạn một đoạn ghi chú báo cáo tối đa 100–130 từ nêu số liệu quan sát, giới hạn suy rộng và hành động kiểm chứng tiếp theo.
15. Nếu mục đích chỉ là phát hiện lỗi giao diện từ một phản hồi cụ thể, có nhất thiết phải chờ ước lượng đại diện toàn bộ khách mới kiểm tra lỗi không? Phân biệt hành động vận hành với khẳng định tỷ lệ phổ biến.

### Tự đối chiếu

1. Khung gồm **1.000** khách, **100** có điểm hợp lệ và **900** không có điểm. Chỉ trong 100 respondents ta có đủ tử/mẫu để tính **tỷ lệ hài lòng trực tiếp**; tỷ lệ trong toàn khung chưa quan sát đầy đủ.
2. **100/1.000=10%**; organic **80/600≈13,33%**; paid **20/400=5%**.
3. Organic **64/80=80%**; paid **8/20=40%**; gộp respondents **72/100=72%**.
4. Khung organic/paid **60%/40%**; respondents **80%/20%**; lệch **+20/−20 điểm phần trăm**.
5. 72% đo trong **người tự nguyện trả lời**, không phải toàn khung; và khung chỉ gồm **khách có đơn hoàn tất đủ điều kiện tháng 9**, không phải toàn bộ khách mọi kỳ. Ngoài ra còn nguy cơ selection bias/coverage.
6. `w_organic=600/80=7,5`, `w_paid=400/20=20`; tỷ lệ điều chỉnh \(0,6(0,8)+0,4(0,4)=\boxed{64\%}\). Cần giả định **đại diện bên trong từng kênh** và khung đúng.
7. \((1.000)^2/[80(7,5^2)+20(20^2)]=\boxed{80}\). Đây là **chỉ số mức tập trung trọng số**, không chứng minh tính ngẫu nhiên/độc lập hay loại selection bias.
8. Organic **416**, paid **152** người không trả lời được giả định hài lòng; cộng với **72** người hài lòng quan sát, tổng **640/1.000 = 64%**.
9. Organic **260**, paid **76**; tổng cùng 72 người quan sát là **408/1.000 = 40,8%**. Không vi phạm dữ liệu nào đã thấy vì 900 nonrespondents chưa được đo.
10. Thấp nhất **72/1.000=7,2%**, cao nhất **972/1.000=97,2%**. Đây là **dải khả dĩ cực trị theo giả định nhị phân**, không phải CI.
11. **Không** nếu vẫn muốn ước lượng cả nhóm partner: `n_partner=0` làm tỷ lệ trong nhóm và trọng số nghịch tần suất không thể tính trực tiếp; cần khảo sát bổ sung hoặc mô hình/giả định rõ.
12. **Không**. Thiếu mẫu số và đặc điểm của người không trả lời; bảng chỉ cho phân phối trong respondents.
13. **Không**. Hiệu chỉnh kênh chỉ sửa khác biệt cơ cấu kênh đã thấy; sai lệch bên trong kênh do biến chưa quan sát vẫn có thể tồn tại.
14. Bản trả lời tốt phải nêu **72/100 trong respondents**, cơ chế tham gia tự nguyện, **100/1.000**, chênh cơ cấu, khả năng sai lệch, không khẳng định tỷ lệ toàn khung và đề xuất kiểm chứng. Có thể đối chiếu ví dụ mục 18.
15. **Không nhất thiết** chờ ước lượng toàn khung để kiểm tra một lỗi cụ thể. Có thể xác minh và sửa lỗi vận hành, nhưng không được suy tỷ lệ phổ biến của lỗi trong toàn bộ người dùng chỉ từ phản hồi tự nguyện.

## 23. Checklist bàn giao giới hạn suy rộng từ khảo sát tự nguyện

~~~text
MỤC TIÊU VÀ KHUNG
[ ] Quần thể mục tiêu được định nghĩa theo khách, hành vi, kỳ và khu vực.
[ ] Khung khảo sát có snapshot, số ID duy nhất và mức độ bao phủ.
[ ] Có bằng chứng ai được mời; phân biệt sent, delivered, seen nếu biết.
[ ] Cơ chế tham gia tự nguyện được mô tả đúng, không gọi là random.
[ ] Tên câu hỏi, thang đo và điều kiện điểm hợp lệ đã được chốt.

SỐ LIỆU VÀ ĐỘ HẠT
[ ] Có N eligible, n respondents, số hài lòng và số không trả lời.
[ ] Một người chỉ tính một lần trên mỗi wave/câu theo quy tắc.
[ ] Mẫu số tỷ lệ trong respondents khác mẫu số của toàn khung.
[ ] Điểm không hài lòng (1–3) không bị coi là nonresponse.
[ ] Người không có điểm không tự được gán outcome bằng 0.
[ ] Tỷ lệ theo nhóm dùng đúng khung và cùng định nghĩa ID.
[ ] MISSING_KEY và UNMAPPED_CODE không bị mất/nhập nhằng.

ĐÁNH GIÁ GIỚI HẠN
[ ] So cơ cấu respondents với khung trên biến quan sát được.
[ ] Có bằng chứng về độ bao phủ và tỷ lệ tham gia, không chỉ n.
[ ] Không tự suy hướng/mức nonresponse bias nếu chưa biết.
[ ] Mọi điều chỉnh trọng số có công thức và giả định được ghi rõ.
[ ] Nhóm có N>0 nhưng n=0 được báo là không có ước lượng trực tiếp.
[ ] Có kịch bản độ nhạy, không nhập dữ liệu giả định vào dữ liệu thật.
[ ] Không dùng MOE mẫu ngẫu nhiên cho voluntary responders không có thiết kế.
[ ] Không gán nhân quả khi chỉ so respondents giữa phân khúc.

CÔNG BỐ VÀ HÀNH ĐỘNG
[ ] Ghi rõ con số đo cho ai, vào kỳ nào, từ bao nhiêu câu trả lời.
[ ] Ghi điều chưa biết (đặc biệt outcome của nonrespondents).
[ ] Chú thích giới hạn ở gần biểu đồ và phần kết luận.
[ ] Khuyến nghị cân xứng mức tin cậy; không tạo KPI đại diện vô căn cứ.
[ ] Có kế hoạch kiểm chứng/bổ sung dữ liệu theo nhóm đang thiếu.
[ ] Lưu phương pháp, snapshot, metric version và người chịu trách nhiệm.
~~~

**Ghi nhớ:** **Người tự nguyện trả lời không tự động đại diện cho người không trả lời**. Trong bộ ví dụ, **72/100 = 72%** là tỷ lệ hài lòng quan sát được **trong respondents**, còn tỷ lệ thật của **1.000 khách đủ điều kiện** chưa được xác định vì thiếu điểm của 900 người. Hiệu chỉnh cơ cấu kênh cho kết quả **64%** chỉ dưới giả định mạnh về tính đại diện **bên trong từng kênh**; những kịch bản khác cũng phù hợp với dữ liệu đã thấy. Một bản phân tích đáng tin phải **nói rõ quần thể, bằng chứng, giả định, giới hạn và mức khuyến nghị** trước khi suy rộng ra quyết định kinh doanh.
