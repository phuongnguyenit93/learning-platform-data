# Open design và threat intelligence

> **Chương:** Open design  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Định hướng:** Thiết kế các cơ chế bảo mật vẫn đáng tin khi nguyên tắc, giao thức và cách triển khai tổng quát được biết đến; sử dụng thông tin tình báo mối đe dọa (*threat intelligence*) để đánh giá giả định, ranh giới tin cậy và quyết định kiến trúc trước khi triển khai. Kết hợp đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ hệ thống.

## 1. Open design gặp threat intelligence ở đâu?

Giả sử một ứng dụng SaaS có API xuất báo cáo tài chính. Nhóm phát triển bảo vệ API bằng cách đặt endpoint ở một đường dẫn khó đoán, không công bố tài liệu giao diện và chỉ cho một vài client nội bộ biết định dạng yêu cầu. Sau đó, threat intelligence ghi nhận một chiến dịch quét API, khai thác các chức năng quản trị bị lộ hoặc sử dụng credential đã bị đánh cắp.

Nếu bảo mật của API **chủ yếu dựa vào việc kẻ tấn công không biết endpoint**, việc lộ tài liệu, phân tích lưu lượng, đọc mã client hoặc bị lộ credential có thể khiến cơ chế bảo vệ sụp đổ. Ngược lại, nếu API thực thi xác thực, phân quyền theo từng báo cáo, quyền dịch vụ tối thiểu và không cho tải dữ liệu khi chưa được phép, việc biết tên endpoint **không tự mang lại quyền truy cập**.

Ở đây hai ý tưởng bổ sung cho nhau:

- **Open design:** Độ an toàn không được phụ thuộc vào việc giữ bí mật thiết kế hoặc thuật toán nói chung. Một hệ thống nên có thể giải thích, kiểm tra và phản biện cơ chế bảo vệ; các **bí mật thực sự** như khóa mật mã vẫn phải được bảo vệ nghiêm ngặt.
- **Threat intelligence:** Thông tin đã được thu thập, đánh giá và đặt vào ngữ cảnh về tác nhân, mục tiêu, kỹ thuật, chiến dịch, lỗ hổng hoặc dấu hiệu hoạt động đe dọa. Thông tin này giúp lựa chọn **những giả định và tình huống cần kiểm chứng** khi xây dựng hoặc điều chỉnh kiến trúc.

**Điểm quan trọng:** Open design không có nghĩa công khai mọi chi tiết cấu hình nội bộ; threat intelligence không phải danh sách IP để chặn một cách tự động. Một thiết kế tốt **chịu được việc đối thủ hiểu nguyên tắc hoạt động**, còn thông tin về đe dọa giúp chúng ta kiểm chứng thiết kế trước những cách tấn công thực tế.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích nguyên tắc open design và phân biệt nó với việc bắt buộc công khai mã nguồn, cấu hình hay khóa bí mật.
2. Phân loại thông tin đe dọa theo kỹ thuật tấn công, chỉ dấu, độ tin cậy, thời gian và mức liên quan đến hệ thống.
3. Biến threat intelligence thành tình huống kiểm tra ranh giới tin cậy và bất biến bảo mật.
4. Đánh giá tác động của thông tin đe dọa lên quyền truy cập, cấu hình mặc định, phòng vệ chiều sâu, phụ thuộc và đường phục hồi khi lỗi.
5. Ghi nhận quyết định kiến trúc và bằng chứng kiểm thử mà không biến nguồn tình báo hoặc chi tiết giấu kín thành điểm phụ thuộc duy nhất.

## 2. Open design: điều gì được phép biết và điều gì phải giữ bí mật?

Open design là nguyên tắc thiết kế được nêu trong các nguyên lý bảo vệ hệ thống cổ điển: **không đặt bảo mật của cơ chế vào sự bí mật của chính thiết kế**. Điều đó gần với ý tưởng trong mật mã hiện đại: thuật toán có thể được công khai và phân tích; khả năng bảo vệ phải dựa vào bí mật của khóa và tính đúng đắn của cơ chế, không phải giấu cách thuật toán hoạt động.

So sánh hai cách bảo vệ một API:

| Cách tiếp cận | Giả định đang được dùng | Đánh giá |
|---|---|---|
| Đặt API ở URL `/internal-7f93/export` rồi không phân quyền | Kẻ tấn công không biết đường dẫn | **Không phải ranh giới bảo mật đáng tin**; URL có thể lộ qua log, client, trình duyệt, tài liệu hoặc đoán được bằng cách khác. |
| Dùng giao thức và cơ chế xác thực đã được đánh giá, kiểm tra quyền theo tài nguyên | Đối thủ có thể biết endpoint nhưng không có bằng chứng cho phép | Phù hợp hơn: đường dẫn công khai không tự cấp khả năng truy cập. |
| Tự sáng tạo thuật toán mã hóa riêng và giấu mã | Không ai biết thuật toán nên không phá được | Khó kiểm chứng và có thể chứa lỗi chưa được cộng đồng đánh giá. |
| Dùng thuật toán/thư viện mật mã được đánh giá, giữ khóa đúng vòng đời | Khóa được bảo vệ, giao thức triển khai đúng | Tạo điều kiện cho kiểm định độc lập và sửa lỗi theo thời gian. |
| Giấu cổng quản trị nhưng tài khoản dùng chung quyền rộng | Cổng khó tìm là đủ | Giảm khả năng bị quét tình cờ, **không đủ để bảo vệ khi cổng bị phát hiện**. |
| Kiểm soát đường quản trị bằng danh tính, MFA phù hợp, quyền giới hạn, mạng và audit | Chỉ chủ thể đủ quyền được thao tác | Có lớp bảo vệ thực chất ngay cả khi địa chỉ quản trị bị biết đến. |

Open design **không yêu cầu** tổ chức công khai sơ đồ mạng production chi tiết, thông tin bí mật thương mại, số hiệu tài khoản, khóa ký, mật khẩu, token, cấu hình nội bộ nhạy cảm, dữ liệu khách hàng hoặc danh sách lỗ hổng chưa xử lý cho mọi người. Quyết định chia sẻ cần dựa trên mục đích, đối tượng nhận, rủi ro và quy trình công bố phù hợp.

