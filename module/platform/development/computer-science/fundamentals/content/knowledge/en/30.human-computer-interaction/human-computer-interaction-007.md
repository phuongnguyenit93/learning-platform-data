# Nguyên mẫu, đánh giá khả dụng và quan sát người dùng thực hiện nhiệm vụ

Khi thiết kế một ứng dụng, lập trình viên có thể tạo giao diện hoạt động đúng theo đặc tả nhưng người dùng vẫn không hoàn thành được việc cần làm. Nút “Xác nhận” có thể không rõ tác dụng; bộ lọc có thể ẩn ở nơi khó tìm; hệ thống có thể lưu dữ liệu thành công nhưng không cho người dùng biết. Những vấn đề đó xuất hiện ở điểm giao nhau giữa cách con người suy nghĩ, thao tác và cách chương trình phản hồi.

**Nguyên mẫu (prototype)** cho phép thử ý tưởng khi chi phí sửa đổi còn thấp. **Đánh giá khả dụng (usability evaluation)** giúp xác định người dùng có hoàn thành mục tiêu một cách hiệu quả, ít tốn công sức và với trải nghiệm phù hợp hay không. **Quan sát thực hiện nhiệm vụ** cung cấp bằng chứng về các bước họ thực sự làm, những chỗ gặp trở ngại và nguyên nhân có thể dẫn đến trở ngại.

Bài này thuộc chương **Tương tác người và máy** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Các kiến thức liên hệ trực tiếp với nền tảng khoa học máy tính: biểu diễn trạng thái giao diện, thiết kế luồng tương tác, xử lý đầu vào, phản hồi bất đồng bộ, quản lý dữ liệu, kiểm thử và cải tiến hệ thống dựa trên bằng chứng.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt nguyên mẫu với sản phẩm hoàn chỉnh và lựa chọn độ chi tiết phù hợp với câu hỏi cần kiểm chứng.
- Chuyển một mục tiêu của người dùng thành luồng thao tác, kịch bản nhiệm vụ và tiêu chí quan sát.
- Lập kế hoạch một buổi đánh giá khả dụng có người tham gia, hạn chế câu hỏi dẫn dắt và bảo vệ thông tin của họ.
- Ghi nhận kết quả nhiệm vụ, thời gian, lỗi thao tác, hành vi, lời nói và bối cảnh quan sát một cách nhất quán.
- Phân biệt phát hiện quan sát được với suy đoán về nguyên nhân; tổng hợp phát hiện thành đề xuất cải tiến.
- Giải thích vì sao đánh giá khả dụng bổ sung cho kiểm thử chức năng, kiểm thử khả năng truy cập và các phương pháp đánh giá khác.

## 2. Khả dụng là gì và tại sao cần quan sát?

Một giao diện **khả dụng** khi người dùng phù hợp có thể đạt được mục tiêu xác định trong bối cảnh sử dụng cụ thể. Ba chiều thường được xét là:

| Chiều đánh giá | Câu hỏi trọng tâm | Ví dụ |
| --- | --- | --- |
| **Hiệu quả (effectiveness)** | Người dùng có đạt đúng mục tiêu không? | Có đăng ký đúng lớp, đúng lịch học không? |
| **Hiệu suất (efficiency)** | Người dùng tiêu tốn bao nhiêu thời gian, bước thao tác hoặc công sức? | Có phải mở lại trang ba lần để tìm bộ lọc? |
| **Sự hài lòng (satisfaction)** | Trải nghiệm có được người dùng cảm nhận là dễ hiểu, tin cậy và phù hợp không? | Người dùng có lo lắng vì không biết đăng ký đã lưu chưa? |

Khả dụng không phải một thuộc tính bất biến của màn hình. Một trang có thể dễ dùng với người đã quen hệ thống nhưng khó dùng với người mới, hoặc hoạt động tốt trên máy tính có bàn phím nhưng gây trở ngại trên điện thoại và với trình đọc màn hình. Vì vậy, **người dùng, nhiệm vụ và bối cảnh** luôn cần được xác định cùng nhau.

### 2.1. “Chạy đúng” và “dùng được” là hai câu hỏi khác nhau

Giả sử chức năng đăng ký lớp học có quy tắc: nhấn nút “Đăng ký” sẽ ghi học viên vào cơ sở dữ liệu nếu còn chỗ. Kiểm thử chức năng xác nhận quy tắc được thực hiện đúng. Đánh giá khả dụng có thể phát hiện:

- Học viên không tìm thấy nút “Đăng ký” vì nút nằm dưới phần mô tả quá dài.
- Học viên nhầm “Lưu lựa chọn” với “Đăng ký chính thức”.
- Nút vẫn hiển thị như có thể nhấn khi hệ thống đang xử lý, dẫn đến nhấn nhiều lần.
- Đăng ký thành công nhưng không có thông báo, khiến học viên nghĩ thao tác thất bại.
- Người dùng chỉ dùng bàn phím không đưa tiêu điểm đến bộ lọc hoặc thông báo lỗi.

Các lỗi trên có thể tồn tại ngay cả khi mọi unit test về xử lý đăng ký đều vượt qua. Ngược lại, kiểm tra người dùng không thay thế được kiểm thử logic, dữ liệu hoặc bảo mật.

### 2.2. Quan sát hành vi có ích hơn chỉ hỏi ý kiến ở đâu?

Khi được hỏi “Bạn có thấy giao diện dễ dùng không?”, một người có thể trả lời “có” dù vừa mất nhiều thời gian hoặc cần trợ giúp. Họ có thể muốn lịch sự, quên chi tiết thao tác hoặc chưa nhận ra kết quả sai. Quan sát thực hiện nhiệm vụ cho biết:

- Người dùng **bắt đầu từ đâu**, chọn chức năng nào và có đi vòng lại không.
- Họ **chú ý hay bỏ qua** thông tin, thuật ngữ, lỗi và trạng thái phản hồi nào.
- Lúc nào họ **ngập ngừng**, thử lại hoặc yêu cầu giải thích.
- Kết quả cuối cùng có **khớp yêu cầu** hay chỉ giống như đã thành công.

Lời kể, biểu cảm và hành vi đều hữu ích, nhưng cần ghi rõ chúng là bằng chứng nào. Ví dụ “người tham gia dừng 12 giây trước nút Tiếp tục” là quan sát; “họ sợ nút này” là giả thuyết cần được kiểm chứng thêm.

