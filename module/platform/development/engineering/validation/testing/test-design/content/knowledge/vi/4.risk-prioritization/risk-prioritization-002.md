# Ưu tiên nghiệp vụ quan trọng, dữ liệu nhạy cảm và điểm tích hợp

## Mục tiêu

Không phải mọi chức năng, dữ liệu hay điểm kết nối đều có mức độ rủi ro như nhau. Một lỗi ở bước xác nhận thanh toán có thể làm sai lệch tiền hoặc tạo giao dịch trùng; lỗi ở chức năng tìm kiếm có thể chỉ làm kết quả hiển thị chậm; lỗi phân quyền có thể làm lộ dữ liệu của người khác. Khi thời gian kiểm thử có giới hạn, nhóm cần xác định khu vực nào có hậu quả lớn nhất nếu xảy ra lỗi và phân bổ công sức kiểm thử tương ứng.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, ưu tiên theo rủi ro là cách lựa chọn và sắp xếp test condition dựa trên tác động nghiệp vụ, độ nhạy cảm của dữ liệu, khả năng xảy ra lỗi và mức độ phụ thuộc giữa các thành phần. Cách làm này giúp tăng độ bao phủ có ý nghĩa: các luồng quan trọng, dữ liệu cần bảo vệ và điểm tích hợp dễ gây sự cố được kiểm tra đủ sâu, có căn cứ và có thể truy vết về yêu cầu.

Bài học tập trung vào ba nhóm cần được đánh giá cùng nhau: nghiệp vụ quan trọng, dữ liệu nhạy cảm và điểm tích hợp. Một chức năng có thể không phức tạp về giao diện nhưng vẫn có rủi ro cao vì xử lý thông tin định danh, cập nhật số dư hoặc gọi một dịch vụ bên ngoài quyết định kết quả giao dịch.

## 1. Hiểu đúng rủi ro trong thiết kế kiểm thử

Rủi ro kiểm thử mô tả khả năng một lỗi trong sản phẩm gây ra hậu quả không mong muốn. Khi đánh giá, cần nêu rõ:

- **Tài sản hoặc hành vi cần bảo vệ:** giao dịch, hồ sơ, quyền truy cập, dữ liệu, dịch vụ hoặc cam kết nghiệp vụ.
- **Tình huống lỗi:** điều gì có thể sai, trong điều kiện nào và tại điểm nào của luồng.
- **Hậu quả:** ai bị ảnh hưởng, ảnh hưởng đến tiền, dữ liệu, hoạt động hay nghĩa vụ nào.
- **Khả năng xảy ra:** điều kiện nào khiến lỗi dễ xuất hiện, chẳng hạn logic phức tạp, thay đổi thường xuyên hoặc phụ thuộc không ổn định.
- **Khả năng phát hiện và phục hồi:** lỗi có được nhận ra kịp thời không, có thể sửa hoặc đảo ngược tác động không.

Không nên đánh giá rủi ro chỉ bằng số lượng lỗi từng gặp. Một lỗi hiếm nhưng có thể gây mất dữ liệu nghiêm trọng vẫn có thể cần ưu tiên cao. Ngược lại, một lỗi thường gặp nhưng chỉ gây bất tiện nhỏ có thể được xử lý sau những rủi ro có hậu quả lớn hơn.

### 1.1. Phân biệt rủi ro sản phẩm và rủi ro dự án

**Rủi ro sản phẩm** liên quan đến khả năng hệ thống hoạt động sai hoặc gây tổn hại khi được sử dụng. Ví dụ: người dùng không có quyền vẫn xem được hồ sơ, số tiền bị tính hai lần hoặc dữ liệu đồng bộ không chính xác.

**Rủi ro dự án** liên quan đến khả năng nhóm không hoàn thành công việc kiểm thử đúng kế hoạch. Ví dụ: môi trường tích hợp chưa sẵn sàng, dữ liệu kiểm thử khó tạo hoặc phụ thuộc chưa cấp quyền truy cập.

Hai nhóm có liên hệ nhưng cần được ghi nhận riêng. Rủi ro dự án có thể làm tăng rủi ro sản phẩm nếu khiến một luồng quan trọng chưa được kiểm tra. Tuy nhiên, việc thiếu môi trường kiểm thử không tự nó chứng minh sản phẩm có lỗi; đó là giới hạn bằng chứng cần được báo cáo.

### 1.2. Đánh giá theo kịch bản lỗi

Thay vì gắn một nhãn “rủi ro cao” cho cả chức năng, hãy mô tả các kịch bản lỗi cụ thể. Ví dụ, với chức năng chuyển tiền:

| Kịch bản lỗi | Hậu quả có thể xảy ra | Điểm cần kiểm tra |
|---|---|---|
| Số tiền bị tính sai | Người dùng chuyển thiếu hoặc thừa tiền | Quy tắc tính tiền, độ chính xác và giá trị biên |
| Yêu cầu được xử lý hai lần | Tài khoản bị trừ tiền lặp | Idempotency, gửi lại sau timeout và xử lý yêu cầu trùng |
| Kiểm tra quyền không đúng | Người dùng thao tác trên tài khoản không thuộc quyền | Xác thực, phân quyền và kiểm tra quyền ở phía máy chủ |
| Phản hồi từ đối tác đến trễ | Giao diện hiển thị trạng thái không nhất quán | Timeout, trạng thái chờ, đối soát và cập nhật kết quả |
| Nhật ký chứa dữ liệu bí mật | Thông tin nhạy cảm bị lộ qua log | Che dữ liệu, quyền truy cập log và nội dung ghi nhận |

