# Rủi ro dự án và sự khác nhau với rủi ro của sản phẩm

## 1. Vì sao cần phân biệt hai loại rủi ro?

Trong kiểm thử phần mềm, câu “dự án này có nhiều rủi ro” chưa đủ để đưa ra hành động. Cùng một dự án có thể gặp hai tình huống rất khác nhau:

- **Môi trường kiểm thử chưa sẵn sàng** nên nhóm có nguy cơ trễ thời hạn phát hành. Đây chủ yếu là **rủi ro dự án** (*project risk*).
- **Hệ thống có thể tính sai tiền thanh toán** khi khách sử dụng mã giảm giá. Đây chủ yếu là **rủi ro sản phẩm** (*product risk*).

Loại rủi ro thứ nhất đe dọa **khả năng thực hiện và bàn giao công việc**; loại thứ hai đe dọa **chất lượng và giá trị của phần mềm được bàn giao**. Hai loại có thể liên quan, nhưng cần đánh giá và ứng phó riêng.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học đã tiếp cận các khái niệm *error, defect, failure*, *verification, validation*, các cấp độ và loại kiểm thử, thiết kế test case, dữ liệu, môi trường, thực thi và báo lỗi. Bài này bổ sung góc nhìn **rủi ro**: biết **nên kiểm tra điều gì trước**, **đâu là trở ngại của kế hoạch kiểm thử** và **bằng chứng nào giúp nhóm ra quyết định**.

Sau bài học, bạn có thể:

1. Định nghĩa rủi ro, phân biệt rủi ro với vấn đề đang xảy ra (*issue*) và với defect đã phát hiện.
2. Nhận diện rủi ro dự án và rủi ro sản phẩm trong cùng một bối cảnh.
3. Mô tả rủi ro theo cấu trúc **nguyên nhân/điều kiện → sự kiện không chắc chắn → hậu quả**.
4. Đánh giá khả năng xảy ra và mức tác động, ưu tiên hành động theo mức độ nguy hiểm và bằng chứng thực tế.
5. Chọn biện pháp xử lý tương ứng: giảm rủi ro triển khai dự án hay giảm rủi ro chất lượng sản phẩm bằng thiết kế, kiểm thử và kiểm soát khác.
6. Xây dựng một *risk register* nhỏ, truy vết từ rủi ro sản phẩm đến các test case và ghi nhận rủi ro còn lại.

> **Tình huống xuyên suốt:** Một nhóm đang phát triển hệ thống thương mại điện tử, chuẩn bị phát hành chức năng áp mã giảm giá và thanh toán. Mọi quy tắc nghiệp vụ, thời hạn và điểm rủi ro nêu trong ví dụ là **giả định để học**, không phải dữ liệu của một dự án có thật.

## 2. Trước tiên, hiểu đúng “rủi ro”

### 2.1. Rủi ro là sự không chắc chắn có thể gây hậu quả

Trong phạm vi kiểm thử và quản lý chất lượng, **rủi ro** là khả năng một sự kiện hay điều kiện chưa chắc chắn có thể gây tác động bất lợi đến mục tiêu. Một rủi ro thường được xem xét qua hai chiều:

- **Khả năng xảy ra** (*likelihood/probability*): tình huống có thể xuất hiện đến mức nào?
- **Mức tác động** (*impact/consequence*): nếu xảy ra, thiệt hại đối với mục tiêu sẽ lớn đến đâu?

Ví dụ:

- “Có thể không nhận được quyền truy cập môi trường staging trước ngày kiểm thử tích hợp, dẫn đến giảm thời gian chạy kiểm thử.” Mục tiêu bị ảnh hưởng là **kế hoạch dự án**.
- “Có thể hệ thống cho phép áp mã giảm giá hai lần vào một đơn hàng, dẫn đến sai số tiền phải thu.” Mục tiêu bị ảnh hưởng là **chất lượng sản phẩm và nghiệp vụ**.

Hai yếu tố quan trọng khi ghi rủi ro là **điều chưa chắc chắn** và **hậu quả cụ thể**. Câu “thiếu thời gian” quá chung; câu “nếu đối tác giao API thanh toán chậm hai tuần, nhóm không đủ thời gian kiểm thử tích hợp trước đợt phát hành” hữu ích hơn nhiều.

Trong quản trị dự án nói chung, tác động của sự không chắc chắn còn có thể là cơ hội tích cực; trong bài này, từ **rủi ro** được dùng theo nghĩa mối đe dọa đối với tiến độ hoặc chất lượng phần mềm.

### 2.2. Rủi ro, vấn đề đã xảy ra và defect khác nhau thế nào?

| Thuật ngữ | Trạng thái | Ví dụ | Cách xử lý chính |
| --- | --- | --- | --- |
| **Risk — Rủi ro** | Một khả năng chưa chắc chắn sẽ xảy ra | “Môi trường staging có thể bị mất kết nối trong tuần kiểm thử.” | Đánh giá xác suất/tác động, có biện pháp phòng ngừa và phương án dự phòng |
| **Issue — Vấn đề đang xảy ra** | Sự việc đã phát sinh và đang ảnh hưởng công việc | “Staging đang ngừng hoạt động từ sáng nay.” | Giao người xử lý, theo dõi tiến độ khắc phục và tác động hiện tại |
| **Defect / bug — Khiếm khuyết** | Sai lệch được phát hiện trong yêu cầu, thiết kế, mã nguồn hoặc hiện vật khác | “Hàm cộng dồn mã hai lần khi API nhận request lặp.” | Ghi nhận, phân tích, sửa và xác nhận sửa lỗi |
| **Failure — Biểu hiện sai khi chạy** | Hệ thống thực thi lệch khỏi hành vi kỳ vọng | “Đơn hàng được giảm tiền hai lần sau hai lần nhấn Áp dụng.” | Lưu bằng chứng, tái hiện, điều tra nguyên nhân, liên kết defect nếu có |

Một sự cố vừa xuất hiện không làm mọi rủi ro liên quan biến mất: staging đang hỏng là **issue hiện tại**, còn khả năng **trễ lịch phát hành vì không kiểm tra được hệ thống** vẫn là một rủi ro cần quản trị. Tương tự, khi phát hiện defect tính tiền, nhóm cần sửa defect và tiếp tục đánh giá rủi ro còn tồn tại ở các luồng chưa kiểm tra.

