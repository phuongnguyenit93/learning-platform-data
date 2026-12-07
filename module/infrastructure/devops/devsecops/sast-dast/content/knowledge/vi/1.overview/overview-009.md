# Trách nhiệm của nhóm phát triển, bảo mật và vận hành đối với kết quả quét

## Mục tiêu bài học

Trong DevSecOps, một cảnh báo từ công cụ quét chỉ có giá trị khi tổ chức biết **ai xác minh, ai quyết định mức rủi ro, ai khắc phục và ai kiểm tra lại**. Bài học này tập trung vào việc phân chia trách nhiệm giữa nhóm phát triển (Development), nhóm bảo mật (Security/AppSec) và nhóm vận hành/nền tảng (Operations/Platform) khi sử dụng **SAST** (Static Application Security Testing) và **DAST** (Dynamic Application Security Testing).

Sau bài học, bạn có thể:

- Phân biệt vai trò của Dev, Security và Ops trong vòng đời một phát hiện bảo mật.
- Đọc thông tin tối thiểu từ một kết quả quét, xác minh khả năng khai thác và xử lý cảnh báo sai (*false positive*).
- Xác định người chịu trách nhiệm sửa mã, cấu hình, hạ tầng hoặc quy trình triển khai.
- Thiết kế quy trình triage, theo dõi khắc phục, kiểm tra lại và kiểm soát rủi ro trong CI/CD.
- Nhận biết khi nào cần chuyển một phát hiện sang quy trình ứng cứu sự cố.

## 1. Kết quả quét là đầu vào cho một quyết định, chưa phải kết luận cuối cùng

**SAST** kiểm tra mã nguồn hoặc biểu diễn của chương trình mà không cần chạy ứng dụng. Công cụ như **Semgrep** có thể tìm mẫu mã nguy hiểm, còn **CodeQL** có thể theo dõi luồng dữ liệu từ nguồn không tin cậy đến vị trí xử lý nhạy cảm. Kết quả thường gắn với tệp, dòng mã, quy tắc phát hiện và đường đi của dữ liệu.

**DAST** kiểm tra ứng dụng **đang chạy** qua giao diện như HTTP. **OWASP ZAP** có thể phát hiện cấu hình phản hồi thiếu an toàn, hành vi xử lý đầu vào bất thường hoặc các dấu hiệu lỗ hổng nhìn thấy từ bên ngoài. Kết quả thường gắn với URL, phương thức yêu cầu, phản hồi và môi trường quét.

| Khía cạnh | SAST (Semgrep, CodeQL) | DAST (ZAP) |
| --- | --- | --- |
| Đối tượng kiểm tra | Mã nguồn và luồng xử lý | Ứng dụng đang chạy trong một môi trường |
| Bằng chứng ban đầu | Vị trí mã, quy tắc, luồng dữ liệu | Endpoint, yêu cầu/phản hồi, điều kiện phiên |
| Câu hỏi cần xác minh | Đường mã có thể thực thi và dữ liệu đầu vào có thực sự không an toàn không? | Hành vi được quan sát có tái hiện được và có gây rủi ro trong bối cảnh ứng dụng không? |
| Nhóm thường tham gia đầu tiên | Dev cùng AppSec | AppSec cùng Ops và Dev |
| Giới hạn quan trọng | Có thể báo đoạn mã không thể đi tới hoặc đã có biện pháp bảo vệ | Phạm vi quét phụ thuộc đường dẫn, quyền đăng nhập, cấu hình và dữ liệu kiểm thử |

Một phát hiện SAST ở mức **High** không tự động chứng minh ứng dụng đang bị khai thác. Tương tự, việc ZAP không báo lỗi không chứng minh ứng dụng an toàn: ZAP chỉ đánh giá những chức năng và trạng thái nó tiếp cận được. Vì vậy, nhóm phải lưu lại **độ tin cậy, tác động và bằng chứng xác minh**, thay vì chỉ chuyển tiếp danh sách cảnh báo.

### Dữ liệu tối thiểu cần đọc từ một kết quả quét

