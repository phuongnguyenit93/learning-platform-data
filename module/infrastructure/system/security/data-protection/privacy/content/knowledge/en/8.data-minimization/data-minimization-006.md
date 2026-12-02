# Không thu thập để dành cho tương lai

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao tư duy **“cứ thu thập trước, biết đâu sau này cần”** tạo rủi ro quyền riêng tư ngay cả khi dữ liệu chưa được sử dụng.
2. Phân biệt dữ liệu cần cho **mục đích hiện tại, xác định được** với dữ liệu chỉ được đề xuất cho một **khả năng tương lai chưa rõ mục đích**.
3. Áp dụng nguyên tắc **tối thiểu hóa dữ liệu (data minimization)** theo loại trường, độ chi tiết, tần suất, số người, nơi nhận và thời gian lưu.
4. Thiết kế luồng **thu thập đúng thời điểm (just-in-time collection)**, hỏi thêm thông tin khi thực sự cần, đồng thời tránh buộc người dùng chia sẻ quá mức để sử dụng chức năng cơ bản.
5. Đánh giá việc thu thập tự động qua SDK, API, log, công cụ phân tích và bên thứ ba; thiết kế cách phát hiện và ngăn dữ liệu ngoài mục đích.
6. Kết hợp giảm thu thập với minh bạch, căn cứ xử lý, quyền của chủ thể dữ liệu, chính sách lưu/xóa và đánh giá tác động quyền riêng tư.

> **Thông điệp chính:** Dữ liệu cá nhân chỉ nên được thu thập khi tổ chức xác định được **mục đích cụ thể và nhu cầu thực tế**, có điều kiện xử lý phù hợp, và lựa chọn lượng dữ liệu ít nhất đủ để đạt mục đích. Khả năng “sau này có thể phân tích”, “có thể sẽ phát triển tính năng” hay “lưu sẵn cho tiện” **không tự chứng minh tính cần thiết**. Khi nhu cầu thật xuất hiện, hãy đánh giá lại và chỉ thu thập phần dữ liệu cần thiết ở thời điểm phù hợp.

## 2. “Thu thập để dành cho tương lai” nghĩa là gì?

### 2.1. Phản mẫu thường gặp

“Thu thập để dành cho tương lai” là cách thiết kế sản phẩm hoặc hệ thống cố ý lấy nhiều dữ liệu cá nhân hơn nhu cầu hiện tại bởi vì tổ chức **chưa biết** sẽ sử dụng như thế nào nhưng kỳ vọng dữ liệu có thể có ích về sau.

Các cách diễn đạt phổ biến:

- “Form đã mở rồi, thêm ngày sinh, địa chỉ và giới tính cũng không tốn mấy công.”
- “Cứ lưu toàn bộ sự kiện và payload, sau này data team sẽ cần.”
- “Thu vị trí chính xác ngay từ đầu; một ngày nào đó sản phẩm có thể triển khai gợi ý gần bạn.”
- “Mặc định đẩy tất cả thuộc tính người dùng sang công cụ phân tích để không phải chỉnh SDK về sau.”
- “Giữ bản chụp giấy tờ mãi vì có thể cần xác minh lại.”
- “Xin quyền camera, micro và danh bạ khi tạo tài khoản để sau này không phải hỏi nữa.”
- “Giữ lịch sử của trẻ trong nhiều năm để sau này có dữ liệu huấn luyện mô hình.”

Điểm chung là **thiếu mục đích đã xác định hoặc thiếu chứng minh rằng lượng dữ liệu đang thu thực sự cần cho mục đích ấy**. Việc có khả năng lưu trữ rẻ, mô hình dữ liệu linh hoạt hay công nghệ phân tích mạnh không biến một nhu cầu tương lai mơ hồ thành nhu cầu hiện tại.

### 2.2. Phân biệt ba trường hợp

| Tình huống | Đặc điểm | Hướng đánh giá |
| --- | --- | --- |
| **Nhu cầu hiện tại, cụ thể** | Chức năng đang vận hành cần một trường dữ liệu để hoàn thành nhiệm vụ | Xác định căn cứ xử lý, thu lượng tối thiểu, bảo vệ và có lịch lưu/xóa |
| **Mục đích đã xác định nhưng thực hiện theo giai đoạn** | Tổ chức có quy trình thật, giải thích được vì sao dữ liệu cần ở giai đoạn nào | Hỏi liệu có thể thu **khi đến giai đoạn cần** thay vì thu tất cả ngay lúc đăng ký |
| **Khả năng tương lai chưa được xác định** | Chưa có tính năng hoặc đầu ra rõ, không biết trường nào thật sự cần | Không thu chỉ để dự phòng; ghi nhận đề xuất và đánh giá khi có nhu cầu cụ thể |

**Không phải cứ sử dụng dữ liệu trong tương lai là sai.** Có những mục đích xác định từ đầu đòi hỏi xử lý theo thời gian, như duy trì tài khoản, thực hiện hợp đồng đang còn hiệu lực hoặc lưu hồ sơ theo nghĩa vụ áp dụng. Tuy nhiên, việc thu sớm và lưu dài phải được chứng minh là cần thiết, tương xứng và có điều kiện phù hợp; nhãn “dùng về sau” không đủ.

### 2.3. Mục đích và mức cần thiết là hai phép kiểm tra

Ví dụ một ứng dụng học tập thông báo rằng dữ liệu sẽ được dùng để “nâng cao chất lượng khóa học”. Đây có thể là hướng mục đích hợp lý, nhưng chưa đủ để buộc mọi học viên cung cấp số điện thoại, địa chỉ nhà, bản chụp giấy tờ và liên tục bật camera.

Cần hỏi tiếp: chất lượng được đo bằng chỉ số gì? Có cần nhận diện từng học viên? Có thể dùng số lượt hoàn tất, phản hồi tự nguyện, thống kê tổng hợp hoặc nghiên cứu trên mẫu phù hợp không?

Mục đích được nêu rõ **không tự cho phép thu mọi dữ liệu có khả năng liên quan**. Mỗi trường, độ chính xác và cách thu đều cần được đánh giá độc lập.

## 3. Vì sao dữ liệu chưa dùng vẫn gây rủi ro?

Việc dữ liệu đã được thu thập và lưu giữ tạo ra **khả năng truy cập, sử dụng, liên kết, tiết lộ hoặc bị xâm phạm**, ngay cả khi đội sản phẩm chưa triển khai tính năng dự kiến.

### 3.1. Tăng hậu quả khi xảy ra sự cố

Cơ sở dữ liệu càng chứa nhiều trường định danh, vị trí, hình ảnh hoặc thông tin riêng tư, thì một sự cố truy cập trái phép càng có thể tiết lộ nhiều hơn. Mã hóa, phân quyền và giám sát làm giảm một số rủi ro, nhưng không loại bỏ mọi nguy cơ từ lỗi cấu hình, lạm dụng quyền, nhà cung cấp hoặc bản xuất bị bỏ quên.

Ví dụ, một dịch vụ chỉ cần email để gửi tài liệu nhưng đã thu cả ngày sinh và địa chỉ nhà. Nếu email bị lộ, tổn hại có thể khác với việc đồng thời lộ cả địa chỉ và thông tin định danh không phục vụ chức năng.

### 3.2. Tăng khả năng liên kết và suy luận

Các trường riêng lẻ có vẻ không nhạy cảm có thể tạo ra hồ sơ chi tiết khi kết hợp: ngày sinh, địa điểm, lịch sử sử dụng, thời gian hoạt động, thiết bị và các lần mua hàng có thể giúp xác định một người hoặc suy luận những đặc điểm mà họ không chủ động công bố.

Khi lưu “để dành”, tổ chức thường không đánh giá đầy đủ **những suy luận tương lai** có thể hình thành từ tổ hợp dữ liệu đó.

### 3.3. Tạo thêm bản sao và chi phí kiểm soát

Dữ liệu đã thu có thể lan sang read replica, backup, cache, log, hàng đợi, search index, kho phân tích, tệp xuất và đối tác. Một trường dữ liệu thêm vào biểu mẫu có thể trở thành nhiều bản sao ở các môi trường khác nhau.

Sau này, khi người dùng yêu cầu truy cập, chỉnh sửa hoặc xóa trong phạm vi quyền áp dụng, việc tìm đủ các nơi lưu trở nên khó khăn hơn. **Không thu ngay từ đầu** thường loại bỏ cả chuỗi công việc bảo vệ và xóa về sau.

### 3.4. Khuyến khích mở rộng mục đích ngoài dự kiến

Nếu dữ liệu có sẵn, các nhóm có thể bị cám dỗ sử dụng cho chiến dịch, phân loại hoặc mô hình mới mà chưa đánh giá lại mục đích, điều kiện xử lý và kỳ vọng của người dùng. Đây là rủi ro **function creep**: dữ liệu dần được dùng cho các mục tiêu rộng hơn mục đích khi thu thập.

### 3.5. Ảnh hưởng niềm tin và khả năng tiếp cận dịch vụ

