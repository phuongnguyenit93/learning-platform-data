# Tùy chọn mặc định và thiết kế không ép buộc

> **Chương:** Đồng ý và lựa chọn  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Thiết kế các lựa chọn xử lý dữ liệu cá nhân theo hướng bảo vệ quyền riêng tư ngay từ trạng thái mặc định; cho phép cá nhân đồng ý, từ chối hoặc thay đổi lựa chọn một cách thực chất, dễ hiểu và không bị ép buộc; bảo đảm giao diện và hệ thống phía sau hoạt động nhất quán.

Một ứng dụng học tập muốn gửi bản tin và dùng lịch sử học để cá nhân hóa quảng cáo. Ở màn hình đăng ký, ứng dụng hiển thị hai lựa chọn đã được tích sẵn, nút “Đồng ý và tiếp tục” rất nổi bật và đường dẫn từ chối nhỏ khó thấy. Người dùng cần hoàn tất đăng ký nên có thể bấm tiếp mà không hiểu mình vừa cho phép điều gì. Trong khi đó, SDK quảng cáo đã tải và gửi sự kiện trước cả lúc màn hình lựa chọn xuất hiện.

Tình huống này cho thấy **một tùy chọn trên giao diện không có giá trị bảo vệ nếu lựa chọn không tự do, thông tin không rõ ràng hoặc hệ thống xử lý dữ liệu trước khi đủ điều kiện**.

Chủ đề **“Tùy chọn mặc định và thiết kế không ép buộc”** nằm ở giao điểm của thiết kế trải nghiệm người dùng (UX), kỹ thuật phần mềm và trách nhiệm quyền riêng tư. Nó yêu cầu tổ chức kiểm soát không chỉ lời nhắc “Bạn có đồng ý không?”, mà cả **trạng thái mặc định, cách trình bày, số bước từ chối, cơ chế thay đổi ý định, lưu bằng chứng và hành vi thực tế của các luồng dữ liệu**.

Trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, các quyết định đó phải phù hợp với việc xác định mục đích, tối thiểu hóa dữ liệu, thông báo minh bạch, Privacy by Design, kiểm soát chia sẻ, lưu giữ, xóa, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

> **Lưu ý pháp lý:** “Opt-in”, “opt-out”, “sự đồng ý”, “quyền phản đối” và “cấu hình bảo vệ quyền riêng tư mặc định” không có cùng ý nghĩa hoặc điều kiện trong mọi hệ thống pháp luật. Bài học trình bày nguyên tắc thiết kế và những tiêu chí thường gặp, có tham chiếu khái niệm trong GDPR khi hữu ích, **không giả định GDPR tự động áp dụng tại Việt Nam**. Phải xác định cơ sở xử lý, yêu cầu đối với dữ liệu cụ thể, tuổi của chủ thể, điều kiện hiệu lực của sự đồng ý và quyền của cá nhân theo quy định đang áp dụng trước khi quyết định cơ chế cho sản phẩm thật.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **thiết lập mặc định ưu tiên quyền riêng tư** và sự khác nhau giữa mặc định kỹ thuật, mặc định của giao diện và lựa chọn có hiệu lực về mặt xử lý.
2. Phân biệt **opt-in**, **opt-out**, **từ chối**, **rút lại sự đồng ý**, **thay đổi tùy chọn** và các hoạt động không dựa trên sự đồng ý.
3. Nhận diện những kiểu thiết kế tạo áp lực, đánh lừa, làm khó người dùng hoặc khiến họ vô tình chấp thuận một mục đích xử lý.
4. Thiết kế lựa chọn theo từng mục đích, dễ hiểu, dễ sử dụng và không bắt người dùng chấp nhận mục đích không cần thiết để nhận dịch vụ chính khi không có căn cứ phù hợp.
5. Hiện thực hóa tùy chọn bằng **trạng thái xử lý, API, SDK, queue, nhà cung cấp và hệ thống lưu trữ**, không chỉ bằng checkbox.
6. Xây dựng cơ chế thay đổi hoặc rút lại lựa chọn, quản lý bằng chứng và thực hiện các quyền liên quan trên toàn bộ vòng đời dữ liệu cá nhân.
7. Lập bảng kiểm UX – kỹ thuật – pháp lý và thực hiện rà soát Privacy by Design trước khi phát hành một luồng xin lựa chọn.

## 2. Từ “quyền lựa chọn” đến kết quả xử lý thực tế

### 2.1. Tùy chọn mặc định là gì?

**Tùy chọn mặc định (default setting)** là trạng thái sản phẩm áp dụng khi người dùng **chưa thực hiện lựa chọn tương ứng**. Nó có thể chi phối:

- Tính năng có tự bật ngay khi cài đặt hay không.
- Trường dữ liệu, sự kiện và định danh nào được thu ở nền.
- Dữ liệu có được chia sẻ cho đối tác hoặc SDK không.
- Thời hạn lưu và phạm vi hiển thị nội dung cá nhân.
- Ai có thể xem thông tin, tham gia hồ sơ hoặc nhận thông báo.
- Liệu một hoạt động tùy chọn có chỉ bắt đầu sau khi người dùng chủ động lựa chọn hay không.

Ví dụ, một tài khoản học tập mới được mặc định **không chia sẻ tiến độ học công khai** là lựa chọn quyền riêng tư ngay ở cấp tính năng. Nếu quảng cáo cá nhân hóa cần một sự đồng ý hợp lệ theo luật áp dụng, hệ thống có thể phải **chưa kích hoạt xử lý tùy chọn** trước khi có hành động đồng ý phù hợp.

Mặc định không chỉ là ô “đã tích” hay “chưa tích”. Nếu giao diện để ô trống nhưng SDK vẫn gửi dữ liệu tới bên quảng cáo từ lúc mở ứng dụng, thì **mặc định xử lý thực tế** không khớp với giao diện.

### 2.2. Thiết kế không ép buộc là gì?

**Thiết kế không ép buộc** giúp cá nhân ra quyết định trên cơ sở thông tin phù hợp và khả năng lựa chọn thực chất, thay vì dựa trên áp lực, đánh lừa, bất cân xứng thao tác hoặc sự phụ thuộc không cần thiết giữa các mục đích.

Những nguyên tắc thực hành:

1. **Hiểu được:** Người dùng biết mục đích nào được bật, loại dữ liệu, nhóm bên nhận và tác động đáng kể của lựa chọn.
2. **Chủ động khi cần:** Nếu cơ sở xử lý yêu cầu hành động đồng ý khẳng định, giao diện không tự coi im lặng hoặc bỏ qua là đồng ý.
3. **Tự do trong phạm vi luật áp dụng:** Không ràng buộc một mục đích không cần thiết vào dịch vụ chính theo cách khiến sự lựa chọn không còn thực chất.
4. **Không đánh lừa:** Màu sắc, nhãn, thứ tự và nội dung không tạo ấn tượng sai rằng lựa chọn phụ là điều kiện bắt buộc.
5. **Có thể thay đổi:** Người dùng tìm thấy nơi điều chỉnh và việc thay đổi có tác dụng thực tế đối với xử lý tương ứng.
6. **Có thể kiểm chứng:** Tổ chức biết trạng thái đã lưu và các hệ thống có thực hiện đúng theo trạng thái đó hay không.

Không phải mọi tình huống đều bắt buộc cung cấp hai nút giống hệt nhau hay cho phép tắt mọi xử lý. Điều kiện cụ thể phụ thuộc **mục đích, cơ sở xử lý và pháp luật áp dụng**. Tuy vậy, khi sản phẩm **thực sự xin một lựa chọn tùy chọn**, không nên thiết kế để người dùng bị dẫn dắt hoặc khó thực hiện quyền của mình.

## 3. Phân biệt các hình thức lựa chọn

| Khái niệm | Hành động của cá nhân | Ý nghĩa cần kiểm tra | Điều dễ nhầm |
| --- | --- | --- | --- |
| **Opt-in** | Chủ động bật hoặc lựa chọn tham gia một hoạt động | Có thể là một cách thu thập hành động đồng ý trong trường hợp pháp luật quy định | Không phải cứ nhấn một nút là sự đồng ý đã hợp lệ |
| **Opt-out** | Chủ động tắt hoặc từ chối một hoạt động đang được đề xuất hoặc đang diễn ra | Có thể là quyền lựa chọn hoặc quyền phản đối theo điều kiện áp dụng | Không tự thay thế opt-in nếu luật đòi hỏi phải có đồng ý trước |
| **Từ chối** | Không chấp thuận một mục đích khi được hỏi | Không được diễn giải thành đồng ý; xử lý tiếp theo phụ thuộc căn cứ thực tế | Không có lựa chọn không đồng nghĩa người dùng đã chấp nhận |
| **Rút lại sự đồng ý** | Thay đổi quyết định đối với xử lý dựa trên sự đồng ý | Cần có cơ chế thực thi theo quy định áp dụng | Không đồng nghĩa xóa ngay mọi hồ sơ có cơ sở xử lý khác |
| **Điều chỉnh tùy chọn** | Đổi kênh liên hệ, hiển thị hồ sơ, mức cá nhân hóa | Có thể là cấu hình sản phẩm, quyền của cá nhân hoặc một phần cơ chế đồng ý | Không phải mọi cài đặt đều là cơ sở xử lý pháp lý |
| **Quyền phản đối/hạn chế** | Yêu cầu ngừng hoặc giới hạn một hoạt động trong điều kiện luật định | Cần quy trình tiếp nhận và đánh giá theo pháp luật | Không luôn giống cơ chế rút lại sự đồng ý |
| **Xử lý theo căn cứ khác** | Có thể không được điều khiển bằng một checkbox đồng ý | Cần mục đích, cơ sở, thông báo và quyền thích hợp | Không vì thiếu checkbox mà mặc định hoạt động trái luật hoặc hợp pháp |