| Trường | Cách sử dụng |
| --- | --- |
| Công cụ, quy tắc và loại kiểm thử | Xác định Semgrep, CodeQL hay ZAP; biết loại hành vi đang được nghi ngờ |
| Định danh ứng dụng, phiên bản và môi trường | Biết cảnh báo thuộc repository, commit/build và staging/production nào |
| Vị trí mã hoặc endpoint | Tìm chủ sở hữu kỹ thuật và đường đi để tái hiện |
| Mức nghiêm trọng, độ tin cậy | Dùng làm gợi ý ban đầu; xác minh lại theo ngữ cảnh |
| Bằng chứng đã khử dữ liệu nhạy cảm | Đủ để người sửa và người kiểm tra lại hiểu hiện tượng |
| Trạng thái, người xử lý và hạn xử lý | Đảm bảo kết quả không bị thất lạc sau lần quét |

Không đính kèm mật khẩu, access token, cookie phiên, dữ liệu cá nhân thật hoặc toàn bộ phản hồi chứa bí mật vào ticket và nhật ký CI.

## 2. Ba nhóm sở hữu những trách nhiệm nào?

### Nhóm phát triển (Dev)

Nhóm phát triển **sở hữu hành vi và chất lượng bảo mật của mã ứng dụng**:

1. Tiếp nhận cảnh báo thuộc repository, dịch vụ hoặc thành phần mình phụ trách; xác định nhánh, commit, chức năng và luồng gọi liên quan.
2. Kiểm tra khả năng truy cập của đoạn mã, nguồn dữ liệu không tin cậy, điều kiện xác thực/phân quyền và các cơ chế kiểm soát đang có.
3. Sửa nguyên nhân gốc trong mã: dùng truy vấn có tham số, kiểm soát quyền ở phía máy chủ, mã hóa đầu ra đúng ngữ cảnh, xử lý đầu vào phù hợp hoặc thay đổi thư viện có lỗi.
4. Bổ sung kiểm thử hồi quy phù hợp; đưa bản sửa qua quy trình review, chạy lại SAST và phối hợp tái kiểm tra DAST khi cần.
5. Ghi rõ lý do nếu đề xuất cảnh báo sai; không tự xóa quy tắc quét hoặc bỏ qua cảnh báo chỉ để pipeline chuyển sang trạng thái xanh.

Người chịu trách nhiệm trực tiếp thường là **chủ sở hữu dịch vụ/đoạn mã**, còn trưởng nhóm kỹ thuật đảm bảo có người thực hiện, review và hoàn thành trong thời hạn.

### Nhóm bảo mật (Security/AppSec)

Nhóm bảo mật **sở hữu phương pháp đánh giá rủi ro và chất lượng của quy trình phát hiện**:

1. Chọn, rà soát và điều chỉnh tập quy tắc SAST/DAST theo công nghệ, phạm vi tài sản và mô hình đe dọa.
2. Xác minh các phát hiện có tác động cao hoặc còn tranh cãi; đối chiếu luồng mã, hành vi chạy thực tế và các biện pháp giảm thiểu.
3. Đánh giá mức ưu tiên theo khả năng khai thác, mức phơi lộ, dữ liệu bị ảnh hưởng và tác động kinh doanh; hỗ trợ Dev/Ops xác định phương án sửa.
4. Xác nhận kết luận *false positive* bằng bằng chứng; quản lý ngoại lệ có lý do, người phê duyệt và ngày hết hạn.
5. Định nghĩa tiêu chí chặn pipeline, thời hạn xử lý, cách chuyển cấp và cách theo dõi rủi ro còn tồn đọng.
6. Tái xác minh những lỗ hổng quan trọng và cải tiến quy tắc khi phát hiện lỗi bị bỏ sót (*false negative*).

Security **không thay thế người sở hữu mã hoặc hạ tầng** trong việc thực hiện bản sửa; nhóm này hỗ trợ chuyên môn và bảo đảm quyết định về rủi ro có cơ sở.

### Nhóm vận hành/nền tảng (Ops/Platform)

Nhóm vận hành **sở hữu điều kiện chạy, cấu hình triển khai và độ tin cậy của công cụ trong pipeline**:

