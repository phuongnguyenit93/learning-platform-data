# Thiết kế consent dễ hiểu

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **consent** (sự đồng ý) dưới góc nhìn con người, sản phẩm và kiểm soát bảo mật; phân biệt consent với đăng nhập, phân quyền và những căn cứ xử lý dữ liệu khác.
2. Viết lời đề nghị đồng ý cụ thể, dễ hiểu, không gây áp lực; thiết kế lựa chọn riêng cho từng mục đích và cơ chế từ chối/thu hồi thuận tiện.
3. Thiết kế luồng lưu, kiểm tra, cập nhật và thu hồi consent xuyên frontend, backend và các hệ thống xử lý dữ liệu theo nguyên tắc **mặc định an toàn**.
4. Nhận diện dark patterns, lỗi khả dụng, lỗi accessibility và nguy cơ bảo mật tại các ranh giới tin cậy của luồng consent.
5. Kiểm thử cả tính dễ hiểu đối với người dùng và tính đúng đắn của cơ chế thực thi, kể cả khi mạng lỗi, xử lý bất đồng bộ hoặc nhiều thiết bị cùng thay đổi lựa chọn.

## 1. Consent là một quyết định có ý nghĩa, không chỉ là nút “Đồng ý”

Một ứng dụng quản lý chi tiêu muốn dùng lịch sử giao dịch để cá nhân hóa gợi ý. Giao diện hiện thông báo “Tiếp tục sử dụng nghĩa là bạn đồng ý với mọi điều khoản”; nút **Đồng ý** nổi bật, nút **Từ chối** ẩn trong nhiều màn hình. Người dùng có thể bấm để đi tiếp mà không thực sự hiểu ứng dụng sẽ làm gì với dữ liệu của mình.

Về mặt kỹ thuật, hệ thống có thể lưu được một giá trị `consent=true`. Nhưng giá trị đó không đủ chứng minh rằng người dùng đã có một lựa chọn sáng suốt, tự nguyện và đúng phạm vi. Về mặt thiết kế an toàn, biến Boolean này cũng không thể hiện **đồng ý cho mục đích nào, theo phiên bản thông báo nào, trong thời hạn nào, ai đã đưa ra quyết định và cách rút lại**.

**Consent** là hành động người có thẩm quyền thể hiện sự chấp thuận cho một mục đích xử lý hoặc thao tác cụ thể, sau khi được cung cấp thông tin phù hợp. Trong thiết kế sản phẩm, hệ thống cần hỗ trợ ba điều kiện:

- **Người dùng hiểu:** biết dữ liệu nào sẽ được sử dụng, để làm gì, bởi ai, và hậu quả của việc chọn hoặc không chọn.
- **Người dùng thực sự chọn:** có thể đồng ý hoặc từ chối mà không bị điều hướng bằng cách trình bày đánh lừa; các mục đích độc lập có lựa chọn độc lập.
- **Hệ thống thực thi đúng:** chỉ tiến hành tác vụ thuộc phạm vi đã đồng ý, lưu bằng chứng vừa đủ và tôn trọng quyết định thay đổi về sau.

Trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, thiết kế consent vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, nhận diện ranh giới tin cậy và giảm bề mặt tấn công. Điều này đặc biệt quan trọng khi sản phẩm xử lý thông tin nhạy cảm, tích hợp đối tác, dùng các công nghệ theo dõi hoặc triển khai tính năng AI dựa trên dữ liệu người dùng.

### 1.1. Consent khác với authentication và authorization

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Authentication** (xác thực) | “Người đang thao tác là ai?” | Đăng nhập bằng mật khẩu và MFA |
| **Authorization** (phân quyền) | “Chủ thể này được phép thực hiện hành động gì trên tài nguyên nào?” | Người dùng chỉ được xem dữ liệu thuộc tài khoản của mình |
| **Consent** (đồng ý) | “Người có thẩm quyền có chấp thuận mục đích xử lý này hay không?” | Cho phép dùng lịch sử giao dịch để cá nhân hóa đề xuất |
| **Căn cứ xử lý dữ liệu** | “Vì sao tổ chức được phép xử lý loại dữ liệu này theo quy định áp dụng?” | Một hoạt động có thể cần consent; hoạt động khác có thể dựa trên căn cứ khác tùy pháp luật |

Một người đã đăng nhập không có nghĩa họ đã đồng ý với mọi cách sử dụng dữ liệu. Một người đã đồng ý cũng không cấp cho ứng dụng quyền đọc dữ liệu trái với authorization. Ví dụ, dù khách hàng A đồng ý cá nhân hóa, dịch vụ không vì thế được đọc lịch sử giao dịch của khách hàng B.

**Không áp đặt consent cho mọi hoạt động:** ghi nhận sự kiện bảo mật cần thiết, chống gian lận hoặc thực hiện hợp đồng có thể chịu những căn cứ/quy định khác tùy khu vực pháp lý và thiết kế nghiệp vụ. Không nên gộp dữ liệu bắt buộc để vận hành vào nút đồng ý cho mục đích tùy chọn rồi tuyên bố mọi xử lý đều “do người dùng đã đồng ý”. Nhóm pháp lý/quyền riêng tư cần xác định căn cứ áp dụng, danh mục mục đích và nghĩa vụ cụ thể trước khi triển khai.

## 2. Tiêu chí của một lựa chọn đồng ý dễ hiểu

