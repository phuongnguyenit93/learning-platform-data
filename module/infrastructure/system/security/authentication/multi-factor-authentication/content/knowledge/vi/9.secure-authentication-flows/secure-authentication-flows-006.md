# Phân biệt xác thực đăng nhập và xác nhận nội dung giao dịch

Một người đăng nhập bằng passkey, vân tay hoặc mật khẩu kết hợp mã OTP. Dịch vụ xác nhận họ có quyền sử dụng tài khoản và tạo một phiên. Nhưng ngay sau đó, có một yêu cầu chuyển **5.000.000 VND** đến người nhận mới. **Việc đã đăng nhập không tự chứng minh người đó muốn thực hiện khoản chuyển tiền ấy**, càng không chứng minh họ đã nhìn thấy và đồng ý đúng **số tiền, người nhận và tài khoản nguồn**.

Phân biệt hai loại bằng chứng là nền tảng của luồng xác thực an toàn:

- **Xác thực đăng nhập (login authentication):** chứng minh người yêu cầu truy cập kiểm soát danh tính hoặc authenticator đã đăng ký, ở mức bảo đảm và thời điểm nhất định.
- **Xác nhận nội dung giao dịch (transaction confirmation/authorization):** chứng minh một người có thẩm quyền **đã xem và đồng ý với hành động cụ thể, trên đúng dữ liệu cốt lõi**, trước khi hệ thống thực thi.

Bài thuộc chương **Thiết kế luồng xác thực an toàn** của module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Nội dung là **kiến thức an toàn thông tin tổng quát**, không phụ thuộc ngôn ngữ lập trình, framework, ứng dụng ngân hàng hay dịch vụ định danh cụ thể.

Sau bài này, người học có thể:

1. Tách biệt **xác thực danh tính, quyền thực hiện, mức bảo đảm của phiên và ý định giao dịch**.
2. Nhận diện vì sao “MFA đã qua” không đồng nghĩa “giao dịch đã được người dùng chấp thuận”.
3. Thiết kế luồng xác nhận theo **đúng loại hành động, đối tượng, giá trị, phiên, thời hạn và phiên bản dữ liệu**.
4. Phân tích các đe dọa như **chiếm phiên, thay dữ liệu sau xác nhận, chuyển tiếp OTP, phê duyệt mù quáng và giả giao diện**.
5. Hiểu **giới hạn của WebAuthn, TOTP và push** khi dùng làm bằng chứng xác nhận nội dung.
6. Đề xuất kiểm thử và ghi nhận bằng chứng đủ để điều tra, nhưng không làm lộ dữ liệu xác thực.

## 1. Xác thực, phân quyền và xác nhận ý định là ba việc khác nhau

Một hệ thống xử lý hành động quan trọng phải trả lời **ba câu hỏi riêng**:

| Câu hỏi | Hoạt động | Bằng chứng hoặc kiểm tra |
| --- | --- | --- |
| **Ai đang truy cập?** | Authentication | Authenticator, chữ ký WebAuthn, mật khẩu/OTP, thời điểm và mức bảo đảm |
| **Người đó được làm gì?** | Authorization | Vai trò, tài nguyên, hạn mức, phạm vi quyền, điều kiện nghiệp vụ |
| **Người đó muốn thực hiện chính xác việc gì?** | Transaction confirmation | Nội dung được hiển thị và xác nhận, yêu cầu đang chờ, ràng buộc vào đúng nội dung sẽ thực thi |

Ví dụ một quản trị viên đăng nhập thành công bằng khóa bảo mật:

- Điều này có thể **chứng minh danh tính phiên**.
- Quy tắc quyền hạn quyết định họ **có quyền cấp vai trò** hay không.
- Phần xác nhận hành động phải làm rõ họ đang **cấp vai trò nào, cho tài khoản nào, trong phạm vi nào**.

Không nên dùng một nút **“Đồng ý”** không có ngữ cảnh để thay thế cả ba kiểm tra. Ngược lại, không phải mọi thao tác cũng cần yêu cầu xác nhận giao dịch riêng: chính sách phải dựa trên **tác động và rủi ro**.

### MFA không tự giải quyết ý định

MFA kết hợp bằng chứng thuộc những nhóm như **kiến thức, sở hữu, sinh trắc học**, hoặc một authenticator mật mã có cơ chế user verification phù hợp. Những bằng chứng đó giúp trả lời **ai đang xác thực**, nhưng **không tự mã hóa danh sách giao dịch mà người đó đã đọc và đồng ý**.

Đây là giới hạn của bài toán, không phải một lỗi mặc định của MFA.

## 2. Hai luồng nhìn gần giống nhưng mục tiêu khác nhau

| Thành phần | Đăng nhập | Xác nhận giao dịch |
| --- | --- | --- |
| Mục tiêu | Cấp hoặc làm mới **phiên truy cập** | Cho phép **một hành động cụ thể** |
| Đối tượng | Danh tính, authenticator, dịch vụ | Hành động, tài nguyên, giá trị, đối tượng nhận |
| Nội dung hiển thị | Dịch vụ và yêu cầu đăng nhập | **Từng chi tiết quyết định**: ví dụ số tiền, người nhận |
| Bằng chứng cần kiểm | Challenge/credential/OTP và chính sách xác thực | Quyền, độ mới xác thực, **nội dung đã chấp thuận** và trạng thái yêu cầu |
| Hệ quả | Có session/token với quyền phù hợp | Thay đổi dữ liệu, chuyển tiền, thêm người nhận, cấp quyền |
| Giới hạn tái sử dụng | Theo vòng đời phiên và chính sách tái xác thực | Thường **rất hẹp**: một giao dịch hoặc một phạm vi đã xác định |

### Ví dụ sai

Người dùng nhập đúng TOTP sau khi bấm “Xác minh”. Server ghi **mfa_passed = true** rồi cho phép mọi giao dịch trong thời gian dài.

Rủi ro: một client độc hại có thể cố lợi dụng trạng thái đó để gửi **lệnh khác**, với người nhận hoặc số tiền khác, mà không có bằng chứng người dùng đã thấy nội dung mới.

### Ví dụ đúng về nguyên tắc

Server tạo **một yêu cầu đang chờ (pending transaction)** cho đúng người nhận và số tiền, hiển thị dữ liệu chính xác, yêu cầu xác nhận với mức bảo đảm phù hợp, rồi **chỉ thực thi chính yêu cầu đó** nếu nội dung, quyền và bằng chứng vẫn còn hợp lệ.

