# MFA fatigue, đối chiếu số và ngữ cảnh yêu cầu phê duyệt

## 1. Một lần nhấn Approve nhầm có thể làm mất tác dụng của MFA

Một nhân viên nhận liên tục thông báo trên điện thoại: *Có yêu cầu đăng nhập. Approve hay Deny?* Người này không hề đăng nhập, nhưng thông báo cứ xuất hiện cả lúc họ đang làm việc và nửa đêm. Sau nhiều lần từ chối, họ nhấn **Approve** để ngừng bị làm phiền. Tài khoản có MFA vẫn có thể bị chiếm.

Đó là **MFA fatigue** (*mệt mỏi vì yêu cầu MFA*), còn gọi là **push bombing** hoặc **push notification spam**. Kẻ tấn công cố tình tạo nhiều yêu cầu xác thực phụ cho đến khi người dùng chấp thuận nhầm, tưởng đó là yêu cầu hợp lệ hoặc làm theo lời một người giả mạo nhân viên hỗ trợ.

Trong chương **Xác thực qua kênh liên lạc**, bài này giải thích ba lớp phòng vệ liên quan trực tiếp:

1. **Chống MFA fatigue:** giới hạn và phát hiện việc gửi yêu cầu push bất thường, không để một kẻ tấn công quấy rối vô hạn.
2. **Đối chiếu số (number matching):** buộc người dùng chủ động chuyển một số/thử thách từ phiên đăng nhập sang ứng dụng xác thực, thay vì nhấn Approve mù quáng.
3. **Ngữ cảnh yêu cầu phê duyệt:** hiển thị rõ tài khoản, dịch vụ, thao tác, thiết bị và thông tin phiên để người dùng biết *mình có khởi tạo yêu cầu này hay không*.

Đích đến không chỉ là giảm số thông báo. Hệ thống phải bảo đảm **yêu cầu được chấp thuận có liên hệ với hành động do chính người dùng khởi tạo**, đồng thời không nhầm các biện pháp giảm rủi ro với **MFA chống phishing** theo chuẩn mật mã.

**Phạm vi:** Bài học áp dụng cho bảo mật xác thực nói chung, không phụ thuộc ngôn ngữ lập trình, ứng dụng hay một nhà cung cấp MFA cụ thể.

## 2. Push MFA hoạt động thế nào?

Trong mô hình phổ biến, sau khi người dùng nhập mật khẩu hoặc hoàn thành bước đăng nhập ban đầu, **verifier/nhà cung cấp danh tính (IdP)** gửi một thông báo đến ứng dụng xác thực đã đăng ký. Ứng dụng liên hệ với verifier qua kênh được bảo vệ để gửi quyết định. Hai thiết bị có thể là máy tính và điện thoại, hoặc cả hai kênh có thể nằm trên một điện thoại tùy thiết kế.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt/phiên đăng nhập
    participant V as Verifier/IdP
    participant A as Ứng dụng xác thực
    U->>B: Khởi tạo đăng nhập
    B->>V: Yêu cầu xác thực
    V-->>A: Gửi thông báo xác minh
    A-->>U: Hiển thị yêu cầu và ngữ cảnh
    U->>A: Kiểm tra rồi chấp thuận/từ chối
    A->>V: Phản hồi qua kênh đã xác thực
    V-->>B: Hoàn thành hoặc từ chối phiên
