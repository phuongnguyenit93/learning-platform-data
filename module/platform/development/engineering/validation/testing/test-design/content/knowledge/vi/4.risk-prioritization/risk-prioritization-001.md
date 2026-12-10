# Nhận diện rủi ro sản phẩm từ tác động và khả năng xảy ra lỗi

Trong **VALIDATION_TESTING_TEST_DESIGN**, kiểm thử có giá trị khi tập trung vào những lỗi có thể gây hậu quả đáng kể cho người dùng, dữ liệu, hoạt động kinh doanh hoặc các hệ thống liên quan. Một sản phẩm có thể có hàng trăm chức năng và vô số tình huống đầu vào; thời gian kiểm thử luôn hữu hạn. Vì vậy, nhóm cần nhận diện rủi ro sản phẩm, đánh giá khả năng xảy ra lỗi và mức độ tác động, rồi dùng kết quả để quyết định kiểm thử phần nào trước và kiểm thử sâu đến đâu.

Ưu tiên theo rủi ro giúp phân bổ công sức dựa trên hậu quả có thể xảy ra. Cách làm này không nhằm dự đoán chính xác mọi sự cố. Nó tạo ra một lập luận có thể giải thích, xem xét lại và truy vết từ mối nguy đến yêu cầu, test case, bằng chứng và quyết định phát hành.

## 1. Hiểu rủi ro sản phẩm

**Rủi ro sản phẩm (product risk)** là khả năng một đặc tính hoặc hành vi của sản phẩm không đáp ứng kỳ vọng và gây tổn hại cho một bên liên quan. Tổn hại có thể là mất tiền, lộ dữ liệu, gián đoạn dịch vụ, sai quyết định nghiệp vụ, giảm khả năng tiếp cận hoặc mất niềm tin của người dùng.

Rủi ro thường được mô tả bằng hai yếu tố chính:

- **Khả năng xảy ra (likelihood):** khả năng tình huống lỗi xuất hiện trong điều kiện sử dụng và khoảng thời gian đang đánh giá.
- **Mức độ tác động (impact):** hậu quả nếu tình huống đó xảy ra, xét đến phạm vi, mức nghiêm trọng và thời gian ảnh hưởng.

Có thể diễn đạt ngắn gọn:

\[
\text{Rủi ro} \approx \text{Khả năng xảy ra} \times \text{Mức độ tác động}
\]

Đây là cách hỗ trợ xếp ưu tiên, không phải xác suất thống kê chính xác. Một điểm số cao không chứng minh sự cố chắc chắn xảy ra; điểm thấp cũng không bảo đảm an toàn nếu nhóm bỏ sót một hậu quả nghiêm trọng.

### Rủi ro sản phẩm và rủi ro dự án

Hai khái niệm có liên quan nhưng trả lời các câu hỏi khác nhau:

| Loại rủi ro | Câu hỏi | Ví dụ |
|---|---|---|
| Rủi ro sản phẩm | Sản phẩm có thể gây ra lỗi hoặc tổn hại gì? | Hệ thống tính phí hai lần cho một giao dịch |
| Rủi ro dự án | Điều gì có thể làm công việc phát triển hoặc phát hành bị ảnh hưởng? | Thiếu nhân sự kiểm thử khiến kế hoạch phát hành chậm |

Rủi ro dự án có thể làm tăng rủi ro sản phẩm. Ví dụ, thời gian kiểm thử bị rút ngắn có thể khiến luồng hoàn tiền ít được kiểm tra. Tuy nhiên, cần ghi riêng nguyên nhân về tiến độ và hậu quả đối với sản phẩm để chọn biện pháp phù hợp.

### Rủi ro, lỗi và sự cố

- **Lỗi (defect/bug):** khiếm khuyết trong yêu cầu, thiết kế, mã nguồn, cấu hình hoặc dữ liệu.
- **Thất bại (failure):** hành vi thực tế khác với hành vi được kỳ vọng khi hệ thống chạy.
- **Sự cố (incident):** sự kiện vận hành gây ảnh hưởng và cần được xử lý.
- **Rủi ro:** khả năng một tình huống như vậy xảy ra và gây hậu quả trong tương lai.

