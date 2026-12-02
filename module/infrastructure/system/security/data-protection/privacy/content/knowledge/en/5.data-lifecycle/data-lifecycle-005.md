# Sử dụng và chia sẻ

## 1. Vai trò của sử dụng và chia sẻ trong vòng đời dữ liệu

Sau khi dữ liệu cá nhân được thu thập, tổ chức cần quyết định **dữ liệu sẽ được dùng để làm gì, ai được dùng, dùng trong bao lâu và có được chuyển cho bên khác hay không**. Đây là giai đoạn dễ phát sinh việc mở rộng mục đích: một địa chỉ email vốn được cung cấp để đăng nhập có thể được đưa vào danh sách quảng cáo; lịch sử học được lưu để phục hồi tiến độ có thể bị dùng để chấm điểm năng lực; một thư viện phân tích có thể gửi dữ liệu thiết bị tới nhà cung cấp ngoài dự kiến.

Trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**, chủ đề **Sử dụng và chia sẻ** thuộc chương **Vòng đời dữ liệu**. Nó nối tiếp việc xác định mục đích, giảm thu thập và đi trước quyết định lưu giữ, xóa, đồng thời liên quan trực tiếp đến minh bạch, quyền của chủ thể dữ liệu, **Privacy by Design** và đánh giá tác động quyền riêng tư.

Mục tiêu học tập:

- Phân biệt **sử dụng nội bộ**, **tiết lộ/chia sẻ**, **ủy thác xử lý**, **công bố** và **chuyển dữ liệu qua biên giới**.
- Kiểm tra liệu một cách dùng dữ liệu có phù hợp với **mục đích đã xác định và căn cứ xử lý hợp lệ** hay không.
- Thiết kế giới hạn truy cập, tối thiểu hóa dữ liệu, kiểm soát xuất dữ liệu và phòng ngừa việc dùng lại ngoài mục đích.
- Xác định trách nhiệm của controller, processor, bên nhận độc lập và các nhà xử lý phụ theo hoạt động thực tế.
- Đánh giá rủi ro của API, SDK, dịch vụ phân tích, nền tảng AI, nhà cung cấp đám mây và hoạt động chuyển dữ liệu.
- Lập hồ sơ chia sẻ, điều kiện hợp đồng, quy trình đáp ứng quyền, xử lý sự cố và xóa dữ liệu tại các bên liên quan.

**Câu hỏi xuyên suốt:** “Thông tin này được phép đi tới đâu và phục vụ quyết định nào?” Nếu tổ chức không trả lời bằng **mục đích rõ ràng, luồng dữ liệu thực tế và bằng chứng kiểm soát**, việc sử dụng hoặc chia sẻ chưa được quản trị đầy đủ.

> **Phạm vi áp dụng:** Các thuật ngữ “chủ thể dữ liệu”, “bên kiểm soát”, “bên xử lý”, “bên nhận” và yêu cầu về căn cứ xử lý được định nghĩa khác nhau theo từng khuôn khổ pháp luật. Ví dụ GDPR dùng *controller* và *processor*; pháp luật Việt Nam có các vai trò và nghĩa vụ tương ứng theo quy định hiện hành. Bài này cung cấp khung kỹ thuật và quản trị chung; không tự đặt ra một cơ sở pháp lý hay mốc thời hạn bắt buộc dùng cho mọi quốc gia.

## 2. Hiểu đúng “sử dụng” và “chia sẻ”

### 2.1. Sử dụng dữ liệu là gì?

**Sử dụng dữ liệu** là bất kỳ thao tác hoặc chuỗi thao tác nhằm khai thác thông tin cho một mục đích: truy vấn hồ sơ, hiển thị kết quả, cá nhân hóa, đối soát, gửi thông báo, phân tích, dự báo, lập báo cáo, xác minh, tự động ra quyết định hoặc sử dụng làm đầu vào mô hình.

Sử dụng có thể diễn ra **ngay trong cùng một tổ chức**, nhưng vẫn cần giới hạn mục đích. Việc dữ liệu chưa ra bên ngoài không có nghĩa mọi phòng ban đều được tự do sử dụng.

Ví dụ, một nền tảng học trực tuyến có thể dùng tiến độ học để:

1. Hiển thị phần trăm khóa học đã hoàn thành.
2. Cho người học tiếp tục bài đang xem.
3. Tính thống kê số người hoàn thành khóa học.
4. Đề xuất bài tiếp theo theo lịch sử học.
5. Đánh giá khả năng bỏ học hoặc tình trạng sức khỏe tinh thần.

Năm hoạt động này khác nhau về **mục đích, mức dữ liệu cần thiết, kỳ vọng của người học và rủi ro**. Việc mục (1) được phép không tự động chứng minh mục (5) được phép.

### 2.2. Chia sẻ dữ liệu là gì?

**Chia sẻ** theo nghĩa thực hành là việc làm cho dữ liệu cá nhân có thể được một bên nhận khác truy cập hoặc tiếp nhận. Điều này bao gồm truyền API, đồng bộ hệ thống, gửi file, cung cấp tài khoản truy cập, gửi sự kiện qua SDK, chuyển dữ liệu cho nhà cung cấp, công khai trên website và nhiều cách khác.

Cần phân biệt các hình thức sau:

| Hình thức | Minh họa | Điểm cần kiểm soát |
| --- | --- | --- |
| Truy cập nội bộ | Nhân viên hỗ trợ xem hồ sơ học viên | Mục đích nghiệp vụ, quyền tối thiểu, nhật ký |
| Chia sẻ giữa các bộ phận trong cùng tổ chức | Nhóm hỗ trợ cung cấp số liệu cho nhóm sản phẩm | Mục đích mới, trường dữ liệu cần thiết, phân quyền |
| Xử lý thay mặt | Thuê nhà cung cấp gửi email xác nhận | Vai trò processor, chỉ dẫn, hợp đồng, nhà xử lý phụ |
| Chia sẻ với controller độc lập | Truyền dữ liệu cho đối tác tự quyết định mục đích | Căn cứ chia sẻ, minh bạch, trách nhiệm riêng mỗi bên |
| Công bố ra công chúng | Đăng danh sách người học nhận thưởng | Phạm vi người xem, lựa chọn của cá nhân, khả năng tìm kiếm/lưu lại |
| Chuyển hoặc truy cập xuyên biên giới | Dịch vụ hỗ trợ từ nước khác truy cập hồ sơ | Bản đồ luồng, điều kiện pháp lý và bảo vệ áp dụng |

Một bộ phận được quyền **xem** dữ liệu không đương nhiên được **xuất**, **sao chép**, **bán**, **đào tạo mô hình** hoặc **chia sẻ tiếp** dữ liệu đó.

### 2.3. “Chuyển dữ liệu” và “chia sẻ” không hoàn toàn trùng nhau

Dữ liệu được sao lưu từ máy chủ A sang B trong cùng một hệ thống có thể là một luồng chuyển về mặt kỹ thuật mà không phát sinh bên nhận độc lập. Ngược lại, cấp quyền đăng nhập cho nhà thầu ngoài có thể tạo việc tiết lộ dữ liệu dù không xuất tệp nào.

Vì thế, khi lập bản đồ chia sẻ hãy xem cả:

- **Dữ liệu di chuyển tới đâu** (truyền, đồng bộ, sao lưu, API, queue).
- **Ai có thể truy cập hoặc suy luận từ dữ liệu** (nhân viên, dịch vụ, nhà thầu, nhà xử lý phụ).
- **Ai quyết định mục đích** và có quyền sử dụng tiếp.

## 3. Năm nguyên tắc trước khi sử dụng hoặc chia sẻ

| Nguyên tắc | Câu hỏi bắt buộc | Bằng chứng nên có |
| --- | --- | --- |
| **Giới hạn mục đích** | Hoạt động có phục vụ mục đích đã xác định và được phép không? | Danh mục mục đích, quyết định đánh giá khi thay đổi |
| **Cơ sở và điều kiện xử lý** | Căn cứ nào cho phép xử lý, có điều kiện bổ sung nào không? | Hồ sơ đánh giá căn cứ/điều kiện, lựa chọn của cá nhân khi áp dụng |
| **Tối thiểu hóa** | Có thể dùng ít trường, ít người truy cập hoặc thời gian ngắn hơn? | Phân tích mức cần thiết, cấu hình lọc trường và quyền |
| **Minh bạch và quyền** | Chủ thể dữ liệu đã được thông tin phù hợp và có thể thực hiện quyền? | Thông báo, giao diện lựa chọn, quy trình đáp ứng yêu cầu |
| **Bảo vệ và giải trình** | Ai kiểm soát, giám sát và chịu trách nhiệm nếu dùng sai? | Luồng dữ liệu, hợp đồng, log, đánh giá rủi ro, hồ sơ phê duyệt |

Năm nguyên tắc cần đồng thời hiện diện. **Mã hóa tốt không bù được việc thiếu mục đích hợp lệ**; có cơ sở xử lý không có nghĩa được thu nhiều dữ liệu hơn cần; và hợp đồng nhà cung cấp không thay thế thông báo cho cá nhân.

### 3.1. Phân biệt quyền truy cập và quyền sử dụng

