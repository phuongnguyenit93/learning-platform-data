# Tránh tuyên bố pháp lý không có căn cứ

> **Chương:** Cơ sở xử lý  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và thực hiện quyền của chủ thể dữ liệu đến quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận biết một **tuyên bố pháp lý về xử lý dữ liệu cá nhân** và phân biệt nó với mô tả kỹ thuật, ý định thiết kế, kết quả kiểm thử và quyết định tuân thủ đã được xác minh.
2. Giải thích vì sao **cơ sở xử lý hợp lệ** phải được xác định theo hoạt động, mục đích, đối tượng dữ liệu, phạm vi pháp luật áp dụng và sự kiện thực tế; không thể suy từ việc hệ thống có mã hóa hoặc một ô chọn đồng ý.
3. Phát hiện các câu tuyệt đối hoặc thiếu căn cứ về đồng ý, quyền của chủ thể dữ liệu, ẩn danh, chia sẻ bên thứ ba, lưu giữ/xóa và nghĩa vụ đánh giá tác động.
4. Lập **hồ sơ bằng chứng cho một tuyên bố**: nội dung khẳng định, phạm vi, nguồn yêu cầu, bằng chứng triển khai, người chịu trách nhiệm, giới hạn và thời điểm rà soát.
5. Viết lại phát biểu rủi ro thành thông tin **cụ thể, trung thực, có thể kiểm chứng**, tránh hứa hẹn điều mà hệ thống hoặc tổ chức chưa đáp ứng.
6. Tích hợp bước rà soát tuyên bố pháp lý vào thiết kế sản phẩm, Privacy by Design, thay đổi mục đích và quy trình phát hành.

## 1. Tình huống mở đầu: tính năng đã chạy tốt, nhưng lời giới thiệu chưa chắc đúng

Một nền tảng học trực tuyến chuẩn bị phát hành tính năng gợi ý bài học từ lịch sử tương tác. Nhóm kỹ thuật xác nhận:

- Dữ liệu truyền qua HTTPS.
- Chỉ một số tài khoản nội bộ được phép gọi API phân tích.
- Hệ thống có tùy chọn bật/tắt gợi ý.
- Cơ sở dữ liệu chính có một tác vụ xóa hồ sơ.

Từ những kết quả đó, bản giới thiệu sản phẩm viết:

> “Hệ thống của chúng tôi tuân thủ hoàn toàn mọi quy định về dữ liệu cá nhân. Dữ liệu chỉ được xử lý khi người học đồng ý, luôn được ẩn danh, không bao giờ chia sẻ với bên thứ ba và sẽ bị xóa vĩnh viễn ngay khi đóng tài khoản.”

Đây là chuỗi tuyên bố **chưa được chứng minh**. Mỗi mệnh đề cần kiểm tra riêng:

| Tuyên bố | Điều nhóm kỹ thuật biết | Điều còn phải xác minh |
| --- | --- | --- |
| “Tuân thủ hoàn toàn mọi quy định” | Có HTTPS và phân quyền API | Quy định nào áp dụng? Mọi nghĩa vụ liên quan đã được đánh giá và đáp ứng chưa? |
| “Chỉ xử lý khi đồng ý” | Có nút bật/tắt gợi ý | Các hoạt động khác như đăng nhập, ghi log, cung cấp bài học dựa trên cơ sở nào? Đồng ý được thu thập như thế nào? |
| “Luôn được ẩn danh” | Báo cáo không hiển thị tên | Dữ liệu nguồn, mã tài khoản, IP, cookie, bản ghi sự kiện có thể liên kết đến một cá nhân không? |
| “Không chia sẻ bên thứ ba” | API chính chỉ có nội bộ truy cập | Có nhà cung cấp hosting, gửi email, phân tích, crash reporting hoặc nhà thầu phụ nhận dữ liệu không? |
| “Xóa vĩnh viễn ngay” | Database chính có hàm xóa | Cache, queue, báo cáo, log, backup, dữ liệu đã chuyển cho bên nhận và ngoại lệ lưu giữ được xử lý thế nào? |

**Bài học:** lời hứa trong sản phẩm, hợp đồng, tài liệu nội bộ và chính sách quyền riêng tư cũng là những quyết định có tác động đến con người. Một câu nói sai có thể khiến người dùng hiểu nhầm quyền lựa chọn hoặc phạm vi sử dụng dữ liệu, dù ứng dụng không gặp lỗi bảo mật.

## 2. Tuyên bố pháp lý là gì?

Trong bài này, **tuyên bố pháp lý** là phát biểu khẳng định một hoạt động xử lý, hệ thống, chính sách hoặc tổ chức **được phép**, **bắt buộc**, **đáp ứng**, **miễn trừ** hoặc **không chịu** một yêu cầu pháp lý nào đó.

Ví dụ:

- “Chúng tôi có cơ sở pháp lý để sử dụng lịch sử học tập cho quảng cáo.”
- “Người dùng bắt buộc phải đồng ý với toàn bộ hoạt động phân tích.”
- “Yêu cầu xóa luôn được hoàn thành trong đúng 24 giờ.”
- “Hệ thống không cần đánh giá tác động quyền riêng tư.”
- “Dữ liệu sau khi băm email không còn thuộc phạm vi bảo vệ dữ liệu cá nhân.”

Những phát biểu này không thể được kiểm chứng chỉ bằng việc chạy một bộ test hoặc đọc một đoạn code. Chúng cần **xác định khung pháp lý và điều kiện thực tế**, sau đó đối chiếu với quá trình xử lý đang diễn ra.

### 2.1. Bốn loại phát biểu thường bị đánh đồng

| Loại phát biểu | Ví dụ | Bằng chứng phù hợp |
| --- | --- | --- |
| **Mô tả kỹ thuật** | “API kiểm tra quyền truy cập theo tài khoản.” | Cấu hình, code, kết quả thử nghiệm, log vận hành |
| **Mô tả hoạt động thực tế** | “Hệ thống gửi sự kiện hoàn thành bài học tới dịch vụ phân tích.” | Data flow map, cấu hình SDK, request thực tế, hợp đồng nhà cung cấp |
| **Cam kết vận hành** | “Nhóm vận hành xử lý yêu cầu xóa theo quy trình đã công bố.” | Quy trình, trách nhiệm, SLA nội bộ, hồ sơ thực hiện, xử lý ngoại lệ |
| **Kết luận pháp lý** | “Hoạt động gửi sự kiện đó có cơ sở xử lý hợp lệ trong phạm vi áp dụng.” | Đánh giá quy định hiện hành, hoạt động và mục đích cụ thể, bằng chứng đáp ứng điều kiện, người có thẩm quyền xác nhận |

Các loại bằng chứng có thể hỗ trợ nhau nhưng **không thay thế nhau**. Kết quả kiểm thử mã hóa không đủ để suy ra một hoạt động quảng cáo là hợp pháp; tài liệu pháp lý được soạn tốt cũng không chứng minh rằng SDK đang thực thi đúng lời mô tả.

### 2.2. Đừng biến kỳ vọng thiết kế thành sự thật hiện hành

So sánh:

- **Mục tiêu:** “Nhóm dự kiến chỉ giữ sự kiện thô trong thời hạn được phê duyệt.”
- **Yêu cầu:** “Hệ thống phải xóa sự kiện thô theo lịch đã được xác định.”
- **Triển khai:** “Đã thiết lập retention cho topic A và kho B.”
- **Kiểm chứng:** “Kết quả kiểm tra ngày X xác nhận dữ liệu thử đã được xử lý theo cấu hình tại hai nơi đó.”
- **Kết luận mở rộng:** “Tất cả dữ liệu đã được xóa vĩnh viễn ở mọi nơi.”

Bốn phát biểu đầu có phạm vi rõ; phát biểu cuối **không tự suy ra** từ các bằng chứng trên.

## 3. Điều gì tạo nên một căn cứ đủ vững để phát biểu?

Một khẳng định về quyền riêng tư thường cần được đánh giá theo **năm lớp**.

### Lớp 1 — Khung pháp lý và phạm vi áp dụng

Cần xác định:

- Những quy định nào có thể áp dụng cho hoạt động, tổ chức và cá nhân liên quan?
- Phạm vi lãnh thổ, loại tổ chức, đối tượng dữ liệu và thời điểm áp dụng ra sao?
- Có quy định chuyên ngành, hợp đồng hoặc nghĩa vụ khác liên quan không?
- Có thay đổi luật, văn bản hướng dẫn, cơ chế chuyển tiếp hoặc điều kiện miễn trừ nào cần xem xét không?

Không nên kết luận “luật ở nơi đặt máy chủ là luật duy nhất áp dụng” hay “mọi tổ chức trên toàn thế giới đều phải theo cùng một bộ quy tắc”. **Phạm vi áp dụng là vấn đề phải được xác minh**, không thể suy từ một trường cấu hình vùng triển khai.

### Lớp 2 — Hoạt động xử lý và mục đích cụ thể

Một ứng dụng có thể xử lý dữ liệu cho nhiều mục đích khác nhau: tạo tài khoản, lưu tiến độ, gửi thông báo khóa học, phát hiện truy cập bất thường, phân tích chất lượng nội dung, tạo hồ sơ hành vi và tiếp thị.

Không nên dùng một câu “ứng dụng đã có cơ sở xử lý” để bao phủ toàn bộ các hoạt động. Hãy mô tả:

- **Ai** xử lý và vai trò của các bên theo quy định liên quan?
- **Dữ liệu gì**, từ nguồn nào, liên quan đến ai?
- **Để làm gì**, có cần thiết và tương xứng không?
- **Thao tác nào**: thu thập, lưu, liên kết, suy luận, chia sẻ, lưu giữ hay xóa?
- **Bên nhận nào**, tại những hệ thống và bối cảnh nào?

### Lớp 3 — Cơ sở xử lý và điều kiện kèm theo

Một số hệ thống pháp luật có nhiều cơ sở xử lý khác nhau, chẳng hạn sự đồng ý đáp ứng điều kiện, sự cần thiết để thực hiện hợp đồng, nghĩa vụ pháp lý hoặc những cơ sở khác được quy định cụ thể. Tên gọi, phạm vi và tiêu chuẩn của các cơ sở **không đồng nhất trên mọi quốc gia**.

Cần tránh hai suy diễn:

1. **“Có sự đồng ý là mọi xử lý đều hợp pháp.”** Một sự đồng ý chỉ có ý nghĩa trong phạm vi và điều kiện áp dụng; hoạt động vẫn có thể phải đáp ứng nghĩa vụ khác.
2. **“Không xin đồng ý tức là hoạt động bất hợp pháp.”** Một số hoạt động có thể được xử lý theo cơ sở khác khi pháp luật áp dụng cho phép và điều kiện tương ứng được đáp ứng.

Nếu dữ liệu có tính nhạy cảm hoặc hoạt động có rủi ro đặc biệt, có thể phát sinh **điều kiện bổ sung**. Không được tự suy ra rằng cơ sở xử lý dữ liệu thông thường luôn đủ để xử lý dữ liệu nhạy cảm.

### Lớp 4 — Bằng chứng về thiết kế và vận hành thật

Một đánh giá pháp lý cần dựa trên những gì hệ thống **đang thực hiện**, không chỉ trên sơ đồ mong muốn:

- Biểu mẫu, màn hình thông báo, lựa chọn và lịch sử thay đổi.
- Loại dữ liệu và sự kiện thật sự được ghi nhận.
- API, SDK, log, queue, cache, data warehouse, backup và bản export.
- Cấu hình quyền truy cập, danh sách nhà cung cấp và hợp đồng.
- Thời hạn lưu thực tế và kết quả kiểm thử quy trình sửa/xóa.
- Hồ sơ thực hiện quyền và quy trình xử lý sự cố khi cần.

Một bảng quy định đúng nhưng không phản ánh luồng xử lý đang chạy có thể dẫn đến **kết luận dựa trên tiền đề sai**.

### Lớp 5 — Người thẩm định, giới hạn và thời điểm hiệu lực

Người viết tài liệu kỹ thuật có thể chứng minh hành vi kỹ thuật. Người phụ trách sản phẩm xác nhận mục đích nghiệp vụ. Bộ phận pháp lý/quyền riêng tư có thẩm quyền phù hợp cần đánh giá kết luận pháp lý trong phạm vi nhiệm vụ của tổ chức.

Phát biểu cần có:

- Phạm vi hệ thống, hoạt động và phiên bản áp dụng.
- Kết luận **đã thẩm định**, **đang chờ xác minh** hay **chưa thể khẳng định**.
- Ngày rà soát và điều kiện làm kết luận hết hiệu lực.
- Tài liệu, chứng cứ và các giả định liên quan.

**Không tự bổ sung tên luật, thời hạn pháp lý hoặc ngoại lệ chỉ để câu văn nghe chắc chắn hơn.**

## 4. Ma trận nhận diện các tuyên bố thiếu căn cứ

