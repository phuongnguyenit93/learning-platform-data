# Xác định dữ liệu cần bảo vệ cao hơn

> **Chương:** Trẻ em và dữ liệu nhạy cảm  
> **Phạm vi học tập:** Bảo vệ quyền riêng tư của cá nhân trong toàn bộ vòng đời dữ liệu: xác định mục đích, tối thiểu hóa thu thập, thông báo minh bạch, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Vì sao cần xác định dữ liệu phải bảo vệ ở mức cao hơn?

Không phải mọi dữ liệu cá nhân đều tạo ra cùng một mức rủi ro khi bị truy cập, sử dụng sai mục đích hoặc tiết lộ. Một địa chỉ email liên hệ công việc có thể gây phiền toái nếu bị lộ, trong khi hồ sơ khám bệnh, vị trí liên tục, dữ liệu sinh trắc học hay thông tin riêng tư của trẻ em có thể ảnh hưởng đến an toàn, danh dự, sức khỏe, cơ hội học tập và sự phát triển lâu dài của người liên quan.

**Xác định dữ liệu cần bảo vệ cao hơn** là quá trình nhận diện những dữ liệu hoặc hoạt động xử lý có thể gây tác động lớn hơn đến quyền và lợi ích của con người, từ đó áp dụng biện pháp pháp lý, tổ chức và kỹ thuật chặt chẽ hơn. Việc đánh giá không chỉ dựa trên tên trường trong database: cùng một trường dữ liệu có thể trở nên nhạy cảm khi được đặt trong ngữ cảnh đặc biệt hoặc kết hợp với dữ liệu khác.

Ví dụ:

- Trường `location` lưu tên thành phố để dự báo thời tiết có thể ít chi tiết hơn chuỗi tọa độ GPS theo từng phút. Chuỗi GPS có thể cho thấy địa chỉ nhà, lịch đi khám bệnh hoặc nơi trẻ thường đến.
- Một mã định danh ngẫu nhiên có thể không tiết lộ tên trực tiếp, nhưng nếu được dùng để nối hàng nghìn sự kiện truy cập, nó có thể tạo hồ sơ hành vi rất chi tiết về một người.
- Điểm số của một bài kiểm tra trong ứng dụng học tập có thể tiết lộ năng lực hoặc tình trạng học tập của một học sinh, đặc biệt khi đi kèm tuổi, lớp, trường, tên giáo viên và nhận xét cá nhân.
- Một ảnh thông thường có thể chứa giấy tờ tùy thân, thông tin sức khỏe, vị trí trong metadata hoặc hình ảnh của trẻ em.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dữ liệu cá nhân, dữ liệu nhạy cảm theo pháp luật áp dụng, dữ liệu có nguy cơ cao theo ngữ cảnh và dữ liệu của trẻ em.
2. Nhận diện dữ liệu có thể định danh trực tiếp, gián tiếp, được suy luận hoặc trở nên nhạy cảm khi kết hợp.
3. Lập danh mục và đánh giá dữ liệu theo tính chất, chủ thể, mục đích, phương thức xử lý và hậu quả có thể xảy ra.
4. Gắn mức bảo vệ phù hợp với quyền truy cập, mã hóa, chia sẻ, thời hạn lưu và thực hiện quyền của chủ thể dữ liệu.
5. Biết khi nào cần đánh giá tác động quyền riêng tư và rà soát chuyên môn trước khi triển khai.

## 2. Phân biệt khái niệm trước khi phân loại

| Khái niệm | Ý nghĩa thực hành | Ví dụ |
| --- | --- | --- |
| **Dữ liệu cá nhân** | Thông tin liên quan đến một người đã được xác định hoặc có thể xác định, trực tiếp hoặc gián tiếp, theo phạm vi định nghĩa áp dụng. | Họ tên, địa chỉ, email, số điện thoại, tài khoản, định danh thiết bị liên kết người dùng. |
| **Dữ liệu cá nhân nhạy cảm/được bảo vệ đặc biệt theo luật** | Những nhóm dữ liệu mà pháp luật hoặc quy định chuyên ngành xác định cần điều kiện xử lý, biện pháp bảo vệ hoặc nghĩa vụ bổ sung. | Một số dữ liệu về sức khỏe, sinh trắc học, đời sống riêng tư, tài chính hoặc thuộc tính được bảo vệ, tùy hệ thống pháp luật. |
| **Dữ liệu có rủi ro cao theo ngữ cảnh** | Dữ liệu có thể gây hậu quả nghiêm trọng khi bị xử lý sai, dù tên trường không mặc nhiên nằm trong một danh mục nhạy cảm của luật. | Lịch sử vị trí chi tiết, địa chỉ nơi trú ẩn, hồ sơ hoạt động của trẻ em, mã liên kết hồ sơ. |
| **Dữ liệu của trẻ em** | Dữ liệu liên quan đến người thuộc độ tuổi được xác định là trẻ em/người chưa thành niên theo quy định áp dụng. | Hồ sơ học sinh, thông tin người giám hộ, ảnh, lịch sinh hoạt, lịch sử sử dụng sản phẩm. |
| **Dữ liệu suy luận/được tạo ra** | Thuộc tính được hệ thống dự đoán hoặc suy ra từ dữ liệu khác. | Dự đoán tình trạng sức khỏe, hoàn cảnh gia đình, khả năng bỏ học, sở thích nhạy cảm. |
| **Dữ liệu đã mã hóa/giả danh** | Dữ liệu đã được bảo vệ bằng mật mã hoặc thay định danh nhưng có thể còn khả năng liên kết với cá nhân. | Mã người dùng thay tên, ciphertext có khóa giải mã, ID trong tập phân tích. |
| **Dữ liệu ẩn danh** | Dữ liệu được xử lý để cá nhân không còn khả năng bị nhận diện theo tiêu chuẩn và rủi ro tái định danh áp dụng. | Báo cáo tổng hợp được đánh giá đủ an toàn để không suy ra từng người. |

**Hai cách phân loại phải được thực hiện song song:** (1) xem một loại dữ liệu có thuộc nhóm chịu yêu cầu pháp lý đặc biệt hay không; (2) đánh giá mức độ rủi ro thực tế đối với con người trong hoạt động xử lý cụ thể. Danh mục nhạy cảm theo luật không phải là toàn bộ danh mục dữ liệu có thể gây hại.

Các khái niệm “trẻ em”, “dữ liệu nhạy cảm”, “sự đồng ý”, “người đại diện” và nghĩa vụ bảo vệ có thể khác theo quốc gia, dịch vụ, nhóm tuổi hoặc loại dữ liệu. Khi áp dụng, nhóm pháp chế/privacy cần xác nhận đúng văn bản pháp luật và phiên bản hiện hành. **Không áp dụng một ngưỡng tuổi hay một danh mục nhạy cảm duy nhất cho tất cả sản phẩm và thị trường.**

### 2.1. “Đã hash hoặc mã hóa” không tự động hết nhạy cảm

Nếu tổ chức có khóa giải mã, bảng ánh xạ hoặc dữ liệu phụ trợ cho phép liên kết đến một người, dữ liệu mã hóa hay giả danh thường vẫn nằm trong phạm vi quản lý dữ liệu cá nhân. Ví dụ, `SHA256(email)` có thể bị dò bằng danh sách email phổ biến, còn `student_id` không chứa tên nhưng vẫn ánh xạ được với học sinh trong hệ thống trường.

**Ẩn danh hóa phải dựa vào khả năng tái định danh**, xét đến dữ liệu có sẵn, người nhận, mức độ chi tiết, nhóm nhỏ và công nghệ liên kết có thể sử dụng; đổi tên cột hoặc xóa họ tên không đủ.

