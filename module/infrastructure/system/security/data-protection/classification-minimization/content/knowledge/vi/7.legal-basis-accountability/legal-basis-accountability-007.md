# Data owner approval

## 1. Data owner approval là gì và giải quyết vấn đề nào?

Trong quản trị dữ liệu, **data owner approval** là quyết định của **chủ sở hữu dữ liệu (data owner)** hoặc người được ủy quyền hợp lệ đối với một đề xuất sử dụng, truy cập, chia sẻ, biến đổi, lưu giữ hoặc xóa dữ liệu trong **phạm vi thẩm quyền được giao**. Quyết định phải dựa trên mục đích cụ thể, mức phân loại, tính cần thiết, đối tượng được nhận, rủi ro và các điều kiện bắt buộc khác. Nó phải có thể truy vết và được thực thi bằng kiểm soát kỹ thuật hoặc quy trình vận hành.

Chủ đề **“Data owner approval”** nằm trong chương **Cơ sở và trách nhiệm** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung vào thiết kế chính sách phân loại và tối thiểu hóa dữ liệu: kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ, masking, giảm thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời. Phê duyệt của data owner là **điểm kiểm soát trách nhiệm** để các quyết định sử dụng dữ liệu được ghi nhận và chuyển thành hành vi thực tế của hệ thống.

Ví dụ, nhóm phân tích yêu cầu sao chép toàn bộ dữ liệu đơn hàng sang công cụ BI. Chủ sở hữu dữ liệu không nên chỉ bấm “Approve” vì nhóm đó thuộc cùng công ty. Người phê duyệt phải biết **công cụ cần đo chỉ số gì, có thật sự cần họ tên và số điện thoại không, bản sao nằm ở đâu, ai được tải, dữ liệu sẽ được giữ bao lâu, và điều kiện xử lý đã được bộ phận có thẩm quyền xác minh hay chưa**.

Sau bài học, người học có thể:

1. Phân biệt **data owner approval**, **căn cứ/điều kiện xử lý hợp lệ**, **chấp thuận của chủ thể dữ liệu**, **phê duyệt an toàn thông tin** và **quyền kỹ thuật**.
2. Xác định những thay đổi nào bắt buộc trình data owner và hồ sơ tối thiểu của một yêu cầu.
3. Xây dựng luồng phê duyệt có kiểm tra mục đích, phân loại, phạm vi chia sẻ, tối thiểu hóa, retention và xử lý bản sao.
4. Thiết lập thẩm quyền, phân công vai trò, cơ chế xử lý xung đột, ngoại lệ và thời hạn hiệu lực.
5. Chuyển quyết định được duyệt thành kiểm soát đối với API, IAM, export, log, BI, test, backup và xóa dữ liệu.
6. Thu thập bằng chứng kiểm chứng và đánh giá lại khi mục đích, dữ liệu hoặc bên nhận thay đổi.

## 2. Trước hết, phân biệt các loại “được phép”

Một hoạt động xử lý dữ liệu có thể cần **nhiều điều kiện đồng thời**; việc thỏa mãn một điều kiện không làm những điều kiện còn lại tự động được đáp ứng.

| Khái niệm | Câu hỏi cần trả lời | Chủ thể hoặc căn cứ điển hình |
| --- | --- | --- |
| **Business necessity** | Dữ liệu có thực sự cần cho kết quả nghiệp vụ cụ thể? Có cách ít dữ liệu hơn không? | Nhóm đề xuất và data owner, có tư vấn của steward |
| **Điều kiện/căn cứ xử lý hợp lệ** | Hoạt động có được phép theo chính sách, hợp đồng và pháp luật áp dụng không? | Đánh giá của bộ phận có thẩm quyền, pháp chế/quyền riêng tư khi cần |
| **Chấp thuận của chủ thể dữ liệu** | Cá nhân có đưa ra sự đồng ý phù hợp trong tình huống pháp luật hoặc chính sách yêu cầu không? | Quy trình lấy và quản lý sự đồng ý theo căn cứ áp dụng |
| **Data owner approval** | Chủ sở hữu có cho phép sử dụng tài sản này vào mục đích, phạm vi và thời hạn đề xuất không? | Data owner hoặc người được ủy quyền đúng phạm vi |
| **Security approval / risk acceptance** | Các kiểm soát đã đáp ứng yêu cầu? Ai có thẩm quyền chấp nhận phần rủi ro còn lại? | Security và cấp chấp nhận rủi ro theo quy định nội bộ |
| **Technical authorization** | Danh tính/tác nhân được truy cập dữ liệu nào trong phiên gọi hiện tại? | IAM, policy engine, ứng dụng, database |

**Data owner approval không tạo ra căn cứ pháp lý**. Phê duyệt nội bộ không thay thế việc xác định nghĩa vụ thông báo, điều kiện xử lý, yêu cầu đối với dữ liệu nhạy cảm hoặc quyền của chủ thể dữ liệu theo quy định áp dụng. Đồng thời, nếu pháp luật cho phép một hoạt động trong điều kiện nhất định, tổ chức vẫn có thể yêu cầu **phê duyệt nội bộ** và kiểm soát rủi ro bổ sung.

Không nên nhầm **data owner** với **người mà dữ liệu cá nhân mô tả**. Trong chính sách quản trị nội bộ, data owner thường là một vai trò chịu trách nhiệm đối với tài sản dữ liệu, còn **chủ thể dữ liệu** là cá nhân có quyền và lợi ích liên quan tới dữ liệu cá nhân của mình. Một quyết định của data owner không thể tự làm mất quyền của cá nhân đó.

### 2.1. Một phê duyệt tốt chỉ có giá trị trong phạm vi xác định

So sánh hai quyết định:

- **Mơ hồ:** “Phê duyệt nhóm Analytics dùng dữ liệu khách hàng”.
- **Có thể kiểm chứng:** “Phê duyệt job tổng hợp giao nhận theo tỉnh/tháng; chỉ xuất tháng, tỉnh, số đơn giao thành công và thời gian giao trung bình sang workspace BI đã định danh; quyền xem chỉ thuộc nhóm vận hành; không xuất họ tên/điện thoại/địa chỉ, không cho phép chia sẻ tiếp; tuân theo retention đã duyệt; rà soát khi thay công cụ hoặc mục đích”.

Quyết định thứ hai có **ranh giới để thiết kế API, quyền và bài kiểm thử**. Khi không có ranh giới, một phê duyệt có thể bị hiểu thành quyền sử dụng dữ liệu cho nhiều hoạt động không được xem xét ban đầu.

## 3. Xác định ai có thẩm quyền phê duyệt

Không phải người có quyền truy cập dữ liệu đều có quyền cấp phép cho bên khác. Chủ sở hữu dữ liệu cần được **chỉ định rõ** trong data inventory hoặc quy chế quản trị. Tại hệ thống nhiều miền, một dataset có thể kết hợp dữ liệu của nhiều owner; khi đó phải xác định quy trình đồng phê duyệt hoặc một cơ quan quyết định phù hợp.

| Vai trò | Phần việc và giới hạn |
| --- | --- |
| **Data owner** | Chịu trách nhiệm về mục đích, mức phân loại, phạm vi sử dụng và quyết định chia sẻ theo ủy quyền; có quyền từ chối hoặc yêu cầu thu hẹp |
| **Data steward** | Chuẩn hóa hồ sơ, kiểm tra inventory/lineage, đề xuất nhãn, tìm dữ liệu thừa, theo dõi quyết định và bằng chứng |
| **Business/product owner đề xuất** | Giải thích nhu cầu, kết quả, thời hạn, phương án ít dữ liệu và tác động nếu không được cấp quyền |
| **Technical owner/custodian** | Đánh giá tính khả thi, nơi dữ liệu cư trú, IAM, API, log, backup, xóa và triển khai kiểm soát được duyệt |
| **Security** | Đánh giá kịch bản đe dọa, phân quyền, kiểm soát bảo vệ, phần rủi ro còn lại và các trường hợp cần chuyển cấp |
| **Privacy/legal/compliance** | Tư vấn hoặc xác minh điều kiện/căn cứ xử lý, nghĩa vụ áp dụng, giới hạn mục đích, thỏa thuận với đối tác |
| **Người có thẩm quyền chấp nhận rủi ro** | Quyết định có chấp nhận ngoại lệ hoặc rủi ro còn lại hay không theo khung quản trị riêng |
| **Data consumer/bên nhận** | Chứng minh phạm vi dữ liệu cần nhận; chịu trách nhiệm tuân thủ mục đích, giới hạn export và thời hạn giữ |

Với tổ chức nhỏ, một người có thể kiêm nhiều vai trò, nhưng cần ghi **vai trò đang thực hiện khi ra quyết định**. Ví dụ, kỹ sư vận hành có quyền tạo bản sao backup có thể không có quyền phê duyệt việc chuyển dữ liệu đó cho đối tác quảng cáo.

### 3.1. Mẫu phân công RACI

RACI gồm **R** (Responsible – thực hiện), **A** (Accountable – chịu trách nhiệm cuối cùng), **C** (Consulted – tham vấn) và **I** (Informed – được thông báo).

| Hoạt động | Data owner | Data steward | Đội yêu cầu | Security/Privacy | Engineering |
| --- | --- | --- | --- | --- | --- |
| Định nghĩa và chứng minh mục đích | A | C | **R** | C | C |
| Thu thập metadata và kiểm tra đủ hồ sơ | A | **R** | C | C | C |
| Đề xuất phân loại và phương án tối thiểu hóa | A | **R** | C | C | C |
| Đánh giá điều kiện xử lý chuyên môn | C | C | C | **R** theo phân công | I |
| Phê duyệt phạm vi chia sẻ của tài sản | **A/R** | C | I | C | C |
| Phê duyệt ngoại lệ vượt ngưỡng rủi ro | C | C | I | C hoặc R | C; cấp được ủy quyền làm A |
| Thực thi IAM, field scope, TTL, log controls | A | C | C | C | **R** |
| Kiểm chứng phạm vi sau triển khai và rà soát | A | **R** | C | C | **R** phần kỹ thuật |

Đây là ví dụ để thiết kế quản trị, không phải quy định bắt buộc. Thẩm quyền thật phải dựa trên quy chế, phân quyền và yêu cầu áp dụng. **Data owner không được tự nhận quyền phê duyệt ngoại lệ pháp lý hoặc chấp nhận rủi ro vượt cấp** nếu tổ chức không giao quyền đó.

## 4. Những tình huống cần data owner approval

Không nhất thiết mọi truy vấn thường ngày đều phải mở ticket mới. Tổ chức nên phê duyệt **mục đích, nhóm người dùng, loại xử lý và phạm vi dữ liệu** ở cấp chính sách hoặc yêu cầu, sau đó để hệ thống thực thi từng truy cập trong phạm vi đó. Khi điều kiện quan trọng thay đổi, cần đánh giá lại.

