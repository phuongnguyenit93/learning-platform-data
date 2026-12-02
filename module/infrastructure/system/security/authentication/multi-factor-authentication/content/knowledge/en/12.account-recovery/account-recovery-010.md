# Thời gian chờ, thông báo độc lập và khả năng ngăn thay đổi trái phép

Khi người dùng mất điện thoại, khóa bảo mật hoặc toàn bộ phương thức xác thực đa yếu tố (MFA), hệ thống phải có cách **khôi phục quyền truy cập**. Nhưng quy trình khôi phục cũng có thể là đường tấn công nguy hiểm: kẻ đã chiếm email, biết mật khẩu hoặc lừa nhân viên hỗ trợ có thể yêu cầu thay authenticator, rồi dùng thiết bị của mình để đăng nhập như chủ tài khoản.

Ba lớp kiểm soát giúp chủ tài khoản có cơ hội nhận biết và ngăn thay đổi không mong muốn là:

1. **Thời gian chờ có kiểm soát (*security hold/cooling-off period*):** trì hoãn hiệu lực của thao tác rủi ro cao sau khi đã kiểm tra quyền khôi phục, thay vì kích hoạt phương thức mới ngay lập tức.
2. **Thông báo qua kênh độc lập:** báo cho chủ tài khoản bằng một kênh đáng tin cậy đã được thiết lập trước, không chỉ dùng kênh mà người yêu cầu khôi phục vừa cung cấp hoặc có thể đã chiếm.
3. **Khả năng ngăn thay đổi trái phép:** cho chủ tài khoản báo “Không phải tôi”, tạm dừng yêu cầu, bảo vệ phiên/credential và chuyển sang xác minh hoặc xử lý sự cố trước khi thay đổi có hiệu lực.

Các lớp này **bổ sung** cho xác minh danh tính, không thay thế việc chứng minh người yêu cầu khôi phục là chủ tài khoản. Bài thuộc chương **Khôi phục quyền truy cập** của mô-đun bảo mật **xác thực đa yếu tố**, áp dụng cho các dịch vụ và tổ chức nói chung, **không phụ thuộc ngôn ngữ lập trình**.

Sau bài học, bạn có thể mô hình hóa một recovery request, lựa chọn khi nào cần thời gian chờ, thiết kế thông báo có khả năng phát hiện chiếm đoạt, xây nút báo cáo/ngăn thay đổi an toàn và kiểm thử những cuộc đua giữa **hết hạn chờ – kích hoạt – hủy – thu hồi**.

## 1. Vì sao recovery là điểm yếu của MFA?

Trong đăng nhập thông thường, bộ xác minh yêu cầu bằng chứng từ authenticator **đã được đăng ký**. Khi người dùng mất authenticator, hệ thống không còn dựa hoàn toàn vào bằng chứng ấy. Nó phải dùng **quy trình khôi phục**: mã dự phòng, authenticator khác, xác minh danh tính theo chính sách hoặc hỗ trợ có kiểm soát.

Nếu quy trình này yếu, kẻ tấn công không cần vượt MFA lúc đăng nhập; họ chỉ cần **thay chính MFA của nạn nhân**.

```mermaid
flowchart LR
    A["Kẻ tấn công có mật khẩu<br/>hoặc quyền vào kênh recovery"] --> B["Yêu cầu thay authenticator"]
    B --> C{"Quy trình recovery<br/>kiểm tra đủ mạnh?"}
    C -->|Không| D["Thêm phương tiện của kẻ tấn công"]
    D --> E["Đăng nhập hoặc thay đổi bảo mật về sau"]
    C -->|Có| F["Xác minh quyền khôi phục"]
    F --> G["Chờ có kiểm soát + thông báo độc lập"]
    G --> H{"Chủ tài khoản báo bất thường?"}
    H -->|Có| I["Dừng và điều tra trước khi kích hoạt"]
    H -->|Không| J["Đánh giá lại rồi mới cho hoàn tất"]
```

**Không nhận được phản hồi không đồng nghĩa người dùng đã đồng ý.** Hết thời gian chờ chỉ là một điều kiện có thể cho phép hệ thống **tiếp tục đánh giá** yêu cầu, không tự xác thực danh tính hoặc tự cấp quyền.

### Các tài sản bị đe dọa

| Tài sản | Hậu quả nếu quy trình bị lạm dụng |
| --- | --- |
| **Tài khoản và danh tính** | Người khác được coi là chủ tài khoản hợp lệ. |
| **Danh sách authenticator** | Thêm yếu tố của kẻ tấn công, xóa hoặc vô hiệu yếu tố của chủ tài khoản. |
| **Kênh khôi phục** | Email/số điện thoại được đổi để chiếm quyền recovery về sau. |
| **Phiên và token** | Phiên cũ hoặc mới tiếp tục truy cập dữ liệu sau sự cố. |
| **Quyền và dữ liệu quan trọng** | Truy cập thông tin cá nhân, tài chính, quyền quản trị hoặc API. |
| **Audit và quy trình hỗ trợ** | Không thể giải thích ai yêu cầu, ai phê duyệt và vì sao thao tác có hiệu lực. |

Mức bảo vệ recovery cần tương xứng với **quyền mà tài khoản có thể nhận lại**, đặc biệt đối với tài khoản quản trị hoặc giao dịch rủi ro cao.

## 2. Ba cơ chế phòng vệ khác nhau

| Cơ chế | Câu hỏi được giải quyết | Không tự giải quyết được |
| --- | --- | --- |
| **Xác minh quyền khôi phục** | Người yêu cầu có đủ cơ sở để được khôi phục tài khoản không? | Không chắc chủ tài khoản biết rằng có yêu cầu. |
| **Thời gian chờ** | Có một khoảng để phát hiện, đánh giá và ngăn thay đổi trước khi nó có hiệu lực không? | Không chứng minh người yêu cầu là đúng người. |
| **Thông báo độc lập** | Chủ tài khoản có cơ hội nhận ra yêu cầu bất thường qua kênh không cùng điểm bị chiếm không? | Không bảo đảm người dùng đã đọc hoặc sẽ phản hồi. |
| **Ngăn thay đổi/kháng nghị** | Khi thấy yêu cầu lạ, người dùng có cách hiệu quả để dừng hoặc làm an toàn tài khoản không? | Không tự xác minh mọi yêu cầu báo “không phải tôi” đều hợp lệ. |
| **Kiểm soát phiên/credential** | Có ngăn kẻ tấn công khai thác quyền trong và sau recovery không? | Không thay thế chính sách xác minh danh tính ban đầu. |