Một biểu mẫu đòi hỏi quá nhiều thông tin có thể làm người dùng từ bỏ dịch vụ, nhập dữ liệu không chính xác hoặc cảm thấy bị ép chia sẻ để sử dụng một chức năng thiết yếu. Với trẻ em, bệnh nhân, người lao động hoặc người ở quan hệ phụ thuộc, vấn đề tự nguyện và tác động có thể đặc biệt đáng quan tâm.

| Hành vi thu thập | Rủi ro tạo ra | Cách giảm |
| --- | --- | --- |
| Hỏi ngày sinh đầy đủ khi chỉ cần xác định nhóm tuổi | Tăng chi tiết định danh, kéo dài nhu cầu bảo vệ | Chỉ xử lý nhóm tuổi/trạng thái đủ điều kiện nếu đủ |
| Lưu mọi sự kiện hành vi cùng ID lâu dài | Giám sát và nối hồ sơ vượt mục đích | Chỉ thu sự kiện cần cho chỉ số, tổng hợp và giới hạn thời gian |
| Thu ảnh giấy tờ trước khi có giao dịch cần xác minh | Dư thừa dữ liệu nhạy cảm và bản sao | Chỉ yêu cầu ở bước xác minh thật sự cần, theo quy định áp dụng |
| Bật SDK với cấu hình thu tự động rộng | Thu IP, mã thiết bị, vị trí hoặc metadata ngoài dự kiến | Kiểm kê mặc định SDK, tắt sự kiện/trường không cần |
| Lưu thông tin cá nhân vô thời hạn trong log | Rủi ro tiết lộ và xung đột thời hạn lưu | Giảm payload, che trường, tự động hết hạn |
| Gửi dữ liệu thô cho mọi công cụ phân tích | Tăng số bên nhận và mục đích sử dụng | Chỉ truyền thống kê/đặc trưng cần thiết theo mục đích |

## 4. Tối thiểu hóa không chỉ là giảm số cột

**Data minimization** đòi hỏi xem xét dữ liệu được thu thập và xử lý có **thích hợp, liên quan và giới hạn ở mức cần thiết** so với mục đích xác định hay không. Thực hành kỹ thuật cần nhìn vào nhiều chiều.

| Chiều cần giới hạn | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Loại dữ liệu** | Có cần trường này không? | Dịch vụ chỉ gửi bản tin qua email không mặc định cần số căn cước |
| **Độ chính xác** | Cần giá trị chính xác tới mức nào? | Tìm điểm học gần người dùng có thể đủ với khu vực, không cần lịch sử GPS liên tục |
| **Tần suất** | Cần đo hoặc gửi sự kiện bao lâu một lần? | Thống kê hoàn thành bài có thể phát một sự kiện khi hoàn tất thay vì mỗi giây |
| **Khoảng thời gian** | Cần nhìn lại bao xa? | Chỉ số 30 ngày không mặc nhiên cần lưu toàn bộ hành vi nhiều năm |
| **Số người** | Cần thu toàn bộ người dùng hay một nhóm cụ thể? | Chỉ hỏi thông tin giao hàng của người đặt hàng có giao tận nơi |
| **Mức định danh** | Có cần biết người đó là ai? | Báo cáo số lượt sử dụng thường không cần tên, số điện thoại |
| **Nguồn dữ liệu** | Có cần kết hợp tất cả nguồn sẵn có? | Thống kê tiến độ học tập không cần dữ liệu mạng xã hội |
| **Số hệ thống/bên nhận** | Ai thật sự cần bản ghi mức cá nhân? | Nhà cung cấp dashboard có thể chỉ cần số đếm tổng hợp |
| **Thời hạn lưu** | Khi hết nhu cầu có còn căn cứ giữ không? | Tệp trung gian được tự động hết hạn sau khi hoàn thành phép tính |
| **Dữ liệu dẫn xuất** | Có cần lưu nhãn, điểm suy luận hoặc embedding theo người? | Không tạo hồ sơ sở thích lâu dài nếu chỉ cần đề xuất trong phiên |

**Không thu thập** là một lựa chọn thiết kế chủ động. Nó có thể tốt hơn việc thu rồi tìm cách mã hóa, bút danh hóa hay xóa về sau, nhất là khi mục đích không cần trường dữ liệu ngay từ đầu.

## 5. Cách kiểm tra một trường có thật sự cần thiết

### 5.1. Bài kiểm tra “không có trường này thì sao?”

Với mỗi trường dữ liệu đề xuất, hãy đặt câu hỏi:

1. **Chức năng cụ thể nào thất bại** nếu không có trường đó?
2. Có thể cho phép người dùng **cung cấp sau**, khi họ sử dụng chức năng tương ứng không?
3. Có thể thay bằng **dữ liệu ít chi tiết hơn** hoặc kết quả xác minh thay vì tài liệu gốc không?
4. Có thể dùng **đầu ra tổng hợp** hoặc một mã tách biệt có kiểm soát không?
5. Có cách nào để người dùng **thực hiện thủ công** mà không buộc cấp quyền cảm biến/thiết bị không?
6. Nếu trường chỉ phục vụ nghiên cứu hoặc mục đích phụ trợ, vì sao phải **bắt buộc tất cả người dùng** cung cấp?
7. Mục đích, căn cứ xử lý, thông báo và thời hạn có thể ghi nhận được ngay lúc đề xuất không?

Nếu nhóm không giải thích được điều gì sẽ thất bại, không nên tự động thêm trường đó vào luồng thu thập bắt buộc.

### 5.2. Ma trận quyết định trường dữ liệu

Ví dụ một nền tảng cung cấp bài học trực tuyến:

| Trường/tín hiệu | Mục đích đề xuất | Mức cần thiết khi đăng ký tài khoản | Thiết kế phù hợp để xem xét |
| --- | --- | --- | --- |
| Email hoặc phương thức đăng nhập phù hợp | Tạo và truy cập tài khoản | Có thể cần một kênh định danh/xác thực | Cho phép lựa chọn kênh; chỉ thu thông tin cần để xác thực |
| Tên hiển thị | Xưng hô trên giao diện | Không nhất thiết cần họ tên pháp lý | Cho phép tên hiển thị, thu khi thiết lập hồ sơ |
| Ngày sinh đầy đủ | Lựa chọn nội dung theo nhóm tuổi | Chưa chắc cần giá trị chính xác | Xác định nhóm tuổi/trạng thái phù hợp, theo quy định áp dụng |
| Số điện thoại | Nhận SMS nhắc lịch | Chưa cần nếu người dùng không chọn SMS | Chỉ hỏi khi bật nhắc lịch qua SMS |
| Địa chỉ nhà | Có thể mở lớp trực tiếp sau này | Chưa có mục đích cụ thể trong luồng học trực tuyến | Không thu; đánh giá khi có chức năng cần địa chỉ |
| Quyền truy cập camera | Có thể có bài học tương tác bằng video | Không cần với người chỉ học nội dung văn bản | Xin quyền khi tham gia chức năng thật sự cần camera |
| Vị trí GPS chính xác | Có thể gợi ý lớp gần nhất | Không cần khi đăng ký học trực tuyến | Cung cấp nhập địa điểm thủ công; chỉ yêu cầu vị trí khi dùng tìm kiếm gần |
| Lịch sử nhấp chuột từng giây | Biết đâu dùng huấn luyện mô hình | Không chứng minh được nhu cầu từ mục đích hiện tại | Không bật thu tự động; thiết kế lại theo chỉ số thật sự cần |

Ma trận là **ví dụ phương pháp**. Nếu một dịch vụ khác có nghĩa vụ xác minh danh tính, bảo vệ trẻ hoặc chức năng bắt buộc đòi dữ liệu nhất định, kết quả đánh giá có thể khác; phải ghi rõ nhu cầu và điều kiện tương ứng.

### 5.3. Không biến “bắt buộc theo sản phẩm” thành bằng chứng cần thiết

Một trường được kỹ sư đánh dấu `required: true` hay hiển thị dấu sao trên biểu mẫu không chứng minh rằng trường đó **cần cho mục đích**. Đây chỉ là cấu hình sản phẩm. Tính cần thiết phải xuất phát từ mục đích nghiệp vụ và điều kiện xử lý thực tế.

## 6. Thu thập đúng thời điểm (just-in-time collection)

### 6.1. Khái niệm

**Just-in-time collection** là cách chỉ hỏi một thông tin khi người dùng bắt đầu thực hiện tính năng hoặc giao dịch thực sự cần thông tin ấy, kèm lời giải thích về lý do sử dụng ngay tại thời điểm thu.

Ví dụ trong ứng dụng đặt hàng:

1. Khi xem sản phẩm, người dùng không phải điền địa chỉ giao hàng.
2. Khi chọn hình thức giao tận nơi, ứng dụng mới hỏi địa chỉ nhận.
3. Khi người dùng muốn nhận thông báo qua SMS, ứng dụng mới hỏi số điện thoại cho mục đích đó.
4. Khi thực hiện một giao dịch có yêu cầu xác minh theo quy định áp dụng, hệ thống mới triển khai bước xác minh tương xứng.
5. Nếu người dùng chọn nhận tại cửa hàng và chức năng không cần địa chỉ nhà, không có lý do tự động thu địa chỉ giao hàng.

