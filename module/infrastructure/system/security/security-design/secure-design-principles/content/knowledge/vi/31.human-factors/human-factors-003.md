# Giảm security friction không cần thiết

Một cơ chế bảo mật chỉ phát huy tác dụng khi con người có thể sử dụng nó đúng cách trong công việc thực tế. Nếu mọi thao tác đều phải xác thực lại, mọi yêu cầu truy cập đều phải gửi phiếu chờ duyệt và mọi thông báo lỗi đều mơ hồ, người dùng dễ tìm đường vòng: chia sẻ tài khoản, lưu bí mật trong ghi chú không an toàn, giữ phiên đăng nhập lâu hơn quy định hoặc yêu cầu cấp quyền rộng để khỏi phải xin lại. Những đường vòng này có thể làm hệ thống kém an toàn hơn so với mục tiêu của biện pháp ban đầu.

Trong chương **Human factors** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, *giảm security friction không cần thiết* là thiết kế các kiểm soát an toàn sao cho người dùng hợp lệ hoàn thành công việc với ít thao tác, ít nhầm lẫn và ít gián đoạn nhất **mà vẫn giữ nguyên các ranh giới bảo mật cần thiết**. Bài học vận dụng các nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận biết friction trong hành trình sử dụng và phân biệt friction mang giá trị bảo mật với friction do thiết kế kém, công cụ rời rạc hoặc quy trình thừa.
2. Mô tả rủi ro của việc khiến người dùng tìm cách vượt qua kiểm soát; nhận diện các đường vòng dễ xuất hiện khi thiết kế tương tác an toàn.
3. Áp dụng kiểm soát theo rủi ro và ngữ cảnh: xác thực tăng cường tại điểm nhạy cảm, quyền vừa đủ và có thời hạn, mặc định an toàn cùng thông báo rõ ràng.
4. Thiết kế luồng đăng nhập, thực hiện thao tác nhạy cảm, yêu cầu quyền và khôi phục tài khoản có khả năng sử dụng, có hỗ trợ tiếp cận và vẫn duy trì phòng vệ chiều sâu.
5. Đo mức độ hiệu quả bằng chỉ số trải nghiệm và bảo mật kết hợp, kiểm chứng các cải tiến bằng tình huống tấn công lẫn tình huống sử dụng hợp lệ.

## 2. Security friction là gì và khi nào không cần thiết?

**Security friction** là phần công sức, thời gian, bước thao tác hoặc gánh nặng nhận thức mà người dùng phải chịu khi tương tác với một biện pháp an toàn: nhập lại mật khẩu, xác minh MFA, chờ phê duyệt, tìm quyền truy cập, giải thích cảnh báo, xác nhận chuyển tiền hoặc khôi phục quyền truy cập sau khi mất thiết bị.

Friction không tự nó tốt hay xấu. Xác minh thêm trước khi xóa toàn bộ dữ liệu có thể ngăn một sai sót khó đảo ngược. Ngược lại, hỏi lại cùng một mã MFA sau mỗi lần chuyển trang trong phiên đã được xác thực không tạo thêm bảo vệ tương xứng; nó làm người dùng quen với việc nhấn “Đồng ý” vô thức.

| Loại friction | Ví dụ | Đánh giá thiết kế |
| --- | --- | --- |
| Có giá trị bảo mật | Xác thực lại ngay trước khi tải xuống dữ liệu mật hoặc cấp quyền quản trị | Giữ lại nếu giảm được rủi ro đã xác định |
| Do thao tác lặp | Xác thực lại nhiều lần cho các bước liên tiếp có cùng mức tin cậy | Gom thành một lần kiểm tra có phạm vi và thời hạn rõ ràng |
| Do thiếu ngữ cảnh | Thông báo “Access denied” mà không cho biết phải làm gì | Giải thích ở mức an toàn, dẫn đến kênh xử lý đúng |
| Do quy trình không tương xứng | Yêu cầu phê duyệt thủ công cho mọi lần xem tài liệu công khai nội bộ | Áp dụng quyền mặc định theo vai trò, tự động hóa phần có thể kiểm chứng |
| Do công nghệ không tương thích | MFA chỉ hỗ trợ một thiết bị hoặc phương thức không phù hợp người dùng | Cung cấp phương án xác thực mạnh có thể tiếp cận |
| Do rủi ro nghiệp vụ | Cần hai người phê duyệt một lệnh chuyển tiền vượt hạn mức lớn | Có thể là yêu cầu bắt buộc; tối ưu cách thực hiện thay vì bỏ chốt |

Khi đánh giá một bước gây khó, hãy hỏi: **Bước đó chống lại kịch bản lạm dụng nào? Vì sao cần xuất hiện lúc này? Có thể cung cấp cùng mức bảo vệ với ít việc hơn không? Nếu người dùng bỏ qua, trì hoãn hoặc tìm đường vòng, rủi ro sẽ thay đổi thế nào?**

Một cải tiến hợp lý thường **giảm friction cho đường đi hợp lệ** và **giữ hoặc tăng chi phí đối với hành vi trái phép**. Điều này cần được chứng minh qua thiết kế, chính sách và kiểm thử, thay vì coi “ít lần nhấp chuột” là mục tiêu duy nhất.

## 3. Vì sao friction kém tạo ra rủi ro?

### 3.1. Con người phản ứng theo mục tiêu và hoàn cảnh

Người dùng đến hệ thống để hoàn thành nhiệm vụ: xử lý đơn hàng, hỗ trợ khách, khôi phục dịch vụ hoặc phê duyệt một thay đổi. Nếu một yêu cầu bảo mật cản trở công việc mà không giải thích được lý do, họ thường ưu tiên giải quyết nhiệm vụ trước. Trong môi trường có deadline, điều này dễ dẫn đến:

- Dùng chung tài khoản để tránh quy trình cấp quyền nhiều ngày.
- Chia sẻ mã OTP với người khác qua tin nhắn để “xử lý hộ”.
- Tái sử dụng mật khẩu hoặc lưu chúng vào nơi không được bảo vệ.
- Giữ phiên quản trị mở trên máy dùng chung để khỏi đăng nhập lại.
- Bấm phê duyệt thông báo MFA theo thói quen, kể cả yêu cầu do người khác khởi tạo.
- Cấp sẵn quyền quản trị rộng cho nhiều người để giảm phiếu hỗ trợ.
- Tắt logging, kiểm soát triển khai hoặc cảnh báo gây nhiễu để hệ thống “đỡ phiền”.

Thiết kế an toàn phải tính đến động cơ, áp lực thời gian, khả năng nhận thức, khả năng tiếp cận, điều kiện thiết bị và sự khác nhau giữa người dùng thông thường với người trực sự cố. Không nên xây dựng hệ thống dựa trên giả định mọi người luôn có thời gian, trí nhớ và sự chú ý hoàn hảo.

### 3.2. Quen cảnh báo dẫn đến quyết định tự động

