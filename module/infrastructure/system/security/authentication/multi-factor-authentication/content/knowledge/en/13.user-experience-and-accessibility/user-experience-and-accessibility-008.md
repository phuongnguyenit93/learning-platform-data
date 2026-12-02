# Quyền riêng tư khi thu thập tín hiệu thiết bị và dữ liệu sinh trắc học

## 1. Mục tiêu và tình huống mở đầu

Một ứng dụng tài chính muốn giảm nguy cơ chiếm tài khoản. Ứng dụng dự định thu thập địa chỉ IP, cấu hình trình duyệt, số nhận dạng thiết bị, vị trí, cách người dùng gõ phím và ảnh khuôn mặt; khi điểm rủi ro cao, ứng dụng sẽ yêu cầu MFA. Nhóm sản phẩm cho rằng thu thập càng nhiều dữ liệu thì càng an toàn.

Nhưng các dữ liệu này **khác nhau về độ nhạy, độ chính xác, khả năng theo dõi con người và mục đích sử dụng**. Một phần có thể hỗ trợ phát hiện bất thường; phần khác có thể tạo hồ sơ hành vi hoặc dữ liệu sinh trắc khó thu hồi nếu bị lộ. Đặc biệt, khi người dùng mở khóa passkey bằng vân tay, **website thường không cần nhận mẫu vân tay** để xác thực.

Bài học thuộc chương **Trải nghiệm và khả năng tiếp cận** trong module xác thực đa yếu tố (MFA). Đây là kiến thức **bảo mật chung**, không phụ thuộc ngôn ngữ lập trình hoặc nền tảng sản phẩm.

Sau bài, bạn có thể:

1. Phân loại **tín hiệu thiết bị, định danh thiết bị, sinh trắc học và bằng chứng xác thực mật mã**.
2. Phân biệt **sinh trắc xác minh cục bộ** với việc dịch vụ **tự thu thập/lưu ảnh hoặc mẫu sinh trắc**.
3. Thiết kế MFA thích ứng rủi ro mà hạn chế theo dõi và thu thập quá mức.
4. Đánh giá mục đích, cơ sở xử lý dữ liệu, thời hạn giữ, bên nhận dữ liệu và khả năng xóa/thu hồi.
5. Bảo đảm người dùng có thể xác thực an toàn **mà không bắt buộc dùng một đặc điểm sinh trắc cụ thể**.

**Nguyên tắc xuyên suốt:** Chỉ thu thập dữ liệu **cần thiết, đúng mục đích, được bảo vệ và có vòng đời rõ ràng**. Khi một kết quả mật mã hoặc tín hiệu rủi ro ít nhạy cảm đã đủ, không yêu cầu dữ liệu sinh trắc thô chỉ vì hệ thống có thể thu được.

## 2. Phân loại dữ liệu trước khi quyết định thu thập

| Loại thông tin | Ví dụ | Giá trị bảo mật có thể có | Rủi ro quyền riêng tư |
|---|---|---|---|
| **Tín hiệu kết nối/thiết bị** | IP, loại trình duyệt, hệ điều hành, thời điểm, thiết bị đã biết/chưa biết | Nhận diện thay đổi ngữ cảnh, ưu tiên step-up | Theo dõi lịch sử hoạt động, suy luận địa điểm, liên kết nhiều phiên |
| **Thông tin tình trạng thiết bị (device posture)** | Thiết bị được quản lý, trạng thái khóa màn hình, kết quả kiểm tra phù hợp chính sách | Kiểm tra điều kiện truy cập thiết bị doanh nghiệp | Lộ thông tin về phần mềm và trạng thái thiết bị cá nhân |
| **Dấu vân tay thiết bị (device fingerprint)** | Tổ hợp thuộc tính trình duyệt, màn hình, phông chữ, cấu hình mạng | Có thể hỗ trợ phát hiện bất thường | Nhận dạng lại và theo dõi xuyên phiên, đôi khi xuyên dịch vụ |
| **Định danh bền vững** | Device ID do ứng dụng gán, ID cài đặt, cookie “remember device” | Nhận biết thiết bị từng được tin cậy | Có thể tạo hồ sơ dài hạn, gắn hoạt động với một người |
| **Dữ liệu sinh trắc thô** | Ảnh khuôn mặt, bản ghi giọng nói, ảnh vân tay | Có thể dùng cho hệ thống xác minh danh tính riêng nếu được thiết kế hợp lệ | Rất nhạy cảm, khó thay đổi khi lộ, dễ bị tái sử dụng ngoài mục đích |
| **Mẫu sinh trắc (biometric template)** | Đặc trưng được trích xuất để so khớp khuôn mặt/vân tay | Giúp kiểm tra mẫu trong một thiết kế sinh trắc cụ thể | Có thể là định danh dài hạn; không mặc định vô hại vì không phải ảnh gốc |
| **Sinh trắc hành vi** | Nhịp gõ, cách vuốt, chuyển động chuột, kiểu đi lại | Có thể là một tín hiệu rủi ro | Giám sát liên tục, suy luận đặc điểm cá nhân và sai lệch với người khuyết tật |
| **Bằng chứng xác thực mật mã** | WebAuthn assertion/chữ ký, credential ID, cờ UV/UP | Kiểm chứng authenticator đã đăng ký mà không cần lấy mẫu vân tay | Vẫn cần quản lý metadata, định danh và nhật ký sử dụng |

**Tín hiệu không phải yếu tố xác thực.** IP quen thuộc, fingerprint trình duyệt hoặc kết quả “thiết bị có vẻ an toàn” không tự chứng minh người dùng đã hoàn tất MFA. Chúng thường chỉ là **tín hiệu hỗ trợ đánh giá rủi ro**; quyền truy cập vẫn phải dựa trên authenticator và chính sách phù hợp.

### 2.1. Dữ liệu “đã băm” chưa chắc ẩn danh

Một fingerprint được băm nhưng **ổn định theo thời gian** vẫn có thể liên kết hoạt động của cùng thiết bị. Tương tự, thay tên thật bằng ID ngẫu nhiên giúp giảm lộ trực tiếp nhưng dữ liệu vẫn có thể **tái nhận dạng** nếu kết hợp lịch sử IP, vị trí hoặc sự kiện đăng nhập. Cần phân biệt **giả danh hóa (pseudonymization)** với **ẩn danh thực sự**.