Một lỗi có thể tồn tại nhưng chưa được kích hoạt. Một rủi ro có thể được nhận diện trước khi nhóm tìm thấy lỗi cụ thể. Vì vậy, đánh giá rủi ro không nên đợi đến khi test thất bại mới bắt đầu.

## 2. Nhận diện rủi ro có cấu trúc

Không nên ghi rủi ro dưới dạng câu chung chung như “chức năng thanh toán có thể lỗi”. Một mô tả hữu ích cần chỉ ra điều kiện, sự kiện lỗi và hậu quả.

Có thể dùng mẫu:

> Khi **[điều kiện hoặc bối cảnh]**, **[sự kiện lỗi]** có thể xảy ra, dẫn đến **[hậu quả đối với người dùng hoặc tổ chức]**.

Ví dụ:

> Khi cổng thanh toán gửi lại thông báo sau timeout, hệ thống có thể ghi nhận cùng một giao dịch nhiều lần, dẫn đến khách hàng bị tính phí trùng.

Mẫu này giúp nhóm thảo luận được cả khả năng xảy ra lẫn tác động, đồng thời gợi ý dữ liệu và hành động cần đưa vào test.

### Các nguồn phát hiện rủi ro

Thu thập rủi ro từ nhiều góc nhìn:

- **Yêu cầu và quy tắc nghiệp vụ:** điều kiện tính tiền, quyền truy cập, giới hạn dữ liệu, chính sách hủy, hoàn tiền và các ngoại lệ.
- **Mô hình hành vi:** trạng thái, sự kiện, guard, chuyển tiếp, sự kiện trùng, sai thứ tự hoặc đến muộn.
- **Kiến trúc và tích hợp:** điểm phụ thuộc bên ngoài, hàng đợi, API, cơ chế xác thực, lưu trữ, đồng bộ và xử lý lỗi.
- **Dữ liệu:** dữ liệu thiếu, sai định dạng, trùng, cũ, không nhất quán, dữ liệu lớn hoặc dữ liệu nhạy cảm.
- **Lịch sử vận hành:** lỗi từng xảy ra, ticket hỗ trợ, log, chỉ số giám sát, sự cố và phản hồi người dùng.
- **Thay đổi gần đây:** mã nguồn mới, thư viện được nâng cấp, cấu hình thay đổi, di chuyển dữ liệu hoặc thay đổi nhà cung cấp.
- **Bối cảnh sử dụng:** tần suất thao tác, nhóm người dùng, thiết bị, mạng, ngôn ngữ, khả năng tiếp cận và thời điểm sử dụng cao điểm.

Khi phân tích, hãy xem cả đường đi thông thường và tình huống bất thường: người dùng nhấn gửi nhiều lần, đóng trình duyệt giữa chừng, mất kết nối, phiên hết hạn, hệ thống ngoài phản hồi chậm hoặc hai thao tác cạnh tranh cùng cập nhật một đối tượng.

### Nhóm rủi ro thường gặp

| Nhóm | Câu hỏi gợi ý | Ví dụ |
|---|---|---|
| Chức năng | Kết quả nghiệp vụ có sai không? | Tổng tiền đơn hàng tính thiếu phí |
| Dữ liệu | Dữ liệu có thể mất, sai, trùng hoặc lộ không? | Bản ghi khách hàng bị ghi đè |
| Bảo mật và quyền riêng tư | Người không có quyền có thể truy cập hoặc thay đổi dữ liệu không? | Người dùng xem được hồ sơ của người khác |
| Tích hợp | Hệ thống có xử lý đúng phản hồi, timeout và sự kiện lặp không? | Webhook được xử lý hai lần |
| Hiệu năng và khả năng mở rộng | Hệ thống có đáp ứng tải và thời gian cam kết không? | Trang thanh toán hết thời gian chờ khi tải tăng |
| Độ tin cậy và phục hồi | Hệ thống có giữ được tính nhất quán khi thành phần lỗi không? | Đơn đã tạo nhưng tồn kho chưa được cập nhật |
| Khả năng sử dụng và tiếp cận | Người dùng có thể hiểu và hoàn thành tác vụ không? | Biểu mẫu không thể thao tác bằng bàn phím |
| Tương thích | Hành vi có đúng trên môi trường được hỗ trợ không? | Trình duyệt di động hiển thị sai nút xác nhận |

