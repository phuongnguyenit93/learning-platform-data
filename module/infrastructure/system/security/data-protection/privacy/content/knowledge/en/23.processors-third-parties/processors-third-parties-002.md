# Đánh giá privacy trước khi tích hợp

Nền tảng học tập muốn bổ sung một dịch vụ AI để gợi ý khóa học và tóm tắt bài làm. Nhóm sản phẩm nhận được bản demo hấp dẫn; nhà cung cấp khẳng định “dữ liệu được mã hóa và tuân thủ các tiêu chuẩn bảo mật”. Kỹ sư chỉ cần thêm API key và gọi endpoint. Sau thử nghiệm, họ mới nhận ra request gửi cả tên, email, lịch sử học, nội dung bài tập có thông tin của người thứ ba và một số mã thiết bị; phía nhà cung cấp có thể lưu prompt để chẩn đoán lỗi, sử dụng bên xử lý phụ và vận hành ở nhiều khu vực.

Tích hợp có thể hoạt động đúng chức năng nhưng **chưa chắc phù hợp về quyền riêng tư**. Nếu dữ liệu đã ra khỏi hệ thống, việc sửa giao diện hoặc ký thêm tài liệu sau đó không tự thu hồi mọi bản sao đã hình thành.

**Đánh giá privacy trước khi tích hợp** (*privacy due diligence / pre-integration privacy review*) là quy trình xác định một nhà cung cấp, SDK, API hoặc dịch vụ bên ngoài sẽ **tiếp cận dữ liệu gì, cho mục đích nào, theo vai trò và điều kiện nào, ở đâu, trong bao lâu, với những bên nhận tiếp theo nào**, rồi quyết định có triển khai, thu hẹp, thiết kế lại, trì hoãn hoặc từ chối hay không.

Bài thuộc chương **Bên xử lý và bên thứ ba** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung đặt hoạt động tích hợp trong toàn bộ vòng đời bảo vệ dữ liệu cá nhân: **xác định mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư**.

> **Giới hạn pháp lý:** Tên gọi *controller*, *processor*, *joint controller*, *subprocessor*, “bên thứ ba”, điều kiện chuyển dữ liệu quốc tế, nghĩa vụ hợp đồng, thời hạn thông báo và ngưỡng đánh giá tác động **không giống nhau ở mọi quốc gia**. Mọi ví dụ trong bài là phương pháp quản trị và thiết kế hệ thống; phải xác định **luật, hợp đồng, hoạt động và vai trò thực tế** trước khi kết luận một tích hợp được phép. Báo cáo bảo mật, chứng chỉ, DPA hoặc ô đồng ý **không tự thay thế căn cứ xử lý và các điều kiện riêng tư**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định những tình huống phải xem xét privacy **trước khi thêm vendor, SDK, API, cloud, công cụ AI hoặc kết nối nội bộ–bên ngoài**.
2. Phân biệt bên quyết định mục đích, bên xử lý theo chỉ dẫn, bên nhận độc lập, bên cùng quyết định và bên xử lý phụ theo **thực tế hoạt động và luật áp dụng**.
3. Lập bản đồ dữ liệu từ lúc thu, gửi, truy vấn, log, lưu, tạo dẫn xuất đến xóa hoặc trả dữ liệu.
4. Đặt câu hỏi về mục đích, căn cứ, thông báo, sự đồng ý khi áp dụng, quyền, dữ liệu trẻ em, nhân viên và người thứ ba.
5. Đánh giá tính cần thiết và xây phương án **không gửi dữ liệu**, dùng dữ liệu giả, giảm trường, che hoặc tổng hợp dữ liệu.
6. Kiểm tra thỏa thuận, subprocessor, nơi xử lý, chuyển dữ liệu, thời hạn, hỗ trợ quyền và xử lý sự cố phù hợp với bối cảnh.
7. Thiết kế vòng đánh giá theo rủi ro, điều kiện kích hoạt PIA/DPIA khi cần và một **release gate** không tự cho phép khi thiếu thông tin.
8. Kiểm chứng SDK, network request, log, token, quyền truy cập, đường egress và dữ liệu thực gửi trước khi phát hành.
9. Tổ chức phê duyệt, vận hành, thay đổi, kiểm toán và **offboarding** nhà cung cấp có bằng chứng.
10. Phân tích tình huống tích hợp AI với nền tảng học tập đa tenant và đề xuất một phương án ít rủi ro hơn.

## 2. “Tích hợp” là một hoạt động dữ liệu, không chỉ một dependency

### 2.1. Những hình thức tích hợp thường gặp

Một nhà cung cấp có thể tiếp cận dữ liệu bằng nhiều cách:

- **SDK web/mobile:** chạy trong ứng dụng, đọc sự kiện, định danh thiết bị, trạng thái form hoặc metadata.
- **API server-to-server:** hệ thống gửi payload đến endpoint của đối tác.
- **Webhook/event bus:** mỗi sự kiện kích hoạt một lần chuyển dữ liệu, kể cả khi người dùng không ở trên màn hình.
- **Plugin/extension:** chạy bên trong phần mềm, trình duyệt hoặc hệ thống quản trị.
- **Cloud hosting/storage/CDN:** lưu, truyền, cache hoặc xử lý dữ liệu khi phục vụ chức năng.
- **Email/SMS/push provider:** nhận địa chỉ liên hệ, nội dung thông báo và metadata.
- **AI/search/translation:** nhận prompt, tài liệu, context hoặc tạo embedding và kết quả suy luận.
- **Analytics/advertising/fraud detection:** thu sự kiện, định danh, IP, fingerprint hoặc kết quả đánh giá.
- **Support/remote maintenance:** có quyền xem log, màn hình, database hoặc tải tệp debug.
- **Data warehouse/BI:** đồng bộ hoặc cấp quyền truy vấn dữ liệu để báo cáo.

**Không có một câu “chúng tôi chỉ gọi API” nào đủ mô tả toàn bộ hoạt động.** SDK có thể tự gửi network request, proxy ghi lại payload, nhà cung cấp có log và backup, hoặc mô hình AI tạo dữ liệu dẫn xuất.

### 2.2. Điểm tích hợp có thể là một lần hoặc liên tục

- **Một lần:** chuyển một bản ghi hoặc tệp đã xác định.
- **Theo lịch:** gửi batch dữ liệu hằng ngày/tháng.
- **Theo sự kiện:** webhook gửi khi có tiến độ, thanh toán hoặc lỗi.
- **Luồng liên tục:** SDK analytics, streaming, API pull hoặc replication.
- **Quyền truy cập duy trì:** nhà cung cấp có tài khoản support, VPN hoặc dashboard.

Ngay cả một lần gửi cũng có thể dẫn tới lưu giữ lâu dài. Với luồng liên tục, **mục đích, quyền, bên nhận và trạng thái hợp đồng có thể thay đổi giữa các lần xử lý**.

### 2.3. Đánh giá trước khi mua và trước khi bật dữ liệu thật

Có thể thực hiện đánh giá **nhiều mức**:

1. **Discovery:** xác định ứng viên và nhu cầu, chưa cấp quyền dữ liệu thật.
2. **Design review:** mô tả luồng, vai trò, rủi ro, điều kiện.
3. **Contract/technical validation:** xem thỏa thuận, kiến trúc, kiểm thử.
4. **Controlled pilot:** thử bằng dữ liệu giả hoặc dữ liệu được phép theo phạm vi.
5. **Production gate:** chỉ kích hoạt khi những điều kiện liên quan đã được chứng minh.
6. **Monitoring/change review:** tiếp tục quản lý trong suốt thời gian tích hợp.

Không bắt mọi PoC phải hoàn tất quy trình hợp đồng lớn như production, **nhưng PoC có dữ liệu thật vẫn là hoạt động xử lý cần được đánh giá phù hợp trước khi thực hiện**.

## 3. Vì sao phải đánh giá privacy riêng với security?

**Security** tập trung bảo vệ tính bí mật, toàn vẹn, sẵn sàng và chống truy cập trái phép. **Privacy** còn hỏi dữ liệu có nên được thu/chuyển, cho mục đích nào, ai được quyết định và quyền của người có dữ liệu được thực hiện ra sao.

| Tình huống | Security có thể tốt | Vấn đề privacy còn lại |
| --- | --- | --- |
| API dùng TLS, token và mã hóa lưu trữ. | Giảm nguy cơ bị nghe lén/trộm dữ liệu. | Payload có thể chứa dữ liệu không cần hoặc mục đích mới chưa được đánh giá. |
| Vendor có báo cáo kiểm toán bảo mật. | Cho thấy một số biện pháp được đánh giá trong phạm vi báo cáo. | Không tự chứng minh căn cứ xử lý, thông báo, quyền, subprocessor hoặc hạn lưu phù hợp. |
| Dashboard chỉ cho admin doanh nghiệp đăng nhập. | Có xác thực và phân quyền. | Admin có thể xem dữ liệu của người lao động ngoài nhiệm vụ hoặc quá chi tiết. |
| AI provider cam kết mã hóa prompt. | Bảo vệ nội dung khi truyền/lưu. | Prompt vẫn có thể được lưu, dùng để cải tiến model hoặc gửi bên xử lý phụ theo điều kiện. |
| Kho dữ liệu đặt trong vùng được chọn. | Có thể đáp ứng yêu cầu kỹ thuật/vị trí cụ thể. | Log, support, CDN, backup hoặc truy cập từ vùng khác vẫn cần xem xét. |

**Một tích hợp có thể được bảo mật nhưng vẫn không phù hợp về giới hạn mục đích hoặc tính cần thiết.**

## 4. Bước đầu tiên: xác định nhu cầu và phương án ít dữ liệu hơn

### 4.1. Mô tả vấn đề nghiệp vụ

Trước khi đánh giá nhà cung cấp, hỏi:

1. Chức năng cần giải quyết vấn đề gì?
2. Kết quả mong muốn có cần **dữ liệu cá nhân thật** không?
3. Có giải pháp nội bộ hoặc dùng dữ liệu tổng hợp được không?
4. Có thể xử lý trên thiết bị hoặc trong môi trường do tổ chức kiểm soát không?
5. Nếu cần vendor, cần dữ liệu, action và thời gian truy cập nào?
6. Nếu không tích hợp, hậu quả nghiệp vụ là gì và có cách thay thế không?

Một bản đề nghị “tích hợp AI để tăng hiệu quả” chưa đủ. Cần chỉ rõ **AI làm gì, trên dữ liệu nào và kết quả sẽ được dùng vào quyết định nào**.

### 4.2. “Đang có dữ liệu” không chứng minh cần chia sẻ

Nền tảng có email và lịch sử học để cấp tài khoản/ghi tiến độ. Điều đó **không tự cho phép** gửi toàn bộ lịch sử cho công cụ gợi ý hoặc bên marketing.

### 4.3. So sánh phương án

| Phương án | Dữ liệu rời hệ thống? | Lợi ích có thể có | Hạn chế/rủi ro cần xem |
| --- | --- | --- | --- |
| Không tích hợp | Không phát sinh đường mới. | Giữ kiểm soát nguồn. | Có thể thiếu tính năng. |
| Dữ liệu giả để đánh giá API | Không cần dữ liệu người dùng thật. | Kiểm thử chất lượng, latency, hợp đồng API. | Không mô phỏng mọi trường hợp. |
| Gửi một mô tả ngắn do người học chọn | Ít dữ liệu hơn lịch sử đầy đủ. | Có thể đủ để gợi ý khóa. | Vẫn cần căn cứ/điều kiện và giới hạn bên nhận. |
| Gửi dữ liệu tổng hợp có đánh giá | Có thể giảm liên kết cá nhân. | Hữu ích với phân tích nhóm. | Nhóm nhỏ có thể tái nhận diện. |
| Gửi tập trường tối thiểu theo nhiệm vụ | Có dữ liệu thật nhưng scope hẹp. | Có thể đáp ứng chức năng nâng cao. | Cần kiểm soát vai trò, quyền, log, retention. |
| Gửi toàn bộ hồ sơ và bài làm | Lượng dữ liệu lớn. | Tiện cho developer. | Dễ vượt nhu cầu, tạo bản sao, rủi ro khó đảo ngược. |

**Tối thiểu hóa là quyết định thiết kế upstream**, không chỉ bước xóa trường khỏi log sau khi đã gửi.

