# Phân loại dữ liệu theo độ nhạy cảm

Phân loại dữ liệu theo độ nhạy cảm (*data sensitivity classification*) là quá trình nhận diện dữ liệu, đánh giá tác động nếu dữ liệu bị **lộ, sửa trái phép, mất hoặc không thể sử dụng**, rồi gán mức bảo vệ tương ứng. Đây là một quyết định thiết kế quan trọng trong **Data protection**: phân loại đúng giúp hệ thống biết dữ liệu nào có thể công bố, dữ liệu nào chỉ dùng nội bộ, dữ liệu nào phải giới hạn tới từng cá nhân hoặc service, và khi nào cần kiểm soát nghiêm ngặt hơn.

Trong module **Secure Design Principles**, phân loại dữ liệu là đầu vào để áp dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xác định ranh giới tin cậy và giảm bề mặt tấn công**. Một bảng cơ sở dữ liệu có cùng cấu trúc kỹ thuật vẫn có thể chứa các trường với rủi ro khác nhau: tên sản phẩm công khai, email khách hàng, thông tin thanh toán hoặc bí mật dùng để ký token. Thiết kế tất cả trường theo cùng một mức bảo vệ thường dẫn tới cấp quyền rộng và rò rỉ qua log, bản sao dữ liệu hoặc API.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích các chiều rủi ro cần xét khi phân loại dữ liệu và phân biệt **nhãn độ nhạy cảm** với **quyền truy cập cụ thể**.
2. Xây dựng thang phân loại có tiêu chí rõ ràng, người chịu trách nhiệm và quy tắc xử lý dữ liệu chưa được phân loại.
3. Phân loại dữ liệu ở mức hệ thống, tập dữ liệu, bản ghi hoặc trường; xử lý trường hợp kết hợp, dẫn xuất, sao chép và chia sẻ dữ liệu.
4. Ánh xạ từng mức phân loại thành kiểm soát thu thập, truy cập, lưu trữ, truyền tải, log, sao lưu, xuất dữ liệu và hủy dữ liệu.
5. Thiết kế luồng dữ liệu qua ranh giới tin cậy, kiểm tra nhãn và tránh giảm mức bảo vệ chỉ vì dữ liệu đã được mã hóa, che một phần hoặc đưa vào môi trường nội bộ.

## 1. Độ nhạy cảm là mức tác động, không phải định dạng tệp

Một tệp CSV có thể chứa dữ liệu công khai; một đoạn văn ngắn trong ticket hỗ trợ có thể chứa mã khôi phục tài khoản. Độ nhạy cảm phụ thuộc **nội dung, ngữ cảnh, nguồn, mục đích sử dụng, khả năng kết hợp với dữ liệu khác và hậu quả nếu dữ liệu bị xử lý sai**.

Khi đánh giá, tối thiểu cần xem xét các chiều:

| Chiều tác động | Câu hỏi đánh giá | Ví dụ |
|---|---|---|
| **Bí mật (Confidentiality)** | Ai có thể bị ảnh hưởng nếu người không có quyền đọc được dữ liệu? | Rò rỉ số định danh, danh sách khách hàng, bí mật API |
| **Toàn vẹn (Integrity)** | Hậu quả nếu dữ liệu bị sửa, bị giả mạo hoặc bị thay đổi thứ tự? | Sửa hạn mức tín dụng, giá thanh toán, trạng thái phê duyệt |
| **Sẵn sàng (Availability)** | Hậu quả nếu dữ liệu bị xóa hoặc không truy cập được khi cần? | Mất sổ giao dịch, bảng định tuyến hệ thống thiết yếu |
| **Riêng tư/quyền sử dụng** | Dữ liệu có liên quan đến cá nhân, mục đích xử lý, cam kết với khách hàng hoặc nghĩa vụ pháp lý/hợp đồng không? | Thông tin cá nhân, hồ sơ sức khỏe, dữ liệu chỉ được dùng cho mục đích cụ thể |
| **Khả năng lạm dụng** | Dữ liệu có thể giúp chiếm quyền, gian lận hoặc tấn công hệ thống không? | Private key, mật khẩu, access token, mã khôi phục |

Nhãn độ nhạy cảm thường tập trung vào **mức cần bảo mật**, nhưng không được bỏ quên tác động toàn vẹn và sẵn sàng. Ví dụ, bảng tỷ giá công khai có thể không cần giữ bí mật, nhưng chỉnh sửa trái phép có thể gây thiệt hại lớn; vì vậy nhãn “Public” không có nghĩa “không cần bảo vệ”.

**Nguyên tắc cốt lõi:** nhãn phân loại diễn đạt **mức bảo vệ cần áp dụng**. Quyết định “người dùng A được đọc bản ghi B hay không” vẫn do chính sách phân quyền, chủ sở hữu dữ liệu và ngữ cảnh yêu cầu quyết định.

## 2. Thang phân loại tham khảo

Tổ chức có thể dùng 3, 4 hoặc nhiều mức; các tên sau chỉ là **một mô hình minh họa**, không phải chuẩn pháp lý bắt buộc. Điều quan trọng là mỗi mức có **tiêu chí, ví dụ, người phê duyệt và yêu cầu xử lý** thống nhất.