Một giao diện consent tốt thể hiện đầy đủ thông tin nhưng vẫn giúp người dùng ra quyết định nhanh, không phải đọc một văn bản pháp lý dài để tìm ra thao tác từ chối.

### 2.1. Rõ nội dung, rõ hệ quả

Người dùng nên nhận được câu trả lời ngay tại thời điểm quyết định:

1. **Ai** đề nghị thu thập hoặc sử dụng dữ liệu?
2. **Dữ liệu nào** được sử dụng và đến từ đâu?
3. **Mục đích nào** và kết quả dự kiến là gì?
4. **Ai nhận dữ liệu** (đối tác/nhóm đối tác) và có truyền ra ngoài hệ thống không?
5. **Có bắt buộc không?** Nếu từ chối, chức năng cốt lõi nào vẫn hoạt động?
6. **Có thể thay đổi quyết định thế nào?** Vào đâu để xem lại hoặc thu hồi?

Ví dụ lời đề nghị rõ hơn:

> **Cá nhân hóa gợi ý chi tiêu**  
> Nếu bạn cho phép, ứng dụng sẽ phân tích danh mục và lịch sử giao dịch trong tài khoản để đề xuất kế hoạch chi tiêu phù hợp. Bạn vẫn có thể xem số dư và giao dịch khi chọn “Không cho phép”. Bạn có thể đổi lựa chọn bất cứ lúc nào tại **Cài đặt → Quyền riêng tư**. [Xem chi tiết về dữ liệu và thời gian lưu]  
> **[Cho phép cá nhân hóa]   [Không cho phép]**

Nội dung hiển thị phải đúng với **luồng dữ liệu thực tế**, không chỉ diễn đạt hay trên màn hình. Nếu dữ liệu còn được gửi tới một nhà cung cấp AI hoặc lưu để huấn luyện mô hình, đây là thông tin quan trọng cần làm rõ theo phạm vi và quy định áp dụng; không nên diễn giải mơ hồ thành “cải thiện trải nghiệm”.

### 2.2. Cụ thể theo mục đích và có thể thay đổi

| Tiêu chí | Thiết kế nên có | Dấu hiệu cần sửa |
| --- | --- | --- |
| **Cụ thể** | Mỗi mục đích tùy chọn có giải thích và lựa chọn riêng | Một nút “Đồng ý tất cả” bao trùm mọi mục đích |
| **Tự nguyện** | Từ chối mục đích tùy chọn vẫn dùng được chức năng không phụ thuộc vào nó | Chặn truy cập chức năng không liên quan cho đến khi chấp nhận marketing |
| **Thể hiện chủ động** | Người dùng tự bật hoặc chọn “Cho phép” | Checkbox đã tick sẵn; im lặng hoặc cuộn trang được tính là đồng ý |
| **Dễ tiếp cận** | Nút rõ ràng, ngôn ngữ đơn giản, hỗ trợ bàn phím và trình đọc màn hình | Màu sắc/biểu tượng là cách duy nhất để phân biệt; thao tác từ chối khó tìm |
| **Đảo ngược được** | Vào lại phần cài đặt để thu hồi hoặc điều chỉnh dễ dàng | Chỉ cho phép thu hồi bằng cách gọi tổng đài hoặc xóa toàn bộ tài khoản |
| **Minh bạch** | Hiển thị tình trạng hiện tại và giải thích hiệu lực của thay đổi | Bấm “Tắt” nhưng tiến trình xử lý tùy chọn vẫn tiếp tục âm thầm |
| **Đúng phạm vi** | Gắn quyết định với mục đích, người dùng và phiên bản thông báo | Dùng `consent=true` cho những mục đích mới chưa từng được mô tả |

**Dark patterns** là cách thiết kế khiến người dùng khó đưa ra lựa chọn họ thực sự muốn: nút từ chối bị làm mờ khó thấy, câu chữ gây tội lỗi, bật sẵn tùy chọn, lặp popup liên tục sau khi từ chối, hoặc dùng phủ định kép như “Bỏ chọn nếu bạn không muốn từ chối”. Những cách này tạo nguy cơ sai lệch giữa lựa chọn được lưu và ý định thực tế.

### 2.3. Tránh đánh đồng “đã đọc” và “đã đồng ý”

Hai trạng thái này có thể cần cơ chế riêng. Ví dụ, người dùng đã thấy thông báo về thay đổi điều khoản dịch vụ không tự động đồng nghĩa với việc họ cho phép thêm một mục đích xử lý dữ liệu tùy chọn. Nếu ứng dụng cần ghi nhận việc đã thông báo, hãy lưu bằng chứng tiếp nhận/thông báo riêng, không tự chuyển các consent khác từ `denied` sang `granted`.

## 3. Thiết kế màn hình consent theo hành trình người dùng

Hãy thiết kế từ ngữ cảnh sử dụng, không chỉ một popup chung xuất hiện bất kỳ lúc nào. Câu hỏi cần trả lời là: **người dùng sắp làm việc gì và tại sao quyết định này xuất hiện ngay lúc này?**

### 3.1. Mô hình hai lớp thông tin

- **Lớp tóm tắt:** nêu mục đích, dữ liệu chính, hai lựa chọn dễ thấy và đường dẫn tìm hiểu thêm.
- **Lớp chi tiết:** mô tả danh mục dữ liệu, cách xử lý, các bên nhận dữ liệu, thời gian lưu, địa chỉ/công cụ quản lý lựa chọn và quyền liên quan theo yêu cầu áp dụng.

