# Rủi ro nhận diện sai hoặc nhận diện lại

Trong chương **Đánh giá rủi ro privacy** thuộc học phần **SECURITY_DATA_PROTECTION_PRIVACY**, hai nhóm rủi ro đặc biệt dễ bị nhầm lẫn là **nhận diện sai** (*misidentification*) và **nhận diện lại** (*re-identification*). Chúng có thể cùng bắt đầu từ việc xử lý dữ liệu về một cá nhân, nhưng đi theo hai hướng khác nhau:

- **Nhận diện sai:** hệ thống gắn một bản ghi, hành vi, điểm số hoặc yêu cầu với **sai người**, hoặc khẳng định quan hệ giữa các bản ghi mà bằng chứng không đủ.
- **Nhận diện lại:** dữ liệu đã được bỏ tên, thay mã, tổng hợp hoặc biến đổi với mục tiêu giảm khả năng nhận diện lại bị **liên kết với một cá nhân cụ thể** bằng những thông tin, kỹ thuật hoặc nguồn dữ liệu bổ sung.

Ví dụ thứ nhất: nền tảng học tập ghép dữ liệu từ hai trường dựa trên họ tên và ngày sinh; điểm yếu của học viên A bị gán cho học viên B. Ví dụ thứ hai: nhóm nghiên cứu công bố một tập dữ liệu học tập không có tên và email, nhưng có độ tuổi, khóa học hiếm và các mốc thời gian chi tiết; người có bảng thông tin bên ngoài có thể liên kết một dòng với học viên A. **Tình huống đầu là gán nhầm; tình huống sau là phá vỡ kỳ vọng không thể nhận diện.**

Cả hai có thể dẫn đến lộ dữ liệu, quyết định không công bằng, sai lệch hồ sơ, mất quyền kiểm soát, tổn hại danh tiếng hoặc khó thực hiện quyền của chủ thể. Dưới góc nhìn **Privacy by Design**, cần đánh giá từ khi xác định mục đích, chọn trường dữ liệu và thiết kế định danh, cho đến thông báo minh bạch, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư (PIA/DPIA).

> **Điểm cốt lõi:** Xóa tên không tự biến dữ liệu thành ẩn danh; có cùng tên cũng không chứng minh hai hồ sơ thuộc cùng một người. Quản lý rủi ro cần xét **ngữ cảnh, dữ liệu bổ trợ, khả năng liên kết, chất lượng định danh, người có thể tiếp cận và hậu quả đối với cá nhân**.

Các mô hình, công thức và ví dụ trong bài phục vụ học tập, **không đưa ra ngưỡng tuân thủ pháp luật chung**. Khái niệm dữ liệu cá nhân, ẩn danh, quyền và nghĩa vụ PIA/DPIA phải được đánh giá theo khung pháp lý áp dụng và điều kiện thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **nhận diện sai**, **nhận diện lại**, **liên kết bản ghi**, **tách một cá nhân trong tập dữ liệu** và **suy luận thuộc tính nhạy cảm**.
2. Mô tả những đường rủi ro thường gặp: ghép hồ sơ không chắc chắn, dùng định danh không ổn định, phát hành tập dữ liệu có quasi-identifiers, thống kê nhóm nhỏ và chia sẻ với đối tác.
3. Nhận biết vì sao bút danh hóa, băm định danh, xóa tên hoặc tổng hợp đơn giản **chưa tự chứng minh đã ẩn danh**.
4. Xây dựng kịch bản rủi ro có **tác nhân, tài sản dữ liệu, hành vi xử lý, sự kiện, nhóm bị ảnh hưởng, hậu quả và biện pháp giảm thiểu**.
5. Ước lượng và đánh giá rủi ro theo khả năng xảy ra, mức tác động và độ không chắc chắn; tránh diễn giải điểm số minh họa thành xác suất thực.
6. Đề xuất kiểm soát **tối thiểu hóa, giới hạn mục đích, định danh đúng, phân quyền, chống liên kết trái mục đích, giảm độ chi tiết và bảo vệ đầu ra**.
7. Thiết kế kiểm thử đối với ghép nhầm học viên, nhận diện qua nhóm nhỏ, bản xuất dữ liệu, yêu cầu quyền và dữ liệu suy diễn.
8. Liên kết đánh giá rủi ro với PIA/DPIA, data flow map, retention, DSAR, quản lý nhà cung cấp và quy trình xử lý sự cố.
9. Phân biệt rủi ro đã được giảm với **rủi ro còn lại**, và xác định trách nhiệm, bằng chứng cũng như điều kiện xem xét lại.

## 2. Khái niệm nền tảng

### 2.1. Nhận diện đúng là việc gắn dữ liệu với đúng người

Một hệ thống có thể dùng mã học viên, tài khoản, mã trường, email hoặc định danh nội bộ để biết bản ghi thuộc ai. Định danh đúng đòi hỏi **nguồn đáng tin, phạm vi duy nhất, quy tắc ghép phù hợp và kiểm tra thẩm quyền**. Không phải mọi trường trông như định danh đều ổn định hoặc duy nhất.

Ví dụ: hai trường cùng cấp mã “000124” cho học viên của mình. Nếu kho dữ liệu chỉ ghép theo mã này mà bỏ mã trường, thông tin của hai người có thể bị trộn. Đó là **lỗi ranh giới định danh** chứ không phải chủ đích phá bảo mật.

### 2.2. Nhận diện sai là gán nhầm hoặc liên kết nhầm

**Misidentification** có thể xảy ra khi:

- Hai người khác nhau bị coi là cùng một người (**false match/false positive**).
- Dữ liệu của một người bị ghi vào hồ sơ của người khác.
- Một người bị gắn nhãn, suy luận hoặc quyết định dựa trên bản ghi sai.
- Hệ thống không tìm thấy đúng người và quy kết rằng một bản ghi không thuộc người đó (**false non-match/false negative**), dẫn đến bỏ sót quyền hoặc dữ liệu.
- Người xử lý yêu cầu quyền dùng cách tìm sai và xuất/sửa/xóa dữ liệu không đúng chủ thể.

Một tài khoản bị chiếm quyền cũng có thể dẫn đến mạo danh, nhưng **mạo danh có chủ đích** là một kịch bản đe dọa khác với lỗi ghép định danh. Hai tình huống cần những kiểm soát khác nhau và đôi khi cùng xuất hiện.

### 2.3. Nhận diện lại là vượt qua biện pháp làm giảm khả năng nhận diện

**Re-identification** là việc liên kết một người với bản ghi hoặc nhóm thông tin từng được kỳ vọng không thể hoặc khó xác định cá nhân, ví dụ qua:

- Ghép dữ liệu đã bỏ tên với danh sách bên ngoài.
- Dùng các thuộc tính gián tiếp có tổ hợp hiếm.
- Nhận diện từ mốc thời gian, địa điểm hoặc chuỗi hành vi đặc trưng.
- Kết hợp nhiều bản xuất hoặc nhiều truy vấn thống kê.
- Dùng khóa ánh xạ bị lộ hoặc định danh có thể liên kết qua nhiều nguồn.

Người thực hiện không nhất thiết là kẻ tấn công bên ngoài. **Nhân viên hoặc bên nhận được cấp quyền hợp lệ vào một tập dữ liệu** cũng có thể liên kết lại ngoài phạm vi mục đích ban đầu nếu không có giới hạn thích hợp.

### 2.4. Các thuật ngữ liên quan

| Thuật ngữ | Ý nghĩa trong đánh giá | Ví dụ |
| --- | --- | --- |
| **Direct identifier** | Trường có thể trực tiếp nhận diện trong bối cảnh cụ thể. | Tên kèm thông tin nhận diện, địa chỉ email định danh. |
| **Quasi-identifier** | Trường không nhất thiết định danh một mình nhưng có thể nhận diện khi kết hợp. | Năm sinh, khóa hiếm, lớp, ngày tham gia. |
| **Singling out** | Khả năng tách một người/bản ghi khỏi nhóm dù chưa biết tên. | Một chuỗi hoạt động duy nhất trong cohort. |
| **Linkability** | Khả năng xác định nhiều bản ghi cùng gắn với một người. | Mã thiết bị ổn định dùng ở nhiều dịch vụ. |
| **Inference** | Khả năng suy đoán thêm thuộc tính từ dữ liệu quan sát. | Suy ra lịch học riêng hoặc tình trạng nhạy cảm. |
| **Pseudonymization** | Thay hoặc tách định danh để giảm khả năng quy trực tiếp, thường còn khả năng liên kết khi có thông tin bổ sung. | Thay email bằng mã nội bộ và giữ bảng ánh xạ được bảo vệ. |
| **Anonymization** | Xử lý dữ liệu nhằm giảm khả năng nhận diện đến mức đáp ứng tiêu chí áp dụng trong bối cảnh. | Một phương án tổng hợp/biến đổi có đánh giá rủi ro nhận diện thích hợp. |
| **False positive** | Hệ thống kết luận hai hồ sơ cùng người dù không phải. | Ghép nhầm hai người trùng tên. |
| **False negative** | Hệ thống bỏ sót liên kết đúng hoặc không xác minh đúng người. | Không tìm thấy bản ghi cũ của cùng học viên. |

**Pseudonymization không đồng nghĩa anonymization.** Dữ liệu được bút danh hóa vẫn có thể là dữ liệu cá nhân theo luật áp dụng nếu cá nhân còn có thể được nhận diện một cách liên quan.

## 3. Hai chiều rủi ro: gán sai và tìm lại đúng người

Hai loại rủi ro có mục tiêu đánh giá khác nhau:

| Khía cạnh | Nhận diện sai | Nhận diện lại |
| --- | --- | --- |
| **Sự kiện trung tâm** | Dữ liệu/hoạt động bị quy cho **sai chủ thể**. | Bản ghi có thể liên kết với **chủ thể cụ thể** trái kỳ vọng bảo vệ. |
| **Nguồn phổ biến** | Ghép dữ liệu, đăng nhập, nhập tệp, đồng bộ, xác minh yêu cầu. | Công bố dữ liệu, chia sẻ, phân tích, nhiều bản xuất, dữ liệu bổ trợ. |
| **Tác động thường gặp** | Hồ sơ sai, quyết định sai, xuất/xóa nhầm dữ liệu, bỏ sót quyền. | Lộ thuộc tính, liên kết hoạt động riêng tư, suy luận nhạy cảm. |
| **Kiểm soát cốt lõi** | Định danh có phạm vi, kiểm chứng, provenance, review ghép không chắc chắn. | Giảm dữ liệu/độ chi tiết, giới hạn truy cập, kiểm tra đầu ra và rủi ro liên kết. |
| **Câu hỏi kiểm thử** | “Bản ghi này thật sự thuộc người nào?” | “Ai có thể liên kết bản ghi này với một người, bằng những nguồn nào?” |
| **Nhóm chịu ảnh hưởng** | Người bị gắn dữ liệu sai và người bị lấy dữ liệu. | Người có dữ liệu bị liên kết trở lại và người bị suy ra thông tin. |

Một dự án có thể **giảm nhận diện sai nhưng tăng nhận diện lại** nếu giải pháp là đưa định danh toàn cục vào mọi bảng. Ngược lại, bỏ mọi định danh mà không có phương án liên kết đúng có thể khiến yêu cầu truy cập/đính chính/xóa không tìm đủ bản ghi. Vì thế cần cân bằng **độ chính xác của việc gắn người, mức liên kết cần thiết và giới hạn người có thể liên kết**.

## 4. Một chuỗi sự kiện dẫn tới tổn hại

Không nên đánh giá rủi ro bằng tên công nghệ đơn lẻ. Hãy mô tả **hành vi xử lý → điều kiện tạo lỗ hổng → sự kiện → hệ quả với cá nhân**.

