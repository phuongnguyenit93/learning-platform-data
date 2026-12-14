# Xác minh (verification): đối chiếu sản phẩm với đặc tả

Giả sử chức năng áp dụng mã giảm giá trả về tổng thanh toán **747.000 đồng**, trong khi tài liệu đã được thống nhất quy định phải là **750.000 đồng** với cùng giỏ hàng và phí giao hàng. Muốn kết luận phần mềm đúng hay sai, người kiểm thử cần xác định **đặc tả áp dụng**, **điều kiện chạy**, **kết quả mong đợi** và **bằng chứng quan sát**. Hoạt động này thuộc **xác minh (verification)**: tìm bằng chứng rằng sản phẩm hoặc một kết quả công việc đáp ứng các yêu cầu đã xác định.

Trong nền tảng kiểm thử phần mềm, verification là một góc nhìn thiết yếu bên cạnh validation (xác nhận đáp ứng nhu cầu sử dụng), kiểm thử tĩnh/động, thiết kế test case, quản lý defect và đánh giá bao phủ theo rủi ro. Bài học tập trung vào cách **đối chiếu đầu ra với đặc tả một cách có thể kiểm chứng**, từ yêu cầu đến mã nguồn và hệ thống đang chạy.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích verification và nêu rõ đặc tả, đối tượng, điều kiện, tiêu chí và bằng chứng của hoạt động xác minh.
2. Phân biệt mục tiêu verification với validation mà không gắn cứng chúng với một giai đoạn hay kỹ thuật kiểm thử.
3. Chọn hoạt động xác minh phù hợp với tài liệu yêu cầu, thiết kế, mã nguồn, API, giao diện và các thuộc tính phi chức năng.
4. Chuyển yêu cầu có thể kiểm chứng thành điều kiện kiểm tra, test case, dữ liệu thử và **test oracle** rõ ràng.
5. Thiết lập truy vết giữa yêu cầu và bằng chứng, phát hiện lỗ hổng bao phủ và báo cáo sai lệch chính xác.
6. Xác định giới hạn của kết luận “đã xác minh” khi đặc tả mơ hồ, test chưa bao phủ hoặc môi trường chưa đại diện.

## 2. Verification là gì?

**Verification (xác minh)** là việc xác nhận bằng **bằng chứng khách quan** rằng **các yêu cầu được chỉ định đã được đáp ứng**. Trong phát triển phần mềm, đối tượng có thể là một tài liệu, thiết kế, đoạn mã, bản build, API, toàn bộ hệ thống hoặc một kết quả cấu hình/triển khai.

Câu hỏi dễ nhớ là:

> **“Chúng ta có xây dựng sản phẩm đúng theo đặc tả đã đặt ra không?”**

Cách diễn đạt này hữu ích cho người mới học, nhưng cần hiểu đầy đủ: không chỉ sản phẩm cuối cùng mới được xác minh. Một bản thiết kế có thể được xác minh dựa trên yêu cầu đã duyệt; mã nguồn có thể được xác minh dựa trên thiết kế và quy tắc nghiệp vụ; cấu hình triển khai có thể được xác minh dựa trên tiêu chuẩn môi trường.

Trong một hoạt động verification, cần trả lời được năm câu hỏi:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Đối tượng xác minh** | Đang đánh giá cái gì, phiên bản nào? | API tính tổng tiền của build 2.4.1 |
| **Căn cứ/đặc tả** | Phải đáp ứng yêu cầu nào? | Giảm 10% trên tiền hàng, tối đa 100.000đ, không giảm phí giao |
| **Điều kiện** | Điều kiện, trạng thái và dữ liệu nào áp dụng? | Mã còn hiệu lực, giỏ hàng 800.000đ, phí giao 30.000đ |
| **Phương pháp** | Dùng cách nào để thu bằng chứng? | Review công thức, chạy unit test hoặc gọi API |
| **Kết quả và bằng chứng** | Quan sát được gì và so với tiêu chí ra sao? | API trả 747.000đ; expected là 750.000đ; lưu response và phiên bản |

Nếu chưa xác định được yêu cầu nào làm căn cứ, một phép thử có thể giúp **khám phá hành vi**, nhưng chưa đủ để kết luận hành vi đó **đúng hay sai theo đặc tả**.

### 2.1. “Đặc tả” có thể là những gì?

Đặc tả không chỉ là một tệp tài liệu dài. Căn cứ hợp lệ có thể gồm:

- Yêu cầu chức năng, user story và **acceptance criteria** đã thống nhất.
- Quy tắc nghiệp vụ có ví dụ đầu vào/đầu ra và quyết định của người có thẩm quyền.
- Đặc tả giao diện/API: kiểu dữ liệu, trạng thái lỗi, contract và quy tắc tương thích.
- Thiết kế hoặc kiến trúc được duyệt: luồng dữ liệu, giao thức, tính nhất quán.
- Yêu cầu phi chức năng có mức đo rõ ràng: hiệu năng, bảo mật, độ tin cậy, khả dụng.
- Tiêu chuẩn tổ chức, hợp đồng và các ràng buộc pháp lý có áp dụng.

Một yêu cầu muốn xác minh được cần **rõ, không mâu thuẫn, có thể quan sát hoặc đo lường**, đồng thời xác định được tiêu chí đạt/không đạt. Nguồn yêu cầu phải có phiên bản, phạm vi áp dụng và người có thẩm quyền xác nhận khi cần.

Ví dụ, “hệ thống phải nhanh” là chưa đủ để xác minh một cách nhất quán; “95% yêu cầu lấy báo giá phải phản hồi trong không quá 2 giây ở tải liên tục 100 yêu cầu/giây trên môi trường đã xác định” có thể trở thành tiêu chí đo được.