### 2.2. Tín hiệu có thể không chính xác

IP không luôn chỉ ra chính xác vị trí người dùng; VPN, mạng doanh nghiệp và nhà mạng di động có thể thay đổi đường kết nối. Kích thước màn hình, ngôn ngữ trình duyệt hay tốc độ gõ cũng thay đổi vì cập nhật phần mềm, hỗ trợ tiếp cận hoặc hoàn cảnh sử dụng. Vì vậy **không nên dùng một tín hiệu yếu để kết luận gian lận hoặc khóa vĩnh viễn tài khoản**.

## 3. Passkey/WebAuthn và sinh trắc: dữ liệu đi tới đâu?

Trong nhiều thiết kế FIDO2/WebAuthn, người dùng mở khóa authenticator bằng **PIN, vân tay hoặc khuôn mặt ở thiết bị**. Authenticator sử dụng khóa riêng để ký một challenge gắn với đúng relying party (RP). Website kiểm tra **chữ ký, RP ID/origin, challenge và cờ user verification (UV)** theo chính sách; **không cần nhận ảnh khuôn mặt, mẫu vân tay hoặc PIN cục bộ**.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant RP as Website / RP
    participant Client as Trình duyệt / hệ điều hành
    participant Auth as Authenticator
    U->>RP: Yêu cầu đăng nhập
    RP-->>Client: Challenge + RP ID
    Client->>Auth: WebAuthn authentication
    Auth->>U: Xác minh cục bộ bằng PIN hoặc sinh trắc
    U-->>Auth: Hoàn tất bước tại thiết bị
    Auth-->>Client: Chữ ký + authenticator data
    Client-->>RP: Assertion WebAuthn
    RP->>RP: Xác minh chữ ký, challenge, origin, RP ID, UV
```

**Điểm cần giữ rõ:** “Website hỗ trợ đăng nhập bằng vân tay” **không đồng nghĩa** website lưu vân tay. Bên cung cấp thiết bị/hệ điều hành có thể quản lý dữ liệu sinh trắc phục vụ xác minh cục bộ; chính sách lưu trữ cụ thể phụ thuộc nền tảng và thiết bị.

### 3.1. Ba khái niệm dễ nhầm

- **User presence (UP):** có tương tác với authenticator, chẳng hạn chạm nút khóa bảo mật; không tự chứng minh danh tính người chạm.
- **User verification (UV):** authenticator đã thực hiện cơ chế xác minh người dùng cục bộ theo thiết kế, như PIN hoặc sinh trắc.
- **Loại sinh trắc cụ thể:** từ một cờ `UV=true` hợp lệ, RP **không được suy ra chắc chắn** người dùng vừa dùng vân tay, khuôn mặt hay PIN. Khả năng fallback phụ thuộc thiết bị và cấu hình.

Một ứng dụng có thể **yêu cầu UV** để đạt chính sách, nhưng không vì thế phải bắt người dùng tiết lộ ảnh sinh trắc cho RP. Nếu dùng xác minh PIN thay thế, đó có thể là phương án tiếp cận hợp lệ theo chính sách authenticator.

### 3.2. Attestation và metadata cũng liên quan quyền riêng tư

Khi đăng ký WebAuthn, một số thiết bị có thể cung cấp **attestation** hoặc thông tin loại authenticator. Những dữ liệu này hữu ích nếu tổ chức cần kiểm tra thiết bị được phép, nhưng có thể gây nguy cơ **nhận dạng/phân loại thiết bị** hoặc giảm tính riêng tư khi bị thu thập quá mức.

Không yêu cầu attestation chi tiết, số nhận dạng duy nhất hoặc metadata nhận diện cao **chỉ để hiển thị nút “Đăng nhập bằng passkey”**. Nếu chính sách tài khoản đặc quyền yêu cầu attestation, cần xác định phạm vi sử dụng, thời hạn lưu, quyền truy cập và lựa chọn phù hợp cho người dùng không có thiết bị được hỗ trợ.

### 3.3. Passkey đồng bộ không có nghĩa RP được xem dữ liệu sinh trắc

Passkey có thể gắn thiết bị hoặc được đồng bộ theo cơ chế bảo vệ của hệ sinh thái. Việc đồng bộ ảnh hưởng **quản lý khóa, backup và recovery**, không tự biến RP thành bên nhận mẫu sinh trắc. Cần phân biệt **bí mật xác thực được quản lý bởi authenticator/hệ sinh thái** với **dữ liệu được dịch vụ trực tiếp thu thập**.

## 4. Nguyên tắc privacy by design trong MFA

Trước khi thêm SDK nhận diện thiết bị, chụp ảnh khuôn mặt hoặc thu lịch sử hành vi, đội thiết kế cần trả lời **một câu hỏi cụ thể**: dữ liệu này giúp bảo vệ hành động nào mà **không thể giải quyết đủ tốt bằng phương án ít xâm lấn hơn**?

| Nguyên tắc | Câu hỏi thực hành | Cách triển khai phù hợp |
|---|---|---|
| **Mục đích rõ ràng** | Tín hiệu phục vụ phát hiện gian lận, xác thực, hay phân tích hành vi? | Không tự dùng dữ liệu chống gian lận cho quảng cáo hoặc chấm điểm năng suất |
| **Tối thiểu hóa** | Cần dữ liệu thô hay chỉ kết quả trạng thái? | Ưu tiên “thiết bị được quản lý: có/không” khi đủ, thay vì toàn bộ danh sách ứng dụng |
| **Giới hạn truy cập** | Ai được xem dữ liệu và tại sao? | Tách quyền đội bảo mật, hỗ trợ, phân tích sản phẩm và bên thứ ba |
| **Giới hạn lưu giữ** | Bao lâu tín hiệu còn hữu ích để phát hiện sự cố? | Đặt thời hạn theo loại dữ liệu, xóa/giảm độ chi tiết khi hết mục đích |
| **Minh bạch và kiểm soát** | Người dùng biết dữ liệu nào đang thu thập và cách được dùng không? | Giải thích ngắn tại thời điểm cần thiết, chính sách dễ đọc và đường hỗ trợ |
| **Bảo mật toàn vòng đời** | Dữ liệu được bảo vệ lúc truyền, lưu, phân tích, sao lưu và xóa? | TLS, mã hóa khi cần, phân quyền, audit, quản lý khóa và hủy bản sao |
| **Có thể kiểm chứng** | Làm sao chứng minh thu thập thực tế đúng với tài liệu? | Kiểm tra SDK, logs, telemetry, bên nhận và việc xóa theo vòng đời |

**Thu thập được không đồng nghĩa được phép dùng cho mọi mục đích.** Tùy khu vực và loại dữ liệu, việc xử lý có thể chịu quy định về dữ liệu cá nhân, sinh trắc và lao động. Nhóm phụ trách cần xác định **cơ sở xử lý hợp lệ**, quyền của chủ thể dữ liệu và quy định áp dụng; không mặc định chỉ cần một hộp chọn “Tôi đồng ý” là đủ, đặc biệt trong quan hệ người lao động–người sử dụng lao động.

### 4.1. Thiết lập “bản đồ dữ liệu”

Với **mỗi tín hiệu**, ghi tối thiểu:

1. **Nguồn:** trình duyệt, ứng dụng, OS, MDM, IdP, cảm biến hay bên thứ ba.
2. **Mục đích:** ví dụ chỉ để quyết định có yêu cầu step-up cho một giao dịch.
3. **Mức độ chi tiết:** giá trị gốc, dải/nhóm, kết quả rủi ro hay một cờ trạng thái.
4. **Nơi xử lý và lưu:** thiết bị, dịch vụ xác thực, hệ thống fraud, data warehouse, logs/backup.
5. **Bên nhận và quyền:** nhóm nội bộ, nhà cung cấp SDK, đội hỗ trợ, cơ quan có thẩm quyền khi áp dụng.
6. **Thời hạn và xóa:** lúc nào giảm độ chi tiết, xóa dữ liệu gốc, xóa bản sao và thu hồi quyền truy cập.

Ví dụ, nếu chỉ cần biết **thiết bị đã được đăng ký với doanh nghiệp hay chưa**, không nên yêu cầu thu thập danh bạ, ảnh cá nhân và lịch sử vị trí liên tục.

## 5. MFA thích ứng rủi ro: dùng tín hiệu để quyết định thử thách

**Adaptive/risk-based MFA** đánh giá bối cảnh để xác định khi nào cần xác thực mạnh hơn, thay vì yêu cầu mọi người làm cùng một số bước ở mọi thời điểm. Nó có thể giảm ma sát nhưng **không được biến điểm rủi ro thấp thành bằng chứng MFA mà người dùng chưa thực hiện**.

```mermaid
flowchart TD
    A[Yêu cầu đăng nhập hoặc thao tác nhạy cảm] --> B[Kiểm tra account và session]
    B --> C[Thu nhận tín hiệu tối thiểu theo mục đích]
    C --> D[Đánh giá rủi ro và độ tin cậy tín hiệu]
    D --> E{Policy yêu cầu mức nào?}
    E -- Đủ mức và đủ mới --> F[Kiểm tra quyền, cấp truy cập phù hợp]
    E -- Cần thêm bằng chứng --> G[Step-up bằng authenticator phù hợp]
    G --> H{Xác thực thành công?}
    H -- Có --> F
    H -- Không --> I[Từ chối hoặc recovery có kiểm soát]
    E -- Rủi ro không chấp nhận --> I
