# Quyền truy cập tối thiểu, khóa không xuất được và kiểm toán thao tác khóa

Khóa riêng là thành phần bí mật cho phép một chủ thể ký dữ liệu, giải mã hoặc thực hiện thao tác mật mã khác. Nếu khóa bị sao chép hoặc bị sử dụng trái phép, kẻ tấn công có thể giả mạo chủ thể, truy cập dữ liệu hoặc phá vỡ niềm tin mà chứng chỉ số đang cung cấp. Vì vậy, bảo vệ khóa riêng cần kiểm soát cả **ai được yêu cầu sử dụng khóa**, **những thao tác nào được phép**, **khóa có thể rời khỏi vùng bảo vệ hay không** và **mọi lần sử dụng có được ghi nhận, kiểm tra hay không**.

Ba nguyên tắc có quan hệ chặt chẽ:

- **Quyền truy cập tối thiểu:** mỗi người, dịch vụ hoặc thiết bị chỉ có quyền cần thiết cho nhiệm vụ được giao.
- **Khóa không xuất được (non-exportable key):** khóa riêng được giữ trong vùng lưu trữ hoặc xử lý được bảo vệ; giao diện sử dụng cho phép thực hiện thao tác được phép mà không trả khóa riêng ra ngoài.
- **Kiểm toán thao tác khóa:** ghi nhận ai hoặc thành phần nào đã yêu cầu thao tác gì, với khóa nào, khi nào, kết quả ra sao và theo chính sách nào.

Không một nguyên tắc đơn lẻ nào đủ bảo vệ khóa. Khóa không xuất được vẫn có thể bị lạm dụng thông qua một dịch vụ được cấp quyền ký quá rộng; quyền tối thiểu vẫn có thể bị vượt qua nếu tài khoản quản trị bị chiếm; nhật ký chỉ hữu ích khi được bảo vệ và có người theo dõi. Bài học này trình bày cách kết hợp ba nguyên tắc thành một mô hình kiểm soát thống nhất, áp dụng độc lập với ngôn ngữ lập trình và nền tảng.

## 1. Xác định tài sản cần bảo vệ và các thao tác được phép

Trước khi cấp quyền, cần biết khóa nào đang được quản lý, thuộc về chủ thể nào và được phép dùng vào mục đích gì. Không nên coi mọi khóa riêng là tài sản có cùng mức độ rủi ro.

Ví dụ về các loại khóa:

| Loại khóa | Mục đích thường gặp | Hậu quả nếu bị lạm dụng |
|---|---|---|
| Khóa ký chứng chỉ của CA | Ký chứng chỉ cho chủ thể khác | Có thể tạo danh tính giả trong phạm vi CA |
| Khóa ký của dịch vụ | Ký thông điệp hoặc dữ liệu giao dịch | Có thể giả mạo dịch vụ hoặc tạo dữ liệu không được phép |
| Khóa xác thực thiết bị | Chứng minh danh tính thiết bị | Có thể giả mạo thiết bị với hệ thống tin cậy |
| Khóa giải mã dữ liệu | Mở dữ liệu được bảo vệ | Có thể làm lộ dữ liệu nhạy cảm |
| Khóa thiết lập phiên hoặc bảo vệ dữ liệu | Tham gia vào quy trình mật mã của giao thức | Có thể ảnh hưởng đến tính bí mật hoặc toàn vẹn của phiên |

Với mỗi khóa, cần xác định tối thiểu:

- Chủ sở hữu nghiệp vụ và người chịu trách nhiệm kỹ thuật.
- Danh tính hoặc nhóm dịch vụ được phép yêu cầu sử dụng.
- Mục đích sử dụng và các thao tác được cho phép.
- Mức độ nhạy cảm, phạm vi ảnh hưởng và thời hạn sử dụng.
- Nơi tạo khóa, nơi lưu giữ và cơ chế bảo vệ.
- Cách cấp quyền, thu hồi quyền, xoay vòng và xử lý khi có sự cố.