### 2.3. Công thức viết một phát biểu rủi ro tốt

Dùng mẫu:

**Do [điều kiện/nguyên nhân], có khả năng [sự kiện không chắc chắn], dẫn đến [tác động đến mục tiêu].**

Ví dụ rủi ro dự án:

> Do nhà cung cấp chưa cam kết ngày mở sandbox thanh toán, có khả năng nhóm không chạy được kiểm thử tích hợp đúng kế hoạch, dẫn đến rút ngắn thời gian kiểm thử hồi quy và trễ mốc phát hành.

Ví dụ rủi ro sản phẩm:

> Do quy tắc áp mã có nhiều trạng thái và có thể nhận request lặp, hệ thống có khả năng giảm tiền hai lần trên một đơn hàng, dẫn đến sai số tiền khách phải thanh toán và sai lệch đối soát.

Cả hai đều chỉ ra đối tượng chịu ảnh hưởng, vì vậy dễ chọn người phụ trách và biện pháp xử lý.

## 3. So sánh trực tiếp rủi ro dự án và rủi ro sản phẩm

| Tiêu chí | Rủi ro dự án (*project risk*) | Rủi ro sản phẩm (*product risk*) |
| --- | --- | --- |
| **Câu hỏi trung tâm** | Điều gì có thể khiến nhóm không hoàn thành hoặc bàn giao công việc như kế hoạch? | Điều gì có thể khiến phần mềm không đáp ứng yêu cầu, nhu cầu hoặc chất lượng mong đợi? |
| **Mục tiêu bị đe dọa** | Tiến độ, ngân sách, phạm vi, nguồn lực, năng lực thực thi, kế hoạch triển khai | Tính đúng đắn, độ tin cậy, hiệu năng, bảo mật, an toàn dữ liệu, khả năng sử dụng, khả năng tiếp cận |
| **Đối tượng chịu tác động trực tiếp** | Nhóm dự án, kế hoạch, nguồn lực, bên phối hợp, mốc bàn giao | Người dùng, dữ liệu, giao dịch, doanh nghiệp vận hành, hệ thống phụ thuộc |
| **Ví dụ** | Thiếu nhân sự QA, thay đổi yêu cầu sát hạn, không có staging, đối tác tích hợp giao chậm | Thanh toán sai, lộ thông tin, không lưu đơn, treo khi tải lớn, giao diện khó dùng |
| **Đầu mối quản trị thường gặp** | Project manager, delivery lead, test manager, chủ sở hữu phụ thuộc; trách nhiệm tùy mô hình nhóm | Product owner, kỹ sư phát triển, QA/test lead, kiến trúc sư, an ninh; thường cần phối hợp nhiều vai trò |
| **Biện pháp tiêu biểu** | Điều chỉnh lịch và nguồn lực, giải quyết phụ thuộc, có phương án dự phòng, cải thiện phối hợp | Làm rõ yêu cầu, cải tiến thiết kế, review mã, kiểm thử theo rủi ro, giám sát và cơ chế phục hồi |
| **Bằng chứng theo dõi** | Tiến độ, trạng thái môi trường, số ngày bị chặn, nhân lực sẵn có, cam kết đối tác | Test result, defect, log, số đo hiệu năng, kết quả kiểm tra bảo mật, khiếu nại hoặc dữ liệu vận hành |
| **Câu hỏi quyết định** | “Làm gì để vẫn hoàn thành và kiểm tra đủ trong điều kiện thực tế?” | “Chất lượng nào có nguy cơ không đạt và phải chứng minh/giảm rủi ro bằng cách nào?” |

**Mấu chốt:** Một câu chuyện có thể chứa **cả hai** loại. Phân loại theo **mục tiêu bị đe dọa trong phát biểu rủi ro**, không chỉ theo tên nguyên nhân.

Ví dụ, “API của đối tác chậm” có thể được diễn đạt thành:

1. **Rủi ro dự án:** đối tác giao API chậm → nhóm không hoàn tất kiểm thử tích hợp theo lịch.
2. **Rủi ro sản phẩm:** ứng dụng không xử lý timeout khi gọi API → người dùng bấm thanh toán nhưng không biết đơn đã tạo hay chưa.

Nguyên nhân liên quan đến cùng đối tác, nhưng hệ quả và cách quản trị khác nhau.

## 4. Nhận diện rủi ro trong thực tế

### 4.1. Các nhóm rủi ro dự án thường gặp

| Nhóm | Dấu hiệu/hoàn cảnh | Hậu quả có thể xảy ra | Gợi ý ứng phó |
| --- | --- | --- | --- |
| **Lịch trình và ước lượng** | Mốc giao tính năng quá sát, nhiều việc phụ thuộc tuần cuối | Không đủ thời gian kiểm thử hoặc phải dời phát hành | Xác định đường găng, đặt mốc kiểm tra sớm, dự phòng thời gian |
| **Nhân lực và kỹ năng** | Chỉ một người hiểu API thanh toán hoặc phụ trách automation | Tắc nghẽn khi người đó nghỉ, review và thực thi chậm | Chia sẻ kiến thức, ghép cặp, phân công người thay thế |
| **Yêu cầu thay đổi** | Điều kiện giảm giá được đổi nhiều lần sau khi thiết kế test | Test case lỗi thời, phải sửa lại code và tài liệu | Chốt phiên bản yêu cầu, phân tích tác động, cập nhật test oracle |
| **Môi trường, công cụ** | Staging không ổn định, thiếu thiết bị hoặc tài khoản | Không chạy hoặc không tái hiện được kiểm thử | Theo dõi tình trạng môi trường, chuẩn hóa dữ liệu, phương án dự phòng |
| **Phụ thuộc bên ngoài** | Chờ API, chứng thư, cấu hình hoặc phê duyệt từ đối tác | Bị chặn kiểm thử tích hợp và kế hoạch phát hành | Cam kết đầu mối/ngày bàn giao, mock tạm thời, kiểm thử hợp đồng |
| **Dữ liệu kiểm thử** | Không có bộ dữ liệu đại diện, khó reset trạng thái | Mất thời gian chuẩn bị, kết quả kiểm thử nhiễu | Seed dữ liệu có kiểm soát, script reset, bảo đảm quyền truy cập |
| **Phối hợp và ra quyết định** | Chưa rõ ai duyệt yêu cầu, ai xử lý defect ưu tiên | Tắc triage, chậm xác nhận tính đúng/sai | Chỉ định owner, quy trình escalation, tiêu chí chấp nhận |
| **Chất lượng quy trình** | Nhiều script kiểm thử không ổn định (*flaky*) | Báo động giả, tốn thời gian chạy lại, trì hoãn đánh giá | Ổn định fixture, giảm phụ thuộc thời gian, phân tích nguyên nhân |

