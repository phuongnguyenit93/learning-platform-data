# Quyền riêng tư, thu thập tối thiểu và vòng đời dữ liệu cá nhân

Trong khoa học máy tính, chương trình biến dữ liệu thành kết quả: ứng dụng nhận đầu vào, thuật toán xử lý, cơ sở dữ liệu lưu trạng thái, còn mạng truyền thông tin giữa các hệ thống. Khi dữ liệu liên quan đến con người, mỗi quyết định kỹ thuật cũng có thể ảnh hưởng đến quyền riêng tư của họ. Một hệ thống chạy đúng chức năng vẫn có thể gây hại nếu thu thập quá nhiều, dùng dữ liệu sai mục đích hoặc giữ dữ liệu sau khi không còn cần thiết.

Bài học thuộc chủ đề **Trách nhiệm nghề nghiệp** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Mục tiêu là áp dụng tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và hiểu biết về hệ điều hành, mạng, cơ sở dữ liệu để thiết kế cách xử lý dữ liệu cá nhân có trách nhiệm trong những chương trình thực tế.

Sau bài học, người học có thể:

- Nhận diện dữ liệu cá nhân, kể cả dữ liệu gián tiếp định danh và dữ liệu suy luận.
- Phân biệt quyền riêng tư, an toàn thông tin, giả danh hóa và ẩn danh hóa.
- Quyết định nên thu thập thông tin nào, chi tiết đến đâu và giữ trong bao lâu.
- Vẽ luồng dữ liệu và theo dõi dữ liệu qua toàn bộ vòng đời, kể cả bản sao, nhật ký và đối tác.
- Đề xuất biện pháp kỹ thuật, quy trình và cách kiểm tra việc tuân thủ cam kết với người dùng.

## 1. Quyền riêng tư bắt đầu từ việc hiểu dữ liệu

**Dữ liệu cá nhân** là thông tin liên quan đến một người đã được xác định hoặc có thể được xác định, trực tiếp hay gián tiếp. Không phải chỉ họ tên và số định danh mới là dữ liệu cá nhân. Khả năng liên kết nhiều mẩu thông tin với cùng một người cũng có thể khiến một tập dữ liệu trở nên định danh được.

| Nhóm dữ liệu | Ví dụ | Lưu ý khi đánh giá |
| --- | --- | --- |
| Định danh trực tiếp | Họ tên, email cá nhân, số điện thoại, mã định danh công dân | Thường dễ liên hệ đến một người cụ thể. |
| Định danh gián tiếp | Địa chỉ IP, mã thiết bị, cookie, mã tài khoản, lịch sử đăng nhập | Có thể định danh khi kết hợp với dữ liệu hoặc quyền truy cập khác. |
| Hành vi và bối cảnh | Bài đã học, thời gian hoạt động, từ khóa tìm kiếm, lịch sử vị trí | Có thể tiết lộ thói quen và mối quan tâm ngoài mục đích ban đầu. |
| Suy luận từ thuật toán | Dự đoán độ tuổi, sở thích, mức độ thành thạo, nguy cơ bỏ học | Dù là giá trị dự đoán, kết quả vẫn có thể gắn với cá nhân và ảnh hưởng đến họ. |
| Thông tin nhạy cảm | Dữ liệu sức khỏe, sinh trắc học, tín ngưỡng và các nhóm được pháp luật bảo vệ tùy nơi | Có thể gây hậu quả lớn nếu lộ lọt hoặc sử dụng sai; thường cần bảo vệ chặt chẽ hơn. |

**Ví dụ:** một bản ghi chỉ chứa “đã hoàn thành 17 bài lúc 02:15” chưa chắc trực tiếp cho biết người học là ai. Nhưng nếu kết hợp với mã thiết bị, lịch sử đăng nhập và thời gian truy cập, hệ thống có thể xác định người đó. Vì vậy, không nên đánh giá mức độ riêng tư chỉ bằng cách xem một cột dữ liệu đứng riêng.

Cần phân biệt các khái niệm:

- **Quyền riêng tư (privacy):** phạm vi người dùng có thể hiểu, kiểm soát và kỳ vọng hợp lý về việc thông tin của họ được thu thập, sử dụng, chia sẻ, lưu giữ như thế nào.
- **An toàn thông tin (security):** các biện pháp bảo vệ tính bí mật, toàn vẹn và sẵn có của hệ thống và dữ liệu. Một hệ thống mã hóa tốt nhưng tùy tiện dùng dữ liệu học tập để quảng cáo vẫn có vấn đề về quyền riêng tư.
- **Giả danh hóa (pseudonymization):** thay thông tin định danh bằng mã hoặc bí danh và giữ thông tin liên kết riêng. Dữ liệu vẫn có thể gắn lại với cá nhân, vì vậy không mặc nhiên trở thành dữ liệu ẩn danh.
- **Ẩn danh hóa (anonymization):** biến đổi để không còn khả năng nhận diện một cá nhân bằng các cách thức hợp lý có thể được sử dụng trong bối cảnh cụ thể. Việc xóa cột họ tên chưa đủ để khẳng định ẩn danh.
- **Bảo vệ dữ liệu:** phối hợp chính sách, trách nhiệm, kỹ thuật, quy trình và giám sát trong toàn bộ vòng đời dữ liệu.

Một hệ thống cần cả quyền riêng tư lẫn an toàn thông tin. Quyền riêng tư giúp trả lời **“Có nên xử lý dữ liệu này để làm việc đó không?”**; an toàn thông tin giúp trả lời **“Nếu cần xử lý, phải bảo vệ nó bằng cách nào?”**

## 2. Nguyên tắc xử lý dữ liệu có trách nhiệm

Các hệ thống pháp luật có quy định và thuật ngữ khác nhau; khi làm sản phẩm thực tế phải kiểm tra quy định áp dụng. Tuy nhiên, một số nguyên tắc thiết kế được thừa nhận rộng rãi và có thể dùng ngay từ lúc phân tích yêu cầu:

1. **Mục đích rõ ràng:** nói được lý do cụ thể của mỗi nhóm dữ liệu. “Có thể hữu ích trong tương lai” không phải là mục đích đủ rõ.
2. **Minh bạch và phù hợp căn cứ xử lý:** giải thích dễ hiểu dữ liệu được dùng ra sao và xác định căn cứ xử lý phù hợp với bối cảnh. Sự đồng ý có thể cần trong một số trường hợp, nhưng không phải là căn cứ duy nhất trong mọi hệ thống.
3. **Thu thập và sử dụng tối thiểu:** chỉ xử lý thông tin phù hợp, cần thiết cho mục đích đã xác định; tránh tái sử dụng cho mục đích mới khi chưa đánh giá và đáp ứng điều kiện tương ứng.
4. **Độ chính xác:** cho phép sửa sai và hạn chế quyết định gây hại từ dữ liệu cũ hoặc suy luận không chắc chắn.
5. **Giới hạn thời gian lưu:** đặt tiêu chí hoặc thời hạn giữ dữ liệu; khi hết nhu cầu và không có nghĩa vụ giữ lại, phải xóa hoặc ẩn danh hóa thực chất.
6. **Bảo mật và phân quyền:** chỉ những người, dịch vụ và hệ thống cần thiết mới được truy cập; theo dõi việc sử dụng và kiểm soát truyền nhận.
7. **Giải trình được:** có người chịu trách nhiệm, chính sách lưu giữ, sơ đồ luồng dữ liệu và bằng chứng kiểm tra hoạt động của các kiểm soát.

Điểm quan trọng là những nguyên tắc này chi phối **thiết kế dữ liệu, thuật toán và vận hành**, chứ không chỉ nội dung của một trang chính sách quyền riêng tư.

## 3. Thu thập tối thiểu: đủ để giải bài toán, không hơn

Khi mô tả bài toán, lập trình viên thường bắt đầu bằng đầu vào và đầu ra mong muốn. Với dữ liệu cá nhân, phải bổ sung ràng buộc: **đâu là lượng thông tin nhỏ nhất đủ để tạo ra đầu ra cần thiết?**

Thu thập tối thiểu có nhiều chiều:

| Chiều tối thiểu | Câu hỏi thiết kế | Ví dụ |
| --- | --- | --- |
| Trường dữ liệu | Có thực sự cần từng thuộc tính không? | Gửi thông báo học tập cần địa chỉ liên hệ phù hợp, không cần địa chỉ nhà. |
| Số lượng bản ghi | Có cần lưu mọi sự kiện không? | Để hiển thị tiến độ, lưu trạng thái hoàn thành thay vì toàn bộ thao tác chuột. |
| Độ chính xác | Có cần mức chi tiết đó không? | Thống kê theo ngày thay vì lưu chính xác từng giây, nếu mục đích chỉ là xu hướng ngày. |
| Phạm vi người dùng | Có cần thu từ tất cả mọi người không? | Chỉ thu dữ liệu phục vụ tính năng nâng cao khi người học thực sự bật tính năng đó. |
| Thời gian | Cần giữ bao lâu? | Nhật ký xử lý lỗi có kỳ hạn khác với tiến độ học mà tài khoản đang sử dụng. |
| Quyền truy cập | Ai cần xem dạng gốc? | Bộ phận thống kê nhận số liệu tổng hợp thay vì danh sách định danh từng người học. |

