# Giảm ma sát khi đăng ký, đăng nhập và đạt giá trị đầu tiên

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện **ma sát (friction)** trong hành trình từ lần mở ứng dụng đầu tiên đến khi người dùng thực sự nhận được giá trị.
2. Thiết kế luồng đăng ký, đăng nhập, khôi phục tài khoản và khám phá tính năng sao cho rõ ràng, ít thao tác mà vẫn bảo đảm an toàn.
3. Phân biệt **hoàn thành đăng ký**, **đăng nhập thành công** và **kích hoạt người dùng (activation)** bằng hành vi có giá trị thực.
4. Áp dụng các lưu ý đặc thù Android/iOS về đăng nhập hệ thống, bàn phím, tự điền, quyền truy cập, vòng đời ứng dụng và lưu trữ ngoại tuyến.
5. Đo lường phễu chuyển đổi, chẩn đoán điểm rơi, thực hiện thử nghiệm có kiểm soát và bảo vệ quyền riêng tư.

**Bối cảnh module:** Thiết kế và phát triển ứng dụng di động trên Android và iOS đòi hỏi phối hợp giữa trải nghiệm người dùng (UX), SDK gốc, quyền truy cập, vòng đời, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn giải pháp đa nền tảng. Màn hình đăng nhập là nơi các yếu tố này gặp nhau: người dùng thấy một thao tác đơn giản, nhưng ứng dụng phải xử lý cả danh tính, dữ liệu và trạng thái hệ thống.

## 1. Ma sát là gì và vì sao cần nhìn đến “giá trị đầu tiên”?

**Ma sát** là bất kỳ bước, quyết định, chờ đợi hoặc lỗi nào làm người dùng mất thêm công sức trước khi đạt mục tiêu. Ma sát có thể cần thiết (ví dụ xác minh danh tính để bảo vệ dữ liệu nhạy cảm) hoặc không cần thiết (ví dụ yêu cầu ngày sinh khi tính năng chưa dùng đến).

Giả sử một ứng dụng giúp nhân viên quản lý công việc hằng ngày. Người dùng tải ứng dụng vì muốn **tạo công việc đầu tiên và nhìn thấy công việc đó đã được lưu**. Nếu sản phẩm bắt buộc họ đi qua sáu màn hình giới thiệu, nhập tám trường, xác minh email, đồng ý hai loại quyền và chọn ảnh đại diện trước khi tạo công việc, người dùng có thể rời đi ngay cả khi chức năng chính rất tốt.

Cần phân biệt các mốc sau:

| Khái niệm | Sự kiện đại diện | Điều sự kiện **không** chứng minh |
| --- | --- | --- |
| Tiếp cận ứng dụng | Mở ứng dụng lần đầu | Chưa chắc đã hiểu sản phẩm |
| Đăng ký | Tạo tài khoản thành công | Chưa chắc đã dùng chức năng chính |
| Đăng nhập | Có phiên làm việc hợp lệ | Chưa chắc đã đạt lợi ích nào |
| Kích hoạt | Thực hiện hành động thể hiện giá trị cốt lõi | Chưa chắc sẽ quay lại lâu dài |
| Giữ chân | Quay lại và tiếp tục nhận giá trị trong các ngày/tuần sau | Không tự động nói lên sự hài lòng |

**Giá trị đầu tiên (first value)** là kết quả có ý nghĩa đối với người dùng, không đơn thuần là một cú nhấn nút hoặc một màn hình được hiển thị. Đối với ứng dụng công việc, đó có thể là “đã tạo và có thể tìm lại một công việc”. Đối với ứng dụng học tập, đó có thể là “hoàn thành một bài luyện tập và nhận phản hồi hữu ích”. Đối với ứng dụng tài chính, kết quả này cần được định nghĩa phù hợp các yêu cầu xác thực và pháp lý của sản phẩm.

**Time to First Value (TTFV)** là thời gian từ một mốc bắt đầu đã định nghĩa đến hành vi đạt giá trị đầu tiên. Một phép đo dễ triển khai:

~~~text
TTFV = thời điểm first_value_completed
       - thời điểm first_open (hoặc onboarding_started)
~~~

Khi báo cáo, luôn công bố rõ **mốc bắt đầu, mốc kết thúc, cách xử lý người dùng không hoàn tất và khoảng thời gian quan sát**. Trung vị TTFV của người đã hoàn tất có thể đẹp lên trong khi số người bỏ dở tăng; vì vậy phải đọc TTFV cùng tỷ lệ kích hoạt.

## 2. Vẽ lại hành trình theo việc người dùng muốn hoàn thành

Một luồng đăng ký tốt bắt đầu từ **mục tiêu người dùng** chứ không bắt đầu từ các trường trong bảng dữ liệu tài khoản.

### 2.1. Hành trình mẫu: ứng dụng danh sách công việc

~~~mermaid
flowchart TD
    A["Mở ứng dụng lần đầu"] --> B["Hiểu ngay lợi ích và hành động chính"]
    B --> C{"Có bắt buộc định danh trước<br/>khi thao tác không?"}
    C -- "Không" --> D["Tạo công việc mẫu hoặc công việc thật"]
    D --> E["Lưu bản nháp / kết quả đầu tiên"]
    E --> F["Đề xuất đăng nhập để đồng bộ và sao lưu"]
    C -- "Có" --> G["Giải thích ngắn vì sao cần đăng nhập"]
    G --> H["Chọn phương thức đăng nhập phù hợp"]
    H --> I["Đăng nhập / đăng ký và xử lý xác minh"]
    I --> J["Thực hiện tác vụ cốt lõi"]
    F --> K["Tiếp tục sử dụng"]
    J --> K
~~~

Hai nhánh là **hai lựa chọn theo nghiệp vụ**:

- **Cho trải nghiệm trước khi đăng nhập:** Thích hợp nếu sản phẩm cho phép dữ liệu cục bộ hoặc chế độ khách, rủi ro thấp và người dùng có thể đánh giá giá trị trước khi tạo tài khoản.
- **Xác thực trước khi sử dụng:** Cần thiết khi dữ liệu cá nhân nhạy cảm, quyền truy cập phân theo tổ chức, giao dịch hoặc quy định sản phẩm yêu cầu xác minh danh tính. Khi đó hãy giảm số bước và giải thích lợi ích của việc xác thực.