Mỗi kịch bản dẫn đến một hoặc nhiều test condition có đầu vào, kết quả kỳ vọng và bằng chứng xác minh được.

## 2. Ba nhóm trọng tâm để xếp ưu tiên

### 2.1. Nghiệp vụ quan trọng

Nghiệp vụ quan trọng là hoạt động mà lỗi có thể ảnh hưởng đáng kể đến mục tiêu kinh doanh, khách hàng hoặc nghĩa vụ vận hành. Tùy sản phẩm, nhóm này có thể gồm:

- Đăng nhập, xác thực, khôi phục tài khoản và quản lý quyền.
- Thanh toán, hoàn tiền, tính phí, số dư và đối soát.
- Tạo, sửa, phê duyệt hoặc hủy giao dịch quan trọng.
- Đặt chỗ, giữ tồn kho, phân bổ tài nguyên hoặc xử lý đơn hàng.
- Quy trình phê duyệt, báo cáo bắt buộc và hoạt động có thời hạn.
- Các chức năng thiết yếu mà khi gián đoạn sẽ ngăn người dùng hoàn thành công việc chính.

Đánh giá mức quan trọng bằng cách hỏi: lỗi ảnh hưởng bao nhiêu người hoặc giao dịch; giá trị và thời gian bị ảnh hưởng là bao nhiêu; có làm gián đoạn hoạt động cốt lõi không; có thể đảo ngược hoặc khắc phục không; có nghĩa vụ hợp đồng, pháp lý hoặc kiểm soát nội bộ nào liên quan không?

Không mặc định một chức năng có nhiều người dùng luôn quan trọng hơn chức năng ít người dùng. Một luồng quản trị hiếm khi dùng vẫn có thể có tác động lớn nếu nó kiểm soát quyền truy cập hoặc phê duyệt giao dịch giá trị cao.

### 2.2. Dữ liệu nhạy cảm

Dữ liệu nhạy cảm là dữ liệu cần được kiểm soát chặt về truy cập, sử dụng, lưu trữ, truyền tải và thời gian lưu giữ. Phạm vi cụ thể phụ thuộc sản phẩm, hợp đồng và quy định áp dụng. Ví dụ có thể gồm:

- Thông tin định danh và liên hệ của cá nhân.
- Thông tin tài khoản, thông tin xác thực và bí mật truy cập.
- Dữ liệu thanh toán hoặc dữ liệu tài chính.
- Hồ sơ riêng tư, dữ liệu nội bộ hoặc dữ liệu kinh doanh chưa công bố.
- Dữ liệu được phân loại hạn chế theo chính sách của tổ chức.

Khi thiết kế kiểm thử, không chỉ kiểm tra dữ liệu có được lưu đúng hay không. Cần xem xét toàn bộ vòng đời:

1. **Thu thập:** chỉ nhận trường dữ liệu cần thiết và kiểm tra đầu vào.
2. **Truy cập:** đúng người, đúng vai trò và đúng phạm vi bản ghi được phép xem hoặc sửa.
3. **Truyền tải:** dữ liệu được gửi đến đúng thành phần và được bảo vệ theo yêu cầu.
4. **Hiển thị:** giao diện chỉ hiển thị phần người dùng có quyền xem; dữ liệu cần che được che đúng quy tắc.
5. **Lưu trữ:** dữ liệu được ghi đúng nơi, đúng quyền và đúng thời hạn.
6. **Ghi log và xuất dữ liệu:** không để lộ bí mật trong log, thông báo lỗi, tệp xuất hoặc bằng chứng kiểm thử.
7. **Sửa, xóa và hết hạn:** thao tác tuân thủ chính sách lưu giữ và quyền của người dùng.

Một lỗi phân quyền có thể ảnh hưởng nhiều bản ghi dù chức năng chỉ có một màn hình. Vì vậy, hãy kiểm tra quyền theo vai trò, chủ sở hữu dữ liệu, phạm vi tổ chức hoặc quan hệ chia sẻ nếu những yếu tố này được yêu cầu.

### 2.3. Điểm tích hợp

Điểm tích hợp là nơi SUT trao đổi dữ liệu hoặc điều phối hành vi với một hệ thống khác. Đây thường là nơi có khác biệt về giao thức, mô hình dữ liệu, thời gian xử lý, độ sẵn sàng hoặc quyền kiểm soát.

Các điểm tích hợp đáng chú ý gồm:

| Điểm tích hợp | Rủi ro điển hình | Kiểm thử nên xem xét |
|---|---|---|
| API nội bộ | Sai hợp đồng, sai kiểu dữ liệu hoặc thay đổi phiên bản | Trường bắt buộc, phản hồi, mã lỗi, tương thích phiên bản |
| Cổng thanh toán | Timeout, kết quả chưa xác định, giao dịch trùng | Gửi lại, idempotency, callback, hoàn tiền và đối soát |
| Nhà cung cấp định danh | Token hết hạn, sai quyền hoặc gián đoạn | Xác thực, từ chối truy cập, làm mới token theo hợp đồng |
| Dịch vụ thông báo | Gửi trễ, gửi lặp hoặc không gửi được | Xác nhận tiếp nhận, thử lại, trạng thái cuối và xử lý lỗi |
| Kho dữ liệu | Ghi một phần, xung đột cập nhật hoặc dữ liệu cũ | Ràng buộc, tính nhất quán, giao dịch và khôi phục |
| Hàng đợi sự kiện | Mất, trùng hoặc xử lý sai thứ tự thông điệp | Giao nhận, xử lý lặp, thứ tự và thông điệp lỗi |
| Hệ thống đối tác | Giới hạn tần suất, dữ liệu không ổn định hoặc bảo trì | Rate limit, timeout, phản hồi bất thường và cơ chế dự phòng |

Đánh giá điểm tích hợp dựa trên mức quan trọng của luồng đi qua nó, số thành phần phụ thuộc, độ phức tạp hợp đồng, tần suất thay đổi, khả năng quan sát và cách phục hồi khi lỗi. Một API được gọi thường xuyên nhưng chỉ cung cấp dữ liệu công khai có thể ít rủi ro hơn một API ít được gọi nhưng cho phép phê duyệt giao dịch.

## 3. Phương pháp đánh giá và xếp hạng rủi ro

### 3.1. Xác định các yếu tố đánh giá

Một cách thực dụng là đánh giá ít nhất hai yếu tố: **mức độ tác động** và **khả năng xảy ra**. Có thể bổ sung khả năng phát hiện, mức độ khó phục hồi hoặc phạm vi ảnh hưởng nếu dự án cần phân biệt các trường hợp có cùng điểm số.

| Yếu tố | Câu hỏi gợi ý |
|---|---|
| Tác động nghiệp vụ | Lỗi có ảnh hưởng đến tiền, giao dịch, hoạt động cốt lõi hoặc cam kết với khách hàng không? |
| Tác động dữ liệu | Có thể làm lộ, sửa sai, mất hoặc truy cập trái phép dữ liệu không? |
| Khả năng xảy ra | Logic có phức tạp, thay đổi thường xuyên, đầu vào đa dạng hoặc phụ thuộc không ổn định không? |
| Phạm vi ảnh hưởng | Một người dùng, một tổ chức, một giao dịch hay nhiều khách hàng có thể bị ảnh hưởng? |
| Khả năng phát hiện | Có log, cảnh báo, đối soát hoặc kiểm soát để phát hiện lỗi kịp thời không? |
| Khả năng phục hồi | Có thể đảo ngược, khôi phục hoặc sửa dữ liệu an toàn không? |

Không cần tạo một công thức phức tạp nếu nhóm không có dữ liệu để chấm điểm đáng tin cậy. Mục đích của đánh giá là giúp nhóm đưa ra quyết định kiểm thử nhất quán và giải thích được.

### 3.2. Thang điểm tác động

Ví dụ thang định tính năm mức:

| Mức | Mô tả tham khảo |
|---|---|
| 1 – Không đáng kể | Bất tiện nhỏ, không làm sai dữ liệu hay chặn luồng chính; dễ khắc phục |
| 2 – Thấp | Ảnh hưởng giới hạn đến một thao tác phụ; có cách thay thế rõ ràng |
| 3 – Trung bình | Làm gián đoạn một phần quy trình hoặc gây sai lệch có thể sửa với công sức đáng kể |
| 4 – Cao | Ảnh hưởng đến giao dịch quan trọng, nhiều người dùng hoặc dữ liệu cần bảo vệ; phục hồi khó |
| 5 – Nghiêm trọng | Có thể gây tổn thất lớn, lộ dữ liệu nhạy cảm trên diện rộng, sai lệch tài chính đáng kể hoặc vi phạm nghĩa vụ nghiêm trọng |

Mô tả cần được điều chỉnh theo bối cảnh. Ví dụ, một giờ gián đoạn có thể là tác động trung bình với chức năng báo cáo nội bộ nhưng nghiêm trọng với quy trình giao dịch liên tục.

### 3.3. Thang điểm khả năng xảy ra

| Mức | Mô tả tham khảo |
|---|---|
| 1 – Hiếm | Ít điều kiện kích hoạt; thiết kế ổn định; có kiểm soát hiệu quả |
| 2 – Ít khả năng | Có thể xảy ra nhưng cần điều kiện tương đối đặc biệt |
| 3 – Có thể | Điều kiện xuất hiện trong sử dụng bình thường hoặc đã có dấu hiệu liên quan |
| 4 – Dễ xảy ra | Nhiều đường đi hoặc dependency tạo điều kiện; khu vực thay đổi thường xuyên |
| 5 – Rất dễ xảy ra | Đã có lỗi lặp lại, điều kiện xảy ra phổ biến hoặc kiểm soát hiện tại yếu |

Chấm điểm dựa trên bằng chứng như lịch sử lỗi, tần suất sử dụng, độ phức tạp, thay đổi gần đây và mức độ ổn định của dependency. Nếu thiếu dữ liệu, ghi rõ đây là ước lượng chuyên gia và xem xét lại sau khi có thêm bằng chứng.

