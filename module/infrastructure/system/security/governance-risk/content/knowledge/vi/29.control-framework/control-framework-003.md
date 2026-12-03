# Preventive control

Preventive control (kiểm soát phòng ngừa) là biện pháp được thiết kế để ngăn một sự kiện không mong muốn xảy ra, giảm cơ hội để nguyên nhân dẫn đến sự kiện hoặc loại bỏ điều kiện có thể tạo ra sai lệch. Trong an toàn thông tin, preventive control giúp bảo vệ tài sản, dữ liệu, dịch vụ và quy trình trước khi sự cố phát sinh. Ví dụ gồm xác thực đa yếu tố, phân quyền tối thiểu, cấu hình an toàn mặc định, phân đoạn mạng, phê duyệt thay đổi, mã hóa phù hợp và đào tạo theo vai trò.

Trong chương trình SECURITY_GOVERNANCE_RISK, preventive control là một phần của khung kiểm soát liên kết với mục tiêu kinh doanh, tài sản, kịch bản rủi ro, risk owner, control owner và bằng chứng. Một biện pháp chỉ thực sự có giá trị phòng ngừa khi được thiết kế để xử lý nguyên nhân hoặc đường dẫn của kịch bản cụ thể, bao phủ đúng phạm vi và được triển khai nhất quán. Việc có công cụ hoặc chính sách trên giấy chưa đủ để kết luận rủi ro đã giảm.

## 1. Preventive control là gì?

Preventive control là hoạt động, quy tắc, cấu hình hoặc cơ chế được áp dụng trước khi sự kiện xảy ra nhằm ngăn chặn, làm khó hoặc giảm khả năng sự kiện đó thành hiện thực. Kiểm soát có thể tác động vào con người, quy trình, công nghệ, môi trường vật lý hoặc quan hệ với nhà cung cấp.

Ví dụ, tổ chức yêu cầu MFA cho tài khoản truy cập từ xa. Mục tiêu của kiểm soát là làm giảm khả năng kẻ tấn công sử dụng mật khẩu bị đánh cắp để đăng nhập. Nếu MFA chỉ áp dụng cho một số ứng dụng nhưng bỏ qua tài khoản quản trị hoặc API token, phạm vi kiểm soát chưa bao phủ đầy đủ kịch bản.

Preventive control thường trả lời ba câu hỏi:

- **Sự kiện nào cần ngăn ngừa?** Xác định kịch bản, nguyên nhân và tài sản có thể bị ảnh hưởng.
- **Cơ chế nào làm giảm cơ hội xảy ra?** Mô tả hành động, quy tắc hoặc cấu hình cụ thể.
- **Làm sao biết kiểm soát đang được áp dụng?** Xác định phạm vi, người chịu trách nhiệm và bằng chứng triển khai, vận hành.

### 1.1. Mục tiêu của kiểm soát phòng ngừa

- Ngăn truy cập, sử dụng, thay đổi hoặc tiết lộ tài sản trái phép.
- Loại bỏ điểm yếu hoặc điều kiện dễ bị khai thác trước khi đưa hệ thống vào vận hành.
- Giảm xác suất lỗi con người, sai quy trình hoặc cấu hình không an toàn.
- Giới hạn quyền và phạm vi ảnh hưởng nếu một tài khoản hoặc thành phần bị xâm phạm.
- Bảo đảm hoạt động nhạy cảm được thực hiện bởi người có thẩm quyền.
- Hạn chế việc dữ liệu không cần thiết được thu thập, lưu giữ hoặc chia sẻ.
- Đưa yêu cầu an toàn thông tin vào thiết kế, mua sắm, phát triển và thay đổi hệ thống.

### 1.2. Preventive control không bảo đảm rủi ro bằng không

Không có kiểm soát nào ngăn được mọi tình huống. MFA có thể giảm nguy cơ sử dụng mật khẩu bị lộ nhưng không loại bỏ hoàn toàn phishing, chiếm phiên hoặc lạm dụng quyền hợp lệ. Phân quyền tối thiểu có thể giới hạn quyền truy cập nhưng vẫn cần quản lý tài khoản đặc quyền và rà soát quyền định kỳ. Mã hóa có thể bảo vệ dữ liệu trong một số trạng thái nhưng không ngăn người dùng hợp lệ xuất dữ liệu qua ứng dụng.

Vì vậy, preventive control thường được kết hợp với detective, corrective, response và recovery control. Các lớp này bổ sung cho nhau trong toàn bộ vòng đời quản lý rủi ro.

## 2. Phân biệt preventive control với các loại kiểm soát khác

Các loại control được phân biệt theo mục tiêu chính của chúng. Một cơ chế có thể thực hiện nhiều chức năng tùy cách thiết kế.

| Loại control | Mục tiêu chính | Thời điểm tác động | Ví dụ |
|---|---|---|---|
| Preventive – Phòng ngừa | Ngăn sự kiện hoặc giảm cơ hội xảy ra | Trước sự kiện | MFA, phân quyền tối thiểu, secure configuration, phê duyệt trước triển khai |
| Detective – Phát hiện | Nhận biết sự kiện hoặc sai lệch đã xảy ra hay đang diễn ra | Trong hoặc sau khi sự kiện bắt đầu | SIEM alert, giám sát truy cập, rà soát nhật ký |
| Corrective – Khắc phục | Sửa điểm yếu hoặc trạng thái không phù hợp | Sau khi phát hiện sai lệch | Vá lỗi, sửa cấu hình, thu hồi quyền thừa |
| Response – Ứng phó | Khoanh vùng và hạn chế hậu quả của sự cố | Khi sự cố xảy ra | Cô lập thiết bị, khóa tài khoản, thu hồi token |
| Recovery – Phục hồi | Khôi phục dịch vụ hoặc dữ liệu | Sau gián đoạn hoặc thiệt hại | Khôi phục từ backup, chuyển sang site dự phòng |
| Directive – Định hướng | Hướng dẫn hành vi và yêu cầu phải tuân thủ | Trước và trong hoạt động | Chính sách, tiêu chuẩn, quy trình, đào tạo |

