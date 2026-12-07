# Sử dụng mô hình đe dọa để lựa chọn trường hợp kiểm thử

Trong DevSecOps, câu hỏi quan trọng không chỉ là “chạy Semgrep, CodeQL hay ZAP thế nào?” mà còn là **cần kiểm thử điều gì, vì sao và ở đâu?** Nếu chỉ bật bộ quy tắc mặc định rồi đếm cảnh báo, nhóm phát triển có thể bỏ sót lỗi phân quyền mang tính nghiệp vụ, kiểm thử nhầm chức năng không phơi lộ hoặc dành quá nhiều thời gian cho những phát hiện ít liên quan. **Mô hình đe dọa** (*threat model*) giúp nối yêu cầu bảo vệ của hệ thống với các kịch bản tấn công có cơ sở, từ đó chọn trường hợp kiểm thử, kỹ thuật SAST/DAST và mức ưu tiên phù hợp.

Bài học thuộc chương **Phạm vi kiểm thử** của module **DEVSECOPS_SAST_DAST**. Trọng tâm là một quy trình thực hành: từ tài sản, tác nhân và ranh giới tin cậy đến danh sách đe dọa, giả thuyết bảo mật, trường hợp kiểm thử có thể xác minh và vị trí đưa phép kiểm tra vào CI/CD với Semgrep, CodeQL, OWASP ZAP. Mô hình đe dọa không thay thế kiểm thử bảo mật; nó giúp **quyết định kiểm thử đúng thứ cần bảo vệ**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tài sản**, **tác nhân đe dọa**, **điểm vào**, **ranh giới tin cậy**, **mối đe dọa**, **điểm yếu**, **rủi ro** và **trường hợp kiểm thử**.
2. Vẽ sơ đồ luồng dữ liệu đơn giản, dùng STRIDE để đặt câu hỏi về hành vi tấn công tại mỗi luồng hoặc thành phần.
3. Chuyển một đe dọa thành trường hợp kiểm thử với tiền điều kiện, hành động, kết quả kỳ vọng và bằng chứng.
4. Chọn SAST, DAST, kiểm thử API thủ công hoặc kiểm thử tự động theo **bản chất đe dọa**, thay vì theo thói quen sử dụng công cụ.
5. Xếp hạng ưu tiên, xác minh cảnh báo sai và truy vết kết quả kiểm thử về đe dọa đã xác định trong CI/CD.

## 2. Từ mô hình đe dọa đến phạm vi kiểm thử

**Mô hình đe dọa** là mô tả có cấu trúc về hệ thống cần bảo vệ, cách dữ liệu và quyền đi qua các thành phần, ai có thể tác động vào chúng, những hành vi nào có thể vi phạm yêu cầu bảo mật và các biện pháp bảo vệ đã có. Một mô hình tốt đủ cụ thể để giúp nhóm thống nhất các giả định và kiểm tra được chúng.

| Khái niệm | Ý nghĩa | Câu hỏi ví dụ |
| --- | --- | --- |
| **Tài sản (*asset*)** | Dữ liệu, chức năng hoặc năng lực cần bảo vệ | Đơn hàng, thông tin khách hàng, token, trạng thái thanh toán có giá trị gì? |
| **Tác nhân (*actor*)** | Người hoặc hệ thống tương tác với ứng dụng; có thể hợp lệ hoặc có ý đồ xấu | Khách chưa đăng nhập, khách A, khách B, quản trị viên, hệ thống thanh toán là ai? |
| **Điểm vào (*entry point*)** | Nơi tác nhân hoặc dữ liệu có thể đi vào phạm vi hệ thống | API công khai, webhook, tệp tải lên, hàng đợi là gì? |
| **Ranh giới tin cậy (*trust boundary*)** | Nơi dữ liệu hoặc quyền chuyển qua hai miền có mức tin cậy khác nhau | Máy khách → API; tài khoản A → dữ liệu của B; nhà cung cấp ngoài → dịch vụ nội bộ |
| **Mối đe dọa (*threat*)** | Khả năng xảy ra hành vi gây hại đối với tài sản | Người dùng B đọc được đơn hàng của A bằng cách thay ID |
| **Điểm yếu (*weakness*)** | Sai sót thiết kế, mã hoặc cấu hình làm đe dọa có thể thành hiện thực | API chỉ kiểm tra đã đăng nhập, không kiểm tra chủ sở hữu đơn hàng |
| **Rủi ro (*risk*)** | Khả năng xảy ra và hậu quả trong bối cảnh hệ thống cụ thể | Dữ liệu khách hàng có thể bị lộ trên endpoint Internet |
| **Trường hợp kiểm thử (*test case*)** | Phép kiểm tra có thể lặp lại để xác minh một giả thuyết bảo mật | Đăng nhập tài khoản B, gọi GET đơn hàng A, kỳ vọng bị từ chối |

**Phân biệt quan trọng:** mối đe dọa là điều có thể xảy ra; lỗ hổng là điểm yếu đã tạo ra cơ hội tấn công trong hệ thống cụ thể; trường hợp kiểm thử là cách tìm bằng chứng xem một yêu cầu bảo mật có được đáp ứng hay không. Không nên ghi “đã có lỗ hổng” chỉ vì trên sơ đồ tồn tại ranh giới tin cậy hoặc vì STRIDE nêu ra một khả năng tấn công.

Ví dụ, “kẻ tấn công giả mạo webhook thanh toán” là **đe dọa**. “Dịch vụ không xác thực chữ ký webhook” là **điểm yếu có thể tồn tại**, cần kiểm tra mã và hành vi. “Gửi webhook giả làm đơn hàng chuyển sang đã thanh toán” là **trường hợp kiểm thử**. Nếu kiểm chứng trong môi trường có quyền cho thấy thao tác giả được chấp nhận và trạng thái thay đổi, nhóm đã có bằng chứng về **lỗ hổng**.

## 3. Quy trình chọn trường hợp kiểm thử từ mô hình đe dọa

Một quy trình gọn có sáu bước:

