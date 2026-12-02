# Mô hình tư duy của người dùng và cách trình bày trạng thái hệ thống

Người dùng không nhìn thấy cấu trúc dữ liệu, luồng xử lý hay giao thức mạng phía sau một ứng dụng. Họ tương tác qua những gì giao diện hiển thị: nút bấm, nhãn, biểu tượng, thông báo, dữ liệu và phản hồi sau thao tác. Từ những dấu hiệu này, họ hình thành một cách hiểu về **hệ thống đang làm gì, có thể làm gì tiếp và liệu thao tác vừa thực hiện đã thành công hay chưa**.

Ví dụ, trong nền tảng học tập, sau khi người học nhấn **“Nộp bài”**, biểu tượng quay trong hai giây rồi biến mất. Nếu không có thông báo rõ ràng, người học có thể tự hỏi: “Bài đã được lưu chưa? Có cần nộp lại không?”. Vấn đề này không nhất thiết bắt nguồn từ thuật toán sai; nó có thể xuất hiện vì giao diện không truyền đạt trạng thái thật của hệ thống.

**Tương tác người và máy (Human–Computer Interaction, HCI)** nghiên cứu cách con người hiểu và sử dụng hệ thống máy tính. Trong nền tảng khoa học máy tính, HCI kết nối thiết kế giao diện với logic trạng thái, thuật toán, dữ liệu, hệ điều hành, mạng và cơ sở dữ liệu. Chất lượng giao diện phụ thuộc cả **cách trình bày cho người dùng** lẫn **ngữ nghĩa chính xác của trạng thái được phần mềm bảo đảm**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **mô hình tư duy (mental model)**, **mô hình khái niệm (conceptual model)** và **mô hình triển khai thực tế (system/implementation model)**; phân biệt chúng qua ví dụ.
2. Nhận diện khoảng cách giữa điều người dùng muốn làm, điều giao diện cho phép làm và điều người dùng hiểu sau phản hồi.
3. Thiết kế giao diện thể hiện trạng thái **đang chờ, đang xử lý, thành công, thất bại, mất kết nối và có thể thử lại** theo ngữ nghĩa phù hợp.
4. Áp dụng tính hiển thị, phản hồi, ánh xạ, tính nhất quán, khả năng phát hiện và ngăn ngừa lỗi để hỗ trợ mô hình tư duy đúng.
5. Biểu diễn luồng trạng thái bằng **máy trạng thái hữu hạn**, kết nối trạng thái UI với kết quả API và dữ liệu được lưu.
6. Phân biệt phản hồi lạc quan với xác nhận đã lưu, tránh tạo cảm giác thành công sai khi tác vụ bất đồng bộ.
7. Thiết kế thông báo trạng thái dễ tiếp cận và đánh giá mô hình tư duy qua nghiên cứu người dùng.

## 2. Mô hình tư duy là gì?

**Mô hình tư duy của người dùng (mental model)** là hình dung bên trong mà một người dùng xây dựng để dự đoán hệ thống hoạt động như thế nào. Mô hình này giúp họ trả lời các câu hỏi như:

- “Nhấn nút này sẽ xảy ra điều gì?”
- “Kết quả đang được lưu trên thiết bị hay trên máy chủ?”
- “Tôi có thể quay lại và sửa bài nộp không?”
- “Khi mất mạng, thông tin vừa nhập có biến mất không?”
- “Điểm số được cập nhật ngay hay chỉ sau khi giáo viên chấm?”

Người dùng tạo mô hình từ kinh nghiệm trước đây, tên gọi và biểu tượng trong giao diện, phản hồi họ nhận được và những lần sử dụng thành công hoặc thất bại. Người mới dùng và người dùng thường xuyên có thể có **những mô hình khác nhau** cho cùng một sản phẩm.

Một mô hình tư duy không nhất thiết mô tả kỹ thuật chính xác. Người dùng có thể hiểu biểu tượng thư mục như “nơi chứa tài liệu”, dù bên trong hệ thống là bản ghi và đường dẫn đến kho đối tượng. Sự đơn giản hóa này hữu ích nếu nó dẫn đến **dự đoán đúng những hành vi quan trọng**. Không cần buộc người dùng hiểu cấu trúc CSDL để hoàn thành công việc.

### 2.1. Ba loại mô hình dễ nhầm lẫn

| Mô hình | Thuộc về ai? | Mục đích | Ví dụ với thao tác lưu bài học |
| --- | --- | --- | --- |
| **Mô hình tư duy** | Người dùng hình thành trong quá trình sử dụng | Dự đoán điều gì sẽ xảy ra | “Khi thấy dấu xác nhận, tôi có thể đóng trang mà không mất bài.” |
| **Mô hình khái niệm** | Nhóm thiết kế chủ động xây dựng và truyền đạt | Giúp người dùng hiểu chức năng và quan hệ giữa các đối tượng | “Bản nháp được lưu tự động; nộp bài là bước xác nhận riêng.” |
| **Mô hình triển khai** | Hệ thống phần mềm thực tế | Thực hiện các quy tắc, trạng thái và giao thức | Trình duyệt gửi yêu cầu, server kiểm quyền, CSDL commit và trả kết quả. |

Ba mô hình không buộc phải giống nhau đến từng chi tiết. Nhưng **những lời hứa người dùng dựa vào phải khớp với hành vi hệ thống**. Nếu giao diện nói “Đã lưu” khi dữ liệu mới tồn tại trong bộ nhớ trình duyệt, mô hình khái niệm đang tạo một cam kết sai.

### 2.2. Ví dụ về sự lệch mô hình

Một nền tảng học tập có chức năng lưu bản nháp:

1. Người học gõ nội dung, thấy nhãn **“Đã lưu”**.
2. Nhãn thực tế chỉ có nghĩa là nội dung đã được ghi vào bộ nhớ cục bộ của tab.
3. Người học chuyển sang thiết bị khác và không tìm thấy bản nháp.
4. Họ kết luận hệ thống làm mất bài, dù chương trình phía trình duyệt thực hiện đúng theo cách triển khai.

Vấn đề không nằm ở việc người học “không hiểu kỹ thuật”; chính giao diện đã khiến họ suy ra trạng thái không được bảo đảm. Nhãn rõ nghĩa hơn có thể là **“Đã lưu trên thiết bị này”**, hoặc nhóm sản phẩm cần thực hiện đồng bộ máy chủ trước khi hiển thị **“Đã lưu trên tài khoản”**.

## 3. Từ mục tiêu của người dùng đến hành động và phản hồi

Người dùng thường bắt đầu từ một **mục tiêu**, không phải từ kiến trúc phần mềm. Chẳng hạn “Tôi muốn hoàn thành bài trắc nghiệm và chắc chắn bài đã được nộp”.

