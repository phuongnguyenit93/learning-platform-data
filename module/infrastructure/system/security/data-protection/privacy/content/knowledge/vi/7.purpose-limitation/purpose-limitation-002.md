# Xác định mục đích trước khi thu thập

> **Chương:** Giới hạn mục đích  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Product Manager, Business Analyst, kỹ sư phần mềm và dữ liệu, Security, Legal/Privacy, QA và người vận hành hệ thống.  
> **Đầu ra:** Bản mô tả mục đích xử lý đủ cụ thể để xác định dữ liệu cần thiết, thiết kế tính năng, thông báo và kiểm thử trước khi thu thập.

## 1. Vì sao phải xác định mục đích **trước** khi thu thập dữ liệu?

Một nhóm sản phẩm triển khai biểu mẫu đăng ký hội thảo. Ban đầu, nhóm chỉ cần địa chỉ email để gửi vé. Sau đó, họ thêm ngày sinh, số điện thoại, tên công ty và chức danh với lý do “sau này có thể cần để phân tích”. Khi đã có các trường này trong hệ thống, một nhóm khác muốn dùng chúng để tiếp thị, phân nhóm khách hàng hoặc chia sẻ với đối tác.

Vấn đề không nhất thiết bắt đầu từ một cuộc tấn công bảo mật. Nó bắt đầu **trước khi nhấn nút lưu dữ liệu**: tổ chức chưa làm rõ vì sao cần từng loại dữ liệu, dùng vào việc gì, giới hạn xử lý ở đâu và khi nào dừng sử dụng. Dữ liệu thu theo thói quen dễ bị giữ quá lâu, tái sử dụng ngoài dự kiến và làm người dùng khó hiểu quyền riêng tư của mình.

**Xác định mục đích trước khi thu thập** nghĩa là mô tả rõ ràng, đủ cụ thể, có thể kiểm chứng **hoạt động xử lý dữ liệu sẽ đạt kết quả nào và vì sao hoạt động đó cần thiết**. Mục đích phải được đánh giá theo khung pháp lý áp dụng và có khả năng giải thích cho người có dữ liệu. Từ mục đích mới quyết định trường nào cần thu, ai được nhận, cách thông báo, điều kiện xử lý, thời hạn giữ và kiểm soát vận hành.

Trình tự tư duy nên là:

1. Người dùng hoặc tổ chức cần đạt kết quả nghiệp vụ cụ thể nào?
2. Hoạt động xử lý nào thực sự cần để đạt kết quả đó?
3. Có thể thực hiện mà **không thu dữ liệu cá nhân** hoặc thu ít hơn không?
4. Nếu cần dữ liệu, loại dữ liệu và nhóm chủ thể nào liên quan?
5. Căn cứ, điều kiện xử lý và nghĩa vụ minh bạch nào phải được xác minh?
6. Dữ liệu được dùng, chia sẻ, lưu và xóa theo giới hạn nào?
7. Có biện pháp kỹ thuật và phép kiểm thử nào chứng minh hệ thống tuân theo phạm vi đã xác định?

**Kết quả học tập:** Sau bài này, bạn có thể viết mục đích xử lý cụ thể; phân biệt mục đích với tính năng, phương tiện, căn cứ xử lý và lợi ích kinh doanh chung; ánh xạ mục đích với trường dữ liệu; nhận diện mục đích thứ cấp; thiết kế quy trình phê duyệt thay đổi; và kiểm thử các giới hạn trong hệ thống.

## 2. Phân biệt mục đích với những khái niệm gần giống

| Khái niệm | Nó trả lời câu hỏi nào? | Ví dụ trong đăng ký hội thảo |
| --- | --- | --- |
| **Nhu cầu kinh doanh** | Tổ chức muốn đạt kết quả tổng thể nào? | Tổ chức hội thảo hiệu quả và tăng số người tham dự |
| **Mục đích xử lý dữ liệu** | Dùng dữ liệu của cá nhân để làm gì cụ thể? | Gửi vé xác nhận đến địa chỉ email người đăng ký |
| **Tính năng** | Chức năng sản phẩm được xây dựng là gì? | Form đăng ký, gửi email, quét mã vé |
| **Phương tiện xử lý** | Dữ liệu được xử lý bằng hệ thống hoặc công cụ nào? | API đăng ký, database, hàng đợi, nhà cung cấp email |
| **Căn cứ/điều kiện xử lý** | Theo quy định áp dụng, vì sao việc xử lý được phép và phải đáp ứng yêu cầu nào? | Cần được Legal/Privacy xác minh cho việc gửi vé, tiếp thị hoặc phân tích |
| **Loại dữ liệu** | Dữ liệu nào được thu hoặc tạo ra? | Email, mã vé, thời điểm đăng ký |
| **Biện pháp bảo vệ** | Giảm nguy cơ lộ, dùng sai hoặc vượt phạm vi bằng cách nào? | Phân quyền, giới hạn trường gửi đi, kiểm soát truy cập, xóa khi hết hạn |

**Mục đích không phải căn cứ xử lý.** Câu “gửi vé tham dự” mô tả mục đích; câu “đã có sự đồng ý” là một khẳng định về căn cứ hoặc điều kiện, cần được kiểm tra theo quy định áp dụng và hoàn cảnh. Không mặc định mọi mục đích đều phải hoặc đều có thể dựa trên đồng ý.

**Mục đích cũng không phải tên công nghệ.** “Thu thập dữ liệu bằng SDK analytics” mô tả phương tiện. Mục đích cụ thể hơn là “đếm tỷ lệ rời bỏ tại từng bước đăng ký để xác định bước cần cải thiện”, và phải tiếp tục xem có thực sự cần ID thiết bị hoặc lịch sử hành vi của từng người hay không.

## 3. Một mục đích tốt cần có những đặc điểm gì?

Nguyên tắc giới hạn mục đích (*purpose limitation*) thường hướng đến việc xác định mục đích **cụ thể, rõ ràng và phù hợp với quy định áp dụng**, rồi giới hạn việc sử dụng dữ liệu theo mục đích đó. Cách đánh giá và những trường hợp xử lý tiếp tương thích phụ thuộc khung pháp lý; không thể chỉ dựa trên một câu mô tả để kết luận hợp pháp.

### 3.1. Cụ thể đủ để quyết định dữ liệu nào cần thiết

“Nâng cao trải nghiệm” quá rộng. Mục đích này không giúp kỹ sư quyết định phải có email, ngày sinh, vị trí chính xác hay lịch sử nhấp chuột. “Đo tỷ lệ hoàn thành bước thanh toán theo từng phiên trong 7 ngày để tìm lỗi giao diện” cụ thể hơn; sau đó nhóm còn phải đánh giá mức chi tiết, khả năng nhận diện và thời hạn 7 ngày có thực sự cần thiết không.