Ví dụ nhận diện sai:

1. Trường A và trường B gửi danh sách học viên với mã chỉ duy nhất **trong mỗi trường**.
2. Pipeline bỏ trường mã trường khi nhập.
3. Hai học viên có cùng mã bị gộp.
4. Điểm và lịch sử hỗ trợ của A xuất hiện trên dashboard của B.
5. B nhận nội dung không thuộc mình; A bị gắn điểm sai hoặc có yêu cầu quyền bị xử lý sai.

Ví dụ nhận diện lại:

1. Nền tảng công bố báo cáo học tập đã xóa tên và email.
2. Báo cáo vẫn có tổ hợp tuổi, mã khóa hiếm và mốc thời gian hoàn thành chính xác.
3. Một người có danh sách học viên và lịch khóa ghép được những tổ hợp đặc trưng.
4. Bản ghi liên quan đến một người được xác định.
5. Những thông tin trước đây khó quy cho cá nhân có thể bị lộ hoặc suy diễn.

Một kịch bản rủi ro tốt cần giải thích **ai có khả năng làm gì, cần những nguồn thông tin nào, dữ liệu nào bị ảnh hưởng và hậu quả cụ thể**. Tránh viết đơn giản “dữ liệu có nguy cơ bị lộ” mà không mô tả cơ chế.

## 5. Nhận diện sai có thể xảy ra ở đâu trong vòng đời dữ liệu?

### 5.1. Thu thập và nhập dữ liệu

- Biểu mẫu không xác minh mối liên hệ giữa người thao tác và mã học viên.
- File CSV được nhập với cột sai thứ tự.
- Hai hệ thống dùng cùng tên trường nhưng ý nghĩa mã khác nhau.
- Một danh sách được gửi lại, bản ghi cũ bị ghi đè sai.
- Dữ liệu nhận từ người đại diện bị gắn vào hồ sơ của người được đại diện mà không ghi nguồn.

**Yêu cầu:** mô tả nguồn, định danh có phạm vi, quy tắc chống nhập trùng, kiểm soát tính toàn vẹn và khả năng khôi phục.

### 5.2. Ghép hồ sơ và làm sạch dữ liệu

- Ghép theo họ tên, ngày sinh hoặc địa chỉ email mà không xét khả năng trùng.
- Thuật toán fuzzy matching có ngưỡng thấp để “giảm bản ghi trùng”.
- Kết quả ghép có độ tin cậy thấp bị coi là đúng tuyệt đối.
- Khi hệ thống hợp nhất tài khoản, quyền và dữ liệu bị di chuyển cùng một thao tác.
- Xóa mất nguồn gốc bản ghi sau khi đã hợp nhất, khó sửa sai.

**Yêu cầu:** biết tiêu chí ghép, vùng không chắc chắn, người phê duyệt, lịch sử ánh xạ và cách đảo kết quả khi cần.

### 5.3. Tạo dữ liệu suy diễn và báo cáo

- Mô hình gợi ý lấy dữ liệu từ hồ sơ đã ghép nhầm.
- Kết quả sai bị chuyển tới cố vấn hoặc bộ phận tuyển chọn.
- Báo cáo lớp hiển thị tên đúng nhưng dữ liệu điểm từ người khác.
- Nhãn sai được sao chép sang hệ thống khác mà không có provenance.

**Yêu cầu:** lineage từ nguồn tới kết quả, cách sửa/tính lại và giới hạn dùng dữ liệu suy diễn.

### 5.4. Thực hiện quyền của chủ thể

- Nhân viên hỗ trợ tìm theo tên và xuất dữ liệu của người trùng tên.
- Người đã đổi email không tìm được bản ghi trước đây.
- Một yêu cầu xóa dùng mã không có phạm vi và xóa nhầm người.
- Hệ thống khẳng định “không có dữ liệu” vì tìm thiếu nguồn.
- Người đại diện được xác minh danh tính nhưng chưa xác minh thẩm quyền.

**Yêu cầu:** quy trình nhận diện chủ thể, xác minh tương xứng, tìm đa hệ thống, kiểm soát quyền, kiểm tra trước thao tác khó đảo ngược.

### 5.5. Chuyển giao và lưu trữ

- Bản xuất dùng identifier không nhất quán với bên nhận.
- Bảng ánh xạ bị đặt cùng thư mục công khai với dữ liệu đã thay mã.
- Backup cũ khôi phục quan hệ ghép nhầm hoặc xóa những sửa đổi đã được phê duyệt.

**Yêu cầu:** định danh đúng hợp đồng, phân quyền, lịch giữ và cách tái áp dụng trạng thái khi phục hồi.

## 6. Nhận diện lại có thể xảy ra ở đâu?

### 6.1. Bảng dữ liệu đã bỏ tên

Xóa cột họ tên không loại bỏ mọi đường nhận diện. Một dòng chứa khóa học hiếm, tuổi cụ thể, ngày hoàn thành và vị trí hoặc hành vi đặc trưng có thể chỉ thuộc về một người trong cộng đồng mà bên nhận biết.

**Bài học:** cần xem các trường kết hợp, không kiểm tra từng cột độc lập.

### 6.2. Nhiều bản xuất và dữ liệu bổ trợ

Hai bản xuất riêng lẻ có thể trông an toàn nhưng khi ghép theo mốc thời gian hoặc mã ổn định lại bộc lộ quan hệ người–hoạt động. Các nguồn bổ trợ không nhất thiết thuộc quyền kiểm soát của tổ chức.

Cần xét **những thông tin bên nhận hoặc người có khả năng truy cập có thể hợp lý sở hữu**, chẳng hạn lịch khóa công khai, danh sách lớp, dữ liệu mạng xã hội hoặc bản báo cáo đã phát hành trước.

### 6.3. Nhóm nhỏ và thống kê

Ví dụ báo cáo: “Trong khóa nâng cao X chỉ có một học viên dưới một độ tuổi nhất định; người đó chưa hoàn thành bài cuối.” Dù bảng chỉ có số tổng hợp, bối cảnh lớp nhỏ có thể khiến người đọc biết cá nhân liên quan.

Không có một “ngưỡng nhóm” chung đảm bảo an toàn trong mọi hoàn cảnh. Ngưỡng phù hợp phụ thuộc dữ liệu, mức nhạy cảm, số nguồn công bố và người nhận.

### 6.4. Dữ liệu theo thời gian và chuỗi hành vi

Một chuỗi mốc đăng nhập, bài học và tương tác có thể rất đặc trưng. Giảm cột định danh nhưng giữ timestamp quá chi tiết, vị trí hoặc lộ trình có thể làm tăng khả năng liên kết.

Nên đánh giá liệu mục đích thật sự cần **thời điểm chính xác đến giây** hay chỉ cần tổng hợp theo ngày/tuần, và có cần giữ từng bước hành vi hay không.

### 6.5. Mã giả danh ổn định

Nếu cùng một mã học viên đã băm xuất hiện trong hai bộ dữ liệu, bên nhận có thể liên kết hoạt động của người đó ở hai nơi dù không biết tên. Nếu tồn tại bảng ánh xạ hoặc định danh gốc có thể đoán, rủi ro tăng thêm.

**Băm một định danh không đồng nghĩa ẩn danh**; cần xem tính dự đoán của đầu vào, khóa/biện pháp bảo vệ, phạm vi tái sử dụng mã và ai giữ khả năng liên kết.

### 6.6. Kết quả mô hình và truy vấn lặp

Một đầu ra phân tích hoặc mô hình có thể tiết lộ thông tin về một cá nhân khi nhóm rất nhỏ, khi có quá nhiều truy vấn chồng lặp hoặc khi mô hình ghi nhớ dữ liệu huấn luyện. Cần đánh giá **đầu vào, đầu ra và cách người dùng tương tác**, không chỉ tập huấn luyện.

Các cơ chế như hạn chế truy vấn, giảm độ chi tiết, kiểm soát đầu ra và đánh giá rủi ro mô hình có thể hữu ích; không có cơ chế đơn lẻ bảo đảm an toàn cho mọi kiểu suy luận.

## 7. Dữ liệu nào làm tăng khả năng nhận diện?

### 7.1. Định danh trực tiếp

Họ tên kèm ngữ cảnh, email cá nhân, số liên hệ, mã khách hàng gắn với danh tính, địa chỉ chính xác hoặc tài liệu định danh có thể giúp liên kết trực tiếp. **Khả năng nhận diện phụ thuộc bối cảnh**, không đơn thuần việc cột có tên “name”.

### 7.2. Quasi-identifiers

Những thuộc tính gián tiếp thường đáng chú ý:

- Tuổi hoặc ngày sinh.
- Nhóm lớp, khóa, môn chuyên biệt, chương trình hiếm.
- Khu vực địa lý hẹp.
- Ngày/giờ đăng nhập, hoàn thành hoặc tham gia sự kiện.
- Chuỗi hoạt động, thứ tự bài, thiết bị hoặc thói quen.
- Vai trò, đặc điểm công việc hoặc mối quan hệ.
- Dữ liệu bên ngoài có thể dùng ghép.

Một thuộc tính có thể phổ biến riêng lẻ nhưng **hiếm khi kết hợp**. Do đó, yêu cầu đánh giá theo tổ hợp và nguồn bổ trợ.

### 7.3. Dữ liệu suy diễn

Nhãn “có khả năng cần hỗ trợ” hoặc “nguy cơ bỏ học” vừa có thể tăng hậu quả khi lộ, vừa có thể được liên kết với hồ sơ khác. Khi bị nhận diện lại, **giá trị suy diễn** có thể gây tổn hại dù độ chính xác chưa chắc.

Không nên nghĩ dữ liệu “được AI tạo ra” thì không còn thuộc phạm vi dữ liệu cá nhân.

### 7.4. Dữ liệu đặc thù

Giọng nói, ảnh, mẫu sinh trắc, tọa độ di chuyển hoặc văn bản tự do có thể mang tín hiệu nhận diện khó loại bỏ. Việc chuyển chúng thành vector, embedding, điểm hoặc đặc trưng số **không tự chứng minh đã loại khả năng nhận diện**.

## 8. Ai có thể gây ra hoặc khai thác rủi ro?

Một đánh giá tốt phân biệt các tác nhân và năng lực khác nhau:

| Tác nhân/bối cảnh | Khả năng liên quan | Câu hỏi đánh giá |
| --- | --- | --- |
| **Người dùng khác** | Nhìn báo cáo, nhóm nhỏ, dữ liệu chia sẻ nhầm. | Có thể suy ra người cụ thể trong lớp nhỏ không? |
| **Nhân viên nội bộ** | Có quyền xem nhiều kho hoặc bảng ánh xạ. | Có cơ chế giới hạn mục đích và phân quyền không? |
| **Nhà cung cấp/đối tác** | Nhận dữ liệu và có thể sở hữu nguồn bổ trợ. | Có thể liên kết với dữ liệu họ đang có không? |
| **Người nhận dữ liệu nghiên cứu** | Dùng tập đã giảm nhận diện và dữ liệu bên ngoài. | Điều kiện, môi trường và khả năng ghép chéo ra sao? |
| **Kẻ tấn công** | Chiếm tài khoản, lấy tập xuất hoặc bảng ánh xạ. | Có kiểm soát truy cập, mã hóa và xử lý sự cố không? |
| **Lỗi hệ thống** | Ghép sai, thay đổi mã, pipeline không nhất quán. | Có test định danh và cơ chế hoàn nguyên không? |
| **Nhân viên hỗ trợ** | Tra cứu và xử lý yêu cầu quyền. | Có xác minh đúng người/đúng phạm vi, tránh tiết lộ qua ticket không? |

