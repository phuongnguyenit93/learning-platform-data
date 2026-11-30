# Minh bạch về mô hình và phân tích

> **Chương:** Minh bạch và giải thích  
> **Phạm vi module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, tối thiểu hóa dữ liệu, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu, kiểm soát chia sẻ/lưu giữ/xóa và đánh giá tác động. Bài này đi sâu vào hoạt động **phân tích dữ liệu, mô hình dự đoán, gợi ý và ra quyết định dựa trên dữ liệu**.

## Mục tiêu học tập

Hoàn thành bài học, người học có thể:

1. Phân biệt **minh bạch dữ liệu**, **minh bạch mô hình**, **khả năng giải thích** và **khả năng phản hồi/kiểm tra lại kết quả** trong hệ thống phân tích và học máy.
2. Lập bản đồ một chuỗi xử lý từ **nguồn dữ liệu → đặc trưng → tập huấn luyện → mô hình → dự đoán → hành động → log và lưu giữ**, gồm những bản sao và bên nhận không hiển thị trên giao diện.
3. Xác định nội dung cần giải thích cho **người có dữ liệu, đội vận hành, người sử dụng kết quả, nhóm kiểm toán** ở mức chi tiết thích hợp.
4. Nhận biết giới hạn của giải thích thuật toán: tương quan không đồng nghĩa nhân quả; độ quan trọng của đặc trưng không tự chứng minh nguyên nhân hoặc tính công bằng.
5. Thiết kế hoạt động công khai, giải thích và kênh sửa sai phù hợp với tác động lên cá nhân; đánh giá các mục đích sử dụng tiếp dữ liệu, quyền truy cập, thời hạn lưu và quyền liên quan.
6. Xây dựng một **model/data card** tối thiểu, bộ câu hỏi đánh giá tác động quyền riêng tư và kế hoạch kiểm thử tính đúng đắn của thông tin công bố.

## 1. Tình huống: vì sao người học nhận một nhãn “có nguy cơ bỏ học”?

Một nền tảng học trực tuyến dùng lịch sử hoàn thành bài, khoảng thời gian không hoạt động và kết quả bài luyện tập để ước tính khả năng người học cần hỗ trợ. Hệ thống hiển thị cho giảng viên nhãn **“nên liên hệ sớm”**.

Nhóm dữ liệu nói: “Mô hình có độ chính xác 85%”. Nhóm sản phẩm viết: “Hệ thống dùng AI để mang đến trải nghiệm tốt nhất”. Nhưng người học không biết:

- Dữ liệu về mình được dùng từ những nguồn nào? Có bao gồm giờ truy cập, thiết bị hoặc lịch sử tìm kiếm không?
- Nhãn là **dự đoán chưa chắc chắn** hay kết luận về năng lực, thái độ?
- Ai nhìn thấy nhãn: chỉ người học, giảng viên phụ trách hay cả bộ phận tuyển sinh?
- Kết quả có ảnh hưởng đến học phí, cơ hội tham gia lớp, cách giảng viên đối xử hay chỉ giúp đề xuất hỗ trợ?
- Nếu dữ liệu bị sai hoặc người học nghỉ vì lý do hợp lý, họ có thể giải thích và yêu cầu xem xét lại không?
- Bao lâu hệ thống tính lại nhãn, và nhãn cũ tồn tại ở đâu?

Thông tin **“chúng tôi dùng AI”** không trả lời những câu hỏi này. Minh bạch về mô hình và phân tích là giúp cá nhân hiểu **hoạt động xử lý và tác động có thể có**, không chỉ tiết lộ tên thuật toán.

## 2. Phân biệt các khái niệm nền tảng

### 2.1. Analytics, mô hình và suy luận

**Phân tích dữ liệu (analytics)** bao gồm những phương pháp tổng hợp, thống kê hoặc tính chỉ số để hiểu một hoạt động. Ví dụ: tỷ lệ hoàn thành bài theo khóa học.

**Mô hình (model)** là cấu trúc hoặc quy tắc tính toán từ dữ liệu đầu vào ra kết quả, như điểm, nhóm, dự đoán hoặc đề xuất. Mô hình có thể dựa trên quy tắc đơn giản, thống kê hoặc học máy; không phải mọi phân tích đều là AI.

**Dữ liệu suy luận/dẫn xuất** là dữ liệu được tạo ra từ dữ liệu nguồn, ví dụ điểm dự đoán cần hỗ trợ, phân nhóm sở thích hoặc kết quả gợi ý. Nếu có thể gắn hoặc liên kết đến một cá nhân, kết quả này vẫn có thể là **dữ liệu cá nhân** trong bối cảnh áp dụng.

### 2.2. Minh bạch và giải thích không phải một việc

| Khía cạnh | Câu hỏi phải trả lời | Ví dụ trong nền tảng học |
| --- | --- | --- |
| **Minh bạch về xử lý dữ liệu** | Thu gì, lấy từ đâu, vì sao, bên nhận nào, giữ bao lâu? | Lịch sử bài hoàn thành dùng để gợi ý bài ôn tập |
| **Minh bạch về hệ thống/mô hình** | Có mô hình không, thực hiện nhiệm vụ nào, ai quản trị, hoạt động ở khâu nào? | Hệ thống tính điểm hỗ trợ học viên mỗi tuần |
| **Giải thích kết quả** | Những yếu tố nào có liên quan đến kết quả cụ thể, và giới hạn của cách giải thích là gì? | “Gợi ý bài cơ bản vì các bài tiền đề chưa hoàn thành” |
| **Khả năng kiểm tra và phản hồi** | Có thể tìm hiểu, sửa dữ liệu sai, đặt câu hỏi, yêu cầu xem xét lại ở đâu? | Gửi yêu cầu kiểm tra tiến độ đã ghi nhận |
| **Trách nhiệm giải trình** | Ai sở hữu, ai xác minh, có biện pháp kiểm soát và bằng chứng gì? | Nhóm sản phẩm chịu trách nhiệm nội dung; nhóm ML theo dõi hiệu năng |

Một trang thông báo có thể mô tả đúng việc dùng mô hình nhưng vẫn thiếu kênh phản hồi khi kết quả sai. Ngược lại, cung cấp biểu đồ giải thích phức tạp mà không nói rõ dữ liệu được chia sẻ cho ai cũng không đủ minh bạch.

### 2.3. Khả năng hiểu của con người khác khả năng quan sát kỹ thuật

Nhóm kỹ thuật có thể cần feature lineage, model version, thống kê kiểm thử và log dự đoán; người học thường cần hiểu **điều gì đang diễn ra, kết quả được dùng vào việc gì và có thể làm gì**.

Không nên đưa cho người dùng một bảng vài trăm hệ số rồi coi là đã giải thích. Cũng không được che thông tin quan trọng bằng câu “thuật toán là bí mật thương mại”. Mức chi tiết phải cân nhắc tính hữu ích, nghĩa vụ áp dụng, an toàn hệ thống và quyền của những người khác.

## 3. Bản đồ vòng đời của một mô hình phân tích dữ liệu cá nhân

Một mô hình có nhiều điểm xử lý dữ liệu, không chỉ ở lúc người dùng nhấn nút **Nhận gợi ý**.