Một chính sách yêu cầu MFA là directive control; cấu hình hệ thống buộc người dùng thực hiện MFA là preventive control. Nhật ký ghi nhận lần đăng nhập thất bại là detective control. Tự động khóa tài khoản khi phát hiện hành vi nguy hiểm có thể vừa là detective vừa là response control. Cần phân loại theo chức năng thực tế, không chỉ theo tên công cụ.

## 3. Các nhóm preventive control

Preventive control có thể được triển khai qua nhiều lớp. Khung kiểm soát nên kết hợp biện pháp phù hợp với tài sản, kịch bản rủi ro, mức độ trọng yếu và khả năng vận hành.

### 3.1. Kiểm soát quản trị và chính sách

Nhóm này thiết lập nguyên tắc, quyền hạn và điều kiện trước khi hoạt động được thực hiện.

- Chính sách an toàn thông tin quy định yêu cầu tối thiểu.
- Quy trình phê duyệt xác định ai có quyền cấp truy cập hoặc chấp thuận thay đổi.
- Phân tách nhiệm vụ ngăn một người tự khởi tạo, phê duyệt và hoàn tất giao dịch nhạy cảm.
- Điều khoản hợp đồng quy định yêu cầu bảo mật với nhà cung cấp.
- Quy trình onboarding và offboarding kiểm soát cấp và thu hồi quyền.
- Quy định phân loại dữ liệu xác định cách xử lý, lưu trữ và chia sẻ.

Kiểm soát quản trị chỉ hiệu quả khi được truyền đạt, áp dụng và giám sát. Một chính sách có chữ ký phê duyệt nhưng không được chuyển thành quy trình, cấu hình hoặc trách nhiệm cụ thể sẽ khó ngăn ngừa sai lệch.

### 3.2. Kiểm soát con người và tổ chức

- Kiểm tra lý lịch hoặc điều kiện tuyển dụng trong phạm vi pháp luật cho phép và phù hợp vị trí.
- Đào tạo nhận thức theo vai trò, đặc biệt với người xử lý dữ liệu nhạy cảm hoặc quyền đặc quyền.
- Cam kết bảo mật và quy tắc sử dụng tài sản.
- Phân công trách nhiệm rõ ràng và giới hạn quyền theo nhiệm vụ.
- Kiểm tra chéo hoặc phê duyệt độc lập cho hoạt động nhạy cảm.

Đào tạo cần gắn với hành vi cụ thể, chẳng hạn nhận diện yêu cầu thanh toán bất thường, bảo vệ thông tin xác thực hoặc xác minh người nhận trước khi chia sẻ dữ liệu. Chỉ ghi nhận nhân viên đã tham gia khóa học chưa chứng minh họ có thể áp dụng đúng trong công việc.

### 3.3. Kiểm soát kỹ thuật

| Kiểm soát | Cách phòng ngừa | Phạm vi cần xác định |
|---|---|---|
| MFA | Giảm khả năng đăng nhập chỉ bằng mật khẩu bị lộ | Người dùng, tài khoản đặc quyền, ứng dụng, giao thức và đường truy cập |
| Least privilege | Hạn chế quyền truy cập và thao tác ở mức cần thiết | Vai trò, tài nguyên, thời hạn và quyền đặc biệt |
| Secure configuration | Loại bỏ cấu hình mặc định hoặc không an toàn | Máy chủ, endpoint, cloud service, thiết bị mạng và ứng dụng |
| Network segmentation | Hạn chế đường kết nối giữa vùng tin cậy khác nhau | Vùng mạng, luồng được phép, điểm quản trị và hệ thống dùng chung |
| Encryption | Bảo vệ tính bí mật của dữ liệu trong trạng thái lưu hoặc truyền phù hợp | Dữ liệu, giao thức, khóa, vòng đời khóa và bản sao |
| Application allowlisting | Chỉ cho phép phần mềm hoặc thành phần được phê duyệt chạy | Endpoint, server, môi trường phát triển và quy trình cập nhật |
| Input validation | Ngăn dữ liệu đầu vào không hợp lệ đi vào xử lý | API, biểu mẫu, dịch vụ và quy tắc nghiệp vụ |
| Rate limiting | Giới hạn tốc độ yêu cầu để giảm lạm dụng một số chức năng | API, tài khoản, IP, tài nguyên và ngưỡng phù hợp |
| Secrets management | Ngăn khóa và bí mật bị lưu hoặc chia sẻ sai cách | API key, token, mật khẩu dịch vụ, chứng thư và người truy cập |
| Data minimization | Giảm dữ liệu được thu thập, lưu giữ hoặc chia sẻ | Trường dữ liệu, mục đích, thời hạn và luồng dữ liệu |

### 3.4. Kiểm soát vật lý và môi trường

- Kiểm soát ra vào khu vực đặt thiết bị và tài liệu nhạy cảm.
- Khóa tủ, rack và phòng máy; quản lý chìa khóa hoặc thẻ ra vào.
- Giới hạn người được phép tiếp cận thiết bị lưu trữ.
- Bảo vệ nguồn điện, điều hòa, phòng cháy và môi trường vận hành.
- Quy trình khách tham quan, giao nhận và vận chuyển tài sản.
- Bảo vệ màn hình, tài liệu in và khu vực làm việc.

