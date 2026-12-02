# Rò rỉ dữ liệu và xâm phạm quyền riêng tư

> **Chương:** Bảo mật và quyền riêng tư  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Nhận diện sự cố rò rỉ dữ liệu, phân biệt với việc xâm phạm quyền riêng tư, và thiết kế biện pháp phòng ngừa trong toàn bộ vòng đời dữ liệu cá nhân.

Một hệ thống có thể bị tấn công và làm lộ dữ liệu khách hàng. Nhưng ngay cả khi không có tin tặc, hệ thống vẫn có thể xâm phạm quyền riêng tư nếu thu thập quá nhiều thông tin, dùng thông tin sai mục đích hoặc chia sẻ dữ liệu mà người liên quan không được thông báo phù hợp. Vì vậy, bảo vệ dữ liệu cá nhân đòi hỏi đồng thời **an ninh thông tin**, **quản trị việc sử dụng dữ liệu** và **tôn trọng quyền của chủ thể dữ liệu**.

Bài học này nối hai góc nhìn đó với các hoạt động thực tế: xác định mục đích, giảm thu thập, thông báo minh bạch, Privacy by Design, kiểm soát chia sẻ, lưu giữ và xóa dữ liệu, thực hiện quyền của chủ thể dữ liệu, cũng như đánh giá tác động quyền riêng tư.

## 1. Sau bài học, người học có thể

1. Giải thích được thế nào là rò rỉ dữ liệu, sự cố an ninh dữ liệu và xâm phạm quyền riêng tư; xác định các trường hợp giao nhau hoặc khác nhau.
2. Phát hiện các đường dẫn phổ biến làm dữ liệu cá nhân bị lộ hoặc bị sử dụng ngoài kỳ vọng, kể cả qua nhà cung cấp và hệ thống phân tích.
3. Truy vết rủi ro theo vòng đời dữ liệu: thu thập, lưu trữ, sử dụng, chia sẻ, lưu giữ và xóa.
4. Đánh giá sơ bộ mức độ ảnh hưởng đến con người; chọn bước ứng phó ban đầu và biện pháp khắc phục phù hợp.
5. Đưa nguyên tắc Privacy by Design vào thiết kế sản phẩm, quy trình vận hành và đánh giá tác động quyền riêng tư.

## 2. Ba khái niệm cần phân biệt

### 2.1. Dữ liệu cá nhân và khả năng nhận diện

**Dữ liệu cá nhân** là thông tin liên quan đến một người đã được xác định hoặc có thể xác định, trực tiếp hay gián tiếp, tùy định nghĩa của pháp luật áp dụng. Ví dụ gồm tên, email, số điện thoại, mã tài khoản, địa chỉ IP, vị trí, lịch sử mua hàng, hồ sơ sức khỏe và các tập dữ liệu có thể kết hợp để nhận diện một người.

Không nên cho rằng dữ liệu đã an toàn chỉ vì tên đã bị bỏ đi:

- **Dữ liệu định danh trực tiếp:** tên kèm số điện thoại, số giấy tờ, email cá nhân.
- **Dữ liệu có thể liên kết:** mã người dùng, cookie ID, device ID, vị trí hoặc chuỗi giao dịch; có thể nhận diện gián tiếp khi kết hợp nguồn khác.
- **Dữ liệu được giả danh (pseudonymized):** định danh được thay bằng mã, nhưng vẫn có thể liên kết trở lại qua bảng ánh xạ hoặc dữ liệu bổ sung; nhìn chung vẫn cần được bảo vệ như dữ liệu cá nhân.
- **Dữ liệu được ẩn danh thực sự (anonymized):** việc nhận diện lại đã được ngăn chặn một cách hiệu quả, có xét đến phương tiện và bối cảnh thực tế; chỉ xóa cột tên hoặc băm email chưa đủ để khẳng định ẩn danh.

**Nguyên tắc:** Đánh giá khả năng nhận diện trong toàn bộ bối cảnh truy cập, liên kết và suy luận, không chỉ trong một bảng dữ liệu đứng riêng.

### 2.2. Rò rỉ dữ liệu

**Rò rỉ dữ liệu (data leak, data exposure)** là việc dữ liệu bị tiết lộ, phát tán hoặc trở nên truy cập được ngoài phạm vi dự kiến hoặc được phép. Điều này có thể xảy ra do tấn công, cấu hình sai, gửi nhầm, đăng công khai, quyền truy cập quá rộng hoặc hành vi của người nội bộ.