Một nhân viên kỹ thuật có quyền truy vấn cơ sở dữ liệu để sửa sự cố không có nghĩa được dùng dữ liệu người học để thử một thuật toán riêng. Quyền truy cập kỹ thuật là **khả năng**, còn quyền sử dụng cho mục đích nào là **giới hạn phải được quản trị**.

Mỗi hoạt động nên gắn bốn thuộc tính:

~~~text
Chủ thể thực hiện: ai hoặc hệ thống nào?
Mục đích: kết quả nghiệp vụ cụ thể cần đạt?
Phạm vi dữ liệu: trường, bản ghi, khoảng thời gian nào?
Điều kiện: căn cứ, lựa chọn, quyền hạn, thời hạn và chứng cứ nào?
~~~

Các thuộc tính này có thể chuyển thành chính sách kỹ thuật, quy trình phê duyệt hoặc điều khoản hợp đồng.

## 4. Giới hạn mục đích và sử dụng dữ liệu cho mục đích mới

### 4.1. Mục đích ban đầu là điểm đối chiếu

Giả sử người học cung cấp email để tạo tài khoản và khôi phục mật khẩu. Sau đó, nhóm sản phẩm muốn dùng email đó để gửi bản tin quảng cáo. Tổ chức cần đánh giá riêng hoạt động quảng cáo về mục đích, cơ sở pháp lý, điều kiện thông báo hoặc lựa chọn, kỳ vọng hợp lý của người học và biện pháp thực thi.

Sự kiện **“dữ liệu đã có sẵn” không phải căn cứ sử dụng mới**.

Tương tự, dữ liệu tiến độ để phục hồi bài học không tự động được phép dùng để chấm điểm rủi ro việc làm hoặc chia sẻ với đơn vị tuyển dụng.

### 4.2. Câu hỏi khi tái sử dụng dữ liệu

Trước khi bật một tính năng mới, hãy trả lời:

1. Mục đích mới có được mô tả cụ thể hay vẫn là “cải thiện dịch vụ”?
2. Người dùng được thông báo điều gì ở thời điểm thu thập?
3. Mục đích mới có liên hệ hợp lý đến mục đích ban đầu không, hay mở rộng đáng kể?
4. Dữ liệu mới cần thiết có nằm trong trường dữ liệu đã thu không? Có phương án tổng hợp hoặc bỏ định danh không?
5. Hoạt động mới dựa trên **căn cứ và điều kiện xử lý** nào theo pháp luật áp dụng?
6. Có dữ liệu nhạy cảm, trẻ em, phân tích hành vi chi tiết hoặc quyết định tự động đáng kể không?
7. Có bên nhận hoặc quốc gia xử lý mới không?
8. Cá nhân có quyền được thông tin, phản đối, rút lại đồng ý, hạn chế hoặc xóa dữ liệu liên quan không?
9. Cần đánh giá tác động hoặc cập nhật tài liệu, hợp đồng, cấu hình nào?
10. Nếu mục đích không còn, hệ thống có ngừng xử lý và xử lý dữ liệu còn lại phù hợp không?

**Không thể kết luận mọi xử lý tiếp theo đều bị cấm hoặc đều được phép.** Một số khuôn khổ pháp luật có nguyên tắc về tính tương thích của mục đích hoặc các căn cứ xử lý riêng. Kết luận phải dựa trên luật áp dụng và tình huống cụ thể.

### 4.3. Bảng đối chiếu mục đích

| Dữ liệu đã có | Mục đích ban đầu | Đề xuất sử dụng mới | Hướng đánh giá |
| --- | --- | --- | --- |
| Email | Đăng nhập, khôi phục tài khoản | Gửi tiếp thị | Xem căn cứ/lựa chọn cho tiếp thị, thông báo và chức năng từ chối |
| Tiến độ học | Lưu trạng thái khóa học | Gợi ý bài tiếp theo | Đánh giá cá nhân hóa, giảm dữ liệu, quyền lựa chọn và thời hạn |
| Lịch sử truy cập | Phát hiện lỗi và sự cố | Theo dõi năng suất cá nhân | Đánh giá rủi ro theo dõi và mục đích mới; tránh mở rộng mặc định |
| Phiếu hỗ trợ chứa sức khỏe | Hỗ trợ khả năng tiếp cận | Huấn luyện mô hình chung | Rủi ro cao; phải đánh giá sự cần thiết, dữ liệu nhạy cảm và bên nhận |
| Dữ liệu giao dịch | Hoàn thành giao dịch | Phân tích doanh thu tổng hợp | Xem phương án tổng hợp, giảm định danh và lưu giữ |

**Tình huống cần dừng để làm rõ:** một nhóm đề nghị “cho chúng tôi toàn bộ dữ liệu thô để tìm thêm insight” mà chưa xác định loại insight, cơ sở sử dụng và thời hạn. Cần yêu cầu mô tả bài toán trước, sau đó thiết kế tập dữ liệu nhỏ nhất phù hợp.

## 5. Căn cứ xử lý, sự đồng ý và thông báo minh bạch

### 5.1. Mỗi mục đích cần cơ sở phù hợp

Tùy chế độ pháp lý, các căn cứ xử lý có thể liên quan đến sự đồng ý hợp lệ, việc thực hiện hợp đồng, nghĩa vụ pháp lý, lợi ích hợp pháp hoặc các căn cứ khác. **Không dùng danh sách này như một bộ căn cứ áp dụng đồng nhất tại mọi quốc gia.** Với dữ liệu nhạy cảm, hoạt động theo dõi sâu hoặc dữ liệu trẻ em, có thể tồn tại điều kiện bổ sung.

Khi quyết định sử dụng hoặc chia sẻ dữ liệu, hồ sơ nên kết nối **mục đích → nhóm dữ liệu → bên nhận → căn cứ/điều kiện → thông báo → quyền → thời hạn**.

Ví dụ, gửi email xác nhận hoàn thành khóa học và gửi email ưu đãi khóa học khác cần được đánh giá tách biệt, dù đều dùng một địa chỉ email và một nhà cung cấp gửi thư.

### 5.2. Đồng ý, rút lại và khả năng thực thi

Khi một hoạt động dựa trên sự đồng ý theo luật áp dụng, giao diện và hệ thống phải đáp ứng điều kiện của sự đồng ý. Tùy bối cảnh, điều này thường đòi hỏi sự lựa chọn được thông tin rõ, tự nguyện, cụ thể theo mục đích, có thể chứng minh và có cơ chế rút lại phù hợp.

Các chi tiết vận hành quan trọng:

- Ghi nhận **mục đích được chọn, phiên bản thông báo, thời điểm và cách thu nhận** khi cần chứng minh.
- Lựa chọn từ chối hoặc rút lại phải điều khiển **luồng xử lý thực sự**, không chỉ thay đổi một nút trên màn hình.
- Nếu một mục đích cần chia sẻ với nhiều hệ thống, trạng thái lựa chọn phải được **đồng bộ tới các bên liên quan** trong phạm vi nghĩa vụ.
- Rút lại sự đồng ý không mặc nhiên xóa mọi nghĩa vụ lưu giữ hợp pháp khác; cần phân biệt dữ liệu nào bị ngừng xử lý và dữ liệu nào còn giữ theo căn cứ riêng.

### 5.3. Minh bạch phải khớp với thiết kế

Thông báo “chúng tôi sử dụng dữ liệu để cải thiện trải nghiệm” chưa cho người học biết việc dữ liệu có được chuyển cho công cụ phân tích, dùng để lập hồ sơ hay huấn luyện mô hình hay không.

Một thông báo theo ngữ cảnh có thể viết:

> “Khi bạn bật gợi ý học tập, hệ thống sử dụng các bài đã hoàn thành và chủ đề bạn quan tâm để gợi ý bài kế tiếp. Bạn có thể tắt tính năng trong cài đặt. Việc gửi dữ liệu cho nhà cung cấp hỗ trợ tính năng, nếu có, được mô tả trong thông báo quyền riêng tư.”

Tuyên bố này chỉ nên xuất hiện khi hệ thống thực sự có **cơ chế tắt**, xử lý có thể ngừng theo lựa chọn và tài liệu phản ánh đúng các bên nhận thực tế.

## 6. Giảm dữ liệu được sử dụng và chia sẻ

### 6.1. Tối thiểu hóa không kết thúc ở bước thu thập

Ngay cả khi tổ chức lưu một trường dữ liệu hợp lệ, không có nghĩa mọi tính năng đều cần trường đó.

Một dịch vụ gửi lời nhắc học có thể chỉ cần:

| Trường | Cần gửi cho dịch vụ nhắc lịch? | Quyết định minh họa |
| --- | --- | --- |
| Địa chỉ email hoặc mã nhận thông báo | Có, tùy kênh gửi | Chỉ truyền kênh liên lạc cần thiết |
| Mã mẫu thông báo | Có | Truyền mã mẫu; nội dung động ở mức cần thiết |
| Lịch học dự kiến | Có thể cần ngày/giờ gửi | Chỉ truyền thông tin lịch liên quan |
| Toàn bộ lịch sử điểm số | Không | Không truyền |
| Phiếu hỗ trợ sức khỏe | Không | Không truyền |
| Mật khẩu, token phiên | Không | Tuyệt đối tránh đưa vào payload thông báo |
| Hành vi nhấp chuột mọi trang | Không cần cho lời nhắc đơn giản | Không thu thập/chia sẻ cho mục đích này |

