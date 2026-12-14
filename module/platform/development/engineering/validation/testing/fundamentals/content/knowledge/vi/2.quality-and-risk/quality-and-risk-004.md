# Rủi ro sản phẩm: khả năng xảy ra và mức độ tác động

Không có dự án phần mềm nào có đủ thời gian để kiểm thử mọi đầu vào, mọi thiết bị, mọi thời điểm và mọi sự kết hợp giữa các trạng thái. Vì vậy, câu hỏi quan trọng không chỉ là **“Còn những gì chưa được kiểm thử?”** mà còn là **“Nếu một hành vi sai xảy ra, khả năng nó xuất hiện đến đâu và hậu quả với người dùng, doanh nghiệp hoặc hệ thống lớn đến mức nào?”**. Cách đặt câu hỏi ấy dẫn đến **kiểm thử dựa trên rủi ro** (*risk-based testing*): ưu tiên nguồn lực và độ sâu kiểm thử theo những thất bại có thể gây ảnh hưởng lớn nhất.

Bài học thuộc chương **Chất lượng và rủi ro** của module **VALIDATION_TESTING_FUNDAMENTALS**. Trong bức tranh nền tảng kiểm thử phần mềm, việc hiểu rủi ro sản phẩm giúp người học lựa chọn test case, dữ liệu, môi trường, cấp độ kiểm thử và cách phối hợp kiểm thử thủ công với tự động; đồng thời giúp ghi nhận defect, lý giải phạm vi bao phủ và đưa ra quyết định dựa trên bằng chứng. Mục tiêu không phải biến mọi rủi ro thành một con số “chính xác tuyệt đối”, mà là **mô tả được điều có thể sai, ước lượng có căn cứ và quyết định nơi cần kiểm chứng trước**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa **rủi ro sản phẩm** và phân biệt nó với rủi ro dự án, defect, failure và mức độ nghiêm trọng của bug.
2. Viết một **kịch bản rủi ro** có nguyên nhân/điều kiện, sự kiện không mong muốn, đối tượng bị ảnh hưởng và hậu quả.
3. Ước lượng riêng **khả năng xảy ra** (*likelihood*) và **mức độ tác động** (*impact*) bằng thang đo có tiêu chí, bằng chứng và khoảng thời gian cụ thể.
4. Dùng ma trận rủi ro hoặc điểm ưu tiên một cách có giới hạn; nhận biết trường hợp tác động thảm họa dù xác suất thấp vẫn phải được xem xét đặc biệt.
5. Chuyển rủi ro ưu tiên thành kế hoạch kiểm thử, test case, điểm quan sát và tiêu chí hoàn tất.
6. Đọc được sự thay đổi giữa rủi ro ban đầu và rủi ro còn lại sau các biện pháp kiểm soát; báo cáo trung thực những rủi ro chưa được kiểm chứng.

## 1. Rủi ro sản phẩm thực chất là gì?

**Rủi ro sản phẩm (product risk)** là khả năng một sản phẩm phần mềm không đáp ứng kỳ vọng về chức năng hoặc thuộc tính chất lượng, từ đó gây ra hậu quả không mong muốn. Rủi ro mô tả **điều có thể xảy ra trong tương lai hoặc trong những tình huống chưa được kiểm chứng**. Nó là sự kết hợp của hai câu hỏi:

- **Khả năng xảy ra:** tình huống sai lệch có khả năng phát sinh hoặc được kích hoạt tới đâu trong phạm vi đánh giá?
- **Mức độ tác động:** nếu tình huống đó thực sự xảy ra, người dùng, dữ liệu, vận hành, doanh nghiệp hay các bên liên quan phải chịu hậu quả gì?

Ví dụ trong một ứng dụng bán hàng:

> Khi người dùng bấm “Thanh toán” nhiều lần vì mạng chậm, hệ thống **có thể tạo hai yêu cầu thu tiền** cho một đơn. Nếu điều đó xảy ra, khách có thể bị thu tiền hai lần và đội vận hành phải đối soát, hoàn tiền.

Đây là một kịch bản rủi ro có thể đánh giá. Ngược lại, “chức năng thanh toán có rủi ro cao” quá mơ hồ: không nói rõ trạng thái kích hoạt, biểu hiện lỗi hay hậu quả.

### 1.1. Phân biệt rủi ro với những khái niệm liên quan

| Khái niệm | Bản chất | Ví dụ ở chức năng thanh toán |
| --- | --- | --- |
| **Rủi ro sản phẩm** | Kịch bản thất bại **có thể** xuất hiện và gây hậu quả | Có thể bị thu tiền hai lần khi gửi yêu cầu lặp |
| **Error / human error** | Sai sót do con người trong phân tích, thiết kế, lập trình hoặc vận hành | Lập trình viên hiểu nhầm rằng yêu cầu thanh toán luôn chỉ gửi một lần |
| **Defect / fault** | Khiếm khuyết có trong sản phẩm hay tài liệu liên quan | API thiếu cơ chế chống xử lý lặp một giao dịch |
| **Failure** | Hành vi sai quan sát được khi hệ thống chạy | Một đơn phát sinh hai giao dịch thu tiền thành công |
| **Rủi ro dự án (project risk)** | Nguy cơ ảnh hưởng đến tiến độ, ngân sách, nguồn lực hoặc cách thực hiện dự án | Nhóm kiểm thử không có môi trường sandbox trước ngày phát hành |

Một defect có thể tạo ra failure trong điều kiện thích hợp, nhưng không phải defect nào cũng biểu hiện ở mọi lần chạy. Ngược lại, khi một test case FAIL, ta mới có **quan sát sai lệch**; chưa được kết luận ngay nguyên nhân cụ thể hoặc tần suất xảy ra ngoài thực tế. Rủi ro giúp ta chủ động kiểm thử **trước khi** tổn thất xảy ra.

Rủi ro dự án có thể **làm tăng rủi ro sản phẩm**: thiếu môi trường thanh toán sandbox khiến nhóm bỏ lỡ kiểm thử yêu cầu lặp, dù việc thiếu môi trường tự nó là vấn đề quản lý dự án.

### 1.2. Viết đúng đơn vị đánh giá: kịch bản rủi ro

Một cách ghi nhất quán:

> **Trong [bối cảnh/điều kiện], [sự kiện hoặc hành vi sai] có thể xảy ra do [yếu tố hoặc cơ chế đáng nghi], dẫn đến [hậu quả đối với đối tượng cụ thể].**

Phần nguyên nhân có thể chưa biết. Khi chưa có bằng chứng, viết **“nguyên nhân cần xác minh”** thay vì khẳng định phần mềm đã mắc defect.

Ví dụ:

| Mô tả mơ hồ | Kịch bản có thể đánh giá |
| --- | --- |
| “Bảo mật nguy hiểm” | Khi người dùng không có quyền đoán được ID đơn hàng, API có thể trả dữ liệu đơn của khách khác; hậu quả là lộ thông tin cá nhân |
| “Giảm giá dễ sai” | Với giỏ đúng ngưỡng 500.000 VND, hệ thống có thể từ chối mã hợp lệ do so sánh sai biên; khách mất quyền lợi khuyến mãi |
| “Hiệu năng kém” | Trong giờ cao điểm theo tải dự kiến, trang checkout có thể phản hồi quá chậm so với ngưỡng đã chốt; khách bỏ giỏ |
| “Đồng bộ lỗi” | Khi dịch vụ kho trả kết quả chậm, hệ thống có thể xác nhận số lượng không còn sẵn; vận hành phải hủy đơn |