1. Cấu hình các job quét trong CI/CD; quản lý quyền truy cập, phiên bản công cụ, tài nguyên, lịch chạy và nơi lưu kết quả.
2. Chuẩn bị môi trường DAST được phép kiểm thử: URL, chứng chỉ, tài khoản thử nghiệm với quyền phù hợp, dữ liệu thử và phạm vi endpoint.
3. Bảo vệ bí mật của scanner; phân quyền người xem báo cáo; giới hạn lưu trữ và loại bỏ dữ liệu nhạy cảm khỏi log.
4. Sửa lỗi thuộc ingress, reverse proxy, TLS, cấu hình header, container, IaC, runtime hoặc hệ thống quan sát.
5. Theo dõi tình trạng job và chất lượng báo cáo; thông báo khi scanner không chạy, hết quyền, không đăng nhập được hoặc chỉ quét một phần hệ thống.
6. Triển khai phiên bản đã sửa, phối hợp rollback khi cần và cung cấp bằng chứng cấu hình thực tế cho đợt kiểm tra lại.

Không nên chạy DAST chủ động có thể thay đổi dữ liệu hoặc gây tải cao trên production khi chưa có phạm vi và phương án kiểm soát phù hợp. Staging chuyên dụng thường là nơi thích hợp hơn cho các phép thử xâm nhập.

### Người sở hữu rủi ro và người quản lý sản phẩm

Ba nhóm kỹ thuật có thể phân tích và đề xuất, nhưng **quyết định chấp nhận một lỗ hổng đã xác nhận** phải thuộc người có thẩm quyền chịu trách nhiệm về rủi ro của hệ thống hoặc sản phẩm theo chính sách tổ chức. Người đó cần hiểu tác động, biện pháp tạm thời, thời hạn khắc phục và rủi ro còn lại. Chấp nhận rủi ro không đồng nghĩa với kết luận cảnh báo sai.

### Ví dụ phân công RACI

RACI: **R** = thực hiện (*Responsible*), **A** = chịu trách nhiệm quyết định cuối (*Accountable*), **C** = được tham vấn, **I** = được thông báo. Đây là mô hình minh họa; tổ chức cần điều chỉnh theo quyền sở hữu thực tế.

| Hoạt động | R | A | C | I |
| --- | --- | --- | --- | --- |
| Triage một cảnh báo SAST thuộc mã ứng dụng | Dev | Trưởng nhóm Dev | AppSec | Ops |
| Đánh giá, xác nhận mức rủi ro cao | AppSec | Phụ trách Security | Dev, Ops | Chủ sản phẩm |
| Sửa và kiểm thử hồi quy trong mã | Dev | Trưởng nhóm Dev | AppSec | Ops |
| Sửa cấu hình runtime, ingress, IaC | Ops | Trưởng nhóm Ops | Dev, AppSec | Chủ sản phẩm |
| Duy trì job, quyền quét, báo cáo trong CI/CD | Ops/Platform | Trưởng nhóm Platform | AppSec, Dev | Các nhóm dịch vụ |
| Phê duyệt chấp nhận rủi ro có thời hạn | Chủ sở hữu rủi ro | Chủ sở hữu rủi ro | AppSec, Dev, Ops | Các bên liên quan |
| Xác nhận bản sửa đã loại bỏ phát hiện | Chủ sở hữu bản sửa | Trưởng nhóm sở hữu | AppSec | Chủ sản phẩm |

Đối với phát hiện nghiêm trọng hoặc gây tranh cãi, AppSec cần tham gia kiểm tra lại trước khi đóng. Một người có thể kiêm nhiều vai trò trong đội nhỏ, nhưng **trách nhiệm và quyền phê duyệt vẫn phải được ghi rõ**.

## 3. Vòng đời xử lý một phát hiện