Rò rỉ thường liên quan đến **tính bí mật (confidentiality)**. Khái niệm **sự cố/vi phạm an ninh dữ liệu (data security incident/breach)** có thể rộng hơn, bao gồm cả truy cập trái phép, sửa đổi, mất mát hoặc phá hủy dữ liệu, tùy định nghĩa đang sử dụng. Không phải sự cố nào cũng chứng minh được dữ liệu đã bị bên ngoài tải về; cần phân biệt rõ **có khả năng bị truy cập**, **đã bị truy cập** và **đã được xác nhận bị trích xuất**.

Ví dụ: Một tệp danh sách khách hàng được đưa lên đường dẫn công khai; nhân viên gửi báo cáo chứa số điện thoại cho nhầm người; API trả về hóa đơn của tài khoản khác vì thiếu kiểm tra quyền sở hữu.

### 2.3. Xâm phạm quyền riêng tư

**Xâm phạm quyền riêng tư (privacy violation)** là việc xử lý dữ liệu cá nhân không phù hợp với mục đích, cơ sở cho phép, thông tin đã công bố, quyền và kỳ vọng hợp lý của người liên quan hoặc quy định áp dụng. “Xử lý” bao gồm thu thập, phân tích, sử dụng, liên kết, chia sẻ, lưu giữ và xóa.

Xâm phạm quyền riêng tư **không đòi hỏi dữ liệu phải bị lộ ra công chúng**. Ví dụ: ứng dụng thời tiết yêu cầu lịch sử liên lạc dù không cần cho chức năng chính; doanh nghiệp dùng dữ liệu giao hàng để xây dựng hồ sơ quảng cáo ngoài phạm vi đã thông báo; dữ liệu đã hết mục đích vẫn được giữ vô thời hạn.

Một biện pháp bảo mật kỹ thuật tốt không tự chứng minh rằng hoạt động xử lý là phù hợp về quyền riêng tư. Dữ liệu được mã hóa nhưng thu thập không cần thiết vẫn tạo rủi ro; dữ liệu được giữ kín trong nội bộ nhưng sử dụng sai mục đích vẫn có thể xâm phạm quyền của người liên quan.

### 2.4. So sánh qua các tình huống

| Tình huống | Góc độ bảo mật dữ liệu | Góc độ quyền riêng tư |
| --- | --- | --- |
| Kho lưu trữ sao kê đặt chế độ công khai do cấu hình sai | Có nguy cơ rò rỉ dữ liệu; cần xác minh truy cập thực tế | Có nguy cơ gây hại vì thông tin tài chính vượt khỏi phạm vi được phép |
| Nhân viên có quyền xem hồ sơ nhưng dùng hồ sơ đó để theo dõi người quen | Có thể là lạm dụng quyền nội bộ, vi phạm kiểm soát truy cập theo mục đích | Xâm phạm rõ ràng việc sử dụng thông tin đúng mục đích |
| Ứng dụng bắt buộc cung cấp vị trí chính xác để đọc tin tức | Không nhất thiết có sự cố bảo mật | Có thể vi phạm nguyên tắc tối thiểu hóa và tính tương xứng |
| Nhà cung cấp phân tích nhận email khách hàng qua SDK mà sản phẩm không công bố phù hợp | Dữ liệu có thể được truyền qua kết nối mã hóa và không có tấn công | Vẫn có nguy cơ chia sẻ trái mục đích hoặc thiếu minh bạch/cơ sở xử lý |
| Máy tính chứa dữ liệu được mã hóa bị thất lạc, khóa được bảo vệ riêng | Sự cố mất thiết bị; mức phơi lộ tùy cơ chế mã hóa và tình trạng khóa | Cần đánh giá rủi ro thực tế, không mặc định mọi dữ liệu đã bị đọc |
| Email thông báo gửi đến nhiều khách hàng ở trường “To” thay cho “Bcc” | Địa chỉ email của các người nhận bị lộ cho nhau | Đồng thời có nguy cơ xâm phạm quyền riêng tư |

**Cách ghi nhận đúng:** Có thể một sự kiện thuộc cả hai nhóm, chỉ một nhóm, hoặc mới là tín hiệu nghi ngờ. Không gán nhãn “đã rò rỉ” khi bằng chứng mới xác nhận “đã công khai trong một khoảng thời gian”.

## 3. Dữ liệu bị lộ hoặc bị sử dụng sai như thế nào?

### 3.1. Điểm rò rỉ thường gặp