### 3.1. “Mặc định tắt” áp dụng cho điều gì?

Mặc định ưu tiên quyền riêng tư thường khuyến khích **không kích hoạt những hoạt động thu thập/chia sẻ không cần thiết** khi người dùng chưa lựa chọn. Trong trường hợp phải dựa vào một sự đồng ý khẳng định trước khi xử lý, hành vi chưa lựa chọn **không được xem như đã đồng ý**.

Nhưng không nên hiểu “mặc định tắt mọi xử lý dữ liệu”. Một dịch vụ có thể phải xử lý những thông tin cần để xác thực tài khoản, thực hiện đơn hàng, ngăn chặn lạm dụng hoặc đáp ứng nghĩa vụ theo cơ sở và điều kiện phù hợp. Những hoạt động đó phải được xác định riêng, minh bạch và tối thiểu hóa; không cần giả vờ chúng là tùy chọn quảng cáo.

### 3.2. Một lựa chọn không đủ cho mọi mục đích

Người dùng có thể muốn:

- Nhận thông báo về đơn hàng nhưng không nhận email khuyến mãi.
- Sử dụng gợi ý học tập trong ứng dụng nhưng không chia sẻ lịch sử học cho quảng cáo bên ngoài.
- Cho phép đo hiệu năng bằng số liệu cần thiết nhưng không chấp nhận theo dõi hành vi phục vụ mục đích độc lập.
- Hiển thị tên trong lớp học nhưng không công khai hồ sơ trên Internet.

Nếu các mục đích có sự khác biệt đáng kể, sản phẩm cần đánh giá yêu cầu **phân tách lựa chọn và thông tin** theo luật áp dụng. Tránh gom mọi mục đích vào một câu “Tôi đồng ý sử dụng dữ liệu của mình”.

## 4. Sự đồng ý phải có ý nghĩa thực chất

Trong những khuôn khổ như GDPR, một sự đồng ý hợp lệ có các đặc tính như **tự nguyện, cụ thể, được thông tin và được thể hiện bằng hành động khẳng định rõ ràng**; một số hoạt động có yêu cầu bổ sung. Đây là chuẩn tham chiếu để nhận diện rủi ro thiết kế, không phải tuyên bố áp dụng nguyên xi cho mọi quốc gia.

### 4.1. Tự nguyện: người dùng có thật sự được quyết định?

Một lựa chọn dễ bị nghi ngờ về tính tự nguyện nếu:

- Người dùng bị ép đồng ý với mục đích độc lập để sử dụng dịch vụ chính, dù mục đích đó không cần thiết và không có cơ sở phù hợp khác.
- Họ chịu bất lợi không được giải thích hoặc không tương xứng chỉ vì từ chối mục đích tùy chọn.
- Quan hệ giữa các bên tạo ra áp lực đáng kể, ví dụ trong một số bối cảnh lao động hoặc dịch vụ thiết yếu.
- Nút từ chối bị che giấu, bị làm mờ, hoặc người dùng phải trải qua nhiều bước thuyết phục.
- Màn hình xuất hiện lặp lại quá mức sau khi đã từ chối, gây mệt mỏi để người dùng bấm đồng ý.

Không thể xác định tính tự nguyện chỉ bằng cách kiểm tra một checkbox. Cần đánh giá **bối cảnh dịch vụ, quan hệ giữa các bên, hệ quả từ chối và hành trình thật**.

### 4.2. Cụ thể: đồng ý với hoạt động nào?

Thông tin nên phân biệt các hoạt động đủ để cá nhân hiểu mình lựa chọn gì. Ví dụ:

- Nhận bản tin ưu đãi qua email.
- Cá nhân hóa gợi ý khóa học từ lịch sử học trong nền tảng.
- Chia sẻ sự kiện sử dụng với nhà cung cấp quảng cáo theo mục đích được mô tả.

Không nên trộn các hoạt động có mục đích, dữ liệu, bên nhận hoặc hệ quả khác nhau thành một khối “đồng ý tất cả” duy nhất mà không xem xét khả năng lựa chọn riêng theo yêu cầu áp dụng.

### 4.3. Được thông tin: thông tin ngắn nhưng không mơ hồ

Người dùng thường cần biết **ai** xử lý, **để làm gì**, **dữ liệu nào**, **bên nhận hoặc nhóm bên nhận nào**, **thời hạn hoặc tiêu chí lưu**, **cách thay đổi lựa chọn** và những nội dung khác mà luật liên quan yêu cầu. Có thể dùng cách trình bày nhiều lớp:

- **Lớp ngắn ở thời điểm quyết định:** Mục đích, ảnh hưởng chính và lựa chọn có sẵn.
- **Lớp chi tiết có thể mở:** Loại dữ liệu, công cụ, bên nhận, thời hạn, quyền, thông tin liên hệ và chính sách.

Phân lớp giúp dễ đọc nhưng **không được dùng để che giấu** thông tin quan trọng trong một đường dẫn khó nhận thấy. Những lời mô tả như “cải thiện trải nghiệm” hoặc “đối tác tin cậy” thường chưa giải thích đủ một hoạt động theo dõi hoặc chia sẻ cụ thể.

### 4.4. Hành động khẳng định, nếu được yêu cầu

Khi luật yêu cầu hành động đồng ý khẳng định, các cơ chế như **checkbox chưa tích mà người dùng chủ động tích**, **nút bật có mô tả rõ**, hoặc **lựa chọn có hiệu lực được xác định** có thể phù hợp tùy ngữ cảnh. Không mặc định rằng:

- Checkbox đã được tích sẵn.
- Im lặng, tiếp tục cuộn hoặc đóng thông báo.
- Một lựa chọn mặc định bị ẩn.
- Việc cài đặt ứng dụng hoặc đăng ký tài khoản.

…tự đáp ứng điều kiện đồng ý. Trong các trường hợp cần sự đồng ý, phải đánh giá **cách biểu đạt hành động và bằng chứng tương ứng** theo luật áp dụng.

### 4.5. Có thể rút lại hoặc thay đổi

Đối với xử lý dựa trên sự đồng ý, việc rút lại phải được tổ chức hỗ trợ theo điều kiện và mức thuận tiện do pháp luật áp dụng quy định. Một chuẩn thực hành là **không khiến việc từ chối/rút lại khó hơn một cách bất hợp lý so với đồng ý**.

Ví dụ, nếu người dùng có thể tham gia chương trình tiếp thị bằng một thao tác trong ứng dụng, không nên yêu cầu họ gọi điện nhiều lần hoặc gửi thư giấy chỉ để ngừng một hoạt động đó khi không có lý do phù hợp.

## 5. Những mô thức thiết kế gây ép buộc hoặc đánh lừa

Các kỹ thuật thao túng lựa chọn thường được gọi là **deceptive patterns** hoặc **dark patterns**. Cần phân tích **tác động thực tế lên khả năng lựa chọn**, thay vì chỉ nhìn vào hình thức giao diện.

| Mô thức rủi ro | Tình huống ví dụ | Vì sao có vấn đề | Cách thiết kế lại |
| --- | --- | --- | --- |
| **Tích sẵn** | “Nhận quảng cáo” đã được bật khi đăng ký | Dễ khiến người dùng bị xem là chấp thuận dù chưa hành động | Chưa bật xử lý cần opt-in khi chưa có lựa chọn hợp lệ |
| **Bất cân xứng nổi bật** | Nút “Đồng ý tất cả” lớn, từ chối là chữ nhỏ khó thấy | Có thể dẫn dắt quyết định và làm giảm khả năng từ chối thực chất | Trình bày rõ các phương án được yêu cầu, dễ tìm và dễ thao tác |
| **Thêm bước gây cản trở** | Đồng ý một cú nhấp; từ chối phải đi qua nhiều trang | Làm từ chối khó hơn không cần thiết | Tối giản số bước và kiểm tra hành trình |
| **Gây cảm giác tội lỗi** | “Không, tôi không quan tâm việc giúp chúng tôi phát triển” | Dùng cảm xúc để tạo áp lực thay vì giải thích mục đích | Dùng nhãn trung lập như “Không tham gia” |
| **Gộp mục đích** | Một checkbox cho giao dịch, quảng cáo và chia sẻ đối tác | Khó hiểu phạm vi, thiếu lựa chọn theo mục đích | Tách mục đích độc lập và giải thích hệ quả |
| **Tái hỏi liên tục** | Hỏi lại mỗi lần mở ứng dụng sau khi từ chối | Tạo mệt mỏi nhằm đổi quyết định | Lưu lựa chọn hợp lệ và chỉ hỏi lại khi có lý do thích hợp |
| **Ngôn ngữ hai nghĩa** | “Tắt không theo dõi” với công tắc bật | Người dùng dễ hiểu ngược trạng thái | Dùng nhãn khẳng định rõ: “Cho phép quảng cáo cá nhân hóa” |
| **Đồng ý giả** | Nút “Tắt theo dõi” nhưng SDK vẫn gửi sự kiện | Giao diện không phản ánh xử lý thực tế | Chặn ngay tại nguồn, xác minh luồng bên nhận |
| **Chặn dịch vụ sai mục đích** | Bắt đồng ý phân tích quảng cáo mới được đọc tài liệu | Có thể tạo ràng buộc không phù hợp hoặc ảnh hưởng tính tự nguyện | Tách tính năng cốt lõi và xử lý tùy chọn khi cần |
| **Chôn cất quyền rút lại** | Chỉ tìm được cách đổi lựa chọn sau nhiều màn hình ẩn | Làm mất khả năng thay đổi thực chất | Có điểm truy cập ổn định trong phần cài đặt quyền riêng tư |