Kịch bản đủ cụ thể giúp ta thiết kế **điều kiện kiểm thử**, **thao tác kích hoạt**, **điểm quan sát** và **oracle** (nguồn xác định hành vi đúng). Đây là cầu nối từ phân tích rủi ro sang test case thực thi được.

## 2. Khả năng xảy ra (likelihood): đánh giá trên cơ sở nào?

**Likelihood** trả lời câu hỏi: *Trong một khoảng thời gian và bối cảnh sử dụng xác định, tình huống rủi ro này có khả năng xảy ra đến đâu?* Nếu nhóm chưa có mô hình xác suất thống kê đáng tin cậy, nên dùng thang **định tính có neo tiêu chí** (ví dụ thấp, trung bình, cao) và ghi rõ bằng chứng hỗ trợ.

Để tránh đánh giá cảm tính, xem xét các yếu tố sau:

1. **Mức tiếp xúc (exposure):** người dùng thường gặp luồng này không? Luồng có chạy hàng nghìn lần mỗi giờ hay chỉ ít lần mỗi tháng? Một góc cạnh hiếm gặp có thể tạo rất ít cơ hội kích hoạt failure, dù có defect tiềm ẩn.
2. **Độ phức tạp và thay đổi:** logic vừa sửa nhiều, tích hợp thêm phụ thuộc, xử lý đồng thời, chuyển trạng thái phức tạp hay có nhiều nhánh điều kiện?
3. **Lịch sử lỗi và sự cố:** chức năng từng phát sinh lỗi, có incident tương tự, rollback hoặc khiếu nại người dùng không?
4. **Đặc điểm dữ liệu/đầu vào:** dữ liệu biên, giá trị không hợp lệ, phân quyền, trường hợp đồng thời và các định dạng hiếm có thường xuyên xuất hiện không?
5. **Mức độ kiểm soát hiện có:** validation đầu vào, ràng buộc dữ liệu, idempotency, kiểm tra quyền, monitoring và các lớp bảo vệ đang hoạt động đến đâu?
6. **Môi trường vận hành:** biến động mạng, thiết bị, thời gian, tải, dịch vụ bên thứ ba, cấu hình feature flag hoặc thời điểm triển khai có làm rủi ro dễ xuất hiện hơn?

### 2.1. Luôn xác định phạm vi và thời điểm

“Khả năng cao” không có nghĩa gì nếu không xác định **cao đối với ai, khi nào, trong hoàn cảnh nào**:

- Phạm vi: bản ứng dụng nào, nhóm khách nào, chức năng nào?
- Thời gian: trong một lần sử dụng, trong một đợt phát hành, hay trong một quý?
- Môi trường: thử nghiệm hay production, số lượng người dùng dự kiến, phụ thuộc nào hoạt động?
- Đơn vị: xác suất xảy ra ít nhất một sự cố trong giai đoạn, hay tỷ lệ lỗi trên một giao dịch? Hai loại này không đồng nhất.

Ví dụ lỗi xác thực xuất hiện ở 1/10.000 yêu cầu có thể nghe là hiếm, nhưng nếu xử lý 10 triệu yêu cầu một tháng, số trường hợp bị ảnh hưởng có thể đáng kể. Không được tự quy đổi từ tỷ lệ mỗi giao dịch sang xác suất của cả một tháng khi chưa có giả định về số yêu cầu, tính độc lập và mẫu đo.

### 2.2. Thang likelihood mẫu (1–5)

| Điểm L | Nhãn | Tiêu chí diễn giải gợi ý |
| ---: | --- | --- |
| **1** | Rất thấp | Rất khó tái hiện theo cách dùng dự kiến; cần tổ hợp điều kiện hiếm, bằng chứng cho thấy biện pháp kiểm soát mạnh |
| **2** | Thấp | Ít cơ hội kích hoạt; điều kiện đầu vào ít gặp hoặc khả năng được kiểm soát tương đối tốt |
| **3** | Trung bình | Có điều kiện kích hoạt hợp lý; phụ thuộc, nhánh logic hoặc dữ liệu có thể tạo sai lệch |
| **4** | Cao | Tính năng hay gặp trạng thái rủi ro, vừa thay đổi lớn hoặc có tín hiệu lỗi tương tự |
| **5** | Rất cao | Đã có nhiều bằng chứng lỗi/sự cố lặp lại hoặc điều kiện kích hoạt thường xuyên xảy ra, kiểm soát còn yếu |

Đây là **thang ví dụ cho hội thảo phân tích rủi ro**, không phải chuẩn số học phổ quát. Nhóm cần thống nhất tiêu chí, kỳ đánh giá và nguồn dữ liệu trước khi chấm. Không nói “L = 4 tức 80% khả năng”: **mức 4 trên thang 1–5 không phải xác suất 0,8**.

Nếu có dữ liệu đo đáng tin cậy, có thể dùng ước lượng định lượng, kèm mẫu quan sát và độ không chắc chắn. Nếu thiếu dữ liệu, hãy ghi “L = 3, độ tin cậy thấp, cần kiểm tra log/sự cố” thay vì làm tròn thành một “xác suất khoa học” tưởng tượng.

## 3. Mức độ tác động (impact): nếu xảy ra thì mất gì?

**Impact** mô tả độ nghiêm trọng của **hậu quả khi kịch bản đã xảy ra**, không phải tần suất nó xảy ra. Một sự cố rất hiếm vẫn có thể mang hậu quả cực lớn; ngược lại, lỗi thường gặp nhưng chỉ làm lệch một chi tiết trang trí có thể có tác động nhỏ.

Khi đánh giá, hỏi tác động đến các bên liên quan và thuộc tính chất lượng nào:

| Khía cạnh | Câu hỏi thực tế | Ví dụ về hệ quả |
| --- | --- | --- |
| **Chức năng/nghiệp vụ** | Luồng chính có hoàn thành đúng không? | Không đặt được hàng hoặc nhận sai đơn |
| **Tài chính** | Có mất tiền, tính sai tiền, hoàn tiền hay đối soát? | Thu phí sai, bị thu hai lần |
| **Dữ liệu, bảo mật, quyền riêng tư** | Dữ liệu có bị lộ, mất, sửa trái phép không? | Lộ địa chỉ và lịch sử đơn của khách khác |
| **Tính sẵn sàng/khả năng phục hồi** | Bao nhiêu người không dùng được dịch vụ, trong bao lâu, có khôi phục được không? | Checkout gián đoạn trong giờ cao điểm |
| **Pháp lý/tuân thủ** | Có nghĩa vụ hoặc cam kết nào có thể bị vi phạm? | Lưu hoặc chia sẻ dữ liệu trái quy định áp dụng |
| **Niềm tin, trải nghiệm, khả năng tiếp cận** | Người dùng có hiểu, hoàn thành tác vụ và tin tưởng sản phẩm không? | Không nhận ra tổng phí; người dùng bàn phím không thể xác nhận |
| **An toàn con người** | Trong hệ thống liên quan sức khỏe, thiết bị hoặc an toàn, sự cố có thể gây tổn hại gì? | Hiển thị chỉ dẫn sai dẫn đến hành động nguy hiểm |

