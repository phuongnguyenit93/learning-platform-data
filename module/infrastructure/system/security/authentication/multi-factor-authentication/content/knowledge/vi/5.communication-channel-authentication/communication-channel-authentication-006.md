# Độ trễ, thất lạc thông điệp và phụ thuộc nhà cung cấp

## 1. Bài toán trong xác thực qua kênh liên lạc

Một người dùng đăng nhập, hệ thống gửi mã qua SMS. Sau 20 giây, điện thoại vẫn chưa nhận được gì. Họ bấm **Gửi lại**, nhưng vài giây sau cả hai tin nhắn xuất hiện, trong đó mã đến trước lại được nhận sau. Người dùng nhập mã đầu tiên rồi thấy lỗi. Đây không nhất thiết là lỗi thuật toán tạo mã: vấn đề có thể nằm ở **độ trễ, thứ tự giao nhận và cách hệ thống quản lý yêu cầu xác thực**.

Trong xác thực đa yếu tố (MFA), một số phương thức sử dụng kênh liên lạc để chuyển thử thách hoặc thông báo đến thiết bị/tài khoản đã đăng ký:

- **SMS OTP:** mã được gửi qua hạ tầng nhắn tin của nhà mạng và bên cung cấp dịch vụ gửi SMS.
- **Cuộc gọi thoại:** mã hoặc hướng dẫn xác minh đi qua tổng đài và mạng điện thoại.
- **Thông báo đẩy (push):** ứng dụng xác thực nhận một yêu cầu trên thiết bị qua hạ tầng push và phản hồi bằng cơ chế được thiết kế riêng.
- **Email chứa mã hoặc liên kết:** thông điệp được chuyển qua hạ tầng email. *Không mặc nhiên coi email OTP là một phương thức MFA độc lập đủ mạnh*; khả năng đáp ứng yêu cầu xác thực ngoài băng phụ thuộc chuẩn, chính sách và mức bảo vệ hộp thư.

Bài học thuộc chương **Xác thực qua kênh liên lạc** trong chủ đề bảo mật MFA tổng quát, không phụ thuộc sản phẩm hay ngôn ngữ lập trình. Ta tập trung vào ba câu hỏi:

1. **Độ trễ:** vì sao thông điệp đến chậm, và thời gian hiệu lực của thử thách phải tính thế nào?
2. **Thất lạc hoặc giao nhận bất thường:** nếu thông điệp không đến, đến trùng hoặc đến sai thứ tự, hệ thống cần ứng xử ra sao?
3. **Phụ thuộc nhà cung cấp:** khi một nhà mạng, dịch vụ email hoặc nền tảng push gặp sự cố, làm thế nào duy trì khả năng truy cập hợp pháp mà không làm yếu xác thực?

**Sau bài học**, bạn có thể phân tích đường truyền của một thử thách xác thực, thiết kế chính sách hết hạn và gửi lại hợp lý, nhận biết điểm thất bại chung, đề xuất kênh dự phòng có kiểm soát và lập bộ kiểm thử cho lỗi giao nhận.

> **Nguyên tắc cốt lõi:** hệ thống báo “đã gửi” không có nghĩa thiết bị đã nhận; thiết bị nhận được thông điệp không có nghĩa người nhận là chủ tài khoản; và thông điệp được đọc **không đồng nghĩa** người dùng đã hoàn tất xác thực.

## 2. Đường đi của một thử thách xác thực

Cần phân biệt **luồng xác thực** và **luồng phân phối thông điệp**. Hai luồng này liên quan nhưng có trạng thái thành công khác nhau.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Dịch vụ xác thực
    participant Q as Hàng đợi / bộ điều phối
    participant P as Nhà cung cấp kênh
    participant D as Thiết bị / hộp thư
    U->>A: Bắt đầu thử thách MFA
    A->>A: Tạo challenge_id, TTL, giới hạn thử
    A->>Q: Yêu cầu chuyển thông điệp
    Q->>P: Gửi qua SMS / email / push / thoại
    P-->>Q: Đã nhận yêu cầu gửi (không phải xác thực)
    P-->>D: Chuyển thông điệp khi có thể
    D-->>U: Hiển thị mã hoặc yêu cầu xác nhận
    U->>A: Trả mã hoặc phê duyệt đúng phiên
    A->>A: Kiểm tra hiệu lực, ràng buộc và chống replay
    A-->>U: Thành công hoặc từ chối