**Lưu ý:** Bảng là công cụ phát hiện rủi ro UX. Kết luận hành vi cụ thể có vi phạm pháp luật hay không phải dựa trên quy định áp dụng, loại xử lý, người dùng, ngữ cảnh và bằng chứng.

### 5.1. Cẩn trọng với lời giải thích “để miễn phí dịch vụ”

Một sản phẩm có thể có mô hình kinh doanh phụ thuộc quảng cáo, thuê bao hoặc nhiều gói dịch vụ. Tuy nhiên, **mô hình thương mại không tự giải quyết câu hỏi sự đồng ý có tự nguyện hay không** và không tự làm mọi hình thức theo dõi cần thiết cho hợp đồng.

Khi có lựa chọn “trả phí hoặc đồng ý”, cần đánh giá chuyên môn theo pháp luật và hoàn cảnh cụ thể, gồm dịch vụ tương đương, khả năng lựa chọn thực tế, hệ quả đối với cá nhân và yêu cầu liên quan. Không dùng bài học này để kết luận mặc định mọi mô hình như vậy đều hợp lệ hoặc đều bất hợp lệ.

### 5.2. Không dùng quyền truy cập thiết bị để thay thế đồng ý về mục đích

Một ứng dụng có thể yêu cầu quyền truy cập vị trí từ hệ điều hành để hiển thị bản đồ. Người dùng cấp quyền cho ứng dụng dùng vị trí **không tự có nghĩa** họ đồng ý chia sẻ lịch sử vị trí cho nhà quảng cáo hoặc dùng để lập hồ sơ dài hạn. Quyền hệ điều hành và cơ sở/điều kiện xử lý dữ liệu cho từng mục đích cần được xét riêng.

## 6. Thiết kế mặc định ưu tiên quyền riêng tư

### 6.1. Tách xử lý cần cho dịch vụ khỏi xử lý tùy chọn

Một sản phẩm nên có **bản đồ mục đích**, ví dụ:

| Mục đích | Dữ liệu có thể liên quan | Vai trò trong hành trình | Thiết kế mặc định cần cân nhắc |
| --- | --- | --- | --- |
| Xác thực tài khoản | Thông tin đăng nhập, trạng thái phiên | Thực hiện và bảo vệ tài khoản | Chỉ xử lý mức cần thiết trên cơ sở phù hợp; minh bạch |
| Giao đơn hàng | Mã đơn, địa chỉ khi chọn giao, liên hệ phù hợp | Thực hiện yêu cầu giao dịch | Không hỏi địa chỉ trước khi cần; không gửi trường thừa |
| Gửi thông báo trạng thái đơn | Mã đơn và kênh liên hệ cần thiết | Thực hiện thông báo giao dịch | Không tự gộp với email tiếp thị |
| Nhận bản tin ưu đãi | Email và lựa chọn tham gia | Mục đích truyền thông riêng | Nếu phải dựa vào opt-in, không kích hoạt khi chưa đồng ý |
| Cá nhân hóa quảng cáo | Sự kiện, định danh và dữ liệu hành vi theo thiết kế | Mục đích có thể độc lập với dịch vụ cốt lõi | Không tự bật khi chưa đủ điều kiện; giảm dữ liệu và người nhận |
| Đo hiệu năng thiết yếu | Sự kiện kỹ thuật, thống kê lỗi phù hợp | Vận hành/an ninh hoặc đo hiệu năng | Xác định đúng cơ sở, tối thiểu hóa và hạn lưu; không gộp với quảng cáo |
| Hiển thị hồ sơ công khai | Tên hiển thị và nội dung được chọn | Tính năng chia sẻ | Ưu tiên phạm vi riêng tư mặc định khi phù hợp; giải thích trước khi công khai |

Đây là **ví dụ phân tích thiết kế**, không khẳng định các hoạt động trong bảng luôn dựa trên cùng một cơ sở pháp lý hay có thể thu tất cả dữ liệu nêu trên.

### 6.2. “Không có lựa chọn” không có nghĩa “từ chối” trong mọi trường hợp

Đối với một mục đích chỉ được xử lý sau khi có sự đồng ý hợp lệ, hệ thống phải xem **chưa đồng ý** là chưa đủ điều kiện để kích hoạt xử lý đó. Về mặt lưu trữ trạng thái, có thể phân biệt **chưa hỏi/chưa quyết định** với **đã từ chối** để tránh hỏi lại vô lý hoặc đưa ra kết luận sai về lịch sử lựa chọn.

Tuy nhiên, không được tự động áp dụng logic này lên hoạt động sử dụng cơ sở khác mà luật cho phép, hoặc biến trạng thái “từ chối quảng cáo” thành “từ chối xử lý đơn hàng”.

### 6.3. Mặc định riêng tư còn liên quan phạm vi công khai

Ví dụ trong nền tảng học tập:

- Hồ sơ mới không tự công khai email cho tất cả người học.
- Tên hiển thị có thể được chọn riêng nếu tính năng học nhóm yêu cầu.
- Tiến độ học hoặc kết quả cá nhân không tự xuất hiện trên bảng xếp hạng công khai nếu chưa có cơ chế phù hợp.
- Không mặc định chia sẻ vị trí hoặc danh bạ để “kết nối bạn học”.

Những quyết định này là một phần của **Privacy by Default**: giới hạn phạm vi thu thập, truy cập và chia sẻ khi chưa có nhu cầu hoặc điều kiện phù hợp.

## 7. Thiết kế giao diện lựa chọn minh bạch và dễ tiếp cận

### 7.1. Tên nút phải nói đúng hành động

Tên như “Chấp nhận quảng cáo cá nhân hóa”, “Từ chối quảng cáo cá nhân hóa”, “Lưu lựa chọn” thường dễ hiểu hơn “Tôi đồng ý”, “Tiếp tục” hoặc những câu phủ định kép.

Giao diện phải phân biệt **“tiếp tục dùng dịch vụ”**, **“lưu tùy chọn”** và **“đồng ý xử lý cho một mục đích”**. Nếu một nút có nhiều tác động, phải giải thích rõ để không khiến thao tác điều hướng bị hiểu thành đồng ý.

### 7.2. Trình bày các phương án tương xứng

Khi một hoạt động thực sự yêu cầu lựa chọn giữa đồng ý và không đồng ý:

- Các phương án cần dễ tìm, không bị che khuất hoặc khiến người dùng nhầm.
- Nội dung từ chối không mang tính gây tội lỗi.
- Có thể xem chi tiết và điều chỉnh từng mục đích khi yêu cầu áp dụng.
- Tránh tạo đường vòng nhiều bước hoặc yêu cầu xác nhận lặp lại để làm khó từ chối.
- Xác nhận lựa chọn rõ ràng, không tự bật lại sau khi chuyển màn hình hoặc cập nhật ứng dụng.

Khả năng tiếp cận (accessibility) là yêu cầu quan trọng: nhãn rõ, độ tương phản, điều hướng bàn phím, trạng thái focus, thông tin cho trình đọc màn hình và hoạt động trên màn hình nhỏ.

### 7.3. Nội dung giải thích theo từng mục đích

Ví dụ:

| Mô tả mơ hồ | Cách diễn đạt rõ hơn |
| --- | --- |
| “Cải thiện dịch vụ” | “Đo số lần chức năng tải bài học bị lỗi để phát hiện và sửa lỗi; xem chi tiết dữ liệu được dùng” |
| “Ưu đãi và đối tác” | “Gửi bản tin khuyến mãi qua email; bạn có thể ngừng nhận trong phần Cài đặt” |
| “Cá nhân hóa trải nghiệm” | “Dùng lịch sử xem bài trong ứng dụng để đề xuất khóa học phù hợp” |
| “Chia sẻ dữ liệu với đối tác” | “Chia sẻ những sự kiện và mã định danh được mô tả cho nhóm nhà cung cấp quảng cáo theo mục đích này” |

Không dùng câu minh họa như một thông báo hợp pháp sẵn có; phải kiểm tra loại dữ liệu, bên nhận, thời gian lưu, quyền và điều kiện thực tế. Ví dụ, nếu một SDK tự động chuyển IP hoặc ID thiết bị, mô tả “chỉ đo số lượt” có thể chưa phản ánh đúng hoạt động.

### 7.4. Thiết kế nhiều lớp nhưng không giấu lựa chọn

