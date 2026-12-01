# Phân biệt kênh chính, kênh ngoài băng và cách ràng buộc yêu cầu xác thực

## 1. Vì sao hai kênh liên lạc chưa chắc tạo ra một lần xác thực an toàn?

Người dùng đăng nhập trên máy tính, sau đó nhận mã trên điện thoại. Trông như đã có hai kênh độc lập, nhưng điều gì xảy ra nếu kẻ gian mở **một phiên đăng nhập khác** và lừa người dùng nhập mã vào phiên đó? Hoặc người dùng đang không đăng nhập mà điện thoại liên tục hiện thông báo **“Chấp nhận?”**, rồi vô tình bấm đồng ý?

Hai trường hợp trên cho thấy ba vấn đề phải được giải quyết cùng lúc:

1. **Phân biệt kênh chính và kênh ngoài băng:** bên nào trao đổi dữ liệu gì, với ai và qua ranh giới tin cậy nào?
2. **Ràng buộc yêu cầu xác thực:** mã hoặc phê duyệt trên kênh phụ phải tương ứng với **đúng yêu cầu đang chờ** ở kênh chính, không phải một yêu cầu bất kỳ.
3. **Kiểm soát danh tính, sự hiện diện và ngữ cảnh:** người dùng phải chủ động tham gia; authenticator phải được đăng ký và xác minh; verifier phải kiểm tra thời hạn, một lần sử dụng và hạn mức thử.

Bài thuộc chương **Xác thực qua kênh liên lạc** của module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, hướng tới việc **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Đây là kiến thức **bảo mật chung**, không lệ thuộc ngôn ngữ lập trình, nền tảng di động hoặc nhà cung cấp danh tính cụ thể.

> **Kết luận mở đầu:** Kênh ngoài băng (*out-of-band – OOB*) không đơn giản là “một tin nhắn đi tới điện thoại”. Nó là **luồng xác thực phụ** có quan hệ tin cậy với verifier, được gắn với đúng yêu cầu ở kênh chính. Việc sử dụng OOB không tự động tạo tính chống phishing.

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định **kênh chính** (*primary channel*), **kênh thứ cấp/ngoài băng** (*secondary/OOB channel*), **claimant**, **verifier** và **authenticator**.
- Phân biệt **kênh giao tiếp** với **thiết bị**, **yếu tố xác thực**, **phiên đăng nhập** và **ứng dụng**.
- Vẽ và phân tích hai kiểu OOB: **mã đi từ phụ về chính** và **mã đi từ chính sang phụ**.
- Giải thích tại sao **chỉ bấm Approve** hoặc so sánh số rồi bấm Yes không đáp ứng mô hình OOB hiện hành của NIST.
- Thiết kế cơ chế ràng buộc **tài khoản – yêu cầu – authenticator – mục đích – thời hạn – lần sử dụng**.
- Nhận diện nguy cơ phishing relay, MFA fatigue, session mix-up, SIM swap, replay và đường khôi phục yếu.
- Phân biệt OOB SMS, push, TOTP sinh tại chỗ, email code và FIDO2/WebAuthn.
- Đề xuất kiểm soát và bài kiểm thử thực tế cho một hệ thống MFA dùng nhiều kênh.

## 3. Thuật ngữ: kênh chính, kênh ngoài băng và các bên tham gia

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Claimant** – bên yêu cầu xác thực | Người hoặc thực thể tuyên bố mình có quyền đăng nhập | Người mở cổng nhân viên |
| **Verifier** – bên xác minh | Hệ thống kiểm chứng bằng chứng xác thực và quyết định kết quả | Hệ thống đăng nhập của dịch vụ hoặc IdP |
| **Primary channel** – kênh chính | Kênh mà phiên đăng nhập/yêu cầu xác thực đang được thực hiện | Trình duyệt giao tiếp với verifier qua HTTPS |
| **Secondary/OOB channel** – kênh ngoài băng | Kênh riêng giữa verifier và authenticator đã đăng ký để lấy hoặc trả lời một thử thách | Ứng dụng xác thực liên lạc với verifier bằng kênh được bảo vệ |
| **OOB authenticator** | Thiết bị/phương thức xác thực có thể được verifier nhận diện riêng và liên lạc qua kênh thứ cấp | Ứng dụng push được ràng buộc bằng khóa mật mã, hoặc cơ chế SMS/thoại PSTN có hạn chế |
| **Challenge/OOB secret** | Giá trị ngắn hạn dùng để gắn hoạt động trên hai kênh | Mã ngẫu nhiên hiện ở trình duyệt, được nhập trên thiết bị xác thực |
| **Authentication request** | Một yêu cầu cụ thể cần chứng minh quyền kiểm soát authenticator | Đăng nhập tài khoản A ở phiên trình duyệt X |
| **Session** – phiên | Trạng thái được thiết lập sau khi xác thực thành công | Cookie phiên tại ứng dụng, phiên IdP |

Đừng hiểu “kênh chính” là **mật khẩu**, “kênh phụ” là **điện thoại**, hoặc “hai kênh” là **hai yếu tố**. Kênh là **đường giao tiếp**. Yếu tố xác thực là loại bằng chứng như điều người dùng biết, sở hữu hoặc đặc điểm sinh trắc; còn thiết bị là nơi có thể chứa authenticator.

### Sơ đồ tổng thể

~~~mermaid
flowchart LR
    U["Người dùng"] -->|"Thao tác đăng nhập"| B["Trình duyệt / phiên A"]
    B <-->|"KÊNH CHÍNH"| V["Verifier"]
    U -->|"Chủ động chuyển thử thách"| D["Authenticator đã đăng ký"]
    D <-->|"KÊNH NGOÀI BĂNG"| V
    V --> R{"Đúng tài khoản, yêu cầu,<br/>authenticator, thời hạn?"}
    R -- Không --> N["Từ chối"]
    R -- Có --> C["Tiêu thụ thử thách<br/>và hoàn tất phiên A"]