## 5. Xác định vai trò thực tế giữa tổ chức và nhà cung cấp

### 5.1. Không dựa vào nhãn thương mại

Một nhà cung cấp có thể gọi mình là “processor” trong tài liệu bán hàng, nhưng muốn dùng mọi prompt khách hàng để phát triển sản phẩm của họ. Việc **tự quyết định mục đích và phương tiện thiết yếu** có thể ảnh hưởng phân loại vai trò theo luật áp dụng.

### 5.2. Những quan hệ cần phân tích

| Dạng quan hệ có thể có | Dấu hiệu minh họa | Câu hỏi cần quyết định |
| --- | --- | --- |
| Bên quyết định mục đích | Quyết định dữ liệu dùng để làm gì, đối tượng nào và điều kiện chủ yếu. | Pháp nhân nào chịu trách nhiệm gì theo luật? |
| Bên xử lý theo chỉ dẫn | Chỉ xử lý trong phạm vi dịch vụ/điều kiện chỉ dẫn được phép. | Có ràng buộc dùng tiếp và hỗ trợ quyền không? |
| Bên nhận độc lập | Nhận dữ liệu rồi thực hiện mục đích của chính mình. | Căn cứ/điều kiện cho từng phía và chia sẻ là gì? |
| Các bên cùng quyết định | Cùng xác định một số mục đích/phương tiện thiết yếu. | Phân chia nghĩa vụ và thông tin tới cá nhân thế nào? |
| Bên xử lý phụ | Được bên xử lý chính dùng cho một phần dịch vụ. | Cơ chế thông báo/phê duyệt và nghĩa vụ tương ứng? |

Đây là **khung tư duy**, không phải định nghĩa pháp lý áp dụng nguyên vẹn trong mọi chế độ. Một vendor cũng có thể thực hiện nhiều hoạt động với **vai trò khác nhau theo từng mục đích**.

### 5.3. Câu hỏi để nhận diện hoạt động dùng riêng

- Vendor có quyền dùng dữ liệu để **đào tạo mô hình hoặc xây sản phẩm mới** không?
- Có được kết hợp dữ liệu từ khách hàng khác không?
- Có quyền quảng cáo, phân tích thị trường hoặc bán/chia sẻ tiếp không?
- Ai quyết định thời hạn giữ prompt, log hoặc bản xuất?
- Có thể yêu cầu dừng xử lý/xóa và được thực hiện theo cơ chế nào?
- Vendor có xử lý yêu cầu quyền trực tiếp hay chỉ theo chỉ dẫn?
- Nếu khách hàng ngừng dịch vụ, vendor còn mục đích riêng nào phải giải thích không?

**Không có câu trả lời rõ** là lý do để tiếp tục đánh giá, không phải mặc định mọi việc được phép.

## 6. Lập bản đồ dữ liệu trước tích hợp

### 6.1. Dữ liệu “gửi đi” có nhiều nguồn

Một request API có thể chứa:

- Các trường mà người dùng nhập.
- Thông tin hồ sơ đã lưu.
- Dữ liệu context lấy từ hệ thống khác.
- Metadata mặc định từ SDK, URL, header hoặc cookie.
- Event lỗi hoặc thông tin thiết bị.
- Nội dung file người dùng tải lên.
- Dữ liệu suy luận từ sản phẩm.
- Secret/token trong cấu hình hoặc log nếu có lỗi thiết kế.

### 6.2. Không dừng ở request body

Cần xem **response, retry, log, queue, cache, dữ liệu tạm, backup và hệ thống hỗ trợ**. Một vendor có thể không giữ payload trong database chính nhưng vẫn lưu vào trace, ticket hỗ trợ hoặc hệ thống phòng chống lạm dụng.

### 6.3. Sơ đồ data flow minh họa

~~~mermaid
flowchart TD
    U["Người học: hồ sơ, bài tập, lựa chọn"] --> F["Web/Mobile + SDK"]
    F --> API["API nền tảng học tập"]
    API --> DB["Nguồn hồ sơ và tiến độ"]
    API --> MAP["Data mapping + purpose/rights gate"]
    DB --> MAP
    MAP --> MIN["Giảm dữ liệu và lọc trường"]
    MIN --> OUT["Egress proxy / API adapter"]
    OUT --> V["Vendor chính"]
    V --> LOG["Log, cache, backup theo điều kiện"]
    V --> SUB["Subprocessor hoặc dịch vụ hỗ trợ"]
    V --> RESULT["Kết quả/gợi ý/dữ liệu suy luận"]
    RESULT --> API
    A["Policy + contract + review + retention"] -.-> MAP
    A -.-> OUT
    A -.-> V
    A -.-> SUB
~~~

Mọi mũi tên là **khả năng cần xác minh**, không phải khẳng định hệ thống nào cũng có luồng đó. Đánh giá phải xác định **nơi xử lý thật và ai được truy cập**, kể cả công cụ quản trị nội bộ của vendor.

### 6.4. Ma trận field-to-recipient

| Trường/nguồn | Mục đích ứng viên | Có thật cần gửi? | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| Tên người học | Giao diện cá nhân hóa | Thường cần xem lại trước khi gửi. | Có thể dùng mã tạm hoặc không gửi? |
| Email | Đăng nhập/liên lạc | Không mặc định cần cho AI gợi ý. | Có bị vendor lưu hoặc dùng tiếp không? |
| Chủ đề người học chọn | Gợi ý bài học | Có thể cần ở mức tối thiểu. | Có nội dung nhạy cảm được nhập tự do không? |
| Lịch sử học chi tiết | Gợi ý dựa trên hành vi | Cần thẩm định riêng. | Có thể thay bằng các chủ đề tổng hợp? |
| Nội dung bài làm | Phản hồi/chấm bài | Tác động cao hơn. | Có người thứ ba, file nhạy cảm, dữ liệu trẻ? |
| Mã tenant | Phân cách nguồn | Có thể cần dạng mã scoped. | Tránh dùng mã định danh toàn hệ thống. |
| IP/thiết bị | An ninh hoặc telemetry | Không tự cần cho chức năng AI. | SDK/vendor có tự thu metadata không? |
| Embedding và điểm suy luận | Kết quả của vendor | Dữ liệu mới cần quản lý. | Liên kết cá nhân, thời hạn, quyền, độ chính xác. |

**Bỏ tên chưa chắc đã ẩn danh hóa** khi dữ liệu còn các mã nối, thuộc tính hiếm hoặc nguồn kết hợp.

## 7. Mục đích và căn cứ xử lý phải được xác định riêng

### 7.1. “Tính năng mới” có thể là mục đích mới

Nếu dữ liệu tiến độ vốn được dùng để giúp học viên tiếp tục bài, gửi dữ liệu sang AI để phân loại “nguy cơ không hoàn thành” là hoạt động khác, có thể có tác động đáng kể. Cần xác định **mục đích, điều kiện hợp pháp, thông báo, quyền và rủi ro**, không chỉ xem schema tương tự.

### 7.2. Không gộp marketing vào dịch vụ chính

Một SDK analytics cung cấp thống kê lỗi đồng thời có tính năng advertising attribution. Hai chức năng có thể thu trường và dùng dữ liệu khác nhau. **Không dựa vào nhu cầu đo lỗi để tự bật quảng cáo/retargeting** nếu điều kiện áp dụng không được đáp ứng.

### 7.3. Đồng ý không tự giải quyết mọi vấn đề

Khi hoạt động thực sự dựa vào sự đồng ý theo luật:

- Cần xem điều kiện của việc lựa chọn, nội dung được thông tin và tính hợp lệ theo bối cảnh.
- Phạm vi phải rõ mục đích, dữ liệu và bên nhận khi cần.
- Cần cơ chế thay đổi/rút lại theo quy định áp dụng.
- Backend và vendor phải thực thi, không chỉ đổi một checkbox giao diện.

Nhưng **không phải mọi xử lý đều cần consent**, và ô “Tôi đồng ý với chính sách” không tự hợp thức hóa mọi mục đích.

### 7.4. Quyền của cá nhân ảnh hưởng luồng vendor

Khi một hoạt động phải bị dừng/hạn chế theo quyết định quyền hợp lệ, cần biết **job, queue, API, log và vendor** nào đang xử lý cho mục đích liên quan. Không được để service account tiếp tục gọi vendor chỉ vì token kỹ thuật còn hiệu lực.

## 8. Minh bạch: người dùng cần biết gì về tích hợp?

### 8.1. Thông báo phải khớp luồng thực tế

Một câu “dữ liệu được dùng để cải thiện trải nghiệm” không giải thích rõ việc **nội dung bài làm được gửi tới dịch vụ AI bên ngoài để tạo phản hồi tự động** nếu đây là cách dùng quan trọng.

Tùy luật và bối cảnh, thông báo có thể cần phản ánh:

- Bên chịu trách nhiệm và các loại bên nhận.
- Loại dữ liệu và mục đích cụ thể.
- Căn cứ và điều kiện liên quan.
- Việc dùng AI, suy luận hoặc quyết định tự động khi quan trọng.
- Thời hạn hoặc tiêu chí lưu.
- Chuyển dữ liệu hoặc những yếu tố khác bắt buộc theo luật.
- Quyền và cách liên hệ/thay đổi lựa chọn khi áp dụng.

### 8.2. Thông báo theo ngữ cảnh

Ví dụ cạnh nút **Nhận gợi ý từ AI**:

> “Nếu bật tính năng, các chủ đề bạn chọn cùng [những dữ liệu học tập được xác định] sẽ được xử lý để tạo gợi ý. [Xem bên xử lý, cách dùng dữ liệu, thời hạn và quyền liên quan].”

Đây là **mẫu cần điền theo thực tế**. Không được viết “AI chỉ xem chủ đề” nếu hệ thống cũng gửi lịch sử học, email hoặc đoạn nội dung tài liệu.

### 8.3. Với SDK chạy trước khi người dùng thao tác

Nếu SDK bắt đầu gửi định danh thiết bị ngay lúc mở ứng dụng, thông báo chỉ xuất hiện ở bước sau có thể **không đúng thời điểm** cho hoạt động đó. Cần đánh giá lại thứ tự khởi tạo SDK, cấu hình thu và điều kiện cho từng loại dữ liệu.

## 9. Phân loại rủi ro tích hợp

Không có điểm số duy nhất áp dụng cho mọi tổ chức. Có thể xem nhiều chiều và dùng **mức rủi ro để điều phối độ sâu đánh giá**, không dùng để miễn nghĩa vụ bắt buộc.

| Chiều đánh giá | Tín hiệu cần xem |
| --- | --- |
| Dữ liệu | Định danh trực tiếp, hành vi chi tiết, dữ liệu nhạy cảm, dữ liệu trẻ em/người thứ ba. |
| Quy mô | Số người, số trường, tần suất, thời hạn xử lý, số bên nhận. |
| Mục đích | Hỗ trợ chức năng, phân tích, quảng cáo, chấm điểm, dự đoán, ra quyết định. |
| Bên nhận | Vai trò, số subprocessor, quyền dùng riêng, khả năng xóa/giám sát. |
| Chuyển dữ liệu | Vị trí lưu, truy cập từ xa, luồng quốc tế và điều kiện pháp lý. |
| Khả năng đảo ngược | Một lần gửi, dữ liệu công khai, mô hình đã học, backup khó xóa. |
| Tác động cá nhân | Tiết lộ, theo dõi, phân biệt đối xử, sai kết quả, mất quyền kiểm soát. |
| Kiến trúc | SDK chạy nền, wildcard egress, credential rộng, log full payload. |
| Quyền và lưu/xóa | Có thể đáp ứng DSAR, dừng, sửa, xóa hoặc hạn chế theo yêu cầu không? |
| Chất lượng quản trị | Hồ sơ thiếu, hợp đồng không rõ, vendor thay đổi không thông báo. |

### 9.1. Ví dụ về nhóm tình huống

- **Tác động có thể thấp hơn:** dịch vụ kiểm tra uptime chỉ nhận status kỹ thuật không chứa dữ liệu cá nhân theo thiết kế đã xác minh.
- **Cần xem kỹ:** dịch vụ email nhận địa chỉ liên hệ và nội dung thông báo của người học.
- **Cần đánh giá sâu hơn:** AI nhận bài làm tự do, hồ sơ học và tạo nhãn suy luận liên kết với người học.
- **Cần kiểm soát đặc biệt:** nhà cung cấp truy cập dữ liệu trẻ em, dữ liệu tác động cao hoặc được kết nối liên tục qua quyền quản trị rộng.