| Phát biểu dễ gây hiểu nhầm | Thiếu điều gì? | Cách diễn đạt có trách nhiệm hơn |
| --- | --- | --- |
| “Chúng tôi tuân thủ 100% mọi luật bảo vệ dữ liệu.” | Không xác định quy định, phạm vi, chứng cứ và ngày đánh giá | “Các hoạt động xử lý được rà soát theo những yêu cầu áp dụng đã xác định; phạm vi và trạng thái đánh giá được quản trị theo quy trình nội bộ.” Chỉ dùng khi thực sự có quy trình và hồ sơ. |
| “Người dùng đồng ý khi tiếp tục sử dụng dịch vụ.” | Chưa xác định cơ sở xử lý, yêu cầu về cách thể hiện đồng ý và lựa chọn thực chất | “Hoạt động A dựa trên cơ sở đã được đánh giá và được thông báo tại điểm xử lý tương ứng.” Cần mô tả cụ thể sau thẩm định. |
| “Đồng ý một lần là cho phép dùng dữ liệu mãi mãi.” | Bỏ qua mục đích, phạm vi và điều kiện thay đổi/rút lại | “Dữ liệu được xử lý cho những mục đích và điều kiện đã được xác định; thay đổi mục đích phải được đánh giá lại.” |
| “Chỉ lưu mã tài khoản nên dữ liệu đã ẩn danh.” | Chưa đánh giá khả năng liên kết và tái nhận diện | “Định danh trực tiếp đã được thay bằng mã; khả năng nhận diện và biện pháp bảo vệ vẫn được đánh giá theo bối cảnh.” |
| “Hệ thống mã hóa nên hoàn toàn tuân thủ quyền riêng tư.” | Mã hóa không quyết định mục đích, cơ sở, thời hạn hay quyền | “Mã hóa là một biện pháp bảo mật; tính phù hợp của hoạt động xử lý được đánh giá riêng.” |
| “Không chia sẻ dữ liệu cho bất kỳ bên thứ ba nào.” | Chưa kiểm kê hosting, email, analytics, nhà thầu phụ, luồng chuyển dữ liệu | “Danh sách nhóm bên nhận và mục đích chia sẻ được mô tả theo luồng xử lý đã kiểm tra.” |
| “Xóa tài khoản nghĩa là xóa mọi dữ liệu ngay lập tức.” | Chưa xét cache, log, backup, đối tác, ngoại lệ lưu giữ | “Yêu cầu xóa được xử lý theo điều kiện áp dụng; các hệ thống và trường hợp tiếp tục lưu có căn cứ được đánh giá và giải thích phù hợp.” |
| “Chúng tôi không cần đánh giá tác động.” | Thiếu xác định loại xử lý, mức rủi ro, ngưỡng hoặc nghĩa vụ áp dụng | “Nhu cầu và nghĩa vụ đánh giá tác động được xác định đối với hoạt động cụ thể; kết quả cần có hồ sơ chứng minh.” |
| “Thông báo quyền riêng tư có trên website nên đã đủ minh bạch.” | Chưa xét nội dung, thời điểm, kênh và cách người dùng hiểu | “Thông tin được cung cấp tại những điểm tương ứng với hoạt động xử lý, kèm bản mô tả chi tiết được duy trì cập nhật.” |
| “Dữ liệu được giữ theo luật nên có thể dùng vào bất kỳ việc gì.” | Đánh đồng nghĩa vụ lưu giữ với mục đích sử dụng khác | “Dữ liệu được tiếp tục giữ khi có căn cứ, với phạm vi truy cập và mục đích sử dụng phù hợp trong thời gian lưu.” |

Những câu ở cột cuối là **mẫu phương pháp diễn đạt**, không phải mẫu cam kết có thể sao chép ngay vào sản phẩm. Chỉ phát hành khi sự thật vận hành và đánh giá pháp lý tương ứng đã được xác nhận.

## 5. Cơ sở xử lý: tránh khẳng định bằng một nhãn duy nhất

### 5.1. Cơ sở xử lý gắn với từng hoạt động

Hãy xét một nền tảng học:

| Hoạt động | Mục đích nghiệp vụ | Điều phải được đánh giá trước khi tuyên bố cơ sở |
| --- | --- | --- |
| Tạo tài khoản | Cung cấp chức năng đăng nhập | Trường dữ liệu cần thiết, quan hệ dịch vụ, quy định áp dụng, điều kiện liên quan |
| Lưu tiến độ | Người học tiếp tục bài đang học | Mức cần thiết, minh bạch, quyền truy cập, thời gian lưu và cơ sở phù hợp |
| Ghi log bảo mật | Phát hiện truy cập bất thường | Tín hiệu cần thiết, độ nhạy cảm, thời hạn log, quyền, cơ sở xử lý |
| Gửi thông báo khóa học | Cập nhật hoạt động thuộc khóa đã đăng ký | Phân biệt thông báo dịch vụ và thông tin quảng bá; kênh nhận và điều kiện |
| Gợi ý bài học | Cá nhân hóa nội dung học | Dữ liệu hành vi, mức độ suy luận, lựa chọn và cơ sở xử lý cho hoạt động này |
| Quảng cáo đối tác | Tiếp thị sản phẩm khác | Mục đích mới, bên nhận, dữ liệu dùng để phân nhóm, điều kiện riêng cần thẩm định |

Một sản phẩm có thể dùng **các cơ sở hoặc điều kiện xử lý khác nhau** cho các hoạt động khác nhau theo luật liên quan. Không suy rằng mọi xử lý đều phải dựa vào đồng ý; cũng không tự chọn cơ sở khác chỉ vì thu thập sự đồng ý gây bất tiện cho sản phẩm.

### 5.2. Lạm dụng lập luận “cần thiết để cung cấp dịch vụ”

Việc một tính năng xuất hiện trong điều khoản dịch vụ không tự chứng minh mọi dữ liệu dùng cho tính năng đều **cần thiết** theo điều kiện của một cơ sở pháp lý cụ thể.

Ví dụ: để hiển thị bài học, ứng dụng có thể không cần vị trí GPS chính xác. Tuyên bố “GPS bắt buộc để thực hiện hợp đồng” sẽ cần giải thích thuyết phục về sự cần thiết của dữ liệu và điều kiện áp dụng; không thể dựa vào việc trường GPS được đặt là **required** trong giao diện.

Một câu hỏi thiết kế hữu ích: **Nếu bỏ trường dữ liệu này, mục đích cốt lõi còn đạt được bằng cách ít xâm phạm hơn không?**

### 5.3. Đồng ý phải được mô tả theo phạm vi thực tế

Khi hoạt động dựa vào đồng ý, đội sản phẩm cần làm rõ:

- Người dùng được thông báo **mục đích nào**, dữ liệu nào, bên nhận nào, ở thời điểm nào?
- Cách thể hiện ý chí có đáp ứng điều kiện pháp lý áp dụng không?
- Lựa chọn có được tách theo mục đích cần thiết không?
- Trạng thái đồng ý được gắn với phiên bản thông tin/mục đích phù hợp và kiểm chứng ra sao?
- Khi người dùng thay đổi hoặc rút lại, những luồng đang chờ, cache, SDK và bên nhận có phản ánh điều đó không?
- Có ngoại lệ, dữ liệu cần tiếp tục lưu hoặc cơ sở khác cho các hoạt động khác không?

**Một checkbox được tick** chỉ chứng minh một tương tác nếu hệ thống có ghi lại; nó không tự chứng minh việc đồng ý hợp lệ cho mọi hoạt động được viện dẫn.

### 5.4. Các cơ sở khác cũng cần bằng chứng riêng

Nếu lựa chọn một cơ sở không phải đồng ý, phải kiểm tra **điều kiện đặc thù của cơ sở đó trong pháp luật áp dụng**. Không dùng câu mẫu chung như:

- “Mọi xử lý cần cho kinh doanh đều thuộc lợi ích hợp pháp.”
- “Dữ liệu được sử dụng cho vận hành nên luôn được miễn yêu cầu thông báo.”
- “Chúng tôi có hợp đồng với người dùng nên được dùng bất kỳ dữ liệu nào trong hợp đồng.”
- “Có nghĩa vụ giữ một bản ghi thì được dùng bản ghi cho tiếp thị.”

Ngay cả khi hoạt động có cơ sở xử lý hợp lệ, các nguyên tắc về giới hạn mục đích, tối thiểu hóa, minh bạch, bảo mật, thời hạn và quyền liên quan vẫn có thể phải được đáp ứng.

## 6. Nhận diện bằng chứng: từ sơ đồ luật đến dữ liệu thực tế

Một hồ sơ chứng cứ tốt nên gắn **tuyên bố → hoạt động → yêu cầu → cách thực hiện → bằng chứng → người xác nhận**.

### 6.1. Bản đồ chứng cứ

