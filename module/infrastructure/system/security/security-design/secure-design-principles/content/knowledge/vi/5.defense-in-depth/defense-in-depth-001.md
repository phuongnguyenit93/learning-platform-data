# Defense in depth là gì?

## 1. Khái niệm phòng vệ chiều sâu

**Defense in depth (phòng vệ chiều sâu)** là nguyên tắc thiết kế bảo mật sử dụng **nhiều lớp kiểm soát bổ sung cho nhau** để bảo vệ tài sản quan trọng. Khi một lớp bị vượt qua, cấu hình sai hoặc tạm thời không hoạt động, những lớp khác vẫn có cơ hội **ngăn chặn, hạn chế tác động, phát hiện và hỗ trợ phục hồi**.

Trong thiết kế hệ thống an toàn, không thể đặt toàn bộ sự tin cậy vào một hàng rào duy nhất như tường lửa, API Gateway, xác thực người dùng hoặc mã hóa cơ sở dữ liệu. Một người dùng hợp lệ vẫn có thể gửi yêu cầu sai quyền; một token có thể bị đánh cắp; một thư viện có thể có lỗ hổng; một tài khoản dịch vụ có thể bị cấp quá nhiều quyền. Phòng vệ chiều sâu yêu cầu kiến trúc vẫn có cơ chế kiểm soát rủi ro khi các tình huống này xảy ra.

Ví dụ, một API lưu dữ liệu học viên cần kết hợp:

- **Xác thực:** biết danh tính của chủ thể gửi yêu cầu.
- **Phân quyền tại API:** kiểm tra chủ thể có quyền với *hồ sơ cụ thể* hay không.
- **Giới hạn quyền tại database:** tài khoản dịch vụ chỉ được thực hiện các thao tác cần thiết; có thể có kiểm soát theo hàng/tenant nếu phù hợp.
- **Bảo vệ dữ liệu:** TLS khi truyền, mã hóa khi lưu, kho backup private và quyền giải mã được giới hạn.
- **Giám sát, phản ứng và phục hồi:** phát hiện truy cập bất thường, thu hồi phiên hoặc khóa, điều tra log và khôi phục dữ liệu khi cần.

Các lớp này bảo vệ trước **những cách thất bại khác nhau**. Nếu API vô tình trả sai đối tượng nhưng database vẫn có quyền đọc rộng, mã hóa đĩa không cứu được dữ liệu đó; vì vậy cần chọn lớp có khả năng thực sự ngăn hoặc hạn chế kịch bản đe dọa đang xét.

### 1.1. Điều phòng vệ chiều sâu cố gắng đạt được

| Mục tiêu | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Ngăn chặn (prevent)** | Có thể chặn hành vi sai trước khi gây tác động không? | Phân quyền theo đối tượng, mặc định từ chối, kiểm tra tính hợp lệ của yêu cầu. |
| **Giới hạn tác động (contain)** | Nếu một thành phần bị chiếm quyền, phạm vi thiệt hại là bao nhiêu? | IAM tối thiểu, phân đoạn mạng, tách tenant và tài khoản dịch vụ. |
| **Phát hiện (detect)** | Khi hành vi bất thường xảy ra, ai biết và bằng chứng ở đâu? | Audit log, cảnh báo truy cập chéo phạm vi, giám sát quyền và lưu lượng. |
| **Ứng phó (respond)** | Có thể vô hiệu hóa đường tấn công và hạn chế lan rộng không? | Thu hồi token, vô hiệu hóa credential, cô lập workload. |
| **Phục hồi (recover)** | Có khôi phục chức năng và tính toàn vẹn dữ liệu sau sự cố không? | Backup được bảo vệ, diễn tập restore, quy trình khôi phục trạng thái nghiệp vụ. |

**Phòng vệ chiều sâu không có nghĩa là không thể bị tấn công.** Nó làm giảm xác suất hoặc phạm vi thành công của một chuỗi tấn công, đồng thời tạo cơ hội phát hiện và phục hồi. Mỗi lớp cần có một trách nhiệm cụ thể và bằng chứng rằng nó hoạt động.

## 2. Vì sao một lớp bảo vệ là chưa đủ?

Giả sử một ứng dụng triển khai HTTPS và yêu cầu đăng nhập. Hai biện pháp này có ích nhưng không đảm bảo người dùng A chỉ đọc dữ liệu của A:

- **HTTPS** bảo vệ kênh truyền, không xác định quyền đọc từng bản ghi.
- **Đăng nhập thành công** chứng minh danh tính, không chứng minh quyền với một đối tượng.
- **Ẩn nút tải báo cáo trên giao diện** không ngăn người dùng gọi API trực tiếp.
- **Mã hóa database khi lưu** không ngăn API có quyền giải mã trả nhầm dữ liệu.

Nếu API `GET /students/{student_id}/results` chỉ kiểm tra người gọi có token hợp lệ mà không kiểm tra `student_id`, việc thay ID có thể làm lộ điểm của người khác. Đây là một ví dụ **Broken Object Level Authorization (BOLA/IDOR)**. Đặt thêm tường lửa không sửa được lỗi kiểm tra quyền ở lớp nghiệp vụ.

