# Rủi ro mất quyền kiểm soát dữ liệu

Một người học cung cấp email và tiến độ bài học cho nền tảng đào tạo với kỳ vọng sẽ đăng nhập và tiếp tục học. Một thời gian sau, dữ liệu được sao chép sang công cụ phân tích, gửi cho đơn vị cung cấp AI, kết hợp với bảng nhân sự và dùng để xếp hạng mức độ tham gia của từng nhân viên. Người học không biết có những luồng mới, không thể kiểm tra ai đã nhận thông tin, và khi yêu cầu ngừng xử lý thì nhóm vận hành cũng không xác định được toàn bộ bản sao cần xử lý.

Trong ví dụ này, nguy cơ quyền riêng tư không chỉ là **dữ liệu bị đánh cắp**. Ngay cả khi tất cả hệ thống đều mã hóa tốt và người truy cập đều có tài khoản hợp lệ, cá nhân vẫn có thể **mất khả năng biết, dự đoán, giới hạn hoặc tác động đến cách dữ liệu liên quan đến mình được sử dụng**. Đó là **rủi ro mất quyền kiểm soát dữ liệu** (*loss of control over personal data*).

Bài học thuộc chương **Đánh giá rủi ro privacy** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trọng tâm là cách nhận diện, phân tích và giảm rủi ro này xuyên suốt vòng đời dữ liệu: xác định mục đích, tối thiểu hóa thu thập, minh bạch, cơ sở xử lý và lựa chọn, quyền của chủ thể dữ liệu, *Privacy by Design*, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

> **Lưu ý pháp lý:** Quyền kiểm soát dữ liệu không có nghĩa cá nhân được tùy ý quyết định mọi hoạt động xử lý trong mọi hoàn cảnh. Quyền, căn cứ xử lý, trường hợp ngoại lệ, điều kiện chia sẻ và nghĩa vụ giữ dữ liệu khác nhau theo pháp luật áp dụng. Bài này trình bày **phương pháp nhận diện và quản trị rủi ro quyền riêng tư**, không đặt ra một danh sách quyền hay mức rủi ro có giá trị pháp lý chung cho mọi tổ chức, quốc gia và loại dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **mất quyền kiểm soát dữ liệu** từ góc nhìn chủ thể dữ liệu, tổ chức vận hành và các bên nhận.
2. Phân biệt rủi ro mất kiểm soát với vi phạm an ninh, mất dữ liệu, mất tính sẵn sàng và việc cá nhân chủ động cung cấp thông tin.
3. Nhận diện các tình huống: thu thập quá mức, mở rộng mục đích, chia sẻ khó truy vết, kết hợp dữ liệu, suy luận hồ sơ, lưu giữ quá lâu, khó thực thi quyền và sử dụng AI ngoài phạm vi.
4. Xây dựng **kịch bản rủi ro** có nguồn, sự kiện, điều kiện kích hoạt, nhóm người bị ảnh hưởng và hệ quả cụ thể.
5. Phân tích **khả năng xảy ra** và **mức độ tác động đến con người**, sử dụng thang đánh giá nhất quán nhưng không biến điểm số thành bằng chứng tuân thủ.
6. Thiết kế biện pháp giảm rủi ro theo Privacy by Design, trong API, pipeline, giao diện, hợp đồng và vận hành.
7. Ghi nhận **rủi ro còn lại**, trách nhiệm quyết định, kế hoạch theo dõi và tình huống buộc phải đánh giá tác động chuyên sâu.
8. Áp dụng phương pháp cho trường hợp nền tảng học tập chia sẻ dữ liệu hành vi, tạo điểm đánh giá và dùng nhà cung cấp AI.

## 2. Hiểu đúng “quyền kiểm soát dữ liệu”

### 2.1. Không phải quyền sở hữu tuyệt đối đối với mọi bản ghi

Trong ngôn ngữ sản phẩm, câu “dữ liệu là của bạn, bạn hoàn toàn kiểm soát” nghe tích cực nhưng có thể gây hiểu nhầm. Tổ chức có thể phải xử lý một số dữ liệu theo nghĩa vụ phù hợp hoặc giữ chứng cứ trong thời hạn có căn cứ; một số quyền có điều kiện và ngoại lệ.

**Quyền kiểm soát** trong phân tích rủi ro là khả năng phù hợp của người có dữ liệu để:

- **Biết** dữ liệu nào được thu, nguồn nào tạo ra và ai sử dụng.
- **Hiểu** mục đích, mối liên kết, kết quả xử lý và tác động có thể xảy ra.
- **Dự đoán hợp lý** các cách dùng tiếp trong ngữ cảnh đã được thông tin.
- **Có lựa chọn thực chất** khi luật hoặc thiết kế dịch vụ cho phép.
- **Yêu cầu và thực hiện quyền** trong các điều kiện áp dụng, ví dụ truy cập, sửa, xóa, phản đối hoặc rút lại sự đồng ý khi phù hợp.
- **Nhận phản hồi có ý nghĩa** khi phát hiện dữ liệu sai, xử lý ngoài mục đích hoặc kết quả tự động gây tác động.
- **Không bị phơi bày ngoài dự kiến** do chia sẻ, kết hợp, công khai hoặc lưu giữ không cần thiết.

Một hoạt động hợp pháp không nhất thiết cho cá nhân quyền tắt mọi xử lý. Tuy vậy, tổ chức phải **giải thích chính xác quyền và giới hạn thực tế**, không dùng thuật ngữ “kiểm soát” để tạo cảm giác an toàn không có cơ sở.

### 2.2. Tổ chức cũng có thể mất khả năng kiểm soát luồng dữ liệu

Ở góc nhìn vận hành, tổ chức mất kiểm soát khi **không biết dữ liệu đang nằm ở đâu, ai có quyền sử dụng, đang phục vụ mục đích gì và làm sao thay đổi hoặc chấm dứt xử lý**.

Ví dụ:

- Không có danh mục SDK, API hoặc đối tác nhận dữ liệu.
- Không xác định được bản sao tại data lake, object storage hoặc công cụ AI.
- Không thể liên kết một bảng dữ liệu dẫn xuất với nguồn và mục đích.
- Không có cơ chế dừng một luồng khi cá nhân thay đổi lựa chọn.
- Nhà cung cấp dùng dữ liệu cho mục đích riêng không được quản trị.
- Quy tắc xóa chỉ áp dụng cho database chính.
- Dữ liệu đã bị xóa xuất hiện lại khi restore hoặc retry.

Mất kiểm soát vận hành có thể gây mất kiểm soát đối với chủ thể dữ liệu, nhưng hai góc nhìn **không hoàn toàn giống nhau**. Một tổ chức biết rõ mọi bản sao vẫn có thể cố ý dùng dữ liệu ngoài mục đích; ngược lại một cá nhân không nhận được thông tin cũng có thể mất khả năng tự quyết dù tổ chức có inventory đầy đủ.

### 2.3. Quyền kiểm soát không đồng nghĩa với bảo mật

| Tình huống | Rủi ro bảo mật thông tin | Rủi ro quyền riêng tư/mất kiểm soát |
| --- | --- | --- |
| Hacker đánh cắp hồ sơ người học. | Có: truy cập trái phép, có thể mất bí mật và toàn vẹn. | Có thể mất kiểm soát chia sẻ, công khai hoặc sử dụng dữ liệu về sau. |
| Nhân viên có quyền truy cập hợp lệ dùng tiến độ để xếp hạng lao động ngoài mục đích. | Có thể không phải tấn công kỹ thuật. | Có: mở rộng mục đích, thiếu minh bạch, ảnh hưởng cá nhân. |
| Công cụ AI bên ngoài nhận dữ liệu theo tích hợp nhưng dùng tiếp theo điều kiện chưa được đánh giá. | Có thể truyền và lưu an toàn về mặt kỹ thuật. | Có: bên nhận/mục đích thứ cấp không được kiểm soát phù hợp. |
| Log chứa thông tin cá nhân được lưu vô hạn. | Có thể bảo vệ bằng mã hóa tốt. | Có: thời hạn không còn gắn mục đích và khó đáp ứng quyền. |
| Một người tự công khai ảnh; ứng dụng gợi ý kết nối dữ liệu ảnh với dữ liệu khác. | Có thể không có vi phạm truy cập. | Có thể có: kết hợp, suy luận và dùng ngoài kỳ vọng cần đánh giá. |
| Hệ thống mất một bản backup nhưng không có dữ liệu ra ngoài. | Có thể là vấn đề sẵn sàng/khả năng phục hồi. | Chỉ kết luận mức privacy sau khi xem dữ liệu và hệ quả với con người. |

**Bảo mật mạnh là cần thiết nhưng chưa đủ.** Mục đích, sự cần thiết, minh bạch, quyền, chia sẻ và giới hạn lưu giữ vẫn phải được quản lý.

## 3. Vì sao mất kiểm soát tạo ra tác động thực đến con người?

Rủi ro quyền riêng tư không chỉ đo bằng “công ty có thể bị phạt bao nhiêu”. Cần xem **những hệ quả đối với người có dữ liệu**.

### 3.1. Các loại tác động có thể phát sinh

| Nhóm tác động | Ví dụ minh họa |
| --- | --- |
| Tự chủ và quyền lựa chọn | Người học bị đưa vào chương trình nhắm quảng cáo từ lịch sử học mà không có lựa chọn phù hợp. |
| Danh tiếng và quan hệ xã hội | Thông tin khóa học nhạy cảm bị đưa vào báo cáo cho nhóm không liên quan. |
| Kinh tế và cơ hội nghề nghiệp | Điểm “tham gia học tập” không chính xác được dùng trong quyết định phân công hoặc đánh giá lao động. |
| Phân biệt đối xử hoặc đối xử bất lợi | Dữ liệu suy luận tạo ra nhóm người bị đánh giá thấp do các yếu tố không liên quan. |
| An toàn cá nhân | Vị trí, lịch trình hoặc thông tin liên hệ bị công khai cho người không nên biết. |
| Tâm lý và sự tin cậy | Người dùng cảm thấy bị giám sát liên tục hoặc không thể thoát khỏi việc theo dõi. |
| Danh tính và gian lận | Dữ liệu kết hợp từ nhiều nguồn giúp bên khác mạo danh hoặc lừa đảo. |
| Hạn chế thực hiện quyền | Cá nhân yêu cầu xóa nhưng không thể tìm/điều chỉnh dữ liệu ở các bên nhận. |
| Tổn hại lâu dài | Dữ liệu từ lúc nhỏ tiếp tục được dùng nhiều năm sau trong bối cảnh khác. |

Tác động có thể **trực tiếp hoặc gián tiếp**, trước mắt hoặc dài hạn, có thể xảy ra dù không có hành vi ác ý. Không cần chờ sự cố lớn mới xem xét rủi ro từ việc sử dụng dữ liệu hợp lệ về kỹ thuật nhưng ngoài kỳ vọng.

### 3.2. Ngữ cảnh quan trọng hơn nhãn dữ liệu

Email trong một bảng đăng ký thông thường có thể có tác động khác với email được kết hợp cùng dữ liệu khám sức khỏe, hoạt động chính trị, kết quả đánh giá lao động hoặc thông tin trẻ em.

Ngay cả **dữ liệu trông ít nhạy cảm** như thời điểm đăng nhập, địa chỉ IP, lịch sử xem video hay nhóm sở thích cũng có thể tạo tác động lớn khi được kết hợp và suy luận.

### 3.3. Không chỉ xem tổn hại đã xảy ra

Đánh giá rủi ro là xem **khả năng xảy ra những sự kiện hoặc hoạt động xử lý gây tác động bất lợi**, không chỉ thống kê khiếu nại hoặc vi phạm từng xảy ra. Một hệ thống chưa nhận phản ánh có thể do người dùng **không biết việc xử lý để phản ánh**.

