# Độc lập tương đối giữa các lớp

Trong một hệ thống áp dụng **defense in depth (phòng vệ chiều sâu)**, nhiều lớp kiểm soát được bố trí để kẻ tấn công không thể đạt mục tiêu chỉ bằng cách vượt qua một chốt bảo vệ. Tuy nhiên, việc có hai firewall, ba bộ lọc hay nhiều dịch vụ bảo mật không tự động tạo ra nhiều hàng rào hiệu quả. Nếu các lớp dùng chung một nguồn quyết định, một bộ thông tin định danh, một cấu hình sai hoặc một tài khoản quản trị có quyền thay đổi tất cả, **một lỗi duy nhất có thể làm vô hiệu nhiều lớp cùng lúc**.

**Độc lập tương đối giữa các lớp** là nguyên tắc thiết kế nhằm giúp một lớp kiểm soát **vẫn có khả năng thực hiện mục tiêu bảo vệ khi lớp khác bị lỗi, bị bỏ qua hoặc bị chiếm quyền**, trong phạm vi các giả định và ranh giới tin cậy đã xác định. Từ *tương đối* rất quan trọng: hệ thống thực tế có tài nguyên và phụ thuộc chung, nên không thể hứa hẹn mọi lớp hoàn toàn tách biệt. Điều cần chứng minh là mức độ độc lập **đủ để hạn chế các đường tấn công và kiểu lỗi quan trọng**.

Đây là chủ đề cốt lõi của secure design: kết hợp **đặc quyền tối thiểu, mặc định an toàn, ranh giới tin cậy, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ** để các biện pháp phòng vệ không cùng thất bại chỉ vì một nguyên nhân.

## 1. Vì sao defense in depth cần các lớp có tính độc lập?

Giả sử một ứng dụng SaaS lưu dữ liệu của nhiều doanh nghiệp (tenant). Hệ thống có:

- Gateway kiểm tra token đăng nhập.
- API kiểm tra quyền đọc hóa đơn.
- Cơ sở dữ liệu giới hạn bản ghi theo tenant.
- Kho lưu trữ sao lưu có quyền truy cập riêng.
- Hệ thống log ghi các hoạt động bất thường.

Những biện pháp trên nằm ở các nơi khác nhau, nhưng mức độ độc lập phụ thuộc vào **cách chúng xác thực thông tin và thực thi quyết định**. Nếu API chỉ tin một header do khách tự gửi và cơ sở dữ liệu cũng lấy tenant từ header đó, cả hai lớp đều có thể bị vượt qua bằng một giá trị giả. Nếu một tài khoản quản trị có thể sửa gateway, chính sách DB và xóa log, việc chiếm được tài khoản này có thể khiến nhiều lớp không còn tác dụng.

Ngược lại, nếu gateway kiểm tra token đúng, API **tự kiểm tra quyền trên hóa đơn cụ thể**, DB **thực thi giới hạn theo hàng** với vai trò tối thiểu và audit lưu ở phạm vi quản trị được tách biệt, việc sai sót tại một điểm có thể bị ngăn hoặc phát hiện ở điểm khác.

Có ba lợi ích chính:

1. **Giảm khả năng lan truyền lỗi:** một kiểm tra bị bỏ sót không lập tức mở quyền trên toàn bộ dữ liệu.
2. **Giới hạn tác động khi bị xâm nhập:** kẻ tấn công chiếm một tiến trình hoặc credential không mặc nhiên sở hữu mọi lớp.
3. **Duy trì khả năng phát hiện và phục hồi:** kể cả khi một hàng rào ngăn chặn thất bại, kiểm toán, giám sát và bản sao lưu được bảo vệ vẫn có thể hỗ trợ xử lý.

Một lớp bảo vệ cần có **mục đích và tình huống thất bại cụ thể**. Không nên cộng số lượng thiết bị hoặc sản phẩm bảo mật như thể tất cả đều ngăn được cùng một mối đe dọa.

## 2. “Độc lập tương đối” nghĩa là gì?

Một cặp lớp được xem là có tính độc lập hữu ích khi **một nguyên nhân có thể phá lớp thứ nhất nhưng không đồng thời phá lớp thứ hai**, ít nhất đối với một tập tình huống đã phân tích.