Phòng vệ chiều sâu dẫn đến hai câu hỏi bắt buộc khi review thiết kế:

1. **Nếu lớp X bị lỗi hoặc bị vượt qua, còn lớp nào có thể bảo vệ tài sản trước cùng tình huống không?**
2. **Các lớp đó có thực sự độc lập về quyền, cấu hình và kiểu thất bại không?**

Hai cơ chế dùng chung một quyết định sai có thể cùng thất bại. Chẳng hạn, Gateway và API cùng tin nguyên giá trị `tenant_id` do client gửi thì “kiểm tra hai lần” vẫn không có ý nghĩa phân tách trách nhiệm. Lớp API phải dựa trên danh tính được xác minh và chính sách truy cập đối tượng, thay vì lặp lại một giả định không tin cậy.

## 3. Hình dung các lớp phòng vệ trong một kiến trúc

Ví dụ một nền tảng học tập đa tenant gồm người học, dịch vụ nghiệp vụ, cơ sở dữ liệu và kho tài liệu:

```mermaid
flowchart LR
    U["Người dùng / Internet"]
    subgraph L1["Lớp biên"]
        G["Gateway / TLS / giới hạn lưu lượng"]
    end
    subgraph L2["Lớp định danh và ứng dụng"]
        A["API: xác thực, kiểm tra quyền đối tượng"]
    end
    subgraph L3["Lớp dịch vụ nội bộ"]
        W["Workload identity / phân đoạn mạng"]
    end
    subgraph L4["Lớp dữ liệu"]
        D[("DB: quyền tối thiểu")]
        O[("Object storage: private")]
    end
    subgraph L5["Lớp quan sát và phục hồi"]
        M["Audit / cảnh báo"]
        B[("Backup / restore")]
    end
    U --> G
    G --> A
    A --> W
    W --> D
    W --> O
    G -.-> M
    A -.-> M
    W -.-> M
    D -.-> B
    O -.-> B
```

Sơ đồ chỉ minh họa các vị trí kiểm soát. Trong thực tế, một request có thể đi thẳng từ API đến database hoặc qua một số service khác; **mỗi ranh giới tin cậy (trust boundary)** trên đường đi đều cần đánh giá. Một đường mũi tên không có nghĩa dữ liệu hoặc quyền của bên gọi tự động được tin cậy.

### 3.1. Các lớp bảo vệ điển hình và trách nhiệm của chúng

| Lớp / phạm vi | Kiểm soát thường gặp | Ngăn/hạn chế điều gì? | Không thay thế được điều gì? |
| --- | --- | --- | --- |
| **Con người và quy trình** | Phê duyệt thay đổi, MFA cho tài khoản nhạy cảm, huấn luyện và quản trị truy cập | Lạm dụng đặc quyền, cấp quyền nhầm, thay đổi không kiểm soát | Kiểm tra quyền nghiệp vụ trong mỗi API |
| **Biên Internet** | TLS, giới hạn lưu lượng, lọc yêu cầu theo rủi ro, kiểm soát tuyến | Nghe lén, yêu cầu bất thường, một số dạng lạm dụng tự động | Phân quyền theo tài nguyên, bảo vệ nội bộ nếu biên bị vượt qua |
| **Danh tính và phiên** | Xác thực, MFA theo rủi ro, xác minh token, giới hạn scope và phiên | Giả mạo chủ thể, dùng phiên/token sai điều kiện | Phân quyền đọc/sửa từng đối tượng cụ thể |
| **Ứng dụng và API** | Validation, kiểm tra quyền đối tượng, chính sách trạng thái nghiệp vụ, xử lý lỗi an toàn | Truy cập trái quyền, sửa dữ liệu, lạm dụng chức năng | Quyền tối thiểu của OS, database hoặc CI/CD |
| **Mạng và kết nối dịch vụ** | Segmentation, ingress/egress policy, mTLS khi phù hợp | Di chuyển ngang, gọi dịch vụ trái phép, nghe lén lưu lượng | Quy tắc kinh doanh bên trong dịch vụ |
| **Runtime và hệ điều hành** | Chạy không root, bỏ capability, sandbox, cập nhật bản vá, bảo vệ secret | Leo thang đặc quyền hoặc mở rộng tác động khi tiến trình bị xâm nhập | Phân quyền người dùng đối với dữ liệu ứng dụng |
| **Dữ liệu và khóa** | Quyền database, mã hóa, quản lý khóa, phân tách tenant, kho lưu private | Lộ dữ liệu qua quyền quá rộng, snapshot, backup, object public | API trả dữ liệu sai khi nó đang có quyền đọc hợp lệ |
| **Vận hành và cung ứng phần mềm** | Quyền CI/CD tối thiểu, kiểm soát artifact, kiểm tra cấu hình, logging và ứng phó | Thay đổi trái phép, phần mềm độc hại, cấu hình bị lệch | Bảo đảm mọi kiểm soát ứng dụng đều đúng |
| **Khôi phục** | Backup tách biệt, kiểm thử restore, quy trình xử lý sự cố | Mất dữ liệu kéo dài, gián đoạn sau phá hoại | Ngăn rò rỉ thông tin đã xảy ra |