Không mặc định cộng mọi khía cạnh thành “tổng thiệt hại” vì dễ đếm trùng. Có thể dùng **mức nghiêm trọng nhất có căn cứ** hoặc một quy tắc tổng hợp do tổ chức thống nhất; cần lưu cả các chiều ảnh hưởng chính để không che giấu tác động bảo mật hay an toàn dưới một điểm trung bình thấp.

### 3.1. Thang impact mẫu (1–5)

| Điểm I | Nhãn | Ví dụ tiêu chí tác động |
| ---: | --- | --- |
| **1** | Không đáng kể | Bất tiện nhỏ, ít ảnh hưởng tác vụ; có cách khắc phục dễ dàng |
| **2** | Nhẹ | Một nhóm nhỏ bị gián đoạn ngắn hoặc cần thao tác bổ sung; không mất dữ liệu quan trọng |
| **3** | Đáng kể | Chức năng quan trọng bị ảnh hưởng trong phạm vi hạn chế; cần hỗ trợ hoặc khắc phục có kế hoạch |
| **4** | Nghiêm trọng | Nhiều người hoặc luồng kinh doanh cốt lõi bị ảnh hưởng; có thiệt hại tài chính, dữ liệu hoặc thời gian khôi phục đáng kể |
| **5** | Rất nghiêm trọng / tới hạn | Có thể gây tổn hại nghiêm trọng cho con người, lộ dữ liệu nhạy cảm trên diện lớn, mất dữ liệu không khôi phục hoặc gián đoạn dịch vụ trọng yếu |

Các mô tả là **định hướng**, cần sửa theo quy mô, cam kết dịch vụ và quy định thực tế. Với dịch vụ thanh toán, sai một khoản tiền nhỏ nhưng xảy ra cho rất nhiều giao dịch có thể có impact lớn. Với ứng dụng hỗ trợ an toàn, ngay cả một lần đưa ra chỉ dẫn sai cũng có thể nghiêm trọng.

### 3.2. Đừng nhầm impact với những chỉ số khác

- **Impact ≠ likelihood:** thiệt hại lớn không tự động có nghĩa dễ xảy ra.
- **Impact của kịch bản ≠ mức ưu tiên sửa defect đã xác nhận:** ưu tiên sửa còn phụ thuộc phạm vi lỗi, khả năng khai thác, cách khắc phục tạm, lịch phát hành và chính sách tổ chức.
- **Severity của bug ≠ toàn bộ rủi ro:** severity thường mô tả hậu quả thực tế hoặc khả dĩ của defect đã phát hiện; đánh giá rủi ro còn phải xem **khả năng sự cố xảy ra**, phạm vi tiếp xúc và các biện pháp kiểm soát.
- **Số người bị ảnh hưởng ≠ mức nghiêm trọng duy nhất:** sự cố tác động đến ít người nhưng làm lộ dữ liệu nhạy cảm hay nguy hại an toàn vẫn có thể rất nặng.

**Ví dụ đối chiếu:** biểu tượng bị lệch trên mọi trang có thể là L = 5, I = 1; khả năng lộ thông tin thanh toán nhờ một chuỗi yêu cầu hiếm có thể là L = 2, I = 5. Không nên mặc định sửa lỗi biểu tượng trước chỉ vì số người nhìn thấy lỗi nhiều hơn.

## 4. Kết hợp hai trục để ưu tiên, nhưng không nhầm điểm số với sự thật

Ở bước sàng lọc, nhóm có thể dùng **điểm ưu tiên rủi ro**:

~~~text
Risk score = Likelihood (L) × Impact (I)
~~~

Với thang 1–5 như trên, điểm nằm từ 1 đến 25. Công thức này **chỉ là phương pháp xếp hạng quy ước**. Vì 1–5 là thang thứ bậc chứ không phải xác suất và giá trị thiệt hại có đơn vị rõ ràng, không thể diễn giải kết quả 20 là “nguy hiểm gấp đôi” 10, hay kết luận 5 điểm tương đương 5% tổn thất.

### 4.1. Ma trận 5 × 5 minh họa

| L \ I | 1 | 2 | 3 | 4 | 5 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **5 — Rất cao** | 5 | 10 | 15 | 20 | 25 |
| **4 — Cao** | 4 | 8 | 12 | 16 | 20 |
| **3 — Trung bình** | 3 | 6 | 9 | 12 | 15 |
| **2 — Thấp** | 2 | 4 | 6 | 8 | 10 |
| **1 — Rất thấp** | 1 | 2 | 3 | 4 | 5 |

Ví dụ nhóm quy ước: **1–4 = thấp; 5–9 = trung bình; 10–16 = cao; 17–25 = rất cao**. Màu sắc hoặc tên mức có thể khác giữa tổ chức; cần công khai bảng quy ước để người lập kế hoạch và người ra quyết định hiểu giống nhau.

**Quy tắc ngoại lệ thiết yếu:** nếu **I = 5** (đặc biệt với an toàn, dữ liệu nhạy cảm, pháp lý hoặc hậu quả khó đảo ngược), phải đưa vào diện xem xét/chấp thuận riêng **bất kể tích L × I nhỏ**. Ví dụ L = 1 và I = 5 cho điểm 5 theo ma trận nhưng không có nghĩa có thể bỏ qua rủi ro thảm họa. Đồng thời, kết quả “rất cao” cần phân tích nguyên nhân và hành động cụ thể; màu đỏ trên ma trận tự nó không làm giảm rủi ro.

### 4.2. Cùng điểm số có thể cần hành động rất khác

| Kịch bản | L | I | Điểm | Gợi ý xử lý |
| --- | ---: | ---: | ---: | --- |
| Giao diện khuyến mãi thường xuyên hiển thị chậm | 4 | 2 | 8 | Đo hiệu năng và tần suất trong điều kiện tải đại diện |
| Đơn hàng đôi khi không áp đúng trần giảm giá | 2 | 4 | 8 | Kiểm tra biên, logic tính tiền và đối soát hóa đơn |
| Kịch bản hiếm dẫn đến lộ dữ liệu nhạy cảm | 1 | 5 | 5 | Chuyển xem xét an ninh/tuân thủ theo quy tắc ngoại lệ impact tới hạn |

Hai rủi ro điểm 8 không “tương đương” về cách kiểm thử, chủ sở hữu hay phương án khắc phục. Khi báo cáo cần giữ **cả L, I và mô tả hậu quả**, không chỉ cột “score”.

### 4.3. Phân biệt rủi ro nội tại và rủi ro còn lại

**Rủi ro nội tại/ban đầu (inherent risk)** là mức rủi ro khi chưa xét những biện pháp kiểm soát đang có hoặc trong một điều kiện cơ sở đã định. **Rủi ro còn lại (residual risk)** là phần rủi ro sau khi tính đến tác dụng đã có bằng chứng của các kiểm soát, ví dụ xác thực quyền, chống xử lý giao dịch lặp, ràng buộc dữ liệu, cảnh báo và phương án khôi phục.

Ví dụ việc bổ sung **idempotency key** hợp lệ và kiểm tra hiệu lực khóa ở API thanh toán có thể làm giảm khả năng thu tiền hai lần. Nhưng nhóm chỉ nên hạ L khi có bằng chứng kiểm thử, vận hành hoặc đánh giá kỹ thuật cho thấy biện pháp đó thực sự hoạt động trong các điều kiện liên quan. Một dòng “đã có kiểm soát” trong tài liệu không tự động giảm rủi ro.