| Khía cạnh | Ví dụ tương đối độc lập | Ví dụ phụ thuộc chặt |
|---|---|---|
| **Cơ chế kiểm soát** | Gateway xác thực token; ứng dụng kiểm tra quyền theo tài nguyên; DB giới hạn quyền truy vấn. | Cả gateway và ứng dụng chỉ gọi chung một hàm kiểm tra “đã đăng nhập” nhưng không kiểm tra tài nguyên. |
| **Nguồn thông tin tin cậy** | Ứng dụng lấy tenant từ ngữ cảnh xác thực đã kiểm chứng, DB còn hạn chế vai trò và phạm vi truy cập. | Cả hai lớp dùng cùng header tenant không xác thực do client cung cấp. |
| **Quyền quản trị** | Tài khoản deploy ứng dụng không có quyền xóa log bảo mật hoặc vô hiệu backup. | Một tài khoản có thể thay chính sách, sửa ứng dụng, sửa DB và xóa dấu vết. |
| **Miền lỗi (failure domain)** | Lưu bản sao phục hồi bằng quyền và vòng đời riêng, đủ khả năng phục hồi khi cụm chính bị xóa. | Backup đặt cùng tài khoản, cùng khóa và cùng quyền xóa với dữ liệu chính. |
| **Cấu hình/quy trình phát hành** | Chính sách DB và ứng dụng có kiểm tra độc lập, phân tách quyền thay đổi nhạy cảm. | Một biến cấu hình “disableSecurity=true” làm tắt mọi kiểm tra ở nhiều lớp. |
| **Khả năng quan sát** | Dòng sự kiện audit được chuyển đến kho ghi bền và quyền hạn tách biệt. | Log chỉ ở máy chủ ứng dụng; người chiếm máy chủ có thể xóa toàn bộ. |

**Độc lập tương đối không đồng nghĩa với không chia sẻ bất kỳ thứ gì.** Một số phụ thuộc chung là thiết yếu và hợp lý. Ví dụ, các lớp có thể dùng chung hạ tầng DNS hoặc nền tảng cloud; điều quan trọng là **nhận diện hệ quả khi phụ thuộc đó hỏng hoặc bị kiểm soát**, đặt mức rủi ro chấp nhận được và bổ sung rào cản cho trường hợp quan trọng.

Cũng cần phân biệt:

- **Khác vị trí:** hai kiểm soát chạy trên hai máy chủ.
- **Khác cơ chế:** hai kiểm soát dựa trên nguyên tắc và đầu vào khác nhau.
- **Khác quyền quản trị:** việc chiếm một tài khoản không đủ để chỉnh cả hai.
- **Khác miền lỗi:** một sự cố hạ tầng không đồng thời làm cả hai ngừng hoạt động.
- **Khác đường bỏ qua:** kỹ thuật vượt qua một lớp không dễ dàng vượt qua lớp còn lại.

Hai máy chủ khác nhau **không bảo đảm** hai bộ kiểm soát độc lập nếu dùng cùng thư viện lỗi, cùng cấu hình, cùng token và cùng quyền quản trị.

## 3. Lớp ngăn chặn, phát hiện, ứng phó và phục hồi cần bổ trợ nhau

Defense in depth không chỉ là xếp nhiều lớp **ngăn chặn** theo tuyến mạng. Một kiến trúc an toàn còn có các chức năng để phát hiện, hạn chế và khôi phục sau khi một lớp bị vượt qua.

| Nhóm lớp | Mục đích | Ví dụ | Điểm cần độc lập |
|---|---|---|---|
| **Ngăn chặn (preventive)** | Chặn hành vi không được phép trước khi tác động dữ liệu. | Phân quyền theo tài nguyên, MFA cho quản trị, ràng buộc DB, network policy. | Không dựa duy nhất vào cùng một điều kiện hoặc dữ liệu do client điều khiển. |
| **Phát hiện (detective)** | Nhận biết hành vi bất thường hoặc vi phạm đang xảy ra. | Audit, phát hiện đăng nhập bất thường, cảnh báo thay đổi policy, đối soát giao dịch. | Kẻ tấn công chiếm ứng dụng không dễ xóa hoặc sửa được bằng chứng. |
| **Ứng phó (responsive)** | Cô lập sự cố và giảm ảnh hưởng. | Thu hồi credential, khóa phiên, chặn đường egress, cô lập workload. | Đường ứng phó vẫn dùng được khi thành phần chính bị chiếm quyền hoặc lỗi. |
| **Phục hồi (recovery)** | Khôi phục dữ liệu và chức năng đáng tin cậy. | Backup bất biến có kiểm soát, bản cấu hình chuẩn, phục hồi khóa và tài khoản. | Không cùng bị phá hủy bởi credential hoặc lỗi hạ tầng đã phá hệ thống chính. |