**Khả năng xảy ra không chỉ là khả năng bị hack.** Nhận diện lại có thể xảy ra với bên đã được cấp quyền xem bảng thống kê; nhận diện sai có thể xuất hiện khi không có hành vi độc hại nào.

## 9. Vẽ luồng dữ liệu để tìm điểm rủi ro

Giả sử nền tảng học tập nhận danh sách lớp từ trường, ghi tiến độ, tạo báo cáo và xuất tập nghiên cứu. Sơ đồ sau minh họa **những điểm cần đánh giá**, không chứng minh các luồng đều được phép.

~~~mermaid
flowchart LR
    A["Trường liên kết: danh sách học viên"] -->|"Mã trường + mã học viên"| B["Import và kiểm tra định danh"]
    U["Học viên: hoạt động học"] --> C["API học tập"]
    B --> D[("Kho tài khoản")]
    C --> E[("Kho tiến độ")]
    D --> F["Ghép hồ sơ theo quy tắc"]
    E --> F
    F --> G[("Kho báo cáo và dữ liệu suy diễn")]
    G --> H["Dashboard theo phân quyền"]
    G --> I["Tạo tập chia sẻ/nhóm thống kê"]
    I --> J["Đối tác nghiên cứu"]
    G --> K["Xử lý yêu cầu quyền"]
    K --> D
    K --> E
~~~

Các câu hỏi:

1. Bảng mã của trường có **phạm vi duy nhất** không?
2. Khi ghép dữ liệu, hệ thống có biết nguồn và độ tin cậy không?
3. Nếu ghép nhầm, những kết quả suy diễn nào phải được sửa?
4. Dashboard có thể hiển thị hồ sơ của lớp khác không?
5. Tập nghiên cứu còn những trường kết hợp có thể chỉ ra một cá nhân không?
6. Đối tác có danh sách lớp, lịch khóa hoặc dữ liệu bổ trợ không?
7. Nếu học viên yêu cầu xem/sửa/xóa, nhóm có tìm đúng bản ghi ở mọi kho không?
8. Dữ liệu gốc, bảng ánh xạ, bản xuất và backup giữ bao lâu?

**Data flow map và data lineage** là đầu vào kiểm tra rủi ro; không nên xem chúng là sơ đồ trang trí chỉ dùng trong báo cáo.

## 10. Xây dựng kịch bản rủi ro có cấu trúc

Một mẫu dễ vận dụng:

> **Trong hoạt động [mục đích], [nhóm dữ liệu] được xử lý bởi [hệ thống/bên nhận]. Do [điều kiện hoặc điểm yếu], [tác nhân/sự kiện] có thể [gán nhầm hoặc liên kết lại], dẫn đến [hậu quả cụ thể với ai], đặc biệt khi [bối cảnh làm tăng tác động].**

### 10.1. Ví dụ nhận diện sai

> Dữ liệu điểm học từ nhiều trường được nhập vào kho báo cáo. Vì mã học viên chỉ duy nhất trong từng trường nhưng pipeline bỏ mã trường, hai hồ sơ có thể bị hợp nhất. Kết quả là người hướng dẫn của B nhìn thấy điểm của A, B bị gắn nhãn hỗ trợ sai và một yêu cầu đính chính có thể sửa nhầm hồ sơ.

### 10.2. Ví dụ nhận diện lại

> Một tập thống kê khóa học được chia sẻ ngoài tổ chức sau khi bỏ tên và email. Vì các tổ hợp khóa hiếm, tuổi và mốc thời gian vẫn chi tiết, bên nhận có thể ghép với danh sách khóa hoặc thông tin công khai để liên kết bản ghi với cá nhân. Điều này có thể lộ lịch học hoặc kết quả mà người đó không kỳ vọng được công bố.

### 10.3. Phải ghi cả giả định

- Có bao nhiêu học viên và nhóm hiếm?
- Người nhận thực tế biết những gì?
- Dữ liệu ngoài tổ chức có sẵn hoặc có thể mua/thu thập hợp pháp không?
- Có cần bảng ánh xạ để vận hành quyền và hỗ trợ không?
- Có nhiều bản xuất cùng người qua thời gian không?
- Có sự kiện nhận diện lại từng xảy ra hoặc được kiểm thử có kiểm soát không?
- Mục đích và điều kiện chia sẻ có được phê duyệt chưa?

**Giả định chưa xác minh phải được ghi là chưa xác minh**, không biến thành “rủi ro thấp” vì không có số liệu.

## 11. Đánh giá khả năng và mức tác động

Có thể sử dụng ma trận định tính/định lượng để **ưu tiên xử lý**, nhưng không nên nhầm một điểm tổng hợp với xác suất toán học hoặc mức tuân thủ pháp luật.

### 11.1. Khả năng xảy ra (likelihood)

Cân nhắc:

- Dữ liệu có sẵn cho những ai và trong bao lâu?
- Có định danh trực tiếp hoặc tổ hợp quasi-identifiers hiếm không?
- Có nguồn bổ trợ dễ kết hợp trong bối cảnh không?
- Cơ chế ghép hồ sơ có phụ thuộc trường không duy nhất hoặc dữ liệu thiếu không?
- Có kiểm soát quyền, kiểm tra schema, giám sát drift và review ghép không chắc chắn không?
- Đã có bản xuất hoặc dữ liệu tương tự được phát hành chưa?
- Có thể thực hiện liên kết lặp với nhiều bản xuất không?
- Mức hiểu biết, tài nguyên và động cơ của tác nhân có khả thi không?

### 11.2. Mức tác động (impact)

Cân nhắc hậu quả đối với cá nhân:

- Tiết lộ thông tin nhạy cảm hoặc riêng tư.
- Hồ sơ học tập hoặc uy tín bị gán sai.
- Bị từ chối cơ hội, nhận can thiệp không đúng hoặc bị phân biệt đối xử.
- Mất kiểm soát việc kết hợp dữ liệu giữa các mục đích.
- Nguy cơ lừa đảo, theo dõi hoặc quấy rối.
- Khó chứng minh và sửa bản ghi sai do thiếu provenance.
- Tác động kéo dài khi kết quả đã chia sẻ hoặc đưa vào mô hình.
- Rủi ro cao hơn đối với trẻ em, nhóm nhỏ hoặc người phụ thuộc.

### 11.3. Thang điểm minh họa

| Điểm | Khả năng (minh họa) | Tác động (minh họa) |
| --- | --- | --- |
| **1** | Khó xảy ra trong bối cảnh đã kiểm tra, nhiều giới hạn hiệu quả. | Hậu quả hạn chế, dễ sửa và ít lan truyền. |
| **2** | Có điều kiện nhưng tương đối khó khai thác. | Ảnh hưởng nhỏ, phạm vi hẹp, có biện pháp khắc phục. |
| **3** | Có đường xảy ra khả thi và một số bất định. | Ảnh hưởng đáng kể tới hồ sơ hoặc quyền cá nhân. |
| **4** | Nhiều điều kiện thuận lợi hoặc kiểm soát yếu. | Tiết lộ rộng hoặc quyết định sai có hậu quả lớn. |
| **5** | Đường xảy ra rõ, kiểm soát gần như thiếu hoặc đã tái diễn. | Tác động nghiêm trọng, kéo dài, khó khắc phục. |

Ví dụ **điểm ưu tiên = Likelihood × Impact** chỉ dùng cho triage nội bộ. Nếu một kịch bản được chấm 4 × 5 = 20, **không được nói có 20% khả năng xảy ra**. Thang này cũng không tự quyết định yêu cầu pháp lý hoặc chấp nhận rủi ro.

### 11.4. Độ không chắc chắn là một thành phần riêng

Hai kịch bản đều có điểm 3 nhưng khác nhau: một đã có kiểm thử chất lượng rõ, một chưa biết bên nhận dữ liệu và bộ dữ liệu bổ trợ. Nên ghi:

- **Độ tin cậy của đánh giá:** cao, trung bình, thấp.
- **Dữ liệu thiếu:** nguồn, số lượng, kết quả kiểm thử, hợp đồng.
- **Người chịu trách nhiệm giải quyết sự thiếu hụt**.
- **Điều kiện trước khi công bố/chia sẻ**.

Không mặc định “không có bằng chứng bị nhận diện lại” là “không thể nhận diện lại”.

## 12. Ví dụ tính toán và giới hạn của con số

Giả sử một báo cáo về 120 học viên chia theo **khóa học, nhóm tuổi và tuần hoàn thành**. Sau khi nhóm theo những thuộc tính này, có:

- 80 học viên nằm trong các nhóm từ 8 người trở lên.
- 30 học viên nằm trong các nhóm từ 2 đến 7 người.
- 10 học viên thuộc các tổ hợp chỉ có một bản ghi.

Trong báo cáo đang xem xét, tỷ lệ bản ghi **đơn nhất theo bộ thuộc tính đã chọn** là:

\[
\frac{10}{120}\times 100\% \approx 8{,}33\%.
\]

Con số này chỉ phản ánh **tính duy nhất trong tập và theo tập thuộc tính đang xét**. Nó **không phải xác suất người ta nhận diện được 8,33% cá nhân**, không đo mọi kiểu suy luận, và không xác nhận 110 bản ghi còn lại an toàn. Nếu bên nhận có dữ liệu bổ trợ, có thể xuất hiện đường liên kết khác; nếu dữ liệu báo cáo chỉ là thống kê tổng hợp không có bản ghi cá nhân, mô hình đánh giá lại khác.

### 12.1. Ý nghĩa của k và kích thước nhóm

Nhóm có một bản ghi là một dấu hiệu đáng xem xét; nhóm có nhiều bản ghi chưa chắc an toàn nếu một thuộc tính nhạy cảm **đồng nhất trong nhóm** hoặc có nhiều bản xuất chồng lặp. Các mô hình như **k-anonymity, l-diversity, t-closeness** hữu ích như khung đánh giá trong điều kiện phù hợp, nhưng **không có một tham số k chung bảo đảm không thể nhận diện**.

### 12.2. Vì sao không công bố bảng quá chi tiết chỉ để “minh bạch”?

Thông báo quyền riêng tư cần giải thích mục đích, dữ liệu, người nhận và quyền. Điều đó **không đồng nghĩa** phải công bố bảng dữ liệu chi tiết về các nhóm nhỏ. Có thể minh bạch về cách thống kê và những biện pháp bảo vệ mà không tiết lộ cá nhân.

## 13. Nguyên tắc kiểm soát đầu tiên: giảm dữ liệu và liên kết

Một dữ liệu không được thu hoặc không được giữ thì không thể bị liên kết lại từ chính kho đó. Tuy nhiên cần xem bản sao, bên nhận và dữ liệu phái sinh còn tồn tại.

### 13.1. Hỏi lại mục đích

Ví dụ chỉ cần đo tỷ lệ hoàn thành khóa theo tháng thì có nhất thiết phải giữ timestamp từng giây, mã học viên toàn cục và định danh thiết bị không? Nếu không, có thể **tổng hợp sớm hoặc thu ít chi tiết hơn**.

### 13.2. Giảm tập trường

- Loại bỏ định danh không dùng cho mục đích.
- Không gửi email vào event nếu một mã nội bộ giới hạn phạm vi là đủ.
- Tách dữ liệu nhận diện khỏi dữ liệu phân tích khi phù hợp.
- Hạn chế text tự do, metadata tập tin hoặc ID có thể gây liên kết ngoài dự kiến.
- Chỉ giữ kết quả phái sinh nếu thật cần, có thời hạn và đường cập nhật.

### 13.3. Giảm độ chi tiết