Một hệ thống tốt kết hợp các cơ chế đúng vị trí. Ví dụ, **chờ 24 giờ nhưng gửi thông báo vào hộp thư đã bị chiếm** chỉ tạo cảm giác an toàn; kẻ tấn công có thể xóa thông báo hoặc cố ngăn chủ tài khoản nhìn thấy nó.

## 3. Khi nào nên dùng thời gian chờ?

Thời gian chờ là khoảng **giữa một mốc khôi phục đáng tin cậy và thời điểm thao tác rủi ro có thể có hiệu lực**. Nó thường được cân nhắc khi người dùng không còn một authenticator đủ mạnh và phải dùng phương thức recovery có độ tin cậy thấp hơn.

Các tình huống có thể cần thời gian chờ hoặc bước kiểm tra bổ sung:

- Thay **toàn bộ** authenticator khi người dùng không còn phương thức đã đăng ký.
- Thay số điện thoại/email khôi phục đồng thời với thêm phương thức MFA mới.
- Yêu cầu recovery sau đăng nhập từ thiết bị/vị trí bất thường hoặc dấu hiệu credential bị lộ.
- Khôi phục **tài khoản đặc quyền** có quyền tạo tài khoản khác, quản lý khóa hoặc xuất dữ liệu nhạy cảm.
- Helpdesk cần xác minh chủ tài khoản theo một quy trình ngoại lệ có rủi ro cao.

Không nhất thiết áp cùng một khoảng chờ cho tất cả tình huống. Nếu người dùng còn **authenticator dự phòng mạnh**, có thể xác thực lại theo chính sách và thay thiết bị an toàn mà không cần trì hoãn kéo dài. Ngược lại, một trường hợp recovery chỉ dựa vào email yếu có thể **không đủ an toàn để cho phép**, kể cả sau một tuần chờ.

### Không có một mốc giờ chung cho mọi hệ thống

Các khoảng như **15 phút, 24 giờ, 48 giờ** chỉ có thể là **ví dụ chính sách**, không phải quy tắc chung bắt buộc của NIST hoặc mọi hệ thống MFA. Việc chọn thời gian phải cân nhắc:

- Hậu quả nếu recovery bị chiếm đoạt.
- Độ tin cậy của bằng chứng khôi phục.
- Khả năng chủ tài khoản thực sự nhận được cảnh báo và phản hồi.
- Nhu cầu tiếp cận khẩn cấp, tính liên tục dịch vụ và khả năng bị kẻ xấu dùng thời gian chờ để gây từ chối dịch vụ.
- Quy trình hỗ trợ, phê duyệt và ứng phó sự cố đang có.

**Thời gian chờ là kiểm soát bổ trợ, không phải yếu tố xác thực thứ ba.** Một yêu cầu không đủ bằng chứng danh tính phải bị từ chối hoặc chuyển sang quy trình xác minh thích hợp, không được tự chuyển thành hợp lệ chỉ vì hết giờ.

## 4. Định nghĩa các mốc thời gian để không tạo lỗ hổng

Một quy trình recovery có nhiều đồng hồ khác nhau:

| Mốc/thời hạn | Ý nghĩa |
| --- | --- |
| `created_at` | Thời điểm yêu cầu khôi phục được tạo. |
| `proof_verified_at` | Thời điểm kiểm tra quyền khôi phục đạt theo chính sách. |
| `notification_dispatched_at` | Thời điểm hệ thống xác nhận đã đưa thông báo vào kênh phân phối được phép. |
| `hold_until` | Thời điểm sớm nhất có thể **xem xét** hoàn tất thay đổi. |
| `request_expires_at` | Hạn cuối để tiếp tục giao dịch recovery; sau đó cần bắt đầu quy trình mới. |
| `activated_at` | Thời điểm credential mới thực sự được kích hoạt sau kiểm tra cuối. |

**Đừng bắt đầu tính thời gian chờ từ thời điểm một kẻ bất kỳ bấm “Quên MFA”** nếu quy trình chưa xác minh quyền khôi phục hoặc chưa triển khai thông báo theo chính sách. Nếu bắt đầu quá sớm, chủ tài khoản có thể chỉ nhận cảnh báo sau khi khoảng chờ gần kết thúc.

### Ví dụ minh họa: yêu cầu thay thiết bị có mức rủi ro cao

Giả sử tổ chức quyết định phải chờ **24 giờ** sau bước xác minh ban đầu và khởi tạo thông báo qua kênh tin cậy. Đây là **chính sách ví dụ**, không phải tiêu chuẩn bắt buộc.

| Thời điểm | Sự kiện | Trạng thái |
| --- | --- | --- |
| Ngày 1, 09:00 | Người dùng tạo yêu cầu recovery. | `REQUESTED`, chưa có quyền mới. |
| Ngày 1, 09:10 | Quy trình xác minh quyền khôi phục đạt. | `PROOF_VERIFIED`. |
| Ngày 1, 09:12 | Thông báo được đưa vào kênh độc lập theo chính sách. | `WAITING`, `hold_until` là ngày 2 lúc 09:12. |
| Ngày 1, 11:00 | Chủ tài khoản nhìn thấy yêu cầu lạ và báo “Không phải tôi”. | `ON_HOLD`, không kích hoạt credential mới. |
| Ngày 2, 09:12 | Khoảng chờ kết thúc. | **Vẫn không được hoàn tất** vì yêu cầu đang bị chặn. |

Nếu không có cảnh báo và không có tín hiệu nguy cơ, thời điểm `hold_until` đến chỉ đưa yêu cầu vào trạng thái **đủ điều kiện để đánh giá tiếp**; server còn phải kiểm tra quyền khôi phục, thông báo, trạng thái, chính sách và tính hợp lệ của authenticator mới.

### Giao hàng không đồng nghĩa người dùng đã đọc

Hệ thống thông báo có thể cho biết `queued`, `sent` hoặc `delivered`, nhưng các tín hiệu này **không chứng minh chủ tài khoản đã nhìn thấy cảnh báo**. Nếu với tài khoản rủi ro cao, quy trình phụ thuộc vào khả năng cảnh báo đến nơi, cần định nghĩa rõ phải làm gì khi **không gửi được hoặc kênh độc lập đã bị mất**: chuyển kênh khác, tăng xác minh, giữ yêu cầu để rà soát hoặc dừng; không tự mặc định “không ai phản đối nên có thể làm”.

