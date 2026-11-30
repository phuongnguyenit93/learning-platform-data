# Privacy policy và standard nội bộ

> **Chương:** Quản trị chính sách  
> **Phạm vi module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trên toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích và giảm thu thập đến thông báo minh bạch, quyền của chủ thể dữ liệu, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư. Bài học tập trung vào **cách thiết lập, phân cấp, thực thi và duy trì chính sách cùng tiêu chuẩn nội bộ** để các nguyên tắc quyền riêng tư trở thành hành vi vận hành có thể kiểm chứng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **privacy policy nội bộ**, **standard nội bộ**, **procedure/runbook**, **guideline**, **control**, **bằng chứng** và **privacy notice hướng tới cá nhân**.
2. Giải thích mối quan hệ giữa quy định pháp luật áp dụng, cam kết/hợp đồng phù hợp, chính sách quản trị và các yêu cầu kỹ thuật/điều hành có thể đo lường.
3. Thiết kế cấu trúc tài liệu có **mục tiêu, phạm vi, định nghĩa, yêu cầu, owner, ngoại lệ, phê duyệt, phiên bản, thời điểm hiệu lực và điều kiện rà soát**.
4. Chuyển những nguyên tắc như **giới hạn mục đích, tối thiểu hóa, minh bạch, kiểm soát chia sẻ, lưu giữ và thực hiện quyền** thành standard có tiêu chí nghiệm thu.
5. Xây dựng liên kết **policy → standard → control → procedure → test → evidence → risk/exception**, tránh tình trạng quy định có trên giấy nhưng hệ thống chạy khác.
6. Phân công trách nhiệm xây dựng, phê duyệt, phổ biến, giám sát, xử lý sai lệch và cập nhật tài liệu qua vòng đời sản phẩm.
7. Đánh giá một trường hợp lệch chuẩn, quyết định **khắc phục, chặn phát hành hoặc xin ngoại lệ có giới hạn** khi được phép; không dùng ngoại lệ để bỏ qua nghĩa vụ bắt buộc.

## 1. Tình huống mở đầu: chính sách nói ít dữ liệu, hệ thống lại gửi tất cả

Một nền tảng học trực tuyến công bố với người học rằng thông tin được xử lý để tạo tài khoản, lưu tiến độ và cải thiện nội dung khóa học. Trong nội bộ, tài liệu có câu:

> “Chúng ta luôn bảo vệ quyền riêng tư và chỉ thu thập dữ liệu cần thiết.”

Trong khi đó, hệ thống thực tế:

- Producer gửi toàn bộ hồ sơ gồm email, số điện thoại, ID thiết bị và trạng thái bài học vào event broker.
- Một consumer chỉ cần mã tài khoản và trạng thái bài nhưng vẫn nhận cả payload.
- Đội phân tích có quyền xuất lịch sử chi tiết của mọi người học.
- Dữ liệu trong warehouse và bản CSV chưa có tiêu chí lưu rõ ràng.
- Nút “Ngừng gợi ý cá nhân hóa” chỉ ẩn kết quả trên giao diện, không làm thay đổi pipeline.
- Nhóm hỗ trợ chưa có quy trình đối soát dữ liệu ở nhà cung cấp khi nhận yêu cầu thực hiện quyền.

Không thể khắc phục tất cả bằng việc viết chính sách hay hơn. Nhưng nếu tổ chức **không có chuẩn vận hành cụ thể**, từng nhóm cũng không biết phải thiết kế và kiểm thử theo yêu cầu nào.

Ví dụ:

> **Policy:** “Dữ liệu cá nhân phải được giới hạn ở mức phù hợp và cần thiết cho mục đích xử lý được xác định.”  
> **Standard:** “Mỗi event chứa dữ liệu cá nhân phải có mục đích, danh sách trường được phê duyệt, owner và thời hạn/tiêu chí lưu; producer không gửi trường ngoài allowlist của event contract.”  
> **Procedure:** “Khi tạo event mới, engineering điền bảng ánh xạ mục đích, tạo contract test, xin thẩm định và chạy test trước khi triển khai.”  
> **Evidence:** “Schema version, kết quả thử payload và quyết định review cho đúng bản phát hành.”

Mỗi lớp có vai trò khác nhau. **Chính sách xác định điều tổ chức cam kết và yêu cầu. Standard làm rõ mức tối thiểu có thể kiểm tra. Quy trình chỉ ra cách thực hiện. Bằng chứng cho biết hệ thống đã làm gì.**

## 2. Privacy policy nội bộ là gì?

**Privacy policy nội bộ** là một tài liệu quản trị do tổ chức ban hành để xác lập mục tiêu, nguyên tắc, yêu cầu và trách nhiệm đối với hoạt động xử lý dữ liệu cá nhân trong phạm vi tổ chức.

Nó trả lời các câu hỏi:

- Tổ chức chấp nhận những nguyên tắc xử lý nào và giới hạn nào là bắt buộc?
- Bộ phận nào phải xác định mục đích, điều kiện xử lý và dữ liệu cần thiết?
- Quyền riêng tư phải được tích hợp vào thiết kế, mua sắm, phát triển, vận hành và ngừng dịch vụ ra sao?
- Những loại rủi ro nào cần đánh giá, chuyển tuyến và phê duyệt?
- Những thay đổi nào không được phát hành trước khi được xác minh?
- Ai phải theo dõi, chứng minh, xử lý ngoại lệ và cải tiến?

Chính sách **không phải** một bản mô tả mọi API, cũng không thay thế việc thẩm định pháp luật cụ thể. Một policy tốt đủ rõ để định hướng thiết kế nhưng không nhồi tất cả tham số triển khai của từng hệ thống.

### 2.1. Từ “privacy policy” có thể gây nhầm lẫn

Trên nhiều website, **“Privacy Policy”** là tên gọi của trang công khai mô tả cách tổ chức xử lý dữ liệu người dùng. Trong bài này cần phân biệt:

| Tài liệu | Đối tượng đọc chính | Mục đích |
| --- | --- | --- |
| **Privacy policy nội bộ** | Nhân viên, người quản lý, bên được yêu cầu tuân thủ nội bộ | Xác lập yêu cầu, trách nhiệm và nguyên tắc quản trị |
| **Privacy notice / thông báo quyền riêng tư** | Người có dữ liệu: khách hàng, người học, nhân viên hoặc đối tượng phù hợp | Giúp cá nhân biết hoạt động xử lý, mục đích, bên nhận, vòng đời, quyền và thông tin cần thiết |
| **Data protection standard** | Nhóm triển khai, vận hành, kiểm soát và đánh giá | Cụ thể hóa yêu cầu bắt buộc và tiêu chí đo/kiểm thử |
| **Procedure/runbook** | Người thực hiện một tác vụ | Hướng dẫn từng bước để đạt yêu cầu |
| **Guideline** | Nhân sự cần thực hành tốt | Khuyến nghị hoặc ví dụ khi có nhiều cách phù hợp |

Tên tài liệu **không tự quyết định giá trị pháp lý**. Một tổ chức có thể gọi trang công khai là “Chính sách quyền riêng tư”; điều quan trọng là phân biệt rõ nội dung dành cho người có dữ liệu với quy tắc vận hành nội bộ.

### 2.2. Policy nội bộ và notice bên ngoài phải nhất quán

Ví dụ notice nói “người học có thể cập nhật lựa chọn gợi ý”, nhưng standard nội bộ không yêu cầu consumer phải đọc trạng thái lựa chọn. Kết quả là người dùng nhìn thấy một lời hứa mà hệ thống không bảo đảm.

Không nên chỉ sửa notice để hợp thức hóa luồng dữ liệu chưa được đánh giá. Cần:

1. Xác minh **dữ liệu và mục đích thực tế**.
2. Xác định các nghĩa vụ/điều kiện theo luật và hợp đồng áp dụng.
3. Thiết kế hoặc thay đổi kiểm soát hệ thống, khi cần.
4. Đối chiếu thông báo với hành vi thật.
5. Kiểm thử và ghi nhận bằng chứng, cập nhật các tài liệu liên quan.

## 3. Phân tầng tài liệu: từ yêu cầu đến triển khai

Một mô hình tổ chức tài liệu có thể gồm nhiều lớp. Cấu trúc sau là **một mô hình quản trị tham khảo**, không phải cấu trúc bắt buộc cho mọi doanh nghiệp.

~~~~mermaid
flowchart TD
    L[Luật / yêu cầu áp dụng / nghĩa vụ hợp đồng]
    L --> P[Privacy Policy nội bộ]
    P --> S[Standards bắt buộc theo lĩnh vực]
    S --> C[Technical & operational controls]
    S --> PR[Procedures / runbooks]
    PR --> C
    C --> T[Tests / monitoring / review]
    T --> E[Evidence / findings / exceptions]
    E --> G[Governance: owner, duyệt, cải tiến]
    G --> P
    G --> S
~~~~

### 3.1. Phân biệt theo tính chất bắt buộc