Tên nhóm chỉ để **phân luồng nội bộ**. Không xác định tính hợp pháp hay ngưỡng đánh giá bắt buộc.

## 10. PIA/DPIA và đánh giá tác động

### 10.1. Đánh giá vendor khác với đánh giá tác động xử lý

**Vendor due diligence** xem năng lực, hợp đồng, bên nhận và rủi ro đối tác. **PIA/DPIA hoặc quy trình tương ứng** tập trung vào hoạt động xử lý, mục đích, tính cần thiết, tác động tới cá nhân và biện pháp giảm rủi ro.

Một vendor an toàn vẫn có thể được dùng cho **mục đích không phù hợp**, nên không thay thế đánh giá tác động khi cần.

### 10.2. Khi nào cân nhắc đánh giá sâu?

Các tín hiệu có thể gồm:

- Dữ liệu trẻ em hoặc thông tin có độ nhạy cảm cao theo luật áp dụng.
- Theo dõi thường xuyên hoặc kết hợp nhiều nguồn cá nhân.
- Tạo hồ sơ suy luận, điểm rủi ro hoặc quyết định ảnh hưởng đáng kể.
- Chia sẻ rộng với nhiều bên, khó quản lý chuyển tiếp.
- Chuyển dữ liệu tới bối cảnh pháp lý/địa điểm mới.
- Xử lý với số lượng lớn hoặc thời gian kéo dài.
- Không dễ thực hiện quyền, sửa sai hoặc xóa dữ liệu.
- Bản sao hoặc model có khả năng ghi nhớ thông tin khó thu hồi.

**Tín hiệu không tự đồng nghĩa luật nào cũng bắt DPIA**, nhưng cần xác định ngưỡng thực tế và người có thẩm quyền trước triển khai.

### 10.3. Những câu hỏi của đánh giá tác động

1. Lợi ích và mục đích cụ thể đối với người dùng là gì?
2. Có thể đạt bằng dữ liệu ít hơn hoặc công nghệ khác không?
3. Cá nhân kỳ vọng dữ liệu sẽ được dùng thế nào?
4. Dữ liệu nhạy cảm hoặc nhóm dễ bị tổn thương chịu tác động gì?
5. Nếu vendor lỗi, lộ, dùng sai hoặc suy luận sai, ai bị ảnh hưởng?
6. Những rủi ro nào không thể khắc phục chỉ bằng mã hóa?
7. Cơ chế quyền, thông báo, sửa/xóa và giám sát có vận hành được không?
8. Có cần từ chối hoặc thay cấu trúc tích hợp thay vì chấp thuận có điều kiện?

## 11. Thẩm định kỹ thuật và bảo mật nhà cung cấp

Security review là **một phần**, không phải toàn bộ privacy review.

### 11.1. Kiểm soát cần xem

| Lĩnh vực | Câu hỏi |
| --- | --- |
| Danh tính và quyền | Có MFA, nguyên tắc quyền tối thiểu, tài khoản support riêng và hạn truy cập không? |
| Mã hóa | Dữ liệu được bảo vệ khi truyền và lưu như thế nào? Khóa do ai quản lý? |
| Phân cách khách hàng | Có cô lập tenant/workspace, test truy cập chéo hoặc lẫn log không? |
| Logging | Log có chứa prompt, header, token hoặc dữ liệu cá nhân gốc không? |
| Retention | Các loại dữ liệu, log, file, backup được giữ và dọn thế nào? |
| Incident | Phát hiện, điều phối, xác nhận scope và hỗ trợ nghĩa vụ ra sao? |
| Bên phụ | Subprocessor nào nhận dữ liệu và quy trình thay đổi thế nào? |
| Môi trường | Production, support, dev, test có dùng dữ liệu khách hàng thật không? |
| Offboarding | Có thể hủy quyền, xóa/trả dữ liệu và nhận bằng chứng phù hợp không? |
| Independent assurance | Báo cáo kiểm toán/chứng nhận nói về **phạm vi cụ thể nào**, thời kỳ nào và ngoại lệ gì? |

### 11.2. Đọc đúng phạm vi báo cáo

Một báo cáo nói về **hệ thống A** không tự bao phủ **dịch vụ AI B**, module mới, subprocessor khác hoặc giai đoạn phát triển. Cần xem phiên bản, thời kỳ, hệ thống, các ngoại lệ và biện pháp xử lý.

### 11.3. Không yêu cầu chứng chỉ như lối tắt

Chứng chỉ và báo cáo độc lập có thể hữu ích để ưu tiên đánh giá, nhưng không nên coi **thiếu một logo là bằng chứng chắc chắn không an toàn** hoặc **có logo là bằng chứng tuân thủ mọi yêu cầu privacy**.

## 12. Hợp đồng, DPA và giới hạn sử dụng dữ liệu

### 12.1. Những điều khoản nên được xem xét

Tùy luật và quan hệ, hồ sơ hợp đồng có thể cần xác định:

- Bên ký, vai trò và mục đích/phạm vi dịch vụ.
- Danh mục dữ liệu và nhóm người có dữ liệu.
- Chỉ dẫn được phép và cách dùng **bị cấm**.
- Điều kiện về bảo mật, quyền truy cập và nhân sự.
- Subprocessor, thông báo/thẩm quyền phê duyệt thay đổi.
- Chuyển dữ liệu, địa điểm xử lý và các điều kiện bổ sung.
- Hỗ trợ yêu cầu quyền của chủ thể và yêu cầu của cơ quan có thẩm quyền.
- Thông báo sự cố, hợp tác điều tra và khắc phục.
- Retention, backup, xóa/trả khi kết thúc.
- Kiểm toán, bằng chứng, change management.
- Quyền dùng dữ liệu để cải tiến, phân tích, AI training hoặc mục đích riêng.
- Trách nhiệm, cơ chế chấm dứt và xử lý sự kiện không phù hợp.

### 12.2. DPA không tự tạo quyền chia sẻ

Một **data processing agreement** có thể quy định trách nhiệm hai bên theo một quan hệ nhất định, nhưng **không biến dữ liệu thu cho mục đích A thành dữ liệu được phép chuyển cho mục đích B**.

### 12.3. Xem thực tế trái với hợp đồng

Nếu hợp đồng ghi “không lưu prompt”, nhưng network trace, log, tài liệu kỹ thuật hoặc điều kiện dịch vụ cho thấy prompt có thể được giữ cho support, cần **làm rõ và giải quyết mâu thuẫn trước khi gửi dữ liệu thật**.

### 12.4. Thẩm quyền và điều kiện thay đổi

Vendor có thể sửa terms hoặc cấu hình trong thời gian hợp đồng. Cần xác định ai chịu trách nhiệm phát hiện và khi nào phải **dừng/chặn luồng** đến khi điều kiện mới được đánh giá.

## 13. Subprocessor và chuỗi bên nhận

### 13.1. Nhà cung cấp chính chưa phải điểm cuối

Một nhà cung cấp AI có thể dùng:

- Cloud hosting.
- Dịch vụ logging/observability.
- Hệ thống chống lạm dụng.
- Nhà cung cấp hỗ trợ kỹ thuật.
- Nhà cung cấp mô hình nền.
- Công cụ phân tích hiệu năng.
- Bên lưu trữ backup hoặc xử lý dữ liệu ở khu vực khác.

**Mục tiêu không phải chỉ đếm số nhà cung cấp**, mà là biết ai **thực sự nhận hoặc truy cập loại dữ liệu nào cho mục đích gì**.

### 13.2. Các câu hỏi tối thiểu

1. Danh sách và vai trò subprocessor hiện tại là gì?
2. Họ nhận nội dung gốc, metadata hay chỉ dịch vụ hạ tầng?
3. Có quyền dùng riêng hoặc chuyển tiếp không?
4. Được thông báo/tham vấn/phê duyệt thay đổi theo cơ chế nào?
5. Điều kiện bảo mật, quyền, lưu và xóa có đi theo chuỗi không?
6. Có thể truy vết và phối hợp khi xảy ra sự cố không?
7. Khi chấm dứt, dữ liệu của bên phụ được xử lý thế nào?

### 13.3. Thay đổi bên xử lý phụ là trigger review

Nếu vendor thêm dịch vụ phân tích sự kiện mới, không chỉ hỏi “dịch vụ có uy tín không?”. Cần xem **loại dữ liệu mới, mục đích, nơi xử lý, thời hạn và thỏa thuận phù hợp**. Trong một số trường hợp, cần yêu cầu thay đổi cấu hình hoặc không tiếp tục gửi dữ liệu.

## 14. Chuyển dữ liệu qua khu vực pháp lý

### 14.1. Nơi đặt server chỉ là một phần của câu chuyện

Dữ liệu có thể được lưu ở khu vực A, nhưng support từ khu vực B truy cập, log được gom ở khu vực C hoặc backup ở nơi khác. Cần mô tả **đường đi thực và quyền tiếp cận**, không chỉ chọn một region trên dashboard.

### 14.2. Thông tin phải thu thập

- Nơi lưu dữ liệu chính và bản sao.
- Nơi xử lý request, inference, log hoặc support.
- Quyền truy cập từ xa xuyên khu vực.
- Bên phụ và điều kiện chuyển tiếp.
- Căn cứ/cơ chế chuyển dữ liệu theo luật áp dụng nếu cần.
- Khả năng hạn chế region hoặc xử lý nội bộ.
- Nghĩa vụ về thông báo, hợp đồng hoặc đánh giá bổ sung.

### 14.3. Không kết luận pháp lý từ tên quốc gia

Một địa điểm hay vendor không tự luôn “được phép” hoặc “bị cấm” cho mọi loại dữ liệu. Cần **đúng chế độ pháp lý, loại chuyển giao, vai trò, mục đích và điều kiện thực tế**.

## 15. Dữ liệu trẻ em, người lao động và người thứ ba

### 15.1. Trẻ em và người đại diện

Nếu dịch vụ học có trẻ em, cần xác định điều kiện theo luật áp dụng đối với **thông báo, lựa chọn, đại diện, giới hạn dữ liệu và mục đích**. Không tự suy rằng một checkbox của tài khoản người lớn đủ cho mọi nội dung trẻ em xuất hiện trong file.

### 15.2. Người lao động

Dữ liệu học tập của nhân viên có thể được dùng để **báo cáo đào tạo** hoặc bị mở rộng sang **giám sát năng suất**. Bối cảnh quan hệ lao động và chênh lệch quyền lực khiến việc giả định mọi lựa chọn đều tự do cần được xem xét theo luật/căn cứ thực tế.

### 15.3. Dữ liệu người thứ ba trong file

Một ảnh chụp bài làm có thể chứa tên, câu chuyện hoặc email của người khác. Người tải tệp có thể không có quyền quyết định việc gửi toàn bộ dữ liệu đó cho vendor AI.

Nên:

- Hướng dẫn che nội dung không cần trước upload.
- Hạn chế file loại/size và dữ liệu nhạy cảm khi phù hợp.
- Có bước giảm hoặc biên tập nội dung ở nơi đủ kiểm soát.
- Đánh giá nguồn, mục đích, bên nhận và nghĩa vụ về thu gián tiếp.
- Không đưa mọi tệp vào AI chỉ vì có nút “Tóm tắt”.

### 15.4. Dữ liệu suy luận cũng có thể là dữ liệu cá nhân

Một nhãn “nguy cơ bỏ học” gắn với người học có thể ảnh hưởng quyết định và quyền. Không gọi dữ liệu đó “phi cá nhân” chỉ vì do thuật toán tạo ra.

## 16. Đánh giá các loại tích hợp phổ biến

### 16.1. SDK analytics và quảng cáo

Rủi ro: khởi tạo trước thông báo/lựa chọn khi điều kiện áp dụng, định danh thiết bị, theo dõi giữa nhiều màn hình, gửi URL chứa ID, sự kiện nhập form hoặc phân tích hành vi.

Kiểm tra:

- SDK khởi tạo khi nào?
- Có thu mặc định kể cả chưa bật tính năng không?
- Payload gồm trường nào trên từng nền tảng?
- Có quảng cáo, fingerprint hoặc mục đích riêng không?
- Có thể tắt tính năng, giới hạn trường và kiểm chứng network không?
- Có quản lý retention và quyền ở bên nhận không?

### 16.2. Email/SMS/push provider

Rủi ro: nội dung thông báo tiết lộ khóa học nhạy cảm, metadata liên lạc, gửi nhầm, nhiều danh sách marketing và bảo lưu dữ liệu sau khi kết thúc.

Kiểm tra **phân biệt thông báo thiết yếu và quảng bá**, dữ liệu tối thiểu, quyền lựa chọn khi áp dụng, template không chứa quá nhiều thông tin, danh sách nhận đúng và chặn gửi sau khi điều kiện mục đích kết thúc.

### 16.3. Cloud hosting/storage/CDN

Rủi ro: bucket công khai, log access chứa ID, backup ở vùng khác, quyền support quá rộng hoặc dùng dữ liệu thật trong staging.

Kiểm tra location, quyền, khóa, log, backup, lifecycle, dữ liệu thử và đường offboarding; không chỉ xem endpoint chính.

### 16.4. AI/LLM và công cụ dịch/tóm tắt

Rủi ro: prompt, context, file, embedding, log, output sai hoặc tiết lộ dữ liệu, training, subprocessor, cache và công cụ retrieval ngoài scope.

Kiểm tra mục đích, input tối thiểu, điều kiện không dùng dữ liệu cho mục đích riêng khi cần, quyền đối với dữ liệu dẫn xuất, khả năng dừng/xóa, kiểm thử prompt leakage và **quyền truy xuất tài liệu theo tenant/purpose**.

### 16.5. Fraud detection và fingerprinting

Rủi ro: thu thuộc tính thiết bị, hành vi, vị trí hoặc tín hiệu có thể liên kết nhiều nguồn; phân loại sai có thể gây cản trở tiếp cận dịch vụ.

Đánh giá cần thiết, tương xứng, minh bạch, căn cứ, tính chính xác, quyền, tác động và lựa chọn công nghệ ít dữ liệu hơn. Không kết luận “an ninh” tự cho phép mọi dạng theo dõi.

### 16.6. Nhà cung cấp hỗ trợ/remote access

Rủi ro: chia sẻ màn hình chứa dữ liệu người học, tải log production, dùng tài khoản chung, session recording và bản sao trong ticket.

Thiết kế **truy cập tạm thời, least privilege, kênh hỗ trợ kiểm soát, che trường, log phù hợp, thu hồi và xử lý bản xuất**; không để một yêu cầu support mở quyền admin vĩnh viễn.

## 17. Kiểm soát dữ liệu đầu vào, output và telemetry

### 17.1. Không để serializer xuất mọi trường

Một mẫu `JSON.stringify(user)` có thể vô tình gửi email, số điện thoại hoặc cờ nhạy cảm do model mở rộng. Ưu tiên **allowlist được kiểm chứng bằng contract test**.

### 17.2. Đầu vào người dùng tự do

Prompt hoặc file bài tập có thể chứa dữ liệu ngoài dự kiến. Với input tự do, chỉ lọc vài trường metadata **chưa đủ**. Cần đánh giá rủi ro nội dung, hướng dẫn người dùng, giới hạn mục đích, biện pháp giảm thông tin và xử lý phát hiện ngoài phạm vi.

### 17.3. Output của vendor

Kiểm tra:

- Vendor có trả lại dữ liệu cá nhân mới hoặc thông tin của người khác không?
- Kết quả có được gắn vào hồ sơ cá nhân không?
- Ai được xem và dùng kết quả?
- Có khả năng suy luận thiếu chính xác hoặc tác động cao không?
- Kết quả được lưu, xuất, đưa vào analytics hoặc model tiếp theo như thế nào?

**Privacy review không dừng ở request gửi đi.**

### 17.4. Dữ liệu gỡ lỗi

Đừng chỉ chặn email trong request body nhưng để reverse proxy ghi nguyên URL, header, prompt hoặc file vào APM. Cần kiểm thử **mọi nơi có thể quan sát**.

## 18. Mẫu hồ sơ đánh giá trước tích hợp

Hồ sơ mẫu dưới đây cố ý có trạng thái **chưa duyệt**, để nhóm học xác định bằng chứng thực trước khi kích hoạt.

~~~yaml
integration_id: PRIV-VENDOR-DEMO-002
title: Optional learning recommendations
status: draft_not_approved
owner:
  product: learning-product-owner
  technical: learning-platform-team
  privacy: privacy-review-team
vendor:
  organization_ref: proposed-ai-provider
  service_ref: recommendation-api
  role_analysis_ref: pending
  subprocessor_register_ref: pending
  processing_locations_ref: pending
processing:
  purpose_id: optional-learning-recommendations
  necessity_assessment_ref: pending
  lawful_basis_and_conditions_ref: pending
  notice_and_choice_ref: pending
  rights_handling_ref: pending
  privacy_impact_ref: pending_if_required
data_flow:
  source_systems:
    - learning-profile-service
  proposed_input_fields:
    - selected_learning_topics
  excluded_fields:
    - email
    - phone
    - assessment_answers
    - unrelated_attachments
  output_categories:
    - course_recommendation
  telemetry_and_logs_ref: pending
  retention_and_deletion_ref: pending
  backup_and_derived_data_ref: pending
controls:
  payload_allowlist_test: required
  trusted_recipient_validation: required
  purpose_gate: required
  per_tenant_access_test: required
  logging_minimization_test: required
  stop_and_revoke_plan: required
contract:
  dpa_or_other_agreement_ref: pending_as_applicable
  purpose_and_onward_use_ref: pending
  incident_support_ref: pending
  termination_assistance_ref: pending
approval:
  decision: not_approved
  approver_ref: null
  conditions_verified_at: null
release_gate: blocked_until_review_complete
example_only: true
~~~

### 18.1. Từng tham chiếu phải có ý nghĩa

`pending` không phải checkbox để người dùng đổi thành `approved` cho đẹp. Bằng chứng cần trả lời **dữ liệu thật, vai trò, quyền, điều kiện, tác động và kiểm soát**; có owner và phiên bản khi thay đổi.

### 18.2. Không nhúng dữ liệu thật vào hồ sơ

Hồ sơ privacy có thể cần payload ví dụ, nhưng không nên sao chép bài làm, email, giấy tờ, token và prompt thật vào ticket rộng. Hãy dùng **dữ liệu giả, schema và tham chiếu an toàn**.

### 18.3. Phân biệt tình trạng hoàn tất giấy tờ và hiệu lực kỹ thuật

Có đủ tài liệu không chứng minh SDK đã cấu hình đúng, network không gửi trường thừa hoặc vendor đã tắt việc dùng dữ liệu cho mục đích riêng. Cần **release gate có bằng chứng thực thi**.

## 19. Quy trình từ yêu cầu đến quyết định

~~~mermaid
flowchart TD
    A["Đề xuất vendor/SDK/API/AI"] --> B["Nêu mục đích và so sánh phương án ít dữ liệu"]
    B --> C["Data map: nguồn, field, người, nơi nhận, lưu/xóa"]
    C --> D["Đánh giá vai trò, luật, hợp đồng, minh bạch, quyền"]
    D --> E["Sàng lọc rủi ro và PIA/DPIA khi cần"]
    E --> F["Security + subprocessor + location + technical review"]
    F --> G{"Đủ điều kiện để thử nghiệm?"}
    G -- "Chưa" --> H["Bổ sung/giảm scope/từ chối"]
    H --> B
    G -- "Có" --> I["Pilot kiểm soát, ưu tiên dữ liệu giả"]
    I --> J["Kiểm thử network, SDK, logs, quyền và output"]
    J --> K{"Luồng thực tế khớp hồ sơ?"}
    K -- "Không" --> L["Sửa code, config hoặc hợp đồng; test lại"]
    L --> J
    K -- "Có" --> M["Người có thẩm quyền quyết định release"]
    M --> N{"Được phê duyệt trong scope?"}
    N -- "Không" --> O["Không bật production"]
    N -- "Có" --> P["Bật theo scope, giám sát và review thay đổi"]
    P --> Q["Ngừng, thu hồi, xử lý bản sao khi kết thúc"]
~~~

**Review phải hoàn thành trước khi dữ liệu thật đi ra theo hoạt động dự kiến**, không chỉ trước khi tích hợp được công bố rộng. Một PoC xử lý dữ liệu thật vẫn cần đánh giá phù hợp.

## 20. Rà soát trước khi bật SDK hoặc gửi request thật

### 20.1. Chuẩn bị môi trường thử

- Dùng **dữ liệu giả** thể hiện cấu trúc nhưng không phải hồ sơ người dùng.
- Chỉ cung cấp API key dành cho môi trường test và phạm vi cần thiết.
- Chặn egress ngoài endpoint được đánh giá nếu kiến trúc cho phép.
- Tắt các plugin/feature không cần.
- Đặt log tối thiểu, không ghi full body/secret.
- Xác định cách hủy file test, kết quả và credential sau thử.
- Kiểm tra vendor có xử lý dữ liệu test cho mục đích riêng theo điều kiện nào.

### 20.2. Quan sát network chứ không chỉ UI

Một checkbox “Không dùng cho analytics” có thể không ảnh hưởng payload SDK vì cấu hình sai. Kiểm tra:

1. Khi app khởi động, có request nào đi ra?
2. Trước khi người dùng tương tác/đưa ra lựa chọn khi cần, SDK có gửi dữ liệu không?
3. Headers/query string có chứa ID hoặc token ngoài dự kiến?
4. Khi người dùng tắt tính năng, request có dừng thực tế không?
5. Khi gửi file, metadata hoặc content nào được upload?
6. Khi lỗi, có gửi thêm stack trace chứa thông tin người dùng không?
7. Khi gọi AI, có context retrieval ngoài tenant hoặc bài học không?
8. Vendor trả những trường gì, có lộ thông tin bất ngờ không?

### 20.3. Kiểm thử trạng thái đặc biệt

Đừng chỉ test luồng thành công:

- Không có quyền hoặc thiếu điều kiện xử lý.
- Người dùng không chọn tính năng tùy chọn khi áp dụng.
- Người học chuyển tenant hoặc đóng tài khoản.
- Dữ liệu có người thứ ba trong file.
- Request timeout, retry hoặc queue backlog.
- Vendor đổi endpoint hoặc cấu hình subprocessor.
- Token bị thu hồi, hợp đồng kết thúc.
- Một quyền bị thay đổi giữa lúc enqueue và lúc chạy.

## 21. Data contract và trường tối thiểu

### 21.1. Định nghĩa trước khi code

Một data contract có thể xác định:

| Nhóm | Quy tắc |
| --- | --- |
| Purpose | Chỉ gợi ý khóa theo chủ đề học do người dùng chọn. |
| Input | `topic_ids` và định danh phiên được giới hạn, nếu cần. |
| Không gửi | Email, số điện thoại, bài làm, nội dung người thứ ba, thuộc tính HR. |
| Đối tượng | Chỉ phiên có điều kiện đủ, tenant đúng. |
| Recipient | Endpoint và vai trò vendor đã đánh giá. |
| Output | Danh sách khóa gợi ý, không tạo điểm năng suất. |
| Logging | Metadata tối thiểu, không lưu prompt đầy đủ nếu không cần. |
| Retention | Quy tắc cụ thể cho input/output/log/cache theo thỏa thuận và luật. |
| Quyền | Cách dừng, điều chỉnh, truy xuất hoặc xử lý dữ liệu khi áp dụng. |
| Change trigger | Thêm trường, mục đích mới, AI training, vendor hoặc nơi xử lý đổi. |

### 21.2. Giảm nhận diện không mặc định là ẩn danh

Một ID tạm có thể vẫn liên kết với người học khi hệ thống nắm bảng ánh xạ, hoặc vendor có metadata đối chiếu. Cần xem **khả năng nhận diện trong bối cảnh**, không chỉ sự vắng mặt của tên.

### 21.3. Không dùng “không lưu” làm lời hứa tuyệt đối