Không giấu thông tin làm thay đổi bản chất quyết định ở lớp chi tiết. Nếu chia sẻ với đối tác bên ngoài là trọng tâm, người dùng cần nhìn thấy điều đó trước khi nhấn đồng ý.

### 3.2. Ví dụ giao diện nhiều mục đích

```text
Quyền riêng tư và lựa chọn dữ liệu

Các hoạt động cần để bảo vệ tài khoản và thực hiện giao dịch
  Được vận hành theo chính sách và căn cứ xử lý áp dụng.
  [Xem cách dữ liệu được bảo vệ]

Bạn có thể lựa chọn những tính năng bổ sung:

[ ] Gợi ý chi tiêu cá nhân hóa
    Dùng lịch sử giao dịch để đề xuất mục tiêu chi tiêu.
    Nếu tắt, ứng dụng vẫn hiển thị giao dịch và báo cáo cơ bản.

[ ] Phân tích mức sử dụng để cải thiện giao diện
    Thu thập sự kiện thao tác đã giới hạn dữ liệu để tìm lỗi UX.
    Không ảnh hưởng đến chức năng tài khoản nếu tắt.

[Lưu lựa chọn]                 [Không cho phép mục đích tùy chọn]

Xem chính sách chi tiết | Thay đổi lựa chọn tại Cài đặt > Quyền riêng tư
```

Các checkbox ví dụ **mặc định không chọn**. Giao diện có thể có nút “Cho phép tất cả” nếu phù hợp chính sách, nhưng không được làm việc từ chối hoặc chọn từng mục đích khó hơn một cách không công bằng. Không dùng một checkbox “chấp nhận điều khoản” để thay thế các lựa chọn riêng ở trên.

### 3.3. Khả năng tiếp cận (*accessibility*) là một phần của an toàn

Thông tin và hành động phải dùng được với trình đọc màn hình, bàn phím, thiết bị cảm ứng và chế độ phóng to. Mỗi checkbox cần có nhãn rõ; thứ tự focus hợp lý; trạng thái bật/tắt được thông báo bằng văn bản hoặc thuộc tính semantic, không chỉ màu. Popup có thông báo rõ khi lưu thành công/thất bại; không tự đóng khiến người dùng hiểu nhầm lựa chọn đã được lưu.

Viết câu ngắn, từ thông dụng và giải thích thuật ngữ như “dữ liệu phân tích” ngay tại nơi xuất hiện. Bản dịch phải giữ nghĩa của **cho phép**, **từ chối** và **thu hồi**, không biến một lựa chọn chủ động thành câu phủ định kép. Với nhóm người dùng cần hỗ trợ đặc biệt hoặc quyền quyết định được đại diện hợp pháp, cần xác nhận yêu cầu với nhóm pháp lý/sản phẩm trước khi xây dựng luồng riêng.

## 4. Từ lựa chọn trên giao diện đến cơ chế thực thi

Một nút rõ ràng vẫn không đủ nếu backend xử lý sai lựa chọn. Consent cần được biểu diễn như một **quyết định có phạm vi và lịch sử**, được kiểm tra tại nơi tác vụ thực sự diễn ra.

### 4.1. Những trường thông tin tối thiểu cần định nghĩa

| Trường | Ý nghĩa | Nguyên tắc thiết kế |
| --- | --- | --- |
| `subject_id` | Chủ thể có quyết định; nhận từ danh tính đã xác minh | Không tin `user_id` tùy ý do client gửi |
| `purpose_id` | Mục đích xử lý cụ thể như `spending_recommendations` | Tên ổn định; không tái sử dụng ID cho mục đích khác |
| `notice_version` | Phiên bản nội dung đã được trình bày | Lưu bản nội dung tra cứu được; tránh chỉ lưu số phiên bản |
| `decision` | `granted` hoặc `denied` | Chỉ ghi lựa chọn sau một thao tác chủ động |
| `recorded_at` | Thời điểm máy chủ nhận quyết định | Đồng bộ thời gian; không coi thời gian client là nguồn chính |
| `effective_at`, `expires_at` | Thời điểm hiệu lực và hết hạn nếu có | Áp dụng chính sách rõ cho bản consent đã cũ |
| `source` | Màn hình/luồng tiếp nhận đã kiểm soát | Không nhầm với header tự khai từ client |
| `actor_id` (khi phù hợp) | Người hoặc đại diện hợp lệ thực hiện thay đổi | Kiểm tra quyền đại diện; ghi audit tối thiểu |

Không nhất thiết mọi hệ thống đều cần mọi trường ở trên; lựa chọn dữ liệu lưu phải tương ứng nghĩa vụ chứng minh, giải quyết tranh chấp và chính sách bảo quản. Nhưng một Boolean duy nhất không biểu diễn đầy đủ sự khác biệt giữa mục đích, thời điểm và phiên bản thông báo.

### 4.2. Máy trạng thái đề xuất

Xét từng cặp **(chủ thể, mục đích, phiên bản/chính sách áp dụng)**, hệ thống có thể quản lý:

```mermaid
stateDiagram-v2
    [*] --> Unknown
    Unknown --> Granted: Người dùng đồng ý hợp lệ
    Unknown --> Denied: Người dùng từ chối
    Granted --> Revoked: Người dùng thu hồi
    Granted --> Expired: Hết hạn / phạm vi không còn phù hợp
    Denied --> Granted: Đồng ý mới, có hiệu lực
    Revoked --> Granted: Đồng ý lại, có hiệu lực
    Expired --> Granted: Đồng ý lại cho mục đích/phiên bản hợp lệ
    Granted --> Granted: Cập nhật metadata hợp lệ
```

`Unknown` nghĩa là **chưa có bằng chứng đồng ý hợp lệ**, không có nghĩa người dùng đã từ chối một lời đề nghị chưa được hiển thị. Tuy nhiên, với **mục đích tùy chọn yêu cầu consent**, `Unknown`, `Denied`, `Revoked` và `Expired` đều phải được **từ chối thực thi** cho đến khi có quyết định `Granted` hợp lệ.

Để tránh tình trạng `Granted` cũ bị tái sử dụng sau khi thu hồi, cần kiểm tra cả phiên bản quy tắc, mục đích và sự kiện thay đổi gần nhất. Lưu lịch sử sự kiện bất biến khi có yêu cầu audit; chỉ dùng snapshot hiện hành cho kiểm tra hiệu lực sau khi đã bảo đảm thứ tự cập nhật.

### 4.3. Sơ đồ ranh giới tin cậy

```mermaid
flowchart LR
    U[Người dùng] --> UI[Frontend: lời đề nghị và lựa chọn]
    UI -->|API đã xác thực| API[Consent API]
    API -->|Kiểm tra danh tính và schema| STORE[(Kho quyết định)]
    API -->|Outbox / sự kiện thay đổi| BUS[(Event bus)]
    BUS --> WORKER[Worker đồng bộ và thu hồi]
    APP[Dịch vụ sử dụng dữ liệu] -->|Kiểm tra tại điểm thực thi| POLICY[Consent policy service]
    POLICY --> STORE
    APP -->|Chỉ khi được phép| JOB[Phân tích / đối tác]
    WORKER --> JOB
    STORE --> AUDIT[Audit trail giới hạn truy cập]
```

Các ranh giới có rủi ro riêng: frontend có thể bị sửa; API có thể nhận request giả mạo; sự kiện có thể tới trễ hoặc lặp; cache có thể cũ; đối tác có thể không đồng bộ kịp; audit trail có thể chứa dữ liệu riêng tư. Vì vậy, **client chỉ thể hiện ý định**, còn quyết định thực thi phải kiểm tra ở backend và tại dịch vụ thực hiện mục đích xử lý.

## 5. Cơ chế lưu và kiểm tra consent an toàn

### 5.1. Thiết kế API không dựa vào sự tin cậy từ client

Ví dụ hợp đồng API minh họa:

```http
GET /v1/me/consents
Authorization: Bearer <session-token>

POST /v1/me/consents/decisions
Authorization: Bearer <session-token>
Content-Type: application/json
Idempotency-Key: <random-unique-key>

{
  "notice_version": "privacy-v3",
  "decisions": [
    {"purpose_id": "spending_recommendations", "decision": "denied"},
    {"purpose_id": "product_analytics", "decision": "granted"}
  ]
}
```

Token và idempotency key trong ví dụ chỉ là placeholder, không nên in giá trị thực ra log. API phải lấy `subject_id` từ phiên xác thực của máy chủ, kiểm tra CSRF nếu dùng phiên cookie, kiểm tra schema và danh sách `purpose_id` hợp lệ, ràng buộc `notice_version` với nội dung thực tế, chống request trùng và giới hạn tần suất gọi phù hợp.

Nếu mục đích `spending_recommendations` đổi bản chất để bao gồm huấn luyện mô hình của bên thứ ba, không thể âm thầm tận dụng consent cũ chỉ vì tên ID giống nhau. Phải đánh giá lại phạm vi, nội dung thông báo, điều kiện yêu cầu consent mới và đường di chuyển trạng thái.

### 5.2. Kiểm tra trước khi xử lý dữ liệu

Đây là **pseudocode** minh họa cho một mục đích tùy chọn bắt buộc có consent:

```text
function may_process_optional_data(session, purpose_id, resource):
    subject = verify_authenticated_subject(session)
    require_authorized_access(subject, resource)

    policy = load_current_purpose_policy(purpose_id)
    if policy is missing or policy is disabled:
        return DENY

    decision = read_authoritative_consent(subject.id, purpose_id)
    if decision is missing:
        return DENY
    if decision.value != "granted":
        return DENY
    if decision.notice_version not accepted by policy:
        return DENY
    if decision.expired or decision.revoked:
        return DENY

    return ALLOW
```

Điểm kiểm tra phải nằm **trước khi đọc, chia sẻ hoặc xử lý dữ liệu theo mục đích tùy chọn**. Không chỉ kiểm tra tại bước bật công tắc, bởi scheduled job, batch, retry và luồng gọi trực tiếp API có thể bỏ qua UI. Đối với tác vụ dài, kiểm tra lại ở ranh giới xử lý tiếp theo hoặc trước khi chuyển dữ liệu ra ngoài, theo mức rủi ro và độ trễ thu hồi được công bố.

Thiết kế này kết hợp hai điều kiện độc lập:

\[
\text{Được xử lý theo mục đích}
= \text{đủ quyền truy cập tài nguyên}
\land \text{consent hợp lệ cho mục đích}
\]