Đây là danh sách gợi ý, không phải danh sách bắt buộc cho mọi sản phẩm. Chọn nhóm phù hợp với phạm vi và hậu quả có thể xảy ra.

## 3. Đánh giá khả năng xảy ra

Khả năng xảy ra nên phản ánh một kịch bản cụ thể trong bối cảnh xác định. Trước khi chấm điểm, hãy làm rõ:

- **Đối tượng phơi nhiễm:** có bao nhiêu người dùng, giao dịch, thiết bị hoặc tích hợp có thể gặp tình huống?
- **Tần suất sử dụng:** thao tác xảy ra thường xuyên hay chỉ trong trường hợp hiếm?
- **Điều kiện kích hoạt:** cần nhiều điều kiện đồng thời hay có thể xuất hiện trong luồng bình thường?
- **Độ phức tạp:** có nhiều bước, trạng thái, hệ thống ngoài hoặc thao tác đồng thời không?
- **Bằng chứng lịch sử:** đã có lỗi tương tự, ticket, sự cố hoặc chỉ số cảnh báo chưa?
- **Thay đổi gần đây:** thành phần vừa sửa có làm tăng bất định không?

Không đồng nhất “ít xảy ra” với “không đáng kiểm thử”. Một sự kiện có xác suất thấp nhưng gây hậu quả nghiêm trọng vẫn có thể cần kiểm soát bắt buộc.

### Thang điểm minh họa

Nếu chưa có số liệu đủ tin cậy, nhóm có thể dùng thang định tính 1–5. Cần thống nhất ý nghĩa của từng mức trước khi chấm:

| Điểm | Mức | Hướng dẫn đánh giá |
|---:|---|---|
| 1 | Rất thấp | Chỉ xảy ra trong điều kiện đặc biệt, ít gặp và có nhiều lớp kiểm soát |
| 2 | Thấp | Có thể xảy ra nhưng cần một số điều kiện ít phổ biến |
| 3 | Trung bình | Có khả năng xảy ra trong một phần hoạt động bình thường hoặc đã có dấu hiệu tương tự |
| 4 | Cao | Dễ kích hoạt trong luồng sử dụng phổ biến hoặc có lịch sử lặp lại |
| 5 | Rất cao | Xảy ra thường xuyên, có thể tái hiện ổn định hoặc đã xuất hiện trên diện rộng |

Các mức này là ví dụ. Nếu tổ chức có dữ liệu tần suất, tỷ lệ lỗi hoặc mô hình định lượng, hãy dùng dữ liệu đó và ghi rõ thời gian quan sát, mẫu số và giả định.

Khi thiếu dữ liệu, ghi thêm **độ tin cậy của đánh giá** (cao, trung bình, thấp). Điểm khả năng xảy ra bằng 2 với độ tin cậy thấp có ý nghĩa khác với điểm 2 được hỗ trợ bởi nhiều tháng dữ liệu vận hành.

## 4. Đánh giá mức độ tác động

Tác động cần được đánh giá từ góc nhìn của người chịu hậu quả. Đừng chỉ hỏi lỗi làm hỏng bao nhiêu dòng mã; hãy hỏi người dùng hoặc tổ chức sẽ mất gì.

Các khía cạnh cần xem xét:

- **Tài chính:** mất tiền, tính phí sai, hoàn tiền sai hoặc phát sinh chi phí xử lý.
- **Người dùng và dịch vụ:** người dùng không hoàn thành được tác vụ, bị khóa tài khoản hoặc không truy cập được dịch vụ.
- **Dữ liệu:** mất dữ liệu, sửa sai, lộ dữ liệu, vi phạm tính toàn vẹn hoặc không thể khôi phục.
- **Bảo mật và quyền riêng tư:** truy cập trái phép, lộ thông tin hoặc vượt quyền.
- **Vận hành:** gián đoạn, tồn đọng công việc, không thể đối soát hoặc cần xử lý thủ công diện rộng.
- **Pháp lý và cam kết:** không tuân thủ quy định, hợp đồng, chính sách lưu giữ hoặc cam kết dịch vụ.
- **Uy tín:** mất niềm tin, khiếu nại, truyền thông tiêu cực hoặc ảnh hưởng quan hệ đối tác.