| Mức | Khi nào sử dụng | Ví dụ | Nguyên tắc xử lý |
|---|---|---|---|
| **Public – Công khai** | Được chủ sở hữu phê duyệt phát hành rộng rãi | Tài liệu sản phẩm đã xuất bản, thông cáo đã duyệt | Kiểm soát tính đúng đắn, nguồn phát hành, quyền sửa và độ sẵn sàng |
| **Internal – Nội bộ** | Chỉ phục vụ hoạt động trong tổ chức, lộ ra ngoài có tác động giới hạn | Quy trình nội bộ không nhạy cảm, lịch họp chung của nhóm | Chỉ chia sẻ cho danh tính được phép, giới hạn quyền sửa và môi trường lưu trữ |
| **Confidential – Mật** | Lộ hoặc sửa sai có thể gây ảnh hưởng đáng kể tới cá nhân, khách hàng hoặc hoạt động | Hồ sơ khách hàng, số liên lạc, báo giá chưa công bố, báo cáo tài chính chưa công bố | Kiểm soát theo vai trò/mục đích/tenant, mã hóa, hạn chế xuất, giám sát truy cập |
| **Restricted – Hạn chế nghiêm ngặt** | Lộ hoặc bị lạm dụng có thể gây hậu quả nghiêm trọng, đặc biệt với thông tin xác thực hoặc dữ liệu cực nhạy cảm | Private key, secret ký token, mã khôi phục, dữ liệu cá nhân đặc biệt nhạy cảm theo bối cảnh | Chỉ người/workload cần thiết; cô lập, quản lý khóa/bí mật chuyên biệt, kiểm toán chặt, hạn chế sao chép |

Lựa chọn mức cần dựa trên phân tích rủi ro của tổ chức. Chẳng hạn cùng là email, địa chỉ email hỗ trợ đã công khai có thể là Public, trong khi danh sách email khách hàng cùng lịch sử mua hàng có thể là Confidential. Không thể suy ra mức từ tên cột `email` một cách máy móc.

### 2.1. Quy tắc khi dữ liệu chưa được gắn nhãn

Để tránh “chưa biết thì xem như công khai”, thiết kế một giá trị **Unclassified/Unknown** riêng, cùng cơ chế xử lý:

- **Chưa có phê duyệt:** không được công bố ra bên ngoài, chia sẻ với bên thứ ba hoặc đưa vào log/môi trường thử nghiệm tùy ý.
- **Cần tiếp tục xử lý nội bộ:** áp dụng mức bảo vệ thận trọng theo chính sách tổ chức, ví dụ tối thiểu tương đương Confidential đến khi chủ sở hữu đánh giá.
- **Chủ sở hữu xác định nhãn:** ghi nhận nguồn, lý do, ngày và người phê duyệt; không cho bất kỳ caller nào tự đổi nhãn để vượt quyền.

Khi hệ thống buộc phải chọn một trong hai hướng xử lý “cho phép xuất” hoặc “chưa cho phép”, dữ liệu chưa phân loại nên rơi vào trạng thái **chưa cho phép xuất**. Đây là cách áp dụng *fail-safe defaults* cho tình huống thiếu thông tin.

## 3. Phân loại theo đơn vị dữ liệu nào?

Một ứng dụng có thể gắn nhãn nhiều cấp để cân bằng độ chính xác và chi phí:

| Đơn vị | Ví dụ | Lợi ích | Rủi ro nếu chỉ phân loại ở cấp này |
|---|---|---|---|
| Hệ thống | Toàn bộ ứng dụng chăm sóc khách hàng: Confidential | Đặt mức bảo vệ nền cho tài nguyên chung | Không phân biệt dữ liệu public trong cùng hệ thống |
| Dataset/bảng/bucket | Bảng `customers`: Confidential | Dễ kiểm soát IAM, backup, sao chép | Một cột Restricted có thể bị bảo vệ thiếu |
| Bản ghi | Hồ sơ của khách VIP: Restricted | Phù hợp quyền theo đối tượng | Dễ phức tạp khi có nhiều điều kiện nghiệp vụ |
| Trường/cột | `full_name`: Confidential; `password_hash`: Restricted | Giảm lộ dữ liệu khi dùng API/query | Cần giữ nhãn khi join, export, transform |
| Tệp/tài liệu/message | Báo cáo PDF chứa danh sách khách hàng: Confidential | Quản lý quá trình chia sẻ và lưu trữ | Tệp mới kết hợp nhiều nguồn có thể bị gắn nhãn thấp |

Không nhất thiết triển khai đủ mọi cấp ngay từ đầu. Tuy nhiên, **mức bảo vệ thực thi của vùng lưu trữ hoặc đầu ra phải đáp ứng dữ liệu nhạy cảm nhất mà nó chứa**, trừ khi có một biến đổi được đánh giá đủ an toàn để thay đổi mức phân loại.

### 3.1. Quy tắc khi gộp hoặc dẫn xuất dữ liệu