Kiểm soát vật lý có thể ngăn truy cập trực tiếp, trộm cắp hoặc can thiệp thiết bị. Cần xem xét cả tài sản tại văn phòng, trung tâm dữ liệu, chi nhánh, địa điểm thuê và nơi nhà cung cấp vận hành.

## 4. Thiết kế preventive control dựa trên rủi ro

Không nên chọn control chỉ vì công cụ phổ biến hoặc vì tổ chức khác đang dùng. Kiểm soát phải được lựa chọn từ mục tiêu cần bảo vệ và cơ chế của kịch bản rủi ro.

### 4.1. Bắt đầu từ risk scenario

Một kịch bản nên mô tả nguyên nhân, sự kiện và hậu quả. Ví dụ:

> Do tài khoản quản trị dùng mật khẩu bị tái sử dụng và không yêu cầu xác thực mạnh, đối tượng chiếm được mật khẩu có thể đăng nhập từ xa vào hệ thống CRM, dẫn đến truy cập và trích xuất dữ liệu khách hàng.

Từ kịch bản này, nhóm thiết kế có thể xem xét MFA, quản lý tài khoản đặc quyền, giới hạn truy cập từ xa, password screening, bảo vệ phiên và phân quyền tối thiểu. Mỗi control cần có mục tiêu cụ thể và giải thích nó tác động vào nguyên nhân hoặc đường dẫn nào.

### 4.2. Xác định control objective

Control objective mô tả kết quả mà kiểm soát cần đạt, không chỉ tên giải pháp. Ví dụ:

- Chỉ tài khoản được phê duyệt mới có thể truy cập hệ thống quản trị.
- Tài khoản đặc quyền phải sử dụng xác thực mạnh và được quản lý tập trung.
- Dữ liệu nhạy cảm chỉ được chia sẻ với người nhận có thẩm quyền và đúng mục đích.
- Thay đổi cấu hình sản xuất phải được kiểm tra và phê duyệt trước khi triển khai.
- Mọi quyền truy cập của nhân sự hoặc nhà cung cấp phải được thu hồi khi không còn nhu cầu.

Một objective rõ giúp xác định control có phù hợp hay không và bằng chứng nào chứng minh kết quả.

### 4.3. Xác định phạm vi và điểm áp dụng

Kiểm soát cần xác định cụ thể:

- Tài sản, dữ liệu, ứng dụng, môi trường và đơn vị được bao phủ.
- Nhóm người dùng, tài khoản dịch vụ và nhà cung cấp liên quan.
- Điểm thực thi: thiết bị, hệ điều hành, ứng dụng, API, mạng hoặc quy trình.
- Các trường hợp loại trừ và lý do.
- Phụ thuộc kỹ thuật, vận hành hoặc bên thứ ba.

Phạm vi mơ hồ tạo ra khoảng trống. Ví dụ, “MFA được bật cho nhân viên” có thể bỏ sót tài khoản quản trị, tài khoản dịch vụ, truy cập khẩn cấp hoặc ứng dụng tích hợp.

### 4.4. Chọn cơ chế và đánh giá khả thi

Đánh giá control dựa trên hiệu quả dự kiến, chi phí, độ phức tạp, ảnh hưởng đến hoạt động, khả năng mở rộng và năng lực duy trì. Control quá phức tạp có thể bị người dùng tìm cách né tránh hoặc đội vận hành không đủ khả năng duy trì.

### 4.5. Thiết kế cách xử lý ngoại lệ

Mọi kiểm soát đều có trường hợp không thể áp dụng trực tiếp. Cần quy định cách đề nghị ngoại lệ, người phê duyệt, thời hạn, kiểm soát bù trừ và điều kiện đóng. Ngoại lệ không nên được tạo bằng cách bỏ qua cấu hình hoặc tự ý đưa tài sản ra khỏi phạm vi.

## 5. Nguyên tắc thiết kế kiểm soát phòng ngừa

### 5.1. Secure by design và secure by default

An toàn thông tin cần được đưa vào thiết kế từ đầu. Cấu hình mặc định nên hạn chế quyền, tắt dịch vụ không cần thiết, không dùng thông tin xác thực mặc định và yêu cầu thay đổi cấu hình trước khi đưa vào vận hành. Việc bật an toàn sau khi hệ thống đã triển khai thường tốn kém và dễ bỏ sót phụ thuộc.

### 5.2. Least privilege và need to know

Người dùng và hệ thống chỉ được cấp quyền cần thiết để thực hiện nhiệm vụ. Quyền cần gắn với vai trò, tài sản và thời hạn; quyền đặc quyền nên được cấp có kiểm soát và có thể thu hồi. Need to know áp dụng với thông tin: có quyền trong tổ chức không đồng nghĩa được xem mọi dữ liệu.

### 5.3. Segregation of duties

Phân tách nhiệm vụ giúp ngăn một cá nhân kiểm soát toàn bộ một hoạt động nhạy cảm. Ví dụ, người tạo yêu cầu thanh toán không đồng thời là người phê duyệt và thực hiện thanh toán. Nếu quy mô tổ chức không cho phép tách hoàn toàn, có thể dùng kiểm tra độc lập, phê duyệt bù trừ hoặc giám sát tăng cường.

### 5.4. Defense in depth