Một khóa dùng để ký chứng chỉ CA có quyền lực khác hẳn khóa dùng để ký một bản ghi thông thường. Chính sách cần phản ánh mức độ ảnh hưởng này thay vì cấp cùng một quyền cho mọi khóa.

## 2. Quyền truy cập tối thiểu cho thao tác khóa

Nguyên tắc quyền tối thiểu (least privilege) yêu cầu mỗi danh tính chỉ nhận các quyền cần thiết để hoàn thành công việc trong phạm vi được phê duyệt. Với khóa riêng, việc cấp quyền cần chi tiết hơn câu hỏi “có được truy cập khóa hay không”.

Một chính sách tốt phân biệt:

1. Ai được nhìn thấy thông tin định danh và trạng thái của khóa?
2. Ai được yêu cầu ký, giải mã hoặc thực hiện thao tác mật mã cụ thể?
3. Ai được tạo khóa mới hoặc đăng ký khóa vào kho bảo vệ?
4. Ai được thay đổi chính sách, gán quyền hoặc vô hiệu hóa khóa?
5. Ai được sao lưu, khôi phục, thay thế hoặc xóa khóa?
6. Ai được xem nhật ký và phê duyệt ngoại lệ?

Các quyền này nên được cấp riêng. Một người có quyền sử dụng khóa để ký dữ liệu không mặc nhiên cần quyền xuất khóa, thay đổi chính sách hoặc xóa khóa. Người kiểm toán cần đọc được nhật ký nhưng không cần quyền thực hiện thao tác ký.

### Phân quyền theo danh tính và vai trò

Có thể dùng danh tính cá nhân, dịch vụ, thiết bị hoặc vai trò được quản lý để xác định người yêu cầu. Mỗi yêu cầu cần gắn với một danh tính có thể xác minh và một mục đích đã được cho phép.

| Vai trò hoặc danh tính | Quyền có thể được cấp | Quyền cần tách riêng |
|---|---|---|
| Dịch vụ ký giao dịch | Yêu cầu ký theo một khóa và định dạng dữ liệu được phép | Xuất khóa, tạo khóa CA, thay đổi chính sách |
| Dịch vụ xác thực thiết bị | Thực hiện thao tác chứng minh quyền kiểm soát khóa | Giải mã dữ liệu không liên quan hoặc ký thay dịch vụ khác |
| Người quản trị kho khóa | Quản lý vòng đời, cấu hình và trạng thái theo phê duyệt | Tự phê duyệt và tự thực hiện thao tác nhạy cảm |
| Người phê duyệt | Chấp thuận yêu cầu đặc quyền hoặc khôi phục | Trực tiếp lấy khóa riêng |
| Kiểm toán viên | Đọc nhật ký, đối chiếu và lập báo cáo | Sử dụng khóa hoặc sửa/xóa nhật ký |

Một dịch vụ không nên dùng chung một danh tính với nhiều ứng dụng không liên quan. Nếu nhiều hệ thống cùng dùng một tài khoản hoặc một khóa, rất khó xác định thành phần nào đã thực hiện thao tác và khó thu hồi quyền cho riêng một thành phần khi có sự cố.

### Phân quyền theo thao tác và ngữ cảnh

Quyền sử dụng khóa nên được giới hạn theo nhiều chiều:

- **Thao tác:** chỉ ký, chỉ giải mã hoặc chỉ thực hiện một chức năng đã xác định.
- **Đối tượng:** chỉ xử lý dữ liệu thuộc một dịch vụ, nhóm thiết bị hoặc phạm vi nghiệp vụ.
- **Mục đích:** chỉ dùng cho xác thực, ký giao dịch hoặc mục đích đã ghi trong hồ sơ khóa.
- **Thời gian:** quyền tạm thời có thời hạn, tự hết hiệu lực sau nhiệm vụ.
- **Ngữ cảnh:** yêu cầu đến từ danh tính, môi trường và quy trình được phê duyệt.
- **Giới hạn sử dụng:** số lần, tốc độ hoặc hạn mức thao tác nếu phù hợp với rủi ro.