| Tình huống | Vì sao cần xem xét | Phạm vi cần quyết định |
| --- | --- | --- |
| **Mục đích xử lý mới** | Có thể ngoài mục đích đã duyệt | Kết quả, căn cứ, trường, người nhận, retention |
| **Thêm bên nhận/đối tác** | Dữ liệu tới môi trường, quyền và nghĩa vụ mới | Bên nhận, trường/bản ghi, chia sẻ tiếp, vị trí xử lý, xóa |
| **Mở quyền xem hoặc export hàng loạt** | Tăng lượng dữ liệu mà một tài khoản có thể lấy | Đối tượng, vai trò, hạn mức, lý do, audit |
| **Dùng dữ liệu thật trong dev/staging** | Tạo bản sao trong môi trường có cấu hình khác | Số dòng, khử nhận dạng, thời hạn và ngoại lệ |
| **Tạo kho BI, search index, file export mới** | Tăng điểm lưu, rủi ro ghép nối và khó xóa | Schema dẫn xuất, quyền, pipeline, lifecycle |
| **Thêm trường nhạy cảm hoặc ghép nguồn** | Tác động và khả năng tái nhận dạng thay đổi | Phân loại lại, phép xử lý, kiểm soát |
| **Kéo dài retention hoặc thay chính sách xóa** | Tăng thời gian dữ liệu tồn tại | Nhu cầu, nghĩa vụ giữ, bản sao, điều kiện hết hạn |
| **Chuyển vị trí lưu hoặc hạ tầng đối tác** | Ranh giới truy cập, vị trí xử lý và nhà cung cấp đổi | Hạ tầng, khu vực, nghĩa vụ, kiểm soát và hợp đồng |
| **Ngừng xử lý/xóa dữ liệu nhạy cảm** | Có thể tác động nghiệp vụ, chứng cứ hoặc nghĩa vụ giữ | Kết thúc mục đích, ngoại lệ giữ, cơ chế xóa |

Một ví dụ về trường hợp **không cần duyệt thủ công mỗi lần**: nhân viên hỗ trợ đã được cấp quyền đọc những trường cụ thể của **đơn họ đang xử lý**, trong thời hạn và phạm vi chính sách đã phê duyệt. Ứng dụng vẫn phải kiểm tra danh tính và quyền của mỗi request. Nếu nhân viên muốn export **toàn bộ khách hàng** thì đó là thay đổi phạm vi, cần bước kiểm soát tương ứng.

### 4.1. Tự động hóa dưới một chính sách đã phê duyệt

Có thể cho phép các quyết định truy cập thông thường dựa trên **policy-as-code**, ví dụ role, tenant, đơn được phân công và trạng thái đơn. Automation chỉ áp dụng trong ranh giới đã được owner chấp thuận; nó **không thay thế đánh giá mục đích mới** hoặc điều kiện pháp lý.

## 5. Hồ sơ yêu cầu phê duyệt phải có những gì?

Với dữ liệu nhạy cảm, phê duyệt chỉ có giá trị khi người quyết định nhìn thấy thông tin cần thiết để cân nhắc. Tối thiểu gồm:

| Nhóm | Thông tin cần có | Mục đích của thông tin |
| --- | --- | --- |
| **Định danh** | request_id, ngày, người đề xuất, owner, mục tiêu | Truy vết yêu cầu |
| **Mục đích** | purpose_id, đầu ra nghiệp vụ, trường hợp sử dụng, thời hạn | Phân biệt nhu cầu cụ thể và mục tiêu chung chung |
| **Dữ liệu** | asset_id, nhãn phân loại, field scope, record scope | Biết chính xác dữ liệu nào được xử lý |
| **Thao tác** | đọc, sửa, tổng hợp, truyền, export, tạo bản sao, xóa | Phân quyền phù hợp |
| **Luồng và lưu trữ** | nguồn, đích, vị trí, hệ thống thứ ba, log/backup/test | Nhìn thấy các điểm phơi lộ mới |
| **Tối thiểu hóa** | phương án ít dữ liệu hơn, lý do từng trường cần thiết | Tránh cấp thừa |
| **Điều kiện xử lý** | căn cứ và đánh giá của bộ phận có thẩm quyền, các hạn chế | Không dùng phê duyệt nội bộ thay điều kiện khác |
| **Kiểm soát** | IAM, masking, encryption, giám sát, giới hạn export | Giảm khả năng và tác động sự cố |
| **Vòng đời** | retention, thời điểm kết thúc, trigger xóa, backup/đối tác | Tránh dữ liệu tồn tại vô hạn |
| **Quyết định** | người duyệt, vai trò, trạng thái, điều kiện, hạn hiệu lực, bằng chứng | Chuyển thành chính sách có thể kiểm chứng |

Một bản ghi **“approved=true”** không có mục đích, đối tượng, mức dữ liệu hoặc thời hạn là quá yếu để được dùng làm căn cứ thực thi quyền.

### 5.1. Ví dụ mô tả yêu cầu tốt

Đội vận hành muốn đối chiếu tỷ lệ giao thất bại theo **tháng và tỉnh**. Yêu cầu hợp lý có thể nêu:

> Đề nghị cấp cho không gian BI nội bộ một bảng tổng hợp gồm tháng, tỉnh, số đơn hoàn tất, số đơn thất bại và thời gian giao trung bình. Không chuyển họ tên, số điện thoại, địa chỉ chi tiết hay mã định danh khách hàng. Bảng được tái tạo từ nguồn giao dịch và được giữ theo lịch phân tích đã duyệt; quyền xem chỉ dành cho nhóm phụ trách vận hành.

Người duyệt có thể yêu cầu thêm đánh giá **nhóm quá nhỏ** hoặc khả năng suy ra danh tính từ tổ hợp nhiều báo cáo. Điều này cho thấy “dữ liệu tổng hợp” vẫn cần kiểm tra tác động chứ không mặc nhiên là công khai.

## 6. Quy trình phê duyệt từ đề xuất tới thực thi