**Mấu chốt:** chứng minh **quyền dùng phiên** và chứng minh **sự đồng ý với nội dung thực thi** không thể đánh đồng.

## 3. Những hành động cần xác nhận nội dung

Không chỉ có chuyển tiền. Bất kỳ hành động nào có hậu quả lớn hoặc khó đảo ngược đều có thể cần lớp xác nhận có ngữ cảnh:

| Nhóm | Ví dụ | Nội dung thiết yếu phải rõ |
| --- | --- | --- |
| **Thanh toán** | Chuyển khoản, thanh toán hóa đơn, rút tài sản | Số tiền, tiền tệ, tài khoản nguồn, người nhận, phí quan trọng |
| **Đổi kênh khôi phục** | Thay email/số điện thoại dùng phục hồi | Kênh cũ, kênh mới, hệ quả tới đăng nhập |
| **Thay bảo mật** | Tắt MFA, thêm passkey, đổi mật khẩu | Loại thay đổi, authenticator/kênh bị ảnh hưởng |
| **Cấp đặc quyền** | Thêm quản trị viên, đổi vai trò | Người được cấp, vai trò, phạm vi, thời hạn |
| **Ủy quyền ứng dụng** | Cấp OAuth scope cho ứng dụng khác | Danh tính ứng dụng, quyền yêu cầu, dữ liệu truy cập |
| **Xuất hoặc xóa dữ liệu** | Tải dữ liệu lớn, xóa vĩnh viễn | Tập dữ liệu, phạm vi, hậu quả/khả năng hoàn tác |
| **Đổi cấu hình vận hành** | Tắt giám sát, thay khóa, sửa chính sách | Tài nguyên và phạm vi tác động |

Ngưỡng và biện pháp cụ thể phụ thuộc nghiệp vụ/pháp lý. **Không phải mọi giao dịch nhỏ đều phải dùng cùng mức xác nhận như quản trị đặc quyền**, nhưng mọi giao dịch đã được xác nhận phải được thực thi **đúng nội dung mà chính sách yêu cầu xác nhận**.

## 4. Mô hình đe dọa: phiên hợp lệ nhưng giao dịch sai ý định

Giả định tình huống: kẻ tấn công có thể **điều khiển một phiên đã được xác thực**, hoặc khiến người dùng xác thực một hành động khác với điều họ tưởng. Điều đó khác với việc kẻ tấn công đánh cắp mật khẩu rồi không vượt được MFA.

Các tài sản cần bảo vệ:

- Phiên đăng nhập và token.
- Thông tin giao dịch trước khi xác nhận.
- Quyền và hạn mức của tài khoản.
- Kết quả xác thực tăng cường nếu có.
- Trạng thái giao dịch: đang chờ, được chấp thuận, thực thi, từ chối.
- Nhật ký kiểm toán và khả năng hoàn tác/phản ứng sự cố.

~~~mermaid
flowchart TD
    A[Người dùng đã đăng nhập] --> B[Soạn hành động cụ thể]
    B --> C[Server chuẩn hóa và kiểm quyền]
    C --> D[Hiển thị nội dung cần xác nhận]
    D --> E[Step-up hoặc xác nhận theo chính sách]
    E --> F{Bằng chứng đúng giao dịch?}
    F -- Không --> G[Từ chối, hủy hoặc xác minh lại]
    F -- Có --> H[Kiểm nội dung bất biến và quyền lần cuối]
    H --> I{Còn hợp lệ?}
    I -- Không --> G
    I -- Có --> J[Thực thi đúng một lần]
    J --> K[Ghi audit và thông báo]
~~~

### Điểm kẻ tấn công có thể nhắm

1. **Trước hiển thị:** sửa dữ liệu yêu cầu ở client hoặc qua một thành phần không tin cậy.
2. **Trong hiển thị:** thay thông điệp để người dùng tưởng đang phê duyệt đăng nhập thay vì chuyển tiền.
3. **Trong xác minh:** lừa nhập OTP hoặc phê duyệt push cho giao dịch của kẻ khác.
4. **Sau xác minh:** đổi người nhận/số tiền nhưng vẫn dùng kết quả xác thực cũ.
5. **Khi thực thi:** dùng cùng một phê duyệt hai lần hoặc vượt hạn mức do xử lý đồng thời.
6. **Sau thực thi:** che dấu vết, tạo token/quyền mới hoặc ngăn thông báo.

Mô hình này cho thấy chỉ tăng sức mạnh đăng nhập **không thay thế** kiểm soát tính toàn vẹn giao dịch.

## 5. Ví dụ xuyên suốt: chuyển tiền tới người nhận mới

Giả sử người dùng muốn chuyển **2.500.000 VND** từ tài khoản **A-001** sang **B-002**. Đây là dữ liệu minh họa, không phải tài khoản thật.

### Nội dung nghiệp vụ cần xác nhận

~~~yaml
transaction:
  id: "tx-EXAMPLE-01"
  kind: "transfer"
  source_account: "A-001"
  beneficiary_account: "B-002"
  amount: "2500000"
  currency: "VND"
  fee: "0"
  state: "pending_confirmation"
~~~

Khi hiển thị, hệ thống nên trình bày rõ:

> Bạn đang chuyển **2.500.000 VND** từ **A-001** đến **B-002**. Chỉ xác nhận nếu chính bạn vừa tạo yêu cầu và các thông tin đều đúng.

**Không được hiển thị B-002 nhưng thực thi C-999.** Cũng không được xem xác minh “đăng nhập thành công” là bằng chứng người dùng đã duyệt B-002.

### Bốn bước kiểm tra độc lập

1. **Tài khoản:** phiên thuộc đúng chủ thể có quyền với A-001.
2. **Quyền:** tài khoản được phép chuyển số tiền trong hạn mức, tới người nhận này.
3. **Bằng chứng xác nhận:** đáp ứng yêu cầu xác thực/step-up và gắn với **tx-EXAMPLE-01**.
4. **Tính nhất quán:** nội dung thực thi **khớp phiên bản đã được người dùng xác nhận**.

Nếu bất kỳ điều kiện nào không đạt, giao dịch chưa được phép hoàn tất.

## 6. Ràng buộc giao dịch: chính xác phải gắn những gì?

**Transaction binding** là việc làm cho kết quả xác nhận chỉ hợp lệ với **một tập dữ liệu giao dịch đã xác định**.

Tùy nghiệp vụ, tập dữ liệu này có thể gồm:

- **Action type:** chuyển tiền, đổi người nhận, tạo API token, cấp quyền.
- **Subject/account:** tài khoản yêu cầu và phạm vi quyền.
- **Destination:** người nhận, tài nguyên bị đổi hoặc người được cấp quyền.
- **Quantity/value:** số tiền, tiền tệ, hạn mức, đơn vị, ngày hiệu lực.
- **Material terms:** phí, thời hạn, quyền truy cập dữ liệu, điều kiện không thể đảo ngược.
- **Transaction ID và phiên bản dữ liệu:** để gắn với một yêu cầu cụ thể.
- **Session/principal và policy:** người và phương thức được phép xác nhận.
- **Thời hạn cùng trạng thái:** pending, approved, executed, canceled, expired.

Một số chi tiết **không có ý nghĩa quyết định** (ví dụ vị trí nút trên giao diện) không cần đưa vào dữ liệu giao dịch. Ngược lại, thay **một ký tự trong tài khoản người nhận** có thể thay bản chất hành động và phải vô hiệu phê duyệt cũ.

### Không ràng buộc chỉ bằng giao diện

Một hộp thoại hiển thị số tiền là **biện pháp cho người dùng đọc**, chưa chứng minh server sẽ thực thi chính số đó. Server phải có cơ chế ràng buộc dữ liệu đã hiển thị/xác nhận với dữ liệu dùng khi commit.

Không đặt **số tiền/người nhận chỉ trong hidden input do client kiểm soát** rồi tin rằng chúng không thể đổi.

## 7. Chuẩn hóa dữ liệu trước khi xác nhận

Để kiểm giao dịch không bị thay thế, hệ thống cần thống nhất **cách biểu diễn dữ liệu cốt lõi**.

Ví dụ các biểu diễn:

- **2.500.000 VND**
- **2500000 VND**
- **2,500,000 VND**

có thể cùng là một giá trị tiền, nhưng nếu hệ thống so chuỗi chưa chuẩn hóa, có thể xuất hiện lỗi khác nhau giữa giá trị **được xem**, **được xác nhận** và **được thực thi**.

Những nguyên tắc:

1. Dùng **đơn vị tiền, mức làm tròn và kiểu số chính xác** phù hợp nghiệp vụ; tránh sai lệch số tiền do phép tính dấu phẩy động.
2. Chuẩn hóa và xác minh **định danh người nhận**, không chỉ tên hiển thị có thể trùng.
3. Xử lý thống nhất mã tiền tệ, tài khoản nguồn, phí và phiên bản điều khoản.
4. Đề phòng nhầm lẫn ký tự trong tên hoặc định danh người nhận; hiển thị phần nhận diện có ý nghĩa.
5. Giữ một **snapshot giao dịch đã chuẩn hóa** trên server; nếu dùng hash, cần định nghĩa chính xác phép tuần tự hóa/canonicalization.
6. Bất kỳ thay đổi nào của dữ liệu **có ảnh hưởng tới quyết định** đều phải làm mất hiệu lực phê duyệt trước đó.

### Hash giao dịch có giải quyết hết không?

Hàm băm có thể giúp server phát hiện nội dung đã thay đổi:

~~~text
digest = SHA-256(canonical_transaction_bytes)
~~~

Nhưng **hash không chứng minh người dùng đã nhìn thấy dữ liệu rõ ràng và đáng tin**. Nó chỉ giúp kiểm rằng hai bộ byte được so là giống nhau. Nếu trình duyệt bị mã độc sửa nội dung hiển thị nhưng server dùng snapshot khác, một hash đúng trên server vẫn có thể phản ánh **giao dịch mà người dùng không chủ ý**.

Cần cả **ràng buộc dữ liệu phía server** và **giao diện xác nhận nội dung đáng tin** theo mức rủi ro.

## 8. Luồng xác nhận an toàn với pending transaction

Một mô hình vận hành phổ biến là tạo **pending transaction** rồi chuyển trạng thái có kiểm soát.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Client
    participant S as Dịch vụ giao dịch
    participant A as Authenticator
    U->>C: Nhập giao dịch
    C->>S: Gửi dữ liệu
    S->>S: Chuẩn hóa, kiểm quyền, tạo pending transaction
    S-->>C: Thông tin cốt lõi để người dùng kiểm tra
    U->>C: Chọn xác nhận
    S->>A: Challenge/step-up gắn với pending ID và policy
    A-->>U: Yêu cầu xác minh đúng ngữ cảnh
    U->>A: Xác minh/phê duyệt
    A-->>S: Phản hồi xác thực
    S->>S: Kiểm bằng chứng và nội dung chưa đổi
    S->>S: Kiểm lại quyền, hạn mức, trạng thái
    S->>S: Chuyển trạng thái và thực thi đúng một lần
    S-->>U: Kết quả và thông báo
~~~

Các giai đoạn:

**Giai đoạn 1 – Khởi tạo.** Server chuẩn hóa dữ liệu và xác minh người dùng có quyền đề nghị hành động.

**Giai đoạn 2 – Hiển thị.** Giao diện cho biết chính xác nội dung cốt lõi sẽ được thực hiện. Không che chi tiết quan trọng dưới một nhãn “Xác minh”.

**Giai đoạn 3 – Xác thực hoặc xác nhận.** Theo chính sách, người dùng sử dụng authenticator phù hợp; kết quả liên kết với **pending ID**, phiên và phiên bản dữ liệu.

**Giai đoạn 4 – Thực thi.** Server kiểm lại các điều kiện, chuyển trạng thái **nguyên tử**, không dùng dữ liệu mới do client tự gửi để thay thế giao dịch đã duyệt.

**Giai đoạn 5 – Hậu kiểm.** Ghi nhận kết quả, thông báo và cung cấp cơ chế rà soát/đối soát hoặc hủy theo khả năng của nghiệp vụ.

### Các trạng thái nên rõ ràng

~~~text
draft
  |
  v
pending_confirmation
  |           |             |
  |           |             +--> expired
  |           +-----------------> canceled
  |
  v
confirmed
  |
  v
executing
  |            |
  v            v
completed     failed / requires_reconciliation
~~~

Không được xem **pending** là **đã thực thi**, hoặc xem **người dùng đã nhập OTP** là kết quả thực thi thành công.

## 9. Step-up authentication có vai trò gì?

**Step-up authentication** yêu cầu bằng chứng **mới hơn hoặc mạnh hơn** ở thời điểm người dùng chuẩn bị thực hiện hành động nhạy cảm. Nó có thể cần thiết khi:

- Phiên đã tồn tại lâu hoặc mức xác thực ban đầu thấp.
- Hành động có hậu quả lớn.
- Có dấu hiệu rủi ro thiết bị, phiên hoặc hành vi.
- Người dùng muốn thay MFA, kênh khôi phục hoặc quyền quản trị.
- Quy định/ngành yêu cầu xác thực mạnh hơn cho thao tác cụ thể.

Nhưng cần phân biệt:

- **Reauthentication:** kiểm lại danh tính; có thể dùng cùng mức phương thức.
- **Step-up:** nâng hoặc làm mới mức bảo đảm theo yêu cầu hành động.
- **Transaction confirmation:** gắn sự chấp thuận với **đúng nội dung hành động**.

**Một bước step-up thành công vẫn chưa chắc là transaction confirmation.** Nếu user verification chỉ nói “Bạn có muốn đăng nhập không?”, nó không xác minh người dùng đã đồng ý với khoản chuyển tiền hay quyền cấp cho ứng dụng.

### Khi nào có thể sử dụng lại bằng chứng xác thực?

Chính sách có thể cho phép một phiên **đủ mạnh và đủ mới** thực hiện một số hành động trong phạm vi cho phép. Điều đó không đồng nghĩa mọi xác minh được cấp một **quyền chung để duyệt mọi giao dịch**.

Đối với hành động khó đảo ngược, nên ưu tiên **phạm vi rất hẹp** và xác nhận nội dung cụ thể, kể cả khi phiên đăng nhập trước đó đã đạt MFA mạnh.

## 10. OTP dùng một lần không tự ràng buộc nội dung

Một mã TOTP hoặc SMS OTP có thể giúp xác nhận người dùng kiểm soát một phương tiện đã đăng ký, nhưng **mã nhập tay không tự có thông tin về người nhận hoặc số tiền**.

Ví dụ:

- Trang đăng nhập yêu cầu mã OTP.
- Giao dịch chuyển tiền cũng yêu cầu một mã OTP.
- Người dùng chỉ thấy dòng **“Nhập mã để tiếp tục”**.

Người dùng có thể tưởng họ đang xác minh đăng nhập, trong khi server dùng mã cho một giao dịch. Cùng một kiểu giao diện không đủ để biểu đạt **ý định**.

### OTP có ràng buộc theo giao dịch

Một dịch vụ có thể phát mã riêng cho một **pending transaction**, gắn mã với ID, thời hạn và nội dung đã chuẩn hóa trên server. Đây là cải thiện vì **mã của giao dịch A không thể tự dùng cho giao dịch B**.

Nhưng hai điều vẫn phải tách:

1. **Verifier chứng minh mã đúng với giao dịch nào?**
2. **Người dùng có thực sự xem và hiểu giao dịch ấy không?**

Một trang giả hoặc cuộc gọi lừa đảo vẫn có thể khiến người dùng **cung cấp mã dành cho một giao dịch không mong muốn**. Cơ chế này có thể giảm nhầm luồng/replay nhưng **không mặc nhiên thành phishing-resistant authentication hoặc chứng minh ý định không thể tranh cãi**.

### SMS và email còn có rủi ro riêng

SMS chịu ảnh hưởng bởi **SIM swap, chuyển hướng tin nhắn và thay số**. Mã qua email phụ thuộc **mức bảo vệ mailbox/phiên email** và có thể không phải yếu tố độc lập. Cần bảo vệ **kênh đăng ký, thay đổi và recovery**, không chỉ độ dài mã.

## 11. Push approval: xác minh đăng nhập hay phê duyệt giao dịch?

Một yêu cầu push **“Approve/Deny”** có thể dễ bị nhầm nếu người dùng đồng thời đăng nhập và thực hiện các thao tác khác nhau.

| Lời nhắc | Người dùng biết được gì? | Vấn đề |
| --- | --- | --- |
| **“Bạn có muốn chấp nhận không?”** | Gần như không biết hành động | Quá mơ hồ |
| **“Đăng nhập vào dịch vụ X?”** | Có ngữ cảnh đăng nhập | Chưa xác nhận giao dịch |
| **“Chuyển 2.500.000 VND đến B-002?”** | Có thông tin giao dịch cốt lõi | Còn phải đảm bảo server ràng buộc đúng nội dung |
| **“Cho ứng dụng Y đọc email và tệp?”** | Có phạm vi ủy quyền | Cần đảm bảo ứng dụng/scopes được kiểm chứng và policy cho phép |

**Number matching** giảm nguy cơ bấm chấp nhận mù quáng trong nhiều luồng MFA, nhưng **không tự chứng minh nguồn gốc website hoặc nội dung giao dịch**. Nếu người dùng đang tương tác với trang giả, họ vẫn có thể bị dụ xác nhận challenge của kẻ tấn công.

### Chống push fatigue

- Giới hạn số yêu cầu phê duyệt chưa hoàn tất.
- Cho từ chối và báo cáo **“Không phải tôi”**.
- Hiển thị loại hành động, ngữ cảnh, thời gian và dữ liệu quan trọng.
- Không lặp push vô hạn khi người dùng đã từ chối.
- Phát hiện chấp nhận sau nhiều lần từ chối và dấu hiệu đăng nhập bất thường.

Không giao toàn bộ trách nhiệm cho người dùng; hệ thống phải **không cấp quyền** khi challenge sai, hết hạn, bị từ chối hoặc không đúng giao dịch.

## 12. WebAuthn/FIDO2: chống phishing nhưng không tự ký nội dung giao dịch

**WebAuthn** dùng **khóa riêng** của authenticator để ký một phản hồi gắn với **challenge** và thông tin dịch vụ. Về nguyên lý, một assertion được ký trên:

~~~text
authenticatorData || SHA-256(clientDataJSON)
~~~

Trong đó:

- **clientDataJSON** chứa loại thao tác, challenge và **origin**.
- **authenticatorData** chứa **RP ID hash**, các cờ user presence/user verification và dữ liệu liên quan.
- **Chữ ký** được kiểm bằng khóa công khai của credential đã đăng ký.

Nhờ ràng buộc **challenge – origin – RP ID**, WebAuthn chống được nhiều kiểu chuyển tiếp mã/phishing từ trang giả khác dịch vụ. Một passkey có **user verification** phù hợp có thể hỗ trợ chính sách MFA với mức bảo đảm cao.

Tuy nhiên, **assertion WebAuthn tiêu chuẩn không tự chứa một bản giao dịch người dùng đã nhìn thấy**, chẳng hạn người nhận B-002 và số tiền 2.500.000 VND.

### Có thể gắn challenge với pending transaction không?

