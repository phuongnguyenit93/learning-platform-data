# Phòng vệ nhiều lớp và giới hạn của việc chỉ dựa vào một biện pháp

> **Chương:** An toàn thông tin  
> **Định hướng:** Xây dựng tư duy *defense in depth*: mỗi biện pháp kiểm soát có mục đích, phạm vi và những cách thất bại riêng; độ tin cậy đến từ sự phối hợp những lớp bổ sung nhau, khả năng kiểm chứng, phát hiện và phục hồi. Bài học liên kết bảo mật ứng dụng với lập trình, hệ điều hành, mạng, cơ sở dữ liệu và vận hành dịch vụ phân tán.

Một ứng dụng thư viện đã bật HTTPS. Nhóm phát triển kết luận rằng thông tin phiếu mượn đã được bảo vệ. Nhưng nếu API đọc `GET /loans/LN-104` chỉ kiểm tra người gọi **đã đăng nhập**, rồi trả phiếu của bất kỳ thành viên nào theo ID, thì dữ liệu vẫn có thể bị lộ **trên một kết nối HTTPS hoàn toàn hợp lệ**. HTTPS đã làm đúng việc bảo vệ kênh truyền; chính việc xem nó như giải pháp cho *mọi* rủi ro mới là sai.

Tương tự, một ứng dụng có firewall nhưng dùng tài khoản database toàn quyền; có antivirus nhưng cho file upload làm cạn RAM; có backup nhưng chưa thử khôi phục; có audit logs nhưng không ai theo dõi cảnh báo. Mỗi biện pháp đều có giá trị, nhưng **một biện pháp không thể thay thế những trách nhiệm khác**.

**Phòng vệ nhiều lớp** (*defense in depth*) là cách thiết kế các kiểm soát ở những điểm khác nhau của hệ thống sao cho khi một lớp bị vượt qua, bị cấu hình sai hoặc không áp dụng được, các lớp khác vẫn có cơ hội **ngăn, giới hạn, phát hiện hoặc giúp phục hồi hậu quả**. Không có tập hợp lớp nào bảo đảm an toàn tuyệt đối; điều quan trọng là chỉ ra được các giả định, sự phụ thuộc và rủi ro còn lại.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **phòng vệ nhiều lớp** và khác biệt giữa thêm nhiều công cụ với thiết kế những kiểm soát **bổ sung chức năng**.
2. Phân biệt biện pháp **ngăn ngừa**, **giới hạn tác động**, **phát hiện**, **ứng phó** và **khôi phục**.
3. Mô tả một đường tấn công tiềm tàng từ **điểm vào → quyền thực thi → tài sản**, rồi xác định lớp kiểm soát ở từng chặng.
4. Giải thích vì sao HTTPS, firewall, WAF, xác thực, antivirus, mã hóa, backup hoặc kiểm thử tự động **không thể đứng một mình**.
5. Phân biệt **authentication**, **authorization theo đối tượng**, **giới hạn đặc quyền**, **ràng buộc dữ liệu** và **audit**.
6. Phân tích **sự cố chung nguồn** (*common-mode failure*), các lớp bảo vệ cùng phụ thuộc một định danh hoặc cùng cấu hình sai và hiện tượng “nhiều lớp trên giấy”.
7. Chọn các lớp phù hợp cho web API, dữ liệu cá nhân, file upload, mạng nội bộ, database, message broker và pipeline CI/CD.
8. Phân biệt **tính bí mật, toàn vẹn, sẵn sàng** với khả năng phát hiện và khả năng phục hồi.
9. Viết **security invariants**, kiểm thử một biện pháp thất bại có kiểm soát và xác nhận lớp tiếp theo có hoạt động.
10. Đánh giá hiệu quả giảm rủi ro, chi phí, độ phức tạp, khả năng vận hành và rủi ro còn lại mà không giả định số lớp càng nhiều càng tốt.
11. Ứng dụng vào hệ thống quản lý thư viện: đăng nhập, đọc phiếu, tạo phiếu, tải ảnh, gửi thông báo, backup và triển khai phiên bản mới.
12. Thực hiện các bài tập phân loại, chọn biện pháp, phản biện kiến trúc và lập bảng kiểm vận hành.

## 2. Bản chất của phòng vệ nhiều lớp

Hình dung một hệ thống nhận request từ Internet, thực thi logic nghiệp vụ và truy vấn database.

```mermaid
flowchart LR
    C["Client không tin cậy"] --> E["Edge / Gateway"]
    E --> A["Ứng dụng / API"]
    A --> DB[("Database")]
    E -.-> OBS["Quan sát / cảnh báo"]
    A -.-> OBS
    DB -.-> BK["Backup / phục hồi"]
    DB -.-> OBS
```

Các biện pháp khác nhau bảo vệ những điều khác nhau:

- **Edge:** giới hạn kích cỡ và tần suất request, bảo vệ kết nối và áp chính sách truy cập đường vào.
- **Ứng dụng:** xác thực danh tính, kiểm tra quyền đối với bản ghi, validate payload, thực thi quy tắc nghiệp vụ.
- **Database:** tài khoản có quyền tối thiểu, ràng buộc, transaction, chính sách truy cập dữ liệu theo cơ chế thích hợp.
- **Quan sát:** phát hiện dấu hiệu bất thường, cung cấp bằng chứng cho điều tra và giúp xác định phạm vi.
- **Backup và phục hồi:** giảm tác hại của hỏng thiết bị, xóa nhầm hay dữ liệu bị sửa sai.

Đây không phải một chuỗi mà **mọi request luôn phải đi qua đúng năm thiết bị**. Một số lớp là quy tắc trong code, một số là cơ chế hạ tầng, một số là quy trình con người. Điều quan trọng là chúng bảo vệ cùng tài sản từ **những góc khác nhau**.

### 2.1. “Nhiều lớp” khác “nhiều sản phẩm”

Ba WAF có cùng quy tắc cấu hình có thể cùng bỏ sót một lỗi phân quyền ở API. Một WAF, một kiểm tra object-level authorization trong ứng dụng và một chính sách quyền DB được cấu hình đúng có thể đem lại **ba loại tác dụng khác nhau**.

Tuy nhiên, việc bổ sung lớp chỉ có ích nếu:

1. Lớp đó giải quyết một kịch bản rủi ro xác định.
2. Nó nằm ở nơi có đủ **thông tin và quyền** để thực thi kiểm soát.
3. Nó được bật, duy trì và kiểm chứng bằng bằng chứng phù hợp.
4. Cách thất bại của nó không hoàn toàn trùng với các lớp còn lại.
5. Nó không tạo ra tác dụng phụ không thể chấp nhận về chức năng, hiệu năng hoặc vận hành.

### 2.2. Những thứ cần phân biệt

| Thuật ngữ | Nghĩa | Câu hỏi |
| --- | --- | --- |
| **Control** | Biện pháp kiểm soát cụ thể. | Nó chặn, giảm, phát hiện hay phục hồi điều gì? |
| **Layer** | Vị trí hoặc chức năng bảo vệ. | Nó áp dụng ở browser, gateway, API, DB hay nơi khác? |
| **Trust boundary** | Ranh giới thay đổi quyền và mức tin cậy. | Khi vượt ranh giới, ai/điều gì cần được xác minh? |
| **Attack path** | Chuỗi bước có thể dẫn đến hậu quả. | Nếu qua được một lớp, đường tiếp theo là gì? |
| **Residual risk** | Rủi ro còn lại sau các biện pháp. | Điều gì vẫn có thể xảy ra? |
| **Defense in depth** | Phối hợp kiểm soát để giảm sự phụ thuộc vào một điểm. | Một lớp thất bại có lớp khác phát hiện/giảm hậu quả không? |

### 2.3. Một security invariant xuyên các lớp

Ví dụ:

> Thành viên A không được đọc thông tin riêng của phiếu mượn thuộc thành viên B, kể cả khi A có token hợp lệ và biết chính xác ID phiếu.

Đây là **mục tiêu phải đúng**. Những lớp có thể hỗ trợ:

1. Gateway xác thực token và giới hạn request.
2. API xác định danh tính A và kiểm tra quyền trên phiếu.
3. Truy vấn DB giới hạn theo owner/tenant hoặc chính sách DB tương ứng.
4. Response chỉ có trường được phép, cache không trộn hai người dùng.
5. Audit ghi lại truy cập bị từ chối theo policy.

Không lớp nào thay hoàn toàn lớp khác: **giới hạn request** không biết A có quyền trên phiếu B hay không, và **audit** không ngăn dữ liệu bị đọc ngay lúc yêu cầu.

## 3. Bắt đầu từ tài sản, mục tiêu và mô hình đe dọa

Phòng vệ nhiều lớp không nên được thiết kế bằng cách mua ngẫu nhiên nhiều công cụ. Hãy bắt đầu từ những điều cần bảo vệ.

### 3.1. Ba mục tiêu CIA

| Mục tiêu | Ví dụ tài sản | Biện pháp có thể bổ sung nhau |
| --- | --- | --- |
| **Confidentiality — bí mật** | Email, lịch sử mượn, access token. | Authz, tối thiểu hóa dữ liệu, TLS, phân quyền storage, redaction logs. |
| **Integrity — toàn vẹn** | Phiếu mượn, tồn kho, trạng thái thanh toán. | Validation, transaction, ràng buộc DB, giới hạn quyền sửa, audit/reconciliation. |
| **Availability — sẵn sàng** | API, DB, khả năng mượn sách. | Quotas, rate limit, resource budgets, failover, backup/restore, giám sát. |

Một biện pháp có thể hỗ trợ nhiều mục tiêu nhưng không giải quyết mọi mục tiêu. TLS thường bảo vệ **bí mật và tính toàn vẹn của dữ liệu trên kênh truyền và xác thực endpoint** theo cấu hình. Nó không tự bảo đảm dữ liệu đúng nghiệp vụ trong DB hoặc API luôn sẵn sàng.

### 3.2. Tài sản không chỉ là thông tin

Ngoài dữ liệu, tài sản còn gồm:

- Khả năng gọi API có đặc quyền và thao tác admin.
- Khóa mã hóa và bí mật phục vụ xác thực.
- Thời gian phục vụ và năng lực xử lý của hệ thống.
- Độ chính xác của quy tắc nghiệp vụ.
- Nguồn code, artifact phát hành và quyền triển khai.
- Nhật ký/bằng chứng điều tra và khả năng khôi phục.

Một access token có quyền deploy có thể có **phạm vi tác động** rộng hơn một hồ sơ người dùng đơn lẻ; ưu tiên kiểm soát phải tính tới khả năng lan sang thành phần khác.

### 3.3. Một kịch bản đe dọa có thể hành động

```text
Tài sản: phiếu mượn và thông tin cá nhân
Tác nhân: thành viên hợp lệ nhưng không sở hữu phiếu
Điểm vào: GET /api/v1/loans/{loan_id}
Khả năng: thay path ID, gửi lại request với token của chính mình
Điểm yếu giả định: handler đọc theo ID mà không kiểm tra owner
Hậu quả: lộ dữ liệu của người khác
Lớp có thể ngăn: object-level authz và truy vấn có owner scope
Lớp hỗ trợ: gateway auth, rate limit, response minimization, audit
Kiểm chứng: test token A đọc phiếu B và các đường export/cache liên quan
```

Chỉ nhìn thấy một endpoint công khai **không chứng minh** endpoint ấy có lỗi. Kịch bản nói rõ điều kiện cần kiểm tra; code, cấu hình và test mới cho biết điểm yếu có tồn tại hay không.

### 3.4. Phòng vệ phải theo đường đi của dữ liệu

Một request có thể đi:

```text
Browser -> Gateway -> Loan API -> Loan DB
                             |        |
                             v        v
                        Event broker  Read replica / backup
                             |
                             v
                        Email provider
```

Thông tin riêng có thể rò qua **response, cache, log, backup, event, export hoặc nhà cung cấp**, dù API chính đã lọc đúng. Vì vậy thiết kế nhiều lớp cần thấy **đường đi và các bản sao của tài sản**, không chỉ ngăn một request đầu vào.

## 4. Các loại kiểm soát: trước, trong và sau sự cố

Phòng vệ nhiều lớp có chiều **không gian** (edge, app, DB, OS...) và **thời gian** (ngăn trước, phát hiện lúc xảy ra, xử lý sau).

### 4.1. Ngăn ngừa (*preventive*)

Mục tiêu là giảm khả năng sự kiện bất lợi xảy ra:

- Authentication và kiểm tra authorization ở API.
- Parameter binding cho SQL.
- TLS và xác minh danh tính endpoint.
- Least privilege cho service và DB role.
- Giới hạn upload, input size, resource budgets.
- Phân tách quyền và chính sách ingress/egress.

### 4.2. Giới hạn tác động (*containment / blast-radius reduction*)

Nếu một thành phần bị lỗi/xâm nhập, mục tiêu là không để tác động lan không cần thiết:

- Service identity chỉ được đọc một nhóm secret.
- Account DB không có quyền xóa bảng hoặc đọc dữ liệu ngoài nhiệm vụ.
- Container không chạy ở chế độ có đặc quyền cao nếu không cần.
- Network policy hạn chế kết nối tới những dependency không liên quan.
- Quota/isolated worker pool giúp một tác vụ nặng không chiếm hết tài nguyên.

### 4.3. Phát hiện (*detective*)

Khi một lớp ngăn chặn bị vượt qua, hệ thống cần biết có gì bất thường:

- Audit các thao tác nhạy cảm và thay đổi quyền.
- Metrics về 401/403/429, spike tải, truy vấn bất thường.
- Log được giới hạn và bảo vệ khỏi sửa trái phép.
- Alert khi bucket thay quyền public hoặc token bị dùng bất thường.
- Kiểm tra tính nhất quán của dữ liệu và kết quả đối soát.

**Phát hiện không đồng nghĩa ngăn chặn.** Một cảnh báo gửi tới hộp thư không ai đọc không mang lại hiệu quả ứng phó trong thực tế.

### 4.4. Ứng phó (*responsive*)

- Thu hồi credential, cô lập tài khoản hoặc workload có dấu hiệu bất thường.
- Chặn/tạm hạn chế route có lỗi theo kế hoạch.
- Sửa policy, rollback thay đổi hoặc triển khai hotfix đã kiểm tra.
- Điều tra phạm vi ảnh hưởng dựa trên bằng chứng và quy trình.

### 4.5. Phục hồi (*recovery*)

- Restore từ backup đã thử nghiệm.
- Khởi tạo lại service và kiểm tra dữ liệu sau khôi phục.
- Đối soát giao dịch, tái xử lý message idempotent.
- Tái cấp secret và cập nhật khóa khi cần.
- Gửi thông báo/hướng dẫn khắc phục theo quy trình sự cố.

Backup không bảo vệ confidentiality nếu bị public; nó là một phần quan trọng của **recovery**, đồng thời bản thân backup cũng phải được bảo vệ.

### 4.6. Một lớp có thể thuộc nhiều nhóm

Rate limit vừa giảm khả năng bị quá tải vừa tạo metric giúp phát hiện bất thường. Audit log có thể hỗ trợ điều tra và accountability nhưng nếu log thiếu identity đáng tin, chính log cũng có thể gây nhận định sai.

Không cần gán mọi biện pháp vào **duy nhất một ô**; cần ghi chính xác nó đóng góp gì.

## 5. Kiểm soát độc lập và sự thất bại chung nguồn

Giả sử có ba lớp bảo vệ truy cập một tài nguyên, mỗi lớp được quảng bá là “chặn 99% cuộc tấn công”. Có thể kết luận xác suất vượt cả ba chỉ là \(0{,}01^3\) không?

**Không thể**, trừ khi có mô hình xác suất và giả định **độc lập** đủ cơ sở. Trong thực tế, những lớp có thể chia sẻ lỗi, cấu hình, identity provider hoặc dữ liệu quyết định.

### 5.1. Ví dụ phụ thuộc chung

```text
Gateway: tin header X-User-Id từ mọi nguồn
    |
    v
Loan API: tin lại cùng X-User-Id
    |
    v
DB filter: lấy owner_id từ header đó
```

Ba điểm có logic “kiểm tra owner” nhưng đều tin **cùng một header chưa được xác minh**. Đây không phải ba lớp bảo vệ độc lập đúng nghĩa.

### 5.2. Những common-mode failures thường gặp

- Cả gateway và API đều dùng một cấu hình identity bị sai.
- Hai lớp WAF cùng một rule set nên cùng bỏ sót business logic.
- Application và DB đều dùng cùng service account có quyền quá rộng.
- Primary và backup đặt cùng một tài khoản có quyền xóa tất cả.
- Monitoring và alerting cùng chạy trên hệ thống bị ảnh hưởng bởi outage.
- Các microservices cùng phụ thuộc một identity provider hoặc secret store bị lỗi.

### 5.3. Tăng tính bổ sung, không chỉ nhân đôi

Đối với đọc phiếu:

1. **Gateway** xác thực token thật và chặn đường bypass chưa được tin.
2. **API** dùng danh tính đã xác minh để quyết định quyền trên `loan_id`.
3. **DB** có thể thực thi query scoping/row-level policy hoặc ít nhất dùng role chỉ có quyền cần thiết.
4. **Response/cache** hạn chế trường dữ liệu và tách quyền theo người dùng.
5. **Audit/monitoring** phát hiện những lượt truy cập bị từ chối hoặc mẫu bất thường.

Các lớp này dùng **những dạng thông tin và phương thức kiểm soát khác nhau**, nhưng vẫn phải kiểm tra quan hệ phụ thuộc thực tế giữa chúng.

### 5.4. Minh họa xác suất có điều kiện

Giả sử hai lớp A và B. Khi một cuộc tấn công đã vượt A, xác suất tiếp tục vượt B không nhất thiết bằng xác suất vượt B với mọi yêu cầu:

\[
P(A\cap B)=P(A)\cdot P(B\mid A).
\]

Nếu hai lớp cùng dựa vào một giả định sai, \(P(B\mid A)\) có thể rất cao. Con số minh họa không thể thay cho **đánh giá kỹ thuật và dữ liệu đo được**.

### 5.5. Lớp phòng vệ có thể tạo rủi ro mới

Thêm một proxy có thể đem lại authentication/rate limiting, nhưng cũng tạo:

- Điểm phụ thuộc mới ảnh hưởng availability.
- Nguy cơ header/identity propagation sai.
- Chi phí độ trễ và cấu hình phức tạp hơn.
- Bề mặt quản trị, secrets và TLS termination mới.

Một lớp mới chỉ đáng triển khai khi lợi ích giảm rủi ro **vượt các chi phí và rủi ro mới** theo bối cảnh.

## 6. Đường tấn công và tư duy “lớp nào cắt đường nào?”

Thay vì hỏi “có bao nhiêu lớp?”, hãy vẽ một **đường khả dĩ từ entry point tới tài sản**.

```mermaid
flowchart LR
    IN["Client thao tác ngoài quyền"] --> G["Gateway xác thực"]
    G --> A["API authorization theo loan_id"]
    A --> Q["DB query với quyền giới hạn"]
    Q --> OUT["Thông tin cá nhân"]
    A -.-> LOG["Audit denied request"]
    OUT -.-> CACHE["Response/cache policy"]
```

Một người dùng A **có token hợp lệ** sẽ vượt qua gateway xác thực — điều đó **đúng thiết kế**. Lớp phải cắt đường truy cập trái phép là **object-level authorization** ở API/DB.

### 6.1. Phân biệt nhận diện đối thủ với chặn hành vi

Một người có thể dùng chính tài khoản hợp lệ để thực hiện hành vi ngoài quyền. Vì vậy không được coi “đã qua MFA” nghĩa là mọi thao tác sau đó đều hợp lệ.

### 6.2. Chọn “choke point” phù hợp

Choke point là nơi tập trung nhiều luồng có thể áp dụng một kiểm soát. Ví dụ gateway phù hợp cho giới hạn kích cỡ HTTP và auth chung, nhưng **không nhất thiết có dữ liệu chủ sở hữu phiếu** để quyết định quyền chi tiết.

Một kiểm soát phải nằm nơi có **đúng dữ liệu và quyền ra quyết định**.

### 6.3. Tạo security invariant

Ví dụ:

> Không có code path nào có thể làm tồn kho sách âm sau khi một giao dịch mượn được xác nhận.

Một UI validation “còn một bản” không đủ vì hai người có thể nhấn cùng lúc. Cần **conditional update/transaction ở nguồn dữ liệu có thẩm quyền**, kiểm tra kết quả và có giám sát/invariant test.

### 6.4. Dùng attack trees như công cụ thảo luận

Một cây giả định:

```text
Mục tiêu: dữ liệu phiếu của B bị lộ
    OR
    +-- API đọc phiếu thiếu owner check
    +-- Route export/batch bỏ qua kiểm tra quyền
    +-- Cache key chỉ theo loan_id gây trộn user
    +-- Backup/object storage có public access sai
    +-- Credential nội bộ có quyền quá rộng bị lộ
```

Các nhánh là **kịch bản cần phân tích**, không phải khẳng định hệ thống đang có tất cả điểm yếu ấy.

### 6.5. Defense coverage

Một lớp chặn `GET /loans/{id}` không tự bảo vệ đường export, báo cáo, log hoặc backup. Do đó cần hỏi:

> “Tất cả **đường đi tới tài sản** đã được phủ bởi kiểm soát thích hợp chưa?”

Đó là cách đánh giá **coverage theo tài sản và đường dữ liệu**, thay vì chỉ đếm số sản phẩm an ninh trong hạ tầng.

## 7. Tầng danh tính và phân quyền: MFA không thay object-level authorization

Ba câu hỏi thường cần được trả lời riêng:

1. **Authentication:** người/dịch vụ nào đang gọi?
2. **Authorization:** chủ thể đó được làm gì trên **tài nguyên cụ thể**?
3. **Accountability:** nếu một thao tác quan trọng đã diễn ra, có bằng chứng đáng tin để điều tra không?

### 7.1. Mật khẩu, MFA và session

Mật khẩu chứng minh một dạng kiến thức bí mật; MFA có thể thêm một yếu tố xác thực khác nhằm giảm rủi ro tài khoản bị chiếm do mật khẩu lộ.

Nhưng ngay cả khi người dùng đăng nhập bằng MFA:

- Một token phiên còn hiệu lực vẫn có thể bị lạm dụng nếu bị lộ, tùy thiết kế.
- Người dùng vẫn không được quyền đọc phiếu của người khác.
- Một thao tác admin có thể cần xác minh quyền và điều kiện bổ sung.
- Hệ thống vẫn cần logout, revoke, expiration và giám sát phiên theo chính sách.

**MFA không phải một phép cấp toàn quyền cho mọi tài nguyên sau khi đăng nhập.**

### 7.2. Phân quyền theo chức năng và đối tượng

| Lớp | Kiểm tra gì? | Không thay thế được |
| --- | --- | --- |
| Login/MFA | Danh tính theo phương pháp được áp dụng. | Kiểm tra quyền một bản ghi. |
| Gateway authentication | Token/session hợp lệ theo policy. | Bất biến nghiệp vụ ở DB. |
| API role check | Caller có vai trò được gọi chức năng? | Kiểm tra quyền với `loan_id` cụ thể. |
| Object/tenant check | Record có thuộc phạm vi caller? | Bảo vệ credential trong logs/backup. |
| DB permission | Process có quyền trên bảng/operation nào? | Tất cả logic quyền người dùng cuối nếu DB dùng một shared role. |
| Audit | Ai đã cố gọi/đã thực hiện thao tác? | Ngăn mọi yêu cầu sai ngay lúc đó. |

### 7.3. Ví dụ thiếu lớp phân quyền đối tượng

Mã **sai về security**, chỉ dùng để nhận diện điểm yếu:

```python
def fetch_loan_insecure(conn, loan_id: str, authenticated_user):
    # authenticated_user đã đăng nhập nhưng không được dùng để lọc.
    return conn.execute(
        "SELECT loan_id, borrower_id, book_id FROM loans WHERE loan_id = ?",
        (loan_id,),
    ).fetchone()
```

Hàm không ghép chuỗi SQL nên **không có kiểu injection do nối query trong ví dụ**, nhưng vẫn có thể bị **broken object-level authorization**. Fix một lớp injection không tự fix lỗi phân quyền.

### 7.4. Ví dụ giới hạn quyền ở query

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Identity:
    user_id: str
    tenant_id: str


def fetch_own_loan(conn, loan_id: str, principal: Identity):
    # principal phải có nguồn gốc từ quá trình xác thực tin cậy.
    return conn.execute(
        """
        SELECT loan_id, book_id, status
        FROM loans
        WHERE loan_id = ?
          AND borrower_id = ?
          AND tenant_id = ?
        """,
        (loan_id, principal.user_id, principal.tenant_id),
    ).fetchone()
```

Ví dụ giả định bảng `loans` có các cột tương ứng. Query vừa parameterize giá trị vừa lọc theo owner và tenant. Cần bổ sung chính sách cho vai trò nhân viên nếu họ được quyền xem một số phiếu, xử lý không tìm thấy, audit và kiểm tra các API khác như export/batch.

### 7.5. Tránh common-mode failure ở identity context

Nếu Gateway và Loan API cùng tin `X-User-Id` từ bất kỳ request nào, việc “hai lớp cùng kiểm tra user ID” chỉ tạo **hai lần sử dụng một dữ liệu chưa đáng tin**.

Phải xác định:

- Ai được quyền phát identity context?
- Có đường bypass gateway không?
- Request headers do client tự đặt có bị loại bỏ hoặc xác minh không?
- Backend xác thực được caller là gateway/service dự kiến không?
- Policy dựa vào identity, role và resource context đã được kiểm chứng chưa?

### 7.6. Phòng vệ phải bảo vệ mọi đường đọc dữ liệu

Một endpoint `GET /loans/{id}` lọc owner đúng nhưng `GET /export?loan_id=...` quên lọc có thể vẫn lộ thông tin. Hãy viết test cho **bất biến dữ liệu** trên cả những đường:

- Xem chi tiết.
- Danh sách, tìm kiếm, export.
- Read replica/cache.
- Notification và bản sao analytic.
- Admin/support console có quyền đặc biệt.

## 8. Tầng dữ liệu đầu vào: validation không thay kiểm soát tại nơi sử dụng

Input validation giúp kiểm tra dữ liệu có dạng, kích thước và giá trị hợp lệ. Nhưng một chuỗi “hợp lệ” theo một schema có thể vẫn gây nguy hiểm khi đưa vào **ngữ cảnh thực thi** khác.

### 8.1. Phân biệt dạng, ý nghĩa và quyền

Ví dụ `book_id = "BK-127"`:

1. **Syntax:** khớp mẫu mã sách?
2. **Existence:** mã có tồn tại trong hệ thống?
3. **Business rule:** sách có được cho mượn ở thời điểm này?
4. **Authorization:** caller có quyền mượn/đọc thông tin này?
5. **Concurrency:** một request khác có đang lấy bản cuối?

Một regex chỉ trả lời câu đầu. Không dùng “đã validate” để mặc định các câu còn lại đã đúng.

### 8.2. Validation ở client và server

Client-side validation giúp phản hồi nhanh cho người dùng. Tuy nhiên người dùng có thể dùng client tự viết, sửa payload hoặc phát lại request. Server phải thực thi **những kiểm tra liên quan an toàn và tính đúng** ở ranh giới có thẩm quyền.

### 8.3. Parameter binding cho SQL

Mã rủi ro (không sử dụng cho đầu vào không tin cậy):

```python
def insecure_lookup(conn, book_id: str):
    sql = "SELECT * FROM books WHERE book_id = '" + book_id + "'"
    return conn.execute(sql).fetchall()
```

Mẫu an toàn hơn về phân biệt SQL values và cú pháp:

```python
def lookup_book(conn, book_id: str):
    return conn.execute(
        "SELECT book_id, title FROM books WHERE book_id = ?",
        (book_id,),
    ).fetchall()
```

Parameter binding không cấp quyền đọc mọi row, không giới hạn truy vấn quá tốn tài nguyên và không giải quyết việc đưa dữ liệu không tin cậy vào **tên cột/bảng**. Với identifiers như `ORDER BY`, thường phải dùng allowlist ánh xạ lựa chọn sang các cột đã định trong code.

### 8.4. Output encoding ở HTML

Một tên sách do người dùng nhập có thể chứa ký tự đặc biệt hợp lệ. Khi hiển thị trong HTML, phải để framework/template **encode theo đúng ngữ cảnh** hoặc áp sanitization phù hợp với rich content.

Lưu chuỗi vào DB không tự làm nó đáng tin đối với trình duyệt. **Stored data** vẫn có thể cần encoding ở lúc xuất ra.

### 8.5. Giới hạn kích thước và chi phí xử lý

Một request có thể hợp lệ về JSON nhưng chứa hàng chục nghìn phần tử. Ngoài validate schema, cần xem:

- Kích thước body trước và trong quá trình đọc.
- Số trường/phần tử và độ sâu lồng nhau.
- Chi phí query hoặc thuật toán tính toán.
- Thời gian giải nén/giải mã.
- Giới hạn RAM/disk/connection.

Một API bảo vệ injection tốt vẫn có thể bị **denial of service** nếu người dùng khiến nó tiêu thụ tài nguyên không giới hạn.

### 8.6. Defense layers cho input

```text
Client UX validation
      |
      v
Gateway size / rate limits
      |
      v
Server schema + business validation
      |
      v
Authorization and safe sink usage
      |
      v
DB constraints / resource budgets / audit
```

Những lớp này hỗ trợ nhau; không nên sao chép **cùng một regex** vào ba nơi rồi xem như đã giải quyết ba loại rủi ro.

## 9. TLS, mã hóa và giới hạn của “dữ liệu đã được mã hóa”

Mã hóa có vai trò quan trọng, nhưng **mã hóa cho mục tiêu nào, ở chặng nào, và ai giữ khóa** phải được làm rõ.

### 9.1. TLS bảo vệ dữ liệu trên kênh truyền

Với HTTPS được cấu hình và xác thực endpoint đúng, TLS giúp bảo vệ confidentiality/integrity trong quá trình truyền và hỗ trợ xác thực endpoint theo mô hình tin cậy.

TLS **không tự bảo vệ**:

- Một API trả thông tin không được phép cho một user đã xác thực.
- Một web server bị chiếm quyền sau khi giải mã request.
- Token bị ứng dụng ghi vào log.
- Một DB backup được lưu công khai.
- Người dùng cố ý gửi dữ liệu sai nghiệp vụ.
- Một endpoint được kiểm tra chứng chỉ không đúng hostname hay trust roots.

### 9.2. Điểm kết thúc TLS

```text
Browser ===== TLS =====> Gateway ---- giao tiếp tiếp theo ----> API
```

Nếu TLS kết thúc ở gateway, chặng Gateway → API **có bảo vệ gì** phụ thuộc cấu hình thực tế. Một thiết kế có thể dùng mTLS/TLS cho traffic nội bộ và identity/service policy phù hợp.

Không nên suy rằng browser thấy biểu tượng ổ khóa thì mọi hop nội bộ và mọi nơi lưu dữ liệu đều đã được mã hóa.

### 9.3. Encryption at rest

Mã hóa ổ lưu trữ giúp giảm một số rủi ro khi thiết bị/bản sao vật lý bị truy cập trái phép. Nó **không ngăn** một ứng dụng có quyền đọc hợp lệ lấy dữ liệu rồi trả cho sai người.

Đối với một DB có dữ liệu cá nhân, cần thêm:

- Query/resource authorization.
- Least-privilege DB role.
- Audit/alert.
- Retention và data minimization.
- Backup permissions và key management.

### 9.4. Hash mật khẩu khác mã hóa dữ liệu

Mật khẩu thường cần được lưu bằng **password hashing có salt và tham số chi phí phù hợp** theo công nghệ được thẩm định, không lưu plaintext hoặc “mã hóa rồi giải mã để so sánh” như một giải pháp mặc định.

Một hash nhanh như SHA-256 **đơn lẻ** không phải thay thế phù hợp cho chuyên dụng password hashing trong hệ xác thực dùng mật khẩu. Đồng thời, lưu mật khẩu đúng vẫn cần chống credential stuffing, session security và MFA khi phù hợp.

### 9.5. Mã hóa có phụ thuộc quản lý khóa

Nếu dữ liệu và khóa giải mã cùng bị lộ qua một tài khoản có quyền rộng, lợi ích của encryption giảm mạnh trong mô hình đó.

Hỏi:

- Khóa ở đâu và ai có quyền sử dụng?
- Khóa có trong logs/build artifacts/backup không?
- Có chính sách rotate, revoke và khôi phục khóa không?
- Nếu mất khóa, có đọc lại được backup hợp pháp không?
- Khi service bị xâm nhập, nó có được gọi API decrypt cho toàn bộ dữ liệu không?

### 9.6. Giới hạn đối với integrity

Một checksum thông thường có thể phát hiện lỗi byte ngẫu nhiên nhưng không nhất thiết chứng minh dữ liệu đến từ nguồn hợp lệ khi kẻ tấn công thay được cả dữ liệu và checksum.

Để xác thực nguồn hoặc toàn vẹn trước đối thủ, cần cơ chế mật mã thích hợp như MAC/chữ ký số theo threat model, và vẫn phải bảo vệ keys/trust roots.

## 10. Bí mật, token và vòng đời xác thực

Một hệ thống có thể dùng HTTPS và role checks nhưng vẫn bị xâm nhập nếu token/secret được lưu ở nơi mà người không có quyền có thể đọc.

### 10.1. Các nơi thường gây lộ

- Commit mật khẩu/secret vào source repository.
- Ghi `Authorization` header vào access log.
- Đặt token trong URL query khiến nó xuất hiện ở history/proxy logs.
- In toàn bộ environment khi debug.
- Chia sẻ credentials của production cho nhiều jobs không cần.
- Sao chép backup secret sang máy không được bảo vệ.

### 10.2. Layer phù hợp

| Lớp | Vai trò |
| --- | --- |
| Secret manager / workload identity | Cấp secret/credential theo policy và danh tính workload. |
| Service-specific IAM | Chỉ cho service dùng những secret/resource cần thiết. |
| Network/TLS | Bảo vệ thông tin khi trao đổi với nơi cấp secret. |
| Application handling | Không log/đưa secret vào error; đóng gói scopes phù hợp. |
| Detection | Alert truy cập secret bất thường hoặc public exposure. |
| Response | Rotate/revoke, điều tra và cô lập quyền bị lộ. |

### 10.3. Hệ quả của quyền quá rộng

Nếu Loan service chỉ cần đọc secret `loan-db-password` nhưng service identity của nó được phép đọc **mọi** secret, một lỗi ở Loan service có thể trở thành đường lan sang notification, analytics hoặc CI.

Đó là lý do **least privilege** không chỉ là tuân thủ checklist; nó làm giảm **blast radius**.

### 10.4. Rotation không chữa mọi lỗ hổng

Rotate credential giúp vô hiệu hóa một số bí mật cũ nhưng không sửa code đang log secret mới, không sửa sai object authorization và không tự giải quyết việc kẻ tấn công đã dùng credential để thay đổi dữ liệu.

Sau khi nghi lộ cần xử lý **nguồn rò rỉ, phạm vi đã sử dụng và tác động hậu quả**, không chỉ đổi mật khẩu.

### 10.5. Cấp quyền ngắn hạn và kiểm tra lại

Credentials sống ngắn có thể giảm cửa sổ lạm dụng khi lộ. Tuy nhiên cần xem cơ chế gia hạn, revocation, session binding và quyền thao tác; một token ngắn hạn nhưng cấp quyền admin toàn hệ thống vẫn có tác động lớn trong thời gian hiệu lực.

## 11. Least privilege: “nếu một process bị chiếm quyền thì sao?”

Đây là câu hỏi quan trọng nhất khi đánh giá tầng **giới hạn tác động**.

### 11.1. Process identity trên hệ điều hành

Một API server nên chạy bằng tài khoản OS có quyền file/network cần thiết, không chạy với đặc quyền cao nếu nghiệp vụ không đòi.

Nếu handler gặp lỗi, kẻ tấn công có thể chỉ thực hiện những thao tác mà process/identity thực sự được cấp, trừ khi còn điểm yếu khác để nâng quyền.

### 11.2. Phân quyền DB

Một tài khoản dùng cho request đọc phiếu thường không cần:

- Tạo/xóa database.
- Thay schema.
- Đọc bảng chứa secrets khác.
- Đổi quyền các roles.
- Xóa audit logs của hệ thống khác.

Tách **application role**, **migration role**, **backup role** và **administrative role** giúp hạn chế hậu quả của một credential bị lộ.

### 11.3. Container permissions

Container có thể hỗ trợ cô lập nguồn lực và namespaces, nhưng không phải ranh giới bảo mật tuyệt đối trong mọi cấu hình. Cần kiểm tra:

- Process có chạy với user ít quyền?
- Có cần privileged mode/capabilities nhạy cảm?
- Có mount host paths/container runtime socket không?
- Có filesystem write permissions không cần thiết?
- Có giới hạn memory, CPU và process count?
- Secret được mount cho đúng workload không?

### 11.4. Tài khoản người vận hành

Một nhân viên hỗ trợ không nhất thiết cần được cấp quyền đọc mọi PII hoặc sửa production DB. Có thể dùng hỗ trợ **just-in-time access**, quyền theo nhiệm vụ, xác thực mạnh, audit và phê duyệt thao tác nhạy cảm theo chính sách.

### 11.5. Phân quyền không cần “mỗi thứ một account” một cách máy móc

Tách quá nhỏ gây chi phí quản lý và làm người vận hành dùng workaround nguy hiểm. Mục tiêu là **tách đúng biên quyền có ý nghĩa**, đủ dễ kiểm soát và tự động hóa.

### 11.6. Kiểm thử least privilege

Một test quan trọng không phải chỉ “service đọc DB thành công” mà là:

> “Service có bị **từ chối** khi cố làm một thao tác ngoài nhiệm vụ không?”

Sử dụng test identities và tài nguyên trong môi trường được phép. Kiểm tra cả đường đọc/ghi hợp lệ và những quyền phải bị từ chối.

## 12. Network segmentation, ingress, egress và giới hạn firewall

Firewall và network policy giảm bề mặt có thể kết nối, nhưng chúng không xác định đầy đủ **người dùng nào được xem bản ghi nào**.

### 12.1. Mô hình vùng

```text
Internet
   |
   v