```

Một phép xác thực có thể có các mốc riêng:

| Mốc | Ý nghĩa | Không thể suy ra |
| --- | --- | --- |
| **Challenge created** | Dịch vụ đã tạo một yêu cầu xác thực cụ thể. | Tin đã ra khỏi hệ thống. |
| **Queued** | Yêu cầu đã vào hàng đợi gửi. | Nhà cung cấp đã tiếp nhận. |
| **Provider accepted** | Bên gửi thông điệp chấp nhận yêu cầu qua API/giao thức. | Tin chắc chắn đã đến máy người dùng. |
| **Sent / submitted** | Thông điệp được đưa vào hạ tầng chuyển tiếp. | Người dùng đã thấy hoặc đọc nó. |
| **Delivered** (nếu có báo cáo) | Nhà cung cấp báo đã chuyển đến một điểm đích theo định nghĩa của họ. | Chủ tài khoản đã nhận, hiểu và đồng ý. |
| **Challenge verified** | Dịch vụ xác thực đã kiểm tra bằng chứng phù hợp với challenge. | Mọi thao tác sau đăng nhập đều an toàn. |
| **Expired / canceled / failed** | Yêu cầu hết hạn, bị hủy hoặc không thể hoàn thành. | Đã thu hồi mọi phiên khác đang tồn tại. |

**Báo cáo giao nhận (delivery receipt)** là tín hiệu vận hành, không phải bằng chứng xác thực. Tùy nhà mạng, ứng dụng hoặc hệ thống thư, trạng thái “delivered” có thể vắng mặt, đến trễ hoặc mang nghĩa khác nhau. Không được dùng nó thay cho việc xác minh mã hay chữ ký mật mã.

### 2.1. Kênh giao nhận và kênh phản hồi

Trong SMS OTP, người dùng thường **nhập mã vào phiên đăng nhập ban đầu**; kênh SMS chỉ dùng để giao mã. Với push, ứng dụng xác thực có thể **trả lời qua kênh riêng** bằng một phản hồi ràng buộc với thử thách. Hai cách này có rủi ro khác nhau:

- **Mã có thể sao chép:** người dùng có thể bị lừa nhập mã vào trang giả, kẻ tấn công chuyển tiếp khi mã còn hiệu lực.
- **Phê duyệt push:** người dùng có thể bị lừa hoặc bị làm phiền bởi nhiều yêu cầu; cần hiển thị ngữ cảnh, đối chiếu số hoặc cơ chế ràng buộc thử thách phù hợp.
- **Phương thức mật mã chống phishing:** ví dụ WebAuthn/FIDO2, ràng buộc bằng chứng với đúng bên xác minh thay vì phụ thuộc mã có thể nhập lại ở bất kỳ trang nào.

Độ tin cậy của việc **chuyển thông điệp** và độ tin cậy của **bằng chứng xác thực** phải được đánh giá tách biệt.

## 3. Độ trễ đến từ những đâu?

Thời gian từ lúc người dùng yêu cầu MFA tới lúc có thể phản hồi bao gồm nhiều đoạn:

\[
t_{\text{hoàn tất}}
= t_{\text{tạo thử thách}}
+ t_{\text{hàng đợi}}
+ t_{\text{chuyển nhà cung cấp}}
+ t_{\text{mạng và thiết bị}}
+ t_{\text{người dùng phản hồi}}
+ t_{\text{xác minh}}
\]

Đây là mô hình phân rã để quan sát, không phải cam kết các giai đoạn luôn được đo riêng hoàn hảo.

| Giai đoạn | Nguyên nhân chậm thường gặp | Dữ liệu nên quan sát |
| --- | --- | --- |
| Tạo thử thách | Dịch vụ danh tính quá tải, kho trạng thái chậm. | Thời gian tạo challenge, lỗi nội bộ. |
| Hàng đợi | Tồn đọng, worker thiếu công suất, giới hạn tốc độ. | Queue age, thời gian chờ, số item chưa xử lý. |
| Gửi nhà cung cấp | API chậm, retry, throttling, DNS/TLS/routing. | Thời gian phản hồi, mã lỗi, tỷ lệ bị giới hạn. |
| Hạ tầng SMS/thoại | Nhà mạng, roaming, tắc nghẽn, lọc tin, vùng phủ sóng. | Delivery receipt nếu có, phân bố theo tuyến/khu vực. |
| Hạ tầng email | Greylisting, retry SMTP, spam/quarantine, hộp thư đầy. | SMTP handoff, bounce, thời gian giao nhận ước lượng. |
| Hạ tầng push | Dịch vụ push, token hết hiệu lực, mạng thiết bị, chế độ tiết kiệm pin. | Lỗi token, provider ack, ack của app nếu thiết kế hỗ trợ. |
| Người dùng | Đang offline, chưa mở máy, nhập mã muộn, nhầm thông báo. | Từ lúc tạo tới lúc phản hồi, tỷ lệ hết hạn. |
| Xác minh | Trạng thái đã dùng, kiểm tra challenge, hệ thống chống lạm dụng. | Kết quả thành công/thất bại theo loại, độ trễ verifier. |

Một hệ thống có thể gửi SMS trong 100 ms ở phía server nhưng người dùng nhận sau hàng chục giây hoặc lâu hơn. **Thời gian phản hồi của API nhà cung cấp không phải thời gian giao nhận đầu cuối**.

### 3.1. Không chỉ đo trung bình

Giả sử một dịch vụ có thời gian giao nhận giả định:

| Thước đo | Giá trị minh họa |
| --- | ---: |
| Median (p50) | 3 giây |
| p95 | 28 giây |
| p99 | 85 giây |
| Tỷ lệ không có xác nhận giao nhận | 2% |

Nếu chỉ nói “thông điệp đến trong trung bình vài giây”, đội vận hành có thể bỏ qua nhóm người dùng chờ rất lâu. Với phương thức có mã hết hạn, **đuôi phân bố p95/p99** quan trọng hơn một con số trung bình.

Những số liệu trên chỉ để tập phân tích, **không phải benchmark của SMS/email/push ngoài thực tế**. Phải đo trên dịch vụ, nhà cung cấp, khu vực và thiết bị của tổ chức.

## 4. Thời hạn challenge và nguy cơ thông điệp đến muộn

Một thử thách thường có thời hạn hiệu lực (*time-to-live*, TTL) và thời điểm hết hạn. Đối với **mã được dịch vụ tạo rồi gửi**, thời hạn nên được kiểm soát ở phía verifier dựa trên thời điểm phát hành/khởi tạo challenge theo chính sách. Không cho nhà cung cấp hoặc thiết bị tự quyết định kéo dài hiệu lực tùy ý.

Ví dụ **chính sách minh họa**: mã có TTL 120 giây kể từ khi challenge được tạo.

```text
t =   0s   Tạo challenge, bắt đầu TTL 120 giây
t =  45s   Hàng đợi mới chuyển yêu cầu đến nhà cung cấp
t =  80s   Điện thoại nhận SMS
t = 110s   Người dùng gửi mã
t = 120s   Hết hạn theo verifier

→ Tại t=110s, mã còn trong hạn; t=121s thì đã hết hạn,
  ngay cả khi người dùng mới đọc tin nhắn lúc t=118s.