Ví dụ, một hệ thống có WAF và xác thực API nhưng **không có audit độc lập hoặc bản sao lưu phục hồi được** vẫn có khoảng trống lớn khi bị chiếm ứng dụng. Ngược lại, chỉ có backup không thể thay thế kiểm soát truy cập: backup giúp khôi phục, nhưng không ngăn dữ liệu đã bị đọc trái phép.

Các lớp bảo vệ nên được lựa chọn theo **đường tấn công cụ thể**, chứ không chỉ vì muốn có nhiều lớp.

## 4. Nhận diện những phụ thuộc chung làm suy yếu tính độc lập

### 4.1. Phụ thuộc chung vào danh tính và phân quyền

Giả sử gateway xác thực token và API kiểm tra vai trò bằng cùng một token, nhưng ứng dụng chỉ tin một claim vai trò chưa được xác thực đầy đủ. Một token giả hoặc cấu hình kiểm tra chữ ký sai có thể làm cả hai lớp thất bại.

Thiết kế tốt hơn là phân tách nhiệm vụ: xác thực danh tính tại ranh giới phù hợp, **kiểm tra hành động trên tài nguyên cụ thể ở ứng dụng**, và giới hạn credential cấp cho DB hoặc worker. Nếu cả hai lớp đều nhận dữ liệu từ cùng nguồn, cần xem cách nguồn đó được chứng thực, thời hạn hiệu lực và cách xử lý thu hồi.

### 4.2. Phụ thuộc chung vào cùng cấu hình và quy trình deploy

Các lớp có thể chạy ở nhiều nơi nhưng được sinh bởi cùng một tệp cấu hình sai. Ví dụ, một cờ bật chế độ debug đồng thời vô hiệu xác thực API, bỏ kiểm tra quyền của worker và mở object storage.

Nên sử dụng cấu hình **mặc định an toàn**, kiểm tra cấu hình khi khởi động, policy-as-code, quy trình review quyền, kiểm soát thay đổi trên môi trường triển khai và test độc lập ở các điểm thực thi. Cần phân tách đặc quyền chỉnh sửa các cấu hình có tác động rộng.

### 4.3. Phụ thuộc chung vào quyền quản trị hoặc bí mật

Một credential của CI/CD có quyền triển khai ứng dụng, sửa policy mạng, đọc secret, tắt audit và xóa backup là **điểm thất bại chung**. Kẻ tấn công không cần vượt qua từng lớp nếu chỉ cần chiếm tài khoản đó.

Áp dụng đặc quyền tối thiểu, danh tính cho từng workload, phân quyền quản trị và khả năng khôi phục độc lập. Không dùng cùng khóa truy cập dài hạn cho nhiều tầng; định kỳ kiểm tra đường cấp quyền gián tiếp và quyền do vai trò thừa kế.

### 4.4. Phụ thuộc chung vào thành phần hạ tầng

Nhiều instance sau load balancer tăng chịu lỗi máy chủ nhưng có thể đều phụ thuộc vào một kho khóa, vùng cloud, dịch vụ DNS hoặc hệ thống danh tính duy nhất. Nếu tất cả buộc phải gọi cùng dịch vụ xác thực trước khi phục vụ thao tác nhạy cảm, lỗi dịch vụ đó sẽ ảnh hưởng nhiều lớp.

Cần phân biệt hai câu hỏi: **phòng vệ có còn bảo vệ khi phụ thuộc lỗi không?** và **chức năng có còn phục vụ được không?** Có thể cần fail secure bằng cách tạm dừng thao tác nhạy cảm, đồng thời nâng availability bằng dự phòng đã được thiết kế và thử nghiệm.

### 4.5. Phụ thuộc chung vào cùng giả định kiểm tra đầu vào

WAF và bộ lọc API cùng chặn chuỗi nguy hiểm bằng biểu thức chính quy giống nhau có thể bị vượt qua bởi một cách biểu diễn dữ liệu mà cả hai không hiểu. Nếu lớp đầu và lớp sau diễn giải URL, Unicode, mã hóa hoặc HTTP framing không nhất quán, kẻ tấn công có thể khai thác sự khác biệt để bỏ qua kiểm soát.

Nên ưu tiên **kiểm tra đúng ngữ cảnh ngay tại nơi sử dụng**, truy vấn có tham số, giới hạn schema và bảo vệ đầu ra theo ngữ cảnh; WAF là lớp hỗ trợ, không thay thế các bảo vệ của ứng dụng. Đánh giá luồng chuẩn hóa dữ liệu và test các dạng đầu vào tương đương tại từng ranh giới.

## 5. Ví dụ xuyên suốt: SaaS nhiều tenant truy cập hóa đơn

Giả sử người dùng tenant A xem hóa đơn qua API. Một lỗi **Broken Object Level Authorization (BOLA/IDOR)** có thể cho phép sửa tham số ID để truy cập hóa đơn tenant B.