### 3.2. Rõ ràng đối với người không tham gia dự án

Mục đích phải được người đánh giá, người triển khai và người dùng hiểu theo cách tương đối thống nhất. Tránh viết bằng mã dự án hoặc thuật ngữ kỹ thuật khó hiểu, như “user enrichment pipeline” hay “growth intelligence”. Thay bằng hành động và kết quả có thể nhận biết: “Gửi cảnh báo thay đổi lịch hẹn qua email đã đăng ký”.

### 3.3. Có ranh giới về xử lý, đối tượng, người nhận và thời gian

Mục đích càng liên quan đến nhiều loại dữ liệu, bên nhận hoặc hoạt động suy luận thì càng cần mô tả ranh giới. Một tổ chức có thể mô tả mục đích ở mức đủ dùng trong hồ sơ và giải thích ngắn gọn, dễ hiểu ở thông báo cho cá nhân; hai tài liệu phải **phù hợp với nhau**.

### 3.4. Có thể đối chiếu với hoạt động thực tế

Người kiểm thử phải xác định được hệ thống nào xử lý dữ liệu và hành vi nào nằm ngoài giới hạn. Ví dụ: “Email dùng để gửi vé” dẫn đến kiểm tra xem email có bị tự động chuyển sang danh sách quảng cáo hoặc sự kiện analytics không.

### 3.5. Được xác định trước và có người chịu trách nhiệm

Nhóm không nên thu trước, rồi sau đó viết một lý do rộng để hợp thức hóa bất kỳ việc dùng dữ liệu nào. Mục đích phải được ghi nhận ở giai đoạn thiết kế, có chủ sở hữu nghiệp vụ và được rà soát khi thay đổi dữ liệu hoặc cách sử dụng.

### Bảng so sánh cách diễn đạt

| Mô tả chưa đạt | Vấn đề | Mô tả mục đích tốt hơn |
| --- | --- | --- |
| “Cải thiện dịch vụ” | Không nói xử lý dữ liệu gì để cải thiện điều gì | “Tổng hợp số lỗi khi gửi vé theo loại thiết bị để khắc phục lỗi xác nhận đăng ký” |
| “Phân tích dữ liệu người dùng” | Không rõ kết quả, thời gian hoặc khả năng theo dõi | “Đếm số lượt hoàn tất từng bước đăng ký để xác định điểm người dùng bỏ dở” |
| “Tiếp thị và truyền thông” | Gộp nhiều hoạt động có thể khác điều kiện xử lý | “Gửi bản tin sự kiện mới đến những địa chỉ đủ điều kiện nhận bản tin” |
| “Bảo mật hệ thống” | Quá rộng nếu dùng để thu mọi dữ liệu ở mọi nơi | “Ghi nhận đăng nhập thất bại và dấu hiệu lạm dụng để phát hiện truy cập trái phép” |
| “Cá nhân hóa bằng AI” | Không rõ đối tượng, đầu vào, đầu ra, hệ quả | “Đề xuất khóa học từ các chủ đề người học đã lựa chọn trong phạm vi tính năng đề xuất” |
| “Dùng dữ liệu theo nhu cầu phát sinh” | Không có ranh giới để kiểm tra | Chưa phải mục đích; phải xác định riêng từng hoạt động phát sinh trước khi triển khai |

Các câu ở cột cuối là **điểm khởi đầu để đánh giá**, không tự chứng minh rằng hoạt động được phép xử lý hoặc rằng tất cả dữ liệu đề xuất đều cần thiết.

## 4. Quy trình tám bước xác định mục đích trước khi viết biểu mẫu hoặc API

Một quy trình thực hành gọn có thể đi theo tám bước và tạo ra một **purpose register** (danh mục mục đích xử lý) liên kết với data inventory.

### Bước 1 — Xác định kết quả nghiệp vụ và nhu cầu của người dùng

Viết tính năng bằng ngôn ngữ của người sử dụng. Ví dụ: “Người tham dự cần nhận mã vé để vào cửa” hoặc “Đội hỗ trợ cần tìm lỗi khi email vé không đến”. Tách mục đích cốt lõi khỏi ý tưởng tùy chọn như tiếp thị hoặc phân tích hành vi.

**Câu hỏi:** Nếu không có dữ liệu cá nhân, tính năng nào không thể hoạt động? Có thể thay bằng mã tạm, phép đếm tổng hợp hoặc thao tác cục bộ trên thiết bị không?

**Đầu ra:** danh sách kết quả mong muốn; mỗi mục đích có người đề xuất và lý do.

### Bước 2 — Chuyển nhu cầu thành các hoạt động xử lý riêng

Đối với mỗi kết quả, ghi rõ hành động đối với dữ liệu: tạo đăng ký, gửi vé, ghi trạng thái giao vé, phát hiện đăng nhập bất thường, tổng hợp số lượt hoàn tất. Phân biệt hoạt động bắt buộc để cung cấp chức năng với hoạt động phụ chưa được quyết định.

Một chức năng có thể cần nhiều mục đích; ngược lại một mục đích có thể bao gồm một số thao tác như thu, xác minh, gửi và xóa dữ liệu. Cần chia đủ cụ thể để điều kiện, dữ liệu và người nhận không bị gộp mơ hồ.

**Đầu ra:** mỗi hoạt động có mã mục đích tạm và một câu mô tả.

### Bước 3 — Xác định nhóm chủ thể và dữ liệu cần thiết

Hỏi dữ liệu liên quan đến ai: người đăng ký, người tham dự được đăng ký hộ, nhân viên vận hành hoặc khách chưa đăng nhập. Với mỗi trường, xác định **mối liên hệ cần thiết với mục đích**; trường “có ích để phân tích” không mặc nhiên cần cho việc cung cấp chức năng.

Đối với trường chưa chứng minh được nhu cầu, **không đưa vào thu thập mặc định**. Có thể ghi như một đề xuất mục đích phụ cần đánh giá riêng.

**Đầu ra:** bảng mục đích – chủ thể – dữ liệu – lý do cần – phương án ít dữ liệu hơn.

### Bước 4 — Xác định cách sử dụng, bên nhận và giới hạn thực tế

Ghi ai sẽ đọc, sửa, xuất hoặc nhận dữ liệu; có dịch vụ bên thứ ba, SDK, kho phân tích, dữ liệu dẫn xuất hay không. Dữ liệu chuyển qua API hoặc hàng đợi cũng là hoạt động cần xét, dù không có lưu lâu tại nguồn.

**Đầu ra:** bản đồ luồng cho mục đích; ranh giới hệ thống, người nhận, quyền truy cập và các điểm chưa xác minh.

### Bước 5 — Rà soát căn cứ và điều kiện theo luật áp dụng