~~~mermaid
flowchart TD
    A["Scanner tạo kết quả"] --> B["Tập hợp, gắn tài sản và chống trùng"]
    B --> C["Dev / Security / Ops xác minh bằng chứng"]
    C --> D{"Kết luận?"}
    D -->|Cảnh báo sai| E["Ghi lý do, bằng chứng, phạm vi loại trừ"]
    D -->|Trùng lặp| F["Liên kết phát hiện gốc"]
    D -->|Lỗ hổng có thật| G["Đánh giá rủi ro, gán chủ sở hữu"]
    D -->|Chưa đủ dữ liệu| H["Thu thập thêm và quét lại"]
    H --> C
    G --> I{"Có thể sửa theo hạn?"}
    I -->|Có| J["Sửa mã / cấu hình và kiểm thử"]
    I -->|Chưa| K["Đề xuất giảm thiểu hoặc ngoại lệ có hạn"]
    K --> L["Chủ sở hữu rủi ro phê duyệt"]
    L --> J
    J --> M["Quét lại và xác minh kết quả"]
    M -->|Còn lỗi| J
    M -->|Đã hết lỗi| N["Đóng ticket, lưu bằng chứng"]
    E --> O["Đóng với lý do false positive"]
    F --> P["Theo dõi qua ticket gốc"]
~~~

**Bước 1 — Thu thập và chuẩn hóa.** Pipeline xuất báo cáo hoặc gửi kết quả đến hệ thống quản lý phát hiện. Mỗi mục cần liên kết tới tài sản, phiên bản, công cụ và người sở hữu. Gộp các bản báo lặp của cùng lỗi theo quy tắc, vị trí/đường đi và ngữ cảnh; không gộp hai lỗi chỉ vì cùng nhãn CWE.

**Bước 2 — Xác minh (triage).** Người được giao kiểm tra bằng chứng và phạm vi ảnh hưởng. Với SAST, lần theo đầu vào, vị trí nguy hiểm, cơ chế làm sạch dữ liệu và khả năng thực thi. Với DAST, xác nhận endpoint, quyền đăng nhập, phản hồi, tính lặp lại và môi trường. Nếu thiếu dữ liệu, trạng thái nên là *Needs information* thay vì vội đóng.

**Bước 3 — Xếp mức ưu tiên.** Điểm do scanner cung cấp là tín hiệu đầu vào. Cần xét thêm khả năng bị khai thác thực tế, yêu cầu xác thực, độ phơi lộ internet, độ nhạy dữ liệu, quyền đạt được và các kiểm soát hiện hành. Security cùng chủ hệ thống xác định ưu tiên cuối theo chính sách.

**Bước 4 — Giao việc.** Ticket phải có người chịu trách nhiệm, hạn xử lý, hướng sửa và tiêu chí hoàn thành. Nếu nguyên nhân nằm ở mã, Dev sở hữu; ở TLS/proxy/IaC, Ops sở hữu; nếu chưa rõ, AppSec điều phối để tránh chuyển ticket qua lại.

**Bước 5 — Khắc phục và kiểm thử.** Người sửa cập nhật mã/cấu hình, bổ sung kiểm thử hồi quy, review, rồi triển khai vào môi trường kiểm tra phù hợp. Một bản vá chỉ được coi là xong khi có bằng chứng kiểm chứng được.

**Bước 6 — Kiểm tra lại.** Chạy lại đúng quy tắc SAST hoặc phép thử DAST trên phiên bản đã sửa. Với trường hợp quan trọng, kiểm tra cả nguyên nhân gốc và hành vi liên quan để tránh chỉ làm scanner ngừng báo mà lỗi vẫn còn.

**Bước 7 — Đóng và theo dõi.** Đóng khi xác minh đã xử lý, hoặc ghi chính xác kết luận *false positive*, *duplicate*, *accepted risk*. Các ngoại lệ và biện pháp giảm thiểu tạm thời phải có hạn rà soát; khi hết hạn cần mở lại đánh giá.

Có thể dùng các trạng thái ticket như: **New → Triaging → Confirmed → In progress → Pending retest → Resolved**; các nhánh khác gồm **False positive**, **Duplicate**, **Needs information** và **Risk accepted (expires on …)**. Tên trạng thái có thể thay đổi theo hệ thống quản lý công việc nhưng ý nghĩa cần thống nhất.

### Mẫu thông tin trong ticket