~~~mermaid
flowchart TD
    A["Kịch bản rủi ro sản phẩm"] --> B["Ước lượng L và I ban đầu"]
    B --> C["Ưu tiên và chọn hành động"]
    C --> D["Thiết kế kiểm thử / biện pháp phòng ngừa"]
    D --> E["Thu thập bằng chứng"]
    E --> F["Đánh giá L và I còn lại"]
    F --> G{"Trong ngưỡng chấp nhận?"}
    G -- "Chưa" --> C
    G -- "Có, được phê duyệt" --> H["Theo dõi và đánh giá lại"]
~~~

Kiểm thử **cung cấp thông tin** về rủi ro và phát hiện khiếm khuyết; kiểm thử tự nó **không xóa** một defect hay đảm bảo không còn failure. Hành động giảm rủi ro có thể bao gồm sửa thiết kế, sửa code, thêm cơ chế phòng ngừa/phục hồi, giảm mức tiếp xúc hoặc thay đổi quy trình; sau đó cần kiểm chứng tác dụng.

## 5. Ví dụ xuyên suốt: ưu tiên rủi ro ở hệ thống bán hàng trực tuyến

Giả sử sản phẩm có các khả năng: duyệt giỏ, nhập mã giảm giá, đặt đơn, thanh toán qua nhà cung cấp và xem lịch sử đơn. Bản phát hành mới thay đổi phép tính khuyến mãi và cách xử lý yêu cầu thanh toán. Nhóm muốn quyết định nơi kiểm thử sâu trước ngày phát hành.

Các điểm **L/I chỉ để minh họa** cách thảo luận, chưa phải đánh giá cho một sản phẩm thật; cần xác minh theo code, thống kê lỗi, người dùng và kiểm soát thực tế.

| ID | Rủi ro sản phẩm và hậu quả | L | I | Điểm | Cơ sở đánh giá ban đầu |
| --- | --- | ---: | ---: | ---: | --- |
| **R1** | Tính sai mức giảm ở biên/trần → tổng thanh toán sai | 4 | 4 | **16** | Logic vừa đổi; có nhiều nhánh ngưỡng và số tiền |
| **R2** | API cho xem đơn của người khác → lộ dữ liệu cá nhân | 2 | 5 | **10** | Có kiểm tra quyền nhưng cần xác minh ở đường API mới |
| **R3** | Trang giỏ chậm khi tải cao → khách bỏ giỏ | 4 | 2 | **8** | Truy cập thường xuyên, tải tăng; có khả năng phục hồi đơn giản |
| **R4** | Gửi lại yêu cầu thanh toán → thu tiền hai lần | 3 | 5 | **15** | Đường xử lý retry mới, phụ thuộc mạng và nhà cung cấp |
| **R5** | Icon khuyến mãi lệch nhẹ trên một màn hình | 5 | 1 | **5** | Dễ thấy, ít ảnh hưởng việc hoàn thành nghiệp vụ |

**Cách ra quyết định:** R1 và R4 là ưu tiên kiểm thử sâu vì rủi ro tài chính. R2 cũng cần đưa vào vòng kiểm thử bảo mật bắt buộc do **impact mức 5**, dù điểm thấp hơn R1. R3 cần phép đo tải phù hợp; R5 có thể kiểm tra ở mức nhẹ hơn sau khi các rủi ro quan trọng được xử lý. Nếu có bằng chứng R2 đã bị khai thác, phải điều chỉnh likelihood và ưu tiên ngay; điểm chấm không phải nhãn cố định.

### 5.1. Biến R1 thành phép thử tính tiền

**Rủi ro:** giá trị ngay sát ngưỡng hoặc trên trần làm tính tiền sai, ảnh hưởng khách và doanh thu.

**Giả định oracle cho ví dụ:** SALE10 giảm 10% **tiền hàng từ 500.000 VND**, tối đa 100.000 VND; phí vận chuyển 30.000 VND không được giảm; không có thuế hoặc phụ phí; mọi giá trị kiểm tra bên dưới là số nguyên VND có kết quả giảm nguyên.

| Điều kiện kiểm thử | Tiền hàng | Giảm giá kỳ vọng | Tổng kỳ vọng đã cộng 30.000 VND phí |
| --- | ---: | ---: | ---: |
| Dưới ngưỡng | 400.000 | 0 | 430.000 |
| Đúng ngưỡng | 500.000 | 50.000 | 480.000 |
| Trường hợp thường gặp | 600.000 | 60.000 | 570.000 |
| Chạm trần giảm | 1.000.000 | 100.000 | 930.000 |
| Vượt trần giảm | 1.500.000 | 100.000 | 1.430.000 |

Không nên tự đưa ra kết quả cho tiền hàng tạo số giảm lẻ nếu đặc tả chưa chốt **quy tắc làm tròn**. Đây là khoảng trống cần làm rõ trước khi đánh giá PASS/FAIL.

Năm thành phần của phép thử R1:

- **Đối tượng:** phép tính giảm giá, hiển thị và lưu tổng thanh toán khi áp SALE10.
- **Điều kiện:** tài khoản hợp lệ; mã còn hiệu lực; dữ liệu tiền hàng như bảng; phí cố định; staging và thanh toán giả lập; không có khuyến mãi khác.
- **Thao tác:** tạo giỏ, áp mã, kiểm tra checkout, xác nhận đơn trong sandbox.
- **Quan sát:** số giảm, phí và tổng hiển thị; tổng trong phản hồi API/đơn được lưu; phiên bản build và ID đơn.
- **Kết luận:** so từng điểm quan sát với oracle độc lập; **FAIL** nếu có sai lệch xác minh được, **BLOCKED** nếu điều kiện không cho chạy, **INCONCLUSIVE** nếu thiếu oracle hoặc chứng cứ.

Chạy các trường hợp trên ở unit có thể phát hiện sai phép tính; kiểm thử integration và end-to-end bổ sung bằng chứng về truyền số tiền giữa dịch vụ, hiển thị và lưu đơn. Chỉ unit PASS chưa đủ chứng minh dữ liệu thanh toán cuối cùng đúng.

### 5.2. Biến R4 thành phép thử xử lý yêu cầu lặp

**Rủi ro:** hai lần gửi cùng một hành động thanh toán có thể tạo hai khoản thu cho một đơn.

Một kịch bản thiết kế:

1. Chuẩn bị đơn **O-100** chưa thanh toán, tài khoản thử, cổng thanh toán sandbox và cơ chế quan sát số giao dịch.
2. Định nghĩa trước oracle: theo hợp đồng nghiệp vụ giả định, **một lần xác nhận ý định thanh toán của đơn chỉ được tạo tối đa một giao dịch thu thành công**, ngay cả khi client gửi lặp cùng khóa idempotency hợp lệ.
3. Gửi hai yêu cầu tương đương với **cùng khóa idempotency** gần như đồng thời; ở một phép thử khác, giả lập client không nhận được phản hồi lần đầu rồi gửi lại theo chính sách retry được hỗ trợ.
4. Quan sát phản hồi của cả hai yêu cầu, trạng thái đơn, số giao dịch thanh toán sandbox và các ID liên kết.
5. Kết luận PASS chỉ khi dữ liệu xác nhận **không có thu trùng** và hành vi phản hồi phù hợp hợp đồng đã chốt; FAIL nếu phát sinh hai giao dịch thu thành công cho cùng ý định thanh toán; BLOCKED nếu sandbox không cho quan sát kết quả.