~~~mermaid
flowchart TD
    A[Đề nghị xử lý hoặc chia sẻ dữ liệu] --> B[Data steward kiểm tra hồ sơ và inventory]
    B --> C{Mục đích, owner, trường và bên nhận đã rõ?}
    C -->|Chưa| D[Trả yêu cầu bổ sung bằng chứng]
    D --> B
    C -->|Rõ| E[Đánh giá tính cần thiết và phương án ít dữ liệu]
    E --> F[Kiểm tra nhãn, căn cứ xử lý và rủi ro]
    F --> G{Có điều kiện bắt buộc chưa đáp ứng?}
    G -->|Có| H[Không triển khai; chuyển nhóm có thẩm quyền]
    G -->|Không| I[Data owner xét phạm vi và điều kiện]
    I --> J{Quyết định}
    J -->|Reject| K[Ghi lý do từ chối]
    J -->|Request changes| D
    J -->|Approve có điều kiện| L[Triển khai kiểm soát và xác minh điều kiện]
    J -->|Approve| L
    L --> M{Kiểm chứng kỹ thuật PASS?}
    M -->|Không| N[Chặn kích hoạt và sửa lỗi]
    N --> L
    M -->|Có| O[Kích hoạt trong phạm vi và thời hạn được duyệt]
    O --> P[Theo dõi, tái chứng nhận, thu hồi hoặc xóa]
~~~

### Bước 1 – Nhận yêu cầu

Người đề xuất mô tả **đầu ra mong muốn**, không chỉ gửi danh sách cột muốn tải. Nếu yêu cầu “cần toàn bộ dữ liệu khách hàng để phân tích” thì steward yêu cầu thu hẹp theo loại phân tích, số bản ghi, thời gian, bên nhận và cách biểu diễn dữ liệu.

### Bước 2 – Kiểm tra inventory và ranh giới

Đối chiếu **data asset, owner, mức phân loại, data lineage, nguồn gốc và các bản sao**. Nếu chưa biết ai sở hữu dữ liệu hoặc nó sẽ đi qua những đâu, cần làm rõ trước khi phê duyệt. Tập dữ liệu gộp nhiều miền có thể đòi hỏi sự đồng ý của nhiều owner hoặc hội đồng đã được ủy quyền.

### Bước 3 – Đánh giá necessity và phương án ít dữ liệu

Yêu cầu giải thích từng nhóm trường hoặc phép xử lý liên quan tới kết quả nghiệp vụ. Đặt câu hỏi: *Có thể tính tại nguồn, tổng hợp trước khi gửi, giới hạn theo đơn/tenant, chỉ chia sẻ mã tham chiếu, rút độ chính xác hoặc dùng dữ liệu giả không?* Nếu phương án ít dữ liệu đáp ứng yêu cầu, cần ưu tiên phương án đó.

### Bước 4 – Xác minh điều kiện xử lý và đánh giá rủi ro

Nhóm được giao thẩm quyền kiểm tra **điều kiện xử lý**, nghĩa vụ thông báo/chia sẻ, yêu cầu của hợp đồng và đánh giá tác động khi áp dụng. Security đánh giá quyền, điểm phơi lộ, khả năng tái nhận dạng, rủi ro từ bên nhận và kiểm soát tương xứng với nhãn. Nếu thiếu một điều kiện bắt buộc, không thể dùng chữ ký của owner để bỏ qua.

### Bước 5 – Data owner ra quyết định có ranh giới

Data owner có thể **phê duyệt**, **phê duyệt có điều kiện**, **yêu cầu sửa**, **từ chối** hoặc **chuyển cấp** nếu vượt thẩm quyền. Ghi rõ điều kiện bắt buộc phải đạt **trước khi kích hoạt**; điều kiện chưa hoàn tất không được xem là quyền truy cập đã có hiệu lực.

### Bước 6 – Technical owner triển khai và kiểm chứng

Phê duyệt chỉ chuyển sang trạng thái hoạt động khi IAM/API/data pipeline/log/retention đã đáp ứng các ranh giới đã duyệt, có kiểm thử và bằng chứng. Các tài khoản dịch vụ hoặc công cụ quản trị không được tự động cấp quyền rộng hơn vì “dễ vận hành”.

### Bước 7 – Tái chứng nhận và thu hồi

Đặt thời hạn hiệu lực hoặc sự kiện rà soát: hết dự án, đổi đối tác, thêm trường, đổi mục đích, có sự cố, thay vị trí lưu hoặc thay người phụ trách. Nếu hết hạn hoặc mục đích kết thúc, cần **thu hồi quyền, dừng luồng xử lý, xử lý bản sao và lưu bằng chứng** theo lịch/nghĩa vụ áp dụng.

## 7. Trạng thái phê duyệt và cách xử lý

| Trạng thái | Ý nghĩa | Hệ quả thực thi |
| --- | --- | --- |
| **DRAFT** | Đang chuẩn bị, chưa đủ hồ sơ | Không cấp quyền |
| **PENDING_REVIEW** | Đã nộp, đang rà soát | Không cấp quyền mới |
| **NEEDS_CHANGES** | Cần sửa phạm vi, bổ sung bằng chứng hoặc điều kiện | Không kích hoạt |
| **APPROVED_CONDITIONAL** | Owner đồng ý nếu thỏa điều kiện được ghi rõ | Chỉ kích hoạt sau khi xác nhận điều kiện và các phê duyệt khác |
| **APPROVED_ACTIVE** | Quyết định và mọi điều kiện triển khai được kiểm chứng | Chỉ cấp đúng phạm vi và thời hạn |
| **REJECTED** | Yêu cầu bị từ chối, có lý do | Không cấp quyền |
| **SUSPENDED** | Tạm dừng vì rủi ro hoặc điều kiện không còn đạt | Thu hồi/tạm chặn quyền tương ứng |
| **EXPIRED/REVOKED** | Hết hiệu lực hoặc đã thu hồi | Dừng xử lý theo phạm vi cũ; xử lý dữ liệu còn giữ |