Không có quy tắc “mọi ứng dụng phải có chế độ khách”. Nếu chế độ khách làm người dùng tưởng dữ liệu đã được sao lưu nhưng thực tế chỉ nằm trên thiết bị, thiết kế đó có thể gây hại hơn là yêu cầu đăng nhập rõ ràng.

### 2.2. Bốn câu hỏi phát hiện ma sát

Ở mỗi màn hình, hãy hỏi:

1. **Người dùng có biết bước này giúp họ đạt mục tiêu gì không?** Nếu chưa, rút gọn giải thích bằng một câu cụ thể.
2. **Thông tin này có thực sự cần ngay không?** Nếu chưa, thu thập ở đúng thời điểm cần sử dụng (progressive profiling).
3. **Ứng dụng có thể lấy thông tin an toàn từ khả năng sẵn có của hệ điều hành không?** Ví dụ trình quản lý thông tin đăng nhập, tự điền mã xác minh, bộ chọn ảnh của hệ thống.
4. **Nếu người dùng dừng, mất mạng, đổi ứng dụng hoặc nhập sai thì có tiếp tục được không?** Một thiết kế chỉ tốt trong “đường đi lý tưởng” vẫn tạo ma sát lớn ở thực tế.

## 3. Loại bỏ các bước thừa trước khi tối ưu hình thức

### 3.1. Trình bày giá trị ngay ở màn hình đầu

Màn hình đầu nên trả lời ngắn gọn ba điều: **ứng dụng giúp gì**, **người dùng làm gì tiếp**, **có bắt buộc tạo tài khoản ngay không**.

Ví dụ dành cho ứng dụng danh sách công việc:

~~~text
[Biểu tượng ứng dụng]
Quản lý công việc trong vài giây
Ghi việc cần làm, đánh dấu hoàn tất,
và đồng bộ khi bạn muốn.

[+ Tạo công việc đầu tiên]     ← hành động chính
[Đăng nhập / Tạo tài khoản]    ← hành động bổ sung

Dữ liệu thử trên máy chỉ được sao lưu
sau khi bạn đăng nhập và bật đồng bộ.
~~~

Nếu bắt buộc đăng nhập, nút chính có thể là **“Tiếp tục để xem công việc của nhóm”** và lời giải thích **“Cần xác minh tài khoản để chỉ bạn và thành viên được cấp quyền xem dữ liệu”**. Không tạo cảm giác người dùng đang phải làm một nhiệm vụ hành chính vô lý.

### 3.2. Giảm số trường, giữ lại trường cần thiết

| Trường/yêu cầu | Khi nào nên hỏi? | Cách giảm ma sát |
| --- | --- | --- |
| Email hoặc số điện thoại | Khi là định danh hoặc kênh liên hệ cần thiết | Chọn đúng loại bàn phím, hỗ trợ tự điền, hiển thị định dạng |
| Mật khẩu | Khi sản phẩm dùng phương thức mật khẩu | Cho phép dán, dùng trình quản lý mật khẩu, hiện/ẩn mật khẩu, thông báo điều kiện rõ ràng |
| Tên hiển thị | Khi bắt đầu cộng tác hoặc cá nhân hóa | Có thể hỏi sau khi người dùng đạt giá trị đầu tiên |
| Ảnh đại diện | Khi thật sự có giá trị trong tương tác | Để trống hoặc dùng hình mặc định, không xin quyền ảnh sớm |
| Số điện thoại phụ | Khi phục vụ xác minh/rủi ro thực tế | Nêu rõ lý do và lựa chọn thay thế nếu có |
| Quyền thông báo | Khi người dùng bật nhắc việc hoặc hành vi cần thông báo | Giải thích lợi ích tại thời điểm bật tính năng |
| Quyền camera | Khi người dùng bấm quét/chụp | Đề nghị quyền theo ngữ cảnh; ưu tiên bộ chọn hệ thống nếu phù hợp |

**Nguyên tắc:** ít trường hơn chỉ thực sự tốt khi không làm giảm khả năng bảo vệ tài khoản, khôi phục truy cập hoặc tuân thủ yêu cầu của sản phẩm.

### 3.3. Viết nhãn và lời kêu gọi hành động theo kết quả

Thay các nhãn chung chung bằng động từ và kết quả cụ thể.

| Trước | Đề xuất | Vì sao |
| --- | --- | --- |
| Bắt đầu | Tạo công việc đầu tiên | Người dùng dự đoán được điều xảy ra |
| Submit | Tạo tài khoản | Rõ hành động và tránh thuật ngữ kỹ thuật |
| Xác thực thất bại | Không đăng nhập được. Kiểm tra thông tin hoặc thử phương thức khác. | Có hướng khắc phục |
| Lỗi 403 | Bạn chưa có quyền vào không gian này. Liên hệ quản trị viên của nhóm. | Giải thích theo ngữ cảnh đã xác định quyền truy cập |
| Đồng bộ thành công | Đã lưu và đồng bộ công việc của bạn | Xác nhận kết quả có ý nghĩa |

Nhãn nên đúng với **thực tế hệ thống**. Nếu mới lưu cục bộ, hãy ghi **“Đã lưu trên thiết bị – chưa đồng bộ”**, không ghi “Đã sao lưu an toàn”.

## 4. Thiết kế đăng ký, đăng nhập và khôi phục như một hệ thống

### 4.1. Chọn phương thức xác thực theo nhu cầu