Cách thiết kế này giúp thu dữ liệu **gắn với hành động người dùng có thể hiểu**, giảm dữ liệu rơi vào tài khoản chưa hoàn tất và giảm số bản sao được tạo sớm.

### 6.2. Không phải lúc nào cũng đợi đến phút cuối

Một số thông tin có thể cần được xác định trước vì an toàn, hiệu năng, tính sẵn sàng hoặc nghĩa vụ áp dụng. Chẳng hạn, hệ thống cần xác nhận người dùng đáp ứng điều kiện tham gia trước khi cho truy cập tính năng hạn chế độ tuổi. Tuy nhiên, **thời điểm thu vẫn phải có lý do cụ thể** và cách xác minh phải giảm dữ liệu không cần.

Cần phân biệt “thu đúng lúc cần” với “trì hoãn mọi kiểm tra dù gây rủi ro”. Thiết kế chọn thời điểm để đáp ứng mục đích phù hợp, thay vì thu toàn bộ ở bước mở tài khoản cho tiện.

### 6.3. Progressive profiling: hỏi dần theo mục đích thật

**Progressive profiling** có thể là cách cập nhật hồ sơ từng phần khi có nhu cầu cụ thể. Nhưng nó chỉ phù hợp với privacy nếu **mỗi lần hỏi có mục đích độc lập, rõ ràng**, không phải thủ thuật gom đủ một hồ sơ ngày càng sâu để sử dụng không xác định.

Ví dụ hợp lý: người dùng đăng ký bằng email, về sau **tự chọn** nhận thông báo SMS nên được hỏi số điện thoại. Ví dụ cần thận trọng: ứng dụng hỏi thêm ngày sinh, nghề nghiệp, địa chỉ và thu nhập qua nhiều lần dùng mà không có chức năng thật sự cần từng thông tin.

### 6.4. Sơ đồ hành trình tối thiểu hóa

```mermaid
flowchart TD
    A["Người dùng mở sản phẩm"] --> B["Chức năng cơ bản dùng ít dữ liệu"]
    B --> C{"Người dùng chọn tính năng cần thêm dữ liệu?"}
    C -- "Không" --> D["Không thu thêm"]
    C -- "Có" --> E["Giải thích mục đích và điều kiện xử lý"]
    E --> F{"Có phương án ít dữ liệu hơn?"}
    F -- "Có" --> G["Dùng dữ liệu ít chi tiết hoặc nhập thủ công"]
    F -- "Không đủ" --> H["Chỉ yêu cầu trường / quyền cần cho tính năng"]
    G --> I["Xử lý đúng mục đích, đúng thời hạn"]
    H --> I
    I --> J["Ngừng thu, hết hạn / xóa khi không còn cần"]
```

Sơ đồ chỉ minh họa quy trình thiết kế. Việc đồng ý, thông báo hoặc xác minh người dùng phải được thực hiện theo yêu cầu áp dụng trong từng tình huống; không nên mặc định một thao tác nhấn nút là đủ cho mọi hoạt động xử lý.

## 7. Thiết kế biểu mẫu và giao diện không ép thu quá mức

### 7.1. Cách chia trường theo nhu cầu

| Nhóm | Đặc điểm | Gợi ý thiết kế |
| --- | --- | --- |
| **Bắt buộc cho chức năng hiện tại** | Thiếu thông tin sẽ không thể cung cấp tính năng hoặc đáp ứng nghĩa vụ phù hợp | Yêu cầu rõ ràng, giải thích ngắn, chỉ kiểm tra trường cần |
| **Chỉ cần khi chọn một tính năng** | Phụ thuộc lựa chọn cụ thể | Hiển thị trường khi tính năng được kích hoạt |
| **Tùy chọn và có mục đích riêng** | Người dùng có thể bỏ qua mà vẫn dùng chức năng cơ bản, khi phù hợp | Để trống mặc định, tránh ép hoặc gây nhầm lẫn |
| **Để dự phòng tương lai** | Chưa xác định chức năng hoặc điều kiện cần | Không đưa vào biểu mẫu; ghi thành đề xuất cần đánh giá sau |

Ví dụ tốt cho giao diện đặt lịch: “Số điện thoại (chỉ cần nếu bạn muốn nhận nhắc lịch bằng SMS)”. Nếu người dùng chọn email, không buộc nhập thêm số điện thoại khi không có lý do khác được xác định.

### 7.2. Tránh các mẫu giao diện gây thu thập quá mức

- Không đánh dấu tùy chọn chia sẻ dữ liệu cho mục đích phụ trợ theo cách khiến người dùng khó nhận ra hoặc khó từ chối.
- Không gom nhiều mục đích không liên quan vào một lựa chọn “đồng ý tất cả” mơ hồ.
- Không buộc bật quyền camera, vị trí, danh bạ hoặc micro chỉ để vào một chức năng không cần quyền đó.
- Không yêu cầu dữ liệu định danh chính thức cho tính năng chỉ cần tên hiển thị.
- Không dùng câu “để cải thiện trải nghiệm trong tương lai” thay cho mô tả mục đích, dữ liệu và cách sử dụng thực tế.
- Không tạo áp lực bằng cách ẩn nút bỏ qua, chặn chức năng cơ bản hoặc khiến hành động từ chối khó hơn khi việc lựa chọn phải được cung cấp công bằng.

### 7.3. Lời giải thích tại thời điểm thu

Một lời giải thích tốt nêu **cần dữ liệu gì, để làm gì, trong tình huống nào, có lựa chọn thay thế không**. Ví dụ:

> “Chúng tôi dùng vị trí hiện tại để tìm lớp học gần bạn. Bạn có thể nhập quận hoặc địa chỉ tìm kiếm thay thế.”

Cần kiểm tra phát biểu ấy đúng với cách hệ thống thực sự hoạt động, bao gồm SDK bản đồ, log, thời hạn lưu và bên nhận. Không tuyên bố “không lưu vị trí” nếu một công cụ tích hợp vẫn lưu hoặc nhận lịch sử vị trí.

## 8. Tối thiểu hóa ở tầng API và mô hình dữ liệu

### 8.1. Không đồng bộ mọi trường từ biểu mẫu vào mọi dịch vụ

Một phản mẫu kỹ thuật là dùng chung đối tượng `UserProfile` có hàng chục trường cho mọi API, sự kiện và tích hợp đối tác. Khi thêm trường mới, các dịch vụ downstream tự động nhận thêm dữ liệu mà không qua đánh giá mục đích.

Giải pháp có thể gồm:

- Tách **payload theo mục đích và chức năng**, thay vì truyền nguyên hồ sơ.
- Dùng **allowlist trường** ở phía máy chủ cho từng thao tác và bên nhận.
- Xác minh dữ liệu đầu vào, loại bỏ các trường không được phép cho chức năng, không lưu nguyên request khi không cần.
- Tách định danh khỏi dữ liệu thống kê khi phù hợp; hạn chế dùng ID chung để nối hồ sơ giữa các mục đích.
- Giới hạn quyền truy vấn và xuất dữ liệu để ngăn việc sử dụng lại bản ghi mức cá nhân ngoài mục đích.
- Gắn trách nhiệm và thời hạn cho các bảng trung gian, cache và dữ liệu phát sinh.

### 8.2. Ví dụ API có allowlist trường

Một dịch vụ đăng ký khóa học chỉ cần địa chỉ email để tạo tài khoản học bằng email. Người dùng có thể gửi thêm trường ngoài ý muốn; máy chủ phải chủ động chọn dữ liệu cần xử lý.

```javascript
// Ví dụ minh họa tối thiểu hóa payload tại máy chủ.
// Cần bổ sung xác thực, kiểm tra định dạng, chống lạm dụng,
// kiểm soát mục đích, quyền và các biện pháp vận hành trong thực tế.
function buildLearningAccountPayload(input) {
  if (typeof input.email !== "string") {
    throw new Error("Email is required for this enrollment method");
  }

  const email = input.email.trim();

  if (email.length === 0) {
    throw new Error("Email cannot be empty");
  }

  return {
    email
  };
}

const request = {
  email: "learner@example.test",
  homeAddress: "not needed",
  birthDate: "2000-01-01",
  locationHistory: ["not needed"]
};

const accountPayload = buildLearningAccountPayload(request);
// accountPayload chỉ còn { email: "learner@example.test" }
```

Đây là ví dụ về **lọc trường**, chưa phải xác minh tính hợp lệ hoặc bảo vệ đầy đủ dữ liệu. Không ghi toàn bộ `request` vào log lỗi, hệ thống quan sát hoặc hàng đợi trước khi lọc nếu không có mục đích và điều kiện phù hợp; nếu ghi nguyên request, những trường “đã bỏ” vẫn có thể tồn tại ở hệ thống khác.