### 3.4. Ma trận rủi ro

Có thể tính điểm sàng lọc bằng công thức đơn giản:

\[
R = I \times L
\]

Trong đó (I) là điểm tác động và (L) là điểm khả năng xảy ra, mỗi yếu tố từ 1 đến 5. Ma trận dưới đây minh họa cách nhóm có thể gom điểm thành mức ưu tiên:

| Tác động \ Khả năng | 1 – Hiếm | 2 – Ít khả năng | 3 – Có thể | 4 – Dễ xảy ra | 5 – Rất dễ xảy ra |
|---|---:|---:|---:|---:|---:|
| 5 – Nghiêm trọng | 5 | 10 | 15 | 20 | 25 |
| 4 – Cao | 4 | 8 | 12 | 16 | 20 |
| 3 – Trung bình | 3 | 6 | 9 | 12 | 15 |
| 2 – Thấp | 2 | 4 | 6 | 8 | 10 |
| 1 – Không đáng kể | 1 | 2 | 3 | 4 | 5 |

Ví dụ ngưỡng phân nhóm có thể là 1–4 thấp, 5–9 trung bình, 10–15 cao và 16–25 rất cao. Đây chỉ là ngưỡng minh họa; nhóm phải thống nhất ngưỡng theo khẩu vị rủi ro và quy trình quản trị của dự án.

Điểm số giúp sắp xếp thảo luận, không phải phép đo chính xác tuyệt đối. Một kịch bản liên quan đến dữ liệu nhạy cảm hoặc nghĩa vụ pháp lý có thể cần được nâng mức ưu tiên dù tích (I \times L) thấp. Ghi nhận lý do điều chỉnh để người khác hiểu được quyết định.

### 3.5. Khi nào cần thêm yếu tố phát hiện

Hai rủi ro có cùng tác động và khả năng xảy ra vẫn có thể cần mức ưu tiên khác nhau nếu một lỗi dễ được phát hiện và sửa ngay, còn lỗi kia âm thầm tồn tại trong dữ liệu. Có thể dùng khả năng phát hiện hoặc khó khăn phục hồi như yếu tố bổ sung, nhưng cần tránh cộng nhiều thang điểm tùy tiện.

Một cách đơn giản là ghi riêng mức phát hiện:

- **Dễ phát hiện:** có kiểm tra tự động, cảnh báo hoặc đối soát nhanh.
- **Khó phát hiện:** lỗi chỉ xuất hiện trong một số điều kiện hiếm hoặc không có dấu hiệu quan sát.
- **Khó phục hồi:** tác động không thể đảo ngược hoặc cần quy trình thủ công phức tạp.

Các yếu tố này có thể dùng để phá thế hòa khi nhiều rủi ro cùng điểm, hoặc làm lý do nâng mức ưu tiên.

## 4. Quy trình ưu tiên test condition

### Bước 1: Thu thập bối cảnh nghiệp vụ và dữ liệu

Đọc acceptance criteria, quy tắc nghiệp vụ, luồng tương tác, phân quyền, phân loại dữ liệu và mô tả tích hợp. Hỏi chủ sở hữu nghiệp vụ về hậu quả khi lỗi xảy ra, nhóm người dùng bị ảnh hưởng và khả năng phục hồi. Xác định yêu cầu nào bắt buộc phải kiểm tra do hợp đồng, chính sách hoặc quy định áp dụng.

### Bước 2: Liệt kê kịch bản lỗi có ý nghĩa

Với mỗi luồng, xem xét ít nhất:

- Luồng thành công và điều kiện biên.
- Dữ liệu sai, thiếu, vượt giới hạn hoặc không nhất quán.
- Người dùng thiếu quyền hoặc truy cập ngoài phạm vi.
- Trạng thái thay đổi giữa lúc đọc và lúc ghi.
- Dependency trả kết quả chậm, rỗng, từ chối hoặc sai định dạng.
- Thao tác lặp, thử lại và xử lý đồng thời.
- Tác động phụ như lưu dữ liệu, phát sự kiện, gửi thông báo hoặc ghi log.

Không cần liệt kê mọi tổ hợp có thể tưởng tượng. Tập trung vào kịch bản có cơ sở từ quy tắc, kiến trúc, lịch sử lỗi hoặc hậu quả nghiệp vụ.

### Bước 3: Chấm điểm và ghi căn cứ

Đánh giá tác động, khả năng xảy ra và các yếu tố bổ sung. Mỗi điểm cần có lý do cụ thể. Ví dụ: “Tác động 5 vì có thể làm lộ hồ sơ của nhiều khách hàng; khả năng 3 vì phụ thuộc vào điều kiện phân quyền và dữ liệu nhiều tổ chức; phát hiện khó vì truy cập trái phép không làm thay đổi trạng thái hiển thị rõ ràng.”

### Bước 4: Xác định mức kiểm thử tương ứng

Mức rủi ro quyết định độ sâu, loại kiểm thử và bằng chứng cần có. Một gợi ý:

| Mức ưu tiên | Cách kiểm thử gợi ý |
|---|---|
| Rất cao | Kiểm thử nhiều lớp; kiểm tra nhánh âm tính, biên, quyền, lỗi dependency và phục hồi; xác minh dữ liệu sau thao tác; yêu cầu bằng chứng rõ ràng |
| Cao | Bao phủ luồng chính và nhánh lỗi quan trọng; kiểm tra dữ liệu biên và tích hợp có ảnh hưởng lớn |
| Trung bình | Bao phủ lớp tương đương, nhánh nghiệp vụ phổ biến và các điều kiện lỗi có xác suất đáng kể |
| Thấp | Kiểm tra hành vi cơ bản và hồi quy có chọn lọc; ghi nhận phần chưa kiểm tra nếu có |

Đây là hướng dẫn phân bổ công sức, không phải quy tắc cứng. Một yêu cầu bắt buộc vẫn phải được kiểm tra theo nghĩa vụ đã thống nhất dù điểm rủi ro tính ra thấp.

### Bước 5: Sắp xếp thứ tự thực thi

Ưu tiên các kiểm thử có thể phát hiện lỗi nghiêm trọng sớm, đặc biệt ở luồng chính, quyền truy cập, dữ liệu và điểm tích hợp quan trọng. Xem xét phụ thuộc môi trường: kiểm thử nào cần dữ liệu hoặc dịch vụ dùng chung nên được chuẩn bị trước. Khi có thể, thực hiện các kiểm tra rủi ro cao trước những kiểm thử phụ thuộc nhiều vào môi trường chưa ổn định.

Thứ tự thực thi cũng cần tính đến khả năng làm thay đổi dữ liệu. Các ca tạo giao dịch, khóa tài nguyên hoặc gửi thông điệp thật cần môi trường và dữ liệu được kiểm soát để không gây tác động ngoài dự kiến.

### Bước 6: Đánh giá lại khi có thay đổi

Rủi ro không cố định. Khi thay đổi quy tắc nghiệp vụ, cấu trúc dữ liệu, quyền truy cập, nhà cung cấp hoặc luồng tích hợp, xem lại các kịch bản liên quan. Một thay đổi nhỏ trong trường dữ liệu có thể ảnh hưởng đến API, log, báo cáo và tệp xuất cùng lúc.

## 5. Ví dụ ưu tiên cho một luồng thanh toán

Giả sử sản phẩm có luồng thanh toán đơn hàng qua một nhà cung cấp bên ngoài. Các quy tắc sau là giả định minh họa để thực hành đánh giá; dự án thực tế cần thay bằng yêu cầu đã được phê duyệt.

- Người dùng chỉ được thanh toán đơn hàng thuộc quyền truy cập của mình.
- Số tiền gửi đến nhà cung cấp phải khớp với tổng tiền đơn hàng đã xác nhận.
- Nếu nhà cung cấp xác nhận thanh toán, đơn hàng chuyển sang trạng thái đã thanh toán.
- Nếu phản hồi bị timeout, hệ thống cần tra cứu hoặc đối soát trước khi kết luận trạng thái cuối.
- Thông tin xác thực và dữ liệu thanh toán phải được bảo vệ theo chính sách.

### 5.1. Danh sách rủi ro

| ID | Kịch bản lỗi | Nhóm trọng tâm | Tác động (I) | Khả năng (L) | Điểm tham khảo | Ưu tiên |
|---|---|---|---:|---:|---:|---|
| R-PAY-01 | Số tiền gửi sang nhà cung cấp khác tổng tiền đơn | Nghiệp vụ quan trọng, tích hợp | 5 | 3 | 15 | Cao |
| R-PAY-02 | Người dùng truy cập hoặc thanh toán đơn của người khác | Dữ liệu nhạy cảm, phân quyền | 5 | 2 | 10 | Cao; xem xét nâng theo chính sách |
| R-PAY-03 | Gửi lại yêu cầu sau timeout tạo giao dịch trùng | Nghiệp vụ quan trọng, tích hợp | 5 | 3 | 15 | Cao |
| R-PAY-04 | Token hoặc dữ liệu thanh toán xuất hiện trong log | Dữ liệu nhạy cảm | 5 | 2 | 10 | Cao; cần kiểm soát bắt buộc |
| R-PAY-05 | Nhà cung cấp trả kết quả chậm làm giao diện hiển thị trạng thái chưa rõ | Tích hợp | 3 | 4 | 12 | Cao |
| R-PAY-06 | Thông báo xác nhận gửi chậm sau thanh toán thành công | Tác động vận hành | 2 | 3 | 6 | Trung bình |

Điểm số và mức ưu tiên trong bảng là ví dụ, không phải đánh giá rủi ro của một hệ thống cụ thể. R-PAY-02 và R-PAY-04 được gắn mức cao vì liên quan quyền truy cập và dữ liệu nhạy cảm; trong tổ chức có chính sách nghiêm ngặt, chúng có thể là điều kiện bắt buộc và được ưu tiên kiểm tra trước các luồng khác.

### 5.2. Chuyển rủi ro thành test condition

