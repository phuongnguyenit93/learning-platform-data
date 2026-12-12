# PKI công cộng, PKI nội bộ và chứng chỉ tự ký

Hạ tầng khóa công khai (Public Key Infrastructure, PKI) tạo ra một cách có tổ chức để liên kết khóa công khai với danh tính, phân phối chứng chỉ và duy trì niềm tin trong suốt vòng đời sử dụng khóa. Có nhiều mô hình triển khai PKI. Ba lựa chọn thường gặp là PKI công cộng, PKI nội bộ và chứng chỉ tự ký.

Các mô hình này khác nhau ở chủ thể quản lý CA, cách bên xác minh nhận biết một trust anchor, phạm vi danh tính được cấp chứng chỉ, quy trình vận hành và cách thu hồi. Không thể kết luận một mô hình luôn an toàn hơn các mô hình còn lại chỉ từ tên gọi. Mức an toàn phụ thuộc vào cách thiết lập niềm tin, bảo vệ khóa CA, xác minh danh tính, giới hạn mục đích và quản lý vòng đời.

Bài học này trình bày các mô hình ở mức nguyên lý, độc lập với ngôn ngữ lập trình, hệ điều hành và nền tảng triển khai. Sau bài học, bạn có thể:

- Giải thích vai trò của PKI và trust anchor trong xác thực bằng chứng chỉ.
- Phân biệt PKI công cộng, PKI nội bộ và chứng chỉ tự ký.
- Phân biệt chứng chỉ CA gốc tự ký với chứng chỉ đầu cuối tự ký.
- Đánh giá cách phân phối niềm tin, quản lý khóa, cấp phát, gia hạn và thu hồi.
- Chọn mô hình phù hợp với phạm vi sử dụng và rủi ro của hệ thống.

## 1. PKI và mô hình tin cậy

PKI là tập hợp các vai trò, chính sách, quy trình và thành phần mật mã hỗ trợ việc tạo, phát hành, xác minh và quản lý chứng chỉ số. Một PKI không chỉ là một CA. Nó còn có thể bao gồm:

- **Tổ chức cấp chứng chỉ (CA):** xác minh yêu cầu theo chính sách và ký chứng chỉ.
- **Tổ chức đăng ký (RA):** hỗ trợ xác minh danh tính hoặc thẩm quyền trước khi CA phát hành chứng chỉ. RA có thể là một vai trò riêng hoặc được tích hợp vào quy trình của CA.
- **Chủ thể (subject):** người dùng, thiết bị, máy chủ, dịch vụ hoặc tổ chức được chứng chỉ đại diện.
- **Bên xác minh (relying party):** bên kiểm tra chứng chỉ và quyết định có chấp nhận danh tính được trình bày hay không.
- **Kho tin cậy (trust store):** nơi chứa các trust anchor được một bên xác minh chấp nhận.
- **Cơ chế trạng thái chứng chỉ:** ví dụ danh sách thu hồi chứng chỉ (CRL) hoặc giao thức kiểm tra trạng thái trực tuyến (OCSP), tùy chính sách.
- **Quy trình vòng đời:** tạo khóa, đăng ký, cấp phát, phân phối, gia hạn, thay thế, thu hồi và lưu trữ hồ sơ.

Chứng chỉ thường liên kết thông tin nhận dạng với khóa công khai. CA ký chứng chỉ để bảo vệ nội dung và thể hiện việc phát hành theo chính sách của CA. Khi xác minh, bên relying party xây dựng đường dẫn chứng chỉ từ chứng chỉ chủ thể đến một trust anchor mà bên đó đã chấp nhận.

**Trust anchor là điểm bắt đầu của niềm tin đã được thiết lập trước.** Trong PKI phân cấp, trust anchor thường là chứng chỉ CA gốc hoặc thông tin khóa công khai CA gốc được cấu hình trong kho tin cậy. Chữ ký tự ký của một chứng chỉ gốc không tự làm cho chứng chỉ đó đáng tin. Niềm tin xuất phát từ việc bên xác minh nhận và chấp nhận trust anchor qua một quy trình đáng tin cậy.