Có thể mô tả một vòng tương tác:

```mermaid
flowchart LR
    G["Mục tiêu: nộp bài"] --> I["Hình thành ý định"]
    I --> A["Chọn và thực hiện thao tác"]
    A --> S["Hệ thống thay đổi trạng thái"]
    S --> F["Giao diện hiển thị phản hồi"]
    F --> E["Người dùng diễn giải kết quả"]
    E --> G
```

Hai khoảng cách thường được nhắc tới trong thiết kế tương tác là:

- **Khoảng cách thực hiện (gulf of execution):** người dùng biết mình muốn gì nhưng khó tìm hoặc hiểu thao tác cần làm. Ví dụ nút nộp bị ẩn trong menu không rõ nghĩa.
- **Khoảng cách đánh giá (gulf of evaluation):** người dùng đã thao tác nhưng không biết hệ thống đang ở đâu, đã đạt mục tiêu chưa. Ví dụ nút biến mất mà không có trạng thái thành công hay thất bại.

Một giao diện tốt giảm cả hai khoảng cách: chức năng có thể được phát hiện, cách dùng dễ dự đoán và trạng thái sau thao tác có thể được nhận biết.

### 3.1. Các nguyên tắc hỗ trợ mô hình tư duy

| Nguyên tắc | Câu hỏi thiết kế | Ví dụ |
| --- | --- | --- |
| **Tính hiển thị (visibility)** | Người dùng có thấy trạng thái và lựa chọn quan trọng không? | Hiện “Đang lưu…” cạnh bản nháp. |
| **Phản hồi (feedback)** | Hành động có tạo tín hiệu kịp thời và đúng nghĩa không? | Khi gửi thành công, hiện “Đã nộp” kèm thời gian nếu có bằng chứng. |
| **Dấu hiệu tương tác (signifier)** | Người dùng có nhận ra thành phần nào có thể bấm, kéo, nhập không? | Nút có nhãn “Nộp bài” rõ ràng thay vì chỉ một biểu tượng mơ hồ. |
| **Ánh xạ (mapping)** | Điều khiển liên quan trực quan tới kết quả không? | Nút “Xóa câu trả lời” nằm cạnh chính câu trả lời cần xóa. |
| **Tính nhất quán (consistency)** | Những hành động tương tự có tên gọi và phản hồi tương tự không? | Cùng thuật ngữ “Bản nháp” trên các màn hình. |
| **Ràng buộc có chủ đích (constraints)** | Giao diện có ngăn hành động không hợp lệ hoặc nguy hiểm không? | Không cho nộp khi chưa hoàn thành trường bắt buộc, kèm giải thích. |
| **Khả năng khôi phục (recoverability)** | Khi sai hoặc thất bại, người dùng có biết cách tiếp tục không? | Thông báo lỗi có nút “Thử lại” hoặc “Khôi phục bản nháp” khi khả thi. |

Không có nguyên tắc nào thay thế việc quan sát người dùng thực tế. Một nhãn có thể rõ ràng với người thiết kế nhưng khó hiểu với nhóm người dùng ít kinh nghiệm hoặc dùng từ vựng khác.

## 4. Trạng thái hệ thống và trạng thái người dùng nhìn thấy

**Trạng thái hệ thống (system state)** là tập thông tin xác định hệ thống đang ở tình huống nào, từ đó quyết định các thao tác được phép và kết quả có thể xảy ra. **Trạng thái hiển thị (presentation/UI state)** là phần thông tin giao diện biểu diễn cho người dùng.

Ví dụ, một thao tác nộp bài có thể liên quan đến nhiều lớp:

- Trình duyệt biết người dùng đã nhấn nút.
- Yêu cầu HTTP đang được gửi.
- API đã nhận yêu cầu và kiểm tra quyền.
- Cơ sở dữ liệu đang xử lý giao dịch.
- Giao dịch đã commit nhưng phản hồi có thể chưa đến trình duyệt.
- Trình duyệt nhận xác nhận, cập nhật giao diện.
- Máy chủ có thể cần chấm điểm hoặc phát thông báo sau đó.

Nếu tất cả các trạng thái nội bộ đều được phơi bày bằng thông điệp kỹ thuật, người dùng dễ bị quá tải. Ngược lại, nếu chỉ hiện **“Đang xử lý…”** mãi không đổi, họ không biết cần làm gì. Thiết kế cần một **mức trừu tượng có ý nghĩa với nhiệm vụ**.

### 4.1. Tách trạng thái tác vụ và trạng thái dữ liệu

Với chức năng lưu bản nháp, có thể có:

- **Trạng thái tác vụ:** chưa thay đổi → có thay đổi chưa lưu → đang lưu → lưu thành công hoặc lưu thất bại.
- **Trạng thái kết nối:** trực tuyến, mất kết nối, đang kết nối lại.
- **Trạng thái đồng bộ:** chỉ có bản cục bộ, đang đồng bộ, đã đồng bộ với máy chủ, có xung đột.
- **Trạng thái quyền:** có quyền chỉnh sửa, chỉ đọc, phiên đăng nhập hết hạn.

Đây là **những chiều trạng thái khác nhau**. Nếu gom chúng thành một cờ `loading` duy nhất, giao diện khó diễn đạt chính xác. Ví dụ “không có mạng” có thể xảy ra đồng thời với “bản nháp đã lưu cục bộ”; không nên thay cả hai bằng “lỗi”.

| Tình huống | Thông điệp dễ hiểu | Điều hệ thống phải bảo đảm |
| --- | --- | --- |
| Chưa sửa dữ liệu | “Chưa có thay đổi” hoặc không cần thông báo | UI phản ánh dữ liệu hiện tại. |
| Có thay đổi chưa gửi | “Có thay đổi chưa lưu” | Không đánh dấu đã lưu trên máy chủ. |
| Đã gửi và đang chờ kết quả | “Đang lưu…” | Trạng thái chưa được công bố là hoàn tất. |
| Đã được máy chủ xác nhận lưu | “Đã lưu lúc 14:32” | Có bằng chứng xác nhận theo hợp đồng lưu trữ. |
| Có bản cục bộ, chưa đồng bộ | “Đã lưu trên thiết bị; đang chờ đồng bộ” | Nội dung thực sự được lưu cục bộ như thông báo. |
| Không lưu được | “Chưa lưu được. Thử lại” | Không gợi ý rằng dữ liệu đã an toàn ở máy chủ. |
| Xung đột giữa các phiên bản | “Bản nháp đã thay đổi trên thiết bị khác” | Có phương án đối chiếu hoặc giải quyết phù hợp. |