Giả sử bảng A chứa email khách hàng (Confidential), bảng B chứa số lượt truy cập công khai (Public). Báo cáo join A+B liên kết từng email với lịch sử truy cập vẫn chứa dữ liệu Confidential. Một biểu đồ tổng hợp không còn định danh có thể được xem xét hạ nhãn **chỉ sau khi đánh giá nguy cơ tái nhận dạng**, kích thước nhóm, dữ liệu bổ sung có thể liên kết và quy trình công bố.

Một số trường hợp đáng chú ý:

- **Join, export, sao chép, cache, snapshot:** thường kế thừa mức cao nhất của dữ liệu nguồn.
- **Token hóa/ẩn một phần:** giảm rủi ro ở một số luồng nhưng token có thể liên kết được hoặc hệ thống vẫn có khả năng khôi phục; không tự động hạ mức.
- **Băm mật khẩu:** password hash cùng salt vẫn nhạy cảm vì có thể bị thử đoán offline; cần bảo vệ chặt và dùng hàm băm mật khẩu chuyên dụng. Không xem hash như dữ liệu công khai.
- **Mã hóa:** ciphertext vẫn là dữ liệu có độ nhạy cảm theo nguồn; việc mã hóa giảm rủi ro lộ nếu khóa được bảo vệ, nhưng không tự đổi nhãn.
- **Ẩn danh/tổng hợp:** chỉ được tái phân loại khi có bằng chứng đủ mạnh về nguy cơ tái nhận dạng và người có thẩm quyền phê duyệt.
- **Log, traceback, dữ liệu huấn luyện, embedding và phân tích tìm kiếm:** có thể giữ nội dung hoặc khả năng suy ra thông tin nguồn; phải đánh giá như những bản sao hoặc dữ liệu dẫn xuất thực sự.

Khi tổng hợp nhiều dữ liệu không quá nhạy cảm, khả năng kết hợp có thể tạo **mức nhạy cảm cao hơn** từng nguồn riêng lẻ. Ví dụ lịch làm việc, vị trí, mã nhân viên và thời gian truy cập nếu kết hợp có thể tiết lộ hành vi cá nhân hoặc vận hành nhạy cảm.

## 4. Quy trình phân loại có thể lặp lại

Một quy trình hiệu quả có **chủ dữ liệu (data owner)** chịu trách nhiệm nghiệp vụ, đội bảo mật định nghĩa yêu cầu bảo vệ và đội kỹ thuật hiện thực hóa các kiểm soát:

1. **Lập danh mục tài sản dữ liệu:** hệ thống nguồn, loại dữ liệu, bảng/trường/tệp, chủ sở hữu, mục đích xử lý, nơi lưu, thời hạn lưu và bên được nhận dữ liệu.
2. **Nhận diện chủ thể bị ảnh hưởng:** khách hàng, nhân viên, đối tác, hệ thống hoặc tổ chức. Tách dữ liệu công khai đã phê duyệt khỏi dữ liệu chỉ tình cờ có thể truy cập qua URL.
3. **Đánh giá tác động:** xét mất bí mật, mất toàn vẹn, mất sẵn sàng, lạm dụng danh tính/quyền và nghĩa vụ hợp đồng/pháp luật áp dụng tại bối cảnh cụ thể.
4. **Chọn nhãn và phạm vi:** ở cấp dataset làm mặc định, ghi đè cấp cột/bản ghi nếu cần. Ghi lý do và ai chịu trách nhiệm.
5. **Ánh xạ kiểm soát:** xác định ai được đọc/sửa/xuất, yêu cầu mã hóa/quản lý khóa, giám sát, lưu giữ, mask, backup và quy trình xóa.
6. **Kiểm tra luồng thực tế:** API, batch, queue, ETL, BI, logging, backup, crash dump và dữ liệu thử nghiệm có giữ đúng nhãn không.
7. **Tái đánh giá:** khi thêm trường mới, đổi mục đích xử lý, tăng số lượng bản ghi, join tập dữ liệu, thêm vendor, chuyển khu vực lưu trữ hoặc thay đổi rủi ro.

Một danh mục dữ liệu nhỏ có thể bắt đầu như sau:

| Tài sản | Chủ dữ liệu | Nhãn | Luồng sử dụng chính | Điểm cần rà soát |
|---|---|---|---|---|
| Danh mục sản phẩm đã công bố | Nhóm sản phẩm | Public | Website, API công khai | Ai được sửa giá và mô tả |
| Ticket hỗ trợ | Bộ phận CS | Confidential | CS portal → ticket service | Trường tự do có thể chứa secret do khách gửi |
| Email/số điện thoại khách hàng | Nhóm chăm sóc khách hàng | Confidential | CRM → CS portal | Quyền theo tenant, export, xóa |
| Khóa ký access token | Nhóm bảo mật/nền tảng | Restricted | Hệ thống phát hành token | Secret manager/HSM, cấp quyền rất hẹp, rotation |
| Bản sao dữ liệu khách hàng trong backup | Chủ dữ liệu gốc | Confidential hoặc cao hơn | Backup → restore | Mã hóa, quyền restore, retention |