~~~~mermaid
flowchart TD
    A[Tuyên bố dự kiến] --> B[Phạm vi: ai, dữ liệu, hoạt động, quốc gia, thời điểm]
    B --> C[Quy định và điều kiện áp dụng]
    C --> D[Đánh giá mục đích, cơ sở và nghĩa vụ]
    D --> E[Bằng chứng thiết kế và luồng dữ liệu]
    E --> F[Bằng chứng thực thi, kiểm thử và vận hành]
    F --> G{Đủ để xác nhận tuyên bố?}
    G -->|Chưa| H[Thu hẹp lời mô tả, bổ sung kiểm tra hoặc chưa công bố]
    G -->|Đủ theo phạm vi| I[Người có trách nhiệm rà soát và phê duyệt]
    I --> J[Công bố và ghi ngày hiệu lực]
    J --> K[Theo dõi thay đổi và rà soát lại]
    K --> B
~~~~

### 6.2. Danh mục bằng chứng theo từng tuyên bố

| Tuyên bố cần xác minh | Bằng chứng có thể cần | Giới hạn cần nhận biết |
| --- | --- | --- |
| Cơ sở xử lý của mục đích A đã xác định | Danh mục mục đích, đánh giá pháp lý, luồng dữ liệu, tài liệu quyền và điều kiện | Bản đánh giá có thể hết phù hợp khi hoạt động hoặc luật thay đổi |
| Đồng ý được ghi nhận và áp dụng | Màn hình thông báo, log lựa chọn, phiên bản nội dung, kiểm tra đồng bộ trạng thái | Log một lượt bấm không tự chứng minh toàn bộ điều kiện đồng ý |
| Có minh bạch về dữ liệu | Chính sách, thông báo tại điểm thu thập, danh sách SDK/bên nhận, kiểm tra UX | Chính sách có thể không phản ánh đúng luồng vận hành |
| Dữ liệu chỉ chia sẻ theo mục đích | Data flow map, cấu hình tích hợp, hợp đồng, request/test payload, danh sách bên nhận | Nhà cung cấp có thể dùng subprocessor hoặc SDK tự gửi trường bổ sung |
| Dữ liệu được xóa theo quy trình | Lịch lưu, job xóa, kiểm tra cache/queue/log/backup, kết quả xử lý quyền | Thử xóa database chính không chứng minh mọi bản sao đã hết |
| Dữ liệu được ẩn danh cho báo cáo | Phương pháp xử lý, đánh giá khả năng tái nhận diện theo bối cảnh, kiểm tra nhóm nhỏ | Xóa cột tên hoặc băm ID thường không đủ |
| Không cần PIA/DPIA chính thức trong tình huống A | Bản đánh giá nghĩa vụ theo phạm vi và loại rủi ro, người thẩm định, ngày rà soát | Kết luận có thể thay đổi khi thêm nguồn dữ liệu hoặc mục đích |
| Quyền của cá nhân được thực hiện | Quy trình, kênh tiếp nhận, kết quả kiểm tra, xử lý ngoại lệ và bên nhận | “Có nút bấm” chưa chắc hoàn thành quyền theo pháp luật áp dụng |

Đối với chứng cứ có dữ liệu cá nhân, chỉ lưu **định danh và chi tiết cần thiết**; không tự sao chép hồ sơ thật vào kho chứng cứ hoặc ticket rộng quyền truy cập.

## 7. Quyền của chủ thể dữ liệu: tránh các lời hứa tuyệt đối

Quyền của cá nhân đối với dữ liệu có thể bao gồm biết, truy cập, sửa đổi, xóa, hạn chế hoặc phản đối xử lý, rút lại đồng ý và các quyền khác. **Phạm vi, điều kiện, thời hạn và ngoại lệ phụ thuộc pháp luật áp dụng và loại yêu cầu.**

Những tuyên bố cần thận trọng:

**“Mọi yêu cầu đều được đáp ứng ngay lập tức.”**  
Có thể cần xác minh người gửi, xác định dữ liệu, đánh giá điều kiện/ngoại lệ, phối hợp với bên nhận và thực hiện ở nhiều hệ thống. Tránh đặt thời hạn công khai khi chưa xác minh thời hạn pháp lý và khả năng vận hành.

**“Người dùng luôn được xóa mọi dữ liệu, không có ngoại lệ.”**  
Một số thông tin có thể cần tiếp tục lưu theo căn cứ hoặc nghĩa vụ được áp dụng. Khi đó phải xác định phạm vi lưu, mục đích, hạn chế truy cập và cách giải thích phù hợp.

**“Rút lại đồng ý đồng nghĩa xóa mọi hồ sơ trong hệ thống.”**  
Rút lại đối với một hoạt động dựa vào đồng ý không tự quyết định số phận của mọi hoạt động khác được xử lý theo cơ sở hợp lệ riêng biệt. Cần tách từng mục đích.

**“Dữ liệu đã được sửa trong hồ sơ thì mọi bản sao cũng đúng.”**  
Log, cache, báo cáo xuất, hệ thống đối tác hoặc kết quả suy luận có thể còn chứa giá trị cũ. Phải thiết kế quy trình đồng bộ và xác minh theo phạm vi.

### 7.1. Ví dụ cách viết thông báo về yêu cầu xóa

**Dễ gây hiểu nhầm:** “Nhấn Xóa tài khoản để xóa ngay toàn bộ dữ liệu khỏi mọi máy chủ.”

**Mô tả phù hợp hơn để thẩm định:** “Khi bạn gửi yêu cầu xóa, chúng tôi xác minh và xử lý dữ liệu thuộc phạm vi yêu cầu theo quy định áp dụng. Một số thông tin có thể cần tiếp tục được lưu theo căn cứ phù hợp; chúng tôi sẽ thông tin về kết quả và ngoại lệ liên quan theo quy trình.”

Phát biểu thứ hai chỉ được dùng khi tổ chức **thực sự có quy trình phù hợp**. Nếu chưa triển khai, phải mô tả trung thực trạng thái hiện có, không biến định hướng tương lai thành cam kết.

## 8. Tuyên bố về chia sẻ và chuyển dữ liệu

Câu “không chia sẻ dữ liệu cho bên thứ ba” thường không chính xác nếu hệ thống dùng nhà cung cấp:

- Hạ tầng lưu trữ, máy chủ, sao lưu hoặc giám sát.
- Dịch vụ email, thông báo, thanh toán hoặc hỗ trợ khách hàng.
- SDK phân tích, crash reporting hoặc tối ưu hiệu năng.
- Công cụ BI, nền tảng AI hoặc nhà thầu phụ vận hành.

Điều cần làm không phải mặc nhiên khẳng định mọi đối tác là “bên thứ ba” theo cùng một cách phân loại pháp lý. Phải **xác định vai trò của từng bên theo khung áp dụng**, mục đích, quyền sử dụng, dữ liệu nhận, nơi xử lý và điều kiện chuyển dữ liệu nếu liên quan.

### 8.1. Những câu không nên tự động phát hành

- “Chúng tôi không chia sẻ cho ai” khi luồng dữ liệu thực tế còn nhà cung cấp.
- “Bên nhận chỉ xử lý theo chỉ đạo của chúng tôi” khi chưa kiểm tra hợp đồng và hoạt động.
- “Dữ liệu không bao giờ rời khỏi quốc gia X” khi CDN, telemetry, backup hoặc nhà thầu phụ có thể xử lý ở nơi khác.
- “Sử dụng dịch vụ cloud đã chứng nhận thì mọi lần chuyển dữ liệu đều hợp lệ.”