**Nguyên tắc cốt lõi:** một trạng thái hiển thị nên tương ứng với một cam kết người dùng có thể dựa vào. Nếu thông điệp là “Hoàn tất”, cần xác định chính xác phần việc nào đã hoàn tất và ở đâu.

### 4.2. Trạng thái hiện tại, tiến độ và lịch sử

Ba loại thông tin này có nhiệm vụ khác nhau:

1. **Trạng thái hiện tại:** “Đang chấm bài”, “Đã nộp”, “Chưa đồng bộ”.
2. **Tiến độ:** “Đã tải 4/10 MB”, “Đang xử lý mục 7/20”, nếu tổng công việc có thể đo hợp lý.
3. **Lịch sử/sự kiện:** “Bài được nộp lúc 14:32”, “Giáo viên đã chấm lúc 16:15”.

Thanh tiến độ phần trăm chỉ phù hợp nếu hệ thống có khả năng ước lượng phần công việc đã hoàn thành. Nếu tổng thời gian không xác định, dùng chỉ báo đang hoạt động cùng lời giải thích hoặc mốc công việc; **không giả vờ đã hoàn thành 95% chỉ vì đã chờ lâu**.

## 5. Thiết kế phản hồi phù hợp với thời gian xử lý

Con người cảm nhận thời gian và sự chờ đợi. Nếu phản hồi quá chậm hoặc không có, họ có thể nhấn nút nhiều lần, bỏ trang hoặc cho rằng hệ thống lỗi.

Những khoảng dưới đây là **quy tắc kinh nghiệm thường dùng**, không phải tiêu chuẩn thời gian bắt buộc cho mọi người dùng và mọi thiết bị:

| Quy mô thời gian | Phản hồi nên cân nhắc | Rủi ro nếu không phản hồi |
| --- | --- | --- |
| Gần như tức thì | Thay đổi trực quan của nút hoặc nội dung tương ứng | Người dùng không chắc thao tác được nhận. |
| Có độ chờ dễ nhận thấy | Hiện trạng thái đang làm việc, có thể làm mờ hoặc khóa thao tác trùng khi phù hợp | Người dùng nhấn lặp lại hoặc rời bỏ. |
| Tác vụ kéo dài | Giải thích công việc, tiến độ nếu đo được, tùy chọn hủy hoặc tiếp tục khi phù hợp | Người dùng không biết còn phải chờ bao lâu. |
| Chờ quá lâu hoặc lỗi | Hiện nguyên nhân ở mức có ích, cách thử lại, kênh phục hồi | Người dùng mắc kẹt hoặc mất dữ liệu. |

Không nên bật tắt một spinner quá nhanh gây nhấp nháy khi tác vụ hoàn thành ngay. Nhưng việc trì hoãn hiển thị spinner **không được trì hoãn xác nhận hoặc che lỗi**. Phản hồi nên dựa trên trạng thái thực tế và nhu cầu người dùng.

### 5.1. Phản hồi xác nhận khác với phản hồi bắt đầu

Sau khi nhấn **“Nộp bài”**, hai câu sau không tương đương:

- **“Đã nhận yêu cầu nộp bài”**: máy chủ hoặc hàng đợi đã tiếp nhận công việc; xử lý có thể chưa hoàn tất.
- **“Bài đã nộp thành công”**: hệ thống xác nhận thao tác nộp đáp ứng hợp đồng, ví dụ bài đã được lưu bền vững và ghi nhận.

Nếu API chỉ trả xác nhận **đã tiếp nhận để xử lý sau**, giao diện không nên hiển thị thành công cuối cùng. Có thể sử dụng trạng thái trung gian như “Đang xử lý bài nộp”; sau đó cập nhật khi nhận kết quả từ máy chủ.

### 5.2. Phản hồi lạc quan (optimistic UI)

**Optimistic UI** là cách cập nhật giao diện theo giả định thao tác sắp thành công, trước khi máy chủ xác nhận. Nó có thể giúp tương tác có cảm giác nhanh, ví dụ bấm “Thích” một bài viết hoặc đánh dấu một mục trong danh sách.

Tuy nhiên, cần phân biệt **trạng thái dự kiến** và **trạng thái được xác nhận**. Nếu thao tác thất bại, giao diện phải hoàn tác hoặc cho biết kết quả thật.

| Thao tác | Có nên cân nhắc optimistic UI? | Điều kiện |
| --- | --- | --- |
| Bật/tắt trạng thái đánh dấu cá nhân | Có thể | Có cách đồng bộ và xử lý khi ghi thất bại. |
| Sắp xếp danh sách hiển thị cục bộ | Thường hợp lý | Nếu không đụng đến trạng thái chia sẻ chưa xác nhận. |
| Nộp bài thi chính thức | Cần rất thận trọng | Không thông báo “đã nộp” trước xác nhận theo hợp đồng. |
| Thanh toán hoặc chuyển tiền | Không được hiển thị kết quả cuối cùng khi chưa xác nhận | Cần xử lý trạng thái chưa rõ và chống gửi trùng. |

Phản hồi lạc quan không tự làm mạng hoặc cơ sở dữ liệu nhanh hơn; nó giảm **độ trễ cảm nhận** trong những tương tác có thể sửa hoặc khôi phục an toàn.

## 6. Mô hình hóa giao diện bằng máy trạng thái

Khi trạng thái có nhiều trường hợp và chuyển tiếp, biểu diễn bằng **máy trạng thái hữu hạn (finite-state machine, FSM)** giúp tránh những tình huống mâu thuẫn.

Giả sử hệ thống nộp bài có các trạng thái:

- `editing`: người học đang chỉnh sửa.
- `submitting`: yêu cầu đã được gửi, chưa có kết luận.
- `pending`: máy chủ xác nhận đã tiếp nhận, cần chờ xử lý cuối cùng.
- `submitted`: bài được xác nhận hoàn tất nộp theo hợp đồng.
- `failed`: biết yêu cầu không thành công hoặc không thể hoàn tất và cần hành động.
- `unknown`: không biết kết quả cuối cùng do kết nối mất sau khi gửi, cần đối soát với server.

```mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> Submitting: Nhấn Nộp bài
    Submitting --> Submitted: Xác nhận đã nộp
    Submitting --> Pending: Đã tiếp nhận, xử lý sau
    Submitting --> Failed: Server từ chối / lỗi xác định
    Submitting --> Unknown: Mất phản hồi, chưa biết kết quả
    Pending --> Submitted: Trạng thái server hoàn tất
    Pending --> Failed: Xử lý cuối cùng thất bại
    Pending --> Unknown: Không truy vấn được trạng thái
    Unknown --> Submitted: Tra cứu xác nhận đã nộp
    Unknown --> Pending: Tra cứu cho biết còn xử lý
    Unknown --> Failed: Tra cứu xác nhận thất bại
    Failed --> Editing: Sửa dữ liệu hoặc thử lại an toàn
```