Đây là **mô hình cho hoạt động yêu cầu consent**, không phải công thức pháp lý chung cho mọi hoạt động xử lý dữ liệu. Những hoạt động dựa trên căn cứ khác phải có chính sách và kiểm soát riêng.

### 5.3. Sự cố và tính nhất quán

| Tình huống | Cách xử lý an toàn |
| --- | --- |
| Mạng lỗi trước khi lưu | UI báo **chưa lưu thành công**, không hiển thị lựa chọn mới như đã có hiệu lực |
| Gửi lại cùng request | Idempotency tránh ghi trùng hoặc phát sự kiện tác động hai lần |
| Một người đổi lựa chọn trên hai thiết bị | Xác định thứ tự bằng revision/version của server; hiển thị trạng thái mới nhất, xử lý conflict rõ |
| Cache consent lỗi hoặc cũ | Với hoạt động tùy chọn cần consent, không coi cache miss là `granted`; đặt TTL và cơ chế vô hiệu hóa phù hợp |
| Consent bị thu hồi trong lúc job chạy | Có cơ chế ngắt/bỏ qua bước tiếp, kiểm tra lại trước khi chia sẻ hoặc thực thi tác vụ mới |
| Event bus chậm hoặc mất sự kiện | Outbox, retry, idempotent consumer, đối soát và báo động độ trễ đồng bộ |
| Một dịch vụ không truy cập được policy service | Mặc định từ chối hoạt động tùy chọn thuộc phạm vi consent; hiển thị trạng thái lỗi minh bạch |
| Thay đổi nội dung thông báo/mục đích | Kiểm tra khả năng áp dụng consent cũ; yêu cầu lựa chọn mới khi phạm vi vượt ngoài quyết định trước |

**Fail-safe** không có nghĩa tự động khóa mọi chức năng của ứng dụng khi kho consent tạm lỗi. Phạm vi từ chối phải gắn với **hoạt động tùy chọn cần consent**; các thao tác thiết yếu có cơ chế và căn cứ xử lý riêng tiếp tục theo chính sách của chúng. Điều đó vừa bảo vệ quyền lựa chọn vừa tránh rủi ro sẵn sàng không cần thiết.

## 6. Thu hồi consent phải có hiệu lực thực tế

Một nút **Tắt cá nhân hóa** chỉ thay đổi trạng thái trên màn hình nhưng không ảnh hưởng đến batch xử lý dữ liệu chạy mỗi đêm là một lỗi kiến trúc.

Luồng thu hồi phù hợp nên:

1. Xác thực người yêu cầu, xác định mục đích cụ thể và cho phép thu hồi trực tiếp trong phần cài đặt.
2. Ghi trạng thái mới tại nguồn dữ liệu có thẩm quyền cùng thời điểm và phiên bản; trả kết quả rõ cho UI.
3. Ngăn các tác vụ **mới** thuộc mục đích đã thu hồi tại các điểm kiểm tra quyền.
4. Phát sự kiện thay đổi có tính bền vững, đồng bộ các bộ đệm/worker/đối tác liên quan và xử lý tác vụ đang đợi theo chính sách.
5. Có khả năng kiểm tra trạng thái thực thi, cảnh báo các nơi đồng bộ chậm hoặc thất bại, và hỗ trợ giải quyết yêu cầu về dữ liệu theo quy định áp dụng.

**Thu hồi consent không tự động đồng nghĩa mọi bản ghi lịch sử phải được xóa ngay lập tức.** Quyết định xóa, ngừng sử dụng, lưu theo nghĩa vụ pháp lý hay xử lý dữ liệu đã tổng hợp phụ thuộc vào loại dữ liệu, căn cứ xử lý, cam kết đưa ra và pháp luật áp dụng. Điều quan trọng là sản phẩm phải nói đúng điều gì sẽ dừng, khi nào có hiệu lực và điều gì còn được lưu vì lý do khác. Không hứa “xóa toàn bộ ngay lập tức” nếu kiến trúc và quy định không cho phép.

### 6.1. Ví dụ lan truyền việc thu hồi

```text
T0  Người dùng tắt "Gợi ý chi tiêu cá nhân hóa".
T1  Consent API ghi revision 18: denied; trả 200 sau khi đã lưu.
T2  Outbox phát ConsentChanged(subject, purpose, revision=18).
T3  Bộ nhớ đệm bị vô hiệu; job mới bị từ chối ở điểm thực thi.
T4  Worker đang chạy kiểm tra revision trước khi xuất dữ liệu.
T5  Hệ thống đối soát xác nhận các consumer bắt kịp revision 18.
```

`revision` giúp xử lý sự kiện đến không đúng thứ tự: consumer không nên ghi đè quyết định `denied` revision 18 bằng sự kiện `granted` revision 17 đến trễ. Không đưa thông tin nhận diện thô của người dùng vào hệ thống event bus nếu có phương án định danh nội bộ ít tiết lộ hơn và được phân quyền tốt hơn.

Nếu đồng bộ đối tác chỉ đạt nhất quán cuối cùng, phải xác định **giới hạn trễ** chấp nhận được, các hoạt động phải chặn tức thời và quy trình khắc phục. Không mô tả việc thu hồi là “đã hoàn tất trên mọi hệ thống” chỉ vì API nhận yêu cầu thành công.

## 7. Consent nhìn từ mô hình đe dọa và secure design