Ví dụ, một dịch vụ thanh toán chỉ được yêu cầu ký dữ liệu giao dịch theo định dạng đã quy định bằng khóa của chính dịch vụ đó. Nó không cần quyền ký chứng chỉ, giải mã kho dữ liệu hoặc sử dụng khóa của dịch vụ khác.

## 3. Khóa không xuất được là gì?

Khóa không xuất được là khóa riêng được tạo hoặc nhập vào một vùng bảo vệ và được cấu hình để không thể lấy giá trị khóa riêng ra ngoài qua các giao diện thông thường. Bên sử dụng gửi yêu cầu thao tác tới vùng bảo vệ; vùng đó thực hiện phép toán bên trong và trả về kết quả, chẳng hạn chữ ký số.

~~~text
Ứng dụng hoặc dịch vụ
          |
          | yêu cầu thao tác + dữ liệu
          v
  Giao diện sử dụng khóa
          |
          v
  Vùng bảo vệ khóa
  +---------------------+
  | Khóa riêng           |
  | không xuất được      |
  |                     |
  | Thực hiện phép toán  |
  +---------------------+
          |
          | chỉ trả kết quả
          v
Ứng dụng hoặc dịch vụ
~~~

Điểm cốt lõi là bên gọi có thể sử dụng chức năng mật mã mà không cần đọc hoặc sao chép khóa riêng. Ví dụ, ứng dụng gửi dữ liệu cần ký và nhận chữ ký; giá trị khóa riêng vẫn ở trong vùng bảo vệ.

### Không xuất được không có nghĩa là không thể sử dụng

Một khóa không xuất được vẫn có thể được dùng để thực hiện những thao tác mà chính sách cho phép. Đây là đặc điểm cần thiết: hệ thống cần sử dụng khóa nhưng không muốn để khóa bị sao chép.

Do đó, cần phân biệt:

- **Xuất khóa:** lấy giá trị khóa riêng ra khỏi vùng bảo vệ để lưu hoặc sử dụng ở nơi khác.
- **Sử dụng khóa:** yêu cầu vùng bảo vệ thực hiện một phép toán bằng khóa và trả về kết quả.
- **Quản lý khóa:** tạo, gán thuộc tính, thay đổi trạng thái, thu hồi hoặc xóa khóa theo quyền được cấp.

Một khóa có thể không xuất được nhưng vẫn bị lạm dụng nếu kẻ tấn công kiểm soát được ứng dụng hoặc danh tính được phép gọi thao tác ký. Vì vậy, bảo vệ khả năng sử dụng quan trọng không kém bảo vệ khả năng xuất.

## 4. Những môi trường có thể bảo vệ khóa

Khóa riêng có thể được bảo vệ bằng nhiều cơ chế, tùy mức độ nhạy cảm, yêu cầu hiệu năng và khả năng vận hành:

| Cơ chế | Cách bảo vệ | Điểm cần đánh giá |
|---|---|---|
| Thiết bị bảo vệ khóa chuyên dụng (HSM) | Tạo, lưu và thực hiện thao tác khóa trong thiết bị được thiết kế để bảo vệ khóa | Chứng nhận, cấu hình, kiểm soát vật lý, quản trị và khôi phục |
| Phần cứng bảo vệ trên thiết bị | Giữ khóa trong phần cứng gắn với thiết bị hoặc nền tảng | Mô hình tin cậy, khả năng chống trích xuất và hỗ trợ vòng đời |
| Môi trường thực thi được bảo vệ | Hạn chế truy cập tới dữ liệu và thao tác bên trong một vùng thực thi riêng | Ranh giới bảo vệ, cập nhật, cấu hình và mô hình đe dọa |
| Kho khóa được mã hóa | Mã hóa khóa khi lưu và kiểm soát việc mở khóa | Nơi giữ khóa bảo vệ, phân quyền, sao lưu và khả năng chống sao chép |