| Đường đi | Biểu hiện thực tế | Kiểm soát quan trọng |
| --- | --- | --- |
| API và ứng dụng | API trả bản ghi theo ID nhưng không kiểm tra người gọi có quyền xem bản ghi đó | Kiểm tra ủy quyền theo từng đối tượng, kiểm thử truy cập chéo tài khoản |
| Cấu hình hạ tầng | Bucket, bản sao lưu, dashboard, cơ sở dữ liệu thử nghiệm được truy cập từ Internet | Mặc định đóng, kiểm tra cấu hình, phân vùng mạng và quyền tối thiểu |
| Nhật ký và quan sát hệ thống | Token, thông tin định danh, nội dung biểu mẫu xuất hiện trong log, trace hoặc công cụ theo dõi lỗi | Chỉ ghi trường cần thiết, che dữ liệu, phân quyền và đặt hạn lưu giữ |
| Chia sẻ thủ công | Gửi nhầm email, tệp mở quyền “bất kỳ ai có liên kết”, đính kèm sai danh sách | Xác nhận người nhận, chia sẻ có thời hạn, phân quyền đúng mục đích |
| Tài khoản và quyền nội bộ | Nhân viên cũ còn quyền, tài khoản dịch vụ quá rộng, dùng chung mật khẩu | Quản lý vòng đời quyền, MFA, rà soát truy cập và nhật ký kiểm toán |
| Bên thứ ba | SDK, nền tảng hỗ trợ, nhà cung cấp vận chuyển hoặc AI nhận dữ liệu vượt nhu cầu | Kiểm kê bên nhận, hợp đồng và đánh giá nhà cung cấp, kiểm soát trường dữ liệu |
| Môi trường phát triển | Đưa dữ liệu thật vào test, chụp màn hình có thông tin cá nhân, đưa secret vào kho mã nguồn | Dữ liệu thử tổng hợp, tách môi trường, rà quét secret và hạn chế xuất dữ liệu |
| Bản sao và dữ liệu tồn đọng | Tệp export, cache và bản sao lưu giữ lâu hơn dữ liệu gốc | Kiểm kê bản sao, chính sách lưu giữ và xóa có khả năng kiểm chứng |

Lỗ hổng ở đây không chỉ là “mở cửa cho người lạ”. Quyền nội bộ hợp lệ có thể bị dùng sai; nhà cung cấp có thể được cấp dữ liệu quá rộng; dữ liệu đã chia sẻ có thể tiếp tục tồn tại ở nhiều bản sao. Do đó, kiểm soát kỹ thuật phải gắn với **mục đích sử dụng** và **trách nhiệm quản lý dữ liệu**.

### 3.2. Rủi ro suy luận và tái nhận diện

Một tập dữ liệu không chứa tên vẫn có thể bộc lộ thông tin riêng tư khi:

1. Kết hợp vị trí và thời gian để suy ra nơi ở hoặc nơi làm việc.
2. Liên kết cookie ID, mã khách hàng và lịch sử mua hàng để dựng hồ sơ hành vi.
3. Cho phép truy vấn số liệu theo các nhóm quá nhỏ, khiến thông tin về một người có thể bị suy ra.
4. Công bố tập “ẩn danh” mà vẫn còn khóa liên kết hoặc thuộc tính hiếm.

Ví dụ, báo cáo “mức chi tiêu trung bình của nhóm chỉ có một nhân viên trong phòng ban” trên thực tế có thể tiết lộ chi tiêu của chính người đó. Cần xem cả **rủi ro từ truy vấn, kết hợp và suy luận**, không chỉ nội dung từng ô dữ liệu.

## 4. Bảo vệ quyền riêng tư theo vòng đời dữ liệu

Rủi ro xuất hiện từ trước khi dữ liệu được thu thập và kéo dài sau khi tính năng ngừng hoạt động. Mỗi giai đoạn cần có quyết định cụ thể.

| Giai đoạn | Câu hỏi cần trả lời | Biện pháp điển hình |
| --- | --- | --- |
| **Xác định mục đích** | Tại sao cần dữ liệu? Có mục đích rõ ràng, hợp lệ và được truyền đạt phù hợp không? | Lập bản đồ mục đích → trường dữ liệu → nghiệp vụ; xác định trách nhiệm và cơ sở xử lý phù hợp |
| **Thu thập** | Có thật sự cần từng trường không? Người dùng có được biết và có quyền lựa chọn phù hợp không? | Tối thiểu hóa; dùng độ chính xác thấp hơn; thông báo dễ hiểu; thiết kế lựa chọn phù hợp |
| **Lưu trữ** | Ai được truy cập? Dữ liệu và khóa mã hóa nằm ở đâu? | Phân loại, mã hóa phù hợp, quản lý khóa, quyền tối thiểu, phân vùng hệ thống |
| **Sử dụng và phân tích** | Việc sử dụng có nằm trong mục đích ban đầu? Có suy luận ra thông tin nhạy cảm không? | Giới hạn truy vấn, kiểm toán truy cập, dùng dữ liệu tổng hợp, đánh giá mục đích mới |
| **Chia sẻ** | Chia sẻ cho ai, để làm gì, những trường nào, trong bao lâu? | Kiểm tra bên nhận, giới hạn trường, thỏa thuận xử lý, kiểm soát chuyển tiếp và thu hồi |
| **Lưu giữ** | Khi nào không còn cần thiết? Có nghĩa vụ lưu giữ cụ thể không? | Lịch lưu giữ theo loại dữ liệu/mục đích; tự động rà soát, xóa hoặc ẩn danh khi phù hợp |
| **Xóa và kết thúc xử lý** | Bản sao, log, cache, nhà cung cấp, bản sao lưu được xử lý ra sao? | Quy trình xóa có thể kiểm chứng, yêu cầu xóa ở bên nhận, kiểm soát chu kỳ backup và khôi phục |

