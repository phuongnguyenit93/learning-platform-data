# Thu thập trực tiếp từ chủ thể

> **Chương:** Thu thập dữ liệu  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Thiết kế và vận hành việc thu thập dữ liệu cá nhân trực tiếp từ người liên quan một cách có mục đích, minh bạch, tối thiểu, an toàn và có thể giải trình; phân biệt dữ liệu do người dùng chủ động cung cấp với dữ liệu được ghi nhận qua tương tác, cũng như phân biệt **nguồn thu trực tiếp** với **căn cứ pháp lý để xử lý**.

Một ứng dụng học tập muốn mở tài khoản mới. Biểu mẫu yêu cầu tên, email, mật khẩu, ngày sinh đầy đủ, địa chỉ nhà, số điện thoại, nơi làm việc và danh sách liên hệ trên thiết bị. Đội sản phẩm lý giải rằng “người dùng tự điền nên không có vấn đề quyền riêng tư”. Một người học phản đối: để truy cập bài học, tại sao cần địa chỉ nhà và danh bạ? Một người khác muốn biết số điện thoại sẽ dùng để bảo mật tài khoản hay tiếp thị. Nhân viên hỗ trợ không trả lời được vì tất cả trường cùng được lưu trong một bảng không có nhãn mục đích.

Rủi ro bắt đầu ngay tại **thời điểm thu thập**. Khi hệ thống xin quá nhiều trường, đặt trường tùy chọn thành bắt buộc, bỏ qua giải thích hoặc gửi dữ liệu sang công cụ thứ ba trước khi người dùng có thể đưa ra lựa chọn cần thiết, việc bảo vệ ở những bước lưu trữ và xóa về sau sẽ khó hơn nhiều.

Thu thập trực tiếp từ chủ thể dữ liệu không đơn thuần là đặt một biểu mẫu trên màn hình. Đó là một **hoạt động xử lý dữ liệu cá nhân** cần được thiết kế theo nguyên tắc quyền riêng tư trong toàn bộ vòng đời: mục đích, giới hạn dữ liệu, thông tin đúng lúc, cơ sở/điều kiện xử lý phù hợp, quyền lựa chọn, bảo vệ kênh thu, chất lượng dữ liệu, quản lý bên nhận, thời hạn lưu, sửa/xóa và đánh giá tác động.

> **Lưu ý pháp lý:** Quyền, nghĩa vụ thông báo, điều kiện sự đồng ý, yêu cầu xử lý dữ liệu nhạy cảm, trẻ em, hồ sơ tuyển dụng và thời hạn lưu khác nhau theo luật hiện hành, lĩnh vực, quan hệ với người liên quan và quốc gia. GDPR có thể được dùng làm ví dụ khái niệm về minh bạch khi thu dữ liệu trực tiếp, nhưng **không mặc định GDPR áp dụng cho mọi tổ chức tại Việt Nam**, cũng không mặc định mọi hoạt động thu thập trực tiếp đều cần một nút “Tôi đồng ý”. Bài học là hướng dẫn thiết kế và vận hành, không thay thế đánh giá pháp lý cho hoạt động thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **thu thập trực tiếp từ chủ thể dữ liệu** và phân biệt với dữ liệu nhận từ tổ chức/cá nhân khác, dữ liệu quan sát từ hành vi, dữ liệu suy luận.
2. Phân tích mục đích và tính cần thiết của từng trường dữ liệu trước khi đưa vào biểu mẫu, API hoặc kênh hỗ trợ.
3. Phân loại **bắt buộc**, **tùy chọn**, **phát sinh theo ngữ cảnh** và **không nên thu** trên cơ sở mục đích và điều kiện xử lý cụ thể.
4. Thiết kế thông báo tại thời điểm thu với ngôn ngữ rõ ràng, thông tin cần thiết và đường dẫn giải thích chi tiết.
5. Phân biệt việc chủ thể **tự nhập dữ liệu** với việc có **sự đồng ý hợp lệ**, hợp đồng, nghĩa vụ pháp lý hoặc cơ sở xử lý khác theo luật áp dụng.
6. Kiểm soát dữ liệu nhạy cảm, dữ liệu trẻ em, thông tin người thứ ba và dữ liệu người dùng vô tình gửi quá mức.
7. Tích hợp Privacy by Design vào giao diện, xác thực, API, sự kiện, log, đối tác và vòng đời lưu/xóa.
8. Xây danh mục trường, mô tả luồng và bằng chứng về mục đích, thông báo, lựa chọn, kiểm chứng và thay đổi.
9. Nhận diện các dấu hiệu dark pattern, thông báo không đúng lúc, bật theo dõi trước điều kiện áp dụng và trường bắt buộc giả.
10. Áp dụng bảng kiểm, ví dụ mã và tình huống để thử nghiệm quy trình thu trực tiếp trên sản phẩm thực tế.

## 2. Thu thập trực tiếp từ chủ thể là gì?

### 2.1. Định nghĩa vận hành

**Thu thập trực tiếp từ chủ thể dữ liệu** là khi tổ chức lấy hoặc nhận dữ liệu cá nhân từ chính người mà dữ liệu liên quan đến, qua tương tác, kênh hoặc thiết bị được sử dụng trong một hoạt động đã xác định. Tùy khung pháp luật và tình huống, điều này có thể bao gồm người dùng chủ động khai báo thông tin, cung cấp tài liệu, gửi phản hồi, cũng như một số dữ liệu phát sinh từ tương tác của người đó với dịch vụ.

Ví dụ phổ biến:

- Người đăng ký nhập email và tên hiển thị trên biểu mẫu.
- Người mua cung cấp địa chỉ giao hàng trong bước đặt đơn.
- Ứng viên gửi CV để tham gia tuyển dụng.
- Khách hàng nói với tổng đài viên thông tin cần giải quyết vấn đề.
- Người học tải lên bài làm hoặc lựa chọn cấu hình tài khoản.
- Người dùng gửi tin nhắn cho bộ phận hỗ trợ trong ứng dụng.
- Thiết bị ghi lại sự kiện người dùng tương tác với tính năng, nếu bản chất và nguồn của hoạt động được phân loại đúng.

**Quan trọng:** “Thu thập trực tiếp” mô tả **nguồn và cách có dữ liệu**, không phải kết luận rằng hoạt động đó **hợp pháp, tự nguyện, có sự đồng ý hoặc được phép dùng cho mọi mục đích**.

### 2.2. Bốn khái niệm dễ nhầm

| Khái niệm | Trọng tâm | Ví dụ | Điều không tự suy ra |
| --- | --- | --- | --- |
| **Thu trực tiếp từ chủ thể** | Dữ liệu đi vào tổ chức từ người liên quan hoặc tương tác với họ | Người dùng gửi thông tin hồ sơ qua ứng dụng | Không tự có consent hay cơ sở xử lý phù hợp |
| **Dữ liệu chủ thể chủ động cung cấp** | Người dùng chủ động nhập, tải lên hoặc gửi | Email, nội dung tin nhắn, ảnh hồ sơ tự tải | Không mặc nhiên tất cả trường đều cần thiết |
| **Dữ liệu quan sát** | Hệ thống ghi nhận hoạt động, trạng thái, hành vi | Lượt mở bài, thời gian tương tác, sự kiện ứng dụng | Người dùng có thể không nhận biết mọi trường được ghi |
| **Dữ liệu suy luận/dẫn xuất** | Tổ chức tạo ra từ phân tích hoặc mô hình | Điểm dự đoán nhu cầu, phân nhóm hành vi | Không phải dữ liệu người dùng đã trực tiếp khai |

Một dịch vụ có thể **nhận trực tiếp email** rồi **tự suy luận sở thích**. Hai hoạt động phải được phân loại riêng: nguồn và mục đích của email khác cơ chế tạo điểm suy luận. Dữ liệu quan sát qua thiết bị có những sắc thái về nguồn thu và quyền tương ứng tùy luật; không nên chỉ vì tên trường là “event” mà khẳng định nó hoàn toàn tự nguyện hoặc nằm ngoài phạm vi bảo vệ dữ liệu cá nhân.

### 2.3. Đơn vị thu trực tiếp không nhất thiết là ứng dụng do tổ chức tự sở hữu

Một tổ chức có thể thuê nhà cung cấp biểu mẫu hoặc tổng đài nhận dữ liệu **thay mặt mình**. Dù dữ liệu được nhập qua giao diện của nhà cung cấp, cần xác định **vai trò và trách nhiệm thực tế** của tổ chức và bên xử lý. Ngược lại, một SDK bên thứ ba trên website có thể tự thu dữ liệu gửi **trực tiếp đến bên thứ ba** theo mục đích riêng; không thể gọi toàn bộ hoạt động đó là “dữ liệu trực tiếp chỉ nằm trong hệ thống của chúng tôi”.

### 2.4. Thời điểm bắt đầu thu không chỉ khi bấm “Gửi”

Dữ liệu có thể được thu:

- Khi mở trang hoặc khởi tạo SDK.
- Khi nhập vào trường có cơ chế lưu nháp/autosave.
- Khi người dùng tải tệp lên nhưng chưa hoàn tất biểu mẫu.
- Khi ứng dụng gửi sự kiện về độ dài nhập, phím bấm hoặc trạng thái.
- Khi người dùng nhấn nút gửi cuối cùng.
- Khi chatbot tự lưu bản hội thoại theo phiên.

Nếu thông báo chỉ xuất hiện **sau khi bấm Gửi**, nhưng dữ liệu đã được truyền trước đó, trải nghiệm có thể không đáp ứng yêu cầu thông tin hoặc điều kiện xử lý áp dụng tại thời điểm thu. Đội kỹ thuật cần **kiểm tra network request**, không chỉ đọc tài liệu giao diện.

## 3. Thu trực tiếp khác thu gián tiếp như thế nào?

### 3.1. Thu trực tiếp

Ví dụ, người dùng tạo tài khoản và khai tên, email. Tổ chức nhìn thấy nguồn cung cấp, thời điểm và giao diện thu. Điều đó có thể giúp:

- Thông tin mục đích ngay tại điểm thu.
- Đặt trường bắt buộc/tùy chọn theo nhu cầu.
- Hỏi lại hoặc cho sửa thông tin.
- Ghi lựa chọn phù hợp và quản lý bản sao.
- Xây bằng chứng thông tin đã cung cấp cho người dùng.

### 3.2. Thu gián tiếp

Ví dụ, doanh nghiệp nhận danh sách khách hàng từ đối tác hoặc nguồn công khai, mua dữ liệu tiếp thị, nhận thông tin từ người đại diện, hoặc đồng bộ một tập dữ liệu từ hệ thống của bên khác.

Trong trường hợp này, tổ chức có thể cần xem:

- Nguồn gốc và quyền cung cấp của bên chuyển.
- Mục đích và cơ sở/điều kiện xử lý của mỗi bên.
- Nghĩa vụ thông báo khác nhau theo pháp luật.
- Độ chính xác, thời điểm thu ban đầu và hạn lưu.
- Quyền của người liên quan, đặc biệt khi chưa từng tương tác với tổ chức nhận.

### 3.3. Ví dụ tham khảo về nghĩa vụ thông tin

Trong khung GDPR, **Điều 13** đề cập thông tin cần cung cấp khi dữ liệu cá nhân **được thu từ chính người liên quan**, còn **Điều 14** đề cập các tình huống thông tin **không được thu từ người liên quan**, với yêu cầu và ngoại lệ tương ứng. Đây là ví dụ giúp thấy **nguồn thu có thể ảnh hưởng nghĩa vụ minh bạch**, không phải một công thức pháp lý áp dụng nguyên dạng tại mọi nơi.

### 3.4. Thông tin của người khác nhập qua biểu mẫu không phải dữ liệu “từ chính họ”

Người mua nhập địa chỉ và số điện thoại **người nhận quà**. Với dữ liệu của người mua, nguồn có thể là trực tiếp. Nhưng với **người nhận quà**, thông tin có thể được thu qua người khác. Cần phân tích chủ thể, nguồn, mục đích, vai trò và nghĩa vụ riêng; không mặc định người mua được ủy quyền đồng ý thay cho mọi mục đích.

## 4. Trước khi thêm một trường dữ liệu: xác định mục đích

### 4.1. Mỗi trường phải có mục đích có thể diễn đạt

Đội sản phẩm cần trả lời:

1. Chức năng hoặc nghĩa vụ cụ thể nào cần trường này?
2. Nếu không thu, điều gì không thể thực hiện hoặc chất lượng dịch vụ giảm thế nào?
3. Có thể dùng thông tin ít chi tiết hơn không?
4. Có thể xin trường này **đúng lúc cần** thay vì ngay khi đăng ký không?
5. Có hoạt động phụ như phân tích, tiếp thị, cá nhân hóa hoặc chia sẻ không?
6. Trường sẽ được dùng ở hệ thống và bên nhận nào?
7. Cơ sở và điều kiện xử lý tương ứng là gì theo luật áp dụng?
8. Khi nào trường không còn cần thiết và phải được xem xét xóa/hạn chế?

Ví dụ học tập: **email** có thể phục vụ tạo tài khoản và khôi phục truy cập; **địa chỉ giao hàng** chỉ cần khi mua sản phẩm vật lý; **ngày sinh chính xác** không nên mặc định cần nếu dịch vụ chỉ muốn xác minh người dùng thuộc một nhóm tuổi theo cách ít xâm lấn hơn.

### 4.2. Phân biệt mục đích chính và mục đích phụ

| Trường/hoạt động | Mục đích chính có thể có | Mục đích phụ cần xem riêng |
| --- | --- | --- |
| Email đăng ký | Gửi xác thực, quản lý tài khoản | Email quảng cáo, chia sẻ cho mạng quảng cáo |
| Số điện thoại giao hàng | Phối hợp giao nhận | Nhắn tiếp thị về sản phẩm mới |
| Địa chỉ | Giao hàng tại địa chỉ được chọn | Phân tích giá trị bất động sản hoặc vị trí thói quen |
| Lịch sử học | Hiển thị tiến độ và hoàn thành khóa | Chấm điểm hành vi, chia sẻ cho nhà tuyển dụng |
| Bản ghi hỗ trợ | Giải quyết lỗi, lưu diễn biến phù hợp | Huấn luyện mô hình bên ngoài hoặc tạo hồ sơ tiếp thị |

Tổ chức không nên dùng mục đích chính để “kéo theo” quyền sử dụng vô hạn cho mục đích phụ. **Được cung cấp email để xác nhận giao dịch không tự đồng nghĩa người dùng đồng ý nhận quảng cáo**.

### 4.3. Thực hành mục đích bằng bản đồ dữ liệu

Một mục đích cần có:

- Tên ngắn và mô tả dễ hiểu.
- Hoạt động xử lý cụ thể.
- Dữ liệu cần thiết và nguồn.
- Nhóm cá nhân liên quan.
- Cơ sở/điều kiện xử lý được xác định theo luật.
- Bên nhận và quy tắc chia sẻ.
- Thời hạn lưu hoặc tiêu chí xác định.
- Quyền và lựa chọn có liên quan.
- Chủ sở hữu nghiệp vụ, kỹ thuật và đầu mối hỗ trợ.

**Không dùng nhãn “cải thiện trải nghiệm” làm mục đích bao trùm mọi dữ liệu**, khi người dùng không thể hiểu dữ liệu nào được thu và sử dụng cụ thể thế nào.

## 5. Tối thiểu hóa dữ liệu ngay tại điểm thu

### 5.1. Tối thiểu hóa không chỉ là “ít trường nhất”

Nguyên tắc là **chỉ thu dữ liệu phù hợp, liên quan và cần thiết cho mục đích đã xác định**, ở mức chi tiết, thời điểm, tần suất và thời hạn hợp lý.

Có bốn chiều đáng hỏi:

