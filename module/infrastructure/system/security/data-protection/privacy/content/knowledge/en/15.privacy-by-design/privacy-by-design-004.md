# Thiết kế dữ liệu tối thiểu ngay từ đầu

## 1. Tại sao tối thiểu hóa phải bắt đầu trước khi viết code?

**Thiết kế dữ liệu tối thiểu ngay từ đầu (data minimization by design)** là cách xây dựng sản phẩm sao cho hệ thống chỉ **thu, tạo ra, truyền, sử dụng, chia sẻ và giữ những dữ liệu cá nhân thực sự cần thiết** để hoàn thành mục đích đã xác định. Thay vì thu trước mọi trường có thể hữu ích rồi tìm cách xóa sau, nhóm sản phẩm phải chứng minh nhu cầu của từng dữ liệu **trước khi triển khai**.

Giả sử một nền tảng học trực tuyến cần lưu tiến độ để người học tiếp tục bài giảng. Hệ thống có thể lưu **mã bài và mốc đã hoàn thành**, nhưng không nhất thiết cần ghi từng lần di chuyển chuột, từng giây xem video, vị trí GPS, danh sách website người học đã truy cập hay nội dung mọi thao tác. Nếu những trường thừa đã được đưa vào SDK, hàng đợi, data lake, bản sao và báo cáo, việc gỡ bỏ sau này vừa phức tạp vừa tạo ra rủi ro trong thời gian chúng tồn tại.

Bài học này thuộc chương **Privacy by Design** trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**. Kiến thức liên kết với toàn bộ vòng đời bảo vệ dữ liệu cá nhân: xác định mục đích, giảm thu thập, minh bạch, căn cứ xử lý, quyền của chủ thể dữ liệu, quản lý chia sẻ với nhà cung cấp, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích tối thiểu hóa theo **mục đích, số lượng, độ chính xác, tần suất, thời lượng, khả năng liên kết và vòng đời**.
2. Chuyển yêu cầu sản phẩm thành danh mục **dữ liệu thật sự cần**, thay vì sao chép toàn bộ hồ sơ người dùng.
3. Thiết kế biểu mẫu, API, database, event, SDK, log, pipeline và mô hình AI theo nguyên tắc **không thu và không tạo dữ liệu thừa**.
4. Phân biệt giảm thu thập với **pseudonymization, mã hóa, ẩn, sampling, tổng hợp và xóa sau khi thu**.
5. Định nghĩa **privacy defaults, data contracts, allowlists, retention và cơ chế thực hiện quyền** từ giai đoạn kiến trúc.
6. Kiểm thử các bất biến bảo vệ dữ liệu trong CI/CD và đo hiệu quả sau khi phát hành.
7. Ra quyết định khi tối thiểu hóa có thể xung đột với độ chính xác sản phẩm, điều tra an toàn hoặc nghĩa vụ lưu giữ.
8. Lập hồ sơ đánh giá cần thiết/tương xứng và sàng lọc nhu cầu **PIA/DPIA**.

> **Phạm vi pháp lý:** GDPR là ví dụ có cấu trúc về data minimization và data protection by design/default. Tùy nơi hoạt động xử lý, pháp luật Việt Nam và các khuôn khổ khác có định nghĩa, căn cứ, nghĩa vụ, thời hạn và ngoại lệ riêng. Không được lấy một quy tắc hoặc thời hạn minh họa trong bài làm mức tuân thủ mặc định ở mọi quốc gia. Khi triển khai thực tế phải đối chiếu **luật hiện hành, mục đích cụ thể và vai trò các bên**.

## 2. Bản chất: “ít nhất cần thiết” chứ không phải “ít nhất có thể”

Thiết kế dữ liệu tối thiểu không phải cuộc thi giảm số cột càng nhiều càng tốt. Mục tiêu là dữ liệu **phù hợp, có liên quan và giới hạn ở mức cần thiết** đối với mục đích xử lý đã xác định.

Ví dụ, dịch vụ xác thực có thể cần lưu sự kiện đăng nhập tối thiểu để phát hiện hành vi bất thường và đáp ứng nghĩa vụ phù hợp. Nếu tắt toàn bộ log an toàn chỉ để giảm số bản ghi, tổ chức có thể gây rủi ro cho chính người dùng. Ngược lại, lưu toàn bộ nội dung request, mật khẩu hoặc token vào log với lý do “cần cho bảo mật” thường là một thiết kế thiếu giới hạn.

### 2.1. Cơ sở tham khảo từ GDPR

- **GDPR Điều 5(1)(c)**: dữ liệu phải **adequate, relevant and limited to what is necessary** đối với những mục đích được xử lý.
- **GDPR Điều 5(1)(b)**: mục đích cần được xác định, rõ ràng và hợp pháp; việc xử lý tiếp theo cần đánh giá theo chế độ áp dụng.
- **GDPR Điều 5(1)(e)**: không giữ dữ liệu ở dạng cho phép nhận dạng cá nhân lâu hơn mức cần cho mục đích, trừ các điều kiện/ngoại lệ phù hợp.
- **GDPR Điều 25(1)**: yêu cầu xem xét biện pháp kỹ thuật và tổ chức phù hợp cho **data protection by design**, tính đến trạng thái công nghệ, chi phí, tính chất/phạm vi/bối cảnh/mục đích và rủi ro.
- **GDPR Điều 25(2)**: nguyên tắc **data protection by default** bao gồm giới hạn **lượng dữ liệu được thu, mức độ xử lý, thời gian lưu và khả năng tiếp cận** theo nhu cầu từng mục đích; mặc định dữ liệu không được truy cập bởi số người không xác định khi cá nhân chưa can thiệp.

Điều 25 không đồng nghĩa chỉ cần mã hóa cơ sở dữ liệu; nó đòi hỏi **những mặc định của sản phẩm và dữ liệu** bảo vệ quyền riêng tư ngay khi hệ thống chạy.

### 2.2. Tối thiểu hóa khác những nguyên tắc liên quan

| Nguyên tắc | Câu hỏi trọng tâm | Ví dụ |
| --- | --- | --- |
| **Purpose limitation** | Vì sao thu và dùng dữ liệu? | Chỉ dùng tiến độ học cho mục đích đã xác định/được phép |
| **Data minimization** | Dữ liệu nào và bao nhiêu là cần? | Chỉ lưu mã bài và checkpoint đủ để tiếp tục |
| **Accuracy** | Dữ liệu có đúng và cập nhật phù hợp không? | Không dùng nhãn dự báo cũ làm sự thật chắc chắn |
| **Storage limitation** | Dữ liệu tồn tại bao lâu? | Xóa buffer không còn cần theo chính sách |
| **Security** | Làm sao chống truy cập hoặc mất dữ liệu trái phép? | Phân quyền, mã hóa, giám sát |
| **Transparency** | Cá nhân có hiểu việc xử lý không? | Nêu mục đích, loại dữ liệu, bên nhận và quyền |
| **Lawful basis/conditions** | Có được thực hiện hoạt động này không? | Đánh giá căn cứ pháp lý theo từng mục đích |

**Có căn cứ xử lý hợp lệ không có nghĩa được thu dữ liệu không giới hạn.** Tương tự, dữ liệu ít hơn không tự động bảo đảm hoạt động hợp pháp.

## 3. Bảy chiều của một thiết kế tối thiểu

Không nên chỉ rà số lượng cột trong database. Cần nhìn đủ bảy chiều:

| Chiều | Câu hỏi thiết kế | Ví dụ giảm thiểu |
| --- | --- | --- |
| **Loại dữ liệu** | Có cần trường này không? | Không hỏi ngày sinh nếu chỉ cần biết người dùng đủ điều kiện tuổi |
| **Độ chi tiết** | Cần chính xác đến mức nào? | Dùng khu vực thay tọa độ chính xác khi đủ cho gợi ý |
| **Số lần/tần suất** | Có cần ghi mỗi lần thao tác không? | Ghi sự kiện hoàn thành thay click mỗi giây |
| **Thời lượng thu** | Khi nào bắt đầu/dừng ghi? | Chỉ dùng vị trí khi người dùng yêu cầu tìm trung tâm gần nhất |
| **Số đối tượng** | Có cần thu của tất cả người dùng? | Chỉ thu từ người thực sự dùng tính năng tùy chọn |
| **Khả năng liên kết** | Có cần gắn dữ liệu với danh tính hoặc nối chéo nguồn? | Thống kê tổng hợp không mang user ID nếu phù hợp |
| **Thời gian tồn tại và bên nhận** | Ai giữ, giữ trong bao lâu? | Buffer ngắn hạn, hạn chế nhà cung cấp và xóa theo lịch |

Một hệ thống ghi GPS mỗi giờ thay vì mỗi phút vẫn có thể tạo **lịch sử di chuyển rất chi tiết trong nhiều tháng**. Một thống kê có ít trường nhưng gắn user ID và timestamp chính xác vẫn có thể nhận dạng hành vi người học.

### 3.1. Một mô hình định lượng minh họa

~~~text
Số record theo lịch gần đúng =
  số đối tượng theo dõi
  × tần suất thu trên mỗi đối tượng
  × thời lượng thu thực tế

Khối lượng và rủi ro thực tế còn phụ thuộc:
  số trường, độ nhạy, khả năng liên kết,
  bản sao, bên nhận, thời gian lưu,
  tác động khi bị lộ hoặc sử dụng sai.
~~~

Không dùng số record như thước đo tuân thủ duy nhất. Một bản ghi chính xác về tình trạng sức khỏe hoặc vị trí nhạy cảm có thể gây tác động lớn dù số lượng rất ít.

## 4. Vì sao “thu trước, lọc sau” là bẫy kiến trúc?

Một trường dữ liệu có thể đi qua nhiều hệ thống sau khi rời thiết bị.

~~~mermaid
flowchart LR
    A[Biểu mẫu / SDK] --> B[API gateway]
    B --> C[Event queue]
    C --> D[(Kho nghiệp vụ)]
    C --> E[(Data lake)]
    D --> F[Dashboard]
    E --> G[Model / analytics]
    C --> H[Nhà cung cấp]
    B --> I[Logs / APM]
    D --> J[(Backup)]
~~~

Nếu chỉ xóa trường tại một dashboard thì trường đó có thể vẫn nằm ở **API logs, message broker, data lake, nhà cung cấp, mô hình và backup**. Một bản sao mới có thể được tái tạo từ một pipeline cũ.

| Cách làm muộn | Giới hạn |
| --- | --- |
| Thu mọi trường rồi ẩn ở giao diện | Dữ liệu thô vẫn tồn tại và có thể bị truy cập |
| Thu mọi event rồi sampling tại collector | SDK và mạng đã truyền dữ liệu ban đầu |
| Lưu đủ rồi xóa sau bảy ngày | Dữ liệu thừa vẫn tồn tại trong bảy ngày và có thể có bản sao |
| Hash email ngay sau thu | Có thể vẫn liên kết cá nhân; bản gốc đã đi qua hệ thống |
| Chỉ giảm số lần upload | Không giảm số lần tạo dữ liệu tại nguồn |
| Chuyển dữ liệu sang nhà cung cấp “an toàn” | Không chứng minh dữ liệu là cần thiết hoặc mục đích phù hợp |

**Quy tắc ưu tiên:** Không tạo dữ liệu không cần → giảm độ chính xác/tần suất/phạm vi → xử lý cục bộ hoặc tổng hợp khi phù hợp → hạn chế truyền và chia sẻ → bảo vệ và giới hạn lưu giữ dữ liệu còn lại.