Không dựa vào một lớp duy nhất. Kiểm soát có thể được bố trí ở danh tính, endpoint, mạng, ứng dụng, dữ liệu và quy trình. Nếu một lớp thất bại, các lớp khác vẫn có thể hạn chế đường dẫn hoặc phạm vi ảnh hưởng.

### 5.5. Fail secure và xử lý lỗi an toàn

Khi một thành phần kiểm soát không hoạt động, hệ thống cần có hành vi mặc định phù hợp với mức rủi ro. Ví dụ, nếu không xác minh được quyền truy cập vào dữ liệu nhạy cảm, hệ thống có thể từ chối truy cập thay vì cho phép mặc định. Tuy nhiên, fail secure cần được cân bằng với yêu cầu an toàn con người, tính liên tục và cơ chế truy cập khẩn cấp có kiểm soát.

### 5.6. Tối thiểu hóa dữ liệu và quyền

Không thu thập hoặc lưu giữ thông tin chỉ vì có thể thu thập. Giảm dữ liệu và quyền giúp thu hẹp phạm vi thiệt hại nếu một tài khoản, thiết bị hoặc dịch vụ bị xâm phạm.

### 5.7. Tự động hóa có kiểm soát

Tự động hóa có thể áp dụng cấu hình nhất quán và giảm lỗi thủ công, nhưng cần có kiểm thử, kiểm soát thay đổi, nhật ký và cơ chế khôi phục. Một lỗi trong mẫu cấu hình hoặc pipeline tự động có thể lan rộng nhanh hơn lỗi thao tác đơn lẻ.

## 6. Vòng đời triển khai preventive control

Kiểm soát phòng ngừa cần được quản lý từ lúc xác định nhu cầu đến khi thay đổi hoặc ngừng sử dụng.

```mermaid
flowchart TD
    A[Nhận diện mục tiêu và risk scenario] --> B[Xác định control objective]
    B --> C[Thiết kế control và phạm vi]
    C --> D[Đánh giá hiệu quả, chi phí và tác động]
    D --> E[Phê duyệt và phân công owner]
    E --> F[Triển khai cấu hình hoặc quy trình]
    F --> G[Kiểm tra và nghiệm thu]
    G --> H[Vận hành và lưu bằng chứng]
    H --> I[Rà soát, kiểm thử và cải tiến]
    I --> J{Có thay đổi hoặc control không còn phù hợp?}
    J -->|Có| C
    J -->|Không| H
```

### 6.1. Nhận diện nhu cầu

Xác định tài sản, mục tiêu, kịch bản rủi ro, nguyên nhân và yêu cầu cần phòng ngừa. Sử dụng kết quả đánh giá rủi ro, phân loại dữ liệu, BIA, kiểm toán, sự cố và yêu cầu pháp lý hoặc hợp đồng.

### 6.2. Thiết kế và phê duyệt

Mô tả objective, control activity, phạm vi, owner, tần suất, điều kiện kích hoạt, tiêu chí thành công, phụ thuộc và ngoại lệ. Đánh giá rủi ro do chính control có thể tạo ra, chẳng hạn gián đoạn hoạt động hoặc tạo điểm lỗi tập trung.

### 6.3. Triển khai

Thực hiện cấu hình, cập nhật quy trình, đào tạo người dùng hoặc sửa kiến trúc. Cần quản lý thay đổi, kiểm tra trong môi trường phù hợp và có kế hoạch quay lui nếu control gây tác động ngoài dự kiến.

### 6.4. Kiểm tra trước khi đưa vào vận hành

Xác minh control bao phủ đúng đối tượng, hoạt động như thiết kế, không tạo đường vòng không được kiểm soát và có thể tạo bằng chứng. Kiểm thử cả trường hợp hợp lệ, không hợp lệ và ngoại lệ.

### 6.5. Vận hành và giám sát

Control owner bảo đảm hoạt động được thực hiện đúng lịch, cấu hình không bị thay đổi trái phép và sai lệch được xử lý. Khi tài sản, người dùng, kiến trúc hoặc threat thay đổi, cần xem xét lại phạm vi.

### 6.6. Rà soát và cải tiến

Đánh giá định kỳ và sau sự cố, thay đổi lớn hoặc phát hiện control failure. Nếu control không còn xử lý đúng nguyên nhân hoặc không phù hợp với công nghệ mới, cần thiết kế lại, bổ sung lớp khác hoặc thay thế.

## 7. Viết control description có thể kiểm chứng

Mô tả control cần đủ cụ thể để người vận hành hiểu việc phải làm và người đánh giá có thể kiểm tra.

Một control description nên có:

1. **Control ID và tên:** định danh ổn định, tên dễ hiểu.
2. **Control objective:** kết quả cần đạt.
3. **Activity:** hành động hoặc cơ chế thực tế.
4. **Scope:** hệ thống, dữ liệu, người dùng và môi trường được bao phủ.
5. **Owner và operator:** người chịu trách nhiệm và người trực tiếp thực hiện.
6. **Frequency / trigger:** tần suất hoặc sự kiện kích hoạt.
7. **Criteria:** tiêu chí để xác định đạt hoặc không đạt.
8. **Evidence:** hồ sơ, log, cấu hình hoặc kết quả cần lưu.
9. **Exception handling:** cách xử lý khi không thể áp dụng hoặc khi control thất bại.
10. **Linked risks:** các risk scenario mà control hỗ trợ xử lý.

Ví dụ mô tả chưa đủ: “Bật MFA cho hệ thống”.

Ví dụ mô tả có thể kiểm chứng:

> Với mọi tài khoản người dùng và quản trị có thể truy cập từ xa vào môi trường sản xuất CRM, nền tảng IAM yêu cầu MFA trước khi cấp phiên. Control owner IAM rà soát báo cáo tài khoản và chính sách xác thực hằng tháng; tài khoản không đáp ứng phải bị chặn hoặc được xử lý theo ngoại lệ đã phê duyệt. Cấu hình chính sách, danh sách tài khoản thuộc phạm vi, báo cáo xác thực và hồ sơ ngoại lệ được lưu trong kho bằng chứng.

Mô tả này xác định mục tiêu, phạm vi, cơ chế, owner, tần suất, tiêu chí và bằng chứng. Người đánh giá vẫn cần kiểm tra thực tế để xác nhận control đã triển khai và vận hành đúng.

## 8. Đánh giá hiệu lực của preventive control

Đánh giá control cần tách ba câu hỏi: thiết kế có phù hợp không, control đã được triển khai đúng chưa và control có vận hành hiệu quả không.

| Chiều đánh giá | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| Design effectiveness | Nếu thực hiện đúng, control có ngăn nguyên nhân hoặc đường dẫn của risk scenario không? | Control objective, thiết kế, phân tích phạm vi, yêu cầu kỹ thuật và quy trình |
| Implementation | Control đã được cấu hình hoặc đưa vào sử dụng trên đúng tài sản và đối tượng chưa? | Cấu hình, danh sách hệ thống, kết quả triển khai, biên bản nghiệm thu |
| Operating effectiveness | Control có hoạt động nhất quán, đúng người, đúng tần suất và xử lý ngoại lệ không? | Log, báo cáo rà soát, ticket, mẫu kiểm tra, bằng chứng phê duyệt và kết quả kiểm thử |

### 8.1. Kiểm tra thiết kế

Đánh giá control có xử lý đúng nguyên nhân hay không. Nếu risk scenario là tài khoản API bị lạm dụng, việc yêu cầu MFA cho người dùng tương tác có thể không bao phủ API token. Cần xác định điểm kiểm soát thực sự và các đường dẫn còn lại.

### 8.2. Kiểm tra triển khai

Đối chiếu cấu hình với phạm vi đã duyệt. Ví dụ, lấy danh sách toàn bộ tài khoản đặc quyền từ nguồn chuẩn và kiểm tra có tài khoản nào bị loại khỏi chính sách MFA. Không chỉ dựa vào ảnh chụp màn hình của một tài khoản mẫu.

### 8.3. Kiểm tra vận hành

Kiểm tra mẫu bằng chứng theo kỳ, xem các ngoại lệ có được phê duyệt, cảnh báo có được xử lý và thay đổi có được ghi nhận. Một control chạy tự động vẫn cần kiểm tra cấu hình, quyền quản trị, nguồn dữ liệu và lỗi thực thi.

### 8.4. Kết luận và liên hệ với risk

Kết quả đánh giá control không tự động trở thành risk rating. Risk owner cần xem xét control có ảnh hưởng đến likelihood hoặc impact của kịch bản như thế nào, sau đó đánh giá current hoặc residual risk theo phương pháp của tổ chức. Nếu control có thiết kế tốt nhưng không bao phủ toàn bộ tài sản, rủi ro vẫn có thể cao.

## 9. Ví dụ các preventive control trong thực tế

### 9.1. Ngăn chiếm tài khoản

**Risk scenario:** Đối tượng có thể dùng thông tin xác thực bị đánh cắp để truy cập hệ thống nội bộ.

**Preventive controls:**

- MFA cho tài khoản người dùng và đặc quyền.
- Chặn mật khẩu phổ biến hoặc đã bị lộ theo khả năng của nền tảng.
- Giới hạn truy cập từ thiết bị và vị trí được quản lý.
- Cấp quyền theo vai trò và thời hạn.
- Quản lý tài khoản đặc quyền qua cơ chế kiểm soát tập trung.

**Bằng chứng:** chính sách IAM, cấu hình MFA, danh sách tài khoản, báo cáo quyền, hồ sơ cấp quyền và ngoại lệ.

### 9.2. Ngăn lộ dữ liệu qua email

**Risk scenario:** Nhân viên gửi nhầm tệp chứa dữ liệu khách hàng cho người nhận bên ngoài.

**Preventive controls:**

- Phân loại và gắn nhãn dữ liệu.
- DLP kiểm tra người nhận, loại dữ liệu và điều kiện chia sẻ.
- Hạn chế tự động hoàn thành địa chỉ ngoài tổ chức trong trường hợp phù hợp.
- Yêu cầu xác nhận hoặc phê duyệt với dữ liệu nhạy cảm.
- Chỉ cho phép chia sẻ qua kênh được phê duyệt.

**Bằng chứng:** cấu hình DLP, bộ quy tắc, kiểm thử tình huống, hồ sơ phê duyệt và nhật ký thay đổi.

### 9.3. Ngăn thay đổi trái phép trên môi trường sản xuất

**Risk scenario:** Thay đổi không được kiểm tra có thể gây lỗi dịch vụ hoặc mở ra điểm yếu bảo mật.

**Preventive controls:**

- Phê duyệt trước khi triển khai.
- Phân tách người phát triển, người phê duyệt và người triển khai.
- Kiểm thử bảo mật và chức năng trước khi phát hành.
- Pipeline chỉ cho phép artifact đã được kiểm tra và ký.
- Giới hạn quyền thay đổi trực tiếp trên production.

**Bằng chứng:** change ticket, kết quả kiểm thử, phê duyệt, pipeline log, artifact signature và danh sách quyền triển khai.