1. **Số trường:** Có thật cần địa chỉ đầy đủ, số điện thoại, ngày sinh, thông tin công ty cùng lúc không?
2. **Độ chi tiết:** Chỉ cần tỉnh/thành hay phải có tọa độ chính xác từng giây?
3. **Thời điểm/tần suất:** Có cần thu từ khi tạo tài khoản hay chỉ khi thực hiện giao hàng? Có cần thu liên tục?
4. **Phạm vi người xem và lưu:** Sau khi thu, cần giữ chi tiết bao lâu và ai cần truy cập?

Một biểu mẫu có ít trường nhưng thu vị trí chính xác liên tục vẫn có thể gây rủi ro lớn hơn biểu mẫu nhiều trường có mục đích rõ và thời hạn ngắn.

### 5.2. Phân loại trường: bắt buộc, tùy chọn, theo ngữ cảnh, không thu

| Loại | Đặc điểm | Ví dụ giả định | Thiết kế cần có |
| --- | --- | --- | --- |
| **Bắt buộc** | Cần cho chức năng hoặc điều kiện hợp lệ cụ thể tại thời điểm đó | Email để tạo tài khoản sử dụng đăng nhập bằng email | Nhãn rõ, lý do, validation tương xứng |
| **Tùy chọn** | Không cung cấp vẫn dùng được chức năng chính | Tên xưng hô ưa thích | Không mặc định điền, giải thích lợi ích, dễ bỏ qua |
| **Theo ngữ cảnh** | Chỉ cần khi kích hoạt một tính năng hoặc giao dịch khác | Địa chỉ giao khi mua hàng vật lý | Hỏi đúng lúc, không bắt khi đăng ký chung |
| **Không nên thu** | Không có mục đích/căn cứ đủ rõ hoặc có phương án ít xâm lấn hơn | Danh bạ điện thoại cho ứng dụng đọc bài học | Loại khỏi giao diện, API, sự kiện, log và SDK |

Phân loại là **theo mục đích và bối cảnh**, không phải quy tắc cố định cho mọi tổ chức. Một trường có thể bắt buộc ở nghiệp vụ này và không cần ở nghiệp vụ khác.

### 5.3. Bắt buộc giả và hệ quả của thiết kế ép cung cấp

Các dấu hiệu:

- Số điện thoại được đánh dấu bắt buộc khi toàn bộ tương tác có thể thực hiện qua email, nhưng chưa có lý do rõ.
- Người dùng không thể đăng ký nếu không chấp nhận tiếp thị không cần thiết cho dịch vụ chính.
- Biểu mẫu yêu cầu ngày sinh chính xác để chỉ xác định người dùng trên hay dưới một ngưỡng tuổi, dù có phương án ít dữ liệu hơn.
- Trường “tùy chọn” vẫn bị API trả lỗi nếu để trống.
- Người dùng phải tải lên giấy tờ định danh chỉ để hỏi một câu hỏi hỗ trợ thông thường.

Không tự kết luận mọi ví dụ như vậy đều bất hợp pháp: cần xem mục đích, điều kiện và nghĩa vụ thực tế. Nhưng đây là những **tín hiệu buộc đội thiết kế giải thích tính cần thiết**.

### 5.4. Thu theo từng bước (progressive collection)

Thay vì yêu cầu mọi dữ liệu ngay từ đầu:

1. Khi tạo tài khoản: chỉ lấy dữ liệu cần để bắt đầu.
2. Khi bật tính năng gửi chứng nhận: xin tên hiển thị trên chứng nhận nếu cần.
3. Khi đặt hàng vật lý: hỏi địa chỉ giao.
4. Khi yêu cầu hỗ trợ chuyên sâu: hỏi đúng thông tin phục vụ chẩn đoán.
5. Khi cần xử lý dữ liệu đặc thù: trình bày rõ điều kiện và lựa chọn phù hợp trước bước thu.

**Thu đúng lúc** giảm lưu dữ liệu chưa chắc sẽ dùng, tăng khả năng người dùng hiểu mục đích và dễ xác định thời hạn giữ.

## 6. Thu trực tiếp không đồng nghĩa có sự đồng ý

### 6.1. Phân biệt hành vi cung cấp với căn cứ xử lý

Người dùng tự điền email vào biểu mẫu có thể vì:

- Họ muốn đăng ký tài khoản.
- Họ phải khai để nhận hóa đơn hoặc thực hiện giao dịch.
- Họ cần liên hệ hỗ trợ.
- Họ muốn đăng ký nhận bản tin.
- Họ chỉ trả lời một câu hỏi nhưng không muốn lập hồ sơ tiếp thị.

Các tình huống này có thể có **cơ sở và điều kiện xử lý khác nhau theo luật áp dụng**. Không dùng công thức “tự nhập = đã đồng ý với tất cả mục đích”. Cũng không có công thức “mọi biểu mẫu đều bắt buộc phải có checkbox đồng ý”, vì một số hoạt động có thể dựa trên cơ sở hợp lệ khác trong hệ thống luật tương ứng.

### 6.2. Sự đồng ý, khi được dùng, phải gắn với mục đích thật

Khi tổ chức lựa chọn hoặc pháp luật yêu cầu dựa vào sự đồng ý, cần xem các điều kiện của hệ thống luật áp dụng, có thể gồm:

- Người dùng biết họ đồng ý với **điều gì và dữ liệu nào**.
- Mục đích đủ cụ thể, không bị gộp vô lý với các mục đích độc lập.
- Lựa chọn thực sự có ý nghĩa, không bị ép thông qua thiết kế giao diện.
- Hành động đồng ý được ghi nhận phù hợp và không nhầm với việc chỉ đọc chính sách.
- Có cách rút lại hoặc thay đổi lựa chọn khi luật yêu cầu.
- Hệ thống kỹ thuật tôn trọng trạng thái lựa chọn ở thời điểm phải tôn trọng.

Trong khung GDPR, có các yêu cầu cụ thể về sự đồng ý tại Điều 4(11), 6 và 7 cùng hướng dẫn liên quan; ví dụ một ô chọn được đánh dấu sẵn thường không thể được xem như hành động chủ động hợp lệ cho một sự đồng ý cần chủ động. **Không được suy rằng chỉ cần có một checkbox là mọi hoạt động đều đủ điều kiện**.

### 6.3. Không gộp “điều khoản” và “tùy chọn quảng cáo” thành một nút

Một giao diện có:

> “Bằng cách đăng ký, bạn đồng ý với điều khoản, chính sách và mọi hình thức quảng cáo.”

có thể khiến người dùng khó phân biệt **điều kiện dịch vụ chính** với **mục đích tiếp thị độc lập**. Nên mô tả riêng các mục đích, thiết kế lựa chọn thích hợp theo luật và bảo đảm các luồng tương ứng hoạt động đúng trạng thái.

### 6.4. Căn cứ hợp đồng không phải tấm giấy phép thu mọi thứ

Nếu xử lý một trường để thực hiện hợp đồng được phép theo khung luật áp dụng, vẫn cần xem **mức cần thiết thật sự**. Điều khoản ghi “chúng tôi cần danh bạ của bạn để tạo tài khoản” không tự chứng minh danh bạ là cần thiết.

### 6.5. Không chuyển đổi căn cứ tùy tiện khi người dùng rút lại lựa chọn

Nếu một luồng dữ liệu trước đây được thiết kế dựa vào đồng ý mà người dùng rút lại, không được tự thay đổi nhãn nội bộ thành “hợp đồng” hoặc một cơ sở khác **chỉ để tiếp tục mục đích cũ** mà không phân tích đúng điều kiện pháp lý. Đội sản phẩm, vận hành và pháp lý cần xem mục đích/luồng cụ thể.

## 7. Minh bạch đúng thời điểm thu thập

### 7.1. Thông tin phải đến khi người dùng cần để quyết định

Một đường dẫn chính sách dài nằm ở cuối website chưa chắc giúp người dùng hiểu **vì sao trường này đang được hỏi** hoặc **dữ liệu nào đang tự động được ghi**. Thiết kế tốt kết hợp:

- **Thông tin ngắn tại điểm thu:** Trường được dùng làm gì, có bắt buộc hay không, lựa chọn quan trọng.
- **Giải thích theo lớp:** Đường dẫn đến thông báo chi tiết, phạm vi xử lý, bên nhận, retention và quyền.
- **Dấu hiệu tại bước phát sinh:** Khi bật tính năng khác, xin quyền thiết bị hoặc chia sẻ dữ liệu, thông tin xuất hiện đúng ngữ cảnh.
- **Giao diện nhất quán:** Mô tả không mâu thuẫn với API, SDK, server hoặc nhà cung cấp.

### 7.2. Các nhóm thông tin cần xem xét

Tùy luật áp dụng, thông báo khi thu trực tiếp có thể cần nêu những nội dung như:

1. Danh tính và thông tin liên hệ của tổ chức/bên chịu trách nhiệm phù hợp.
2. Mục đích cụ thể và cơ sở/điều kiện xử lý.
3. Nhóm dữ liệu được thu, nếu cần để người dùng hiểu.
4. Bên nhận hoặc nhóm bên nhận, bao gồm nhà cung cấp có liên quan.
5. Thông tin về chuyển dữ liệu hoặc điều kiện xử lý ở nơi khác khi được yêu cầu.
6. Thời hạn lưu hoặc tiêu chí xác định.
7. Quyền và cách sử dụng quyền của chủ thể dữ liệu.
8. Lựa chọn, cơ chế rút lại sự đồng ý hoặc phản đối khi áp dụng.
9. Hệ quả nếu không cung cấp trường bắt buộc theo điều kiện được phép.
10. Hoạt động lập hồ sơ/quyết định tự động và thông tin liên quan theo nghĩa vụ cụ thể.
11. Kênh liên hệ, khiếu nại hoặc cơ chế khắc phục theo luật.

Không có nghĩa **mọi mục phải nằm trong một hộp thoại nhỏ**. Có thể thiết kế nhiều lớp rõ ràng, nhưng không được dùng lớp thứ hai quá khó tìm để che giấu thông tin quan trọng.

### 7.3. Ví dụ thông tin ngắn cho địa chỉ giao hàng

> “Địa chỉ giao hàng được dùng để giao đơn này và liên hệ khi phát sinh vấn đề giao nhận. Trường này bắt buộc nếu bạn chọn giao hàng tận nơi. Thông tin về đơn vị vận chuyển, thời hạn lưu và cách thực hiện quyền được trình bày tại [thông báo quyền riêng tư].”

Đây là mẫu minh họa cần điều chỉnh theo hoạt động thật. Nếu địa chỉ còn được dùng cho phân tích vị trí hoặc tiếp thị, không nên giấu hoạt động phụ trong một câu “giao hàng”.

### 7.4. Ví dụ thông tin ngắn cho trường tùy chọn

> “Tên xưng hô ưa thích (không bắt buộc): Chúng tôi chỉ dùng để hiển thị cách xưng hô trong giao diện và hỗ trợ. Bạn có thể bỏ qua hoặc thay đổi sau.”

Đây là thiết kế giúp người dùng hiểu **lợi ích của việc cung cấp** và khả năng từ chối, không phải lời hứa phù hợp cho mọi hệ thống nếu dữ liệu thực tế còn bị gửi cho bên khác.

### 7.5. Tránh thông báo sai lệch với xử lý thực tế

Nếu biểu mẫu nói “chỉ dùng cho xác minh tài khoản” nhưng SDK gửi email đã băm đến mạng quảng cáo, cần đánh giá cả **sai lệch mục đích** lẫn **thông tin thiếu**. Không sửa bằng cách lặng lẽ thay một câu trong chính sách rồi tiếp tục luồng chưa được xem xét.

## 8. Giao diện thu thập và thiết kế tôn trọng lựa chọn

### 8.1. Thiết kế nhập liệu có trách nhiệm

- Gắn nhãn rõ trường bắt buộc và tùy chọn.
- Giải thích mục đích tại nơi người dùng nhập.
- Đặt giới hạn độ dài và kiểu dữ liệu phù hợp.
- Dùng nút bỏ qua thực sự hoạt động cho trường tùy chọn.
- Không chặn nút tiếp tục bằng một trường không cần.
- Không mặc định yêu cầu quyền thiết bị như vị trí, danh bạ, camera nếu tính năng chưa cần.
- Tạo cách kiểm tra/sửa thông tin trước khi gửi khi phù hợp.
- Không thay đổi ngầm lựa chọn khi giao diện cập nhật.

### 8.2. Mẫu gây thao túng lựa chọn (dark patterns)

Các tín hiệu cần xem lại:

| Thiết kế | Tác động có thể có |
| --- | --- |
| Nút “Đồng ý mọi mục đích” rất nổi, nút từ chối bị giấu sâu | Người dùng khó đưa ra lựa chọn cân bằng |
| Một ô checkbox gộp điều khoản với tiếp thị không cần thiết | Khó xác định sự đồng ý cụ thể khi cần |
| Câu “Nếu không cho dữ liệu này, bạn không quan tâm bảo mật” | Gây áp lực, không giải thích tính cần thiết thật |
| Mọi trường mang dấu * dù một số chỉ nhằm cá nhân hóa | Ép thu dữ liệu ngoài nhu cầu chính |
| Nút bỏ qua xuất hiện nhưng API vẫn yêu cầu trường | Giao diện và backend mâu thuẫn |
| Sau khi từ chối, hệ thống liên tục bật lại prompt gây khó chịu | Có thể làm suy yếu ý nghĩa lựa chọn |

Không phải mọi sự khác biệt về thiết kế đều là vi phạm pháp luật. Tuy nhiên, các mẫu trên có thể làm **mất tính minh bạch hoặc tự nguyện**, nên phải kiểm tra điều kiện pháp lý và trải nghiệm thực tế.

### 8.3. Phân biệt “cần thiết để hoạt động” với “hữu ích cho công ty”

Một trường có thể giúp tăng doanh số, phân khúc khách hàng hoặc giảm chi phí vận hành. Nhưng lợi ích đó **không tự chứng minh trường bắt buộc đối với người dùng**. Hãy hỏi:

> “Nếu người dùng bỏ qua trường này, chức năng chính có thể được cung cấp một cách hợp lý không? Có phương án ít xâm lấn hơn không?”

Trong những lĩnh vực có nghĩa vụ định danh riêng, cần xem luật cụ thể thay vì tự suy rằng mọi trường định danh đều tùy chọn.

## 9. Dữ liệu nhập tay, tải lên, nói qua điện thoại và trò chuyện

### 9.1. Trường có cấu trúc

Biểu mẫu tên, email, địa chỉ và mã số nghiệp vụ thường dễ xác định mục đích và validation. Tuy nhiên cần xem:

- Trường nào thu từ cá nhân, trường nào lấy từ nguồn khác?
- Có tự điền thông tin cũ chưa được người dùng kiểm tra không?
- Có mã xác thực hoặc bí mật bị lưu vào lịch sử biểu mẫu không?
- Dữ liệu có được đưa vào analytics khi người dùng chỉ đang nhập không?

### 9.2. Trường văn bản tự do

Người dùng có thể viết:

> “Tôi cần hoàn tiền. Tôi đang điều trị bệnh, đây là số định danh và tình trạng của con tôi…”

Phần lớn thông tin riêng tư đó có thể **không cần để giải quyết hoàn tiền**. Các biện pháp nên xem xét:

- Hướng dẫn trước ô nhập: chỉ cung cấp thông tin liên quan, không gửi mật khẩu/OTP hoặc thông tin nhạy cảm không cần.
- Tách trường chuyên biệt thay vì bắt người dùng kể mọi thứ trong một ô rộng.
- Giới hạn truy cập của nhân viên và nhà cung cấp.
- Có quy trình che/xóa nội dung nhạy cảm gửi nhầm trong điều kiện phù hợp.
- Không đưa nguyên văn hội thoại vào hệ thống tiếp thị hoặc huấn luyện AI ngoài mục đích.

### 9.3. Tải tệp đính kèm