### 5.1. Kiến trúc phòng vệ chiều sâu

~~~mermaid
flowchart LR
    C["Người dùng"] -->|"HTTPS"| G["Gateway: xác thực và giới hạn tải"]
    G --> A["API: kiểm tra quyền trên hóa đơn"]
    A --> D[("DB: vai trò giới hạn và RLS nếu phù hợp")]
    A --> L["Audit: sự kiện truy cập"]
    L --> S[("Kho log tách quyền")]
    D --> B[("Bản sao lưu có quyền phục hồi riêng")]
~~~

Mỗi lớp có chức năng riêng:

1. **Gateway** kiểm tra tính hợp lệ của chứng thực, giới hạn tải và từ chối yêu cầu quá mức. Nó không thể chỉ dựa vào việc người dùng đăng nhập để kết luận mọi hóa đơn đều được phép đọc.
2. **API** xác định danh tính và tenant từ ngữ cảnh đã xác minh, kiểm tra quyền **trên chính hóa đơn được yêu cầu**, đồng thời chỉ trả những trường dữ liệu được phép.
3. **DB** sử dụng tài khoản tối thiểu, truy vấn có tham số và có thể dùng **row-level security (RLS)** để hạn chế truy cập hàng. Quy tắc DB là một điểm thực thi bổ sung nếu được cấu hình và kiểm thử đúng.
4. **Audit** ghi sự kiện xem hoặc xuất dữ liệu đáng chú ý sang kho được bảo vệ để người chiếm API không dễ xóa dấu vết.
5. **Backup** có quyền và vòng đời riêng để hỗ trợ phục hồi dữ liệu khi DB chính bị sửa/xóa trái phép.

### 5.2. Một yêu cầu hợp lệ và một yêu cầu tấn công

- Người dùng A yêu cầu hóa đơn **A-123** thuộc tenant A. Gateway xác thực token; API kiểm tra quyền với bản ghi A-123; DB trả đúng dữ liệu trong tenant A.
- Người dùng A đổi ID sang **B-901** thuộc tenant B. Gateway có thể vẫn xác thực đúng danh tính A, nhưng **API phải từ chối do không có quyền trên B-901**. Nếu API thiếu kiểm tra này, RLS được áp dụng đúng có thể tiếp tục ngăn truy vấn vượt tenant.
- Nếu kẻ tấn công đã chiếm quyền thực thi mã ở API hoặc credential quản trị DB, không thể mặc định RLS vẫn bảo vệ. Phạm vi quyền của credential, khả năng thay đổi cấu hình và audit ở miền tin cậy khác quyết định mức độ giới hạn tác hại.

Ví dụ mô tả luồng ở mức mã giả:

~~~text
GET /invoices/{invoiceId}

1. Gateway xác thực token đúng cách và tạo ngữ cảnh đã kiểm chứng.
2. API lấy userId/tenantId từ ngữ cảnh tin cậy, không lấy từ header tùy ý.
3. API kiểm tra quyền "invoice.read" trên invoiceId cụ thể.
4. Nếu DENY hoặc không xác minh được quyền: không trả hóa đơn.
5. Query DB với credential chỉ đọc trong phạm vi hợp lệ.
6. DB áp dụng ràng buộc tenant hoặc RLS nếu có.
7. API chỉ trả các trường được phép; ghi audit cần thiết.
~~~

Cần phân biệt **một lớp bị lỗi** với **một thành phần đã bị chiếm toàn quyền**. RLS có thể hạn chế truy vấn SQL thiếu điều kiện tenant nếu ứng dụng đặt đúng ngữ cảnh tenant và vai trò không có quyền bỏ qua RLS. Nhưng nếu ứng dụng được phép tự gán tùy ý ngữ cảnh tenant hoặc dùng vai trò DB đặc quyền, lỗi/chiếm quyền ở ứng dụng có thể làm vô hiệu giả định của RLS. Vì vậy, phải xác định rõ **lớp DB tin điều gì từ ứng dụng**.

### 5.3. Ma trận lỗi và lớp còn tác dụng