Sơ đồ là mô hình minh họa. Hợp đồng thật cần quy định rõ **trạng thái `unknown` khác `failed`**: nếu mạng bị đứt sau khi server commit, client không nhận được phản hồi không đồng nghĩa server chưa lưu. Thử lại không kiểm soát có thể tạo hai bài nộp.

### 6.1. Bảng trạng thái và hành động cho phép

| Trạng thái | Điều người dùng nhìn thấy | Hành động cho phép | Nguồn xác nhận |
| --- | --- | --- | --- |
| `editing` | “Bạn chưa nộp bài” | Chỉnh sửa, nộp | Dữ liệu giao diện |
| `submitting` | “Đang gửi bài…” | Theo dõi, có thể hủy nếu API hỗ trợ thật | Yêu cầu đang chờ |
| `pending` | “Đã tiếp nhận, đang xử lý” | Xem trạng thái, rời trang nếu có cơ chế theo dõi | Server xác nhận tiếp nhận |
| `submitted` | “Đã nộp thành công” | Xem xác nhận, xem lại theo chính sách | Server xác nhận kết quả cuối |
| `failed` | “Không nộp được” kèm lý do và cách sửa | Sửa, thử lại | Kết quả thất bại đã biết |
| `unknown` | “Chưa xác định được kết quả. Đang kiểm tra…” | Tra cứu trạng thái, thử lại an toàn khi được hướng dẫn | Mất phản hồi hoặc chưa có dữ liệu xác nhận |

Hệ thống có thể có thêm trạng thái `expired`, `cancelled`, `conflicted` hoặc `graded` nếu sản phẩm yêu cầu. **Không nên tăng số trạng thái chỉ để phản ánh từng hàm nội bộ**; người dùng cần những phân biệt dẫn đến hành động hoặc kỳ vọng khác nhau.

### 6.2. Bất biến của máy trạng thái

Một số quy luật quan trọng có thể biến thành kiểm thử:

- Trạng thái `submitted` chỉ xuất hiện khi có xác nhận hợp lệ theo hợp đồng.
- Khi chưa xác định được kết quả, giao diện không đồng thời hiển thị “đã nộp” và “nộp thất bại”.
- Thao tác không hợp lệ trong một trạng thái phải được từ chối có giải thích hoặc không xuất hiện.
- Một phản hồi của yêu cầu cũ không được ghi đè dữ liệu mới hơn.
- Nếu có tác vụ không thể hủy, giao diện không được hiển thị nút “Hủy” với lời hứa hủy chắc chắn.

Bất biến giúp nối logic ứng dụng với thiết kế giao diện; chúng không chỉ là tiêu chí trực quan.

## 7. Kết nối trạng thái giao diện với API và dữ liệu thực tế

Trong hệ thống phân tán, có thể có sự khác nhau giữa **đã gửi**, **đã tiếp nhận**, **đã xử lý** và **đã lưu**. Trạng thái hiển thị phải bắt nguồn từ hợp đồng máy chủ rõ ràng, không chỉ từ việc một hàm JavaScript hoàn tất.

### 7.1. Một hành trình nộp bài đúng ngữ nghĩa

Ví dụ luồng nộp đồng bộ, trong đó API chỉ xác nhận thành công sau khi dữ liệu đã được ghi theo cam kết:

```mermaid
sequenceDiagram
    actor U as Người học
    participant UI as Giao diện
    participant API as Máy chủ
    participant DB as Cơ sở dữ liệu
    U->>UI: Nhấn "Nộp bài"
    UI->>UI: Hiện "Đang gửi"
    UI->>API: POST /submissions
    API->>API: Xác thực và kiểm tra quyền
    API->>DB: Ghi bài nộp
    DB-->>API: Commit thành công
    API-->>UI: Xác nhận đã nộp
    UI-->>U: Hiện "Đã nộp thành công"
```

Luồng này minh họa một điều kiện đủ cho thông điệp “đã nộp” theo hợp đồng. Nếu server chuyển tác vụ sang hàng đợi, sự kiện **hàng đợi đã nhận** chỉ chứng minh yêu cầu đã được tiếp nhận; trạng thái giao diện phải phản ánh sự khác biệt đó.

### 7.2. HTTP status không thay thế hợp đồng nghiệp vụ

| Phản hồi | Ý nghĩa thường gặp | Lưu ý cho UI |
| --- | --- | --- |
| `200 OK` | Server xử lý thành công yêu cầu HTTP | Cần đọc nội dung hợp đồng để biết đã nộp hay chỉ hoàn thành một bước. |
| `201 Created` | Đã tạo tài nguyên | Chỉ nói “đã nộp” nếu tài nguyên được tạo có trạng thái nộp cuối cùng. |
| `202 Accepted` | Đã tiếp nhận yêu cầu xử lý, có thể chưa hoàn tất | Hiển thị “đang xử lý” và theo dõi kết quả khi API hỗ trợ. |
| `400 Bad Request` hoặc lỗi xác thực đầu vào được quy định | Yêu cầu không hợp lệ | Chỉ ra trường cần sửa, giữ dữ liệu người dùng khi an toàn. |
| `401 Unauthorized` | Cần xác thực hợp lệ | Cho đăng nhập lại và có cơ chế giữ bản nháp theo chính sách. |
| `403 Forbidden` | Không có quyền thực hiện | Giải thích giới hạn, không gợi ý gửi lại sẽ thành công nếu quyền không đổi. |
| `409 Conflict` | Xung đột với trạng thái tài nguyên | Cho người dùng xem/xử lý xung đột theo nghiệp vụ. |
| `5xx` | Server không xử lý được như dự kiến | Tránh báo thành công; nếu kết quả ghi chưa biết, cần tra cứu để đối soát. |

Đây là cách diễn giải khái quát; một HTTP status **không tự đủ** để xác định mọi trạng thái nghiệp vụ. Phải có cấu trúc phản hồi, mã lỗi, định danh tác vụ và quy tắc tra cứu rõ ràng.

### 7.3. Mất phản hồi có nghĩa gì?

Kịch bản khó:

1. Người học nhấn “Nộp bài”, yêu cầu đến máy chủ.
2. CSDL commit thành công.
3. Mạng đứt trước khi client nhận phản hồi.
4. Trình duyệt báo timeout.

Từ phía trình duyệt, **không đủ thông tin để kết luận bài đã nộp hay chưa**. Giao diện phù hợp có thể nói “Chưa xác định được kết quả. Đang kiểm tra trạng thái bài nộp.” Server nên hỗ trợ tra cứu theo định danh bài nộp hoặc khóa idempotency; nếu cho thử lại, cần thiết kế để thao tác lặp không tạo kết quả ngoài ý muốn.