### 2.1. Phân biệt cơ chế công khai với bí mật hợp lệ

- **Cơ chế có thể giải thích và thẩm định:** mô hình ủy quyền, giao thức ký/xác minh, loại dữ liệu được bảo vệ, điểm kiểm tra, bất biến bảo mật, nguyên tắc xử lý lỗi.
- **Bí mật cần được quản lý:** khóa riêng, thông tin đăng nhập, seed, secret dùng trong xác thực, một số giá trị ngẫu nhiên không thể đoán, dữ liệu nghiệp vụ nhạy cảm.
- **Chi tiết cần chia sẻ có kiểm soát:** topology triển khai, IP nội bộ, rule chính xác, phát hiện đe dọa đang diễn ra, dữ liệu điều tra và thông tin lỗ hổng chưa được khắc phục.

Độ an toàn nên giữ được **nếu đối thủ biết cơ chế** nhưng không nắm các bí mật đúng nghĩa và không có quyền hợp lệ. Tuy nhiên, một khóa bí mật được giữ kín cũng **không thay thế** phân quyền theo người dùng và tài nguyên: khóa hệ thống không nên trở thành công cụ mở mọi dữ liệu qua một lỗi logic.

### 2.2. Tránh đồng nhất “open design” với “open source”

Một sản phẩm đóng mã nguồn vẫn có thể vận dụng open design bằng giao thức được đánh giá, chính sách rõ ràng, mô hình đe dọa có thể review và kiểm thử độc lập. Một sản phẩm mã nguồn mở **không tự động an toàn**; mã có thể chứa lỗi, cấu hình triển khai có thể sai và không có ai thực sự đánh giá. Giá trị nằm ở **khả năng kiểm chứng và sửa sai**, không nằm ở nhãn đóng/mở.

## 3. Threat intelligence là gì — và không phải là gì?

**Threat intelligence** là thông tin về đe dọa đã được phân tích để hỗ trợ một **quyết định**. Một dữ liệu rời rạc chưa có nguồn gốc, thời gian và ngữ cảnh có thể chỉ là một chỉ dấu hoặc quan sát ban đầu, chưa đủ để quyết định thay đổi kiến trúc.

| Loại thông tin | Ví dụ | Giá trị đối với secure design | Giới hạn |
|---|---|---|---|
| **Chiến lược (strategic)** | Xu hướng tấn công ngành, nhóm tài sản thường bị nhắm tới | Ưu tiên tài sản, năng lực cần bảo vệ, đầu tư dài hạn | Mức độ tổng quát cao; không tự chỉ ra một kiểm soát kỹ thuật cụ thể |
| **Kỹ thuật/chiến thuật (tactical)** | Kỹ thuật đánh cắp credential, khai thác API, lạm dụng token, di chuyển ngang | Dựng kịch bản tấn công và kiểm thử giả định ranh giới tin cậy | Một kỹ thuật có thể có nhiều biến thể và điều kiện áp dụng |
| **Chiến dịch/hoạt động (operational)** | Tác nhân đang nhắm tới sản phẩm/phương thức tích hợp cụ thể | Điều chỉnh ưu tiên bảo vệ và ứng cứu theo thời gian | Độ tin cậy, thời gian còn hiệu lực và mức liên quan có thể thay đổi |
| **Chỉ dấu kỹ thuật (indicators / IoCs)** | IP, domain, hash tệp, mẫu request | Hỗ trợ phát hiện, điều tra, chặn ngắn hạn khi phù hợp | Có thể thay nhanh, bị giả mạo/đặt nhầm; chặn sai gây ảnh hưởng hợp pháp |
| **Thông tin lỗ hổng** | Điểm yếu đã được xác nhận, ảnh hưởng phiên bản/thành phần | Kiểm kê phụ thuộc, chọn biện pháp vá hoặc cô lập | Biết có lỗ hổng **không chứng minh** môi trường cụ thể có thể bị khai thác |
| **Đánh giá kỹ thuật sau sự cố** | Một đường bypass ủy quyền từng xảy ra | Tìm nguyên nhân gốc và mẫu kiểm soát cần thay | Môi trường của sự cố cũ có thể khác hệ thống đang thiết kế |

Một IOC như địa chỉ IP không nên được coi là bản chất của mối đe dọa. Tác nhân có thể thay IP nhanh chóng; điều có giá trị kiến trúc hơn là **cách họ đi qua ranh giới**, khai thác quyền quá rộng, token bị lộ, endpoint quản trị hoặc quyết định quyền thiếu ngữ cảnh.

### 3.1. Phân biệt nguồn tin với suy luận

Khi nhận bản tin đe dọa, hãy tách:

1. **Quan sát:** Điều gì đã được ghi nhận hoặc tái tạo? Có bằng chứng nào?
2. **Đánh giá:** Nguồn cho rằng kỹ thuật/tác nhân/campaign nào liên quan? Độ tin cậy ra sao?
3. **Ngữ cảnh:** Thành phần, phiên bản, cấu hình, tài sản và đường kết nối nào khiến sự việc liên quan đến chúng ta?
4. **Hành động:** Có cần kiểm kê, vá, tăng kiểm soát, giám sát hay chỉ theo dõi?
5. **Điều chưa biết:** Bản tin có phần thiếu, cũ, mâu thuẫn hoặc chưa xác minh nào?

Threat intelligence có thể sai hoặc lỗi thời. Thiết kế không nên tự mở rộng đặc quyền, tắt hệ thống trọng yếu hay chặn khách hàng chỉ vì một đầu vào không được thẩm định.

## 4. Dùng thông tin đe dọa để kiểm tra giả định kiến trúc

Mục đích quan trọng nhất của việc kết hợp open design với threat intelligence là **chuyển mô tả kỹ thuật tấn công thành câu hỏi có thể kiểm chứng về thiết kế**.

