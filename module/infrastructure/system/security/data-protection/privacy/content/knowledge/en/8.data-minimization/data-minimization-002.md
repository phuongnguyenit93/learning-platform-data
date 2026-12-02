# Chọn trường dữ liệu thực sự cần thiết

> **Chương:** Tối thiểu hóa dữ liệu  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, minh bạch, quyền của chủ thể, Privacy by Design, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Product Manager, Business Analyst, UX, Backend/Frontend/Data Engineer, Security, QA và Legal/Privacy.  
> **Sản phẩm thực hành:** Ma trận quyết định từng trường dữ liệu, thiết kế biểu mẫu/API tối thiểu và bộ ca kiểm thử xác nhận hệ thống chỉ thu những gì cần cho mục đích đã xác định.

## 1. Vấn đề: một trường dữ liệu thừa kéo theo những gì?

Một ứng dụng đăng ký hội thảo yêu cầu email để gửi vé nhưng cũng bắt buộc nhập ngày sinh, địa chỉ nhà, số điện thoại, chức danh và công ty. Lý do nhóm sản phẩm đưa ra là: “Có thêm thông tin thì sau này làm phân tích và marketing dễ hơn”.

Mỗi trường thêm vào tạo một chuỗi công việc và rủi ro: thiết kế giao diện; giải thích mục đích; lưu và phân quyền; truyền qua API hoặc nhà cung cấp; tìm khi cá nhân thực hiện quyền; đặt thời hạn lưu; xóa ở kho chính, log, hệ thống phụ và bản sao. Trường thông tin không phục vụ mục đích hiện tại khiến người dùng phải tiết lộ nhiều hơn, trong khi tổ chức phải bảo vệ nhiều hơn và có thêm khả năng xử lý vượt phạm vi.

**Tối thiểu hóa dữ liệu (data minimization)** là nguyên tắc giới hạn dữ liệu cá nhân được xử lý ở mức **phù hợp, liên quan và cần thiết cho mục đích cụ thể**. Nguyên tắc này không đồng nghĩa “không được xử lý dữ liệu cá nhân” hay “luôn chọn ít byte nhất”; mục tiêu là xử lý đủ dữ liệu để thực hiện một mục đích được xác định và đáp ứng yêu cầu áp dụng, đồng thời loại phần thừa hoặc quá chi tiết.

Để lựa chọn trường dữ liệu, câu hỏi cốt lõi không phải **“Trường này có hữu ích không?”**, mà là:

> **“Nếu không thu trường này, mục đích cụ thể nào không đạt được, hoặc yêu cầu hợp lệ nào không thể đáp ứng? Có cách ít dữ liệu hơn để đạt cùng mục đích không?”**

Ví dụ: gửi vé qua email cần một địa chỉ nhận thư phù hợp. Việc yêu cầu số điện thoại chỉ để “có thêm kênh liên lạc” chưa đủ chứng minh cần thiết nếu quy trình hiện tại không gửi SMS, không gọi điện và không có nhu cầu khác được xác định. Nhưng nếu người tham dự **chủ động chọn** nhận vé qua SMS, số điện thoại có thể cần cho mục đích riêng đó; nhóm vẫn phải xác minh điều kiện xử lý và thông báo tương ứng.

### Sau bài này bạn làm được gì?

1. Chuyển mục đích nghiệp vụ thành danh sách trường dữ liệu thực sự cần cho từng thao tác.
2. Phân biệt **bắt buộc cho mục đích**, **có điều kiện**, **tùy chọn theo mục đích riêng** và **không nên thu**.
3. Chứng minh quyết định bằng phương án thay thế, mức chi tiết cần thiết, đối tượng liên quan, rủi ro và kiểm thử.
4. Phát hiện trường dữ liệu bị thu “ngầm” qua API, SDK, nhật ký, tệp đính kèm và nhà cung cấp.
5. Đưa nguyên tắc tối thiểu hóa vào thiết kế biểu mẫu, schema, pipeline, chia sẻ, lưu giữ và xóa.
6. Viết được ma trận trường–mục đích để Product, Engineering, Security và Legal/Privacy cùng rà soát.

## 2. Phân biệt “cần”, “có ích” và “có thể thu”

Không phải dữ liệu nào đem lại lợi ích kinh doanh cũng cần thiết cho một mục đích cụ thể. Một thông tin hữu ích cho phân tích trong tương lai có thể không liên quan đến chức năng hiện tại; nếu muốn sử dụng, nhóm phải xác định **mục đích khác**, đánh giá tính cần thiết riêng và điều kiện xử lý áp dụng.

| Tình huống | Cách nhìn đúng khi chọn trường |
| --- | --- |
| Không có email thì không thể gửi vé qua email | Email có thể cần cho mục đích gửi vé, nhưng không vì thế được dùng cho mục đích khác. |
| Người dùng có thể nhập tên hiển thị để nhân viên check-in dễ gọi | Xác minh có thật cần tên hoặc có thể chỉ dùng mã vé; không tự biến trường này thành bắt buộc. |
| Số điện thoại “phòng khi cần liên hệ” | Mục đích chưa đủ rõ; không thu mặc định chỉ vì khả năng sử dụng trong tương lai. |
| Địa chỉ nhà “để phân tích khách đến từ đâu” | Xem dùng khu vực ở độ chi tiết thấp hoặc thống kê không định danh có đủ đáp ứng không. |
| Ngày sinh đầy đủ để xác minh trên một ngưỡng tuổi | Cân nhắc chỉ xác minh điều kiện tuổi hoặc ghi kết quả đủ điều kiện; trường hợp cần bằng chứng chặt chẽ phải đánh giá riêng. |
| Định danh thiết bị để chống lạm dụng | Cần chứng minh kịch bản rủi ro, mức định danh, thời hạn và giải pháp ít dữ liệu hơn; không suy ra được phép theo dõi mọi hành vi. |
| Ghi toàn bộ payload vào log để debug | Có thể chứa email, token, địa chỉ và dữ liệu nhạy cảm; ưu tiên request ID, mã lỗi, chỉ số kỹ thuật hoặc dữ liệu đã che. |
| Đã có trường trong hệ thống cũ | Sự tồn tại của trường không chứng minh sự cần thiết hiện tại; cần rà soát và giảm thu thập trong thay đổi mới. |

### Bốn loại quyết định trường dữ liệu

| Nhãn | Định nghĩa sử dụng trong thiết kế | Cách triển khai gợi ý |
| --- | --- | --- |
| **Required for purpose** | Không có trường này thì chức năng cụ thể hoặc yêu cầu hợp lệ không đạt được bằng phương án ít dữ liệu hơn phù hợp. | Chỉ bắt buộc trong luồng có mục đích tương ứng; có giải thích và giới hạn rõ. |
| **Conditionally required** | Chỉ cần khi điều kiện nghiệp vụ hoặc lựa chọn của người dùng xảy ra. | Hỏi trường đúng lúc, chỉ khi nhánh chức năng được chọn. |
| **Optional for separate purpose** | Không cần cho chức năng chính; có thể phục vụ mục đích phụ đã được đánh giá riêng. | Không ép nhập để dùng chức năng chính; thiết kế trải nghiệm/điều kiện theo luật áp dụng. |
| **Not justified** | Chưa có mục đích cụ thể hoặc có phương án phù hợp ít dữ liệu hơn. | Không đưa vào form, API, sự kiện, schema hoặc tích hợp. |

Đây là **phân loại kỹ thuật để thảo luận**, không phải nhãn quyết định căn cứ pháp lý. Một trường “required” với một mục đích vẫn có thể bị từ chối triển khai nếu mục đích hoặc điều kiện xử lý chưa đáp ứng quy định áp dụng.