Tối thiểu hóa gồm **giảm số người**, **giảm số trường**, **giảm độ chi tiết**, **giảm số bản sao**, **giảm thời gian**, và **giảm số bên nhận**.

### 6.2. Các kỹ thuật giảm phạm vi

- **Projection/field allowlist:** chỉ lấy và truyền các trường đã được phê duyệt.
- **Aggregation:** tính số liệu nhóm thay cho chuyển toàn bộ bản ghi cá nhân khi đáp ứng mục đích.
- **Pseudonymization:** thay định danh trực tiếp bằng mã liên kết được bảo vệ; dữ liệu thường vẫn là dữ liệu cá nhân.
- **Redaction/masking:** che dữ liệu trước khi hiển thị hoặc xuất; cần bảo vệ bản gốc.
- **Granularity reduction:** dùng vùng địa lý ở mức tỉnh/thành thay vì tọa độ GPS chính xác nếu đủ.
- **Time-window restriction:** chỉ đọc dữ liệu trong một khoảng cần thiết, không truy vấn toàn bộ lịch sử.
- **On-device/local processing:** xử lý tại thiết bị khi thực tế có thể giảm việc truyền dữ liệu lên máy chủ.
- **Retention limit:** đặt hạn sử dụng của dữ liệu trung gian, bản xuất và hàng đợi.

**Cảnh báo thực hành:** Bỏ tên khỏi một file không tự động biến file thành vô danh; mã người dùng, IP, lịch sử học hoặc dữ liệu kết hợp có thể vẫn liên kết được với cá nhân. Cần đánh giá nguy cơ tái nhận dạng.

## 7. Thiết kế quyền sử dụng trong nội bộ tổ chức

### 7.1. Mô hình “cần biết để hoàn thành nhiệm vụ”

Một người thuộc bộ phận hỗ trợ có thể cần xem tên và email người học để xử lý yêu cầu; nhưng không mặc nhiên cần quyền xem báo cáo hành vi chi tiết, hồ sơ sức khỏe, xuất toàn bộ người học hoặc truy cập thông tin thanh toán đầy đủ.

Thiết kế phân quyền nên dựa trên:

1. **Vai trò và nhiệm vụ:** bộ phận nào xử lý tác vụ gì.
2. **Phạm vi đối tượng:** nhân viên hỗ trợ chỉ xem hồ sơ được giao, không phải mọi học viên.
3. **Độ nhạy dữ liệu:** trường sức khỏe, sinh trắc hoặc định danh có thể yêu cầu kiểm soát bổ sung.
4. **Hành động:** xem, sửa, xuất, chia sẻ, xóa và phê duyệt có thể là quyền riêng.
5. **Thời hạn:** quyền tạm cần hết hạn; tài khoản nghỉ việc phải thu hồi.
6. **Lý do truy cập và dấu vết:** truy cập đặc quyền hoặc ngoài luồng cần được giám sát.

### 7.2. Kiểm soát tại nhiều tầng

~~~mermaid
flowchart LR
    A[Người dùng hoặc dịch vụ nội bộ] --> B[Xác thực]
    B --> C[Kiểm tra quyền theo mục đích và phạm vi]
    C --> D[API chỉ trả trường được phép]
    D --> E[(Kho dữ liệu)]
    C --> F[Nhật ký truy cập an toàn]
    D --> G{Có yêu cầu xuất hoặc chia sẻ?}
    G -->|Có| H[Kiểm tra thêm phạm vi, phê duyệt và kênh nhận]
    G -->|Không| I[Hiển thị trong ứng dụng]
~~~

Chặn ở giao diện là chưa đủ. API, tài khoản dịch vụ, công cụ báo cáo, truy vấn SQL, công cụ quản trị, kho log, bảng điều khiển nội bộ và tính năng xuất tệp phải tuân theo cùng mục đích và phạm vi quyền.

### 7.3. Ví dụ chính sách xử lý mang tính minh họa

~~~text
Cho phép truy xuất hồ sơ người học khi:
  actor đã được xác thực;
  actor có vai trò thực hiện nhiệm vụ hiện tại;
  hồ sơ nằm trong phạm vi công việc được giao;
  mục đích yêu cầu thuộc danh sách đã được phê duyệt;
  chỉ những trường cần thiết được trả về;
  hành động được ghi nhận phù hợp.

Nếu là EXPORT hoặc BULK_READ:
  áp dụng phê duyệt bổ sung, giới hạn số lượng,
  kênh lưu trữ/chuyển an toàn và thời hạn xóa bản xuất.
~~~

Đây là quy tắc thiết kế, không phải mã có thể triển khai nguyên xi. Quy trình xử lý sự cố có thể cần cơ chế truy cập khẩn cấp được kiểm soát riêng, có lý do, thời hạn và hậu kiểm.

## 8. Phân tích dữ liệu, cá nhân hóa và sử dụng thứ cấp

### 8.1. Thống kê tổng hợp và phân tích hành vi cá nhân

Nhu cầu “biết bao nhiêu người hoàn thành khóa học” thường có thể đáp ứng bằng tổng hợp dữ liệu. Nhu cầu “dự đoán người học X có thể bỏ học” lại đòi hỏi xử lý ở cấp cá nhân, có thể tác động đến cơ hội và trải nghiệm của người học.

| Mục tiêu | Dữ liệu cần xem xét | Rủi ro đặc trưng |
| --- | --- | --- |
| Báo cáo số lượt hoàn thành khóa học | Sự kiện tổng hợp hoặc dữ liệu được giảm định danh | Nhóm quá nhỏ có thể suy ngược cá nhân |
| Gợi ý bài tiếp theo cho người học đã bật tính năng | Mã tài khoản, bài đã hoàn thành, sở thích có liên quan | Lập hồ sơ ngoài kỳ vọng, dùng quá nhiều dữ liệu |
| Cảnh báo người có nguy cơ bỏ học | Hành vi học và kết quả mô hình | Gắn nhãn sai, thiên lệch, quyết định bất lợi |
| Khảo sát chất lượng học tập | Câu trả lời khảo sát, có thể tự nguyện | Thu thập thông tin nhạy cảm không cần |
| Phân tích nhật ký bảo mật | IP, thời điểm, sự kiện bất thường | Kéo dài lưu giữ hoặc tái dùng log cho giám sát nhân sự |

Khi phân tích, hãy xác định **đầu ra là gì**, ai thấy đầu ra, đầu ra có gắn người hay không và có được dùng để ra quyết định quan trọng không. Rủi ro không chỉ nằm trong dữ liệu đầu vào mà còn ở **nhãn suy luận được tạo ra**.

### 8.2. Dữ liệu suy luận có thể rất nhạy cảm

Một hệ thống có thể không thu thập tình trạng sức khỏe, nhưng từ lịch sử truy cập khóa học về sức khỏe tâm thần lại suy ra rằng người dùng “có nguy cơ mắc bệnh”. Dù dự đoán sai, nhãn suy luận có thể gây kỳ thị hoặc phân biệt đối xử nếu được chia sẻ.

Trước khi tạo hoặc dùng nhãn suy luận, phải xem:

- Có thực sự cần nhãn này để đạt mục đích không?
- Nhãn có đề cập đặc điểm nhạy cảm hoặc điều kiện pháp lý bổ sung?
- Mô hình sai có thể gây tổn hại gì cho cá nhân?
- Cá nhân có được thông báo và có quyền phù hợp đối với việc xử lý không?
- Có sử dụng nhãn cho phân loại, đề xuất hoặc quyết định tự động tác động đáng kể không?
- Ai được xem và dữ liệu đầu vào/đầu ra được lưu trong bao lâu?

### 8.3. Không tự động tái dùng dữ liệu để huấn luyện AI

Dữ liệu cá nhân trong ticket hỗ trợ, chat, log và hồ sơ người học **không mặc nhiên được phép** chuyển cho dịch vụ AI hoặc dùng để huấn luyện mô hình. Đặc biệt, một prompt có thể chứa văn bản sức khỏe, email, số điện thoại hoặc thông tin liên hệ của người thứ ba.

Một quy trình đánh giá AI phải xem:

1. Mục đích: tóm tắt một phiếu hỗ trợ, tìm kiếm, phân loại hay huấn luyện chung?
2. Dữ liệu: trường nào thật sự cần trong prompt; có thể dùng bản đã ẩn thông tin nhận dạng?
3. Nhà cung cấp: vai trò xử lý, chính sách sử dụng lại đầu vào/đầu ra, nhà xử lý phụ, vị trí và thời hạn lưu?
4. Kiểm soát: quyền truy cập, log, chặn dữ liệu nhạy cảm, kiểm tra dữ liệu trả về?
5. Trách nhiệm: ai phê duyệt và kiểm tra kết quả nếu đầu ra tác động đến cá nhân?

**Ví dụ:** Nếu muốn tóm tắt phản hồi về giao diện học, nhóm sản phẩm có thể loại tên, email và thông tin sức khỏe khỏi dữ liệu đầu vào trước khi gửi đến dịch vụ AI, khi điều này vẫn đáp ứng được mục đích và các điều kiện xử lý.