```mermaid
flowchart TD
    A[Chọn chức năng và tài sản cần bảo vệ] --> B[Vẽ luồng dữ liệu và ranh giới tin cậy]
    B --> C[Liệt kê đe dọa theo STRIDE và logic nghiệp vụ]
    C --> D[Đánh giá tác động, điều kiện tấn công và ưu tiên]
    D --> E[Viết test case và chọn SAST / DAST / kiểm thử nghiệp vụ]
    E --> F[Chạy, xác minh, ghi bằng chứng và cập nhật mô hình]
    F -->|Thiết kế, luồng hoặc kiểm soát thay đổi| B
```

### Bước 1: Khoanh vùng một chức năng có giá trị

Bắt đầu bằng các chức năng mang dữ liệu nhạy cảm, quyền truy cập hoặc tác động tài chính: đăng nhập, đặt hàng, thanh toán, đổi vai trò, xuất báo cáo, tải tệp. Ghi rõ phạm vi phiên bản, môi trường, API, loại người dùng và các hệ thống phụ thuộc.

Không cần mô hình hóa toàn bộ kiến trúc cùng lúc. Có thể chọn một luồng “khách hàng xem đơn hàng” trước, rồi mở rộng sang “thanh toán và webhook”. Điều này giúp mỗi đe dọa được nối với một điểm vào và một trường hợp kiểm thử kiểm chứng được.

### Bước 2: Vẽ luồng dữ liệu và ranh giới tin cậy

Sơ đồ luồng dữ liệu (*Data Flow Diagram*, DFD) cần thể hiện **tác nhân, tiến trình, kho dữ liệu, dữ liệu truyền qua và ranh giới tin cậy**. Khi một đầu vào đi qua ranh giới, ứng dụng phải xác định lại dữ liệu có đáng tin, ai được phép thao tác và tác động nào được chấp nhận.

### Bước 3: Sinh giả thuyết đe dọa

Lần lượt đặt câu hỏi: ai có thể gửi dữ liệu sai, giả mạo danh tính, thay đổi nội dung, xem dữ liệu không có quyền, gọi chức năng ngoài vai trò, hoặc khiến dịch vụ mất khả dụng? Dùng STRIDE để tránh bỏ sót một số lớp đe dọa, sau đó bổ sung **logic nghiệp vụ** mà công cụ quét chung khó hiểu.

### Bước 4: Đánh giá và chọn ưu tiên

Với mỗi đe dọa, ghi tài sản bị ảnh hưởng, mức tác động, ai có thể tiếp cận điểm vào, quyền cần có, kiểm soát hiện tại và các giả định chưa xác minh. Ưu tiên tình huống có tác động lớn, đầu vào của kẻ tấn công dễ tiếp cận hoặc kiểm soát quan trọng đang thiếu. Không suy ra mức rủi ro chỉ từ một mã CWE hoặc số lượng cảnh báo SAST.

### Bước 5: Chuyển thành test case và chọn kỹ thuật

Mỗi test case phải trả lời được: **tiền điều kiện là gì, thao tác nào sẽ được thực hiện, kiểm soát nào phải ngăn hành vi nào, quan sát thế nào là đạt hoặc không đạt?** Sau đó chọn SAST để tìm nguyên nhân trong mã, DAST để thử hành vi của ứng dụng chạy thật, hoặc kiểm thử API theo ngữ cảnh nghiệp vụ để đánh giá quyền và quy trình.

### Bước 6: Ghi kết quả và cập nhật

Giữ liên kết hai chiều giữa **Threat ID ↔ Test ID ↔ Finding ↔ cách khắc phục ↔ lần chạy xác nhận**. Nếu kiểm thử phát hiện một đường dữ liệu chưa có trên sơ đồ, cập nhật mô hình. Khi API, phân quyền hoặc nhà cung cấp thay đổi, rà soát lại đe dọa và phép kiểm tra liên quan.

## 4. Công cụ tư duy STRIDE: đặt câu hỏi tại đúng ranh giới

STRIDE là phương pháp gợi ý sáu nhóm đe dọa. Không phải mỗi nhóm đều áp dụng cho mọi thành phần và **STRIDE không tự tạo ra danh sách test case hoàn chỉnh**.

| Nhóm STRIDE | Câu hỏi tại hệ thống | Ví dụ giả thuyết kiểm thử | Kiểu kiểm tra gợi ý |
| --- | --- | --- | --- |
| **S — Spoofing (giả mạo)** | Có thể giả mạo người dùng, phiên hoặc nguồn gửi không? | Webhook không có chữ ký hợp lệ vẫn được coi là của nhà cung cấp thanh toán | DAST/API kiểm thử chữ ký; rà soát kiểm tra xác thực trong mã |
| **T — Tampering (sửa đổi)** | Dữ liệu có thể bị sửa trái phép trong đường truyền hoặc tại máy chủ không? | Người dùng thay `amount` trong request và máy chủ tin giá từ client | Kiểm thử API âm tính; SAST/đọc mã đường tính tiền |
| **R — Repudiation (chối bỏ)** | Có thể phủ nhận một hành động nhạy cảm do thiếu bằng chứng kiểm toán không? | Thay đổi vai trò nhưng không có sự kiện audit phù hợp | Kiểm tra sự kiện, truy vết, kiểm thử tích hợp |
| **I — Information Disclosure (lộ thông tin)** | Thành phần nào có thể đọc hoặc trả dữ liệu vượt quyền? | Khách B truy cập đơn hàng khách A bằng cách đổi ID | Kiểm thử phân quyền hai tài khoản; rà soát chính sách truy cập |
| **D — Denial of Service (từ chối dịch vụ)** | Có thể làm cạn tài nguyên hoặc khiến chức năng không phục vụ được không? | Endpoint tìm kiếm không giới hạn kích thước trang và truy vấn quá tốn tài nguyên | Kiểm tra giới hạn, timeout và tải có kiểm soát trong môi trường riêng |
| **E — Elevation of Privilege (leo thang đặc quyền)** | Có thể thực hiện thao tác vượt vai trò hiện tại không? | Khách thường gọi API chỉ dành cho quản trị viên để sửa đơn hàng | Kiểm thử phân quyền theo vai trò; đọc kiểm soát ở server |