## 3. Tối thiểu hóa liên quan thế nào đến các nguyên tắc khác?

**Giới hạn mục đích:** Trước tiên phải biết **dùng dữ liệu làm gì**. Nếu mục đích mơ hồ, không thể xác định chính xác trường nào cần.

**Minh bạch:** Khi đã chọn trường, phải giải thích dữ liệu được xử lý cho mục đích nào, theo quy định áp dụng. Một form gọn nhưng âm thầm thu thêm thông tin qua SDK vẫn không đáp ứng yêu cầu minh bạch.

**Privacy by Design / Privacy by Default:** Quyết định thu ít dữ liệu cần xuất hiện trong giao diện, hợp đồng API, cấu hình SDK, luồng nội bộ và cả môi trường vận hành. Mặc định chỉ thu dữ liệu cần thiết cho hành vi người dùng đang chọn.

**Giới hạn lưu giữ:** Thu đúng trường nhưng giữ vô thời hạn vẫn tạo rủi ro. Data minimization tập trung vào **dữ liệu và mức chi tiết cần xử lý**; storage limitation/retention tập trung vào **thời gian cần tiếp tục giữ**. Cả hai bổ sung cho nhau.

**Bảo mật:** Mã hóa, xác thực và phân quyền hỗ trợ bảo vệ dữ liệu được phép xử lý. Chúng không biến trường dữ liệu không cần thiết thành cần thiết. Thông tin không được thu ngay từ đầu thì không thể bị lộ từ kho của tổ chức do đã thu trường đó.

**Quyền chủ thể:** Ít dữ liệu hơn có thể giảm phạm vi phải tìm, cung cấp, chỉnh sửa hoặc xóa; tuy nhiên vẫn phải thiết kế quy trình hỗ trợ quyền áp dụng, kể cả nơi có bản sao hoặc bên xử lý.

**Đánh giá tác động quyền riêng tư:** Khi xét loại dữ liệu, độ chi tiết hoặc khả năng liên kết, cần cân nhắc hậu quả với con người. Có trường dữ liệu đặc biệt nhạy cảm hoặc tập hợp trường tạo khả năng suy luận cao dù mỗi trường nhìn riêng có vẻ bình thường.

## 4. Bảy phép thử để quyết định một trường có thực sự cần thiết

Đưa **mỗi trường dự kiến thu** qua các phép thử sau, theo từng mục đích. Không nên chỉ chấm điểm tổng để tự động kết luận “được thu”; cần ghi lý do và người xác nhận.

### Phép thử 1 — Mục đích có được xác định đủ cụ thể không?

Viết mục đích thành hành động và kết quả có thể kiểm chứng. “Tăng tương tác” chưa đủ để chọn trường; “gửi thay đổi lịch hẹn đến kênh liên hệ mà người dùng đã chọn” rõ hơn. Nếu mục đích chưa rõ, **dừng việc bổ sung trường** và làm rõ nhu cầu.

### Phép thử 2 — Không có trường thì kết quả nào thất bại?

Đề xuất một thao tác kiểm thử cụ thể. “Không có email thì không gửi được vé qua email” là giả thuyết có thể kiểm chứng. “Có số điện thoại sẽ chăm sóc khách hàng tốt hơn” là lợi ích chung; cần xác định kịch bản thực tế và xác suất nhu cầu.

### Phép thử 3 — Có phương án ít dữ liệu hơn không?

Thử bỏ trường, dùng dữ liệu tổng hợp, biến cờ có/không, khoảng giá trị, mã một lần, phương án xử lý trên thiết bị, hoặc yêu cầu đúng thời điểm phát sinh nhu cầu. So sánh về **chức năng, độ tin cậy, chi phí triển khai, rủi ro và tính khả thi**, thay vì tự động chọn phương án ít dữ liệu nhất bất chấp mục đích.

### Phép thử 4 — Mức độ chính xác và chi tiết cần đến đâu?

Khi chỉ cần biết người dùng thuộc nhóm tuổi phù hợp, ngày/tháng/năm sinh đầy đủ có thể vượt nhu cầu. Khi chỉ cần thống kê lượt tham dự theo tỉnh, địa chỉ nhà chi tiết có thể không cần. Đánh giá số chữ số, độ chính xác thời gian/vị trí, tần suất lấy mẫu và phạm vi lịch sử.

### Phép thử 5 — Có thể trì hoãn đến đúng thời điểm không?

Không cần hỏi địa chỉ giao hàng ngay khi người dùng xem danh mục sản phẩm nếu chỉ cần địa chỉ lúc đặt giao hàng. Không cần thu thông tin người được đề cử trước khi người dùng chọn chức năng giới thiệu. **Thu đúng lúc (just-in-time)** giúp tránh tích lũy dữ liệu không phục vụ giao dịch nào.

### Phép thử 6 — Trường này ảnh hưởng đến ai và có thể liên kết với gì?

Xem người có dữ liệu là ai: người tạo tài khoản, người được nhập hộ, người trong ảnh, khách chưa đăng nhập, trẻ em hoặc nhân viên. Một mã phiên kết hợp vị trí và thời gian có thể tạo hồ sơ nhận diện gián tiếp; tách tên khỏi sự kiện không đủ để khẳng định ẩn danh.

### Phép thử 7 — Nếu quyết định thu, giới hạn sử dụng và vòng đời ra sao?

Xác định nguồn, bên nhận, phân quyền, mục đích, thời hạn và cách xóa; kiểm tra xem SDK, backend hoặc log có âm thầm thu thêm dữ liệu không. Legal/Privacy cần xác minh căn cứ và điều kiện xử lý theo quy định áp dụng. Nếu các thông tin quan trọng chưa rõ, ghi **chưa xác minh** với người chịu trách nhiệm và điều kiện hoàn thành.

### Ma trận quyết định có bằng chứng

| Trường | Mục đích cụ thể | Không có thì sao? | Phương án ít dữ liệu | Quyết định | Bằng chứng/điểm mở |
| --- | --- | --- | --- | --- | --- |
| Email người nhận vé | Gửi vé qua email | Không gửi được đến địa chỉ nhận | Link vé trong tài khoản nếu chọn luồng khác | Required trong luồng email | Feature flow, API schema; rà soát bên gửi email |
| Số điện thoại | Gửi vé qua email | Không ảnh hưởng | Không thu; chỉ hỏi nếu chọn SMS | Not justified trong luồng email | Chưa có kịch bản cần gọi |
| Ngày sinh đầy đủ | Xác minh người thuộc nhóm đủ tuổi | Có thể còn cách xác minh khác | Kiểm tra ngưỡng tuổi, cờ đủ điều kiện | Pending choice | Xác minh yêu cầu về tuổi và bằng chứng cần giữ |
| Mã phiên cho thống kê | Đếm lượt hoàn tất biểu mẫu | Có thể không tính được một số chỉ số theo phiên | Bộ đếm tổng hợp, phiên ngắn hạn | Conditionally required nếu có lý do | Thử đo bằng số liệu ít định danh |

Không nên đánh dấu “required” bằng thói quen của đội kỹ thuật. Quyết định phải phản ánh **một mục đích và một kịch bản đã kiểm tra**, không mặc định áp dụng cho mọi người dùng hoặc mọi luồng.

## 5. Quy trình tám bước chọn trường trước khi triển khai

### Bước 1 — Khóa phạm vi chức năng và mục đích