| Rủi ro | Test condition | Dữ liệu hoặc tình huống | Kết quả kỳ vọng |
|---|---|---|---|
| R-PAY-01 | So sánh số tiền gửi và số tiền đơn | Đơn có tổng tiền xác định; thay đổi dữ liệu đầu vào ở phía client | SUT chỉ gửi số tiền được tính theo dữ liệu và quy tắc có thẩm quyền; sai lệch bị từ chối hoặc xử lý theo quy tắc |
| R-PAY-02 | Truy cập đơn không thuộc quyền | Người dùng A gửi mã đơn thuộc người dùng B | Không trả dữ liệu hoặc cho phép thao tác ngoài quyền; phản hồi tuân thủ chính sách |
| R-PAY-03 | Gửi lại yêu cầu sau timeout | Lần đầu đã được nhà cung cấp xử lý nhưng phản hồi bị mất; gửi lại cùng khóa | Không tạo thêm giao dịch nếu hợp đồng idempotency quy định như vậy; trạng thái được đối soát |
| R-PAY-04 | Kiểm tra nội dung log và lỗi | Thực hiện giao dịch thành công và thất bại | Không ghi token, bí mật hoặc dữ liệu thanh toán bị cấm; log vẫn đủ thông tin kỹ thuật cần thiết |
| R-PAY-05 | Nhà cung cấp phản hồi trễ | Phản hồi đến sau thời hạn chờ của SUT | Hệ thống hiển thị trạng thái chờ hoặc chưa xác định theo yêu cầu; không kết luận sai giao dịch thất bại |
| R-PAY-06 | Thông báo không gửi được sau thanh toán | Nhà cung cấp thanh toán thành công; dịch vụ thông báo lỗi | Trạng thái thanh toán vẫn theo kết quả đã xác nhận; cơ chế xử lý thông báo theo quy tắc sản phẩm |

Các kỳ vọng phụ thuộc vào hợp đồng tích hợp. Ví dụ, khóa idempotency, cách đối soát và trạng thái chờ phải được xác nhận trước khi biến thành tiêu chí chấp nhận.

### 5.3. Chọn test case ưu tiên trước

Một thứ tự thực thi hợp lý cho ví dụ có thể bắt đầu bằng kiểm tra phân quyền và tính chính xác số tiền, tiếp theo là xử lý timeout và yêu cầu lặp, rồi kiểm tra log và thông báo. Thứ tự cuối cùng cần xét khả năng chuẩn bị môi trường, dữ liệu thử và cơ chế mô phỏng nhà cung cấp.

Nếu kiểm tra quyền truy cập thất bại, nhóm nên xử lý trước khi chạy các luồng tạo giao dịch với dữ liệu thật. Nếu môi trường không thể tạo timeout sau khi nhà cung cấp đã xử lý giao dịch, ghi rõ đây là khoảng trống kiểm thử và chuẩn bị kiểm tra thay thế bằng mô phỏng hoặc contract test.

## 6. Kiểm thử dữ liệu nhạy cảm theo vòng đời

### 6.1. Ma trận vai trò và dữ liệu

Với dữ liệu có kiểm soát truy cập, lập ma trận vai trò và hành động:

| Vai trò | Xem dữ liệu | Sửa dữ liệu | Xuất dữ liệu | Xem dữ liệu của người khác |
|---|---|---|---|---|
| Chủ sở hữu | Theo phạm vi được cấp | Theo quy tắc nghiệp vụ | Nếu được cho phép | Chỉ khi có quyền chia sẻ |
| Nhân viên hỗ trợ | Theo nhiệm vụ và phạm vi | Theo quyền hỗ trợ | Theo chính sách | Chỉ trong phạm vi được cấp |
| Quản trị viên | Theo quyền quản trị được phê duyệt | Theo quyền quản trị được phê duyệt | Theo chính sách | Theo phạm vi quản trị |
| Người chưa xác thực | Không | Không | Không | Không |

Đây là khung minh họa. Không mặc định quản trị viên luôn có quyền xem mọi dữ liệu; quyền thực tế phải dựa trên chính sách của sản phẩm. Với mỗi ô trong ma trận, xác định hành vi được phép, bị từ chối và dữ liệu phản hồi có thể tiết lộ.

### 6.2. Kiểm tra rò rỉ qua nhiều kênh

Dữ liệu có thể xuất hiện ngoài màn hình chính. Hãy kiểm tra những kênh liên quan:

- Nội dung API trả về và thông báo lỗi.
- Log ứng dụng, log truy cập và hệ thống giám sát.
- Tệp xuất, báo cáo, bản sao lưu và dữ liệu tải xuống.
- Thông báo email, tin nhắn hoặc nội dung đẩy.
- Cache, lịch sử trình duyệt hoặc dữ liệu lưu trên thiết bị nếu thuộc phạm vi.
- Môi trường kiểm thử, dữ liệu mẫu và ảnh chụp bằng chứng.

Kết quả kiểm thử cần xác minh dữ liệu được che hoặc loại bỏ theo quy tắc, đồng thời không làm mất thông tin cần thiết để điều tra sự cố. Dùng dữ liệu giả lập hoặc đã được khử nhận dạng khi có thể; không sao chép dữ liệu thật nhạy cảm vào tài liệu kiểm thử.

### 6.3. Kiểm tra thay đổi và xóa dữ liệu