```

**Công thức thời gian còn lại** tại thời điểm người dùng nhận tin:

\[
t_{\text{còn lại}}
=\max(0,\ t_{\text{hết hạn}}-t_{\text{nhận}})
\]

Trong ví dụ trên, người dùng nhận lúc giây 80 và chỉ còn **40 giây**, không phải 120 giây. Trễ mạng và thời gian thao tác đã ăn vào thời hạn thực tế.

### 4.1. Vì sao không đặt TTL quá dài?

Kéo dài TTL giúp người nhận tin chậm có thêm thời gian, nhưng đồng thời:

- Mã bị nhìn trộm hoặc phishing có thể hữu dụng lâu hơn.
- Nhiều mã chưa hết hạn có thể tồn tại nếu chính sách gửi lại thiếu rõ ràng.
- Việc hủy challenge khi người dùng đổi thiết bị hoặc dừng đăng nhập trở nên quan trọng hơn.

TTL nên tương xứng với rủi ro, khả năng giao nhận và yêu cầu chuẩn áp dụng; con số 120 giây ở đây **không phải giá trị bắt buộc cho mọi dịch vụ**.

### 4.2. Vì sao không đặt TTL quá ngắn?

Nếu TTL 15 giây nhưng p95 giao nhận là 28 giây, một phần lớn người dùng hợp lệ có thể **không có cơ hội nhập mã đúng hạn**. Họ sẽ bấm gửi lại, làm tăng tải hệ thống, tăng phí nhà cung cấp và có thể kích hoạt giới hạn chống lạm dụng.

Giải pháp tốt không nhất thiết là tăng TTL vô hạn: cần giảm độ trễ hàng đợi, chọn tuyến phù hợp, hỗ trợ phương thức ít phụ thuộc giao nhận và cung cấp đường khôi phục đủ mạnh.

**Phân biệt:** TTL của **mã được server phát và gửi qua kênh** không giống bước thời gian của **TOTP được ứng dụng tự sinh**. TOTP có quy tắc riêng về counter và cửa sổ chấp nhận; không thể sao chép nguyên chính sách resend SMS sang TOTP.

## 5. Thất lạc, gửi trùng và đến sai thứ tự

Hạ tầng liên lạc bất đồng bộ không đảm bảo mọi thông điệp đều đến đúng một lần, đúng lúc, đúng thứ tự. Có ít nhất bốn tình huống:

1. **Thất lạc:** không có thông điệp tới thiết bị trước khi hết hạn.
2. **Đến muộn:** mã cũ tới sau khi challenge đã hết hạn hoặc bị hủy.
3. **Đến trùng:** cùng một thông điệp được gửi lại do retry ở dịch vụ hoặc nhà cung cấp.
4. **Đảo thứ tự:** mã mới tới trước mã cũ dù yêu cầu mới được tạo sau.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Dịch vụ
    participant P as Nhà cung cấp
    U->>A: Yêu cầu mã A
    A->>P: Gửi A (bị chậm)
    U->>A: Gửi lại
    A->>P: Gửi B
    P-->>U: Mã B đến trước
    P-->>U: Mã A đến sau
    Note over A,U: Chỉ chính sách trạng thái challenge quyết định mã nào còn hợp lệ
```

Dịch vụ phải xác định rõ **gửi lại có nghĩa gì**, chẳng hạn:

- **Gửi lại cùng challenge/mã** trong thời gian hiệu lực để người dùng nhận được, có giới hạn tần suất. Ưu điểm là giảm mơ hồ về mã A/B; cần kiểm soát duplicate và nguy cơ mã bị lộ.
- **Tạo challenge/mã mới và vô hiệu hóa mã cũ**. Ưu điểm là trạng thái rõ nếu thiết kế tốt; nhược điểm là tin nhắn đến sai thứ tự có thể khiến người dùng nhập mã cũ và bị từ chối.
- **Dùng một mã mới nhưng duy trì nhiều mã cũ song song:** dễ tăng bề mặt đoán mã và khó kiểm soát trạng thái, không nên là mặc định.

Không có quy tắc “mọi hệ thống đều phải gửi lại cùng mã”. Điều quan trọng là **một chính sách nhất quán, được kiểm thử, hiển thị rõ cho người dùng và không cho phép vô hạn challenge cùng hiệu lực**.

### 5.1. Phải ràng buộc mã với đúng yêu cầu

Mỗi lần xác thực nên có một **challenge ID** hoặc trạng thái tương đương, gắn với đúng tài khoản, phiên/hoạt động phù hợp và thời hạn. Verifier kiểm tra mã chỉ trong ngữ cảnh được cho phép.

Nếu người dùng bấm gửi lại, refresh trang hoặc mở hai tab cùng lúc, dịch vụ cần quyết định rõ challenge nào còn hiệu lực. Không được để mã của một luồng đăng nhập vô tình xác minh cho luồng khác, nhất là khi người dùng thay đổi tài khoản hoặc đang thực hiện hành động nhạy cảm.

### 5.2. Chống gửi lại hàng loạt

Nút “Gửi lại” cần có:

- Khoảng chờ tối thiểu trước khi gửi lại.
- Giới hạn số yêu cầu theo tài khoản, phiên và những tín hiệu chống lạm dụng phù hợp.
- Thông báo rõ *có thể đến chậm*, không khuyến khích bấm nhiều lần.
- Cơ chế **idempotency/deduplication** ở phía backend để retry do mạng không tạo hàng chục SMS hoặc cuộc gọi.
- Giới hạn chi phí và cảnh báo bất thường để giảm nguy cơ **SMS pumping/toll fraud**.

**Idempotency khi gửi** không đồng nghĩa bảo đảm nhà cung cấp chuyển đúng một bản: một yêu cầu đã được chấp nhận nhưng client mất phản hồi có thể bị gửi lại. Cần thiết kế khả năng có duplicate ở mọi khâu.

## 6. Các kiểu phụ thuộc nhà cung cấp

Một thông điệp không “đi thẳng” từ dịch vụ xác thực tới người dùng. Nó đi qua nhiều bên.

| Kênh | Điểm phụ thuộc điển hình | Hỏng hóc thường gặp | Đặc điểm bảo mật cần xét |
| --- | --- | --- | --- |
| **SMS** | Nhà cung cấp SMS gateway, mạng chuyển tiếp, nhà mạng nhận, SIM/số, thiết bị. | Trễ tuyến, lọc tin, roaming, mất sóng, chặn số gửi. | Chuyển SIM, chiếm số, chặn/đọc tin, phishing mã. |
| **Cuộc gọi thoại** | Tổng đài/nhà cung cấp thoại, tuyến điện thoại, voicemail, thiết bị. | Không bắt máy, chuyển hướng, cuộc gọi bị lọc hoặc mất kết nối. | Voicemail yếu, chuyển hướng cuộc gọi, lừa nghe/đọc mã. |
| **Email** | Dịch vụ gửi, DNS, SMTP relay, máy chủ nhận, bộ lọc spam, hộp thư. | Greylisting, bounce, spam/quarantine, hộp thư đầy, độ trễ mail queue. | Hộp thư bị chiếm, link giả, độc lập yếu với kênh khôi phục. |
| **Push** | Hệ thống identity, dịch vụ push của nền tảng thiết bị, app, Internet, token và OS. | Token không hợp lệ, app bị gỡ, thiết bị offline, tiết kiệm pin, thông báo bị tắt. | Push fatigue, xác nhận nhầm, rủi ro chiếm thiết bị/phiên. |
| **Liên kết xác thực** | Đường gửi liên kết và trình duyệt/ứng dụng mở liên kết. | Link đến muộn, bị chặn hoặc mở trên thiết bị khác. | Link có thể bị chuyển tiếp, quét tự động, lộ qua log hoặc preview. |