Nếu vendor có cache, audit hoặc backup, cần mô tả đúng **loại dữ liệu, mục đích, tiêu chí lưu và khả năng xóa**, không hứa “mọi byte biến mất ngay” khi chưa kiểm chứng.

## 22. Kiến trúc điểm chặn trước vendor

### 22.1. Tách business logic khỏi vendor adapter

Thay vì nhiều service gọi trực tiếp bằng API key rộng, có thể dùng một **adapter hoặc egress gateway** để:

- Giới hạn endpoint/bên nhận được phép.
- Áp dụng data contract.
- Tách purpose và tenant.
- Kiểm tra trạng thái quyền/lựa chọn liên quan.
- Loại trường không cần.
- Quản lý token và rate limit.
- Ghi audit metadata.
- Dừng hoặc chuyển sang phương án an toàn khi review chưa hoàn tất.

### 22.2. Gateway không thay hoàn toàn legal review

Một gateway có thể chặn field ngoài allowlist, nhưng không tự biết một mục đích đã đủ căn cứ hoặc thông báo theo luật. Cần **kết nối quy tắc kỹ thuật với quyết định chuyên môn** có version/owner.

### 22.3. Không cho caller tự khai mọi điều kiện

Không tin request từ client như `privacyApproved=true` hoặc `consent=true` làm căn cứ. Những thông tin cần được lấy từ **nguồn quyền/mục đích đáng tin cậy và được kiểm tra theo phạm vi**.

## 23. Pseudocode gate cho tích hợp

~~~typescript
type IntegrationDecision =
  | { effect: "deny"; reason: string }
  | { effect: "review"; reason: string }
  | {
      effect: "allow";
      recipientId: string;
      purposeId: string;
      allowedFields: string[];
    };

type ApprovedIntegration = {
  status: "draft" | "approved" | "suspended" | "revoked";
  recipientId: string;
  purposeId: string;
  schemaVersion: string;
  allowedFields: string[];
  validUntilMs: number;
};

function evaluateVendorDelivery(input: {
  policy: ApprovedIntegration | null;
  trustedRecipientId: string;
  trustedPurposeId: string;
  actualSchemaVersion: string;
  nowMs: number;
  processingConditionsMet: boolean;
  applicableSubjectRestrictionsApplied: boolean;
  vendorConditionsStillValid: boolean;
}): IntegrationDecision {
  // Mẫu kiểm soát kỹ thuật, KHÔNG phải bộ máy suy luận căn cứ pháp lý.
  // Toàn bộ trạng thái phải do backend/nguồn tin cậy xác minh.
  const p = input.policy;
  if (p === null || p.status !== "approved") {
    return { effect: "deny", reason: "integration_not_approved" };
  }
  if (!input.processingConditionsMet ||
      !input.applicableSubjectRestrictionsApplied) {
    return { effect: "deny", reason: "privacy_conditions_unmet" };
  }
  if (!input.vendorConditionsStillValid) {
    return { effect: "review", reason: "vendor_condition_changed" };
  }
  if (input.nowMs >= p.validUntilMs) {
    return { effect: "deny", reason: "integration_expired" };
  }
  if (p.recipientId !== input.trustedRecipientId ||
      p.purposeId !== input.trustedPurposeId) {
    return { effect: "deny", reason: "scope_mismatch" };
  }
  if (p.schemaVersion !== input.actualSchemaVersion) {
    return { effect: "review", reason: "schema_change" };
  }
  return {
    effect: "allow",
    recipientId: p.recipientId,
    purposeId: p.purposeId,
    allowedFields: p.allowedFields
  };
}
~~~

**Hàm chỉ trả ranh giới được phép**, chưa lọc dữ liệu thực tế. PEP phải xây payload theo allowlist, kiểm tra resource/tenant/bản ghi, bảo vệ kênh, xử lý race condition và từ chối field ngoài scope **trước khi gửi dữ liệu**.

### 23.1. Đừng đánh đồng “allow” với hợp pháp

`effect: "allow"` chỉ có ý nghĩa trong phạm vi **chính sách đã được xây và kiểm chứng đúng**. Nếu hồ sơ pháp lý thiếu, tính cần thiết sai hoặc bên nhận dùng dữ liệu trái thỏa thuận, kết quả kỹ thuật có thể không đủ.

### 23.2. Quyền có thể đổi trong queue

Một job được enqueue khi tính năng còn được phép nhưng chạy sau khi người học thay lựa chọn hoặc vendor bị đình chỉ. Với hoạt động phù hợp, cần **kiểm tra trạng thái hiện hành tại thời điểm thực thi**, không chỉ lúc enqueue.

## 24. Bản ghi kiểm thử và bằng chứng trước phát hành

### 24.1. Mẫu manifest kiểm tra

~~~json
{
  "review_id": "VENDOR-REVIEW-DEMO-002",
  "integration_id": "PRIV-VENDOR-DEMO-002",
  "build_ref": "example-build-not-real",
  "purpose_ref": "optional-learning-recommendations",
  "recipient_ref": "proposed-ai-provider",
  "test_data": "synthetic_only",
  "expected_fields": ["selected_learning_topics"],
  "observed_fields": ["selected_learning_topics"],
  "unexpected_personal_data_detected": false,
  "network_targets_ref": "DEMO-TEST-TRACE-REFERENCE",
  "log_payload_review": "pending",
  "rights_flow_test": "pending",
  "subprocessor_review": "pending",
  "decision": "not_ready_for_production",
  "example_only": true
}
~~~

### 24.2. Bằng chứng nào đáng tin?

| Điều được khẳng định | Bằng chứng nên xem |
| --- | --- |
| “Không gửi email.” | Test request thật trên các nhánh và kiểm tra SDK, headers, logs. |
| “Chỉ một endpoint nhận dữ liệu.” | Network egress, cấu hình vendor và bên phụ theo phạm vi. |
| “Chỉ xử lý khi người dùng bật tính năng.” | Test trạng thái on/off và thời điểm trước khi xuất request. |
| “Dữ liệu không được dùng training.” | Điều kiện dịch vụ/hợp đồng và cấu hình thực tế khi có, phạm vi bằng chứng. |
| “Không có dữ liệu trẻ em.” | Phân tích nhóm đối tượng/nguồn và dữ liệu tự do; không chỉ UI label. |
| “Có thể xóa.” | API/quy trình xóa và kết quả xác minh cho từng loại bản sao. |
| “Đã thu hồi truy cập.” | Token, key, job, endpoint và kết quả thử truy cập sau thu hồi. |
| “Đã giới hạn vùng xử lý.” | Dataflow, điều kiện vendor, support/log/backup và test khi phù hợp. |

**Ảnh chụp trang cấu hình không đủ nếu SDK/network thực tế vẫn gửi dữ liệu ngoài scope.**

## 25. Quy trình phê duyệt và trách nhiệm

### 25.1. RACI tham khảo

RACI phân biệt **R** – người thực hiện, **A** – người chịu trách nhiệm quyết định trong phân cấp, **C** – người tham vấn, **I** – người được thông tin. Bảng sau không tự phân chia trách nhiệm pháp lý giữa các bên.

| Công việc | Product/Business | Data/Engineering | Privacy/Legal | Security/Vendor | Compliance/QA |
| --- | --- | --- | --- | --- | --- |
| Nêu mục đích/nhu cầu và phương án thay thế | **A/R** | C | C | I | I |
| Lập data map/schema, tối thiểu hóa | C | **A/R** | C | C | C |
| Phân tích vai trò và căn cứ/điều kiện | C | C | **A/R** chuyên môn | C | I |
| Kiểm tra vendor/subprocessor/hợp đồng | C | C | C | **A/R** trong phạm vi | C |
| Đánh giá privacy impact khi cần | R cung cấp bối cảnh | R cung cấp luồng | **A** điều phối chuyên môn theo mô hình | C | C |
| Triển khai adapter/SDK, quyền, log | C | **A/R** | C | C | C |
| Kiểm thử network/dataflow/quyền | I | **R** | C | R kỹ thuật | **A** điều phối kiểm thử |
| Quyết định phát hành đúng scope | **A** hoặc người được phân cấp | C | C | C | R ghi hồ sơ |
| Theo dõi thay đổi vendor/điều kiện | C | R giám sát kỹ thuật | C | **A/R** quản lý vendor | R theo dõi |
| Xử lý sự cố và quyền chủ thể liên quan | A phối hợp nghiệp vụ | R kỹ thuật | R nghĩa vụ chuyên môn | R phối hợp vendor | R bằng chứng |
| Chấm dứt/xóa/thu hồi | **A** chủ chương trình | R thực thi | C | R phối hợp vendor | R xác minh |

Tổ chức có thể có DPO hoặc chức năng chuyên trách với nhiệm vụ độc lập theo luật áp dụng; **không biến chữ ký của DPO thành việc chuyển hết trách nhiệm quyết định xử lý**.

### 25.2. Người bán hàng không phải người duyệt privacy

Sự đồng ý của nhà cung cấp trong email hoặc lời “khách hàng khác đang dùng” **không đủ**. Quyết định nên dựa vào phạm vi thực tế, chuyên môn và thẩm quyền tổ chức.

### 25.3. Phê duyệt có điều kiện

Một đề xuất có thể được duyệt **về nguyên tắc** với điều kiện: bỏ email khỏi payload, chặn dùng prompt cho training, hoàn thành hợp đồng và test xóa. Chừng nào điều kiện chưa được kiểm chứng, trạng thái phải là **chưa kích hoạt dữ liệu thật**.

## 26. Trạng thái vòng đời đánh giá

| Trạng thái | Ý nghĩa |
| --- | --- |
| `intake` | Đề xuất mới, đang mô tả nhu cầu. |
| `data_mapping` | Đang xác định dữ liệu, mục đích, luồng, bên nhận. |
| `privacy_review` | Đang đánh giá luật, minh bạch, quyền và tác động. |
| `vendor_due_diligence` | Đang thẩm định hợp đồng, subprocessor, vùng và kiểm soát. |
| `technical_validation` | Đang kiểm thử payload, SDK, API, quyền và retention. |
| `approved_conditional` | Có quyết định với điều kiện chưa hoàn thành; không mặc định bật. |
| `active_limited` | Chỉ thử trong phạm vi đã phê duyệt. |
| `production_approved` | Được phép vận hành đúng scope/phiên bản khi điều kiện đủ. |
| `suspended` | Dừng do thay đổi hoặc rủi ro. |
| `revoked` | Phê duyệt bị thu hồi. |
| `offboarding` | Đang ngắt kết nối và xử lý dữ liệu. |
| `closed` | Đã kiểm chứng kết thúc và ghi phần còn tồn. |
| `rejected` | Không đủ điều kiện hoặc không phù hợp nhu cầu. |

**Trạng thái hồ sơ phải khớp cấu hình thật.** Một ticket `closed` nhưng API key vẫn hoạt động không chứng minh tích hợp đã ngừng.

## 27. Release gate: điều kiện trước khi bật production

Một checklist phát hành tốt phải đánh giá **từng điều kiện có ý nghĩa** thay vì chỉ đếm số tài liệu đã tải lên.

### 27.1. Những điều kiện cần có theo phạm vi

1. Mục đích, nhu cầu và phương án ít dữ liệu hơn đã được đánh giá.
2. Data map mô tả input/output/log, nguồn và bên nhận.
3. Căn cứ, thông báo, quyền và điều kiện theo luật áp dụng đã được xác định.
4. Vai trò các bên, hợp đồng, subprocessor và chuyển dữ liệu khi liên quan đã được xem.
5. Rủi ro và PIA/DPIA nếu cần đã có kết luận/biện pháp.
6. Schema allowlist, kiểm soát quyền/tenant và giới hạn mục đích đã được triển khai.
7. SDK/network test xác nhận không có dữ liệu ngoài phạm vi.
8. Hạn lưu, xóa, backup, dữ liệu dẫn xuất và hỗ trợ quyền đã được thiết kế.
9. Có kill switch, cơ chế phát hiện sai lệch và đầu mối sự cố.
10. Có người phê duyệt trong thẩm quyền, phiên bản scope và bằng chứng.

### 27.2. Từ chối cũng là một kết quả đúng

Nếu không thể xác định vendor dùng dữ liệu thế nào, không đủ điều kiện pháp lý hoặc dữ liệu không cần thiết cho tính năng, kết quả hợp lệ có thể là **từ chối, đổi nhà cung cấp, thu hẹp dữ liệu hoặc không triển khai tính năng**.

