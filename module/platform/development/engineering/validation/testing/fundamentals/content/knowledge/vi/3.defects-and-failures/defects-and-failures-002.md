# Nguyên nhân gốc và chuỗi dẫn từ sai sót đến lỗi quan sát được

**Chương:** Sai sót và khiếm khuyết  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **error (sai sót)**, **defect/fault/bug (khiếm khuyết)**, **failure (sự sai hỏng biểu hiện khi thực thi)**, **triệu chứng** và **nguyên nhân gốc**.
2. Mô tả chuỗi nhân quả từ sai sót trong phân tích, thiết kế, triển khai hoặc cấu hình đến failure mà người dùng hay hệ thống giám sát quan sát được; giải thích vì sao chuỗi này không phải lúc nào cũng xảy ra.
3. Xác định **điều kiện kích hoạt**, **đường lan truyền lỗi**, **tác động** và **bằng chứng** trong một tình huống kiểm thử.
4. Thực hiện quy trình điều tra nguyên nhân gốc có căn cứ, sử dụng dòng thời gian sự kiện, giả thuyết nhân quả và phương pháp **5 Whys** mà không quy lỗi đơn giản cho một cá nhân.
5. Chuyển kết quả điều tra thành test case, kiểm thử hồi quy, hành động khắc phục, phòng ngừa và giám sát sau phát hành.

## 1. Bắt đầu từ một kết quả sai, truy ngược điều gì đã xảy ra

Một cửa hàng trực tuyến quy định: **giỏ hàng có tiền hàng từ 200.000 đồng trở lên** được áp dụng mã giảm giá 10%. Với giỏ hàng đúng 200.000 đồng, trang thanh toán lại thông báo không đủ điều kiện, mặc dù những giỏ hàng 250.000 đồng vẫn được giảm giá.

Người mua chỉ thấy **kết quả sai**: ưu đãi không xuất hiện. Người kiểm thử cần lần theo các câu hỏi:

- Hệ thống đã nhận dữ liệu gì và kết quả thực tế khác kết quả mong đợi ở đâu?
- Có điều kiện nào khiến kết quả sai chỉ xuất hiện ở đúng ngưỡng 200.000 đồng?
- Quy tắc tính giảm giá đang được triển khai thế nào?
- Ai hoặc điều gì đã tạo ra khiếm khuyết trong yêu cầu, mã nguồn hay cấu hình?
- Vì sao các hàng rào như làm rõ yêu cầu, review và test case trước đó không phát hiện ra?
- Cần sửa gì ngay để phục hồi chức năng, và cần đổi gì trong quy trình để hạn chế tái diễn?

Những câu hỏi này dẫn tới ba lớp phân tích khác nhau: **hiện tượng quan sát được**, **cơ chế kỹ thuật trực tiếp** và **nguyên nhân sâu hơn khiến cơ chế đó tồn tại và thoát khỏi sự phát hiện**.

> Kiểm thử không dừng ở việc ghi “Actual khác Expected”. Điều tra có giá trị cần tìm ra điều kiện làm sai lệch xuất hiện, phân biệt bằng chứng với giả thuyết và giúp nhóm chọn biện pháp sửa chữa cùng phòng ngừa phù hợp.

## 2. Bộ khái niệm nền tảng: error, defect, failure và root cause

### 2.1. Bốn khái niệm phải tách biệt

| Khái niệm | Bản chất | Xuất hiện ở đâu? | Minh họa với mã giảm giá |
|---|---|---|---|
| **Error — sai sót** | Hành động, phán đoán hoặc cách hiểu của con người dẫn tới kết quả không đúng; có thể xảy ra khi phân tích yêu cầu, thiết kế, lập trình, kiểm thử, triển khai. | Trong hoạt động và quyết định của con người. | Người viết mã hiểu “từ 200.000đ” thành “lớn hơn 200.000đ”. |
| **Defect / fault / bug — khiếm khuyết** | Sai lệch nằm trong một tạo phẩm: tài liệu yêu cầu, thiết kế, mã nguồn, test case, script triển khai hoặc cấu hình. | Trong sản phẩm hay tài liệu/cấu hình liên quan. | Điều kiện trong hàm là **subtotal > 200000** thay vì **subtotal >= 200000**. |
| **Failure — sự sai hỏng khi thực thi** | Hệ thống hoặc thành phần không cung cấp hành vi/kết quả đúng như mong đợi trong một lần hoạt động cụ thể. | Khi thực thi, ở giao diện, API, dữ liệu đầu ra, trạng thái hoặc dịch vụ. | Giỏ hàng đúng 200.000đ bị từ chối áp dụng mã. |
| **Root cause — nguyên nhân gốc** | Điều kiện, quyết định hoặc yếu tố sâu hơn có quan hệ nhân quả với vấn đề và có thể can thiệp để ngăn vấn đề tương tự xuất hiện hoặc tái diễn. Có thể gồm nhiều yếu tố. | Trong thiết kế hệ thống, cách làm việc, quy trình, thông tin và điều kiện vận hành. | Quy tắc nghiệp vụ mơ hồ, thiếu ví dụ giá trị biên và thiếu kiểm tra điều kiện này trong test suite, **nếu điều tra xác nhận**. |

**Điểm cần nhớ:** Một failure không tự động cho biết ai đã mắc error, cũng không chứng minh một giả thuyết root cause cụ thể. Các liên hệ này phải được điều tra và đối chiếu bằng chứng.

Trong thực tế, thuật ngữ “lỗi” được dùng cho cả ba tầng. Khi viết tài liệu kiểm thử hoặc báo lỗi, nên nói rõ là **sai sót của con người**, **khiếm khuyết trong tạo phẩm** hay **hành vi sai khi chạy**, để tránh tranh luận lệch mục tiêu.

### 2.2. Triệu chứng, sự cố và nguyên nhân trực tiếp

Một số khái niệm liên quan:

- **Triệu chứng (symptom):** dấu hiệu nhìn thấy, chẳng hạn thông báo “mã không hợp lệ” hay tỷ lệ thanh toán thành công giảm. Triệu chứng có thể phản ánh một failure nhưng chưa đủ để biết vì sao.
- **Incident (sự cố vận hành):** sự kiện làm gián đoạn hoặc suy giảm chất lượng dịch vụ hay đe dọa gây gián đoạn; một incident có thể gồm nhiều failure và ảnh hưởng nhiều người dùng.
- **Nguyên nhân trực tiếp (proximate cause):** cơ chế gần nhất giải thích failure. Trong ví dụ trên, phép so sánh **>** loại trừ giá trị bằng ngưỡng.
- **Điều kiện kích hoạt (trigger):** đầu vào, trạng thái hoặc sự kiện cần có để defect biểu hiện; ở đây là giỏ hàng đúng **200.000đ** và mã giảm giá hợp lệ.
- **Yếu tố góp phần (contributing factor):** điều kiện làm lỗi dễ xuất hiện, khó phát hiện hoặc tăng tác động, chẳng hạn thiếu test giá trị biên, dữ liệu thử không đại diện, giám sát chưa có cảnh báo.

