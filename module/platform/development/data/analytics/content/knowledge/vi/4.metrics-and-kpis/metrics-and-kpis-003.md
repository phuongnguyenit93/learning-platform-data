# Định nghĩa tử số, mẫu số, cửa sổ thời gian và nhóm đủ điều kiện

Cùng một chỉ số “tỷ lệ chuyển đổi”, hai báo cáo có thể đưa ra hai kết quả khác nhau dù dùng đúng một kho dữ liệu. Một báo cáo đếm **người dùng**, báo cáo khác đếm **lượt truy cập**; một báo cáo tính đơn hoàn tất trong ngày, báo cáo khác tính đơn phát sinh trong ngày rồi theo dõi đến lúc hoàn tất. Nếu không chốt quy tắc đo lường, sự khác biệt này rất dễ bị hiểu nhầm thành biến động kinh doanh.

Trong **Data Analytics**, định nghĩa chỉ số là bước chuyển câu hỏi kinh doanh thành phép đo có thể tái lập. Trước khi khám phá dữ liệu bằng Python hoặc R, phân khúc người dùng, kiểm định giả thuyết, phân tích thử nghiệm hay dự báo, nhóm cần trả lời chính xác: **đếm gì ở tử số, đếm gì ở mẫu số, quan sát trong khoảng nào và ai hoặc sự kiện nào đủ điều kiện để được tính?**

Sau bài học, người học có thể:

- Viết công thức KPI kèm đơn vị phân tích, quy tắc đếm và định nghĩa nghiệp vụ của từng thành phần.
- Phân biệt **cửa sổ tạo cohort**, **cửa sổ xảy ra kết quả**, **thời điểm chốt dữ liệu** và **cửa sổ báo cáo**.
- Thiết lập điều kiện đủ tư cách tham gia (*eligibility*) độc lập với kết quả đang đo, hạn chế sai lệch chọn mẫu.
- Tính một KPI trên dữ liệu giả định, kiểm tra được tử số là tập con của mẫu số khi định nghĩa chỉ số yêu cầu điều đó.
- Triển khai và kiểm tra một phép đo bằng SQL, sau đó sử dụng cùng định nghĩa cho Python, R, dashboard hoặc thí nghiệm.

## 1. Vì sao tên KPI chưa phải định nghĩa KPI?

Ví dụ, một nền tảng cho thuê muốn biết “bao nhiêu yêu cầu thuê được xác nhận nhanh”. Những cách hiểu sau đều có vẻ hợp lý nhưng trả lời **câu hỏi khác nhau**:

| Cách tính | Đối tượng thực sự được đo | Vấn đề nếu hiểu nhầm |
| --- | --- | --- |
| Số lượt xác nhận trong ngày / số yêu cầu tạo trong ngày | Hai dòng sự kiện có thể thuộc các yêu cầu khác nhau | Tử số không nhất thiết thuộc mẫu số, tỷ lệ dễ biến động do độ trễ. |
| Số yêu cầu được xác nhận bất kỳ lúc nào / số yêu cầu tạo trong tháng | Khả năng cuối cùng được xác nhận của một cohort | Không phản ánh tốc độ xác nhận; cohort gần hiện tại bị theo dõi ngắn hơn. |
| Số yêu cầu tạo trong tháng được xác nhận trong 24 giờ / số yêu cầu tạo trong tháng | Mức hoàn thành nhanh trên cohort mới tạo | Cần xử lý các yêu cầu chưa đủ 24 giờ quan sát. |
| Số yêu cầu hợp lệ, đủ 24 giờ quan sát và xác nhận đúng hạn / số yêu cầu hợp lệ, đủ 24 giờ quan sát | Tỷ lệ xác nhận nhanh trong nhóm đủ điều kiện | Cần quy tắc rõ về “hợp lệ”, thời điểm bắt đầu và dữ liệu đến muộn. |

Vì vậy, câu hỏi đầu tiên không phải “SQL nào nhanh hơn?” mà là “người ra quyết định cần **phép đo nào**?”. Nếu mục tiêu là đánh giá thời gian phản hồi của nhà cung cấp, tỷ lệ xác nhận trong 24 giờ thường liên quan trực tiếp hơn số lượt xác nhận được ghi nhận trong một ngày.

Một định nghĩa KPI tốt cần có **hợp đồng đo lường** (*metric contract*): công thức, đơn vị, phạm vi, thời gian, ngoại lệ, chủ sở hữu và cách kiểm chứng. Hợp đồng này giúp cùng một chỉ số giữ nguyên ý nghĩa khi xuất hiện trên báo cáo định kỳ, dashboard, phân tích cohort và kiểm định A/B.

## 2. Bốn thành phần bắt buộc của một tỷ lệ

Với một KPI dạng **tỷ lệ hoàn thành**, cách viết khái quát là:

\[
\text{Tỷ lệ hoàn thành (\%)} =
\frac{\text{Số đơn vị đủ điều kiện đạt kết quả}}
{\text{Tổng số đơn vị đủ điều kiện có thể đạt kết quả}}
\times 100
\]

Trong đó:

1. **Tử số (numerator):** Những đơn vị thỏa điều kiện của kết quả cần đo.
2. **Mẫu số (denominator):** Toàn bộ các đơn vị thuộc quần thể có cơ hội đạt kết quả theo định nghĩa.
3. **Cửa sổ thời gian (time window):** Khoảng dùng để chọn đơn vị, quan sát kết quả và chốt dữ liệu.
4. **Nhóm đủ điều kiện (eligible population):** Tập người dùng, yêu cầu, phiên hoặc giao dịch phải được xem xét từ đầu theo tiêu chuẩn nhất quán.

Ví dụ, “tỷ lệ yêu cầu hợp lệ được xác nhận trong 24 giờ” có thể định nghĩa:

- **Đơn vị phân tích:** Một mã yêu cầu thuê hợp lệ, duy nhất.
- **Mẫu số:** Số yêu cầu hợp lệ tạo trong cohort đã chọn và có đủ 24 giờ để quan sát kết quả.
- **Tử số:** Số yêu cầu trong mẫu số có ít nhất một lần xác nhận hợp lệ từ lúc tạo đến **không quá 24 giờ sau khi tạo**.
- **Cửa sổ cohort:** Khoảng ngày tạo yêu cầu được chỉ định theo múi giờ thống nhất.
- **Cửa sổ kết quả:** Từ thời điểm tạo đến thời điểm tạo cộng 24 giờ cho **từng** yêu cầu.
- **Tập đủ điều kiện:** Các yêu cầu thật, thuộc phạm vi kinh doanh và thỏa điều kiện được xác lập độc lập với việc chúng có được xác nhận hay không.

Với **tỷ lệ chuyển đổi trên cohort**, tử số phải là **tập con** của mẫu số; vì thế với mẫu số lớn hơn 0 cần có:

\[
0 \leq \text{tử số} \leq \text{mẫu số},\qquad 0\% \leq \text{tỷ lệ} \leq 100\%.
\]

Tính chất tập con **không áp dụng cho mọi loại tỷ số**. Chẳng hạn, doanh thu trên người dùng (ARPU) lấy tổng tiền chia số người, và số lượt nhấp trên lượt hiển thị có thể đếm nhiều sự kiện nhấp từ một lượt hiển thị nếu hệ thống cho phép. Với các KPI đó, phải xác định rõ đơn vị của cả hai vế và không dùng kiểm tra “tử số ≤ mẫu số” một cách máy móc.

## 3. Chọn đúng đơn vị phân tích trước khi đếm

Một người dùng có thể có nhiều phiên, nhiều lần gửi yêu cầu, một yêu cầu có thể phát sinh nhiều sự kiện và một đơn thuê có thể có nhiều bản ghi trạng thái. Chỉ một trong các cấp này thường là đơn vị thích hợp cho một KPI cụ thể.

| KPI cần đo | Đơn vị phù hợp thường gặp | Sai lầm phổ biến |
| --- | --- | --- |
| Tỷ lệ người dùng mới hoàn thành đăng ký | Người dùng hoặc lần đăng ký, theo quy tắc định danh đã chốt | Dùng số lượt mở màn hình làm mẫu số. |
| Tỷ lệ yêu cầu thuê được xác nhận trong 24 giờ | Yêu cầu thuê hợp lệ | Đếm mọi sự kiện xác nhận, kể cả xác nhận lại cùng yêu cầu. |
| Tỷ lệ phiên có giao dịch | Phiên đủ điều kiện | Trộn số người mua vào tử số phiên. |
| Tỷ lệ người dùng quay lại ngày 7 | Người dùng thuộc cohort đăng ký | Lấy tổng số lượt mở ứng dụng ngày 7 làm tử số người dùng. |
| Tỷ lệ đơn bị hủy | Đơn thuê trong quần thể đã định nghĩa | Loại những đơn đã hủy khỏi mẫu số rồi mới tính tỷ lệ hủy. |

Muốn dùng đếm duy nhất, cần định nghĩa **khóa nhận dạng**. Ví dụ, một yêu cầu được tạo một lần nhưng có ba sự kiện “confirmed” do gửi lặp từ client: tử số là **một yêu cầu** xác nhận thành công, không phải ba xác nhận. Nếu các mã yêu cầu trùng do lỗi đồng bộ, cần có quy tắc khử trùng và kiểm tra độ tin cậy của khóa.

Không nên mặc định dùng phép đếm duy nhất ở mọi nơi: số đơn trên mỗi khách hàng cần đếm **đơn**, còn tỷ lệ khách có ít nhất một đơn cần đếm **khách**. Hai phép đo trả lời những câu hỏi khác nhau.

### Tử số có điều kiện nào ngoài “đã xảy ra”?

Một sự kiện được tính vào tử số cần xác định:

- Trạng thái nào được xem là thành công: ví dụ **xác nhận hợp lệ** chứ không phải “đã gửi thông báo xác nhận”.
- Lấy sự kiện đầu tiên, cuối cùng hay tồn tại ít nhất một sự kiện trong cửa sổ.
- Sự kiện phải xuất hiện **sau mốc bắt đầu** hay chỉ cần nằm trong ngày lịch.
- Kết quả đúng hạn tính **nhỏ hơn 24 giờ** hay **nhỏ hơn hoặc bằng 24 giờ**; nên chọn một quy tắc và áp dụng nhất quán.
- Có cần lọc lỗi, sự kiện hoàn tác, dữ liệu thử nghiệm hoặc sự kiện bị ghi nhận lại hay không.

Với ví dụ trong bài, quy tắc là **có ít nhất một xác nhận hợp lệ kể từ lúc tạo cho đến hết thời điểm tạo cộng đúng 24 giờ**, tức bao gồm trường hợp xác nhận chính xác ở mốc 24 giờ.

## 4. Phân biệt các loại cửa sổ thời gian

Từ “trong tuần” hoặc “trong 7 ngày” có thể mô tả nhiều cửa sổ khác nhau. Phải ghi đủ **mốc bắt đầu**, **mốc kết thúc**, **điều kiện biên**, **múi giờ** và **trường thời gian dùng để lọc**.

| Loại cửa sổ | Dùng để làm gì? | Ví dụ |
| --- | --- | --- |
| **Cửa sổ chọn cohort** | Chọn ai hoặc yêu cầu nào đi vào mẫu số | Yêu cầu tạo từ 00:00 ngày 01/05 đến trước 00:00 ngày 08/05/2027. |
| **Cửa sổ đo kết quả** | Xác định khi nào hành vi thành công được ghi nhận | Mỗi yêu cầu có tối đa 24 giờ kể từ thời điểm tạo để được xác nhận đúng hạn. |
| **Thời điểm chốt dữ liệu** (*as-of*) | Xác định dữ liệu đã quan sát tới lúc nào | Trích xuất lúc 12:00 ngày 08/05/2027. |
| **Cửa sổ báo cáo** | Xác định kỳ người đọc đang so sánh | Các cohort tạo trong tuần thứ nhất so với tuần thứ hai của tháng. |
| **Cửa sổ trượt** (*rolling*) | Theo dõi xu hướng trên nhiều cửa sổ giao nhau | Tỷ lệ của các yêu cầu tạo trong 7 ngày hoàn chỉnh gần nhất. |