| Lỗi hoặc đường tấn công | Lớp có thể bị vượt qua | Lớp còn có thể giảm tác động | Phụ thuộc/giới hạn cần kiểm tra |
|---|---|---|---|
| Token không hợp lệ | Yêu cầu chưa qua xác thực | Gateway xác minh chữ ký/đối tượng nhận/hạn dùng; API từ chối khi danh tính không đáng tin. | API có tin header giả mạo hay không; key rotation và kiểm tra token có cùng cấu hình lỗi không. |
| API quên kiểm tra quyền hóa đơn | Kiểm soát ở API | RLS hoặc truy vấn DB ràng buộc tenant, quyền đọc giới hạn, audit truy cập bất thường. | DB nhận tenant từ đâu; vai trò có BYPASSRLS hay quyền chủ sở hữu bỏ qua chính sách không. |
| Credential đọc DB bị lộ | Kiểm soát tại API có thể bị đi vòng | Phạm vi quyền DB, chính sách network, giám sát truy cập và thu hồi credential. | Credential có đọc được mọi tenant không; đường kết nối DB có được cô lập không. |
| Ứng dụng bị chiếm quyền và log cục bộ bị xóa | Nguồn log tại máy ứng dụng | Audit chuyển ngoài hệ thống với quyền và cơ chế ghi bền riêng. | Tài khoản bị chiếm có thể sửa/xóa kho log hay tắt đường thu thập không. |
| DB chính bị xóa hoặc ransomware | Tính toàn vẹn/sẵn sàng của dữ liệu chính | Bản sao khôi phục được bảo vệ, diễn tập phục hồi và kiểm tra tính toàn vẹn. | Backup có cùng quyền xóa hoặc cùng khóa mã hóa với nguồn bị chiếm không. |

**Điều cần tránh:** coi gateway xác thực đúng là đủ để bảo vệ quyền trên tài nguyên. “Đã đăng nhập” và “được đọc hóa đơn cụ thể” là hai quyết định khác nhau; đặt chúng tại các điểm thực thi khác nhau giúp kiểm soát lỗi trong một lớp.

## 6. Đánh giá độc lập tương đối bằng mô hình nguyên nhân chung

**Common-mode failure (lỗi cùng nguyên nhân)** xảy ra khi nhiều lớp cùng thất bại do một yếu tố. Ví dụ:

- Một bản cập nhật thư viện kiểm tra token sai được triển khai lên cả gateway và API.
- Một tài khoản quản trị cloud duy nhất có thể vô hiệu WAF, tắt audit và xóa backup.
- Một cấu hình tenant sai được sao chép cho cả worker và API.
- Một dịch vụ DNS hoặc KMS dùng chung bị lỗi khiến mọi lớp phụ thuộc cùng ngừng hoạt động.
- Một lỗ hổng ở pipeline xử lý HTTP được tái sử dụng qua nhiều tầng.

Để đánh giá, hãy hỏi: **Nếu lớp 1 thất bại theo cách X, lớp 2 có còn chặn được mục tiêu tấn công không?** Sau đó thử thay X bằng **chiếm quyền quản trị, cấu hình sai, token giả, dữ liệu đầu vào khác thường, lỗi mạng, quá tải, mất vùng hạ tầng**.

### 6.1. Hiểu rủi ro có điều kiện thay vì nhân xác suất tùy tiện

Nếu gọi A là “lớp thứ nhất bị vượt qua” và B là “lớp thứ hai bị vượt qua”, xác suất hai lớp cùng bị vượt có thể mô tả bằng:

\[
P(A \cap B)=P(A)\times P(B\mid A)
\]

Chỉ khi có cơ sở chứng minh A và B **độc lập thống kê**, mới có thể thay \(P(B\mid A)\) bằng \(P(B)\). Trong bảo mật ứng dụng, hai lớp thường dùng chung code, policy, dữ liệu, credential hoặc người vận hành; vì vậy phép nhân xác suất độc lập thường **đánh giá rủi ro quá thấp**.

Ví dụ minh họa thuần giả định: nếu một lớp bị vượt với xác suất 10%, và sau khi lớp đó bị vượt thì xác suất lớp hai cũng bị vượt là 60% vì dùng chung cấu hình, xác suất kết hợp là **6%**, không phải **1%** nếu giả định hai lớp đều có xác suất 10% độc lập. Các con số chỉ để giải thích ý tưởng, **không phải số liệu thực tế** hoặc cách chấm điểm hệ thống chưa có bằng chứng.

Trong thực hành, cần ưu tiên **đường tấn công và bằng chứng kỹ thuật** trước khi cố ước lượng xác suất.

### 6.2. Mô hình hóa bằng cây tấn công

~~~mermaid
flowchart TD
    Goal["Đọc trái phép hóa đơn tenant B"]
    Goal --> Path1["Đường truy cập qua ứng dụng"]
    Goal --> Path2["Đường truy cập trực tiếp DB khi credential bị lộ"]
    Path1 --> And["AND: các kiểm soát trên đường này cùng thất bại"]
    And --> C1["Gateway không chặn yêu cầu"]
    And --> C2["API không từ chối quyền trên hóa đơn"]
    And --> C3["DB không hạn chế dữ liệu tenant B"]
    Root["Nguyên nhân chung: credential quản trị hoặc ngữ cảnh tenant sai"] -.-> C1
    Root -.-> C2
    Root -.-> C3