Legal/Privacy xác định chế độ pháp lý và yêu cầu tương ứng: căn cứ xử lý, thông tin cần công bố, vai trò của các bên, điều kiện chia sẻ, quyền chủ thể, vấn đề người đại diện/trẻ em, cũng như có cần đánh giá tác động hay thủ tục đặc biệt không.

**Không tự đặt “đã đồng ý” vào hồ sơ** chỉ để điền đủ trường. Nếu chưa có kết luận, ghi “chờ xác minh”, đầu mối và hạn hoàn thành. Điều kiện bắt buộc chưa đáp ứng phải được giải quyết trước khi triển khai xử lý tương ứng.

**Đầu ra:** kết luận hoặc điều kiện pháp lý có thẩm quyền và danh sách điểm mở.

### Bước 6 — Thiết kế giới hạn, thông báo và vòng đời

Chốt loại dữ liệu, hành vi được phép, chế độ mặc định, người nhận, thời hạn lưu và cách kết thúc xử lý. Đảm bảo thông báo mô tả đúng mục đích, không viết quá rộng; cơ chế thực hiện quyền có thể định vị dữ liệu theo từng mục đích, kể cả bản sao và bên xử lý liên quan.

**Đầu ra:** yêu cầu Privacy by Design và các điều kiện vận hành có thể triển khai.

### Bước 7 — Chuyển mục đích thành tiêu chí chấp nhận và kiểm thử

Ví dụ, nếu mục đích là gửi vé: trường số điện thoại không xuất hiện trong API khi không cần; email không tự động đẩy sang danh sách marketing; sự kiện phân tích không chứa nội dung biểu mẫu; nhân viên không có quyền không thể xuất toàn bộ email; bản ghi hết thời hạn được xử lý theo chính sách.

**Đầu ra:** test case và bằng chứng thực hiện các giới hạn đã chốt.

### Bước 8 — Ghi quyết định và kích hoạt đánh giá lại

Lưu phiên bản mục đích, người phụ trách, các hệ thống sử dụng, điều kiện xử lý, quyết định được phê duyệt và những thay đổi kích hoạt rà soát: trường dữ liệu mới, mục đích mới, nhóm chủ thể mới, SDK, bên nhận, thuật toán suy luận, thời hạn lưu hoặc nơi lưu mới.

**Đầu ra:** purpose register được liên kết với feature brief, data inventory, data map và checklist phát hành. Việc cập nhật phải diễn ra **trước khi** sử dụng dữ liệu cho mục đích mới.

### Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Nhu cầu người dùng và kết quả nghiệp vụ"] --> B["Mục đích xử lý cụ thể"]
    B --> C["Nhóm chủ thể, dữ liệu cần thiết<br/>và phương án ít dữ liệu hơn"]
    C --> D["Luồng xử lý, bên nhận<br/>và giới hạn sử dụng"]
    D --> E["Rà soát điều kiện pháp lý,<br/>minh bạch và quyền cá nhân"]
    E --> F{"Đã đủ điều kiện<br/>và bằng chứng?"}
    F -->|"Chưa"| G["Giảm phạm vi, chỉnh thiết kế<br/>hoặc xử lý điểm mở"]
    G --> C
    F -->|"Có"| H["Thiết kế kiểm soát,<br/>kiểm thử và phát hành"]
    H --> I{"Có thay đổi mục đích<br/>hoặc cách xử lý?"}
    I -->|"Có"| B
    I -->|"Không"| J["Giám sát và rà soát định kỳ"]
~~~

## 5. Từ mục đích đến từng trường dữ liệu: chứng minh tính cần thiết

Hãy xem một ứng dụng đăng ký hội thảo trực tuyến. Mục đích **P-REG** là tạo đăng ký và gửi vé, **P-OPS** là vận hành, phát hiện lỗi, **P-NEWS** là gửi bản tin sự kiện tương lai và **P-METRICS** là tổng hợp tỷ lệ hoàn thành đăng ký.

| Trường / dữ liệu | P-REG: gửi vé | P-OPS: vận hành | P-NEWS: bản tin | P-METRICS: thống kê | Quyết định gợi ý |
| --- | --- | --- | --- | --- | --- |
| Email người nhận vé | Cần địa chỉ nhận vé trong thiết kế gửi email | Chỉ dùng ở phạm vi cần điều tra vấn đề giao vé | Chỉ xử lý khi đủ điều kiện riêng | Không cần đưa email vào báo cáo tổng hợp | Thu cho P-REG; chặn tự động sao chép sang mục đích khác |
| Tên hiển thị | Chỉ cần nếu nghiệp vụ check-in thực sự yêu cầu | Không cần log toàn bộ tên | Không mặc định cần | Không cần | Xem xét tùy chọn hoặc loại bỏ nếu vé chỉ cần mã |
| Mã vé ngẫu nhiên | Cần để xác thực lượt tham dự | Có thể cần để tra lỗi theo phạm vi | Không cần | Có thể dùng phép đếm | Không đưa email trực tiếp vào URL/mã vé |
| Số điện thoại | Không cần trong quy trình gửi vé qua email mẫu | Không cần mặc định | Không cần | Không cần | Không thu chỉ vì “biết đâu cần” |
| Ngày sinh | Không cần trừ khi có điều kiện nghiệp vụ được xác minh riêng | Không cần | Không mặc định cần | Không cần | Loại khỏi form nếu không có mục đích cụ thể |
| Thời điểm hoàn tất bước | Không nhất thiết cần lưu ở cấp người | Có thể hữu ích cho điều tra lỗi có giới hạn | Không cần | Có thể dùng sự kiện tối thiểu hoặc tổng hợp | Tách luồng đo lường với hồ sơ đăng ký |
| IP hoặc dấu hiệu truy cập bất thường | Không mặc định cần lưu cùng hồ sơ vé | Có thể cần cho mục đích bảo vệ hệ thống với giới hạn phù hợp | Không cần | Không cần lưu đầy đủ | Tách loại log, quyền và retention; rà soát điều kiện riêng |

**Đọc đúng bảng:** “Cần” ở đây là đánh giá kỹ thuật theo **kịch bản minh họa**, không phải kết luận pháp lý hoặc bắt buộc cho mọi sản phẩm. Nếu hệ thống dùng SMS gửi vé, số điện thoại có thể cần cho hoạt động khác; khi đó phải mô tả, đánh giá và thông báo mục đích tương ứng. Tương tự, các mục đích bảo mật cần được xác định và giới hạn thích hợp, không trở thành lý do thu mọi trường tùy ý.

### Thực hành câu hỏi “nếu bỏ trường này thì sao?”

Với mỗi trường, trả lời:

1. Nếu **không có trường**, chức năng nào thực sự không hoạt động?
2. Có thể thay bằng **dữ liệu ít định danh hơn** không?
3. Có thể tính ra kết quả bằng tổng hợp thay vì lưu chuỗi hoạt động của từng người không?
4. Độ chính xác và thời gian lưu đề xuất đã được giải thích bằng nhu cầu chưa?
5. Trường này phục vụ **một** mục đích hay đang được dùng cho nhiều mục đích với điều kiện khác nhau?