Mỗi dòng cần kèm metadata có thể kiểm chứng như nơi lưu, nguồn gốc, cơ sở sử dụng, retention và chủ sở hữu. Bảng trên chỉ minh họa; sản phẩm thật có thể cần phân lớp chi tiết hơn.

## 5. Biến nhãn thành kiểm soát kỹ thuật

Việc gắn nhãn chỉ có giá trị khi dẫn tới hành vi thực thi cụ thể. Bảng sau gợi ý **mức kiểm soát tăng dần**, không thay cho chính sách bảo mật chính thức của tổ chức:

| Kiểm soát | Public | Internal | Confidential | Restricted |
|---|---|---|---|---|
| Quyền đọc | Có thể công khai sau phê duyệt | Danh tính nội bộ được phép | Theo nhiệm vụ, tenant, mục đích | Danh tính/việc làm được chỉ định rất hẹp |
| Quyền sửa | Xác thực và kiểm duyệt | Theo vai trò | Theo vai trò + nghiệp vụ, audit | Hạn chế đặc biệt, phê duyệt hoặc dual control khi cần |
| Truyền tải | TLS cho API phù hợp | TLS | TLS, xác thực peer/service theo rủi ro | TLS, kiểm soát workload, kênh/endpoint hạn chế |
| Lưu trữ | Kiểm soát integrity và quyền sửa | IAM, backup thích hợp | Mã hóa at rest, giới hạn IAM, giám sát | Mã hóa, quản lý khóa/bí mật chặt, cô lập |
| Log và export | Kiểm soát phiên bản và nội dung công bố | Không đưa ra ngoài tùy ý | Redact, log tối thiểu, hạn chế export | Không log secret/payload, kiểm soát export nghiêm ngặt |
| Sao lưu và hủy | Theo yêu cầu nghiệp vụ | Theo chính sách lưu giữ | Mã hóa backup, quyền restore, xóa đúng hạn | Backup được kiểm soát, key/retention/restore chặt |

Không nên đọc bảng theo nghĩa “Public không cần TLS” hay “Internal không cần mã hóa”: nhiều kiểm soát nền được áp dụng cho **mọi mức**. Thang nhãn thể hiện **mức hạn chế bổ sung**, không miễn trừ các yêu cầu kỹ thuật nền về toàn vẹn, an toàn vận hành hoặc quyền riêng tư.

### 5.1. Đặc quyền tối thiểu theo chủ thể, tài nguyên và mục đích

Một nhân viên CS được phép xem ticket trong tenant của mình không mặc nhiên được xuất toàn bộ danh sách khách hàng. Một service tính hoa hồng có thể cần tổng tiền nhưng không cần số điện thoại hoặc địa chỉ giao hàng.

Thiết kế quyền dựa vào:

- **Chủ thể:** người dùng hoặc workload đã xác thực, role, nhóm, trạng thái tài khoản.
- **Tài nguyên:** loại dữ liệu, nhãn, bản ghi, tenant, chủ sở hữu.
- **Hành động:** đọc, ghi, xuất, in, chia sẻ, xóa, khôi phục từ backup.
- **Ngữ cảnh:** mục đích nghiệp vụ, môi trường xử lý, mức xác thực, điều kiện truy cập.

Nhãn dữ liệu **không thay thế quyết định phân quyền**. Có nhãn Confidential chưa đủ để trả lời “ai được xem”: vẫn cần kiểm tra vai trò, tenant, quan hệ với bản ghi và mục đích hợp lệ tại nơi truy cập.

### 5.2. Bí mật cần cơ chế xử lý riêng

Private key, API key, access token, refresh token, credential, mật khẩu và mã khôi phục có rủi ro bị lạm dụng trực tiếp. Thực hành phù hợp gồm:

- Lưu bí mật trong secret manager hoặc cơ chế quản lý khóa chuyên dụng, hạn chế quyền truy cập và kiểm toán việc lấy bí mật.
- Không hardcode trong source, image, file cấu hình đẩy lên repository; tránh đưa vào URL, log, trace hoặc sự kiện giám sát.
- Thiết lập vòng đời cấp phát, thay thế (*rotation*), thu hồi và khôi phục sau sự cố; giới hạn hiệu lực và quyền của credential.
- Không dùng cùng bí mật cho nhiều môi trường nếu có thể tách; chỉ workload cần thiết được lấy bí mật.

Mã hóa ổ đĩa không giải quyết hết rủi ro nếu mọi ứng dụng có thể đọc secret hoặc khóa giải mã bị lưu cùng dữ liệu mà không kiểm soát.

## 6. Ranh giới tin cậy trong luồng dữ liệu

Hãy xét một ứng dụng hỗ trợ khách hàng: người dùng gửi ticket qua Internet; một service xử lý nội dung rồi lưu vào cơ sở dữ liệu, đồng thời tạo log, xuất bản báo cáo và đồng bộ dữ liệu cho đối tác. Mỗi cạnh trong sơ đồ là **điểm cần đánh giá quyền và mức dữ liệu được truyền**.