~~~

Sơ đồ trên chỉ là cách nhắc người thiết kế rà soát các lớp; **không có nghĩa mọi đường tấn công đều buộc vượt ba lớp theo đúng thứ tự**. Một credential DB bị lộ có thể bỏ qua gateway và API hoàn toàn. Do đó, sơ đồ kiến trúc phải được kiểm tra cùng danh sách **đường truy cập trực tiếp, đường quản trị, công việc nền và tích hợp bên ngoài**.

## 7. Tạo độc lập tương đối một cách có chủ đích

### 7.1. Phân tách điểm thực thi và trách nhiệm

Đặt kiểm tra theo tài nguyên tại ứng dụng, chính sách tối thiểu tại DB và phân quyền trên kho lưu trữ ở dịch vụ lưu trữ. Mỗi lớp cần mục tiêu và điều kiện từ chối rõ ràng. Không sao chép nguyên một hàm kiểm tra rồi gọi ở nhiều nơi như thể đã có hai kiểm soát độc lập.

### 7.2. Giảm chia sẻ đặc quyền và ranh giới quản trị

Sử dụng vai trò, tài khoản dịch vụ, secret và quyền deploy riêng theo chức năng. Người hoặc tiến trình có quyền sửa ứng dụng không tự động có quyền thay policy DB, chỉnh cấu hình audit và xóa bản backup. Với quyền đặc biệt, áp dụng xác thực mạnh, kiểm soát thay đổi, thời hạn ngắn và lưu vết tại nơi có thể kiểm chứng.

### 7.3. Đa dạng kỹ thuật ở vị trí có ích

Đa dạng không phải lúc nào cũng tăng an toàn; dùng công nghệ khác nhau còn làm tăng chi phí vận hành và lỗi cấu hình. Nên chọn sự **khác biệt có mục đích**: xác thực chữ ký token, phân quyền theo tài nguyên, ràng buộc DB, chính sách mạng và đối soát dữ liệu giải quyết những kiểu thất bại khác nhau. Quan trọng hơn tên sản phẩm là **giả định và đường bỏ qua** có khác nhau hay không.

### 7.4. Bảo vệ riêng lớp phát hiện và phục hồi

Đẩy audit đến kho với quyền ghi hạn chế và hạn chế sửa/xóa; giám sát thay đổi chính sách độc lập với tác nhân thay đổi. Backup cần được bảo vệ trước cùng sự kiện xóa/sửa đã phá nguồn dữ liệu, có chính sách giữ bản sao, khóa và khả năng khôi phục được thử nghiệm.

“Immutable backup” vẫn phải được đánh giá theo thiết kế thực tế: nếu quản trị viên cùng miền kiểm soát có thể rút ngắn retention, vô hiệu cơ chế khóa hoặc phá khóa giải mã, khả năng độc lập có thể không đáp ứng yêu cầu phục hồi.

### 7.5. Giữ fail secure khi một lớp không khả dụng

Khi không có quyết định phân quyền đáng tin cậy, API không nên tự coi là ALLOW chỉ vì DB có chính sách RLS. Lỗi một lớp không cấp quyền cho lớp khác tự bỏ kiểm tra. Với chức năng cần khả dụng, có thể thiết kế chế độ suy giảm đã đánh giá trước cho dữ liệu công khai hoặc tác vụ không nhạy cảm, cùng dự phòng, timeout và retry có giới hạn.

## 8. Kiểm chứng tính độc lập bằng kiểm thử có mục tiêu

Kiểm thử độc lập tương đối khác với chỉ kiểm tra từng thành phần hoạt động bình thường. Cần **cố ý làm một lớp mất tác dụng** trong môi trường thử nghiệm được kiểm soát, rồi kiểm chứng lớp còn lại vẫn đạt mục tiêu bảo vệ.