| Tình báo/quan sát | Giả định dễ sai | Câu hỏi review kiến trúc |
|---|---|---|
| Tác nhân thu thập API endpoint từ mã client và tài liệu | “API kín tên đường dẫn nên an toàn” | Nếu endpoint, tham số và giao thức bị biết, việc phân quyền vẫn ngăn đọc trái phép không? |
| Credential workload bị lộ từ hệ thống build/log | “Secret chỉ tồn tại trong môi trường nội bộ” | Token có scope, audience, thời hạn, khả năng thu hồi và nơi lưu tối thiểu không? |
| Một kẻ tấn công dùng tài khoản hợp lệ để thử ID đối tượng khác | “Đã đăng nhập là đã được quyền” | Có kiểm tra hành động–đối tượng–tenant ở điểm đọc/ghi thật không? |
| SSRF hoặc dịch vụ nội bộ bị lạm dụng để gọi endpoint khác | “Trong mạng nội bộ thì đáng tin” | Service-to-service authentication, egress và phân quyền trên endpoint nội bộ ra sao? |
| Phụ thuộc xác thực gặp lỗi và ứng dụng chuyển sang cho phép | “Duy trì uptime quan trọng hơn kiểm tra quyền” | `UNKNOWN/ERROR` có thể biến thành `ALLOW` không? Có phương án phục hồi an toàn không? |
| Lỗ hổng thư viện tạo đường thực thi mã trong worker | “Worker chỉ làm nhiệm vụ nền nên ít rủi ro” | Worker có quyền OS/DB/KMS và kết nối mạng đến đâu khi bị chiếm quyền? |
| API tải tệp bị lạm dụng qua URL lâu hết hạn | “Không biết URL là không tải được” | Đường tải có quyền, hạn dùng và khả năng thu hồi theo chính sách không? |

Các câu hỏi trên không cần biết tên của một nhóm tấn công cụ thể để có giá trị. Ngược lại, việc chỉ liệt kê tên tác nhân mà không gắn với **tài sản và điều kiện khai thác** chưa đủ để ra quyết định kiến trúc.

## 5. Quy trình chuyển threat intelligence thành yêu cầu thiết kế

Một quy trình hữu ích là **tiếp nhận → thẩm định → ánh xạ → quyết định → kiểm chứng → theo dõi**. Nó kết nối đầu vào bên ngoài với các bất biến bảo mật cần giữ.

```mermaid
flowchart TD
    I["Threat intelligence: kỹ thuật, điều kiện, nguồn, thời gian"] --> Q{"Tin có liên quan và đủ cơ sở?"}
    Q -->|"Chưa đủ"| WATCH["Giữ trạng thái theo dõi / xác minh nguồn"]
    Q -->|"Có"| A["Ánh xạ vào tài sản, phụ thuộc và ranh giới tin cậy"]
    A --> H["Nêu giả định có thể thất bại và kịch bản tấn công"]
    H --> C["Chọn kiểm soát và bất biến bảo mật"]
    C --> T["Kiểm thử đường hợp lệ, đường sai và trường hợp lỗi"]
    T --> R{"Bằng chứng đạt yêu cầu?"}
    R -->|"Không"| REWORK["Sửa thiết kế hoặc ghi rõ rủi ro chưa xử lý"]
    REWORK --> C
    R -->|"Có"| ADR["Lưu quyết định, owner, tiêu chí giám sát và xem xét lại"]
```

### 5.1. Bảng ánh xạ mẫu

| Trường | Nội dung minh họa |
|---|---|
| **Nguồn/quan sát** | Một bản phân tích mô tả kỹ thuật dùng credential hợp lệ nhưng vượt phạm vi quyền trên API |
| **Độ tin cậy và thời gian** | Có ví dụ kỹ thuật kiểm chứng được; cần đối chiếu ngày phát hành, phiên bản và môi trường |
| **Tài sản liên quan** | Báo cáo tài chính của từng tenant |
| **Ranh giới** | Client → API; API → kho kết quả; liên kết tải từ người dùng → storage |
| **Giả định bị thách thức** | “Người có token hợp lệ được tải mọi báo cáo nếu biết ID” |
| **Bất biến** | Người dùng tenant A không được đọc báo cáo tenant B; quyền tải phải hợp lệ tại thời điểm tải |
| **Biện pháp** | Ủy quyền theo đối tượng, không công khai kho, quyền tối thiểu, URL thời hạn ngắn khi phù hợp |
| **Kiểm thử** | Token hợp lệ tenant A thử báo cáo B; token hết hạn; link bị lộ; đường storage trực tiếp |
| **Quyết định** | Thiết kế phải có kiểm soát ở cả luồng API và đường tải kết quả, không dựa vào bí mật của URL |

Thao tác “ánh xạ” đặc biệt quan trọng: cùng một kỹ thuật có thể không liên quan nếu hệ thống không có thành phần hoặc điều kiện tương ứng. Không nên đưa kiểm soát tốn kém vào kiến trúc chỉ vì một báo cáo được lan truyền rộng.

### 5.2. Ba câu hỏi trước khi thay đổi thiết kế

- **Điều kiện tiền đề có tồn tại không?** Chúng ta có dùng phiên bản, giao thức, endpoint, mô hình quyền hoặc dữ liệu mà kỹ thuật này nhắm tới?
- **Hậu quả có ý nghĩa gì?** Nếu thành công, kẻ tấn công có thể đọc, sửa, làm gián đoạn hoặc mở rộng quyền ở những tài sản nào?
- **Chứng minh giảm rủi ro ra sao?** Cần ca kiểm thử, cấu hình có thể kiểm tra, điều kiện fail secure và người chịu trách nhiệm, không chỉ thêm tên một sản phẩm bảo mật.

## 6. Tình huống xuyên suốt: API xuất báo cáo và dữ liệu threat intelligence

Một nền tảng SaaS cho khách hàng tải báo cáo doanh thu theo tổ chức. Thiết kế ban đầu:

```text
Browser -> Gateway -> Report API -> Report Worker -> Object storage

Gateway: chỉ yêu cầu token hợp lệ.
Report API: nhận report_id và tenant_id từ client.
Worker: dùng credential có quyền đọc dữ liệu nhiều tenant.
Storage: kết quả có URL dài, khó đoán, không kiểm tra người tải.
Phản hồi lỗi PDP: nếu timeout, dùng quyết định ALLOW cũ không giới hạn.
```

Nhóm sản phẩm tin rằng URL khó đoán và API không được công bố rộng sẽ giảm rủi ro. Một nguồn threat intelligence đáng tin mô tả ba **kiểu hành vi** từng xuất hiện trong những hệ thống tương tự: người dùng hợp lệ đoán ID tài nguyên khác; credential của worker bị lộ; URL tải xuất hiện trong log và bị sử dụng lại.