Một sự cố có thể ảnh hưởng nhiều khía cạnh cùng lúc. Khi chấm điểm tổng hợp, nhóm nên dùng mức tác động cao nhất có căn cứ hoặc một quy tắc tổng hợp được thống nhất. Tránh cộng tùy tiện các điểm không cùng đơn vị đo.

### Thang điểm tác động minh họa

| Điểm | Mức | Hướng dẫn đánh giá |
|---:|---|---|
| 1 | Không đáng kể | Bất tiện nhỏ, dễ khắc phục, không ảnh hưởng dữ liệu hay tác vụ chính |
| 2 | Nhẹ | Ảnh hưởng giới hạn đến một số người dùng; có cách khắc phục đơn giản |
| 3 | Đáng kể | Làm gián đoạn một chức năng quan trọng hoặc cần hỗ trợ thủ công |
| 4 | Nghiêm trọng | Ảnh hưởng nhiều người dùng, gây tổn thất đáng kể hoặc làm gián đoạn hoạt động chính |
| 5 | Rất nghiêm trọng | Có thể gây tổn thất lớn, lộ dữ liệu nhạy cảm, vi phạm nghĩa vụ hoặc ảnh hưởng diện rộng |

Nếu có tiêu chí bắt buộc như bảo mật, an toàn, pháp lý hoặc tính toàn vẹn tài chính, hãy quy định ngưỡng ưu tiên tối thiểu riêng. Không để một điểm số tổng hợp thấp làm giảm mức xử lý của một rủi ro có hậu quả nghiêm trọng.

## 5. Xếp hạng rủi ro bằng ma trận

Một cách đơn giản là nhân điểm khả năng xảy ra với điểm tác động:

\[
\text{Risk Score} = L \times I
\]

Trong đó \(L\) là điểm khả năng xảy ra và \(I\) là điểm tác động. Với thang 1–5, điểm tổng nằm trong khoảng 1–25.

Ma trận sau minh họa cách đọc điểm:

| Khả năng × Tác động | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| 5 – Rất cao | 5 | 10 | 15 | 20 | 25 |
| 4 – Cao | 4 | 8 | 12 | 16 | 20 |
| 3 – Trung bình | 3 | 6 | 9 | 12 | 15 |
| 2 – Thấp | 2 | 4 | 6 | 8 | 10 |
| 1 – Rất thấp | 1 | 2 | 3 | 4 | 5 |

Ví dụ, nhóm có thể đặt các dải ưu tiên ban đầu như sau:

| Điểm | Mức ưu tiên minh họa | Cách xử lý gợi ý |
|---:|---|---|
| 1–4 | Thấp | Kiểm thử theo kế hoạch thông thường; ghi nhận giả định |
| 5–9 | Trung bình | Bổ sung test đại diện và xem xét điều kiện biên |
| 10–16 | Cao | Ưu tiên kiểm thử sớm, thêm trường hợp âm và tích hợp |
| 17–25 | Rất cao | Cần biện pháp kiểm soát rõ, bằng chứng mạnh và quyết định chấp nhận rủi ro có thẩm quyền |

Ngưỡng trên chỉ là ví dụ để minh họa. Nhóm cần điều chỉnh theo mức chấp nhận rủi ro, lĩnh vực, quy mô người dùng và nghĩa vụ của tổ chức. Không dùng một bảng điểm chung để thay thế các yêu cầu bắt buộc hoặc phán đoán chuyên môn.

### Ví dụ xếp hạng

Giả sử nhóm đang đánh giá ba tình huống của chức năng đặt hàng:

| Rủi ro | Khả năng \(L\) | Tác động \(I\) | Điểm \(L \times I\) | Ưu tiên minh họa |
|---|---:|---:|---:|---|
| Một thông báo trạng thái đơn bị gửi chậm | 3 | 2 | 6 | Trung bình |
| Một webhook thanh toán bị xử lý lặp và tính phí hai lần | 3 | 5 | 15 | Cao |
| Đơn được chấp nhận dù tồn kho không đủ | 4 | 4 | 16 | Cao |