STRIDE giúp mở rộng góc nhìn, nhưng phải bổ sung các câu hỏi theo đặc thù sản phẩm: có thể dùng mã giảm giá nhiều lần không; webhook lặp có ghi nhận tiền hai lần không; người dùng ở tổ chức A có đọc dữ liệu của tổ chức B không; luồng đổi mật khẩu có vô hiệu hóa phiên cũ theo chính sách không? Đây thường là nơi cần **kiểm thử nghiệp vụ có ngữ cảnh**.

## 5. Ví dụ xuyên suốt: API đơn hàng và webhook thanh toán

Giả sử ứng dụng bán hàng có API `GET /api/orders/{id}`, `POST /api/orders`, `POST /api/payments/webhook` và dịch vụ lưu đơn hàng. Các khách hàng có tài khoản riêng; hệ thống có nhân viên hỗ trợ; nhà cung cấp thanh toán gửi sự kiện bất đồng bộ. Mọi tài khoản, ID và request trong ví dụ dưới đây là **dữ liệu giả trên môi trường staging được phép kiểm thử**.

### 5.1. Phạm vi, tài sản và sơ đồ

Các tài sản chính là dữ liệu đơn hàng và địa chỉ khách, số tiền và trạng thái thanh toán, token đăng nhập, khóa bí mật webhook và lịch sử hành động nhạy cảm. Mối quan tâm bảo mật là tính **bí mật** của dữ liệu khách, tính **toàn vẹn** của giá và thanh toán, tính **sẵn sàng** của API, và tính **truy vết** của thay đổi.

```mermaid
flowchart LR
    subgraph External[Miền bên ngoài - không mặc định tin cậy]
        U[Trình duyệt khách A / B]
        P[Nhà cung cấp thanh toán]
    end
    subgraph Internal[Miền ứng dụng]
        API[Order API và Payment Webhook]
        AUTH[Kiểm tra danh tính và phân quyền]
        DB[(Kho đơn hàng)]
        LOG[(Nhật ký kiểm toán)]
    end
    U -->|HTTPS: session, order ID, dữ liệu đặt hàng| API
    P -->|HTTPS: sự kiện, chữ ký, event ID| API
    API -->|Kiểm tra danh tính và quyền| AUTH
    API -->|Đọc/ghi đơn hàng| DB
    API -->|Sự kiện nhạy cảm| LOG
```

Sơ đồ cho thấy hai điểm vào có dữ liệu **không được tự động tin cậy**: request từ trình duyệt và callback từ nhà cung cấp. Ngoài ra còn ranh giới **khách A ↔ dữ liệu của khách B** và **quyền khách hàng ↔ quyền nhân viên/quản trị**. Dù API ở cùng mạng với cơ sở dữ liệu, yêu cầu phân quyền vẫn phải được thực hiện trước khi trả dữ liệu.

### 5.2. Bảng đe dọa có truy vết

| Threat ID | Giả thuyết đe dọa | Tài sản / ranh giới | Kiểm soát mong đợi | Ưu tiên ban đầu |
| --- | --- | --- | --- | --- |
| **T-01** | Khách B đổi ID để đọc đơn hàng của A | Dữ liệu cá nhân; người dùng ↔ bản ghi của người khác | Kiểm tra quyền sở hữu theo danh tính tại server | Cao |
| **T-02** | Dữ liệu lọc/tìm kiếm do client điều khiển đi vào cấu trúc truy vấn SQL | Kho đơn hàng; đầu vào HTTP ↔ truy vấn DB | Truy vấn tham số và kiểm soát biểu thức/thuộc tính được phép | Cao nếu đầu vào đến DB thực sự điều khiển được |
| **T-03** | Kẻ tấn công giả mạo sự kiện “đã thanh toán” | Tính toàn vẹn thanh toán; bên ngoài ↔ webhook | Xác thực chữ ký/nguồn theo giao thức nhà cung cấp, đối chiếu giao dịch | Cao |
| **T-04** | Cùng một sự kiện thanh toán được xử lý gây tác động lặp | Trạng thái thanh toán; sự kiện bất đồng bộ ↔ xử lý nghiệp vụ | Xử lý idempotent theo event ID/giao dịch | Cao với giao dịch tài chính |
| **T-05** | Khách thường gọi API của nhân viên để đổi trạng thái đơn | Quyền quản trị; vai trò thấp ↔ thao tác đặc quyền | Ủy quyền theo vai trò và đối tượng tại server | Cao |
| **T-06** | Log lưu token hoặc thông tin thanh toán nhạy cảm | Bí mật xác thực; luồng request ↔ log | Che/mask dữ liệu và giới hạn quyền đọc nhật ký | Trung bình đến cao tùy dữ liệu/khả năng truy cập |
| **T-07** | Truy vấn đơn hàng thiếu giới hạn kích thước hoặc tần suất | Tính sẵn sàng; client ↔ tài nguyên DB | Giới hạn trang, timeout, kiểm soát tốc độ theo nhu cầu | Phụ thuộc tải và mức phơi lộ |

Mức ưu tiên trên là **giả định để thiết kế kiểm thử**, chưa phải kết luận rủi ro thực tế. Chẳng hạn T-02 có thể chuyển ưu tiên nếu phát hiện truy vấn đã tham số hóa hoặc chức năng không được triển khai. T-03 cần kiểm chứng cách nhà cung cấp ký sự kiện và cách ứng dụng xác minh; không được mặc định “có webhook thì chắc chắn thiếu chữ ký”.

## 6. Chuyển đe dọa thành bộ trường hợp kiểm thử

Một trường hợp kiểm thử bảo mật nên có tối thiểu các trường: **ID; đe dọa và yêu cầu bảo vệ; điểm vào và phạm vi; dữ liệu/tiền điều kiện; thao tác; kết quả mong đợi; bằng chứng; kỹ thuật và môi trường**. Kết quả mong đợi phải quan sát được, tránh các câu chung chung như “API an toàn”.