### 6.1. Phân tích theo open design

Giả định kẻ tấn công **biết toàn bộ tên endpoint và cấu trúc request**, có một tài khoản khách hàng hợp lệ và có thể quan sát một số đường dẫn đã lộ. Họ **không** được mặc định có khóa ký, quyền admin hay credential hợp lệ của tenant khác.

Thiết kế cần giữ:

- Token người dùng phải được xác minh về nguồn, hiệu lực, phạm vi sử dụng.
- Được đăng nhập không đồng nghĩa có quyền với báo cáo của tenant khác.
- Worker chỉ đọc đúng dữ liệu cần cho tác vụ, không dùng quyền quản trị toàn DB.
- Kho kết quả không trở thành công khai chỉ vì biết object key hoặc URL nội bộ.
- Khi không đủ bằng chứng quyền, không tạo hoặc phát hành dữ liệu nhạy cảm.

Đây là cách chuyển nguyên tắc “đừng dựa vào bí mật cơ chế” thành **bất biến bảo mật**.

### 6.2. Thiết kế đề xuất

```mermaid
flowchart LR
    USER["Người dùng"] --> G["Gateway: xác thực, giới hạn lưu lượng"]
    G --> API["Report API: quyền theo người + tenant + báo cáo"]
    API -->|"Job ID, phạm vi đã xác minh"| Q["Queue hạn quyền"]
    Q --> W["Worker: workload identity riêng"]
    W --> DB[("DB: quyền truy vấn cần thiết")]
    W --> STORE["Kho riêng tư, không phát hành mặc định"]
    USER -->|"Yêu cầu tải"| DL["Download API: kiểm tra lại quyền"]
    DL --> STORE
    API -. "Sự kiện đã lọc" .-> AUD["Audit / phát hiện"]
    DL -. "Hoạt động tải" .-> AUD
```

Ở đây:

1. **Gateway** kiểm tra bằng chứng danh tính từ client, loại bỏ ngữ cảnh giả mạo và giới hạn một số hành vi lạm dụng.
2. **Report API** xác minh tài nguyên thuộc phạm vi được phép của người dùng; không tin `tenant_id` do client tự đưa như bằng chứng quyền.
3. **Queue** mang tham chiếu tác vụ và phạm vi đã kiểm chứng thay vì token người dùng đặc quyền rộng; cần bảo vệ tính toàn vẹn của job.
4. **Worker** xác minh job, điều kiện quyền phù hợp tại thời điểm chạy, dùng danh tính riêng và quyền DB tối thiểu.
5. **Storage** mặc định riêng tư; việc tạo tệp không đồng nghĩa cho mọi người tải.
6. **Download API** kiểm tra quyền truy cập kết quả trước khi trao dữ liệu hoặc một liên kết tải có phạm vi và thời hạn phù hợp.
7. **Audit** cung cấp dấu vết để phát hiện hành vi bất thường và điều tra, nhưng không lưu token hoặc nội dung báo cáo không cần thiết.

Mô hình không yêu cầu sản phẩm cụ thể. Nó minh họa những ranh giới và điều kiện cần giữ, kể cả khi một cách tấn công mới được công bố.

### 6.3. Ánh xạ tín hiệu đe dọa sang kiểm chứng

| Tín hiệu/đường tấn công | Kiểm soát được mong đợi | Bài kiểm thử |
|---|---|---|
| Người dùng hợp lệ thử ID báo cáo tenant khác | API phân quyền theo tài nguyên, tenant và chủ thể | Dùng token A đọc/đặt job/tải báo cáo B đều bị từ chối |
| Worker credential bị lộ | Quyền DB/storage theo nhiệm vụ, tách quyền quản trị | Credential worker không thể sửa IAM, đọc bảng ngoài phạm vi hoặc mở bucket |
| Link tải kết quả bị rò rỉ | Kho riêng, quyền tải hoặc URL ký có thời hạn/phạm vi | Link quá hạn, ngoài phạm vi hoặc bị thu hồi không mở được kết quả |
| PDP timeout hoặc cache quyền quá hạn | Fail secure; cache theo chính sách về tính mới | Không có `ALLOW` mới thì không tạo/tải báo cáo trái phép |
| Hàng đợi bị gửi job giả hoặc lặp | Kiểm tra nguồn job, điều kiện trạng thái, idempotency | Job sai người/tenant hoặc replay không tạo báo cáo mới ngoài quyền |

Các bài kiểm thử này **không phụ thuộc IP hoặc tên tác nhân**. Khi một chiến dịch thay IOC, cơ chế bảo vệ theo tài nguyên và ranh giới vẫn có tác dụng; IoC bổ sung dùng để giám sát và ứng cứu, không thay quyền thực thi.

## 7. Từ thông tin lỗ hổng đến kiến trúc có sức chống chịu

Threat intelligence có thể mô tả lỗ hổng trong một dependency được sử dụng. Cần phân biệt **khả năng ảnh hưởng** với **mức liên quan thực tế**:

1. **Kiểm kê thành phần:** Hệ thống có thực sự sử dụng thư viện, service, tính năng hoặc phiên bản chịu ảnh hưởng không?
2. **Kiểm tra đường khai thác:** Thành phần đó có thể được người dùng không tin cậy truy cập? Cần điều kiện xác thực hoặc quyền gì?
3. **Xem xét phạm vi đặc quyền:** Nếu bị khai thác, process có thể chạm tới tệp, secret, DB, mạng hoặc tài sản nào?
4. **Xem xét lớp bảo vệ bổ sung:** Phân đoạn mạng, input validation, sandbox, quyền hạn và kiểm soát egress có giảm tác động không?
5. **Chọn hành động:** Vá và kiểm thử khi có bản sửa phù hợp; nếu chưa thể, áp dụng biện pháp giảm thiểu được đánh giá, giới hạn phơi nhiễm hoặc tạm vô hiệu hóa tính năng rủi ro theo kế hoạch.
6. **Kiểm tra sau thay đổi:** Chứng minh lỗ hổng không còn đường ảnh hưởng đã xác định và nghiệp vụ vẫn hoạt động đúng.