- Dùng nhóm tuổi nếu tuổi chính xác không cần.
- Dùng tuần/tháng thay vì timestamp giây nếu mục đích cho phép.
- Dùng nhóm khóa hoặc vùng đủ rộng thay vì giá trị hiếm khi phù hợp.
- Giảm số chiều hiển thị cùng lúc ở báo cáo.

Cần cân nhắc **độ chính xác còn đủ cho mục đích** và hậu quả nếu giảm chi tiết làm hệ thống đánh giá người học sai.

### 13.4. Giảm khả năng liên kết giữa mục đích

Dùng mã nội bộ có phạm vi theo sản phẩm/mục đích hoặc cơ chế phân tách phù hợp thay vì một định danh toàn cục đưa vào mọi bộ dữ liệu. Nếu phải liên kết để hỗ trợ quyền, giữ khả năng đó dưới **kiểm soát truy cập và mục đích rõ ràng**.

### 13.5. Giảm thời gian và số bản sao

Xác định retention cho dữ liệu gốc, bản đã biến đổi, bảng ánh xạ, bản xuất, log, cache và backup. Có thể xóa dữ liệu chi tiết sau khi đã tổng hợp đủ cho mục đích, nhưng phải cân nhắc nghĩa vụ giữ và dữ liệu cần thực hiện quyền.

## 14. Kiểm soát chống nhận diện sai

### 14.1. Định danh có phạm vi

Nếu mã học viên chỉ duy nhất trong một trường, khóa xử lý phải phản ánh **mã trường + mã học viên** hoặc một cơ chế định danh có phạm vi được duyệt. Không ghép dữ liệu đa trường bằng một thuộc tính bị hiểu lầm là duy nhất.

### 14.2. Dùng nguồn xác thực và provenance

Lưu metadata cần thiết về nơi bản ghi xuất phát, phiên bản nhập và quy tắc chuyển đổi. Khi có mâu thuẫn, dữ liệu không nên bị ghi đè âm thầm mà không để lại khả năng xác định bản nguồn.

### 14.3. Tránh ghép tự động khi không chắc chắn

Nếu thuật toán fuzzy match chỉ cho thấy hai người “có vẻ giống”, phải có vùng **cần xác minh**. Với hành động có hậu quả lớn, cân nhắc review thủ công theo quyền hạn và nguồn tin cậy, thay vì tự hợp nhất.

### 14.4. Tách việc nhận diện khỏi việc cấp quyền

Ngay cả khi đã ghép đúng một tài khoản, người đăng nhập không mặc nhiên có quyền xem mọi bản ghi liên quan; phải áp dụng **authorization theo loại dữ liệu, mục đích, vai trò và tài nguyên**. Xác minh người đại diện là bước riêng khi liên quan.

### 14.5. Phát hiện va chạm và mâu thuẫn

- Thống kê tần suất mã trùng bất thường.
- Kiểm tra các quan hệ không thể có theo nghiệp vụ.
- Cảnh báo một định danh có dữ liệu từ nhiều trường khi thiết kế không cho phép.
- Theo dõi tỷ lệ ghép thiếu hoặc ghép vượt phạm vi.
- Dùng kiểm tra nhất quán trên đường import và đồng bộ.

### 14.6. Khả năng sửa sai

Thiết kế quy trình **tách hồ sơ đã ghép nhầm**, sửa nguồn, tính lại dữ liệu suy diễn, thu hồi quyền truy cập sai và rà soát bản xuất liên quan. Cần truy vết để biết sai sót đã lan tới những hệ thống nào.

## 15. Kiểm soát chống nhận diện lại

### 15.1. Tách bảng ánh xạ

Khi bút danh hóa, giữ thông tin cho phép nối mã với danh tính ở nơi có phân quyền chặt chẽ và mục đích rõ. Nếu dữ liệu “đã bỏ tên” và bảng ánh xạ được chuyển cùng một bên, hiệu quả giảm nhận diện có thể thấp hơn kỳ vọng.

### 15.2. Chọn định danh theo phạm vi

Tránh tái sử dụng một mã ổn định xuyên tổ chức và mục đích khi không cần. Có thể thiết kế mã riêng cho từng phạm vi với quản trị liên kết chặt chẽ, nhưng vẫn cần đánh giá dữ liệu nội dung có chứa dấu hiệu nhận diện hay không.

### 15.3. Tổng hợp và giảm nhóm nhỏ

Báo cáo có nhóm nhỏ hoặc trường hợp hiếm cần đánh giá việc:

- Gộp nhóm khi không làm sai mục tiêu.
- Không công bố ô quá nhỏ hoặc các giá trị suy ra từ tổng.
- Giảm số chiều/độ chi tiết.
- Giới hạn truy vấn và bản xuất chồng lặp.
- Kiểm thử tác động tới khả năng sử dụng báo cáo.

**Ẩn một ô nhỏ chưa chắc đủ**: nếu tổng toàn bảng và các ô còn lại vẫn được công bố, người xem có thể suy ra giá trị ô ẩn bằng phép tính đơn giản. Cần đánh giá toàn bộ đầu ra.

### 15.4. Kiểm soát truy cập và môi trường xử lý

Với dữ liệu chi tiết cần dùng cho nghiên cứu, có thể cân nhắc môi trường truy cập có kiểm soát, phân quyền, giới hạn xuất dữ liệu và xem xét kết quả trước khi phát hành. **Hợp đồng không thay thế kiểm soát kỹ thuật**, nhưng có thể bổ sung nghĩa vụ về mục đích, người nhận, lưu giữ, xóa và không liên kết trái phép.

### 15.5. Kỹ thuật bảo vệ thống kê

Các biện pháp như tổng hợp, điều chỉnh dữ liệu, ngẫu nhiên hóa hoặc **differential privacy** có thể giảm một số kiểu suy luận nếu được thiết kế đúng. Tuy nhiên:

- Hiệu quả phụ thuộc cơ chế, tham số, số truy vấn và mô hình đe dọa.
- Kết quả có thể đổi độ chính xác hoặc độ hữu ích.
- Không phải mọi dữ liệu và luồng đều áp dụng được một kỹ thuật.
- Có differential privacy trên báo cáo này không chứng minh những kho nguồn hoặc bản xuất khác an toàn.

Không nên viết trong tài liệu “đã ẩn danh hoàn toàn” chỉ vì dùng một thư viện hoặc thuật toán mà chưa có đánh giá thực tế.

### 15.6. Kiểm tra đầu ra của AI

Đánh giá nguy cơ kết quả mô hình hoặc hệ thống gợi ý tiết lộ dữ liệu huấn luyện, liên kết người dùng hoặc suy ra thuộc tính nhạy cảm. Đưa kiểm soát dữ liệu đầu vào, quyền truy cập, kiểm tra kết quả và giới hạn tái sử dụng vào yêu cầu phát triển.

## 16. Đánh giá phương pháp khử định danh theo mục đích

Một phương pháp có thể giảm rủi ro trong một bối cảnh nhưng không đủ trong bối cảnh khác.

| Phương pháp | Lợi ích tiềm năng | Giới hạn cần nêu |
| --- | --- | --- |
| **Xóa tên/email** | Loại bỏ một số định danh trực tiếp. | Quasi-identifiers và nguồn bổ trợ vẫn có thể nhận diện. |
| **Bút danh hóa** | Tách định danh trực tiếp khỏi dữ liệu nghiệp vụ. | Có thể liên kết qua mã, bảng ánh xạ hoặc mẫu hành vi. |
| **Băm định danh** | Có thể giảm lộ giá trị gốc trong cấu hình phù hợp. | Đầu vào dễ đoán hoặc cùng hash có thể cho phép liên kết; không tự ẩn danh. |
| **Tổng hợp theo nhóm** | Giảm chi tiết cá nhân ở báo cáo. | Nhóm nhỏ, nhiều chiều hoặc truy vấn chồng lặp có thể suy ra thông tin. |
| **Giảm chính xác** | Hạn chế tính đặc trưng của thời gian/vị trí/tuổi. | Có thể còn tổ hợp duy nhất hoặc mất giá trị sử dụng. |
| **Suppression/generalization** | Giảm hiển thị giá trị hiếm. | Cần đánh giá suy luận từ tổng, nguồn bổ trợ và nhiều bản phát hành. |
| **Differential privacy** | Có mô hình toán học cho một số giới hạn suy luận khi triển khai phù hợp. | Cần thiết kế cơ chế, tham số và quản lý ngân sách riêng tư; không bảo vệ mọi khía cạnh dữ liệu. |
| **Dữ liệu tổng hợp/synthetic** | Có thể giảm nhu cầu cấp dữ liệu thật cho thử nghiệm. | Mô hình tạo dữ liệu có thể ghi nhớ hoặc tái tạo mẫu hiếm; cần đánh giá. |
| **Môi trường nghiên cứu có kiểm soát** | Giảm khả năng sao chép, kết hợp và phát hành dữ liệu. | Cần vận hành quyền, kiểm tra đầu ra và trách nhiệm bên nhận. |

### 16.1. Không tuyên bố “ẩn danh” chỉ từ tên kỹ thuật

Trước khi dùng từ “ẩn danh” trong thông báo hoặc hợp đồng, cần đánh giá **khả năng nhận diện trong bối cảnh thực tế** và tiêu chí pháp luật áp dụng, gồm nguồn thông tin bổ trợ, khả năng bên nhận và thay đổi qua thời gian.

Trong khi chưa đủ bằng chứng, nên mô tả chính xác rằng dữ liệu đã được **giảm định danh/bút danh hóa/tổng hợp theo cách cụ thể**, thay vì hứa không thể nhận diện trong mọi tình huống.

## 17. Tránh đánh đổi sai giữa độ chính xác và quyền riêng tư

Hai nhóm rủi ro không nên được giải quyết tách rời tuyệt đối.

### 17.1. Chỉ bỏ ID có thể tăng gán nhầm

Nếu bỏ mã học viên khỏi mọi quy trình, nhóm hỗ trợ có thể phải ghép theo tên, email và ngày sinh, dẫn đến nhầm người. Một mã nội bộ có phạm vi, bảo vệ tốt và chỉ dùng đúng nơi **có thể giảm lỗi gán nhầm** mà không cần công bố rộng.

### 17.2. Đưa ID toàn cục khắp nơi có thể tăng liên kết

Ngược lại, nếu mọi event, báo cáo, nhà cung cấp và bản xuất đều chứa một ID ổn định toàn cục, các hoạt động dễ bị nối với nhau dù không cần. Cần **phân tách mã theo mục đích và quyền truy cập**, giữ khả năng tra cứu nội bộ chỉ khi cần và hợp lệ.

### 17.3. Giải pháp phải trả lời cả hai câu hỏi

1. Làm thế nào bảo đảm dữ liệu và quyết định **đúng chủ thể**?
2. Làm thế nào bảo đảm chỉ những người/hệ thống **được phép mới có khả năng liên kết** dữ liệu trở lại chủ thể?

Đây là lý do Privacy by Design thường cần kết hợp **identity architecture, authorization, data minimization và governance**, chứ không có một cờ kỹ thuật duy nhất.

## 18. Thiết kế bảng ghép định danh an toàn hơn

### 18.1. Mô hình minh họa

~~~yaml
identity_linkage_policy:
  scope: learning_platform_multi_school
  canonical_subject_reference: internal_subject_id
  source_identity:
    fields:
      - school_id
      - school_scoped_student_id
    uniqueness_scope: per_school
  allowed_match:
    - verified_source_mapping
    - approved_user_account_binding
  disallowed_automatic_match_as_single_evidence:
    - full_name_only
    - date_of_birth_only
    - email_only_when_not_verified_for_scope
  uncertain_match:
    action: hold_for_authorized_review
    evidence: minimal_provenance
  audit:
    record_mapping_version: true
    retain_personal_evidence: according_to_approved_schedule
  correction:
    split_mismerged_records: supported
    recalculate_dependent_outputs: required
  access:
    mapping_table: restricted_to_authorized_services
    cross_purpose_linking: requires_review
  status: illustrative_not_approved