| Loại tài liệu | Trả lời | Ví dụ |
| --- | --- | --- |
| **Policy** | Điều gì phải được bảo đảm và vì sao? | “Mọi hoạt động xử lý dữ liệu cá nhân phải có mục đích cụ thể và trách nhiệm được xác định.” |
| **Standard** | Yêu cầu bắt buộc nào phải đạt? | “Mỗi mục đích mới phải có record về nguồn dữ liệu, người nhận, cơ sở/điều kiện được thẩm định và owner trước khi bật xử lý.” |
| **Procedure** | Thực hiện theo bước nào? | “Tạo processing record, cập nhật data map, thực hiện review, đính bằng chứng, yêu cầu phê duyệt release.” |
| **Guideline** | Có những cách triển khai tốt nào? | “Ưu tiên sơ đồ data flow đơn giản cho buổi review đầu.” |
| **Control** | Biện pháp đang làm gì? | “Gateway chặn trường không nằm trong event allowlist.” |
| **Test/evidence** | Làm sao biết control có hiệu lực? | “Contract test và network trace được xác minh cho bản build X.” |
| **Exception** | Trong phạm vi nào có sai lệch được xem xét hợp lệ? | “Ngoại lệ tạm thời có owner, điều kiện, biện pháp bù và điểm hết hiệu lực.” |

Không nên viết toàn bộ chi tiết vào policy tổng quát rồi khiến mỗi thay đổi cấu hình nhỏ đều phải xin ký lại ở cấp cao. Ngược lại, không nên chỉ có guideline **“nên xem xét”** trong khi yêu cầu quan trọng cần áp dụng bắt buộc.

### 3.2. Thứ bậc và xung đột

Một policy nội bộ không được tạo ấn tượng rằng tổ chức có thể **tự hạ yêu cầu pháp luật**. Khi các quy định, điều kiện hợp đồng, vai trò xử lý hoặc khu vực pháp lý khác nhau:

- Xác định **nghĩa vụ nào thực sự áp dụng** cho hoạt động và tổ chức.
- Tránh quy tắc đơn giản hóa sai như “mọi dữ liệu xóa sau đúng X ngày” nếu nghĩa vụ giữ dữ liệu hoặc trường hợp quyền khác nhau.
- Khi có xung đột hoặc nghi vấn, chuyển Privacy/Legal cùng owner nghiệp vụ để thẩm định.
- Ghi rõ phạm vi vùng, nhóm dữ liệu, vai trò và phiên bản chính sách phù hợp.

Không được tự khẳng định rằng “áp dụng điều nghiêm ngặt nhất” sẽ luôn giải quyết được mọi xung đột: có thể có nghĩa vụ khác nhau về lưu giữ, cung cấp, chuyển dữ liệu hoặc xác minh.

## 4. Thành phần của một privacy policy nội bộ tốt

### 4.1. Cấu trúc đề xuất

1. **Tên, mục đích và lý do ban hành:** vấn đề và kết quả quản trị cần đạt.
2. **Phạm vi áp dụng:** tổ chức, đơn vị, nhân sự, hệ thống, dữ liệu và bên liên quan.
3. **Định nghĩa:** dữ liệu cá nhân, chủ thể dữ liệu, hoạt động xử lý, mục đích, bên nhận, vai trò của các bên theo bối cảnh.
4. **Nguyên tắc và yêu cầu chủ đạo:** mục đích, dữ liệu tối thiểu, bảo vệ thiết kế/mặc định, minh bạch, quyền, chia sẻ, lưu giữ, trách nhiệm giải trình.
5. **Quản lý rủi ro:** khi nào phải đánh giá, xử lý, chuyển tuyến hoặc chặn phát hành.
6. **Vai trò, trách nhiệm và thẩm quyền:** owner, người duyệt, nhóm thực hiện, nơi nhận báo cáo.
7. **Liên kết tới standards và procedures:** không nhúng tất cả thao tác kỹ thuật vào policy.
8. **Ngoại lệ và sai lệch:** quy trình thẩm định, giới hạn và những điều không thể miễn.
9. **Kiểm tra, báo cáo và hậu quả khi không đáp ứng:** cách phát hiện và khắc phục.
10. **Phiên bản, phê duyệt, hiệu lực và rà soát:** nguồn chính thức để tránh bản cũ.

### 4.2. Những câu nên rõ về trách nhiệm

**Quá chung:**

> “Mọi nhân viên phải nâng cao nhận thức và tuân thủ quyền riêng tư.”

**Tốt hơn ở mức policy:**

> “Đơn vị sở hữu hoạt động xử lý chịu trách nhiệm xác định mục đích, loại dữ liệu, người nhận và phương án quản trị vòng đời trước khi yêu cầu triển khai. Các nhóm triển khai phải thực hiện những standard áp dụng và lưu bằng chứng theo phạm vi được phê duyệt.”

**Tốt hơn ở mức standard:**

> “Trước khi bật event mới chứa dữ liệu có thể liên kết cá nhân, owner phải có purpose ID, schema được duyệt, data map cập nhật, owner consumer và kết quả contract test cho trường dữ liệu được phép.”

Policy nên chỉ ra **trách nhiệm và điều bắt buộc**; standard phải đủ cụ thể để kiểm chứng.

## 5. Viết standard có thể đo, kiểm tra và duy trì

Một standard nội bộ tốt chuyển “điều đúng” thành “hành vi nào cần tồn tại trên hệ thống hoặc quy trình”.

### 5.1. Công thức viết một yêu cầu

> **[Chủ thể chịu trách nhiệm] PHẢI [hành động/kiểm soát] đối với [đối tượng và phạm vi] [tại thời điểm/sự kiện], để [mục tiêu], và cung cấp [bằng chứng có thể kiểm chứng].**

Ví dụ:

> “Đội vận hành event broker phải xác định owner, mục đích và chính sách lưu giữ được thẩm định cho từng topic chứa dữ liệu cá nhân trước khi topic nhận dữ liệu từ môi trường thật; thay đổi retention phải được kiểm tra theo quy trình quản trị thay đổi.”

### 5.2. Dùng từ chuẩn tắc nhất quán

| Cách viết | Ý nghĩa quản trị có thể quy ước | Điều cần tránh |
| --- | --- | --- |
| **PHẢI** | Yêu cầu bắt buộc khi thuộc phạm vi | Dùng cho một mong muốn chưa thể kiểm thử |
| **KHÔNG ĐƯỢC** | Hành vi bị cấm trong phạm vi xác định | Đưa ra lệnh cấm quá rộng, mâu thuẫn với nghĩa vụ được phép/đòi hỏi |
| **NÊN** | Khuyến nghị mạnh khi có lý do và khả năng lựa chọn | Nhầm thành điều kiện compliance bắt buộc nếu chưa được quy định |
| **CÓ THỂ** | Phương án tùy chọn được cho phép trong điều kiện cụ thể | Dùng thay cho một nghĩa vụ thực sự phải thực hiện |

Tổ chức có thể quy ước thuật ngữ chuẩn tắc riêng và định nghĩa rõ trong phần đầu standard. Việc dùng chữ in hoa chỉ là **quy ước soạn thảo**, không tự biến văn bản thành một nghĩa vụ pháp lý bên ngoài.

### 5.3. So sánh phát biểu khó kiểm chứng và phát biểu kiểm chứng được

| Phát biểu chưa tốt | Điểm yếu | Standard minh họa rõ hơn |
| --- | --- | --- |
| “Hệ thống phải an toàn và riêng tư.” | Không có scope hay tiêu chí | “API cung cấp dữ liệu cá nhân phải kiểm tra quyền trên chủ thể và tenant ở phía server; negative tests phải chứng minh không truy cập chéo.” |
| “Chúng tôi chỉ lấy dữ liệu cần thiết.” | Không định nghĩa cách xác minh | “Mỗi trường trong event có purpose mapping; producer gửi theo allowlist contract và review khi thêm trường.” |
| “Dữ liệu sẽ sớm được xóa.” | Không có căn cứ và mốc | “Từng nhóm dữ liệu có thời hạn hoặc tiêu chí lưu được phê duyệt; job lifecycle và kết quả đối soát phải được giám sát.” |
| “Người học có đầy đủ quyền.” | Thiếu điều kiện và cách thực hiện | “Kênh tiếp nhận quyền được công bố và quy trình xác minh, phân loại, điều phối, theo dõi và phản hồi được kiểm thử theo quyền áp dụng.” |
| “Không chia sẻ thông tin ra ngoài.” | Có thể sai với vendor/hạ tầng | “Các bên nhận phải được ghi trong danh mục, rà soát vai trò/mục đích, hợp đồng và payload trước khi kích hoạt.” |
| “Mô hình AI phải công bằng.” | Không xác định tác động hay cách đánh giá | “Model có dữ liệu cá nhân phải có mục đích, giới hạn sử dụng, model/data card và đánh giá rủi ro theo mức tác động trước khi dùng output.” |

### 5.4. Tránh cố định tham số thiếu cơ sở

Đừng điền “lưu tối đa 30 ngày” hoặc “mọi yêu cầu quyền phải giải quyết trong 48 giờ” khi chưa xác định khung pháp lý, dữ liệu và quy trình áp dụng. Standard có thể yêu cầu **phải xác định thời hạn/tiêu chí có căn cứ**, triển khai và kiểm tra nó; con số riêng của từng hệ thống nằm trong **data retention schedule** được thẩm định.

Ngược lại, nếu tổ chức đã xác định một ngưỡng kỹ thuật đúng cho một trường hợp cụ thể, standard có thể ghi hoặc liên kết đến cấu hình với **owner, phạm vi và cơ chế thay đổi**.