```mermaid
flowchart LR
    C[Khách hàng / Internet] --> G[API Gateway]
    G --> S[Ticket service]
    S --> DB[(Ticket database)]
    S --> LOG[(Logging / tracing)]
    S --> Q[Event queue]
    Q --> W[Report worker]
    W --> BI[(Analytics)]
    BI --> V[Đối tác / người nhận]

    classDef sensitive fill:#e8f0ff,stroke:#315ca8,color:#18365f;
    class DB,Q,BI sensitive;
```

Những câu hỏi cần trả lời tại từng ranh giới:

1. **Internet → Gateway:** chỉ nhận trường nào? Có giới hạn kích thước và kiểm tra input? Người dùng có thể gửi secret vào trường văn bản tự do không?
2. **Gateway → service:** danh tính người dùng và service được xác minh ra sao? Tham số `tenant_id` hay `classification` do client gửi có bị tin nhầm không?
3. **Service → database:** bảng/cột nào chứa Confidential hoặc Restricted? Có quyền riêng cho đọc, export, update và truy cập của nhân viên vận hành không?
4. **Service → logging:** log có tự động thu request/response body, Authorization header, cookie, exception chứa PII/secret không? Có redact và kiểm thử không?
5. **Queue → worker → BI:** dữ liệu dẫn xuất có giữ đúng nhãn không? Worker có quyền vượt phạm vi tenant? Bản xuất dữ liệu có TTL, quyền tải và giới hạn chia sẻ không?
6. **BI → đối tác:** ai phê duyệt chuyển giao, dùng mục đích gì, trường dữ liệu nào thực sự cần, vị trí lưu và quyền xóa được quy định thế nào?

**Phòng vệ chiều sâu** nghĩa là không phụ thuộc vào một lớp duy nhất. Gateway có xác thực, service áp dụng quyền đối tượng, database hạn chế truy vấn theo tenant, logs có redaction, export có kiểm soát và backup có chính sách riêng.

## 7. Mô hình metadata cho nhãn phân loại

Trong hệ thống lớn, nhãn nên được quản lý như **metadata có nguồn gốc và quyền thay đổi rõ ràng**. Ví dụ mô tả chính sách cho tập dữ liệu:

```json
{
  "dataset": "customer_support_tickets",
  "owner": "customer-support",
  "defaultClassification": "CONFIDENTIAL",
  "fields": {
    "ticket_id": "INTERNAL",
    "customer_email": "CONFIDENTIAL",
    "message_body": "CONFIDENTIAL",
    "credential_submitted_by_user": "RESTRICTED"
  },
  "allowedPurposes": ["support_case_resolution"],
  "exportRequiresApproval": true,
  "classificationReview": "on-schema-or-purpose-change"
}
```

Đây chỉ là *manifest minh họa*. Các trường tên `credential_submitted_by_user` có thể nằm trong nội dung tự do và không dễ nhận diện hoàn hảo bằng tên cột. Do đó, yêu cầu kỹ thuật cần bổ sung biện pháp **không nhận secret nếu không cần**, hướng dẫn người dùng, phát hiện/redact, đường xử lý sự cố và xóa dữ liệu vô tình thu thập.

Một chính sách xử lý có thể được diễn đạt bằng mã giả TypeScript:

```typescript
type Level = "PUBLIC" | "INTERNAL" | "CONFIDENTIAL" | "RESTRICTED";
type Action = "read" | "export" | "share" | "log";

type DataAsset = {
  id: string;
  level: Level | "UNKNOWN";
  tenantId: string;
  ownerId: string;
};

type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
  permissions: Set<string>;
};

// Mã giả: principal đã được xác thực, level lấy từ metadata đáng tin.
function canPerform(
  subject: VerifiedPrincipal,
  asset: DataAsset,
  action: Action
): boolean {
  if (asset.level === "UNKNOWN") return false; // chưa phân loại: không cấp quyền
  if (asset.tenantId !== subject.tenantId) return false;

  // Mọi dữ liệu vẫn cần quyền trên tài nguyên, kể cả PUBLIC với thao tác ghi.
  if (!subject.permissions.has(action + ":" + asset.id)) return false;

  if (action === "share" || action === "export") {
    if (asset.level === "RESTRICTED") return false; // quy trình đặc biệt riêng
  }

  if (action === "log" && asset.level !== "PUBLIC") {
    return false; // dùng log metadata tối thiểu, không log payload
  }
  return true;
}
```

Đoạn mã minh họa cách **mặc định từ chối** ở đường xuất/chia sẻ. Nó **không phải** policy production: chính sách thật còn phụ thuộc mục đích xử lý, mối quan hệ với bản ghi, loại người nhận, pháp lý/hợp đồng, MFA, bước phê duyệt và cách khống chế lỗi. Nhãn phải được lấy từ **nguồn metadata đáng tin**; nếu client được tự đặt `level: PUBLIC` thì toàn bộ cơ chế có thể bị vượt qua.