## 9. Các kênh chia sẻ thường bị bỏ sót

Khi lập danh sách bên nhận, đừng chỉ ghi “nhà cung cấp chính”. Dữ liệu có thể bị truyền qua các kênh kỹ thuật và quy trình phụ:

| Kênh | Ví dụ dữ liệu có thể đi ra | Kiểm soát cần kiểm tra |
| --- | --- | --- |
| REST/GraphQL API | Hồ sơ, mã tài khoản, kết quả học | Phân quyền, giới hạn trường, xác thực, log |
| SDK phân tích trên web/mobile | IP, thiết bị, định danh, trang xem, sự kiện | Cấu hình event, payload thật, consent/choice nếu áp dụng |
| Webhook | Nội dung bài học, email, trạng thái thanh toán | Xác minh đích, chữ ký, loại bỏ trường thừa |
| Công cụ hỗ trợ khách hàng | Nội dung ticket và tệp đính kèm | Bên nhận, quyền nhân viên, dữ liệu nhạy cảm |
| Email và file export | Danh sách học viên, báo cáo cá nhân | Người nhận, mật khẩu/kênh an toàn, thời hạn xóa |
| Hệ thống log/APM | URL, query, token, IP, request body | Che dữ liệu, cấu hình collector, thời hạn lưu |
| Công cụ AI | Prompt, file, đầu ra, embedding, log | Mục đích, điều kiện nhà cung cấp, chia sẻ và lưu giữ |
| Sao lưu và DR | Bản sao dữ liệu gần đầy đủ | Khu vực lưu, mã hóa, quản trị truy cập, xóa theo vòng đời |
| Công cụ đo hành vi | Heatmap, replay, click, text nhập | Giảm dữ liệu, loại input nhạy cảm, thời hạn |

Một SDK có thể gửi dữ liệu **từ trình duyệt người dùng trực tiếp đến bên thứ ba**, không đi qua API máy chủ của tổ chức. Vì vậy, kiểm tra code backend đơn thuần chưa đủ; cần quan sát **luồng mạng thực tế và cấu hình của SDK**.

## 10. Chia sẻ với bên ngoài: xác định vai trò và căn cứ

### 10.1. Câu hỏi đầu tiên là “bên nhận làm gì với dữ liệu?”

- **Processor:** xử lý thay mặt bên kiểm soát theo phạm vi chỉ dẫn.
- **Subprocessor:** do processor thuê tiếp để thực hiện một phần xử lý.
- **Controller độc lập:** tự quyết mục đích và phương tiện thiết yếu của hoạt động riêng.
- **Các bên cùng kiểm soát:** cùng quyết định mục đích/phương tiện thiết yếu trong bối cảnh luật tương ứng.
- **Bên được công bố dữ liệu:** cá nhân, tổ chức hoặc công chúng nhận thông tin nhưng không nhất thiết mang vai trò processor.

Vai trò phải đánh giá **theo từng hoạt động**, vì cùng một nhà cung cấp có thể vừa xử lý dữ liệu khách hàng theo chỉ dẫn, vừa tự quản lý thông tin liên hệ phục vụ hóa đơn của chính họ. Việc đặt tên trong hợp đồng không thay thế đánh giá quyền quyết định mục đích thực tế.

### 10.2. Bảng quyết định minh họa

| Luồng dữ liệu | Ai xác định mục đích? | Vai trò thường gặp | Câu hỏi còn phải kiểm tra |
| --- | --- | --- | --- |
| Nền tảng học → dịch vụ email để gửi xác nhận tài khoản | Nền tảng học | Dịch vụ email có thể là processor | Có dùng lại danh sách email cho tiếp thị riêng không? |
| Nền tảng học → dịch vụ lưu trữ và sao lưu | Nền tảng học | Nhà lưu trữ có thể là processor | Có subprocessor, vùng xử lý và lịch xóa nào? |
| Nền tảng học → đối tác chương trình học tự quyết đánh giá đầu vào | Có thể là đối tác cho mục đích riêng | Có thể là controller độc lập hoặc một cấu trúc khác | Cơ sở chia sẻ và thông báo đã đầy đủ chưa? |
| Nền tảng học → SDK phân tích được phép chỉ tạo báo cáo cho nền tảng | Nền tảng học đối với mục đích xác định | SDK có thể là processor | Có dữ liệu dùng cho mục đích riêng hoặc công cụ phụ không? |
| SDK tự dùng sự kiện để phát triển sản phẩm quảng cáo | Nhà cung cấp quyết định mục đích riêng | Cần đánh giá vai trò controller cho hoạt động mới | Hoạt động có hợp pháp, minh bạch và được phép không? |

**Không có một kết luận vai trò áp dụng chỉ dựa trên tên dịch vụ.** Hợp đồng, cấu hình và luồng dữ liệu phải nhất quán.

## 11. Điều kiện trước khi chia sẻ với nhà cung cấp

Một hoạt động chia sẻ có thể được xem xét qua **cổng quyết định** gồm các thành phần sau:

1. **Nhu cầu thực:** có cần chuyển dữ liệu cá nhân không, hay có thể gửi kết quả tổng hợp hoặc thực hiện tính toán nội bộ?
2. **Mục đích và cơ sở:** phạm vi đã được xác định, được thông báo và có căn cứ/điều kiện xử lý phù hợp chưa?
3. **Phân loại dữ liệu:** có trẻ em, thông tin sức khỏe, sinh trắc, tài chính hoặc dữ liệu suy luận nhạy cảm không?
4. **Vai trò bên nhận:** processor, controller độc lập, cùng kiểm soát hay nhà xử lý phụ?
5. **Phạm vi kỹ thuật:** dữ liệu nào, truyền theo kênh nào, ai có thể truy cập?
6. **Vị trí xử lý:** dữ liệu được lưu/truy cập từ những nước nào; có chuyển xuyên biên giới không?
7. **Hợp đồng:** nghĩa vụ, mục đích cho phép, cấm dùng lại, bảo mật, subprocessor, sự cố, hỗ trợ quyền và xóa?
8. **Bảo mật và quản trị:** mã hóa, phân quyền, bảo vệ API, nhật ký, quản lý khóa, thử nghiệm khôi phục?
9. **Lưu giữ và kết thúc:** bên nhận giữ bao lâu, xóa/hoàn trả thế nào, các bản sao ra sao?
10. **Giám sát:** ai chịu trách nhiệm kiểm tra thay đổi trong dịch vụ và hành vi xử lý?

Nếu còn thiếu **mục đích, cơ sở và bên nhận rõ ràng**, nên chưa kích hoạt luồng chia sẻ. Những điểm thiếu về kiểm soát phải được giải quyết theo mức độ rủi ro và nghĩa vụ áp dụng trước khi phát hành.

### 11.1. Hợp đồng và chỉ dẫn xử lý

Trong quan hệ controller–processor, một thỏa thuận xử lý dữ liệu (**Data Processing Agreement – DPA**) có thể cần quy định các yếu tố: đối tượng, thời hạn, bản chất và mục đích, loại dữ liệu, nhóm chủ thể, quyền và nghĩa vụ, chỉ dẫn được ghi nhận, bảo mật, hỗ trợ quyền, báo sự cố, kiểm tra, dùng subprocessor và trả/xóa dữ liệu. Ví dụ, GDPR Điều 28 đặt ra những yêu cầu cụ thể cho quan hệ này.

Đối với controller độc lập, cơ chế pháp lý và phân định trách nhiệm có thể khác DPA processor. Không nên dùng một mẫu hợp đồng chung để “biến” bên độc lập thành processor chỉ qua câu chữ.

Một hợp đồng tốt liên kết được với **cấu hình hệ thống, bên nhận thực tế, danh sách subprocessor và khả năng xóa khi hết hạn**. Các tuyên bố chung “dữ liệu được bảo mật tuyệt đối” không đủ thay thế điều khoản cụ thể và kiểm thử.

## 12. Privacy by Design cho API, SDK và kết nối hệ thống

### 12.1. Thiết kế theo allowlist thay vì xuất toàn bộ hồ sơ

Một API phục vụ gửi thông báo chỉ nên gửi các trường cần thiết; tránh dùng mô hình “trả toàn bộ user object” rồi chờ bên nhận bỏ qua các trường không cần.

**Mẫu JSON dữ liệu minh họa:**

~~~json
{
  "recipient": "learner@example.invalid",
  "template_id": "course-completion",
  "course_title": "Bảo vệ dữ liệu cá nhân"
}
~~~

Ví dụ trên đủ minh họa nhu cầu gửi thông báo mà không cần gửi ngày sinh, vị trí, lịch sử điểm, bệnh án hoặc toàn bộ hồ sơ.

Để thiết kế luồng sử dụng/chia sẻ an toàn hơn:

- Chọn **field allowlist** cho từng mục đích và từng bên nhận.
- Không đưa token, mật khẩu, bí mật API, nội dung sức khỏe hoặc dữ liệu thanh toán đầy đủ vào log hay callback.
- Dùng định danh ngắn hạn/phân tách theo dịch vụ khi phù hợp, hạn chế liên kết chéo mục đích.
- Áp dụng xác thực, phân quyền và giới hạn truy vấn ở cả API và tầng dữ liệu.
- Đặt giới hạn số bản ghi và kiểm soát export/bulk download.
- Kiểm tra dữ liệu gửi từ browser/mobile qua SDK bằng công cụ quan sát luồng phù hợp.
- Bảo vệ webhook khỏi gửi nhầm đích, kiểm tra nguồn và tính toàn vẹn thông điệp.

### 12.2. Chính sách kiểm soát chia sẻ theo mục đích

~~~text
function mayShare(request):
    assert request.actor_is_authenticated
    assert request.purpose in approved_purposes
    assert request.recipient in approved_recipients_for(request.purpose)
    assert request.fields subset_of allowed_fields(request.purpose, request.recipient)
    assert request.legal_conditions_satisfied
    assert request.data_subject_choices_honored
    assert request.transfer_conditions_satisfied
    assert request.retention_policy_defined
    log_minimal_decision_metadata(request)
    return ALLOW
~~~

Đây là **pseudocode minh họa quyết định chính sách**, không phải một kiểm tra đầy đủ có thể cài đặt ngay. Những điều kiện pháp lý thường phải được quản trị bằng hồ sơ và hệ thống chính sách, không thể đơn giản hóa thành một cờ boolean do lập trình viên tự đặt. Từ chối chia sẻ cần có đường xử lý phù hợp; log quyết định tránh lưu lại dữ liệu cá nhân ngoài nhu cầu.

### 12.3. Sơ đồ thực thi từ mục đích tới bên nhận

~~~mermaid
flowchart TD
    A[Đề xuất dùng hoặc chia sẻ dữ liệu] --> B[Xác định mục đích và căn cứ]
    B --> C[Giảm dữ liệu và đối chiếu lựa chọn của cá nhân]
    C --> D[Phân loại bên nhận, vị trí và rủi ro]
    D --> E{Đủ điều kiện pháp lý và quản trị?}
    E -->|Chưa| F[Điều chỉnh hoặc dừng luồng]
    F --> B
    E -->|Có| G[Phê duyệt trường dữ liệu, API và hợp đồng]
    G --> H[Kiểm thử payload, quyền và kiểm soát]
    H --> I[Triển khai, ghi log và giám sát]
    I --> J[Đánh giá lại khi mục đích hoặc bên nhận thay đổi]
~~~

## 13. Chuyển dữ liệu xuyên biên giới và truy cập từ xa

Một công ty có thể lưu CSDL tại Việt Nam nhưng đội hỗ trợ của nhà cung cấp ở nước khác có quyền truy cập. Công cụ giám sát hoặc sao lưu còn có thể gửi bản sao tới khu vực khác. Vì vậy, sơ đồ chia sẻ phải ghi **nơi dữ liệu được lưu, truyền, truy cập, sao lưu và xử lý**, không chỉ nơi đặt máy chủ chính.

Những câu hỏi cốt lõi:

- Quốc gia nào là nơi hệ thống chính, kho dự phòng, dịch vụ phân tích và nhà xử lý phụ hoạt động?
- Dữ liệu có bị chuyển tự động khi xảy ra lỗi, chuyển vùng hoặc hỗ trợ kỹ thuật không?
- Nhân viên nước ngoài có thể truy cập dữ liệu từ xa không?
- Có yêu cầu pháp lý về chuyển dữ liệu quốc tế, thủ tục, cơ chế bảo vệ, đánh giá hoặc tài liệu phải thực hiện không?
- Đã xác định người chịu trách nhiệm duy trì thông tin về các luồng chuyển chưa?

**Không mặc định rằng mọi chuyển dữ liệu ra nước ngoài đều trái luật**, cũng không mặc định chỉ cần hợp đồng thương mại là đủ. Điều kiện và thủ tục phụ thuộc luật áp dụng, loại dữ liệu, vai trò và cấu trúc chuyển thực tế. Các điều khoản tiêu chuẩn hoặc cơ chế chuyển theo GDPR, nếu có liên quan, không thể tự động thay thế nghĩa vụ riêng theo pháp luật khác.

Một sơ đồ dữ liệu nên thể hiện cả **luồng chủ động** và **luồng phát sinh trong vận hành**:

~~~mermaid
flowchart LR
    U[Người học] --> APP[Ứng dụng]
    APP --> DB[(CSDL chính)]
    APP --> MAIL[Dịch vụ email]
    APP --> ANALYTICS[Dịch vụ phân tích]
    DB --> BACKUP[(Kho sao lưu)]
    DB -.-> SUPPORT[Truy cập hỗ trợ được phân quyền]
    ANALYTICS -.-> SUB[Nhà xử lý phụ nếu có]
~~~

Trên sơ đồ thực tế, gắn thêm **quốc gia/khu vực, loại dữ liệu, chủ thể quyết định, thời hạn, căn cứ và tình trạng phê duyệt** cho từng cạnh.

## 14. Dữ liệu nhạy cảm, trẻ em và công bố công khai

### 14.1. Thông tin nhạy cảm

Dữ liệu sức khỏe, sinh trắc, đời sống riêng tư hoặc các loại dữ liệu được pháp luật xác định là nhạy cảm có thể gây hậu quả nghiêm trọng nếu bị chia sẻ ngoài mục đích. Ngoài phân loại pháp lý, tổ chức phải xét rủi ro theo ngữ cảnh: một báo cáo tiến độ học kết hợp với khóa học về sức khỏe có thể làm lộ suy luận nhạy cảm.

**Ví dụ:** Một người học yêu cầu phụ đề do nhu cầu tiếp cận. Bộ phận tổ chức lớp học cần biết “hãy bật phụ đề cho người học này”, không nhất thiết cần xem chẩn đoán sức khỏe hoặc bệnh án đính kèm. Chia sẻ **kết quả hành động cần thực hiện** thay vì toàn bộ nguyên nhân riêng tư là một cách giảm dữ liệu.

### 14.2. Dữ liệu trẻ em

Khi người học là trẻ em hoặc người chưa thành niên, cần đánh giá điều kiện bảo vệ bổ sung theo pháp luật liên quan, như quy tắc về tuổi, vai trò người đại diện, thiết kế giao diện phù hợp, giới hạn theo dõi, quảng cáo và quyền liên quan.

Không nên mặc định dữ liệu của trẻ em luôn thuộc cùng danh mục “dữ liệu đặc biệt” trong mọi luật; **nhưng đối tượng dễ bị tổn thương làm rủi ro và yêu cầu bảo vệ tăng lên**.

### 14.3. Công bố ra công chúng là một quyết định chia sẻ lớn

Đăng bảng thành tích, danh sách người nhận học bổng, ảnh học viên, lời nhận xét hoặc dữ liệu liên hệ lên website khiến phạm vi người xem có thể vượt xa nội bộ tổ chức. Dữ liệu có thể được công cụ tìm kiếm lập chỉ mục, chụp màn hình hoặc lưu lại ở nơi khác.

Cần kiểm tra **mục đích công bố, cơ sở/điều kiện xử lý, phạm vi thông tin, cách thông báo, lựa chọn của cá nhân khi áp dụng và cơ chế xử lý yêu cầu**. Hạn chế kết quả tìm kiếm hoặc xóa bài đăng không bảo đảm thu hồi được mọi bản sao bên ngoài; không nên hứa khả năng kiểm soát vượt thực tế.

## 15. Quyền của chủ thể dữ liệu lan theo các luồng chia sẻ

Khi một người yêu cầu truy cập, chỉnh sửa, xóa, hạn chế xử lý, phản đối hoặc rút lại sự đồng ý, tổ chức phải hiểu yêu cầu ảnh hưởng đến **những hoạt động và bên nhận nào**, theo pháp luật áp dụng.

Ví dụ, người học tắt tính năng gợi ý cá nhân hóa:

1. Ứng dụng cập nhật lựa chọn và không hiển thị gợi ý tương ứng.
2. Dịch vụ thu thập sự kiện kiểm tra có cần dừng gửi các sự kiện dùng riêng cho mục đích đó không.
3. Các hàng đợi và tác vụ nền không tiếp tục tạo hồ sơ theo mục đích đã dừng.
4. Dữ liệu đã chuyển cho nhà cung cấp được xử lý theo căn cứ, nghĩa vụ và cơ chế hợp đồng phù hợp.
5. Chính sách lưu giữ và yêu cầu xóa được áp dụng cho tập dữ liệu liên quan theo luật.
6. Hồ sơ hệ thống ghi nhận việc thực thi mà không tạo thêm dữ liệu nhạy cảm không cần thiết.

**Tắt một nút trên giao diện không đủ nếu xử lý vẫn tiếp diễn trong backend, kho phân tích hoặc dịch vụ ngoài.**

### 15.1. Phân công khi cá nhân yêu cầu xóa

