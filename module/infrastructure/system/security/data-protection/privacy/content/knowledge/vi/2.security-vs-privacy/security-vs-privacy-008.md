# Phối hợp đội bảo mật, pháp chế và sản phẩm

> **Chương:** Bảo mật và quyền riêng tư  
> **Phạm vi module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong suốt vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thiểu dữ liệu, thông báo minh bạch và thực thi quyền của chủ thể đến *Privacy by Design*, kiểm soát chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Product Manager, Business Analyst, Security Engineer, kỹ sư phần mềm/dữ liệu, pháp chế, chuyên trách quyền riêng tư, QA và người quản lý vận hành.

## 1. Vì sao phối hợp là điều kiện để bảo vệ quyền riêng tư?

Một tính năng có thể **an toàn về kỹ thuật** nhưng vẫn xâm phạm quyền riêng tư nếu thu dữ liệu quá mức, dùng dữ liệu ngoài mục đích đã nêu hoặc chia sẻ cho bên không phù hợp. Ngược lại, một thiết kế có mục đích hợp lệ và thông báo rõ ràng nhưng để lộ cơ sở dữ liệu do phân quyền sai cũng không bảo vệ được cá nhân. Vì vậy, không đội nào có đủ thông tin và quyền ra quyết định để tự xử lý toàn bộ bài toán.

Ba góc nhìn chính bổ sung cho nhau:

- **Sản phẩm (Product):** Tính năng phục vụ nhu cầu nào, dữ liệu nào thực sự cần, người dùng được thông tin và điều khiển điều gì, thay đổi thiết kế có ảnh hưởng đến giá trị sản phẩm ra sao?
- **Pháp chế / quyền riêng tư (Legal / Privacy):** Hoạt động xử lý cần căn cứ và nghĩa vụ nào theo quy định áp dụng, thông báo và quyền của chủ thể có phù hợp không, có phải đánh giá tác động hoặc đặt điều kiện cho bên thứ ba không?
- **Bảo mật (Security):** Dữ liệu bị truy cập, rò rỉ, sửa đổi, mất hoặc sử dụng trái quyền bằng cách nào, những biện pháp kỹ thuật và vận hành nào cần có, có thể kiểm thử và giám sát không?

Kỹ thuật (Engineering/Data), QA, vận hành, hỗ trợ khách hàng và đầu mối quản trị dữ liệu tham gia để biến quyết định của ba nhóm thành hệ thống có thể chạy, kiểm chứng và duy trì. Đầu mối phụ trách quyền riêng tư có thể nằm trong nhóm pháp chế, tuân thủ, quản trị rủi ro hoặc là vai trò độc lập tùy tổ chức.

**Mục tiêu học tập:** Sau bài này, bạn có thể phân định câu hỏi và quyền quyết định giữa các nhóm; lập ma trận trách nhiệm cho một luồng dữ liệu; điều phối đánh giá trước phát hành; xử lý bất đồng có bằng chứng; và thiết kế cách phối hợp sau khi hệ thống đi vào vận hành.

## 2. Phân biệt bảo mật dữ liệu và quyền riêng tư

| Góc nhìn | Bảo mật thông tin / Security | Bảo vệ quyền riêng tư / Privacy |
| --- | --- | --- |
| **Câu hỏi trọng tâm** | Ai hoặc điều gì có thể làm dữ liệu bị lộ, sai lệch, mất hoặc truy cập trái phép? | Có nên thu, dùng, kết hợp, chia sẻ và giữ dữ liệu này cho mục đích này không? Cá nhân có quyền và kỳ vọng gì? |
| **Đối tượng quan tâm** | Tài sản thông tin và các hệ thống, bất kể có dữ liệu cá nhân hay không | Việc xử lý dữ liệu cá nhân và tác động đến con người |
| **Biện pháp thường gặp** | Xác thực, phân quyền, mã hóa, quản lý bí mật, nhật ký an ninh, phát hiện sự cố, sao lưu | Giới hạn mục đích, giảm thiểu dữ liệu, thông báo, lựa chọn phù hợp, quyền của chủ thể, giới hạn thời gian giữ, đánh giá tác động |
| **Câu hỏi kiểm thử** | Người không có quyền có đọc được trường này không? | Trường này có cần thu không, và có đang được dùng cho mục đích được xác định không? |
| **Rủi ro cần chú ý** | Truy cập trái quyền, ransomware, lộ dữ liệu, hỏng dữ liệu, gián đoạn | Theo dõi quá mức, tái nhận dạng, xử lý ngoài mong đợi, phân biệt đối xử, thiếu minh bạch, khó thực hiện quyền |

**Ví dụ:** Ứng dụng thương mại điện tử mã hóa an toàn lịch sử mua hàng rồi gửi lịch sử đó cho hệ thống quảng cáo để tạo hồ sơ sở thích mà không đánh giá mục đích, căn cứ và thông báo phù hợp. Mã hóa bảo vệ dữ liệu trên đường truyền; nó không trả lời được câu hỏi liệu việc chia sẻ và tạo hồ sơ có phù hợp hay không.

Security và Privacy có vùng giao lớn: phân quyền, giảm log nhạy cảm, xóa an toàn, kiểm soát nhà cung cấp, xử lý sự cố và khả năng truy vết đều phục vụ cả hai. **Threat modeling** tập trung tìm kịch bản tấn công và yếu điểm hệ thống; **Privacy Impact Assessment (PIA) / Data Protection Impact Assessment (DPIA)** xem xét hoạt động xử lý và nguy cơ đối với các cá nhân bị ảnh hưởng. Có thể dùng thông tin từ cả hai để ra một quyết định, nhưng không thay thế lẫn nhau.

## 3. Ai chịu trách nhiệm cho quyết định nào?

### 3.1. Sản phẩm: xác định nhu cầu và giới hạn xử lý