## 3. Nguyên mẫu: thử ý tưởng trước khi hoàn thiện hệ thống

**Prototype** là một biểu diễn có chủ đích của thiết kế để khám phá, trao đổi hoặc kiểm chứng một số đặc điểm của sản phẩm. Nó có thể là bản phác trên giấy, sơ đồ khung, các màn hình có thể nhấn nối với nhau hoặc một chương trình thử nghiệm có dữ liệu giả lập.

Mục tiêu không phải tạo vẻ ngoài đẹp ngay từ đầu, mà là trả lời một câu hỏi thiết kế cụ thể bằng chi phí hợp lý.

### 3.1. Các mức độ nguyên mẫu

| Dạng nguyên mẫu | Có thể kiểm tra tốt | Giới hạn cần nhớ |
| --- | --- | --- |
| Phác thảo trên giấy | Cấu trúc màn hình, vị trí thông tin, thứ tự thao tác | Không tái hiện chính xác tốc độ, trạng thái động hoặc thao tác thiết bị |
| Wireframe độ chi tiết thấp | Bố cục, điều hướng, phân cấp nội dung | Hình thức và nội dung chưa hoàn thiện có thể ảnh hưởng nhận thức |
| Nguyên mẫu có thể nhấn | Luồng qua nhiều màn hình, nhãn nút, đường đi chính | Liên kết giả lập có thể che khuất hành vi khi gặp dữ liệu lỗi |
| Nguyên mẫu tương tác độ chi tiết cao | Phản hồi tức thời, trạng thái, vi tương tác, bố cục gần thực tế | Tốn công hơn, dễ khiến nhóm ngại sửa ý tưởng |
| Bản xây dựng thử với dữ liệu an toàn | Hành vi thực tế của biểu mẫu, bộ lọc, trạng thái chờ và một phần xử lý | Chưa chắc có hiệu năng, dữ liệu, bảo mật và hạ tầng như sản phẩm thật |

Độ chi tiết không tự động quyết định nguyên mẫu tốt hay kém. Một tờ giấy có thể đủ để kiểm tra liệu người dùng hiểu các mục trong menu; nguyên mẫu có thể nhấn sẽ phù hợp hơn nếu cần kiểm tra họ có đi được từ danh sách lớp đến màn xác nhận không.

### 3.2. Độ trung thực theo nhiều chiều

“Độ trung thực” (fidelity) có thể khác nhau theo từng khía cạnh:

- **Hình ảnh:** màu sắc, khoảng cách, kiểu chữ, biểu tượng có giống sản phẩm dự kiến không?
- **Nội dung:** nhãn, câu hướng dẫn và thông báo có dùng đúng ngôn ngữ của người dùng không?
- **Tương tác:** thao tác nhấn, nhập, cuộn, quay lại và xác nhận có phản hồi giống thực tế không?
- **Dữ liệu và logic:** bộ lọc có tính toán kết quả đúng không, có trạng thái hết chỗ hoặc lỗi mạng không?
- **Bối cảnh:** thử nghiệm có dùng kích thước màn hình, thiết bị, điều kiện và kỹ năng tương tự môi trường thật không?

Một nguyên mẫu có thể trông đẹp nhưng chỉ mô phỏng “đường đi thành công”; khi kiểm tra khả dụng, cần chủ động xác định những trạng thái chưa được dựng để tránh suy diễn rằng sản phẩm đã hỗ trợ chúng.

### 3.3. Nguyên mẫu để bỏ đi và nguyên mẫu tiến hóa

**Nguyên mẫu thăm dò/để bỏ đi** (throwaway prototype) dùng để tìm hiểu vấn đề hoặc so sánh phương án rồi được thay thế. **Nguyên mẫu tiến hóa** (evolutionary prototype) được cải tiến dần và có thể trở thành một phần của hệ thống thực.

Đừng mặc định rằng bản thử nhanh có thể triển khai trực tiếp. Mã nguyên mẫu thường bỏ qua khả năng xử lý lỗi, kiểm thử, phân quyền, khả năng truy cập và quản lý trạng thái dữ liệu. Nếu định phát triển nguyên mẫu thành sản phẩm, các phần đó phải được đánh giá và hoàn thiện.

## 4. Từ nhu cầu người dùng đến nguyên mẫu có thể kiểm chứng

Hãy xét ứng dụng đăng ký lớp học trực tuyến. Người dùng muốn **tìm lớp còn chỗ vào buổi tối và đăng ký đúng lịch**.

### 4.1. Xác định đối tượng, mục tiêu và bối cảnh

Trước khi vẽ màn hình, cần mô tả:

- **Người dùng:** học viên mới, có thể chưa biết mã lớp hoặc tên học phần chính xác.
- **Mục tiêu:** đăng ký một lớp phù hợp về thời gian, còn chỗ và nhận xác nhận.
- **Bối cảnh:** tra cứu bằng điện thoại trong thời gian nghỉ; có thể gặp kết nối mạng chậm.
- **Ràng buộc:** một học viên không được đăng ký trùng, lớp hết chỗ không thể nhận đăng ký mới.
- **Điều chưa biết:** học viên tìm bằng tên môn hay bộ lọc thời gian? Họ có hiểu khác biệt giữa “Chọn lớp” và “Đăng ký” không?

Các giả định về người dùng cần đến từ thông tin nghiên cứu hoặc được công khai là giả định ban đầu, không tự trình bày như sự thật đã được xác nhận. Bài học dùng tình huống giả định để minh họa.

### 4.2. Thiết kế luồng và trạng thái

Một luồng chính có thể là:

```mermaid
flowchart TD
    A[Trang danh sách lớp] --> B[Nhập từ khóa hoặc chọn bộ lọc]
    B --> C[Danh sách lớp phù hợp]
    C --> D[Chi tiết lớp]
    D --> E{Lớp còn chỗ?}
    E -->|Không| F[Thông báo hết chỗ và lựa chọn khác]
    E -->|Có| G[Xác nhận đăng ký]
    G --> H{Máy chủ phản hồi?}
    H -->|Thành công| I[Hiển thị mã đăng ký và lịch học]
    H -->|Lỗi| J[Thông báo lỗi và cách thử lại]
```

Sơ đồ làm rõ các điểm cần dựng trong nguyên mẫu: bộ lọc, thông tin chỗ còn trống, màn xác nhận, tiến trình đang chờ, phản hồi thành công và lỗi. Nếu chỉ vẽ ba màn hình đẹp mà thiếu nhánh “hết chỗ” hoặc “lỗi”, nhóm sẽ không kiểm tra được cách người dùng xử lý những tình huống này.