## 4. Các cơ chế điển hình khiến dữ liệu vượt khỏi khả năng kiểm soát

### 4.1. Thu thập quá mức

Sản phẩm hỏi ngày sinh đầy đủ, số điện thoại, vị trí hoặc lịch sử tương tác trong khi chỉ cần mã tài khoản và trạng thái bài học.

Dữ liệu thừa làm tăng số nơi phải bảo vệ, cơ hội dùng lại ngoài mục đích và khối lượng xóa về sau. **Không thể bù hoàn toàn rủi ro này bằng việc viết thêm một câu vào thông báo.**

### 4.2. Mục đích bị mở rộng (*function creep/purpose creep*)

Dữ liệu dùng để tiếp tục bài học được chuyển sang phân tích năng suất nhân viên, dự báo nghỉ việc hoặc tiếp thị.

Rủi ro ở đây là **thay đổi ý nghĩa xã hội của dữ liệu**. Người học có thể sẵn sàng để hệ thống nhớ vị trí bài nhưng không dự đoán dữ liệu ấy sẽ ảnh hưởng đánh giá công việc.

### 4.3. Chia sẻ với bên nhận khó kiểm soát

Dữ liệu chuyển qua nhiều bên: công cụ gửi email, analytics, CRM, AI, nhà cung cấp phụ hoặc đối tác kinh doanh. Mỗi điểm có thể thêm bản sao, mục đích, quyền truy cập và thời hạn riêng.

**Hợp đồng hoặc mã hóa khi truyền không tự chứng minh mọi cách dùng tiếp đã được phép và có thể kiểm soát.** Phải xét vai trò thực tế, mục đích, điều kiện chuyển, cách phối hợp quyền và khả năng kết thúc xử lý.

### 4.4. Liên kết nhiều bộ dữ liệu

Một mã tài khoản giả danh có thể được liên kết với email ở hệ thống khác, dữ liệu thiết bị hoặc dữ liệu nhân sự. Những đặc điểm vốn ít nhận diện có thể trở thành **hồ sơ cá nhân chi tiết**.

Sự nguy hiểm không chỉ nằm ở từng cột dữ liệu, mà ở **khả năng liên kết, suy luận và dùng kết quả**.

### 4.5. Phân tích hành vi và tạo dữ liệu suy luận

Thuật toán có thể gán nhãn “khả năng bỏ học cao”, “không tích cực”, “quan tâm chủ đề bảo mật” hoặc điểm “mức độ tham gia”. Những nhãn này có thể sai nhưng vẫn được dùng trong quyết định.

Cá nhân có thể không biết nhãn tồn tại, không thể xem nó hoặc thiếu cơ chế sửa khi pháp luật/thiết kế yêu cầu. **Dữ liệu do hệ thống suy ra vẫn có thể là dữ liệu cá nhân** nếu liên quan đến người xác định hoặc có thể nhận diện.

### 4.6. Lưu giữ quá lâu và bản sao không tìm thấy

Một hồ sơ đã không còn cần cho mục đích ban đầu nhưng còn trong log, backup, file xuất, kho phân tích và môi trường test. Mỗi năm giữ thêm mở rộng cửa sổ xảy ra sự cố, dùng lại ngoài phạm vi hoặc mất dấu.

### 4.7. Quyền chỉ tồn tại trên giao diện

Nút “Xóa dữ liệu” chỉ cập nhật `deleted=true` ở bảng tài khoản, trong khi SDK, warehouse và nhà cung cấp tiếp tục xử lý. Người dùng nhận thông báo hoàn thành nhưng **quyết định không được thực thi toàn tuyến**.

### 4.8. Công khai hoặc lan truyền khó thu hồi

Ảnh học viên được đăng lên mạng xã hội. Người xem tải xuống, sao chép hoặc dùng công cụ tìm kiếm để lưu. Dù tổ chức gỡ bài đăng gốc, không thể hứa mọi bản sao đã được thu hồi.

**Phòng ngừa công khai không cần thiết** thường hiệu quả hơn cố xóa sau khi thông tin đã lan truyền.

### 4.9. Môi trường phát triển, hỗ trợ và công cụ AI

Nhân viên sao chép dữ liệu người thật vào môi trường thử nghiệm, ticket, prompt hoặc chatbot để debug. Nếu công cụ có quyền lưu hoặc xử lý tiếp chưa được xem xét, tổ chức tạo ra đường đi dữ liệu mới ngoài inventory chính.

### 4.10. Mất khả năng khôi phục trạng thái quyền

Một yêu cầu phản đối tiếp thị được thực hiện. Sau khi restore backup, trạng thái cũ hoặc job retry đưa người dùng trở lại phân khúc quảng cáo.

Kiểm soát không chỉ là **xóa một lần**, mà còn **không tái tạo và không dùng lại** dữ liệu cho mục đích đã bị dừng theo quyết định phù hợp.

## 5. Phân biệt sự kiện khởi phát, điểm yếu và hậu quả

Một bản mô tả rủi ro tốt cần phân biệt:

1. **Hoạt động xử lý:** tổ chức đang làm gì với dữ liệu?
2. **Điểm yếu/điều kiện:** điều gì làm mất giới hạn, thiếu minh bạch hoặc mất khả năng thực hiện quyền?
3. **Sự kiện rủi ro:** chuyện gì có thể xảy ra, do con người, hệ thống, đối tác hay thay đổi thiết kế?
4. **Người bị ảnh hưởng:** nhóm nào, có trẻ em, nhân viên hoặc người không có tài khoản không?
5. **Hệ quả:** cá nhân có thể mất khả năng biết, lựa chọn, sửa, dừng; chịu hậu quả gì?
6. **Kiểm soát hiện có và còn thiếu:** điều gì ngăn, phát hiện hoặc khắc phục?
7. **Rủi ro còn lại:** sau biện pháp, ai ra quyết định và theo dõi?

### 5.1. Mẫu câu mô tả rủi ro

> Nếu **[sự kiện/điều kiện]** xảy ra trong **[hoạt động xử lý]**, dữ liệu **[loại dữ liệu]** của **[nhóm chủ thể]** có thể được **[dùng/chia sẻ/lưu giữ]** ngoài **[mục đích/giới hạn/kỳ vọng hợp lý]**, khiến cá nhân **[mất khả năng kiểm soát nào]** và có thể chịu **[hệ quả cụ thể]**.

Ví dụ:

> Nếu pipeline học tập tự động gửi thời gian xem bài gắn mã nhân viên sang dashboard HR mà không có đánh giá mục đích riêng, nhân viên có thể bị chấm điểm từ hành vi học, không biết tiêu chí đánh giá, khó phản đối/sửa dữ liệu và có thể chịu quyết định công việc bất lợi.

### 5.2. Mô tả rủi ro quá mơ hồ

| Chưa đủ | Cụ thể hơn |
| --- | --- |
| “Rò rỉ thông tin khách hàng.” | “Export CSV chứa tiến độ và email được chia sẻ cho bên không cần biết, tạo nguy cơ theo dõi/xếp hạng người học ngoài mục đích.” |
| “AI không an toàn.” | “Prompt hỗ trợ chứa bài tập và thông tin người học được gửi cho nhà cung cấp AI ngoài luồng đã đánh giá; chưa rõ thời hạn và mục đích dùng tiếp.” |
| “Không GDPR compliant.” | “Người dùng rút lại lựa chọn marketing nhưng pipeline tiếp tục tạo phân khúc từ lịch sử học, có thể trái với giới hạn theo quy định áp dụng.” |
| “Thiếu nút xóa.” | “Không có cơ chế truy vết bản sao ở warehouse/queue/vender nên không thể kiểm chứng phạm vi xóa sau yêu cầu hợp lệ.” |
| “Dữ liệu nhạy cảm.” | “Đặc điểm hiếm trong nhóm học nhỏ kết hợp với mã phòng ban có thể tái nhận diện cá nhân trong báo cáo gọi là tổng hợp.” |

Cách viết cụ thể cho phép tìm nguyên nhân và chọn kiểm soát, thay vì chỉ điền một nhãn để xong biểu mẫu.

## 6. Lập bản đồ dòng chảy dữ liệu trước khi chấm rủi ro

Không nên chấm rủi ro chỉ dựa trên ảnh giao diện. Cần biết **dữ liệu thật sự đi đâu và được biến đổi thế nào**.

### 6.1. Các điểm trên bản đồ

| Thành phần | Câu hỏi |
| --- | --- |
| Chủ thể dữ liệu | Ai bị ảnh hưởng, có người thứ ba hoặc nhóm dễ bị tổn thương không? |
| Điểm thu | Form, API, SDK, cookie, thiết bị, đối tác, dữ liệu suy luận? |
| Dữ liệu | Trường cụ thể, mức chi tiết, độ nhạy cảm, khả năng liên kết? |
| Mục đích | Mục đích được xác định và thông tin đã cung cấp? |
| Căn cứ | Căn cứ, điều kiện và hồ sơ bằng chứng theo luật áp dụng? |
| Hệ thống xử lý | App, backend, queue, cache, log, warehouse, AI, dashboard? |
| Bên nhận | Nội bộ, nhà cung cấp, đối tác có mục đích riêng, bên phụ? |
| Quyền truy cập | Vai trò nào được xem, truy vấn, xuất hoặc kết hợp dữ liệu? |
| Thời hạn | Loại dữ liệu được giữ đến khi nào, từ sự kiện nào? |
| Quyền chủ thể | Truy cập, sửa, xóa, phản đối hoặc rút lại khi áp dụng chạy qua hệ thống nào? |
| Khôi phục | Backup, retry, CDC, replay có đưa dữ liệu bị xử lý trở lại không? |
| Giám sát | Ai biết có luồng mới, xuất dữ liệu mới hoặc lỗi xóa? |

### 6.2. Sơ đồ mẫu

~~~mermaid
flowchart LR
    A["Người học"] --> B["Ứng dụng và API"]
    B --> C["Hồ sơ tài khoản"]
    B --> D["Tiến độ và sự kiện học"]
    D --> E["Kho phân tích"]
    E --> F["Báo cáo học tập"]
    E --> G["Dịch vụ gợi ý"]
    E --> H["Bộ dữ liệu cho HR"]
    H --> I["Dashboard đánh giá cá nhân"]
    G --> J["Nhà cung cấp AI nếu được tích hợp"]
    C --> K["Công cụ gửi thông báo"]
    D --> L["Backup / snapshot"]
    E --> L
~~~

Các mũi tên ở đây là **luồng giả định để đánh giá**, không kết luận tất cả luồng đều hợp lệ hoặc đã được triển khai. Bản đồ cần thêm mục đích, căn cứ, bên nhận, thời hạn và biện pháp bảo vệ cho từng đường.

### 6.3. Những điểm cần kiểm tra bằng kỹ thuật

- Payload API có chứa trường ngoài hợp đồng không?
- SDK đã gửi sự kiện trước khi người dùng biết hoặc có lựa chọn cần thiết chưa?
- Log có lưu request body, email, token hoặc file tải lên không?
- Kho phân tích có mã liên kết về tài khoản và bảng suy luận không?
- Người dùng yêu cầu xóa thì event cũ có thể bị replay không?
- Tính năng export CSV có tạo bản sao không được quản lý không?
- Nhà cung cấp có khả năng dùng dữ liệu cho mục đích riêng hoặc huấn luyện công cụ không?
- Mỗi điểm có thể được dừng hoặc xóa theo quyết định áp dụng không?

Một bản sơ đồ không kiểm tra thực tế chỉ là **giả thuyết về luồng dữ liệu**, không phải bằng chứng hệ thống đang xử lý đúng như đã khai.

## 7. Phương pháp đánh giá rủi ro quyền riêng tư

Một cách tiếp cận thực hành là dùng chu trình:

~~~mermaid
flowchart TD
    A["Xác định bối cảnh, mục đích và chủ thể"] --> B["Bản đồ dữ liệu, hệ thống, bên nhận"]
    B --> C["Nhận diện sự kiện mất kiểm soát"]
    C --> D["Phân tích tác động tới con người"]
    D --> E["Ước lượng khả năng và mức ảnh hưởng"]
    E --> F["Đánh giá kiểm soát hiện tại"]
    F --> G["Thiết kế giảm rủi ro Privacy by Design"]
    G --> H["Đánh giá rủi ro còn lại"]
    H --> I{"Đủ điều kiện và được phê duyệt?"}
    I -- "Không" --> J["Điều chỉnh hoặc chưa triển khai, chuyển đánh giá"]
    J --> G
    I -- "Có" --> K["Theo dõi, kiểm thử và đánh giá lại"]
    K --> A
~~~

Đây là chu trình quản trị, **không thay thế DPIA/PIA bắt buộc theo pháp luật**. Các bước và người phê duyệt cần được xác định theo quy mô, rủi ro và nghĩa vụ của hoạt động thực tế.

### 7.1. Bước 1 — Xác định phạm vi

Trả lời:

- Chức năng, thay đổi sản phẩm hoặc xử lý nào đang được đánh giá?
- Nhóm người có dữ liệu nào bị ảnh hưởng?
- Có dữ liệu trẻ em, nhân viên, dữ liệu nhạy cảm hoặc người có vị thế dễ bị tổn thương không?
- Những mục đích nào đang thực hiện và mục đích mới nào được đề xuất?
- Dịch vụ hoạt động ở đâu; ai quyết định mục đích và ai xử lý theo chỉ dẫn?
- Đã có quyết định pháp lý hoặc đánh giá rủi ro nào có thể tham chiếu chưa?

Không gộp **toàn bộ công ty** vào một điểm rủi ro nếu một luồng dùng AI có tác động khác xa tính năng gửi thông báo giao dịch.

### 7.2. Bước 2 — Tìm các sự kiện mất kiểm soát

Có thể tổ chức một buổi đánh giá với sản phẩm, kỹ thuật, dữ liệu, bảo mật, quyền riêng tư, vận hành và người hiểu nhóm người sử dụng. Đặt các câu hỏi phản chứng:

- Nếu bản ghi bị dùng cho **mục đích mới**, ai sẽ phát hiện?
- Nếu một **đối tác tiếp tục sử dụng**, ai có thể ngăn hoặc yêu cầu xử lý?
- Nếu người dùng thay đổi lựa chọn, **những hệ thống nào vẫn chạy**?
- Nếu tạo **điểm suy luận sai**, người bị ảnh hưởng biết và phản hồi thế nào?
- Nếu dữ liệu được **công khai hoặc export**, có thể thu hồi những gì và còn gì ngoài kiểm soát?
- Nếu một nguồn bị xóa, **data lineage** có tạo lại dữ liệu từ nguồn cũ không?
- Nếu người dùng không biết SDK tồn tại, họ có khả năng nhận diện việc thu không?

### 7.3. Bước 3 — Xem tác động đến chủ thể

Đánh giá không nên chỉ lấy doanh thu hoặc chi phí vận hành làm tiêu chí. Cần cân nhắc **mức độ tổn hại, tính đảo ngược, phạm vi ảnh hưởng, chênh lệch quyền lực, tính nhạy cảm của ngữ cảnh và khả năng cá nhân tự khắc phục**.

Ví dụ, mất kiểm soát một bảng thống kê có nhóm rất lớn và đã kiểm tra nguy cơ nhận diện có thể khác việc công khai báo cáo sức khỏe của một người. Nhưng số lượng người ít **không mặc nhiên có nghĩa rủi ro thấp** nếu ảnh hưởng tới một cá nhân đặc biệt nghiêm trọng.

### 7.4. Bước 4 — Ước lượng khả năng xảy ra

Những yếu tố có thể tăng khả năng:

- Dữ liệu qua nhiều hệ thống/đối tác, ít kiểm soát hợp đồng và kỹ thuật.
- Không có inventory, lineage hoặc owner của luồng.
- Quyền export rộng, ít phát hiện cách dùng ngoài mục đích.
- Không có kiểm tra trạng thái lựa chọn/quyền tại thời điểm xử lý.
- Tác vụ bất đồng bộ, queue/retry hoặc backup có thể hồi sinh dữ liệu.
- Thông báo khó hiểu, không có kênh phản hồi, ít thử nghiệm thực tế.
- Nhiều thay đổi sản phẩm và SDK không có bước rà soát quyền riêng tư.

Khả năng phải dựa trên **bằng chứng và giả định được ghi rõ**, không phỏng đoán từ số vụ khiếu nại thấp.

### 7.5. Bước 5 — Ước lượng mức độ tác động

Cân nhắc:

- Hệ quả đối với quyền, tự chủ và khả năng phản hồi.
- Thiệt hại vật chất, phi vật chất, xã hội hoặc nghề nghiệp có thể phát sinh.
- Dữ liệu có thể dẫn đến giám sát, kỳ thị hoặc lộ hoàn cảnh nhạy cảm không?
- Một sai lệch có thể khó khắc phục hoặc kéo dài bao lâu?
- Bao nhiêu người bị ảnh hưởng và **có nhóm dễ bị tổn thương không**?
- Dữ liệu công khai, chuyển ra ngoài, dùng trong mô hình hoặc báo cáo đã phát hành có thể thu hồi tới mức nào?

Không đánh đồng **quy mô nhỏ** với **hậu quả nhẹ**. Rủi ro đối với một trẻ hoặc người trong hoàn cảnh dễ tổn thương có thể nghiêm trọng ngay cả khi số bản ghi ít.

### 7.6. Bước 6 — Xác định kiểm soát hiện có

Phân biệt ba loại:

| Loại | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Ngăn ngừa** | Giảm khả năng xảy ra mất kiểm soát. | Giảm dữ liệu thu, chặn mục đích, phân quyền, giới hạn export, lựa chọn phù hợp. |
| **Phát hiện** | Nhận biết luồng mới hoặc sai lệch nhanh. | Inventory tự động, kiểm tra pipeline, nhật ký mục đích, cảnh báo truy cập bất thường. |
| **Khắc phục** | Giảm thời gian và mức độ ảnh hưởng khi đã xảy ra. | Dừng luồng, cập nhật bên nhận, sửa dữ liệu suy luận, xóa/hạn chế theo nghĩa vụ. |

Một kiểm soát chỉ tồn tại trong tài liệu nhưng không được triển khai, thử nghiệm hoặc giám sát **không nên được chấm hiệu quả như kiểm soát đang hoạt động**.

## 8. Thang đánh giá thực hành cho khả năng và tác động

Có thể dùng thang 1–5 để hỗ trợ so sánh nhất quán trong một tổ chức. Đây là **ví dụ quản trị nội bộ**, không phải công thức pháp lý chung và không tự chứng minh đáp ứng quy định.

### 8.1. Khả năng xảy ra (*likelihood*)

| Điểm | Mô tả minh họa | Dấu hiệu cần xem |
| --- | --- | --- |
| 1 — Rất thấp | Ít điều kiện dẫn tới sự kiện; kiểm soát được thử nghiệm và có bằng chứng. | Luồng giới hạn, kiểm soát chặn mục đích được xác minh. |
| 2 — Thấp | Sự kiện khó xảy ra nhưng vẫn có đường rủi ro. | Một số phụ thuộc được quản trị, có kiểm tra định kỳ. |
| 3 — Trung bình | Có đường dẫn hợp lý để sự kiện phát sinh. | Một số luồng/đối tác chưa kiểm chứng đầy đủ. |
| 4 — Cao | Điều kiện xảy ra thường xuyên hoặc kiểm soát yếu. | Có export rộng, quy trình thủ công, thay đổi liên tục. |
| 5 — Rất cao | Sự kiện đang xảy ra, dễ lặp lại hoặc gần như chắc chắn trong thiết kế hiện tại. | Pipeline mặc định gửi dữ liệu ngoài phạm vi; không có bước chặn. |

**Không tự biến điểm 1 thành “không có rủi ro”.** Cần nêu cơ sở của việc đánh giá, giới hạn dữ liệu và sự không chắc chắn.

### 8.2. Tác động (*impact/severity*)

| Điểm | Mô tả minh họa từ góc nhìn người có dữ liệu |
| --- | --- |
| 1 — Nhẹ | Bất tiện nhỏ, tác động hạn chế và dễ khắc phục, ít ảnh hưởng thực chất tới cá nhân. |
| 2 — Thấp | Khó chịu hoặc mất một lựa chọn có thể sửa tương đối dễ trong ngữ cảnh. |
| 3 — Trung bình | Mất quyền kiểm soát đáng kể, cần hỗ trợ và thời gian để khắc phục hoặc ảnh hưởng đến quan hệ/cơ hội. |
| 4 — Nghiêm trọng | Có thể gây hệ quả đáng kể tới công việc, danh tiếng, an toàn, tự chủ hoặc nhiều người. |
| 5 — Rất nghiêm trọng | Hệ quả có thể khó đảo ngược, kéo dài, ảnh hưởng lớn tới quyền và sự an toàn của cá nhân hoặc nhóm dễ tổn thương. |

Ví dụ nhóm **trẻ em, lao động, dữ liệu nhạy cảm hoặc quyết định tự động ảnh hưởng lớn** có thể làm mức hậu quả tăng. Tuy nhiên, mức điểm vẫn cần được phân tích **theo kịch bản thật**, không tự gán tất cả hoạt động có dữ liệu trẻ em vào cùng một điểm.

### 8.3. Ma trận minh họa

Có thể tạm tính: **điểm tham khảo = likelihood × impact**.

| Tác động ↓ / Khả năng → | 1 | 2 | 3 | 4 | 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 | 5 | 10 | 15 | 20 | 25 |
| 4 | 4 | 8 | 12 | 16 | 20 |
| 3 | 3 | 6 | 9 | 12 | 15 |
| 2 | 2 | 4 | 6 | 8 | 10 |
| 1 | 1 | 2 | 3 | 4 | 5 |

Điểm số chỉ hỗ trợ **ưu tiên thảo luận**. Một kịch bản tác động 5 nhưng khả năng 1 không thể tự bị bỏ qua chỉ vì tích số bằng 5. Cũng không có ngưỡng 12 hoặc 15 mặc định nào là “được phép xử lý” theo luật. Tổ chức cần có tiêu chí phê duyệt riêng, xem xét tác động nghiêm trọng và điều kiện đánh giá tác động bắt buộc.

### 8.4. Tác động có thể khác nhau giữa các nhóm

Ví dụ dùng vị trí của người học để gợi ý lớp gần nhà có thể tạo rủi ro khác với việc vô tình công khai lịch trình di chuyển của trẻ em. **Cùng loại trường dữ liệu không tự tạo mức rủi ro giống nhau.**

Đánh giá nên ghi nhóm chủ thể chịu tác động nhiều nhất, không chỉ tính trung bình rồi làm chìm trường hợp tổn hại nghiêm trọng.

## 9. Rủi ro trước kiểm soát và rủi ro còn lại

### 9.1. Rủi ro vốn có (*inherent risk*)

Ước lượng kịch bản **trước khi tính hiệu quả của các kiểm soát đề xuất hoặc hiện có** theo phương pháp nội bộ. Điều này giúp nhìn thấy tầm quan trọng của luồng dữ liệu và không cho phép một nút cấu hình làm mờ hệ quả vốn có.

### 9.2. Hiệu quả kiểm soát

Không nên giảm điểm chỉ vì có dòng “AES-256”, “đã ký DPA” hoặc “có chính sách bảo mật”. Cần hỏi:

- Kiểm soát ngăn được **sự kiện mất kiểm soát nào**?
- Được thực thi ở **đúng điểm dữ liệu đi qua** chưa?
- Có thể bị bỏ qua qua API, export, tài khoản đặc quyền hoặc job cũ không?
- Được thử nghiệm với tình huống thực tế chưa?
- Có chủ sở hữu, cảnh báo, bằng chứng và xử lý lỗi không?

Ví dụ mã hóa giúp giảm khả năng dữ liệu bị đọc trái phép, nhưng **không tự ngăn một người được cấp quyền dùng dữ liệu cho mục đích không được phép**.

### 9.3. Rủi ro còn lại (*residual risk*)

Sau khi biện pháp được triển khai và **kiểm chứng**, đánh giá lại khả năng và tác động. Lưu:

- Những giả định không chắc chắn.
- Những bản sao, đối tác hoặc tác động còn khó kiểm soát.
- Phần quyền người dùng chưa thể thực hiện đầy đủ do giới hạn kỹ thuật hoặc ngoại lệ hợp lệ.
- Kế hoạch bổ sung, người chịu trách nhiệm và ngày kiểm tra lại.
- Quyết định có thực hiện, điều chỉnh, trì hoãn hay dừng hoạt động không.

**Không chuyển rủi ro còn lại thành “đã giải quyết” chỉ vì nhóm muốn phát hành đúng tiến độ.** Trường hợp nghĩa vụ chưa được đáp ứng hoặc mức rủi ro không được chấp nhận theo cơ chế tổ chức phải được xử lý theo quyết định phù hợp.

## 10. Bộ nhận diện nguy cơ theo vòng đời dữ liệu

| Giai đoạn | Câu hỏi phát hiện mất kiểm soát | Kiểm soát ưu tiên |
| --- | --- | --- |
| Thiết kế mục đích | Mục đích có quá chung hoặc được mở rộng âm thầm không? | Purpose registry, đánh giá thay đổi, phê duyệt đúng vai trò. |
| Thu thập | Có lấy trường không cần, dữ liệu người khác hoặc metadata khó thấy không? | Data minimization, schema allowlist, thông báo đúng điểm thu. |
| Chọn căn cứ | Có gắn một căn cứ chung cho nhiều mục đích khác nhau không? | Hồ sơ căn cứ theo hoạt động, điều kiện và bằng chứng. |
| Minh bạch/lựa chọn | Người dùng có biết và hiểu điều gì xảy ra không? | Notice theo ngữ cảnh, thử nghiệm khả năng hiểu, quản lý lựa chọn đúng điều kiện. |
| Sử dụng/phân tích | Có ghép dữ liệu hoặc tạo suy luận mới không? | Purpose-bound access, review analytics/AI, giới hạn kết quả. |
| Chia sẻ | Ai nhận, họ có dùng cho mục đích riêng không? | Inventory bên nhận, đánh giá vai trò, hợp đồng và kiểm tra tích hợp. |
| Lưu giữ | Dữ liệu còn tồn sau khi mục đích kết thúc không? | Retention policy theo mục đích, TTL, rà soát ngoại lệ. |
| Thực hiện quyền | Yêu cầu phản đối/xóa/sửa có tác dụng qua mọi nguồn không? | Data map, request workflow, đồng bộ trạng thái và kiểm chứng. |
| Kết thúc/xóa | Soft delete, bản sao, backup có thể làm dữ liệu trở lại không? | Disposal workflow, tombstone cần thiết, restore test. |
| Giám sát | Có biết khi SDK, job, vendor hoặc mô hình mới dùng dữ liệu không? | Change gate, automated inventory, audit và báo động rủi ro. |

## 11. Các biện pháp Privacy by Design giảm mất kiểm soát

### 11.1. Ràng buộc dữ liệu với mục đích (*purpose binding*)

Gắn mỗi hoạt động, data product hoặc pipeline với **mục đích được xác định**, người chịu trách nhiệm và giới hạn sử dụng. Khi thêm dashboard, API hoặc bộ dữ liệu dẫn xuất, phải xác định liệu đó là phần của mục đích cũ hay cần đánh giá hoạt động mới.

Một trường `purpose_id` có thể giúp đối chiếu, nhưng **không tự ngăn sử dụng ngoài mục đích**. Enforcement cần ở quyền truy cập, cách cấp dữ liệu, pipeline và kiểm tra thay đổi.

### 11.2. Tối thiểu hóa dữ liệu và khả năng liên kết

- Chỉ thu trường cần thiết với mức chi tiết phù hợp.
- Không ghi mặc định dữ liệu cá nhân vào log hoặc payload của queue.
- Giảm tần suất sự kiện phân tích nếu mục đích chỉ cần số liệu theo phiên hoặc tổng hợp.
- Tránh lưu khóa nối không cần thiết giữa hồ sơ học tập và hồ sơ nhân sự.
- Dùng dữ liệu giả hoặc mẫu đã được xử lý phù hợp trong thử nghiệm.
- Kiểm tra nguy cơ tái nhận diện nếu muốn sử dụng dữ liệu tổng hợp/ẩn danh.

**Giả danh hóa** giúp giảm một số rủi ro nhưng thường vẫn là dữ liệu cá nhân nếu có khả năng liên kết trở lại. Không gắn nhãn “ẩn danh” chỉ vì đã bỏ tên.

### 11.3. Kiểm soát quyền truy cập theo nhiệm vụ và mục đích

Role-based access control có ích, nhưng người có vai trò admin chưa chắc nên dùng mọi dữ liệu cho mọi mục đích. Có thể cần phân quyền theo **mục đích, hành động, bộ dữ liệu và bối cảnh**.

Ví dụ, một API phục vụ gửi email giao dịch chỉ nên cung cấp trường cần cho giao dịch, không tự đưa lịch sử học đầy đủ cho nhà cung cấp gửi tin.

### 11.4. Giao diện minh bạch và lựa chọn thực chất

Giải thích rõ loại dữ liệu, mục đích, bên nhận quan trọng, thời hạn và quyền theo luật áp dụng ở thời điểm phù hợp. Tránh nút “Đồng ý mọi thứ” hoặc thông báo chỉ nói “cải thiện trải nghiệm”.

**Thông báo không tự tạo căn cứ xử lý.** Khi hoạt động dựa vào sự đồng ý, cần cơ chế ghi nhận và rút lại đúng điều kiện; khi căn cứ khác phù hợp, không dựng checkbox giả tạo để né đánh giá.

### 11.5. Giới hạn xuất và chuyển dữ liệu

Kiểm soát download, share link, export hàng loạt, API partner, data warehouse extract và tích hợp với công cụ AI. Cân nhắc phê duyệt cho xuất dữ liệu nhạy cảm, gắn nguồn và mục đích, giới hạn thời gian của đường dẫn và giám sát bất thường.

Không chỉ xét dữ liệu truyền qua Internet; bản CSV gửi qua email nội bộ cũng có thể tạo ra đường đi khó truy vết.

### 11.6. Hợp đồng và kiểm tra nhà cung cấp

Cần làm rõ bên nhận thực hiện mục đích gì, có bên xử lý phụ hay dùng dữ liệu cho mục đích riêng không, quyền kiểm tra, lưu giữ/xóa, phản hồi yêu cầu quyền, sự cố và kết thúc quan hệ. Pháp luật áp dụng có thể yêu cầu thêm nội dung hoặc cơ chế khác.

**Một điều khoản hợp đồng không thay thế khả năng kiểm chứng thực tế**. Nhà cung cấp báo “đã nhận yêu cầu xóa” chưa đồng nghĩa đã xử lý xong.

### 11.7. Xóa theo mục đích và ngăn tái tạo

Thiết kế sự kiện hết hạn, quyền xóa, phản đối và rút lại có thể **ngừng đúng luồng dữ liệu**, xử lý bản sao và phát hiện dữ liệu được tái tạo từ backup hoặc queue. Phân biệt chính sách lưu giữ, tác vụ xóa và bằng chứng kiểm chứng.

### 11.8. Khả năng giải thích kết quả suy luận

Khi hệ thống tạo điểm hoặc gợi ý có tác động, cần đánh giá đầu vào, mục đích, bên nhận, mức độ tin cậy, hậu quả và kênh phản hồi phù hợp. Không nói “AI tự quyết định” như một cách từ chối trách nhiệm giải trình.

## 12. Kiểm soát kỹ thuật: ví dụ thực thi ranh giới mục đích

Một cách tổ chức là tạo **cổng kiểm tra chính sách sử dụng dữ liệu** trước các hành động xử lý.

~~~typescript
type Decision =
  | { action: "allow"; policyRef: string }
  | { action: "deny"; reason: string }
  | { action: "review"; reason: string };

type PurposeUseRequest = {
  subjectRef: string;
  purposeId: string;
  dataCategory: string;
  recipientId: string;
  policyVersion: string;
};

function evaluatePurposeUse(input: {
  request: PurposeUseRequest;
  policyApproved: boolean;
  recipientApproved: boolean;
  dataCategoryAllowed: boolean;
  subjectRestrictionApplies: boolean;
  currentPolicyVersion: string;
}): Decision {
  // Đây chỉ là minh họa kỹ thuật.
  // Các điều kiện pháp lý và quyết định quyền chủ thể
  // phải được đánh giá và quản lý bởi nguồn đáng tin cậy.
  if (!input.policyApproved) {
    return { action: "review", reason: "Policy not approved" };
  }
  if (input.request.policyVersion !== input.currentPolicyVersion) {
    return { action: "review", reason: "Policy version changed" };
  }
  if (input.subjectRestrictionApplies) {
    return { action: "deny", reason: "Processing restricted for purpose" };
  }
  if (!input.recipientApproved || !input.dataCategoryAllowed) {
    return { action: "deny", reason: "Out of approved scope" };
  }
  return { action: "allow", policyRef: input.currentPolicyVersion };
}
~~~

Mã trên **không tự quyết định căn cứ pháp lý, độ tuổi, ngoại lệ, quyền hay mức độ rủi ro**. Những giá trị điều kiện phải được tạo từ quy trình và nguồn đáng tin cậy. Hệ thống thật cần xác thực, chống giả mạo, kiểm tra mục đích ở backend, giao thức retry, log tối thiểu, phân quyền và kiểm thử tình huống vượt phạm vi.

### 12.1. Tại sao kiểm tra ở backend?

Nếu frontend chỉ ẩn nút “Chia sẻ” nhưng API vẫn cho truy vấn hồ sơ chi tiết, biện pháp không có hiệu lực. Kiểm tra phải nằm tại **nơi dữ liệu được cấp, chuyển hoặc xử lý**, và cần chống client tự gửi `purpose_approved=true`.

### 12.2. Dữ liệu được xử lý bất đồng bộ

Một job đã được enqueue trước khi người dùng thay đổi lựa chọn có thể chạy sau đó. Worker cần kiểm tra **trạng thái hiện tại tại thời điểm thực thi** khi có yêu cầu, không chỉ dựa vào snapshot lúc tạo job.

Tương tự, replay event từ backup hoặc CDC có thể hồi sinh một bản ghi từng được xóa hoặc ngừng sử dụng. Cần nguồn quyết định có kiểm soát, thứ tự phiên bản và cơ chế xử lý idempotent phù hợp.

## 13. Sự đồng ý, quyền phản đối và xóa không phải một nút chung

Khi đánh giá mất quyền kiểm soát, cần xem quyền và lựa chọn theo từng **hoạt động xử lý**:

| Sự kiện từ cá nhân | Hướng xử lý | Rủi ro nếu làm sai |
| --- | --- | --- |
| Không chọn mục đích tùy chọn | Không bật luồng cần lựa chọn đó khi luật/điều kiện yêu cầu. | Xử lý dữ liệu khi chưa có điều kiện phù hợp. |
| Rút lại sự đồng ý | Đánh giá phạm vi các hoạt động đang dựa vào sự đồng ý và thực thi theo luật. | Tắt UI nhưng backend/đối tác tiếp tục sử dụng. |
| Phản đối xử lý | Xác định quyền, căn cứ và mục đích; xử lý các luồng liên quan theo điều kiện. | Chỉ dừng email nhưng tiếp tục phân khúc tiếp thị. |
| Yêu cầu xóa | Xác minh tương xứng, đánh giá quyền/ngoại lệ, xử lý các nguồn trong phạm vi. | Chỉ soft delete; giữ bản sao hoặc xóa nhầm chứng cứ. |
| Yêu cầu truy cập | Tìm dữ liệu liên quan, xác định phạm vi và bảo vệ dữ liệu người khác. | Bỏ sót dữ liệu suy luận hoặc tiết lộ của người thứ ba. |
| Yêu cầu sửa | Xem xét thông tin sai và các nguồn/bản dẫn xuất. | Chỉ sửa màn hình, dữ liệu cũ vẫn được dùng trong quyết định. |
| Đóng tài khoản | Đánh giá mục đích kết thúc và dữ liệu còn có căn cứ giữ. | Coi `account.active=false` là đã xóa mọi dữ liệu. |

Một request “đừng dùng dữ liệu của tôi” nên được tiếp nhận theo **ý định thực tế** rồi phân loại phù hợp, không bắt người dùng biết thuật ngữ chuyên môn. Tuy nhiên, không hứa mọi yêu cầu đều tự động được chấp nhận hoặc xử lý giống nhau; cần xem nghĩa vụ và điều kiện thực tế.

## 14. Rủi ro từ AI, suy luận và dữ liệu dẫn xuất

### 14.1. Đưa dữ liệu vào AI tạo ra đường đi mới

Hãy phân biệt:

- **Input/prompt:** dữ liệu được gửi để xử lý yêu cầu.
- **Log hoặc lịch sử:** dữ liệu được ghi trong sản phẩm và công cụ quan sát.
- **Embedding/vector:** biểu diễn dẫn xuất có thể còn liên kết tới người hoặc nội dung.
- **Nhãn suy luận:** thuộc tính dự đoán hoặc phân loại từ dữ liệu nguồn.
- **Kết quả/đầu ra:** văn bản, gợi ý, điểm và báo cáo đến người nhận.
- **Sử dụng cho cải tiến/huấn luyện:** mục đích khác cần đánh giá riêng.
- **Nhà cung cấp và bên phụ:** có thể nhận dữ liệu theo điều kiện riêng.

Không tự kết luận dữ liệu đã đưa vào mô hình là **không thể xử lý, cũng không hứa luôn có thể loại hoàn toàn mọi ảnh hưởng**. Khả năng xóa/hạn chế phụ thuộc kỹ thuật, dịch vụ, mô hình, dữ liệu dẫn xuất và nghĩa vụ áp dụng.

### 14.2. Lỗi suy luận có thể gây mất kiểm soát ngay cả khi không lộ dữ liệu

Một mô hình gán nhãn “nguy cơ không hoàn thành đào tạo cao” từ việc người học không đăng nhập vài ngày. Người này thực tế học ngoại tuyến. Nếu quản lý dùng nhãn để đánh giá công việc mà không cho người học biết hoặc có cơ hội phản hồi khi phù hợp, rủi ro liên quan đến **độ tin cậy, sử dụng ngoài mục đích và khả năng giải thích/khắc phục**.

### 14.3. Khi nào cần kiểm tra sâu hơn?

Đặc biệt chú ý khi:

- AI dùng dữ liệu trẻ em, nhân viên, hồ sơ sức khỏe hoặc thông tin nhạy cảm.
- Kết quả ảnh hưởng đáng kể tới việc làm, giáo dục hoặc cơ hội của con người.
- Dữ liệu từ nhiều bối cảnh được ghép để suy luận đặc điểm mới.
- Người dùng không được biết hoạt động phân loại hoặc người nhận kết quả.
- Nhà cung cấp có thể dùng dữ liệu cho mục đích riêng không được đánh giá.
- Không rõ cách thực hiện quyền hoặc quản lý dữ liệu dẫn xuất.
- Kết quả được lưu dài hơn mục đích nguồn hoặc chia sẻ rộng.

Những tín hiệu này có thể dẫn tới đánh giá tác động chuyên sâu theo quy định áp dụng và mức rủi ro thực tế.

## 15. Quyền kiểm soát còn phụ thuộc vào khả năng xóa và khôi phục

Một hệ thống có thể thực hiện yêu cầu xóa ở database chính nhưng không kiểm soát được:

- Ảnh và tệp trong object storage có versioning.
- Cache, CDN, search index và materialized view.
- Queue/retry và tác vụ nền đang chờ.
- Kho phân tích và dữ liệu suy luận.
- Môi trường dev/test có sao chép production.
- Log có payload nhạy cảm.
- Backup/snapshot và quy trình restore.
- Nhà cung cấp SaaS hoặc hệ thống AI.
- CSV hoặc file xuất thủ công do nhân viên lưu.

### 15.1. Xóa có nhiều trạng thái

| Trạng thái | Có thể chứng minh điều gì? |
| --- | --- |
| `requested` | Yêu cầu hoặc sự kiện hết hạn đã được ghi nhận. |
| `assessed` | Phạm vi và ngoại lệ đã được xem xét. |
| `queued` | Tác vụ được lập lịch. |
| `acknowledged` | Hệ thống/bên nhận đã nhận tác vụ. |
| `processed` | Hệ thống báo đã thực hiện. |
| `verified` | Kết quả thực thi đã được kiểm tra trong phạm vi nhất định. |
| `exception_pending` | Có phần chưa xử lý vì nguyên nhân cần xem xét. |

Không đánh dấu “đã xóa hoàn toàn” chỉ vì API trả `HTTP 202 Accepted`. Đó có thể mới là xác nhận nhận việc, không phải kết quả thực thi.

### 15.2. Khôi phục phải giữ ranh giới đã áp dụng

Giả sử tiến độ bị xóa lúc 10:00, nhưng lúc 11:00 hệ thống khôi phục backup từ hôm trước. Nếu không áp dụng lại quyết định xóa và kiểm soát event cũ, dữ liệu có thể quay trở lại.

Cần xét **tombstone hoặc nguồn quyết định xóa có kiểm soát**, có căn cứ và thời hạn riêng, rồi kiểm tra việc khôi phục trước khi mở truy cập khi phù hợp. Không dùng tombstone như một kho dữ liệu cá nhân giữ vô hạn.

## 16. Thiết kế đánh giá tác động quyền riêng tư (PIA/DPIA)

### 16.1. Khi nào cần sàng lọc đánh giá chuyên sâu?

Tùy khung pháp luật và hoạt động, những tín hiệu thường cần chú ý:

- Theo dõi hành vi ở quy mô lớn hoặc có tính liên tục.
- Sử dụng dữ liệu nhạy cảm hoặc nhóm dễ bị tổn thương.
- Kết hợp nhiều nguồn dữ liệu tạo hồ sơ toàn diện.
- Chấm điểm, phân loại hoặc quyết định tự động có ảnh hưởng đáng kể.
- Dữ liệu được công khai, chuyển cho bên nhận mới hoặc dùng cho mục đích rất khác.
- Khó bảo đảm quyền truy cập, sửa, xóa hoặc phản đối khi áp dụng.
- Khó thu hồi dữ liệu sau chia sẻ/huấn luyện hoặc xuất bản.
- Công nghệ mới có rủi ro chưa hiểu rõ, ít bằng chứng kiểm soát.
- Tăng thời hạn, độ chi tiết hoặc số bên nhận vượt phạm vi ban đầu.

Không tự khẳng định cứ có một tín hiệu là **bắt buộc DPIA ở mọi quốc gia**. Cần sàng lọc theo điều kiện luật, chính sách và đánh giá rủi ro thực tế.

### 16.2. Một hồ sơ PIA hữu ích cần gì?

- Mô tả hoạt động, mục đích, bối cảnh và trách nhiệm các bên.
- Bản đồ dữ liệu, loại chủ thể, nguồn, bên nhận và vòng đời.
- Căn cứ xử lý và những điều kiện/ngoại lệ liên quan.
- Đánh giá sự cần thiết và tính tương xứng; phương án ít dữ liệu hơn.
- Kịch bản ảnh hưởng đối với người có dữ liệu, không chỉ rủi ro doanh nghiệp.
- Khả năng, tác động, giả định và bằng chứng.
- Biện pháp giảm thiểu, hiệu quả dự kiến và kết quả kiểm thử.
- Rủi ro còn lại, người quyết định, điều kiện phát hành và việc theo dõi.
- Kênh xử lý quyền, phản hồi và cơ chế đánh giá lại.
- Kết luận hoặc bước xem xét bổ sung khi luật/độ rủi ro yêu cầu.

### 16.3. Cần xem xét phương án không xử lý hoặc xử lý ít hơn

Phân tích rủi ro không nên chỉ hỏi “mã hóa thế nào để có thể làm điều này?”. Phải hỏi **có cần thu, kết hợp hoặc chia sẻ dữ liệu cấp cá nhân không?**

Ví dụ, nếu nhóm đào tạo muốn biết một khóa học có hiệu quả không, có thể báo cáo tỷ lệ hoàn thành ở mức nhóm phù hợp thay vì xây điểm giám sát từng nhân viên. Nhưng vẫn phải kiểm tra nhóm nhỏ và khả năng nhận diện lại.

## 17. Sổ đăng ký rủi ro (*privacy risk register*)

### 17.1. Trường thông tin đề xuất

| Nhóm | Trường | Ý nghĩa |
| --- | --- | --- |
| Định danh | `risk_id`, phiên bản | Tránh mất dấu giữa các lần đánh giá. |
| Phạm vi | Tính năng, activity/purpose ID, data flow | Xác định hoạt động gây rủi ro. |
| Chủ thể | Nhóm người, số lượng/độ nhạy cảm theo bối cảnh | Ai có thể chịu ảnh hưởng? |
| Kịch bản | Trigger, điểm yếu, sự kiện, hệ quả | Mô tả cụ thể, kiểm chứng được. |
| Đánh giá ban đầu | Likelihood, impact, lập luận | Lý do chọn mức rủi ro. |
| Kiểm soát hiện tại | Ngăn, phát hiện, khắc phục | Điều gì đang thực sự hoạt động? |
| Kế hoạch xử lý | Biện pháp, owner, hạn, kiểm thử | Ai chịu trách nhiệm giảm rủi ro? |
| Sau xử lý | Likelihood/impact còn lại, bất định | Rủi ro nào vẫn tồn tại? |
| Quyết định | Chấp nhận, điều chỉnh, hoãn hoặc dừng theo thẩm quyền | Điều kiện phát hành và người phê duyệt. |
| Theo dõi | Trigger tái đánh giá, KPI, sự cố, bằng chứng | Khi nào phải quay lại xem xét? |

### 17.2. Mẫu YAML giả lập

~~~yaml
risk_id: PRIV-LOSS-CONTROL-006
risk_title: Learning events reused for employee scoring
processing_activity_ref: training-engagement-analytics-v1
data_subjects:
  - employee_learners
data_categories:
  - lesson_progress
  - session_events
  - derived_engagement_score
risk_scenario:
  event: individual_scores_sent_to_employment_decision_dashboard
  weakness: purpose_review_and_access_controls_not_enforced
  consequence: >-
    Learners may not expect or understand the scoring and may face
    unfair consequences without an appropriate way to respond.
initial_assessment:
  likelihood: 4
  impact: 4
  basis: hypothetical_training_example
existing_controls:
  - account_authentication
  - transport_encryption
proposed_controls:
  - review_lawful_basis_and_purpose
  - stop_unapproved_individual_export
  - aggregate_where_sufficient
  - review_accuracy_and_rights_handling
  - test_purpose_bound_access