Nếu hệ thống cảnh báo cùng một mức độ cho các hành động an toàn lẫn nguy hiểm, người dùng sẽ học cách bỏ qua. Đây là **cảnh báo mệt mỏi (warning fatigue)**. Tương tự, gửi quá nhiều yêu cầu MFA ngoài ngữ cảnh có thể khiến người dùng quen chấp thuận theo phản xạ (**MFA fatigue**).

Giải pháp gồm phân mức rủi ro, chỉ hiển thị cảnh báo tại điểm ra quyết định, dùng ngôn ngữ nêu rõ hành động và tác động, cùng phương thức xác thực có khả năng chống phishing khi phù hợp. Thông báo “Có ai đó đang cố đăng nhập, hãy chấp thuận?” thiếu ngữ cảnh hơn thông báo nêu đúng tên ứng dụng và thao tác mà người dùng vừa chủ động thực hiện. Tuy nhiên, thông tin hiển thị không được dựa hoàn toàn trên dữ liệu do kẻ tấn công tự khai.

### 3.3. Dời trách nhiệm bảo mật sang người dùng

Không nên bắt người dùng quyết định những vấn đề kiến trúc mà hệ thống đã có đủ thông tin để quyết định, chẳng hạn “Có nên bỏ qua cảnh báo chứng chỉ không?” hoặc “Chọn quyền truy cập tối thiểu nào trong 50 quyền kỹ thuật?”.

Hệ thống nên áp dụng mặc định an toàn, tự xử lý trường hợp có thể xác minh và chỉ hỏi khi quyết định thực sự cần ý định của con người. Một dialog liên tục hỏi “Bạn có chắc không?” thường yếu hơn cơ chế giới hạn quyền, kiểm tra phạm vi dữ liệu và xác nhận có ngữ cảnh tại hành động nguy hiểm.

## 4. Bắt đầu từ hành trình người dùng và mô hình đe dọa

Giảm friction là một bài toán thiết kế kiến trúc, không chỉ là sửa giao diện. Cần nhìn theo toàn bộ hành trình từ mở phiên, truy cập tài nguyên, thực hiện thao tác có quyền cao đến đăng xuất và khôi phục tài khoản.

### 4.1. Lập bản đồ hành trình

Ví dụ với nhân viên vận hành phải cập nhật cấu hình sản xuất:

| Bước hành trình | Công việc hợp lệ | Friction đang gặp | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| Đăng nhập | Vào cổng vận hành | Nhiều trang đăng nhập riêng, lặp MFA | Chiếm tài khoản, phishing |
| Tìm dịch vụ | Xem trạng thái một service | Xin quyền thủ công dù chỉ cần xem | Lộ dữ liệu nội bộ ngoài phạm vi |
| Yêu cầu quyền cao | Sửa cấu hình cụ thể | Đợi phê duyệt quá lâu, xin quyền quản trị toàn cục | Leo thang đặc quyền, thao tác ngoài nhiệm vụ |
| Thực hiện thay đổi | Đổi một tham số | Hộp thoại xác nhận chung chung | Đổi nhầm môi trường hoặc đối tượng |
| Ghi nhận | Giải thích vì sao thay đổi | Điền lại thông tin đã có trong ticket | Thiếu khả năng truy vết, giả mạo lý do |
| Kết thúc | Trả quyền và về chế độ xem | Quyền cao còn tồn tại nhiều ngày | Lạm dụng đặc quyền sau nhiệm vụ |

Từ bảng này có thể thiết kế đăng nhập tập trung, truy cập chỉ đọc mặc định, quyền chỉnh sửa có thời hạn và phạm vi hẹp, xác nhận gắn với đúng môi trường, cùng liên kết tự động đến ticket thay đổi. Người dùng thao tác ít hơn nhưng kiểm soát ranh giới chặt hơn.

### 4.2. Xác định điểm kiểm soát tại ranh giới tin cậy

Phân biệt rõ các điểm sau:

- **Ranh giới danh tính:** ai đang đăng nhập, phương thức xác thực và mức độ tin cậy của phiên?
- **Ranh giới quyền:** chủ thể có được phép làm hành động đó với đúng đối tượng và phạm vi hiện tại không?
- **Ranh giới tác động:** hành động có làm lộ dữ liệu, chuyển tiền, tăng quyền, thay cấu hình hoặc gây mất dịch vụ không?
- **Ranh giới hỗ trợ/khôi phục:** ai có quyền lấy lại tài khoản hoặc cấp lại yếu tố xác thực, chứng cứ nào được chấp nhận?
- **Ranh giới vận hành:** điều gì xảy ra khi identity provider, hệ thống phê duyệt hoặc dịch vụ ghi audit bị gián đoạn?

Mỗi ranh giới phải có kiểm soát thực thi tại thành phần có thẩm quyền. UX tốt giúp người dùng đi đúng đường; nó không thay thế kiểm tra quyền phía máy chủ. Việc ẩn nút “Xóa” trên giao diện không đủ để bảo vệ API xóa.

### 4.3. Liệt kê lạm dụng cùng tình huống hợp lệ

Với mỗi bước friction, viết song song hai kịch bản:

1. **Happy path:** một người dùng hợp lệ cần hoàn thành việc này trong điều kiện bình thường hay khẩn cấp.
2. **Abuse path:** kẻ tấn công có thể giả mạo, cưỡng ép, lừa người dùng bấm chấp thuận hoặc lợi dụng ngoại lệ nào?

Nếu bỏ một bước xác nhận, chứng minh tác nhân trái phép vẫn không vượt được ranh giới. Nếu rút ngắn quy trình cấp quyền, bảo đảm phạm vi quyền và thời gian được cấp không mở rộng âm thầm.

## 5. Nguyên tắc thiết kế để giảm friction an toàn

### 5.1. Mặc định an toàn, ít quyết định thủ công

Đặt cấu hình bảo vệ tốt ngay từ đầu: quyền chỉ đọc khi phù hợp, phiên có giới hạn, thao tác nhạy cảm yêu cầu kiểm tra quyền, đường dẫn chia sẻ có phạm vi và thời hạn, thông tin bí mật không hiện trong giao diện thông thường.

Tránh trình bày quá nhiều lựa chọn kỹ thuật cho người dùng không có chuyên môn. Ví dụ, biểu mẫu tạo API key nên mặc định phạm vi tối thiểu theo tác vụ, ngày hết hạn hợp lý và cảnh báo rõ nếu người dùng mở rộng quyền. Những mặc định đó phải phản ánh mục đích sử dụng thực tế; mặc định quá chặt một cách tùy tiện cũng gây ra yêu cầu vượt quyền để “cho chắc”.

### 5.2. Chỉ tăng friction đúng nơi rủi ro tăng

Không cần xác thực tăng cường cho mọi cú nhấp. Hãy ưu tiên nó ở thao tác như thay đổi MFA, thêm thiết bị tin cậy, tạo khóa có quyền rộng, chuyển tiền, xóa dữ liệu lớn, xuất dữ liệu mật hoặc thay đổi chính sách truy cập.

