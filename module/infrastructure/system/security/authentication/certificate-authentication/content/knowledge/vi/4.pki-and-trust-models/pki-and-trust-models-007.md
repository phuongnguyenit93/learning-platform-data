# Tách biệt nhiệm vụ CA và bảo vệ CA gốc ngoại tuyến

Trong hạ tầng khóa công khai (PKI), CA gốc là điểm bắt đầu của một hoặc nhiều đường dẫn tin cậy. Nếu khóa riêng của CA gốc bị chiếm đoạt, kẻ tấn công có thể tạo ra chứng chỉ CA trung gian giả mạo và từ đó phát hành chứng chỉ cho danh tính mà tổ chức không kiểm soát. Vì vậy, một thiết kế PKI an toàn thường hạn chế tối đa việc sử dụng khóa gốc, giữ CA gốc ngoại tuyến và giao hoạt động cấp chứng chỉ hằng ngày cho các CA trung gian.

Bảo vệ CA gốc không chỉ là tắt kết nối mạng. Tổ chức còn cần phân chia trách nhiệm, kiểm soát nhiều người khi sử dụng khóa, bảo vệ thiết bị và bản sao lưu, ghi lại các buổi vận hành quan trọng, đồng thời có kế hoạch khôi phục và thay khóa. Những biện pháp này làm giảm khả năng một cá nhân, một tài khoản hoặc một sự cố hệ thống có thể tự ý sử dụng quyền lực của CA gốc.

## 1. Vì sao phải bảo vệ CA gốc đặc biệt nghiêm ngặt?

CA gốc là trust anchor của PKI. Các bên xác thực được cấu hình tin cậy khóa công khai của CA gốc, trực tiếp hoặc thông qua kho tin cậy do tổ chức quản lý. CA gốc thường ký chứng chỉ cho một số CA trung gian; các CA trung gian tiếp tục phát hành chứng chỉ cho máy chủ, người dùng, thiết bị hoặc dịch vụ.

~~~text
Kho tin cậy của các bên xác thực
             |
             v
          Root CA
      (khóa riêng bảo vệ
       ngoại tuyến)
             |
             | ký chứng chỉ CA
             v
     Intermediate CA
       (hoạt động có
        kiểm soát)
             |
             | phát hành
             v
 Chứng chỉ người dùng,
 máy chủ và thiết bị
~~~

Khóa riêng của CA gốc có quyền lực lớn vì chữ ký của nó có thể thiết lập một CA trung gian mới trong đường dẫn tin cậy. Nếu khóa này bị lộ, hậu quả có thể lan tới nhiều hệ thống, thiết bị và danh tính đang tin cậy root CA đó.

Một số rủi ro khi CA gốc được vận hành thường xuyên trên hệ thống trực tuyến:

- Dịch vụ mạng bị khai thác có thể tạo cơ hội truy cập đến khóa hoặc chức năng ký.
- Tài khoản quản trị bị đánh cắp có thể bị dùng để yêu cầu cấp chứng chỉ trái phép.
- Phần mềm độc hại hoặc lỗi cấu hình có thể tác động đến máy chủ CA.
- Một người có quá nhiều quyền có thể tự tạo, phê duyệt và phát hành chứng chỉ mà không có kiểm soát độc lập.
- Hoạt động cấp phát với tần suất cao làm tăng số lần khóa gốc phải được đưa vào sử dụng.

Giảm tần suất sử dụng khóa gốc và tách nó khỏi hệ thống trực tuyến giúp thu hẹp bề mặt tấn công. Đây là lý do mô hình root CA ngoại tuyến và CA trung gian trực tuyến được sử dụng rộng rãi.

## 2. CA gốc ngoại tuyến nghĩa là gì?

CA gốc ngoại tuyến là CA mà khóa riêng và môi trường thực hiện thao tác ký được giữ tách khỏi các mạng hoạt động thường xuyên. Thiết bị chứa khóa gốc chỉ được đưa vào sử dụng trong những buổi vận hành được lên kế hoạch, có người được ủy quyền và có quy trình kiểm soát.