Product/Business Analyst viết kết quả người dùng cần đạt, phân tách mục đích chính và phụ. Ví dụ, “đăng ký để nhận vé” và “nhận bản tin các sự kiện khác” là hai hoạt động có thể đòi hỏi điều kiện và dữ liệu khác nhau. Mỗi mục đích có mã và chủ sở hữu.

**Đầu ra:** purpose statement và danh sách kết quả có thể kiểm thử.

### Bước 2 — Vẽ hành trình người dùng và dữ liệu tối thiểu

Đi qua từng bước: bắt đầu, nhập dữ liệu, gửi yêu cầu, nhận kết quả, hỗ trợ, đóng tài khoản/hết nhu cầu. Ở mỗi bước hỏi: “Cần thông tin gì để đi sang bước tiếp theo?”. Đừng sao chép nguyên form cũ làm bản thiết kế mặc định.

**Đầu ra:** luồng UX và tập trường ban đầu kèm thời điểm cần thu.

### Bước 3 — Phân loại trường theo bốn nhãn

Đối với từng mục đích, đánh dấu required, conditionally required, optional for separate purpose, not justified. Một trường có thể thuộc nhãn khác giữa các luồng: điện thoại có thể không cần khi gửi vé email nhưng cần nếu người dùng chọn nhận vé qua SMS.

**Đầu ra:** ma trận trường–mục đích và giải thích phụ thuộc.

### Bước 4 — Thử phương án ít dữ liệu hơn

Product, UX và Engineering thử rút trường, giảm độ chi tiết, dùng lựa chọn theo ngưỡng, tổng hợp, xử lý cục bộ hoặc nhập đúng lúc. Đo tác động lên khả năng hoàn thành chức năng và tính tin cậy. Nếu phương án ít dữ liệu không đáp ứng yêu cầu đã xác minh, ghi bằng chứng thay vì loại bỏ vô điều kiện.

**Đầu ra:** phương án chọn, phương án bỏ và lý do.

### Bước 5 — Rà soát chủ thể, điều kiện pháp lý và rủi ro

Legal/Privacy xác minh căn cứ/điều kiện xử lý, thông báo, quyền, yêu cầu đặc biệt và nhu cầu PIA/DPIA khi phù hợp. Security đánh giá khả năng lộ, tái nhận dạng, truy cập sai, suy luận và nhà cung cấp. Không dùng “đã mã hóa” để thay quyết định về sự cần thiết.

**Đầu ra:** kết luận hoặc các điều kiện chưa hoàn tất có người phụ trách.

### Bước 6 — Chuyển quyết định thành hợp đồng dữ liệu

Engineering giới hạn form, API, schema, event, log, pipeline, bên nhận và quyền truy cập. Trường không thuộc mục đích hiện tại cần vắng mặt ở những nơi có thể phát sinh. Với trường có điều kiện, backend phải xác minh điều kiện nghiệp vụ thay vì chỉ dựa vào việc frontend ẩn/hiện.

**Đầu ra:** field contract, dữ liệu được phép đi qua từng ranh giới và cấu hình xử lý.

### Bước 7 — Kiểm thử âm tính: chứng minh trường thừa **không** được thu

QA không chỉ kiểm tra “đăng ký thành công”. Cần bắt request mạng, kiểm tra log, event analytics, hàng đợi, API tới bên thứ ba, dữ liệu trong kho thứ cấp và dữ liệu khi chọn/tắt chức năng phụ. Thử gửi trường thừa trực tiếp vào API; backend phải có hành vi từ chối hoặc bỏ qua theo hợp đồng đã quyết định, không tự lưu vì client gửi lên.

**Đầu ra:** ca kiểm thử, kết quả, bằng chứng đã che thông tin nhạy cảm.

### Bước 8 — Ghi quyết định và kiểm soát thay đổi

Lưu ma trận, owner, ngày review và trigger: tính năng mới, mục đích mới, thêm trường, SDK, mô hình suy luận, nhà cung cấp hoặc yêu cầu lưu giữ. Khi một nhóm muốn “thu thêm một chút để tiện sau này”, mở lại phép thử 1–7 trước khi triển khai.

**Đầu ra:** bản quyết định được tham chiếu trong feature brief, data inventory và checklist phát hành.

~~~mermaid
flowchart TD
    A["Mục đích cụ thể và người dùng"] --> B["Hành trình, dữ liệu dự kiến"]
    B --> C["Ma trận từng trường / mục đích"]
    C --> D["Thử bỏ trường, giảm chi tiết,<br/>thu đúng lúc, dùng tổng hợp"]
    D --> E["Pháp lý / Privacy + Security<br/>rà soát điều kiện và rủi ro"]
    E --> F{"Trường có thực sự cần<br/>và đủ điều kiện xử lý?"}
    F -->|"Không / chưa rõ"| G["Bỏ trường, thay phương án,<br/>hoặc làm rõ điểm mở"]
    G --> C
    F -->|"Có"| H["Thiết kế form, API, event,<br/>quyền và retention"]
    H --> I["QA kiểm thử cả trường bị cấm"]
    I --> J["Phát hành và review khi thay đổi"]
~~~

## 6. Ví dụ xuyên suốt: thiết kế form đăng ký hội thảo

**Yêu cầu:** Người dùng đăng ký tham dự, nhận vé qua email, nhân viên quét mã vé tại cổng. Đội tổ chức muốn biết số lượt đăng ký theo từng phiên và có ý định quảng bá sự kiện khác trong tương lai.

### 6.1. Chia mục đích trước khi chọn trường

| Mã mục đích | Hoạt động | Kết quả cần đạt | Câu hỏi giảm dữ liệu |
| --- | --- | --- | --- |
| P-TICKET | Tạo và gửi vé | Người đăng ký nhận được mã vé hợp lệ | Có cần họ tên đầy đủ hay chỉ mã vé + kênh gửi? |
| P-CHECKIN | Xác nhận lượt vào cửa | Vé được xác thực và không sử dụng quá phạm vi | Có thể dùng mã ngẫu nhiên thay định danh trực tiếp? |
| P-METRIC | Thống kê đăng ký | Biết tổng số hoàn tất theo từng bước | Có cần nhật ký cấp người hay đếm sự kiện tổng hợp? |
| P-NEWS | Thông tin sự kiện tương lai | Gửi tin đến người thuộc đối tượng nhận hợp lệ | Phải tách mục đích và điều kiện tương ứng như thế nào? |
| P-SECURITY | Phòng ngừa hành vi lạm dụng | Phát hiện đăng ký tự động và truy cập bất thường | Thu/giữ thông tin gì là tương xứng với rủi ro? |

### 6.2. Quyết định theo từng trường