## 5. Đi ngược từ chức năng đến dữ liệu: phương pháp thiết kế cốt lõi

Thay vì bắt đầu từ “có những field nào trong hồ sơ?”, hãy bắt đầu từ **hành động hoặc quyết định hệ thống phải thực hiện**.

### Bước 1: Nêu mục đích cụ thể

Kém: “Chúng ta cần analytics để cải thiện trải nghiệm.”

Tốt hơn: “Chúng ta cần biết tỷ lệ hoàn thành từng bài để tìm nội dung gây khó khăn và quyết định có nên sửa bài đó.”

### Bước 2: Xác định đầu ra tối thiểu

Ví dụ để tính tỷ lệ hoàn thành theo bài, có thể cần **số lần bắt đầu hợp lệ và số lần hoàn thành**, tùy định nghĩa thống kê. Không tự động cần **toàn bộ đường đi của từng người học**.

### Bước 3: Tìm dữ liệu đầu vào tối thiểu

Có thể dùng sự kiện “lesson_started” và “lesson_completed” với mã bài, được tổng hợp trong phạm vi phù hợp. Nếu chức năng yêu cầu chống đếm trùng, phải xác định cơ chế đúng ở mức cần thiết; không mặc định giữ định danh vĩnh viễn.

### Bước 4: Đánh giá phương án ít dữ liệu hơn

- Có thể chỉ xử lý trên thiết bị rồi gửi kết quả?
- Có thể dùng thống kê theo nhóm hoặc dữ liệu tổng hợp?
- Có thể dùng một tín hiệu nhị phân thay vì trường chính xác?
- Có thể ghi theo sự kiện thay vì mỗi giây?
- Có thể cho người dùng nhập khu vực thay vì thu vị trí?
- Có thể bỏ hẳn trường đó mà chức năng vẫn hoạt động?

### Bước 5: Chứng minh yêu cầu chất lượng

Cần biết **độ chính xác, độ trễ và trường hợp lỗi được chấp nhận**. Ví dụ nếu chỉ lưu checkpoint khi kết thúc, ứng dụng bị crash có thể làm mất tiến độ; cần so sánh phương án checkpoint định kỳ thưa hơn, không vội thu từng giây.

### Bước 6: Ghi quyết định và người chịu trách nhiệm

Quyết định “giữ field” cần có **mục đích, căn cứ điều kiện, giải pháp thay thế đã xem, rủi ro, người phê duyệt và thời điểm rà soát**. Không coi khả năng “một ngày nào đó có thể hữu ích” là lý do đủ để giữ.

## 6. Bảng quyết định theo từng trường dữ liệu

Một **field-level necessity review** giúp đội sản phẩm không vô tình thêm trường chỉ vì schema mẫu có sẵn.

| Trường đề xuất | Mục đích | Có thể bỏ? | Giải pháp ít dữ liệu hơn | Quyết định minh họa |
| --- | --- | --- | --- | --- |
| Email | Đăng nhập và khôi phục tài khoản | Phụ thuộc cơ chế đăng nhập | Tài khoản qua identity provider có giới hạn dữ liệu | Giữ nếu thật sự cần |
| Họ tên đầy đủ | Cá nhân hóa giao diện chào | Có thể dùng tên hiển thị | Nickname tùy chọn | Không bắt buộc |
| Ngày sinh chính xác | Kiểm tra ngưỡng tuổi | Thường không cần giá trị đầy đủ | Tuyên bố nhóm tuổi/kiểm tra đủ điều kiện theo luật | Giảm độ chi tiết |
| Giới tính | Gợi ý bài học thông thường | Không có cơ sở rõ | Chủ đề người dùng tự chọn | Bỏ |
| GPS | Tìm trung tâm gần nhất | Có | Người dùng nhập thành phố/quận | Không thu mặc định |
| Click từng giây | Lưu tiến độ video | Có thể thay | Checkpoint có nghĩa | Bỏ thu liên tục |
| Mã bài hoàn thành | Lưu tiến độ | Cần với chức năng | Dữ liệu sự kiện trạng thái tối thiểu | Giữ đúng thời hạn |
| Dữ liệu sức khỏe | Cung cấp khóa học chung | Không cần thông thường | Chỉ thu thông tin hỗ trợ khi cá nhân yêu cầu | Không hỏi trong đăng ký chung |
| User ID ở histogram độ trễ | Đo hiệu năng nhóm | Thường không | Histogram theo service/route | Bỏ nhãn user ID |
| Request body trong debug log | Điều tra lỗi | Thường không cần nguyên văn | Mã lỗi, route chuẩn hóa và request ID | Không log toàn bộ |

Đây là **quyết định minh họa**, không phải quy tắc cho mọi sản phẩm. Ví dụ dữ liệu ngày sinh có thể có mục đích pháp lý/kinh doanh đặc thù; khi đó cần xác định chính xác mức dữ liệu cần và điều kiện áp dụng.

### 6.1. Phân loại một trường

Với mỗi trường, có thể dùng nhãn:

- **REQUIRED:** không thể thực hiện mục đích cụ thể nếu thiếu dữ liệu đó, sau khi đã xem các phương án thay thế.
- **OPTIONAL:** tạo lợi ích bổ sung nhưng chức năng cơ bản vẫn hoạt động; phải đánh giá điều kiện/lựa chọn phù hợp.
- **DERIVED:** có thể tính từ dữ liệu khác; cần xem có thật sự phải lưu giá trị dẫn xuất hay có thể tính khi cần.
- **NOT_NEEDED:** không chứng minh được tính cần thiết; không thu.
- **PROHIBITED/OUT_OF_SCOPE:** không được xử lý trong phạm vi mục đích/điều kiện hiện hành.

Nhãn REQUIRED **không tự đồng nghĩa** dữ liệu đó được xử lý hợp pháp; vẫn cần căn cứ và các điều kiện tương ứng.

## 7. Khung tài liệu “Data Need Card” trước khi phát triển tính năng

Mỗi luồng xử lý nên có một thẻ mô tả ngắn, dễ review:

| Mục | Câu hỏi phải trả lời |
| --- | --- |
| Purpose ID | Mục đích cụ thể, có ranh giới gì? |
| Người liên quan | Thu của ai, trẻ em hoặc nhóm dễ bị tổn thương không? |
| Output cần tạo | Hệ thống phải quyết định/trả kết quả gì? |
| Data fields | Những trường nào thật sự cần và lý do? |
| Source | Người nhập, thiết bị, hệ thống khác hay suy luận? |
| Frequency/window | Lấy bao nhiêu lần, từ lúc nào đến lúc nào? |
| Precision | Timestamp, vị trí hoặc giá trị chi tiết đến mức nào? |
| Linkage | Cần ID cá nhân hay chỉ thống kê/tổng hợp? |
| Processing basis | Cơ sở/điều kiện theo luật áp dụng |
| Recipient | Nội bộ, processor, bên độc lập, vùng xử lý |
| Retention/deletion | Bao lâu và xóa ở những nơi nào? |
| Rights/choices | Truy cập, chỉnh sửa, xóa, rút đồng ý, phản đối… |
| Alternatives tested | Những phương án ít dữ liệu hơn đã thử? |
| Quality constraints | Sai số, độ trễ, độ bao phủ tối thiểu |
| Approval/review trigger | Ai duyệt và khi nào phải xem lại? |

**Đầu ra của bước này là quyết định có thể kiểm tra**, không chỉ một tài liệu mô tả. Nếu schema thêm trường chưa có trong thẻ, quy trình review nên phát hiện trước khi triển khai.

## 8. Privacy by default trong biểu mẫu và trải nghiệm người dùng

Một biểu mẫu đăng ký là nơi dễ thu thừa dữ liệu vì người thiết kế muốn “đủ thông tin ngay từ đầu”.

### 8.1. Biểu mẫu đăng ký tối giản

**Thiết kế kém:** yêu cầu tên pháp lý, ngày sinh đầy đủ, giới tính, nghề nghiệp, địa chỉ, số điện thoại, cơ quan, ảnh đại diện và sở thích cho mọi người chỉ muốn thử một khóa học.

**Thiết kế tốt hơn:** hỏi các thông tin cần thiết để tạo và vận hành tài khoản theo mô hình đã được đánh giá. Thông tin tùy chọn được tách biệt, giải thích mục đích, và chỉ xuất hiện tại đúng tính năng cần nó.

Ví dụ:

- Đăng ký tài khoản: thông tin xác thực và liên hệ cần thiết cho dịch vụ.
- Xin chứng chỉ có tên pháp lý: yêu cầu tên chính xác khi người dùng chọn cấp chứng chỉ, nếu cần.
- Tìm cơ sở gần nhất: cho nhập khu vực; chỉ hỏi vị trí khi người dùng chọn dùng vị trí.
- Điều chỉnh khả năng tiếp cận: hỏi nhu cầu hỗ trợ cụ thể, tránh bắt khai toàn bộ chẩn đoán y tế.
- Gợi ý bài: cho chọn chủ đề quan tâm thay vì mặc định suy luận sâu từ mọi hành vi.

### 8.2. Progressive disclosure/collection

**Progressive collection** là chỉ yêu cầu dữ liệu khi người dùng sử dụng tính năng cần dữ liệu đó. Điều này giảm dữ liệu lưu về người không bao giờ sử dụng tính năng.

~~~mermaid
flowchart TD
    A[Người học tạo tài khoản tối thiểu] --> B[Học bài cơ bản]
    B --> C{Chọn cấp chứng chỉ?}
    C -->|Không| D[Không thu thông tin cấp chứng chỉ]
    C -->|Có| E[Giải thích nhu cầu và thu trường cần thiết]
    B --> F{Chọn tìm trung tâm gần tôi?}
    F -->|Không| G[Không thu GPS]
    F -->|Có| H[Cho nhập khu vực hoặc dùng vị trí theo điều kiện]
~~~

**Lưu ý:** Thu theo nhu cầu vẫn phải có căn cứ/điều kiện phù hợp và thông báo đúng ngữ cảnh. Việc người dùng bấm nút không tự động tương đương đồng ý hợp lệ cho mọi mục đích.

### 8.3. Mặc định an toàn cho trường tùy chọn

- Trường tùy chọn không bị làm trông như bắt buộc.
- Không bật sẵn tính năng phân tích/tiếp thị chỉ để tăng dữ liệu thu.
- Không buộc đồng ý thêm mục đích để hoàn thành nhiệm vụ không liên quan.
- Không giữ giá trị của biểu mẫu đã bỏ dở lâu hơn mức cần.
- Không tự động đưa dữ liệu biểu mẫu vào analytics hoặc log.

## 9. API tối thiểu: allowlist thay vì nhận toàn bộ đối tượng

Một cách thu thừa phổ biến là frontend gửi **toàn bộ đối tượng người dùng** trong mọi API request, dù endpoint chỉ cần vài trường.

### 9.1. Ví dụ cần tránh

~~~json
{
  "user": {
    "id": "learner-101",
    "email": "learner@example.invalid",
    "full_name": "Nguyen A",
    "date_of_birth": "2000-01-01",
    "health_note": "private-example",
    "marketing_segment": "segment-4",
    "phone": "masked-example"
  },
  "lesson_id": "lesson-08",
  "progress": 0.75
}
~~~

Endpoint lưu tiến độ không cần hầu hết thuộc tính trên. Dữ liệu thừa có thể đi qua API gateway, logs, traces, retries và hệ thống observability.