Edge / API Gateway
   |
   v
Application network
   |                \
   v                 v
Database segment    Approved outbound services
   |
   v
Backup/storage under separate policy
```

Một chính sách có thể:

- Chỉ công bố gateway ra Internet.
- Chỉ cho Loan API kết nối DB trên port cần thiết.
- Chỉ cho Notification service gửi tới email provider đã chọn.
- Chặn egress từ media processor tới địa chỉ/miền ngoài yêu cầu.
- Không cho workloads tùy ý truy cập secret store/admin endpoints.

### 12.2. “Private IP” không phải danh tính

Một request đến từ IP private có thể là từ một workload bị chiếm quyền, một network path cấu hình sai hoặc một caller không đúng nhiệm vụ. Cần tiếp tục **xác thực service identity và authorization**.

### 12.3. Firewall không tự đọc được business owner

Firewall có thể kiểm soát port/giao thức/địa chỉ hoặc policy sâu hơn tùy công cụ. Nhưng với một API `GET /loans/LN-104`, nó không tự biết thành viên A có sở hữu phiếu LN-104 hay không nếu thiếu context nghiệp vụ.

### 12.4. Egress cũng là lớp phòng vệ

Nhiều thiết kế bảo vệ **kết nối đi vào**, nhưng ít chú ý những gì một server có thể gọi **ra ngoài**.

Nếu một media worker nhận URL ảnh từ user rồi tự tải về, nó có thể có quyền network khác user. Chính sách allowlist/proxy egress, validate URL/IP/redirect và chạy worker ít quyền giúp giảm rủi ro **server-side request forgery (SSRF)**.

### 12.5. Kiểm tra URL một lần là chưa đủ

Đối với URL fetch, cần quan tâm:

- Scheme/host/port được phép.
- Địa chỉ IP sau DNS resolution và các phạm vi mạng bị cấm theo policy.
- Redirect có đổi đích không?
- HTTP client có resolve lại khác địa chỉ vừa kiểm tra không?
- Network policy có thực thi giới hạn đích ngay khi connect không?
- Response có bị giới hạn kích thước, thời gian và số lần theo redirect không?

Kiểm tra hostname bằng việc chuỗi URL “chứa tên miền được phép” không đủ, và DNS/IP checks ở ứng dụng không thay thế lớp egress phù hợp khi threat model yêu cầu.

### 12.6. Network controls và availability

Chặn nhầm lưu lượng thiết yếu có thể khiến service dừng. Ví dụ cấu hình firewall không hiểu cơ chế DNS/service discovery hoặc Neighbor Discovery trên IPv6 có thể tạo lỗi vận hành.

Phòng vệ nhiều lớp phải được **kiểm thử chức năng hợp lệ**, không chỉ kiểm thử request bị từ chối.

## 13. Rate limiting, quotas và giới hạn tài nguyên

Một dịch vụ có thể bị quá tải mà không cần một lượng traffic khổng lồ. Một request được phép về cú pháp nhưng kích hoạt một thuật toán hoặc truy vấn tốn kém cũng có thể chiếm rất nhiều CPU, RAM hoặc kết nối.

### 13.1. Rate limit và resource limit khác nhau

| Biện pháp | Giới hạn gì? | Giới hạn của biện pháp |
| --- | --- | --- |
| Rate limit | Số request theo IP/account/key/time window. | Một request vẫn có thể rất tốn tài nguyên. |
| Request body limit | Số bytes nhận trong một request. | Bytes nhỏ vẫn có thể giải nén thành khối dữ liệu rất lớn. |
| Parsed item/depth limit | Số phần tử, mức lồng nhau của JSON hoặc dữ liệu khác. | Không bảo đảm truy vấn hậu xử lý là rẻ. |
| Connection pool limit | Số kết nối đồng thời tới dependency. | Queue chờ có thể tăng nếu không giới hạn. |
| CPU/memory/process quota | Tài nguyên tối đa mà process/container được dùng. | Khi đạt quota, tác vụ có thể chậm/thất bại; chưa tự giải quyết nhu cầu phục vụ. |
| Timeout/deadline | Thời gian chờ hoặc xử lý cho công việc. | Công việc backend có thể tiếp tục khi caller đã ngừng chờ. |
| Bounded queue | Công việc tối đa chờ xử lý. | Cần policy từ chối/thông báo/công bằng khi queue đầy. |

### 13.2. Một ví dụ phản biện

Gateway giới hạn 100 requests/phút cho mỗi account. Một account gọi endpoint tạo báo cáo 70 lần, mỗi lần tiêu thụ vài GB dữ liệu scan nếu không có giới hạn. Gateway vẫn thấy **chưa vượt 100 requests**.

Lớp bổ sung:

- Giới hạn phạm vi ngày/record của báo cáo theo quyền.
- Index/query planning hoặc job queue.
- Quota báo cáo theo account.
- CPU/DB statement timeout và giới hạn concurrency.
- Giám sát query cost và backpressure.

### 13.3. Tránh retry storm tự gây ra

Khi service chậm, clients có thể retry nhanh làm tải càng tăng. Thiết kế:

- Retry chỉ với lỗi/operation phù hợp.
- Giới hạn số lần và tổng thời gian.
- Backoff với jitter.
- Circuit breaker khi dependency có dấu hiệu lỗi.
- Tách pool cho nghiệp vụ quan trọng (bulkhead).
- Giới hạn in-flight và báo quá tải rõ ràng.

**Retry không phải cơ chế bảo mật trực tiếp cho mọi hệ thống**, nhưng quản lý retry giúp bảo vệ availability và ngăn hệ thống tự khuếch đại sự cố.

### 13.4. WAF không tự giải quyết DoS ở tầng nghiệp vụ

WAF có thể phát hiện/chặn một số mẫu request bất thường theo cấu hình. Nó không nhất thiết biết một truy vấn báo cáo “hợp lệ” đang tạo tổ hợp tính toán nặng ở DB.

Do đó phải phân tầng **edge controls** và **application/resource controls**.

### 13.5. Kiểm tra hiệu quả

Trong môi trường test có quyền:

1. Gửi request dưới ngưỡng để xác nhận hành vi hợp lệ.
2. Gửi payload vừa vượt giới hạn để kiểm tra lỗi được xử lý ổn định.
3. Quan sát RAM/CPU/queue và số kết nối đang chờ.
4. Kiểm tra ứng dụng còn phục vụ requests khác trong phạm vi mục tiêu.
5. Đảm bảo logs không chứa payload nhạy cảm nguyên vẹn khi từ chối.

Không cần tạo tải phá hoại ngoài phạm vi được cho phép để xác minh một quota.

## 14. Browser và web: CSP, cookie flags và server-side checks

Trình duyệt cung cấp nhiều biện pháp giúp thu hẹp rủi ro web, nhưng từng biện pháp có giới hạn riêng.

### 14.1. XSS và output encoding

Nếu một ứng dụng đưa mô tả sách do người dùng nhập vào HTML theo cách coi nó là trusted markup, có thể xuất hiện rủi ro **cross-site scripting**.

Lớp chính thường là **đặt dữ liệu vào đúng ngữ cảnh output an toàn**: framework auto-escaping cho text, tránh dangerous sinks, sanitization được kiểm soát với rich HTML.

**Content Security Policy (CSP)** có thể hạn chế một số loại script execution và giúp phát hiện vi phạm theo policy. Nhưng CSP **không thay** việc xử lý output đúng.

### 14.2. CSRF và SameSite

Nếu ứng dụng dựa trên session cookie được browser tự gửi, một trang khác có thể cố khiến browser gửi request thay đổi trạng thái trong những điều kiện nhất định.

Lớp bảo vệ có thể gồm:

- CSRF token theo phiên/request.
- SameSite cookie phù hợp.
- Kiểm tra `Origin`/`Referer` trong trường hợp có ý nghĩa.
- Chỉ dùng methods có semantics phù hợp cho side effects.
- Authorization trên tài nguyên.

HTTPS **không tự loại trừ CSRF**, vì browser vẫn có thể gửi request qua HTTPS.

### 14.3. CORS là một quy tắc browser, không phải phân quyền server

CORS giúp browser kiểm soát việc script ở origin khác được **đọc response** của cross-origin requests theo giao thức. Một chương trình HTTP không phải browser vẫn có thể gửi request tới API.

Vì thế **không dùng cấu hình CORS làm bằng chứng API đã được xác thực/ủy quyền**.

### 14.4. Cookie attributes

| Biện pháp | Tác dụng | Không thay thế |
| --- | --- | --- |
| `Secure` | Giới hạn việc gửi cookie qua kết nối không an toàn theo semantics browser. | Server authorization. |
| `HttpOnly` | Hạn chế JavaScript truy cập cookie qua API như `document.cookie`. | Bảo vệ trước mọi XSS hoặc request do script tạo. |
| `SameSite` | Hạn chế việc gửi cookie trong các ngữ cảnh khác site theo policy. | Toàn bộ CSRF defense ở mọi hoàn cảnh. |
| Cookie expiry/rotation | Giới hạn vòng đời sử dụng của session. | Kiểm tra quyền với mỗi tài nguyên. |

### 14.5. Client storage

Local storage và biến JavaScript ở browser có thể bị user kiểm soát và chịu tác động từ những script chạy trong origin. Không tin trường `is_admin=true` do client lưu làm bằng chứng phân quyền.

### 14.6. Một tổ hợp đúng phải có server-side policy

```text
HTTPS + cookie flags + CSRF defense + output encoding
               |
               v
         Server authentication
               |
               v
         Object/function authorization
               |
               v
      Business rule + DB constraints
```

Từng lớp giải quyết **đúng một nhóm nguy cơ**; không có lớp trình duyệt nào bảo đảm thay việc server xác minh quyền.

## 15. Database: transaction, ràng buộc và quyền phải phối hợp

Database là nơi giữ trạng thái có thẩm quyền đối với nhiều nghiệp vụ. Nó có thể bổ sung kiểm soát cho code ứng dụng, nhưng không tự biết mọi quy tắc nếu chúng chưa được mô tả.

### 15.1. Một bất biến: tồn kho không âm

Giả sử `available=1`. Hai request cùng đọc con số này rồi đều tạo phiếu. Nếu chỉ kiểm tra số trong UI hoặc trong một object cache, có thể xảy ra race.

Một mẫu transaction có điều kiện với SQLite:

```sql
UPDATE book_stock
SET available = available - 1
WHERE book_id = ? AND available >= 1;
```

Ứng dụng phải kiểm tra số hàng thực sự được cập nhật rồi mới tạo phiếu trong **cùng transaction**, cùng các ràng buộc cần thiết.

### 15.2. Constraint là lớp bổ sung

```sql
CREATE TABLE book_stock (
    book_id TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);
```

`CHECK (available >= 0)` mô tả bất biến ở DB. Nếu một đoạn code bỏ qua kiểm tra ở ứng dụng, constraint có thể ngăn trạng thái âm trong phạm vi và semantics DB phù hợp.

Nhưng constraint không xác định ai là người được **mượn sách**, hay liệu một user có thể nhìn thấy email của người khác.

### 15.3. Transaction bổ sung cho validation

Mượn một bản cần:

1. Xác minh caller và quyền mượn theo policy.
2. Kiểm tra mã sách hợp lệ.
3. Trong transaction, cập nhật tồn kho theo điều kiện.
4. Tạo phiếu mượn với ID duy nhất.
5. Commit theo chế độ durability phù hợp.
6. Trả kết quả xác nhận theo contract.

Nếu tạo phiếu thất bại trước commit, transaction phải rollback những thay đổi liên quan theo hợp đồng DB.

### 15.4. Code minh họa transaction trong SQLite

```python
import sqlite3
from contextlib import closing
from pathlib import Path