CV, tài liệu định danh, ảnh màn hình hoặc tệp hỗ trợ có thể chứa nhiều dữ liệu ngoài dự kiến:

- Metadata ảnh, vị trí chụp hoặc dữ liệu EXIF.
- Tên người khác trong tài liệu.
- Ảnh màn hình chứa email, token hoặc tài khoản khác.
- CV có dữ liệu gia đình, địa chỉ, ngày sinh và ảnh.
- Tệp log có địa chỉ IP, khóa và mã phiên.

Cần đánh giá **tính cần thiết của cả tệp**, loại tệp, kích thước, quét nội dung độc hại, giới hạn người truy cập, xử lý metadata và hạn lưu. Không mặc định tệp upload là “an toàn để chia sẻ nội bộ” vì chính người dùng đã gửi.

### 9.4. Gọi điện và ghi âm

Một cuộc gọi hỗ trợ có thể ghi nhận nội dung do người dùng nói **và** dữ liệu phát sinh như số gọi, thời lượng, giọng nói hoặc bản ghi âm. Phải phân biệt:

- Dữ liệu người dùng chủ động nói.
- Metadata hệ thống ghi nhận.
- Ghi âm/tự động chuyển giọng nói thành chữ nếu có.
- Phân tích cảm xúc hoặc chấm điểm từ giọng nói nếu được sử dụng.

Mỗi lớp có thể có mục đích, nghĩa vụ thông tin, điều kiện pháp lý và rủi ro riêng. Việc người dùng gọi đến **không tự là sự đồng ý cho mọi loại phân tích giọng nói**.

### 9.5. Chatbot và trợ lý AI

Nếu chatbot thu nội dung hỏi đáp trực tiếp từ người dùng, cần biết:

- Nhà cung cấp nào xử lý văn bản và metadata?
- Nội dung có dùng để huấn luyện hay kiểm tra chất lượng không?
- Có thông báo đúng lúc và cơ sở/điều kiện phù hợp chưa?
- Có giới hạn lưu, phân quyền và cách xóa không?
- Có thể tránh thu dữ liệu quá mức bằng gợi ý và cơ chế kiểm soát không?

Không yêu cầu người dùng gửi thêm bệnh án, số giấy tờ hoặc nhật ký chứa token chỉ để mô hình “trả lời chính xác hơn” nếu mục đích không cần.

## 10. Dữ liệu cảm biến, cookie, SDK và dữ liệu quan sát

### 10.1. Thu tự động cũng cần phân tích mục đích

Người dùng có thể không tự gõ:

- Địa chỉ IP, user-agent, mã thiết bị.
- Vị trí từ cảm biến hoặc quyền hệ điều hành.
- Sự kiện mở màn hình, chạm nút, độ dài phiên.
- Dữ liệu chuyển động, sức khỏe hoặc hoạt động từ thiết bị.
- URL trang, referrer hoặc thông tin được đính trong query string.
- Cookie hoặc định danh có thể liên kết nhiều lần sử dụng.

Việc hệ thống ghi nhận từ tương tác với người liên quan không làm các trường này **nằm ngoài phạm vi dữ liệu cá nhân**. Cần xem khả năng nhận diện, liên kết, mục đích, căn cứ/điều kiện và thông tin người dùng có thể hiểu.

### 10.2. Khác biệt giữa dữ liệu chủ động cung cấp và quan sát

Người dùng gõ chiều cao vào biểu mẫu là một cách chủ động cung cấp. Thiết bị đo số bước và gửi lên server là dữ liệu được quan sát từ hoạt động. Một hệ thống phân tích dữ liệu đó thành “mức rủi ro sức khỏe” là dữ liệu suy luận/dẫn xuất.

Ba loại dữ liệu có thể cùng tồn tại trong một tài khoản nhưng **không có cùng nguồn, mục đích, điều kiện và quyền trong mọi khuôn khổ pháp lý**. Data catalog cần ghi nguồn phát sinh, không chỉ tên cột.

### 10.3. Trước khi người dùng đưa ra lựa chọn

Nếu một SDK tùy chọn thuộc hoạt động cần một điều kiện trước khi xử lý, không được cho SDK tự chạy rồi mới hiển thị thông báo/lựa chọn. Cần kiểm tra:

1. Network request khi vừa mở trang/app.
2. Lần mở đầu chưa có lựa chọn.
3. Khi người dùng từ chối.
4. Khi người dùng đồng ý trong phạm vi phù hợp.
5. Khi người dùng thay đổi hoặc rút lại lựa chọn.
6. Khi đăng xuất, đổi tài khoản, dùng thiết bị khác.
7. Khi cập nhật SDK/tag manager hoặc cấu hình từ xa.

Không phải mọi cookie hoặc log kỹ thuật đều có cùng yêu cầu đồng ý; phải phân loại theo chức năng, mục đích và luật áp dụng, tránh “chặn mọi thứ” hoặc “cho phép mọi thứ” một cách máy móc.

### 10.4. Thu vị trí

Với một chức năng tìm địa điểm, có thể:

- Cho người dùng nhập thành phố/khu vực thay vì cấp quyền GPS.
- Chỉ xin vị trí khi bật tính năng cần nó.
- Dùng vị trí gần đúng nếu đủ mục đích.
- Hạn chế lưu lịch sử thay vì gửi liên tục.
- Giải thích bên nhận hoặc dịch vụ bản đồ có liên quan.
- Cho cách tiếp tục bằng nhập thủ công khi khả thi.

Quyền hệ điều hành **không thay thế toàn bộ thông báo, căn cứ và nghĩa vụ dữ liệu cá nhân của tổ chức**.

## 11. Thu thập dữ liệu nhạy cảm và nhóm cần bảo vệ đặc biệt

### 11.1. Vì sao cần đánh giá trước khi thu?

Dữ liệu về sức khỏe, vị trí chi tiết, sinh trắc, tài chính, đời sống riêng hoặc những nhóm được luật coi là nhạy cảm có thể gây hậu quả đáng kể khi xử lý sai. Tuy vậy **ngữ cảnh** cũng quan trọng: lịch học của một người ở môi trường thông thường có thể khác với lịch đến một cơ sở hỗ trợ đặc biệt.

Đội triển khai cần xem:

- Có thật cần dữ liệu chi tiết ở mức này không?
- Có dùng cách chứng minh thuộc nhóm tuổi hoặc điều kiện mà không giữ ngày sinh/giấy tờ đầy đủ không?
- Ai được quyền truy cập, trong bao lâu?
- Có xử lý tự động hoặc chia sẻ bên thứ ba không?
- Luật có yêu cầu điều kiện bổ sung, hình thức đồng ý, đánh giá tác động hoặc quy trình riêng không?
- Thông báo đã giải thích được hậu quả và lựa chọn quan trọng chưa?

### 11.2. Người dùng dưới tuổi thành niên

Thiết kế cần căn cứ vào **tuổi và quan hệ pháp lý thực tế theo luật áp dụng**, không tự áp một ngưỡng toàn cầu. Những điểm cần xem:

- Phương thức xác định/kiểm tra tuổi ít xâm lấn phù hợp.
- Điều kiện của người đại diện hợp pháp nếu pháp luật yêu cầu.
- Ngôn ngữ giải thích dễ hiểu cho người liên quan.
- Giảm theo dõi, lập hồ sơ và chia sẻ không cần.
- Không dùng giao diện gây áp lực hoặc đánh đổi bất hợp lý để thu thêm thông tin.
- Biện pháp xác minh thẩm quyền mà không tạo kho giấy tờ trẻ em quá mức.

### 11.3. Người ở quan hệ lệ thuộc

Nhân viên trong quan hệ lao động, học sinh với nhà trường hoặc người nhận dịch vụ thiết yếu có thể khó từ chối một yêu cầu thông tin. Đánh giá **sự tự nguyện của lựa chọn**, tính cần thiết và cơ sở xử lý phải xét mất cân bằng quyền lực trong bối cảnh luật áp dụng. Không dùng checkbox chung như bằng chứng chắc chắn rằng cá nhân đã có lựa chọn thực chất.

### 11.4. Không thu dữ liệu nhạy cảm chỉ để “đề phòng”

Ví dụ thu toàn bộ hồ sơ sức khỏe “để hỗ trợ tốt hơn nếu sau này có sự cố” khi dịch vụ chỉ cần xác nhận một điều kiện đơn giản có thể vượt mức cần thiết. Thực hành ưu tiên là **không thu, giảm chi tiết, thu theo thời điểm cần, giới hạn phạm vi và có kế hoạch xóa**.

## 12. Dữ liệu của người thứ ba được cung cấp qua chủ thể khác

### 12.1. Các trường hợp phổ biến

Một người dùng có thể nhập dữ liệu liên quan đến người khác khi:

- Đặt hàng cho người nhận quà.
- Gửi lời mời bạn bè, người thân hoặc đồng nghiệp.
- Tải lên ảnh nhóm hoặc danh sách liên hệ.
- Điền người liên hệ khẩn cấp.
- Gửi báo cáo sự cố có tên người bị ảnh hưởng.
- Đề nghị thanh toán thay hoặc hỗ trợ tài khoản của người khác.
- Nộp đơn tuyển dụng có người tham chiếu.

Đây là điểm dễ bỏ sót vì trường dữ liệu được nhập **trực tiếp từ người đang sử dụng ứng dụng**, nhưng **dữ liệu có thể liên quan đến một chủ thể khác**.

### 12.2. Những câu hỏi bắt buộc xem xét

1. Người nhập là ai, người được nhắc đến là ai?
2. Có cần thu dữ liệu của người thứ ba để thực hiện chức năng không?
3. Người nhập có thẩm quyền hoặc căn cứ phù hợp để cung cấp dữ liệu không?
4. Tổ chức có nghĩa vụ thông tin riêng cho người được nhắc đến không, và trong trường hợp nào?
5. Dữ liệu có bị dùng lại cho tiếp thị, lập hồ sơ hoặc mục đích ngoài giao dịch không?
6. Có thể giảm dữ liệu, ví dụ thay vì tự tải toàn bộ danh bạ thì chỉ gửi một lời mời qua cơ chế ít dữ liệu hơn không?
7. Nếu cá nhân liên quan thực hiện quyền, hệ thống xác định được nguồn và vai trò của họ không?

Không mặc định “người mua đã đồng ý” cho phép tổ chức đưa số điện thoại người nhận vào chiến dịch quảng cáo.

### 12.3. Thiết kế an toàn cho người nhận hàng

Tại bước giao hàng, chỉ hỏi thông tin cần cho việc giao. Trường “Số điện thoại người nhận” có thể cần theo dịch vụ vận chuyển cụ thể; cần xem liệu có cách thay thế hợp lý không. Không tự dùng số đó để:

- Tạo tài khoản người nhận.
- Gửi quảng cáo.
- Tra cứu hồ sơ từ nguồn khác.
- Kết hợp thành điểm đánh giá.
- Chia sẻ với vendor ngoài mục đích.

Những hoạt động khác phải được đánh giá **độc lập**.

### 12.4. Không cấm mọi dữ liệu về người khác một cách máy móc

Một số giao dịch thực sự cần thông tin người nhận, người bảo hộ hoặc người đại diện. Vấn đề không phải luôn từ chối thu, mà là **giới hạn đúng nhu cầu, minh bạch trong điều kiện luật định, bảo vệ người thứ ba và kiểm soát cách dùng tiếp**.

## 13. Chất lượng và độ chính xác của dữ liệu trực tiếp

### 13.1. Người tự khai vẫn có thể nhập sai

Dữ liệu trực tiếp không tự chính xác: người dùng có thể gõ nhầm email, số điện thoại cũ, địa chỉ không đầy đủ hoặc chọn nhầm tháng/ngày. Thiết kế nên giúp:

- Thấy rõ kiểu thông tin cần nhập.
- Kiểm tra cú pháp ở mức hợp lý.
- Xem lại trước bước không thể đảo ngược.
- Sửa sau khi gửi, theo phạm vi phù hợp.
- Phân biệt “chưa cung cấp” với “không áp dụng”.
- Hiển thị ngày/tháng, đơn vị, tiền tệ và định dạng địa phương rõ ràng.

### 13.2. Validation không phải giấy phép thu nhiều hơn

Để kiểm tra email có đúng cú pháp, không cần thu thêm nghề nghiệp hoặc địa chỉ nhà. Để xác minh một nhóm tuổi, không nhất thiết phải giữ bản sao giấy tờ đầy đủ nếu phương pháp khác đủ theo nghĩa vụ áp dụng.

Khi xây validation, phải xem:

| Kiểm tra | Giá trị | Rủi ro nếu triển khai không phù hợp |
| --- | --- | --- |
| Cú pháp email | Phát hiện lỗi nhập thông thường | Xác minh “email tồn tại” bằng cách gửi dữ liệu cho nhà cung cấp không được đánh giá |
| Chuẩn hóa số điện thoại | Hạn chế lỗi vùng/quốc gia | Tự thu vị trí hoặc thông tin khác không cần |
| Ngày tháng | Tránh nhầm ngày/tháng | Mặc định ghi ngày sinh chính xác dù chỉ cần tuổi |
| Chống nhập lặp | Giảm dữ liệu trùng không cần | Ghép hồ sơ sai người chỉ vì cùng tên |
| Kiểm tra tệp độc hại | Bảo vệ hệ thống nhận upload | Chuyển tệp cá nhân tới bên phân tích không phù hợp mà không đánh giá |

### 13.3. Nguồn gốc và khả năng đính chính

Hồ sơ nên biết:

- Trường được khai ở kênh nào và mục đích nào.
- Khi nào được tạo/cập nhật ở mức cần thiết.
- Giá trị là **người dùng khai**, **xác minh**, **quan sát** hay **suy luận**.
- Khi nào phải đối chiếu lại hoặc cho chủ thể sửa.
- Bên nhận nào cần nhận thông tin sửa đổi trong những điều kiện luật áp dụng.

Không nên giữ toàn bộ lịch sử giá trị cũ vô thời hạn nếu không còn mục đích hợp lệ. Trường ghi nguồn cần phù hợp mục đích kiểm chứng, hạn lưu và quyền của cá nhân.

### 13.4. Không biến “dữ liệu do người dùng tự khai” thành kết luận tuyệt đối

Thông tin do người dùng nhập không tự chứng minh họ là chủ của số điện thoại, địa chỉ hoặc email được nhập. Trong bối cảnh có hậu quả đáng kể, có thể cần xác minh phù hợp trước khi dùng thông tin để giao hàng, chuyển tiền, cung cấp dữ liệu cá nhân hoặc liên hệ với người khác.

## 14. Bảo vệ an toàn tại điểm thu

### 14.1. Điểm thu là một ranh giới tin cậy

Biểu mẫu, ứng dụng di động, API và hệ thống hỗ trợ là nơi dữ liệu cá nhân đi từ thiết bị hoặc người dùng vào một hệ thống xử lý. Cần bảo vệ:

- **Đường truyền** và endpoint tiếp nhận.
- **Quyền truy cập** theo tài khoản/đối tượng/tenant.
- **Tính toàn vẹn** của dữ liệu nhập, chống giả mạo thao tác.
- **Khả năng xử lý an toàn** tệp và nội dung tự do.
- **Giới hạn dữ liệu** được ghi ở log, analytics, crash report.
- **Bảo vệ trước tự động hóa/lạm dụng** đối với tài khoản và hồ sơ.
- **Dữ liệu lưu nháp hoặc tạm** trước khi hoàn tất biểu mẫu.

### 14.2. Những kiểm soát kỹ thuật thường cần