Một công bố lỗ hổng không mặc nhiên yêu cầu chặn toàn bộ traffic; ngược lại, “không có bằng chứng khai thác trong log” cũng **không chứng minh hệ thống không bị ảnh hưởng**. Quyết định cần dựa trên điều kiện kỹ thuật và mức hậu quả.

### 7.1. Tính độc lập của cơ chế bảo vệ

Nếu một thư viện kiểm tra token bị lỗi, việc gọi **cùng thư viện với cùng cấu hình sai ở ba service** không tạo ba lớp phòng vệ độc lập. Cần xem nguyên nhân lỗi chung và bảo vệ bổ sung theo những cách khác nhau: kiểm tra quyền theo đối tượng, phạm vi credential, quyền DB/storage, network policy, giới hạn tác vụ và audit.

Open design giúp review **điểm yếu của cơ chế chung** mà không phải che giấu nó. Threat intelligence giúp chỉ ra kiểu lỗi nên được thử, nhưng kết quả an toàn chỉ được chứng minh bằng kiểm thử và đánh giá hệ thống cụ thể.

## 8. Open design không phải “security through obscurity”

Ẩn chi tiết đôi khi vẫn có ích ở mức **giảm nhiễu và khó khăn cho dò quét phổ thông**, nhưng không được dùng làm cơ sở duy nhất của một bất biến bảo mật.

| Biện pháp | Giá trị có thể có | Không được xem là thay thế cho |
|---|---|---|
| Đường dẫn endpoint khó đoán | Giảm yêu cầu tình cờ hoặc quét nông trong một số tình huống | Xác thực, phân quyền và giới hạn lưu lượng |
| Không công bố sơ đồ mạng nội bộ cho công chúng | Giảm lộ dữ liệu vận hành nhạy cảm | Phân đoạn mạng và quyền service |
| Giấu tên bảng/đối tượng DB khỏi client | Hạn chế thông tin lộ qua API | Tham số hóa truy vấn, role DB và phân quyền |
| Đổi tên header/field nội bộ | Có thể tránh xung đột giao thức | Xác minh nguồn header và chống giả mạo ngữ cảnh |
| Dùng URL chứa giá trị ngẫu nhiên đủ mạnh | Có thể là một **bearer capability** nếu được thiết kế có entropy, scope và hạn dùng thích hợp | Quản lý thời hạn, thu hồi, chống rò rỉ, phạm vi dữ liệu; không áp dụng như URL “bí mật vĩnh viễn” |
| Giấu mã nguồn ứng dụng | Có thể giảm tiếp cận thông tin riêng trong một số bối cảnh | Đánh giá bảo mật, kiểm thử, quyền hạn và quản lý lỗ hổng |

**Phân biệt quan trọng:** Một token ngẫu nhiên đủ mạnh hoặc URL ký có thể **được thiết kế chủ ý làm bằng chứng quyền (capability)**, với điều kiện phạm vi, thời hạn và bảo vệ chống lộ/đoán. Nó khác với một URL có tên khó đoán nhưng không có mô hình cấp quyền. Không nên kết luận mọi giá trị bí mật đều vô ích; điều cần tránh là **lấy việc giấu cơ chế thay cho chính sách truy cập**.

## 9. Kiểm soát chất lượng của threat intelligence

Mọi đầu vào tình báo nên được đánh giá trước khi ảnh hưởng đến quyết định kiến trúc:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| **Nguồn gốc (provenance)** | Ai tạo thông tin, dựa trên quan sát nào, có thể đối chiếu với nguồn độc lập không? |
| **Độ tin cậy (confidence)** | Khẳng định là quan sát được xác nhận, suy luận có cơ sở hay giả thuyết chưa kiểm chứng? |
| **Tính mới (freshness)** | Bản tin mô tả hoạt động lúc nào? IOC, domain, IP hoặc trạng thái lỗ hổng có thể đã thay đổi chưa? |
| **Tính liên quan** | Có thành phần, phiên bản, tài sản, đường tiếp xúc và điều kiện khai thác tương ứng không? |
| **Tính đầy đủ** | Bản tin thiếu điều kiện tiền đề, môi trường, đặc quyền hoặc bằng chứng nào? |
| **Khả năng hành động** | Có thể chuyển thành yêu cầu kiểm soát, kiểm thử hoặc giám sát rõ ràng không? |
| **Điều kiện chia sẻ** | Có giới hạn người nhận, phạm vi công bố hoặc thông tin nhạy cảm cần xử lý không? |

Một nguồn có uy tín vẫn có thể đưa ra kết luận chưa phù hợp với kiến trúc cụ thể. Ngược lại, một quan sát nội bộ đáng tin có thể đặc biệt giá trị khi đánh giá đường tấn công riêng của tổ chức. Nên ghi **thời điểm đánh giá và người chịu trách nhiệm**, vì kết quả cần thay đổi khi điều kiện mới xuất hiện.

### 9.1. Các cấp độ tin cậy có thể mô tả bằng lời

- **Đã xác minh:** có bằng chứng hoặc tái tạo phù hợp; có thể đưa vào yêu cầu kiểm soát và kiểm thử.
- **Có cơ sở nhưng chưa xác minh độc lập:** tạo giả thuyết threat modeling và theo dõi điều kiện.
- **Chưa đủ cơ sở hoặc mâu thuẫn:** chưa dùng làm lý do cấp quyền, tắt bảo vệ hoặc chặn rộng; cần xác minh thêm.

Không quy đổi tùy tiện nhãn “high confidence” thành xác suất phần trăm nếu nguồn không cung cấp cơ sở định lượng. Mức ưu tiên còn phụ thuộc khả năng bị tác động và hậu quả, không chỉ độ tin cậy của bản tin.

## 10. Chia sẻ thông tin mà không tạo thêm điểm rò rỉ

Open design khuyến khích khả năng **thẩm định cơ chế**, nhưng threat intelligence đôi khi chứa thông tin cực kỳ nhạy cảm: điều tra nội bộ, hệ thống đang bị tấn công, danh tính nạn nhân, IP chưa công khai, bằng chứng truy cập hoặc lỗ hổng chưa có biện pháp khắc phục.