~~~

**Điểm xác minh nằm ở verifier:** không đủ để điện thoại hiển thị mã hay người dùng nhấn nút. Verifier phải biết câu trả lời đến từ **authenticator nào** và thuộc **yêu cầu đăng nhập nào**.

## 4. Hai kênh có bắt buộc nằm trên hai thiết bị khác nhau?

**Không.** Theo NIST SP 800-63B-4, kênh OOB phải **tách biệt với kênh chính**, nhưng hai kênh có thể kết thúc trên **cùng một thiết bị vật lý** nếu thiết bị không tự làm rò rỉ thông tin giữa chúng mà **không có sự tham gia của người dùng**.

Ví dụ:

- **Hai thiết bị:** người dùng đăng nhập trên laptop, ứng dụng xác thực trên điện thoại nhận thử thách qua kênh riêng.
- **Một thiết bị:** người dùng đăng nhập qua trình duyệt di động, mở ứng dụng xác thực riêng đã được liên kết với verifier để xử lý thử thách. Điều kiện tách kênh, xác thực authenticator và sự tham gia thực của người dùng vẫn phải được kiểm tra.
- **Không đủ:** mở hai tab trên cùng một trình duyệt, cùng dựa trên một cookie, rồi gọi tab thứ hai là “ngoài băng”; không chứng minh có authenticator độc lập hoặc kênh thứ cấp được bảo vệ.

**Tách kênh không có nghĩa tách hoàn toàn mọi rủi ro.** Thiết bị đã bị xâm nhập ở mức hệ điều hành có thể ảnh hưởng cả trình duyệt lẫn ứng dụng xác thực. Đối với tài nguyên có rủi ro cao, cần cân nhắc bảo vệ thiết bị, kiểm chứng ứng dụng, yếu tố kích hoạt authenticator và phương thức chống phishing phù hợp.

## 5. Hai mô hình chuyển thử thách giữa các kênh

### 5.1. Mô hình A — Từ kênh phụ sang kênh chính

Verifier tạo một bí mật ngắn hạn, gửi đến authenticator qua kênh phụ; người dùng đọc mã tại đó và nhập lại vào phiên đăng nhập đang mở trên kênh chính.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant P as Trình duyệt (chính)
    participant V as Verifier
    participant O as Authenticator (ngoài băng)
    U->>P: Yêu cầu đăng nhập
    P->>V: Bắt đầu yêu cầu R1
    V->>V: Tạo mã ngắn hạn cho R1
    V->>O: Gửi mã qua kênh thứ cấp
    O-->>U: Hiển thị mã
    U->>P: Nhập mã vào yêu cầu R1
    P->>V: Gửi mã kèm ngữ cảnh R1
    V->>V: Kiểm tra đúng, còn hạn, chưa dùng và đúng R1
    V-->>P: Thành công hoặc từ chối
~~~

Ví dụ dễ thấy: **mã SMS được gửi tới số đã đăng ký và nhập vào trang đăng nhập**. Nhưng SMS/thoại qua mạng điện thoại (PSTN) là **authenticator có hạn chế** vì rủi ro chuyển SIM, chuyển số và chiếm đoạt kênh. Nó cũng **không chống phishing thời gian thực**: người dùng có thể bị lừa nhập mã trên trang giả để kẻ gian chuyển tiếp sang trang thật.

### 5.2. Mô hình B — Từ kênh chính sang kênh phụ

Verifier tạo thử thách, hiển thị trên phiên đang đăng nhập; người dùng **chủ động chuyển giá trị đó** sang authenticator, và authenticator trả lại qua kênh phụ đã được xác thực.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant P as Trình duyệt (chính)
    participant V as Verifier
    participant O as Ứng dụng xác thực (ngoài băng)
    U->>P: Yêu cầu đăng nhập
    P->>V: Bắt đầu yêu cầu R2
    V-->>P: Hiển thị thử thách ngắn hạn cho R2
    P-->>U: Hiển thị số hoặc mã QR
    U->>O: Nhập số hoặc quét thử thách R2
    O->>V: Trả thử thách qua kênh riêng đã xác thực
    V->>V: Kiểm tra authenticator và ràng buộc R2
    V-->>P: Thành công hoặc từ chối
~~~

Ví dụ: trình duyệt hiện **một số ngẫu nhiên**, người dùng nhập **số đó vào ứng dụng xác thực trên điện thoại**. Một thiết kế khác dùng QR chỉ chứa thử thách ngắn hạn và thông tin điều hướng đã được xác minh; ứng dụng đọc mã rồi trả lời verifier qua kênh bảo vệ.

**QR không tự tạo bảo mật.** Phải kiểm tra nguồn phát hành, thông tin thử thách, nơi QR dẫn tới, tính một lần và quan hệ với yêu cầu đăng nhập. Một QR độc hại có thể dẫn người dùng đến trang giả; việc quét QR không mặc nhiên là bằng chứng chống phishing.

## 6. Vì sao “chỉ bấm Chấp nhận” chưa đủ?

Một thiết kế push đơn giản hoạt động như sau:

1. Có người biết mật khẩu của tài khoản.
2. Người này yêu cầu đăng nhập, khiến điện thoại chủ tài khoản nhận push.
3. Điện thoại hiện nút **Chấp nhận/Từ chối** mà không yêu cầu người dùng chuyển thử thách từ phiên đang đăng nhập.
4. Chủ tài khoản có thể bấm nhầm, hoặc bấm vì bị nhiều thông báo quấy rầy (*MFA fatigue*).