```text
             Trust anchor (CA gốc)
                       |
                CA trung gian
                       |
                Chứng chỉ chủ thể
                       |
             Bên relying party
       xây dựng và kiểm tra đường dẫn
```

Mô hình phân cấp là phổ biến, nhưng PKI cũng có thể dùng liên kết chéo giữa CA, nhiều miền tin cậy hoặc cơ chế liên kết/federation. Dù mô hình nào được chọn, bên xác minh vẫn cần biết chính xác trust anchor nào được chấp nhận và trong phạm vi nào.

## 2. PKI công cộng

PKI công cộng là mô hình trong đó các CA cung cấp chứng chỉ cho những chủ thể bên ngoài một tổ chức riêng lẻ, theo chính sách và điều kiện phát hành công khai hoặc được công bố. Trong môi trường web, các CA công cộng có thể cấp chứng chỉ máy chủ để trình duyệt và ứng dụng xác minh tên miền.

### Cách niềm tin được thiết lập

Các trust anchor của CA công cộng được đưa vào kho tin cậy do nhà cung cấp phần mềm, thiết bị, dịch vụ hoặc quản trị viên kiểm soát. Khi một ứng dụng xác minh chứng chỉ máy chủ, nó xây dựng đường dẫn từ chứng chỉ máy chủ qua các CA trung gian đến một trust anchor mà ứng dụng chấp nhận.

CA công cộng thường có quy trình xác minh quyền kiểm soát tên miền hoặc thuộc tính được yêu cầu. Mức xác minh danh tính phụ thuộc vào loại chứng chỉ và chính sách phát hành. Chẳng hạn, chứng chỉ xác thực tên miền (Domain Validation, DV) xác minh quyền kiểm soát tên miền theo quy trình tương ứng; nó không đồng nghĩa CA đã xác minh toàn diện danh tính pháp lý hoặc mức độ đáng tin của tổ chức vận hành trang web.

### Ưu điểm

- Có thể xác thực dịch vụ hướng tới người dùng hoặc đối tác bên ngoài mà không cần từng bên tự cài một CA riêng.
- Các kho tin cậy phổ biến đã có cơ chế phân phối trust anchor cho nhiều môi trường.
- Quy trình phát hành, yêu cầu kỹ thuật và chính sách của CA thường được công bố để bên sử dụng đánh giá.
- Có thể phù hợp với dịch vụ công khai cần tương tác với số lượng lớn bên relying party không có quan hệ quản trị trực tiếp.

### Giới hạn và rủi ro

- Tổ chức phát hành chứng chỉ có thể nằm ngoài quyền quản trị trực tiếp của bên sử dụng.
- Chứng chỉ được CA công cộng ký không có nghĩa mọi thông tin về chủ thể đã được xác minh ở cùng một mức.
- Phạm vi tin cậy của kho tin cậy rộng có thể lớn hơn nhu cầu của một hệ thống cụ thể.
- Việc cấp sai, lộ khóa CA hoặc cấu hình sai trong hệ sinh thái công cộng có thể ảnh hưởng nhiều relying party.
- Tổ chức vẫn phải quản lý khóa riêng, gia hạn, thu hồi và cấu hình dịch vụ của mình.

PKI công cộng phù hợp khi cần một danh tính máy chủ được nhiều bên độc lập xác minh, đặc biệt với dịch vụ công khai. Nó không thay thế việc kiểm tra SAN, mục đích sử dụng, trạng thái chứng chỉ hoặc bằng chứng kiểm soát khóa riêng.

## 3. PKI nội bộ

PKI nội bộ là PKI được một tổ chức hoặc một miền quản trị thiết lập để cấp chứng chỉ cho các chủ thể thuộc phạm vi được kiểm soát, chẳng hạn nhân viên, thiết bị, máy chủ và dịch vụ nội bộ. Tổ chức có thể tự vận hành CA hoặc thuê một nhà cung cấp vận hành theo chính sách và quyền kiểm soát của tổ chức.

### Cách niềm tin được thiết lập