Một **nhà cung cấp gửi** có thể báo thành công dù **nhà mạng đích** không giao kịp; một dịch vụ push có thể nhận request dù điện thoại đang offline. Cần phân biệt ranh giới trách nhiệm trước khi chẩn đoán.

### 6.1. Phụ thuộc chung giữa các nhà cung cấp

Dùng hai nhà cung cấp SMS khác nhau chưa chắc có **hai đường độc lập** nếu cuối cùng cả hai cùng sử dụng:

- Một nhà mạng hoặc cùng tuyến trung gian.
- Một khu vực mạng/đám mây chung.
- Một hệ thống cấp quyền hoặc khóa API dùng chung.
- Một dịch vụ DNS hoặc nhà cung cấp hạ tầng phụ thuộc.
- Cùng số điện thoại người dùng đang mất sóng hoặc bị chiếm.

Dự phòng thực sự cần xét **miền thất bại chung**. Chuyển từ nhà cung cấp SMS A sang SMS B có thể giúp khi API A lỗi, nhưng không giúp khi người dùng mất điện thoại, SIM bị khóa hay kẻ tấn công đã chuyển số.

## 7. Rủi ro bảo mật đi kèm kênh liên lạc

Việc giao nhận thông điệp nhanh và ổn định **không đủ** để chứng minh phương thức xác thực mạnh. Các kênh có thể bị lạm dụng theo những cách khác nhau:

| Nguy cơ | Ví dụ | Biện pháp phòng vệ |
| --- | --- | --- |
| **Phishing và chuyển tiếp mã** | Trang giả yêu cầu người dùng nhập SMS OTP vừa nhận. | Cảnh báo không chia sẻ mã, bảo vệ phiên; ưu tiên MFA mật mã chống phishing cho tài khoản quan trọng. |
| **SIM swap / chuyển số** | Kẻ tấn công giành quyền kiểm soát số điện thoại. | Không dựa vào SMS cho trường hợp cần bảo đảm cao; đánh giá thay số/đăng ký thiết bị và recovery. |
| **Chiếm email** | Hộp thư nhận mã cũng là kênh đặt lại mật khẩu của chính tài khoản. | Không coi email mặc nhiên là yếu tố độc lập; bảo vệ riêng email và quy trình recovery. |
| **MFA fatigue / push bombing** | Hàng chục yêu cầu push khiến người dùng chấp thuận nhầm. | Chỉ phê duyệt yêu cầu do chính mình tạo; số đối chiếu/ngữ cảnh và giới hạn yêu cầu khi phù hợp. |
| **Mã còn hiệu lực sau khi nhận muộn** | Tin cũ đến khi người dùng đã yêu cầu đăng nhập mới. | TTL, challenge binding, vô hiệu challenge cũ và chống replay. |
| **Tấn công dò mã** | Gửi nhiều OTP đoán ngẫu nhiên trong TTL. | Rate limiting, giới hạn lần thử, khóa tạm hợp lý, cảnh báo. |
| **Lạm dụng gửi thông điệp** | Kẻ xấu kích hoạt hàng loạt SMS/thoại tới số đắt tiền. | Chống tự động hóa, quota, chi phí tối đa, theo dõi tuyến và khóa bất thường. |
| **Rò rỉ trong hệ thống gửi** | Mã OTP được ghi vào log API, queue, analytics hoặc dashboard. | Hạn chế lưu plaintext, phân quyền, che mã/địa chỉ, TTL phù hợp và chính sách xóa. |

Không nên gửi **mật khẩu và OTP trong cùng một thông điệp** hoặc chấp nhận mã từ một phiên đăng nhập bất kỳ. Một mã qua SMS cũng không phải cơ chế xác nhận **giao dịch** nếu nó không được ràng buộc với giao dịch cần duyệt và ngữ cảnh mà người dùng có thể kiểm tra.

### 7.1. Email OTP không tự bảo đảm một yếu tố MFA thứ hai

Email là kênh liên lạc phổ biến để xác minh địa chỉ, gửi cảnh báo hoặc phục hồi tài khoản. Nhưng người dùng có thể mở email từ chính thiết bị và phiên bị chiếm; hộp thư thường còn là kênh khôi phục của nhiều dịch vụ.

Trong hướng dẫn danh tính số NIST SP 800-63B, **email không được dùng như cơ chế xác thực ngoài băng (out-of-band authentication)** theo các yêu cầu của chuẩn. Điều đó không có nghĩa email không bao giờ được dùng để **xác minh quyền kiểm soát địa chỉ** hoặc gửi thông báo; chỉ không nên đánh đồng các mục đích đó với một authenticator MFA đạt bảo đảm cần thiết. Khi thiết kế chính sách chính thức, phải đọc **đúng phiên bản tiêu chuẩn đang áp dụng** và yêu cầu của tổ chức.

### 7.2. Kênh SMS/thoại có giới hạn bản chất

Mạng điện thoại công cộng (PSTN) có những rủi ro như chuyển SIM, đổi số, chuyển hướng hoặc kiểm soát cuộc gọi. Việc nhà mạng báo tin đã đến không chứng minh đúng người nhận đang kiểm soát số hoặc thiết bị. Các chuẩn hiện đại xem xét giới hạn này khi xác định mức bảo đảm.

Dùng SMS/thoại trong điều kiện bắt buộc cần quản lý rủi ro riêng; không suy luận rằng thêm nhà cung cấp SMS làm cơ chế trở thành **chống phishing**. Nếu dịch vụ cho phép, phương tiện như passkey/WebAuthn với user verification thường giảm phụ thuộc giao nhận mã và có cơ chế chống phishing mạnh hơn.

## 8. Khi nhà cung cấp lỗi: lựa chọn an toàn là gì?

Một đợt mất dịch vụ SMS, email hoặc push có thể làm người dùng hợp lệ không thể đăng nhập. Đây là vấn đề **tính sẵn sàng**, nhưng nếu giải quyết bằng cách tắt MFA cho mọi người thì lại tạo **sự cố bảo mật**.