Không phải cơ chế nào cũng cung cấp cùng mức bảo đảm. Việc một hệ thống tuyên bố hỗ trợ “non-exportable” không tự động chứng minh khóa chống được mọi hình thức tấn công. Cần đánh giá tài liệu, chứng nhận, cách triển khai và mô hình đe dọa cụ thể.

### Tạo khóa bên trong vùng bảo vệ

Khi có thể, tạo khóa ngay bên trong vùng bảo vệ giúp tránh phải chuyển khóa riêng qua một môi trường khác. Vùng bảo vệ trả về khóa công khai hoặc thông tin định danh khóa để dùng trong yêu cầu chứng chỉ. Khóa riêng vẫn ở bên trong và được gọi thông qua giao diện được kiểm soát.

Nếu phải nhập khóa đã tồn tại, cần xem xét:

- Khóa được tạo ở đâu và ai có thể truy cập trong quá trình tạo?
- Khóa được bảo vệ thế nào trong quá trình vận chuyển?
- Có cơ chế nhập khóa an toàn và kiểm tra tính toàn vẹn không?
- Có thể đánh dấu khóa không xuất được ngay khi nhập không?
- Có bằng chứng kiểm toán về nguồn gốc và người thực hiện không?

Một khóa chỉ được đánh dấu không xuất được sau khi đã từng tồn tại dưới dạng bản rõ trên một hệ thống không được bảo vệ thì rủi ro sao chép trước đó vẫn còn. Cần kiểm soát toàn bộ hành trình của khóa, không chỉ trạng thái cuối cùng trong kho.

## 5. Hạn chế lạm dụng khóa không xuất được

Giữ khóa bên trong vùng bảo vệ ngăn việc lấy khóa theo cách thông thường, nhưng không tự ngăn người có quyền gửi yêu cầu sử dụng khóa. Một ứng dụng bị xâm phạm có thể gửi nhiều yêu cầu ký hợp lệ về mặt kỹ thuật nhưng trái với mục đích nghiệp vụ.

Các biện pháp hạn chế:

- Chỉ cho phép danh tính đã xác thực gọi thao tác trên khóa.
- Gắn khóa với mục đích và loại thao tác cụ thể.
- Kiểm tra dữ liệu hoặc ngữ cảnh trước khi cho phép ký, nếu quy trình có thể xác định chính sách đó.
- Giới hạn số lần sử dụng hoặc tốc độ theo mức rủi ro.
- Yêu cầu phê duyệt bổ sung cho thao tác có tác động lớn.
- Tách khóa theo dịch vụ và phạm vi nghiệp vụ để hạn chế ảnh hưởng.
- Có khả năng vô hiệu hóa khóa hoặc danh tính khi phát hiện hành vi bất thường.

Không nên chỉ dựa vào tên khóa hoặc nhãn “không xuất được” để quyết định quyền sử dụng. Quyền cần được thực thi tại nơi có thể kiểm soát yêu cầu và được kiểm tra độc lập.

## 6. Kiểm toán thao tác khóa là gì?

Kiểm toán thao tác khóa (key operation auditing) là việc ghi lại các sự kiện liên quan đến tạo, sử dụng, thay đổi trạng thái, phân quyền, sao lưu, khôi phục và xóa khóa. Mục tiêu là có thể trả lời:

- Ai hoặc thành phần nào đã yêu cầu thao tác?
- Thao tác được yêu cầu là gì?
- Khóa nào đã được sử dụng?
- Yêu cầu được gửi vào thời điểm nào và từ ngữ cảnh nào?
- Yêu cầu được chấp nhận hay từ chối?
- Chính sách hoặc phê duyệt nào cho phép thao tác?
- Có thay đổi cấu hình hoặc quyền nào trước đó không?