Tổ chức xác định trust anchor nội bộ và phân phối nó đến các bên relying party được phép xác minh chứng chỉ nội bộ. Việc phân phối phải qua kênh quản trị đáng tin cậy, có xác minh tính toàn vẹn và kiểm soát thay đổi. Nếu một bên nhận trust anchor giả mạo, bên đó có thể chấp nhận chứng chỉ do một CA không mong muốn phát hành.

Một cấu trúc thường gặp là CA gốc được bảo vệ nghiêm ngặt, có thể được giữ ngoại tuyến, dùng để ký một hoặc nhiều CA trung gian. CA trung gian được phân chia theo mục đích, môi trường hoặc miền quản trị. Cách tổ chức này giúp giới hạn quyền phát hành và giảm nhu cầu sử dụng khóa gốc trong hoạt động thường xuyên.

```text
                  CA gốc nội bộ
                  (trust anchor)
                         |
             +-----------+-----------+
             |                       |
       CA trung gian             CA trung gian
       cho thiết bị              cho dịch vụ
             |                       |
       Chứng chỉ thiết bị       Chứng chỉ dịch vụ
```

### Ưu điểm

- Có thể kiểm soát danh tính, quy trình phê duyệt và mục đích chứng chỉ theo yêu cầu riêng.
- Có thể cấp chứng chỉ cho tên nội bộ, thiết bị, người dùng và dịch vụ không xuất hiện trên Internet công cộng.
- Có thể tích hợp với quy trình quản lý nhân sự, tài sản, danh tính và cấu hình của tổ chức.
- Có thể đặt thời hạn, giới hạn và chính sách thu hồi phù hợp với mức rủi ro nội bộ.

### Giới hạn và rủi ro

- Tổ chức phải chịu trách nhiệm bảo vệ khóa CA, phân phối trust anchor và vận hành hệ thống cấp phát.
- Bên relying party phải được cấu hình tin cậy CA nội bộ; nếu thiếu bước này, chứng chỉ có thể không được chấp nhận.
- Cấu hình CA quá rộng có thể khiến chứng chỉ nội bộ được chấp nhận ở những nơi không dự kiến.
- CA nội bộ bị xâm nhập có thể ảnh hưởng đến nhiều hệ thống cùng tin cậy CA đó.
- Cần có quy trình rõ cho nhân sự rời tổ chức, thiết bị ngừng sử dụng, dịch vụ bị thay thế và khóa bị lộ.

PKI nội bộ phù hợp với hệ thống có miền quản trị rõ ràng và nhu cầu cấp chứng chỉ cho chủ thể nội bộ. Tuy nhiên, việc tự vận hành CA không tự động tạo ra mức bảo mật cao. Chất lượng xác minh danh tính, bảo vệ khóa, phân tách vai trò và khả năng thu hồi mới quyết định độ tin cậy thực tế.

## 4. Chứng chỉ tự ký

Chứng chỉ tự ký là chứng chỉ mà chữ ký được tạo bằng khóa riêng tương ứng với khóa công khai nằm trong chính chứng chỉ đó. Chứng chỉ tự ký có thể xuất hiện trong hai bối cảnh rất khác nhau: chứng chỉ CA gốc và chứng chỉ đầu cuối tự ký.

### CA gốc tự ký

Trong PKI phân cấp, chứng chỉ CA gốc thường tự ký. Điều này là bình thường: CA gốc là điểm gốc của đường dẫn chứng chỉ và chữ ký của nó có thể được kiểm tra bằng khóa công khai trong chính chứng chỉ. Tuy nhiên, relying party chỉ tin CA gốc sau khi trust anchor được cài đặt hoặc chấp nhận qua một kênh đáng tin cậy.

Do đó, một chứng chỉ gốc tự ký có thể là một trust anchor hợp lệ trong phạm vi chính sách đã thiết lập. Nó không được tin chỉ vì tự ký.

### Chứng chỉ đầu cuối tự ký

Một chứng chỉ đầu cuối tự ký đại diện trực tiếp cho người dùng, thiết bị, máy chủ hoặc dịch vụ và được ký bằng khóa riêng tương ứng của chính chủ thể đó. Nó thường không có đường dẫn đến CA công cộng hoặc CA nội bộ được tin cậy sẵn.