## 3. Nhóm dữ liệu cần chú ý bảo vệ tăng cường

Bảng sau là **bản đồ rà soát ban đầu**, không tuyên bố tất cả các nhóm đều được xếp cùng một danh mục pháp lý ở mọi nơi.

| Nhóm | Ví dụ cần nhận diện | Rủi ro nếu lộ hoặc sử dụng sai | Gợi ý bảo vệ |
| --- | --- | --- | --- |
| **Sức khỏe** | Chẩn đoán, bệnh sử, kết quả xét nghiệm, đơn thuốc, tình trạng tâm lý | Kỳ thị, xâm phạm đời sống riêng tư, ảnh hưởng việc làm/bảo hiểm | Quyền theo vai trò, mã hóa, giới hạn mục đích, lưu giữ chặt chẽ. |
| **Sinh trắc học/định danh sinh học** | Mẫu khuôn mặt, vân tay, mống mắt, voiceprint dùng nhận diện | Khó thay thế khi bị lộ, giả mạo danh tính, theo dõi trái phép | Chỉ thu khi thực sự cần, dùng API xác thực của thiết bị khi phù hợp; không lưu mẫu gốc nếu chỉ cần kết quả xác thực. |
| **Định danh và giấy tờ** | Số giấy tờ, ảnh hộ chiếu/căn cước, thông tin định danh chính thức | Giả mạo, chiếm đoạt tài khoản, lừa đảo | Giới hạn người xem, che trường trên màn hình, tách kho lưu, kiểm soát xuất. |
| **Tài chính/thanh toán** | Tài khoản ngân hàng, lịch sử giao dịch, thông tin tín dụng, số thẻ | Thiệt hại tài chính, gian lận, lộ đời sống cá nhân | Tokenization khi phù hợp, hạn chế lưu, phân quyền và biện pháp chuyên ngành. |
| **Thuộc tính riêng tư được bảo vệ** | Dữ liệu về tín ngưỡng, quan điểm, đời sống tình dục, đặc điểm cá nhân được luật bảo vệ | Phân biệt đối xử, kỳ thị, đe dọa an toàn | Tránh thu nếu không cần, kiểm soát mục đích, giới hạn chia sẻ. |
| **Vị trí và hành vi chi tiết** | GPS liên tục, đường đi, địa điểm thường đến, lịch sử truy cập có thể liên kết | Theo dõi đời sống, suy luận nơi ở, thói quen và hoạt động riêng tư | Giảm độ chính xác/tần suất, giới hạn retention, tránh liên kết xuyên dịch vụ. |
| **Thông tin liên lạc riêng tư** | Tin nhắn, nhật ký cuộc gọi, tệp gửi riêng, danh bạ | Tiết lộ mối quan hệ, bí mật cá nhân và dữ liệu người thứ ba | Hạn chế truy cập nội dung, không ghi vào log, mã hóa phù hợp. |
| **Dữ liệu trẻ em** | Ngày sinh, trường/lớp, ảnh, điểm số, tiến độ học, vị trí, tương tác trực tuyến | Rủi ro lâu dài do mất kiểm soát, quấy rối, lập hồ sơ, ảnh hưởng phát triển | Phạm vi mặc định chặt, giảm theo dõi, giới hạn hiển thị/chia sẻ, quy trình dành cho trẻ và người đại diện theo quy định. |
| **Dữ liệu người dễ bị tổn thương** | Địa chỉ nơi trú ẩn, hồ sơ hỗ trợ xã hội, dữ liệu của nạn nhân bạo lực | Nguy cơ tổn hại thân thể, bị tìm kiếm hoặc kỳ thị | Kiểm soát truy cập theo nhu cầu thật, hạn chế tra cứu hàng loạt và xuất dữ liệu. |
| **Thông tin xác thực và bí mật** | Mật khẩu, mã OTP, token phiên, khóa riêng, mật khẩu khôi phục | Chiếm quyền và dẫn đến lộ nhiều loại dữ liệu khác | Không log plaintext; hash mật khẩu đúng chuẩn; bảo vệ secret và vòng đời khóa. |

**Thông tin xác thực** không nhất thiết được định nghĩa là “dữ liệu cá nhân nhạy cảm” trong mọi khuôn khổ, nhưng cần được bảo vệ rất nghiêm vì có thể mở quyền truy cập đến hàng loạt hồ sơ nhạy cảm. Đây là ví dụ điển hình cho việc **mức bảo vệ kỹ thuật phải dựa trên tác động thực tế, không chỉ nhãn pháp lý**.

### 3.1. Bản thân tên trường không đủ để kết luận

- Trường `school` có thể chỉ là tên một trường công khai trong danh sách chọn; khi gắn với `student_id`, lớp học và lịch trình, nó có thể làm tăng rủi ro đối với một đứa trẻ.
- Trường `age` là nhóm tuổi tổng quát trong báo cáo tổng hợp khác với ngày sinh đầy đủ kèm tên và địa chỉ.
- Trường `score` có thể là điểm trò chơi hoặc kết quả đánh giá khả năng học tập; cách sử dụng và hậu quả khác nhau.
- Một bản ghi `customer_note` có thể chứa mô tả bệnh tật hay hoàn cảnh gia đình mà người dùng tự nhập, dù schema không gắn nhãn “health”.

Vì vậy, phân loại cần đọc **ý nghĩa và nội dung có thể xuất hiện trong trường**, các quy tắc nhập liệu và luồng sử dụng, không chỉ đoán từ tên cột.

## 4. Nhận diện dữ liệu trẻ em: đối tượng và hoàn cảnh xử lý

Trẻ em có thể khó đánh giá đầy đủ tác động lâu dài khi cung cấp dữ liệu hoặc tham gia môi trường số. Dữ liệu của trẻ thường được chia sẻ qua nhiều chủ thể như cha mẹ, nhà trường, câu lạc bộ, ứng dụng học tập, thiết bị gia đình và dịch vụ lưu trữ. Khi định danh hoặc hồ sơ hành vi tồn tại lâu, tác động có thể kéo dài đến giai đoạn trưởng thành.

### 4.1. Không chỉ dữ liệu do trẻ trực tiếp cung cấp

Một dịch vụ có thể thu thập dữ liệu trẻ em từ:

1. **Trẻ trực tiếp nhập:** biệt danh, ảnh đại diện, bài viết, câu trả lời, tệp bài tập.
2. **Cha mẹ/người đại diện cung cấp:** họ tên, ngày sinh, địa chỉ, hồ sơ sức khỏe hoặc thông tin hỗ trợ học tập.
3. **Nhà trường/đối tác gửi:** lớp học, danh sách tham gia, điểm danh, kết quả đánh giá.
4. **Thiết bị và SDK tự tạo:** định danh ứng dụng, vị trí, thời gian học, sự kiện tương tác, thông số thiết bị.
5. **Hệ thống suy luận:** dự đoán trình độ, nguy cơ học chậm, thói quen sử dụng, hành vi hoặc nhu cầu hỗ trợ.
6. **Người dùng khác tạo:** ảnh nhóm, bình luận, đánh dấu tên, lời nhắn hoặc tệp liên quan đến trẻ.

Dữ liệu được tạo ra trong hệ thống vẫn phải được đánh giá ngay cả khi trẻ chưa từng gõ nó vào biểu mẫu.

### 4.2. Ngưỡng tuổi và người đại diện

Pháp luật có thể quy định độ tuổi và điều kiện khác nhau đối với quyền tự quyết, sự đồng ý của trẻ, sự đồng ý của cha mẹ/người giám hộ và các thủ tục xác minh. Cần xác định **khu vực pháp lý áp dụng, đối tượng dịch vụ, mục đích, độ tuổi có liên quan và cách thực hiện quyền** trước khi thiết kế onboarding.