## 6. Phạm vi chính sách theo vòng đời dữ liệu

Một policy bao trùm quyền riêng tư không nên chỉ nói đến mã hóa và truy cập. Nó cần dẫn tới standards theo các khâu dữ liệu.

| Khâu | Yêu cầu chính sách ở mức cao | Standard và kiểm soát có thể xây dựng |
| --- | --- | --- |
| **Xác định mục đích** | Mỗi hoạt động xử lý phải có mục đích phù hợp được xác định | Purpose register, review mục đích mới, cấm dùng lại trái phạm vi |
| **Thu thập** | Không thu vượt dữ liệu phù hợp/cần thiết | Data schema, allowlist, kiểm tra SDK và event payload |
| **Sử dụng/suy luận** | Chỉ sử dụng trong mục đích và điều kiện được phép | Purpose-scoped access, model governance, giới hạn output |
| **Minh bạch** | Cá nhân nhận thông tin đúng, dễ hiểu, vào thời điểm phù hợp | Notice review, đối chiếu UI với luồng dữ liệu thực |
| **Lựa chọn/đồng ý** | Khi có quyền lựa chọn hoặc điều kiện đồng ý, hệ thống phải thực thi đúng | Consent/purpose state, test thay đổi và retry |
| **Chia sẻ** | Bên nhận, vai trò và mục đích phải được kiểm soát | Vendor register, hợp đồng, payload test, subprocessor review |
| **Truy cập** | Chỉ người và dịch vụ có nhiệm vụ được phép truy cập | RBAC/ABAC, tenant isolation, negative tests |
| **Lưu giữ** | Dữ liệu không được giữ ngoài tiêu chí được xác định phù hợp | Retention schedule, TTL/lifecycle jobs, kiểm toán |
| **Thực hiện quyền** | Tiếp nhận và xử lý yêu cầu cá nhân theo điều kiện áp dụng | Workflow xác minh, scope, DSAR E2E, phản hồi |
| **Xóa/hạn chế** | Kết thúc hoặc giới hạn xử lý đúng phạm vi và ngoại lệ | Deletion orchestration, tombstone, replay/restore tests |
| **Thay đổi/kết thúc hệ thống** | Rà soát tác động và xử lý dữ liệu khi đổi/ngừng dịch vụ | Privacy release gate, vendor exit, backup restore plan |

### 6.1. Policy phải bao phủ cả dữ liệu không nhìn thấy trên UI

Một người học có thể chỉ nhìn thấy email và tiến độ nhưng hệ thống còn có:

- Event trong queue và dead-letter queue.
- Cache, replica, search index.
- Warehouse, BI, tệp xuất CSV/XLSX/PDF.
- Log, hệ thống giám sát và crash reporting.
- Feature store, output mô hình, embedding hoặc bảng suy luận.
- Backup, snapshot và bản ở nhà cung cấp.

Standard nội bộ cần **buộc hệ thống có inventory và owner** cho những điểm này. Không nên suy rằng “không còn dòng ở bảng tài khoản” đồng nghĩa dữ liệu đã kết thúc toàn bộ vòng đời.

### 6.2. Dữ liệu cá nhân không chỉ là trường họ tên

IP, ID thiết bị, mã người học, lịch hành vi, dữ liệu quan sát và điểm suy luận có thể liên quan tới cá nhân khi có khả năng định danh/liên kết. Thay email bằng mã định danh không tự làm dữ liệu ẩn danh.

Định nghĩa và tiêu chí phân loại trong policy nên **phù hợp khung pháp luật áp dụng**, được dùng nhất quán trong inventory và tiêu chí xây dựng chuẩn.

## 7. Standard về mục đích, nguồn dữ liệu và điều kiện xử lý

### 7.1. Từ purpose statement tới processing record

Một hoạt động nên có bản ghi tối thiểu:

| Trường | Câu hỏi |
| --- | --- |
| **Purpose ID và mô tả** | Tính năng hoặc mục đích cụ thể nào cần dữ liệu? |
| **Data subject group** | Dữ liệu liên quan đến những ai? |
| **Data categories** | Dữ liệu cung cấp, quan sát, dẫn xuất hoặc nhận từ bên khác? |
| **Source và hệ thống** | Từ form, API, SDK, vendor, queue hay nguồn nào? |
| **Processing operations** | Thu, lưu, đối chiếu, suy luận, chia sẻ, xóa ra sao? |
| **Legal review** | Cơ sở/điều kiện và những yêu cầu nào đã được thẩm định theo phạm vi áp dụng? |
| **Recipients** | Ai có quyền xem hoặc nhận dữ liệu? |
| **Retention** | Thời hạn hoặc tiêu chí được xác định cho từng bản cần quản lý? |
| **Rights handling** | Yêu cầu sửa/xóa/truy cập được xử lý ở đâu? |
| **Owner và thay đổi** | Ai chịu trách nhiệm và khi nào review lại? |

### 7.2. Không dùng một cơ sở xử lý chung cho mọi mục đích

Cùng địa chỉ email có thể phục vụ:

1. Tạo và quản lý tài khoản.
2. Gửi thông báo cần thiết về khóa học.
3. Gửi quảng bá sản phẩm mới.
4. Phân tích tương tác trong chiến dịch.

Những hoạt động này có thể cần đánh giá khác nhau về điều kiện, thông báo, lựa chọn và quyền. Một standard tốt yêu cầu **review theo từng mục đích**, thay vì copy một giá trị “consent” hoặc “legitimate business need” vào mọi dòng.

Các thuật ngữ cơ sở pháp lý phải được dùng đúng **hệ thống luật áp dụng**. Không tự áp các căn cứ của GDPR cho tất cả quốc gia.

### 7.3. Một tiêu chí nghiệm thu ví dụ

> “Một consumer mới chỉ được nhận trường dữ liệu cá nhân khi purpose register đã xác định mục đích và người nhận, tiêu chí cần thiết được ghi nhận, đánh giá pháp lý liên quan hoàn tất và data contract phản ánh đúng các trường được phép.”

Nếu phần review chưa hoàn tất, trạng thái phải là **pending/blocked**, không đặt “approved” để qua pipeline.

## 8. Standard về minh bạch, lựa chọn và quyền

### 8.1. Thông báo và lời hứa vận hành phải khớp

Ví dụ thông báo nói:

> “Bạn có thể tắt gợi ý cá nhân hóa trong Cài đặt.”

Standard nên quy định nhóm chịu trách nhiệm phải:

- Kiểm tra trạng thái thay đổi tại nguồn có thẩm quyền.
- Xác định producer, consumer, SDK, batch job, vendor chịu ảnh hưởng.
- Kiểm thử hiệu lực của thao tác trong phạm vi được thông báo, kể cả offline/reconnect hoặc retry.
- Phân biệt hoạt động tắt với những hoạt động khác vẫn được phép nếu có.
- Giữ nội dung notice và hướng dẫn UI nhất quán với hệ thống thật.

**Không nên hứa “tắt toàn bộ theo dõi”** nếu chức năng chỉ dừng một mục đích cụ thể.

### 8.2. Quy trình quyền của chủ thể dữ liệu

Ở mức policy, tổ chức xác lập trách nhiệm **tiếp nhận, xác minh, đánh giá, thực thi và phản hồi** theo quyền và điều kiện áp dụng.

Ở mức standard, có thể yêu cầu:

1. Kênh tiếp nhận được công bố và vận hành thực tế.
2. Xác minh cá nhân hoặc đại diện **tương xứng**, không thu giấy tờ quá mức.
3. Phân loại yêu cầu bằng ngôn ngữ tự nhiên, không bắt người dùng viện dẫn đúng điều luật.
4. Xác định phạm vi, ngoại lệ và **thời hạn theo quy tắc pháp lý được thẩm định**, không hardcode một hạn chung.
5. Điều phối dữ liệu qua source DB, cache, warehouse, log, bản sao và vendor liên quan.
6. Không tuyên bố hoàn tất khi lệnh chỉ mới được gửi hoặc xếp hàng.
7. Phản hồi minh bạch, bảo vệ dữ liệu trong tệp cung cấp và hồ sơ bằng chứng.
8. Theo dõi lỗi, tác vụ chờ, xử lý đến muộn và quyền truy cập vào từng case.

**Một API trả HTTP 200 không tự là bằng chứng một quyền đã được thực hiện đầy đủ.**

### 8.3. Độ tiếp cận của thông báo

Standard có thể buộc sản phẩm kiểm tra việc hiển thị thông báo trên điện thoại, hỗ trợ công nghệ trợ năng phù hợp, ngôn ngữ dễ hiểu và đường tới kênh thực hiện quyền. Các yêu cầu tiếp cận cụ thể phải xác định chuẩn/phiên bản và mức áp dụng, không tự tuyên bố đạt chuẩn chỉ vì đã có heading và link.

## 9. Standard về chia sẻ, vendor, lưu giữ và kết thúc vòng đời

### 9.1. Vendor và subprocessor

Trước khi bật một SDK hoặc dịch vụ bên ngoài có xử lý dữ liệu cá nhân, standard nên yêu cầu:

- Định danh tổ chức, vai trò xử lý và mục đích thực tế.
- Kiểm tra payload và các metadata tự động gửi.
- Đánh giá điều kiện hợp đồng, quyền kiểm soát, sử dụng tiếp và nhà thầu phụ khi liên quan.
- Xác định nơi lưu/chuyển dữ liệu, điều kiện pháp lý phù hợp.
- Quy trình hỗ trợ quyền, xóa/giới hạn, sự cố và ngừng hợp đồng.
- Bằng chứng từ cấu hình/luồng thực tế, không chỉ brochure hoặc chứng nhận tổng quát.

Chọn vendor có chứng nhận bảo mật là một phần tham khảo, không chứng minh **mục đích xử lý hoặc thông báo với người dùng** đã phù hợp.

### 9.2. Retention schedule thay vì “giữ đến khi không cần”

| Kho dữ liệu | Điều cần xác định | Điều cần thử |
| --- | --- | --- |
| Primary DB | Mục đích và thời hạn/tiêu chí theo nhóm | Quy trình đóng tài khoản, sửa/xóa thuộc phạm vi |
| Event broker / retry / DLQ | Retention của topic, dữ liệu trong payload | Message cũ không tạo lại trạng thái trái phép |
| Cache và search index | TTL, invalidate, độ trễ đồng bộ | Đọc sau sửa/xóa theo policy |
| Warehouse/BI | Bảng thô, bảng dẫn xuất, quyền xem | Đối soát, hạn chế drill-down, lifecycle |
| Log và monitoring | Dữ liệu nhạy cảm bị ghi, quyền và lịch lưu | Payload lỗi không chứa PII dư, xử lý job |
| Export và tệp tạm | Nơi lưu, người nhận, cơ chế hết hạn | Không lộ hidden sheet, link công khai, bản tồn đọng |
| Backup/snapshot | Lịch, bảo vệ, quy trình restore | Không tái sử dụng trái trạng thái quyền sau phục hồi |
| Nhà cung cấp | Vai trò, retention và điều kiện xóa/trả | Xác nhận, xử lý timeout và đối soát thích hợp |

Không mặc định rằng cùng một số ngày lưu có thể áp dụng cho mọi loại dữ liệu và mọi nghĩa vụ. **Thời hạn hoặc tiêu chí cụ thể phải được phê duyệt và thực thi theo bối cảnh**.

### 9.3. Tách dữ liệu còn được giữ hợp lệ với dữ liệu còn được sử dụng

Một ngoại lệ giữ dữ liệu, nếu có căn cứ, **không tự cấp quyền tiếp tục dùng dữ liệu cho mọi mục đích**. Standard nên xác định:

- Loại dữ liệu và lý do tiếp tục giữ.
- Quyền truy cập và hoạt động được phép trong thời gian giữ.
- Điều kiện kết thúc, người chịu trách nhiệm và phương pháp đối soát.
- Ảnh hưởng tới thông báo và phản hồi khi cá nhân thực hiện quyền.

### 9.4. Chống data resurrection

Khi sửa hoặc xóa dữ liệu ở nguồn, một event cũ trong queue có thể tái tạo record trong warehouse; khôi phục backup cũng có thể làm xuất hiện trạng thái cũ.

Standard có thể yêu cầu **versioning/tombstone, quy tắc ngăn event cũ ghi đè, kiểm tra replay/restore và reconciliation** đối với những luồng cần kiểm soát. Tên kỹ thuật không thay thế việc định nghĩa **hành vi cuối phù hợp với quyền và ngoại lệ**.

## 10. Standard về Privacy by Design và đánh giá tác động

### 10.1. Những thay đổi cần vào privacy gate

Một standard phát triển sản phẩm có thể đặt các trigger:

- Thu thêm dữ liệu hoặc độ chi tiết cao hơn.
- Thêm nguồn dữ liệu, mã định danh hoặc liên kết các nguồn.
- Mục đích mới hoặc sử dụng tiếp output cho mục đích khác.
- Mô hình AI/profiling tạo dự đoán hoặc quyết định có ảnh hưởng.
- SDK, vendor, subprocessor hoặc nơi xử lý mới.
- Quyền truy cập/nhóm người nhận mở rộng.
- Thay đổi consent/option, notice hoặc thực thi quyền.
- Thay đổi retention, backup, export hoặc kiến trúc xóa.
- Một sự cố hoặc phát hiện luồng dữ liệu ngoài phạm vi.

Không phải mọi thay đổi đều cần quy trình review dài bằng nhau. Nên **phân loại theo tác động và mức chưa chắc chắn**, nhưng những nghĩa vụ bắt buộc vẫn phải đáp ứng cho mọi phạm vi tương ứng.

### 10.2. Policy yêu cầu đánh giá, standard xác định bằng chứng

**Policy:** “Các hoạt động xử lý có rủi ro quyền riêng tư phải được đánh giá trước khi triển khai, và thực hiện PIA/DPIA hoặc bước thẩm định bổ sung khi điều kiện áp dụng yêu cầu.”

**Standard:**

- Có data map, danh mục mục đích và người nhận.
- Mô tả rủi ro **tới cá nhân**, không chỉ tới doanh nghiệp.
- Nêu phương án tránh/giảm, owner, kết quả thử và mức còn lại.
- Ghi quyết định phát hành, các điều kiện và điểm phải review lại.
- Không dùng chữ “đã đánh giá” khi review còn pending.

**Đầu ra:** hồ sơ có thể liên kết từ feature/change ID tới control, bằng chứng và người phê duyệt.

### 10.3. Không dùng PIA/DPIA như tem xác nhận

Một bản đánh giá ký duyệt không tự chứng minh code và cấu hình đã đáp ứng biện pháp đã đề xuất. Standard có thể yêu cầu **đối soát việc triển khai** và xem xét lại khi mục đích, nguồn, nhóm người hoặc model thay đổi.

## 11. Quản trị mô hình, analytics và quyết định tự động

Khi dữ liệu cá nhân được dùng để phân tích, huấn luyện hoặc suy luận, các standard cần xem:

- **Dữ liệu đầu vào và nhãn:** nguồn, mục đích, chất lượng, yếu tố nhạy cảm/proxy.
- **Tập huấn luyện:** dữ liệu được lấy và sử dụng theo điều kiện nào, có bản sao và lịch lưu riêng không?
- **Output:** score, nhóm hoặc gợi ý có gắn với cá nhân và được chia sẻ cho ai?
- **Sử dụng kết quả:** hỗ trợ nội dung hay tự động thay đổi cơ hội của cá nhân?
- **Khả năng giải thích:** người bị ảnh hưởng có thông tin và đường phản hồi phù hợp không?
- **Sai lệch:** metric tổng thể có che lỗi nghiêm trọng hoặc sai lệch theo nhóm không?
- **Vòng đời:** model card, log suy luận, feature store, cache, bản xuất và model artifact.
- **Thay đổi:** model version, ngưỡng và mục đích mới cần đánh giá lại khi nào?

Ví dụ: một model được duyệt cho **gợi ý bài học** không tự được phép dùng score để **loại học viên khỏi danh sách học bổng**. Quy tắc nội bộ cần chặn dùng lại output ngoài mục đích, dù không thay đổi dòng code nào trong model.

### 11.1. Can thiệp con người phải thực chất

Nếu quy trình hoặc pháp luật áp dụng yêu cầu can thiệp của con người, standard phải xem người duyệt có:

1. Khả năng đọc bằng chứng và hiểu giới hạn model.
2. Thời gian và kỹ năng đánh giá độc lập.
3. Quyền sửa, hủy hoặc chuyển xử lý quyết định.
4. Cơ chế tiếp nhận bối cảnh hoặc phản hồi của cá nhân.
5. Hồ sơ kết quả đủ giải trình, không sao chép PII quá mức.

Một nút **“Duyệt tất cả”** hoặc người nhìn dashboard sau khi quyết định đã có hiệu lực không tự chứng minh sự can thiệp có ý nghĩa.

## 12. Từ standard tới control và bằng chứng kỹ thuật

Policy và standard chỉ tạo giá trị khi được ánh xạ vào hoạt động vận hành.

### 12.1. Control-to-evidence matrix

| Policy clause | Standard requirement | Control | Kiểm thử/bằng chứng |
| --- | --- | --- | --- |
| P-01 — Giới hạn mục đích | S-01: Mỗi consumer có purpose và data contract | API/event gateway kiểm tra allowlist | Contract test, inventory, traffic inspection |
| P-02 — Thu thập tối thiểu | S-02: Không gửi trường ngoài nhu cầu đã duyệt | Schema validation tại producer | Payload test trước/sau thay đổi |
| P-03 — Phân quyền | S-03: Kiểm tra quyền trên subject và tenant tại server | RBAC/ABAC/PBAC phù hợp | Negative tests cross-user/cross-tenant |
| P-04 — Minh bạch | S-04: Notice khớp luồng dữ liệu và lựa chọn | Review nội dung + UI + runtime | Screenshot cấu hình, request/log thử, review record |
| P-05 — Thực hiện quyền | S-05: Có workflow xử lý đến điểm liên quan | Rights orchestration, trạng thái per-service | DSAR E2E, vendor ack và reconciliation |
| P-06 — Retention | S-06: Có lịch/tiêu chí theo kho và mục đích | TTL, deletion/lifecycle jobs, restore control | Job result, backup/replay test |
| P-07 — Chia sẻ | S-07: Vendor có owner và được đánh giá trước traffic | Egress allowlist, vendor review | Network test, hợp đồng/đánh giá |
| P-08 — Privacy by Design | S-08: Thay đổi có tác động đi qua review | Release gate, change classification | Decision record, evidence package |