## 5. Thông báo độc lập là độc lập với điều gì?

**Thông báo độc lập (*out-of-band security notification*)** là thông báo qua một đường **không phụ thuộc hoàn toàn vào kênh đang dùng để yêu cầu/khôi phục quyền truy cập**. Tính độc lập phải được đánh giá theo **mô hình đe dọa**, không chỉ theo tên công nghệ.

| Kênh thông báo | Có thể hữu ích khi | Rủi ro cần lưu ý |
| --- | --- | --- |
| **Email phụ đã xác minh từ trước** | Recovery bắt đầu từ một thiết bị/ứng dụng khác và email phụ không cùng tài khoản bị chiếm. | Nếu email phụ chia sẻ mật khẩu, recovery hoặc có chuyển tiếp tới hộp thư bị chiếm thì không độc lập. |
| **Ứng dụng xác thực/thiết bị còn được tin cậy** | Người dùng mất một thiết bị nhưng vẫn còn thiết bị khác được đăng ký. | Nếu đã mất toàn bộ authenticator hoặc thiết bị còn lại bị chiếm, kênh không đáng tin. |
| **Thông báo trong phiên đã được xác thực mạnh** | Chủ tài khoản có phiên tin cậy trên thiết bị còn kiểm soát. | Phiên có thể bị đánh cắp hoặc hết hạn; không nên chỉ dựa vào cookie cũ. |
| **Số điện thoại đã đăng ký từ trước** | Có kênh dự phòng với mức bảo vệ phù hợp. | SIM swap, chuyển tiếp cuộc gọi/SMS, số được tái cấp và chiếm thiết bị. |
| **Kênh hỗ trợ/quy trình trực tiếp của tổ chức** | Tài khoản đặc quyền hoặc không còn kênh số đáng tin cậy. | Cần xác minh danh tính người liên hệ, phân quyền và chống social engineering. |
| **Email/số điện thoại vừa nhập ở màn hình recovery** | Có thể dùng để liên lạc với người yêu cầu. | **Không độc lập** để cảnh báo chủ tài khoản về chính yêu cầu đó. |

**Ví dụ:** nếu kẻ tấn công đã vào được email chính và đang dùng email đó đặt lại MFA, việc chỉ gửi thông báo vào **cùng email chính** không tạo ranh giới phát hiện đáng tin cậy. Cần kênh khác đã thiết lập trước hoặc quy trình xác minh bổ sung.

### Không có “độc lập tuyệt đối”

Hai email đều nằm trong một tài khoản đồng bộ, hai số điện thoại cùng nhà mạng hoặc hai ứng dụng được mở trên cùng thiết bị bị chiếm có thể có **điểm hỏng chung**. Trong thiết kế rủi ro cao, phải xác định **các phụ thuộc chung** trước khi tuyên bố kênh thông báo đủ độc lập.

Mục tiêu không phải “càng nhiều thông báo càng an toàn”, mà là ít nhất một **đường phát hiện đủ khác biệt với đường tấn công đang được xét**.

## 6. Nội dung thông báo: đủ hành động, không làm lộ bí mật

Một cảnh báo hữu ích nên trả lời:

- **Điều gì đang xảy ra?** Có yêu cầu thay authenticator hoặc cập nhật kênh recovery.
- **Tài khoản/dịch vụ nào?** Tên dịch vụ đáng tin cậy và mô tả tài khoản được tối thiểu hóa.
- **Yêu cầu được tạo khi nào?** Thời gian và múi giờ rõ ràng.
- **Khi nào thay đổi sớm nhất có thể có hiệu lực?** Nếu có thời gian chờ, hiển thị mốc cụ thể.
- **Nếu không phải bạn, phải làm gì?** Hướng dẫn mở ứng dụng/trang chính thức hoặc liên hệ bộ phận bảo mật qua kênh đã biết.
- **Thao tác có cần hành động không?** Tránh tạo cảm giác người dùng phải nhập mật khẩu hoặc cung cấp OTP để “hủy” yêu cầu.

**Ví dụ thông báo** (câu chữ minh họa):

> Chúng tôi nhận được yêu cầu thay phương thức xác thực cho tài khoản của bạn lúc 09:12. Thay đổi hiện chưa có hiệu lực. Nếu không thực hiện yêu cầu này, hãy mở ứng dụng chính thức, vào mục Bảo mật và chọn “Báo cáo yêu cầu không phải tôi”, hoặc liên hệ kênh hỗ trợ bảo mật đã được công bố. Không chia sẻ mật khẩu, mã OTP hoặc mã khôi phục.

### Những nội dung không nên gửi

- Seed TOTP, mã dự phòng, private key, session cookie hoặc access/refresh token.
- Toàn bộ dữ liệu cá nhân hay chi tiết thiết bị không cần thiết.
- Liên kết yêu cầu người dùng **nhập ngay mật khẩu/OTP trên một website lạ**.
- Token có thể trực tiếp kích hoạt credential mới nếu thư bị chuyển tiếp.

Một liên kết báo cáo có thể dẫn tới **trang chính thức**; nếu nó chứa capability token thì token phải ngẫu nhiên, có thời hạn, giới hạn mục đích và được kiểm tra server-side. Với hành động có hậu quả lớn, cần xác minh thêm qua **phiên hoặc authenticator còn tin cậy** thay vì cho một click từ email quyết định mọi thay đổi tài khoản.

### Chống giả mạo cảnh báo

Kẻ tấn công có thể gửi **thông báo giả** để lừa người dùng cung cấp mã hoặc bấm link. Vì vậy nội dung chính thống nên hướng dẫn người dùng **tự mở ứng dụng hoặc gõ địa chỉ dịch vụ đã biết**, không bắt buộc click một liên kết khó kiểm tra. Hệ thống cũng cần có lịch sử sự kiện bảo mật ngay trong khu vực tài khoản.

## 7. “Ngăn thay đổi” không chỉ là một nút Cancel

Quyền phản đối hữu ích phải **có hiệu lực tại điểm kiểm soát server**, gắn đúng recovery request và diễn ra trước khi credential mới có thể được sử dụng.

### Ba mức phản ứng