residual_assessment:
  status: pending_after_control_verification
  likelihood: null
  impact: null
owner: privacy_and_learning_product
release_decision: pending
review_triggers:
  - new_recipient
  - new_ai_model
  - new_employee_data_field
  - new_decision_use
status: illustrative_not_approved
~~~

Điểm `4 × 4` là **ví dụ chấm theo giả định**, không phải kết quả phân tích một hệ thống thật. Không chuyển `release_decision` thành `approved` khi căn cứ, nghĩa vụ và kiểm soát còn để `pending`.

### 17.3. Kế hoạch hành động riêng khỏi mô tả rủi ro

Có thể gắn các tác vụ:

~~~json
{
  "risk_id": "PRIV-LOSS-CONTROL-006",
  "actions": [
    {
      "action_id": "A-01",
      "description": "Review whether individual scoring is necessary",
      "owner_role": "product-and-privacy",
      "status": "pending",
      "evidence_ref": null
    },
    {
      "action_id": "A-02",
      "description": "Block unauthorized HR export in backend",
      "owner_role": "data-engineering",
      "status": "pending",
      "evidence_ref": null
    },
    {
      "action_id": "A-03",
      "description": "Verify recipients, lineage, and retention",
      "owner_role": "data-governance",
      "status": "pending",
      "evidence_ref": null
    }
  ],
  "example_only": true
}
~~~

Chủ sở hữu phải kiểm tra bằng chứng và **mức rủi ro còn lại sau triển khai**, không chỉ đánh dấu tác vụ hoàn thành trong dashboard.

## 18. Tình huống xuyên suốt: học tập → xếp hạng nhân viên → AI

### 18.1. Bối cảnh ban đầu

Một nền tảng được dùng để nhân viên học kiến thức bảo mật. Phần được mô tả cho người học:

- Ghi trạng thái hoàn thành để họ tiếp tục học.
- Gửi xác nhận hoàn thành khóa.
- Tổng hợp tỷ lệ hoàn thành theo nhóm nhằm cải tiến chương trình.

Hệ thống thu mã tài khoản, mã khóa, tiến độ, thời điểm truy cập và sự kiện xem video. Một số dữ liệu có thể cần cho vận hành, nhưng độ chi tiết của từng tín hiệu phải được đánh giá.

### 18.2. Thay đổi sản phẩm được đề xuất

Bộ phận nhân sự muốn:

1. Tạo **điểm mức độ tham gia** từ thời gian xem video và số lần đăng nhập.
2. Xếp hạng từng nhân viên, gửi kết quả cho quản lý.
3. Dùng dịch vụ AI ngoài để dự đoán người có nguy cơ không hoàn thành.
4. Giữ dữ liệu chi tiết “để có thể cải thiện mô hình về sau”.

Nhóm kỹ thuật xem đây chỉ là một dashboard mới vì dữ liệu đã có. **Đây chính là một điểm phải đánh giá lại**: mục đích, tác động, dữ liệu suy luận, người nhận, nhà cung cấp, thời hạn và khả năng cá nhân hiểu, phản hồi.

### 18.3. Tìm các kịch bản mất kiểm soát

| Mã | Kịch bản | Hệ quả đối với cá nhân |
| --- | --- | --- |
| R1 | Dữ liệu học được dùng để xếp hạng lao động ngoài mục đích đã xác định. | Cá nhân khó dự đoán việc dùng dữ liệu; có thể chịu đánh giá bất lợi. |
| R2 | Điểm suy luận sai vì không ghi nhận học ngoại tuyến. | Người học bị nhận xét thiếu chính xác, khó sửa nếu không biết nhãn. |
| R3 | Báo cáo cá nhân được export qua CSV và chia sẻ ngoài nhóm có trách nhiệm. | Tăng khả năng bị xem hoặc dùng tiếp ngoài kiểm soát. |
| R4 | Prompt AI chứa hồ sơ học và dữ liệu nhân viên, nhà cung cấp dùng tiếp không rõ phạm vi. | Dữ liệu đi sang bên nhận/nguồn mới, khó kiểm soát thời hạn và quyền. |
| R5 | Dữ liệu sự kiện được giữ vô thời hạn để “huấn luyện sau này”. | Tăng cửa sổ theo dõi, liên kết và rủi ro dùng lại. |
| R6 | Yêu cầu phản đối/xóa chỉ tác động tài khoản, không cập nhật kho phân tích. | Quyền trên giao diện không phản ánh xử lý thực tế. |
| R7 | Báo cáo tỷ lệ theo nhóm rất nhỏ vẫn để lộ người chưa hoàn thành. | Nguy cơ tái nhận diện dù được gọi là báo cáo tổng hợp. |

### 18.4. Đánh giá một kịch bản

Xét R1 theo thang minh họa:

**Phạm vi:** dữ liệu sự kiện học của nhân viên, tạo điểm cấp cá nhân cho quản lý.

**Điểm yếu:** chưa có đánh giá mục đích mới, chưa có kiểm soát quyền sử dụng theo mục đích, chưa giải thích cho người học.

**Khả năng giả định:** 4/5 vì pipeline đã sẵn dữ liệu và dashboard có thể được cấp cho nhiều người. Đây là **giả định bài tập**, không phải một con số đã được kiểm chứng.

**Tác động giả định:** 4/5 vì điểm số có thể được dùng trong đánh giá lao động, khó giải thích và có thể sai.

**Điểm tham khảo:** 16/25, chỉ để ưu tiên. Trước khi quyết định triển khai vẫn phải xác định căn cứ/điều kiện pháp lý và đánh giá tác động khi cần.

### 18.5. Lựa chọn giảm rủi ro trước khi tăng kiểm soát

Có thể đề xuất:

- **Bỏ hẳn** việc xếp hạng cá nhân nếu không cần cho mục tiêu đào tạo.
- Nếu cần báo cáo tiến độ cho nghiệp vụ hợp lệ, giới hạn **trường và mức chi tiết thực sự cần**.
- Ưu tiên số liệu nhóm có kiểm tra nhóm nhỏ và khả năng nhận diện lại.
- Không truyền dữ liệu nhân viên sang AI cho đến khi đánh giá mục đích, căn cứ, nhà cung cấp và xử lý dữ liệu dẫn xuất.
- Tách dữ liệu tiếp tục học khỏi điểm đánh giá lao động, không để một bảng có thể tự do dùng cho mọi mục đích.
- Nếu một hoạt động cấp cá nhân vẫn được phép và thật sự cần, phải đánh giá chính xác dữ liệu đầu vào, độ tin cậy, người nhận, quyền phản hồi, thông báo và hạn lưu.
- Có cơ chế ngừng xử lý, sửa nhãn suy luận và phối hợp bên nhận theo quyền áp dụng.
- Kiểm thử job/bản sao để bảo đảm quyết định không bị bỏ qua sau retry, export hoặc restore.

### 18.6. Quyết định sau đánh giá

Một ví dụ hồ sơ kết luận **chưa được phép triển khai** có thể viết:

> Hoạt động tạo điểm đánh giá cá nhân và gửi cho quản lý chưa được xác định đủ mục đích/căn cứ, tính cần thiết và biện pháp bảo vệ người học. Không mở pipeline sang dashboard HR hoặc nhà cung cấp AI cho đến khi hoàn thành các đánh giá và kiểm soát cần thiết. Nhóm sản phẩm khảo sát phương án báo cáo tổng hợp ít dữ liệu hơn.

Đây là quyết định **minh họa cách quản trị**, không phải ý kiến pháp lý cho một sản phẩm cụ thể.

### 18.7. Bài học từ tình huống

Cách kiểm soát rủi ro tốt nhất không phải lúc nào cũng thêm một biểu mẫu đồng ý hoặc mã hóa thêm một bảng. Có khi phải **không thu, không kết hợp, không tạo điểm hoặc không chia sẻ** dữ liệu khi mục đích không cần thiết hoặc không đủ điều kiện.

## 19. Tình huống bổ sung cần đánh giá riêng

### 19.1. Trẻ em dùng nền tảng học tập

Ứng dụng dùng lịch sử làm bài của trẻ để phân tích thói quen và công khai bảng xếp hạng. Cần xem độ tuổi/năng lực theo luật, vai trò người đại diện, quyền và lợi ích của trẻ, tác động xã hội, công khai điểm và khả năng trẻ phản hồi. Không tự áp dụng một ngưỡng tuổi hoặc kết luận sự đồng ý của người lớn luôn bao phủ mọi mục đích.

### 19.2. Dữ liệu trong tài liệu do người khác tải lên

Người học gửi ảnh màn hình có tên, email và hội thoại của bạn học. Người gửi đã xem thông báo chưa đủ để kết luận quyền riêng tư của tất cả người xuất hiện đã được đáp ứng. Cần giảm dữ liệu trong tệp, xem nguồn thu gián tiếp, người có dữ liệu khác, quyền truy cập và lưu giữ.

### 19.3. Báo cáo “ẩn danh” theo phòng ban nhỏ

Một báo cáo chỉ có ba người trong nhóm, hiển thị một người chưa hoàn thành. Dù không có tên, người quản lý có thể đoán ra cá nhân từ lịch làm việc. Cần kiểm tra kích thước nhóm, thuộc tính hiếm, dữ liệu đối chiếu và nguy cơ tái nhận diện.

### 19.4. Công cụ AI dùng dữ liệu hỗ trợ

Nhân viên gửi nội dung phiếu hỗ trợ chứa thông tin cá nhân đến một công cụ AI nhằm tóm tắt. Cần xác định phạm vi, điều kiện xử lý, vai trò nhà cung cấp, khả năng lưu/training, thời hạn và cơ chế quyền chủ thể. Cách an toàn hơn có thể là tóm tắt phần đã loại chi tiết không cần hoặc sử dụng công cụ được đánh giá phù hợp.

### 19.5. Tổ chức có bảo mật tốt nhưng minh bạch kém

Mọi dữ liệu đều mã hóa và chỉ nhân viên được cấp quyền mới xem được. Tuy nhiên, người dùng không biết dữ liệu đã được dùng để chấm điểm hoặc bán danh sách cho một hoạt động khác. Đây vẫn là **rủi ro privacy** cần đánh giá; bảo mật không thay thế mục đích và quyền.

### 19.6. Khi một bên nhận không thể dừng xử lý ngay

Nhà cung cấp đã nhận dữ liệu và có bản sao theo lịch backup. Không nên hứa mọi nơi đã xóa ngay nếu chưa có bằng chứng. Cần xác định trách nhiệm, điều kiện giữ, các biện pháp hạn chế, thời hạn, sự phối hợp và cách phản hồi trung thực.

## 20. Quyết định và xử lý rủi ro: không chỉ chấm điểm

### 20.1. Bốn hướng quản trị thường gặp

| Hướng | Khi nào cân nhắc | Giới hạn |
| --- | --- | --- |
| **Tránh rủi ro** | Bỏ trường dữ liệu, tính năng, mục đích hoặc bên nhận không cần thiết. | Có thể cần thiết kế lại nghiệp vụ; thường giảm trực tiếp nguồn rủi ro. |
| **Giảm rủi ro** | Cải thiện giảm thu, phân quyền, giới hạn mục đích, xóa, giải thích và quyền. | Kiểm soát phải được triển khai và kiểm chứng, không chỉ viết trong chính sách. |
| **Chia sẻ/phân bổ trách nhiệm** | Dùng nhà cung cấp có hợp đồng, trách nhiệm và biện pháp rõ. | Không tự xóa nghĩa vụ của tổ chức hoặc quyền của cá nhân. |
| **Chấp nhận rủi ro còn lại** | Chỉ khi được phép theo luật/chính sách, có người có thẩm quyền và bằng chứng. | Không dùng để hợp thức hóa hoạt động thiếu căn cứ hoặc không đáp ứng nghĩa vụ bắt buộc. |