| Lớp | Kiểm soát cần xem xét | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Giao diện | Chỉ hiện trường cần, không tự điền trường nhạy cảm ngoài nhu cầu | Thu quá mức, nhập sai |
| Truyền | Kênh TLS, endpoint đáng tin cậy và kiểm tra chứng chỉ phù hợp | Dữ liệu bị đọc/sửa trên đường truyền |
| Server | Validate và allowlist field, kiểm soát schema | Khách gửi thêm trường mà server vẫn lưu |
| Quyền | Kiểm tra tài khoản và object/tenant tại backend | Ghi dữ liệu vào tài khoản khác |
| Tệp | Giới hạn loại/kích thước, kiểm tra nội dung độc hại, sandbox phù hợp | Tệp độc hại hoặc dữ liệu ngoài phạm vi |
| Log | Redact/loại dữ liệu nhạy cảm và token | Tạo kho dữ liệu cá nhân thứ cấp |
| API | Giới hạn yêu cầu, chống lạm dụng, chống enumeration | Thu/gửi dữ liệu giả mạo hoặc dò thông tin tài khoản |
| Tạm lưu | TTL, phân quyền, bảo vệ dữ liệu nháp và upload chưa gửi | Dữ liệu tồn tại ngoài kỳ vọng |
| Vendor | Cấu hình quyền, mục đích, nơi nhận và hạn lưu | Chia sẻ ngoài luồng được đánh giá |
| Giám sát | Phát hiện lỗi, truy cập bất thường và sự kiện lộ dữ liệu | Không biết dữ liệu đang bị xử lý sai |

Không có một bộ điều khiển “mặc định đúng” cho mọi loại biểu mẫu. Cần đánh giá rủi ro theo dữ liệu, người dùng, hệ thống và hoạt động.

### 14.3. Frontend validation không thay thế server validation

Người dùng hoặc tác nhân ngoài có thể gọi thẳng API mà không qua giao diện. Nếu biểu mẫu chỉ hiển thị tên/email nhưng backend nhận cả trường **contacts**, **deviceFingerprint** hoặc **internalNotes** không được phê duyệt, thiết kế thu tối thiểu chỉ trên UI là chưa đủ.

Server cần có **schema cho phép cụ thể**, không tự ghi mọi thuộc tính từ request body vào database.

### 14.4. Tránh log payload nhạy cảm

Các lỗi phổ biến:

- Log toàn bộ request body chứa tên, số điện thoại, địa chỉ hoặc sức khỏe.
- Ghi session token và mã xác thực vào debug log.
- Gửi URL query string có email sang analytics.
- Gửi ảnh tệp đính kèm cho công cụ báo lỗi bên ngoài.
- Lưu request trong APM với thời hạn dài hơn dữ liệu nguồn.

Nên ghi mã yêu cầu, mã lỗi, thời gian, tên endpoint, chỉ số và thông tin kỹ thuật được tối thiểu hóa. Nếu phải kiểm tra dữ liệu thật trong trường hợp đặc biệt, cần **thẩm quyền, thời hạn, kênh và bảo vệ tương xứng**.

### 14.5. Thu thập không thành công cũng có thể tạo dữ liệu

Người dùng tải CV lên nhưng sau đó bỏ form. Tệp có thể đã được lưu trong object storage, thumbnail, queue scan và công cụ kiểm tra. Hệ thống phải biết **khi nào, vì sao và theo tiêu chí nào** xóa dữ liệu chưa hoàn tất.

## 15. Mô hình luồng thu trực tiếp

Một biểu mẫu thu trực tiếp có thể được minh họa như sau:

~~~mermaid
flowchart TD
    A[Chủ thể dữ liệu] --> B[Biểu mẫu hoặc giao diện hỗ trợ]
    B --> C[Thông tin tại điểm thu và lựa chọn phù hợp]
    C --> D[Client validation và kiểm soát dữ liệu hiển thị]
    D --> E[API thu thập bảo vệ bằng TLS]
    E --> F[Server: xác thực, scope và allowlist]
    F --> G[Data store theo mục đích]
    F --> H[Log tối thiểu, không chứa payload nhạy cảm]
    G --> I[Luồng nghiệp vụ đã được phê duyệt]
    I --> J[Nhà xử lý hoặc bên nhận đúng phạm vi]
    G --> K[Retention, đính chính, quyền và xóa]
    J --> K
~~~

**Giới hạn sơ đồ:** Không phải mọi hoạt động luôn yêu cầu một hành vi “chọn đồng ý”. Nút “lựa chọn phù hợp” thể hiện việc đánh giá điều kiện xử lý theo mục đích và luật áp dụng; một số luồng có thể cần thông tin, cơ sở hợp đồng hoặc điều kiện khác. Đồng thời, các SDK bên thứ ba có thể thu trực tiếp trước khi API của tổ chức nhận được dữ liệu, nên phải kiểm tra luồng thực tế ngoài sơ đồ.

### 15.1. Bản đồ nguồn, đích và bản sao

| Điểm | Dữ liệu có thể hiện diện | Câu hỏi privacy |
| --- | --- | --- |
| Trình duyệt/app | Dữ liệu người dùng nhập, state/nháp | Có lưu ở local storage hoặc gửi telemetry không? |
| API gateway | Request metadata, IP, headers, body | Log gì, TTL bao lâu, ai truy cập? |
| Backend | Các trường trong allowlist | Có nhận trường ngoài schema không? |
| Database nguồn | Hồ sơ đã xác định mục đích | Có nhãn nguồn, thời điểm, retention không? |
| Event bus | Sự kiện nghiệp vụ và ID | Có gửi quá nhiều trường cho consumer không? |
| Analytics | Sự kiện/định danh và thuộc tính | Mục đích, điều kiện, bên nhận có phù hợp không? |
| Vendor | Dữ liệu để thực hiện dịch vụ | Vai trò, hợp đồng, nơi lưu, xóa và chia sẻ tiếp |
| Backup/log | Bản sao vận hành và kiểm chứng | Hạn lưu, truy cập, cơ chế phục hồi/xóa phù hợp? |

Định nghĩa “thu trực tiếp” không chấm dứt tại API đầu tiên. Phải biết **dữ liệu đi đâu sau khi được nhập** để có thể thông báo minh bạch và thực hiện quyền của cá nhân.

## 16. Quản trị danh mục trường và data contract

### 16.1. Mỗi trường nên có “hồ sơ lý do thu”

Một data dictionary không chỉ ghi kiểu dữ liệu. Nó nên ghi:

- **Tên trường** và ý nghĩa.
- **Nguồn thu**: người dùng khai, quan sát, bên thứ ba, suy luận.
- **Chủ thể liên quan**: người mua, người nhận, nhân viên, người học...
- **Mục đích cụ thể** và mức cần thiết.
- **Bắt buộc/tùy chọn/theo ngữ cảnh** ở thao tác nào.
- **Cơ sở/điều kiện xử lý** đã được đầu mối phụ trách xem.
- **Thông báo/lựa chọn** tương ứng tại điểm thu.
- **Hệ thống nguồn, bên nhận và luồng biến đổi**.
- **Thời hạn lưu hoặc tiêu chí xác định**.
- **Cách sửa, xóa, xuất hoặc giới hạn** theo quyền.
- **Chủ sở hữu trường và mốc rà soát**.

### 16.2. Ví dụ ma trận cho ứng dụng học tập

| Trường | Nguồn và thời điểm | Mục đích | Phân loại giao diện | Kiểm soát |
| --- | --- | --- | --- | --- |
| email | Người học nhập lúc đăng ký | Định danh tài khoản, xác nhận/quản lý truy cập | Có thể bắt buộc cho mô hình đăng nhập email | Xác minh phù hợp, không tự bật tiếp thị |
| displayName | Người học chọn lúc đăng ký hoặc sau | Cách hiển thị trong giao diện | Có thể tùy chọn hoặc dùng tên mặc định | Dễ sửa, không tự công khai tên thật |
| shippingAddress | Người mua nhập lúc chọn giao hàng | Giao hàng vật lý | Theo ngữ cảnh | Chỉ gửi cho dịch vụ giao phù hợp, hạn lưu |
| dateOfBirth | Chỉ khi có nhu cầu được chứng minh | Xác định điều kiện độ tuổi cụ thể | Không mặc định bắt buộc | Cân nhắc tuổi/băng tuổi hoặc bằng chứng ít dữ liệu |
| learningEvent | Quan sát khi học | Tiếp tục bài học/ghi tiến độ | Thu theo hoạt động; không phải ô biểu mẫu | Data catalog, thông tin phù hợp và quyền |
| inferredInterest | Hệ thống phân tích | Gợi ý/cá nhân hóa nếu có | Dữ liệu suy luận, không phải dữ liệu khai trực tiếp | Phân tích mục đích và quyền/điều kiện riêng |
| marketingChoice | Người dùng thực hiện lựa chọn | Quản lý mục đích tiếp thị | Lựa chọn riêng khi phù hợp | Ghi trạng thái/phạm vi và đồng bộ thực tế |

Bảng là **ví dụ theo một thiết kế giả định**, không tuyên bố các trường bắt buộc theo luật. Ngay cả email cũng có thể không cần cho một dịch vụ dùng tài khoản ẩn danh hoặc hoạt động không có tài khoản.

### 16.3. Lưu dấu thông tin và lựa chọn mà không lưu quá mức

Một tổ chức có thể cần bằng chứng rằng tại thời điểm thu, người dùng đã được hiển thị thông tin và thực hiện lựa chọn phù hợp. Chỉ nên ghi những dữ kiện cần chứng minh như:

- Phiên bản thông báo hoặc màn hình.
- Mục đích và trạng thái lựa chọn liên quan.
- Thời điểm và kênh.
- Định danh tham chiếu phù hợp.
- Trạng thái rút lại/thay đổi khi có.

Không nhất thiết phải chụp màn hình chứa toàn bộ hồ sơ cá nhân mỗi lần người dùng bấm nút. **Lịch sử consent hoặc thông báo cũng là dữ liệu cần được quản trị và bảo vệ**.

## 17. Thu trực tiếp rồi dữ liệu đi đâu?

### 17.1. Đối chiếu từng mục đích với xử lý tiếp theo

Sau khi nhập địa chỉ giao:

1. Hệ thống lưu tạm trong giỏ hàng.
2. Khi xác nhận đơn, địa chỉ được ghi vào hồ sơ đơn.
3. Dữ liệu cần thiết được chia sẻ với đơn vị giao nhận theo quy trình.
4. Bộ phận hỗ trợ có thể truy cập trong phạm vi xử lý khiếu nại.
5. Một số chứng từ/hồ sơ có thể tiếp tục được giữ theo nghĩa vụ phù hợp.
6. Các bản sao ở cache, log hoặc vendor có vòng đời cần kiểm tra.
7. Nếu người dùng muốn sửa hoặc xóa, cần xác định dữ liệu/hoạt động thuộc phạm vi yêu cầu.

Đây không còn là một thao tác nhập liệu đơn lẻ. **Mọi luồng sau thu phải bảo toàn giới hạn mục đích và điều kiện liên quan**.

### 17.2. Sử dụng cho mục đích mới

Ví dụ nhóm sản phẩm muốn dùng địa chỉ giao cũ để phân tích nơi sinh sống và bán sản phẩm theo khu vực. Đó có thể là **mục đích khác với giao đơn**. Cần đánh giá tính phù hợp, thông báo và cơ sở/điều kiện theo luật; không tự suy “khách đã cung cấp thì tổ chức có thể dùng bất kỳ cách nào”.

### 17.3. Dữ liệu rời sản phẩm qua đường ít được chú ý

Các đường thường bị bỏ qua:

- Error/observability platform nhận body của request.
- SDK quảng cáo nhận event chứa email đã băm hoặc ID liên kết.
- Tệp CSV export thủ công gửi qua email.
- Chatbot bên ngoài nhận nội dung form để gợi ý trả lời.
- Hệ thống fraud nhận thêm trường không cần.
- Dashboard BI tổng hợp nhưng còn bảng chi tiết theo định danh.

Việc hash hoặc đặt tên “metadata” **không mặc định biến dữ liệu thành vô danh**. Cần xem khả năng liên kết lại cá nhân.

## 18. Retention, sửa và xóa từ lúc thiết kế thu

### 18.1. Không chờ dữ liệu đầy kho mới hỏi khi nào xóa

Ngay khi yêu cầu trường dữ liệu, người thiết kế nên ghi:

- Dùng trong giai đoạn nào?
- Khi giao dịch, hỗ trợ hoặc mục đích kết thúc thì dữ liệu còn cần gì?
- Có nghĩa vụ giữ hồ sơ cụ thể không?
- Có thể lưu dạng ít chi tiết hơn sau một mốc không?
- Những bản sao ở log, analytics, cache, queue và vendor sẽ ra sao?
- Khi cá nhân thực hiện quyền, ai tìm và xử lý dữ liệu?

Thời hạn lưu cần xuất phát từ **mục đích và nghĩa vụ**, không mặc định “vĩnh viễn để cải thiện sản phẩm”.

### 18.2. Thu trong biểu mẫu bỏ dở

Khi người dùng bắt đầu nhưng không hoàn tất biểu mẫu:

- Dữ liệu có được autosave chưa?
- Có upload tệp lên server trước khi gửi không?
- Có cần lưu nháp để người dùng tiếp tục không?
- Có giới hạn thời gian và cơ chế xóa không?
- Người dùng có được thông tin về việc lưu nháp phù hợp không?
- Có hoạt động tiếp thị dựa trên nháp bị bỏ dở không, và điều kiện xử lý là gì?

Các luồng “khách đã bỏ qua bước cuối” vẫn cần được đánh giá: **dữ liệu đã phát sinh trước khi gửi có thể là dữ liệu cá nhân đã thu**.

### 18.3. Quyền sửa và độ chính xác

Một hệ thống chỉ cho người dùng nhập địa chỉ một lần, sau đó không sửa được, có thể gây lỗi khi giao hàng hoặc giữ dữ liệu cũ không chính xác. Cần cơ chế cập nhật ở nguồn và xác định bản ghi lịch sử nào vẫn cần giữ nguyên theo nghĩa vụ riêng.

### 18.4. Xóa không đồng nghĩa vô hiệu hóa tài khoản

Đóng tài khoản có thể chỉ khóa đăng nhập. Dữ liệu có thể còn ở CRM, lịch sử giao dịch, log và nhà cung cấp. Khi nhận yêu cầu xóa, Support/Operations phải theo quy trình xác định phạm vi, ngoại lệ, kiểm chứng và phản hồi đúng thực tế.

### 18.5. Không tái tạo dữ liệu đã được xử lý

Một job đồng bộ cũ có thể ghi lại email sau khi người dùng đã yêu cầu xóa hoặc đổi lựa chọn. Thiết kế phải xem replay event, backup restore, queue retry, connector vendor và các chỉ mục tìm kiếm. Một lệnh xóa thành công ở database chính **không chứng minh mọi luồng đã dừng**.

## 19. Thông báo khi thay đổi việc thu thập

### 19.1. Thay đổi nhỏ về giao diện có thể là thay đổi lớn về privacy

Một bản cập nhật thêm:

- Trường số điện thoại bắt buộc mới.
- Yêu cầu vị trí chính xác thay cho chọn thành phố.
- SDK analytics theo dõi chi tiết thao tác.
- Ghi âm hoặc chuyển giọng nói thành văn bản trong hỗ trợ.
- Chia sẻ dữ liệu cho nhà cung cấp mới.
- Tự động kết hợp hồ sơ giữa nhiều sản phẩm.

có thể thay đổi **loại dữ liệu, mục đích, bên nhận, mức rủi ro và kỳ vọng người dùng**. Không được xem thay đổi chỉ vì nó “không ảnh hưởng trang thanh toán” hoặc “chỉ thêm vài thuộc tính vào event”.

### 19.2. Quy trình trước khi triển khai

