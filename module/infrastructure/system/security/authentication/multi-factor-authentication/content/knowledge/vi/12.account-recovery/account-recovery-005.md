# Tài khoản truy cập khẩn cấp và kiểm soát việc sử dụng

Hệ thống quản lý danh tính trung tâm ngừng hoạt động. Nhân viên không thể đăng nhập, quản trị viên cũng không vào được trang cấu hình để sửa lỗi, trong khi chính trang cấu hình lại yêu cầu MFA qua hệ thống đang gặp sự cố. Tổ chức có thể cần một **đường truy cập khẩn cấp** để khôi phục năng lực vận hành. Tuy nhiên, nếu đường này chỉ cần một mật khẩu được nhiều người biết, không có cảnh báo hay quy trình thu hồi, nó sẽ trở thành cửa hậu giá trị cao cho kẻ tấn công.

**Tài khoản truy cập khẩn cấp** (*emergency access account*, thường gọi *break-glass account*) là một danh tính hoặc cơ chế quyền truy cập được chuẩn bị trước cho tình huống không thể sử dụng quy trình quản trị bình thường. Mục tiêu không phải “bỏ qua mọi bảo mật” mà là **duy trì một con đường phục hồi được giới hạn, bảo vệ, giám sát và kiểm chứng** ngay cả khi một thành phần xác thực trọng yếu không khả dụng.

Bài thuộc chương **Khôi phục quyền truy cập** của mô-đun `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan. Phạm vi là **bảo mật tổng quát**, độc lập với ngôn ngữ lập trình, nền tảng hoặc nhà cung cấp danh tính.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tài khoản khẩn cấp với tài khoản quản trị hằng ngày, quyền nâng tạm thời và khôi phục tài khoản cá nhân.
2. Xác định **điểm lỗi chung** khiến một phương án khẩn cấp mất tác dụng khi IdP, MFA, mạng hoặc kho bí mật gặp sự cố.
3. Chọn quyền, phương thức xác thực và cách bảo quản thông tin khẩn cấp theo mô hình rủi ro.
4. Thiết kế quy trình **kích hoạt → sử dụng → giám sát → đóng quyền → hậu kiểm**.
5. Kiểm soát việc lạm dụng bằng phân tách nhiệm vụ, cảnh báo độc lập, dấu vết kiểm toán và xử lý phiên/credential sau sử dụng.
6. Lập kế hoạch diễn tập và kiểm thử thực tế mà không tạo thêm cửa hậu hoặc ảnh hưởng ngoài ý muốn.

## 2. Truy cập khẩn cấp khác khôi phục tài khoản thông thường

| Cơ chế | Mục tiêu | Tình huống | Đặc điểm kiểm soát |
| --- | --- | --- | --- |
| **Khôi phục tài khoản cá nhân** | Trả quyền truy cập cho đúng người đã mất trình xác thực | Mất điện thoại, quên mật khẩu, mất passkey | Xác minh chủ tài khoản, đăng ký yếu tố mới, thu hồi yếu tố cũ |
| **Phương thức MFA dự phòng** | Đăng nhập bằng một trình xác thực khác đã đăng ký | Khóa chính hỏng, điện thoại hết pin | Nên đáp ứng yêu cầu bảo đảm; không nhất thiết phải tạo ngoại lệ |
| **Nâng quyền theo yêu cầu** (*JIT/PAM*) | Dùng quyền đặc quyền trong một thời gian giới hạn | Công việc quản trị đã lên kế hoạch | Phê duyệt, MFA, thời hạn, giám sát theo hệ thống bình thường |
| **Tài khoản truy cập khẩn cấp** | Khôi phục hệ thống khi đường quản trị bình thường không khả dụng | IdP/MFA gián đoạn, cấu hình IAM làm mất quyền quản trị | Độc lập đủ mức với điểm lỗi, quản lý bí mật, chỉ dùng đúng mục đích, cảnh báo và hậu kiểm |

Một người mất điện thoại nhưng còn khóa FIDO2 dự phòng thường nên **dùng khóa dự phòng**, không kích hoạt tài khoản break-glass. Ngược lại, khi toàn bộ hệ thống IAM không thể cấp quyền hoặc phê duyệt JIT, cần đánh giá xem cơ chế khẩn cấp có thể hoạt động **không dựa vào chính hệ thống đang hỏng** hay không.

**Break-glass không đồng nghĩa “tắt MFA”.** Có thể thiết kế đường khẩn cấp sử dụng trình xác thực độc lập và có bảo vệ mạnh. Nếu một hệ thống buộc phải sử dụng phương thức yếu hơn trong sự cố, cần ghi nhận quyết định rủi ro và áp dụng biện pháp bù; không được coi phương thức ấy tự động tương đương MFA chống phishing.

## 3. Vẽ ranh giới phụ thuộc trước khi tạo tài khoản

Một tài khoản khẩn cấp vô dụng nếu muốn sử dụng nó phải đăng nhập vào kho mật khẩu nằm sau IdP đang lỗi, nhận OTP qua điện thoại không có sóng, hoặc chờ phê duyệt từ một ứng dụng chỉ truy cập được qua chính mạng đang gián đoạn.

```mermaid
flowchart TD
    I["Sự cố: IdP/MFA chính không hoạt động"] --> N["Đường quản trị thông thường bị chặn"]
    N --> R["Cần khôi phục quyền quản trị thiết yếu"]
    R --> A{"Đường khẩn cấp phụ thuộc cùng IdP/MFA?"}
    A -->|Có| F["Nguy cơ không thể sử dụng khi cần"]
    A -->|Không, đã kiểm thử| B["Xác thực khẩn cấp bằng cơ chế độc lập phù hợp"]
    B --> C["Chỉ truy cập điểm phục hồi và quyền cần thiết"]
    C --> D["Giám sát qua kênh độc lập"]
    D --> E["Khôi phục dịch vụ, thu hồi phiên/credential và hậu kiểm"]