Khi viết báo cáo hoặc chia sẻ với nhóm khác:

1. **Tách nguyên lý và bằng chứng nhạy cảm:** Có thể giải thích cơ chế bypass, nguyên nhân gốc và yêu cầu sửa mà không gửi khóa, token, dữ liệu khách hàng hoặc toàn bộ topology production.
2. **Phân loại và tuân thủ điều kiện chia sẻ:** Tôn trọng nhãn chia sẻ của bên cung cấp, ví dụ quy tắc Traffic Light Protocol (TLP) khi áp dụng, hợp đồng và chính sách nội bộ.
3. **Giảm dữ liệu:** Chỉ gửi các trường cần cho mục đích phân tích, kiểm tra hoặc ứng cứu.
4. **Kiểm soát người nhận và lưu giữ:** Dùng kênh được phép, cấp quyền tối thiểu, có thời hạn và dấu vết phù hợp.
5. **Không tự động công bố chỉ dấu hoặc chi tiết khai thác** chỉ vì chúng xuất hiện trong dữ liệu được ingest.
6. **Quy trình công bố lỗ hổng có trách nhiệm:** Phối hợp với bên sở hữu, đánh giá tác động và lựa chọn thời điểm/nội dung công bố phù hợp.

Open design không có nghĩa “đưa mọi thứ lên Internet để được kiểm tra”. Phương án hợp lý có thể là **review độc lập trong phạm vi kiểm soát**, mô hình đe dọa chia sẻ với nhóm cần biết, kiểm thử bảo mật và công bố thông tin kỹ thuật sau khi giảm rủi ro phù hợp.

## 11. Intelligence không được thay thế bất biến bảo mật

Một hệ thống có thể dùng threat intelligence để hỗ trợ **phát hiện hoặc đánh giá rủi ro động** nhưng vẫn phải xác định rõ điều gì là kiểm soát bắt buộc.

Ví dụ một API phân biệt:

```text
Core authorization:
  authenticated_identity
  AND permitted_action_on_resource
  AND valid_context

Adaptive risk signals:
  source_reputation
  unusual_request_pattern
  recently_seen_attack_technique

Decision:
  - If core authorization fails or is unknown: do not release resource.
  - If core authorization succeeds but risk is elevated:
      apply an approved step-up check, limitation or investigation policy.
  - If intelligence feed is absent or stale:
      do not interpret that as positive authorization.
```

Đầu vào tình báo có thể bổ sung các biện pháp phát hiện, chống lạm dụng, xác thực tăng cường hoặc giới hạn phiên theo chính sách. **Một địa chỉ IP “không nằm trong blacklist” không phải bằng chứng được xem tài liệu**. Một IP bị gắn cờ cũng có thể là hạ tầng dùng chung hoặc bị báo sai; quyết định chặn có tác động lớn phải xét bằng chứng và cơ chế xử lý sai lệch.

### 11.1. Khi feed tình báo bên ngoài bị lỗi

| Sự cố | Phản ứng không an toàn | Hướng thiết kế |
|---|---|---|
| Feed IOC timeout | Bỏ mọi kiểm tra xác thực/ủy quyền để giữ hiệu năng | Tiếp tục kiểm soát cốt lõi; áp dụng chính sách riêng cho tín hiệu rủi ro không khả dụng |
| Feed trả JSON thiếu/sai schema | Diễn giải `null` là “an toàn tuyệt đối” | Ghi nhận `UNKNOWN/ERROR`, không dùng như bằng chứng tin cậy |
| IOC cũ bị tái sử dụng sai | Chặn vô thời hạn mọi client trên một IP dùng chung | TTL, kiểm tra lại ngữ cảnh, theo dõi false positive và cơ chế khôi phục |
| Feed bị đầu độc hoặc sai nguồn | Tự áp dụng chính sách chặn/cấp quyền diện rộng | Xác thực nguồn, giới hạn phạm vi tác động, kiểm duyệt thay đổi nhạy cảm |
| Không có nguồn tình báo về một kỹ thuật mới | Suy ra “không có đe dọa” | Giữ các bất biến và kiểm soát nền tảng; tiếp tục threat modeling |

Thiết kế *fail secure* phải dựa vào mục tiêu của từng luồng: nếu một thao tác được chính sách yêu cầu kiểm tra tín hiệu rủi ro bổ sung bắt buộc, khi nguồn không sẵn sàng có thể phải tạm chặn hoặc chuyển sang xác minh thay thế đã được phê duyệt. Không tự động cho phép chỉ vì dịch vụ ngoài gặp lỗi.

## 12. Kết hợp open design với phòng vệ chiều sâu

Open design khiến các giả định được nêu rõ; threat intelligence cho ví dụ về cách giả định đó có thể bị phá. **Defense in depth** bảo đảm một lỗi đơn lẻ không nhất thiết mở được mọi tài sản.

| Lớp bảo vệ | Điều có thể công khai/review | Tình huống đe dọa | Tác dụng cần chứng minh |
|---|---|---|---|
| Xác thực | Giao thức, điều kiện xác minh, trạng thái lỗi | Token giả, token sai audience, credential bị lộ | Không chấp nhận danh tính sai; có hạn dùng/thu hồi phù hợp |
| Phân quyền theo đối tượng | Mô hình chủ thể–hành động–tài nguyên | Người hợp lệ thử ID thuộc tenant khác | Không trả dữ liệu ngoài phạm vi |
| Quyền service | Ma trận quyền, nguyên tắc cấp scope | Worker bị chiếm quyền | Không đọc/ghi tài sản khác, không quản trị IAM/DB |
| Cô lập dữ liệu | Chính sách kho và ranh giới | Object key hoặc link bị lộ | Không truy cập trực tiếp nếu thiếu quyền/bằng chứng phù hợp |
| Quản lý phụ thuộc | Đầu vào/đầu ra, quyền và vòng đời | Lỗ hổng thư viện hoặc API đối tác | Có kiểm soát đầu vào, hạn quyền, cơ chế vá/giảm thiểu |
| Audit và ứng cứu | Loại sự kiện, quy trình phát hiện/thu hồi | Kẻ tấn công dùng quyền hợp lệ bị đánh cắp | Phát hiện hành vi bất thường, cô lập và đối soát |