Không nhất thiết mọi hệ thống đều cần đủ mọi công nghệ trong bảng. Tập kiểm soát cần được chọn theo **rủi ro, độ nhạy dữ liệu, đặc quyền, đường tấn công và yêu cầu vận hành**.

## 4. Phân loại lớp phòng vệ theo chức năng

Đặt các lớp theo vị trí kiến trúc giúp nhìn thấy đường đi; đặt theo **chức năng** giúp thấy lỗ hổng trong năng lực bảo vệ.

| Loại kiểm soát | Hành vi chính | Ví dụ | Cách xác minh |
| --- | --- | --- | --- |
| **Phòng ngừa** | Chặn hoặc làm khó hành vi sai trước khi tác động xảy ra | Kiểm tra quyền, cấu hình `deny` mặc định, giới hạn mạng, mã hóa dữ liệu | Thử truy cập trái quyền, kiểm tra rule thực thi |
| **Phát hiện** | Nhận biết dấu hiệu hoặc sự kiện đã xảy ra | Log thao tác nhạy cảm, cảnh báo đăng nhập lạ, theo dõi thay đổi IAM | Sinh sự kiện thử và quan sát hệ thống cảnh báo |
| **Hạn chế/kiềm chế** | Giảm phạm vi lan rộng khi một thành phần đã bị xâm nhập | Tách môi trường, tài khoản dịch vụ riêng, network policy, quota | Giả lập workload bị chiếm quyền và thử truy cập ngoài phạm vi |
| **Ứng phó** | Chặn tiếp diễn và bảo tồn bằng chứng | Thu hồi token, vô hiệu hóa khóa, cô lập thành phần, điều tra | Diễn tập sự cố và kiểm tra quyền thực hiện thao tác ứng phó |
| **Phục hồi** | Khôi phục dịch vụ và dữ liệu về trạng thái được xác minh | Backup bất biến khi phù hợp, khôi phục độc lập, kế hoạch RTO/RPO | Diễn tập restore và kiểm chứng toàn vẹn |

Một kiểm soát có thể phục vụ nhiều chức năng nhưng **không có nghĩa là hoàn chỉnh**. Rate limit giúp giảm một số kiểu lạm dụng nhưng không phải cơ chế ngăn mọi DoS. Audit log có thể phục vụ điều tra, nhưng nếu không có cảnh báo hoặc người xử lý thì sự cố có thể không được phát hiện đúng lúc.

### 4.1. Phòng vệ chiều sâu so với nhiều bản sao của cùng một kiểm soát

**Đa lớp** không đơn giản là cài hai công cụ có cùng tính năng. Hãy xét ba trường hợp:

- Cài hai bộ lọc ở cùng Gateway, cả hai dựa trên một quy tắc sai: khả năng chống lạm dụng có thể không tăng đáng kể.
- Bắt buộc TLS ở client → Gateway và Gateway → backend: hai chặng được bảo vệ trước nguy cơ nghe lén tại hai miền mạng; vẫn cần xác thực và phân quyền ở backend.
- Kiểm tra quyền ở API **và** giới hạn quyền của service account ở database: hai lớp có thể hạn chế các kiểu lỗi khác nhau; nếu API bị lạm dụng, tài khoản DB vẫn không nên có quyền quản trị toàn bộ.

Khi nói lớp **độc lập**, cần xét ít nhất: nó có cùng nguồn dữ liệu không tin cậy, cùng cấu hình, cùng credential hoặc cùng người quản trị không? Có cùng điểm yếu có thể làm cả hai thất bại không? Không phải mọi kiểm soát đều hoàn toàn độc lập, nhưng các phụ thuộc chung cần được ghi rõ trong đánh giá rủi ro.

## 5. Kết nối phòng vệ chiều sâu với các nguyên tắc thiết kế an toàn khác

Defense in depth hoạt động hiệu quả khi kết hợp những nguyên tắc cốt lõi:

### 5.1. Least privilege: giới hạn quyền nếu một lớp bị vượt qua

Một `Notification Worker` chỉ cần đọc queue thông báo và gọi nhà cung cấp email thì không cần mặc định quyền đọc bảng điểm, truy cập tài khoản quản trị hoặc xoá backup. Nếu worker bị khai thác, tài khoản dịch vụ chỉ có quyền tối thiểu sẽ giảm phạm vi tài sản bị ảnh hưởng.

Đặc quyền tối thiểu phải áp dụng cho cả **người dùng, ứng dụng, service account, CI/CD, secret và thao tác quản trị**. Phân quyền danh tính ở Gateway không thay thế giới hạn quyền của workload hay database.

### 5.2. Secure defaults: điểm xuất phát an toàn