“Ngoại tuyến” không có nghĩa là chứng chỉ gốc không được phân phối hoặc không ai có thể đọc nó. Chứng chỉ gốc chứa khóa công khai và có thể được phân phối tới các bên xác thực qua kênh quản trị tin cậy. Điều cần cách ly là **khóa riêng của CA gốc và khả năng sử dụng khóa đó**.

Một CA gốc ngoại tuyến thường được dùng để:

- Khởi tạo và ký chứng chỉ cho các CA trung gian.
- Ký lại hoặc thay thế chứng chỉ CA trung gian khi cần.
- Thực hiện các hoạt động quản trị PKI cấp cao như thay khóa hoặc thay đổi cấu trúc phân cấp.
- Phát hành thông tin thu hồi liên quan đến chứng chỉ do CA gốc quản lý, theo chính sách và lịch vận hành.

CA gốc thường không phát hành trực tiếp chứng chỉ máy chủ, người dùng hay thiết bị trong hoạt động hằng ngày. Các yêu cầu đó được xử lý bởi CA trung gian phù hợp với phạm vi, chính sách và mục đích đã được ủy quyền.

### Phân biệt ba thành phần

| Thành phần | Vai trò | Mức độ kết nối thường gặp |
|---|---|---|
| Root CA | Trust anchor; ký và quản lý các CA cấp dưới | Ngoại tuyến, chỉ hoạt động trong các buổi được kiểm soát |
| Intermediate/Issuing CA | Phát hành, gia hạn và thu hồi chứng chỉ cuối | Có thể trực tuyến trong môi trường được bảo vệ |
| Registration Authority (RA) hoặc bộ phận xác minh | Tiếp nhận và xác minh danh tính, quyền yêu cầu cấp chứng chỉ | Kết nối với quy trình cấp phát nhưng không cần nắm khóa riêng CA gốc |

CA trung gian vẫn là thành phần quan trọng và cần được bảo vệ nghiêm ngặt. Ngoại tuyến hóa CA gốc không làm cho CA trung gian trở thành vô hại; nếu khóa riêng CA trung gian bị chiếm đoạt, kẻ tấn công có thể phát hành chứng chỉ giả trong phạm vi quyền mà CA đó được cấp.

## 3. Tách biệt nhiệm vụ trong vận hành PKI

Tách biệt nhiệm vụ (separation of duties) là nguyên tắc phân chia các quyền nhạy cảm cho nhiều vai trò độc lập. Một cá nhân không nên tự mình kiểm soát toàn bộ quy trình từ tạo yêu cầu, xác minh, phê duyệt, sử dụng khóa đến kiểm tra kết quả.

Ví dụ về các vai trò:

| Vai trò | Trách nhiệm chính | Quyền nên giới hạn |
|---|---|---|
| Chủ sở hữu PKI | Phê duyệt chính sách, phạm vi và mức rủi ro | Không mặc nhiên có quyền thao tác khóa |
| Người vận hành CA | Thực hiện quy trình CA theo phê duyệt | Không tự phê duyệt yêu cầu do mình tạo |
| Người quản lý khóa hoặc cán bộ bảo mật | Kiểm soát quyền truy cập thiết bị bảo vệ khóa và vật liệu khôi phục | Không tự thay đổi chính sách cấp chứng chỉ |
| Người xác minh/RA | Kiểm tra danh tính và căn cứ yêu cầu | Không tự ký chứng chỉ nếu không được giao vai trò đó |
| Người phê duyệt | Chấp thuận các thao tác có tác động lớn | Không tự thực hiện và tự xác nhận cùng một thao tác |
| Kiểm toán viên | Đối chiếu hồ sơ, nhật ký và bằng chứng thực hiện | Chỉ đọc dữ liệu kiểm toán, không có quyền ký |

Tùy quy mô tổ chức, một người có thể đảm nhiệm nhiều vai trò vận hành thông thường. Tuy nhiên, các thao tác có rủi ro cao như mở thiết bị CA gốc, kích hoạt khóa, khôi phục khóa, thay đổi chính sách hoặc ký chứng chỉ CA trung gian cần có sự kiểm soát độc lập.