### 9.2. Thiết kế request gắn đúng mục đích

~~~json
{
  "lesson_id": "lesson-08",
  "checkpoint": 0.75
}
~~~

Danh tính người dùng nên được **xác định từ ngữ cảnh xác thực phù hợp tại backend** khi cần, không cho client tùy ý gửi mã người khác làm đối tượng.

### 9.3. Pseudocode kiểm tra schema

~~~text
allowed = {"lesson_id", "checkpoint"}

function saveProgress(authenticatedContext, request):
    assert authenticatedContext.isValid
    assert request.keys is subset of allowed
    assert request.lesson_id is valid_for_subject
    assert request.checkpoint is within_allowed_range

    subject = authenticatedContext.subject
    write_only_necessary_progress(subject, request)
    do_not_log_full_request_body()
~~~

Trong hệ thống thực tế còn cần kiểm tra authorization, tenant, chống lạm dụng và điều kiện xử lý. **Allowlist ở một endpoint không có nghĩa toàn hệ thống tự động tối thiểu**; các adapter và SDK vẫn cần review.

### 9.4. Mass assignment và over-posting

Nếu API tự động ánh xạ mọi trường trong body sang model, client có thể gửi những thuộc tính không được yêu cầu. Cần kiểm tra strict schema và chỉ chấp nhận những trường được thiết kế. Điều này đồng thời **giảm thu thừa** và giảm nguy cơ bảo mật khi client ghi được thuộc tính không có quyền.

## 10. Database schema tối thiểu và tránh “cột cho tương lai”

Những câu hỏi nên đặt trong buổi review database:

1. Cột này có mục đích và owner không?
2. Có thể tính khi cần thay vì lưu vĩnh viễn?
3. Có cần khóa ngoại tới người dùng, hay đủ ở mức nhóm?
4. Có thể dùng trạng thái nhị phân hoặc mã danh mục thay văn bản tự do?
5. Thời hạn lưu phù hợp với mục đích nào?
6. Có những index, archive, replica hoặc bản sao nào chứa giá trị?
7. Trường sẽ được truy cập bởi những vai trò nào?
8. Khi xóa tài khoản hoặc rút lựa chọn, hệ thống xử lý cột đó ra sao?

### 10.1. Ví dụ mô hình dữ liệu

~~~text
learning_progress
  account_id      -- phục vụ liên kết tiến độ đến đúng tài khoản
  lesson_id       -- xác định bài học
  checkpoint      -- điểm tiếp tục học
  updated_at      -- đồng bộ và giải quyết xung đột theo thiết kế

Không tự thêm:
  exact_gps
  full_browser_history
  health_note
  arbitrary_device_fingerprint
  full_request_payload
  marketing_profile
~~~

**updated_at** cũng là dữ liệu thời gian có thể tạo suy luận về thói quen học. Cần xác định độ chính xác và lịch lưu theo mục đích, không mặc định timestamp càng chính xác càng tốt.

### 10.2. Văn bản tự do đặc biệt dễ thu dữ liệu ngoài ý muốn

Một ô “Ghi chú thêm bất kỳ điều gì về học viên” có thể chứa bệnh án, dữ liệu người thân, nhận xét chủ quan hoặc bí mật của bên thứ ba. Khi nhu cầu có thể mô tả bằng **mã nhu cầu hỗ trợ và ghi chú giới hạn**, nên tránh field tự do không có kiểm soát.

Nếu thật sự cần ghi chú, thiết kế phải giới hạn mục đích, quyền nhập/xem, hướng dẫn không thu dữ liệu ngoài phạm vi, bảo vệ và retention.

### 10.3. Tách dữ liệu theo vòng đời

Không dùng cùng một bảng vĩnh viễn cho **trạng thái nghiệp vụ còn hiệu lực** và **sự kiện thô phục vụ phân tích tạm thời** nếu chúng cần lịch lưu và quyền khác nhau. Phân vùng theo mục đích giúp thực hiện quyền, xóa và bảo vệ dữ liệu hiệu quả.

## 11. Event analytics: thiết kế đúng sự kiện, không ghi mọi thao tác

Các đội sản phẩm thường bật auto-track và thu click, scroll, URL, thiết bị, định danh, nội dung text hoặc thậm chí session replay. Những dữ liệu này có thể vượt xa mục tiêu thống kê.

### 11.1. Đi ngược từ câu hỏi phân tích

| Câu hỏi | Dữ liệu có thể đủ | Không mặc định cần |
| --- | --- | --- |
| Bài nào thường không được hoàn thành? | Số lượt bắt đầu/hoàn thành theo mã bài | Full clickstream |
| Trang nào tải chậm? | Histogram latency theo route chuẩn hóa | Email và user ID ở mọi metric |
| Người dùng có tiếp tục khóa học không? | Checkpoint nghiệp vụ | Theo dõi chuột liên tục |
| Nút nào không được tìm thấy? | Thử nghiệm usability hoặc sự kiện cụ thể khi phù hợp | Session replay tất cả người dùng |
| Có nhiều lỗi ở một phiên bản ứng dụng? | Mã lỗi, version, tổng số lần | Full request body hoặc token |

### 11.2. Thu theo sự kiện thay vì polling

Nếu mục tiêu là biết bài được hoàn thành, hãy tạo **sự kiện hoàn thành hợp lệ**. Không cần polling mỗi giây xem người học “đang học” trừ khi có chức năng thật sự phụ thuộc mức cập nhật đó.

Một checkpoint định kỳ có thể cần cho khôi phục trạng thái sau crash. Chọn chu kỳ dựa trên **mức mất tiến độ chấp nhận được**, không theo một giá trị tùy hứng.

### 11.3. Giới hạn trường trong event contract

~~~yaml
event: lesson_completed
purpose: learning_completion_metrics
fields:
  lesson_id:
    required: true
  completion_status:
    required: true
  account_id:
    required: false
    justification: include_only_if_required_for_valid_deduplication
excluded:
  - user_email
  - health_information
  - raw_page_text
  - full_url_with_query
  - exact_location
  - authentication_token
~~~

Event contract nên có **owner, phiên bản, căn cứ xử lý, thời điểm phát sinh, tiêu chí giữ và danh sách bên nhận** khi vận hành thực tế. Không coi mã tài khoản là không nhạy cảm chỉ vì nó không phải tên.

## 12. Log, metric và trace theo Privacy by Design

Tối thiểu hóa cần bắt đầu từ **logging interface và telemetry instrumentation**, không chỉ tại kho log.

### 12.1. Những dữ liệu không nên log mặc định

- Password, OTP, token đăng nhập, cookie phiên hoặc secret.
- Full Authorization header.
- Toàn bộ request/response body, đặc biệt có sức khỏe hoặc thông tin học viên.
- URL có email, token, thông tin tìm kiếm riêng tư hoặc query chứa dữ liệu cá nhân.
- Dữ liệu biểu mẫu chưa gửi hoặc nội dung nhập tự do.
- Thuộc tính cá nhân trong metric labels tạo chuỗi riêng cho từng người.
- Trace baggage chứa định danh xuyên dịch vụ không cần thiết.

### 12.2. Thay thế bằng thông tin kỹ thuật cần thiết

~~~json
{
  "service": "learning-api",
  "route_template": "/lessons/{id}/progress",
  "http_status": 500,
  "error_code": "PROGRESS_WRITE_FAILED",
  "trace_ref": "trace-example-123",
  "application_version": "v2"
}
~~~

Ví dụ này vẫn cần đánh giá **trace_ref có liên kết với người dùng không**, thời hạn và quyền truy cập. Nhưng nó tránh tự động ghi email, vị trí, nội dung học hoặc token.

### 12.3. Metrics theo nhóm

Thay vì tạo nhãn:

~~~text
api_latency{email="learner@example.invalid"} = 230ms
~~~

Có thể sử dụng:

~~~text
api_latency{service="learning-api", route="/lessons/:id"} = histogram
~~~

Khi đủ cho mục đích đo chất lượng, metric **không cần chuỗi dữ liệu riêng cho từng cá nhân**. Tuy nhiên các nhóm quá nhỏ, nhãn hiếm hoặc kết hợp nhiều chỉ số vẫn có thể dẫn tới suy luận nhận dạng; phải xét kích thước nhóm và nguy cơ liên kết.

### 12.4. Không tắt log an toàn một cách cơ học

Có thể cần giữ một số sự kiện xác thực, truy cập và thay đổi quan trọng cho bảo mật hoặc nghĩa vụ. Hãy **tối thiểu trường, phân quyền, tách loại log và lịch lưu**, không dùng lý do minimization để xóa sự kiện thiết yếu khiến người dùng mất an toàn.

## 13. SDK và nhà cung cấp: tối thiểu hóa bắt đầu trước khi gửi đi

Một SDK có thể tự gửi IP, user agent, quảng cáo ID, page URL, sự kiện mở ứng dụng hoặc nội dung biểu mẫu, dù code của đội chỉ gọi một hàm nhỏ.

### 13.1. Trước khi cài SDK

Cần hỏi:

1. Mục đích cụ thể nào cần SDK? Có thể làm bằng số liệu nội bộ ít dữ liệu hơn không?
2. Những trường nào được thu **tự động**?
3. Có tự thu trong nền, session replay hay cross-device tracking?
4. Khi chưa có điều kiện xử lý hoặc người dùng rút lựa chọn, SDK có **thật sự dừng**?
5. Bên nhận thuộc vai trò controller, processor, subprocessor nào?
6. Nhà cung cấp có xử lý để cải thiện sản phẩm riêng hay chia sẻ tiếp không?
7. Dữ liệu được lưu và truy cập tại đâu? Có chuyển quốc tế?
8. Có cấu hình giới hạn trường, tần suất, thời lượng và retention không?
9. Có thể xóa hoặc truy xuất dữ liệu để thực hiện quyền không?
10. Các thay đổi phiên bản SDK được giám sát ra sao?

### 13.2. Kiểm tra network traffic thực tế

Tài liệu của vendor không thay được kiểm thử. Dùng **tài khoản và dữ liệu giả lập**, quan sát request từ browser/mobile trước và sau khi bật tính năng, kiểm tra danh sách trường và đích gửi; không tự phát tán dữ liệu thật sang môi trường thử nghiệm không kiểm soát.

### 13.3. Thứ tự ưu tiên

Nếu không cần mục đích hoặc không đáp ứng điều kiện, **không tải/không khởi tạo SDK**. Nếu cần, cấu hình theo allowlist và giới hạn thời gian. Nếu chức năng có thể thực hiện bằng dữ liệu tổng hợp tự quản trị, cân nhắc điều đó thay việc chuyển dữ liệu cá nhân cho thêm một bên.

## 14. Giảm độ chính xác và khả năng liên kết

Một trường có thể cần về mặt ý nghĩa nhưng không cần **toàn bộ độ chính xác**.

### 14.1. Ví dụ vị trí

- Mục đích tìm trung tâm gần một khu vực: có thể dùng thành phố/quận do người dùng nhập.
- Mục đích hiển thị tuyến đường trong lúc điều hướng: có thể cần tọa độ chính xác trong phiên, với điểm dừng và giới hạn riêng.
- Mục đích thống kê nhu cầu theo vùng: có thể đủ với số liệu tổng hợp theo khu vực.

Không tự cho rằng quận/thành phố luôn an toàn; **đặc điểm khu vực và dữ liệu kết hợp** vẫn có thể tạo nguy cơ suy luận.

### 14.2. Ví dụ tuổi