Đây là ví dụ trực tiếp của việc **logic mạng và giao dịch dữ liệu chi phối thiết kế trải nghiệm**, không chỉ nằm trong tài liệu backend.

## 8. Ví dụ mã: trình bày trạng thái bằng một nguồn sự thật rõ ràng

Một lỗi lập trình giao diện thường gặp là dùng nhiều cờ boolean độc lập:

```javascript
let isLoading = true;
let isSuccess = true;
let isError = true;
```

Ba cờ này có thể cùng đúng, khiến màn hình vừa quay spinner, vừa báo thành công và vừa báo lỗi. Với một tác vụ có kết quả loại trừ nhau, dùng **một trạng thái được định nghĩa rõ** giúp giảm tình huống mâu thuẫn.

Ví dụ minh họa JavaScript thuần, không phụ thuộc thư viện UI:

```javascript
const labels = {
  editing: "Bạn chưa nộp bài",
  submitting: "Đang gửi bài…",
  pending: "Đã tiếp nhận; đang xử lý",
  submitted: "Đã nộp thành công",
  failed: "Không nộp được. Kiểm tra và thử lại",
  unknown: "Chưa xác định được kết quả; hãy kiểm tra trạng thái"
};

function stateView(status) {
  if (!(status in labels)) {
    throw new Error("Unknown submission status");
  }
  return {
    message: labels[status],
    submitEnabled: status === "editing" || status === "failed",
    showCheckStatus: status === "pending" || status === "unknown"
  };
}

function renderSubmission(status, statusNode, submitButton) {
  const view = stateView(status);
  statusNode.textContent = view.message;
  submitButton.disabled = !view.submitEnabled;
}
```

Hàm `stateView` chuyển trạng thái miền nghiệp vụ thành cách trình bày; nhờ tách biệt, ta có thể kiểm thử từng trạng thái mà không cần gọi mạng. Trong sản phẩm thật, cần thêm sự kiện chuyển trạng thái, phiên bản yêu cầu, xác thực và phương thức tra cứu kết quả.

### 8.1. Chống phản hồi cũ ghi đè trạng thái mới

Giả sử người dùng nhập từ khóa “thuật toán”, rồi đổi thành “cơ sở dữ liệu”. Hai yêu cầu tìm kiếm chạy đồng thời. Yêu cầu cũ có thể phản hồi **sau** yêu cầu mới; nếu UI luôn hiển thị phản hồi đến cuối cùng, người dùng thấy kết quả không khớp từ khóa hiện tại.

Một cách phòng tránh là gắn mỗi lần tìm kiếm với số thứ tự:

```javascript
let latestRequest = 0;

async function searchLessons(query, outputNode) {
  const requestId = ++latestRequest;
  outputNode.textContent = "Đang tìm kiếm…";

  try {
    const response = await fetch(
      "/api/lessons?q=" + encodeURIComponent(query)
    );
    if (!response.ok) throw new Error("Search failed");

    const lessons = await response.json();
    if (requestId !== latestRequest) return; // Bỏ kết quả cũ.

    outputNode.textContent = lessons.length
      ? "Tìm thấy " + lessons.length + " bài học"
      : "Không tìm thấy bài học";
  } catch (error) {
    if (requestId !== latestRequest) return;
    outputNode.textContent = "Không tìm kiếm được. Hãy thử lại.";
  }
}
```

Đây là ví dụ minh họa nguyên lý **chỉ cập nhật giao diện bằng kết quả của yêu cầu hiện hành**. Trong triển khai thực tế có thể dùng hủy yêu cầu cũ (như `AbortController`) để tiết kiệm tài nguyên; tuy nhiên hủy phía client không bảo đảm server đã ngừng xử lý. Đối với thao tác ghi, cần bảo đảm thứ tự và phiên bản dữ liệu ở server; bộ đếm UI đơn lẻ không giải quyết được xung đột dữ liệu.

## 9. Phản hồi trạng thái phải dễ hiểu và dễ tiếp cận

Trình bày trạng thái không chỉ là đổi màu xanh hoặc đỏ. Giao diện cần dùng **văn bản rõ nghĩa, biểu tượng có nhãn khi cần và tín hiệu thích hợp cho các cách tương tác khác nhau**.

### 9.1. Không phụ thuộc chỉ vào màu sắc

| Chưa đủ rõ | Tốt hơn |
| --- | --- |
| Dấu chấm màu xanh | “Đã đồng bộ” kèm biểu tượng hoặc trạng thái có tên |
| Viền trường nhập màu đỏ | “Email chưa đúng định dạng” đặt gần trường tương ứng |
| Spinner không lời giải thích | “Đang nộp bài…” |
| Popup “Có lỗi xảy ra” | “Không lưu được bản nháp. Nội dung vẫn còn trên thiết bị này. Thử lại” khi điều này được bảo đảm |

Dùng ngôn ngữ mô tả **điều đang xảy ra và hành động tiếp theo**. Tránh đưa stack trace, mã lỗi nội bộ hoặc thông tin riêng tư không cần thiết vào thông báo cho người dùng. Mã tham chiếu hỗ trợ có thể hữu ích khi cần liên hệ chăm sóc khách hàng.

### 9.2. Công nghệ hỗ trợ và thông báo động

Với trang web, văn bản trạng thái thay đổi sau khi người dùng thao tác cần được trình bày cho người dùng bàn phím và công nghệ hỗ trợ. Có thể dùng vùng thông báo động:

```html
<p id="submission-status" role="status" aria-live="polite">
  Bạn chưa nộp bài
</p>
<button type="button" id="submit-button">Nộp bài</button>
```

`role="status"` thường đã hàm ý cập nhật thông báo theo chế độ `polite`; ghi thêm `aria-live="polite"` ở đây để làm rõ ý định, không phải yêu cầu mọi trường hợp đều phải lặp thuộc tính. Khi mã cập nhật `textContent` của phần tử trạng thái đã có trong DOM, nhiều công nghệ hỗ trợ có thể thông báo nội dung mới mà không ép chuyển tiêu điểm.

Đối với lỗi quan trọng cần xử lý ngay, có thể cân nhắc `role="alert"`, nhưng **không lạm dụng** vì các cảnh báo dồn dập làm gián đoạn người dùng. Cần thử với trình đọc màn hình, trình duyệt và thiết bị mục tiêu: việc thuộc tính có mặt trong HTML không tự chứng minh trải nghiệm thực tế đã tốt.

### 9.3. Trạng thái tải và điều khiển