```mermaid
flowchart TD
    A["Người dùng không nhận được challenge"] --> B{"Lỗi ở thời gian chờ hay nhà cung cấp?"}
    B -->|"Chưa rõ"| C["Kiểm tra trạng thái gửi và giới hạn retry"]
    B -->|"Đã xác nhận sự cố"| D["Kích hoạt quy trình dự phòng được phê duyệt"]
    C --> E{"Thông điệp đến trước khi hết hạn?"}
    E -->|Có| F["Xác minh đúng challenge, chống replay"]
    E -->|Không| D
    D --> G{"Có phương tiện dự phòng đủ mạnh, đã đăng ký?"}
    G -->|Có| H["Cho người dùng sử dụng phương tiện đó"]
    G -->|Không| I["Recovery có xác minh danh tính / hỗ trợ có kiểm soát"]
    F --> J["Cấp phiên theo chính sách"]
    H --> J
    I --> K["Không tự động bỏ MFA; ghi nhận, theo dõi"]
```

### 8.1. Nguyên tắc *fail closed*

Nếu hệ thống không kiểm tra được yếu tố bắt buộc, **không cấp một phiên tương đương đã qua MFA** chỉ vì nhà cung cấp không hoạt động. Cần phân biệt:

- **Không gửi được thử thách:** chưa có bằng chứng xác thực.
- **Không nhận được báo cáo giao nhận:** chưa kết luận mã chắc chắn không tới.
- **Nhà cung cấp push tạm ngắt:** không được chuyển trạng thái “pending” thành “approved”.
- **Bên xác minh hoặc kho trạng thái replay không khả dụng:** không thể giả định OTP chưa từng dùng.

*Fail closed* không có nghĩa bỏ mặc người dùng. Hệ thống có thể cung cấp **phương thức dự phòng đủ mạnh được đăng ký trước**, hoặc quy trình khôi phục có xác minh và phê duyệt. Điểm quan trọng là không chuyển thất bại kỹ thuật thành quyền truy cập không được xác thực.

### 8.2. Chuyển kênh có thể làm giảm mức bảo đảm

Chẳng hạn, tài khoản quản trị sử dụng khóa bảo mật có user verification. Khi khóa gặp vấn đề, hệ thống cho chuyển thẳng sang OTP email mà không kiểm tra gì thêm: kẻ tấn công có thể cố khai thác chính đường dự phòng đó. Chính sách cần quy định **mức bảo đảm của từng phương thức thay thế**, không chỉ xem cách nào giao nhận được nhanh nhất.

Nếu cả SMS và email đều phụ thuộc cùng số/hộp thư dùng để khôi phục, tổ hợp đó có thể tạo **điểm thất bại chung**. Với hệ thống đặc quyền, cần thiết kế dự phòng bằng authenticator độc lập đủ tin cậy thay vì hai kênh thông báo của cùng một cơ chế yếu.

### 8.3. Những điều không được làm để “chữa” outage

- Không tăng TTL hoặc số lần nhập OTP lên vô hạn.
- Không mặc định xác thực thành công khi timeout.
- Không tạo tài khoản/phiên không cần MFA cho cả tổ chức nếu không có quy trình và giới hạn được phê duyệt.
- Không gửi mã sang số điện thoại/email mới chỉ vì người dùng yêu cầu trong lúc outage.
- Không yêu cầu người dùng đọc OTP hoặc cung cấp seed/QR cho bộ phận hỗ trợ.
- Không kéo dài phiên đã hết hạn vô điều kiện để tránh gặp lại MFA.
- Không cho phép nhân viên hỗ trợ reset yếu tố chỉ dựa trên thông tin dễ tìm hoặc áp lực “khẩn cấp”.

## 9. Thiết kế hệ thống giao nhận đáng tin cậy

Một kiến trúc cần xem việc gửi thông điệp là tác vụ **bất đồng bộ có thể thất bại**, trong khi xác thực phải có trạng thái rõ ràng và nhất quán.

| Thành phần | Trách nhiệm | Quy tắc quan trọng |
| --- | --- | --- |
| **Challenge service** | Tạo mã/challenge, gắn tài khoản, phiên, TTL và giới hạn thử. | Không tin trạng thái gửi như bằng chứng đã xác thực. |
| **Queue / dispatcher** | Điều phối yêu cầu gửi. | Theo dõi tuổi queue, retry có giới hạn, không lưu dữ liệu nhạy cảm quá mức. |
| **Provider adapter** | Tương tác với SMS/email/push/thoại; chuẩn hóa lỗi. | Phân biệt provider accepted, rejected, timeout, throttled. |
| **Verifier** | Kiểm tra mã/chữ ký/phản hồi và chính sách. | Chống replay, ràng buộc đúng challenge, cập nhật trạng thái nguyên tử. |
| **Rate-limit / abuse controls** | Giới hạn phát mã, resend, nhập sai và chi phí. | Không để retry hoặc failover bypass quota. |
| **Observability** | Thu thập metric, cảnh báo và log có kiểm soát. | Không ghi plaintext OTP, seed, credential hoặc nội dung nhạy cảm. |
| **Recovery service** | Quản lý phương thức dự phòng, thay thế và thu hồi. | Có xác minh danh tính và audit đủ mức bảo đảm. |

### 9.1. Retry phải có giới hạn

Hệ thống có thể retry khi gặp lỗi **tạm thời**: timeout, rate limit hoặc hạ tầng gửi quá tải. Nhưng phải:

1. Giới hạn số lần retry và thời gian chờ tối đa.
2. Dùng backoff và jitter khi phù hợp để tránh hàng nghìn yêu cầu cùng quay lại một lúc.
3. Không gửi challenge đã **hết hạn** như thể còn hợp lệ.
4. Phân biệt lỗi tạm thời và lỗi không thể khắc phục, ví dụ số điện thoại không hợp lệ.
5. Tôn trọng quota chung khi chuyển sang nhà cung cấp khác.
6. Dùng idempotency key/deduplication khi API hỗ trợ, nhưng vẫn thiết kế chịu được duplicate.
7. Không tạo vô hạn mã mới chỉ do mỗi lần gửi mạng bị timeout.

Nếu provider trả timeout **sau khi đã nhận yêu cầu**, bên gửi không thể khẳng định nó chưa gửi tin. Retry có thể sinh duplicate; giải pháp là thiết kế chịu được thông điệp trùng thay vì giả định hạ tầng “exactly once”.