```

### Bảng kiểm tra điểm lỗi chung

| Thành phần | Câu hỏi cần kiểm chứng |
| --- | --- |
| **IdP hoặc liên kết danh tính** | Tài khoản khẩn cấp có phụ thuộc vào đăng nhập liên kết đang lỗi không? |
| **MFA** | Nếu dịch vụ OTP/push hoặc điện thoại hết khả dụng, còn phương thức xác thực độc lập không? |
| **Kho quản lý mật khẩu/bí mật** | Người được phép có lấy được credential khi SSO, Internet hoặc vault bị lỗi không? |
| **PAM/JIT** | Cơ chế yêu cầu cấp quyền có cần đúng hệ thống đang ngừng hoạt động không? |
| **Thiết bị quản trị** | Có thiết bị và phương thức kết nối đáp ứng chính sách khi đội vận hành ở xa không? |
| **Mạng và DNS** | Có đường truy cập phục hồi được thiết kế hợp lệ khi đường thường lệ không khả dụng không? |
| **Kênh phê duyệt** | Người phê duyệt hoặc hệ thống ticket có thể không liên lạc được trong sự cố không? |
| **Nhật ký/cảnh báo** | Có thể ghi nhận sử dụng dù IdP/SIEM chính không hoạt động không? |
| **Nguồn lực con người** | Nếu chỉ một người giữ khóa và họ vắng mặt thì phương án còn hoạt động không? |

**Độc lập ở đây là độc lập với điểm lỗi cần khắc phục**, không có nghĩa bỏ tất cả biện pháp bảo vệ. Một tài khoản cloud-local có thể giúp xử lý lỗi federation của một hệ thống, nhưng không giúp khi chính control plane của dịch vụ cloud không khả dụng. Phải xác định tình huống mà mỗi đường khẩn cấp thực sự bao phủ.

## 4. Xác định rõ tình huống nào được phép kích hoạt

Không phải mọi lỗi đăng nhập đều đủ điều kiện mở quyền khẩn cấp. Tổ chức nên định nghĩa những tình huống có thể kích hoạt, ví dụ:

- Toàn bộ hoặc một phần hệ thống xác thực tập trung bị gián đoạn khiến quản trị viên không thể khôi phục bằng quyền bình thường.
- Cấu hình quyền/IAM bị thay đổi sai, làm mất toàn bộ đường quản trị hợp lệ.
- Dịch vụ MFA hoặc cơ chế phê duyệt đặc quyền gặp sự cố, không có phương án dự phòng đủ bảo đảm.
- Tình huống khẩn cấp cần thao tác phục hồi thiết yếu, sau khi các đường thông thường đã được đánh giá không thể sử dụng đúng thời hạn vận hành.

Không sử dụng chỉ vì **muốn tiết kiệm thời gian**, không nhớ passkey cá nhân, không muốn xin JIT hoặc muốn tránh hệ thống ghi log.

### Quyết định dựa trên nhiệm vụ phục hồi

Trước khi sử dụng, người chịu trách nhiệm nên xác định:

1. **Sự cố là gì?** Có mã incident, triệu chứng và phạm vi ảnh hưởng nào?
2. **Cần khôi phục chức năng gì?** Mở lại IdP, sửa liên kết federation, khôi phục nhóm quản trị hay xử lý kho bí mật?
3. **Các đường bình thường nào đã không khả dụng?** Có fallback đủ mạnh khác chưa?
4. **Ai được thực hiện?** Có danh sách người được huấn luyện và cơ chế xác minh quyền yêu cầu không?
5. **Phạm vi và thời gian dự kiến** cần được giới hạn thế nào? Khi nào phải dừng?
6. **Kế hoạch quay lại trạng thái an toàn** gồm những bước nào?

Mục tiêu là mở **đúng con đường cần thiết để cứu hệ thống**, không mở toàn bộ quyền quản trị cho mọi công việc.

## 5. Mô hình đe dọa đối với tài khoản khẩn cấp

Tài khoản khẩn cấp là mục tiêu hấp dẫn vì có thể tồn tại lâu, ít được dùng và có quyền phục hồi hệ thống. Những đường tấn công thường liên quan:

| Nguy cơ | Cách xảy ra ở mức khái niệm | Kiểm soát chính |
| --- | --- | --- |
| **Lộ thông tin xác thực** | Mật khẩu/seed nằm trong tài liệu hoặc chat, nhiều người biết | Bảo quản bí mật chặt, phân quyền, kiểm toán truy cập, thay credential sau lộ |
| **Lạm dụng nội bộ** | Người có quyền sử dụng tài khoản ngoài sự cố hợp lệ | Phân tách nhiệm vụ, yêu cầu lý do, cảnh báo tức thời, hậu kiểm |
| **Tài khoản không dùng bị bỏ quên** | Quyền thay đổi mà không ai kiểm tra, credential hết hạn hoặc không còn truy cập được | Owner rõ, kiểm kê và diễn tập định kỳ |
| **MFA không độc lập** | Trình xác thực phụ thuộc cùng IdP/MFA đang lỗi | Xem xét failure domain và thử trong kịch bản gián đoạn |
| **Phụ thuộc một cá nhân** | Người duy nhất giữ khóa vắng mặt | Dự phòng có kiểm soát, tránh dùng bí mật chia sẻ không truy vết |
| **Quyền quá rộng** | Có thể thay mọi dữ liệu, cấp nhiều tài khoản và tắt audit | Quyền tối thiểu đủ cứu, kiểm soát thao tác, điều tra thay đổi |
| **Phiên còn tồn tại sau sự cố** | Cookie/refresh token sống tiếp dù đã cất lại khóa | Thu hồi phiên và rà soát token, quyền tạo mới |
| **Bỏ qua giám sát** | Logging chỉ chạy trong hệ thống đang lỗi | Kênh cảnh báo độc lập, lưu bằng chứng an toàn theo khả năng |
| **Quy trình khẩn cấp thành lối đi thường xuyên** | Nhân viên dùng break-glass thay PAM/JIT | Giám sát tần suất, kiểm tra incident, chế tài/quy trình phù hợp |

**Mối nguy lớn nhất không phải lúc nào cũng là mật khẩu bị đoán.** Có thể tài khoản được bảo vệ bằng khóa tốt nhưng quy trình lấy khóa lại quá dễ, quyền quá rộng, hoặc không ai phát hiện một lần dùng bất thường.

## 6. Thiết kế danh tính và phạm vi quyền

### 6.1. Tách khỏi tài khoản làm việc hằng ngày

Không nên sử dụng chính tài khoản quản trị cá nhân để làm đường khẩn cấp duy nhất nếu tài khoản ấy phụ thuộc hoàn toàn vào hệ thống đang phải khôi phục. Cũng không nên dùng tài khoản break-glass để xem email, duyệt web hoặc thực hiện công việc thường lệ.

Một thiết kế có thể gồm:

- **Tài khoản/danh tính khẩn cấp riêng** ở đúng hệ thống cần cứu.
- **Quyền được tài liệu hóa** để thực hiện thao tác phục hồi cụ thể.
- **Bản ghi chủ sở hữu, người bảo quản credential và người giám sát** riêng biệt khi có thể.
- **Nhiều phương án độc lập** cho trường hợp mất một khóa hoặc vắng một người, tránh một điểm lỗi đơn lẻ.
- **Quy trình đóng và kiểm tra phiên** sau mỗi lần sử dụng.

Một số tổ chức chuẩn bị **hai phương án truy cập khẩn cấp độc lập** để dự phòng. Đây là mô hình thực hành cần đánh giá theo môi trường, **không phải số lượng bắt buộc cho mọi hệ thống**. Dự phòng tăng tính sẵn sàng nhưng cũng tăng số credential và đường truy cập phải bảo vệ.

### 6.2. Quyền tối thiểu nhưng đủ phục hồi

Nguyên tắc **least privilege** trong tình huống khẩn cấp không có nghĩa cắt quyền đến mức không thể sửa IAM. Nó nghĩa là **chỉ giữ những quyền thực sự cần cho các kịch bản phục hồi đã định**.

Ví dụ:

| Nhiệm vụ | Quyền có thể cần | Quyền nên tránh nếu không phục vụ phục hồi |
| --- | --- | --- |
| Sửa cấu hình IdP/federation | Quản trị cấu hình định danh cần thiết | Đọc nội dung dữ liệu kinh doanh của mọi ứng dụng |
| Khôi phục nhóm quản trị | Quản lý một tập quyền/nhóm nhất định | Tạo hàng loạt API key không có kiểm soát |
| Khôi phục dịch vụ quản lý khóa | Quyền phục hồi đã xác định của dịch vụ | Xuất bí mật hàng loạt ngoài phạm vi incident |
| Mở lại một đường quản trị | Thao tác để khôi phục cơ chế bình thường | Để lại quyền khẩn cấp đã mở rộng vĩnh viễn |

Nếu hệ thống chỉ cung cấp **vai trò quản trị rất rộng** cho nhiệm vụ phục hồi, phải nhận diện đây là rủi ro còn lại và tăng bảo vệ credential, giám sát, phạm vi sử dụng. **Không giả vờ rằng tài khoản toàn quyền là “ít quyền” chỉ vì hiếm khi đăng nhập.**

### 6.3. Không dùng một danh tính chia sẻ không kiểm soát

Trong hệ thống hỗ trợ, có thể ưu tiên **định danh khẩn cấp riêng cho từng người có trách nhiệm** để giữ khả năng quy trách nhiệm. Nếu buộc dùng một tài khoản chung vì giới hạn nền tảng, phải tạo cơ chế ghi nhận **người được phép tiếp nhận credential, người thực hiện, thời điểm, phiên và ticket** bên ngoài tài khoản đó.

Không lưu chung mật khẩu trong wiki hoặc chat để tất cả nhân viên tự đăng nhập. Một credential dùng chung không tự tạo được attribution; việc ghi audit chỉ có account ID không đủ xác định ai đã sử dụng.

## 7. Chọn phương thức xác thực khẩn cấp và tính độc lập

**MFA vẫn nên được ưu tiên khi nó có thể hoạt động độc lập với hệ thống bị lỗi.** Mấu chốt là đánh giá đường phụ thuộc thực tế:

| Phương án | Điểm mạnh | Rủi ro/điều kiện |
| --- | --- | --- |
| **Khóa bảo mật FIDO2 gắn với tài khoản khẩn cấp** | Xác thực mật mã chống phishing, có thể yêu cầu tương tác/PIN | Cần hỗ trợ ở đường đăng nhập khẩn cấp; phải bảo quản khóa và có phương án khi khóa hỏng/mất |
| **Passkey gắn thiết bị phục hồi** | Có thể dùng cơ chế bảo vệ khóa và xác minh người dùng cục bộ | Phụ thuộc thiết bị và nền tảng; thiết bị có thể không sẵn khi cần |
| **TOTP ngoại tuyến đã đăng ký** | Không cần mạng để tạo mã | Vẫn phụ thuộc seed và verifier, có rủi ro phishing; không tương đương FIDO2 |
| **Mật khẩu dài, ngẫu nhiên được bảo quản nghiêm ngặt** | Có thể hỗ trợ một số đường địa phương khi MFA không hoạt động | **Chỉ một yếu tố**; cần biện pháp bù và quyết định rủi ro minh bạch |
| **Recovery material lưu ngoại tuyến có kiểm soát** | Có thể giảm phụ thuộc vào vault trực tuyến | Cần chống lộ, mất mát, mở trái phép và phải diễn tập cách dùng |

Không dùng một mã SMS hoặc phê duyệt push từ **chính hệ thống MFA đang gián đoạn** làm điều kiện duy nhất để cứu hệ thống đó. Tương tự, nếu lấy khóa trong password manager bắt buộc SSO qua IdP lỗi thì đường khẩn cấp vẫn bị chặn.

Một khóa FIDO2 với xác minh người dùng phù hợp có thể mang mức bảo đảm tốt, nhưng cần đối chiếu **khả năng thực tế của trình xác thực và verifier**. Việc “có khóa cứng” không tự chứng minh một hệ thống đáp ứng mọi yêu cầu MFA/tiêu chuẩn.

### Nếu bắt buộc có ngoại lệ khỏi MFA thường lệ

Với một số hệ thống cũ, đường khôi phục chỉ cho phép password/local login. Khi đó:

1. Ghi nhận đây là **ngoại lệ có rủi ro**, không tuyên bố đạt mức MFA tương đương.
2. Bảo vệ credential bằng lưu giữ và kiểm soát truy cập mạnh.
3. Hạn chế điểm truy cập, mạng/thiết bị và hành động theo khả năng hệ thống.
4. Giám sát tức thời, yêu cầu lý do/approval hoặc hậu kiểm độc lập phù hợp.
5. Giảm tối đa thời gian sử dụng và xử lý mọi phiên/quyền tạo ra.
6. Có kế hoạch cải tiến hoặc thay thế đường phục hồi yếu khi khả thi.

**Bỏ MFA không phải mặc định hợp lệ**: những hệ thống chịu quy định có thể không cho phép loại ngoại lệ này. Trong trường hợp đó cần giải pháp phục hồi đáp ứng yêu cầu bắt buộc, không tự coi một biện pháp bù là đủ về tuân thủ.

## 8. Bảo quản credential khẩn cấp

Bí mật dùng cho tài khoản khẩn cấp cần vừa **khó bị lộ**, vừa **lấy được khi hạ tầng thông thường không hoạt động**. Đây là bài toán cân bằng an toàn và khả dụng.

### Nguyên tắc

- Có **danh sách người được ủy quyền** lấy hoặc sử dụng credential, được rà soát khi thay đổi nhân sự.
- Chỉ cấp quyền truy cập khi có lý do hợp lệ; lưu lịch sử lấy và bàn giao.
- Đặt bí mật trong **kho hoặc phương tiện bảo vệ** phù hợp: giải pháp quản lý bí mật có đường khẩn cấp độc lập, thiết bị/khóa được niêm phong, hoặc giải pháp offline có kiểm soát.
- Không lưu mật khẩu, seed OTP, recovery codes hoặc private keys trong email, ticket, bảng tính chia sẻ hay mã nguồn.
- Phân tách thông tin/phương tiện cần thiết khi phù hợp, tránh một người có thể bí mật kích hoạt mà không ai biết.
- Có phương án **credential dự phòng** khi một phương tiện bị hỏng/mất hoặc người giữ credential vắng mặt.
- Định kỳ xác minh quyền lấy credential, tình trạng phương tiện và **khả năng sử dụng thật**, không chỉ thấy “có tài liệu”.

### Kiểm soát hai người

**Two-person control** có thể yêu cầu hai cá nhân được ủy quyền tham gia mở niêm phong, phê duyệt hoặc tiếp nhận bí mật. Điều này giảm nguy cơ lạm dụng một mình, nhưng nếu quy trình yêu cầu hai người mà cả hai đều không thể liên lạc trong sự cố, phương án phục hồi sẽ thất bại.

Vì vậy cần quy định:

- Trường hợp nào bắt buộc **phê duyệt trước**; trường hợp nào cho phép kích hoạt khẩn cấp và **rà soát ngay sau** vì việc chờ duyệt tạo rủi ro vận hành nghiêm trọng.
- Kênh liên lạc/phê duyệt **độc lập với hạ tầng đang lỗi**.
- Cách ghi nhận danh tính người thực hiện ngay cả khi dịch vụ ticket/SSO không hoạt động.
- Mốc thời gian phải thông báo và người nhận cảnh báo.

Không có một quy tắc “mọi sự cố đều phải có hai chữ ký trước khi đăng nhập” phù hợp mọi môi trường. Mục tiêu là giảm lạm dụng **mà không vô hiệu đường cứu hệ thống**.

## 9. Quy trình sử dụng: từ kích hoạt đến đóng quyền

```mermaid
flowchart TD
    A["Phát hiện sự cố chặn quyền quản trị bình thường"] --> B["Phân loại mức độ và kịch bản được phép"]
    B --> C{"Có đường bình thường/dự phòng đủ điều kiện?"}
    C -->|Có| N["Dùng quy trình thông thường, không kích hoạt break-glass"]
    C -->|Không| D["Kích hoạt thủ tục khẩn cấp, xác minh người thực hiện"]
    D --> E["Phê duyệt/ghi nhận theo khả năng và chính sách"]
    E --> F["Truy xuất credential có kiểm soát"]
    F --> G["Đăng nhập qua đường khẩn cấp được phép"]
    G --> H["Giám sát và chỉ làm việc phục hồi"]
    H --> I["Xác minh dịch vụ bình thường đã phục hồi"]
    I --> J["Thoát phiên, thu hồi/đổi credential và quyền tạm"]
    J --> K["Rà soát log, thay đổi, phiên/token, báo cáo và diễn tập cải tiến"]