**NIST SP 800-63B-4 đã không còn chấp nhận** phương thức OOB chỉ **so sánh bí mật hiện ở hai kênh rồi bấm Approve/Yes**, vì người dùng có thể phê duyệt mà không thực sự so sánh. Trong mô hình hiện hành, khi việc hoàn tất là **phê duyệt trên kênh phụ**, authenticator phải nhận **giá trị được người dùng chuyển từ kênh chính** và gửi lại qua kênh phụ để ràng buộc đúng yêu cầu.

Điều này cần phân biệt rõ:

| Giao diện | Người dùng có chủ động chuyển thử thách không? | Nhận định |
|---|---|---|
| Push chỉ có `Approve` / `Deny` | Không | Dễ chịu tác động từ push fatigue; không đáp ứng yêu cầu OOB nêu trên |
| Hai màn hình hiện cùng số, chỉ bấm `Yes` | Không thực sự chuyển mã | Không còn là cách OOB được NIST chấp nhận |
| Điện thoại đưa danh sách ba số, người dùng chọn số giống trên web | Chỉ chọn từ danh sách giới hạn | Không thay thế việc chuyển bí mật theo yêu cầu hiện hành |
| Web hiện số ngẫu nhiên, người dùng **nhập số** vào authenticator | Có | Có thể ràng buộc yêu cầu nếu verifier thực thi đầy đủ các điều kiện khác |
| Web hiện QR, người dùng chủ động quét bằng authenticator đã đăng ký | Có, tùy giao thức/thiết kế | Phải xác minh đúng phiên, đúng ứng dụng và kênh trả lời |

**Number matching** theo khuyến nghị thực hành của CISA giúp giảm push fatigue khi người dùng nhập số từ màn hình đăng nhập vào ứng dụng. Tuy nhiên, đó **không phải bằng chứng xác thực chống phishing** giống cơ chế mật mã ràng buộc với nguồn gốc dịch vụ. Không gọi mọi kiểu “số khớp nhau” là đạt cùng một mức bảo đảm.

## 7. Ba loại ràng buộc thường bị nhầm với nhau

Từ “ràng buộc” (*binding*) có nhiều nghĩa. Cần gọi đúng đối tượng:

| Loại ràng buộc | Câu hỏi | Ví dụ |
|---|---|---|
| **Authenticator binding** – gắn phương thức xác thực với tài khoản | Điện thoại/ứng dụng/khóa nào được đăng ký cho tài khoản A? | Đăng ký thiết bị có khóa định danh riêng, xác minh người đăng ký |
| **Request/channel binding** – gắn hai kênh của một yêu cầu | Phê duyệt từ thiết bị có dành cho **phiên R1**, không phải R2? | Chuyển thử thách ngắn hạn giữa kênh chính và kênh OOB |
| **Transaction binding** – gắn xác thực với hành động cụ thể | Người dùng xác nhận **giao dịch nào**, với giá trị/người nhận nào? | Thử thách gắn với việc đổi người thụ hưởng đã được hiển thị rõ |
| **Verifier-name/origin binding** – gắn bằng chứng mật mã với dịch vụ hợp lệ | Authenticator có phản hồi cho **đúng nguồn gốc (origin)/định danh verifier** không? | FIDO2/WebAuthn, không chỉ nhập lại OTP |

**Không đánh đồng request binding với verifier-name binding.** Một mã OOB có thể gắn đúng phiên R1 trên máy chủ thật nhưng vẫn bị kẻ giả mạo chuyển tiếp trong một vụ phishing thời gian thực. Chính vì vậy NIST phân loại **OOB authentication không phải phishing-resistant**.

### Một ví dụ cần phân biệt

Một trang giả mở phiên R2 trên dịch vụ thật, rồi hiển thị cho nạn nhân một yêu cầu trông giống đăng nhập hợp pháp. Nếu nạn nhân chuyển đúng mã R2 theo hướng dẫn của trang giả, verifier thật có thể xác thực **R2 do kẻ gian kiểm soát**. Challenge binding hạn chế nhầm lẫn và duyệt mù, nhưng **không tự chứng minh người dùng đang tương tác với đúng trang hợp pháp**.

Phương thức mật mã chống phishing cần thêm cơ chế như **verifier-name binding** hoặc cơ chế liên kết với kênh phù hợp, không chỉ quy định rằng mã OOB là một lần sử dụng.

## 8. Hợp đồng dữ liệu tối thiểu của một yêu cầu OOB

Verifier nên quản lý một bản ghi yêu cầu nhất quán. Đây là **mô hình khái niệm**, không phải định dạng bắt buộc của giao thức:

| Trường | Vai trò | Ví dụ minh họa |
|---|---|---|
| **request_id** | Phân biệt các yêu cầu đang chờ | `R-2026-001` (ID minh họa) |
| **account_id** | Ràng buộc đúng tài khoản | `employee-A` |
| **primary_session_id** | Gắn với phiên trình duyệt đã khởi tạo | Nội bộ, không hiển thị như OTP |
| **authenticator_id** | Chỉ thiết bị/phương thức đã đăng ký được trả lời | `phone-auth-02` |
| **challenge/secret** | Thử thách ngẫu nhiên ngắn hạn | Số hoặc giá trị QR ngắn hạn |
| **purpose** | Phân biệt đăng nhập/khôi phục/phê duyệt hành động | `login`, `change-payee` |
| **context_digest** | Gắn dữ liệu hành động quan trọng khi cần | Tóm tắt được bảo vệ của giao dịch |
| **created_at / expires_at** | Ngăn xác nhận sau thời hạn | Khoảng hiệu lực ngắn đã định |
| **attempt_count** | Giới hạn thử sai | Bộ đếm dùng chung phía verifier |
| **status** | Chỉ một kết quả hợp lệ được chấp nhận | `pending`, `approved`, `denied`, `expired` |
| **consumed_at** | Chống replay, phục vụ audit | Thời điểm tiêu thụ hoặc rỗng |

