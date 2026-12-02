# Kiểm tra phản hồi push bất đồng bộ để tránh gắn nhầm giao dịch

## 1. Tình huống mở đầu: người dùng bấm đúng, hệ thống duyệt sai

Một nhân viên đăng nhập vào ứng dụng trên laptop và nhận thông báo xác thực (*push MFA*) trên điện thoại. Trong khi thông báo đầu tiên còn chờ, người đó thử đăng nhập lại ở tab khác. Hai yêu cầu khác nhau được tạo: **R1** ở tab A và **R2** ở tab B.

Điện thoại nhận R2 trước; người dùng xác thực R2. Nếu máy chủ chỉ ghi **`mfa_approved=true` cho tài khoản** hoặc áp dụng phản hồi cho “yêu cầu đang chờ mới nhất”, hệ thống có thể **mở nhầm phiên R1**. Lỗi còn nguy hiểm hơn nếu hai yêu cầu là hai **giao dịch có nội dung khác nhau**: người dùng tưởng đang duyệt xem hóa đơn, nhưng máy chủ lại hoàn tất thao tác đổi tài khoản nhận tiền.

Đây là lỗi **gắn nhầm phản hồi bất đồng bộ** (*asynchronous response misbinding*): phản hồi có thể hợp lệ về chữ ký và đến từ thiết bị đúng, nhưng **được sử dụng cho sai yêu cầu**.