Tình huống gửi thông báo chậm có thể gây bất tiện nhưng dễ khắc phục. Xử lý thanh toán lặp có thể không thường xuyên bằng lỗi tồn kho, nhưng tác động tài chính và niềm tin cao. Vì vậy, cả hai rủi ro có điểm cao cần được ưu tiên, với test khác nhau: gửi lặp cùng mã sự kiện, kiểm tra tính idempotent và đối soát giao dịch; đồng thời kiểm tra số lượng tồn kho ở giá trị biên và khi nhiều yêu cầu cạnh tranh.

Điểm số giúp nhóm nhìn nhanh thứ tự tương đối, nhưng không nên coi chênh lệch 15 và 16 là khác biệt chắc chắn về mức nguy hiểm. Hãy xem cả lý do chấm điểm, độ tin cậy và khả năng kiểm soát hiện có.

## 6. Ghi nhận rủi ro trong risk register

Một **risk register** (danh mục rủi ro) lưu các rủi ro đã nhận diện cùng đánh giá, biện pháp xử lý và trạng thái theo dõi. Danh mục nên đủ gọn để cập nhật thường xuyên và đủ chi tiết để người khác hiểu vì sao rủi ro được ưu tiên.

| Trường | Nội dung |
|---|---|
| Risk ID | Mã duy nhất |
| Mô tả rủi ro | Điều kiện, sự kiện lỗi và hậu quả |
| Phạm vi / yêu cầu liên quan | Chức năng, luồng nghiệp vụ, yêu cầu hoặc thành phần liên quan |
| Nguyên nhân / điều kiện kích hoạt | Điều kiện làm tình huống có thể xảy ra |
| Khả năng xảy ra | Điểm, lý do và khoảng thời gian đánh giá |
| Tác động | Điểm, khía cạnh chịu ảnh hưởng và lý do |
| Điểm ưu tiên | Công thức hoặc quy tắc dùng để xếp hạng |
| Độ tin cậy | Mức chắc chắn của dữ liệu và nhận định |
| Kiểm soát hiện có | Biện pháp ngăn ngừa, phát hiện hoặc khôi phục |
| Hành động tiếp theo | Test, phân tích, sửa lỗi, giám sát hoặc biện pháp giảm thiểu |
| Chủ sở hữu | Người chịu trách nhiệm theo dõi và cập nhật |
| Trạng thái | Mở, đang xử lý, đã giảm thiểu, được chấp nhận hoặc đã đóng |

Ví dụ một mục được ghi nhận:

~~~text
Risk ID: RISK-PAY-01
Mô tả:
  Khi cổng thanh toán gửi lại webhook sau timeout, cùng một giao dịch
  có thể được ghi nhận nhiều lần, khiến khách hàng bị tính phí trùng.
Phạm vi:
  Xác nhận thanh toán; yêu cầu REQ-PAY-04.
Khả năng: 3/5
  Webhook có cơ chế thử lại; chưa có số liệu đầy đủ về tỷ lệ trùng.
Tác động: 5/5
  Có thể gây tổn thất tài chính và khiếu nại của khách hàng.
Điểm ưu tiên: 15/25
Độ tin cậy: Trung bình
Kiểm soát hiện có:
  Có mã giao dịch từ nhà cung cấp; cần xác nhận tính duy nhất khi xử lý.
Hành động:
  Kiểm thử gửi lặp cùng mã giao dịch, gửi đồng thời và đối soát kết quả.
Chủ sở hữu: Nhóm phụ trách thanh toán
Trạng thái: Đang đánh giá
~~~

Không đưa thông tin bí mật, dữ liệu cá nhân thật hoặc thông tin xác thực vào danh mục rủi ro hay test data. Dùng mã giả lập và dữ liệu đã được phê duyệt.

## 7. Chuyển rủi ro thành hoạt động kiểm thử

Điểm rủi ro chỉ có ích khi dẫn đến hành động cụ thể. Với mỗi rủi ro ưu tiên cao, hãy xác định:

1. **Kịch bản lỗi:** điều gì có thể sai, trong điều kiện nào?
2. **Yêu cầu và hành vi liên quan:** quy tắc nào phải được giữ?
3. **Điểm quan sát:** API, giao diện, trạng thái nghiệp vụ, sự kiện hoặc bằng chứng nào cho biết hệ thống xử lý đúng?
4. **Test design technique:** phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái, kiểm thử âm, kiểm thử tích hợp hoặc tải.
5. **Dữ liệu và môi trường:** cần trạng thái ban đầu, dữ liệu, quyền và cấu hình nào?
6. **Expected result:** kết quả và tác động phụ nào phải xảy ra hoặc không được xảy ra?
7. **Bằng chứng:** kết quả chạy, phản hồi, sự kiện, báo cáo đối soát hoặc chỉ số nào được lưu?