Một wireframe văn bản đơn giản:

```text
+--------------------------------------------------+
| ĐĂNG KÝ LỚP HỌC                                  |
| [Tìm tên môn học.............................]   |
| [Buổi học: Tối  v] [Còn chỗ: Có  v] [Lọc]        |
|--------------------------------------------------|
| Nhập môn lập trình - Thứ 3, 19:00 - Còn 12 chỗ  |
| [Xem chi tiết]                                   |
|--------------------------------------------------|
| Cấu trúc dữ liệu - Thứ 5, 19:00 - Hết chỗ        |
| [Xem chi tiết]                                   |
+--------------------------------------------------+
```

Wireframe này giúp nhóm thảo luận vị trí của bộ lọc và nhãn trạng thái. Nó chưa chứng minh rằng các nhãn đã dễ hiểu hoặc kích thước mục tiêu nhấn đáp ứng khả năng truy cập.

### 4.3. Chọn đúng điều cần kiểm chứng

Trước khi đánh giá, hãy viết câu hỏi kiểm chứng có thể quan sát:

| Giả thuyết cần kiểm tra | Dấu hiệu cần quan sát |
| --- | --- |
| Học viên tìm được lớp buổi tối mà không cần hướng dẫn | Người dùng tự chọn bộ lọc, tìm được lớp đúng lịch |
| Trạng thái “Hết chỗ” đủ rõ | Người dùng không cố đăng ký lớp đã đầy và biết chuyển lựa chọn |
| Bước xác nhận giúp tránh đăng ký nhầm | Người dùng kiểm tra tên lớp, ngày giờ trước khi xác nhận |
| Phản hồi sau thao tác rõ ràng | Người dùng nhận biết đăng ký đã thành công hoặc thất bại |

Giả thuyết cần được tách khỏi cách tổ chức buổi thử: không nên tiết lộ sẵn vị trí nút cần tìm hoặc hành vi mà người thiết kế muốn thấy.

## 5. Đánh giá khả dụng: kiểm tra ai, làm việc gì và trong điều kiện nào?

Một **buổi kiểm tra khả dụng dựa trên nhiệm vụ** (task-based usability test) cho người tham gia thực hiện việc có ý nghĩa với họ trên nguyên mẫu hoặc hệ thống, trong khi người nghiên cứu quan sát. Hoạt động có thể được điều phối trực tiếp (moderated) hoặc từ xa/tự thực hiện (unmoderated).

### 5.1. Xác định câu hỏi nghiên cứu

Câu hỏi tốt tập trung vào rủi ro sử dụng, ví dụ:

- Học viên mới có tìm và đăng ký được lớp phù hợp mà không cần gợi ý không?
- Họ có phân biệt được bộ lọc thời gian với bộ lọc còn chỗ không?
- Họ có hiểu trạng thái khi gửi yêu cầu đăng ký không?
- Điểm nào khiến họ phải dừng, đổi hướng hoặc thử lại?

Không nên đặt mục tiêu chung chung như “chứng minh giao diện tốt”. Một phép thử có giá trị ngay cả khi phát hiện nhiều vấn đề, vì những phát hiện đó giúp giảm rủi ro cho sản phẩm.

### 5.2. Chọn người tham gia phù hợp

Tuyển người đại diện cho **đặc điểm và mục tiêu sử dụng** đã xác định; cân nhắc người mới, người dùng thường xuyên, thiết bị, mức quen công nghệ và nhu cầu hỗ trợ tiếp cận. Nếu sản phẩm phục vụ nhiều nhóm có hành vi khác nhau, nên có kế hoạch quan sát từng nhóm quan trọng.

Không có một số lượng người tham gia cố định bảo đảm tìm ra mọi vấn đề. Một vòng nhỏ có thể hữu ích để phát hiện sớm các vấn đề lớn và lặp lại nhanh, nhưng không nên suy diễn thống kê về toàn bộ người dùng từ vài người thuận tiện được mời. Khi mục tiêu là ước lượng tỷ lệ thành công đáng tin cậy hoặc so sánh hai thiết kế bằng thống kê, cần thiết kế mẫu và cỡ mẫu riêng.

### 5.3. Viết nhiệm vụ theo mục tiêu, tránh chỉ đường

Ví dụ nhiệm vụ **dẫn dắt**:

> “Hãy bấm vào bộ lọc Buổi học, chọn Tối, nhấn Lọc, mở lớp Nhập môn lập trình và nhấn Đăng ký.”

Câu này vô tình kiểm tra khả năng làm theo hướng dẫn thay vì khả năng khám phá giao diện. Một nhiệm vụ **trung lập** phù hợp hơn:

> “Bạn muốn học một lớp nhập môn lập trình vào buổi tối trong tuần tới. Hãy tìm một lớp còn chỗ, hoàn tất đăng ký và cho biết lịch học cuối cùng.”

Người tham gia nên biết **mục tiêu và bối cảnh**, nhưng không được chỉ sẵn trình tự nút cần nhấn, trừ khi nghiên cứu thực sự muốn kiểm tra việc làm theo chỉ dẫn.

### 5.4. Định nghĩa hoàn thành và thất bại trước buổi thử

Đối với nhiệm vụ trên, nhóm có thể quy định:

- **Hoàn thành độc lập:** chọn đúng lớp còn chỗ, có lịch buổi tối và nhận xác nhận đăng ký, không được người điều phối chỉ cách làm.
- **Hoàn thành có hỗ trợ:** đạt mục tiêu sau khi người điều phối đưa gợi ý mang tính thao tác; phải ghi nhận loại hỗ trợ.
- **Không hoàn thành:** đăng ký nhầm lớp, bỏ dở, hoặc không đạt mục tiêu trong thời hạn đã xác định trước.
- **Kết quả chưa thể đánh giá:** nguyên mẫu thiếu tính năng bắt buộc hoặc gặp sự cố kỹ thuật khiến nhiệm vụ không thể thực hiện; phân loại riêng.

Không nên gộp “đã nhấn nút Đăng ký” với “đăng ký thành công”. Điều kiện đạt phải dựa trên kết quả nhiệm vụ; cách phân loại hỗ trợ phải thống nhất giữa các người tham gia.

## 6. Chuẩn bị buổi quan sát có trách nhiệm