### 2.2. Verification không đồng nghĩa “chỉ chạy test”

Có thể xác minh bằng:

1. **Review/inspection:** đọc tài liệu, thiết kế, mã hoặc cấu hình và đối chiếu với yêu cầu.
2. **Phân tích tĩnh:** dùng công cụ hoặc phân tích logic để tìm vi phạm quy tắc mà không thực thi chương trình.
3. **Kiểm thử động:** chạy phần mềm theo các điều kiện đã chọn rồi đối chiếu actual với expected.
4. **Phân tích/đo lường:** chứng minh thuộc tính bằng phép đo hiệu năng, kiểm tra log, truy vết cấu hình hoặc các dạng phân tích kỹ thuật phù hợp.

Một số tổ chức dùng từ verification chủ yếu cho hoạt động review; một số dùng cho mọi hình thức chứng minh tuân thủ. Trong bài học này, hãy hiểu theo **mục tiêu đối chiếu với yêu cầu và bằng chứng**, không giới hạn vào một kỹ thuật.

## 3. Phân biệt verification và validation

Hai hoạt động thường được nhớ bằng cặp câu hỏi:

- **Verification:** “Are we building the product right?” — **Sản phẩm/kết quả có đúng các yêu cầu đã chỉ định không?**
- **Validation:** “Are we building the right product?” — **Sản phẩm có phù hợp nhu cầu và mục đích sử dụng dự kiến trong bối cảnh thực tế không?**

| Góc nhìn | Verification – Xác minh | Validation – Xác nhận |
|---|---|---|
| Trọng tâm | Mức đáp ứng **yêu cầu được chỉ định** | Mức đáp ứng **nhu cầu sử dụng dự kiến** |
| Căn cứ chính | Đặc tả, contract, tiêu chuẩn, tiêu chí chấp nhận | Mục tiêu người dùng, ngữ cảnh vận hành, nhu cầu nghiệp vụ |
| Câu hỏi | “Làm có đúng như đã quy định?” | “Điều đã quy định và xây dựng có giải quyết đúng vấn đề?” |
| Ví dụ | Công thức mã giảm giá trả đúng 750.000đ như yêu cầu | Chính sách mã giảm giá và trải nghiệm thanh toán có giúp khách hàng mua hàng dễ dàng, hiểu rõ chi phí không? |
| Bằng chứng thường dùng | Review, test case với expected result, đo các ngưỡng đã định | Khảo sát/nghiên cứu người dùng, thử nghiệm sử dụng thực tế, kiểm thử chấp nhận theo mục đích dự kiến |
| Kết luận có thể đưa ra | Phù hợp/không phù hợp với các yêu cầu trong phạm vi đã kiểm tra | Phù hợp/chưa phù hợp với mục đích sử dụng trong bối cảnh đã đánh giá |

Ví dụ: đặc tả yêu cầu khách hàng muốn hủy đơn phải gọi điện. Hệ thống cung cấp số điện thoại đúng, gọi được và ghi nhận yêu cầu hủy theo quy trình. **Verification có thể đạt** vì chức năng làm đúng đặc tả. Tuy nhiên, khảo sát có thể phát hiện người dùng cần tự hủy đơn nhanh trên ứng dụng; khi đó **validation có thể chưa đạt** vì giải pháp chưa đáp ứng nhu cầu dự kiến.

Chiều ngược lại cũng có thể xảy ra: một bản mẫu đem lại trải nghiệm tốt trong thử nghiệm người dùng nhưng vẫn vi phạm một yêu cầu bảo mật hoặc quy tắc lưu trữ đã cam kết; validation thuận lợi **không xóa bỏ** sai lệch verification.

**Lưu ý:** cả verification và validation có thể xuất hiện sớm hoặc muộn trong vòng đời phát triển; cả hai có thể sử dụng review, phân tích hoặc kiểm thử động. Kiểm thử chấp nhận có thể đồng thời cung cấp bằng chứng cho cả hai nếu kiểm tra tiêu chí đã duyệt **và** nhu cầu thực tế. Đừng đồng nhất “verification = unit test” hay “validation = UAT” trong mọi trường hợp.

### 3.1. Verification liên hệ với QA, QC và Testing như thế nào?

- **QA (đảm bảo chất lượng)** thiết lập và cải tiến cách làm để tạo sự tin cậy, ví dụ yêu cầu mỗi user story có acceptance criteria kiểm chứng được trước khi phát triển.
- **QC (kiểm soát chất lượng)** đánh giá đầu ra có đạt tiêu chí chất lượng hay không, ví dụ kiểm tra một bản build so với điều kiện phát hành.
- **Testing (kiểm thử)** cung cấp phương pháp và bằng chứng để phát hiện sai lệch, gồm review tĩnh và thực thi động.
- **Verification** mô tả **mục đích** của nhiều hoạt động QC/Testing: chứng minh đầu ra phù hợp yêu cầu đã chỉ định.

Do đó, cùng một hoạt động “gọi API và đối chiếu response với contract” có thể là **kiểm thử động**, là **bằng chứng QC**, đồng thời phục vụ **verification**. Cách phân loại phụ thuộc câu hỏi đang giải quyết chứ không phụ thuộc tên chức danh của người làm.

## 4. Xác minh ở các loại sản phẩm công việc

Verification nên bắt đầu **ngay khi có hiện vật có thể đánh giá**, không phải đợi hệ thống hoàn chỉnh.