Có thể thiết kế **server-side challenge binding**:

1. Server tạo pending transaction với nội dung chuẩn hóa.
2. Tạo một challenge duy nhất và liên kết nó với **pending transaction ID, phiên và phiên bản nội dung**.
3. Yêu cầu xác thực WebAuthn với challenge đó.
4. Server kiểm chữ ký, origin, RP ID, user verification và trạng thái challenge.
5. Trước khi commit, server kiểm **nội dung giao dịch không đổi** và ràng buộc vẫn đúng.

Điều này giúp **chữ ký xác thực không bị áp sang một pending transaction khác**. Nhưng **không có nghĩa authenticator đã hiển thị, hiểu hoặc ký một văn bản giao dịch mà người dùng đọc được**.

### Trusted display và transaction signing

Với yêu cầu bảo đảm cao, hệ thống có thể cần **kênh hiển thị đáng tin, độc lập hoặc cơ chế xác nhận/ký giao dịch có ngữ cảnh được bảo vệ**. Mục tiêu là chứng minh người dùng **thực sự được trình bày đúng dữ liệu** trước khi phê duyệt.

Một màn hình có thể bị thao túng bởi mã độc/XSS không có cùng mức tin cậy như một thiết bị chuyên dùng với giao diện hiển thị và giao thức được thiết kế cho giao dịch. Tuy vậy, một thiết bị thứ hai cũng không tự đáng tin nếu cùng tài khoản đồng bộ hoặc ứng dụng bị xâm nhập.

**Không quảng cáo “dùng WebAuthn” như một bảo đảm tự động rằng mọi giao dịch đã được ký theo ý định người dùng.** Cần đánh giá cơ chế transaction authorization riêng.

## 13. Bảo vệ khỏi sửa dữ liệu sau xác nhận: TOCTOU

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi dữ liệu được kiểm tra ở một thời điểm, nhưng đã thay đổi trước khi thực thi.

Ví dụ:

1. Server tạo pending transaction đến **B-002**.
2. Người dùng đọc và phê duyệt **B-002**.
3. Trước commit, dữ liệu yêu cầu bị sửa thành **C-999**.
4. Nếu server chỉ kiểm rằng **“đã xác thực”**, lệnh mới có thể được thực thi sai.

**Biện pháp:**

- Lưu **snapshot bất biến** hoặc phiên bản giao dịch đã chuẩn hóa trên server.
- Liên kết bằng chứng xác nhận với **transaction ID + version/digest**.
- Nếu bất kỳ trường có ảnh hưởng quyết định nào đổi, **vô hiệu phê duyệt cũ**.
- Kiểm lại quyền, hạn mức và trạng thái tài nguyên **ngay trước commit**.
- Thực thi bằng một thao tác **nguyên tử/transactional** hoặc cơ chế phù hợp hệ thống.
- Phân biệt lỗi đã thực thi với lỗi phản hồi, tránh vô ý thực thi lần hai khi retry.

Một **hash** có thể giúp phát hiện thay đổi byte nhưng không thay thế **kiểm nội dung hiển thị**.

## 14. Chống dùng lại một xác nhận cho nhiều giao dịch

Một vấn đề khác là **replay** hoặc xử lý đồng thời: người dùng xác nhận một giao dịch, nhưng yêu cầu giống nhau được gửi lại nhiều lần.

### Các điều kiện cần có

- **Transaction ID** định danh giao dịch.
- **Challenge/approval ID** gắn với đúng hành động.
- **Trạng thái** được cập nhật một chiều theo quy tắc.
- **Thời hạn** của challenge/phê duyệt.
- **Ràng buộc tài khoản, phiên và phương thức** được xác minh.
- **Idempotency key** hoặc cơ chế tương đương ở lớp thực thi để retry không tạo giao dịch kép.
- **Kiểm tra nguyên tử** trước khi chuyển pending → executing/completed.

Ví dụ định hướng:

~~~text
pending_confirmation
    |
    | bằng chứng hợp lệ, đúng nội dung, còn hạn
    v
confirmed
    |
    | cấp quyền thực thi đúng một lần
    v
executing -> completed

Yêu cầu lặp cho cùng action ID:
    -> trả trạng thái/kết quả đã biết
    -> KHÔNG thực thi hành động mới
~~~

Không nên dùng một kết quả **mfa_passed** không giới hạn phạm vi để duyệt cả giao dịch A và giao dịch B. Nếu sản phẩm chủ động cho phép xác nhận theo lô, **phạm vi lô, từng đối tượng và dữ liệu cốt lõi phải được xác định rõ và được người dùng hiểu**.

## 15. Ranh giới quyền và phân tách trách nhiệm

Ngay cả khi có xác nhận nội dung, hệ thống vẫn phải kiểm tra **authorization**.

Ví dụ một nhân viên được quyền **đề nghị** thanh toán nhưng không được tự mình **phê duyệt** khoản vượt hạn mức. MFA mạnh chứng minh danh tính nhân viên; nó **không thay đổi vai trò**.

Một quy trình có thể yêu cầu:

- Người lập đề nghị khác người duyệt.
- Người duyệt có vai trò/phạm vi phù hợp.
- Người duyệt xem đúng nội dung cuối cùng và thay đổi nếu có.
- Bằng chứng xác nhận gắn với **người duyệt thực tế**, không dùng session của người lập.
- Phê duyệt riêng cho **mỗi cấp** nếu tổ chức yêu cầu.
- Khi quyền người duyệt thay đổi hoặc bị thu hồi trước commit, hệ thống kiểm tra lại.

### OAuth consent là trường hợp liên quan nhưng không đồng nhất

Một hộp thoại **“Cho ứng dụng bên thứ ba đọc email”** là **quyết định cấp quyền**, không phải đăng nhập MFA. Người dùng có thể đăng nhập bằng passkey nhưng vẫn bị lừa **đồng ý các OAuth scopes nguy hiểm**.

Cần xác minh **danh tính ứng dụng, nhà phát hành khi phù hợp, phạm vi quyền, dữ liệu và hiệu lực của grant**, cùng chính sách phê duyệt của tổ chức. Đừng xem hoàn tất login MFA là bằng chứng người dùng đã đồng ý mọi quyền ứng dụng.

## 16. Chọn mức bảo đảm theo rủi ro, không áp một quy tắc cho mọi việc