**Step-up authentication** là yêu cầu bằng chứng xác thực mạnh hơn hoặc mới hơn khi phiên hiện tại chưa đủ cho hành động có rủi ro cao. Việc tăng cường phải gắn với *hành động, tài nguyên, thời điểm và mức tin cậy*, có thời hạn rõ ràng; không nên coi một lần MFA mãi mãi cho phép mọi thao tác.

### 5.3. Đặc quyền tối thiểu mà vẫn hỗ trợ công việc

Phân quyền theo nhiệm vụ thực tế. Với thao tác đặc biệt, áp dụng **just-in-time (JIT) access**: quyền được cấp cho đúng dịch vụ, hành động hoặc tài nguyên, trong khoảng thời gian cần thiết, có xác thực/phê duyệt tương xứng và tự hết hạn. **Just-enough administration (JEA)** giới hạn tập lệnh hoặc khả năng quản trị được phép dùng.

JIT không đồng nghĩa tự động cấp quyền khi được yêu cầu. Hệ thống vẫn phải xác minh danh tính, điều kiện, phạm vi, chính sách phê duyệt và lưu audit. Người dùng sẽ ít có động cơ xin quyền toàn cục thường trực nếu quyền đúng nhiệm vụ có thể nhận nhanh và minh bạch.

### 5.4. Phòng vệ chiều sâu giúp giảm gánh nặng tương tác

Khi nhiều lớp bảo vệ độc lập đã hoạt động, không nhất thiết phải thêm một hộp thoại ở mỗi bước. Ví dụ: danh tính workload, token có phạm vi, kiểm tra quyền ở API, giới hạn lượng xuất, ghi audit và phát hiện bất thường có thể phối hợp bảo vệ một chức năng xuất dữ liệu. Hộp thoại xác nhận dành cho trường hợp thật sự cần xác nhận ý định hoặc tác động, thay vì thay thế các lớp kiểm soát nền.

### 5.5. Xử lý lỗi an toàn nhưng có lối giải quyết

Khi xác thực thất bại hoặc thiếu quyền, hệ thống cần từ chối thao tác cần bảo vệ; đồng thời giải thích ở mức phù hợp và đưa ra đường khắc phục hợp lệ: thử lại, dùng phương thức thay thế đã đăng ký, yêu cầu quyền đúng phạm vi hoặc liên hệ kênh hỗ trợ được xác minh. Một trang lỗi vô nghĩa khiến người dùng tìm các kênh hỗ trợ không chính thức.

## 6. Thiết kế xác thực ít gián đoạn

### 6.1. Đăng nhập tập trung và phương thức chống phishing

Khi nhiều ứng dụng nội bộ có cùng nguồn danh tính và chính sách, **single sign-on (SSO)** giúp tránh nhiều bộ mật khẩu và nhiều luồng đăng nhập rời rạc. Nhưng SSO cũng tập trung rủi ro: cần bảo vệ IdP, phiên và token, triển khai phân quyền riêng cho từng ứng dụng, cùng cơ chế thu hồi phù hợp. SSO không tự động cấp mọi quyền.

**Passkey/WebAuthn** có thể giảm nhập mật khẩu và chống nhiều kiểu phishing nhờ ràng buộc với nguồn gốc xác thực. Khi triển khai phải xét hỗ trợ thiết bị, trình duyệt, đồng bộ khóa, vòng đời thiết bị và kênh khôi phục. Phương thức đăng nhập mạnh nhất chỉ thực sự hiệu quả nếu quy trình khôi phục không dễ bị social engineering vượt qua.

Khi vẫn dùng mật khẩu, nên hỗ trợ trình quản lý mật khẩu, cho phép dán mật khẩu và không bắt thay định kỳ vô căn cứ. Những quy tắc ký tự phức tạp khó nhớ nhưng dễ đoán hoặc yêu cầu nhập lại vô ích có thể khiến người dùng chọn đường vòng yếu hơn.

### 6.2. MFA theo ngữ cảnh

MFA giúp giảm rủi ro từ mật khẩu bị lộ, nhưng cách triển khai quyết định trải nghiệm và khả năng chống lừa đảo:

| Thiết kế | Trải nghiệm người dùng | Tác động bảo mật cần đánh giá |
| --- | --- | --- |
| Yêu cầu MFA ở mọi request | Gián đoạn liên tục, dễ phê duyệt theo thói quen | Dễ gây mệt mỏi cảnh báo; không bù được việc thiếu kiểm tra quyền |
| MFA tại đăng nhập và step-up ở thao tác nhạy cảm | Hành động thường ngày diễn ra liền mạch hơn | Cần xác định rõ độ mới của xác thực, phạm vi và thời hạn |
| Chỉ tin IP “nội bộ” để bỏ MFA | Ít bước nhưng khó giải thích khi di chuyển | IP nội bộ không chứng minh người dùng hay thiết bị đáng tin |
| Xác thực chống phishing khi phù hợp | Tương tác ngắn, rõ nguồn gốc | Giảm phụ thuộc mã nhập tay và khả năng bị dẫn tới trang giả |

Đối với thông báo xác thực, yêu cầu nên liên quan đến hành động người dùng vừa bắt đầu. Nếu họ không thực hiện, hiển thị cách từ chối và báo cáo. Không gửi lặp vô hạn các yêu cầu phê duyệt để rồi tự động coi việc người dùng đồng ý là bằng chứng đủ.

### 6.3. Phiên đáng tin cậy có giới hạn

Một phiên có thể giảm nhu cầu đăng nhập lại trong thời gian thích hợp, nhưng phải có kiểm soát: cookie an toàn, timeout hợp lý theo rủi ro, thu hồi khi đăng xuất hoặc phát hiện chiếm phiên, bảo vệ chống giả mạo yêu cầu và kiểm tra lại tại thao tác nhạy cảm.

Không dùng “remember this device” như bằng chứng vĩnh viễn. Cần cân nhắc thiết bị dùng chung, thiết bị bị mất, thay đổi yếu tố xác thực và việc người dùng có thể xem, thu hồi phiên của mình. Khi tăng mức nhạy cảm từ xem thông tin sang đổi quyền hoặc xuất dữ liệu, phải đánh giá lại mức bảo đảm của phiên.

### 6.4. Minh họa luồng xác thực tăng cường

```mermaid
flowchart TD
    U[Người dùng yêu cầu thao tác] --> P[Máy chủ kiểm tra quyền và phạm vi]
    P -->|Không được phép| X[Từ chối, cung cấp cách yêu cầu quyền hợp lệ]
    P -->|Được phép| R{Rủi ro và mức bảo đảm phiên có phù hợp?}
    R -->|Có| A[Thực thi kiểm soát nghiệp vụ và ghi audit]
    R -->|Chưa đủ| M[Step-up bằng phương thức phù hợp]
    M -->|Thất bại hoặc hủy| Z[Không thực hiện thao tác nhạy cảm]
    M -->|Thành công| B[Kiểm tra lại quyền, phạm vi, thời hạn và trạng thái]
    B -->|Hợp lệ| A
    B -->|Không hợp lệ| X
```