| Phương thức | Thuận lợi UX | Hạn chế cần thiết kế |
| --- | --- | --- |
| **Passkey** (khóa truy cập) | Có thể xác thực bằng cơ chế của thiết bị, giảm việc gõ/nhớ mật khẩu và chống phishing theo thiết kế | Phải xử lý thiết bị chưa hỗ trợ/sẵn sàng, tài khoản chưa tạo passkey, khôi phục và đăng nhập trên thiết bị khác |
| **Email + mật khẩu** | Quen thuộc, có thể hỗ trợ nhiều nền tảng | Nhập liệu, quên mật khẩu, nguy cơ dùng lại mật khẩu, cần quản lý phiên và chống tấn công |
| **Liên kết/mã gửi qua email** | Có thể bỏ bước ghi nhớ mật khẩu | Người dùng phải mở email, chờ thư, đối mặt liên kết hết hạn và thao tác chuyển ứng dụng |
| **Đăng nhập qua nhà cung cấp danh tính** | Có thể tận dụng tài khoản sẵn có và giảm số trường nhập | Cần xử lý chuyển hướng, hủy thao tác, liên kết tài khoản và khác biệt phương thức trên từng OS |
| **Mã một lần qua SMS** | Có thể phù hợp khi số điện thoại là định danh | Phụ thuộc sóng và tin nhắn, đổi số/SIM; SMS có rủi ro bảo mật và không phù hợp mọi mức bảo đảm |

Không mặc định passkey, mạng xã hội hay SMS là “tốt nhất” cho mọi ứng dụng. Hãy cân bằng **đối tượng người dùng, mức độ nhạy cảm, khả năng khôi phục và hỗ trợ của thiết bị**. Nếu sản phẩm cung cấp nhiều phương thức, mô tả rõ cách người dùng đăng nhập lại vào **cùng một tài khoản**.

### 4.2. Hệ điều hành giúp giảm nhập liệu, nhưng không thay logic xác thực

**Trên Android:**

- Có thể tìm hiểu **Credential Manager** để hỗ trợ những phương thức đăng nhập tương thích như passkey, mật khẩu và lựa chọn danh tính theo khả năng tích hợp.
- Sử dụng các thuộc tính kiểu đầu vào, hỗ trợ Autofill và bàn phím phù hợp. Không chặn chức năng dán mật khẩu từ trình quản lý mật khẩu.
- Với luồng mở ứng dụng từ liên kết, kiểm tra App Links và trạng thái điều hướng, kể cả khi ứng dụng được mở từ trạng thái chưa chạy.

**Trên iOS:**

- Có thể sử dụng **AuthenticationServices** và khả năng hệ thống dành cho passkey, tự điền thông tin đăng nhập và các cách đăng nhập được hỗ trợ.
- Cấu hình trường nhập phù hợp để bàn phím và cơ chế tự điền hỗ trợ người dùng. Tránh dùng bàn phím tùy biến làm hỏng trải nghiệm tự điền.
- Xử lý Universal Links và việc quay lại ứng dụng sau khi mở email hoặc trình duyệt.

**Với Flutter, React Native, KMP hoặc .NET MAUI:** UI và logic có thể được chia sẻ một phần hoặc nhiều phần, nhưng **tích hợp thông tin đăng nhập hệ thống, chuyển hướng, vòng đời, keychain/keystore và kiểm tra liên kết** phải được thử trên cả Android/iOS. Sự hiện diện của plugin không chứng minh mọi trường hợp đã hoạt động đúng.

### 4.3. Cho phép nhập sai và quay lại mà không bắt đầu từ đầu

Một mẫu luồng hợp lý khi dùng email và mật khẩu:

1. Người dùng nhập email, chọn **Tiếp tục** hoặc hoàn thành biểu mẫu rõ ràng.
2. Ứng dụng xác thực định dạng ở phía giao diện; máy chủ vẫn phải kiểm tra dữ liệu và quyền truy cập.
3. Khi đăng nhập không thành công, giữ lại email đã nhập, chỉ đặt lại trường nhạy cảm khi phù hợp chính sách bảo mật.
4. Đưa ra hành động **Thử lại**, **Quên mật khẩu?**, hoặc **Dùng cách đăng nhập khác** nếu được hỗ trợ.
5. Khi mã hoặc liên kết hết hạn, giải thích và cung cấp cách gửi lại có giới hạn, tránh vòng lặp vô tận.

**Thông báo lỗi cần vừa hữu ích vừa an toàn:** Đối với màn hình đăng nhập/khôi phục tài khoản công khai, tránh tiết lộ không cần thiết việc một email đã tồn tại hay chưa. Có thể đưa thông điệp trung tính như “Nếu địa chỉ hợp lệ cho yêu cầu này, chúng tôi sẽ gửi hướng dẫn”. Sau khi đã xác thực và xác định ngữ cảnh, thông báo có thể cụ thể hơn.

### 4.4. Khôi phục tài khoản là một phần của UX, không phải tính năng phụ

Một hệ thống chỉ tối ưu đăng ký nhưng không xử lý mất thiết bị, hết phiên, mất quyền truy cập email hay đổi số điện thoại sẽ tạo ma sát lớn sau này. Tối thiểu cần làm rõ:

- Người dùng khôi phục bằng gì nếu mất phương thức chính?
- Khi chuyển thiết bị, dữ liệu nào tiếp tục được đồng bộ? Dữ liệu nào còn cục bộ?
- Có cơ chế đặt lại mật khẩu, đăng nhập bằng phương thức khác hoặc liên hệ hỗ trợ không?
- Khi tài khoản liên kết nhiều nhà cung cấp đăng nhập, cách liên kết có kiểm tra quyền sở hữu phù hợp không?
- Phiên hết hạn có buộc người dùng mất biểu mẫu đang nhập không?

**Không dùng email trùng nhau làm bằng chứng đủ để tự động gộp hai tài khoản** từ các nhà cung cấp danh tính khác nhau. Việc liên kết cần quy trình bảo đảm quyền kiểm soát hai tài khoản theo chính sách hệ thống.

## 5. Đưa người dùng đến giá trị đầu tiên

### 5.1. “Làm trước, dạy sau” khi phù hợp

Thay vì chiếu một chuỗi giới thiệu dài, cho phép người dùng bắt đầu bằng **một hành động nhỏ, có thể hoàn tất**.

Ví dụ với ứng dụng quản lý công việc:

1. Màn hình mở đầu có nút **“Tạo công việc đầu tiên”**.
2. Biểu mẫu chỉ gồm **Tên công việc** và một nút **“Lưu công việc”**; hạn hoàn thành, nhãn và người nhận có thể thiết lập sau.
3. Sau khi lưu, hiển thị công việc trong danh sách cùng xác nhận **“Đã lưu trên thiết bị”** hoặc **“Đã đồng bộ”** đúng theo trạng thái thực.
4. Người dùng có thể sửa hoặc đánh dấu hoàn tất.
5. Sau khi thấy kết quả, gợi ý **“Đăng nhập để giữ công việc khi đổi máy”** và mô tả rõ cách đồng bộ.