Có thể có một lớp tóm tắt và một màn hình “Tùy chỉnh”. Nhưng **không dùng nút “Tùy chỉnh” để biến từ chối thành một mê cung**: nếu luật đòi hỏi cơ chế từ chối ở lớp đầu, phải thực hiện theo đó; nếu không, vẫn cần đánh giá khả năng lựa chọn thực chất và yêu cầu thiết kế công bằng.

Với những mục đích có nhiều nhà cung cấp, phải kiểm tra cách tổ chức danh sách và quyền lựa chọn để người dùng hiểu được phạm vi, không buộc họ mở hàng trăm mục mơ hồ để tìm nút cần thiết.

## 8. Ví dụ HTML: lựa chọn chưa bật sẵn

Đoạn HTML dưới minh họa một màn hình lựa chọn cho **hai mục đích tùy chọn** trong ứng dụng học tập. Nó không thu sự đồng ý hợp lệ một cách tự động; để dùng trong sản phẩm, cần bổ sung cơ sở xử lý, nội dung thông báo, ghi nhận lựa chọn, quyền và tích hợp với các hệ thống xử lý tương ứng.

~~~html
<form method="post" action="/privacy/preferences">
  <h2>Lựa chọn quyền riêng tư</h2>
  <p>
    Các tùy chọn dưới đây không bắt buộc để truy cập bài học.
    Bạn có thể thay đổi trong Cài đặt quyền riêng tư.
  </p>

  <fieldset>
    <legend>Các hoạt động tùy chọn</legend>

    <div>
      <input type="checkbox" id="news" name="marketingEmail"
             value="yes">
      <label for="news">Nhận bản tin khóa học qua email</label>
      <p id="news-desc">
        Chúng tôi dùng địa chỉ email để gửi bản tin nếu bạn chọn tham gia.
      </p>
    </div>

    <div>
      <input type="checkbox" id="recs" name="personalizedRecs"
             value="yes">
      <label for="recs">
        Dùng lịch sử học để gợi ý khóa học trong ứng dụng
      </label>
      <p id="recs-desc">
        Lựa chọn này không quyết định việc bạn có thể học khóa đã mua hay không.
      </p>
    </div>
  </fieldset>

  <button type="submit" name="choice" value="save">Lưu lựa chọn</button>
  <button type="submit" name="choice" value="decline-optional">
    Không tham gia các hoạt động tùy chọn
  </button>
</form>
~~~

Điểm thiết kế:

1. Không có thuộc tính **checked** cho mục đích được minh họa là cần opt-in.
2. Có cách **không tham gia** rõ ràng, không yêu cầu người dùng tích từng ô chỉ để từ chối.
3. Hai mục đích độc lập được mô tả và lựa chọn riêng.
4. Không gắn quyền sử dụng bài học vào hành động đồng ý tiếp thị.
5. Nút “Lưu lựa chọn” cần được máy chủ xử lý chính xác; **không được hiểu thiếu trường gửi lên là đồng ý**.

Để cải thiện khả năng tiếp cận, triển khai thực tế cần liên kết nhãn và phần mô tả với các trường (ví dụ qua quan hệ mô tả phù hợp), xử lý thông báo lỗi/thành công, bảo vệ CSRF, kiểm tra phiên và hiển thị trạng thái lựa chọn hiện tại. Giao diện cần rõ nghĩa khi người dùng quay lại thay đổi lựa chọn.

## 9. Trạng thái lựa chọn và vấn đề “chưa quyết định”

### 9.1. Không chỉ có true/false

Một cờ nhị phân có thể không thể hiện đầy đủ lịch sử:

- **unknown:** Chưa có lựa chọn có thể sử dụng làm bằng chứng cho mục đích đang xét.
- **granted:** Đã có hành động chấp thuận phù hợp và được ghi nhận trong phạm vi điều kiện áp dụng.
- **denied:** Người dùng đã từ chối hoặc rút lựa chọn cho mục đích đang xét.
- **needs_review:** Mục đích, thông báo, nhà cung cấp hoặc các điều kiện đã thay đổi khiến trạng thái cũ chưa thể dùng ngay cho phạm vi mới.

**unknown** và **denied** có thể cùng dẫn đến trạng thái kỹ thuật “không gửi sự kiện quảng cáo” trong một luồng cần opt-in, nhưng **khác nhau về lịch sử và thông điệp giao diện**. Khi người dùng đã từ chối, không nên cứ coi họ là “chưa được hỏi” để hiển thị lời nhắc lặp lại vô hạn.

### 9.2. Vòng đời đề xuất

~~~mermaid
stateDiagram-v2
    [*] --> Unknown
    Unknown --> Granted: Hành động đồng ý hợp lệ
    Unknown --> Denied: Từ chối
    Granted --> Denied: Rút lại
    Denied --> Granted: Đồng ý mới, khi phù hợp
    Granted --> NeedsReview: Mục đích hoặc phạm vi thay đổi
    Denied --> NeedsReview: Mục đích hoặc phạm vi thay đổi
    NeedsReview --> Granted: Lựa chọn hợp lệ cho phạm vi mới
    NeedsReview --> Denied: Không tham gia
~~~

Đây là mô hình thiết kế, không yêu cầu luật nào cũng phải có đúng bốn trạng thái. Với hoạt động có **cơ sở khác sự đồng ý**, cần mô hình quyền hoặc quy trình riêng; không ép mọi xử lý vào sơ đồ “Granted/Denied”.

### 9.3. Định nghĩa phạm vi của một lựa chọn

Một lựa chọn nên có khả năng gắn với:

| Thuộc tính | Câu hỏi |
| --- | --- |
| **purpose_id** | Mục đích cụ thể nào? |
| **purpose_version** | Mô tả/điều kiện của mục đích tại thời điểm người dùng quyết định? |
| **subject_reference** | Trạng thái thuộc người hoặc tài khoản nào, với mức định danh cần thiết? |
| **choice_status** | Chưa xác định, đã đồng ý, đã từ chối hay cần xem xét lại? |
| **captured_at** | Lựa chọn được ghi nhận khi nào? |
| **collection_surface** | Ở ứng dụng, web, email, thiết bị hoặc luồng nào? |
| **notice_reference** | Nội dung thông báo và danh sách mục đích đã được trình bày? |
| **effective_from** | Từ thời điểm nào các luồng xử lý phải thay đổi? |
| **recipients_scope** | Các hệ thống hoặc nhóm nhà cung cấp nào nằm trong phạm vi? |
| **evidence** | Bằng chứng tối thiểu có thể xác minh được tính hợp lệ, không thu dư dữ liệu? |

Không nên lưu toàn bộ thông tin thiết bị, địa chỉ IP chi tiết hoặc ảnh chụp màn hình chứa dữ liệu cá nhân trong hồ sơ lựa chọn nếu không cần thiết hoặc không có cơ sở phù hợp. **Chứng minh lựa chọn** không có nghĩa lập thêm một kho theo dõi cá nhân vô hạn.

## 10. Thực thi lựa chọn trong kỹ thuật: kiểm soát ở nguồn

Một luồng xin sự đồng ý có thể thất bại theo nhiều cách: màn hình hiển thị chính xác nhưng script tải quá sớm; giao diện lưu trạng thái nhưng API không kiểm tra; nhà cung cấp vẫn giữ sự kiện trong queue; hoặc người dùng rút lại nhưng những SDK đang chạy không nhận thông báo thay đổi.

### 10.1. Nguyên tắc kỹ thuật

1. **Phân loại mục đích trước:** Chỉ những hoạt động được xác định là cần lựa chọn theo điều kiện áp dụng mới dùng cơ chế chặn/cho phép tương ứng.
2. **Không kích hoạt sớm:** Đối với luồng phải có sự đồng ý trước xử lý, chặn thu thập và chuyển dữ liệu tùy chọn cho đến khi có trạng thái hợp lệ.
3. **Kiểm tra ở máy chủ:** Không dựa vào checkbox hoặc mã JavaScript phía client như bằng chứng duy nhất cho việc được quyền gửi dữ liệu.
4. **Tách mục đích:** Một trạng thái đồng ý bản tin không tự cấp quyền dùng dữ liệu cho quảng cáo hoặc huấn luyện mô hình.
5. **Phạm vi thiết bị/tài khoản:** Xác định việc đồng bộ lựa chọn giữa web, mobile, thiết bị mới và trạng thái đăng nhập theo cơ chế phù hợp.
6. **Có cơ chế rút lại:** Dừng luồng đang diễn ra, xử lý hàng đợi và phối hợp với bên nhận theo nghĩa vụ.
7. **Giám sát và kiểm thử:** Xác minh request thực sự phát ra trước/sau lựa chọn và sau khi đổi trạng thái.

### 10.2. Ví dụ TypeScript: chặn sự kiện tùy chọn

Đoạn mã dưới đây chỉ minh họa **gating tại một dịch vụ**. Nó không tự tạo sự đồng ý hợp lệ, không mô tả đầy đủ giao thức xác thực người dùng và không thay thế phân tích cơ sở xử lý.

~~~ts
type OptionalPurpose = "marketing_email" | "personalized_recs";
type ChoiceStatus = "unknown" | "granted" | "denied" | "needs_review";

type PurposeChoice = {
  purpose: OptionalPurpose;
  status: ChoiceStatus;
  version: string;
};