Product Owner hoặc Product Manager có trách nhiệm giải thích tính năng và giá trị mang lại, đặt mục đích xử lý cụ thể, chỉ ra dữ liệu cần thiết, đưa ra lựa chọn giảm dữ liệu và xác định trải nghiệm với người dùng. Sản phẩm cần mô tả riêng mục đích cốt lõi và các mục đích bổ sung như phân tích, cá nhân hóa hay marketing.

Ví dụ, muốn đo tỷ lệ hoàn tất đăng ký, đội sản phẩm nên hỏi: “Có thể đếm số lần hoàn tất theo nhóm mà không cần thu tên, email và mã thiết bị vào nền tảng phân tích không?” Đề xuất của sản phẩm là đầu vào để pháp chế xem xét điều kiện xử lý và bảo mật đánh giá biện pháp.

Sản phẩm không tự tuyên bố hoạt động xử lý “đã hợp pháp” chỉ vì tính năng quan trọng, và không giao toàn bộ quyết định về trải nghiệm quyền riêng tư cho đội kỹ thuật.

### 3.2. Pháp chế và đầu mối quyền riêng tư: giải thích nghĩa vụ và ràng buộc

Pháp chế/Privacy xác định khung quy định áp dụng theo bối cảnh, đánh giá căn cứ và giới hạn mục đích, yêu cầu minh bạch, khả năng thực thi quyền của chủ thể, điều kiện chia sẻ và chuyển dữ liệu, thời hạn lưu giữ, vai trò giữa các tổ chức và việc có cần PIA/DPIA hay quy trình phê duyệt đặc biệt không.

Nhóm này **không nên chỉ trả lời “được/không được”**. Kết quả hữu ích là một quyết định có điều kiện triển khai: mục đích nào được xem xét, nhóm dữ liệu nào nằm trong phạm vi, cần thay đổi giao diện hoặc hợp đồng gì, điểm nào chưa xác minh, ai phải chịu trách nhiệm và khi nào phải xem lại.

Quyền phê duyệt thực tế phải theo cơ chế quản trị của tổ chức. Vai trò chuyên trách bảo vệ dữ liệu theo một số chế độ pháp lý có thể có trách nhiệm độc lập; ma trận phối hợp nội bộ không làm thay đổi các nghĩa vụ pháp lý này.

### 3.3. Bảo mật: giảm rủi ro kỹ thuật và cung cấp bằng chứng kiểm chứng

Security phân tích bề mặt tấn công, luồng tin cậy và khả năng truy cập; đưa ra yêu cầu bảo vệ phù hợp với tính nhạy cảm và phạm vi xử lý; theo dõi cấu hình, nhà cung cấp, sự cố và bằng chứng kiểm thử. Các câu hỏi cốt lõi gồm: ai đọc được dữ liệu, dữ liệu có đi vào log/telemetry không, làm sao giới hạn truy cập hàng loạt, có thể xác minh xóa và phát hiện truy cập bất thường không?

Bảo mật có thể khuyến nghị mã hóa, tách quyền, che dữ liệu, hạn chế xuất file, kiểm soát khóa và giám sát. Những kiểm soát này **không tự biến một mục đích xử lý không phù hợp thành phù hợp**.

### 3.4. Kỹ thuật, dữ liệu, QA và vận hành: thực hiện đúng quyết định

Engineering và Data Engineering xác thực tính khả thi, vẽ luồng dữ liệu thực, thiết kế API, kho lưu, thời hạn hết hạn và tích hợp bên thứ ba. QA viết thử nghiệm nhằm chứng minh yêu cầu quyền riêng tư hoạt động. Operations/SRE kiểm soát cấu hình, log, sao lưu, quy trình khôi phục và công việc xóa dữ liệu định kỳ. Customer Support thực thi kênh tiếp nhận, chuyển yêu cầu và giao tiếp với cá nhân theo quy trình đã được phê duyệt.

Trong các tổ chức nhỏ, một người có thể giữ nhiều vai trò. Dù vậy, **quyết định về mục đích, giải thích nghĩa vụ và kiểm chứng kỹ thuật vẫn cần được nhận diện riêng** để tránh bỏ sót.

## 4. Ma trận RACI mẫu và quyền quyết định

RACI mô tả **R – Responsible** (người thực hiện), **A – Accountable** (người chịu trách nhiệm cuối cùng cho đầu việc), **C – Consulted** (người được tham vấn), **I – Informed** (người được thông báo). Bảng sau là ví dụ cho một tổ chức có bốn nhóm P = Product, L = Legal/Privacy, S = Security, E = Engineering/Data. Mỗi hàng có một **A** để làm rõ trách nhiệm điều phối nội bộ, không đồng nghĩa một nhóm được phép vượt qua luật hoặc quy trình phê duyệt tổ chức.

| Đầu việc / quyết định | P | L | S | E | Đầu ra bắt buộc |
| --- | :---: | :---: | :---: | :---: | --- |
| Định nghĩa tính năng, mục đích và dữ liệu tối thiểu | **A/R** | C | C | C | Tài liệu mục đích, trường dữ liệu và phương án thay thế |
| Đánh giá căn cứ, thông báo và điều kiện pháp lý | R | **A/R** | C | I | Kết luận có điều kiện, nghĩa vụ và việc chưa xác minh |
| Đánh giá rủi ro an toàn thông tin, thiết kế kiểm soát | C | C | **A/R** | R | Threat model, security requirements, kế hoạch kiểm thử |
| Lập sơ đồ luồng dữ liệu và danh sách nơi lưu | C | C | C | **A/R** | Data flow map được kiểm tra với hệ thống thực |
| Điều phối đánh giá tác động quyền riêng tư khi cần | R | **A/R** | C | C | Hồ sơ PIA/DPIA, phương án giảm thiểu và quyết định |
| Thiết kế lựa chọn và thông báo trong giao diện | **A/R** | C | I | R | UX được rà soát, tiêu chí chấp nhận rõ ràng |
| Triển khai phân quyền, retention, xóa và giám sát | C | C | R | **A/R** | Code/configuration và bằng chứng kiểm thử |
| Đánh giá điều kiện xử lý/chia sẻ với nhà cung cấp | R | **A/R** | C | C | Phạm vi chia sẻ, hợp đồng/điều kiện cần thiết |
| Điều phối quyết định phát hành tính năng | **A/R** | C | C | R | Release checklist, các điều kiện được đáp ứng |
| Ứng phó kỹ thuật khi xảy ra sự cố bảo mật | I | C | **A/R** | R | Biên bản, phạm vi, cô lập và bằng chứng sự cố |
| Đánh giá nghĩa vụ và nội dung thông báo sự cố | C | **A/R** | R | C | Kết luận thông báo, người phê duyệt, bằng chứng |