Tài khoản mới, endpoint mới, bucket mới và workload mới nên bắt đầu ở trạng thái **private/deny by default**, chỉ mở các hành vi cần cho chức năng được phê duyệt. Đây là nền tảng để các lớp có hiệu lực ngay khi triển khai, trước khi xảy ra thao tác cấu hình thủ công.

### 5.3. Fail securely: lỗi một lớp không được trở thành đường bỏ qua

Nếu dịch vụ xác thực không thể quyết định quyền do timeout, API nhạy cảm phải từ chối hoặc báo lỗi có kiểm soát; không tự chuyển sang `allow`. Nếu TLS handshake thất bại, client không tự chuyển sang plaintext. Nếu KMS không khả dụng, chương trình không dùng khóa hardcode dự phòng rồi tiếp tục xử lý dữ liệu thật.

### 5.4. Complete mediation: kiểm tra tại mọi đường truy cập

Không chỉ `GET /reports/{id}` mà cả export, batch job, GraphQL resolver, cache, đường quản trị và webhook đều có thể truy cập cùng một dữ liệu. Phòng vệ chiều sâu thất bại nếu đường phụ bỏ qua kiểm soát quan trọng.

### 5.5. Giảm bề mặt tấn công

Tắt endpoint thử nghiệm, giới hạn cổng, xóa credential không dùng, không cấp IAM wildcard và chỉ xuất bản API cần thiết giúp **ít đường bị tấn công hơn**. Đây thường là biện pháp giảm rủi ro rẻ và rõ ràng hơn việc bổ sung nhiều công cụ phát hiện lên một hệ thống vốn mở quá rộng.

### 5.6. Trust boundary: nơi trách nhiệm kiểm tra thay đổi

Một yêu cầu từ trình duyệt sang Gateway, từ Gateway sang service, từ service sang database hoặc sang đối tác đều có giả định tin cậy mới. Dữ liệu nội bộ cũng có thể bị giả mạo hoặc bị gửi lại. Mọi ranh giới cần xác định: **ai gửi, ai nhận, quyền nào được yêu cầu, dữ liệu nào được tin, và kiểm soát nào xác minh lại**.

## 6. Tình huống minh họa: bảo vệ bảng điểm học viên

Một nền tảng đa tenant có `Learning API` cung cấp điểm số qua endpoint `GET /grades/{grade_id}`. Người dùng phải đăng nhập nhưng có thể thay `grade_id` trong URL. Cơ sở dữ liệu dùng một tài khoản đọc/ghi cho toàn bộ tenant; dữ liệu đang được mã hóa ở mức volume.

**Kịch bản đe dọa:** người dùng A đã đăng nhập cố xem điểm của người dùng B. Nếu ứng dụng chỉ kiểm tra token hợp lệ, A có thể đọc nhầm dữ liệu của B, dù hệ thống dùng HTTPS và mã hóa volume.

Cách phân lớp phù hợp:

| Lớp | Trách nhiệm cụ thể | Nếu lớp này thất bại? |
| --- | --- | --- |
| **Định danh** | Xác minh token, issuer, audience, thời hạn, phiên/role phù hợp | Chưa đủ để phân biệt điểm của A và B; cần lớp phân quyền đối tượng |
| **Learning API** | Kiểm tra A có quyền xem *bản ghi điểm cụ thể* và tenant phù hợp | Cần hạn chế truy vấn/credential phía dữ liệu, phát hiện thao tác bất thường |
| **Cơ sở dữ liệu** | Giới hạn thao tác, schema/view và tenant khi kiến trúc hỗ trợ; không dùng tài khoản admin | Hạn chế bán kính ảnh hưởng của tài khoản dịch vụ |
| **Kho lưu và backup** | Mã hóa, private, quyền tối thiểu, kiểm soát truy cập bản sao | Giảm khả năng lộ qua snapshot hoặc bản sao không liên quan tới API |
| **Quan sát** | Audit truy cập nhạy cảm và phát hiện truy vấn chéo phạm vi bất thường | Hỗ trợ phát hiện/điều tra, nhưng không thay cơ chế chặn |
| **Ứng phó** | Thu hồi phiên/khóa, hạn chế tài khoản, khắc phục rule và đánh giá dữ liệu lộ | Giảm tác động tiếp theo và phục vụ phục hồi |

### 6.1. Xử lý yêu cầu ở API

Một luồng xử lý **pseudocode**:

```python
def get_grade(request, grade_id):
    actor = verify_identity(request)
    if actor is None:
        raise Unauthorized()

    # tenant_id phải đến từ ngữ cảnh danh tính đã xác minh.
    grade = grades.find_one(
        id=grade_id,
        tenant_id=actor.active_tenant_id,
    )
    if grade is None:
        raise NotFound()

    decision = policy.can_read_grade(actor, grade)
    if decision is not True:
        # DENY, UNKNOWN và lỗi kiểm tra quyền đều không cho đọc.
        raise Forbidden()

    audit.record_access(actor, "grade.read", grade.id, "allowed")
    return serialize_visible_fields(actor, grade)
```