~~~

Đây là **mẫu kỹ thuật**. Hệ thống thật cần kiểm tra schema, tính duy nhất của mã trong từng nguồn, luật áp dụng và các quyền liên quan. Việc ghi “approved” trong tên trường không làm cho thao tác được phê duyệt thực sự.

### 18.2. Tại sao cần khả năng tách hồ sơ?

Một khi dữ liệu đã bị ghép nhầm, các sự kiện, báo cáo và quyết định có thể phụ thuộc vào mối ghép đó. Nếu không lưu nguồn gốc và phiên bản ánh xạ, nhóm có thể **không biết bản ghi nào cần trả về A, bản ghi nào cần trả về B**.

Khả năng sửa sai cần được thiết kế trước: phát hiện, đóng băng thao tác rủi ro khi cần, xác minh lại nguồn, tách bản ghi, cập nhật kết quả phụ thuộc và xem xét dữ liệu đã chia sẻ.

## 19. Bảo vệ đầu ra và quyền truy cập

Nhận diện lại hoặc nhận diện sai có thể biểu hiện qua một dashboard, bản xuất, API hoặc kênh hỗ trợ. Vì vậy bảo vệ cần ở cả **nguồn, đường truy vấn, đầu ra và bên nhận**.

### 19.1. Dashboard

- Phân quyền theo lớp, khóa, nhiệm vụ và tài nguyên.
- Không hiển thị dữ liệu người khác chỉ vì URL có thể đoán.
- Đánh giá ô thống kê hiếm và kết hợp nhiều bộ lọc.
- Giữ thống nhất quyền giữa màn hình, báo cáo tải xuống và API.
- Tránh hiển thị nhãn suy diễn như sự thật chắc chắn.

### 19.2. API và xuất dữ liệu

- Xác thực/ủy quyền theo từng yêu cầu và chủ thể.
- Chỉ trả trường cần thiết cho mục đích được phê duyệt.
- Không lấy dữ liệu theo email tự khai mà bỏ qua ranh giới tài khoản.
- Kiểm tra dữ liệu trộn nhiều người trước khi tạo bản xuất.
- Gắn data contract và kiểm soát schema tại điểm chia sẻ.
- Quản lý thời hạn truy cập, đường dẫn tải và điểm đến của dữ liệu xuất.
- Log tối thiểu, không ghi nguyên payload cá nhân vào lỗi.

### 19.3. Bên thứ ba

Trước khi chia sẻ, phải kiểm tra:

- Dữ liệu nào được chuyển, mục đích và vai trò bên nhận.
- Những dữ liệu bổ trợ nào bên nhận có hoặc dễ tiếp cận.
- Bên nhận có được dùng mã liên kết qua nhiều tập không.
- Điều kiện không tái nhận diện hoặc không tái sử dụng khi phù hợp.
- Kiểm soát truy cập, lưu giữ, xóa, kiểm toán và hỗ trợ quyền.
- Những yêu cầu về chuyển giao và biện pháp theo luật áp dụng.

**Một điều khoản “không tái nhận diện” trong hợp đồng không khiến rủi ro bằng không**. Vẫn cần đánh giá kỹ thuật, mức dữ liệu chuyển, kiểm soát và khả năng kiểm chứng.

## 20. Rủi ro trong xử lý quyền của chủ thể dữ liệu (DSAR)

Xác minh danh tính và liên kết hồ sơ đúng có vai trò đặc biệt quan trọng khi đáp ứng quyền truy cập, đính chính, xóa, hạn chế và các quyền khác theo pháp luật áp dụng.

### 20.1. Gán nhầm có thể tạo vi phạm thứ cấp

Giả sử người A yêu cầu truy cập dữ liệu tiến độ. Nhóm hỗ trợ tìm theo họ tên và trả cả hồ sơ của người B trùng tên. Lúc đó chính **quy trình thực hiện quyền** đã trở thành nguồn tiết lộ dữ liệu.

Giả sử một yêu cầu xóa được gắn nhầm định danh và xóa chứng chỉ của B. Rủi ro không chỉ là bảo mật mà còn là tính toàn vẹn, quyền lợi và khả năng khôi phục.

### 20.2. Xác minh người yêu cầu không đủ nếu ghép dữ liệu sai

Cần hai lớp kiểm soát:

1. **Người gửi yêu cầu đúng chủ thể hoặc đại diện có thẩm quyền** trong phạm vi áp dụng.
2. **Các bản ghi được tìm thấy thực sự liên quan tới chủ thể đó** và không lẫn dữ liệu người khác.

Một phiên đăng nhập hợp lệ không tự chứng minh thuật toán ghép hồ sơ đã chính xác. Đặc biệt cần xem dữ liệu nhập từ đối tác, tài khoản cũ và hồ sơ dùng chung.

### 20.3. Quy trình ứng xử khi phát hiện nghi ngờ ghép nhầm

- Không xuất hoặc xóa theo kết quả ghép đang bị nghi ngờ nếu có nguy cơ gây hại.
- Xác minh nguồn, lịch sử ánh xạ và quyền tiếp cận.
- Chỉ yêu cầu thêm bằng chứng khi tương xứng; không thu giấy tờ mặc định.
- Phân biệt yêu cầu đang xử lý và vụ việc chất lượng dữ liệu/có thể là sự cố.
- Giải thích bước tiếp theo, thời hạn và ngoại lệ theo luật áp dụng.
- Sửa hồ sơ, kết quả phụ thuộc và xem xét người nhận đã có dữ liệu sai.
- Lưu bằng chứng tối thiểu về quyết định và khắc phục.

**Không tự coi việc yêu cầu thêm thông tin luôn làm dừng thời hạn pháp lý**; phải căn cứ quy định áp dụng.

## 21. Dữ liệu AI và nguy cơ nhận diện sai/nhận diện lại

Các hệ thống phân tích và AI có thể khuếch đại cả hai rủi ro.

### 21.1. Đầu vào bị gán sai

Nếu một mô hình được huấn luyện hoặc chạy suy luận trên những hồ sơ đã ghép nhầm, nhãn tạo ra có thể **sai về người**. Độ chính xác mô hình trung bình tốt không sửa được lỗi provenance của từng bản ghi.

### 21.2. Kết quả có thể tiết lộ thêm

Một điểm dự đoán về mức hỗ trợ, thành tích hoặc sở thích có thể liên quan đến cá nhân, và khi được ghép với báo cáo khác sẽ làm tăng tác động. Không nên gọi output của model là “không cá nhân” chỉ vì nó là một con số.

### 21.3. Embedding hoặc vector không tự ẩn danh

Một biểu diễn số có thể còn mang tín hiệu về dữ liệu nguồn và cho phép so khớp hoặc suy luận trong một số bối cảnh. Cần đánh giá khả năng liên kết và người nhận, không chỉ kiểm tra cột không có tên.

### 21.4. Mô hình chia sẻ bên ngoài

Nếu gửi hồ sơ hoặc kết quả tới nhà cung cấp AI, cần xem:

- Những trường nào đi qua API và log.
- Nhà cung cấp có thể dùng dữ liệu vào hoạt động nào.
- Có khả năng kết hợp dữ liệu với nguồn khác không.
- Retention, mục đích và điều kiện hợp đồng.
- Kiểm tra đầu ra và các hạn chế liên quan đến quyền của cá nhân.
- Việc tái sử dụng cho huấn luyện hoặc phân tích khác có được phép trong bối cảnh không.

### 21.5. Quyết định có tác động

Khi mô hình ảnh hưởng chứng chỉ, học bổng hoặc cơ hội tiếp cận, cả **gán nhầm** và **suy luận sai** cần được đánh giá cùng khả năng giải thích, xem xét lại và các quyền áp dụng. Không giải quyết bằng một nút consent chung mà bỏ qua tính cần thiết và tác động.

## 22. Log, môi trường thử nghiệm, sao lưu và dữ liệu lịch sử

### 22.1. Log có thể chứa khóa liên kết

Một API có thể loại email khỏi payload chính nhưng log vẫn chứa mã thiết bị, mã truy vấn, URL hoặc chuỗi định danh đầy đủ. Khi các log được tập trung, nhiều luồng tách biệt có thể được liên kết ngoài phạm vi mong muốn.

**Yêu cầu:** kiểm soát trường log, redaction, phân quyền, thời hạn và không tự ghi dữ liệu nghiên cứu/DSAR vào log chung.

### 22.2. Dữ liệu thật trong staging

Sao chép dữ liệu học viên sang môi trường test có thể mang cả định danh gốc lẫn bảng ánh xạ. Dù database ở staging không truy cập công khai, số người và hệ thống có quyền có thể nhiều hơn. Ưu tiên dữ liệu giả hoặc dữ liệu giảm nhận diện đã đánh giá khi phù hợp.

### 22.3. Bản sao lưu và phục hồi

Backup có thể giữ:

- Bảng ánh xạ định danh cũ.
- Hồ sơ từng được ghép nhầm.
- Kết quả suy diễn đã sửa hoặc đã xóa.
- Dữ liệu đã giảm nhận diện trước một lần công bố.

Sau phục hồi, cần có cơ chế khôi phục đúng trạng thái sửa/xóa và kiểm tra quyền. **Khôi phục thành công về kỹ thuật không tự chứng minh dữ liệu sau phục hồi đúng và riêng tư.**

### 22.4. Rủi ro tăng theo thời gian

Một tập dữ liệu trước đây khó liên kết có thể trở nên dễ liên kết hơn khi xuất hiện nguồn bổ trợ mới, khi quy mô dữ liệu chia sẻ tăng hoặc khi kỹ thuật phân tích thay đổi. Vì thế đánh giá rủi ro nhận diện lại cần **điều kiện rà soát lại**, không phải một kết luận “an toàn vĩnh viễn”.

## 23. Đưa rủi ro vào PIA/DPIA

PIA/DPIA là phương tiện đánh giá tính cần thiết, tác động đối với cá nhân và biện pháp giảm thiểu, nếu khung pháp lý hoặc chương trình quản trị yêu cầu. Nên sàng lọc **trước khi công bố dữ liệu hoặc đưa mô hình vào quyết định**, khi còn có thể thay đổi thiết kế.

### 23.1. Câu hỏi PIA cho nhận diện sai

- Những định danh nào được dùng, phạm vi duy nhất ở đâu?
- Có nguồn nhập từ trường/đối tác với cấu trúc khác nhau không?
- Khi ghép không chắc chắn, hệ thống tự xử lý hay có bước review?
- Có các quyết định có tác động hoặc dữ liệu nhạy cảm bị ảnh hưởng không?
- Có thể phát hiện, tách, sửa và khắc phục hậu quả ghép nhầm không?
- Việc thực hiện quyền truy cập/xóa có kiểm tra đúng bản ghi và người nhận không?

### 23.2. Câu hỏi PIA cho nhận diện lại

- Loại dữ liệu nào sẽ chia sẻ/công bố và ở độ chi tiết nào?
- Có quasi-identifiers, nhóm hiếm, timestamp chi tiết, chuỗi hành vi không?
- Ai có thể tiếp cận, có nguồn bổ trợ nào, có thể liên kết qua nhiều bản xuất không?
- Công bố có thể đảo ngược hay dữ liệu sẽ tồn tại ngoài kiểm soát?
- Kỹ thuật giảm nhận diện có bằng chứng đánh giá trong bối cảnh thực tế không?
- Có giới hạn mục đích, quyền, hợp đồng, kiểm tra đầu ra và lịch giữ không?
- Có thể đạt mục đích bằng dữ liệu ít chi tiết hơn hoặc cách truy cập an toàn hơn không?