Nếu yêu cầu có sửa, xóa hoặc hết hạn dữ liệu, kiểm tra quyền thực hiện, kết quả trên bản ghi chính và các bản sao liên quan. Xác định rõ xóa vật lý, ẩn danh hóa hay đánh dấu không còn hiệu lực theo chính sách. Kiểm tra dữ liệu cũ không còn hiển thị qua API, báo cáo hoặc cache nếu yêu cầu đặt ra điều đó.

Không tự giả định mọi dữ liệu phải xóa ngay lập tức hoặc mọi bản sao phải bị xóa cùng lúc. Thời hạn lưu giữ, nghĩa vụ bảo toàn và cách xử lý bản sao cần được chủ sở hữu dữ liệu xác nhận.

## 7. Ưu tiên kiểm thử điểm tích hợp

### 7.1. Xác minh hợp đồng dữ liệu

Với mỗi API hoặc thông điệp, xác định:

- Trường bắt buộc, trường tùy chọn và giá trị mặc định.
- Kiểu dữ liệu, định dạng, đơn vị, múi giờ và giới hạn.
- Mã định danh, tính duy nhất và quy tắc tương quan.
- Cấu trúc phản hồi thành công và lỗi.
- Cách xử lý trường mới, trường thiếu hoặc phiên bản không tương thích.

Kiểm thử cả dữ liệu hợp lệ và dữ liệu không tuân thủ hợp đồng. Một lỗi thường gặp là hai thành phần hiểu cùng một trường theo đơn vị khác nhau, chẳng hạn giây và mili giây, hoặc cùng một thời điểm nhưng khác múi giờ.

### 7.2. Xác minh lỗi và khả năng phục hồi

Đối với dependency, ưu tiên các tình huống có thể làm trạng thái nghiệp vụ không rõ ràng:

- Timeout trước khi dependency nhận yêu cầu.
- Dependency đã xử lý nhưng phản hồi bị mất.
- Dependency trả lỗi tạm thời hoặc lỗi nghiệp vụ.
- Phản hồi sai định dạng hoặc thiếu trường quan trọng.
- Sự kiện được gửi lặp hoặc đến sai thứ tự.
- Dependency ngừng hoạt động rồi phục hồi.

Kết quả kỳ vọng phải xác định SUT giữ trạng thái nào, có thử lại không, có cần đối soát không và người dùng nhìn thấy thông tin gì. Nếu chính sách chưa rõ, ghi thành câu hỏi thay vì tự định nghĩa.

### 7.3. Kiểm tra tính nhất quán xuyên hệ thống

Với giao dịch nhiều thành phần, xác minh dữ liệu cuối cùng giữa các hệ thống theo thời điểm và mức nhất quán mà yêu cầu cam kết. Ví dụ, sau khi thanh toán được xác nhận, đơn hàng, giao dịch thanh toán và sổ đối soát cần liên kết đúng mã giao dịch.

Không yêu cầu mọi thành phần cập nhật tức thời nếu thiết kế sử dụng xử lý bất đồng bộ. Khi đó, xác định trạng thái trung gian hợp lệ, điều kiện hội tụ và giới hạn thời gian được cam kết. Kiểm tra cả trường hợp một thành phần cập nhật thành công nhưng thành phần khác chưa cập nhật.

## 8. Ma trận truy vết rủi ro và test case

Để quyết định kiểm thử có thể được rà soát, liên kết yêu cầu, kịch bản rủi ro và test case trong một ma trận:

| Yêu cầu / quy tắc | Rủi ro | Test case | Ưu tiên | Bằng chứng chính |
|---|---|---|---|---|
| AC-PAY-01: Tính đúng số tiền | R-PAY-01 | TC-PAY-01: Số tiền gửi khớp đơn | Cao | Dữ liệu đơn và payload đã khử nhạy cảm |
| AC-PAY-02: Chỉ chủ sở hữu được thanh toán | R-PAY-02 | TC-PAY-02: Truy cập đơn của người khác | Cao | Kết quả API và trạng thái quyền |
| AC-PAY-03: Không tạo giao dịch trùng | R-PAY-03 | TC-PAY-03: Gửi lại sau timeout | Cao | Mã tương quan và số giao dịch |
| AC-DATA-01: Bảo vệ thông tin thanh toán | R-PAY-04 | TC-DATA-01: Kiểm tra log | Cao | Log đã loại bỏ bí mật |
| AC-PAY-04: Xử lý phản hồi trễ | R-PAY-05 | TC-PAY-04: Timeout và đối soát | Cao | Trạng thái giao dịch theo thời gian |
| AC-NOTIFY-01: Gửi thông báo xác nhận | R-PAY-06 | TC-NOTIFY-01: Dependency thông báo lỗi | Trung bình | Trạng thái yêu cầu gửi và trạng thái thanh toán |

Các mã AC, R và TC trong bảng chỉ là ví dụ. Khi triển khai, thay bằng mã nguồn thực tế và ghi rõ phiên bản yêu cầu. Một rủi ro có thể liên quan nhiều acceptance criteria; một test case có thể giảm nhiều rủi ro nhưng cần chỉ rõ điều kiện nào và bằng chứng nào hỗ trợ kết luận.

Ma trận cũng giúp phát hiện ba khoảng trống:

1. **Yêu cầu chưa được đánh giá rủi ro:** chưa biết mức ưu tiên và lý do.
2. **Rủi ro chưa có kiểm thử:** đã nhận diện hậu quả nhưng chưa có test condition phù hợp.
3. **Test case không có nguồn:** không rõ test case xác minh quy tắc nào hoặc giảm rủi ro nào.