### 6.1. Kế hoạch tối thiểu

| Thành phần | Cần chuẩn bị |
| --- | --- |
| Mục tiêu nghiên cứu | Những quyết định thiết kế cần được hỗ trợ bằng kết quả quan sát |
| Người tham gia | Tiêu chí tuyển chọn và bối cảnh sử dụng |
| Nhiệm vụ | Tình huống ngắn, tự nhiên, không chỉ trước đường đi |
| Nguyên mẫu | Luồng chính và các trạng thái lỗi cần thử |
| Thiết bị, dữ liệu | Màn hình, trình duyệt, môi trường an toàn, tài khoản thử |
| Tiêu chí | Hoàn thành, hỗ trợ, thời gian, lỗi và dấu hiệu lúng túng |
| Người điều phối/quan sát | Vai trò, câu hỏi trung lập và định dạng ghi chép |
| Quyền riêng tư | Cách xin đồng ý, phương thức ghi âm/hình, lưu và xóa dữ liệu |

**Chạy thử (pilot)** với một người phù hợp trước khi nghiên cứu chính thức: kiểm tra câu chữ nhiệm vụ, đường dẫn, dữ liệu giả, đồng hồ đo, công cụ ghi chép và thời lượng. Phiên pilot có thể phát hiện lỗi trong chính phương pháp thử mà không phản ánh lỗi giao diện.

### 6.2. Đạo đức và sự tự nguyện

Giải thích mục đích buổi đánh giá, loại dữ liệu sẽ ghi, ai có thể xem kết quả, cách bảo quản và thời điểm xóa. **Xin đồng ý riêng trước khi ghi âm, ghi hình hoặc quay màn hình.** Cho phép từ chối ghi hình hoặc dừng tham gia theo quy trình đã thông báo; không ép người tham gia tiết lộ dữ liệu cá nhân hay thông tin đăng nhập thật.

Sử dụng dữ liệu và tài khoản thử; nếu phải dùng dữ liệu có tính nhận dạng, chỉ thu tối thiểu theo nhu cầu nghiên cứu và quy định áp dụng. Khi báo cáo, ưu tiên mã người tham gia như `P01` thay cho tên thật. Không ghi lại mật khẩu hoặc thông tin thanh toán.

Người nghiên cứu cũng cần tránh làm người tham gia cảm thấy bị kiểm tra năng lực cá nhân. Thông điệp nên là: **“Chúng tôi đang đánh giá thiết kế; mọi khó khăn bạn gặp đều giúp cải thiện sản phẩm.”**

### 6.3. Phân công vai trò

Trong buổi điều phối trực tiếp:

- **Người điều phối** đọc nhiệm vụ, giữ thái độ trung lập, hỏi làm rõ khi cần và bảo vệ quyền lợi người tham gia.
- **Người quan sát/ghi chép** theo dõi thời điểm, chuỗi hành động, phát ngôn và các sự kiện quan trọng; tránh tự ý can thiệp.
- **Người phụ trách kỹ thuật** nếu có, xử lý trục trặc của nguyên mẫu nhưng không chỉ cách sử dụng giao diện.

Một người có thể kiêm nhiều vai trò khi nguồn lực hạn chế, nhưng sẽ khó vừa trò chuyện vừa ghi chép chính xác mọi thao tác.

## 7. Điều phối và quan sát người dùng thực hiện nhiệm vụ

### 7.1. Trình tự một buổi thử có điều phối

1. **Giới thiệu ngắn:** mô tả mục đích, quyền tham gia, phương thức ghi nhận; nhấn mạnh giao diện là đối tượng được đánh giá.
2. **Làm quen:** hỏi vài câu về bối cảnh và cách người tham gia thường đăng ký lớp; tránh khởi đầu bằng câu hỏi khiến họ đoán kết quả mong đợi.
3. **Giao nhiệm vụ:** đưa tình huống và mục tiêu; xác nhận họ hiểu yêu cầu mà chưa tiết lộ cách làm.
4. **Quan sát:** để họ tự thực hiện, ghi mốc thời gian, hành động và các dấu hiệu gặp khó khăn.
5. **Hỏi làm rõ có chừng mực:** dùng câu hỏi mở sau một bước hoặc ở thời điểm thích hợp, không phá hỏng khả năng hoàn thành độc lập.
6. **Kết thúc nhiệm vụ:** ghi kết quả theo tiêu chí đã định; hỏi ngắn về cảm nhận và điểm gây khó hiểu.
7. **Tổng kết:** cảm ơn, giải thích các thông tin cần thiết và thực hiện cam kết xử lý dữ liệu.

### 7.2. Kỹ thuật nghĩ thành lời (think-aloud)

Có thể đề nghị người tham gia diễn đạt điều họ đang cố làm, mong đợi điều gì và thấy gì, chẳng hạn: “Tôi nghĩ phần này sẽ hiển thị lịch học.” Cách này hỗ trợ hiểu suy nghĩ ở thời điểm thao tác, nhưng cũng có thể làm chậm hoặc thay đổi cách họ thực hiện nhiệm vụ.

Nếu một người im lặng, lời nhắc trung lập có thể là “Bạn đang nghĩ gì lúc này?”. Tránh những lời như “Bạn có thấy bộ lọc ở góc phải không?” vì đã tiết lộ vị trí giải pháp. Không ép nói liên tục khi việc nói làm gián đoạn tác vụ đòi hỏi tập trung; khi cần đo thời gian tự nhiên, có thể quan sát im lặng rồi phỏng vấn lại sau.

### 7.3. Những gì cần ghi nhận

Một biểu mẫu ghi chép hữu ích phân biệt **sự kiện** với **diễn giải**:

| Thời điểm | Quan sát trực tiếp | Trích lời người tham gia | Diễn giải tạm thời |
| --- | --- | --- | --- |
| 00:18 | P01 mở menu “Danh mục” rồi đóng | “Không rõ buổi tối nằm ở đâu” | Bộ lọc thời gian có thể khó phát hiện |
| 00:42 | P01 cuộn qua hai lớp đã hết chỗ | “Tưởng lớp nào cũng đăng ký được” | Trạng thái chỗ trống có thể chưa đủ nổi bật |
| 01:11 | P01 nhấn “Xác nhận” hai lần | “Không biết đã gửi chưa” | Thiếu phản hồi khi chờ máy chủ |
| 01:25 | P01 thấy thông báo thành công và đọc lại lịch | “À, xong rồi” | Thông báo cuối giúp nhận biết kết quả |