type OptionalEvent = {
  purpose: OptionalPurpose;
  name: string;
  properties: Record<string, string | number | boolean>;
};

// Đây chỉ là trạng thái ví dụ trong bộ nhớ.
// Ứng dụng thật phải có nguồn trạng thái đã xác thực và cơ chế đồng bộ an toàn.
const choiceByPurpose: Record<OptionalPurpose, PurposeChoice> = {
  marketing_email: {
    purpose: "marketing_email",
    status: "unknown",
    version: "marketing-v1"
  },
  personalized_recs: {
    purpose: "personalized_recs",
    status: "unknown",
    version: "recs-v1"
  }
};

const approvedVersions: Record<OptionalPurpose, string> = {
  marketing_email: "marketing-v1",
  personalized_recs: "recs-v1"
};

function mayProcessOptional(purpose: OptionalPurpose): boolean {
  const choice = choiceByPurpose[purpose];
  return choice.status === "granted" &&
    choice.version === approvedVersions[purpose];
}

async function dispatchOptionalEvent(event: OptionalEvent):
  Promise<"sent" | "blocked"> {
  // Quyết định được kiểm tra ngay trước khi chuyển dữ liệu.
  if (!mayProcessOptional(event.purpose)) return "blocked";

  // Một dịch vụ phía server thật phải kiểm tra lại quyền/mục đích
  // và chỉ chuyển dữ liệu đã được phép theo data contract.
  await sendToPurposeSpecificService(event);
  return "sent";
}

async function sendToPurposeSpecificService(
  event: OptionalEvent
): Promise<void> {
  // Hàm minh họa: triển khai thật phải có kiểm tra xác thực,
  // allowlist trường dữ liệu, bên nhận và giới hạn thời hạn lưu.
  void event;
}

function applyChoice(
  purpose: OptionalPurpose,
  status: "granted" | "denied",
  version: string
): void {
  if (version !== approvedVersions[purpose]) {
    choiceByPurpose[purpose] = {
      purpose, status: "needs_review", version
    };
    return;
  }
  choiceByPurpose[purpose] = { purpose, status, version };
  // Nếu denied, hệ thống thật còn phải phối hợp dừng các luồng,
  // xử lý queue và những nhà cung cấp tương ứng.
}
~~~

**Giới hạn của ví dụ:** Trạng thái trong bộ nhớ không bền vững, không hỗ trợ nhiều người dùng, có rủi ro race condition giữa kiểm tra và gửi, không xác minh chứng cứ đồng ý và không xử lý dữ liệu đã chuyển trước khi rút lại. Trong sản phẩm thật, cần kiểm tra trạng thái **gắn với đúng chủ thể, mục đích, phiên bản và thời điểm** ở ranh giới hệ thống phù hợp; cân nhắc hàng đợi, retry, khóa/cơ chế đồng bộ, phản hồi nhà cung cấp và cơ chế loại bỏ sự kiện không còn điều kiện xử lý.

### 10.3. Trạng thái “tắt” phải có hiệu lực trước khi tải SDK

Đối với SDK tùy chọn yêu cầu đồng ý trước, việc tải một script bên thứ ba có thể **tự phát sinh request, thu metadata hoặc ghi cookie** ngay khi tải, trước cả lệnh gửi sự kiện do ứng dụng gọi. Vì vậy không đủ để chỉ đặt:

~~~text
if (consent) {
  analytics.track("page_view");
}
~~~

Nếu thư viện đã khởi tạo và gửi dữ liệu trước đó. Thiết kế cần kiểm tra **thời điểm tải script**, thứ tự khởi tạo, cấu hình mặc định, chế độ consent do nhà cung cấp hỗ trợ và request thực tế. Khi không thể kiểm soát một SDK để đáp ứng yêu cầu, cân nhắc không tải hoặc thay đổi giải pháp.

### 10.4. Server, queue và job nền cũng phải tuân thủ

Một số dữ liệu được gửi qua:

- API từ web hoặc ứng dụng.
- Các sự kiện ghi vào message queue.
- Tác vụ đồng bộ định kỳ từ cơ sở dữ liệu.
- Batch export cho nhà cung cấp tiếp thị.
- Email campaign đã xếp lịch.
- Kho phân tích hoặc hệ thống huấn luyện mô hình.

Nếu người dùng thay đổi lựa chọn, chỉ cập nhật giao diện là chưa đủ. Cần có đường truyền thay đổi trạng thái, cơ chế xử lý các event đã xếp hàng, kiểm tra trước khi gửi, hạn lưu và biện pháp tại bên nhận. Không nên hứa mọi dữ liệu đã được gửi trước khi rút lại sẽ tự động biến mất; nghĩa vụ xử lý dữ liệu cũ phải được đánh giá riêng.

## 11. Cookie, SDK, đo lường và lựa chọn trên nhiều kênh

### 11.1. Đừng coi mọi cookie là một mục đích giống nhau

Một trang web có thể dùng thông tin lưu trên thiết bị hoặc các cơ chế theo dõi cho những mục đích khác nhau:

| Nhóm chức năng | Ví dụ | Việc cần đánh giá |
| --- | --- | --- |
| Phiên đăng nhập | Duy trì trạng thái đăng nhập | Tính cần thiết, cơ sở xử lý, bảo mật, thời hạn và nghĩa vụ riêng về truy cập/lưu trên thiết bị |
| Lưu lựa chọn quyền riêng tư | Ghi nhớ quyết định của người dùng | Giảm dữ liệu, phạm vi, thời hạn, khả năng thay đổi |
| Phân tích hiệu năng | Đo lỗi, tốc độ và lượt sử dụng | Mức định danh, công cụ, điều kiện pháp lý và phương án tổng hợp ít dữ liệu hơn |
| Cá nhân hóa nội dung | Dùng hành vi để đề xuất nội dung | Mục đích, loại dữ liệu, mức theo dõi và lựa chọn phù hợp |
| Quảng cáo/đo lường đa nền tảng | Định danh hoặc sự kiện được chia sẻ cho nhà cung cấp | Điều kiện xin đồng ý khi áp dụng, vai trò bên nhận, theo dõi và lưu giữ |

Việc một dữ liệu “không phải cookie” mà là local storage, SDK event, device ID hoặc fingerprint không tự loại nó khỏi các yêu cầu pháp lý liên quan. Ngược lại, không thể kết luận mọi thông tin dùng cho phiên cần có cùng cơ chế đồng ý như quảng cáo. Cần đánh giá **hoạt động cụ thể và khung pháp luật áp dụng**.

### 11.2. Kiểm thử ngay cả trước khi người dùng lựa chọn

Một bài kiểm tra quan trọng:

1. Mở trang trong trạng thái phiên mới, chưa có lựa chọn.
2. Kiểm tra request mạng và dữ liệu lưu trên thiết bị phát sinh trước khi thao tác.
3. Từ chối hoạt động tùy chọn, tải lại trang và kiểm tra lần nữa.
4. Chỉ bật một mục đích, kiểm tra chỉ những luồng liên quan được kích hoạt.
5. Rút lại, tải lại, đăng nhập lại và kiểm tra hành vi các hệ thống nhận.

Không nên gửi dữ liệu cá nhân thật vào công cụ thử nghiệm không được kiểm soát. Hãy dùng môi trường, tài khoản và dữ liệu kiểm thử phù hợp để xác minh payload thực tế.

### 11.3. Đồng bộ lựa chọn giữa thiết bị

Một người có thể dùng web, iOS, Android và trình duyệt khác. Cần xác định:

- Trạng thái lựa chọn áp dụng cho **tài khoản**, **thiết bị**, **trình duyệt** hay một tổ hợp phù hợp?
- Nếu người dùng chưa đăng nhập, hệ thống xử lý trạng thái thế nào?
- Nếu cùng một tài khoản có hai thiết bị với trạng thái khác nhau, điều gì được ưu tiên và dựa vào bằng chứng nào?
- Khi tài khoản bị xóa, dữ liệu lựa chọn được xử lý ra sao theo nghĩa vụ lưu giữ?
- Khi cập nhật mục đích hoặc danh sách nhà cung cấp, trạng thái nào cần xem xét lại?

Không nên “đồng bộ” bằng cách âm thầm kết hợp định danh giữa thiết bị vượt phạm vi người dùng đã được thông tin và điều kiện xử lý áp dụng. **Khả năng quản lý lựa chọn phải được thiết kế cùng với nguyên tắc tối thiểu hóa định danh.**

## 12. Người dùng thay đổi ý định: rút lại, sửa lựa chọn và phản đối

### 12.1. Nơi để người dùng quay lại

Một hành trình có thể gồm:

1. Người dùng mở **Cài đặt quyền riêng tư**.
2. Xem các mục đích và trạng thái đang có hiệu lực.
3. Tắt một hoặc nhiều hoạt động trong phạm vi có thể điều khiển.
4. Xác nhận thay đổi bằng thao tác đơn giản, không bị cản trở vô lý.
5. Hệ thống thông báo rõ trạng thái đã được áp dụng và các giới hạn liên quan.

Khi là quyền rút lại sự đồng ý, cơ chế phải tuân thủ các điều kiện cụ thể theo luật áp dụng. Khi là quyền phản đối hoặc hạn chế xử lý theo cơ sở khác, cần đánh giá và vận hành quy trình riêng; không coi các quyền là một công tắc kỹ thuật giống nhau.