Các mã P/S chỉ là **ví dụ**. Trong môi trường thật, cần dùng mã tài liệu và cách truy xuất phiên bản thực tế; không tự xem bảng này là bằng chứng compliance.

### 12.2. Vì sao phải có negative test?

Một API cho phép người học A tải thông tin của A **đúng** là chưa đủ. Standard phân quyền phải được kiểm tra khi:

- Người B đổi ID trên URL/API để lấy dữ liệu A.
- Tenant khác biết report ID hoặc link tệp.
- Nhân viên marketing thử xem score cá nhân chỉ dành cho cố vấn.
- Service account bị cấp quyền quá rộng.
- File xuất có hidden sheet/metadata chứa hồ sơ khác.
- Một phiên đăng nhập hết hạn vẫn truy cập được link tải.

Test trường hợp trái quyền giúp chứng minh **giới hạn thật**, không chỉ khả năng chức năng hoạt động.

### 12.3. Kiểm tra phạm vi và thời điểm

Một test PASS ở môi trường preproduction với feature flag tắt chưa chắc phản ánh cấu hình production. Bằng chứng nên ghi:

- Build hoặc config version.
- Môi trường, region/tenant hoặc nhóm người thử.
- Dataset/fixture tổng hợp.
- Chính sách và contract version tương ứng.
- Kết quả, giới hạn, lỗi và phần chưa được kiểm tra.
- Owner xác minh và thời điểm.

## 13. Policy-as-code: hỗ trợ thực thi nhưng không thay đánh giá chuyên môn

Một số yêu cầu có thể đưa vào công cụ phát triển và vận hành để **ngăn vi phạm lặp lại**, chẳng hạn schema allowlist, kiểm tra quyền hoặc release gate.

### 13.1. Ví dụ policy mapping cho một event

~~~~yaml
event_policy:
  event_name: lesson_completed
  version: demo-v1
  owner: learning_platform_team
  purpose_id: save_learning_progress
  allowed_fields:
    - account_reference
    - lesson_id
    - completion_status
  forbidden_fields_for_this_consumer:
    - email
    - phone_number
    - raw_ip_address
    - device_identifier
  consumers:
    - progress_service
  lifecycle:
    retention_policy_ref: pending_approved_schedule
  reviews:
    privacy_scope: pending
    contract_test: pending
    vendor_review: not_applicable_to_this_demo_consumer
  release_status: DRAFT_NOT_APPROVED
~~~~

Tệp YAML trên là **mẫu học tập**, không phải một cấu hình chuẩn có thể dùng nguyên văn. Các trạng thái pending nghĩa là không được suy rằng đã có phê duyệt.

### 13.2. Pseudocode cho release check

~~~~python
def privacy_release_check(change, evidence):
    # Mã giả: chỉ kiểm tra điều kiện kỹ thuật/quản trị có thể xác minh.
    if change.processes_personal_data and not evidence.data_map_verified:
        return "BLOCKED: DATA_MAP_MISSING"

    if change.adds_purpose and not evidence.purpose_review_completed:
        return "BLOCKED: PURPOSE_REVIEW_PENDING"

    if change.adds_vendor and not evidence.vendor_scope_verified:
        return "BLOCKED: VENDOR_REVIEW_PENDING"

    if evidence.cross_tenant_access_test_failed:
        return "BLOCKED: ACCESS_CONTROL_FAILED"

    if evidence.required_rights_workflow_test_failed:
        return "BLOCKED: RIGHTS_WORKFLOW_FAILED"

    if evidence.critical_privacy_risk_unresolved:
        return "BLOCKED: RISK_UNRESOLVED"

    return "READY_FOR_AUTHORIZED_DECISION"
~~~~

**Không coi kết quả READY_FOR_AUTHORIZED_DECISION là “được phép theo mọi luật”.** Thẩm định cơ sở xử lý, ngoại lệ và những tác động phức tạp phải do người đủ thẩm quyền thực hiện dựa trên thông tin thực tế.

### 13.3. Kiểm soát trong CI/CD

Các biện pháp có thể gồm:

- Contract test cho event và API có dữ liệu cá nhân.
- Static checks ngăn gửi trường không nằm trong allowlist.
- Kiểm tra dependency, SDK và endpoint mới cần review.
- Test phân quyền trên đối tượng/tenant với fixture an toàn.
- Test retention/lifecycle ở môi trường kiểm soát.
- Cảnh báo drift giữa data inventory và runtime.
- Check yêu cầu review khi thay schema, vendor hoặc model.

Không tự động hóa tất cả ngoại lệ bằng một toggle **“privacy_override=true”** mà bất kỳ người có quyền deploy nào cũng có thể bật. Nếu có cơ chế override, phải giới hạn quyền, phạm vi, điều kiện và bằng chứng.

## 14. Quản lý ngoại lệ: kiểm soát sai lệch, không miễn mọi trách nhiệm

Thực tế có thể có hệ thống cũ chưa đáp ứng ngay một standard nội bộ. Quản lý ngoại lệ giúp tránh việc **âm thầm bỏ chuẩn**, nhưng **không phải giấy phép xử lý dữ liệu trái nghĩa vụ bắt buộc**.

### 14.1. Khi nào có thể xem xét exception?

Ví dụ một hệ thống lịch sử chưa có cơ chế tự động TTL ở một kho phụ. Nhóm dự kiến chuyển đổi hạ tầng, nhưng cần xác minh **dữ liệu có được giữ phù hợp, có biện pháp hạn chế quyền và kế hoạch khắc phục thực tế**.

Một exception nội bộ, nếu được phép, có thể cần:

1. Standard ID và yêu cầu chưa đáp ứng.
2. Hoạt động, dữ liệu, mục đích, môi trường và nhóm người bị ảnh hưởng.
3. Lý do không thể đáp ứng ngay, phương án thay thế đã cân nhắc.
4. Đánh giá **nghĩa vụ pháp lý** và xác định có được xem xét ngoại lệ hay không.
5. Rủi ro còn lại tới cá nhân, không chỉ chi phí cho doanh nghiệp.
6. Biện pháp bù cụ thể và bằng chứng hoạt động.
7. Owner, người phê duyệt đúng thẩm quyền, mốc kết thúc và trigger rà soát.
8. Kế hoạch khắc phục, kiểm thử lại, điều kiện chấm dứt ngoại lệ.

### 14.2. Không áp dụng ngoại lệ trong những trường hợp nào?

Một số dấu hiệu cần **chặn hoặc chuyển thẩm định**, thay vì lập exception để được ký cho qua:

- Không xác định được cơ sở/điều kiện cho hoạt động xử lý dữ liệu bắt buộc phải có.
- Dữ liệu cá nhân bị gửi tới bên nhận ngoài phạm vi được phép và chưa có biện pháp kiểm soát.
- Có lỗ hổng cho người không được phép tải dữ liệu của người khác.
- Cơ chế lựa chọn bắt buộc được công bố nhưng thực tế không có hiệu lực.
- Có nghĩa vụ phải đánh giá/tham vấn bổ sung trước xử lý nhưng chưa hoàn thành.

Một **phê duyệt rủi ro kinh doanh** không tự thay thế pháp luật. Nếu chưa biết trường hợp được phép hay không, cần ghi **pending legal/privacy assessment** và không tuyên bố đã được miễn.

### 14.3. Mẫu ngoại lệ minh họa

~~~~yaml
privacy_standard_exception:
  id: EXC-DEMO-001
  standard_ref: PRIV-RETENTION-STD
  requirement_ref: lifecycle_verification_for_legacy_store
  scope:
    system: legacy_analytics_sandbox
    environment: test_without_real_personal_data
  reason: "Migration chưa hoàn tất"
  legal_requirements_assessment: pending
  affected_data_review: pending
  compensating_control:
    - restrict_access_to_named_test_accounts
    - block_external_data_ingestion
  action_plan:
    owner: legacy_platform_team
    completion_condition: retention_control_implemented_and_tested
  decision:
    state: DRAFT_NO_APPROVAL
    approver: not_assigned
    review_trigger:
      - any_real_personal_data_introduced
      - migration_architecture_changed
~~~~

Mẫu cố ý giới hạn phạm vi **sandbox không có dữ liệu cá nhân thật**. Không được sửa trường environment thành production để coi nó là ngoại lệ hợp lệ; điều đó phải trải qua quy trình thẩm định độc lập.

## 15. Vai trò và trách nhiệm trong quản trị chính sách

