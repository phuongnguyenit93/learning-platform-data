# Thiết kế kiểm thử theo bối cảnh và mục đích sử dụng

Hãy hình dung hai phần mềm đều có một nút **“Xác nhận”**. Ở ứng dụng xem phim, nút này lưu phim vào danh sách yêu thích. Ở hệ thống đặt vé tàu, nút xác nhận chỗ ngồi và có thể dẫn đến trừ tiền của khách. Hai nút có giao diện tương tự nhưng **hậu quả khi hoạt động sai hoàn toàn khác nhau**: một bên có thể gây bất tiện, bên kia có thể dẫn đến thanh toán trùng, mất chỗ hoặc tranh chấp giao dịch. Nếu dùng cùng một bộ test, cùng cách đánh giá “đã đủ kiểm thử” cho cả hai, nhóm dễ dành công sức sai chỗ.

Đó là ý nghĩa của nguyên tắc **kiểm thử phụ thuộc vào bối cảnh (testing is context dependent)**: cách kiểm thử phải phù hợp với **sản phẩm, đối tượng sử dụng, mục tiêu sử dụng, môi trường, rủi ro và các ràng buộc thực tế**. Không có một chiến lược hay kỹ thuật kiểm thử duy nhất tốt nhất cho mọi trường hợp.

Bài học nằm trong chương **Nguyên tắc kiểm thử** của mô-đun nền tảng kiểm thử phần mềm. Người học sẽ luyện cách chuyển thông tin bối cảnh thành quyết định cụ thể về **phạm vi, cấp độ, loại kiểm thử, test case, dữ liệu, môi trường, lựa chọn thủ công/tự động, bằng chứng và mức bao phủ theo rủi ro**.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao chiến lược kiểm thử phải thay đổi theo bối cảnh và mục đích sử dụng.
2. Thu thập các yếu tố bối cảnh có ảnh hưởng trực tiếp đến quyết định kiểm thử.
3. Phân biệt **mục tiêu kiểm thử**, **yêu cầu cần xác minh (verification)** và **nhu cầu sử dụng cần xác nhận (validation)**.
4. Phân tích rủi ro để ưu tiên test condition, test case và kỹ thuật kiểm thử phù hợp.
5. Chọn cấp độ kiểm thử, kiểm thử chức năng/phi chức năng, thủ công/tự động dựa trên chi phí, rủi ro và đặc điểm hệ thống.
6. Chuẩn bị dữ liệu và môi trường đủ đại diện cho điều kiện sẽ phát sinh failure.
7. Trình bày mức bao phủ, bằng chứng và rủi ro còn lại để hỗ trợ quyết định phát hành.

## 2. Nguyên tắc: kiểm thử phụ thuộc vào bối cảnh

Một trong các nguyên tắc nền tảng của kiểm thử phần mềm là **testing is context dependent**. Ý chính là: **những loại hệ thống khác nhau được kiểm thử theo những cách khác nhau**, bởi chất lượng cần chứng minh, xác suất sai và tác động khi sai không giống nhau.

Ví dụ:

| Bối cảnh | Điều có giá trị nhất với người dùng | Rủi ro đáng chú ý | Kiểm thử cần nhấn mạnh |
|---|---|---|---|
| Ứng dụng giải trí | Dễ dùng, nội dung đúng, trải nghiệm mượt | Mất trạng thái, giao diện khó hiểu, giật/lag | Usability, đa thiết bị, hiệu năng cảm nhận, kiểm thử khám phá |
| Hệ thống thanh toán | Số tiền chính xác, giao dịch tin cậy, bảo vệ thông tin | Trừ tiền trùng, ghi sai số dư, lộ dữ liệu | Unit/integration, kiểm thử giao dịch, idempotency, bảo mật, đối soát |
| Phần mềm điều khiển thiết bị có yếu tố an toàn | Hành vi dự đoán được, phản ứng an toàn khi sự cố | Hậu quả vật lý từ lỗi điều khiển | Phân tích nguy cơ, kiểm thử ranh giới, thời gian thực, fault injection, bằng chứng tuân thủ theo yêu cầu áp dụng |
| Công cụ nội bộ tổng hợp báo cáo | Dữ liệu đúng, dễ kiểm tra và sử dụng | Báo cáo sai quyết định, dữ liệu nhập lệch | Kiểm tra quy tắc biến đổi dữ liệu, truy vết nguồn, đối soát và thử nghiệp vụ |
| Bản mẫu kiểm chứng ý tưởng | Tìm hiểu nhu cầu và luồng sử dụng | Xây sai tính năng, tốn nguồn lực | Usability, quan sát người dùng, kiểm thử khám phá; kiểm tra kỹ những phần rủi ro cao dù chỉ là prototype |

Đây là **ví dụ về trọng tâm tương đối**, không phải quy tắc rằng ứng dụng giải trí không cần bảo mật hoặc prototype không cần kiểm tra dữ liệu. Một ứng dụng giải trí có thanh toán vẫn cần kiểm thử các rủi ro giao dịch; một công cụ nội bộ xử lý dữ liệu nhạy cảm vẫn cần bảo vệ truy cập.

### 2.1. “Phụ thuộc bối cảnh” không có nghĩa kiểm thử tùy hứng

Linh hoạt không đồng nghĩa bỏ tiêu chuẩn hay bỏ bằng chứng. Cách tiếp cận đúng là:

- Hiểu **các yêu cầu và hệ quả nếu không đạt**.
- Đặt **mục tiêu kiểm thử đo được hoặc có thể quan sát**.
- Chọn kỹ thuật có khả năng bộc lộ các sai lệch quan trọng.
- Ghi lại giả định, phạm vi, dữ liệu, môi trường và kết quả.
- Điều chỉnh kế hoạch khi rủi ro, sản phẩm hoặc thông tin thay đổi.

Một yêu cầu pháp lý hoặc hợp đồng bắt buộc vẫn phải được thực hiện, dù nhóm tự đánh giá rủi ro là thấp. Kế hoạch theo bối cảnh là để **phân bổ công sức hợp lý**, không phải lý do bỏ qua nghĩa vụ kiểm tra.

### 2.2. Hai cực đoan nên tránh

**Áp dụng công thức giống nhau cho mọi dự án:** “Mỗi tính năng luôn phải có 50 test case”, “tự động hóa 100%”, “chỉ cần UI test”, “chỉ kiểm thử trước khi release” đều bỏ qua khác biệt về rủi ro và khả năng quan sát lỗi.

**Quyết định chỉ dựa vào cảm giác:** “Tính năng này nhỏ nên chắc ổn” hoặc “đã test nhiều rồi” không nêu được đối tượng, điều kiện, bằng chứng, phần chưa kiểm tra hay hậu quả khi sai. Hãy chuyển nhận định thành các giả định và tiêu chí có thể thẩm tra.

## 3. Bối cảnh kiểm thử gồm những yếu tố nào?

Để thiết kế kiểm thử, người kiểm thử cần hỏi về **người dùng, hệ thống, cách vận hành và điều sẽ mất nếu có lỗi**.