**Cách dùng:** Điều chỉnh RACI theo cơ cấu thực tế và người được ủy quyền. Cùng một dự án có thể cần thêm bộ phận mua sắm, đầu mối nhà cung cấp, quản trị dữ liệu, DPO, HR hoặc CS. Trong trường hợp một quyết định có hệ quả pháp lý hoặc rủi ro cao vượt thẩm quyền nhóm dự án, phải chuyển đến cấp có quyền chấp thuận theo chính sách tổ chức. Một chữ **A** trong bảng không loại bỏ trách nhiệm hoặc vai trò độc lập mà pháp luật có thể quy định.

### Quy tắc xử lý bất đồng

Khi Product muốn thu thập thêm dữ liệu, Legal chưa xác định được căn cứ, còn Security cho rằng biện pháp kỹ thuật có thể triển khai an toàn:

1. Ghi thành **một quyết định cần xử lý**, kèm mục đích, dữ liệu, ảnh hưởng đến người dùng, lợi ích dự kiến và các giả định.
2. Mỗi đội nêu bằng chứng thuộc chuyên môn của mình, đồng thời chỉ rõ phần chưa đủ thông tin.
3. Đề xuất phương án giảm phạm vi: bỏ trường dữ liệu, dùng dữ liệu tổng hợp, giới hạn người nhận, thay cách đo lường, tạm tắt tùy chọn.
4. Chốt điều kiện bắt buộc và đầu mối phê duyệt; điểm không thể đáp ứng phải được chặn hoặc nâng cấp quyết định theo cơ chế tổ chức.
5. Ghi kết luận có ngày, người chịu trách nhiệm, tài liệu tham chiếu và **điều kiện phải đánh giá lại**. Không dùng “đã được Security duyệt” để thay kết luận về mục đích hoặc căn cứ xử lý.

## 5. Quy trình phối hợp từ đề xuất đến vận hành

```mermaid
flowchart TD
    A["Product mô tả mục đích<br/>và dữ liệu dự kiến"] --> B["Engineering lập luồng dữ liệu<br/>và các tích hợp"]
    B --> C["Legal/Privacy rà soát<br/>nghĩa vụ và rủi ro"]
    B --> D["Security đánh giá<br/>đe dọa và biện pháp"]
    C --> E["Cùng chọn phương án<br/>Privacy by Design"]
    D --> E
    E --> F{"Điều kiện phát hành<br/>đã đáp ứng?"}
    F -->|"Chưa"| G["Sửa thiết kế / xử lý điểm mở<br/>hoặc nâng cấp quyết định"]
    G --> E
    F -->|"Có"| H["QA kiểm thử; Product điều phối<br/>quyết định phát hành"]
    H --> I["Theo dõi vận hành, quyền chủ thể,<br/>retention, sự cố, thay đổi"]
    I -->|"Có thay đổi mục đích / luồng"| A
```

Quy trình này không có ý nghĩa rằng mọi tính năng đều cần một hội đồng lớn. Mức độ rà soát nên **tương xứng với loại dữ liệu, quy mô và rủi ro**, nhưng không bỏ qua việc xác định mục đích và vòng đời dữ liệu.

### Giai đoạn 1 — Tiếp nhận thay đổi và phân loại mức rà soát

Product tạo một yêu cầu chung (*privacy intake*) ngay từ khi viết feature brief. Các thông tin tối thiểu gồm mục tiêu tính năng, nhóm người dùng, dữ liệu cá nhân dự kiến, nguồn dữ liệu, bên nhận, vị trí hệ thống, cách lưu, cách xóa, thay đổi trong thông báo/quyền của chủ thể và lịch triển khai.

Các dấu hiệu nên kích hoạt rà soát chuyên sâu: thêm loại dữ liệu hoặc mục đích mới; xử lý dữ liệu nhạy cảm theo ngữ cảnh áp dụng; theo dõi hành vi, lập hồ sơ hoặc ra quyết định có ảnh hưởng đáng kể; dữ liệu trẻ em hoặc người dễ bị tổn thương; chia sẻ nhà cung cấp mới; chuyển dữ liệu xuyên biên giới; tăng mạnh quy mô; thay đổi thời hạn giữ; bổ sung AI/SDK thu thập dữ liệu. Việc có bắt buộc DPIA hay yêu cầu đặc biệt nào phải được Legal/Privacy xác minh theo quy định liên quan.

### Giai đoạn 2 — Vẽ dữ liệu đang thực sự di chuyển

Engineering/Data xác nhận luồng **thu thập → truyền → xử lý → lưu → chia sẻ → sao chép → truy cập → lưu giữ → xóa**. Cần xét cả trình duyệt/mobile SDK, API, hàng đợi, kho phân tích, log, cache, file xuất, staging, bản sao lưu và nhà cung cấp. Product xác nhận từng luồng phục vụ mục đích nào; Legal/Privacy kiểm tra nghĩa vụ và Security xác định điểm tin cậy, quyền truy cập, cách giám sát.