```

**Kênh thứ hai (out-of-band)** phải được gắn với đúng authenticator và được bảo vệ; một thông báo hiển thị trên điện thoại không tự chứng minh người đang dùng trình duyệt chính là chủ tài khoản. Nếu ứng dụng chỉ gửi nút **Approve/Deny** không yêu cầu người dùng chứng minh liên hệ với phiên đăng nhập, cơ chế dễ bị phê duyệt vô thức.

| Thành phần | Điều hệ thống cần biết | Điều không được mặc nhiên suy ra |
|---|---|---|
| Phiên đăng nhập | Tài khoản, dịch vụ, thử thách, thời gian phát sinh | Người sở hữu tài khoản đang trực tiếp yêu cầu |
| Thiết bị nhận push | Authenticator đã đăng ký, kênh xác thực thiết bị | Thiết bị không bị mất hoặc bị điều khiển |
| Thao tác Approve | Người trên thiết bị đã xác nhận một yêu cầu | Người đó đã kiểm tra đúng phiên và đúng mục đích |
| Ngữ cảnh vị trí/IP | Một số dấu hiệu nhận biết nguồn yêu cầu | Vị trí chính xác hoặc bằng chứng nhận dạng tuyệt đối |

## 3. Kẻ tấn công tạo MFA fatigue như thế nào?

Một chuỗi thường gặp là:

1. Kẻ tấn công biết hoặc đoán được **tên tài khoản và mật khẩu**, ví dụ từ dữ liệu bị lộ hoặc phishing. Trong nhiều triển khai, điều này đủ để kích hoạt bước MFA; điều kiện cụ thể tùy hệ thống.
2. Verifier gửi yêu cầu push đến thiết bị người dùng thực.
3. Người dùng từ chối hoặc không phản hồi, nhưng kẻ tấn công lặp lại quá trình, có thể qua nhiều phiên đăng nhập.
4. Thông báo dồn dập khiến người dùng mệt mỏi, bối rối hoặc nhấn chấp thuận nhầm.
5. Một người giả danh helpdesk có thể gọi điện, nhắn tin yêu cầu *nhấn Approve để xác nhận hệ thống đã sửa lỗi*.
6. Nếu người dùng chấp thuận, verifier có thể hoàn tất phiên đăng nhập **do kẻ tấn công khởi tạo**.

```mermaid
flowchart TD
    A[Kẻ tấn công có điều kiện kích hoạt MFA] --> B[Khởi tạo nhiều lần đăng nhập]
    B --> C[Verifier gửi nhiều push tới người dùng]
    C --> D{Người dùng xử lý thế nào?}
    D -->|Từ chối/báo cáo| E[Không cấp quyền và phát tín hiệu cảnh báo]
    D -->|Chấp thuận nhầm| F[Phiên của kẻ tấn công có thể được mở]
    D -->|Bị giả mạo hỗ trợ thuyết phục| F
    E --> G[Giới hạn, giám sát và xử lý tài khoản]
```

Không phải mọi thông báo liên tiếp đều là tấn công: có thể có lỗi mạng, người dùng đăng nhập nhiều thiết bị hoặc ứng dụng tự yêu cầu xác thực lại. **Tần suất bất thường là tín hiệu để xác minh**, không phải căn cứ duy nhất khẳng định người dùng bị xâm nhập. Tuy nhiên, một push **không do người dùng khởi tạo** phải được coi là đáng ngờ dù chỉ xuất hiện một lần.

### 3.1. Vì sao chỉ huấn luyện người dùng là chưa đủ?

Người dùng có thể mất tập trung, đang ngủ hoặc bị lừa bằng thông báo giả mạo hỗ trợ. Nếu hệ thống cho phép gửi hàng trăm push liên tiếp, nó đã đặt gánh nặng phòng thủ quá lớn lên người dùng. Cần kết hợp **kiểm soát ở verifier, phương thức xác thực mạnh hơn và hướng dẫn dễ hiểu**.

## 4. Đối chiếu số: từ nhấn mù sang hành động có chủ đích

**Number matching** là một dạng xác minh trong đó phiên đăng nhập trên kênh chính hiển thị một số/thử thách, còn ứng dụng xác thực yêu cầu người dùng **nhập hoặc chuyển thông tin đó sang kênh phụ** trước khi chấp thuận.

Ví dụ **chỉ để minh họa luồng, không phải mã xác thực có hiệu lực**:

```text
MÀN HÌNH ĐĂNG NHẬP (kênh chính)
  Dịch vụ: Cổng công việc
  Số cần nhập trong ứng dụng xác thực: [bí mật thử thách mới]

ỨNG DỤNG XÁC THỰC (kênh phụ)
  Có yêu cầu đăng nhập Cổng công việc
  Nhập số hiển thị trên màn hình bạn vừa dùng để đăng nhập: [      ]
  [Xác nhận]     [Tôi không yêu cầu]