~~~~mermaid
flowchart TD
    U[Người học] --> A[Ứng dụng / API]
    A --> DB[(Hồ sơ, tiến độ, sự kiện)]
    A --> T[(Telemetry / log)]
    DB --> ETL[Trích xuất và chuẩn hóa]
    T --> ETL
    ETL --> FS[(Feature store / tập phân tích)]
    FS --> TR[Huấn luyện / hiệu chỉnh]
    TR --> REG[(Kho mô hình và phiên bản)]
    REG --> INF[Phục vụ suy luận]
    FS --> INF
    INF --> O[Điểm / gợi ý / nhãn]
    O --> D[Người học hoặc người sử dụng kết quả]
    O --> HIST[(Lịch sử dự đoán / cache)]
    D --> FB[Phản hồi / sửa sai]
    FB --> REV[Quy trình xem xét và cải thiện]
    REV --> TR
    ETL -. Kiểm kê .-> MAP[Data inventory và trách nhiệm]
    TR -. Kiểm kê .-> MAP
    HIST -. Kiểm kê .-> MAP
~~~~

Sơ đồ là ví dụ khái niệm. Hệ thống thực tế có thể có model API của nhà cung cấp, bộ nhớ đệm nhiều tầng, message queue, notebook, tệp export, công cụ giám sát, dữ liệu gắn nhãn do con người tạo và bản sao lưu.

### 3.1. Mỗi công đoạn cần một câu hỏi minh bạch

| Công đoạn | Dữ liệu có thể xuất hiện | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Thu thập** | Email, mục tiêu học, tiến độ, log, thiết bị | Nguồn nào, mục đích nào và người học có được thông tin phù hợp không? |
| **Chuẩn bị** | Dữ liệu liên kết từ nhiều bảng; dữ liệu thiếu được điền | Có phát sinh liên kết ngoài mục đích dự kiến? Giá trị sai bị xử lý ra sao? |
| **Tạo đặc trưng** | Số ngày không hoạt động, tỷ lệ làm bài, giờ học | Đặc trưng nào phản ánh hành vi thực và có thể nhạy cảm theo ngữ cảnh? |
| **Huấn luyện** | Tập dữ liệu quá khứ, nhãn, bản snapshot | Dữ liệu của ai được dùng, được giữ bao lâu, có nguồn/nhãn thiên lệch không? |
| **Đánh giá** | Điểm dự đoán và kết quả đúng/sai | Metric được tính trên tập nào, sai ở nhóm nào, có phản ánh cách dùng thật không? |
| **Triển khai** | Input theo người học, mô hình phiên bản X, output | Ai được gọi model, ai thấy kết quả và có kiểm soát dùng tiếp không? |
| **Sử dụng kết quả** | Danh sách gợi ý, nhãn hỗ trợ, điểm xếp hạng | Kết quả chỉ là gợi ý hay làm thay đổi cơ hội/quyền lợi của cá nhân? |
| **Giám sát và cập nhật** | Log input/output, phản hồi, kiểm thử model drift | Log có chứa PII quá mức không; quyền sửa/xóa và retention thế nào? |
| **Kết thúc** | Dataset, feature store, mô hình, cache, report, backup | Có quy trình kết thúc xử lý, xóa/hạn chế theo nghĩa vụ và xử lý dữ liệu đã truyền không? |

Không thể suy từ **“model không lưu email”** rằng toàn bộ pipeline không xử lý dữ liệu cá nhân. Đầu vào, mã tham chiếu, feature store, log và kết quả gắn với tài khoản có thể vẫn nhận diện cá nhân.

## 4. Cần minh bạch về mục đích nào?

Đôi khi cùng một dòng dữ liệu có thể phục vụ nhiều hoạt động:

1. **Lưu tiến độ:** giúp người học tiếp tục từ bài gần nhất.
2. **Thống kê nội dung:** tính số lượt hoàn thành để cải thiện tài liệu.
3. **Gợi ý bài học:** chọn bài tiếp theo dựa trên lịch sử học.
4. **Xác định người cần hỗ trợ:** tạo điểm để giảng viên ưu tiên liên hệ.
5. **Tiếp thị sản phẩm:** phân nhóm người học để gửi quảng bá khóa học khác.

Các mục đích này khác nhau về **hệ quả, bên nhận, dữ liệu cần thiết và điều kiện xử lý**. Không nên gộp chúng vào cụm “nâng cao trải nghiệm”, rồi cho mọi mô hình cùng đọc toàn bộ dữ liệu.

### 4.1. Bảng ánh xạ purpose × model × recipient

| Mục đích | Đầu vào có thể cần | Đầu ra | Người nhận | Cần giải thích điều gì? |
| --- | --- | --- | --- | --- |
| Gợi ý bài ôn | Bài đã hoàn thành, chủ đề muốn học | Danh sách bài tiếp theo | Người học | Tại sao gợi ý, có thể bỏ qua hoặc phản hồi ra sao? |
| Đo hiệu quả nội dung | Số lượt bắt đầu/hoàn thành theo bài | Tỷ lệ theo nhóm | Đội nội dung | Phạm vi tổng hợp, nguy cơ nhóm quá nhỏ, có dùng dữ liệu định danh thô không? |
| Hỗ trợ sớm | Khoảng không hoạt động, tiến độ, tín hiệu liên quan | Điểm hỗ trợ có độ bất định | Giảng viên/cố vấn được phân quyền | Là dự đoán, không phải sự thật về thái độ; ai được xem và cách xem xét lại? |
| Gửi quảng bá | Đặc điểm người nhận đủ điều kiện và tín hiệu được phép | Phân nhóm hoặc danh sách nhận | Đội marketing/nhà cung cấp gửi | Mục đích khác, điều kiện và lựa chọn riêng, rủi ro dùng tiếp |

Việc một mô hình được xây dựng cho **gợi ý bài ôn** không mặc nhiên cho phép tái sử dụng output làm thước đo đánh giá học viên hoặc lọc người để quảng cáo.

### 4.2. Phân biệt mục đích được thông báo và cách hệ thống thực thi

Nếu sản phẩm thông báo “gợi ý dành riêng cho bạn”, nhưng backend còn gửi cùng điểm gợi ý tới bảng xếp hạng công khai, thông báo là thiếu hoặc sai. Nếu lời giới thiệu nói chỉ sử dụng tiến độ, trong khi model còn dùng dữ liệu vị trí hay nội dung câu trả lời tự do, phải rà soát cả **data map** và **câu chữ**.

**Nguyên tắc:** mỗi tuyên bố có phạm vi và bằng chứng về luồng dữ liệu thực tế; không chuyển lời hứa về mô hình từ tài liệu quảng bá thành căn cứ pháp lý.

## 5. Dữ liệu đầu vào và đặc trưng: những điều dễ bị bỏ sót

### 5.1. Dữ liệu do cá nhân cung cấp, dữ liệu quan sát và dữ liệu suy luận

| Nhóm | Ví dụ | Rủi ro minh bạch |
| --- | --- | --- |
| **Do người học cung cấp** | Mục tiêu học, câu trả lời, lựa chọn chương trình | Có thể dùng cho mục đích mới mà người học không lường trước |
| **Hệ thống quan sát** | Thời điểm hoạt động, số lần mở bài, thiết bị, tương tác | Người học có thể không biết độ chi tiết và tần suất thu |
| **Từ nguồn khác** | Trạng thái thanh toán hoặc thông tin từ tích hợp | Không rõ nơi xuất phát và phạm vi chia sẻ |
| **Dẫn xuất** | Số ngày không hoạt động, trung bình điểm luyện tập | Dữ liệu mới vẫn có thể liên kết cá nhân |
| **Suy luận** | Điểm nguy cơ ngừng học, chủ đề ưa thích | Dễ bị hiểu như kết luận chắc chắn và dùng cho mục đích khác |