Các trạng thái là **mẫu quản trị minh họa**, không phải chuẩn bắt buộc. Điều quan trọng là hệ thống **fail closed**: hồ sơ chờ duyệt, phê duyệt hết hạn hoặc thiếu điều kiện không nên tự được hiểu là quyền hợp lệ.

## 8. Phê duyệt gắn với data classification và data minimization

Nhãn dữ liệu thể hiện hậu quả nếu dữ liệu bị lộ, sửa, sử dụng sai hoặc mất khả dụng; phê duyệt trả lời **ai được sử dụng dữ liệu nào, cho mục đích gì và tới khi nào**.

| Loại dữ liệu/tình huống | Câu hỏi của owner | Ví dụ ranh giới phê duyệt |
| --- | --- | --- |
| **Thông tin liên hệ người nhận** | Ai thật sự cần số điện thoại và địa chỉ? | Chỉ người giao của đơn được phân công trong giai đoạn giao |
| **Dữ liệu khách hàng phục vụ BI** | Người xem cần từng khách hay chỉ số liệu? | Chỉ bảng tổng hợp có kiểm tra tái nhận dạng |
| **Mã xác thực, API key, token** | Có lý do gì cho việc chuyển secret sang hệ khác? | Bí mật ở hệ thống quản lý secret; không chấp nhận ghi vào log hoặc dataset test |
| **File export dữ liệu Mật** | Cần bao nhiêu dòng, ai nhận, link giữ bao lâu? | Export có kiểm soát, phạm vi cố định, hạn tải và lịch xóa |
| **Dữ liệu kiểm thử** | Test case nào không thể tái tạo bằng dữ liệu giả? | Synthetic data mặc định; ngoại lệ riêng nếu được duyệt |
| **Dữ liệu hợp nhất nhiều nguồn** | Ghép nguồn có tiết lộ hành vi hoặc nhận dạng mới không? | Đánh giá lại nhãn, purpose và quyền theo đầu ra dẫn xuất |
| **Backup và archive** | Cần mức độ phục hồi nào, giữ bao lâu? | Theo mục tiêu khôi phục và lịch đã duyệt; giới hạn quyền restore |

**Phê duyệt không làm giảm mức nhạy cảm của dữ liệu**. Một API key được owner phê duyệt sử dụng vẫn phải bảo vệ như secret. Tương tự, mã hóa hoặc masking hiển thị giúp giảm rủi ro nhưng không biến việc sao chép dư thừa thành cần thiết.

### 8.1. Chấp thuận cấp rộng khác với quyền truy cập cụ thể

Owner có thể duyệt cho **vai trò delivery-agent** truy cập trường **recipient_phone** để xử lý các đơn được phân công. Điều này **không có nghĩa** mọi người mang role đó được xem toàn bộ số điện thoại. Hệ thống phải áp dụng thêm **record scope** theo đơn, tenant, trạng thái và ngữ cảnh.

## 9. Đưa quyết định vào hệ thống: approval record và policy

Một bản ghi quyết định nên liên kết được với **policy**, **data catalog**, **hợp đồng API** và **bằng chứng kiểm thử**. Không lưu dữ liệu cá nhân thật hoặc secret trong hồ sơ phê duyệt.

### 9.1. Metadata YAML minh họa

~~~yaml
approval_id: appr-delivery-analytics-2026-01
request_id: req-delivery-analytics-2026-01
status: APPROVED_CONDITIONAL
purpose_id: operations.monthly_delivery_performance
purpose_description: "Báo cáo hiệu suất giao hàng theo tỉnh và tháng"
data_assets:
  - asset_id: order.shipment_events
    original_classification: CONFIDENTIAL
    output_kind: aggregated_statistics
    allowed_fields:
      - report_month
      - province
      - delivered_count
      - return_count
      - average_delivery_minutes
    prohibited_fields:
      - recipient_name
      - recipient_phone
      - full_delivery_address
      - customer_id
    record_scope: approved_reporting_period_only
recipients:
  - recipient_id: internal-operations-bi
    environment: approved-reporting-workspace
    onward_sharing: prohibited
controls:
  - aggregation_at_source
  - review_small_groups_and_inference
  - enforce_reader_roles
  - audit_exports_without_raw_customer_data
  - approved_retention_and_deletion
retention_rule_ref: approved-operations-report-retention
legal_and_privacy_review_ref: verified-review-record
decision:
  approved_by_role: order-data-owner
  approved_by_identity_ref: owner-identity-in-approval-system
  decided_at: "2026-11-30"
  scope_version: 1
  conditions_before_activation:
    - verify_aggregate_query_and_small_group_controls
    - verify_bi_access_and_retention
  activation_status: blocked_until_conditions_pass
  review_triggers:
    - new_purpose
    - new_recipient
    - added_sensitive_field
    - material_pipeline_change
evidence_refs:
  - reporting-query-contract-test
  - bi-role-and-export-review
~~~

**Đây là dữ liệu giả định phục vụ học tập.** Các giá trị `verified-review-record`, `owner-identity-in-approval-system` hay `approved-operations-report-retention` là chỗ dành cho tham chiếu thật. Không nên khẳng định một phê duyệt đã hoàn tất dựa chỉ vào việc mẫu YAML có trường `approved_by_role`.

### 9.2. Policy-as-code minh họa

Một bộ kiểm soát cấp dữ liệu có thể yêu cầu đồng thời **quyết định đang hiệu lực** và **quyền trên đúng bản ghi**:

~~~python
def can_read_delivery_contact(actor, shipment, request_context, approval):
    if approval.status != "APPROVED_ACTIVE":
        return False
    if approval.purpose_id != "delivery.fulfill_assigned_shipment":
        return False
    if not approval.is_within_validity_window():
        return False
    if request_context.purpose != approval.purpose_id:
        return False

    return (
        actor.is_authenticated
        and actor.has_role("delivery-agent")
        and actor.tenant_id == shipment.tenant_id
        and actor.is_assigned_to(shipment.id)
        and shipment.status in {"READY", "IN_TRANSIT"}
    )

def delivery_contact_view(actor, shipment, context, approval):
    if not can_read_delivery_contact(actor, shipment, context, approval):
        raise PermissionError("Access denied")
    return {
        "order_id": shipment.order_id,
        "recipient_name": shipment.recipient_name,
        "recipient_phone": shipment.recipient_phone,
        "delivery_address": shipment.delivery_address,
    }
~~~

Đây là **pseudocode**, chưa phải triển khai production. Trên hệ thống thật, `request_context.purpose` không được là giá trị client tự khai báo rồi tự đủ điều kiện; server phải ràng buộc purpose với **danh tính, chính sách và quy trình đã duyệt**. Quyền truy cập phải được kiểm tra phía server trên mọi đường đọc, batch, export, công cụ quản trị và job nền.

**Một lỗi triển khai thường gặp:** API kiểm tra role nhưng không kiểm tra đúng tenant và bản ghi được phân công. Người dùng có thể đọc dữ liệu ngoài phạm vi dù owner chỉ duyệt truy cập theo đơn. Approval record phải đủ cụ thể để sinh ra các bài kiểm tra phủ định như vậy.

## 10. Điều kiện phê duyệt trong toàn bộ vòng đời dữ liệu

Data owner approval phải bao quát các điểm mà dữ liệu **tồn tại hoặc được chuyển tiếp**, không chỉ màn hình yêu cầu truy cập ban đầu.

| Giai đoạn/điểm | Điều owner cần thấy | Kiểm soát và bằng chứng tương ứng |
| --- | --- | --- |
| **Thu thập** | Mục đích và trường cần thiết | Schema/biểu mẫu không thu trường dư; kiểm thử validation |
| **Database nguồn** | Owner, mức nhãn, phạm vi nhóm được đọc | Chính sách IAM, quyền DB, audit theo mức rủi ro |
| **API/chia sẻ nội bộ** | Consumer, field scope, record scope, thao tác | Contract và kiểm thử quyền/DTO phía server |
| **Đối tác bên ngoài** | Định danh bên nhận, mục đích, nơi xử lý, chia sẻ tiếp | Quy trình phê duyệt, thỏa thuận, kiểm thử payload |
| **BI/analytics** | Có cần dữ liệu thô hay chỉ báo cáo tổng hợp? | Query tối thiểu, giới hạn tải, kiểm tra suy luận nhóm nhỏ |
| **Log/tracing** | Những trường thật sự cần để điều tra lỗi | Không ghi mật khẩu/token/payload thô, kiểm thử log |
| **Cache/queue/file tạm** | Lý do có bản sao, thời hạn và người đọc | Payload giảm trường, TTL/lifecycle và bằng chứng dọn |
| **Backup/snapshot** | Mục tiêu phục hồi, số bản, quyền restore | Backup policy, thời hạn hết, kiểm tra restore và xóa |
| **Staging/test** | Có nhu cầu dùng dữ liệu thật không? | Synthetic data; ngoại lệ riêng có giới hạn và thời hạn |
| **Xóa/khử nhận dạng** | Hết mục đích hay có nghĩa vụ giữ nào? | Lịch xóa, hệ thống downstream, bằng chứng và ngoại lệ |

Một bản phê duyệt “được dùng dữ liệu gốc để giao hàng” **không tự động cho phép** sao chép toàn bộ database sang staging hoặc ghi payload giao hàng vào log tập trung. Các bản sao và mục đích phụ phải được xem xét độc lập hoặc nằm trong phạm vi đã được đánh giá rõ ràng.

### 10.1. Quyền và retention của bản sao

Cùng một trường địa chỉ giao hàng có thể cần lưu tại database đơn hàng để giải quyết đơn, nhưng **cache chỉ cần vài phút/giờ phù hợp với chức năng**, trong khi backup có thời hạn theo chính sách phục hồi. Data owner cần phê duyệt mục tiêu và các giới hạn; technical owner thực thi TTL, quyền, log và lịch hết hạn.

Đối với **backup bất biến**, xóa từng bản ghi ngay lập tức có thể không khả thi. Quyết định phải ghi rõ lịch hết hạn, hạn chế truy cập, cách tránh phục hồi làm dữ liệu đã xóa ở nguồn sống lại và cách chứng minh việc tuân thủ nghĩa vụ áp dụng.

## 11. Ngoại lệ và xung đột giữa các quyết định

Các trường hợp dưới đây cần luồng riêng thay vì tự động ép qua một nút “Approve”:

### 11.1. Không rõ hoặc thiếu data owner

Nếu inventory không có owner hợp lệ, steward phải yêu cầu đơn vị có thẩm quyền phân công. Không sử dụng sự im lặng của owner hoặc việc request đã lâu để suy ra **ngầm phê duyệt**.

### 11.2. Nhiều owner hoặc dữ liệu ghép nguồn

Một bảng kết hợp dữ liệu khách hàng, thanh toán và hành vi có thể chịu nhiều chính sách. Cần xác định owner của **dữ liệu dẫn xuất** và quyền của các owner nguồn. Nếu chưa có cơ chế ủy quyền hợp lệ, phải chuyển hội đồng hoặc bên có thẩm quyền theo chính sách thay vì chọn một người duyệt thay mọi bên.

### 11.3. Yêu cầu “cấp quyền gấp”