Để chấp nhận chứng chỉ này, bên relying party phải thiết lập niềm tin theo một cách khác, chẳng hạn phân phối chứng chỉ hoặc dấu vân tay của nó qua một kênh độc lập đã được xác minh, cấu hình trust anchor riêng cho đúng mục đích, hoặc dùng một cơ chế ghim khóa (key pinning) được thiết kế và vận hành cẩn thận.

Việc chỉ tải một chứng chỉ từ chính kết nối đang cần xác minh rồi tự động tin nó sẽ không giải quyết được vấn đề danh tính. Kẻ tấn công có thể thay chứng chỉ bằng chứng chỉ của mình trong một cuộc tấn công trung gian; bên nhận không có cơ sở độc lập để phân biệt chứng chỉ thật và giả.

### Ưu điểm và giới hạn

- Có thể đơn giản cho thử nghiệm, môi trường cô lập hoặc một số trường hợp có số lượng bên tin cậy nhỏ và được quản lý chặt.
- Không cần một CA phát hành bên ngoài cho mỗi chứng chỉ.
- Việc phân phối và thay đổi niềm tin thường phải được quản lý trực tiếp giữa các bên.
- Thu hồi, thay khóa và mở rộng số lượng relying party có thể phức tạp nếu không có quy trình tập trung.
- Khi số lượng chủ thể và bên xác minh tăng, việc phân phối dấu vân tay và quản lý từng chứng chỉ riêng lẻ dễ tạo gánh nặng vận hành.

Chứng chỉ tự ký không mặc nhiên không an toàn. Vấn đề cốt lõi là relying party thiết lập niềm tin bằng cách nào, xác minh dấu vân tay ra sao, giới hạn phạm vi sử dụng thế nào và xử lý thay khóa/thu hồi ra sao.

## 5. Phân biệt chứng chỉ CA gốc tự ký và chứng chỉ đầu cuối tự ký

Hai loại này đều có thể mang chữ ký tự ký, nhưng vai trò và cách sử dụng khác nhau.

| Tiêu chí | Chứng chỉ CA gốc tự ký | Chứng chỉ đầu cuối tự ký |
|---|---|---|
| Vai trò | Là điểm gốc của một miền PKI | Đại diện trực tiếp cho một chủ thể cuối |
| Quyền ký chứng chỉ khác | Có thể được phép nếu Basic Constraints và chính sách cho phép | Không được coi là CA chỉ vì tự ký |
| Vị trí trong đường dẫn | Thường là trust anchor hoặc gốc đường dẫn | Thường là chứng chỉ cuối của đường dẫn riêng hoặc được tin trực tiếp |
| Cách thiết lập tin cậy | Phân phối và chấp nhận như trust anchor | Xác minh và chấp nhận trực tiếp theo chính sách riêng |
| Quản lý | Bảo vệ khóa gốc, giới hạn phát hành và quản lý CA trung gian | Bảo vệ khóa chủ thể, phân phối tin cậy, thay khóa và thu hồi |

Không được suy ra quyền CA chỉ từ việc chứng chỉ tự ký. Vai trò CA phải được thể hiện qua các ràng buộc và chính sách chứng chỉ phù hợp, đồng thời relying party phải kiểm tra đường dẫn theo quy tắc xác minh.

## 6. So sánh ba lựa chọn