Không nên mặc định yêu cầu trẻ tải giấy tờ tùy thân chỉ để “chứng minh tuổi”, vì biện pháp này có thể tạo ra thêm dữ liệu nhạy cảm và rủi ro lớn hơn. Khi cần age assurance, ưu tiên phương án **đủ tin cậy và ít xâm lấn tương ứng với rủi ro**, hạn chế giữ thông tin chứng minh tuổi và không sử dụng kết quả cho quảng cáo hay lập hồ sơ ngoài mục đích.

### 4.3. Môi trường hiển thị, giao tiếp và theo dõi

Ứng dụng có người dùng là trẻ em cần xem xét riêng:

- Hồ sơ cá nhân, ảnh và vị trí có công khai với người lạ hay không.
- Người khác có thể tìm kiếm, nhắn tin, mời kết bạn hoặc tải dữ liệu của trẻ không.
- Thiết lập mặc định có chia sẻ quá nhiều dữ liệu hoặc bật cá nhân hóa/theo dõi hành vi không.
- Nội dung và ngôn ngữ thông báo có dễ hiểu đối với độ tuổi tương ứng không.
- Cha mẹ/người đại diện và trẻ có thể thực hiện những quyền, lựa chọn nào trong từng tình huống.
- Cơ chế hỗ trợ báo cáo quấy rối, bảo vệ tài khoản và xử lý yêu cầu an toàn có phù hợp không.

**Không suy rằng mọi dữ liệu của trẻ đều giống nhau**, nhưng nên đánh giá thận trọng hơn vì đối tượng và khả năng gây hậu quả lâu dài. Cũng không nên coi “người đại diện đồng ý” là giấy phép sử dụng mọi dữ liệu cho mục đích mới.

## 5. Dữ liệu nhạy cảm có thể hình thành từ suy luận và kết hợp

Những rủi ro khó thấy nhất thường không nằm ở một cột đơn lẻ mà phát sinh khi liên kết các điểm dữ liệu.

### 5.1. Tái định danh từ tổ hợp dữ liệu

Giả sử một bảng chỉ có:

```text
area=district-5
school_year=grade-8
activity=appointment_at_specialized_clinic
time=2026-11-30T08:30
```

Nếu một nhóm học sinh trong khu vực rất nhỏ và thông tin lịch hẹn từ nơi khác có thể được liên kết, bản ghi có thể tiết lộ danh tính hoặc thông tin sức khỏe ngay cả khi đã xóa họ tên. Ví dụ này chỉ nhằm minh họa **nguy cơ liên kết**; mức độ rủi ro thực tế phụ thuộc quy mô nhóm, nguồn dữ liệu phụ trợ và khả năng của người nhận.

Khi kiểm tra dữ liệu, phải xét:

- **Định danh trực tiếp:** tên, số giấy tờ, email, số điện thoại.
- **Định danh gián tiếp:** ID, địa chỉ IP, thời gian/địa điểm, định danh thiết bị, mã hồ sơ.
- **Quasi-identifiers:** tổ hợp đặc điểm có thể phân biệt cá nhân, như độ tuổi, khu vực, trường/lớp.
- **Dữ liệu suy luận:** nhãn dự đoán sức khỏe, hoàn cảnh kinh tế, tâm lý hoặc nguy cơ hành vi.
- **Khả năng ghép với dữ liệu khác:** CRM, dữ liệu quảng cáo, hồ sơ công khai, lịch sử giao dịch, log.

### 5.2. Suy luận không biến dữ liệu thành vô hại

Một mô hình có thể dự đoán “học sinh cần hỗ trợ tâm lý” từ giờ truy cập, nội dung tìm kiếm và tiến độ học. Dù nhãn này do thuật toán tạo ra, nó vẫn có thể ảnh hưởng đến học sinh nếu bị công bố hoặc dùng để quyết định cơ hội tiếp cận dịch vụ. Việc phân loại cần xét **ý nghĩa suy luận, độ tin cậy, sai lệch mô hình và hậu quả sử dụng**, kể cả khi dự đoán có thể sai.

Đừng lưu thuộc tính suy luận nhạy cảm “phòng khi dùng sau”; hãy kiểm tra tính cần thiết, nguồn dữ liệu, tính phù hợp của quyết định và các yêu cầu áp dụng khi dùng hệ thống tự động.

### 5.3. Một trường trở nên nhạy cảm theo chức năng

| Dữ liệu | Ngữ cảnh ít rủi ro hơn | Ngữ cảnh cần đánh giá bảo vệ cao hơn |
| --- | --- | --- |
| Vị trí | Thành phố được chọn để xem thời tiết | GPS chính xác ghi liên tục của trẻ hoặc người cần bảo vệ an toàn |
| Thời gian | Thời gian xử lý request tổng hợp | Lịch di chuyển, giờ có mặt tại phòng khám hoặc nơi trú ẩn |
| Ảnh | Ảnh minh họa không chứa người | Ảnh giấy tờ, ảnh y tế, hình ảnh nhận diện trẻ em |
| Mã người dùng | ID ngẫu nhiên không liên kết trong báo cáo an toàn | ID có thể tra cứu tên, hồ sơ tài chính và lịch sử hành vi |
| Điểm số | Điểm trò chơi không liên kết cá nhân | Hồ sơ năng lực học sinh, dữ liệu để xếp hạng hoặc quyết định cơ hội |
| Nội dung chat | Tin nhắn hỗ trợ về lỗi giao diện | Mô tả bệnh tật, bạo lực, bí mật gia đình hoặc thông tin của trẻ |

## 6. Quy trình xác định dữ liệu cần bảo vệ cao hơn

Có thể thực hiện đánh giá theo sáu bước trước khi triển khai tính năng hoặc khi thay đổi mục đích xử lý:

### Bước 1 — Vẽ bản đồ dữ liệu

Liệt kê dữ liệu từ khi thu thập, tạo ra, truyền đi, lưu trữ đến chia sẻ và xóa. Bao gồm cả dữ liệu trong:

- Form, API, mobile/web SDK, cảm biến, tệp tải lên, camera, microphone.
- Database chính, cache, queue, công cụ tìm kiếm và kho phân tích.
- Log, trace, crash report, ticket hỗ trợ, ảnh màn hình và bản export.
- Backup, kho lưu dài hạn, môi trường thử nghiệm và tài khoản của nhà cung cấp.
- Thuộc tính tính toán, embedding, điểm dự đoán, hồ sơ suy luận nếu có thể liên quan đến cá nhân.

Đối với mỗi luồng, ghi rõ **chủ thể dữ liệu, mục đích, nguồn, người nhận, nơi lưu, khả năng liên kết và thời hạn lưu**.

### Bước 2 — Kiểm tra nhóm pháp lý và chính sách

So sánh từng nhóm dữ liệu với quy định áp dụng về dữ liệu cá nhân, trẻ em, dữ liệu nhạy cảm, yêu cầu lưu giữ/chia sẻ, quy định chuyên ngành và chính sách của tổ chức. Nếu phạm vi pháp lý chưa rõ, đánh dấu **cần rà soát pháp chế/privacy**; không tự kết luận dựa trên tên trường.

### Bước 3 — Xem xét rủi ro và khả năng gây hại

Đặt câu hỏi: “Nếu dữ liệu bị lộ, liên kết, sửa hoặc sử dụng trái mục đích thì ai có thể bị ảnh hưởng và ảnh hưởng thế nào?”. Cân nhắc **khả năng xảy ra**, **mức độ hậu quả**, số người bị tác động, đối tượng trẻ em/dễ bị tổn thương và khả năng phục hồi sau sự cố.