Đây là **dữ liệu minh họa**, không phải kết quả nghiên cứu người dùng thật. Thời điểm nên được tính tương đối từ lúc bắt đầu nhiệm vụ và dùng cùng quy tắc giữa các phiên.

### 7.4. Xử lý khi người tham gia bị kẹt

Điều phối viên không nên lập tức giải cứu khi người tham gia gặp khó, vì chính điểm kẹt là thông tin quan trọng. Tuy vậy, cần có giới hạn hợp lý để tránh gây căng thẳng hoặc lãng phí thời gian.

Quy trình gợi ý: để người dùng tự khám phá trong khoảng thời gian đã quy định; nếu họ đề nghị giúp đỡ, ghi rõ thời điểm và câu hỏi; hỏi trung lập như “Bạn mong hệ thống làm gì ở đây?”; khi buộc phải hướng dẫn, ghi nhận rằng nhiệm vụ đã cần hỗ trợ. Dừng hoặc chuyển tiếp nếu người tham gia muốn dừng, quá căng thẳng hoặc có sự cố nghiên cứu.

**Không biến sự im lặng thành bằng chứng chắc chắn rằng người dùng bối rối.** Im lặng, đọc nội dung, phân tâm hay suy tính đều có thể gây chậm. Kết hợp thao tác, ngữ cảnh và câu hỏi làm rõ trước khi kết luận.

## 8. Đo lường khả dụng từ dữ liệu quan sát

Đo lường có ý nghĩa khi định nghĩa rõ đơn vị, điều kiện và cách tính trước buổi thử. Các chỉ số phổ biến:

| Chỉ số | Cách xác định | Cần lưu ý |
| --- | --- | --- |
| Tỷ lệ hoàn thành độc lập | Số người hoàn thành không cần trợ giúp / số người được đánh giá hợp lệ | Phải định nghĩa thành công; tách lỗi nguyên mẫu làm nhiệm vụ không thể thử |
| Thời gian hoàn thành | Từ mốc bắt đầu tới khi đạt tiêu chí kết thúc | Ghi riêng trường hợp thất bại và bị giới hạn thời gian |
| Số lỗi thao tác | Số sự kiện đã định nghĩa trước: chọn nhầm lớp, đăng ký trùng, nhập sai không được xử lý... | Không phải mọi lần bấm lại hoặc quay lui đều là lỗi |
| Số lần cần hỗ trợ | Số gợi ý tác động đến đường giải quyết | Chuẩn hóa cách ghi “hỗ trợ” giữa các điều phối viên |
| Mức độ dễ thực hiện tự báo cáo | Ví dụ thang 1–7 cho một câu hỏi cụ thể sau nhiệm vụ | Trình bày câu hỏi, đầu mút thang đo và cách tổng hợp rõ ràng |
| Phát hiện định tính | Điểm kẹt, đường đi vòng, cách hiểu sai nhãn, nhận xét | Cần bằng chứng và bối cảnh, không gộp tùy tiện thành số liệu |

Công thức tỷ lệ hoàn thành độc lập:

\[
\text{Tỷ lệ hoàn thành độc lập}
= \frac{\text{Số người hoàn thành độc lập}}{\text{Số người được đánh giá hợp lệ}}\times 100\%.
\]

### 8.1. Ví dụ tính toán với dữ liệu giả định

Sáu người thử cùng một nhiệm vụ trong điều kiện tương tự, giới hạn tối đa 180 giây:

| Mã | Kết quả | Thời gian quan sát (giây) | Ghi chú |
| --- | --- | ---: | --- |
| P01 | Hoàn thành độc lập | 64 | Tìm trực tiếp bằng từ khóa |
| P02 | Hoàn thành độc lập | 78 | Dùng bộ lọc thời gian |
| P03 | Hoàn thành độc lập | 90 | Quay lại chi tiết lớp một lần |
| P04 | Hoàn thành độc lập | 110 | Đọc kỹ bước xác nhận |
| P05 | Hoàn thành có hỗ trợ | 145 | Được chỉ vị trí bộ lọc |
| P06 | Không hoàn thành | 180 (giới hạn) | Chọn lớp hết chỗ, không tìm được lớp khác |

Từ bộ dữ liệu minh họa:

- Tỷ lệ hoàn thành **độc lập** = `4 / 6 × 100% ≈ 66,7%`.
- Tỷ lệ hoàn thành **có tính cả hỗ trợ** = `5 / 6 × 100% ≈ 83,3%`, nhưng không được trình bày như tỷ lệ tự làm được.
- Trung vị thời gian **của bốn người hoàn thành độc lập** = `(78 + 90) / 2 = 84 giây`.
- Thời gian 180 giây của P06 là thời gian chạm giới hạn, **không phải thời gian hoàn thành**.

Các con số trên chỉ mô tả sáu phiên thử giả định; chúng không chứng minh rằng 66,7% người dùng thực tế của sản phẩm có thể hoàn thành nhiệm vụ. Với mẫu nhỏ, thay đổi một người đã khiến tỷ lệ biến động lớn. Cũng cần tránh so sánh trung bình thời gian của nhóm hoàn thành với nhóm thất bại như thể đó là cùng một loại đại lượng.

### 8.2. Không chỉ dựa vào số liệu

Hai người đều hoàn thành nhiệm vụ trong 80 giây có thể có trải nghiệm rất khác nhau: một người hành động tự tin; người kia thử nhiều đường, may mắn tới đúng màn hình và không chắc kết quả. Vì thế, **số đo hành vi và ghi nhận định tính bổ sung cho nhau**.

Với khảo sát chuẩn hóa như System Usability Scale (SUS), chỉ dùng nguyên bộ câu hỏi và cách chấm phù hợp nếu nhóm thực sự áp dụng công cụ đó. Không tự coi một câu hỏi mức độ hài lòng là điểm SUS, và không suy diễn độ chính xác thống kê khi cỡ mẫu chưa phù hợp.

## 9. Từ ghi chép đến phát hiện và quyết định thiết kế

### 9.1. Tách bốn lớp suy luận

Nên ghi rõ từng lớp:

1. **Bằng chứng:** “P01, P03, P05 mở menu ‘Danh mục’ trước khi tìm bộ lọc thời gian.”
2. **Mẫu hành vi:** “Nhiều người trong nhóm quan sát ban đầu đi tới menu khác trước bộ lọc.”
3. **Giả thuyết nguyên nhân:** “Vị trí hoặc nhãn của bộ lọc thời gian chưa đủ rõ.”
4. **Đề xuất:** “Đưa bộ lọc gần ô tìm kiếm, đổi nhãn thành ‘Khung giờ học’, rồi kiểm tra lại.”

Ba người cùng gặp vấn đề là dấu hiệu đáng chú ý trong vòng thử đó, nhưng không đủ để kết luận chính xác tần suất trong toàn bộ quần thể. Quan trọng là có bằng chứng cụ thể, mức ảnh hưởng tới nhiệm vụ và phương án kiểm chứng sau sửa.

### 9.2. Ưu tiên vấn đề theo tác động

Không nhất thiết sửa trước thứ được nhắc nhiều nhất. Có thể xét kết hợp:

- **Mức ảnh hưởng:** lỗi có làm người dùng không thể hoàn thành, tạo dữ liệu sai hoặc phát sinh hậu quả nghiêm trọng không?
- **Tần suất trong các phiên đã quan sát:** có bao nhiêu người hoặc bao nhiêu lần gặp, với điều kiện thử nào?
- **Khả năng phục hồi:** người dùng có tự khắc phục được không, hay phải gọi hỗ trợ?
- **Mức độ tin cậy của bằng chứng:** quan sát trực tiếp, phát biểu của người dùng hay chỉ là giả thuyết?
- **Chi phí và rủi ro của thay đổi:** cải tiến có ảnh hưởng logic, nội dung hoặc khả năng truy cập ở nơi khác không?

Ví dụ một lỗi khiến người dùng đăng ký nhầm lớp có thể được ưu tiên cao hơn việc nút có màu chưa thống nhất, ngay cả khi vấn đề màu xuất hiện thường xuyên hơn.

Bảng tổng hợp giả định:

| Phát hiện | Bằng chứng | Đề xuất kiểm chứng | Mức ưu tiên dự kiến |
| --- | --- | --- | --- |
| Người dùng khó tìm bộ lọc giờ học | Đi vòng qua menu khác; yêu cầu trợ giúp | Đổi vị trí và nhãn bộ lọc, thử lại nhiệm vụ | Cao |
| Đăng ký có thể bị nhấn lặp khi đang xử lý | Nhấn xác nhận hai lần vì thiếu phản hồi | Hiển thị tiến trình, vô hiệu hóa nhấn lặp, kiểm tra xử lý idempotent phía máy chủ | Cao |
| Thông báo cuối chưa giúp kiểm tra lịch | Người dùng phải quay lại chi tiết | Hiển thị tên lớp, giờ học, trạng thái trong xác nhận | Trung bình/cao |
| Khoảng cách giữa hai thẻ lớp chưa đều | Quan sát bố cục không nhất quán | Chỉnh hệ thống khoảng cách, kiểm tra lại trên thiết bị | Thấp nếu không cản trở thao tác |

Ưu tiên này là ví dụ phương pháp, cần thay bằng đánh giá của nhóm dựa trên dữ liệu thật.

### 9.3. Báo cáo dễ hành động

Một phát hiện có thể viết theo cấu trúc:

```text
Mã: U-03
Nhiệm vụ: Tìm và đăng ký lớp buổi tối
Quan sát: P01, P03, P05 mở menu "Danh mục" trước khi tìm đúng bộ lọc.
Tác động: Tăng thao tác vòng; một người cần hướng dẫn mới hoàn thành.
Giả thuyết: Nhãn/vị trí bộ lọc không khớp cách người dùng tìm khung giờ.
Đề xuất: Đặt bộ lọc "Khung giờ" cạnh ô tìm kiếm.
Xác minh: Dựng nguyên mẫu sửa đổi và thử lại cùng mục tiêu với người phù hợp.
Giới hạn: Kết quả từ vòng quan sát nhỏ; chưa suy ra tỷ lệ toàn bộ người dùng.
```

Đừng chỉ viết “Bộ lọc khó dùng”. Một báo cáo hiệu quả phải cho nhóm biết **đã xảy ra điều gì, ảnh hưởng đến ai, bằng chứng là gì và sẽ kiểm chứng hướng sửa ra sao**.

## 10. Lặp lại: thiết kế → thử nghiệm → cải tiến

Vòng cải tiến có thể biểu diễn như sau:

```mermaid
flowchart LR
    A[Xác định nhiệm vụ và rủi ro] --> B[Tạo nguyên mẫu]
    B --> C[Quan sát người dùng]
    C --> D[Phân tích bằng chứng]
    D --> E[Ưu tiên vấn đề]
    E --> F[Sửa thiết kế]
    F --> B
```

Sau khi sửa, cần kiểm tra liệu vấn đề cũ đã giảm hay chưa và có phát sinh vấn đề mới không. Nếu so sánh trước và sau, phải chú ý khác biệt về người tham gia, nhiệm vụ, mức quen giao diện, thiết bị và phiên bản nguyên mẫu. Khi dùng cùng một người để thử hai phiên bản, hiệu ứng học thuộc đường đi có thể khiến phiên bản sau trông nhanh hơn dù thiết kế không thực sự tốt hơn.

**Một phiên đánh giá không phải cuộc thi tìm ra thiết kế thắng cuộc.** Nó là cách giảm bất định về khả năng sử dụng và đưa quyết định tiếp theo dựa trên chứng cứ.

## 11. Phân biệt với các phương pháp đánh giá khác

| Phương pháp | Cách thực hiện | Trả lời tốt câu hỏi |
| --- | --- | --- |
| Kiểm tra khả dụng theo nhiệm vụ | Người tham gia dùng nguyên mẫu; ghi kết quả và hành vi | Người dùng thực tế có làm được việc và gặp trở ngại ở đâu? |
| Đánh giá theo nguyên tắc (heuristic evaluation) | Người có chuyên môn rà giao diện theo bộ nguyên tắc | Có lỗi thiết kế dễ dự báo nào nên kiểm tra trước? |
| Cognitive walkthrough | Người đánh giá đi qua từng bước như người mới học | Ở mỗi bước người mới có biết phải làm gì và nhận ra kết quả không? |
| Phỏng vấn | Hỏi về mục tiêu, ngữ cảnh và trải nghiệm | Người dùng mô tả nhu cầu, mong đợi và cách làm việc ra sao? |
| Phân tích log hành vi | Xem sự kiện trong hệ thống đang vận hành | Người dùng thật thường đi theo luồng nào, rơi ở bước nào? |
| Thử nghiệm A/B | Phân bổ ngẫu nhiên các phiên bản theo thiết kế thí nghiệm phù hợp | Một thay đổi có tác động đo lường được lên chỉ số cụ thể không? |
| Kiểm tra khả năng truy cập | Kết hợp kiểm tra kỹ thuật, tiêu chuẩn và người sử dụng công nghệ hỗ trợ | Người có các nhu cầu tiếp cận khác nhau có thao tác được không? |