Ví dụ với rủi ro webhook thanh toán bị xử lý lặp:

| Thành phần | Thiết kế kiểm thử |
|---|---|
| Kịch bản | Cùng một webhook xác nhận thanh toán được gửi nhiều lần |
| Điều kiện ban đầu | Đơn đang chờ thanh toán; giao dịch có mã định danh duy nhất |
| Đầu vào | Cùng payload và cùng mã giao dịch được gửi lặp |
| Kết quả kỳ vọng | Đơn chỉ được ghi nhận thanh toán một lần theo hợp đồng |
| Tác động phụ | Không tạo thêm khoản ghi nhận hoặc phát sinh trừ tiền trùng |
| Bằng chứng | Trạng thái đơn, dữ liệu giao dịch qua kênh được hỗ trợ và kết quả đối soát |
| Biến thể | Gửi đồng thời, gửi lại sau timeout, gửi cùng mã nhưng payload khác |

Với rủi ro thiếu tồn kho:

- Kiểm tra số lượng yêu cầu bằng 0, bằng lượng hàng khả dụng và lớn hơn lượng hàng khả dụng nếu các giá trị này thuộc miền hợp lệ hoặc biên được quy định.
- Gửi hai yêu cầu cùng lúc khi chỉ còn một sản phẩm để kiểm tra không bán vượt số lượng.
- Xác minh cả kết quả đơn hàng và lượng hàng khả dụng sau khi xử lý.
- Kiểm tra yêu cầu thất bại không làm thay đổi tồn kho nếu quy tắc nghiệp vụ quy định phải giữ nguyên.

Khi rủi ro liên quan đến trạng thái, hãy thiết kế test cho trạng thái nguồn, sự kiện, guard đúng/sai, trạng thái đích và tác động phụ. Khi rủi ro liên quan đến dữ liệu đầu vào, áp dụng phân lớp tương đương và giá trị biên. Khi kết quả phụ thuộc nhiều điều kiện, dùng bảng quyết định để tránh bỏ sót tổ hợp quan trọng.

## 8. Ưu tiên test case trong điều kiện thời gian giới hạn

Một rủi ro có thể cần nhiều test case. Khi không đủ thời gian chạy tất cả test, hãy chọn theo các yếu tố:

- Điểm rủi ro và hậu quả nếu test không được thực hiện.
- Mức thay đổi của chức năng và độ phức tạp của phần vừa sửa.
- Đường đi phổ biến và số lượng người dùng bị ảnh hưởng.
- Khả năng phát hiện lỗi bằng test hiện có.
- Mức độ độc lập của test và thời gian chạy.
- Mức độ bao phủ các guard, trạng thái, biên và tích hợp quan trọng.
- Phụ thuộc giữa test và điều kiện môi trường.

Có thể chia thứ tự chạy thành các nhóm:

1. **Kiểm tra chặn phát hành:** các kịch bản bảo mật, tính toàn vẹn dữ liệu, giao dịch tài chính, quyền truy cập hoặc nghĩa vụ bắt buộc.
2. **Luồng nghiệp vụ trọng yếu:** các hành động chính mà người dùng cần hoàn thành.
3. **Tình huống âm và biên có rủi ro cao:** dữ liệu sai, trạng thái không hợp lệ, thao tác lặp, cạnh tranh và lỗi tích hợp.
4. **Tương thích và hồi quy mở rộng:** môi trường, biến thể ít phổ biến và các chức năng liên quan.
5. **Rủi ro thấp:** kiểm tra còn lại theo kế hoạch và năng lực.

Đây là gợi ý sắp xếp, không phải thứ tự cứng. Một test ngắn phát hiện sớm lỗi nghiêm trọng có thể chạy trước test dài. Các kiểm tra bắt buộc vẫn phải hoàn tất theo chính sách phát hành.