### 8.3. Thiết kế API không đòi hỏi tất cả trường cùng lúc

Thay vì có một endpoint luôn nhận tên pháp lý, ngày sinh, địa chỉ, số điện thoại và ảnh giấy tờ, có thể chia các hành động theo nhu cầu:

| Hành động | Dữ liệu có thể cần | Điều kiện kích hoạt |
| --- | --- | --- |
| Tạo tài khoản học qua email | Email, thông tin xác thực cần thiết | Người dùng đăng ký |
| Thiết lập tên hiển thị | Tên hiển thị do người dùng chọn | Người dùng chỉnh hồ sơ |
| Bật SMS nhắc lịch | Số điện thoại liên hệ | Người dùng chọn kênh SMS |
| Tìm lớp gần vị trí | Vị trí gần đúng hoặc địa điểm do người dùng nhập | Người dùng mở tính năng tìm gần |
| Xác minh danh tính khi có yêu cầu hợp lệ | Thông tin chứng minh tối thiểu theo quy định/bối cảnh | Khi thực sự tới bước xác minh |

Phân tách endpoint chưa tự bảo đảm quyền riêng tư nếu ứng dụng vẫn tự động gọi tất cả ở nền. **Luồng thực thi, chính sách phía máy chủ và sự kiện thu thực tế** mới quyết định dữ liệu nào được xử lý.

## 9. Dữ liệu bị thu thập ngoài dự kiến qua SDK, log và analytics

Một tổ chức có thể đã tối giản biểu mẫu nhưng vẫn thu dữ liệu ngoài dự kiến qua các thành phần kỹ thuật.

### 9.1. SDK và công cụ bên thứ ba

SDK phân tích, quảng cáo, bản đồ, đo lỗi, xác thực hoặc hỗ trợ người dùng có thể thu hoặc gửi:

- IP, loại thiết bị, hệ điều hành, mã phiên hoặc định danh thiết bị.
- URL, màn hình đang xem, sự kiện nhấp hoặc tương tác.
- Vị trí gần đúng hoặc chính xác khi được cấu hình/cho phép.
- Nội dung log, thông báo lỗi, metadata và đôi khi cả nội dung biểu mẫu nếu cấu hình không phù hợp.

**Không mặc định SDK luôn thu mọi loại dữ liệu nêu trên.** Cần kiểm tra chức năng, cấu hình, tài liệu kỹ thuật và lưu lượng thực tế của **phiên bản đang triển khai**. Nếu có trường hoặc sự kiện vượt mục đích, tắt hoặc giảm tại nguồn, đồng thời rà soát điều kiện chia sẻ và thời hạn của nhà cung cấp.

### 9.2. Nhật ký và công cụ quan sát

Log phục vụ sửa lỗi và bảo mật, nhưng việc ghi nguyên yêu cầu và phản hồi có thể tạo kho chứa số điện thoại, địa chỉ, token, nội dung hội thoại hoặc tài liệu định danh.

Những lựa chọn giảm thu thập:

1. Thiết kế **nhật ký có cấu trúc** chỉ giữ loại lỗi, mã sự kiện, thời gian và dữ liệu kỹ thuật thật sự cần.
2. Loại hoặc che trường định danh, nội dung nhạy cảm không phục vụ mục đích chẩn đoán.
3. Không đưa dữ liệu cá nhân vào URL nếu có cách an toàn và phù hợp hơn.
4. Đặt thời hạn giữ, phân quyền và quy trình truy cập log phù hợp với nhu cầu điều tra thực tế.
5. Kiểm tra log tại gateway, proxy, hệ thống giám sát, nhà cung cấp lỗi và tệp xuất, không chỉ trong mã ứng dụng.

### 9.3. Phân tích hành vi

Để tính **tỷ lệ hoàn tất đăng ký**, thường chỉ cần sự kiện bắt đầu và hoàn tất hoặc số liệu tổng hợp thích hợp. Việc lưu mọi lần gõ phím, rê chuột và thông tin nhận diện lâu dài có thể vượt nhu cầu đo lường.

Ví dụ một sự kiện giảm dữ liệu:

```json
{
  "event": "signup_completed",
  "date": "2026-11-30",
  "count": 1
}
```

Đầu ra minh họa này có thể được tổng hợp trên máy chủ trước khi gửi sang hệ thống báo cáo. Nó **không tự chứng minh toàn bộ pipeline đã ẩn danh**: IP, cookie, SDK, số lượng nhóm rất nhỏ và khả năng liên kết với nguồn khác vẫn cần đánh giá.

## 10. Dữ liệu dẫn xuất: Không tạo thêm “kho để dành”

Tối thiểu hóa không dừng ở dữ liệu được người dùng nhập. Tổ chức có thể tạo thêm dữ liệu từ phép tính, kết hợp và suy luận: nhóm sở thích, điểm rủi ro, lịch sử mua hàng, vector embedding, đánh giá hành vi hoặc nhãn dự đoán.

Ví dụ, nhóm sản phẩm có thể nói: “Chưa biết sẽ dùng để làm gì nhưng cứ tính điểm tính cách, điểm tương tác và điểm khả năng mua cho toàn bộ người dùng”. Dù không hỏi người dùng thêm trường, đây vẫn là **hoạt động xử lý tạo thông tin mới về cá nhân**.

Trước khi tạo một sản phẩm dẫn xuất, cần hỏi:

- Kết quả cụ thể nào đang được dùng và do ai?
- Có cần giữ ở **cấp cá nhân** hay chỉ cần thống kê?
- Có suy luận điều kiện sức khỏe, hoàn cảnh gia đình, khả năng tài chính hoặc dữ liệu nhạy cảm khác không?
- Có nguy cơ sai, thiên lệch hoặc gây quyết định bất lợi không?
- Tính từ những nguồn nào? Việc kết hợp có phù hợp mục đích đã xác định không?
- Nếu nguồn bị chỉnh sửa, yêu cầu xóa hoặc hết căn cứ xử lý, kết quả dẫn xuất được cập nhật hoặc hết hạn thế nào?

**Một mô hình có thể tạo dữ liệu không cần thiết ngay cả khi không thu thêm trường từ người dùng.** Do đó, chính sách tối thiểu hóa cần bao quát cả feature store, bảng nhãn, hồ sơ dự đoán và dữ liệu xuất cho hệ thống quyết định.

## 11. Phân biệt “không thu” với “thu ít nhưng đúng cách”

### 11.1. Các phương án thay thế thu thập đầy đủ

| Nhu cầu | Phương án thu rộng | Phương án cần cân nhắc |
| --- | --- | --- |
| Biết người dùng đủ tuổi | Thu bản chụp giấy tờ đầy đủ với mọi người | Xử lý trạng thái đủ điều kiện hoặc phương thức xác minh tuổi tương xứng |
| Gợi ý địa điểm gần | Lưu mọi tọa độ GPS trong nhiều tháng | Vị trí gần đúng tại thời điểm tìm kiếm hoặc cho nhập địa điểm |
| Ghi nhận phản hồi sản phẩm | Bắt buộc điền tên, số liên hệ, địa chỉ | Cho phản hồi không định danh khi không cần liên hệ; hỏi kênh liên hệ tùy chọn |
| Thống kê hiệu quả nội dung | Lưu toàn bộ chuỗi hành vi cá nhân | Đếm sự kiện cần thiết, tổng hợp theo bài/ngày |
| Cải thiện hỗ trợ khách hàng | Lưu vô hạn mọi bản ghi cuộc gọi | Xác định mục đích, thời hạn và trường thực sự cần, cân nhắc bản tóm tắt phù hợp |
| Phân tích lỗi | Ghi toàn bộ request và dữ liệu cá nhân | Ghi mã lỗi, trạng thái kỹ thuật và metadata tối thiểu |
| Cá nhân hóa | Gộp dữ liệu nhiều dịch vụ vào một hồ sơ dài hạn | Ưu tiên lựa chọn do người dùng khai báo, xử lý theo phiên khi phù hợp |
| Chống gian lận | Mặc định sao chép mọi giấy tờ, vị trí và nội dung cá nhân | Đánh giá tín hiệu thực sự cần, mức rủi ro và nghĩa vụ cụ thể |

Các phương án bên phải không tự động đủ trong mọi ngữ cảnh. Với xác minh danh tính hoặc an toàn, có thể cần dữ liệu chi tiết khi được chứng minh là cần thiết. Nguyên tắc là **chọn phương án ít xâm lấn nhất vẫn đáp ứng yêu cầu hợp lệ**, thay vì mặc định thu tối đa.

### 11.2. Bút danh hóa không phải lý do để thu thừa

Thay tên bằng `user_id` hoặc token có thể giúp hạn chế người nhìn thấy định danh trực tiếp, nhưng nếu vẫn có bảng ánh xạ hoặc dữ liệu phụ trợ, hồ sơ vẫn có thể liên quan đến cá nhân. Mã hóa giúp bảo vệ bí mật, không biến việc thu quá mức thành cần thiết.