Một hệ thống chỉ cần biết cá nhân có đáp ứng ngưỡng tuổi cho chức năng nhất định hay không. Có thể xem phương án xác nhận điều kiện/nhóm tuổi hoặc dịch vụ xác minh phù hợp, thay vì luôn giữ ngày sinh chính xác, tùy yêu cầu pháp lý và mức tin cậy cần thiết.

### 14.3. Ví dụ thời gian

Nếu báo cáo chỉ cần biết **ngày** học viên hoàn thành bài, lưu timestamp chính xác đến mili giây có thể không cần. Ngược lại, việc xử lý giao dịch hoặc đồng bộ có thể cần thông tin thời gian chính xác; khi đó phải ghi lý do.

### 14.4. Tránh cross-context identifiers

Một ID chung dùng ở học tập, tiếp thị, sức khỏe và nhiều đối tác giúp liên kết dữ liệu rất dễ nhưng có thể tạo **hồ sơ xuyên mục đích** không cần. Cân nhắc **ID theo mục đích**, token hóa có kiểm soát và giới hạn việc đối chiếu giữa các hệ thống.

## 15. Pseudonymization, hashing, anonymization: không thay cho bỏ thu

### 15.1. Phân biệt chính xác

| Kỹ thuật | Ý nghĩa | Điều cần nhớ |
| --- | --- | --- |
| **Không thu** | Dữ liệu không được tạo/tiếp nhận | Thường là biện pháp mạnh nhất nếu không có mục đích cần |
| **Giảm độ chi tiết** | Dùng thông tin ít chính xác hơn | Vẫn có thể là dữ liệu cá nhân khi kết hợp |
| **Pseudonymization** | Thay định danh bằng mã, thông tin liên kết được bảo vệ riêng | Vẫn có thể là dữ liệu cá nhân |
| **Hashing** | Áp hàm băm lên dữ liệu | Email hash có thể vẫn đối chiếu hoặc bị đoán; không mặc nhiên vô danh |
| **Aggregation** | Tổng hợp thành thống kê | Nhóm nhỏ và khả năng truy vấn lặp vẫn có thể gây suy luận |
| **Anonymization hiệu quả** | Không còn nhận dạng hợp lý trong bối cảnh đánh giá | Cần đánh giá khả năng tái nhận dạng, không chỉ đổi tên trường |
| **Encryption** | Giữ bí mật khi lưu/truyền | Dữ liệu vẫn tồn tại, được xử lý và cần căn cứ |
| **Deletion** | Xử lý loại bỏ khi không còn cơ sở/mục đích phù hợp | Xóa sau không hợp thức hóa việc thu thừa trước đó |

### 15.2. Ví dụ hash email chưa đủ

Nếu cùng một email được hash bằng cùng thuật toán/thiết lập, mã có thể được dùng để liên kết sự kiện giữa nhiều nguồn. Với không gian đầu vào dễ đoán như email, người khác có thể thử đối chiếu. Không nên tuyên bố “mọi event đã ẩn danh vì có hash email”.

### 15.3. Đánh giá mức cần liên kết

Nếu mục tiêu chỉ là biết tổng số người học đã hoàn thành khóa, có thể thiết kế thống kê theo nhóm hoặc cơ chế chống đếm trùng giới hạn thời gian, **không bắt buộc giữ định danh người học trong kho analytics dài hạn**. Nếu cần nhận dạng cho chứng chỉ, hãy phân biệt **kho chứng chỉ nghiệp vụ** với **kho đo lường tổng hợp**.

## 16. Tổng hợp dữ liệu và xử lý cục bộ

**Edge/on-device processing** có thể giúp giảm dữ liệu truyền và lưu tại máy chủ.

Ví dụ một ứng dụng tính tỷ lệ hoàn thành bài trong phiên trên thiết bị và gửi sự kiện hoàn thành khi điều kiện được đáp ứng. Tổ chức không cần nhận mọi lần nhấn nút hoặc di chuyển chuột để tính kết quả đó.

Tuy nhiên:

- Dữ liệu thô vẫn có thể **được thu và lưu trên thiết bị**; nếu là dữ liệu cá nhân, cần đánh giá xử lý tại đó.
- Bộ đệm/queue offline có thể kéo dài thời gian tồn tại.
- Thiết bị dùng chung có thể làm lộ dữ liệu cục bộ nếu không bảo vệ.
- Cơ chế gửi kết quả phải tránh đưa thêm định danh/metadata không cần.
- Không dùng nhãn “xử lý cục bộ” để che việc SDK khác vẫn truyền dữ liệu cho nhà cung cấp.

### 16.1. Thống kê tổng hợp không phải lá chắn tuyệt đối

Báo cáo “trong nhóm có một người mắc một vấn đề sức khỏe” có thể tiết lộ thông tin dù không có tên. Khi xây bảng thống kê, cần đánh giá **kích thước nhóm, trường hiếm, truy vấn chồng lấn và khả năng so sánh kết quả qua thời gian**. Các kỹ thuật như ngưỡng công bố nhóm hoặc differential privacy có thể hữu ích trong một số trường hợp, nhưng phải được thiết kế và kiểm định; không tự gắn nhãn “bảo đảm vô danh”.

## 17. AI/ML: tối thiểu hóa từ tập huấn luyện đến đầu ra

Một hệ thống gợi ý bài học có thể yêu cầu thông tin về sở thích người học. Nhưng không có lý do mặc định để đưa toàn bộ hồ sơ tài chính, tình trạng sức khỏe, vị trí hoặc lịch sử hội thoại vào pipeline huấn luyện.

### 17.1. Mục đích trước đặc trưng (features)

| Câu hỏi của mô hình | Phương án dữ liệu | Trường cần tránh nếu không chứng minh được |
| --- | --- | --- |
| Gợi ý bài tiếp theo | Bài đã hoàn thành, chủ đề tự chọn | Vị trí GPS, hồ sơ y tế, danh bạ |
| Phát hiện lỗi phát video | Mã lỗi, version, loại thiết bị ở mức cần | Email, transcript chat, request body |
| Dự báo nhu cầu hỗ trợ học tập | Dữ liệu nghiệp vụ được đánh giá, tiêu chí phù hợp | Suy luận bệnh tật từ hành vi không đáng tin |
| Tìm nội dung câu hỏi liên quan | Văn bản truy vấn cần thiết của phiên | Toàn bộ lịch sử cá nhân nếu không cần |

### 17.2. Minimize pipeline, không chỉ bảng đầu vào

Kiểm tra từng giai đoạn:

~~~mermaid
flowchart LR
    A[Nguồn dữ liệu được phép] --> B[Chọn trường tối thiểu]
    B --> C[Tiền xử lý có giới hạn]
    C --> D[Feature store]
    D --> E[Training/inference]
    E --> F[Đầu ra và log]
    F --> G[Lưu giữ, quyền và xóa]
~~~

Các câu hỏi chính:

- Có cần **liên kết mô hình với cá nhân** hay chỉ dự đoán theo nhóm?
- Dữ liệu nào trong tập huấn luyện là dữ liệu cá nhân?
- Có tạo **embedding, nhãn sức khỏe hoặc suy luận nhạy cảm** không?
- Provider có quyền dùng dữ liệu cho mục đích riêng?
- Dữ liệu có xuất hiện trong prompt log, model evaluation, cache và benchmark?
- Khi cá nhân thực hiện quyền hoặc rút đồng ý theo điều kiện, có thể xác định dữ liệu/luồng liên quan không?
- Nếu kết quả AI ảnh hưởng đáng kể tới cá nhân, có nghĩa vụ minh bạch/đánh giá khác?

### 17.3. Tách dữ liệu chức năng khỏi dữ liệu huấn luyện

Người học dùng chatbot để hỏi bài không có nghĩa toàn bộ cuộc trò chuyện mặc nhiên cần được giữ lâu dài để huấn luyện model mới. **Trả lời yêu cầu hiện tại** và **cải thiện mô hình chung** có thể là hai mục đích khác nhau, cần đánh giá riêng.

### 17.4. Không hứa loại ảnh hưởng đã học một cách tuyệt đối

Khả năng loại dữ liệu khỏi dataset, embedding và mô hình đã huấn luyện là các bài toán khác nhau. Phải đánh giá theo thực tế và nghĩa vụ áp dụng. Cần thiết kế **lineage, quyền truy cập, phiên bản dữ liệu và quy trình hỗ trợ quyền** từ trước, thay vì đợi có yêu cầu mới phát hiện mô hình không có cách kiểm soát.

## 18. Giới hạn bên nhận: dữ liệu ít cũng phải chia sẻ đúng người

Một trường dữ liệu có thể cần cho chức năng nhưng **không cần cho tất cả bên nhận**.

Ví dụ email dùng để gửi thông báo khóa học không nên xuất hiện trong metric latency cho đội vận hành. Thông tin hỗ trợ tiếp cận một lớp học có thể chỉ cần chuyển thành hành động như **bật phụ đề**, không cần gửi chẩn đoán y tế cho mọi giảng viên.

### 18.1. Bảng chia sẻ theo mục đích

| Người nhận | Nhiệm vụ | Thông tin có thể cần | Không mặc định cần |
| --- | --- | --- | --- |
| Learning service | Lưu tiến độ | Account ref, lesson, checkpoint | Dữ liệu sức khỏe, marketing |
| Email processor | Gửi thư giao dịch | Địa chỉ liên hệ và nội dung cần gửi | Full học tập và profiling |
| Nhóm hỗ trợ | Xử lý yêu cầu cụ thể | Dữ liệu liên quan ticket theo quyền | Toàn bộ hồ sơ của mọi học viên |
| Analytics vendor | Thống kê đã đánh giá | Sự kiện/phân nhóm tối thiểu | Token, email, raw page text |
| Đội vận hành | Sửa lỗi kỹ thuật | Mã lỗi, trạng thái service | Hồ sơ đời tư |
| Giảng viên | Dạy và đánh giá | Thông tin học tập cần cho lớp | Lịch sử y tế hoặc quảng cáo |

### 18.2. Privacy by default gồm khả năng tiếp cận

GDPR Điều 25(2) nhấn mạnh không chỉ lượng dữ liệu mà còn **mức độ xử lý, thời gian và khả năng tiếp cận**. Một database chỉ có ba trường nhưng cấp quyền đọc cho toàn công ty vẫn không phải thiết kế mặc định tốt.

### 18.3. Hợp đồng không thay cấu hình

DPA hoặc hợp đồng có thể hạn chế mục đích của processor, nhưng phải kiểm tra **payload, API, log, vùng lưu, subprocessor và quyền thực tế**. Không thể dựa duy nhất vào câu “nhà cung cấp bảo đảm tuân thủ” để kết luận không chia sẻ thừa.

## 19. Retention-by-design: quyết định thời hạn trước khi tạo bảng

Một trường dữ liệu không nên tồn tại vô thời hạn chỉ vì kỹ sư chưa lập lịch xóa.

### 19.1. Thiết kế từ trước

Với từng tập dữ liệu:

1. Mục đích còn cần dữ liệu trong **khoảng nào**?
2. Có nghĩa vụ pháp luật hoặc yêu cầu an toàn cần giữ riêng không?
3. Khi người dùng kết thúc phiên, rút lựa chọn hoặc xóa tài khoản, điều gì thay đổi?
4. Dữ liệu nằm ở **database, queue, cache, log, warehouse, export, backup và vendor** nào?
5. TTL, lifecycle, purge job hoặc thao tác xóa nào thực thi?
6. Có kiểm soát tránh bản cũ được đưa trở lại sau **restore/replay**?
7. Có bằng chứng nào cho thấy lịch xóa hoạt động?