Thủ tục khẩn cấp có thể tồn tại, nhưng nên giới hạn mục đích, thời hạn, người được cấp, phạm vi và audit, kèm phê duyệt theo quy định và rà soát sau sự kiện. Không cấp quyền vượt mức phân loại hoặc bỏ điều kiện pháp lý chỉ vì nhãn “urgent”.

### 11.4. Ngoại lệ không đáp ứng đầy đủ kiểm soát

Nếu môi trường chưa có tính năng lọc trường, chọn phương án giảm rủi ro khác hoặc **hoãn xử lý**. Khi có ngoại lệ được phép, hồ sơ phải ghi người có thẩm quyền chấp nhận, biện pháp bù trừ, thời hạn và kế hoạch khắc phục. Data owner không mặc nhiên có quyền chấp nhận mọi rủi ro bảo mật hoặc vi phạm nghĩa vụ xử lý.

### 11.5. Phê duyệt cũ và mục đích mới

Nhóm marketing muốn dùng số điện thoại thu để giao hàng cho chiến dịch quảng cáo. Đây là **mục đích khác**; phê duyệt giao hàng không bao trùm chiến dịch. Cần xem tính phù hợp của mục đích mới, các điều kiện/căn cứ xử lý, thông báo và quyền liên quan, đồng thời ra quyết định nội bộ trong phạm vi thẩm quyền.

### 11.6. Thu hồi và sự cố

Khi phát hiện dữ liệu đang bị sử dụng sai phạm vi, có thể cần tạm dừng quyền và xử lý sự cố ngay. Chờ data owner họp kỳ tới không phải cách phù hợp để xử lý token lộ hoặc export nhạy cảm công khai. Sau đó phải cập nhật trạng thái phê duyệt, điều tra phạm vi, xử lý bản sao và điều chỉnh kiểm soát.

## 12. Tạo bằng chứng và kiểm tra sau phê duyệt

**Approval record không đồng nghĩa việc kiểm soát đã hoạt động.** Để đóng vòng trách nhiệm, cần ghép hồ sơ phê duyệt với dấu vết thực thi:

| Câu hỏi cần chứng minh | Bằng chứng phù hợp |
| --- | --- |
| Ai đã ra quyết định và đúng thẩm quyền chưa? | Danh sách owner/ủy quyền tại thời điểm duyệt, audit log ký số hoặc quy trình phê duyệt |
| Đề xuất đã được thu hẹp đến mức nào? | So sánh field scope, record scope, consumer, retention trước/sau review |
| API chỉ trả những trường được duyệt? | Contract test, kiểm thử quyền phủ định và kiểm tra response |
| Quyền export/nhà cung cấp có bị giới hạn? | IAM, role BI, quyền object storage, chính sách DLP, truy vết luồng |
| Có dữ liệu nhạy cảm thừa trong log? | Kiểm thử tình huống lỗi và kiểm tra cấu hình lọc |
| Test có bản production ngoài phạm vi? | Danh mục dataset staging, bằng chứng dữ liệu giả và kiểm thử secret |
| TTL và xóa có chạy thực tế? | Cấu hình lifecycle, kết quả job, kiểm tra cache/index/downstream |
| Đã dừng xử lý khi hết hạn hoặc bị thu hồi? | Log thu hồi quyền, dừng job, dọn bản sao, thông báo bên nhận nếu áp dụng |

Không cần in nội dung nhạy cảm vào ticket để làm bằng chứng. Có thể lưu ID của test, đường dẫn log đã phân quyền, chữ ký/quyết định và kết quả kiểm tra không lộ dữ liệu gốc.

### 12.1. Chỉ số vận hành

| Chỉ số | Cách theo dõi | Giới hạn |
| --- | --- | --- |
| **Tỷ lệ luồng nhạy cảm có owner phê duyệt** | Luồng có approval đang hiệu lực / luồng nhạy cảm phát hiện | Mẫu số phải bao gồm luồng ngoài catalog |
| **Tỷ lệ approval đủ scope** | Hồ sơ có purpose, field/record/recipient/retention / tổng hồ sơ cần kiểm | Phải kiểm tra nội dung thực sự có đủ cụ thể |
| **Số approval hết hạn vẫn còn quyền** | Quyền thực tế còn hoạt động sau thời điểm hết hiệu lực | Ưu tiên sửa vì có sai lệch giữa chính sách và triển khai |
| **Thời gian từ duyệt đến xác minh kiểm soát** | Khoảng thời gian quyết định tới khi test/IAM/retention đạt | Chậm trễ có thể gây triển khai không nhất quán |
| **Số yêu cầu được giảm dữ liệu** | Trường, bản ghi, bản sao hoặc người nhận bị loại sau review | Đo thêm chức năng nghiệp vụ vẫn đạt |
| **Số ngoại lệ chưa hết hạn hoặc chưa xử lý** | Theo owner, mức nhạy cảm, thời hạn, người chấp nhận | Không dùng số lượng đơn thuần để đánh giá rủi ro |

Đánh giá **chất lượng quyết định và độ khớp của quyền thực tế** quan trọng hơn đếm số nút “Approve” đã được bấm.

## 13. Bài tập tình huống: đề nghị dùng dữ liệu giao hàng cho BI

**Bối cảnh:** Công ty thương mại điện tử có bảng đơn hàng production chứa mã đơn, họ tên, số điện thoại, email, địa chỉ giao, tỉnh, giá trị đơn, trạng thái và ngày giao. Một nhóm phân tích muốn đồng bộ **toàn bộ bảng** sang SaaS BI bên ngoài để lập báo cáo **tỷ lệ giao thành công theo tỉnh và tháng**. Nhóm xin quyền export cho cả phòng ban, dự kiến giữ dữ liệu BI vô thời hạn. Để “an toàn”, họ đề xuất mã hóa đường truyền và che số điện thoại trên dashboard. Data owner nhận ticket với nút **Approve/Reject** nhưng thiếu danh sách trường, retention, bên nhận và đánh giá điều kiện xử lý.