~~~yaml
finding_id: SEC-142
source: Semgrep
test_type: SAST
service: checkout-api
reference: "commit abc123, src/orders.py:87"
suspected_issue: "Truy vấn SQL ghép chuỗi từ đầu vào"
severity_from_scanner: HIGH
validated_risk: "High - luồng có thể tới qua API"
state: Confirmed
owner: "Nhóm phát triển checkout-api"
due_date: "Theo SLA nội bộ"
evidence: "Liên kết báo cáo đã được hạn chế quyền truy cập"
fix_plan: "Thay truy vấn nối chuỗi bằng truy vấn có tham số"
retest: "Chạy lại quy tắc SAST và kiểm thử tích hợp"
~~~

Thông tin trong ví dụ là giả định. Ở hệ thống thực tế, ticket cần thêm liên kết tới bản sửa, bằng chứng tái kiểm tra và lịch sử quyết định; không sao chép dữ liệu nhạy cảm từ báo cáo vào nội dung công khai.

## 4. Phân công công việc qua ba tình huống thực tế

### Tình huống A — Semgrep phát hiện truy vấn SQL ghép chuỗi

Semgrep báo một đoạn mã Python lấy email do người dùng nhập rồi nối trực tiếp vào SQL. Dev kiểm tra điểm nhận dữ liệu, xác minh truy vấn thực sự được gọi từ API và đánh giá các lớp kiểm soát hiện có. AppSec hỗ trợ kết luận đây là nguy cơ SQL injection nếu đầu vào chưa được ràng buộc an toàn.

Ví dụ minh họa bản sửa do **Dev** thực hiện:

~~~python
# Trước: dữ liệu bên ngoài được nối vào câu SQL
query = "SELECT id FROM users WHERE email = '" + email + "'"

# Sau: truyền tham số riêng cho trình điều khiển cơ sở dữ liệu
cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
~~~

Dấu giữ chỗ và cú pháp tham số phụ thuộc driver cơ sở dữ liệu; ví dụ trên dùng kiểu dấu hỏi. Dev bổ sung kiểm thử để xác nhận đầu vào đặc biệt được xử lý như dữ liệu, không bị diễn giải thành SQL. AppSec rà lại hướng xử lý và kết quả quét. Ops bảo đảm phiên bản đã sửa được triển khai. **Không nên tắt quy tắc Semgrep chỉ vì đã nhận diện lỗi.**

Nếu CodeQL cũng báo cùng luồng từ đầu vào đến câu truy vấn, người triage liên kết hai kết quả vào **một nguyên nhân gốc** và giữ cả hai bằng chứng; tránh tạo hai công việc sửa độc lập.

### Tình huống B — ZAP phát hiện thiếu HTTP Strict Transport Security

ZAP quét ứng dụng HTTPS trên staging và báo một số phản hồi thiếu header **Strict-Transport-Security**. AppSec kiểm tra cảnh báo áp dụng đúng cho host, luồng HTTPS và phản hồi cụ thể, tránh kết luận từ một lần quan sát không đại diện. Ops xác định header đang do ingress hoặc reverse proxy quản lý và cập nhật cấu hình phù hợp. Dev tham gia nếu header được tạo ở lớp ứng dụng hoặc có điều hướng HTTP/HTTPS cần thay đổi.

Sau triển khai, Ops cung cấp endpoint và phiên bản cấu hình; AppSec chạy lại phép kiểm tra ZAP hoặc xác minh phản hồi tương ứng. Chỉ đóng ticket khi đúng host và đường đi đã trả về header mong muốn. Việc cấu hình HSTS cần xét toàn bộ các subdomain trước khi áp dụng tùy chọn mở rộng phạm vi.

### Tình huống C — Cảnh báo chỉ xuất hiện ở đường quản trị

CodeQL báo một đường dữ liệu có vẻ nguy hiểm trong chức năng quản trị. Dev cho biết API được bảo vệ bằng RBAC. Không thể lập tức kết luận *false positive* chỉ vì URL có chữ “admin”. Nhóm cần xác minh kiểm soát quyền ở **phía máy chủ**, tất cả đường gọi liên quan và khả năng bỏ qua kiểm tra. Nếu rủi ro vẫn tồn tại, Dev phải sửa; nếu có bằng chứng đầy đủ rằng đường đi không thể đạt đến điều kiện nguy hiểm, AppSec có thể đồng ý kết luận cảnh báo sai trong đúng phạm vi. Phạm vi/quy tắc loại trừ phải đủ hẹp để cảnh báo tương lai vẫn xuất hiện ở các đường mã khác.

