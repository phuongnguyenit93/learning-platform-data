# Phân loại theo rủi ro

## 1. Mục tiêu và bối cảnh

Trong bảo vệ dữ liệu, **phân loại theo rủi ro** là quá trình xác định hậu quả có thể xảy ra khi dữ liệu bị truy cập, tiết lộ, sửa đổi, sử dụng sai mục đích hoặc mất khả dụng; từ đó gắn mức bảo vệ và ưu tiên xử lý tương xứng. Cách tiếp cận này giúp tránh hai cực đoan: bảo vệ mọi dữ liệu bằng cùng một bộ kiểm soát tốn kém, hoặc đánh đồng dữ liệu nhạy cảm với dữ liệu có thể công khai.

Chủ đề thuộc chương **Khái niệm phân loại** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Trong phạm vi module, phân loại là điểm khởi đầu để quyết định **thu thập tối thiểu**, **gắn nhãn nhạy cảm**, **quyền truy cập**, **masking**, **phạm vi chia sẻ**, **thời hạn lưu giữ**, **xóa dữ liệu**, cũng như cách bảo vệ **log, bản sao lưu và dữ liệu kiểm thử** trong toàn bộ vòng đời.

Sau bài học, người học có thể:

- Phân biệt **mức phân loại dữ liệu** với **mức rủi ro của một tình huống xử lý dữ liệu**.
- Nhận diện tác động đối với cá nhân, hoạt động kinh doanh và hệ thống khi dữ liệu bị xâm phạm.
- Đề xuất một thang phân loại nhất quán và áp dụng các quy tắc ưu tiên cho dữ liệu đặc biệt nhạy cảm.
- Đánh giá rủi ro ban đầu, rủi ro còn lại và chọn biện pháp kiểm soát phù hợp.
- Duy trì nhãn phân loại khi dữ liệu di chuyển qua API, log, bản sao, báo cáo, môi trường kiểm thử và quy trình xóa.

## 2. Phân loại dữ liệu khác với chấm điểm rủi ro như thế nào?

Hai khái niệm liên quan nhưng trả lời hai câu hỏi khác nhau:

| Khái niệm | Câu hỏi cần trả lời | Đầu ra điển hình |
| --- | --- | --- |
| **Phân loại dữ liệu (classification)** | Nếu dữ liệu này bị lộ, bị sửa, bị dùng sai mục đích hoặc không thể truy cập thì hậu quả nghiêm trọng tới đâu? | Nhãn: Công khai, Nội bộ, Mật, Hạn chế nghiêm ngặt |
| **Đánh giá rủi ro (risk assessment)** | Trong một hệ thống, quy trình hoặc luồng chia sẻ cụ thể, sự cố có khả năng xảy ra tới đâu và tác động là gì? | Điểm/mức rủi ro để ưu tiên xử lý, chủ sở hữu và biện pháp giảm thiểu |
| **Biện pháp kiểm soát (control)** | Cần phòng ngừa, phát hiện và ứng phó bằng cách nào? | Quyền truy cập, mã hóa, masking, giới hạn thu thập, giám sát, xóa |

Ví dụ: mã thông báo truy cập (access token) có thể cho phép chiếm quyền phiên. Bản thân token cần nhãn bảo vệ rất cao dù hiện tại nằm trong một dịch vụ có kiểm soát chặt. Khi thay đổi cấu hình khiến token xuất hiện trong log, **rủi ro xử lý** tăng mạnh; **mức nhạy cảm vốn có của token** không vì thế mới thay đổi.

Một mô hình thực hành hữu ích:

- **Nhãn phân loại** dựa chủ yếu trên **mức tác động đáng tin cậy nếu dữ liệu bị xâm phạm**, mục đích sử dụng, khả năng liên kết nhận dạng, số lượng bản ghi và nghĩa vụ bảo vệ.
- **Mức rủi ro của từng kịch bản** phụ thuộc cả **tác động** lẫn **khả năng xảy ra**, có xét bối cảnh lưu trữ, người nhận, điểm phơi lộ, mối đe dọa và biện pháp bảo vệ.
- **Nhãn không tự động hạ** chỉ vì đã mã hóa, kiểm soát truy cập hoặc đặt dữ liệu trong mạng nội bộ. Các kiểm soát có thể giảm rủi ro còn lại, nhưng không biến dữ liệu gốc thành công khai.

Trong thực tế, dữ liệu có thể gây hại ở nhiều chiều:

| Chiều tác động | Câu hỏi đánh giá | Ví dụ |
| --- | --- | --- |
| **Bí mật (Confidentiality)** | Ai bị ảnh hưởng nếu người không được phép biết nội dung? | Lộ hồ sơ khách hàng, bí mật thương mại |
| **Toàn vẹn (Integrity)** | Điều gì xảy ra nếu giá trị bị thay đổi trái phép? | Sửa số tài khoản nhận tiền, sai hạn mức |
| **Sẵn sàng (Availability)** | Quy trình nào đình trệ nếu dữ liệu bị xóa hoặc không truy cập được? | Mất dữ liệu điều phối đơn hàng đang vận chuyển |
| **Quyền riêng tư và quyền lợi cá nhân** | Có gây theo dõi, lừa đảo, phân biệt đối xử, tổn hại danh dự hoặc mất kiểm soát thông tin cá nhân? | Lộ vị trí, lịch sử giao dịch, thông tin sức khỏe |
| **Tuân thủ và hợp đồng** | Có nghĩa vụ bảo vệ, giới hạn mục đích hoặc chia sẻ theo chính sách/hợp đồng/pháp luật áp dụng? | Cung cấp dữ liệu cho bên thứ ba ngoài phạm vi đã phê duyệt |

**Điểm cần nhớ:** một trường dữ liệu nhìn có vẻ thông thường vẫn có thể trở nên nhạy cảm khi được ghép với trường khác. Ví dụ, mã vùng cùng thời gian, hành vi truy cập và định danh thiết bị có thể tạo dấu vết cá nhân; việc loại bỏ tên chưa chắc đã ẩn danh hóa tập dữ liệu.

## 3. Thiết kế thang phân loại theo tác động

Tổ chức có thể dùng số mức và cách đặt tên khác nhau. Bảng sau là **mô hình minh họa bốn mức**, không phải tiêu chuẩn pháp lý mặc định:

| Mức | Nhãn | Tiêu chí nhận diện | Ví dụ có điều kiện |
| --- | --- | --- | --- |
| **L0** | **Công khai (Public)** | Được chủ sở hữu phê duyệt công bố; tiết lộ đúng nội dung đó không gây thiệt hại đáng kể | Trang giới thiệu đã phát hành, bảng giá công bố |
| **L1** | **Nội bộ (Internal)** | Dùng trong tổ chức; lộ lọt có hậu quả hạn chế nhưng chưa được phép công khai | Quy trình tác nghiệp thông thường, lịch họp nội bộ ít nhạy cảm |
| **L2** | **Mật (Confidential)** | Có thông tin cá nhân, thương mại hoặc hoạt động mà sự cố có thể gây hậu quả đáng kể | Danh sách khách hàng có liên hệ, đơn hàng và địa chỉ nhận hàng, hợp đồng chưa công bố |
| **L3** | **Hạn chế nghiêm ngặt (Restricted)** | Sự cố có thể gây hậu quả rất nghiêm trọng hoặc phải áp dụng biện pháp bảo vệ đặc biệt | Khóa bí mật, mật khẩu, token còn hiệu lực, dữ liệu định danh đặc biệt nhạy cảm, tập dữ liệu nhạy cảm quy mô lớn |

Để hai người đánh giá cùng đi tới kết quả gần nhau, cần định nghĩa thang **tác động** trước khi gắn nhãn:

| Mức tác động | Dấu hiệu điển hình | Gợi ý phân loại |
| --- | --- | --- |
| **1 – Không đáng kể** | Ít hoặc không có tổn hại có thể đo được | L0 nếu đã phê duyệt công bố; nếu chưa, tối thiểu L1 |
| **2 – Nhẹ** | Bất tiện nội bộ, sửa chữa đơn giản, không gây hại đáng kể cho cá nhân | L1 |
| **3 – Đáng kể** | Có thể gây lừa đảo, phiền nhiễu, thiệt hại tài chính/hợp đồng hoặc ảnh hưởng nhiều người ở mức vừa | L2 |
| **4 – Nghiêm trọng** | Tổn thất lớn, ảnh hưởng đáng kể tới quyền lợi cá nhân hoặc gián đoạn nghiệp vụ quan trọng | L2, hoặc L3 theo quy tắc đặc biệt |
| **5 – Rất nghiêm trọng** | Có nguy cơ chiếm quyền diện rộng, tổn hại nghiêm trọng cho cá nhân, sự cố hệ thống trọng yếu | L3 |

Khi có nhiều chiều tác động, **lấy chiều nghiêm trọng nhất có căn cứ** để chọn mức ban đầu; không lấy trung bình khiến một hậu quả nghiêm trọng bị che lấp. Với dữ liệu được kết hợp, cần đánh giá cả toàn bộ tập dữ liệu, **khả năng tái nhận dạng** và hậu quả nếu người nhận có thêm nguồn dữ liệu khác.

Các **quy tắc nâng mức (override)** nên được mô tả rõ trong chính sách:

1. **Bí mật xác thực và khóa dùng được**: gắn L3, dù chỉ có một chuỗi ký tự hoặc một bản ghi.
2. **Dữ liệu cá nhân đặc biệt nhạy cảm hoặc dữ liệu có khả năng gây hại nghiêm trọng**: cân nhắc L3 theo bối cảnh và nghĩa vụ áp dụng.
3. **Tập dữ liệu lớn, dữ liệu ghép nối, dữ liệu có khả năng tái nhận dạng**: có thể nâng mức so với từng trường đứng riêng.
4. **Yêu cầu từ hợp đồng, quy định, chính sách nội bộ hoặc chủ dữ liệu**: áp dụng mức sàn bảo vệ tương ứng, ghi nguồn căn cứ.
5. **Dữ liệu hỗn hợp**: nếu chưa thể phân tách an toàn, bảo vệ toàn bộ tập theo mức cao nhất của thành phần nhạy cảm.