Với sản phẩm cần đăng nhập trước, vẫn áp dụng nguyên tắc tương tự: **một lời giải thích ngắn → phương thức đăng nhập thuận tiện → hành động cốt lõi → xác nhận kết quả**. Không bắt người dùng hoàn thiện hồ sơ mới được làm thao tác đầu tiên nếu hồ sơ chưa cần.

### 5.2. Thiết kế “khoảnh khắc có giá trị” có thể kiểm chứng

Một sự kiện activation nên thỏa ba điều kiện:

1. **Mang giá trị thật:** người dùng đã giải quyết một bước quan trọng trong mục tiêu.
2. **Có thể quan sát đáng tin cậy:** hệ thống xác nhận hành động đã lưu/hoàn tất, không chỉ ghi nhận nút được nhấn.
3. **Không dễ bị thổi phồng:** sự kiện xem màn hình, tạo dữ liệu mẫu tự động hoặc thao tác phát sinh do hệ thống không được đếm như giá trị người dùng tự tạo.

Ví dụ:

| Sản phẩm | Sự kiện quá yếu | Sự kiện phản ánh giá trị tốt hơn |
| --- | --- | --- |
| Danh sách công việc | Mở trang danh sách | Tạo và lưu được công việc có thể mở lại |
| Ứng dụng học ngoại ngữ | Xem màn hình bài học | Hoàn thành bài luyện tập và nhận phản hồi |
| Ghi chú ngoại tuyến | Bấm nút Thêm | Lưu ghi chú và đọc lại nội dung thành công |
| Theo dõi chi tiêu | Xem màn hình biểu đồ | Lưu khoản chi và thấy khoản đó trong tổng hợp |

Định nghĩa sự kiện phải nhất quán giữa Android và iOS, kể cả nếu hai nền tảng dùng UI khác nhau.

### 5.3. Gợi ý hướng dẫn tại đúng thời điểm

Có thể dùng một lời nhắc ngắn khi người dùng đến chức năng mới:

- Lần đầu chạm nút quét: **“Đưa mã vào khung để quét”**.
- Lần đầu tạo nhắc việc: **“Bật thông báo để nhận lời nhắc đúng thời điểm thiết bị cho phép”**.
- Lần đầu dùng đồng bộ: **“Cần tài khoản để lưu công việc trên các thiết bị”**.

Tránh lớp phủ che toàn màn hình, chuỗi tooltip liên tục hoặc giới thiệu trước những chức năng chưa dùng. Hướng dẫn phải dễ bỏ qua và luôn có đường quay lại nhiệm vụ chính.

## 6. Ma sát đặc thù trên điện thoại: vòng đời, mạng, quyền và thiết bị

### 6.1. Người dùng có thể rời ứng dụng giữa chừng

Các tình huống thường gặp:

- Người dùng nhận mã qua email/SMS, chuyển sang ứng dụng khác, rồi quay lại.
- Hệ điều hành dừng hoặc tạo lại màn hình do thiếu bộ nhớ, đổi cấu hình hoặc trạng thái ứng dụng.
- Đăng nhập qua nhà cung cấp bên ngoài mở trình duyệt hệ thống rồi chuyển về ứng dụng.
- Thiết bị mất mạng giữa lúc gửi biểu mẫu; người dùng bấm Lưu nhiều lần.

Thiết kế cần duy trì **trạng thái chưa nhạy cảm** để phục hồi biểu mẫu khi có thể, đồng thời xác minh lại trạng thái phiên từ nguồn tin cậy. Không để mật khẩu, mã OTP, access token hoặc dữ liệu định danh nhạy cảm bị ghi vào log phân tích, bản sao màn hình không được bảo vệ hay trạng thái khôi phục thông thường.

Nếu luồng xác thực qua trình duyệt sử dụng OAuth/OIDC, cần theo thông lệ cho ứng dụng native như **trình duyệt hệ thống và PKCE**, xác minh trạng thái chuyển hướng, chống tái sử dụng mã và áp dụng cấu hình nhà cung cấp phù hợp. Không tự viết một giao thức xác thực chỉ để giảm một bước thao tác.

### 6.2. Không xin quyền khi chưa có ngữ cảnh

| Quyền hoặc truy cập | Thời điểm đề nghị thích hợp | Cách xử lý khi bị từ chối |
| --- | --- | --- |
| Camera | Khi người dùng chọn chụp/quét | Cho nhập thủ công hoặc chọn cách khác nếu nghiệp vụ cho phép |
| Thông báo | Khi người dùng bật nhắc việc/cảnh báo | Giữ chức năng chính, chỉ rõ nhắc trên thiết bị đã tắt |
| Vị trí | Khi người dùng yêu cầu tác vụ cần vị trí | Giải thích mục đích; cho nhập địa điểm thủ công nếu khả thi |
| Ảnh/thư viện | Khi chọn tệp/ảnh | Ưu tiên bộ chọn ảnh của hệ thống khi có thể, tránh quyền truy cập rộng không cần thiết |
| Sinh trắc học/đăng nhập hệ thống | Khi người dùng chọn dùng phương thức này | Cung cấp phương thức thay thế và hỗ trợ hủy thao tác |

Đừng hiển thị “Ứng dụng yêu cầu toàn bộ quyền để hoạt động” nếu không đúng. Quyền được cấp một lần cũng có thể bị thu hồi trong cài đặt; ứng dụng phải xử lý lúc gọi API, thay vì chỉ dựa vào giả định từ màn hình onboarding.

### 6.3. Offline-first có thể rút ngắn thời gian nhận giá trị

Trong ứng dụng cho phép thao tác cục bộ, lưu được một bản nháp khi không có mạng thường tốt hơn chặn người dùng ở màn hình **“Không có kết nối – Thử lại”**.

Cần tách các trạng thái:

~~~text
draft_local          → Đã lưu trên thiết bị
pending_sync         → Đang chờ đồng bộ
syncing              → Đang đồng bộ
synced               → Đã đồng bộ
sync_failed_retryable→ Đồng bộ chưa thành công; thử lại
conflict             → Cần giải quyết dữ liệu thay đổi ở nơi khác
~~~

Các trạng thái trên là **mô hình minh họa**, không phải tên API mặc định. Khi người dùng tạo dữ liệu trước đăng nhập, quá trình gắn dữ liệu cục bộ với tài khoản phải được thiết kế tường minh:

- Cần xác minh người dùng thật sự đăng nhập vào tài khoản mong muốn.
- Tránh gắn nhầm dữ liệu cục bộ của người dùng trước vào tài khoản của người khác trên thiết bị dùng chung.
- Xử lý tình huống dữ liệu đã có trên máy chủ, xung đột hoặc gửi lại cùng một thao tác.
- Không xóa bản nháp cục bộ ngay khi người dùng bấm Đăng nhập; chỉ chuyển/xóa theo quy trình an toàn sau khi xác nhận kết quả.

Trên Android và iOS, công việc nền bị chi phối bởi chính sách hệ thống. **Không hứa đồng bộ vào đúng một thời điểm chỉ vì đã dùng thư viện đa nền tảng.** Luồng UX nên cho phép người dùng mở ứng dụng, xem trạng thái và chủ động thử lại khi cần.

### 6.4. Bảo vệ phiên đăng nhập và dữ liệu

Để ít phải đăng nhập lại, ứng dụng có thể duy trì phiên theo chính sách bảo mật của sản phẩm. Điều đó **không đồng nghĩa lưu mật khẩu hoặc token vào bộ nhớ tùy tiện**.

- Dùng cơ chế bảo vệ thông tin bí mật phù hợp trên thiết bị, chẳng hạn Android Keystore/hệ thống lưu trữ được bảo vệ dựa trên nền tảng và iOS Keychain, theo kiến trúc bảo mật thực tế.
- Thiết kế vòng đời token/phiên, thu hồi và làm mới theo máy chủ. Token hết hạn phải có cách tiếp tục hợp lý, không xóa dữ liệu đang soạn.
- Khi có thay đổi nhạy cảm (chẳng hạn thay đổi thông tin bảo mật, chuyển tiền), có thể yêu cầu **xác thực tăng cường** tại đúng thời điểm.
- Bảo vệ API bằng kiểm soát xác thực và phân quyền tại máy chủ. Che nút trong giao diện không phải là cơ chế phân quyền.

Việc bỏ qua kiểm soát bảo mật để tăng tỷ lệ đăng ký có thể dẫn tới mất tài khoản và giảm niềm tin lâu dài.

## 7. Khả năng tiếp cận và các chi tiết giao diện giảm ma sát

**Bố cục và thao tác:**

- Có một hành động chính dễ nhận diện; giữ các lựa chọn đăng nhập khác đủ rõ để không tạo bẫy.
- Dùng nhãn trường **luôn có thể hiểu**, không chỉ dựa vào placeholder biến mất khi gõ.
- Cho phép bàn phím hoàn thành đúng tác vụ, điều hướng giữa các trường; không để bàn phím che nút xác nhận.
- Phản hồi khi gửi: trạng thái chờ, tránh gửi hai lần, cách hủy nếu hợp lý; không để spinner vô hạn.
- Tôn trọng kích cỡ chữ lớn, vùng an toàn, hướng màn hình nếu sản phẩm hỗ trợ, và vùng chạm đủ rộng.

**Hỗ trợ công nghệ trợ năng:**

- Các ô nhập và nút phải có tên/nhãn có nghĩa với **TalkBack** (Android) và **VoiceOver** (iOS).
- Khi xác thực lỗi, thông báo cần được công bố để người dùng dùng trình đọc màn hình nhận biết; liên kết đúng với trường sai.
- Không bắt buộc nhận diện mẫu hình, ghi nhớ ký tự bất thường hoặc thao tác kéo thả phức tạp như **cách duy nhất** để đăng nhập. Cung cấp phương án đáp ứng yêu cầu khả năng tiếp cận và an toàn.
- Hỗ trợ trình quản lý mật khẩu, chức năng dán và tự điền; không tạo trở ngại vô ích cho người dùng có nhu cầu hỗ trợ nhận thức.

**Ví dụ lỗi xác thực biểu mẫu:**

~~~text
Email
[nguyenvana@example.com]
Vui lòng kiểm tra định dạng email.

Mật khẩu
[●●●●●●●●] [Hiện]

[Đăng nhập]

Quên mật khẩu?    Dùng phương thức khác
~~~

Thông điệp “Vui lòng kiểm tra định dạng email” có thể xuất hiện ngay khi trường mất focus hoặc khi gửi; đừng báo lỗi từ ký tự đầu tiên lúc người dùng chưa gõ xong. Khi đang chờ máy chủ, giữ trạng thái rõ ràng và không xóa các trường không cần thiết.

## 8. Đo lường phễu thay vì đoán từ cảm giác

### 8.1. Một phễu ví dụ

Giả sử trong một nhóm 1.000 người dùng mới (số liệu **giả định để học cách tính**, mỗi người chỉ được đếm một lần trong khoảng quan sát xác định), sản phẩm bắt buộc đăng ký trước khi dùng:

| Mốc | Người đạt mốc | Chuyển đổi từ mốc trước | Tỷ lệ trên tổng người mới |
| --- | ---: | ---: | ---: |
| Mở ứng dụng lần đầu | 1.000 | — | 100% |
| Bắt đầu đăng ký | 800 | 800 / 1.000 = 80% | 80% |
| Gửi biểu mẫu hợp lệ | 680 | 680 / 800 = 85% | 68% |
| Xác thực/đăng ký thành công | 620 | 620 / 680 ≈ 91,2% | 62% |
| Hoàn thành hành động giá trị đầu tiên | 410 | 410 / 620 ≈ 66,1% | 41% |

Ở đây, **tỷ lệ kích hoạt tổng là 41%**, không phải 66,1%; 66,1% chỉ là chuyển đổi của bước cuối trong phễu đã chọn. Bước cuối thất thoát 210 người trong số 620 người đã có tài khoản, nên có lý do để xem lại **hành động cốt lõi sau đăng ký**, ngoài việc tối ưu màn hình đăng ký.

