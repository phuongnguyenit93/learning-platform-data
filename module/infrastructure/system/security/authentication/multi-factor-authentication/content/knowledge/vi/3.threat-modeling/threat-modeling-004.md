# SIM swap, chuyển số và chiếm đoạt kênh liên lạc

## 1. Vì sao số điện thoại là một điểm yếu quan trọng của MFA?

Một người có thể đặt mật khẩu mạnh, bật xác thực đa yếu tố (MFA), giữ điện thoại cẩn thận và vẫn bị đe dọa nếu **số điện thoại dùng để nhận mã xác thực bị chuyển sang SIM/eSIM khác**. Trong trường hợp này, kẻ xấu không nhất thiết phải cầm điện thoại của nạn nhân: chúng tìm cách khiến hạ tầng viễn thông định tuyến cuộc gọi và SMS của số đó đến một thiết bị khác.

Tình huống điển hình: một người đột ngột mất sóng di động dù đang ở nơi thường có kết nối; không lâu sau, một dịch vụ gửi thông báo yêu cầu đặt lại mật khẩu hoặc thay đổi số điện thoại. Đây là **dấu hiệu cần kiểm tra khẩn cấp**, không phải bằng chứng chắc chắn đã có SIM swap: lỗi nhà mạng, hỏng SIM hoặc sự cố thiết bị cũng có thể tạo triệu chứng tương tự.

Bài học thuộc chương **Mô hình đe dọa** của module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Đây là nội dung **bảo mật hệ thống nói chung**, không gắn với bất kỳ ngôn ngữ lập trình hay nhà cung cấp cụ thể nào.

> **Ý chính:** Số điện thoại là một **kênh liên lạc có thể thay đổi chủ thể kiểm soát**. Mã OTP gửi qua SMS hoặc cuộc gọi chỉ chứng minh ai đang nhận được thông điệp qua kênh tại thời điểm đó, **không tự chứng minh đúng người đã được định danh ban đầu**. Bảo vệ MFA phải xét cả vòng đời số điện thoại, quy trình chuyển số, khôi phục tài khoản, phiên đăng nhập và quyền của nhân viên hỗ trợ.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **SIM swap**, **port-out/chuyển mạng giữ số**, **cấp lại eSIM**, **chuyển tiếp cuộc gọi**, **đánh cắp thiết bị** và **tái cấp phát số đã bỏ**.
2. Giải thích tại sao chiếm quyền nhận SMS/thoại có thể làm suy yếu MFA hoặc quy trình khôi phục tài khoản.
3. Xác định tài sản cần bảo vệ, tác nhân, bề mặt tấn công và **ranh giới tin cậy** trong luồng xác thực qua số điện thoại.
4. Mô tả chuỗi rủi ro ở mức khái niệm mà không nhầm mất số điện thoại với việc mọi tài khoản tự động bị chiếm.
5. Đánh giá các biện pháp của **người dùng, nhà mạng, dịch vụ trực tuyến và tổ chức quản lý danh tính**.
6. Lựa chọn phương thức MFA theo mức rủi ro và hiểu giới hạn của TOTP, push, passkey và khóa bảo mật.
7. Thiết kế quy trình **đổi số/khôi phục yếu tố xác thực** không tạo một đường vòng yếu hơn đăng nhập thường.
8. Nhận biết dấu hiệu nghi vấn, ưu tiên ứng phó và kiểm tra phạm vi ảnh hưởng sau sự cố.
9. Dùng bảng đe dọa, ma trận kiểm soát và tình huống để tự đánh giá thiết kế MFA.
10. Phân biệt kết luận có bằng chứng với giả định khi điều tra một sự kiện bất thường.

## 3. Phân biệt chính xác các hình thức chiếm đoạt kênh

Không nên gọi mọi sự cố điện thoại là “SIM swap”. Các đường tấn công có nguyên nhân và cách xử lý khác nhau.

| Hiện tượng | Điều gì xảy ra? | Nạn nhân còn giữ điện thoại? | Rủi ro trực tiếp |
|---|---|---|---|
| **SIM swap trái phép** | Dịch vụ di động gắn số thuê bao với SIM khác không được chủ tài khoản cho phép | Thường có | SMS/cuộc gọi có thể đến SIM mới |
| **Cấp lại eSIM trái phép** | Hồ sơ eSIM của số được kích hoạt/chuyển sang thiết bị khác trái phép | Thường có | Rủi ro tương tự SIM swap, dù không có SIM vật lý |
| **Port-out fraud** | Số được chuyển sang một nhà mạng/nhà cung cấp khác khi chủ thuê bao không cho phép | Thường có | Nhà cung cấp mới có thể nhận SMS/cuộc gọi của số |
| **Call forwarding bị lạm dụng** | Một số cuộc gọi được chuyển đến số/đích khác | Có thể có | Nghe lén cuộc gọi hoặc nhận OTP qua thoại; không mặc nhiên chiếm SMS |
| **Chiếm tài khoản nhà mạng** | Người khác điều khiển tài khoản quản lý dịch vụ di động | Có | Có thể yêu cầu đổi SIM, chuyển số hoặc thay thông tin khôi phục tùy chính sách |
| **Mất/đánh cắp điện thoại** | Thiết bị vật lý không còn trong tay chủ sở hữu | Không | Truy cập thiết bị, thông báo, ứng dụng hoặc phiên đã mở nếu bảo vệ yếu |
| **Tái cấp phát số** | Số cũ bị thu hồi rồi cấp cho người khác sau thời gian không sử dụng | Không nhất thiết | Tài khoản còn liên kết số cũ có thể gửi OTP/thông báo cho người mới |
| **Chiếm email/tài khoản nhắn tin** | Một kênh khác bị truy cập trái phép | Có thể có | Reset mật khẩu, xem thông báo hoặc điều khiển luồng khôi phục |

**SIM swap** và **port-out** là hai cơ chế chuyển quyền nhận thông tin khác nhau: trường hợp thứ nhất có thể diễn ra trong cùng nhà mạng, trường hợp thứ hai là chuyển số sang nhà cung cấp khác. Cả hai đều có thể là **hoạt động hợp pháp** khi chủ số yêu cầu. Chỉ khi thực hiện trái phép hoặc dựa trên giả mạo danh tính mới trở thành hành vi gian lận.

### Ba khái niệm “PIN” dễ gây nhầm

- **SIM PIN:** khóa việc sử dụng SIM khi thiết bị khởi động hoặc SIM được cắm vào máy khác; có thể hữu ích khi mất SIM vật lý.
- **PIN/mật khẩu tài khoản nhà mạng:** bảo vệ thao tác quản lý thuê bao hoặc xác minh khách hàng theo chính sách nhà mạng.
- **Mã chuyển số/khóa chuyển mạng (nếu nhà mạng cung cấp):** bổ sung điều kiện hoặc ngăn yêu cầu chuyển số.

**SIM PIN không tự ngăn** người khác lợi dụng quy trình hỗ trợ để xin cấp SIM/eSIM mới. Bảo vệ giao dịch tại nhà mạng cần một lớp kiểm soát riêng. Tên gọi và tính năng có thể khác theo quốc gia và nhà mạng; người dùng phải kiểm tra tính năng thực tế của nhà cung cấp.

## 4. SMS/thoại đứng ở đâu trong xác thực đa yếu tố?

MFA kết hợp các yếu tố khác nhóm như **điều biết**, **điều có** và **đặc điểm sinh trắc**. Khi dùng **mật khẩu + mã OTP gửi SMS**, mật khẩu là yếu tố kiến thức; khả năng nhận mã qua kênh đã đăng ký được dùng như một bằng chứng về kiểm soát thiết bị/kênh.

Nhưng bằng chứng này có **giới hạn**: số thuê bao do nhà mạng quản lý, có thể bị chuyển hoặc tái cấp. Người nhận mã không nhất thiết là người sở hữu hợp pháp tài khoản dịch vụ đang đăng nhập.