Không phải điểm rủi ro thấp cho phép bỏ qua một yêu cầu pháp lý. **Tuân thủ điều kiện bắt buộc và quản trị rủi ro là hai việc liên quan nhưng không thay thế nhau.**

### 20.2. Ai có quyền chấp nhận rủi ro?

Phải có người/nhóm được phân cấp theo tổ chức và quy định áp dụng. Chủ sản phẩm có thể quyết định phạm vi nghiệp vụ; nhóm kỹ thuật xác minh tính khả thi; bộ phận quyền riêng tư/pháp lý đánh giá nghĩa vụ; người phê duyệt chịu trách nhiệm về quyết định cuối cùng theo thẩm quyền.

Không giao cho một cá nhân điền form tự hạ điểm và nhấn “Accepted” để phát hành.

### 20.3. Khi nào cần dừng hoặc hoãn triển khai?

Những dấu hiệu cần xử lý trước khi bật hoạt động:

- Chưa xác định được mục đích, căn cứ hoặc nghĩa vụ quan trọng.
- Không biết những bên nhận hoặc trường dữ liệu đang thu thực tế.
- Dữ liệu đi sang mục đích ảnh hưởng đáng kể đến cá nhân mà chưa đánh giá tác động.
- Không thể giới hạn hoạt động mà người dùng có quyền phản đối/rút lại khi áp dụng.
- Các kiểm soát được coi là bắt buộc vẫn chưa có bằng chứng hoạt động.
- Rủi ro còn lại vượt ngưỡng được quản trị chấp thuận hoặc chưa đủ thông tin để quyết định.
- Nhà cung cấp có mục đích dùng tiếp không phù hợp với phạm vi đã đánh giá.

Khi chưa đủ điều kiện, có thể **giữ tính năng ở trạng thái chưa triển khai**, giảm phạm vi hoặc chọn phương án không sử dụng dữ liệu cá nhân.

## 21. Theo dõi rủi ro bằng chỉ số và sự kiện

Một sổ đăng ký rủi ro cũ dần khi sản phẩm thay đổi. Cần theo dõi những sự kiện làm **tăng khả năng mất kiểm soát**, kể cả khi chưa có sự cố đã biết.

### 21.1. Chỉ số rủi ro (*KRI*) tham khảo

| Chỉ số | Nó giúp phát hiện điều gì? | Hạn chế |
| --- | --- | --- |
| Số nguồn dữ liệu cá nhân chưa có chủ sở hữu/mục đích. | Khoảng trống quản trị. | Có danh mục chưa chắc đã xử lý đúng. |
| Số API/SDK mới chưa được đánh giá. | Luồng thu/chia sẻ có thể vượt phạm vi. | Phải kiểm tra payload thực tế. |
| Số bản xuất dữ liệu ngoài luồng được duyệt. | Nguy cơ tạo bản sao khó truy vết. | Export hợp lệ vẫn có thể tạo tác động cần xem. |
| Số đối tác chưa rõ quy tắc lưu/xóa. | Nguy cơ mất khả năng phối hợp quyền. | Có hợp đồng chưa chứng minh thực thi. |
| Tỷ lệ yêu cầu quyền bị chậm hoặc phải mở lại. | Khả năng thực thi quyền chưa tốt. | Số yêu cầu thấp không chứng minh ít rủi ro. |
| Tỷ lệ job xóa có bằng chứng kiểm chứng. | Rủi ro bản sao còn tồn. | Không phản ánh những nguồn chưa có trong inventory. |
| Số báo cáo/AI model dùng dữ liệu mới. | Thay đổi mục đích hoặc suy luận cần rà soát. | Không phải mọi mô hình mới đều rủi ro như nhau. |
| Số sự kiện restore/replay tái tạo dữ liệu. | Kiểm soát trạng thái/xóa thiếu chắc chắn. | Cần phân biệt lỗi dữ liệu khác với nghĩa vụ xóa. |
| Số nhóm báo cáo nhỏ có khả năng nhận diện. | Rủi ro tái nhận diện trong tổng hợp. | Ngưỡng “nhỏ” tùy ngữ cảnh và nguồn đối chiếu. |
| Số rủi ro còn lại quá hạn hành động. | Kế hoạch giảm thiểu không được thực hiện. | Không chỉ đo số task đã đóng. |

### 21.2. Sự kiện bắt buộc rà soát lại theo quy trình

- Thêm mục đích, người nhận hoặc nhóm người dùng.
- Thu loại dữ liệu mới, dữ liệu nhạy cảm hoặc dữ liệu từ trẻ em.
- Thêm SDK, mô hình AI, dashboard, data warehouse hoặc API đối tác.
- Chuyển sang khu vực pháp lý hoặc mô hình kinh doanh mới.
- Tăng thời hạn lưu, đổi quy tắc xóa hoặc backup.
- Thay đổi căn cứ xử lý, thông báo, cơ chế lựa chọn hoặc quyền.
- Có sự cố, khiếu nại, phát hiện xử lý sai hoặc dữ liệu xuất hiện lại.
- Một biện pháp bảo vệ ngừng hoạt động hoặc đối tác thay điều kiện dịch vụ.

Một thay đổi nhỏ về giao diện có thể không đổi rủi ro, nhưng **một thay đổi backend không thấy trên giao diện** vẫn có thể làm tăng mất kiểm soát đáng kể.

## 22. Kiểm thử tình huống mất quyền kiểm soát

### 22.1. Bộ kiểm thử thực hành

| Test case | Điều muốn chứng minh |
| --- | --- |
| Người dùng không bật mục đích tùy chọn. | Không có luồng xử lý phụ thuộc lựa chọn đó chạy khi chưa đủ điều kiện. |
| Người dùng rút lại sự đồng ý hợp lệ. | API, queue, analytics và bên nhận liên quan phản ánh quyết định. |
| Người dùng phản đối tiếp thị. | Không chỉ dừng email mà còn kiểm tra các hoạt động tiếp thị liên quan theo luật. |
| Một API thêm trường ngoài schema. | Trường không được thu/chuyển ngoài phạm vi đã duyệt. |
| Job cũ phát lại sau thay đổi quyết định. | Không khôi phục mục đích hoặc dữ liệu đã bị ngừng/xóa hợp lệ. |
| Tính năng export CSV. | Chỉ người được quyền, đúng dữ liệu/mục đích; bản xuất có quy tắc. |
| Nhà cung cấp trả HTTP 202 cho tác vụ xóa. | Không đánh dấu hoàn tất trước khi có kết quả và kiểm chứng phù hợp. |
| Đổi SDK phân tích. | Danh mục bên nhận, payload, minh bạch và đánh giá thay đổi được cập nhật. |
| Dashboard nhóm rất nhỏ. | Đã xem xét khả năng nhận diện dù không có tên. |
| Dữ liệu bị sửa sai trong một nguồn. | Các bản dẫn xuất và báo cáo cần cập nhật được xác định. |
| Khôi phục backup cũ. | Quyết định xóa/hạn chế không bị mất hiệu lực khi hệ thống trở lại phục vụ. |
| Đóng tài khoản. | Phân loại đúng mục đích kết thúc và phần giữ có căn cứ; không chỉ ẩn UI. |
| Mô hình AI tạo nhãn không chính xác. | Có cơ chế giải thích, kiểm tra, xử lý phản hồi khi áp dụng. |
| Nhóm sản phẩm muốn dùng log an ninh để marketing. | Có bước đánh giá mục đích mới và khả năng ngăn khi chưa đủ điều kiện. |

### 22.2. Dùng dữ liệu giả để kiểm thử

Ưu tiên tài khoản, bài học, email và hồ sơ giả. Không đưa dữ liệu thật của trẻ em, nhân viên hoặc người dùng vào mô hình thử nghiệm chỉ để kiểm tra cơ chế. Nếu cần dùng dữ liệu thật trong trường hợp đặc biệt, phải có mục đích, căn cứ và biện pháp phù hợp.

### 22.3. Kiểm chứng phải ở luồng thật, không chỉ trong tài liệu

Một test UX thấy nút “Tắt chia sẻ” hiển thị đúng không chứng minh SDK đã ngừng gửi dữ liệu. Cần xem request, cấu hình, queue, dữ liệu lưu, báo cáo và nhà cung cấp trong phạm vi kiểm soát được.

## 23. Phân công trách nhiệm và quy trình quyết định

| Vai trò | Trách nhiệm | Bằng chứng |
| --- | --- | --- |
| Chủ sản phẩm/nghiệp vụ | Định nghĩa mục đích, trường cần thiết, tác động tới người dùng. | Yêu cầu tính năng, lựa chọn thiết kế, quyết định phạm vi. |
| Đầu mối privacy/pháp lý | Xác định nghĩa vụ, quyền, căn cứ, sàng lọc PIA/DPIA và ngoại lệ. | Hồ sơ đánh giá, lý do và điều kiện phê duyệt. |
| Data governance | Duy trì inventory, lineage, danh mục dữ liệu dẫn xuất. | Bản đồ dữ liệu và thay đổi theo phiên bản. |
| Kỹ sư backend/data | Xây purpose gate, phân quyền, giới hạn schema, xóa và đồng bộ trạng thái. | Cấu hình, test, kiểm tra API/pipeline. |
| Bảo mật | Giảm rủi ro truy cập trái phép, giám sát, điều tra sự cố. | Kiểm tra quyền, nhật ký và kiểm soát hạ tầng. |
| UX/content | Minh bạch và lựa chọn dễ hiểu, kênh quyền chủ thể. | Mẫu giao diện, thử nghiệm hiểu biết và khả năng tiếp cận. |
| Quản lý nhà cung cấp | Vai trò, điều kiện dùng tiếp, kiểm tra xóa và phối hợp. | Danh mục bên nhận, thỏa thuận và bằng chứng. |
| Vận hành/DSR | Thực thi yêu cầu, kiểm tra tác vụ và phản hồi. | Hồ sơ quyền, trạng thái và kết quả kiểm chứng. |
| QA/kiểm toán | Thử tình huống mất kiểm soát, giám sát sai lệch. | Test case, báo cáo và kế hoạch khắc phục. |
| Người phê duyệt | Xem rủi ro còn lại và quyết định theo thẩm quyền. | Quyết định có điều kiện, nguồn bằng chứng, hạn rà soát. |

**Không có một nhóm nào tự nhìn thấy toàn bộ nguy cơ.** Sản phẩm hiểu kỳ vọng, kỹ thuật hiểu luồng, bảo mật hiểu bề mặt tấn công, pháp lý hiểu nghĩa vụ, còn vận hành biết liệu quyền của người dùng có thực hiện được hay không.