Lưu ý quan trọng: sau khi step-up thành công vẫn phải **kiểm tra lại quyền phía máy chủ**. Xác thực mạnh hơn chứng minh mức tin cậy của chủ thể; nó không tự tạo quyền với tài nguyên. Nếu trạng thái quyền hoặc giá trị giao dịch đã đổi trong lúc xác thực, cần kiểm tra lại đúng hành động dự định trước khi thực thi.

## 7. Làm cho yêu cầu và phê duyệt quyền dễ thực hiện đúng

Một luồng xin quyền tốt có đủ thông tin để quyết định: ai cần, tài nguyên nào, quyền gì, vì sao, trong bao lâu và theo chính sách nào. Hệ thống có thể tự điền danh tính đã xác thực, dịch vụ, ticket, môi trường và loại nhiệm vụ; người dùng chỉ bổ sung thông tin chưa có.

### 7.1. Thay quyền rộng bằng quyền theo nhiệm vụ

Ví dụ nhân viên hỗ trợ cần xem một tài khoản khách hàng trong 20 phút. Không nên bắt người này xin “admin toàn hệ thống trong 30 ngày” vì không có vai trò phù hợp. Cấp quyền xem đối tượng được chỉ định trong khoảng thời gian có giới hạn thường đáp ứng mục đích mà giảm nguy cơ truy cập quá phạm vi.

Tương tự, kỹ sư trực sự cố cần chạy một lệnh chẩn đoán trong sản xuất: có thể cấp quyền riêng cho lệnh đó cùng lý do sự cố và tự thu hồi. Quyền thay cấu hình hoặc xóa dữ liệu vẫn tách riêng.

### 7.2. Phê duyệt tương xứng

| Tình huống | Cách tối ưu friction | Kiểm soát giữ lại |
| --- | --- | --- |
| Quyền chỉ đọc phổ biến đúng vai trò | Cấp sẵn theo vai trò đã được xét duyệt | RBAC/ABAC, giới hạn tài nguyên, log truy cập |
| Quyền chỉnh sửa ít rủi ro, lặp lại | Phê duyệt theo chính sách hoặc tự động trong phạm vi xác định | Kiểm tra điều kiện, quyền cụ thể, hạn sử dụng |
| Thay đổi production có phạm vi rõ | JIT theo ticket và cửa sổ thay đổi | Xác thực phù hợp, audit, phê duyệt dựa trên mức rủi ro |
| Xóa dữ liệu quan trọng hoặc thay khóa gốc | Yêu cầu xác nhận rõ đối tượng; có thể cần hai người độc lập | Phân tách nhiệm vụ, kiểm tra quyền, kiểm soát phục hồi |
| Tình huống khẩn cấp | Luồng break-glass định nghĩa trước, thao tác nhanh | Xác minh danh tính, giới hạn phạm vi, ghi audit, rà soát sau |

**Break-glass** chỉ nên dùng trong các tình huống được định nghĩa rõ, có cơ chế giảm lạm dụng. Nó không phải là một “tài khoản chung” giữ mật khẩu trong tài liệu. Nếu cần tài khoản hoặc quyền khẩn cấp, phải có quy trình bảo vệ bí mật, giám sát, giới hạn thời gian hoặc vòng đời và đánh giá hậu kiểm.

### 7.3. Trạng thái minh bạch và đường hỗ trợ chính thức

Hiển thị đơn xin quyền đang ở bước nào, ai hoặc nhóm nào phụ trách, vì sao bị từ chối và cách chỉnh sửa yêu cầu. Trong khung cảnh cần truy cập ngay để xử lý sự cố, trạng thái này có thể quan trọng hơn việc rút một lần nhấp chuột. Kênh hỗ trợ cũng phải kiểm tra danh tính, tránh trở thành nơi kẻ tấn công dễ xin bỏ qua kiểm soát.

## 8. Ngôn ngữ giao diện, cảnh báo và xác nhận

### 8.1. Giải thích điều người dùng cần quyết định

Một hộp thoại tốt nêu rõ **đối tượng**, **tác động**, **khả năng hoàn tác** và **lựa chọn an toàn**, thay vì chỉ có “Bạn có chắc không?”.

| Thiết kế khó sử dụng | Thiết kế có ý nghĩa hơn |
| --- | --- |
| “Permission denied. Error 403.” | “Bạn chưa có quyền xuất báo cáo nhóm này. Yêu cầu quyền xuất cho nhóm được phân công.” |
| “Are you sure? OK / Cancel” | “Xóa 126 bản ghi trong môi trường production? Thao tác sẽ không thể hoàn tác bằng giao diện. [Quay lại] [Tiếp tục xác minh]” |
| “MFA required.” | “Xác minh thêm để thay đổi phương thức đăng nhập của tài khoản.” |
| “Unknown error. Try again.” | “Không thể xác minh lúc này. Thay đổi chưa được thực hiện. Thử lại hoặc liên hệ kênh hỗ trợ chính thức.” |

Những nội dung minh họa cần được điều chỉnh theo khả năng thực tế. Không được tuyên bố “thay đổi chưa được thực hiện” nếu hệ thống không biết trạng thái giao dịch; phải phân biệt lỗi đã xác nhận hủy với trạng thái chưa rõ và cung cấp cách kiểm tra an toàn.

### 8.2. Giữ an toàn thông tin trong thông báo lỗi

Đôi khi cần phản hồi ít chi tiết để không tiết lộ tài khoản tồn tại hay cấu trúc dữ liệu. Chẳng hạn, ở luồng lấy lại mật khẩu, thông báo công khai có thể là “Nếu thông tin phù hợp, chúng tôi sẽ gửi hướng dẫn qua kênh đã đăng ký”, đi kèm tốc độ phản hồi và giới hạn thử phù hợp. Không nên trả về “Email này thuộc tài khoản VIP” hoặc “Tài khoản tồn tại nhưng chưa bật MFA” cho người chưa xác thực.

Có thể cung cấp giải thích cụ thể hơn *sau khi* người dùng được xác thực và có quyền xem thông tin đó. Error code cho hỗ trợ nên có định danh tra cứu, không nhúng dữ liệu khách hàng hoặc bí mật vào URL và log.

### 8.3. Thiết kế để tránh nhấn nhầm

- Dùng tên thao tác cụ thể và phân biệt thị giác rõ ràng giữa **Hủy** với **Xóa vĩnh viễn**.
- Hiển thị tài nguyên, môi trường, phạm vi và tác động trước thao tác khó phục hồi.
- Cung cấp hoàn tác hoặc trì hoãn thực thi khi kiến trúc cho phép; không hứa hoàn tác cho tác động thực sự bất khả nghịch.
- Không dùng mẫu giao diện đánh lừa như nút từ chối bị giấu, checkbox nguy hiểm được chọn sẵn hoặc nhãn phủ định kép.
- Với thao tác định kỳ đã được kiểm soát, tự động hóa các bước kiểm tra máy có thể làm được thay vì hỏi người dùng xác nhận từng trường.

## 9. Khả năng tiếp cận là một phần của thiết kế an toàn