Nếu không trả lời được, đánh dấu **cần chứng minh thêm**. Một dữ liệu có thể được thu cho mục đích phù hợp nhưng sau đó không được phép tùy ý dùng vào mục đích mới.

## 6. Phân biệt mục đích chính và mục đích bổ sung

Trong sản phẩm thực tế, thường có **mục đích chính** để cung cấp tính năng và **mục đích bổ sung** như marketing, phân tích chuyên sâu, cá nhân hóa, đào tạo mô hình hoặc chia sẻ với đối tác. Việc tách không nhất thiết dựa vào nhãn “bắt buộc/tùy chọn” trên giao diện; cần xét thực tế hoạt động xử lý và quy định áp dụng.

### Ví dụ trong cùng một hệ thống

| Hoạt động | Mục đích cần mô tả riêng | Câu hỏi trước khi dùng dữ liệu |
| --- | --- | --- |
| Gửi email vé | Hoàn tất đăng ký, giao thông tin sự kiện | Email được dùng cho gửi vé tới đúng người nhận như thế nào? |
| Gửi email giới thiệu sản phẩm | Truyền thông/tiếp thị | Có đủ điều kiện xử lý riêng; người nhận được thông tin và có cơ chế phù hợp không? |
| Thống kê lượt đăng ký | Đo mức sử dụng chức năng | Có thể chỉ dùng dữ liệu tổng hợp thay vì hồ sơ định danh không? |
| Dự đoán sở thích | Cá nhân hóa hoặc lập hồ sơ | Dùng đầu vào nào, ảnh hưởng đến ai và có cần đánh giá sâu hơn không? |
| Gửi danh sách người dự cho đối tác | Chia sẻ với bên nhận mới | Bên nhận cần những trường nào, dùng để làm gì, có điều kiện gì? |
| Giữ log truy cập | Phát hiện và xử lý hành vi bất thường | Có thể giới hạn log, quyền xem và thời hạn thay vì ghi mọi payload không? |

Không được đồng nhất “dữ liệu đã tồn tại trong database” với “được phép sử dụng cho mọi hoạt động khác”. Khả năng kỹ thuật không phải căn cứ để mở rộng mục đích.

### Trường hợp mục đích được mở rộng theo thời gian

Giả sử ứng dụng ban đầu thu lịch sử mua hàng để thực hiện và hỗ trợ đơn hàng. Sau sáu tháng, nhóm phát triển muốn dùng lịch sử đó để dự đoán khả năng mua sản phẩm và gửi quảng cáo cá nhân hóa.

Trước khi làm, nhóm cần:

1. Mô tả **mục đích mới** và việc sử dụng dữ liệu mới cụ thể.
2. Xác định dữ liệu đầu vào, nhóm chủ thể, bên nhận, mô hình, đầu ra và ảnh hưởng.
3. Đánh giá liệu xử lý tiếp có phù hợp với mục đích ban đầu và điều kiện pháp lý áp dụng hay cần căn cứ, thông tin hoặc bước khác.
4. Kiểm tra có thể dùng dữ liệu tổng hợp, rút ngắn lịch sử, xử lý cục bộ hoặc không lưu định danh hay không.
5. Cập nhật thông báo, purpose register, data inventory/map, kiểm soát, retention và đánh giá tác động nếu cần.
6. Chỉ triển khai khi những điều kiện bắt buộc đã được xác minh và hoàn thành.

Một số chế độ pháp lý có cách xem xét **tính tương thích của mục đích xử lý tiếp** với mục đích ban đầu; tiêu chí và ngoại lệ có thể khác nhau. Không suy ra rằng mọi mục đích mới đều bị cấm, hoặc mọi mục đích mới đều được phép nếu tổ chức thấy có ích.

## 7. Liên hệ giữa mục đích, căn cứ xử lý và minh bạch

Xác định mục đích đủ rõ là **đầu vào** để lựa chọn, đánh giá căn cứ xử lý theo quy định áp dụng; thông báo cho cá nhân; xác định quyền, điều kiện chia sẻ và thời hạn lưu giữ.

### 7.1. Căn cứ xử lý phải được đánh giá cho từng hoạt động

Không tự đồng nhất đồng ý với mọi việc xử lý. Trong những khung pháp luật khác nhau, có thể có nhiều căn cứ/điều kiện, nhưng cách áp dụng, quyền rút lại và yêu cầu bằng chứng có thể khác. Khi chưa xác định được, đánh dấu trạng thái **pending legal/privacy review**, đầu mối chịu trách nhiệm và điểm cần kết luận. Không thu hoặc xử lý chỉ vì tài liệu còn một ô trống được điền đại.

### 7.2. Thông báo phải phản ánh đúng hệ thống vận hành

Người dùng cần hiểu loại dữ liệu được xử lý, **mục đích nào**, bên nhận và các thông tin khác theo yêu cầu áp dụng. Một đoạn tuyên bố “chúng tôi có thể dùng thông tin của bạn cho mọi mục đích liên quan đến kinh doanh” không tạo ranh giới vận hành hữu ích. Viết dễ hiểu nhưng không che các mục đích cụ thể đã biết.

### 7.3. Quyền chủ thể phụ thuộc vào bối cảnh xử lý

Một người có thể yêu cầu xem, sửa, xóa, hạn chế, phản đối hoặc các quyền khác khi điều kiện áp dụng đáp ứng. Hệ thống phải có khả năng **tìm dữ liệu theo hoạt động/mục đích**, không chỉ tìm một hàng tài khoản. Một số dữ liệu có thể phải tiếp tục lưu theo nghĩa vụ hợp lệ; không nên hứa xóa toàn bộ và ngay lập tức trước khi xác minh.

### 7.4. Không dùng mục đích bảo mật làm ngoại lệ vô hạn

Xác thực, điều tra truy cập trái phép, phòng ngừa gian lận hoặc thực hiện nghĩa vụ có thể đòi hỏi xử lý dữ liệu. Tuy nhiên, mục đích đó vẫn cần được mô tả, xem xét tính cần thiết, giới hạn truy cập, dữ liệu log và retention theo khung áp dụng. Nhãn “security” tự nó không thay thế việc đánh giá.

## 8. Mẫu purpose register: từ lời mô tả đến quyết định có thể kiểm tra

Một bản ghi mục đích nên có **mã định danh ổn định** để liên kết feature brief, data inventory, data map, thông báo, lưu giữ, đánh giá tác động và ca kiểm thử.