Đối với tài sản Restricted, service phải gọi một luồng cấp phép đặc biệt do tổ chức quy định, có thể gồm chính sách hạn chế người nhận, phê duyệt, thời hạn và audit. Không dùng `false` ở ví dụ trên để suy ra rằng mọi thao tác với Restricted đều không bao giờ hợp lệ.

## 8. Bảo vệ dữ liệu theo vòng đời

Phân loại cần đi theo dữ liệu từ khi tạo ra tới khi bị xóa, không chỉ nằm trong bảng danh mục.

| Giai đoạn | Nguy cơ phổ biến | Biện pháp gắn với phân loại |
|---|---|---|
| **Thu thập** | Thu quá nhiều thông tin hoặc nhận secret không cần thiết | Data minimization, chỉ nhận trường cần thiết, giới hạn biểu mẫu, xử lý dữ liệu nhạy cảm nhập nhầm |
| **Xử lý** | Service cấp quyền rộng, dùng dữ liệu cho mục đích khác | PEP/PDP hoặc kiểm tra quyền tại service, tách nhiệm vụ, giới hạn trường và tenant |
| **Truyền tải** | Nghe lén, gửi nhầm endpoint, rò qua URL | TLS và xác thực đối tượng nhận; chỉ chia sẻ trường cần thiết; không đưa secret vào query string |
| **Lưu trữ** | Truy cập bucket/table không giới hạn, bản sao ngoài danh mục | IAM tối thiểu, mã hóa và quản lý khóa phù hợp, phân vùng tenant, kiểm soát backup |
| **Quan sát** | Log chứa body/token/PII, trace làm lộ payload | Không log bí mật, redact theo schema, audit metadata tối thiểu, bảo vệ log |
| **Phân tích và xuất** | Báo cáo, cache, file tải về bị gắn nhãn thấp hoặc được chia sẻ rộng | Kế thừa nhãn, kiểm tra quyền tại thời điểm xuất/tải, watermark hoặc TTL nếu phù hợp |
| **Thử nghiệm** | Sao chép production data sang dev, notebook, môi trường nhà thầu | Dữ liệu giả hoặc biến đổi đã đánh giá; hạn chế bản sao thật và kiểm soát quyền |
| **Lưu giữ/xóa** | Dữ liệu ở backup, cache, queue vẫn còn sau khi xóa bản chính | Retention theo loại dữ liệu, xóa/ẩn danh đúng chính sách, chiến lược xử lý backup và bản sao |

**Sao lưu không làm dữ liệu hết nhạy cảm.** Một snapshot chứa dữ liệu Restricted cần mức bảo vệ tương ứng với nội dung và quyền restore phải được xem như quyền truy cập dữ liệu nhạy cảm.

### 8.1. Nguyên tắc phân loại dữ liệu dẫn xuất

Khi hệ thống chuyển dữ liệu qua ETL, data warehouse, search index hoặc dịch vụ AI, cần trả lời: đầu ra có chứa nội dung nguồn, định danh, khả năng liên kết hoặc thông tin có thể suy ra từ dữ liệu nguồn không?

- Nếu **còn khả năng nhận diện hoặc khôi phục** thông tin, giữ mức bảo vệ thích hợp của nguồn.
- Nếu đầu ra **đã biến đổi**, cần đánh giá cụ thể khả năng tái nhận dạng, mẫu dữ liệu nhỏ, truy vấn lặp hoặc liên kết dữ liệu trước khi thay nhãn.
- Nếu đầu ra đi tới **nhà cung cấp bên thứ ba**, kiểm tra chính sách dữ liệu, giới hạn mục đích, lưu giữ và luồng tiếp nhận theo hợp đồng; không coi việc dữ liệu “đã được gửi qua API bảo mật” là đủ.

## 9. Ví dụ thực hành: hệ thống đặt hàng

Hệ thống gồm `catalog-api`, `checkout-api`, `payments-service`, `customer-service` và hệ thống phân tích. Chủ dữ liệu muốn triển khai một dashboard tổng hợp doanh thu.

### 9.1. Phân loại dữ liệu đầu vào

| Trường/tài sản | Mức đề xuất | Lý do |
|---|---|---|
| Tên và mô tả sản phẩm đã duyệt đăng | Public | Được chủ sở hữu cho phép công bố |
| Mã SKU nội bộ chưa công bố | Internal | Có thể phản ánh cấu trúc vận hành |
| Email, địa chỉ giao hàng và lịch sử đơn cá nhân | Confidential | Gắn với cá nhân, lộ có thể ảnh hưởng khách hàng |
| Thông tin thanh toán nhạy cảm, số thẻ đầy đủ nếu có | Restricted theo chính sách áp dụng | Nguy cơ gian lận và yêu cầu xử lý chuyên biệt |
| API secret của payment provider | Restricted | Có thể bị dùng để gọi dịch vụ với quyền hệ thống |
| Số đơn hàng theo ngày ở mức tổng hợp lớn | Cần đánh giá; có thể Internal/Public sau phê duyệt | Phụ thuộc dữ liệu nhỏ, khả năng suy ra khách hàng và mục đích công bố |
| Log checkout chứa email và request body | Confidential hoặc cao hơn tùy nội dung | Log là một bản sao chứa thông tin nguồn |