Đặc biệt phân biệt **bên quyết định mục đích/phương tiện xử lý** và **bên xử lý theo chỉ dẫn** theo pháp luật áp dụng. Hai vai trò này không suy ra chỉ từ tên gọi “đối tác” hoặc “nhà cung cấp”.

### Giai đoạn 3 — Chốt nguyên tắc và kiểm soát ngay trong thiết kế

Sản phẩm đề xuất giảm thu thập và trải nghiệm minh bạch; Legal/Privacy xác định điều kiện cho mục đích, thông báo và quyền cá nhân; Security cùng Engineering đưa ra giới hạn quyền truy cập, bảo vệ dữ liệu ở trạng thái lưu/truyền, tách môi trường, quản lý log, biện pháp xóa và kiểm soát bên thứ ba.

Mỗi quyết định phải chuyển thành **tiêu chí chấp nhận kiểm thử được**. “Tuân thủ quyền riêng tư” là yêu cầu quá mơ hồ; “sự kiện analytics không chứa email và số điện thoại; hành vi tùy chọn chỉ được gửi khi điều kiện xử lý phù hợp đã đáp ứng” là yêu cầu có thể xác minh.

### Giai đoạn 4 — Kiểm tra bằng chứng trước phát hành

QA, kỹ thuật và Security kiểm tra cả hành vi chính và đường biên: quyền truy cập sai, sự kiện log chứa trường cấm, tắt chức năng thu thập bổ sung, retry lỗi xóa, quyền xuất dữ liệu, bên nhận không đúng phạm vi. Product kiểm tra trải nghiệm và thông báo. Legal/Privacy xác nhận các điều kiện pháp lý chưa giải quyết đã được xử lý hoặc chuyển đến cấp có thẩm quyền theo quy trình.

Một danh sách phát hành tốt ghi **bằng chứng**, không chỉ ghi dấu “đã review”. Ví dụ: liên kết tài liệu luồng dữ liệu phiên bản cuối, test case và kết quả, bản thông báo áp dụng, điều kiện nhà cung cấp, mục đích/căn cứ đã xác minh, quyết định các điểm mở.

### Giai đoạn 5 — Vận hành và tái đánh giá

Sau triển khai, theo dõi lỗi phân quyền, việc truy cập dữ liệu, thời hạn xóa, yêu cầu của chủ thể, thay đổi bên thứ ba, bản cập nhật SDK và các phản ánh từ người dùng. Khi dữ liệu chuyển sang mục đích khác hoặc tính năng thay đổi, quay lại quy trình intake. Quyền riêng tư là **công việc liên tục**, không phải tấm giấy chứng nhận một lần.

## 6. Tình huống thực hành: thêm SDK phân tích hành vi

Một đội sản phẩm muốn biết người dùng bỏ dở ở bước nào trong quy trình mở tài khoản. Nhà cung cấp SDK đề xuất tự thu IP, mã thiết bị, thời điểm, đường dẫn trang và chuỗi thao tác; SDK có thể gửi dữ liệu đến hạ tầng của nhà cung cấp ngoài hệ thống hiện tại. Mục tiêu sản phẩm là cải thiện tỷ lệ hoàn tất.

### 6.1. Buổi rà soát đầu tiên: mỗi nhóm cần làm gì?

| Nhóm | Câu hỏi cần giải quyết | Phương án hoặc bằng chứng mong muốn |
| --- | --- | --- |
| **Product** | Cần đo những bước nào? Có cần liên kết đến từng người không? | Chỉ số theo bước, ưu tiên sự kiện tổng hợp không kèm định danh |
| **Engineering/Data** | SDK thu dữ liệu mặc định nào? Có thể tắt trường, dùng proxy hoặc đo phía máy chủ không? | Data flow, sample payload đã kiểm tra, danh sách điểm gửi |
| **Legal/Privacy** | Mục đích đo lường có được xác định riêng không? Căn cứ, thông báo và cơ chế lựa chọn theo quy định áp dụng thế nào? | Danh sách điều kiện cần hoàn thành; kết luận về PIA/DPIA nếu liên quan |
| **Security** | Khóa SDK, domain nhận, quyền truy cập dashboard, khả năng trích xuất và bảo vệ dữ liệu có rủi ro gì? | Threat model, đánh giá nhà cung cấp, chính sách quyền tối thiểu |
| **QA/Operations** | Có thể chứng minh rằng chỉ sự kiện được phép mới được gửi không? Ai giám sát sau cập nhật SDK? | Kiểm thử network payload và kế hoạch phát hiện dữ liệu ngoài dự kiến |

**Thiết kế ban đầu cần xem lại:** gửi cả email và mã thiết bị của người dùng qua SDK để nhóm phân tích phân biệt phễu đăng ký. Những định danh này có thể vượt nhu cầu đo tỷ lệ hoàn tất và tăng khả năng theo dõi một cá nhân.

**Phương án được cân nhắc:** thu các sự kiện “bắt đầu”, “qua bước”, “hoàn tất” bằng mã phiên ngắn hạn nếu cần cho phân tích, tránh gửi email/tên/số điện thoại vào payload, xem xét dữ liệu tổng hợp, giới hạn thời hạn giữ và quyền truy cập. Nếu mục đích và quy định áp dụng đòi hỏi điều kiện riêng trước khi thu thập, chỉ bật xử lý sau khi điều kiện đã được thỏa mãn. Nhóm phải xác minh cấu hình và chính sách nhà cung cấp thực tế, không tin tuyệt đối vào mô tả marketing của SDK.

```mermaid
flowchart LR
    U["Người dùng"] --> F["Giao diện đăng ký"]
    F --> A["API nghiệp vụ<br/>dữ liệu cần cho tài khoản"]
    A --> DB[("Kho tài khoản")]
    F --> M["Sự kiện đo lường<br/>đã giảm định danh"]
    M --> AG["Kho số liệu<br/>giới hạn truy cập"]
    AG --> R["Báo cáo theo bước"]
```