1. Cập nhật bản đồ trường và luồng.
2. Đối chiếu mục đích và tính cần thiết.
3. Rà soát cơ sở/điều kiện xử lý và những nghĩa vụ thông tin.
4. Cập nhật nội dung thông báo/lựa chọn đúng thời điểm, nếu cần.
5. Kiểm thử SDK, API, log và vendor bằng request thực tế hoặc dữ liệu giả phù hợp.
6. Kiểm tra lựa chọn cũ của người dùng và các trường hợp đã từ chối.
7. Đánh giá rủi ro/PIA/DPIA khi điều kiện áp dụng.
8. Có cổng phát hành và kế hoạch rollback/khắc phục dữ liệu đã phát sinh.

### 19.3. Thay chính sách không tự sửa luồng

Nếu website cập nhật một đoạn về phân tích hành vi nhưng SDK vẫn tự gửi dữ liệu ở thời điểm không đáp ứng điều kiện, phải xử lý **hành vi thật của hệ thống**, không chỉ tài liệu. Ngược lại, tắt SDK nhưng quên thông báo cho người dùng về một thay đổi quan trọng cũng cần rà soát nghĩa vụ minh bạch.

### 19.4. Rollback không thu hồi được mọi bản sao

Khi một phiên bản đã gửi dữ liệu tới bên nhận, rollback ứng dụng không tự xóa bản sao ở vendor hoặc dữ liệu đã phân tích. Cần xác định phạm vi đã gửi, nghĩa vụ và phương án khắc phục phù hợp.

## 20. Vai trò và trách nhiệm trong thu trực tiếp

### 20.1. Ai làm gì?

| Vai trò | Trách nhiệm mẫu |
| --- | --- |
| **Product/Business owner** | Chỉ rõ mục đích, tính cần thiết, thời điểm thu và trải nghiệm người dùng |
| **UX/Content** | Nhãn trường, giải thích ngắn, lựa chọn thực chất, khả năng tiếp cận |
| **Engineering** | Allowlist, validation, quyền, logic thu và đồng bộ, dữ liệu nháp |
| **Security** | Bảo vệ API, kênh, log, file upload và phát hiện truy cập trái phép |
| **Privacy/Legal** | Xem nghĩa vụ thông báo, cơ sở/điều kiện, dữ liệu nhạy cảm, quyền và đánh giá tác động |
| **Data/Analytics** | Giới hạn sự kiện, metadata, kết hợp dữ liệu, thời hạn lưu và luồng bên nhận |
| **Operations** | Kiểm soát SDK/vendor, retention, quyền, xóa bản sao và bằng chứng vận hành |
| **Support** | Trả lời mục đích thu, giúp sửa/xóa, ghi nhận phản ánh thu quá mức |
| **Vendor owner/Procurement** | Vai trò, hợp đồng, điều kiện xử lý và quản trị nhà cung cấp |

Không có nghĩa một doanh nghiệp phải có đủ phòng ban như trên. Quan trọng là **có người chịu trách nhiệm cho mỗi quyết định và bước kiểm chứng**, dù một người kiêm nhiệm nhiều vai.

### 20.2. Tách quyết định khỏi thao tác

Một kỹ sư có thể thêm trường vào API nhưng không tự quyết định dữ liệu đó cần cho hợp đồng. Nhân viên hỗ trợ có thể nhìn thấy giấy tờ khách gửi nhưng không được tự lưu thành bộ dữ liệu phân tích. Người phát hành tính năng phải kiểm tra quyết định về mục đích và điều kiện xử lý **đã được đưa vào code và cấu hình**.

### 20.3. RACI thu trực tiếp minh họa

Trong RACI, R = người thực hiện; A = người chịu trách nhiệm quyết định/giải trình trong quy trình nội bộ; C = tham vấn; I = được thông tin. Đây là mẫu để điều chỉnh theo tổ chức, không thay thế vai trò pháp lý.

| Hoạt động | Product | Engineering/Ops | UX | Privacy/Legal | Security |
| --- | --- | --- | --- | --- | --- |
| Quyết định trường cần cho mục đích | **A/R** | C | C | C | I |
| Rà soát cơ sở/điều kiện xử lý | C | C | I | **A/R** theo quy chế | C |
| Thiết kế thông báo tại điểm thu | A | C | **R** | C/duyệt điều kiện phù hợp | I |
| Triển khai allowlist/schema | C | **A/R** | I | C | C |
| Kiểm tra quyền và bảo mật điểm thu | I | **R** | I | C | **A** |
| Kiểm tra SDK/nhà cung cấp | A | **R** | I | C | C |
| Retention/xóa bản nháp và dữ liệu nguồn | A về mục đích | **R** kỹ thuật | I | C | C |
| Quyết định phát hành sau review | **A** trong thẩm quyền | R thực thi | C | C theo quy chế | C |

Nếu một bước liên quan nghĩa vụ pháp lý bắt buộc, phải tôn trọng cơ chế phê duyệt riêng của tổ chức, không dùng RACI tự đặt để vượt thẩm quyền.

## 21. Mẫu YAML: hợp đồng thu thập cho từng trường

Mẫu bên dưới mô tả một **biểu mẫu đăng ký ứng dụng học tập giả định**. Nó cho thấy mỗi trường nên được định nghĩa theo mục đích, nguồn, mức bắt buộc và luồng dữ liệu. Không có dữ liệu cá nhân thật trong ví dụ; các căn cứ pháp lý chỉ là **nội dung cần được đánh giá**, không được suy từ nhãn YAML.

~~~yaml
form_id: "learning-account-registration"
schema_version: "1.0"
collection_mode: "direct_from_data_subject"
service: "SECURITY_DATA_PROTECTION_PRIVACY"
context: "Mẫu học tập giả định"
primary_purpose: "Tạo và quản lý tài khoản học tập"
controller_assessment: "Đầu mối trách nhiệm phải được xác định cho hệ thống thật"
notice:
  point_of_collection_summary: "Mô tả ngắn tại biểu mẫu"
  detail_reference: "Tham chiếu đến thông báo quyền riêng tư hiện hành"
  version: "NOTICE-DEMO-1"
  evidence_policy: "Ghi bản thông báo được hiển thị khi cần, không chụp payload"
fields:
  - name: "email"
    source: "user_provided"
    data_subject: "account_holder"
    type: "string"
    required_for: "email_based_account"
    purpose: "Đăng nhập/khôi phục và thông tin thiết yếu tài khoản"
    necessity_reason: "Dịch vụ mẫu chọn cơ chế đăng nhập bằng email"
    handling:
      max_length: 254
      share_to_advertising: false
      logging: "redacted"
      retention: "Theo vòng đời tài khoản và nghĩa vụ phù hợp"
  - name: "displayName"
    source: "user_provided"
    data_subject: "account_holder"
    type: "string"
    required_for: null
    purpose: "Hiển thị tên do người dùng lựa chọn"
    optional: true
    max_length: 80
    public_by_default: false
  - name: "marketingChoice"
    source: "user_action"
    data_subject: "account_holder"
    type: "boolean"
    purpose: "Lưu lựa chọn mục đích tiếp thị, nếu được áp dụng hợp lệ"
    condition: "Thẩm định theo luật/cơ sở xử lý của mục đích riêng"
    optional_for_main_service: true
    separate_from_terms: true
    technical_gate: "Luồng tiếp thị chỉ hoạt động khi điều kiện đáp ứng"
deferred_fields:
  - name: "shippingAddress"
    collect_when: "Người dùng chọn giao hàng vật lý"
    not_required_at_registration: true
    purpose: "Giao đơn đã được người dùng yêu cầu"
prohibited_by_this_form:
  - "contacts"
  - "preciseLocation"
  - "dateOfBirth"
  - "governmentIdImage"
backend:
  validate_schema_server_side: true
  reject_unknown_fields: true
  log_raw_request_body: false
  require_authenticated_scope_for_follow_up: true
data_flow_review:
  analytics_sdk: "Kiểm tra điều kiện kích hoạt và payload thực tế"
  processors: "Danh sách bên nhận được đánh giá theo thực tế"
  backups: "Quản lý vòng đời theo chính sách được phê duyệt"
rights:
  rectify: "Định tuyến cập nhật trường và bản sao liên quan"
  erase: "Đánh giá phạm vi và ngoại lệ theo luật"
  access: "Có thể truy xuất đúng dữ liệu người liên quan"
release_gate:
  field_purpose_reviewed: false
  notice_reviewed: false
  network_trace_verified: false
  privacy_impact_screening: "pending"
~~~

### 21.1. Hồ sơ trường giúp phát hiện yêu cầu không cần

Nếu Product muốn thêm **phoneNumber** vào đăng ký, cần bổ sung:

- Mục đích mới và lý do không thể dùng email trong ngữ cảnh đó.
- Khi nào trường bắt buộc hoặc tùy chọn.
- Có gửi tới vendor nào không.
- Quy tắc giữ/xóa riêng.
- Thông báo tại điểm thu có thay đổi không.
- Rủi ro của việc xác minh sai số điện thoại hoặc liên hệ ngoài mục đích.

Nếu không điền được một lý do có cơ sở, lựa chọn tốt có thể là **chưa thêm trường**.

### 21.2. Tách cấu hình biểu mẫu và quyết định pháp lý

Trường **optional_for_main_service: true** không tự chứng minh một consent đã hợp lệ; **field_purpose_reviewed: true** cũng không tạo bằng chứng nếu chỉ do một công cụ ghi mặc định. Cần cơ chế owner, phê duyệt, tài liệu và kiểm thử phù hợp.

### 21.3. Danh mục dữ liệu phải khớp hệ thống thật

Nếu YAML nói không thu **preciseLocation** nhưng SDK bật GPS hoặc thêm trường geolocation vào crash report, tài liệu đã sai. Phải kiểm tra dữ liệu thực tế từ frontend, mobile SDK, backend và bên nhận, không chỉ đọc contract.

## 22. Ví dụ TypeScript: allowlist và thu đúng ngữ cảnh ở server

Đoạn code minh họa cách tránh **mass assignment** (vô tình lưu mọi trường người gửi) trong một API đăng ký. Nó không phải một hệ thống xác thực hoàn chỉnh, không xử lý bí mật đăng nhập thực và không tự đánh giá cơ sở pháp lý. Dữ liệu được dùng là dữ liệu thử nghiệm.

~~~ts
type RegistrationInput = {
  email: string;
  displayName?: string;
};

type Parsed =
  | { ok: true; value: RegistrationInput }
  | { ok: false; code: "INVALID_INPUT" | "UNKNOWN_FIELD" };

const allowedKeys = new Set(["email", "displayName"]);

function isPlainRecord(value: unknown): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value) &&
    Object.getPrototypeOf(value) === Object.prototype
  );
}

function parseRegistration(payload: unknown): Parsed {
  if (!isPlainRecord(payload)) {
    return { ok: false, code: "INVALID_INPUT" };
  }

  // Không cho client tự thêm số điện thoại, GPS, danh bạ,
  // internal flags hay trường marketing ngoài flow riêng.
  for (const key of Object.keys(payload)) {
    if (!allowedKeys.has(key)) {
      return { ok: false, code: "UNKNOWN_FIELD" };
    }
  }

  if (typeof payload.email !== "string") {
    return { ok: false, code: "INVALID_INPUT" };
  }

  const email = payload.email.trim();
  // Kiểm tra cú pháp tối giản để minh họa; hệ thống thật cần
  // validation đáng tin cậy phù hợp nghiệp vụ và xác minh khi cần.
  if (
    email.length === 0 ||
    email.length > 254 ||
    !email.includes("@")
  ) {
    return { ok: false, code: "INVALID_INPUT" };
  }

  if (
    payload.displayName !== undefined &&
    (
      typeof payload.displayName !== "string" ||
      payload.displayName.length > 80
    )
  ) {
    return { ok: false, code: "INVALID_INPUT" };
  }

  const value: RegistrationInput = { email };
  if (
    typeof payload.displayName === "string" &&
    payload.displayName.trim() !== ""
  ) {
    value.displayName = payload.displayName.trim();
  }

  return { ok: true, value };
}

const demonstration = parseRegistration({
  email: "learner@example.invalid",
  displayName: "Người học mẫu",
  preciseLocation: "Không được phép qua endpoint này"
});

// demonstration.ok === false, vì trường preciseLocation
// nằm ngoài allowlist của biểu mẫu đăng ký.
// Ứng dụng thật cần thêm xác thực, rate limits,
// chống lạm dụng, quản lý session, chính sách log,
// kiểm soát mục đích và các luồng đồng bộ sau thu.
void demonstration;
~~~

### 22.1. Vì sao phải kiểm tra phía server?

Một người dùng có thể gửi request tự tạo, plugin trình duyệt có thể thêm trường hoặc SDK bị cấu hình sai. Backend không nên viết kiểu “copy toàn bộ payload vào hồ sơ”, vì dữ liệu ngoài nhu cầu có thể lọt vào database, log, analytics và backup dù giao diện không có trường đó.

### 22.2. Không tự lưu lựa chọn tiếp thị qua trường tùy ý

Ví dụ trên **không nhận marketingChoice** trong endpoint đăng ký. Nếu sản phẩm triển khai lựa chọn tiếp thị ở một luồng được đánh giá riêng, cần:

- Thông tin mục đích rõ tại thời điểm lựa chọn.
- Điều kiện và cơ sở xử lý được xác định.
- Quy tắc trạng thái và khả năng thay đổi/rút lại khi áp dụng.
- Gating tại hệ thống gửi và vendor, không chỉ ở cờ UI.
- Bằng chứng phiên bản thông tin/trạng thái tương xứng.

### 22.3. Validation không phải kiểm soát quyền duy nhất

Định dạng email hợp lệ không chứng minh người gửi là chủ của email. Một tài khoản đăng ký bằng địa chỉ của người khác cần cơ chế xác minh thích hợp trước khi gửi dữ liệu nhạy cảm, liên kết tài khoản hoặc thực hiện hành động gây hậu quả. API thu dữ liệu cũng cần kiểm soát rate limit, truy cập chéo, logging và quản lý tệp.

### 22.4. Không log payload khi có lỗi

Khi server trả mã **UNKNOWN_FIELD**, không nên ghi toàn bộ payload để “debug” vì payload có thể chứa mật khẩu, mã xác thực, vị trí hoặc thông tin người khác. Có thể ghi mã endpoint, mã lỗi, mã yêu cầu và metadata đã được giảm phù hợp; giới hạn quyền và hạn lưu theo mục đích vận hành.

## 23. Kiểm thử luồng thu thập trực tiếp

### 23.1. Kiểm thử chức năng biểu mẫu

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Bỏ trống trường thật sự tùy chọn | Vẫn hoàn thành chức năng chính |
| Bỏ trống trường thật sự bắt buộc | Có giải thích rõ lý do và cách sửa |
| Không điền trường chưa cần theo ngữ cảnh | Không tạo dữ liệu rỗng giả hoặc API lỗi |
| Nhập trường dài, Unicode tiếng Việt, ký tự đặc biệt | Hệ thống xử lý nhất quán, không ghi tràn hoặc lộ dữ liệu |
| Gửi trường không có trong schema | Server loại bỏ/từ chối theo thiết kế, không lưu ngầm |
| Đổi thông tin đã khai | Nguồn cập nhật đúng và bản sao liên quan được xử lý |
| Người dùng bỏ dở trước bước gửi | Dữ liệu nháp có mục đích và vòng đời phù hợp |
| Người dùng chọn không cung cấp trường tùy chọn | Không bị khóa chức năng chính một cách không có lý do |

### 23.2. Kiểm thử thông tin và lựa chọn

1. Có thông báo rõ **trước hoặc tại thời điểm thu** theo điều kiện áp dụng không?
2. Người dùng có thể hiểu trường bắt buộc vì sao và trường tùy chọn dùng cho việc gì?
3. Lựa chọn khác nhau có dẫn đến luồng gửi khác nhau không?
4. Khi từ chối hoặc rút lại, SDK, queue, API và vendor có ngừng hoạt động thuộc phạm vi không?
5. Có trường hợp dark pattern, nút bỏ qua giả hoặc cài đặt bị bật lại không?
6. Khi bản thông báo thay đổi, hệ thống có biết phiên bản đã hiển thị cho người dùng không?
7. Lựa chọn ở thiết bị này có được xử lý phù hợp khi đăng nhập ở thiết bị khác không?