### 9.2. Circuit breaker và failover

Khi một nhà cung cấp có tỷ lệ lỗi cao, bộ điều phối có thể tạm dừng gọi tuyến đó (*circuit breaker*) rồi chọn tuyến dự phòng đã được kiểm thử.

**Giới hạn:** failover là giải pháp tính sẵn sàng, không phải phương thức xác thực mới. Quy tắc challenge, TTL, replay, bảo vệ dữ liệu và mức bảo đảm phải **giữ nhất quán** dù message đi qua nhà cung cấp nào.

Cần xác định tuyến thay thế có thực sự độc lập hạ tầng hay vẫn dùng chung nhà mạng/đám mây. Nếu lỗi nằm ở thiết bị người dùng đang offline, việc đổi ba nhà cung cấp push có thể không giúp họ nhận thông báo.

### 9.3. Chấp nhận trạng thái không chắc chắn

Trong mạng phân tán, đôi khi không thể biết ngay thông điệp **đã đến hay chưa**. Nhà cung cấp có thể mất kết nối lúc gửi callback, hoặc báo delivered muộn. Không nên gán nhãn “chắc chắn thất lạc” chỉ vì chưa có receipt sau vài giây.

Thiết kế nên có các trạng thái nội bộ như `PENDING`, `SUBMITTED`, `DELIVERY_UNKNOWN`, `DELIVERY_FAILED`, `VERIFIED`, `EXPIRED`, `CANCELED`. Tuy nhiên, việc **VERIFIED** phải đến từ kiểm tra bằng chứng với verifier, không từ webhook giao nhận.

Một workflow đã `VERIFIED` hoặc `CANCELED` không được thay đổi ngược sang “chưa xác thực” hay “đang chờ” chỉ vì một delivery receipt đến muộn; cần phân biệt trạng thái **challenge** và trạng thái **giao nhận**.

## 10. Đo lường và giám sát: không đánh đồng gửi thành công với đăng nhập thành công

Một bảng đo lường nên theo dõi **cả chất lượng kênh và kết quả xác thực**:

| Nhóm chỉ số | Ví dụ | Cách diễn giải |
| --- | --- | --- |
| **Độ trễ** | Thời gian tạo → gửi provider; tạo → delivery nếu đo được; tạo → xác minh. | Phân tích p50/p95/p99 và theo kênh, khu vực. |
| **Giao nhận** | Tỷ lệ accepted/rejected, báo lỗi, bounce, token invalid, receipt thiếu. | Phụ thuộc định nghĩa từng provider, không xem receipt là proof. |
| **Xác thực** | Tỷ lệ challenge verified, expired, canceled, sai mã. | Thành công thực tế và trải nghiệm người dùng. |
| **Retry/resend** | Số lần gửi lại mỗi challenge, độ tuổi queue khi retry. | Phát hiện chậm giao nhận và tăng tải. |
| **Nhà cung cấp** | Latency API, throttling, lỗi 5xx, failover frequency. | Đánh giá SLA và điểm thất bại theo tuyến. |
| **Chống lạm dụng** | Số yêu cầu trên tài khoản/số, chi phí bất thường, push bị từ chối. | Phân biệt sự cố kỹ thuật với tấn công. |
| **Khôi phục** | Tỷ lệ dùng phương thức dự phòng, yêu cầu reset, thời gian phục hồi. | Kiểm tra khả năng tiếp cận nhưng không hạ bảo mật. |

**Ví dụ chỉ số có ý nghĩa:** “98% yêu cầu nhận mã được xác minh thành công trong thời hạn theo chính sách” là một số liệu gần hơn tới trải nghiệm so với “99,9% API gửi SMS trả HTTP thành công”. Cả hai vẫn cần phân tích theo bối cảnh: người dùng có thể rời luồng đăng nhập vì lý do không liên quan tới giao nhận.

### 10.1. Cảnh báo cần phân nhóm

Nếu tỷ lệ nhận thông điệp giảm, hãy xem có phải:

- Lỗi **một provider hoặc một tuyến** hay xảy ra trên mọi nhà cung cấp?
- Chỉ một khu vực, một nhà mạng hoặc một loại thiết bị?
- Tăng đột ngột challenge do **SMS pumping** hoặc retry storm?
- Lỗi API xác thực, queue, database hoặc phiên có bị nhầm thành lỗi kênh không?
- Thời điểm thống kê có trùng một chiến dịch gửi OTP lớn, sự kiện triển khai hay outage bên thứ ba?

Không nên ghi OTP, seed, nội dung chứa secret hay địa chỉ liên lạc đầy đủ chỉ để thuận tiện truy vấn. Có thể lưu challenge ID giả danh, trạng thái đã chuẩn hóa, provider route, thời gian và mã lỗi cần thiết với quyền truy cập và thời hạn lưu phù hợp.

## 11. Trải nghiệm người dùng và khả năng tiếp cận

Một thiết kế kỹ thuật tốt vẫn có thể thất bại nếu giao diện khiến người dùng liên tục gửi lại hoặc không biết mình phải làm gì.

**Thực hành hữu ích:**

- Hiển thị **“Mã đã được yêu cầu”** thay vì khẳng định **“Đã gửi đến điện thoại”** khi chưa có bằng chứng giao nhận.
- Thông báo mã có thể đến muộn; chỉ bật nút gửi lại sau một khoảng chờ phù hợp.
- Hiển thị **thời gian còn lại** dựa trên trạng thái challenge từ server, không tự giả định TTL bắt đầu khi trang được tải lại.
- Giải thích rõ nếu gửi lại **vô hiệu hóa mã cũ**, ví dụ “Chỉ mã mới nhất còn hợp lệ”.
- Giới hạn số lần nhập sai nhưng đưa ra thông báo đủ hữu ích để người dùng biết khi nào có thể thử lại.
- Đề xuất phương thức dự phòng đã đăng ký mà **không yêu cầu giảm mức xác thực**.
- Che bớt số điện thoại hoặc email, ví dụ chỉ hiển thị một phần đích.
- Có phương án cho người dùng không thể nghe cuộc gọi, nhận SMS, dùng smartphone hoặc đọc thông báo; không ép sử dụng số điện thoại cá nhân nếu có giải pháp phù hợp.