| Trường ứng viên | P-TICKET / P-CHECKIN | Mục đích phụ | Phương án giảm thiểu | Quyết định trong ví dụ |
| --- | --- | --- | --- | --- |
| **Email** | Dùng để gửi vé qua email | Có thể liên quan P-NEWS nhưng không tự hợp nhất | Chỉ đưa cho hệ thống gửi vé; không gửi vào analytics | Bắt buộc cho luồng gửi vé email |
| **Mã vé ngẫu nhiên** | Dùng để check-in | Không cần cho marketing | Token ngẫu nhiên có hạn dùng; không gắn email trong URL | Bắt buộc theo thiết kế quét vé |
| **Họ tên** | Chưa chắc cần nếu check-in bằng mã | Có thể phục vụ trải nghiệm cá nhân hóa khác | Không thu, hoặc cho nhập tên hiển thị khi thật sự cần | Cần xác minh; không mặc định bắt buộc |
| **Số điện thoại** | Không cần trong luồng gửi email | Có thể cần nếu chọn SMS | Chỉ hỏi khi người dùng chọn kênh SMS | Không thu trong luồng mặc định |
| **Ngày/tháng/năm sinh** | Không cần ở hội thảo không giới hạn tuổi | Không có mục đích đã được xác định | Không đưa vào form hoặc sự kiện | Không thu |
| **Địa chỉ nhà** | Không có bước giao vé vật lý | Có thể được đề xuất cho marketing | Nếu chỉ thống kê vùng, cân nhắc chọn vùng ít chi tiết | Không thu địa chỉ đầy đủ |
| **Tên công ty / chức danh** | Không cần cho vé theo mô tả | Có thể phục vụ kết nối doanh nghiệp nếu có chức năng riêng | Chỉ hỏi ở chức năng tự chọn; xác minh nhu cầu | Không thu mặc định |
| **Thời điểm đăng ký** | Có thể cần để chống trùng/kiểm tra giao dịch | Có thể dùng để thống kê | Chỉ giữ độ chính xác và thời gian phù hợp | Có điều kiện; đánh giá nhu cầu thực tế |
| **IP / thiết bị** | Không cần để gửi vé theo nghĩa hẹp | Có thể liên quan P-SECURITY | Không log nguyên payload; giới hạn chi tiết, quyền và thời hạn | Đánh giá riêng theo mục đích bảo vệ hệ thống |
| **Lựa chọn nhận bản tin** | Không cần để gửi vé | Có thể là thông tin quản lý một mục đích riêng | Không gắn mặc định; chỉ ghi trạng thái cần thiết cho việc chứng minh lựa chọn khi áp dụng | Tách khỏi P-TICKET, xác minh yêu cầu áp dụng |

**Lưu ý:** Bảng này là một **thiết kế minh họa**, chưa phải kết luận về căn cứ xử lý, thời hạn hay danh sách trường bắt buộc cho mọi hội thảo. Hội thảo có xác minh độ tuổi, suất ăn đặc biệt hoặc giao nhận tài liệu có thể có mục đích và trường khác; mỗi trường mới phải được đánh giá riêng. Đặc biệt, thu thông tin về nhu cầu hỗ trợ hoặc sức khỏe có thể đòi hỏi cân nhắc thêm về tính nhạy cảm và cách tổ chức hỗ trợ ít dữ liệu nhất.

### 6.3. Minh họa luồng dữ liệu đã giảm thiểu

~~~mermaid
flowchart LR
    U["Người đăng ký"] --> F["Form: email + lựa chọn<br/>thực sự cần"]
    F --> API["API giới hạn trường"]
    API --> DB[("Đăng ký + mã vé")]
    API --> Q["Hàng đợi gửi vé<br/>chỉ trường cần gửi"]
    Q --> M["Nhà cung cấp email"]
    API --> C["Bộ đếm thống kê<br/>ít định danh"]
    DB --> CK["Quét mã vé"]
    API --> L["Log kỹ thuật<br/>đã giảm payload"]
~~~

Sơ đồ nhắc rằng **không thu trên form** chưa đủ: một SDK có thể gửi địa chỉ IP, định danh thiết bị và sự kiện chi tiết; một log có thể tự ghi toàn bộ request; hoặc nhà cung cấp email có thể lưu dữ liệu ngoài vòng đời mong muốn. Phải rà soát **tập dữ liệu thực đi qua từng nhánh**.

### 6.4. Trường hợp đăng ký hộ

Người đăng ký có thể nhập email của đồng nghiệp để họ nhận vé. Khi đó người nhận vé là một chủ thể dữ liệu khác, dù không thao tác trên form. Phải xem xét việc thông báo, xử lý yêu cầu và truy cập đúng phạm vi theo quy định áp dụng. Không giải quyết bằng cách yêu cầu thêm ngày sinh/số định danh của người nhận nếu chưa chứng minh cần thiết.

## 7. Kỹ thuật giảm dữ liệu ở từng lớp hệ thống

### 7.1. Frontend và UX

**Chỉ hỏi khi cần**, theo hành động người dùng đã chọn. Nếu chỉ giao hàng sau khi đặt mua, hỏi địa chỉ lúc chọn giao hàng; nếu một tính năng cần số điện thoại cho SMS, hiện trường sau khi chọn kênh SMS. Giải thích ngắn gọn vì sao trường cần thiết, phân biệt bắt buộc/tùy chọn bằng ngữ nghĩa rõ ràng; tránh dùng cản trở giao diện để ép người dùng cung cấp thông tin cho mục đích phụ.

Đừng coi việc **ẩn trường trên form** là đủ. Autocomplete, analytics, SDK, upload file và request tự động vẫn có thể thu dữ liệu. Form tối thiểu cần đi kèm API và cấu hình thu thập tối thiểu.

### 7.2. API và backend

Thiết kế schema theo chức năng, áp dụng **allowlist** trường đầu vào; kiểm soát độ dài và định dạng; từ chối dữ liệu ngoài hợp đồng hoặc bỏ qua một cách nhất quán, có kiểm thử. Không lưu toàn bộ đối tượng JSON từ client để “phòng khi cần” nếu chứa trường chưa được xác minh. Nếu sử dụng thư viện mapping tự động, đảm bảo các trường client không được phép không thể tự đi vào model lưu trữ.

**Ví dụ TypeScript minh họa** giới hạn payload cho luồng gửi vé email:

~~~typescript
type TicketRegistrationInput = {
  email: string;
  eventId: string;
};

function parseTicketRegistration(body: unknown): TicketRegistrationInput {
  if (typeof body !== "object" || body === null || Array.isArray(body)) {
    throw new Error("Invalid request");
  }

  const input = body as Record<string, unknown>;
  const permitted = new Set(["email", "eventId"]);
  for (const field of Object.keys(input)) {
    if (!permitted.has(field)) {
      throw new Error("Unexpected field");
    }
  }

  if (typeof input.email !== "string" || typeof input.eventId !== "string") {
    throw new Error("Invalid input");
  }

  // Minh họa allowlist; production còn cần kiểm tra giá trị, độ dài,
  // phân quyền, chống lạm dụng và xử lý lỗi an toàn.
  return { email: input.email, eventId: input.eventId };
}
~~~

Đoạn code chỉ thể hiện một ý tưởng tối thiểu hóa **theo mục đích đăng ký**. Nó không đầy đủ để dùng trực tiếp trong production và không thể chứng minh căn cứ pháp lý. Ví dụ, việc lưu trữ email, truyền sang bên gửi thư và dữ liệu log vẫn phải được rà soát độc lập.

### 7.3. Cơ sở dữ liệu và mô hình dữ liệu

Không tạo cột dữ liệu cá nhân vì một tiện ích tiềm năng. Với dữ liệu có nhiều mục đích, cần hiểu mối liên hệ giữa tập dữ liệu và **purpose register**; giới hạn quyền theo chức năng và tổ chức dữ liệu dẫn xuất phù hợp. Đừng tạo một hồ sơ định danh tập trung cho tất cả người dùng chỉ để báo cáo nếu một số chức năng có thể chạy với dữ liệu tổng hợp hoặc mã ngắn hạn.

### 7.4. Analytics, SDK và telemetry

Kiểm soát **danh mục sự kiện được phép gửi**, thuộc tính, độ chính xác, tần suất và thời gian giữ. Kiểm tra cả thuộc tính tự động mà SDK thêm, không chỉ những trường do lập trình viên tự điền. Nếu chỉ cần tỷ lệ hoàn thành, đánh giá phương án đếm theo bước thay cho lưu toàn bộ dòng hành vi của từng tài khoản.

Thay vì:

~~~json
{
  "event": "registration_step_completed",
  "email": "alice@example.test",
  "full_name": "Test User",
  "phone": "+0000000000",
  "address": "Example address",
  "step": 2
}
~~~

có thể cân nhắc sự kiện với thuộc tính ít dữ liệu hơn:

~~~json
{
  "event": "registration_step_completed",
  "step": 2,
  "event_version": 1
}
~~~

**Không tự kết luận sự kiện thứ hai đã ẩn danh**: SDK, thời điểm, IP, cookie hoặc bảng liên kết khác vẫn có thể nhận diện người. Phải kiểm tra toàn bộ luồng thực tế, cấu hình và khả năng liên kết.

### 7.5. Log, monitoring và hỗ trợ vận hành

Ưu tiên mã lỗi, request ID và chỉ số kỹ thuật thay vì ghi toàn bộ body, token, ảnh giấy tờ hoặc dữ liệu hồ sơ. Cần chính sách redaction, quyền xem log và thời hạn giữ phù hợp. Trong ticket hỗ trợ, nhân viên không nên mặc định sao chép toàn bộ dữ liệu khách vào ghi chú hoặc file đính kèm; tạo đường dẫn đến thông tin được phân quyền nếu phù hợp.

### 7.6. Data pipeline, BI, báo cáo và AI

Đưa cho job dữ liệu **đúng trường và độ chi tiết**. Nếu cần báo cáo số lượt đăng ký theo khu vực, cân nhắc dùng nhóm khu vực thay vì địa chỉ chính xác; nếu cần huấn luyện mô hình, phải xác định riêng mục đích, nguồn dữ liệu, phạm vi, quyền, thời hạn và nguy cơ suy luận hoặc ghi nhớ dữ liệu cá nhân. Giảm định danh, lọc tập dữ liệu và tính toán tổng hợp có thể giảm rủi ro nhưng **không tự bảo đảm ẩn danh hoặc tính hợp lệ**.

### 7.7. Chia sẻ với bên thứ ba

Kiểm tra trường gửi đi theo từng mục đích và từng nhà cung cấp. Dịch vụ email giao dịch thường cần địa chỉ nhận, nội dung thư và mã vé, không mặc định cần ngày sinh, địa chỉ nhà hoặc lịch sử mua. Giới hạn API payload và quyền truy cập, xác minh bên nhận phụ, cách nhà cung cấp sử dụng, giữ/xóa dữ liệu và điều kiện chuyển giao khi có liên quan.

## 8. Giảm mức chi tiết: không chỉ là xóa cột

Có những bài toán thực sự cần một **loại thông tin**, nhưng không cần giá trị đầy đủ. Hãy chọn mức chi tiết tối thiểu đủ cho chức năng.

| Nhu cầu thực tế | Dữ liệu quá chi tiết | Phương án ít dữ liệu hơn cần đánh giá |
| --- | --- | --- |
| Kiểm tra người dùng vượt ngưỡng tuổi | Toàn bộ ngày/tháng/năm sinh | Cờ đủ điều kiện hoặc nhóm tuổi; xét yêu cầu xác minh theo luật áp dụng |
| Hiển thị thời tiết khu vực | Vị trí GPS liên tục, độ chính xác cao | Thành phố/khu vực hoặc truy vấn vị trí theo yêu cầu |
| Đo lượng khách theo địa bàn | Địa chỉ nhà tới số căn hộ | Quận/tỉnh hoặc nhóm khu vực đủ lớn |
| Thống kê lỗi theo thiết bị | ID thiết bị ổn định và lịch sử dài | Loại thiết bị/phiên ngắn hạn, chỉ số tổng hợp |
| Thống kê lượt hoàn tất biểu mẫu | Chuỗi click đầy đủ gắn tài khoản | Đếm bước hoặc tỷ lệ hoàn thành theo nhóm |
| Xác nhận vé hợp lệ | Email nhúng vào QR code | Mã vé ngẫu nhiên, giới hạn thời gian và quyền sử dụng |
| Phân loại nhu cầu hỗ trợ | Toàn bộ lịch sử cá nhân | Nhóm vấn đề hoặc dữ liệu liên quan đến ticket đang xử lý |
| Báo cáo hiệu suất chương trình | Danh sách chi tiết từng cá nhân | Số liệu theo nhóm đủ lớn, với kiểm tra rủi ro tái nhận diện |

### Các kỹ thuật thường hữu ích

- **Bỏ trường:** Không thu dữ liệu không có mục đích đã chứng minh.
- **Thu theo tình huống:** Chỉ hỏi ở nhánh chức năng sử dụng dữ liệu.
- **Hạn chế độ chính xác:** Nhóm tuổi, khu vực rộng, thời gian làm tròn khi đủ đáp ứng mục đích.
- **Giới hạn tần suất:** Không ghi vị trí hoặc sự kiện liên tục nếu lấy tại thời điểm thao tác đã đủ.
- **Tổng hợp:** Dùng số lượng và tỷ lệ thay cho hồ sơ cấp cá nhân khi có thể.
- **Xử lý cục bộ:** Thực hiện tính toán trên thiết bị thay vì gửi dữ liệu thô lên máy chủ, nếu phù hợp kiến trúc và mục đích.
- **Mã thay thế / bút danh:** Giảm hiển thị định danh trực tiếp; đồng thời quản lý khóa ánh xạ và rủi ro tái liên kết.
- **Tối thiểu hóa bên nhận:** Chỉ truyền trường cần cho hoạt động của bên nhận, không truyền nguyên bản ghi nghiệp vụ.

**Giới hạn quan trọng:** Bút danh và tổng hợp không phải lời bảo đảm ẩn danh. Trong một số tình huống, dữ liệu ít chi tiết quá mức có thể làm tính năng không đủ chính xác, không đáp ứng nghĩa vụ hoặc gây quyết định sai lệch. Quyết định tốt phải có **đánh giá nhu cầu và hệ quả thực tế**, không chỉ mục tiêu giảm số trường.

## 9. Trường hợp biên cần đánh giá cẩn thận

### 9.1. Bằng chứng tuổi hoặc tư cách đủ điều kiện

Nếu dịch vụ chỉ cần biết cá nhân có thuộc một nhóm đủ điều kiện hay không, không mặc định phải lưu ảnh giấy tờ hoặc ngày sinh đầy đủ. Tuy nhiên, một số dịch vụ có thể cần xác minh chính xác và lưu bằng chứng theo quy định áp dụng. Khi đó phải mô tả lý do, phương án thay thế và giới hạn quyền, nơi nhận, thời gian giữ.

### 9.2. Chống gian lận và an ninh

Mục đích bảo vệ tài khoản có thể cần tín hiệu đăng nhập, IP hoặc dữ liệu thiết bị trong một số tình huống. Nhưng cụm từ “vì bảo mật” không phải giấy phép thu mọi trường hoặc theo dõi cá nhân vô hạn. Nên đánh giá rủi ro cụ thể, phương án phát hiện ít dữ liệu, phân quyền truy cập và retention riêng.

### 9.3. Trẻ em và dữ liệu nhạy cảm

Dữ liệu về sức khỏe, sinh trắc học, vị trí chi tiết, hồ sơ học tập trẻ em hoặc các nhóm nhạy cảm khác có thể tạo tác động cao. Giảm thu thập không chỉ là bỏ trường không dùng mà còn phải xét **mức độ chính xác, nội dung suy luận, người có thể truy cập, khả năng liên kết và quyền của người liên quan**. Legal/Privacy cần xác minh các nghĩa vụ bổ sung theo khung áp dụng.

### 9.4. Một trường phục vụ nhiều mục đích

