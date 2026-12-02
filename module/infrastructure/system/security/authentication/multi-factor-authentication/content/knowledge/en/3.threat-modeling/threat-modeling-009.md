# Lạm dụng yêu cầu phê duyệt giả để chiếm quyền khi nạn nhân đang trực tuyến

Một người đang làm việc trên máy tính, điện thoại đặt bên cạnh bất ngờ hiện thông báo **“Có yêu cầu đăng nhập, hãy phê duyệt”**. Người này không hề chủ động đăng nhập. Vì tưởng đó là thông báo đồng bộ tài khoản, một cảnh báo bảo mật hoặc yêu cầu của bộ phận hỗ trợ, họ bấm **Chấp nhận**. Vài giây sau, một phiên đăng nhập do người khác khởi tạo có thể được hoàn tất.

Đó là một kiểu lạm dụng trong **xác thực đa yếu tố (Multi-Factor Authentication – MFA)**: kẻ tấn công lợi dụng việc nạn nhân **đang trực tuyến và có khả năng phản hồi ngay** để khiến họ xác nhận một yêu cầu không xuất phát từ chính mình. Một biến thể thường được gọi là **MFA push fatigue**, **push bombing** hay **MFA prompt bombing**; ngoài ra còn có **thông báo giả mạo giao diện**, **giả danh nhân viên hỗ trợ để thúc ép phê duyệt**, và **lừa phê duyệt cấp quyền hoặc giao dịch**.

Bài thuộc chương **Mô hình đe dọa** của module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, với mục tiêu hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan. Đây là kiến thức **bảo mật tổng quát**, không phụ thuộc ngôn ngữ lập trình, framework hay một nhà cung cấp danh tính cụ thể.

**Mục tiêu học tập:** sau bài này, bạn có thể nhận diện yêu cầu phê duyệt không được khởi tạo hợp lệ, xây mô hình đe dọa theo tài sản–tác nhân–ranh giới tin cậy, đánh giá các kiểm soát như number matching, phishing-resistant MFA và ràng buộc ngữ cảnh; xây phương án phát hiện, phản ứng sự cố và kiểm thử các tình huống người dùng đang trực tuyến.

## 1. Phê duyệt MFA có nghĩa gì và điều gì không được suy diễn?

**Yêu cầu phê duyệt** là một thao tác trong đó hệ thống hỏi người dùng có đồng ý hoàn tất một tiến trình nào đó hay không. Trong đăng nhập bằng ứng dụng xác thực, thao tác thường diễn ra trên điện thoại đã đăng ký; trong doanh nghiệp, phê duyệt cũng có thể dành cho cấp quyền, thay đổi tài khoản hoặc giao dịch.

Cần phân biệt rõ ba câu hỏi:

1. **Ai đã khởi tạo yêu cầu?** Có phải chính chủ tài khoản đang cố đăng nhập hoặc thực hiện hành động?
2. **Người dùng đang phê duyệt điều gì?** Một lượt đăng nhập, một lần thêm authenticator, quyền truy cập ứng dụng hay một giao dịch?
3. **Hệ thống xác minh điều gì khi người dùng bấm Chấp nhận?** Sự sở hữu authenticator, sự hiện diện của người dùng, hay chỉ một nút đồng ý trong quy trình nghiệp vụ?

Một lần **bấm Chấp nhận** không tự động là bằng chứng người dùng chủ động khởi tạo hành động. Nếu kẻ tấn công đã biết mật khẩu và gửi yêu cầu MFA tới thiết bị nạn nhân, hệ thống có thể tạo ra **thông báo thật của dịch vụ** nhưng trong **bối cảnh đăng nhập gian lận**.

### Hai nghĩa của từ “giả”

| Loại yêu cầu | Ai phát ra thông báo? | Vì sao nguy hiểm? |
| --- | --- | --- |
| **Yêu cầu thật nhưng không do nạn nhân khởi tạo** | Dịch vụ xác thực hợp pháp | Kẻ tấn công đã bắt đầu đăng nhập; nạn nhân có thể phê duyệt nhầm |
| **Thông báo/giao diện giả mạo** | Kẻ tấn công hoặc trang/phần mềm giả | Lừa người dùng nhập mã, mở liên kết hoặc thực hiện một phê duyệt khác |
| **Yêu cầu quyền hoặc giao dịch bị trình bày sai** | Có thể là hệ thống thật, nhưng nội dung/ý định bị thao túng | Người dùng đồng ý cấp quyền hoặc xác nhận hành động không mong muốn |

Vì vậy, **không đủ để chỉ kiểm tra logo và tên ứng dụng**. Cần xác định **yêu cầu có do mình khởi tạo không**, **nó gắn với hành động nào**, và **mình đang xác nhận điều gì**.

## 2. Luồng phê duyệt đăng nhập hợp lệ

Một quy trình push MFA được thiết kế đúng thường có các bước:

1. Người dùng chủ động mở dịch vụ thật và bắt đầu đăng nhập.
2. Dịch vụ xác minh một yếu tố ban đầu hoặc xác định rằng cần xác minh bổ sung.
3. Hệ thống tạo **challenge** mới cho đúng tài khoản, phiên, thời hạn và yêu cầu.
4. Yêu cầu được đưa tới authenticator đã đăng ký.
5. Người dùng đối chiếu ngữ cảnh, thực hiện thao tác xác minh phù hợp và phê duyệt.
6. Hệ thống kiểm tra phản hồi đúng challenge, chưa hết hạn, chưa bị sử dụng lại và thỏa chính sách.
7. Chỉ sau khi đạt điều kiện, dịch vụ cấp phiên hoặc cho phép hành động tương ứng.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant W as Dịch vụ thật
    participant A as Authenticator đã đăng ký
    U->>W: Chủ động bắt đầu đăng nhập
    W->>W: Tạo challenge gắn với phiên
    W->>A: Gửi yêu cầu có ngữ cảnh
    A-->>U: Hiển thị yêu cầu đăng nhập
    U->>U: Xác nhận mình đã khởi tạo
    U->>A: Phê duyệt và xác minh nếu cần
    A-->>W: Phản hồi gắn với challenge
    W->>W: Kiểm tra phản hồi và chính sách
    W-->>U: Cấp phiên phù hợp
~~~

**Bước quyết định về mặt con người:** người dùng phải biết **mình vừa khởi tạo đúng yêu cầu đó**. Có thể kiểm tra thời điểm, tên ứng dụng, phương thức, thiết bị và thông tin khác được hệ thống hiển thị. Dù các trường vị trí/IP có ích, chúng vẫn chỉ là **tín hiệu ngữ cảnh**, không phải bằng chứng tuyệt đối.

### Một điểm yếu về ngữ nghĩa

Giao thức có thể xác minh thành công rằng **thiết bị đã đăng ký đã phản hồi**, nhưng nếu người dùng phê duyệt yêu cầu của kẻ khác thì quyết định đó không tương đương **sự đồng ý có hiểu biết**. Đây là khoảng trống giữa **tính hợp lệ kỹ thuật của phản hồi** và **tính hợp lệ của ý định người dùng**.

## 3. Xây mô hình đe dọa trước khi chọn biện pháp

Một mô hình đe dọa giúp trả lời: tài sản nào đang được bảo vệ, kẻ tấn công có khả năng gì, điểm nào có thể bị vượt qua và kiểm soát nào giảm được rủi ro.

### Tài sản cần bảo vệ