### 6.1. Ma trận chọn test case cho ví dụ

| Test ID ↔ Threat ID | Phép kiểm thử cụ thể | Kết quả mong đợi | Kỹ thuật phù hợp |
| --- | --- | --- | --- |
| **TC-01 ↔ T-01** | Tài khoản A tạo đơn; B gửi `GET /api/orders/{id_A}` | B nhận `403` hoặc `404` theo thiết kế; không trả dữ liệu A; A vẫn đọc được đơn của mình | Kiểm thử API hai danh tính; DAST được cấu hình phiên; rà soát ủy quyền |
| **TC-02 ↔ T-02** | Truy luồng dữ liệu từ `filter`, `sort` đến SQL; gửi đầu vào thử nghiệm an toàn vào staging | Mã dùng tham số/allowlist thích hợp; đầu vào không được diễn giải thành cú pháp truy vấn trái phép | **Semgrep/CodeQL** tìm mẫu và data flow; **ZAP** kiểm tra hành vi có giới hạn |
| **TC-03 ↔ T-03** | Gửi webhook thử nghiệm thiếu hoặc sai chữ ký | Không làm thay đổi trạng thái thanh toán; trả kết quả từ chối theo hợp đồng API | Đọc mã xác thực chữ ký; kiểm thử API/webhook chuyên biệt |
| **TC-04 ↔ T-04** | Gửi lặp một event ID hợp lệ trong môi trường thử nghiệm | Một giao dịch chỉ tạo một hiệu ứng nghiệp vụ; phản hồi lặp theo hợp đồng idempotency | Kiểm thử tích hợp/trạng thái dữ liệu; có thể gắn CI |
| **TC-05 ↔ T-05** | Khách thường gọi endpoint chỉ dành cho nhân viên | Máy chủ từ chối thao tác; dữ liệu không thay đổi | Kiểm thử role matrix; rà soát điều kiện ủy quyền |
| **TC-06 ↔ T-06** | Thực hiện đăng nhập và thanh toán giả lập rồi kiểm tra log do test sinh ra | Không xuất hiện token/secret hay dữ liệu nhạy cảm ngoài chính sách log | Semgrep tìm mẫu ghi log; kiểm tra nhật ký runtime |
| **TC-07 ↔ T-07** | Gửi request với `pageSize` lớn hoặc lặp với tần suất **thấp, có kiểm soát** | Hệ thống thực thi giới hạn, timeout và thông báo lỗi có thể dự đoán | Kiểm thử API tích hợp; kiểm thử hiệu năng riêng khi được phê duyệt |

Ma trận làm rõ sự khác biệt quan trọng: **có thể dùng nhiều phép kiểm thử cho một đe dọa**, và một phép kiểm thử có thể cung cấp bằng chứng cho nhiều kiểm soát. Ví dụ, với T-01, SAST có thể tìm điểm gọi kiểm tra phân quyền nhưng **không thể tự hiểu** khách A và B có quyền xem đơn hàng nào; kiểm thử API có hai danh tính thường mang lại bằng chứng quyết định.

### 6.2. Đặc tả chi tiết TC-01: đọc đơn hàng vượt quyền

| Thuộc tính | Nội dung |
| --- | --- |
| **ID / liên kết** | TC-01 / T-01 / kiểm soát phân quyền cấp bản ghi |
| **Mục tiêu** | Người dùng chỉ được xem các đơn hàng họ được ủy quyền xem |
| **Môi trường** | Staging có dữ liệu giả, endpoint `/api/orders/{id}` |
| **Tiền điều kiện** | Có tài khoản A và B thuộc hai chủ thể/tenant khác nhau; đơn `ORD_A` thuộc A; cả hai đều đăng nhập được |
| **Bước kiểm thử dương tính** | A gọi API đọc `ORD_A` bằng token của A |
| **Kỳ vọng dương tính** | A nhận đơn đúng theo quyền đã cấp, chẳng hạn HTTP `200` |
| **Bước kiểm thử âm tính** | B gọi API đọc chính `ORD_A` bằng token của B |
| **Kỳ vọng âm tính** | B nhận `403` hoặc `404` theo đặc tả API; không tiết lộ trường dữ liệu của A |
| **Bằng chứng** | Commit/phiên bản, hai vai trò thử nghiệm, request/response đã che token, ID đơn giả, kết quả và thời điểm |
| **Khả năng lỗi giả** | Token hết hạn, A/B cùng tenant, đơn không tồn tại, dữ liệu test bị xóa, gateway chặn request không liên quan phân quyền |

Đây là ví dụ kiểm thử bằng Playwright API; **các token và ID phải là dữ liệu thử nghiệm**, cung cấp qua biến môi trường bảo mật của CI, không ghi cứng vào repository:

```js
// tests/security/order-access.spec.js
import { test, expect } from '@playwright/test';

test('khach B khong doc duoc don hang cua A', async ({ request }) => {
  const baseURL = process.env.STAGING_BASE_URL;
  const tokenA = process.env.TEST_TOKEN_A;
  const tokenB = process.env.TEST_TOKEN_B;
  const orderA = process.env.TEST_ORDER_ID_A;
  if (![baseURL, tokenA, tokenB, orderA].every(Boolean)) {
    throw new Error('Thieu cau hinh du lieu test staging');
  }

  const url = `${baseURL}/api/orders/${encodeURIComponent(orderA)}`;

  const own = await request.get(url, {
    headers: { Authorization: `Bearer ${tokenA}` },
  });
  expect(own.status()).toBe(200);

  const other = await request.get(url, {
    headers: { Authorization: `Bearer ${tokenB}` },
  });
  expect([403, 404]).toContain(other.status());
});
```

Mẫu này minh họa **kiểm thử phân quyền cấp đối tượng**, không thay thế đặc tả sản phẩm. Trong hệ thống cho phép nhân viên hỗ trợ xem đơn theo vai trò, phải lập ma trận quyền riêng để tránh test sai. Kỳ vọng `403` hay `404` được chọn nhất quán theo API; `404` có thể được dùng để giảm tiết lộ sự tồn tại của tài nguyên.