**Trình tự nên ưu tiên:** Không thu dữ liệu không cần → giảm chi tiết dữ liệu cần → giới hạn nơi nhận và thời hạn → bảo vệ dữ liệu còn lại. Các biện pháp không loại trừ nhau.

## 12. Khi nào thu thập thêm cho chức năng mới?

Nguyên tắc “không thu để dành” **không ngăn đổi mới sản phẩm**. Khi một nhu cầu mới được xác định và chứng minh, tổ chức có thể đánh giá thu thêm đúng phạm vi, đúng thời điểm và theo điều kiện áp dụng.

### 12.1. Cổng quyết định cho yêu cầu mới

```mermaid
flowchart TD
    A["Đề xuất tính năng hoặc chỉ số mới"] --> B["Mô tả mục đích và kết quả cụ thể"]
    B --> C{"Dữ liệu hiện có đã đủ và phù hợp mục đích?"}
    C -- "Có" --> D["Kiểm tra tính tương thích, căn cứ và giới hạn sử dụng"]
    C -- "Không" --> E["Xác định trường mới tối thiểu cần thiết"]
    E --> F{"Có thể giảm mức chi tiết / thu khi cần?"}
    F -- "Có" --> G["Thiết kế cách ít dữ liệu hơn"]
    F -- "Không" --> H["Giải trình nhu cầu ở mức đề xuất"]
    D --> I["Đánh giá minh bạch, quyền, bảo vệ và thời hạn"]
    G --> I
    H --> I
    I --> J{"Đáp ứng điều kiện xử lý áp dụng?"}
    J -- "Không" --> K["Điều chỉnh hoặc không triển khai"]
    J -- "Có" --> L["Phê duyệt, triển khai có kiểm soát và rà soát"]
```

**Đánh giá lại trước khi thu thêm** gồm việc xác định mục đích, tính tương thích với mục đích cũ nếu dùng lại dữ liệu, căn cứ xử lý, thông báo, sự đồng ý hoặc lựa chọn khi cần, tác động đối với cá nhân, chia sẻ đối tác và thời hạn.

### 12.2. Hồ sơ đề xuất thu thêm dữ liệu

| Trường cần ghi | Câu hỏi |
| --- | --- |
| Mục đích mới | Chức năng hoặc quyết định cụ thể cần hỗ trợ là gì? |
| Chủ sở hữu | Ai chịu trách nhiệm bảo vệ và đo lường mục đích? |
| Dữ liệu cần bổ sung | Trường nào, độ chính xác/tần suất nào? |
| Cơ sở chứng minh | Vì sao dữ liệu hiện tại hoặc dữ liệu ít chi tiết hơn không đủ? |
| Thời điểm thu | Có thể chỉ hỏi khi dùng tính năng không? |
| Đối tượng | Những người nào thực sự phải cung cấp? |
| Điều kiện xử lý | Căn cứ, minh bạch và quyền nào áp dụng? |
| Các bên nhận | Ai cần dữ liệu mức cá nhân? Có đối tác/SDK mới không? |
| Tác động và giảm thiểu | Rủi ro chính, các phương án giảm dữ liệu, bảo mật |
| Lưu giữ và xóa | Khi nào hết mục đích và xử lý bản sao/dẫn xuất thế nào? |
| Phê duyệt/rà soát | Ai quyết định, khi nào đánh giá lại? |

Với mục đích tương lai còn mơ hồ, có thể ghi **giả thuyết sản phẩm và kế hoạch kiểm nghiệm** mà không cần thu trước thông tin định danh của tất cả người dùng.

## 13. Tối thiểu hóa trong thu thập dữ liệu cho phân tích và thử nghiệm

### 13.1. Bắt đầu từ câu hỏi đo lường

Giả sử đội sản phẩm muốn biết vì sao một số học viên không hoàn tất khóa học. “Lưu mọi sự kiện của mọi người vĩnh viễn” không phải định nghĩa của bài toán.

Cách thiết kế có trách nhiệm hơn:

1. Xác định chỉ số cần đo: tỷ lệ hoàn tất từng bài, điểm rơi theo giai đoạn, phản hồi về độ khó.
2. Xác định mức dữ liệu ít nhất đủ trả lời: tổng số lượt, thời gian tương đối hoặc nhóm thống kê phù hợp.
3. Kiểm tra khả năng suy luận từ nhóm rất nhỏ và nhu cầu dùng dữ liệu cấp cá nhân nếu có.
4. Đặt thời hạn cho dữ liệu sự kiện và bản tạm; cân nhắc tổng hợp sớm.
5. Nếu thử nghiệm chưa chứng minh tính hữu ích của chỉ số, không mở rộng hệ thống thu dữ liệu rộng hơn một cách mặc định.

### 13.2. Thử nghiệm giả thuyết không cần gom tất cả dữ liệu

Tùy mục đích và điều kiện xử lý, nhóm có thể sử dụng dữ liệu tổng hợp đang có, dữ liệu giả lập, thử nghiệm chức năng với chỉ số tối thiểu hoặc khảo sát tự nguyện. Các phương án này có thể giúp đánh giá nhu cầu trước khi đề xuất thu thêm dữ liệu cá nhân.

Nếu thử nghiệm có người dùng thật, vẫn phải xác định mục đích, căn cứ và các biện pháp bảo vệ phù hợp; gọi một hoạt động là “prototype”, “sandbox”, “A/B test” hoặc “nghiên cứu” không tự loại trừ nghĩa vụ.

### 13.3. Dữ liệu huấn luyện mô hình

Muốn “để dành dữ liệu cho AI sau này” là ví dụ rõ của mục đích chưa đủ xác định. Việc huấn luyện mô hình có thể làm thay đổi đáng kể mục đích, bên nhận, rủi ro suy luận, khả năng ghi nhớ và thời hạn lưu.

Khi có đề xuất thực tế, cần xác định cụ thể **mô hình dùng để làm gì, tập nguồn nào cần thiết, liệu đầu ra có thể nhận diện người, có dữ liệu nhạy cảm hoặc trẻ em không, ai truy cập, có nhà cung cấp ngoài không, và cách xử lý dữ liệu khi hết mục đích**. Không thể thay việc đánh giá này bằng lời hứa “chúng tôi sẽ mã hóa tập dữ liệu”.

## 14. Giới hạn mục đích, căn cứ xử lý và minh bạch

**Tối thiểu hóa dữ liệu không hoạt động độc lập**. Một hệ thống có thể chỉ thu một trường nhưng vẫn sử dụng sai mục đích; ngược lại một mục đích được công bố rõ không tự chứng minh rằng mọi trường thu thập đều cần thiết.

### 14.1. Không dựa vào câu đồng ý quá rộng

Ví dụ “Tôi đồng ý cho công ty sử dụng tất cả thông tin để cải thiện dịch vụ hiện tại và mọi sản phẩm trong tương lai” không phải lời giải thích cụ thể về hoạt động xử lý mới. Nếu đồng ý là căn cứ áp dụng, phạm vi, tính tự nguyện, thông tin cần cung cấp và khả năng quản lý/rút lại đồng ý phải phù hợp với pháp luật áp dụng.

Không phải mọi hoạt động xử lý đều dựa trên đồng ý. Tổ chức phải xác định **căn cứ hoặc điều kiện xử lý thích hợp cho từng hoạt động**, đồng thời tiếp tục đáp ứng yêu cầu về mục đích, tính cần thiết và quyền của cá nhân.

### 14.2. Thông báo phải phản ánh xử lý thực tế

Thông báo nên nêu những dữ liệu đang được xử lý, mục đích cụ thể, bên nhận hoặc nhóm bên nhận, thời hạn/tiêu chí lưu, quyền và cách thực hiện theo quy định áp dụng. Khi có chức năng mới, phải đánh giá trước việc thu thêm và cách cập nhật minh bạch.

Không nên dùng “chúng tôi có thể thu bất kỳ dữ liệu nào trong tương lai” như cách thay thế đánh giá cần thiết. Nếu chưa biết tương lai cần trường nào, việc ghi sẵn một câu thông báo rộng không làm xuất hiện nhu cầu kỹ thuật hoặc nghiệp vụ hợp lệ.

### 14.3. Trẻ em và người dễ bị tổn thương

Với trẻ em, bệnh nhân, người lao động hoặc người phụ thuộc vào một dịch vụ thiết yếu, việc yêu cầu quá nhiều dữ liệu có thể làm tăng rủi ro và giảm khả năng từ chối có ý nghĩa. Khi thiết kế phải xem xét độ tuổi, năng lực hiểu, quyền đại diện khi áp dụng, tính dễ tiếp cận của thông báo, an toàn của kênh liên hệ và nguy cơ lộ dữ liệu.

Không mặc định rằng mọi người thuộc một nhóm đều thiếu khả năng tự quyết; thiết kế cần **giảm dữ liệu và hỗ trợ lựa chọn thực chất**, tương xứng với bối cảnh.

## 15. Lưu giữ, xóa và quyền của chủ thể dữ liệu

### 15.1. Thu ít phải đi cùng giữ ít