### 27.3. Không áp dụng một ngưỡng điểm rủi ro thay luật

Không dùng quy tắc “score dưới 10 thì tự động được xử lý dữ liệu trẻ em hoặc chuyển quốc tế”. Điểm số phục vụ **ưu tiên và phân cấp**, không thay nghĩa vụ.

## 28. Giám sát sau khi phát hành

### 28.1. Tích hợp là một quan hệ đang thay đổi

Dù ban đầu đúng, những thay đổi sau có thể tạo rủi ro:

- Thêm trường mới vào object người học.
- Thay model/AI provider hoặc cấu hình “data retention”.
- SDK cập nhật để thu thêm event/identifier.
- Vendor thêm subprocessor, region, logging.
- Tích hợp mở sang nhóm người học mới hoặc trẻ em.
- Product chuyển mục đích từ gợi ý sang chấm điểm.
- Marketing/analytics được bật trong cùng SDK.
- Đổi điều khoản, hợp đồng, bên nhận hoặc giá trị mặc định.
- Quyền/lựa chọn hoặc điều kiện pháp lý thay đổi.
- Tăng thời hạn lưu hoặc thêm dữ liệu dẫn xuất.

### 28.2. Trigger review

Một thay đổi **data category, purpose, recipient, subprocessor, storage location, retention, AI feature, rights handling hoặc quy mô/rủi ro** nên kích hoạt rà soát theo quy trình tương xứng **trước khi luồng mới chạy**.

### 28.3. Quan sát thực tế theo rủi ro

Có thể theo dõi:

- Egress destination mới.
- Payload field drift, size tăng bất thường.
- Tần suất request khác dự kiến.
- Dữ liệu được gửi trước lựa chọn/điều kiện khi áp dụng.
- Lỗi 4xx/5xx kèm retry có log nhạy cảm.
- Đường gửi không có purpose/tenant.
- Vendor config khác bản đã duyệt.
- Tài khoản support và credential vẫn còn sau thời hạn.
- Quyền hoặc job không dừng sau thay đổi trạng thái.

Không cần ghi **toàn bộ nội dung cá nhân** vào hệ thống giám sát để theo dõi drift; ưu tiên schema, metadata, mã sự kiện và bằng chứng ít dữ liệu.

## 29. Xử lý sự cố liên quan bên thứ ba

### 29.1. Khi có dữ liệu bị gửi sai

Ví dụ: một bản build mới vô tình gửi email và câu trả lời bài kiểm tra đến vendor AI thay vì chỉ chủ đề học.

Cần xác định:

1. Luồng có đang tiếp tục không; cần dừng ở đâu?
2. Dữ liệu nào, số người, loại chủ thể, thời điểm và bên nhận?
3. Có bản sao trong queue, log, retry, support hoặc subprocessor không?
4. Vendor đã sử dụng, lưu hoặc chuyển tiếp thế nào?
5. Nghĩa vụ về sự cố, thông báo, quyền theo luật/hợp đồng có phát sinh không?
6. Biện pháp giới hạn tác động, xóa/hạn chế và xác minh nào khả thi?
7. Cần cập nhật test, policy, code và quy trình đổi phiên bản ra sao?

**Không tạo “phê duyệt hồi tố” để coi lần gửi sai là hợp lệ.** Sự cố đã xảy ra cần ghi lại và xử lý theo quy trình phù hợp.

### 29.2. Thông báo sự cố không chỉ là lời hứa “sẽ báo ngay”

Thỏa thuận cần có đầu mối, kênh, loại thông tin, khả năng hợp tác điều tra và yêu cầu theo luật. Thời điểm và nội dung thông báo thực tế phải được xác định theo **nghĩa vụ áp dụng**, không áp một con số chung cho mọi bên.

### 29.3. Kiểm tra vendor có thể hỗ trợ điều tra không

Nếu không có cách biết log nào chứa payload, subprocessor nào nhận, thời điểm giữ và trạng thái xóa, việc khắc phục sẽ rất khó. Đây là điểm cần đánh giá **trước tích hợp**, không đợi đến khi xảy ra sự cố.

## 30. Vòng đời lưu giữ, xóa và offboarding

### 30.1. Dữ liệu có thể ở nhiều tầng

| Nơi | Những điều cần quản trị |
| --- | --- |
| Nguồn ở nền tảng | Mục đích, thời hạn, quyền và việc chuyển tiếp. |
| Request/queue tạm | TTL, retry, dead-letter, bản sao lỗi. |
| Vendor primary storage | Mục đích, truy cập, hạn lưu và xóa. |
| Vendor logs/traces | Metadata hoặc prompt, thời hạn, quyền support. |
| Backup/snapshot | Lịch giữ và điều kiện khôi phục. |
| Subprocessor | Nghĩa vụ chuyển tiếp, bản sao và xác minh. |
| Output/embedding | Dữ liệu dẫn xuất, khả năng liên kết và quyền. |
| Audit/hợp đồng | Bằng chứng tối thiểu, quyền xem và thời hạn riêng. |

### 30.2. Offboarding không chỉ là xóa API key

Khi tích hợp kết thúc:

1. Dừng request mới, scheduler, webhook và job đang chờ.
2. Thu hồi key, token, tài khoản support, quyền dashboard.
3. Xác định dữ liệu đã gửi, nơi vendor lưu và dữ liệu dẫn xuất.
4. Thực hiện quy trình trả/xóa/hạn chế theo vai trò, hợp đồng và luật.
5. Yêu cầu bằng chứng phù hợp, kiểm tra phần chưa xử lý.
6. Xem backup, logs, subprocessor và điều kiện restore.
7. Kiểm tra response khi gọi endpoint cũ để bảo đảm không còn quyền.
8. Đóng hồ sơ với owner các phần còn tồn và hạn xử lý.

**Một email “đã xóa dữ liệu” cần được hiểu theo phạm vi cụ thể**, không tự chứng minh mọi cache, backup hoặc model đã quên toàn bộ nội dung.

### 30.3. Không xóa nhầm chứng cứ giữ hợp lệ

Có thể phải lưu một số bằng chứng xử lý, thanh toán hoặc sự cố theo điều kiện áp dụng. Cần phân biệt **bản gốc không còn mục đích**, **bản chứng cứ giữ hạn chế** và **dữ liệu dẫn xuất**.

## 31. Tình huống xuyên suốt: tích hợp AI gợi ý học tập

### 31.1. Đề xuất ban đầu

Nền tảng phục vụ nhiều doanh nghiệp và một số chương trình cho người học nhỏ tuổi. Nhóm sản phẩm muốn dùng AI ngoài để:

- Gợi ý khóa học cá nhân hóa.
- Tóm tắt bài tập đã nộp.
- Gắn nhãn người học có “khả năng bỏ học”.
- Gửi báo cáo mức gắn kết cho quản lý doanh nghiệp.

Nhóm backend đề xuất gửi một object `learner_profile` nguyên vẹn, gồm tên, email, tuổi, đơn vị, tiến độ từng video, điểm, nội dung bài làm và file đính kèm. Vendor cho biết prompt có thể được lưu để giám sát lạm dụng và có nhiều subprocessor. Nhóm dự định chỉ đặt một checkbox “Tôi đồng ý AI”.

### 31.2. Những điểm cần tách thành hoạt động riêng

| Hoạt động | Mục đích và tác động | Hướng đánh giá |
| --- | --- | --- |
| Gợi ý từ chủ đề do người dùng chọn | Có thể đạt kết quả với ít dữ liệu. | Ưu tiên chủ đề tối thiểu; đánh giá điều kiện và vendor. |
| Tóm tắt bài làm | Nội dung tự do có thể chứa dữ liệu nhạy cảm/người thứ ba. | Cần scope riêng, minimization và kiểm soát nội dung. |
| Dự đoán nguy cơ bỏ học | Tạo dữ liệu suy luận liên kết cá nhân. | Đánh giá chất lượng, quyền và tác động, PIA/DPIA khi phù hợp. |
| Báo cáo cho quản lý doanh nghiệp | Có bên nhận và mục đích khác với hỗ trợ học. | Xem cơ sở, mức tổng hợp, quyền và nguy cơ giám sát lao động. |

Không gộp bốn hoạt động thành một mục đích “cải thiện trải nghiệm”, một checkbox hoặc một data contract.

### 31.3. Các câu hỏi phải trả lời

1. Người học nào thực sự được dùng tính năng? Có trẻ em hoặc nhân viên?
2. Các vai trò tổ chức–vendor–khách hàng doanh nghiệp là gì theo từng mục đích?
3. Có cách gợi ý không cần tên, email, bài làm hoặc tuổi không?
4. Vendor có giữ, dùng để huấn luyện, cho nhân viên xem hoặc chia sẻ tiếp không?
5. Bên phụ và vùng xử lý nào nhận dữ liệu?
6. Dữ liệu suy luận có được gắn vào hồ sơ và gửi cho HR không?
7. Thông báo, căn cứ và lựa chọn/quyền của người học áp dụng thế nào?
8. Khi người dùng thay đổi lựa chọn, đã enqueue job thì xử lý ra sao?
9. Có thể xóa prompt, output, log và embedding khi điều kiện yêu cầu không?
10. Nếu vendor trả thông tin sai hoặc làm lộ nội dung tenant khác, ai xử lý?
11. Dữ liệu thử có thể giả lập để đánh giá chất lượng trước production không?
12. Điều kiện gì khiến tích hợp phải dừng hoặc không được phát hành?

### 31.4. Phương án A — Pilot không cần dữ liệu cá nhân thật

- Sinh danh sách chủ đề học giả và tài khoản test.
- Kiểm thử chất lượng gợi ý, độ trễ, cấu trúc output.
- Chặn gửi email, file, lịch sử bài học và định danh người thật.
- Kiểm tra SDK/network/egress và thử lỗi.
- Thẩm định vendor, điều khoản dùng tiếp, subprocessor, retention.
- Chưa bật chức năng dự đoán nguy cơ hoặc báo cáo HR.

Phương án này giúp nhóm hiểu sản phẩm **trước khi quyết định có cần xử lý dữ liệu thật không**.

### 31.5. Phương án B — Tích hợp có phạm vi hẹp, khi đủ điều kiện

Giả định sau đánh giá có thể triển khai gợi ý từ **chủ đề do người dùng chủ động chọn** với các điều kiện phù hợp:

- Mã purpose riêng cho gợi ý khóa học.
- Input chỉ gồm chủ đề và metadata kỹ thuật tối thiểu khi cần.
- Không gửi email, tên, nội dung bài làm hoặc danh sách nhân viên.
- Chặn truy vấn chéo tenant và gửi file ngoài scope.
- Có data contract, source policy và adapter kiểm soát.
- Thỏa thuận về mục đích sử dụng của vendor, log và bên phụ theo điều kiện.
- Thông báo/lựa chọn và quyền được thiết kế theo luật áp dụng.
- Có kiểm thử thực tế, kill switch, retention và offboarding.
- Định kỳ xem lại khi thêm model, subprocessor hoặc loại dữ liệu mới.

**Ít dữ liệu hơn không tự làm hoạt động hợp pháp**, nhưng giúp giảm nhu cầu và rủi ro nếu đã có điều kiện phù hợp.

### 31.6. Phương án C — Tạm dừng hoặc từ chối

Nếu vendor không làm rõ việc dùng prompt cho mục đích riêng, không thể giới hạn bên nhận hoặc hệ thống không có cách đáp ứng quyền/giữ dữ liệu tương xứng, **không đưa dữ liệu người dùng thật vào tích hợp**. Có thể tìm nhà cung cấp khác, thay cách tính toán, thu hẹp phạm vi hoặc bỏ tính năng.

### 31.7. Một tháng sau: SDK thay đổi

Bản SDK mới bắt đầu gửi `device_id` và event page-view ngay khi app mở. Dù nhóm không sửa microcopy, **data flow đã thay đổi**.

Cần dừng/chặn luồng ngoài scope, kiểm tra lại SDK, mục đích, điều kiện, thông báo, bên nhận và release gate; không nói “đã review vendor tháng trước là đủ”.

### 31.8. Khi người dùng muốn xóa dữ liệu