Ví dụ: dịch vụ gửi mã đến số `09xx xxx xxx`. Điều dịch vụ biết là **mã đã được gửi đến số đã đăng ký** và có người nhập lại mã đúng. Dịch vụ không thể chỉ từ đó kết luận rằng SIM hiện tại vẫn thuộc người từng đăng ký, hay rằng quá trình chuyển số gần đây đã được xác minh chính đáng.

### NIST đánh giá ra sao?

NIST SP 800-63B-4 xếp việc dùng **mạng điện thoại công cộng (PSTN), bao gồm SMS/thoại, để gửi mã xác thực ngoài băng** vào loại **restricted authenticator** – phương thức được phép trong những điều kiện/giới hạn và phải xét rủi ro; đây **không phải** tuyên bố rằng mọi dịch vụ và mọi quốc gia đều cấm dùng SMS MFA. Hướng dẫn yêu cầu xem việc **đặt/thay số điện thoại đã đăng ký** như **gắn một authenticator mới**, đồng thời cân nhắc tín hiệu bất thường như thay SIM, chuyển số hoặc đổi thiết bị.

Hướng xử lý theo rủi ro: cung cấp lựa chọn không phụ thuộc PSTN, ưu tiên phương thức chống phishing cho tài khoản nhạy cảm, không dùng SMS làm đường khôi phục mặc định yếu hơn cơ chế đăng nhập chính.