Đây là ví dụ diễn giải ý tưởng, không phải mã có thể đưa thẳng vào production. Cần triển khai xử lý lỗi, log an toàn, tránh tiết lộ sự tồn tại của tài nguyên qua phản hồi, kiểm tra các đường truy cập khác, và xác minh mọi giá trị tenant/quyền từ nguồn đáng tin. Nếu yêu cầu kiểm soát dữ liệu cao, có thể dùng cơ chế kiểm tra phạm vi ở database như row-level security theo thiết kế được thẩm định; điều này **bổ sung**, không miễn kiểm tra quyền nghiệp vụ ở API.

### 6.2. Kiểm chứng bằng cả ca hợp lệ và trái quyền

| Ca thử | Kết quả mong đợi |
| --- | --- |
| A xem bản ghi điểm được phân quyền của A | Thành công; trả đúng các trường cho phép. |
| A xem `grade_id` thuộc B cùng tenant nhưng không có quyền | Từ chối; không tiết lộ dữ liệu B. |
| A xem bản ghi thuộc tenant khác | Từ chối, kể cả khi biết ID. |
| Token hết hạn, sửa chữ ký hoặc không đúng audience | Không được xác thực; không truy vấn/trả dữ liệu nhạy cảm. |
| Dịch vụ phân quyền không phản hồi | Không chuyển sang cho phép; lỗi được ghi nhận phù hợp. |
| Tài khoản DB của API thử xóa bảng hoặc đọc schema không cần thiết | Bị chặn theo quyền được cấp. |
| Tài khoản khác cố đọc backup của bảng điểm | Bị chặn ở lớp lưu trữ và quyền quản lý khóa theo chính sách. |
| Hành vi đọc bất thường diễn ra liên tục | Có sự kiện giám sát/cảnh báo được kiểm chứng và quy trình xử lý. |

Bằng chứng mạnh nhất không phải chỉ có sơ đồ “sáu lớp”, mà là **biết mỗi lớp ngăn kiểu thất bại nào và thử nghiệm được rằng đường tấn công vẫn bị chặn hoặc giới hạn khi một lớp đơn lẻ không đủ**.

## 7. Tình huống thứ hai: worker bị chiếm quyền

Giả sử một dịch vụ nhận file bài nộp gọi worker để chuyển đổi định dạng và lưu kết quả. Worker dùng thư viện xử lý tệp của bên thứ ba, có quyền đọc file đầu vào, ghi file kết quả và gọi một vài API nội bộ.

Nếu thư viện có lỗ hổng và kẻ tấn công điều khiển tiến trình worker, các lớp nên hoạt động như sau:

1. **Trước khi xử lý:** kiểm tra loại/kích thước đầu vào, hạn chế đường gọi upload và quét tệp theo rủi ro; lớp này giảm nguy cơ nhưng không bảo đảm mọi file độc hại bị chặn.
2. **Trong runtime:** chạy worker bằng user không đặc quyền, không gắn socket quản trị, giới hạn filesystem và capability cần thiết.
3. **Ở mạng:** worker chỉ được kết nối đến storage và dịch vụ phục vụ tác vụ, không tự đi tới toàn bộ mạng nội bộ.
4. **Ở quyền dịch vụ:** credential riêng có quyền đọc nguồn được chỉ định và ghi kết quả vào khu vực đích; không có quyền xóa backup hoặc thay đổi IAM.
5. **Ở dữ liệu:** tách vùng lưu của các tenant và kiểm tra quyền tại dịch vụ cấp phát URL hoặc metadata.
6. **Ở quan sát/ứng phó:** phát hiện lưu lượng ra ngoài bất thường, cô lập workload, thu hồi secret và điều tra dữ liệu có thể đã bị đọc.

**Giới hạn thực tế:** nếu worker hợp lệ có quyền đọc các file trong một phạm vi lớn, kẻ tấn công điều khiển worker có thể khai thác chính quyền hợp lệ đó. Vì thế cần giảm phạm vi của từng job, thời hạn credential và lượng dữ liệu được tiếp cận cùng lúc. Thêm một bộ quét tệp ở đầu vào không thể bù cho đặc quyền quá rộng của worker.

## 8. Thiết kế các lớp phòng vệ từ mô hình đe dọa

Không bắt đầu bằng câu hỏi “nên mua thêm công cụ gì?”, mà bắt đầu bằng **tài sản, kịch bản và điều kiện cần bảo vệ**.

### Bước 1. Xác định tài sản và hậu quả

Ghi rõ dữ liệu, giao dịch, chức năng hoặc quyền quản trị nào có giá trị; phân loại độ nhạy và tác động nếu bị đọc, thay đổi, xóa, thao túng hoặc làm gián đoạn. Ví dụ: điểm số, thông tin thanh toán, khóa ký, dữ liệu tenant và khả năng khôi phục bài nộp.

### Bước 2. Vẽ luồng dữ liệu và trust boundary

Liệt kê điểm vào/ra, danh tính và credential của mỗi thành phần, đường gọi dịch vụ, queue, webhook, DB, object storage, log, backup và CI/CD. Đánh dấu điểm tin cậy thay đổi. Phải xét cả đường **vận hành và xử lý nền**, không chỉ request từ trình duyệt.