Nhật ký là bằng chứng để điều tra sự cố, phát hiện hành vi bất thường và chứng minh tổ chức đã thực hiện các kiểm soát. Nếu không có nhật ký đáng tin cậy, việc xác định khóa nào bị lạm dụng và phạm vi ảnh hưởng sẽ khó khăn hơn.

### Sự kiện nên được ghi nhận

| Nhóm sự kiện | Ví dụ thông tin cần ghi |
|---|---|
| Tạo khóa | Định danh khóa, chủ thể yêu cầu, loại khóa, mục đích, vùng lưu trữ và kết quả |
| Đăng ký hoặc gán quyền | Danh tính được cấp quyền, thao tác được phép, người phê duyệt và thời hạn |
| Sử dụng khóa | Danh tính gọi, định danh khóa, loại thao tác, thời gian, kết quả và mã tham chiếu yêu cầu |
| Từ chối thao tác | Danh tính gọi, lý do từ chối, chính sách không đáp ứng và ngữ cảnh |
| Thay đổi chính sách | Giá trị trước/sau, người yêu cầu, người phê duyệt và thời điểm |
| Xoay vòng hoặc thay khóa | Khóa cũ/mới theo định danh, lý do, trạng thái chuyển đổi và người chịu trách nhiệm |
| Thu hồi hoặc xóa | Khóa bị tác động, lý do, người thực hiện, phê duyệt và kết quả |
| Sao lưu/khôi phục | Bản sao liên quan, vị trí kiểm soát, người tham gia và kết quả kiểm tra |

Nhật ký không được chứa giá trị khóa riêng, bí mật xác thực hoặc dữ liệu nhạy cảm không cần thiết. Nếu cần liên kết một sự kiện với khóa, hãy dùng định danh khóa, fingerprint hoặc mã tham chiếu phù hợp thay vì ghi nội dung bí mật.

## 7. Bảo vệ tính toàn vẹn và khả năng kiểm tra của nhật ký

Nhật ký có thể bị xóa, sửa hoặc làm giả nếu người vận hành khóa cũng có quyền quản trị nơi lưu nhật ký. Vì vậy, nên tách quyền sử dụng khóa khỏi quyền quản trị và xóa nhật ký.

Một hệ thống kiểm toán đáng tin cần:

- Ghi sự kiện ở nơi độc lập với thành phần thực hiện thao tác khóa.
- Hạn chế quyền sửa hoặc xóa log; ưu tiên lưu trữ chỉ ghi thêm hoặc có cơ chế chống sửa đổi.
- Đồng bộ thời gian từ nguồn được quản lý để đối chiếu sự kiện.
- Gắn định danh yêu cầu hoặc mã tương quan để nối các bước của một giao dịch.
- Ghi nhận cả thao tác thành công lẫn bị từ chối.
- Bảo vệ việc truyền và lưu log khỏi đọc trái phép hoặc sửa đổi.
- Có chính sách lưu giữ, sao lưu và hủy dữ liệu phù hợp.
- Cảnh báo khi log ngừng được gửi, thiếu sự kiện hoặc có thay đổi cấu hình bất thường.

~~~text
Người dùng / dịch vụ
        |
        | yêu cầu thao tác
        v
  Bộ phận kiểm tra quyền
        |
        v
  Vùng bảo vệ khóa
        |
        +------ kết quả thao tác ------> Dịch vụ gọi
        |
        +------ sự kiện kiểm toán -----> Kho log độc lập
                                           |
                                           v
                                    Giám sát và cảnh báo
                                           |
                                           v
                                      Kiểm toán
~~~

Với thao tác có rủi ro cao, tổ chức cần quyết định hành vi khi không ghi được nhật ký. Một chính sách có thể từ chối thao tác nếu không thể ghi nhận bằng chứng kiểm toán (fail closed). Với một số thao tác ít rủi ro, tổ chức có thể cho phép hoạt động tạm thời nhưng phải cảnh báo và lưu dấu vết thay thế. Quyết định cần được ghi rõ trong chính sách; không nên để mỗi ứng dụng tự chọn cách xử lý.