| Nhóm bối cảnh | Câu hỏi cần làm rõ | Ảnh hưởng đến kế hoạch kiểm thử |
|---|---|---|
| **Người dùng và mục đích** | Ai dùng? Họ muốn hoàn thành tác vụ gì? Có yêu cầu về khả năng tiếp cận không? | Chọn hành trình trọng tâm, kiểm thử chấp nhận, usability và hỗ trợ đa thiết bị |
| **Chức năng/nghiệp vụ** | Quy tắc nào ảnh hưởng đến tiền, quyền, dữ liệu hoặc trạng thái? | Chọn test oracle, giá trị biên, bảng quyết định, kiểm thử chuyển trạng thái |
| **Mức hậu quả** | Sai lệch gây bất tiện, mất tiền, mất dữ liệu, gián đoạn hay nguy hiểm? | Ưu tiên kiểm tra, độ sâu, cổng chặn phát hành và bằng chứng |
| **Kiến trúc và tích hợp** | Có bao nhiêu dịch vụ, hàng đợi, cơ sở dữ liệu, đối tác? | Cân bằng component/integration/system test; kiểm tra retry, timeout, đồng thời |
| **Đặc tính phi chức năng** | Tải, độ trễ, bảo mật, độ tin cậy và khả dụng được yêu cầu ra sao? | Thiết kế tải đo, threat scenarios, khả năng phục hồi và kiểm thử tiếp cận |
| **Môi trường sử dụng** | Thiết bị, trình duyệt, mạng, múi giờ, cấu hình và khu vực nào? | Ma trận môi trường, dữ liệu đại diện, giả lập lỗi mạng, kiểm tra timezone |
| **Vòng đời và thay đổi** | Bản mẫu, phát triển mới, hệ thống lâu năm hay bản vá khẩn cấp? | Điều chỉnh phạm vi hồi quy, kiểm tra tác động và thời điểm chạy |
| **Đội ngũ và công cụ** | Có kỹ năng, quyền truy cập, dữ liệu và hạ tầng test nào? | Lựa chọn tự động/thủ công, thiết kế test dễ lặp lại, giảm test không ổn định |
| **Ràng buộc phát hành** | Deadline, tiêu chí tuân thủ, mức downtime và quy trình phê duyệt nào? | Đặt exit criteria, báo cáo thiếu hụt và phương án giảm rủi ro |

### 3.1. Mục đích sử dụng là điểm xuất phát

Một thao tác có thể “đúng theo đặc tả” nhưng chưa đáp ứng tác vụ của người dùng. Ví dụ phần mềm bán vé tàu hiển thị giờ khởi hành đúng theo UTC, nhưng khách hàng địa phương không nhận ra giờ trên vé và lỡ chuyến.

- **Verification:** giờ do hệ thống tính và truyền có đúng quy tắc đã định không?
- **Validation:** cách biểu diễn đó có giúp khách xác định đúng thời điểm cần có mặt tại ga không?
- **Input validation:** giá trị ngày giờ được gửi vào có hợp lệ về định dạng, giới hạn và múi giờ không?

Ba câu hỏi liên quan nhưng không thay thế cho nhau. Thiết kế kiểm thử theo bối cảnh phải biết **cần chứng minh điều gì** ở từng góc nhìn.

### 3.2. Ai có quyền xác định điều mong đợi?

Test oracle có thể lấy từ **yêu cầu đã duyệt, tiêu chí chấp nhận, hợp đồng API, quy định nghiệp vụ, chính sách vận hành hoặc nguồn tính toán độc lập**. Khi muốn xác nhận tính phù hợp với nhu cầu, cần thêm **người dùng đại diện, chuyên gia miền và bằng chứng sử dụng thực tế**.

Nếu một quy tắc thiếu hoặc mâu thuẫn, đừng tự suy đoán để cho test pass/fail. Ghi nhận điểm chưa rõ, xác định người quyết định, chốt phiên bản yêu cầu và cập nhật ca thử.

## 4. Xác định mục tiêu kiểm thử trước khi chọn kỹ thuật

Thay vì bắt đầu bằng câu “dùng Selenium hay unit test?”, hãy bắt đầu bằng **quyết định mà kết quả kiểm thử phải hỗ trợ**.

Ví dụ:

| Mục tiêu | Câu hỏi kiểm thử | Đầu ra cần có |
|---|---|---|
| Giảm nguy cơ trừ tiền trùng | Retry/timeout có tạo hai giao dịch cho cùng đơn không? | Kết quả test và bằng chứng trạng thái giao dịch sau retry |
| Xác minh giá vé | Phí, khuyến mãi và tổng thanh toán có đúng không? | Bộ ca biên, oracle tính độc lập và kết quả đối soát |
| Xác nhận trải nghiệm đặt vé | Người dùng mới có tìm, chọn, thanh toán, xem vé thành công không? | Quan sát tác vụ và vấn đề về khả dụng |
| Đánh giá đáp ứng tải | Khi tải đạt mức dự kiến, p95 latency và tỷ lệ lỗi có ở ngưỡng chấp nhận không? | Phương pháp đo, cấu hình và báo cáo hiệu năng |
| Ra quyết định phát hành | Những rủi ro quan trọng nào đã kiểm tra và còn tồn tại? | Ma trận truy vết, defect mở và rủi ro dư |

Một **mục tiêu kiểm thử** tốt nêu **đối tượng, rủi ro hoặc yêu cầu, điều kiện đánh giá và loại bằng chứng**. Mục tiêu “test hết hệ thống” quá rộng; mục tiêu “xác minh một ghế không thể được thanh toán thành công cho hai khách dưới tải đồng thời” cụ thể hơn và hướng đến kỹ thuật phù hợp.

## 5. Quy trình tám bước thiết kế kiểm thử theo bối cảnh

### Bước 1 – Tìm hiểu người dùng, nhiệm vụ và ranh giới hệ thống

Vẽ các hành trình chính (user journeys) và nhận diện những người dùng có hành vi khác nhau: khách mới, khách quay lại, nhân viên hỗ trợ, người dùng mạng yếu hoặc người dùng công nghệ hỗ trợ.

Ví dụ với bán vé: tìm chuyến → chọn chỗ → giữ chỗ → thanh toán → nhận vé → đổi/hủy. Mỗi bước có dữ liệu, trạng thái và tác động riêng. Ghi rõ hệ thống nào sở hữu từng bước, phụ thuộc dịch vụ nào.

### Bước 2 – Làm rõ yêu cầu và tiêu chí chấp nhận

Đối với mỗi quy tắc, hỏi:

- Đầu vào và tiền điều kiện là gì?
- Trạng thái/đầu ra mong đợi là gì?
- Biên thời gian, giá trị, quyền và phạm vi áp dụng ở đâu?
- Yêu cầu nào là bắt buộc theo pháp lý hoặc hợp đồng?
- Có bối cảnh dùng thật nào chưa được yêu cầu mô tả đầy đủ?

Sử dụng **review yêu cầu hoặc kiểm thử tĩnh** để phát hiện điểm mơ hồ trước khi lập trình và trước khi viết hàng loạt test.

### Bước 3 – Nhận diện và ưu tiên rủi ro

Liệt kê sự kiện có thể gây hại, người chịu ảnh hưởng, mức tác động, khả năng phát sinh và khả năng phát hiện. Nhóm có thể dùng thang điểm tương đối để thảo luận. Không nhầm điểm ưu tiên với xác suất định lượng có chứng cứ.