- **Tài khoản và danh tính:** email, công cụ làm việc, hệ thống quản trị, dịch vụ tài chính.
- **Authenticator đã đăng ký:** ứng dụng nhận push, khóa bảo mật, thiết bị lưu passkey.
- **Các phiên và token:** cookie phiên, refresh token, token truy cập, phiên quản trị.
- **Dữ liệu và quyền:** tài liệu nội bộ, dữ liệu khách hàng, lệnh thanh toán, quyền quản trị.
- **Cấu hình tài khoản:** yếu tố MFA, số điện thoại, địa chỉ khôi phục, ứng dụng bên thứ ba được cấp quyền.
- **Dấu vết kiểm toán:** lịch sử yêu cầu, phê duyệt/từ chối, nguồn truy cập, thời gian và người quản trị can thiệp.

### Tác nhân và khả năng giả định

| Tác nhân | Điều có thể biết hoặc kiểm soát | Điều không được mặc định |
| --- | --- | --- |
| Kẻ có mật khẩu bị lộ | Có thể thử đăng nhập và kích hoạt yêu cầu MFA hợp pháp | Không mặc định có thiết bị nạn nhân |
| Kẻ lừa đảo liên lạc trực tiếp | Có thể gọi điện, nhắn tin, giả danh hỗ trợ | Không mặc định có quyền quản trị dịch vụ thật |
| Kẻ kiểm soát website giả | Có thể hiển thị giao diện lừa người dùng nhập/xác nhận thông tin | Không mặc định tạo được chữ ký WebAuthn cho origin thật |
| Kẻ chiếm phiên | Có thể dùng một phiên đã bị đánh cắp theo điều kiện hệ thống | Không mặc định có thể qua mọi bước tái xác thực |
| Người nội bộ lạm quyền | Có thể lạm dụng quy trình phê duyệt/cấp quyền trong phạm vi được cấp | Không mặc định được quyền bỏ qua mọi kiểm soát |

**Mô hình phải nêu giả định rõ ràng.** Ví dụ, một cuộc tấn công push fatigue thường giả định kẻ tấn công **đã có mật khẩu hoặc quyền bắt đầu thử đăng nhập**. Nếu không xác định điều kiện đó, đội bảo mật dễ chỉ xử lý phần thông báo mà bỏ qua việc thông tin đăng nhập đã bị lộ.

### Ranh giới tin cậy

~~~mermaid
flowchart LR
    T[Kẻ tấn công / nguồn không tin cậy] -->|Yêu cầu đăng nhập| S[Dịch vụ định danh]
    S -->|Push challenge| A[Authenticator của nạn nhân]
    A -->|Phản hồi của người dùng| S
    S -->|Nếu đủ điều kiện| R[Phiên và tài nguyên]
    T -.->|Giả danh, dụ dỗ, spam| U[Người dùng đang trực tuyến]
    U -->|Đánh giá lời nhắc| A
~~~

Các ranh giới đáng chú ý:

1. **Từ yêu cầu đăng nhập sang dịch vụ định danh:** ai được phép khởi tạo và tần suất bao nhiêu?
2. **Từ dịch vụ sang thiết bị:** yêu cầu có gắn đúng tài khoản, hành động và challenge không?
3. **Từ thông báo đến quyết định của con người:** có đủ ngữ cảnh để phát hiện yêu cầu không tự khởi tạo không?
4. **Từ phản hồi đến cấp phiên:** một phê duyệt có thể được tái sử dụng hoặc gắn nhầm phiên không?
5. **Từ phiên đến tài nguyên:** hành động nhạy cảm có cần xác minh lại hoặc phê duyệt giao dịch riêng không?

Mối đe dọa cốt lõi là **người dùng bị lừa xác nhận một hành động không do mình khởi tạo**, khiến hệ thống tin rằng điều kiện xác thực hoặc cấp quyền đã đạt.

## 4. Kịch bản trung tâm: yêu cầu MFA thật nhưng có nguồn gốc gian lận

Giả sử kẻ tấn công có được mật khẩu của một tài khoản, nhưng chưa thể hoàn tất đăng nhập vì dịch vụ yêu cầu phê duyệt qua ứng dụng xác thực. Kẻ tấn công không có authenticator. Họ cố khiến **chủ tài khoản đang trực tuyến** chấp nhận một yêu cầu không do mình tạo.

~~~mermaid
sequenceDiagram
    participant T as Kẻ tấn công
    participant S as Dịch vụ định danh
    participant U as Nạn nhân đang trực tuyến
    participant A as Authenticator của nạn nhân
    T->>S: Thử đăng nhập bằng thông tin đã chiếm
    S->>A: Yêu cầu phê duyệt đăng nhập
    A-->>U: Hiện thông báo bất ngờ
    Note over U: Không có lượt đăng nhập do mình khởi tạo
    T-->>U: Có thể gây sức ép hoặc tạo bối cảnh giả
    alt Người dùng từ chối / báo cáo
        U->>A: Từ chối
        A-->>S: Không phê duyệt
        S-->>T: Không cấp phiên
    else Người dùng chấp nhận nhầm
        U->>A: Chấp nhận
        A-->>S: Phản hồi hợp lệ cho challenge của T
        S-->>T: Có nguy cơ cấp phiên cho lượt đăng nhập của T
    end
~~~

Điểm quan trọng: **thông báo push trong trường hợp này có thể hoàn toàn là thông báo thật**. Sự gian lận nằm ở **lượt đăng nhập do kẻ tấn công khởi tạo**, không nhất thiết nằm ở giao diện hiển thị.

### Những điều kiện khiến kịch bản nguy hiểm hơn

- Người dùng đang bận và có thói quen chấp nhận thông báo mà không đọc.
- Ứng dụng chỉ hiển thị **Approve/Deny** mà không rõ ứng dụng, phiên hoặc hành động.
- Có nhiều thông báo liên tiếp khiến người dùng mệt mỏi.
- Kẻ tấn công đồng thời giả danh nhân viên hỗ trợ để giải thích yêu cầu.
- Tổ chức thiếu nút **“Đây không phải tôi”** và luồng xử lý tài khoản khi phát hiện yêu cầu lạ.
- Hệ thống không giới hạn số yêu cầu MFA chưa hoàn tất.
- Sau khi đăng nhập, phiên được cấp quyền rộng hoặc có thể thêm authenticator mới mà không cần kiểm tra mạnh.

**Không nên suy luận rằng nạn nhân đã phê duyệt nghĩa là họ cố ý cho phép kẻ tấn công đăng nhập.** Một quyết định bị lừa hoặc mất tập trung là một phần của mô hình đe dọa, cần được giảm thiểu bằng thiết kế hệ thống.

## 5. Vì sao việc nạn nhân đang trực tuyến tạo cơ hội?

Trạng thái **đang trực tuyến** làm tăng khả năng nạn nhân nhận và phản hồi thông báo kịp lúc:

- Điện thoại có kết nối mạng, nhận push gần như tức thời.
- Người dùng đang đăng nhập nhiều dịch vụ, nên dễ nhầm thông báo là hoạt động của mình.
- Kẻ tấn công có thể phối hợp một yêu cầu xác thực thật với **cuộc gọi hoặc tin nhắn giả danh hỗ trợ** trong cùng khoảng thời gian.
- Mã hoặc challenge có thời hạn ngắn vẫn đủ dùng nếu người dùng phản hồi ngay.
- Người dùng có thể đang thao tác chuyển tiền, đăng nhập họp hoặc mở hệ thống làm việc, khiến yêu cầu lạ có vẻ hợp lý.

**Trực tuyến là điều kiện thời gian, không phải yếu tố MFA.** Hệ thống không thể coi sự hiện diện của người dùng trên máy hoặc trạng thái “online” là bằng chứng họ chủ động khởi tạo một yêu cầu.