### Không gây khó hiểu bằng các thông báo trái ngược

Nếu SMS A còn đang chuyển nhưng dịch vụ đã tạo mã B và vô hiệu A, người dùng cần biết mã A không còn hợp lệ. Nếu hệ thống chọn gửi lại **cùng mã**, không nên nói “mã mới đã được tạo”. Sự nhất quán giữa **chính sách backend** và **lời hướng dẫn UI** giảm đáng kể số lần nhập sai.

### Cảnh giác với thông điệp giả mạo

Thông điệp gửi cho người dùng có thể nêu **mục đích và cảnh báo**, ví dụ “Không chia sẻ mã này với bất kỳ ai”. Nhưng thông điệp đó không đủ chống phishing. Kẻ tấn công có thể giả tên hiển thị của SMS hoặc email. Nên khuyến khích người dùng mở ứng dụng/website từ đường truy cập tin cậy thay vì bấm liên kết không rõ nguồn.

## 12. Runbook khi kênh gửi MFA bị gián đoạn

Khi nhiều người dùng báo không nhận mã, đội vận hành nên giải quyết theo trình tự:

1. **Xác định phạm vi:** SMS, thoại, email hay push; khu vực/nhà mạng, nhóm tài khoản, phiên bản ứng dụng.
2. **Phân loại lỗi:** challenge không được tạo, queue tồn, API gửi lỗi, delivery không chắc chắn hay verifier từ chối mã?
3. **Đo thời gian:** kiểm tra p95/p99 và tuổi queue so với TTL, không chỉ HTTP success.
4. **Bảo vệ hệ thống:** áp quota, ngăn resend storm, theo dõi khả năng lạm dụng và khóa quyền quản trị provider nếu bị nghi lộ.
5. **Chuyển tuyến nếu có:** chỉ sang provider/route đã phê duyệt, giữ nguyên chính sách xác thực, rate limit và replay.
6. **Hỗ trợ người dùng:** công bố trạng thái sự cố chính xác, hướng dẫn phương tiện dự phòng mạnh đã đăng ký và recovery có kiểm soát.
7. **Không hạ chuẩn:** không tự tắt MFA, không gửi mã đến địa chỉ mới chưa xác minh, không chấp nhận challenge hết hạn.
8. **Phục hồi và rà soát:** theo dõi backlog khi provider hồi phục, hủy gửi thông điệp đã hết hạn, kiểm tra mã đến trễ và hoàn thiện phân tích nguyên nhân gốc.

**Tình huống phân biệt:** nếu provider đã phục hồi nhưng hàng đợi còn 10 phút thông điệp cũ, không nên xả toàn bộ mã đã hết hạn tới điện thoại người dùng. Điều đó tạo nhiễu, tăng số lần nhập mã sai và có thể làm tổn hại niềm tin vào thông báo xác thực. Cần xử lý **stale queue item** theo TTL/challenge state trước khi tiếp tục gửi.

## 13. Ma trận kiểm thử trước khi triển khai

Các bài kiểm tra nên thực hiện trong **môi trường lab**, dùng tài khoản/địa chỉ được cấp phép và một provider giả lập hoặc sandbox khi có thể. Không cần phát SMS/cuộc gọi thật hàng loạt.

| Kịch bản | Mô phỏng | Kết quả mong đợi |
| --- | --- | --- |
| **Giao nhận nhanh** | Thông điệp đến và người dùng trả lời trong TTL. | Challenge chỉ verified sau khi bằng chứng hợp lệ. |
| **Provider timeout** | API không trả phản hồi nhưng yêu cầu có thể đã được nhận. | Hệ thống không giả định chưa gửi; retry có giới hạn và có thể trùng. |
| **Giao nhận trễ** | Mã đến sát thời điểm hết hạn. | Verifier kiểm tra đúng thời hạn, không kéo dài vô điều kiện. |
| **Đến sau khi hết hạn** | Tin đến khi challenge đã `EXPIRED`. | Mã bị từ chối; UI hướng dẫn tạo yêu cầu hợp lệ mới. |
| **Mất tin** | Provider báo lỗi hoặc thiết bị không nhận. | Không tự xác thực thành công; có retry/fallback theo policy. |
| **Đến trùng** | Hai bản tin cùng challenge xuất hiện. | Không tạo hai lần sử dụng OTP, chống replay. |
| **Đến đảo thứ tự** | Tin mới đến trước tin cũ. | Chỉ mã còn hiệu lực theo chính sách được chấp nhận. |
| **Gửi lại liên tục** | Người dùng bấm nhiều lần, mạng retry. | Quota, cooldown, idempotency và chống phí bất thường. |
| **Sai OTP liên tiếp** | Nhập mã giả định sai nhiều lần trong giới hạn test. | Rate limit, thông báo an toàn, không tiết lộ mã đúng. |
| **Gửi chéo challenge** | Dùng mã của phiên hoặc tài khoản A ở phiên B. | Bị từ chối nếu không đúng ràng buộc. |
| **Push không có phản hồi** | Provider nhận request nhưng app offline. | Challenge vẫn pending/expired, không được xem là approved. |
| **Provider mất dịch vụ** | Cắt adapter SMS/push trong lab. | Chuyển tuyến/method được phép, không tự bỏ MFA. |
| **Cùng hạ tầng bị lỗi** | Hai provider cùng phụ thuộc một điểm chung. | Phát hiện failover vô hiệu; dùng recovery đã kiểm soát. |
| **Delivery receipt đến muộn** | Callback delivered sau `VERIFIED` hoặc `EXPIRED`. | Không thay đổi sai trạng thái xác thực. |
| **Thay số/địa chỉ** | Yêu cầu chuyển mã sang đích mới. | Đòi quy trình xác minh cập nhật yếu tố, không tự gửi. |
| **Khôi phục hợp lệ** | Người dùng mất thiết bị nhưng có yếu tố dự phòng. | Truy cập hợp lệ theo mức bảo đảm, ghi log thay đổi. |

Tối thiểu nên có các phép thử **đúng – sai – hết hạn – gửi trùng – đảo thứ tự – mất provider – khôi phục**. Kiểm thử giao nhận không thay thế đánh giá bảo mật của phương thức, nhất là khả năng chống phishing và tính độc lập của yếu tố.

## 14. Ba tình huống để ra quyết định

### Tình huống A – SMS đến sau 95 giây