Một đặc trưng tưởng như vô hại có thể là dấu hiệu gián tiếp của điều nhạy cảm. Ví dụ lịch truy cập đêm muộn có thể liên quan lịch làm việc hoặc hoàn cảnh cá nhân; không được suy ra người học “thiếu kỷ luật” chỉ từ một mẫu hành vi.

### 5.2. Đặc trưng thay thế (proxy)

Một mô hình có thể không thu trường nhạy cảm trực tiếp nhưng vẫn có đặc trưng tương quan mạnh với đặc điểm cá nhân hoặc hoàn cảnh được bảo vệ. Ví dụ khu vực địa lý, loại thiết bị, khung giờ sử dụng hoặc lịch sử tương tác có thể đóng vai trò proxy.

Điều này dẫn đến hai câu hỏi:

1. **Tính cần thiết:** đặc trưng có thực sự phục vụ mục đích hay chỉ làm tăng hiệu năng một chút với rủi ro lớn?
2. **Tác động:** kết quả hoặc sai lệch có khác nhau giữa những nhóm người dùng, làm bất lợi cho một nhóm nào không?

Không thể kết luận mô hình công bằng chỉ vì đã loại khỏi dataset một trường có tính nhạy cảm.

### 5.3. Giả danh và ẩn danh

Thay email bằng mã tài khoản không tự làm dữ liệu ẩn danh nếu mã có thể liên kết ngược. Ngay cả báo cáo tổng hợp có thể cho phép suy ra cá nhân khi nhóm rất nhỏ hoặc nhiều lần lọc kết hợp. Khi cần dùng thuật ngữ **ẩn danh**, phải đánh giá khả năng tái nhận diện theo bối cảnh, phương pháp và điều kiện áp dụng.

## 6. Giải thích một kết quả mô hình: mức nào là hữu ích?

Không phải ai cũng cần mã nguồn hoặc toàn bộ trọng số. Một giải thích thường hữu ích khi cho người bị ảnh hưởng biết:

- **Kết quả là gì:** điểm, gợi ý, nhóm hay quyết định?
- **Dùng vào việc gì:** thay đổi thứ tự bài học hay làm phát sinh một hành động có ảnh hưởng lớn?
- **Những nhóm yếu tố nào đóng góp:** ví dụ bài tiền đề chưa hoàn thành, tiến độ gần đây, mục tiêu đã chọn.
- **Bất định và giới hạn:** dự đoán có thể sai, dữ liệu trễ hoặc không phản ánh hoàn cảnh cá nhân.
- **Cách can thiệp:** cập nhật dữ liệu, phản hồi, yêu cầu xem xét lại theo quyền và quy trình áp dụng.

### 6.1. Giải thích ở cấp hệ thống (global)

Giải thích toàn cục mô tả **mô hình thường dùng những loại tín hiệu nào**, được huấn luyện/đánh giá cho nhiệm vụ gì, các giới hạn và cách theo dõi. Ví dụ:

> “Hệ thống gợi ý bài ôn dựa trên mục tiêu bạn chọn và những bài bạn đã hoàn thành. Đây là công cụ gợi ý nội dung, không phải chứng nhận năng lực.”

Câu đó giúp định hướng chung nhưng chưa giải thích tại sao một bài cụ thể được xếp đầu tiên.

### 6.2. Giải thích ở cấp kết quả (local)

Giải thích cục bộ nhắm vào một dự đoán hoặc gợi ý cụ thể:

> “Bài ‘Phân số cơ bản’ được gợi ý vì bài tiền đề chưa được đánh dấu hoàn thành và bạn đã chọn mục tiêu ôn tập toán.”

Giải thích này chỉ phù hợp nếu các điều kiện thực sự tác động đến hệ thống gợi ý. Không tạo một câu “vì bạn thích môn này” nếu mô hình không sử dụng lựa chọn sở thích.

### 6.3. Không đồng nhất các kiểu giải thích

| Kiểu giải thích | Có thể hữu ích cho | Giới hạn phải nói rõ |
| --- | --- | --- |
| **Quy tắc minh bạch** | “Chưa hoàn thành bài tiền đề thì gợi ý ôn bài đó” | Có thể không mô tả đủ khi còn các quy tắc khác |
| **Mô tả nhóm đặc trưng** | Người dùng biết dữ liệu nào ảnh hưởng tới gợi ý | Không giải thích độ lớn tác động cho trường hợp cụ thể |
| **Feature importance** | Nhóm phát triển hiểu biến liên quan nhiều tới dự đoán trong một cách đo | Không chứng minh quan hệ nhân quả hoặc tính hợp lệ của việc dùng biến |
| **Giải thích kiểu SHAP/LIME** | Phân tích đóng góp ước lượng của đặc trưng trong mô hình/điểm dự đoán | Phụ thuộc phương pháp, tập nền, biến tương quan, độ ổn định; không tự là nguyên nhân thực |
| **Phản thực tế (counterfactual)** | Giúp hình dung điều kiện đầu vào nào có thể thay đổi đầu ra trong mô hình | Có thể đưa ra thay đổi không khả thi, không công bằng hoặc không bảo đảm kết quả đời thực |
| **Lý do do người phụ trách ghi** | Giải thích quyết định vận hành và trách nhiệm của con người | Có thể khác với lý do mô hình gợi ý; cần tách nguồn quyết định |

**Không tự suy rằng càng phức tạp càng giải thích tốt.** Việc trình bày một biểu đồ kỹ thuật không phải bằng chứng rằng người đọc hiểu và có thể phản hồi.

### 6.4. Tương quan không phải nhân quả

Giả sử mô hình dự đoán người thường đăng nhập lúc 23 giờ có tỷ lệ hoàn thành thấp hơn. Điều đó **không chứng minh** việc đăng nhập muộn gây ra việc học kém; có thể có yếu tố khác như lịch làm việc hoặc nội dung khóa học.

Một giải thích có trách nhiệm không nên viết:

> “Bạn có nguy cơ bỏ học vì bạn thiếu kỷ luật và học quá muộn.”

Thay vào đó, cần xác định tính đúng đắn của đặc trưng, mức tác động được quan sát trong mô hình và giới hạn của suy luận:

> “Mô hình ghi nhận hoạt động học gần đây của tài khoản thấp hơn so với giai đoạn trước; đây là tín hiệu có thể chưa phản ánh đầy đủ hoàn cảnh của bạn.”

Nếu sản phẩm sử dụng thông tin này để đề nghị hỗ trợ, nên giải thích đây là **gợi ý có thể sai**, không phải kết luận về phẩm chất.

## 7. Hiểu đúng về chỉ số hiệu năng và mức độ chắc chắn

Thông điệp “mô hình chính xác 90%” có thể gây hiểu nhầm nếu không biết cách đo. Metric cần được giải thích theo nhiệm vụ, tập đánh giá và cách sử dụng kết quả.

### 7.1. Ví dụ dự đoán người cần hỗ trợ

Giả sử có 100 người học; 10 người thực sự gặp khó khăn theo nhãn kiểm chứng, 90 người còn lại không. Một mô hình **luôn dự đoán không có ai gặp khó khăn** đạt tỷ lệ đúng tổng thể 90% nhưng bỏ sót cả 10 người cần hỗ trợ.

Vì vậy, cùng với **accuracy**, cần xem xét những chỉ số phù hợp như:

- **Precision:** trong số người được gắn nhãn cần hỗ trợ, bao nhiêu người thật sự thuộc nhóm được xác định theo nhãn đánh giá?
- **Recall:** trong số người thật sự cần hỗ trợ theo nhãn, mô hình phát hiện được bao nhiêu?
- **False positive / false negative:** ai có thể bị đánh dấu sai hoặc bỏ sót, hậu quả là gì?
- **Calibration:** một điểm xác suất có phản ánh tần suất thực tế trong điều kiện đánh giá tương ứng không?
- **Hiệu năng theo nhóm và theo thời gian:** mô hình có suy giảm hay khác biệt đáng kể ở những nhóm dữ liệu, khóa học, ngữ cảnh sử dụng khác không?

Ngay cả khi metric tốt, **nhãn gốc** cũng có thể thiếu khách quan: “nguy cơ bỏ học” có thể bị đo bằng số ngày không đăng nhập, trong khi người dùng vẫn học ngoại tuyến. Đó là vấn đề định nghĩa nhiệm vụ và chất lượng dữ liệu, không chỉ tối ưu thuật toán.

### 7.2. Diễn đạt xác suất

Nếu mô hình xuất **0,72**, không nên tự gọi đó là **“72% chắc chắn người học sẽ bỏ học”** nếu điểm chỉ là score chưa được hiệu chỉnh thành xác suất và đánh giá thích hợp. Cần nói đúng bản chất của số đo, nhóm so sánh, thời gian dự báo và mức độ bất định.

Người sử dụng kết quả cũng cần được nhắc rằng một dự đoán **không phải sự thật đã quan sát**, và ngưỡng gắn nhãn là quyết định thiết kế có thể làm thay đổi số người bị đánh dấu.

## 8. Quyết định tự động và tác động đối với cá nhân

Một mô hình gợi ý bài học ít tác động có thể cần cách giải thích khác với mô hình tự động chặn đăng ký khóa học, điều chỉnh học phí hoặc đánh giá người học.

| Cách dùng | Hệ quả có thể có | Yêu cầu thiết kế cần xem xét |
| --- | --- | --- |
| Gợi ý bài ôn | Người học thấy thứ tự nội dung khác | Giải thích đơn giản, khả năng bỏ qua và phản hồi khi cần |
| Tín hiệu cho cố vấn | Người học có thể được liên hệ hỗ trợ | Giới hạn người xem, giải thích ý nghĩa nhãn, tránh gắn định kiến |
| Tự động phân nhóm để tiếp thị | Người học nhận nội dung quảng bá khác nhau | Mục đích mới, điều kiện xử lý, lựa chọn, bên nhận và đánh giá tác động |
| Quyết định hạn chế cơ hội học | Có thể ảnh hưởng đến quyền lợi/cơ hội | Đánh giá nghiêm ngặt căn cứ, độ tin cậy, tính công bằng và yêu cầu bảo vệ bổ sung |

### 8.1. Phân biệt công cụ hỗ trợ và quyết định của con người

**Có người trong quy trình** không tự bảo đảm rằng quyết định không còn mang tính tự động hoặc rủi ro thấp. Nếu con người chỉ bấm **Duyệt** mà không hiểu kết quả, không có quyền thay đổi hoặc luôn chấp nhận gợi ý, sự giám sát có thể chỉ là hình thức.

Cần xác định:

1. Ai được quyền xem đầu ra và thực hiện hành động?
2. Người đó có đủ thông tin, thời gian, năng lực và quyền để bác bỏ mô hình không?
3. Việc bác bỏ, sửa sai có được ghi nhận và làm thay đổi kết quả thực tế không?
4. Người có dữ liệu có thể hỏi, phản hồi, cung cấp thông tin bổ sung hoặc yêu cầu xem xét theo quyền áp dụng ở đâu?

Các nghĩa vụ đặc biệt đối với quyết định tự động, lập hồ sơ hoặc giải thích **phụ thuộc pháp luật, phạm vi và hệ quả thực tế**. Không khẳng định rằng mọi mô hình AI ở mọi quốc gia đều phải cung cấp cùng một kiểu giải thích hay rằng luôn có quyền từ chối trong mọi trường hợp.

### 8.2. Không đánh đồng “AI hỗ trợ” với “không có tác động”

Một điểm “chỉ để tham khảo” vẫn có thể ảnh hưởng đến cách người phụ trách nhìn nhận cá nhân. Vì vậy phải kiểm tra **quy trình sử dụng thực tế**, không chỉ nhãn trong giao diện.

## 9. Cách giải thích theo từng đối tượng

Thông tin minh bạch cần đáp ứng nhiều đối tượng, nhưng tránh đưa toàn bộ hồ sơ kỹ thuật lên giao diện cho mọi người.

| Người đọc | Cần biết | Định dạng hữu ích |
| --- | --- | --- |
| **Người có dữ liệu** | Dữ liệu nào được dùng, mục đích, kết quả ảnh hưởng ra sao, quyền/lựa chọn và cách phản hồi | Câu ngắn trong tính năng, phần giải thích, thông báo chi tiết |
| **Người dùng kết quả trong nghiệp vụ** | Ý nghĩa score, sai số, mức tin cậy, phạm vi được phép sử dụng, điều không được kết luận | Hướng dẫn vận hành, ví dụ đúng/sai, cảnh báo khi thao tác |
| **Đội phát triển và dữ liệu** | Dataset, pipeline, features, nhãn, metric, drift, version, kiểm thử và retention | Model card, data sheet, nhật ký thay đổi, dashboard kỹ thuật |
| **Privacy/Legal/Security** | Mục đích, cơ sở, nguồn, bên nhận, tác động, nghĩa vụ, bản sao, quyền và kiểm soát | Data inventory, PIA/DPIA, policy, evidence register |
| **Kiểm toán/giám sát có thẩm quyền** | Khả năng tái dựng quyết định, bằng chứng đánh giá, quyền truy cập, hồ sơ ngoại lệ | Tài liệu có kiểm soát, hồ sơ phiên bản và kết quả kiểm tra |

Một thiết kế tốt có thể dùng **thông tin theo lớp**:

**Lớp 1:** “Chúng tôi gợi ý bài tiếp theo dựa trên tiến độ của bạn.”  
**Lớp 2:** “Những nhóm dữ liệu nào được dùng, gợi ý có thể sai như thế nào và bạn phản hồi ở đâu.”  
**Lớp 3:** “Thông báo xử lý đầy đủ, bên nhận, điều kiện, thời hạn, quyền và thông tin chi tiết được yêu cầu.”

Các lớp phải **nhất quán**; phần ngắn không được nói “chỉ dùng trong tài khoản” nếu phần vận hành cho thấy kết quả còn được chia sẻ cho bên khác.

## 10. Mẫu minh bạch về mô hình: Model card + Data card

Model card là cách ghi nhận **mục đích, nguồn dữ liệu, giới hạn, kiểm thử, nhóm người dùng và trách nhiệm**. Đây là công cụ hỗ trợ quản trị, không phải văn bản tự chứng nhận tuân thủ pháp luật.

### 10.1. Các trường nên có

| Nhóm thông tin | Nội dung cần xác định |
| --- | --- |
| **Định danh và sở hữu** | Mã mô hình, phiên bản, chủ sở hữu nghiệp vụ và kỹ thuật |
| **Mục đích được phép** | Nhiệm vụ mô hình và điều **không** được dùng kết quả để làm |
| **Đối tượng và tác động** | Ai có dữ liệu, ai sử dụng kết quả, hệ quả đối với cá nhân |
| **Nguồn và đặc trưng** | Trường, nguồn dữ liệu, khoảng thời gian, cách kết hợp và loại thông tin nhạy cảm |
| **Nhãn/đầu ra** | Định nghĩa score, nhãn, xác suất, ngưỡng và ý nghĩa thực |
| **Huấn luyện và đánh giá** | Dataset/snapshot, cách phân chia tập, thời gian, metric, giới hạn |
| **Độ tin cậy và sai lệch** | Tình huống lỗi, nhóm có hiệu năng khác biệt, các thay đổi dữ liệu |
| **Bên nhận và quyền** | Người và dịch vụ được xem, API, bản xuất và chia sẻ tiếp |
| **Vòng đời** | Thời hạn/tiêu chí lưu dữ liệu thô, feature, log, output và model artifacts |
| **Minh bạch và quyền** | Thông báo, đường phản hồi, xử lý sửa dữ liệu và yêu cầu liên quan |
| **Giám sát** | Drift, incident, thay đổi mô hình, người duyệt và điểm kích hoạt xem xét lại |