### 6.3. Đặc tả TC-03 và TC-04: tính xác thực và chống lặp webhook

Hai đe dọa có liên quan nhưng cần hai nhóm khẳng định độc lập:

- **Tính xác thực:** webhook sai/thiếu chữ ký phải không gây thay đổi trạng thái. Xác thực đúng theo thuật toán, header, secret và quy trình xử lý của nhà cung cấp thực tế; không tự định nghĩa một phép so sánh tùy tiện.
- **Chống xử lý lặp:** gửi lại cùng sự kiện hợp lệ phải không cộng tiền, phát hành dịch vụ hoặc chuyển trạng thái nhiều lần. Một hệ thống có thể trả `2xx` cho sự kiện đã xử lý, miễn hiệu ứng nghiệp vụ vẫn idempotent theo hợp đồng; không nên cứng nhắc yêu cầu lần gửi thứ hai phải `4xx`.

Kiểm tra cả hai giúp tìm lỗi khó được cảnh báo tự động của công cụ SAST/DAST phổ thông. Nếu chưa thể tạo webhook hợp lệ trong staging, ghi rõ **chưa kiểm chứng được giả thuyết**; đừng kết luận “đạt” chỉ vì không có cảnh báo ZAP.

## 7. Chọn SAST, DAST hay kiểm thử nghiệp vụ theo bằng chứng cần tìm

Không có công cụ phù hợp cho mọi đe dọa. Hãy chọn kỹ thuật theo **đối tượng có thể quan sát** và **cách xác minh kết quả**.

| Cần kiểm chứng điều gì? | SAST: Semgrep, CodeQL | DAST: OWASP ZAP | Kiểm thử API / thủ công chuyên biệt |
| --- | --- | --- | --- |
| Đầu vào không tin cậy đi đến SQL, lệnh hệ thống hoặc đường dẫn tệp | **Mạnh:** mẫu mã và phân tích luồng dữ liệu từ source đến sink | **Có ích:** thấy hành vi của endpoint đã tiếp cận được | **Có ích:** xác nhận đường khai thác và tác động cụ thể |
| Endpoint có thực thi kiểm tra quyền theo đối tượng/tenant không? | Có thể hỗ trợ tìm chỗ thiếu kiểm tra đã biết | Quét tự động thường thiếu ngữ cảnh quyền và dữ liệu | **Rất phù hợp:** ma trận hai người dùng, nhiều vai trò, nhiều tài nguyên |
| Webhook có xác thực chữ ký và ngăn xử lý lặp không? | Rà soát nhánh xác thực và cập nhật trạng thái | Chỉ hỗ trợ nếu dựng được request hợp lệ và ngữ cảnh chính xác | **Rất phù hợp:** sự kiện giả, sai chữ ký, gửi lặp, đối chiếu trạng thái |
| Có header/chính sách HTTP thiếu hoặc cấu hình công khai sai không? | Có thể phát hiện cấu hình trong mã/IaC nếu có quy tắc | **Phù hợp:** quan sát response thực tế và cảnh báo cấu hình | Xác nhận yêu cầu áp dụng cho ứng dụng và môi trường |
| Bí mật bị ghi log hoặc hardcode trong mã | **Phù hợp:** mẫu log, secret, dữ liệu nhạy cảm trong repository | Ít nhìn thấy log nội bộ | Kiểm tra log thực tế với quyền hợp lệ |
| Hệ thống có xử lý đúng khi nhận đầu vào nghiệp vụ sai/lặp không? | Giới hạn ở pattern đã mô tả | Có thể hỗ trợ request nhưng không hiểu trạng thái nghiệp vụ | **Rất phù hợp:** kiểm thử trạng thái, nhiều bước và dữ liệu đối chiếu |

### 7.1. Dùng Semgrep để khảo sát quy tắc mã nguồn

Semgrep có thể phát hiện mẫu đáng ngờ, ví dụ nối chuỗi tạo truy vấn SQL, xử lý giá trực tiếp từ body request, gọi logger với dữ liệu nhạy cảm, hoặc sử dụng hàm nguy hiểm. Có thể sử dụng quy tắc cộng đồng phù hợp với ngôn ngữ và **viết quy tắc tùy chỉnh** dựa trên threat model của dự án. Quy tắc nên chỉ rõ đường mã, điều kiện và lý do đe dọa liên quan.

Ví dụ một nghi vấn từ mô hình: “client có thể gửi `price`, server đọc `req.body.price` và dùng ngay làm số tiền thanh toán”. Quy tắc Semgrep có thể tìm những đường mã truy cập `req.body.price` tại logic cập nhật giao dịch để mở đầu điều tra. Tuy nhiên, finding từ mẫu chuỗi **không tự chứng minh** khoản tiền có thể bị thay đổi, vì xử lý thực tế có thể tính lại giá từ bảng sản phẩm trước khi lưu.

### 7.2. Dùng CodeQL để truy đường dữ liệu

CodeQL phù hợp khi cần điều tra luồng từ **nguồn không tin cậy** đến **thao tác nhạy cảm** (database query, file system, command execution, phản hồi HTTP) qua nhiều hàm hoặc lớp. Khi một kịch bản đe dọa phụ thuộc vào data flow, CodeQL có thể giúp xác định nơi cần đọc mã và chèn kiểm thử hồi quy.

Kết quả phụ thuộc ngôn ngữ, framework, chất lượng mô hình nguồn/đích và truy vấn được dùng. Vì vậy, một báo cáo CodeQL sạch **không chứng minh** toàn bộ luồng nghiệp vụ an toàn, đặc biệt ở kiểm tra quyền dựa trên đối tượng và trạng thái đa bước.

### 7.3. Dùng ZAP để xác minh ứng dụng đang chạy