### Nguyên tắc hai người và kiểm soát nhiều người

Nguyên tắc hai người (two-person control) yêu cầu ít nhất hai người được ủy quyền cùng tham gia hoặc giám sát một thao tác quan trọng. Một mô hình mạnh hơn là kiểm soát theo ngưỡng M-of-N:

- N người được chỉ định giữ các phần quyền hoặc thông tin kích hoạt riêng biệt.
- Cần ít nhất M người trong số đó cùng tham gia để thực hiện thao tác.
- Không một người nào có đủ thông tin hoặc quyền hạn để tự mình kích hoạt toàn bộ khóa.

Ví dụ, tổ chức có thể chỉ định năm người giữ các phần kích hoạt riêng biệt và yêu cầu ba người cùng có mặt để mở khóa CA gốc. Con số M và N phải được xác định dựa trên mức rủi ro, khả năng sẵn sàng của nhân sự và yêu cầu khôi phục.

Kiểm soát nhiều người có thể được thực hiện bằng cơ chế quorum của thiết bị bảo vệ khóa, chia sẻ bí mật theo ngưỡng, hoặc quy trình vật lý với các phần kiểm soát độc lập. Không nên chỉ yêu cầu hai người cùng nhìn vào màn hình nếu một tài khoản vẫn có thể tự thực hiện toàn bộ thao tác.

## 4. Tách quyền phê duyệt khỏi quyền sử dụng khóa

Một quy trình cấp chứng chỉ CA trung gian có thể tách thành các bước:

1. Đơn vị yêu cầu xác định nhu cầu, phạm vi và thời hạn của CA trung gian.
2. RA hoặc bộ phận xác minh kiểm tra danh tính, mục đích và quyền của đơn vị yêu cầu.
3. Người có thẩm quyền phê duyệt việc tạo CA trung gian và các ràng buộc của chứng chỉ.
4. Người vận hành CA gốc kiểm tra yêu cầu đã được phê duyệt, xác minh dữ liệu khóa công khai và thực hiện ký theo buổi vận hành được lập kế hoạch.
5. Một người kiểm tra độc lập xác minh chứng chỉ kết quả, các extension, thời hạn, chuỗi và hồ sơ bàn giao.
6. Chứng chỉ CA trung gian được phân phối qua kênh đã phê duyệt; khóa riêng của CA gốc được đưa trở lại trạng thái lưu trữ an toàn.

Quy trình này tạo ra nhiều điểm kiểm soát. Người yêu cầu không tự cấp quyền cho mình; người vận hành không tự phê duyệt nhu cầu; người kiểm tra có thể phát hiện sai sót trước khi chứng chỉ được đưa vào sử dụng.

Việc phân tách cần được thể hiện trong quyền hệ thống và quy trình thực tế. Nếu cùng một tài khoản quản trị có thể sửa hồ sơ phê duyệt, thay đổi chính sách và kích hoạt khóa, việc phân vai trên giấy tờ không tạo ra kiểm soát thực chất.

## 5. Tổ chức một buổi vận hành CA gốc

Vì CA gốc ngoại tuyến chỉ được sử dụng theo những đợt có kế hoạch, mỗi lần vận hành nên được coi là một buổi nghiệp vụ có kiểm soát (key ceremony). Buổi vận hành phải có mục tiêu cụ thể, người tham gia được phê duyệt, thiết bị được kiểm kê và bằng chứng ghi nhận.

### Trước buổi vận hành

- Lập yêu cầu nêu rõ mục đích, chứng chỉ hoặc thao tác cần thực hiện.
- Phê duyệt yêu cầu theo chính sách và xác định người tham gia.
- Kiểm tra danh tính, vai trò và quyền của từng người.
- Chuẩn bị môi trường ngoại tuyến, thiết bị, vật liệu xác thực và phương tiện lưu trữ được phép.
- Kiểm tra tình trạng vật lý, niêm phong và hồ sơ bàn giao của thiết bị.
- Xác nhận thời gian hệ thống, chính sách thuật toán, mẫu chứng chỉ và các tham số cần dùng.
- Chuẩn bị biểu mẫu ghi nhận và kế hoạch xử lý nếu buổi vận hành phải dừng.