### 10.2. Ví dụ model card nội bộ

~~~~yaml
model:
  id: lesson_recommender
  version: demo-v1
  status: draft_not_approved
  owner:
    business: learning_product
    technical: data_science
  intended_purpose:
    - suggest_next_practice_lesson
  prohibited_use:
    - deny_course_access
    - rank_learner_character
    - target_unrelated_marketing
  input_categories:
    - learning_goal
    - completed_lessons
    - practice_results
  output:
    type: ranked_lesson_suggestions
    meaning: recommendation_not_a_grade
  recipients:
    - authenticated_learner
  training_data_review: pending
  lawful_basis_review: pending
  privacy_impact_review: pending
  group_performance_review: pending
  retention_review: pending
  notice_review: pending
  actual_runtime_verified: false
~~~~

Các trường **pending** và **false** rất quan trọng: tài liệu chỉ là bản mẫu chưa được kiểm chứng. Không nên điền một tên quy định, thời hạn hoặc kết quả hiệu năng tưởng tượng để khiến hồ sơ trông hoàn tất.

### 10.3. Ví dụ data card cho đặc trưng

| Feature | Nguồn | Mục đích | Độ nhạy cảm tiềm tàng | Điều cần kiểm tra |
| --- | --- | --- | --- | --- |
| **completed_lesson_count** | Bảng tiến độ theo tài khoản | Gợi ý bài ôn | Có thể phản ánh hành vi học | Có tính đúng khi học ngoại tuyến? |
| **days_since_activity** | Timestamp hoạt động | Hỗ trợ tiếp tục học | Có thể liên quan hoàn cảnh cá nhân | Không diễn giải thành sự thiếu cố gắng |
| **practice_accuracy** | Bài luyện tập | Tìm chủ đề cần ôn | Có thể sai vì nội dung đánh giá | Cách tính và đối tượng phù hợp? |
| **device_category** | Telemetry | Chưa rõ | Có thể là proxy hoàn cảnh | Có thật sự cần cho gợi ý? |

Nếu không giải thích được vì sao cần một feature, hãy cân nhắc **loại bỏ hoặc giảm độ chi tiết** trước khi hợp thức hóa bằng lời mô tả dài.

## 11. Tối thiểu hóa dữ liệu trong phân tích và ML

Đào tạo một mô hình có thể tạo động lực gom càng nhiều dữ liệu càng tốt. Nhưng dữ liệu nhiều hơn không mặc nhiên là dữ liệu phù hợp hơn.

### 11.1. Giảm theo mục đích và độ chi tiết

- Chỉ thu thập trường phục vụ nhiệm vụ đã xác định, có cơ sở/điều kiện xử lý phù hợp.
- Tránh phát **toàn bộ hồ sơ** vào event stream khi consumer chỉ cần ID bài và trạng thái hoàn thành.
- Cân nhắc tổng hợp theo ngày thay vì ghi timestamp chính xác nếu nhiệm vụ không cần độ chi tiết đó.
- Tách dữ liệu thô phục vụ xử lý được phép khỏi báo cáo tổng hợp cho nhiều người xem.
- Kiểm soát notebook, bản xuất, snapshot, feature store, log dự đoán và bản sao ở nhà cung cấp.
- Không giữ lịch sử input/output vô thời hạn chỉ vì “để huấn luyện sau”.

### 11.2. Minh bạch về dữ liệu dùng để huấn luyện

Người dùng có thể hiểu “dùng tiến độ để gợi ý” là xử lý ở thời điểm sử dụng, nhưng hệ thống còn có thể **huấn luyện lại mô hình từ lịch sử của nhiều người**.

Hai hoạt động này có thể khác về dữ liệu, mục đích, bên nhận, thời gian lưu và tác động. Cần đánh giá và thông báo đúng về chúng theo yêu cầu áp dụng, thay vì mặc định mọi người đã đồng ý với bất kỳ việc dùng lại dữ liệu nào cho AI.

### 11.3. Dữ liệu nhạy cảm và nội dung người dùng tải lên

Một bản ghi âm luyện nói có thể chứa giọng nói và lời nói về hoàn cảnh cá nhân hoặc thông tin của người khác. Một văn bản tự do có thể chứa dữ liệu nhạy cảm không xuất hiện trong schema.

Đối với mô hình xử lý văn bản/âm thanh/hình ảnh, cần cân nhắc:

1. Loại nội dung thật sự nhận và metadata đi kèm.
2. Có xử lý bằng nhà cung cấp hoặc hệ thống bên ngoài không?
3. Dữ liệu được dùng để trả lời yêu cầu hiện tại hay còn huấn luyện/cải tiến mô hình?
4. Có cần giữ dữ liệu gốc, bản chép lời, embedding, output và log không?
5. Có thể giới hạn hoặc lọc dữ liệu không phục vụ mục đích không?

### 11.4. Embedding và mô hình không phải “ngoài phạm vi dữ liệu”

Embedding, vector đặc trưng hoặc tham số mô hình **không tự bảo đảm ẩn danh**. Khả năng liên kết, ghi nhớ hoặc tái dựng thông tin phụ thuộc loại mô hình, dữ liệu, điều kiện truy cập và mối đe dọa. Không kết luận “không lưu văn bản gốc nên không còn dữ liệu cá nhân” khi hệ thống vẫn giữ vector liên kết tài khoản và lịch sử truy vấn.

## 12. Quyền và cơ chế phản hồi: giải thích cần dẫn tới hành động

Một lời giải thích hữu ích không dừng ở “mô hình nghĩ gì”. Nó nên cho người có dữ liệu biết **có thể làm gì** khi thông tin đầu vào sai hoặc kết quả ảnh hưởng đến họ.

Các khả năng cần xem xét theo pháp luật và quy trình áp dụng:

- Xem hoặc chỉnh sửa dữ liệu nguồn mà người dùng có quyền tác động.
- Được biết hoạt động và mục đích xử lý liên quan.
- Gửi phản hồi rằng đầu vào bị sai, thiếu hoặc không phản ánh bối cảnh.
- Yêu cầu kiểm tra hoặc xem xét lại một kết quả có tác động đáng kể khi có quyền tương ứng.
- Điều chỉnh lựa chọn hoặc rút lại sự đồng ý đối với những hoạt động dựa trên cơ sở đó, nếu áp dụng.
- Yêu cầu hạn chế, xóa hoặc xử lý dữ liệu theo phạm vi và ngoại lệ liên quan.

### 12.1. Phân biệt sửa dữ liệu và thay đổi kết quả mô hình

Nếu hệ thống ghi sai “chưa hoàn thành bài”, sửa trạng thái nguồn có thể là cần thiết. Tuy nhiên, việc sửa dữ liệu không đồng nghĩa điểm dự đoán cũ tự biến mất khỏi **cache, báo cáo, bảng lịch sử hoặc nơi nhận**.