Test này đánh vào **tình huống kích hoạt** và **hậu quả thực tế**. Nó cần được chạy trong môi trường thử nghiệm với giao dịch mô phỏng, không dùng tiền thật. Không được giả định rằng mọi API đều hỗ trợ idempotency key; tính chất đó phải nằm trong hợp đồng thực tế. Nếu không có hợp đồng, cần chốt chính sách xử lý retry trước.

### 5.3. Biến R2 thành phép thử kiểm soát truy cập

**Rủi ro:** người A truy cập trái phép đơn của người B bằng cách thay ID trong yêu cầu API.

Chuẩn bị hai tài khoản thử độc lập, mỗi tài khoản sở hữu đơn riêng. Người A gửi yêu cầu đến ID đơn của B. **Oracle** phải xuất phát từ chính sách phân quyền: A không được xem dữ liệu của B, kể cả qua API trực tiếp. Quan sát cả trạng thái HTTP, nội dung phản hồi, trường dữ liệu trả về và log liên quan; yêu cầu **không làm lộ thông tin đơn** dù mã lỗi cụ thể có thể khác theo hợp đồng API. Cần thêm các trường hợp quyền bị thu hồi, token hết hạn hoặc phân quyền theo vai trò nếu hệ thống áp dụng.

Do tác động có thể nghiêm trọng, rủi ro này nên được đánh giá ở lớp API/integration, không chỉ qua việc “giao diện không hiện nút”. Một UI ẩn nút không bảo đảm backend từ chối truy cập.

### 5.4. Từ danh sách rủi ro đến bảng kiểm thử có thể giao việc

| ID rủi ro | Trọng tâm kiểm thử | Cấp độ/loại kiểm thử | Bằng chứng cần có | Tiêu chí dừng hoặc chuyển quyết định |
| --- | --- | --- | --- | --- |
| R1 | Biên ngưỡng, trần, nhất quán tổng tiền | Unit + integration + end-to-end chức năng | Các giá trị kỳ vọng/thực tế ở UI, API và đơn đã lưu | Không còn sai lệch số tiền nghiêm trọng chưa xử lý |
| R2 | Quyền sở hữu đơn và truy cập API trái phép | API/integration bảo mật, kiểm tra âm | Phản hồi không chứa dữ liệu của tài khoản khác | Không có lỗ hổng lộ dữ liệu chưa được chấp thuận |
| R3 | Thời gian đáp ứng ở tải đại diện | Kiểm thử hiệu năng | Phân phối thời gian, tỷ lệ lỗi, cấu hình tải | Đạt mục tiêu hiệu năng được thống nhất trước |
| R4 | Retry, gửi đồng thời, trạng thái giao dịch | Integration, end-to-end, phục hồi | Số giao dịch thu, ID giao dịch, trạng thái đơn, log | Không phát sinh thu trùng trong các điều kiện đã kiểm chứng |
| R5 | Hiển thị icon ở màn hình liên quan | UI/thủ công hoặc ảnh so sánh | Ảnh/bản ghi khác biệt ở thiết bị mục tiêu | Chấp nhận theo tiêu chí UI và mức ưu tiên sản phẩm |

Mỗi hàng cần được nối tới **test case cụ thể, chủ sở hữu, phiên bản sản phẩm, kết quả chạy và defect**. Bảng chỉ mô tả kế hoạch dựa trên rủi ro; nó không chứng minh đã có đủ test hoặc các tiêu chí dừng đã được phê duyệt.

## 6. Nhận diện rủi ro có hệ thống thay vì chỉ dựa vào trực giác

### 6.1. Đi từ hành trình người dùng và tài sản quan trọng

Vẽ luồng từ đầu đến cuối: người dùng đăng nhập, tạo nội dung, gửi dữ liệu, thanh toán, nhận phản hồi. Ở mỗi bước, hỏi:

- Nếu **không thực hiện được**, ai bị ảnh hưởng và thiệt hại ra sao?
- Nếu **thực hiện sai**, dữ liệu, số tiền, quyền hoặc trạng thái nào bị sai?
- Nếu **thực hiện lặp**, giao dịch có bị tạo nhiều lần hay trừ số lượng sai không?
- Nếu **xảy ra sai thứ tự**, hệ thống có rơi vào trạng thái không hợp lệ?
- Nếu **phụ thuộc chậm hoặc thất bại**, hệ thống xử lý thế nào?
- Nếu **tác nhân không có quyền** thực hiện cùng thao tác, dữ liệu và quyền có được bảo vệ?
- Nếu **người dùng hoặc thiết bị khác biệt**, chức năng có vẫn dùng được?

Sơ đồ tình huống:

~~~mermaid
flowchart LR
    A["Hành trình người dùng"] --> B["Chức năng và tài sản quan trọng"]
    B --> C["Điều kiện có thể sai"]
    C --> D["Failure có thể quan sát"]
    D --> E["Hậu quả / Impact"]
    C --> F["Khả năng xảy ra / Likelihood"]
    E --> G["Đánh giá rủi ro và ưu tiên"]
    F --> G
    G --> H["Kiểm thử và biện pháp kiểm soát"]
~~~

### 6.2. Nguồn bằng chứng để tránh chấm điểm tùy tiện

Thu thập từ nhiều góc nhìn, tùy quyền truy cập và quy trình tổ chức:

- **Tài liệu yêu cầu và tiêu chí chấp nhận:** luồng cốt lõi, chính sách nghiệp vụ, quyền truy cập, yêu cầu hiệu năng và trách nhiệm dữ liệu.
- **Thay đổi sản phẩm:** code mới, cấu hình mới, API hoặc thư viện nâng phiên bản, dịch vụ mới tích hợp, feature flag và migration.
- **Lịch sử chất lượng:** defect lặp lại, incident, log vận hành, tỷ lệ hoàn tiền, phản hồi hỗ trợ và báo cáo sự cố.
- **Thiết kế kỹ thuật:** ranh giới dịch vụ, xử lý bất đồng bộ, cache, queue, giao dịch, tính nhất quán dữ liệu và retry.
- **Đặc điểm sử dụng thực tế:** số người dùng, tần suất thao tác, thiết bị, đường mạng, thời gian cao điểm và các nhóm người dùng dễ bị tác động.
- **Chuyên gia liên quan:** product owner, kỹ sư, QA, vận hành, bảo mật, hỗ trợ khách hàng và người am hiểu quy định.

Những nguồn này có thể không đồng nhất: môi trường staging ổn định nhưng production lỗi dưới tải lớn; mã nguồn có biện pháp bảo vệ nhưng vận hành từng có sự cố cấu hình. Hãy ghi **bằng chứng mâu thuẫn và mức tự tin**, thay vì chỉ chọn dữ liệu ủng hộ nhận định ban đầu.

### 6.3. Ghi sổ đăng ký rủi ro (risk register) đơn giản

Một dòng rủi ro có thể chứa:

| Trường | Mục đích |
| --- | --- |
| ID, phiên bản/phạm vi | Định danh ổn định, tránh nhầm rủi ro giữa các release |
| Kịch bản, hậu quả | Mô tả điều có thể sai và ai bị ảnh hưởng |
| Điều kiện kích hoạt | Giúp tạo dữ liệu và test case thực tế |
| L, I, bằng chứng, mức tự tin | Cho biết vì sao chấm như vậy và còn chưa chắc điều gì |
| Kiểm soát hiện có | Nhận diện biện pháp phòng ngừa/phát hiện/khôi phục |
| Mức ưu tiên và ngoại lệ | Giải thích thứ tự kiểm thử và quy tắc tác động tới hạn |
| Hành động và chủ sở hữu | Ai thiết kế test, sửa code, giám sát hoặc quyết định |
| Bằng chứng kiểm thử và defect | Liên kết thực thi, kết quả và phát hiện |
| Rủi ro còn lại, ngày rà soát | Ghi quyết định tiếp tục chấp nhận, giảm hoặc điều tra |

Ví dụ bản ghi ngắn:

~~~text
ID: R4
Scope: release checkout mới, thanh toán sandbox
Scenario: retry/gửi đồng thời có thể thu tiền hai lần cho một đơn
Likelihood: 3/5 (chưa kiểm chứng đủ race condition)
Impact: 5/5 (ảnh hưởng tiền và niềm tin khách hàng)
Priority: cần xử lý theo ngoại lệ Impact=5
Evidence: thay đổi cơ chế retry, chưa có kết quả stress/concurrency test
Action: thiết kế test lặp/simultaneous request; kiểm tra idempotency
Owner: nhóm Checkout + QA + đại diện thanh toán
Residual risk: chưa đánh giá; cần kết quả kiểm thử và bằng chứng kiểm soát
~~~

Những giá trị trên là ví dụ học tập. Trong thực tế, mỗi rủi ro nên có **một người/nhóm chịu trách nhiệm** và có điểm hẹn rà soát khi nhận thêm thông tin; không được coi điểm chấm một lần là đúng mãi.

## 7. Ước lượng và ưu tiên khi thông tin không đầy đủ

Các nhóm thường phải chấm rủi ro trước khi có đầy đủ production data. Có thể tiến hành bằng một buổi thảo luận ngắn, theo thứ tự:

1. **Chốt bối cảnh:** release, đối tượng người dùng, thời hạn đánh giá và tính năng nằm trong phạm vi.
2. **Định nghĩa sự kiện thất bại và hậu quả:** tránh thảo luận trên những nhãn mơ hồ như “module không ổn”.
3. **Chấm impact trước:** xác định điều tệ nhất có căn cứ nếu sự kiện xảy ra; kiểm tra yếu tố an toàn, bảo mật và dữ liệu khó phục hồi.
4. **Chấm likelihood:** ghi bằng chứng về mức tiếp xúc, lịch sử, thay đổi và kiểm soát hiện tại.
5. **Ghi mức chắc chắn:** phân biệt rủi ro ít khả năng xảy ra với rủi ro **chưa có đủ chứng cứ**.
6. **Ưu tiên và hành động:** chọn test case, bảo vệ kỹ thuật, người phụ trách; áp dụng quy tắc ngoại lệ cho hậu quả tới hạn.
7. **Rà soát sau bằng chứng mới:** điều chỉnh đánh giá nếu test tìm được defect, sửa lỗi, có incident hoặc thay đổi kiến trúc.

### 7.1. Khi hai người chấm điểm khác nhau

Giả sử QA đánh giá R4 **L = 4** vì vừa đổi retry, còn kỹ sư phát triển đánh giá **L = 2** vì tin cơ chế idempotency đã có. Đừng lấy trung bình ngay thành 3. Hãy hỏi: cơ chế đó nằm ở service nào; có kiểm tra tính duy nhất trong giao dịch đồng thời không; có log hay test tái hiện không; dữ liệu staging có phản ánh retry thực tế không?

Nếu chưa đủ bằng chứng, có thể ghi **L tạm thời 2–4, độ tin cậy thấp**, ưu tiên một phép thử đồng thời có khả năng giải quyết sự bất đồng. Sự khác biệt về đánh giá cho thấy **thiếu thông tin cần thu thập**, không nhất thiết có người đúng, người sai.

### 7.2. Phân biệt mức rủi ro với quyết định phát hành

**Chấp nhận rủi ro** là quyết định có trách nhiệm của người có thẩm quyền dựa trên quy định, tiêu chí chất lượng, biện pháp giảm thiểu và mức rủi ro còn lại đã biết. QA cung cấp dữ liệu và cảnh báo; việc “test case đã PASS” không đồng nghĩa mọi rủi ro liên quan đã được chấp nhận.

Một rủi ro có thể được:

- **Giảm thiểu:** sửa logic, bổ sung kiểm soát và kiểm chứng lại.
- **Tránh:** bỏ hoặc thay đổi chức năng/luồng gây rủi ro.
- **Chuyển giao một phần:** sử dụng nhà cung cấp/dịch vụ có hợp đồng phù hợp, nhưng vẫn phải quản lý rủi ro còn lại với người dùng.
- **Chấp nhận có điều kiện:** ghi rõ phạm vi, lý do, chủ sở hữu, biện pháp giám sát và điều kiện rà soát.

Không nên dùng chỉ số điểm để “hợp thức hóa” việc bỏ qua tình huống có khả năng gây hại nghiêm trọng; yêu cầu an toàn, pháp lý hoặc tiêu chí dừng bắt buộc phải được xử lý theo quy trình phù hợp.

## 8. Từ ưu tiên rủi ro đến chiến lược kiểm thử

### 8.1. Chọn cấp độ kiểm thử theo nơi failure có thể phát sinh

| Nguồn rủi ro | Cấp độ phù hợp | Vì sao |
| --- | --- | --- |
| Điều kiện biên trong thuật toán | **Unit** | Nhanh, kiểm tra nhiều giá trị chính xác và cô lập |
| Truyền dữ liệu giữa hai dịch vụ | **Integration/API** | Bắt lỗi hợp đồng, định dạng, quyền và cách xử lý phụ thuộc |
| Sai trạng thái xuyên suốt quy trình | **System/end-to-end** | Xác minh hành vi người dùng nhìn thấy và dữ liệu cuối cùng |
| Độ phù hợp mục tiêu nghiệp vụ | **Acceptance/validation** | Đánh giá theo nhu cầu thực tế và tiêu chí chấp nhận |
| Chậm, tải lớn, phục hồi | **Performance/reliability** | Cần tải, lỗi phụ thuộc và số đo trong môi trường có ý nghĩa |
| Xâm phạm quyền và dữ liệu | **Security** ở API, hệ thống và kiến trúc liên quan | Bảo đảm kiểm tra ở ranh giới thực thi quyền, không chỉ UI |

Các cấp độ bổ sung cho nhau. Với R4, unit kiểm tra logic phát hiện khóa lặp chưa thay thế phép thử đồng thời qua API; với R2, chỉ xác minh nút “Xem đơn” đã bị ẩn trên UI chưa đủ để kết luận API bảo vệ dữ liệu.

### 8.2. Thiết kế dữ liệu và môi trường theo tình huống kích hoạt

Ví dụ rủi ro **nhầm tiền hàng ở biên** cần các giá trị ngay dưới, đúng và trên ngưỡng; rủi ro **dùng mã sai quyền** cần hai nhóm tài khoản và đơn sở hữu khác nhau; rủi ro **thất bại thanh toán** cần sandbox trả phản hồi chậm, timeout hoặc từ chối; rủi ro **tải lớn** cần mẫu tải và điều kiện tài nguyên gần bối cảnh thực tế.