### Trong buổi vận hành

- Ghi nhận người tham gia và xác minh đủ số người theo quy tắc kiểm soát.
- Kiểm tra thiết bị và môi trường trước khi sử dụng.
- Chỉ kết nối các phương tiện cần thiết cho thao tác đã phê duyệt.
- Thực hiện thao tác tạo khóa hoặc ký trong phạm vi yêu cầu.
- Không sao chép khóa riêng ra phương tiện không được phép.
- Ghi nhận dấu vết thao tác, dữ liệu đầu vào, kết quả và người thực hiện.
- Kiểm tra độc lập chứng chỉ hoặc kết quả vừa tạo trước khi kết thúc.

### Sau buổi vận hành

- Đưa thiết bị CA về trạng thái ngoại tuyến và lưu trữ an toàn.
- Thu hồi hoặc kiểm kê các phương tiện tạm thời, bản xuất và tài liệu sử dụng trong buổi.
- Niêm phong lại thiết bị hoặc vật liệu theo quy trình.
- Đối chiếu kết quả với yêu cầu đã phê duyệt.
- Hoàn tất biên bản, lưu log và ghi nhận mọi sai lệch.
- Phân phối chứng chỉ công khai qua kênh được phê duyệt; không phân phối khóa riêng CA gốc.

Một buổi vận hành phải dừng nếu thiếu người kiểm soát, niêm phong không khớp, thiết bị có dấu hiệu bị can thiệp, dữ liệu yêu cầu không đúng hoặc có thao tác ngoài phạm vi phê duyệt. Không nên bỏ qua điều kiện kiểm soát chỉ để hoàn thành công việc theo lịch.

## 6. Bảo vệ khóa riêng của CA gốc

Khóa riêng của CA gốc cần được bảo vệ cả khi đang sử dụng lẫn khi không sử dụng. Các biện pháp nên được lựa chọn theo mức độ nhạy cảm của PKI và khả năng vận hành của tổ chức.

### Thiết bị bảo vệ khóa

Khóa có thể được tạo và lưu bên trong thiết bị bảo vệ khóa chuyên dụng như HSM. Thiết bị phù hợp có thể giới hạn việc xuất khóa riêng, yêu cầu nhiều người phê duyệt thao tác và ghi lại hoạt động sử dụng. Việc sử dụng HSM không tự động bảo đảm an toàn: cấu hình, quản trị, firmware, kiểm soát vật lý, tài khoản và quy trình khôi phục vẫn cần được bảo vệ.

Nếu không dùng HSM, tổ chức cần đánh giá cẩn thận nơi tạo và lưu khóa, cách mã hóa vật liệu khóa, quyền truy cập, khả năng chống sao chép và quy trình sử dụng. Khóa riêng không nên được lưu ở dạng tệp thông thường trên thiết bị kết nối mạng.

### Kiểm soát vật lý

- Đặt thiết bị CA gốc trong khu vực có kiểm soát ra vào.
- Giới hạn quyền tiếp cận theo danh sách người được phê duyệt.
- Dùng niêm phong chống can thiệp và ghi nhận số hiệu niêm phong.
- Có kiểm soát khi vận chuyển thiết bị hoặc vật liệu khóa.
- Ghi lại việc mở tủ, bàn giao, kiểm kê và thay đổi trạng thái lưu trữ.
- Bảo vệ khu vực khỏi các rủi ro môi trường như cháy, ngập, mất điện và truy cập trái phép.

### Cô lập môi trường

Thiết bị CA gốc nên được vận hành trong môi trường ngoại tuyến riêng. Dữ liệu đầu vào và đầu ra cần được chuyển qua phương tiện đã kiểm tra, có kiểm soát nguồn gốc và được quét hoặc xác minh theo quy trình phù hợp. Không kết nối thiết bị gốc trực tiếp vào mạng doanh nghiệp hoặc Internet chỉ để tiện trao đổi dữ liệu.