| Tiêu chí | PKI công cộng | PKI nội bộ | Chứng chỉ đầu cuối tự ký |
|---|---|---|---|
| Ai quản lý việc phát hành? | CA công cộng theo chính sách của họ | Tổ chức hoặc nhà cung cấp vận hành theo chính sách nội bộ | Chủ thể hoặc đơn vị quản lý trực tiếp tạo và phân phối |
| Trust anchor | Được phân phối qua các kho tin cậy công cộng | Được phân phối trong miền quản trị nội bộ | Chứng chỉ/khóa được tin trực tiếp hoặc được ghim theo chính sách |
| Phạm vi phù hợp | Dịch vụ công khai, nhiều bên xác minh độc lập | Người dùng, thiết bị và dịch vụ trong tổ chức | Thử nghiệm hoặc môi trường hẹp có quản lý tin cậy riêng |
| Mức kiểm soát quy trình | Phụ thuộc chính sách CA và yêu cầu phát hành | Tổ chức kiểm soát trực tiếp hơn | Chủ thể/đơn vị vận hành chịu trách nhiệm trực tiếp |
| Phân phối tin cậy | Thường đã có trong kho tin cậy phổ biến | Phải triển khai tới bên xác minh nội bộ | Phải phân phối và xác minh riêng |
| Thu hồi và thay thế | Theo dịch vụ và cơ chế trạng thái của CA | Tổ chức phải vận hành quy trình của mình | Phải có cơ chế cập nhật tin cậy hoặc chặn chứng chỉ/khóa cũ |
| Rủi ro trọng tâm | Tin cậy CA, quy trình cấp phát và cấu hình phía relying party | Bảo vệ CA nội bộ, phân phối trust anchor và vận hành | Xác minh ngoài băng, thay khóa, thu hồi và mở rộng |

PKI công cộng và PKI nội bộ thường có thể cùng tồn tại. Một tổ chức có thể dùng chứng chỉ công cộng cho dịch vụ Internet và PKI nội bộ cho thiết bị hoặc dịch vụ trong mạng riêng. Điều quan trọng là không trộn lẫn miền tin cậy: mỗi loại chứng chỉ cần được chấp nhận đúng nơi, đúng mục đích và theo chính sách đã xác định.

## 7. Cách chọn mô hình tin cậy

Không nên bắt đầu bằng câu hỏi “mô hình nào tốt nhất?”. Hãy bắt đầu bằng phạm vi và nhu cầu xác minh.

### Phạm vi bên relying party

- Nếu có nhiều bên độc lập trên Internet cần xác minh cùng một danh tính máy chủ, PKI công cộng thường thuận tiện hơn vì trust anchor phổ biến đã được phân phối.
- Nếu chỉ các chủ thể trong một tổ chức hoặc miền quản trị cần xác minh lẫn nhau, PKI nội bộ có thể cung cấp quyền kiểm soát chính sách và định danh phù hợp hơn.
- Nếu chỉ có rất ít bên tham gia và có một kênh độc lập đáng tin cậy để xác minh khóa, chứng chỉ đầu cuối tự ký có thể đáp ứng một số trường hợp hẹp.

### Khả năng vận hành

Đánh giá xem đơn vị có thể bảo vệ khóa CA, kiểm soát người phê duyệt, phân phối trust anchor, theo dõi hết hạn, thu hồi chứng chỉ và ứng cứu khi khóa bị lộ hay không. Nếu không thể duy trì các quy trình này, việc tự xây dựng PKI có thể tạo thêm rủi ro thay vì giảm rủi ro.

### Mức độ nhạy cảm và hậu quả khi giả mạo

Với tài nguyên có mức nhạy cảm cao, cần giới hạn chặt CA nào được tin, loại định danh nào được chấp nhận, mục đích sử dụng nào được phép và cách xử lý khi không kiểm tra được trạng thái chứng chỉ. Cũng cần đánh giá hậu quả khi khóa riêng của chủ thể hoặc khóa CA bị lộ.

### Khả năng mở rộng và thay đổi

Khi số lượng chủ thể hoặc relying party tăng, việc phân phối thủ công từng chứng chỉ tự ký có thể khó quản lý. Một PKI phân cấp hoặc dịch vụ quản lý chứng chỉ có thể giảm gánh nặng, miễn là quyền phát hành và trust anchor được kiểm soát tốt.

## 8. Vòng đời chứng chỉ và trách nhiệm vận hành

Dù chọn PKI công cộng, PKI nội bộ hay chứng chỉ tự ký, chứng chỉ vẫn cần được quản lý từ lúc tạo đến khi ngừng sử dụng.