Không đưa `primary_session_id`, secret xác thực, access token hoặc thông tin nhạy cảm vào URL/log chỉ để dễ chẩn đoán. Các ID mẫu ở trên **không phải bảo đảm bí mật hoặc tính không thể đoán**.

### Quyết định chấp nhận phải đồng thời đúng

~~~text
Một xác thực OOB chỉ được hoàn tất khi:
  - Tài khoản và authenticator còn hợp lệ;
  - Kênh phụ đã xác thực đúng authenticator;
  - Thử thách đúng yêu cầu/phiên đang chờ;
  - Mục đích, hành động và ngữ cảnh khớp;
  - Thử thách còn hạn, chưa bị hủy/thu hồi, chưa dùng;
  - Số lần thử chưa vượt hạn mức;
  - Hệ thống đánh dấu hoàn tất một cách nguyên tử.
Nếu một điều kiện không đạt: từ chối và ghi audit an toàn.
~~~

Khi có hai yêu cầu cùng nhập hoặc trả lời một challenge đúng tại hai máy chủ, **chỉ một** được phép chuyển trạng thái thành công. Không cấp hai phiên từ một bí mật OOB đã được sử dụng thành công.

## 9. Vòng đời của một yêu cầu xác thực OOB

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Khởi tạo R1
    Pending --> Dispatched: Gửi challenge qua kênh phù hợp
    Dispatched --> Approved: Authenticator đúng và thử thách khớp
    Dispatched --> Denied: Người dùng từ chối
    Dispatched --> Expired: Hết thời hạn
    Dispatched --> Cancelled: Người dùng hủy / thay phiên
    Dispatched --> Blocked: Vượt ngưỡng thử sai
    Approved --> Consumed: Hoàn tất nguyên tử với R1
    Consumed --> [*]
    Denied --> [*]
    Expired --> [*]
    Cancelled --> [*]
    Blocked --> [*]
~~~

Sơ đồ minh họa trạng thái logic; **Approved → Consumed** nên được thực hiện như một quyết định nguyên tử trong triển khai, không phải hai thao tác rời rạc khiến nhiều yêu cầu cùng được cấp quyền.

### Các nguyên tắc kiểm soát

- **Một lần sử dụng:** challenge đã hoàn tất không được dùng lại.
- **Thời hạn:** NIST yêu cầu xác thực OOB được hoàn tất trong **không quá 10 phút**; hệ thống có thể chọn thời hạn ngắn hơn theo nhu cầu và mức rủi ro.
- **Độ mạnh của mã:** NIST yêu cầu bí mật ngẫu nhiên ít nhất **6 chữ số thập phân hoặc tương đương**, dùng bộ sinh ngẫu nhiên được chấp thuận.
- **Rate limiting:** với bí mật dưới 64 bit, phải giới hạn số lần xác thực thất bại; **phát mã mới không được đặt lại số lần thất bại**.
- **Giới hạn push:** tránh gửi thông báo vô hạn khi nhiều yêu cầu thất bại hoặc bị từ chối.
- **Vô hiệu hóa yêu cầu cũ:** khi thay thế một challenge hoặc hủy một phiên, xác định rõ challenge nào còn hiệu lực và thu hồi yêu cầu không còn phù hợp.
- **Đường phục hồi:** người dùng mất thiết bị phải có cơ chế được bảo vệ, không được “chữa nhanh” bằng một đường xác thực yếu hơn.

*Ghi chú:* Các yêu cầu trên được tóm lược từ [NIST SP 800-63B-4, mục Out-of-Band Devices/Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/). Không xem 10 phút là thời hạn tối ưu cho mọi hệ thống.

## 10. Phân biệt OOB với SMS, TOTP, email và passkey

**Tên phương thức hoặc số thiết bị không đủ để xác định nó là OOB.** Cần xem verifier và authenticator trao đổi ra sao.

| Cơ chế | Có kênh phụ với verifier theo kiểu OOB? | Ý nghĩa và giới hạn |
|---|---|---|
| **SMS OTP** gửi đến số đã đăng ký | Có thể là OOB qua mạng điện thoại | PSTN là phương thức **restricted**; rủi ro SIM swap, chuyển số, lừa nhập mã |
| **OTP qua cuộc gọi thoại** | Có thể là OOB qua PSTN | Rủi ro định tuyến/chuyển tiếp cuộc gọi và social engineering |
| **Push ứng dụng đã gắn thiết bị, kênh bảo vệ, có chuyển thử thách** | Có thể đáp ứng OOB khi đủ điều kiện | Cần xác thực thiết bị, request binding, hạn dùng và chống fatigue |
| **Push chỉ hỏi Approve/Deny** | Có kênh liên lạc phụ nhưng chưa đủ yêu cầu OOB của NIST hiện hành | Dễ phê duyệt nhầm; thiếu chuyển thử thách giữa hai kênh |
| **TOTP sinh trong ứng dụng offline** | **Không phải OOB** theo định nghĩa này | Mã sinh tại authenticator và verifier riêng rẽ; không có kênh phụ chuyển challenge trong lần xác thực |
| **Email OTP** | **Không được NIST cho phép làm OOB authentication** | Email có thể dùng xác minh địa chỉ hoặc một số cơ chế recovery riêng, không đồng nghĩa MFA OOB đạt chuẩn |
| **Passkey/FIDO2/WebAuthn** | Không mặc định là OOB; thuộc xác thực mật mã | Có thể hỗ trợ chống phishing bằng ràng buộc với nguồn gốc dịch vụ; quy tắc thiết bị/UV tùy cấu hình |
| **QR đăng nhập trên thiết bị khác** | **Phụ thuộc giao thức** | QR chỉ là phương thức chuyển dữ liệu; có thể là OOB hoặc phần của giao thức mật mã khác |

Hai nhận định thường sai:

- “Ứng dụng TOTP nằm trên điện thoại nên chắc chắn là **kênh ngoài băng**.” Sai: TOTP có thể tạo mã offline; không phải luồng challenge OOB mà verifier gửi qua kênh thứ cấp.
- “Email và website là hai ứng dụng khác nhau nên email OTP chắc chắn được tính là OOB.” Sai theo **NIST SP 800-63B-4**: email **không được dùng cho OOB authentication**. Xác minh địa chỉ email và mã phục hồi là các mục đích khác, có chính sách riêng.

## 11. Hạn chế của kênh PSTN: SMS và cuộc gọi thoại

Dịch vụ có thể dùng SMS/thoại cho OOB, nhưng quyền nhận thông điệp qua số điện thoại có thể bị thay đổi mà chủ tài khoản không biết.

Rủi ro:

- **SIM swap hoặc cấp lại eSIM trái phép:** mã đến thiết bị khác.
- **Port-out/chuyển số gian lận:** quyền nhận số chuyển sang nhà cung cấp khác.
- **Chuyển tiếp cuộc gọi:** mã qua thoại có thể đến một đích khác.
- **Số được tái cấp:** người mới nhận số cũ có thể nhận thông điệp dịch vụ vẫn liên kết với người trước.
- **Phishing relay:** người dùng nhập OTP nhận qua SMS vào trang giả; kẻ xấu sử dụng nó trên trang thật.

Vì vậy:

1. Không chỉ kiểm tra **mã đúng**, mà còn đánh giá tình trạng số thuê bao/thiết bị theo khả năng và mức rủi ro.
2. **Đổi số đã đăng ký** phải được xem là **gắn authenticator mới**, có xác minh danh tính và quyền thay đổi tương xứng.
3. Cung cấp phương thức khác không phụ thuộc PSTN, đặc biệt cho người dùng không thể nhận SMS.
4. Không để **SMS recovery** trở thành đường yếu nhất cho một tài khoản đang dùng khóa bảo mật chống phishing.
5. Cân nhắc bảo vệ tài khoản nhà mạng, thông báo thay SIM/số và quy trình khôi phục an toàn.

**Đây không phải lệnh cấm SMS MFA ở mọi bối cảnh.** NIST phân loại PSTN OOB là **restricted authenticator**, nghĩa là có hạn chế và yêu cầu đánh giá tương ứng; độ phù hợp còn phụ thuộc tổ chức và chuẩn đang áp dụng.

## 12. Mã OOB không tự bảo vệ trước phishing và chiếm phiên

Một điểm nền tảng: **OOB authentication không được NIST xem là phishing-resistant**. Người dùng vẫn có thể bị lừa tương tác với một trang đăng nhập giả và chuyển thử thách sang phiên do kẻ gian khởi tạo tại dịch vụ thật.

Ba kiểu rủi ro khác nhau:

| Rủi ro | Điều gì bị lợi dụng? | Cần biện pháp gì? |
|---|---|---|
| **Phishing relay** | Mã/thử thách được chuyển qua người dùng nhưng vào sai phiên/môi trường | Ưu tiên xác thực mật mã chống phishing cho tài nguyên nhạy cảm; giáo dục nhận diện trang, bảo vệ origin |
| **MFA fatigue** | Hàng loạt push làm người dùng bấm chấp nhận vô thức | Chuyển bí mật từ primary sang OOB, hạn chế push, báo cáo yêu cầu lạ |
| **Session hijack** | Cookie/token bị đánh cắp sau khi MFA thành công | Bảo vệ phiên, thu hồi token, thời hạn, step-up ở hành động rủi ro cao |

**Request binding** giúp ngăn “duyệt nhầm” hoặc “mã không thuộc phiên này”, nhưng **không phải** bằng chứng kẻ gian không thể dàn dựng một phiên đăng nhập hợp lệ ở trang thật rồi dẫn người dùng vào vòng phishing. Phương thức FIDO2/WebAuthn với chính sách phù hợp có thể giảm nguy cơ này nhờ **ràng buộc mật mã với verifier/origin**.

Với hành động có hậu quả lớn như **đổi tài khoản nhận tiền**, cần xét **transaction binding**, xác minh nội dung giao dịch, quyền người dùng và độ mới/mức mạnh của xác thực; một mã OOB dùng đúng phiên đăng nhập vẫn không đủ để chứng minh đã chấp thuận **mọi** giao dịch về sau.

## 13. Tình huống thực tế A — Đăng nhập trên laptop, nhận mã trên điện thoại

**Bối cảnh:** Nhân viên A đăng nhập cổng thông tin bằng laptop. Dịch vụ gửi OTP đến số điện thoại đã đăng ký. A nhận mã và nhập lại trên trang.

### Phân tích đúng

- **Primary channel:** phiên trình duyệt đang đăng nhập của A.
- **Secondary channel:** đường gửi mã qua mạng điện thoại.
- **Authenticator:** cơ chế chứng minh quyền kiểm soát số/thiết bị liên quan.
- **Ràng buộc:** mã phải thuộc đúng tài khoản và yêu cầu đang chờ, còn hạn và chưa dùng.
- **Rủi ro còn lại:** SIM swap, OTP relay, mất số, mã đến chậm và đường reset yếu.

### Kiểm tra

Nếu người khác nhập đúng OTP của A vào **một yêu cầu đăng nhập khác** trong hệ thống, kết quả không được tự động thành công. Nếu A đã dùng mã thành công rồi nhập lại, verifier phải từ chối.

**Giới hạn:** mã SMS có thể vẫn bị lừa chuyển tiếp để xác thực phiên do kẻ gian kiểm soát nếu người dùng bị phishing. Khi tài khoản nhạy cảm, nên chuyển sang phương thức chống phishing và loại bỏ đường fallback yếu.