### 19.2. Phân biệt các mốc thời gian

| Khái niệm | Ví dụ |
| --- | --- |
| Thời lượng thu | Chỉ ghi tiến độ khi đang học |
| Tần suất thu | Checkpoint theo mốc cần thiết |
| Thời gian đồng bộ | Gửi khi có mạng trong giới hạn tạm hợp lý |
| Retention nghiệp vụ | Lưu tiến độ theo chính sách tài khoản |
| Retention log | Lưu sự kiện kỹ thuật theo chính sách vận hành |
| Retention backup | Hết hạn bản sao theo chu kỳ phục hồi |

Tăng chu kỳ đồng bộ không tự giảm số lần thu; xóa sau bảy ngày không tự biện minh việc thu từng giây; dừng thu không có nghĩa những bản ghi đã lưu đã bị xóa.

### 19.3. Không đặt một TTL cho mọi dữ liệu

Dữ liệu hóa đơn, sự kiện an toàn, tiến độ học, analytics và buffer tạm có **mục đích, căn cứ và thời hạn khác nhau**. Cần lịch theo từng mục đích/tập dữ liệu và ngoại lệ hợp lệ, thay vì một lựa chọn “giữ tất cả 5 năm cho chắc”.

## 20. Thiết kế cho quyền của chủ thể dữ liệu từ đầu

Một hệ thống ít dữ liệu hơn nhưng không thể tìm, giải thích hoặc xóa các bản sao cần thiết vẫn gặp khó khăn trong việc thực hiện quyền.

### 20.1. Các quyền có thể liên quan

- Quyền được thông tin/minh bạch.
- Quyền truy cập và nhận thông tin hoặc bản sao theo luật.
- Quyền chỉnh sửa dữ liệu sai.
- Quyền xóa trong những điều kiện áp dụng.
- Quyền hạn chế hoặc phản đối xử lý khi phù hợp.
- Quyền rút đồng ý nếu hoạt động dựa trên đồng ý.
- Quyền di chuyển dữ liệu và những quyền khác nếu luật quy định.

### 20.2. Data minimization hỗ trợ các quyền thế nào?

| Thiết kế tối thiểu | Lợi ích cho việc thực hiện quyền |
| --- | --- |
| Purpose ID cho từng luồng | Biết hoạt động nào phải dừng khi lựa chọn đổi |
| Data inventory với owner | Tìm dữ liệu cần truy cập/xóa |
| Không thu field không cần | Giảm dữ liệu phải quản lý và giải trình |
| Dữ liệu theo kho có retention riêng | Xóa/hạn chế theo mục đích chính xác hơn |
| Giới hạn bên nhận | Ít bên phải điều phối yêu cầu |
| Schema và nhãn rõ | Dễ trả dữ liệu dễ hiểu |
| Không nhét PII vào log thô | Giảm bản sao khó tìm/xóa |
| Linh hoạt theo subject/tenant | Giảm rủi ro gửi nhầm cho người khác |

### 20.3. Tránh hai cực đoan

**Không nên:** Không lưu bất kỳ thông tin liên kết nào đến mức không thể xác định hồ sơ của người yêu cầu hoặc đáp ứng nghĩa vụ hợp lệ.

**Cũng không nên:** Lưu một danh tính xuyên mọi hệ thống chỉ để DSAR tiện hơn, bất chấp mục đích và rủi ro liên kết.

Một kiến trúc phù hợp có **khả năng truy tìm dữ liệu theo định danh được bảo vệ**, với ranh giới mục đích, quyền hạn và thời hạn rõ.

## 21. Đồng ý và lựa chọn: tùy chọn phải thật sự tùy chọn

Nếu một hoạt động dựa trên đồng ý, Privacy by Design cần bảo đảm hệ thống có thể **không thu dữ liệu khi chưa đủ điều kiện**, và **dừng thu/xử lý tương lai** khi cá nhân rút trong phạm vi pháp luật.

### 21.1. Phân mục đích ngay trong kiến trúc

~~~text
learning_core: căn cứ và điều kiện riêng theo hoạt động
optional_marketing: lựa chọn/căn cứ riêng
optional_analytics: lựa chọn/căn cứ riêng
optional_recommendations: lựa chọn/căn cứ riêng
security_logging: mục đích/căn cứ/giới hạn riêng
~~~

Không dùng một cờ “consent_all=true” để điều khiển mọi luồng. Cần biết **mục đích, trạng thái, thời điểm, phạm vi, phiên bản thông báo và bên nhận**.

### 21.2. Khi rút một mục đích

- Dừng những điểm thu và xử lý phụ thuộc vào sự đồng ý bị rút.
- Điều phối SDK, queue, nhà cung cấp và tác vụ nền liên quan.
- Không xóa tùy tiện dữ liệu cốt lõi còn căn cứ độc lập.
- Xem dữ liệu đã thu cần xóa/hạn chế/lưu theo luật và ngoại lệ nào.
- Không tự bật lại tracking sau refresh/SDK update.
- Ghi nhận bằng chứng tối thiểu và không tiếp tục sử dụng trạng thái cũ.

Việc rút đồng ý **khác yêu cầu xóa**, và không tự làm hoạt động đã hợp pháp trước đó thành trái luật theo GDPR Điều 7(3). Tuy nhiên, nó không phải cớ để tiếp tục các hoạt động chỉ dựa trên sự đồng ý đã rút.

## 22. Dữ liệu nhạy cảm và nhóm người dễ bị tổn thương

Dữ liệu sức khỏe, sinh trắc, vị trí trong ngữ cảnh nhạy cảm, dữ liệu trẻ em hoặc suy luận về đặc điểm riêng tư có thể tạo hậu quả đáng kể dù chỉ thu một trường.

### 22.1. Hỏi “có thể không thu không?” trước câu hỏi “mã hóa thế nào?”

Ví dụ để hỗ trợ người học khiếm thính, hệ thống có thể cần một cài đặt **bật phụ đề/hỗ trợ giao tiếp**, không mặc nhiên cần hồ sơ y tế xác định chẩn đoán. Nếu xử lý dữ liệu sức khỏe thật sự cần, phải xác định **đúng mục đích, người nhận, quyền và điều kiện pháp lý bổ sung**.

### 22.2. Trẻ em

Không tự thu dữ liệu hành vi chi tiết của mọi trẻ để tạo hồ sơ dự đoán thành tích hoặc sức khỏe. Cần đánh giá độ tuổi, người đại diện theo luật, tính tự nguyện, minh bạch dễ hiểu và biện pháp bảo vệ tăng cường khi phù hợp. Tính năng cốt lõi nên hoạt động với dữ liệu tối thiểu, tránh ép lựa chọn tùy chọn.

### 22.3. Chống suy luận nhạy cảm từ dữ liệu có vẻ bình thường

Lịch sử truy cập bài viết, giờ hoạt động, nhóm từ khóa hoặc kết quả kiểm tra có thể được dùng để suy luận sức khỏe, hoàn cảnh cá nhân hoặc sở thích nhạy cảm. **Dữ liệu đầu vào ít trường không bảo đảm đầu ra ít nhạy cảm**. Phải xem cả nhãn, điểm, feature và quyết định sinh ra từ dữ liệu.

## 23. Quy trình phát triển tích hợp data minimization

Thay vì một buổi kiểm tra quyền riêng tư ngay trước phát hành, hãy đặt **điểm kiểm tra ở từng giai đoạn SDLC**.

~~~mermaid
flowchart LR
    A[Idea / business goal] --> B[Purpose & necessity review]
    B --> C[Data Need Card]
    C --> D[Architecture & data flow]
    D --> E[Schema / API / event contracts]
    E --> F[Build & tests]
    F --> G[Privacy/security review]
    G --> H[Release]
    H --> I[Telemetry, retention & change monitoring]
    I --> B
~~~

### 23.1. Discovery và định nghĩa sản phẩm

Đầu ra tối thiểu:

- Mục đích cụ thể và đối tượng liên quan.
- Câu hỏi/đầu ra mà dữ liệu phục vụ.
- Phương án không cần dữ liệu cá nhân hoặc ít dữ liệu hơn.
- Yêu cầu chất lượng tối thiểu.
- Rủi ro đáng chú ý, căn cứ/điều kiện cần đánh giá.

### 23.2. Thiết kế kiến trúc

Đầu ra:

- Sơ đồ dữ liệu từ **source → processing → storage → recipient → deletion**.
- Danh mục trường, độ chính xác, tần suất, thời lượng.
- Quyền mặc định và điểm kiểm tra lựa chọn.
- Retention, backup, export, bên nhận và điều kiện chuyển.

### 23.3. Implementation

Đầu ra:

- Strict schema và allowlists.
- Không log request body/secret mặc định.
- Cấu hình SDK hạn chế thu.
- Phân quyền theo vai trò/mục đích.
- TTL/lifecycle.
- API xử lý quyền và ngừng xử lý khi cần.

### 23.4. Testing và release

Đầu ra:

- Test phản ánh data contract, payload, độ chính xác, thời lượng và bên nhận.
- Security checks và các thử nghiệm từ chối field ngoài allowlist.
- Xác minh chính sách minh bạch khớp hệ thống.
- Kết quả sàng lọc PIA/DPIA.
- Reviewer/owner phê duyệt.

### 23.5. Vận hành

Đầu ra:

- Theo dõi field mới trong event và SDK update.
- Kiểm tra bản sao log, queue, export.
- Retention purge và deletion verification.
- Định kỳ xem trường hiện có **còn cần thiết** hay không.

## 24. Data contract: biến quyết định privacy thành ràng buộc máy

Data contract là thỏa thuận kỹ thuật về **trường nào được phép đi qua một ranh giới**. Để hỗ trợ Privacy by Design, contract nên chứa metadata về mục đích và quyền sở hữu.

~~~yaml
# Mẫu minh họa: cần điền kết luận và cấu hình thật trước sản xuất.
contract_id: learning_progress_v1
owner: learning_product_team
purpose: resume_from_last_meaningful_checkpoint
data_subjects:
  - authenticated_learner
allowed_fields:
  lesson_id:
    type: string
    required: true
    reason: identify_the_lesson
  checkpoint:
    type: number
    required: true
    reason: resume_playback
  updated_at:
    type: timestamp
    required: true
    reason: resolve_sync_conflict
forbidden_fields:
  - email
  - exact_location
  - health_notes
  - raw_page_text
  - authentication_token
collection:
  trigger: meaningful_progress_event
  frequency: justified_by_resume_accuracy_tests
  stop_condition: lesson_completed_or_session_closed
identifiers:
  account_reference: resolved_from_authenticated_backend_context
recipients:
  - approved_progress_service
retention:
  schedule: approved_purpose_specific_policy
  deletion: verified_in_primary_and_relevant_copies
legal:
  basis_and_conditions: documented_before_release
  transparency: mapped_to_current_notice
  rights: integrated_with_rights_request_workflow
review:
  triggers:
    - purpose_change
    - new_field
    - new_vendor
    - changed_retention
    - changed_tracking_frequency
~~~

Các giá trị như **documented_before_release** hoặc **approved_purpose_specific_policy** là điểm cần hoàn tất, **không phải** lời xác nhận tuân thủ nếu để nguyên.

### 24.1. Contract cần sống cùng code