Không phải mỗi khó khăn trên đều mặc nhiên là rủi ro đang tồn tại. Nhóm phải xét **bối cảnh, mức độ không chắc chắn và hậu quả**. Ví dụ, “chưa có môi trường” có thể là trạng thái bình thường ở đầu dự án nếu mốc sẵn sàng đã được thống nhất và vẫn còn nhiều thời gian.

### 4.2. Các nhóm rủi ro sản phẩm thường gặp

| Thuộc tính chất lượng | Câu hỏi nhận diện | Ví dụ hậu quả |
| --- | --- | --- |
| **Tính đúng chức năng (functional correctness)** | Quy tắc nghiệp vụ có thể bị tính hoặc thực hiện sai ở đâu? | Giảm tiền vượt mức trần; giá hiển thị khác tiền phải trả |
| **Tính toàn vẹn và nhất quán dữ liệu** | Dữ liệu có thể mất, trùng, lệch hoặc bị ghi hai lần? | Hai đơn hàng cho một lần thanh toán; thiếu bản ghi đối soát |
| **Bảo mật, quyền riêng tư** | Người không có quyền có thể xem hoặc sửa dữ liệu nào? | Lộ địa chỉ khách hàng; chỉnh sửa đơn của tài khoản khác |
| **Hiệu năng, khả năng mở rộng** | Hệ thống có đáp ứng thời gian và tải dự kiến? | Thanh toán timeout khi nhiều người dùng đồng thời |
| **Độ tin cậy và phục hồi** | Khi dịch vụ lỗi hoặc mất mạng, trạng thái có nhất quán? | Gửi thanh toán lại làm trừ tiền lần nữa |
| **Khả năng sử dụng và tiếp cận** | Người dùng có hiểu, thao tác và hoàn tất luồng quan trọng? | Thông báo lỗi không rõ; không thể áp mã bằng bàn phím |
| **Tương thích** | Chức năng có hoạt động đúng trên thiết bị, trình duyệt, phiên bản API cần hỗ trợ? | Nút thanh toán không bấm được trên thiết bị cụ thể |
| **Tuân thủ yêu cầu áp dụng** | Có quy định, hợp đồng hay chuẩn nội bộ bắt buộc nào? | Không đáp ứng yêu cầu lưu vết giao dịch hoặc xử lý dữ liệu |

Những nhóm trên gợi ý *nơi tìm rủi ro*, không có nghĩa một test case có thể kiểm tra hết tất cả. Cần kết hợp hiểu nghiệp vụ, kiến trúc, dữ liệu vận hành và phản hồi người dùng để xác định rủi ro thực sự đáng ưu tiên.

### 4.3. Tìm rủi ro từ đâu?

Một cuộc thảo luận ngắn giữa product owner, developer, tester, người vận hành và người phụ trách bảo mật có thể bắt đầu từ những nguồn sau:

- **Mục tiêu và yêu cầu:** Điều gì phải đúng để sản phẩm được chấp nhận? Quy tắc nào ảnh hưởng tiền, quyền truy cập hoặc dữ liệu?
- **Kiến trúc và luồng tích hợp:** Thành phần nào phụ thuộc dịch vụ ngoài, xử lý trạng thái hoặc giao dịch không đồng bộ?
- **Lịch sử:** Lỗi sản xuất, khiếu nại, sự cố môi trường và các lần trễ kế hoạch trước đó thường xuất hiện ở đâu?
- **Thay đổi hiện tại:** Tính năng nào mới, phức tạp, ít người hiểu, vừa được sửa nhiều hoặc có phạm vi ảnh hưởng rộng?
- **Độ phơi nhiễm:** Bao nhiêu người dùng và giao dịch đi qua luồng đó? Có thời điểm tăng tải đột biến không?
- **Khả năng phát hiện/phục hồi:** Nếu sai xảy ra, nhóm có quan sát được và có thể khôi phục hoặc hoàn tác không?

Người kiểm thử không cần tự quyết định toàn bộ mức rủi ro. Việc đánh giá tác động tài chính hoặc pháp lý cần người có hiểu biết và quyền quyết định tương ứng tham gia.

## 5. Rủi ro dự án có thể làm tăng rủi ro sản phẩm

Phân biệt hai loại không có nghĩa chúng hoàn toàn tách rời.

~~~mermaid
flowchart TD
    A["Sandbox thanh toán giao muộn"] --> B["Rủi ro dự án: ít thời gian kiểm thử tích hợp"]
    B --> C["Có thể bỏ sót ca lỗi timeout và gửi lại request"]
    C --> D["Rủi ro sản phẩm còn lại: thanh toán trùng hoặc trạng thái sai"]
    B --> E["Ứng phó dự án: dự phòng môi trường và điều chỉnh lịch"]
    D --> F["Ứng phó sản phẩm: thiết kế idempotency và kiểm thử tích hợp"]
~~~

Hãy đọc sơ đồ như một **chuỗi nguy cơ**, không phải kết luận rằng “giao muộn chắc chắn làm thanh toán trùng”. Khi môi trường bị chặn, số bằng chứng kiểm thử giảm; những rủi ro sản phẩm chưa được quan sát có thể **không giảm** như kế hoạch.

Cũng có chiều ngược lại: nếu phát hiện defect nghiêm trọng sát thời điểm phát hành, công việc sửa, kiểm thử lại và đánh giá ảnh hưởng có thể gây **rủi ro trễ tiến độ**. Lúc đó nhóm cần đồng thời quản trị defect/rủi ro sản phẩm và rủi ro dự án mới phát sinh.

Một quyết định tốt thường trả lời hai câu hỏi độc lập:

1. **Chúng ta có khả năng hoàn tất hoạt động kiểm thử theo kế hoạch không?**
2. **Dù kiểm thử được thực hiện, mức rủi ro còn lại của sản phẩm có chấp nhận được không?**