## 14. Tình huống thực tế B — Hai yêu cầu push xuất hiện cùng lúc

**Bối cảnh:** A đang đăng nhập hợp pháp ở laptop, thấy thử thách **R1**. Cùng lúc một người khác khởi tạo yêu cầu **R2** cho tài khoản A. Ứng dụng xác thực trên điện thoại hiện hai thông báo.

### Thiết kế tốt

- Hiển thị rõ **yêu cầu nào đang chờ**, chỉ nhận phản hồi từ authenticator đã gắn với tài khoản.
- Yêu cầu A **chuyển mã của R1** từ màn hình đăng nhập sang ứng dụng, không chỉ bấm phê duyệt trên thông báo nổi.
- Khi điện thoại trả mã của R1 qua kênh phụ, verifier chỉ hoàn tất **R1**, không cho R2 hưởng kết quả.
- R2 có thử thách và trạng thái riêng; không tự được duyệt bởi việc A vừa hoàn tất R1.
- Có giới hạn số push và cách báo cáo các yêu cầu không do A khởi tạo.

**Câu hỏi quan trọng:** Nếu A chuyển nhầm mã của R2, **không được lấy điều đó làm bằng chứng phê duyệt R1**. Hệ thống cần gắn kết quả đúng phiên và xử lý yêu cầu bất thường theo chính sách.

## 15. Tình huống thực tế C — Quét QR để phê duyệt

**Bối cảnh:** Ứng dụng web hiện QR code để yêu cầu xác thực trong ứng dụng điện thoại đã đăng ký.

**Thiết kế đáng tin cậy** cần trả lời:

1. QR do **verifier hợp lệ** tạo cho một yêu cầu đã xác thực ngữ cảnh chưa?
2. QR mang **thử thách ngắn hạn** hay chứa URL/tác vụ ngoài phạm vi dự kiến?
3. Có gắn **tài khoản, phiên, mục đích và thời hạn** với challenge không?
4. Ứng dụng điện thoại có chứng minh identity/authenticator key với verifier qua **kênh phụ được bảo vệ** không?
5. Người dùng có biết đang xác thực **đăng nhập** hay **giao dịch nhạy cảm** không?
6. QR/mã có được **tiêu thụ một lần** và vô hiệu sau khi hoàn tất hoặc hủy không?

Một QR do kẻ gian dán đè lên hoặc đưa trong trang giả có thể điều hướng tới nguồn không đáng tin. **Quét thành công** không đồng nghĩa yêu cầu hợp lệ, và QR không tự bảo đảm chống phishing.

## 16. Tình huống thực tế D — Cùng một điện thoại cho trình duyệt và ứng dụng xác thực

**Bối cảnh:** Người dùng B mở web đăng nhập trên smartphone, sau đó chuyển sang ứng dụng xác thực trên **chính smartphone**.

Đây **không mặc nhiên sai**. Cần xem các luồng có thật sự tách biệt và không tự làm rò thông tin:

| Câu hỏi | Mục tiêu |
|---|---|
| App đã được gắn với tài khoản từ trước? | Chỉ authenticator hợp lệ được trả lời |
| App giao tiếp với verifier trên kênh riêng được bảo vệ? | Không coi một tab/cookie là OOB |
| Người dùng có chủ động chuyển thử thách? | Giảm duyệt mù, gắn đúng yêu cầu |
| App có yêu cầu mở khóa/xác minh người dùng phù hợp? | Bảo vệ thao tác trên thiết bị |
| Thiết bị có dấu hiệu bị chiếm quyền hoặc chia sẻ không an toàn? | Đánh giá rủi ro cùng thiết bị |
| Có phương thức thay thế khi app/thiết bị bị mất? | Đảm bảo phục hồi mà không mở đường yếu |

**Kết luận:** yếu tố quyết định là tính **độc lập về kênh và cơ chế kiểm soát**, không phải chỉ nhìn thấy “một điện thoại hay hai điện thoại”.

## 17. Ràng buộc với giao dịch: khi đăng nhập thành công vẫn chưa đủ

Giả sử người dùng vừa MFA để truy cập ngân hàng. Một phút sau, có yêu cầu đổi **số tài khoản người thụ hưởng**. Việc đã đăng nhập bằng OOB không nên được xem như đồng ý với **bất kỳ** người thụ hưởng nào.

Đối với tác vụ nhạy cảm, nên làm rõ:

- **Hành động:** đổi người thụ hưởng, chuyển tiền, cấp quyền quản trị, thay MFA...
- **Đối tượng:** tài khoản/ứng dụng nào đang bị thay đổi?
- **Giá trị quan trọng:** người thụ hưởng, số tiền, phạm vi quyền... nếu phù hợp.
- **Người yêu cầu:** tài khoản, quyền và phiên hiện tại.
- **Căn cứ xác thực:** phương thức và độ mới của lần xác thực; có cần step-up không?
- **Tính toàn vẹn:** nội dung người dùng xác nhận phải tương ứng với hành động thật được thực thi.

Ví dụ thiết kế khái niệm:

~~~text
Yêu cầu: Xác nhận đổi người thụ hưởng
Hiển thị tại nơi xác nhận:
  - Dịch vụ: Ngân hàng mẫu
  - Hành động: Đổi người thụ hưởng
  - Người thụ hưởng mới: [đã được người dùng kiểm tra]
  - Yêu cầu tham chiếu: R3
Verifier:
  - Gắn thử thách R3 với nội dung đã chốt;
  - Yêu cầu xác thực đủ mạnh/đủ mới;
  - Từ chối nếu nội dung giao dịch thay đổi;
  - Tiêu thụ kết quả đúng một lần.
~~~