| Mức | Tình huống | Hành động phù hợp |
| --- | --- | --- |
| **Báo nghi vấn** | Người nhận thông báo nói “Không phải tôi” nhưng chưa có phiên xác thực. | Ghi tín hiệu rủi ro, tạm giữ yêu cầu rủi ro cao khi phù hợp, yêu cầu xác minh thêm. |
| **Hủy có xác minh** | Chủ tài khoản dùng một authenticator/phiên tin cậy còn hiệu lực. | Hủy yêu cầu cụ thể; giữ chứng cứ và thông báo kết quả. |
| **Phản ứng sự cố** | Có bằng chứng tài khoản hoặc recovery channel đang bị chiếm. | Đóng băng thao tác nhạy cảm, thu hồi session/credential đáng ngờ, điều tra và hỗ trợ recovery an toàn. |

**Không nên cho bất kỳ người nào biết địa chỉ email được bấm “Hủy” vô hạn**: đó có thể trở thành công cụ từ chối dịch vụ (DoS) chống lại người dùng hợp lệ. Một tín hiệu chưa xác thực có thể **kích hoạt rà soát/tạm giữ rủi ro có kiểm soát**, nhưng thay đổi lâu dài hoặc khóa không thời hạn cần có cơ chế xác minh và hỗ trợ phù hợp.

### Khi chủ tài khoản báo “Không phải tôi”

1. **Ghi nhận sự kiện** theo đúng recovery transaction ID.
2. **Ngăn kích hoạt mới** trước khi đánh giá; nếu cần, chuyển request sang `ON_HOLD` hoặc `DISPUTED`.
3. Xác minh người phản đối bằng **kênh còn tin cậy** hoặc quy trình hỗ trợ phù hợp; tránh tiết lộ thông tin nhạy cảm.
4. Đánh giá các thay đổi gần đây: password reset, thêm thiết bị, đổi email/số điện thoại, session/tokens mới, quyền bất thường.
5. Thu hồi hoặc giới hạn phiên/credential đáng ngờ **theo chứng cứ và chính sách**, không mặc định cắt mọi quyền của chủ tài khoản hợp lệ.
6. Thông báo kết quả và hướng dẫn khôi phục qua kênh được xác minh; ghi audit để điều tra về sau.

Một nút “Không phải tôi” cần **được nối tới quy trình xử lý thật**, không chỉ đánh dấu trên giao diện hoặc gửi email vào hộp thư không ai theo dõi.

## 8. Mô hình trạng thái của yêu cầu recovery

```mermaid
stateDiagram-v2
    [*] --> REQUESTED: Khởi tạo yêu cầu
    REQUESTED --> PROOF_VERIFIED: Xác minh quyền recovery
    REQUESTED --> REJECTED: Không đủ bằng chứng / quá giới hạn
    PROOF_VERIFIED --> WAITING: Chính sách thông báo và hold đạt
    PROOF_VERIFIED --> ON_HOLD: Có tín hiệu rủi ro
    WAITING --> ON_HOLD: Báo không phải tôi / nguy cơ / lỗi thông báo
    WAITING --> ELIGIBLE: Hết thời gian chờ, còn hợp lệ
    ELIGIBLE --> ON_HOLD: Chính sách thay đổi / dấu hiệu bất thường
    ELIGIBLE --> ACTIVATED: Kiểm tra cuối và commit nguyên tử
    REQUESTED --> EXPIRED: Hết thời hạn
    WAITING --> EXPIRED: Hết thời hạn
    ELIGIBLE --> EXPIRED: Hết thời hạn
    ON_HOLD --> CANCELLED: Xác minh phản đối / phát hiện gian lận
    ON_HOLD --> PROOF_VERIFIED: Rà soát và phê duyệt tiếp hợp lệ
    ACTIVATED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    REJECTED --> [*]
```

Các tên trạng thái chỉ là **mô hình thiết kế tham khảo**. Điều cần giữ là các **bất biến bảo mật**:

- Credential mới ở trạng thái **pending** trước khi hoàn tất recovery; không được xác thực như một yếu tố active.
- **Hết hold ≠ tự động kích hoạt**: phải kiểm lại quyền, trạng thái, deadline và chính sách tại điểm quyết định.
- Yêu cầu bị **hủy, hết hạn hoặc từ chối** không được khôi phục bằng một callback đến muộn.
- Một recovery transaction được **tiêu thụ tối đa một lần** theo chính sách; nhiều request đồng thời không tạo nhiều credential ngoài ý định.
- Người có quyền báo rủi ro **không tự có quyền thay đổi người sở hữu tài khoản hoặc thêm credential**.
- Recovery session có phạm vi hạn chế, không tự trở thành phiên ứng dụng có quyền đầy đủ.

## 9. Tách giai đoạn chờ khỏi giai đoạn kích hoạt

Việc khôi phục toàn bộ yếu tố nên phân biệt **chứng minh quyền** với **cấp quyền xác thực tương lai**.

```mermaid
sequenceDiagram
    actor U as Người yêu cầu recovery
    participant S as Recovery Service
    participant P as Policy / Identity Check
    participant N as Kênh thông báo độc lập
    participant V as MFA Verifier / Credential Registry
    actor O as Chủ tài khoản (nếu có thể phản hồi)
    U->>S: Bắt đầu yêu cầu thay authenticator
    S->>P: Kiểm chứng quyền recovery
    P-->>S: Kết quả và mức assurance
    S->>S: Tạo request có hạn và trạng thái pending
    S->>N: Gửi cảnh báo qua contact đã đăng ký trước
    N-->>O: Thông báo thay đổi đang chờ
    S-->>U: Hiển thị trạng thái WAITING / hold_until
    alt Chủ tài khoản báo trái phép
        O->>S: Báo không phải tôi qua kênh tin cậy
        S->>S: Đóng băng request và điều tra
        S-->>U: Chưa thể hoàn tất thay đổi
    else Hold kết thúc mà không có ngăn chặn
        S->>P: Đánh giá lại trạng thái, rủi ro và bằng chứng
        P-->>S: Đủ điều kiện / không đủ điều kiện
        S->>V: Chỉ kích hoạt credential sau kiểm tra cuối
        V-->>S: Kết quả commit nguyên tử
        S->>N: Thông báo kết quả qua kênh tin cậy
    end
```

### Trong thời gian chờ, người yêu cầu có quyền gì?

Cần áp dụng **quyền tối thiểu**:

- Cho xem **trạng thái recovery** và những hướng dẫn cần thiết.
- Có thể cho tiếp tục xác minh danh tính, cung cấp bằng chứng bổ sung hoặc hủy yêu cầu của chính họ theo policy.
- **Không cho authenticator đang chờ đăng nhập vào ứng dụng** hoặc thực hiện thao tác nhạy cảm.
- Không cấp phiên quản trị đầy đủ vì “đã gửi hồ sơ khôi phục”.
- Không cho thay email/số điện thoại cũ bằng contact mới rồi coi contact mới là kênh cảnh báo độc lập cho chính request đó.