Dịch vụ đặt TTL 120 giây. Hàng đợi mất 50 giây, nhà cung cấp mất thêm 45 giây, người dùng cần 35 giây để mở tin và nhập mã.

**Phân tích:** tổng thời gian là `50+45+35=130` giây, vượt TTL 120 giây. Mã bị từ chối là điều đúng theo thời hạn, nhưng trải nghiệm cho thấy hệ thống không đáp ứng tốt đuôi độ trễ.

**Hướng xử lý:** giảm thời gian chờ ở queue, xác minh routing/provider, hướng dẫn gửi lại có giới hạn hoặc cung cấp phương thức khác. Không tự kéo TTL lên vô hạn.

### Tình huống B – Hai nhà cung cấp SMS cùng thất bại

Đội vận hành chuyển từ SMS gateway A sang B nhưng tin nhắn vẫn không tới người dùng thuộc cùng một nhà mạng.

**Phân tích:** A và B có thể dùng chung tuyến hoặc lỗi nằm ở nhà mạng đích. Đã thay nhà cung cấp **không đồng nghĩa** thay được miền thất bại.

**Hướng xử lý:** rà soát tuyến thực tế, không liên tục gửi thêm mã, dùng phương thức dự phòng độc lập đã đăng ký hoặc quy trình khôi phục phù hợp.

### Tình huống C – Push liên tục khi người dùng không đăng nhập

Người dùng nhận nhiều thông báo yêu cầu xác nhận trong đêm, nhưng vẫn có kết nối Internet tốt.

**Phân tích:** đây không nhất thiết là lỗi giao nhận; có thể là **MFA fatigue** hoặc hoạt động đăng nhập trái phép. Tăng độ tin cậy của push delivery không giải quyết đúng mối đe dọa.

**Hướng xử lý:** từ chối yêu cầu không do mình khởi tạo, báo sự kiện, kiểm tra đăng nhập/credential và xem xét cơ chế ràng buộc thử thách, số đối chiếu hoặc phương thức mật mã chống phishing.

## 15. Checklist thiết kế và vận hành

- [ ] Phân biệt **yêu cầu gửi**, **provider accepted**, **delivery** và **challenge verified**.
- [ ] Có TTL được verifier kiểm soát, rõ thời điểm bắt đầu và điều kiện hủy.
- [ ] Đã định nghĩa chính sách gửi lại: **cùng mã** hay **mã mới làm hết hiệu lực mã cũ**.
- [ ] Có xử lý thông điệp mất, trùng, đến muộn, đảo thứ tự và callback muộn.
- [ ] OTP/challenge ràng buộc với tài khoản, phiên và mục đích; có chống replay.
- [ ] Có giới hạn nhập sai, số lần tạo mã, resend, retry và chi phí gửi.
- [ ] Có giám sát p95/p99, tuổi queue, lỗi tuyến và xác thực thành công thực tế.
- [ ] Đã phân tích phụ thuộc nhà cung cấp, nhà mạng, nền tảng push, vùng triển khai và các điểm thất bại chung.
- [ ] Có failover đúng chính sách hoặc phương thức dự phòng **không hạ mức bảo đảm**.
- [ ] Quy trình khôi phục/thay số/thay thiết bị có xác minh danh tính và audit.
- [ ] Người dùng được hướng dẫn an toàn, có khả năng tiếp cận và không bị khuyến khích gửi mã liên tục.
- [ ] Không ghi mã OTP, seed, token, nội dung nhạy cảm hoặc địa chỉ liên lạc đầy đủ vào log thông thường.
- [ ] Có kiểm thử sự cố bằng môi trường được phép và kế hoạch xử lý backlog khi dịch vụ khôi phục.

## 16. Câu hỏi tự đánh giá và tài liệu tham khảo

**Câu hỏi ôn tập:**

1. Vì sao HTTP 200 từ API gửi SMS không chứng minh người dùng đã nhận OTP?
2. Độ trễ hàng đợi và thời gian người dùng nhập mã ảnh hưởng TTL thế nào?
3. Tin nhắn đến sai thứ tự gây lỗi gì nếu gửi lại luôn tạo mã mới?
4. Vì sao không được dùng delivery receipt thay cho xác minh mã?
5. Hai nhà cung cấp SMS khác nhau có chắc chắn độc lập trước mọi sự cố không?
6. Retry khi provider timeout có thể tạo duplicate như thế nào?
7. Cần giữ những giới hạn nào khi failover sang nhà cung cấp khác?
8. Vì sao tắt MFA trong outage có thể khiến sự cố tính sẵn sàng trở thành sự cố bảo mật?
9. Những khác biệt quan trọng giữa mã SMS có thể chuyển tiếp và một authenticator WebAuthn là gì?
10. Cần quan sát những metric nào để phân biệt lỗi provider, lỗi verifier và người dùng từ bỏ đăng nhập?
11. Vì sao email OTP không nên mặc định được coi là một yếu tố MFA độc lập đủ mạnh?
12. Khi provider khôi phục nhưng hàng đợi chứa nhiều mã hết hạn, phải xử lý ra sao?

**Tài liệu tham khảo:**

- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): cơ chế xác thực ngoài băng, giới hạn kênh liên lạc, yêu cầu bảo đảm và quản lý phương tiện.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): SMS, email, push, phishing, thiết kế khôi phục và xử lý thất bại.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): rate limiting, phản hồi xác thực và bảo vệ khỏi lạm dụng.
- [CISA – Multifactor Authentication](https://www.cisa.gov/mfa): lựa chọn MFA và thúc đẩy phương thức chống phishing.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): phương thức mật mã giảm phụ thuộc thông điệp mã có thể chuyển tiếp.

**Kết luận:** xác thực qua SMS, thoại, email hoặc push phụ thuộc vào một chuỗi hệ thống bất đồng bộ. Thông điệp có thể chậm, mất, lặp hoặc đảo thứ tự; nhà cung cấp có thể gián đoạn ngay khi người dùng cần xác thực. Thiết kế đúng phải **giữ ranh giới giữa giao nhận và xác minh**, xử lý challenge có thời hạn và trạng thái nhất quán, giới hạn retry/lạm dụng, giám sát độ trễ đầu cuối và chuẩn bị phương thức dự phòng đủ mạnh. **Không vì kênh không hoạt động mà tự coi người dùng đã được xác thực.**