Chỉ trả lời “kịp deadline” không chứng minh sản phẩm đủ chất lượng. Chỉ trả lời “nhiều test pass” cũng không chứng minh kế hoạch phát hành không còn rủi ro.

## 6. Đánh giá khả năng xảy ra và mức tác động

### 6.1. Quy trình đánh giá tối thiểu

Sau khi phát biểu rủi ro rõ ràng, thực hiện lần lượt:

1. Xác định **mục tiêu/đối tượng bị ảnh hưởng**: lịch dự án, chi phí, tiền giao dịch, dữ liệu người dùng, v.v.
2. Ước lượng **khả năng xảy ra** dựa trên bằng chứng: lịch sử sự cố, độ phức tạp, tần suất dùng, phụ thuộc, mức thay đổi.
3. Ước lượng **tác động nếu xảy ra**: chậm bao nhiêu, bao nhiêu người bị ảnh hưởng, thiệt hại hoặc mức gián đoạn có thể lớn đến đâu.
4. Xác định **rủi ro ưu tiên**, đồng thời xem các yếu tố khác như tính bắt buộc, khả năng phát hiện, khả năng phục hồi và chi phí giảm thiểu.
5. Gắn **người chịu trách nhiệm, hành động và thời điểm xem lại**.

Ở giai đoạn học, có thể dùng **thang thứ bậc 1–5**. Thang này giúp nhóm thảo luận nhất quán; nó không biến nhận định chủ quan thành phép đo xác suất chính xác.

| Điểm | Khả năng xảy ra (P) | Tác động (I) |
| --- | --- | --- |
| **1 — Rất thấp** | Hiếm, ít bằng chứng cho thấy sẽ xuất hiện | Ảnh hưởng không đáng kể, dễ khôi phục |
| **2 — Thấp** | Ít khả năng theo dữ liệu hiện có | Bất tiện hoặc chậm nhẹ, ít người chịu ảnh hưởng |
| **3 — Trung bình** | Có thể xảy ra trong một số điều kiện | Cần sửa/lùi một phần công việc, tác động có thể nhìn thấy |
| **4 — Cao** | Có nhiều dấu hiệu hoặc đã xảy ra gần đây | Ảnh hưởng đáng kể đến mốc quan trọng hoặc nhiều người dùng |
| **5 — Rất cao** | Gần như chắc chắn trong điều kiện hiện tại | Tác động nghiêm trọng: gián đoạn luồng trọng yếu, tổn thất đáng kể hoặc không đáp ứng nghĩa vụ bắt buộc |

Điểm **P = 4** không có nghĩa là “80% chắc chắn xảy ra”. Điểm **I = 5** của một rủi ro dự án và một rủi ro sản phẩm cũng không nhất thiết có cùng đơn vị thiệt hại. Hãy thống nhất mô tả mức điểm trong phạm vi nhóm trước khi sử dụng.

### 6.2. Ma trận ưu tiên minh họa

Cách sàng lọc sơ bộ thường dùng là:

**Điểm sàng lọc R = P × I**

| P \\ I | 1 | 2 | 3 | 4 | 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **1** | 1 | 2 | 3 | 4 | 5 |
| **2** | 2 | 4 | 6 | 8 | 10 |
| **3** | 3 | 6 | 9 | 12 | 15 |
| **4** | 4 | 8 | 12 | 16 | 20 |
| **5** | 5 | 10 | 15 | 20 | 25 |

Một quy ước **chỉ phục vụ ví dụ**: 1–5 = cần theo dõi; 6–11 = cần hành động có kế hoạch; 12–25 = cần được ưu tiên thảo luận và xử lý. Tổ chức thật phải tự xác định tiêu chí chấp nhận rủi ro.

**Giới hạn quan trọng:** P và I ở đây là **thang thứ bậc**, nên tích P × I chỉ là công cụ *xếp hạng sơ bộ*, không phải xác suất nhân với giá trị tổn thất định lượng. Hai rủi ro cùng điểm 15 (P=3, I=5 và P=5, I=3) có thể cần xử lý rất khác nhau. Một rủi ro tác động đặc biệt nghiêm trọng đến an toàn, dữ liệu nhạy cảm hoặc nghĩa vụ bắt buộc vẫn có thể phải ưu tiên dù khả năng được đánh giá thấp.

### 6.3. Phân biệt rủi ro ban đầu và rủi ro còn lại

- **Rủi ro ban đầu (inherent/initial risk):** mức rủi ro trước khi xem xét hiệu quả biện pháp kiểm soát liên quan trong đánh giá hiện tại.
- **Rủi ro còn lại (residual risk):** mức rủi ro sau khi đã áp dụng và đánh giá hiệu lực các biện pháp kiểm soát.

Ví dụ giả định: rủi ro môi trường staging gián đoạn có P=4, I=4, điểm sàng lọc 16. Sau khi chuẩn bị môi trường dự phòng và diễn tập chuyển đổi, nhóm đánh giá lại P=2, I=4, điểm còn lại 8. Đây là **ước lượng có lý do**, không phải phép đo chứng minh xác suất thực giảm đúng một nửa.

Một bài kiểm thử **Pass** chỉ cung cấp bằng chứng trong phạm vi ca đó. Không nên tự động hạ rủi ro sản phẩm xuống 0 khi chưa xem các nhánh, môi trường, tải và điều kiện chưa được kiểm tra.

## 7. Tình huống thực hành xuyên suốt: phát hành chức năng áp mã giảm giá

Nhóm chuẩn bị phát hành một chức năng với **yêu cầu giả định**:

| Mã yêu cầu | Điều kiện cần đáp ứng |
| --- | --- |
| B1 | Mã **SAVE10** chỉ áp dụng khi tổng tiền hàng đủ điều kiện từ **500.000 VND**; phí giao hàng không tính vào ngưỡng |
| B2 | Mức giảm bằng **10% tiền hàng đủ điều kiện**, tối đa **100.000 VND**, làm tròn xuống đơn vị VND |
| B3 | Cùng một đơn hàng không được nhận giảm giá hai lần khi người dùng thao tác lặp hoặc request được gửi lại |
| B4 | Khi dịch vụ thanh toán không phản hồi, hệ thống phải xử lý trạng thái đơn và thông báo theo quy tắc đã được nghiệp vụ xác nhận |