Có thể dùng quy trình ra quyết định sau cho **từng trường dữ liệu**:

1. Viết mục đích cụ thể và kết quả cần tạo ra.
2. Kiểm tra có thể đạt kết quả **mà không thu trường đó** hay không.
3. Nếu phải thu, xem có thể tính ngay trên thiết bị, dùng giá trị suy ra ít nhạy cảm hơn, giảm độ chi tiết hoặc chỉ lưu kết quả tổng hợp không.
4. Xác định người truy cập, nơi truyền tới, thời hạn giữ và cách xóa.
5. Thử tình huống dữ liệu bị kết hợp với thông tin khác, bị lộ hoặc được dùng ngoài dự kiến. Nếu hậu quả không tương xứng với lợi ích, thiết kế lại.

**Ví dụ:** tính năng gợi ý bài luyện tập dựa trên kiến thức đã hoàn thành có thể cần danh sách chủ đề và mức độ thành thạo. Nó không tự nhiên cần ngày sinh chính xác, danh bạ điện thoại, tọa độ GPS hay lịch sử duyệt web. Nếu mô hình chỉ yêu cầu tỷ lệ làm đúng theo chủ đề, nên cân nhắc lưu tỷ lệ đó thay vì giữ vô hạn mọi lần trả lời.

Thu thập ít không có nghĩa là bỏ những dữ liệu thực sự cần cho an toàn, chống gian lận, tính đúng của chương trình hay nghĩa vụ pháp lý. Những nhu cầu đó phải được chứng minh, giới hạn rõ phạm vi và thời gian, thay vì trở thành lý do mặc định để lưu tất cả.

## 4. Vẽ luồng dữ liệu trước khi viết chức năng

Một trường nhập liệu trên giao diện thường đi qua nhiều thành phần. Dữ liệu có thể xuất hiện trong cơ sở dữ liệu chính, bộ nhớ đệm, nhật ký API, công cụ phân tích, hệ thống sao lưu và dịch vụ bên ngoài.

~~~mermaid
flowchart LR
    U["Người học"] --> UI["Giao diện / ứng dụng"]
    UI --> API["Máy chủ API"]
    API --> DB["Cơ sở dữ liệu"]
    API --> LOG["Nhật ký vận hành"]
    API --> ANA["Thống kê / phân tích"]
    DB --> BAK["Bản sao lưu"]
    API --> EXT["Dịch vụ bên thứ ba (nếu có)"]
~~~

Đối với **mỗi nút và mỗi mũi tên** trong sơ đồ, cần trả lời:

- Dữ liệu nào đi qua: định danh, nội dung học tập, mã phiên, token, IP, hay dữ liệu suy luận?
- Mục đích là gì; việc chuyển tiếp có thực sự cần thiết không?
- Thành phần nào có quyền đọc, sửa, xuất hoặc kết hợp dữ liệu?
- Dữ liệu có đi ra ngoài thiết bị, tổ chức, khu vực lưu trữ hoặc nhà cung cấp ban đầu không?
- Có tạo thêm bản sao trong hàng đợi, bộ nhớ đệm, nhật ký lỗi hoặc báo cáo không?
- Làm sao thực thi yêu cầu sửa hoặc xóa với cả các bản sao và kết quả phái sinh?

Một lỗi thường gặp là **chỉ kiểm tra bảng người dùng** mà quên rằng cùng địa chỉ email có thể nằm trong log, nội dung lỗi, dữ liệu xuất tệp và bản sao lưu. Khi đó nút “Xóa tài khoản” có thể chỉ xóa một bản ghi, còn nhiều bản sao vẫn tồn tại.

Sơ đồ luồng dữ liệu còn giúp xác định **ranh giới tin cậy**. Thiết bị người học, dịch vụ nội bộ và dịch vụ bên thứ ba không có cùng quyền hoặc điều kiện bảo vệ. Mỗi lần dữ liệu vượt ranh giới phải có mục đích, cơ chế xác thực, phân quyền và kiểm soát truyền tải tương ứng.