Không gán L0 chỉ vì một bảng đã được đưa lên website hoặc một tệp có thể tải qua URL. **Công khai** là kết quả của quyết định được phê duyệt, không phải hệ quả của cấu hình truy cập sai.

## 4. Đánh giá rủi ro trong tình huống xử lý cụ thể

Sau khi có mức phân loại, đánh giá từng **kịch bản sự cố** để ưu tiên biện pháp. Một phép chấm điểm dễ sử dụng trong đào tạo là:

**Rủi ro minh họa = Khả năng xảy ra (L) × Tác động (I)**

Trong đó:

- **L từ 1 đến 5**: 1 = hiếm/khó xảy ra; 2 = ít có khả năng; 3 = có thể; 4 = dễ xảy ra; 5 = rất dễ xảy ra trong bối cảnh hiện tại.
- **I từ 1 đến 5**: dùng thang tác động ở mục 3, cân nhắc hậu quả đáng tin cậy của chính kịch bản.

| Điểm L × I | Mức ưu tiên tham khảo | Hướng xử lý |
| --- | --- | --- |
| **1–4** | Thấp | Áp dụng kiểm soát nền, giám sát định kỳ |
| **5–9** | Trung bình | Xác định người xử lý, thời hạn, theo dõi biện pháp |
| **10–16** | Cao | Giảm phơi lộ và kiểm soát ưu tiên; xin phê duyệt rủi ro còn lại theo chính sách |
| **17–25** | Rất cao | Xử lý khẩn cấp, hạn chế hoặc tạm dừng luồng xử lý có nguy cơ |

Đây chỉ là **quy ước minh họa**: L và I có tính định tính; phép nhân không tạo ra xác suất hay thiệt hại tiền tệ chính xác. Ngưỡng, chủ thể chấp nhận rủi ro và thời hạn khắc phục phải được tổ chức xác lập. Một kịch bản liên quan bí mật xác thực có thể cần xử lý ngay ngay cả khi điểm số chưa nằm trong ô cao nhất.

### 4.1. Phân biệt rủi ro ban đầu và rủi ro còn lại

- **Rủi ro ban đầu (inherent risk)**: ước lượng khi chưa xét các kiểm soát đang bảo vệ kịch bản.
- **Rủi ro còn lại (residual risk)**: ước lượng sau khi xác nhận kiểm soát thực tế hoạt động và có bằng chứng.

Ví dụ với dữ liệu địa chỉ giao hàng mức L2:

| Kịch bản | Trước kiểm soát | Kiểm soát | Sau kiểm soát, minh họa |
| --- | --- | --- | --- |
| Nhân viên bất kỳ tải toàn bộ danh sách địa chỉ | L = 4, I = 4 → **16 (Cao)** | Quyền theo vai trò, giới hạn số bản ghi, kiểm tra truy vấn, log truy cập và cảnh báo xuất dữ liệu | L = 2, I = 4 → **8 (Trung bình)** |
| Token đăng nhập vô tình được ghi vào log tập trung | L = 3, I = 5 → **15 (Cao)** | Chặn tại nguồn, loại bỏ token khỏi log, kiểm thử quy tắc lọc, thu hồi token đã lộ | L = 1, I = 5 → **5 (Trung bình)** |

Các số trên giả định kiểm soát đã được **kiểm chứng**. Nếu chỉ mới lập kế hoạch triển khai, không được ghi rủi ro còn lại như thể biện pháp đã hoạt động. Khi rủi ro giảm, nhãn L2 hoặc L3 của dữ liệu **vẫn giữ nguyên**.

### 4.2. Những yếu tố làm thay đổi khả năng xảy ra

- Số người và hệ thống có quyền đọc, sửa, xuất hoặc chia sẻ dữ liệu.
- Khả năng bị phơi lộ qua Internet, API, liên kết chia sẻ, tài khoản dịch vụ và tích hợp đối tác.
- Mức độ sẵn có của tấn công, cấu hình sai, nội gián và lỗi thao tác.
- Dữ liệu có nằm trong log, báo cáo, bản sao không quản lý, máy cá nhân hoặc môi trường kiểm thử không.
- Mức hiệu quả **thực tế** của kiểm soát truy cập, mã hóa, quản lý khóa, cảnh báo và quy trình phản ứng.

Không đánh đồng **tần suất truy cập cao** với **nguy hiểm cao**: tần suất chỉ là một yếu tố ảnh hưởng phơi lộ; tác động còn phụ thuộc nội dung và mục đích xử lý.