~~~mermaid
flowchart TD
    A[Chủ thể dữ liệu gửi yêu cầu] --> B[Đơn vị chịu trách nhiệm tiếp nhận và xác minh]
    B --> C[Xác định phạm vi, quyền và ngoại lệ]
    C --> D[Lập danh sách hệ thống, bản sao và bên nhận]
    D --> E[Chỉ dẫn xóa, hạn chế hoặc xử lý phù hợp]
    E --> F[Hệ thống nội bộ và bên xử lý thực thi]
    F --> G[Thu bằng chứng và xử lý trường hợp ngoại lệ]
    G --> H[Phản hồi theo thời hạn luật áp dụng]
~~~

Trong mô hình controller–processor điển hình, controller xác định căn cứ và quyết định phạm vi đáp ứng, processor hỗ trợ trong giới hạn nghĩa vụ và chỉ dẫn. Các ngoại lệ và thời hạn cụ thể phải kiểm tra theo luật áp dụng.

## 16. Chia sẻ đi cùng lịch lưu giữ và cơ chế xóa

Mỗi bản sao được tạo ra do chia sẻ thường làm tăng phạm vi rủi ro và chi phí thực hiện quyền. Do đó, quyết định chia sẻ phải có ngay **thời hạn lưu, sự kiện kết thúc, cơ chế xóa/hoàn trả và người phụ trách**.

| Nơi chứa dữ liệu | Câu hỏi lưu giữ | Cách kiểm tra |
| --- | --- | --- |
| CSDL sản phẩm | Giữ tới khi nào theo mục đích? | Lịch lưu giữ và truy vấn kiểm tra |
| Công cụ gửi email | Giữ danh sách và log gửi trong bao lâu? | Cấu hình, hợp đồng và báo cáo nhà cung cấp |
| Kho phân tích | Sự kiện gắn người tồn tại bao lâu? | TTL/retention và kiểm tra bản ghi |
| Dashboard báo cáo | Bản sao xuất có còn định danh không? | Chính sách xuất và xóa báo cáo |
| Tệp CSV được chia sẻ | Ai sở hữu và hạn xóa tệp? | Kênh chia sẻ, quyền và dấu vết |
| Backup | Bản sao hết hạn sau bao lâu? | Chính sách sao lưu và quy trình khôi phục |
| Subprocessor | Ai điều phối việc xóa hoặc trả dữ liệu? | DPA, danh sách bên nhận và xác nhận hoàn tất |

Cần phân biệt:

- **Ngừng mục đích sử dụng:** không tiếp tục xử lý cho mục đích đã kết thúc.
- **Ẩn khỏi giao diện:** bản ghi vẫn có thể tồn tại trong hệ thống.
- **Hạn chế xử lý:** dữ liệu có thể tiếp tục được lưu nhưng bị giới hạn thao tác theo điều kiện hợp lệ.
- **Xóa hoặc vô danh hóa:** xử lý theo phạm vi và chuẩn kỹ thuật/pháp lý phù hợp, có kiểm soát bản sao và nguy cơ tái nhận dạng.

Trong một số tình huống, pháp luật yêu cầu tiếp tục lưu một phần dữ liệu. Không được mặc định mọi yêu cầu xóa đều có hiệu lực tuyệt đối hoặc mọi bản sao phải xóa ngay lập tức. Điều quan trọng là có **lý do, phạm vi và thời điểm xử lý được giải thích, ghi nhận và thực thi**.

## 17. Sự cố sử dụng hoặc chia sẻ sai mục đích

Sự cố quyền riêng tư không chỉ là tin tặc tấn công. Các ví dụ:

- Nhân viên xuất toàn bộ danh sách học viên vào email cá nhân.
- SDK vô tình gửi thông tin sức khỏe trong tham số sự kiện.
- Nhân viên gửi bảng điểm tới nhầm người nhận.
- Dashboard công khai cho phép xem hồ sơ cá nhân qua đường dẫn có thể đoán.
- Nhà cung cấp tự dùng dữ liệu khách hàng để huấn luyện mô hình ngoài phạm vi đã thống nhất.
- Hệ thống tiếp tục gửi sự kiện theo dõi sau khi người dùng đã thay đổi lựa chọn mà quyền áp dụng yêu cầu phải dừng.

Một quy trình ứng phó nên gồm:

1. **Phát hiện và cô lập:** khóa quyền, thu hồi liên kết, tắt luồng SDK hoặc thay khóa nếu cần.
2. **Xác định dữ liệu và bên nhận:** trường nào, bao nhiêu người, hệ thống nào, từ khi nào, bên nhận thực tế là ai.
3. **Đánh giá tác động đối với cá nhân:** nguy cơ bị theo dõi, lừa đảo, mất riêng tư, kỳ thị hoặc quyết định bất lợi.
4. **Xác định nghĩa vụ thông báo:** cơ quan, cá nhân, đối tác nào cần được thông báo, theo điều kiện và thời hạn thực sự áp dụng.
5. **Khắc phục nguyên nhân:** sửa cấu hình, API, phân quyền, hợp đồng, giám sát hoặc quy trình.
6. **Hậu kiểm và bằng chứng:** xác minh luồng đã dừng, bản sao xử lý ra sao, các bên liên quan đã thực hiện gì.

Một luồng chia sẻ sai có thể cần giải quyết đồng thời **khía cạnh bảo mật, khía cạnh pháp lý và khía cạnh quyền của cá nhân**. Không nên tuyên bố “đã an toàn” chỉ vì liên kết công khai đã bị tắt mà chưa xác định dữ liệu có bị sao chép hay không.

## 18. Đánh giá tác động quyền riêng tư cho hoạt động chia sẻ

Đánh giá tác động quyền riêng tư (**PIA**, và **DPIA** khi thuộc chế độ có yêu cầu riêng) cần được xem xét trước khi triển khai hoạt động có rủi ro cao hoặc có thay đổi đáng kể về cách dùng/chia sẻ dữ liệu.

Dấu hiệu nên sàng lọc:

- Dữ liệu nhạy cảm hoặc trẻ em, người dễ bị tổn thương.
- Theo dõi hành vi quy mô lớn hoặc liên tục.
- Suy luận đặc điểm sức khỏe, niềm tin hoặc thông tin cá nhân nhạy cảm.
- Chấm điểm, hồ sơ hóa hoặc quyết định tự động ảnh hưởng đáng kể.
- Kết hợp nhiều nguồn làm tăng khả năng nhận dạng.
- Chuyển dữ liệu cho nhà cung cấp mới, dùng dịch vụ AI hoặc thay đổi quốc gia xử lý.
- Công bố dữ liệu có khả năng gây ảnh hưởng rộng hoặc khó thu hồi.

Một đánh giá có thể sử dụng bảng rủi ro:

| Hoạt động | Hậu quả đối với cá nhân | Biện pháp giảm thiểu |
| --- | --- | --- |
| Gửi toàn bộ hành vi học tập cho SDK | Theo dõi ngoài kỳ vọng, lập hồ sơ rộng | Chỉ gửi sự kiện cần thiết, hạn chế định danh và thời hạn |
| Dùng kết quả học để đánh giá cơ hội học tiếp | Gắn nhãn sai, phân biệt đối xử | Xem tính cần thiết, độ chính xác, kiểm soát con người và quyền phù hợp |
| Chia sẻ hồ sơ hỗ trợ sức khỏe cho dịch vụ AI | Lộ thông tin nhạy cảm, dùng lại dữ liệu | Loại dữ liệu nhạy cảm khi không cần, đánh giá bên nhận và mục đích |
| Công bố danh sách điểm của lớp nhỏ | Dễ xác định cá nhân và gây tổn hại danh tiếng | Tránh công bố định danh, giảm chi tiết và giới hạn nhóm |
| Lưu bản xuất CSV không có hạn xóa | Dữ liệu thất lạc hoặc bị dùng sai mục đích | Hạn chế export, thời hạn, mã hóa và thu hồi quyền |

Không nên chỉ đánh giá rủi ro cho tổ chức (phạt tiền, danh tiếng), mà cần mô tả **tác động cụ thể tới cá nhân**. Sau khi chọn biện pháp, ghi nhận **rủi ro còn lại**, người chịu trách nhiệm, điều kiện phát hành và lần đánh giá lại.

## 19. Ví dụ xuyên suốt: nền tảng học mở rộng phân tích và tiếp thị

### 19.1. Bối cảnh

Nền tảng học trực tuyến giả định **Học Tốt** đang lưu email, mã người học, bài đã hoàn thành và sự kiện đăng nhập để vận hành tài khoản. Đội sản phẩm đề xuất ba thay đổi:

- **Tính năng A:** gợi ý bài tiếp theo từ lịch sử đã hoàn thành.
- **Tính năng B:** đồng bộ email sang nhà cung cấp gửi bản tin ưu đãi khóa học.
- **Tính năng C:** gửi toàn bộ sự kiện học tập cho dịch vụ phân tích bên ngoài, nhà cung cấp có lựa chọn sử dụng dữ liệu cho mục đích huấn luyện mô hình chung.

Mọi bên và tên trong ví dụ là giả định.

### 19.2. Phân tích theo từng mục đích