## 5. Vòng đời dữ liệu cá nhân

Vòng đời không chỉ gồm “thu thập → lưu → xóa”. Dữ liệu thường được biến đổi, nhân bản, gửi cho dịch vụ khác và đưa vào quyết định. Mỗi giai đoạn có trách nhiệm riêng.

| Giai đoạn | Câu hỏi cần giải quyết | Biện pháp kỹ thuật hoặc vận hành |
| --- | --- | --- |
| **1. Lập kế hoạch** | Mục đích, căn cứ xử lý, đầu vào tối thiểu, người chịu trách nhiệm? | Lập danh mục dữ liệu; phân loại mức độ nhạy cảm; đánh giá rủi ro. |
| **2. Thu thập** | Người dùng có hiểu mình cung cấp gì và vì sao không? | Trường nhập tối thiểu; thông báo đúng thời điểm; kiểm tra hợp lệ; lựa chọn phù hợp khi cần. |
| **3. Truyền tải** | Dữ liệu đi tới đâu và qua những trung gian nào? | Mã hóa kênh truyền; xác thực; tránh truyền tham số nhạy cảm qua URL hoặc hệ thống không cần thiết. |
| **4. Lưu trữ** | Dữ liệu được lưu ở đâu, dưới dạng nào, ai có quyền truy cập? | Phân quyền tối thiểu; mã hóa phù hợp; quản lý khóa, bản sao, cấu hình cơ sở dữ liệu. |
| **5. Sử dụng và suy luận** | Thuật toán có dùng đúng mục đích; kết quả có tạo rủi ro mới? | Kiểm soát quyền; giới hạn truy vấn; xem xét thiên lệch, khả năng tái định danh và hệ quả của suy luận. |
| **6. Chia sẻ** | Có đối tác hoặc dịch vụ phụ trợ nào nhận dữ liệu? | Đánh giá nhà cung cấp; ràng buộc mục đích, quyền truy cập, bảo vệ, lưu giữ và xóa. |
| **7. Lưu giữ và sao lưu** | Khi nào dữ liệu hết cần thiết; bản sao có tồn tại quá hạn? | Chính sách lưu giữ theo loại dữ liệu; tự động hết hạn; quản lý sao lưu và ngoại lệ có căn cứ. |
| **8. Xóa hoặc ẩn danh hóa** | Có thể thực hiện yêu cầu trên mọi nơi dữ liệu tồn tại không? | Xóa dữ liệu hoạt động; xử lý bản sao, cache, báo cáo và bên thứ ba; xác minh kết quả. |

### 5.1. Lưu giữ cần có điểm kết thúc

Mỗi nhóm dữ liệu nên có **quy tắc lưu giữ**, gồm mục đích, điều kiện bắt đầu tính thời hạn, thời hạn hoặc tiêu chí kết thúc, phương án xóa và ngoại lệ hợp lệ. Ví dụ, tiến độ học tập có thể cần tồn tại khi tài khoản đang hoạt động; log chẩn đoán chỉ cần tồn tại trong khoảng phục vụ điều tra sự cố; hóa đơn có thể có yêu cầu lưu riêng theo pháp luật áp dụng. Không nên áp một số ngày giống nhau cho tất cả dữ liệu.

Những nơi dễ bị bỏ sót gồm bản sao lưu tự động, kho phân tích, hệ thống giám sát, tập dữ liệu kiểm thử, bản xuất CSV, hàng đợi sự kiện và dữ liệu do nhà cung cấp bên ngoài giữ. Một tập dữ liệu dùng để huấn luyện mô hình cũng cần đánh giá nguồn gốc, mục đích và tác động đến quyền riêng tư; không thể mặc định rằng xóa bản ghi gốc sẽ loại bỏ mọi ảnh hưởng của nó lên mô hình.

### 5.2. Xóa dữ liệu là một quy trình xuyên hệ thống

Phân biệt ba thao tác:

- **Ẩn khỏi giao diện:** người dùng không nhìn thấy nữa, nhưng dữ liệu có thể vẫn còn nguyên.
- **Xóa mềm:** đánh dấu một bản ghi đã xóa để ứng dụng ngừng sử dụng; đây chưa phải là xóa hết dữ liệu.
- **Xóa thực tế hoặc ẩn danh hóa đủ mức:** xử lý dữ liệu theo quy tắc đã định trong các hệ thống liên quan, bao gồm kế hoạch cho bản sao lưu và bên nhận dữ liệu.