### 7.1. Những đường tấn công dễ bị bỏ sót

| Rủi ro | Ví dụ cụ thể | Kiểm soát đề xuất |
| --- | --- | --- |
| Giả mạo chủ thể | Client sửa `subject_id` để chấp thuận thay người khác | Bind quyết định vào danh tính đã xác thực; xác minh đại diện hợp lệ |
| Vượt qua consent | API nội bộ hoặc scheduled job xử lý dữ liệu dù UI báo từ chối | Policy enforcement tại điểm xử lý; kiểm thử đường đi trực tiếp và job nền |
| Replay và ghi đè trạng thái | Yêu cầu đồng ý cũ đến sau thao tác thu hồi | Revision server-side, idempotency, kiểm tra thứ tự và tính hợp lệ |
| Thao túng trạng thái giao diện | Script thay checkbox, giả thông báo đã lưu | UI chỉ là tín hiệu; backend xác minh policy và lưu quyết định, bảo vệ chống XSS/CSRF phù hợp |
| Quyền truy cập log quá rộng | Nhân viên đọc hàng loạt lịch sử đồng ý và metadata người dùng | RBAC/ABAC, phân quyền theo nhiệm vụ, audit truy cập, giới hạn xuất dữ liệu |
| Đối tác không nhận thu hồi | Worker tiếp tục gửi dữ liệu sau khi người dùng tắt | Contract với đối tác, chặn trước khi gửi, đồng bộ và đối soát |
| Chính sách bị thay đổi âm thầm | Triển khai thêm mục đích mới trong logic cũ | Version hóa danh mục mục đích, review thay đổi, kiểm thử hồi quy |
| Thiếu bằng chứng audit | Không biết người dùng đã nhìn phiên bản thông báo nào | Lưu phiên bản có nội dung đối chiếu, dấu thời gian và nguồn được kiểm soát |

### 7.2. Ánh xạ các nguyên tắc thiết kế an toàn

| Nguyên tắc | Áp dụng cho consent |
| --- | --- |
| **Least privilege — đặc quyền tối thiểu** | Mỗi mục đích chỉ truy cập đúng dữ liệu cần thiết; bộ phận xem log consent chỉ có phạm vi được giao; đối tác không nhận dữ liệu ngoài thỏa thuận |
| **Secure by default — mặc định an toàn** | Mục đích tùy chọn yêu cầu consent mặc định chưa được bật; trạng thái chưa rõ hoặc hết hạn không được coi là đồng ý |
| **Defense in depth — phòng vệ chiều sâu** | Kết hợp UI rõ ràng, API xác thực, policy ở backend, giới hạn quyền truy cập dữ liệu, ghi audit và đối soát batch |
| **Fail-safe error handling — lỗi theo hướng bảo vệ** | Nếu không kiểm chứng được consent, ngừng xử lý mục đích tùy chọn; báo lỗi trung thực và không âm thầm bật lại |
| **Trust boundaries — ranh giới tin cậy** | Không tin giá trị `consent=true` từ browser hay message headers; xác minh danh tính và phạm vi tại server |
| **Attack surface reduction — giảm bề mặt tấn công** | Hạn chế endpoint xuất consent hàng loạt, giảm metadata/PII được thu thập, loại bỏ integration không dùng |
| **Accountability — khả năng giải trình** | Có nguồn quyết định, phiên bản thông báo, lịch sử thay đổi và dấu vết kiểm chứng cập nhật xuyên hệ thống |

### 7.3. Bảo vệ dữ liệu consent

Bản ghi đồng ý bản thân là dữ liệu nhạy cảm về hành vi hoặc lựa chọn của người dùng trong một số bối cảnh. Cần giới hạn số trường, mục đích sử dụng, thời hạn lưu và người được truy cập. Với bằng chứng consent, dùng ID có thể đối soát và lịch sử quyết định được bảo vệ; tránh ghi nguyên địa chỉ IP, toàn bộ user-agent hoặc bản chụp form không cần thiết chỉ vì “để làm bằng chứng”.

Không xem consent là lối tắt để bỏ qua các biện pháp bảo vệ dữ liệu. Khi người dùng đồng ý, hệ thống vẫn cần **mã hóa, kiểm soát truy cập, lưu giữ có hạn, mục đích xử lý rõ và khả năng kiểm tra việc sử dụng**.

## 8. Đo chất lượng consent: không chạy theo tỷ lệ “Đồng ý”

Nếu đội sản phẩm chỉ tối ưu số người nhấn “Cho phép”, giao diện có thể trở nên khó từ chối hoặc gây hiểu nhầm. Chỉ số cần phản ánh cả **sự hiểu biết, quyền kiểm soát và thực thi đúng**.