Cần phân biệt dữ liệu ở nền tảng, request đã gửi, prompt/log, embedding/output, dữ liệu vendor/subprocessor và bản sao ở tenant khách hàng. Quyết định xử lý theo **quyền, căn cứ và ngoại lệ áp dụng**, không tuyên bố “đã xóa” khi mới xóa một bảng local.

## 32. Những kịch bản bổ sung cần suy nghĩ

### 32.1. Dịch vụ video học và CDN

Vendor video có thể nhìn IP, thời điểm xem, định danh tài khoản hoặc lịch sử stream. Đánh giá loại dữ liệu cần cho phát video, log, CDN nodes, analytics bổ sung và khả năng dùng tiếp cho quảng cáo.

### 32.2. Tích hợp SSO doanh nghiệp

Đăng nhập liên kết có thể gửi/nhận email, tên, mã nhân viên, group và thông tin tổ chức. Không mặc định mọi claim của IdP cần lưu lâu dài; kiểm tra **allowlist, đồng bộ thay đổi, xóa tài khoản, quyền người dùng và phân cách tenant**.

### 32.3. Dịch vụ xác minh chứng nhận

Có thể cần xác minh “chứng nhận hợp lệ” thay vì chia sẻ **toàn bộ lịch sử học**. Xem cách ký/xác minh kết quả tối thiểu, thời hạn và quyền tiếp cận.

### 32.4. Chấm bài tự động

Đề xuất gửi toàn bộ bài viết tự do tới vendor để chấm điểm. Cần xem độ chính xác, khả năng giải thích, tác động tới học viên, dữ liệu người thứ ba, quyền, mục đích dùng tiếp và đánh giá chuyên sâu khi cần.

### 32.5. Công cụ APM ghi lỗi ứng dụng

Nếu APM được thêm chỉ để đo thời gian phản hồi nhưng agent ghi **request body chứa hồ sơ người học**, đây là dữ liệu ngoài nhu cầu. Cần thử payload thực, mask field và giới hạn log.

### 32.6. Nhân viên tự dùng tài khoản AI cá nhân

Một nhân viên paste log thật vào AI chưa được đánh giá có thể đã tạo **luồng dữ liệu mới ngoài quản trị**. Cần ngăn tiếp diễn, xác định dữ liệu/bên nhận, đánh giá sự cố và cung cấp công cụ an toàn hơn; không sửa hồ sơ hậu kiểm thành “đã được duyệt trước”.

### 32.7. Nền tảng có nhiều pháp nhân/đối tác

Chia sẻ giữa công ty con, đối tác học vụ và khách hàng có thể có vai trò khác nhau. **Nội bộ tập đoàn không tự miễn đánh giá dữ liệu** khi người quyết định mục đích hoặc bên nhận pháp lý thay đổi.

### 32.8. Vendor cần hỗ trợ khẩn cấp

Có thể cấp quyền JIT/break-glass theo điều kiện đã thiết kế, nhưng **không biến quyền khẩn thành quyền đọc mọi hồ sơ**. Cần thời hạn, scope, định danh, giám sát và thu hồi, đồng thời xem nghĩa vụ privacy vẫn áp dụng.

## 33. Chỉ số chất lượng quản trị tích hợp

| Chỉ số | Điều giúp phát hiện | Giới hạn |
| --- | --- | --- |
| Số vendor/SDK đang nhận dữ liệu cá nhân không có owner. | Shadow integration. | Registry đầy đủ chưa chứng minh dataflow thực đúng. |
| Tỷ lệ tích hợp có purpose và data map được kiểm chứng. | Tình trạng đánh giá trước release. | Văn bản có thể đã cũ sau SDK update. |
| Số endpoint/recipient ngoài allowlist. | Luồng dữ liệu ngoài phạm vi. | Cần phân biệt domain hạ tầng hợp lệ và bên nhận mới. |
| Số schema drift hoặc field mới. | Nguy cơ gửi dữ liệu thừa. | Mọi thay đổi cần đánh giá nội dung, không chỉ số lượng. |
| Số vendor dùng prompt cho mục đích riêng chưa rõ. | Thiếu điều kiện/độ minh bạch. | Không kết luận chỉ từ marketing copy. |
| Số tích hợp thiếu kế hoạch DSAR/xóa. | Rủi ro bản sao không quản lý. | Cần test khả năng thực thi. |
| Số subprocessor thay đổi chưa review. | Data flow hoặc nghĩa vụ thay đổi. | Tùy vai trò/điều kiện pháp lý và hợp đồng. |
| Số bản build gửi dữ liệu trước điều kiện cần thiết. | Lỗi thời điểm xử lý. | Đánh giá theo luật và loại dữ liệu thực tế. |
| Số offboarding còn token/job hoặc dữ liệu chưa xử lý. | Nguy cơ quyền tồn dư. | Không chỉ dựa trạng thái ticket. |
| Thời gian xử lý sự cố với vendor. | Hiệu quả phối hợp. | Không tối ưu tốc độ bằng cách bỏ qua phân tích. |
| Số lần vendor review được cập nhật khi đổi mục đích. | Khả năng quản lý thay đổi. | Review phải thực chất, không chỉ thay ngày. |

**Đừng tối ưu chỉ số “100% vendor được duyệt nhanh”** bằng cách mặc định chấp thuận khi thiếu hồ sơ. Hiệu quả là quyết định đúng, phạm vi rõ và kiểm soát hoạt động.

## 34. Bộ kiểm thử trước tích hợp và sau thay đổi

| Test | Kết quả mong đợi |
| --- | --- |
| SDK được cài nhưng tính năng chưa bật. | Không gửi dữ liệu ngoài điều kiện được xác định. |
| Người dùng không chọn tính năng tùy chọn khi áp dụng. | Luồng phụ thuộc lựa chọn không chạy. |
| API payload có thêm `email` do schema mới. | Allowlist chặn, phát hiện drift. |
| Request từ tenant A chứa resource tenant B. | Bị từ chối trước gửi. |
| File bài tập có nội dung người thứ ba. | Có giảm dữ liệu và scope xử lý phù hợp. |
| AI retrieval trả tài liệu từ lớp khác. | Không đưa vào prompt/output cho người gọi. |
| Client tự gửi `approved=true`. | Backend không tin. |
| Vendor endpoint đổi URL. | Không gửi sang đích chưa được đánh giá. |
| Vendor trả output chứa ID nhạy cảm không mong đợi. | Chặn/quarantine hoặc chuyển đánh giá. |
| Log SDK/proxy chứa token, prompt hoặc email. | Phát hiện và sửa; không phát hành theo scope chưa đạt. |
| Dùng test fixture giả. | Không cần dữ liệu thật để kiểm thử ban đầu. |
| Dùng dữ liệu thật cho pilot có điều kiện. | Chỉ khi đủ thẩm quyền, điều kiện và scope đã xác minh. |
| Vendor báo thêm subprocessor. | Trigger review theo thỏa thuận/luật áp dụng. |
| Contract hết hạn nhưng API key còn dùng được. | Kill switch/authorization chặn. |
| Job đã enqueue trước khi người dùng đổi lựa chọn. | Kiểm tra trạng thái hiện hành khi xử lý khi cần. |
| Vendor gặp timeout và request retry. | Không ghi lộ payload; retry phù hợp thời hạn/scope. |
| Xóa tài khoản người học. | Workflow xem nguồn, vendor, log, output và ngoại lệ hợp lệ. |
| Offboarding xong nhưng token còn truy cập. | Không đóng hồ sơ thành công; thu hồi và test. |
| Backup restore cấu hình cũ. | Chính sách/revocation hiện hành được tái áp dụng. |
| Báo cáo tác động chỉ được tick “N/A”. | Có giải thích theo phạm vi và bằng chứng, không tự bỏ qua. |
| SDK cập nhật tự thêm ad attribution. | Trigger đánh giá mục đích và dữ liệu mới. |
| Giao nhầm dữ liệu sang vendor ngoài scope. | Chặn tiếp, điều tra, xử lý sự cố và quyền liên quan. |

### 34.1. Test phải nhìn toàn tuyến

Một HTTP 200 hoặc một giao diện chạy đẹp **không chứng minh** dữ liệu được xử lý đúng mục đích. Cần kết hợp review hợp đồng, dataflow, network, SDK, backend, quyền, log, retention và khả năng dừng/xóa.

### 34.2. Không test bằng dữ liệu cá nhân thật khi không cần

Ưu tiên test fixture giả. Nếu phải dùng dữ liệu cá nhân cho một kiểm thử đặc biệt, cần đánh giá căn cứ, tính cần thiết, scope, môi trường và điều kiện áp dụng; không tự mở quyền production chỉ vì “QA cần ví dụ thực tế”.

## 35. Các sai lầm và ngộ nhận phổ biến

| Ngộ nhận | Tại sao không đủ? | Hướng xử lý |
| --- | --- | --- |
| “Vendor nổi tiếng nên privacy đã ổn.” | Uy tín không xác định mục đích, role, dataflow của tích hợp này. | Đánh giá đúng dịch vụ và phạm vi. |
| “Có ISO/SOC report là xong.” | Báo cáo có phạm vi và thiên về kiểm soát cụ thể. | Đọc phạm vi, bổ sung privacy/technical review. |
| “Chỉ gọi API, không lưu dữ liệu.” | Vendor có thể giữ log, cache, backup hoặc output. | Map toàn bộ vòng đời và bên phụ. |
| “TLS giúp chia sẻ hợp pháp.” | Bảo mật không thay căn cứ/mục đích. | Đánh giá pháp lý và minimization riêng. |
| “DPA cho phép mọi payload.” | Hợp đồng không thay giới hạn mục đích hoặc schema. | Gắn hợp đồng với purpose và data contract. |
| “PoC không cần review.” | PoC có dữ liệu thật vẫn là xử lý. | Dùng dữ liệu giả hoặc đánh giá phù hợp trước. |
| “Bỏ tên là đã ẩn danh.” | ID, thuộc tính hiếm hoặc nguồn nối còn liên kết. | Kiểm tra tái nhận diện thực tế. |
| “Checkbox AI giải quyết mọi mục đích.” | Gợi ý, chấm bài, HR và marketing khác nhau. | Tách mục đích, căn cứ và quyền. |
| “SDK không thu khi người dùng chưa nhấn Submit.” | Có thể tự chạy khi mở màn hình. | Network test và kiểm soát thời điểm. |
| “Nhà cung cấp nói EU region nên không cần xem nơi khác.” | Support/log/backup/bên phụ có thể ở nơi khác. | Dataflow và nghĩa vụ chuyển theo bối cảnh. |
| “Vendor là processor vì tự khai như vậy.” | Vai trò phụ thuộc hoạt động thực tế và luật. | Phân tích mỗi mục đích. |
| “AI output không còn là dữ liệu cá nhân.” | Nhãn/embedding liên kết với cá nhân có thể vẫn là dữ liệu cá nhân. | Quản trị output và quyền. |
| “Lưu prompt 30 ngày là ít nên luôn được phép.” | Thời hạn cần mục đích/căn cứ và loại dữ liệu cụ thể. | Xem cần thiết, hợp đồng, quyền và luật. |
| “Đã duyệt vendor nên mọi SDK version đều ổn.” | Phiên bản có thể đổi field, endpoint, subprocessor. | Change trigger và retest. |
| “Đã tắt tích hợp là dữ liệu vendor đã xóa.” | Dừng gửi không xử lý các bản sao cũ. | Offboarding và evidence. |
| “Không có người thứ ba trong form.” | File tự do có thể chứa người khác. | Giới hạn, hướng dẫn và kiểm tra nội dung. |
| “Legal đã review hợp đồng nên code đúng.” | API/SDK có thể gửi ngoài thỏa thuận. | Test payload, egress và output. |
| “Không biết vendor lưu gì thì cứ bật trước.” | Không quản trị được vòng đời, quyền và sự cố. | Dừng, làm rõ, đổi vendor/thiết kế nếu cần. |

## 36. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao privacy review cần bắt đầu trước khi SDK/API nhận dữ liệu người dùng thật?

**Gợi ý:** Khi dữ liệu đã gửi có thể tạo log, bản sao và dùng tiếp khó thu hồi; phải xác định mục đích, điều kiện và kiểm soát trước.