Tuy vậy, không được kết luận 210 người thất thoát **vì** màn hình nào khi chỉ có thống kê tổng hợp. Cần xem dữ liệu phân nhóm, lỗi kỹ thuật, tốc độ mạng, phân tích tác vụ hoặc nghiên cứu người dùng.

**Lưu ý:** Với chế độ khách, hành trình có thể đạt giá trị đầu tiên **trước** đăng ký. Khi đó không ép mọi người vào cùng phễu tuyến tính; tạo các nhánh có mẫu số phù hợp: *khách đạt giá trị*, *khách chuyển thành tài khoản*, *người bắt đầu bằng đăng nhập*, v.v.

### 8.2. Định nghĩa sự kiện nhất quán

| Sự kiện gợi ý | Khi nào ghi nhận? | Điều cần tránh |
| --- | --- | --- |
| first_open | Lần mở đầu theo quy tắc định danh thiết bị/cài đặt đã chọn | Đếm mỗi lần khởi động là người dùng mới |
| onboarding_started | Người dùng bắt đầu quy trình giới thiệu/đăng ký | Đếm lượt render màn hình lặp lại |
| auth_method_selected | Người dùng chủ động chọn phương thức | Suy đoán ý định từ nút hiển thị |
| auth_completed | Phiên đã được xác nhận hợp lệ | Ghi nhận chỉ vì đã bấm nút Đăng nhập |
| core_action_started | Người dùng bắt đầu thao tác chính | Nhầm “bắt đầu” với “hoàn tất” |
| first_value_completed | Hành động cốt lõi đã tạo kết quả có thể kiểm chứng | Ghi sự kiện do dữ liệu mẫu tự tạo |
| sync_completed | Máy chủ/thiết bị xác nhận đồng bộ theo thiết kế | Gắn nhãn thành công chỉ vì đã có yêu cầu gửi |
| auth_recovery_started/completed | Người dùng bắt đầu/hoàn tất khôi phục | Thu thập token, mã OTP hoặc nội dung bí mật |

Các sự kiện phải có **đặc tả chung cho Android và iOS** và được kiểm tra dưới các trạng thái offline, thao tác lặp, tái cài đặt và ứng dụng khởi động lại. Cần thống nhất cách đếm một người dùng/thiết bị/tài khoản trong phạm vi đo; không giả định có thể ghép hoàn hảo mọi thiết bị mà không ảnh hưởng quyền riêng tư.

Ví dụ nội dung sự kiện phân tích **không chứa thông tin đăng nhập**:

~~~json
{
  "event": "first_value_completed",
  "platform": "android",
  "feature": "create_task",
  "entry_path": "guest",
  "session_step": 4,
  "result": "saved_locally",
  "event_version": 1
}
~~~

Các giá trị chỉ mang tính minh họa. Nếu phải liên kết sự kiện với phiên/người dùng, dùng định danh phân tích phù hợp chính sách quyền riêng tư; **không gửi email, số điện thoại, mật khẩu, OTP, access token hay nội dung công việc** vào nhật ký phân tích. Sự đồng ý cho theo dõi và yêu cầu pháp lý có thể khác nhau giữa thị trường và loại dữ liệu.

### 8.3. Chỉ số cần đọc cùng nhau

- **Tỷ lệ đăng ký/đăng nhập hoàn tất:** số người thành công trên số người bắt đầu quy trình tương ứng.
- **Tỷ lệ kích hoạt:** số người đạt giá trị đầu tiên trên nhóm người dùng mới theo quy tắc đã định nghĩa, trong cửa sổ quan sát cụ thể.
- **TTFV:** thời gian đến giá trị đầu tiên; báo cáo cùng tỷ lệ hoàn tất và phân vị/trung vị phù hợp.
- **Tỷ lệ lỗi theo bước:** ví dụ mã hết hạn, chuyển hướng hỏng, mất kết nối, xác thực thất bại.
- **Tỷ lệ khôi phục thành công:** số người lấy lại được quyền truy cập trên nhóm bắt đầu khôi phục.
- **Giữ chân D1/D7:** trong sản phẩm có định nghĩa hoạt động phù hợp, bao nhiêu người quay lại sau 1 hoặc 7 ngày.
- **Chỉ số bảo vệ (guardrails):** tấn công tài khoản, gian lận, tỷ lệ lỗi, crash, mất dữ liệu, khiếu nại về quyền và truy cập.

Không dùng duy nhất “số tài khoản được tạo” để đánh giá thành công onboarding.

## 9. Kiểm thử thay đổi bằng giả thuyết có thể bác bỏ

Ví dụ một giả thuyết:

> Nếu cho phép tạo một công việc và nhìn thấy kết quả trước khi đăng nhập, tỷ lệ người mới hoàn thành giá trị đầu tiên trong phiên đầu sẽ tăng; tuy nhiên cần theo dõi dữ liệu khách bị mất và khả năng chuyển sang tài khoản.

Thiết kế thử nghiệm:

1. **Đối chứng A:** yêu cầu đăng nhập rồi mới tạo công việc.
2. **Biến thể B:** cho tạo công việc cục bộ trước, đăng nhập khi muốn đồng bộ.
3. **Phân nhóm:** phân bổ người dùng đủ điều kiện ngẫu nhiên, bảo đảm họ thấy cùng biến thể trong suốt thời gian quan sát; phân tích Android/iOS và nguồn người dùng riêng khi cần.
4. **Chỉ số chính:** tỷ lệ đạt first_value_completed trong phiên đầu hoặc cửa sổ đã định nghĩa.
5. **Chỉ số bảo vệ:** mất dữ liệu khách, lỗi chuyển tài khoản, đăng nhập thành công, tỷ lệ đồng bộ, khiếu nại, bảo mật.
6. **Quyết định:** dựa trên dữ liệu đủ tin cậy và tiêu chí đã đặt trước, không kết luận chỉ vì một tỷ lệ có vẻ tăng sau vài người dùng.