Sự chuẩn bị đó làm rõ:

- **Tiền điều kiện:** trạng thái tồn tại trước khi chạy.
- **Thao tác kích hoạt:** hành động khiến failure có cơ hội xuất hiện.
- **Oracle:** kết quả mong đợi từ đặc tả/hợp đồng, không suy ra từ kết quả đang quan sát.
- **Điểm đo:** UI, API, database, log hoặc trạng thái phụ thuộc theo đúng mục tiêu.
- **Bằng chứng:** đầu vào, phiên bản, timestamp, ID yêu cầu, expected/actual và kết quả PASS/FAIL/BLOCKED/INCONCLUSIVE.

Không cần kiểm thử mọi trạng thái của mọi thuộc tính. Độ sâu nên tăng ở những **biên, tổ hợp, quyền, trạng thái đồng thời và đường phục hồi** có khả năng hoặc hậu quả cao.

### 8.3. Kiểm thử thủ công và tự động góp phần khác nhau

**Kiểm thử thủ công** hữu ích để khám phá rủi ro chưa nghĩ tới, quan sát tương tác, dễ dùng, các hành vi mới và những tình huống oracle cần đánh giá bởi con người. **Kiểm thử tự động** hữu ích cho quy tắc ổn định, dữ liệu biên, regression, quyền truy cập qua API và kịch bản lặp nhiều lần.

Không có công thức “rủi ro cao = phải tự động hóa mọi thứ”. Rủi ro cao cần **phép kiểm chứng đáng tin cậy**; chọn tự động hóa khi lợi ích lặp lại, mức ổn định và khả năng quan sát đủ tốt. Các kiểm thử đồng thời và hiệu năng cần công cụ/môi trường thích hợp; việc lặp 100 lần một UI test đơn giản không tự động chứng minh xử lý race condition an toàn.

### 8.4. Khi nào một rủi ro được xem là đã kiểm tra đủ?

Câu trả lời phụ thuộc mức tác động, độ tin cậy của oracle, điều kiện đã bao phủ, bằng chứng kiểm soát và tiêu chí phát hành. Ví dụ với R1, một bộ test tính tiền có thể bao phủ ngưỡng, trần và việc lưu đơn; với R4 cần bằng chứng khi retry và đồng thời; với R2 cần chứng minh backend chặn đọc trái quyền.

Một rủi ro được **đánh giá và đã có bằng chứng kiểm thử** vẫn có thể tồn tại. Trạng thái nên phân biệt:

| Trạng thái theo rủi ro | Diễn giải |
| --- | --- |
| Chưa đánh giá | Mới nhận diện, chưa có L/I hoặc hậu quả rõ |
| Đã đánh giá, chưa kiểm thử | Đã chọn ưu tiên nhưng thiếu bằng chứng thực thi |
| Đang kiểm thử | Có test case, đang chạy hoặc đang phân tích kết quả |
| Có thất bại/defect | Đã phát hiện sai lệch cần xử lý hay đánh giá chấp nhận |
| Đã kiểm chứng kiểm soát | Có bằng chứng phù hợp cho phạm vi và điều kiện xác định |
| Chấp nhận rủi ro còn lại | Quyết định được ghi nhận bởi người có thẩm quyền, kèm hạn chế và theo dõi |

Đừng gắn “đã hết rủi ro” chỉ vì mọi test đã PASS: kiểm thử luôn lấy mẫu từ không gian trạng thái rất lớn và có thể còn hạn chế ở oracle hoặc môi trường.

## 9. Đo mức bao phủ theo rủi ro và báo cáo trung thực

Một dashboard chỉ ghi “90% test case PASS” có thể gây hiểu nhầm: 90 bài dễ đều PASS nhưng hai tình huống **lộ dữ liệu** và **thu tiền trùng** chưa được kiểm tra. Hãy theo dõi thêm:

1. **Các rủi ro có impact cao đã được nhận diện và có chủ sở hữu chưa?**
2. **Mỗi rủi ro quan trọng đã có test case gắn mã, điều kiện, oracle và kết quả chưa?**
3. **Các dữ liệu biên, trường hợp âm, phân quyền, cạnh tranh đồng thời và phục hồi đã được xem xét theo bối cảnh chưa?**
4. **Defect/incident mở nào làm rủi ro còn lại tăng?** Có hành động và ngày xử lý không?
5. **Phần chưa kiểm tra được vì môi trường hoặc thiếu yêu cầu là gì?** Có quyết định chấp nhận rõ ràng không?

Có thể tính **tỷ lệ số rủi ro ưu tiên cao được gắn kết quả kiểm thử hợp lệ**:

~~~text
Số rủi ro ưu tiên cao có đủ bằng chứng theo tiêu chí đã chốt
----------------------------------------------------------- × 100%
       Tổng số rủi ro ưu tiên cao đã nhận diện
~~~

Ví dụ xác định 6 rủi ro quan trọng, mới có đủ bằng chứng cho 4 thì kết quả là **4/6 ≈ 66,7% theo tiêu chí của nhóm**. Con số này **không có nghĩa hệ thống an toàn 66,7%** và chưa nói gì về sự đầy đủ của danh sách rủi ro hay chất lượng oracle. Cần liệt kê hai rủi ro còn trống, đặc biệt nếu có I = 5.

Nếu dùng cách tính **bao phủ có trọng số rủi ro**, phải công bố cách gán trọng số và tiêu chí “đã đủ bằng chứng”. Ví dụ tổng điểm L × I của năm rủi ro R1–R5 là **16 + 10 + 8 + 15 + 5 = 54**. Nếu chỉ R1, R3 và R5 đã có bằng chứng, tổng trọng số là **16 + 8 + 5 = 29**, tức **29/54 ≈ 53,7%** theo thang minh họa. Tuy nhiên hai rủi ro tác động tới hạn R2, R4 còn thiếu bằng chứng; tỷ lệ 53,7% không thể được diễn giải như “đã xử lý hơn nửa nguy cơ thực tế”.

Khi báo cáo quyết định phát hành, nên nêu **tên rủi ro quan trọng, hậu quả, bằng chứng, defect mở, rủi ro còn lại và người chấp thuận**. Các tỷ lệ chỉ hỗ trợ trao đổi; tuyệt đối không thay thế mô tả những tình huống có thể gây hậu quả nghiêm trọng.

## 10. Những ngộ nhận cần tránh

| Ngộ nhận | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| “Có 5 điểm likelihood tức 100% sẽ xảy ra” | Thang 1–5 là định tính/thuộc thứ bậc | Ghi tiêu chí và bằng chứng; chỉ dùng % khi có mô hình xác suất đáng tin |
| “Điểm thấp là an toàn để bỏ qua” | Impact rất cao có thể bị che bởi likelihood thấp | Quy tắc ngoại lệ với hậu quả tới hạn và nghĩa vụ bắt buộc |
| “Bug nghiêm trọng thì chắc xuất hiện thường xuyên” | Severity/impact và likelihood khác nhau | Chấm riêng hậu quả và điều kiện kích hoạt |
| “Nhiều bug đã đóng nghĩa là rủi ro đã về 0” | Còn những trạng thái chưa kiểm tra, kiểm soát chưa được chứng minh | Đánh giá residual risk và giám sát thực tế |
| “100% code coverage là đủ” | Đi qua code không bảo đảm oracle hay assertion đúng | Kết hợp bao phủ yêu cầu, dữ liệu, rủi ro và quan sát |
| “Đã chạy test nhưng môi trường hỏng thì tính PASS” | Không có quan sát hợp lệ | Ghi BLOCKED, tái chạy khi có điều kiện |
| “Risk score = xác suất × số tiền thiệt hại chính xác” | Thang thứ bậc 1–5 không có ý nghĩa số học đó | Dùng như công cụ xếp hạng; nếu lượng hóa cần đơn vị, dữ liệu và mô hình riêng |
| “Chỉ QA chịu trách nhiệm rủi ro” | Rủi ro liên quan yêu cầu, kiến trúc, vận hành và quyết định sản phẩm | Chia sẻ đánh giá giữa QA, kỹ thuật, product, vận hành và bảo mật |