Về dự án, nhóm có **ba tuần** để tích hợp dịch vụ đối tác, hoàn thiện kiểm thử và chuẩn bị phát hành. Nhóm chưa chắc chắn ngày sandbox thanh toán sẵn sàng. Các điều kiện này giúp tạo ví dụ có cả rủi ro dự án và sản phẩm.

### 7.1. Lập danh sách rủi ro và phân loại

| ID | Phát biểu rủi ro (rút gọn) | Loại | P | I | Điểm R |
| --- | --- | --- | ---: | ---: | ---: |
| **PJ-01** | Sandbox đối tác có thể giao chậm, làm thiếu thời gian kiểm thử tích hợp | Dự án | 4 | 4 | **16** |
| **PJ-02** | Quy tắc giảm giá có thể đổi sát hạn, làm test oracle và test case phải cập nhật nhiều lần | Dự án | 3 | 3 | **9** |
| **PD-01** | Hệ thống có thể chấp nhận đơn dưới 500.000 VND, làm giảm tiền trái chính sách | Sản phẩm | 3 | 4 | **12** |
| **PD-02** | Request áp mã lặp có thể giảm giá hai lần, dẫn đến sai tiền thanh toán | Sản phẩm | 3 | 5 | **15** |
| **PD-03** | Timeout thanh toán có thể tạo trạng thái đơn không nhất quán, dẫn đến đặt hoặc thu tiền trùng | Sản phẩm | 2 | 5 | **10** |

Các điểm P và I trên là **đánh giá minh họa** để thực hành phương pháp, không phải kết quả đo hay dự báo. Đặc biệt, **PD-03 có I=5** nên vẫn đòi hỏi chú ý dù điểm sàng lọc 10 thấp hơn PJ-01.

**Phân tích:** PJ-01 ưu tiên giải quyết điều kiện kiểm thử để bảo đảm nhóm có bằng chứng trước phát hành; PD-02 ưu tiên rà thiết kế và kiểm thử khả năng chống thao tác/request lặp. Dùng một hành động chung như “chạy thêm test” sẽ không giải quyết trọn vẹn cả hai.

### 7.2. Chọn biện pháp phù hợp với từng loại rủi ro

| ID | Biện pháp giảm khả năng xảy ra hoặc tác động | Phương án khi rủi ro xảy ra | Bằng chứng để đánh giá lại |
| --- | --- | --- | --- |
| PJ-01 | Thống nhất mốc sandbox, dùng mock/contract test từ sớm, chuẩn bị cấu hình staging | Escalate với đối tác, điều chỉnh phạm vi/lịch kiểm thử tích hợp và quyết định phát hành | Lịch bàn giao, kết quả kiểm tra kết nối thật, số ca tích hợp chạy được |
| PJ-02 | Chốt phiên bản quy tắc, có đầu mối duyệt thay đổi và đánh giá tác động | Replan những ca ảnh hưởng, cập nhật yêu cầu và oracle trước khi kết luận | Change log, số yêu cầu chưa rõ, tỷ lệ test case đã cập nhật |
| PD-01 | Làm rõ ngưỡng, review điều kiện so sánh, test biên và phép tính | Chặn phát hành chức năng hoặc tắt mã lỗi theo cơ chế đã thiết kế | Kết quả unit/API/system tại 499.999, 500.000, 500.001 VND |
| PD-02 | Thiết kế cơ chế idempotency/chống áp lặp, kiểm tra đồng bộ trạng thái | Dừng xử lý mã lỗi, hoàn nguyên giao dịch có kiểm soát, khắc phục và kiểm thử lại | Test tích hợp gửi lặp/đồng thời, log và số tiền giảm cuối cùng |
| PD-03 | Xác định quy tắc timeout, trạng thái và retry, thiết kế đối soát | Chặn retry nguy hiểm, truy vấn trạng thái và đối soát trước khi xử lý tiếp | Test mô phỏng timeout, kết quả đối soát và trạng thái cuối |

Mock có thể giúp dự án tiến hành kiểm thử sớm, nhưng **không thay thế hoàn toàn** bằng chứng giao tiếp với sandbox thật. Nếu còn phụ thuộc chưa được giải quyết, cần ghi rõ phạm vi kiểm thử tích hợp chưa thực hiện và rủi ro còn lại.

### 7.3. Liên kết rủi ro sản phẩm với test case

Nhóm dùng **risk-based testing (kiểm thử dựa trên rủi ro)** để ưu tiên thiết kế và thực thi. Mỗi test case cần có *oracle* từ yêu cầu đã chốt, không suy từ giá trị thực tế hiện đang trả ra.

| Test ID | Rủi ro | Cấp độ gợi ý | Dữ liệu/điều kiện | Kết quả kỳ vọng |
| --- | --- | --- | --- | --- |
| **T-01** | PD-01 | Unit + API | Hàng 499.999 VND; ship 20.000 VND; SAVE10 hợp lệ | Không giảm tiền; phí ship không giúp đạt ngưỡng |
| **T-02** | PD-01 | Unit + API | Hàng 500.000 VND; SAVE10 hợp lệ | Giảm đúng 50.000 VND |
| **T-03** | PD-01 | Unit + API | Hàng 1.200.000 VND; SAVE10 hợp lệ | Giảm tối đa 100.000 VND |
| **T-04** | PD-02 | Integration + system | Áp SAVE10 hai lần liên tiếp trên đơn 500.000 VND | Tổng mức giảm vẫn 50.000 VND, không ghi cộng dồn |
| **T-05** | PD-02 | Integration | Gửi đồng thời hai yêu cầu áp cùng một mã trên cùng đơn | Trạng thái cuối và số tiền giảm chỉ ghi nhận một lần |
| **T-06** | PD-03 | Integration + system | Giả lập timeout đúng lúc xử lý thanh toán rồi truy vấn/trả lại | Hệ thống tuân theo quy tắc retry, trạng thái đơn và đối soát đã được chốt; không tự tạo thu tiền trùng |

Với T-06, mô tả “không thu tiền trùng” là **mục tiêu an toàn tối thiểu**; để quyết định toàn bộ expected result cần làm rõ hợp đồng API, thời điểm ghi nhận giao dịch và quy tắc trạng thái đơn cùng người phụ trách nghiệp vụ. **Không tự bịa kỳ vọng** cho một quy tắc chưa được xác nhận.