Email có thể đồng thời liên quan đến đăng nhập, gửi hóa đơn, thông báo giao dịch và bản tin tự chọn. Tên trường giống nhau không có nghĩa tất cả hoạt động có cùng điều kiện, thời hạn, bên nhận hoặc cơ chế thực thi quyền. Ghi mối liên hệ trường–mục đích, tách xử lý phụ khi cần.

### 9.5. Thu dữ liệu từ người khác

Trong đơn hàng mua hộ, tên/địa chỉ người nhận có thể cần cho giao hàng nhưng chưa chắc cần cho các tính năng phân tích hoặc quảng cáo. Người nhập thông tin không tự thay thế quyền và lợi ích của người được dữ liệu phản ánh. Xác định nguồn gián tiếp, kênh minh bạch phù hợp và giới hạn thông tin có thể trả lại cho người mua.

### 9.6. “Chúng tôi đã thu ít rồi, có thể giữ mãi”

Không. Chỉ giữ trường cần thiết tại thời điểm thu **không thay thế** việc xác định thời hạn lưu, xóa, ẩn danh khi phù hợp và giới hạn việc sử dụng tiếp. Cùng một tập dữ liệu có thể tồn tại trong backup, log, cache và nhà cung cấp; việc giảm trường và kiểm soát lưu giữ phải được vận hành cùng nhau.

### 9.7. Quy định bắt buộc lưu một số thông tin

Có những thông tin cần cho nghĩa vụ cụ thể hoặc tranh chấp hợp lệ; không nên xóa hoặc không thu nếu thiếu dữ liệu khiến tổ chức không đáp ứng một nghĩa vụ đã được xác minh. Tuy nhiên, cần ghi rõ **nghĩa vụ nào, loại dữ liệu, phạm vi, thời hạn và người có thẩm quyền quyết định**, không dùng “pháp luật yêu cầu” như một lời giải thích chung cho mọi trường.

## 10. Mẫu quyết định field minimization

Mẫu bên dưới là tài liệu kỹ thuật để nhóm phối hợp. Nó không tự thay thế rà soát căn cứ xử lý, thông báo, retention hoặc PIA/DPIA khi pháp luật áp dụng yêu cầu.

~~~yaml
feature: "Đăng ký hội thảo và gửi vé email"
feature_owner: "Event Product"
purpose_id: "P-TICKET"
purpose: "Tạo mã vé và gửi xác nhận đến địa chỉ email người nhận"
subject_groups:
  - "Người nhận vé"
  - "Người đăng ký hộ nếu có dữ liệu liên quan"
fields:
  - name: "email"
    decision: "required_for_purpose"
    reason: "Gửi vé qua kênh email đã chọn"
    alternative_considered: "Link vé trên tài khoản cho luồng khác"
    collect_at: "Đăng ký vé"
    recipients: ["Transactional email provider"]
  - name: "ticket_token"
    decision: "required_for_purpose"
    reason: "Xác thực vé khi tham dự"
    alternative_considered: "Không tìm được phương án tương đương trong luồng quét vé"
    collect_at: "Tạo sau khi đăng ký"
    recipients: ["Check-in service"]
  - name: "phone"
    decision: "not_justified"
    reason: "Luồng hiện tại không gửi SMS hoặc gọi điện"
    collect_at: "never_for_this_purpose"
  - name: "date_of_birth"
    decision: "not_justified"
    reason: "Sự kiện mẫu không có điều kiện tuổi"
    collect_at: "never_for_this_purpose"
  - name: "display_name"
    decision: "pending"
    reason: "Cần xác minh nhu cầu check-in bằng tên"
    alternative_considered: "Chỉ dùng mã vé"
legal_privacy_review:
  status: "pending"
  owner: "Legal/Privacy"
security_review:
  concerns: ["API payload", "Log", "Phân quyền", "Bên nhận"]
retention:
  policy: "pending_approval"
  verify_copies: ["primary", "queue", "log", "backup", "vendor"]
tests:
  - "API từ chối trường phone và date_of_birth trong luồng email"
  - "Dịch vụ gửi vé chỉ nhận trường được phép"
  - "Analytics không tự nhận email hoặc nội dung form"
  - "Kiểm tra dữ liệu ở log, bản sao và nhà cung cấp"
review_triggers:
  - "new_feature"
  - "new_purpose"
  - "new_field"
  - "new_sdk_or_vendor"
  - "retention_change"
~~~

Để tài liệu có giá trị, liên kết với **mục đích, schema API, sơ đồ luồng, data inventory, thông báo, chính sách lưu giữ và test case**. Các mục “pending” cần đầu mối và mốc hoàn tất trước quyết định triển khai tương ứng. Tài liệu không nên chứa giá trị dữ liệu cá nhân thật, thông tin bí mật hoặc token.

## 11. Kiểm thử việc lựa chọn trường trong hệ thống thực tế

### 11.1. Test theo luồng nghiệp vụ

Cho người dùng đăng ký vé bằng đúng những trường được chọn; xác minh chức năng hoàn thành và không đòi trường “để dự phòng”. Thử các nhánh chức năng như nhận SMS, đăng ký hộ, chọn sự kiện giới hạn tuổi; trường có điều kiện chỉ được thu khi điều kiện thực sự xảy ra.

### 11.2. Test trường ngoài phạm vi

Gửi trực tiếp payload có trường phụ chưa được duyệt vào API. Kiểm tra backend không chấp nhận và lưu thêm theo cách ngoài thiết kế. Kiểm tra schema, cơ sở dữ liệu, hàng đợi, event analytics và bản ghi phụ để phát hiện dữ liệu lạ.

### 11.3. Test dữ liệu tự phát sinh

Đo request thực khi bật/tắt SDK, xem header, cookie, query string, event properties và log. Kiểm tra định danh thiết bị, IP, URL chứa token, số điện thoại, email và trường tự động gắn bởi công cụ. Nếu công cụ không cho phép loại trường vượt nhu cầu, cần xem phương án tích hợp khác hoặc điều chỉnh mục đích/điều kiện theo đánh giá.

### 11.4. Test bên nhận và quyền truy cập

Xác minh nhà cung cấp nhận đúng các trường được phép; tài khoản nội bộ chỉ truy cập phần cần cho nhiệm vụ; các luồng export và dashboard không tái tạo thông tin cá nhân quá mức. Việc có chứng chỉ bảo mật của nhà cung cấp không thay cho xác nhận field payload thực tế.

### 11.5. Test vòng đời

Khi dữ liệu hết mục đích và đủ điều kiện xử lý hết hạn, kiểm tra ở kho chính, chỉ mục, cache, file xuất, công cụ phân tích, nhà cung cấp và chính sách backup. Retention là một nghĩa vụ liên quan cần kiểm thử riêng, kể cả khi form đã được giảm thiểu.

| Ca kiểm thử | Dữ liệu đầu vào mô phỏng | Kết quả cần quan sát |
| --- | --- | --- |
| Đăng ký email chuẩn | email + eventId | Hoàn thành vé; chỉ các trường trong hợp đồng được ghi/gửi |
| Thử đưa thêm số điện thoại | email + eventId + phone | API từ chối hoặc xử lý theo hợp đồng chặt; không lưu phone |
| Không bật mục đích phụ | Đăng ký không chọn nhận bản tin | Không tự gửi email sang kênh tiếp thị |
| Bật SDK phân tích | Thực hiện các bước trên form bằng tài khoản thử | Payload không có trường bị cấm; kiểm tra cả metadata do SDK tự thu |
| Nhân viên vai trò thấp | Thử mở dữ liệu ngoài nhiệm vụ | Bị hạn chế theo chính sách đã thiết kế |
| Yêu cầu sửa/xóa hợp lệ | Tài khoản và đăng ký mô phỏng | Tìm đúng dữ liệu, bảo vệ người khác, xử lý nơi liên quan theo điều kiện |
| Thay đổi phiên bản API | Client cố gửi field mới | Phát hiện drift, cập nhật đánh giá trước khi thêm dữ liệu |