| Tiêu chí | Tính năng A: gợi ý | Tính năng B: bản tin | Tính năng C: phân tích ngoài |
| --- | --- | --- | --- |
| Mục đích | Đề xuất nội dung phù hợp | Tiếp thị khóa học | Thống kê sử dụng và có thể huấn luyện mô hình |
| Dữ liệu có thể cần | Mã người học, chủ đề và tiến độ | Địa chỉ liên hệ, trạng thái lựa chọn | Sự kiện tối thiểu cho báo cáo, có thể tổng hợp |
| Nguy cơ | Suy luận sở thích nhạy cảm, hồ sơ hóa | Gửi ngoài mong muốn | Theo dõi sâu, bên nhận dùng lại dữ liệu |
| Điểm pháp lý cần đánh giá | Căn cứ cho cá nhân hóa, minh bạch và quyền | Điều kiện gửi tiếp thị và lựa chọn theo luật | Vai trò nhà cung cấp, mục đích thứ cấp, điều kiện chia sẻ |
| Privacy by Design | Không cần lịch sử chi tiết quá mức | Chỉ đồng bộ người đủ điều kiện | Allowlist event và chặn dữ liệu ngoài phạm vi |
| Lưu giữ/xóa | Ngừng hoặc xóa dữ liệu theo mục đích hợp lệ | Đồng bộ trạng thái từ chối | TTL, xóa tại bên nhận và nhà xử lý phụ |
| Chủ trách nhiệm | Chủ sản phẩm cùng đầu mối privacy | Marketing cùng privacy và vận hành | Analytics, kỹ thuật, mua sắm và privacy |

### 19.3. Những quyết định phải có trước khi bật

**Với A:** Xác định có cần dùng từng sự kiện nhấp chuột hay chỉ danh sách bài hoàn thành và chủ đề người học chọn. Làm rõ căn cứ, cách giải thích tính năng, phạm vi cá nhân hóa và lựa chọn phù hợp.

**Với B:** Xác định điều kiện gửi tiếp thị theo luật áp dụng. Nếu cần sự đồng ý hoặc cơ chế từ chối, hệ thống phải lưu và đồng bộ trạng thái đó, tránh nhập cả người dùng chưa đủ điều kiện. Hợp đồng dịch vụ cần giới hạn mục đích và thời hạn danh sách.

**Với C:** Kiểm tra thực tế payload SDK, vùng xử lý, danh sách subprocessor và điều khoản huấn luyện mô hình. Nếu nhà cung cấp tự quyết dùng dữ liệu để phát triển mô hình cho mục đích riêng, cần đánh giá riêng hoạt động, vai trò pháp lý, cơ sở chia sẻ và các điều kiện áp dụng. Không bật bằng mặc định chỉ vì một tùy chọn kỹ thuật có sẵn.

### 19.4. Kịch bản kiểm thử liên thông

**Bài kiểm tra 1 – Rút lựa chọn:** Người học từ chối nhận tiếp thị. Xác minh API đồng bộ trạng thái, dịch vụ gửi thư không tiếp tục gửi bản tin theo mục đích đó và giao diện hiển thị trạng thái đúng.

**Bài kiểm tra 2 – Dữ liệu không cần:** Người học có phiếu hỗ trợ sức khỏe. Kiểm tra SDK phân tích và nhà cung cấp bản tin **không nhận** phiếu hỗ trợ hoặc các trường nhạy cảm không liên quan.

**Bài kiểm tra 3 – Xóa tài khoản:** Người học gửi yêu cầu xóa. Truy vết từ ứng dụng đến kho phân tích, nhà cung cấp gửi thư và bản sao liên quan; xác định ngoại lệ hợp lệ và bằng chứng hoàn tất.

**Bài kiểm tra 4 – Thay đổi SDK:** Nhà cung cấp cập nhật phiên bản SDK thêm các trường tự động như IP, thiết bị và hành vi chi tiết. Xác minh luồng mới đã được rà soát, mô tả, giới hạn hoặc chặn theo quyết định phê duyệt.

**Bài kiểm tra 5 – Báo cáo nhóm nhỏ:** Dashboard phân tích hiển thị số người theo từng nhóm chủ đề sức khỏe. Kiểm tra nguy cơ suy ngược cá nhân khi mỗi nhóm chỉ có một hoặc hai người.

### 19.5. Bảng quyết định cuối cùng cho ví dụ

| Đề xuất ban đầu | Điều chỉnh theo privacy |
| --- | --- |
| “Đã có dữ liệu tiến độ, dùng thêm thoải mái.” | Đánh giá mục đích mới, căn cứ và tính cần thiết của từng trường |
| “Đẩy toàn bộ hồ sơ người học cho dịch vụ gửi thư.” | Chỉ gửi dữ liệu liên lạc cần thiết cho người đủ điều kiện nhận |
| “SDK mặc định thu toàn bộ event.” | Allowlist sự kiện, tắt trường thừa, đo luồng mạng thực tế |
| “Nhà cung cấp được tự dùng log để cải thiện AI.” | Làm rõ mục đích, vai trò, điều kiện xử lý và quyết định chấp thuận |
| “Xóa trong CSDL chính là xong.” | Kiểm tra kho phụ, bên nhận, quyền, bản sao và ngoại lệ có căn cứ |
| “DPA đã ký thì không cần đánh giá thêm.” | Kiểm tra việc triển khai khớp hợp đồng, thông báo và quyền cá nhân |

## 20. Mẫu hồ sơ phê duyệt sử dụng và chia sẻ

Một **hồ sơ xử lý/chia sẻ** có thể kết hợp với data inventory và quy trình thay đổi sản phẩm. Tập trung vào thông tin thực hiện được, tránh tạo biểu mẫu chỉ để ký xác nhận.

~~~yaml
# Mẫu học tập; không phải biểu mẫu pháp lý bắt buộc.
activity_id: learning-recommendations
owner: "Chủ sản phẩm học tập"
data_subjects:
  - "Người học có tài khoản"
purpose: "Đề xuất bài học tiếp theo khi đủ điều kiện xử lý"
data_fields:
  - "mã người học"
  - "mã bài đã hoàn thành"
  - "chủ đề được chọn"
data_sources:
  - "CSDL tiến độ"
legal_basis_and_conditions: "Đã đánh giá theo luật áp dụng; hồ sơ riêng"
notice_and_choices: "Đã xác định thông báo và cơ chế quyền phù hợp"
recipients:
  - name: "Dịch vụ xử lý đã được phê duyệt"
    role: "Cần xác minh theo hoạt động thực tế"
    data_fields:
      - "mã người học giới hạn"
      - "mã bài đã hoàn thành"
locations: "Địa điểm xử lý được ghi và thẩm định riêng"
controls:
  - "Field allowlist tại API"
  - "Phân quyền theo nhiệm vụ"
  - "Nhật ký thao tác tối thiểu"
retention: "Theo lịch lưu giữ được phê duyệt"
rights_handling: "Đã xác định các hệ thống và bên nhận liên quan"
risk_assessment: "Đã sàng lọc nhu cầu PIA/DPIA"
approval: "Chủ sản phẩm và đầu mối liên quan"
review_triggers:
  - "Đổi mục đích"
  - "Thêm trường dữ liệu"
  - "Đổi bên nhận hoặc vùng xử lý"
  - "Thêm công cụ AI hoặc thay đổi thuật toán"
~~~

Điều quan trọng là **điền bằng thông tin thật** và liên kết tới bằng chứng: cấu hình, hợp đồng, danh sách bên nhận, bản thông báo, kết quả kiểm thử và quyết định rủi ro. Một hồ sơ đánh dấu “đã đánh giá” nhưng không có người chịu trách nhiệm hoặc thời hạn sẽ khó được duy trì.

## 21. Checklist kiểm tra trước và sau khi chia sẻ

### Trước khi triển khai

- [ ] Đã mô tả **mục đích cụ thể** cho từng hoạt động sử dụng/chia sẻ.
- [ ] Đã xác định cơ sở pháp lý, điều kiện bổ sung và thông báo/lựa chọn khi áp dụng.
- [ ] Đã so sánh với mục đích ban đầu và đánh giá tính hợp lệ của sử dụng mới.
- [ ] Đã xác định dữ liệu liên quan đến **ai**, loại nào và có suy luận nhạy cảm không.
- [ ] Đã loại các trường và bản ghi không cần, chọn độ chi tiết tối thiểu.
- [ ] Đã xác định và ghi **vai trò của từng bên nhận** theo hoạt động.
- [ ] Đã kiểm tra DPA/thỏa thuận chia sẻ và danh sách nhà xử lý phụ khi cần.
- [ ] Đã xác định vùng lưu trữ, truy cập từ xa và điều kiện chuyển dữ liệu quốc tế.
- [ ] Đã kiểm thử payload, API, SDK, webhook, log và luồng xuất dữ liệu.
- [ ] Đã có phân quyền tối thiểu, bảo mật truyền/lưu và giám sát phù hợp.
- [ ] Đã xác định thời hạn lưu, quy trình trả/xóa và điều phối bên nhận.
- [ ] Đã xác định cơ chế đáp ứng quyền của cá nhân ở tất cả các hệ thống liên quan.
- [ ] Đã sàng lọc nhu cầu PIA/DPIA và xử lý rủi ro còn lại.
- [ ] Đã ghi owner, quyết định phê duyệt, bằng chứng và sự kiện đánh giá lại.

### Sau khi triển khai