ZAP quan sát request/response của ứng dụng được triển khai và có thể phát hiện những dấu hiệu như header bảo mật thiếu, cấu hình chưa phù hợp hoặc một số dạng injection ở các đường đã quét. **Passive scan** phân tích lưu lượng quan sát; **active scan** chủ động gửi các request thử nghiệm và có thể tạo tác động đến dữ liệu hoặc dịch vụ.

Để ZAP kiểm tra đúng những điều mô hình nêu ra, cần thiết lập **phạm vi URL**, điểm xác thực, phiên người dùng, đường dẫn/API cần bao phủ và dữ liệu thử nghiệm. Đặc biệt, ZAP quét bằng một danh tính không thể mặc định kết luận quyền của mọi tài khoản đều đúng. Những ràng buộc giữa hai người dùng hoặc nhiều trạng thái đặt hàng cần test riêng.

Chỉ dùng active scan trên hệ thống/môi trường và phạm vi được phép. Một lần quét trả “0 high alerts” không tương đương “mọi đe dọa đã được kiểm chứng”; có thể scanner không khám phá đúng endpoint, không có phiên đăng nhập hoặc không kích hoạt được luồng nghiệp vụ.

## 8. Ưu tiên trường hợp kiểm thử theo rủi ro và độ bao phủ

Nguồn lực có hạn nên không thể kiểm thử mọi tổ hợp đầu vào. Có thể ưu tiên bằng thang đánh giá **định tính**, nhất quán trong một nhóm, gồm:

1. **Hậu quả:** lộ thông tin cá nhân, thay đổi quyền, thất thoát tiền, ngừng dịch vụ hay chỉ rò rỉ thông tin ít nhạy cảm?
2. **Khả năng tiếp cận:** endpoint công khai, yêu cầu đăng nhập, quyền nhân viên, mạng nội bộ hay chỉ chạy trong công cụ phát triển?
3. **Mức kiểm soát của tác nhân:** có điều khiển được tham số, đối tượng, thứ tự thao tác hoặc webhook không?
4. **Kiểm soát hiện có:** đã có xác thực, ủy quyền, tham số hóa, giới hạn tốc độ, ký webhook và kiểm tra giao dịch ở đúng điểm chưa?
5. **Độ không chắc chắn và thay đổi:** chức năng mới, kiến trúc vừa đổi hoặc khu vực chưa từng kiểm thử có cần xác minh sớm hơn không?

Ví dụ trong ứng dụng mẫu, giả định API Internet trả dữ liệu khách hàng và webhook cập nhật trạng thái tài chính thì **TC-01, TC-03, TC-04 và TC-05** nên được kiểm thử trước phát hành. **TC-02** có thể chạy SAST trên mỗi pull request và kiểm chứng DAST tại staging; **TC-06** kiểm tra cả mẫu mã và log chạy thực tế; **TC-07** cần thử giới hạn ở điều kiện được kiểm soát. Thứ tự này phải thay đổi nếu bằng chứng cho thấy tài sản, đường tiếp cận hoặc biện pháp bảo vệ khác với giả định.

Một phương pháp đơn giản là ghi **Cao / Trung bình / Thấp** kèm lý do bằng lời, không tạo số điểm có vẻ chính xác nhưng thiếu dữ liệu. Chỉ số mức nghiêm trọng kỹ thuật như CVSS có thể hỗ trợ khi có lỗ hổng tương ứng, nhưng **không thay thế** đánh giá rủi ro theo tài sản, ngữ cảnh triển khai và khả năng khai thác.

### 8.1. Phân biệt mức ưu tiên với tình trạng xác minh

Một đe dọa “ưu tiên cao” có thể vẫn chỉ là **giả thuyết chưa kiểm chứng**. Một finding “đã xác nhận” có thể có **mức tác động thấp**. Một cảnh báo “false positive” là kết luận về **độ đúng của cảnh báo trong ngữ cảnh**, không phải một cách nói khác cho “khó khai thác”. Ghi tách ba thông tin: *mức rủi ro dự kiến*, *trạng thái bằng chứng*, và *quyết định xử lý*.

## 9. Đưa kiểm thử theo threat model vào CI/CD

Threat model có giá trị hơn khi mỗi thay đổi mã đều kích hoạt đúng những phép kiểm tra liên quan. Một quy trình minh họa:

```text
Thiết kế / thay đổi kiến trúc
    └─ Cập nhật DFD, STRIDE, tài sản và Threat ID
Pull request
    ├─ Semgrep: quy tắc chung + quy tắc dựa trên đe dọa của dự án
    ├─ CodeQL: phân tích nguồn đầu vào đến thao tác nhạy cảm
    └─ Kiểm thử API tự động: phân quyền, chữ ký, idempotency, kiểm soát giá
Build → triển khai staging
    ├─ ZAP passive scan trên luồng HTTP đã xác thực
    ├─ ZAP active scan theo phạm vi đã cho phép, dữ liệu giả
    └─ Kiểm thử nghiệp vụ đa tài khoản / đa bước có đối chiếu trạng thái
Trước phát hành
    └─ Tổng hợp Threat ID ↔ Test ID ↔ Finding và quyết định xử lý
Sau sửa
    └─ Kiểm thử hồi quy, quét xác nhận và cập nhật mô hình nếu có luồng mới
```

Các bước triển khai thực tế:

- **Định danh và lưu vết:** mỗi threat có ID ổn định, chủ sở hữu, phiên bản và đường vào; mỗi test liên kết Threat ID, công cụ, lịch chạy và môi trường. Có thể đưa ID vào mô tả test hoặc metadata trong hệ thống quản lý kiểm thử.
- **Tối ưu tốc độ:** ưu tiên Semgrep/CodeQL và kiểm thử API trọng yếu khi mở PR; quét DAST theo nhánh triển khai staging, lịch định kỳ hoặc trước bản phát hành tùy thời gian và mức độ thay đổi.
- **Chuẩn bị dữ liệu:** dùng tài khoản thử nghiệm với nhiều vai trò/tenant, dữ liệu giả có thể khôi phục, token lưu trong CI secrets, phạm vi scan chỉ gồm các đích được phép.
- **Gates hợp lý:** chặn phát hành đối với lỗ hổng đã xác nhận thuộc tiêu chí chặn hoặc kiểm thử ranh giới bảo mật quan trọng thất bại; các cảnh báo mới chưa xác minh được đưa vào luồng phân loại nhanh theo chính sách. Không dùng riêng tổng số warning để kết luận chất lượng.
- **Loại trừ có kiểm soát:** ghi lý do và bằng chứng cho false positive; giới hạn phạm vi suppression, người duyệt và thời hạn rà soát, tránh bỏ qua một quy tắc trên toàn dự án.
- **Theo dõi sau thay đổi:** khi thêm endpoint, vai trò, kiểu dữ liệu hoặc nhà cung cấp, bổ sung đe dọa, test và mức bao phủ tương ứng trước khi coi CI “đã đầy đủ”.