Đối với tài khoản đang bị nghi chiếm, có thể cần **tạm hạn chế thay đổi credential, quyền và kênh recovery**. Việc hạn chế truy cập đang hoạt động phải được cân nhắc theo rủi ro, tránh tự khóa nhầm chủ tài khoản hợp lệ.

## 10. Thứ tự thay yếu tố và xử lý phiên đang tồn tại

Có hai đối tượng khác nhau: **authenticator mới đang chờ kích hoạt** và **authenticator/phiên hiện có**.

### Nếu người dùng còn một yếu tố tin cậy

Người dùng có thể hoàn tất **step-up** bằng yếu tố còn lại, thêm credential mới, kiểm thử và thu hồi thiết bị cũ theo quy trình. Không phải lúc nào cũng cần hold dài, nhưng hành động thêm/xóa yếu tố vẫn cần audit và thông báo.

### Nếu mất toàn bộ yếu tố

Việc chứng minh danh tính thông qua recovery có thể không đạt cùng assurance với authenticator cũ. Có thể phải sử dụng **hold, kiểm tra độc lập, phê duyệt bổ sung hoặc đăng ký credential mới từ phiên giới hạn quyền**, tùy yêu cầu của tài khoản.

### Nếu nghi thiết bị hoặc session đã bị chiếm

- Đánh giá **thu hồi authenticator bị nghi lộ** và hủy các recovery requests đáng ngờ.
- Xem xét **session cookie, refresh token, access token** hiện có; đổi mật khẩu/đổi yếu tố không nhất thiết vô hiệu hóa mọi phiên đã được cấp.
- Với token không thể thu hồi ngay, áp dụng giới hạn thời hạn, kiểm tra trạng thái tại tài nguyên và các biện pháp ứng phó đã được thiết kế.
- Thông báo cho chủ tài khoản về **credential mới được kích hoạt, credential cũ bị thu hồi** qua kênh tin cậy.

**Không tự vô hiệu tất cả yếu tố cũ ngay khi bất kỳ ai tạo yêu cầu khôi phục** nếu điều đó cho phép kẻ ngoài gây khóa tài khoản hàng loạt. Quy tắc thu hồi phụ thuộc chứng cứ, trạng thái và quyền xác minh của người yêu cầu.

## 11. Kẻ tấn công có thể đi vòng những lớp bảo vệ nào?

| Đường tấn công | Sai lầm thiết kế | Biện pháp |
| --- | --- | --- |
| **Chiếm email chính** | Khôi phục bằng email và chỉ cảnh báo về cùng email đó. | Kênh đã xác minh độc lập, kiểm thêm quyền recovery. |
| **SIM swap** | SMS là đường khôi phục duy nhất cho tài khoản đặc quyền. | Phương thức recovery mạnh hơn, phát hiện thay số và quy trình kiểm tra độc lập. |
| **Thay contact trước recovery** | Contact mới được dùng ngay làm kênh cảnh báo. | Phân biệt contact cũ đã tin cậy và contact mới đang chờ; trì hoãn/kiểm tra thay đổi contact. |
| **Helpdesk social engineering** | Nhân viên hỗ trợ có thể bỏ MFA, bỏ hold mà không kiểm chứng. | Quyền tối thiểu, quy trình xác minh danh tính, phê duyệt thứ hai khi cần, audit. |
| **Thông báo giả mạo** | Email bảo người dùng nhập OTP để “ngăn thay đổi”. | Hướng dẫn tự mở ứng dụng/trang chính thức, không chia sẻ mã. |
| **Lợi dụng nút “Không phải tôi”** | Một kẻ không xác thực có thể khóa mọi yêu cầu vô hạn. | Rate limit, xác minh phản đối, hold có kiểm soát và quy trình tranh chấp. |
| **Race giữa hủy và kích hoạt** | Hai node cùng chấp nhận trạng thái cũ. | Chuyển trạng thái nguyên tử, kiểm lại hold/risk/expiry tại commit. |
| **Gửi lại request sau khi hết hạn** | Retry tự gia hạn thời gian chờ hoặc hồi sinh giao dịch. | TTL cố định có kiểm soát, transaction ID và trạng thái server. |
| **Đường fallback** | Khi gửi thông báo lỗi thì bỏ hold hoặc dùng OTP yếu. | Fail closed với thay đổi rủi ro cao, kiểm kênh khác hoặc rà soát. |
| **Đánh cắp session trước recovery** | Hold áp cho đăng nhập mới nhưng session cũ vẫn thay credential tùy ý. | Step-up và policy cho mọi đường thay đổi bảo mật. |

### Trường hợp người dùng không còn kênh cảnh báo nào

Đây là trường hợp vận hành khó, không thể “giải quyết” bằng cách gửi thông báo tới một contact chưa chứng minh. Tổ chức cần **đường khôi phục thay thế đã thiết kế trước**: mã dự phòng còn hợp lệ, authenticator dự phòng, xác minh danh tính phù hợp mức rủi ro hoặc quy trình hỗ trợ được phê duyệt. Có thể cần trì hoãn hoặc phê duyệt bổ sung; không được giả định rằng **không gửi được cảnh báo thì cứ kích hoạt**.

## 12. Thiết kế kỹ thuật: trạng thái và phép kiểm cuối cùng

Ví dụ bản ghi request recovery ở mức logic:

| Trường | Ý nghĩa |
| --- | --- |
| `recovery_id` | ID khó đoán cho một lần yêu cầu. |
| `account_id` | Tài khoản cố định ở server. |
| `purpose` | Ví dụ `REPLACE_MFA`; không được đổi thành cấp quyền quản trị. |
| `requested_credential_id` | Credential mới ở trạng thái pending. |
| `proof_context` | Kết quả xác minh quyền recovery đã kiểm chứng, không lưu bí mật thô. |
| `notice_channels_snapshot` | Các kênh đã đáng tin trước request, theo chính sách dữ liệu tối thiểu. |
| `created_at`, `hold_until`, `expires_at` | Thời điểm do server kiểm soát. |
| `notice_status` | Trạng thái gửi thông báo và lỗi cần xử lý. |
| `status`, `version` | Trạng thái có kiểm soát đồng thời. |
| `risk_flags`, `dispute_status` | Những tín hiệu chặn hoặc đòi rà soát bổ sung. |
| `approval_record` | Thông tin phê duyệt khi chính sách yêu cầu. |