**Nguyên nhân trực tiếp** và **nguyên nhân gốc** có thể khác nhau. Sửa phép so sánh giúp khôi phục hành vi hiện tại; nếu nhóm vẫn viết yêu cầu mơ hồ và không kiểm tra giá trị biên, cùng một loại sai lệch có thể lặp lại ở chức năng khác.

### 2.3. Một error có luôn dẫn đến một failure không?

Không. Thường phải hội đủ nhiều điều kiện:

1. Một sai sót tạo ra khiếm khuyết có khả năng ảnh hưởng hành vi. Không phải mọi sai sót đều được đưa vào sản phẩm; có sai sót được phát hiện và sửa trước khi hoàn tất tạo phẩm.
2. Khiếm khuyết tồn tại tới thời điểm chạy hoặc được kích hoạt trong đánh giá có liên quan.
3. Dữ liệu, trạng thái, cấu hình hay sự kiện thực tế đi qua phần bị lỗi.
4. Sai lệch nội bộ **lan truyền** tới một kết quả hoặc dịch vụ quan sát được, thay vì được kiểm soát và xử lý đúng.

Một defect có thể tồn tại lâu mà chưa biểu hiện vì chưa có ai đi qua nhánh sai. Ngược lại, cùng một defect có thể gây nhiều failure khác nhau; một failure cũng có thể do **nhiều defect hoặc yếu tố bên ngoài** kết hợp, nên không phải lúc nào cũng có một chuỗi tuyến tính duy nhất.

## 3. Mô hình nhân quả: từ quyết định ban đầu đến tác động quan sát

~~~mermaid
flowchart TD
    A["Bối cảnh: yêu cầu, quy trình, kiến thức, áp lực thay đổi"] --> B["Error: hiểu sai hoặc thao tác sai"]
    B --> C["Defect: sai lệch trong tạo phẩm"]
    C --> D{"Điều kiện kích hoạt có xảy ra?"}
    D -- "Chưa" --> E["Defect tiềm ẩn, chưa biểu hiện"]
    D -- "Có" --> F["Trạng thái hoặc phép tính nội bộ sai"]
    F --> G{"Lỗi được chặn/xử lý đúng?"}
    G -- "Có" --> H["Không gây failure ở ranh giới quan sát"]
    G -- "Không" --> I["Failure: hành vi/kết quả sai"]
    I --> J["Tác động người dùng, dữ liệu hoặc dịch vụ"]
    J --> K["Phát hiện qua test, log, metric, phản hồi"]
    K --> L["Điều tra, sửa và phòng ngừa tái diễn"]
    L -. "Phản hồi cải tiến" .-> A
~~~

Sơ đồ chỉ mô tả **một đường đi điển hình**. Khi điều tra thực tế cần kiểm tra cả nhánh khác: lỗi cấu hình, thay đổi của dịch vụ phụ thuộc, dữ liệu bị hỏng, hành vi đồng thời, điều kiện tài nguyên hoặc giả định nghiệp vụ không phù hợp.

### 3.1. Chuỗi sự kiện và ranh giới quan sát

Xét hàm tính giảm giá đơn giản:

~~~python
def discount(subtotal):
    # Quy tắc đúng: áp dụng cho tổng tiền hàng từ 200_000đ.
    if subtotal > 200_000:  # Defect: loại nhầm giá trị đúng ngưỡng.
        return subtotal * 0.10
    return 0
~~~

Với **subtotal = 250.000đ**, nhánh sai vẫn trả kết quả đúng: không có failure từ defect này. Nhưng với **subtotal = 200.000đ**, hàm trả giảm giá **0đ**, trong khi theo quy tắc phải giảm **20.000đ**. Việc gọi hàm ở đúng ngưỡng **kích hoạt** defect và tạo failure ở kết quả tính toán.

Nếu giao diện cũng hiển thị kết quả sai và đơn hàng được ghi nhận với tổng tiền sai, sai lệch đã **lan truyền qua nhiều thành phần**. Nếu một lớp kiểm soát độc lập phát hiện tổng tiền không khớp và từ chối hoàn tất giao dịch một cách phù hợp, lỗi nội bộ có thể không thành sai lệch thanh toán; tuy nhiên hệ thống vẫn cần xử lý defect và đánh giá tác động do giao dịch bị từ chối.

**Không phát hiện failure trong một lần chạy không chứng minh defect không tồn tại.** Muốn tìm defect ở ví dụ này, phải chọn dữ liệu ngay dưới, đúng và ngay trên ranh giới.

### 3.2. Một tình huống khác: lỗi chỉ xuất hiện khi có tương tác

Trong hệ thống đặt lịch, hai người cùng đặt một khung giờ cho cùng một bác sĩ. Mỗi yêu cầu riêng lẻ đều hoạt động đúng; lỗi chỉ xuất hiện khi cả hai đọc trạng thái “còn trống” gần như đồng thời, rồi cùng lưu lịch.

- **Failure:** có hai lịch hẹn hợp lệ trùng bác sĩ và khung giờ.
- **Cơ chế trực tiếp có thể có:** thao tác kiểm tra còn trống và ghi lịch không bảo đảm tính nguyên tử.
- **Điều kiện kích hoạt:** hai yêu cầu cạnh tranh đúng khoảng thời gian cần thiết.
- **Defect tiềm năng:** thiếu ràng buộc dữ liệu, transaction hoặc cơ chế đồng bộ phù hợp.
- **Nguyên nhân gốc tiềm năng:** yêu cầu chưa nêu hành vi khi đặt đồng thời và thiết kế không xem xét cạnh tranh ghi; chỉ được kết luận sau khi kiểm chứng.

Lặp lại một test đơn người dùng 1.000 lần vẫn có thể không thấy failure. Trường hợp này cần kiểm thử đồng thời ở integration/system, xác minh trạng thái lưu trữ và hành vi phản hồi của từng yêu cầu.

### 3.3. Một failure không nhất thiết bắt đầu từ bug trong mã nguồn