### Khác biệt với lừa lấy mã một lần

Một email phishing có thể được đọc nhiều giờ sau khi gửi. Với phê duyệt thời gian thực, cơ hội phụ thuộc vào **việc đồng bộ kịp thời giữa yêu cầu của kẻ tấn công và phản hồi nạn nhân**. Đó là lý do các biện pháp ngăn spam yêu cầu, làm rõ hành động và xác thực gắn với phiên có giá trị đặc biệt.

## 6. Các biến thể tấn công cần phân biệt

| Biến thể | Điều người dùng nhìn thấy | Nguy cơ chính | Kiểm soát quan trọng |
| --- | --- | --- | --- |
| **MFA push fatigue** | Nhiều thông báo đăng nhập không yêu cầu | Chấp nhận nhầm để dừng làm phiền | Hạn chế số push, chặn yêu cầu lặp, báo cáo gian lận |
| **Giả danh bộ phận hỗ trợ** | Cuộc gọi/tin nhắn giải thích “cần xác minh” | Tin một mệnh lệnh không có thật | Chính sách hỗ trợ không yêu cầu phê duyệt hộ, kênh liên hệ xác minh độc lập |
| **Thông báo hoặc trang phê duyệt giả** | Giao diện giống ứng dụng/dịch vụ | Nhập OTP, mở liên kết, thực hiện hành động khác | Xác minh ứng dụng/origin, chống phishing, đào tạo theo ngữ cảnh |
| **Lừa phản hồi challenge thời gian thực** | Mã/number matching trùng với yêu cầu đang đến | Phê duyệt đúng challenge của kẻ tấn công | Ràng buộc origin/phiên, ngữ cảnh rõ, FIDO/WebAuthn |
| **Cấp quyền ứng dụng bên thứ ba** | Hộp thoại yêu cầu đồng ý cho ứng dụng truy cập dữ liệu | OAuth consent gian lận, cấp token/quyền lâu dài | Đánh giá ứng dụng, giới hạn scope, admin consent policy |
| **Phê duyệt giao dịch giả** | Yêu cầu xác nhận khoản tiền, người nhận hoặc thay đổi quyền | Phê duyệt sai hành động | Transaction binding và xác minh dữ liệu giao dịch |
| **Yêu cầu thêm authenticator mới** | Thông báo đăng ký thiết bị/khóa/đổi số | Kẻ tấn công có đường vào lâu dài | Step-up mạnh, cảnh báo và thu hồi yếu tố |
| **Phê duyệt hành chính bị lạm dụng** | Yêu cầu cấp quyền đặc biệt trong quy trình tổ chức | Mở rộng đặc quyền không đúng | Phân tách nhiệm vụ, nguồn yêu cầu kiểm chứng, kiểm toán |

Các biến thể đều dùng **giao diện hoặc quyết định phê duyệt** để tác động đến người dùng, nhưng **không phải tất cả đều là tấn công MFA theo nghĩa hẹp**. Ví dụ, phê duyệt quyền ứng dụng OAuth chủ yếu là **ủy quyền truy cập**, không tự là yếu tố xác thực. Cần chọn biện pháp phù hợp với loại hành động.

## 7. MFA fatigue và lỗi “mệt quá nên bấm đồng ý”

**Push fatigue** xảy ra khi một người liên tục nhận yêu cầu phê duyệt không mong muốn và cuối cùng phản hồi sai, thường do mệt mỏi, nhầm lẫn hoặc tưởng lỗi hệ thống.

Các cơ chế làm tăng rủi ro:

- Một nút **Chấp nhận** quá dễ bấm so với nút từ chối.
- Không có giải thích **yêu cầu do ai khởi tạo** hoặc **thiết bị đích đang đăng nhập**.
- Mỗi lần đăng nhập sai mật khẩu hoặc thử yêu cầu đều tạo push không kiểm soát.
- Ứng dụng không gộp, giới hạn hoặc chặn các thử nghiệm liên tiếp.
- Người dùng không biết việc từ chối có gây hậu quả như khóa tài khoản không.
- Bộ phận hỗ trợ không có kênh để nhận báo cáo sớm.

### Đặt giới hạn yêu cầu mà không tự tạo từ chối dịch vụ

Một chính sách phòng vệ có thể:

1. Giới hạn số challenge chưa hoàn tất cho mỗi tài khoản và authenticator.
2. Áp dụng cooldown hoặc điều kiện xác minh bổ sung khi có nhiều lần từ chối.
3. Thông báo **một lần có ngữ cảnh** thay vì để vô hạn push giống nhau.
4. Cho người dùng lựa chọn **“Không phải tôi”** để báo yêu cầu lạ.
5. Đưa yêu cầu nghi vấn vào kiểm soát rủi ro/giám sát mà không liên tục làm gián đoạn người dùng.
6. Xác định chính sách chống khóa nhầm: không để kẻ tấn công chỉ cần spam yêu cầu là làm tài khoản bị vô hiệu hóa vĩnh viễn.

Mức giới hạn cụ thể phải được **đo và kiểm thử**, không có một con số chung áp dụng cho mọi dịch vụ. Quy trình hỗ trợ người dùng gặp lỗi kỹ thuật cũng phải giữ bảo vệ MFA, tránh đường vòng “gọi IT để tắt MFA ngay”.

## 8. Giả danh nhân viên hỗ trợ và thao túng ngữ cảnh

Một kẻ lừa đảo có thể gọi điện hoặc nhắn tin khi nạn nhân vừa nhận push, tự xưng là bộ phận IT hoặc dịch vụ hỗ trợ. Nội dung có thể nói rằng yêu cầu đó là kiểm tra bảo mật, đồng bộ tài khoản, cập nhật hệ thống hoặc bước cần làm để tiếp tục công việc.

**Dấu hiệu rủi ro** không phải một câu nói cụ thể, mà là mẫu hành vi:

- Người liên hệ **đưa ra một yêu cầu phê duyệt mà người dùng không tự khởi tạo**.
- Người liên hệ tạo áp lực thời gian hoặc đe dọa khóa tài khoản.
- Người liên hệ yêu cầu đọc mã OTP, số number matching, mã khôi phục hoặc nhập PIN tại một trang không được xác minh.
- Người liên hệ ngăn nạn nhân kiểm tra lại qua kênh hỗ trợ chính thức.
- Yêu cầu mới xuất hiện dù người dùng **không đăng nhập, không chuyển thiết bị và không thay đổi bảo mật**.

### Quy tắc an toàn cho người dùng

**Không phê duyệt thông báo đăng nhập mà mình không chủ động khởi tạo.** Nếu ai đó tự nhận là hỗ trợ và yêu cầu phê duyệt, hãy ngắt cuộc trao đổi rồi **tự mở kênh hỗ trợ chính thức đã biết**. Không dùng số điện thoại hay liên kết do chính người đang nghi vấn cung cấp để xác minh họ.

Nhân viên hỗ trợ hợp lệ cũng cần được huấn luyện: họ không nên yêu cầu người dùng **phê duyệt hộ một lần đăng nhập**, tiết lộ OTP hoặc mã khôi phục. Các bước phục hồi tài khoản có rủi ro phải theo **quy trình được kiểm chứng, có ghi nhận và phân quyền**.

## 9. Number matching giải quyết gì, và không giải quyết gì?

**Number matching** thay đổi tương tác từ “bấm Chấp nhận” sang “đối chiếu/chọn số hiển thị ở phiên đang đăng nhập”. Mục đích là giảm việc người dùng bấm đồng ý mù quáng khi không có phiên đăng nhập hợp lệ trước mắt.

Ví dụ luồng hợp lệ:

1. Người dùng **tự khởi tạo** đăng nhập trên trang dịch vụ đã xác minh.
2. Trang hiển thị một số/ngắn challenge cho **phiên của người đó**.
3. Authenticator yêu cầu người dùng đối chiếu hoặc chọn giá trị tương ứng.
4. Người dùng chỉ thực hiện khi **đang nhìn đúng phiên đăng nhập do mình khởi tạo**.

### Tác dụng

- Giảm khả năng chấp nhận một thông báo push bất ngờ bằng một nút.
- Buộc người dùng đối chiếu với hoạt động đang thực hiện.
- Giúp phân biệt một số yêu cầu đồng thời trong trải nghiệm thông thường.
- Có thể đi cùng tên ứng dụng, thiết bị hoặc ngữ cảnh.

### Giới hạn

Number matching **không tự chứng minh nguồn gốc website là hợp lệ**. Nếu nạn nhân đang bị lừa tương tác với một trang giả hoặc trao đổi trực tiếp với kẻ lừa đảo, họ có thể được dẫn dắt để nhập/chọn **chính giá trị của phiên do kẻ tấn công khởi tạo**. Vì thế number matching là **biện pháp giảm push fatigue**, không mặc nhiên là **xác thực chống phishing ở mức giao thức**.

**Nguyên tắc:** kiểm tra “tôi có vừa tự khởi tạo đăng nhập vào đúng dịch vụ không?” **trước cả** bước đối chiếu số. Không chia sẻ số từ thiết bị với người liên hệ bên ngoài.

## 10. Xác thực, phê duyệt ứng dụng và phê duyệt giao dịch là các đối tượng khác nhau

Một trong những lỗi thiết kế lớn nhất là dùng nút **Approve** mà người dùng không biết nó áp dụng cho việc gì.

### A. Phê duyệt xác thực đăng nhập

Mục tiêu là hoàn tất **một lượt xác thực** và có thể cấp phiên. Hệ thống cần ràng buộc phản hồi với tài khoản, challenge, phiên, thời hạn và authenticator.

### B. Phê duyệt cấp quyền cho ứng dụng

Một hộp thoại có thể yêu cầu người dùng cho một ứng dụng bên thứ ba đọc email, tệp hoặc hồ sơ. Đây là quyết định **ủy quyền**. Kẻ tấn công có thể dùng ứng dụng giả hoặc mô tả gây hiểu nhầm để lấy **quyền truy cập được người dùng đồng ý**, ngay cả khi lần đăng nhập ban đầu đã có MFA.

Cần hiển thị và kiểm tra: **tên/nhà phát hành ứng dụng, quyền cụ thể (scopes), dữ liệu bị truy cập, thời hạn quyền, khả năng thu hồi và nguồn gốc yêu cầu**. Với quyền nhạy cảm, áp dụng danh sách ứng dụng được duyệt hoặc phê duyệt quản trị độc lập.

### C. Phê duyệt giao dịch hoặc hành động nhạy cảm

Ví dụ xác nhận chuyển tiền, thêm người nhận mới, thay đổi chủ sở hữu tài nguyên hoặc cấp quyền quản trị. Hành động cần gắn với **đúng nội dung giao dịch**, không chỉ một yêu cầu đăng nhập chung.

| Dạng phê duyệt | Điều phải được gắn vào phản hồi | Kiểm soát bổ sung |
| --- | --- | --- |
| **Đăng nhập** | Challenge, tài khoản, phiên, dịch vụ | Authenticator đúng, timeout, chống replay, chống phishing |
| **Cấp quyền ứng dụng** | Ứng dụng, scopes, người cấp quyền, mục đích | Review ứng dụng, consent policy, giới hạn token, thu hồi grant |
| **Giao dịch** | Loại hành động, đích, giá trị hoặc dữ liệu thay đổi | Transaction binding, kiểm soát gian lận, hạn mức, phân tách quyền |
| **Thay đổi yếu tố bảo mật** | Loại thay đổi, authenticator mới/cũ, danh tính | Step-up, thông báo, kiểm soát recovery và thu hồi phiên |

**Xác thực mạnh không tự có nghĩa người dùng đã đồng ý với một giao dịch cụ thể**. Sau khi được xác thực, người dùng vẫn có thể bị lừa duyệt sai khoản tiền hoặc cấp quyền ứng dụng nguy hiểm.

## 11. Bảo vệ chống phishing: vì sao FIDO/WebAuthn khác push và OTP

Mã OTP và phê duyệt push có thể bị lợi dụng trong các tình huống lừa người dùng theo thời gian thực vì người dùng có thể cung cấp mã hoặc phản hồi cho một yêu cầu do kẻ khác tạo.

Trong **FIDO2/WebAuthn**, authenticator sử dụng **mật mã khóa công khai**; phản hồi đăng nhập được gắn với **challenge, định danh dịch vụ (RP ID) và origin** theo giao thức. Một trang giả với origin khác không thể đơn giản lấy một mã dùng chung rồi chuyển tiếp để đăng nhập như các phương thức OTP thông thường.

### Điều phương thức này cải thiện

- Khóa riêng không phải được nhập vào form đăng nhập.
- Phản hồi mật mã có ràng buộc với dịch vụ/nguồn gốc xác thực.
- Không cần người dùng đọc và truyền một OTP mà kẻ lừa đảo có thể nhìn thấy.
- Có thể có **user verification** bằng PIN/sinh trắc học tại authenticator.
- Giảm một lớp tấn công phishing/relay phổ biến nhắm vào mật khẩu và OTP.

### Điều nó không giải quyết hết

- Người dùng có thể bị lừa **cấp quyền ứng dụng bên thứ ba** sau khi đăng nhập hợp lệ.
- Thiết bị/endpoint bị nhiễm mã độc có thể tác động vào dữ liệu hoặc hành động **sau khi xác thực**.
- Một phiên hoặc token truy cập đã bị chiếm có thể cần biện pháp **quản lý phiên** riêng.
- Người dùng vẫn có thể bị lừa **phê duyệt một giao dịch thật nhưng không mong muốn** nếu nội dung giao dịch không được kiểm tra/ràng buộc.
- Quy trình **thêm authenticator hoặc khôi phục tài khoản yếu** có thể trở thành đường vòng.

Vì vậy, **phishing-resistant MFA** nên là lớp bảo vệ ưu tiên cho tài khoản có quyền cao, nhưng phải đi cùng **kiểm soát ủy quyền, transaction binding và session security**.

## 12. Thiết kế lời nhắc phê duyệt để giảm nhầm lẫn

Một màn hình phê duyệt an toàn cần trả lời ngắn gọn:

1. **Loại hành động:** đăng nhập, thêm thiết bị, cho phép ứng dụng, chuyển tiền hoặc thay đổi quyền.
2. **Dịch vụ/ứng dụng yêu cầu:** tên được xác minh, không chỉ một chuỗi do client gửi.
3. **Thời điểm và phiên liên quan:** người dùng có vừa khởi tạo yêu cầu đó không?
4. **Thông tin đích có ý nghĩa:** ví dụ tài khoản nhận tiền, quyền ứng dụng hay môi trường quản trị.
5. **Hành động an toàn:** từ chối, báo cáo “không phải tôi”, tìm cách hỗ trợ chính thức.

### Nguyên tắc giao diện