def borrow_one(db_path: Path, loan_id: str, book_id: str) -> None:
    with closing(sqlite3.connect(db_path, isolation_level=None)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            cursor = conn.execute(
                """
                UPDATE book_stock
                SET available = available - 1
                WHERE book_id = ? AND available >= 1
                """,
                (book_id,),
            )
            if cursor.rowcount != 1:
                raise ValueError("không còn sách khả dụng")
            conn.execute(
                "INSERT INTO loans (loan_id, book_id) VALUES (?, ?)",
                (loan_id, book_id),
            )
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
```

Ví dụ giả định bảng `loans` đã tồn tại và các kiểm tra quyền/input được thực hiện **trước hoặc trong ranh giới thích hợp**. Không dùng trực tiếp trong production nếu chưa thêm idempotency, retry policy, schema, audit và cấu hình durability.

### 15.5. ACID không tự bảo vệ khỏi người có quyền cao làm sai

Một `DELETE` do admin thực hiện trong transaction hoàn chỉnh vẫn có thể xóa nhầm record. DB có thể lưu thay đổi ấy **rất bền vững**. Để giảm hậu quả, cần role tách biệt, review thao tác, audit, backup có history và restore plan.

### 15.6. Role DB và application authorization

Một DB role cho Loan API có thể chỉ được đọc/ghi bảng `loans`. Điều đó giảm quyền của process nếu bị chiếm, nhưng nếu **mọi người dùng cuối đi qua cùng một DB role**, API vẫn cần kiểm tra chủ sở hữu phiếu.

Một số DB cung cấp row-level security; nếu áp dụng, phải kiểm tra session context, quyền bypass và semantics policy. Không xem một checkbox “RLS enabled” là bằng chứng toàn bộ đường truy cập đã an toàn.

### 15.7. SQL parameterization và backup giải quyết việc khác

Parameter binding bảo vệ query khỏi một loại injection; transaction bảo vệ nhóm thay đổi; backup cho phép khôi phục; audit hỗ trợ điều tra. **Không biện pháp nào tự bao trọn toàn bộ ba mục tiêu CIA**.

## 16. Lưu trữ bền vững, backup và khả năng phục hồi

Nếu dữ liệu chỉ nằm trong RAM process, restart có thể làm ứng dụng không còn phiếu mượn. Nếu đã ghi DB nhưng chỉ có một ổ, hỏng ổ vẫn có thể gây mất dữ liệu. Nếu có bản sao mà không ai restore thử, khả năng phục hồi còn là giả định.

### 16.1. Bốn tầng cần phân biệt

| Tầng | Mục tiêu | Giới hạn |
| --- | --- | --- |
| Transaction/durability | Bảo toàn dữ liệu đã được xác nhận theo failure model. | Không thay backup khi bị xóa nhầm hoặc mất toàn bộ storage. |
| Replication | Giữ nhiều bản sao/giảm phụ thuộc một node theo protocol. | Lệnh xóa sai có thể lan ra replicas. |
| Backup/version history | Khôi phục một trạng thái trước sự cố. | Có thể bị thiếu, hỏng, mất khóa hoặc chưa thử restore. |
| Restore drill/incident process | Xác minh có thể dựng lại dịch vụ/dữ liệu. | Không tự ngăn truy cập trái quyền trước sự cố. |

### 16.2. RPO và RTO

- **RPO (Recovery Point Objective):** lượng thay đổi gần nhất có thể mất ở mức mục tiêu, thường đo bằng thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ tới mức đã định.

Một backup mỗi đêm không tự đạt RPO 5 phút. Một bản sao đầy đủ cần 12 giờ để restore không đáp ứng RTO 1 giờ.

### 16.3. Backup cũng là bề mặt tấn công

Backup có thể chứa nhiều tháng PII và credentials. Cần:

- Bảo vệ quyền đọc/xóa.
- Mã hóa và quản lý khóa.
- Bản sao phù hợp failure domains.
- Retention và chính sách xóa theo yêu cầu.
- Kiểm tra restore trong môi trường được phép, tránh lộ dữ liệu thật.

### 16.4. Quy trình restore cần được diễn tập

Một phép thử hữu ích:

1. Chọn backup/restore point được phê duyệt.
2. Dựng môi trường phục hồi độc lập.
3. Khôi phục DB cùng logs/object dependencies cần thiết.
4. Kiểm tra schema, record count, business invariants và quyền truy cập.
5. Đo thời gian và lượng dữ liệu có thể phục hồi.
6. Lưu kết quả/bất thường và khắc phục trước khi có sự cố thật.

### 16.5. Đừng nhầm “mã hóa backup” với “backup hữu dụng”

Nếu khóa giải mã bị mất, backup ciphertext có thể tồn tại nhưng không đọc được. **Quản lý khóa và backup/restore phải phối hợp**, với quyền hạn và rủi ro riêng.

### 16.6. Phục hồi sau sai nghiệp vụ

Một transaction có thể commit một số tiền hoặc trạng thái sai vì code lỗi. Backup có history/audit và cơ chế bù trừ có thể giúp sửa, nhưng khôi phục nguyên DB về hôm qua có thể mất những giao dịch hợp lệ khác. Cần **kế hoạch đối soát và phục hồi nhất quán**, không chỉ “restore snapshot bất kỳ”.

## 17. Edge, WAF, CDN và giới hạn của lớp tuyến đầu

Các lớp tuyến đầu có thể lọc những yêu cầu bất thường và giảm tải phía sau, nhưng không nên gán cho chúng **toàn bộ trách nhiệm bảo mật**.

### 17.1. WAF có thể giúp gì?

Một Web Application Firewall có thể:

- Nhận diện hoặc chặn một số mẫu HTTP request theo rule.
- Áp rate limiting/điều kiện truy cập theo cấu hình.
- Cung cấp logs/metrics về những request bị chặn.

**WAF thường không biết toàn bộ quyền nghiệp vụ** như một nhân viên được phép hoàn tất phiếu nào, hoặc hai request concurrent có được tạo hai phiếu không.

### 17.2. False positives và false negatives

- **False positive:** một request hợp lệ bị chặn.
- **False negative:** một request có hại đi qua.

Các quy tắc WAF có thể làm hỏng chức năng hợp lệ nếu cấu hình quá rộng; việc “mọi request đều bị chặn” không phải bằng chứng dịch vụ an toàn và hữu dụng.

### 17.3. CDN/cache là lớp hiệu năng và đôi khi hỗ trợ availability

CDN có thể phân phối tài nguyên tĩnh và giảm tải máy chủ gốc. Nhưng nếu cấu hình cache sai đối với nội dung phụ thuộc user, CDN có thể **phục vụ dữ liệu riêng cho người khác**.

Một response có thông tin cá nhân cần cache policy phù hợp, không chỉ dựa vào việc “đã có CDN”.

### 17.4. Proxy và header danh tính

Nếu gateway xác thực caller rồi gửi `X-User-Id` tới backend, phải bảo đảm backend chỉ tin header từ gateway được quản lý và không có đường bypass.

**Đẩy kiểm tra lên gateway không có nghĩa backend được quyền tin bất kỳ header trông giống kết quả xác thực.**

### 17.5. DDoS mitigation

Biện pháp giảm thiểu tấn công lưu lượng lớn có thể bao gồm hạ tầng lọc traffic, CDN, rate limiting, protection upstream và capacity planning. Tuy nhiên một lớp DDoS ở edge không ngăn việc một authenticated user tạo truy vấn DB cực kỳ tốn kém theo yêu cầu hợp lệ.

### 17.6. Tại sao lớp cuối vẫn cần kiểm soát?

Giả sử WAF bỏ sót một request vì rule không nhận diện. Nếu API vẫn dùng parameter binding, object authz và DB role giới hạn, đường tới dữ liệu có thể tiếp tục bị cắt ở **lớp phù hợp hơn**.

Ngược lại, khi WAF hoạt động hoàn hảo với mọi mẫu đã biết, vẫn phải xử lý logic nghiệp vụ và các điểm không đi qua WAF như service nội bộ, jobs và CI/CD.

## 18. File upload: parser, lưu trữ và quyền trình duyệt

File upload đi qua nhiều ranh giới: input HTTP, temporary storage, decoder, image processing worker, object storage, download endpoint.

### 18.1. Một filename không chứng minh nội dung

Tên `cover.jpg` và HTTP `Content-Type: image/jpeg` thường do client khai báo. Server cần áp policy kiểm tra **bytes thật, định dạng được hỗ trợ và kích thước/nguồn lực**.

### 18.2. Lớp ở từng giai đoạn

| Giai đoạn | Biện pháp | Điều còn lại |
| --- | --- | --- |
| Gateway | Giới hạn body size, rate limit. | Định dạng có thể độc hại dù nhỏ. |
| Upload handler | Kiểm tra quyền upload, file count, filename policy. | Decoder vẫn có thể lỗi. |
| Parser/decoder | Đọc định dạng hỗ trợ, cập nhật thư viện, giới hạn pixel count/decompression. | Worker cần cách ly khi parser bị lỗi. |
| Worker isolation | Quyền OS/network tối thiểu, giới hạn RAM/CPU/thời gian. | Không tự bảo vệ quyền object sau lưu. |
| Object storage | Private by default, key do server cấp, IAM phù hợp. | Download/view cần content/authorization policy. |
| Download endpoint | Content type, disposition, quyền truy cập và hạn chế script theo bối cảnh. | Backup/retention còn cần được quản lý. |

### 18.3. Một loại DoS không cần file “có virus”

Một ảnh nhỏ có thể tiêu thụ rất nhiều RAM khi giải nén thành bitmap kích thước lớn. Anti-malware scanning không thay **pixel/decompression/resource limits**.

### 18.4. Filename và path traversal

Không lấy filename do browser gửi để nối trực tiếp vào đường dẫn có quyền ghi. Một phương án an toàn hơn là cấp **server-generated object key**, dùng thư mục sandbox/permissions phù hợp và giữ tên gốc chỉ như metadata đã được xử lý.

### 18.5. Quét mã độc không phải lớp cuối

Một scanner có thể phát hiện nhiều nội dung nguy hiểm theo rule/dữ liệu của nó nhưng không thể khẳng định mọi file tương lai đều vô hại. Cần duy trì parser, sandbox, content-policy và download restrictions.

### 18.6. Dữ liệu ảnh có thể chứa metadata riêng tư

Metadata từ ảnh như vị trí hoặc thời điểm có thể không phù hợp để công khai. Phòng vệ nhiều lớp cho dữ liệu riêng tư bao gồm **giảm thông tin được thu thập/công bố**, không chỉ mã hóa bytes khi lưu.

## 19. Các dịch vụ nội bộ: mTLS, service identity và authorization

Khi hệ thống chia thành nhiều dịch vụ, một service có thể vừa là server của caller vừa là client của service khác.

```mermaid
flowchart LR
    B["Browser"] --> G["Gateway"]
    G --> L["Loan API"]
    L --> M["Member service"]
    L --> C["Catalog service"]
    L --> DB[("Loan DB")]
    L --> Q[("Broker")]
```

### 19.1. Service-to-service identity

Một request đến Member service cần xác định:

- Workload nào đang gọi?
- Danh tính ấy được xác thực ra sao?
- Nó được phép gọi operation nào?
- Nó đang hành động thay mặt người dùng cuối nào, nếu có?
- Có quyền xem bản ghi được yêu cầu không?

### 19.2. mTLS không tự cấp quyền

**Mutual TLS (mTLS)** có thể cho phép hai endpoint xác thực danh tính của nhau qua chứng chỉ theo trust model. Nhưng nếu Loan service có chứng chỉ hợp lệ, Member service **không phải cho Loan quyền xóa toàn bộ thành viên**.

Mô hình tốt phân biệt:

1. Xác thực kết nối/service identity.
2. Authorization với API method/resource.
3. Validation payload và hạn chế kích thước.
4. Kiểm tra business invariant.
5. Logging/metrics khi quyền bị từ chối.

### 19.3. Identity propagation

Gateway có thể chuyển user identity context xuống service. Nếu mọi service cùng tin một header do bất kỳ client nào tự đặt, các lớp có thể **cùng thất bại**.

Cần bảo đảm identity context được tạo/kiểm tra trong trust boundary được quản lý; backend không chấp nhận bừa context từ đường kết nối ngoài dự kiến.

### 19.4. Message broker và producer permissions

Một sự kiện `LoanReturned` đến từ broker không tự chứng minh nó do Loan service có thẩm quyền phát. Broker cần auth và ACL cho producer/consumer; message cần schema/semantics hợp lệ, event ID/sequence và chính sách xử lý trùng.

**Broker transport reliability không phải business authorization**.

### 19.5. Retry có thể gây lỗi toàn vẹn

Một request tạo phiếu đã commit DB nhưng response bị mất. Client retry và tạo thêm phiếu nếu không có **idempotency key** hoặc cơ chế xác nhận trạng thái.

Lớp bảo vệ có thể gồm:

- Request key duy nhất theo ý định nghiệp vụ.
- Unique constraint/transaction để lưu trạng thái key.
- Retry policy có deadline/backoff.
- Đường đọc lại kết quả theo key.
- Audit/metrics cho duplicate processing.

### 19.6. Dữ liệu từ service nội bộ vẫn cần validation

Member API có thể trả payload không đúng schema vì một deploy lỗi hoặc bị giả nguồn. Loan API cần xử lý response không hợp lệ một cách an toàn, không mặc định “tên dịch vụ internal nên nội dung luôn đúng”.

### 19.7. Dependency không sẵn sàng

Nếu việc xác minh quyền thành viên là điều kiện bắt buộc để tạo phiếu, khi Member service timeout, không nên tự động **cho phép mọi yêu cầu** chỉ để tăng HTTP success rate.

Điểm fail-open/fail-closed cần dựa trên business policy và rủi ro; một endpoint tra cứu metadata công khai có thể có fallback khác với endpoint phê duyệt giao dịch nhạy cảm.

## 20. Chuỗi cung ứng, CI/CD và lớp bảo vệ trước khi code chạy

Bảo vệ runtime API là cần thiết nhưng không đủ nếu quy trình tạo artifact đã trao production credentials cho code không tin cậy.

### 20.1. Đường từ source tới production

```mermaid
flowchart LR
    DEV["Developer / contributor"] --> REPO["Source repository"]
    REG["Package / image registry"] --> BUILD["CI build"]
    REPO --> BUILD
    BUILD --> ART["Artifact registry"]
    ART --> DEP["Deploy pipeline"]
    DEP --> PROD["Production service"]
    ID["Workload identity / secrets"] --> BUILD
    ID --> DEP
```

Mỗi mũi tên có thể vượt một ranh giới quyền: code contributor chưa được tin cậy không nhất thiết được đọc secret; build artifact chưa được review không nhất thiết được quyền deploy.

### 20.2. Những lớp có chức năng khác nhau

| Lớp | Mục tiêu | Giới hạn |
| --- | --- | --- |
| Code review và branch protection | Hạn chế thay đổi tùy tiện vào nhánh phát hành. | Reviewer có thể bỏ sót bug. |
| Tests và static analysis | Tìm một số lớp lỗi trước deploy. | Không chứng minh không còn lỗi logic/hạ tầng. |
| Dependency inventory/scanning | Nhận biết components và lỗ hổng đã biết. | Không xác minh mọi behavior, rủi ro chain phụ thuộc hoặc 0-day. |
| Pinned versions/provenance | Hạn chế thay đổi ngoài ý định và hỗ trợ kiểm tra nguồn gốc. | Không chứng minh nội dung package an toàn về logic. |
| Scoped CI credentials | Hạn chế secrets/quyền khi chạy jobs. | Nếu cấp sai scopes vẫn có thể lan quyền. |
| Artifact signing/verification | Chứng thực artifact từ nguồn/ký theo mô hình tin cậy. | Artifact hợp lệ vẫn có thể chứa bug. |
| Production admission policies | Kiểm soát artifact/config nào được chạy. | Không thay runtime authz hoặc resource limits. |

### 20.3. Một kịch bản cụ thể

Một pull request từ người đóng góp ngoài được đưa vào CI. Job chạy code chưa được tin cậy nhưng có quyền sử dụng token deploy production.

Rủi ro nằm ở **ranh giới quyền giữa untrusted code và privileged credentials**. Biện pháp có thể gồm:

- Không cấp secret production cho job chạy code không tin cậy.
- Tách build/test khỏi bước phát hành có quyền.
- Dùng credential có phạm vi hẹp và thời hạn ngắn.
- Require review/approval theo policy.
- Giữ audit về những lần cấp và sử dụng quyền.

### 20.4. SCA không phải threat model đầy đủ

Software Composition Analysis có thể giúp nhận diện thư viện và vấn đề đã biết. Nhưng **một lỗi phân quyền do team tự viết** không có CVE vẫn có thể gây lộ dữ liệu nghiêm trọng.

Ngược lại, một CVE mức nghiêm trọng cao ở thư viện chưa chắc tạo cùng rủi ro cho mọi hệ thống: cần xét code path, exploit preconditions, mức phơi lộ và compensating controls.

### 20.5. Hạ tầng như code cũng cần review

Một thay đổi trong cấu hình có thể:

- Đưa DB ra public network.
- Cho bucket backup được đọc công khai.
- Cấp quyền `*` cho một service account.
- Tắt kiểm tra TLS certificate.
- Cho phép unauthenticated debug endpoint.

Không có thay đổi source application code vẫn có thể làm **toàn bộ security posture đổi khác**.

### 20.6. Đừng biến signing thành “tem an toàn”

Artifact được ký đúng theo hệ thống tin cậy chỉ chứng minh những điều cụ thể về **nguồn gốc và tính toàn vẹn của artifact**. Nó không chứng minh artifact không thể có lỗi bảo mật.

## 21. Monitoring, audit và giới hạn của “đã có log”

Nếu biện pháp ngăn chặn bị vượt qua, có thể cần phát hiện nhanh để giảm hậu quả. Nhưng hệ thống chỉ ghi log mà không giám sát/ứng phó thì giá trị thực tế rất hạn chế.

### 21.1. Nên ghi loại sự kiện nào?

Ví dụ:

- Đăng nhập thành công/thất bại, MFA failures theo policy.
- Truy cập bị từ chối do object-level authorization.
- Thay đổi quyền IAM/DB roles.
- Phát hành/thu hồi secret.
- Thay đổi cấu hình public của storage.
- Thao tác xóa/restore dữ liệu nhạy cảm.
- Bất thường rate/size của upload hoặc truy vấn.
- Sự kiện ứng dụng vi phạm business invariants.

### 21.2. Audit log phải có nguồn danh tính đáng tin

Nếu audit dùng `user_id` từ header bất kỳ do client tự đặt, hệ thống có thể ghi sai người thực hiện. Log cần gắn với **identity context đã được xác minh**, request ID và chính sách thời gian tương ứng.

### 21.3. Log có thể làm lộ dữ liệu

Không ghi bearer token, session cookie, mật khẩu, khóa riêng hay PII không cần thiết. Dùng structured logging với **allowlist các trường**, redaction và quyền xem log riêng.

### 21.4. Metrics và logs có vai trò khác nhau

| Dữ liệu quan sát | Mục đích | Giới hạn |
| --- | --- | --- |
| Metrics | Nhìn tỉ lệ lỗi, độ trễ, lượng yêu cầu, saturation. | Không luôn giải thích chính xác từng request. |
| Logs | Ghi sự kiện chi tiết để điều tra. | Có thể thiếu, chứa dữ liệu nhạy cảm hoặc bị sửa nếu không bảo vệ. |
| Traces | Theo dõi đường đi request qua nhiều services. | Không tự chứng minh dữ liệu đã được phân quyền đúng. |
| Audit events | Theo dõi hành động quan trọng gắn với identity. | Không tự ngăn hành động xảy ra. |
| Integrity checks | Phát hiện sai lệch/hỏng dữ liệu theo điều kiện. | Không thay toàn bộ nghiệp vụ xử lý quyền. |

### 21.5. Cảnh báo phải có hành động

Một alert nên gắn:

1. Điều kiện kích hoạt.
2. Ai chịu trách nhiệm tiếp nhận.
3. Hướng dẫn xác minh và phân loại.
4. Cách giảm tác động an toàn.
5. Khi nào escalates và tài liệu ghi sự cố.

Nếu không có người/chế độ trực phù hợp, nhiều alerts có thể tạo **alert fatigue** và làm bỏ qua sự kiện quan trọng.

### 21.6. Detection coverage không đồng nghĩa capture 100% dữ liệu

Ghi toàn bộ payload để “có bằng chứng” có thể vi phạm privacy và làm tăng rủi ro lộ dữ liệu. Nên chọn **tín hiệu tối thiểu nhưng đủ** để xác định bất thường, bảo vệ/giới hạn retention của logs và có thủ tục tiếp cận dữ liệu điều tra khi cần.

### 21.7. Theo dõi sự trôi dạt cấu hình

Một policy bị thay từ private thành public sau deploy có thể khiến hệ thống mất một lớp bảo vệ. Kiểm tra định kỳ/automatic drift detection và audit changes là lớp bổ sung cho review trước khi deploy.

## 22. Incident response: khi một lớp thực sự thất bại

Một thiết kế bảo mật cần thừa nhận có thể xảy ra sự cố. Nếu một secret đã bị lộ hoặc dữ liệu bị truy cập ngoài quyền, hệ thống phải có đường giảm tác hại.

### 22.1. Một vòng đời xử lý sự cố

```mermaid
flowchart TD
    P["Chuẩn bị: owner, runbook, backups"] --> D["Phát hiện tín hiệu"]
    D --> T["Phân loại và xác minh"]
    T --> C["Containment: giới hạn phạm vi"]
    C --> R["Khắc phục nguyên nhân"]
    R --> REC["Khôi phục và kiểm chứng"]
    REC --> L["Rút kinh nghiệm và cập nhật controls"]
    L --> P
```

Thứ tự thực tế có thể đan xen: cần vừa cô lập, vừa điều tra để tránh làm mất bằng chứng hoặc gián đoạn dịch vụ quá mức.

### 22.2. Kịch bản token bị ghi trong log

Một sự cố có thể đòi:

1. Ngừng việc tiếp tục ghi token vào log.
2. Xác định token nào, có còn hiệu lực, phạm vi quyền nào.
3. Thu hồi/rotate theo khả năng và chính sách.
4. Xác định ai có quyền truy cập logs và có dấu hiệu đã lạm dụng không.
5. Giảm khả năng logs tiếp tục phơi lộ thông tin, lưu bằng chứng thích hợp.
6. Sửa code/observability và bổ sung test redaction.

Chỉ **rotate token** không xử lý root cause là đoạn code có thể log token mới.

### 22.3. Kịch bản public backup

Nếu một backup bucket có ACL public:

- Hạn chế exposure theo quy trình đã phê duyệt.
- Kiểm kê dữ liệu nào và khoảng thời gian phơi lộ.
- Xem logs/bằng chứng phù hợp để đánh giá có truy cập hay không.
- Kiểm tra các buckets/exports khác theo cùng policy.
- Sửa cách triển khai/IaC và tạo alert cho thay đổi tương tự.
- Thực hiện những nghĩa vụ thông báo/tuân thủ nếu áp dụng.

Không kết luận “đã bị lấy dữ liệu” chỉ vì thấy public exposure; cần điều tra bằng chứng. Nhưng cũng không kết luận “không ai lấy” chỉ vì thiếu logs đủ độ tin cậy.

### 22.4. Khi lớp phục hồi cũng có thể hỏng

Nếu backup và production cùng thuộc một tài khoản có quyền xóa tất cả, một sự cố quyền có thể phá cả hai.

Thiết kế **failure-domain separation** và quyền phục hồi độc lập ở mức hợp lý giúp giảm rủi ro cùng thất bại.

### 22.5. Quy trình con người cũng là lớp bảo vệ

Phê duyệt thao tác nhạy cảm, runbook, đào tạo nhân viên, quản lý truy cập tạm thời và post-incident review là những lớp bổ sung cho mã nguồn/hạ tầng.

Chúng phải có tiêu chí rõ, tránh tạo thủ tục rườm rà đến mức mọi người thường xuyên bỏ qua.

## 23. Zero Trust và lời nhắc “không mặc định tin vì vị trí”

**Zero Trust** thường nhấn mạnh việc không mặc định tin một kết nối/chủ thể chỉ vì nó nằm trong một mạng nội bộ; cần xác minh danh tính, thiết bị/ngữ cảnh và quyền truy cập theo chính sách phù hợp.

### 23.1. Khác biệt với “đã qua firewall là đáng tin”

Một mô hình quá dựa vào vị trí:

```text
Ngoài mạng: phải xác thực
Trong mạng: được tin và gọi nhiều dịch vụ
```

Rủi ro: chỉ cần một workload hoặc tài khoản nội bộ bị chiếm, attacker có thể dùng những quyền quá rộng.

Một cách tiếp cận tốt hơn:

```text
Caller identity + resource identity + operation + context
                      |
                      v
              Policy decision
                      |
                      v
              Scoped access
```

### 23.2. Zero Trust không đồng nghĩa triển khai một công cụ duy nhất

Không có một proxy, service mesh hay sản phẩm IAM nào **tự động** thực thi đúng mọi business authorization, backup và logging.

Nó đòi **kiến trúc identity, policy, telemetry, kiểm tra liên tục và quản lý thay đổi**.

### 23.3. Lỗi có thể cùng nguồn dù có danh tính mạnh

Nếu mọi service dựa vào một identity provider, sự cố provider có thể ảnh hưởng khả năng xác minh hoặc cấp mới credentials. Cần thiết kế timeout/cache/fail-safe rõ theo loại operation, không tự động chuyển sang “allow all” khi provider mất kết nối.

### 23.4. Least privilege theo thời gian

Quyền có thể được cấp theo nhu cầu và thu hồi khi hết nhiệm vụ. Một nhân viên support không nên giữ quyền production admin vĩnh viễn chỉ vì đã từng xử lý một sự cố.

### 23.5. Đánh giá lại quyền

Khi user đổi bộ phận, service đổi chức năng hoặc vendor kết thúc hợp tác, quyền cũ có thể thành thừa. Định kỳ review roles, scopes và secrets là **lớp vận hành** không thể thay bằng TLS hoặc firewall.

## 24. Tính độc lập của các lớp phải được kiểm chứng như thế nào?

Một kiến trúc có thể trông đẹp trên slide nhưng thất bại đồng thời nếu một thay đổi ở cấu hình chung vô hiệu hóa tất cả.

### 24.1. Vẽ dependency graph của kiểm soát

```mermaid
flowchart TB
    IDP["Identity provider"] --> GW["Gateway authentication"]
    IDP --> APP["Application identity context"]
    GW --> DB["Application DB access"]
    APP --> DB
    LOG["Audit collector"] --> DET["Detection team"]
    BAK["Independent backup storage"] --> REC["Recovery"]
```

Hình giúp thấy GW và APP cùng phụ thuộc IDP, còn audit/recovery có các phụ thuộc riêng. Nếu IDP cấu hình sai về issuer hoặc key, cả hai lớp auth có thể chịu cùng hậu quả.

### 24.2. Single point of failure

Một identity provider hoặc network gateway có thể trở thành điểm lỗi chung về availability. “Bảo mật mạnh” không đồng nghĩa phải cho cả hệ thống sập khi một dependency tạm ngắt, nhưng fallback không được tùy tiện mở quyền.

### 24.3. Các dạng lỗi của một lớp

| Lỗi | Cần thử |
| --- | --- |
| Không triển khai | Route/instance không áp middleware. |
| Cấu hình sai | Scope/allowlist/role rộng hơn dự định. |
| Bypass | Có đường truy cập không đi qua gateway. |
| Phụ thuộc hỏng | Auth provider, DNS, log pipeline không sẵn sàng. |
| Quy tắc thiếu | WAF không nhận diện lỗi nghiệp vụ. |
| Dữ liệu quá cũ | Cache quyền hoặc inventory không cập nhật. |
| Overload | Control tự trở thành bottleneck hay từ chối người hợp lệ. |

### 24.4. Fault injection có kiểm soát

Thử một trường hợp trong môi trường lab:

1. Giả lập gateway auth bị lỗi/không cung cấp identity context.
2. Gửi request từ caller không có quyền.
3. Xác minh backend **không tự coi missing identity là admin**.
4. Kiểm tra response không lộ PII, logs không chứa token.
5. Xác nhận health và đường phục hồi được quan sát đúng.

Không cần tấn công hệ thống thật ngoài phạm vi để chứng minh fail-safe behavior.

### 24.5. Không chỉ thử “bị từ chối”

Nếu lớp bảo vệ từ chối toàn bộ người dùng thì các negative tests đều có thể đạt, nhưng dịch vụ không còn hữu dụng.

Phải kiểm tra **happy path và denied path**: người có quyền được phục vụ, người không có quyền bị từ chối, dữ liệu giữ invariant, downtime và latency nằm trong mức chấp nhận.

### 24.6. Một lớp phát hiện không nên cùng bị mất với lớp ngăn chặn

Nếu logs chỉ nằm trong RAM cùng process và process crash khi xảy ra sự cố, khả năng điều tra có thể giảm. Hệ thống log/alert có thể cần **đường lưu giữ độc lập tương đối**, quyền xem riêng và cơ chế chống sửa trái phép theo mức rủi ro.

### 24.7. Độc lập tuyệt đối là không thực tế

Mọi hệ thống đều có một số phụ thuộc chung như điện, network, con người hoặc tổ chức vận hành. Mục tiêu không phải loại bỏ **mọi** shared dependency, mà là nhận diện **những phụ thuộc gây rủi ro đáng kể** và giảm tác động bằng thiết kế hợp lý.

## 25. Tình huống tổng hợp: một thư viện với nhiều lớp phòng vệ

Ứng dụng giả định có các nghiệp vụ:

- Thành viên đăng nhập và xem phiếu của mình.
- Thành viên tạo phiếu mượn một cuốn sách còn bản.
- Nhân viên upload ảnh bìa.
- Hệ thống phát event sau khi phiếu được tạo để gửi email.
- Quản trị viên deploy phiên bản mới và khôi phục dữ liệu khi cần.

### 25.1. Sơ đồ kiến trúc

```mermaid
flowchart TD
    U["Browser / member"] --> EDGE["Edge / Gateway: TLS, limits, auth"]
    EDGE --> LOAN["Loan API: authz, schema, invariants"]
    EDGE --> MEDIA["Media API: upload policy"]
    LOAN --> DB[("Loan DB: roles, constraints, transactions")]
    LOAN --> OUT[("Outbox / Broker")]
    OUT --> MAIL["Notification worker"]
    MEDIA --> IMG["Isolated image worker"]
    IMG --> OBJ[("Object storage: private ACL")]
    DB -.-> BACK[("Backup with recovery plan")]
    EDGE -.-> OBS["Logs, metrics, audit"]
    LOAN -.-> OBS
    DB -.-> OBS
    MAIL -.-> OBS
    CI["Build / deploy pipeline"] -.-> LOAN
    CI -.-> MEDIA
```

### 25.2. Bảng tài sản và điều kiện cần đúng

| Tài sản | Security invariant | Nếu bị vi phạm |
| --- | --- | --- |
| Phiếu mượn | User chỉ đọc/sửa phiếu theo quyền trên owner/tenant. | Lộ hoặc thay đổi dữ liệu cá nhân. |
| Tồn kho | Không âm; một bản cuối không được cho hai ý định khác nhau mượn thành công. | Sai toàn vẹn và quyền lợi người dùng. |
| Session/token | Không bị ghi log/công bố và được thu hồi theo policy. | Người không có quyền dùng session. |
| Ảnh bìa và file tạm | Không làm cạn worker; không mở đường tới host/đích không được phép. | Gián đoạn, vượt quyền mạng, lộ dữ liệu. |
| LoanCreated event | Chỉ phát theo nguồn có thẩm quyền; tác dụng consumer không nhân đôi sai. | Thông báo/giao dịch sai. |
| DB/backup | Phiếu đã xác nhận có thể phục hồi theo failure model. | Mất dữ liệu/không đủ khả năng khôi phục. |
| CI credentials | Code chưa được tin cậy không có quyền phát hành production. | Chiếm quyền triển khai/lan rộng. |

### 25.3. Luồng 1: đọc phiếu mượn

Giả sử người dùng A muốn đọc phiếu `LN-104` của B:

```text
Request của A với token A
        |
        v
Gateway kiểm tra token + rate limit  ---- có thể cho qua vì A hợp lệ
        |
        v
API kiểm tra "A có quyền trên LN-104?" ---- phải từ chối nếu không
        |
        v
DB query scoping / limited role
        |
        v
Response minimization / cache policy
        |
        v
Audit các lượt denied theo chính sách
```

Nếu gateway chỉ xác thực token, **đó không phải lỗ hổng của gateway** miễn gateway không được giao trách nhiệm kiểm tra quyền từng phiếu. Lớp quyết định quyền phải ở nơi có **ngữ cảnh nghiệp vụ**.

### 25.4. Luồng 2: tạo phiếu khi sách sắp hết

Hai requests cùng thấy `available=1` ở cache. Một lớp kiểm tra UI không thể bảo đảm tồn kho đúng vì race.

| Lớp | Vai trò |
| --- | --- |
| UI | Cho người dùng biết tồn kho tham khảo. |
| API authorization | Kiểm tra quyền mượn và điều kiện thành viên. |
| API validation | Mã sách và request hợp lệ. |
| DB conditional update | Chỉ trừ một bản nếu còn sách. |
| Transaction | Tạo phiếu và trừ tồn kho cùng ranh giới nguyên tử thích hợp. |
| DB constraint | Ngăn trạng thái âm nếu có đường code khác sai. |
| Audit/monitoring | Phát hiện lỗi, đối soát tồn kho. |

Ở đây **transaction và constraint** bổ sung cho nhau; cả hai không thay authentication hoặc rate limit.

### 25.5. Luồng 3: upload ảnh bìa

Nhân viên có quyền upload không có nghĩa **mọi file** và mọi kích cỡ đều được chấp nhận.

- Gateway hạn chế request size.
- Media API xác minh role upload.
- Handler kiểm tra file type/metadata theo policy và không tin filename làm path.
- Decoder chạy trong worker có giới hạn RAM/CPU, ít quyền và egress bị giới hạn.
- Object lưu private hoặc public theo chính sách, key do server quản lý.
- Download bảo vệ content type và quyền truy cập.
- Cleanup loại bỏ files tạm và objects lỗi theo retention.

Nếu antivirus/decoder bỏ sót một file bất thường, worker isolation có thể **giới hạn hậu quả**; nếu worker an toàn, storage ACL vẫn cần để không lộ nội dung riêng.

### 25.6. Luồng 4: phát thông báo sau commit

Một service có thể commit Loan DB rồi crash trước khi publish event. Một mẫu là ghi **outbox record trong cùng transaction** với phiếu mượn, worker phát về sau; consumer dùng event ID/dedup.

**Outbox không bảo đảm email vật lý chỉ được gửi đúng một lần** nếu publisher/consumer/email provider có thể retry và thất lạc ACK. Phòng vệ đúng phải ghi rõ mức bảo đảm và có đường kiểm tra side effect.

### 25.7. Luồng 5: triển khai phiên bản mới

Những lớp:

1. Code review/branch protection.
2. Tests và dependency inventory.
3. CI workflow tách quyền untrusted code với secrets.
4. Artifact provenance/signing theo mức yêu cầu.
5. Deployment approval/admission policy.
6. Runtime least privilege và security monitoring.
7. Rollback/backup/restore plan.

Một artifact ký đúng vẫn có thể chứa lỗi business authorization; runtime tests và least privilege còn cần thiết.

### 25.8. Nếu lớp thứ nhất thất bại?

| Một lớp thất bại | Lớp bổ sung được kỳ vọng | Kiểm tra thực tế |
| --- | --- | --- |
| Rate limit gateway bỏ sót request | API authz + quota/DB controls. | Request ngoài quyền vẫn bị từ chối. |
| UI bỏ qua validation | Server schema + transaction. | Không ghi record sai hoặc gây tiêu thụ vô hạn. |
| API handler quên giới hạn tồn kho | DB conditional update/constraint. | Không có tồn kho âm và phiếu trùng khi concurrent. |
| File scanner không phát hiện nội dung lạ | Decoder/resource limits + sandbox. | Worker không vượt quotas; file không được công bố ngoài policy. |
| Process crash sau DB commit | Outbox + idempotent consumer. | Event vẫn có đường phát lại, không nhân đôi side effect sai. |
| Một DB host hỏng | Recovery/failover/backup theo thiết kế. | Restore đáp ứng RPO/RTO đã đặt. |
| Một account ứng dụng bị lộ | IAM/DB roles và network policy hạn chế. | Account không đọc/ghi các tài nguyên ngoài nhiệm vụ. |
| CI dependency có bug | Runtime authz, isolation, detection. | Không suy chuỗi cung ứng an toàn là đủ; đánh giá phạm vi khi có sự cố. |

### 25.9. Giới hạn của bảng

Các biện pháp được ghi trong bảng là **dự kiến theo threat model**, không phải lời khẳng định hệ thống thực đã triển khai. Cần xác minh với:

- Policy và cấu hình đã phát hành.
- Tests với ít nhất hai identities và concurrent requests.
- Trạng thái các process/volumes/credentials.
- Kết quả backup restore drill.
- Logs/metrics và bằng chứng giám sát.

### 25.10. Khi nào kiến trúc đơn giản hơn là hợp lý?

Với một ứng dụng quy mô nhỏ, **modular monolith + DB transactional** có thể dễ phân quyền và vận hành hơn nhiều microservices. Phòng vệ nhiều lớp **không có nghĩa phải chia mọi chức năng thành service riêng**.

Số ranh giới mạng tăng có thể làm tăng chi phí auth, distributed consistency, secrets và monitoring. Chỉ tách khi lợi ích nghiệp vụ/khả năng mở rộng xứng đáng.

## 26. Ma trận: biện pháp nào bảo vệ mục tiêu nào?

Các biện pháp thường bị nhắc như một danh sách công cụ. Bảng sau đặt chúng vào đúng **mục tiêu và giới hạn**.

| Biện pháp | Có thể giúp | Không tự giải quyết |
| --- | --- | --- |
| HTTPS/TLS | Bảo vệ kênh truyền và endpoint identity theo cấu hình. | BOLA, SQL injection, user permission, backup leak. |
| MFA | Giảm một số rủi ro đăng nhập trái phép. | Một user hợp lệ truy cập record ngoài quyền, token/session misuse. |
| Firewall/network policy | Hạn chế đường kết nối theo policy. | Lỗi logic nằm trong API được phép truy cập. |
| WAF | Lọc một số mẫu HTTP/request. | Mọi business logic flaw, transaction race, internal paths. |
| CORS | Giới hạn browser đọc cross-origin response. | API authentication/authorization, clients không phải browser. |
| CSP | Hạn chế một số script execution theo policy. | Sửa mọi XSS hoặc object authorization. |
| Server validation | Loại input sai dạng/giới hạn. | Authorization, atomicity và mọi sink-context injection. |
| SQL parameters | Phân biệt SQL data values và syntax. | DB roles quá rộng, output XSS, business authorization. |
| Object-level authz | Kiểm tra quyền từng resource. | Network DoS, khôi phục khi storage hỏng. |
| Least-privilege DB role | Giảm tác động nếu credential bị lộ. | Lỗi ứng dụng trả record ngoài quyền nếu role vẫn đọc được. |
| Transaction/constraint | Bảo vệ những invariant dữ liệu đã mô tả. | Quyền xem thông tin, mất toàn bộ backup, log leak. |
| Encryption at rest | Giảm một số rủi ro truy cập trái phép vào storage bytes. | API lộ dữ liệu sau giải mã, sai ACL, mất keys. |
| Antivirus/file scanning | Phát hiện một số nội dung nguy hiểm. | Parser bugs, zip bombs/resource exhaustion, storage ACL. |
| Rate limit | Giới hạn số request theo policy. | Một request tốn quá nhiều tài nguyên, mọi loại DDoS. |
| Backup | Hỗ trợ khôi phục sau mất/hỏng dữ liệu. | Ngăn PII leak hoặc xóa nhầm từ đầu. |
| Replication | Giảm phụ thuộc một số node/failure domains. | Xóa nhầm lan tới replicas, thiếu backup history. |
| Audit logging | Bằng chứng truy vết và phát hiện. | Tự chặn mọi hành vi không đúng. |
| Security scanner | Tìm một số mẫu lỗi/lỗ hổng đã biết. | Chứng minh hệ thống không có bug hoặc policy đúng. |
| Artifact signing | Xác minh provenance/integrity theo trust model. | Bug trong artifact được ký. |
| Secret rotation | Giảm thời gian hiệu lực credential cũ. | Root cause làm lộ secret mới hoặc thay đổi dữ liệu đã xảy ra. |

### 26.1. Không thể chọn biện pháp chỉ bằng tên CVE/lỗi

Hai hệ thống cùng bị “API lộ dữ liệu” có thể có các đường nguyên nhân khác nhau:

- BOLA trong handler.
- Cache key không có user/tenant context.
- Export endpoint không lọc.
- Bucket chứa báo cáo private bị đặt public.

Vì thế **biện pháp phải theo đúng đường gây hại**, không phải chỉ theo tên nhóm rủi ro.

### 26.2. Controls ở những tầng khác nhau có thể bảo vệ cùng bất biến

Đối với tồn kho không âm:

- UI hiển thị thông tin tham khảo.
- API kiểm tra request.
- DB conditional update/constraint.
- Monitoring cảnh báo invariant violation.
- Recovery plan giúp sửa khi code trước đây đã lưu dữ liệu sai.

Lớp UI không có thẩm quyền cuối cùng nhưng vẫn cải thiện UX; DB là nơi chính để **bảo vệ concurrency invariant**.

### 26.3. Độ sâu hợp lý phụ thuộc tác động

Một file README công khai có thể không cần cùng mức kiểm soát như access token admin hay dữ liệu thanh toán. Thiết kế theo **giá trị tài sản và mô hình đe dọa**, không áp một sơ đồ đắt tiền cho tất cả dữ liệu.

## 27. Chi phí, độ phức tạp và đánh đổi khi thêm lớp bảo vệ

**Defense in depth không phải “cứ thêm lớp cho đến khi hết ngân sách”.** Mỗi lớp cần giá trị rủi ro giảm được và chi phí duy trì.

### 27.1. Những loại chi phí

- **Độ trễ:** một proxy kiểm tra danh tính có thể thêm network hop.
- **Khả dụng:** nếu identity provider lỗi, nhiều services có thể không xác thực được.
- **Chi phí hạ tầng:** compute, logs, storage, license và monitoring.
- **Con người:** review policies, xử lý alert, khôi phục khi lỗi.
- **Phát triển:** phiên bản API/SDK, credentials, test setup.
- **Độ phức tạp:** nhiều thành phần có thể tạo sai cấu hình hoặc đường bypass mới.

### 27.2. Dùng risk-based prioritization

Một cách so sánh:

| Kịch bản | Tác động | Phơi lộ | Biện pháp ưu tiên hợp lý |
| --- | --- | --- | --- |
| API công khai lộ PII giữa users. | Cao. | Rộng theo endpoint. | Sửa object authz + cross-user tests ngay. |
| DB role có quyền admin không cần. | Cao nếu credentials lộ. | Phụ thuộc service exposure. | Giảm scopes, tách role, audit. |
| Một cache metadata công khai hết hạn sớm. | Thấp hơn theo giả định. | Rộng nhưng không nhạy cảm. | Cải thiện cache config, không nhất thiết incident nghiêm trọng. |
| Backup chưa từng restore test. | Có thể rất cao khi xảy ra sự cố. | Tùy failure model. | Restore drill và đối soát dữ liệu. |

Mức ưu tiên thật phải dựa vào **bằng chứng hệ thống cụ thể**; bảng chỉ minh họa cách cân nhắc tác động/phơi lộ.

### 27.3. Một chính sách có thể làm hỏng nghiệp vụ

Ví dụ một rule chặn toàn bộ file upload làm giảm nguy cơ upload attack nhưng cũng phá chức năng nhân viên cập nhật ảnh bìa. Thiết kế cần:

- Giới hạn đúng định dạng/kích cỡ.
- Xử lý file bằng worker ít quyền.
- Quota và quyền rõ.
- Kiểm thử cho file hợp lệ lẫn không hợp lệ.

Một kiểm soát làm dịch vụ **không thể sử dụng** không tự được coi là thành công.

### 27.4. Complexity budget

Đội nhỏ có thể bắt đầu với:

1. Authentication và object-level authorization rõ.
2. Input validation và parameterized queries.
3. DB role/scopes phù hợp.
4. TLS và secret handling đúng.
5. Quotas cho endpoint đắt.
6. Audit quan trọng và backup restore test.

Sau đó thêm các lớp chuyên biệt theo rủi ro còn lại. Đây là **thứ tự minh họa**, không phải checklist áp dụng cố định cho mọi lĩnh vực.

### 27.5. Chi phí sai cấu hình có thể cao hơn lợi ích dự kiến

Khi thêm service mesh, WAF, proxy và policy engines, cần có người hiểu **đường request thực**, cơ chế chuyển identity và cách xử lý outage. Một lớp phức tạp nhưng không ai kiểm soát được có thể trở thành nguồn rủi ro.

### 27.6. Phân biệt compliance và security outcome

Một checklist tuân thủ giúp nhắc kiểm soát cần có; nhưng “đã đánh dấu tất cả ô” không chứng minh hệ thống chịu được đường tấn công được mô tả. Đầu ra nên gắn với **invariants, tests và khả năng vận hành**.

## 28. Quyền riêng tư và vòng đời dữ liệu: nhiều bản sao cùng cần được bảo vệ

Một API có thể bảo vệ dữ liệu khi đọc, nhưng các bản sao khác lại làm lộ thông tin.

### 28.1. Đường sao chép dữ liệu

```text
Phiếu mượn trong DB
  |------> Read replica
  |------> Cache
  |------> Search index
  |------> Analytics export
  |------> Email event
  |------> Backup
  |------> Logs / traces (nếu vô tình chứa dữ liệu)
```

Mỗi bản sao có quyền, thời hạn và điểm xóa/khôi phục riêng. Không thể suy rằng vì DB chính có encryption, **tất cả** các bản sao đều có chính sách giống DB chính.

### 28.2. Data minimization là một lớp giảm tác động

Nếu notification chỉ cần `loan_id`, tên sách và email người nhận, có thể không cần gửi cả lịch sử chi tiết của thành viên trong event. **Giảm lượng dữ liệu lan truyền** giúp giảm phạm vi lộ nếu một consumer/log bị xâm nhập.

### 28.3. Retention

Không phải dữ liệu bền vững phải giữ vĩnh viễn. Cần nêu:

- Mục đích lưu.
- Thời hạn theo nghiệp vụ/pháp luật áp dụng.
- Quyền đọc/sửa/xóa.
- Xử lý backup, export và bên thứ ba.
- Bằng chứng xóa/ẩn danh theo mức khả thi và policy.

### 28.4. Mã hóa không làm retention trở nên không quan trọng

Ciphertext bị mất khóa hoặc lộ khóa trong tương lai vẫn có rủi ro khác nhau; giữ quá nhiều dữ liệu không cần thiết làm tăng hậu quả khi quyền bị lộ. **Privacy và security** phải được xem cùng vòng đời dữ liệu.

### 28.5. Cache key gắn với quyền

Nếu Loan API cache response chỉ theo `loan_id`, người dùng khác có thể nhận dữ liệu đã cache nếu authorization không được thực thi đúng ở tầng cache.

Kiểm soát có thể là không cache dữ liệu private ở nơi dùng chung, hoặc có cache key và policy gắn với user/tenant/quyền, cùng kiểm tra authorization trước khi trả.

### 28.6. Data masking trong logs/support

Nhân viên hỗ trợ cần biết request nào lỗi, không nhất thiết cần xem toàn bộ email/token. Trình bày thông tin đã mask, cấp quyền hỗ trợ có thời hạn và ghi audit giúp giảm lộ dữ liệu qua con người.

## 29. Kiểm thử phòng vệ nhiều lớp theo kịch bản, không theo số công cụ

Một phép thử đúng nên gắn với **security invariant** và **điểm thất bại có thể xảy ra**.

### 29.1. Happy path và negative path

Đối với đọc phiếu:

```text
User A + phiếu A -> được phép và có dữ liệu đúng
User A + phiếu B -> bị từ chối hoặc không có dữ liệu riêng của B
User B + phiếu A -> bị từ chối
Thiếu token       -> bị từ chối
Role không đủ     -> bị từ chối
```

Kiểm tra cả body, headers, cache và logs theo threat model.

### 29.2. Test lớp 1 thất bại, lớp 2 có tiếp tục bảo vệ?

Ví dụ trong lab:

- Tắt/bỏ qua client-side validation; server vẫn từ chối payload sai.
- Gửi request hợp lệ qua network nhưng ngoài quyền; API vẫn từ chối.
- Cho media parser gặp file không hỗ trợ; worker không vượt quota.
- Giả lập DB role thiếu quyền; app fail an toàn thay vì trả success giả.
- Mất một replica; backup/restore vẫn có đường theo RPO/RTO.

Không cần **cố tình vô hiệu hóa mọi lớp production** để test; dùng môi trường kiểm soát, test identity và fault injection theo quy trình.

### 29.3. Test common-mode failure

Giả sử hai lớp phụ thuộc identity provider. Có thể tạo test cho:

1. Provider không phản hồi.
2. Token sai issuer/audience.
3. Identity context thiếu.
4. Backend nhận request qua đường bypass.
5. Cache quyền có dữ liệu cũ sau revoke.

Kiểm tra cách hệ thống **deny, degrade hoặc yêu cầu retry** theo chính sách từng loại thao tác.

### 29.4. Test integrity khi concurrency

Hai requests cùng mượn bản cuối qua hai API instances. Kiểm tra:

- Chỉ tối đa một ý định mượn hợp lệ thành công.
- DB không có tồn kho âm.
- Retry với cùng idempotency key không tạo tác dụng phụ trùng.
- Khi response bị mất sau commit, có thể tra lại trạng thái đúng.

### 29.5. Kiểm tra đường dữ liệu phụ

Thử cùng một hồ sơ ngoài quyền qua:

- Endpoint chi tiết.
- Endpoint danh sách/tìm kiếm.
- Export.
- Cache và read replica.
- Đường tải object.
- Notification preview/support tool.

Một test thành công ở một route **không chứng minh toàn bộ attack surface** được bảo vệ.

### 29.6. Testing không thay vận hành

Một test có thể chứng minh cấu hình hiện tại. Ngày hôm sau có thể có một change đưa bucket sang public. Vì vậy cần **change controls, drift detection, observability và review định kỳ**.

### 29.7. Dùng mô hình evidence

| Control | Kiểm chứng kỹ thuật | Bằng chứng vận hành |
| --- | --- | --- |
| Object authz | Integration tests cross-user/cross-tenant. | Audit denied access theo policy. |
| DB least privilege | Test role không có quyền ngoài nhiệm vụ. | Review GRANT/IAM khi thay chức năng. |
| TLS identity | Test kết nối từ chối endpoint sai hostname/trust. | Cert expiry/rotation alerts. |
| Upload isolation | File test vượt quota; worker không vượt resource budget. | CPU/RAM/queue saturation metrics. |
| Backup/restore | Restore drill với invariant checks. | Tuổi backup và kết quả diễn tập gần nhất. |
| CI secret separation | Review jobs với untrusted code identity. | Audit secret access/deploy approvals. |

## 30. Đánh giá rủi ro còn lại và ra quyết định

Không có kiến trúc thực tế nào có thể chứng minh an toàn tuyệt đối trước mọi tác nhân/sự cố. Do đó cần quản lý **residual risk**.

### 30.1. Một threat register nhập môn

| ID | Kịch bản | Các lớp kiểm soát | Giới hạn còn lại | Hành động |
| --- | --- | --- | --- | --- |
| R-01 | User A đọc phiếu B. | Gateway auth + API owner/tenant check + DB query scoping + audit. | Route export/cache có thể bị bỏ sót. | Test toàn bộ đường đọc. |
| R-02 | Tạo phiếu vượt tồn kho. | Business validation + conditional update + transaction + constraint. | Sai business rule hoặc lỗi tích hợp. | Concurrency/invariant tests. |
| R-03 | Upload gây cạn RAM. | Gateway size limit + parser/resource quotas + worker isolation. | Định dạng mới hoặc rule không đủ. | Load/fault tests, monitoring. |
| R-04 | Credential DB bị lộ. | Secret manager + scoped role + network policy + rotation. | Kẻ tấn công còn quyền trong thời gian hợp lệ. | Review scopes, alert, runbook. |
| R-05 | Backup bị xóa nhầm. | Access control + independent copy + versioning + restore drill. | Failure domains có thể còn chung. | Kiểm tra xóa/khôi phục theo policy. |
| R-06 | CI chạy code chưa tin với deploy token. | Tách workflows + scoped creds + review/admission. | Sai cấu hình khi đổi pipeline. | CI permission tests và drift alert. |

Đây là **các kịch bản giả định** của ứng dụng minh họa, không phải xác nhận có lỗ hổng trên một dịch vụ thật.

### 30.2. Điều kiện để coi một biện pháp đã có hiệu lực

Không đủ khi viết “đã bật TLS”:

- Tất cả đường cần bảo vệ thực sự dùng TLS?
- Client có xác minh đúng server identity?
- Cert/keys có được quản lý vòng đời?
- Có đường bypass không?
- Khi cert hết hạn, alert và quy trình khôi phục ra sao?

Tương tự, “đã bật RLS” cần test quyền trên toàn bộ query paths và mọi privileged bypass role.

### 30.3. Mức phơi lộ và impact quyết định ưu tiên

Lỗi BOLA đã tái hiện ở API công khai chứa PII thường cần ưu tiên lớn. Thiếu một chỉ số metrics không quan trọng bằng **một đường rò dữ liệu đã xác nhận**, dù cả hai đều là tickets.

Không nên cố đánh giá mọi rủi ro thành “Critical” hoặc giả vờ tính xác suất chính xác khi thiếu dữ liệu.

### 30.4. Quyết định chấp nhận rủi ro

Nếu không thể sửa ngay, cần ghi:

- Rủi ro và phạm vi bị ảnh hưởng.
- Kiểm soát tạm thời có thể xác minh.
- Người có thẩm quyền ra quyết định.
- Thời hạn và điều kiện đánh giá lại.
- Tín hiệu cảnh báo hoặc điều kiện dừng phát hành.

Không để một lỗ hổng nghiêm trọng đã biết trong trạng thái “đã chấp nhận” vĩnh viễn mà không có trách nhiệm.

### 30.5. Phân biệt security outcome và compliance checkbox

Một framework/chứng nhận có thể tạo cấu trúc đánh giá, nhưng kết quả cần kiểm chứng vẫn là:

> “Một user ngoài quyền có lấy được dữ liệu không? Một process bị lộ credential có thể làm gì? Nếu một lớp thất bại, hệ thống có phát hiện và phục hồi trong mục tiêu không?”

Chứng cứ thực nghiệm, thiết kế rõ và trách nhiệm vận hành quan trọng hơn việc đếm số hàng checklist được đánh dấu.

## 31. Những ngộ nhận phổ biến về phòng vệ nhiều lớp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Có HTTPS thì toàn hệ thống an toàn.” | TLS bảo vệ kênh, không thay business authorization, data retention hay backup. |
| “MFA chứng minh người dùng được làm mọi việc.” | Xác thực danh tính không thay cấp quyền thao tác/tài nguyên. |
| “Token hợp lệ là đủ để đọc bất kỳ ID nào.” | Cần object-level và tenant authorization. |
| “Dùng UUID thay số tăng dần sẽ giải quyết BOLA.” | ID khó đoán không thay kiểm tra quyền trên record. |
| “Cứ thêm WAF là sửa được lỗi logic.” | WAF không tự hiểu mọi bất biến của ứng dụng. |
| “Có ba firewall thì gấp ba mức bảo mật.” | Nếu cùng policy/đường bypass, các lớp có thể thất bại cùng nguồn. |
| “Chỉ cần client-side validation.” | Client là nguồn dữ liệu có thể bị điều khiển; server phải kiểm tra. |
| “Parameterize SQL thì khỏi cần authz.” | SQL injection và quyền đọc record là hai rủi ro khác nhau. |
| “Cấm dấu nháy là phòng SQL injection.” | Cần parameter binding và kiểm soát sink/context; không làm hỏng dữ liệu hợp lệ. |
| “CSP sửa được mọi XSS.” | Output encoding/sanitization đúng context vẫn là trách nhiệm chính. |
| “SameSite xử lý mọi CSRF.” | Còn tùy browser, session và loại request; dùng chiến lược CSRF đầy đủ. |
| “CORS ngăn mọi client gửi request tới API.” | CORS là cơ chế browser, không thay server auth. |
| “Firewall private subnet chứng minh caller đáng tin.” | Internal services có thể bị xâm nhập; vẫn cần service identity/authz. |
| “mTLS cho phép service gọi mọi method.” | mTLS xác thực endpoint theo policy, không tự cấp mọi operation. |
| “Mã hóa DB thì dù API lộ dữ liệu cũng không sao.” | Ứng dụng có quyền giải mã/đọc vẫn có thể trả record ngoài quyền. |
| “Encryption at rest thay backup.” | Mã hóa không khôi phục bytes đã bị xóa/hỏng. |
| “Backup thay phân quyền.” | Backup không ngăn lộ PII hoặc sửa sai ngay từ đầu. |
| “Replication thay backup lịch sử.” | Xóa nhầm có thể lan sang mọi replica. |
| “Có backup job SUCCESS là chắc chắn restore được.” | Phải thử khôi phục, schema, khóa, ứng dụng và thời gian. |
| “Đã lưu log nghĩa là đã phát hiện và xử lý.” | Logs cần bảo vệ, monitor, alert và người nhận hành động. |
| “Ghi toàn bộ token vào log giúp điều tra tốt hơn.” | Log secret tạo đường lộ dữ liệu; dùng minimization/redaction. |
| “Rate limit chặn mọi DoS.” | Một request vẫn có thể gây tốn CPU/DB/RAM; cần resource limits. |
| “Antivirus bảo đảm parser không thể lỗi.” | Scanner không thay sandbox, giới hạn tài nguyên và cập nhật decoder. |
| “File .jpg chắc chắn là ảnh an toàn.” | Extension/header do client khai; phải validate bytes/format và xử lý có giới hạn. |
| “Chỉ cần kiểm tra URL chứa tên miền cho phép để chặn SSRF.” | Cần parse, kiểm tra đích sau DNS, redirects, kết nối và egress. |
| “Container là ranh giới không thể bị vượt qua.” | Quyền OS/runtime/mount/capabilities và bugs còn ảnh hưởng. |
| “Có service mesh thì backend không cần authz.” | Network/service identity không thay quyền trên dữ liệu nghiệp vụ. |
| “Queue bảo đảm event gửi đúng một lần.” | Retry/ACK có thể tạo duplicate; consumer cần idempotency. |
| “Outbox nghĩa là email gửi đúng một lần vật lý.” | Publisher/consumer có thể retry; side effects cần hợp đồng riêng. |
| “Tăng thêm proxy không có tác dụng phụ.” | Proxy tăng dependency, latency, cấu hình và đường bypass có thể có. |
| “Artifact ký đúng thì không có bug.” | Ký giúp provenance/integrity theo mô hình, không chứng minh code đúng. |
| “Dependency scanner bắt mọi vấn đề bảo mật.” | Scanner không chứng minh logic nghiệp vụ đúng hoặc không còn lỗi chưa biết. |
| “Code review thành công nghĩa là IAM production đúng.” | Cần review cấu hình triển khai và kiểm tra quyền thực tế. |
| “Cả gateway và API cùng dùng một header là hai xác thực độc lập.” | Nếu header không được xác minh, đó là common-mode failure. |
| “Ba lớp chặn mỗi lớp 99% ⇒ tự động 99,9999%.” | Không thể nhân xác suất nếu không có giả định độc lập có căn cứ. |
| “Zero Trust là mua một sản phẩm.” | Là tập nguyên tắc identity, policy và kiểm chứng liên tục. |
| “Fail closed nghĩa là phải từ chối mọi traffic trong mọi lỗi.” | Cần policy theo mức rủi ro; public metadata có thể degrade khác giao dịch nhạy cảm. |
| “Chặn hết request là an toàn và thành công.” | Security phải cùng đáp ứng yêu cầu chức năng/availability. |
| “Một lớp bị lỗi thì những lớp khác chắc chắn hoạt động.” | Cần test failure scenarios, dependencies và bypass paths. |
| “Càng nhiều controls càng tốt.” | Controls dư thừa/khó vận hành có thể tạo rủi ro và chi phí. |
| “Control nằm trong tài liệu nghĩa là đang hoạt động.” | Cần bằng chứng code/config/test/operations. |
| “Một negative test đạt nghĩa là mọi đường đọc đều bảo vệ.” | Phải kiểm tra export, cache, admin, replica, logs, backup. |
| “Có metric alert thì không cần incident plan.” | Cần người phụ trách, runbook, điều tra, khắc phục và phục hồi. |
| “Rotate secret giải quyết mọi hệ quả của việc lộ.” | Phải sửa nguồn rò rỉ và điều tra các thao tác đã xảy ra. |
| “Security có thể đạt trạng thái rủi ro bằng 0.” | Phải quản lý residual risk theo mô hình đe dọa. |
| “Một lần ký checklist là đủ mãi mãi.” | Phải cập nhật khi kiến trúc, quyền, dữ liệu và dependency thay đổi. |

## 32. Bài tập có lời giải

Các bài tập tập trung vào **suy luận kiến trúc và phòng vệ**, không yêu cầu kiểm thử trái phép trên dịch vụ thật. Với những ví dụ code hoặc giao thức, hãy sử dụng môi trường lab và dữ liệu giả được phép.

### Bài 1 — Mục tiêu chính của defense in depth

Vì sao việc đặt ba biện pháp bảo mật vào hệ thống không tự chứng minh đã đạt phòng vệ nhiều lớp?

**Đáp án:** các biện pháp có thể cùng chức năng, cùng cấu hình sai hoặc cùng bị bypass. Cần xác định **tài sản/kịch bản**, vị trí và tác dụng khác nhau, cách thất bại, phép kiểm chứng và residual risk.

### Bài 2 — Authentication và authorization

Người dùng A đăng nhập bằng MFA thành công rồi yêu cầu phiếu thuộc B. Lớp nào phải quyết định có trả record không?

**Đáp án:** **object-level authorization** ở API/nguồn dữ liệu có thẩm quyền. MFA và session authentication xác minh A là ai, không tự cho quyền xem phiếu của B.

### Bài 3 — HTTPS và BOLA

Request dùng HTTPS hợp lệ, certificate đúng nhưng server trả dữ liệu của B cho A. HTTPS có lỗi không?

**Đáp án:** không nhất thiết. TLS có thể bảo vệ kênh **đúng hợp đồng**; lỗi nằm ở kiểm tra quyền nghiệp vụ. Cần object/tenant scoping và test truy cập chéo.

### Bài 4 — Firewall và DB credentials

DB chỉ mở port trong private subnet nhưng Loan service dùng tài khoản DB có quyền admin toàn server. Có một lớp nào còn cần sửa?

**Đáp án:** **least-privilege DB role** cùng quản lý secrets và service authorization; firewall hạn chế đường kết nối, không tự giảm quyền của credential đã được phép.

### Bài 5 — SQL parameter binding

Đoạn sau:

```python
conn.execute("SELECT * FROM loans WHERE loan_id = ?", (loan_id,))
```

đã bảo vệ người dùng khỏi đọc phiếu của người khác chưa?

**Đáp án:** chưa. Nó parameterize value để giảm rủi ro SQL injection do nối chuỗi, nhưng chưa có owner/tenant check. Cần quyền trên record trong query/policy.

### Bài 6 — Nhiều lớp nhưng cùng nguồn

Gateway và backend đều tin `X-User-Id` do client tự gửi. Vì sao hai lớp chưa độc lập?

**Đáp án:** cả hai dựa vào một identity claim chưa được xác minh. Nếu claim giả, hai lớp cùng sai. Phải xác thực nguồn identity/đường truyền và quyền tại từng biên.

### Bài 7 — Lớp phát hiện

API đã ghi audit cho các lần truy cập phiếu nhưng không kiểm tra chủ sở hữu. Audit có ngăn thông tin bị lộ ngay không?

**Đáp án:** không. Audit là detective/accountability; cần preventive authz để chặn truy cập trước khi trả dữ liệu.

### Bài 8 — Phân loại kiểm soát

Ghép: (1) giới hạn quyền DB role; (2) alert về quyền storage public; (3) restore DB từ backup.

**Đáp án:** (1) giới hạn tác động/preventive; (2) detective; (3) recovery. Một biện pháp có thể hỗ trợ nhiều loại nhưng có **trọng tâm**.

### Bài 9 — Rủi ro tồn dư

Một rate limiter đã được bật, team ghi “DoS risk = 0”. Vì sao không hợp lý?

**Đáp án:** rate limit chỉ giới hạn requests theo key/policy. Một request nặng, đường bypass hoặc dependency bị overload vẫn có thể gây gián đoạn. Cần quota, resource budgets, backpressure, monitoring và đánh giá residual risk.

### Bài 10 — Input validation

`book_id` vượt qua regex đúng định dạng. Điều đó có chứng minh user được phép mượn sách ấy không?

**Đáp án:** không. Syntax validation khác existence, business availability, user authorization và concurrency invariant.

### Bài 11 — Client-side validation

Website không hiển thị nút “Xóa phiếu” cho user thường. Server vẫn cho user gửi request DELETE trực tiếp. Điểm yếu?

**Đáp án:** thiếu **server-side function/object authorization**. Ẩn nút là UI behavior, không phải lớp bảo vệ có thẩm quyền.

### Bài 12 — CSP

Một trang có CSP chặt nhưng template chèn HTML từ người dùng theo cách không an toàn. Có thể bỏ output encoding không?

**Đáp án:** không. CSP là defense in depth; cần encoding/sanitization theo ngữ cảnh ở nơi dữ liệu được dùng.

### Bài 13 — CSRF và HTTPS

Ứng dụng dùng cookie tự gửi và có endpoint đổi thông tin người dùng. Bật HTTPS có tự ngăn CSRF không?

**Đáp án:** không. CSRF liên quan browser, cookie và ý định request; cần CSRF token/Origin/SameSite theo chính sách cùng authz server.

### Bài 14 — CORS

API chỉ cho phép một origin qua CORS. Một chương trình CLI HTTP có thể vẫn gửi request không?

**Đáp án:** có thể. CORS không thay authentication/authorization trên server.

### Bài 15 — Mã hóa at rest

DB chứa phiếu được mã hóa trên ổ đĩa. API có lỗi trả phiếu B cho A. Mã hóa ổ đĩa có chặn API lộ dữ liệu sau khi đọc không?

**Đáp án:** không. Ứng dụng có quyền đọc/giải mã; phải kiểm tra quyền và nội dung response ở ứng dụng.

### Bài 16 — Hash mật khẩu

Team dùng SHA-256 trực tiếp cho mật khẩu, nói rằng “đã hash là an toàn”. Điều còn thiếu ở mức thiết kế?

**Đáp án:** nên dùng cơ chế **password hashing chuyên dụng** có salt, tham số chi phí phù hợp và bảo vệ session/login; một hash nhanh không được thiết kế để làm chậm đoán mật khẩu như các thuật toán chuyên dụng.

### Bài 17 — Khóa và backup

Backup được mã hóa tốt nhưng khóa giải mã bị mất. Có thể khôi phục nội dung theo đúng yêu cầu không?

**Đáp án:** không nếu không còn phương án lấy khóa hợp pháp. Key management/khôi phục khóa là một phần của bảo đảm recoverability.

### Bài 18 — Rotate secret

Sau khi thấy token bị ghi log, team rotate token nhưng giữ nguyên dòng log header. Rủi ro còn gì?

**Đáp án:** token mới có thể tiếp tục bị lộ. Cần sửa logging/redaction, điều tra phạm vi truy cập, revoke theo chính sách và thêm test.

### Bài 19 — Quản lý quyền process

API xử lý upload chạy với quyền OS cao không cần thiết. Nếu parser bị lỗi nghiêm trọng, quyền này ảnh hưởng gì?

**Đáp án:** tăng **blast radius** của sự cố. Chạy worker ít quyền, cách ly, quota và egress policy giúp giảm tác động.

### Bài 20 — Private IP

Member service chỉ nghe private IP. Có đủ để cho Loan service gọi mọi operation không?

**Đáp án:** không. Cần service identity, authz theo operation/resource và network policy; IP nội bộ không là bằng chứng người gọi được phép.

### Bài 21 — Firewall quá chặt

Team chặn mọi lưu lượng nội bộ để “đảm bảo không tấn công”, làm ứng dụng không thể gọi DB. Có được coi là kết quả tốt của defense in depth không?

**Đáp án:** không. Cần deny những đường không hợp lệ **nhưng vẫn cho phép đường nghiệp vụ cần thiết**; phải test happy path và denied path.

### Bài 22 — Egress và SSRF

Backend cho user nhập URL rồi fetch ảnh. Vì sao firewall inbound không bảo vệ đủ?

**Đáp án:** server có quyền **outbound** khác caller; có thể bị khiến truy cập endpoint không được phép. Cần URL validation theo scheme/host/địa chỉ kết nối, redirect, quota và egress policy.

### Bài 23 — Redirect và DNS

Ứng dụng kiểm tra URL ban đầu được phép rồi HTTP client theo redirect tới host khác. Cần kiểm tra ở điểm nào nữa?

**Đáp án:** ở **mỗi redirect/đích kết nối thực tế** theo chính sách, đồng thời kiểm tra IP sau resolve và vấn đề check–connect/re-resolution khi có liên quan.

### Bài 24 — Một request quá nặng

Rate limit 100 requests/phút; một người gửi 1 request tạo báo cáo quét toàn DB gây quá tải. Nên thêm những lớp nào?

**Đáp án:** resource/DB query budgets, hạn chế phạm vi báo cáo, async job + bounded queue, concurrency limits, timeout và observability. Rate limit theo số lượng đơn thuần không đủ.

### Bài 25 — Retry storm

Service downstream trả 503, các callers cùng retry ngay 100 lần khiến nó càng quá tải. Những lớp nào giúp?

**Đáp án:** timeout/deadline, retry cap, exponential backoff có jitter, circuit breaker, giới hạn in-flight và load shedding theo policy; không retry vô hạn.

### Bài 26 — Tồn kho và race condition

Hai users cùng thấy `available=1` trên UI. Mỗi request làm giảm tồn kho và tạo phiếu. Biện pháp nào trực tiếp bảo vệ không tạo hai phiếu cho cùng bản cuối?

**Đáp án:** conditional update cùng transaction và constraint phù hợp ở nguồn dữ liệu có thẩm quyền, kèm kiểm tra kết quả. UI validation/cache không giải quyết race giữa nhiều requests.

### Bài 27 — DB constraint

DB có `CHECK (available >= 0)`. Có thể bỏ mọi kiểm tra quyền mượn của user không?

**Đáp án:** không. Constraint ngăn một trạng thái dữ liệu sai đã mô tả, nhưng không xác định ai có quyền tạo phiếu hoặc mượn sách theo chính sách.

### Bài 28 — Transaction và xóa nhầm

Admin chạy lệnh xóa sai trong một transaction được commit thành công. ACID có tự khôi phục những record đã xóa không?

**Đáp án:** không. Cần role hạn chế, review/audit, backup/history và kế hoạch khôi phục/đối soát phù hợp.

### Bài 29 — Replication

Ba replicas đều đồng bộ lệnh xóa nhầm từ primary. Có thể coi số bản sao là đủ để quay về ngày hôm trước không?

**Đáp án:** không. Replication có thể lan lỗi logic; cần backup/history và restore drill, không chỉ nhiều bản sao trạng thái hiện tại.

### Bài 30 — Backup test

Backup job báo SUCCESS nhưng chưa bao giờ thử restore, khóa giải mã nằm trên cùng host có nguy cơ mất. Còn thiếu lớp nào?

**Đáp án:** restore drill, kiểm tra key recovery, tách failure domain theo nhu cầu, kiểm tra schema/invariant và đo RPO/RTO.

### Bài 31 — Recovery và confidentiality

Team có backup rất tốt nhưng bucket backup đang public. Backup có bảo vệ bí mật dữ liệu không?

**Đáp án:** không. Backup hỗ trợ recovery; cần IAM, private-by-default, encryption, key management, access monitoring và retention.

### Bài 32 — WAF

WAF chặn được một số mẫu SQL injection. Có được bỏ parameter binding ở application code không?

**Đáp án:** không. WAF có false negatives và không thay kiểm soát ở SQL sink. Parameter binding là biện pháp phù hợp để dữ liệu không thành SQL syntax.

### Bài 33 — CDN và cache

CDN cache một response chứa thông tin người dùng dưới khóa chỉ là URL chung. Rủi ro nào?

**Đáp án:** có thể **lộ dữ liệu giữa người dùng** nếu response private được cache/dùng lại sai. Cần cache policy và key theo identity/tenant hoặc không cache dữ liệu private ở tầng dùng chung.

### Bài 34 — File upload

File có đuôi `.jpg` và scanner không phát hiện vấn đề, nhưng decoder gặp ảnh có kích thước giải nén cực lớn. Lớp còn cần?

**Đáp án:** xác minh định dạng và kích thước giải mã, giới hạn pixel count/RAM/CPU/thời gian, worker isolation và quota storage.

### Bài 35 — Filename từ client

Server ghép filename user gửi thẳng vào đường dẫn được quyền ghi. Một lớp server-generated ID và filesystem permission có ích gì?

**Đáp án:** giảm việc user điều khiển path lưu, giúp tránh các lỗi path traversal/ghi đè theo thiết kế và giới hạn quyền nếu handler sai. Cần tiếp tục kiểm tra path, file policy và quyền storage thực tế.

### Bài 36 — Service identity

Loan service có mTLS certificate hợp lệ khi gọi Member service. Có được cho phép thao tác xóa mọi thành viên không?

**Đáp án:** không. mTLS xác thực service theo cấu hình; Member service phải kiểm tra **operation/resource authorization**.

### Bài 37 — Message broker

Consumer nhận `LoanReturned` từ broker và coi event là thật vì nó nằm trong queue. Những lớp nào còn thiếu?

**Đáp án:** producer auth/topic ACL, schema và business validation, event provenance, deduplication/ordering, quyền consumer và audit theo contract.

### Bài 38 — Idempotency

Server tạo phiếu rồi response bị mất. Client retry với cùng ý định, có thể tạo hai phiếu. Biện pháp phù hợp?

**Đáp án:** idempotency key được lưu với transaction/unique constraint, tra trạng thái và retry policy theo deadline; không chỉ tăng timeout.

### Bài 39 — Outbox

Publisher gửi event thành công nhưng crash trước khi đánh dấu đã gửi. Có thể gửi lặp không?

**Đáp án:** có. Outbox giúp lưu ý định phát sự kiện cùng transaction, nhưng publisher vẫn có thể retry; consumer cần idempotency/dedup và xử lý side effects phù hợp.

### Bài 40 — CI với untrusted code

Job chạy pull request của contributor ngoài nhưng được cấp deploy token production. Lớp nào cần sửa trước tiên?

**Đáp án:** **ranh giới giữa code chưa được tin và đặc quyền CI**: tách workflow, không cấp production secrets cho job này, dùng scoped credentials và review/admission cho phát hành.

### Bài 41 — Artifact signing

Artifact có chữ ký hợp lệ từ pipeline. Có thể suy rằng nó không chứa lỗi BOLA không?

**Đáp án:** không. Chữ ký/provenance không thay code review, tests, authz runtime và policy DB.

### Bài 42 — Dependency scanner

Scanner không báo CVE, nhưng code API có lỗi trả dữ liệu user B cho A. Có thể tuyên bố security review đạt hoàn toàn không?

**Đáp án:** không. Scanner chỉ hỗ trợ phát hiện những nhóm vấn đề mà nó biết; logic authorization cần threat modeling, code review và integration tests.

### Bài 43 — Logs không ai giám sát

Hệ thống ghi hàng triệu events nhưng không có alert, owner hoặc runbook. Có phải detective control đã đầy đủ hiệu quả không?

**Đáp án:** chưa. Cần tín hiệu có ý nghĩa, chính sách phát hiện, người nhận hành động, quyền và lưu giữ log, runbook và diễn tập.

### Bài 44 — Audit identity

Audit log lấy `user_id` trực tiếp từ request body. Một client tự gửi ID của người khác. Nhược điểm gì?

**Đáp án:** audit identity có thể **bị giả mạo**, làm sai bằng chứng. Phải dùng identity context đã được xác thực theo trust boundary và bảo vệ log.

### Bài 45 — Common-mode failure

Hai lớp xác thực cùng dùng một file cấu hình trust root bị sai. Khi cấu hình ấy sai, có thể coi chúng là hoàn toàn độc lập không?

**Đáp án:** không. Cùng dependency và lỗi cấu hình tạo **common-mode failure**. Cần đánh giá nguồn tin cậy, test configuration và controls bổ sung không phụ thuộc hoàn toàn vào cùng giả định.

### Bài 46 — Nhân xác suất

Ba lớp được quảng bá “chặn 99%”. Vì sao không thể tự kết luận xác suất vượt cả ba bằng \(0{,}01^3\)?

**Đáp án:** phép nhân chỉ hợp lý dưới mô hình xác suất và điều kiện độc lập tương ứng. Nếu các lớp cùng tin header giả hoặc cùng dùng rule sai, xác suất có điều kiện khác hẳn.

### Bài 47 — Bypass gateway

Gateway có auth tốt, nhưng backend API còn một ingress trực tiếp không bảo vệ. Thiết kế nhiều lớp cần làm gì?

**Đáp án:** chặn hoặc xác thực đường bypass, bảo vệ network/service identity và giữ authz tại backend. Một lớp chỉ có ý nghĩa nếu các đường tới tài sản đã được phủ.

### Bài 48 — Một lớp làm hệ thống ngừng hoạt động

Policy mới chặn tất cả truy vấn DB, cả hợp lệ và không hợp lệ. Có nên gọi đó là thành công bảo mật không?

**Đáp án:** không. Security design phải cân bằng confidentiality/integrity với availability và chức năng hợp lệ; cần happy-path/denied-path tests và rollback phù hợp.

### Bài 49 — Tác động khi credential lộ

Hai hệ thống cùng bị lộ credential Loan service: hệ A cấp quyền toàn bộ DB và secret store; hệ B chỉ cho đọc/ghi một số bảng theo nhu cầu. Thiết kế nào giảm blast radius tốt hơn?

**Đáp án:** hệ B theo giả định quyền được thực thi đúng. Least privilege làm giảm phạm vi tác động, dù vẫn cần sửa nguồn rò rỉ, rotation và điều tra.

### Bài 50 — Thiết kế một phòng vệ hoàn chỉnh

Ứng dụng có login, TLS và WAF nhưng vẫn để user A đọc phiếu B, backup không kiểm thử và token bị log. Hãy đề xuất ít nhất năm hành động **không trùng chức năng**.

**Hướng giải:**

1. Sửa **object/tenant authorization** ở endpoint đọc, export và cache; viết negative tests.
2. Cấu hình **query scoping/DB role tối thiểu** để giảm rủi ro ở nguồn dữ liệu.
3. Sửa **log redaction/allowlist**, giới hạn quyền xem log; rotate/revoke token lộ theo policy.
4. Kiểm thử **backup restore** cùng khóa/schema và mục tiêu RPO/RTO.
5. Định nghĩa **audit/alert có owner/runbook** cho truy cập ngoài quyền và secret exposure.
6. Review trust boundary và đường bypass gateway; xác nhận auth context đến backend đáng tin.
7. Ghi residual risk, owner và lịch đánh giá lại khi deploy thay đổi.

Các mục trên làm việc **ở nhiều chức năng và thời điểm khác nhau**, thay vì chỉ thêm một WAF thứ hai rồi coi như đã giải quyết.

## 33. Bảng kiểm phòng vệ nhiều lớp trước khi phát hành

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Tài sản nào đang được bảo vệ? | Danh sách dữ liệu, secrets, quyền điều khiển, availability và invariants. |
| Đe dọa cụ thể là gì? | Kịch bản gồm actor, quyền, điểm vào, đường tác động và hậu quả. |
| Có đánh dấu trust boundary? | DFD/kiến trúc có Browser–Gateway, Gateway–API, API–DB, CI–Prod, vendor paths. |
| Biện pháp nào là lớp chính? | Nơi **thật sự có dữ liệu/quyền** để chặn kịch bản. |
| Biện pháp nào giảm tác động nếu lớp chính hỏng? | Least privilege, segmentation, quotas, backup và các controls độc lập tương đối. |
| Biện pháp nào phát hiện và giúp ứng phó? | Audit/metrics/logs, alert, runbook và owner. |
| Những lớp có chung điểm lỗi không? | Identity provider, shared header, cấu hình IAM, shared credentials, chung failure domain. |
| Đã kiểm chứng đường bypass? | Truy cập backend trực tiếp, API không qua gateway, admin/export/caches. |
| Authentication có đúng contract? | Token/session issuer, audience, expiry, TLS identity, revoke policy. |
| MFA có được áp ở hành động yêu cầu? | Chính sách đăng nhập/nâng quyền rõ và có tests. |
| Object-level authorization có đủ? | Cross-user/tenant negative tests trên mọi đường đọc/ghi. |
| Function-level permission có đúng? | User thường không gọi chức năng admin trái quyền. |
| Identity context có nguồn đáng tin? | Backend chỉ nhận claim từ thành phần đã xác thực, không tin header tùy ý. |
| API schema được kiểm tra? | Kiểu, độ dài, range, nullability và business validation. |
| Có giới hạn công việc nặng? | Body/item/depth size, concurrency, CPU/RAM, DB budget và queue limit. |
| SQL có parameter binding? | Không ghép input vào SQL syntax; identifiers được allowlist. |
| HTML output có xử lý đúng? | Escaping/sanitization theo context và CSP phù hợp. |
| Cookie/session/CSRF đã được đánh giá? | Flags, CSRF token/Origin/SameSite theo threat model. |
| CORS có bị dùng sai như authorization không? | Server authz độc lập với browser CORS. |
| TLS có đúng ở các chặng cần bảo vệ? | Client xác minh endpoint, cert rotation và kiểm tra đường nội bộ. |
| Encryption at rest có được vận hành cùng keys? | IAM, key lifecycle, backup/restore keys và tests. |
| Bí mật có thể đi vào logs không? | Structured logging allowlist/redaction và quyền log. |
| Secret scopes có tối thiểu? | Service-specific identities, rotate/revoke, audit. |
| Quyền process/container có đúng mức? | Non-root khi hợp lý, minimal caps/mounts, resource limits. |
| Network ingress chỉ mở đường cần thiết? | Gateway/DB/metrics/debug endpoints đúng access policy. |
| Egress có được kiểm soát? | URL fetch/SSRF policy, redirects, DNS/connect và network deny rules. |
| Service-to-service có identity và authz? | mTLS/token theo mô hình cùng method/resource permission. |
| Broker có producer/consumer ACL? | Event provenance, schema, dedup/retry và retention. |
| Transaction bảo vệ business invariants? | Conditional updates, DB constraints, concurrency tests. |
| Event sau commit có được quản lý? | Outbox hoặc workflow phù hợp, không giả định exactly-once delivery. |
| WAF/CDN có policy và giới hạn rõ? | Rule tests, false-positive review và private cache restrictions. |
| Upload có parser/resource isolation? | Type/size/pixel limits, sandbox, object ACL và cleanup. |
| Database roles có giới hạn? | App/migration/backup/admin identities tách theo nhu cầu. |
| Backup có thực sự khôi phục được? | Restore drill, schema/keys, RPO/RTO và failure domains. |
| Data copies có chính sách? | DB, replica, cache, export, logs, object storage và backup. |
| CI/CD có ranh giới secrets? | Untrusted code không dùng production credential, artifact provenance. |
| Dependency risk được quản lý? | Inventory, version controls, scanning, review, upgrade policy. |
| Monitoring có người phản ứng? | Alerts có owner, mức ưu tiên và runbook kiểm tra. |
| Logs/audit có identity đáng tin? | Không nhận user identity trực tiếp từ input chưa xác thực. |
| Incident plan đã được diễn tập? | Quy trình contain/rotate/recover/verify và kết quả thử. |
| Có kiểm tra lớp chính thất bại? | Lab fault injection và kiểm chứng lớp bổ sung có tác dụng. |
| Có test người dùng hợp lệ? | Happy path vẫn chạy, không chỉ tất cả negative tests bị chặn. |
| Có đánh giá chi phí/phụ thuộc mới? | Latency, complexity, common-mode failure, operations cost. |
| Có ghi residual risk? | Kịch bản còn lại, độ tin cậy, owner, quyết định và hạn xem lại. |
| Mô hình có được cập nhật khi thay đổi? | Review sau thêm endpoint, dữ liệu, quyền, vendor, service và deploy. |

### 33.1. Bộ câu hỏi nhanh cho một pull request

Khi một thay đổi thêm API hoặc thay quyền lưu trữ, reviewer có thể hỏi:

1. **Quyền mới nào xuất hiện?** Input/identity nào từ bên ngoài đi vào?
2. **Tài sản mới nào có thể bị lộ hoặc sửa?** Có bản sao qua log/cache/event không?
3. **Kiểm tra ở lớp chính nằm tại đâu?** Có đủ business context không?
4. **Lớp nào giảm hậu quả nếu kiểm tra chính thất bại?** Có độc lập tương đối không?
5. **Test nào chứng minh điều đó?** Có kiểm tra người hợp lệ và người ngoài quyền không?
6. **Cảnh báo, rollback và recovery như thế nào?** Khi vận hành không như dự kiến thì ai xử lý?

### 33.2. Bản mô tả một kiểm soát tốt

```text
Control ID: AUTHZ-LOAN-01
Security invariant: User A không đọc loan của B ngoài policy
Primary enforcement: Loan API / DB query theo owner + tenant
Supporting controls: gateway auth, scoped DB role, cache policy
Assumptions: identity context được xác thực; backend không có bypass
Verification: test A->loan_A success, A->loan_B deny;
  test export, cache, admin và tenant boundaries
Detection: audit denied access với identity đáng tin
Failure response: giữ bí mật, trả lỗi không lộ record
Owner: Loan API team
Residual risk: quyền staff và những đường xuất dữ liệu khác cần review
```

Đây là **mẫu để triển khai**, không phải chứng nhận control đã tồn tại ở hệ thống cụ thể.

### 33.3. Nguyên tắc đánh giá thực tế

Một hệ thống có nhiều badges, products và chính sách nhưng không thể trả lời “nếu Auth gateway bị bypass thì backend làm gì?” vẫn thiếu bằng chứng về defense in depth.

Ngược lại, một hệ thống nhỏ với ranh giới rõ, object authorization đúng, DB roles tối thiểu, backup đã thử restore và logs có người phụ trách có thể bảo vệ dữ liệu tốt hơn một sơ đồ nhiều thiết bị nhưng không ai hiểu cấu hình.

## 34. Tổng kết

**Phòng vệ nhiều lớp không phải cộng các nhãn “bảo mật”.** Nó là thiết kế có chủ đích những kiểm soát phối hợp để giảm rủi ro khi một giả định, biện pháp hoặc thành phần thất bại.

Các kết luận quan trọng:

1. **Bắt đầu từ tài sản và kịch bản.** Không chọn công cụ chỉ vì nó có tên là bảo mật; phải biết đang bảo vệ điều gì, khỏi đường tác động nào và với giả định nào.
2. **Lớp bảo vệ phải đúng trách nhiệm.** TLS bảo vệ kênh, authentication xác minh danh tính, authorization kiểm tra quyền, DB transaction giữ invariant, audit hỗ trợ phát hiện, backup hỗ trợ recovery.
3. **Nhiều lớp có ích khi bổ sung nhau.** Ba lớp cùng tin một header giả hay cùng chia sẻ cấu hình sai không tạo an toàn độc lập.
4. **Least privilege giảm blast radius.** Khi một process/service bị lỗi hoặc credential lộ, quyền OS, network, DB, secrets và deployment đã giới hạn có thể giảm mức hậu quả.
5. **Kiểm tra ở server/nguồn có thẩm quyền là bắt buộc cho quyền và tính đúng.** UI, cache, WAF và client-side validation không thay object authorization hay conditional DB update.
6. **Defense in depth có cả trước và sau sự cố.** Ngăn ngừa, hạn chế, phát hiện, ứng phó và khôi phục cần phối hợp. Có alert không thay chặn truy cập; có backup không thay quyền.
7. **Availability cần kiểm soát nguồn lực.** Rate limiting không đủ nếu một request có thể làm cạn RAM/CPU/DB; cần quota, bounded queue, deadline và load shedding phù hợp.
8. **Dữ liệu có nhiều bản sao.** Logs, caches, replicas, exports, backups và bên thứ ba đều là nơi cần policy, secret protection, retention và access control.
9. **CI/CD và vận hành thuộc phạm vi bảo mật.** Quyền deploy, untrusted code, dependencies, artifact provenance và cấu hình hạ tầng có thể là đường tấn công dù API runtime được bảo vệ kỹ.
10. **Mỗi lớp cần evidence.** Code/config review, negative tests, concurrency/fault tests, metrics, restore drill và incident runbook giúp xác định kiểm soát có thật sự hoạt động.
11. **Không có phép nhân xác suất mặc định.** Các lớp có thể cùng phụ thuộc một nguồn; muốn đánh giá lợi ích phải xem conditional failures và kết quả kiểm chứng.
12. **Giá trị ròng mới là mục tiêu.** Một lớp mới cần giảm rủi ro đáng kể hơn các chi phí về latency, complexity, false positives, availability và vận hành.

Một trình tự ra quyết định:

```text
Tài sản + business invariant
          |
          v
Threat scenario + attack path
          |
          v
Primary preventive control ở đúng ranh giới
          |
          v
Independent / complementary containment controls
          |
          v
Detection + response + recovery
          |
          v
Happy-path & negative-path tests
          |
          v
Common-mode failure review + residual risk
          |
          v
Vận hành, quan sát và cập nhật sau thay đổi
```

Khi xem một kiến trúc, hãy hỏi **năm câu**: **“Một tác nhân có thể đi theo đường nào để tác động lên tài sản? Lớp nào thực sự chặn đường ấy? Nếu nó sai hoặc bị bypass, còn kiểm soát nào *khác chức năng hoặc khác phụ thuộc* giúp giảm hậu quả? Sự cố sẽ được phát hiện/khôi phục ra sao? Những điều đó đã được kiểm chứng với người dùng hợp lệ và kịch bản lỗi chưa?”**

Trả lời được những câu hỏi đó giúp bạn vượt qua tư duy “chỉ cần bật một công cụ” và xây hệ thống an toàn dựa trên **ranh giới trách nhiệm, quyền tối thiểu, tính đúng của dữ liệu, khả năng phục hồi và bằng chứng kỹ thuật** — nền tảng cần thiết khi lập trình ứng dụng chạy trên hệ điều hành, mạng, cơ sở dữ liệu và các dịch vụ phân tán.