Hai nguyên tắc thường xuyên bị bỏ sót:

- **Thu thập ít từ đầu giúp giảm thiệt hại về sau.** Mã hóa không loại bỏ rủi ro từ việc lưu dữ liệu không cần thiết.
- **Xóa phải tính đến toàn bộ hệ sinh thái.** Xóa một dòng trong cơ sở dữ liệu chính không tự xóa tệp export, bản sao ở nhà cung cấp, cache và backup. Với backup không cho phép xóa tức thì từng bản ghi, cần có thời hạn loại bỏ, kiểm soát truy cập và cách áp dụng lại yêu cầu xóa sau khôi phục, phù hợp nghĩa vụ liên quan.

### 4.1. Luồng ra quyết định trước khi thêm một trường dữ liệu

~~~mermaid
flowchart TD
    A[Đề xuất thu thập một trường mới] --> B{Có mục đích cụ thể và phù hợp?}
    B -- Không --> X[Không thu thập]
    B -- Có --> C{Có cách ít xâm lấn hơn?}
    C -- Có --> D[Chọn dữ liệu ít hơn hoặc tổng hợp]
    C -- Không --> E[Xác định cơ sở xử lý và thông báo]
    D --> E
    E --> F[Giới hạn người truy cập và bên nhận]
    F --> G[Đặt thời hạn lưu giữ và cơ chế xóa]
    G --> H[Đánh giá rủi ro, kiểm thử, triển khai]
~~~

Sơ đồ trên là một quy trình thiết kế tham khảo. Quyết định cụ thể vẫn phải xét mục đích, loại dữ liệu, người liên quan, pháp luật áp dụng và chính sách của tổ chức.

## 5. Nhận diện và đánh giá mức độ nghiêm trọng của sự cố

Một cảnh báo “tệp có thể truy cập công khai” chưa trả lời được tất cả các câu hỏi quan trọng. Khi tiếp nhận tín hiệu, nhóm phụ trách cần phân biệt **bằng chứng**, **khả năng** và **giả định**.

### 5.1. Xác lập sự thật tối thiểu

- **Dữ liệu gì?** Danh sách trường, độ nhạy cảm, định danh trực tiếp/gián tiếp; có token, mật khẩu hay thông tin tài chính, sức khỏe không?
- **Ai bị ảnh hưởng?** Số lượng hồ sơ, số người ước tính, có trẻ em hoặc nhóm dễ bị tổn thương không?
- **Sự kiện diễn ra khi nào và bao lâu?** Thời điểm bắt đầu khả dĩ, phát hiện, chặn truy cập; độ tin cậy của mốc thời gian.
- **Ai có thể truy cập?** Công khai trên Internet, chỉ một người nhận nhầm, một nhà cung cấp đã định danh hay một nhân viên có quyền?
- **Có bằng chứng truy cập hoặc sao chép không?** Access log, audit log, xác nhận của người nhận, dấu vết download; đồng thời ghi nhận giới hạn của log.
- **Có thể giảm thiểu tác hại không?** Thu hồi link, vô hiệu hóa token, yêu cầu xóa, đổi khóa, bảo vệ tài khoản liên quan.
- **Người liên quan có nguy cơ gì?** Mạo danh, lừa đảo, phân biệt đối xử, mất an toàn cá nhân, tổn thất tài chính, tổn hại danh tiếng.

### 5.2. Ma trận đánh giá sơ bộ

| Nhân tố | Mức rủi ro thường thấp hơn | Mức rủi ro thường cao hơn |
| --- | --- | --- |
| Loại dữ liệu | Thông tin ít nhạy cảm, khó liên hệ đến cá nhân | Dữ liệu tài chính, sức khỏe, định danh nhạy cảm, thông tin đăng nhập |
| Khả năng nhận diện | Dữ liệu tổng hợp đủ lớn, khó suy ra cá nhân | Có định danh trực tiếp hoặc có thể liên kết dễ dàng |
| Phạm vi tiếp cận | Một bên nhận xác định và có thể xác minh đã xóa | Công khai, nhiều bản sao hoặc không kiểm soát được người nhận |
| Bằng chứng phơi lộ | Không có dấu vết truy cập, có kiểm soát hữu hiệu | Có xác nhận truy cập, download, lạm dụng hoặc khai thác |
| Quy mô và hoàn cảnh | Ít người, ít tác động trong bối cảnh sử dụng | Nhiều người, người dễ tổn thương, nguy cơ ảnh hưởng nghiêm trọng |
| Khả năng khắc phục | Có thể thu hồi quyền, xoay vòng bí mật kịp thời | Dữ liệu không thể thu hồi, được phát tán rộng hoặc có khả năng tái sử dụng |