Nguồn: [NIST SP 800-63B-4 – Authentication Using the PSTN](https://pages.nist.gov/800-63-4/sp800-63b.html).

## 5. Mô hình đe dọa: tài sản, tác nhân và mục tiêu

Mô hình đe dọa là cách đặt câu hỏi có cấu trúc: **cần bảo vệ điều gì, ai có thể tác động, qua ranh giới nào, hậu quả gì, kiểm soát nằm ở đâu và còn rủi ro nào**.

### 5.1. Tài sản cần bảo vệ

| Tài sản | Vì sao quan trọng? | Hậu quả khi bị xâm phạm |
|---|---|---|
| Quyền quản lý số điện thoại | Quyết định ai nhận cuộc gọi/SMS | Chiếm kênh OTP, gián đoạn liên lạc |
| Tài khoản nhà mạng | Cho phép thao tác SIM, eSIM, chuyển số | Thay đổi thuê bao trái phép |
| Mật khẩu và yếu tố MFA | Kiểm soát xác thực tài khoản trực tuyến | Đăng nhập hoặc khôi phục trái phép |
| Email chính | Nhận thông báo, liên kết reset, dữ liệu cá nhân | Tấn công dây chuyền nhiều tài khoản |
| Tài khoản ngân hàng/tài chính | Truy cập tiền, giao dịch, dữ liệu nhạy cảm | Gian lận, thay đổi người thụ hưởng |
| Danh tính số/SSO | Mở đường vào nhiều ứng dụng | Mở rộng phạm vi sự cố |
| Phiên đăng nhập và token | Giữ quyền truy cập sau xác thực | MFA không nhất thiết được hỏi lại |
| Nhật ký và thông báo độc lập | Phát hiện, xác minh, xử lý sự cố | Chậm phát hiện và khó truy vết |

### 5.2. Các tác nhân

- **Chủ thuê bao hợp lệ:** cần đổi máy, làm lại SIM, chuyển nhà mạng hoặc khôi phục sau khi mất điện thoại.
- **Người giả mạo từ bên ngoài:** tìm cách được công nhận là chủ số hoặc giành quyền vào tài khoản dịch vụ.
- **Người có quyền nội bộ bị lạm dụng:** tài khoản hoặc quyền của nhân viên hỗ trợ/đối tác có thể bị sử dụng sai.
- **Kẻ gian kiểm soát một tài khoản liên quan:** ví dụ email, tài khoản nhà mạng, phiên đăng nhập hoặc dữ liệu định danh bị lộ.
- **Nhà mạng, IdP, ứng dụng, tổ chức tài chính:** các **bên phòng vệ** có trách nhiệm riêng, không phải một hệ thống thống nhất.

**Không giả định** mọi sự cố do “nhân viên nhà mạng thông đồng”. Thất bại có thể đến từ quy trình xác minh yếu, chiếm tài khoản tự phục vụ, lạm dụng quyền hoặc sai sót vận hành. Mô hình phải phân biệt **giả thuyết** và **bằng chứng điều tra**.

## 6. Luồng dữ liệu và những ranh giới tin cậy

~~~mermaid
flowchart LR
    U["Chủ thuê bao"] -->|"Đăng ký số, yêu cầu dịch vụ"| TEL["Nhà mạng<br/>quản lý thuê bao, SIM/eSIM, chuyển số"]
    TEL -->|"Định tuyến SMS/thoại"| P["Thiết bị đang nhận số"]
    U -->|"Mở tài khoản"| SVC["Dịch vụ trực tuyến<br/>ngân hàng, email, IdP..."]
    SVC -->|"Gửi OTP/thông báo qua PSTN"| TEL
    P -->|"Người nhận nhập mã"| SVC
    SVC -->|"Cấp phiên/token sau khi đủ điều kiện"| ACC["Tài khoản và tài nguyên"]
    A["Người giả mạo / tài khoản bị chiếm"] -.->|"Tìm cách làm sai lệch quyền quản lý số"| TEL
    A -.->|"Tìm cách lạm dụng reset và phiên"| SVC
~~~

Đây là **sơ đồ khái niệm**, không mô tả chi tiết giao thức hay thủ tục nội bộ của bất kỳ nhà mạng nào.

Các điểm chuyển trách nhiệm cần chú ý:

1. **Chủ thuê bao → nhà mạng:** nhà mạng phải xác minh ai được phép đổi SIM hoặc chuyển số.
2. **Nhà mạng → thiết bị đang nhận:** mạng định tuyến tới SIM/eSIM/đích hiện được cấp quyền; đây không phải bằng chứng chắc chắn về danh tính của người đang cầm thiết bị.
3. **Dịch vụ → nhà mạng:** dịch vụ dùng số điện thoại làm kênh gửi mã nhưng thường không tự kiểm soát quá trình cấp/chuyển số.
4. **Dịch vụ → người nhập OTP:** OTP đúng là tín hiệu kiểm soát **kênh nhận tại thời điểm đó**, không đủ thay cho toàn bộ xác minh danh tính.
5. **Dịch vụ → phiên/token:** phiên được phát hành có thể tồn tại sau khi số bị thu hồi hoặc trả lại chủ cũ.
6. **Hỗ trợ khách hàng → quy trình khôi phục:** nếu reset yếu tố xác thực chỉ dựa trên việc nhận SMS, kẻ đang chiếm số có thể cố tận dụng vòng lặp này.

Điểm nguy hiểm nhất là khi một hệ thống **tin kết quả của hệ thống khác vượt quá mức mà kết quả đó thực sự chứng minh**.

## 7. Chuỗi sự kiện rủi ro ở mức khái niệm

~~~mermaid
flowchart TD
    A["Thông tin tài khoản/thuê bao bị lộ<br/>hoặc quy trình quản lý số yếu"] --> B["Yêu cầu chuyển quyền nhận số trái phép"]
    B --> C{"Nhà mạng chặn được?"}
    C -- Có --> D["Từ chối, thông báo và ghi nhận"]
    C -- Không --> E["SMS/thoại có thể chuyển tới kênh khác"]
    E --> F{"Dịch vụ có phụ thuộc SMS/thoại?"}
    F -- Không --> G["Đường SIM swap đơn lẻ bị hạn chế"]
    F -- Có --> H["Nguy cơ lạm dụng OTP hoặc recovery"]
    H --> I{"Còn yêu cầu xác thực độc lập<br/>và kiểm tra rủi ro?"}
    I -- Có --> J["Giảm nguy cơ chiếm tài khoản"]
    I -- Không --> K["Có thể phát sinh tài khoản/phiên bị chiếm"]
    K --> L["Rủi ro dữ liệu, tài chính,<br/>quyền và danh tính liên quan"]
~~~

**Không suy luận “SIM swap thành công = mọi tài khoản bị chiếm”.** Muốn đi từ quyền nhận SMS tới một tài khoản, kẻ gian thường còn cần thêm điều kiện: biết mật khẩu, có quyền dùng quy trình khôi phục, chiếm một phiên liên quan, hoặc dịch vụ cho phép reset dựa quá nhiều vào số. Mức ảnh hưởng phụ thuộc thiết kế của từng dịch vụ.

### Các cơ chế làm sự cố lan rộng

- Một số điện thoại được dùng để nhận OTP cho **nhiều tài khoản**.
- Email chính cho phép đặt lại mật khẩu các dịch vụ khác.
- Tài khoản SSO/IdP cung cấp quyền truy cập nhiều ứng dụng.
- Dịch vụ còn cho phép **đổi phương thức MFA hoặc mật khẩu** qua SMS.
- Người dùng chỉ có **một kênh phục hồi duy nhất**, chính là số đang bị chiếm.
- Các phiên/token đã phát hành **không tự hết hiệu lực** khi có sự cố ở kênh điện thoại.

Vì thế, mức độ nguy hiểm không chỉ do số bị chuyển, mà còn do **các quan hệ phụ thuộc giữa số điện thoại và hệ sinh thái tài khoản**.

## 8. Phân loại đe dọa theo mô hình STRIDE

STRIDE là một cách rà soát câu hỏi bảo mật. Không nhất thiết mọi loại đều xảy ra trong một sự cố, nhưng khung này giúp tránh bỏ sót:

| Nhóm STRIDE | Tình huống đối với SIM/port-out | Tác động | Hướng kiểm soát |
|---|---|---|---|
| **Spoofing** – Giả mạo | Người không có quyền được nhầm là chủ thuê bao | Chuyển số/cấp lại SIM sai | Xác minh khách hàng độc lập, quản lý danh tính và quyền nhân viên |
| **Tampering** – Sửa đổi | Thông tin thuê bao hoặc phương thức liên hệ bị thay trái phép | Đổi kênh nhận mã/thông báo | Phê duyệt giao dịch, bảo vệ thay đổi nhạy cảm, audit |
| **Repudiation** – Chối bỏ | Không có bằng chứng ai phê duyệt thay SIM | Khó điều tra và xử lý tranh chấp | Nhật ký bất biến tương đối, mã giao dịch và truy vết người thực hiện |
| **Information Disclosure** – Lộ thông tin | SMS OTP, dữ liệu tài khoản, lịch sử liên lạc bị lộ | Chiếm tài khoản hoặc lộ riêng tư | Giảm phụ thuộc SMS, phân loại/giới hạn dữ liệu |
| **Denial of Service** – Gián đoạn | SIM của chủ thuê bao mất dịch vụ sau chuyển trái phép | Mất khả năng gọi, nhận mã, liên hệ hỗ trợ | Khóa chuyển số, phát hiện bất thường, đường khôi phục độc lập |
| **Elevation of Privilege** – Leo thang quyền | Kiểm soát số được dùng để reset tài khoản đặc quyền | Truy cập quyền cao trái phép | Phishing-resistant MFA, step-up, bảo vệ thay/recovery authenticator |

### Quy tắc chẩn đoán

Không chỉ ghi “nguy cơ cao”. Với mỗi trường hợp cần trả lời:

- **Đầu vào có thể bị thao túng:** thông tin/phiên/yêu cầu nào?
- **Biện pháp hiện tại:** nhà mạng và ứng dụng xác minh ra sao?
- **Điều kiện cần:** có phải biết mật khẩu, có session hoặc có SMS fallback không?
- **Tác động:** chỉ gián đoạn liên lạc hay có khả năng mất tiền/dữ liệu?
- **Tín hiệu phát hiện:** bên nào quan sát được và có đủ độ tin cậy không?
- **Chủ sở hữu xử lý:** nhà mạng, IdP, ứng dụng, ngân hàng hay người dùng?
- **Rủi ro còn lại:** đường phụ nào chưa được kiểm soát?

## 9. Ví dụ thực tế 1 — Số điện thoại bị chuyển, tài khoản email gặp nguy cơ

**Bối cảnh giả định:** Người dùng A đăng nhập email bằng mật khẩu + mã SMS, đồng thời email đó là kênh khôi phục cho nhiều tài khoản. Một buổi chiều, SIM của A đột ngột mất dịch vụ; tiếp đó email cảnh báo đăng nhập lạ xuất hiện trên thiết bị vẫn có Wi-Fi.

**Không nên kết luận quá sớm:** sóng di động mất có thể là lỗi mạng, còn cảnh báo email có thể đến từ một nỗ lực đăng nhập thất bại. Chúng ta cần xác nhận có sự kiện đổi SIM/chuyển số hay không, và dịch vụ email có thực sự cấp phiên mới không.

### Phân tích

| Lớp | Câu hỏi |
|---|---|
| Thuê bao | Có yêu cầu cấp lại SIM/eSIM hoặc port-out mà A không thực hiện? |
| Xác thực | Email dùng SMS cho đăng nhập, reset hay cả hai? |
| Mật khẩu | Có bằng chứng mật khẩu bị lộ hoặc được reset không? |
| Tài khoản | Có factor mới, thiết bị mới, phiên/token mới hoặc thay recovery information? |
| Lan truyền | Email có thể đặt lại mật khẩu cho các tài khoản quan trọng khác? |
| Ứng phó | Có thể dùng phương thức **độc lập với số đang nghi bị chiếm** để khóa tài khoản không? |

**Bài học:** số điện thoại là một mắt xích. Khi tài khoản email trung tâm phụ thuộc số này, rủi ro còn mở rộng qua **quy trình đặt lại mật khẩu của các hệ thống khác**.

## 10. Ví dụ thực tế 2 — Ngân hàng có OTP SMS và giao dịch nhạy cảm

**Bối cảnh giả định:** Người dùng B đã bật SMS OTP cho ngân hàng. Một giao dịch có giá trị lớn được yêu cầu đúng thời điểm nhà mạng ghi nhận thay đổi SIM. Ngân hàng không thể tự mặc định mọi giao dịch lúc này là gian lận, nhưng cần đánh giá rủi ro.

### Cách phòng vệ theo lớp

1. Kiểm tra trạng thái tài khoản và phương thức xác thực đã đăng ký trước đó.
2. Nếu có tín hiệu thay SIM/chuyển số mới, **không dựa riêng vào OTP SMS** để phê duyệt thay thông tin người thụ hưởng hoặc giao dịch rủi ro cao.
3. Dùng yếu tố khác độc lập với số điện thoại, phù hợp chính sách (ví dụ xác thực mật mã gắn thiết bị đã tin cậy).
4. Tách yêu cầu **đăng nhập** khỏi yêu cầu **phê duyệt giao dịch**: giao dịch nhạy cảm có thể cần bước xác thực lại hoặc xác nhận theo ngữ cảnh.
5. Cảnh báo qua kênh đã được xác minh **khác** kênh SMS đang nghi bị chiếm.
6. Có cơ chế tạm giữ/kiểm tra thủ công khi mức rủi ro vượt ngưỡng được phê duyệt, kèm đường xử lý cho giao dịch hợp pháp.

Không phải ngân hàng nào cũng có dữ liệu về SIM change gần thời gian thực; nếu dùng dịch vụ cung cấp tín hiệu đó, phải đánh giá **độ chính xác, độ trễ, quyền riêng tư và khả năng xảy ra báo nhầm**.

## 11. Ví dụ thực tế 3 — Người dùng chuyển mạng hợp pháp

**Bối cảnh:** Người dùng C yêu cầu chuyển mạng giữ số, đồng thời đổi từ SIM vật lý sang eSIM. Các hệ thống chống gian lận có thể nhìn thấy dấu hiệu giống một sự cố.

### Phân biệt tín hiệu và kết luận

- **Tín hiệu:** số vừa thay SIM, eSIM hoặc nhà mạng.
- **Chưa phải kết luận:** người dùng bị chiếm số hoặc tài khoản đã bị tấn công.
- **Bước kiểm chứng:** thông báo từ nhà mạng, yêu cầu của người dùng, lịch sử tài khoản, bằng chứng xác thực độc lập và hành động phát sinh sau thay đổi.

Thiết kế tốt phải **ngăn hành vi gian lận nhưng vẫn hỗ trợ giao dịch hợp pháp**. Ví dụ có thể áp dụng xác minh tăng cường khi thay số, chứ không phải khóa vô thời hạn mọi tài khoản mỗi khi khách hàng đổi nhà mạng. Luôn có kênh hỗ trợ và cơ chế xử lý khiếu nại.

## 12. Phòng vệ dành cho cá nhân và chủ thuê bao

### 12.1. Giảm khả năng số bị chuyển trái phép

- Đặt **mật khẩu riêng, mạnh** cho tài khoản nhà mạng; không tái sử dụng với email hoặc dịch vụ tài chính.
- Bật MFA cho tài khoản trực tuyến của nhà mạng nếu có.
- Đặt **PIN/passcode quản lý thuê bao** hoặc yêu cầu xác minh tăng cường khi chuyển SIM/port-out nếu nhà mạng hỗ trợ.
- Sử dụng **khóa chuyển số/chặn cấp lại SIM (port/SIM lock)** nếu dịch vụ có cung cấp; kiểm tra quy trình mở khóa hợp lệ.
- Không chia sẻ mã xác minh, số PIN tài khoản nhà mạng, tài liệu định danh hoặc thông tin xác minh nhạy cảm cho người tự nhận là hỗ trợ qua kênh lạ.
- Giảm công khai thông tin cá nhân có thể bị dùng để giả mạo yêu cầu hỗ trợ.
- Kiểm tra thông báo thay SIM, thay thông tin liên hệ, chuyển số hoặc đăng nhập tài khoản nhà mạng.

**Quan trọng:** Không phải nhà mạng nào cũng cung cấp đúng các chức năng trên. Một **SIM PIN tại thiết bị** và **PIN/khóa yêu cầu chuyển số ở nhà mạng** không thể thay thế nhau.

### 12.2. Giảm phụ thuộc vào SMS MFA

- Ưu tiên **khóa bảo mật FIDO2/WebAuthn** hoặc **passkey với user verification phù hợp** cho email, IdP và tài khoản quan trọng.
- Nếu chưa có phương thức chống phishing, **TOTP authenticator app** thường tránh được phụ thuộc trực tiếp vào việc số điện thoại nhận SMS; vẫn cần phòng phishing và bảo vệ khôi phục ứng dụng.
- Đăng ký **phương thức dự phòng độc lập** trước khi có sự cố, theo chính sách của dịch vụ.
- Lưu recovery codes riêng tư, có biện pháp bảo vệ và tránh chỉ lưu trên chính điện thoại dễ bị mất.
- Kiểm tra và **tắt SMS fallback** khi dịch vụ cho phép mà không tạo nguy cơ người dùng bị khóa ngoài hoàn toàn.
- Tập trung bảo vệ email chính, vì tài khoản email thường là kênh khôi phục cho nhiều tài khoản khác.

**TOTP không tự động an toàn tuyệt đối:** mã TOTP vẫn có thể bị giả mạo trang đăng nhập lừa nhập và dùng lại theo thời gian thực. Việc đồng bộ/backup bí mật TOTP và quy trình reset tài khoản cũng tạo ranh giới tin cậy riêng. Passkey/khóa bảo mật cũng cần bảo vệ phiên, thiết bị và recovery.

### 12.3. Nhận biết tín hiệu bất thường

| Dấu hiệu | Có thể là gì? | Hành động phòng vệ |
|---|---|---|
| Mất sóng đột ngột bất thường | Lỗi hạ tầng, SIM hỏng, SIM swap/port-out | Xác minh trực tiếp với nhà mạng qua kênh chính thức |
| Thông báo đổi SIM/eSIM/nhà mạng không do mình yêu cầu | Giao dịch trái phép hoặc nhầm lẫn | Liên hệ nhà mạng và yêu cầu bảo vệ thuê bao ngay |
| SMS/thoại xác thực ngừng đến, dữ liệu di động không hoạt động | Mất kênh nhận, sự cố mạng | Kiểm tra tài khoản và số, không nhập mã theo link lạ |
| Thông báo đặt lại mật khẩu/đổi phương thức MFA lạ | Có người tìm cách truy cập tài khoản | Truy cập dịch vụ bằng địa chỉ đã biết, kiểm tra lịch sử |
| Phiên/thiết bị lạ trong tài khoản email hoặc tài chính | Có thể đã có truy cập trái phép | Thu hồi phiên, thay thông tin xác thực bằng thiết bị tin cậy |
| Thông báo giao dịch tài chính lạ | Có nguy cơ gian lận | Liên hệ ngay ngân hàng qua kênh chính thức, áp dụng khóa/tạm dừng phù hợp |

Các dấu hiệu này **không chứng minh riêng lẻ** việc SIM swap đã xảy ra. Nhưng khi xuất hiện cùng nhau, nên ưu tiên xử lý vì sự cố có thể tiến triển nhanh.

## 13. Phòng vệ dành cho nhà mạng và trung tâm hỗ trợ

Phần này mô tả **nguyên tắc quản trị chung**, không phải thủ tục kỹ thuật triển khai của một nhà mạng cụ thể.

### Kiểm soát trước giao dịch đổi SIM/port-out

1. **Xem thay SIM/eSIM và chuyển số là giao dịch rủi ro cao**, không chỉ là yêu cầu dịch vụ thông thường.
2. Xác minh khách hàng bằng phương thức phù hợp; **không dựa duy nhất vào OTP gửi tới số đang được yêu cầu chuyển** hoặc các câu hỏi dễ khai thác từ dữ liệu công khai.
3. Có cơ chế **account lock / port lock / SIM change lock** theo khả năng nhà mạng, với cách mở khóa hợp pháp được bảo vệ.
4. Phân quyền tối thiểu cho nhân viên và nhà thầu hỗ trợ; đánh giá các đường xử lý ngoại lệ.
5. Ghi nhận **ai yêu cầu, ai phê duyệt, từ kênh nào, khi nào và kết quả gì**, đồng thời giảm dữ liệu nhạy cảm trong log.
6. Thông báo yêu cầu thay đổi qua **kênh liên hệ đã được xác minh trước** và cơ chế không chỉ phụ thuộc số đang đổi.
7. Cung cấp kênh báo gian lận nhanh, khả năng điều tra, tạm chặn và khôi phục số hợp lệ.

### Quy trình khôi phục không được yếu hơn quy trình thay đổi

Nếu nhà mạng yêu cầu nhiều bước để cấp lại SIM lần đầu nhưng nhân viên hỗ trợ có thể bỏ kiểm tra qua một kênh “khẩn cấp” thiếu giám sát, kiểm soát chính sẽ bị vô hiệu hóa. Cần quản trị các ngoại lệ, tránh cấp đặc quyền rộng, huấn luyện chống giả mạo và có kiểm tra định kỳ.

**Lưu ý về quy định:** Các yêu cầu pháp lý cụ thể khác nhau theo quốc gia. Ví dụ tại Hoa Kỳ có quy tắc của FCC về bảo vệ trước SIM swap/port-out, gồm xác thực khách hàng, thông báo và cơ chế khóa tài khoản trong phạm vi áp dụng. Không suy diễn những quy định của FCC tự động áp dụng cho mọi quốc gia hoặc nhà mạng. Tham khảo [FCC – Protecting Consumers from SIM-Swap and Port-Out Fraud](https://www.federalregister.gov/documents/2023/12/08/2023-26338/protecting-consumers-from-sim-swap-and-port-out-fraud).

## 14. Phòng vệ dành cho dịch vụ dùng số điện thoại để xác thực

Đây là phía thường **không kiểm soát số thuê bao**, nhưng lại quyết định số đó được dùng để làm gì.

| Biện pháp | Mục đích | Sai lầm cần tránh |
|---|---|---|
| Cung cấp phương thức MFA **không phụ thuộc PSTN** | Giảm rủi ro SIM swap/port-out | Bật passkey nhưng vẫn để SMS reset yếu như cũ |
| Coi thay số là **gắn authenticator mới** | Bảo vệ vòng đời phương thức xác thực | Cho đổi số chỉ bằng mã gửi tới số mới |
| Step-up bằng factor đã đăng ký độc lập | Ngăn chiếm số biến thành chiếm tài khoản | Coi OTP SMS vừa nhận là yếu tố độc lập |
| Phân biệt đăng nhập và giao dịch nhạy cảm | Giảm tác động tới tài chính/quyền cao | Tin rằng MFA khi đăng nhập đủ cho mọi hành động mãi mãi |
| Theo dõi SIM change/porting khi có nguồn hợp lệ | Đánh giá rủi ro theo ngữ cảnh | Xem một tín hiệu là bằng chứng gian lận tuyệt đối |
| Giới hạn lần thử, phát hiện bất thường | Hạn chế abuse và brute force OTP | Tạo mã mới là đặt lại bộ đếm lỗi |
| Thông báo qua kênh cũ/độc lập | Giúp chủ tài khoản phát hiện thay đổi | Chỉ gửi cảnh báo tới số vừa bị thay |
| Quản lý phiên/token | Giới hạn truy cập sau khi account bị chiếm | Reset mật khẩu nhưng để lại mọi phiên hoạt động |
| Log và kiểm toán an toàn | Điều tra được sự kiện và ngoại lệ | Ghi mã OTP, recovery code hoặc token vào log |

### Coi việc thay số đã đăng ký là thay yếu tố xác thực

Ví dụ dịch vụ cho phép người dùng thay số điện thoại nhận OTP:

**Thiết kế yếu:** chỉ yêu cầu mã gửi tới **số mới**. Việc nhận được mã ở số mới chứng minh khả năng nhận mã tại số đó, **không chứng minh** người thay đổi là chủ tài khoản hiện tại.

**Thiết kế tốt hơn:** trước khi chấp nhận thay đổi, yêu cầu một phương thức đã gắn từ trước và độc lập với kênh đang bị thay, hoặc một quy trình khôi phục danh tính có kiểm soát khi factor cũ không khả dụng. Đồng thời ghi audit, thông báo qua kênh đã được xác minh trước và đánh giá phiên/token rủi ro cao.

### Không phụ thuộc một tín hiệu duy nhất

Dữ liệu về **SIM change age** hoặc số lần chuyển mạng có thể hữu ích, nhưng:

- Có thể đến muộn hoặc không có ở một số nhà mạng/khu vực.
- Chuyển SIM/eSIM hợp pháp tạo false positive.
- Không phải mọi vụ chiếm tài khoản cần SIM swap.
- Phải có cơ sở sử dụng dữ liệu đúng quyền riêng tư và đúng mục đích.
- Cần phối hợp với hành vi đăng nhập, danh tiếng thiết bị, bằng chứng xác thực và giá trị giao dịch.

Một quy tắc kiểu “mọi thuê bao vừa chuyển mạng đều bị khóa vĩnh viễn” thường tạo hậu quả vận hành không hợp lý. Hãy dùng **đánh giá rủi ro và cơ chế xác minh thay thế**.

## 15. So sánh phương thức MFA theo đe dọa liên quan số điện thoại

| Phương thức | Phụ thuộc quyền nhận số? | Bị SIM swap trực tiếp tác động? | Giới hạn còn lại |
|---|---|---|---|
| **SMS OTP** | Có | **Có** | Phishing, định tuyến mạng, thay SIM/port-out, reset yếu |
| **OTP qua cuộc gọi thoại** | Có | **Có** | Chiếm/chuyển tiếp cuộc gọi, mạng và recovery |
| **TOTP trong ứng dụng** | Không bắt buộc | **Không trực tiếp** | Phishing OTP, backup/sync và reset có thể bị yếu |
| **Push trong ứng dụng** | Thường gắn với app/thiết bị, không nhất thiết số thuê bao | Không trực tiếp trong thiết kế chuẩn | MFA fatigue, giả phê duyệt, recovery, chiếm thiết bị |
| **Passkey/WebAuthn phù hợp** | Không phụ thuộc PSTN để xác thực chính | Không trực tiếp | Quản lý thiết bị, đồng bộ khóa, khôi phục và phiên |
| **Khóa bảo mật FIDO2** | Không | Không trực tiếp | Mất khóa, yếu tố dự phòng, bảo mật account recovery |
| **Recovery code** | Không cần số nếu đã cấp và lưu đúng | Không trực tiếp | Bị lộ/mất, phải một lần và có quy trình thu hồi |

Bảng này đánh giá **đường tấn công SIM swap**, không phải xếp hạng bảo mật tuyệt đối. Một dịch vụ có thể cho đăng nhập bằng khóa FIDO2 nhưng cho **khôi phục chỉ bằng SMS**; khi đó SMS vẫn là đường yếu cần kiểm tra. Tương tự, TOTP hoặc push có thể bị xâm phạm qua những cơ chế khác.

### Khi nào nên ưu tiên phương thức nào?

- **Tài khoản email chính, SSO, tài chính, quản trị:** ưu tiên xác thực **chống phishing**, với phương thức dự phòng được bảo vệ tương xứng.
- **Dịch vụ chưa hỗ trợ FIDO2/passkey:** TOTP thường là bước giảm lệ thuộc số so với SMS, nhưng cần huấn luyện tránh phishing và kiểm soát recovery.
- **Người dùng hạn chế thiết bị hoặc khả năng tiếp cận:** cần lựa chọn thay thế phù hợp, không ép một mô hình khiến người hợp lệ không thể dùng dịch vụ.
- **Tài khoản tạm, khách, người không có smartphone:** quản lý rủi ro bằng phương thức khác và hỗ trợ an toàn, không coi SMS là giải pháp duy nhất.

**SMS MFA vẫn thường tốt hơn chỉ dùng mật khẩu**, nhưng với tài khoản giá trị cao không nên dừng ở đó khi có lựa chọn mạnh hơn.

## 16. Quy trình phản ứng khi nghi bị SIM swap/port-out

Mục tiêu ứng phó là **khôi phục số, ngăn chiếm tài khoản, hạn chế giao dịch trái phép, giữ bằng chứng và giảm khả năng tái diễn**. Không nên chỉ thay mật khẩu một dịch vụ rồi cho rằng rủi ro đã kết thúc.

### 16.1. Những bước ưu tiên cho người dùng

1. **Dùng kênh chính thức, độc lập** để liên hệ ngay nhà mạng (ứng dụng/website đã biết, số hỗ trợ được xác minh, điểm giao dịch phù hợp). Báo mất quyền nhận số và yêu cầu kiểm tra **SIM change, eSIM reissue, port-out**.
2. Yêu cầu nhà mạng **chặn hoặc bảo vệ thêm thay đổi thuê bao**, khôi phục số theo quy trình hợp lệ, ghi nhận mã hồ sơ và thời điểm.
3. Từ **thiết bị và mạng đáng tin**, kiểm tra email chính, IdP, tài khoản ngân hàng và các dịch vụ có dùng số này; đổi mật khẩu nếu nghi đã lộ hoặc bị reset.
4. **Thu hồi phiên lạ, refresh tokens và thiết bị lạ**, kiểm tra phương thức MFA/recovery mới có được thêm trái phép không.
5. Với tài chính, **liên hệ ngay bộ phận chống gian lận qua kênh chính thức**, áp dụng biện pháp bảo vệ giao dịch/tài khoản phù hợp và kiểm tra lịch sử.
6. Thay SMS bằng phương thức MFA độc lập khi đã giành lại quyền tài khoản, đồng thời bảo vệ recovery và thông tin nhà mạng.
7. Giữ bằng chứng: thời điểm mất sóng, cảnh báo, thay đổi tài khoản, mã hồ sơ và giao dịch nghi vấn; không chia sẻ mã OTP hoặc secret trong biên bản công khai.
8. Báo cáo cho cơ quan có thẩm quyền theo quy định địa phương khi liên quan gian lận hoặc mất mát tài chính.

**Không click link từ SMS/email bất ngờ để “xác minh lại số”** trong lúc xử lý. Kẻ gian có thể lợi dụng hỗn loạn của sự cố để gửi thêm thông điệp giả mạo.

### 16.2. Nếu chưa thể khôi phục số ngay

- Dùng factor dự phòng hoặc kênh khôi phục **độc lập với số bị nghi chiếm**, nếu dịch vụ cho phép.
- Yêu cầu dịch vụ có cơ chế khóa/tạm dừng truy cập hoặc giao dịch rủi ro cao.
- Phối hợp helpdesk để xác minh danh tính theo quy trình mạnh, tránh cấp quyền bằng những thông tin dễ đoán.
- Đánh dấu tài khoản quan trọng để giám sát trong khoảng thời gian điều tra và sau khôi phục.

### 16.3. Dành cho đội bảo mật/IAM của tổ chức

| Giai đoạn | Câu hỏi/hoạt động |
|---|---|
| **Triage** | Có bằng chứng thực tế số bị chuyển không? Những tài khoản dùng số này ở đâu? |
| **Containment** | Có thể tạm dừng SMS recovery, revoke sessions/tokens, buộc step-up bằng factor độc lập? |
| **Scope** | Có thay đổi mật khẩu, factor, recovery number, email, phiên/thiết bị hoặc quyền nào? |
| **Coordination** | Người liên hệ nhà mạng, ngân hàng, IdP và ứng dụng là ai? |
| **Evidence** | Có timestamps, request IDs, audit logs mà không lộ OTP/secret? |
| **Recovery** | Xác minh đúng chủ tài khoản trước khi gắn authenticator mới, đưa quyền về mức đã phê duyệt |
| **Lessons learned** | Có đường bypass SMS, hỗ trợ yếu, cảnh báo không đến kênh độc lập hoặc token không thu hồi? |

**Cần phân biệt kết quả điều tra:** “mất số”, “có yêu cầu đổi SIM”, “đổi SIM được chấp thuận”, “OTP bị dùng”, “tài khoản bị đăng nhập” và “giao dịch tài chính hoàn tất” là **các sự kiện khác nhau**. Chỉ kết luận từng bước khi có bằng chứng tương ứng.

## 17. Thiết kế phát hiện và phản ứng theo tín hiệu

Không cần thu thập mọi dữ liệu người dùng để phát hiện rủi ro. Hãy xác định những **sự kiện có ý nghĩa bảo mật** với phạm vi dữ liệu tối thiểu.

### Tín hiệu tại nhà mạng

- Yêu cầu cấp lại SIM/eSIM hoặc port-out mới.
- Nhiều lần xác minh thất bại hoặc yêu cầu hỗ trợ bất thường.
- Giao dịch nhạy cảm được thực hiện qua đường ngoại lệ.
- Thay đổi thông tin liên hệ, PIN tài khoản hoặc quyền quản trị thuê bao.
- Khiếu nại từ chủ thuê bao về mất dịch vụ đột ngột.

### Tín hiệu tại IdP/ứng dụng

- Đặt lại mật khẩu, đăng ký factor mới hoặc đổi số recovery.
- Đăng nhập từ môi trường lạ ngay sau thay đổi số, nếu có dữ liệu được chia sẻ hợp pháp.
- Một loạt yêu cầu OTP không thành công hoặc có hành vi cố sử dụng đường fallback.
- Mở phiên mới/thiết bị lạ; tài khoản cũ có dấu hiệu bị thu hồi quyền rồi được đăng ký lại bất thường.
- Thay đổi thông tin thanh toán, người thụ hưởng hoặc quyền cao ngay sau khôi phục tài khoản.

### Tín hiệu và phản ứng phải cân bằng

| Nhận định | Sai lầm cần tránh | Phản ứng phù hợp |
|---|---|---|
| Số vừa đổi SIM | Kết luận ngay có tấn công | Xác minh ngữ cảnh; tăng assurance cho giao dịch nhạy cảm |
| Nhiều mã SMS được gửi | Gửi thêm không giới hạn | Rate limit, chống abuse, tìm hiểu nguồn yêu cầu |
| Mất sóng + yêu cầu reset email | Chờ tới khi có thiệt hại mới xử lý | Triage khẩn cấp, kiểm tra nhà mạng và phiên tài khoản |
| Khóa tài khoản chính | Mặc định mọi phiên/token đều bị vô hiệu | Kiểm tra RP sessions, token và recovery |
| Người dùng chuyển số hợp pháp | Cấm mọi hành động dài hạn | Xác minh độc lập và khôi phục truy cập có kiểm soát |

## 18. Đánh giá rủi ro: xác suất, tác động và phụ thuộc

Một hệ thống đe dọa nên đánh giá rủi ro theo **mục tiêu và điều kiện cụ thể**, không chỉ dựa trên tên phương thức MFA.

| Tài khoản | Nếu số bị chiếm | Mức tác động tiềm ẩn | Điều cần kiểm tra |
|---|---|---|---|
| Diễn đàn ít dữ liệu | OTP SMS có thể bị can thiệp | Thường thấp hơn, nhưng vẫn có thể lộ dữ liệu | Có reset qua SMS, tài khoản có liên kết nơi khác? |
| Email chính | Có thể ảnh hưởng nhiều dịch vụ | Cao | Có factor độc lập, recovery mạnh, revoke sessions? |
| Ngân hàng/ví điện tử | Có thể liên quan giao dịch tiền | Cao | Phê duyệt giao dịch và thay người thụ hưởng có chỉ dùng SMS? |
| IdP/SSO doanh nghiệp | Có thể mở phạm vi truy cập rộng | Rất cao | MFA chống phishing, recovery, quyền và session? |
| Tài khoản quản trị | Có thể dẫn tới leo thang quyền | Rất cao | Hardware/passkey, step-up, PAM, helpdesk controls? |
| Số dùng cho khách hàng/đối tác | Có thể gây gián đoạn liên hệ | Phụ thuộc nghiệp vụ | Quy trình chuyển giao số và xác minh chủ sở hữu |

Mức tác động trên là **ví dụ định tính**, không phải kết quả định lượng áp dụng cho mọi tổ chức. Rủi ro còn phụ thuộc khả năng xảy ra, số đường phụ, môi trường đe dọa, chính sách khôi phục và các kiểm soát đã triển khai.

### Một mẫu “risk statement” hữu ích

> **Nếu** số điện thoại đã đăng ký bị chuyển trái phép **và** dịch vụ cho phép khôi phục chỉ qua SMS, **thì** người nhận số có thể tìm cách đặt lại thông tin xác thực và chiếm tài khoản, dẫn đến lộ dữ liệu hoặc hành động trái phép. **Kiểm soát đề xuất:** xác thực độc lập khi recovery, phát hiện thay đổi số, cảnh báo qua kênh khác và quản lý phiên/token.

Mẫu trên có điều kiện cụ thể và điều cần kiểm chứng. Nó hữu ích hơn câu “SMS nguy hiểm, phải bỏ ngay” vì cho thấy **cơ chế, phạm vi và cách giảm rủi ro**.

## 19. Kiểm soát theo ba tuyến trách nhiệm

| Tuyến | Kiểm soát phòng ngừa | Kiểm soát phát hiện | Ứng phó/khôi phục |
|---|---|---|---|
| **Chủ thuê bao** | PIN tài khoản nhà mạng, khóa chuyển số, MFA độc lập, mật khẩu riêng | Thông báo đổi SIM, mất dịch vụ, tài khoản lạ | Liên hệ nhà mạng, khóa tài khoản nhạy cảm, thu hồi phiên |
| **Nhà mạng** | Xác minh giao dịch mạnh, phân quyền nhân viên, port/SIM lock | Nhật ký yêu cầu, bất thường, xác minh thất bại | Chặn thao tác, điều tra, phục hồi quyền quản lý số |
| **Dịch vụ/IdP** | Không reset chỉ bằng SMS, step-up độc lập, chống phishing, session controls | Đổi factor, login mới, rủi ro giao dịch | Revoke tokens/sessions, bảo vệ account recovery, cảnh báo |
| **Tổ chức sử dụng dịch vụ** | Phân quyền tối thiểu, quản trị recovery, phương thức MFA mạnh | Audit IAM, tài khoản đặc quyền, thay đổi số | Xử lý sự cố theo playbook, liên hệ người dùng và đối tác |

**Không một bên đơn lẻ có thể loại bỏ toàn bộ rủi ro.** Nhà mạng có thể bảo vệ việc chuyển số nhưng không kiểm soát cách ngân hàng chấp nhận OTP. Ngân hàng có thể nâng phương thức xác thực nhưng không quyết định cấp lại SIM. Người dùng có thể bật khóa bảo mật nhưng vẫn bị rủi ro nếu dịch vụ cho phép recovery chỉ bằng SMS.

## 20. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế cần hiểu |
|---|---|
| “SIM swap nghĩa là điện thoại bị hack.” | Có thể chỉ là thay quyền nhận số ở hệ thống viễn thông; thiết bị cũ vẫn nguyên vẹn. |
| “eSIM an toàn tuyệt đối vì không tháo được.” | eSIM không phải SIM vật lý nhưng việc cấp lại/chuyển hồ sơ vẫn cần bảo vệ. |
| “Đặt SIM PIN sẽ chặn mọi SIM swap.” | SIM PIN chủ yếu bảo vệ sử dụng SIM vật lý, không thay kiểm soát đổi SIM ở nhà mạng. |
| “Chuyển mạng giữ số luôn là gian lận.” | Đây có thể là giao dịch hợp pháp; phải kiểm chứng sự cho phép. |
| “Chiếm số là chiếm được mọi tài khoản.” | Còn phụ thuộc mật khẩu, reset, factor và phiên của từng dịch vụ. |
| “Bật TOTP thì SIM swap không thể gây ảnh hưởng gì nữa.” | TOTP không phụ thuộc SMS trực tiếp, nhưng recovery/đường fallback vẫn có thể yếu. |
| “Khóa FIDO2 bảo vệ cả mã SMS dự phòng.” | Phương thức chính mạnh không tự bảo vệ đường reset SMS. |
| “SMS OTP không còn giá trị trong mọi trường hợp.” | Vẫn có thể tăng bảo vệ so với chỉ mật khẩu, nhưng bị hạn chế so với lựa chọn mạnh hơn. |
| “Chỉ cần thay mật khẩu sau sự cố.” | Cần kiểm tra yếu tố, phiên, token, recovery settings và giao dịch. |
| “Không có cảnh báo tức không có sự cố.” | Thông báo có thể gửi sai kênh, bị bỏ lỡ hoặc cơ chế phát hiện còn thiếu. |
| “Chỉ khi có người lấy tiền mới cần phản ứng.” | Chiếm kênh hoặc tài khoản là sự cố cần xử lý sớm, kể cả chưa có thiệt hại được xác nhận. |

## 21. Tình huống luyện tập

### Tình huống A — Mất sóng và cảnh báo đổi mật khẩu

**Dữ kiện:** Chủ tài khoản thấy điện thoại mất dịch vụ; email có Wi-Fi nhận cảnh báo reset mật khẩu từ một nền tảng quan trọng.

**Câu hỏi:** Ba giả thuyết ban đầu là gì? Sự kiện nào cần xác minh với nhà mạng? Những tài khoản, phiên và phương thức khôi phục nào cần kiểm tra? Khi nào nên liên hệ đơn vị chống gian lận?

**Gợi ý:** Đừng kết luận tấn công chỉ từ mất sóng; nhưng phải xác minh SIM/eSIM/port-out và tài khoản quan trọng ngay vì các tín hiệu kết hợp làm tăng mức ưu tiên.

### Tình huống B — Chuyển nhà mạng hợp pháp

**Dữ kiện:** Người dùng chủ động chuyển mạng giữ số. Dịch vụ tài chính ghi nhận thay đổi SIM/nhà mạng gần đây và yêu cầu thêm bước xác thực.

**Câu hỏi:** Vì sao đây không tự động là gian lận? Nên dùng bằng chứng nào độc lập với SMS? Cần giải thích và hỗ trợ người dùng hợp pháp ra sao?

**Gợi ý:** Tín hiệu thay số là một **risk indicator**, không phải phán quyết. Đưa ra đường xác minh mạnh, có hỗ trợ, audit và tránh khóa kéo dài không cần thiết.

### Tình huống C — Mất điện thoại nhưng không đổi SIM

**Dữ kiện:** Một người bị mất điện thoại đã mở khóa yếu. Không có bằng chứng nhà mạng đổi số.

**Câu hỏi:** Đây có phải SIM swap không? Những rủi ro về ứng dụng, phiên, thông báo và thiết bị nào khác cần xử lý?

**Gợi ý:** Phân biệt **device theft** với **number redirection**. Cần bảo vệ tài khoản/phiên và thiết bị, không chỉ kiểm tra port-out.

### Tình huống D — Phương thức MFA chính là khóa bảo mật, recovery là SMS

**Dữ kiện:** Nhân viên quản trị dùng FIDO2 để đăng nhập nhưng có thể reset khóa bằng SMS sau khi trả lời một câu hỏi bí mật.

**Câu hỏi:** Đường yếu nhất ở đâu? Vì sao khóa FIDO2 mạnh vẫn chưa đủ? Đề xuất quy trình factor replacement có xác minh độc lập và phê duyệt.

**Gợi ý:** Account recovery là **một đường đăng nhập thay thế** và phải có mức bảo vệ tương xứng với quyền cao.

### Tình huống E — Một số điện thoại dùng cho nhiều tài khoản

**Dữ kiện:** Số cá nhân là factor SMS của email, mạng xã hội, ví điện tử và tài khoản doanh nghiệp.

**Câu hỏi:** Tài khoản nào nên được ưu tiên đổi sang phương thức chống phishing? Vì sao email và IdP thường là mắt xích có hệ quả lớn? Có nên giữ phương thức dự phòng nào?

**Gợi ý:** Xếp hạng theo tác động dây chuyền và quyền, không chỉ theo tần suất sử dụng.

### Tình huống F — Đã khóa IdP nhưng phiên ứng dụng còn sống

**Dữ kiện:** Nhân viên báo bị chiếm số. Tổ chức khóa đăng nhập mới tại IdP; một ứng dụng vẫn có session chưa hết hạn.

**Câu hỏi:** Hành động nào cần xét ngoài việc khóa số và mật khẩu? Có thể khẳng định tất cả phiên chấm dứt ngay không?

**Gợi ý:** Kiểm tra RP sessions, refresh/access tokens, các yếu tố mới và điều kiện thu hồi riêng của từng ứng dụng.

### Tình huống G — Số điện thoại đã bị tái cấp

**Dữ kiện:** Người dùng ngừng sử dụng số cũ nhiều tháng. Một người khác được cấp hợp pháp số đó nhưng dịch vụ vẫn lưu số cũ làm kênh OTP/recovery.

**Câu hỏi:** Có nhất thiết là tội phạm SIM swap không? Rủi ro ở đâu? Tổ chức nên quản lý xác minh lại số và cập nhật kênh khôi phục như thế nào?

**Gợi ý:** **Number recycling** là vấn đề vòng đời số. Dịch vụ không được coi quyền nhận số hôm nay là bằng chứng vĩnh viễn rằng đây vẫn là chủ tài khoản ban đầu.

## 22. Bộ câu hỏi tự kiểm tra

1. SIM swap khác port-out fraud ở đâu?
2. Cấp lại eSIM trái phép có thể tạo nguy cơ giống SIM vật lý không?
3. Vì sao mất sóng không phải bằng chứng đầy đủ về SIM swap?
4. SIM PIN khác với PIN tài khoản nhà mạng như thế nào?
5. Nhận SMS OTP đúng có chứng minh đúng chủ tài khoản không?
6. “Restricted authenticator” trong NIST có nghĩa là cấm tuyệt đối SMS MFA không?
7. Vì sao gửi mã đến **số mới** không đủ để xác minh người yêu cầu đổi số?
8. Vì sao TOTP thường không bị tác động **trực tiếp** bởi chuyển số?
9. TOTP còn có rủi ro nào ngoài SIM swap?
10. Vì sao phương thức chống phishing thường phù hợp hơn cho tài khoản đặc quyền?
11. Kẻ gian phải có thêm điều kiện nào để từ việc chiếm số đi đến chiếm một tài khoản cụ thể?
12. Email chính liên quan thế nào đến phạm vi lan truyền của sự cố?
13. Nhà mạng và ứng dụng trực tuyến có thể kiểm soát những phần nào khác nhau?
14. Vì sao port-out hợp pháp có thể gây báo nhầm?
15. Người dùng nên liên hệ hỗ trợ qua kênh nào khi có nghi vấn?
16. Vì sao không nên click link reset bất ngờ trong lúc xử lý?
17. Vì sao đổi mật khẩu thôi chưa đủ sau khi nghi có sự cố?
18. Khi nào cần rà soát phiên và refresh tokens?
19. Số điện thoại tái cấp khác gì với SIM swap trái phép?
20. Một hệ thống không dùng SMS để đăng nhập nhưng dùng SMS để **recovery** có còn rủi ro không?
21. Nhóm STRIDE nào nói về giả mạo người có quyền thay thuê bao?
22. Một chỉ số phát hiện SIM change có thể sai do đâu?

**Gợi ý:** (1) đổi SIM của số so với chuyển số sang nhà cung cấp khác; (2) có; (3) có thể do lỗi thiết bị/mạng; (4) khóa sử dụng SIM so với bảo vệ quản lý thuê bao; (5) không; (6) không, nhưng phải xét hạn chế; (7) chỉ chứng minh quyền nhận số mới; (8) mã sinh qua bí mật app, không nhất thiết qua PSTN; (9) phishing, backup/recovery; (10) hạn chế relay thông tin xác thực; (11) phụ thuộc mật khẩu, quy trình reset hoặc phiên; (12) email là kênh khôi phục của nhiều dịch vụ; (13) nhà mạng quản lý số, ứng dụng quản lý MFA/recovery/session; (14) dấu hiệu giống thay đổi bất thường; (15) kênh chính thức đã biết; (16) có thể là phishing; (17) còn factor/phiên/token; (18) khi nghi account compromise hoặc sau các thay đổi nhạy cảm; (19) người mới nhận số theo quy trình hợp pháp; (20) có; (21) Spoofing; (22) dữ liệu thiếu/trễ, chuyển số hợp pháp.

## 23. Checklist triển khai và diễn tập

| Câu hỏi | Kiểm chứng mong muốn |
|---|---|
| Có biết những tài khoản nào dùng SMS/thoại để đăng nhập và recovery? | Danh sách theo owner, mức rủi ro và loại kênh |
| Đã phân biệt SMS MFA, SMS thông báo và SMS khôi phục? | Sơ đồ luồng từng tác vụ |
| Có phương thức không phụ thuộc PSTN cho người dùng đủ điều kiện? | Chính sách và bằng chứng enrollment |
| Thay số có được coi là gắn authenticator mới? | Quy trình step-up/identity recovery được phê duyệt |
| Có SMS fallback yếu sau khi bật phương thức mạnh? | Negative tests cho reset/factor replacement |
| Nhà mạng hỗ trợ khóa chuyển số hoặc PIN thuê bao? | Xác nhận tính năng và quy trình hợp pháp với nhà mạng |
| Có cảnh báo qua kênh độc lập khi số/factor thay đổi? | Test thông báo không gửi duy nhất tới kênh vừa đổi |
| Có khả năng thu hồi session/token khi nghi chiếm tài khoản? | Diễn tập trên tài khoản thử nghiệm |
| Có xử lý trường hợp chuyển số hợp pháp và số tái cấp? | Quy trình tránh báo nhầm và liên kết sai danh tính |
| Có nhân sự chịu trách nhiệm khi người dùng mất dịch vụ di động? | Quy trình liên hệ nhà mạng/IdP/ngân hàng, kênh trực |
| Có thời gian đo phát hiện và thu hồi quyền? | Audit timeline, kết quả kiểm tra trên từng hệ thống |
| Có bảo vệ thông tin cá nhân/OTP trong logs? | Chính sách lưu giữ, phân quyền, không ghi secret |

Khi diễn tập, chỉ dùng **tài khoản thử nghiệm, kịch bản được phê duyệt và dữ liệu không nhạy cảm**. Không cố thực hiện một yêu cầu chuyển số giả mạo với thuê bao của người khác hay dùng phương thức xã hội để “kiểm tra” nhân viên nhà mạng.

## 24. Kết luận

- **SIM swap, cấp lại eSIM và port-out fraud** có thể chuyển khả năng nhận SMS/thoại mà **không cần lấy điện thoại vật lý**.
- **SMS/thoại OTP chứng minh kiểm soát kênh nhận tại thời điểm gửi**, không tự chứng minh danh tính lâu dài của chủ tài khoản; NIST coi phương thức qua PSTN là **restricted**.
- Rủi ro tài khoản phụ thuộc **mật khẩu, quy trình reset, factor dự phòng, phiên/token và vai trò của số điện thoại trong nhiều dịch vụ**. Không phải cứ số bị chuyển là mọi tài khoản đã bị chiếm.
- **Phòng ngừa phải theo nhiều lớp:** bảo vệ tài khoản nhà mạng, kiểm soát chuyển số, dùng MFA chống phishing khi phù hợp, tránh SMS fallback yếu và quản lý chặt việc đổi/khôi phục authenticator.
- **Ứng phó cần đồng thời hai phía:** giành lại quyền quản lý số và bảo vệ email/IdP/tài chính bằng cách kiểm tra factor, phiên, token và giao dịch. Chỉ thay mật khẩu hoặc chỉ gọi nhà mạng đều chưa đủ.
- Một mô hình đe dọa tốt mô tả rõ **tài sản, ranh giới tin cậy, điều kiện xảy ra, tác động, kiểm soát, tín hiệu và rủi ro còn lại**; tránh suy diễn từ một chỉ dấu đơn lẻ.

Đây là cách nhìn SIM swap như một phần của **bảo mật danh tính và vòng đời MFA**, thay vì chỉ là sự cố của thẻ SIM.

## Tài liệu tham khảo đáng tin cậy

1. [NIST SP 800-63B-4 – Digital Identity Guidelines: Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — quy định về PSTN out-of-band, phương thức có hạn chế, rủi ro SIM change/porting và gắn authenticator.
2. [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — rủi ro SIM swap, thay factor, recovery, phương thức chống phishing và MFA downgrade.
3. [CISA – Mobile Communications Best Practice Guidance](https://www.cisa.gov/sites/default/files/2024-12/guidance-mobile-communications-best-practices.pdf) — khuyến nghị giảm SMS MFA, FIDO, bảo vệ tài khoản nhà mạng và PIN.
4. [CISA – Implementing Phishing-Resistant MFA](https://www.cisa.gov/sites/default/files/2023-01/fact-sheet-implementing-phishing-resistant-mfa-508c.pdf) — so sánh điểm yếu các phương thức MFA và ưu tiên chống phishing.
5. [US FTC – SIM Swap Scams: How to Protect Yourself](https://consumer.ftc.gov/consumer-alerts/2019/10/sim-swap-scams-how-protect-yourself) — dấu hiệu, cách bảo vệ thuê bao và hành động khi nghi trở thành nạn nhân.
6. [FCC – Protecting Consumers from SIM-Swap and Port-Out Fraud](https://www.govinfo.gov/app/details/FR-2023-12-08/2023-26338) — ví dụ về các biện pháp quản trị đối với nhà cung cấp dịch vụ ở Hoa Kỳ; quy định có phạm vi áp dụng theo khu vực.