Bài thuộc chương **Thiết kế luồng xác thực an toàn** của module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`. Mục tiêu là **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**, với góc nhìn **bảo mật chung**, không phụ thuộc ngôn ngữ lập trình, dịch vụ push hay nhà cung cấp định danh cụ thể.

> **Nguyên tắc chính:** Một phản hồi “Approve” chỉ có ý nghĩa khi verifier chứng minh được nó thuộc **đúng tài khoản, đúng authenticator, đúng yêu cầu/phiên, đúng mục đích, đúng nội dung đã cố định và còn hạn**. Việc gửi thông báo thành công **không phải** bằng chứng xác thực thành công; việc nhận callback **không phải** lý do tự động cấp quyền.

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả vì sao push MFA thường là **luồng bất đồng bộ** và phản hồi có thể đến sai thứ tự, lặp lại hoặc không đến.
2. Phân biệt **thông báo đẩy**, **kênh xác thực ngoài băng**, **phản hồi đã xác thực** và **kết quả hoàn tất phiên**.
3. Thiết kế quan hệ ràng buộc **yêu cầu – tài khoản – phiên – authenticator – mục đích – nội dung giao dịch**.
4. Giải thích cơ chế chống **session mix-up**, **transaction misbinding**, **replay**, **MFA fatigue** và yêu cầu đã hết hạn.
5. Đề xuất máy trạng thái `pending / approved / denied / expired / cancelled / consumed` có cập nhật nguyên tử.
6. Đánh giá các mô hình nhận kết quả bằng **polling, callback/ping hoặc push kết quả** mà không tin mù quáng vào dữ liệu từ client.
7. Phân tích các ca thực tế: hai phiên đồng thời, phản hồi đến muộn, hai giao dịch khác nhau, đổi thiết bị và callback trùng lặp.
8. Xây dựng checklist kiểm thử âm tính, nhật ký kiểm toán và tiêu chí hoàn thành an toàn.

## 3. Các thành phần trong một luồng push MFA

| Thành phần | Chức năng | Điều phải kiểm tra |
|---|---|---|
| **Claimant** – người yêu cầu | Bắt đầu đăng nhập hoặc hành động | Có thực sự khởi tạo yêu cầu đang chờ? |
| **Kênh chính (primary)** | Trình duyệt/ứng dụng nơi phiên được khởi tạo | Yêu cầu thuộc phiên nào? |
| **Verifier/IdP** | Tạo thử thách, kiểm tra phản hồi, quyết định trạng thái | Có bằng chứng xác thực hợp lệ và ràng buộc đúng? |
| **Authenticator trên thiết bị** | Nhận thử thách, kiểm tra người dùng và trả lời | Có phải authenticator đã đăng ký? |
| **Kênh ngoài băng (secondary)** | Đường riêng để authenticator trao đổi với verifier | Có được bảo vệ và xác thực thiết bị không? |
| **Dịch vụ phân phối push** | Đánh thức/định tuyến thông báo đến ứng dụng | Chỉ là **phương tiện gửi**, không quyết định xác thực |
| **Relying Party (RP)** | Ứng dụng sử dụng kết quả IdP để cấp phiên/quyền | Kết quả có thuộc đúng phiên/hành động RP chờ không? |
| **Kho trạng thái yêu cầu** | Lưu request, thời hạn, authenticator, kết quả | Có nhất quán giữa các node và chống dùng lại không? |

Cần phân biệt hai ý nghĩa của từ **push**:

- **Push notification MFA:** dịch vụ gửi thông báo tới ứng dụng trên điện thoại để người dùng mở và xử lý thử thách.
- **Push result delivery:** hệ thống định danh gửi **kết quả xác thực** tới ứng dụng/RP qua callback. Hai luồng có thể xuất hiện cùng nhau nhưng **không đồng nhất**.

Trong hệ thống OIDC CIBA (*Client-Initiated Backchannel Authentication*), các từ `poll`, `ping`, `push` còn mô tả **cách giao kết quả tới client**; không được suy diễn rằng chỉ cần có callback “push” là phương thức MFA trên điện thoại đã đạt chuẩn.

## 4. Vì sao bất đồng bộ làm tăng nguy cơ gắn nhầm?

Một thao tác đồng bộ đơn giản: trình duyệt gửi mật khẩu, máy chủ kiểm tra và trả kết quả ngay trong một yêu cầu. Với push MFA, có thể có **ba cuộc hội thoại độc lập**:

1. **Trình duyệt ↔ verifier:** tạo yêu cầu R1, chờ người dùng hoàn tất.
2. **Verifier ↔ ứng dụng xác thực:** đưa thử thách tới thiết bị, nhận phê duyệt/từ chối.
3. **Verifier ↔ RP/trình duyệt:** trả kết quả hoặc cho client hỏi trạng thái để hoàn tất đúng phiên ban đầu.

Các cuộc hội thoại này **không diễn ra theo cùng một nhịp**. Thông báo có thể bị chậm, có thể tới sau khi người dùng đăng nhập bằng phương thức khác; hai người dùng trên cùng thiết bị chia sẻ có thể có nhiều yêu cầu; hoặc phản hồi có thể đến trong khi trang web đã hủy phiên.

~~~mermaid
sequenceDiagram
    participant A as Tab A
    participant B as Tab B
    participant V as Verifier
    participant D as Thiết bị đã đăng ký
    A->>V: Tạo yêu cầu R1
    B->>V: Tạo yêu cầu R2
    V-->>D: Thông báo R1
    V-->>D: Thông báo R2
    D->>V: Phản hồi hợp lệ cho R2
    Note over V: Chỉ R2 được chuyển trạng thái
    V-->>B: R2 hoàn tất nếu đủ điều kiện
    V-->>A: R1 vẫn chờ / hết hạn
~~~

**Điều không được xảy ra:** verifier nhìn thấy một phản hồi từ điện thoại, rồi ghi `user.mfa_ok=true`, làm cả hai tab A và B đều thành công.

## 5. Tập ràng buộc bắt buộc của một yêu cầu

Mỗi yêu cầu push cần có **bản ghi độc lập**, dùng để đối chiếu phản hồi với đúng đối tượng. Các trường dưới đây là **mô hình khái niệm**, không phải schema chuẩn bắt buộc.

| Trường | Dùng để làm gì? | Kiểm tra bắt buộc |
|---|---|---|
| `request_id` | Định danh duy nhất yêu cầu R1, R2... | Phản hồi phải khớp chính xác yêu cầu đang chờ |
| `account_id` | Tài khoản được xác thực | Không chuyển phê duyệt từ tài khoản A sang B |
| `tenant_id` (nếu có) | Ranh giới tổ chức/khách thuê | Không chấp nhận yêu cầu ở tenant khác |
| `primary_session_ref` | Phiên web/app đã khởi tạo yêu cầu | Không mở phiên khác chỉ vì cùng tài khoản |
| `authenticator_id` | Thiết bị/khóa đã đăng ký được phép trả lời | Không tin phản hồi của thiết bị lạ |
| `purpose` | `login`, `step_up`, `change_payee`... | Không dùng phê duyệt login để duyệt giao dịch |
| `context_digest` | Bản tóm tắt nội dung hành động đã chốt | Nội dung sau phê duyệt phải không đổi |
| `challenge_ref` | Bí mật/thử thách ngắn hạn | Đúng giá trị, chưa dùng, còn hạn |
| `created_at` / `expires_at` | Cửa sổ hợp lệ | Từ chối nếu đã quá hạn |
| `state` / `version` | Quản lý kết quả và tranh chấp đồng thời | Chỉ một chuyển trạng thái hợp lệ |
| `correlation_id` | Liên kết nhật ký giữa các dịch vụ | Đủ truy vết, không lộ bí mật |

**`request_id` không phải vé cấp quyền.** Dù có chuỗi định danh dài và khó đoán, client không được chỉ trình một `request_id` hoặc tự gửi `approved=true` để được cấp phiên. Phản hồi phải được **xác thực là từ authenticator đúng**, và yêu cầu phải còn hiệu lực.

### Bản ghi minh họa

~~~text
request_id: R1
tenant: company-X
account: user-A
primary_session: S1
authenticator: device-K
purpose: change_payee
transaction:
  payee: P1
  amount: 5000000
context_digest: digest_of_approved_snapshot
challenge: short_lived_secret_reference
state: pending
expires_at: time_T
version: 1
~~~

Số tiền và người thụ hưởng ở đây là **giá trị minh họa**, không phải dữ liệu giao dịch thật. Trong triển khai, không nên lộ toàn bộ đối tượng nhạy cảm trên notification; thông tin cho người dùng cần đủ xác nhận **hành động đúng** mà vẫn bảo vệ riêng tư.

## 6. Hai loại ràng buộc: yêu cầu xác thực và giao dịch nghiệp vụ

### 6.1. Request binding – ràng buộc yêu cầu

Mục tiêu là bảo đảm phản hồi từ kênh phụ thuộc **đúng R1** ở kênh chính, không phải R2. Các điều kiện điển hình:

- R1 được tạo bởi phiên S1 của đúng tài khoản/tenant.
- Thử thách R1 được truyền giữa hai kênh qua một luồng có **sự tham gia của người dùng**, theo yêu cầu của phương thức OOB tương ứng.
- Authenticator K xác thực với verifier và trả lời cho **R1**, không chỉ cho tài khoản A.
- Verifier chỉ cập nhật **R1** nếu nó còn pending và chưa hết hạn.
- RP chỉ hoàn tất **S1** khi đã kiểm chứng kết quả dành cho R1.

### 6.2. Transaction binding – ràng buộc nội dung hành động

Mục tiêu là người dùng **đang phê duyệt điều gì**. Nếu yêu cầu là đổi người thụ hưởng từ P1 sang P2, thông tin trọng yếu phải được **cố định** trước khi phát challenge và đối chiếu trước khi thực thi.

~~~text
Giao dịch X:
  - tài khoản/tổ chức được phép thao tác
  - loại hành động: thay người thụ hưởng
  - người thụ hưởng mới: P2
  - các trường trọng yếu khác theo chính sách
  - mã tham chiếu duy nhất của giao dịch
Tạo yêu cầu push R3 gắn với snapshot X.
Nếu dữ liệu giao dịch sau đó đổi thành Y:
  -> phản hồi của R3 KHÔNG được phê duyệt Y.
  -> phải hủy R3 và tạo yêu cầu mới phù hợp.
~~~

**Đừng đánh đồng** ràng buộc request với **chữ ký giao dịch có bảo đảm mật mã**. Hiển thị “Thay người thụ hưởng P2” rồi xác thực một OTP có thể cải thiện sự hiểu biết của người dùng, nhưng **không tự chứng minh** thiết bị đã ký toàn vẹn nội dung giao dịch. Mức bảo đảm tùy giao thức, kênh hiển thị, cơ chế ký và chính sách.

### Ba lỗi ràng buộc thường gặp

| Lỗi | Hậu quả | Khắc phục |
|---|---|---|
| “MFA approved” lưu theo **user** | Một phản hồi mở được nhiều phiên của cùng tài khoản | Lưu/truy xuất theo **request + session** |
| “Lấy request mới nhất” | R2 được duyệt nhưng R1 nhận kết quả | Truy xuất bằng **ID chính xác**, không bằng thứ tự thời gian |
| “Giao dịch sau khi duyệt vẫn sửa được” | Duyệt X nhưng thực thi Y | Chốt nội dung, đối chiếu digest/version trước commit |

## 7. Chứng thực phản hồi: callback chưa phải là phê duyệt hợp lệ

Trong nhiều kiến trúc, dịch vụ phân phối push **chỉ gửi thông báo** để thiết bị mở ứng dụng. Nội dung push có thể không bí mật, bị trễ hoặc đến theo thứ tự khác. Một sự kiện **“delivered”** hay **“opened”** không chứng minh authenticator đã xác thực người dùng.

Verifier chỉ được chấp nhận kết quả khi:

1. **Nguồn phản hồi được xác thực** qua kênh bảo vệ/khóa đã gắn với authenticator; không dựa vào tên thiết bị do client tự khai.
2. **Tài khoản và authenticator** còn hiệu lực, chưa bị thu hồi, đúng chính sách.
3. **Request ID/challenge** khớp yêu cầu đang chờ, đúng mục đích và đúng phiên.
4. **Bằng chứng người dùng tham gia** đáp ứng phương thức OOB/UV đang áp dụng; không đồng nhất click thông báo với việc đã xác thực.
5. **Quyết định** được phân biệt rõ: đồng ý, từ chối, lỗi hoặc không phản hồi.
6. **Hạn dùng, số lần thử, chống replay** được kiểm tra tại verifier.
7. **Trạng thái chuyển nguyên tử**, sau đó mới phát kết quả được phép cho phiên/ứng dụng tương ứng.

Khi dùng **webhook/callback** giữa các dịch vụ, còn phải xác thực **nguồn hệ thống gửi callback**, ràng buộc với yêu cầu và client đã đăng ký, chống replay callback và kiểm tra kết quả đã được ký/thu hồi nếu giao thức yêu cầu.

**Không chấp nhận** endpoint công khai như `/mfa/approve?request_id=R1` làm bằng chứng duy nhất chỉ vì URL “khó đoán”. Đó là một đường xác thực không an toàn.

## 8. OOB push theo NIST: không chỉ bấm “Approve”

NIST SP 800-63B-4 nêu rõ một cơ chế **ngoài băng (out-of-band)** sử dụng kênh chính và kênh thứ cấp. Việc hoàn tất phải có **chuyển bí mật/thử thách ngắn hạn giữa hai kênh**, không chỉ nhìn thấy hai số giống nhau rồi bấm “Yes”.

Đối với mô hình **phê duyệt trên thiết bị phụ**, người dùng phải **chủ động chuyển** một giá trị thử thách từ kênh chính sang authenticator ở kênh phụ (chẳng hạn nhập số trên màn hình máy tính vào ứng dụng xác thực hoặc quét một QR mang thử thách có kiểm soát). Verifier dùng giá trị trả về cùng với danh tính authenticator để ràng buộc đúng giao dịch xác thực.

### Mô hình minh họa

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant W as Phiên web S1
    participant V as Verifier
    participant D as Ứng dụng xác thực
    W->>V: Bắt đầu R1
    V-->>W: Hiển thị thử thách C1
    V-->>D: Push nhắc mở ứng dụng
    U->>D: Nhập C1 từ màn hình S1
    D->>V: Phản hồi có xác thực cho R1 + C1
    V->>V: Kiểm tra K, R1, C1, trạng thái và thời hạn
    V-->>W: Chỉ hoàn tất S1 nếu R1 hợp lệ
~~~

**Push chỉ có Approve/Deny**, hoặc **so số rồi bấm Yes**, không được xem là đáp ứng mô hình OOB hiện hành của NIST. Cách phê duyệt mù dễ dẫn tới **MFA fatigue**: kẻ gian gửi liên tục yêu cầu cho đến khi người dùng bấm chấp nhận để ngừng bị làm phiền.

NIST cũng nhấn mạnh:

- **OOB không mặc nhiên chống phishing**; thử thách vẫn có thể bị người dùng chuyển cho trang giả trong tấn công thời gian thực.
- Xác thực OOB phải hoàn tất trong **không quá 10 phút**; nên đặt thời hạn phù hợp, có thể ngắn hơn.
- Bí mật xác thực phải được chấp nhận **một lần**, có rate limiting khi độ dài cần bảo vệ.
- Verifier gửi push nên **giới hạn tần suất/tổng số thông báo** sau nhiều yêu cầu.
- Kênh phụ phải được bảo vệ và authenticator phải được nhận diện bằng phương thức hợp lệ.

Nguồn: [NIST SP 800-63B-4, mục Out-of-Band Authenticators/Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/).

## 9. Máy trạng thái cho một yêu cầu push

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Tạo R1
    Pending --> Dispatched: Push được lên lịch/gửi
    Dispatched --> Verified: Đã nhận phản hồi hợp lệ
    Dispatched --> Denied: Người dùng từ chối
    Dispatched --> Expired: Quá thời hạn
    Pending --> Cancelled: Hủy phiên
    Dispatched --> Cancelled: Hủy/đăng nhập theo đường khác
    Dispatched --> Blocked: Quá giới hạn/rủi ro
    Verified --> Consumed: Hoàn tất nguyên tử cho đúng phiên
    Consumed --> [*]
    Denied --> [*]
    Expired --> [*]
    Cancelled --> [*]
    Blocked --> [*]
~~~

Trong triển khai, bước **Verified → Consumed** cần được thiết kế như **một quyết định nguyên tử**, không phải hai hành động rời nhau để hai worker cùng đọc “đã xác minh, chưa dùng” và cấp hai phiên.

### Quy tắc chuyển trạng thái

- `pending/dispatched`: yêu cầu đang chờ; **chưa cấp quyền**.
- `consumed`: đã được chấp nhận một lần cho đúng phiên/giao dịch; callback lặp lại không tạo hiệu lực mới.
- `denied`: quyết định từ chối; **không có** chuyển tiếp thành phê duyệt chỉ vì callback muộn.
- `expired`: mọi phản hồi đến sau hạn **bị từ chối**.
- `cancelled`: trình duyệt hủy, người dùng chuyển tài khoản, nội dung thay đổi hoặc hệ thống thay phương thức; phản hồi cũ không được hồi sinh yêu cầu.
- `blocked`: chính sách giới hạn hoặc nghi gian lận; các phản hồi tới yêu cầu này không được tự vượt lệnh chặn.

**Một request kết thúc không được trở lại `pending`**. Muốn xác thực lại, hãy tạo một **request ID mới** với challenge mới và phạm vi rõ ràng.

## 10. Cạnh tranh và phản hồi trùng lặp: phải xử lý nguyên tử

Hãy xét hai node verifier:

~~~text
Thời gian    Verifier A                         Verifier B
---------------------------------------------------------------
t0           Nhận Approved(R1)                 Nhận Approved(R1)
t1           Đọc state(R1)=pending             Đọc state(R1)=pending
t2           Cấp phiên S1                     Cấp thêm phiên / commit giao dịch
t3           Ghi state(R1)=consumed           Ghi state(R1)=consumed
~~~

Nếu trạng thái được quản lý sai, một phản hồi có thể tạo **hai tác động**.

### Mẫu quyết định an toàn (pseudocode không phụ thuộc ngôn ngữ)

~~~text
Khi nhận phản hồi cho R:
  Kiểm tra kênh/nguồn phản hồi và authenticator.
  Lấy bản ghi R theo đúng request_id, tenant và phạm vi được cấp quyền.
  Nếu R không tồn tại hoặc không pending -> từ chối/no-op theo chính sách.
  Nếu hết hạn, sai tài khoản, sai phiên, sai mục đích -> từ chối.
  Kiểm tra challenge, bằng chứng người dùng tham gia và chữ ký/kênh.
  Nếu purpose là giao dịch:
    kiểm tra snapshot/version hiện tại khớp R.context_digest.
  Chuyển R từ pending -> consumed một cách nguyên tử (chỉ một yêu cầu thắng).
  Chỉ khi đã thắng mới cho phép hoàn tất đúng phiên S hoặc hành động X.
  Ghi audit và phát sự kiện kết quả đúng correlation.
~~~

Các lưu ý vận hành:

1. **So sánh và cập nhật có điều kiện** (*compare-and-swap*, transaction hoặc primitive atomic tương đương) phải bao gồm trạng thái, hạn dùng và phiên bản liên quan.
2. **Không dựa vào cache cục bộ duy nhất** của mỗi node để quyết định R đã dùng chưa.
3. **Callback trùng lặp** có thể trả kết quả idempotent trong phạm vi đúng request và client, nhưng không được tạo thêm phiên/hành động.
4. **Lỗi mạng giữa bước tiêu thụ và bước tạo phiên** cần cơ chế phục hồi nhất quán; không tự dùng lại R1 để hoàn tất một lần xác thực khác.
5. **Tác vụ nghiệp vụ phải có tính idempotent riêng** nếu kết quả MFA dẫn tới thao tác có tác động như đổi người thụ hưởng; “một MFA approval” không tự bảo vệ thao tác kinh doanh khỏi chạy lặp.

Với những hành động có trạng thái, kiến trúc nên kiểm soát **tính nguyên tử/tính nhất quán của cả quyết định xác thực và quyết định thực thi**. Không dùng `approved=true` trong message queue như vé cho phép thực hiện vô hạn lần.

## 11. Kết quả đến muộn, sai thứ tự và trạng thái cuối cùng

Độ trễ là đặc điểm bình thường của hệ thống bất đồng bộ. Một phản hồi muộn có thể **đúng** khi người dùng bấm, nhưng **không còn hợp lệ** khi verifier nhận.

| Trường hợp | Kết quả an toàn |
|---|---|
| R1 hết hạn, sau đó điện thoại mới gửi “Approve R1” | Từ chối; không phục hồi R1 |
| Người dùng hủy tab A, R1 bị hủy; phản hồi R1 tới sau | Không mở lại phiên A |
| Tạo R2 sau R1; phản hồi R1 đến sau R2 | Xử lý R1 theo trạng thái **riêng của nó**, không gán sang R2 |
| Người dùng từ chối R1, rồi callback Approved(R1) xuất hiện | Không đảo quyết định terminal trừ quy trình mới được xác thực |
| Phản hồi Approved(R2) trước Approved(R1) | Mỗi phản hồi chỉ xét đúng request và phiên tương ứng |
| Một thông báo push bị gửi/nhận hai lần | Không nhân đôi yêu cầu hoặc phê duyệt |
| Thiết bị trả lời nhưng web đang đổi tài khoản | Không cấp phiên cho tài khoản khác |
| Phiên S1 đổi sang S2 vì làm mới trình duyệt | Không tự chuyển quyền phê duyệt của R1 sang S2 |

**Không dùng thời gian đến của callback làm căn cứ gắn kết quả.** Dùng nhận diện request và quan hệ đã lưu trong trạng thái tin cậy.

## 12. Polling, ping và push kết quả: nhận ở đâu cũng phải kiểm chứng

Có ba mô hình thường gặp ở lớp ứng dụng:

| Mô hình | Cách nhận kết quả | Sai lầm điển hình |
|---|---|---|
| **Polling** | Client hỏi verifier trạng thái R1 theo chu kỳ | Client hỏi cho R2 rồi dùng kết quả mở S1 |
| **Ping/callback** | IdP thông báo “có kết quả”, client lấy kết quả từ kênh xác thực | Tin dữ liệu callback như bằng chứng tự đủ, không kiểm tra source/client |
| **Push result** | IdP gửi kết quả xác thực qua kênh server-to-server | Chấp nhận token/kết quả không ràng buộc đúng request đã phát |

Dù nhận theo cách nào, **backend chịu trách nhiệm** xác minh kết quả cuối cùng từ nguồn tin cậy. JavaScript trên trình duyệt hay ứng dụng di động không nên được phép tự quyết định “MFA thành công” dựa vào sự kiện UI.

### Bài học từ OpenID Connect CIBA

Chuẩn **OIDC Client-Initiated Backchannel Authentication (CIBA)** đưa ra một ví dụ về giao thức bất đồng bộ với:

- `auth_req_id`: định danh yêu cầu xác thực, dùng để đối chiếu phản hồi/kết quả.
- `expires_in`: thời hạn của yêu cầu.
- `interval`: khoảng tối thiểu giữa các lần polling khi áp dụng.
- `poll`, `ping`, `push`: các **chế độ giao kết quả** được đăng ký theo giao thức.
- Client cần **xác thực**, kiểm tra kết quả/claims/token phù hợp và bảo vệ endpoint callback.

Ở chế độ ping/push, chỉ nhận một thông báo tới callback **không có nghĩa** client được bỏ qua việc kiểm tra request và token. CIBA còn có ràng buộc của `auth_req_id` với client và, trong chế độ push, ràng buộc token theo yêu cầu của chuẩn.

Nguồn: [OpenID Connect CIBA Core 1.0](https://openid.net/specs/openid-client-initiated-backchannel-authentication-core-1_0.html).

**Lưu ý:** CIBA là một **giao thức cụ thể**, không phải mô tả bắt buộc của mọi sản phẩm push MFA. Không tự áp tên tham số CIBA cho hệ thống tự xây nếu không triển khai chuẩn này.

## 13. Đổi nội dung giao dịch khi push còn chờ

**Tình huống:** người dùng yêu cầu chuyển tiền cho P1 với số tiền X. Verifier phát R3 và ứng dụng hiển thị P1/X. Trước khi phản hồi đến, phần mềm nghiệp vụ đổi người nhận thành P2 hoặc thay số tiền.

Nếu hệ thống nhận “Approved(R3)” rồi lấy **dữ liệu giao dịch mới nhất** để thực thi, người dùng đã **phê duyệt một thứ nhưng hệ thống làm thứ khác**.

### Kiểm soát bắt buộc

- **Đóng băng snapshot** của dữ liệu trọng yếu trước khi phát yêu cầu.
- Ràng buộc R3 với **định danh giao dịch, version và digest nội dung** tại thời điểm người dùng xác nhận.
- Hiển thị thông tin đủ rõ trên kênh được bảo vệ để người dùng nhận diện hành động; tránh thông báo mơ hồ như “Approve request”.
- Khi kết quả tới, kiểm tra **snapshot còn trùng với hành động sẽ commit**.
- Nếu nội dung đổi, **hủy R3**, tạo yêu cầu mới cho nội dung mới sau khi người dùng xem lại.
- Thực thi hành động **một lần** theo định danh giao dịch; không để callback lặp lại gây nhân đôi thay đổi.

### Ràng buộc không phải phép màu chống gian lận

Ngay cả khi R3 khớp snapshot, người dùng vẫn có thể bị lừa duyệt **trên giao diện hợp pháp**. Với chuyển tiền, thay quyền quản trị hoặc đổi thông tin phục hồi, có thể cần **step-up mạnh hơn, xác minh nội dung và các biện pháp chống gian lận**. Một push được ràng buộc đúng không tự biến thành chữ ký số giao dịch có bảo đảm cao.

## 14. Kiểm soát thiết bị: phản hồi từ đúng authenticator nào?

Giả sử tài khoản A đã đăng ký hai thiết bị: **K1** và **K2**. Nếu R4 được chỉ định gửi tới K1, phản hồi của K2 **không được tự gán cho R4** trừ khi chính sách cho phép một tập authenticator hợp lệ được ghi rõ tại lúc tạo yêu cầu.

Quy tắc thiết kế:

1. Kiểm tra **credential/khóa hoặc kênh xác thực** đã gắn với thiết bị hợp lệ, không chỉ `device_name` hay số điện thoại hiển thị.
2. Lưu **danh sách authenticator được phép** cho R4, hoặc ràng buộc với một authenticator cụ thể, theo chính sách.
3. Nếu K1 bị thu hồi trong lúc R4 còn chờ, phản hồi của K1 đến sau phải **bị từ chối**.
4. Nếu người dùng chủ động chọn chuyển sang K2, hệ thống cần **hủy hoặc điều chỉnh yêu cầu qua luồng được kiểm soát**, thường tạo request/challenge mới; không âm thầm tin mọi phản hồi của cùng account.
5. Bảo vệ **enrollment, thay thiết bị, và recovery**, vì kẻ gian có thể thêm một K3 trái phép rồi tự duyệt.
6. Nếu đồng bộ một credential trên nhiều thiết bị, cần hiểu **mức nhận diện thiết bị thực sự có được**; không suy luận mỗi credential luôn tương ứng một máy vật lý.

**Sự kiện “push đã được gửi tới K1” không đồng nghĩa K1 đã tạo một phản hồi được xác thực.** Transport và cryptographic identity là hai lớp khác nhau.

## 15. MFA fatigue, replay và phản hồi giả

### MFA fatigue (push bombing)

Kẻ gian liên tục khởi tạo yêu cầu để điện thoại nạn nhân rung/hiện thông báo. Nạn nhân có thể bấm nhầm hoặc bấm vì quá phiền.

**Giảm rủi ro:** giới hạn số push theo tài khoản/thiết bị và thời gian, yêu cầu người dùng **chủ động chuyển thử thách** trong OOB tương ứng, trình bày ngữ cảnh rõ, cho phép **báo “Không phải tôi”**, cảnh báo khi có chuỗi yêu cầu lạ.

### Replay

Một phản hồi hợp lệ cho R5 bị gửi lại nhiều lần, hoặc được chuyển vào một yêu cầu R6 khác.

**Giảm rủi ro:** R5 chỉ được tiêu thụ một lần; phản hồi R5 không có hiệu lực với R6; callback có cơ chế chống replay và kiểm tra trạng thái tại máy chủ.

### Phản hồi giả mạo

Một nguồn bên ngoài gọi API callback và gửi `approved=true` với `request_id` được đoán hoặc thu được.

**Giảm rủi ro:** xác thực nguồn, kênh bảo vệ, kiểm tra chữ ký/credential và toàn bộ binding; không tin bất kỳ field “Approve” nào chỉ vì nó nằm trong body đúng cú pháp.

### Phishing relay

Kẻ gian tạo một phiên tại dịch vụ thật, dẫn nạn nhân đến trang giả và yêu cầu họ chuyển thử thách để hoàn tất phiên của kẻ gian.

**Giảm rủi ro:** OOB có request binding vẫn **không tự chống phishing**. Với tài khoản giá trị cao, cân nhắc **FIDO2/WebAuthn** có ràng buộc với verifier/origin, quản lý phiên và bảo vệ recovery.

## 16. Ba kịch bản thực tế cần ghi nhớ

### Kịch bản A — Hai tab đăng nhập, R2 duyệt trước R1

**Bối cảnh:** người dùng mở tab A và B, cùng đăng nhập tài khoản X. Push R1 và R2 tới điện thoại. Người dùng nhập thử thách của R2, rồi tab A kiểm tra trạng thái.

**Hệ thống đúng:**

- R2 có `request_id`, challenge và `primary_session_ref` riêng.
- Verifier xác minh phản hồi đúng R2, chỉ chuyển trạng thái R2.
- Tab B được phép hoàn tất theo R2 nếu các điều kiện khác đạt.
- Tab A vẫn `pending` hoặc hết hạn; **không dùng kết quả R2**.

**Lỗi cần bắt:** một biến `mfa_ok` đặt ở cấp tài khoản làm cả hai tab thành công.

### Kịch bản B — Push trả lời sau khi giao dịch đã đổi

**Bối cảnh:** một yêu cầu đổi người thụ hưởng P1 đang chờ. Trước khi người dùng phê duyệt, hồ sơ giao dịch bị sửa thành P2.

**Hệ thống đúng:** kết quả R3 được đối chiếu với **snapshot P1**. Vì hành động hiện tại là P2, R3 **không được dùng**; giao dịch cần yêu cầu xác thực khác với nội dung mới.

**Lỗi cần bắt:** xử lý callback bằng câu lệnh “lấy giao dịch mới nhất của người dùng rồi thực thi”.

### Kịch bản C — Người dùng đã hủy nhưng điện thoại còn thông báo cũ

**Bối cảnh:** user hủy một giao dịch, đóng trình duyệt hoặc hoàn tất bằng authenticator khác. Vài phút sau, notification cũ được mở.

**Hệ thống đúng:** yêu cầu cũ ở trạng thái `cancelled` hoặc `expired`; phản hồi muộn **không phục hồi** giao dịch hay phiên. Ứng dụng xác thực cũng nên hiển thị thông báo đã hết hiệu lực.

**Lỗi cần bắt:** chỉ cần bấm Approve trên thiết bị là hệ thống cấp phiên, bất chấp phiên web đã kết thúc.

## 17. Tình huống bổ sung: hệ thống nhiều máy chủ và nhiều tenant

Một ứng dụng phục vụ nhiều tổ chức có thể có cùng tên tài khoản `admin` ở tenant A và tenant B. Nếu `request_id` hoặc liên kết phản hồi được tìm kiếm **không đủ phạm vi**, hệ thống có thể gắn phê duyệt từ một tenant sang tenant khác.

Tương tự, khi triển khai đa vùng, node nhận phản hồi có thể chưa nhìn thấy lệnh **hủy yêu cầu** được ghi ở node khác do độ trễ nhất quán.

Biện pháp:

- Ràng buộc request với **tenant/client, account, authenticator, phiên, mục đích và giao dịch**, không chỉ username.
- Sử dụng định danh yêu cầu duy nhất và lưu trữ/truy vấn trạng thái có **độ nhất quán phù hợp**.
- Những bước có hậu quả cấp quyền phải dùng **điều kiện chuyển trạng thái nguyên tử**, không quyết định dựa trên cache cũ.
- Khi hệ thống không xác minh được trạng thái mới nhất vì lỗi mạng/kho dữ liệu, **không tự coi kết quả là thành công**; cần cơ chế retry/phục hồi có kiểm soát.
- Kiểm soát cấu hình các endpoint callback, khóa xác thực kênh và các bên được phép giao kết quả.

Đây là kiểm soát **đúng phạm vi tin cậy**, không phải yêu cầu mọi hệ thống phải có kiến trúc đa vùng. Dù chỉ một server, mô hình ràng buộc vẫn cần chính xác.

## 18. Nhật ký và giám sát: ghi đủ để phân biệt “đúng push, sai giao dịch”

| Sự kiện | Dữ liệu kiểm toán phù hợp | Tránh ghi |
|---|---|---|
| Tạo yêu cầu | Request ID, account/tenant ID được bảo vệ, phiên, purpose, mốc thời gian | Challenge bí mật dưới dạng rõ |
| Lên lịch/gửi push | Request ID, authenticator reference, kênh, trạng thái gửi | Nội dung nhạy cảm quá mức trong push payload |
| Nhận phản hồi | Request ID, nguồn/credential đã xác thực, quyết định, timestamp | Khóa riêng, mã xác thực, token phiên |
| Không khớp ràng buộc | Request ID và loại sai lệch (session/device/tenant/context) | Toàn bộ dữ liệu giao dịch hoặc thông tin bí mật |
| Từ chối/hết hạn/hủy | Trạng thái trước/sau, lý do tổng quát | Chi tiết giúp dò mã hoặc nhận diện nạn nhân |
| Hoàn tất nguyên tử | Request ID, event ID, trạng thái consumed, kết quả thuộc phiên nào | Raw access/refresh token |
| Thực thi giao dịch | Transaction ID/version, trạng thái và kết quả | Dữ liệu nhạy cảm không cần cho điều tra |
| Người dùng báo không phải mình | Reference, hành động hạn chế, người xử lý | Nội dung cá nhân không được phép thu thập |

### Những chỉ số có ích

- **Tỷ lệ phản hồi đến sau khi yêu cầu hết hạn**: cho biết độ trễ và UX.
- **Số callback trùng hoặc ngoài thứ tự**: phản ánh tính chất hệ thống và khả năng xử lý idempotent.
- **Số lần mismatch** giữa request, session, authenticator, tenant hoặc transaction digest.
- **Số yêu cầu push theo tài khoản trong cửa sổ thời gian**: cảnh báo MFA fatigue.
- **Tỷ lệ người dùng từ chối hoặc báo “Không phải tôi”**: tín hiệu điều tra, không tự kết luận gian lận.
- **Số yêu cầu hoàn tất nhiều lần**: phải bằng **0** đối với cùng một challenge/approval.
- **Độ trễ thu hồi** sau khi authenticator, phiên hoặc giao dịch bị hủy.

Sự kiện log cũng là dữ liệu nhạy cảm. Cần chính sách truy cập, lưu giữ, chuẩn hóa thời gian và bảo vệ chống sửa/xóa trái phép.

## 19. Bộ kiểm thử nghiệm thu (negative tests)

Chỉ thực hiện trên tài khoản thử nghiệm và hệ thống được cấp phép. Không gửi push quấy rối hoặc thử giả mạo tài khoản thật.

| Ca kiểm thử | Kết quả phải đạt |
|---|---|
| Phản hồi hợp lệ cho R1 trong phiên S1 | Chỉ S1 được hoàn tất theo đúng policy |
| Phản hồi R1 gửi đến nơi đang chờ R2 | **Từ chối**, không hoàn tất R2 |
| Tài khoản giống nhau, hai tab R1/R2 song song | Phê duyệt nào thuộc request đó |
| Phản hồi từ authenticator K2 khi R1 chỉ chấp nhận K1 | Từ chối |
| K1 bị thu hồi trước lúc phản hồi | Từ chối dù request từng được phát hợp lệ |
| Phản hồi hợp lệ nhưng sai tenant/client | Từ chối |
| Trình duyệt tự gửi `approved=true` | Không cấp quyền |
| Push provider báo “delivered” nhưng không có phản hồi xác thực | Vẫn pending |
| Request đã expired | Từ chối mọi phản hồi muộn |
| Request đã cancelled | Không được hồi sinh |
| User đã denied | Callback approved đến sau không đảo quyết định |
| Lặp lại cùng callback Approved(R1) | Không cấp thêm phiên/giao dịch |
| Hai verifier đồng thời nhận Approved(R1) | **Tối đa một** đường hoàn tất thành công |
| R1 đang chờ nhưng người dùng đổi tài khoản đăng nhập | Không cấp phiên cho tài khoản khác |
| Giao dịch X bị sửa thành Y trước phản hồi | Không thực thi Y bằng phê duyệt X |
| Thay authenticator trong lúc R1 pending | Thiết bị cũ không còn được chấp nhận nếu đã thu hồi |
| Gửi quá nhiều push | Bị giới hạn/cảnh báo theo policy |
| Thử thách OOB đúng nhưng không có xác thực kênh/thiết bị | Từ chối |
| Không có secret transfer, chỉ nút Yes trong luồng đòi OOB NIST | Không được coi là hoàn thành yêu cầu OOB tương ứng |
| Tác vụ nghiệp vụ nhận kết quả xử lý hai lần | Không thực thi giao dịch hai lần |
| Lỗi kết nối kho trạng thái lúc xác thực | Không giả định thành công nếu chưa kiểm tra được |
| Log request/callback | Không lộ challenge, OTP, khóa hoặc token |

**Tiêu chí nghiệm thu trung tâm:** không có phản hồi push nào hoàn tất **sai phiên hoặc sai giao dịch**, kể cả khi có nhiều yêu cầu đồng thời, callback trễ, mất mạng, trùng thông điệp hay sự cố đa node.

## 20. Checklist thiết kế trước khi đưa vào vận hành

- [ ] Mỗi yêu cầu có `request_id` riêng, được lưu ở backend cùng tài khoản, tenant, phiên và mục đích.
- [ ] Authenticator được nhận diện và xác thực bằng cơ chế đáng tin; không chỉ theo tên thiết bị hoặc push token.
- [ ] Phản hồi chứng minh đúng **challenge/request**, không chỉ “người này đã Approve”.
- [ ] OOB theo NIST có chuyển secret giữa hai kênh; không dựa vào approve-only.
- [ ] Yêu cầu đăng nhập và yêu cầu giao dịch là **hai mục đích khác nhau**.
- [ ] Nội dung giao dịch được chốt và đối chiếu trước khi thực thi.
- [ ] Trạng thái request chỉ chuyển một lần bằng thao tác atomic, có thời hạn và chính sách hủy.
- [ ] Phản hồi trễ/trùng/sai thứ tự không làm đổi kết quả của request khác.
- [ ] Polling/callback được xác thực và ràng buộc với client/request.
- [ ] Không cấp phiên chỉ vì có notification `delivered` hoặc client tự khai kết quả.
- [ ] Hạn chế push bombing và phát hiện các hành vi bất thường.
- [ ] Có đường báo “Không phải tôi”, khóa/yêu cầu xác thực lại và xử lý sự cố.
- [ ] Việc thay thiết bị/factor được quản lý riêng, không tự tin mọi endpoint cùng account.
- [ ] Phiên, token và API credential được xử lý theo sự cố, không chỉ trạng thái push.
- [ ] Có kiểm thử đồng thời/đa node, callback trùng, hủy, timeout và transaction mismatch.
- [ ] Log đủ tương quan điều tra nhưng không chứa bí mật xác thực.

## 21. Bài tập tình huống

### Bài 1 — Cùng tài khoản, hai phiên

Một người có S1 ở máy tính và S2 trên điện thoại khác. Cùng một lúc R1 và R2 được phát. Kẻ gian có thể gửi lại một callback hợp lệ cho R2.

**Yêu cầu:** ghi đủ dữ liệu verifier phải kiểm tra để callback R2 không hoàn tất S1. Vì sao lưu `mfa_ok=true` ở user profile là sai?

### Bài 2 — Rút ngắn thời gian bằng “latest request”

Một đội phát triển đề xuất lưu mỗi tài khoản một request ID mới nhất, khi có phản hồi thì dùng request ID đó.

**Yêu cầu:** chỉ ra lỗi khi R1 đến muộn sau R2 và đề xuất cách dùng trạng thái/request ID riêng.

### Bài 3 — Giao dịch đổi người thụ hưởng

R3 yêu cầu phê duyệt đổi người nhận thành P1. Trong thời gian chờ, nội dung được sửa thành P2.

**Yêu cầu:** phân biệt request binding và transaction binding; thiết kế cách ngăn R3 được dùng cho P2.

### Bài 4 — Hai callback cùng lúc

Hai worker nhận Approved(R4) ở cùng thời điểm và cùng thấy trạng thái pending.

**Yêu cầu:** mô tả cơ chế chuyển trạng thái atomic, cách xử lý idempotency và tiêu chí kiểm thử chứng minh không có hai lần cấp quyền.

### Bài 5 — Push bombing và sự tham gia của người dùng

Tài khoản A nhận nhiều push lúc nửa đêm. Giao diện chỉ có Approve/Deny.

**Yêu cầu:** đề xuất giới hạn thông báo, phương thức chuyển thử thách từ primary sang secondary, báo cáo “Không phải tôi”, và giải thích vì sao cách này vẫn chưa tự trở thành phishing-resistant.

### Bài 6 — Kết quả đến sau khi hủy phiên

R5 thuộc tab đã đóng; callback đến khi trang mới R6 đang chờ.

**Yêu cầu:** xác định trạng thái nào phải từ chối R5 và vì sao không nên lấy callback này để hoàn tất R6.

### Bài 7 — Callback từ hệ thống liên kết

IdP gửi callback vào RP. RP nhận được `auth_req_id` và kết quả có token.

**Yêu cầu:** xác định nghĩa vụ xác thực nguồn, đối chiếu request đã phát, tenant/client, token/claim và thời hạn. Vì sao không thể chỉ tin HTTP 200 và `auth_req_id` đúng định dạng?

## 22. Câu hỏi ôn tập ngắn

1. Phản hồi push bất đồng bộ tạo nguy cơ gì khác một lần xác thực đồng bộ?
2. Vì sao “đã gửi push” không đồng nghĩa “MFA thành công”?
3. Tại sao không nên lưu trạng thái phê duyệt chỉ theo account ID?
4. `request_id` và `primary_session_ref` có vai trò khác nhau thế nào?
5. Vì sao cùng tài khoản nhưng hai request không được chia sẻ kết quả?
6. Khi nào cần gắn cả `tenant_id` vào yêu cầu?
7. Một phản hồi đúng từ K2 có hợp lệ nếu R1 chỉ chấp nhận K1 không?
8. Hành động kinh doanh thay đổi sau khi phát push phải xử lý ra sao?
9. Tại sao dùng “latest request” dễ tạo lỗi sai thứ tự?
10. Tác dụng của `context_digest` đối với giao dịch nhạy cảm?
11. Tại sao callback đã dùng rồi không được làm thêm tác động?
12. Phải làm gì với phản hồi đến sau khi request expired/cancelled?
13. Vì sao push provider không phải verifier?
14. NIST yêu cầu điều gì thay cho việc chỉ bấm Approve trên kênh ngoài băng?
15. Request binding có tự làm OOB chống phishing không?
16. CIBA dùng `poll/ping/push` để mô tả điều gì?
17. Vì sao phải bảo vệ endpoint callback và kiểm tra nguồn?
18. Vì sao không thể chỉ sửa biến `approved` ở client rồi cấp phiên?
19. Một phản hồi hợp lệ có tự phê duyệt mọi giao dịch tiếp theo không?
20. Tiêu chí cốt lõi của kiểm thử đồng thời là gì?

**Đáp án gợi ý:** (1) kết quả trễ/trùng/sai thứ tự; (2) chỉ là vận chuyển; (3) không phân biệt phiên; (4) định danh yêu cầu so với phiên khởi tạo; (5) mỗi request có thử thách và trạng thái riêng; (6) khi có nhiều tổ chức/phạm vi tin cậy; (7) không, trừ khi chính sách ban đầu chấp nhận K2; (8) hủy/đòi xác thực mới; (9) callback cũ có thể đến sau request mới; (10) ràng buộc snapshot nội dung; (11) chống replay/idempotency; (12) từ chối; (13) không tự xác minh authenticator; (14) chủ động chuyển secret/challenge giữa hai kênh; (15) không; (16) cách giao kết quả backchannel; (17) chống giả callback và sai client; (18) client không có quyền quyết định kết quả xác thực; (19) không; (20) một approval không thể làm thành công hai phiên hoặc hai hành động.

## 23. Tổng kết

Push MFA bất đồng bộ cần được thiết kế như một **giao dịch xác thực có định danh và vòng đời riêng**, không phải một sự kiện “người dùng đã bấm đồng ý”.

- **Đúng nguồn:** phản hồi đến từ authenticator đã gắn và kênh được xác thực.
- **Đúng đối tượng:** account, tenant, request và phiên khởi tạo khớp.
- **Đúng việc:** mục đích và snapshot giao dịch không thay đổi.
- **Đúng thời điểm:** yêu cầu còn pending, chưa hết hạn, chưa hủy, chưa dùng.
- **Đúng số lần:** cập nhật trạng thái nguyên tử và xử lý callback lặp lại mà không nhân đôi phiên/hành động.
- **Đúng mức bảo đảm:** OOB có chuyển thử thách và chống duyệt mù; với tài nguyên nhạy cảm, cần thêm khả năng chống phishing, bảo vệ phiên và recovery.

**Bài kiểm tra thực chất:** Khi R2 được duyệt, **chỉ R2** có thể tiến triển. Không tab khác, tài khoản khác, giao dịch đã sửa, callback tới muộn hay thiết bị đã bị thu hồi nào được **hưởng ké** phê duyệt đó.

## Tài liệu tham khảo

- [NIST SP 800-63B-4 – Out-of-Band Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): hai kênh, chuyển thử thách, giới hạn thời gian, rate limiting, chống replay và chống MFA fatigue.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): push fatigue, xác thực phức hợp, phương thức bảo vệ và rủi ro phishing relay.
- [OpenID Connect CIBA Core 1.0](https://openid.net/specs/openid-client-initiated-backchannel-authentication-core-1_0.html): `auth_req_id`, xác thực backchannel, `poll/ping/push`, ràng buộc kết quả và giới hạn polling.
- [OWASP – Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): ràng buộc nội dung giao dịch, hiển thị chi tiết cho người dùng và ngăn thao tác bị thay đổi sau xác thực.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): phiên, cookie, chấm dứt phiên và phòng ngừa session hijack.