Quy trình phải xác định:

1. Nguồn dữ liệu có thẩm quyền được sửa ở đâu?
2. Đặc trưng và suy luận được tính lại khi nào?
3. Bản dự đoán cũ cần bị thu hồi, giới hạn truy cập hay ghi nhận lại theo căn cứ nào?
4. Người đã sử dụng kết quả cũ có cần được thông báo hoặc xem xét lại hành động không?

### 12.2. Không đưa ra lựa chọn giả

Một nút **“Không dùng AI”** chỉ minh bạch khi phạm vi thực tế rõ và backend thực hiện đúng điều đó. Nếu chỉ tắt hiển thị gợi ý nhưng hệ thống vẫn dùng tiến độ để huấn luyện theo một mục đích khác, cần đánh giá và giải thích riêng hoạt động đó; không dùng câu “bạn đã tắt toàn bộ xử lý AI”.

### 12.3. Người xử lý phản hồi cũng cần hướng dẫn

Nhân viên hỗ trợ hoặc giảng viên có thể cần quy trình xem lại feature, xác minh nguồn, tiếp nhận ngữ cảnh mới và chuyển trường hợp phức tạp cho nhóm chịu trách nhiệm. Không nên trả lời khiếu nại bằng câu **“AI quyết định nên chúng tôi không thay được”** nếu quy trình có khả năng xử lý sai sót hoặc nếu yêu cầu áp dụng đòi hỏi xem xét.

## 13. Giải thích trung thực mà không tạo rủi ro mới

Minh bạch phải cân bằng với bảo vệ dữ liệu người khác và an ninh. Việc công khai quá chi tiết có thể tiết lộ dữ liệu huấn luyện, khóa bí mật, thông tin cá nhân khác hoặc tạo đường khai thác hệ thống.

### 13.1. Giới hạn chia sẻ thông tin kỹ thuật

Tổ chức có thể công bố:

- Nhóm dữ liệu và mục đích.
- Quy trình ra kết quả ở mức người dùng hiểu được.
- Các hạn chế, tác động, quyền và kênh phản hồi.
- Cách kết quả được dùng trong quyết định.

Trong khi đó, truy cập vào log cá nhân của người khác, nội dung huấn luyện chứa PII hoặc các thông số làm tăng rủi ro tấn công có thể cần hạn chế. Việc giới hạn một phần kỹ thuật **không đồng nghĩa được giấu những thông tin phải cung cấp**.

### 13.2. Không để lời giải thích tự suy diễn

Một chatbot hoặc bộ sinh văn bản có thể tạo câu “mô hình đề xuất bạn vì...” nghe thuyết phục nhưng không dựa trên những yếu tố thực sự được dùng. Cần kiểm tra sự **trung thực của lời giải thích (faithfulness)**: liệu nó có phản ánh logic/quy tắc hoặc bằng chứng đáng tin của mô hình hay chỉ là diễn giải hợp lý hóa sau kết quả?

Đối với kết quả quan trọng, nên kiểm thử giải thích trên dữ liệu giả lập hoặc dữ liệu được phép, đối chiếu với pipeline và quyết định thực tế. Khi không thể nêu nguyên nhân chắc chắn, phải thừa nhận giới hạn thay vì bịa lý do.

## 14. Đánh giá tác động quyền riêng tư của mô hình

Khi mô hình xử lý thông tin cá nhân ở quy mô lớn, tạo suy luận nhạy cảm hoặc ảnh hưởng cơ hội/quyền lợi, cần cân nhắc một hoạt động đánh giá tác động quyền riêng tư (PIA/DPIA khi phù hợp) và nghĩa vụ bổ sung theo luật áp dụng.

| Khía cạnh | Câu hỏi đánh giá | Biện pháp có thể cân nhắc |
| --- | --- | --- |
| **Mục đích** | Có mục đích cụ thể hay đang dùng lại dữ liệu ngoài mục đích ban đầu? | Rà soát mục đích và cơ sở, ngăn mở rộng không được phép |
| **Nguồn dữ liệu** | Dữ liệu đến từ đâu, người dùng biết gì, có bên thứ ba? | Data lineage, notice theo ngữ cảnh, giới hạn nguồn |
| **Độ cần thiết** | Feature nào thực sự giúp hoàn thành nhiệm vụ? | Loại trường, giảm độ chi tiết, tổng hợp |
| **Định danh và nhạy cảm** | Có thể liên kết cá nhân hay suy ra thông tin nhạy cảm? | Giả danh có kiểm soát, phân quyền, đánh giá tái nhận diện |
| **Bên nhận** | Ai nhìn thấy input, output, log hoặc bản xuất? | Phân quyền theo mục đích, kiểm soát vendor/consumer |
| **Sai lệch và độ tin cậy** | Ai bị đánh dấu sai hoặc bỏ sót? Metric có dùng đúng bối cảnh không? | Đánh giá theo nhóm, kiểm thử nhãn và drift |
| **Tác động** | Gợi ý nhẹ hay quyết định làm thay đổi cơ hội của cá nhân? | Giới hạn sử dụng, kiểm soát con người, quy trình khiếu nại |
| **Giải thích** | Có giúp người bị ảnh hưởng hiểu và hành động không? | Lời giải thích nhiều lớp, test hiểu và test faithfulness |
| **Vòng đời** | Dataset, feature, output, cache, log và model artifact giữ bao lâu? | Retention, xóa/hạn chế, ngăn tái tạo dữ liệu |
| **Rủi ro còn lại** | Điều gì chưa kiểm soát được, ai chịu trách nhiệm? | Hồ sơ phê duyệt, điều kiện phát hành, lịch rà soát |

### 14.1. Không dùng điểm hiệu năng để thay thế đánh giá tác động

Một mô hình có accuracy tốt vẫn có thể dùng dữ liệu quá mức, chia sẻ không đúng mục đích, phân biệt đối xử hoặc tạo ảnh hưởng bất lợi không được giải thích. PIA cần xem xét **người bị ảnh hưởng và khả năng sử dụng sai**, không chỉ metric kỹ thuật.

## 15. Case study: hệ thống gợi ý và cảnh báo sớm tại nền tảng học

### 15.1. Bối cảnh

Nền tảng dự kiến phát triển hai tính năng:

- **Gợi ý học tập:** đề xuất bài ôn cho người học.
- **Cảnh báo sớm:** cung cấp tín hiệu cho cố vấn khi một người học có thể cần hỗ trợ.

Dữ liệu hiện có: mục tiêu tự chọn, bài đã hoàn thành, điểm luyện tập và dấu thời gian hoạt động. Nhóm dữ liệu muốn bổ sung loại thiết bị và lịch truy cập theo giờ. Dịch vụ phân tích được triển khai ở một nhà cung cấp bên ngoài. Kết quả sẽ được cache và ghi vào báo cáo.

### 15.2. Phân tích theo mục đích

| Câu hỏi | Gợi ý học tập | Cảnh báo sớm |
| --- | --- | --- |
| Giá trị cho người dùng | Đề xuất nội dung luyện tập phù hợp | Giúp cố vấn phát hiện nhu cầu hỗ trợ tiềm năng |
| Đầu vào cần thiết ban đầu | Mục tiêu học, bài đã hoàn thành | Tiến độ liên quan và tín hiệu đã được đánh giá |
| Kết quả | Danh sách bài được gợi ý | Tín hiệu/điểm, không phải kết luận chắc chắn |
| Người nhận | Người học | Cố vấn được phân công; cần giới hạn chặt |
| Tác động | Thứ tự nội dung hiển thị | Có thể ảnh hưởng cách đánh giá/đối xử với cá nhân |
| Nội dung minh bạch | Vì sao bài được đề xuất, có thể phản hồi thế nào | Vì sao có cảnh báo ở mức phù hợp, ai xem, mục đích, giới hạn, cách xem xét lại |
| Việc cần đánh giá thêm | Nguồn dữ liệu và nhà cung cấp, quyền | Sai lệch nhóm, tác động, quyền, kiểm soát con người và dữ liệu lưu |