```

### Runbook 12 bước

**Bước 1 — Công bố sự cố và phạm vi.** Tạo incident ID khi hệ thống quản lý sự cố khả dụng; nếu không, sử dụng cơ chế ghi nhận thay thế đã được phê duyệt. Nêu rõ ảnh hưởng, người chỉ huy và mục tiêu khôi phục.

**Bước 2 — Xác nhận điều kiện kích hoạt.** Chứng minh đường quản trị bình thường không khả dụng hoặc không đáp ứng yêu cầu phục hồi, tránh dùng break-glass vì thuận tiện.

**Bước 3 — Xác minh người thực hiện.** Kiểm tra người trong danh sách được ủy quyền theo cơ chế độc lập; không chỉ tin cuộc gọi hoặc email tự nhận là quản trị viên.

**Bước 4 — Thực hiện phê duyệt/ghi nhận cần thiết.** Áp dụng quy tắc phê duyệt, two-person control hoặc quy trình hậu kiểm đã xác định trước cho mức độ sự cố; ghi lại lý do nếu phải dùng đường dự phòng.

**Bước 5 — Truy xuất credential.** Lấy từ kho/phương tiện được bảo vệ, theo quy tắc bàn giao. Không chép secret vào ticket để mọi người cùng nhìn thấy.

**Bước 6 — Kiểm tra điểm đến.** Chỉ đăng nhập endpoint quản trị đã xác định trước, qua kết nối và thiết bị phù hợp. Tránh truy cập đường dẫn do người lạ gửi trong lúc hỗn loạn.

**Bước 7 — Bắt đầu phiên có giám sát.** Ghi thời điểm, tài khoản, người thao tác, hệ thống đích và incident ID; phát cảnh báo qua kênh độc lập nếu khả thi.

**Bước 8 — Chỉ thực hiện tác vụ khôi phục.** Ưu tiên sửa cấu hình/khôi phục quyền bình thường. Không tận dụng quyền khẩn cấp để làm thay đổi nghiệp vụ không liên quan.

**Bước 9 — Kiểm tra trạng thái dịch vụ.** Xác minh ít nhất một đường quản trị bình thường và phương thức MFA yêu cầu đã hoạt động trở lại. Không kết luận “phục hồi” chỉ vì tài khoản break-glass đăng nhập được.

**Bước 10 — Kết thúc truy cập khẩn cấp.** Đăng xuất, thu hồi phiên và refresh token liên quan nếu có; hủy quyền/credential tạm được tạo, xử lý thay đổi cấu hình ngoài phạm vi.

**Bước 11 — Bảo vệ lại credential.** Đánh giá mức phơi lộ trong lần dùng; thay/rotate mật khẩu hoặc vật liệu bí mật khi chính sách yêu cầu, bảo đảm bản dự phòng và tài liệu được cập nhật. **Không tự vô hiệu phương án khẩn cấp duy nhất trước khi có phương án mới đã kiểm tra.**

**Bước 12 — Hậu kiểm và đóng sự cố.** Đối chiếu hoạt động thực tế với mục tiêu đã duyệt, kiểm tra quyền mới, phiên tồn đọng, audit và thông báo; ghi điều cần cải tiến cho lần sau.

**Trọng tâm:** quyền được dùng trong sự cố phải **có chủ, có phạm vi, có kết thúc**. Nếu hệ thống chưa thể thu hồi tức thời, cần nêu rõ giới hạn và biện pháp giám sát/giảm rủi ro tới khi đóng quyền.

## 10. Giám sát độc lập và truy vết

Một tài khoản khẩn cấp bình thường **hầu như không được sử dụng**. Vì vậy mọi lần sử dụng hoặc thay đổi credential của tài khoản này đáng được coi là sự kiện bảo mật cần chú ý.

### Cảnh báo nên phát sinh khi nào?

- Có đăng nhập thành công hoặc thất bại bất thường vào tài khoản khẩn cấp.
- Credential được thay đổi, reset, hoặc thêm/xóa yếu tố MFA.
- Quyền, phạm vi, người bảo quản hoặc cấu hình tài khoản thay đổi.
- Bắt đầu phiên quản trị ngoài thời điểm/kịch bản được ghi nhận.
- Tạo thêm tài khoản quản trị, API key, cơ chế truy cập lâu dài hoặc thay đổi cấu hình log.
- Tài khoản hoạt động sau khi sự cố đã được thông báo kết thúc.

### Điều kiện giám sát đáng tin

| Yêu cầu | Ý nghĩa |
| --- | --- |
| **Kênh nhận cảnh báo độc lập** | Nếu IdP hoặc SIEM chính hỏng, vẫn có nơi ghi nhận/nhận biết sử dụng khi khả thi |
| **Không phụ thuộc hoàn toàn tài khoản bị giám sát** | Người dùng break-glass không nên dễ dàng xóa mọi bằng chứng về chính mình |
| **Chống sửa đổi nhật ký** | Hạn chế sửa/xóa log, có cơ chế lưu và kiểm tra toàn vẹn theo kiến trúc |
| **Quy kết người thực hiện** | Có liên kết giữa incident, người được ủy quyền và phiên; nhất là với tài khoản dùng chung |
| **Quyền riêng tư và bí mật** | Không ghi mật khẩu, recovery code, seed OTP, session cookie hoặc token thô |
| **Hậu kiểm bắt buộc** | Mỗi lần dùng được đối chiếu với sự cố và thay đổi đã thực hiện |

Đừng để kiểm soát giám sát tạo **vòng phụ thuộc cứng**: nếu hệ thống cảnh báo ngoại tuyến thì không được mặc định chặn mọi khả năng cứu hệ thống trừ khi chính sách và mức rủi ro thực sự yêu cầu. Cần có phương án ghi nhận sự kiện khi kênh chính không hoạt động.

## 11. Xử lý phiên và quyền tồn đọng sau khi dùng

Đóng ứng dụng hoặc cất khóa bảo mật **không mặc nhiên kết thúc mọi quyền đã cấp**. Hệ thống có thể duy trì:

- Cookie/session ID của phiên quản trị khẩn cấp.
- Refresh tokens và access tokens còn hạn.
- API keys hoặc credentials mới được tạo trong quá trình phục hồi.
- Tài khoản hoặc nhóm quản trị tạm thời.
- Cấu hình ngoại lệ MFA, firewall/network access hoặc chính sách cho phép truy cập ngoài luồng.
- Các phiên SSO/ứng dụng khác nếu đường khẩn cấp đi qua nhiều hệ thống.

### Kiểm soát kết thúc

| Đối tượng | Hậu điều kiện cần kiểm chứng |
| --- | --- |
| Phiên hiện tại | Không tiếp tục truy cập bằng session ID đã kết thúc |
| Refresh token | Không đổi được access token mới sau thu hồi theo chính sách |
| Access token tự chứa | Hiểu rõ thời gian tồn tại và cách chặn sớm khi cần; không chỉ tin đã logout |
| Credential khẩn cấp | Được bảo vệ lại, thay nếu cần và **vẫn có phương án đã kiểm tra cho sự cố kế tiếp** |
| Nhóm quyền tạm | Những quyền mở rộng chỉ cho sự cố đã bị gỡ |
| API keys và tài khoản phụ | Không có đường truy cập dai dẳng ngoài mục tiêu phục hồi |
| Cấu hình bảo mật | Log, MFA, cảnh báo và rule mạng được phục hồi đúng chính sách |

Trong hệ thống dùng federated login, **IdP session và ứng dụng RP có thể độc lập**. Thu hồi ở một nơi không tự chứng minh mọi phiên ở nơi khác đã kết thúc. Phải xem đúng sản phẩm và kiến trúc đang dùng.

## 12. Chính sách khẩn cấp mẫu (không phụ thuộc sản phẩm)

```yaml
# Mô hình chính sách minh họa; KHÔNG phải cấu hình mặc định của IdP
emergency_access_policy:
  purpose:
    - restore_identity_service
    - restore_authorized_administration
  eligibility:
    normal_administration_unavailable: true
    incident_record_or_approved_offline_record: required
    authorized_personnel_only: true
  design:
    independent_from_failed_authentication_dependency: true
    no_everyday_use: true
    recovery_rights_only_when_feasible: true
    redundant_access_path: risk_assessed
  credential_custody:
    secured_storage_with_offline_contingency: true
    authorized_custodians: reviewed
    access_recorded: true
  activation:
    reason_required: true
    approval_or_emergency_override: predefined
    independent_notification: required_when_available
  session:
    monitor_all_emergency_use: true
    prohibit_unrelated_changes: true
    review_temporary_privileges: true
  closure:
    verify_normal_access_restored: true
    revoke_affected_sessions_and_tokens: true
    review_created_credentials_and_accounts: true
    rotate_exposed_material_and_reseal: true
    post_incident_review: required
  readiness:
    periodic_controlled_drill: true
    dependency_and_owner_review: true