### Bước 4 — Xác định mức bảo vệ và người chịu trách nhiệm

Gắn nhãn theo chính sách tổ chức, ví dụ `STANDARD`, `ELEVATED`, `RESTRICTED`. Đây là **mô hình minh họa**, không phải cấp độ pháp lý mặc định. Chọn người phê duyệt, biện pháp bảo vệ, thời hạn đánh giá lại và yêu cầu truy cập dữ liệu.

### Bước 5 — Áp dụng kiểm soát vào luồng xử lý

Thiết lập giảm thu thập, xác minh quyền, mã hóa, giới hạn xuất dữ liệu, retention, quyền chủ thể, logging tối thiểu và cơ chế kiểm soát nhà cung cấp theo mức rủi ro. Gắn nhãn dữ liệu mà không thay đổi cách hệ thống xử lý **không tạo ra mức bảo vệ thực tế**.

### Bước 6 — Kiểm thử, giám sát và cập nhật

Kiểm thử bằng dữ liệu giả; đối chiếu network, log, backup, API, dashboard và quyền nhân viên. Đánh giá lại khi thay đổi mục đích, thêm trường dữ liệu, liên kết nguồn mới, mở quyền truy cập, tích hợp SDK hoặc thay nhà cung cấp.

```mermaid
flowchart TD
    A[Khám phá nguồn và luồng dữ liệu] --> B[Xác định chủ thể / khả năng liên kết]
    B --> C[Kiểm tra luật và chính sách áp dụng]
    C --> D[Đánh giá tác động và bối cảnh xử lý]
    D --> E[Chọn mức bảo vệ và chủ sở hữu]
    E --> F[Áp dụng kiểm soát vòng đời]
    F --> G[Kiểm thử và giám sát]
    G --> H{Thay đổi mục đích, dữ liệu hoặc bên nhận?}
    H -->|Có| A
    H -->|Không| G
```

## 7. Tiêu chí đánh giá rủi ro dữ liệu trong thực hành

Để các nhóm thống nhất cách phân loại, có thể dùng **ma trận định tính**. Không nhất thiết phải gán điểm cho mọi trường; đánh giá định tính kết hợp giải thích rõ thường quan trọng hơn một con số có vẻ chính xác.

| Tiêu chí | Câu hỏi đánh giá | Chỉ báo cần xem xét |
| --- | --- | --- |
| **Bản chất dữ liệu** | Có thuộc danh mục nhạy cảm/đặc biệt hay không? | Hồ sơ sức khỏe, định danh sinh trắc, tài chính, thông tin xác thực. |
| **Chủ thể dữ liệu** | Có trẻ em hoặc người dễ bị tổn thương không? | Tuổi/nhóm tuổi theo luật, hoàn cảnh phụ thuộc, nguy cơ an toàn. |
| **Khả năng nhận diện** | Có xác định cá nhân trực tiếp, gián tiếp hoặc qua liên kết không? | Mã định danh, vị trí, thời điểm, nguồn dữ liệu phụ trợ. |
| **Độ chi tiết và tính liên tục** | Dữ liệu là một điểm rời rạc hay lịch sử kéo dài? | GPS liên tục, nhật ký tương tác theo phút, hồ sơ tích lũy nhiều năm. |
| **Mục đích và hậu quả sử dụng** | Dữ liệu chỉ hỗ trợ tính năng hay dùng để đánh giá, dự đoán, ra quyết định? | Phân loại cá nhân, ưu tiên dịch vụ, chia sẻ thương mại hoặc quyết định có ảnh hưởng. |
| **Phạm vi truy cập/chia sẻ** | Bao nhiêu nhân viên, đối tác, hệ thống có thể đọc? | Dashboard mở rộng quyền, bên thứ ba, API truy xuất hàng loạt. |
| **Khả năng khôi phục** | Nếu bị lộ hoặc sai, có dễ thay thế và khắc phục không? | Khóa có thể thay; mẫu sinh trắc hoặc lịch sử riêng tư khó “đổi”. |
| **Thời hạn lưu và tích lũy** | Dữ liệu tồn tại bao lâu, có thêm bản sao không? | Backup, log, export, môi trường test, nhiều nhà cung cấp. |
| **Hậu quả tiềm tàng** | Có thể gây tổn thất tài chính, kỳ thị, nguy hiểm thể chất hoặc tổn hại lâu dài? | Bị theo dõi, lừa đảo, quấy rối, ảnh hưởng cơ hội học tập/việc làm. |

### 7.1. Phân loại mức bảo vệ minh họa

| Mức nội bộ | Đặc trưng | Ví dụ giả định | Bảo vệ tối thiểu gợi ý |
| --- | --- | --- | --- |
| `STANDARD` | Dữ liệu cá nhân có rủi ro thông thường trong mục đích kiểm soát tốt | Email liên hệ hỗ trợ ít trường, được giới hạn quyền và thời gian lưu | Kiểm soát truy cập, truyền an toàn, retention, minh bạch và quy trình thực hiện quyền. |
| `ELEVATED` | Dữ liệu có khả năng gây ảnh hưởng cao hơn khi liên kết, bị lộ hoặc dùng sai | Địa chỉ đầy đủ, lịch sử giao dịch chi tiết, tiến độ học theo tài khoản | Quyền chặt hơn, hạn chế xuất, giám sát truy cập, mã hóa phù hợp, giảm trường và thời hạn lưu. |
| `RESTRICTED` | Dữ liệu đặc biệt nhạy cảm, liên quan trẻ em/rủi ro nghiêm trọng hoặc xử lý có hậu quả lớn | Hồ sơ sức khỏe gắn danh tính, tài liệu định danh, lịch vị trí chính xác của trẻ | Tách nhiệm vụ, duyệt quyền theo nhu cầu, kiểm toán sâu, mã hóa theo lớp, DPIA/đánh giá rủi ro và kiểm soát chia sẻ. |

**Không hạ mức chỉ vì số bản ghi ít hoặc dữ liệu đã được mã hóa.** Một hồ sơ sức khỏe của một cá nhân vẫn có thể gây hậu quả nghiêm trọng nếu lộ. Ngược lại, xử lý tổng hợp đã được đánh giá ẩn danh đúng cách có thể có rủi ro khác với dữ liệu ở mức hồ sơ. Quyết định cuối cùng dựa trên chính sách và pháp luật, không dùng bảng ví dụ như bảng quy tắc máy móc.

### 7.2. Mức bảo vệ của một tập dữ liệu kết hợp

Nếu bảng `orders` chứa email thông thường và trường `medical_delivery_note`, không nên dán nhãn cả bảng “an toàn” dựa vào phần lớn cột. Các trường đặc biệt cần bảo vệ riêng; nếu không thể tách quyền ở mức trường, **toàn bộ tập dữ liệu hoặc hệ thống phải được xử lý theo mức rủi ro phù hợp với phần nhạy cảm nhất có thể truy cập**.

Mức bảo vệ cũng có thể tăng do quy mô và cách dùng: một lịch sử click đã giả danh nhưng tích lũy nhiều năm và liên kết với hồ sơ trẻ em có thể rủi ro hơn từng sự kiện đơn lẻ.

## 8. Ví dụ: lập danh mục cho nền tảng học trực tuyến

Giả sử một sản phẩm hỗ trợ học sinh và giáo viên theo dõi tiến độ làm bài. Nhóm phát triển muốn bổ sung chức năng gợi ý bài học và bảng theo dõi lớp.