Sơ đồ là một **phương án thiết kế mẫu**, không mặc định mọi hệ thống được phép thu thập sự kiện ở client. Cần xét liệu thông tin về phiên hoặc tổ hợp sự kiện còn giúp nhận dạng một người không; nếu có, tiếp tục áp dụng các yêu cầu bảo vệ dữ liệu cá nhân phù hợp.

### 6.2. Quyết định có điều kiện và tiêu chí chấp nhận

Một biên bản quyết định có thể ghi:

> *Mục đích được đề xuất:* Đo tỷ lệ bỏ dở theo từng bước đăng ký để tối ưu luồng.  
> *Giới hạn thiết kế:* Không gửi email, họ tên, số điện thoại, token xác thực hoặc nội dung biểu mẫu sang nền tảng phân tích; chỉ dùng các trường đã được phê duyệt.  
> *Điều kiện trước phát hành:* Legal/Privacy hoàn tất đánh giá mục đích, căn cứ và thông báo theo quy định áp dụng; Security xác minh nơi nhận, hợp đồng/kiểm soát cần thiết và quyền truy cập; Engineering/QA cung cấp bản ghi payload kiểm thử; Product xác nhận lựa chọn trong giao diện nếu cần.  
> *Điểm mở:* Xác minh cơ chế giữ/xóa dữ liệu ở nhà cung cấp, khả năng SDK tự thêm trường sau cập nhật và việc có phải thực hiện DPIA hay không.  
> *Quyết định:* Chỉ phát hành khi các điều kiện bắt buộc đã được giải quyết và người có thẩm quyền theo quy trình nội bộ chấp thuận.

Ca kiểm thử then chốt:

1. Đăng ký bằng dữ liệu thử nghiệm; kiểm tra toàn bộ yêu cầu mạng, payload và log để bảo đảm không lộ trường bị cấm.
2. Kiểm tra các nhánh trạng thái, cấu hình và lựa chọn phù hợp; điều kiện chưa đáp ứng thì không gửi sự kiện thuộc phạm vi hạn chế.
3. Dùng một tài khoản nhân viên không có quyền phân tích; xác minh không xem hoặc xuất được dữ liệu chi tiết.
4. Thử quy trình xử lý yêu cầu truy cập/xóa trong phạm vi áp dụng; xác định nơi dữ liệu đã được sao chép và khả năng hỗ trợ của nhà cung cấp.
5. Kiểm tra thay đổi cấu hình/phiên bản SDK có phát sinh trường mới; có chốt kiểm soát để chặn phát hành khi thay đổi không được duyệt.

### 6.3. Khi phát sinh bất đồng về tiến độ

Product muốn phát hành trong tuần; Legal/Privacy thiếu thông tin về việc chuyển dữ liệu của nhà cung cấp; Security đã kiểm tra SDK không có lỗ hổng nghiêm trọng. Kết luận hợp lý là **giải quyết điểm thiếu thông tin hoặc dùng giải pháp đo lường khác đáp ứng điều kiện**, rồi mới quyết định phát hành. Kết quả đánh giá lỗ hổng không thay thế việc xác minh luồng nhận và điều kiện chia sẻ dữ liệu.

## 7. Phối hợp trong những tình huống vận hành thường gặp

### 7.1. Tiếp nhận yêu cầu của chủ thể dữ liệu

Khi một người yêu cầu xem, sửa, hạn chế xử lý hoặc xóa dữ liệu, cần có đầu mối tiếp nhận rõ ràng. Support/Product điều phối giao tiếp và trạng thái; Legal/Privacy làm rõ quyền, ngoại lệ và thời hạn theo quy định áp dụng; Engineering xác định bản ghi ở mọi hệ thống và thực hiện các thao tác; Security kiểm soát xác minh danh tính ở mức phù hợp, phân quyền và tránh tiết lộ dữ liệu cho sai người. Việc chứng minh đã xử lý phải cân bằng với **giảm thiểu bằng chứng lưu lại**.

```mermaid
sequenceDiagram
    participant C as Người yêu cầu
    participant P as Support/Product
    participant L as Legal/Privacy
    participant E as Engineering
    participant S as Security
    C->>P: Gửi yêu cầu liên quan dữ liệu
    P->>S: Xác định cách xác minh danh tính phù hợp
    P->>L: Xác định phạm vi và điều kiện thực hiện
    L-->>P: Hướng dẫn quyền, ngoại lệ, thời hạn
    P->>E: Giao yêu cầu đã xác minh và đủ điều kiện
    E-->>P: Kết quả ở kho chính, hệ thống phụ, bên nhận
    P-->>C: Phản hồi theo quy trình áp dụng
```

Không yêu cầu người dùng cung cấp dữ liệu định danh bổ sung quá mức khi đã có cách xác minh phù hợp. Không cam kết mọi yêu cầu xóa đều được đáp ứng vô điều kiện; một số dữ liệu có thể cần giữ theo nghĩa vụ hợp lệ, với phạm vi và lý do được giải thích.

### 7.2. Lưu giữ, xóa và khôi phục dữ liệu

Product xác nhận thời điểm nghiệp vụ kết thúc; Legal/Privacy xác định điều kiện lưu giữ, nghĩa vụ và ngoại lệ; Engineering thiết kế job hết hạn, xóa tại cơ sở dữ liệu và hệ thống phụ; Security kiểm tra quyền vận hành, dấu vết, bản sao lưu và tránh khôi phục nhầm dữ liệu đã được xóa. Nhà cung cấp liên quan cần có kênh nhận hướng dẫn xóa và bằng chứng khi phù hợp.