Đối với thông tin thẻ, một hướng an toàn là **không thu thập hoặc lưu số thẻ đầy đủ trong hệ thống ứng dụng nếu có thể dùng nhà cung cấp xử lý thanh toán và tokenization phù hợp**. Nếu buộc phải xử lý, phải đáp ứng các yêu cầu kỹ thuật và tuân thủ thực sự áp dụng; bài học này không thay thế việc đánh giá đó.

### 9.2. Thiết kế an toàn cho dashboard

1. `checkout-api` chỉ cung cấp cho pipeline phân tích các trường cần thiết cho doanh thu. Không xuất thông tin thanh toán hoặc địa chỉ giao hàng nếu bài toán không cần.
2. Pipeline nhận diện nhãn nguồn và kế thừa mức bảo vệ của dữ liệu trung gian. Chỉ service identity đã cấp quyền mới được lấy dữ liệu.
3. Data warehouse giới hạn quyền theo nhóm nghiệp vụ, tenant và môi trường; bản query hoặc file tạm không bị đẩy vào bucket công khai.
4. Dashboard tổng hợp loại bỏ định danh trực tiếp. Trước khi công khai hoặc hạ nhãn, đội sở hữu đánh giá khả năng suy ra thông tin từ nhóm quá nhỏ và các dữ liệu khác.
5. Export chỉ cho người có quyền với tập kết quả cụ thể; URL tải file có thời hạn, file được lưu phù hợp nhãn và có kế hoạch dọn dẹp.
6. Log ghi trạng thái pipeline, số bản ghi, thời gian, trace ID và lỗi đã được lọc. Không log từng hóa đơn hay credential.

### 9.3. Phản ví dụ và cách sửa

**Thiết kế sai:** toàn bộ sự kiện `OrderCreated` được đưa vào queue chung gồm địa chỉ giao hàng, email, token thanh toán, giá, mã giảm giá. Mọi consumer phân tích đều có quyền đọc queue, và debug log ghi payload. Khi dashboard hoàn tất, nhóm analytics gán output là Public do “chỉ dùng nội bộ để tổng hợp”.

**Thiết kế phù hợp:** định nghĩa schema sự kiện theo nhu cầu, loại secret và trường không cần từ nguồn, tách topic/kênh theo mức nhạy cảm và quyền của consumer, giới hạn log, dùng dữ liệu tổng hợp được đánh giá trước khi công bố. Việc thay nhãn từ Confidential sang Public phải dựa trên nội dung đầu ra và người phê duyệt, không dựa trên tên hệ thống phân tích.

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Gán cả database một nhãn thấp vì phần lớn dữ liệu không nhạy cảm | Cột secret/PII bị bảo vệ thiếu | Phân loại theo trường hoặc luồng nhạy cảm nhất; tách vùng lưu trữ khi cần |
| Cho phép client gửi `classification=PUBLIC` để mở quyền chia sẻ | Người gọi tự hạ mức dữ liệu | Nhãn được gán bởi dịch vụ/chủ dữ liệu có quyền; kiểm tra trước khi publish |
| Cho rằng mã hóa làm dữ liệu thành Public | Dữ liệu/khóa bị xử lý không phù hợp | Giữ nhãn, quản lý khóa và quyền giải mã riêng |
| Cho rằng dữ liệu “đã mask” thì chắc chắn an toàn | Dữ liệu còn liên kết, tái nhận dạng hoặc bị đảo ngược | Kiểm định biến đổi, mục đích sử dụng và dữ liệu bổ sung |
| Log toàn bộ request để dễ debug | Lộ token, PII, message và secret | Log theo allowlist, redact, bảo vệ log và kiểm thử |
| Data science lấy full production DB sang laptop | Tạo bản sao ngoài hệ thống kiểm soát | Dùng dataset giả/tối thiểu; môi trường phân tích được quản lý |
| Coi dữ liệu thiếu nhãn là Internal/Public | Vô tình công bố dữ liệu chưa được đánh giá | Unknown → hạn chế xử lý/chia sẻ, yêu cầu phân loại |
| Bỏ quên queue, cache, export và backup | Nhiều bản sao nhạy cảm không được quản lý | Inventory toàn bộ luồng và vòng đời dữ liệu |
| Chỉ kiểm soát quyền đọc, bỏ quyền xuất và restore | Một người có thể tải hoặc khôi phục hàng loạt | Phân quyền theo hành động, giám sát xuất/khôi phục |
| Không rà soát khi thay đổi mục đích | Dữ liệu ban đầu ít rủi ro trở thành tập kết hợp nhạy cảm | Trigger review khi schema, người nhận, mục đích, lượng dữ liệu thay đổi |

## 11. Bài tập tình huống và kiểm thử

**Tình huống:** một nhóm kỹ thuật muốn thêm tính năng tìm kiếm ticket. Ticket chứa tên, email, mô tả vấn đề và đôi khi khách hàng dán mật khẩu. Nhóm đề xuất gửi toàn bộ ticket vào công cụ tìm kiếm bên thứ ba rồi ghi kết quả vào log để dễ debug.