| Trường trong danh mục | Nội dung cần ghi |
| --- | --- |
| **Purpose ID / tên** | Mã và tên dễ hiểu, không mơ hồ |
| **Mô tả mục đích** | Dùng dữ liệu để làm gì và tạo kết quả cụ thể nào |
| **Chủ sở hữu nghiệp vụ** | Ai chịu trách nhiệm giải thích nhu cầu, phạm vi và thay đổi |
| **Hoạt động và nhóm chủ thể** | Thu, truyền, lưu, phân tích gì; dữ liệu về những người nào |
| **Dữ liệu cần thiết và phương án thay thế** | Trường nào, vì sao cần, giải pháp ít dữ liệu hơn đã cân nhắc |
| **Nguồn, hệ thống và bên nhận** | Dữ liệu đến từ đâu, đi đến đâu, ai được truy cập |
| **Căn cứ/điều kiện** | Kết luận của đầu mối có thẩm quyền hoặc trạng thái cần xác minh |
| **Thông báo và quyền** | Nơi người dùng được thông tin, cách tiếp nhận và thực hiện yêu cầu |
| **Lưu giữ và xóa** | Sự kiện bắt đầu thời hạn, chính sách phù hợp, bản sao, bên nhận |
| **Rủi ro và kiểm soát** | Những tác động đến cá nhân và biện pháp giảm thiểu |
| **Bằng chứng và trạng thái** | Quyết định, test case, người xác minh, ngày xem xét |
| **Kích hoạt đánh giá lại** | Mục đích mới, dữ liệu mới, đối tác mới, biến đổi dữ liệu, đổi retention |

### Ví dụ YAML minh họa

Mẫu dưới đây chỉ dùng metadata và dữ liệu giả lập. Các trường cần được điều chỉnh theo thực tế; **không phải mẫu pháp lý bắt buộc**.

~~~yaml
purpose_id: P-REG-001
purpose_name: "Gửi vé xác nhận hội thảo"
description: "Tạo mã vé và gửi xác nhận tới địa chỉ nhận vé đã cung cấp"
business_owner: "Event Operations"
subject_groups:
  - "Người nhận vé"
  - "Người đăng ký hộ nếu dữ liệu liên quan được lưu"
processing_operations:
  - "Nhận thông tin đăng ký"
  - "Tạo mã vé"
  - "Chuyển email và mã vé đến hệ thống gửi thư"
necessary_data:
  - field: "email"
    reason: "Địa chỉ nhận vé trong thiết kế gửi email"
  - field: "ticket_token"
    reason: "Xác thực vé tại cổng tham dự"
not_approved_for_this_purpose:
  - "Sao chép email vào danh sách tiếp thị"
  - "Gửi lịch sử hoạt động sang SDK quảng cáo"
data_systems:
  - "Registration API"
  - "Registration database"
  - "Transactional email service"
legal_or_regulatory_conditions:
  status: "pending_privacy_review"
  owner: "Legal/Privacy"
notice_reference: "pending_review"
rights_handling:
  channel: "Support/Privacy request"
  lookup_method: "Xác minh thích hợp và tìm bản ghi đăng ký"
retention:
  start_event: "event_end"
  policy_reference: "pending_approval"
  downstream_deletion: "pending_vendor_verification"
control_requirements:
  - "Giới hạn trường gửi nhà cung cấp"
  - "Không đưa email vào sự kiện đo lường"
  - "Chỉ nhân viên được phân quyền xem dữ liệu đăng ký"
verification:
  status: "pending_validation"
  evidence: "API payload, test cases, data flow review"
review_triggers:
  - "new_data_field"
  - "new_processing_purpose"
  - "new_recipient"
  - "retention_change"
~~~

### Ba điểm cần hiểu trong mẫu

Thứ nhất, **mục đích không thay thế quyết định về điều kiện pháp lý**: trường còn chờ review phải được xử lý trước khi hoạt động tương ứng có thể triển khai.

Thứ hai, mục “not_approved_for_this_purpose” diễn đạt những hành vi **không thuộc phạm vi mục đích hiện tại**; một hoạt động mới cần được đề xuất và đánh giá riêng.

Thứ ba, dữ liệu đã chảy sang nhà cung cấp hoặc bản sao lưu vẫn phải có người phụ trách vòng đời. Mục đích giao dịch không kết thúc chỉ bằng cách xóa một trường ở biểu mẫu.

## 9. Biến mục đích thành yêu cầu Privacy by Design

Privacy by Design yêu cầu đặt giới hạn từ lúc lên ý tưởng và thiết kế kiến trúc. Mục đích được mô tả trong văn bản chỉ có giá trị vận hành khi **dữ liệu và quyền sử dụng thực tế** phản ánh đúng giới hạn ấy.

### 9.1. Kiểm soát tại điểm thu thập

Chỉ render trường cần cho mục đích đã xác định; đánh dấu rõ phần tùy chọn; không tự bật tính năng theo dõi hoặc mục đích phụ khi điều kiện áp dụng chưa được đáp ứng. Kiểm tra cả payload API: ẩn trường trên giao diện nhưng vẫn gửi dữ liệu qua request không phải là giảm thu thập.

### 9.2. Kiểm soát tại điểm sử dụng

Đặt hợp đồng API/event schema chỉ nhận trường được duyệt. Phân quyền theo công việc và mục đích, giới hạn thao tác xuất dữ liệu, ghi bằng chứng truy cập ở mức cần thiết và loại bỏ dữ liệu cá nhân không cần khỏi log.

### 9.3. Giới hạn sử dụng tiếp và chia sẻ

Khi một job phân tích hay đối tác muốn dùng tập dữ liệu, kiểm tra **mục đích yêu cầu**, trường dữ liệu tối thiểu, bên nhận, điều kiện và giới hạn đã ghi. Không mở quyền chỉ vì dữ liệu đã có trong data warehouse.

### 9.4. Retention và xóa dựa trên mục đích

Cùng một địa chỉ email có thể tồn tại ở những tập dữ liệu hoặc hoạt động với mục đích và điều kiện giữ khác nhau. Vì vậy chính sách lưu giữ cần xét **từng hoạt động**, điểm bắt đầu tính, ngoại lệ hợp lệ và khả năng xóa ở hệ thống phụ. Không chọn một con số chung cho mọi dữ liệu chỉ vì thuận tiện vận hành.

### 9.5. Mục đích là điều kiện kiểm soát, không chỉ nhãn trên bản ghi

Có thể gắn ID mục đích vào dữ liệu hoặc pipeline khi phù hợp, nhưng **gắn nhãn không tự ngăn truy cập sai**. Cần chính sách thực thi, rà soát quyền và test. Một thiết kế đơn giản:

~~~text
Feature request / purpose register
          |
          v
Allowed data fields + recipients + retention
          |
          v
API validation + role-based access + approved event schema
          |
          v
Runtime logging / audits + tests + deletion workflows
          |
          v
Review when purpose or recipients change
~~~

Giả mã kiểm tra việc gửi dữ liệu cho bên nhận:

~~~pseudo
function shareData(request, dataset, recipient):
    purpose = findApprovedPurpose(request.purposeId)
    if purpose is missing or purpose.conditionsUnmet:
        return denyAndEscalate()

    if not purpose.permits(dataset, recipient, request.operation):
        return denyAndEscalate()

    fields = selectOnlyApprovedFields(dataset, purpose, recipient)
    result = sendThroughApprovedChannel(fields, recipient)
    recordMinimumAuditEvidence(purpose, recipient, result)
    return result
~~~

Đây là **giả mã giải thích ý tưởng**, chưa phải thiết kế an toàn hoàn chỉnh. Muốn áp dụng thực, tổ chức phải xử lý xác thực, phân quyền, dữ liệu dẫn xuất, cơ chế lỗi, tính chính xác của danh mục, bí mật, giám sát và ngoại lệ có thẩm quyền.

## 10. Ví dụ thực tế: một thay đổi nhỏ làm phát sinh mục đích mới

Nền tảng học trực tuyến ban đầu thu email học viên để tạo tài khoản, gửi thông báo khóa học và lịch học. Sau đó nhóm Product muốn dùng lịch sử xem bài và thời gian làm bài để dự đoán “nguy cơ bỏ học” và gửi nhắc nhở cá nhân hóa qua nhà cung cấp thông báo.

### Bước 1 — Xác định những mục đích đang tồn tại

| Mã | Mục đích hiện tại | Loại dữ liệu dự kiến | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| P-ACCOUNT | Xác thực, quản lý tài khoản học viên | Email/ID tài khoản, thông tin xác thực tối thiểu | Phân quyền, bảo vệ tài khoản, retention |
| P-COURSE | Lưu tiến độ và xác nhận hoàn thành khóa học | Mã học viên, bài đã hoàn thành, kết quả cần thiết | Nhóm được truy cập, thời hạn cần thiết |
| P-NOTICE | Gửi thông báo nghiệp vụ về lịch học | Kênh liên hệ, nội dung thông báo | Phân biệt thông báo bắt buộc và thông điệp mục đích khác |

### Bước 2 — Viết mục đích mới thay vì “cải thiện trải nghiệm”

Mục đích dự kiến có thể là: **“Ước tính học viên có nguy cơ bỏ dở khóa học từ tiến độ và hành vi học gần đây để đề xuất hỗ trợ học tập phù hợp”**. Câu này cho phép đặt câu hỏi cụ thể về đầu vào, tính cần thiết, nhãn suy luận, tác động đến học viên, thông báo và khả năng phản đối hoặc kiểm soát theo quy định áp dụng.

Mục đích có thể được chia tiếp thành **tính điểm rủi ro** và **gửi thông điệp cá nhân hóa** nếu dữ liệu, bên nhận hoặc điều kiện xử lý khác nhau.

### Bước 3 — Đánh giá lựa chọn ít dữ liệu hơn

Không mặc định cần lưu toàn bộ lịch sử nhấp chuột và từng giây xem video. Có thể cân nhắc dùng tiến độ hoàn thành theo tuần, dữ liệu tự đánh giá của học viên hoặc gửi lời nhắc chung không cần lập hồ sơ cá nhân. Mỗi phương án phải được đánh giá hiệu quả và tác động trước khi chọn.

### Bước 4 — Rà soát điều kiện và tác động

Legal/Privacy xác định căn cứ/điều kiện cho việc suy luận và gửi thông điệp; Product xác nhận mục đích và trải nghiệm; Security đánh giá truy cập, log và chia sẻ; Data/Engineering mô tả pipeline và khả năng xóa dữ liệu dẫn xuất. Cần đánh giá liệu hoạt động có gây bất lợi, phân loại không công bằng hoặc ảnh hưởng đáng kể đến học viên hay không, và có cần PIA/DPIA trong bối cảnh áp dụng hay không.

### Bước 5 — Chỉ triển khai trong phạm vi được xác minh

Trước khi release, phải xác định dữ liệu được phép dùng, điều kiện với người học, thông báo, bên nhận, thời hạn và ca kiểm thử; điểm chưa rõ có người xử lý. Dữ liệu của học viên đã thu cho việc lưu tiến độ **không tự động là nguồn được phép cho mọi hình thức lập hồ sơ mới**.

### Kết luận rút ra từ tình huống

Việc mở rộng mục đích thường ẩn trong yêu cầu có vẻ nhỏ: “thêm dashboard”, “thêm SDK”, “dùng dữ liệu hiện có để huấn luyện mô hình”, “gửi thông báo thông minh”. Quy trình purpose review giúp nhận ra điều gì đã thay đổi **trước khi** dữ liệu bị sao chép hoặc sử dụng ngoài thiết kế cũ.

## 11. Kiểm thử giới hạn mục đích trong sản phẩm

Nếu mục đích chỉ hiện diện trong tài liệu, đội kỹ thuật không thể biết hệ thống có thực sự làm đúng không. Đặt test case theo **mục đích, luồng, bên nhận và vòng đời**.

| Tình huống kiểm thử | Hành vi mong đợi trong thiết kế minh họa | Bằng chứng |
| --- | --- | --- |
| Người dùng đăng ký vé bằng email | Form và API chỉ thu trường cần cho đăng ký | Payload kiểm thử và schema |
| Không đủ điều kiện gửi bản tin | Email đăng ký không được đưa vào danh sách tiếp thị | Sự kiện gửi đi, danh sách bên nhận |
| Sự kiện đo lường được phát sinh | Không kèm email, số điện thoại, token hoặc nội dung form khi không cần | Request network, sự kiện analytics |
| Nhân viên không có quyền mở danh sách email | Truy cập hoặc xuất dữ liệu bị từ chối | Test phân quyền và audit |
| Một job mới muốn gửi dữ liệu cho đối tác | Chỉ được gửi khi mục đích và bên nhận đã được xác minh/phê duyệt | Workflow review, cấu hình và kiểm thử |
| Bản ghi hết thời hạn lưu theo chính sách | Dữ liệu được xử lý hết hạn ở các hệ thống liên quan theo thiết kế | Kết quả job, kiểm thử lỗi, nơi lưu thứ cấp |
| Người nhận được đăng ký hộ yêu cầu liên quan dữ liệu | Có kênh xử lý phù hợp và bảo vệ dữ liệu của người đăng ký | Quy trình thử nghiệm và biên bản phản hồi |
| Pipeline thay đổi trường hoặc mục đích | Kích hoạt rà soát thay đổi và cập nhật purpose register/data inventory | Change request, người duyệt, test mới |

Không nên dùng dữ liệu người thật cho bài test khi có thể thay bằng dữ liệu mô phỏng. Dữ liệu test hoặc staging sao chép từ production vẫn có thể chứa dữ liệu cá nhân và đòi hỏi kiểm soát tương ứng.

## 12. Trách nhiệm phối hợp trong việc xác định mục đích