### 8.2. Thông tin nên đưa vào bản đánh giá

| Thuộc tính | Câu hỏi |
| --- | --- |
| Bên nhận | Đơn vị pháp lý nào thực sự nhận/xử lý? |
| Vai trò | Quan hệ và trách nhiệm của bên nhận theo quy định áp dụng là gì? |
| Mục đích | Chỉ thực hiện dịch vụ hay có sử dụng tiếp cho mục đích riêng? |
| Dữ liệu | Trường, định danh, metadata, dữ liệu tự động từ SDK nào đi qua? |
| Địa điểm | Dữ liệu được xử lý/lưu/chuyển ở nơi nào theo thực tế? |
| Bảo vệ | Phân quyền, bảo mật, hợp đồng, nhà thầu phụ và xử lý sự cố ra sao? |
| Vòng đời | Thời hạn lưu, trả lại/xóa, bản sao, backup và quyền của cá nhân được xử lý thế nào? |

## 9. Tuyên bố về ẩn danh, giả danh và bảo mật

### 9.1. Ẩn danh là kết luận theo bối cảnh

Xóa họ tên hoặc thay email bằng mã không tự bảo đảm một người không thể được nhận diện. Mã thiết bị, IP, thời gian và lịch sử tương tác có thể kết hợp để liên kết bản ghi với cá nhân.

Phân biệt:

| Tình huống | Cách mô tả phù hợp |
| --- | --- |
| Thay email bằng mã nhưng giữ bảng đối chiếu | “Dữ liệu được giả danh; quyền truy cập bảng đối chiếu bị giới hạn.” |
| Báo cáo nhóm có số lượng rất nhỏ | “Báo cáo tổng hợp; vẫn cần đánh giá rủi ro nhận diện lại.” |
| Một quy trình xử lý được đánh giá đủ tiêu chí ẩn danh theo bối cảnh | Có thể mô tả kết quả theo phạm vi, phương pháp và kết quả đánh giá; tránh khẳng định toàn hệ thống đều ẩn danh |
| Dữ liệu được mã hóa khi lưu/truyền | “Có sử dụng biện pháp mã hóa”; không suy ra tính ẩn danh hoặc hợp pháp của mọi hoạt động |

### 9.2. Chứng nhận và audit không bao phủ mọi tuyên bố

Chứng nhận, báo cáo kiểm toán hoặc kiểm thử có thể chứng minh **một phạm vi kiểm soát nhất định tại một thời điểm**, không tự động chứng minh mọi hoạt động xử lý dữ liệu hợp pháp hoặc mọi lời hứa sản phẩm đều đúng.

Khi viện dẫn một báo cáo kiểm toán, cần ghi rõ phiên bản, kỳ đánh giá, phạm vi hệ thống, tiêu chuẩn, ngoại lệ và các thay đổi đáng kể sau thời điểm đánh giá. Không suy “đã có chứng nhận an toàn thông tin” thành “đã giải quyết toàn bộ quyền riêng tư”.

## 10. Đưa rà soát tuyên bố vào quy trình phát triển sản phẩm

**Privacy by Design** yêu cầu xem xét quyền riêng tư ngay khi thiết kế mục đích, dữ liệu, kiến trúc, trải nghiệm và vòng đời. Tương tự, rà soát ngôn ngữ pháp lý cần là một phần của thay đổi sản phẩm, không chỉ là bước biên tập cuối cùng.

### 10.1. Luồng làm việc đề xuất

1. **Nêu mục đích:** chủ sản phẩm mô tả nhu cầu, lợi ích người dùng, dữ liệu cần và người bị ảnh hưởng.
2. **Lập bản đồ dữ liệu:** kỹ thuật xác định API, SDK, event, cache, log, backup, nhà cung cấp và đường xóa.
3. **Đánh giá pháp lý:** đầu mối có thẩm quyền xác định quy định áp dụng, cơ sở xử lý, điều kiện, quyền và nghĩa vụ cần đáp ứng.
4. **Viết các phát biểu dự kiến:** phân loại thành thông tin sự thật, cam kết vận hành hoặc kết luận pháp lý.
5. **Liên kết bằng chứng:** mỗi câu có phạm vi, owner, trạng thái xác minh, nơi lưu hồ sơ và điều kiện rà soát lại.
6. **Thử nghiệm thực tế:** xác nhận giao diện, request, quyền truy cập, luồng chia sẻ, thời hạn/xóa đúng với lời mô tả.
7. **Phê duyệt phát hành:** chỉ đưa những phát biểu đã đủ chứng cứ vào UI, privacy notice, hợp đồng, FAQ, nội dung tiếp thị hoặc hồ sơ nội bộ.
8. **Quản lý thay đổi:** thêm SDK, đổi mục đích, đối tác, dữ liệu hoặc thời gian lưu phải kích hoạt rà soát các phát biểu liên quan.

### 10.2. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| **Product owner** | Xác nhận mục đích, phạm vi tính năng, tình huống người dùng và lời hứa sản phẩm |
| **Engineering / Architecture** | Cung cấp cấu hình, code, luồng dữ liệu thật, biện pháp bảo vệ và kết quả thử |
| **Security** | Đánh giá các kiểm soát an toàn và giới hạn của bằng chứng bảo mật |
| **Data / Analytics** | Xác nhận dữ liệu đầu vào, dẫn xuất, kết hợp, chia sẻ và khả năng tái nhận diện |
| **Privacy / Legal** | Đánh giá phạm vi quy định, cơ sở, điều kiện, ngoại lệ và phát biểu pháp lý theo thẩm quyền |
| **UX / Content / Marketing** | Diễn đạt dễ hiểu, đúng thời điểm, không mở rộng khẳng định quá phạm vi xác minh |
| **Operations / Support** | Xác nhận quy trình quyền, lưu giữ, xóa, xử lý sự cố và thực tế vận hành |

### 10.3. Mẫu “claim register” — sổ theo dõi tuyên bố

Mỗi câu có rủi ro pháp lý hoặc cam kết xử lý dữ liệu nên được gắn một mã theo dõi. Ví dụ cấu trúc:

~~~~yaml
claim_id: PRIVACY-CLAIM-010
claim_text: "Dữ liệu tiến độ được dùng để gợi ý bài học."
claim_type: operational_description
scope:
  feature: lesson_recommendations
  data_categories:
    - lesson_completion
  product_version: "release-example"
purpose_id: RECOMMEND_LESSONS
jurisdiction_review: required
legal_review: pending
technical_evidence:
  - data_flow_review
  - event_schema_review
  - sdk_payload_check
actual_behavior_verified: false
status: draft_not_approved
owner: product_and_privacy
review_trigger:
  - new_data_source
  - new_vendor
  - new_purpose
  - legal_change
~~~~

Mẫu trên **không phải cấu hình áp dụng luật hoặc chứng cứ đã hoàn tất**. Giá trị như **pending**, **false** và **draft_not_approved** có ý nghĩa quan trọng: giúp phân biệt câu đang chờ bằng chứng với câu đã được duyệt. Không ghi tên một quy định hoặc mã cơ sở xử lý nếu chưa có đánh giá phù hợp.