### 9.4. Ngăn truy cập vật lý trái phép

**Risk scenario:** Người không được phép tiếp cận thiết bị lưu trữ hoặc phòng máy.

**Preventive controls:**

- Thẻ ra vào theo vai trò và khu vực.
- Phê duyệt trước cho khách và nhà thầu.
- Khóa rack, tủ và thiết bị lưu trữ.
- Đối chiếu quyền ra vào với danh sách nhân sự còn hiệu lực.

**Bằng chứng:** danh sách quyền, hồ sơ cấp thẻ, nhật ký ra vào, phê duyệt khách và biên bản kiểm tra vật lý.

## 10. Ví dụ xuyên suốt: thiết kế phòng ngừa cho hệ thống CRM

Một tổ chức sử dụng CRM để lưu hồ sơ khách hàng, lịch sử giao dịch và yêu cầu hỗ trợ. Nhân viên nội bộ, ứng dụng tích hợp và nhà cung cấp có thể truy cập các phần khác nhau của hệ thống. Mục tiêu là ngăn truy cập trái phép và hạn chế việc dữ liệu được xuất ra ngoài phạm vi cho phép.

### 10.1. Xác định kịch bản

Do quyền API được cấp quá rộng và khóa tích hợp không được quản lý an toàn, người chiếm được khóa có thể trích xuất dữ liệu khách hàng, dẫn đến xâm phạm quyền riêng tư, gian lận và mất niềm tin.

### 10.2. Thiết kế control

| Control objective | Preventive control | Phạm vi | Bằng chứng |
|---|---|---|---|
| Chỉ cấp quyền cần thiết | Giới hạn API scope theo dữ liệu và thao tác cần dùng | Mọi ứng dụng tích hợp CRM | Cấu hình scope, phê duyệt và kết quả rà soát |
| Bảo vệ bí mật tích hợp | Lưu API key trong secret manager và giới hạn quyền đọc | Khóa và tài khoản dịch vụ | Cấu hình vault, access policy và audit log |
| Hạn chế thời gian phơi lộ | Xoay vòng khóa theo lịch và khi có dấu hiệu lộ | API key, token và chứng thư | Lịch xoay vòng, ticket và log thu hồi |
| Hạn chế xuất dữ liệu | Chỉ cho phép vai trò được duyệt xuất trường dữ liệu cần thiết | Người dùng và ứng dụng CRM | Ma trận quyền, phê duyệt và kiểm thử |
| Ngăn thay đổi cấu hình trái phép | Quản lý thay đổi và phê duyệt trước khi sửa tích hợp | Môi trường production | Change record, kết quả kiểm thử và log triển khai |

### 10.3. Kiểm tra trước khi vận hành

Nhóm triển khai kiểm tra từng ứng dụng chỉ có scope cần thiết, API key không nằm trong mã nguồn, quyền truy cập secret manager được giới hạn và chức năng xuất dữ liệu bị giới hạn theo vai trò. Các tình huống thử gồm tài khoản không có quyền, khóa hết hạn, ứng dụng yêu cầu trường dữ liệu ngoài phạm vi và thay đổi chưa được phê duyệt.

### 10.4. Theo dõi hiệu lực

Control owner kiểm tra định kỳ quyền API, khóa tích hợp và quyền xuất dữ liệu. Risk owner xem xét các thay đổi hoặc phát hiện có ảnh hưởng đến kịch bản. Nếu một ứng dụng mới được tích hợp hoặc quyền scope được mở rộng, phạm vi kiểm soát và risk assessment phải được cập nhật.

## 11. Chỉ số theo dõi preventive control

Chỉ số nên phản ánh mức độ bao phủ, trạng thái và khả năng phòng ngừa của control. Không nên chỉ đo số lượng công cụ được mua hoặc số chính sách được ban hành.

| Chỉ số | Cách hiểu | Ý nghĩa |
|---|---|---|
| MFA coverage | Tỷ lệ tài khoản thuộc phạm vi đã bật và thực thi MFA | Phát hiện khoảng trống xác thực |
| Privileged access review coverage | Tỷ lệ tài khoản đặc quyền được rà soát đúng kỳ | Theo dõi việc duy trì quyền tối thiểu |
| Secure baseline compliance | Tỷ lệ tài sản áp dụng cấu hình chuẩn đã duyệt | Đo mức độ triển khai hardening |
| Unapproved change rate | Số thay đổi không có phê duyệt hợp lệ trên tổng thay đổi được kiểm tra | Phát hiện sai lệch quy trình thay đổi |
| Critical asset control coverage | Tỷ lệ tài sản trọng yếu có control phòng ngừa bắt buộc | Đo mức bao phủ trên tài sản quan trọng |
| Exception age | Thời gian ngoại lệ còn mở | Phát hiện kiểm soát không được áp dụng kéo dài |
| Control test pass rate | Tỷ lệ mẫu kiểm tra đáp ứng tiêu chí | Theo dõi kết quả kiểm thử; cần xem cùng phạm vi và chất lượng mẫu |
| Secret rotation compliance | Tỷ lệ bí mật được xoay vòng đúng chính sách | Theo dõi quản lý khóa và token |
| Policy bypass count | Số trường hợp vượt hoặc né cơ chế phòng ngừa đã xác minh | Nhận diện hành vi và thiết kế kiểm soát chưa phù hợp |