Nếu pull request thêm field “full_name” vào event, CI hoặc quy trình review cần nhận ra contract chưa cho phép. Nếu vendor tự thêm trường ở SDK, phải có **kiểm thử luồng thực tế** vì static schema không chặn được mọi hoạt động ngoài backend.

## 25. Bảo vệ tại nguồn và lớp xử lý dữ liệu

Một kiến trúc tốt bố trí nhiều lớp, nhưng lớp sớm nhất thường có giá trị cao nhất.

| Lớp | Biện pháp | Giới hạn |
| --- | --- | --- |
| **UI/client** | Chỉ yêu cầu field cần, không tự track thừa | Client có thể bị sửa; backend phải kiểm tra |
| **API gateway** | Giới hạn payload, route, log | Có thể đã nhận dữ liệu thừa từ client |
| **Backend** | Allowlist, purpose gate, least privilege | Không kiểm soát SDK truyền trực tiếp ra vendor |
| **Collector** | Lọc trường, kiểm tra schema, sampling phù hợp | Dữ liệu đã đi qua mạng/buffer |
| **Data warehouse** | Phân vùng theo mục đích, giảm liên kết, TTL | Dữ liệu thô có thể tồn tại ở nguồn khác |
| **Vendor** | Chỉ dẫn, cấu hình, quyền, xóa | Phụ thuộc khả năng kiểm chứng |
| **Backup/export** | Lifecycle, mã hóa, hạn chế truy cập | Không thay thế việc loại field ngay từ đầu |

**Defense in depth không phải lời biện hộ cho việc thu thừa.** Bộ lọc hậu kỳ là lớp phụ khi phát sinh sai sót; quyết định cốt lõi phải nằm trước lúc dữ liệu được tạo hoặc truyền không cần thiết.

## 26. CI/CD và bài kiểm thử tự động cho data minimization

Để một nguyên tắc thực sự được áp dụng, cần chuyển nó thành **bất biến kiểm thử được**.

### 26.1. Invariants minh họa

~~~text
For every optional_analytics_event:
    purpose_conditions_satisfied == true
    event.fields subset_of approved_contract.fields
    event.has_no_secrets == true
    event.recipient in approved_recipients

For every progress_save_request:
    request.fields subset_of {"lesson_id", "checkpoint"}
    subject resolved_from_auth_context
    no_raw_request_payload_in_logs

For every privacy_disabled_session:
    optional_sdk_event_count == 0
    no_pending_optional_events_sent_after_stop

For every dataset:
    owner_exists
    purpose_exists
    retention_policy_exists
    rights_handling_exists
~~~

Đây là quy tắc mô tả. Một số bài kiểm thử như kiểm tra “không lộ bất kỳ PII nào” khó chứng minh tuyệt đối bằng regex; cần kết hợp **schema allowlist, phân tích tĩnh, test động, review và thử với dữ liệu giả lập**.

### 26.2. Các loại kiểm thử

1. **Schema tests:** gửi trường lạ qua API; backend từ chối hoặc loại bỏ theo thiết kế đã duyệt, không lưu/log.
2. **Payload tests:** quan sát JSON thực tới collector, vendor và log.
3. **Lifecycle tests:** app pause, offline, crash, đăng xuất và rút lựa chọn; hệ thống không tạo dữ liệu ngoài phạm vi.
4. **Retention tests:** bản ghi đến hạn được dọn theo chính sách, kể cả queue và các bản sao kiểm soát được.
5. **Access tests:** chỉ vai trò cần xem mới truy cập dữ liệu.
6. **Rights tests:** có thể truy cập, chỉnh sửa/xóa/hạn chế dữ liệu theo điều kiện.
7. **Vendor regression tests:** cập nhật SDK không bật auto-track, thêm trường hay đổi đích mà không phát hiện.
8. **AI tests:** prompt, feature và log không mang trường nhạy cảm ngoài mục đích.
9. **Re-identification review:** với dữ liệu tổng hợp/pseudonymized, kiểm tra nguy cơ liên kết theo bối cảnh.
10. **Quality tests:** giảm dữ liệu không làm tính năng quan trọng sai hoặc mất an toàn.

### 26.3. Test bằng dữ liệu giả lập

Không cần đưa dữ liệu người học thật vào môi trường QA để xem bộ lọc có nhận email hoặc token hay không. Hãy dùng **giá trị giả lập có cấu trúc** và mô phỏng các trường bị cấm trong payload, log, bản xuất.

### 26.4. Không tự tin tuyệt đối vào bộ dò PII

Bộ dò pattern có thể bắt được email hoặc số điện thoại, nhưng **không nhận ra mọi dữ liệu riêng tư, dữ liệu suy luận, khóa được mã hóa hoặc khả năng liên kết gián tiếp**. Một kết quả “DLP scan PASS” chỉ là bằng chứng cho phạm vi test đó, không phải xác nhận mọi hoạt động đã tối thiểu.

## 27. Khi nào phải sàng lọc PIA/DPIA?

**Privacy Impact Assessment (PIA)** và, trong những khuôn khổ áp dụng, **Data Protection Impact Assessment (DPIA)** giúp phân tích rủi ro đối với cá nhân trước khi triển khai các hoạt động có tác động cao. Data minimization là một nhóm biện pháp quan trọng, nhưng **không thay thế đánh giá tác động** khi luật/quy trình yêu cầu.

### 27.1. Dấu hiệu cần đánh giá kỹ

- Thu dữ liệu sức khỏe, sinh trắc hoặc nhóm đặc biệt/nhạy cảm.
- Theo dõi hành vi liên tục, vị trí chi tiết hoặc trên nhiều thiết bị.
- Xử lý dữ liệu trẻ em/người dễ bị tổn thương ở quy mô đáng kể.
- Profiling, dự đoán năng lực hoặc quyết định tự động ảnh hưởng lớn tới cá nhân.
- Kết hợp các bộ dữ liệu riêng thành hồ sơ sâu.
- Sử dụng dữ liệu trong hệ thống AI với khả năng suy luận nhạy cảm.
- Chia sẻ cho nhiều bên, chuyển quốc tế hoặc để nhà cung cấp xử lý mục đích riêng.
- Không thể dừng thu hoặc xóa dữ liệu do kiến trúc legacy.
- Tính năng có nguy cơ gây kỳ thị, loại trừ hoặc mất an toàn nếu thông tin lộ.

### 27.2. Ví dụ sổ rủi ro

| Hoạt động | Nguy cơ đối với cá nhân | Cách giảm từ thiết kế |
| --- | --- | --- |
| Thu full lịch sử click | Theo dõi hành vi chi tiết, suy luận thói quen | Chỉ ghi event có ý nghĩa; tổng hợp khi phù hợp |
| Thu GPS liên tục | Lộ lịch trình, nơi ở và địa điểm nhạy cảm | Chỉ thu theo yêu cầu, cho nhập khu vực |
| Gửi transcript cho AI ngoài phạm vi | Lộ nội dung riêng tư, dùng lại ngoài mục đích | Chỉ gửi đoạn cần, cấu hình vendor, kiểm soát log |
| Dùng một ID xuyên mọi nguồn | Liên kết hồ sơ sâu ngoài mục đích | ID theo mục đích và mapping có quyền |
| Để SDK tự auto-track | Thu trường không được duyệt | Chặn khởi tạo, allowlist, network tests |
| Thu thừa giấy tờ học viên | Rủi ro gian lận định danh | Chỉ xác minh mức cần, không giữ bản sao thừa |
| Không có TTL trên queue | Dữ liệu tạm tồn tại ngoài dự kiến | TTL, purge, giám sát dead-letter |
| Giữ dữ liệu AI đặc trưng vô hạn | Profiling lâu dài, khó thực hiện quyền | Feature retention và lineage |
| Gắn nhãn sức khỏe từ bài học | Suy luận không chính xác, kỳ thị | Không tạo nhãn nếu không chứng minh được mục đích/điều kiện |

Mỗi rủi ro cần xem **mức ảnh hưởng, khả năng xảy ra, đối tượng bị ảnh hưởng, biện pháp, rủi ro còn lại và thẩm quyền quyết định**. Không mặc định một dự án đã có bản PIA tức là mọi trường dữ liệu đều hợp lệ.

## 28. Tình huống tổng hợp: nền tảng EduJourney thiết kế lại từ đầu

### 28.1. Yêu cầu sản phẩm

**EduJourney** là nền tảng học trực tuyến giả định, có các chức năng:

1. Đăng ký và đăng nhập.
2. Lưu tiến độ video.
3. Ghi nhận hoàn thành bài và cấp chứng chỉ.
4. Đề xuất bài kế tiếp.
5. Đo lỗi và hiệu năng.
6. Gửi bản tin khóa học tùy chọn.
7. Cho người học tìm trung tâm thực hành gần nhất.

Đội kỹ thuật dự kiến cài một analytics SDK mặc định, lưu timestamp từng giây, luôn bật GPS khi người dùng mở ứng dụng, gửi toàn bộ hồ sơ người học qua mỗi API và giữ raw event trong data lake lâu dài “để nghiên cứu tương lai”.

### 28.2. Phân tách mục đích

| Chức năng | Đầu ra cần thiết | Thiết kế ít dữ liệu hơn |
| --- | --- | --- |
| Đăng nhập | Truy cập đúng tài khoản | Chỉ dữ liệu cần cho cơ chế xác thực và phục hồi |
| Lưu tiến độ | Tiếp tục từ checkpoint gần nhất | Mã bài, checkpoint, thời điểm đồng bộ cần |
| Hoàn thành/chứng chỉ | Xác định điều kiện đạt và xuất chứng chỉ | Trạng thái hoàn thành; tên pháp lý chỉ nếu cần cho chứng chỉ |
| Gợi ý bài | Đề xuất nội dung phù hợp | Bài hoàn thành hoặc chủ đề tự chọn theo mục đích đã đánh giá |
| Hiệu năng | Tìm lỗi chậm, timeout | Mã lỗi, route chuẩn, histogram theo service |
| Bản tin | Gửi thư tới người đã đủ điều kiện | Email và trạng thái lựa chọn theo mục đích |
| Tìm địa điểm | Trả danh sách gần khu vực | Nhập khu vực hoặc vị trí chỉ khi người dùng yêu cầu |

### 28.3. Sơ đồ dữ liệu sau khi tối thiểu hóa

~~~mermaid
flowchart TD
    USER[Người học] --> APP[Web/mobile]
    APP --> ACC[(Account: thông tin cần thiết)]
    APP --> PROG[Checkpoint theo sự kiện]
    PROG --> STORE[(Kho tiến độ)]
    APP -->|Lựa chọn hợp lệ| REC[Đề xuất bài theo dữ liệu giới hạn]
    APP -->|Yêu cầu tìm gần tôi| GEO[Vị trí phiên ngắn hoặc khu vực nhập tay]
    APP -->|Khi xảy ra lỗi| LOG[Log kỹ thuật đã giới hạn]
    APP -->|Bản tin theo điều kiện| MAIL[Email processor]
    STORE --> RIGHTS[Luồng quyền và lịch lưu]
    ACC --> RIGHTS
    REC --> RIGHTS
    LOG --> RIGHTS
    MAIL --> RIGHTS
~~~

### 28.4. Điều kiện dừng và chia sẻ