Một quy trình xóa tài khoản có thể gồm:

1. Xác minh người yêu cầu có quyền đối với tài khoản và xác định phạm vi dữ liệu cần xử lý.
2. Ngừng các hoạt động phát sinh dữ liệu mới; thu hồi phiên hoặc token khi phù hợp.
3. Tra cứu danh mục nơi lưu dữ liệu: bảng chính, bảng liên kết, tệp, cache, log, kho phân tích và nhà cung cấp.
4. Xóa hoặc ẩn danh hóa dữ liệu không còn căn cứ giữ; nếu có nghĩa vụ lưu một phần, tách phần đó, hạn chế quyền dùng và ghi rõ lý do, thời hạn.
5. Đưa yêu cầu đến các hệ thống liên quan, bảo đảm công việc bất đồng bộ được theo dõi đến khi hoàn tất.
6. Xử lý bản sao lưu theo lịch lưu giữ đã công bố và có biện pháp tránh đưa dữ liệu đã xóa trở lại khi khôi phục từ backup.
7. Ghi nhận kết quả bằng dữ liệu kiểm toán tối thiểu, xác minh hành vi và thông báo phù hợp với chính sách áp dụng.

**Không nên cam kết “xóa ngay khỏi mọi bản sao”** nếu kiến trúc sao lưu hoặc đối tác chưa cho phép. Cam kết đối với người dùng phải phản ánh quy trình có thể thực thi và được kiểm chứng.

## 6. Ví dụ xuyên suốt: nền tảng học khoa học máy tính

Giả sử một nền tảng cung cấp bài học về thuật toán, cấu trúc dữ liệu, cơ sở dữ liệu, hệ điều hành và mạng máy tính. Người học tạo tài khoản, làm bài trắc nghiệm và xem tiến độ. Hãy thiết kế việc lưu dữ liệu từ **mục đích học tập** thay vì thu thập mọi thông tin có thể có.

| Tính năng / mục đích | Thông tin có thể đủ dùng | Thông tin nên tránh nếu không chứng minh được nhu cầu |
| --- | --- | --- |
| Tài khoản và đăng nhập | Mã tài khoản ngẫu nhiên; thông tin xác thực thích hợp; email nếu dùng đăng nhập hoặc khôi phục tài khoản qua email | Địa chỉ nhà, số định danh, danh bạ, ngày sinh chính xác chỉ để mở tài khoản học |
| Tiến độ bài học | Mã người học, mã bài học, trạng thái hoàn thành, thời điểm cần thiết | Lưu toàn bộ chuyển động chuột hoặc ảnh màn hình để tính tỷ lệ hoàn thành |
| Chấm bài và phản hồi | Mã bài, câu trả lời cần chấm, điểm và nhận xét liên quan đến chức năng | Tự động lưu vĩnh viễn mọi bản nháp hoặc dữ liệu ngoài phạm vi bài làm |
| Gợi ý ôn tập | Chủ đề đã hoàn thành, điểm tổng hợp, mức thành thạo theo chủ đề | Tọa độ chính xác, dữ liệu từ ứng dụng khác hoặc thông tin nhạy cảm không liên quan |
| Chẩn đoán lỗi | Mã yêu cầu, loại lỗi, mốc thời gian, mã thành phần cần điều tra | Ghi nguyên body HTTP chứa mật khẩu, token, bài làm hoặc thông tin cá nhân |
| Báo cáo số người hoàn thành | Số đếm và tỷ lệ theo khóa học, cân nhắc ngưỡng nhóm đủ lớn | Xuất danh sách tên người học cho bên chỉ cần số tổng hợp |

Bảng trên là **đánh giá thiết kế minh họa**. Dữ liệu tối thiểu thực tế thay đổi theo tính năng, điều kiện truy cập, tuổi người dùng, quy định áp dụng và mục đích cụ thể. Một dữ liệu cần thiết để chấm bài có thể không cần giữ sau khi đã tạo kết quả và hết thời hạn giải quyết khiếu nại.

### 6.1. Chọn cấu trúc dữ liệu phù hợp

Nếu yêu cầu duy nhất là hiển thị mỗi bài đã bắt đầu hay hoàn thành, có thể dùng một bảng tiến độ gọn như sau (ví dụ cú pháp PostgreSQL):