| Hiện vật/đối tượng | Căn cứ đối chiếu | Hoạt động verification | Bằng chứng |
|---|---|---|---|
| Yêu cầu chi tiết | Mục tiêu cấp trên, quy tắc nghiệp vụ và tiêu chuẩn chất lượng yêu cầu | Review tính nhất quán, đầy đủ, khả kiểm và truy vết | Danh sách sai lệch, biên bản review, quyết định làm rõ |
| Thiết kế xử lý thanh toán | Yêu cầu tính tiền, xử lý retry, dữ liệu và bảo mật | Review công thức, sơ đồ trạng thái, luồng lỗi, tính toàn vẹn | Checklist review, sơ đồ và quyết định chấp thuận |
| Mã nguồn | Thiết kế, coding standard và tiêu chí thành phần | Review code, phân tích tĩnh, unit test | Diff, kết quả phân tích, unit test report |
| API tích hợp | API contract, yêu cầu chức năng và quy tắc dữ liệu | Kiểm tra request/response, trạng thái lỗi, dữ liệu biên | Bộ test API, log, contract check |
| Hệ thống hoàn chỉnh | Yêu cầu chức năng/phi chức năng | System test, kiểm thử hiệu năng và bảo mật theo yêu cầu | Kết quả thực thi, đo lường, defect report |
| Cấu hình triển khai | Baseline cấu hình, yêu cầu quyền truy cập, thông số vận hành | Đối chiếu môi trường, phân quyền, biến cấu hình | Danh sách phiên bản, cấu hình đã kiểm tra, nhật ký triển khai |

Ví dụ, review tài liệu yêu cầu giúp phát hiện một công thức thiếu điều kiện làm tròn **trước khi viết mã**. Đây là hoạt động xác minh chất lượng một sản phẩm công việc trung gian. Nếu tài liệu chỉ mơ hồ chứ chưa có kết quả kỳ vọng xác định, cần làm rõ yêu cầu trước khi kết luận bản triển khai đúng/sai.

## 5. Quy trình verification có thể áp dụng

Một quy trình gọn nhưng có truy vết gồm bảy bước:

### Bước 1 – Chốt đối tượng, phiên bản và phạm vi

Ghi rõ thành phần/luồng cần đánh giá, mã build, commit, cấu hình và môi trường. Xác minh một API của build cũ không tự chứng minh bản phát hành mới có cùng hành vi.

Ví dụ: “API **POST /checkout/quote**, build **2.4.1**, môi trường staging với bộ dữ liệu giảm giá đã chuẩn bị”.

### Bước 2 – Chọn đúng phiên bản đặc tả

Lấy các yêu cầu đã được chấp thuận và có hiệu lực cho đối tượng đang kiểm tra. Kiểm tra xem yêu cầu có bị thay đổi, xung đột hay thiếu thông số quan trọng không.

Nếu yêu cầu nói “giảm 10% tổng đơn” nhưng không nói tổng đơn có bao gồm phí giao hay không, **đừng tự đặt expected result rồi kết luận sản phẩm sai**. Hãy ghi vấn đề cần làm rõ, thống nhất cách hiểu và cập nhật căn cứ có kiểm soát thay đổi.

### Bước 3 – Tách yêu cầu thành điều kiện có thể kiểm tra

Biến từng quy tắc thành mệnh đề rõ ràng: dữ liệu nào, giới hạn nào, trạng thái nào và kết quả nào. Với “giảm tối đa 100.000đ”, tối thiểu phải xét mức **dưới, đúng và vượt** ngưỡng để nhận diện sai biên.

Đối với yêu cầu phi chức năng, cần xác định đơn vị đo, công cụ, khối lượng tải, cấu hình, khoảng đo và ngưỡng đạt.

### Bước 4 – Chọn phương pháp và thiết kế bằng chứng

Chọn review, phân tích tĩnh, kiểm thử động, đo lường hoặc kết hợp. Xác định trước nguồn **test oracle** (đặc tả đã duyệt, hợp đồng API, phép tính độc lập, quy định được chấp nhận), test data, trạng thái đầu vào và cách lưu actual result.

Thiết kế ca thử giúp **phân biệt triển khai đúng và sai**; không chỉ chọn các dữ liệu dễ chạy.

### Bước 5 – Thực hiện trong điều kiện được kiểm soát

Chuẩn bị tài khoản, dữ liệu, thời gian hệ thống, phụ thuộc dịch vụ và bộ cấu hình. Thực hiện kiểm tra, ghi expected và actual, log, ảnh chụp hoặc dữ liệu đo.

Chạy lại một phép kiểm tra trong các điều kiện khác mà không ghi nhận thay đổi có thể khiến kết quả không thể so sánh.

### Bước 6 – Đánh giá sự phù hợp, phân loại sai lệch

Đối chiếu actual với expected cho từng tiêu chí. Một kết quả test báo fail có thể do **defect sản phẩm**, nhưng cũng có thể xuất phát từ **test oracle**, script, dữ liệu hoặc môi trường không hợp lệ. Cần điều tra trước khi gán trách nhiệm.

Nên phân biệt:

- **Đạt:** có bằng chứng phù hợp với tiêu chí **trong phạm vi và điều kiện đã kiểm tra**.
- **Không đạt:** có bằng chứng sai lệch so với tiêu chí áp dụng.
- **Bị chặn/chưa thể kết luận:** thiếu dữ liệu, môi trường hỏng, yêu cầu mơ hồ hoặc chưa thực thi.
- **Chưa kiểm tra:** ngoài phạm vi thực hiện; không được tự tính là đạt.

### Bước 7 – Ghi kết luận kèm giới hạn và truy vết

Liên kết từng yêu cầu tới review/test/đo lường và kết quả. Báo cáo cả số ca đạt, chưa đạt, bị chặn, rủi ro chưa bao phủ và defect liên quan.