Đây là **khung định tính để ưu tiên ứng phó**, không phải công thức tự động kết luận nghĩa vụ thông báo. Không được đánh đồng “chưa thấy lượt tải trong log” với “chắc chắn không ai đã truy cập”: log có thể thiếu, bị giới hạn thời gian lưu hoặc không ghi đủ sự kiện.

## 6. Ứng phó khi phát hiện rò rỉ hoặc xâm phạm quyền riêng tư

Phản ứng phải vừa làm giảm tổn hại, vừa bảo toàn sự thật để đánh giá và khắc phục.

1. **Tiếp nhận và mở hồ sơ sự cố.** Ghi nguồn phát hiện, thời điểm, hệ thống, người phụ trách, trạng thái xác minh; đưa nhóm an ninh, kỹ thuật, phụ trách quyền riêng tư/pháp chế và chủ sản phẩm vào đúng quy trình nội bộ.
2. **Khoanh vùng và chặn nguy cơ tiếp diễn.** Ví dụ: tắt liên kết công khai, sửa cấu hình, thu hồi quyền, vô hiệu hóa token, tạm dừng luồng chuyển dữ liệu hoặc SDK đang gửi dữ liệu quá mức. Cân nhắc tác động vận hành trước khi thực hiện biện pháp gián đoạn lớn.
3. **Giữ chứng cứ và điều tra phạm vi.** Lưu cấu hình liên quan, bản ghi kiểm toán, thời điểm thay đổi, dấu vết yêu cầu và các mốc diễn biến với quyền truy cập hạn chế. Không xóa log hoặc tự ý thay đổi chứng cứ để “dọn sạch”.
4. **Đánh giá ảnh hưởng đến cá nhân.** Xác định loại dữ liệu, số người, thời gian, khả năng truy cập, mức độ nhạy cảm, thiệt hại có thể xảy ra và biện pháp giảm thiểu đã thực hiện. Nêu rõ điều gì đã xác nhận và điều gì còn chưa biết.
5. **Quyết định thông báo và hỗ trợ.** Phối hợp bộ phận có trách nhiệm đánh giá việc thông báo cho cơ quan có thẩm quyền, đối tác, khách hàng và chủ thể dữ liệu theo quy định và hợp đồng áp dụng. Nội dung cần chính xác, kịp thời theo nghĩa vụ liên quan, mô tả tác động và hành động bảo vệ thực tế; tránh khẳng định tuyệt đối khi chưa đủ chứng cứ.
6. **Khắc phục nguyên nhân gốc và ngăn tái diễn.** Sửa lỗi phân quyền/luồng dữ liệu, rà soát bản sao, cập nhật biện pháp phát hiện, bổ sung kiểm thử và người sở hữu kiểm soát. Kiểm chứng hiệu quả trước khi đóng sự cố.

Với hành vi xử lý sai mục đích nhưng chưa có dấu hiệu rò rỉ, quy trình vẫn cần dừng hoặc điều chỉnh cách xử lý, làm rõ cơ sở và phạm vi sử dụng, xem xét dữ liệu đã gửi đến bên thứ ba, khắc phục thông báo/thiết lập lựa chọn và đánh giá quyền của người liên quan.

**Lưu ý về nghĩa vụ pháp lý:** Mốc thời gian báo cáo, điều kiện thông báo, định nghĩa sự cố và quyền của cá nhân có thể khác nhau theo pháp luật, loại dữ liệu, hợp đồng và khu vực. Không tự áp dụng một thời hạn chung cho mọi sự cố; cần kiểm tra quy định có hiệu lực trong bối cảnh cụ thể.

## 7. Privacy by Design: giảm rủi ro từ khi thiết kế

**Privacy by Design** là đưa yêu cầu quyền riêng tư vào quyết định kiến trúc, sản phẩm và quy trình ngay từ đầu, đồng thời kiểm tra lại khi mục đích hoặc cách xử lý thay đổi. Các biện pháp cần kết hợp, không có một công cụ đơn lẻ giải quyết được toàn bộ vấn đề.

### 7.1. Bắt đầu bằng sơ đồ luồng dữ liệu

Với mỗi tính năng, mô tả tối thiểu:

- Nguồn dữ liệu, loại thông tin và mục đích cụ thể.
- Hệ thống nhận và xử lý; nhân sự/nhóm được phép truy cập.
- Nơi lưu, bản sao phát sinh và luồng gửi sang đối tác/nhà cung cấp.
- Cơ sở xử lý, nội dung thông báo, lựa chọn và quyền của chủ thể dữ liệu cần hỗ trợ theo quy định áp dụng.
- Thời gian lưu giữ, phương thức xóa và cách xác minh yêu cầu đã được thực hiện.

Ví dụ với tính năng **giao hàng**, địa chỉ nhận hàng phục vụ giao đơn; nếu nhóm phân tích muốn gửi địa chỉ chính xác sang nền tảng quảng cáo, phải có đánh giá mục đích mới. Việc có sẵn dữ liệu trong hệ thống không đồng nghĩa được phép tái sử dụng cho mọi mục tiêu.

### 7.2. Giảm dữ liệu và hạn chế quyền

Biện pháp phòng ngừa có thể triển khai trực tiếp trong thiết kế:

1. Chỉ thu thập trường phục vụ chức năng đã xác định; tránh trường “để dành sau này”.
2. Đặt cấu hình riêng tư làm mặc định phù hợp; yêu cầu lựa chọn bổ sung khi thật sự cần.
3. Phân quyền đến mức đối tượng và hành động, không chỉ kiểm tra đã đăng nhập.
4. Dùng dữ liệu tổng hợp hoặc đã giảm độ chính xác nếu vẫn đáp ứng nhu cầu; không coi giả danh là ẩn danh.
5. Mã hóa phù hợp khi truyền và lưu; bảo vệ khóa, token, bản sao lưu và nhật ký.
6. Giới hạn trường gửi cho dịch vụ bên ngoài và kiểm chứng cấu hình SDK/telemetry thực tế.
7. Đặt cơ chế hết hạn, thu hồi, xóa và kiểm toán trước khi dữ liệu đi vào sản xuất.

### 7.3. Ví dụ kỹ thuật: ghi nhận số liệu mà không thu thập thừa

Giả sử nhóm sản phẩm muốn biết bao nhiêu lượt đăng ký thành công mỗi ngày. Một cách làm nhiều rủi ro là đẩy toàn bộ biểu mẫu đăng ký (họ tên, email, số điện thoại, mật khẩu hoặc mã phiên) vào sự kiện phân tích. Mục đích đo số lượt không cần các trường đó.

~~~ts
// Ví dụ minh họa: event chỉ chứa dữ liệu tối thiểu cho số liệu tổng hợp.
type SignupMetric = {
  date: string; // YYYY-MM-DD theo kỳ báo cáo đã thống nhất
  result: "success" | "failure";
};

function toSignupMetric(
  reportDate: string,
  succeeded: boolean
): SignupMetric {
  return {
    date: reportDate,
    result: succeeded ? "success" : "failure"
  };
}

// Không truyền form đăng ký, email, số điện thoại hay access token.
// Áp dụng giới hạn quyền xem, thời gian lưu và kiểm tra dữ liệu
// thực tế được SDK gửi đi, kể cả các trường SDK tự bổ sung.
~~~

Ví dụ chỉ minh họa **giảm dữ liệu trong payload**; hệ thống triển khai còn phải xét metadata tự thu thập như IP, device ID, cookie và cấu hình công cụ phân tích. Nếu không cần theo dõi hành trình từng cá nhân, nên tổng hợp ở máy chủ và chỉ lưu số đếm theo ngày.

### 7.4. Quyền của chủ thể dữ liệu phải có đường đi kỹ thuật

Tùy quy định áp dụng, cá nhân có thể có quyền được thông tin, truy cập, chỉnh sửa, xóa, phản đối/hạn chế xử lý, rút lại sự đồng ý hoặc nhận/chuyển dữ liệu. Thiết kế cần trả lời:

- Cá nhân xác thực và gửi yêu cầu như thế nào?
- Hệ thống tìm được các bản sao, bản ghi và bên nhận dữ liệu có liên quan không?
- Ai quyết định các ngoại lệ hoặc nghĩa vụ phải giữ lại một phần dữ liệu?
- Có theo dõi được hạn xử lý, kết quả và bằng chứng hoàn tất không?
- Sau khi xóa hoặc rút lựa chọn, tác vụ chạy nền, backup khôi phục hay công cụ bên thứ ba có vô tình tái tạo dữ liệu không?

Không nên hứa “xóa ngay mọi nơi” khi thực tế còn phụ thuộc backup, nghĩa vụ lưu giữ hay đối tác. Cần mô tả cách xử lý chính xác và thực hiện trong phạm vi nghĩa vụ áp dụng.