~~~sql
CREATE TABLE learning_progress (
    learner_id UUID NOT NULL,
    lesson_id TEXT NOT NULL,
    completion_state TEXT NOT NULL
        CHECK (completion_state IN ('started', 'completed')),
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (learner_id, lesson_id)
);
~~~

Thiết kế này **không cần** chứa vị trí, địa chỉ IP, mã thiết bị hay từng lần nhấp chuột. Khóa chính kép giúp tránh ghi trùng tiến độ cùng người học và bài học. Tuy nhiên, mã người học vẫn là dữ liệu có thể liên kết về người thật: truy vấn và API phải kiểm tra quyền truy cập của tài khoản đã xác thực, giới hạn dữ liệu trả về và đưa bảng vào quy trình xóa. Cấu trúc bảng tối giản tự nó chưa bảo đảm riêng tư.

Nếu tính năng mới cần phát hiện phần kiến thức chưa nắm, có thể bổ sung **số câu đúng và tổng số câu theo chủ đề**, thay vì vội ghi lại từng thao tác. Mọi phần mở rộng cần quay lại câu hỏi về mục đích, lượng dữ liệu và thời hạn lưu.

### 6.2. Kiểm soát dữ liệu bị ghi vào nhật ký

Một kiểu ghi log rủi ro là sao chép toàn bộ yêu cầu từ người dùng, vì nó có thể vô tình mang theo email, mật khẩu, mã xác thực hoặc nội dung bài làm. Hệ thống nên ghi có cấu trúc các trường thật sự phục vụ chẩn đoán:

~~~python
# Mã minh họa: request_id là mã yêu cầu nội bộ, không chứa bí mật.
def log_quiz_submission(logger, request_id, quiz_id, passed):
    logger.info(
        "quiz_submitted",
        extra={
            "request_id": request_id,
            "quiz_id": quiz_id,
            "passed": passed,
        },
    )
~~~

Ngay cả **request_id** vẫn có thể nối với bản ghi chứa danh tính ở nơi khác, nên log phải có quyền truy cập và thời gian lưu giới hạn. Không nên coi việc không ghi họ tên là đã tự động ẩn danh hóa. Cần kiểm tra cả công cụ ghi lỗi, reverse proxy và dịch vụ theo dõi hiệu năng, bởi chúng có thể thu thập dữ liệu ngoài đoạn mã ứng dụng.

### 6.3. Kịch bản yêu cầu xóa

Người học yêu cầu đóng tài khoản. Thiết kế phù hợp cần tra ra tiến độ trong **learning_progress**, bảng tài khoản, tệp bài làm nếu có, bộ nhớ đệm, dữ liệu thống kê có định danh và dịch vụ nhận thông tin người học. Nền tảng phải thực thi quy tắc xóa tương ứng, kiểm soát phần phải giữ theo nghĩa vụ hợp lệ và tránh phục hồi dữ liệu đã xóa từ các bản sao cũ.

Chỉ thực thi câu lệnh xóa trên **learning_progress** chưa chứng minh hoàn thành yêu cầu, bởi dữ liệu cá nhân có thể tồn tại ngoài bảng này.

## 7. Các kỹ thuật bảo vệ quyền riêng tư khi triển khai

**Ở giao diện và API:**

- Thiết kế trường nhập tối thiểu, tách rõ trường bắt buộc và tùy chọn, giải thích mục đích tại điểm thu thập.
- Kiểm tra hợp lệ tại máy chủ; từ chối các trường thừa nếu API không sử dụng, tránh việc client tự ý đẩy thêm dữ liệu.
- Không đặt token, mật khẩu hoặc thông tin nhạy cảm trong URL, thông báo lỗi công khai hoặc công cụ giám sát không phù hợp.
- Cung cấp cách xem, chỉnh sửa, xuất hoặc yêu cầu xóa dữ liệu khi pháp luật, chính sách và sản phẩm yêu cầu.

**Ở hệ thống lưu trữ và xử lý:**