### 15.3. Bản nháp kém minh bạch

> “AI phân tích toàn diện thông tin người học để đánh giá chính xác năng lực, tối ưu hóa quá trình và đảm bảo kết quả học tập tốt hơn.”

Vấn đề:

1. “Toàn diện” không nêu loại dữ liệu.
2. “Đánh giá chính xác năng lực” biến dự đoán thành sự thật.
3. Không phân biệt **gợi ý** và **cảnh báo**.
4. Không nói ai xem hoặc sử dụng kết quả.
5. Không nêu rủi ro sai lệch, thời hạn lưu, lựa chọn hoặc kênh phản hồi.
6. Không phản ánh nhà cung cấp và các bản sao dữ liệu.

### 15.4. Mẫu thông tin cho người học để tiếp tục thẩm định

**Lớp ngắn tại gợi ý bài học:**

> “Hệ thống đề xuất bài ôn dựa trên mục tiêu học và các bài bạn đã hoàn thành. Gợi ý có thể chưa phù hợp; bạn có thể tìm hiểu thêm về dữ liệu được dùng và phản hồi trong phần thông tin tính năng.”

**Phần mô tả cảnh báo sớm:**

> “Nền tảng có thể tạo tín hiệu cho cố vấn về người học cần được liên hệ hỗ trợ, dựa trên một số chỉ số tiến độ đã được xác định. Tín hiệu là dự đoán, không phải kết luận về nỗ lực hoặc năng lực của bạn. Những người được xem, cách sử dụng kết quả, thời gian lưu và kênh yêu cầu xem xét được mô tả trong thông tin chi tiết của tính năng.”

Các đoạn này là **mẫu đào tạo**. Trước khi dùng, phải xác nhận mô hình thật sự chỉ sử dụng các nguồn được nêu, vai trò người nhận, điều kiện xử lý, quyền lựa chọn, lưu giữ và quy trình phản hồi có thật; không thay thông báo pháp lý đầy đủ.

### 15.5. Kiểm soát triển khai

1. Tách pipeline và chính sách truy cập theo mục đích gợi ý/cảnh báo; không dùng mặc định full profile.
2. Đánh giá có cần loại thiết bị và giờ học chi tiết không; loại feature thiếu lý do cần thiết hoặc rủi ro vượt mức.
3. Giới hạn cố vấn chỉ xem người học thuộc phạm vi nhiệm vụ; không cho marketing mặc định đọc cảnh báo.
4. Làm rõ model score, nhãn, metric, sai số; cấm sử dụng cảnh báo như bằng chứng kỷ luật.
5. Đối chiếu thông báo với API, model, feature store, cache, báo cáo, log, bên cung cấp và bản sao.
6. Thiết kế cơ chế người học phản hồi dữ liệu sai và người phụ trách xem xét khi đầu ra gây ảnh hưởng.
7. Xác định retention cho training data, feature, model, log và đầu ra; kiểm tra thay đổi/xóa và replay.
8. Đánh giá tác động theo mức rủi ro và nghĩa vụ áp dụng; ghi người chịu trách nhiệm và kết quả phê duyệt.

### 15.6. Tiêu chí nghiệm thu

- Người học phân biệt **dữ liệu do mình nhập** với **sự kiện hệ thống quan sát và kết quả suy luận**.
- Mỗi mục đích có người nhận, dữ liệu và điều kiện xử lý được đánh giá riêng.
- Điểm dự đoán được mô tả đúng bản chất, metric và giới hạn, không được coi là kết luận chắc chắn.
- Cố vấn hiểu rằng nhãn không thay thế việc xác minh hoàn cảnh và có quyền kiểm tra khi sử dụng.
- Hệ thống kiểm soát truy cập, lưu giữ và các bản sao của input/output theo mục đích.
- Kênh phản hồi hoặc thực hiện quyền, nếu được công bố, hoạt động thật.
- Thông báo lớp ngắn và tài liệu chi tiết nhất quán với phiên bản model đang phục vụ.
- Khi model, feature, người nhận hoặc tác động thay đổi, có quy trình đánh giá và cập nhật thông tin.

## 16. Bài tập thực hành

Một ứng dụng tuyển sinh cho chương trình đào tạo trực tuyến dự kiến dùng mô hình **“khả năng hoàn thành khóa”**. Đầu vào gồm số lần đăng nhập, khung giờ truy cập, loại thiết bị, kết quả bài luyện và phản hồi người học. Model gán điểm 0–100. Nhà phát triển muốn hiển thị bảng xếp hạng công khai và dùng điểm để quyết định ưu tiên học bổng.

Trang thông báo chỉ ghi:

> “Chúng tôi dùng trí tuệ nhân tạo có độ chính xác cao để giúp nâng cao chất lượng đào tạo. Dữ liệu được ẩn danh và không ảnh hưởng quyền lợi của bạn. Bạn đã đồng ý khi tạo tài khoản.”

### Nhiệm vụ

1. Phân biệt các mục đích: gợi ý nội dung, xếp hạng công khai và ưu tiên học bổng. Có thể gộp chúng thành “cải thiện đào tạo” không?
2. Chỉ ra ít nhất **sáu điểm thiếu minh bạch hoặc tuyên bố thiếu bằng chứng** trong câu giới thiệu.
3. Lập một sơ đồ dữ liệu tối thiểu từ nguồn → feature → huấn luyện → suy luận → output → bên nhận → lưu/xóa.
4. Cho biết vì sao loại thiết bị và khung giờ truy cập có thể làm tăng rủi ro hoặc đóng vai trò proxy.
5. Đề xuất nội dung lớp ngắn cho người học và các phần bắt buộc phải **đánh giá thêm** trước khi đưa score vào quyết định học bổng.
6. Nêu các chỉ số ngoài accuracy cần xem xét, và vì sao score 80 không mặc định nghĩa là “80% chắc chắn”.
7. Thiết kế ba trường hợp kiểm thử giải thích, trong đó ít nhất một trường hợp dữ liệu tiến độ bị sai và một trường hợp người học yêu cầu xem xét lại.
8. Mô tả chủ sở hữu của model card, quyền truy cập vào đầu ra và thời điểm phải đánh giá lại.

<details>
<summary>Gợi ý đối chiếu</summary>