### 7.5. Khi nào cần đánh giá tác động quyền riêng tư?

**Đánh giá tác động quyền riêng tư (Privacy Impact Assessment – PIA; trong một số khung pháp lý là DPIA)** giúp kiểm tra mức cần thiết, tính tương xứng và rủi ro đối với cá nhân trước khi triển khai hoặc khi thay đổi đáng kể. Những tình huống đáng cân nhắc đánh giá sâu gồm theo dõi hành vi quy mô lớn, xử lý dữ liệu nhạy cảm, liên kết nhiều nguồn, tự động đưa ra quyết định ảnh hưởng đáng kể và chuyển dữ liệu cho bên thứ ba với mô hình phức tạp.

Một bản đánh giá hữu ích nên có: mục đích; sơ đồ luồng dữ liệu; nhóm chủ thể; danh mục dữ liệu; bên nhận và địa điểm xử lý; cơ sở xử lý; đánh giá nhu cầu và phương án ít xâm lấn hơn; kịch bản gây hại; kiểm soát và rủi ro còn lại; người phê duyệt; thời điểm rà soát. PIA/DPIA không phải giấy chứng nhận rằng sản phẩm đã an toàn mãi mãi.

## 8. Hai tình huống thực hành

### Tình huống A — Đường dẫn xuất dữ liệu khách hàng bị mở công khai

Một hệ thống chăm sóc khách hàng tạo tệp CSV cho nhóm hỗ trợ. Nhân viên lưu tệp lên kho chia sẻ và dùng liên kết “ai có link đều xem được”. Sau vài ngày, nhóm kỹ thuật phát hiện công cụ tìm kiếm đã lập chỉ mục đường dẫn; tệp có email, số điện thoại và lịch sử yêu cầu hỗ trợ.

**Nhận định:** Đây là tình huống có nguy cơ rò rỉ dữ liệu vì phạm vi truy cập vượt người nhận được phép. Đồng thời có rủi ro xâm phạm quyền riêng tư vì dữ liệu cá nhân có thể tới người ngoài. Việc được lập chỉ mục không tự chứng minh tệp đã bị bao nhiêu người tải xuống.

**Cách xử lý hợp lý:**

1. Ngay lập tức giới hạn quyền truy cập, thu hồi link và rà soát tệp hoặc bản sao tương tự.
2. Giữ audit log, cấu hình chia sẻ, lịch sử tải nếu có và thời gian khả dĩ tệp đã công khai.
3. Xác định các trường trong CSV, người bị ảnh hưởng, dữ liệu nhạy cảm và dấu hiệu sử dụng trái phép.
4. Đánh giá nghĩa vụ thông báo, hỗ trợ và hành động giảm thiểu; liên hệ nhà cung cấp/công cụ tìm kiếm qua quy trình phù hợp khi cần gỡ bản sao được lập chỉ mục.
5. Chuyển việc xuất CSV sang kho có xác thực, cấp quyền theo nhóm, liên kết có thời hạn và chính sách tự xóa; kiểm tra định kỳ các tệp export tồn đọng.

**Bài học:** Mã hóa dữ liệu trong cơ sở dữ liệu gốc không bảo vệ được tệp CSV đã được xuất ra và chia sẻ công khai. Quản lý bản sao và quyền của người nhận là một phần của bảo vệ dữ liệu.

### Tình huống B — Không bị hack nhưng vẫn sử dụng dữ liệu sai mục đích

Một ứng dụng thương mại điện tử yêu cầu vị trí chính xác để hiển thị ưu đãi. Vị trí được gửi tự động đến SDK phân tích của bên thứ ba, kết hợp với mã thiết bị để phân loại khách hàng. Thông báo hiện có chỉ mô tả việc dùng địa chỉ để giao hàng; tính năng xem sản phẩm vẫn chạy được nếu không có vị trí chính xác.

**Nhận định:** Chưa có bằng chứng về rò rỉ do tấn công, nhưng có dấu hiệu thu thập vượt nhu cầu, thiếu minh bạch về mục đích mới và chia sẻ dữ liệu không được kiểm soát phù hợp. Kết nối HTTPS và một máy chủ không có lỗ hổng không giải quyết những vấn đề đó.

**Cách xử lý hợp lý:**

1. Tạm dừng luồng gửi vị trí không cần thiết và kiểm kê dữ liệu SDK đã nhận, thời gian lưu cùng mục đích xử lý.
2. Đánh giá sự cần thiết và cơ sở xử lý; xem có thể dùng vị trí gần đúng hoặc nhập thủ công khu vực hay không.
3. Cập nhật nội dung thông báo và cơ chế lựa chọn phù hợp; yêu cầu bên nhận xử lý dữ liệu đã gửi theo kết quả đánh giá.
4. Thiết kế lại telemetry để mặc định không chuyển vị trí chính xác, kiểm thử gói tin thực tế và đánh giá tác động khi cần.