## 8. Kết hợp quyền tối thiểu, khóa không xuất được và kiểm toán

Ba nguyên tắc bổ sung cho nhau:

| Nguyên tắc | Ngăn chặn hoặc hỗ trợ điều gì? | Giới hạn |
|---|---|---|
| Quyền tối thiểu | Giảm số người và dịch vụ có thể yêu cầu thao tác nhạy cảm | Tài khoản được cấp quyền vẫn có thể bị chiếm |
| Khóa không xuất được | Hạn chế khả năng sao chép khóa riêng ra khỏi vùng bảo vệ | Không ngăn lạm dụng thao tác qua giao diện hợp lệ |
| Kiểm toán thao tác khóa | Tạo bằng chứng, hỗ trợ phát hiện và điều tra | Không tự ngăn thao tác trái phép nếu không có kiểm soát trước hoặc cảnh báo |

Một thiết kế nên có cả ba lớp:

1. **Trước thao tác:** xác thực danh tính, kiểm tra quyền, mục đích, ngữ cảnh và yêu cầu phê duyệt.
2. **Trong thao tác:** vùng bảo vệ giữ khóa riêng và chỉ thực hiện chức năng được cho phép.
3. **Sau thao tác:** ghi nhận kết quả vào nhật ký độc lập, theo dõi hành vi và cảnh báo sai lệch.

Nếu một lớp thất bại, hai lớp còn lại vẫn có thể giảm thiểu hoặc giúp phát hiện tác động. Tuy nhiên, không nên coi đây là lý do để bỏ qua một lớp kiểm soát.

## 9. Ví dụ: dịch vụ chỉ được ký bằng khóa của chính nó

Một tổ chức có dịch vụ phát hành chứng từ điện tử. Mỗi dịch vụ được cấp một khóa ký riêng, lưu trong vùng bảo vệ khóa. Dịch vụ cần ký chứng từ nhưng không cần đọc khóa riêng.

Quy trình có thể được thiết kế:

1. Dịch vụ xác thực bằng danh tính riêng đã được tổ chức quản lý.
2. Bộ phận kiểm tra quyền xác định dịch vụ chỉ được dùng khóa gắn với danh tính đó.
3. Chính sách xác nhận thao tác ký được phép cho mục đích phát hành chứng từ và dữ liệu đáp ứng định dạng.
4. Vùng bảo vệ thực hiện thao tác ký mà không xuất khóa riêng.
5. Chữ ký được trả về cho dịch vụ; giá trị khóa riêng không rời vùng bảo vệ.
6. Hệ thống ghi nhận danh tính dịch vụ, định danh khóa, thời điểm, mã giao dịch, kết quả và chính sách áp dụng.
7. Hệ thống giám sát số lượng và tần suất ký; nếu tăng đột biến hoặc xuất hiện yêu cầu ngoài phạm vi, nó cảnh báo hoặc tạm khóa quyền theo chính sách.

Nếu dịch vụ bị xâm phạm, kẻ tấn công có thể cố gửi yêu cầu ký bằng danh tính dịch vụ. Khóa không xuất được vẫn bảo vệ khả năng sao chép khóa, nhưng quyền giới hạn theo nghiệp vụ, hạn mức sử dụng và giám sát bất thường giúp giảm khả năng lạm dụng. Tổ chức có thể thu hồi quyền của dịch vụ, vô hiệu hóa khóa hoặc chuyển sang khóa mới theo quy trình sự cố.

## 10. Xoay vòng, thu hồi và vô hiệu hóa quyền sử dụng

Quyền truy cập và khóa cần được xem xét trong suốt vòng đời. Một nhân viên rời tổ chức, một dịch vụ ngừng hoạt động hoặc một thành phần bị xâm phạm đều có thể khiến quyền cũ không còn phù hợp.

Các hoạt động cần có quy trình:

- **Cấp quyền:** ghi rõ danh tính, khóa, thao tác, mục đích, người phê duyệt và thời hạn.
- **Rà soát quyền:** kiểm tra định kỳ quyền còn cần thiết hay không; loại bỏ quyền không sử dụng.
- **Thu hồi quyền:** vô hiệu hóa danh tính, thông tin xác thực hoặc quyền gọi thao tác khi không còn nhu cầu hoặc có sự cố.
- **Xoay vòng khóa:** tạo khóa mới, phát hành chứng chỉ mới nếu cần, chuyển đổi dịch vụ và xác minh hoạt động trước khi loại bỏ khóa cũ.
- **Thu hồi chứng chỉ:** thông báo trạng thái thu hồi tới các bên xác thực theo chính sách.
- **Xóa khóa:** chỉ xóa khi đã xác định không còn nhu cầu hợp lệ, đáp ứng yêu cầu lưu giữ và có phê duyệt phù hợp.

Xóa khóa có thể không thể đảo ngược. Với khóa giải mã dữ liệu đã lưu, xóa khóa có thể khiến dữ liệu không thể khôi phục. Vì vậy, phải phân biệt xóa khóa dùng để ký với xóa khóa cần thiết để giải mã dữ liệu lưu trữ, đồng thời cân nhắc yêu cầu lưu giữ và khôi phục trước khi thực hiện.

## 11. Xử lý khi phát hiện thao tác khóa bất thường

Một số dấu hiệu cần được xem xét:

- Một danh tính sử dụng khóa ngoài giờ hoặc từ ngữ cảnh không thường gặp.
- Tần suất ký hoặc giải mã tăng đột biến.
- Một dịch vụ yêu cầu dùng khóa không thuộc phạm vi được cấp.
- Nhiều yêu cầu bị từ chối liên tiếp do sai chính sách.
- Có thay đổi bất thường đối với quyền, hồ sơ khóa hoặc cấu hình vùng bảo vệ.
- Nhật ký bị gián đoạn, mất chuỗi sự kiện hoặc có dấu hiệu bị sửa.
- Có yêu cầu sao lưu, khôi phục hoặc xuất khóa ngoài kế hoạch.

Khi phát hiện dấu hiệu:

1. Bảo toàn nhật ký và bằng chứng liên quan.
2. Xác định khóa, danh tính và hệ thống có thể bị ảnh hưởng.
3. Tạm dừng hoặc giới hạn quyền của danh tính nghi ngờ theo quy trình.
4. Đánh giá xem khóa có thể đã bị sử dụng trái phép hoặc bị lộ hay không.
5. Nếu cần, vô hiệu hóa khóa, thu hồi chứng chỉ và tạo khóa thay thế.
6. Rà soát dữ liệu hoặc giao dịch đã được ký/giải mã trong khoảng thời gian liên quan.
7. Khôi phục dịch vụ theo quy trình được phê duyệt và ghi nhận kết quả.
8. Cập nhật chính sách, quyền và cảnh báo để tránh tái diễn.

Không nên xóa log hoặc xóa khóa ngay khi phát hiện sự cố trước khi bảo toàn bằng chứng và đánh giá ảnh hưởng. Việc cô lập cần nhanh, nhưng vẫn phải tuân theo quy trình phản ứng đã chuẩn bị.