```

### 5.1. Mẫu đánh giá tín hiệu tối thiểu

| Nhu cầu bảo mật | Dữ liệu có thể đủ | Dữ liệu nên tránh khi không cần |
|---|---|---|
| Phát hiện đăng nhập từ môi trường khác thường | Dải vị trí địa lý gần đúng từ IP, tín hiệu thiết bị đã biết và thời gian | GPS chính xác liên tục, lịch sử di chuyển chi tiết |
| Xác định thiết bị có tuân thủ quản trị | Câu trả lời posture có kiểm chứng từ nền tảng tin cậy | Danh sách ứng dụng cá nhân hoặc tệp riêng tư |
| Yêu cầu xác minh người dùng cục bộ | WebAuthn với `userVerification` theo policy, kiểm tra cờ UV | Ảnh khuôn mặt/vân tay do website tự thu |
| Phát hiện yêu cầu đăng nhập tự động bất thường | Tốc độ, số lượng yêu cầu thất bại, mẫu tấn công ở mức tổng hợp | Ghi âm, camera hoặc hành vi gõ liên tục khi không có mục đích rõ |
| Phân biệt thiết bị đăng nhập được phép | Credential đã đăng ký và trạng thái phiên theo chính sách | Fingerprint bền vững dùng theo dõi giữa các website |

**Ví dụ:** Khi một phiên có MFA phù hợp và đủ mới, người dùng có thể xem dashboard mà không bị hỏi lại. Khi yêu cầu chuyển tiền, ứng dụng kiểm tra rủi ro và buộc xác thực lại bằng passkey nếu policy yêu cầu. Tín hiệu như IP lạ có thể **tăng yêu cầu bảo vệ**, nhưng IP quen thuộc **không thay thế chữ ký WebAuthn hoặc bằng chứng MFA bắt buộc**.

### 5.2. Khi thiếu hoặc không tin cậy tín hiệu

Người dùng có thể tắt quyền định vị, dùng VPN, trình duyệt bảo vệ fingerprinting hoặc công cụ trợ năng. Thiếu tín hiệu **không tự chứng minh gian lận**. Hệ thống có thể dùng thử thách bổ sung đạt chính sách hoặc kiểm tra khác đã được phê duyệt, thay vì ép người dùng cung cấp GPS/biometric thô.

Không tạo quy tắc như “từ chối mọi kết nối dùng trình đọc màn hình, VPN hoặc thiết bị cấu hình khác thường”. Những dấu hiệu này có thể phản ánh nhu cầu riêng tư hoặc tiếp cận hợp lệ.

### 5.3. Tách điểm rủi ro khỏi quyền truy cập

Một `risk_score=12` không phải credential. Đó là **kết quả mô hình** với sai số và dữ liệu đầu vào riêng, cần được kết hợp với **quyết định xác thực** và **phân quyền**. Không nhận một trường `trusted_device=true` từ client rồi bỏ MFA; kết quả posture/risk phải đến từ nguồn được kiểm tra và được áp dụng phía server.

## 6. Lưu trữ và truyền dữ liệu: ranh giới bảo vệ

Nếu có phương án không thu mẫu sinh trắc tại server, **ưu tiên phương án đó**. Khi hệ thống thực sự cần xử lý sinh trắc phía máy chủ (chẳng hạn dịch vụ xác minh danh tính với yêu cầu pháp lý/nghiệp vụ riêng), phải thiết kế một vòng đời dữ liệu nhạy cảm độc lập; **không đánh đồng** với đăng nhập WebAuthn có xác minh cục bộ.

### 6.1. Các lớp dữ liệu nên tách

| Kho dữ liệu | Có thể chứa | Kiểm soát chính |
|---|---|---|
| **Bản ghi credential xác thực** | Public key, credential ID, account binding, metadata cần thiết | Phân quyền, kiểm tra toàn vẹn, lifecycle/revocation |
| **Bản ghi rủi ro ngắn hạn** | Sự kiện đăng nhập, cờ thiết bị, vùng IP, quyết định challenge | Tối thiểu hóa, lưu hạn chế, tách mục đích và kiểm soát truy cập |
| **Logs và monitoring** | ID sự kiện, trạng thái, loại authenticator, lỗi tổng hợp | Không lưu secret/token/ảnh hoặc template sinh trắc |
| **Kho dữ liệu sinh trắc chuyên dụng, nếu thật sự có** | Ảnh/mẫu phục vụ đúng chức năng được xác định | Kiểm soát cực chặt, mã hóa, phân nhiệm, truy cập audit, hạn lưu/xóa |
| **Hệ thống hỗ trợ** | Mã yêu cầu, kết quả xác minh ở mức cần thiết | Không xem/nhận mẫu vân tay, PIN, private key để “giúp đăng nhập” |

Đừng đưa dữ liệu nhạy cảm qua nhiều kho chỉ vì tiện tìm kiếm: ví dụ ảnh khuôn mặt không nên xuất hiện trong **APM traces, crash reports, ticket, công cụ heatmap hoặc bản ghi phân tích hành vi**.

### 6.2. Mã hóa không tự giải quyết quyền riêng tư

Mã hóa khi truyền và khi lưu giúp giảm rủi ro lộ dữ liệu; nhưng nếu quyền **giải mã**, sao chép hoặc xuất dữ liệu quá rộng thì vẫn có thể bị lạm dụng. Cần kết hợp:

- Phân quyền tối thiểu, tách người vận hành/xem dữ liệu và kiểm toán truy cập nhạy cảm.
- Quản lý khóa độc lập, luân chuyển khóa và hạn chế môi trường giải mã.
- Tối thiểu dữ liệu ở cả bản **backup**, export, môi trường thử nghiệm và các công cụ của nhà cung cấp.
- Thời hạn xóa/thu hẹp chi tiết theo từng loại; cơ chế xác nhận dữ liệu đã hết mục đích.
- Giám sát truy cập bất thường, khả năng cô lập/thu hồi quyền và xử lý sự cố.

**Sinh trắc không thể “đổi mật khẩu” dễ dàng.** Nếu template bị lộ, thay một khóa mã hóa dữ liệu lưu trữ **không thể hoàn tác bản sao đã bị lấy**. Cần xem đây là tài sản khó thu hồi, giảm việc thu thập và giảm thời gian tồn tại ngay từ đầu.

## 7. Minh bạch với người dùng mà không lộ cơ chế phòng thủ

Thông tin giải thích nên **dễ hiểu, đúng thời điểm và không đánh lừa**. Người dùng cần biết nhóm dữ liệu gì được xử lý, vì sao, liệu có lưu ảnh/giọng nói hay không, lựa chọn thay thế, thời gian lưu và cách liên hệ để yêu cầu hỗ trợ hoặc thực hiện quyền liên quan theo quy định.

**Ví dụ thông điệp tốt khi dùng WebAuthn:**

> “Bạn có thể xác minh trên thiết bị bằng PIN hoặc sinh trắc tùy thiết bị hỗ trợ. Dịch vụ chỉ nhận kết quả xác thực mật mã cần thiết; chúng tôi không yêu cầu tải ảnh khuôn mặt hoặc mẫu vân tay lên website để đăng nhập.”

Thông điệp trên chỉ nên dùng **nếu đúng với cách triển khai thực tế**; không sao chép nó vào sản phẩm đang sử dụng SDK nhận diện khuôn mặt trên server.

**Ví dụ thông điệp tốt khi có đánh giá rủi ro:**

> “Lần đăng nhập này cần một bước xác minh bổ sung vì có dấu hiệu khác với lần sử dụng trước. Bạn có thể dùng phương tiện xác thực đã đăng ký hoặc chọn cách hỗ trợ phù hợp.”

Không hiển thị công thức chấm điểm gian lận chi tiết hoặc mọi tín hiệu nội bộ để tránh bị khai thác. Nhưng lý do chung, yêu cầu người dùng cần thực hiện và phương án hỗ trợ **nên được giải thích rõ**, thay vì chỉ báo “bạn bị từ chối” không có đường tiếp tục.

### 7.1. Không ép bật quyền nhạy cảm vô điều kiện

Nếu người dùng từ chối GPS chính xác hoặc camera, hãy xem có phương thức xác thực khác **đạt chính sách với ít dữ liệu hơn** không, như passkey/WebAuthn, khóa bảo mật ngoài hoặc xác minh trực tiếp với bộ phận hỗ trợ theo quy trình. Nếu một thao tác đặc thù thực sự đòi camera, giải thích mục đích và phạm vi rõ ràng, không âm thầm chuyển từ “đăng nhập” sang “giám sát liên tục”.

### 7.2. Tránh “lựa chọn” giả tạo

Trong môi trường lao động, học tập hoặc dịch vụ thiết yếu, việc đồng ý có thể chịu áp lực hoặc không có lựa chọn thay thế thực tế. Vì vậy cần **đánh giá cơ sở xử lý phù hợp và tính cần thiết**, không chỉ thêm một checkbox cho người dùng bấm để tiếp tục.

## 8. Khả năng tiếp cận: không được đồng nhất người dùng với một đặc điểm sinh trắc

Sinh trắc có thể thuận tiện với nhiều người nhưng **không phải phương tiện duy nhất có thể hoặc nên sử dụng**. Một số người không thể quét vân tay, khó dùng camera, có đặc điểm khuôn mặt thay đổi, gặp vấn đề giọng nói, dùng thiết bị cũ, không có quyền cài ứng dụng hoặc cần công cụ hỗ trợ tiếp cận.

| Nhu cầu/rào cản | Lỗi thiết kế thường gặp | Phương án bao trùm hơn |
|---|---|---|
| Không thể dùng vân tay | Chỉ chấp nhận một ngón tay/vân tay thành công | Cho phép PIN/khóa bảo mật/passkey khác đáp ứng policy |
| Không thể hoặc không muốn sử dụng camera | Bắt chụp ảnh khuôn mặt mỗi lần đăng nhập | Ưu tiên WebAuthn/khóa ngoài hoặc đường xác minh thay thế |
| Người dùng trình đọc màn hình | Nút MFA không có tên dễ hiểu; nội dung thay đổi không được thông báo | Nhãn đúng, thứ tự focus hợp lý, thông báo trạng thái có thể tiếp cận |
| Hạn chế vận động/thời gian thao tác | OTP hết hạn quá nhanh, nút khó thao tác | Thiết kế thời gian hợp lý, hỗ trợ paste/autofill mã và phương thức thay thế |
| Khó ghi nhớ hoặc xử lý ký tự | Bắt nhớ nhiều câu hỏi bảo mật hoặc chép mã phức tạp | Cho phép trình quản lý mật khẩu, autofill, passkey và hỗ trợ recovery |
| Thiết bị được bảo vệ riêng tư | Chặn VPN/công cụ bảo vệ fingerprinting như một dấu hiệu gian lận tuyệt đối | Dùng bước step-up khác, không kết luận sai chỉ từ thiếu tín hiệu |
| Không có smartphone cá nhân | Bắt tải ứng dụng sinh trắc của công ty lên điện thoại riêng | Xem xét khóa bảo mật chuyên dụng hoặc thiết bị do tổ chức cấp |

### 8.1. Những nguyên tắc giao diện quan trọng

- **Tên và hướng dẫn rõ:** “Dùng khóa bảo mật” và “Dùng passkey trên thiết bị này” nên dễ phân biệt; không ghi “Quét vân tay bắt buộc” nếu thiết bị còn có lựa chọn PIN.
- **Không yêu cầu thử thách ghi nhớ không cần thiết:** cho phép password manager, paste, autofill hoặc phương án xác thực không dựa vào ghi nhớ.
- **Không cản công cụ trợ năng:** nhãn điều khiển, focus, trạng thái lỗi và thông báo xác thực cần dùng được bằng bàn phím/trình đọc màn hình.
- **Thời gian và phục hồi hợp lý:** mã OTP có thời hạn bảo mật nhưng luồng cần giải thích hết hạn, cho gửi lại có kiểm soát và không khóa người dùng vì chậm thao tác hợp lệ.
- **Lỗi không tiết lộ bí mật:** thông báo đủ để sửa sai nhưng không lộ seed, token, tài khoản khác hoặc thông tin chấm điểm gian lận.
- **Đường thay thế có bảo đảm tương xứng:** nếu phương thức chính bất khả dụng, phương án thay thế phải thỏa policy và chống lạm dụng; đừng tạo đường “bỏ MFA vì người dùng gặp khó khăn”.

WCAG 2.2 có các tiêu chí về **Accessible Authentication**, trong đó chú trọng tránh buộc người dùng làm bài kiểm tra chức năng nhận thức nếu không có phương án phù hợp. Tiêu chuẩn khả năng tiếp cận **không bắt buộc mọi dịch vụ dùng một phương thức MFA cụ thể**; khi thiết kế cần đối chiếu từng tiêu chí, mức phù hợp và bối cảnh sử dụng.

### 8.2. Công bằng khi dùng sinh trắc hoặc mô hình hành vi

Sai số từ cảm biến, điều kiện ánh sáng, tiếng ồn, tình trạng sức khỏe hay cách sử dụng thiết bị có thể ảnh hưởng tỷ lệ **từ chối nhầm (false reject)** và **chấp nhận nhầm (false accept)**. Nếu một hệ thống chấm điểm rủi ro dựa trên nhịp gõ, thiết bị hỗ trợ gõ hoặc thay đổi vận động có thể tạo tín hiệu khác trước.

Đánh giá sản phẩm nên xem **tỷ lệ sai và tỷ lệ phải dùng fallback** giữa các nhóm nhu cầu tiếp cận phù hợp, bằng phương pháp bảo vệ riêng tư. Không cần thu thập các thuộc tính nhạy cảm không liên quan chỉ để cố “chứng minh mô hình công bằng”; hãy có cơ chế giải quyết khi bị từ chối nhầm, đánh giá định kỳ và hạn chế tác động đến quyền sử dụng dịch vụ.

## 9. Mô hình đe dọa cho dữ liệu thiết bị và sinh trắc

| Đe dọa | Ảnh hưởng chính | Biện pháp giảm thiểu |
|---|---|---|
| SDK thu thêm dữ liệu ngoài tài liệu | Theo dõi người dùng, rò dữ liệu sang nhà cung cấp | Kiểm tra luồng dữ liệu/SDK, giới hạn cấu hình và hợp đồng xử lý |
| Fingerprint ổn định xuyên phiên và dịch vụ | Tái nhận dạng, xây hồ sơ hành vi | Tránh ID không cần thiết; giới hạn liên kết, thời hạn và mục đích |
| Rò ảnh hoặc template sinh trắc | Mất dữ liệu nhạy cảm khó thay thế | Ưu tiên xác minh cục bộ; nếu lưu thì phân quyền/mã hóa/giới hạn chặt |
| Nhân viên truy cập dữ liệu không cần thiết | Lạm dụng thông tin vị trí hoặc hồ sơ nhạy cảm | Quyền tối thiểu, phân nhiệm, audit truy cập và cảnh báo |
| Dữ liệu chảy vào logs và backup | Tăng phạm vi bị lộ, khó xóa hoàn toàn | Redaction, cấu hình retention, kiểm tra bản sao và công cụ phụ trợ |
| Thiết bị bị chiếm | Kẻ tấn công lợi dụng phiên, đọc tín hiệu hoặc yêu cầu thiết bị dùng khóa | Bảo vệ endpoint, step-up, kiểm soát phiên và quản lý rủi ro |
| Dữ liệu rủi ro sai/thiếu | Khóa nhầm người dùng hoặc gây phân biệt đối xử | Không quyết định chỉ theo một tín hiệu; có đường thay thế/khiếu nại |
| Lạm dụng dữ liệu chống gian lận cho mục đích khác | Xâm phạm kỳ vọng riêng tư, mất lòng tin | Giới hạn mục đích, quyền truy cập và quy trình phê duyệt thay đổi |

### 9.1. Một mô hình đe dọa quan trọng: hệ thống chống gian lận tự trở thành hệ thống theo dõi

Giả sử SDK thu fingerprint, vị trí và hành vi chuột cho hàng triệu người dùng. Nếu dữ liệu có ID bền vững và sau đó được ghép với hệ thống marketing, công cụ bảo vệ đăng nhập đã bị biến thành **công cụ theo dõi xuyên mục đích**. Bảo mật không phải lý do mặc định để lưu dữ liệu vô thời hạn hoặc chia sẻ toàn bộ hồ sơ cho những bên không cần nó.

Tổ chức nên áp dụng quy trình phê duyệt cho **mục đích mới, đối tác mới, mô hình mới hoặc tăng thời hạn lưu**. Việc “đã thu thập hợp lệ cho chống gian lận” không tự cho phép sử dụng vào mọi phân tích khác.

### 9.2. Khi nghi dữ liệu sinh trắc đã bị lộ

Đầu tiên cần xác định **đã lộ chính xác loại gì**: ảnh gốc, template, bản ghi hành vi, assertion WebAuthn hay chỉ một cờ UV trong log. Các loại này **không có cùng tác động**.

Với ảnh/template sinh trắc thật sự bị lộ, cần cô lập quyền truy cập, bảo toàn chứng cứ theo quy trình, kiểm tra các bản sao, đánh giá nguy cơ tái nhận dạng và thông báo theo nghĩa vụ áp dụng. Không được nói “đã đổi khóa mã hóa nên mẫu sinh trắc bị lộ đã an toàn trở lại”. Nếu chỉ lộ metadata, cũng cần xử lý nhưng **không nói quá rằng private key hoặc vân tay đã bị đánh cắp** khi chưa có bằng chứng.

## 10. Ba tình huống thực tế và quyết định thiết kế

### Tình huống A — Cổng doanh nghiệp dùng passkey

**Yêu cầu:** Nhân viên truy cập cổng nội bộ có MFA mạnh. Đội sản phẩm đề xuất bắt chụp selfie mỗi lần vào cổng để “xác thực người thật”.

**Phân tích:** Nếu WebAuthn/passkey với user verification đáp ứng chính sách, RP có thể xác minh bằng chữ ký và các thông tin giao thức cần thiết mà không nhận ảnh selfie. Việc thêm selfie có thể **tăng thu thập dữ liệu nhạy cảm** mà không bổ sung lợi ích tương xứng. Nên ưu tiên xác thực cục bộ và phương án thay thế như PIN/khóa bảo mật theo policy.

**Kiểm tra nghiệm thu:** RP không lưu ảnh/template khuôn mặt trong quy trình đăng nhập; user verification được kiểm tra đúng; người không dùng sinh trắc vẫn có đường đăng nhập được duyệt.

### Tình huống B — Đăng nhập từ thiết bị chưa từng thấy

**Yêu cầu:** Ứng dụng phát hiện một thiết bị chưa biết và muốn yêu cầu MFA tăng cường.

**Thiết kế tốt hơn:** Thu tín hiệu vừa đủ như trạng thái credential/thiết bị đã biết, IP ở độ chi tiết phù hợp và sự kiện bất thường. Nếu rủi ro cao, yêu cầu authenticator đã đăng ký hoặc xác thực lại. Không ép GPS chính xác liên tục, không mặc định VPN là tấn công, không gắn một fingerprint theo dõi bền vững xuyên mọi dịch vụ.

**Kiểm tra nghiệm thu:** Người dùng tắt quyền định vị vẫn có phương án đăng nhập hợp lệ; các tín hiệu rủi ro không tự thay thế MFA; dữ liệu có retention và quyền truy cập rõ.

### Tình huống C — Đăng ký xác minh khuôn mặt ở bước khôi phục

**Yêu cầu:** Một dịch vụ muốn dùng video khuôn mặt khi người dùng mất toàn bộ authenticator.

**Phân tích:** Đây là **quy trình xác minh danh tính/khôi phục khác biệt** với đăng nhập WebAuthn. Phải xác định vì sao cần video, có lựa chọn thay thế hay không, cách kiểm tra tính sống/giả mạo, ai xử lý, thời hạn giữ và rủi ro sai nhận diện. Không được coi kết quả so khớp khuôn mặt là giấy phép tự động **gỡ mọi MFA và cấp quyền đặc biệt**.

**Kiểm tra nghiệm thu:** Có quy trình recovery theo mức rủi ro; ảnh/video và template không rò ra log/support; người không thể dùng camera có đường xác minh phù hợp được phê duyệt.

## 11. Đo hiệu quả bảo mật mà không tối đa hóa thu thập

Không đánh giá một hệ thống MFA chỉ bằng **số lượng thuộc tính thu được**. Nên kết hợp hiệu quả phát hiện với tác động tới người dùng và quyền riêng tư.

| Chỉ số cần theo dõi | Ý nghĩa | Lưu ý về riêng tư |
|---|---|---|
| **Tỷ lệ MFA/step-up thành công** | Người dùng hợp lệ có hoàn tất yêu cầu không? | Ưu tiên thống kê tổng hợp, không lưu lại mẫu sinh trắc |
| **Tỷ lệ từ chối nhầm và hỗ trợ** | Có khóa nhầm người dùng hợp lệ không? | Không cần xuất danh tính người dùng thành bảng xếp hạng công khai |
| **Tỷ lệ fallback theo phương thức** | PIN/khóa ngoài/recovery có đáp ứng nhu cầu tiếp cận không? | Không suy đoán người dùng có khuyết tật từ phương thức đã chọn |
| **Tỷ lệ phát hiện chiếm tài khoản** | Quyết định rủi ro có đem lại lợi ích thực tế không? | So sánh với chi phí thu thập, tránh tối ưu điểm rủi ro đơn thuần |
| **Lượng dữ liệu nhạy cảm đang lưu** | Có giữ ảnh/template/fingerprint quá mức không? | Đặt mục tiêu giảm dữ liệu gốc và thời hạn lưu |
| **Số lần truy cập trái phép dữ liệu** | Quyền và phân nhiệm có hoạt động đúng không? | Audit truy cập nhưng không sao chép dữ liệu nhạy cảm vào log |
| **Thời gian hoàn tất yêu cầu xóa/thu hồi** | Vòng đời dữ liệu và credential có được thực thi không? | Đánh giá cả backup, SDK và bên xử lý được phép |

Một mô hình chống gian lận có thể tăng tỷ lệ chặn yêu cầu bất thường nhưng cũng **tăng số người dùng hợp lệ bị từ chối**. Cần xem đồng thời hai chiều, đặc biệt với người dùng dùng công cụ trợ năng hoặc thiếu thiết bị được hệ thống dự đoán là “bình thường”.

### 11.1. Kiểm tra tác động trước khi mở rộng thu thập

Khi định thu ảnh hoặc mẫu sinh trắc mới, thực hiện đánh giá quyền riêng tư/rủi ro với câu hỏi: dữ liệu đó có thật sự cần, có phương án mật mã ít xâm lấn, dữ liệu có thể liên kết tới ai, hậu quả khi lộ là gì, ai chịu trách nhiệm, và cách hỗ trợ người bị từ chối nhầm ra sao? Với xử lý nguy cơ cao, cần xem xét hình thức **đánh giá tác động bảo vệ dữ liệu** theo các quy định áp dụng.

Đánh giá cần dựa trên **luồng dữ liệu thực tế**: SDK thu thập gì, gửi tới hostname nào, dữ liệu có được giữ trong công cụ quan sát lỗi, backup và nhà cung cấp phụ hay không. Không chỉ đọc bản mô tả marketing.

## 12. Bảng kiểm thử âm và kiểm tra trải nghiệm

Chỉ kiểm thử trong **môi trường được phép** với dữ liệu giả lập; không thu sinh trắc thật của người khác để làm lab.

| Ca thử | Mô phỏng | Kết quả mong đợi |
|---|---|---|
| 1. Tắt GPS | Người dùng từ chối vị trí chính xác | Không mặc định chặn vĩnh viễn; có phương án xác thực phù hợp |
| 2. Dùng VPN | IP thay đổi so với đăng nhập cũ | Không suy ngay là gian lận; step-up theo policy nếu cần |
| 3. Bật trình đọc màn hình | Điều hướng toàn bộ luồng MFA bằng bàn phím và screen reader | Nhãn/focus/thông báo lỗi sử dụng được |
| 4. Không thể dùng vân tay | Authenticator còn PIN/khóa phù hợp | Người dùng có phương án đã được phê duyệt |
| 5. Giảm tốc độ thao tác | Người dùng nhập OTP chậm | Luồng có xử lý mã hết hạn và thử lại an toàn; không gây khóa vô lý |
| 6. Client tự gửi `trusted_device=true` | Sửa cờ tin cậy phía trình duyệt | Server không bỏ MFA nếu không có bằng chứng từ nguồn tin cậy |
| 7. Fingerprint mới nhưng credential đúng | Thay trình duyệt/thiết bị hợp lệ | Không gán mức gian lận chắc chắn từ fingerprint; kiểm tra đúng MFA |
| 8. SDK thu dữ liệu ngoài mục đích | Telemetry thử nghiệm chứa danh bạ hoặc ảnh | Phát hiện, chặn gửi, điều tra cấu hình/nhà cung cấp |
| 9. Ảnh xuất hiện trong crash report | Mô phỏng lỗi của luồng xác minh danh tính | Dữ liệu nhạy cảm được loại/redact, quyền truy cập bị giới hạn |
| 10. Token session bị lộ | Giả lập credential phiên trong lab | Cơ chế thu hồi/giám sát hoạt động; không dựa vào việc người dùng dùng sinh trắc |
| 11. Thay đổi mục đích xử lý | Đội marketing muốn dùng fingerprint đăng nhập | Không tự tái sử dụng; cần đánh giá và phê duyệt mục đích riêng |
| 12. Hết thời hạn lưu | Bản ghi rủi ro và dữ liệu phụ đã hết mục đích | Xóa/giảm độ chi tiết theo chính sách, kể cả các hệ thống phụ |

**Điều kiện đạt:** Người dùng hợp lệ có phương án xác thực được tiếp cận, tín hiệu rủi ro không bị nhầm thành yếu tố MFA, không có dữ liệu sinh trắc thô phát tán ngoài phạm vi cần thiết, và quyết định thu thập/lưu/xóa có thể kiểm tra được.

## 13. Bài tập tự kiểm tra có đáp án

### Bài 1 — Website yêu cầu vân tay để dùng passkey

**Đề:** Website lưu ảnh vân tay của người dùng để “đối chiếu với FIDO2” mỗi lần đăng nhập.

**Đáp án:** Trong WebAuthn thông thường, RP **không cần lưu mẫu vân tay**. Authenticator xử lý xác minh cục bộ và trả bằng chứng mật mã. Cần kiểm tra đúng challenge, chữ ký, RP ID/origin, UV/UP và chính sách; tránh thu mẫu không cần thiết.

### Bài 2 — Hash của fingerprint có phải ẩn danh?

**Đề:** Hệ thống băm tổ hợp thuộc tính trình duyệt và sử dụng cùng hash để nối hành vi trên nhiều ứng dụng, rồi gọi dữ liệu đó “đã ẩn danh”.

**Đáp án:** Không đủ cơ sở. Hash ổn định có thể **liên kết phiên và tái nhận dạng**. Cần xét cách gắn ID, khả năng nối dữ liệu, mục đích và retention; không đồng nhất băm với ẩn danh.

### Bài 3 — Sinh trắc không dùng được

**Đề:** Người dùng không thể quét vân tay, nhưng tài khoản yêu cầu WebAuthn có user verification.

**Đáp án:** Kiểm tra authenticator có thể dùng **PIN hoặc cơ chế UV được hỗ trợ** hay không, hoặc cung cấp authenticator khác đáp ứng chính sách. Không nhất thiết buộc cung cấp dữ liệu sinh trắc thô cho website để đạt cùng mục tiêu xác thực.

### Bài 4 — IP lạ có phải chắc chắn là chiếm tài khoản?

**Đề:** Người dùng chuyển sang mạng di động/VPN, IP đổi. Hệ thống muốn khóa vĩnh viễn account và yêu cầu tải giấy tờ tùy thân.

**Đáp án:** IP chỉ là **tín hiệu không chắc chắn**. Xem xét thêm bối cảnh, có thể yêu cầu MFA phù hợp, bảo vệ trước tấn công thực sự và đưa ra đường hỗ trợ an toàn. Không áp dụng thu thập tài liệu nhạy cảm chỉ vì IP thay đổi.

### Bài 5 — Nhà cung cấp chống gian lận muốn giữ video vô hạn

**Đề:** SDK xác minh khuôn mặt yêu cầu lưu video và template không giới hạn thời gian để “cải thiện mô hình”.

**Đáp án:** Cần tách mục đích xác minh khỏi mục đích huấn luyện, đánh giá tính cần thiết/cơ sở xử lý, thời hạn giữ, quyền bên nhận và lựa chọn ít xâm lấn. Không mặc định sự đồng ý cho recovery đồng nghĩa chấp thuận dùng vô hạn dữ liệu cho mục đích khác.

### Bài 6 — UV là vân tay?

**Đề:** Log của RP ghi `UV=true` sau đăng nhập WebAuthn. Nhóm phân tích kết luận người đó đã quét vân tay.

**Đáp án:** Không thể suy như vậy. **UV có thể đến từ PIN hoặc sinh trắc** theo authenticator. Log nên ghi bằng chứng cần thiết cho bảo mật, tránh suy ra thuộc tính sinh trắc hoặc đặc điểm cá nhân không được chứng minh.

## 14. Checklist rà soát thiết kế MFA tôn trọng quyền riêng tư

- [ ] Đã phân biệt **tín hiệu rủi ro**, **định danh thiết bị**, **template sinh trắc** và **bằng chứng MFA mật mã**.
- [ ] Có mục đích cụ thể và cơ sở xử lý phù hợp cho từng loại dữ liệu; không thu “phòng khi cần”.
- [ ] Dùng dữ liệu **ít nhạy cảm nhất** mà vẫn đủ cho kiểm soát bảo mật.
- [ ] Khi dùng WebAuthn, RP xác minh **assertion/UV** thay vì yêu cầu ảnh hoặc mẫu sinh trắc không cần thiết.
- [ ] Không suy từ `UV=true` rằng người dùng đã dùng vân tay hoặc một loại sinh trắc cụ thể.
- [ ] Device fingerprint/ID bền vững có được đánh giá nguy cơ theo dõi, liên kết và tái nhận dạng.
- [ ] Rõ nguồn tín hiệu, bên xử lý, nơi lưu, thời hạn và quy trình xóa kể cả ở logs/backup.
- [ ] Không lưu password, OTP, private key, session token, ảnh/template sinh trắc trong logs hoặc ticket phổ thông.
- [ ] Tín hiệu rủi ro chỉ **hỗ trợ quyết định step-up**, không tự thay thế yếu tố MFA hoặc phân quyền.
- [ ] Có phương án với người không dùng camera, vân tay, điện thoại riêng, GPS hoặc không thể thao tác nhanh.
- [ ] Luồng đăng nhập dùng được với bàn phím, trình đọc màn hình, autofill/paste và hướng dẫn lỗi dễ hiểu.
- [ ] Hạn chế từ chối nhầm; có quy trình hỗ trợ mà không âm thầm gỡ yêu cầu MFA mạnh.
- [ ] Chính sách quyền riêng tư và thông điệp giao diện **phù hợp luồng dữ liệu thực tế**, không hứa “không lưu sinh trắc” nếu có SDK lưu nó.
- [ ] SDK, hợp đồng nhà cung cấp và sự thay đổi mục đích xử lý được rà soát định kỳ.
- [ ] Có kế hoạch cô lập và xử lý nếu dữ liệu sinh trắc, fingerprint hoặc tín hiệu nhạy cảm bị lộ.

## 15. Tài liệu tham khảo và tổng kết

- [W3C — Web Authentication (WebAuthn) Level 3](https://www.w3.org/TR/webauthn-3/): public-key credential, xác minh cục bộ, user presence/user verification, attestation và các xem xét quyền riêng tư.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): đặc tính authenticator, sinh trắc, quản lý phiên và mức bảo đảm xác thực.
- [W3C — Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/): nguyên tắc tiếp cận, tiêu chí Accessible Authentication và tương tác dành cho nhiều nhóm người dùng.
- [NIST — Privacy Framework](https://www.nist.gov/privacy-framework): khuôn khổ quản lý rủi ro quyền riêng tư theo vòng đời xử lý dữ liệu.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, kiểm soát đăng nhập và thông báo lỗi.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): giới hạn nội dung log nhạy cảm, audit và bảo vệ thông tin.
- [OWASP — Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): bảo vệ dữ liệu lưu trữ và quản lý khóa.

Khi triển khai thực tế, cần đối chiếu các **phiên bản tiêu chuẩn, quy định về dữ liệu cá nhân và cam kết cụ thể của nhà cung cấp**. Các ví dụ trong bài mô tả cách đánh giá và lựa chọn thiết kế, không phải kết luận pháp lý cho mọi quốc gia hoặc một cấu hình mặc định phù hợp mọi hệ thống.

**Kết luận:** Thu thập thêm tín hiệu thiết bị hay dữ liệu sinh trắc **không tự làm MFA an toàn hơn**. Tín hiệu thiết bị hữu ích khi được giới hạn để đánh giá rủi ro, còn xác minh sinh trắc trong passkey/WebAuthn thường diễn ra **cục bộ** và RP chỉ cần bằng chứng mật mã. Thiết kế tốt phải tối thiểu hóa dữ liệu, giới hạn mục đích và thời hạn lưu, bảo vệ quyền người dùng, không theo dõi vượt nhu cầu và luôn có phương án tiếp cận an toàn cho người không sử dụng được sinh trắc.