1. **Tạo khóa:** sinh khóa phù hợp với chính sách mật mã; bảo vệ khóa riêng và giới hạn quyền sử dụng.
2. **Đăng ký:** xác minh danh tính hoặc quyền đại diện của chủ thể; kiểm tra yêu cầu và mục đích chứng chỉ.
3. **Phát hành:** CA ký chứng chỉ hoặc chủ thể tạo chứng chỉ tự ký theo mô hình được chọn.
4. **Phân phối:** chuyển chứng chỉ và chuỗi cần thiết đến chủ thể; phân phối trust anchor đến bên relying party qua kênh đáng tin cậy.
5. **Xác minh:** kiểm tra chuỗi tin cậy, chữ ký, thời hạn, định danh, mục đích sử dụng và bằng chứng kiểm soát khóa riêng.
6. **Gia hạn hoặc thay thế:** thực hiện trước khi hết hạn; có thể tạo cặp khóa mới theo chính sách.
7. **Thu hồi hoặc vô hiệu hóa:** xử lý khi khóa bị lộ, chủ thể không còn hợp lệ, thiết bị mất hoặc chứng chỉ cấp sai.
8. **Kết thúc:** loại bỏ trust anchor hoặc chứng chỉ cũ khỏi các nơi không còn được phép tin cậy, theo kế hoạch chuyển đổi đã kiểm soát.

Thu hồi chứng chỉ và xóa trust anchor là hai hành động khác nhau. Thu hồi một chứng chỉ chủ thể không nhất thiết làm mất niềm tin vào toàn bộ CA. Ngược lại, nếu khóa CA bị xâm nhập, có thể cần loại bỏ hoặc thay trust anchor và đánh giá lại toàn bộ chứng chỉ được phát hành từ CA đó.

## 9. Các lỗi cấu hình và hiểu nhầm thường gặp

| Hiểu nhầm hoặc lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Cho rằng mọi chứng chỉ do CA công cộng ký đều xác thực danh tính tổ chức ở mức cao | Đánh giá quá mức thông tin mà loại chứng chỉ xác nhận | Kiểm tra loại xác minh và thuộc tính được cấp |
| Tự động tin mọi chứng chỉ tự ký được gửi qua kết nối | Có thể chấp nhận chứng chỉ của kẻ trung gian | Xác minh qua kênh độc lập trước khi tin |
| Coi chữ ký tự ký là bằng chứng đủ để tin CA gốc | Trust anchor có thể bị cài đặt giả mạo | Xác minh fingerprint/khóa qua kênh quản trị đáng tin cậy |
| Cài trust anchor nội bộ vào quá nhiều bên | Mở rộng phạm vi ảnh hưởng của CA ngoài nhu cầu | Giới hạn trust store theo miền, vai trò và mục đích |
| Dùng chung khóa CA cho nhiều vai trò không liên quan | Một sự cố có thể ảnh hưởng nhiều miền chứng chỉ | Phân tách CA, quyền phát hành và khóa theo phạm vi |
| Không có quy trình thu hồi và thay khóa | Chứng chỉ hoặc khóa bị lộ tiếp tục được chấp nhận | Xây dựng quy trình thu hồi, thay thế và kiểm tra trạng thái |
| Chỉ kiểm tra chuỗi CA mà bỏ qua SAN/EKU | Chấp nhận chứng chỉ sai danh tính hoặc sai mục đích | Xác minh danh tính và mục đích theo ngữ cảnh |
| Để trust anchor cũ tồn tại sau chuyển đổi | Hệ thống vẫn chấp nhận miền tin cậy đã ngừng sử dụng | Lập kế hoạch loại bỏ, theo dõi và xác minh thay đổi trust store |

## 10. Checklist thiết kế PKI

Trước khi đưa một mô hình PKI vào sử dụng, hãy xác nhận:

### Mô hình tin cậy

- [ ] Đã xác định rõ phạm vi chủ thể và các bên relying party.
- [ ] Trust anchor được lựa chọn và phân phối qua kênh đáng tin cậy.
- [ ] Phạm vi CA được tin cậy giới hạn theo mục đích và miền quản trị.
- [ ] Đã phân biệt CA gốc tự ký với chứng chỉ đầu cuối tự ký.

### Phát hành và bảo vệ khóa