| Vai trò | Đóng góp | Kết quả cần cung cấp |
| --- | --- | --- |
| **Product/Business** | Xác định kết quả nghiệp vụ, hành vi người dùng, mục đích chính/phụ và phương án ít dữ liệu | Feature brief, mô tả mục đích và lý do cần từng loại dữ liệu |
| **Legal/Privacy** | Đánh giá điều kiện pháp lý, minh bạch, quyền cá nhân, thay đổi mục đích và nhu cầu PIA/DPIA | Kết luận/điều kiện, điểm mở và đầu mối xử lý |
| **Security** | Đánh giá rủi ro truy cập, chia sẻ, suy luận, log, nhà cung cấp và cách thực thi giới hạn | Threat/risk review, yêu cầu phân quyền và giám sát |
| **Engineering/Data** | Xác minh schema, API, pipeline, khả năng giảm dữ liệu, các nơi nhận, retention/xóa | Data flow, thiết kế, cấu hình, kiểm thử kỹ thuật |
| **UX/Content** | Diễn đạt thông báo, lựa chọn và trải nghiệm có thể hiểu | Nội dung hiển thị đúng mục đích, không gây hiểu nhầm |
| **QA/Operations/Support** | Kiểm tra thực thi mục đích, tiếp nhận yêu cầu, vận hành vòng đời | Test cases, checklist, dấu vết và tình huống xử lý |

Trong tổ chức nhỏ, một người có thể làm nhiều việc, nhưng **mục đích nghiệp vụ, kết luận pháp lý và bằng chứng kỹ thuật** vẫn phải được phân biệt để tránh giả định sai. Phê duyệt theo thẩm quyền nội bộ không thay thế yêu cầu bắt buộc theo luật áp dụng.

### Họp review ngắn nên trả lời gì?

Một cuộc rà soát trước khi thu thập có thể đi lần lượt theo bảy câu:

1. Tính năng đạt kết quả nào đối với người dùng?
2. Mỗi mục đích xử lý cụ thể là gì, có mục đích phụ hay không?
3. Mỗi trường dữ liệu có lý do cần và phương án ít dữ liệu hơn chưa?
4. Dữ liệu nói về ai, được nhận từ đâu và sẽ đi đến ai?
5. Điều kiện pháp lý và thông báo nào đã xác minh, điều gì còn mở?
6. Retention, quyền truy cập, yêu cầu từ chủ thể và xóa sẽ được thực thi thế nào?
7. Ai có quyền chốt quyết định và điều kiện nào sẽ khiến phải đánh giá lại?

Biên bản cần ghi **quyết định, điều kiện, bằng chứng, chủ sở hữu và ngày xem lại**. Một dòng “Privacy đã review” không đủ thay cho yêu cầu triển khai cụ thể.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm? | Cách khắc phục |
| --- | --- | --- |
| Thu nhiều dữ liệu vì “sau này có thể cần” | Không chứng minh được sự cần thiết, tăng rủi ro và chi phí quản lý | Xác định mục đích trước; bỏ trường không cần hoặc tách đề xuất |
| Ghi mục đích quá rộng như “kinh doanh và phát triển” | Không rõ giới hạn sử dụng và khó kiểm thử | Viết bằng hành động, dữ liệu, kết quả và đối tượng cụ thể |
| Nhầm mục đích với checkbox đồng ý | Không xác định đúng hoạt động và điều kiện | Phân biệt purpose với căn cứ/điều kiện theo luật áp dụng |
| Chỉ xét mục đích tại giao diện | SDK, backend, log và đối tác có thể xử lý khác | Kiểm tra cả API payload, pipeline, bản sao và bên nhận |
| Dùng dữ liệu cũ cho AI, quảng cáo hoặc đối tác mà không review | Mục đích mới có thể thay đổi rủi ro, quyền và minh bạch | Tạo purpose ID mới hoặc cập nhật, đánh giá điều kiện trước khi dùng |
| Gộp giao dịch bắt buộc với tiếp thị | Người dùng khó hiểu và khó kiểm soát hoạt động phụ | Tách mục đích, dữ liệu và cơ chế áp dụng phù hợp |
| Mặc định thời hạn lưu giống nhau cho mọi mục đích | Giữ lâu hơn nhu cầu hoặc xóa dữ liệu cần giữ hợp lệ | Thiết kế retention theo hoạt động và nghĩa vụ áp dụng |
| Gắn nhãn mục đích trong database nhưng không cưỡng chế | Luồng mới vẫn có thể lấy và gửi dữ liệu trái phạm vi | Phân quyền, schema, kiểm tra bên nhận, monitor và test |
| Xem Security phê duyệt là đủ cho mọi mục đích | Kiểm soát kỹ thuật không trả lời tính cần thiết hoặc điều kiện pháp lý | Product, Legal/Privacy và Engineering cùng rà soát |
| Không ghi quyết định và phiên bản | Khó chứng minh vì sao thu thập, không biết khi nào phải review lại | Duy trì purpose register gắn change management |

## 14. Bài tập thực hành: ba yêu cầu thường gặp

### Bài tập A — Biểu mẫu đăng ký sự kiện

Một hội thảo miễn phí dự định yêu cầu: họ tên, email, số điện thoại, ngày sinh, công ty, chức danh, địa chỉ nhà và câu hỏi về sở thích. Đội tổ chức cần gửi vé, kiểm tra số người tham dự và muốn quảng bá sự kiện khác trong tương lai.

**Yêu cầu:** (1) Viết ít nhất hai mục đích cụ thể và tách mục đích tiếp thị; (2) phân loại mỗi trường thành cần/có thể cân nhắc/không chứng minh được nhu cầu theo mục đích; (3) đề xuất biểu mẫu tối thiểu; (4) nêu những điều cần xác minh cho việc đăng ký hộ người khác; (5) đề xuất ba test case.

**Đáp án định hướng:** Mục đích gửi vé có thể chỉ cần email, mã vé và tên hiển thị nếu check-in thực sự cần. Đo lượng đăng ký có thể dùng phép đếm tổng hợp. Tiếp thị là hoạt động riêng, cần điều kiện và trải nghiệm thích hợp theo luật áp dụng. Ngày sinh, địa chỉ nhà và số điện thoại không mặc định cần cho kịch bản gửi vé email. Kiểm thử payload API, việc không tự thêm email vào danh sách quảng cáo và dữ liệu nhà cung cấp nhận.

### Bài tập B — App muốn thu vị trí liên tục

Một app dự báo thời tiết hiển thị dự báo theo khu vực. Nhóm Product đề xuất giữ vị trí chính xác mỗi phút để “tạo trải nghiệm cá nhân hóa tốt hơn”.