Security friction không tác động giống nhau đến tất cả người dùng. Một CAPTCHA hình ảnh khó đọc, mã OTP hết hạn quá nhanh, thao tác kéo thả bắt buộc hoặc cửa sổ step-up không hỗ trợ bàn phím có thể khiến người dùng mất quyền truy cập hợp lệ.

Thiết kế cần hỗ trợ các hình thức tương tác khác nhau, gồm bàn phím, trình đọc màn hình, điều kiện kết nối kém, thiết bị di động, thiết bị công ty bị hạn chế và những người không thể dùng một phương thức sinh trắc học cụ thể. Điều này không yêu cầu bỏ xác thực mạnh: có thể cung cấp **nhiều phương thức đủ mạnh** hoặc quy trình hỗ trợ đã định nghĩa sẵn và được bảo vệ tương đương.

Ví dụ:

- Cho phép trình quản lý mật khẩu tự điền, dán mật khẩu và sao chép mã khôi phục ở nơi phù hợp.
- Dùng nhãn đầu vào có nghĩa, chỉ báo lỗi gắn với trường, thông báo không chỉ dựa vào màu sắc.
- Không tạo giới hạn thời gian quá ngắn nếu không có lý do bảo mật rõ ràng; cho phép người dùng yêu cầu lại thử thách khi phù hợp.
- Hỗ trợ cách xác thực dự phòng đáng tin cậy khi mất hoặc thay thiết bị, có kiểm tra danh tính và chống lạm dụng.
- Kiểm thử luồng với nhiều thiết bị, khả năng tiếp cận và nhóm người dùng, gồm cả nhân viên trực xử lý sự cố.

Nếu phương án thay thế quá yếu, nó có thể trở thành con đường chính cho kẻ tấn công. Vì vậy, phải threat-model riêng luồng ngoại lệ và khôi phục.

## 10. Thích ứng theo rủi ro mà không tùy tiện

**Risk-adaptive authentication/authorization** chọn biện pháp phù hợp với nguy cơ của hành động và tín hiệu hiện có. Tín hiệu có thể gồm độ nhạy của tài sản, mức quyền, loại hành động, độ mới của xác thực, trạng thái quản lý thiết bị, hành vi bất thường, lịch sử phiên và độ tin cậy của luồng xác thực.

### 10.1. Ma trận quyết định minh họa

| Tình huống | Rủi ro tham khảo | Cách xử lý |
| --- | --- | --- |
| Người đã đăng nhập xem thông tin chung trong phạm vi quyền | Thấp | Cho phép sau kiểm tra quyền thông thường, không bật dialog vô ích |
| Cùng người yêu cầu xuất một bộ dữ liệu nhạy cảm | Cao hơn | Kiểm tra quyền theo đối tượng, giới hạn xuất; có thể yêu cầu step-up |
| Thiết bị chưa rõ mức tin cậy yêu cầu thay đổi MFA | Cao | Yêu cầu xác thực phù hợp, xác minh ý định và thông báo thay đổi |
| Workload không có quyền gọi API quản trị | Không được phép | Từ chối tại API, ghi audit; không cho “bấm xác nhận để bỏ qua” |
| Hệ thống xác thực tăng cường không khả dụng khi thực hiện thao tác nhạy cảm | Chưa thể đáp ứng yêu cầu bảo đảm | Không thực hiện thao tác cần step-up; cung cấp phương án đã được thiết kế và kiểm chứng |

Ma trận chỉ là khung tư duy. Tham số thực tế phải do chính sách rủi ro, loại giao dịch và cơ chế xác thực của tổ chức quyết định. Không thể biến “rủi ro thấp” thành lý do bỏ kiểm tra quyền.

### 10.2. Tránh phụ thuộc mù quáng vào điểm số

Một hệ thống có thể đánh giá phiên “rủi ro 20/100” nhưng không giải thích được vì sao. Đừng trao quyền đặc biệt chỉ vì điểm thấp; cần các điều kiện bắt buộc, chẳng hạn danh tính đã xác minh, quyền phù hợp và biện pháp bảo vệ dữ liệu. Điểm số chỉ hỗ trợ điều chỉnh độ mạnh kiểm tra bổ sung.

Tín hiệu như IP, vùng địa lý, thiết bị hoặc lịch hoạt động đều có độ bất định. Người dùng đi công tác hoặc dùng mạng di động có thể thay đổi địa chỉ IP liên tục. Hệ thống nên xem xét nhiều bằng chứng, có cơ chế xử lý báo động giả và không biến việc di chuyển thông thường thành trải nghiệm bị khóa tài khoản thường xuyên.

### 10.3. Tránh biến telemetry thành gánh nặng mới

Thu thập mọi hành vi người dùng để “đo rủi ro” có thể xâm phạm riêng tư và tạo thêm kho dữ liệu nhạy cảm. Chỉ thu những tín hiệu cần thiết, nêu rõ mục đích, giới hạn lưu giữ, phân quyền người xem và không sử dụng thông tin ngoài mục tiêu đã phê duyệt. Chất lượng tín hiệu và tính có thể giải thích thường quan trọng hơn số lượng trường dữ liệu.

## 11. Đặt thực thi bảo mật đúng nơi có thẩm quyền

Một thiết kế UX tiện lợi có thể bị phá vỡ nếu dựa vào giao diện để quyết định quyền. Ví dụ, client gửi `skipMfa: true` hoặc `isTrustedDevice: true` không phải bằng chứng đủ để máy chủ bỏ yêu cầu step-up. Tương tự, ẩn hành động nhạy cảm khi thiếu quyền chỉ là cải thiện trải nghiệm; API vẫn phải từ chối request không được phép.

Mô hình giả mã sau phân biệt quyền bắt buộc với xác thực bổ sung:

```text
handle(request, session):
    actor = verify_session(session)
    if actor is invalid:
        return deny_with_safe_login_guidance()

    resource = load_authoritative_resource(request.resource_id)
    decision = authorize(actor, request.action, resource)
    audit("authorization.decision", actor, request.action, decision)

    if decision != ALLOW:
        return deny_with_appropriate_guidance()

    required_assurance = assurance_policy(
        actor, request.action, resource, trusted_context(session)
    )
    if not has_fresh_assurance(session, required_assurance):
        return require_step_up_for_bound_action(
            request.action, resource.id, required_assurance
        )

    # Step-up không thay thế kiểm tra quyền. Khi tiếp tục request:
    revalidate_authorization_and_action_state()
    enforce_business_limits_and_invariants()
    execute_and_audit()
```

Đây là giả mã định hướng thiết kế, không phải đoạn mã triển khai hoàn chỉnh. `trusted_context` chỉ gồm tín hiệu đã được kiểm chứng; mọi request sau step-up phải chống replay, được ràng buộc với hành động dự định và kiểm tra lại trạng thái khi cần. Những điều kiện bất biến của nghiệp vụ (ví dụ hạn mức hoặc quyền theo đối tượng) không được chuyển thành lời nhắc để người dùng tự quyết.

## 12. Khôi phục tài khoản và hỗ trợ: đường đi thường bị bỏ quên