| Trường dữ liệu | Mục đích ban đầu | Rủi ro cần rà soát | Hướng xử lý |
| --- | --- | --- | --- |
| Mã học sinh | Gắn kết quả với tài khoản học tập | Ánh xạ được về một trẻ cụ thể | Mã tham chiếu nội bộ; giới hạn quyền tra cứu ánh xạ. |
| Họ tên, trường/lớp | Hiển thị danh sách lớp cho giáo viên | Tiết lộ danh tính và nơi học | Hiển thị trong đúng nhóm người được phép; không công khai tìm kiếm. |
| Ngày sinh | Xác định chức năng và quyền theo độ tuổi khi cần | Dữ liệu trẻ em, tăng khả năng định danh | Chỉ thu khi thật sự cần; cân nhắc nhóm tuổi; hạn chế retention. |
| Điểm từng câu hỏi | Phản hồi học tập | Lộ năng lực và sở thích học tập | Chỉ học sinh, người đại diện/giáo viên được phép theo vai trò; tránh dùng cho quảng cáo. |
| Nhận xét của giáo viên | Hỗ trợ học tập | Có thể chứa thông tin sức khỏe, hoàn cảnh gia đình hoặc mô tả nhạy cảm | Hướng dẫn không nhập dữ liệu thừa; quyền hạn chế và kiểm tra nội dung. |
| Lịch sử sử dụng chi tiết | Chẩn đoán lỗi và cải thiện sản phẩm | Tạo hồ sơ hành vi của trẻ | Ưu tiên chỉ số tổng hợp; giới hạn event, định danh và thời gian lưu. |
| Ảnh đại diện | Nhận biết tài khoản | Ảnh trẻ có thể bị sao chép/tiết lộ | Tùy chọn, không công khai mặc định, kiểm soát tải xuống/chia sẻ. |
| Dự đoán “cần hỗ trợ đặc biệt” | Gợi ý can thiệp | Có thể tạo nhãn nhạy cảm, sai lệch hoặc ảnh hưởng cơ hội | Xem xét tính cần thiết, hậu quả, người có quyền xem, đánh giá tác động và giám sát con người. |
| Email người giám hộ | Liên lạc khi cần | Liên kết trẻ với người đại diện | Không đưa vào log, quảng cáo hoặc dashboard rộng quyền. |

**Thiết kế tốt không bắt đầu bằng việc thu tất cả rồi mới mã hóa.** Nếu báo cáo hiệu năng bài học chỉ cần tỷ lệ hoàn thành theo lớp, có thể tổng hợp trên máy chủ và giới hạn quyền thấy danh sách học sinh. Nếu không có mục đích cần thiết, không nên giữ lịch sử nhấn chuột chi tiết hoặc dự đoán về tâm lý của trẻ.

### 8.1. Luồng dữ liệu mẫu

```mermaid
flowchart LR
    A[Học sinh / người đại diện] --> B[Ứng dụng học tập]
    B --> C[API kiểm tra mục đích, vai trò]
    C --> D[(Kho hồ sơ học tập)]
    C --> E[Chỉ số học tập được giảm chi tiết]
    E --> F[Dashboard theo vai trò]
    D --> G[Quy trình truy cập, sửa, xóa theo điều kiện áp dụng]
    C --> H[Nhật ký kỹ thuật tối thiểu]
    I[Phụ trách privacy / an ninh] -.-> C
    I -.-> E
    I -.-> G
```

Không gửi tên học sinh, nội dung bài làm hoặc nhận xét giáo viên vào công cụ giám sát hệ thống chỉ để dễ gỡ lỗi. Nếu có hệ thống AI hoặc analytics hỗ trợ gợi ý, dữ liệu đưa vào phải được đánh giá riêng về phạm vi, mục đích, khả năng liên kết, người nhận và retention.

## 9. Biện pháp bảo vệ tương ứng với mức rủi ro

### 9.1. Tối thiểu hóa và giới hạn mục đích

Trước khi xây trường mới, hỏi **“Chức năng sẽ ngừng hoạt động ra sao nếu không thu trường này?”**. Nếu không có nhu cầu cụ thể, bỏ thu. Khi có thể, thay ngày sinh đầy đủ bằng nhóm tuổi, vị trí chính xác bằng khu vực, dữ liệu học sinh cá nhân bằng thống kê phù hợp hoặc ảnh gốc bằng đặc trưng tối thiểu thực sự cần.

Không tái sử dụng thông tin được thu cho học tập, chăm sóc sức khỏe hay an toàn của trẻ sang quảng cáo, profiling hoặc mục đích thương mại khác nếu chưa kiểm tra điều kiện và lựa chọn xử lý tương ứng.

### 9.2. Phân quyền truy cập và tách nhiệm vụ

Quyền tối thiểu cần được áp dụng ở **API, database, dịch vụ xử lý và công cụ vận hành**, không chỉ ẩn nút ở giao diện:

- Giáo viên có thể xem dữ liệu cần cho học sinh mình phụ trách nhưng không tự được xem mọi lớp.
- Nhân viên hỗ trợ kỹ thuật có thể cần mã lỗi/request ID, không cần đọc nội dung tư vấn hay hồ sơ sức khỏe.
- Nhà phân tích sản phẩm có thể dùng báo cáo tổng hợp, không cần lịch sử từng trẻ.
- Tài khoản máy chủ có quyền giải mã trường nhạy cảm chỉ khi dịch vụ thực sự cần.
- Tác vụ xuất dữ liệu hoặc truy vấn hàng loạt cần giới hạn, giám sát và phê duyệt theo rủi ro.

Với thông tin đặc biệt nhạy cảm, nên có cơ chế kiểm soát đối tượng truy cập, mục đích truy cập, thời điểm và lịch sử sử dụng; tránh tài khoản chia sẻ hoặc quyền admin toàn bộ không được giám sát.

### 9.3. Mã hóa, giả danh, masking và ẩn danh hóa

| Biện pháp | Đóng góp | Giới hạn |
| --- | --- | --- |
| **TLS/mã hóa khi truyền** | Giảm nguy cơ nghe lén trên các chặng giao tiếp | Bên nhận có thể tiếp tục xử lý dữ liệu sau khi giải mã. |
| **Mã hóa khi lưu** | Bảo vệ dữ liệu trên đĩa, backup, snapshot theo mô hình rủi ro | Ứng dụng có quyền đọc vẫn có thể thấy plaintext. |
| **Mã hóa ở tầng ứng dụng/trường** | Hạn chế một số đường đọc database trực tiếp | Cần quản lý khóa, phân quyền giải mã và kiểm soát log/bộ nhớ. |
| **Masking khi hiển thị** | Giới hạn trường thấy trên màn hình hỗ trợ, báo cáo | Bản gốc vẫn cần bảo vệ ở nguồn. |
| **Pseudonymization** | Giảm lộ định danh trực tiếp và hạn chế một số đường liên kết | Có thể tái liên kết; thường vẫn là dữ liệu cá nhân. |
| **Tổng hợp/ẩn danh hóa phù hợp** | Giảm hoặc loại khả năng nhận diện khi được đánh giá đúng | Nhóm quá nhỏ, dữ liệu hiếm hoặc nguồn phụ trợ có thể gây tái định danh. |

Không sử dụng “đã mã hóa” hoặc “đã hash” như lý do bỏ qua các yêu cầu về minh bạch, quyền chủ thể, thời hạn lưu hay kiểm soát chia sẻ.

### 9.4. Logging và giám sát

Hệ thống nên ghi **ai đã truy cập loại tài nguyên nào, với kết quả gì và khi nào** ở mức phù hợp để phát hiện lạm dụng mà không sao chép nguyên hồ sơ vào log. Ví dụ, dùng `event=student_record_viewed`, `actor_ref`, `resource_ref`, `purpose_code`, `outcome`; không log nhận xét học sinh hoặc kết quả y tế.