- Ba mục đích khác nhau về người nhận và hệ quả. Xếp hạng công khai và ưu tiên học bổng có tác động lớn hơn gợi ý bài học; không thể dùng một nhãn “cải thiện chất lượng” để bỏ qua đánh giá riêng.
- Các vấn đề: không nêu dữ liệu, nguồn và người nhận; không phân biệt quan sát/suy luận; “AI chính xác cao” thiếu metric/tập kiểm thử; “ẩn danh” không có đánh giá khả năng liên kết; “không ảnh hưởng quyền lợi” mâu thuẫn với học bổng; tạo tài khoản không tự chứng minh đồng ý hợp lệ; không nêu quyền, lựa chọn, lưu giữ và tác động quyết định.
- Device và giờ truy cập có thể tương quan với hoàn cảnh cá nhân, kết nối, lịch làm việc hoặc khả năng tiếp cận; cần kiểm tra tính cần thiết, độ chính xác và tác động giữa nhóm.
- Trước khi dùng score cho học bổng, phải đánh giá mục đích/cơ sở/điều kiện, tính cần thiết, dữ liệu nhạy cảm/proxy, độ công bằng, metric, quyền, giám sát con người thực chất, kênh phản hồi, thông tin công khai và nghĩa vụ đánh giá tác động.
- Cần xem recall, precision, false positives/negatives, calibration, chất lượng nhãn và hiệu năng theo nhóm/điều kiện. Score 80 có thể chỉ là chỉ số nội bộ chưa hiệu chỉnh.
- Kiểm thử: so sánh câu giải thích với feature thực tế; sửa bản ghi hoàn thành sai rồi tính lại và xử lý output cũ; thử người học yêu cầu xem xét lại và xác minh người phụ trách có thể thay đổi kết quả/hành động khi phù hợp.
- Model card cần owner kỹ thuật và nghiệp vụ, rà soát privacy/legal/security theo nhiệm vụ; thay nguồn, model, mục đích, người nhận, ngưỡng, kết quả hoặc quy định là những điểm kích hoạt đánh giá lại.

</details>

## 17. Checklist trước khi dùng mô hình hoặc phân tích trên dữ liệu cá nhân

- [ ] Đã xác định **mục đích cụ thể**, đối tượng bị ảnh hưởng và kết quả sẽ được dùng như thế nào.
- [ ] Đã lập bản đồ **dữ liệu cung cấp, quan sát, dẫn xuất và suy luận** cùng nguồn liên quan.
- [ ] Đã đánh giá **cơ sở và điều kiện xử lý**, không tự suy từ việc đăng ký hoặc checkbox.
- [ ] Đã xem xét các **feature nhạy cảm, proxy**, tính cần thiết và phương án ít dữ liệu hơn.
- [ ] Đã phân biệt **huấn luyện, đánh giá, suy luận, giám sát và dùng lại** dữ liệu theo mục đích.
- [ ] Đã xác định bên nhận của input/output, nhà cung cấp, consumer, nhóm nghiệp vụ và người được xem.
- [ ] Model card/data card có **owner, phiên bản, nguồn, mục đích, giới hạn và trạng thái thẩm định**.
- [ ] Metric được giải thích theo nhiệm vụ, tập kiểm thử, nhóm, điều kiện thời gian và bất định.
- [ ] Không mô tả score thành **sự thật hoặc nguyên nhân** khi chỉ là dự đoán/tương quan.
- [ ] Có đánh giá **tác động lên cá nhân** và biện pháp bảo vệ phù hợp, đặc biệt khi kết quả ảnh hưởng cơ hội/quyền lợi.
- [ ] Lời giải thích **trung thực với mô hình**, không chỉ là câu văn nghe hợp lý.
- [ ] Người dùng có thể hiểu **dữ liệu nào được dùng, vì sao, ai xem và có thể phản hồi ở đâu** theo quyền áp dụng.
- [ ] Quy trình con người xem xét, nếu có, là **thực chất và có khả năng thay đổi kết quả/hành động khi phù hợp**.
- [ ] Cache, event, log dự đoán, feature store, dataset, backup và bản xuất có retention/quyền tương ứng.
- [ ] Đã thử **sửa dữ liệu, tính lại dự đoán, xử lý output cũ và ngăn data resurrection** khi áp dụng.
- [ ] Thông báo lớp ngắn và đầy đủ thống nhất với **model phiên bản đang chạy và luồng dữ liệu thực**.
- [ ] Có đánh giá tác động quyền riêng tư và nghĩa vụ PIA/DPIA khi phù hợp, không thay bằng metric AI.
- [ ] Có cơ chế **giám sát drift, báo lỗi, kiểm tra sai lệch, sự cố và rà soát khi thay đổi**.

## 18. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Analytics** | Hoạt động thống kê, tổng hợp, đo lường và phân tích dữ liệu |
| **Model / inference** | Cấu trúc tính toán tạo ra kết quả / việc dùng mô hình với dữ liệu đầu vào |
| **Transparency** | Minh bạch về dữ liệu, mục đích, hệ thống, kết quả, bên nhận, vòng đời và quyền |
| **Explainability** | Khả năng cung cấp lời giải thích có ý nghĩa về mô hình hoặc kết quả cụ thể |
| **Global/local explanation** | Giải thích hành vi chung của mô hình / giải thích kết quả một trường hợp |
| **Faithfulness** | Mức độ lời giải thích phản ánh cơ chế, tín hiệu hoặc bằng chứng thật |
| **Feature / feature store** | Biến đặc trưng được dùng trong mô hình / nơi quản lý các đặc trưng |
| **Model card / data card** | Hồ sơ mục đích, dữ liệu, giới hạn, kiểm thử và trách nhiệm của mô hình/dataset |
| **Proxy variable** | Biến có thể thay thế gián tiếp hoặc tương quan với thông tin nhạy cảm khác |
| **Calibration** | Mức tương ứng giữa điểm xác suất dự báo và tần suất thực tế trong điều kiện đánh giá |
| **Drift** | Sự thay đổi của dữ liệu hoặc quan hệ so với giai đoạn mô hình được phát triển/đánh giá |
| **Counterfactual explanation** | Giải thích dạng giả định thay đổi đầu vào để thay đổi kết quả mô hình |
| **Profiling** | Xử lý để phân tích hoặc dự đoán đặc điểm, hành vi hay sở thích cá nhân |
| **PIA / DPIA** | Đánh giá tác động/rủi ro quyền riêng tư hoặc bảo vệ dữ liệu khi thích hợp |
| **Privacy by Design** | Tích hợp quyền riêng tư vào mục đích, dữ liệu, kiến trúc, vận hành và thay đổi ngay từ đầu |

**Ghi nhớ:** minh bạch về mô hình và phân tích không chỉ là nói **“có sử dụng AI”**. Người có dữ liệu cần hiểu những nguồn thông tin liên quan, mục đích, cách dùng và giới hạn của kết quả, ai nhìn thấy nó và cách phản hồi khi có sai sót. Nhóm xây dựng hệ thống phải kiểm chứng thông tin đó bằng **data lineage, model card, kiểm thử, phân quyền và quản trị vòng đời dữ liệu**.

### Tài liệu tham khảo định hướng

- [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework) — khung quản trị rủi ro và trách nhiệm khi xây dựng, triển khai, sử dụng hệ thống AI.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — quản trị rủi ro quyền riêng tư liên quan tới các hoạt động xử lý dữ liệu.
- [OECD AI Principles](https://oecd.ai/en/ai-principles) — các nguyên tắc định hướng AI đáng tin cậy, gồm minh bạch và khả năng giải thích.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — ví dụ một khung pháp luật về xử lý dữ liệu cá nhân, minh bạch và một số trường hợp ra quyết định tự động; chỉ áp dụng khi có phạm vi và điều kiện tương ứng.

> **Lưu ý áp dụng:** bài học cung cấp phương pháp kỹ thuật và thiết kế vì quyền riêng tư, không phải ý kiến pháp lý hoặc kết luận rằng một mô hình cụ thể tuân thủ. Yêu cầu về thông báo, giải thích, cơ sở xử lý, quyền, quyết định tự động, lưu giữ/xóa và đánh giá tác động phụ thuộc luật, hợp đồng, loại dữ liệu, vai trò các bên và hệ quả thực tế. Mọi ví dụ và lời thông báo cần được đối chiếu với hệ thống, người nhận và bằng chứng hiện hành trước khi công bố.