## 5. Xử lý false positive, rủi ro được chấp nhận và phát hiện trùng lặp

| Kết luận | Bản chất | Việc cần làm | Ai quyết định? |
| --- | --- | --- | --- |
| **True positive** | Có hành vi nguy hiểm hoặc điều kiện lỗ hổng được xác nhận | Sửa, giảm thiểu và tái kiểm tra | Chủ sở hữu thành phần, tham vấn AppSec |
| **False positive** | Quy tắc cảnh báo nhưng bằng chứng chứng minh nguy cơ không tồn tại trong ngữ cảnh đang xét | Ghi phân tích, bằng chứng và giới hạn áp dụng; cân nhắc tinh chỉnh quy tắc | Dev/Ops đưa bằng chứng, AppSec xác nhận khi cần |
| **Duplicate** | Nhiều phát hiện cùng nguyên nhân gốc | Liên kết vào ticket gốc; bảo toàn các nguồn bằng chứng | Người triage |
| **Accepted risk** | Lỗ hổng có thật nhưng được phép hoãn xử lý theo quy trình | Ghi tác động, biện pháp bù trừ, người phê duyệt, hạn hết hiệu lực | Chủ sở hữu rủi ro có thẩm quyền |
| **Needs information** | Chưa đủ dữ liệu xác minh hoặc quét thiếu quyền/phạm vi | Bổ sung truy vết, log đã ẩn bí mật, quyền hoặc lần quét | Người triage phối hợp Dev/Sec/Ops |

Khi đề xuất **false positive**, hãy trả lời bốn câu hỏi:

1. Quy tắc dựa trên giả định nào (đầu vào không tin cậy, thiếu kiểm tra quyền, đường đi khả thi...)?
2. Bằng chứng nào phủ định giả định ấy **trên phiên bản và luồng đang xét**?
3. Ai đã review kết luận, và liệu thay đổi mã/cấu hình sau này có làm kết luận mất hiệu lực không?
4. Có thể điều chỉnh rule, baseline hoặc ghi suppression **với phạm vi nhỏ và lý do rõ** thay vì tắt kiểm tra cho toàn dự án không?

Đối với ngoại lệ, cần ghi người chịu trách nhiệm, điều kiện và ngày hết hạn. Ví dụ: chấp nhận trì hoãn một bản sửa trong hai tuần vì cần thay đổi giao thức giữa dịch vụ, đồng thời áp dụng giới hạn truy cập tạm thời và lên lịch kiểm tra lại. Không dùng nhãn “false positive” để che một lỗ hổng chưa thể sửa.

## 6. Đưa trách nhiệm vào CI/CD

Trong CI/CD, kết quả quét phải trở thành một phần của vòng phản hồi phát triển, đồng thời tránh gây gián đoạn vì lỗi cấu hình công cụ hoặc cảnh báo chưa được xác minh.

| Thời điểm | Phép quét phù hợp | Chủ trì và đầu ra |
| --- | --- | --- |
| Khi tạo hoặc cập nhật pull request | SAST nhanh, tập trung vào thay đổi mới | Dev xem phát hiện trong diff; Platform bảo đảm job và báo cáo hoạt động |
| Sau merge hoặc theo lịch | SAST đầy đủ với Semgrep/CodeQL tùy khả năng dự án | AppSec rà quy tắc/độ phủ; Dev nhận các phát hiện hợp lệ |
| Sau triển khai staging | ZAP với URL, phiên đăng nhập và giới hạn kiểm thử được phê duyệt | Ops chuẩn bị môi trường; AppSec vận hành/chỉ đạo triage; Dev xử lý lỗi ứng dụng |
| Trước phát hành | Tổng hợp phát hiện còn mở, ngoại lệ có hạn, tình trạng kiểm tra lại | Chủ sở hữu bản phát hành và rủi ro quyết định theo chính sách |

Ví dụ luồng kiểm soát:

~~~mermaid
flowchart LR
    PR["Pull request"] --> SAST["Semgrep / CodeQL"]
    SAST --> TRIAGE["Triage cảnh báo mới"]
    TRIAGE --> GATE{"Đạt chính sách phát hành?"}
    GATE -->|Có| STAGING["Triển khai staging"]
    GATE -->|Chưa| FIX["Dev khắc phục hoặc trình ngoại lệ"]
    FIX --> SAST
    STAGING --> ZAP["ZAP theo phạm vi cho phép"]
    ZAP --> VERIFY["AppSec + Dev/Ops xác minh"]
    VERIFY --> RELEASE["Đánh giá trước phát hành"]
~~~

Các nguyên tắc thực thi:

- **Chặn theo tiêu chí được thỏa thuận:** ví dụ chặn PR có phát hiện **mới, đã xác nhận** ở mức Critical/High trên đường chạy quan trọng. Chính sách cụ thể có thể yêu cầu xử lý cảnh báo chưa xác minh tùy mức rủi ro; không có ngưỡng chung cho mọi tổ chức.
- **Phân biệt “scan failed” với “scan found issues”:** job lỗi vì thiếu quyền, timeout hoặc không kết nối được ZAP không có nghĩa là không tìm thấy lỗ hổng. Phải báo tình trạng độ phủ và xử lý lỗi công cụ riêng.
- **Giữ baseline có kiểm soát:** phát hiện cũ đã được phân công và có kế hoạch có thể được theo dõi riêng để tránh làm lu mờ phát hiện mới; baseline không phải quyền miễn xử lý vĩnh viễn.
- **Bảo vệ môi trường quét DAST:** cấp tài khoản thử nghiệm ít quyền nhất nhưng đủ để bao phủ chức năng, cô lập dữ liệu, cấu hình giới hạn tốc độ, xác định rõ URL/endpoint ngoài phạm vi và tránh tác vụ gây tác động dữ liệu thật.
- **Giới hạn quyền và thời hạn lưu báo cáo:** báo cáo có thể lộ cấu trúc mã, đường dẫn nội bộ hoặc thông tin phiên; dùng kho artifact có kiểm soát, ẩn bí mật trong log và chỉ gửi liên kết được phân quyền.
- **Gắn trách nhiệm vận hành rõ ràng:** Platform bảo đảm pipeline chạy và truyền kết quả; AppSec bảo đảm rule/chính sách có giá trị; Dev/Ops bảo đảm phát hiện hợp lệ được khắc phục tại nơi sở hữu.

### Thời hạn và chuyển cấp

Tổ chức nên công bố thời hạn **triage** và **khắc phục** riêng, phân biệt theo mức độ và môi trường. Bảng dưới đây **chỉ là ví dụ về chính sách nội bộ**, không phải SLA mặc định của Semgrep, CodeQL, ZAP hay chuẩn bắt buộc:

| Ưu tiên đã xác minh | Thời hạn triage ví dụ | Thời hạn khắc phục ví dụ |
| --- | --- | --- |
| Critical | Trong 4 giờ làm việc | Trong 72 giờ |
| High | Trong 1 ngày làm việc | Trong 14 ngày |
| Medium | Trong 5 ngày làm việc | Trong 30 ngày |
| Low | Trong 10 ngày làm việc | Theo kế hoạch bảo trì |

Khi phát hiện đã có dấu hiệu **bị khai thác thực tế, lộ bí mật hoặc ảnh hưởng hệ thống production**, nhóm phải chuyển ngay sang quy trình ứng cứu sự cố phù hợp, bảo toàn bằng chứng và phối hợp người phụ trách sự cố. Không chờ hết SLA xử lý ticket thông thường.

## 7. Đo lường hiệu quả bằng kết quả khắc phục

Không nên dùng “tổng số cảnh báo quét” làm thước đo thành công duy nhất. Một nhóm có thể giảm số lượng cảnh báo bằng cách thu hẹp phạm vi quét hoặc tắt rule, trong khi rủi ro thực tế tăng lên.

Các số liệu hữu ích gồm:

- **Thời gian triage:** từ lúc có phát hiện đến khi có kết luận và chủ sở hữu.
- **MTTR theo mức rủi ro:** thời gian từ lúc xác nhận đến khi bản sửa được tái kiểm tra đạt.
- **Tỷ lệ phát hiện quá hạn:** số lượng và tuổi của lỗ hổng đã xác nhận chưa được xử lý.
- **Tỷ lệ mở lại sau khắc phục:** phát hiện tái xuất hiện hoặc kiểm tra lại không đạt, giúp cải thiện chất lượng sửa lỗi.
- **Tỷ lệ false positive và nguyên nhân:** phát hiện rule quá rộng, thiếu thông tin cấu hình hoặc phiên quét không phù hợp.
- **Độ phủ thực tế:** tỷ lệ repository được quét SAST, đường chức năng/phiên đăng nhập được DAST tiếp cận, và tỷ lệ job chạy thành công.
- **Ngoại lệ sắp hết hạn hoặc đã hết hạn:** bảo đảm rủi ro được rà lại thay vì bị quên.

Số liệu cần được nhóm xem định kỳ để cải tiến quy tắc, đào tạo Dev, cấu hình DAST và ưu tiên nợ bảo mật. Khi phân tích xu hướng, chú ý thay đổi về phạm vi, công cụ và số lần quét để tránh so sánh sai.

## 8. Bài thực hành phân công trách nhiệm

Giả sử pipeline cho dịch vụ đặt hàng đưa ra ba kết quả:

1. **CodeQL** báo luồng dữ liệu không tin cậy đi đến câu truy vấn dữ liệu tại một API có thể truy cập.
2. **ZAP** báo thiếu header bảo mật trên một số phản hồi HTTPS trong staging, trong khi cấu hình phản hồi do ingress quản lý.
3. **Semgrep** báo một đoạn mã cũ đã được loại khỏi đường chạy ở bản phát hành hiện tại, nhưng thông tin về luồng thực thi chưa được cung cấp.

Hãy xác định người triage, người sửa hoặc cung cấp chứng cứ, cách xác minh lại và trạng thái hợp lý.

| Phát hiện | Cách xử lý đề xuất |
| --- | --- |
| 1. CodeQL: nguy cơ từ luồng dữ liệu | Dev truy vết và sửa mã, AppSec xác nhận mức rủi ro; chạy lại CodeQL và kiểm thử hồi quy |
| 2. ZAP: header ở ingress | AppSec xác minh endpoint/ảnh hưởng; Ops sửa cấu hình và triển khai; kiểm tra phản hồi, chạy lại phép thử ZAP |
| 3. Semgrep: mã được cho là không chạy | Dev cung cấp bằng chứng về khả năng truy cập; AppSec xác minh trước khi kết luận *false positive*; giữ *Needs information* nếu chưa đủ dữ liệu |

Trong cả ba tình huống, **người nhận cảnh báo không nhất thiết là người sửa**, nhưng mỗi phát hiện phải có chủ sở hữu kỹ thuật, người ra quyết định về rủi ro và cách chứng minh kết quả cuối cùng.

## 9. Danh sách kiểm tra trước khi đóng một phát hiện

- [ ] Có tài sản, phiên bản, công cụ, vị trí mã hoặc endpoint và bằng chứng phù hợp.
- [ ] Đã xác minh mức độ thực tế và ghi rõ chủ sở hữu xử lý.
- [ ] Nếu là lỗ hổng có thật, đã sửa nguyên nhân gốc hoặc có ngoại lệ được phê duyệt, có thời hạn.
- [ ] Nếu là cảnh báo sai, đã ghi lý do, bằng chứng và phạm vi áp dụng; không bỏ qua tùy tiện.
- [ ] Đã chạy lại phép quét/kiểm thử phù hợp trên phiên bản đã sửa và lưu bằng chứng đạt.
- [ ] Nếu kết quả ảnh hưởng CI/CD, đã cập nhật baseline, rule hoặc chính sách theo quy trình được duyệt.
- [ ] Không có bí mật hoặc dữ liệu nhạy cảm bị lộ trong ticket, log và báo cáo được chia sẻ.

**Ghi nhớ:** Dev chịu trách nhiệm sửa hành vi ứng dụng; Security chịu trách nhiệm hướng dẫn và xác minh rủi ro; Ops chịu trách nhiệm môi trường, cấu hình và vận hành phép quét. Quy trình chỉ khép kín khi kết quả đã được phân công, xử lý và kiểm chứng.