### 23.3. Đánh giá quyền và minh bạch

Thông tin về xử lý phải phù hợp với **privacy notice** và cơ chế lựa chọn/consent khi luật áp dụng yêu cầu. Tuy nhiên, thông báo “dữ liệu có thể bị liên kết lại” **không tự làm một hoạt động chia sẻ rủi ro cao trở nên hợp lệ**. Cần xem mục đích, căn cứ/điều kiện, tối thiểu hóa và khả năng giảm rủi ro trước.

### 23.4. Quyết định trước triển khai

Kết quả PIA/rà soát có thể yêu cầu:

- Không chia sẻ tập dữ liệu chi tiết.
- Chỉ cho truy cập trong môi trường kiểm soát.
- Bỏ các trường hiếm hoặc giảm độ chi tiết.
- Thay quy tắc ghép tự động bằng xác minh tương xứng.
- Xác định lại mục đích và loại bỏ dữ liệu không cần.
- Thay mô hình sử dụng dữ liệu hoặc bỏ quyết định tự động có tác động.
- Chưa phát hành cho tới khi biện pháp và điều kiện liên quan hoàn tất.

Không phải mọi rủi ro đều có thể được “chấp nhận” chỉ bằng chữ ký nếu hoạt động chưa có cơ sở hoặc vi phạm điều kiện bắt buộc.

## 24. Đánh giá rủi ro còn lại và trách nhiệm phê duyệt

**Rủi ro ban đầu (inherent risk)** phản ánh kịch bản trước khi tính các kiểm soát dự kiến. **Rủi ro còn lại (residual risk)** phản ánh đánh giá sau khi các biện pháp đã thực sự được triển khai và kiểm chứng.

Ví dụ:

| Biện pháp | Kết quả dự kiến | Bằng chứng cần |
| --- | --- | --- |
| Giữ mã trường cùng mã học viên. | Giảm ghép nhầm liên trường. | Contract, uniqueness test, dữ liệu nhập thử. |
| Chặn fuzzy match không chắc chắn. | Giảm hợp nhất sai. | Test threshold, hàng đợi review, log quyết định. |
| Bỏ timestamp chính xác trong báo cáo. | Giảm tổ hợp nhận diện đặc trưng. | Output schema và rà soát rủi ro liên kết. |
| Không công bố nhóm quá nhỏ. | Giảm suy luận từ bản thống kê. | Kiểm thử output và các tổng có thể suy ra. |
| Phân quyền với bảng ánh xạ. | Giảm khả năng nối mã với danh tính. | Kiểm thử truy cập, audit và retention. |
| Hạn chế và kiểm tra dữ liệu xuất. | Giảm chia sẻ không cần/ngoài phạm vi. | Data contract, vendor review, kiểm tra mẫu xuất. |
| Có đường sửa bản ghi và kết quả suy diễn. | Giảm hậu quả khi gán nhầm đã xảy ra. | Data lineage, test sửa/tách hồ sơ. |

Nếu kiểm soát chỉ nằm trong kế hoạch mà chưa có bằng chứng, **không nên tự hạ điểm rủi ro như thể đã hoạt động**. Đánh giá còn lại cần ghi người chịu trách nhiệm, giả định và mốc rà soát.

## 25. Ví dụ xuyên suốt: phát hành dữ liệu học tập cho nghiên cứu

**Bối cảnh giả định:** nền tảng muốn chia sẻ dữ liệu để một nhóm nghiên cứu đánh giá hoạt động học tập. Dữ liệu nguồn gồm tên, mã trường, mã học viên, lớp, độ tuổi, mã khóa, thời gian hoàn thành và điểm số.

Nhóm đề xuất bỏ tên/email rồi phát hành bảng chi tiết cho đối tác.

### 25.1. Bước 1 — Xác định mục đích thật

Mục tiêu nghiên cứu là so sánh **tỷ lệ hoàn thành giữa các nhóm khóa**, không nhất thiết đánh giá từng cá nhân. Cần hỏi:

- Có cần một dòng cho mỗi học viên không?
- Có cần thời điểm hoàn thành đến giây không?
- Đối tác có cần mã học viên ổn định qua nhiều khóa không?
- Có thể chỉ gửi thống kê theo nhóm đủ lớn?
- Việc dùng dữ liệu nguồn và chia sẻ có cơ sở/điều kiện phù hợp không?

### 25.2. Bước 2 — Xem hai rủi ro cùng lúc

**Nhận diện sai:** nếu nhiều trường cùng dùng mã 1234, việc gộp mà bỏ mã trường có thể tạo dòng điểm sai. Báo cáo nghiên cứu không chỉ sai về quyền riêng tư mà còn sai về khoa học.

**Nhận diện lại:** nếu bảng giữ lớp hiếm và ngày hoàn thành cụ thể, đối tác có thể biết một cá nhân trong lớp đó thông qua danh sách bên ngoài. Dù không có tên, bảng vẫn có thông tin về điểm số cá nhân.

### 25.3. Bước 3 — So sánh lựa chọn

| Phương án | Dữ liệu chuyển | Rủi ro cần đánh giá |
| --- | --- | --- |
| **A: Bảng từng cá nhân đã bỏ tên** | Điểm, lớp, tuổi, thời điểm và mã bút danh. | Liên kết lại qua tổ hợp thuộc tính và mã ổn định. |
| **B: Thống kê nhóm** | Tỷ lệ hoàn thành theo nhóm phù hợp. | Nhóm nhỏ, các tổng chồng lặp và khả năng suy ra ô bị ẩn. |
| **C: Nghiên cứu trong môi trường kiểm soát** | Không xuất bảng chi tiết; truy cập có giới hạn và kiểm tra đầu ra. | Phân quyền, log, kiểm soát truy vấn, an toàn vận hành. |
| **D: Không chia sẻ dữ liệu cá nhân** | Chỉ kết quả được kiểm tra hoặc không chuyển dữ liệu. | Có thể giảm mạnh rủi ro nhưng cần xem có đáp ứng mục tiêu không. |

Không nên kết luận phương án B/C tự động hợp pháp hoặc ẩn danh. Tổ chức cần đánh giá dữ liệu cụ thể, nguồn bổ trợ, hợp đồng, kỳ vọng người học, quyền, mục đích và quy định áp dụng.

### 25.4. Bước 4 — Yêu cầu trước khi phát hành

- Có mục đích nghiên cứu và điều kiện xử lý được đánh giá.
- Dữ liệu nguồn được kiểm tra định danh có phạm vi.
- Trường không cần thiết được loại hoặc giảm độ chi tiết.
- Đánh giá nhóm hiếm, kết hợp quasi-identifiers và đầu ra có thể suy luận.
- Xem các bản xuất trước đây và dữ liệu bổ trợ của bên nhận.
- Xác định người nhận, quyền, hợp đồng, retention và hỗ trợ DSAR.
- Có kiểm thử độc lập, ghi nhận rủi ro còn lại và người phê duyệt.
- Chỉ chia sẻ khi các điều kiện được đáp ứng; nếu chưa đủ, giữ trạng thái chưa phát hành.

## 26. Sổ đăng ký rủi ro mẫu (risk register)

Một sổ đăng ký cần lưu **rủi ro có chủ thể và hậu quả cụ thể**, không chỉ một mã số.

~~~yaml
privacy_risk:
  risk_id: PRIV-RISK-REID-004
  scenario: "Nhận diện lại học viên qua tổ hợp khóa hiếm và thời gian chi tiết"
  processing_activity: learning_research_export
  data_subjects:
    - learner
  data_categories:
    - course_code
    - age_band
    - completion_time
    - assessment_result
  event: auxiliary_dataset_linkage
  affected_rights_and_harms:
    - unintended_disclosure_of_learning_outcomes
    - unexpected_cross_purpose_linkage
  initial_assessment:
    likelihood: requires_evidence
    impact: requires_evidence
    uncertainty: high
  existing_controls:
    - direct_identifiers_removed
  proposed_controls:
    - review_need_for_record_level_export
    - reduce_time_granularity
    - assess_small_and_overlapping_groups
    - restrict_data_recipient_and_outputs
    - define_and_test_retention
  residual_assessment:
    status: pending_implementation_and_validation
  owner: assigned_privacy_risk_owner
  processing_conditions_review: pending
  evidence:
    data_inventory_ref: pending
    output_risk_test_ref: pending
    vendor_review_ref: pending
  release_gate: blocked_until_conditions_met
  review_triggers:
    - new_recipient
    - new_auxiliary_dataset
    - additional_export
    - new_fields
    - new_usage_purpose
~~~

Các giá trị này **chỉ minh họa**, không là kết quả kiểm thử hoặc căn cứ phê duyệt. Khi chưa có dữ kiện, phải giữ trạng thái chờ; không tự viết một điểm số thấp để làm hồ sơ đẹp.

### 26.1. Sổ rủi ro cho nhận diện sai

Tối thiểu cần nêu nguồn mã, trường tạo xung đột, hệ thống ghép, hậu quả dự kiến, cơ chế phát hiện, cách sửa sai và các hệ thống phụ thuộc. Nên gắn một người chịu trách nhiệm với **kiểm thử định danh**, không chỉ nhóm bảo mật chung.

## 27. Chuyển biện pháp thành yêu cầu và acceptance criteria

Một cam kết “sẽ tránh ghép nhầm và ngăn nhận diện lại” không kiểm thử được. Cần ràng buộc bằng yêu cầu cụ thể.

### 27.1. Yêu cầu nhận diện đúng

- Mọi sự kiện học tập sử dụng định danh chủ thể đã xác minh trong phạm vi được duyệt.
- Định danh chỉ duy nhất theo trường phải luôn đi kèm mã trường khi nhập và ghép.
- Không hợp nhất tự động hồ sơ khi tín hiệu duy nhất là tên hoặc một thuộc tính dễ trùng.
- Mối ghép không chắc chắn phải có trạng thái chờ và phương án review.
- Có đường hoàn nguyên, sửa dữ liệu nguồn và tính lại kết quả phụ thuộc.

### 27.2. Yêu cầu giảm khả năng nhận diện lại

- Bản xuất chỉ chứa những trường thực sự cần cho mục đích đã duyệt.
- Không gửi bảng ánh xạ cùng tập dữ liệu chia sẻ ngoài phạm vi cho phép.
- Tập thống kê phải được kiểm tra nhóm nhỏ, bản xuất chồng lặp và nguồn bổ trợ liên quan.
- Người nhận không được tự do truy cập toàn bộ dữ liệu nếu có phương án cấp quyền giới hạn đủ dùng.
- Thay đổi trường, mục đích, người nhận hoặc độ chi tiết kích hoạt rà soát lại rủi ro.
- Kết luận về mức giảm nhận diện phải có bằng chứng và phạm vi, không hứa “không thể tái nhận diện”.

### 27.3. Kịch bản Given–When–Then