Ví dụ, hệ thống chạy đúng theo thiết kế nhưng cấu hình production trỏ tới endpoint đã hết hiệu lực. Người dùng gặp failure khi gọi dịch vụ; khiếm khuyết có thể nằm ở **cấu hình hoặc quy trình triển khai**. Nếu dịch vụ bên ngoài ngừng đáp ứng, hệ thống có thể thất bại dù mã nguồn không vừa thay đổi. Vẫn cần hỏi:

- Theo cam kết chất lượng, hệ thống có phải xử lý timeout hoặc chuyển sang trạng thái dự phòng không?
- Cấu hình, hợp đồng tích hợp và kịch bản phục hồi có đáp ứng yêu cầu không?
- Phần nào là tác nhân bên ngoài; phần nào là điểm yếu có thể kiểm soát trong hệ thống?

Mục tiêu của điều tra là xác định cơ chế và cách giảm rủi ro, không nhất thiết phải tìm một dòng mã “sai” trong mọi sự cố.

## 4. Phân biệt ba câu hỏi khi điều tra

| Câu hỏi | Trọng tâm | Đầu ra nên có |
|---|---|---|
| **Điều gì đã xảy ra?** | Failure, người dùng bị ảnh hưởng, thời điểm, đầu vào, trạng thái, kết quả mong đợi/thực tế. | Mô tả quan sát và bằng chứng có thể tái hiện. |
| **Nó xảy ra bằng cách nào?** | Điểm sai lệch đầu tiên, điều kiện kích hoạt, đường đi dữ liệu, cơ chế lan truyền hoặc cách xử lý lỗi. | Giải thích kỹ thuật có thể kiểm chứng. |
| **Vì sao cơ chế ấy có thể hình thành và thoát khỏi kiểm soát?** | Yêu cầu, giả định, thiết kế, review, test, triển khai, cảnh báo, phối hợp công việc. | Giả thuyết nguyên nhân gốc đã kiểm chứng và hành động phòng ngừa khả thi. |

Không nên nhảy thẳng từ “khách bị tính sai tiền” sang “người viết mã thiếu cẩn thận”. Nhãn đó không giải thích điều kiện kích hoạt, không chứng minh quan hệ nhân quả và cũng không tạo ra hàng rào phòng ngừa ổn định.

### 4.1. Ba lớp thường gặp trong một kết luận RCA

**Lớp 1 — Symptom:** “Đơn hàng 200.000đ không được giảm giá”. Đây là điều quan sát được.

**Lớp 2 — Mechanism:** “Hàm so sánh tổng tiền hàng bằng toán tử **>** thay cho **>=**”. Có thể xác nhận bằng đọc mã và một phép thử kiểm soát.

**Lớp 3 — Underlying causes:** “Ví dụ chấp nhận không có giá trị đúng ngưỡng; bộ kiểm thử thiếu phân hoạch giá trị biên; review chỉ đối chiếu happy path”. Đây là **các giả thuyết cần kiểm tra** qua tài liệu yêu cầu, test suite và lịch sử review, không phải kết luận tự nhiên chỉ vì có lỗi.

Đôi khi không thể xác định một root cause duy nhất. Hãy báo cáo **những nguyên nhân được chứng thực**, yếu tố góp phần và mức độ chắc chắn; không ép mô hình đa nguyên nhân thành một câu trả lời đơn giản.

## 5. Quy trình điều tra nguyên nhân gốc có căn cứ

### Bước 1. Xác nhận failure và giới hạn tác động

Ghi rõ các dữ kiện:

- **Expected:** hành vi được xác định từ quy tắc nghiệp vụ, tiêu chí chấp nhận hoặc hợp đồng kỹ thuật đáng tin cậy.
- **Actual:** kết quả quan sát khi chạy; phân biệt lỗi giao diện với dữ liệu thực sự được lưu hoặc giao dịch thực sự được xử lý.
- **Môi trường:** ứng dụng/build, cấu hình, phiên bản API, hệ điều hành/trình duyệt nếu liên quan, cơ sở dữ liệu, dịch vụ tích hợp và dữ liệu thử.
- **Thời gian/phạm vi:** bắt đầu khi nào, tính năng và đối tượng nào bị ảnh hưởng, thường xuyên hay chỉ xảy ra theo điều kiện hiếm gặp.
- **Mức độ ảnh hưởng:** mất tiền, sai dữ liệu, gián đoạn hoạt động, trải nghiệm xấu, nguy cơ an toàn thông tin.

Trước khi phân tích sâu, cần ưu tiên **kiểm soát tác động đang diễn ra**: ví dụ tạm khóa mã giảm giá lỗi, tạm dừng tính năng, chuyển sang cấu hình an toàn hoặc rollback theo quy trình được phép. Đừng để việc tìm nguyên nhân gốc trì hoãn biện pháp giảm hại cần thiết.

### Bước 2. Xây dựng dòng thời gian thay đổi và sự kiện

Ví dụ minh họa cho một sự cố thanh toán:

| Thời điểm giả định | Sự kiện | Bằng chứng cần lấy |
|---|---|---|
| Ngày T-5 | Quy tắc khuyến mãi được chốt. | Yêu cầu, tiêu chí chấp nhận, trao đổi về ý nghĩa “từ”. |
| Ngày T-3 | Hàm tính khuyến mãi được chỉnh sửa. | Diff mã nguồn, pull request, lịch sử build. |
| Ngày T-2 | Bộ test hiện có chạy đạt. | Danh sách test, dữ liệu và báo cáo kết quả. |
| Ngày T | Khách phản ánh không được giảm ở ngưỡng. | Thời điểm giao dịch, mã đơn đã ẩn thông tin nhạy cảm, log và phiên bản đang chạy. |
| Ngày T+1 | Nhóm tái hiện và xác định điều kiện sai. | Test case tái hiện, đầu ra trước/sau sửa, bằng chứng so sánh quy tắc. |

Dòng thời gian tạo quan hệ **trước/sau**, nhưng chỉ riêng việc hai sự kiện gần nhau chưa chứng minh quan hệ nhân quả. Phải liên kết thay đổi với cơ chế phát sinh failure.

### Bước 3. Tái hiện có kiểm soát và khoanh vùng điều kiện kích hoạt

Giữ ổn định các biến không liên quan; thay đổi từng yếu tố cần kiểm tra. Với mã giảm giá:

| Tiền hàng | Quy tắc mong đợi | Kết quả hàm bị lỗi | Điều gì học được? |
|---:|---:|---:|---|
| 199.999đ | Giảm 0đ | Giảm 0đ | Vùng dưới ngưỡng vẫn đúng. |
| **200.000đ** | **Giảm 20.000đ** | **Giảm 0đ** | Tái hiện sai lệch tại điểm biên. |
| 200.001đ | Giảm 20.000,1đ trước quy tắc làm tròn | Giảm 20.000,1đ trước làm tròn | Vùng trên ngưỡng đi vào nhánh giảm giá. |
| 250.000đ | Giảm 25.000đ | Giảm 25.000đ | Happy path không bộc lộ defect. |