Privacy governance không hiệu quả nếu mọi câu đều ghi “tất cả cùng chịu trách nhiệm” mà không xác định ai **sở hữu và có quyền quyết định**.

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| **Chủ sở hữu policy** | Xác định mục tiêu, phạm vi, chu kỳ rà soát, phối hợp cập nhật |
| **Privacy/Legal** | Đánh giá nghĩa vụ và điều kiện xử lý theo luật, ngữ nghĩa cam kết, quyền và ngoại lệ |
| **Product/Business owner** | Xác định mục đích, đối tượng bị ảnh hưởng, tác động và yêu cầu sản phẩm |
| **Engineering/Architecture** | Data map, schema, API, SDK, hệ thống quyền và các kiểm soát kỹ thuật |
| **Data/Analytics/ML** | Dữ liệu phân tích, feature, output, model card, quyền và tác động suy luận |
| **Security** | Xác thực, phân quyền, bảo vệ hạ tầng, phát hiện và ứng phó an ninh |
| **Operations/SRE** | Retention jobs, backup, restore, monitoring, cấu hình môi trường |
| **Vendor/Procurement owner** | Vai trò và hợp đồng bên nhận, điều kiện xử lý và theo dõi nhà cung cấp |
| **Rights/Support team** | Tiếp nhận quyền, xác minh, phân loại, điều phối và phản hồi người yêu cầu |
| **Quality/Testing** | Xây test case, đo độ bao phủ, đối soát bằng chứng trước release |
| **Người phê duyệt có thẩm quyền** | Ra quyết định ban hành, ngoại lệ hoặc phát hành trong phạm vi được giao |

### 15.1. Policy owner khác control owner

Người sở hữu policy chịu trách nhiệm về **tính phù hợp và hiệu lực của văn bản quản trị**. Control owner chịu trách nhiệm triển khai và duy trì **một biện pháp cụ thể**. Product owner chịu trách nhiệm **mục đích và phạm vi nghiệp vụ**.

Ví dụ privacy team không thể một mình chứng minh queue có cơ chế chống replay; engineering không thể tự quyết định một điều kiện pháp lý chỉ dựa trên việc code chạy.

### 15.2. Ma trận RACI ngắn

| Hoạt động | Product | Privacy/Legal | Engineering | Operations/Security | Người ban hành |
| --- | --- | --- | --- | --- | --- |
| Xác định mục đích/tác động | Chủ trì | Thẩm định | Cung cấp luồng | Phối hợp | Nhận kết quả |
| Soạn policy/standard | Phối hợp | Chủ trì ngữ nghĩa và điều kiện | Thẩm định khả thi | Thẩm định vận hành | Phê duyệt theo thẩm quyền |
| Triển khai control | Xác nhận yêu cầu | Rà soát phạm vi | Chủ trì | Chủ trì phần liên quan | Nhận bằng chứng |
| Thử kiểm soát | Phối hợp | Xem nghĩa vụ | Cung cấp test và log an toàn | Kiểm thử truy cập/vòng đời | Nhận kết quả |
| Duyệt exception | Xác định nhu cầu | Đánh giá khả năng áp dụng | Đề xuất biện pháp bù | Xác minh rủi ro vận hành | Quyết định trong giới hạn |
| Rà soát thay đổi | Chủ trì scope | Rà soát nếu tác động | Đối chiếu runtime | Đối chiếu vận hành | Quyết định khi cần |

Đây là **ma trận minh họa**, không phải sơ đồ tổ chức hay phân quyền thật. Mỗi tổ chức phải gán người cụ thể và trách nhiệm cuối rõ ràng.

## 16. Vòng đời tài liệu: soạn, duyệt, phổ biến, đo và sửa

### 16.1. Workflow chính sách

~~~~mermaid
flowchart TD
    A[Trigger: luật, rủi ro, sản phẩm, phát hiện] --> B[Xác định scope và owner]
    B --> C[Soạn policy / standard]
    C --> D[Đánh giá pháp lý, kỹ thuật, vận hành]
    D --> E{Nội dung rõ và khả thi?}
    E -->|Chưa| C
    E -->|Đủ| F[Phê duyệt phiên bản trong thẩm quyền]
    F --> G[Công bố nội bộ và áp dụng]
    G --> H[Chuyển thành controls, tests, đào tạo]
    H --> I[Đo tuân thủ và bằng chứng]
    I --> J{Sai lệch hoặc thay đổi?}
    J -->|Có| K[Khắc phục / exception / rà soát]
    K --> B
    J -->|Không| L[Đánh giá định kỳ theo rủi ro]
    L --> B
~~~~

### 16.2. Metadata và tính truy xuất phiên bản

Mỗi tài liệu nên có:

- **ID và tiêu đề duy nhất**, phân biệt policy/standard/procedure.
- **Version, trạng thái** (draft, approved, effective, retired), ngày hiệu lực.
- **Chủ sở hữu và người phê duyệt**, phạm vi áp dụng.
- **Liên kết tới tài liệu cấp trên/cấp dưới**, biểu mẫu và owner kiểm soát.
- **Lịch sử thay đổi**, lý do, tác động tới systems/teams.
- **Chu kỳ rà soát theo rủi ro** và trigger cập nhật.
- **Nơi lưu bản chính thức và quyền truy cập**.
- **Thông tin chuyển tiếp** khi bản cũ hết hiệu lực hoặc có giai đoạn chuyển đổi.

Không chỉ lưu bản PDF đã ký trong một thư mục ít ai biết. Tổ chức cần giúp người thực hiện **tìm được bản đang có hiệu lực**, biết standard nào thuộc sản phẩm mình và làm gì khi quy định thay đổi.

### 16.3. Mẫu metadata tài liệu

~~~~yaml
governance_document:
  document_id: PRIV-STD-DEMO-001
  type: internal_standard
  title: "Quản trị event chứa dữ liệu cá nhân"
  version: 0.1-draft
  status: DRAFT_NOT_EFFECTIVE
  owner: privacy_governance_team
  scope:
    systems: event_driven_services
    audience: engineers_and_data_owners
  derived_from:
    - privacy_policy_principle_data_minimization
    - applicable_requirements_pending_review
  review:
    legal: pending
    engineering: pending
    operations: pending
  approval:
    authority: not_assigned
    decision: pending
  evidence_mapping:
    - event_schema_contracts
    - payload_negative_tests
    - topic_retention_reviews
  reassessment_triggers:
    - new_data_category
    - new_consumer
    - new_vendor
    - retention_change
~~~~

Đây là **mẫu không có hiệu lực**, không phải dữ liệu về chính sách hiện hữu của tổ chức. Chỉ khi người có thẩm quyền xác nhận và công bố đúng phạm vi, tài liệu mới được mô tả là có hiệu lực.

### 16.4. Truyền thông và đào tạo theo vai trò

Một policy dài không đồng nghĩa được hiểu. Nhóm triển khai cần ví dụ gắn công việc:

- Developer: khi thêm event phải làm gì với trường dữ liệu và contract?
- Product: trước khi thêm mục đích mới phải xin review nào?
- Support: nhận yêu cầu của người học thì phân loại, bảo vệ và chuyển đi đâu?
- Data scientist: trước khi dùng điểm suy luận cho quyết định khác phải làm gì?
- Procurement: thêm nhà cung cấp xử lý PII cần đánh giá và ghi hồ sơ gì?

Đào tạo nên có tình huống thực hành và đánh giá hành vi đúng, không chỉ thống kê tỷ lệ nhân viên đã mở slide.

## 17. Theo dõi hiệu lực và xử lý sai lệch

Một chương trình governance trưởng thành theo dõi **control hiệu quả**, không chỉ số lượng tài liệu.

### 17.1. Chỉ số tham khảo

| Chỉ số | Mục đích | Giới hạn |
| --- | --- | --- |
| Phần trăm hoạt động mới có purpose record đủ trường | Độ bao phủ quản trị mục đích | Record có thể viết sai so với runtime |
| Phần trăm event quan trọng có allowlist và contract test | Hiệu lực giảm trường gửi thừa | Cần kiểm tra payload khi lỗi và retry |
| Số luồng outbound mới chưa có vendor review | Tín hiệu chia sẻ ngoài inventory | Phụ thuộc khả năng phát hiện endpoint |
| Tỷ lệ hệ thống có retention schedule đã xác minh | Độ bao phủ vòng đời | Lịch trên giấy không chứng minh job chạy |
| Số DSAR pending/failed gần mốc cần xử lý | Theo dõi khả năng thực hiện quyền | Mốc dựa vào quy tắc đã thẩm định theo loại yêu cầu |
| Tỷ lệ negative tests phân quyền đạt | Phát hiện truy cập chéo | Chỉ áp dụng với phạm vi test đã xây |
| Số exception hết hạn/chưa có owner | Phát hiện quản trị sai lệch | Không đo được mọi tác động tới cá nhân |
| Phần trăm standard được rà soát sau trigger | Khả năng cập nhật theo thay đổi | Review chỉ có giá trị nếu phản ánh hệ thống mới |

### 17.2. Kiểm tra ba lớp

1. **Document conformance:** policy/standard có phiên bản, scope và phê duyệt phù hợp không?
2. **Design/implementation conformance:** cấu hình, luồng dữ liệu, API, quyền và quy trình có triển khai yêu cầu không?
3. **Operational effectiveness:** khi có lỗi, retry, restore, vendor timeout hoặc yêu cầu quyền thật, kiểm soát có còn hiệu quả không?

Không nên công bố “đạt 100% policy” nếu mới chỉ đo nhân viên xác nhận đã đọc tài liệu.

### 17.3. Xử lý finding

Một phát hiện phải có:

- Mã và standard/control liên quan.
- Dữ liệu/hệ thống và nhóm cá nhân bị ảnh hưởng.
- Bằng chứng, cách tái hiện, mức độ bất định.
- Rủi ro đối với cá nhân, nghĩa vụ liên quan khi cần.
- Action owner, kế hoạch và điều kiện nghiệm thu.
- Quyết định chặn/giới hạn/phê duyệt theo thẩm quyền.
- Test lại, trạng thái rủi ro còn lại và trigger theo dõi.

Không đóng finding chỉ vì đã tạo ticket hoặc có một commit chưa được kiểm chứng.

## 18. Case study: chuẩn hóa quản trị privacy cho nền tảng học

### 18.1. Bối cảnh

Nền tảng đào tạo có các thành phần:

1. Web/app cho người học nhập email, mục tiêu và hoàn thành bài.
2. API lưu tài khoản, tiến độ và kết quả luyện tập.
3. Event broker và warehouse phục vụ thống kê.
4. Model gợi ý bài học tạo score/đề xuất gắn tài khoản.
5. SDK phân tích bên ngoài và dịch vụ gửi email.
6. Cache, search index, log, backup và hệ thống hỗ trợ yêu cầu quyền.

Nhóm sản phẩm muốn mở rộng gợi ý cá nhân hóa và cho cố vấn xem danh sách người học cần hỗ trợ.

### 18.2. Tài liệu hiện có

- Một trang public **“Privacy Policy”** chỉ nói “chúng tôi coi trọng dữ liệu của bạn”.
- Một tài liệu nội bộ ghi “dữ liệu phải được bảo mật”.
- Không có danh mục mục đích hoặc tiêu chí giới hạn trường event.
- Không có quy tắc ai được xem score suy luận.
- Vendor register chưa cập nhật SDK mới.
- Quy trình xóa chỉ kiểm tra database chính.

Điểm yếu lớn nhất không chỉ là **thiếu một file chính sách**; đó là thiếu **chuỗi trách nhiệm và kiểm soát có thể kiểm chứng**.

### 18.3. Bộ policy/standards đề xuất

| Lớp | Mã minh họa | Nội dung |
| --- | --- | --- |
| Policy nội bộ | POL-PRIV-01 | Mục đích, minimization, minh bạch, quyền, chia sẻ, vòng đời, đánh giá và trách nhiệm |
| Standard data inventory | STD-PRIV-01 | Mọi luồng PII có mục đích, nguồn, consumer, owner và retention |
| Standard event & SDK | STD-PRIV-02 | Allowlist payload, review field/endpoint mới, contract/network tests |
| Standard access | STD-PRIV-03 | Purpose- and tenant-scoped access, negative tests, audit tối thiểu |
| Standard retention/deletion | STD-PRIV-04 | Lịch lưu theo nguồn, xử lý bản sao và replay/restore |
| Standard rights | STD-PRIV-05 | Tiếp nhận/xác minh/phân loại/thực hiện/đối soát/phản hồi |
| Standard ML & analytics | STD-PRIV-06 | Model card, mục đích output, tác động, giới hạn người nhận và review thay đổi |
| Standard release review | STD-PRIV-07 | Trigger, evidence package, quyết định go/no-go và follow-up |
| Procedure đối với event | PROC-EVENT-01 | Cách yêu cầu thêm schema và chạy tests |
| Procedure quyền | PROC-RIGHTS-01 | Cách điều phối yêu cầu qua các hệ thống và bên nhận |

Các mã **đều chỉ minh họa** và không phản ánh hệ thống tài liệu đã được ban hành.

### 18.4. Từ một nguyên tắc thành hành động cụ thể

**Chính sách:** “Việc chia sẻ dữ liệu cá nhân phải được giới hạn theo mục đích, vai trò và điều kiện được phép.”

**Standard:** “Mọi consumer nhận sự kiện tiến độ phải có mục đích, danh sách trường, owner, quyền truy cập và điều kiện lưu; các consumer không có mục đích hợp lệ không được đăng ký topic chứa dữ liệu cá nhân.”

**Control:** Gateway kiểm soát consumer scope; producer sử dụng schema allowlist.

**Test:** Event chứa trường email ngoài contract bị từ chối hoặc loại bỏ theo thiết kế; marketing service không subscribe được topic chỉ dùng cho lưu tiến độ.

**Evidence:** Contract test và quyết định review gắn với release/version; log kiểm tra không chứa toàn bộ PII.

### 18.5. Phát hiện lúc thử phát hành

Nhóm đánh giá tìm thấy:

- **F-01:** SDK gửi mã thiết bị khi mới mở app, dù hoạt động này chưa có trong inventory.
- **F-02:** Quyền BI cho nhóm nội dung vẫn xem được kết quả từng người học.
- **F-03:** Nút tắt gợi ý không ngăn batch tạo feature mới.
- **F-04:** Retention của export CSV chưa xác định.
- **F-05:** Consumer replay event cũ sau khi một yêu cầu sửa dữ liệu đã hoàn tất.

### 18.6. Kế hoạch sửa gắn standard

| Finding | Standard | Hành động | Điều kiện đóng |
| --- | --- | --- | --- |
| F-01 | Event/SDK + vendor | Kiểm tra payload, dừng hoặc giảm trường, review mục đích và bên nhận | Network test và review hoàn tất trong phạm vi |
| F-02 | Access | Tách BI aggregate và chi tiết, giới hạn role/purpose | Negative tests chặn đọc ngoài quyền |
| F-03 | Notice/choice | Đồng bộ trạng thái lựa chọn tới batch/consumer | E2E bật/tắt và replay đạt |
| F-04 | Retention | Xác định tiêu chí lưu và lifecycle export | Config/test purge và owner theo dõi |
| F-05 | Data lifecycle/rights | Version/tombstone và kiểm soát event đến muộn | Replay test không ghi đè dữ liệu đã sửa |

### 18.7. Quyết định phát hành minh họa

Vì các luồng liên quan còn thiếu kiểm soát trọng yếu, nhóm chọn **NO-GO cho tính năng mới xử lý dữ liệu người học thật** cho đến khi các điểm cần thiết được sửa, kiểm thử lại, và các đánh giá/điều kiện áp dụng được hoàn thành. Có thể tiếp tục làm việc trong sandbox có dữ liệu tổng hợp, theo phạm vi và quyền đã được phép.

Không dùng một **exception** để tự miễn yêu cầu pháp lý hoặc để bỏ qua lỗ hổng cho phép người dùng đọc dữ liệu của người khác.

### 18.8. Kết quả quản trị cần duy trì

Sau khi có đầy đủ điều kiện và bằng chứng cho một release, tổ chức vẫn cần:

- Kiểm tra schema, outbound endpoint và thay đổi SDK.
- Giám sát quyền đọc score và dữ liệu dẫn xuất.
- Theo dõi retention jobs, DSAR pending/failed, replay và restore.
- Đánh giá lại khi mục đích, nhà cung cấp hoặc đối tượng người xem thay đổi.
- Giữ policy/standard/notice và hiện thực hệ thống nhất quán.

## 19. Bài tập thực hành

Giả sử một doanh nghiệp quản lý nền tảng học có ba tài liệu:

**Tài liệu A:**

> “Công ty luôn bảo vệ quyền riêng tư, mọi dữ liệu đều được sử dụng có trách nhiệm.”

**Tài liệu B:**

> “Khi thêm SDK phân tích mới, nhà phát triển nên kiểm tra có dữ liệu nhạy cảm hay không.”

**Tài liệu C:**

> “Người dùng có thể tắt mọi xử lý dữ liệu bằng nút Tắt cá nhân hóa.”

Vận hành thực tế: SDK tự thu mã thiết bị, job batch vẫn dùng lịch sử học sau khi nút đã tắt, bên cung cấp email nhận địa chỉ người học, nhà phân tích có thể tải CSV định danh và hệ thống xóa không xử lý queue.

### Yêu cầu

1. Xác định mỗi tài liệu đang là **policy nội bộ, standard, guideline hay notice bên ngoài**; chỉ ra lý do tên gọi chưa đủ để kết luận.
2. Viết lại A thành **ba yêu cầu policy** cụ thể về mục đích, tối thiểu hóa và trách nhiệm, tránh lời hứa tuyệt đối.
3. Chuyển B thành **một standard bắt buộc có phạm vi, owner, thời điểm kiểm tra và bằng chứng**, đồng thời đề xuất procedure tương ứng.
4. Chỉ ra vì sao câu C có thể **gây hiểu nhầm**, cách điều tra hành vi thật và hướng sửa thiết kế/thông báo.
5. Tạo **ma trận policy → standard → control → test → evidence** cho việc ngăn SDK gửi trường thừa.
6. Thiết kế một **risk/exception record** cho kho CSV cũ, nêu khi nào phải dừng chia sẻ thay vì xin ngoại lệ.
7. Xác định **RACI** cho product, engineering, privacy/legal, security, vendor owner và người phê duyệt.
8. Viết ít nhất **năm trường hợp kiểm thử**: chéo tenant, tắt tính năng rồi replay, vendor timeout, xuất CSV dư trường và xóa ở nguồn nhưng dữ liệu quay lại từ queue.
9. Đề xuất **ba KRI/KCI** để theo dõi hiệu lực standard, ghi rõ chỉ số không tự chứng minh điều gì.
10. Thiết kế quy trình **đổi phiên bản** tài liệu khi thay SDK hoặc bổ sung mục đích dùng score để xét học bổng.