| Tình huống | Nguy cơ chính | Hướng bảo vệ |
| --- | --- | --- |
| Xem nội dung thông thường | Chiếm phiên, đọc trái phép | Phiên được bảo vệ, phân quyền |
| Đổi địa chỉ liên hệ ít nhạy cảm | Hồ sơ sai | Reauthentication/step-up theo rủi ro và chính sách |
| Đổi email/số khôi phục | Mất tài khoản lâu dài | Step-up đủ mạnh, chứng minh quyền thay đổi, thông báo kênh cũ |
| Thêm hoặc xóa MFA | Chiếm quyền đăng nhập tương lai | Xác thực lại/step-up bằng yếu tố đã tin cậy, audit và recovery an toàn |
| Chuyển tiền đến người nhận mới | Mất tiền do thay đích | Hiển thị người nhận/số tiền, binding, xác nhận và kiểm soát gian lận |
| Cấp quyền quản trị | Mở rộng đặc quyền | Phishing-resistant MFA khi phù hợp, quyền tối thiểu và phê duyệt độc lập |
| Xóa dữ liệu không thể khôi phục | Mất dữ liệu vĩnh viễn | Xác nhận nội dung/phạm vi, chính sách bảo vệ, có thể yêu cầu thời gian chờ |

**Tín hiệu IP, vị trí và device posture giúp đánh giá rủi ro**, nhưng không tự biến thành yếu tố MFA. Risk score thấp không phải lý do bỏ yêu cầu tối thiểu cho một giao dịch có hậu quả cao.

**Không có một thời hạn “vừa step-up xong” phù hợp mọi hệ thống.** Độ mới được phép phụ thuộc vào tài khoản, thao tác, chính sách, độ tin cậy phiên và yêu cầu ngành.

## 17. Giao diện xác nhận phải nói đúng sự thật

Người dùng không thể xác nhận đúng điều mà họ **không được nhìn thấy hoặc không thể hiểu**.

Một màn hình xác nhận tốt:

1. Nêu rõ **đây là đăng nhập hay một giao dịch/hành động nhạy cảm**.
2. Hiển thị **người nhận/đối tượng, số tiền/quyền, tiền tệ và thông tin cốt lõi**.
3. Không giấu dữ liệu quyết định sau một đường dẫn hoặc màn hình khác không liên quan.
4. Phân biệt nút **Xác nhận** và **Hủy**, tránh mặc định chấp nhận.
5. Không dùng ngôn ngữ gây áp lực kiểu “bấm ngay để tránh khóa tài khoản”.
6. Thể hiện nếu dữ liệu thay đổi thì xác nhận phải **được thực hiện lại**.
7. Hỗ trợ khả năng tiếp cận: trình đọc màn hình, hiển thị phù hợp và phương thức thay thế an toàn.
8. Không tiết lộ dữ liệu không cần thiết trên **màn hình khóa của thông báo push**.
9. Có cách báo cáo **“Tôi không khởi tạo hành động này”**.

### Giới hạn của UI

Dữ liệu hiển thị qua một client bị xâm nhập có thể **khác dữ liệu server đang giữ**. Xác nhận “đã hiển thị” cần được đánh giá theo mức tin cậy của kênh trình bày, không chỉ dựa vào giả định rằng browser luôn trung thực.

Giao diện rõ ràng làm giảm phê duyệt nhầm, nhưng **không thay kiểm tra ràng buộc phía server**.

## 18. Nhật ký kiểm toán: chứng minh được điều gì đã xảy ra?

Đối với giao dịch nhạy cảm, log nên đủ để tái dựng:

- **Ai** yêu cầu và ai phê duyệt.
- **Loại hành động** và định danh tài nguyên.
- **Phiên và mức xác thực** được sử dụng.
- **Pending transaction ID, phiên bản hoặc digest** của nội dung đã xác nhận.
- **Thời gian** khởi tạo, xác minh, hết hạn, thực thi.
- **Trạng thái cuối** và lý do từ chối nếu có.
- **Các thay đổi sau phê duyệt**, nếu tồn tại.
- **Thông báo người dùng** hoặc phê duyệt độc lập theo chính sách.

### Không biến log thành kho bí mật

**Không ghi OTP, mật khẩu, PIN, seed TOTP, khóa riêng, recovery code hoặc cookie/token phiên vào log.** Đối với người nhận, số tài khoản và dữ liệu nghiệp vụ, có thể cần **che bớt, phân quyền và retention phù hợp**.

Lưu một **transaction digest** giúp đối chiếu nội dung nhưng không chứng minh người dùng chắc chắn đã đọc nội dung ấy trên thiết bị đáng tin. Cần thể hiện đúng **độ mạnh và giới hạn của bằng chứng** trong hồ sơ kiểm toán.

Một hoạt động được log là **“MFA success”** chỉ nói xác thực thành công theo policy; nó không thay thế bản ghi **“transaction tx-... đã được phê duyệt với các trường nào”**.

## 19. Ma trận kiểm thử luồng xác thực và xác nhận giao dịch

Dùng môi trường và dữ liệu **được phép**. Không thử các tình huống với giao dịch thật hoặc tài khoản người dùng khi chưa được ủy quyền.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Đăng nhập thành công nhưng chưa yêu cầu giao dịch | Có phiên, **không tự có phê duyệt giao dịch** |
| Client gửi yêu cầu giao dịch nhạy cảm không qua trang xác nhận | Server áp policy, không tự thực thi |
| Giao dịch A được duyệt, giao dịch B chưa duyệt | B không được dùng bằng chứng của A |
| Số tiền đổi sau phê duyệt | Phê duyệt cũ bị vô hiệu; cần xác nhận lại |
| Người nhận đổi sau phê duyệt | Phê duyệt cũ bị vô hiệu; cần xác nhận lại |
| Phê duyệt cho tài khoản X dùng ở tài khoản Y | Từ chối |
| Step-up hết hạn | Không dùng để xác nhận yêu cầu mới ngoài policy |
| Challenge đã tiêu thụ | Không được sử dụng lại |
| Hai yêu cầu thực thi đồng thời cùng transaction ID | Chỉ một tác động nghiệp vụ hợp lệ |
| Retry do mạng lỗi sau khi server đã thực thi | Trả kết quả/trạng thái phù hợp, không chuyển tiền lần hai |
| Quyền phê duyệt bị thu hồi trước commit | Kiểm lại authorization và từ chối |
| Mã OTP đúng nhưng không thuộc pending action | Không tự duyệt pending action khác |
| Number matching đúng nhưng hành động trình bày sai | Không kết luận đã có xác nhận nội dung đáng tin |
| WebAuthn đăng nhập hợp lệ nhưng không có transaction binding | Không mặc nhiên coi đã duyệt khoản tiền |
| Phiên bị thu hồi trong lúc pending | Không tiếp tục dùng phê duyệt không còn hợp lệ |
| Hành động được người dùng hủy | Không thực thi; trạng thái hủy được lưu |
| Nội dung hiển thị thiếu người nhận hoặc số tiền | Luồng xác nhận giao dịch phải bị coi là không đạt thiết kế |
| Risk engine không khả dụng | Không bỏ chính sách xác thực/xác nhận bắt buộc |
| OAuth scope/ứng dụng thay đổi trong lúc chờ | Yêu cầu xác nhận lại theo scope mới |
| Log có OTP/seed/token hoặc dữ liệu không được phép | Test bảo mật FAIL |