Rủi ro càng cao thường cần **kiểm tra sớm hơn, nhiều lớp bằng chứng hơn hoặc cơ chế giảm thiểu khác**. Một yêu cầu bị kiểm soát theo quy định vẫn phải được kiểm tra dù điểm rủi ro của nhóm thấp.

### Bước 4 – Chuyển rủi ro/yêu cầu thành test condition

**Test condition** là điều kiện hay thuộc tính có thể kiểm tra, ví dụ: “giữ chỗ hết hạn tại đúng mốc 10 phút”, “không bán trùng một ghế”, “không lộ thông tin vé của người khác”.

Từ đó viết test case gồm **ID, tiền điều kiện, dữ liệu, thao tác, expected, môi trường, mức ưu tiên và kết quả thực tế khi chạy**.

### Bước 5 – Chọn kỹ thuật và cấp độ kiểm thử

Kết hợp **phân lớp tương đương**, **giá trị biên**, **bảng quyết định**, **chuyển trạng thái**, **dựa trên kinh nghiệm/khám phá** và các phương pháp chuyên biệt như kiểm thử đồng thời, bảo mật, hiệu năng. Chọn cấp độ phù hợp để quan sát đúng loại lỗi: component, integration, system hoặc acceptance.

### Bước 6 – Chuẩn bị dữ liệu và môi trường đại diện

Kiểm tra phiên bản build, cấu hình, seed dữ liệu, tài khoản/quyền, nguồn thời gian, trạng thái dịch vụ phụ thuộc và công cụ đo. Với lỗi đồng thời cần môi trường cho phép gửi yêu cầu cùng thời điểm; với lỗi timezone cần đồng hồ/timestamp kiểm soát được; với hiệu năng cần tải và hạ tầng đủ đại diện.

### Bước 7 – Quyết định tự động hay thủ công

Tự động hóa các phép kiểm tra **lặp lại, có oracle rõ, ổn định, ảnh hưởng lớn khi hồi quy**. Dùng kiểm thử thủ công/khám phá khi cần **quan sát, đặt giả thuyết mới, đánh giá trải nghiệm hoặc hành vi khó biểu diễn thành assertion**. Cả hai có thể phối hợp.

### Bước 8 – Thực thi, ghi bằng chứng và điều chỉnh chiến lược

Ghi kết quả pass/fail/blocked/not run, defect, yêu cầu được bao phủ và rủi ro còn lại. Khi có defect mới, thay đổi đặc tả hoặc phát hiện người dùng mục tiêu khác dự kiến, **cập nhật kế hoạch** thay vì cố hoàn thành một bộ test đã không còn phù hợp.

## 6. Tình huống xuyên suốt: thiết kế kiểm thử cho nền tảng đặt vé tàu

Giả sử sản phẩm mới cho khách chọn ghế, giữ ghế, trả tiền và nhận vé điện tử. Dự án có **ứng dụng web/mobile**, **dịch vụ inventory ghế**, **dịch vụ thanh toán** và **dịch vụ gửi vé**. Các thông số bên dưới là **giả định của bài học**, nhằm tạo test oracle cụ thể; dự án thật cần xác nhận chúng với các bên có thẩm quyền.

### 6.1. Đặc tả minh họa

| ID | Yêu cầu giả định | Ý nghĩa đối với người dùng và rủi ro |
|---|---|---|
| **R-01** | Sau khi giữ thành công, ghế thuộc một booking trong đúng **10 phút**; khi thời gian hiện tại lớn hơn hoặc bằng hạn giữ, booking chưa thanh toán không còn quyền xác nhận ghế | Khách có thời gian thanh toán; tránh giữ ghế vô hạn |
| **R-02** | Cùng một ghế và chuyến tàu không thể được xác nhận bán thành công cho hơn một booking | Tránh bán trùng chỗ và tranh chấp |
| **R-03** | Retry cùng thao tác thanh toán với cùng khóa idempotency không tạo thêm lần thu tiền hoặc thêm một vé; quy tắc trả kết quả tuân thủ contract | Khách mạng yếu không bị trừ tiền hai lần |
| **R-04** | Giá vé 450.000đ; phí dịch vụ 20.000đ; mã SAVE10 hợp lệ giảm 10% trên **giá vé**, tối đa 30.000đ; tổng tiền bằng giá vé − giảm + phí | Đảm bảo giá hiển thị, thu và lưu khớp nhau |
| **R-05** | Người dùng chỉ được xem thông tin vé thuộc tài khoản mình, trừ vai trò có quyền được định nghĩa rõ | Bảo vệ dữ liệu hành khách |
| **R-06** | Khi 100 yêu cầu tìm chuyến/giây trong 10 phút trên môi trường hiệu năng đã chốt, **p95 độ trễ trả kết quả ≤ 2 giây**, tỷ lệ lỗi trong ngưỡng đã duyệt | Người dùng nhận kết quả tìm chuyến đủ nhanh |
| **R-07** | Thời điểm khởi hành phải có múi giờ xác định và hiển thị đúng giờ địa phương đã được chốt với người dùng | Giảm nguy cơ lỡ chuyến |
| **PV-01** | Khách mới, kể cả người dùng điện thoại và mạng yếu trong phạm vi mục tiêu, có thể hoàn tất mua vé, hiểu số tiền, chỗ và giờ khởi hành | Nhu cầu sử dụng thực tế: mục tiêu validation |

R-01 đến R-07 là các yêu cầu cho **verification**. PV-01 là mục tiêu **validation sản phẩm**, cần quan sát người dùng và kết quả tác vụ. Dữ liệu ở đây chỉ minh họa; không suy ra đó là chuẩn kinh doanh cho mọi hãng tàu.

### 6.2. Sơ đồ trạng thái giữ ghế

~~~mermaid
stateDiagram-v2
    [*] --> Available
    Available --> Held: Giữ thành công
    Held --> Confirmed: Thanh toán hợp lệ trước hạn
    Held --> Expired: Đến hạn nhưng chưa xác nhận
    Held --> Released: Khách chủ động hủy giữ
    Expired --> Available: Hoàn trả inventory
    Released --> Available: Hoàn trả inventory
    Confirmed --> [*]
~~~

Để test được, cần làm rõ **thời điểm hệ thống coi thanh toán thành công**, cách phối hợp với đối tác thanh toán và xử lý callback đến sau hạn giữ. Sơ đồ là mô hình đơn giản; hệ thống thật có thể cần trạng thái **PaymentPending**, **RefundPending** và cơ chế bù trừ giao dịch. Khi mô hình chưa đủ để xác định kết quả, phải làm rõ trước khi chốt expected.

### 6.3. Phân tích rủi ro minh họa

Dùng thang **tác động I** và **khả năng phát sinh L** từ 1 (thấp) đến 5 (cao). **Điểm = I × L** chỉ dùng để thảo luận và xếp ưu tiên tương đối, **không phải xác suất hay dự đoán chính xác**.