- GPS chỉ được lấy theo tình huống phù hợp và dừng khi không còn nhu cầu.
- Analytics tùy chọn không khởi chạy khi chưa đủ điều kiện xử lý.
- API tiến độ không truyền hồ sơ sức khỏe, email hoặc nhãn tiếp thị.
- Log lỗi không chứa token, full URL nhạy cảm hoặc raw body.
- Email provider chỉ nhận dữ liệu cần gửi thông tin.
- Pipeline gợi ý không tự động nhận toàn bộ lịch sử chat và tương tác.
- Dữ liệu thô không cần cho mục đích đã xác định không được đẩy vào data lake “cho tương lai”.
- Mỗi kho và nhà cung cấp có thời hạn, quyền, cơ chế xóa và hướng xử lý yêu cầu quyền phù hợp.

### 28.5. Bảng trước/sau

| Chiều | Thiết kế ban đầu | Thiết kế lại |
| --- | --- | --- |
| Đăng ký | Hỏi nhiều trường cho mọi tính năng | Chỉ trường cốt lõi, thu thêm đúng lúc |
| Tiến độ | Ghi mỗi giây và mọi thao tác | Checkpoint theo nhu cầu có kiểm thử |
| Vị trí | GPS liên tục | Nhập khu vực hoặc one-shot khi chọn |
| Analytics | Auto-track mọi sự kiện | Chỉ event/nhóm được đánh giá và đủ điều kiện |
| Logging | Full request body | Error code, route chuẩn, request reference |
| Gợi ý AI | Toàn bộ hồ sơ cá nhân | Feature tối thiểu, giới hạn mục đích |
| Retention | Mặc định giữ lâu dài | Lịch riêng cho từng mục đích/kho |
| Chia sẻ | Đẩy raw payload tới nhiều vendor | Recipient allowlist và payload theo nhiệm vụ |
| Quyền | Khó xác định dữ liệu nằm đâu | Inventory, owner và khả năng tìm/xóa có kiểm soát |

### 28.6. Kiểm thử để không làm hỏng sản phẩm

- Khi ứng dụng crash, tiến độ còn khôi phục được ở mức người dùng chấp nhận.
- Đồng bộ hai thiết bị không gây ghi sai mốc.
- Không có event ngoài data contract trong SDK/APM.
- Vị trí không được thu khi chỉ mở trang chủ.
- Khi tắt gợi ý, pipeline tương ứng dừng theo điều kiện.
- Nhà cung cấp chỉ nhận những trường được phê duyệt.
- Log vẫn đủ để điều tra lỗi nghiêm trọng mà không ghi secret.
- Dữ liệu đến hạn được xử lý ở kho chính, queue, export và bản sao theo chính sách.
- Một yêu cầu truy cập/xóa có thể tìm đúng dữ liệu liên quan mà không lộ hồ sơ người khác.

## 29. Đánh đổi giữa tối thiểu hóa và chất lượng chức năng

### 29.1. Không hy sinh yêu cầu nghiệp vụ cốt lõi một cách mù quáng

Ví dụ checkpoint quá thưa có thể làm người học mất nhiều tiến độ khi mạng lỗi. Cách phù hợp là **định nghĩa mức mất tiến độ tối đa được chấp nhận**, kiểm tra trạng thái pause/crash/offline và chọn các sự kiện hoặc chu kỳ ít dữ liệu nhất vẫn đạt yêu cầu.

### 29.2. Không đánh đồng “dữ liệu hữu ích” với “dữ liệu cần thiết”

Một trường có thể mang lại insight thống kê nhưng vẫn không cần để hoàn thành mục đích cốt lõi. Hãy xác định liệu insight đó là **mục đích riêng**, có căn cứ/điều kiện tương ứng, giải pháp ít xâm nhập và giới hạn người nhận hay không.

### 29.3. Nghĩa vụ bảo mật và lưu giữ

Một số thông tin cần thiết cho chống gian lận, điều tra xâm nhập hoặc nghĩa vụ pháp lý. Cách xử lý là **xác định tập sự kiện thiết yếu và lịch lưu riêng**, tránh dùng nghĩa vụ đó để biện minh thu toàn bộ dữ liệu của mọi chức năng.

### 29.4. Dữ liệu cần cho một thời điểm không có nghĩa cần cho mãi mãi

Ví dụ tọa độ có thể giúp người dùng tìm trung tâm ngay bây giờ; sau khi hiển thị kết quả, hệ thống thường không có lý do tự động giữ lịch sử tọa độ cho tiếp thị. Cần thiết kế điểm kết thúc và xóa dữ liệu tạm.

### 29.5. Có thể phải thay đổi kiến trúc thay vì chỉ bỏ một field

Nếu mô hình phân tích cần ID người học chỉ vì pipeline cũ không hỗ trợ aggregate đúng cách, giải pháp có thể là **thay mô hình tổng hợp**, không phải tiếp tục thu ID và gọi đó là “bắt buộc kỹ thuật”. Sự cần thiết phải xét phương án triển khai hợp lý, không chỉ giới hạn của code hiện tại.

## 30. Mẫu hồ sơ quyết định giữ hoặc bỏ dữ liệu

~~~yaml
# Mẫu học tập; cập nhật bằng kết luận thực tế trước khi vận hành.
decision_id: privacy-data-need-example
feature: resume_video
owner: learning_team
purpose: resume_last_checkpoint
proposed_data: exact_playback_position
question: is_exact_second_level_precision_required
alternatives:
  - chapter_checkpoint
  - periodic_checkpoint
  - checkpoint_on_pause_or_navigation
test_criteria:
  - acceptable_progress_loss_after_crash
  - accuracy_across_devices
  - offline_sync_reliability
decision: use_lowest_precision_meeting_validated_requirement
legal_basis_and_conditions: assessed_separately
collection_start: active_playback
collection_stop: lesson_completed_or_session_ended
recipients:
  - approved_progress_service
retention_policy: purpose_specific_reviewed_schedule
rights_and_deletion: integrated_in_data_inventory
residual_risk: documented_after_tests
approved_by: assigned_product_privacy_owner
revisit_when:
  - feature_or_purpose_changes
  - new_vendor_is_added
  - user_group_or_risk_changes
  - precision_or_frequency_increases
~~~

**Điểm quan trọng:** Một giá trị như “assessed_separately” không phải là bằng chứng đã duyệt. Hồ sơ sản xuất cần dẫn đến kết luận, tài liệu đánh giá và điều kiện được phê duyệt.

## 31. Chỉ số đo hiệu quả tối thiểu hóa

Chỉ số nên chứng minh giảm dữ liệu **và** giữ chất lượng sản phẩm.

| Chỉ số | Điều cần hiểu | Cảnh báo |
| --- | --- | --- |
| Số field cá nhân mỗi payload | Trường nào thực sự đi qua hệ thống | Không đánh đồng mọi trường về mức nhạy cảm |
| Tỷ lệ event ngoài contract | Phát hiện thu ngoài thiết kế | Cần cảnh báo và xử lý tại nguồn |
| Số sự kiện trên phiên hoạt động | Đánh giá tần suất | Chuẩn hóa theo thời lượng/nhiệm vụ |
| Thời gian thu sensor/SDK | Đánh giá thu trong nền | Không suy ra chỉ từ cấu hình |
| Tỷ lệ event có ID cá nhân | Đánh giá khả năng liên kết | ID gián tiếp cũng cần xem |
| Số bên nhận mỗi mục đích | Phạm vi chia sẻ | Xem cả direct-to-vendor và subprocessor |
| Dữ liệu tạm quá hạn | Khả năng thực thi retention | Đo cả queue và dead-letter |
| Tỷ lệ thực hiện quyền thành công | Khả năng truy cập/xóa/hạn chế | Không để giảm dữ liệu làm cản quyền |
| Mức mất tiến độ sau crash | Chất lượng chức năng | Thu quá thưa có thể gây lỗi |
| Tỷ lệ phát hiện lỗi bảo mật | Chất lượng quan sát thiết yếu | Không vô hiệu hóa logging cần thiết |
| Số thay đổi SDK chưa review | Nguy cơ data creep | Cần quy trình kiểm soát phiên bản |
| Tỷ lệ trường được duyệt có lý do | Chất lượng hồ sơ quyết định | Hồ sơ đẹp chưa chắc payload đúng |

Dùng số liệu tổng hợp và dữ liệu giả lập khi có thể; không tạo một luồng **tracking hành vi mới quá mức chỉ để đo hiệu quả privacy**.

## 32. Checklist review trước khi phát hành

### A. Mục đích và nhu cầu

- [ ] Mỗi hoạt động xử lý có mục đích cụ thể và owner.
- [ ] Đã xác định đầu ra/quyết định sản phẩm thật sự cần.
- [ ] Đã đánh giá phương án **không thu** hoặc dùng dữ liệu ít hơn.
- [ ] Có lý do cho từng trường và độ chính xác.
- [ ] Đã xem tần suất, thời lượng, nhóm người được thu và mức liên kết.
- [ ] Căn cứ/điều kiện theo luật áp dụng đã được đánh giá riêng.
- [ ] Không gộp mục đích marketing/AI/analytics vào dịch vụ cốt lõi thiếu phân biệt.

### B. Thiết kế và triển khai

- [ ] Biểu mẫu chỉ hỏi dữ liệu khi cần; trường tùy chọn rõ.
- [ ] API dùng strict schema/allowlist và không nhận toàn bộ user object.
- [ ] Database không có cột/ghi chú tự do vượt nhu cầu.
- [ ] Event/telemetry không tự ghi token, body hoặc user ID ở metric khi không cần.
- [ ] SDK, session replay, auto-track và vendor payload được kiểm soát.
- [ ] Data flow bao gồm cache, queue, logs, warehouse, backup và nhà cung cấp.
- [ ] Truy cập mặc định được giới hạn đúng vai trò và mục đích.
- [ ] Dữ liệu dẫn xuất, AI feature và output cũng được đánh giá.
- [ ] Các bộ đệm, tác vụ nền và sensor có điều kiện dừng.
- [ ] Lịch retention/xóa được thiết kế từ đầu cho từng tập.

### C. Quyền và minh bạch

- [ ] Thông báo đúng các loại dữ liệu thực tế thu, mục đích, bên nhận và thời hạn.
- [ ] Có cơ chế thực thi lựa chọn đồng ý/không đồng ý và rút lại khi áp dụng.
- [ ] Có cơ chế tìm dữ liệu theo chủ thể và tenant để thực hiện quyền.
- [ ] Không tạo ID xuyên mọi nguồn ngoài mục đích cần.
- [ ] Có cơ chế xóa/hạn chế và quản lý ngoại lệ hợp lệ.
- [ ] Nhà cung cấp có nghĩa vụ và khả năng hỗ trợ thực hiện quyền.

### D. Kiểm thử và quản trị

- [ ] Có data contract với field owner và lý do.
- [ ] CI phát hiện schema hoặc event mới ngoài allowlist.
- [ ] Đã thử network payload, không chỉ đọc cấu hình SDK.
- [ ] Có test offline, background, crash, rút lựa chọn và retention.
- [ ] Đã kiểm thử chất lượng tính năng sau khi giảm dữ liệu.
- [ ] Đã sàng lọc PIA/DPIA và xử lý rủi ro còn lại.
- [ ] Có tài liệu quyết định, owner và điều kiện đánh giá lại.
- [ ] Đã xác minh không có bản sao không kiểm soát ở logs/export/backups.