### 12.2. Điều gì xảy ra sau rút lại?

Một hệ thống tốt phải xác định:

- **Thu thập mới:** Luồng thu cho mục đích đã rút cần ngừng khi nghĩa vụ yêu cầu.
- **Truyền mới:** Không tiếp tục đẩy sự kiện qua SDK, API hoặc hàng đợi chỉ vì đã xếp lịch.
- **Xử lý đang chạy:** Các tác vụ nền, chiến dịch hoặc mô hình phải được rà soát cách dừng/hạn chế trong phạm vi yêu cầu.
- **Dữ liệu đã lưu:** Xem có cần xóa, hạn chế, giữ lại theo một cơ sở hợp lệ khác hoặc thực hiện quyền tương ứng không.
- **Bên nhận:** Phối hợp các processor/đối tác theo nghĩa vụ và vai trò thực tế.
- **Bằng chứng:** Lưu đủ thông tin để chứng minh đã tiếp nhận và thực hiện lựa chọn mà không giữ dữ liệu không cần thiết.

Với các dữ liệu đã xử lý **hợp lệ trước khi rút lại**, pháp luật có thể có quy tắc riêng về tác động của việc rút lại và quyền xóa. Không hứa hoặc giả định rằng việc rút lại luôn làm mọi hoạt động đã hoàn thành trở nên bất hợp pháp hoặc toàn bộ bản sao phải bị xóa ngay lập tức.

### 12.3. Tránh việc “từ chối rồi bị hỏi lại”

Một người đã từ chối quảng cáo không nên liên tục gặp màn hình yêu cầu đồng ý mỗi khi chuyển trang hoặc mở ứng dụng. Cơ chế ghi nhớ lựa chọn cần cân bằng việc tôn trọng quyết định, giới hạn lưu giữ, cập nhật thông tin thực sự cần thiết và những điều kiện pháp lý khi mục đích hoặc phạm vi thay đổi.

## 13. Minh bạch và bằng chứng lựa chọn

### 13.1. Chứng minh đúng điều gì?

Đối với những hoạt động dựa vào sự đồng ý, tổ chức có thể cần chứng minh **người liên quan đã được cung cấp thông tin gì, đã thực hiện hành động nào, trong phạm vi mục đích nào và khi nào** theo luật áp dụng. Bằng chứng phải phản ánh trải nghiệm thực tế, không chỉ là cột “consent=true” được nhập thủ công.

Một bản ghi tối thiểu có thể mô tả:

~~~yaml
purpose_id: "course_marketing_email"
purpose_version: "v2"
choice_status: "denied"
subject_reference: "pseudonymous-account-reference"
captured_at: "Thời điểm được ghi nhận theo hệ thống"
collection_surface: "web-privacy-settings"
notice_reference: "Bản thông báo quyền riêng tư tương ứng"
effective_from: "Thời điểm đồng bộ lựa chọn có hiệu lực"
evidence_scope: "Chỉ metadata cần chứng minh lựa chọn"
retention: "Theo thời hạn và nghĩa vụ đã đánh giá"
review_trigger:
  - "Thay đổi mục đích"
  - "Thay đổi bên nhận"
  - "Thay đổi điều kiện pháp lý áp dụng"
~~~

Đây là **mẫu quản trị minh họa**, không phải cấu trúc phải dùng ở mọi hệ thống. Giá trị **subject_reference** phải được thay bằng cơ chế định danh thật theo quyền và phạm vi cần thiết; không đưa khóa bí mật, token phiên hoặc thông tin nhận dạng nhạy cảm vào tài liệu mẫu.

### 13.2. Những vấn đề cần tránh

- Chỉ lưu ngày giờ mà không biết người dùng đã được xem **mục đích phiên bản nào**.
- Lưu “đồng ý tất cả” nhưng không có danh sách những mục đích và bên nhận được bao phủ.
- Ghi trạng thái “granted” từ việc người dùng **im lặng hoặc đóng banner** khi luật yêu cầu hành động khẳng định.
- Gán cùng một lựa chọn cho những tài khoản khác nhau do nhầm định danh.
- Giữ ảnh chụp màn hình, IP hoặc dữ liệu nhận dạng chi tiết không có mục đích/bằng chứng phù hợp.
- Không ghi nhận thời điểm rút lại hoặc không truyền thay đổi đến hệ thống liên quan.

### 13.3. Ai cần truy cập bằng chứng?

Không phải mọi nhóm kinh doanh đều cần xem lịch sử lựa chọn đầy đủ của từng cá nhân. Có thể phân quyền cho nhóm hỗ trợ, quyền riêng tư và hệ thống thực thi đúng phần cần thiết; nhóm phân tích có thể sử dụng tỷ lệ tổng hợp khi phù hợp. **Bản ghi lựa chọn cũng là dữ liệu cần được bảo vệ và quản lý vòng đời.**

## 14. Liên hệ với toàn bộ vòng đời dữ liệu

Đồng ý và lựa chọn không bắt đầu cũng không kết thúc ở một popup.

| Giai đoạn | Câu hỏi về mặc định và không ép buộc | Kiểm soát đề xuất |
| --- | --- | --- |
| **Xác định mục đích** | Hoạt động tùy chọn nào thực sự cần cơ chế đồng ý hoặc quyền lựa chọn riêng? | Bản đồ mục đích – cơ sở xử lý – quyền liên quan |
| **Thiết kế biểu mẫu** | Có trường không cần thiết đang bị đánh dấu bắt buộc không? | Giảm thu thập, chỉ hỏi khi cần, nhãn rõ |
| **Thông báo** | Người dùng hiểu loại dữ liệu, mục đích, bên nhận và hệ quả không? | Thông tin theo ngữ cảnh, nhiều lớp phù hợp |
| **Trạng thái ban đầu** | SDK/script có xử lý dữ liệu tùy chọn trước khi đủ điều kiện không? | Không kích hoạt sớm, kiểm tra lưu lượng |
| **Thu thập** | Có thể từ chối mục đích tùy chọn mà vẫn thực hiện công việc chính không? | Tách mục đích, không chặn sai hành trình |
| **Truyền/nhận** | API và đối tác có kiểm tra trạng thái theo mục đích không? | Data contract, phân quyền và gating |
| **Sử dụng/phân tích** | Dữ liệu có bị tái sử dụng ngoài phạm vi đã lựa chọn không? | Phân vùng mục đích, audit và quản lý thay đổi |
| **Chia sẻ** | Bên nhận có mục đích riêng hoặc nhà thầu phụ không? | Đánh giá vai trò, điều kiện chia sẻ và giới hạn xử lý |
| **Lưu giữ** | Dữ liệu tùy chọn có bị giữ cùng dữ liệu giao dịch vô thời hạn không? | Lịch lưu theo mục đích và từng loại bản sao |
| **Rút lại/quyền** | Việc thay đổi có đến queue, job, SDK và nhà cung cấp không? | Luồng đồng bộ, xử lý yêu cầu và bằng chứng |
| **Xóa** | Có thể xóa hoặc hạn chế dữ liệu theo phạm vi hợp lệ không? | Truy vết bản sao, backup, dữ liệu suy luận |
| **Rà soát** | Đã thay nội dung lựa chọn hoặc thêm mục đích mới chưa? | Kiểm soát phiên bản và đánh giá lại khi cần |

### 14.1. Lựa chọn không thay thế giới hạn mục đích

Ngay cả khi một người đã đồng ý với một hoạt động, tổ chức vẫn cần hạn chế **dữ liệu được xử lý**, **bên nhận**, **thời hạn** và **mục đích** tương ứng. Một sự đồng ý cho nhận bản tin qua email không phải là sự cho phép lưu toàn bộ lịch sử vị trí hoặc chia sẻ thông tin sức khỏe với mọi đối tác.

### 14.2. Lựa chọn không thay thế quyền được thông tin và quyền khác

Đối với một số hoạt động không dựa trên sự đồng ý, cá nhân vẫn có thể có quyền được thông tin, truy cập, chỉnh sửa, xóa, hạn chế hoặc phản đối theo luật áp dụng. Không nên thiết kế một trang “Quản lý đồng ý” như thể đây là **nơi duy nhất** để cá nhân thực hiện mọi quyền về dữ liệu cá nhân.

### 14.3. Dữ liệu đã thu trước khi có lựa chọn

Nếu phát hiện một SDK đã gửi dữ liệu trước khi có điều kiện xử lý phù hợp, việc sửa giao diện cho tương lai chưa đủ. Cần xem dữ liệu **đã gửi tới đâu, bên nào giữ, có thể ngừng xử lý hoặc xóa theo yêu cầu nào và có phát sinh nghĩa vụ xử lý sự cố** hay không.

## 15. Quy trình review Privacy by Design trước khi phát hành

### 15.1. Sàng lọc lựa chọn theo mục đích

Trước khi đội UX vẽ banner hoặc popup, nhóm sản phẩm và người phụ trách quyền riêng tư cần xác định:

1. Hoạt động nào có dữ liệu cá nhân, dữ liệu được thu từ đâu và đến những bên nào?
2. Mục đích nào cần để thực hiện dịch vụ, mục đích nào độc lập hoặc tùy chọn?
3. Mỗi mục đích dựa vào cơ sở/điều kiện xử lý nào theo luật áp dụng?
4. Khi nào cần sự đồng ý; khi nào cần quyền phản đối, hạn chế hoặc chỉ cần minh bạch theo quy định?
5. Loại dữ liệu, độ chi tiết và thời hạn có thể giảm được không?
6. Khi người dùng không đồng ý một hoạt động, sản phẩm hoạt động thế nào?
7. Có rủi ro liên quan trẻ em, dữ liệu nhạy cảm, theo dõi lâu dài, liên kết nhiều nguồn hoặc xử lý tự động đáng kể không?

Không lấy yêu cầu “thiết kế banner đồng ý” làm bằng chứng rằng tất cả các mục đích bên trong banner đều phải hoặc có thể dựa vào sự đồng ý. **Phải phân tích cơ sở xử lý trước khi thiết kế biểu mẫu lựa chọn.**

### 15.2. Vòng đánh giá và triển khai

~~~mermaid
flowchart TD
    A[Liệt kê mục đích, dữ liệu và bên nhận] --> B[Xác định cơ sở xử lý và quyền tương ứng]
    B --> C[Thiết kế mặc định, thông báo và các lựa chọn]
    C --> D[Đánh giá tính tự nguyện, rõ ràng và khả năng tiếp cận]
    D --> E[Đưa trạng thái vào API, SDK, queue và đối tác]
    E --> F[Kiểm thử trước lựa chọn, đồng ý, từ chối và rút lại]
    F --> G{Giao diện và dữ liệu thực tế có khớp?}
    G -- Không --> H[Sửa luồng và kiểm thử lại]
    H --> F
    G -- Có --> I[Phê duyệt, ghi bằng chứng và phát hành]
    I --> J[Theo dõi thay đổi mục đích và nhà cung cấp]
~~~

### 15.3. Khi nào cần đánh giá tác động?

**Privacy Impact Assessment (PIA)** hoặc, ở khung pháp luật có quy định tương ứng, **Data Protection Impact Assessment (DPIA)** có thể cần được xem xét khi:

- Theo dõi hành vi hoặc vị trí chi tiết trên quy mô đáng kể.
- Sử dụng thông tin nhạy cảm hoặc thông tin của nhóm dễ bị tổn thương.
- Liên kết dữ liệu từ nhiều dịch vụ để lập hồ sơ, suy luận cá nhân.
- Chuyển cho nhiều nhà cung cấp với các mục đích độc lập.
- Đưa ra quyết định tự động có khả năng tác động đáng kể tới cá nhân.
- Có rủi ro một nhóm người không thể thực sự từ chối trong bối cảnh dịch vụ.

Đánh giá nên xem mức cần thiết, tính tương xứng, kỳ vọng của cá nhân, cách trình bày lựa chọn, rủi ro gây hại, khả năng giảm dữ liệu và biện pháp kỹ thuật. **Điều kiện phải thực hiện PIA/DPIA, hình thức và thủ tục phụ thuộc pháp luật áp dụng**; danh sách này chỉ là gợi ý sàng lọc rủi ro.

## 16. Các tình huống thực hành

### Tình huống A — Banner có nút đồng ý nổi bật, từ chối khó tìm

Một website hiển thị “Chấp nhận tất cả” màu nổi, còn từ chối nằm trong màn hình tùy chỉnh với nhiều mục và yêu cầu xác nhận lần hai. Người dùng cần đọc tài liệu, không cần quảng cáo cá nhân hóa.

**Phân tích:** Giao diện có nguy cơ tạo bất cân xứng và cản trở quyết định từ chối. Cần xác định những hoạt động nào thực sự cần xin đồng ý, yêu cầu về cách trình bày và khả năng từ chối theo luật áp dụng.

**Hướng xử lý:** Cung cấp phương án rõ ràng, nhãn trung lập, giảm số bước không cần thiết, tách mục đích độc lập, kiểm tra khả năng tiếp cận và bảo đảm SDK tùy chọn chưa gửi dữ liệu trước khi đủ điều kiện xử lý.

**Bài học:** Quyết định hợp lệ phải dựa trên **khả năng lựa chọn thực chất** và hành vi xử lý đúng, không chỉ việc có xuất hiện một nút “Tùy chỉnh”.

### Tình huống B — Ứng dụng học tập buộc đồng ý tiếp thị mới đăng ký

Biểu mẫu đăng ký khóa học gồm email, mật khẩu và một checkbox đã tích sẵn: “Đồng ý nhận bản tin, cá nhân hóa quảng cáo và chia sẻ thông tin với các đối tác”. Bỏ dấu tích khiến nút đăng ký bị vô hiệu hóa.

**Phân tích:** Cần tách dữ liệu phục vụ tạo tài khoản với hoạt động tiếp thị, quảng cáo và chia sẻ. Dấu tích sẵn có thể không đáp ứng yêu cầu hành động khẳng định trong trường hợp phải opt-in; việc chặn dịch vụ chính cần được đánh giá về tính tự nguyện và căn cứ pháp lý.

**Hướng xử lý:** Thiết kế dữ liệu tài khoản tối thiểu; tách các mục đích độc lập, dùng cơ chế lựa chọn phù hợp, kiểm tra luồng đăng ký hoạt động khi người dùng không tham gia mục đích tùy chọn, đồng thời xác minh trạng thái của SDK và email marketing.

**Bài học:** Một sản phẩm có thể cần email để đăng nhập, nhưng **không thể lấy lý do đó để tự coi người dùng đã đồng ý nhận mọi nội dung quảng cáo**.

### Tình huống C — Người dùng từ chối, SDK vẫn gửi sự kiện

Người dùng chọn “Không tham gia phân tích hành vi”. Giao diện lưu trạng thái **denied**, nhưng SDK được tải ngay khi ứng dụng khởi động và tự gửi user ID, IP và danh sách màn hình đã xem.

**Phân tích:** Dòng dữ liệu thực tế không khớp với lựa chọn. Một cờ trong cơ sở dữ liệu không ngăn được quá trình khởi tạo SDK hoặc các event tự phát.

**Hướng xử lý:** Đánh giá mục đích và điều kiện xử lý của dữ liệu SDK; cấu hình để không tải/không gửi trước khi đủ điều kiện đối với hoạt động cần opt-in; kiểm thử mọi trạng thái; truy vết dữ liệu đã chuyển, phối hợp bên nhận theo nghĩa vụ áp dụng; thêm bài kiểm tra tự động cho lần chạy đầu và lần rút lại.

**Bài học:** **Ưu tiên chặn ở nguồn** thay vì chỉ ẩn dữ liệu trên dashboard sau khi đã gửi.

### Tình huống D — Đồng ý dễ, rút lại phải gọi tổng đài

Một ứng dụng cho bật bản tin bằng một nút ở màn hình đầu. Nhưng muốn ngừng, người dùng phải liên hệ tổng đài, chờ nhiều ngày và trả lời câu hỏi giữ chân khách.

**Phân tích:** Hành trình thay đổi ý định có nguy cơ gây cản trở không phù hợp; cần xem yêu cầu rút lại sự đồng ý và thời hạn thực thi theo luật áp dụng.

**Hướng xử lý:** Cung cấp cơ chế trong Cài đặt quyền riêng tư hoặc kênh phù hợp có mức thuận tiện tương xứng; thực thi trên danh sách gửi, chiến dịch đã lập lịch, các nhà cung cấp và hệ thống đồng bộ; lưu bằng chứng tối thiểu về trạng thái có hiệu lực.

**Bài học:** **Có quyền thay đổi thực sự** mới làm lựa chọn có ý nghĩa lâu dài.

### Tình huống E — Người dùng cấp quyền vị trí cho bản đồ

Ứng dụng du lịch xin quyền truy cập vị trí để hiển thị điểm tham quan gần người dùng. Người dùng cấp quyền “chỉ khi dùng ứng dụng”. Ứng dụng sau đó dùng lịch sử vị trí để phân nhóm quảng cáo và chia sẻ cho nền tảng khác.

**Phân tích:** Quyền vị trí ở hệ điều hành là điều kiện kỹ thuật truy cập cảm biến, không tự thay thế việc xác định **mục đích và cơ sở xử lý** cho quảng cáo hoặc chia sẻ. Việc lưu lịch sử dài hạn cũng cần đánh giá khác với tính toán điểm gần nhất trong phiên.

**Hướng xử lý:** Giảm độ chính xác và thời gian giữ, tính toán cục bộ khi khả thi, tách xử lý vị trí phục vụ bản đồ khỏi xử lý quảng cáo, minh bạch và cung cấp lựa chọn phù hợp; kiểm tra dữ liệu ở hệ thống nhận và loại trừ luồng phụ khi không đủ điều kiện.

**Bài học:** “Đã cho phép thiết bị truy cập” không đồng nghĩa “đã chấp thuận mọi cách dùng dữ liệu tạo ra từ quyền đó”.

### Tình huống F — Từ chối quảng cáo nhưng thông báo đơn hàng cũng bị tắt

Một nền tảng bán hàng có duy nhất cờ **marketingAllowed**. Khi người dùng tắt tiếp thị, hệ thống cũng ngừng gửi thông báo quan trọng về việc giao đơn, bởi cả hai loại email được gắn với cùng trạng thái.