### 4.1. Quy ước khoảng thời gian nửa mở

Một quy tắc hữu ích cho cửa sổ lịch là dùng **bao gồm đầu, không bao gồm cuối**:

\[
\text{start} \leq t < \text{end}.
\]

Ví dụ, cohort tạo từ ngày 01 đến hết ngày 07/05/2027 theo giờ Việt Nam được biểu diễn:

- **Bắt đầu:** 2027-05-01 00:00:00, múi giờ Asia/Ho_Chi_Minh (UTC+07).
- **Kết thúc loại trừ:** 2027-05-08 00:00:00, cùng múi giờ.

Quy tắc này tránh đếm chồng một sự kiện tại đúng 00:00 giữa hai kỳ báo cáo. Không nên viết “đến 23:59:59” nếu hệ thống lưu mili giây hoặc micro giây, vì có thể bỏ sót phần cuối của giây.

### 4.2. Thời gian xảy ra sự kiện và thời gian nhập hệ thống

Cần phân biệt **event time** (thời điểm hoạt động thực sự xảy ra) với **ingestion time** (thời điểm dữ liệu được nạp). Một xác nhận xảy ra lúc 10:00 nhưng log được nhập lúc 11:30 vẫn phải được xét theo giờ xác nhận nếu KPI đo hành vi của người dùng. Đồng thời, báo cáo chạy lúc 11:00 có thể chưa nhìn thấy sự kiện ấy.

Do đó, chỉ nói “dữ liệu tính đến 12:00” chưa đủ: phải có thông tin về **độ trễ nạp**, **watermark hoặc mốc dữ liệu được coi là đủ**, và chính sách cập nhật lại khi sự kiện đến muộn. Báo cáo có thể gắn nhãn **tạm thời** hoặc **đã chốt** tùy mức hoàn chỉnh.

### 4.3. Quan sát đủ 24 giờ và sai lệch do chưa đủ thời gian

Giả sử một yêu cầu được tạo lúc 22:00 hôm qua và trích xuất dữ liệu lúc 09:00 hôm nay. Yêu cầu này mới được quan sát 11 giờ. Nếu chưa thấy xác nhận, không thể khẳng định rằng nó **không** được xác nhận trong 24 giờ.

Có hai cách đo cần phân biệt:

- **Chỉ dùng các yêu cầu đã trưởng thành** (*matured cohort*): chỉ đưa vào mẫu số khi đã qua đủ thời gian quan sát và dữ liệu đến muộn đã được xử lý theo quy định.
- **Ước lượng khi còn quan sát dở:** dùng một phương pháp phù hợp với kiểm duyệt thời gian (*right censoring*), nhưng phải ghi rõ đây là **ước lượng** và các giả định đi kèm, không được gọi như tỷ lệ thô trên cohort hoàn chỉnh.

Mặc định của ví dụ trong bài là cách thứ nhất vì dễ đối chiếu và rõ điều kiện nghiệm thu.

### 4.4. Ngày thứ 7 khác với “trong 7 ngày đầu”

Với **retention D7**, thường cần xác định một người đăng ký vào **ngày D0**, sau đó có hoạt động đủ điều kiện vào **ngày lịch D7** theo múi giờ sản phẩm. Đây không phải là cùng một câu hỏi với “có quay lại bất kỳ lúc nào trong 7 × 24 giờ đầu tiên”.

Chẳng hạn, người đăng ký ngày 01/05: hoạt động ngày 08/05 là ứng viên của retention D7 theo quy ước ngày lịch; hoạt động ngày 03/05 chỉ chứng minh quay lại sớm, chưa chứng minh D7. Hai định nghĩa đều có ích, nhưng không nên gắn chung nhãn “retention 7 ngày”.

## 5. Nhóm đủ điều kiện: ai thực sự có cơ hội được tính?

**Eligibility** là tập điều kiện để một đơn vị được đưa vào mẫu số. Ví dụ: yêu cầu thuê thật, được tạo trong kỳ, thuộc thị trường đang đo, không phải dữ liệu kiểm thử, có mã định danh hợp lệ và có đủ thời gian theo dõi.

Một quy tắc eligibility nên nêu rõ:

1. **Quần thể mục tiêu:** Khách hàng, phiên, yêu cầu, đơn hoặc nhóm nhà cung cấp nào?
2. **Điều kiện tại thời điểm gốc:** Thuộc tính được xác định khi đăng ký, tạo yêu cầu hoặc được phân vào thử nghiệm.
3. **Điều kiện loại trừ hợp lệ:** Dữ liệu test, bản ghi trùng, đối tượng không thuộc sản phẩm/khu vực, trường hợp không đủ điều kiện theo chính sách nghiệp vụ.
4. **Thời gian quan sát:** Cần bao lâu để có thể đánh giá thành công hay thất bại?
5. **Nguồn sự thật và quy tắc giá trị thiếu:** Lấy dữ liệu từ bảng nào? Trường không rõ được giữ, loại, hay báo là không xác định?
6. **Phiên bản quy tắc:** Khi điều kiện nghiệp vụ thay đổi, các kỳ trước có được tính lại không?

Một nguyên tắc quan trọng: **không định nghĩa eligibility dựa vào chính kết quả mà KPI cần đo**.

Ví dụ, nếu đo tỷ lệ yêu cầu được xác nhận trong 24 giờ, việc loại khỏi mẫu số tất cả yêu cầu “hủy trước khi xác nhận” vì chúng không thành công có thể làm tỷ lệ tăng giả tạo. Chỉ nên loại khi có một lý do nghiệp vụ độc lập với kết quả, được định nghĩa từ trước và có thể giải trình. Nếu hủy là một kết quả cạnh tranh với xác nhận, nên báo riêng tỷ lệ hủy hoặc phân tích thời gian đến các kết quả.

### Đóng băng thuộc tính phân khúc ở thời điểm nào?

Khi so sánh nhóm, phải xác định thuộc tính tại **thời điểm bắt đầu của đơn vị phân tích** hay tại thời điểm trích xuất.