| Rủi ro | I | L | Điểm | Hướng kiểm thử ưu tiên |
|---|---:|---:|---:|---|
| Bán trùng ghế khi hai khách đặt đồng thời | 5 | 4 | **20** | Kiểm thử tích hợp và đồng thời, kiểm tra ràng buộc dữ liệu |
| Giữ chỗ không hết hạn hoặc hết hạn sai thời điểm | 4 | 4 | **16** | Giá trị biên thời gian, kiểm thử chuyển trạng thái |
| Thu tiền trùng sau timeout/retry | 5 | 3 | **15** | Idempotency, mô phỏng lỗi mạng, kiểm tra số giao dịch thực tế |
| Lộ thông tin vé do thiếu kiểm tra quyền | 5 | 3 | **15** | Authorization test, negative test và kiểm tra contract |
| Tính sai tổng tiền có khuyến mãi | 5 | 3 | **15** | Unit/integration, phân lớp, giá trị biên, đối soát |
| Tìm chuyến chậm ở giờ cao điểm | 3 | 3 | **9** | Kiểm thử hiệu năng theo tải và môi trường đã định |
| Một nhãn trang trí lệch vị trí | 2 | 2 | **4** | Kiểm tra hình ảnh/khả dụng trong phạm vi phù hợp |

Đây là bảng giả định phục vụ học tập. Với dữ liệu sự cố, tần suất thực tế, hợp đồng hoặc quy định khác, thứ tự ưu tiên có thể thay đổi. Rủi ro bảo mật và mất tiền luôn cần xem xét mức hậu quả, kể cả khi khó kích hoạt.

## 7. Từ rủi ro đến test condition và test case

### 7.1. Trường hợp biên: giữ ghế đúng 10 phút

Để kiểm thử R-01, cần xác định đồng hồ dùng chuẩn **UTC**, thời điểm bắt đầu giữ ghế và hành vi tại **đúng hạn hết hiệu lực**. Ví dụ:

- Ghế được giữ thành công lúc **2027-06-01T10:00:00Z**.
- Hạn giữ là **2027-06-01T10:10:00Z**.
- Hệ thống cho xác nhận khi thời gian hiện tại **nhỏ hơn** hạn giữ; tại đúng thời điểm bằng hạn giữ thì không cho xác nhận.

| Test ID | Thời điểm thử xác nhận | Expected result | Mục đích |
|---|---|---|---|
| **TC-01** | 10:09:59Z | Cho phép tiến hành xác nhận nếu còn mọi điều kiện khác | Trước biên |
| **TC-02** | **10:10:00Z** | Không cho xác nhận giữ chỗ đã hết hạn | Đúng biên |
| **TC-03** | 10:10:01Z | Không cho xác nhận | Sau biên |
| **TC-04** | Khách hủy giữ trước 10:10:00Z | Ghế được trả về trạng thái khả dụng theo đặc tả | Chuyển trạng thái |
| **TC-05** | Không có yêu cầu thanh toán; chờ đến hạn | Ghế được mở lại theo quy tắc vận hành đã thống nhất | Đảm bảo không giữ vô hạn |

Những ca này cần **điều khiển được đồng hồ hoặc mô phỏng thời gian** để tránh test không ổn định. Nếu giao thức thanh toán bất đồng bộ, TC-01 không đủ xác định kết quả cuối cùng; phải bổ sung điều kiện hoàn tất thanh toán/callback và chính sách xử lý khi hết hạn trong lúc chờ.

### 7.2. Ví dụ mã unit test cho quy tắc thời gian và giá

~~~python
from datetime import datetime, timedelta, timezone


def con_hieu_luc(now: datetime, held_at: datetime) -> bool:
    """Chỉ nhận timestamp có múi giờ; hết hạn tại đúng mốc 10 phút."""
    if now.tzinfo is None or held_at.tzinfo is None:
        raise ValueError("Cần timestamp có múi giờ")
    if now.utcoffset() is None or held_at.utcoffset() is None:
        raise ValueError("Múi giờ phải có offset xác định")
    return now < held_at + timedelta(minutes=10)