Các phương pháp hỗ trợ nhau. Đánh giá nguyên tắc có thể phát hiện những vấn đề cần sửa trước buổi thử; quan sát người dùng có thể phát hiện hành vi mà người thiết kế không dự kiến; log giúp xác định vấn đề trong môi trường thật; A/B cần điều kiện và cỡ mẫu đủ phù hợp để suy luận.

### 11.1. Khả năng truy cập là một phần của khả dụng

Một thiết kế dễ dùng với chuột chưa chắc dùng được bằng bàn phím hoặc trình đọc màn hình. Khi tạo nguyên mẫu có thể tương tác, hãy quan tâm:

- Thứ tự tiêu điểm và khả năng thao tác **chỉ bằng bàn phím**.
- Nhãn và hướng dẫn nhập liệu có thể đọc được bằng công nghệ hỗ trợ.
- Thông báo lỗi có thể nhận biết mà không phụ thuộc duy nhất vào màu.
- Tương phản, kích thước mục tiêu thao tác và khả năng phóng to nội dung.
- Không giới hạn thời gian một cách không cần thiết hoặc làm mất dữ liệu đang nhập.

Nguyên mẫu trên giấy không thể xác minh đầy đủ những yếu tố này. Bản tương tác hoặc bản triển khai cần được kiểm tra bằng công cụ và với người dùng phù hợp trong điều kiện thực tế.

## 12. Liên hệ với khoa học máy tính và thiết kế hệ thống

### 12.1. Giao diện là một hệ thống có trạng thái

Từ góc nhìn lập trình, một luồng đăng ký có thể có các trạng thái:

```text
IDLE -> FILTERING -> READY -> SUBMITTING -> SUCCESS
                                  |           |
                                  |           +-> ERROR -> READY
                                  +-> DISABLED (nếu lớp hết chỗ)
```

Đối với mỗi trạng thái, cần biết:

- Người dùng nhìn thấy tín hiệu nào?
- Hành động nào được phép?
- Điều gì làm chuyển trạng thái?
- Lỗi nào có thể xảy ra?
- Thông tin nào phải được giữ khi quay lại?

Ví dụ khi chuyển từ `READY` sang `SUBMITTING`, ứng dụng cần hiển thị tiến trình và ngăn việc gửi yêu cầu trùng lặp không chủ đích. Tuy vậy, **chỉ vô hiệu hóa nút ở giao diện là chưa đủ để bảo vệ dữ liệu**: phía máy chủ vẫn cần kiểm tra điều kiện và cơ chế xử lý thích hợp cho yêu cầu lặp.

### 12.2. Độ trễ mạng thay đổi cảm nhận của người dùng

Một chức năng đúng về mặt cơ sở dữ liệu nhưng phản hồi chậm, thiếu tiến trình hoặc thông báo chung chung có thể khiến người dùng nhấn lại và bỏ dở. Vì thế, quan sát nên bao gồm trạng thái chờ, mất kết nối, hết chỗ giữa lúc chọn và xác nhận, cũng như cách hệ thống giúp người dùng phục hồi.

Ở đây, khoa học máy tính và tương tác người–máy gặp nhau: **trạng thái, tính nhất quán, mạng, xử lý lỗi và phản hồi giao diện** quyết định cùng một trải nghiệm.

### 12.3. Độ phức tạp của thuật toán không phản ánh toàn bộ chi phí thao tác

Một truy vấn lọc chạy trong vài mili giây không đồng nghĩa người dùng tìm được lớp nhanh. Thời gian thực hiện nhiệm vụ còn phụ thuộc cấu trúc điều hướng, cách diễn đạt, số lựa chọn, việc phải ghi nhớ thông tin và khả năng nhận biết trạng thái.

Vì vậy, khi tối ưu sản phẩm, cần đánh giá đồng thời chi phí tính toán của hệ thống và chi phí nhận thức, thao tác của con người.

## 13. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Chỉ hỏi “Bạn thích giao diện này chứ?” | Thu được cảm nhận chung nhưng ít biết nguyên nhân của lỗi | Giao nhiệm vụ có mục tiêu, quan sát hành vi trước khi hỏi cảm nhận |
| Chỉ dẫn từng nút cần nhấn | Che giấu khả năng người dùng không tự tìm ra đường đi | Viết nhiệm vụ theo kết quả mong muốn |
| Chỉ thử đường đi thành công | Không thấy lỗi ở trạng thái chờ, hết chỗ, lỗi dữ liệu | Dựng và thử thêm trạng thái biên quan trọng |
| Điều phối viên giải cứu quá sớm | Mất bằng chứng về điểm kẹt và cách người dùng tự phục hồi | Đặt nguyên tắc can thiệp, ghi mọi trợ giúp |
| Gộp hoàn thành có trợ giúp vào hoàn thành độc lập | Tỷ lệ thành công bị thổi phồng | Báo cáo riêng từng loại kết quả |
| Thấy hai người gặp lỗi rồi khẳng định “mọi người đều bị” | Suy rộng vượt quá dữ liệu | Nêu rõ mẫu, ngữ cảnh và giới hạn |
| Chỉ chỉnh màu sắc sau khi ghi nhận lỗi nghiệp vụ | Không giải quyết nguyên nhân gốc | Liên hệ phát hiện với mục tiêu và luồng thao tác |
| Chỉ dùng người trong nhóm làm người thử | Người tham gia đã hiểu trước thuật ngữ và luồng | Tuyển người phù hợp với nhóm mục tiêu |
| Ghi lại tài khoản thật hoặc thông tin nhạy cảm | Gây rủi ro riêng tư | Dùng tài khoản thử, xin đồng ý và giảm dữ liệu thu thập |
| Sửa nhiều thứ rồi không đánh giá lại | Không rõ thay đổi có thực sự cải thiện trải nghiệm | Thử nghiệm vòng tiếp theo với tiêu chí tương ứng |