**Kiểm thử cả API và giao diện.** Đừng chỉ xác nhận rằng nút “Chuyển tiền” hiển thị modal MFA; API vẫn phải từ chối những yêu cầu không có bằng chứng hợp lệ.

## 20. Tình huống vận dụng

### Tình huống A — MFA mạnh, người nhận sai

Người dùng đăng nhập bằng passkey. Giao diện xác nhận chuyển tiền tới **B-002**, nhưng server nhận yêu cầu tới **C-999**.

**Phân tích:** đăng nhập mạnh không sửa được việc dữ liệu giao dịch không nhất quán. Hệ thống phải kiểm lại snapshot đã được xác nhận và từ chối thay đổi.

### Tình huống B — Người dùng chỉ tưởng đang đăng nhập

Một thông báo trên điện thoại ghi “Xác minh tài khoản”, nhưng thực tế liên quan tới thêm một người nhận thanh toán mới.

**Phân tích:** thiếu ngữ nghĩa hành động; rủi ro bị lừa phê duyệt. Thông báo và challenge phải gắn với **mục đích thật**, hiển thị nội dung cốt lõi và không cho dùng lại như xác minh đăng nhập chung.

### Tình huống C — Một lần duyệt được gửi hai lần

Sau khi người dùng xác nhận chuyển khoản, trình duyệt gặp lỗi mạng và gửi lại request.

**Phân tích:** cần idempotency, trạng thái giao dịch và kiểm soát đồng thời. Nếu lệnh đã thực thi, gửi lại không được tạo khoản chuyển thứ hai.

### Tình huống D — Quản trị viên xác thực đúng nhưng không đủ quyền

Nhân viên có passkey với UV hợp lệ muốn cấp quyền hệ thống vượt thẩm quyền.

**Phân tích:** xác thực mạnh xác minh danh tính, không trao quyền mới. Server phải từ chối hoặc chuyển quy trình phê duyệt độc lập.

### Tình huống E — Mã OTP dành riêng nhưng người dùng vẫn bị lừa

Một mã OTP được gửi để xác nhận thay đổi thông tin bảo mật, nhưng người dùng tưởng đây là mã “hủy lỗi”, nên đọc cho người gọi tự xưng hỗ trợ.

**Phân tích:** ràng buộc mã với một pending action giảm dùng nhầm luồng nhưng không tự bảo đảm **ý định**. Cần nội dung thông báo rõ, đào tạo không tiết lộ OTP, phương thức chống phishing và kiểm soát hỗ trợ.

### Tình huống F — Giao dịch qua thiết bị đáng ngờ

Người dùng xác thực FIDO hợp lệ, nhưng endpoint có cảnh báo xâm nhập nghiêm trọng.

**Phân tích:** bằng chứng xác thực vẫn có thể đúng, trong khi **kênh hiển thị hoặc thực thi không còn đáng tin**. Chính sách có thể hạn chế/từ chối và yêu cầu kênh xác nhận đáng tin hơn.

### Tình huống G — OAuth consent sau đăng nhập

Người dùng đã MFA thành công rồi chấp thuận cho ứng dụng lạ quyền đọc email và tệp.

**Phân tích:** **phê duyệt cấp quyền** là quyết định khác với đăng nhập. Cần kiểm ứng dụng, scopes, policy và grant; không dùng login success để khẳng định quyền đã được cấp với ý định đúng.

## 21. Khi phát hiện giao dịch không được chủ tài khoản chấp thuận

Phản ứng cần xem cả **tài khoản và hành động cụ thể**, không chỉ reset mật khẩu.

1. **Dừng hoặc hủy** pending transactions còn có thể hủy; đánh giá khả năng chặn thực thi/đối soát nếu giao dịch đã bắt đầu.
2. **Thu hồi phiên và token** nghi bị chiếm theo chính sách, yêu cầu xác thực lại.
3. **Kiểm tra authenticator và recovery**: có yếu tố mới, kênh khôi phục mới hoặc thay đổi quyền không?
4. **Đối chiếu bản ghi giao dịch**: nội dung draft, snapshot đã xác nhận, challenge/approval, dữ liệu commit, thời điểm.
5. **Kiểm tra quyền và hành động sau đó**: token API, OAuth grants, thao tác lặp hoặc giao dịch liên quan.
6. **Bảo toàn bằng chứng tối thiểu** phục vụ điều tra, không đưa OTP, seed hoặc token vào ticket.
7. **Thông báo người dùng qua kênh tin cậy** và thực hiện quy trình tranh chấp/khôi phục được phê duyệt.
8. **Sửa nguyên nhân gốc**: TOCTOU, chấp nhận approval sai phiên, giao diện mơ hồ, thiếu kiểm server-side hoặc đường fallback yếu.

**Không hứa có thể đảo ngược mọi giao dịch.** Khả năng thu hồi hoặc hoàn tác phụ thuộc loại hành động, trạng thái xử lý và quy định nghiệp vụ.

## 22. Bài tập tự đánh giá

**Bài 1.** Một người đăng nhập bằng mật khẩu + TOTP. Vì sao điều đó không tự chứng minh họ đồng ý chuyển tiền tới người nhận mới?

**Bài 2.** So sánh authentication, authorization và transaction confirmation khi một quản trị viên cấp quyền cho tài khoản khác.

**Bài 3.** Liệt kê các trường cốt lõi cần xác nhận trước một lệnh chuyển **2.500.000 VND**. Trường nào bắt buộc phải xác nhận lại nếu thay đổi?

**Bài 4.** Một giao dịch đổi người nhận sau khi người dùng xác minh. Phân tích rủi ro TOCTOU và cách sử dụng transaction version hoặc digest.

**Bài 5.** Server chỉ lưu **mfa_passed = true** trong phiên. Hãy nêu vì sao thiết kế này có thể không đủ cho xác nhận giao dịch.