Test case T-05 phải bảo đảm có thể gửi hai request gần đồng thời và kiểm tra **trạng thái lưu cuối cùng**, không chỉ hai thông báo trả về. Nếu muốn kết luận ở môi trường thật, cần bằng chứng API/database/log phù hợp, có quyền truy cập và không làm lộ dữ liệu nhạy cảm.

### 7.4. Vậy có nên chạy T-01 đến T-06 theo thứ tự điểm R?

Không máy móc. Một thứ tự ưu tiên hợp lý là:

1. **Làm rõ PD-02 và PD-03 trước** vì lỗi liên quan số tiền/đối soát có tác động lớn và khó phục hồi, kể cả khi điểm đánh giá không cao nhất.
2. **Chạy sớm T-01, T-02, T-03** ở unit/API vì rẻ, cho bằng chứng nhanh về quy tắc biên; sau đó mở rộng lên system.
3. **Chuẩn bị T-04, T-05 bằng cơ chế mô phỏng và môi trường tích hợp**, đồng thời xử lý PJ-01 để kiểm tra trên hệ thống thật.
4. **Chạy T-06 khi quy tắc timeout đã được chốt** và có môi trường có thể quan sát trạng thái; nếu chưa có, ghi blocker và rủi ro chưa được phủ.

Thứ tự cụ thể còn phụ thuộc thời gian, khả năng chạy, giá trị kiểm thử và tiêu chí phát hành. Đánh giá rủi ro giúp quyết định nên dành công sức ở đâu; nó **không thay thế** kế hoạch kiểm thử có thể thực thi.

## 8. Quản trị rủi ro: không dừng ở việc “gắn màu đỏ”

### 8.1. Vòng đời một rủi ro

Có thể quản trị theo chu trình:

1. **Identify — Nhận diện:** phát hiện điều có thể sai và mục tiêu bị ảnh hưởng.
2. **Analyze — Phân tích:** làm rõ nguyên nhân, hậu quả, P/I, bằng chứng và điểm chưa chắc chắn.
3. **Evaluate/Prioritize — Đánh giá ưu tiên:** so với tiêu chí chấp nhận và các rủi ro khác.
4. **Treat — Ứng phó:** tránh, giảm khả năng, giảm tác động, chia sẻ/chuyển giao một phần tác động nếu phù hợp, hoặc chấp nhận có căn cứ.
5. **Monitor — Theo dõi:** kiểm tra tín hiệu kích hoạt, biện pháp đang làm và rủi ro còn lại.
6. **Communicate — Trao đổi:** báo cáo cho người có quyền quyết định, đặc biệt trước mốc phát hành.

Nhận diện rủi ro không phải hoạt động làm một lần rồi khóa bảng. Khi thay đổi yêu cầu, tích hợp, môi trường hay có defect mới, mức rủi ro có thể thay đổi.

### 8.2. Những trường thông tin cần có trong risk register

| Trường | Ý nghĩa |
| --- | --- |
| **Risk ID / tên** | Định danh để tham chiếu và tránh mất dấu |
| **Loại và phát biểu rủi ro** | Project/Product; nguyên nhân → sự kiện → hậu quả |
| **Mục tiêu/đối tượng ảnh hưởng** | Mốc bàn giao, tiền thanh toán, dữ liệu, v.v. |
| **P, I và căn cứ** | Ước lượng và nguồn bằng chứng hoặc giả định |
| **Owner** | Người phối hợp/điều hành xử lý, không có nghĩa họ một mình gây ra rủi ro |
| **Response / mitigation** | Hành động cụ thể, người thực hiện và hạn hoàn tất |
| **Trigger / indicator** | Dấu hiệu cảnh báo, ngưỡng cần escalation |
| **Status** | Open, Monitoring, Mitigating, Accepted, Closed theo quy ước nhóm |
| **Residual risk** | Tác động/khả năng còn lại sau khi đã có biện pháp và bằng chứng |
| **Review date / decision** | Lần đánh giá gần nhất, quyết định và người chấp nhận rủi ro |

**Ví dụ bản ghi rút gọn:**

| Trường | Giá trị |
| --- | --- |
| Risk ID | PJ-01 |
| Risk statement | Sandbox đối tác có thể chưa sẵn sàng trước tuần kiểm thử tích hợp, làm nhóm thiếu thời gian chạy các ca end-to-end |
| Owner | Integration lead |
| Initial P / I | 4 / 4 (R = 16) |
| Mitigation | Chốt lịch bàn giao; chạy contract test với mock; chuẩn bị cấu hình staging |
| Trigger | Chưa có thông tin sandbox xác nhận tại mốc kiểm tra đã thống nhất |
| Contingency | Escalate, điều chỉnh kế hoạch; không coi mock pass là tích hợp thật pass |
| Evidence | Ngày xác nhận sandbox và log kết nối thành công |
| Residual assessment | Đánh giá lại sau khi nhận và kiểm tra sandbox; chưa tự gán điểm mới khi chưa có bằng chứng |

### 8.3. Mối quan hệ giữa phòng ngừa, phát hiện và phục hồi

Một kế hoạch tốt có thể kết hợp ba kiểu kiểm soát:

- **Phòng ngừa:** review yêu cầu, kiểm tra quyền, thiết kế idempotency, dự phòng nhân sự hoặc môi trường.
- **Phát hiện:** test tự động, kiểm thử khám phá, giám sát lỗi, metric và cảnh báo.
- **Giảm tác động/phục hồi:** rollback, tắt tính năng bằng feature flag có kiểm soát, khôi phục dữ liệu, đối soát, phương án lịch và nhân lực.

Kiểm thử rất quan trọng nhưng **không tự sửa phần mềm** và **không tự loại bỏ mọi rủi ro**. Ví dụ, T-05 có thể phát hiện việc cộng dồn sai; để giảm nguy cơ trong sản phẩm, nhóm vẫn phải sửa thiết kế/mã, kiểm thử lại và xem còn kịch bản nào chưa được phủ.

### 8.4. Chỉ số nào theo dõi được?