**Bài học:** Dữ liệu được bảo vệ khỏi người lạ vẫn có thể bị xử lý sai kỳ vọng của chính người đã cung cấp dữ liệu.

## 9. Danh sách kiểm tra trước khi phát hành một tính năng

| Câu hỏi kiểm tra | Bằng chứng cần có |
| --- | --- |
| Từng trường dữ liệu có mục đích rõ ràng và cần thiết không? | Bảng ánh xạ mục đích – trường – thời hạn |
| Người dùng được thông tin và có lựa chọn phù hợp không? | Nội dung thông báo, luồng giao diện, hành vi khi từ chối |
| API và tệp xuất có kiểm tra đúng quyền theo từng đối tượng không? | Kết quả kiểm thử truy cập chéo tài khoản, chính sách quyền |
| Log, SDK, analytics và AI tích hợp có gửi dữ liệu dư thừa không? | Kiểm tra payload thực tế, cấu hình công cụ và chính sách lưu |
| Dữ liệu sang bên thứ ba có được kiểm kê và giới hạn không? | Danh sách bên nhận, mục đích, hợp đồng/đánh giá phù hợp |
| Có cách xử lý yêu cầu truy cập, chỉnh sửa hoặc xóa không? | Luồng nghiệp vụ, người phụ trách và kết quả kiểm thử |
| Tệp export, cache và backup có vòng đời rõ ràng không? | Lịch hết hạn, cơ chế thu hồi và kế hoạch xử lý khi khôi phục |
| Tính năng có rủi ro cao cần PIA/DPIA hay xem xét bổ sung không? | Biên bản đánh giá, rủi ro còn lại và quyết định xử lý |
| Nếu phát hiện sự cố, ai tiếp nhận và phản ứng thế nào? | Quy trình ứng phó, kênh báo cáo, vai trò và diễn tập phù hợp |

Danh sách này giúp phát hiện lỗ hổng trong thiết kế và vận hành; nó cần được áp dụng cùng chính sách nội bộ và yêu cầu pháp luật thực tế.

## 10. Những nhầm lẫn phổ biến cần tránh

- **“Không bị hack tức là không có vấn đề riêng tư.”** Sai: việc thu thập hoặc tái sử dụng ngoài mục đích có thể xâm phạm quyền riêng tư mà không có tấn công.
- **“Đã mã hóa nên không thể có rò rỉ.”** Sai: khóa bị lộ, dữ liệu giải mã ở ứng dụng hoặc tệp xuất công khai đều có thể tạo phơi lộ.
- **“Đã thay tên bằng mã thì dữ liệu đã ẩn danh.”** Sai: mã ổn định hoặc dữ liệu phụ trợ có thể cho phép liên kết và nhận diện lại.
- **“Tài khoản có quyền xem thì được dùng cho mọi việc.”** Sai: cần xét quyền theo vai trò, đối tượng và mục đích nghiệp vụ.
- **“Xóa ở bảng chính là xóa xong.”** Sai: cần xét bản sao, dịch vụ bên thứ ba, log, cache, backup và nghĩa vụ lưu giữ.
- **“Chưa thấy download trong log nghĩa là không ai xem.”** Sai: không có bằng chứng không đồng nghĩa có bằng chứng chắc chắn không truy cập.
- **“Chỉ nhóm an ninh thông tin chịu trách nhiệm.”** Sai: quản lý sản phẩm, kỹ thuật, vận hành, mua sắm, pháp chế và đầu mối quyền riêng tư đều tham gia bảo vệ dữ liệu trong phạm vi công việc.

## Kết luận

Rò rỉ dữ liệu thường là **vượt khỏi phạm vi truy cập được cho phép**; xâm phạm quyền riêng tư là vấn đề rộng hơn về **thu thập và xử lý dữ liệu có phù hợp mục đích, tính minh bạch và quyền của cá nhân hay không**. Hai vấn đề có thể xảy ra đồng thời nhưng cần được phân tích riêng để xác định đúng nguyên nhân, tác hại và trách nhiệm.

Thực hành hiệu quả bắt đầu trước khi xảy ra sự cố: xác định mục đích, thu thập ít, kiểm soát mọi đường chia sẻ, giới hạn thời gian lưu giữ, hỗ trợ quyền của chủ thể dữ liệu và đánh giá tác động khi có rủi ro đáng kể. Khi có dấu hiệu bất thường, hãy khoanh vùng, giữ chứng cứ, đánh giá ảnh hưởng đến con người và khắc phục nguyên nhân gốc; mọi kết luận và nghĩa vụ thông báo cần dựa trên bằng chứng cùng quy định áp dụng.