Audit log có thể vẫn chứa mã có khả năng liên kết đến cá nhân, nên cần phân quyền, giới hạn thời hạn lưu và bảo vệ tương ứng. Đặc biệt không log OTP, mật khẩu, token, dữ liệu sinh trắc thô hoặc nội dung hồ sơ nhạy cảm.

### 9.5. Chia sẻ dữ liệu và nhà cung cấp

Trước khi gửi dữ liệu cho đối tác/SDK/công cụ phân tích, cần xác định:

1. Đối tác cần đúng trường nào để thực hiện mục đích gì?
2. Có thể dùng dữ liệu tổng hợp, mã giả danh hoặc đưa xử lý về nội bộ không?
3. Có thể liên kết dữ liệu với tài khoản hay thông tin từ khách hàng khác không?
4. Dữ liệu được lưu ở đâu, trong bao lâu, có thể xuất/chia sẻ tiếp không?
5. Quy trình hạn chế/xóa dữ liệu và hỗ trợ quyền của chủ thể được thực hiện thế nào?

Với dữ liệu trẻ em và dữ liệu nhạy cảm, không nên bật mặc định chia sẻ chi tiết hành vi cho công cụ quảng cáo hoặc analytics chỉ vì một SDK cung cấp tính năng đó.

### 9.6. Lưu giữ và xóa dữ liệu

Thời hạn lưu phải gắn với mục đích và nghĩa vụ áp dụng; hạn lưu không nên mặc định vô thời hạn. Danh mục phải bao phủ database, cache, file upload, bản xuất CSV, log, backup và bên thứ ba. Khi nhận yêu cầu xóa đủ điều kiện, phải có khả năng tìm các bản sao liên quan và áp dụng quy trình phù hợp. Nếu một phần dữ liệu phải giữ vì nghĩa vụ hợp lệ, cần giải thích và hạn chế xử lý theo điều kiện áp dụng.

## 10. Ví dụ quy tắc phân loại có thể kiểm tra trong code

Mô hình dưới đây minh họa việc **gắn nhãn theo schema và mục đích**, không tự quyết định mọi nghĩa vụ pháp lý. Việc áp dụng cần sự đồng thuận của các nhóm kỹ thuật, bảo mật và phụ trách privacy.

```ts
type ProtectionLevel = "STANDARD" | "ELEVATED" | "RESTRICTED";

type DataField = {
  name: string;
  relatesToChild: boolean;
  legalSensitive: boolean;
  highlyIdentifying: boolean;
  highImpactContext: boolean;
  linkedBehaviorHistory: boolean;
};

function classifyField(field: DataField): ProtectionLevel {
  // Chính sách minh họa: luật/chủ thể trẻ/ảnh hưởng nghiêm trọng
  // có thể làm tăng yêu cầu bảo vệ; luôn cần review ngữ cảnh.
  if (
    field.legalSensitive ||
    field.highImpactContext ||
    (field.relatesToChild && field.highlyIdentifying)
  ) return "RESTRICTED";

  if (
    field.relatesToChild ||
    field.highlyIdentifying ||
    field.linkedBehaviorHistory
  ) return "ELEVATED";

  return "STANDARD";
}

const fields: DataField[] = [
  {
    name: "student_medical_note",
    relatesToChild: true,
    legalSensitive: true,
    highlyIdentifying: true,
    highImpactContext: true,
    linkedBehaviorHistory: false
  },
  {
    name: "course_completion_rate_by_class",
    relatesToChild: false,
    legalSensitive: false,
    highlyIdentifying: false,
    highImpactContext: false,
    linkedBehaviorHistory: false
  }
];

for (const field of fields) {
  const level = classifyField(field);
  console.info({ field: field.name, level }); // Không log giá trị dữ liệu
}
```

**Lưu ý:** Những cờ đánh giá là kết quả của quá trình rà soát, không nên tin dữ liệu do client tự khai báo. Mã ví dụ không phải bộ phân loại chuẩn, không bảo đảm rằng mọi dữ liệu có trẻ em đều phải tự động xếp cùng một cấp nội bộ và không thay thế tư vấn pháp lý. Kết quả `STANDARD` không có nghĩa dữ liệu được tự do chia sẻ hoặc không cần bảo vệ.

### 10.1. Enforcement phải nằm ở nơi truy cập dữ liệu

Chỉ đặt nhãn `RESTRICTED` trong catalog là chưa đủ. API và kho dữ liệu cần kiểm tra quyền thực sự:

```text
function readSensitiveField(actor, resource, purpose):
    requireAuthenticated(actor)
    requireAuthorizedRole(actor, resource)
    requireApprovedPurpose(actor, purpose)
    requirePolicyAllowsAccess(resource.protectionLevel, actor, purpose)
    auditAccessWithoutSensitiveContent(actor, resource.id, purpose)
    return fetchOnlyNecessaryFields(resource)
```

Cơ chế phân quyền phải được kiểm thử ở mức truy cập từng bản ghi, từng trường, chức năng export và truy vấn hàng loạt. Quyền của người đại diện hoặc giáo viên cần được kiểm chứng theo quan hệ và phạm vi thực tế, không suy đoán chỉ dựa vào một loại tài khoản.

## 11. Minh bạch và quyền của chủ thể dữ liệu

Với dữ liệu nhạy cảm hoặc dữ liệu trẻ em, thông báo nên diễn đạt rõ ràng hơn về loại dữ liệu, mục đích, lý do cần thiết, người có quyền xem, bên được chia sẻ và thời hạn lưu. Khi đối tượng sử dụng là trẻ, có thể cần nội dung và cách trình bày phù hợp độ tuổi; trường hợp có người đại diện, phải làm rõ vai trò của mỗi bên theo quy định.

### 11.1. Những quyền cần được hỗ trợ trong thiết kế

Tùy pháp luật áp dụng, chủ thể dữ liệu hoặc người được đại diện hợp lệ có thể có các quyền như:

- Được cung cấp thông tin về hoạt động xử lý.
- Truy cập hoặc nhận bản sao dữ liệu thuộc phạm vi được yêu cầu.
- Yêu cầu sửa thông tin không chính xác.
- Yêu cầu xóa, hạn chế hoặc phản đối một số hoạt động xử lý khi đủ điều kiện.
- Thay đổi/rút lại sự đồng ý đối với hoạt động dựa trên sự đồng ý.
- Khiếu nại hoặc tìm hiểu về các quyết định xử lý có ảnh hưởng tới quyền lợi.

**Không mặc định người lớn có thể yêu cầu truy cập mọi nội dung riêng tư của trẻ.** Quyền của người đại diện, quyền lợi tốt nhất của trẻ, tính bảo mật của một số dịch vụ và mức độ tự quyết của trẻ có thể tạo ra yêu cầu đánh giá theo luật và hoàn cảnh cụ thể. Hệ thống cần xác minh đúng vai trò và phạm vi trước khi hiển thị hoặc xuất hồ sơ.

### 11.2. Khả năng tìm và xử lý dữ liệu khi có yêu cầu

Nếu hệ thống không có bản đồ dữ liệu, một yêu cầu xóa có thể bỏ sót log, export, cache, bản sao hoặc dữ liệu do đối tác xử lý. Cần có **data lineage**: biết dữ liệu từ đâu, đã chuyển cho ai và phiên bản nào còn tồn tại. Thực hiện quyền không nên dẫn đến việc tạo thêm bản xuất chứa thông tin nhạy cảm gửi qua kênh không bảo mật.