Các ca kiểm thử nên dùng dữ liệu mô phỏng. Bản thân test log và ảnh chụp request cũng có thể chứa thông tin cần bảo vệ; chỉ lưu bằng chứng tối thiểu đã kiểm soát.

## 12. Phối hợp vai trò và quản lý quyết định

| Vai trò | Cần đưa ra hoặc xác minh gì? |
| --- | --- |
| **Product/Business Analyst** | Mục đích và nhu cầu cụ thể, trường nào không có thì thất bại, lợi ích/phương án khác |
| **UX/Design** | Trải nghiệm chỉ hỏi khi cần, phân biệt bắt buộc/tùy chọn, giải thích trường rõ ràng |
| **Engineering/Data** | Form/API/schema/event chỉ có trường được duyệt, luồng dữ liệu và bản sao, khả năng tổng hợp/giảm chi tiết |
| **Security** | Nguy cơ nhận diện, thông tin log/SDK, quyền truy cập, bảo vệ bên nhận và bằng chứng kiểm soát |
| **Legal/Privacy** | Căn cứ/điều kiện xử lý theo luật, minh bạch, quyền chủ thể, dữ liệu đặc thù và nhu cầu đánh giá tác động |
| **QA/Operations** | Test trường dư bị chặn, giám sát dữ liệu ngoài dự kiến, retention và xử lý yêu cầu |

**Bất đồng điển hình:** Product muốn thêm số điện thoại để tăng khả năng liên hệ, nhưng nhóm chưa có kênh SMS hoặc kịch bản hỗ trợ cụ thể. Thay vì phê duyệt theo suy đoán, Product viết tình huống, Engineering kiểm tra khả năng khác, Security/Privacy đánh giá tác động và nhóm thống nhất **bỏ khỏi phiên bản hiện tại hoặc thiết kế mục đích/luồng bổ sung có điều kiện**. Ghi quyết định để lần sau không phải tranh luận lại từ đầu.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Thu trường “có thể dùng sau này” | Tích lũy dữ liệu vượt mục đích, tăng rủi ro và chi phí quản lý | Chỉ thu cho mục đích hiện tại đã xác định và đánh giá |
| Nghĩ rằng “tùy chọn” đồng nghĩa với “cần thiết” | Vẫn thu thông tin không có nhu cầu xử lý rõ | Viết mục đích riêng cho trường tùy chọn; đánh giá lại sự cần thiết |
| Chỉ bỏ trường ở frontend | Backend, SDK hoặc log vẫn thu dữ liệu | Kiểm tra API, event schema, pipeline và config |
| Coi bút danh là ẩn danh tuyệt đối | Bỏ qua khóa ánh xạ, khả năng tái liên kết | Đánh giá dữ liệu kết hợp và bối cảnh nhận dạng |
| Dùng đồng ý để hợp thức hóa mọi trường | Không tự chứng minh mục đích hoặc tính tương xứng | Tách đánh giá căn cứ và nhu cầu từng trường |
| Ghi toàn bộ request để debug | Log thành kho dữ liệu cá nhân khó kiểm soát | Ghi metadata kỹ thuật tối thiểu, che dữ liệu nhạy cảm |
| Thu đủ tuổi bằng toàn bộ giấy tờ bất kể dịch vụ | Quá mức so với nhu cầu trong nhiều bối cảnh | Xem xét xác minh theo ngưỡng/đủ điều kiện và yêu cầu bằng chứng thực |
| Dùng một schema cho mọi nhà cung cấp | Chia sẻ trường không cần cho một bên nhận cụ thể | Tạo field contract theo mục đích/bên nhận |
| Không tính dữ liệu suy luận | Có thể tạo hồ sơ chi tiết từ tập trường ban đầu ít | Đánh giá đầu ra mô hình và khả năng liên kết |
| Form đã gọn nên không cần retention | Dữ liệu cần thiết lúc thu bị giữ quá lâu | Liên kết quyết định trường với vòng đời và cơ chế xóa |

## 14. Bài tập tình huống

### Bài tập A — Đăng ký tài khoản học trực tuyến

Ứng dụng yêu cầu email, họ tên, ngày sinh đầy đủ, số điện thoại, trường đang học, lớp, ảnh chân dung và địa chỉ nhà. Mục đích công bố là tạo tài khoản, lưu tiến độ học và thông báo lịch học. Dự án dự kiến thêm tính năng học viên tham gia nhóm và phụ huynh theo dõi tiến độ.

**Yêu cầu:**

1. Tách mục đích tạo tài khoản, lưu tiến độ, thông báo, tham gia nhóm và quyền truy cập của phụ huynh.
2. Với từng trường, phân loại required/conditional/optional/not justified trong **mỗi mục đích**.
3. Đề xuất bản form ít dữ liệu hơn cho học viên bình thường và nhánh cần thông tin bổ sung khi có yêu cầu thực sự.
4. Nêu bốn vấn đề cần xác minh khi có học viên là trẻ em hoặc người được đại diện.
5. Viết ít nhất ba ca kiểm thử chứng minh app và SDK không thu quá phạm vi.

**Định hướng:** Tài khoản và tiến độ có thể dùng ID học viên nội bộ cùng thông tin liên hệ thực sự cần theo thiết kế. Ngày sinh đầy đủ, ảnh và địa chỉ nhà không mặc định cần cho lưu tiến độ. Quyền phụ huynh, đại diện, nhóm trẻ em, các điều kiện xử lý và minh bạch phải được đánh giá riêng; không mặc định một số trường cần cho mọi người học.

### Bài tập B — Ứng dụng thời tiết muốn đo vị trí

Ứng dụng cung cấp dự báo thời tiết theo nơi người dùng chọn. Product đề xuất thu vị trí GPS mỗi phút và giữ lịch sử ba năm để dự báo chính xác hơn. Một nhóm khác muốn dùng lịch sử cho quảng cáo theo vị trí.

**Yêu cầu:** Viết mục đích riêng cho dự báo và quảng cáo, so sánh địa danh chọn thủ công, vị trí gần đúng và vị trí chính xác liên tục; đề xuất mức chính xác, thời điểm thu và thời hạn theo từng mục đích; xác định rủi ro khi kết hợp dữ liệu vị trí với ID thiết bị.

**Định hướng:** Dự báo theo nơi có thể chỉ cần một khu vực được chọn hoặc truy vấn vị trí khi cần. Theo dõi liên tục và giữ lịch sử dài là những quyết định phải chứng minh thêm; quảng cáo là mục đích khác cần rà soát điều kiện riêng, không tự suy ra dữ liệu đã thu có thể tái sử dụng.

### Bài tập C — API thanh toán và logging

Một API đơn hàng nhận tên người mua, email, địa chỉ giao hàng, số điện thoại, dữ liệu thanh toán và ghi toàn bộ request/response vào log. Hệ thống cũng gửi đơn cho đơn vị vận chuyển và kho phân tích bán hàng.

**Yêu cầu:**

1. Xác định trường nào thực sự cần ở **từng bên nhận** và hoạt động.
2. Phân biệt dữ liệu cần gửi cho đơn vị vận chuyển với dữ liệu chỉ cần cho giao dịch hoặc giải quyết thanh toán.
3. Chỉ ra những trường tuyệt đối không nên xuất hiện trong log không được kiểm soát.
4. Đề xuất API/event schema tối thiểu và các ca kiểm thử payload.
5. Nêu câu hỏi về retention, quyền chủ thể và dữ liệu còn ở nhà cung cấp.