Đừng chỉ ưu tiên test dễ chạy hoặc test có sẵn. Nếu một rủi ro cao chưa có test phù hợp, cần ghi rõ khoảng trống, đề xuất biện pháp kiểm soát và chuyển quyết định chấp nhận rủi ro đến đúng người có thẩm quyền.

## 9. Chọn biện pháp xử lý rủi ro

Sau khi đánh giá, nhóm có thể chọn một hoặc kết hợp nhiều cách:

- **Tránh (avoid):** thay đổi phạm vi hoặc thiết kế để loại bỏ tình huống gây rủi ro.
- **Giảm thiểu (mitigate):** giảm khả năng xảy ra hoặc giảm tác động bằng thay đổi kỹ thuật, quy trình hay kiểm thử.
- **Chuyển giao (transfer/share):** phân chia trách nhiệm hoặc tác động với nhà cung cấp, đối tác hay cơ chế bảo hiểm phù hợp; trách nhiệm giám sát vẫn cần được xác định.
- **Chấp nhận (accept):** ghi nhận rủi ro còn lại khi người có thẩm quyền hiểu và đồng ý với mức rủi ro.

Kiểm thử chủ yếu giúp phát hiện và cung cấp bằng chứng; bản thân việc chạy thêm test không luôn làm giảm khả năng lỗi xảy ra trong sản phẩm. Một test thất bại có thể dẫn đến sửa lỗi hoặc biện pháp kiểm soát. Một test thành công chỉ cung cấp bằng chứng trong phạm vi dữ liệu, môi trường và tiêu chí đã chạy.

### Rủi ro ban đầu và rủi ro còn lại

- **Rủi ro ban đầu (inherent risk):** mức rủi ro trước khi xét các biện pháp kiểm soát.
- **Rủi ro còn lại (residual risk):** mức rủi ro sau khi tính đến biện pháp đã triển khai và bằng chứng về hiệu quả của chúng.

Không tự động hạ điểm rủi ro chỉ vì đã tạo test case. Chỉ điều chỉnh khi có bằng chứng về kiểm soát thực sự hoạt động, chẳng hạn cơ chế chống xử lý lặp đã được triển khai, kiểm tra trong điều kiện đại diện và có giám sát phù hợp. Ghi lại giả định, giới hạn và người chấp nhận rủi ro còn lại.

## 10. Khi nào cần đánh giá lại

Rủi ro thay đổi theo sản phẩm và bối cảnh. Hãy đánh giá lại khi:

- Yêu cầu, quy tắc nghiệp vụ hoặc phạm vi phát hành thay đổi.
- Có sửa đổi lớn trong mã nguồn, kiến trúc, thư viện hoặc cấu hình.
- Nhà cung cấp, API, hợp đồng hoặc dữ liệu tích hợp thay đổi.
- Xuất hiện lỗi, sự cố, khiếu nại hoặc xu hướng bất thường trong giám sát.
- Số lượng người dùng, tần suất sử dụng hoặc quy mô dữ liệu tăng đáng kể.
- Biện pháp kiểm soát bị vô hiệu hóa, suy giảm hoặc không còn được kiểm tra.
- Có thông tin mới làm thay đổi ước lượng khả năng xảy ra hoặc tác động.

Mỗi lần đánh giá nên lưu ngày, người cập nhật, lý do thay đổi và bằng chứng mới. Nếu điểm số thay đổi, giải thích thay đổi ở khả năng, tác động hay hiệu quả kiểm soát.

## 11. Những sai lầm thường gặp