### 10.4. Đặt điều kiện chặn phát hành khi bằng chứng chưa đủ

Một quy trình có thể dùng các trạng thái:

| Trạng thái | Nghĩa | Hành động phù hợp |
| --- | --- | --- |
| **Draft** | Câu dự kiến, chưa đối chiếu hoạt động thật | Không xuất bản như sự thật đã xác nhận |
| **Need evidence** | Còn thiếu kiểm tra kỹ thuật, nghiệp vụ hoặc pháp lý | Phân công người bổ sung bằng chứng, thu hẹp câu nếu phù hợp |
| **Under review** | Có bằng chứng nhưng chưa được xác nhận theo thẩm quyền | Chờ kết luận và ghi nhận giới hạn |
| **Approved for scope** | Được xác nhận trong phạm vi, phiên bản và điều kiện cụ thể | Cho phép xuất bản đúng phạm vi đã duyệt |
| **Needs revalidation** | Hoạt động hoặc quy định đã đổi | Rà soát lại, cập nhật/tạm dừng câu có nguy cơ không còn đúng |
| **Retired** | Tuyên bố không còn áp dụng | Gỡ hoặc thay thế ở các nơi công bố liên quan |

Đừng gắn nhãn **Approved** vĩnh viễn. Một nhà cung cấp mới hoặc cơ chế lưu giữ mới có thể khiến câu từng đúng trở thành sai.

## 11. Ba ví dụ kỹ thuật dễ khiến đội sản phẩm khẳng định quá mức

### 11.1. Có log đồng ý nhưng luồng tùy chọn chưa dừng

**Thiết kế:** người học có nút tắt “Cá nhân hóa từ hoạt động học tập”. UI lưu trạng thái tắt vào database. Tuy nhiên, SDK vẫn tiếp tục gửi sự kiện và consumer đang chạy theo trạng thái cũ.

**Tuyên bố sai:** “Khi tắt, chúng tôi ngừng ngay việc thu thập và sử dụng mọi dữ liệu cá nhân hóa.”

**Việc phải xác minh:** phạm vi lựa chọn áp dụng cho những loại sự kiện nào, consumer có kiểm tra trạng thái mới không, các message đã xếp hàng được xử lý thế nào, nhà cung cấp nào còn nhận sự kiện và có nghĩa vụ gì.

**Cách giảm rủi ro:** sửa pipeline trước khi phát biểu; kiểm thử theo điểm thu thập, xử lý, cache, queue và bên nhận, rồi mô tả chính xác kết quả có thể thực hiện.

### 11.2. Hàm xóa thành công nhưng sự kiện có thể được replay

**Thiết kế:** API xóa bản ghi người học ở database chính, nhưng event history chứa bản cũ, DLQ còn lỗi và backup có thể phục hồi hồ sơ.

**Tuyên bố sai:** “Nhấn Xóa sẽ xóa không thể khôi phục ở toàn bộ hệ thống.”

**Việc phải xác minh:** phạm vi quyền, lịch lưu và ngoại lệ, quy trình xóa trên kho phụ, cách xử lý replay và khôi phục, trách nhiệm các nhà cung cấp.

**Cách giảm rủi ro:** thiết kế kết thúc xử lý theo từng nguồn, thử dữ liệu cũ có tái xuất hiện không, theo dõi trạng thái và diễn đạt đúng giới hạn thực tế.

### 11.3. Báo cáo không có tên nhưng vẫn có thể nhận diện

**Thiết kế:** nhóm phân tích dùng mã tài khoản để nối lịch sử học, thời điểm đăng nhập và kết quả kiểm tra. Dashboard không hiển thị họ tên.

**Tuyên bố sai:** “Toàn bộ hoạt động phân tích chỉ dùng dữ liệu ẩn danh.”

**Việc phải xác minh:** khả năng liên kết mã với cá nhân, quyền truy cập bảng đối chiếu, nhóm nhỏ, các lần lọc chéo, dữ liệu đầu vào cho mô hình và dữ liệu đã chia sẻ.

**Cách giảm rủi ro:** tách dữ liệu phân tích thô và báo cáo tổng hợp; chỉ tuyên bố về phần dữ liệu và phương pháp đã được đánh giá cụ thể.

## 12. Tác động của tuyên bố sai đến người có dữ liệu

Lỗi diễn đạt pháp lý không chỉ gây rủi ro cho tổ chức. Nó còn ảnh hưởng đến **khả năng lựa chọn và hiểu biết của cá nhân**:

- Người dùng có thể chia sẻ nhiều thông tin hơn vì tin rằng dữ liệu “đã hoàn toàn ẩn danh”.
- Họ có thể không yêu cầu thực hiện quyền vì tưởng hệ thống “không giữ dữ liệu”.
- Họ có thể không hiểu rằng dữ liệu được chuyển tới bên nhận khác hoặc dùng cho mục đích mới.
- Họ có thể tin rằng xóa tài khoản là ngừng mọi xử lý tức thì, trong khi một số tác vụ và bản sao còn tồn tại.
- Họ có thể bị đánh giá hoặc nhận gợi ý từ dữ liệu suy luận mà không biết cách phản hồi khi kết quả sai.

Vì vậy, minh bạch là một yếu tố của **thiết kế lấy con người làm trung tâm**. Câu văn rõ, có căn cứ giúp cá nhân dự đoán cách dữ liệu về mình được xử lý và ra quyết định phù hợp.

## 13. Case study: chuẩn bị tuyên bố quyền riêng tư khi ra mắt tính năng gợi ý học tập

### 13.1. Yêu cầu sản phẩm

Nền tảng học muốn phân tích:

1. Khóa học do người dùng đăng ký và mục tiêu họ chọn (**dữ liệu cung cấp**).
2. Bài học đã hoàn thành, thời điểm xem và tỷ lệ làm bài (**dữ liệu quan sát**).
3. Nhóm bài tiếp theo được hệ thống đề xuất (**dữ liệu suy luận**).

Nhóm dự kiến dùng một SDK phân tích, có lưu sự kiện qua message queue, kho dữ liệu và cache. Tính năng ban đầu chỉ dùng để gợi ý trên chính tài khoản người học. Sau đó đội kinh doanh đề xuất dùng nhóm sở thích để tiếp thị khóa trả phí.

### 13.2. Bản nháp câu nói cần rà soát

| Câu trong bản nháp | Vấn đề | Công việc cần hoàn tất |
| --- | --- | --- |
| “Chúng tôi chỉ sử dụng thông tin người học tự nhập.” | Hệ thống còn quan sát tiến độ và suy luận | Thống kê tất cả nguồn dữ liệu, sửa thông báo |
| “Các sự kiện được xử lý ẩn danh.” | Message chứa mã tài khoản có thể liên kết | Đánh giá khả năng nhận diện, phân biệt giả danh/tổng hợp |
| “Tất cả người dùng đã đồng ý với gợi ý.” | Chưa xác minh cách thu thập và điều kiện | Xác định cơ sở xử lý, tình trạng lựa chọn và phạm vi |
| “Không có bên ngoài nhận dữ liệu.” | SDK có thể truyền thông tin cho nhà cung cấp | Rà soát payload, hợp đồng, bên nhận và cách sử dụng tiếp |
| “Dữ liệu xóa ngay khi đóng tài khoản.” | Queue, kho phân tích, cache, backup có lịch riêng | Thiết kế/kiểm tra đường xóa và các ngoại lệ |
| “Có thể dùng dữ liệu cho tiếp thị vì đã dùng cho gợi ý.” | Mục đích mới, hậu quả và điều kiện khác | Đánh giá xử lý tiếp trước khi mở dữ liệu cho tiếp thị |