**Câu 2.** Một vendor có báo cáo kiểm toán bảo mật, có thể bỏ phân tích căn cứ xử lý không?

**Gợi ý:** Không. Security và privacy có trọng tâm khác nhau; chứng chỉ không tự tạo mục đích/căn cứ.

**Câu 3.** Dùng dữ liệu giả trong PoC mang lại lợi ích gì?

**Gợi ý:** Kiểm chứng API, chất lượng chức năng và kiến trúc mà chưa cần chia sẻ hồ sơ người dùng thật.

**Câu 4.** Nhà cung cấp tuyên bố là processor nhưng được dùng prompt để huấn luyện sản phẩm riêng. Cần xem gì?

**Gợi ý:** Vai trò và mục đích thực tế, điều kiện dùng tiếp, bên nhận, hợp đồng và nghĩa vụ áp dụng.

**Câu 5.** Vì sao bỏ email khỏi prompt không tự làm dữ liệu ẩn danh?

**Gợi ý:** Metadata, ID, chủ đề hiếm và các nguồn khác có thể cho phép liên kết lại với cá nhân.

**Câu 6.** Một SDK gửi định danh thiết bị ngay khi mở ứng dụng. Đặt notice ở cuối form có thể gặp vấn đề gì?

**Gợi ý:** Thu đã xảy ra trước thời điểm đó; cần xem điều kiện, thời gian và cấu hình khởi tạo.

**Câu 7.** Một người học tải file có thông tin bạn cùng lớp; checkbox của người gửi có tự giải quyết quyền của mọi người không?

**Gợi ý:** Không. Người gửi không tự có thẩm quyền thay mọi chủ thể; cần xem nguồn, giảm dữ liệu và nghĩa vụ.

**Câu 8.** Vì sao cần hỏi về subprocessor khi vendor chính đã được duyệt?

**Gợi ý:** Bên phụ có thể nhận hoặc truy cập dữ liệu, thay nơi xử lý và điều kiện vòng đời.

**Câu 9.** Một region được chọn trong cấu hình có chứng minh mọi dữ liệu chỉ xử lý tại đó không?

**Gợi ý:** Không. Cần xem log, support, backup, nhà cung cấp phụ và quyền truy cập từ xa.

**Câu 10.** Có thể dùng một checkbox “AI” cho cả gợi ý khóa, chấm bài, dự đoán và báo cáo HR không?

**Gợi ý:** Phải tách mục đích, dữ liệu, tác động, quyền và căn cứ; một lựa chọn chung có thể không phù hợp.

**Câu 11.** Nếu PEP trả allow nhưng serializer gửi toàn bộ user object, vấn đề nằm ở đâu?

**Gợi ý:** Không áp data contract và minimization tại đường gửi, thiếu kiểm chứng payload.

**Câu 12.** Tại sao `consent=true` từ client không đủ làm quyết định gửi vendor?

**Gợi ý:** Cần nguồn tin cậy, phạm vi mục đích, người có thẩm quyền, tình trạng hiện hành và điều kiện thực tế.

**Câu 13.** Trước khi release, có cần biết vendor giữ prompt bao lâu và xóa thế nào không?

**Gợi ý:** Có nếu liên quan; vòng đời, quyền và hợp đồng phải rõ. Không hứa xóa toàn bộ khi chưa kiểm chứng.

**Câu 14.** Trong tình huống nào nên dừng thay vì cố hoàn tất checklist?

**Gợi ý:** Thiếu mục đích/căn cứ phù hợp, không biết dữ liệu đi đâu, vendor dùng ngoài scope hoặc không kiểm soát tác động.

**Câu 15.** Vendor cập nhật SDK thêm advertising attribution. Có cần đánh giá lại không?

**Gợi ý:** Có thể làm phát sinh mục đích, loại dữ liệu hoặc bên nhận mới; kiểm tra điều kiện và luồng trước khi bật.

**Câu 16.** Một tài khoản vendor hết hợp đồng nhưng token vẫn chạy. Offboarding đã hoàn tất chưa?

**Gợi ý:** Chưa; cần thu hồi quyền thật, job và bản sao, rồi kiểm chứng.

**Câu 17.** Vì sao kết quả AI gắn nhãn cá nhân cần nằm trong privacy review?

**Gợi ý:** Dữ liệu suy luận có thể liên kết, tác động tới người học, có sai số và quyền/retention riêng.

**Câu 18.** Một job enqueue khi người dùng còn bật tính năng, chạy sau khi thay đổi lựa chọn. Nên làm gì?

**Gợi ý:** Kiểm tra trạng thái hiện hành khi thực thi trong phạm vi yêu cầu; không chỉ dựa quyết định cũ.

**Câu 19.** Vì sao privacy review phải xét cả log, backup và ticket support?

**Gợi ý:** Chúng có thể chứa bản sao dữ liệu thật với người nhận, quyền và thời hạn mới.

**Câu 20.** Làm sao chứng minh một tích hợp không gửi email?

**Gợi ý:** Dùng test payload, quan sát network/SDK/proxy/log trên các nhánh và kiểm soát allowlist.

## 37. Checklist đánh giá privacy trước khi tích hợp

### A. Nhu cầu và phạm vi

- [ ] Đã xác định tính năng, mục đích và lợi ích thực, không chỉ “tiện dùng dịch vụ”.
- [ ] Đã xem phương án không tích hợp, xử lý nội bộ hoặc dùng dữ liệu giả/tổng hợp/ít trường.
- [ ] Đã xác định loại tích hợp: SDK, API, webhook, AI, hosting, support hoặc BI.
- [ ] Đã xác định bên gửi, vendor, pháp nhân, người phụ trách và các bên nhận tiếp theo.
- [ ] Đã mô tả loại dữ liệu, nguồn, nhóm chủ thể, độ nhạy cảm và người thứ ba.
- [ ] Đã xem liệu đầu vào tự do có chứa thông tin ngoài schema hay không.
- [ ] Đã xác định output, embedding, nhãn suy luận và mục đích dùng tiếp.
- [ ] Có owner nghiệp vụ, kỹ thuật, privacy và quản lý vendor.

### B. Nghĩa vụ, quyền và tác động

- [ ] Có phân tích vai trò các bên theo hoạt động và luật áp dụng.
- [ ] Mục đích, căn cứ/điều kiện xử lý được xác định cho luồng dự kiến.
- [ ] Notice và lựa chọn/quyền theo mục đích được thiết kế đúng thời điểm và phạm vi.
- [ ] Không coi consent/Terms/DPA là giấy phép xử lý mọi dữ liệu.
- [ ] Có xem dữ liệu trẻ em, người lao động, người thứ ba và dữ liệu nhạy cảm.
- [ ] Có đánh giá PIA/DPIA hoặc tương đương khi luật/rủi ro yêu cầu.
- [ ] Đã xem quyền truy cập/sửa/xóa/hạn chế/phản đối/rút lại khi phù hợp.
- [ ] Có kênh phối hợp quyền và sự cố với vendor.
- [ ] Không dùng dữ liệu đã thu cho mục đích mới chỉ vì sẵn có.
- [ ] Còn điểm pháp lý quan trọng chưa rõ thì chưa bật luồng dữ liệu thật ngoài scope.

### C. Vendor, hợp đồng và nơi xử lý

- [ ] Đã xác định hợp đồng/thỏa thuận phù hợp, giới hạn mục đích và dùng tiếp.
- [ ] Đã xác định subprocessor, bên nhận phụ và cơ chế thay đổi.
- [ ] Có xem nơi lưu, nơi xử lý, backup, support và quyền truy cập từ xa.
- [ ] Điều kiện chuyển dữ liệu giữa khu vực pháp lý được đánh giá khi liên quan.
- [ ] Báo cáo security được đọc đúng phạm vi, không dùng logo như bằng chứng duy nhất.
- [ ] Có điều kiện về retention/xóa/trả và kết thúc dịch vụ.
- [ ] Có quy trình vendor notify, incident cooperation và đầu mối xử lý.
- [ ] Có cơ chế đánh giá lại khi vendor đổi điều khoản, nơi xử lý hoặc subprocessor.

### D. Kỹ thuật và kiểm thử

- [ ] Dataflow có request, response, SDK, log, cache, queue, backup, output và vendor.
- [ ] Payload có field allowlist và tenant/purpose gate.
- [ ] Không gửi credential, email, bài làm hoặc thông tin ngoài scope.
- [ ] Có kiểm soát egress và quyền/API key tối thiểu khi phù hợp.
- [ ] Test dữ liệu giả được thực hiện trước pilot có dữ liệu thật.
- [ ] Đã test SDK khởi tạo, network, header/query/body và luồng lỗi.
- [ ] Đã test hành vi khi người dùng không bật tính năng hoặc thay đổi lựa chọn khi áp dụng.
- [ ] Đã test retry, queue, stale permission và khi vendor timeout.
- [ ] Đã kiểm tra log/proxy/APM/support không chứa bản sao dữ liệu thừa.
- [ ] Đã test AI retrieval theo tenant và kiểm soát output khi có.
- [ ] Có kill switch, phát hiện drift và chặn khi thiếu điều kiện.
- [ ] Quyết định kỹ thuật không tin cờ `approved` do client tự gửi.
- [ ] Có quyết định phát hành đúng scope, version và bằng chứng điều kiện đã đạt.

### E. Vận hành và kết thúc

- [ ] Có trigger review khi đổi dữ liệu, purpose, model, SDK, vendor hoặc region.
- [ ] Có giám sát schema/payload/recipient drift mà không ghi thừa nội dung cá nhân.
- [ ] Có rà soát định kỳ tương xứng với rủi ro và điều kiện thực tế.
- [ ] Có phương án ứng phó khi gửi dữ liệu sai hoặc vendor xảy ra sự cố.
- [ ] Có thể dừng request, webhook, scheduler và job đang chờ.
- [ ] Có thể thu hồi token, service account, quyền support và endpoint.
- [ ] Có inventory dữ liệu đã gửi, output, log, cache, backup, subprocessor.
- [ ] Có phương án xử lý bản sao/xóa/trả, bằng chứng và phần còn tồn.
- [ ] Không tự kết luận xóa hoàn toàn chỉ từ một thông báo của vendor.
- [ ] Hồ sơ đánh giá và bằng chứng được bảo vệ, có thời hạn lưu riêng phù hợp.
- [ ] Mọi sai lệch đã xảy ra được xử lý trung thực, không hợp thức hóa hồi tố.
- [ ] Những lần triển khai mới không tự tái sử dụng approval cũ khi scope thay đổi.

Checklist giúp quản trị quá trình lựa chọn và tích hợp bên thứ ba, **không tự chứng minh mọi nghĩa vụ pháp lý đã được đáp ứng hoặc không còn rủi ro quyền riêng tư**.

## 38. Kết luận

**Đánh giá privacy trước khi tích hợp** là cách đưa câu hỏi “dữ liệu có nên đi đến bên này không?” vào **thời điểm thiết kế**, thay vì chỉ hỏi “API đã hoạt động chưa?” sau khi dữ liệu thật được gửi đi. Một tích hợp tốt có **mục đích cụ thể, dữ liệu tối thiểu, vai trò các bên rõ, điều kiện xử lý được đánh giá, hợp đồng và bên nhận được kiểm soát, khả năng thực hiện quyền, lưu/xóa và bằng chứng kỹ thuật trên luồng thật**.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, đánh giá vendor không tách khỏi Privacy by Design, giới hạn mục đích, thông báo minh bạch, quyền của chủ thể, kiểm soát chia sẻ và đánh giá tác động. **Phê duyệt cũng không phải đích cuối**: SDK, model, subprocessor, hợp đồng và luồng dữ liệu có thể đổi; tổ chức phải tiếp tục kiểm tra, dừng khi điều kiện mất hiệu lực và kết thúc có bằng chứng.

**Trước khi thêm một SDK, gửi request đầu tiên hay cấp quyền cho nhà cung cấp, hãy hỏi: “Bên này thật sự cần dữ liệu nào, để làm gì, ai còn nhận hoặc dùng tiếp, những quyền và nghĩa vụ nào áp dụng, và chúng ta sẽ chứng minh thế nào rằng dữ liệu đi đúng phạm vi rồi được dừng hoặc xử lý khi cần?”**