## 5. Quy trình phân loại từ kiểm kê đến quyết định bảo vệ

Một quy trình thực hành gồm sáu bước, lặp lại khi hệ thống hoặc mục đích sử dụng thay đổi:

~~~mermaid
flowchart TD
    A[Kiểm kê tài sản và luồng dữ liệu] --> B[Xác định mục đích, chủ sở hữu, người nhận]
    B --> C[Đánh giá tác động và khả năng tái nhận dạng]
    C --> D[Gắn nhãn phân loại và áp dụng mức sàn]
    D --> E[Đánh giá kịch bản rủi ro, chọn kiểm soát]
    E --> F[Đăng ký, thực thi, giám sát và rà soát]
    F -->|Thay đổi dữ liệu hoặc cách sử dụng| A
~~~

**Bước 1 – Kiểm kê:** tìm dữ liệu có mặt ở đâu: database, object storage, thông điệp hàng đợi, file export, bản ghi sự kiện, hệ thống phân tích, log ứng dụng, backup, bản sao đọc, thiết bị của nhân viên. Một tài sản chưa được kiểm kê khó có thể bảo vệ hoặc xóa đầy đủ.

**Bước 2 – Đặt dữ liệu vào ngữ cảnh:** ghi rõ mục đích cụ thể, căn cứ xử lý tương ứng, người chịu trách nhiệm, nhóm người được truy cập, đối tác được nhận và điều kiện chia sẻ. Kiểm tra liệu từng trường có thực sự cần thiết cho mục đích đó.

**Bước 3 – Đánh giá tác động:** xét bí mật, toàn vẹn, sẵn sàng, quyền riêng tư, ảnh hưởng hợp đồng/pháp lý, khối lượng và khả năng ghép nối. Xây dựng kịch bản như truy cập sai quyền, export hàng loạt, sửa dữ liệu hoặc sao chép sang môi trường không phù hợp.

**Bước 4 – Gắn nhãn:** áp dụng thang tác động và override của tổ chức. Nhãn có thể ở mức **trường**, **cột**, **tệp**, **bảng**, **tập dữ liệu**, **API response** hoặc **sản phẩm dữ liệu**, tùy kiến trúc. Với nhóm dữ liệu pha trộn, chọn mức bảo vệ cao nhất cho đến khi có cơ chế tách biệt có thể kiểm chứng.

**Bước 5 – Chọn kiểm soát:** tính rủi ro cho từng kịch bản, ưu tiên **loại bỏ dữ liệu không cần thiết**, giảm thời gian giữ và hạn chế bản sao trước khi bổ sung những lớp kiểm soát phức tạp. Thực thi chính sách truy cập, masking, mã hóa, xác minh khi chia sẻ và xóa dữ liệu.

**Bước 6 – Ghi nhận và rà soát:** lưu bằng chứng về người duyệt nhãn, thời điểm, căn cứ, kiểm soát và kỳ đánh giá. Kích hoạt đánh giá lại khi thêm trường dữ liệu, mở API, đổi bên nhận, tăng quy mô, chuyển cloud, thêm log hoặc thay mục đích sử dụng.

## 6. Ví dụ xuyên suốt: nền tảng xử lý đơn hàng

Giả sử một hệ thống thương mại điện tử cần nhận đơn, giao hàng, hỗ trợ khách hàng và phân tích hiệu quả giao vận. Khi kiểm kê, nhóm phát hiện các tập dữ liệu sau:

| Tài sản | Mục đích thực sự | Đánh giá chính | Nhãn đề xuất |
| --- | --- | --- | --- |
| Trang mô tả sản phẩm đã duyệt xuất bản | Giới thiệu cho khách hàng | Đã có quyết định công bố; hậu quả tiết lộ thấp | **L0** |
| Hướng dẫn đóng gói nội bộ | Hướng dẫn kho | Tiết lộ gây hậu quả hạn chế | **L1** |
| Mã đơn + họ tên + số điện thoại + địa chỉ giao | Giao hàng, hỗ trợ đơn | Xác định được cá nhân, có nguy cơ bị lợi dụng hoặc quấy rối | **L2** |
| Bảng hành vi gắn customer_id, vị trí và mốc thời gian chi tiết | Phân tích hành vi, nếu có mục đích hợp lệ | Dễ ghép nối và suy ra hành vi cá nhân; có thể gây hại đáng kể | **L2 hoặc L3**, tùy quy mô, nội dung và chính sách |
| API key của đối tác giao vận | Xác thực yêu cầu đến dịch vụ ngoài | Nếu lộ có thể bị giả mạo hoặc truy cập trái phép | **L3** |
| Báo cáo tổng số đơn theo tháng đã loại nhóm quá nhỏ và được rà soát | Phân tích tổng hợp | Nguy cơ tái nhận dạng thấp hơn nhưng chưa chắc được phép công bố | **L1**, hoặc L0 sau phê duyệt công bố |

### 6.1. Chỉ thu thập đúng mục đích