## 12. Các anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách khắc phục |
|---|---|---|
| Dùng một khóa chung cho nhiều dịch vụ | Khó quy trách nhiệm và thu hồi riêng lẻ | Tách khóa theo danh tính và phạm vi |
| Cấp quyền quản trị toàn bộ kho khóa cho ứng dụng | Ứng dụng có thể thay đổi hoặc lạm dụng nhiều khóa | Chỉ cấp quyền gọi thao tác cần thiết |
| Cho rằng khóa không xuất được là hoàn toàn an toàn | Kẻ tấn công vẫn có thể gọi giao diện sử dụng khóa | Kiểm tra danh tính, mục đích, hạn mức và ngữ cảnh |
| Ghi khóa riêng hoặc bí mật vào log | Nhật ký trở thành nơi rò rỉ khóa | Chỉ ghi định danh khóa và metadata cần thiết |
| Cho người sử dụng khóa sửa hoặc xóa log | Có thể che giấu hành vi trái phép | Tách quyền và lưu log độc lập |
| Chỉ ghi thao tác thành công | Không phát hiện được hành vi thử quyền hoặc yêu cầu bị từ chối | Ghi cả thành công, thất bại và thay đổi chính sách |
| Không rà soát quyền sau khi nhân sự/dịch vụ thay đổi | Quyền cũ tiếp tục tồn tại | Rà soát định kỳ và thu hồi theo sự kiện |
| Cho phép quyền không thời hạn | Tăng nguy cơ quyền bị bỏ quên hoặc lạm dụng | Dùng thời hạn và quy trình gia hạn quyền |
| Coi việc tạo khóa trong HSM là đủ | Cấu hình hoặc tài khoản gọi khóa vẫn có thể bị lạm dụng | Kết hợp quyền tối thiểu, kiểm soát nhiều người và kiểm toán |
| Không kiểm thử khôi phục hoặc thay khóa | Sự cố có thể gây mất khả năng sử dụng dữ liệu hoặc dịch vụ | Diễn tập khôi phục và xoay vòng theo kế hoạch |

## 13. Checklist đánh giá kiểm soát khóa riêng

- [ ] Mỗi khóa có chủ sở hữu, mục đích và mức độ nhạy cảm rõ ràng.
- [ ] Danh tính người và dịch vụ được xác thực trước khi yêu cầu thao tác khóa.
- [ ] Quyền được giới hạn theo khóa, thao tác, mục đích, phạm vi và thời gian.
- [ ] Quyền sử dụng khóa được tách khỏi quyền xuất, xóa, khôi phục và thay đổi chính sách.
- [ ] Khóa được tạo hoặc nhập vào vùng bảo vệ theo quy trình có kiểm soát.
- [ ] Trạng thái không xuất được được xác minh theo khả năng thực tế của cơ chế bảo vệ.
- [ ] Ứng dụng chỉ nhận kết quả thao tác, không nhận giá trị khóa riêng.
- [ ] Có giới hạn sử dụng và cơ chế phát hiện hành vi bất thường.
- [ ] Thao tác nhạy cảm có phê duyệt hoặc kiểm soát nhiều người phù hợp.
- [ ] Nhật ký ghi nhận cả thao tác thành công, thất bại và thay đổi quyền.
- [ ] Nhật ký không chứa khóa riêng hoặc bí mật xác thực.
- [ ] Quyền sửa/xóa nhật ký được tách khỏi người sử dụng khóa.
- [ ] Nhật ký được bảo vệ, lưu giữ và giám sát độc lập.
- [ ] Có quy trình rà soát quyền, xoay vòng, thu hồi và xóa khóa.
- [ ] Có kế hoạch phản ứng khi khóa bị lạm dụng, bị lộ hoặc nhật ký bị gián đoạn.

## 14. Nguyên tắc cần nhớ

Quyền truy cập tối thiểu giới hạn ai có thể yêu cầu sử dụng khóa và được phép làm gì. Khóa không xuất được hạn chế việc sao chép giá trị khóa riêng ra khỏi vùng bảo vệ. Kiểm toán thao tác khóa cung cấp bằng chứng để phát hiện, điều tra và cải thiện kiểm soát. Ba nguyên tắc cần được triển khai cùng nhau, gắn với danh tính, mục đích sử dụng và vòng đời của từng khóa.

Một hệ thống bảo vệ khóa tốt không chỉ giữ bí mật giá trị khóa. Nó còn kiểm soát cách khóa được sử dụng, chứng minh được ai đã sử dụng và có khả năng thu hồi quyền nhanh chóng khi danh tính, thiết bị hoặc mục đích sử dụng không còn đáng tin cậy.