Ví dụ, dữ liệu đăng ký sự kiện đã hết mục đích sử dụng nhưng vẫn còn trong file CSV do nhân viên tải về. Chỉ xóa bảng chính là chưa đủ. Các nhóm phải kiểm tra nơi xuất file, quyền tải về, thời hạn lưu và khả năng dọn dẹp ở các vị trí thực tế. Thời hạn retention không có một con số đúng cho mọi tổ chức: cần chứng minh mục đích, căn cứ và thời điểm bắt đầu tính, rồi kiểm thử triển khai.

### 7.3. Chia sẻ dữ liệu với đối tác và nhà cung cấp

Product giải thích vì sao cần đối tác và dữ liệu nào phải gửi. Legal/Privacy đánh giá vai trò các bên, phạm vi sử dụng, thông báo, hợp đồng và điều kiện chuyển giao theo quy định. Security xem xét kiểm soát truy cập, mã hóa, giám sát, cam kết xử lý sự cố và quyền quản trị. Engineering chứng minh luồng gửi thực, hạn chế trường trong API và phương án dừng chia sẻ/xóa khi kết thúc hợp đồng.

Không đánh đồng “bên thứ ba có chứng chỉ bảo mật” với “được phép nhận toàn bộ dữ liệu”. Phải kiểm chứng đồng thời **mục đích – tính cần thiết – điều kiện xử lý – kiểm soát – khả năng kết thúc vòng đời**.

### 7.4. Sự cố có thể ảnh hưởng đến dữ liệu cá nhân

Phối hợp khi có cảnh báo tài khoản nhân viên xuất bất thường danh sách khách hàng:

| Đầu mối | Công việc ngay khi có thông tin | Bằng chứng cần lưu |
| --- | --- | --- |
| Security / Incident Response | Cô lập phạm vi, giữ bằng chứng có kiểm soát, xác định loại truy cập và dữ liệu liên quan | Dấu vết truy cập, diễn biến, phạm vi và kết quả giảm thiểu |
| Engineering / Operations | Chặn đường truy cập, sửa lỗi, xác minh số bản ghi và hệ thống liên quan, hỗ trợ khôi phục an toàn | Mã thay đổi, nhật ký vận hành, dữ liệu kiểm chứng được phân quyền |
| Legal / Privacy | Đánh giá sự kiện có thuộc loại phải thông báo hay không, cơ quan/cá nhân nào, thời hạn và nội dung theo quy định áp dụng | Đánh giá pháp lý, quyết định, người có thẩm quyền, mốc thời gian |
| Product / Customer Support | Chuẩn bị giao tiếp phù hợp với người dùng, xử lý ảnh hưởng tới chức năng và hỗ trợ yêu cầu sau sự cố | Thông điệp đã được duyệt, kênh hỗ trợ, phản hồi đã xử lý |

**Một trục thời gian và một hồ sơ sự cố chung** giúp các nhóm không dùng số liệu khác nhau. Security ưu tiên cô lập và điều tra; Legal/Privacy không chờ hệ thống “hoàn toàn ổn” mới bắt đầu đánh giá nghĩa vụ; Product chỉ gửi thông báo ra ngoài theo thẩm quyền và thông tin đã được xác minh. Thời hạn thông báo phải được kiểm tra theo quy định áp dụng, không tự suy ra một mốc giờ chung cho mọi sự cố.

## 8. Mẫu tài liệu phối hợp dùng ngay trong dự án

### 8.1. Mẫu phiếu tiếp nhận (Privacy Intake)

```yaml
feature: "Phân tích tỷ lệ hoàn tất đăng ký"
product_owner: "<nguoi phu trach>"
purpose: "Đo số lượt hoàn tất theo từng bước"
affected_people: ["Người tạo tài khoản"]
personal_data: ["Mã phiên nếu có", "Sự kiện theo bước"]
necessary_fields: ["Mã bước", "Loại sự kiện", "Thời gian"]
data_sources: ["Giao diện đăng ký"]
data_recipients: ["Kho phân tích nội bộ hoặc nhà cung cấp đã rà soát"]
storage_and_access: "<vi tri, phan quyen, kiem soat>"
retention_and_deletion: "<dieu kien, thoi han duoc phe duyet, noi xoa>"
user_notice_and_rights: "<thong bao, kenh yeu cau, lua chon neu can>"
third_parties_or_transfers: "<nha cung cap, khu vuc xu ly, diem can xac minh>"
privacy_review: "<nguoi phu trach, danh gia can thuc hien>"
security_review: "<nguoi phu trach, rui ro va bien phap>"
decision: "<approved_with_conditions | rework | deferred>"
open_items: ["<viec can xac minh, nguoi phu trach, han xu ly>"]
```

Mẫu này chỉ là cấu trúc ghi nhận thông tin; mỗi trường cần được điền từ hệ thống thực. Không đưa dữ liệu cá nhân thật hoặc bí mật hệ thống vào tài liệu đào tạo.

### 8.2. Mẫu nhật ký quyết định (Decision Log)

| Trường | Cần ghi |
| --- | --- |
| **Decision ID / ngày** | Mã thay đổi, thời điểm và phiên bản tài liệu |
| **Vấn đề** | Quyết định gì đang bị chặn, nguyên nhân và hậu quả nếu trì hoãn |
| **Phương án** | Các cách xử lý; có bao gồm phương án không thu hoặc giảm dữ liệu hay không |
| **Phân tích ba góc nhìn** | Product: lợi ích/UX; Legal: điều kiện; Security: rủi ro/kiểm soát |
| **Quyết định và thẩm quyền** | Phương án chọn, điều kiện bắt buộc, người có quyền phê duyệt |
| **Bằng chứng** | Data flow, đánh giá tác động nếu cần, test report, hợp đồng, thông báo |
| **Rủi ro còn lại** | Rủi ro đối với cá nhân và phương án giảm thiểu; chủ sở hữu |
| **Khi nào đánh giá lại** | Thay đổi mục đích, loại dữ liệu, nhà cung cấp, quy mô, cấu hình hoặc luật áp dụng |