Nghiệp vụ giao hàng cần **địa chỉ giao tại thời điểm thực hiện đơn**, nhưng báo cáo doanh thu theo tháng thường không cần họ tên, số điện thoại hay địa chỉ chi tiết. Một phương án tốt hơn là tạo bộ dữ liệu phân tích chỉ gồm tháng, khu vực đã tổng hợp phù hợp, loại vận chuyển và tổng số đơn.

Nếu nhóm phân tích xin xuất toàn bộ bảng đơn hàng để tính tổng theo tỉnh, người duyệt nên đặt câu hỏi: *Có thể thực hiện truy vấn tổng hợp tại nguồn và chỉ cấp kết quả cần dùng không?* Chia sẻ ít dữ liệu hơn giảm cả tác động khi sự cố xảy ra lẫn nguy cơ tái sử dụng sai mục đích.

### 6.2. Khi một dữ liệu đi qua nhiều bề mặt

Đối với trường **địa chỉ giao hàng** được gắn L2:

1. **Database:** lưu có chính sách quyền theo chức năng; chỉ nghiệp vụ giao nhận cần địa chỉ đầy đủ.
2. **API:** trả về đúng trường người gọi cần. Nhân viên chăm sóc có thể thấy địa chỉ rút gọn cho đến khi cần xử lý giao nhận.
3. **Log:** ghi mã tương quan, trạng thái xử lý và mã lỗi; không ghi nguyên request/response chứa địa chỉ hoặc token.
4. **Analytics:** dùng vùng hoặc nhóm địa lý đủ lớn, bỏ định danh trực tiếp và kiểm tra rủi ro ghép nối.
5. **Backup:** áp dụng quy định bảo vệ tương đương dữ liệu nguồn, giới hạn tài khoản khôi phục và thời hạn lưu.
6. **Testing:** sử dụng dữ liệu tổng hợp hoặc dữ liệu giả; nếu dùng trích xuất được phê duyệt thì khử nhận dạng và xác minh mức rủi ro còn lại.
7. **Hết mục đích:** xử lý xóa hoặc ẩn theo lịch được phê duyệt, bao gồm bộ nhớ đệm và bản sao trong phạm vi kiểm soát; bản sao lưu cần quy trình hết hạn và ngăn phục hồi làm sống lại dữ liệu đã xóa.

Nếu log ghi kèm API key, dòng log đó phải được xử lý như dữ liệu **L3**; nên nhanh chóng ngừng ghi, xác định phạm vi lộ, thu hồi/đổi khóa và xử lý bản ghi theo quy trình sự cố. Chỉ che khóa trong giao diện xem log là chưa giải quyết bản sao đã lưu.

### 6.3. Mô tả metadata phân loại

Dưới đây là mẫu **metadata minh họa** để quản lý trong data catalog hoặc hệ thống quản trị dữ liệu. Các giá trị là ví dụ, không phải schema bắt buộc:

~~~yaml
asset_id: order.delivery_contact
owner: order-operations
fields:
  - order_id
  - recipient_name
  - phone_number
  - delivery_address
classification: L2_CONFIDENTIAL
classification_reason: "Nhận dạng cá nhân và xác định địa chỉ giao hàng"
purpose: "Thực hiện và hỗ trợ giao nhận đơn hàng"
authorized_recipients:
  - order-fulfillment
  - approved-delivery-partner
access_policy: "need-to-know; role-scoped; audited"
log_policy: "Không ghi dữ liệu liên hệ hoặc credential dạng thô"
test_data_policy: "Synthetic by default"
retention_rule: "Theo lịch lưu giữ đã phê duyệt cho đơn hàng"
deletion_rule: "Xóa hoặc khử nhận dạng khi hết mục đích và nghĩa vụ giữ"
review_trigger:
  - new_receiver
  - new_purpose
  - new_field
  - bulk_export
review_owner: data-steward
~~~

Mục **purpose** phải đủ cụ thể để kiểm tra việc thu thập và chia sẻ. Mục **retention_rule** cần dẫn đến lịch thực tế do tổ chức phê duyệt; không nên tự chọn một con số ngày tùy tiện khi còn nghĩa vụ giữ hồ sơ.

## 7. Ánh xạ phân loại sang biện pháp kiểm soát

Bảng gợi ý bên dưới là điểm bắt đầu để thiết kế chính sách. Kiểm soát cụ thể phải xuất phát từ đánh giá rủi ro, hạ tầng và nghĩa vụ áp dụng:

| Hoạt động | L0 – Công khai | L1 – Nội bộ | L2 – Mật | L3 – Hạn chế nghiêm ngặt |
| --- | --- | --- | --- | --- |
| **Truy cập** | Theo quyết định công bố | Tài khoản nội bộ và nhóm được cấp quyền | Cần biết theo vai trò, ghi nhận truy cập nhạy cảm | Quyền tối thiểu, phân tách nhiệm vụ, phê duyệt và giám sát chặt |
| **Chia sẻ** | Có thể công bố phiên bản đã duyệt | Chia sẻ trong phạm vi nghiệp vụ | Xác minh mục đích, người nhận, hợp đồng/kênh truyền | Chỉ kênh và người nhận đặc biệt được phê duyệt; giới hạn export |
| **Lưu và truyền** | Bảo vệ toàn vẹn, chống sửa trái phép | Các kiểm soát bảo mật nền | Mã hóa phù hợp, quản lý khóa và giới hạn truy cập | Mã hóa và quản lý khóa chặt; cô lập hoặc tăng cường kiểm soát nơi xử lý |
| **Hiển thị** | Nội dung đã duyệt | Chỉ hiển thị cho nhóm hợp lệ | Masking một phần tùy vai trò và mục đích | Ẩn mặc định; chỉ giải mã/hiển thị tối thiểu khi được phép |
| **Log và giám sát** | Kiểm soát thay đổi | Tránh ghi dữ liệu không cần thiết | Redact/suppress trường nhạy cảm, cảnh báo tải hàng loạt | Không log secret; giám sát truy cập và sử dụng khóa |
| **Bản sao, backup, test** | Quản lý phiên bản và tính toàn vẹn | Kiểm soát truy cập | Bảo vệ nhãn tương đương nguồn; dữ liệu giả cho test | Hạn chế sao chép; không dùng secret thật trong test |
| **Lưu giữ và xóa** | Theo mục đích và lịch nội dung | Theo lịch nội bộ | Theo mục đích/giới hạn lưu giữ và khả năng xóa truy vết | Giữ tối thiểu cần thiết; kiểm soát cả khóa, bản sao, log và khôi phục |

Một số ranh giới cần phân biệt:

- **Masking** thường ẩn một phần giá trị khi hiển thị. Nó không tự động làm an toàn bản gốc trong database.
- **Tokenization** thay giá trị nhạy cảm bằng token và quản lý ánh xạ ở nơi bảo vệ riêng; rủi ro phụ thuộc khả năng đảo và quyền truy cập kho ánh xạ.
- **Pseudonymization** thay định danh bằng mã thay thế nhưng có thể liên kết ngược; dữ liệu vẫn có thể là dữ liệu cá nhân.
- **Anonymization** đòi hỏi đánh giá khả năng tái nhận dạng theo ngữ cảnh thực tế. Chỉ xóa cột tên hoặc băm email không đủ để khẳng định đã ẩn danh.
- **Mã hóa** giảm phơi lộ khi mất phương tiện lưu trữ hoặc chặn đường truyền, nhưng người dùng đã được cấp quyền hoặc ứng dụng bị chiếm quyền vẫn có thể đọc dữ liệu sau giải mã.

## 8. Đưa nhãn phân loại vào triển khai kỹ thuật

Chính sách chỉ có tác dụng khi được chuyển thành quyết định ở các điểm xử lý. Một ví dụ pseudocode kiểm tra truy cập:

~~~python
def can_read(user, asset, purpose, context):
    if purpose not in asset.allowed_purposes:
        return False
    if user.role not in asset.allowed_roles:
        return False
    if asset.classification == "L3_RESTRICTED":
        return (
            user.has_explicit_approval(asset.id)
            and context.is_managed_device
            and context.strong_authentication
        )
    return True

def delivery_response(order, user):
    if can_read(user, order.delivery_contact_asset, "fulfill_delivery", user.context):
        return order.delivery_contact
    return {"order_id": order.id, "delivery_status": order.status}
~~~

Đoạn mã chỉ minh họa nguyên tắc: kiểm tra **mục đích + vai trò + ngữ cảnh + mức nhãn** trước khi xuất dữ liệu. Hệ thống thật cần kiểm tra ở mọi đường truy cập, không chỉ tại một API; quyền đọc phải được xác minh phía máy chủ, có chính sách từ chối mặc định và cơ chế ghi nhật ký hoạt động quản trị phù hợp.

Một sơ đồ luồng dữ liệu giúp phát hiện nơi nhãn có thể bị bỏ quên:

~~~mermaid
flowchart LR
    S[Đơn hàng L2] --> API[API giao nhận: lọc trường]
    S --> DB[Cơ sở dữ liệu: giới hạn quyền]
    S --> LOG[Log: bỏ nội dung nhạy cảm]
    S --> ANA[Phân tích: tổng hợp và kiểm tra tái nhận dạng]
    DB --> BK[Backup: bảo vệ L2 và lịch hết hạn]
    DB --> TEST[Test: ưu tiên dữ liệu giả]
    API --> PARTNER[Đối tác được phép: đúng mục đích]
~~~

Quy tắc thực tế: **không mặc nhiên hạ nhãn khi dữ liệu được sao chép hoặc biến đổi**. Một bản dump CSV, ảnh chụp màn hình, kết quả truy vấn, báo cáo BI hay một câu trả lời của hệ thống AI vẫn cần đánh giá nhãn theo dữ liệu mà nó tiết lộ. Dữ liệu đầu ra có thể hạ mức sau khi đã **chứng minh** chỉ còn thông tin ít nhạy cảm hơn và được người có thẩm quyền phê duyệt.