```

Các chuỗi `required`, `reviewed` và `risk_assessed` là **chỗ tổ chức phải cụ thể hóa quyết định**. Tập YAML này chỉ giúp viết chính sách để kiểm tra, **không thực thi được ngay** và không tự chứng minh đáp ứng tiêu chuẩn nào.

### Mẫu hồ sơ sử dụng

```text
Incident ID:      INC-EXAMPLE
Reason:           IdP configuration error; normal admin login unavailable
Recovery target:  Restore authorized admin access
Emergency path:   Documented independent administrator identity
Authorized user:  Named trained operator
Approval/record:  Reference to authorized emergency procedure
Start/end:        Server-verified or reliable recorded timestamps
Actions:          Essential changes only, with review references
Closeout:         Session revoke + credential custody + audit review
```

Không đưa raw password, OTP, recovery codes, khóa riêng, token phiên hay ảnh chứa bí mật vào hồ sơ. Nếu cần bằng chứng về việc đã truy xuất credential, ghi **sự kiện truy xuất và người chịu trách nhiệm**, không sao chép chính credential.

## 13. Ba tình huống áp dụng

### Tình huống A — IdP gián đoạn nhưng control plane vẫn hoạt động

**Bối cảnh:** mọi quản trị viên dùng đăng nhập liên kết qua IdP. Một thay đổi cấu hình federation khiến IdP từ chối người dùng, kể cả nhóm quản trị sửa cấu hình.

**Phương án đã chuẩn bị:** một danh tính khẩn cấp độc lập với federation bị hỏng, có quyền sửa đúng cấu hình phục hồi, thông tin xác thực được bảo quản và có cảnh báo ở control plane.

**Cách xử lý:** kích hoạt theo incident, truy cập điểm quản trị chính thức, khôi phục federation, thử đăng nhập thường lệ, kết thúc phiên, rà soát log và credential. Nếu IdP chính là thành phần không hoạt động nhưng cloud control plane vẫn khả dụng, đường khẩn cấp này có thể hữu ích; nếu cả control plane ngừng hoạt động thì phải có phương án khác.

**Bài học:** tính khả dụng của đường khẩn cấp phụ thuộc **đúng failure domain**, không phải chỉ tên “emergency admin”.

### Tình huống B — Thiết bị MFA của quản trị viên duy nhất bị mất

**Bối cảnh:** người trực vận hành mất điện thoại, nhưng những quản trị viên khác và cơ chế JIT vẫn hoạt động bình thường.

**Cách xử lý phù hợp:** dùng một quản trị viên được ủy quyền khác, phương thức MFA dự phòng hoặc quy trình khôi phục cá nhân. Không mở break-glass chỉ để tránh xử lý tài khoản người bị mất thiết bị.

**Bài học:** break-glass là phương án **cuối cùng cho khả năng phục hồi hệ thống**, không phải đường tắt giúp đỡ hằng ngày.

### Tình huống C — Credential khẩn cấp bị truy xuất ngoài incident

**Bối cảnh:** hệ thống phát hiện một lần mở kho credential khẩn cấp trong khi không có sự cố hoặc yêu cầu hợp lệ.

**Cách xử lý:** phân loại là sự kiện bảo mật, xác minh người và mục đích truy xuất, đánh giá đăng nhập/phiên đã phát sinh, thu hồi hoặc thay credential nếu có khả năng lộ, kiểm tra thay đổi quyền và hậu kiểm quy trình bảo quản.

**Bài học:** không đợi thấy đăng nhập thành công mới giám sát. **Việc truy xuất hoặc thay đổi credential** đã là tín hiệu quan trọng.

## 14. Diễn tập và kiểm chứng tính sẵn sàng

Một tài khoản có tên `emergency-admin` trong danh sách chưa phải một phương án phục hồi. Cần chứng minh rằng **người được ủy quyền có thể sử dụng đúng lúc, và người không được phép không thể lạm dụng dễ dàng**.

### Kiểm thử kiểm soát

| Kịch bản | Kết quả mong muốn |
| --- | --- |
| IdP chính không dùng được trong bài diễn tập | Đường phục hồi vẫn có khả năng xác thực nếu phạm vi thiết kế yêu cầu |
| MFA push/OTP chính không khả dụng | Không bị kẹt bởi cùng hệ thống yếu tố đang lỗi |
| Kho bí mật trực tuyến không truy cập được | Có cơ chế truy xuất dự phòng đã phê duyệt, không lấy từ wiki/chat |
| Người bảo quản chính vắng mặt | Người dự phòng được ủy quyền có thể thực hiện đúng quy trình |
| Người không thuộc danh sách thử xin truy xuất | Bị từ chối, ghi nhận và cảnh báo thích hợp |
| Đăng nhập thành công bằng đường khẩn cấp | Có dấu vết audit và cảnh báo qua kênh đã thiết kế |
| Không có incident hợp lệ nhưng tài khoản được dùng | Có cảnh báo và quy trình điều tra |
| Chỉ được phép sửa cấu hình phục hồi | Không dùng được chức năng không cần thiết khi hệ thống hỗ trợ phân quyền |
| Sau khi kết thúc phiên | Session/refresh token cũ không tiếp tục cấp quyền ngoài chính sách |
| Credential phải được xoay sau sử dụng | Bản cũ không được chấp nhận, bản mới được bảo quản và **đã kiểm tra** |
| Quyền/khóa tạm được tạo trong sự cố | Được rà soát và thu hồi khi không còn cần |
| Trình xác thực khẩn cấp hoặc thiết bị dự phòng bị hỏng | Có kế hoạch thay thế để tránh mất con đường phục hồi |

### Tần suất và cách diễn tập

Không có lịch cố định phù hợp mọi môi trường. Tổ chức nên chọn chu kỳ theo rủi ro, mức thay đổi hệ thống và yêu cầu tuân thủ; bổ sung kiểm tra sau khi:

- Đổi IdP/MFA, domain federation hoặc cách cấp quyền quản trị.
- Di chuyển kho bí mật hoặc thay người bảo quản.
- Đổi thiết bị, khóa bảo mật, quy tắc mạng hay chính sách bảo vệ phiên.
- Có sự cố thật cho thấy quy trình khó thực hiện hoặc kiểm soát không hoạt động.

**Diễn tập cần có phạm vi cho phép**: có thể thử xác thực, truy xuất credential và ghi nhận cảnh báo trong điều kiện kiểm soát, tránh thực hiện thay đổi phá hoại ở môi trường sản xuất chỉ để chứng minh đường break-glass tồn tại. Những thay đổi phục hồi giả lập nên ưu tiên môi trường test hoặc kịch bản production được duyệt kỹ.

### Kiểm tra cả yếu tố con người

Ngoài kỹ thuật, hãy hỏi:

- Người trực có biết **khi nào không được** dùng break-glass không?
- Có thể tìm hướng dẫn khi wiki/SSO không truy cập được không?
- Ai có quyền chỉ huy sự cố, ai thực hiện, ai hậu kiểm?
- Có người thay thế khi nhân sự chính vắng mặt không?
- Kênh cảnh báo có thật sự tới người cần biết không?
- Sau sự cố có người chịu trách nhiệm hoàn tất rotation và thu hồi quyền không?

Nếu chỉ kiểm thử “đăng nhập được” mà không kiểm tra giám sát, đóng quyền và nhân sự, phương án vẫn chưa được xác minh đầy đủ.

## 15. Những sai lầm phổ biến

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Đặt tài khoản khẩn cấp sau cùng IdP/MFA bị lỗi | Đường khôi phục không khả dụng khi cần | Phân tích dependency/failure domain và thử gián đoạn |
| Dùng break-glass cho việc thường ngày | Hình thành cửa hậu ngoài quy trình | Ưu tiên tài khoản quản trị cá nhân, JIT/PAM, MFA thường lệ |
| Mật khẩu chung để trong tài liệu rộng quyền | Lộ bí mật, không truy vết được người dùng | Custody an toàn, ghi nhận truy xuất, kiểm soát người được phép |
| Không có dự phòng cho người giữ khóa | Một người vắng làm ngừng khả năng phục hồi | Phương án dự phòng có kiểm soát, đã diễn tập |
| Cố chờ phê duyệt qua hệ thống đang hỏng | Kẹt trong vòng phụ thuộc | Thủ tục phê duyệt/ghi nhận độc lập hoặc cơ chế override đã định nghĩa |
| Tắt MFA lâu dài để “phòng sự cố” | Hạ mức bảo vệ thường trực | Thiết kế đường độc lập có bảo vệ; ngoại lệ minh bạch nếu bắt buộc |
| Không cảnh báo truy cập khẩn cấp | Lạm dụng có thể kéo dài | Phát cảnh báo out-of-band, audit và hậu kiểm bắt buộc |
| Chỉ đặt lại password nhưng không xử lý phiên | Cookie/token cũ còn dùng được | Thu hồi phiên, refresh token và các quyền liên quan |
| Chỉ cất lại khóa sau sự cố | Không biết còn tài khoản/API key tạo trong lúc sử dụng | Rà soát thay đổi, quyền tạm, log và hành động hậu sự cố |
| Xoay credential trước khi kiểm chứng phương án mới | Tự khóa đường khẩn cấp | Chuẩn bị, thử và bảo quản bản thay thế theo quy trình an toàn |
| Chưa từng diễn tập vì sợ ảnh hưởng production | Tài khoản có thể vô dụng khi xảy ra sự cố thật | Kiểm thử có phạm vi, môi trường và bằng chứng rõ |
| Lưu OTP/seed/token vào ticket điều tra | Hồ sơ sự cố trở thành nguồn lộ bí mật | Ghi ID/sự kiện và trạng thái, không ghi secret |

## 16. Bài tập tình huống

**Câu 1 — Phụ thuộc vòng.** Kho mật khẩu khẩn cấp chỉ đăng nhập được qua SSO của IdP đang lỗi. Tài khoản khẩn cấp có thật sự sẵn sàng không?

**Gợi ý:** Không trong kịch bản đó. Cần con đường truy xuất credential độc lập đã phê duyệt và kiểm thử.

**Câu 2 — Người mất điện thoại.** Một quản trị viên mất điện thoại cá nhân nhưng còn khóa FIDO2 dự phòng; IdP vẫn khỏe. Có nên dùng break-glass?

**Gợi ý:** Không. Dùng phương thức dự phòng hoặc luồng khôi phục thường lệ, không kích hoạt đặc quyền khẩn cấp không cần thiết.

**Câu 3 — Chỉ một người giữ khóa.** Trình xác thực khẩn cấp nằm trong két của một cá nhân hiện đang ở nước ngoài và không liên lạc được. Rủi ro chính là gì?

**Gợi ý:** Điểm lỗi đơn lẻ về con người và custody. Cần phương án dự phòng được bảo vệ và kiểm thử, không chia sẻ bí mật rộng rãi.

**Câu 4 — Bỏ MFA cho tài khoản khẩn cấp.** Một hệ thống cũ chỉ cho phép login bằng password. Có thể coi đó tương đương tài khoản MFA vì mật khẩu dài không?

**Gợi ý:** Không. Đây vẫn là xác thực một yếu tố; cần đánh giá ngoại lệ và biện pháp bù, đồng thời tuân thủ yêu cầu bắt buộc.

**Câu 5 — Phiên còn sống.** Quản trị viên dùng break-glass để sửa IdP rồi đóng laptop mà không logout. Có thể coi đã đóng quyền chưa?

**Gợi ý:** Chưa. Cần xử lý session, refresh/access tokens, quyền tạm và audit theo runbook.

**Câu 6 — Tài khoản toàn quyền.** Break-glass có thể đọc mọi dữ liệu khách hàng dù mục đích chỉ sửa federation. Đây có phù hợp least privilege không?

**Gợi ý:** Có quyền dư thừa. Hạn chế theo khả năng nền tảng; nếu không thể thì nhận diện rủi ro và bổ sung bảo vệ, giám sát.

**Câu 7 — Không có ticket vì hệ thống ticket cũng lỗi.** Có được sử dụng tài khoản khẩn cấp không?

**Gợi ý:** Cần tuân thủ thủ tục được chuẩn bị trước: có thể dùng biên bản offline và hậu kiểm nếu chính sách cho phép, không bỏ ghi nhận hoàn toàn.

**Câu 8 — Cảnh báo qua chính IdP lỗi.** Tổ chức có cảnh báo mọi lần break-glass nhưng hệ thống cảnh báo cũng ngừng khi IdP lỗi. Thiếu điều gì?

**Gợi ý:** Đường giám sát hoặc phương án ghi nhận/cảnh báo độc lập với điểm lỗi.

**Câu 9 — Người không được phép lấy credential.** Audit thấy có mở kho khẩn cấp trong ngày không có incident, nhưng chưa thấy đăng nhập. Cần làm gì?

**Gợi ý:** Điều tra và đánh giá credential đã lộ; xử lý quyền truy xuất, cảnh báo, thay credential và rà soát phiên nếu cần.

**Câu 10 — Rotation thất bại.** Sau diễn tập, đội vận hành xoay mật khẩu nhưng không cập nhật bản lưu dự phòng. Khi sự cố thật, credential không còn dùng được. Bài học?

**Gợi ý:** Rotation phải đi cùng cập nhật custody và kiểm chứng khả năng sử dụng của phương án mới, không chỉ đổi mật khẩu trong hệ thống.

**Câu 11 — Tài khoản khẩn cấp tạo API key.** Trong lúc khôi phục, người vận hành tạo một API key rồi quên xóa. Rủi ro còn lại?

**Gợi ý:** Quyền truy cập dai dẳng ngoài phiên break-glass. Phải kiểm tra token, tài khoản, quyền và thay đổi được tạo trong sự cố.

**Câu 12 — Phương án dự phòng không được kiểm thử.** Tổ chức có hai tài khoản khẩn cấp nhưng cả hai dùng cùng phương thức MFA phụ thuộc một nhà cung cấp. Đây có phải hai đường độc lập không?

**Gợi ý:** Chưa chắc. Số lượng tài khoản khác với sự độc lập về failure domain; cần thử kịch bản dịch vụ MFA đó gặp lỗi.

## 17. Checklist đánh giá tài khoản khẩn cấp

| Nhóm | Tiêu chí đạt |
| --- | --- |
| **Mục đích** | Có kịch bản kích hoạt cụ thể, không dùng cho quản trị thường ngày |
| **Failure domain** | Đường truy cập không phụ thuộc vào đúng thành phần cần phục hồi |
| **Phạm vi quyền** | Có khả năng phục hồi nhiệm vụ thiết yếu, hạn chế quyền dư thừa khi có thể |
| **Định danh** | Có owner, danh sách người sử dụng và cơ chế quy trách nhiệm |
| **MFA** | Có phương thức bảo vệ phù hợp, độc lập với sự cố; ngoại lệ một yếu tố được đánh giá riêng nếu bất khả kháng |
| **Custody** | Bí mật/khóa được bảo vệ, có đường truy xuất dự phòng và bằng chứng bàn giao |
| **Phê duyệt** | Có quy tắc trước/sau sự kiện, không bị chặn bởi hệ thống đang lỗi |
| **Giám sát** | Có cảnh báo sử dụng/truy xuất credential và cơ chế audit đủ độc lập |
| **Incident** | Có hồ sơ người thực hiện, mục đích, thời điểm, phạm vi và thay đổi |
| **Phiên/token** | Có cơ chế logout, revoke và hậu kiểm những phiên còn sống |
| **Credential** | Có quy trình rotation/thu hồi, nhưng không tự loại bỏ đường khẩn cấp duy nhất |
| **Quyền phát sinh** | API key, nhóm quản trị, account và cấu hình mới được rà soát sau sự cố |
| **Dự phòng** | Không phụ thuộc một người, một thiết bị hoặc một kênh dễ lỗi chung |
| **Diễn tập** | Có thử theo kịch bản gián đoạn, kiểm tra cả kích hoạt và đóng quyền |
| **Tuân thủ** | Ngoại lệ được đánh giá theo quy định/tiêu chuẩn áp dụng, không mặc nhiên cho phép bỏ MFA |

## 18. Ghi nhớ

1. **Break-glass là đường phục hồi khi quản trị bình thường không khả dụng**, không phải lối đăng nhập tiện lợi hoặc recovery cho mọi người dùng.
2. **Độc lập với điểm lỗi** là điều kiện tiên quyết: IdP, MFA, vault, mạng, phê duyệt và giám sát đều có thể tạo phụ thuộc vòng.
3. **Bảo vệ mạnh nhất có thể nhưng phải dùng được trong sự cố**. Không coi bỏ MFA là thiết kế mặc định, cũng không xây cơ chế MFA phụ thuộc đúng hệ thống đang lỗi.
4. **Quyền tối thiểu nhưng đủ cứu hệ thống**, không để đặc quyền khẩn cấp trở thành quyền làm việc thường ngày.
5. **Credential custody và nhân sự dự phòng là một phần của bảo mật**, không chỉ là vấn đề vận hành.
6. **Mỗi lần sử dụng cần được ghi nhận, cảnh báo và hậu kiểm**, với kênh đủ độc lập và không lưu bí mật trong log.
7. **Đóng quyền không chỉ là logout**: cần xử lý session, token, credential, tài khoản/quyền tạm và cấu hình đã thay đổi.
8. **Diễn tập có kiểm soát mới chứng minh sự sẵn sàng**; tài khoản khẩn cấp tồn tại trên giấy chưa chứng minh khôi phục được hệ thống.

### Tài liệu tham khảo

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): trình xác thực, mức bảo đảm, khôi phục và quản lý phiên.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): nguyên tắc quản trị truy cập, tài khoản, kiểm toán và ứng cứu sự cố; áp dụng các kiểm soát theo hồ sơ tổ chức.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): bảo vệ xác thực và hành động nhạy cảm.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): phương thức MFA, fallback, recovery và rủi ro bỏ qua yếu tố.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session IDs, thời hạn, logout và thu hồi.
- [CISA — Multifactor Authentication](https://www.cisa.gov/mfa): vai trò và lợi ích của MFA, đặc biệt xác thực chống phishing khi khả dụng.

Các lựa chọn về **số lượng tài khoản, quyền, phương thức MFA, phê duyệt, thời hạn và tần suất diễn tập** phải được xác định theo kịch bản phục hồi, rủi ro và yêu cầu tuân thủ thực tế. Không có một mẫu tài khoản break-glass duy nhất phù hợp mọi hạ tầng.