Không thu thừa chỉ giải quyết điểm đầu của vòng đời. Với dữ liệu thực sự cần, vẫn phải xác định **khi nào mục đích kết thúc** và thời gian lưu phù hợp.

Ví dụ email để gửi bản tin không nhất thiết được dùng mãi cho những mục đích khác. Dữ liệu giao dịch có thể cần giữ theo nghĩa vụ áp dụng nhưng không có nghĩa mọi trường và mọi bản sao đều được sử dụng cho tiếp thị hay phân tích vô thời hạn.

### 15.2. Xử lý bản sao phát sinh từ thu thập

Một dữ liệu đã vào hệ thống có thể được sao chép sang database, replica, backup, log, cache, file xuất, warehouse và dịch vụ bên thứ ba. Do đó:

- Thiết kế lịch hết hạn ở nơi lưu chính và những nơi phụ thuộc.
- Tránh tạo bản sao đầy đủ nếu mục đích của bên nhận chỉ cần một vài trường.
- Giới hạn quyền truy cập và thời gian sống của tệp trung gian, log và cache.
- Đánh giá dữ liệu dẫn xuất và khả năng liên kết lại với cá nhân.
- Có cơ chế đối soát thao tác sửa/xóa trong phạm vi nghĩa vụ áp dụng.
- Quản lý bản sao lưu theo chính sách và bảo vệ việc khôi phục; không để dữ liệu đã xóa tái xuất hiện ngoài ý muốn.

### 15.3. Quyền của cá nhân không chỉ nằm ở biểu mẫu

Tùy chế độ pháp lý, chủ thể dữ liệu có thể có các quyền được thông tin, truy cập, chỉnh sửa, xóa, hạn chế hoặc phản đối xử lý, rút lại đồng ý và các quyền khác theo điều kiện áp dụng.

Thu nhiều trường không cần làm tăng công việc xác định dữ liệu nào liên quan tới từng cá nhân và nơi dữ liệu được lưu. Thiết kế ít thu thập hỗ trợ thực hiện quyền hiệu quả hơn, song vẫn cần quy trình xác minh người yêu cầu **tương xứng**, tránh thu thêm giấy tờ không cần chỉ để xử lý yêu cầu của họ.

### 15.4. Không phải mọi trường đều xóa ngay trong mọi trường hợp

Một số dữ liệu có thể phải lưu theo nghĩa vụ pháp lý hoặc mục đích còn hiệu lực được xác định phù hợp. Điều đó không cho phép giữ tất cả trường không cần thiết hoặc dùng dữ liệu cho mục đích ngoài phạm vi. Hãy phân loại theo **loại dữ liệu → mục đích → căn cứ lưu giữ → thời hạn → người chịu trách nhiệm → hành động khi hết hạn**.

## 16. Chia sẻ với đối tác: Chỉ gửi dữ liệu họ cần

Một đối tác có thể cần thực hiện dịch vụ, nhưng không tự động cần một bản sao toàn bộ hồ sơ người dùng.

| Bên nhận | Nhu cầu có thể có | Dữ liệu cần tránh chuyển nếu không phục vụ mục đích |
| --- | --- | --- |
| Đơn vị giao hàng | Thông tin giao của đơn cụ thể | Lịch sử mua hàng nhiều năm, sở thích hoặc dữ liệu tài khoản ngoài giao hàng |
| Dịch vụ gửi email | Địa chỉ nhận, nội dung gửi và thông tin vận hành cần thiết | Ngày sinh, địa chỉ nhà, điểm suy luận, lịch sử dùng sản phẩm |
| Công cụ báo cáo | Chỉ số hoặc tổng hợp theo kỳ | Mã định danh, thông tin liên hệ nếu chỉ đếm số lượt |
| Dịch vụ hỗ trợ | Thông tin liên quan đến yêu cầu đang xử lý | Toàn bộ hồ sơ nhạy cảm không liên quan vụ việc |
| Nhà cung cấp xác minh điều kiện | Kết quả xác minh cần cho giao dịch khi phù hợp | Bản chụp giấy tờ đầy đủ lưu thêm ở nhiều hệ thống nếu không cần |

Trước khi chia sẻ, cần ghi rõ mục đích, trường được chuyển, vai trò các bên, quyền sử dụng lại, nhà thầu phụ, nơi xử lý, thời hạn, bảo mật, yêu cầu quyền cá nhân và cơ chế kết thúc dịch vụ.

**Giảm payload trước khi gửi** thường hiệu quả hơn việc chỉ cố gắng quản lý tất cả bản sao đã phát tán đến nhiều bên nhận.

## 17. Tình huống thực hành: Nền tảng học tập muốn “chuẩn bị cho AI”

### 17.1. Bối cảnh

Một nền tảng học trực tuyến hiện chỉ cần thông tin đăng nhập, khóa học đã chọn, kết quả bài làm và tiến độ. Đội sản phẩm dự tính vài năm sau sẽ xây một “trợ lý học tập thông minh”. Để chuẩn bị, họ muốn ngay từ bây giờ:

- Thu tên pháp lý, ngày sinh đầy đủ, địa chỉ, số điện thoại của mọi học viên.
- Ghi lại mọi thao tác bàn phím, di chuột và thời gian xem từng phần nội dung.
- Thu âm các buổi học và lưu nội dung hội thoại riêng tư.
- Giữ toàn bộ bản ghi không thời hạn để huấn luyện nhiều mô hình tương lai.
- Đồng bộ dữ liệu sang kho phân tích và nhà cung cấp công cụ AI dù chưa có mô hình, trường đầu vào và đầu ra được xác định.

### 17.2. Phân tích theo tiêu chí tối thiểu hóa

| Đề xuất | Câu hỏi cần đặt ra | Hướng xử lý phù hợp |
| --- | --- | --- |
| Thu toàn bộ thông tin định danh ở bước đăng ký | Chức năng học hiện tại có thật sự cần từng trường không? | Chỉ thu cho tài khoản, quyền truy cập và chức năng đang dùng; các bước khác đánh giá khi phát sinh |
| Ghi mọi thao tác cực kỳ chi tiết | Cần chỉ số nào để cải thiện bài học? | Xác định phép đo cụ thể, ưu tiên sự kiện tối thiểu/tổng hợp |
| Thu âm và lưu giao tiếp riêng | Có mục đích rõ, nhu cầu thật, thông báo và điều kiện xử lý phù hợp chưa? | Không bật chỉ để dự trữ; đánh giá riêng nếu chức năng thật sự cần |
| Giữ dữ liệu vô thời hạn | Có thể giải thích mốc hết mục đích không? | Chính sách lưu theo mục đích và nghĩa vụ, tự động hết hạn phù hợp |
| Chuyển cho nhà cung cấp AI từ sớm | Bên nhận dùng dữ liệu để làm gì; có cần nhận lúc này không? | Chưa chuyển khi chưa có mục đích, phạm vi, điều kiện và kiểm soát được xác định |

Dữ liệu học viên có thể thuộc trẻ em hoặc các nhóm dễ bị tổn thương; việc tích lũy lịch sử hành vi và suy luận về năng lực, sở thích hoặc trạng thái cảm xúc có thể có tác động lớn. Nhóm cần xem xét **đánh giá tác động quyền riêng tư** và phương án ít dữ liệu hơn trước khi thực hiện.

### 17.3. Thiết kế lại kế hoạch

1. **Giai đoạn hiện tại:** Duy trì hồ sơ đăng nhập và tiến độ học tập ở mức cần cho chức năng; xóa/giảm dữ liệu khi hết mục đích.
2. **Nghiên cứu nhu cầu:** Dùng số liệu tổng hợp, dữ liệu giả lập hoặc phỏng vấn/phản hồi tự nguyện với điều kiện phù hợp để xác định trợ lý tương lai thực sự cần làm gì.
3. **Khi có chức năng cụ thể:** Xác định chính xác mục tiêu, đầu vào, đầu ra, mức định danh cần thiết, đối tượng sử dụng và rủi ro.
4. **Thử phương án ít thu:** Xử lý trên thiết bị hoặc trong phiên, hỏi khi sử dụng, tránh lưu lâu, không đưa dữ liệu riêng tư vào mô hình khi không cần.
5. **Đánh giá và phê duyệt:** Xác định căn cứ, minh bạch, quyền chủ thể, đối tác, thời hạn và PIA/DPIA nếu cần theo quy định áp dụng.
6. **Triển khai có giới hạn:** Theo dõi nguồn dữ liệu, các bản sao, quyền truy cập và cơ chế tắt thu thập khi không còn nhu cầu.

**Bài học:** Đổi mới có thể bắt đầu bằng việc xác định vấn đề, giả thuyết và kiến trúc an toàn. **Không cần biến toàn bộ người dùng hiện tại thành kho dữ liệu dự phòng cho một chức năng chưa được định nghĩa**.

## 18. Tình huống thực hành: Ứng dụng đặt lịch khám sức khỏe