Ví dụ, quy mô nhà cung cấp có thể tăng trong tháng. Nếu chia nhóm theo quy mô **hiện tại** để phân tích yêu cầu tạo ba tháng trước, một yêu cầu có thể chuyển nhóm theo thời gian dù không thay đổi dữ kiện lịch sử. Có thể dùng “quy mô nhà cung cấp tại lúc yêu cầu được tạo” nếu câu hỏi là hành vi lúc phát sinh yêu cầu. Nếu phân tích dựa trên phân khúc hiện tại, phải ghi đúng mục đích và không coi đó là phân khúc lịch sử.

Một lỗi thường gặp khác là **survivorship bias**: chỉ đưa nhà cung cấp còn hoạt động vào mẫu số rồi suy rộng kết quả cho mọi nhà cung cấp từng tham gia. Những người đã rời đi có thể chính là nhóm có trải nghiệm kém nhất.

## 6. Ví dụ tính đầy đủ: Tỷ lệ xác nhận trong 24 giờ

*Tình huống và dữ liệu trong phần này là giả định để học cách định nghĩa KPI, không phải số liệu thực của một doanh nghiệp.*

Một nền tảng cho thuê muốn biết tỷ lệ yêu cầu thuê hợp lệ được xác nhận trong vòng 24 giờ của cohort tạo trong tuần từ **01/05 đến hết 07/05/2027**. Dữ liệu được trích xuất tại **08/05/2027 12:00**, theo giờ Việt Nam. Giả sử các sự kiện đến lúc trích xuất đều đã được nạp đầy đủ; trong môi trường thật phải kiểm chứng giả định này.

### 6.1. Quy tắc đo đã thống nhất

| Thành phần | Quy tắc |
| --- | --- |
| Đơn vị | Một yêu cầu thuê duy nhất, xác định bằng mã yêu cầu. |
| Mẫu số gốc | Các yêu cầu tạo trong khoảng [01/05/2027 00:00, 08/05/2027 00:00), giờ Việt Nam. |
| Đủ điều kiện | Không phải yêu cầu test hoặc spam **được nhận diện theo tiêu chuẩn tại lúc tạo**. |
| Đủ thời gian quan sát | Thời điểm tạo cộng 24 giờ không muộn hơn mốc trích xuất; cần có dữ liệu sự kiện đủ hoàn chỉnh. |
| Tử số | Các yêu cầu thuộc mẫu số cuối cùng có ít nhất một xác nhận hợp lệ kể từ lúc tạo đến hết mốc tạo + 24 giờ. |
| Phân khúc | Thiết bị dùng khi tạo yêu cầu: di động hoặc máy tính. |
| Đơn vị hiển thị | Phần trăm, làm tròn đến hai chữ số sau dấu phẩy khi báo cáo. |

### 6.2. Từng bước xác định mẫu số

Giả sử sau khi khử trùng mã yêu cầu, dữ liệu có:

| Bước | Số yêu cầu | Cách giải thích |
| --- | ---: | --- |
| Yêu cầu duy nhất tạo trong cohort | 1.050 | Toàn bộ mã yêu cầu trong kỳ, trước lọc nghiệp vụ. |
| Loại yêu cầu test | 30 | Đã được đánh dấu test theo tiêu chuẩn tại thời điểm tạo. |
| Loại yêu cầu spam | 20 | Không trùng với 30 yêu cầu test đã loại ở trên. |
| Yêu cầu hợp lệ còn lại | 1.000 | 1.050 − 30 − 20. |
| Chưa đủ 24 giờ quan sát | 100 | Đã tạo quá gần thời điểm trích xuất, chưa thể chốt kết quả. |
| **Mẫu số chính thức** | **900** | 1.000 − 100, là các yêu cầu đủ điều kiện và đủ thời gian quan sát. |

Giả sử trong **900** yêu cầu ở mẫu số, **585** yêu cầu có xác nhận hợp lệ trong 24 giờ:

\[
\text{Tỷ lệ xác nhận 24 giờ} = \frac{585}{900}\times100\% = 65,00\%.
\]

Không được dùng **585 / 1.050**, vì 1.050 chứa dữ liệu không đủ điều kiện và chưa đủ thời gian quan sát. Cũng không được dùng **585 / 1.000** rồi gắn nhãn tỷ lệ hoàn chỉnh; 100 yêu cầu chưa đủ thời gian vẫn có thể được xác nhận trước khi hết hạn.

### 6.3. Tính theo nhóm và đối chiếu tổng

| Thiết bị tại lúc tạo | Yêu cầu đủ điều kiện, đã trưởng thành (mẫu số) | Xác nhận đúng hạn (tử số) | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Di động | 540 | 324 | 60,00% |
| Máy tính | 360 | 261 | 72,50% |
| **Tổng** | **900** | **585** | **65,00%** |

Kiểm tra: **540 + 360 = 900** và **324 + 261 = 585**. Tỷ lệ tổng được tính bằng **585/900**, không lấy trung bình không trọng số của 60,00% và 72,50% (cho kết quả 66,25%).

Chênh lệch tỷ lệ máy tính so với di động là **72,50% − 60,00% = 12,50 điểm phần trăm**. Đây là **khác biệt quan sát được giữa hai phân khúc**, chưa chứng minh dùng máy tính làm tăng khả năng xác nhận. Khác biệt có thể do nhà cung cấp, loại tài sản, khu vực, giá, nhu cầu hoặc các yếu tố gây nhiễu khác.

Nếu bảng dữ liệu còn một nhóm “không rõ thiết bị”, phải tính nhóm ấy hoặc báo riêng cùng chính sách xử lý giá trị thiếu. Không được lặng lẽ bỏ nhóm để các phân khúc có vẻ cộng khớp với tổng.

## 7. Mẫu triển khai SQL nhất quán với định nghĩa

Ví dụ dưới đây dùng cú pháp **PostgreSQL**, với cấu trúc bảng **giả định**:

- **rental_requests:** request_id (khóa duy nhất), created_at (timestamp with time zone), platform_at_create, is_test_at_creation, is_spam_at_creation.
- **request_confirmations:** request_id, confirmed_at (timestamp with time zone), is_valid_confirmation.