def tong_tien(gia_ve: int, phi_dich_vu: int, ma_hop_le: bool) -> int:
    """Các giá trị tiền là đồng nguyên không âm theo tiền điều kiện."""
    giam = min(gia_ve * 10 // 100, 30_000) if ma_hop_le else 0
    return gia_ve - giam + phi_dich_vu


HELD_AT = datetime(2027, 6, 1, 10, 0, 0, tzinfo=timezone.utc)


def test_giu_ghe_truoc_han():
    assert con_hieu_luc(HELD_AT + timedelta(minutes=9, seconds=59),
                        HELD_AT)


def test_giu_ghe_tai_dung_han():
    assert not con_hieu_luc(HELD_AT + timedelta(minutes=10), HELD_AT)


def test_giu_ghe_sau_han():
    assert not con_hieu_luc(HELD_AT + timedelta(minutes=10, seconds=1),
                           HELD_AT)


def test_gia_ve_ma_hop_le():
    assert tong_tien(450_000, 20_000, True) == 440_000


def test_gia_ve_khong_ma():
    assert tong_tien(450_000, 20_000, False) == 470_000
~~~

Giải thích kết quả tiền: giảm 10% trên 450.000đ là 45.000đ nhưng trần giảm chỉ 30.000đ, nên **450.000 − 30.000 + 20.000 = 440.000đ**.

Mã trên chỉ minh họa **logic thuần** theo đặc tả. Nó **không kiểm thử** cơ sở dữ liệu, khả năng giữ ghế của hai khách, quyền truy cập, việc xác thực mã khuyến mãi, callback thanh toán hoặc hành vi khi timeout. Các vấn đề đó phải kiểm tra ở cấp độ phù hợp.

### 7.3. Kiểm thử đồng thời: chống bán trùng ghế

Test R-02 cần bối cảnh có **ít nhất hai tài khoản độc lập**, cùng chọn một ghế trên một chuyến, và gửi yêu cầu gần như đồng thời. Chỉ unit test hàm kiểm tra “ghế còn trống” là chưa đủ vì hai yêu cầu có thể cùng đọc thấy trạng thái trống trước khi một yêu cầu ghi kết quả.

Một ca kiểm thử tích hợp có thể mô tả:

~~~gherkin
Feature: Không bán trùng một ghế

  Scenario: Hai khách xác nhận cùng một ghế gần như đồng thời
    Given ghế A12 của chuyến T100 chưa được xác nhận bán
    And hai khách có phiên truy cập hợp lệ
    When hai khách gửi thao tác xác nhận chỗ đồng thời
    Then tối đa một booking được ghi nhận thành công cho ghế A12
    And không có hai vé có hiệu lực cho cùng ghế và chuyến
    And yêu cầu còn lại nhận phản hồi theo contract đã thống nhất
~~~

Điều cần kiểm tra không chỉ là HTTP status mà còn là **trạng thái bền vững trong hệ thống**: số booking được xác nhận, số vé phát hành và các giao dịch liên quan. Có thể phải tạo tải đồng thời có kiểm soát, đồng bộ thời điểm bắt đầu và chạy nhiều lần để tăng khả năng quan sát race condition. **Không tìm thấy lỗi trong vài lần chạy không chứng minh hệ thống không có race condition.**

### 7.4. Kiểm thử retry: tránh thu tiền hai lần

Một test cho R-03 có thể theo chuỗi:

1. Tạo booking hợp lệ và khóa idempotency **K-123**.
2. Gửi lệnh thanh toán cho booking, mô phỏng phản hồi bị mất hoặc client timeout.
3. Gửi lại **cùng yêu cầu nghiệp vụ và khóa K-123**.
4. Xác minh trạng thái đơn, số giao dịch thu tiền thành công và số vé phát hành đều đúng contract; **không thu tiền hoặc tạo vé hai lần**.
5. Thử lại với khóa khác theo chính sách để bảo đảm hệ thống không nhầm mọi request là một giao dịch.

Để có bằng chứng mạnh, cần quan sát cả dịch vụ thanh toán (hoặc môi trường giả lập có kiểm soát với dữ liệu giao dịch rõ ràng) và trạng thái nghiệp vụ sau xử lý. Test có thể thất bại nếu thiết kế trả response hợp lệ nhưng ghi trùng giao dịch trong database.

### 7.5. Kiểm thử bảo mật, giờ và hiệu năng theo bối cảnh

| Test condition | Phương pháp | Điều kiện đặc thù |
|---|---|---|
| Người B không được xem vé của A | API authorization test với hai tài khoản | Không dùng hai token có cùng vai trò/quyền được phép; xác minh không trả dữ liệu riêng tư |
| Giờ khởi hành hiển thị đúng | Kiểm thử timestamp và UI | Thống nhất múi giờ hiển thị, thử người dùng ở các khu vực khác nhau |
| P95 độ trễ ≤ 2 giây | Kiểm thử tải | 100 request tìm chuyến/giây, 10 phút, môi trường đo và dataset được ghi; chỉ kết luận khi có đủ mẫu và dữ liệu về lỗi |
| Khách mạng yếu hoàn tất mua vé | Thử nghiệm trải nghiệm và kiểm thử chịu lỗi mạng | Đặt giới hạn tốc độ, mất mạng/chập chờn, retry, xác minh người dùng hiểu trạng thái thanh toán |

Với một khối lượng tải cụ thể, nên báo cáo **thông lượng thực tế, phân phối độ trễ, tỷ lệ lỗi, tài nguyên máy, môi trường, nguồn dữ liệu và phương pháp sinh tải**. Đo p95 trong staging nhỏ không tự chứng minh khả năng đáp ứng mọi đỉnh tải tại production.

## 8. Chọn kỹ thuật kiểm thử theo câu hỏi cần trả lời

| Kỹ thuật | Khi nên dùng | Ví dụ trong hệ thống đặt vé | Giới hạn |
|---|---|---|---|
| **Phân lớp tương đương** | Đầu vào chia được thành nhóm có hành vi tương tự | Mã khuyến mãi hợp lệ/không hợp lệ, ghế còn/chưa còn | Dễ bỏ sót các giá trị sát ranh giới |
| **Giá trị biên** | Quy tắc có ngưỡng thời gian, tiền, độ dài, số lượng | 9:59, 10:00, 10:01 tại hạn giữ chỗ | Chỉ kiểm tra biên chưa bao phủ đủ tương tác |
| **Bảng quyết định** | Nhiều điều kiện kết hợp quyết định kết quả | Mã hợp lệ × ghế còn × trạng thái thanh toán | Số tổ hợp có thể lớn; cần chọn theo rủi ro |
| **Chuyển trạng thái** | Hành vi phụ thuộc lịch sử/trạng thái | Available → Held → Confirmed/Expired/Released | Cần mô hình trạng thái đúng và đủ |
| **Kiểm thử tĩnh/review** | Muốn phát hiện sớm sai yêu cầu/thiết kế/mã | Review idempotency, giao dịch nguyên tử, điều kiện hết hạn | Không chứng minh toàn bộ hành vi lúc chạy |
| **Kiểm thử khám phá** | Cần tìm bất thường chưa nằm trong test case | Thử thoát giữa thanh toán, back/refresh, thay đổi thiết bị | Khó lặp lại nếu thiếu ghi chú/session charter |
| **Kiểm thử đồng thời/khả năng chịu lỗi** | Có tranh chấp, retry, timeout, hàng đợi | Hai khách tranh ghế, callback thanh toán lặp | Khó tái hiện; cần kiểm tra trạng thái cuối |
| **Kiểm thử phi chức năng** | Cần bằng chứng về hiệu năng, an toàn, khả dụng | Đo tải, phân quyền, trải nghiệm mạng yếu | Môi trường giả lập có thể không đại diện toàn bộ thực tế |

Không chọn kỹ thuật bằng cách xem nó “đang phổ biến” hay có công cụ thuận tiện. Chọn theo **cơ chế lỗi cần phát hiện** và bằng chứng cần thu.

## 9. Cấp độ kiểm thử và cách phối hợp

Không một cấp độ nào có thể thay thế tất cả cấp độ còn lại.

| Cấp độ | Đối tượng | Ví dụ mục đích | Ưu điểm | Còn thiếu |
|---|---|---|---|---|
| **Component/Unit** | Hàm, lớp, mô-đun nhỏ | Công thức giá, điều kiện hết hạn | Chạy nhanh, chẩn đoán lỗi rõ | Không quan sát đầy đủ tương tác thật |
| **Integration** | Giao tiếp và trạng thái giữa thành phần | Inventory ↔ booking ↔ payment; retry và transaction | Bộc lộ lỗi contract, đồng bộ và dữ liệu | Chưa chứng minh trải nghiệm toàn hệ thống |
| **System** | Sản phẩm hoàn chỉnh trong môi trường xác định | Chọn ghế → thanh toán → nhận vé | Kiểm tra hành trình tích hợp | Chạy chậm, chẩn đoán khó, phụ thuộc môi trường |
| **Acceptance** | Mức đáp ứng tiêu chí chấp nhận và mục đích nghiệp vụ | Nhân viên vận hành/người dùng đại diện kiểm tra luồng mua vé | Bằng chứng về mức phù hợp với việc sử dụng dự kiến | Không thay kiểm tra kỹ thuật sâu, bảo mật và tải |

Nhiều dự án dùng hình **kim tự tháp kiểm thử** để minh họa xu hướng có nhiều test nhanh, ổn định ở cấp thấp và ít hơn ở UI end-to-end. Đây là **định hướng tham khảo**, không phải tỷ lệ phần trăm bắt buộc. Với hệ thống có phụ thuộc và đồng thời phức tạp, integration test có thể chiếm công sức đáng kể; với sản phẩm có giá trị chủ yếu ở trải nghiệm người dùng, phải dành đủ nguồn lực cho usability và acceptance.

### 9.1. Kiểm thử tĩnh bổ sung kiểm thử động

Trước khi chạy code, nhóm có thể review:

- Đặc tả R-01 có nói rõ **đúng thời điểm hết hạn** xử lý thế nào chưa?
- R-03 có định nghĩa khóa idempotency, thời gian hiệu lực và kết quả của request lặp chưa?
- Thiết kế có cơ chế ràng buộc không bán trùng ghế ở tầng dữ liệu/giao dịch không?
- Có quy tắc rõ về múi giờ hiển thị cho người dùng đa khu vực không?

Những thiếu sót phát hiện sớm có thể ngăn **error** của con người trở thành **defect** trong mã hoặc cấu hình. Khi chạy phần mềm, defect có thể bộc lộ thành **failure** nếu gặp điều kiện kích hoạt. Kiểm thử tĩnh và động đều giúp nhóm hiểu rủi ro, nhưng mang loại bằng chứng khác nhau.

## 10. Chọn kiểm thử thủ công hay tự động?

Trọng tâm không phải “cái nào tốt hơn”, mà là **điều gì cần được quan sát, tần suất lặp lại, khả năng xác định expected và chi phí duy trì**.

| Đặc điểm | Thường phù hợp với tự động hóa | Thường cần con người tham gia trực tiếp |
|---|---|---|
| Kết quả mong đợi | Có assertion rõ và ổn định | Cần đánh giá cảm nhận, khả dụng, mức dễ hiểu |
| Tần suất | Chạy mỗi commit, mỗi build hoặc mỗi lần hồi quy | Khám phá tính năng mới, nghiên cứu người dùng theo phiên |
| Độ khó tái hiện | Dữ liệu, thời gian, trạng thái có thể điều khiển | Tình huống mới, bất thường chưa có mô hình |
| Chi phí | Lợi ích lớn khi chạy lặp lại, bảo trì hợp lý | Test tự động quá mong manh hoặc oracle chưa rõ |
| Ví dụ | Giá vé, hết hạn giữ chỗ, API contract, phân quyền có quy tắc | Khách mới có hiểu giờ khởi hành và lỗi thanh toán không? |

**Tự động hóa không đồng nghĩa kiểm thử đầy đủ.** Script có thể chạy xanh nhưng kiểm tra sai kết quả; test UI có thể thất bại do dữ liệu không sạch; kiểm thử exploratory có thể tìm ra loại failure chưa từng được nghĩ tới.

Gợi ý chiến lược cho ví dụ đặt vé:

- Tự động hóa unit test công thức tiền và biên thời gian.
- Tự động hóa integration test kiểm tra trạng thái ghế và idempotency bằng dữ liệu cô lập.
- Có một số luồng system/end-to-end đại diện để bắt lỗi tích hợp.
- Tổ chức phiên exploratory theo rủi ro với những tình huống như mất mạng khi trả tiền hoặc thay đổi phiên đăng nhập.
- Dùng thử tác vụ với người dùng mục tiêu nhằm xác nhận họ hiểu giá, ghế, giờ và trạng thái vé.

Thường cần sự phối hợp của developer, tester, product, operations và bảo mật; trách nhiệm chất lượng không thuộc riêng một chức danh “QA”.

## 11. Dữ liệu và môi trường: nơi bối cảnh trở thành phép thử cụ thể

### 11.1. Thiết kế bộ dữ liệu có mục đích

| Nhóm dữ liệu | Ví dụ | Điều muốn phát hiện |
|---|---|---|
| Hợp lệ điển hình | Ghế còn trống, mã hợp lệ, khách đủ quyền | Luồng mua vé chính |
| Giá trị biên | Hạn giữ trước/đúng/sau 10 phút | Sai toán tử điều kiện thời gian |
| Không hợp lệ | Ghế không tồn tại, mã hết hạn, trường sai kiểu | Kiểm tra đầu vào và phản hồi lỗi |
| Trạng thái | Ghế held/confirmed/expired, payment pending/paid/failed | Chuyển trạng thái sai |
| Đồng thời | Hai khách chọn cùng ghế trong cùng khoảng thời gian | Race condition và ràng buộc dữ liệu |
| Tích hợp lỗi | Thanh toán timeout, callback lặp, dịch vụ vé chậm | Retry, idempotency, phục hồi |
| Phân quyền | Token khách A truy cập vé khách B | Rò rỉ thông tin và thiếu kiểm tra quyền |
| Địa phương hóa | Hai múi giờ, ngày chuyển giờ nếu có áp dụng | Hiểu/hiển thị sai thời gian |

**Dữ liệu thử cần có nguồn và vòng đời:** cách tạo, trạng thái trước test, cách reset, khả năng chạy độc lập và thời hạn tồn tại. Không sao chép dữ liệu thanh toán hoặc thông tin hành khách thật vào môi trường kiểm thử nếu không có cơ chế bảo vệ và quyền phù hợp. Ưu tiên dữ liệu tổng hợp/ẩn danh đúng chính sách.

### 11.2. Môi trường nào mới đủ đại diện?

Kiểm thử component có thể dùng fake clock và stub để nhanh, dễ chẩn đoán. Nhưng test idempotency thật phải đánh giá ranh giới dịch vụ và trạng thái giao dịch; test hiệu năng cần hạ tầng, cấu hình, dữ liệu và kiểu tải tương ứng với mục tiêu đo.

Với mỗi kết quả nên ghi:

1. Phiên bản code/build, feature flags và cấu hình quan trọng.
2. Loại môi trường: local, CI, integration, staging hay production monitoring.
3. Dữ liệu thử, số lượng bản ghi, cách khởi tạo/reset.
4. Phiên bản dịch vụ phụ thuộc, stub/sandbox hay dịch vụ thật.
5. Thời gian, múi giờ, thiết bị, hệ điều hành, trình duyệt và điều kiện mạng khi liên quan.
6. Công cụ/phiên bản công cụ và cách thu log, metric, trace.

Một lỗi chỉ xuất hiện ở production có thể liên quan đến tải, quyền, thiết bị, dữ liệu hoặc cấu hình khác với staging. Không được mặc định “đã pass ở local thì phải pass ở mọi môi trường”.

### 11.3. Test oracle độc lập và lỗi của chính phép thử

Kết quả mong đợi **không nên được lấy từ chính hàm/sản phẩm đang cần kiểm thử**. Với giá vé, oracle nên là phép tính từ quy tắc đã duyệt. Với thời điểm hết hạn, oracle là quan hệ thời gian xác định. Với quyền truy cập, oracle là ma trận role/permission được duyệt.

Khi test tự động báo **failed**, hãy phân biệt:

- **Failure của sản phẩm:** actual không đáp ứng yêu cầu trong điều kiện thử.
- **Defect trong test artifact:** expected sai, dữ liệu sai, script sai hoặc assertion không phù hợp.
- **Sự cố môi trường:** phụ thuộc không sẵn sàng, tài khoản hết quyền hoặc dữ liệu dùng chung bị thay đổi ngoài ý muốn.

Điều tra trước khi gán nguyên nhân; ghi **expected, actual, môi trường và bằng chứng** để tái hiện.

## 12. Ma trận truy vết và đánh giá mức bao phủ theo rủi ro

Một nhóm có thể ghi mẫu đơn giản:

| Requirement/Risk | Hoạt động xác minh hoặc xác nhận | Cấp độ/phương pháp | Trạng thái ví dụ |
|---|---|---|---|
| R-01: giữ ghế 10 phút | TC-01…TC-05 và review quy tắc thời gian | Unit, integration, state transition | Chưa thực thi |
| R-02: không bán trùng | TC-06: hai khách tranh cùng ghế, kiểm tra trạng thái cuối | Integration/concurrency | Chưa thực thi |
| R-03: không thu trùng khi retry | TC-07: timeout rồi gửi lại cùng khóa | Integration/system | Chưa thực thi |
| R-04: tính đúng tiền | Unit test oracle giá, test API báo giá | Component/integration | Chưa thực thi |
| R-05: không lộ vé khách khác | Authorization test với hai tài khoản | API/security | Chưa thực thi |
| R-06: hiệu năng tìm chuyến | Tải 100 request/giây trong 10 phút, đo p95 | Performance | Chưa thực thi |
| R-07: giờ khởi hành | Kiểm tra timestamp, UI, thông báo ở các múi giờ | Integration/system | Chưa thực thi |
| PV-01: khách hoàn tất mua vé | Quan sát tác vụ với người dùng đại diện, mạng yếu | Validation/usability | Chưa thực hiện |

**Trạng thái trên là kế hoạch minh họa**, không phải kết quả thử nghiệm có thật. Để báo cáo thực tế, bổ sung ID test run, build, ngày chạy, expected, actual, defect và người đánh giá.

### 12.1. Vì sao không thể dùng một chỉ số duy nhất?

| Chỉ số | Cho biết điều gì | Không cho biết điều gì |
|---|---|---|
| **Số lượng test case** | Quy mô bộ kiểm tra | Chưa nói rủi ro quan trọng có được kiểm tra đúng không |
| **Tỷ lệ test pass** | Phần ca đã chạy và đạt trong tập test xác định | Không chứng minh defect vắng mặt ở phần chưa thử |
| **Code coverage** | Phần mã được thực thi theo cách công cụ đo | Không chứng minh assertion đúng hoặc tình huống thực tế đủ |
| **Requirement coverage** | Mức liên kết yêu cầu với test/review | Không tự chứng minh mọi nhánh/rủi ro của yêu cầu đã được thẩm tra |
| **Risk coverage** | Những rủi ro ưu tiên cao đã có phép kiểm tra/bằng chứng nào | Còn phụ thuộc độ tin cậy của dữ liệu, môi trường và oracle |
| **Defect leakage** | Vấn đề được phát hiện muộn hoặc sau phát hành theo định nghĩa nhóm | Bị ảnh hưởng bởi cách ghi nhận và mức sử dụng thực tế |

Ví dụ, **200 test pass** nhưng chưa kiểm tra thanh toán retry và đặt ghế đồng thời là bằng chứng yếu cho hệ thống đặt vé có rủi ro giao dịch cao. Ngược lại, một test đơn giản về vị trí nhãn chưa hoàn thành có thể không có cùng tác động với việc thu tiền trùng. Cần báo cáo cả **mức quan trọng của phần chưa thử**.

### 12.2. Cổng quyết định phát hành

Một bộ tiêu chí phát hành có thể gồm:

- Các yêu cầu liên quan tiền, ghế, quyền truy cập đã được kiểm tra bằng bằng chứng đủ phù hợp.
- Các ca ưu tiên cao không còn failed/blocked mà chưa có phương án xử lý hoặc chấp nhận rủi ro bởi người có thẩm quyền.
- Các kết quả test/review gắn với build và môi trường dùng để quyết định.
- Có kế hoạch giám sát, khôi phục và xử lý sự cố khi phát hành.
- Những giới hạn chưa kiểm thử được ghi rõ cùng hậu quả, người chịu trách nhiệm và quyết định.

Đây là **ví dụ về tiêu chí**, cần được thống nhất theo thực tế dự án và các nghĩa vụ áp dụng. “Không còn bug” là câu quá tuyệt đối; kiểm thử giúp giảm bất định và cung cấp thông tin để ra quyết định, không chứng minh mọi trường hợp đều không có lỗi.

## 13. Thay đổi bối cảnh thì kế hoạch phải thay đổi

Xem ba tình huống với **cùng hệ thống đặt vé**:

### 13.1. Bản mẫu thử ý tưởng với 15 khách hàng

Mục tiêu chính là kiểm chứng khách có hiểu cách tìm chuyến, chọn ghế và nhận thông tin vé không. Ưu tiên prototype, usability session, exploratory theo hành trình và test kỹ thuật cần thiết để tránh rủi ro dữ liệu. Nếu prototype kết nối thanh toán thật, các kiểm soát giao dịch quan trọng vẫn bắt buộc dù quy mô thử nhỏ.

### 13.2. Đợt mở bán dịp cao điểm

Tải tăng và nhiều khách tranh cùng ghế. Tăng kiểm thử đồng thời, hiệu năng, khả năng phục hồi khi timeout, hàng đợi, giới hạn tải và theo dõi giao dịch; dữ liệu cần giống quy mô cao điểm. Bộ test chính xác giá vé vẫn cần chạy, nhưng chỉ nó không đủ để quyết định phát hành.

### 13.3. Bản vá gấp lỗi hiển thị giờ

Tập trung vào tác động thay đổi: chuyển đổi múi giờ ở API/UI, thông báo, vé đã phát hành, các vùng khác sử dụng chung hàm thời gian và hồi quy quan trọng. Không nhất thiết chạy mọi test khám phá dài nếu bằng chứng và tiêu chí phát hành cho phép chọn lọc, nhưng không bỏ qua rủi ro khách lỡ chuyến hoặc các yêu cầu bắt buộc.

Những điều kiện **bất biến về an toàn, quyền, tiền và quy định** vẫn giữ hiệu lực khi đổi chiến lược. Thiết kế theo bối cảnh giúp chọn độ sâu và thứ tự kiểm tra theo rủi ro mới, không tự xóa bỏ yêu cầu.

## 14. Những sai lầm khi áp dụng nguyên tắc

| Nhận định sai | Vấn đề | Cách sửa |
|---|---|---|
| “Dự án nào cũng cần đúng 70% unit test, 20% integration, 10% UI test” | Tỷ lệ cố định bỏ qua kiến trúc và rủi ro | Chọn các tầng bằng chứng theo điểm lỗi và chi phí chẩn đoán |
| “MVP thì không cần bảo mật hoặc kiểm tra tiền” | Quy mô nhỏ không làm hậu quả của lỗi bằng không | Xác định dữ liệu và luồng rủi ro cao, áp dụng kiểm soát bắt buộc |
| “Có yêu cầu là chỉ cần test đúng yêu cầu, không cần hiểu người dùng” | Có thể làm đúng đặc tả nhưng sai nhu cầu | Kết hợp verification với validation tác vụ thật |
| “Chạy thật nhiều test là bao phủ tốt” | Có thể lặp lại dữ liệu ít giá trị | Bám rủi ro, trạng thái, biên và khả năng quan sát failure |
| “Automation tốt hơn mọi thứ” | Oracle sai và test mong manh vẫn có thể xanh/đỏ giả | Chọn tự động cho kiểm tra lặp lại; exploratory cho vấn đề chưa biết |
| “Staging pass nghĩa là production chắc chắn ổn” | Dữ liệu/tải/cấu hình có thể khác | Ghi giới hạn môi trường, theo dõi sau phát hành |
| “Lỗi rất khó tái hiện nên tác động thấp” | Một lỗi hiếm có thể làm mất tiền hoặc lộ dữ liệu | Xem xét tác động, điều kiện kích hoạt và khả năng kiểm soát |
| “Theo bối cảnh tức là thích test gì cũng được” | Thiếu truy vết và bằng chứng quyết định | Ghi mục tiêu, giả định, ưu tiên, kết quả và giới hạn |

## 15. Bài tập thực hành

### Bài 1 – So sánh hai bối cảnh

Một nhóm phát triển (A) nút lưu bộ lọc tìm kiếm cho cá nhân và (B) nút xác nhận chuyển khoản. Cả hai nút đều có thể bị bấm hai lần trong 1 giây.

**Yêu cầu:** Với mỗi sản phẩm, nêu một rủi ro cao, một kỹ thuật phù hợp và một bằng chứng cần giữ.

**Gợi ý:** Ở (A), kiểm tra lưu đúng cấu hình, không tạo bản sao ngoài ý muốn và UI phản hồi rõ; có thể dùng unit/UI test và exploratory. Ở (B), rủi ro chuyển tiền lặp cần kiểm tra idempotency, trạng thái giao dịch và đối soát qua integration/system test với retry/đồng thời. Hai bối cảnh có thao tác giống nhau nhưng rủi ro khác nhau.

### Bài 2 – Tìm biên của yêu cầu giữ chỗ

Một ghế được giữ lúc **10:00:00Z** và hết hiệu lực sau đúng 10 phút. Đặc tả nói tại thời điểm **bằng hạn giữ** thì không thể xác nhận.

**Hãy xác định expected** cho các thao tác xác nhận lúc 10:09:59Z, 10:10:00Z và 10:10:01Z.

**Đáp án:** Trước hạn là hợp lệ nếu các điều kiện khác đúng; tại và sau hạn đều không được xác nhận. Trong kiểm thử động, phải kiểm soát được đồng hồ để kết quả không phụ thuộc tốc độ thực thi.

### Bài 3 – Từ rủi ro đến test

Giả sử khách hàng đôi khi bị mất mạng ngay sau khi bấm “Thanh toán”. Hãy viết test case cho thao tác retry.

**Gợi ý lời giải:**

| Thành phần | Mô tả |
|---|---|
| Mục tiêu | Một booking không bị thu tiền và phát vé trùng khi client retry |
| Tiền điều kiện | Booking hợp lệ; có khóa idempotency K; dịch vụ thanh toán có dữ liệu giao dịch kiểm chứng được |
| Thao tác | Gửi thanh toán với K, mô phỏng mất phản hồi, gửi lại cùng yêu cầu với K |
| Expected | Tối đa một lần thu tiền có hiệu lực và một vé theo contract; request lặp nhận kết quả hợp lệ theo quy tắc |
| Bằng chứng | Request/response, transaction ID đã ẩn thông tin nhạy cảm, trạng thái đơn và số vé |
| Loại/cấp độ | Integration/system, fault-injection và kiểm thử tính lặp |

### Bài 4 – Phân biệt verification và validation

Đặc tả quy định vé hiển thị ngày giờ theo UTC và phần mềm hiển thị chính xác. Tuy vậy, nhiều khách ở Việt Nam hiểu nhầm giờ tàu chạy và đến ga quá muộn.

**Câu hỏi:** Kết quả verification và validation có thể khác nhau như thế nào?

**Gợi ý:** Verification về chuyển đổi/hiển thị theo đặc tả có thể đạt, trong khi validation về người dùng hiểu và sử dụng thông tin đúng chưa đạt. Cần đánh giá người dùng thật và điều chỉnh yêu cầu, biểu diễn múi giờ hoặc thông báo để đáp ứng mục đích sử dụng.

### Bài 5 – Phân bổ thời gian kiểm thử có giới hạn

Bạn có một ngày trước phát hành. Các việc còn lại là: (1) chạy lại test thu tiền trùng sau thay đổi thanh toán; (2) chạy test UI nhãn trang trí; (3) thử hai khách tranh một ghế; (4) kiểm tra quyền xem vé khách khác; (5) chạy exploratory luồng mua vé trên mạng yếu.

**Hãy sắp xếp thứ tự theo rủi ro** và giải thích điều kiện nào khiến thứ tự đổi.

**Một cách trả lời:** ưu tiên (1), (3), (4) vì ảnh hưởng đến tiền, quyền và ghế; tiếp theo (5) vì rủi ro trải nghiệm/thất bại thanh toán; (2) sau cùng nếu chỉ là lỗi trang trí. Thứ tự giữa (1)/(3)/(4) phải căn cứ mức thay đổi, bằng chứng đã có và dữ liệu sự cố. Nếu quy định bắt buộc một phép kiểm tra, ưu tiên phải tuân thủ quy định đó.

### Bài 6 – Xác định báo cáo còn thiếu

Một báo cáo viết: “500 test case đã pass, coverage 85%, hệ thống sẵn sàng.”

**Cần hỏi gì trước khi chấp nhận?**

**Gợi ý:** Coverage đo cái gì? Có rủi ro giao dịch/đồng thời/bảo mật nào chưa có test? Test chạy trên build nào, dữ liệu/môi trường nào? Bao nhiêu test bị skipped/blocked? Oracle có đáng tin không? Có defect nghiêm trọng chưa xử lý không? Người dùng mục tiêu đã được thử nghiệm hành trình thực tế chưa? Có chấp nhận rủi ro còn lại không?

## 16. Checklist áp dụng cho một tính năng mới

- [ ] Đã mô tả **ai sử dụng**, **dùng để làm gì**, điều kiện thiết bị, mạng, môi trường và quyền.
- [ ] Đã nhận diện nghiệp vụ, phụ thuộc hệ thống, dữ liệu nhạy cảm và tác động khi sai.
- [ ] Các yêu cầu, tiêu chí chấp nhận và test oracle quan trọng có nguồn xác nhận.
- [ ] Có bảng rủi ro, mức ưu tiên và lý do lựa chọn phạm vi kiểm thử.
- [ ] Đã chuyển yêu cầu/rủi ro thành test condition, dữ liệu và test case có expected rõ.
- [ ] Đã chọn kỹ thuật theo đặc điểm lỗi: biên, lớp tương đương, trạng thái, đồng thời, bảo mật, tải...
- [ ] Đã cân đối component, integration, system, acceptance; không phụ thuộc một cấp độ.
- [ ] Tự động hóa các kiểm tra lặp lại và có oracle ổn định; dành chỗ cho exploratory và validation người dùng.
- [ ] Môi trường và dữ liệu đủ đại diện; đồng hồ, cấu hình, dịch vụ phụ thuộc, quyền và khả năng reset được kiểm soát.
- [ ] Có báo cáo actual/expected, bằng chứng, defect và mức bao phủ theo từng rủi ro quan trọng.
- [ ] Ghi rõ test **pass/fail/blocked/not run**, điểm chưa kiểm tra và giới hạn suy luận.
- [ ] Có người có thẩm quyền ra quyết định với rủi ro còn lại, kế hoạch giảm thiểu và giám sát sau phát hành.

## 17. Ghi nhớ

**Kiểm thử phụ thuộc vào bối cảnh và mục đích sử dụng** vì giá trị của sản phẩm, nguy cơ khi sai và điều kiện vận hành khác nhau. Một nút lưu danh sách yêu thích và một nút thanh toán đều có thể được “nhấn”, nhưng bằng chứng chất lượng cần thu không giống nhau.

Muốn thiết kế kiểm thử hữu ích, hãy bắt đầu bằng **người dùng và mục tiêu**, xác định **yêu cầu và rủi ro**, sau đó chọn **kỹ thuật, cấp độ, dữ liệu, môi trường và phương thức thủ công/tự động** có thể chứng minh những điều quan trọng nhất. Liên kết từng phép kiểm tra với **bằng chứng và rủi ro được giảm**; khi bối cảnh thay đổi, điều chỉnh chiến lược tương ứng.

Kết luận kiểm thử có giá trị phải trả lời được: **“Chúng ta đã kiểm tra điều gì, trong điều kiện nào, bằng cách nào, kết quả gì và rủi ro nào vẫn còn?”** Đây là nền tảng của kiểm thử có mục tiêu, có truy vết và phục vụ đúng nhu cầu sử dụng phần mềm.