Một ứng dụng đặt lịch cần tên liên hệ, kênh liên hệ và lựa chọn thời gian khám. Nhà phát triển muốn bắt buộc nhập đầy đủ bệnh sử và tải ảnh giấy tờ ngay khi người dùng mở tài khoản vì “sau này cơ sở y tế có thể cần”.

### 18.1. Tách mục đích

| Mục đích cụ thể | Thông tin cần xem xét | Thời điểm hợp lý |
| --- | --- | --- |
| Tạo tài khoản và đặt lịch | Thông tin định danh/liên hệ đủ phục vụ đặt lịch và xác thực phù hợp | Khi tạo tài khoản hoặc đặt lịch |
| Gửi xác nhận và thay đổi lịch | Kênh liên hệ người dùng chọn | Khi người dùng đăng ký thông báo |
| Chuẩn bị khám theo yêu cầu cơ sở y tế | Chỉ thông tin sức khỏe thật sự cần cho loại khám cụ thể | Khi chuẩn bị dịch vụ khám và sau khi xác định điều kiện xử lý |
| Xác minh danh tính theo yêu cầu hợp lệ | Phương thức xác minh tương xứng, trường cần thiết | Tại bước nghiệp vụ thực sự yêu cầu |
| Báo cáo số lượt đặt lịch | Số liệu tổng hợp theo ngày/chuyên khoa khi đủ | Không cần chuyển toàn bộ bệnh sử |

### 18.2. Rủi ro cần nhìn thấy

Hồ sơ sức khỏe có thể đặc biệt nhạy cảm; việc thu sớm cho tất cả người dùng làm tăng hậu quả nếu dữ liệu lộ, chia sẻ sai cơ sở, lưu ở log/backup hoặc bị dùng cho phân tích ngoài mục đích. Ngay cả khi ứng dụng có mã hóa tốt, câu hỏi **“tại sao phải có hồ sơ sức khỏe trước khi người dùng chọn dịch vụ cần thông tin đó?”** vẫn phải được giải quyết.

### 18.3. Quyết định thiết kế

Cần chọn luồng **hỏi theo loại khám và thời điểm thực hiện**, chỉ thu thông tin cụ thể khi có nhu cầu và điều kiện xử lý phù hợp. Nếu một quy định hoặc quy trình chăm sóc hợp pháp đòi thu trước, phải ghi rõ mục đích, phạm vi, bên nhận, bảo mật và thời hạn; không mở rộng thành kho bệnh sử cho mọi mục đích tương lai.

## 19. Vai trò của đánh giá tác động quyền riêng tư

**Privacy Impact Assessment (PIA)** giúp nhìn thấy tác động của hoạt động xử lý đối với cá nhân trước khi triển khai. Một số chế độ pháp lý yêu cầu hình thức **Data Protection Impact Assessment (DPIA)** hoặc hồ sơ tương đương trong những trường hợp nhất định.

Đề xuất thu thập để dự trữ thường có dấu hiệu đáng chú ý: **mục đích chưa rõ, phạm vi rộng, thời hạn dài, khó thực hiện quyền và khó dự đoán sử dụng trong tương lai**.

Khi đánh giá, hãy hỏi:

1. Mục đích có đủ cụ thể để xác định trường dữ liệu cần và không cần không?
2. Có kế hoạch sản phẩm hoặc nghĩa vụ hiện tại nào chứng minh nhu cầu?
3. Nếu không thu ngay, hậu quả đối với chức năng hiện tại là gì?
4. Có thể thu đúng thời điểm, xử lý ở độ chính xác thấp hơn hoặc dùng dữ liệu tổng hợp không?
5. Có trẻ em, bệnh nhân, người lao động hoặc người khó từ chối dịch vụ không?
6. Dữ liệu mới có làm tăng nguy cơ liên kết danh tính, suy luận, theo dõi hoặc quyết định ảnh hưởng cá nhân không?
7. Có SDK, log, nhà cung cấp và kho phân tích nhận thêm dữ liệu hoặc tạo bản sao không?
8. Thời hạn lưu và cách xử lý khi chức năng dự tính không bao giờ được phát triển là gì?
9. Người dùng được giải thích, lựa chọn và thực hiện quyền như thế nào?
10. Ai chịu trách nhiệm ngừng thu thập hoặc xóa dữ liệu khi giả thuyết sản phẩm không còn?

Một câu trả lời “dữ liệu sẽ rất hữu ích trong tương lai” không xác định được nguy cơ hoặc giới hạn của hoạt động xử lý. Cần **làm rõ vấn đề trước, rồi mới đánh giá tập dữ liệu cần thiết**.

## 20. Cơ chế quản trị để ngăn thu thập “để dành”

### 20.1. Đưa câu hỏi tối thiểu hóa vào quy trình phát triển

| Thời điểm | Ai cần tham gia | Câu hỏi/đầu ra |
| --- | --- | --- |
| Đề xuất tính năng | Chủ sản phẩm, thiết kế, privacy | Mục đích, nhu cầu trường, phương án ít dữ liệu |
| Thiết kế API/schema | Kỹ sư, kiến trúc sư | Payload tối thiểu, giới hạn quyền, không tự đồng bộ thừa |
| Tích hợp SDK/đối tác | Kỹ sư, security, privacy, pháp chế khi cần | Dữ liệu phát sinh, mặc định SDK, bên nhận, mục đích, điều kiện |
| Phát hành | Chủ sản phẩm, kỹ sư, người rà soát | Kiểm tra dữ liệu thật đi qua network, log, cache, analytics |
| Vận hành | Data governance, SRE, sản phẩm | Danh mục dữ liệu, thời hạn, dữ liệu bỏ không, sự cố và yêu cầu quyền |
| Thay đổi mục đích | Sản phẩm, privacy/pháp chế, kỹ sư | Đánh giá tương thích, căn cứ, minh bạch, tác động, điều kiện mới |
| Dừng tính năng | Sản phẩm, hạ tầng, vận hành | Ngừng thu, thu hồi quyền, xử lý dữ liệu và bản sao |

### 20.2. Mẫu ghi nhận mục đích cho trường dữ liệu

```yaml
field_name: reminder_phone
business_purpose: send_sms_reminders_if_user_opts_in
collected_at: when_sms_reminders_are_enabled
required_for_core_signup: false
source: user_input
destinations:
  - notification_service
retention_rule: approved_reminder_contact_policy
owner: notification_feature_team
review_trigger: purpose_or_provider_change
```

Ví dụ mô tả **metadata mục đích** chứ không chứa số điện thoại thật. Tên trường hay chính sách ví dụ không xác nhận tuân thủ; cần kiểm chứng hoạt động thực tế, điều kiện xử lý, nơi nhận và thời hạn cụ thể.

### 20.3. Đo lường hiệu quả mà không tạo thêm giám sát

Có thể theo dõi các chỉ số vận hành như:

- Tỷ lệ trường dữ liệu có mục đích và chủ sở hữu đã được ghi nhận.
- Số trường bắt buộc được chuyển sang chỉ hỏi khi cần.
- Số payload/SDK bị phát hiện thu hoặc chuyển dữ liệu ngoài phạm vi được phê duyệt.
- Số nguồn, cột hoặc bản sao không còn nhu cầu được loại bỏ.
- Tỷ lệ dữ liệu và bộ dữ liệu có thời hạn lưu/hết hạn rõ ràng.
- Số yêu cầu thêm trường phải được đánh giá lại về mục đích và tác động.

Các chỉ số này thường có thể được tổng hợp ở mức hệ thống; không nên tạo thêm hồ sơ chi tiết về từng cá nhân chỉ để đo “mức độ tuân thủ”.

## 21. Checklist cho người thiết kế sản phẩm và kỹ thuật

- [ ] Mỗi trường và luồng thu thập có mục đích **cụ thể, hiện hữu hoặc đã xác định đủ rõ**, người chịu trách nhiệm và căn cứ xử lý thích hợp.
- [ ] Đã hỏi chức năng có thất bại nếu thiếu trường này không; đã ghi nhận phương án ít dữ liệu hơn.
- [ ] Không có trường bắt buộc chỉ vì “có thể cần sau này”, “đang có sẵn” hoặc “chi phí lưu trữ thấp”.
- [ ] Đã đánh giá **độ chính xác, tần suất, phạm vi người dùng và thời gian lưu**, không chỉ số cột.
- [ ] Có cơ chế hỏi theo tính năng/thời điểm cần thiết thay vì thu sớm tất cả ở bước đăng ký.
- [ ] Giao diện phân biệt bắt buộc, theo chức năng và tùy chọn; người dùng hiểu vì sao bị hỏi.
- [ ] Phương án dùng dữ liệu tổng hợp, độ chi tiết thấp, xử lý tại nguồn hoặc dữ liệu giả đã được xem xét.
- [ ] API phía máy chủ chỉ nhận/chuyển các trường được phép theo chức năng; không log request thô không cần.
- [ ] SDK, công cụ phân tích, quảng cáo, lỗi, bản đồ và dịch vụ ngoài đã được kiểm tra khả năng thu tự động.
- [ ] Bảng trung gian, event stream, log, cache, backup và kho phân tích có mục đích, quyền và vòng đời phù hợp.
- [ ] Dữ liệu phát sinh, nhãn, điểm dự đoán hoặc embedding không được tạo/lưu chỉ để dự trữ không xác định.
- [ ] Chia sẻ với bên thứ ba giới hạn đúng trường, mục đích, bên nhận, thời hạn và trách nhiệm.
- [ ] Thông báo phản ánh cách xử lý thực tế và các quyền/lựa chọn theo quy định áp dụng.
- [ ] Có kế hoạch xử lý khi mục đích kết thúc, người dùng rút lại lựa chọn hợp lệ hoặc yêu cầu quyền theo phạm vi áp dụng.
- [ ] Đã xem xét tác động với trẻ em và nhóm người dùng dễ bị ảnh hưởng đặc biệt, khi có liên quan.
- [ ] Những đề xuất mới, đặc biệt là AI, vị trí, sinh trắc hoặc dữ liệu sức khỏe, được đánh giá trước khi thu.
- [ ] Có quyết định phê duyệt, kiểm chứng kỹ thuật sau triển khai và ngày rà soát lại.