**Không thí nghiệm bằng cách loại bỏ xác thực bắt buộc** ở nghiệp vụ nhạy cảm hoặc hạ chuẩn an toàn. Cũng không gộp dữ liệu Android/iOS rồi bỏ qua khả năng một thay đổi cải thiện nền tảng này nhưng làm xấu nền tảng kia.

## 10. Tình huống triển khai đầy đủ: tạo ghi chú đầu tiên

**Bài toán:** Ứng dụng ghi chú phục vụ người dùng cá nhân trên Android và iOS, muốn người mới thấy lợi ích trong lần mở đầu. Đội phát triển có thể dùng Flutter/React Native để chia sẻ UI hoặc dùng giao diện native; có chức năng đồng bộ tùy chọn sau đăng nhập. Dữ liệu ở chế độ khách nằm cục bộ và có nguy cơ mất khi xóa ứng dụng/chuyển thiết bị.

### 10.1. Thiết kế luồng

~~~mermaid
stateDiagram-v2
    [*] --> Welcome
    Welcome --> Editing: Tạo ghi chú
    Welcome --> SignIn: Đăng nhập
    Editing --> LocalSaved: Lưu hợp lệ
    Editing --> Editing: Lỗi nhập hoặc sửa nội dung
    LocalSaved --> ValueShown: Ghi chú mở lại được
    ValueShown --> SignIn: Bật sao lưu/đồng bộ
    ValueShown --> Editing: Tạo ghi chú khác
    SignIn --> SessionReady: Xác thực hợp lệ
    SignIn --> SignIn: Sai thông tin, thử lại
    SignIn --> Welcome: Hủy / quay lại
    SessionReady --> MergeReview: Có ghi chú cục bộ
    MergeReview --> Synced: Gắn dữ liệu và xác nhận đồng bộ
    Synced --> [*]
~~~

Luồng trên chỉ mô tả **trạng thái UX**. Trong sản phẩm thực tế, hủy đăng nhập nên đưa người dùng về đúng màn hình/nội dung trước đó; không tự xóa dữ liệu khách. Thao tác gắn dữ liệu cục bộ phải có quy tắc xử lý trùng/xung đột và xác minh tài khoản nhận dữ liệu.

### 10.2. Những tình huống phải thiết kế trước

| Tình huống | Phản hồi phù hợp |
| --- | --- |
| Mất mạng trước khi lưu ghi chú | Cho lưu cục bộ; ghi rõ chưa đồng bộ nếu phù hợp |
| Mất mạng trong lúc đăng nhập | Giữ bản nháp, thông báo không thể xác thực khi offline, cho thử lại |
| Chuyển sang email để lấy liên kết đăng nhập | Giữ trạng thái an toàn; quay về đúng luồng, xử lý liên kết hết hạn |
| Người dùng từ chối thông báo | Vẫn viết và lưu ghi chú bình thường |
| Người dùng dùng hai tài khoản trên cùng máy | Không âm thầm chuyển dữ liệu của tài khoản A sang B |
| Bấm Lưu nhiều lần | Chặn thao tác lặp ở UI và dùng cách xử lý dữ liệu chống tạo bản ghi trùng |
| Ứng dụng bị hệ thống kết thúc | Phục hồi nội dung đã lưu cục bộ, không khẳng định tác vụ đồng bộ đã thành công |
| Dùng trình đọc màn hình | Nút và trường có nhãn rõ ràng, thông báo trạng thái đọc được |

### 10.3. Kịch bản nghiệm thu tối thiểu

**Given** người dùng mở ứng dụng lần đầu và chưa đăng nhập, **When** họ tạo một ghi chú hợp lệ rồi bấm Lưu, **Then** ghi chú được lưu trên thiết bị, xuất hiện trong danh sách và có thể mở lại sau khi đóng/mở ứng dụng.

**Given** người dùng đã lưu một ghi chú ở chế độ khách, **When** họ bắt đầu đăng nhập nhưng hủy hoặc mất mạng, **Then** ghi chú vẫn còn; ứng dụng không tuyên bố đã đồng bộ.

**Given** người dùng đã đăng nhập và yêu cầu sao lưu, **When** máy chủ xác nhận dữ liệu đã được đồng bộ, **Then** nhãn trạng thái mới đổi thành **“Đã đồng bộ”**. Nếu chưa xác nhận, tiếp tục thông báo **“Đang chờ đồng bộ”** hoặc lỗi tương ứng.

**Given** người dùng kích hoạt VoiceOver/TalkBack và tăng cỡ chữ, **When** họ đi qua màn hình tạo ghi chú/đăng nhập, **Then** vẫn tìm được và thực hiện các hành động chính, nhận được thông báo lỗi và không bị kẹt focus.

## 11. Những sai lầm thường gặp

**1. Đếm thành công đăng ký là activation.** Tài khoản được tạo nhưng chưa dùng chức năng chưa cho thấy sản phẩm mang lại giá trị. Hãy đo hành động cốt lõi đã hoàn tất.

**2. Bắt tạo hồ sơ đầy đủ trước khi thử chức năng.** Chỉ yêu cầu thông tin liên quan đến tác vụ đang thực hiện; phần khác có thể thu thập sau nếu cần.

**3. Bỏ hết bước xác thực để tăng chuyển đổi.** Giảm bước không phải là bỏ an toàn. Với dữ liệu nhạy cảm, xác thực là điều kiện cần; có thể giảm ma sát bằng tự điền, passkey, hướng dẫn rõ và phục hồi trạng thái.

**4. Xin mọi quyền ngay khi mở ứng dụng.** Người dùng chưa hiểu lý do, dễ từ chối. Hãy xin quyền theo ngữ cảnh tính năng và xử lý trường hợp không cấp quyền.

**5. Quên trường hợp đổi ứng dụng để lấy mã.** Nếu quay về làm mất biểu mẫu hoặc không xử lý liên kết, luồng đăng nhập gặp sự cố dù giao diện đẹp.

**6. Ghi “Đã lưu” khi dữ liệu chưa bền vững hoặc “Đã đồng bộ” khi chỉ mới gửi yêu cầu.** Trạng thái phải phản ánh điểm xác nhận kỹ thuật phù hợp, đặc biệt khi offline.