Hồ sơ quyết định phải đủ ngắn để nhóm cập nhật thường xuyên và đủ rõ để một người mới hiểu tại sao hệ thống đang xử lý dữ liệu như hiện tại.

### 8.3. Checklist trước khi phát hành

- [ ] Mục đích xử lý được mô tả cụ thể và từng trường dữ liệu đã được hỏi về tính cần thiết.
- [ ] Có bản đồ dữ liệu được Engineering xác minh, gồm log, cache, bản sao và bên thứ ba.
- [ ] Legal/Privacy đã xem xét căn cứ, thông báo, quyền chủ thể và nhu cầu PIA/DPIA theo bối cảnh.
- [ ] Security đã xác định kịch bản rủi ro, phân quyền, biện pháp và bằng chứng kiểm thử.
- [ ] Các điều kiện chia sẻ/chuyển giao và giới hạn sử dụng của nhà cung cấp đã được xử lý.
- [ ] Thời hạn lưu, cơ chế xóa và ngoại lệ có chủ sở hữu, được kiểm thử ở các hệ thống liên quan.
- [ ] QA đã kiểm tra hành vi thực tế: dữ liệu nào gửi đi, ai đọc được, yêu cầu từ cá nhân hoạt động thế nào.
- [ ] Các điểm còn mở có người xử lý, hạn hoàn thành và thẩm quyền quyết định rõ ràng.
- [ ] Người phụ trách sau phát hành biết theo dõi và kích hoạt rà soát lại khi hệ thống thay đổi.

## 9. Thiết kế cách làm việc hiệu quả giữa các nhóm

### Thống nhất nhịp phối hợp

Một quy trình thực dụng có thể gồm: **15–30 phút intake** khi khởi tạo yêu cầu; rà soát chuyên môn song song cho các vấn đề được xác định; một buổi quyết định ngắn với các đầu mối có thẩm quyền nếu tồn tại điểm chưa thống nhất; kiểm thử bằng chứng tại release gate; và rà soát định kỳ với các thay đổi về dữ liệu, nhà cung cấp hoặc sự cố. Thời gian là ví dụ vận hành, không phải SLA bắt buộc.

Thay vì chuyển qua lại nhiều tài liệu tách rời, hãy giữ **một nguồn thông tin thống nhất**: mục đích, sơ đồ luồng, điều kiện Legal/Privacy, yêu cầu Security, tiêu chí QA, rủi ro còn lại và quyết định. Mọi nhận xét phải có chủ sở hữu và tác động tới một hành động cụ thể. Khi một nhóm thay đổi giả định, cập nhật cùng một hồ sơ và thông báo các nhóm liên quan.

### Chọn số đo phản ánh hiệu quả thật

| Chỉ số có thể theo dõi | Ý nghĩa | Cảnh báo khi diễn giải |
| --- | --- | --- |
| Tỷ lệ thay đổi dữ liệu được intake trước thiết kế | Mức độ phát hiện sớm, giảm sửa muộn | Không cổ vũ điền phiếu hình thức chỉ để đạt tỷ lệ |
| Tỷ lệ điều kiện privacy/security đã có bằng chứng trước phát hành | Khả năng chuyển yêu cầu thành kiểm soát | Chất lượng bằng chứng quan trọng hơn số checkbox |
| Thời gian xử lý điểm mở và số điểm mở quá hạn | Khả năng phối hợp và có chủ sở hữu | Không ép đóng những rủi ro chưa được giải quyết |
| Tỷ lệ job hết hạn/xóa thành công, lỗi và thời gian phục hồi | Khả năng thực thi vòng đời dữ liệu | Cần kiểm tra cả hệ thống phụ và nhà cung cấp |
| Tỷ lệ yêu cầu của chủ thể được xử lý đúng điều kiện/thời hạn | Khả năng vận hành quyền dữ liệu | Thời hạn và ngoại lệ phụ thuộc quy định áp dụng |
| Số thay đổi SDK/đối tác được rà soát lại | Khả năng quản lý phát sinh mới | Nhiều lượt rà soát có thể do kiểm soát tốt, không luôn là dấu hiệu xấu |

Chỉ số chỉ giúp tìm xu hướng và điểm nghẽn. Một tổ chức không thể chứng minh tuân thủ chỉ bằng việc có tỷ lệ hoàn thành checklist cao.

## 10. Sai lầm phối hợp thường gặp và cách khắc phục

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Gọi Legal và Security ngay trước ngày ra mắt | Khó thay đổi thiết kế khi đã tốn chi phí xây dựng | Intake từ lúc viết yêu cầu và rà soát theo rủi ro |
| Product viết mục đích “cải thiện trải nghiệm” quá rộng | Không kiểm chứng được nhu cầu dữ liệu và việc tái sử dụng | Viết mục đích gắn chức năng, dữ liệu và kết quả cụ thể |
| Security chỉ đánh giá lỗ hổng bên thứ ba | Bỏ sót câu hỏi chia sẻ dữ liệu có phù hợp không | Kết hợp rà soát mục đích/căn cứ, nhà cung cấp, luồng và biện pháp |
| Legal chỉ chuyển một văn bản luật, không nêu điều kiện triển khai | Engineering không biết phải viết code và test gì | Chuyển nghĩa vụ thành hành vi, tiêu chí chấp nhận và điều kiện có người phụ trách |
| Engineering dựa vào sơ đồ cũ | Bỏ sót log, SDK, file CSV, nhà cung cấp mới | Kiểm tra data flow và payload thật khi thay đổi |
| Phê duyệt miệng, không có decision log | Không rõ ai chịu trách nhiệm và lúc nào phải tái đánh giá | Lưu kết luận, điều kiện, bằng chứng, chủ sở hữu và trigger đánh giá lại |
| Coi xóa tài khoản là xóa toàn bộ dữ liệu | Bản sao tồn tại ở log, cache, báo cáo và backup | Thiết kế vòng đời và thử nghiệm trên từng nơi lưu |
| Mỗi nhóm tự gửi thông báo sự cố khác nhau | Thông tin mâu thuẫn, chậm quyết định và có thể ảnh hưởng cá nhân | Hồ sơ sự cố chung, đầu mối được phân quyền và thông điệp kiểm chứng |