~~~gherkin
Feature: Liên kết đúng người và giảm rủi ro nhận diện

  Scenario: Hai trường có cùng mã học viên
    Given trường A và trường B đều có học viên mang mã 00124
    When dữ liệu được nhập vào kho tiến độ
    Then hệ thống không hợp nhất hồ sơ chỉ dựa trên mã 00124
    And mỗi bản ghi giữ đúng nguồn và định danh có phạm vi
    And báo cáo không lẫn dữ liệu của hai học viên

  Scenario: Ghép hồ sơ không đủ bằng chứng
    Given hai bản ghi có tên và ngày sinh giống nhau
    And nguồn xác minh chưa đủ để khẳng định cùng một người
    When tác vụ hợp nhất tài khoản chạy
    Then hệ thống không tự gộp dữ liệu hoặc chuyển quyền truy cập
    And trường hợp được chuyển tới bước review có kiểm soát

  Scenario: Bản xuất nghiên cứu chứa nhóm hiếm
    Given tập dữ liệu có trường chi tiết cho khóa hiếm
    When chuẩn bị bản xuất cho bên nhận được đề xuất
    Then quy trình đánh giá nguy cơ nhận diện lại phải xem tổ hợp thuộc tính
    And các nhóm nhỏ, nguồn bổ trợ và bản xuất chồng lặp được rà soát
    And không công bố bản xuất chưa đạt điều kiện được phê duyệt

  Scenario: Sửa bản ghi sau ghép nhầm
    Given dữ liệu tiến độ của A đã bị gắn nhầm vào B
    When kết quả xác minh nguồn được phê duyệt
    Then hệ thống tách hoặc sửa liên kết theo quy trình
    And rà soát các kết quả suy diễn, bản xuất và người nhận phụ thuộc
    And ghi bằng chứng khắc phục tối thiểu
~~~

Các scenario là **mẫu kiểm thử nghiệp vụ**. Ngưỡng chấp nhận, chính sách review và tiêu chí phát hành phải được xác định từ hoạt động thật, không mặc định chỉ cần một test pass là đủ.

## 28. Kiểm thử rủi ro nhận diện lại có trách nhiệm

Khi đánh giá dữ liệu được giảm nhận diện, nhóm có thể kiểm tra các tổ hợp hiếm, khả năng liên kết trong phạm vi đã được phép và khả năng suy luận từ báo cáo. Cần tổ chức **kiểm thử có thẩm quyền, giới hạn mục đích và không tự tạo hành vi xâm phạm dữ liệu thật của cá nhân**.

### 28.1. Thiết lập phạm vi an toàn

- Chỉ dùng dữ liệu được phép hoặc bộ giả lập phù hợp với mục đích thử nghiệm.
- Xác định nguồn bổ trợ được phép xem xét trong mô hình đe dọa.
- Không thử xác định danh tính thật của cá nhân ngoài phạm vi được phê duyệt.
- Bảo vệ kết quả và bằng chứng test; không phát tán danh sách người có thể nhận diện.
- Có điều kiện dừng nếu phát hiện nguy cơ tiết lộ hoặc sai phạm.
- Báo cáo tập trung **đường rủi ro, mức tác động và biện pháp giảm**, không xây danh sách danh tính được khôi phục.

### 28.2. Kiểm tra độ duy nhất và liên kết

Có thể xem phân bố kích thước nhóm, những tổ hợp quasi-identifiers hiếm và tác động của độ chi tiết. Khi dùng dữ liệu thật, cần giảm mức hiển thị trong kết quả kiểm thử và tuân thủ phân quyền.

Kết quả “không thấy tổ hợp duy nhất theo các trường đã chọn” chỉ là một phần bằng chứng; không chứng minh các nguồn bổ trợ, thuộc tính khác hoặc hành vi tương lai không thể liên kết.

### 28.3. Kiểm tra bộ báo cáo, không chỉ từng bảng

Hai báo cáo có tổng/nhóm chồng lặp có thể cùng tiết lộ thông tin dù riêng từng báo cáo có ngưỡng nhóm. Cần quản trị **lịch sử truy vấn và tập đầu ra đã phát hành** trong phạm vi phù hợp.

### 28.4. Kiểm tra sau thay đổi

Nếu sản phẩm mở khóa học mới chỉ có vài học viên, một báo cáo trước đây an toàn có thể trở nên nhạy cảm. Nếu bổ sung trường ngày hoặc người nhận mới, phải đánh giá lại. Test nhận diện lại **không phải chỉ làm một lần**.

## 29. Chỉ số theo dõi và tín hiệu cảnh báo

Các chỉ số cần gắn với việc **giảm khả năng tổn hại** và phát hiện drift, không chỉ đếm số tệp đã xóa tên.

| Chỉ số | Cách theo dõi minh họa | Lưu ý |
| --- | --- | --- |
| **Tỷ lệ ghép hồ sơ cần review** | Số trường hợp có tín hiệu chưa đủ / tổng đề nghị ghép. | Tỷ lệ tăng có thể phản ánh phát hiện tốt hơn, không tự là chất lượng kém. |
| **Số vụ gán nhầm được xác minh** | Các sự cố ghép sai có bằng chứng. | Theo dõi hậu quả và hệ thống đã bị ảnh hưởng. |
| **Độ bao phủ kiểm tra định danh có phạm vi** | Luồng nhập/ghép được test / tổng luồng liên quan. | Cần gồm ETL, CSV, API và kho báo cáo. |
| **Số bản xuất được rà soát re-identification** | Bản xuất đã đánh giá / tổng bản xuất thuộc diện xem xét. | Không xem bản xuất chưa kiểm kê là an toàn. |
| **Số nhóm hiếm chưa xử lý** | Phát hiện qua đánh giá báo cáo và nguồn bổ trợ. | Không dùng một ngưỡng số lượng cho mọi dữ liệu. |
| **Tỷ lệ dữ liệu chia sẻ có mục đích/recipient rõ** | Luồng có phê duyệt liên quan / tổng luồng. | Phải kiểm tra cấu hình thật. |
| **Tỷ lệ kiểm soát được xác minh** | Biện pháp có test/bằng chứng / biện pháp cam kết. | Không coi kế hoạch là đã hoạt động. |
| **Độ bao phủ sửa dữ liệu phụ thuộc** | Pipeline phái sinh có đường sửa/tính lại / tổng pipeline liên quan. | Quan trọng khi nhận diện sai lan sang AI. |
| **Tuổi dữ liệu và bản xuất** | Tập còn lưu vượt lịch dự kiến. | Phải xét ngoại lệ giữ hợp lệ và backup. |
| **Số review kích hoạt do thay đổi** | Mục đích, trường, đối tác, khu vực mới. | Đếm đúng thay đổi đáng kể, không chỉ văn bản. |

Không nên tối ưu chỉ số “0 lỗi được phát hiện” bằng cách ngăn báo lỗi. Cần cơ chế ghi nhận sai sót, khắc phục và đánh giá tác động thực tế.

## 30. Những ngộ nhận cần tránh

| Ngộ nhận | Vì sao sai hoặc thiếu | Cách đánh giá đúng |
| --- | --- | --- |
| **“Xóa tên là ẩn danh.”** | Thuộc tính kết hợp có thể nhận diện lại. | Kiểm tra quasi-identifiers, nguồn bổ trợ và bối cảnh. |
| **“Hash email nên không ai liên kết được.”** | Mã ổn định hoặc đầu vào có thể đoán còn liên kết được. | Đánh giá cách tạo, phạm vi, bảng ánh xạ và bên nhận. |
| **“Có 5 người trong nhóm là an toàn.”** | Nhóm vẫn có thể đồng nhất thuộc tính nhạy cảm hoặc bị suy từ nhiều báo cáo. | Đánh giá toàn bộ đầu ra và mô hình đe dọa. |
| **“Không có ID thì không có dữ liệu cá nhân.”** | Dữ liệu vẫn có thể liên quan đến người nhận diện được. | Đánh giá singling out, linkability và inference. |
| **“Chỉ hacker mới nhận diện lại.”** | Bên nhận hợp lệ có thể liên kết ngoài mục đích. | Xem cả người dùng nội bộ, đối tác và nguồn bổ trợ. |
| **“Hai người cùng tên là cùng hồ sơ.”** | Tên không đủ duy nhất. | Dùng định danh có phạm vi và nguồn đáng tin. |
| **“Ghép càng nhiều càng tốt.”** | False match tăng tổn hại và làm sai quyết định. | Dùng ngưỡng, vùng không chắc chắn và sửa sai. |
| **“Xác thực đúng là xuất dữ liệu đúng.”** | Kho dữ liệu có thể đã ghép nhầm. | Kiểm tra danh tính và liên kết bản ghi riêng. |
| **“Mã định danh toàn cục giải quyết mọi việc.”** | Tăng khả năng liên kết ngoài mục đích. | Thiết kế phạm vi định danh và quyền liên kết. |
| **“Dữ liệu đã được AI biến đổi nên an toàn.”** | Vector, nhãn và mô hình có thể còn tín hiệu liên kết. | Đánh giá nguồn, kết quả, người nhận và khả năng suy luận. |
| **“Ký cam kết không tái nhận diện là đủ.”** | Điều khoản không tự giảm khả năng kỹ thuật. | Bổ sung tối thiểu hóa, phân quyền và kiểm thử. |
| **“Không xảy ra lần nào nên rủi ro bằng 0.”** | Có thể chưa phát hiện hoặc chưa xét nguồn bổ trợ. | Ghi bất định, thử nghiệm có kiểm soát và trigger review. |
| **“PIA xong thì không cần xem lại.”** | Dữ liệu, nguồn bổ trợ và người nhận thay đổi. | Có lịch và điều kiện rà soát lại. |
| **“Có consent thì mọi kiểu chia sẻ đều được.”** | Consent có phạm vi; nghĩa vụ về mục đích, tối thiểu hóa và bảo vệ vẫn áp dụng. | Đánh giá riêng từng mục đích, điều kiện và bên nhận. |
| **“Một cờ đã khử định danh là đủ.”** | Không nói kỹ thuật, bối cảnh và rủi ro còn lại. | Có hồ sơ, bằng chứng, owner và phạm vi đánh giá. |

## 31. Tình huống luyện tập

### Tình huống A — Hai học viên trùng tên

Hai người ở các lớp khác nhau có cùng họ tên và ngày sinh. Hệ thống báo cáo tự động hợp nhất điểm của họ.

**Câu hỏi:** Đây là nhận diện sai hay nhận diện lại? Những kiểm soát nào bị thiếu?

**Gợi ý:** Đây là **nhận diện sai**. Kiểm tra định danh có phạm vi, nguồn dữ liệu, logic ghép, review khi không chắc chắn và đường sửa kết quả phái sinh. Cần rà soát đã có ai xem hoặc nhận dữ liệu sai không.

### Tình huống B — Dataset bỏ email

Một tập nghiên cứu đã xóa tên/email nhưng giữ nhóm tuổi, khóa học rất hiếm, mốc hoàn thành đến phút và điểm số.

**Câu hỏi:** Có thể gọi dữ liệu này là ẩn danh không?

**Gợi ý:** Chưa thể kết luận. Cần đánh giá tổ hợp quasi-identifiers, nhóm hiếm, dữ liệu bổ trợ, người nhận, bản xuất trước, khả năng suy luận và điều kiện pháp lý về nhận diện. Không dùng việc xóa hai cột làm bằng chứng duy nhất.

### Tình huống C — Mã hash lặp lại

Hai đơn vị nhận tập dữ liệu khác nhau nhưng cùng chứa một mã được tạo nhất quán từ địa chỉ email.

**Câu hỏi:** Rủi ro phát sinh là gì?

**Gợi ý:** Các đơn vị có thể liên kết bản ghi qua mã ổn định, kể cả khi chưa biết email gốc. Cần đánh giá việc dùng mã theo phạm vi, cách tạo mã, người có khả năng liên kết và lý do chia sẻ.

### Tình huống D — Báo cáo lớp rất nhỏ

Một dashboard công khai thống kê số người cần hỗ trợ trong lớp chỉ có ba học viên, cùng với các bộ lọc tuổi và môn học.

**Câu hỏi:** Vì sao chỉ hiển thị số tổng chưa đủ bảo vệ?

**Gợi ý:** Bộ lọc có thể tạo nhóm nhỏ hoặc nhóm đơn nhất, cho phép suy ra kết quả về một người. Kiểm tra toàn bộ tập báo cáo, tổng chồng lặp và người biết danh sách lớp. Cân nhắc giảm chi tiết, hạn chế công bố hoặc truy cập có kiểm soát.