Đây là **minh họa chính sách**. Chỉ hiển thị thông tin giao dịch trên thiết bị phụ không tự biến cơ chế thành **chữ ký giao dịch có bảo đảm mật mã**. Muốn chống sửa giao dịch ở mức cao, cần đánh giá cơ chế xác thực/chữ ký có gắn nội dung giao dịch theo chuẩn, thiết bị và mô hình đe dọa tương ứng.

## 18. Đổi thiết bị hoặc số điện thoại: đó là thay authenticator

Khi người dùng mất điện thoại, đổi SIM, chuyển số hoặc cài ứng dụng xác thực trên máy mới, họ có thể mất kênh thứ cấp cũ. Đường phục hồi thường là điểm bị tấn công vì nó có thể **thay đổi nơi nhận thử thách**.

Quy trình nên:

1. Xác minh người yêu cầu **đủ tin cậy theo mức rủi ro**, không chỉ dựa vào email/số đang nghi bị chiếm.
2. Nếu còn authenticator đã đăng ký trước đó, yêu cầu reauthentication/step-up phù hợp.
3. Khi mất toàn bộ authenticator, dùng cơ chế recovery đã được phê duyệt, có kiểm toán và giới hạn quyền hỗ trợ.
4. Chỉ gắn authenticator mới sau khi đáp ứng điều kiện; không coi việc **nhận được mã ở số mới** là bằng chứng người đang thay là chủ cũ.
5. Thông báo qua kênh đã được xác minh từ trước, để người dùng phát hiện thay đổi lạ.
6. Thu hồi authenticator cũ nếu mất/không còn tin cậy và đánh giá các phiên/token hiện có.
7. Ghi sự kiện với thông tin đủ điều tra nhưng **không log challenge secret, mã dự phòng hoặc khóa riêng**.

NIST coi thay số điện thoại đã đăng ký nhận OOB qua PSTN là **binding của một authenticator mới**. Vì vậy không được dùng “cập nhật số liên hệ” như một thao tác hành chính có thể bỏ qua bảo mật xác thực.

## 19. Checklist thiết kế an toàn cho hệ thống OOB

| Câu hỏi | Điều kiện nghiệm thu |
|---|---|
| Kênh chính và phụ đã được xác định rõ? | Có sơ đồ và ranh giới tin cậy |
| Authenticator có gắn với đúng tài khoản? | Có thông tin đăng ký, xác thực thiết bị/kênh hợp lệ |
| Kênh phụ được bảo vệ? | Có cơ chế bảo vệ phù hợp, không chỉ một tab khác |
| Có chủ động chuyển thử thách giữa hai kênh? | Không chỉ bấm Approve hoặc so số rồi bấm Yes |
| Kết quả trả về gắn đúng yêu cầu ở kênh chính? | R1 không thể dùng phản hồi của R2 |
| Challenge có thời hạn ngắn và khó đoán? | Dùng bộ sinh ngẫu nhiên phù hợp, kiểm tra expiry |
| Có chống sử dụng lại mã và phê duyệt? | Mỗi challenge thành công tối đa một lần |
| Có hạn mức thử sai và số lần push? | Giới hạn xuyên phiên/máy chủ, không reset khi gửi mã mới |
| Kết quả còn có thể dùng sau khi hủy phiên? | Không; challenge hủy/hết hạn bị từ chối |
| SMS/thoại được đánh giá như restricted authenticator? | Có lựa chọn thay thế và xét SIM change/porting |
| Email code có bị gán nhầm là OOB đạt NIST? | Không; phân biệt xác minh email/recovery với OOB authentication |
| Có kiểm tra phishing relay và MFA fatigue? | Negative tests, hỗ trợ báo cáo yêu cầu bất thường |
| Có cơ chế bảo vệ phiên sau xác thực? | Thu hồi token/session, timeout và step-up phù hợp |
| Có quy trình thay thiết bị/số an toàn? | Authenticator binding/recovery có xác minh và audit |
| Có xử lý trường hợp cùng một thiết bị? | Đảm bảo hai kênh được tách biệt, không tự chuyển dữ liệu |
| Có ràng buộc với giao dịch nhạy cảm? | Context đúng, không xác nhận giao dịch khác |
| Log có vô tình chứa OTP, push secret, token? | Chỉ giữ metadata tối thiểu cần kiểm toán |

## 20. Bài tập tình huống

### Bài 1 — Nhận diện các kênh

Người dùng mở đăng nhập web trên laptop, nhận SMS OTP trên điện thoại rồi nhập mã vào website.

**Yêu cầu:** Chỉ ra primary channel, secondary channel, verifier, authenticator và điều kiện cần để đảm bảo mã không được dùng cho yêu cầu khác.

### Bài 2 — Hai thiết bị có mặc nhiên an toàn?

Một trang web và một điện thoại đều hiện mã “1234”, người dùng chỉ bấm `Yes` trên điện thoại.

**Yêu cầu:** Giải thích vì sao **so sánh + phê duyệt** không đáp ứng mô hình OOB hiện hành của NIST; đề xuất thay thế theo hướng **chủ động chuyển thử thách**.

### Bài 3 — Hai phiên đồng thời

Kẻ xấu và người dùng hợp lệ cùng tạo hai yêu cầu đăng nhập cho một tài khoản. Người dùng định phê duyệt yêu cầu của mình.

**Yêu cầu:** Đề xuất cách verifier bảo đảm phản hồi của R1 không hoàn tất R2. Các trường trạng thái nào cần quản lý?

### Bài 4 — Cùng thiết bị

Người dùng đăng nhập trong trình duyệt điện thoại và dùng ứng dụng xác thực cài trên cùng máy.

**Yêu cầu:** Điều kiện nào cho phép gọi đây là hai kênh hợp lệ? Vì sao “cùng thiết bị” chưa đủ kết luận an toàn hoặc không an toàn?

### Bài 5 — SMS dùng để recovery

Tài khoản quản trị đăng nhập bằng khóa FIDO2 nhưng có thể reset khóa chỉ bằng mã SMS gửi đến số đã lưu.