| Kịch bản | Tác động giả lập | Kết quả mong đợi |
|---|---|---|
| Bỏ sót điều kiện tenant trong một truy vấn API | Lỗi truy vấn tầng ứng dụng | DB hoặc policy phù hợp vẫn không trả dữ liệu tenant khác. |
| Gateway cho qua request của người đã đăng nhập | Không chứng minh quyền trên tài nguyên | API vẫn từ chối hóa đơn không thuộc phạm vi được phép. |
| Token thiếu/chữ ký sai hoặc header tenant giả | Thông tin nhận dạng hoặc phạm vi không đáng tin | Các tầng không chấp nhận header như quyền; không rò rỉ dữ liệu. |
| Tắt một instance hoặc policy service timeout | Phụ thuộc kiểm soát không khả dụng | Thao tác nhạy cảm thất bại an toàn; dịch vụ còn lại có hành vi và thông báo đã định. |
| Lộ credential worker export | Kẻ tấn công có quyền của một workload | Không thể dùng credential đó để quản trị DB, xóa audit hoặc đọc mọi dữ liệu ngoài phạm vi. |
| Xóa log trên máy ứng dụng | Lớp ghi log cục bộ bị chiếm | Bằng chứng quan trọng đã chuyển đến kho kiểm toán còn đọc được. |
| Xóa/corrupt dữ liệu DB chính | Mất tính toàn vẹn hoặc sẵn sàng | Khôi phục từ bản sao độc lập với quyền và nội dung đã được kiểm tra. |
| Sai cấu hình triển khai diện rộng | Nhiều lớp nhận cấu hình không đúng | Kiểm tra độc lập phát hiện sai, giới hạn tác động và không mặc định mở quyền. |

Một bài test tốt phải ghi rõ **ràng buộc an toàn nào được kiểm tra**, cách gây lỗi và bằng chứng quan sát (kết quả API, truy vấn DB, audit, quyền thực tế, trạng thái bản sao lưu). Cần cả **kiểm thử theo đường trực tiếp**: thử kết nối DB bằng credential bị lộ; gọi worker qua hàng đợi; truy cập object storage bằng đường bỏ qua ứng dụng.

Không nên đánh giá “độc lập” chỉ dựa vào việc lớp thứ hai có cấu hình bật. Cần chứng minh nó thực sự được **thực thi** dưới kịch bản lớp thứ nhất bị vượt qua.

## 9. Checklist đánh giá quyết định kiến trúc

Trước khi phê duyệt một kiến trúc defense in depth, người thiết kế có thể tự hỏi:

1. **Tài sản và mục tiêu bảo vệ:** cần giữ bí mật, toàn vẹn, sẵn sàng cho dữ liệu và thao tác nào? Kẻ tấn công muốn làm gì?
2. **Các lớp có tác dụng cụ thể:** ở mỗi ranh giới tin cậy, biện pháp nào thực thi quyền, biện pháp nào phát hiện, biện pháp nào phục hồi?
3. **Những giả định bị chia sẻ:** các lớp tin cùng header, token, thư viện, cấu hình, rule hay danh tính nào? Dữ liệu đó do ai kiểm soát?
4. **Miền quyền quản trị:** chiếm một tài khoản, pipeline hoặc secret có thể thay đổi, vô hiệu hoặc xóa bằng chứng của bao nhiêu lớp?
5. **Đường bỏ qua:** có API nội bộ, kết nối DB trực tiếp, job nền, URL tải tệp hoặc đường quản trị không đi qua các lớp dự kiến không?
6. **Lỗi cùng nguyên nhân:** mất policy service, KMS, DNS, vùng cloud hoặc sai cấu hình có ảnh hưởng đồng thời đến các lớp nào?
7. **Fail secure và availability:** lớp nào phải từ chối khi không có kết quả kiểm tra; chức năng nào có thể tiếp tục an toàn; phương án phục hồi là gì?
8. **Bằng chứng kiểm chứng:** đã thử vô hiệu từng lớp, giả lập lỗi và kiểm tra đường truy cập trực tiếp chưa? Có audit độc lập và thử khôi phục thực tế không?
9. **Rủi ro còn lại:** những điểm phụ thuộc chung nào vẫn tồn tại, vì sao được chấp nhận, ai sở hữu và khi nào xem lại?

Có thể ghi quyết định theo mẫu ngắn:

~~~text
Kiểm soát chính: API kiểm tra quyền xem hóa đơn theo tài nguyên.
Lớp bổ sung: DB RLS + vai trò chỉ đọc theo phạm vi phù hợp.
Đường tấn công: API bỏ sót điều kiện tenant trong câu truy vấn.
Điều kiện để lớp DB có hiệu lực:
  - Session/tenant context do server xác lập đáng tin cậy;
  - Credential không có quyền bypass RLS;
  - Chính sách RLS đã được test theo tenant.
Phụ thuộc chung còn lại:
  - API xác lập tenant context cho DB;
  - Quy trình triển khai có thể ảnh hưởng cả application và policy DB.
Kiểm chứng:
  - Test API thiếu tenant filter;
  - Test truy cập SQL trực tiếp với vai trò runtime;
  - Test credential bị lộ và quyền quản trị thay đổi policy.