**Không đếm lớp theo số sản phẩm.** Hai bộ lọc dùng cùng quy tắc sai có thể cùng thất bại; một endpoint được giấu đi không phải lớp phân quyền. Điều cần hỏi là “nếu đối thủ hiểu và vượt qua lớp A, lớp B còn ngăn hoặc giới hạn được điều gì?”.

## 13. Đánh giá ưu tiên khi có nhiều thông tin đe dọa

Đội thiết kế thường phải chọn giữa nhiều công việc: vá thư viện, siết quyền worker, đóng endpoint cũ, bổ sung giám sát, thay cách cấp token hoặc kiểm thử phân quyền. Không nên chọn chỉ theo số lượng bài báo nói về một kiểu tấn công.

Một cách ra quyết định định tính:

| Tiêu chí | Câu hỏi |
|---|---|
| **Mức liên quan** | Hệ thống có điều kiện tiền đề và đường tiếp xúc tương ứng không? |
| **Mức hậu quả** | Dữ liệu, quyền điều khiển, toàn vẹn hoặc khả dụng bị ảnh hưởng đến đâu? |
| **Phơi nhiễm** | Đường truy cập là công khai, nội bộ hay chỉ một công việc được cấp quyền? |
| **Bằng chứng** | Nguồn đủ đáng tin, kịp thời và có thể đối chiếu không? |
| **Khả năng giảm thiểu** | Biện pháp sửa nguyên nhân gốc hay chỉ chặn một IOC tạm thời? |
| **Chi phí/đánh đổi** | Hiệu năng, downtime, vận hành, quyền riêng tư, rủi ro thay đổi và khả năng rollback ra sao? |
| **Rủi ro còn lại** | Sau biện pháp, kẻ tấn công có đường khác hoặc lỗi chung giữa các lớp không? |

**Ví dụ:** Đóng một endpoint debug có quyền quản trị nhưng không dùng tới có thể loại hẳn một đường tấn công. Thêm hàng nghìn IP vào danh sách chặn chỉ giảm một phần traffic quan sát được và có thể chặn nhầm người dùng. Nếu endpoint debug có tác động nghiêm trọng và đang mở, việc xử lý nó có thể là ưu tiên kiến trúc tốt hơn, tùy ngữ cảnh và mức độ khẩn cấp được xác minh.

### 13.1. Không nhầm mức độ khẩn cấp với mức độ chắc chắn

Đôi khi bằng chứng chưa hoàn chỉnh nhưng hậu quả tiềm ẩn rất lớn. Nhóm có thể áp dụng biện pháp giảm phơi nhiễm **có thể đảo ngược và ít ảnh hưởng**, đồng thời tiếp tục xác minh; không cần đợi có bản phân tích hoàn hảo để làm một thay đổi bảo vệ hợp lý. Ngược lại, việc cắt quyền hoặc vô hiệu hóa một dịch vụ trọng yếu cần kế hoạch tác động, owner, quan sát và phục hồi thích hợp.

## 14. Ví dụ ADR: từ giả định bí mật endpoint đến kiến trúc kiểm chứng được

**Bối cảnh:** Report API đang dựa vào URL khó đoán và bearer token quyền rộng. Một phân tích đe dọa cho thấy kỹ thuật khai thác chức năng xuất dữ liệu bằng tài khoản hợp lệ có thể áp dụng cho mô hình API này. Cần quyết định thiết kế trước khi mở dịch vụ cho khách hàng mới.

| Mục ADR | Nội dung |
|---|---|
| **Tài sản** | Báo cáo doanh thu riêng tư của từng tenant và credential worker |
| **Vấn đề** | Biết URL hoặc có token hợp lệ của một tenant có thể bị hiểu nhầm là đủ quyền tải dữ liệu khác |
| **Giả định open design** | Đối thủ biết endpoint, schema request và workflow tổng quát nhưng không có khóa bí mật hợp lệ của tổ chức |
| **Nguồn threat intelligence** | Kỹ thuật truy cập sai đối tượng và lạm dụng credential; cần ghi nguồn, thời gian và điều kiện liên quan |
| **Phương án A** | Tiếp tục dùng đường dẫn khó đoán, giữ token rộng, bổ sung chặn IP |
| **Phương án B** | Kiểm tra quyền theo đối tượng, thu hẹp credential, kho riêng, ràng buộc link tải, kiểm thử xuyên ranh giới |
| **Quyết định** | Chọn B vì giảm nguyên nhân gốc thay vì phụ thuộc bí mật đường dẫn hoặc danh sách IOC ngắn hạn |
| **Đánh đổi** | Tăng công kiểm thử quyền, quản lý token/job và kiểm soát đường tải; có thể tăng độ trễ ở vài thao tác |
| **Bất biến** | Không đọc chéo tenant; thiếu quyết định quyền hợp lệ không phát hành dữ liệu; worker không được mở rộng quyền |
| **Bằng chứng chấp nhận** | Người A thử report B; token sai/đã thu hồi; URL lộ; job replay; worker quyền hạn chế; PDP lỗi |
| **Theo dõi** | Lỗi truy cập sai phạm vi, tình trạng token/credential, số đường tải, kết quả thử lỗi, độ trễ và alert bất thường |
| **Rủi ro còn lại** | Lỗi logic chính sách, sai cấu hình quyền kho hoặc các nguyên nhân lỗi chung; cần giám sát và review định kỳ |

ADR phải nêu **giả định nào đã được thay đổi nhờ thông tin đe dọa** và **bằng chứng nào cho thấy phương án mới bảo vệ đúng tài sản**. Nói “đã tích hợp threat intelligence” không đủ để chứng minh kiến trúc an toàn.

## 15. Bài tập thực hành

**Tình huống:** Một ứng dụng quản lý hồ sơ y tế dùng API `/v1/records/{id}`, worker xuất dữ liệu, kho tệp riêng và hệ thống threat intelligence của một nhà cung cấp. Nhóm phát triển đang cân nhắc:

- Không công bố endpoint để giảm nguy cơ tấn công.
- Dùng một service credential có quyền đọc toàn bộ hồ sơ để đơn giản hóa tích hợp.
- Nếu feed IOC nói IP đang “sạch”, bỏ kiểm tra quyền theo hồ sơ nhằm giảm độ trễ.
- Khi feed IOC timeout, vẫn cho phép để không gián đoạn người dùng.
- Ghi toàn bộ body yêu cầu vào log khi phát hiện bất thường để điều tra.

Một báo cáo mới mô tả tác nhân sử dụng tài khoản đã đăng nhập để truy cập nhầm đối tượng, lạm dụng credential của dịch vụ và đọc lại URL chia sẻ bị lộ. Hãy trả lời:

1. Các đề xuất trên vi phạm open design, least privilege, fail secure hoặc giảm bề mặt tấn công ở đâu?
2. Thiết kế lại luồng từ người dùng tới API, worker, kho dữ liệu và log. Ranh giới nào phải kiểm tra quyền theo hồ sơ?
3. Phân loại thông tin trong bản báo cáo: đâu là kỹ thuật tấn công có giá trị kiến trúc, đâu là IOC có thể thay đổi?
4. Nếu tên endpoint, cấu trúc request và tài liệu API bị công khai, những bất biến nào vẫn phải đúng?
5. Khi threat feed thiếu/sai hoặc timeout, đâu là hành vi đúng với kiểm soát truy cập cốt lõi? Khi phát hiện rủi ro tăng cao, có thể bổ sung biện pháp gì?
6. Đề xuất ít nhất sáu bài kiểm thử và mô tả bằng chứng chấp nhận được trước khi triển khai.

**Gợi ý hướng giải:**

- Việc giấu endpoint không thay kiểm tra quyền; token service đọc toàn bộ hồ sơ làm tăng hậu quả nếu bị lộ. Điểm quyết định quyền không được dựa vào kết luận `IP clean`.
- Xác thực danh tính người dùng và **ủy quyền theo từng hồ sơ**, kiểm tra đúng chủ thể, thao tác, quan hệ quyền và trạng thái hồ sơ; ràng buộc quyền của worker và đường tải đối với kho riêng tư.
- Threat intelligence về **kỹ thuật** giúp đặt tình huống kiểm thử bền vững; IP/domain/hash chủ yếu phục vụ phát hiện và có vòng đời thay đổi nhanh hơn.
- Khi feed lỗi, không tự cho phép đọc hồ sơ ngoài chính sách. Với tác vụ có xác minh rủi ro bắt buộc, áp dụng chính sách thay thế đã được duyệt hoặc chuyển trạng thái chờ/từ chối phù hợp.
- Không ghi nội dung hồ sơ, token, cookie hoặc body nhạy cảm chỉ vì log lỗi; dùng log có cấu trúc, chỉ các trường cần thiết và hạn quyền.
- Bằng chứng có thể gồm: user A không đọc hồ sơ B; token sai audience không được chấp nhận; credential worker không quản trị DB; link tải hết hạn không dùng lại; PDP timeout không làm lộ hồ sơ; feed giả/sai schema không tự biến thành cho phép; log không chứa dữ liệu nhạy cảm; đường API nội bộ không bypass quyền.

## 16. Checklist trước khi chấp nhận thiết kế

- [ ] Cơ chế bảo mật vẫn giữ các bất biến nếu đối thủ biết tên endpoint, luồng giao thức và quy tắc triển khai tổng quát?
- [ ] Đã phân biệt bí mật hợp lệ (khóa, token) với việc giấu thuật toán, cấu trúc request hoặc tên đường dẫn?
- [ ] Đã sử dụng cơ chế, giao thức hoặc thuật toán có thể thẩm định và tránh tự tạo cơ chế bí mật khó kiểm tra?
- [ ] Đã nhận diện tài sản, hành động, chủ thể, ranh giới tin cậy và đường truy cập thực tế?
- [ ] Threat intelligence được ghi rõ nguồn gốc, độ tin cậy, thời gian, điều kiện áp dụng và giới hạn thông tin?
- [ ] Đã phân biệt kỹ thuật đe dọa, lỗ hổng, chiến dịch, chỉ dấu và suy luận chưa được xác nhận?
- [ ] Đã ánh xạ đầu vào threat intelligence vào các giả định thất bại, kiểm soát và ca kiểm thử cụ thể?
- [ ] Không dùng danh sách IOC hoặc độ “sạch” của IP thay cho xác thực và phân quyền theo tài nguyên?
- [ ] Đã kiểm tra quyền người dùng, workload, DB/storage và điều kiện phát hành/tải dữ liệu?
- [ ] Credential, token, scope, thời hạn, khả năng thu hồi và đường chuyển tiếp được giới hạn theo nhiệm vụ?
- [ ] Hệ thống vẫn fail secure khi PDP, feed, dependency, cache hoặc dữ liệu tình báo lỗi/thất lạc?
- [ ] Có lớp phòng vệ độc lập khi một điểm kiểm tra hoặc một credential bị xâm phạm?
- [ ] Đã xem xét đường đi vòng qua endpoint nội bộ, debug, quản trị, link tải, hàng đợi và bên thứ ba?
- [ ] Báo cáo/IOC chia sẻ theo chính sách, không lộ bí mật, dữ liệu khách hàng hoặc chi tiết điều tra không được phép?
- [ ] Đã lựa chọn giải pháp theo mức liên quan, hậu quả, bằng chứng và đánh đổi thay vì theo độ nổi bật của tin tức?
- [ ] ADR có owner, giả định, quyết định, rủi ro còn lại và bằng chứng kiểm thử để review trước triển khai?

**Điểm cần nhớ:** *Open design* yêu cầu cơ chế bảo vệ **không phụ thuộc vào sự bí mật của thiết kế**; *threat intelligence* giúp nhận ra cách các giả định bảo mật có thể bị thử thách trong thực tế. Hãy giả định đối thủ hiểu cách hệ thống vận hành, bảo vệ các bí mật thực sự, đánh giá nguồn tình báo theo ngữ cảnh, chuyển kỹ thuật tấn công thành các bất biến và bài kiểm thử, đồng thời giữ đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi an toàn ở mọi ranh giới quan trọng. Điều cần chứng minh không phải hệ thống “khó bị tìm thấy”, mà là **khi bị tìm thấy và bị thử, những hành động trái phép vẫn không thực hiện được**.