## 24. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| “Không bị hack thì không có rủi ro privacy.” | Dùng ngoài mục đích hoặc theo dõi quá mức vẫn có thể gây hại. | Đánh giá hoạt động xử lý và tác động con người, không chỉ an ninh. |
| “Dữ liệu không nhạy cảm nên rủi ro thấp.” | Ghép nguồn và suy luận có thể làm thay đổi mức tác động. | Xem ngữ cảnh, khả năng liên kết và đầu ra. |
| “Đã xin một sự đồng ý chung.” | Không chứng minh phạm vi hoặc các điều kiện của từng mục đích. | Phân tích mục đích và căn cứ, lựa chọn phù hợp. |
| “Có hợp đồng đối tác là kiểm soát được dữ liệu.” | Không biết bản sao, mục đích dùng tiếp hoặc khả năng xóa. | Kiểm tra vai trò, luồng thực tế và cơ chế phối hợp. |
| “Đã dùng ID giả danh nên dữ liệu ẩn danh.” | Có thể vẫn liên kết lại được. | Đánh giá nhận diện lại và quản trị như dữ liệu cá nhân khi phù hợp. |
| “Báo cáo tổng hợp luôn an toàn.” | Nhóm nhỏ và đặc điểm hiếm có thể lộ cá nhân. | Kiểm tra ngữ cảnh, độ hạt, nguồn đối chiếu. |
| “Mã hóa giải quyết mọi rủi ro.” | Mã hóa không giới hạn mục đích hoặc người có quyền hợp lệ sử dụng. | Thêm kiểm soát mục đích, quyền và vòng đời. |
| “Chỉ cần xóa ở database chính.” | Log, cache, warehouse, AI và bên nhận có thể còn bản sao. | Data lineage và disposal workflow có xác minh. |
| “Điểm rủi ro thấp nghĩa là hợp pháp.” | Thang chấm không thay nghĩa vụ và căn cứ. | Tách quyết định pháp lý với điểm ưu tiên rủi ro. |
| “Chưa ai khiếu nại tức là không có vấn đề.” | Cá nhân có thể không biết hoạt động để phản ánh. | Kiểm tra minh bạch và luồng thật trước sự cố. |
| “Rủi ro thuộc đối tác, không còn trách nhiệm của mình.” | Trách nhiệm còn tùy vai trò và nghĩa vụ thực tế. | Xác định vai trò, hợp đồng, kiểm tra và phối hợp. |
| “Nhấn Accept là hoàn thành đánh giá.” | Chưa có kiểm soát hay xác minh rủi ro còn lại. | Gắn quyết định với bằng chứng, owner và thời điểm. |
| “AI giúp xử lý nhanh nên không cần xét dữ liệu.” | Có thể tạo mục đích, bên nhận và dữ liệu suy luận mới. | Đánh giá đầu vào, đầu ra, training, hạn lưu và quyền. |
| “Đã viết chính sách thì không còn function creep.” | Pipeline có thể mở rộng không cập nhật tài liệu. | Change gate và kiểm thử hoạt động xử lý thật. |

## 25. Câu hỏi tự kiểm tra

**Câu 1.** Tại sao một tổ chức có mã hóa và phân quyền tốt vẫn có thể gây rủi ro mất quyền kiểm soát dữ liệu?

**Gợi ý:** Họ vẫn có thể dùng dữ liệu ngoài mục đích, thiếu minh bạch, chia sẻ hợp lệ kỹ thuật nhưng không phù hợp điều kiện hoặc không đáp ứng quyền của chủ thể.

**Câu 2.** Khi phân tích rủi ro, vì sao phải nêu hệ quả đối với người có dữ liệu thay vì chỉ nêu tiền phạt?

**Gợi ý:** Privacy risk liên quan đến tự chủ, an toàn, danh tiếng, quyền và cơ hội của con người; tổn thất doanh nghiệp là góc nhìn khác.

**Câu 3.** Một trường email đã có trong tài khoản. Nhóm marketing có được mặc định dùng nó cho quảng cáo không?

**Gợi ý:** Không thể suy ra từ việc dữ liệu đã tồn tại. Phải đánh giá mục đích, căn cứ, điều kiện, minh bạch và lựa chọn/quyền phù hợp.

**Câu 4.** Vì sao điểm suy luận “nhân viên ít tích cực” có thể là dữ liệu cá nhân dù không được người đó tự cung cấp?

**Gợi ý:** Nó có thể gắn hoặc liên kết đến một người cụ thể và được dùng để nhận xét/quyết định về họ.

**Câu 5.** Một báo cáo chỉ hiển thị tỷ lệ hoàn thành của nhóm ba người. Có chắc đã ẩn danh không?

**Gợi ý:** Không. Nhóm nhỏ, thông tin bổ trợ và đặc điểm hiếm có thể giúp tái nhận diện người trong báo cáo.

**Câu 6.** Sự đồng ý hoặc lựa chọn trên giao diện có đủ chứng minh backend đã dừng một mục đích không?

**Gợi ý:** Không. Phải kiểm tra API, SDK, queue, kho phân tích và bên nhận liên quan theo điều kiện áp dụng.

**Câu 7.** Khi một nhà cung cấp AI nhận dữ liệu học tập, cần đánh giá những gì ngoài bảo mật truyền tải?

**Gợi ý:** Mục đích xử lý, vai trò, dùng tiếp/huấn luyện, log, embedding, bên phụ, hạn lưu, quyền và khả năng xóa/hạn chế.

**Câu 8.** Vì sao không nên dùng điểm likelihood × impact để tự kết luận hoạt động đã hợp pháp?

**Gợi ý:** Điểm là công cụ ưu tiên nội bộ; nghĩa vụ pháp lý và căn cứ xử lý phải được xác định độc lập.

**Câu 9.** Một job xóa đã chạy thành công, nhưng sau restore dữ liệu trở lại. Rủi ro thiết kế nằm ở đâu?

**Gợi ý:** Thiếu kiểm soát trạng thái xóa, event replay, dữ liệu backup và quy trình khôi phục.

**Câu 10.** Nếu doanh nghiệp chỉ cần biết tỷ lệ hoàn thành khóa học để điều chỉnh nội dung, phương án nào có thể giảm rủi ro?

**Gợi ý:** Cân nhắc tổng hợp phù hợp, kiểm tra nhóm nhỏ, không tạo điểm cá nhân khi không cần, giảm dữ liệu và người nhận.

**Câu 11.** Vì sao dữ liệu từ lúc trẻ em còn nhỏ có thể tạo tác động lâu dài?

**Gợi ý:** Dữ liệu có thể được giữ, ghép với nguồn mới, công khai hoặc dùng để suy luận nhiều năm sau trong ngữ cảnh khác; cần xem quyền và biện pháp tăng cường theo luật áp dụng.

**Câu 12.** Rủi ro còn lại nên được đánh giá vào lúc nào?

**Gợi ý:** Sau khi biện pháp giảm thiểu được triển khai và kiểm chứng, có ghi giới hạn, bất định, người phê duyệt và kế hoạch theo dõi.

**Câu 13.** Làm thế nào phân biệt “rủi ro chưa kiểm chứng” với “rủi ro đã được giảm”?

**Gợi ý:** Kiểm soát cần được thực thi ở luồng thật và có bằng chứng; lời hứa trong kế hoạch không tự giảm likelihood hay impact.

**Câu 14.** Ai nên tham gia đánh giá mất quyền kiểm soát dữ liệu?

**Gợi ý:** Sản phẩm, kỹ thuật/data, privacy/pháp lý, bảo mật, vận hành/quyền chủ thể, nhà cung cấp và người có thẩm quyền; nên cân nhắc góc nhìn của nhóm người bị ảnh hưởng.

## 26. Checklist đánh giá rủi ro mất quyền kiểm soát dữ liệu

Trước khi phê duyệt một hoạt động xử lý hoặc thay đổi sản phẩm:

- [ ] Mục đích được định nghĩa cụ thể, có chủ sở hữu và phạm vi ngoài mục đích.
- [ ] Đã xác định nhóm chủ thể, đặc biệt trẻ em, nhân viên, người có vị thế dễ bị tổn thương và dữ liệu của người thứ ba.
- [ ] Đã lập bản đồ đầy đủ điểm thu, dữ liệu nguồn, dữ liệu dẫn xuất, API, SDK, queue, log, kho phân tích, AI, backup và bản xuất.
- [ ] Đã xác định bên nhận và mục đích sử dụng thực tế của từng bên.
- [ ] Căn cứ xử lý, điều kiện, thông báo và lựa chọn/quyền được xác định theo luật áp dụng.
- [ ] Đã kiểm tra sự cần thiết, mức độ dữ liệu và phương án không xử lý hoặc ít dữ liệu hơn.
- [ ] Có kịch bản rủi ro với trigger, điểm yếu, sự kiện, người bị ảnh hưởng và hệ quả cụ thể.
- [ ] Đã đánh giá tác động đến tự chủ, an toàn, danh tiếng, cơ hội và khả năng thực hiện quyền, không chỉ chi phí doanh nghiệp.
- [ ] Có lập luận cho khả năng và tác động; không dùng tích số để bỏ qua hệ quả nghiêm trọng hoặc yêu cầu pháp lý.
- [ ] Đã xem xét sự kết hợp dữ liệu, nhóm nhỏ, tái nhận diện và dữ liệu suy luận.
- [ ] Kiểm soát hiện có được phân loại ngăn ngừa, phát hiện, khắc phục và có bằng chứng vận hành.
- [ ] Đã đánh giá rủi ro từ chia sẻ đối tác, chuyển dữ liệu, công cụ AI và mục đích dùng tiếp.
- [ ] Các quyền áp dụng có quy trình tiếp nhận, xác minh, quyết định, thực thi và kiểm chứng.
- [ ] Quyết định rút lại/phản đối/xóa có thể được thực thi tại API, pipeline, queue và bên nhận khi cần.
- [ ] Thời hạn lưu giữ, trigger hết hạn, ngoại lệ, xử lý xóa và khôi phục được xác định.
- [ ] Có kiểm tra khả năng dữ liệu xuất hiện lại sau cache, retry, CDC hoặc restore.
- [ ] Có sàng lọc PIA/DPIA chuyên sâu theo yêu cầu luật và mức rủi ro thực tế.
- [ ] Kế hoạch giảm thiểu có chủ sở hữu, thời hạn, cách kiểm thử và điều kiện hoàn thành.
- [ ] Rủi ro còn lại chỉ được đánh giá sau khi biện pháp đã được xác minh.
- [ ] Quyết định phát hành/hoãn/dừng có người có thẩm quyền, căn cứ và lịch sử phiên bản.
- [ ] Có chỉ số giám sát, trigger đánh giá lại và xử lý khi phát hiện luồng ngoài phạm vi.
- [ ] Các cảnh báo và hồ sơ đánh giá không nhân bản dữ liệu cá nhân nhạy cảm không cần thiết.
- [ ] Người dùng có thông tin minh bạch và kênh liên hệ/quyền phù hợp với hoạt động thực tế.
- [ ] Những phần chưa rõ được đánh dấu cần xem xét, không tự kết luận đã an toàn hoặc hợp pháp.

Checklist là công cụ nhận diện khoảng trống và điều phối rủi ro, **không phải chứng nhận tuân thủ pháp luật hay bằng chứng rằng một hệ thống cụ thể đã đủ điều kiện hoạt động**.

## 27. Kết luận

**Rủi ro mất quyền kiểm soát dữ liệu xuất hiện khi thông tin cá nhân vượt khỏi giới hạn mục đích, sự minh bạch, khả năng quản trị hoặc khả năng thực thi quyền phù hợp — kể cả khi không xảy ra tấn công mạng.** Tình huống điển hình gồm thu thập thừa, dùng lại ngoài kỳ vọng, chia sẻ không truy vết, tạo nhãn suy luận, lưu dữ liệu quá lâu, không thể ngừng các pipeline và không khôi phục đúng trạng thái sau xóa.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, đánh giá rủi ro privacy phải bắt đầu từ **con người và tác động có thể xảy ra**, rồi truy ngược đến hoạt động xử lý, data flow, căn cứ, bên nhận và kiểm soát thực tế. Privacy by Design giúp phòng ngừa bằng cách giảm dữ liệu, giới hạn mục đích, kiểm soát chia sẻ, minh bạch, thực thi quyền và thiết kế xóa từ đầu. Việc chấm điểm rủi ro chỉ hữu ích khi đi cùng **bằng chứng, quyết định và giám sát rủi ro còn lại**.

**Trước khi đưa dữ liệu cá nhân vào một luồng mới, hãy hỏi: “Nếu dữ liệu rời khỏi mục đích và bối cảnh ban đầu, ai sẽ mất khả năng biết hoặc kiểm soát điều gì, hậu quả nào có thể xảy ra và chúng ta thực sự có cách ngăn, phát hiện, khắc phục hay không?”**