Một kết luận đúng phạm vi: “**R-F01 và R-F04 đã được xác minh bằng T01 trên build 2.4.1 trong staging; T01 đạt. Chưa xác minh đường đi thanh toán thật ở production.**”

Không nên khẳng định “sản phẩm đã được xác minh hoàn toàn” chỉ vì một nhóm ca kiểm thử đã pass.

## 6. Tình huống xuyên suốt: xác minh chức năng báo giá có mã giảm giá

Giả sử hệ thống bán hàng có endpoint báo giá khi thanh toán. Nhóm thống nhất đặc tả được đánh mã yêu cầu như sau:

| Mã yêu cầu | Đặc tả đã chốt | Tiêu chí có thể đối chiếu |
|---|---|---|
| **R-F01** | Với mã **SAVE10** hợp lệ, giảm 10% trên **tiền hàng** | Khoản giảm trước khi xét trần bằng 10% của tiền hàng theo quy tắc làm tròn |
| **R-F02** | Khoản giảm không vượt **100.000đ** | Khoản giảm là giá trị nhỏ hơn giữa 10% sau làm tròn và 100.000đ |
| **R-F03** | Tiền được biểu diễn bằng **đồng nguyên**; phần lẻ của khoản giảm được **làm tròn xuống** | Với dữ liệu tạo phần thập phân, kết quả không bị làm tròn lên |
| **R-F04** | Không giảm giá trên **phí vận chuyển**; phí được cộng sau giảm | Tổng thanh toán = tiền hàng − giảm giá + phí vận chuyển |
| **R-F05** | Mã không hợp lệ nếu thời điểm kiểm tra theo **UTC lớn hơn hoặc bằng** thời điểm hết hạn ghi theo UTC | Mã hết hạn không tạo khoản giảm, trả thông tin trạng thái phù hợp |
| **R-NF01** | Với 100 yêu cầu/giây liên tục trong 5 phút trên môi trường hiệu năng đã thống nhất, **p95 latency ≤ 2 giây** | Đo từ client, có dữ liệu thử đại diện, báo cáo mẫu và cấu hình |

Các quy tắc trên là **giả định đặc tả của bài tập**, không phải chính sách chung cho mọi website bán hàng. Hệ thống thật còn cần quy định về thuế, số tiền âm, nhiều ưu đãi đồng thời, tính hợp lệ của tài khoản, làm tròn xuyên dịch vụ và các trường hợp khác.

### 6.1. Xây dựng test oracle trước khi chạy

Với mã hợp lệ, kỳ vọng được tính độc lập:

~~~text
raw_discount = floor(tien_hang * 10 / 100)
discount     = min(raw_discount, 100000)
total        = tien_hang - discount + phi_van_chuyen
~~~

Với mã hết hạn, **discount = 0**; các quy tắc tính tổng còn lại giữ nguyên. Tất cả giá trị sử dụng đơn vị đồng nguyên.

Điều kiện tiền đề cho những ca kiểm tra tính tiền: dữ liệu giỏ hàng đã hợp lệ, mã thực sự được hệ thống chấp nhận, không có khuyến mãi hoặc thuế/phí bổ sung, phiên bản quy tắc khớp đặc tả đã chốt.

### 6.2. Thiết kế test case và expected result

| Test ID | Tiền hàng | Phí vận chuyển | Điều kiện mã | Expected discount | Expected total | Yêu cầu trọng tâm |
|---|---:|---:|---|---:|---:|---|
| **T01** | 800.000đ | 30.000đ | SAVE10 hợp lệ | 80.000đ | **750.000đ** | R-F01, R-F04 |
| **T02** | 1.500.000đ | 30.000đ | SAVE10 hợp lệ | 100.000đ | **1.430.000đ** | R-F02, R-F04 |
| **T03** | 1.000.000đ | 30.000đ | SAVE10 hợp lệ | 100.000đ | **930.000đ** | R-F02 tại ngưỡng |
| **T04** | 999.999đ | 1đ | SAVE10 hợp lệ | 99.999đ | **900.001đ** | R-F03, R-F04 |
| **T05** | 800.000đ | 30.000đ | Thời điểm kiểm tra **bằng** thời điểm hết hạn | 0đ | **830.000đ** | R-F05 tại biên |
| **T06** | 800.000đ | 30.000đ | Trước thời điểm hết hạn một giây (UTC) | 80.000đ | **750.000đ** | R-F05 trước biên |

Phép tính của T04: **floor(999.999 × 0,1) = 99.999**, nên **999.999 − 99.999 + 1 = 900.001đ**. T03 kiểm tra đúng giá trị tại ngưỡng, T02 kiểm tra trần giảm khi vượt ngưỡng.

Đối với T05–T06, phải **đóng băng thời gian** bằng đồng hồ giả lập hoặc cấu hình có kiểm soát, và chốt rõ cách truyền timestamp UTC. Nếu dựa vào đồng hồ chạy thật lúc thực thi, ca biên thời gian dễ không ổn định và khó tái hiện.

R-NF01 cần một phép kiểm tra hiệu năng riêng (ví dụ **T07**) với công cụ sinh tải và phép đo phù hợp: chạy 100 yêu cầu/giây trong 5 phút trên cấu hình đã thống nhất, báo cáo p95 và các lỗi request. **Đạt ngưỡng trong điều kiện này không suy ra khả năng đáp ứng mọi mức tải hoặc môi trường khác.**

### 6.3. Tại sao cần chọn dữ liệu có khả năng bộc lộ sai?

Giả sử code nhầm tính giảm trên cả phí vận chuyển:

~~~python
def tinh_bao_gia_loi(tien_hang: int, phi_van_chuyen: int) -> int:
    # Defect: cộng cả phí vào cơ sở tính giảm.
    giam_gia = min((tien_hang + phi_van_chuyen) * 10 // 100, 100_000)
    return tien_hang - giam_gia + phi_van_chuyen
~~~

Với T01, code sai tính giảm **83.000đ**, trả **747.000đ** thay vì 750.000đ nên test có thể phát hiện failure. Nhưng với **phí vận chuyển bằng 0**, cả công thức sai lẫn đúng cho kết quả giống nhau. Với T02, cả hai công thức đều chạm trần 100.000đ, vì vậy test **vẫn pass dù defect còn tồn tại**.

Kết luận: test case cần phân biệt được **hành vi mong đợi** với các **cách triển khai sai có thể xảy ra**. Số lượng test pass lớn không bảo đảm hệ thống không có defect.

### 6.4. Unit test minh họa việc đối chiếu với đặc tả

Phiên bản logic đúng, với giả định mã đã được kiểm tra hợp lệ:

~~~python
def tinh_bao_gia(tien_hang: int, phi_van_chuyen: int) -> tuple[int, int]:
    # Đầu vào là số đồng nguyên không âm; mã SAVE10 đã hợp lệ.
    giam_gia = min(tien_hang * 10 // 100, 100_000)
    tong_thanh_toan = tien_hang - giam_gia + phi_van_chuyen
    return giam_gia, tong_thanh_toan


def test_giam_chi_tinh_tren_tien_hang():
    assert tinh_bao_gia(800_000, 30_000) == (80_000, 750_000)


def test_muc_tran():
    assert tinh_bao_gia(1_500_000, 30_000) == (100_000, 1_430_000)


def test_tai_nguong_tran():
    assert tinh_bao_gia(1_000_000, 30_000) == (100_000, 930_000)


def test_lam_tron_xuong():
    assert tinh_bao_gia(999_999, 1) == (99_999, 900_001)
~~~

Các assertion lấy expected result từ **yêu cầu đã duyệt và phép tính độc lập**. Không nên viết expected bằng cách gọi chính hàm đang kiểm thử vì sẽ chỉ lặp lại logic của phần mềm.

Unit test này xác minh **logic thành phần trong phạm vi giả định**, chưa xác minh toàn bộ nghiệp vụ: tính hợp lệ của SAVE10, thời điểm hết hạn, response của API, ghi tiền xuống database, giao tiếp với dịch vụ vận chuyển và bảo đảm giao dịch không trùng phải được kiểm tra bằng các phương pháp phù hợp khác.

### 6.5. Xác minh cả tài liệu thiết kế và API contract

Không nhất thiết phải chạy ứng dụng mới xác minh được yêu cầu:

- **Review thiết kế:** đối chiếu sơ đồ tính tiền với R-F01–R-F04; bảo đảm phí vận chuyển chỉ cộng vào tổng **sau** khi áp dụng giảm giá.
- **Review mã:** kiểm tra trực tiếp thứ tự thao tác, phép chia số nguyên, giới hạn trần và cách quản lý dữ liệu tiền tệ.
- **Kiểm tra API:** gửi request có dữ liệu tương đương T01, đối chiếu các trường **discount**, **shippingFee**, **total**, trạng thái mã và kiểu dữ liệu với hợp đồng API.
- **Kiểm tra xuyên dịch vụ:** đối chiếu số tiền UI hiển thị, API trả về, đơn hàng lưu trong database và số tiền đưa sang thanh toán. Mỗi thành phần có thể đúng riêng lẻ nhưng ánh xạ dữ liệu giữa chúng có thể sai.
- **Đo hiệu năng:** dùng phương pháp và điều kiện đã định ở R-NF01, lưu p95 kèm số mẫu, tỷ lệ lỗi và thông tin môi trường.

Verification có thể dựa trên **nhiều lớp bằng chứng**, nhất là với các quy tắc liên quan tiền, dữ liệu cá nhân, quyền truy cập hoặc yêu cầu pháp lý.

## 7. Truy vết: làm sao biết yêu cầu nào đã được xác minh?

**Requirements Traceability Matrix (RTM)** liên kết yêu cầu với hoạt động xác minh, kết quả và defect. Một ví dụ đơn giản:

| Requirement ID | Bằng chứng hoặc phép kiểm tra | Kết quả giả định | Nhận xét |
|---|---|---|---|
| R-F01 | Review công thức; T01 | Đạt | Bao phủ giảm 10% trong trường hợp thông thường |
| R-F02 | T02, T03 | Đạt | Đã xét tại/vượt mức trần |
| R-F03 | T04 | Đạt | Đã xét trường hợp làm tròn xuống |
| R-F04 | T01, T02, T04 | **Không đạt** nếu bản build tính cả phí | Cần liên kết defect và xác nhận lại sau sửa |
| R-F05 | T05, T06 | Bị chặn nếu chưa điều khiển được đồng hồ | Chưa đủ bằng chứng kết luận |
| R-NF01 | T07 đo tải | Chưa chạy | Chưa kết luận về hiệu năng |

**Các trạng thái trong bảng chỉ là ví dụ minh họa**, không phải kết quả của một hệ thống đã được chạy thử. Trong dự án thực, mỗi dòng cần trỏ tới test run/review/report có phiên bản và thời gian thực hiện cụ thể.

### 7.1. Tính bao phủ yêu cầu có ý nghĩa gì?

Một cách tính tham khảo:

~~~text
ty_le_yeu_cau_co_bang_chung =
    so_yeu_cau_co_it_nhat_mot_bang_chung_hop_le
    / tong_so_yeu_cau_trong_pham_vi * 100%
~~~

Nhưng **có liên kết test** chưa chắc **đã kiểm tra đủ**. Một yêu cầu có nhiều nhánh, điều kiện biên và rủi ro có thể cần nhiều hoạt động xác minh khác nhau. Tỷ lệ có test cao cũng không đồng nghĩa tỷ lệ **đã đạt** cao: trường hợp fail, blocked hoặc not run phải được báo cáo rõ.

Đối với tính năng quan trọng, nên thêm chiều **rủi ro × điều kiện kiểm tra × trạng thái thực thi**. Ví dụ: R-F04 liên quan trực tiếp đến tiền khách hàng; thiếu ca thử với phí vận chuyển dương là lỗ hổng nghiêm trọng hơn thiếu một test ít ảnh hưởng về cách hiển thị nhãn.

### 7.2. Mức bao phủ nào là đủ?

Không có một con số áp dụng chung cho mọi dự án. Nhóm có thể dựa trên:

1. Mức quan trọng và mức độ rủi ro của yêu cầu.
2. Tính phức tạp, điều kiện biên, trạng thái, tích hợp và mức độ thay đổi.
3. Yêu cầu hợp đồng, pháp lý hoặc tiêu chuẩn bắt buộc.
4. Bằng chứng hiện có, defect còn mở và khả năng phát hiện lỗi trong vận hành.
5. Chi phí và lợi ích của kiểm tra bổ sung, cùng rủi ro còn lại mà bên có thẩm quyền chấp nhận.

Khi cần ra quyết định phát hành, trình bày **yêu cầu nào đã đạt**, **trường hợp nào chưa chạy**, **sai lệch nào còn tồn tại** và **ảnh hưởng có thể xảy ra**, thay vì chỉ nêu tổng số test pass.

## 8. Khi đối chiếu không khớp: xử lý sai lệch

Nếu T01 trả về 747.000đ thay vì 750.000đ, kết luận trước tiên là:

> “Trong điều kiện T01, hành vi của bản build được thử **không phù hợp R-F01/R-F04**; expected 750.000đ, actual 747.000đ.”

Chưa đủ bằng chứng để kết luận ngay nguyên nhân là một dòng code nhất định. Nên tiến hành:

1. **Xác minh yêu cầu:** đặc tả đúng phiên bản và không mâu thuẫn; expected 750.000đ đã được xác nhận.
2. **Kiểm tra môi trường/dữ liệu:** đúng loại mã, đúng giỏ hàng, đúng phí, không có ưu đãi khác, đúng build.
3. **Tái hiện:** chạy lại với dữ liệu đã ghi; thử thêm biến thể chỉ thay đổi phí vận chuyển.
4. **Thu thập actual:** request/response, trạng thái lưu trữ, timestamp, log, mã test và bối cảnh tái hiện.
5. **Ghi defect:** mô tả quan sát và ảnh hưởng; phân biệt nguyên nhân nghi vấn với nguyên nhân đã được xác minh.
6. **Sửa và xác nhận:** review bản sửa, chạy lại T01 (re-test/confirmation test) và những test có nguy cơ bị ảnh hưởng (regression test).

### 8.1. Mẫu báo cáo phù hợp

| Trường | Giá trị minh họa |
|---|---|
| Title | SAVE10 tính giảm trên cả phí vận chuyển, làm tổng thanh toán thấp hơn đặc tả |
| Requirement | R-F01, R-F04 |
| Build/môi trường | Ghi đúng ID build, cấu hình và môi trường thực tế |
| Điều kiện | SAVE10 hợp lệ; tiền hàng 800.000đ; phí vận chuyển 30.000đ; không có ưu đãi khác |
| Bước tái hiện | Tạo giỏ hàng → áp mã → lấy báo giá qua API hoặc UI |
| Expected | Giảm 80.000đ; tổng thanh toán 750.000đ |
| Actual | Giảm 83.000đ; tổng thanh toán 747.000đ |
| Bằng chứng | Request/response đã ẩn thông tin nhạy cảm, log và test run |
| Tác động | Nguy cơ tính sai tiền trên đơn hàng có phí vận chuyển dương |
| Trạng thái | Mới ghi nhận, chờ phân tích và xử lý theo quy trình |

**Không đưa mật khẩu, token, thông tin thanh toán hoặc dữ liệu cá nhân thô vào báo cáo lỗi.** Nếu chưa có quyền xem mã, hãy ghi “nghi vấn sai cơ sở tính giảm giá” thay vì khẳng định nguyên nhân.

### 8.2. Error, defect, failure trong hoạt động xác minh

- **Error:** người triển khai hiểu nhầm quy tắc “giảm trên tiền hàng”.
- **Defect:** công thức trong mã cộng phí vận chuyển vào cơ sở tính giảm.
- **Failure:** lúc thực thi T01, phần mềm trả 747.000đ thay vì 750.000đ.

Verification bằng review có thể phát hiện **defect** trước khi chạy phần mềm; verification bằng test động có thể quan sát **failure**, qua đó cung cấp chứng cứ để điều tra defect. Không tìm thấy failure trong các test đã chạy **không chứng minh không có defect**.

## 9. Các điểm dễ sai trong verification

### 9.1. Đặc tả thiếu hoặc mâu thuẫn

Hai người đọc cùng câu “mã hết hạn cuối ngày” có thể hiểu khác múi giờ, cách tính 23:59:59 hoặc điều kiện tại đúng thời điểm hết hạn. Khi chưa có quy tắc rõ, kết quả test **khó có oracle đáng tin cậy**. Việc đúng nên làm là nêu câu hỏi, yêu cầu xác nhận, cập nhật đặc tả rồi mới xác minh hành vi tương ứng.

### 9.2. Đặc tả sai nhu cầu thực tế

Verification có thể hoàn toàn đạt so với một đặc tả không giải quyết đúng nhu cầu người dùng. Ví dụ, đặc tả cho phép mã giảm giá nhưng không hiển thị phần tiền giảm rõ ràng; phần mềm làm đúng mọi quy tắc tính tiền nhưng người dùng vẫn không hiểu số tiền cần thanh toán. Cần **validation** để đánh giá mức đáp ứng mục đích sử dụng.

### 9.3. Expected result bị lấy từ chính phần mềm

Nếu người kiểm thử lấy kết quả 747.000đ của bản build đang chạy và dùng làm expected cho những test tiếp theo, mọi test có thể pass dù công thức sai. Hãy tính expected từ quy tắc đã duyệt, nguồn độc lập hoặc kết quả đã được kiểm chứng.

### 9.4. Dữ liệu chỉ kiểm tra đường đi thuận lợi

Một ca thử phí giao bằng 0 không phân biệt được công thức tính giảm đúng và sai. Cần dữ liệu biên, đầu vào không hợp lệ, trạng thái trước/sau, retry, cạnh tranh đồng thời và các tổ hợp điều kiện có nguy cơ cao.

### 9.5. Bỏ qua môi trường, phiên bản và cấu hình

Kết quả test trên môi trường có dữ liệu giả lập, quyền cấp quá rộng hoặc dịch vụ phụ thuộc bị thay thế bằng mock có thể không phản ánh hành vi tích hợp thực tế. Phải ghi rõ bối cảnh và giới hạn suy luận.

### 9.6. Đánh đồng “đã kiểm tra” với “đạt”

Một yêu cầu có test case chưa chạy chỉ có **kế hoạch kiểm tra**, chưa có bằng chứng thực thi. Test bị blocked, skipped hoặc failed cần trạng thái riêng. Đối với review, cũng cần biết review đã hoàn thành, còn issue nào mở và tiêu chí nào chưa được chứng minh.

### 9.7. Tin rằng tự động hóa luôn đủ

Automation giúp lặp lại việc đối chiếu nhanh và nhất quán, nhưng test script vẫn có thể sai oracle, bỏ sót rủi ro hoặc trở nên không ổn định do dữ liệu/thời gian. Review, thử nghiệm thủ công có mục tiêu và kiểm tra tự động cần phối hợp theo đặc tính của đối tượng.

## 10. Verification theo rủi ro và quyết định phát hành

Với thanh toán, một vi phạm công thức tính tiền có thể ảnh hưởng trực tiếp đến tiền và dữ liệu đối soát. Nhóm có thể yêu cầu **bằng chứng ở nhiều cấp độ**: review quy tắc, unit test, integration test và system test xuyên suốt UI/API/đơn hàng. Với nhãn trang trí không quan trọng, số tầng kiểm tra có thể ít hơn.

| Rủi ro | Hoạt động verification nên ưu tiên | Bằng chứng cần giữ |
|---|---|---|
| Tính sai tổng tiền | Review công thức và test biên, có/không có phí, trần giảm | Test oracle, unit/integration results, số tiền thực tế |
| Xử lý mã hết hạn sai | Review quy tắc thời gian và test trước/tại/sau thời điểm hết hạn | Timestamp UTC, cấu hình đồng hồ, response |
| Ghi giao dịch trùng do retry | Review idempotency, test retry và concurrency | Định danh giao dịch, trạng thái bền vững, log |
| Truy cập trái quyền | Kiểm tra phân quyền theo yêu cầu và test tích hợp | Ma trận role–permission, kết quả từ chối/truy cập |
| Hiệu năng không đạt | Tải đo theo đặc tả với dữ liệu đại diện | p95, tỷ lệ lỗi, thông lượng và cấu hình môi trường |

**Severity** diễn tả mức ảnh hưởng nếu sai lệch xảy ra; **priority** diễn tả thứ tự cần xử lý trong tình huống hiện tại. Xác minh tìm bằng chứng tuân thủ, nhưng **quyết định chấp nhận rủi ro** thuộc người có thẩm quyền phát hành theo chính sách dự án.

Một điều kiện đầu ra (exit criterion) hữu ích có thể là: các yêu cầu ảnh hưởng tiền và quyền truy cập đã được xác minh bằng các phép kiểm tra ưu tiên cao; không còn sai lệch nghiêm trọng chưa được giải quyết hoặc chấp nhận chính thức; các test bị chặn và rủi ro còn lại được nêu rõ.

Không thể kết luận “đã chứng minh sản phẩm không có lỗi” từ một đợt verification. Bằng chứng luôn có **phạm vi, điều kiện và độ tin cậy** nhất định.

## 11. Bài tập vận dụng

### Bài 1 – Nhận diện verification hay validation

Phân loại mục tiêu chính của từng hoạt động:

1. Review thiết kế để đối chiếu với yêu cầu “mỗi giao dịch được ghi nhận tối đa một lần”.
2. Cho người dùng thử tính năng báo giá và hỏi mức dễ hiểu, hữu ích trong công việc thực tế.
3. Chạy API với 800.000đ tiền hàng, 30.000đ phí giao và đối chiếu tổng 750.000đ với R-F01/R-F04.
4. Đối chiếu cấu hình quyền triển khai với ma trận phân quyền đã duyệt.
5. Kiểm tra xem chính sách yêu cầu khách hàng phải gọi điện hủy đơn có phù hợp với nhu cầu sử dụng hay không.

**Đáp án tham khảo:** (1) verification bằng review; (2) validation theo nhu cầu sử dụng; (3) verification bằng kiểm thử động; (4) verification cấu hình; (5) validation. Một hoạt động có thể phục vụ cả hai mục tiêu nếu đồng thời đánh giá sự tuân thủ yêu cầu và tính phù hợp mục đích sử dụng.

### Bài 2 – Biến yêu cầu mơ hồ thành có thể xác minh

Đặc tả ghi: **“Trang báo giá phản hồi nhanh và mã giảm giá áp dụng chính xác.”**

Hãy nêu ít nhất ba thông tin cần làm rõ để thiết kế verification.

**Gợi ý:** cần nêu công thức và cơ sở giảm giá, giới hạn giảm, quy tắc làm tròn, điều kiện mã hợp lệ, thời gian phản hồi tối đa hoặc percentile, tải đo, cấu hình môi trường và dữ liệu mẫu. Sau đó viết acceptance criteria có expected cụ thể.

### Bài 3 – Thiết kế test biên

Đặc tả R-F02 quy định giảm 10% tối đa 100.000đ. Với phí vận chuyển 30.000đ và mã hợp lệ, hãy tính tổng tiền của giỏ hàng **999.990đ**, **1.000.000đ** và **1.000.010đ**.

| Tiền hàng | Mức giảm kỳ vọng | Tổng phải trả |
|---|---:|---:|
| 999.990đ | 99.999đ | **929.991đ** |
| 1.000.000đ | 100.000đ | **930.000đ** |
| 1.000.010đ | 100.000đ | **930.010đ** |

Các giá trị nằm hai bên ngưỡng giúp phát hiện lỗi áp trần và điều kiện biên. Tuy nhiên, cần thêm ca có phí vận chuyển dương khi chưa chạm trần để phát hiện trường hợp giảm nhầm phí.

### Bài 4 – Đánh giá bằng chứng chưa đủ

Một nhóm báo cáo: “**100% yêu cầu đã có test case, toàn bộ kiểm thử thành công, sản phẩm đã verified.**” Hỏi thêm thông tin nào trước khi chấp nhận kết luận?

**Gợi ý:** phải biết yêu cầu dùng phiên bản nào, test nào đã thực sự chạy, môi trường/build, dữ liệu và các trường hợp biên, chất lượng oracle, các test bị skipped/blocked, defect còn mở, phạm vi phi chức năng và rủi ro chưa bao phủ. **100% yêu cầu liên kết với test không đồng nghĩa 100% điều kiện/rủi ro đã được xác minh thành công.**

### Bài 5 – Lập ma trận truy vết đơn giản

Một dịch vụ đăng nhập có ba yêu cầu: (A) đúng mật khẩu thì nhận token, (B) sai mật khẩu không nhận token, (C) tài khoản bị khóa không thể đăng nhập. Hãy viết ít nhất một test case cho mỗi yêu cầu, có tiền điều kiện, thao tác, expected và liên kết yêu cầu.

**Một cách trả lời:** A → tài khoản hoạt động, nhập mật khẩu đúng → nhận token hợp lệ; B → tài khoản hoạt động, nhập mật khẩu sai → không nhận token, phản hồi lỗi được quy định; C → tài khoản ở trạng thái khóa, nhập mật khẩu đúng → bị từ chối theo đặc tả. Khi làm thật, cần xác định thêm giới hạn tốc độ, quản lý token, thông báo bảo mật và trạng thái sau khi mở khóa.

## 12. Checklist áp dụng trong dự án

- [ ] Đã xác định chính xác **đối tượng, phiên bản và môi trường** của hoạt động xác minh.
- [ ] Yêu cầu đối chiếu đã được chốt, có nguồn và phiên bản; những điểm mơ hồ đã được làm rõ.
- [ ] Có test oracle hoặc tiêu chí định lượng đáng tin cậy cho từng điều kiện.
- [ ] Đã chọn phương pháp phù hợp: review, phân tích tĩnh, kiểm thử động, đo lường hoặc phối hợp.
- [ ] Dữ liệu thử bao phủ luồng chính, biên, sai đầu vào, trạng thái và rủi ro quan trọng.
- [ ] Có bằng chứng expected–actual và kết quả review/test với khả năng tái hiện.
- [ ] Có truy vết từ yêu cầu đến hoạt động xác minh và kết quả thực tế.
- [ ] Phân biệt rõ **pass**, **fail**, **blocked** và **not run**.
- [ ] Sai lệch có báo cáo defect và mức ảnh hưởng; sửa xong có kiểm tra xác nhận và hồi quy.
- [ ] Kết luận ghi rõ **phạm vi đã chứng minh**, vùng chưa đánh giá và rủi ro còn lại.

## 13. Ghi nhớ

**Verification là xác nhận bằng bằng chứng rằng các yêu cầu đã chỉ định được đáp ứng.** Muốn xác minh có giá trị, phải có **căn cứ đủ rõ**, **đối tượng và điều kiện xác định**, **phương pháp phù hợp**, **kết quả có thể đối chiếu** và **truy vết tới từng yêu cầu**.

Xác minh có thể diễn ra từ review đặc tả, thiết kế và mã nguồn đến chạy test và đo đặc tính hệ thống. **Verification** trả lời “làm đúng theo yêu cầu chưa?”, còn **validation** trả lời “giải pháp có đáp ứng nhu cầu sử dụng thực tế không?”. Cần cả hai góc nhìn để tránh vừa làm sai đặc tả, vừa xây dựng chính xác một sản phẩm mà người dùng không cần.

Kết quả xác minh tốt luôn có giới hạn được nêu trung thực: **đúng những yêu cầu nào, trong điều kiện nào, bằng bằng chứng nào và còn rủi ro gì**. Đây là nền tảng để thiết kế kiểm thử, lựa chọn thủ công/tự động, đánh giá mức bao phủ và quyết định chất lượng dựa trên rủi ro.