- Khi vô hiệu hóa nút để ngăn gửi trùng, cần cho biết **vì sao chưa thể thao tác**, tránh để nút bị mờ mà không có lời giải thích.
- Nếu người dùng cần hủy tác vụ, chỉ cung cấp nút “Hủy” khi hệ thống có khả năng hủy với ngữ nghĩa được định nghĩa.
- Khi có lỗi trường nhập, thông báo phải liên hệ với trường tương ứng; hỗ trợ bàn phím, thứ tự focus hợp lý và hướng dẫn sửa.
- Khi tác vụ dài kết thúc, có thể giữ vị trí người dùng và thông báo trạng thái thay vì tự động chuyển màn hình gây mất ngữ cảnh.
- Nếu có đồng hồ đếm ngược hoặc tiến độ, văn bản phải rõ đơn vị và không giả độ chính xác.

### 9.4. Tính nhất quán về thuật ngữ

Các từ **“Lưu bản nháp”**, **“Nộp bài”**, **“Gửi để chấm”**, **“Đã chấm”** có ý nghĩa khác nhau. Không nên dùng “Hoàn thành” cho cả kết thúc nhập dữ liệu, lưu bản nháp và nộp chính thức. Cùng một thuật ngữ nên có **cùng ý nghĩa trên các màn hình**; nếu một chức năng cần tên gọi đặc biệt, hãy giải thích đúng bối cảnh.

## 10. Hạn chế lỗi và hỗ trợ khôi phục

Một mô hình tư duy đúng giúp người dùng **dự đoán**; một thiết kế tốt còn giúp họ **phục hồi** khi dự đoán sai hoặc hệ thống lỗi.

### 10.1. Ngăn lỗi trước khi xảy ra

Ví dụ trong một biểu mẫu nộp bài:

- Nêu rõ trường bắt buộc, kiểu dữ liệu, giới hạn tệp và thời hạn nộp trước khi người dùng mất công nhập.
- Kiểm tra lỗi ngay khi phù hợp, không bắt người dùng chỉ biết toàn bộ lỗi sau khi bấm nộp.
- Xác nhận trước hành động không thể đảo ngược; tránh hộp thoại xác nhận cho mọi thao tác nhỏ vì tạo thói quen bấm bỏ qua.
- Nếu có dữ liệu chưa lưu và người dùng sắp rời trang, cân nhắc cảnh báo hoặc lưu bản nháp, nhưng **không hứa lưu được nếu hệ thống chưa làm được**.

### 10.2. Phục hồi sau lỗi

Một thông báo lỗi nên trả lời, khi có thể:

1. **Điều gì không hoàn tất?** “Bài chưa được nộp thành công”.
2. **Dữ liệu hiện tại ở đâu?** “Nội dung vẫn có trong bản nháp trên thiết bị này” nếu đúng.
3. **Người dùng có thể làm gì?** “Kiểm tra kết nối”, “Thử lại”, “Xem trạng thái bài nộp”, “Liên hệ hỗ trợ”.
4. **Có mất dữ liệu hoặc khả năng gửi trùng không?** Nếu kết quả chưa rõ, dùng thông báo trung tính và cách đối soát.

Ví dụ, “Mất kết nối. Vui lòng nộp lại ngay” có thể không an toàn nếu máy chủ đã nhận bài. Thông báo phù hợp hơn là “Mất kết nối trước khi nhận xác nhận; hãy kiểm tra trạng thái bài nộp” khi có chức năng kiểm tra.

### 10.3. Hoàn tác và thao tác không thể hoàn tác

**Undo** giúp giảm chi phí lỗi và cho phép khám phá giao diện. Tuy nhiên, “Hoàn tác” chỉ nên có khi hệ thống thực sự có thể đảo ngược hành động, bao gồm hiệu ứng trên dữ liệu, thông báo và bên thứ ba.

Nếu một thao tác xóa đã lan sang dịch vụ khác hoặc đã gửi email, phục hồi có thể chỉ là **thực hiện hành động bù**, không thể xóa mọi tác động đã xảy ra. Giao diện phải truyền đạt giới hạn này, thay vì hứa hẹn quay về trạng thái cũ hoàn toàn.

## 11. Đánh giá mô hình tư duy bằng nghiên cứu và kiểm thử

Người thiết kế không thể suy ra toàn bộ mô hình tư duy của người dùng chỉ từ cảm nhận cá nhân. Cần **quan sát hành vi**, hỏi cách người dùng diễn giải và kiểm tra liệu thông điệp có khiến họ đưa ra quyết định đúng hay không.

### 11.1. Phỏng vấn và quan sát

Các câu hỏi có ích:

- “Bạn nghĩ điều gì đã xảy ra khi bấm nút này?”
- “Dấu xác nhận này có nghĩa gì với bạn?”
- “Bạn sẽ làm gì nếu mất mạng ngay sau khi nộp?”
- “Bạn nghĩ bản nháp này có trên điện thoại khác không?”
- “Làm sao bạn biết bài đã được chấm và điểm đã được công bố?”

Không nên chỉ hỏi “Giao diện có dễ dùng không?” vì người dùng có thể trả lời tích cực dù hiểu sai trạng thái. Yêu cầu họ **giải thích bằng lời** và thử thực hiện một tác vụ cụ thể thường cho bằng chứng tốt hơn.

### 11.2. Kiểm thử tính dễ sử dụng (usability testing)

Thiết kế một nhiệm vụ thực tế: “Bạn có 3 phút để nộp bài. Sau khi nộp, hãy chứng minh rằng hệ thống đã ghi nhận bài của bạn.” Quan sát:

- Người dùng tìm nút và hiểu nhãn như thế nào.
- Họ phản ứng ra sao với trạng thái “Đang gửi”, “Đã tiếp nhận” và “Đã nộp”.
- Họ có nhấn lặp, rời trang hoặc thử lại khi mạng mất không.
- Họ có tìm được cách kiểm tra trạng thái bài nộp không.
- Họ giải thích dấu xác nhận có đúng theo hợp đồng không.

Kết quả cần ghi nhận **tình huống và lý do**. Một tỷ lệ hoàn thành tác vụ cao có thể vẫn che giấu tình trạng hiểu sai nếu người dùng “nộp xong” nhưng không thể xác định bài đã lưu.

### 11.3. Chỉ số có thể dùng