- [ ] Theo dõi các đợt triển khai mới có làm phát sinh **trường dữ liệu, đích nhận hoặc mục đích mới**.
- [ ] Kiểm tra quyền truy cập và nhật ký dùng/export dữ liệu định kỳ theo rủi ro.
- [ ] Giám sát nhà cung cấp, subprocessor và vùng xử lý thay đổi.
- [ ] Kiểm tra thời hạn lưu giữ và bằng chứng xóa bản sao/bản xuất.
- [ ] Thử luồng rút lựa chọn, yêu cầu truy cập, chỉnh sửa hoặc xóa khi phù hợp.
- [ ] Kiểm tra và cập nhật hồ sơ khi có sự cố hoặc khi tính năng đổi mục đích.

## 22. Những hiểu lầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Dữ liệu ở trong công ty nên ai cũng được dùng.” | Mỗi cách dùng vẫn cần mục đích, quyền truy cập và điều kiện xử lý phù hợp. |
| “Khách hàng từng cung cấp email thì có thể gửi mọi loại nội dung.” | Mục đích gửi thông báo và mục đích tiếp thị có thể chịu điều kiện khác nhau. |
| “Chỉ chia sẻ mã tài khoản là dữ liệu vô danh.” | Mã vẫn có thể liên kết hoặc nhận dạng gián tiếp một cá nhân. |
| “Nhà cung cấp cam kết bảo mật nên được dùng lại dữ liệu.” | Cam kết an toàn không cấp quyền tự quyết mục đích mới. |
| “Ký DPA là đủ.” | Phải kiểm tra vai trò, căn cứ, thông báo, luồng và khả năng thực thi thực tế. |
| “Không gửi file thì không có chia sẻ.” | Cấp quyền truy cập, SDK, API và webhook cũng có thể đưa dữ liệu tới bên nhận. |
| “Đặt máy chủ trong nước nghĩa là không có xử lý xuyên biên giới.” | Hỗ trợ từ xa, sao lưu, log và nhà xử lý phụ có thể phát sinh luồng ngoài nước. |
| “Công cụ AI có thể học từ mọi dữ liệu đầu vào.” | Việc dùng dữ liệu cho mục đích huấn luyện riêng phải đánh giá và kiểm soát. |
| “Tắt tính năng là hệ thống đã ngừng xử lý.” | Cần xác minh backend, hàng đợi, kho phân tích và bên nhận. |
| “Lưu bản CSV mãi để tiện đối soát.” | Bản xuất cần mục đích, quyền và thời hạn quản lý rõ ràng. |
| “Bỏ tên là báo cáo đã ẩn danh.” | Tổ hợp đặc trưng hoặc nhóm nhỏ có thể vẫn làm lộ cá nhân. |
| “Quyền truy cập UI là quyền truy cập của cả hệ thống.” | API, log, backup, báo cáo và tài khoản dịch vụ cần kiểm soát riêng. |

## 23. Tự kiểm tra kiến thức

**Câu 1 – Mục đích mới.** Nền tảng sử dụng email để khôi phục tài khoản, sau đó dùng cùng email gửi quảng cáo khóa học. Có thể mặc định là cùng một mục đích không?

**Gợi ý:** Không. Cần đánh giá mục đích tiếp thị, cơ sở và điều kiện xử lý theo luật áp dụng, thông báo và cơ chế lựa chọn/thực hiện quyền phù hợp.

**Câu 2 – Tối thiểu hóa.** Dịch vụ gửi xác nhận hoàn thành khóa học nhận toàn bộ hồ sơ người học vì API hiện có chỉ trả đối tượng đầy đủ. Cần sửa ở đâu?

**Gợi ý:** Thiết kế API/payload theo allowlist, chỉ gửi thông tin cần cho tác vụ; không đẩy gánh nặng loại bỏ dữ liệu thừa sang nhà cung cấp.

**Câu 3 – Vai trò bên nhận.** Nhà cung cấp phân tích thống kê báo cáo theo chỉ dẫn nhưng đồng thời tự dùng sự kiện khách hàng để phát triển sản phẩm quảng cáo. Có thể coi họ chỉ là processor ở mọi hoạt động không?

**Gợi ý:** Không. Phải phân loại vai trò theo từng mục đích và xem tính hợp pháp của việc dùng dữ liệu ngoài chỉ dẫn.

**Câu 4 – Quyền.** Người học rút lựa chọn cá nhân hóa. Vì sao chỉ cập nhật cài đặt trên giao diện chưa đủ?

**Gợi ý:** Cần xét xử lý ở API, hàng đợi, mô hình gợi ý, kho phân tích và các bên nhận; thực thi lựa chọn theo điều kiện áp dụng và lưu bằng chứng.

**Câu 5 – Vị trí xử lý.** CSDL đặt tại một quốc gia nhưng nhân viên bên nhận có quyền hỗ trợ từ xa ở quốc gia khác. Có cần cập nhật bản đồ dữ liệu không?

**Gợi ý:** Có. Khả năng truy cập và luồng xử lý thực tế là yếu tố cần đánh giá, bên cạnh địa điểm lưu trữ chính.

**Câu 6 – Dữ liệu tổng hợp.** Một báo cáo “ẩn danh” cho thấy toàn bộ hai người trong một lớp tham gia khóa hỗ trợ sức khỏe. Đã đủ để không lo rủi ro tái nhận dạng chưa?

**Gợi ý:** Chưa. Quy mô nhóm quá nhỏ và dữ liệu nền có thể giúp suy ngược người tham gia; cần xem lại mức tổng hợp và phạm vi công bố.

**Câu 7 – Lưu giữ.** Một nhà cung cấp báo đã xóa dữ liệu học viên nhưng vẫn lưu các sự kiện gắn mã người học trong kho phân tích. Có thể báo hoàn tất mọi yêu cầu xóa không?

**Gợi ý:** Không. Phải xác định phạm vi, ngoại lệ hợp lệ, các kho và bên nhận; xác minh trạng thái rồi mới trả lời chính xác.

## 24. Bài tập tình huống: đề xuất tích hợp ba dịch vụ

**Đề bài:** Nền tảng học trực tuyến chuẩn bị tích hợp dịch vụ gửi email, dịch vụ phân tích hành vi và công cụ AI tóm tắt yêu cầu hỗ trợ người học. Dữ liệu hiện có gồm email, mã tài khoản, tiến độ, log truy cập và một số phiếu hỗ trợ chứa thông tin sức khỏe. Nhà cung cấp phân tích muốn quyền dùng sự kiện để cải thiện mô hình chung. Đội sản phẩm muốn ra mắt nhanh nên đề nghị gửi toàn bộ dữ liệu thô.

Hãy lập phương án gồm:

1. **Mục đích riêng** của từng dịch vụ và lý do từng trường dữ liệu được cần đến.
2. **Danh sách dữ liệu không nên gửi** và các phương án giảm dữ liệu thay thế.
3. **Phân loại vai trò** của từng bên nhận theo hoạt động thực tế; chỉ ra hoạt động có thể là mục đích riêng của nhà cung cấp.
4. **Thông báo, lựa chọn và cơ sở xử lý** cần xác định, bao gồm thông tin sức khỏe nếu liên quan.
5. **Sơ đồ luồng** từ ứng dụng đến nhà cung cấp, subprocessor, log và sao lưu; xác định địa điểm xử lý nếu cần.
6. **Biện pháp Privacy by Design:** allowlist API, phân quyền, cấu hình SDK, lọc log, kiểm soát công cụ AI và thời hạn.
7. **Quy trình quyền và xóa:** khi người học yêu cầu xóa, ai quyết định, hệ thống nào thực hiện và bằng chứng nào được thu.
8. **Đánh giá tác động:** hai nguy cơ lớn nhất với cá nhân, hành động giảm thiểu, rủi ro còn lại và quyết định phát hành.

**Tiêu chí đánh giá:** Kết quả tốt phải nối được **mục đích, dữ liệu tối thiểu, bên nhận, điều kiện xử lý, kiểm soát kỹ thuật, quyền của cá nhân và khả năng kiểm chứng**. Không đánh đồng có dữ liệu với có quyền dùng lại, không suy luận rằng hợp đồng bảo mật cho phép mọi hoạt động, và không bỏ sót bản sao phát sinh từ chia sẻ.

## 25. Ghi nhớ

Giai đoạn **sử dụng và chia sẻ** là nơi các mục đích được chuyển thành thao tác thực tế lên dữ liệu cá nhân. Mọi hoạt động cần trả lời được **vì sao dùng, dùng dữ liệu gì, ai truy cập hoặc nhận, theo căn cứ nào, trong bao lâu, với kiểm soát gì và người có dữ liệu thực hiện quyền thế nào**.

Nguyên tắc vận hành là **dùng đúng mục đích, chia sẻ tối thiểu, phân vai rõ ràng, thông báo minh bạch và thiết kế để quyền của cá nhân được thực thi trong toàn bộ chuỗi xử lý**. Khi mục đích hoặc bên nhận thay đổi, cần đánh giá lại trước khi luồng mới vận hành; khi dữ liệu hết cần thiết, phải quản lý việc ngừng sử dụng, lưu giữ, trả lại hoặc xóa phù hợp trên cả hệ thống chính và các bản sao liên quan.