Tính ngoại tuyến không loại bỏ mọi rủi ro. Phương tiện di động, bản sao lưu, thiết bị quản trị và con người vẫn có thể trở thành đường đưa dữ liệu độc hại hoặc vật liệu nhạy cảm vào môi trường. Vì vậy, kiểm soát phải bao gồm toàn bộ quy trình trao đổi dữ liệu.

## 7. Sao lưu và khôi phục khóa CA gốc

CA gốc phải được bảo vệ khỏi cả hai tình huống: khóa bị đánh cắp và khóa bị mất hoặc không thể sử dụng. Nếu khóa riêng bị mất hoàn toàn, tổ chức có thể không còn khả năng ký chứng chỉ CA trung gian mới, thay thế chứng chỉ hoặc thực hiện một số hoạt động quản trị quan trọng. Nếu bản sao lưu bị lộ, kẻ tấn công có thể có được quyền lực tương đương khóa gốc.

Một chính sách sao lưu cần xác định:

- Có cần sao lưu khóa hay thiết bị có cơ chế khôi phục an toàn nội bộ.
- Bản sao lưu được mã hóa hoặc bảo vệ bằng cơ chế nào.
- Ai được phép tạo, vận chuyển, lưu trữ và khôi phục bản sao.
- Có cần chia bí mật theo ngưỡng M-of-N hay không.
- Các bản sao được lưu ở những vị trí độc lập và được kiểm soát ra sao.
- Tần suất kiểm tra khả năng khôi phục và cách ghi nhận kết quả.

Ví dụ về mô hình kiểm soát bản sao:

~~~text
Khóa CA gốc / vật liệu khôi phục
              |
              v
       Bảo vệ bằng cơ chế
       mã hóa và kiểm soát
              |
              v
     Chia quyền kích hoạt
          M-of-N
       /    |    \
      v     v     v
   Người A Người B Người C
       \    |    /
        đủ quorum mới
        khôi phục được
              |
              v
     Kho lưu trữ an toàn
     tại vị trí kiểm soát
~~~

Không nên để một người giữ tất cả bản sao, mật khẩu và vật liệu mở khóa. Bản sao lưu nên được lưu ở vị trí an toàn độc lập với thiết bị chính để một sự cố tại một địa điểm không phá hủy đồng thời cả bản chính lẫn bản dự phòng.

Khôi phục phải được kiểm thử theo kế hoạch. Một bản sao lưu chưa từng được thử có thể không dùng được khi cần. Việc kiểm thử phải diễn ra trong môi trường kiểm soát, có người chứng kiến, ghi nhận và bảo đảm không vô tình tạo thêm một bản sao khóa không được quản lý.

## 8. Quản lý chứng chỉ và hoạt động sau khi root CA ngoại tuyến

Sau khi root CA ký chứng chỉ cho CA trung gian, phần lớn hoạt động cấp phát hằng ngày được thực hiện bởi CA trung gian. Root CA có thể tiếp tục ở trạng thái ngoại tuyến trong thời gian dài.

Tổ chức cần quản lý rõ:

- Chứng chỉ CA trung gian nào được root CA ký.
- Phạm vi, thời hạn, mục đích và giới hạn phát hành của từng CA trung gian.
- Thời điểm chứng chỉ CA trung gian hết hạn hoặc cần được thay thế.
- Quy trình thu hồi chứng chỉ CA trung gian nếu khóa bị lộ hoặc CA vi phạm chính sách.
- Cách phân phối chứng chỉ root và các thay đổi trust anchor tới các bên xác thực.
- Cách công bố trạng thái thu hồi đối với chứng chỉ thuộc quyền quản lý của root CA.

Chứng chỉ gốc thường có thời hạn dài hơn chứng chỉ cuối và CA trung gian, nhưng thời hạn dài làm tăng tầm quan trọng của kế hoạch thay khóa và chuyển đổi trust anchor. Tổ chức cần lập kế hoạch trước khi root CA hoặc khóa gốc hết hạn, không chờ đến lúc đường dẫn tin cậy bị gián đoạn.