## 11. Bài tập nhóm: giải quyết một thay đổi có mâu thuẫn

**Bối cảnh:** Một ứng dụng học trực tuyến muốn đề xuất nội dung phù hợp với học viên. Product đề xuất lưu lịch sử xem bài 24 tháng và gửi sự kiện từng người cho nhà cung cấp phân tích mới. Legal/Privacy chưa rõ căn cứ của mục đích cá nhân hóa và quy tắc chuyển dữ liệu; Security phát hiện nhà cung cấp cho phép chia sẻ tài khoản quản trị chung; Engineering cho biết có thể tính gợi ý từ lịch sử ngắn hơn trong hệ thống nội bộ.

Chia nhóm theo bốn vai trò Product, Legal/Privacy, Security và Engineering/QA. Hoàn thành lần lượt:

1. **Xác định mục đích:** Viết tối đa hai câu nêu rõ lợi ích tính năng, mục đích xử lý và nhóm người bị ảnh hưởng; tách hoạt động cá nhân hóa khỏi vận hành học tập bắt buộc.
2. **Giảm dữ liệu:** Đề xuất ít nhất hai phương án, trong đó một phương án không chia sẻ dữ liệu cấp cá nhân với nhà cung cấp; ghi rõ ưu và nhược điểm.
3. **Kiểm soát và nghĩa vụ:** Liệt kê những điều kiện Legal/Privacy phải xác minh và ba kiểm soát Security cần kiểm chứng, bao gồm việc loại bỏ tài khoản dùng chung.
4. **RACI và bằng chứng:** Giao đầu mối cho mục đích, căn cứ, thiết kế luồng, triển khai, kiểm thử và quyết định phát hành. Mỗi việc có một đầu ra kiểm chứng.
5. **Quyết định:** Chọn *sửa thiết kế*, *hoãn để bổ sung điều kiện*, hoặc *triển khai khi đủ bằng chứng*. Viết decision log ngắn gồm rủi ro đối với học viên, người có thẩm quyền và mốc đánh giá lại.

**Gợi ý đánh giá:** Một phương án tốt sẽ chứng minh được nhu cầu cá nhân hóa mà không mặc định giữ 24 tháng hoặc chuyển toàn bộ lịch sử; giải quyết quyền truy cập quản trị; không tự khẳng định tính hợp lệ khi chưa xác minh; và có đường kiểm thử, lưu giữ, xóa, xử lý quyền học viên trên toàn bộ luồng. Không có một câu trả lời kỹ thuật duy nhất cho mọi tổ chức.

## 12. Tự kiểm tra kiến thức

Hãy trả lời bằng một ví dụ cụ thể, tránh chỉ nhắc lại thuật ngữ:

1. Một dịch vụ mã hóa dữ liệu tốt nhưng thu số điện thoại không cần thiết. Security và Privacy cần hỏi những câu khác nhau như thế nào?
2. Vì sao Product phải chịu trách nhiệm nêu mục đích trước khi Legal/Privacy đánh giá nghĩa vụ?
3. Khi tích hợp SDK mới, ai cần làm rõ những dữ liệu gửi đi, hợp đồng, phân quyền và kiểm thử payload?
4. RACI có giúp một nhóm bỏ qua điều kiện pháp lý hoặc thẩm quyền tổ chức không? Vì sao?
5. Nếu người dùng yêu cầu xóa dữ liệu nhưng hệ thống có backup và bên thứ ba, cần phối hợp những đầu mối nào?
6. Khi xảy ra sự cố dữ liệu cá nhân, vì sao đánh giá thông báo và điều tra kỹ thuật phải diễn ra phối hợp từ sớm?
7. Một quyết định phát hành có điểm mở nên chứa tối thiểu những bằng chứng và điều kiện nào?

**Đáp án định hướng:** (1) Security xét truy cập/bảo vệ, Privacy xét tính cần thiết/mục đích; (2) nếu không rõ mục đích sẽ không đánh giá đúng việc xử lý; (3) Product, Engineering, Legal/Privacy, Security và QA có đầu việc khác nhau; (4) không, RACI chỉ phân trách nhiệm nội bộ; (5) Product/Support, Legal/Privacy, Engineering, Security và nhà cung cấp; (6) bảo toàn bằng chứng, xác định phạm vi, nghĩa vụ và thông điệp cần chung dữ kiện; (7) mục đích, luồng dữ liệu, điều kiện, kiểm thử, quyết định, người phê duyệt, rủi ro còn lại và kích hoạt đánh giá lại.

## 13. Ghi nhớ để áp dụng vào công việc

Phối hợp hiệu quả bắt đầu bằng một câu hỏi chung: **“Dữ liệu này cần cho mục đích nào, được xử lý ra sao và ai bị ảnh hưởng?”** Product xác định nhu cầu và trải nghiệm; Legal/Privacy xác định nghĩa vụ, điều kiện và quyền của cá nhân; Security xác định rủi ro kỹ thuật và kiểm soát; Engineering/QA hiện thực hóa và chứng minh hành vi hệ thống.

Khi bốn dòng thông tin — **mục đích, nghĩa vụ, biện pháp và bằng chứng** — được ghi cùng một hồ sơ xuyên suốt từ thiết kế đến vận hành, tổ chức có thể kiểm soát tốt hơn việc thu thập tối thiểu, minh bạch, quyền của chủ thể, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư. Các quyết định cần được xem lại mỗi khi thay đổi dữ liệu, mục đích hoặc cách vận hành; chính việc duy trì phối hợp làm cho *Privacy by Design* trở thành thực tiễn.