| Nhóm đo lường | Câu hỏi kiểm chứng | Ví dụ chỉ báo |
| --- | --- | --- |
| **Khả năng hiểu** | Người dùng có diễn đạt đúng dữ liệu/mục đích và hệ quả từ chối không? | Tỷ lệ trả lời đúng câu hỏi sau khi đọc; lỗi hiểu sai phổ biến |
| **Khả năng lựa chọn** | Có tìm được lựa chọn không đồng ý và chọn từng mục đích không? | Thời gian hoàn thành tác vụ; tỷ lệ bỏ cuộc; số lần bấm nhầm |
| **Accessibility** | Có thể dùng bằng bàn phím, trình đọc màn hình, phóng to không? | Kiểm thử focus, label, trạng thái semantic, thông báo lỗi |
| **Tính nhất quán** | Sau khi lưu, UI và backend có cùng trạng thái không? | Tỷ lệ lệch quyết định, lỗi lưu, conflict nhiều thiết bị |
| **Hiệu lực thu hồi** | Tác vụ tùy chọn ngừng đúng hạn sau khi thu hồi không? | Độ trễ vô hiệu cache, số job bị chặn, backlog đồng bộ |
| **Kiểm soát truy cập** | Có lỗ hổng bỏ qua policy hoặc đọc dữ liệu sai chủ thể không? | Kiểm thử API, quyền đọc bản ghi, sự kiện truy cập bất thường |

Đo lường phải bảo vệ quyền riêng tư của chính người tham gia. Không cần thu thập dữ liệu cá nhân chi tiết hoặc ghi lại toàn bộ thao tác để biết màn hình có gây nhầm lẫn hay không; dùng thử nghiệm có phạm vi, dữ liệu tổng hợp và công cụ phù hợp.

## 9. Kiểm thử trước khi phát hành

Tạo ma trận kiểm thử bao gồm trải nghiệm người dùng, API và tác vụ nền:

| Kịch bản | Kết quả cần thấy |
| --- | --- |
| Người dùng mới chưa chọn | Mọi mục đích tùy chọn yêu cầu consent đều ở trạng thái chưa được phép; giao diện không bật sẵn |
| Từ chối một mục đích | Không xử lý dữ liệu theo mục đích đó; chức năng độc lập vẫn chạy |
| Đồng ý mục đích A, từ chối B | A chỉ hoạt động trong phạm vi được mô tả; B không hoạt động |
| Đã đồng ý nhưng chuyển sang tài khoản khác | Quyết định không bị mang nhầm sang chủ thể mới |
| Người dùng thu hồi ngay khi batch bắt đầu | Có cơ chế chặn tác vụ mới và xử lý job đang chạy theo chính sách |
| Offline hoặc lỗi ghi dữ liệu | UI không báo đã lưu khi chưa có xác nhận; backend giữ trạng thái có thẩm quyền |
| Hai thiết bị cập nhật ngược nhau | Version/revision giải quyết xung đột; hiển thị đúng trạng thái cuối |
| Gửi request giả mạo với user ID khác | Backend xác thực và từ chối thay đổi không được ủy quyền |
| Event thay đổi bị lặp hoặc đến trễ | Consumer giữ revision mới nhất, không hồi phục consent cũ |
| Thêm mục đích hoặc thay đổi đáng kể nội dung | Consent cũ không được mở rộng phạm vi ngoài quyết định hợp lệ |
| Dùng bàn phím và screen reader | Nhãn, lựa chọn, lỗi và trạng thái đều có thể hiểu và thao tác |
| Ngắt policy service/cache | Xử lý tùy chọn yêu cầu consent bị chặn đúng phạm vi và phát cảnh báo |

Kiểm thử giao diện nên hỏi người dùng bằng câu mở: “Bạn nghĩ điều gì xảy ra nếu chọn **Không cho phép**?”, “Bạn sẽ vào đâu để tắt lại?”, “Dữ liệu có được gửi cho bên thứ ba không?”. Nếu câu trả lời khác thông điệp thực sự, phải sửa câu chữ hoặc luồng, ngay cả khi hệ thống vẫn ghi nhận click đúng.

## 10. Tình huống thực hành: gợi ý tài chính có tích hợp AI

**Bối cảnh.** Ứng dụng tài chính cho phép xem lịch sử chi tiêu và có tính năng tùy chọn “Gợi ý thông minh”. Nhà phát triển dự kiến gửi danh mục giao dịch đã rút gọn đến một nhà cung cấp AI để tạo gợi ý. Thiết kế ban đầu có một checkbox bật sẵn mang tên “Cải thiện trải nghiệm”, nút **Tiếp tục** đồng thời lưu đồng ý; API chỉ lưu `consent=true` trong profile; một batch hàng đêm gửi dữ liệu không kiểm tra trạng thái nữa.

**Yêu cầu:** sửa đề nghị đồng ý, xác định phạm vi, thiết kế xử lý thu hồi và nêu các kiểm thử quan trọng.

### 10.1. Phân tích lỗi

1. **Thông tin không đủ cụ thể:** “Cải thiện trải nghiệm” không cho biết dữ liệu giao dịch sẽ được gửi đến đối tác AI.
2. **Lựa chọn không chủ động:** checkbox bật sẵn làm mờ ranh giới giữa sử dụng dịch vụ và quyết định tùy chọn.
3. **Không có scope/version:** `true` không cho biết đã đồng ý xử lý gì hoặc xem thông báo nào.
4. **Không có điểm chặn ở batch:** thay đổi trên UI không thể ngăn gửi dữ liệu tự động.
5. **Có nguy cơ mở rộng mục đích:** sau này thêm huấn luyện mô hình, dữ liệu có thể bị sử dụng ngoài mô tả ban đầu.

### 10.2. Đề xuất thiết kế

**Thông điệp chính:**