| Chỉ số | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- |
| Tỷ lệ hoàn thành tác vụ | Bao nhiêu người đạt mục tiêu theo tiêu chí quan sát? | Cần xác định “hoàn thành” độc lập với việc họ tự tin. |
| Thời gian thực hiện | Người dùng cần bao lâu để đạt mục tiêu? | Không phải càng ngắn càng tốt nếu dễ bấm sai hoặc không kiểm tra. |
| Số lần thao tác sai / gửi trùng | Giao diện có làm người dùng hành động nhầm? | Cần phân biệt lỗi thiết kế với lỗi mạng hoặc hành vi có chủ đích. |
| Khả năng giải thích trạng thái | Người dùng hiểu “Đã tiếp nhận” khác “Đã nộp” không? | Nên hỏi bằng lời và thử trong ngữ cảnh thật. |
| Khả năng tự phục hồi | Khi có lỗi, người dùng có tiếp tục được không? | Cần mô phỏng các trường hợp lỗi đại diện. |
| Mức độ tự tin và tin tưởng | Người dùng cảm thấy có thể dựa vào hệ thống không? | Là đánh giá chủ quan; cần đối chiếu với tính đúng đắn thực tế. |

### 11.4. Kiểm thử các trạng thái ít gặp

Trạng thái thành công bình thường chỉ là một phần trải nghiệm. Nên kiểm thử thêm:

- Phản hồi chậm hoặc mất mạng trong khi nộp.
- Máy chủ nhận được yêu cầu nhưng client timeout.
- Phiên đăng nhập hết hạn khi lưu bản nháp.
- Hai tab cùng chỉnh sửa một dữ liệu.
- Dữ liệu đã lưu cục bộ nhưng chưa đồng bộ.
- Lỗi tệp quá lớn hoặc định dạng không hỗ trợ.
- Người dùng dùng bàn phím, trình đọc màn hình hoặc màn hình nhỏ.

Với mỗi trường hợp, kiểm tra cả **hành vi của hệ thống**, **thông điệp hiển thị** và **cách người dùng diễn giải**. Đây là mối nối giữa kiểm thử phần mềm, độ tin cậy và HCI.

## 12. Ví dụ xuyên suốt: thiết kế lại chức năng lưu tiến độ học tập

Giả sử chức năng “Hoàn thành bài học” hiện có luồng cũ:

1. Người học nhấn nút.
2. Nút biến thành dấu tích xanh ngay.
3. Trình duyệt gửi yêu cầu qua mạng.
4. Nếu server lỗi, giao diện không đổi dấu tích; người học nghĩ bài đã lưu.

Đây là ví dụ điển hình của **mô hình tư duy sai do phản hồi không đúng trạng thái**. Ta muốn thiết kế lại mà không làm người dùng phải hiểu HTTP, retry hay giao dịch CSDL.

### 12.1. Xác định hợp đồng trước khi viết giao diện

Giả định yêu cầu sản phẩm:

- Một bài học được đánh dấu hoàn thành khi máy chủ xác nhận trạng thái đã lưu.
- Gửi lại yêu cầu cho cùng người học và bài học không làm tăng số lần hoàn thành.
- Nếu máy chủ không xác nhận, giao diện không được tuyên bố đã lưu.
- Người học có thể tra cứu trạng thái thật sau khi bị mất phản hồi.

Để hỗ trợ hợp đồng, backend có thể dùng khóa định danh, ràng buộc duy nhất và trạng thái có thể đọc lại từ CSDL. Những chi tiết này không nhất thiết xuất hiện trên màn hình nhưng quyết định **lời thông báo nào là đúng**.

### 12.2. Thiết kế các trạng thái người dùng nhận biết

| Trường hợp | Thông điệp | Điều khiển |
| --- | --- | --- |
| Chưa hoàn thành | “Đánh dấu hoàn thành” | Nút đánh dấu |
| Đang gửi | “Đang cập nhật tiến độ…” | Ngăn gửi trùng tạm thời, còn khả năng xem thông tin |
| Server xác nhận thành công | “Đã hoàn thành” | Dấu xác nhận; hành động phù hợp quy tắc sản phẩm |
| Server báo không lưu được | “Chưa lưu được tiến độ” | “Thử lại” nếu còn dữ liệu và thao tác an toàn |
| Mất phản hồi, kết quả chưa rõ | “Đang kiểm tra tiến độ…” | “Kiểm tra lại” hoặc tự đối soát nếu được hỗ trợ |
| Đã lưu cục bộ, chưa đồng bộ (nếu có offline) | “Đã lưu trên thiết bị, chưa đồng bộ” | Hiển thị tình trạng kết nối và cách đồng bộ |

Nếu sản phẩm không hỗ trợ lưu offline, **không được hiển thị trạng thái “đã lưu trên thiết bị” chỉ để trấn an**. Mỗi trạng thái phải có cơ chế tương ứng trong phần mềm.

### 12.3. Các trường hợp kiểm thử tối thiểu

Một bộ kiểm thử nên xác nhận:

1. Nhấn đánh dấu → UI hiện “Đang cập nhật” trước khi nhận kết quả.
2. Server commit thành công → UI hiện “Đã hoàn thành”.
3. Server trả thất bại → UI không giữ dấu tích thành công giả.
4. Yêu cầu đã commit nhưng phản hồi thất lạc → UI vào trạng thái chưa xác định và có đường tra cứu.
5. Bấm lặp → không tạo tiến độ trùng và không làm hỏng trạng thái.
6. Trạng thái mới được đọc từ server sau khi tải lại → giao diện đúng với dữ liệu lưu.
7. Người dùng dùng bàn phím và trình đọc màn hình → biết trạng thái thay đổi.
8. Dữ liệu của người học này không xuất hiện cho tài khoản khác nếu không được phép.

Những kiểm thử này bao phủ cả tính đúng đắn và khả năng truyền đạt trạng thái. Đo lường tác vụ với người dùng thật sẽ bổ sung bằng chứng rằng nhãn và luồng xử lý **được hiểu đúng**, không chỉ hoạt động theo mã nguồn.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Cho rằng người dùng hiểu giống lập trình viên | Thuật ngữ và cấu trúc màn hình khó đoán | Bắt đầu từ mục tiêu và từ vựng của người dùng. |
| Hiển thị thành công ngay sau khi gửi yêu cầu | Người dùng tưởng dữ liệu đã an toàn dù server có thể lỗi | Gắn xác nhận cuối với kết quả được bảo đảm. |
| Spinner không có thông điệp | Không biết đang làm gì và khi nào cần hành động | Dùng nhãn trạng thái và tiến độ có ý nghĩa. |
| Dùng một cờ `loading` cho mọi tình huống | Không phân biệt gửi, chờ xử lý, offline và lỗi | Mô hình hóa trạng thái theo nghiệp vụ. |
| Chỉ dùng màu để báo lỗi hoặc thành công | Người dùng có thể không nhận biết hoặc hiểu sai | Kèm văn bản, biểu tượng có tên và thông báo trợ năng. |
| Phơi bày toàn bộ trạng thái kỹ thuật | Quá nhiều chi tiết, tăng tải nhận thức | Dịch trạng thái kỹ thuật thành thông tin dẫn tới hành động. |
| Dùng nhãn “Đã lưu” cho dữ liệu chỉ ở bộ nhớ tab | Tạo kỳ vọng sai, dẫn đến mất niềm tin | Mô tả đúng nơi lưu và mức bảo đảm. |
| Báo timeout là thất bại chắc chắn | Có thể dẫn đến gửi trùng khi server đã commit | Có trạng thái chưa xác định và cơ chế tra cứu. |
| Thanh tiến độ phần trăm giả | Người dùng không tin khi tiến độ đứng lâu | Chỉ tính phần trăm từ công việc đo được. |
| Bỏ qua trường hợp ít gặp | Người dùng bị mắc kẹt khi có lỗi thực tế | Thử mất mạng, session hết hạn, tải dài, xung đột. |
| Chỉ đánh giá qua cảm nhận của nhóm | Mô hình tư duy của người dùng bị suy đoán | Quan sát tác vụ, hỏi họ diễn giải trạng thái. |
| Thiết kế Undo nhưng không hỗ trợ đảo ngược thật | Hứa hẹn sai về khả năng khôi phục | Nêu rõ hành động có thể hoàn tác và giới hạn. |