Một sản phẩm có đăng nhập chống phishing nhưng cho phép thay MFA chỉ bằng cách gọi tổng đài và đọc vài thông tin công khai vẫn có lỗ hổng nghiêm trọng. Kẻ tấn công thường tìm con đường có chi phí thấp nhất, nên luồng khôi phục cần được thiết kế cùng lúc với đăng nhập chính.

Luồng khôi phục an toàn và sử dụng được nên có:

1. Phương thức dự phòng đã thiết lập trước, chẳng hạn thiết bị khác hoặc mã khôi phục được bảo vệ.
2. Chính sách xác minh danh tính phù hợp rủi ro và kênh liên lạc chính thức; nhân viên hỗ trợ không được bỏ qua kiểm soát chỉ vì người gọi đang vội.
3. Thông báo đến kênh tin cậy khi yếu tố xác thực, địa chỉ khôi phục hoặc quyền nhạy cảm thay đổi, theo cách không làm lộ bí mật.
4. Thời gian chờ hoặc kiểm tra bổ sung với thay đổi có tác động lớn nếu phù hợp, nhưng phải có cơ chế xử lý sự cố khẩn cấp được phê duyệt.
5. Audit, giới hạn thử, chống dò tài khoản, cơ chế thu hồi và giải quyết khi người dùng báo giao dịch không do mình thực hiện.

Khôi phục phải hữu dụng với người đã mất thiết bị hoặc không thể truy cập phương thức thông thường. Tuy nhiên, “kênh thay thế” không đồng nghĩa chấp nhận ảnh chụp giấy tờ hay câu trả lời bảo mật yếu mà không đánh giá khả năng bị đánh cắp, giả mạo và yêu cầu riêng tư.

## 13. Khi các dịch vụ bảo mật gặp sự cố

Giảm friction cần xét cả ngày hệ thống lỗi. Nếu IdP, bộ xác minh step-up, dịch vụ phê duyệt JIT hoặc hệ thống audit không sẵn sàng, một “lối tắt tạm thời” có thể âm thầm tạo ranh giới tin cậy yếu.

| Lỗi phát sinh | Thiết kế cần tránh | Cách xử lý có kiểm soát |
| --- | --- | --- |
| Dịch vụ MFA không phản hồi | Tự cho phép mọi hành động để tránh phiền | Giữ nguyên yêu cầu xác thực cho thao tác nhạy cảm; có thể dùng phương thức dự phòng đủ mạnh đã đăng ký |
| Dịch vụ phê duyệt quyền tạm ngừng | Cấp admin vĩnh viễn theo lời nhắn | Cho phép quyền đã có hiệu lực còn hợp lệ; luồng khẩn cấp phải được thiết kế, ghi nhận và rà soát |
| Mạng chậm khiến submit không rõ trạng thái | Cho người dùng nhấn “thử lại” vô hạn gây thao tác trùng | Dùng idempotency key, phản hồi trạng thái an toàn và khả năng tra cứu kết quả |
| Không ghi được audit bắt buộc | Bỏ qua audit cho mọi thao tác | Phân loại giao dịch: với thao tác đòi hỏi audit để bảo đảm an toàn, có thể cần từ chối hoặc trì hoãn theo chính sách |
| Người dùng mất thiết bị duy nhất | Kết luận không còn cách truy cập hoặc mở bypass đại trà | Quy trình khôi phục có xác minh, giới hạn quyền trong lúc phục hồi nếu cần |

**Fail secure** nghĩa là duy trì các bất biến bảo mật khi lỗi, không có nghĩa đóng băng mọi tác vụ bất kể hậu quả. Hệ thống nên xác định trước hoạt động nào có thể tiếp tục ở chế độ giới hạn, hoạt động nào buộc dừng, cách bảo toàn trạng thái và cách thông báo. Những thay đổi ảnh hưởng dữ liệu hoặc quyền phải được thiết kế tính nguyên tử, tính lặp an toàn và khả năng điều tra.

## 14. Đo chất lượng bằng cả trải nghiệm và bảo mật

Chỉ số “số lần nhấp” hoặc “thời gian đăng nhập” không thể hiện toàn bộ kết quả. Một luồng rất nhanh nhưng cho phép truy cập trái phép là thất bại. Ngược lại, một kiểm soát mạnh đến mức người dùng phải chia sẻ tài khoản cũng là thất bại về thiết kế.

### 14.1. Bộ chỉ số gợi ý

| Chỉ số | Câu hỏi cần trả lời | Rủi ro khi diễn giải sai |
| --- | --- | --- |
| Tỷ lệ hoàn thành nhiệm vụ hợp lệ | Bao nhiêu người dùng có quyền hoàn thành được tác vụ? | Cần phân đoạn theo vai trò, thiết bị, điều kiện tiếp cận |
| Thời gian hoàn thành theo bước | Điểm nào khiến người dùng phải chờ hoặc nhập lại? | Thời gian nhanh hơn không đủ chứng minh an toàn hơn |
| Tỷ lệ lỗi xác thực hợp lệ | Người dùng đã đăng ký vẫn không qua được xác thực bao nhiêu lần? | Cần phân biệt lỗi usability với tấn công |
| Tỷ lệ bỏ dở / yêu cầu hỗ trợ | Người dùng dừng ở bước nào và tại sao? | Không đánh đồng mọi người dừng với “không quan tâm” |
| Số lần step-up trên mỗi tác vụ | Có đang hỏi quá nhiều với cùng bối cảnh đáng tin cậy? | Đừng giảm ngẫu nhiên chỉ để đạt KPI |
| Tỷ lệ yêu cầu cấp quyền rộng | Người dùng có xin admin vì khó nhận quyền đúng nhiệm vụ? | Có thể phản ánh thiếu vai trò hoặc quy trình JIT |
| Tỷ lệ vượt quy trình | Có xuất hiện chia sẻ tài khoản, quy trình tắt kiểm soát? | Dễ thiếu dữ liệu nếu chỉ hỏi khảo sát |
| Sự kiện truy cập trái phép bị chặn | Kiểm soát có ngăn abuse case quan trọng? | Số lần bị chặn tăng có thể do tăng tấn công |
| Sự cố bảo mật/khôi phục, khiếu nại | Có dấu hiệu cải tiến làm tăng lạm dụng hoặc khóa nhầm? | Sự cố hiếm cần quan sát đủ dài và diễn tập |

### 14.2. Ví dụ đánh giá thay đổi

Một đội sản phẩm thay năm lần nhập MFA trong quy trình xuất báo cáo bằng **một lần step-up được ràng buộc với tác vụ xuất dữ liệu, có thời hạn ngắn**, trong khi vẫn kiểm tra quyền từng lần xuất.

Số liệu giả định trong hai giai đoạn:

| Chỉ số | Trước | Sau |
| --- | ---: | ---: |
| Thời gian trung vị cho một lần xuất hợp lệ | 4 phút 20 giây | 2 phút 10 giây |
| Tỷ lệ hoàn thành nhiệm vụ | 82% | 94% |
| Số yêu cầu MFA trung vị trên một chuỗi thao tác xuất | 5 | 1 |
| Quy tắc quyền theo đối tượng được thực thi tại API | Có | Có |
| Phát hiện replay và kiểm tra hết hạn của step-up | Chưa kiểm thử | Đã kiểm thử trong môi trường kiểm soát |