Trong hệ thống thực, quy tắc **làm tròn tiền** phải được xác nhận; ví dụ 200.001đ chỉ mô tả giá trị toán học **trước khi làm tròn**. Khi báo lỗi, tránh so sánh các giá trị tiền đã làm tròn theo những quy tắc chưa được thống nhất.

Tái hiện nên ưu tiên môi trường thử an toàn, dữ liệu giả lập và tài khoản sandbox; chỉ dùng dữ liệu production đã được phép, đã giảm thiểu/ẩn thông tin nhạy cảm theo quy định.

### Bước 4. Đề xuất giả thuyết rồi tìm cách bác bỏ

Với failure tại ngưỡng, có thể có nhiều giả thuyết:

| Giả thuyết | Dấu hiệu ủng hộ | Phép kiểm tra phân biệt |
|---|---|---|
| **H1:** Điều kiện so sánh sai | Lỗi chỉ xuất hiện đúng ngưỡng. | Đọc nhánh xử lý, chạy unit test tại ngưỡng, sửa thử toán tử ở môi trường kiểm soát. |
| **H2:** Giao diện gửi sai số tiền | Backend ghi nhận subtotal thấp hơn giá trị hiển thị. | So sánh payload, giá trị server nhận và log đã ẩn thông tin nhạy cảm. |
| **H3:** Khuyến mãi không còn hiệu lực | Có cấu hình ngày hết hạn theo thời gian. | Kiểm tra dữ liệu/cấu hình hiệu lực tại thời điểm tái hiện. |
| **H4:** Có quy tắc khác làm thay đổi cơ sở giảm giá | Backend tính sau khi trừ một khoản khác. | Đối chiếu hợp đồng tính tiền, thứ tự áp dụng ưu đãi, dữ liệu đã truyền. |

Nếu **H1** được kiểm chứng và các giả thuyết cạnh tranh bị bác bỏ trong phạm vi xét, có cơ sở kết luận nguyên nhân trực tiếp. Để kết luận nguyên nhân gốc của cách làm việc, tiếp tục xem lịch sử yêu cầu, test và review.

### Bước 5. Truy tìm yếu tố gốc và lỗ hổng phòng vệ

Kỹ thuật **5 Whys** (hỏi “Vì sao?” liên tiếp) giúp mở rộng điều tra; số 5 chỉ là gợi ý, không phải yêu cầu cố định và cũng không phải bằng chứng tự thân.

| Tầng hỏi | Câu hỏi | Câu trả lời / trạng thái |
|---|---|---|
| 1 | Vì sao khách đủ 200.000đ không được giảm? | Hàm trả 0đ tại đúng giá trị ngưỡng; **đã đo được**. |
| 2 | Vì sao hàm trả 0đ? | Điều kiện **subtotal > 200000** loại giá trị bằng ngưỡng; **đã tái hiện**. |
| 3 | Vì sao điều kiện sai được đưa vào mã? | Có thể người thực hiện hiểu “trên 200.000đ” khác yêu cầu “từ 200.000đ”; **cần đối chiếu đặc tả và thảo luận trước đó**. |
| 4 | Vì sao review không phát hiện? | Có thể không có ví dụ ngưỡng trong tiêu chí chấp nhận; **cần xem PR, checklist và lịch sử review**. |
| 5 | Vì sao bộ test không chặn lỗi? | Có thể chỉ thử 150.000đ và 250.000đ; **cần kiểm tra danh sách test thực tế và dữ liệu chạy**. |

**Không gắn nhãn “nguyên nhân gốc đã tìm thấy” cho các hàng còn là giả thuyết.** Nếu lịch sử cho thấy yêu cầu rõ ràng và test biên đã có nhưng bị bỏ qua vì test bị tắt, phân tích phải đi theo bằng chứng mới. Có thể sử dụng sơ đồ xương cá (fishbone/Ishikawa) để xét song song các nhóm: **yêu cầu**, **thiết kế/mã**, **dữ liệu kiểm thử**, **công cụ/CI**, **quy trình và phối hợp**, **môi trường/vận hành**.

### Bước 6. Phân biệt biện pháp xử lý tức thời và phòng ngừa dài hạn

| Mục đích | Hành động minh họa | Cách xác minh hiệu quả |
|---|---|---|
| **Containment — hạn chế tác động** | Tạm dừng mã khuyến mãi bị ảnh hưởng hoặc chuyển sang luồng an toàn nếu có phương án đã được phê duyệt. | Giảm giao dịch sai mới; không làm gián đoạn luồng khác ngoài dự kiến. |
| **Correction — sửa vấn đề hiện tại** | Thay **>** bằng **>=**, cập nhật build và xử lý đơn sai theo quyết định nghiệp vụ. | Retest ca đúng ngưỡng và kiểm tra số tiền thực tế được lưu/gửi thanh toán. |
| **Corrective action — loại bỏ nguyên nhân đã xác nhận** | Bổ sung quy tắc ngưỡng và ví dụ vào tiêu chí chấp nhận; review các hàm điều kiện tương tự. | Yêu cầu có ví dụ kiểm chứng được; test hồi quy bao phủ điều kiện quan trọng. |
| **Preventive action — giảm khả năng vấn đề tương tự** | Thống nhất mẫu thiết kế boundary test và checklist review thay đổi quy tắc tiền tệ. | Theo dõi việc áp dụng, kết quả review và defect tái diễn theo thời gian. |
| **Detection/mitigation — phát hiện sớm trong vận hành** | Cảnh báo tỷ lệ từ chối ưu đãi bất thường, đối soát số tiền và trạng thái đơn hàng. | Bài kiểm thử cảnh báo, mức nhiễu và thời gian nhận biết sự cố. |

Nên gắn **người phụ trách và cách đo hiệu quả** với từng hành động. Một cuộc họp “rút kinh nghiệm” không tự động giải quyết nguyên nhân gốc nếu không tạo ra thay đổi có thể kiểm chứng.

### Bước 7. Đánh giá việc sửa và kiểm tra rủi ro còn lại

Sau sửa chữa:

1. **Retest:** chạy lại trường hợp từng thất bại để xác nhận symptom đã biến mất.
2. **Regression:** kiểm tra các giá trị liền kề, tổ hợp giảm giá, cách làm tròn, tổng tiền và tác động ngoài dự kiến.
3. **Kiểm tra tích hợp:** so sánh dữ liệu trên giao diện, API, cơ sở dữ liệu, đơn hàng và dịch vụ thanh toán.
4. **Đánh giá điều kiện vận hành:** xem phạm vi rollout, giám sát, rollback và phương án xử lý các giao dịch đã chịu ảnh hưởng.
5. **Đóng RCA khi có căn cứ:** ghi lại những điều đã xác nhận, điều chưa xác nhận và cách kiểm tra hiệu quả phòng ngừa.

“Không còn tái hiện ở lần chạy cuối” là một bằng chứng **có giới hạn**, không đủ để tuyên bố mọi nguyên nhân và rủi ro đã biến mất.

## 6. Minh họa đầy đủ: sai sót → defect → failure → phân tích nguyên nhân

### 6.1. Đặc tả, hiện thực và điểm sai lệch

Giả sử yêu cầu đã được xác nhận:

> Với tiền hàng từ **200.000đ trở lên**, mã GIAM10 giảm **10% tiền hàng**, tối đa **50.000đ**. Phí giao hàng **20.000đ** không tham gia tính khuyến mãi.

Một phần xử lý bị lỗi:

~~~python
def calculate_total(subtotal, shipping_fee=20_000):
    if subtotal > 200_000:  # Sai điều kiện ở điểm biên.
        discount = min(subtotal * 0.10, 50_000)
    else:
        discount = 0
    return subtotal - discount + shipping_fee
~~~

Các kết quả quan trọng:

| Tiền hàng | Tổng **đúng** phải trả | Tổng **thực tế** từ đoạn mã trên | Đánh giá |
|---:|---:|---:|---|
| 199.999đ | 219.999đ | 219.999đ | PASS |
| **200.000đ** | **200.000đ** | **220.000đ** | **FAILURE** |
| 250.000đ | 245.000đ | 245.000đ | PASS |
| 600.000đ | 570.000đ | 570.000đ | PASS |

Tính toán ở ngưỡng: **200.000 − 20.000 + 20.000 = 200.000đ**. Cùng lỗi toán tử nhưng giá trị thông thường 250.000đ vẫn cho kết quả đúng, nên happy-path test khó bộc lộ khiếm khuyết này.

### 6.2. Phân tích từ bằng chứng đến kết luận

**Bước A — ghi nhận failure:** ở staging với giỏ 200.000đ, mã hợp lệ, giao diện và API cùng trả tổng 220.000đ; cần lưu lại phiên bản ứng dụng, request/response đã loại bỏ dữ liệu nhạy cảm và kết quả đối chiếu với yêu cầu.

**Bước B — khoanh vùng:** thay giỏ 199.999đ và 200.001đ, kiểm tra đường đi dữ liệu; kết quả cho thấy sai lệch gắn với điểm đúng ngưỡng. Nếu kết quả ở API đúng mà UI sai, hướng điều tra phải chuyển sang hiển thị/thao tác phía client.

**Bước C — xác minh cơ chế:** unit test cho hàm độc lập trả sai tại 200.000đ; đọc mã xác nhận toán tử **>**. Thử sửa thành **>=** trong môi trường kiểm soát và chạy lại bộ test cho thấy điều kiện biên đạt.

**Bước D — điều tra nguyên nhân sâu hơn:** xem phiên bản yêu cầu, quyết định về quy tắc “từ”, các review có đề cập ngưỡng hay không, vì sao dữ liệu test chỉ có trường hợp thấp/cao hơn. Chỉ kết luận thiếu checklist hoặc hiểu sai sau khi có bằng chứng tương ứng.

**Bước E — phòng ngừa:** lưu boundary cases vào bộ regression, chuẩn hóa test oracle ở đặc tả nghiệp vụ, review mọi chỗ sử dụng quy tắc giảm giá, bổ sung giám sát chênh lệch giá trong môi trường đã triển khai.

### 6.3. Test case tối thiểu có thể tái hiện

| Thuộc tính | Giá trị |
|---|---|
| ID minh họa | DISC-BOUNDARY-001 |
| Mục tiêu | Phát hiện sai lệch ở ngưỡng đủ điều kiện GIAM10 |
| Tiền điều kiện | Mã còn hiệu lực; tài khoản thử có quyền mua; tiền hàng đúng 200.000đ, phí giao hàng 20.000đ |
| Thao tác | Vào giỏ hàng → áp dụng GIAM10 → xem kết quả → lưu đơn thử trong sandbox |
| Oracle | Đặc tả đã duyệt: từ 200.000đ giảm 10%; kết quả phải giảm 20.000đ, tổng 200.000đ |
| Actual của bản lỗi | Không giảm; tổng 220.000đ |
| Bằng chứng | Phiên bản build, request ID, log/response đã che dữ liệu nhạy cảm, ảnh màn hình và giá trị đã lưu |
| Kết luận | FAIL ở điểm biên; cần điều tra điều kiện so sánh và các lớp xử lý liên quan |

Tại đây, **test oracle** là nguồn dùng để xác định expected. Nếu tài liệu nghiệp vụ viết mâu thuẫn — ví dụ một trang nói “từ 200.000đ”, trang khác nói “trên 200.000đ” — người kiểm thử cần làm rõ trước khi khẳng định mã nào đúng. **Sự không rõ ràng của yêu cầu cũng là một khiếm khuyết có thể phát hiện sớm bằng review.**

## 7. Tình huống vận hành: thanh toán lặp sau timeout

Khác với sai điều kiện ngưỡng, một số failure chỉ xuất hiện khi nhiều thành phần tương tác.

**Tình huống giả định:** Người mua bấm thanh toán một lần. Cổng thanh toán đã xử lý thành công, nhưng phản hồi bị mất do mạng timeout. Dịch vụ đơn hàng gửi lại yêu cầu; hai yêu cầu có thể tạo hai lần thu tiền nếu thiết kế không bảo đảm tính **idempotent** cho cùng thao tác nghiệp vụ.

~~~mermaid
sequenceDiagram
    participant U as Người mua
    participant O as Dịch vụ đơn hàng
    participant P as Cổng thanh toán
    U->>O: Xác nhận thanh toán
    O->>P: Charge yêu cầu A
    P--xO: Đã thu tiền nhưng phản hồi bị mất
    Note over O: Timeout, chưa biết trạng thái cuối
    O->>P: Retry yêu cầu B
    P-->>O: Thu tiền lần nữa nếu thiếu chống lặp
    O-->>U: Thông báo kết quả không nhất quán
~~~

**Phân tầng điều tra:**