## 9. Vòng đời, trách nhiệm và đánh giá lại

### 9.1. Gắn phân loại xuyên vòng đời

| Giai đoạn | Câu hỏi kiểm soát thiết yếu |
| --- | --- |
| **Thu thập** | Trường nào phục vụ mục đích đã xác định? Có thể không thu hoặc thu ở độ chi tiết thấp hơn không? |
| **Tiếp nhận và lưu trữ** | Nhãn đã được ghi nhận? Ai là chủ sở hữu? Có giới hạn quyền, mã hóa và kiểm toán tương ứng? |
| **Sử dụng và chia sẻ** | Người nhận có đúng nhiệm vụ, mục đích, phạm vi trường và thời hạn sử dụng? Có nguy cơ kết hợp để tái nhận dạng? |
| **Sao chép và biến đổi** | Export, log, cache, backup, pipeline phân tích, dữ liệu kiểm thử có mang theo hoặc đánh giá lại nhãn? |
| **Lưu giữ** | Dữ liệu còn cần thiết cho mục đích hoặc nghĩa vụ lưu giữ nào, trong bao lâu và ở vị trí nào? |
| **Xóa/khử nhận dạng** | Có kế hoạch xử lý database, bản sao, chỉ mục tìm kiếm, cache, log, đối tác và backup theo chính sách? Có bằng chứng hoàn tất? |

Không phải hệ thống nào cũng có khả năng xóa tức thì từng bản ghi khỏi backup bất biến. Khi đó cần chính sách vòng đời backup có thời hạn rõ, hạn chế truy cập, ngăn sử dụng lại dữ liệu đã được yêu cầu xóa sau khi khôi phục và xử lý ngoại lệ theo yêu cầu áp dụng.

### 9.2. Ai chịu trách nhiệm?

- **Data owner (chủ sở hữu dữ liệu)**: chịu trách nhiệm cuối cùng về mức phân loại, mục đích và phê duyệt chia sẻ trong phạm vi được giao.
- **Data steward/quản trị dữ liệu**: duy trì metadata, hướng dẫn thống nhất tiêu chí, kiểm tra nhãn và theo dõi thay đổi.
- **Nhóm an toàn thông tin và quyền riêng tư**: hỗ trợ đánh giá tác động, mối đe dọa, yêu cầu kiểm soát và trường hợp cần nâng mức.
- **Nhóm kỹ thuật/vận hành**: triển khai quyền truy cập, bảo vệ log, backup, môi trường test và xóa dữ liệu; lưu bằng chứng hoạt động.
- **Bên sử dụng dữ liệu**: chỉ sử dụng đúng mục đích, không tự tạo bản sao hoặc chia sẻ ngoài phạm vi phê duyệt.

Với tình huống mơ hồ, người tạo dữ liệu nên đề xuất nhãn thận trọng và chuyển cho data owner quyết định theo chính sách. Mọi ngoại lệ cần có người phê duyệt, lý do, phạm vi, thời hạn và biện pháp bù trừ.

### 9.3. Những sự kiện bắt buộc rà soát lại

Rà soát ngay khi xuất hiện trường mới (đặc biệt định danh và vị trí), ghép thêm nguồn dữ liệu, thay đối tác/người nhận, mở API ra ngoài, tăng quy mô đáng kể, điều chỉnh mục đích, tạo bản sao phân tích, phát hiện log chứa dữ liệu gốc, xảy ra sự cố hoặc thay đổi nghĩa vụ áp dụng. Ngoài các sự kiện này, tổ chức nên quy định kỳ rà soát định kỳ dựa trên mức nhãn và độ biến động của tài sản.

Có thể theo dõi mức độ thực thi bằng các chỉ số như tỷ lệ tài sản đã gắn nhãn, tỷ lệ tài sản có owner, số trường thu thập nhưng không được sử dụng, số bản sao L2/L3 chưa xác định thời hạn giữ, số vi phạm DLP, và thời gian xử lý yêu cầu xóa. Các chỉ số giúp phát hiện lỗ hổng; bản thân chỉ số không thay thế đánh giá thực chất.