**Định hướng:** Không truyền nguyên đơn hàng hay thông tin thanh toán sang mọi dịch vụ chỉ vì cùng tham gia xử lý giao dịch. Chọn trường theo mục đích và bên nhận, hạn chế dữ liệu thanh toán nhạy cảm, dùng token hoặc tham chiếu khi phù hợp với kiến trúc đã xác minh, không log bí mật/credential và kiểm soát vòng đời dữ liệu trên các nhánh.

### Bài tập D — “Ứng viên dự phòng” trong tuyển dụng

Một biểu mẫu ứng tuyển đòi CV, ảnh chân dung, số định danh cá nhân, địa chỉ nhà và thông tin về người giới thiệu, rồi tự lưu hồ sơ để cân nhắc cho các đợt tuyển dụng tương lai.

**Yêu cầu:** Tách mục đích tuyển vị trí hiện tại và lưu hồ sơ cho cơ hội tương lai; nêu trường cần thiết theo quy trình thực; đề xuất dữ liệu chưa nên thu ở giai đoạn nộp đơn; nhận diện người giới thiệu là một chủ thể khác; đặt câu hỏi về thời hạn, thông báo và quyền.

**Định hướng:** Không mặc định ảnh và số định danh đầy đủ cần ngay ở vòng nộp hồ sơ. Nếu có bước xác minh sau, cân nhắc thu đúng thời điểm theo nhu cầu và luật áp dụng. Việc lưu để liên hệ cho đợt tuyển dụng tương lai có thể là mục đích cần đánh giá riêng.

## 15. Checklist để review pull request hoặc đặc tả tính năng

- [ ] Có mô tả **mục đích cụ thể** của từng hoạt động xử lý và chủ sở hữu.
- [ ] Đã rà soát từng trường bằng câu hỏi “không có thì chức năng nào không chạy?”.
- [ ] Có bằng chứng đã cân nhắc không thu, thu đúng lúc, giảm độ chi tiết hoặc tổng hợp.
- [ ] Trường required chỉ bắt buộc trong **luồng có mục đích tương ứng**.
- [ ] Các mục đích bổ sung và dữ liệu tùy chọn không bị gộp vào chức năng chính.
- [ ] Đã xác định nhóm chủ thể, kể cả người nhập hộ, người được nhắc tới và người không có tài khoản.
- [ ] Điều kiện pháp lý, minh bạch và quyền chủ thể được xác minh hoặc có điểm mở rõ người phụ trách.
- [ ] Frontend không hỏi trường thừa, backend giới hạn payload và schema không tự lưu trường ngoài hợp đồng.
- [ ] Analytics/SDK, telemetry và log không thu thêm dữ liệu ngoài mục đích đã đánh giá.
- [ ] Bên thứ ba chỉ nhận dữ liệu cần cho phạm vi được giao; đã kiểm tra request thực.
- [ ] Có chính sách retention, xóa và xử lý bản sao theo mục đích, kể cả môi trường phụ.
- [ ] QA có **kiểm thử âm tính** để phát hiện trường dư bị gửi/lưu/đọc trái thiết kế.
- [ ] Decision log và ma trận trường–mục đích có owner, bằng chứng, ngày review và trigger thay đổi.

### Tự đánh giá bài thực hành

Chấm các tiêu chí dưới đây theo thang **0 = chưa làm được, 1 = cần hướng dẫn, 2 = tự làm và giải thích được**:

| Năng lực | Minh chứng đạt mức 2 |
| --- | --- |
| Mục đích và sự cần thiết | Viết được mục đích cụ thể, biện luận vì sao từng trường thật sự cần |
| Phương án giảm dữ liệu | So sánh được bỏ trường, giảm chi tiết, thu đúng lúc, tổng hợp |
| Quyết định trường | Có ma trận required/conditional/optional/not justified theo từng mục đích |
| Thiết kế kỹ thuật | Mô tả được allowlist API, event contract, log và bên nhận giới hạn |
| Kiểm thử | Có bằng chứng phát hiện trường không được phép trong payload/SDK/hệ thống phụ |
| Vòng đời và quản trị | Nối được mục đích, trường, owner, điều kiện xử lý, retention và trigger review |

Mục tiêu tự học có thể là **10/12 điểm** và có ít nhất một kiểm thử âm tính chạy được trên dữ liệu mô phỏng. Đây không phải chứng chỉ hoặc kết luận tuân thủ theo pháp luật.

## 16. Câu hỏi tự kiểm tra cuối bài

1. Vì sao một trường “hữu ích để phân tích sau này” chưa đủ lý do thu trong form hôm nay?
2. Phân biệt trường required cho mục đích với trường optional cho mục đích riêng như thế nào?
3. Nếu chỉ cần biết người dùng đủ tuổi, có nhất thiết lưu ngày sinh đầy đủ không?
4. Tại sao bỏ trường trên giao diện nhưng backend và SDK vẫn thu trường đó là chưa tối thiểu hóa?
5. Một mã thiết bị đã thay email có tự động trở thành dữ liệu ẩn danh không?
6. Những kỹ thuật nào giảm mức chi tiết mà không xóa hoàn toàn khả năng thực hiện chức năng?
7. Lý do “để bảo mật” có cho phép thu không giới hạn vị trí, lịch sử hoặc payload không?
8. Làm sao xác minh nhà cung cấp email chỉ nhận dữ liệu cần để gửi vé?
9. Khi muốn dùng dữ liệu cũ cho mô hình dự đoán mới, phải kiểm tra điều gì trước khi sao chép dữ liệu?
10. Vì sao tối thiểu hóa dữ liệu và giới hạn lưu giữ là hai yêu cầu liên quan nhưng khác nhau?

**Định hướng trả lời:** Phải bắt đầu từ mục đích rõ ràng, chứng minh tính cần thiết, thử giải pháp ít dữ liệu hơn và phân loại trường theo luồng. Không dùng đồng ý hoặc mã hóa như lý do thay thế cho tính cần thiết. Kiểm soát cả frontend, API, SDK, log, bên nhận và dữ liệu dẫn xuất; rà soát mục đích mới và quyền liên quan; kiểm chứng thời hạn, cách xóa riêng cho dữ liệu được phép lưu.

## 17. Ghi nhớ và áp dụng

**Chọn trường dữ liệu thực sự cần thiết là một quyết định thiết kế có bằng chứng.** Trước khi tạo input trên form hoặc cột mới trong database, hãy xác định mục đích, thử bỏ trường, xem phương án giảm chi tiết/thu đúng lúc, đánh giá người bị ảnh hưởng và giới hạn luồng sử dụng. Khi một trường được giữ lại, nó vẫn cần điều kiện xử lý phù hợp, thông báo, phân quyền, chia sẻ có giới hạn, thời hạn lưu và khả năng đáp ứng quyền của chủ thể.

Trong tính năng kế tiếp, hãy chọn **mười trường được đề xuất** và điền ma trận gồm **mục đích → tính cần thiết → phương án ít dữ liệu → quyết định → bằng chứng kiểm thử**. Kiểm tra từ giao diện đến backend, analytics, log và nhà cung cấp. Nếu một trường không có lý do đủ rõ, hãy chuyển nó về trạng thái cần làm rõ trước khi đưa vào thu thập. Đó là cách biến *data minimization* và *Privacy by Design* thành thói quen phát triển sản phẩm có thể quan sát, kiểm thử và duy trì.