Mục tiêu là tính mẫu số và tử số trên **cùng tập yêu cầu**, đồng thời tránh nhân bản đơn vị khi một yêu cầu có nhiều sự kiện xác nhận.

~~~sql
WITH eligible AS (
    SELECT
        r.request_id,
        r.created_at,
        r.platform_at_create
    FROM rental_requests AS r
    WHERE r.created_at >= TIMESTAMPTZ '2027-05-01 00:00:00+07'
      AND r.created_at <  TIMESTAMPTZ '2027-05-08 00:00:00+07'
      AND r.is_test_at_creation IS FALSE
      AND r.is_spam_at_creation IS FALSE
      -- Chỉ lấy yêu cầu đã đủ 24 giờ quan sát tại mốc chốt.
      AND r.created_at + INTERVAL '24 hours'
          <= TIMESTAMPTZ '2027-05-08 12:00:00+07'
),
per_request AS (
    SELECT
        e.request_id,
        e.platform_at_create,
        COUNT(c.request_id) > 0 AS confirmed_in_24h
    FROM eligible AS e
    LEFT JOIN request_confirmations AS c
        ON c.request_id = e.request_id
       AND c.is_valid_confirmation IS TRUE
       AND c.confirmed_at >= e.created_at
       AND c.confirmed_at <= e.created_at + INTERVAL '24 hours'
    GROUP BY
        e.request_id,
        e.platform_at_create
)
SELECT
    platform_at_create,
    COUNT(*) AS denominator,
    COUNT(*) FILTER (WHERE confirmed_in_24h) AS numerator,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE confirmed_in_24h)
        / NULLIF(COUNT(*), 0),
        2
    ) AS confirmed_rate_pct
FROM per_request
GROUP BY platform_at_create
ORDER BY platform_at_create;
~~~

Giải thích các lựa chọn quan trọng:

- Hai mốc thời gian tạo cohort là **nửa mở** và có chỉ rõ UTC+07, tránh rơi một sự kiện vào hai kỳ liền kề.
- Điều kiện đủ 24 giờ được áp dụng ở **mẫu số**, trước khi đếm kết quả. Đây là kiểm tra “đủ thời gian theo dõi”, không phải điều kiện thành công.
- Phép nối chỉ nhận xác nhận hợp lệ trong đúng cửa sổ của **từng yêu cầu**.
- Một yêu cầu có nhiều sự kiện xác nhận vẫn chỉ tạo **một bản ghi per_request**, và COUNT(c.request_id) > 0 diễn đạt “ít nhất một”.
- **NULLIF** ngăn chia cho 0. Với một nhóm có mẫu số 0, cần trình bày “không đủ dữ liệu”, không biến giá trị chưa xác định thành 0%.
- Điều kiện IS FALSE khiến trường cờ test/spam **NULL** không được mặc định xem là hợp lệ. Cần thống kê các giá trị thiếu và thống nhất xử lý trước khi chạy KPI chính thức.

**Điều kiện áp dụng:** request_id trong rental_requests thực sự duy nhất; timestamp đáng tin cậy; cờ test/spam là trạng thái được ghi nhận theo chính sách tại thời điểm tạo; dữ liệu xác nhận đã nạp đầy đủ cho các yêu cầu đến hạn. Nếu thiếu bất kỳ điều kiện nào, phải bổ sung bước kiểm tra hoặc điều chỉnh nguồn dữ liệu. Đoạn SQL là minh họa, không được coi là kết quả đã chạy trên dữ liệu thực.

Với Python, R hoặc công cụ BI, có thể dùng cùng logic: lọc cohort → xác định eligibility → lọc các đơn vị trưởng thành → gom sự kiện theo khóa → đánh dấu thành công → tổng hợp tử số, mẫu số. Quan trọng nhất là **không để ngôn ngữ lập trình thay đổi quy tắc đo**.

## 8. Áp dụng nguyên tắc cho các KPI khác

### 8.1. Tỷ lệ hoàn tất bước trong phễu

Nếu muốn đo “tỷ lệ người bắt đầu đăng ký rồi hoàn thành đăng ký trong 48 giờ”:

- **Mẫu số:** Người có lần bắt đầu đăng ký hợp lệ trong cohort, đã đủ 48 giờ quan sát.
- **Tử số:** Người trong mẫu số hoàn thành đăng ký hợp lệ trong 48 giờ sau lần bắt đầu dùng làm mốc.
- **Lưu ý:** Phải quy định lần bắt đầu nào được chọn khi người dùng thử nhiều lần. Nếu chọn lại lần bắt đầu **ngay trước lần thành công**, tỷ lệ có thể bị thổi phồng vì bỏ qua các lần thất bại trước đó.

Nếu quyết định cần đo tỷ lệ **phiên** hoàn tất, phải chuyển cả tử số lẫn mẫu số sang đơn vị phiên thay vì trộn người dùng và phiên.

### 8.2. Tỷ lệ người dùng quay lại ngày 7

- **Mẫu số:** Người dùng mới hợp lệ của cohort đăng ký ngày D0, có đủ khả năng quan sát hết ngày lịch D7.
- **Tử số:** Những người trong mẫu số có ít nhất một hoạt động được định nghĩa là “quay lại” vào ngày lịch D7 theo múi giờ sản phẩm.
- **Lưu ý:** Không lẫn “D7” với “ít nhất một lần quay lại trong bảy ngày”. Phải chốt có tính những lần tự mở ứng dụng, hệ thống đồng bộ tự động hay chỉ hành động có chủ ý của người dùng.

### 8.3. Tỷ lệ hủy đơn

“Tỷ lệ hủy” có thể là **số đơn tạo trong kỳ rồi bị hủy trong 7 ngày** chia **số đơn tạo trong kỳ có đủ 7 ngày theo dõi**; hoặc **số đơn hủy trong kỳ** chia một tập đơn đang hoạt động của kỳ. Hai công thức có mục đích khác nhau. Cần chọn một và gọi tên rõ ràng, đặc biệt khi đánh giá cải tiến quy trình.

### 8.4. Chỉ số không có dạng tập con

Một số KPI có bản chất khác:

| KPI | Cách đo tiêu biểu | Điều cần nêu rõ |
| --- | --- | --- |
| Doanh thu trên người dùng (ARPU) | Tổng doanh thu được ghi nhận / số người dùng trong quần thể được chọn | Doanh thu sau hoàn tiền được xử lý ra sao, tính người dùng hoạt động hay toàn bộ người dùng. |
| Giá trị đơn hàng trung bình (AOV) | Tổng giá trị đơn hàng đủ điều kiện / số đơn hàng đủ điều kiện | Đơn hủy, đơn hoàn tiền, thuế, phí, tiền tệ và quy tắc hạch toán. |
| Số lần hỗ trợ trên 1.000 đơn | Số yêu cầu hỗ trợ liên quan / số đơn đủ điều kiện × 1.000 | Một đơn có thể phát sinh nhiều yêu cầu hỗ trợ, nên tử số có thể lớn hơn số đơn. |
| Tỷ lệ nhấp (CTR) | Lượt nhấp đủ điều kiện / lượt hiển thị đủ điều kiện × 100% | Nêu cách đếm nhấp lặp, lọc bot, cửa sổ ghi nhận và đơn vị của sự kiện. |

Với các KPI như ARPU, phải kiểm tra **tính tương thích của quần thể và kỳ ghi nhận** thay cho điều kiện “tử số phải là tập con mẫu số”.

## 9. Tổng hợp, phân khúc và so sánh mà không làm méo KPI

### 9.1. Tỷ lệ tổng là tỷ lệ có trọng số theo mẫu số

Nếu phân khúc A có 100 đối tượng và 80 thành công (80%), phân khúc B có 900 đối tượng và 450 thành công (50%):

\[
\text{Tỷ lệ chung} = \frac{80+450}{100+900} \times100\% = 53\%.
\]

Trung bình đơn giản (80% + 50%) / 2 = 65% **không phải tỷ lệ chung** của 1.000 đối tượng. Khi tổng hợp theo ngày, khu vực hoặc kênh, cần **cộng tử số, cộng mẫu số rồi mới chia**, miễn là các nhóm không chồng lặp và dùng cùng quy tắc.

### 9.2. Nhóm có thể chồng lặp

Một người có thể dùng cả di động và máy tính; một yêu cầu có thể đến từ nhiều nguồn tiếp thị được gắn nhãn. Nếu thống kê theo nhóm như vậy, tổng tử số và mẫu số của các nhóm có thể **lớn hơn** tổng toàn hệ thống.

Vì vậy, báo cáo phải ghi nhóm **loại trừ nhau** hay **có thể chồng lặp**. Nếu mục tiêu là đối chiếu tổng, cần quy tắc gán mỗi đơn vị vào đúng một nhóm hoặc giữ một nhóm “khác/không xác định”.

### 9.3. Thay đổi thành phần làm thay đổi tỷ lệ chung

Tỷ lệ toàn hệ thống có thể giảm khi tỷ trọng đối tượng chuyển về nhóm có tỷ lệ vốn thấp, ngay cả khi từng nhóm cải thiện. Đây là một biểu hiện liên quan đến **nghịch lý Simpson**. Khi so sánh các kỳ hoặc nhóm thử nghiệm, nên quan sát cả:

- Tỷ lệ chung và tử số/mẫu số của từng kỳ.
- Phân bố quần thể theo các phân khúc quan trọng.
- Các khác biệt về điều kiện đủ tư cách, độ chín cohort, nguồn dữ liệu.
- Kết quả chuẩn hóa hoặc phân tích điều chỉnh nếu mục tiêu đòi hỏi so sánh công bằng.

Không nên gán nguyên nhân cho một thay đổi KPI chỉ vì một đường biểu diễn tăng hoặc giảm.

## 10. Những lỗi cần kiểm tra trước khi xuất bản KPI

| Lỗi | Hậu quả | Phép kiểm tra hoặc cách khắc phục |
| --- | --- | --- |
| Tử số và mẫu số khác đơn vị | Tỷ lệ sai ý nghĩa | Chốt khóa và đơn vị phân tích; kiểm tra tập con nếu là tỷ lệ chuyển đổi. |
| Đếm sự kiện thay vì thực thể | Một yêu cầu được tính nhiều lần | Khử trùng trên khóa hợp lệ; tổng hợp theo đơn vị trước khi tính tỷ lệ. |
| Lọc theo thời gian của tử số thay vì theo cohort | Tử số có thể đến từ cohort khác | Chọn quần thể từ mốc bắt đầu rồi theo dõi kết quả của chính quần thể đó. |
| Đưa cohort chưa đủ thời gian theo dõi vào mẫu số | Tỷ lệ thấp giả tạo ở kỳ gần hiện tại | Dùng cohort đã trưởng thành hoặc mô hình kiểm duyệt thích hợp. |
| Chỉ giữ các bản ghi “đã xác nhận” trước khi tạo mẫu số | Chọn mẫu theo kết quả, KPI bị nâng cao | Xác định eligibility độc lập với thành công hay thất bại. |
| Loại người hủy hoặc người rời đi sau khi quan sát kết quả | Sai lệch sống sót | Giữ quần thể gốc; đo kết quả hủy hoặc rời đi riêng. |
| Trộn múi giờ hoặc điều kiện biên | Lệch dữ liệu ở ngày đầu/cuối | Dùng một múi giờ báo cáo, thời điểm có offset và khoảng nửa mở. |
| Bỏ qua dữ liệu đến muộn | Các kỳ gần đây thay đổi khi chạy lại | Ghi as-of, watermark, độ trễ và chính sách chốt lại. |
| Dùng trung bình các phần trăm phân khúc | Tỷ lệ chung bị sai | Tính tổng tử số/tổng mẫu số. |
| Mẫu số 0 hoặc nhóm quá nhỏ | Chia cho 0 hoặc kết quả rất nhiễu | Hiển thị không đủ dữ liệu; thêm kích thước mẫu và độ bất định. |
| Quy tắc thay đổi nhưng không đổi nhãn | Không so sánh được KPI xuyên thời gian | Quản lý phiên bản định nghĩa và ghi ngày hiệu lực. |
| Chỉ xem thay đổi phần trăm | Nhầm tỷ lệ tăng tương đối với điểm phần trăm | Nêu cả hai đơn vị khi thích hợp. |