**Bài 6.** Một mã OTP chỉ dùng được cho pending ID A, nhưng người dùng bị lừa nhập mã. Ràng buộc pending ID đã giúp gì và chưa giúp gì?

**Bài 7.** Một assertion WebAuthn hợp lệ có chữ ký, challenge, origin và RP ID đúng. Nó có tự chứng minh người dùng nhìn thấy số tiền không? Vì sao?

**Bài 8.** Một lượt chuyển khoản đã thực thi nhưng kết nối bị ngắt trước khi client nhận phản hồi. Hãy mô tả cơ chế ngăn thực thi hai lần khi retry.

**Bài 9.** Một nhân viên có MFA mạnh nhưng không có quyền duyệt giao dịch vượt hạn mức. Hệ thống nên xử lý như thế nào?

**Bài 10.** Đề xuất một ma trận test gồm các trường hợp: đúng nội dung, sai người nhận, sai số tiền, approval hết hạn, sai phiên, replay, race condition và quyền bị thu hồi.

### Gợi ý các kết luận đúng

- **Login MFA** xác minh danh tính/credential cho phiên; **transaction confirmation** xác minh ý định đối với nội dung cụ thể.
- **Step-up** có thể nâng mức bảo đảm nhưng **không tự ràng buộc dữ liệu giao dịch**.
- **WebAuthn** chống phishing cho dịch vụ/origin, nhưng assertion tiêu chuẩn **không tự ký một bản nội dung giao dịch mà người dùng đã đọc**.
- **Bằng chứng xác nhận** phải gắn đúng tài khoản, pending ID, nội dung/phiên bản, thời hạn và được thực thi một lần.
- **Authorization** luôn cần được kiểm lại ngay trước hành động, không suy ra quyền từ việc MFA thành công.

## 23. Checklist thiết kế và nghiệm thu

- [ ] Phân biệt rõ **đăng nhập, phân quyền, step-up và xác nhận giao dịch** trong policy.
- [ ] Hành động nhạy cảm được nhận diện bằng **chính sách server-side**, không phụ thuộc nhãn do client gửi.
- [ ] Nội dung cốt lõi của giao dịch được **chuẩn hóa và lưu snapshot/phiên bản** phía server.
- [ ] Người dùng được thấy đúng **loại hành động, đối tượng, số tiền/quyền và hậu quả**.
- [ ] Xác nhận có **transaction/pending ID, thời hạn và trạng thái** rõ.
- [ ] Bằng chứng xác nhận gắn đúng **tài khoản, phiên, phương thức và nội dung**.
- [ ] Nội dung thay đổi sau xác nhận **bắt buộc xác nhận lại**.
- [ ] Không chỉ dựa vào một cờ chung **mfa_passed** để thực thi mọi hành động.
- [ ] WebAuthn được hiểu đúng là **xác thực gắn với dịch vụ**, không tự thành giao thức ký giao dịch.
- [ ] OTP và push không bị quảng cáo là **chống phishing tuyệt đối**.
- [ ] Kênh hiển thị giao dịch được đánh giá theo mức tin cậy; với rủi ro cao có thể cần trusted display/phê duyệt độc lập.
- [ ] Server kiểm lại **authorization, hạn mức và trạng thái tài nguyên** trước commit.
- [ ] Chống replay, double-submit và race condition; có cơ chế idempotency cho retry.
- [ ] Phiên bị thu hồi hoặc credential bị thu hồi không tự tiếp tục phê duyệt pending action.
- [ ] Enrollment, fallback và recovery không tạo đường vòng yếu hơn yêu cầu xác nhận.
- [ ] Có audit đủ phân biệt **bằng chứng đăng nhập** với **bằng chứng duyệt hành động cụ thể**.
- [ ] Không đưa OTP, mật khẩu, seed, private key hoặc token vào log.
- [ ] Giao diện có phương án từ chối, báo cáo hành động lạ và hỗ trợ khả năng tiếp cận.
- [ ] Kiểm thử **API, UI, lỗi mạng, thay dữ liệu, sai phiên, thời hạn và hủy bỏ**.
- [ ] Phản ứng sự cố có cách rà soát giao dịch, phiên, authenticator và quyền đã cấp.

## 24. Tổng kết

**Đăng nhập thành công trả lời “ai đã xác thực?”; xác nhận giao dịch trả lời “người có thẩm quyền đã đồng ý với chính xác hành động gì?”.** Đây là hai bảo đảm liên quan nhưng không thay thế nhau.

Một luồng giao dịch an toàn cần:

- Xác thực danh tính và kiểm **phân quyền**.
- Hiển thị **nội dung giao dịch cốt lõi** cho người dùng.
- Yêu cầu **step-up hoặc phương thức xác nhận phù hợp** với mức rủi ro.
- **Ràng buộc bằng chứng** với đúng pending transaction, tài khoản, phiên và dữ liệu bất biến.
- Kiểm lại điều kiện và **thực thi đúng một lần**.
- Ghi audit, thông báo và có quy trình xử lý khi phát hiện gian lận.

**Điều cần nhớ nhất:** *Một chữ ký WebAuthn hợp lệ, mã OTP đúng hoặc thông báo push được chấp nhận không tự chứng minh người dùng đã xem và đồng ý đúng người nhận, số tiền hay phạm vi quyền. Sự đồng ý phải được thiết kế thành một bằng chứng có ngữ cảnh, có phạm vi và có ràng buộc với đúng hành động.*

### Tài liệu định hướng

- **NIST Digital Identity Guidelines, SP 800-63B:** phương thức xác thực, tái xác thực, bảo đảm và quản lý phiên.
- **OWASP Authentication Cheat Sheet:** xác thực lại cho hoạt động nhạy cảm và bảo vệ phiên.
- **OWASP Multifactor Authentication Cheat Sheet:** MFA, push/OTP, nguy cơ bypass và khôi phục.
- **W3C WebAuthn / FIDO Alliance:** chữ ký challenge, origin/RP ID, user verification và giới hạn của assertion đăng nhập.
- **Tiêu chuẩn hoặc quy định giao dịch thuộc lĩnh vực áp dụng:** các yêu cầu cụ thể về xác thực mạnh, liên kết động với nội dung, lưu vết và khả năng khiếu nại.

Khi xây hệ thống thực tế, hãy đối chiếu **phiên bản tiêu chuẩn hiện hành, yêu cầu pháp lý và mô hình đe dọa của tổ chức**. Những ví dụ trong bài là mô hình học tập, không phải cấu hình bắt buộc cho mọi dịch vụ.