**Không nên lưu bản rõ mã khôi phục, mật khẩu hoặc OTP** trong `proof_context`. Có thể lưu thông tin dạng “đã kiểm bằng phương pháp nào, khi nào, ai kiểm, đạt mức chính sách nào” phục vụ audit.

### Pseudocode độc lập ngôn ngữ

```text
request_recovery(account, requester, purpose):
    require authorized_recovery_initiation(requester, account, purpose)
    require rate_limit_and_abuse_checks_pass()

    proof = verify_recovery_eligibility(requester, account)
    if not proof.meets_policy:
        return DENIED

    notice_targets = trusted_contacts_registered_before_request(account)
    require notification_policy_can_be_satisfied(notice_targets)

    recovery = create_pending_recovery(
        account_id = account.id,
        purpose = purpose,
        verified_proof_context = proof.summary,
        pending_credential = provision_unactivated_credential(),
        expires_at = policy_request_deadline(),
        status = WAITING
    )

    ensure_required_notifications_dispatched(recovery, notice_targets)
    set_hold_until_using_policy_and_trusted_timestamps(recovery)
    return WAITING_WITH_LIMITED_RIGHTS


report_unauthorized_recovery(recovery_id, reporter_context):
    record_security_signal_without_revealing_account_details()
    apply_bounded_hold_or_review_based_on_risk(recovery_id)
    verify_reporter_for_high_impact_actions(reporter_context)
    if confirmed_unauthorized:
        atomically_cancel_recovery_and_block_pending_credential()
        trigger_incident_response()


finalize_recovery(recovery_id, verified_context):
    # Khoá/transaction nhất quán xuyên suốt kiểm tra và cập nhật
    begin_consistent_transaction()
    rec = lock_and_read_recovery(recovery_id)
    account = lock_and_read_account(rec.account_id)

    require rec.status == WAITING_OR_ELIGIBLE
    require trusted_server_now() >= rec.hold_until
    require trusted_server_now() < rec.expires_at
    require rec.dispute_status == NONE
    require rec.notice_status_satisfies_policy
    require verified_context_still_authorized_for(rec.account_id, rec.purpose)
    require rec.proof_context_still_acceptable
    require rec.pending_credential_is_valid_and_inactive
    require current_risk_and_approvals_meet_policy(account, rec)

    activate_pending_credential_for_exact_account(account, rec)
    mark_recovery_consumed_once(rec)
    commit()

    emit_security_audit_and_completion_notifications()
    return RECOVERY_COMPLETED_WITHOUT_AUTOMATIC_FULL_SESSION
```

**Đây là mô hình bảo mật, không phải code triển khai.** Khi triển khai thực tế phải giải quyết giao dịch dữ liệu, tính nhất quán giữa recovery store và credential registry, lỗi mạng, thông báo qua hàng đợi, phê duyệt thủ công và việc phát hành phiên riêng. `ensure_required_notifications_dispatched` cần quy tắc lỗi rõ ràng: nếu không thể xác minh việc gửi theo mức chính sách, **không được âm thầm bỏ bước bảo vệ**.

### Đồng thời: Cancel và Activate đến cùng lúc

Giả sử một node nhận báo “Không phải tôi” và chuyển request sang `ON_HOLD`, trong khi node khác định kích hoạt credential sau thời gian chờ.

```text
Trước khi thao tác:
  recovery.status = WAITING
  recovery.version = 8

Node A: báo trái phép
  CAS WAITING/version=8 -> ON_HOLD/version=9

Node B: kích hoạt sau hold
  Chỉ được commit nếu vẫn WAITING/version=8 và mọi policy đạt

Kết quả: tối đa một thao tác trạng thái thắng.
Nếu A thắng, B không được kích hoạt credential.
Nếu B đã commit trước A, cần xử lý hậu sự cố và revoke
credential/phiên phù hợp; không giả vờ rằng Cancel đã hoàn tác.
```

Quan trọng là **tính nguyên tử giữa kiểm tra trạng thái và kích hoạt credential**. Nếu recovery service đã chuyển `COMPLETED` nhưng credential registry vẫn cho phép một luồng khác kích hoạt bằng transaction cũ, lỗi race chưa được giải quyết.

## 13. Bảo vệ người dùng hợp lệ và khả năng tiếp cận

Thời gian chờ giúp phát hiện gian lận nhưng cũng gây trì hoãn cho người đang cần truy cập. Một chính sách quá cứng có thể khiến chủ tài khoản bị khóa lâu, còn kẻ tấn công lạm dụng yêu cầu recovery để gây **DoS**.

Các biện pháp cân bằng:

- **Phân tầng rủi ro:** thay một thiết bị khi còn khóa dự phòng mạnh khác với mất toàn bộ yếu tố của tài khoản quản trị.
- **Đường dự phòng đủ mạnh:** có recovery code dùng một lần, authenticator dự phòng hoặc quy trình identity verification phù hợp để giảm lệ thuộc vào một thiết bị.
- **Thông tin minh bạch:** hiển thị trạng thái, thời gian dự kiến theo chính sách, việc còn cần xác minh gì và các kênh hỗ trợ chính thức.
- **Hỗ trợ tiếp cận:** không bắt buộc chỉ có smartphone/SMS/sinh trắc nếu tồn tại lựa chọn phù hợp bảo mật và khả năng của người dùng.
- **Không tạo hold vô tận bằng request trùng:** giới hạn tần suất, chống enumeration và quản lý đúng một request còn hiệu lực theo phạm vi.
- **Ngoại lệ có quản trị:** nếu cần xử lý khẩn cấp, sử dụng phê duyệt có trách nhiệm, đủ bằng chứng, quyền hạn chế và audit, không “tắt MFA tạm” cho mọi người.

**Quyền được hỗ trợ không đồng nghĩa phải giảm mức xác minh**. Mục tiêu là cung cấp các đường recovery có tính khả thi và mức bảo vệ tương xứng, được chuẩn bị trước sự cố.

## 14. Ví dụ phân tích ba tình huống

### Tình huống A — Email chính bị chiếm, kẻ tấn công đòi thay passkey

**Bối cảnh:** kẻ tấn công có quyền truy cập email chính và gửi yêu cầu reset MFA. Tài khoản có một điện thoại đang đăng ký passkey và một kênh thông báo bảo mật khác được xác minh từ trước.