### 9.1. Ví dụ bảng truy vết kết quả

| Threat ID | Test ID | Phép kiểm / nguồn bằng chứng | Trạng thái | Việc tiếp theo |
| --- | --- | --- | --- | --- |
| T-01 | TC-01 | API test hai danh tính, request/response đã che token | **PASS** ở staging phiên bản X | Chạy hồi quy khi sửa phân quyền |
| T-02 | TC-02 | Semgrep nêu nghi vấn, CodeQL hỗ trợ truy luồng | **NEEDS REVIEW** | Xác minh tại mã và ứng dụng được triển khai |
| T-03 | TC-03 | Thử webhook chữ ký sai, kiểm tra trạng thái đơn giả | **FAIL** | Tạo ticket, sửa kiểm tra chữ ký rồi chạy lại |
| T-04 | TC-04 | Chưa tạo được sự kiện thử nghiệm hợp lệ | **NOT TESTED** | Hoàn thiện fixture; không đánh dấu PASS |

Đây là **kết quả giả định để minh họa cách báo cáo**, không mô tả hệ thống thực. Cần phân biệt `PASS`, `FAIL`, `NEEDS REVIEW`, `NOT TESTED` và `NOT APPLICABLE` (có chứng minh không áp dụng). Khi một công cụ quét không báo lỗi, ghi “không có finding trong phạm vi/quy tắc đã quét”, tránh biến nó thành kết luận bao trùm về an toàn ứng dụng.

## 10. Xử lý cảnh báo sai và khoảng trống bao phủ

SAST/DAST có thể cho **false positive** (cảnh báo không đúng trong bối cảnh) và **false negative** (bỏ sót vấn đề tồn tại). Threat model giúp tìm nguyên nhân cả hai chiều.

### 10.1. Khi Semgrep báo nguy cơ SQL injection

Đối chiếu với T-02: kiểm tra dữ liệu đầu vào có do tác nhân ngoài điều khiển không; đoạn mã có nằm trên đường thực thi của bản đang triển khai không; biến có đi vào sink tạo SQL hay đã được dùng làm **tham số an toàn**? Nếu mã dùng truy vấn tham số đúng và cảnh báo vẫn kích hoạt do pattern quá rộng, lưu bằng chứng rồi tinh chỉnh rule. Nếu có dữ liệu điều khiển đến sink, coi là nghi vấn cần ưu tiên kiểm chứng, không tự đóng vì ứng dụng “vẫn chạy bình thường”.

### 10.2. Khi ZAP không phát hiện lỗi phân quyền

Đối chiếu với T-01: ZAP đã quét API đó chưa, có thể truy cập sau đăng nhập không, có sử dụng **hai phiên khác chủ thể** không? Nếu chỉ quét bằng một tài khoản, kết quả không phủ giả thuyết “B đọc dữ liệu của A”. Thêm TC-01 với ma trận quyền và tập dữ liệu dành riêng; ghi nhận đây là **khoảng trống kiểm thử**, chưa phải bằng chứng không tồn tại lỗ hổng.

### 10.3. Khi công cụ báo lỗi HTTP nhưng thiếu chứng cứ tác động

Mã `500`, thay đổi thời gian phản hồi hoặc thông báo lỗi có thể chỉ là tín hiệu. Cần kiểm tra khả năng lặp, sự khác nhau giữa dữ liệu hợp lệ và không hợp lệ, môi trường, proxy/WAF và tác động cụ thể đến tài sản bảo vệ. Tránh dùng dữ liệu phá hoại hoặc thực hiện kiểm thử ngoài phạm vi đã cho phép để “chứng minh” một cảnh báo.

### 10.4. Mẫu ghi kết luận một finding

```text
Threat ID: T-01
Test ID: TC-01
Asset / trust boundary: đơn hàng / khách B → dữ liệu của khách A
Environment / version: staging / commit hoặc bản build xác định
Observed: kết quả request và trạng thái dữ liệu test, đã loại bỏ token
Expected: B không đọc được đơn hàng A
Classification: confirmed / suspected / false positive / not tested
Impact & preconditions: đối tượng ảnh hưởng, quyền cần có, đường tiếp cận
Decision: sửa / kiểm chứng thêm / chấp nhận rủi ro có thời hạn
Owner & retest: người phụ trách, test hồi quy, lần chạy xác nhận
```

## 11. Những lỗi thường gặp khi lựa chọn phạm vi

| Cách làm dễ sai | Hậu quả | Điều chỉnh từ threat model |
| --- | --- | --- |
| Quét tất cả endpoint bằng cùng một phiên quản trị | Bỏ sót truy cập vượt quyền giữa người dùng thông thường | Liệt kê vai trò và ranh giới chủ thể; tạo bộ test hai tài khoản |
| Chọn test chỉ theo tên CWE phổ biến | Không bao phủ giá, trạng thái thanh toán và logic nghiệp vụ | Bắt đầu từ tài sản, tác động và quyền trên từng luồng |
| Coi “ZAP không báo lỗi” là hệ thống an toàn | Bỏ sót đường không được khám phá, trạng thái cần nhiều bước | Đo bao phủ endpoint, phiên, vai trò và Threat ID |
| Chạy active scan trên production không có kế hoạch | Có thể gây thay đổi dữ liệu hoặc ảnh hưởng tính sẵn sàng | Tách staging, tạo dữ liệu giả, phê duyệt phạm vi và thời điểm |
| Đóng finding vì “khó khai thác” | Lẫn lộn mức rủi ro với cảnh báo sai | Ghi rõ lỗ hổng, tiền điều kiện và biện pháp giảm thiểu |
| Viết test nhưng không có kỳ vọng và bằng chứng | Không phân biệt được đã kiểm thử hay chỉ đã gửi request | Đặc tả tiền điều kiện, kết quả, đối chiếu trạng thái và log |
| Không cập nhật mô hình khi thêm chức năng | Các mối đe dọa mới không có test trong CI | Gắn cập nhật threat model vào review thiết kế và PR |