**7. Tự gộp tài khoản hoặc dữ liệu khách chỉ dựa trên email.** Gộp dữ liệu liên quan quyền sở hữu và riêng tư; phải có xác minh và quy tắc rõ.

**8. Chỉ kiểm thử trên một hệ điều hành vì dùng chung code.** Bàn phím, autofill, trình quản lý thông tin đăng nhập, liên kết mở ứng dụng, khôi phục phiên và quyền truy cập vẫn khác Android/iOS.

## 12. Bài tập thực hành và tự đối chiếu

**Đề bài:** Một ứng dụng quản lý việc nhà chạy trên Android và iOS hiện có luồng: mở app → xem bốn màn hình giới thiệu → nhập họ tên, email, ngày sinh, mật khẩu → xác minh email → xin quyền thông báo và ảnh → chọn ảnh đại diện → màn hình trống “Bắt đầu”.

Theo khảo sát, người dùng tải ứng dụng chủ yếu để **tạo một việc nhà và đặt ngày nhắc**. Ứng dụng có thể lưu tác vụ cục bộ; đồng bộ qua tài khoản là tùy chọn. Nhóm có 2 lập trình viên mobile và 1 người thiết kế UX.

Hãy thực hiện:

1. Vẽ luồng mới đưa người dùng đến việc nhà đầu tiên, chỉ rõ thời điểm hỏi đăng nhập và xin quyền thông báo.
2. Liệt kê ít nhất ba dữ liệu có thể hỏi sau và giải thích tại sao.
3. Định nghĩa sự kiện **first_value_completed** bằng điều kiện có thể kiểm chứng. Trường hợp người dùng không cấp quyền thông báo có được coi là đạt giá trị đầu tiên không?
4. Nêu năm ca kiểm thử trên Android/iOS liên quan đến mất mạng, vòng đời, quyền, khả năng tiếp cận và đăng nhập.
5. Đề xuất một giả thuyết A/B, chỉ số chính và ít nhất hai chỉ số bảo vệ.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Luồng gợi ý:** mở app → “Tạo việc nhà” → nhập tên việc và ngày nhắc → lưu cục bộ → hiển thị việc trong danh sách → giải thích lợi ích nhắc đúng thời điểm và đề nghị bật thông báo khi người dùng chọn dùng nhắc → đề xuất đăng nhập để đồng bộ sau khi đã thấy việc được lưu. Nếu người dùng không cấp quyền thông báo, phải phản ánh rõ “chưa bật nhắc qua thông báo”.

**Có thể hỏi sau:** họ tên (chưa dùng trong việc nhà cá nhân), ngày sinh (không phục vụ tác vụ chính), ảnh đại diện (chưa cần giao tiếp nhóm), email/mật khẩu nếu chế độ khách được cho phép và người dùng chưa muốn đồng bộ.

**Định nghĩa activation:** sự kiện xảy ra khi người dùng tự tạo một việc nhà hợp lệ, dữ liệu đã được lưu bền vững và có thể mở lại. Nếu người dùng đặt ngày nhắc nhưng từ chối thông báo, vẫn có thể đạt **giá trị “tạo và quản lý việc”**; riêng giá trị “nhận nhắc bằng thông báo” thì chưa đạt. Hai giá trị nên đo bằng hai sự kiện khác nhau.

**Kiểm thử:** mất mạng khi lưu; đóng/mở app mà việc vẫn còn; từ chối/rút quyền thông báo; cỡ chữ lớn với TalkBack/VoiceOver; chuyển app khi xác thực và quay lại; đăng nhập tài khoản khác không làm lộ dữ liệu khách; đồng bộ lỗi không báo thành công.

**Thử nghiệm:** A là luồng cũ, B là luồng tạo việc trước khi đăng nhập; chỉ số chính là tỷ lệ người mới lưu và mở lại việc đầu tiên trong phiên đầu. Guardrails gồm tỷ lệ mất dữ liệu, lỗi đồng bộ, tỷ lệ đăng nhập/khôi phục và khiếu nại về nhắc việc. Không bỏ qua các kiểm tra bảo mật khi thiết kế thử nghiệm.

</details>

## 13. Checklist sử dụng trong dự án

- [ ] Xác định một hành vi cụ thể chứng minh người dùng đã nhận giá trị đầu tiên.
- [ ] Phân biệt bước **bắt buộc vì nghiệp vụ/bảo mật** và bước có thể trì hoãn.
- [ ] Màn hình đầu có thông điệp lợi ích và một hành động chính dễ hiểu.
- [ ] Form tối giản, có nhãn, nhập liệu/tự điền/phục hồi lỗi tốt.
- [ ] Đăng nhập hỗ trợ phương thức phù hợp, khôi phục tài khoản và lỗi trung tính an toàn.
- [ ] Sau khi đạt giá trị, giải thích lợi ích tạo tài khoản/đồng bộ đúng thời điểm.
- [ ] Xin quyền theo ngữ cảnh; ứng dụng có phản hồi khi người dùng từ chối.
- [ ] Phân biệt lưu cục bộ, đang chờ đồng bộ và đồng bộ thành công.
- [ ] Kiểm thử bàn phím, deep link, vòng đời, accessibility và quyền **trên cả Android/iOS**.
- [ ] Đo activation, TTFV, chuyển đổi từng bước, giữ chân và chỉ số bảo vệ.
- [ ] Không đưa thông tin đăng nhập, dữ liệu riêng tư hay token vào analytics/log.

## Tài liệu tham khảo

Các tài liệu chính thức sau hữu ích để kiểm tra khả năng SDK và các yêu cầu kỹ thuật ở phiên bản đang dùng:

1. [Android Developers — Credential Manager](https://developer.android.com/identity/sign-in/credential-manager).
2. [Apple Developer — AuthenticationServices](https://developer.apple.com/documentation/authenticationservices).
3. [Apple Human Interface Guidelines — Onboarding](https://developer.apple.com/design/human-interface-guidelines/onboarding).
4. [Android Developers — App Links](https://developer.android.com/training/app-links).
5. [Apple Developer — Universal Links](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app).
6. [IETF RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252).
7. [W3C WCAG 2.2 — Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html).
8. [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).