**Phân tích:** Hai hoạt động khác nhau đã bị gộp vào một cơ chế. Điều kiện và cơ sở xử lý của thông báo giao dịch có thể khác với mục đích quảng cáo, tùy trường hợp pháp lý và dịch vụ.

**Hướng xử lý:** Xây dựng danh mục mục đích và quy tắc kỹ thuật riêng, định nghĩa chính xác email nào là giao dịch và email nào là tiếp thị, cập nhật dữ liệu lựa chọn, kiểm thử các trạng thái và thông tin cho người dùng.

**Bài học:** Tôn trọng quyền lựa chọn không có nghĩa **vô hiệu hóa nhầm các hoạt động khác**; cần phân biệt mục đích và cơ sở xử lý.

## 17. Bảng kiểm triển khai mặc định và lựa chọn không ép buộc

| Câu hỏi trước khi phát hành | Bằng chứng mong đợi |
| --- | --- |
| Đã phân loại từng mục đích và cơ sở xử lý theo luật áp dụng chưa? | Bản đồ mục đích – dữ liệu – cơ sở và người phê duyệt |
| Mục đích cần opt-in có được chặn trước khi có sự đồng ý hợp lệ không? | Kiểm tra script, SDK, request, cookie và trạng thái ban đầu |
| Đã tách xử lý cần cho dịch vụ khỏi xử lý tùy chọn chưa? | Hành trình người dùng, data contract và quyền truy cập |
| Có dữ liệu nào có thể không thu hoặc giảm độ chính xác không? | Quyết định tối thiểu hóa và biện pháp kỹ thuật |
| Giao diện có giải thích rõ mục đích, dữ liệu và bên nhận không? | Thông báo và kiểm thử khả năng hiểu của người dùng |
| Các nút đồng ý, từ chối và tùy chỉnh có rõ, không gây hiểu nhầm không? | Review UX và đánh giá rủi ro deceptive patterns |
| Việc từ chối có bị nhiều bước, nhắc đi nhắc lại hoặc gây áp lực không? | Kiểm thử đường đi thực tế từ chối/rút lại |
| Người dùng có thể tiếp tục dịch vụ chính khi từ chối mục đích độc lập không? | Kiểm thử chức năng và đánh giá điều kiện pháp lý |
| Mục đích độc lập có lựa chọn riêng khi cần không? | Cấu hình mục đích và trạng thái chi tiết |
| Chưa quyết định và đã từ chối có được phân biệt không? | State machine và mẫu bản ghi lựa chọn |
| Máy chủ có kiểm tra trạng thái theo đúng người, mục đích và phiên bản không? | Kiểm thử API, phân quyền và logic truy cập |
| SDK, queue, batch job và đối tác có thực thi lựa chọn không? | Truy vết dữ liệu và thử nghiệm trước/sau rút lại |
| Có lối quay lại Cài đặt quyền riêng tư dễ thấy không? | Điều hướng và kiểm thử khả năng tiếp cận |
| Có cơ chế xử lý dữ liệu đã gửi trước khi rút lại không? | Quy trình, bản đồ bản sao và phối hợp nhà cung cấp |
| Có thời hạn lưu cho dữ liệu lựa chọn và dữ liệu tùy chọn không? | Retention schedule, chính sách xóa và backup |
| Có phân biệt rút lại đồng ý với quyền phản đối và quyền xóa không? | Quy trình quyền của chủ thể dữ liệu |
| Khi mục đích, SDK hoặc bên nhận thay đổi, có rà soát lựa chọn cũ không? | Hồ sơ quản lý thay đổi và versioning |
| Có kiểm tra dữ liệu nhạy cảm hoặc rủi ro cần PIA/DPIA không? | Hồ sơ sàng lọc và phê duyệt khi phù hợp |

## 18. Những nhầm lẫn thường gặp

**“Chỉ cần để checkbox không tích sẵn là đã hoàn thành bảo vệ quyền riêng tư.”** Chưa đủ. Phải kiểm tra nội dung lựa chọn, cách từ chối, trạng thái ở API, SDK và bên nhận.

**“Không thấy người dùng từ chối nghĩa là họ đã đồng ý.”** Không thể kết luận như vậy; đặc biệt khi điều kiện áp dụng đòi hỏi hành động khẳng định.

**“Mọi xử lý dữ liệu đều phải có nút đồng ý.”** Không đúng như một nguyên tắc chung. Cơ sở xử lý và điều kiện phụ thuộc hoạt động và luật áp dụng; quyền liên quan cũng có thể khác.

**“Mục đích tùy chọn có thể bị gộp vào điều khoản dịch vụ chính.”** Cần đánh giá tính cụ thể, tự nguyện và điều kiện xử lý; việc đưa vào văn bản chung không tự làm lựa chọn hợp lệ.

**“Nút từ chối tồn tại ở đâu đó nên không thể gọi là ép buộc.”** Phải xem khả năng tìm thấy, số bước, tính dễ hiểu và áp lực trong hành trình thực tế.

**“Người dùng tự chọn cung cấp dữ liệu tức đồng ý cho mọi mục đích.”** Không. Một người cung cấp địa chỉ để giao hàng không tự cho phép dùng địa chỉ để quảng cáo vị trí.

**“Đã bật quyền vị trí của điện thoại tức đồng ý chia sẻ vị trí cho đối tác.”** Không tự động. Quyền hệ điều hành và mục đích xử lý/chia sẻ là những vấn đề khác nhau.

**“Rút lại sự đồng ý luôn buộc xóa tất cả dữ liệu, kể cả chứng từ hợp đồng.”** Không thể mặc định; phải đánh giá mục đích, cơ sở, quyền xóa và ngoại lệ theo luật áp dụng.

**“Chỉ cần lưu trường consent=true để chứng minh.”** Chưa đủ nếu không biết mục đích, phiên bản thông báo, hành động và lịch sử rút lại trong phạm vi cần chứng minh.

**“Chặn gọi hàm track là đã chặn mọi thu thập.”** Một SDK có thể gửi dữ liệu khi khởi tạo, thông qua metadata hoặc cơ chế tự động; phải kiểm tra request thật.

**“Từ chối quảng cáo có nghĩa tắt cả email xác nhận đơn.”** Không. Các hoạt động có mục đích/cơ sở khác nhau cần có cơ chế riêng.

**“Một khi được đồng ý thì được giữ vô thời hạn.”** Không. Giới hạn mục đích, tối thiểu hóa và thời gian lưu vẫn phải được xem xét.

## 19. Câu hỏi tự kiểm tra

1. Một website có nút “Đồng ý tất cả” ngay trên banner, còn nút từ chối nằm sau ba màn hình. Bạn cần kiểm tra những yếu tố nào để đánh giá sự lựa chọn có thực chất?
2. Một SDK gửi sự kiện thiết bị khi trang vừa tải, trong khi banner chưa xuất hiện. Vì sao việc bỏ dấu tích khỏi checkbox không khắc phục được vấn đề này?
3. Người dùng tắt quảng cáo cá nhân hóa nhưng vẫn cần nhận email xác nhận đơn hàng. Hãy xác định cách tách mục đích và trạng thái kỹ thuật.
4. Một người đã từ chối bản tin, ứng dụng lại hỏi mỗi lần đăng nhập. Có những cách nào giúp ghi nhớ lựa chọn mà không tạo kho dữ liệu quá mức?
5. Trong hồ sơ lựa chọn, tại sao chỉ có trạng thái true/false là không đủ ở một số kiến trúc?
6. Một ứng dụng xin quyền vị trí để dẫn đường rồi dùng vị trí để suy luận sở thích quảng cáo. Những mục đích, thông báo và điều kiện xử lý nào cần đánh giá riêng?
7. Người dùng đã rút sự đồng ý cho mục đích tiếp thị. Những thành phần nào ngoài giao diện cần nhận và thực thi thay đổi?
8. Khi thêm nhà cung cấp SDK và trường dữ liệu mới, tại sao không thể mặc định sử dụng lại toàn bộ lựa chọn cũ?

**Gợi ý phân tích:** Đối với từng câu hỏi, lần lượt xem **mục đích → cơ sở xử lý → trạng thái mặc định → thông tin và tính tự nguyện → luồng dữ liệu thực tế → bằng chứng → quyền thay đổi/rút lại → thời hạn lưu và bản sao → rà soát khi thay đổi**.

## Kết luận

**Tùy chọn mặc định và thiết kế không ép buộc** không chỉ là việc bỏ tích một ô trên biểu mẫu. Đó là cách bảo đảm người dùng hiểu, có thể quyết định một cách thực chất và có thể thay đổi những lựa chọn liên quan đến dữ liệu cá nhân của mình, trong khi hệ thống không thu thập hoặc chia sẻ dữ liệu vượt phạm vi được phép.

Một triển khai đáng tin cậy cần **xác định cơ sở xử lý theo từng mục đích, mặc định giảm dữ liệu và quyền truy cập, tránh thiết kế gây áp lực, trình bày lựa chọn rõ ràng, không kích hoạt sớm xử lý tùy chọn cần đồng ý, đồng bộ trạng thái đến API/SDK/đối tác, hỗ trợ rút lại, quản lý bằng chứng và hạn lưu**. Khi giao diện và đường đi dữ liệu khớp với nhau, **Privacy by Design** mới trở thành cơ chế bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân, thay vì một thông điệp chỉ xuất hiện lúc đăng ký.