## 10. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| “Dữ liệu đã ở mạng nội bộ nên chỉ là L1” | Vị trí lưu không quyết định tác động khi lộ | Gắn nhãn theo hậu quả; mạng là một biện pháp giảm rủi ro |
| “Chỉ có một bản ghi nên không nhạy cảm” | Một secret hoặc địa chỉ nhạy cảm vẫn có thể gây hại nghiêm trọng | Áp dụng override và xét ảnh hưởng cá nhân |
| “Đã băm email là ẩn danh” | Email có thể đoán/đối chiếu và liên kết lại | Phân biệt băm, giả danh, ẩn danh; kiểm tra tái nhận dạng |
| “Dữ liệu tổng hợp chắc chắn công khai” | Nhóm nhỏ hoặc chiều lọc quá chi tiết có thể tiết lộ cá nhân | Kiểm tra kích thước nhóm, khả năng ghép nối và quyết định công bố |
| “Mã hóa rồi nên hạ nhãn” | Dữ liệu vẫn nhạy cảm khi giải mã hoặc bị truy cập có quyền | Giữ nhãn; giảm điểm khả năng khi kiểm soát được xác minh |
| “Xóa khỏi bảng chính là xóa xong” | Còn tồn tại trong log, cache, index, bản sao, backup và đối tác | Lập bản đồ vòng đời và quy trình xóa/khôi phục |
| “Chỉ phân loại database” | File export, bảng BI, ảnh chụp và dữ liệu test có thể lộ như nguồn | Theo dõi lineage và lan truyền nhãn tới các bản sao |

## 11. Bài tập áp dụng có đáp án định hướng

**Tình huống:** Một nhóm phát triển muốn đưa dữ liệu đơn hàng thật sang môi trường staging để kiểm thử tính năng thống kê. Tập dữ liệu gồm mã đơn, tên người nhận, số điện thoại, địa chỉ chi tiết, tổng tiền, khóa API của hãng vận chuyển và ngày đặt hàng. Nhóm định mở quyền truy cập staging cho toàn bộ kỹ sư và lưu dữ liệu trong sáu tháng.

Hãy tự trả lời:

1. Mức phân loại của các trường và toàn bộ bản sao là gì? Trường nào kích hoạt mức sàn?
2. Kịch bản rủi ro đáng chú ý nhất là gì, và khả năng xảy ra thay đổi ra sao khi mở quyền cho toàn bộ nhóm?
3. Chức năng thống kê có cần tên, điện thoại, địa chỉ và khóa API thật không?
4. Cách thay thế nào giảm dữ liệu, rủi ro log và chi phí xóa về sau?
5. Khi hết thời hạn thử nghiệm, cần kiểm tra những vị trí dữ liệu nào?

**Đáp án định hướng:**

- Mã đơn, liên hệ, địa chỉ và giao dịch thường cần xem xét ít nhất **L2** trong ngữ cảnh nhận dạng khách hàng. **API key đang dùng là L3**; toàn bộ bản sao chứa khóa phải được bảo vệ theo L3 cho đến khi tách khóa và làm sạch đáng tin cậy.
- Kịch bản phơi lộ thông qua staging, log và tài khoản có quyền rộng có thể làm tăng khả năng xảy ra. Không thể định lượng điểm rủi ro chính xác nếu thiếu thông tin hạ tầng, công cụ và phạm vi truy cập.
- Nếu mục đích chỉ là thống kê, dữ liệu **giả lập** hoặc bảng đã tổng hợp phù hợp có thể đáp ứng kiểm thử; cần tạo bộ dữ liệu kiểm thử tái lập và không chứa secret thật.
- Thu hẹp quyền staging, dùng credential thử nghiệm riêng, áp dụng lọc log, hạn chế sao chép và lập lịch hết hạn ngay từ lúc tạo môi trường.
- Kiểm tra database staging, snapshot, backup, file export, bucket, bộ nhớ đệm, log, báo cáo và pipeline liên quan; ghi nhận việc xóa hoặc thời hạn hết hạn theo quy định đã duyệt.

### Checklist trước khi phê duyệt một tập dữ liệu

- [ ] Đã xác định **owner, mục đích cụ thể, người nhận và nghĩa vụ áp dụng**.
- [ ] Đã kiểm kê các trường, hệ thống nguồn, điểm đến và bản sao.
- [ ] Đã đánh giá tác động lên cá nhân, tổ chức và khả năng tái nhận dạng.
- [ ] Đã chọn nhãn theo tác động và áp dụng các quy tắc nâng mức.
- [ ] Đã mô tả ít nhất một kịch bản lộ, sửa hoặc mất dữ liệu, cùng rủi ro còn lại sau kiểm soát.
- [ ] Đã loại trường không cần thiết, giới hạn chia sẻ và xác định thời hạn lưu giữ.
- [ ] Đã kiểm tra log, backup, dữ liệu test và phương án xóa hoặc khử nhận dạng.
- [ ] Đã ghi người phê duyệt, ngày rà soát, sự kiện cần đánh giá lại và bằng chứng kiểm soát.

**Kết luận học tập:** phân loại theo rủi ro bắt đầu từ *hậu quả của việc xử lý dữ liệu trong ngữ cảnh cụ thể*. Gắn nhãn đúng giúp thiết kế quyền truy cập và bảo vệ theo mức tác động; đánh giá kịch bản rủi ro giúp ưu tiên thực thi. Cả hai chỉ có ý nghĩa khi đi cùng tối thiểu hóa thu thập, kiểm soát chia sẻ, giới hạn lưu giữ và xử lý dữ liệu ở mọi bản sao của vòng đời.