**Yêu cầu:** Xác định đường yếu nhất, nguy cơ SIM swap và quy trình recovery nên thay đổi ra sao.

### Bài 6 — Phê duyệt giao dịch

Sau một lần SSO/MFA, hệ thống cho phép thay tài khoản nhận tiền. Người dùng nhận push “Xác nhận giao dịch” không nêu nội dung và không gắn với yêu cầu.

**Yêu cầu:** Thiết kế ràng buộc giao dịch và xác thực lại để ngăn nhầm hành động. Phân biệt challenge binding với chữ ký mật mã trên giao dịch.

### Bài 7 — Phishing relay

Một trang giả yêu cầu người dùng chuyển mã từ màn hình đăng nhập sang ứng dụng xác thực. Việc chuyển mã hoàn tất và dịch vụ thật cấp phiên cho người khởi tạo yêu cầu.

**Yêu cầu:** Vì sao OOB có request binding vẫn không phải phishing-resistant? Cơ chế nào nên ưu tiên cho quyền cao?

### Bài 8 — Thiết kế kiểm thử

Bạn cần kiểm thử một dịch vụ có web + push MFA trên môi trường lab được cấp phép.

**Yêu cầu:** Lập bộ test gồm: đúng yêu cầu, sai yêu cầu, mã hết hạn, mã dùng lại, hai phản hồi đồng thời, nhiều push, hủy yêu cầu, mất thiết bị và đổi số điện thoại.

## 21. Câu hỏi ôn tập

1. Kênh chính là gì? Kênh ngoài băng là gì?
2. Hai kênh có bắt buộc ở hai thiết bị vật lý khác nhau không?
3. Vì sao hai tab trình duyệt không tự tạo một OOB authenticator?
4. Mục đích của bí mật/thử thách ngắn hạn chuyển giữa hai kênh?
5. Có những hướng chuyển thử thách OOB chính nào?
6. Chỉ bấm Approve trong một push có đáp ứng yêu cầu OOB hiện hành của NIST không?
7. Chọn số từ một danh sách để phê duyệt có tương đương chuyển thử thách không?
8. Request/channel binding khác authenticator binding ở đâu?
9. Transaction binding khác request binding ở đâu?
10. Vì sao OOB không mặc nhiên chống phishing?
11. TOTP sinh mã offline có được xem là OOB không?
12. Email code được dùng như OOB authentication theo NIST SP 800-63B-4 không?
13. SMS/thoại qua PSTN có bị cấm hoàn toàn không?
14. Tại sao đổi số điện thoại là một sự kiện bảo mật quan trọng?
15. Khi hai yêu cầu đồng thời dùng một challenge, bao nhiêu yêu cầu được thành công?
16. Verifier có thể dùng một mã OOB thành công hai lần trong 10 phút không?
17. SSO login thành công có bảo vệ mọi giao dịch nhạy cảm sau đó không?
18. Passkey/WebAuthn khác OOB thủ công ở tính chống phishing như thế nào?

**Đáp án gợi ý:** (1) đường xác thực đang mở và đường liên lạc riêng với authenticator; (2) không; (3) thiếu cơ chế tách kênh, nhận diện authenticator; (4) gắn câu trả lời với đúng yêu cầu; (5) phụ → chính, chính → phụ; (6) không; (7) không; (8) gắn yêu cầu so với gắn thiết bị với tài khoản; (9) gắn hành động/nội dung; (10) mã vẫn có thể bị chuyển tiếp; (11) không theo mô hình này; (12) không, trừ các trường hợp xác minh email/recovery với mục đích khác; (13) không, nhưng restricted; (14) tương đương gắn authenticator mới; (15) tối đa một; (16) không; (17) không; (18) có thể gắn bằng chứng mật mã với verifier/origin nên giảm phishing relay.

## 22. Tổng kết

**Kênh chính** mang yêu cầu đăng nhập đang chờ; **kênh ngoài băng** kết nối verifier với một authenticator được xác minh trên đường độc lập. Hai kênh **không nhất thiết ở hai máy**, nhưng phải có sự tách biệt và tham gia chủ động của người dùng.

Điểm quyết định là **ràng buộc đúng yêu cầu**: bí mật hoặc thử thách phải được chuyển giữa hai kênh, đúng tài khoản, đúng authenticator, đúng phiên, đúng mục đích, còn hạn và chỉ được tiêu thụ một lần. Một push không có chuyển thử thách hoặc một phiên khác dùng nhầm phản hồi phải bị từ chối.

Cuối cùng, **OOB không đồng nghĩa chống phishing**. Với tài khoản đặc quyền, định danh trung tâm và giao dịch nhạy cảm, cần phối hợp phương thức xác thực mật mã chống phishing khi phù hợp, bảo vệ phiên/token, step-up, quản trị thay authenticator và quy trình phục hồi không yếu hơn cơ chế đăng nhập.

## Tài liệu tham khảo

- [NIST SP 800-63B-4 – Authenticator and Verifier Requirements, mục 3.1.3](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): khái niệm primary/OOB, cùng thiết bị, yêu cầu chuyển challenge, thời hạn, rate limiting và giới hạn SMS/email.
- [NIST SP 800-63B-4 – Phishing Resistance](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#phishing-resistance): phân biệt OOB/OTP thủ công với phương thức ràng buộc mật mã theo verifier.
- [CISA – Implementing Number Matching in MFA Applications](https://www.cisa.gov/sites/default/files/publications/fact-sheet-implement-number-matching-in-mfa-applications-508c.pdf): giảm push fatigue bằng việc người dùng nhập số từ màn hình đăng nhập.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): yếu tố xác thực, MFA fatigue, thay yếu tố và quy trình khôi phục.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): tổng quan xác thực khóa mật mã và khả năng chống phishing.