### Bước 3. Xây dựng kịch bản đe dọa cụ thể

Ví dụ:

- Người dùng đoán ID và truy cập tài nguyên ngoài quyền.
- Một access token hợp lệ bị đánh cắp rồi dùng để xuất dữ liệu hàng loạt.
- Service account của worker bị lộ và cố di chuyển ngang sang database khác.
- Admin hoặc pipeline triển khai nhầm cấu hình bucket public.
- Ransomware hoặc lỗi thao tác làm xóa dữ liệu và bản backup.

Có thể dùng STRIDE (giả mạo, sửa đổi, chối bỏ, lộ thông tin, từ chối dịch vụ, leo thang quyền) để gợi mở kịch bản; cần bổ sung bối cảnh nghiệp vụ và mức độ ưu tiên thực tế.

### Bước 4. Đặt security objective có thể kiểm chứng

Viết điều kiện bảo vệ thay vì chỉ nêu công nghệ. Ví dụ:

> `OBJ-GRADE-01`: Mọi thao tác đọc hoặc xuất điểm phải giới hạn theo người dùng, quyền cụ thể và tenant được xác minh; không có đường truy cập công khai hoặc đường xử lý nền bỏ qua chính sách; việc sai quyền phải bị từ chối và để lại bằng chứng phù hợp.

Mục tiêu liên quan có thể là “nếu worker bị chiếm quyền, tài khoản của worker không thể đọc bảng điểm ngoài phạm vi hoặc thay đổi quyền triển khai”. Một mục tiêu rộng cần tách thành các yêu cầu rõ ràng cho từng thành phần.

### Bước 5. Chọn lớp bổ sung và phân biệt kiểu thất bại

Ánh xạ một kịch bản vào các lớp **trước, tại và sau điểm khai thác**:

| Câu hỏi | Ví dụ câu trả lời |
| --- | --- |
| Điều gì ngăn hành vi ngay tại đường vào? | Kiểm tra phiên và quyền trên đối tượng ở API. |
| Nếu ứng dụng có lỗ hổng, còn giới hạn nào? | DB role tối thiểu, chính sách theo tenant, mạng giới hạn. |
| Nếu tài khoản dịch vụ bị lộ, phạm vi thiệt hại? | Credential riêng theo workload, scope và thời hạn phù hợp. |
| Nếu tấn công đã xảy ra, làm sao nhận biết? | Audit không chứa secret, cảnh báo thao tác hàng loạt. |
| Khi phát hiện, làm sao cô lập/thu hồi? | Có quyền vận hành vô hiệu hóa token và tách workload. |
| Nếu dữ liệu bị sửa hoặc xóa, phục hồi ra sao? | Bản sao có bảo vệ và restore đã diễn tập. |

Nếu mọi lớp đều gọi chung một service phân quyền, cũng cần xem xét trường hợp service đó cấu hình sai hoặc không sẵn sàng. Mục tiêu không phải làm mọi lớp hoạt động độc lập hoàn toàn, mà là **biết rõ các điểm phụ thuộc chung và không tạo thêm đường mặc định cho phép khi chúng lỗi**.

### Bước 6. Gắn owner, tiêu chí chấp nhận và bằng chứng

Một lớp phòng vệ chỉ được coi là có hiệu lực khi có người chịu trách nhiệm và cách kiểm tra. Có thể dùng mẫu ngắn:

```text
Asset / Threat scenario:
Security objective:
Trust boundary:
Control 1: mục tiêu, vị trí, chủ sở hữu
Control 2: mục tiêu, vị trí, chủ sở hữu
Control 3: phát hiện, ứng phó hoặc phục hồi
Điểm phụ thuộc chung / giả định:
Positive test:
Negative / failure test:
Bằng chứng và ngày kiểm tra:
Rủi ro còn lại / người chấp nhận:
```

Đưa kiểm tra cấu hình vào CI/CD hoặc IaC khi phù hợp, kiểm thử phân quyền và xử lý lỗi ở API, thử nghiệm quyền IAM/database và diễn tập ứng phó/khôi phục. Kịch bản thay đổi khi thêm endpoint, tenant, microservice, đối tác hoặc quyền mới phải dẫn đến cập nhật đánh giá.

## 9. Những hiểu lầm và sai lầm thường gặp

### “Cứ thêm càng nhiều công cụ càng an toàn”

Nhiều lớp có thể tăng chi phí, độ phức tạp, độ trễ và gánh nặng vận hành. Các lớp không có mục tiêu rõ ràng có thể chồng chéo, tạo cảnh báo nhiễu hoặc cấu hình mâu thuẫn. Ưu tiên **kiểm soát có tác dụng với kịch bản thật** và bằng chứng kiểm chứng thay vì đếm số công cụ.

### “Có WAF và tường lửa là đủ”

WAF không hiểu đầy đủ quyền nghiệp vụ của người dùng và không thể bảo đảm ngăn mọi khai thác. Endpoint `/grades/other-user-id` có thể là HTTP request hoàn toàn bình thường về mặt cú pháp. Phân quyền đối tượng phải nằm ở nơi có đủ ngữ cảnh nghiệp vụ.