**Thiết kế cần có:**

1. Recovery không được tự thành công chỉ vì người yêu cầu đọc được email chính.
2. Gửi cảnh báo qua **kênh độc lập trước đó** nếu còn đáng tin.
3. Đặt yêu cầu ở trạng thái pending/hold theo rủi ro, chưa kích hoạt passkey mới.
4. Khi chủ tài khoản báo không thực hiện, dừng yêu cầu và kiểm tra phiên, contact và credential.
5. Nếu không thể xác minh danh tính người yêu cầu, **không cho thay MFA**, dù đã hết thời gian chờ.

**Bài học:** hold và thông báo có ích khi **độc lập với nguồn rủi ro**, không thể chữa một đường xác minh khôi phục sai từ đầu.

### Tình huống B — Người dùng mất toàn bộ thiết bị, không nhận được thông báo cũ

**Bối cảnh:** người dùng thực sự mất điện thoại, không có authenticator dự phòng; email phụ trước đây không còn truy cập được.

**Cách xử lý:** không cố gửi vào contact mới do chính yêu cầu khôi phục vừa nhập rồi coi đó là kênh độc lập. Chuyển sang quy trình recovery được phê duyệt: xác minh danh tính phù hợp, có thể cần phê duyệt bổ sung/hold theo chính sách; ghi audit và cấp quyền giới hạn cho đến khi authenticator mới được đăng ký an toàn.

**Bài học:** thiếu kênh cảnh báo không nên là lý do **fail open**, nhưng dịch vụ cần có một con đường hỗ trợ có trách nhiệm để người dùng hợp lệ không bị mất quyền vĩnh viễn.

### Tình huống C — Chủ tài khoản bấm “Không phải tôi” sát thời điểm kích hoạt

**Bối cảnh:** khoảng chờ kết thúc lúc 10:00; tại 09:59:59, người dùng gửi yêu cầu ngăn thay đổi. Đồng thời, một worker chạy hoàn tất recovery.

**Yêu cầu kỹ thuật:** cả hai phải gặp **một nguồn trạng thái có thẩm quyền** và cập nhật nguyên tử. Nếu phản đối được ghi nhận trước commit, **không kích hoạt**. Nếu credential đã được kích hoạt trước khi phản đối được xử lý, phải đưa yêu cầu sang **ứng phó sự cố**, đánh giá revoke credential/phiên và bảo vệ chủ tài khoản; không nói “đã hủy thành công” khi thay đổi đã có hiệu lực.

**Bài học:** khả năng ngăn thay đổi chỉ thật sự có ý nghĩa nếu được kết nối với **điểm quyết định cuối cùng** và có quy trình xử lý sự cố khi phát hiện muộn.

## 15. Ma trận kiểm thử

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Người yêu cầu có recovery proof không đủ mạnh | Không được cho tiếp tục chỉ nhờ thời gian chờ. |
| Yêu cầu mới tạo nhưng chưa xác minh quyền | Không kích hoạt hoặc dùng credential pending. |
| Chủ tài khoản còn authenticator dự phòng mạnh | Có thể dùng đường thay thế an toàn theo chính sách, không nhất thiết hold dài. |
| Mất toàn bộ yếu tố của tài khoản đặc quyền | Áp quy trình recovery mức cao, phê duyệt/hold khi chính sách yêu cầu. |
| Chưa gửi được thông báo bắt buộc | Không tự coi thông báo đã đạt yêu cầu, không fail open. |
| Thông báo chỉ đi đến contact vừa nhập lúc recovery | Không được coi đó là kênh độc lập. |
| Địa chỉ thông báo chính nằm trong email đang nghi bị chiếm | Kênh ấy không được coi là kiểm soát độc lập đủ cho tình huống. |
| Người dùng không nhận hoặc không đọc thông báo | Không suy ra người dùng đồng ý; vẫn cần hoàn tất đủ policy. |
| Hold kết thúc, recovery chưa đủ chứng cứ | Không kích hoạt. |
| Hold kết thúc, request đang `ON_HOLD` | Không kích hoạt. |
| Request hết hạn trước khi hold kết thúc | Từ chối hoàn tất và áp quy trình yêu cầu mới. |
| Refresh trang/retry request recovery | Không tự gia hạn hold hoặc tạo vô hạn giao dịch mới. |
| Request bị hủy, sau đó callback cũ đến | Không hồi sinh hoặc kích hoạt credential. |
| Hai worker hoàn tất cùng một request | Tối đa một lần tiêu thụ và một credential active theo policy. |
| Hủy và kích hoạt đồng thời | Một chuyển trạng thái thắng; trạng thái và credential luôn nhất quán. |
| Click “Không phải tôi” không xác thực nhiều lần | Có rate limit và xử lý tín hiệu rủi ro, không khóa tài khoản vĩnh viễn do DoS. |
| Chủ tài khoản xác thực bằng thiết bị còn tin cậy để hủy | Yêu cầu được hủy và không thể hoàn tất sau đó. |
| Kẻ tấn công đổi email rồi yêu cầu recovery | Kiểm liên hệ cũ và rủi ro thay contact, không chỉ tin contact mới. |
| Recovery thành công nhưng session cũ đáng ngờ vẫn sống | Áp chính sách thu hồi/đánh giá session và token liên quan. |
| Credential mới bị kích hoạt nhưng sau đó báo gian lận | Có thể revoke credential, hạn chế phiên, điều tra và hỗ trợ chủ tài khoản. |
| Email cảnh báo chứa seed/OTP/recovery token | Bị coi là lỗi bảo vệ dữ liệu; nội dung cần tối thiểu hóa. |
| Tài khoản chưa từng đăng ký kênh thông báo phụ | Có đường recovery thay thế được kiểm soát, không giả vờ có kênh độc lập. |
| Recovery request từ một tài khoản gửi tới tài khoản khác | Kiểm account binding, không cho thay credential của người khác. |
| Đổi mục đích `REPLACE_MFA` thành `GRANT_ADMIN` | Từ chối purpose mismatch. |
| Đồng hồ client bị chỉnh sai | Không làm đổi hold/deadline do server quản lý. |
| Credential active khi đang ở trạng thái `WAITING` | Bị phát hiện là lỗi nghiêm trọng; verifier không cho dùng credential pending. |

Các trường hợp này nên được thực hiện trong **môi trường thử nghiệm và với tài khoản/thiết bị được cấp quyền**. Đánh giá không chỉ màn hình thông báo mà cả **recovery state, credential registry, session và audit log** sau mỗi tình huống.