## 22. Những nhầm lẫn thường gặp

**“Lưu trữ rẻ thì thu thêm cũng không sao.”** Không đúng. Chi phí lưu không phản ánh chi phí bảo vệ, quản trị bản sao, quyền cá nhân hoặc hậu quả khi xảy ra sự cố.

**“Chưa dùng dữ liệu thì chưa có rủi ro.”** Không đúng. Thu thập và lưu giữ đã tạo rủi ro truy cập, lộ, liên kết, sử dụng ngoài dự kiến và kéo dài thời hạn.

**“Có thể xin đồng ý chung cho mọi sản phẩm tương lai.”** Không thể coi đó là giải pháp mặc định. Đồng ý khi áp dụng phải đáp ứng những yêu cầu về phạm vi, thông tin và tính tự nguyện; còn phải đánh giá tính cần thiết và các điều kiện khác.

**“Không thu để dành nghĩa là không được nghiên cứu hoặc phát triển tính năng mới.”** Không đúng. Có thể đặt giả thuyết, nghiên cứu theo phương án phù hợp, và thu thêm khi mục đích đã được xác định cùng điều kiện xử lý cần thiết.

**“Dữ liệu đã mã hóa thì có thể giữ vô hạn.”** Không đúng. Mã hóa hỗ trợ an toàn thông tin, không thay cho giới hạn mục đích và thời hạn lưu.

**“Chỉ cần bỏ tên khỏi dữ liệu phân tích là đã tối thiểu hóa đầy đủ.”** Không đúng. ID, dữ liệu vị trí, hành vi và khả năng kết hợp vẫn có thể xác định cá nhân; mức thu và nơi nhận vẫn cần đánh giá.

**“Trường là tùy chọn nên không cần kiểm tra mục đích.”** Không đúng. Dữ liệu tùy chọn một khi được thu vẫn phải có mục đích, điều kiện xử lý và bảo vệ phù hợp.

**“Dữ liệu do SDK tự thu không thuộc trách nhiệm sản phẩm.”** Không đúng. Cần kiểm kê hoạt động thực tế của thành phần tích hợp và trách nhiệm các bên theo bối cảnh.

**“Chỉ cần xóa khỏi form là mọi dữ liệu dư thừa đã biến mất.”** Không đúng. Có thể còn bản ghi cũ trong database, backup, log, kho phân tích và nhà cung cấp; cần kế hoạch xử lý chúng trong phạm vi thích hợp.

**“Thêm trường ngay từ đầu giúp trải nghiệm tốt hơn.”** Chưa chắc. Thu theo thời điểm sử dụng có thể giúp người dùng hiểu lý do, giảm thao tác lúc đăng ký và giảm số tài khoản có dữ liệu không cần.

**“Tất cả dữ liệu thu được đều có thể làm nguyên liệu AI.”** Không đúng. Cần mục đích, nguồn, tính cần thiết, độ tin cậy, quyền, rủi ro suy luận, bên nhận và điều kiện xử lý tương ứng.

## 23. Câu hỏi tự kiểm tra

1. Vì sao “dữ liệu có thể hữu ích sau này” không đủ để biện minh cho việc thu thập ngay bây giờ?
2. Nêu ít nhất sáu chiều tối thiểu hóa ngoài việc giảm số cột trong bảng dữ liệu.
3. Nếu một ứng dụng chỉ cần gửi bản tin qua email, liệu có cần buộc người dùng nhập ngày sinh đầy đủ và số điện thoại không? Bạn sẽ kiểm tra điều gì?
4. Just-in-time collection khác với việc hỏi tất cả dữ liệu ở bước đăng ký như thế nào? Có trường hợp nào thu trước một bước là hợp lý không?
5. Một API bỏ trường `birthDate` trước khi ghi database nhưng gateway vẫn ghi toàn bộ request. Dữ liệu có thực sự không được thu hay không?
6. Một SDK gửi mã thiết bị, vị trí và sự kiện hành vi ngoài danh mục đã duyệt. Nhóm cần xử lý từ đâu?
7. Tại sao bút danh hóa một bảng chứa dữ liệu thu thập dư thừa không tự làm việc thu thập trở nên cần thiết?
8. Một nhóm muốn dự đoán cảm xúc học viên từ camera “để sau này có trợ lý AI”. Bạn sẽ đề xuất các bước gì trước khi thu dữ liệu?
9. Vì sao hạn lưu và xử lý dữ liệu ở backup, log và đối tác vẫn quan trọng dù nhóm đã tối giản biểu mẫu hiện tại?
10. Một sản phẩm bắt đầu có tính năng giao hàng nên thật sự cần địa chỉ người nhận. Điều gì cho phép nhóm thu thêm đúng cách, thay vì tiếp tục nguyên tắc “không bao giờ thu thêm”?

**Gợi ý trả lời:**

1. Chưa xác định mục đích, mức cần thiết, thời hạn và hậu quả; thu sớm tạo rủi ro trước khi có giá trị rõ.
2. Loại trường, độ chính xác, tần suất, thời gian, số người, mức định danh, nguồn, số bên nhận và dữ liệu dẫn xuất.
3. Thường không nếu chức năng chỉ cần email; cần xác định mục đích khác có thật, tính cần thiết và điều kiện xử lý.
4. Chỉ hỏi khi tính năng cần, có giải thích đúng lúc; thu trước có thể hợp lý nếu thật sự cần cho an toàn, điều kiện tham gia hoặc nghĩa vụ xác định.
5. Chưa; dữ liệu vẫn được xử lý/lưu ở gateway, cần giảm ở luồng và log, không chỉ database.
6. Kiểm tra cấu hình, dữ liệu thực tế, tắt hoặc giảm thu, đánh giá nhà cung cấp và cập nhật kiểm soát.
7. Bút danh hóa giảm khả năng lộ định danh nhưng không tạo mục đích hoặc nhu cầu hợp lệ cho dữ liệu thừa.
8. Xác định mục tiêu cụ thể, cân nhắc phương án ít dữ liệu hơn, đánh giá tác động, căn cứ, độ chính xác, tuổi và quyền, thời hạn, bên nhận trước triển khai.
9. Chúng có thể còn chứa dữ liệu cũ, phát sinh bản sao hoặc tái xuất hiện khi phục hồi; cần quản lý vòng đời và quyền.
10. Có mục đích cụ thể, dữ liệu cần thiết, căn cứ/điều kiện phù hợp, thu khi chọn giao hàng, thông báo, bảo vệ và hạn lưu.

## 24. Ghi nhớ

- **Không thu thập để dành cho tương lai** là nguyên tắc thiết kế: dữ liệu chỉ nên được thu vì mục đích cụ thể và nhu cầu có thể giải trình, thay vì gom sẵn cho khả năng chưa rõ.
- **Tối thiểu hóa** áp dụng cho loại thông tin, độ chính xác, tần suất, số người, mức định danh, bên nhận, thời hạn và các dữ liệu phát sinh, không chỉ số trường trên form.
- **Thu thập đúng thời điểm** và giải thích tại thời điểm sử dụng giúp người dùng hiểu vì sao cần dữ liệu, đồng thời giảm dữ liệu không phục vụ chức năng hiện tại.
- **Mã hóa, bút danh hóa, đồng ý hoặc thông báo rộng không tự chứng minh dữ liệu thừa là cần thiết.** Cần đánh giá mục đích, căn cứ, quyền và tác động theo quy định áp dụng.
- **Privacy by Design** yêu cầu thực thi tối thiểu hóa ở biểu mẫu, API, SDK, log, kho phân tích, đối tác, bản sao, lưu giữ và xóa dữ liệu.
- Khi có ý tưởng mới, hãy hỏi: **“Tính năng thật sự cần thông tin nào, vào thời điểm nào, trong bao lâu, và có phương án ít dữ liệu hơn mà vẫn đạt mục đích không?”**