### “Mã hóa dữ liệu tức là đã bảo vệ quyền truy cập”

TLS và mã hóa ổ đĩa bảo vệ các kiểu rủi ro cụ thể. Nếu API hoặc service account được quyền đọc dữ liệu rõ mà hoạt động sai, mã hóa không ngăn được việc trả dữ liệu trái quyền. Cần kiểm tra truy cập, giới hạn quyền và kiểm soát đường xuất dữ liệu.

### “Mạng nội bộ luôn đáng tin”

Workload bị chiếm quyền, credential bị lộ hoặc chính sách mạng sai có thể làm các dịch vụ nội bộ trở thành đường tấn công. Cần xác minh danh tính dịch vụ, hạn chế quyền kết nối và phân quyền tại tài nguyên được gọi.

### “Kiểm tra hai lần là hai lớp độc lập”

Hai service cùng tin claim `is_admin=true` do client tự gửi có cùng lỗi tin cậy. Mỗi lớp phải có điều kiện quyết định dựa trên dữ liệu đã xác minh và trách nhiệm của nó; nếu chia sẻ một nguồn chính sách, phải đánh giá rủi ro phụ thuộc chung.

### “Chỉ cần ngăn chặn; không cần chuẩn bị khi bị xâm nhập”

Mọi lớp phòng ngừa đều có giới hạn. Thiếu log, quy trình thu hồi credential, backup và diễn tập restore khiến một lỗi nhỏ có thể trở thành sự cố kéo dài. Phòng vệ chiều sâu cần năng lực **phát hiện, ứng phó và khôi phục**.

### “Đã có nhiều lớp thì không cần vá lỗi”

Kiểm soát bù trừ chỉ giảm một phần rủi ro; không mặc nhiên thay thế việc sửa lỗi nguồn, cập nhật thư viện, giảm bề mặt tấn công hoặc xử lý nguyên nhân gốc. Rủi ro còn lại cần được ghi nhận và đánh giá.

## 10. Đánh giá hiệu quả và cân đối chi phí

Phòng vệ chiều sâu hữu ích khi có thể trả lời **chúng ta còn an toàn đến mức nào nếu một lớp bị lỗi?** Các câu hỏi rà soát:

| Tiêu chí | Cách đánh giá |
| --- | --- |
| **Độ bao phủ kịch bản** | Mỗi kịch bản ưu tiên cao có lớp ngăn/hạn chế và phương án phát hiện/ứng phó phù hợp? |
| **Tính độc lập tương đối** | Các lớp có dùng cùng credential, cùng giả định, cùng nguồn dữ liệu hoặc cùng cấu hình dễ sai không? |
| **Khả năng thất bại an toàn** | Lỗi policy engine, KMS, TLS, mạng hay log có tạo đường truy cập trái quyền không? |
| **Bán kính ảnh hưởng** | Tài khoản hoặc container bị chiếm quyền có thể đọc/sửa những gì ngoài nhiệm vụ? |
| **Khả năng phát hiện** | Có bằng chứng để điều tra và cảnh báo được kiểm tra? Có người chịu trách nhiệm phản ứng? |
| **Khả năng phục hồi** | Backup khôi phục được, không phụ thuộc hoàn toàn vào credential đã bị xâm nhập? |
| **Chi phí và vận hành** | Độ trễ, cảnh báo giả, độ phức tạp cấu hình và năng lực trực vận hành có phù hợp với rủi ro? |

Có thể theo dõi tỷ lệ test phân quyền trái quyền đạt, số vai trò wildcard không được duyệt, thời gian xử lý cảnh báo, thời gian thu hồi credential, kết quả diễn tập restore, và số cấu hình lệch khỏi baseline. Chỉ số cần gắn với hành động cải thiện; **số lượng lớp hoặc số cảnh báo** tự nó không chứng minh hệ thống an toàn.

Một lớp có thể làm tăng độ trễ hoặc tạo rủi ro khả dụng. Ví dụ, việc chèn một kiểm tra đồng bộ vào mọi request cần có thiết kế timeout, khả năng mở rộng và đường xử lý lỗi, trong khi vẫn bảo đảm **không cấp quyền nhạy cảm khi không xác minh được**. Rủi ro bảo mật và khả dụng phải được đánh giá cùng nhau.

## 11. Bài tập áp dụng

Một hệ thống học trực tuyến có những thành phần sau:

- `Public Gateway` tiếp nhận yêu cầu từ Internet.
- `Document API` phục vụ tài liệu môn học và bài nộp.
- `Document Store` chứa file của nhiều trường (tenant).
- `Conversion Worker` đọc file nộp để chuyển đổi định dạng.
- `Audit Service` ghi sự kiện truy cập.

Hiện tại Gateway kiểm tra người dùng đã đăng nhập, nhưng `Document API` chỉ lấy `file_id` rồi trả file. Worker dùng credential có quyền đọc/xóa mọi bucket. Bucket được mã hóa khi lưu, còn cảnh báo chỉ theo dõi lỗi HTTP 500.