### 23.3. Kiểm thử network trước và sau gửi

Không chỉ kiểm tra database. Dùng môi trường thử hoặc dữ liệu giả phù hợp để quan sát:

| Mốc | Điểm cần kiểm tra |
| --- | --- |
| Mở trang lần đầu | SDK nào chạy, request nào được gửi, cookie/ID nào xuất hiện |
| Bắt đầu nhập trường | Có autosave, analytics thu nội dung hoặc log gõ phím không |
| Chưa bấm gửi | Đã có payload hoặc tệp nháp đi lên server chưa |
| Sau từ chối mục đích tùy chọn | Luồng liên quan có thực sự bị chặn không |
| Sau đồng ý hợp lệ cho mục đích phù hợp | Chỉ những dữ liệu/recipient thuộc phạm vi được gửi |
| Sau rút lại | Không còn xử lý ngoài phạm vi được phép; kiểm tra batch/retry |
| Sau cập nhật ứng dụng/SDK | Contract, trường và bên nhận vẫn khớp không |

### 23.4. Kiểm thử bảo mật

- Endpoint có xác thực/ủy quyền đúng yêu cầu không?
- Người dùng A có thể ghi dữ liệu vào hồ sơ B không?
- Có endpoint tải tệp cho người khác ngoài quyền không?
- Dữ liệu có xuất trong log, error report hoặc URL không?
- Tệp đính kèm có được kiểm tra và giới hạn đúng không?
- Giao diện có làm lộ thông tin tài khoản của người khác qua lỗi xác minh không?
- Có rate limit và chống lạm dụng hợp lý không?
- Các giá trị từ client có được coi là không đáng tin cậy tại server không?

### 23.5. Kiểm thử dữ liệu lưu và xóa

Kiểm tra một bản ghi sau khi:

1. Người dùng hoàn tất biểu mẫu.
2. Người dùng bỏ dở và hết hạn nháp.
3. Người dùng sửa một trường.
4. Người dùng thay đổi lựa chọn.
5. Người dùng đóng tài khoản hoặc thực hiện quyền được xác định.
6. Hệ thống replay queue hoặc restore backup.
7. Vendor nhận yêu cầu xử lý tương ứng.

Trạng thái “đã xóa” trong một bảng không đủ chứng minh toàn bộ vòng đời phù hợp; cần đối chiếu các bản sao/luồng liên quan.

## 24. Sàng lọc rủi ro và Privacy Impact Assessment

### 24.1. Kịch bản rủi ro ngay khi thu

| Kịch bản | Hậu quả đối với cá nhân | Phương án phòng ngừa/giảm thiểu |
| --- | --- | --- |
| Form yêu cầu địa chỉ nhà không cần | Mất kiểm soát thông tin riêng, tăng rủi ro khi lộ | Không thu hoặc hỏi đúng lúc cần |
| SDK gửi email đã băm sang bên ngoài | Có thể liên kết danh tính/hành vi ngoài kỳ vọng | Xem mục đích, điều kiện, payload và bên nhận; không gửi nếu không phù hợp |
| Tải lên giấy tờ đầy đủ để mở ticket đơn giản | Tập trung dữ liệu nhạy cảm không cần | Dùng xác minh ít dữ liệu hơn, hạn chế upload |
| Chatbot lưu hội thoại có dữ liệu người thứ ba | Bên ngoài tiếp cận thông tin ngoài phạm vi | Tách dữ liệu, giới hạn vendor, tránh gửi nguyên văn |
| Form ghi dữ liệu trước khi hiển thị thông báo | Cá nhân mất cơ hội hiểu/lựa chọn | Điều chỉnh thứ tự kỹ thuật, kiểm tra autosave và SDK |
| Người dùng nhập sai email chưa xác minh | Thông tin nhạy cảm gửi nhầm người | Xác minh email trước hành động có hậu quả |
| Tệp nháp không bao giờ hết hạn | Dữ liệu không cần tiếp tục tồn tại | TTL, cleanup và kiểm chứng |
| Trường optional hóa required trên server | Người dùng phải tiết lộ dữ liệu để tiếp tục | Đồng bộ contract frontend/backend và kiểm thử |

### 24.2. Đánh giá likelihood và impact

Đối với từng kịch bản:

- **Likelihood:** Trong điều kiện và khoảng thời gian nào, sự kiện xảy ra với mức khả thi thế nào? Ví dụ SDK tự truyền ở mỗi phiên sẽ có likelihood khác lỗi gửi nhầm hiếm gặp.
- **Impact:** Nếu xảy ra, người liên quan có thể mất quyền kiểm soát, bị nhận diện, bị phân biệt đối xử, chịu nguy cơ tài chính/thể chất/tâm lý hoặc khó sửa/xóa thế nào?
- **Độ bất định:** Có test network, sơ đồ vendor, lịch sử lỗi, data dictionary và bằng chứng tương ứng chưa?
- **Biện pháp:** Giảm dữ liệu/mục đích, thay đổi mặc định, thêm kiểm soát và theo dõi hiệu lực.

Không chấm impact chỉ bằng chi phí pháp lý hoặc uy tín tổ chức. Hậu quả với cá nhân, đặc biệt nhóm dễ bị tổn thương và những tình huống rất nghiêm trọng, cần được đánh giá trực tiếp.

### 24.3. Khi nào cần đánh giá chuyên sâu?

Có thể cần sàng lọc PIA/DPIA, ý kiến chuyên môn hoặc điều kiện theo luật khi:

- Thu dữ liệu rất nhạy cảm hoặc liên quan trẻ em trên quy mô đáng kể.
- Theo dõi vị trí, hành vi chi tiết hoặc tự động lập hồ sơ.
- Kết hợp dữ liệu từ nhiều nguồn để tạo suy luận ảnh hưởng quyền lợi.
- Dùng nhận diện sinh trắc hoặc công nghệ mới có tác động mạnh.
- Chia sẻ dữ liệu rộng cho nhiều bên hoặc không rõ khả năng dùng tiếp.
- Có quan hệ quyền lực mất cân bằng hoặc cá nhân khó từ chối.
- Bản thiết kế có khả năng gây ảnh hưởng nghiêm trọng nếu sai.

**PIA/DPIA có điều kiện và yêu cầu khác nhau theo pháp luật**, không phải mọi form đều tự động cần DPIA, và cũng không được bỏ đánh giá chỉ vì một công thức chấm điểm nội bộ thấp.

### 24.4. “Phát hành được” không chỉ có nghĩa code chạy

Trước khi mở tính năng thu thập mới, cần biết:

- Mục đích và dữ liệu có được duyệt đúng thẩm quyền?
- Thông báo và lựa chọn hoạt động đúng lúc?
- Data flow thực tế đã được test?
- Bên nhận và retention được xác định?
- Quyền của người liên quan có thể được thực hiện?
- Các rủi ro cần xử lý đã có kiểm soát được xác minh?

Một bản cập nhật hoàn thành chức năng có thể vẫn **chưa đủ điều kiện phát hành về privacy** nếu chưa đáp ứng những nghĩa vụ áp dụng.

## 25. Quy trình thực thi từ đề xuất trường đến vận hành

### Bước 1 — Đề xuất nhu cầu

Product/Business owner mô tả chức năng và dữ liệu dự định thu, tách mục đích chính/phụ. Không viết yêu cầu chung “thu đủ dữ liệu để phân tích sau”.

### Bước 2 — Phân tích tính cần thiết

Liệt kê từng trường, lý do, phương án ít dữ liệu hơn, tính bắt buộc/tùy chọn/theo ngữ cảnh và hậu quả nếu không cung cấp.

### Bước 3 — Rà soát điều kiện xử lý

Đầu mối phù hợp xác định cơ sở/điều kiện theo luật, thông báo, nhóm cá nhân đặc thù, quyền lựa chọn, bên nhận và nghĩa vụ đánh giá chuyên sâu nếu có.

### Bước 4 — Thiết kế trải nghiệm

UX/Content thiết kế nhãn, trợ giúp đúng lúc, phân tách mục đích, nút bỏ qua, đường dẫn thông báo và cơ chế sửa/rút lại lựa chọn khi áp dụng.

### Bước 5 — Thiết kế kỹ thuật

Engineering/Ops thiết kế allowlist, phân quyền, validation, luồng SDK và telemetry, data contract, logging tối thiểu, cơ chế retention và xóa.

### Bước 6 — Kiểm chứng thử nghiệm

Test cả giao diện, API, network, bản sao, trạng thái lựa chọn, dữ liệu của người thứ ba và quyền truy cập. Dùng dữ liệu giả phù hợp, không tự gửi dữ liệu production ra vendor để test.

### Bước 7 — Quyết định phát hành

Owner xác minh điều kiện đã đáp ứng; những phần cần Privacy/Security/Legal review được hoàn tất theo quy trình. Có phương án giảm phạm vi hoặc tạm hoãn khi còn rủi ro chưa xử lý.

### Bước 8 — Giám sát sau phát hành

Ghi nhận lỗi form, phản ánh “hỏi quá nhiều”, yêu cầu sửa/xóa, sự cố, thay đổi SDK/vendor và sai lệch payload. Rà soát khi mục đích hoặc công nghệ thay đổi.

### 25.1. Sơ đồ luồng quyết định

~~~mermaid
flowchart TD
    A[Đề xuất thu trường dữ liệu] --> B[Viết mục đích và người liên quan]
    B --> C{Thực sự cần cho mục đích này?}
    C -- Không --> D[Không thu hoặc dùng phương án ít dữ liệu]
    C -- Có --> E[Phân loại bắt buộc/tùy chọn/theo ngữ cảnh]
    E --> F[Đánh giá cơ sở, điều kiện và thông báo]
    F --> G{Có rủi ro hoặc nghĩa vụ đánh giá thêm?}
    G -- Có --> H[PIA/DPIA hoặc review chuyên môn khi cần]
    G -- Không --> I[Thiết kế UI, schema API và luồng dữ liệu]
    H --> I
    I --> J[Test điều kiện, payload, vendor, retention và quyền]
    J --> K{Đã đạt cổng phát hành?}
    K -- Chưa --> L[Giảm dữ liệu, sửa thiết kế hoặc tạm hoãn]
    L --> I
    K -- Đạt --> M[Phát hành và giám sát]
    M --> N[Rà soát khi thay đổi mục đích, dữ liệu hoặc bên nhận]
    N --> B
~~~

Đây là sơ đồ quản trị **không thay thế luật áp dụng**. Một số trường hợp cần tham vấn hoặc điều kiện riêng trước xử lý; khi đó cổng phát hành phải phản ánh nghĩa vụ đó.

## 26. Những trường hợp biên dễ bị bỏ qua

### 26.1. Người dùng nhập nhưng chưa bấm “Gửi”

Một form có chế độ autosave gửi nội dung lên server mỗi vài giây. Người dùng rời trang và tưởng chưa cung cấp gì. Trong trường hợp này, hệ thống thực tế đã nhận một phần dữ liệu.

**Việc cần làm:** Xác định sự kiện nào tạo bản lưu, giải thích phù hợp, cân nhắc lưu nháp cục bộ hoặc giới hạn dữ liệu, bảo vệ bản lưu tạm và đặt hạn xóa. Đừng căn cứ vào nhãn nút “Gửi” để xác định duy nhất thời điểm thu.

### 26.2. Dữ liệu được điền tự động

Trình duyệt hoặc ứng dụng có thể tự điền họ tên, địa chỉ hoặc số điện thoại cũ. Người dùng có thể chưa nhận biết các trường. Cần tạo cơ chế kiểm tra và không gửi dữ liệu ngoài phạm vi chỉ vì autocomplete đã thêm giá trị.

**Điểm kiểm chứng:** Trường tự điền nào thực sự được đưa vào request, có được người dùng xác nhận phù hợp và có mức cần thiết không?

### 26.3. Dữ liệu trong trường ẩn

Một biểu mẫu có thể chứa hidden field về campaign, device ID, referral hoặc mã nhân viên. Dữ liệu không xuất hiện với người dùng vẫn có thể là dữ liệu cá nhân hoặc làm tăng khả năng liên kết. Cần đánh giá mục đích và điều kiện như các trường khác, không coi “ẩn trong HTML” là miễn nghĩa vụ.

### 26.4. Đường dẫn URL làm lộ nội dung

Nếu email hoặc thông tin riêng được đặt trong query string, nó có thể xuất hiện trong browser history, log, referrer, SDK hoặc công cụ phân tích. Nên dùng thiết kế truyền/giữ phù hợp, không đặt dữ liệu nhạy cảm trong URL chỉ vì tiện triển khai.

### 26.5. Thu trực tiếp từ người dùng ở vai trò đại diện

Một người đại diện có thể đăng ký tài khoản cho người phụ thuộc hoặc khách hàng của mình. Cần làm rõ:

- Người nhập có thẩm quyền gì?
- Dữ liệu liên quan đến ai?
- Ai được quyền nhận thông báo hoặc thực hiện quyền?
- Có cần xác minh tuổi/tư cách theo luật không?
- Có thể phân tách hồ sơ người đại diện với hồ sơ chủ thể dữ liệu không?

Không tự hợp nhất hai cá nhân thành một “user ID” rồi cho người đại diện truy cập vĩnh viễn tất cả dữ liệu.

### 26.6. Thông tin công khai vẫn cần mục đích

Người dùng tự công khai tên trên mạng xã hội rồi nhập lại tên ở một biểu mẫu không có nghĩa tổ chức được tự dùng tên đó để ghép với nguồn dữ liệu khác hoặc xây hồ sơ đời tư. Nguồn công khai và cách dùng lại cần phân tích riêng theo luật và mục đích.

### 26.7. Thu tại sự kiện ngoại tuyến

Doanh nghiệp có thể nhận:

- Danh thiếp tại hội thảo.
- Phiếu đăng ký giấy.
- Chữ ký tham dự lớp.
- Ghi âm hoặc ảnh sự kiện.
- Thông tin do nhân viên ghi lại trong cuộc phỏng vấn.

Không có form điện tử không có nghĩa không có nghĩa vụ thông tin và bảo vệ. Cần xem **ai nhận giấy, dữ liệu đi đâu, được số hóa, phân quyền, lưu giữ và hủy thế nào**. Danh thiếp được đưa trong bối cảnh kết nối công việc không tự cấp quyền cho mọi chiến dịch hoặc chia sẻ tiếp.

### 26.8. Số định danh và dữ liệu được “xác minh hộ”

Một dịch vụ thuê bên định danh kiểm tra thông tin do người dùng cung cấp. Có thể tồn tại hai luồng:

1. Người dùng trực tiếp gửi thông tin cho dịch vụ hoặc provider xử lý thay mặt.
2. Dịch vụ nhận kết quả xác minh, dữ liệu tham chiếu hoặc dữ liệu từ nguồn khác.

Cần phân biệt **nguồn, vai trò, mục đích, thời hạn lưu và quyền truy cập** của từng luồng. Không tự lưu ảnh giấy tờ nếu chỉ cần một kết quả xác minh được thiết kế phù hợp.

## 27. Tám tình huống thực hành

### Tình huống A — Đăng ký học nhưng phải khai địa chỉ nhà

Một nền tảng học trực tuyến chỉ cung cấp nội dung số. Form đăng ký bắt buộc nhập địa chỉ nhà và số điện thoại, dù xác nhận tài khoản được thực hiện qua email. Product cho rằng dữ liệu có thể hữu ích cho phân tích thị trường về sau.

**Phân tích:** Địa chỉ và số điện thoại chưa có lý do rõ cho chức năng chính; “có thể hữu ích” không chứng minh tính cần thiết. Cần phân biệt mục đích tạo tài khoản với mục đích phụ và lựa chọn khác nhau.