- Dùng kênh truyền được bảo vệ, mã hóa dữ liệu lưu trữ khi phù hợp và quản lý khóa riêng với dữ liệu; mã hóa **không thay thế** việc giới hạn mục đích hay thời gian lưu.
- Áp dụng nguyên tắc quyền tối thiểu đối với người vận hành, tài khoản dịch vụ và API; kiểm tra quyền ở mỗi yêu cầu truy cập dữ liệu của người dùng.
- Phân vùng dữ liệu và giới hạn xuất hàng loạt; giám sát các lần truy cập bất thường nhưng tránh biến log giám sát thành kho dữ liệu cá nhân không giới hạn.
- Bảo vệ mật khẩu bằng cơ chế băm mật khẩu chuyên dụng có salt như Argon2id hoặc bcrypt theo cấu hình phù hợp. Không dùng băm nhanh thông thường để lưu mật khẩu; cũng không coi băm email bằng SHA đơn thuần là ẩn danh vì địa chỉ email dễ bị đoán và đối chiếu.
- Ưu tiên tổng hợp, giảm độ chi tiết hoặc xử lý trên thiết bị khi đáp ứng chức năng. Với các tập thống kê nhỏ, vẫn cần cân nhắc khả năng suy ngược thành viên của nhóm.
- Quản lý dữ liệu kiểm thử: dùng dữ liệu tổng hợp hoặc dữ liệu đã xử lý phù hợp; không sao chép cơ sở dữ liệu thật sang môi trường phát triển thiếu bảo vệ.

**Ở quy trình vận hành:**

- Có người phụ trách mỗi tập dữ liệu và lịch kiểm tra định kỳ chính sách lưu giữ.
- Đánh giá các SDK, công cụ phân tích, nền tảng gửi email và nhà cung cấp có khả năng nhận dữ liệu.
- Chuẩn bị phương án phát hiện, khoanh vùng và xử lý sự cố; thông báo theo nghĩa vụ áp dụng nếu xảy ra vi phạm.
- Dùng kiểm thử và giám sát để xác nhận các tuyên bố về xóa, thời hạn log, quyền truy cập và hạn chế thu thập được thực thi thật.

## 8. Những đánh đổi cần có lý do rõ ràng

**Cá nhân hóa và quyền riêng tư.** Gợi ý luyện tập có thể chính xác hơn khi mô hình biết nhiều hành vi, nhưng việc lưu mọi sự kiện thường tăng nguy cơ suy luận và lộ lọt. Hãy thử số liệu theo chủ đề, thống kê gần đây hoặc tính toán cục bộ trước khi yêu cầu lịch sử chi tiết.

**Phát hiện gian lận và theo dõi người dùng.** Một hệ thống có thể cần tín hiệu kỹ thuật để chống tấn công, nhưng điều đó không đồng nghĩa được dùng cùng mã thiết bị để lập hồ sơ quảng cáo. Nên tách mục đích, giới hạn người truy cập và đặt thời gian lưu theo nhu cầu bảo vệ.

**Xóa và nghĩa vụ lưu giữ.** Yêu cầu xóa có thể gặp dữ liệu phải giữ theo quy định, chẳng hạn một số hồ sơ giao dịch. Cách xử lý là xác định căn cứ, giữ đúng phần cần thiết trong thời hạn phù hợp, hạn chế sử dụng và xóa khi hết nghĩa vụ.

**Độ chính xác của suy luận.** Một thuật toán đoán người học “yếu” từ số lần làm sai có thể không phản ánh năng lực thực, đặc biệt nếu dữ liệu thiếu ngữ cảnh. Khi suy luận ảnh hưởng đến quyền lợi hoặc trải nghiệm, cần đánh giá sai số, khả năng sửa và cách giải thích kết quả cho người dùng.

Vì vậy, kỹ sư có trách nhiệm phải đặt câu hỏi về **lợi ích, mức độ cần thiết, hậu quả và khả năng kiểm chứng** của mỗi quyết định xử lý dữ liệu.

## 9. Bài tập tình huống: thiết kế lại tính năng “Lộ trình học thông minh”

Nhóm phát triển đề xuất rằng để gợi ý bài luyện tập, ứng dụng sẽ bắt buộc người học cung cấp ngày sinh đầy đủ, vị trí GPS chính xác và quyền đọc danh bạ. Ứng dụng cũng sẽ lưu lịch sử từng cú nhấp chuột vô thời hạn.

**Phân tích theo phương pháp giải bài toán:**