**Yêu cầu:**

1. Chỉ ra ít nhất ba điểm một lớp bảo vệ hiện tại có thể bị vượt qua hoặc không bao phủ đúng kịch bản.
2. Viết một security objective bảo vệ file xuyên tenant.
3. Đề xuất tối thiểu một lớp phòng ngừa tại API, một lớp hạn chế tác động tại storage/worker, một lớp phát hiện và một phương án ứng phó.
4. Nêu một ví dụ **phụ thuộc chung** làm hai lớp tưởng như độc lập cùng thất bại.
5. Viết hai negative test, một failure test và một phép thử khả năng khôi phục.

### Gợi ý giải đáp

| Thành phần / lớp | Thay đổi thiết kế | Bằng chứng |
| --- | --- | --- |
| **Document API** | Phân quyền trên `file_id`, người dùng, quyền và tenant đã xác minh; mọi đường download/export đều kiểm tra. | User tenant A tải file tenant B bị từ chối; user hợp lệ tải file mình được cấp. |
| **Document Store** | Bucket private, quyền service account giới hạn tài nguyên/thao tác, kiểm tra chính sách URL cấp quyền nếu có. | Danh tính ẩn danh và service account ngoài phạm vi không tải/xóa file. |
| **Conversion Worker** | Credential riêng, chỉ đọc nguồn/ghi đích cần thiết, runtime không đặc quyền, đường mạng giới hạn. | Worker thử xóa bucket, đọc file ngoài phạm vi và thay đổi IAM đều bị từ chối. |
| **Audit/Detection** | Log hành động download, tenant, chủ thể, đối tượng và kết quả; cảnh báo truy cập hàng loạt hoặc sai quyền. | Sinh yêu cầu thử và xác nhận tín hiệu/cảnh báo được xử lý. |
| **Response/Recovery** | Có thể cô lập worker, thu hồi credential và khôi phục file đã bị xóa/sửa từ backup có bảo vệ. | Diễn tập ứng phó, khôi phục file và xác minh quyền sau restore. |

**Ví dụ phụ thuộc chung:** Gateway và Document API đều tin `tenant_id` tự khai trong header. Cả hai có thể “kiểm tra tenant” nhưng cùng sai khi header bị làm giả. Cần lấy tenant từ danh tính/quyền được xác minh, kiểm tra đối tượng thực tế và xem xét một lớp giới hạn quyền dữ liệu độc lập.

**Failure test:** khi hệ thống phân quyền không sẵn sàng, đường tải file nhạy cảm phải trả lỗi có kiểm soát và không tự cho phép. **Recovery test:** xóa một file thử trong môi trường an toàn, khôi phục từ bản sao với quyền hạn chế, kiểm tra nội dung và quyền truy cập sau khôi phục.

## 12. Checklist khi review kiến trúc phòng vệ chiều sâu

- [ ] Tài sản quan trọng, hậu quả nếu lộ/sửa/xóa và owner đã được xác định.
- [ ] Đường đi dữ liệu, trust boundary và danh tính máy/người đã được mô tả.
- [ ] Mỗi kịch bản rủi ro quan trọng có mục tiêu bảo vệ rõ ràng và ưu tiên theo tác động.
- [ ] Có kiểm soát phù hợp ở biên, tại ứng dụng, dữ liệu và các thành phần có đặc quyền.
- [ ] Các kiểm soát bổ sung hạn chế **kiểu thất bại khác nhau**, không chỉ lặp lại cùng giả định.
- [ ] Mặc định từ chối, đặc quyền tối thiểu và đường lỗi an toàn đã được áp dụng.
- [ ] Tài nguyên mới không mở cổng, quyền hoặc kho dữ liệu công khai ngoài nhu cầu đã duyệt.
- [ ] Có negative test tại từng đường truy cập nhạy cảm và kiểm thử khi phụ thuộc bảo mật lỗi.
- [ ] Có log/cảnh báo đủ để phát hiện, không ghi secret hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Có cách cô lập, thu hồi credential, điều tra và phục hồi; đã thử ít nhất một kịch bản phù hợp.
- [ ] Các điểm phụ thuộc chung, giới hạn của từng lớp và rủi ro còn lại được ghi nhận.
- [ ] Quyết định thiết kế được rà soát lại khi thêm endpoint, service, tenant, tích hợp hoặc quyền mới.

**Điều cần nhớ:** Defense in depth là cách **phân bổ trách nhiệm bảo vệ theo đường tấn công và ranh giới tin cậy**. Kiến trúc tốt không dừng ở câu “đã có nhiều lớp”, mà xác định mỗi lớp bảo vệ tài sản nào, sẽ ra sao nếu lớp đó thất bại, và cách chứng minh lớp khác vẫn ngăn chặn, giới hạn, phát hiện hoặc hỗ trợ phục hồi. Tư duy này giúp đánh giá quyết định kiến trúc trước khi triển khai và giảm tác động khi một giả định an toàn không còn đúng.