**Hướng xử lý:** Xem lại trường bắt buộc, bỏ hoặc chuyển thành thu theo ngữ cảnh nếu có dịch vụ giao hàng hay hỗ trợ cần thiết; cập nhật schema, UI, thông báo và retention; kiểm tra dữ liệu cũ có mục đích giữ phù hợp không.

**Bài học:** **Thu từ chính người dùng không đồng nghĩa được thu quá nhu cầu.**

### Tình huống B — Tích hợp marketing được bật trước khi chọn

Trang đăng ký hiển thị thông báo quyền riêng tư và nút lựa chọn tiếp thị sau phần form, nhưng SDK quảng cáo đã gửi mã thiết bị và sự kiện tải trang từ lúc mở website.

**Phân tích:** Luồng kỹ thuật có thể đã thu/gửi dữ liệu trước thời điểm người dùng có khả năng đưa ra lựa chọn cần thiết theo hoạt động và luật áp dụng. Một tấm banner không sửa được trạng thái request đã phát sinh.

**Hướng xử lý:** Kiểm tra network trace trước và sau từng lựa chọn, phân loại mục đích SDK, xác định điều kiện xử lý, chặn khởi tạo nếu cần, cập nhật tag manager và rà soát dữ liệu đã chuyển.

**Bài học:** **Thời điểm thu thực tế phải khớp với điều kiện xử lý và thông báo.**

### Tình huống C — Người mua nhập số điện thoại người nhận quà

Một khách mua quà, nhập số điện thoại người nhận để shipper liên lạc. Công ty sau đó đưa số đó vào tập đối tượng quảng cáo và tạo tài khoản tự động.

**Phân tích:** Người mua là người trực tiếp nhập nhưng số điện thoại có thể là dữ liệu của người khác. Việc thu cho giao hàng không tự biện minh cho lập tài khoản hoặc tiếp thị.

**Hướng xử lý:** Chỉ dùng cho hoạt động giao nhận trong phạm vi phù hợp, đánh giá nguồn gián tiếp đối với người nhận, thông báo/điều kiện theo luật, giới hạn bên nhận và retention.

**Bài học:** **Người nhập và chủ thể mà dữ liệu liên quan có thể là hai người khác nhau.**

### Tình huống D — Form hỗ trợ vô tình thu hồ sơ sức khỏe

Khách báo không vào được tài khoản và tải ảnh hồ sơ y tế, giấy tờ định danh cùng ảnh màn hình có mã OTP để “chứng minh”. Hệ thống ticket lưu mọi tệp 10 năm và tự gửi sang công cụ AI tóm tắt.

**Phân tích:** Dữ liệu thừa và nhạy cảm có thể đã đi vào nhiều hệ thống, tạo rủi ro cao hơn nhiều so với nhu cầu xử lý lỗi đăng nhập.

**Hướng xử lý:** Hướng dẫn khách không cung cấp OTP/giấy tờ không cần; khoanh vùng tệp đã nhận, giới hạn quyền và xem cách xóa/che theo điều kiện; rà soát vendor AI, retention và cơ chế xác minh thay thế.

**Bài học:** **Ô tải lên và hội thoại hỗ trợ là điểm thu dữ liệu cần quản trị đầy đủ.**

### Tình huống E — Người dùng bỏ dở hồ sơ tuyển dụng

Ứng viên tải CV và nhập thông tin nhưng chưa bấm nộp. Hệ thống lưu bản nháp mãi, email marketing tuyển dụng được gửi dựa trên dữ liệu nhập dở và một nhà phân tích tải dữ liệu để lập hồ sơ ứng viên.

**Phân tích:** Dữ liệu đã có thể được thu trong bước autosave, nhưng mục đích nộp hồ sơ chưa hoàn tất. Cần đánh giá thông báo tại thời điểm lưu nháp, điều kiện dùng cho email, retention và việc chia sẻ.

**Hướng xử lý:** Giới hạn thời gian và mục đích lưu nháp, giải thích trước autosave khi phù hợp, không tự dùng dữ liệu chưa hoàn tất cho mục đích phụ, kiểm tra việc xóa nháp và bản sao.

**Bài học:** **Bỏ dở biểu mẫu không có nghĩa hệ thống chưa thu bất kỳ dữ liệu nào.**

### Tình huống F — Ứng dụng muốn xác minh độ tuổi

Một dịch vụ cần biết người dùng đáp ứng điều kiện tuổi tối thiểu. Nhóm đề xuất thu ngày sinh đầy đủ, giấy tờ định danh và ảnh khuôn mặt của mọi người, lưu vĩnh viễn để “có bằng chứng”.

**Phân tích:** Cần xác định yêu cầu pháp lý và mức chứng minh thực sự. Có thể tồn tại phương án ít dữ liệu hơn, nhưng một số ngành/bối cảnh có nghĩa vụ xác minh riêng.

**Hướng xử lý:** Đánh giá cách chứng minh thuộc ngưỡng tuổi, mức rủi ro gian lận, dữ liệu cần lưu, bên xác minh, thời hạn lưu và điều kiện bổ sung đối với trẻ em/nhóm dữ liệu nhạy cảm. Không tự coi phương án đơn giản nhất luôn đủ hoặc phương án nhiều dữ liệu nhất luôn an toàn.

**Bài học:** **Tính cần thiết và tương xứng phải được chứng minh theo bối cảnh.**

### Tình huống G — Dữ liệu hợp lệ ở UI nhưng API lưu thêm trường

Giao diện chỉ có email và tên hiển thị. Một công cụ thử nghiệm gửi payload kèm thuộc tính **contacts**, **preciseLocation** và **internalRole**. Backend dùng cơ chế sao chép toàn bộ object nên các trường này được ghi vào database và log.

**Phân tích:** Thiết kế tối thiểu ở frontend không bảo vệ server trước trường ngoài schema hoặc request tự tạo. Dữ liệu không cần có thể được giữ ở nhiều kho và bên nhận.

**Hướng xử lý:** Allowlist và validation ở backend, hạn chế mass assignment, test các trường ngoài schema, rà soát log/analytics đã nhận dữ liệu, giới hạn quyền và xử lý các bản sao không cần theo quy trình.

**Bài học:** **Chính sách trường phải được thực thi ở điểm tin cậy, không chỉ trên màn hình.**

### Tình huống H — Dịch vụ vị trí nâng cấp ứng dụng

Ứng dụng trước đây cho người dùng chọn thành phố để tìm dịch vụ gần đó. Phiên bản mới yêu cầu GPS chính xác và giữ đường đi mỗi phút trong nhiều tháng, viện dẫn “giúp kết quả tốt hơn”.

**Phân tích:** Độ chi tiết, tần suất, thời hạn, mục đích và hậu quả đã thay đổi đáng kể. Không thể coi đây là bản nâng cấp giao diện thông thường.

**Hướng xử lý:** So sánh mục tiêu và phương án ít dữ liệu, kiểm tra điều kiện quyền thiết bị và thông báo, sàng lọc PIA/DPIA theo luật, giới hạn lưu/chia sẻ và cung cấp cách dùng khu vực thủ công khi phù hợp.

**Bài học:** **Thu trực tiếp qua cảm biến cũng cần giới hạn mục đích, mức độ chi tiết và vòng đời.**

## 28. Các chỉ số giám sát chất lượng thu thập

### 28.1. Không chỉ đo tỷ lệ hoàn tất biểu mẫu

Một biểu mẫu buộc mọi người khai số điện thoại có thể tăng dữ liệu thu nhưng cũng tạo rủi ro riêng tư, tăng tỷ lệ bỏ dở hoặc chất lượng dữ liệu kém. Một chỉ số thành công chỉ dựa vào **số trường đã điền** có thể khuyến khích thiết kế thu quá mức.

Nên theo dõi cả:

| Chỉ số | Câu hỏi quản trị |
| --- | --- |
| Tỷ lệ trường có mục đích và owner rõ | Có trường không ai giải thích được vì sao cần? |
| Tỷ lệ trường optional hoạt động thật | Server có ép người dùng cung cấp dù UI nói tùy chọn? |
| Số trường bị loại sau review | Privacy by Design có giảm thu thập ở nguồn không? |
| Tỷ lệ form có thông tin tại điểm thu | Người dùng có thể hiểu ngay khi cần quyết định không? |
| Sai lệch giữa schema và payload thực tế | SDK/API có gửi trường ngoài danh mục không? |
| Trạng thái lựa chọn được áp dụng ở các hệ thống | Người dùng từ chối/rút lại có ngừng luồng liên quan không? |
| Số tệp nháp quá hạn chưa được xóa | Autosave/upload có vòng đời phù hợp không? |
| Tỷ lệ yêu cầu sửa dữ liệu được thực thi đúng | Chất lượng dữ liệu và quyền có được hỗ trợ không? |
| Số phản ánh “bị yêu cầu thông tin không liên quan” | Form hoặc hỗ trợ có thu quá mức không? |
| Số vụ lộ dữ liệu ở điểm thu/log | Kiểm soát kênh và logging có hiệu quả không? |
| Số thay đổi SDK/vendor chưa qua review | Có luồng mới không được đánh giá không? |

### 28.2. Không tối ưu sai chỉ số

- Giảm tỷ lệ bỏ dở bằng cách tự tick ô lựa chọn có thể làm yếu quyền riêng tư.
- Tăng tốc hỗ trợ bằng cách yêu cầu gửi toàn bộ hồ sơ có thể làm phát sinh dữ liệu nhạy cảm không cần.
- Loại bỏ tất cả log có thể làm mất khả năng điều tra sai quyền; cần **log tối thiểu có mục đích**.
- Ép thông tin giả vào trường bắt buộc có thể giảm độ chính xác và gây gửi sai người.

### 28.3. Lấy phản hồi làm tín hiệu thay đổi thiết kế

Các câu hỏi người dùng như “Tại sao cần ngày sinh?”, “Tôi đã từ chối mà vẫn nhận quảng cáo?”, “Dữ liệu này đi đâu?” hoặc “Tôi nhập nhưng chưa gửi, sao các bạn đã biết?” là **tín hiệu đánh giá**, không chỉ phiếu cần đóng nhanh. Support nên có đường đưa phản hồi tới Product, Engineering, Operations và Privacy.

## 29. Bảng kiểm trước và sau khi triển khai

### 29.1. Trước khi mở một điểm thu

| Câu hỏi | Bằng chứng hoặc kết quả mong đợi |
| --- | --- |
| Hoạt động có mục đích cụ thể chưa? | Mô tả chức năng, mục đích chính/phụ và owner |
| Dữ liệu thu từ ai và liên quan đến ai? | Phân biệt người nhập, chủ thể, người đại diện/người nhận |
| Đây là dữ liệu khai, quan sát hay suy luận? | Data dictionary có nguồn và cách phát sinh |
| Từng trường có lý do cần thiết chưa? | Bản đồ trường-mục đích và phương án ít dữ liệu hơn |
| Trường bắt buộc/tùy chọn/theo ngữ cảnh có hợp lý không? | Ma trận chức năng và điều kiện thu |
| Dữ liệu nhạy cảm, trẻ em hoặc nhóm dễ bị tổn thương có liên quan không? | Sàng lọc điều kiện và tác động theo luật/bối cảnh |
| Có cơ sở/điều kiện xử lý phù hợp theo luật chưa? | Hồ sơ đánh giá có người chịu trách nhiệm |
| Thông tin tại điểm thu đã rõ và đúng lúc chưa? | Bản UI/notice có phiên bản và kiểm tra trải nghiệm |
| Lựa chọn nếu cần có độc lập và thực chất không? | Test trạng thái, không precheck/bundling không phù hợp |
| Dữ liệu tự động thu qua SDK/cookie có được kiểm tra không? | Network trace lần đầu, trước/sau lựa chọn |
| Backend chỉ nhận trường trong schema không? | Test unknown fields/mass assignment |
| Có giảm nội dung trong log, telemetry và crash report không? | Cấu hình redact và test payload |
| Có bảo vệ người nhập sai, dữ liệu người thứ ba và tệp upload không? | Validation, phân quyền và chính sách xử lý |
| Có biết dữ liệu đi đến hệ thống/bên nhận nào không? | Data flow, hợp đồng, quyền, nơi lưu theo phạm vi |
| Có retention và khả năng sửa/xóa theo vòng đời không? | Lịch lưu, job, chính sách bản sao/nháp |
| Có kênh để chủ thể sử dụng quyền không? | Hướng dẫn Support và khả năng truy xuất dữ liệu |
| Rủi ro đã được xem trước phát hành chưa? | PIA/DPIA screening khi cần, quyết định rõ |
| Có thử dữ liệu giả và tình huống người dùng từ chối không? | Test UX, API, vendor, bảo mật, logging |
| Có kế hoạch kiểm tra sau cập nhật không? | Trigger SDK/schema/recipient và người phụ trách |

### 29.2. Sau khi phát hành

| Câu hỏi | Cách kiểm tra |
| --- | --- |
| Payload thực tế có còn khớp data contract không? | So sánh request với schema và bên nhận |
| Trường tùy chọn có thật sự được bỏ qua không? | Test form và backend |
| Thông báo có còn đúng với hành vi sản phẩm không? | Kiểm tra phiên bản, tính năng, vendor |
| Lựa chọn của người dùng có được thực thi xuyên hệ thống không? | Test SDK, API, batch, provider và retry |
| Dữ liệu nháp/đính kèm có bị giữ lâu hơn cần không? | Audit TTL, storage và cleanup |
| Có phát sinh dữ liệu mới do bản cập nhật không? | Change review và network inspection |
| Người dùng có thể sửa/xóa trong phạm vi quyền được xác định không? | Chạy tình huống DSR thử với dữ liệu giả |
| Quyền nhân viên hỗ trợ có tăng ngoài nhu cầu không? | IAM review và test access |
| Có dấu hiệu lộ dữ liệu trong log, URL hoặc ticket không? | Kiểm tra logging và bảo vệ môi trường |
| Có bằng chứng giải quyết phản ánh thu quá mức không? | Ticket, hành động Product/Ops/Privacy và kết quả |

### 29.3. Điểm dừng khi không đủ điều kiện

Nếu phát hiện một trong những tình huống:

- Không xác định được dữ liệu đang được gửi cho ai.
- Tổ chức không thể giải thích mục đích hoặc tính cần thiết.
- SDK tự gửi dữ liệu ngoài điều kiện xử lý được yêu cầu.
- Form thu dữ liệu nhạy cảm nhưng chưa có cơ chế bảo vệ phù hợp.
- Backend nhận trường ngoài phạm vi và tự lưu.
- Data store hoặc vendor không có cách kiểm soát dữ liệu nháp/tạm trong ngữ cảnh rủi ro.
- Không có đầu mối ra quyết định đối với nghĩa vụ và ngoại lệ quan trọng.

thì cần **báo owner và đầu mối phù hợp, giảm phạm vi hoặc tạm hoãn hoạt động thu mới** theo runbook/quy chế, thay vì chỉ ghi một mục “sẽ khắc phục sau” rồi phát hành. Biện pháp cụ thể phải tương xứng với rủi ro, nghĩa vụ và hệ quả cho người dùng.

## 30. Những nhầm lẫn thường gặp

**“Người dùng tự điền nên mọi hoạt động xử lý về sau đều được phép.”** Không. Nguồn thu trực tiếp không quyết định tính hợp pháp, mục đích và điều kiện sử dụng lại.

**“Form có checkbox thì chắc chắn có sự đồng ý hợp lệ.”** Không. Phải xem mục đích, thông tin, tự nguyện, tính cụ thể, hành vi lựa chọn và luật áp dụng.

**“Mọi thu thập trực tiếp đều phải dựa trên consent.”** Không nhất thiết. Một số hoạt động có thể dựa trên căn cứ/điều kiện khác được luật công nhận. Cần xác định theo mục đích và hoạt động.