### Tình huống E — Sửa sai nhưng model vẫn sai

Một hồ sơ tiến độ bị gán nhầm từ tháng trước đã được sửa trong cơ sở dữ liệu chính, nhưng điểm dự đoán trên dashboard cố vấn vẫn chưa đổi.

**Câu hỏi:** Những biện pháp quản trị nào cần?

**Gợi ý:** Data lineage, xác định kết quả phụ thuộc, tính lại/vô hiệu nhãn, kiểm tra bên nhận/bản xuất cũ và đánh giá tác động. Sửa bản gốc không tự sửa mọi kết quả.

### Tình huống F — DSAR trả nhầm dữ liệu

Học viên yêu cầu bản sao, nhân viên xác minh được đúng tài khoản nhưng công cụ export ghép dữ liệu theo tên và trả cả điểm của người khác.

**Câu hỏi:** Vì sao xác thực tài khoản chưa đủ?

**Gợi ý:** Quy trình phải kiểm tra **cả quyền của người yêu cầu và việc bản ghi thuộc đúng chủ thể**. Cần kiểm tra export, ghép mã, dữ liệu người thứ ba và an toàn giao dữ liệu; đánh giá sự cố nếu đã gửi nhầm.

### Tình huống G — Bảng tổng hợp và truy vấn chồng lặp

Báo cáo A cho biết tổng số học viên hoàn thành khóa. Báo cáo B cho biết tổng số hoàn thành trừ một nhóm nhỏ, khiến người xem có thể suy ra kết quả của nhóm bị loại.

**Câu hỏi:** Kiểm soát ô nhỏ riêng lẻ có đủ không?

**Gợi ý:** Không. Cần xem khả năng suy ra từ nhiều đầu ra, tổng và bộ lọc. Cân nhắc điều chỉnh cách công bố, giới hạn truy vấn và quy trình kiểm tra đầu ra.

### Tình huống H — Dữ liệu nghiên cứu của trẻ em

Một tổ chức muốn chia sẻ dữ liệu học tập chi tiết của trẻ với nhà cung cấp phân tích, kèm nhãn suy diễn về năng lực học.

**Câu hỏi:** Vì sao cần xem xét sâu?

**Gợi ý:** Đối tượng được bảo vệ đặc biệt, dữ liệu suy diễn có thể gây hệ quả, tổ hợp thông tin dễ liên kết trong nhóm nhỏ, vai trò người đại diện và các điều kiện theo luật áp dụng. Cần đánh giá tính cần thiết, lựa chọn ít dữ liệu hơn, người nhận, rủi ro và PIA/DPIA khi cần.

### Tình huống I — Đổi mục đích dữ liệu sau ba năm

Một tập dữ liệu trước đây chỉ dùng để phân tích nhóm, nay được đề xuất liên kết với hồ sơ nghề nghiệp.

**Câu hỏi:** Đánh giá rủi ro cũ có đủ không?

**Gợi ý:** Không thể mặc định. Người nhận, mục đích, nguồn bổ trợ và hậu quả thay đổi. Cần xem lại căn cứ xử lý, giới hạn mục đích, khả năng liên kết, quyền, minh bạch và biện pháp trước khi quyết định.

### Tình huống J — Staging chứa cả bảng ánh xạ

Nhóm phát triển dùng bản sao kho nghiên cứu đã thay mã trong staging, nhưng cùng môi trường chứa bảng nối mã với email thật.

**Câu hỏi:** Rủi ro nhận diện lại ở đâu?

**Gợi ý:** Khả năng liên kết được giữ trong môi trường có thể có nhiều người/quyền truy cập hơn. Cần tách/bảo vệ bảng ánh xạ, giảm dữ liệu test, phân quyền và lịch xóa; không gọi dữ liệu này là ẩn danh tuyệt đối.

## 32. Câu hỏi tự kiểm tra

**Câu 1.** Một người bị gắn điểm học của người khác. Đây thuộc nhóm rủi ro nào?

*Gợi ý:* Nhận diện sai/gán nhầm dữ liệu, có thể kéo theo tiết lộ và quyết định sai.

**Câu 2.** Dữ liệu bỏ tên và email đã chắc chắn ẩn danh chưa?

*Gợi ý:* Chưa. Cần xét quasi-identifiers, khả năng liên kết, dữ liệu bổ trợ và bối cảnh.

**Câu 3.** Vì sao dùng mã học viên toàn cục ở mọi hệ thống không luôn là giải pháp tốt?

*Gợi ý:* Có thể giảm nhầm nhưng tăng liên kết xuyên mục đích; cần định danh có phạm vi và kiểm soát quan hệ ánh xạ.

**Câu 4.** Chỉ số nhóm đơn nhất 8,33% trong ví dụ chứng minh điều gì?

*Gợi ý:* Tính duy nhất của tổ hợp thuộc tính trong dữ liệu đã xét; **không phải xác suất nhận diện lại** hoặc mức an toàn pháp lý.

**Câu 5.** Có thể dùng chữ ký cam kết của đối tác để không cần đánh giá kỹ thuật không?

*Gợi ý:* Không. Điều kiện hợp đồng có thể bổ sung nhưng không thay thế giảm dữ liệu, phân quyền và kiểm tra đầu ra.

**Câu 6.** Nhận diện sai liên quan quyền đính chính/xóa thế nào?

*Gợi ý:* Có thể sửa/xóa nhầm người hoặc bỏ sót bản ghi đúng; cần xác minh người yêu cầu và quan hệ bản ghi.

**Câu 7.** Vì sao dữ liệu suy diễn cần quản trị lineage?

*Gợi ý:* Kết quả có thể dựa trên nguồn gán nhầm hoặc đã được sửa, cần cập nhật/thu hồi ở các nơi phụ thuộc.

**Câu 8.** Một kỹ thuật bút danh hóa đã hoạt động. Có được đánh dấu rủi ro bằng 0 không?

*Gợi ý:* Không; cần xét bảng ánh xạ, mã ổn định, dữ liệu nội dung, người nhận và khả năng bổ trợ.

**Câu 9.** Vì sao dữ liệu từng được đánh giá tốt vẫn cần rà soát lại?

*Gợi ý:* Bản xuất mới, nguồn bổ trợ, bên nhận, công nghệ, luật và mục đích thay đổi theo thời gian.

**Câu 10.** Tại sao một bản PIA không thể thay thế kiểm thử schema và phân quyền?

*Gợi ý:* PIA xác định rủi ro/biện pháp; kiểm thử chứng minh biện pháp được triển khai và hoạt động trong phạm vi cụ thể.

## 33. Checklist trước khi ghép hồ sơ hoặc chia sẻ dữ liệu

### 33.1. Trước khi ghép hoặc nhận diện chủ thể

- [ ] Đã xác định rõ mục đích và căn cứ/điều kiện xử lý cho việc ghép dữ liệu.
- [ ] Đã xác định từng định danh và **phạm vi duy nhất**, không suy rằng mã chỉ có một giá trị cho toàn tổ chức.
- [ ] Nguồn và phiên bản bản ghi được ghi nhận đủ để truy vết.
- [ ] Có đánh giá rủi ro false match và false non-match trong bối cảnh thật.
- [ ] Không hợp nhất tự động dựa trên một thuộc tính dễ trùng hoặc dữ liệu chưa đáng tin.
- [ ] Có phương án review cho kết quả ghép không chắc chắn.
- [ ] Có test dữ liệu trùng tên, trùng mã giữa nguồn, thiếu dữ liệu và sửa mã.
- [ ] Có cơ chế phân quyền sau ghép, không tự mở quyền đọc dữ liệu người khác.
- [ ] Có kế hoạch tách hồ sơ, sửa dữ liệu và cập nhật kết quả suy diễn khi phát hiện sai.
- [ ] Quy trình quyền chủ thể không trả, sửa hoặc xóa hồ sơ chỉ theo kết quả tìm kiếm mơ hồ.

### 33.2. Trước khi giảm định danh hoặc chia sẻ

- [ ] Mục đích và người nhận đã được xác định, có đánh giá điều kiện xử lý và giới hạn chia sẻ.
- [ ] Đã kiểm tra có thể đạt mục đích bằng dữ liệu tổng hợp/ít chi tiết hơn không.
- [ ] Các trường trực tiếp và gián tiếp làm tăng khả năng nhận diện đã được kiểm kê.
- [ ] Đã xem tổ hợp quasi-identifiers, nhóm hiếm và chuỗi hành vi đặc trưng.
- [ ] Đã xem xét nguồn dữ liệu bổ trợ và khả năng của bên nhận ở mức hợp lý.
- [ ] Đã đánh giá khả năng nối nhiều bản xuất, truy vấn và báo cáo chồng lặp.
- [ ] Nếu bút danh hóa, bảng ánh xạ được bảo vệ và mục đích liên kết được giới hạn.
- [ ] Không coi hash, embedding, synthetic data hoặc một thuật toán là bằng chứng tự động “ẩn danh”.
- [ ] Có kiểm soát người nhận, phân quyền, hợp đồng, retention và xóa phù hợp.
- [ ] Có kiểm tra đầu ra và không công bố bản dữ liệu chưa đủ điều kiện.
- [ ] Thông báo, quyền, lựa chọn/consent và điều kiện theo luật áp dụng được xem xét.
- [ ] Có sàng lọc PIA/DPIA khi quy mô, dữ liệu hoặc rủi ro đòi hỏi.
- [ ] Rủi ro ban đầu và rủi ro còn lại được ghi tách biệt, có bằng chứng và chủ sở hữu.
- [ ] Những giả định chưa kiểm chứng có người phụ trách và không được hiểu là “đã đạt”.
- [ ] Có trigger rà soát lại khi mục đích, dữ liệu, người nhận, nguồn bổ trợ hoặc phương pháp thay đổi.

## 34. Tổng kết

**Nhận diện sai** là rủi ro **gắn dữ liệu, hoạt động hoặc quyết định với sai chủ thể**. **Nhận diện lại** là rủi ro **liên kết thông tin đã giảm yếu tố nhận diện với một cá nhân cụ thể**, có thể thông qua các trường gián tiếp, nguồn bổ trợ, hành vi đặc trưng hoặc các bản xuất kết hợp. Hai rủi ro khác nhau nhưng có thể cùng xuất hiện trong một luồng dữ liệu.

Để quản lý hiệu quả, phải đi từ **mục đích và tính cần thiết**, xác định nguồn và phạm vi định danh, kiểm tra chất lượng ghép, giảm dữ liệu/độ chi tiết, giới hạn khả năng liên kết và chia sẻ, bảo vệ bảng ánh xạ, kiểm tra đầu ra và thiết kế đường khắc phục khi dữ liệu sai. Các kiểm soát cần được xác minh ở **API, ETL, dashboard, mô hình AI, bản xuất, nhà cung cấp và quy trình quyền chủ thể**, không chỉ mô tả trên giấy.

Trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**, đây là nội dung then chốt của **đánh giá rủi ro privacy và Privacy by Design**: xác định mục đích, tối thiểu hóa, thông báo minh bạch, lựa chọn, quyền của chủ thể, quản lý bên nhận, lưu giữ/xóa và PIA/DPIA trong toàn bộ vòng đời dữ liệu.

**Bài học cuối cùng:** thiết kế tốt phải vừa **biết khi nào một bản ghi thực sự thuộc về ai**, vừa **giới hạn ai được phép nối các mảnh dữ liệu trở lại một con người**. Không gán nhầm, không mở rộng khả năng liên kết ngoài mục đích, và không gọi dữ liệu là “ẩn danh” khi chưa có đánh giá có căn cứ.