**Với rủi ro dự án:** số ngày môi trường bị chặn, tỷ lệ hoạt động bị chậm do phụ thuộc, số yêu cầu chưa được xác nhận, thời gian xử lý issue ảnh hưởng kiểm thử, tỷ lệ ca sẵn sàng để chạy đúng mốc.

**Với rủi ro sản phẩm:** tỷ lệ yêu cầu quan trọng đã liên kết test case có kết quả, số defect nghiêm trọng còn mở, kết quả kiểm thử tại biên và luồng thanh toán, độ ổn định của các ca chạy, sự cố có liên quan trong vận hành.

Các chỉ số trên chỉ là **bằng chứng hỗ trợ quyết định**. Tỷ lệ pass 100% không có nghĩa rủi ro sản phẩm bằng 0 nếu bộ test thiếu tình huống quan trọng; “đủ người QA” không có nghĩa rủi ro dự án đã biến mất nếu sandbox vẫn bị chặn.

## 9. Từ rủi ro đến quyết định phát hành

Giả sử vào ngày đánh giá trước phát hành:

- T-01, T-02, T-03 và T-04 đã Pass trên build mục tiêu.
- T-05 chưa chạy được vì môi trường chưa hỗ trợ tạo yêu cầu đồng thời.
- T-06 chưa chạy end-to-end được do sandbox đối tác chưa sẵn sàng.
- Chưa có bằng chứng nào xác nhận sản phẩm xử lý đúng retry sau timeout.

Nhóm **không nên báo “đã kiểm thử xong thanh toán”** chỉ vì bốn ca đầu Pass. Một báo cáo minh bạch cần tách:

| Nội dung báo cáo | Kết luận có căn cứ |
| --- | --- |
| **Bằng chứng đã có** | Biên tiền giảm và áp mã lặp tuần tự đã đạt trong phạm vi ca và build được ghi nhận |
| **Khoảng trống chất lượng** | Gửi request đồng thời và xử lý timeout/đối soát chưa được kiểm tra đủ |
| **Rủi ro dự án** | Môi trường phụ thuộc chưa sẵn sàng làm kế hoạch kiểm thử tích hợp bị ảnh hưởng |
| **Rủi ro sản phẩm còn lại** | Chưa đủ bằng chứng về tính nhất quán khi retry và lỗi kết nối |
| **Hành động đề xuất** | Khắc phục blocker, bổ sung test; chuyển quyết định giữ/dời/giới hạn phát hành tới người có thẩm quyền dựa trên tiêu chí chấp nhận rủi ro |

Quyết định phát hành phải xét **mức tác động**, **độ tin cậy của bằng chứng**, **cơ chế giám sát/phục hồi** và **quyền chấp nhận rủi ro**. Không có một ngưỡng điểm R hoặc phần trăm test pass phổ quát cho mọi sản phẩm.

### 9.1. Khi nào được đóng một rủi ro?

Không nên đóng rủi ro chỉ vì đã tạo ticket hoặc vì người phụ trách nói “đã xử lý”. Cần kiểm tra điều kiện đóng do nhóm đặt ra.

- **PJ-01:** Sandbox đã truy cập ổn định, những ca tích hợp cần thiết đã được chạy hoặc kế hoạch thay thế được duyệt, nguy cơ trễ do phụ thuộc này không còn đáng kể.
- **PD-02:** Thiết kế chống áp lặp được triển khai, các ca tuần tự và đồng thời đã được xác minh, rủi ro còn lại đã được đánh giá và quyết định phù hợp.
- **PD-03:** Quy tắc timeout/retry đã xác nhận, ca kiểm thử trạng thái và đối soát có bằng chứng, hoặc rủi ro chưa kiểm thử được người có thẩm quyền chấp nhận rõ ràng. *Chấp nhận* không đồng nghĩa *đã giải quyết triệt để*.

Một tổ chức có thể giữ trạng thái **Accepted** cho rủi ro vẫn tồn tại thay vì “Closed” để không đánh mất thông tin về nguy cơ còn lại.

## 10. Các lỗi tư duy phổ biến

| Nhận định sai | Vì sao nguy hiểm | Cách nghĩ đúng |
| --- | --- | --- |
| “Staging bị lỗi là rủi ro sản phẩm.” | Nhầm vấn đề của môi trường dự án với lỗi chức năng của sản phẩm | Phân loại theo mục tiêu bị đe dọa; staging hỏng thường là issue/rủi ro dự án, nhưng sản phẩm cũng có thể có rủi ro về cấu hình và khả năng vận hành |
| “Có defect nghĩa là đó là rủi ro dự án.” | Bỏ qua ảnh hưởng đến người dùng và chất lượng | Defect là khiếm khuyết đã xác định; đánh giá tác động chất lượng và cả ảnh hưởng tiến độ nếu có |
| “Điểm R=20 phải xử lý trước mọi điểm R=10.” | Điểm thứ bậc không thể hiện đầy đủ thiệt hại nghiêm trọng hoặc nghĩa vụ bắt buộc | Dùng điểm để thảo luận; xét riêng tác động cực lớn, độ phơi nhiễm và quyền quyết định |
| “Đã chạy 100 test nên rủi ro thấp.” | Có thể lặp đi lặp lại cùng một điều kiện và bỏ sót luồng quan trọng | Truy vết test tới yêu cầu, trạng thái, tình huống lỗi và rủi ro |
| “Test pass tức rủi ro bằng 0.” | Một lần chạy chỉ cung cấp bằng chứng hữu hạn | Xem môi trường, dữ liệu, oracle, phạm vi và rủi ro còn lại |
| “Tester chịu trách nhiệm xử lý mọi rủi ro.” | Vượt quyền và thiếu chuyên môn của một vai trò | QA đóng góp nhận diện và bằng chứng; giải pháp và chấp nhận cần phối hợp product, engineering, delivery, operations |
| “Dùng mock thì không còn phụ thuộc đối tác.” | Mock không thể khẳng định hành vi thực của tích hợp | Coi mock là biện pháp giảm chậm tiến độ, vẫn cần xác minh tương tác thật |
| “Không có lỗi trong lần kiểm thử thì có thể bỏ qua theo dõi.” | Rủi ro có thể xuất hiện ở tải, dữ liệu, thời gian hoặc phiên bản khác | Cập nhật đánh giá theo thay đổi và dữ liệu mới |