- **Không đặt mặc định ở trạng thái chấp nhận** cho yêu cầu chưa được xem.
- **Không để lời nhắc mơ hồ**, chỉ có “Có/Không” mà không nêu hành động.
- **Không dùng các cụm từ đe dọa** buộc người dùng đồng ý để tránh khóa tài khoản.
- **Không hiển thị dữ liệu do bên khởi tạo tự khai theo cách trông như đã được dịch vụ xác minh**.
- **Không gửi thông tin nhạy cảm vào push notification**, nhất là nội dung có thể thấy trên màn hình khóa.
- **Cho phép báo cáo nhanh yêu cầu lạ** mà không cần nhập mã hay tương tác thêm với trang nghi vấn.
- **Hạn chế hàng loạt yêu cầu lặp**, điều chỉnh theo tài khoản, authenticator và tình huống.

Nếu hiển thị **IP hoặc vị trí**, cần ghi là *ước lượng* hoặc *thông tin mạng* khi phù hợp; không dùng chúng như bằng chứng tuyệt đối rằng yêu cầu đến từ người ở địa điểm đó. VPN và mạng công ty có thể làm sai ngữ cảnh.

### Bài toán thông báo chồng nhau

Nếu nhiều yêu cầu xuất hiện, giao diện nên tránh việc người dùng khó phân biệt **yêu cầu nào tương ứng với phiên nào**. Hệ thống cần challenge ID/sequence có quản lý và giới hạn số yêu cầu đang chờ, thay vì để các thông báo cũ được chấp nhận sau khi người dùng đã chuyển hoạt động.

## 13. Kiểm soát ở phía dịch vụ: không giao hết trách nhiệm cho người dùng

Nhắc người dùng “đừng bấm nhầm” là chưa đủ. Đội thiết kế cần giảm khả năng hình thành và tác động của yêu cầu gian lận.

| Lớp kiểm soát | Biện pháp | Đe dọa được giảm |
| --- | --- | --- |
| **Xác thực ban đầu** | Bảo vệ mật khẩu, giới hạn thử, phát hiện credential stuffing | Kẻ có mật khẩu dễ tạo yêu cầu MFA |
| **Tạo challenge** | Giới hạn số yêu cầu, cooldown, timeout, nonce và chống replay | Push bombing, challenge trùng/lặp |
| **Gắn phiên** | Ràng buộc challenge với đúng lượt đăng nhập và kết quả được yêu cầu | Phê duyệt bị áp cho phiên khác |
| **Authenticator** | Number matching, user verification, FIDO/WebAuthn khi phù hợp | Phê duyệt nhầm, phishing/relay |
| **Phê duyệt hành động** | Hiển thị nội dung và ràng buộc giao dịch/quyền | Đồng ý nhầm cấp quyền hoặc giao dịch |
| **Đánh giá rủi ro** | Theo dõi thiết bị/mạng/phiên, tăng yêu cầu khi bất thường | Các lượt tấn công lặp với ngữ cảnh đáng ngờ |
| **Quản lý phiên** | Token lifetime, giới hạn scope, thu hồi phiên/refresh token | Tác động sau khi chiếm phiên |
| **Quản lý yếu tố** | Step-up khi thêm/xóa MFA, thông báo và audit | Chiếm quyền bền vững qua thêm authenticator |
| **Khôi phục** | Quy trình recovery đủ mạnh, không cho hỗ trợ bỏ qua vô điều kiện | Đường vòng MFA |
| **Giám sát** | Phát hiện đợt push lạ, nhiều từ chối, báo cáo “not me” | Sự cố không được nhận biết kịp |

### Ràng buộc kết quả với đúng challenge

Hệ thống xác thực cần đảm bảo **phản hồi phê duyệt chỉ có hiệu lực với challenge đã phát, trong thời gian cho phép, thuộc đúng tài khoản/phiên/hành động**. Nếu không, một yêu cầu hợp lệ có thể bị áp nhầm hoặc phát lại trong tình huống khác.

Người dùng không thể tự sửa lỗi thiết kế ở lớp này bằng việc quan sát giao diện. Đó là trách nhiệm của bên triển khai dịch vụ và authenticator.

### Chống spam nhưng vẫn bảo đảm hỗ trợ

Giới hạn push có thể bị kẻ tấn công lạm dụng để tạo **từ chối dịch vụ** đối với người dùng hợp lệ. Vì vậy cần kết hợp:

- Rate limit nhiều chiều, không chỉ theo IP.
- Phát hiện mẫu bất thường và đưa challenge đáng ngờ vào kiểm tra tăng cường.
- Cơ chế phục hồi quyền truy cập **không làm yếu MFA**.
- Cảnh báo an ninh khi có nhiều từ chối hoặc khi người dùng báo cáo gian lận.
- Kiểm thử tác động tới người dùng có nhu cầu đăng nhập thường xuyên.

Mục tiêu là **giảm tấn công** mà không biến cơ chế bảo vệ thành công cụ khóa tài khoản hàng loạt.

## 14. Tín hiệu phát hiện trong nhật ký và giám sát

Khi xây cảnh báo, cần thấy rõ **ai khởi tạo, khi nào, để làm gì, thiết bị nào nhận và kết quả ra sao**. Không nhất thiết lưu toàn bộ nội dung thông báo hoặc dữ liệu người dùng nhạy cảm.

| Tín hiệu | Ý nghĩa điều tra | Hạn chế |
| --- | --- | --- |
| Nhiều challenge MFA cho một tài khoản trong thời gian ngắn | Push bombing hoặc người dùng đang gặp lỗi | Không tự chứng minh tấn công |
| Nhiều lần **Deny/Not me** | Người dùng gặp yêu cầu không mong muốn | Cần xem nguồn và tình huống |
| Chấp nhận sau một chuỗi từ chối hoặc hết hạn | Có thể xuất hiện mệt mỏi xác thực | Có thể là nhầm thao tác hợp lệ |
| Yêu cầu từ mạng/thiết bị chưa từng gặp | Bất thường về nguồn đăng nhập | IP/vị trí có thể thay đổi hợp lệ |
| Phê duyệt nhưng người dùng không có phiên đăng nhập tương ứng | Nghi ngờ yêu cầu ngoài ý muốn | Cần gắn đúng dữ liệu phiên, có thể có nhiều thiết bị |
| Phê duyệt thêm authenticator sau lượt đăng nhập bất thường | Nguy cơ duy trì truy cập trái phép | Phải đánh giá quyền và quy trình enrollment |
| Cấp grant quyền ứng dụng không quen thuộc | Nguy cơ consent phishing | Không phải mọi ứng dụng mới đều độc hại |
| Đăng nhập thành công rồi lập tức đổi yếu tố/khôi phục | Dấu hiệu chiếm tài khoản kéo dài | Có thể là hoạt động hợp lệ |
| Báo cáo từ người dùng ngay sau push | Tín hiệu phát hiện sớm | Cần kênh tiếp nhận và phân loại đáng tin |

### Dữ liệu sự kiện nên có

Một bản ghi tối thiểu có thể bao gồm:

- **event_id/request_id** không tiết lộ secret.
- **Thời điểm** phát yêu cầu và kết thúc, trạng thái chấp nhận/từ chối/hết hạn.
- **Loại yêu cầu**: đăng nhập, step-up, thêm authenticator, ứng dụng/permission, giao dịch.
- **Tài khoản** dưới định danh được bảo vệ phù hợp quy định.
- **Authenticator** được dùng (định danh logic/loại phương thức), không lưu khóa bí mật.
- **Nguồn đăng nhập** và ngữ cảnh đã qua xử lý, có giới hạn độ chính xác.
- **Session/challenge correlation ID** để đối chiếu kết quả đúng yêu cầu.
- **Risk indicators** và reason codes đã được phê duyệt, không lộ toàn bộ thông tin cá nhân.
- **Hành động hậu kiểm**: cấp phiên, từ chối, thu hồi, khóa tạm, cảnh báo.