<details>
<summary>Gợi ý đối chiếu</summary>

- A là một tuyên bố nguyên tắc quá chung; B giống guideline vì dùng “nên” và chưa có tiêu chí kiểm chứng; C là lời công bố với người dùng, cần đối chiếu hành vi thật. Không kết luận chỉ dựa vào tên file.
- Policy có thể yêu cầu mục đích cụ thể, chỉ thu dữ liệu cần thiết và có owner chịu trách nhiệm; standard về SDK cần inventory, schema allowlist, test network và review vendor trước traffic dữ liệu thật.
- C sai nếu “Tắt” chỉ ẩn UI. Cần kiểm tra collector, batch, consumer, event backlog và nhà cung cấp; sửa hệ thống và cập nhật thông báo đúng phạm vi lựa chọn.
- Control có thể là producer allowlist và egress review; test phải kiểm tra cả trạng thái lỗi/retry; evidence có phiên bản và scope.
- CSV cũ cần xác minh nơi lưu, người xem, retention, nghĩa vụ và kế hoạch khắc phục; không dùng exception để tiếp tục chia sẻ trái quyền.
- Product chịu trách nhiệm mục đích/tác động, Engineering triển khai, Privacy/Legal thẩm định điều kiện, Security kiểm tra quyền, Vendor owner quản trị bên nhận; người phê duyệt phải có thẩm quyền riêng.
- Test gồm A/B cross-account, tenant khác, stale event, vendor chậm, hidden sheet trong export và replay sau xóa.
- Khi thêm score xét học bổng, đổi **mục đích và hệ quả**, cần đánh giá lại model/rights/notice/conditions và tiêu chuẩn liên quan trước khi sử dụng, ngay cả khi code model không đổi.

</details>

## 20. Checklist ban hành và vận hành policy/standard

### A. Nội dung và thứ bậc

- [ ] Đã xác định đây là **policy nội bộ, standard, procedure, guideline hay notice**.
- [ ] Có mục tiêu, đối tượng áp dụng, owner, thuật ngữ, phiên bản và trạng thái hiệu lực.
- [ ] Không đưa lời hứa chung hoặc điều khoản pháp lý không có căn cứ vào nội dung bắt buộc.
- [ ] Yêu cầu không mâu thuẫn với luật, điều kiện xử lý hoặc nghĩa vụ phù hợp đã được thẩm định.
- [ ] Có liên kết từ policy sang standard và tài liệu triển khai, không tạo nhiều bản nguồn trái nhau.

### B. Khả năng áp dụng

- [ ] Mỗi standard bắt buộc xác định **chủ thể, hành động, đối tượng, phạm vi và lúc thực hiện**.
- [ ] Có tiêu chí kiểm thử, owner, bằng chứng và cách quản trị thay đổi.
- [ ] Bao phủ dữ liệu cung cấp, quan sát, dẫn xuất, suy luận và dữ liệu từ bên khác khi liên quan.
- [ ] Có standard về mục đích, tối thiểu hóa, phân quyền, minh bạch, quyền, chia sẻ và vòng đời.
- [ ] Trạng thái lựa chọn và quyền của cá nhân được thực hiện **xuyên các thành phần cần thiết**.
- [ ] Đã xác định trách nhiệm vendor, SDK, queue, cache, warehouse, log, export, backup và mô hình nếu có.

### C. Phê duyệt và thực thi

- [ ] Người phê duyệt có thẩm quyền và không ký thay phần chuyên môn chưa có bằng chứng.
- [ ] Có cách nhân viên tìm **bản đang có hiệu lực** và biết bản cũ đã hết hiệu lực.
- [ ] Controls thực tế được kiểm chứng bằng positive/negative/integration/E2E test phù hợp.
- [ ] Không lấy thông báo công khai hoặc chứng nhận vendor làm bằng chứng mọi kiểm soát đã chạy.
- [ ] Các finding có owner, kế hoạch, nghiệm thu và kiểm tra lại.
- [ ] Exception, nếu được phép, có scope, căn cứ, biện pháp bù, mốc hết hiệu lực và người duyệt.

### D. Giám sát và cải tiến

- [ ] Có KRI/KCI đo hiệu lực control, không chỉ tỷ lệ đã đọc policy.
- [ ] Có nguồn bằng chứng, dữ liệu kiểm thử an toàn và retention cho hồ sơ governance.
- [ ] Trigger cập nhật bao gồm nguồn/trường, mục đích, vendor, role, model, retention, quyền và sự cố.
- [ ] Có quy trình phát hiện lệch giữa **văn bản – thiết kế – runtime – lời hứa với cá nhân**.
- [ ] Có quyền và điều kiện **chặn phát hành/giới hạn luồng dữ liệu** khi phát hiện rủi ro trọng yếu.
- [ ] Có cơ chế thẩm định lại khi quy định, vai trò xử lý hoặc phạm vi áp dụng thay đổi.

## 21. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Internal privacy policy** | Chính sách nội bộ xác định yêu cầu, nguyên tắc và trách nhiệm quản trị dữ liệu cá nhân |
| **Privacy notice** | Thông tin hướng tới cá nhân về hoạt động xử lý, mục đích, bên nhận, quyền và vòng đời |
| **Standard** | Tập yêu cầu bắt buộc có phạm vi và tiêu chí kiểm chứng trong tổ chức |
| **Procedure/runbook** | Các bước thực hiện một tác vụ hoặc ứng phó một tình huống |
| **Guideline** | Hướng dẫn và khuyến nghị thực hành tốt, cần phân biệt với nghĩa vụ bắt buộc |
| **Control** | Biện pháp kỹ thuật hoặc tổ chức nhằm ngăn/giảm rủi ro và thực hiện yêu cầu |
| **Evidence/assurance** | Bằng chứng và hoạt động xác minh hiệu lực của yêu cầu/kiểm soát |
| **Policy owner** | Người sở hữu mục tiêu, cập nhật và hiệu lực của tài liệu chính sách |
| **Control owner** | Người triển khai, vận hành và duy trì một biện pháp cụ thể |
| **Purpose register/data inventory** | Danh mục mục đích và dữ liệu, luồng, nơi lưu, người nhận cùng owner |
| **Privacy by Design/Default** | Tích hợp quyền riêng tư từ thiết kế và cài đặt mặc định phù hợp |
| **RACI** | Ma trận phân vai thực hiện, chịu trách nhiệm, tham vấn và nhận thông tin |
| **Exception/waiver** | Sai lệch nội bộ được đánh giá và phê duyệt có giới hạn khi được phép |
| **Policy-as-code** | Dùng mã/cấu hình/test để hỗ trợ thực thi và kiểm soát yêu cầu chính sách |
| **KRI/KCI** | Chỉ số rủi ro / chỉ số hiệu lực của kiểm soát |
| **PIA/DPIA** | Đánh giá tác động quyền riêng tư hoặc bảo vệ dữ liệu khi phù hợp |
| **DSAR/data subject rights** | Quyền và yêu cầu liên quan đến dữ liệu cá nhân của chủ thể theo luật áp dụng |
| **Data resurrection** | Dữ liệu cũ xuất hiện lại từ event, bản sao hoặc restore sau khi sửa/xóa/hạn chế |
| **Go/no-go** | Quyết định phát hành hay chặn dựa trên điều kiện, bằng chứng và thẩm quyền |

**Ghi nhớ:** một **privacy policy nội bộ** nêu điều phải bảo đảm; **standard** biến điều đó thành yêu cầu cụ thể; **procedure** hướng dẫn thực hiện; **control và test** giúp biết yêu cầu có được thực thi hay không; **evidence và governance** giúp duy trì trách nhiệm và cải tiến. Không coi một văn bản có chữ “privacy” hoặc một vòng ký duyệt là bằng chứng hệ thống thật đã bảo vệ cá nhân.

### Tài liệu tham khảo định hướng

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — khung quản trị rủi ro và trách nhiệm quyền riêng tư trong tổ chức.
- [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework) — tham khảo quản trị an ninh liên quan, không thay thế đánh giá mục đích và quyền riêng tư.
- [ISO/IEC 27701](https://www.iso.org/standard/71670.html) — tham khảo hệ thống quản lý thông tin quyền riêng tư; cần xác minh phiên bản/phạm vi tiêu chuẩn hiện hành.
- [OECD Privacy Guidelines](https://www.oecd.org/en/topics/sub-issues/privacy-and-data-protection.html) — các nguyên tắc định hướng về quản lý thông tin cá nhân.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — ví dụ khung quy định về nguyên tắc, nghĩa vụ, quyền và bảo vệ dữ liệu từ thiết kế trong phạm vi áp dụng.

> **Lưu ý áp dụng:** đây là bài học quản trị và triển khai privacy, không phải mẫu chính sách pháp lý dùng ngay hoặc xác nhận rằng tổ chức đang tuân thủ. Phạm vi, vai trò pháp lý, cơ sở/điều kiện xử lý, quyền, ngoại lệ, thời hạn, yêu cầu PIA/DPIA và nghĩa vụ về vendor phải được thẩm định theo quy định, hợp đồng, nhóm người và hoạt động xử lý thực tế. Các chính sách, tiêu chuẩn, mã giả và hồ sơ minh họa chỉ có giá trị đào tạo khi chưa có phê duyệt/bằng chứng phù hợp.