Mỗi chỉ số cần định nghĩa tử số, mẫu số, phạm vi, nguồn dữ liệu, tần suất, owner và ngưỡng cảnh báo. Ví dụ, MFA coverage cần làm rõ có tính tài khoản dịch vụ, tài khoản khẩn cấp và tài khoản nhà cung cấp hay không. Tỷ lệ cao không bảo đảm control hiệu quả nếu có nhiều ngoại lệ hoặc cơ chế có thể bị bypass.

## 12. Những giới hạn và rủi ro do preventive control tạo ra

Kiểm soát phòng ngừa có thể thất bại hoặc tạo tác dụng phụ. Cần xem xét các giới hạn trước khi đưa vào vận hành.

| Giới hạn hoặc tác dụng phụ | Ví dụ | Cách quản lý |
|---|---|---|
| Bypass | MFA không bao phủ API token hoặc tài khoản legacy | Kiểm kê đường truy cập, loại bỏ tài khoản cũ và kiểm tra phạm vi |
| Misconfiguration | Firewall rule hoặc DLP policy quá rộng hoặc quá lỏng | Peer review, kiểm thử và quản lý thay đổi |
| False positive | DLP chặn giao dịch hợp lệ | Hiệu chỉnh quy tắc, quy trình ngoại lệ và giám sát tác động |
| Operational friction | Quy trình phê duyệt quá chậm khiến người dùng tìm cách né | Thiết kế luồng phù hợp và cơ chế khẩn cấp có kiểm soát |
| Single point of failure | Dịch vụ IAM tập trung ngừng hoạt động | Dự phòng, kiểm thử khôi phục và bảo vệ quyền quản trị |
| Control fatigue | Quá nhiều bước xác nhận khiến người dùng bỏ qua cảnh báo | Ưu tiên cảnh báo có ý nghĩa và cải thiện trải nghiệm |
| Shared dependency | Nhiều control phụ thuộc cùng nguồn định danh hoặc cấu hình | Phân tích phụ thuộc và kiểm soát độc lập khi cần |
| Incomplete coverage | Thiết bị hoặc nhà cung cấp nằm ngoài danh mục | Kiểm kê, discovery và xác nhận owner |

Không nên giả định preventive control sẽ ngăn mọi sự kiện. Cần có detective control để phát hiện khi biện pháp bị vượt qua, response control để khoanh vùng và recovery control để khôi phục khi hậu quả xảy ra.

## 13. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Risk owner | Xác định kịch bản, mức rủi ro, yêu cầu xử lý và theo dõi rủi ro còn lại |
| Control owner | Chịu trách nhiệm thiết kế, triển khai, duy trì và cung cấp bằng chứng control |
| Control operator | Thực hiện hoạt động kiểm soát theo quy trình và lưu bằng chứng |
| Asset / service owner | Xác nhận tài sản, mục đích, phạm vi và tác động nghiệp vụ |
| Information Security | Tư vấn yêu cầu kỹ thuật, threat, vulnerability và kiểm tra thiết kế |
| GRC / Risk management | Duy trì phương pháp, control framework, liên kết risk-control và báo cáo |
| IT / Engineering / Operations | Triển khai, cấu hình, vận hành và quản lý thay đổi |
| HR / Procurement / Legal / Compliance | Tham gia kiểm soát nhân sự, hợp đồng, nghĩa vụ và quy trình liên quan |
| Internal Audit / Assurance | Đánh giá độc lập thiết kế và hiệu lực theo phạm vi được giao |
| Senior management | Phê duyệt nguồn lực, xử lý vấn đề vượt thẩm quyền và giám sát control trọng yếu |

### 13.1. Ma trận RACI tham khảo

| Hoạt động | Risk owner | Control owner | Operator | GRC / InfoSec | Lãnh đạo |
|---|---|---|---|---|---|
| Xác định kịch bản và mục tiêu | A/R | C | I | C | I |
| Thiết kế control | C | A/R | C | R/C | I |
| Phê duyệt control trọng yếu | C | R (trình) | I | C | A |
| Triển khai control | I | A | R | C | I |
| Kiểm tra trước vận hành | C | A | R | R/C | I |
| Vận hành và lưu bằng chứng | I | A | R | C | I |
| Đánh giá hiệu lực | C | R | C | A/R theo phân công | I |
| Đánh giá lại residual risk | A/R | C | I | C | I hoặc A theo thẩm quyền |

R là người thực hiện (Responsible), A là người chịu trách nhiệm cuối cùng (Accountable), C là người được tham vấn (Consulted), I là người được thông báo (Informed). Ma trận cần điều chỉnh theo cơ cấu thực tế; mỗi hoạt động cần có một vai trò chịu trách nhiệm cuối cùng rõ ràng.

## 14. Hồ sơ và bằng chứng

Một control register nên ghi nhận đủ thông tin để liên kết control với risk, tài sản, owner và bằng chứng.

| Trường | Nội dung |
|---|---|
| Control ID | Mã định danh duy nhất |
| Control name | Tên kiểm soát |
| Control objective | Kết quả cần đạt |
| Control description | Hành động, cơ chế và quy tắc cụ thể |
| Control type | Preventive hoặc loại chức năng liên quan |
| Scope | Tài sản, dữ liệu, người dùng, môi trường và đơn vị |
| Linked risk IDs | Các kịch bản rủi ro được xử lý |
| Control owner | Người chịu trách nhiệm |
| Operator | Người hoặc hệ thống thực hiện |
| Frequency / trigger | Tần suất hoặc điều kiện kích hoạt |
| Design / implementation status | Kết quả đánh giá thiết kế và triển khai |
| Operating evidence | Bằng chứng vận hành và kết quả kiểm tra |
| Exceptions | Ngoại lệ, phạm vi, thời hạn và phê duyệt |
| Last tested / next review | Ngày kiểm tra và ngày rà soát tiếp theo |
| Deficiency / action | Điểm yếu và hành động khắc phục |