## 14. Bài tập thực hành

### Bài tập A — Phân biệt ba mô hình

Một ứng dụng học tập có biểu tượng đám mây và chữ **“Đã lưu”**. Thực tế, hệ thống chỉ ghi bản nháp vào bộ nhớ cục bộ và định kỳ gửi lên máy chủ khi có mạng.

1. Người dùng có thể hình thành mô hình tư duy nào về chữ “Đã lưu”?
2. Mô hình triển khai thật khác gì so với điều họ có thể suy ra?
3. Đề xuất hai thông điệp trạng thái khác nhau cho “đã lưu cục bộ” và “đã đồng bộ”.
4. Nếu server từ chối cập nhật vì xung đột, giao diện nên giúp người dùng làm gì?
5. Nêu một cách kiểm tra liệu người dùng hiểu đúng sự khác biệt giữa hai thông điệp.

### Bài tập B — Thiết kế máy trạng thái

Thiết kế chức năng tải một tài liệu bài học lên hệ thống với các trạng thái `idle`, `uploading`, `verifying`, `uploaded`, `failed` và `unknown`.

1. Vẽ sơ đồ trạng thái và gắn nhãn điều kiện chuyển tiếp.
2. Chỉ ra khi nào thông điệp “Tải lên thành công” là hợp lệ.
3. Phân biệt “đã truyền đủ byte” với “server đã xác minh và lưu tài liệu”.
4. Xác định khi nào có thể hủy tác vụ; có thể cần hành động bù nào không?
5. Viết ba bất biến để ngăn UI hiển thị thông điệp mâu thuẫn.

**Gợi ý:** Gửi đủ byte qua mạng không nhất thiết chứng minh dữ liệu đã được hệ thống lưu và xử lý đúng. Đặt một bước xác nhận cuối đúng hợp đồng giúp tránh hiểu lầm.

### Bài tập C — Xử lý kết quả tìm kiếm đến sai thứ tự

Người dùng tìm **“mạng”** rồi đổi nhanh sang **“cơ sở dữ liệu”**. Phản hồi tìm kiếm “cơ sở dữ liệu” đến trước, còn phản hồi “mạng” đến sau.

1. Nếu chỉ hiển thị phản hồi đến cuối cùng, người dùng sẽ thấy gì?
2. Đề xuất cơ chế bảo đảm kết quả hiển thị phù hợp với từ khóa hiện hành.
3. Khi yêu cầu bị hủy từ trình duyệt, có thể khẳng định máy chủ đã ngừng tìm kiếm không?
4. Kiểm thử nào chứng minh giao diện không bị phản hồi cũ ghi đè?
5. Nên hiển thị trạng thái gì khi từ khóa mới không có kết quả, và khi truy vấn mới thất bại?

### Bài tập D — Nghiên cứu mô hình tư duy

Chuẩn bị một buổi kiểm thử nhanh với người dùng về chức năng **nộp bài**:

1. Viết hai nhiệm vụ thực tế, trong đó một nhiệm vụ có sự cố mất mạng khi nộp.
2. Viết ba câu hỏi trung tính để tìm hiểu người dùng suy ra trạng thái nào.
3. Định nghĩa tiêu chí “hoàn thành” và “hiểu đúng” độc lập với cảm giác tự tin.
4. Liệt kê những quan sát cần ghi lại: bấm lặp, thử lại, tìm thông tin xác nhận, rời trang.
5. Đề xuất một thay đổi giao diện dựa trên một phát hiện giả định, rồi nêu cách kiểm tra lại.

## 15. Checklist thiết kế và kiểm thử trạng thái hệ thống

- [ ] Đã xác định người dùng, mục tiêu và hành động họ cần thực hiện.
- [ ] Đã phân biệt mô hình tư duy, mô hình khái niệm và cách hệ thống thật vận hành.
- [ ] Đã định nghĩa rõ “thành công”, “đang xử lý”, “thất bại” và “chưa xác định”.
- [ ] Mọi thông điệp về dữ liệu đã lưu đều có mức bảo đảm tương ứng từ hệ thống.
- [ ] Đã ghi các trạng thái và chuyển tiếp quan trọng, tránh kết hợp trạng thái mâu thuẫn.
- [ ] Đã xử lý mất mạng, timeout, retry, thao tác lặp và phản hồi đến sai thứ tự.
- [ ] Đã cung cấp phản hồi khi chờ và đường khôi phục sau lỗi phù hợp.
- [ ] Chỉ dùng tiến độ phần trăm khi có cơ sở đo được.
- [ ] Trạng thái quan trọng có văn bản rõ nghĩa, không chỉ dùng màu sắc.
- [ ] Đã kiểm tra khả năng sử dụng bàn phím và thông báo trạng thái với công nghệ hỗ trợ.
- [ ] Đã quan sát người dùng thực hiện tác vụ và kiểm tra họ hiểu đúng dấu xác nhận.
- [ ] Đã có kiểm thử cho cả logic trạng thái, dữ liệu và trải nghiệm khi gặp lỗi.

**Ghi nhớ:** Giao diện là nơi người dùng xây dựng hiểu biết về hệ thống. Thiết kế tốt giúp họ trả lời được ba câu hỏi: **“Tôi có thể làm gì?”, “Điều gì đang xảy ra?” và “Kết quả đã được bảo đảm đến mức nào?”**. Mô hình tư duy đúng được tạo nên bởi tên gọi, điều khiển và phản hồi rõ ràng, đồng thời phải được hậu thuẫn bằng logic trạng thái, xử lý mạng và dữ liệu thực tế.