Một CA gốc ngoại tuyến vẫn có thể cần thực hiện hoạt động định kỳ như ký thông tin thu hồi hoặc ký chứng chỉ CA trung gian thay thế. Các hoạt động này phải nằm trong lịch vận hành và quy trình kiểm soát, thay vì tạo một kết nối thường trực để phục vụ sự tiện lợi.

## 9. Xử lý sự cố và thu hồi CA trung gian

Nếu phát hiện khóa riêng của CA trung gian bị lộ, tổ chức cần đánh giá chứng chỉ nào có thể đã được phát hành trái phép và thực hiện kế hoạch ứng phó:

1. Cô lập CA trung gian bị ảnh hưởng và dừng hoạt động ký không cần thiết.
2. Xác định phạm vi, thời điểm và dấu hiệu sử dụng khóa trái phép.
3. Thông báo cho chủ sở hữu PKI và các bên chịu ảnh hưởng theo quy trình sự cố.
4. Sử dụng quy trình được kiểm soát để CA có thẩm quyền thu hồi chứng chỉ CA trung gian.
5. Phát hành CA trung gian mới với khóa mới và ràng buộc phù hợp.
6. Cập nhật CRL hoặc cơ chế trạng thái tương ứng, phân phối thay đổi và kiểm tra việc các bên xác thực nhận được thông tin.
7. Rà soát chứng chỉ cuối, danh tính, quyền truy cập và các sự kiện có liên quan.
8. Hoàn tất báo cáo, lưu bằng chứng và cập nhật biện pháp kiểm soát.

Nếu khóa riêng của CA gốc bị nghi ngờ lộ, mức độ sự cố nghiêm trọng hơn. Tổ chức cần kích hoạt kế hoạch ứng phó trust anchor, đánh giá khả năng tin cậy của toàn bộ hệ thống phụ thuộc, phối hợp cập nhật kho tin cậy và có thể phải triển khai root CA mới. Việc thu hồi chứng chỉ gốc không đơn giản như thu hồi chứng chỉ cuối vì root CA thường là trust anchor được cấu hình trực tiếp; kế hoạch thay thế phải được chuẩn bị từ trước.

Không nên chỉ thay tệp chứng chỉ trên máy CA rồi coi sự cố đã kết thúc. Các bên xác thực có thể vẫn tin root cũ hoặc chứng chỉ trung gian cũ. Khắc phục phải bao gồm cập nhật niềm tin ở tất cả hệ thống liên quan.

## 10. Đánh đổi của mô hình CA gốc ngoại tuyến

Mô hình ngoại tuyến tăng cường bảo vệ khóa gốc nhưng tạo ra chi phí vận hành:

| Lợi ích | Đánh đổi |
|---|---|
| Giảm khả năng truy cập khóa gốc từ mạng thường xuyên | Mỗi lần ký cần lên lịch và tổ chức buổi vận hành |
| Giảm tần suất sử dụng khóa có quyền lực cao | Cấp lại hoặc thay chứng chỉ CA trung gian có thể chậm hơn |
| Tách hoạt động cấp chứng chỉ hằng ngày khỏi root CA | Cần quản lý nhiều CA, chứng chỉ và đường dẫn tin cậy |
| Hạn chế một tài khoản trực tuyến có thể ảnh hưởng root CA | Cần đào tạo người vận hành, kiểm soát vật lý và hồ sơ đầy đủ |
| Có thể dùng kiểm soát nhiều người cho thao tác gốc | Quorum và quy trình khôi phục làm tăng độ phức tạp |

Một thiết kế tốt cần cân bằng an toàn và khả năng vận hành. Không nên đưa root CA lên mạng chỉ vì quy trình ngoại tuyến chưa được tổ chức tốt; thay vào đó, cần cải thiện lịch vận hành, chuẩn bị hồ sơ, phân vai và cơ chế khôi phục.