## 33. Những hiểu lầm phổ biến

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Thu trước để sau này có thể cần là hợp lý.” | Cần mục đích và tính cần thiết cụ thể tại thời điểm xử lý. |
| “Tối thiểu hóa chỉ là giảm số cột.” | Còn có độ chi tiết, tần suất, thời lượng, nhóm đối tượng, linkage, bên nhận và retention. |
| “Mã hóa mọi thứ là đã tối thiểu.” | Mã hóa bảo mật dữ liệu còn tồn tại; không làm dữ liệu thừa trở thành cần. |
| “Hash email là vô danh.” | Hash vẫn có thể liên kết/đối chiếu và là dữ liệu cá nhân. |
| “Chỉ gửi một lần mỗi giờ là chỉ thu một lần mỗi giờ.” | Thiết bị có thể tạo và giữ mọi bản ghi rồi gửi theo lô. |
| “Có quyền đồng ý nên được thu bất kỳ trường nào.” | Đồng ý không thay yêu cầu cần thiết, mục đích và các điều kiện khác. |
| “Thu dữ liệu cho bảo mật thì không cần giới hạn.” | Cần xác định sự kiện thiết yếu, trường, quyền và retention. |
| “Vendor có DPA nên không phải xem payload.” | Phải kiểm tra thu, chia sẻ và sử dụng thực tế. |
| “Đã tắt SDK trong giao diện thì không còn data flow.” | SDK/queue/background task vẫn có thể tiếp tục; phải kiểm thử. |
| “Dữ liệu thô xóa sau một tuần nên thu hết được.” | Việc thu vẫn cần mục đích, căn cứ và giới hạn ngay từ đầu. |
| “Dữ liệu AI dẫn xuất không cần kiểm tra privacy.” | Điểm/nhãn/embedding có thể là dữ liệu cá nhân hoặc tiết lộ thông tin nhạy cảm. |
| “Không có user ID là không thể nhận dạng.” | Có thể tái liên kết bằng IP, dấu thiết bị, timestamp hoặc dữ liệu kết hợp. |
| “Chỉ có số liệu tổng hợp là chắc chắn an toàn.” | Nhóm nhỏ hoặc truy vấn chồng lấn có thể làm lộ thông tin. |
| “Tối thiểu hóa nghĩa là xóa cả log xác thực.” | Không được làm suy giảm an toàn hoặc nghĩa vụ thiết yếu một cách cơ học. |
| “Privacy by Design chỉ làm lúc đầu dự án.” | Cần review lại khi thêm field, SDK, vendor, AI, mục đích hoặc thay retention. |
| “Trường không được frontend gửi thì backend không bao giờ thấy.” | SDK, log, headers và request khác có thể tạo dữ liệu. |
| “Một bảng decision đã điền nghĩa là tuân thủ.” | Phải kiểm thử luồng dữ liệu và có bằng chứng về thực thi. |
| “Đặt TTL là dữ liệu tự biến mất ở mọi nơi.” | Queue, export, backup, vendor và job retry phải được quản trị riêng. |

## 34. Câu hỏi tự kiểm tra

**Câu 1.** Một dịch vụ chỉ cần biết người dùng đủ 18 tuổi nhưng biểu mẫu yêu cầu ngày, tháng, năm sinh và lưu vô thời hạn. Điểm nào cần xem xét?

**Gợi ý:** Kiểm tra liệu có thể dùng kết quả đáp ứng ngưỡng tuổi, nhóm tuổi hoặc xác minh có giới hạn thay ngày sinh chính xác, đồng thời xem căn cứ, chất lượng xác minh và retention theo luật áp dụng.

**Câu 2.** Đội kỹ thuật hash email trước khi gửi vào analytics. Như vậy dữ liệu đã vô danh chắc chắn chưa?

**Gợi ý:** Chưa. Hash có thể dùng để đối chiếu hoặc liên kết; nên hỏi có cần ID không, có thể tổng hợp thay không và nguy cơ tái nhận dạng.

**Câu 3.** Ứng dụng thu vị trí mỗi giây nhưng upload một lần mỗi mười phút. Đã giảm tần suất thu chưa?

**Gợi ý:** Chưa. Nó giảm số lần truyền; dữ liệu vẫn được tạo và giữ trên thiết bị.

**Câu 4.** Nếu hệ thống lưu tiến độ video, có cần ghi mọi lần di chuyển chuột không?

**Gợi ý:** Không mặc định. Xem checkpoint theo sự kiện, chu kỳ được kiểm thử và điều kiện dừng phiên.

**Câu 5.** Một API chấp nhận thêm trường health_note dù không dùng trong nghiệp vụ. Vì sao vẫn có rủi ro?

**Gợi ý:** Dữ liệu có thể đi qua gateway, log, buffer và storage; phải giới hạn schema/allowlist và không thu tại nguồn.

**Câu 6.** Một metric theo độ trễ API gắn email từng người để tiện debug. Có phương án ít dữ liệu hơn không?

**Gợi ý:** Histogram theo service/route, lỗi theo request ID kiểm soát và log tối thiểu; giữ định danh chỉ khi thật sự cần cho mục đích riêng.

**Câu 7.** Tại sao retention và data minimization khác nhau?

**Gợi ý:** Tối thiểu hóa xem dữ liệu nào/bấy nhiêu là cần ngay từ thu; retention xem dữ liệu đã tạo tồn tại bao lâu. Cần cả hai.

**Câu 8.** Một mô hình gợi ý học tập muốn dùng cả lịch sử khám sức khỏe của người học. Cần xem điều gì trước khi thêm feature?

**Gợi ý:** Chứng minh mục đích và sự cần thiết, điều kiện dữ liệu nhạy cảm, phương án ít dữ liệu, hậu quả suy luận, quyền và PIA/DPIA khi áp dụng; không dùng chỉ vì có sẵn.

**Câu 9.** Một SDK nâng cấp phiên bản và tự bật session replay. Tại sao data contract backend chưa đủ?

**Gợi ý:** SDK có thể gửi trực tiếp từ client tới vendor; cần kiểm thử payload và kiểm soát thay đổi nhà cung cấp.

**Câu 10.** Nếu xóa user ID khỏi event nhưng event chứa vị trí, timestamp chính xác và ID thiết bị, đã tối thiểu hóa đủ chưa?

**Gợi ý:** Chưa thể kết luận. Các trường khác có thể vẫn nhận dạng/liên kết; phải đánh giá toàn bộ rủi ro và tính cần thiết.

**Câu 11.** Vì sao quá ít dữ liệu cũng có thể là vấn đề?

**Gợi ý:** Nếu thiếu sự kiện quan trọng để bảo vệ tài khoản hoặc mất tiến độ khi crash, chức năng có thể sai/mất an toàn. Cần lượng tối thiểu đáp ứng mục đích hợp lệ, không giảm vô điều kiện.

**Câu 12.** Một thiết kế thu dữ liệu ít, nhưng toàn bộ nhân viên đều đọc được. Có phù hợp data protection by default không?

**Gợi ý:** Chưa. Mặc định còn liên quan mức độ xử lý, thời gian lưu và khả năng tiếp cận dữ liệu.

## 35. Bài tập tình huống: thiết kế một chức năng từ dữ liệu tối thiểu

**Bối cảnh:** Nhóm sản phẩm của **LearnFlow** chuẩn bị xây tính năng “Lộ trình học cá nhân và trung tâm thực hành gần nhất”. Đề xuất ban đầu gồm:

- Hỏi họ tên pháp lý, ngày sinh, địa chỉ cư trú, nghề nghiệp và thông tin sức khỏe ngay khi tạo tài khoản.
- Bật GPS định kỳ trong suốt thời gian ứng dụng mở.
- Ghi mọi click, scroll, vị trí phát video và nội dung câu hỏi vào analytics SDK.
- Truyền toàn bộ hồ sơ người học cho hệ thống gợi ý AI.
- Lưu raw event vào warehouse không có lịch xóa rõ ràng.
- Gửi mọi dữ liệu đến một bên cung cấp AI và một dịch vụ email marketing.
- Chỉ có nút “Tôi đồng ý với tất cả”; không có lựa chọn riêng.
- Chưa biết cách thực hiện yêu cầu truy cập, xóa hoặc rút đồng ý.

### Nhiệm vụ

1. **Tách mục đích**: tạo tài khoản, lưu tiến độ, gợi ý học tập, tìm trung tâm, marketing, an toàn và vận hành.
2. **Đầu ra tối thiểu**: viết điều gì mỗi chức năng thật sự cần biết để hoạt động.
3. **Field review**: đánh dấu trường REQUIRED/OPTIONAL/DERIVED/NOT_NEEDED và chứng minh từng quyết định.
4. **Alternatives**: tìm ít nhất ba cách không thu hoặc thu ít hơn, ví dụ nhập khu vực, chủ đề tự chọn, event completion thay clickstream.
5. **Data flow**: vẽ sơ đồ từ web/mobile qua API, SDK, AI, email, log, warehouse, backup và nhà cung cấp.
6. **Temporal minimization**: quy định tần suất, thời lượng, sự kiện bắt đầu/dừng cho GPS và analytics.
7. **Access and sharing**: lập ma trận người nhận theo mục đích và trường thật sự cần.
8. **Data contract**: viết schema minh họa cho API lưu tiến độ và sự kiện hoàn thành bài, cấm các trường không liên quan.
9. **AI**: chọn feature tối thiểu, xem liệu cần account-level profiling hay có thể dùng chủ đề tự chọn.
10. **Rights and choices**: mô tả khi người học tắt gợi ý/marketing, hệ thống dừng gì và dữ liệu cũ được đánh giá ra sao.
11. **Retention/deletion**: ghi lịch/tiêu chí cho mỗi tập, queue, log, bản xuất và nhà cung cấp.
12. **Risk assessment**: nêu ít nhất năm rủi ro đối với người học và phương án giảm; sàng lọc PIA/DPIA.
13. **Validation**: đề xuất ít nhất mười bài test và ba chỉ số trước/sau, gồm chất lượng tiến độ và dữ liệu ngoài contract.
14. **Governance**: xác định owner, reviewer và điều kiện kích hoạt đánh giá lại khi thêm field hoặc vendor.

### Tiêu chí đạt

Bản thiết kế không chỉ giảm một vài trường trong form. Nó phải cho thấy **mọi dữ liệu cá nhân có một mục đích, lý do cần, giới hạn chính xác/tần suất/thời lượng, nơi nhận, lịch lưu, quyền và cách kiểm chứng**. Những trường không thể chứng minh nhu cầu phải được bỏ hoặc thay bằng phương án ít dữ liệu hơn. Các trường cần để bảo đảm chức năng và an toàn phải được giữ ở **mức tối thiểu đủ dùng**, không tùy tiện xóa làm hỏng dịch vụ.

## 36. Ghi nhớ

**Thiết kế dữ liệu tối thiểu ngay từ đầu** nghĩa là biến câu hỏi “có thực sự cần dữ liệu này để đạt mục đích đã xác định không?” thành một **bước bắt buộc của việc xây sản phẩm**. Nguyên tắc phải tác động đến biểu mẫu, API, database, event, telemetry, SDK, AI, chia sẻ, quyền truy cập và retention, chứ không chỉ tới privacy notice.

Thực hành hiệu quả bắt đầu bằng **mục đích rõ → đầu ra cần thiết → trường dữ liệu tối thiểu → phương án ít xâm nhập → data contract và privacy defaults → kiểm thử luồng thực tế → quản trị vòng đời và quyền**. Tối thiểu hóa không thay thế căn cứ pháp lý, an toàn hay minh bạch; nó giúp những nguyên tắc đó dễ thực thi hơn. **Dữ liệu không cần thiết tốt nhất là dữ liệu không được thu hoặc tạo ra ngay từ đầu.**