### Kiểm tra dữ liệu thiếu và trường hợp mẫu số bằng 0

Giá trị thiếu có thể mang ý nghĩa rất khác nhau:

- **Thiếu khóa:** Có thể không thể xác định đơn vị, cần kiểm tra nguồn và tránh tính đếm trùng.
- **Thiếu thời điểm tạo/xác nhận:** Có thể không kết luận được đúng hạn; cần ghi số lượng và ảnh hưởng.
- **Thiếu nhãn phân khúc:** Không nên âm thầm loại khỏi tổng; giữ nhóm “không xác định” nếu phù hợp.
- **Không có trường hợp đủ điều kiện:** KPI tỷ lệ **chưa xác định**, không mặc định là 0%.

Nếu tỷ lệ thiếu tập trung ở thiết bị, khu vực hoặc thời gian nhất định, chỉ báo thiếu ít bản ghi chưa bảo đảm KPI ít sai lệch. Cần kiểm tra tính chọn lọc của dữ liệu thiếu trước khi khẳng định chất lượng.

## 11. Metric contract: mẫu để dùng chung trong dự án phân tích

Có thể lưu bảng định nghĩa ngắn này cùng truy vấn dữ liệu, notebook Python/R, dashboard hoặc tài liệu phân tích.

| Trường | Nội dung cần ghi |
| --- | --- |
| Tên KPI và mã định danh | Tên dễ hiểu, không trùng với chỉ số có định nghĩa khác. |
| Câu hỏi kinh doanh | Quyết định hoặc thay đổi hành vi cần theo dõi. |
| Loại KPI | Tỷ lệ chuyển đổi, tỷ lệ theo cohort, tỷ số trên đơn vị, giá trị trung bình... |
| Đơn vị phân tích | Người dùng, yêu cầu, phiên, đơn, sự kiện hoặc nhóm cụ thể. |
| Khóa nhận dạng và khử trùng | ID nào được dùng; cách xử lý sự kiện/bản ghi lặp. |
| Công thức tử số | Điều kiện kết quả, trạng thái hợp lệ, quy tắc đếm. |
| Công thức mẫu số | Quần thể gốc và điều kiện đủ tư cách. |
| Mốc thời gian gốc | Ngày đăng ký, tạo đơn, vào thử nghiệm hoặc sự kiện khác. |
| Cửa sổ đo kết quả | Sau bao lâu; điều kiện biên bao gồm/loại trừ. |
| Múi giờ và cửa sổ báo cáo | Múi giờ, lịch ngày/tuần, khoảng nửa mở. |
| As-of, độ trễ và độ chín | Khi nào chốt kết quả; xử lý sự kiện đến muộn. |
| Phân khúc và ngoại lệ | Nhóm có chồng lặp không; quy tắc cho giá trị thiếu. |
| Nguồn dữ liệu | Bảng, trường, chủ sở hữu, tần suất cập nhật. |
| Kiểm tra chất lượng | Mẫu số không âm, tập con, đối chiếu tổng, độ bao phủ. |
| Cách hiển thị và làm tròn | Phần trăm, điểm phần trăm, số chữ số, mẫu số tối thiểu. |
| Chủ sở hữu và phiên bản | Ai duyệt thay đổi; ngày hiệu lực; cách so sánh lịch sử. |

Định nghĩa nên được **duyệt bởi bên nghiệp vụ và bên dữ liệu**, đồng thời lưu chung với kết quả. Nếu phát hiện lỗi, bản sửa cần ghi rõ những kỳ nào bị ảnh hưởng và có cần tính lại báo cáo hay không.

## 12. Dùng KPI đúng cách trong thử nghiệm và dự báo

### Trong phân tích A/B

Phải thống nhất **đơn vị ngẫu nhiên hóa**, **đơn vị tính KPI** và **điều kiện đủ tư cách**. Nếu phân nhóm theo người dùng nhưng KPI tính trên từng yêu cầu, nhiều yêu cầu của một người có thể không độc lập với nhau. Phương pháp suy luận thống kê phải phản ánh điều này.

Không nên chỉ so sánh “người đã nhìn thấy và tương tác với tính năng” ở nhóm thử nghiệm với toàn bộ đối chứng nếu cơ hội tiếp xúc bị ảnh hưởng bởi chính phân nhóm. Phân tích theo phân bổ ban đầu (*intention-to-treat*, khi phù hợp) giúp tránh một số sai lệch do chọn đối tượng sau phân nhóm. Nếu muốn phân tích tác động ở nhóm thực sự tiếp xúc, phải chỉ rõ đó là ước lượng khác, có giả định và thiết kế riêng.

Nên chốt KPI chính, chỉ số bảo vệ, cửa sổ đo và nhóm đủ điều kiện **trước khi nhìn kết quả thử nghiệm**. Chọn lại mẫu số hoặc cửa sổ sau khi thấy kết quả có thể làm kết luận mất độ tin cậy.

### Trong dự báo và theo dõi xu hướng

Một chuỗi KPI chỉ dùng được để dự báo khi các kỳ có định nghĩa nhất quán. Nếu tuần hiện tại chứa nhiều cohort chưa đủ 24 giờ mà các tuần trước đều đã trưởng thành, mô hình dễ học nhầm sự sụt giảm do **độ trễ quan sát** thành sụt giảm nhu cầu.

Khi thay đổi quy tắc eligibility hoặc thời gian ghi nhận, cần xem xét tính lại lịch sử theo quy tắc mới, hoặc đánh dấu rõ **điểm gãy định nghĩa**. Không thể ghép hai chuỗi khác nghĩa rồi coi chúng là một đại lượng ổn định.

## 13. Bài tập áp dụng

*Tất cả số liệu sau là giả định độc lập với ví dụ yêu cầu thuê ở phần 6; không cộng dồn hai tình huống.*