## 11. Thực hành tự xây dựng bảng rủi ro

### Đề bài

Một nhóm xây dựng ứng dụng đặt lịch khám trực tuyến. Trong tuần trước phát hành:

- Lịch sử cho thấy dịch vụ gửi email xác nhận thỉnh thoảng phản hồi chậm.
- Chưa có người được cấp quyền tạo dữ liệu kiểm thử trên staging.
- Chức năng đặt lịch cho phép người dùng nhấn nút Xác nhận nhiều lần khi mạng chậm.
- Chuyên viên nghiệp vụ có thể thay đổi quy tắc hủy lịch vào cuối tuần.
- Sản phẩm có người dùng thao tác trên điện thoại và mạng di động yếu.

**Nhiệm vụ:**

1. Viết **ít nhất hai rủi ro dự án và hai rủi ro sản phẩm** theo mẫu nguyên nhân → khả năng xảy ra → hậu quả.
2. Gán P và I từ 1 đến 5, giải thích ít nhất **một bằng chứng/giả định** cho mỗi đánh giá. Không cần đưa ra con số xác suất phần trăm.
3. Chọn **một rủi ro dự án**, đề xuất phòng ngừa, một trigger và một phương án dự phòng.
4. Chọn **một rủi ro sản phẩm**, tạo test case gồm ID, điều kiện trước, bước thực hiện, dữ liệu, expected và bằng chứng cần thu thập.
5. Nêu hai phần chưa thể kết luận chất lượng dù test case của bạn Pass.

### Gợi ý đối chiếu

| Tình huống | Phân loại có thể phù hợp | Vì sao |
| --- | --- | --- |
| Chưa có quyền tạo dữ liệu staging | Rủi ro dự án hoặc issue hiện tại | Có thể chặn kiểm thử, ảnh hưởng thời hạn; nếu quyền đang thiếu thì bản thân việc thiếu quyền là issue |
| Chuyên viên nghiệp vụ đổi quy tắc hủy sát hạn | Rủi ro dự án | Nguy cơ làm lại yêu cầu, code, test và lùi mốc |
| Nhấn Xác nhận nhiều lần khi mạng chậm | Rủi ro sản phẩm | Có thể tạo hai lịch hoặc trạng thái không nhất quán |
| Gửi email xác nhận chậm | Rủi ro sản phẩm nếu người dùng không nhận thông báo đúng kỳ vọng; rủi ro dự án nếu phụ thuộc chưa sẵn sàng làm trễ kiểm thử | Phân loại theo cách viết hậu quả, có thể có cả hai |

**Ví dụ test case để tự đối chiếu:**

- **ID:** BOOK-DOUBLE-01.
- **Rủi ro:** gửi lặp yêu cầu đặt lịch có thể tạo nhiều lịch cho cùng một ý định đặt.
- **Điều kiện trước:** tài khoản thử nghiệm, một khung giờ còn trống, cơ chế mô phỏng mạng chậm và cách truy vấn dữ liệu lịch được phép.
- **Bước:** chọn khung giờ → nhấn Xác nhận → khi chưa có phản hồi, gửi lại cùng yêu cầu theo tình huống được hệ thống hỗ trợ → kiểm tra kết quả và dữ liệu phía máy chủ.
- **Expected:** cần được nghiệp vụ chốt chính xác về idempotency và trạng thái; mục tiêu quan trọng là **không tạo lịch trùng ngoài chủ đích của người dùng**.
- **Bằng chứng:** request ID, thời điểm, response, số bản ghi lịch và trạng thái cuối, log không chứa dữ liệu cá nhân thật.

Nếu bạn chỉ viết “ứng dụng phải chạy đúng” mà không mô tả kết quả kiểm chứng được, test case chưa đủ chất lượng. Nếu chưa xác nhận quy tắc retry, ghi **câu hỏi cần làm rõ** thay vì tự gắn nhãn Fail cho sản phẩm.

### Tự kiểm tra sau bài học

Thử trả lời mà không xem lại bảng phía trên:

1. “Dịch vụ đối tác có thể bàn giao muộn nên nhóm không đủ thời gian test” thuộc loại nào? **Rủi ro dự án.**
2. “Khi người dùng retry, hệ thống có thể tạo hai đơn” thuộc loại nào? **Rủi ro sản phẩm.**
3. “Sandbox đang ngừng hoạt động” là risk hay issue? **Là issue hiện tại; có thể tạo thêm rủi ro chậm dự án.**
4. Một test case Pass có chứng minh sản phẩm không còn rủi ro? **Không; chỉ cung cấp bằng chứng cho phạm vi đã chạy.**
5. Ai nên chấp nhận rủi ro sản phẩm còn lại khi phát hành? **Người/nhóm có thẩm quyền theo quy trình tổ chức, với thông tin từ product, kỹ thuật, QA và các bên liên quan.**

## 12. Ghi nhớ và áp dụng vào công việc

Khi đọc một phát biểu rủi ro, hãy hỏi: **“Điều gì chưa chắc chắn, nếu xảy ra sẽ đe dọa mục tiêu nào?”**

- Nếu mục tiêu chính là **hoàn thành dự án**: tiến độ, chi phí, phạm vi, nhân lực, phụ thuộc hoặc khả năng thực thi kiểm thử, hãy quản trị như **rủi ro dự án**.
- Nếu mục tiêu chính là **chất lượng phần mềm và hậu quả khi sử dụng**: chức năng, dữ liệu, bảo mật, hiệu năng, độ tin cậy, trải nghiệm và yêu cầu áp dụng, hãy quản trị như **rủi ro sản phẩm**.
- Nếu một nguyên nhân tạo ra cả hai hậu quả, hãy ghi **hai phát biểu có trách nhiệm và hành động riêng**, đồng thời thể hiện liên hệ giữa chúng.

Quy trình ứng dụng là **nhận diện → phát biểu rõ → đánh giá P/I và căn cứ → chọn hành động → tạo bằng chứng → đánh giá rủi ro còn lại → truyền đạt quyết định**. Trong kiểm thử dựa trên rủi ro, mục tiêu không phải chứng minh “không có lỗi”, mà là cung cấp bằng chứng đáng tin cậy về **những hậu quả quan trọng nhất**, đồng thời minh bạch về những điều chưa được kiểm tra.