## 11. Tình huống minh họa: tổ chức vận hành PKI nội bộ

Một tổ chức có nhiều dịch vụ, thiết bị và người dùng cần xác thực lẫn nhau. Tổ chức thiết lập một root CA ngoại tuyến và hai CA trung gian:

- CA trung gian thứ nhất phát hành chứng chỉ cho máy chủ và dịch vụ.
- CA trung gian thứ hai phát hành chứng chỉ cho người dùng và thiết bị được quản lý.

Khi cần tạo một CA trung gian mới cho một phạm vi riêng:

1. Đơn vị phụ trách gửi yêu cầu, giải thích phạm vi và lý do.
2. Bộ phận bảo mật xác minh nhu cầu, đánh giá giới hạn phát hành và phê duyệt.
3. Nhóm vận hành chuẩn bị buổi root CA, xác minh đủ người theo quy tắc kiểm soát.
4. Khóa công khai của CA trung gian mới được kiểm tra và chứng chỉ CA được ký bằng khóa riêng root trong môi trường ngoại tuyến.
5. Người kiểm tra độc lập xác minh chữ ký, Basic Constraints, Key Usage, thời hạn, tên và các giới hạn của chứng chỉ.
6. Chứng chỉ CA trung gian được phân phối; thiết bị root được đóng và đưa trở lại kho lưu trữ.
7. CA trung gian mới được đưa vào hoạt động theo quyền đã được phê duyệt và được giám sát riêng.

Nếu CA trung gian phát hành chứng chỉ sai phạm vi, tổ chức có thể thu hồi chứng chỉ CA đó và thay thế mà không nhất thiết phải thay root CA. Đây là một lợi ích quan trọng của việc phân cấp: giới hạn ảnh hưởng của một sự cố trong phạm vi CA bị xâm phạm, miễn là khóa root vẫn được bảo vệ.

## 12. Checklist đánh giá bảo vệ CA gốc

- [ ] Khóa riêng của CA gốc được giữ ngoại tuyến và chỉ sử dụng khi có yêu cầu được phê duyệt.
- [ ] CA gốc chỉ phát hành chứng chỉ cho CA cấp dưới và thực hiện hoạt động quản trị cần thiết.
- [ ] CA trung gian có phạm vi, thời hạn và mục đích sử dụng được xác định rõ.
- [ ] Quyền yêu cầu, xác minh, phê duyệt, vận hành và kiểm tra được phân tách.
- [ ] Thao tác nhạy cảm yêu cầu hai người hoặc quorum theo chính sách.
- [ ] Khóa được tạo và lưu trong thiết bị hoặc môi trường có kiểm soát phù hợp.
- [ ] Khu vực, thiết bị, niêm phong và phương tiện lưu trữ được kiểm kê.
- [ ] Dữ liệu vào/ra môi trường ngoại tuyến có nguồn gốc và quy trình kiểm tra.
- [ ] Bản sao lưu được bảo vệ, chia quyền truy cập và lưu ở vị trí độc lập.
- [ ] Khả năng khôi phục được kiểm thử và ghi nhận.
- [ ] Mỗi buổi vận hành có mục tiêu, danh sách người tham gia, biên bản và kết quả kiểm tra.
- [ ] Có kế hoạch thay khóa root, thay chứng chỉ trung gian và cập nhật trust anchor.
- [ ] Có quy trình xử lý khi khóa trung gian hoặc khóa root bị nghi ngờ lộ.
- [ ] Các bên phụ thuộc có thể nhận và áp dụng thông tin thu hồi hoặc thay đổi tin cậy.

Tách biệt nhiệm vụ và giữ CA gốc ngoại tuyến giúp giới hạn quyền lực của khóa gốc, giảm nguy cơ một sự cố trực tuyến ảnh hưởng đến toàn bộ PKI và tạo bằng chứng kiểm soát cho các thao tác quan trọng. Hiệu quả của mô hình phụ thuộc vào việc thực hiện nhất quán các quy trình phân quyền, bảo vệ khóa, vận hành, sao lưu, kiểm toán và khôi phục.