Đây là **ví dụ minh họa**, không phải kết quả thực nghiệm. Chưa thể kết luận an toàn tăng chỉ từ thời gian và tỷ lệ hoàn thành. Cần kiểm tra tấn công bằng phiên bị chiếm, step-up token bị phát lại, thao tác vượt phạm vi, hành động sau khi quyền bị thu hồi và tình huống collector ghi audit bị gián đoạn.

### 14.3. Quy trình thí nghiệm có guardrail

1. Xác định rõ thao tác cần cải tiến, nhóm người dùng, nguyên nhân friction và ranh giới bảo mật bắt buộc.
2. Thu baseline hợp lý: độ trễ theo từng bước, tỷ lệ thất bại, yêu cầu hỗ trợ, sự kiện an ninh và phản hồi định tính.
3. Thiết kế phương án thay đổi; lập bảng kiểm soát trước/sau cho từng abuse case để chứng minh không mất ranh giới.
4. Kiểm thử usability với người dùng thực, trong đó có các tình huống tiếp cận khác nhau; kiểm thử security với hành vi giả mạo, bypass, replay, thay đổi quyền, lỗi mạng.
5. Triển khai có kiểm soát, quan sát chỉ số cải thiện lẫn guardrail: chặn truy cập trái phép, bất thường trong thay MFA/khôi phục, lỗi phân quyền, cảnh báo liên quan.
6. Ghi nhận phát hiện, điều chỉnh và xem xét lại khi thay đổi luồng sản phẩm hoặc mô hình đe dọa.

Guardrail phải có ngưỡng phản hồi và người chịu trách nhiệm được xác định từ trước. Nếu tỷ lệ hoàn thành tốt lên nhưng xuất hiện đường vượt quyền, cần sửa kiểm soát ngay, không chờ đạt “đủ dữ liệu thống kê” mới hành động.

## 15. Ví dụ xuyên suốt: giảm friction cho thao tác quản trị production

### 15.1. Bối cảnh và vấn đề

Nhóm SRE phải khắc phục một lỗi cấu hình nhỏ. Quy trình cũ yêu cầu họ đăng nhập riêng vào ba công cụ, nhập MFA lặp lại, chờ cấp quyền admin toàn cục bằng ticket và xác nhận “Are you sure?” ở mỗi màn hình. Để xử lý nhanh, một vài kỹ sư duy trì tài khoản admin dùng chung. Đây là biểu hiện friction làm xuất hiện một đường vòng nguy hiểm.

Mục tiêu là giúp kỹ sư hợp lệ kiểm tra và sửa cấu hình kịp thời nhưng vẫn kiểm soát khả năng sửa production, khả năng thay quyền, xác thực của người thực hiện và dấu vết thao tác.

### 15.2. Thiết kế đề xuất

**Luồng xem trạng thái:** dùng SSO với danh tính cá nhân, cho phép xem đúng dịch vụ và môi trường theo quyền sẵn có; không cần quyền chỉnh sửa và không cần xác thực lặp sau mỗi lần chuyển trang.

**Luồng sửa cấu hình:** kỹ sư chọn dịch vụ, môi trường, tập tham số được phép và ticket sự cố; hệ thống kiểm tra vai trò, ngữ cảnh, yêu cầu xác thực bổ sung nếu cần rồi cấp quyền JIT giới hạn đúng dịch vụ và thời gian. Ở các thay đổi rủi ro cao, thêm phê duyệt độc lập theo chính sách.

**Xác nhận trước khi áp dụng:** giao diện hiển thị diff trước/sau, tên môi trường production, mức tác động, kết quả kiểm tra cấu hình và cách rollback. Chỉ hỏi xác nhận tại thời điểm thay đổi có thật, không đặt nhiều dialog giống nhau cho các bước xem.

**Sau thao tác:** quyền JIT hết hạn hoặc bị thu hồi, lưu audit gồm danh tính đã xác thực, ticket, thay đổi, đối tượng và kết quả; giám sát hành vi lạm dụng như cấp quyền rộng hoặc thay đổi ngoài phạm vi cho phép.

```mermaid
flowchart TD
    A[SSO với danh tính cá nhân] --> B[Truy cập chế độ xem theo quyền]
    B --> C{Có cần sửa production?}
    C -->|Không| D[Xem, chẩn đoán, không yêu cầu admin]
    C -->|Có| E[Chọn dịch vụ, hành động, ticket và thời hạn]
    E --> F[Kiểm tra quyền và chính sách JIT]
    F -->|Không đủ điều kiện| G[Từ chối và chỉ rõ kênh yêu cầu quyền]
    F -->|Đủ điều kiện| H[Step-up hoặc phê duyệt theo rủi ro]
    H -->|Đạt yêu cầu| I[Cấp quyền tối thiểu có thời hạn]
    H -->|Không đạt| G
    I --> J[Hiển thị diff và tác động, xác nhận thao tác]
    J --> K[Máy chủ kiểm tra lại quyền và ràng buộc]
    K -->|Hợp lệ| L[Áp dụng, audit, giám sát, thu hồi quyền]
    K -->|Không hợp lệ| G
```

### 15.3. Kiểm thử cụ thể

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Người có quyền chỉ đọc cố gọi API chỉnh sửa trực tiếp | Bị từ chối tại API, không chỉ ẩn nút trên giao diện |
| Người có JIT ở service A sửa service B | Bị từ chối vì vượt phạm vi |
| Quyền JIT hết hạn trong lúc mở trang xác nhận | Request thực thi bị kiểm tra lại và từ chối |
| Phiên đã xác thực nhưng bị chiếm để xóa cấu hình | Hành động nhạy cảm cần mức bảo đảm phù hợp; các kiểm soát khác vẫn chặn phạm vi trái phép |
| Người dùng hủy xác thực tăng cường | Không cấp quyền/chạy thao tác, giao diện giải thích trạng thái |
| Kỹ sư mất thiết bị trong ca trực | Đi theo phương thức dự phòng hoặc break-glass được phê duyệt và kiểm toán |
| Hệ thống audit cần thiết gặp lỗi | Hành vi xử lý tuân theo chính sách fail secure đã xác định, không bỏ audit vô điều kiện |

Thiết kế này giảm các bước lặp mà vẫn giới hạn quyền, xác thực người thực hiện và bảo toàn thông tin để điều tra. Mức thuận tiện chỉ có giá trị khi các kiểm thử về lạm dụng, lỗi và khả năng phục hồi đều đạt yêu cầu.

## 16. Những lỗi thường gặp khi “tối ưu UX bảo mật”