## 16. Audit và chỉ số vận hành

### Sự kiện nên ghi

- Tạo yêu cầu recovery: tài khoản, mục đích, thời điểm, mã giao dịch và nguồn ngữ cảnh tối thiểu.
- Kết quả xác minh quyền khôi phục: phương pháp/assurance đã dùng, actor hoặc người phê duyệt khi có.
- Chọn kênh thông báo: loại kênh, trạng thái gửi; tránh lưu contact đầy đủ nếu không cần.
- Bắt đầu/kết thúc hold, lý do tạm giữ, sự kiện “Không phải tôi”.
- Chuyển trạng thái recovery, kích hoạt/thu hồi authenticator và các phiên có liên quan.
- Lỗi gửi thông báo, lỗi commit hoặc race conflict cần điều tra.

**Không ghi** mật khẩu, OTP, TOTP seed, private key, recovery code, token phiên, liên kết bearer còn hiệu lực hoặc dữ liệu sinh trắc thô.

### Các chỉ số hữu ích

| Chỉ số | Câu hỏi trả lời |
| --- | --- |
| Số yêu cầu recovery theo phương thức và nhóm rủi ro | Đâu là đường khôi phục được sử dụng nhiều nhất? |
| Tỷ lệ recovery bị chặn do thiếu bằng chứng | Chính sách xác minh có đang hoạt động? |
| Tỷ lệ thông báo gửi được qua kênh độc lập | Chủ tài khoản có cơ hội phát hiện hợp lý không? |
| Số yêu cầu bị báo “Không phải tôi” | Có dấu hiệu bị lạm dụng hoặc người dùng nhầm quy trình không? |
| Thời gian từ thông báo đến phản đối | Khoảng chờ hiện tại có đủ giá trị để người dùng phản ứng không? |
| Tỷ lệ recovery bị hold và được rà soát | Có quá nhiều false positive hoặc điểm nghẽn hỗ trợ không? |
| Số thay đổi bị phát hiện trái phép sau khi hoàn tất | Kiểm soát đang bỏ sót điều gì? |
| Tỷ lệ tài khoản hợp lệ bị khóa oan | Thời gian chờ/quy trình phản đối có bị lạm dụng để gây DoS không? |

Đo hiệu quả bằng **số vụ chiếm quyền được ngăn, tốc độ phản ứng và tác động tới người dùng hợp lệ**, không chỉ bằng số email đã gửi hoặc số giờ người dùng phải chờ.

## 17. Checklist thiết kế khôi phục an toàn

- [ ] Đã xác định **những quyền và tài sản** mà một yêu cầu recovery có thể khôi phục.
- [ ] Xác minh quyền recovery là bước **bắt buộc**, không được thay bằng việc chờ đủ giờ.
- [ ] Có phân tầng rủi ro: thay một yếu tố khi còn backup khác với mất toàn bộ yếu tố.
- [ ] Thời gian chờ được định nghĩa theo **mốc server tin cậy** và policy, không theo đồng hồ client.
- [ ] `hold_until` và `expires_at` được phân biệt; hết hold không tự kích hoạt credential.
- [ ] Kênh cảnh báo đã được **xác minh trước request** và được đánh giá độc lập với đường recovery bị nghi chiếm.
- [ ] Có phương án khi email/điện thoại cũ không truy cập được hoặc gửi thông báo thất bại.
- [ ] Thông báo nêu hành động, tài khoản/dịch vụ, thời điểm và đường báo cáo chính thức.
- [ ] Không đưa secret, OTP, token phiên hoặc bearer recovery link có quyền cao vào thông báo/log.
- [ ] Người dùng có thể báo “Không phải tôi” qua một đường rõ ràng, được thực thi tại server.
- [ ] Hành động tạm giữ có giới hạn và chống DoS; hủy/tác động lớn có xác minh phù hợp.
- [ ] Credential mới giữ **pending** trong thời gian chờ và chỉ active sau kiểm tra cuối.
- [ ] Kiểm tra account, purpose, policy, mức xác minh, trạng thái tranh chấp và thông báo ngay tại thời điểm commit.
- [ ] Chuyển trạng thái/kích hoạt credential nhất quán và **chống replay/race**.
- [ ] Request đã hủy, hết hạn, từ chối không thể hồi sinh bằng retry hoặc callback đến muộn.
- [ ] Có quy trình ứng phó nếu chủ tài khoản phát hiện thay đổi **sau khi đã kích hoạt**.
- [ ] Đăng ký/thay/thu hồi authenticator có audit và thông báo độc lập.
- [ ] Recovery session có quyền hạn chế, không tự là phiên đăng nhập đầy đủ.
- [ ] Đã xem xét session/token còn sống sau thay đổi credential.
- [ ] Nhân viên hỗ trợ có quyền tối thiểu, phê duyệt rõ và được đào tạo chống social engineering.
- [ ] Có recovery dự phòng phù hợp khả năng tiếp cận, không phụ thuộc bắt buộc vào smartphone/sinh trắc.
- [ ] Đã kiểm thử tình huống mất toàn bộ yếu tố, email bị chiếm, đổi contact, lỗi gửi cảnh báo, hủy sát thời điểm kích hoạt và nhiều request song song.
- [ ] Có chỉ số về gian lận, khóa oan, thời gian xử lý và khả năng nhận được thông báo.

**Kết luận:** Trong khôi phục MFA, **thời gian chờ tạo cơ hội phản ứng**, **thông báo độc lập giúp chủ tài khoản phát hiện yêu cầu lạ**, còn **khả năng ngăn thay đổi buộc hệ thống phải dừng hoặc rà soát trước khi cấp quyền xác thực mới**. Cả ba chỉ có hiệu lực nếu được gắn với một giao dịch recovery có kiểm tra danh tính, trạng thái server, giới hạn thời gian, chống race và audit. Một yêu cầu không đủ bằng chứng không trở thành an toàn nhờ hết giờ; một cảnh báo gửi vào kênh đã bị chiếm không phải độc lập; và một nút “Không phải tôi” không có tác động đến việc kích hoạt credential chỉ là hình thức. Thiết kế recovery tốt bảo vệ cả **tài khoản khỏi kẻ mạo danh** lẫn **khả năng lấy lại quyền truy cập của người dùng hợp lệ**.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 – Authentication and Authenticator Management (Account Recovery)](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP – Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP – Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP – Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)