## 9. Quản lý giới hạn kiểm thử và rủi ro còn lại

Không phải mọi rủi ro đều có thể được loại bỏ bằng kiểm thử. Một số dependency không có môi trường thử nghiệm đầy đủ; một số lỗi chỉ có thể tái hiện với dữ liệu hoặc tải đặc biệt; một số kiểm soát cần được xác minh bằng đánh giá kiến trúc, giám sát hoặc quy trình vận hành bổ sung.

Khi chưa thể kiểm tra một rủi ro, ghi nhận:

- Kịch bản và hậu quả có thể xảy ra.
- Phần đã kiểm tra và phần chưa kiểm tra.
- Lý do giới hạn, chẳng hạn môi trường, quyền truy cập hoặc thiếu dữ liệu mô phỏng.
- Biện pháp thay thế hoặc bằng chứng hiện có.
- Người chấp nhận rủi ro còn lại và thời điểm xem xét lại theo quy trình dự án.

Phân biệt **rủi ro ban đầu** với **rủi ro còn lại sau kiểm soát**. Việc một test case đã chạy thành công không tự động làm rủi ro bằng không. Cần xem xét độ bao phủ, độ tin cậy của môi trường, chất lượng dữ liệu và khả năng lỗi chưa được kích hoạt.

## 10. Lỗi thường gặp khi ưu tiên

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ ưu tiên theo tần suất sử dụng | Bỏ qua luồng ít dùng nhưng hậu quả nghiêm trọng | Đánh giá cả tác động, quyền, dữ liệu và nghĩa vụ nghiệp vụ |
| Chỉ dùng lịch sử lỗi | Không nhận diện được lỗi mới hoặc lỗi hiếm có tác động lớn | Kết hợp phân tích quy tắc, kiến trúc, thay đổi và ý kiến chủ sở hữu |
| Gắn một mức rủi ro cho cả chức năng | Không thấy được nhánh hoặc dữ liệu có rủi ro khác nhau | Chấm theo kịch bản lỗi cụ thể |
| Coi điểm số là sự thật tuyệt đối | Quyết định thiếu linh hoạt và che mất bối cảnh | Ghi căn cứ, giả định và ngoại lệ nâng mức ưu tiên |
| Bỏ qua dữ liệu trong log và tệp xuất | Bỏ sót kênh rò rỉ dữ liệu | Theo dõi dữ liệu qua toàn bộ vòng đời và kênh liên quan |
| Chỉ kiểm thử phản hồi thành công của dependency | Không phát hiện timeout, lỗi hợp đồng hoặc kết quả chưa xác định | Kiểm tra nhánh lỗi, thử lại, xử lý lặp và đối soát |
| Không cập nhật khi hệ thống thay đổi | Danh sách ưu tiên không còn phản ánh rủi ro hiện tại | Đánh giá lại sau thay đổi quy tắc, dữ liệu hoặc tích hợp |
| Báo đã bao phủ dù thiếu môi trường | Người ra quyết định hiểu sai mức độ bằng chứng | Ghi rõ giới hạn và rủi ro còn lại |

## 11. Checklist trước khi chốt ưu tiên kiểm thử

- [ ] Các luồng nghiệp vụ quan trọng đã được xác định theo hậu quả khi lỗi xảy ra.
- [ ] Dữ liệu nhạy cảm và các điểm trong vòng đời dữ liệu đã được nhận diện.
- [ ] Dependency và điểm tích hợp có ảnh hưởng đến kết quả nghiệp vụ đã được liệt kê.
- [ ] Kịch bản lỗi được mô tả cụ thể thay vì chỉ gắn nhãn rủi ro cho chức năng.
- [ ] Điểm tác động và khả năng xảy ra có căn cứ hoặc được ghi rõ là ước lượng.
- [ ] Ngoại lệ về dữ liệu nhạy cảm, nghĩa vụ hoặc chính sách được xem xét khi xếp hạng.
- [ ] Mức ưu tiên được chuyển thành độ sâu và loại kiểm thử phù hợp.
- [ ] Các nhánh lỗi, timeout, xử lý lặp và trạng thái chưa xác định được xem xét ở điểm tích hợp liên quan.
- [ ] Test case có liên kết đến yêu cầu, kịch bản rủi ro và bằng chứng.
- [ ] Giới hạn kiểm thử và rủi ro còn lại được ghi nhận rõ ràng.
- [ ] Thứ tự thực thi phù hợp với mức độ rủi ro và khả năng chuẩn bị môi trường, dữ liệu.
- [ ] Có kế hoạch xem xét lại ưu tiên khi yêu cầu hoặc dependency thay đổi.

Khi các mục này được xử lý, nhóm có cơ sở giải thích vì sao một test case được thực hiện trước, vì sao một khu vực cần kiểm tra sâu và phần rủi ro nào vẫn còn tồn tại. Ưu tiên tốt phải gắn với hậu quả cụ thể, dữ liệu cần bảo vệ, điểm tích hợp có thể làm thay đổi kết quả và bằng chứng mà nhóm thực sự thu thập được.