## 12. Khi nào cần đánh giá tác động quyền riêng tư?

Đánh giá tác động quyền riêng tư (Privacy Impact Assessment, hoặc quy trình tương ứng theo pháp luật áp dụng) giúp xác định rủi ro trước khi đưa dữ liệu nhạy cảm, dữ liệu trẻ em hoặc hoạt động xử lý có hậu quả lớn vào sản phẩm.

Những dấu hiệu cần xem xét đánh giá chuyên sâu:

- Dịch vụ chủ yếu hướng đến trẻ em hoặc thu thập hồ sơ chi tiết về trẻ.
- Thu thập dữ liệu sức khỏe, sinh trắc, giấy tờ định danh hay thông tin riêng tư có mức tác động cao.
- Theo dõi vị trí/hành vi liên tục, kết hợp dữ liệu từ nhiều nguồn hoặc thiết bị.
- Sử dụng suy luận để xếp loại hoặc ra quyết định có tác động đáng kể đến con người.
- Chia sẻ dữ liệu chi tiết cho nhiều nhà cung cấp, chuyển dữ liệu giữa các phạm vi xử lý hoặc mở quyền truy xuất hàng loạt.
- Lưu dữ liệu trong thời gian dài hoặc khó hỗ trợ xóa, sửa và hạn chế xử lý.
- Bổ sung nguồn dữ liệu có thể tái định danh người từ tập dữ liệu trước đây được xem là ít rủi ro.

### 12.1. Câu hỏi gợi ý cho DPIA/PIA

| Câu hỏi | Bằng chứng cần thu thập |
| --- | --- |
| Ai là chủ thể, có trẻ em hoặc nhóm dễ bị tổn thương không? | Mô tả đối tượng, địa bàn, nhóm tuổi có liên quan và mục đích. |
| Có dữ liệu đặc biệt theo luật hoặc dữ liệu có tác động cao không? | Danh mục phân loại đã được rà soát, nguồn và trường dữ liệu. |
| Tại sao từng trường là cần thiết? | Giải thích tính cần thiết, phương án ít xâm lấn đã xem xét. |
| Có thể suy ra điều nhạy cảm qua liên kết không? | Sơ đồ liên kết, phân tích tái định danh và dữ liệu phụ trợ. |
| Ai có thể đọc/sử dụng/chia sẻ và với mục đích nào? | Ma trận quyền, hợp đồng nhà cung cấp, điểm kiểm soát API. |
| Dữ liệu được lưu bao lâu, có bao nhiêu bản sao? | Retention, log, export, backup, hệ thống bên thứ ba. |
| Hậu quả nếu dữ liệu bị lộ hoặc sử dụng sai? | Kịch bản tác động và khả năng gây hại cho từng nhóm. |
| Biện pháp giảm thiểu và rủi ro còn lại là gì? | Kiểm thử bảo mật, review privacy, quyết định chấp thuận và kế hoạch theo dõi. |

Khi rủi ro chưa được giảm xuống mức phù hợp, nhóm triển khai phải xem xét **đổi thiết kế, thu thập ít hơn, hạn chế sử dụng hoặc dừng mục đích xử lý** theo quy trình và nghĩa vụ áp dụng. Không dùng việc người dùng đã bấm đồng ý để bỏ qua đánh giá tác động.

## 13. Các lỗi thường gặp trong xác định dữ liệu cần bảo vệ cao hơn

| Sai lầm | Vì sao nguy hiểm? | Cách khắc phục |
| --- | --- | --- |
| Chỉ dựa vào tên cột như `email` hay `health` | Bỏ sót dữ liệu nhạy cảm trong ghi chú tự do, ảnh, tệp hoặc sự kiện SDK. | Đọc ngữ nghĩa dữ liệu và kiểm kê luồng xử lý thực tế. |
| Chỉ dùng danh sách nhạy cảm theo luật để quyết định bảo vệ | Có dữ liệu chưa được liệt kê nhưng vẫn có thể gây hại lớn trong ngữ cảnh. | Kết hợp đánh giá pháp lý và đánh giá tác động theo bối cảnh. |
| Cho rằng mã ID giả hoặc hash làm dữ liệu ẩn danh | Có thể tra lại hoặc liên kết bằng dữ liệu phụ trợ. | Đánh giá rủi ro tái định danh, giữ khóa/bảng ánh xạ riêng và giới hạn quyền. |
| Dữ liệu do mô hình suy luận không được xem là dữ liệu cá nhân | Dự đoán vẫn có thể gắn với người và gây hậu quả. | Phân loại thuộc tính suy luận, xem xét độ chính xác và mục đích sử dụng. |
| Cứ có người đại diện đồng ý là được chia sẻ mọi dữ liệu trẻ | Đồng ý có phạm vi, điều kiện và yêu cầu pháp lý riêng. | Xác định căn cứ/mục đích từng hoạt động; tôn trọng quyền của trẻ và người đại diện. |
| Thu thêm ngày sinh/giấy tờ chỉ để kiểm tra tuổi một cách rộng rãi | Tạo mới kho dữ liệu định danh không cần thiết. | Thiết kế age assurance tương xứng với rủi ro và giảm lưu dữ liệu. |
| Chỉ mã hóa database, bỏ qua log và backup | Dữ liệu nhạy cảm có thể lộ qua hệ thống giám sát/bản xuất. | Theo dõi mọi bản sao, phân quyền, kiểm tra dữ liệu trong telemetry. |
| Áp một mức bảo vệ cho cả hệ thống mà không có phân tách chức năng | Người không cần thiết có thể đọc trường nhạy cảm qua API hoặc dashboard. | Kiểm soát quyền ở mức dịch vụ, bản ghi, trường và mục đích. |
| Giữ dữ liệu học sinh/định danh vô thời hạn “để cải thiện sản phẩm” | Tích lũy rủi ro và kéo dài tác động khi xảy ra sự cố. | Retention theo mục đích, xóa bản sao và đánh giá lại trước mục đích mới. |
| Chỉ phân loại một lần khi tạo database | Dữ liệu, mục đích, SDK, bên nhận và khả năng liên kết thay đổi liên tục. | Gắn quy trình review vào thiết kế tính năng, thay schema, release và tích hợp. |

## 14. Kiểm thử và kiểm soát chất lượng phân loại

Đánh giá trên giấy phải được đối chiếu với hệ thống:

1. **Chọn mẫu dữ liệu giả:** Tạo hồ sơ học sinh, hồ sơ sức khỏe, dữ liệu định danh và dữ liệu thông thường hoàn toàn giả để thử nghiệm. Không đưa dữ liệu thật vào môi trường test chỉ để kiểm tra.
2. **So sánh với schema và luồng thực tế:** Kiểm tra API, SDK, database, data warehouse, log, cache, queue, export, backup và bên nhận.
3. **Thử truy cập không được phép:** Tài khoản nhân viên hỗ trợ, giáo viên khác lớp, dịch vụ analytics hoặc người dùng khác không được thấy trường nhạy cảm.
4. **Thử liên kết dữ liệu:** Xem mã giả danh, điểm thời gian, lớp/trường và khu vực có thể tái định danh học sinh trong các báo cáo nhỏ không.
5. **Thử giới hạn chia sẻ:** Kiểm tra request đến SDK/đối tác, payload và việc dữ liệu trẻ em có bị chuyển cho nhà cung cấp không đúng mục đích không.
6. **Thử retention/xóa:** Khi hết mục đích hoặc có yêu cầu hợp lệ, tìm và xử lý bản ghi ở hệ thống chính, cache, bản xuất và nơi nhận theo quy trình.
7. **Đánh giá lại khi thay đổi:** Thêm trường, model ML, gói analytics, API công khai hoặc quyền người dùng đều có thể làm mức rủi ro tăng.