1. **Chấm điểm theo cảm giác mà không ghi lý do.** Hai người có thể dùng cùng một điểm nhưng hiểu khác nhau. Hãy mô tả kịch bản, dữ liệu và giả định.
2. **Chỉ xét tần suất, bỏ qua tác động.** Lỗi hiếm vẫn có thể nghiêm trọng nếu liên quan đến tiền, dữ liệu nhạy cảm hoặc nghĩa vụ pháp lý.
3. **Đánh giá tác động chỉ từ góc nhìn kỹ thuật.** Một lỗi nhỏ trong mã có thể khiến người dùng mất dữ liệu hoặc không hoàn thành tác vụ quan trọng.
4. **Coi điểm số là sự thật tuyệt đối.** Điểm nhân có thể tạo cảm giác chính xác giả. Cần đọc cùng bối cảnh, độ tin cậy và các ngưỡng bắt buộc.
5. **Không phân biệt kiểm soát hiện có và kiểm soát dự kiến.** Một biện pháp mới chỉ nằm trong kế hoạch chưa thể được tính là đã giảm rủi ro.
6. **Chỉ kiểm thử đường đi thành công.** Rủi ro thường nằm ở guard sai, sự kiện lặp, timeout, sai thứ tự hoặc tác động phụ.
7. **Không cập nhật danh mục.** Điểm số cũ có thể không còn phản ánh kiến trúc, mức sử dụng và lịch sử sự cố hiện tại.
8. **Dùng kiểm thử để thay thế quyết định chấp nhận rủi ro.** Nhóm kiểm thử cung cấp bằng chứng và đánh giá; quyết định chấp nhận rủi ro còn lại thuộc người có trách nhiệm và thẩm quyền phù hợp.

## 12. Danh sách rà soát khi ưu tiên theo rủi ro

- [ ] Mỗi rủi ro mô tả rõ điều kiện, sự kiện lỗi và hậu quả.
- [ ] Đã xem xét yêu cầu, luồng nghiệp vụ, dữ liệu, tích hợp, bảo mật và lịch sử vận hành.
- [ ] Điểm khả năng xảy ra có khoảng thời gian, bối cảnh và lý do.
- [ ] Điểm tác động xét đến người dùng, dữ liệu, tài chính, vận hành và nghĩa vụ liên quan.
- [ ] Độ tin cậy và giả định được ghi lại.
- [ ] Công thức, ngưỡng và quy tắc ưu tiên đã được thống nhất.
- [ ] Các rủi ro nghiêm trọng hoặc bắt buộc được xử lý theo ngưỡng riêng.
- [ ] Mỗi rủi ro ưu tiên có hành động kiểm soát, test case hoặc biện pháp theo dõi cụ thể.
- [ ] Test case xác định đầu vào, trạng thái ban đầu, kết quả kỳ vọng và bằng chứng.
- [ ] Rủi ro còn lại có chủ sở hữu và quyết định chấp nhận rõ ràng.
- [ ] Danh mục được cập nhật khi yêu cầu, sản phẩm hoặc dữ liệu vận hành thay đổi.

## 13. Bài tập áp dụng

Một chức năng đăng ký và thanh toán có ba tình huống:

1. Người dùng nhập email sai định dạng nên không thể đăng ký.
2. Hệ thống gửi mã xác nhận chậm, khiến một số người dùng phải yêu cầu gửi lại.
3. Cổng thanh toán gửi cùng một xác nhận giao dịch nhiều lần, có nguy cơ ghi nhận thanh toán trùng.

Hãy thực hiện:

1. Viết từng rủi ro theo mẫu điều kiện – sự kiện lỗi – hậu quả.
2. Xác định dữ liệu cần thu thập để ước lượng khả năng xảy ra và độ tin cậy.
3. Chấm tác động theo ảnh hưởng đến người dùng, tài chính, dữ liệu và vận hành.
4. Dùng thang điểm 1–5 để xếp hạng, đồng thời giải thích các ngưỡng ưu tiên.
5. Chọn test case cho rủi ro cao nhất, ghi rõ trạng thái ban đầu, đầu vào, expected result và bằng chứng.
6. Đề xuất biện pháp giảm thiểu và xác định cách đánh giá rủi ro còn lại sau khi triển khai.

**Tiêu chí tự đánh giá:** Người khác có thể hiểu vì sao một rủi ro được chấm điểm như vậy; điểm số có căn cứ và giới hạn rõ; thứ tự test phản ánh hậu quả có thể xảy ra; mỗi rủi ro ưu tiên được nối với hành động kiểm soát và bằng chứng có thể kiểm tra.

Nhận diện rủi ro từ khả năng xảy ra và mức độ tác động giúp nhóm tập trung kiểm thử vào những tình huống có thể gây hậu quả lớn. Khi mô tả rủi ro rõ ràng, ghi lại giả định, chọn tiêu chí ưu tiên nhất quán và liên kết từng rủi ro với test case cùng bằng chứng, hoạt động kiểm thử trở nên có mục tiêu, dễ giải thích và có thể điều chỉnh khi sản phẩm thay đổi.