### 13.3. Trình tự xử lý

**Bước 1 — Mô tả hành vi thật.** Kỹ thuật lập sơ đồ API, sự kiện, SDK, kho, bộ xử lý, bên nhận và thời hạn lưu. Nhóm sản phẩm xác định chính xác tính năng hoạt động cho ai.

**Bước 2 — Xác định dữ liệu tối thiểu.** Hỏi có cần timestamp chính xác hay chỉ ngày, có cần ID liên kết lâu dài hay có thể tính gợi ý ở phạm vi hẹp hơn, và đội nội dung có cần xem dữ liệu cấp cá nhân không.

**Bước 3 — Đánh giá cơ sở và điều kiện xử lý.** Bộ phận có thẩm quyền xác định hoạt động nào được phép theo cơ sở nào, yêu cầu minh bạch, lựa chọn, quyền của cá nhân, xử lý dữ liệu nhạy cảm nếu phát sinh và điều kiện đối với đối tác.

**Bước 4 — Rà soát tác động.** Đánh giá rủi ro suy luận sai, sử dụng ngoài mục đích, khó từ chối, dữ liệu tồn tại quá lâu và nhu cầu đánh giá tác động quyền riêng tư.

**Bước 5 — Hoàn thiện kỹ thuật.** Điều chỉnh pipeline, giới hạn trường trong sự kiện, quyền của consumer, xử lý trạng thái lựa chọn, kiểm soát nhà cung cấp và xóa/giới hạn dữ liệu theo phạm vi.

**Bước 6 — Kiểm tra và phê duyệt phát biểu.** Đối chiếu từng câu với bằng chứng thật, phạm vi và thời điểm. Câu chưa đủ chứng cứ được viết lại, thu hẹp hoặc chưa công bố.

### 13.4. Ví dụ phát biểu kết quả cần được thẩm định

> “Để đề xuất bài học tiếp theo, hệ thống có thể sử dụng thông tin mục tiêu do bạn chọn và tiến độ học tập được ghi nhận. Loại dữ liệu, bên nhận, thời hạn lưu và lựa chọn liên quan được trình bày trong thông báo áp dụng cho tính năng. Khi bạn yêu cầu xử lý dữ liệu, chúng tôi đánh giá và thực hiện theo các điều kiện, quyền và ngoại lệ áp dụng.”

Đây vẫn là **bản nháp định hướng**. Trước khi sử dụng, tổ chức phải xác nhận những từ như “có thể sử dụng”, “được trình bày” và “chúng tôi thực hiện” đúng với hệ thống và quy trình đang hoạt động, đồng thời bảo đảm nội dung bắt buộc theo quy định liên quan.

### 13.5. Tiêu chí nghiệm thu

- Từng mục đích có danh sách trường dữ liệu, nguồn và các hệ thống nhận dữ liệu.
- Luồng SDK, queue, cache, log, backup và bên thứ ba đã được kiểm tra.
- Cơ sở và điều kiện xử lý của từng hoạt động được xác định bởi đầu mối có thẩm quyền.
- Thông báo được cập nhật để phản ánh dữ liệu cung cấp, quan sát và suy luận.
- Các trạng thái lựa chọn và quyền liên quan hoạt động đúng trên pipeline thật.
- Không phát hành câu “100% tuân thủ”, “luôn ẩn danh”, “không bao giờ chia sẻ” hoặc “xóa ngay mọi nơi” nếu chưa có căn cứ đủ theo phạm vi.
- Có bản lưu chứng cứ, phiên bản phát biểu và người duyệt.
- Mục đích tiếp thị mới không được bật chỉ bằng cách tái sử dụng quyền hoặc dữ liệu của mục đích gợi ý.

## 14. Bài tập thực hành

Một ứng dụng sức khỏe có chức năng nhật ký hoạt động và gợi ý luyện tập. Người dùng nhập tên, email và mục tiêu; ứng dụng quan sát vị trí và cảm biến theo cấu hình; mô hình phân tích đưa ra gợi ý. Công ty tích hợp SDK giám sát lỗi và nhà cung cấp gửi thông báo. Bản giới thiệu dự kiến ghi:

> “Mọi dữ liệu đều được mã hóa nên ứng dụng hoàn toàn tuân thủ mọi quy định bảo vệ dữ liệu. Khi cài đặt, người dùng đã đồng ý cho chúng tôi xử lý tất cả thông tin sức khỏe và vị trí để nâng cấp dịch vụ, quảng cáo hoặc chia sẻ với đối tác. Dữ liệu đã được ẩn danh và sẽ biến mất ngay khi gỡ ứng dụng; người dùng không cần yêu cầu xóa.”

### Câu hỏi

1. Xác định ít nhất **sáu tuyên bố** cần kiểm chứng riêng biệt trong đoạn giới thiệu.
2. Với từng tuyên bố, nêu **một bằng chứng kỹ thuật** và **một đánh giá pháp lý/hoạt động** cần có.
3. Chỉ ra vì sao “người dùng đã cài đặt” không tự chứng minh việc đồng ý đáp ứng điều kiện cho mọi mục đích.
4. Liệt kê những nguồn dữ liệu và bên nhận cần kiểm kê trước khi nói “ẩn danh” hoặc “không chia sẻ”.
5. Nêu các thành phần có thể còn dữ liệu sau khi gỡ ứng dụng khỏi thiết bị.
6. Viết lại đoạn mô tả theo hướng có phạm vi, minh bạch, tránh suy ra cơ sở hoặc quyền chưa được xác minh.
7. Đề xuất cách ghi **claim register** cho câu “xóa khi gỡ ứng dụng”: trạng thái, owner, bằng chứng, giới hạn và sự kiện cần rà soát lại.

<details>
<summary>Gợi ý đối chiếu</summary>