**“Người dùng nhập cho chính mình thì không có dữ liệu của người khác.”** Có thể nhập người nhận hàng, người liên hệ khẩn, đồng nghiệp hoặc nội dung hội thoại; cần phân biệt chủ thể.

**“Bắt buộc vì Product muốn có dữ liệu để phân tích.”** Lợi ích kinh doanh không tự chứng minh trường bắt buộc cho dịch vụ chính.

**“Chỉ cần giảm số trường là đã tối thiểu hóa.”** Phải xem cả độ chi tiết, tần suất, thời điểm, người nhận và thời hạn.

**“Chưa bấm Gửi thì hệ thống chưa thu dữ liệu.”** Autosave, SDK và upload có thể truyền trước bước gửi.

**“Thu trực tiếp chỉ là thông tin do người dùng gõ.”** Có thể có dữ liệu quan sát và metadata từ tương tác, với những điều kiện và phạm vi cần phân loại.

**“Dữ liệu đã băm chắc chắn vô danh.”** Hash và pseudonym vẫn có thể liên kết hoặc nhận diện trong nhiều bối cảnh.

**“Đã có quyền của hệ điều hành thì có đủ mọi điều kiện quyền riêng tư.”** Quyền truy cập cảm biến không thay thế việc xác định mục đích, căn cứ/điều kiện, thông báo và quyền theo luật.

**“Cookie hoặc log kỹ thuật luôn cần cùng một nút đồng ý.”** Điều kiện pháp lý khác nhau theo loại xử lý và quốc gia; cần phân loại thực chất.

**“Đưa thông báo ở cuối trang là đủ dù SDK gửi dữ liệu trước.”** Cần kiểm tra thời điểm và nội dung thông tin so với luồng xử lý thật.

**“Trường optional trên UI có thể required ở API.”** Cách triển khai đó tạo mâu thuẫn và có thể ép thu không phù hợp.

**“Frontend không có trường nghĩa là server không thể nhận trường đó.”** Nếu backend sao chép toàn bộ payload, trường ngoài schema vẫn có thể được lưu.

**“Thông tin trong ticket hỗ trợ không phải dữ liệu cá nhân.”** Ticket, chat, ảnh và ghi âm có thể chứa nhiều dữ liệu nhạy cảm.

**“Tệp do người dùng tải lên có thể đem huấn luyện AI nội bộ thoải mái.”** Cần mục đích và điều kiện phù hợp, phân tích nhà cung cấp, quyền và giới hạn lưu.

**“Có thể giữ toàn bộ form bỏ dở vì sau này người dùng sẽ quay lại.”** Cần mục đích hợp lý, thông tin, thời hạn và cách xóa nháp/tạm.

**“Một lần xóa database chính là đã xóa mọi dữ liệu.”** Có thể còn log, analytics, queue, cache, backup và nhà cung cấp.

**“Cập nhật chính sách là đủ để bật thu dữ liệu mới.”** Cần xem điều kiện xử lý và triển khai thực tế, thông báo/ lựa chọn và hiệu lực kiểm soát.

**“Không có hacker nên không có rủi ro privacy.”** Thu quá mức, công khai ngoài kỳ vọng hoặc dùng sai mục đích vẫn có thể làm hại cá nhân.

**“Dữ liệu về người khác do khách nhập là trách nhiệm của khách, tổ chức không cần quan tâm.”** Tổ chức vẫn phải xem vai trò, mục đích, nguồn, nghĩa vụ và quyền của người liên quan theo luật.

**“Mọi trường có validation chặt đều là dữ liệu chất lượng và cần thiết.”** Validation không chứng minh một dữ liệu nên được thu.

**“Nhiều dữ liệu luôn giúp hỗ trợ tốt hơn.”** Thu quá mức có thể làm tăng rủi ro, chi phí, sai sót và gánh nặng quyền riêng tư.

**“PIA/DPIA chỉ cần sau khi có sự cố.”** Nhiều rủi ro nên được xem ngay trong thiết kế, và pháp luật có thể yêu cầu đánh giá trước một số hoạt động.

## 31. Câu hỏi tự kiểm tra và bài tập

### 31.1. Câu hỏi hiểu khái niệm

1. Hãy nêu điểm khác giữa “thu trực tiếp từ chủ thể”, “dữ liệu người dùng chủ động cung cấp” và “dữ liệu hệ thống quan sát”.
2. Vì sao người dùng tự nhập email không tự đồng nghĩa họ đã đồng ý nhận quảng cáo?
3. Một người mua nhập số điện thoại người nhận quà. Tổ chức cần phân loại nguồn và chủ thể của trường này thế nào?
4. Khi biểu mẫu chỉ cần khu vực sinh sống, việc thu GPS chính xác liên tục khác gì về mục đích, độ chi tiết và rủi ro?
5. Một trường tùy chọn được UI cho bỏ qua, nhưng API từ chối request thiếu trường đó. Rủi ro về thiết kế và minh bạch là gì?
6. Vì sao kiểm tra network request có thể phát hiện vấn đề mà chỉ đọc form và chính sách không thấy?
7. Khi nào một dữ liệu được nhập ở form có thể nằm trong log, queue, vendor và backup?
8. Vì sao việc người dùng bỏ dở form không chứng minh hệ thống chưa có dữ liệu của họ?
9. Một tệp upload chứa dữ liệu sức khỏe không liên quan đến yêu cầu hỗ trợ. Ops và Support nên đánh giá những yếu tố nào?
10. Phân biệt thông tin ngắn tại điểm thu và thông báo quyền riêng tư chi tiết. Vì sao cần nhất quán?
11. Khi một trường thu cho giao dịch được sử dụng lại để tiếp thị, cần phân tích những yếu tố nào?
12. Hash email có loại bỏ mọi nghĩa vụ với dữ liệu cá nhân không? Vì sao?
13. Một tính năng thu theo ngữ cảnh giảm dữ liệu so với bắt nhập tất cả khi đăng ký như thế nào?
14. Data dictionary cần những trường nào để thực hiện quyền đính chính hoặc xóa trong vòng đời?
15. Vì sao backend allowlist và validation không thay thế đánh giá cơ sở/điều kiện xử lý?
16. Điều gì cần thay đổi khi vendor hoặc SDK mới bắt đầu nhận dữ liệu thu trực tiếp?
17. Khi một người rút lại lựa chọn đối với mục đích phụ, đội vận hành phải kiểm chứng ở đâu ngoài UI?
18. Vì sao một bản PIA/DPIA có thể cần xem tác động của điểm thu dù hệ thống bảo mật tốt?

### 31.2. Bài tập A — Thiết kế lại đăng ký học tập

**Bối cảnh giả định:** Biểu mẫu yêu cầu email, mật khẩu, tên thật, số điện thoại, ngày sinh, địa chỉ, nghề nghiệp và danh bạ. Dịch vụ chủ yếu cung cấp bài học số. Một vài người học muốn chứng chỉ có tên thật và mua tài liệu in.

**Yêu cầu:**

1. Tạo danh mục từng trường và mục đích được đề xuất.
2. Phân loại thành bắt buộc, tùy chọn, theo ngữ cảnh hoặc chưa nên thu.
3. Đề xuất thời điểm hỏi tên thật để in chứng chỉ và địa chỉ giao tài liệu.
4. Viết mẫu thông tin ngắn cho hai trường theo ngữ cảnh.
5. Xác định luồng dữ liệu cần kiểm tra khi thêm email provider và nhà vận chuyển.
6. Thiết kế bài kiểm tra để trường tùy chọn được bỏ qua thật ở API.
7. Ghi những điều kiện còn phải rà soát theo luật trước khi chốt giao diện.

**Tiêu chí đạt:** Có mục đích thực chất cho từng trường, giảm thu ở bước đăng ký, không tự áp một căn cứ pháp lý cho mọi mục đích.

### 31.3. Bài tập B — Rà soát autosave và analytics

**Bối cảnh giả định:** Một form tư vấn hỗ trợ cho phép người dùng viết tự do. Chưa nhấn “Gửi” nhưng browser đã autosave mỗi 5 giây và một SDK gửi sự kiện chứa nội dung nhập.

**Yêu cầu:**

1. Vẽ sơ đồ dữ liệu từ lúc bắt đầu gõ đến server, SDK và vendor.
2. Phân biệt những dữ liệu người dùng có chủ đích gửi với dữ liệu bị thu trước bước gửi.
3. Xác định mục đích, điều kiện và thông tin cần xem lại.
4. Thiết kế phương án không gửi nội dung tự do sang analytics.
5. Đặt vòng đời cho bản nháp và tệp đính kèm bỏ dở.
6. Đề xuất test trước/sau lựa chọn và khi rời trang.

**Tiêu chí đạt:** Nhận diện thời điểm thu thực, giảm dữ liệu truyền, không dùng nút “Gửi” làm ranh giới giả.

### 31.4. Bài tập C — Thu thông tin người nhận giao hàng

**Bối cảnh giả định:** Người mua muốn giao quà cho người khác. Form có trường tên, số điện thoại và địa chỉ người nhận, và một cờ “đồng ý nhận khuyến mãi” được hệ thống mặc định bật cho người nhận.

**Yêu cầu:**

1. Phân biệt hai chủ thể và nguồn cung cấp của từng trường.
2. Xác định dữ liệu cần cho việc giao hàng và dữ liệu nào có thể giảm.
3. Đánh giá việc dùng số người nhận cho tiếp thị có phải mục đích độc lập không.
4. Nêu nghĩa vụ thông tin/quyền cần xác minh theo luật áp dụng.
5. Đề xuất data contract để không tự đẩy người nhận vào marketing CRM.
6. Thiết kế cách xử lý khi người nhận yêu cầu ngừng liên hệ ngoài giao hàng.

**Tiêu chí đạt:** Không đồng nhất người nhập với người có dữ liệu; không tự suy một consent hộ cho mục đích ngoài giao dịch.

### 31.5. Bài tập D — Kiểm thử API thu và log

**Bối cảnh giả định:** Backend nhận JSON và ghi mọi key vào database. Log lỗi bao gồm request body. Nhóm Product thêm một trường tùy chọn nhưng backend đặt required. Một plugin trình duyệt có thể chèn dữ liệu vị trí vào payload.

**Yêu cầu:**

1. Chỉ ra những điểm khiến dữ liệu ngoài phạm vi được thu và lan truyền.
2. Thiết kế allowlist và schema validation ở server.
3. Nêu cách ghi log lỗi mà không lưu payload cá nhân thừa.
4. Viết trường hợp kiểm thử unknown key, trường tùy chọn, dữ liệu Unicode và request chứa token.
5. Xác định cách xử lý dữ liệu đã bị ghi vào log hoặc vendor do lỗi.
6. Lập cổng phát hành để đảm bảo UI/API/notice/data catalog khớp nhau.

**Tiêu chí đạt:** Sửa nguyên nhân phía server và luồng dữ liệu, không chỉ ẩn trường ở UI.

### 31.6. Bài tập E — Thu dữ liệu từ cảm biến

**Bối cảnh giả định:** Ứng dụng gợi ý địa điểm theo khu vực. Phiên bản mới xin quyền GPS liên tục, giữ hành trình 180 ngày và chia sẻ ID thiết bị cho hai SDK khác nhau.

**Yêu cầu:**

1. Viết các kịch bản rủi ro đối với quyền và tự do của cá nhân.
2. So sánh sử dụng thành phố nhập tay, vị trí gần đúng khi cần và GPS liên tục.
3. Phân tích thay đổi mục đích, dữ liệu, bên nhận và retention.
4. Xác định thông tin và điều kiện xử lý cần rà soát theo luật.
5. Nêu trường hợp cần sàng lọc PIA/DPIA hoặc review chuyên môn.
6. Đề xuất test với người dùng từ chối quyền vị trí và test SDK trước khi bật.

**Tiêu chí đạt:** Có lựa chọn thiết kế ít xâm lấn, rủi ro theo bối cảnh và kiểm chứng kỹ thuật thật.

### 31.7. Bài tập nhóm — Phản biện “trường bắt buộc”

Chia thành:

- **Product:** Trình bày giá trị sản phẩm và vì sao muốn thu.
- **Engineering:** Nêu cách thu, lưu, gửi, log và xóa.
- **UX:** Kiểm tra người dùng hiểu/lựa chọn ra sao.
- **Privacy/Legal:** Đánh giá mục đích, điều kiện và quyền.
- **Support/Operations:** Nêu phản ánh thực tế và khả năng xử lý dữ liệu sau thu.

Mỗi nhóm phải trả lời:

1. Nếu bỏ trường, tính năng mất điều gì cụ thể?
2. Có giải pháp ít dữ liệu hơn không?
3. Có thể thu trường ở thời điểm khác không?
4. Dữ liệu đến những ai và tồn tại bao lâu?
5. Người dùng được biết và sử dụng quyền thế nào?
6. Kiểm thử nào chứng minh thiết kế được triển khai đúng?

**Đầu ra:** Một danh mục trường đã được rà soát, các điểm chưa chắc chắn, owner, quyết định thực hiện hoặc không thu, cùng các điều kiện trước phát hành.

### 31.8. Đáp án định hướng

Không có một biểu mẫu đúng cho mọi sản phẩm. Lời giải tốt cần:

- **Nguồn dữ liệu rõ:** Biết ai nhập, dữ liệu liên quan đến ai, đâu là quan sát/suy luận.
- **Mục đích rõ:** Từng trường có lý do thu tương ứng, không dựa vào lợi ích mơ hồ.
- **Ít dữ liệu:** Cân nhắc không thu, giảm chi tiết, tùy chọn và thu theo ngữ cảnh.
- **Điều kiện đúng:** Không đồng nhất thao tác nhập với consent; đối chiếu luật áp dụng.
- **Minh bạch:** Người dùng hiểu điểm thu và hoạt động phụ trong phạm vi nghĩa vụ.
- **Kỹ thuật khớp:** Frontend, backend, SDK, log và bên nhận cùng thực thi phạm vi đã xác định.
- **Vòng đời rõ:** Có retention, quyền sửa/xóa và xử lý bản sao/nháp.
- **Có bằng chứng:** Kiểm thử, network trace, data contract, owner và hồ sơ quyết định.
- **Có sàng lọc rủi ro:** Nhận diện bối cảnh nhạy cảm và nghĩa vụ đánh giá chuyên sâu nếu cần.

## Kết luận

**Thu thập trực tiếp từ chủ thể** là điểm khởi đầu của một phần lớn vòng đời dữ liệu cá nhân, nhưng không tự bảo đảm rằng dữ liệu được cung cấp tự nguyện, cần thiết hoặc được phép sử dụng cho mọi mục đích. Nguồn thu, hành vi cung cấp, dữ liệu quan sát, dữ liệu suy luận, căn cứ xử lý và quyền của chủ thể **phải được phân biệt rõ**.

Một thiết kế tốt bắt đầu bằng câu hỏi **“Chúng ta thật sự cần thu gì, để làm gì, tại thời điểm nào và trong bao lâu?”**. Sau đó tổ chức cần làm rõ trường bắt buộc/tùy chọn/theo ngữ cảnh, cung cấp thông tin đúng lúc, tạo lựa chọn có ý nghĩa khi luật yêu cầu, giới hạn dữ liệu nhạy cảm và của người khác, bảo vệ biểu mẫu/API/tệp/SDK, kiểm soát nhà cung cấp và log, xây khả năng sửa/xóa cũng như đánh giá tác động theo điều kiện phù hợp.

Khi những yêu cầu đó được thể hiện trong data contract, UX, backend allowlist, luồng SDK, retention, kiểm thử và quy trình hỗ trợ, **Privacy by Design** không còn là lời hứa trên trang chính sách. Nó trở thành cơ chế giúp cá nhân hiểu và kiểm soát dữ liệu được thu từ họ, giảm rủi ro và giữ trách nhiệm của tổ chức **xuyên suốt vòng đời dữ liệu cá nhân**.