**Không ghi OTP, PIN, mật khẩu, seed TOTP, recovery code hoặc private key vào nhật ký.** Lịch sử IP/vị trí cũng có thể là dữ liệu cá nhân cần retention và quyền truy cập phù hợp.

## 15. Quy trình ứng phó khi người dùng nhận phê duyệt bất ngờ

Một yêu cầu phê duyệt mà người dùng **không tự khởi tạo** nên được xem là tín hiệu cần xử lý, kể cả khi họ chưa bấm Chấp nhận.

### Người dùng nên làm gì?

1. **Không phê duyệt** yêu cầu lạ; sử dụng **Từ chối/Không phải tôi** trong authenticator chính thức nếu có.
2. **Không đọc mã OTP, number matching hay recovery code** cho bất kỳ người gọi/nhắn tin nào.
3. **Không mở liên kết** trong thông báo đáng ngờ; tự mở ứng dụng hoặc trang dịch vụ đã biết.
4. Nếu có nhiều push lặp, **báo ngay qua kênh bảo mật/hỗ trợ chính thức**; không bấm chấp nhận để làm thông báo biến mất.
5. Từ thiết bị/kênh đáng tin, **kiểm tra hoạt động đăng nhập và thiết bị đã đăng ký**.
6. Nếu nghi mật khẩu lộ, **thay mật khẩu** và xem xét tài khoản khác dùng lại bí mật.
7. Nếu đã phê duyệt nhầm, **xem như có khả năng chiếm tài khoản**, khởi động quy trình ứng phó thay vì chỉ xóa thông báo.

Việc phê duyệt nhầm **không chắc chắn** dẫn đến cấp quyền thành công trong mọi hệ thống, nhưng đủ để cần kiểm tra phiên và hành động sau đó.

### Đội an toàn thông tin nên làm gì?

- Xác định **request_id, loại challenge, kết quả, thời gian, nguồn thử đăng nhập**.
- Kiểm tra có **phiên mới, refresh token hoặc quyền truy cập** nào đã được cấp sau phản hồi không.
- Nếu có nghi ngờ chiếm quyền, **thu hồi các phiên và token liên quan**, cân nhắc vô hiệu hóa tạm hoặc reset credential theo chính sách.
- Kiểm tra **authenticator mới, số khôi phục, phương thức đăng nhập thay thế, OAuth grants** và thay đổi quyền gần đây.
- Rà soát hành động hậu đăng nhập: đọc/tải dữ liệu, gửi thư, tạo token, thay người nhận, tạo rule chuyển tiếp, đổi chính sách.
- Ngăn các lượt thử tiếp theo và đánh giá liệu tài khoản khác có bị nhắm bằng cùng hình thức không.
- Lưu dấu vết phục vụ điều tra, nhưng **không sao chép secrets vào ticket hoặc chat**.
- Khi đã xác định phạm vi, khôi phục quyền theo quy trình có xác minh đủ mạnh.

**Đổi mật khẩu đơn thuần có thể chưa đủ** nếu kẻ tấn công đã có session token, refresh token hoặc thêm authenticator của họ. Cần xem toàn bộ vòng đời phiên và quyền cấp sau đăng nhập.

## 16. Khôi phục và hỗ trợ: không tạo đường vòng mới

Kẻ tấn công có thể tiếp tục giả danh khi nạn nhân báo sự cố: “Để hủy yêu cầu này, hãy phê duyệt một lần nữa” hoặc “Tôi sẽ tắt MFA giúp bạn”. Một quy trình hỗ trợ thiếu kiểm soát có thể biến sự cố ban đầu thành chiếm quyền hoàn toàn.

### Nguyên tắc cho bộ phận hỗ trợ

- **Không yêu cầu người dùng chấp nhận yêu cầu đăng nhập không do họ tự tạo.**
- **Không hỏi mật khẩu, OTP, PIN hoặc recovery code** qua điện thoại/chat.
- **Không tắt MFA chỉ vì người gọi biết thông tin cá nhân dễ tìm.**
- Kiểm tra danh tính bằng **quy trình recovery đã được tổ chức phê duyệt** và phù hợp mức rủi ro.
- Tách người **đề nghị thay đổi** và người **phê duyệt** đối với quyền cao khi cần.
- Gửi thông báo khi thêm/xóa authenticator hoặc thay recovery channel.
- Ghi nhận thay đổi cùng danh tính người thực hiện, thời điểm, phạm vi và lý do.
- Thu hồi hoặc hạn chế phiên đáng ngờ **trước khi** cấp lại quyền nếu đánh giá rủi ro yêu cầu.

### Authenticator dự phòng

Khóa bảo mật hoặc phương thức dự phòng đã đăng ký có thể hỗ trợ người dùng khi mất điện thoại. **Mã khôi phục một lần** cũng có thể cần, nhưng phải được lưu giữ an toàn và bị thu hồi/đánh dấu đã dùng đúng cách.

**Recovery không tự là MFA.** Đây là quy trình khôi phục đặc quyền truy cập có thể trở thành điểm yếu nhất của hệ thống nếu việc chứng minh danh tính ở đây kém hơn nhiều so với đăng nhập thông thường.

## 17. Khả năng tiếp cận và trải nghiệm an toàn

Một thiết kế phòng vệ hiệu quả không nên mặc định lỗi thuộc về người dùng khi họ bị làm phiền hoặc thao túng.

Các câu hỏi UX quan trọng:

- Thông báo có **đủ rõ để biết yêu cầu không do mình khởi tạo**?
- Người không nhìn rõ, có khó khăn vận động hoặc dùng công nghệ hỗ trợ có thể **từ chối an toàn**?
- Có quá nhiều bước hoặc nhiều thông báo giống nhau khiến người dùng thường xuyên thao tác theo thói quen?
- Khi từ chối, người dùng có biết **điều gì sẽ xảy ra** và tìm hỗ trợ ở đâu?
- Có biện pháp khác cho người không có smartphone hoặc không thể sử dụng một phương thức sinh trắc học?
- Yêu cầu phê duyệt có hiển thị **dữ liệu cá nhân nhạy cảm trên màn hình khóa** không?
- Khi dịch vụ mất kết nối, hệ thống có đường hỗ trợ an toàn mà không nới lỏng xác thực?
- Thông báo từ các dịch vụ khác nhau có đủ phân biệt để tránh nhầm lẫn không?

**Dễ dùng và an toàn không phải hai mục tiêu loại trừ nhau.** Giao diện ít thông báo hơn nhưng đúng thời điểm, mô tả rõ hành động và cung cấp đường báo cáo lạ có thể giảm cả sai sót lẫn chi phí hỗ trợ.

## 18. Bộ tình huống thực tế để thực hành mô hình đe dọa

### Tình huống A — Người dùng đang họp trực tuyến

Một nhân viên không đăng nhập dịch vụ nào nhưng nhận yêu cầu phê duyệt trên điện thoại. Khi đang chia sẻ màn hình, họ nghĩ đó là bước đăng nhập nền.

**Phân tích:** đây có thể là yêu cầu thật của dịch vụ xuất phát từ thử đăng nhập gian lận. Người dùng nên từ chối và báo cáo. Đội bảo mật cần kiểm tra mật khẩu có thể đã lộ, chuỗi push và phiên có được cấp hay không.

### Tình huống B — Nhiều lần phê duyệt liên tiếp

Tài khoản nhận hàng loạt yêu cầu trong một khoảng thời gian ngắn; sau một chuỗi từ chối, người dùng chấp nhận một yêu cầu vì muốn dừng thông báo.