## 11. Bài tập thực hành: chọn ưu tiên trong một nền tảng học trực tuyến

Giả sử một nền tảng học trực tuyến mới sửa luồng nộp bài, chấm điểm và xuất báo cáo. Nhóm đề xuất bốn rủi ro:

| ID | Kịch bản | L (1–5) | I (1–5) |
| --- | --- | ---: | ---: |
| **A** | Sau khi nhấn nộp ở mạng chập chờn, bài làm có thể bị mất mà giao diện vẫn báo thành công | 3 | 5 |
| **B** | Logo trong email xác nhận hiển thị lệch ở một số ứng dụng thư | 4 | 1 |
| **C** | Người học có thể xem kết quả chi tiết của lớp khác bằng cách đổi ID API | 2 | 5 |
| **D** | Xuất báo cáo điểm cuối kỳ có thể chậm hơn mục tiêu trong giờ cao điểm | 4 | 3 |

**Yêu cầu:**

1. Tính điểm L × I và sắp thứ tự tham khảo.
2. Cho biết tình huống nào cần xem xét đặc biệt theo impact tới hạn ngay cả khi điểm không đứng đầu.
3. Viết năm thành phần của **một test case** cho rủi ro A hoặc C.
4. Chọn thêm một loại bằng chứng để điều chỉnh likelihood của hai rủi ro bạn cho là chưa chắc chắn.
5. Nếu kết quả một lần chạy PASS, có thể tuyên bố đã hết rủi ro A hoặc C không? Giải thích.

### Lời giải định hướng

| ID | Phép tính | Điểm | Nhận xét ưu tiên |
| --- | --- | ---: | --- |
| A | 3 × 5 | **15** | Mất bài làm là hậu quả rất nặng; cần kiểm thử gửi lặp, mất mạng và đối chiếu dữ liệu đã lưu |
| B | 4 × 1 | **4** | Thường xảy ra nhưng tác động nhỏ; kiểm tra giao diện theo mức phù hợp |
| C | 2 × 5 | **10** | Có nguy cơ vi phạm quyền riêng tư; áp dụng ngoại lệ impact = 5, kiểm thử API bắt buộc |
| D | 4 × 3 | **12** | Đo tải theo giờ cao điểm, ngưỡng và dữ liệu phù hợp |

Xếp theo **điểm thuần túy**: A (15), D (12), C (10), B (4). Khi áp dụng **quy tắc tác động tới hạn**, A và C đều cần xem xét trước khi quyết định phát hành; không được đưa C xuống sau D chỉ vì 10 nhỏ hơn 12 mà bỏ qua yêu cầu phân quyền.

Ví dụ năm thành phần cho **C**:

- **Đối tượng:** API trả kết quả bài tập theo ID, bao gồm kiểm tra quyền sở hữu/lớp.
- **Điều kiện:** tài khoản thử H1 thuộc lớp 1, H2 thuộc lớp 2; tồn tại kết quả của H2; quy tắc phân quyền xác nhận H1 không được xem kết quả của H2.
- **Thao tác:** đăng nhập H1, gọi API xem kết quả bằng ID của H2.
- **Quan sát:** trạng thái và body phản hồi, các trường dữ liệu, dấu vết truy cập nếu cần; không để lộ dữ liệu nhạy cảm trong báo cáo.
- **Kết luận:** PASS khi truy cập bị chặn mà không lộ kết quả của H2 theo oracle; FAIL khi dữ liệu của H2 được trả trái phép; BLOCKED nếu thiếu điều kiện/tài khoản để thực thi; INCONCLUSIVE nếu thiếu nguồn quy tắc hoặc bằng chứng.

Để điều chỉnh likelihood A, có thể thu **tần suất mạng gián đoạn** từ dữ liệu vận hành và tỷ lệ thất bại của phép thử nộp bài có mô phỏng retry. Với C, nên xem **kết quả đánh giá quyền API**, thiết kế xác thực/phân quyền và log truy cập bất thường trong phạm vi được cấp phép. Nếu dữ liệu chưa đại diện, vẫn ghi mức tự tin thấp.

Một lần PASS chỉ xác nhận hành vi trong **đúng phiên bản, điều kiện và các điểm quan sát đã chạy**. A còn có thể phát sinh khi đồng thời, mất kết nối ở bước khác hoặc backend mất dữ liệu; C còn có thể lộ qua endpoint khác hay phân quyền khác. Cần đánh giá độ bao phủ tình huống, biện pháp kiểm soát và rủi ro còn lại trước khi chấp nhận.

## 12. Checklist khi phân tích rủi ro cho một tính năng mới

- [ ] **Phạm vi** rõ: phiên bản, người dùng, thời hạn và môi trường đánh giá?
- [ ] **Kịch bản** mô tả được điều kiện kích hoạt, failure có thể xảy ra và hậu quả cụ thể?
- [ ] **Likelihood** dựa vào mức tiếp xúc, thay đổi, lịch sử, phụ thuộc, kiểm soát và bằng chứng thực tế?
- [ ] **Impact** xét tới chức năng, tài chính, dữ liệu, quyền riêng tư, vận hành, khả năng tiếp cận và an toàn khi phù hợp?
- [ ] **Thang đo** đã được nhóm thống nhất; không hiểu nhầm số thứ bậc thành phần trăm?
- [ ] **Ngoại lệ tác động tới hạn** đã được xem xét dù điểm L × I thấp?
- [ ] **Độ không chắc chắn** và các giả định được ghi lại, có hành động thu thập bằng chứng?
- [ ] **Kiểm thử ưu tiên** có dữ liệu, điều kiện, thao tác, oracle, điểm quan sát, cấp độ và chủ sở hữu cụ thể?
- [ ] **Kết quả và defect** được nối tới ID rủi ro, có bằng chứng từ bản build và môi trường xác định?
- [ ] **Rủi ro còn lại** được đánh giá lại sau biện pháp kiểm soát, có người chịu trách nhiệm chấp nhận hoặc giảm tiếp?
- [ ] **Báo cáo bao phủ** nêu những rủi ro quan trọng chưa có bằng chứng thay vì chỉ đếm test PASS?

**Ghi nhớ:** khi nói một rủi ro “cao”, hãy luôn giải thích **khả năng xảy ra dựa trên điều kiện và bằng chứng nào**, **hậu quả cụ thể nghiêm trọng đến đâu** và **cần phép kiểm thử hay kiểm soát nào để giảm sự không chắc chắn**. Điểm số giúp định hướng cuộc thảo luận; chất lượng quyết định nằm ở kịch bản rõ ràng, phép kiểm chứng phù hợp và sự minh bạch về rủi ro còn lại.