```

Nếu người dùng chỉ nhận thông báo bất ngờ trên điện thoại mà **không có phiên đăng nhập đang mở do chính họ khởi tạo**, họ không có số tương ứng để nhập và không nên xác nhận. Cơ chế này loại bỏ kiểu *vô tình chạm Approve* phổ biến của push đơn giản.

### 4.1. Phải chuyển thử thách, không chỉ so hai số rồi bấm Approve

Theo **NIST SP 800-63B-4 (2025)**, phương thức out-of-band dựa trên phê duyệt phải yêu cầu người dùng **chuyển một bí mật ngẫu nhiên từ kênh chính sang kênh phụ**, rồi ứng dụng gửi lại cho verifier. Việc **chỉ hiển thị cùng một số trên hai màn hình và hỏi có giống nhau không** không còn được NIST chấp nhận cho mô hình này, vì người dùng có thể bấm xác nhận mà không thực sự kiểm tra.

NIST cũng yêu cầu bí mật out-of-band được sinh ngẫu nhiên với **ít nhất sáu chữ số thập phân hoặc độ mạnh tương đương**, không được chấp nhận lại sau khi dùng, và lượt xác thực phải kết thúc trong **không quá mười phút**. Đây là các yêu cầu của mô hình cụ thể trong chuẩn; một tính năng nhà cung cấp gọi là *number matching* — kể cả màn hình chỉ yêu cầu nhập số ngắn — **không tự chứng minh toàn bộ giải pháp đáp ứng NIST AAL2**. Phải kiểm tra giao thức, bằng chứng và yêu cầu áp dụng của hệ thống.

| Giao diện | Thao tác người dùng | Nhận định |
|---|---|---|
| Push có **Approve/Deny** đơn thuần | Có thể nhấn không cần nhìn màn hình đăng nhập | Dễ bị push bombing; thiếu gắn kết chủ động |
| Hiển thị hai số rồi hỏi **Có khớp không?** | Chỉ cần bấm Có | Vẫn có nguy cơ xác nhận vô thức; không đáp ứng cách chuyển bí mật nêu trong NIST 2025 |
| Màn hình đăng nhập hiện số; ứng dụng bắt **nhập/chuyển số đó** | Phải có thông tin từ phiên chính | Giảm phê duyệt mù; cần kiểm chứng các yêu cầu bảo mật khác |
| WebAuthn/FIDO2 với ràng buộc verifier | Authenticator ký thử thách cho đúng dịch vụ | Một hướng **phishing-resistant** khi triển khai đúng, khác về bản chất với push nhập số |

### 4.2. Ngay cả number matching cũng có thể bị lừa

Kẻ tấn công điều khiển trang giả có thể tạo một phiên đăng nhập tại dịch vụ thật, nhìn thấy số mà verifier hiển thị, rồi **đọc số đó cho nạn nhân** hoặc yêu cầu nạn nhân nhập nó vào ứng dụng. Người dùng bị lừa tham gia vào phiên của kẻ tấn công; việc nhập đúng số chỉ chứng minh họ có thông tin về thử thách, không bảo đảm họ đang truy cập **đúng website**.

Vì vậy, **number matching là biện pháp giảm MFA fatigue, không phải phishing-resistant MFA**. Đối với các nhóm rủi ro cao, nên ưu tiên phương thức mật mã ràng buộc với dịch vụ, như **WebAuthn/FIDO2**, cùng các biện pháp bảo vệ phiên và khôi phục tài khoản.

## 5. Ngữ cảnh phê duyệt: người dùng cần biết mình đang cho phép điều gì

Một yêu cầu push có ích hơn khi hiển thị **thông tin đủ để người dùng đối chiếu với hành động họ vừa làm**:

| Ngữ cảnh | Giá trị với người dùng | Giới hạn cần biết |
|---|---|---|
| **Dịch vụ/ứng dụng** | Nhận biết cổng công việc, hệ thống thanh toán hay dịch vụ khác | Tên phải đến từ nguồn tin cậy, không tùy ý cho caller tự nhập để giả mạo |
| **Tài khoản** | Phân biệt nhiều tài khoản trên cùng điện thoại | Không hiển thị thông tin nhạy cảm quá mức trên màn hình khóa |
| **Loại hành động** | Đăng nhập, thêm authenticator, khôi phục, yêu cầu nâng quyền | Không gộp các thao tác có tác động khác nhau vào một nhãn chung |
| **Thời gian** | Đối chiếu với thao tác vừa thực hiện | Hiển thị thời gian đúng múi giờ và tránh hiểu nhầm khi có độ trễ |
| **Thiết bị/trình duyệt** | Nhận ra nền tảng đăng nhập bất thường | User-agent và tên thiết bị có thể không tin cậy hoặc bị giả |
| **Vị trí gần đúng/IP** | Có thêm tín hiệu khi phiên từ khu vực lạ | VPN, proxy, mạng di động và cơ sở dữ liệu IP làm vị trí sai lệch |
| **Thử thách đối chiếu** | Gắn xác nhận với phiên mà người dùng chủ động mở | Cần chuyển số đúng cách và xác minh phía verifier |

Ví dụ thông báo dễ hiểu:

> **Yêu cầu đăng nhập** vào *Cổng nhân sự*, tài khoản ***@example.invalid*. Thời điểm 09:15, trình duyệt trên máy tính, vị trí ước lượng tại thành phố X. **Chỉ nhập số nếu chính bạn đang đăng nhập.** Nếu không phải bạn, chọn **Tôi không yêu cầu**.

Các dữ liệu trên là ví dụ hư cấu. Không in địa chỉ email đầy đủ, IP chính xác hay dữ liệu hoạt động nhạy cảm vào thông báo xuất hiện trên **màn hình khóa** nếu có người khác có thể nhìn thấy.

### 5.1. Vị trí lạ là dấu hiệu, không phải bằng chứng tuyệt đối

Định vị từ IP có thể hiển thị quốc gia hoặc thành phố khác do **VPN công ty, mạng di động, proxy, mạng CDN hoặc cơ sở dữ liệu vị trí**. Ngược lại, kẻ tấn công ở cùng khu vực vẫn có thể đăng nhập trái phép. Người dùng nên đánh giá tổng thể: **Tôi có đang đăng nhập không? Đúng tài khoản và dịch vụ không? Thao tác có hợp lý không?**

### 5.2. Ngữ cảnh không thể biến một push giả thành an toàn

Tên ứng dụng quen thuộc và vị trí có vẻ đúng không chứng minh yêu cầu hợp lệ. Kẻ tấn công có thể chọn thời điểm người dùng đang làm việc, đồng thời giả mạo nhân viên hỗ trợ để tạo cảm giác yêu cầu phát sinh từ hệ thống. **Quy tắc quan trọng nhất vẫn là không phê duyệt yêu cầu mà mình không chủ động khởi tạo.**

## 6. Giới hạn kỹ thuật tại verifier: không cho spam không kiểm soát

Một hệ thống được thiết kế tốt không chỉ thêm số đối chiếu vào ứng dụng; nó còn **ngăn kẻ tấn công tạo áp lực lên người dùng**.

| Kiểm soát | Mục đích | Lưu ý thiết kế |
|---|---|---|
| **Giới hạn tần suất push** theo tài khoản/authenticator | Ngăn hàng chục yêu cầu trong thời gian ngắn | Giới hạn theo cửa sổ thời gian và phát hiện nhiều nguồn; không tạo khóa tài khoản vô thời hạn dễ bị lạm dụng |
| **Chống thử sai** và phát hiện đăng nhập lặp | Ngăn đoán mật khẩu, đoán thử thách hoặc abuse API | Giới hạn phải có hiệu lực dù tạo phiên/challenge mới |
| **Hết hạn thử thách** | Không để yêu cầu cũ được phê duyệt muộn | Đồng bộ trạng thái giữa các thành phần, chống sử dụng lại |
| **Gắn challenge với đúng phiên và authenticator** | Không để phản hồi của phiên A hoàn thành phiên B | Chống race, replay và sai tài khoản/thiết bị |
| **Vô hiệu hóa yêu cầu cũ khi tạo yêu cầu mới**, theo thiết kế | Giảm nhầm lẫn nhiều yêu cầu đang chờ | Không biến thao tác gửi lại thành cách vượt giới hạn thử |
| **Nút từ chối/báo cáo** | Người dùng có hành động an toàn khi thấy yêu cầu lạ | Không đặt sát nút Approve dễ chạm nhầm; phản hồi phải tạo tín hiệu điều tra |
| **Phát hiện bất thường** | Nhận diện nhiều nguồn, nhiều lần từ chối, giờ đăng nhập lạ | Dùng tín hiệu làm cơ sở đánh giá; tránh kết luận tự động thiếu bằng chứng |
| **Bảo vệ enrollment/recovery** | Ngăn kẻ xấu đổi điện thoại để khỏi cần push | Xác minh lại ở mức phù hợp, thông báo và ghi audit |

NIST SP 800-63B-4 nêu rằng verifier gửi push **nên đặt giới hạn hợp lý về tần suất hoặc tổng số thông báo** kể từ lần xác thực thành công gần nhất. Chuẩn không quy định một con số duy nhất dùng cho mọi dịch vụ. **Ngưỡng thực tế phải dựa vào threat model, tần suất sử dụng và thử nghiệm**, không tuyên bố một ví dụ do nhóm tự đặt là yêu cầu bắt buộc của NIST.

### 6.1. Chống trùng và chống đua trạng thái

Nếu hai yêu cầu nhận cùng phản hồi hoặc được xác minh đồng thời ở hai verifier khác nhau, chỉ **đúng phiên và đúng thử thách chưa dùng** được hoàn tất. Kiểm tra một trường `approved = false` rồi cập nhật sau theo cách không nguyên tử có thể tạo lỗi race. Khi triển khai phân tán, trạng thái challenge và việc ghi nhận **đã tiêu thụ** phải đủ nhất quán giữa các máy xử lý.

### 6.2. Một quy tắc phát hiện minh họa

```text
IF một tài khoản có nhiều push bị từ chối/hết hạn trong thời gian ngắn
AND tiếp tục có push đến cùng thiết bị hoặc từ nhiều phiên lạ
THEN giảm/ngừng gửi push theo chính sách, yêu cầu kiểm tra bổ sung,
     thông báo chủ tài khoản qua kênh tin cậy và tạo tín hiệu giám sát.