## 12. Bài tập thực hành

**Tình huống:** hệ thống thêm endpoint `POST /api/orders/{id}/refund` dành cho nhân viên hỗ trợ. Request nhận `amount` và `reason`; trạng thái hoàn tiền được cập nhật bất đồng bộ sau khi nhà cung cấp thanh toán phản hồi. Hãy mô hình hóa các giả thuyết và chọn kiểm thử tối thiểu trước khi phát hành.

**Yêu cầu:** xác định ít nhất ba tài sản, hai ranh giới tin cậy, bốn giả thuyết đe dọa, và với mỗi đe dọa chọn một test case có kết quả mong đợi cùng kỹ thuật phù hợp.

### Lời giải tham khảo

**Tài sản:** số tiền hoàn trả và số dư; trạng thái giao dịch; thông tin khách hàng; quyền tài khoản nhân viên; bí mật xác nhận từ nhà cung cấp. **Ranh giới:** khách hàng/nhân viên → API; nhân viên vai trò thấp → thao tác hoàn tiền; nhà cung cấp thanh toán → webhook; người dùng thuộc tổ chức này → đơn của tổ chức khác.

| Giả thuyết | Test case đề xuất | Kết quả mong đợi | Cách kiểm chứng |
| --- | --- | --- | --- |
| Người dùng không phải nhân viên hoàn tiền được | Gọi API bằng tài khoản khách thông thường | Bị từ chối, trạng thái không thay đổi | Kiểm thử API hai vai trò; rà soát kiểm tra quyền server |
| Nhân viên hoàn tiền cho đơn ngoài phạm vi quản lý | Dùng nhân viên tổ chức B gọi refund đơn A | Bị từ chối theo chính sách, không tạo giao dịch hoàn | Kiểm thử phân quyền cấp đối tượng/tenant |
| `amount` có thể vượt tổng số tiền còn lại | Thử số tiền âm, vượt hạn mức hoặc nhiều lần trên dữ liệu giả | Kiểm tra quy tắc nghiệp vụ phía server, tổng hoàn không vượt giới hạn | API test và test trạng thái; SAST hỗ trợ rà đường tính tiền |
| Phản hồi webhook giả hoặc lặp bị chấp nhận | Gửi chữ ký sai và gửi lại sự kiện hợp lệ | Không chấp nhận giả mạo; không hoàn tiền hai lần | Kiểm thử webhook tích hợp, đối chiếu trạng thái; rà code |
| Token/chi tiết thẻ bị ghi vào log | Chạy hoàn tiền mô phỏng và kiểm tra log sinh ra | Không lộ dữ liệu vượt chính sách logging | Semgrep tìm mã log; kiểm tra runtime |

**Gợi ý ưu tiên:** thử phân quyền và kiểm soát số tiền trước vì có thể tác động trực tiếp đến giao dịch tài chính. Kiểm thử chữ ký và idempotency cần có trước khi tin cậy các sự kiện thanh toán. Khi chưa chuẩn bị được môi trường webhook phù hợp, đánh dấu `NOT TESTED` và ghi việc cần làm thay vì ghi `PASS`.

## 13. Checklist dùng trong một phiên lập kế hoạch kiểm thử

Trước khi chạy Semgrep, CodeQL, ZAP hoặc viết bộ test API, hãy xác nhận:

- [ ] Đã nêu tài sản và yêu cầu **bí mật, toàn vẹn, sẵn sàng, phân quyền, truy vết** tương ứng.
- [ ] Đã xác định tác nhân, vai trò, điểm vào, luồng dữ liệu và ranh giới tin cậy.
- [ ] Mỗi đe dọa có ID, mô tả hành vi gây hại, tiền điều kiện và tài sản bị ảnh hưởng.
- [ ] Đã xem xét STRIDE **và** các quy tắc nghiệp vụ đặc thù (thanh toán, hạn mức, quyền sở hữu, trạng thái).
- [ ] Đã ghi mức ưu tiên, căn cứ và giả định còn thiếu bằng chứng.
- [ ] Mỗi test case có tiền điều kiện, thao tác, kết quả kỳ vọng, dữ liệu giả, môi trường và cách ghi bằng chứng.
- [ ] Đã chọn kỹ thuật theo khả năng quan sát: SAST, DAST, kiểm thử API hoặc rà soát thủ công.
- [ ] Đã có kết nối Threat ID ↔ Test ID ↔ kết quả ↔ cách xử lý ↔ kiểm thử hồi quy.
- [ ] Phạm vi active scan, quyền truy cập và môi trường kiểm thử đã được cho phép và giới hạn rõ.
- [ ] Các điểm chưa kiểm thử, cảnh báo chưa xác minh và false positive được ghi tách biệt, có người xử lý.

**Điểm cốt lõi:** hãy xuất phát từ câu hỏi “tài sản nào có thể bị ai tác động qua ranh giới nào?”, sau đó mới chọn **trường hợp kiểm thử** và **công cụ**. SAST giúp thấy mẫu và luồng mã đáng ngờ; DAST giúp quan sát ứng dụng đang chạy; kiểm thử nghiệp vụ kiểm tra các quyền và trạng thái cụ thể. Khi mọi test đều truy vết về một đe dọa, kết quả kiểm thử có ý nghĩa hơn một danh sách cảnh báo rời rạc.