| Sai lầm | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| Bỏ MFA vì nhiều người phàn nàn | Gia tăng nguy cơ từ thông tin xác thực bị lộ | Chọn phương thức dễ dùng, chống phishing, step-up hợp lý |
| Gộp tất cả vai trò thành admin để dễ hỗ trợ | Quyền vượt nhiệm vụ, mở rộng tác động khi tài khoản bị chiếm | Thiết kế vai trò theo nhiệm vụ và JIT |
| Coi device fingerprint/IP là bằng chứng danh tính | Có thể giả mạo hoặc biến động, khóa nhầm | Kết hợp tín hiệu đã kiểm chứng, giữ xác thực và phân quyền bắt buộc |
| Tự động phê duyệt khi người dùng bấm nhiều lần | Bị lợi dụng để bypass hoặc gây spam | Xác định chính sách phê duyệt, giới hạn thử và chống replay |
| Bỏ log để giảm độ trễ | Mất khả năng truy vết hành động nhạy cảm | Tối ưu pipeline, chọn event cần thiết, bảo đảm kiểm toán trọng yếu |
| Lưu “trusted device” vô thời hạn | Thiết bị bị mất vẫn duy trì quyền tin cậy | Thời hạn, thu hồi, đánh giá lại khi thay đổi ngữ cảnh |
| Chỉ kiểm tra quyền ở giao diện | API có thể bị gọi trực tiếp | Kiểm tra authorization tại thành phần có thẩm quyền |
| Tạo luồng hỗ trợ “nhanh” không xác minh | Social engineering trở thành lối vào dễ nhất | Khôi phục với mức bảo đảm tương xứng và audit |
| Giữ dialog xác nhận cho mọi thao tác | Người dùng phê duyệt máy móc | Đặt xác nhận nơi có tác động lớn và hiển thị ngữ cảnh cụ thể |
| Chỉ đo tốc độ / conversion | Dễ hy sinh bảo mật hoặc khả năng tiếp cận | Theo dõi đồng thời chỉ số task success và security guardrail |

## 17. Bài tập thực hành

### Tình huống

Ứng dụng hỗ trợ khách hàng yêu cầu nhân viên đăng nhập bằng mật khẩu và OTP ở đầu ca. Khi xem từng hồ sơ, nhân viên phải nhập lại OTP. Một số nhân viên chụp màn hình dữ liệu để tiện đối chiếu, chia sẻ phiên khi có đồng nghiệp cần hỗ trợ và yêu cầu quyền truy cập tất cả khách hàng vì xin thêm quyền quá lâu. Trưởng nhóm đề xuất bỏ hẳn MFA và cấp quyền toàn bộ cho nhân viên hỗ trợ để tăng năng suất.

### Yêu cầu

1. Phân loại từng friction: bước nào bảo vệ ranh giới thực sự, bước nào gây lặp, bước nào do quy trình cấp quyền kém?
2. Vẽ một luồng mới cho đăng nhập, xem hồ sơ được giao, truy cập hồ sơ ngoài phạm vi, xuất dữ liệu và khôi phục tài khoản.
3. Đề xuất ít nhất bốn kiểm soát phía máy chủ để bảo vệ dữ liệu dù giao diện có ít bước hơn.
4. Xác định thời điểm nên yêu cầu step-up, khi nào cần quyền theo nhiệm vụ hoặc phê duyệt, và khi nào chỉ cần kiểm tra quyền bình thường.
5. Nêu hai đường tấn công liên quan đến hỗ trợ/khôi phục và hai tình huống báo động giả từ tín hiệu thiết bị hoặc mạng.
6. Thiết kế tối thiểu ba chỉ số trải nghiệm và ba guardrail bảo mật để đo kết quả thay đổi.

### Gợi ý đối chiếu

MFA khi bắt đầu phiên và step-up trước thao tác đặc biệt có thể hợp lý, còn OTP ở mọi hồ sơ có thể gây friction lặp nếu mức rủi ro và trạng thái phiên không đổi. Nhân viên nên có quyền xem dữ liệu thuộc nhóm được giao, quyền truy cập hồ sơ ngoài nhóm có thể yêu cầu lý do và quyền tạm thời; xuất hàng loạt cần kiểm tra quyền theo phạm vi và đánh giá rủi ro riêng. Backend phải xác minh danh tính, phân quyền từng tài nguyên, giới hạn xuất, ghi audit và bảo vệ phiên. Luồng hỗ trợ không được cho phép lấy lại tài khoản chỉ từ thông tin có thể công khai. Đo thời gian xử lý hồ sơ, tỷ lệ hoàn thành, số phiếu xin quyền và đồng thời xem tỷ lệ truy cập bị từ chối đúng, dấu hiệu chia sẻ phiên, xuất dữ liệu bất thường và khả năng phát hiện hành vi lạm dụng.

## 18. Checklist cho buổi review kiến trúc

- [ ] Đã mô tả nhiệm vụ hợp lệ và abuse case cho từng bước bảo mật gây gián đoạn.
- [ ] Có bằng chứng cụ thể cho việc giữ, giảm hoặc thay thế mỗi điểm friction quan trọng.
- [ ] Các quyết định danh tính, quyền và điều kiện nghiệp vụ được thực thi phía máy chủ ở đúng ranh giới.
- [ ] Đăng nhập và step-up được thiết kế theo hành động, mức tin cậy, phạm vi, độ mới và thời hạn.
- [ ] Quyền mặc định và quyền đặc biệt tuân thủ đặc quyền tối thiểu, có cơ chế cấp, rà soát và thu hồi.
- [ ] Thao tác nguy hiểm hiển thị đúng đối tượng, môi trường, tác động và khả năng hoàn tác.
- [ ] Thông báo lỗi cung cấp đường khắc phục hợp lệ mà không tiết lộ bí mật hay trạng thái nhạy cảm.
- [ ] Các phương thức xác thực và khôi phục đều khả dụng với nhóm người dùng, thiết bị và nhu cầu tiếp cận thực tế.
- [ ] Quy trình hỗ trợ, break-glass và ngoại lệ đã được threat-model và có audit.
- [ ] Có kịch bản fail secure cho IdP, MFA, cấp quyền, audit và request không rõ trạng thái.
- [ ] Các thay đổi giảm friction được kiểm thử với đường đi hợp lệ, bypass, replay, mất quyền và lỗi hệ thống.
- [ ] Chỉ số trải nghiệm được đo cùng security guardrail, có người phụ trách đánh giá sau triển khai.

## 19. Kết luận

Giảm security friction không cần thiết là làm cho **hành vi an toàn trở thành đường đi thuận tiện và dễ hiểu nhất**. Cách tiếp cận bắt đầu từ mục tiêu thực tế của người dùng và mô hình đe dọa, sau đó đặt kiểm soát tại ranh giới có thẩm quyền, dùng mặc định an toàn, quyền vừa đủ và xác thực tăng cường tại thời điểm cần thiết. UX rõ ràng, khả năng tiếp cận, khôi phục an toàn và xử lý lỗi có kiểm soát giúp giảm động cơ đi đường vòng. Một thay đổi chỉ được coi là thành công khi người dùng hợp lệ làm việc dễ hơn **và** hệ thống vẫn giữ được khả năng ngăn chặn, phát hiện, truy vết những hành vi trái phép quan trọng.