Một sản phẩm muốn đo “tỷ lệ hoàn thành hướng dẫn ban đầu (onboarding) trong 24 giờ của người dùng đăng ký trong tuần 01–07/06/2027”. Nhóm chốt dữ liệu tại **08/06/2027 12:00**, giờ Việt Nam.

Sau khi khử trùng ID, có **800** người dùng đăng ký trong kỳ. Trong số đó: **40** tài khoản test và **20** tài khoản không thuộc đối tượng sử dụng theo chính sách được xác định ngay lúc đăng ký; hai nhóm không chồng lặp. Trong số người còn lại, **60** tài khoản đăng ký quá gần thời điểm trích xuất nên chưa đủ 24 giờ quan sát. Với nhóm đã đủ điều kiện và đủ 24 giờ, số liệu theo thiết bị lúc đăng ký như sau:

| Thiết bị | Người dùng đủ điều kiện, đã đủ thời gian | Hoàn thành onboarding đúng hạn |
| --- | ---: | ---: |
| Android | 400 | 180 |
| iOS | 280 | 160 |

Hãy tự trả lời trước khi xem gợi ý:

1. Viết mẫu số và tử số bằng lời, bao gồm cửa sổ tạo cohort và cửa sổ kết quả.
2. Tính số người đủ điều kiện trước khi lọc độ chín, mẫu số cuối cùng, tử số và tỷ lệ chung.
3. Tính tỷ lệ của Android và iOS; tỷ lệ chung có bằng trung bình hai tỷ lệ này không?
4. Điều gì xảy ra nếu người phân tích loại các tài khoản **không hoàn thành onboarding** khỏi mẫu số vì “chưa hoạt động”?
5. Có thể kết luận hệ điều hành iOS **gây ra** tỷ lệ hoàn thành cao hơn Android không? Dữ liệu cần bổ sung gì nếu muốn đánh giá tác động của một thay đổi onboarding?
6. Nếu một tài khoản hoàn thành tại đúng thời điểm đăng ký + 24 giờ, theo quy tắc trong bài tài khoản đó có được tính vào tử số không?

### Gợi ý tự đối chiếu

1. **Mẫu số:** Người dùng đăng ký từ 00:00 ngày 01/06 đến **trước** 00:00 ngày 08/06/2027 theo giờ Việt Nam; không thuộc hai loại loại trừ đã chốt khi đăng ký; và có đủ 24 giờ quan sát tại as-of. **Tử số:** Những người trong mẫu số hoàn thành onboarding hợp lệ từ lúc đăng ký đến không quá 24 giờ sau đăng ký.
2. Trước lọc độ chín có **800 − 40 − 20 = 740** người hợp lệ. Mẫu số cuối là **740 − 60 = 680**. Tử số là **180 + 160 = 340**. Tỷ lệ chung: **340 / 680 × 100% = 50,00%**.
3. Android: **180 / 400 = 45,00%**. iOS: **160 / 280 ≈ 57,14%**. Trung bình đơn giản hai tỷ lệ khoảng **51,07%**, không phải 50,00% vì mẫu số nhóm khác nhau.
4. Loại người chưa thành công khỏi mẫu số là **chọn mẫu dựa trên kết quả**, đẩy tỷ lệ lên sai lệch, trong trường hợp chỉ còn người thành công thì tỷ lệ có thể trở thành 100%.
5. Chênh lệch quan sát **không chứng minh quan hệ nhân quả** vì người dùng Android và iOS có thể khác nhau về kênh, địa lý, thiết bị, phiên bản ứng dụng hoặc hành vi. Nếu muốn đánh giá một thay đổi onboarding, cần thiết kế thử nghiệm phù hợp, theo dõi phân nhóm, chỉ số bảo vệ và điều kiện đủ tư cách đã chốt.
6. **Có**, bởi định nghĩa ở bài này chọn “không quá 24 giờ”, tức bao gồm mốc đúng 24 giờ, với điều kiện sự kiện hợp lệ và dữ liệu đủ hoàn chỉnh.

## 14. Checklist trước khi xuất bản một KPI

- [ ] Tên KPI và quyết định kinh doanh cần hỗ trợ đã được thống nhất.
- [ ] Đơn vị phân tích và khóa duy nhất đã rõ; có quy tắc đếm lặp.
- [ ] Tử số và mẫu số có công thức, điều kiện hợp lệ, nguồn dữ liệu cụ thể.
- [ ] Với tỷ lệ theo cohort, tử số thuộc cùng quần thể mẫu số; kiểm tra tử số không vượt mẫu số.
- [ ] Cửa sổ tạo cohort và kết quả được tách riêng; biết tính đúng hạn từ mốc nào.
- [ ] Khoảng lịch có múi giờ và quy tắc đầu/cuối; timestamp dùng cho KPI đã rõ.
- [ ] As-of, độ trễ dữ liệu và điều kiện trưởng thành của cohort được kiểm soát.
- [ ] Eligibility được định nghĩa độc lập với kết quả đang đo và có ngày hiệu lực.
- [ ] Phân khúc có quy tắc gán nhóm, xử lý chồng lặp và giá trị thiếu.
- [ ] Tỷ lệ tổng được tính từ tổng tử số và mẫu số; không lấy trung bình phần trăm tùy tiện.
- [ ] Mẫu số 0, nhóm ít quan sát và sai lệch dữ liệu thiếu được hiển thị đúng.
- [ ] Kết quả có thể tái lập và được đối chiếu với người phụ trách nghiệp vụ.
- [ ] Thay đổi định nghĩa có phiên bản và ghi rõ ảnh hưởng tới so sánh lịch sử.
- [ ] Trong thử nghiệm hoặc dự báo, tất cả kỳ/nhóm dùng KPI tương thích và giới hạn suy luận được nêu rõ.

**Ghi nhớ:** Một KPI đáng tin cậy là một **quy tắc chọn đơn vị, chọn thời gian và đếm kết quả** có thể giải thích và chạy lại. Khi tử số, mẫu số, cửa sổ thời gian và nhóm đủ điều kiện được chốt trước, nhà phân tích mới có thể sử dụng dữ liệu để kiểm định, phân khúc, dự báo và đề xuất quyết định với ý nghĩa nhất quán.