1. **Đầu ra mong muốn:** danh sách bài học tiếp theo phù hợp với kiến thức hiện tại.
2. **Đầu vào liên quan:** bài đã hoàn thành, kết quả luyện tập theo chủ đề, mục tiêu học do người dùng chọn.
3. **Trường không chứng minh được tính cần thiết:** GPS, danh bạ và ngày sinh chính xác trong mục đích gợi ý bài học thông thường.
4. **Biểu diễn tối thiểu hơn:** giữ mã chủ đề, mức độ thành thạo và thời điểm cập nhật cần thiết; tổng hợp các lần luyện tập thành kết quả, không lưu vô hạn toàn bộ sự kiện.
5. **Vòng đời:** thông báo về dữ liệu dùng để gợi ý; đặt chính sách thời hạn; hỗ trợ chỉnh sửa mục tiêu, tắt tính năng và xử lý dữ liệu liên quan theo yêu cầu hợp lệ.
6. **Đo hiệu quả:** so sánh chất lượng gợi ý với phương án dùng dữ liệu ít hơn; chỉ cân nhắc thu thêm trường khi chỉ ra lợi ích và bảo vệ tương xứng.

**Kết quả mong đợi:** chức năng gợi ý vẫn giải quyết đúng bài toán bằng nguồn dữ liệu gắn với việc học, trong khi giảm số điểm có thể lộ lọt và chi phí quản trị vòng đời.

### Câu hỏi tự kiểm tra

**Câu 1.** Đã thay email bằng mã ngẫu nhiên thì tập dữ liệu chắc chắn ẩn danh chưa?

**Đáp án:** Chưa. Nếu hệ thống vẫn giữ bảng nối mã với tài khoản, hoặc dữ liệu còn có thể định danh gián tiếp khi kết hợp thông tin khác, đó vẫn có thể là dữ liệu cá nhân; trường hợp này thường là giả danh hóa.

**Câu 2.** Mã hóa toàn bộ cơ sở dữ liệu có cho phép lưu dữ liệu cá nhân vô thời hạn không?

**Đáp án:** Không. Mã hóa hỗ trợ bảo mật, còn tính cần thiết, mục đích và thời gian lưu là những yêu cầu riêng.

**Câu 3.** Nút “Xóa tài khoản” biến bản ghi thành trạng thái **deleted = true** đã hoàn tất việc xóa chưa?

**Đáp án:** Chưa. Đó là xóa mềm; cần kiểm tra nơi lưu dữ liệu khác, nghĩa vụ giữ lại hợp lệ, thời hạn bản sao lưu và kết quả xử lý thực tế.

**Câu 4.** Báo cáo chỉ có tổng số người học mỗi khu vực thì luôn không có rủi ro riêng tư?

**Đáp án:** Không hẳn. Nếu một khu vực chỉ có một người hoặc báo cáo có nhiều bộ lọc chồng lấp, người xem có thể suy ra thông tin về cá nhân. Cần cân nhắc ngưỡng nhóm, làm tròn, gộp nhóm hoặc biện pháp thống kê phù hợp.

## 10. Checklist dùng khi review thiết kế hoặc pull request

- [ ] Mỗi trường dữ liệu có mục đích rõ, phù hợp tính năng và căn cứ xử lý.
- [ ] Đã thử loại bỏ trường thừa, giảm độ chi tiết, tổng hợp hoặc xử lý cục bộ.
- [ ] Đã mô tả dữ liệu qua client, API, database, cache, log, backup, analytics và nhà cung cấp.
- [ ] Quyền truy cập, biện pháp bảo vệ và giới hạn xuất dữ liệu được kiểm tra.
- [ ] Có tiêu chí lưu giữ, cơ chế hết hạn và giải pháp cho bản sao, dữ liệu phái sinh.
- [ ] Các yêu cầu truy cập, chỉnh sửa và xóa phù hợp có quy trình và cách xác minh.
- [ ] Không để dữ liệu cá nhân không cần thiết trong log, URL, thông báo lỗi hoặc bộ dữ liệu test.
- [ ] Tài liệu giải thích cho người dùng khớp với hành vi thực tế của chương trình.
- [ ] Đã đánh giá hậu quả khi dữ liệu bị lộ, bị kết hợp, bị dùng sai mục đích hoặc suy luận sai.

**Ghi nhớ:** Trách nhiệm nghề nghiệp không kết thúc khi chương trình trả đúng kết quả. Một lời giải tốt trong khoa học máy tính còn phải chọn đầu vào phù hợp, giới hạn dữ liệu trung gian, kiểm soát các hệ thống lưu và truyền thông tin, đồng thời bảo đảm dữ liệu cá nhân có vòng đời rõ ràng từ lúc thu thập đến khi kết thúc mục đích sử dụng.