**Phân tích:** mô hình **push fatigue**. Cần rate limit/cooldown, “Not me”, phát hiện chấp nhận sau nhiều từ chối, điều tra phiên mới và thay thông tin đăng nhập nếu có dấu hiệu rò rỉ.

### Tình huống C — Giả danh nhân viên hỗ trợ

Người dùng đang online nhận cuộc gọi tự xưng là hỗ trợ. Cùng lúc xuất hiện yêu cầu phê duyệt MFA.

**Phân tích:** tín hiệu xã hội tạo ngữ cảnh giả. Cần kênh hỗ trợ xác minh độc lập, cấm yêu cầu phê duyệt hộ, xem lại nguồn challenge và kiểm tra tài khoản nếu đã chấp nhận.

### Tình huống D — Number matching vẫn bị lừa

Người dùng đang ở một trang đăng nhập giả và nhận hướng dẫn chọn số tương ứng trong authenticator.

**Phân tích:** number matching giúp chống chấp nhận push mù quáng nhưng **không thay xác thực nguồn gốc của trang**. Phương thức FIDO/WebAuthn có origin binding có thể giảm kiểu relay phổ biến này; đồng thời cần nhận biết trang giả và bảo vệ recovery.

### Tình huống E — Hộp thoại cấp quyền ứng dụng

Một nhân viên đã đăng nhập bằng MFA thật, sau đó bị dẫn tới hộp thoại yêu cầu một ứng dụng chưa được duyệt đọc email và tài liệu.

**Phân tích:** đây chủ yếu là **consent phishing**, không phải MFA push bombing. Cần quản lý OAuth consent, scope và token/grants; xác thực mạnh ở đầu phiên **không tự ngăn quyết định cấp quyền sai**.

### Tình huống F — Phê duyệt thay đổi người nhận tiền

Một thông báo trên điện thoại chỉ ghi “Xác nhận giao dịch” nhưng không hiển thị người nhận hoặc số tiền. Người dùng tưởng đang xác minh đăng nhập.

**Phân tích:** thiếu **transaction binding** và mô tả nội dung có ý nghĩa. Phê duyệt giao dịch cần chỉ rõ đích, giá trị và loại hành động, để người dùng từ chối nếu khác ý định.

### Tình huống G — Phê duyệt thêm thiết bị mới

Sau một lần đăng nhập đáng ngờ, lịch sử bảo mật có một authenticator mới được thêm vào tài khoản.

**Phân tích:** nguy cơ duy trì truy cập lâu dài. Cần kiểm tra bước enrollment, thu hồi authenticator trái phép, session/refresh tokens, các phương thức recovery và lịch sử hành động.

### Tình huống H — Người dùng chủ động từ chối nhiều lần

Một nhân viên thấy ba yêu cầu bất ngờ và từ chối cả ba; hệ thống cảnh báo vì tần suất cao.

**Phân tích:** đây có thể là một tín hiệu **phòng vệ đúng** của người dùng. Không tự kỷ luật hoặc khóa họ vĩnh viễn chỉ vì nhiều lần từ chối. Nên hỗ trợ bảo vệ tài khoản, điều tra nguồn thử đăng nhập và tránh cơ chế bị lợi dụng gây từ chối dịch vụ.

## 19. Kiểm thử kiểm soát trước khi triển khai

Các tình huống kiểm thử nên dùng **môi trường giả lập, tài khoản thử và dữ liệu không nhạy cảm**, không thực hiện các chiến dịch push hoặc phishing với tài khoản người dùng thật nếu không có chương trình kiểm thử được phê duyệt.

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Có challenge khi người dùng không bắt đầu đăng nhập | Người dùng có thể từ chối/báo cáo; không cấp phiên |
| Nhiều yêu cầu MFA liên tiếp | Giới hạn/cooldown hợp lý; có cảnh báo, không spam vô hạn |
| Challenge đã hết hạn được phê duyệt muộn | Không cấp quyền |
| Phản hồi challenge bị gửi lại | Không sử dụng lại để cấp phiên |
| Phê duyệt challenge cho phiên A | Không cấp phiên B |
| Một yêu cầu bị từ chối | Không tự chuyển sang trạng thái thành công |
| Number matching không trùng | Không phê duyệt |
| Number matching trùng nhưng người dùng không tự khởi tạo | Hướng dẫn từ chối; kiểm soát nguồn gốc/phishing cần được đánh giá riêng |
| Hộp thoại cấp quyền ứng dụng lạ | Hiển thị đầy đủ app/scopes; quy trình phê duyệt theo policy |
| Yêu cầu phê duyệt giao dịch | Gắn chính xác nội dung giao dịch với phản hồi |
| Thêm authenticator mới | Yêu cầu xác minh mạnh, thông báo và audit |
| Nhiều lần “Not me” | Điều tra/giảm rủi ro, không khóa người dùng vô cớ |
| Người dùng đã phê duyệt nhầm | Có quy trình thu hồi phiên/token và kiểm tra yếu tố mới |
| Risk engine mất khả dụng | Không tự bỏ yêu cầu MFA bắt buộc |
| Thiết bị bị mất hoặc người dùng cần accessibility support | Có recovery/alternative an toàn |
| Đăng nhập trên phương thức FIDO/WebAuthn | Challenge và origin/RP ID được kiểm tra đúng |
| Log theo dõi yêu cầu | Có correlation ID, không lưu OTP/PIN/secret |

### Tiêu chí đo hiệu quả

- **Tỷ lệ phê duyệt nhầm** trong kịch bản thử an toàn được phê duyệt.
- **Tần suất thông báo** và tỷ lệ báo cáo “Not me”.
- **Số lần phát hiện sự kiện bất thường trước khi cấp phiên**.
- **Tỷ lệ false positive** ảnh hưởng người dùng hợp lệ.
- **Thời gian thu hồi phiên và authenticator trái phép** khi có sự cố.
- **Khả năng tái hiện bằng chứng**: request_id, kết quả, policy và trạng thái token.
- **Tỷ lệ xử lý thành công** của phương thức thay thế/khôi phục hợp lệ.

Không nên đo thành công chỉ bằng **số lần người dùng bấm Deny**: nếu hệ thống tạo quá nhiều push, số Deny tăng cũng có thể cho thấy trải nghiệm và khả năng bảo vệ đang kém.

## 20. Checklist mô hình đe dọa và nghiệm thu

- [ ] Đã phân biệt **thông báo thật do kẻ tấn công khởi tạo** với **giao diện giả mạo**.
- [ ] Đã phân loại riêng **đăng nhập**, **cấp quyền ứng dụng**, **phê duyệt giao dịch** và **đăng ký authenticator**.
- [ ] Mỗi challenge có **phạm vi, thời hạn, trạng thái và liên kết phiên/tài khoản** được kiểm tra.
- [ ] Phản hồi hết hạn, từ chối hoặc đã dùng không cấp quyền.
- [ ] Không cho phép yêu cầu push lặp vô hạn; có chống spam và bảo vệ chống DoS.
- [ ] Người dùng được nhìn thấy ngữ cảnh có ý nghĩa, có **Từ chối/Không phải tôi**.
- [ ] Number matching được dùng đúng vai trò, không được quảng cáo là chống phishing tuyệt đối.
- [ ] Tài khoản rủi ro cao ưu tiên **phishing-resistant MFA** khi phù hợp.
- [ ] Phê duyệt quyền hoặc giao dịch hiển thị **đúng nội dung được cấp/xác nhận**.
- [ ] Thay đổi yếu tố, recovery và quyền cao yêu cầu **step-up** đúng chính sách.
- [ ] Nhân viên hỗ trợ không yêu cầu người dùng đọc OTP hoặc phê duyệt đăng nhập hộ.
- [ ] Có giám sát nhiều push/từ chối/chấp nhận bất thường, không lạm dụng IP/vị trí như bằng chứng tuyệt đối.
- [ ] Có khả năng **thu hồi phiên, refresh token, grant quyền ứng dụng và authenticator trái phép**.
- [ ] Nhật ký giữ metadata đủ điều tra nhưng không lưu mật khẩu, mã OTP hay private key.
- [ ] Quy trình từ chối, mất thiết bị, accessibility và recovery không tạo đường vòng yếu hơn.
- [ ] Đã kiểm thử cả **thành công, từ chối, hết hạn, replay, nhầm phiên, lỗi hệ thống và ứng phó sự cố**.
- [ ] Quyết định bảo mật không chỉ đặt gánh nặng lên trí nhớ và sự tập trung của người dùng.

