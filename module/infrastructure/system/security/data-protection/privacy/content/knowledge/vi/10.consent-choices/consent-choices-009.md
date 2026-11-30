# Kiểm tra đồng ý trước khi xử lý

> **Chương:** Đồng ý và lựa chọn  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, tối thiểu hóa thu thập, thông báo minh bạch, thực thi quyền của chủ thể, Privacy by Design, kiểm soát chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Product, UX, Backend/Frontend, Data/Analytics, Security, Legal/Privacy, QA và Operations.  
> **Đầu ra thực hành:** Một cơ chế kiểm tra quyền xử lý theo mục đích trước mỗi hoạt động cần sự đồng ý, có bằng chứng, chặn xử lý không hợp lệ, hỗ trợ thay đổi lựa chọn và kiểm thử được.

## 1. Vấn đề: có ô đồng ý chưa có nghĩa dữ liệu được phép xử lý

Một ứng dụng học trực tuyến hỏi học viên: “Bạn có muốn nhận gợi ý khóa học theo hành vi sử dụng không?”. Người dùng chọn **Không**. Giao diện ghi nhận lựa chọn này, nhưng SDK phân tích đã gửi mã thiết bị và sự kiện xem khóa học trước khi câu hỏi xuất hiện; một job ban đêm vẫn tạo hồ sơ cá nhân hóa cho tất cả tài khoản.

Lỗi cốt lõi không nằm ở câu chữ của hộp thoại: **quyết định cho phép hoặc không cho phép chưa được thực thi tại nơi dữ liệu thực sự được xử lý**. Một checkbox không thể thay thế điều kiện kiểm tra ở máy chủ, pipeline, SDK, hàng đợi và bên thứ ba.

**Kiểm tra đồng ý trước khi xử lý** là hoạt động xác định rằng một hoạt động xử lý dự kiến **có cần dựa trên sự đồng ý hay không**, và nếu có, tại thời điểm chuẩn bị xử lý đã tồn tại **sự đồng ý hợp lệ, đủ phạm vi, còn hiệu lực và có bằng chứng phù hợp** hay chưa. Nếu chưa đủ điều kiện, hệ thống phải không thực hiện hoạt động đó; trường hợp xử lý dựa trên một căn cứ hoặc ngoại lệ khác phải được đánh giá riêng, không tự động suy đoán.

Nguyên tắc thực hành:

**Xác định căn cứ và mục đích → xác minh đồng ý phù hợp → quyết định trước hành động → chỉ xử lý trong phạm vi được phép → theo dõi thay đổi/thu hồi.**

### Kết quả học tập

Sau bài này, bạn có thể:

1. Xác định khi nào cần kiểm tra sự đồng ý và khi nào phải dùng cơ chế đánh giá khác.
2. Phân biệt **đã hiển thị thông báo**, **đã hỏi**, **đã chọn**, **đã lưu bằng chứng** và **được phép xử lý**.
3. Thiết kế bản ghi đồng ý theo cá nhân, mục đích, phạm vi dữ liệu, bên xử lý, phiên bản thông tin và thời điểm.
4. Triển khai kiểm tra ở frontend, API, SDK, message queue, batch job và tích hợp đối tác.
5. Xử lý trạng thái chưa có lựa chọn, từ chối, đồng ý, rút lại, hết hiệu lực và thay đổi mục đích.
6. Viết test case ngăn xử lý trước đồng ý, ngăn xử lý sau rút lại và phát hiện lỗi đồng bộ giữa các hệ thống.

## 2. Điều kiện tiên quyết: không phải mọi xử lý đều dựa trên đồng ý

**Sự đồng ý (consent)** là một cơ chế cho phép xử lý dữ liệu trong những hoàn cảnh nhất định, không phải câu trả lời mặc định cho mọi hoạt động. Trước khi viết hàm kiểm tra, Legal/Privacy phải xác định mục đích và căn cứ/điều kiện xử lý theo luật áp dụng.

| Hoạt động minh họa | Câu hỏi cần xác minh | Cách thiết kế |
| --- | --- | --- |
| Gửi vé hoặc thông tin nghiệp vụ cho người đăng ký | Điều kiện xử lý để cung cấp chức năng theo khung pháp lý nào? | Thiết kế theo kết luận cụ thể; không tự gọi mọi hoạt động là consent-based. |
| Theo dõi hành vi để tạo hồ sơ quảng cáo | Mục đích và điều kiện xử lý tương ứng là gì? Có cần sự đồng ý hợp lệ không? | Nếu dựa trên đồng ý, chặn SDK/job trước khi có quyền cho đúng mục đích. |
| Lưu chứng từ thuộc nghĩa vụ bắt buộc | Nghĩa vụ nào, trường nào, thời hạn nào, thuộc trường hợp nào? | Áp dụng quy trình riêng cho nghĩa vụ hợp lệ; không dùng consent giả làm căn cứ. |
| Xử lý trong tình huống cấp bách | Có thực sự thuộc ngoại lệ/trường hợp được luật quy định không? | Xác minh sự kiện, thẩm quyền, phạm vi và bằng chứng; không bỏ qua các kiểm soát còn lại. |
| Dùng dữ liệu khóa học để huấn luyện mô hình mới | Đây có phải mục đích mới, loại dữ liệu nào và căn cứ nào được phép? | Review trước khi sao chép dữ liệu; không suy ra đồng ý cũ bao trùm mọi mục đích. |

**Tránh hai cực đoan:** (1) buộc mọi quy trình phải có checkbox dù điều kiện pháp lý không dựa trên đồng ý; (2) cho rằng chỉ cần gọi một hoạt động là “cần cho dịch vụ” hay “lợi ích hợp pháp” thì có thể bỏ qua kiểm tra luật áp dụng.

### Lưu ý khi áp dụng tại EU và Việt Nam

- **EU GDPR:** Sự đồng ý là một căn cứ theo Điều 6(1)(a); Điều 4(11) và Điều 7 yêu cầu sự đồng ý tự nguyện, cụ thể, được cung cấp thông tin và thể hiện rõ ràng. Người kiểm soát phải có khả năng chứng minh sự đồng ý; việc rút lại phải dễ như việc đưa ra đồng ý. Dữ liệu thuộc nhóm đặc biệt có thể cần điều kiện riêng theo Điều 9; không mặc định một lần nhấp đủ cho mọi tình huống.
- **Việt Nam:** Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 có hiệu lực ngày 01/01/2026. Điều 9 quy định sự đồng ý tự nguyện, biết rõ loại dữ liệu/mục đích, bên kiểm soát và quyền, nghĩa vụ; yêu cầu thể hiện rõ ràng, cụ thể, có thể in/sao chép, kể cả dạng điện tử hoặc định dạng kiểm chứng được; đồng ý theo từng mục đích; không ép đồng ý mục đích khác; im lặng không được coi là đồng ý. Điều 10 điều chỉnh yêu cầu rút lại/hạn chế; Điều 11 về thu thập có đồng ý trước trừ trường hợp pháp luật quy định khác; Điều 19 xác định các trường hợp xử lý không cần sự đồng ý.
- **Không ánh xạ một-một:** Hệ thống căn cứ GDPR và cơ chế đồng ý/ngoại lệ trong luật Việt Nam không đồng nhất. Nghị định số 356/2025/NĐ-CP có hiệu lực từ 01/01/2026 quy định chi tiết việc thi hành luật Việt Nam. Cần kiểm tra văn bản hiện hành, lĩnh vực, vai trò của các bên và quy định chuyên ngành.