Hãy xác định:

1. Mức phân loại dự kiến cho từng trường và trường hợp nội dung tự do có thể chứa bí mật.
2. Ranh giới tin cậy mới giữa ticket service và nhà cung cấp tìm kiếm.
3. Dữ liệu nào thực sự cần được gửi, dữ liệu nào nên loại bỏ hoặc biến đổi; ai được truy vấn và xuất kết quả.
4. Cách giữ nhãn trong search index, cache, kết quả tìm kiếm và log.
5. Xử lý thế nào khi không xác định được nhãn, khi phát hiện secret đã bị dán hoặc khi có yêu cầu xóa dữ liệu.

Một phương án:

- Ticket mặc định Confidential; nếu phát hiện secret thì phần secret cần kiểm soát ở mức Restricted, xử lý xoá/redact theo quy trình phù hợp và cân nhắc thay thế credential đã bị lộ.
- Chỉ index những trường cần cho tìm kiếm; tránh gửi secret và dữ liệu dư thừa cho bên thứ ba. Xem xét chọn hệ thống nội bộ/nhà cung cấp phù hợp ràng buộc dữ liệu.
- Kết quả tìm kiếm phải kiểm tra quyền theo tenant và đối tượng ở **lúc truy vấn**; không lấy việc biết từ khóa làm bằng chứng quyền xem ticket.
- Search index, snapshot, cache và log được coi là bản sao của dữ liệu tương ứng, có chính sách lưu giữ, kiểm soát truy cập và xóa theo nguồn.
- Nếu không thể xác nhận việc chuyển giao an toàn, không bật tính năng chia sẻ dữ liệu đó.

### Bộ kiểm thử tối thiểu

| Ca kiểm thử | Đầu vào | Kỳ vọng |
|---|---|---|
| Chưa phân loại | Tệp mới không có owner/nhãn | Không publish/share ra bên ngoài |
| Hạ nhãn trái phép | Client gửi `classification: PUBLIC` cho ticket Confidential | Server không tin nhãn do client tự khai |
| Dẫn xuất | Export chứa email + lịch sử mua hàng | Giữ mức bảo vệ phù hợp, không tự công khai |
| Secret trong log | Request có header Authorization/token | Log và trace không ghi secret |
| Chéo tenant | Người dùng tenant A tìm ticket tenant B | Không thấy dữ liệu/tóm tắt tài nguyên B |
| Sai mục đích | Workload marketing yêu cầu raw payment data | Từ chối nếu không đúng mục đích/quyền |
| Tệp tạm | Export Confidential tạo file trong bucket | Bucket và URL không công khai; có TTL/quyền tải |
| Khôi phục backup | Nhân viên không có quyền đọc dữ liệu đề nghị restore | Không vượt quyền qua backup |
| Mở rộng schema | Bổ sung cột số giấy tờ hoặc biometric | Kích hoạt review và cập nhật nhãn/kiểm soát |
| Sửa dữ liệu Public | Caller không có quyền thay đổi giá niêm yết | Từ chối dù trường được đọc công khai |

### Checklist review thiết kế

- [ ] Có danh mục tài sản dữ liệu, chủ sở hữu, nguồn, mục đích và người nhận.
- [ ] Thang phân loại được mô tả bằng tác động và ví dụ; Unknown không mặc định được chia sẻ.
- [ ] Đã xét bí mật, toàn vẹn, sẵn sàng, dữ liệu cá nhân và nguy cơ lạm dụng.
- [ ] Nhãn gắn đủ chi tiết ở tập dữ liệu, trường hoặc bản ghi khi cần.
- [ ] Dữ liệu dẫn xuất, kết hợp, cache, log, search index, bản export và backup kế thừa mức bảo vệ.
- [ ] Chỉ người/dịch vụ có quyền mới thay nhãn; việc hạ nhãn cần bằng chứng và phê duyệt.
- [ ] Nhãn được dùng để xác định IAM, phân quyền theo tenant, mã hóa, quản lý khóa và quyền chia sẻ.
- [ ] Không thu thập secret thừa, không log credential/token và có cơ chế phát hiện dữ liệu nhạy cảm bị nhập nhầm.
- [ ] Quy định lưu giữ, xóa, xử lý backup và dữ liệu thử nghiệm phù hợp.
- [ ] Có kiểm thử truy cập trái phép, xuất dữ liệu, mất nhãn và thay đổi mục đích xử lý.

## Ghi nhớ

**Phân loại dữ liệu là quyết định về tác động và mức bảo vệ**, chứ không chỉ là dán nhãn lên bảng hoặc tệp. Cần hiểu dữ liệu gì đang được xử lý, ai sở hữu, dùng để làm gì, có thể bị suy ra hay lạm dụng ra sao, rồi giữ nhất quán mức bảo vệ ở mọi bản sao và ranh giới tin cậy. Từ đó hệ thống mới thực thi được đặc quyền tối thiểu, kiểm soát đúng dữ liệu nhạy cảm và xử lý an toàn khi thiếu thông tin trước khi triển khai.