### 14.1. Kiểm thử phân quyền theo ngữ cảnh

| Tình huống | Kết quả cần có |
| --- | --- |
| Giáo viên A truy cập hồ sơ học sinh lớp B | Bị từ chối nếu không có quyền được xác minh cho lớp B. |
| Nhân viên hỗ trợ xem lỗi đăng nhập của trẻ | Chỉ thấy mã sự kiện và thông tin kỹ thuật cần thiết; không thấy mật khẩu hay điểm học tập. |
| Nhà phân tích xem tỷ lệ hoàn thành của nhóm rất nhỏ | Cần đánh giá nguy cơ suy luận cá nhân; áp dụng ngưỡng/tổng hợp phù hợp. |
| SDK crash tự gửi ảnh màn hình có thông tin học sinh | Bị chặn hoặc làm sạch trước khi gửi; sự cố có quy trình khắc phục. |
| Giáo viên tải danh sách lớp với trường thông tin y tế | Chỉ xuất trường đã được cho phép; hành động được kiểm soát và kiểm toán. |
| Người đại diện yêu cầu xem hồ sơ trẻ | Xác minh quyền đại diện và phạm vi dữ liệu được tiếp cận theo ngữ cảnh/pháp luật. |
| Người dùng yêu cầu xóa dữ liệu đủ điều kiện | Thực thi hoặc điều phối đúng phạm vi, xử lý bản sao và nghĩa vụ lưu giữ tương ứng. |

## 15. Bài tập tình huống

Một nền tảng học tiếng Anh cho học sinh thu họ tên, ngày sinh, tên trường, lớp, địa chỉ email người đại diện, điểm từng bài và ghi chú của giáo viên. Ứng dụng còn ghi vị trí GPS chính xác theo từng phút và gửi tất cả event cho một SDK quảng cáo “để phân tích hiệu quả học tập”. Ghi chú giáo viên đôi khi chứa thông tin sức khỏe hoặc hoàn cảnh gia đình. Hệ thống giữ mọi dữ liệu vô thời hạn; bảng dashboard cho nhân viên chăm sóc khách hàng có thể xem toàn bộ hồ sơ.

**Yêu cầu:**

1. Chỉ ra ít nhất sáu nhóm dữ liệu hoặc hoạt động cần đánh giá bảo vệ tăng cường.
2. Vì sao không thể chỉ gắn nhãn “đây là dữ liệu học tập thông thường”?
3. Đề xuất cách giảm thu thập, điều chỉnh phân quyền, xử lý SDK và thời hạn lưu.
4. Xây dựng ba kiểm thử để xác nhận cơ chế phân loại thực sự có hiệu lực.

**Hướng giải tham khảo:**

1. Hồ sơ học sinh/trẻ em, ngày sinh, trường/lớp và định danh, email người đại diện, kết quả từng bài, nhận xét tự do có thể chứa sức khỏe/hoàn cảnh gia đình, GPS chính xác liên tục, event có khả năng liên kết qua SDK và hồ sơ suy luận hiệu quả học tập đều cần xem xét.
2. Kết hợp các trường có thể tái định danh và tạo hồ sơ hành vi rất chi tiết về trẻ; sức khỏe hoặc hoàn cảnh gia đình trong ghi chú làm tăng rủi ro. Phân loại dựa trên **chủ thể, nội dung và mục đích thực tế**, không dựa trên tên sản phẩm.
3. Bỏ thu GPS nếu không phục vụ chức năng thiết yếu; dùng chỉ số học tập tổng hợp hoặc giảm chi tiết; không gửi event định danh trẻ đến SDK quảng cáo ngoài phạm vi có cơ sở cho phép; cấp giáo viên quyền theo lớp và nhân viên hỗ trợ quyền tối thiểu; mã hóa và kiểm soát log; xác định retention, backup, cơ chế xóa và quy trình xử lý yêu cầu của chủ thể. Rà soát điều kiện xử lý dữ liệu trẻ em và đánh giá tác động trước thay đổi.
4. Tài khoản hỗ trợ không xem được ghi chú y tế; network inspection không thấy GPS và ID học sinh gửi tới SDK quảng cáo khi không có cơ sở phù hợp; yêu cầu xóa đủ điều kiện được thực thi theo quy trình ở hệ chính, bản sao và bên nhận.

## 16. Checklist triển khai

- [ ] Đã xác định chủ thể dữ liệu, trong đó có trẻ em hoặc người dễ bị tổn thương.
- [ ] Đã rà soát các nhóm dữ liệu đặc biệt theo pháp luật/chính sách áp dụng, không áp dụng một định nghĩa chung cho mọi thị trường.
- [ ] Đã kiểm kê dữ liệu trực tiếp, gián tiếp, dữ liệu suy luận, dữ liệu người thứ ba và các bản sao.
- [ ] Đã đánh giá khả năng tái định danh khi kết hợp ID, thời gian, vị trí, trường/lớp, thiết bị và nguồn dữ liệu khác.
- [ ] Đã xem xét mức độ nghiêm trọng, quy mô, thời hạn lưu, phạm vi chia sẻ và hậu quả khi dữ liệu bị lộ hoặc dùng sai.
- [ ] Đã giảm thu thập và chọn phương án ít xâm lấn hơn khi đáp ứng được mục đích.
- [ ] Đã thiết kế thông báo rõ ràng, cơ sở xử lý và quyền của trẻ/người đại diện phù hợp ngữ cảnh.
- [ ] Đã gắn mức bảo vệ và người chịu trách nhiệm; có quy trình review khi thêm trường/mục đích/bên nhận.
- [ ] Đã bảo vệ dữ liệu ở API, database, cache, log, backup và export; hạn chế truy cập hàng loạt.
- [ ] Đã thiết lập mã hóa, quản lý khóa, masking hoặc giả danh theo mô hình rủi ro phù hợp.
- [ ] Đã kiểm soát đối tác/SDK, chia sẻ tối thiểu và yêu cầu xử lý dữ liệu bên thứ ba.
- [ ] Đã xác định retention, quy trình xóa và hỗ trợ các quyền chủ thể theo điều kiện áp dụng.
- [ ] Đã kiểm tra nguy cơ từ phân tích, hồ sơ hành vi và suy luận tự động, nhất là với dữ liệu trẻ em.
- [ ] Đã thực hiện PIA/DPIA hoặc đánh giá tương ứng khi cần, ghi nhận rủi ro còn lại và kế hoạch giảm thiểu.
- [ ] Đã kiểm thử quyền thực tế, dữ liệu gửi qua mạng, log, xử lý dữ liệu giả và việc xóa bản sao.

## 17. Ghi nhớ

**Dữ liệu cần bảo vệ cao hơn được xác định từ cả bản chất, chủ thể và ngữ cảnh xử lý.** Những nhóm như thông tin sức khỏe, sinh trắc học, giấy tờ định danh, dữ liệu tài chính, hồ sơ trẻ em và các suy luận riêng tư cần được xem xét kỹ; nhưng một mã ngẫu nhiên hoặc chuỗi GPS cũng có thể mang rủi ro lớn nếu liên kết được với người thật. Phân loại đúng phải dẫn đến hành động: thu thập ít hơn, giải thích minh bạch, giới hạn người dùng và bên nhận, bảo vệ bằng kỹ thuật phù hợp, xác định thời hạn lưu, hỗ trợ quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư. **Privacy by Design bắt đầu trước khi thu thập và tiếp tục đến khi dữ liệu được xóa hoặc xử lý kết thúc.**