- Các khẳng định cần kiểm tra gồm: mọi dữ liệu đều mã hóa, mã hóa bảo đảm tuân thủ mọi luật, cài đặt ứng dụng cấu thành đồng ý, đồng ý bao phủ dữ liệu sức khỏe/vị trí, có quyền dùng cho quảng cáo, có quyền chia sẻ cho đối tác, dữ liệu đã ẩn danh, gỡ ứng dụng làm dữ liệu biến mất và không cần cơ chế yêu cầu xóa.
- Chứng cứ kỹ thuật có thể là cấu hình mã hóa, data flow map, schema SDK, nơi lưu và retention, thiết kế lựa chọn, log cập nhật trạng thái, kết quả xóa. Đánh giá pháp lý cần xem quy định áp dụng, phạm vi mục đích, dữ liệu có tính nhạy cảm, điều kiện cơ sở xử lý, quyền cá nhân, nghĩa vụ đối với bên nhận và kết thúc xử lý.
- Cài đặt ứng dụng không tự mô tả cho người dùng mọi mục đích, dữ liệu và điều kiện. Cách thu thập đồng ý, nếu dùng làm cơ sở, phải đáp ứng tiêu chuẩn thực tế của luật áp dụng.
- Nguồn có thể gồm dữ liệu người dùng nhập, cảm biến, IP, mã thiết bị, lịch sử, dữ liệu suy luận và log; bên nhận có thể gồm cloud, SDK lỗi, dịch vụ thông báo, nhà thầu phụ và các hệ thống nội bộ.
- Gỡ ứng dụng thường chỉ tác động tới một phần dữ liệu trên thiết bị; bản ghi máy chủ, báo cáo, backup và bên nhận có thể vẫn tồn tại theo cơ chế riêng.
- Bản viết lại cần tách mục đích nhật ký/luyện tập khỏi quảng cáo và chia sẻ; mô tả những gì hệ thống thực sự thu và xử lý, nơi người dùng xem quyền, đồng thời không đặt cam kết xóa hoặc tuân thủ tuyệt đối chưa chứng minh.
- Claim register nên đánh dấu **draft / need evidence** tới khi có cơ sở và kiểm thử; có owner kỹ thuật và pháp lý/quyền riêng tư; rà soát khi thay đổi luồng dữ liệu, nền tảng SDK, luật hoặc tính năng xóa.

</details>

## 15. Checklist trước khi công bố một tuyên bố về dữ liệu cá nhân

- [ ] Có **mục đích và hoạt động xử lý cụ thể**, không sử dụng câu chung cho toàn bộ sản phẩm nếu thực tế khác nhau.
- [ ] Đã xác định **phạm vi pháp luật, đối tượng, địa điểm và thời điểm áp dụng** hoặc ghi rõ đang chờ đánh giá.
- [ ] **Cơ sở xử lý và điều kiện** đã được kiểm tra cho từng hoạt động, không mặc định tất cả đều dựa trên đồng ý.
- [ ] Đã phân biệt dữ liệu người dùng cung cấp, dữ liệu quan sát, dữ liệu suy luận và dữ liệu nhận từ bên khác.
- [ ] Tuyên bố phản ánh **luồng dữ liệu chạy thật**, gồm SDK, API, queue, cache, log, kho phân tích, backup và bên nhận.
- [ ] Không suy từ mã hóa, phân quyền hoặc chứng nhận thành kết luận **tuân thủ mọi nghĩa vụ**.
- [ ] Các câu “ẩn danh”, “không chia sẻ”, “xóa vĩnh viễn”, “ngay lập tức”, “100%” có bằng chứng đủ theo phạm vi hoặc đã được sửa.
- [ ] Thông báo minh bạch đúng mục đích, dữ liệu, bên nhận, lựa chọn và quyền liên quan.
- [ ] Thời hạn lưu/xóa và ngoại lệ được mô tả theo **khả năng thực hiện và điều kiện thật**.
- [ ] Những thay đổi mục đích, nhà cung cấp, nguồn dữ liệu hoặc nhóm người bị ảnh hưởng được đánh giá lại trước khi dùng kết luận cũ.
- [ ] Có người chịu trách nhiệm và hồ sơ chứng cứ về **nguồn yêu cầu, đánh giá pháp lý, triển khai, kiểm thử và phiên bản**.
- [ ] Chỉ phát hành nội dung đã được duyệt trong đúng **phạm vi và thời điểm xác minh**.
- [ ] Có cơ chế sửa/gỡ phát biểu không còn đúng, ở cả sản phẩm, thông báo, tài liệu đối tác và nội dung tiếp thị.
- [ ] Đã xem xét tác động đối với **khả năng hiểu và lựa chọn của cá nhân**, không chỉ nguy cơ khiếu nại cho tổ chức.

## 16. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Lawful basis / cơ sở xử lý** | Cơ sở hoặc điều kiện pháp lý cụ thể cho phép một hoạt động xử lý trong phạm vi luật áp dụng |
| **Purpose limitation** | Xác định và giới hạn việc xử lý theo mục đích được phép |
| **Legal claim** | Tuyên bố về tính được phép, nghĩa vụ, tuân thủ hoặc miễn trừ pháp lý |
| **Evidence / substantiation** | Chứng cứ và lập luận đủ để hỗ trợ phát biểu trong phạm vi cụ thể |
| **Scope** | Phạm vi hệ thống, hoạt động, người bị ảnh hưởng, pháp luật, phiên bản và thời điểm |
| **Consent** | Sự đồng ý khi đáp ứng các điều kiện áp dụng; không tự bao phủ mọi mục đích |
| **Data minimization** | Chỉ xử lý dữ liệu cần thiết, phù hợp và tương xứng với mục đích |
| **Pseudonymization** | Giả danh: thay định danh nhưng vẫn có thể liên kết về cá nhân |
| **Anonymization** | Ẩn danh khi đáp ứng yêu cầu theo tiêu chuẩn và bối cảnh cụ thể |
| **Retention / deletion** | Giữ và kết thúc xử lý dữ liệu theo mục đích, quy định, thời hạn và ngoại lệ |
| **PIA / DPIA** | Phương pháp đánh giá tác động và nghĩa vụ bảo vệ quyền riêng tư/dữ liệu khi áp dụng |
| **Claim register** | Danh mục quản trị các tuyên bố, bằng chứng, phạm vi, trạng thái phê duyệt và sự kiện rà soát lại |
| **Privacy by Design** | Đưa quyền riêng tư vào thiết kế, quy trình, dữ liệu, lựa chọn mặc định và đánh giá thay đổi ngay từ đầu |

**Điều cần ghi nhớ:** lời khẳng định về quyền riêng tư phải dựa trên **phạm vi pháp lý được xác định, hoạt động xử lý cụ thể và bằng chứng vận hành thực tế**. Khi chưa đủ dữ kiện, hãy ghi rõ phần chưa xác minh, thu hẹp câu hoặc chưa công bố. Không nên dùng lời hứa tuyệt đối thay cho đánh giá cơ sở xử lý, quyền của cá nhân và vòng đời dữ liệu.

### Tài liệu tham khảo định hướng

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — quản trị rủi ro quyền riêng tư và trách nhiệm trong tổ chức.
- [OECD Privacy Guidelines](https://www.oecd.org/en/topics/sub-issues/privacy-and-data-protection.html) — nguyên tắc về mục đích, minh bạch, trách nhiệm và quản lý dữ liệu cá nhân.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — ví dụ một khung pháp lý có yêu cầu về cơ sở xử lý, nguyên tắc và quyền; chỉ áp dụng khi điều kiện hiệu lực và phạm vi liên quan được đáp ứng.
- [European Data Protection Board](https://www.edpb.europa.eu/) — tài liệu hướng dẫn và diễn giải trong phạm vi bảo vệ dữ liệu của Liên minh châu Âu; cần kiểm tra tài liệu và thời điểm áp dụng cụ thể.

> **Lưu ý áp dụng:** đây là tài liệu đào tạo phương pháp tránh tuyên bố pháp lý thiếu căn cứ, không phải ý kiến pháp lý cho một trường hợp xác định. Không suy ra nghĩa vụ hoặc thời hạn cố định cho mọi quốc gia. Trước khi công bố một khẳng định, tổ chức phải kiểm tra pháp luật và hướng dẫn hiện hành, vai trò các bên, mục đích, dữ liệu thực tế, điều kiện áp dụng và bằng chứng kiểm chứng tương ứng.