**Yêu cầu thực hành:**

1. Nêu ít nhất **sáu điểm thiếu** khiến data owner chưa đủ căn cứ để ra quyết định.
2. Đề xuất **mục đích cụ thể**, những trường thật sự cần cho dashboard và cách giảm dữ liệu trước khi chia sẻ.
3. Nêu ai cần được tham vấn và điều kiện nào phải hoàn tất trước khi kích hoạt.
4. Soạn một quyết định **phê duyệt có điều kiện** với phạm vi, hạn hiệu lực, trách nhiệm và trigger rà soát.
5. Xác định các kiểm thử chứng minh quyết định đã được thực thi tại pipeline, BI, log, backup và dữ liệu test.

### 13.1. Đáp án định hướng

**Thiếu căn cứ:** chưa định danh đầy đủ SaaS/bên nhận, chưa mô tả mục đích ở mức thao tác, chưa nêu tính cần thiết của từng trường, chưa giới hạn người được export, chưa xác định retention/xóa, chưa đánh giá bản sao/cache/log tại BI, chưa có rà soát điều kiện xử lý, chưa phân loại dữ liệu dẫn xuất và đánh giá khả năng suy luận. Mã hóa đường truyền và masking dashboard **không giải quyết** việc SaaS vẫn có thể lưu dữ liệu gốc không cần thiết.

**Phương án giảm dữ liệu:** tính tại nguồn số đơn hoàn tất, số đơn không hoàn tất và tổng số đơn theo tỉnh/tháng; BI chỉ nhận các số liệu tổng hợp cần thiết. Kiểm tra nhóm nhỏ và khả năng ghép nối trước khi coi dữ liệu giảm nhạy cảm. Nếu kết quả chỉ phục vụ báo cáo, **không chuyển họ tên, số điện thoại, email, địa chỉ đầy đủ hay mã khách hàng**.

**Tham vấn và điều kiện:** data steward kiểm tra inventory/lineage; security đánh giá IAM, export, kho BI; privacy/legal kiểm tra điều kiện xử lý và thỏa thuận bên nhận theo bối cảnh; technical owner chứng minh pipeline lọc trường, log không chứa dữ liệu gốc, lịch xóa và môi trường test sử dụng dữ liệu giả.

**Quyết định mẫu:** “Chấp thuận có điều kiện việc gửi các chỉ số tổng hợp theo tỉnh và tháng đến workspace BI đã được định danh, chỉ nhóm vận hành được xem, không có quyền truy cập dữ liệu khách hàng chi tiết và không chia sẻ tiếp. Trước khi kích hoạt phải hoàn tất kiểm tra điều kiện xử lý, hợp đồng và quyền với bên nhận, kiểm thử truy vấn tổng hợp/nhóm nhỏ, xác minh log, retention và cơ chế xóa. Hết dự án hoặc khi đổi mục đích, bên nhận, trường dữ liệu hay quy mô lớn phải rà soát lại. Chưa hoàn tất điều kiện thì trạng thái chưa có hiệu lực.”

**Kiểm chứng:** test schema dataset BI chỉ có cột được duyệt; kiểm tra phân quyền và export thực tế; test không có dữ liệu nhận dạng cá nhân trong log/payload lỗi; đối chiếu cấu hình retention và backup tại điểm nhận; rà soát dữ liệu test, file tạm, snapshot và thông báo dọn bản sao khi kết thúc.

## 14. Checklist ra quyết định cho data owner

- [ ] Chủ sở hữu được ghi nhận trong inventory và có **thẩm quyền duyệt đúng loại xử lý**.
- [ ] Mục đích **cụ thể, có đầu ra đo được** và phù hợp phạm vi đã được xem xét.
- [ ] Trường, bản ghi, thao tác và người nhận được mô tả đủ để kiểm thử.
- [ ] Đã xem phương án **không thu, không chuyển, tổng hợp, pseudonymization hoặc masking phù hợp**.
- [ ] Đã đánh giá nhãn nhạy cảm, nguy cơ tái nhận dạng và ảnh hưởng của dữ liệu kết hợp.
- [ ] Điều kiện/căn cứ xử lý, nghĩa vụ chia sẻ và hợp đồng áp dụng được bộ phận có thẩm quyền xác minh.
- [ ] Đã xét cả log, analytics, cache, queue, file export, backup, test và bản sao của đối tác.
- [ ] Quyền và kiểm soát kỹ thuật có người thực thi, phương án xác minh và điều kiện trước kích hoạt.
- [ ] Retention, trigger ngừng xử lý và xóa/khử nhận dạng có tham chiếu đến chính sách được duyệt.
- [ ] Trạng thái, người duyệt, thời điểm, phạm vi, điều kiện, thời hạn và nguồn bằng chứng được lưu.
- [ ] Có sự kiện rà soát lại khi thêm trường, đổi mục đích, bên nhận, kiến trúc, vùng lưu hoặc rủi ro.
- [ ] Đã kiểm tra việc thu hồi quyền và xử lý bản sao khi quyết định hết hiệu lực.

**Ghi nhớ:** data owner approval là **quyết định chịu trách nhiệm trong một phạm vi xác định**, không phải giấy phép sử dụng dữ liệu vô thời hạn và không thay thế căn cứ xử lý hợp lệ. Quy trình có giá trị khi buộc người đề xuất chứng minh sự cần thiết, giới hạn trường/bản ghi/người nhận/thời gian, ghi rõ người quyết định và chuyển những điều kiện ấy thành quyền, kiểm thử, retention và xóa dữ liệu trên toàn bộ vòng đời.