**Nguồn tham khảo để tra cứu bản gốc:** [GDPR trên EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/); [EDPB — Process personal data lawfully](https://www.edpb.europa.eu/sme/be-compliant/process-personal-data-lawfully_en); [Luật 91/2025/QH15 tại Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm); [Nghị định 356/2025/NĐ-CP tại Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=216387&pageid=27160).

Đây là tài liệu đào tạo, không phải kết luận pháp lý cho mọi sản phẩm. Những ngoại lệ và thời hạn xử lý yêu cầu cần được Legal/Privacy xác minh theo trường hợp cụ thể.

## 3. Thế nào là đồng ý hợp lệ để dùng làm căn cứ xử lý?

Kiểm tra kỹ thuật về trạng thái **GRANTED** chỉ có ý nghĩa khi quy trình xin đồng ý ban đầu có thể tạo ra sự đồng ý hợp lệ theo luật áp dụng. Nếu giao diện gây hiểu nhầm, ép buộc hoặc mô tả mơ hồ, ghi nhận một lần nhấp cũng không tự làm hoạt động trở thành hợp lệ.

### 3.1. Tự nguyện và có lựa chọn thực tế

Người dùng phải có khả năng chọn hoặc từ chối trong phạm vi pháp luật yêu cầu. Tránh gộp sự đồng ý cho tiếp thị với điều kiện bắt buộc để dùng chức năng không liên quan. Quan hệ bất cân xứng như giữa người sử dụng lao động và người lao động cần đánh giá đặc biệt về tính tự nguyện.

### 3.2. Cụ thể theo mục đích

“Đồng ý cho chúng tôi xử lý dữ liệu nhằm cải thiện dịch vụ và vì các mục đích khác” không cung cấp ranh giới kỹ thuật hữu ích. Một sản phẩm có thể cần lựa chọn riêng cho: đo lường hành vi, cá nhân hóa gợi ý, nhận thông tin tiếp thị, chia sẻ với đối tác. Số lượng lựa chọn và cách thể hiện phải dựa trên mục đích thực và điều kiện áp dụng, không tách vô nghĩa chỉ để tăng số ô.

### 3.3. Được thông tin rõ ràng

Cá nhân cần hiểu họ đang đồng ý cho ai, xử lý loại dữ liệu nào, để làm gì và những thông tin bắt buộc khác theo luật. Tài liệu phải khớp với hoạt động thực tế: không được nói chỉ thu số lượt xem nếu SDK còn gửi định danh ổn định và nội dung lịch sử truy cập.

### 3.4. Hành động thể hiện rõ ý chí

Đối với những chế độ như GDPR và Luật 91/2025/QH15, im lặng hoặc không phản hồi không thể được coi là sự đồng ý hợp lệ. Không coi việc tiếp tục cuộn trang, đóng banner hoặc checkbox được chọn sẵn là bằng chứng đủ trong trường hợp đòi một hành động đồng ý rõ ràng. Yêu cầu đối với đồng ý tường minh/đặc biệt phải được đánh giá riêng khi áp dụng.

### 3.5. Có bằng chứng và rút lại được

Không chỉ lưu Boolean. Cần bằng chứng về **cá nhân hoặc tư cách đại diện**, mục đích, phiên bản thông tin được trình bày, phương thức thể hiện ý chí, thời điểm và trạng thái hiệu lực. Phải thiết kế đường rút lại và thực thi thay đổi đối với các hệ thống liên quan.

| Đặc tính | Câu hỏi rà soát | Dấu hiệu thiết kế kém |
| --- | --- | --- |
| Tự nguyện | Có thể từ chối mà không mất một chức năng không phụ thuộc vào mục đích này? | Muốn mở tài khoản phải nhận quảng cáo. |
| Cụ thể | Từng mục đích có mô tả và phạm vi rõ? | “Chấp nhận mọi xử lý hiện tại và tương lai”. |
| Biết rõ thông tin | Thông báo phản ánh dữ liệu, bên xử lý và hệ quả? | Ghi “thống kê ẩn danh” nhưng thực tế gắn user ID. |
| Rõ ràng | Có một hành động thể hiện lựa chọn phù hợp? | Mặc định bật khi chưa tương tác. |
| Kiểm chứng được | Tổ chức chứng minh được ai đồng ý, cho mục đích nào, theo thông tin nào? | Chỉ lưu giá trị true trong localStorage. |
| Có thể thay đổi | Quy trình rút lại dễ thực hiện và được áp dụng? | Nút tắt chỉ đổi màu, SDK vẫn hoạt động. |

## 4. Quy tắc cốt lõi của bộ kiểm tra trước xử lý

Một **consent gate** là điểm ra quyết định bắt buộc trước một hoạt động được xác định là cần sự đồng ý. Đây không chỉ là câu lệnh kiểm tra đã nhấn checkbox hay chưa. Quyết định phải dựa trên tổ hợp **chủ thể, mục đích, hoạt động, loại dữ liệu, phiên bản phạm vi, thời điểm, điều kiện đặc biệt và trạng thái cập nhật**.

~~~mermaid
flowchart TD
    A["Một tác vụ muốn xử lý dữ liệu"] --> B["Xác định mục đích và<br/>chính sách pháp lý đã duyệt"]
    B --> C{"Hoạt động này<br/>dựa trên đồng ý?"}
    C -->|"Không"| D["Đánh giá cơ sở/ngoại lệ khác<br/>bằng chính sách riêng"]
    C -->|"Có"| E["Tra consent theo đúng<br/>chủ thể + mục đích + phạm vi"]
    E --> F{"Bằng chứng hợp lệ,<br/>còn hiệu lực, chưa rút?"}
    F -->|"Không / không chắc"| G["Không thực hiện hoạt động;<br/>ghi trạng thái tối thiểu"]
    F -->|"Có"| H["Cho phép hoạt động trong<br/>phạm vi cụ thể đã duyệt"]
    H --> I["Theo dõi thay đổi/thu hồi<br/>ở job và bên nhận"]
    D --> J{"Có điều kiện hợp lệ<br/>cho cơ sở khác?"}
    J -->|"Có"| H
    J -->|"Không"| G
~~~

### Năm quy tắc vận hành

1. **Default deny cho hoạt động cần đồng ý:** Không biết trạng thái, không có bằng chứng hoặc lỗi dịch vụ kiểm tra thì không chạy mục đích đó. Đây là **fail closed** đối với hoạt động này, không phải dừng vô điều kiện mọi xử lý khác có cơ sở hợp lệ.
2. **Đúng mục đích và phạm vi:** Đồng ý nhận bản tin không cấp quyền lập hồ sơ quảng cáo; đồng ý cho một phiên bản thông tin không tự bao trùm mục đích mới.
3. **Kiểm tra sát thời điểm xử lý:** Một quyết định lúc đăng ký không tự đủ cho job chạy nhiều ngày sau; phải tính đến thay đổi trạng thái trước khi tác vụ thực hiện.
4. **Dùng bằng chứng từ nguồn tin cậy:** Client có thể gửi lựa chọn nhưng server phải xác thực chủ thể, tính toàn vẹn và phiên bản; không tin trường consent=true tự khai báo trong API.
5. **Có quy trình cho ngoại lệ thật:** Nếu hoạt động không dựa trên đồng ý, phải có căn cứ và chính sách đã được đánh giá; không cho chương trình tự đổi “CONSENT_DENIED” sang “LEGITIMATE_INTEREST” để tiếp tục hoạt động.

## 5. Xác định chính xác “đồng ý cho cái gì”

Một mục trong hệ thống consent cần gắn với **purpose ID ổn định**. Nội dung mô tả hiển thị có thể đổi câu chữ, nhưng thay đổi dữ liệu, mục đích, bên nhận hoặc hệ quả có thể làm thay đổi **phạm vi đã được đồng ý**, cần đánh giá liệu phải xin lựa chọn mới hay không.

| Thành phần phạm vi | Ví dụ | Lỗi nếu bỏ qua |
| --- | --- | --- |
| Chủ thể dữ liệu | Học viên A, người truy cập chưa có tài khoản, người được đại diện | Một lựa chọn của chủ tài khoản bị áp vào người khác. |
| Tổ chức/bên kiểm soát | Nền tảng học tập X | Đồng ý cho X bị hiểu là đồng ý cho nhà cung cấp Y dùng độc lập. |
| Mục đích | P-RECOMMEND: gợi ý nội dung học theo tiến độ | Dùng đồng ý gợi ý để gửi tiếp thị không liên quan. |
| Hoạt động xử lý | Thu sự kiện học, suy luận chủ đề, gửi gợi ý | Đồng ý hiển thị gợi ý không đủ mô tả thu toàn bộ vị trí. |
| Nhóm dữ liệu | Bài học đã hoàn tất, chủ đề quan tâm | Dùng thêm hồ sơ sức khỏe hoặc dữ liệu ngoài phạm vi. |
| Bên nhận | Bộ máy đề xuất nội bộ, nhà cung cấp được nêu khi cần | Chuyển dữ liệu cho đối tác mới không được đánh giá. |
| Phiên bản thông báo | NOTICE-REC-v3 / policy scope 2 | Không thể chứng minh người dùng đã thấy nội dung gì. |
| Thời điểm và tình trạng | Cấp ngày T, chưa rút, còn hiệu lực | Job dựa trên bản sao trạng thái cũ. |
| Điều kiện đặc thù | Thẩm quyền đại diện, loại dữ liệu, khu vực | Không đủ điều kiện với trẻ em hoặc dữ liệu đặc biệt. |

**Không nên tạo một cờ toàn cục “consent_all=true”.** Cùng một người có thể đồng ý nhận thông tin khóa học nhưng từ chối cá nhân hóa quảng cáo; một hoạt động khác như bảo vệ tài khoản có thể được xử lý trên cơ sở khác đã được xác minh.

## 6. Trạng thái đồng ý: mô hình rõ ràng hơn Boolean

### 6.1. Trạng thái nghiệp vụ

| Trạng thái | Ý nghĩa | Hành vi đối với hoạt động cần đồng ý |
| --- | --- | --- |
| **UNKNOWN / NOT_REQUESTED** | Chưa có bằng chứng yêu cầu hoặc lựa chọn | Không chạy; khi phù hợp mới trình bày lựa chọn. |
| **PENDING** | Đã hiển thị/đang chờ, chưa có hành động hợp lệ | Không chạy. |
| **GRANTED** | Có lựa chọn chấp thuận đã xác minh cho đúng phạm vi | Có thể chạy **nếu** mọi điều kiện khác cũng đáp ứng. |
| **DENIED** | Chủ thể đã từ chối | Không chạy; không nhắc ép buộc hay cố tình vượt lựa chọn. |
| **WITHDRAWN** | Sự đồng ý đã được rút lại | Không thực hiện xử lý mới dựa trên đồng ý đó. |
| **INVALID / OUT_OF_SCOPE** | Bằng chứng thiếu, không hợp lệ hoặc không bao trùm mục đích hiện tại | Không chạy; chuyển rà soát hoặc yêu cầu lựa chọn mới khi phù hợp. |
| **EXPIRED / NEEDS_REVIEW** | Không còn thỏa điều kiện thời hạn/phạm vi đã được xác định | Không chạy cho đến khi được xác minh hợp lệ. |

**Đặc biệt:** Một số quy định, như Điều 9 Luật 91/2025/QH15, xác định hiệu lực đồng ý gắn với việc chủ thể thay đổi hoặc quy định pháp luật, không mặc nhiên “đồng ý hết hạn sau 30 ngày”. Trạng thái EXPIRED ở đây là **trạng thái kỹ thuật có điều kiện** khi phạm vi, quy định hoặc quyết định hợp lệ của tổ chức đòi hỏi; không tự đặt thời hạn pháp lý cho tất cả.

### 6.2. Vòng đời

~~~mermaid
stateDiagram-v2
    [*] --> UNKNOWN
    UNKNOWN --> PENDING: presentNotice
    PENDING --> GRANTED: explicitValidGrant
    PENDING --> DENIED: explicitRefusal
    GRANTED --> WITHDRAWN: validWithdrawal
    GRANTED --> NEEDS_REVIEW: materialScopeChange
    DENIED --> GRANTED: laterValidGrant
    WITHDRAWN --> GRANTED: newValidGrant
    NEEDS_REVIEW --> GRANTED: validNewGrant
    NEEDS_REVIEW --> DENIED: refusal
~~~

Không thay đổi trạng thái **WITHDRAWN → GRANTED** chỉ vì người dùng đăng nhập lại, tải lại trang hoặc job đồng bộ có bản ghi cũ. Một lần cấp lại hợp lệ phải là một sự kiện mới có bằng chứng, không phải dữ liệu cũ được ghi đè.

### 6.3. Lưu sự kiện thay vì chỉ ghi giá trị cuối

Một bảng trạng thái hiện tại giúp truy vấn nhanh; lịch sử sự kiện giúp giải thích tại sao trạng thái đó xuất hiện. Có thể dùng **append-only consent events** với kiểm soát truy cập, tính toàn vẹn và thời hạn phù hợp, đồng thời cung cấp một **current snapshot** có phiên bản tăng dần.

Lịch sử sự kiện không nên là kho dữ liệu cá nhân vô hạn. Chỉ giữ bằng chứng cần thiết để chứng minh và vận hành; xác định quyền, retention và cách xử lý khi có yêu cầu của cá nhân theo khung áp dụng.

## 7. Mô hình dữ liệu cho consent record

Tùy hệ thống, consent có thể gắn với một người dùng đã đăng nhập, một mã thiết bị/phiên chưa đăng nhập hoặc một quan hệ đại diện đã xác minh. Không tự hợp nhất các danh tính khi thiếu bằng chứng: đồng ý của thiết bị dùng chung **không mặc nhiên** đại diện cho tất cả người sử dụng.

~~~yaml
consent_event_id: "evt-7e2f"
subject_ref: "subject-example-01"
controller_ref: "learning-platform-x"
purpose_id: "P-RECOMMEND"
scope_version: "scope-3"
notice_version: "notice-rec-v3"
data_categories:
  - "course_progress"
  - "selected_interests"
recipients:
  - "approved_recommendation_service"
decision: "GRANTED"
decision_method: "explicit_user_action"
captured_at: "2026-11-30T08:00:00+07:00"
effective_from: "2026-11-30T08:00:00+07:00"
subject_verification: "authenticated_session"
proof_ref: "restricted-audit-evidence-12"
actor_role: "data_subject"
policy_review_status: "approved_for_example"
record_version: 15
~~~

**Dữ liệu trong YAML là giả lập.** Đây là mẫu logic, không phải yêu cầu bắt buộc của GDPR hoặc pháp luật Việt Nam. Không đưa thông tin đăng nhập, cookie, token hoặc nội dung nhạy cảm chưa cần thiết vào kho audit.

### Vì sao các trường quan trọng?

| Nhóm trường | Mục đích |
| --- | --- |
| subject_ref / actor_role | Biết lựa chọn thuộc về ai và do cá nhân hay người có thẩm quyền đại diện thực hiện. |
| purpose_id / scope_version | Đối chiếu chính xác công việc định chạy với phạm vi đã xin. |
| notice_version | Có thể truy lại nội dung người dùng đã được thông tin. |
| decision / decision_method | Phân biệt grant, deny, withdraw và cách thể hiện ý chí. |
| captured_at / effective_from | Đối chiếu thứ tự các sự kiện và thời điểm xử lý. |
| proof_ref | Liên kết đến bằng chứng được bảo vệ, không chép dữ liệu cá nhân vào mọi log. |
| record_version | Phát hiện cập nhật muộn và tránh bản ghi cũ ghi đè lựa chọn mới. |
| data_categories / recipients | Kiểm tra có bổ sung dữ liệu hoặc bên nhận ngoài phạm vi không. |

### Những trường thường không nên lưu vào bằng chứng

Không mặc định cần địa chỉ IP đầy đủ, vị trí GPS, thiết bị chi tiết, ảnh giấy tờ hoặc toàn bộ HTML của trang trong từng event. Nếu việc chứng minh hiệu lực lựa chọn đòi một loại bằng chứng cụ thể, Legal/Privacy và Security cần đánh giá loại dữ liệu tối thiểu, cách lưu và hạn chế truy cập. Có thể dùng bản mẫu nội dung đã version, mã tham chiếu và thời điểm thay vì sao chép một hồ sơ định danh mới.

## 8. Hàm quyết định trước mỗi hoạt động xử lý

### 8.1. Kết luận phải có nhiều trạng thái, không chỉ true/false

Một API quyết định có thể trả:

- **ALLOW:** Hoạt động được cho phép trong phạm vi cụ thể sau khi mọi điều kiện đã kiểm tra.
- **DENY:** Hoạt động không được phép; ví dụ chưa có consent hợp lệ.
- **REVIEW:** Không xác định được chính sách, danh tính, luật áp dụng hoặc phạm vi; dừng hoạt động phụ và chuyển kiểm tra.

Không để REVIEW mặc nhiên thành ALLOW sau khi timeout. Nếu là hoạt động quan trọng dựa trên cơ sở khác, thiết kế đường xử lý riêng đã được Legal/Privacy và Security xác minh.

### 8.2. Giả mã kỹ thuật

~~~typescript
type Decision = "ALLOW" | "DENY" | "REVIEW";

type ProcessingRequest = {
  subjectRef: string;
  purposeId: string;
  operationId: string;
  dataCategories: string[];
  recipientId: string;
};

async function evaluateProcessing(
  request: ProcessingRequest
): Promise<Decision> {
  const policy = await getApprovedPurposePolicy(request.purposeId);
  if (!policy) return "REVIEW";

  if (!policy.permitsOperation(request)) return "DENY";

  if (policy.basis !== "CONSENT") {
    // Không tự cho phép: chuyển sang chính sách riêng
    // đánh giá căn cứ/ngoại lệ đã được phê duyệt.
    return evaluateOtherApprovedBasis(policy, request);
  }

  const record = await getAuthoritativeConsent(
    request.subjectRef,
    request.purposeId
  );

  if (!record || record.status !== "GRANTED") return "DENY";
  if (!record.hasVerifiableEvidence) return "DENY";
  if (!record.matchesScope(policy, request)) return "DENY";
  if (record.withdrawnOrSuperseded) return "DENY";
  if (!policy.specialConditionsSatisfied(request)) return "REVIEW";

  return "ALLOW";
}
~~~

**Đây là giả mã kiến trúc, không phải thư viện đủ dùng trong production.** Hàm thực tế cần bảo vệ chống cập nhật đồng thời, đọc bản ghi đúng phiên bản, xác thực, phân quyền, chống giả mạo, kiểm soát lỗi hệ thống, ràng buộc bằng chứng và kiểm tra điều kiện pháp lý riêng. Biểu thức matchesScope cần dựa vào chính sách có phiên bản, không so khớp chuỗi tùy ý do client gửi.

### 8.3. Điểm thực thi cần gắn vào đường dữ liệu

| Điểm xử lý | Trước hành động phải kiểm tra gì? | Nếu không được phép |
| --- | --- | --- |
| Frontend bật SDK | Mục đích có dựa consent; trạng thái hiện tại và chính sách thích hợp | Không tải/chạy SDK hoặc các hoạt động theo dõi thuộc mục đích cần consent. |
| Backend API | Danh tính, mục đích, trường, bên nhận, trạng thái authoritative | Không ghi/gửi dữ liệu cho hoạt động đó. |
| Event producer | Consent phù hợp trước lúc tạo sự kiện có thông tin cá nhân cho mục đích | Không phát sự kiện trái phạm vi. |
| Message consumer | Kiểm tra lại trước khi thực hiện tác vụ nếu trạng thái có thể thay đổi | Bỏ qua/hủy tác vụ hoặc chuyển xử lý theo chính sách. |
| Batch/ETL job | Quyền xử lý từng chủ thể hoặc tập dữ liệu theo phạm vi liên quan | Lọc/không xử lý các bản ghi không đủ điều kiện. |
| Personalization/ML pipeline | Consent có bao trùm mục đích, dữ liệu đầu vào, suy luận và bên nhận không? | Không dùng dữ liệu cho mục đích đó; kiểm tra dữ liệu dẫn xuất. |
| Third-party export | Trường, mục đích, bên nhận, trạng thái, phương thức đồng bộ | Không chuyển dữ liệu; xử lý yêu cầu cập nhật/rút lại đối với bản sao đã gửi. |

**Mẹo thiết kế:** Chặn tại **server hoặc điểm thực thi có quyền tin cậy** là bắt buộc cho API/job do server điều khiển. Frontend gating cải thiện trải nghiệm và có thể cần để ngăn SDK tải trước, nhưng không được coi là nguồn quyết định cuối cùng cho các hoạt động xử lý phía server.

## 9. Thời điểm kiểm tra: trước khi thu, trước khi gửi, trước khi dùng

Một hoạt động xử lý bao gồm nhiều thao tác: thu thập, ghi, truy cập, phân tích, kết hợp, lưu trữ, chia sẻ hoặc xóa. **Lưu ý rằng một thao tác bảo vệ quyền riêng tư, như xử lý yêu cầu rút lại hoặc xóa, không thể bị chặn máy móc chỉ vì không có consent cho mục đích phụ.** Cần thiết kế phân loại hoạt động để tránh nhầm.

### Tình huống 1 — SDK tải trước banner lựa chọn

Nếu app tải thư viện quảng cáo và phát sự kiện chứa ID thiết bị ngay khi mở trang, việc hỏi đồng ý vài giây sau **không sửa được hoạt động trước đó**. Kiểm tra cần xảy ra trước khi chạy phần thu thập phụ; cấu hình SDK, script tag và network request phải được kiểm tra.

### Tình huống 2 — Đồng ý tại thời điểm đăng ký nhưng job chạy ban đêm

Người dùng đồng ý lúc 10 giờ, rút lại lúc 14 giờ, job cá nhân hóa bắt đầu lúc 23 giờ. Job **không được** chỉ xem cờ đã đóng gói ở sự kiện 10 giờ. Phải có cơ chế đánh giá lại trạng thái có thẩm quyền sát thời điểm xử lý và xử lý sự kiện rút lại đã ghi nhận.

### Tình huống 3 — Thay đổi mục đích sau khi thu

Học viên đồng ý dùng tiến độ học để gợi ý nội dung. Sau này tổ chức muốn dùng tiến độ đó để nhắm quảng cáo từ đối tác. Mục đích mới phải được đánh giá và có lựa chọn/điều kiện tương ứng; không suy ra scope_version cũ hợp lệ cho nhà quảng cáo.

### Tình huống 4 — Từ chối consent không đồng nghĩa xóa toàn bộ dữ liệu

Nếu một phần dữ liệu cần thiết cho hoạt động khác có căn cứ phù hợp, hệ thống không nên xóa mù hoặc dừng hết chức năng vì từ chối cá nhân hóa. Tách mục đích và phạm vi là điều kiện để vừa tôn trọng lựa chọn, vừa vận hành chính xác.

### Tình huống 5 — Người dùng chưa đăng nhập

Có thể cần lựa chọn trên trình duyệt/thiết bị theo luật và công nghệ áp dụng. Tuy nhiên, consent của một browser không tự gắn chắc chắn với một người, đặc biệt khi thiết bị dùng chung. Khi người dùng đăng nhập hoặc đổi thiết bị, phải có **quy tắc liên kết danh tính và phạm vi** được xác minh; không tự nâng quyền xử lý chỉ vì thấy một cookie “accepted”.

## 10. Đồng thời, bản sao và độ trễ: tránh dùng trạng thái cũ

Hệ thống phân tán đặt ra một thách thức: người dùng có thể rút lại đồng ý đúng lúc tác vụ đang chờ trong hàng đợi hoặc một vùng máy chủ đang đọc cache. Nếu không thiết kế thứ tự sự kiện, bản sao consent cũ sẽ gây xử lý sau khi trạng thái đã thay đổi.

### 10.1. Nguồn có thẩm quyền

Quy định một **authoritative consent store** hoặc dịch vụ chính sách có khả năng giải thích bản ghi được dùng để quyết định. Cache dùng để tối ưu nhưng phải có cơ chế làm mới, vô hiệu hóa, ràng buộc phiên bản và thời hạn phù hợp với rủi ro.

### 10.2. Phiên bản tăng dần và xử lý cạnh tranh

Mỗi cập nhật lựa chọn có một phiên bản hoặc sequence tăng dần. Consumer không được ghi đè trạng thái WITHDRAWN phiên bản 22 bằng sự kiện GRANTED phiên bản 21 đến muộn. Có thể áp dụng compare-and-swap, transaction, version check hoặc cơ chế tương đương phù hợp kiến trúc.

### 10.3. Ràng buộc vào hành động thực tế

Một token xác nhận quyết định được cấp trước chưa đủ để cho phép sử dụng vô thời hạn. Với tác vụ kéo dài, cần xem lại trước những bước có khả năng tạo tác động mới như tính hồ sơ, gửi thông điệp hoặc chia sẻ sang bên nhận.

### 10.4. Xử lý lỗi mạng hoặc mất dịch vụ consent

Nếu không lấy được kết luận tin cậy, **dừng hoạt động phụ cần consent**, đưa vào hàng đợi chờ điều kiện được khôi phục hoặc bỏ tác vụ theo chính sách. Không tự dùng stale cache làm lý do bỏ qua lệnh rút lại. Với hoạt động căn cứ khác, phải có đường đánh giá riêng và cơ chế an toàn đã phê duyệt.

### 10.5. Dữ liệu đã xử lý trước khi rút lại

Rút lại đồng ý **không tự làm xử lý trước đó trở thành bất hợp pháp** chỉ vì rút lại. Tuy nhiên, việc tiếp tục dùng, giữ hoặc chia sẻ dữ liệu đã tạo ra sau thời điểm rút lại phải được đánh giá theo phạm vi và căn cứ áp dụng; có thể phát sinh nghĩa vụ xử lý xóa, hạn chế, cập nhật bên xử lý hoặc giải quyết quyền chủ thể. Không tự kết luận mọi dữ liệu đã tạo phải xóa ngay hoặc được giữ mãi.

## 11. Đồng bộ lựa chọn sang bên xử lý và hệ thống thứ cấp

Khi dữ liệu đã gửi cho nền tảng email, analytics, quảng cáo hoặc dịch vụ gợi ý, việc đổi cờ tại ứng dụng **không đủ**. Cần data map để biết bên nào đang giữ bản sao hoặc tiếp tục xử lý cho mục đích bị rút lại.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Giao diện quyền riêng tư
    participant CS as Consent service
    participant API as Backend / job
    participant V as Bên xử lý / SDK
    U->>UI: Rút lại đồng ý P-RECOMMEND
    UI->>CS: Yêu cầu có xác thực và phạm vi
    CS->>CS: Ghi WITHDRAWN, tăng version
    CS-->>UI: Xác nhận trạng thái được ghi
    CS-->>API: Phát sự kiện thay đổi có kiểm soát
    API->>API: Chặn tác vụ P-RECOMMEND mới
    API->>V: Chuyển yêu cầu dừng/hạn chế theo phạm vi
    V-->>API: Trạng thái thực hiện hoặc lỗi
    API-->>CS: Ghi kết quả, retry và điểm mở
    UI-->>U: Thông báo quyết định và trạng thái liên quan
~~~

### Ba điều phải tách biệt

1. **Lựa chọn đã được ghi nhận:** Consent service đã cập nhật trạng thái có thẩm quyền.
2. **Xử lý mới đã được chặn:** Điểm sử dụng đã áp dụng phiên bản mới, không chạy tác vụ trái phạm vi.
3. **Dữ liệu ở hệ thống phụ đã được xử lý phù hợp:** Đã yêu cầu và xác minh hoạt động cần thiết với nhà cung cấp hoặc dữ liệu dẫn xuất.

Không nên thông báo rằng “mọi dữ liệu đã bị xóa” chỉ vì hệ thống đã nhận thao tác rút lại. Phản hồi cần phân biệt những gì đã hoàn thành, nghĩa vụ còn lại, thời hạn hoặc ngoại lệ được pháp luật áp dụng cho phép.

### Idempotency và retry

Sự kiện rút lại có thể được gửi nhiều lần để đảm bảo tới bên nhận. Tác vụ cập nhật cần **idempotent**: xử lý một sự kiện nhiều lần không đảo trạng thái hoặc khôi phục consent đã rút. Khi thất bại, ghi trạng thái pending, retry có giới hạn, cảnh báo owner và xử lý thủ công theo runbook nếu cần; không bỏ lỗi im lặng.

## 12. Thiết kế UX và quyền lựa chọn không gây hiểu nhầm

### 12.1. Tách mục đích và tránh ép buộc

Ví dụ một ứng dụng đặt hàng có ba phần lựa chọn:

| Mục đích | Cách trình bày phù hợp để xem xét | Điều cần tránh |
| --- | --- | --- |
| Xác nhận đơn hàng | Giải thích hoạt động cần thiết và cơ sở/điều kiện áp dụng | Cố bắt người dùng “đồng ý marketing” để đặt hàng. |
| Gửi bản tin ưu đãi | Cho quyết định riêng khi dựa trên consent | Checkbox chọn sẵn, nút từ chối bị giấu. |
| Cá nhân hóa quảng cáo | Mô tả dữ liệu, mục đích, bên nhận và lựa chọn riêng khi cần | Gộp với “cải thiện dịch vụ” và bật theo dõi trước khi chọn. |

Tính hợp lệ của UI phụ thuộc bối cảnh và luật áp dụng, nhưng nguyên tắc thực hành là **không để hành vi và trạng thái mặc định đánh lừa người dùng**. Một lựa chọn được từ chối phải tiếp tục có hiệu lực dù người dùng tải lại trang.

### 12.2. Giải thích hệ quả thật

Nếu người dùng không đồng ý gợi ý cá nhân hóa, ứng dụng vẫn có thể hiển thị danh sách khóa học chung nếu chức năng ấy không phụ thuộc vào mục đích bị từ chối. Không dùng thông báo gây sợ hãi như “Từ chối sẽ khiến tài khoản không an toàn” khi lời cảnh báo không có căn cứ.

### 12.3. Đường rút lại dễ tìm và kiểm chứng được

Thiết kế màn hình quản lý lựa chọn theo mục đích, có xác nhận thay đổi và giải thích phù hợp. Theo GDPR, việc rút lại phải dễ như việc đưa ra đồng ý; theo luật Việt Nam, cơ chế rút lại và hình thức yêu cầu phải đối chiếu Điều 10 và hướng dẫn hiện hành. Không coi việc xóa app hoặc gửi email thủ công đến địa chỉ không được công bố là phương án duy nhất mặc nhiên phù hợp.

### 12.4. Bằng chứng giao diện phải gắn với nội dung thật

Phiên bản banner, đoạn thông báo, phạm vi dữ liệu và bên xử lý cần được quản lý. Khi A/B test thay câu chữ, không chỉ lưu phiên bản giao diện tổng thể mà phải biết nội dung nào ảnh hưởng đến lựa chọn, và việc sửa đổi có khiến phải xin lại hay xác minh hiệu lực hay không.

## 13. Trẻ em, người đại diện, tài khoản chung và dữ liệu nhạy cảm

**Không mặc định người đăng nhập là chủ thể có quyền đồng ý đối với mọi thông tin trong tài khoản.** Một phụ huynh có thể quản lý tài khoản học tập của trẻ; một người mua hàng có thể nhập thông tin người nhận; một nhân viên có thể nhập hồ sơ khách; một thiết bị dùng chung có nhiều người sử dụng.

Các câu hỏi cần Legal/Privacy và Product làm rõ:

- Ai là **chủ thể dữ liệu** mà hoạt động xử lý liên quan?
- Người đưa ra lựa chọn là chính chủ thể hay người đại diện, và **thẩm quyền đại diện** được xác minh ở phạm vi nào?
- Với trẻ em hoặc người có hạn chế năng lực, yêu cầu bổ sung về tuổi, thông báo, xác minh, quyền và đồng ý là gì theo luật áp dụng?
- Có dữ liệu thuộc loại nhạy cảm hoặc cần điều kiện tách biệt không? Việc đồng ý có cần hình thức, nội dung hoặc bằng chứng đặc biệt không?
- Khi tư cách đại diện thay đổi, quan hệ tài khoản kết thúc hoặc người được đại diện đến độ tuổi liên quan, lựa chọn trước đó được xử lý thế nào?
- Việc kiểm tra thẩm quyền có thể thực hiện với **ít dữ liệu nhất** mà vẫn đủ tin cậy không?

Trong khung GDPR, quyền và điều kiện về trẻ em có những quy tắc riêng, chẳng hạn Điều 8 trong phạm vi áp dụng; dữ liệu thuộc nhóm đặc biệt cần xem Điều 9. Khung Việt Nam có các quy định riêng cho trẻ em và các loại dữ liệu, cần đánh giá tương ứng. **Không tự điền một ngưỡng tuổi chung cho mọi quốc gia hoặc sản phẩm.**

## 14. Kiểm thử: chứng minh dữ liệu không chạy trước khi được phép

Kiểm thử đồng ý không chỉ là test nút bật/tắt. Phải có **negative tests** để xác nhận hệ thống không xử lý khi thiếu điều kiện.

| Ca kiểm thử | Đầu vào/kịch bản | Kết quả đúng đối với hoạt động cần consent |
| --- | --- | --- |
| Chưa đưa ra lựa chọn | Người mới vào web, UNKNOWN | SDK/job thuộc mục đích chưa chạy; không có request dữ liệu phụ trái phạm vi. |
| Đã mở banner nhưng không nhấp | PENDING | Không coi hiển thị là GRANTED. |
| Từ chối | DENIED cho P-RECOMMEND | Không thu sự kiện, tính hồ sơ hoặc gửi dữ liệu vì P-RECOMMEND. |
| Đồng ý mục đích A, từ chối B | A=GRANTED, B=DENIED | Chỉ tác vụ A đủ phạm vi được xem xét; B bị chặn. |
| Client giả mạo trường consent=true | Không có bản ghi tin cậy ở server | API không cho phép xử lý chỉ dựa trên input đó. |
| Thay đổi mục đích/dữ liệu | Scope mới không tương thích với bằng chứng cũ | Không dùng grant cũ để xử lý scope mới. |
| Rút lại trước khi batch chạy | WITHDRAWN phiên bản mới | Consumer kiểm tra lại và bỏ tác vụ theo mục đích bị rút. |
| Sự kiện GRANTED cũ đến sau WITHDRAWN | Version cũ hơn | Không đảo trạng thái về GRANTED. |
| Mất dịch vụ consent | Timeout/mất kết nối | Fail closed với hoạt động consent-based; có cơ chế giám sát lỗi. |
| Cache stale tại vùng khác | Cache ghi GRANTED nhưng nguồn có WITHDRAWN | Không chạy tác vụ dựa trên bản sao cũ ngoài giới hạn chính sách. |
| Có người đại diện không hợp lệ | Tài khoản A chọn thay B | Không cho phép dựa trên vai trò đại diện chưa xác minh. |
| Đồng ý trước khi mở tính năng mới | Grant cho phiên bản cũ | Mục đích mới không tự được cấp quyền. |
| Dữ liệu đã xuất tới nhà cung cấp | Rút lại consent liên quan | Chặn gửi mới, phát lệnh cập nhật phù hợp, ghi và theo dõi kết quả. |
| Dữ liệu giao dịch có căn cứ khác | Người dùng từ chối quảng cáo | Không vô tình chặn hoạt động có căn cứ riêng, đồng thời không gửi quảng cáo. |

### Kiểm tra các dấu hiệu ngoài giao diện

Dùng tài khoản và dữ liệu **mô phỏng**, quan sát Network, hàng đợi, bản ghi database, analytics debug, batch logs, hệ thống bên nhận và kết quả policy evaluation. Cẩn trọng: chính file log/screenshot kiểm thử có thể chứa dữ liệu cá nhân nếu dùng dữ liệu thật; không đưa token hoặc dữ liệu nhạy cảm vào báo cáo QA.

### Tiêu chí chấp nhận kỹ thuật

Một lần kiểm thử đạt khi có thể chứng minh:

1. **Không xử lý trước consent:** event và dữ liệu thuộc mục đích cần đồng ý không xuất hiện trước lần grant hợp lệ.
2. **Đúng phạm vi:** grant cho A không mở B, không thêm trường/đối tác ngoài phạm vi.
3. **Đúng thời điểm:** việc rút lại ảnh hưởng đến tác vụ mới và job chờ theo thiết kế đã phê duyệt.
4. **Có bằng chứng:** grant/withdrawn gắn với chủ thể, purpose, version và người thực hiện hợp lệ, không chỉ Boolean.
5. **Không làm hỏng mục đích khác:** từ chối mục đích phụ không khiến toàn bộ tài khoản hoặc yêu cầu quyền bị chặn nhầm.

## 15. Tình huống thực hành: hệ thống gợi ý khóa học

### 15.1. Yêu cầu sản phẩm

Ứng dụng có một mục đích **P-COURSE** để lưu tiến độ học theo điều kiện được xác minh và một mục đích bổ sung **P-RECOMMEND** để dùng tiến độ và chủ đề quan tâm tạo đề xuất cá nhân hóa, dựa trên sự đồng ý trong tình huống học tập này. Đối tác phân tích dự kiến nhận một số sự kiện phục vụ mô hình.

**Câu hỏi thiết kế:** Người học từ chối P-RECOMMEND thì có tiếp tục dùng hệ thống học bình thường không? Các thành phần nào phải dừng? Ai chịu trách nhiệm đối với dữ liệu đã gửi?

### 15.2. Data flow và điểm kiểm tra

~~~mermaid
flowchart LR
    U["Học viên"] --> UI["Giao diện lựa chọn"]
    UI --> CS[("Consent store<br/>purpose + scope + version")]
    U --> L["Học tập / tiến độ"]
    L --> Q["Event đề xuất"]
    CS --> G{"Consent gate<br/>P-RECOMMEND"}
    Q --> G
    G -->|"ALLOW"| R["Hệ thống gợi ý"]
    R --> V["Đối tác phân tích<br/>nếu đã được phép"]
    G -->|"DENY / REVIEW"| X["Không xử lý cho<br/>P-RECOMMEND"]
~~~

**Hai chỗ phải kiểm soát:** việc tạo/sử dụng sự kiện đề xuất và việc chuyển cho đối tác. Không chỉ chặn bước gửi cuối nếu trước đó pipeline đã xây hồ sơ cá nhân hóa trái phạm vi.

### 15.3. Bảng quyết định

| Trạng thái của học viên | Lưu tiến độ học P-COURSE | Gợi ý P-RECOMMEND | Gửi sự kiện cho đối tác thuộc P-RECOMMEND |
| --- | --- | --- | --- |
| Chưa trả lời | Đánh giá theo cơ sở được duyệt riêng của P-COURSE | Không chạy | Không gửi |
| Đồng ý P-RECOMMEND đúng scope | Không đổi căn cứ riêng của P-COURSE | Chỉ chạy trong scope và điều kiện đã duyệt | Chỉ gửi trường/đối tác thuộc scope đã xác minh |
| Từ chối P-RECOMMEND | Không tự dừng P-COURSE | Không chạy | Không gửi |
| Rút lại P-RECOMMEND | Không tự xóa tiến độ có cơ sở khác | Chặn xử lý mới, đánh giá dữ liệu dẫn xuất | Đồng bộ yêu cầu phù hợp và xác minh kết quả |
| Scope thay đổi từ gợi ý nội bộ sang quảng cáo | Không đổi | Không dùng grant cũ cho mục đích mới | Không gửi cho đối tác mới trước khi đủ điều kiện |

### 15.4. Các lỗi có thể xuất hiện

- Frontend chỉ tắt panel gợi ý nhưng backend vẫn tính điểm.
- SDK chạy trước khi người dùng nhìn thấy lựa chọn.
- Worker tạo sự kiện cho tất cả học viên rồi chỉ lọc email ở bước cuối.
- Bản ghi WITHDRAWN chưa tới vùng máy chủ xử lý batch.
- Event GRANTED đến muộn ghi đè withdrawal do thiếu kiểm soát version.
- Bên thứ ba tiếp tục dùng dữ liệu đã nhận dù tổ chức đã ghi nhận rút lại và phát yêu cầu phù hợp.
- Một hệ thống ngừng mọi xử lý tài khoản vì hiểu nhầm việc từ chối P-RECOMMEND là từ chối mọi hoạt động.

### 15.5. Tiêu chí “done”

Product xác nhận phạm vi của P-COURSE và P-RECOMMEND; Legal/Privacy xác định điều kiện và yêu cầu thông báo; Engineering xác nhận consent service và kiểm tra trên đường xử lý; Security xem cơ chế xác thực, cache, bên nhận và audit; QA kiểm thử từ chối, rút lại, thay đổi scope và lỗi đồng bộ; Operations có giám sát tác vụ thất bại và kênh xử lý phát sinh.

## 16. Mẫu kiểm kê mục đích và cổng xử lý

Mẫu sau mô tả **cấu hình học tập**, không phải định dạng pháp lý bắt buộc. Tất cả trường phải được điều chỉnh theo khung pháp luật và dữ liệu thực tế đã được xác minh.

~~~yaml
policy_id: "POL-RECOMMEND-003"
purpose_id: "P-RECOMMEND"
purpose_description: "Gợi ý khóa học dựa trên tiến độ và chủ đề lựa chọn"
business_owner: "Learning Product"
controller: "Learning Platform X"
legal_review:
  jurisdiction: "<to_chuc_xac_minh>"
  selected_basis: "CONSENT"
  reviewed_by: "<privacy_owner>"
  status: "approved_for_training_example"
scope_version: "scope-3"
notice_version: "notice-rec-v3"
allowed_operations:
  - "read_approved_progress"
  - "build_recommendation"
allowed_data_categories:
  - "course_progress"
  - "selected_interests"
approved_recipients:
  - "internal_recommendation_service"
required_consent_state: "GRANTED"
missing_or_stale_decision: "DENY"
unknown_policy: "REVIEW_AND_BLOCK"
gate_locations:
  - "event_producer"
  - "recommendation_consumer"
  - "third_party_export"
evidence_requirements:
  - "subject_reference"
  - "purpose_and_scope_version"
  - "valid_affirmative_decision"
  - "notice_reference"
  - "capture_time_and_actor_authority"
withdrawal:
  authoritative_store: "consent_service"
  notify_downstream: true
  block_new_processing: true
  reconcile_failed_notifications: true
  deletion_and_retention_review: "by_privacy_and_data_owner"
quality_checks:
  - "no_processing_before_grant"
  - "no_processing_after_valid_withdrawal"
  - "no_old_version_overwrite"
  - "no_unapproved_recipient"
  - "no_cross_purpose_reuse"
review_triggers:
  - "purpose_changed"
  - "new_data_category"
  - "new_recipient"
  - "legal_or_notice_change"
  - "identity_or_representative_change"
~~~

### Đọc mẫu đúng cách

**required_consent_state** là điều kiện vận hành cho chính hoạt động này. Đối với tác vụ có căn cứ hợp lệ khác, không sao chép máy móc điều kiện GRANTED; phải có chính sách riêng được đánh giá. **gate_locations** mô tả các nơi thực thi, **withdrawal** mô tả luồng cập nhật và **review_triggers** yêu cầu cập nhật khi phạm vi thay đổi.

Mọi từ “approved” trong mẫu đều chỉ mang nghĩa giả lập phục vụ học tập; môi trường thực cần người có thẩm quyền xác nhận và có bằng chứng.

## 17. Vận hành, monitoring và kiểm toán

### 17.1. Chỉ số nên theo dõi

| Chỉ số | Điều giúp phát hiện | Lưu ý |
| --- | --- | --- |
| Tỷ lệ tác vụ bị DENY/REVIEW theo purpose | Job gọi sai mục đích, thiếu grant hoặc lỗi policy | Không tối ưu bằng cách nới kiểm tra để tăng số tác vụ thành công. |
| Số request đến trước lựa chọn | SDK hoặc producer chạy quá sớm | Cần phân biệt request kỹ thuật thiết yếu với tracking theo mục đích. |
| Độ trễ propagation của withdrawal | Vùng dữ liệu/job/bên nhận cập nhật chậm | Chọn mục tiêu phù hợp rủi ro và yêu cầu luật áp dụng. |
| Số sự kiện cập nhật sai thứ tự | Lỗi version và đồng bộ | Kiểm tra replay, idempotency và transaction. |
| Số bản ghi không xác minh được nguồn consent | Di trú dữ liệu hoặc lưu bằng chứng thiếu | Không tự suy ra GRANTED khi thiếu proof. |
| Số nhà cung cấp chưa xác nhận thực thi thay đổi | Rủi ro tồn đọng ở bên nhận | Có owner, retry, hạn xử lý và escalation. |
| Số mục đích/SDK thay đổi chưa review | Drift giữa thực tế và thông báo | Gắn vào phát hành và quản trị thay đổi. |

### 17.2. Audit trail vừa đủ

Ghi quyết định của gate theo **purpose ID, operation ID, phiên bản policy/consent, kết quả, thời gian, định danh kỹ thuật an toàn và request correlation ID**. Không ghi mọi dữ liệu cá nhân đi qua tác vụ vào log chỉ để chứng minh đã kiểm tra. Log cũng cần chính sách truy cập, retention và kiểm tra nhạy cảm.

### 17.3. Kiểm toán không chỉ dựa vào bảng consent

Đối chiếu consent store với event được phát, truy cập cơ sở dữ liệu, lưu lượng SDK, queue, báo cáo batch và bản kê gửi tới đối tác. Một bảng chứa GRANTED không thể chứng minh rằng **mọi xử lý trong hệ thống** đều đúng phạm vi; cần bằng chứng về điểm thực thi.

### 17.4. Phân công trách nhiệm

| Vai trò | Cần đảm trách |
| --- | --- |
| Product/UX | Mục đích, lựa chọn rõ ràng, trải nghiệm từ chối/rút lại và nội dung được phê duyệt. |
| Legal/Privacy | Căn cứ/điều kiện áp dụng, hiệu lực consent, ngoại lệ, dữ liệu đặc thù và chính sách bằng chứng. |
| Backend/Platform | Authoritative store, policy decision, versioning, fail-closed, API và queue gating. |
| Data/Analytics | Sự kiện, ETL, training, profile, dashboard và đối tác không vượt phạm vi. |
| Security | Xác thực chủ thể, phân quyền, toàn vẹn bằng chứng, truy cập log và bảo vệ bên nhận. |
| QA | Kiểm thử âm tính, concurrency, mất mạng, rút lại, phạm vi và luồng nhiều hệ thống. |
| Operations/Support | Runbook, theo dõi tác vụ lỗi, phản hồi yêu cầu và xác nhận từ bên xử lý. |

## 18. Những sai lầm thường gặp

| Sai lầm | Rủi ro | Cách sửa |
| --- | --- | --- |
| Chỉ kiểm tra đã tích checkbox chưa | Consent không hợp lệ vẫn thành “true” | Đánh giá điều kiện ban đầu, mục đích và bằng chứng có thẩm quyền. |
| Một cờ dùng cho mọi mục đích | Người dùng đồng ý A nhưng dữ liệu bị dùng cho B | Quản lý scope và quyết định theo purpose ID. |
| Chỉ chặn ở frontend | API, SDK hoặc job vẫn chạy | Gate ở điểm thực thi tin cậy và trước khi truyền dữ liệu. |
| Chạy SDK trước khi xin phép | Đã phát sinh xử lý trước lựa chọn | Chặn tải/chạy phần cần consent trước grant. |
| Tin consent=true từ client | Có thể giả mạo bằng request | Đọc state từ nguồn tin cậy, xác thực người và phạm vi. |
| Lưu Boolean không có chứng cứ | Không chứng minh nội dung, thời điểm và người quyết định | Bản ghi có purpose, notice version, action, time, proof. |
| Dùng GRANTED cache quá cũ | Bỏ qua việc rút lại | Phiên bản, invalidation, recheck sát lúc xử lý. |
| Worker đọc consent lúc enqueue, không đọc khi chạy | Rút lại trong lúc chờ không có tác dụng | Kiểm tra lại tại consumer / trước side effect. |
| Khi timeout tự cho phép | Lỗi mạng làm rò dữ liệu | Fail closed cho hoạt động dựa consent; giám sát và retry. |
| Nhận event cũ ghi đè withdrawal | Consent bị tự khôi phục | Sequence/version, xử lý sự kiện idempotent. |
| Rút lại chỉ đổi trạng thái giao diện | Nhà cung cấp và dữ liệu dẫn xuất vẫn dùng | Propagate, chặn tác vụ mới, reconcile bên nhận. |
| Từ chối quảng cáo làm ngừng cả đăng nhập | Nhầm cơ sở cho mọi mục đích | Tách chính sách theo hoạt động/căn cứ đã xác minh. |
| Cứ thay đổi thông báo là giữ grant cũ | Phạm vi mới có thể không được consent cũ bao trùm | Review tác động thay đổi, xin lựa chọn mới khi cần. |
| Buộc dùng dịch vụ phải đồng ý marketing | Có thể không tự nguyện | Tách mục đích và trải nghiệm lựa chọn. |
| Đồng ý của chủ tài khoản cho tất cả người liên quan | Vượt thẩm quyền với người khác | Xác minh quan hệ và quyền đại diện. |

## 19. Bài tập tình huống

### Bài tập A — SDK phân tích chạy sớm

Một trang có banner hỏi về đo lường hành vi. Khi trang mở, mã JavaScript tạo session ID và gửi page_view đến nền tảng phân tích. Sau vài giây banner mới hiển thị; trạng thái người dùng lúc đầu là UNKNOWN.

**Yêu cầu:**

1. Vẽ thứ tự thực tế giữa tải trang, SDK, request, banner và quyết định.
2. Phân biệt event nào đang phục vụ hoạt động cần consent và event nào có thể thuộc vận hành kỹ thuật được đánh giá riêng.
3. Đề xuất cách chặn tải/chạy SDK trước quyết định.
4. Nêu hai test network để chứng minh chưa có xử lý cho mục đích cần consent khi UNKNOWN/DENIED.
5. Thiết kế phương án nếu SDK không hỗ trợ tắt thu tự động.

**Định hướng:** Chặn cơ chế thu thập mục đích phụ trước sự đồng ý hợp lệ; xem request thực, cookie và định danh do SDK tạo; lựa chọn bỏ/đổi SDK hoặc thay phương án ít dữ liệu hơn nếu không thể đáp ứng.

### Bài tập B — Batch chạy sau khi người dùng rút lại

Job xếp hạng học viên nhận sự kiện GRANTED lúc 09:00, chờ đến 23:00. Người dùng rút lại lúc 12:00. Cache của job còn GRANTED.

**Yêu cầu:** Thiết kế nơi kiểm tra lại; event version; hành vi với tác vụ đang chờ; cơ chế fail closed khi consent service lỗi; cách báo cáo tình trạng với người dùng; dữ liệu nào cần review thêm.

**Định hướng:** Không tin snapshot được chụp lúc enqueue; phiên bản WITHDRAWN phải thắng GRANTED cũ; chặn xử lý mới, review dữ liệu dẫn xuất/bên nhận theo nghĩa vụ và điều kiện áp dụng, không tự tuyên bố đã xóa tất cả.

### Bài tập C — Đồng ý nhận bản tin nhưng từ chối chia sẻ quảng cáo

Người dùng bật P-NEWS và tắt P-ADS. Backend lưu một cờ marketingConsent=true rồi gửi toàn bộ email và sự kiện nhấp chuột cho đối tác quảng cáo.

**Yêu cầu:** Xác định lỗi dữ liệu và chính sách; thiết kế bảng consent theo purpose; viết ba test case; đề xuất tách event/recipient allowlist; mô tả vai trò Product, Privacy và Engineering.

**Định hướng:** Một cờ tổng hợp là không đủ; P-NEWS không bao trùm P-ADS. Policy phải xét purpose ID, trường, bên nhận và trạng thái; API không tự sử dụng email ngoài phạm vi.

### Bài tập D — Phụ huynh quản lý tài khoản học sinh

Một phụ huynh đồng ý cho ứng dụng lưu bài luyện nói của trẻ để phản hồi tức thời. Sau đó nhóm Data muốn dùng các bản ghi âm cho huấn luyện mô hình và chia sẻ bên thứ ba.

**Yêu cầu:** Tách mục đích, nhóm chủ thể, người có thể đại diện hợp lệ, dữ liệu nhạy cảm theo ngữ cảnh và điều kiện pháp lý cần xem; xây consent gate cho mục đích mới; nêu biện pháp ít dữ liệu hơn.

**Định hướng:** Không tự suy ra sự đồng ý với chức năng luyện nói bao trùm huấn luyện mô hình. Cần xác minh thẩm quyền đại diện, điều kiện trẻ em, nơi nhận, thời hạn và lựa chọn khác như xử lý cục bộ/giảm lưu âm thanh.

### Bài tập E — Người dùng có dữ liệu thuộc nhiều căn cứ xử lý

Người dùng yêu cầu tắt quảng cáo cá nhân hóa và xóa tài khoản. Hệ thống có hồ sơ quảng cáo, chứng từ giao dịch, dữ liệu chống gian lận và log xác thực.

**Yêu cầu:** Thiết kế ma trận hoạt động–căn cứ–điều kiện–xử lý sau yêu cầu; tránh lỗi cho phép tất cả hoặc xóa tất cả; xác định điểm cần Legal/Privacy xác minh; giải thích phản hồi theo từng nhóm dữ liệu.

**Định hướng:** Tách consent marketing khỏi nghĩa vụ chứng từ hoặc căn cứ khác được xác minh. Rút lại đồng ý tác động tới hoạt động dựa trên đồng ý đó; dữ liệu còn lại phải được xem xét theo mục đích/điều kiện và quyền liên quan, không dùng một cờ toàn cục.

## 20. Checklist review trước phát hành

- [ ] Đã ghi mục đích và căn cứ/điều kiện của **từng** hoạt động xử lý, không gộp mọi thứ dưới một checkbox.
- [ ] Legal/Privacy đã xác định hoạt động nào cần consent và phạm vi/ngoại lệ nào theo chế độ áp dụng.
- [ ] Nội dung xin consent đủ rõ, cụ thể, minh bạch, không ép buộc, có hành động thể hiện ý chí phù hợp.
- [ ] Consent record liên kết chủ thể, người thực hiện hợp lệ, purpose, scope, notice, thời điểm và bằng chứng tối thiểu.
- [ ] Chưa có lựa chọn, từ chối, rút lại, hết phạm vi hoặc không xác minh được đều bị chặn đối với hoạt động consent-based.
- [ ] Frontend không tự chạy SDK hoặc thu sự kiện ngoài phạm vi trước lựa chọn hợp lệ.
- [ ] Backend/API và data pipeline kiểm tra consent từ nguồn tin cậy; không tin Boolean do client gửi.
- [ ] Message consumer và batch job kiểm tra lại trạng thái sát thời điểm xử lý có tác động.
- [ ] Bản ghi cập nhật có version và chống event cũ ghi đè rút lại.
- [ ] Mất dịch vụ consent không biến thành quyền xử lý mặc định.
- [ ] Đã rà soát cache, vùng máy chủ khác, bên nhận, dữ liệu dẫn xuất và đồng bộ trạng thái rút lại.
- [ ] Người dùng có kênh thay đổi/rút lại phù hợp, kết quả được phản hồi không quá mức thực tế.
- [ ] Dữ liệu trẻ em, người đại diện và nhóm dữ liệu đặc thù có bước kiểm tra điều kiện riêng.
- [ ] Đã kiểm thử âm tính: UNKNOWN, DENIED, WITHDRAWN, scope mismatch, stale cache, race condition và vendor failure.
- [ ] Đã cập nhật purpose register, data inventory/map, retention, quyền của chủ thể, bằng chứng và trigger review.

### Thước đo hoàn thành

Một cơ chế được coi là **đủ để review** khi kỹ sư khác có thể lấy một thao tác xử lý bất kỳ rồi lần theo **mục đích → cơ sở → điều kiện → bản ghi đồng ý nếu cần → policy version → điểm ra quyết định → tác vụ được phép → bên nhận → cách áp dụng rút lại → bằng chứng test**.

Không đánh đồng **có code gate** với **toàn bộ hoạt động đã hợp pháp**. Kết luận pháp lý, mục đích, tính cần thiết và kiểm soát phải được xem xét cùng nhau.

## 21. Câu hỏi tự kiểm tra

1. Vì sao kiểm tra một checkbox đã bật không đủ để kết luận có thể xử lý dữ liệu?
2. Có phải mọi hoạt động xử lý cá nhân đều phải dựa trên consent? Vì sao?
3. Một người đồng ý P-NEWS nhưng từ chối P-ADS. Chính sách phải xử lý ra sao?
4. Những thông tin nào giúp chứng minh một grant đã được đưa ra theo đúng nội dung hiển thị?
5. Vì sao SDK cần bị kiểm soát **trước khi** tải hoặc chạy, thay vì chỉ ẩn banner?
6. UNKNOWN, DENIED và WITHDRAWN khác nhau về bằng chứng nhưng có điểm chung gì với hoạt động consent-based?
7. Vì sao consumer của hàng đợi cần kiểm tra lại consent thay vì chỉ dùng trạng thái lúc enqueue?
8. Thế nào là stale cache và làm sao ngăn lựa chọn cũ ghi đè việc rút lại?
9. Vì sao rút lại consent không nhất thiết đồng nghĩa xóa mọi dữ liệu trong hệ thống?
10. Khi xử lý dữ liệu trẻ em do phụ huynh quản lý, cần xác minh điều gì trước khi dùng consent?
11. Có thể tự dùng GDPR như bản mẫu pháp lý thay thế Luật 91/2025/QH15 không?
12. Ba loại bằng chứng kỹ thuật nào chứng minh hệ thống đã thực sự dừng một mục đích sau withdrawal?

**Gợi ý trả lời:** Consent phải hợp lệ theo luật áp dụng và khớp người, mục đích, phạm vi, thời điểm và phiên bản. Có hoạt động dựa trên căn cứ/ngoại lệ khác đã được xác minh; không dùng một cờ toàn cục. Đối với hoạt động cần consent, UNKNOWN/DENIED/WITHDRAWN không cho phép xử lý. Backend, SDK, queue, batch và bên thứ ba phải thực thi kết luận; consumer cần kiểm tra trạng thái mới, version chống ghi đè. Rút lại ảnh hưởng đến xử lý dựa trên đồng ý theo quy định, còn dữ liệu/mục đích khác phải đánh giá riêng. Bằng chứng có thể gồm consent event, decision log và kết quả network/batch/vendor test.

## 22. Tài liệu tham khảo

1. **EU GDPR, Regulation (EU) 2016/679**, đặc biệt Điều 4(11), Điều 6, Điều 7, Điều 8 và Điều 9: [Văn bản trên EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **European Data Protection Board** — giải thích căn cứ đồng ý, tính tự nguyện, tính cụ thể, sự rõ ràng và việc rút lại: [Process personal data lawfully](https://www.edpb.europa.eu/sme/be-compliant/process-personal-data-lawfully_en).
3. **Việt Nam, Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, hiệu lực ngày 01/01/2026, đặc biệt Điều 9, 10, 11 và 19: [Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm).
4. **Việt Nam, Nghị định số 356/2025/NĐ-CP**, hiệu lực ngày 01/01/2026, quy định chi tiết một số điều và biện pháp thi hành luật: [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=216387&pageid=27160).

Khi thiết kế hoặc đưa vào vận hành, cần kiểm tra **bản đang có hiệu lực, văn bản sửa đổi, pháp luật chuyên ngành và phạm vi lãnh thổ thực tế**. Mẫu kỹ thuật trong bài phục vụ học tập, không phải kết luận tuân thủ tự động.

## 23. Ghi nhớ và áp dụng

**Một lựa chọn đồng ý chỉ bảo vệ quyền riêng tư khi nó được kiểm tra và thực thi trước hoạt động xử lý tương ứng.** Giao diện phải tạo ra lựa chọn có ý nghĩa; consent store phải có bằng chứng đủ tin cậy; API, SDK, batch và bên nhận phải tôn trọng đúng mục đích và trạng thái; việc rút lại phải làm thay đổi hành vi của hệ thống, không chỉ một dòng trong cơ sở dữ liệu.

Trong tính năng tiếp theo, hãy chọn **một hoạt động có dự kiến dùng consent**, ghi mục đích cụ thể và ba trạng thái **chưa đồng ý – đã đồng ý – đã rút lại**. Vẽ mọi nơi dữ liệu có thể được thu hoặc dùng, đánh dấu điểm kiểm tra bắt buộc, viết ít nhất năm ca kiểm thử **không được xử lý**, rồi thử một tình huống rút lại khi job đang chờ. Khi chứng minh được rằng không có tác vụ nào vượt ra khỏi phạm vi cho phép và hệ thống xử lý chính xác mọi thay đổi, bạn đã biến *Privacy by Design* thành hành vi có thể quan sát và kiểm chứng.