## 14. Bài thực hành: đánh giá nguyên mẫu đăng ký lớp học

**Đề bài:** nhóm của bạn có một nguyên mẫu đăng ký lớp học. Hãy kiểm tra xem người mới có thể tìm và đăng ký một lớp buổi tối còn chỗ hay không.

### Bước 1. Xác định câu hỏi

Viết hai câu hỏi có thể trả lời qua quan sát, ví dụ:

- Người mới có tự tìm được bộ lọc thời gian không?
- Sau khi nhấn đăng ký, họ có nhận biết trạng thái cuối cùng không?

### Bước 2. Tạo nguyên mẫu

Tạo phác thảo hoặc nguyên mẫu có thể nhấn cho ít nhất các màn: danh sách lớp, chi tiết lớp, xác nhận, thành công và lỗi/hết chỗ. Nếu không mô phỏng được một phần hệ thống, ghi rõ giới hạn trước buổi thử.

### Bước 3. Viết kịch bản trung lập

Dùng nhiệm vụ:

> “Bạn muốn học lập trình vào buổi tối. Hãy tìm một lớp còn chỗ, hoàn tất đăng ký và cho biết lịch mà bạn vừa chọn.”

Không nói cho người tham gia biết tên bộ lọc, vị trí nút hoặc trình tự thao tác.

### Bước 4. Quan sát và ghi dữ liệu

Dùng bảng sau cho từng phiên:

| Trường | Giá trị cần ghi |
| --- | --- |
| Mã người tham gia | P01, P02...; không ghi tên thật trong dữ liệu phân tích |
| Thiết bị và bối cảnh | Điện thoại/máy tính; điều kiện đáng chú ý |
| Kết quả | Độc lập / Có hỗ trợ / Thất bại / Không đánh giá được |
| Thời gian | Quy tắc bắt đầu/kết thúc nhất quán |
| Điểm kẹt | Thời điểm, thao tác, trang và phát ngôn |
| Lần hỗ trợ | Nội dung gợi ý đã đưa ra |
| Cảm nhận sau nhiệm vụ | Câu trả lời cho một câu hỏi mở hoặc thang đo đã xác định |

Thực hiện các bước theo nguyên tắc tự nguyện, có đồng ý và dùng dữ liệu giả lập. Nếu thiếu người tham gia phù hợp, có thể chạy phiên thử với người học khác để luyện kỹ năng điều phối, nhưng phải báo cáo rõ giới hạn của mẫu.

### Bước 5. Rút ra hai phát hiện có bằng chứng

Với mỗi phát hiện, ghi: quan sát, tác động đến nhiệm vụ, giả thuyết nguyên nhân, thay đổi đề xuất và cách kiểm tra lại. Chỉ đề xuất sửa đổi sau khi đã tách được điều quan sát khỏi suy đoán.

### Bước 6. Cải tiến và thử lại

Dựng một nguyên mẫu sửa đổi; thử lại nhiệm vụ với người dùng phù hợp. Khi so sánh các vòng, nêu rõ khác biệt về người tham gia, thiết bị và mức quen giao diện. Đừng coi vài con số tăng giảm là bằng chứng chắc chắn về tác động nếu điều kiện thử chưa tương đương.

**Sản phẩm cần nộp:** một nguyên mẫu có ghi phạm vi hoạt động, kịch bản nhiệm vụ, bảng ghi chép các phiên thử, ít nhất hai phát hiện có bằng chứng và một phiên bản cải tiến kèm kế hoạch kiểm tra lại.

## 15. Tự kiểm tra kiến thức

**Câu 1.** Vì sao có thể đánh giá khả dụng khi sản phẩm chưa hoàn thành?

*Gợi ý:* nguyên mẫu giúp kiểm tra các giả thuyết về bố cục, từ ngữ và luồng thao tác sớm; câu hỏi nghiên cứu quyết định mức độ hoàn thiện cần thiết.

**Câu 2.** Một người tham gia chỉ đăng ký được lớp sau khi điều phối viên chỉ vị trí bộ lọc. Nhiệm vụ này có được tính là “hoàn thành độc lập” không?

*Gợi ý:* không; nên ghi “hoàn thành có hỗ trợ”, kèm thời điểm và nội dung hỗ trợ để báo cáo không che giấu vấn đề.

**Câu 3.** Vì sao “người dùng không hiểu nút” là kết luận cần thận trọng?

*Gợi ý:* đây là diễn giải. Cần ghi thao tác, lời nói và ngữ cảnh cụ thể rồi đặt giả thuyết về nguyên nhân để kiểm tra.

**Câu 4.** Nguyên mẫu trên giấy có thể kiểm tra đầy đủ khả năng điều hướng bằng bàn phím và thông báo lỗi cho trình đọc màn hình không?

*Gợi ý:* không; những đặc điểm đó cần nguyên mẫu tương tác hoặc hệ thống có cấu trúc và hành vi thích hợp để thử.

**Câu 5.** Nếu tỷ lệ hoàn thành của sáu người thử là 4/6, có thể kết luận tỷ lệ thành công của toàn bộ người dùng là 66,7% không?

*Gợi ý:* không; đó là thống kê mô tả của mẫu quan sát, chịu ảnh hưởng lớn của cách tuyển chọn, bối cảnh và cỡ mẫu.

**Câu 6.** Vì sao cần thử lại sau khi sửa nguyên mẫu?

*Gợi ý:* thay đổi chỉ là giả thuyết cải tiến; cần xác minh vấn đề cũ có giảm và không phát sinh trở ngại mới.

## 16. Ghi nhớ

Nguyên mẫu giúp đặt ý tưởng vào một hình thức có thể thử; đánh giá khả dụng chuyển câu hỏi “thiết kế có dùng được không?” thành nhiệm vụ và tiêu chí quan sát cụ thể; ghi chép người dùng thực hiện nhiệm vụ giúp nhóm hiểu hành vi thật thay vì chỉ dựa vào suy đoán. Kết quả có giá trị khi **phân biệt quan sát với diễn giải**, báo cáo đúng giới hạn của mẫu, bảo vệ người tham gia và dùng bằng chứng để quyết định vòng thiết kế tiếp theo. Trong phát triển phần mềm, kiểm thử logic bảo vệ tính đúng của chương trình; quan sát sử dụng giúp kiểm tra liệu con người có thực sự đạt được mục tiêu với chương trình đó hay không.