Ngưỡng, thời gian và phản ứng là giá trị tổ chức phải tự thử nghiệm.
```

Không cấu hình *hễ bị từ chối hai lần thì khóa tài khoản mãi mãi*: kẻ tấn công có thể lợi dụng để gây **từ chối dịch vụ** cho người dùng hợp pháp. Hãy kết hợp giảm tần suất, chống lặp từ nguồn tấn công, hỗ trợ khôi phục an toàn và quan sát liên tục.

## 7. Quy trình an toàn cho người dùng khi nhận thông báo

### 7.1. Khi chính bạn đang đăng nhập

1. Kiểm tra **đúng website/ứng dụng** do bạn chủ động mở, không bắt đầu từ một liên kết bất ngờ.
2. Xem đúng **tài khoản, dịch vụ và loại yêu cầu** trên ứng dụng xác thực; vị trí/thiết bị chỉ là dấu hiệu bổ sung.
3. Nếu có number matching, **lấy số từ chính phiên đăng nhập của mình** và chuyển vào ứng dụng, không lấy số do người khác gọi điện hoặc nhắn tin gửi đến.
4. Chỉ chấp thuận nếu **bạn vừa thực hiện thao tác tương ứng**. Nếu có điều gì sai, từ chối và kiểm tra lại đường đăng nhập.

### 7.2. Khi bạn không hề đăng nhập

1. **Không Approve, không nhập số**, kể cả khi thông báo cứ lặp lại hoặc người tự xưng là helpdesk yêu cầu.
2. Chọn **Deny/Tôi không yêu cầu/Báo cáo** nếu ứng dụng hỗ trợ, theo đúng hướng dẫn của tổ chức.
3. Đăng nhập vào trang tài khoản **bằng địa chỉ tin cậy do bạn tự truy cập** để xem lịch sử đăng nhập và phiên đang mở, nếu an toàn.
4. Báo cho bộ phận an ninh/hỗ trợ qua **kênh đã biết trước**, không gọi số hoặc truy cập liên kết trong tin nhắn đáng ngờ.
5. Nếu nghi mật khẩu lộ, đổi mật khẩu bằng thiết bị đáng tin, kiểm tra phiên và authenticator đã đăng ký; với bằng chứng chiếm tài khoản, yêu cầu thu hồi phiên theo quy trình.

**Một push bất ngờ không tự chứng minh mật khẩu đã bị lộ**, vì điều kiện tạo push tùy cách dịch vụ triển khai. Tuy nhiên, nó đủ nghiêm trọng để người dùng **không chấp thuận và báo cáo**; phía vận hành cần điều tra căn cứ cụ thể.

### 7.3. Khi người hỗ trợ yêu cầu đọc số hoặc nhấn Approve

Không làm theo. Nhân viên hỗ trợ hợp lệ **không cần** bạn chấp thuận một đăng nhập lạ hoặc đọc thử thách MFA để 'dừng spam', 'cập nhật bảo mật' hay 'xác minh danh tính qua cuộc gọi'. Chủ động liên hệ kênh hỗ trợ chính thức để xác minh; nếu tổ chức có quy trình hỗ trợ đặc biệt, nó phải được mô tả và bảo vệ riêng, không dựa vào việc người dùng nhường quyền xác thực.

## 8. Vì sao number matching không thay thế phương thức chống phishing?

| Phương thức | Giảm phê duyệt vô thức? | Chống phishing/relay theo giao thức? | Nhận định |
|---|---|---|---|
| Push **Approve/Deny** | Thấp | Không | Dễ bị MFA fatigue |
| Push + **nhập số đối chiếu** | Tốt hơn | **Không** | Giảm push bombing, nhưng kẻ tấn công có thể dẫn nạn nhân chuyển số |
| Push + ngữ cảnh ứng dụng/vị trí | Tốt hơn nếu người dùng đọc kỹ | **Không** | Ngữ cảnh giúp phát hiện bất thường, không ràng buộc origin |
| TOTP nhập tay | Không có push để spam, nhưng vẫn là mã chuyển tay | **Không** | Bớt một kiểu fatigue, còn bị phishing thời gian thực |
| **WebAuthn/FIDO2** với cấu hình phù hợp | Không dùng luồng Approve push thông thường | **Có** | Challenge được xác minh với đúng bên xác minh/RP ID, giảm AiTM phishing |

Theo NIST SP 800-63B-4, **AAL2 phải cung cấp một phương thức chống phishing**, dù việc bắt buộc người dùng sử dụng nó ở mọi phiên AAL2 còn tùy yêu cầu chuẩn cho từng nhóm và chính sách tổ chức. **AAL3 bắt buộc phương thức đáp ứng chống phishing** cùng các yêu cầu về authenticator và khóa không xuất được. Vì vậy, number matching không nên được quảng bá như một cách tự đạt AAL3 hoặc thay thế FIDO2 trong những trường hợp chính sách bắt buộc chống phishing.

Để giảm rủi ro chiếm cookie sau khi MFA đã hoàn tất, còn cần bảo vệ phiên đăng nhập, phát hiện thiết bị lạ và xác thực lại/step-up cho thao tác nhạy cảm. **MFA tại login không làm một session bị đánh cắp tự trở nên vô hiệu.**

## 9. Tình huống vận hành và cách xử lý

### Tình huống A — Nửa đêm có mười thông báo push

Nhân viên không đăng nhập nhưng điện thoại liên tục rung. Họ chọn từ chối một số lần, rồi băn khoăn có nên chấp nhận một lần để dừng thông báo.

**Cách đúng:** không chấp thuận; sử dụng nút báo cáo hoặc liên hệ kênh an ninh chính thức. Verifier cần giới hạn yêu cầu, theo dõi nguồn/phiên và xác minh tài khoản có dấu hiệu lộ credential hay không. Không giải quyết bằng cách để người dùng tự tắt bảo vệ toàn bộ tài khoản.

### Tình huống B — Có người gọi điện đọc số khớp với thông báo

Một người tự xưng là IT nói: *Hãy nhập số 123456 để xác nhận tài khoản đã được sửa.* Người dùng không có phiên đăng nhập chính nào do mình mở.

**Cách đúng:** không nhập. **Biết được một số thử thách không chứng minh người gọi có quyền**; số đó có thể đến từ phiên do kẻ tấn công khởi tạo. Chỉ chuyển số từ phiên do chính người dùng bắt đầu trên dịch vụ tin cậy.

### Tình huống C — Vị trí push ở thành phố khác

Người dùng vừa đăng nhập khi dùng VPN công ty, thông báo hiện một địa điểm khác. Không có tín hiệu khác đáng ngờ.

**Cách đúng:** kiểm tra cả tên ứng dụng, tài khoản, hành động, thời điểm và phiên đăng nhập đang mở. Vị trí gần đúng **không quyết định một mình**. Nếu vẫn không khớp hoặc không chắc, từ chối và thực hiện lại qua đường tin cậy.

### Tình huống D — Phê duyệt đã nhấn nhưng người dùng nhận ra đó là yêu cầu lạ

Người dùng đã bấm Approve trước khi nhận ra mình không đăng nhập.

**Cách đúng:** báo sự cố ngay qua kênh chính thức, ưu tiên thu hồi phiên đáng ngờ, thay credential có nguy cơ lộ, kiểm tra thay đổi authenticator và quyền truy cập. Không chỉ đổi mật khẩu rồi coi tất cả các phiên đã bị chiếm tự động kết thúc.

## 10. Trải nghiệm và khả năng tiếp cận

Biện pháp bảo mật tốt phải cho người dùng **nhận biết và từ chối yêu cầu dễ dàng**, không tạo ra lỗi nhấn nhầm mới.

- Hai nút **Chấp thuận** và **Từ chối/Báo cáo** phải được phân biệt bằng cả chữ, bố cục và trạng thái, không chỉ bằng màu; tránh làm nút Approve quá nổi bật khiến người dùng chạm nhầm.
- Số đối chiếu và ngữ cảnh phải đọc được với **screen reader**, hiển thị rõ ở cỡ chữ/phóng to phù hợp, hỗ trợ thao tác bằng bàn phím hoặc công cụ trợ năng trên thiết bị hỗ trợ.
- Không đặt thời gian nhập số quá gấp khiến người dùng phải đoán hoặc chấp thuận vội. **Thời hạn bảo mật vẫn cần giới hạn**, nên UX phải hỗ trợ bắt đầu lại khi hết hạn.
- Nếu cùng một điện thoại vừa là kênh đăng nhập vừa nhận push, thiết kế đường quay lại để người dùng kiểm tra số; không yêu cầu họ ghi nhớ lượng thông tin không cần thiết.
- Khi mất mạng, không nhận được push hoặc không dùng được điện thoại, cần **authenticator dự phòng đã đăng ký đủ mức bảo đảm** hoặc quy trình khôi phục có kiểm soát. Không dùng lối 'tắt MFA' tức thời.
- Giảm *notification fatigue* bằng giới hạn tần suất ở phía dịch vụ, không đặt toàn bộ trách nhiệm lên việc người dùng phải đọc kỹ từng thông báo.

Trong ứng dụng triển khai thật, một số luồng **đăng nhập và phê duyệt trên cùng thiết bị** có thể thay cách hiển thị số bằng giao diện khác. Điều đó **không có nghĩa mọi luồng Approve/Deny đều tương đương number matching hoặc đáp ứng NIST**; cần kiểm chứng giao thức và ngoại lệ của từng nhà cung cấp/phiên bản trước khi đưa ra tuyên bố tuân thủ.

## 11. Checklist triển khai cho đội vận hành

| Việc cần xác minh | Bằng chứng nên có |
|---|---|
| Xác thực app qua kênh phụ được bảo vệ, gắn với thiết bị/tài khoản | Cấu hình authenticator, luồng enrollment đã kiểm thử |
| Number matching là **chuyển thử thách từ phiên chính**, không chỉ xác nhận hai số khớp | Tài liệu luồng, bài test với push không có phiên chính |
| Thử thách ngẫu nhiên, đủ độ mạnh, có hạn và chỉ dùng một lần | Thiết kế verifier, test replay/race và kiểm soát phiên |
| Hạn chế spam push và phát hiện nhiều lần từ chối | Chính sách rate limit, log sự kiện và ngưỡng cảnh báo có căn cứ |
| Ngữ cảnh tin cậy, hiển thị có kiểm soát | Kiểm thử ứng dụng, thời gian, vị trí/IP và bảo vệ dữ liệu trên màn hình khóa |
| Có nút từ chối và báo cáo bất thường | Hướng dẫn người dùng, quy trình phản ứng, audit |
| Có phương thức **phishing-resistant** khi yêu cầu | Kiểm thử WebAuthn/FIDO2, điều kiện AAL/khóa theo chuẩn áp dụng |
| Recovery và thêm thiết bị mới không bypass MFA | Quy trình xác minh/thu hồi, thông báo thay authenticator |
| Có phương án khi mất điện thoại, push gateway hoặc IdP gián đoạn | Bài diễn tập, backup authenticator đủ mức, runbook hỗ trợ |
| Đáp ứng khả năng tiếp cận | Kiểm thử bàn phím, screen reader, thời hạn và thông báo lỗi |

### 11.1. Chỉ số giúp phát hiện MFA fatigue

Theo dõi **số push cho mỗi tài khoản trong từng khoảng thời gian**, tỷ lệ từ chối/hết hạn, nhiều yêu cầu song song, sự chuyển đổi từ nhiều lần từ chối sang một lần chấp thuận, phiên từ thiết bị/mạng lạ, và các thao tác thay authenticator ngay sau đăng nhập bất thường. Giữ nhật ký trong giới hạn quyền riêng tư, cho phép điều tra nhưng không in số thử thách, secret hay dữ liệu cá nhân không cần thiết.

Không dùng một chỉ số đơn lẻ làm bản án: nhiều lần bị từ chối có thể do người dùng thử đăng nhập khi mạng kém. Kết hợp quan sát, điều tra và phản hồi phù hợp mức độ rủi ro.

## 12. Bài tập và câu hỏi tự đánh giá

### Bài 1 — Nhận diện MFA fatigue

Một tài khoản nhận 25 push trong vài phút khi chủ tài khoản đang ngủ. Người dùng nhấn Approve ở lần thứ 24. Hãy mô tả điểm yếu ở người dùng **và** ở hệ thống; nêu ít nhất ba biện pháp phải được thực hiện tại verifier.

**Đáp án định hướng:** người dùng phê duyệt yêu cầu không tự khởi tạo; verifier không kiểm soát tốt tần suất và không buộc liên hệ chủ động với phiên đăng nhập. Cần rate limit, challenge chuyển số, giám sát bất thường và đường từ chối/báo cáo.

### Bài 2 — So sánh hai kiểu đối chiếu

Thiết kế A hiển thị hai số giống nhau và yêu cầu nhấn *Có*. Thiết kế B hiển thị thử thách ở phiên đăng nhập rồi yêu cầu nhập vào ứng dụng xác thực. Kiểu nào đáp ứng cách **chuyển bí mật giữa các kênh** của NIST 2025? Vì sao?

**Đáp án:** B. Kiểu A vẫn cho phép xác nhận vô thức; B đòi người dùng có thông tin từ phiên do mình đang thao tác. Cả B vẫn phải đáp ứng các yêu cầu khác như bí mật đủ độ mạnh, kênh xác thực, giới hạn thời gian và chống replay.

### Bài 3 — Ngữ cảnh vị trí đáng tin tới đâu?

Người dùng đăng nhập khi dùng VPN; ứng dụng MFA hiện vị trí tại một khu vực khác. Người dùng có nên từ chối **chỉ vì vị trí khác**? Hãy nêu ít nhất ba thông tin cần kiểm tra.

**Đáp án định hướng:** không quyết định chỉ theo địa lý IP. Kiểm tra mình có khởi tạo phiên không, đúng dịch vụ/tài khoản/thời điểm không, và số đối chiếu có đến từ màn hình đáng tin không; khi không chắc, từ chối.

### Bài 4 — Kẻ tấn công đọc số cho nạn nhân

Một người gọi điện tự xưng hỗ trợ yêu cầu nhập số mà người đó đọc vào ứng dụng. Vì sao number matching vẫn có thể bị lạm dụng? Biện pháp nào phù hợp hơn khi mục tiêu là **chống phishing/relay**?

**Đáp án:** kẻ tấn công có thể nhìn thấy thử thách ở phiên của chính mình và lừa người dùng nhập. Number matching chống phê duyệt mù, không ràng buộc cryptographic với origin. Dùng WebAuthn/FIDO2 triển khai đúng để chống phishing, kết hợp hỗ trợ người dùng nhận diện yêu cầu lạ.

### Bài 5 — Cần phản ứng gì khi lỡ Approve?

Một nhân viên vừa chấp thuận một yêu cầu lạ rồi nhận ra mình không hề đăng nhập. Hãy lập thứ tự xử lý: báo cáo, chặn phiên, kiểm tra credential và authenticator, điều tra thay đổi quyền, thông báo người bị ảnh hưởng khi cần. Vì sao đổi mật khẩu đơn lẻ chưa đủ?

**Đáp án:** một phiên đã được mở có thể tiếp tục hoạt động dù mật khẩu thay đổi, tùy hệ thống. Cần xử lý session/revocation theo IdP, đánh giá mối nguy và ghi nhận bằng chứng để ngăn tái diễn.

## 13. Tóm tắt quyết định

**MFA fatigue** khai thác việc người dùng bị bủa vây bởi yêu cầu phê duyệt cho một phiên **không do họ khởi tạo**. **Number matching** làm tăng sự tham gia có chủ đích bằng cách chuyển thử thách từ kênh chính sang ứng dụng; **ngữ cảnh** giúp người dùng đánh giá yêu cầu thuộc dịch vụ và thao tác nào. Cả hai cần kết hợp với **giới hạn push, chống replay, bảo vệ enrollment/recovery và phản ứng sự cố**.

Không đánh đồng những cải tiến đó với **phishing-resistant MFA**. Khi mô hình đe dọa hoặc chính sách đòi chống phishing, chọn phương thức mật mã gắn với đúng verifier, như WebAuthn/FIDO2 đáp ứng yêu cầu, thay vì chỉ nâng cấp từ nút Approve sang nhập số.

## Tài liệu tham khảo chính thức

- [NIST SP 800-63B-4 — Authentication and Authenticator Management (2025)](https://pages.nist.gov/800-63-4/sp800-63b.html): out-of-band authenticators/verifiers, chuyển bí mật giữa kênh, giới hạn push, thời hạn và chống replay; yêu cầu AAL.
- [CISA — Implementing Number Matching in MFA Applications](https://www.cisa.gov/sites/default/files/publications/fact-sheet-implement-number-matching-in-mfa-applications-508c.pdf): giải thích MFA fatigue/push bombing, number matching là biện pháp giảm rủi ro trong khi chuyển sang phishing-resistant MFA.
- [CISA — Implementing Phishing-Resistant MFA](https://www.cisa.gov/sites/default/files/2023-01/fact-sheet-implementing-phishing-resistant-mfa-508c.pdf): phân biệt push, OTP và phương thức chống phishing.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): challenge-response push, rate limit, theo dõi bất thường và chống MFA bypass.
- [Microsoft Learn — How number matching works in Authenticator](https://learn.microsoft.com/en-us/entra/identity/authentication/how-to-mfa-number-match): ví dụ sản phẩm về number matching, gồm trường hợp cùng thiết bị có hành vi khác.
- [Microsoft Learn — Additional context in Authenticator notifications](https://learn.microsoft.com/en-us/entra/identity/authentication/how-to-mfa-additional-context): tên ứng dụng, vị trí gần đúng và cách kết hợp với number matching.
- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): nguyên tắc hỗ trợ khả năng tiếp cận, thao tác và xác thực.