- [ ] Quy trình xác minh danh tính/quyền đại diện trước khi cấp chứng chỉ đã rõ.
- [ ] Khóa riêng CA và khóa riêng chủ thể được bảo vệ theo vai trò riêng.
- [ ] Quyền phát hành, phê duyệt và quản trị CA được phân tách phù hợp.
- [ ] Subject/SAN, thời hạn, Key Usage và EKU phù hợp với mục đích.

### Xác minh và vòng đời

- [ ] Bên relying party kiểm tra đường dẫn, chữ ký, thời hạn và trạng thái chứng chỉ.
- [ ] Định danh và mục đích sử dụng được kiểm tra trong ngữ cảnh thực tế.
- [ ] Có quy trình gia hạn, thay thế, thu hồi và xử lý khóa bị lộ.
- [ ] Có kế hoạch thay trust anchor hoặc CA khi cần chuyển đổi.
- [ ] Có nhật ký và giám sát phù hợp để điều tra sự cố.

## 11. Tình huống tự đánh giá

**Tình huống 1: Một dịch vụ công khai cần được nhiều trình duyệt và ứng dụng không thuộc quyền quản trị của tổ chức xác minh.** Mô hình nào thường thuận tiện?

PKI công cộng thường phù hợp vì trust anchor của các CA công cộng được phân phối trong nhiều kho tin cậy phổ biến. Dịch vụ vẫn phải cấu hình đúng chứng chỉ, tên định danh và khóa riêng.

**Tình huống 2: Một tổ chức muốn cấp chứng chỉ cho thiết bị và dịch vụ chỉ hoạt động trong miền quản trị riêng.** Có nhất thiết phải dùng CA công cộng không?

Không. PKI nội bộ có thể phù hợp hơn nếu tổ chức có thể bảo vệ CA, xác minh danh tính thiết bị/dịch vụ và phân phối trust anchor an toàn đến các bên xác minh.

**Tình huống 3: Một chứng chỉ CA gốc được tự ký.** Có phải chứng chỉ này không đáng tin vì không được CA khác ký không?

Không. CA gốc thường tự ký và có thể là trust anchor. Điều quyết định là relying party đã xác minh và chấp nhận trust anchor đó qua quy trình đáng tin cậy hay chưa.

**Tình huống 4: Một máy chủ gửi chứng chỉ đầu cuối tự ký và yêu cầu bên nhận tin ngay.** Chữ ký tự ký có đủ không?

Không. Bên nhận cần một cách xác minh độc lập, chẳng hạn đối chiếu fingerprint qua kênh đã xác thực hoặc một cơ chế tin cậy được thiết lập trước. Nếu chỉ tin dữ liệu nhận từ chính kết nối chưa xác minh, kẻ tấn công có thể thay chứng chỉ.

**Tình huống 5: Khóa riêng của CA nội bộ bị nghi ngờ đã lộ.** Chỉ thu hồi một chứng chỉ máy chủ có đủ không?

Không nhất thiết. Sự cố khóa CA có thể ảnh hưởng toàn bộ chứng chỉ được ký bằng khóa đó. Cần đánh giá phạm vi, dừng hoặc giới hạn phát hành, thay khóa/CA, phân phối trust anchor mới và xử lý lại các chứng chỉ phụ thuộc theo kế hoạch ứng cứu.

## 12. Kết luận

PKI công cộng phù hợp khi nhiều bên độc lập cần xác minh một danh tính công khai; PKI nội bộ phù hợp khi tổ chức cần quản lý danh tính và chính sách trong miền riêng; chứng chỉ đầu cuối tự ký có thể dùng trong phạm vi hẹp khi niềm tin được thiết lập và xác minh độc lập. Chứng chỉ CA gốc tự ký là một trường hợp khác: nó có thể làm trust anchor nếu được bên relying party chấp nhận qua kênh đáng tin cậy.

Mô hình tin cậy chỉ có ý nghĩa khi được vận hành đầy đủ. Bảo vệ khóa CA, xác minh yêu cầu cấp phát, phân phối trust anchor, kiểm tra đường dẫn chứng chỉ, giới hạn mục đích và quản lý thu hồi đều là phần của PKI. Lựa chọn đúng mô hình cần dựa trên ai cần tin ai, trong phạm vi nào, với khả năng vận hành và hậu quả rủi ro ra sao.