## 21. Bài tập tự đánh giá

**Bài 1 — Yêu cầu thật hay giả?** Người dùng nhận push từ ứng dụng xác thực chính thức nhưng không hề đăng nhập. Yêu cầu có thể thật về mặt kỹ thuật không? Vì sao vẫn phải từ chối?

**Bài 2 — Tiền đề của push fatigue.** Kẻ tấn công muốn tạo nhiều yêu cầu MFA cho một tài khoản. Hãy xác định những điều kiện thường cần có và biện pháp ở lớp xác thực ban đầu để giảm cơ hội.

**Bài 3 — Ranh giới tin cậy.** Vẽ sơ đồ gồm người dùng, dịch vụ định danh, authenticator, phiên đăng nhập và kẻ tấn công. Đánh dấu vị trí mà phản hồi bị nhầm thành sự đồng ý của chủ tài khoản.

**Bài 4 — Number matching.** Vì sao việc phải chọn số giống nhau làm giảm chấp nhận mù quáng? Trong tình huống nạn nhân đang tương tác với trang giả, phương pháp này còn giới hạn gì?

**Bài 5 — Chống phishing.** So sánh TOTP, push number matching và FIDO/WebAuthn ở khả năng bị chuyển tiếp theo thời gian thực. Giải thích ý nghĩa của **origin binding**.

**Bài 6 — Consent phishing.** Một người đăng nhập bằng MFA tốt nhưng nhấn chấp thuận cho ứng dụng lạ đọc thư. Đây có phải là lỗi của yếu tố MFA không? Những loại quyền/token nào cần được rà soát?

**Bài 7 — Transaction binding.** Một hộp thoại chỉ ghi “Có đồng ý không?” trước khi đổi tài khoản nhận tiền. Hãy đề xuất thông tin tối thiểu người dùng phải được xem và điều kiện gắn phê duyệt với giao dịch.

**Bài 8 — Giám sát.** Có 12 lượt push trong ít phút, 11 lượt bị từ chối và lượt cuối được chấp nhận. Chỉ ra ba bước điều tra trước khi kết luận tài khoản đã bị chiếm.

**Bài 9 — Khôi phục.** Người dùng đã lỡ phê duyệt một yêu cầu lạ rồi đổi mật khẩu. Những yếu tố hoặc phiên nào vẫn cần được kiểm tra và thu hồi?

**Bài 10 — Chính sách hỗ trợ.** Một người tự xưng IT yêu cầu nhân viên bấm Accept để “hủy lỗi MFA”. Viết ba quy tắc giúp nhân viên xác minh và báo cáo qua kênh độc lập.

**Bài 11 — Chống DoS.** Nếu nhiều yêu cầu bị từ chối đều tự khóa tài khoản ngay lập tức, kẻ tấn công có thể lợi dụng điều gì? Thiết kế phản ứng cân bằng giữa bảo vệ và tính sẵn sàng.

**Bài 12 — Kiểm thử.** Đề xuất ma trận cho các trạng thái **pending, approved, denied, expired** và trường hợp phản hồi nhầm phiên. Mỗi trạng thái phải dẫn tới quyết định cấp quyền nào?

### Gợi ý kiểm tra nhanh

- **Push từ ứng dụng thật vẫn có thể bắt nguồn từ hành vi gian lận.** Nạn nhân không khởi tạo thì không phê duyệt.
- **Number matching** cải thiện trải nghiệm và giảm push fatigue nhưng không thay thế **phishing-resistant origin binding**.
- **Phê duyệt cấp quyền ứng dụng hoặc giao dịch** có thể bị lừa ngay cả khi bước đăng nhập đã đạt MFA.
- **Hành động sau khi phê duyệt nhầm** phải kiểm tra cả phiên, token, authenticator và grant quyền, không dừng ở đổi mật khẩu.
- **Lời nhắc rõ ràng, giới hạn yêu cầu, giám sát và kênh báo cáo** là trách nhiệm của thiết kế hệ thống, không chỉ của người dùng.

## 22. Tổng kết

Mối đe dọa **lạm dụng yêu cầu phê duyệt giả khi nạn nhân đang trực tuyến** khai thác sự chênh lệch giữa **phản hồi kỹ thuật hợp lệ** và **ý định thật của chủ tài khoản**. Một thông báo có thể phát ra từ dịch vụ thật mà vẫn phục vụ một lượt đăng nhập gian lận; một giao diện giả có thể dẫn người dùng tới việc cấp quyền hoặc xác nhận một hành động nguy hiểm.

Để giảm rủi ro, cần kết hợp:

- **MFA có khả năng chống phishing** phù hợp độ nhạy tài khoản, nhất là với quyền quản trị.
- **Giới hạn yêu cầu phê duyệt** và kiểm soát challenge/phiên để chống spam, replay và nhầm phiên.
- **Giao diện nêu rõ hành động**, có đường từ chối/báo cáo và tránh thúc ép người dùng.
- **Ràng buộc nội dung giao dịch và quyền ứng dụng** thay vì dùng một nút đồng ý mơ hồ.
- **Bảo vệ enrollment, recovery, phiên và token** để phản ứng sau khi có phê duyệt nhầm.
- **Giám sát và ứng phó dựa trên bằng chứng**, không chỉ trên cảm nhận hoặc IP/vị trí.

Một hệ thống an toàn không chỉ hỏi **“Người dùng đã bấm Chấp nhận chưa?”**, mà phải chứng minh được **“Yêu cầu này có hợp lệ, gắn đúng danh tính–phiên–hành động, và quyết định phê duyệt có đủ ngữ cảnh để đáng tin không?”**. Đó là trọng tâm khi mô hình hóa và phòng vệ trước việc lạm dụng phê duyệt thời gian thực.

### Tài liệu định hướng đọc thêm

- **NIST Digital Identity Guidelines (SP 800-63B):** authenticator, authentication assurance, phishing resistance và quản lý phiên.
- **OWASP Multifactor Authentication Cheat Sheet:** yếu tố xác thực, push notifications, bypass/recovery và kiểm soát rủi ro.
- **FIDO Alliance / W3C WebAuthn:** xác thực khóa công khai, ràng buộc dịch vụ, user presence và user verification.
- **OWASP Authentication Cheat Sheet:** tái xác thực, đăng nhập bất thường và vòng đời xác thực.
- **Hướng dẫn ứng phó sự cố và quản trị quyền của tổ chức:** thu hồi phiên/token, điều tra quyền ứng dụng và khôi phục danh tính.

Khi áp dụng vào sản phẩm thật, cần đối chiếu tài liệu/tiêu chuẩn ở **phiên bản hiện hành**, thử nghiệm trên dữ liệu và môi trường được phép, và không xem một giải pháp đơn lẻ là đủ để loại bỏ mọi kiểu lừa phê duyệt.