> **Bật gợi ý chi tiêu bằng AI?**  
> Nếu bạn chọn **Cho phép**, ứng dụng sẽ gửi danh mục và số tiền giao dịch đã được giới hạn thông tin tới nhà cung cấp AI được nêu trong phần chi tiết để tạo gợi ý. Tính năng này là tùy chọn. Bạn vẫn xem được lịch sử giao dịch, báo cáo và thực hiện giao dịch khi không bật. Có thể tắt tại **Cài đặt → Quyền riêng tư → Gợi ý AI**.  
> **[Cho phép gợi ý AI]   [Không cho phép]**

Thông báo cụ thể phải khớp dữ liệu và hợp đồng nhà cung cấp thực tế: loại bỏ hoặc giảm dữ liệu định danh nếu có thể, làm rõ lưu giữ, chia sẻ và khả năng dùng dữ liệu cho mục đích khác. Nếu hệ thống có một mục đích riêng như huấn luyện mô hình, cần đánh giá việc mô tả và xin lựa chọn riêng theo chính sách áp dụng.

**Luồng kỹ thuật:**

- Định nghĩa `purpose_id=ai_spending_recommendations` với `notice_version` rõ ràng.
- Khi frontend lưu lựa chọn, backend xác thực danh tính, kiểm tra mục đích, ghi quyết định và revision; trả trạng thái thực cho UI.
- API tạo gợi ý và batch hàng đêm phải kiểm tra `may_process_optional_data` trước khi đọc/gửi dữ liệu; cache có cơ chế vô hiệu hóa khi thu hồi.
- Khi người dùng tắt, hệ thống chặn job mới, xử lý job đang chờ và đồng bộ trạng thái đến các thành phần liên quan; báo đúng hiệu lực và giới hạn của thao tác thu hồi.
- Ghi audit thay đổi quyết định có giới hạn quyền, không sao chép dữ liệu tài chính vào log consent hoặc sự kiện thu hồi.

**Kiểm chứng:** đăng nhập tài khoản mới thấy tính năng tắt; từ chối vẫn xem báo cáo; bật A và tắt B không lẫn; thu hồi trước lịch batch thì batch không xuất dữ liệu; lỗi kho consent làm batch không tự cho phép; request giả mạo không sửa được consent tài khoản khác; màn hình đọc bằng screen reader và tiếng Việt dễ hiểu.

### 10.3. Câu hỏi tự luyện

Giả sử sau ba tháng, nhà cung cấp AI thông báo sẽ lưu các dữ liệu đầu vào lâu hơn để cải thiện mô hình. Bạn cần xác minh những gì **trước khi** thay đổi luồng xử lý?

Gợi ý: xác định đây có phải mục đích, phạm vi hoặc bên nhận dữ liệu đã thay đổi; đánh giá căn cứ và nghĩa vụ cần thiết; cập nhật nội dung thông báo/phiên bản, quan hệ với consent đã lưu, kiểm soát tác vụ cũ và việc truyền tới đối tác. Không mặc định rằng mọi người dùng đã bật “Gợi ý AI” trước đây đều đồng ý với điều kiện mới.

## 11. Checklist thiết kế consent trước khi đưa vào production

- [ ] Mục đích và dữ liệu xử lý được viết bằng ngôn ngữ cụ thể, khớp hành vi thực tế.
- [ ] Đã phân biệt hoạt động tùy chọn cần consent với hoạt động có căn cứ xử lý khác.
- [ ] Người dùng có thể cho phép, từ chối, chọn riêng và thu hồi thuận tiện; không có checkbox bật sẵn hoặc dark pattern.
- [ ] Có thông báo về bên nhận dữ liệu, hậu quả của việc từ chối, hiệu lực thay đổi và cách đọc thông tin chi tiết.
- [ ] Giao diện dùng được với bàn phím, screen reader, phóng to và bản dịch phù hợp.
- [ ] Quyết định lưu theo chủ thể đã xác thực, purpose, phiên bản thông báo, trạng thái và thời điểm.
- [ ] API, scheduled job và đối tác đều có điểm kiểm tra quyền/consent ở vị trí xử lý thực sự.
- [ ] Trạng thái chưa có, hết hạn, bị từ chối hoặc không kiểm tra được không tự được coi là đã đồng ý.
- [ ] Thu hồi có tác dụng với cache, hàng đợi, batch và luồng chia sẻ; có kiểm soát trễ và đối soát.
- [ ] Bản ghi consent và audit được bảo vệ theo đặc quyền tối thiểu, giới hạn lưu và tránh sao chép dữ liệu nhạy cảm.
- [ ] Đã kiểm thử hai thiết bị, mạng lỗi, replay, giả mạo request, thay đổi mục đích và giao diện hỗ trợ tiếp cận.
- [ ] Nhóm sản phẩm, kỹ thuật, bảo mật và quyền riêng tư thống nhất phạm vi cũng như tiêu chí chấp nhận.

## Kết luận

**Consent dễ hiểu** tạo điều kiện để người dùng đưa ra lựa chọn sáng suốt và giữ quyền kiểm soát theo thời gian. Phần giao diện phải mô tả đúng dữ liệu, mục đích, hệ quả và cách thu hồi; phần kiến trúc phải thực thi lựa chọn đó tại các điểm xử lý thực tế, kể cả khi xảy ra lỗi hoặc thay đổi trên nhiều thiết bị. Kết hợp cách viết rõ ràng với kiểm soát backend, phân quyền tối thiểu, mặc định an toàn và audit đủ dùng giúp biến consent từ một cú nhấp chuột thành một cam kết có thể kiểm chứng.