**Yêu cầu:** Viết mục đích cụ thể của tính năng dự báo; đề xuất ba phương án ít dữ liệu hơn; chỉ ra mục đích nào khác nếu app lưu lịch sử vị trí để quảng cáo; xác định các câu hỏi Legal/Privacy, Security và Engineering cần trả lời.

**Đáp án định hướng:** Dự báo theo địa điểm có thể chỉ cần người dùng chọn khu vực, vị trí xấp xỉ hoặc lấy vị trí tại thời điểm yêu cầu tùy thiết kế. Việc giữ lịch sử vị trí liên tục cần mục đích và đánh giá riêng. Cần xét độ chính xác, thời hạn, thông báo, quyền, bên nhận, khả năng suy ra thông tin nhạy cảm và mức độ cần thiết.

### Bài tập C — Tái sử dụng dữ liệu để huấn luyện mô hình

Nền tảng hỗ trợ khách hàng lưu nội dung chat để xử lý yêu cầu. Nhóm công nghệ muốn dùng toàn bộ lịch sử chat cho mục tiêu huấn luyện công cụ tóm tắt tự động, bao gồm hội thoại có dữ liệu người được nhắc đến và tài liệu đính kèm.

**Yêu cầu:** Xác định mục đích ban đầu và mục đích mới; nhóm chủ thể liên quan; loại dữ liệu có thể vượt nhu cầu; phương án giảm dữ liệu; luồng nhà cung cấp; quyền và retention; những điểm chưa xác minh cần chặn triển khai.

**Đáp án định hướng:** Xử lý ticket hiện tại và huấn luyện mô hình là hai hoạt động cần xem xét riêng. Chat có thể chứa dữ liệu của khách hàng, nhân viên và bên thứ ba; có thể cần lọc/giảm định danh, giới hạn tập dữ liệu, chọn phương án dữ liệu tổng hợp hoặc giả lập, phân quyền và đánh giá điều kiện pháp lý, hợp đồng và rủi ro. Không dùng “dữ liệu đã thu rồi” làm lý do triển khai trực tiếp.

## 15. Checklist trước khi cho phép thu thập hoặc dùng dữ liệu

- [ ] Mỗi hoạt động xử lý có **mục đích cụ thể**, kết quả nghiệp vụ và chủ sở hữu.
- [ ] Mục đích chính, mục đích phụ và hoạt động mới được phân biệt rõ.
- [ ] Mỗi trường dữ liệu có giải thích tính cần thiết; đã xem xét cách làm ít dữ liệu hơn.
- [ ] Nhóm chủ thể và trường hợp nhập hộ/quan sát/suy luận đã được xác định.
- [ ] Các nguồn, API, hệ thống lưu, log, SDK và bên nhận đã được mô tả.
- [ ] Căn cứ, điều kiện pháp lý và nhu cầu đánh giá tác động được xác minh hoặc có đầu mối xử lý điểm mở.
- [ ] Thông báo và trải nghiệm người dùng phản ánh đúng mục đích và điều kiện áp dụng.
- [ ] Quyền truy cập, chia sẻ, retention/xóa, bao gồm bản sao và nhà cung cấp, có phương án rõ.
- [ ] Các trường hoặc luồng không thuộc mục đích hiện tại được giới hạn bằng kiểm soát kỹ thuật phù hợp.
- [ ] Có test case xác minh payload thực, người nhận, mục đích phụ và dữ liệu hết hạn.
- [ ] Đã ghi decision log, người có thẩm quyền và điều kiện yêu cầu đánh giá lại.

**Tiêu chí hoàn thành:** Một người chưa tham gia dự án có thể đọc purpose register, chọn bất kỳ trường dữ liệu nào và trả lời **vì sao cần → được xử lý ở đâu → dùng cho hoạt động gì → ai được nhận → giữ đến khi nào → kiểm chứng giới hạn ra sao**. Nếu một mắt xích chưa rõ, tài liệu phải nêu chính xác điểm cần xác minh và người phụ trách.

## 16. Câu hỏi tự kiểm tra cuối bài

1. Vì sao phải xác định mục đích trước khi thiết kế biểu mẫu, thay vì chỉ ghi mục đích khi cập nhật chính sách quyền riêng tư?
2. Khác biệt giữa “đo tỷ lệ rời bỏ đăng ký” và “thu tất cả sự kiện bằng SDK” là gì?
3. Vì sao mục đích xử lý và căn cứ xử lý không phải cùng một khái niệm?
4. Nếu email đã được thu để gửi vé, có thể tự dùng nó để gửi quảng cáo không? Cần xem xét điều gì?
5. Làm sao chứng minh một trường dữ liệu là cần thiết cho tính năng?
6. Một purpose register nên có những trường nào để hỗ trợ kiểm thử và vòng đời dữ liệu?
7. Vì sao một SDK mới, đối tác mới hoặc mô hình suy luận mới cần kích hoạt review mục đích?
8. Một dữ liệu được giữ cho nhiều hoạt động có thể có thời hạn và điều kiện xử lý khác nhau như thế nào?
9. Làm sao kiểm tra việc hạn chế mục đích ở cả frontend, API, pipeline và nhà cung cấp?
10. Khi chưa xác minh điều kiện pháp lý cho một mục đích phụ, nhóm nên làm gì?

**Gợi ý đối chiếu:** Mục đích xác định phạm vi của thu thập và sử dụng, còn công nghệ chỉ mô tả phương tiện; căn cứ xử lý là vấn đề phải đánh giá riêng. Dữ liệu có sẵn không tự cho phép tái sử dụng; nhu cầu phải được kiểm tra cùng phương án ít dữ liệu hơn. Purpose register liên kết owner, dữ liệu, chủ thể, hệ thống, bên nhận, retention, điều kiện và test. Mục đích mới phải được rà soát trước khi xử lý, với trạng thái chờ xác minh và đầu mối rõ ràng nếu còn điểm mở.

## 17. Ghi nhớ và áp dụng

**Mục đích phải đi trước dữ liệu.** Khi có mục đích cụ thể, rõ ràng và đã được đánh giá phù hợp, nhóm sản phẩm có thể quyết định liệu một trường có thật sự cần thu; đội kỹ thuật có thể giới hạn API, sự kiện và người nhận; Security có thể xác minh kiểm soát; Legal/Privacy có thể xem xét căn cứ, thông báo, quyền của cá nhân và nghĩa vụ liên quan.

Với yêu cầu sản phẩm tiếp theo, hãy viết trước **một câu mục đích, một bảng dữ liệu tối thiểu và một danh sách các hành vi không nằm trong mục đích hiện tại**, rồi mới thiết kế form, database hoặc SDK. Mỗi lần muốn mở rộng cách sử dụng dữ liệu, kiểm tra lại mục đích, điều kiện, tác động và quyền riêng tư trước khi triển khai. Đó là cách biến nguyên tắc **giới hạn mục đích** thành hoạt động có thể thiết kế, đo lường, kiểm thử và duy trì.