| Tầng | Ví dụ |
|---|---|
| Symptom/failure | Hai giao dịch thành công cho cùng một hành động mua hàng; khách bị thu tiền hai lần. |
| Điều kiện kích hoạt | Lần đầu đã được cổng xử lý nhưng phản hồi không tới dịch vụ, sau đó xuất hiện retry. |
| Cơ chế có thể gây sai | Retry tạo một thao tác charge mới, không có cùng idempotency key hoặc thiếu đối chiếu trạng thái lần đầu. |
| Defect có thể tồn tại | Hợp đồng tích hợp không bảo đảm xử lý lặp an toàn; thiếu lưu trạng thái giao dịch hoặc điều phối cập nhật nhất quán. |
| Nguyên nhân gốc cần xác minh | Quy tắc retry chưa được xem xét khi thiết kế, thiếu test timeout sau khi charge thành công, thiếu đối soát phát hiện sớm. |

Không thể kết luận riêng “mạng chậm là root cause”. Timeout có thể là **tác nhân kích hoạt** phổ biến và được dự kiến xảy ra. Nếu cùng một thao tác bị charge hai lần, cần xem hệ thống đã đáp ứng yêu cầu an toàn khi retry hay chưa.

Một thiết kế phù hợp có thể dùng **idempotency key** đại diện cho thao tác thanh toán, lưu trạng thái giao dịch và cơ chế truy vấn/đối soát kết quả không rõ, tùy hợp đồng của cổng thanh toán. Test cần mô phỏng timeout **sau khi cổng đã xử lý**, không chỉ timeout **trước khi cổng nhận yêu cầu**. Hai kịch bản có rủi ro khác nhau.

**Bộ kiểm thử theo rủi ro:**

1. Một yêu cầu bình thường → đúng một giao dịch, đúng trạng thái đơn.
2. Gửi lại cùng yêu cầu và cùng idempotency key → không thu thêm lần nào theo hợp đồng.
3. Timeout trước khi cổng nhận yêu cầu → retry xử lý đúng theo trạng thái thực.
4. Timeout sau khi cổng đã thu tiền → không tạo charge thứ hai; đơn hàng được đối soát đúng.
5. Hai yêu cầu cạnh tranh cùng thao tác nghiệp vụ → trạng thái cuối nhất quán, không trùng giao dịch.
6. Callback đến lặp hoặc sai thứ tự → cập nhật trạng thái có kiểm soát, không phát sinh thu tiền lặp.

Các kịch bản này nên chạy trên sandbox/mô phỏng an toàn; không chủ động tạo giao dịch thu tiền thật để tìm lỗi trên production.

## 8. Báo cáo defect và hồ sơ điều tra root cause khác nhau thế nào?

**Báo cáo defect** ưu tiên cung cấp đủ thông tin để tái hiện, đánh giá tác động, sửa và xác minh. **Hồ sơ RCA** giải thích chuỗi nhân quả, yếu tố góp phần, hành động khắc phục/phòng ngừa và cách theo dõi hiệu quả. Trong sự cố nhỏ, cả hai có thể nằm trong cùng một ticket; tuy nhiên cần phân biệt dữ kiện đã xác minh với giả thuyết.

### 8.1. Mẫu thông tin trong báo cáo defect

| Trường | Ví dụ với GIAM10 |
|---|---|
| Tiêu đề | Mã GIAM10 không áp dụng khi tiền hàng đúng 200.000đ |
| Phiên bản/môi trường | Build và cấu hình staging đã ghi rõ |
| Điều kiện trước | Mã GIAM10 hợp lệ; giỏ hàng 200.000đ; phí vận chuyển 20.000đ |
| Bước tái hiện | Đặt tiền hàng ở đúng ngưỡng → nhập mã → áp dụng → xem tổng tiền |
| Expected | Giảm 20.000đ, tổng 200.000đ |
| Actual | Không giảm, tổng 220.000đ |
| Tần suất và phạm vi | Tái hiện được trên dữ liệu này; phạm vi khách thực tế còn cần đánh giá |
| Tác động/mức nghiêm trọng | Khách đủ điều kiện bị tính cao hơn kỳ vọng; phân loại severity theo quy chuẩn dự án |
| Bằng chứng | Test result, ảnh/số liệu đã ẩn thông tin nhạy cảm, request ID và log |
| Liên kết | Yêu cầu gốc, test case, commit sửa, kết quả retest/regression |

**Severity** phản ánh mức nghiêm trọng của tác động; **priority** là mức ưu tiên xử lý, còn phụ thuộc thời hạn, phạm vi và bối cảnh. Số lượng lỗi lớn hoặc độ dễ tái hiện không phải căn cứ duy nhất để định mức độ nghiêm trọng.

### 8.2. Mẫu kết luận RCA ngắn

~~~text
SỰ CỐ:
  Khuyến mãi GIAM10 không áp dụng khi tiền hàng đúng 200.000đ.

TÁC ĐỘNG:
  Khách trong điều kiện ngưỡng có thể trả dư so với quy tắc.
  Số đơn thực tế chịu ảnh hưởng: chưa xác định; cần đối soát.

ĐIỀU KIỆN KÍCH HOẠT:
  Mã hợp lệ và tiền hàng đúng 200.000đ.

CƠ CHẾ ĐÃ XÁC MINH:
  Hàm dùng phép so sánh subtotal > 200000.
  Test tại ngưỡng FAIL; thay bằng >= thì PASS trong môi trường thử.

NGUYÊN NHÂN GỐC:
  Chưa kết luận cho đến khi kiểm tra đặc tả, lịch sử review và test suite.

HÀNH ĐỘNG:
  Sửa điều kiện, retest/regression; rà soát dữ liệu biên và đơn bị ảnh hưởng.

THEO DÕI:
  Giao người phụ trách đối soát, kiểm tra hiệu quả test biên và cảnh báo.
~~~

Mẫu này tránh ghi “đã biết nguyên nhân gốc” khi mới tìm được một dòng mã sai. Báo cáo điều tra tốt cần nói rõ **điều đã biết, điều còn nghi ngờ và bằng chứng còn thiếu**.

## 9. Biến phân tích nguyên nhân thành chiến lược kiểm thử

RCA có ích nhất khi giúp thay đổi cách chọn điều kiện kiểm thử và tăng khả năng phát hiện sớm:

| Dạng nguyên nhân/điều kiện | Kỹ thuật nên cân nhắc | Bằng chứng quan trọng |
|---|---|---|
| Sai điều kiện tại giá trị biên | Boundary value analysis; equivalence partitioning | Dưới ngưỡng, đúng ngưỡng, trên ngưỡng và kết quả theo oracle |
| Bỏ sót nhánh nghiệp vụ | Decision table, branch coverage, review tiêu chí chấp nhận | Mọi tổ hợp điều kiện/rủi ro đáng kể có test tương ứng |
| Sai chuyển trạng thái | State transition testing; integration test | Thứ tự sự kiện, trạng thái trước/sau, hành vi khi sự kiện bất hợp lệ |
| Cạnh tranh đồng thời | Concurrency test, integration test, kiểm tra ràng buộc dữ liệu | Không trùng trạng thái/giao dịch khi các yêu cầu xen kẽ |
| Timeout, retry và lệch trạng thái | Fault injection có kiểm soát, contract test, resilience test | Dịch vụ phục hồi và không nhân đôi hành động nghiệp vụ |
| Cấu hình môi trường sai | Configuration verification, smoke test sau triển khai | Cấu hình, endpoint, quyền và kiểm tra sức khỏe phù hợp |
| Lỗi chỉ lộ ra khi thay đổi mã | Change impact analysis, regression test | Chức năng liên quan tiếp tục đúng sau khi sửa |
| Hiểu sai nhu cầu người dùng | Review yêu cầu, example mapping, acceptance test, usability test | Tiêu chí chấp nhận rõ ràng và phản hồi từ bối cảnh sử dụng |

**Coverage** chỉ cho biết một phạm vi được thực thi/đối chiếu tới mức nào. Ví dụ, code coverage cao không đảm bảo đã kiểm chứng kết quả ở ngưỡng 200.000đ; chỉ số pass rate cao không bù được việc thiếu test kịch bản rủi ro lớn. Phân bổ công sức theo **khả năng xảy ra × tác động** (mô hình đánh giá rủi ro đơn giản) và cập nhật ưu tiên theo dữ liệu sự cố thực tế.

### 9.1. Một lỗi flaky test có phải defect của sản phẩm?

Không nhất thiết. Nếu test chỉ thỉnh thoảng thất bại, nguyên nhân có thể thuộc về:

- Sản phẩm có race condition hoặc phụ thuộc thời gian thật sự.
- Test dùng dữ liệu chung bị tranh chấp hoặc không làm sạch trạng thái.
- Môi trường thử không ổn định, mạng chập chờn hoặc dependency bị giả lập sai.
- Assertion phụ thuộc giờ hệ thống, thứ tự sự kiện hoặc timeout không phù hợp.

Không đánh dấu ngay là “bug ứng dụng” hoặc “lỗi test”. Hãy ghi tần suất, điều kiện, build, thời gian, log và so sánh các lần chạy; khoanh vùng bằng cách cô lập dữ liệu, điều kiện tải hoặc môi trường. **Bỏ qua/flaky quarantine vô thời hạn** có thể che lấp failure quan trọng, vì vậy cần chủ sở hữu và tiêu chí phục hồi test.

### 9.2. Không nên đo chất lượng điều tra chỉ bằng số defect đã đóng

Một bản sửa có thể làm test đỏ chuyển xanh nhưng bỏ sót cùng nguyên nhân ở API khác. Ngược lại, một RCA có giá trị có thể phát hiện thiếu rõ ràng của yêu cầu trước khi xuất hiện failure. Khi đánh giá hiệu quả, hãy xem cả thời gian phát hiện, thời gian phục hồi, mức tác động, độ tái diễn, hiệu quả các hành động phòng ngừa và phần rủi ro còn chưa kiểm chứng.

## 10. Các sai lầm phổ biến khi truy nguyên nhân

| Sai lầm | Hệ quả | Cách tiếp cận phù hợp |
|---|---|---|
| Đồng nhất triệu chứng với root cause | Sửa giao diện thông báo nhưng dữ liệu nền vẫn sai. | Lần theo đầu vào, xử lý, lưu trữ và đầu ra; xác định điểm sai đầu tiên. |
| Thấy commit gần nhất rồi mặc định là nguyên nhân | Đổ lỗi nhầm cho thay đổi không liên quan. | So sánh phiên bản và xác nhận cơ chế bằng tái hiện/đối chứng. |
| “Lỗi do lập trình viên bất cẩn” là kết luận cuối | Không tạo biện pháp ngăn sai sót lặp lại. | Xem yêu cầu, review, test, công cụ và cách phối hợp có thể cải tiến. |
| Dùng 5 Whys như nghi thức phải đúng năm lần | Ép mọi tình huống thành một đường nhân quả không có chứng cứ. | Dừng hoặc rẽ nhánh theo dữ liệu, ghi rõ mức độ chắc chắn. |
| Chỉ sửa symptom và đóng ticket | Một defect ở đường xử lý khác có thể tiếp tục gây failure. | Retest, regression, xem phạm vi ảnh hưởng và điều kiện kích hoạt tương tự. |
| Test không tái hiện nên phủ nhận phản ánh của người dùng | Bỏ qua sự cố phụ thuộc dữ liệu, tải, thời gian hoặc môi trường. | Thu thập timeline, dữ liệu đã ẩn danh, trạng thái và so sánh điều kiện thử. |
| Coi tất cả failure là lỗi mã nguồn | Bỏ qua cấu hình, giao thức tích hợp, dữ liệu và vấn đề vận hành. | Mở rộng giả thuyết theo chuỗi thành phần và ranh giới trách nhiệm. |
| Chỉ đo PASS/FAIL để quyết định phát hành | Không biết điều kiện rủi ro cao đã được kiểm tra hay chưa. | Gắn test với rủi ro, oracle, môi trường và rủi ro tồn dư. |

Điều tra không đổ lỗi cá nhân (**blameless analysis**) giúp khuyến khích cung cấp dữ kiện và nhìn thấy lỗ hổng hệ thống. Điều đó **không loại bỏ trách nhiệm thực hiện hành động khắc phục**; trách nhiệm cần được mô tả bằng công việc, thời hạn và bằng chứng hoàn thành cụ thể.

## 11. Bài tập thực hành

### Bài tập 1 — Nhận diện các tầng nguyên nhân

**Bối cảnh:** Ứng dụng ngân hàng cho phép người dùng chuyển số tiền tối đa 100.000.000đ một lần. Một giao dịch đúng 100.000.000đ bị từ chối với thông báo “Vượt quá hạn mức”. Đặc tả ghi “không vượt quá 100.000.000đ”; một hàm kiểm tra đang sử dụng điều kiện **amount >= 100000000** để từ chối.

Hãy trả lời:

1. Chỉ ra failure, defect, trigger, nguyên nhân trực tiếp.
2. Nêu **hai giả thuyết** về nguyên nhân gốc và cách kiểm tra từng giả thuyết.
3. Thiết kế ít nhất ba giá trị thử để tìm sai lệch ở ranh giới.
4. Nêu điều cần kiểm chứng sau sửa ngoài việc thông báo “Chuyển tiền thành công”.

**Gợi ý lời giải:**

- **Failure:** giao dịch đúng hạn mức bị từ chối trái đặc tả. **Defect:** điều kiện **>=** chặn cả giá trị bằng hạn mức; đúng theo quy tắc minh họa phải từ chối khi **amount > 100000000**. **Trigger:** số tiền bằng đúng ngưỡng cùng các điều kiện nghiệp vụ hợp lệ. **Nguyên nhân trực tiếp:** phép so sánh ở nhánh kiểm tra hạn mức.
- **Giả thuyết RCA 1:** tiêu chí chấp nhận không có ví dụ bằng hạn mức — kiểm tra tài liệu, phản hồi làm rõ và test case. **Giả thuyết RCA 2:** bộ unit/integration test chỉ có dưới/trên ngưỡng — kiểm tra test suite và lịch sử chạy trước phát hành.
- **Dữ liệu:** 99.999.999đ → hợp lệ; 100.000.000đ → hợp lệ; 100.000.001đ → không hợp lệ, với giả định không có ràng buộc nghiệp vụ khác. Kiểm tra cả đơn vị tiền và độ chính xác số.
- **Sau sửa:** xác nhận trạng thái và số tiền giao dịch ở hệ thống xử lý, không chuyển lặp, không trừ tiền sai, log/đối soát nhất quán; regression các quy tắc hạn mức liên quan.

### Bài tập 2 — Phân tích đa nguyên nhân trong vận hành

**Bối cảnh:** Sau đợt triển khai, tỷ lệ đăng nhập thất bại tăng mạnh. Log cho thấy một phần yêu cầu bị timeout khi gọi dịch vụ xác thực; dashboard hạ tầng ghi nhận CPU cao. Nhóm chưa xác định CPU cao là nguyên nhân, hệ quả hay chỉ là dấu hiệu đi kèm.

Hãy đề xuất một kế hoạch điều tra với ít nhất bốn nguồn bằng chứng, hai giả thuyết cạnh tranh và hành động giảm tác động tạm thời.

**Gợi ý lời giải:**

1. Thu thập timeline triển khai, phiên bản/config trước và sau phát hành, tỷ lệ lỗi theo endpoint, phân bố latency, CPU và thời gian phản hồi dịch vụ phụ thuộc; đối chiếu request/correlation ID đã bảo vệ thông tin nhạy cảm.
2. **Giả thuyết A:** thay đổi mã gây truy vấn nặng, làm tăng CPU và timeout. Kiểm chứng bằng so sánh profile/tải và bản build trước/sau trên môi trường an toàn.
3. **Giả thuyết B:** dịch vụ xác thực bên ngoài chậm, làm hàng đợi và tài nguyên nội bộ tăng. Kiểm chứng bằng dependency traces, thời gian upstream, saturation của pool kết nối và phép thử cô lập dependency.
4. Giảm tác động bằng rollback hoặc điều chỉnh lưu lượng/cấu hình theo cơ chế được phép; sau ổn định mới kết luận root cause. Không tuyên bố “CPU cao gây lỗi” chỉ vì hai đường biểu đồ trùng thời gian.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Một defect trong nhánh mã chưa từng được kích hoạt có được xem là đã gây failure không?  
**Đáp án:** Chưa. Defect tồn tại trong tạo phẩm, còn failure là sai lệch biểu hiện khi hệ thống vận hành dưới điều kiện phù hợp.

**Câu 2.** Sau khi sửa toán tử từ **>** thành **>=**, nhóm có thể kết luận nguyên nhân gốc là “lập trình viên gõ sai” không?  
**Đáp án:** Không đủ căn cứ. Ta mới xác minh cơ chế trực tiếp; cần xem yêu cầu, diễn giải, review và test, cùng bằng chứng liên quan để hiểu vì sao defect xuất hiện và thoát phát hiện.

**Câu 3.** Dịch vụ thanh toán trả timeout; khách bị thu hai lần khi yêu cầu được gửi lại. Timeout là root cause duy nhất?  
**Đáp án:** Không nhất thiết. Timeout có thể là trigger; cần xem idempotency, lưu/truy vấn trạng thái, hợp đồng retry và luồng đối soát.

**Câu 4.** Tại sao một test case có đầu ra PASS chưa đủ khẳng định vấn đề đã khắc phục hoàn toàn?  
**Đáp án:** Test chỉ cung cấp bằng chứng trong phạm vi điều kiện, dữ liệu, oracle và môi trường đã chạy; cần retest, regression, đánh giá tác động và theo dõi rủi ro khác.

**Câu 5.** Khi RCA có nhiều giả thuyết, cách báo cáo nào đáng tin cậy?  
**Đáp án:** Tách dữ kiện đã xác minh, giả thuyết và bằng chứng cần thu thập; ưu tiên thử nghiệm có khả năng phân biệt hoặc bác bỏ từng giả thuyết.

## 13. Ghi nhớ và áp dụng

- **Error** là sai sót trong hành động/phán đoán; **defect** là khiếm khuyết trong tạo phẩm; **failure** là biểu hiện sai khi thực thi; **root cause** là những yếu tố nhân quả sâu hơn có thể can thiệp để ngăn hoặc giảm tái diễn.
- Một defect chỉ biểu hiện khi có **điều kiện kích hoạt** và sai lệch lan truyền đủ xa; nhiều defect có thể gây một failure và một defect có thể gây nhiều failure.
- Điều tra tốt đi từ **Expected/Actual → điều kiện kích hoạt → cơ chế kỹ thuật → giả thuyết nguyên nhân sâu → bằng chứng xác nhận → khắc phục và phòng ngừa**.
- **5 Whys, timeline và sơ đồ nhân quả** là công cụ tìm giả thuyết; bằng chứng tái hiện, log, hợp đồng và lịch sử thay đổi mới quyết định độ tin cậy của kết luận.
- Kết quả RCA cần chuyển thành **test case rủi ro cao, dữ liệu biên, regression, review yêu cầu, kiểm soát vận hành và theo dõi hiệu quả**; chỉ đóng defect khi có cơ sở kiểm chứng phù hợp.

Khi nắm được chuỗi nhân quả này, người kiểm thử có thể thiết kế trường hợp kiểm thử chủ động hơn, trao đổi lỗi chính xác hơn và góp phần cải thiện chất lượng phần mềm ngay từ lúc viết yêu cầu cho đến khi dịch vụ đang vận hành.