Bằng chứng có thể gồm chính sách, quy trình, cấu hình, log, báo cáo rà soát, ticket, biên bản phê duyệt, kết quả kiểm thử và hồ sơ ngoại lệ. Bằng chứng cần xác định nguồn, thời điểm, người tạo, phạm vi và thời hạn lưu giữ. Bản chụp cấu hình tại một thời điểm không thay thế bằng chứng vận hành trong cả kỳ.

## 15. Sai lầm thường gặp

- **Chỉ mua công cụ mà không xác định objective:** công cụ không gắn với kịch bản và phạm vi cụ thể.
- **Mô tả control quá chung:** “bảo mật”, “kiểm tra định kỳ” hoặc “có MFA” nhưng không nêu owner, phạm vi và tiêu chí.
- **Bỏ sót tài khoản và tài sản ngoại lệ:** chỉ áp dụng cho nhân viên nhưng quên tài khoản dịch vụ, nhà cung cấp hoặc môi trường thử nghiệm.
- **Coi triển khai là hiệu lực:** có cấu hình nhưng không kiểm tra hoạt động thực tế.
- **Không kiểm tra đường bypass:** kiểm soát chính được áp dụng nhưng tồn tại đường truy cập khác.
- **Không quản lý thay đổi:** cấu hình an toàn bị thay đổi mà không đánh giá tác động.
- **Tạo quá nhiều ma sát:** người dùng tìm cách né vì quy trình khó thực hiện.
- **Không xem xét phụ thuộc chung:** nhiều control cùng mất hiệu lực khi một nền tảng lỗi.
- **Dùng preventive control thay cho mọi lớp:** không có giám sát, ứng phó hoặc phục hồi khi kiểm soát bị vượt qua.
- **Không lưu bằng chứng:** không thể chứng minh control được thực hiện đúng kỳ.
- **Không đánh giá lại risk:** rating được hạ chỉ vì control có tên trong register.

## 16. Tự kiểm tra chất lượng preventive control

Khi thiết kế hoặc rà soát một kiểm soát phòng ngừa, hãy tự hỏi:

- Control có gắn với risk scenario và mục tiêu cụ thể không?
- Objective có mô tả kết quả cần đạt thay vì chỉ nêu tên công cụ không?
- Cơ chế có tác động đến nguyên nhân hoặc đường dẫn của sự kiện không?
- Phạm vi có bao phủ tài sản, tài khoản, dữ liệu, môi trường và nhà cung cấp liên quan không?
- Có xác định owner, operator, tần suất và tiêu chí thành công không?
- Có kiểm tra trường hợp bypass, ngoại lệ và tài khoản đặc biệt không?
- Control có được kiểm thử trước khi đưa vào vận hành không?
- Có bằng chứng về thiết kế, triển khai và vận hành không?
- Có xem xét false positive, gián đoạn và phụ thuộc chung không?
- Khi control thất bại, có detective, response và recovery control hỗ trợ không?
- Risk owner có đánh giá lại likelihood, impact và residual risk dựa trên bằng chứng không?
- Có cơ chế rà soát khi tài sản, threat, công nghệ hoặc nghĩa vụ thay đổi không?

## 17. Bài tập áp dụng

Một doanh nghiệp phát hiện nhân viên có thể tải dữ liệu khách hàng từ CRM về thiết bị cá nhân. Hệ thống hiện có MFA cho người dùng đăng nhập, mã hóa đường truyền và phần mềm chống mã độc trên endpoint. Tuy nhiên, nhiều nhân viên có quyền xuất toàn bộ dữ liệu, API tích hợp dùng khóa dài hạn và chưa có quy trình phê duyệt thay đổi quyền.

Hãy thực hiện:

1. Viết risk scenario theo cấu trúc nguyên nhân, sự kiện và hậu quả.
2. Xác định control objective cho việc giới hạn xuất dữ liệu và bảo vệ API key.
3. Đề xuất ít nhất bốn preventive control, phân biệt biện pháp quản trị, con người và kỹ thuật.
4. Xác định phạm vi, owner, operator, tần suất và bằng chứng cho từng control.
5. Nêu các trường hợp có thể bypass MFA hoặc giới hạn quyền xuất dữ liệu.
6. Thiết kế một số kiểm thử trước khi đưa control vào vận hành.
7. Đề xuất chỉ số đo mức bao phủ và hiệu lực của kiểm soát.
8. Giải thích những phần risk vẫn còn và detective/response control nào cần bổ sung.

Một phương án tốt cần gắn từng control với cơ chế cụ thể của kịch bản, chỉ rõ bằng chứng kiểm tra và không kết luận residual risk thấp chỉ dựa trên số lượng control.

Preventive control giúp tổ chức ngăn ngừa sự kiện rủi ro bằng cách xử lý nguyên nhân, giới hạn quyền và thiết lập điều kiện an toàn trước khi hoạt động diễn ra. Khi kiểm soát được thiết kế từ risk scenario, bao phủ đúng phạm vi, có owner, được kiểm thử và duy trì bằng bằng chứng, tổ chức có thể giảm khả năng xảy ra sự cố và hỗ trợ quyết định về rủi ro còn lại. Hiệu quả phòng ngừa cần được xem xét cùng các lớp phát hiện, ứng phó và phục hồi để khung kiểm soát hoạt động xuyên suốt.