Quyết định:
  - Chấp nhận/không chấp nhận rủi ro còn lại theo thẩm quyền;
  - Chỉ định chủ sở hữu và thời điểm đánh giá lại.
~~~

## 10. Các ngộ nhận thường gặp

**“Có nhiều sản phẩm bảo mật nghĩa là defense in depth tốt.”** Số lượng không đo được tính độc lập. Nhiều sản phẩm cấu hình giống nhau và do cùng credential quản lý có thể thất bại chung.

**“Đặt hai lớp ở hai máy chủ là đủ.”** Các máy chủ vẫn có thể dùng chung phần mềm dễ lỗi, kho khóa, DNS, control plane, chính sách và tài khoản quản trị. Cần xem miền tin cậy và nguyên nhân chung.

**“Hai lớp cùng kiểm tra một token nghĩa là hai lớp độc lập.”** Nếu cả hai chấp nhận một token giả theo cùng quy tắc sai, không có hàng rào bổ sung. Quyền theo tài nguyên, ràng buộc dữ liệu và giới hạn vai trò tạo ra sự bổ trợ thiết thực hơn.

**“RLS chắc chắn bảo vệ nếu API bị chiếm quyền.”** Điều này tùy khả năng sửa tenant context, loại quyền DB và khả năng bỏ qua chính sách. RLS đặc biệt hữu ích khi hạn chế lỗi truy vấn thiếu điều kiện, nhưng không phải hàng rào tuyệt đối trước mọi dạng chiếm ứng dụng.

**“Backup là lớp độc lập vì nằm ở thư mục khác.”** Nếu cùng tài khoản bị chiếm có thể xóa dữ liệu chính và backup, đây là một miền thất bại chung. Cần bảo vệ vòng đời, quyền và khả năng khôi phục.

**“Fail secure là đóng toàn hệ thống khi một lớp lỗi.”** Cần ngăn các thao tác không thể bảo đảm an toàn, nhưng có thể duy trì chức năng công khai hoặc ít rủi ro đã được tách biệt và kiểm chứng.

## 11. Bài tập suy luận

**Tình huống A — Cùng nguồn quyết định:** Gateway và API đều lấy vai trò quản trị từ header do một reverse proxy thêm. Một cấu hình proxy sai cho phép client đưa header này từ bên ngoài. Hãy xác định lớp nào bị ảnh hưởng cùng lúc, điểm cần kiểm tra header và cách giảm tin cậy vào đầu vào không xác thực.

**Tình huống B — Đường phục hồi:** Dữ liệu production và backup ở hai bucket khác nhau, nhưng cùng một tài khoản dịch vụ có quyền xóa cả hai. Khi tài khoản đó bị lộ, các lớp có độc lập không? Hãy đề xuất thay đổi phạm vi quyền, retention và bài test phục hồi.

**Tình huống C — DB RLS:** API kiểm tra quyền trên invoice ID; DB giới hạn tenant bằng RLS nhận tenant context từ API. Nếu API bỏ quên bộ lọc tenant trong SQL, RLS có tác dụng gì? Nếu API bị chiếm và tự đặt tenant context thành tenant B, đâu là rủi ro còn lại?

**Tình huống D — Lỗi cùng nguyên nhân:** Hệ thống có ba cụm WAF nhưng cập nhật cùng một rule lỗi khiến tất cả chặn nhầm khách hàng. Biện pháp tăng số lượng WAF có giải quyết được không? Cần cải thiện rollout, kiểm thử và khả năng rollback thế nào?

**Tình huống E — Phát hiện độc lập:** Ứng dụng ghi audit vào file cục bộ; quản trị viên cùng máy có thể xóa file. Hãy xác định lớp bảo vệ nào vẫn hữu ích sau khi máy bị chiếm và cách thiết kế nguồn audit có quyền độc lập.

**Kết luận:** Phòng vệ chiều sâu hiệu quả đòi hỏi **các lớp bổ trợ có khả năng chống chịu khi lớp khác thất bại**, được đánh giá theo đường tấn công, giả định, quyền quản trị và miền lỗi cụ thể. Độc lập luôn chỉ ở mức tương đối; vì vậy cần chủ động tìm nguyên nhân thất bại chung, giới hạn đặc quyền, tách điểm thực thi và bảo vệ lớp phát hiện/phục hồi. Giá trị của kiến trúc nằm ở việc **chứng minh** bằng kiểm thử rằng một sai sót đơn lẻ không dễ biến thành vi phạm dữ liệu hay mất khả năng phục hồi.
