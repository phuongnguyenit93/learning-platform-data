# Chứng chỉ tự ký không tự động trở thành điểm neo tin cậy

Một chứng chỉ X.509 có thể chứa khóa công khai, danh tính được khai báo, thời hạn và chữ ký số. Khi chữ ký của chứng chỉ tự xác minh được bằng chính khóa công khai nằm trong chứng chỉ, ta thường gọi đó là chứng chỉ tự ký (self-signed certificate). Tuy nhiên, chữ ký hợp lệ này chỉ cho biết nội dung chứng chỉ phù hợp với khóa đã dùng để ký. Nó không tự chứng minh danh tính được khai báo là đúng, cũng không khiến mọi hệ thống tự động tin cậy chứng chỉ đó.

Trong hạ tầng khóa công khai (Public Key Infrastructure, PKI), điểm neo tin cậy (trust anchor) là một cơ sở tin cậy được bên xác minh chấp nhận từ trước, thường là khóa công khai của CA gốc cùng các ràng buộc liên quan. Một chứng chỉ gốc tự ký thường được dùng để biểu diễn điểm neo này, nhưng nó chỉ được tin cậy sau khi được cài đặt hoặc cấu hình qua một quy trình phân phối và quản trị đáng tin cậy.

Bài học giải thích vì sao chứng chỉ tự ký không tự động trở thành điểm neo tin cậy, cách thiết lập niềm tin, các mô hình sử dụng và những kiểm tra cần thực hiện. Nội dung mang tính bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Phân biệt chữ ký tự xác minh và niềm tin

Chữ ký số và niềm tin trả lời hai câu hỏi khác nhau:

- **Chữ ký có hợp lệ không?** Phép xác minh mật mã kiểm tra chữ ký có tương ứng với nội dung được ký và khóa công khai được dùng để xác minh hay không.
- **Có nên tin khóa và danh tính này không?** Chính sách tin cậy xác định khóa đó có được chấp nhận cho một chủ thể, mục đích và ngữ cảnh cụ thể hay không.

Với chứng chỉ tự ký, khóa công khai nằm trong chứng chỉ cũng là khóa được dùng để xác minh chữ ký trên chính chứng chỉ đó. Nếu phép xác minh thành công, điều này cho thấy người tạo chứng chỉ đã có quyền sử dụng khóa riêng tương ứng tại thời điểm ký, với giả định thuật toán và khóa an toàn.

Tuy nhiên, bất kỳ ai cũng có thể tự tạo một cặp khóa, viết tên của một tổ chức bất kỳ vào chứng chỉ rồi ký bằng khóa riêng của mình. Chữ ký vẫn có thể xác minh thành công bằng khóa công khai đi kèm. Điều đó không chứng minh người tạo có liên hệ với tổ chức được ghi trong Subject.

Ví dụ, một người không có quyền quản trị tên miền có thể tự tạo chứng chỉ chứa:

```
Subject:
    CN = banking.example.invalid

Issuer:
    CN = banking.example.invalid

Signature:
    verified with the public key in this certificate
```

Chứng chỉ giả định này có thể tự xác minh về mặt mật mã. Nhưng nếu một bên khác không có cách độc lập xác nhận khóa công khai thuộc về dịch vụ mong đợi, họ không có cơ sở để tin danh tính đó.

Có thể ghi nhớ:

`Chữ ký hợp lệ ≠ Danh tính đã được xác thực ≠ Điểm neo tin cậy đã được chấp nhận`

Niềm tin phải đến từ chính sách và một kênh thiết lập tin cậy phù hợp, không đến chỉ từ việc chứng chỉ tự xác minh được.

## 2. Chứng chỉ tự ký là gì?

Chứng chỉ tự ký là chứng chỉ có chữ ký được tạo bằng khóa riêng tương ứng với khóa công khai chứa trong chính chứng chỉ. Trong mô hình thường gặp, Subject và Issuer có cùng tên, nhưng hai khái niệm cần được phân biệt:

- **Self-issued:** trường Subject và Issuer có cùng tên định danh theo cấu trúc chứng chỉ.
- **Self-signed:** chữ ký của chứng chỉ được tạo bằng khóa riêng tương ứng với khóa công khai trong chính chứng chỉ.

Một chứng chỉ self-issued không nhất thiết self-signed. Ví dụ, một CA có thể cấp chứng chỉ mới cho chính mình nhưng để một CA khác ký chứng chỉ đó; tên Subject và Issuer có thể giống nhau nhưng khóa ký không phải khóa trong chứng chỉ. Trường hợp này có thể xuất hiện trong các cấu trúc chuyển tiếp hoặc cross-certification.

Chứng chỉ tự ký thường gặp ở hai nhóm:

1. **Chứng chỉ CA gốc tự ký:** đại diện cho một CA gốc. Trong PKI phân cấp, chứng chỉ này thường được phân phối tới các bên xác minh và được cấu hình làm điểm neo tin cậy qua một kênh quản trị an toàn.
2. **Chứng chỉ đầu cuối tự ký:** đại diện trực tiếp cho máy chủ, thiết bị hoặc một thực thể cuối. Nó không nhất thiết là CA và thường không tạo ra một chuỗi chứng thực công khai.

Không nên suy luận vai trò CA chỉ từ việc chứng chỉ tự ký hoặc Subject giống Issuer. Cần kiểm tra Basic Constraints, Key Usage và chính sách cấp phát. Một chứng chỉ đầu cuối tự ký thường có `CA:FALSE`; nó không được phép ký chứng chỉ con chỉ vì chữ ký của chính nó hợp lệ.

## 3. Điểm neo tin cậy là gì?

Điểm neo tin cậy là thông tin xác thực mà bên xác minh đã chấp nhận từ trước và dùng làm đầu vào tin cậy khi đánh giá đường dẫn chứng thực; trong mô hình phân cấp, nó thường là điểm kết thúc của đường dẫn. Trong PKI, nó thường bao gồm tên CA, khóa công khai và có thể kèm các ràng buộc hoặc chính sách.

Điểm neo tin cậy thường được quản lý trong một kho tin cậy (trust store) hoặc một cấu hình tin cậy tương đương. Kho tin cậy có thể được quản trị bởi tổ chức, nhà cung cấp nền tảng, đơn vị vận hành hoặc người dùng có thẩm quyền.

Điểm quan trọng là: trust anchor được tin cậy vì đã được thiết lập qua một quy trình tin cậy. Việc chứng chỉ tự ký có chữ ký hợp lệ không tự đưa nó vào kho tin cậy.

### Trust anchor không chỉ là một chứng chỉ tự ký

Theo mô hình xác minh đường dẫn X.509, trust anchor là đầu vào tin cậy của quá trình kiểm tra. Nó có thể được biểu diễn bằng một chứng chỉ CA, nhưng về mặt khái niệm không bắt buộc phải là toàn bộ một chứng chỉ tự ký. Thành phần cốt lõi là khóa công khai được tin cậy cùng danh tính và các ràng buộc liên quan theo chính sách.

Một chứng chỉ gốc tự ký thường được dùng làm vật chứa thông tin của trust anchor vì nó thuận tiện cho việc trao đổi và quản lý. Tuy nhiên, chữ ký tự ký trên chứng chỉ gốc không phải bằng chứng độc lập tạo nên niềm tin. Niềm tin được gán cho khóa gốc thông qua việc xác minh và cài đặt khóa đó bằng một kênh đáng tin cậy.

### Ví dụ chuỗi PKI phân cấp

```
                    Trust Store
                         |
                  Root CA (trust anchor)
                         |
                  Intermediate CA
                         |
                  End-entity certificate
                         |
                  Máy chủ / thiết bị
```

- Root CA là điểm neo tin cậy đã được cấu hình.
- Intermediate CA được root CA ký và có thể ký các chứng chỉ cấp dưới trong phạm vi được phép.
- Chứng chỉ đầu cuối chứa khóa công khai của máy chủ hoặc thiết bị.
- Bên xác minh kiểm tra các chữ ký và ràng buộc trên đường dẫn đến trust anchor.

Máy chủ thường gửi chứng chỉ đầu cuối và các chứng chỉ trung gian cần thiết. Chứng chỉ gốc thường không cần được gửi như bằng chứng mới vì bên xác minh đã có trust anchor trong cấu hình tin cậy. Nếu máy chủ gửi một chứng chỉ gốc không được bên nhận tin cậy, việc gửi nó không làm thay đổi chính sách tin cậy của bên nhận.

## 4. Vì sao chữ ký tự ký không đủ để xác thực danh tính?

Chữ ký tự ký chứng minh mối liên hệ mật mã giữa nội dung chứng chỉ và khóa riêng tương ứng. Nó không chứng minh các tuyên bố về danh tính đã được kiểm tra bởi một bên độc lập.

Hãy xét ba tình huống:

| Tình huống | Điều chữ ký tự xác minh cho biết | Điều chưa được chứng minh |
|---|---|---|
| Chủ thể tự tạo chứng chỉ cho máy chủ của mình | Người tạo có thể đã dùng khóa riêng tương ứng để ký | Tên máy chủ có thuộc quyền kiểm soát của chủ thể hay không |
| Người lạ tự tạo chứng chỉ ghi tên một ngân hàng | Chữ ký phù hợp với khóa do người lạ tạo | Người tạo có phải ngân hàng hay được ngân hàng ủy quyền hay không |
| Tổ chức tự tạo chứng chỉ CA gốc | Khóa gốc có thể tự xác minh chữ ký trên chứng chỉ | Các bên nhận có chấp nhận tổ chức này làm CA tin cậy hay không |

Trong PKI công khai, CA thường thực hiện các bước xác minh theo chính sách trước khi cấp chứng chỉ. Người nhận sau đó xác minh chuỗi chữ ký đến một trust anchor đã có trong kho tin cậy. Cơ chế này tạo ra cơ sở tin cậy có thể quản trị và dùng chung.

Trong PKI riêng, tổ chức có thể tự vận hành CA. Việc CA nội bộ phát hành chứng chỉ vẫn cần một quy trình phân phối trust anchor đến các bên tham gia. Nếu không, chứng chỉ nội bộ có thể có chữ ký hợp lệ nhưng bên nhận không biết có nên tin CA đó hay không.

## 5. Chứng chỉ CA gốc tự ký và chứng chỉ đầu cuối tự ký

Hai loại chứng chỉ này có vai trò rất khác nhau.

| Đặc điểm | CA gốc tự ký | Chứng chỉ đầu cuối tự ký |
|---|---|---|
| Chủ thể | CA gốc | Máy chủ, thiết bị, người dùng hoặc thực thể cuối |
| Vai trò | Có thể làm điểm neo tin cậy sau khi được cấu hình | Đại diện trực tiếp cho một thực thể |
| Basic Constraints | Thường có `CA:TRUE` | Thường có `CA:FALSE` |
| Key Usage | Thường cho phép `keyCertSign`, có thể có `cRLSign` | Chỉ cho mục đích phù hợp với thực thể và giao thức |
| Cấp chứng chỉ con | Có thể được phép theo chính sách và ràng buộc | Không được phép nếu không có quyền CA |
| Cách thiết lập niềm tin | Phân phối khóa/chứng chỉ gốc qua kênh quản trị tin cậy | Cấu hình tin cậy trực tiếp, pinning hoặc cơ chế riêng được kiểm soát |

Một CA gốc tự ký có thể là điểm neo tin cậy trong một tổ chức nếu khóa gốc được xác minh và cài đặt an toàn. Chứng chỉ đầu cuối tự ký có thể được chấp nhận trong một hệ thống hạn chế nếu danh tính và khóa công khai được xác minh độc lập rồi cấu hình tin cậy rõ ràng. Hai trường hợp không nên bị gộp làm một.

Nếu chứng chỉ đầu cuối tự ký được tin cậy trực tiếp, đó thường là một quyết định tin cậy trực tiếp đối với khóa hoặc chứng chỉ cụ thể. Nó không biến chứng chỉ đầu cuối thành CA và không cho phép chứng chỉ đó phát hành chứng chỉ khác.

## 6. Thiết lập niềm tin cho một chứng chỉ tự ký

Muốn sử dụng chứng chỉ tự ký một cách an toàn, trước tiên phải xác định ai có quyền quyết định tin cậy và cách khóa công khai được xác minh trước khi cài đặt.

Một quy trình thiết lập tin cậy có thể gồm:

1. **Xác định chủ thể và mục đích:** chứng chỉ đại diện cho CA gốc, máy chủ, thiết bị hay thực thể nào? Nó được dùng để xác thực, ký hay mục đích khác?
2. **Lấy chứng chỉ hoặc khóa công khai:** thu thập từ nguồn phát hành được xác định.
3. **Xác minh qua kênh độc lập:** so sánh fingerprint hoặc khóa công khai với giá trị được xác nhận qua một kênh đã xác thực, chẳng hạn quy trình quản trị có kiểm soát.
4. **Kiểm tra nội dung:** xem Subject, Issuer, thời hạn, thuật toán, kích thước khóa, Basic Constraints, Key Usage, SAN và các extension cần thiết.
5. **Xác minh chữ ký:** kiểm tra chữ ký tự ký bằng khóa công khai tương ứng và bảo đảm thuật toán, tham số được chấp nhận.
6. **Đánh giá chính sách:** xác định có chấp nhận chứng chỉ hoặc khóa cho đúng danh tính và mục đích hay không.
7. **Cài đặt có kiểm soát:** đưa trust anchor vào đúng phạm vi tin cậy, giới hạn người có quyền thay đổi và ghi nhận lý do.
8. **Giám sát vòng đời:** theo dõi thời hạn, thay khóa, thu hồi, sự cố và kế hoạch loại bỏ trust anchor.

Fingerprint là dấu băm của toàn bộ chứng chỉ hoặc của Subject Public Key Info (SPKI), tùy quy trình. Khi so sánh, hai bên phải thống nhất chính xác loại fingerprint và thuật toán băm. Không so sánh một fingerprint chứng chỉ với fingerprint SPKI rồi cho rằng chúng phải giống nhau.

### Vì sao cần kênh độc lập?

Giả sử một quản trị viên tải chứng chỉ tự ký và fingerprint của nó từ cùng một máy chủ không được xác thực. Nếu kẻ tấn công thay cả chứng chỉ và fingerprint, phép so sánh vẫn khớp. Do đó, fingerprint chỉ hữu ích khi giá trị tham chiếu được nhận qua một kênh có độ tin cậy độc lập.

Kênh xác minh có thể là:

- Quy trình bàn giao khóa trực tiếp có kiểm soát.
- Kênh quản trị đã xác thực và được bảo vệ toàn vẹn.
- Một kho cấu hình được ký và quản lý bởi tổ chức.
- Một quy trình kiểm toán có xác nhận từ người có thẩm quyền.
- Một kênh liên lạc độc lập đã được xác minh danh tính.

Không nên công bố fingerprint và chứng chỉ cạnh nhau trên cùng một kênh không đáng tin cậy rồi xem đó là xác thực độc lập.

## 7. Mô hình tin cậy trực tiếp và pinning

Không phải mọi hệ thống đều dùng PKI phân cấp đầy đủ. Một số hệ thống có thể cấu hình trực tiếp một chứng chỉ hoặc khóa công khai cụ thể làm đối tượng được chấp nhận. Cách tiếp cận này thường được gọi là trust-on-specific-key, certificate pinning hoặc public-key pinning, tùy chính sách.

Trong mô hình này, ứng dụng hoặc thiết bị có một giá trị tin cậy được phân phối trước. Khi kết nối, nó so sánh chứng chỉ hoặc khóa nhận được với giá trị đã cấu hình. Nếu khớp và các điều kiện bổ sung đạt, kết nối được chấp nhận.

Pinning có thể hữu ích khi:

- Một nhóm thiết bị nhỏ giao tiếp với một dịch vụ cố định.
- Một thiết bị được cấp phát trước khóa của máy chủ hoặc CA nội bộ.
- Môi trường có yêu cầu tin cậy chặt và có quy trình luân chuyển khóa rõ ràng.
- Tổ chức kiểm soát được cả hai đầu và có thể phân phối cấu hình tin cậy an toàn.

Tuy nhiên, pinning có rủi ro vận hành:

- Khi khóa hoặc chứng chỉ thay đổi, cấu hình pin cũ có thể khiến kết nối hợp lệ bị từ chối.
- Nếu khóa bị lộ mà không có cơ chế thay thế, bên tấn công có thể tiếp tục giả mạo danh tính đã pin.
- Nếu pin được phân phối qua kênh không đáng tin cậy, kẻ tấn công có thể thay giá trị pin ngay từ đầu.
- Pinning quá rộng hoặc quá hẹp đều có thể tạo ra lỗi xác minh.

Cần có kế hoạch dự phòng và luân chuyển. Một số thiết kế duy trì đồng thời pin hiện tại và pin kế tiếp, hoặc pin khóa CA thay vì một chứng chỉ đầu cuối cụ thể. Lựa chọn nào phù hợp phụ thuộc mô hình đe dọa và khả năng quản trị.

Pinning không phải lý do để bỏ qua mọi kiểm tra. Tùy thiết kế, vẫn cần xác minh thời hạn, mục đích sử dụng, danh tính, trạng thái thu hồi hoặc các ràng buộc khác. Nếu chính sách cố ý bỏ qua một kiểm tra, quyết định đó cần được ghi nhận và đánh giá rủi ro.

## 8. Trust On First Use (TOFU) và rủi ro lúc thiết lập ban đầu

Trust On First Use (TOFU) là mô hình trong đó bên nhận ghi nhớ khóa hoặc chứng chỉ quan sát được ở lần kết nối đầu tiên, rồi cảnh báo nếu giá trị đó thay đổi ở những lần sau.

TOFU có thể phù hợp trong một số môi trường hạn chế khi không có CA hoặc kênh phân phối khóa thuận tiện. Tuy nhiên, nó có một điểm yếu quan trọng: nếu lần kết nối đầu tiên bị kẻ tấn công kiểm soát, bên nhận có thể ghi nhớ khóa của kẻ tấn công như khóa đúng.

Ví dụ:

1. Thiết bị mới kết nối tới một máy chủ chưa từng gặp.
2. Thiết bị nhận một chứng chỉ tự ký và lưu fingerprint.
3. Ở lần kết nối sau, thiết bị kiểm tra fingerprint có thay đổi hay không.
4. Nếu kẻ tấn công đã can thiệp ở lần đầu, thiết bị có thể tiếp tục tin khóa giả đã ghi nhớ.

TOFU phát hiện được thay đổi sau lần thiết lập ban đầu, nhưng không tự xác thực lần đầu tiên. Để giảm rủi ro, có thể xác minh fingerprint qua kênh độc lập ở lần đầu, dùng mã ghép nối có xác thực, hoặc dùng cơ chế cấp phát thiết bị đáng tin cậy.

Khi khóa thay đổi, hệ thống cần quy trình xác nhận thay đổi hợp lệ. Không nên tự động chấp nhận khóa mới chỉ vì máy chủ thông báo rằng khóa cũ đã hết hạn hoặc đã được thay thế.

## 9. Vai trò của chuỗi chứng thực và việc kiểm tra đường dẫn

Trong PKI phân cấp, bên xác minh xây dựng một đường dẫn từ chứng chỉ đầu cuối đến trust anchor. Quá trình này không chỉ kiểm tra từng chữ ký; nó còn kiểm tra các ràng buộc và chính sách trên toàn bộ đường dẫn.

Ví dụ:

```
Chứng chỉ dịch vụ
      |
      | được ký bởi
      v
CA trung gian
      |
      | được ký bởi
      v
CA gốc đã được cấu hình tin cậy
```

Một quy trình xác minh đường dẫn thường cần kiểm tra:

- Chữ ký của mỗi chứng chỉ con bằng khóa công khai của bên phát hành tương ứng.
- Basic Constraints để xác định chứng chỉ nào được phép làm CA.
- Key Usage và Extended Key Usage để xác nhận mục đích sử dụng.
- Name Constraints và giới hạn đường dẫn nếu có.
- Thời hạn hiệu lực của từng chứng chỉ theo thời điểm đánh giá.
- Trạng thái thu hồi theo chính sách.
- Các extension critical và chính sách chứng chỉ.
- Danh tính của chứng chỉ đầu cuối so với định danh mà ứng dụng mong đợi.

Trust anchor là đầu vào tin cậy của quá trình này. Nhiều bộ xác minh không cần kiểm tra chữ ký tự ký của chứng chỉ gốc như một chứng chỉ con trong đường dẫn; nó đã được tin cậy từ cấu hình. Việc kiểm tra chữ ký tự ký của root có thể hữu ích để phát hiện hỏng dữ liệu, nhưng không thay thế việc xác minh nguồn gốc của trust anchor.

### Một đường dẫn hợp lệ không tự động có nghĩa mọi giao dịch đều hợp lệ

Ngay cả khi đường dẫn chứng thực đến trust anchor hợp lệ, ứng dụng vẫn cần kiểm tra mục đích và ngữ cảnh. Ví dụ, một chứng chỉ có thể thuộc CA tin cậy nhưng không chứa tên máy chủ cần truy cập, hoặc có EKU không cho phép xác thực máy chủ. Niềm tin vào CA không có nghĩa là chấp nhận mọi chứng chỉ mà CA đó có thể phát hành cho mọi mục đích.

## 10. Chứng chỉ tự ký trong PKI riêng

Một tổ chức có thể vận hành PKI riêng để xác thực máy chủ nội bộ, thiết bị, người dùng hoặc workload. Trong trường hợp này, tổ chức có thể tự tạo CA gốc và ký chứng chỉ cho các thực thể trực thuộc.

Mô hình tổng quát:

1. Tổ chức tạo một CA gốc và bảo vệ khóa riêng của CA.
2. Chứng chỉ CA gốc được xác minh và phân phối đến các bên tham gia qua quy trình quản trị tin cậy.
3. CA gốc ký chứng chỉ cho một hoặc nhiều CA trung gian.
4. CA trung gian cấp chứng chỉ đầu cuối theo chính sách.
5. Bên xác minh xây dựng chuỗi chứng thực đến CA gốc đã được cấu hình tin cậy.

Việc sử dụng CA nội bộ không làm giảm yêu cầu bảo vệ khóa. Nếu khóa riêng CA gốc bị lộ, kẻ tấn công có thể tạo chứng chỉ giả trong phạm vi mà các bên tin cậy CA đó. Vì vậy, khóa gốc thường được bảo vệ chặt, hạn chế sử dụng trực tiếp và có quy trình phê duyệt khi ký hoặc cấp phát CA trung gian.

### Phân phối trust anchor

Các bên tham gia phải nhận đúng chứng chỉ hoặc khóa công khai gốc. Tổ chức có thể dùng hệ thống quản lý cấu hình, quy trình cấp phát thiết bị, kênh quản trị có xác thực hoặc phương thức phân phối an toàn khác.

Không nên yêu cầu người dùng tự tải chứng chỉ gốc từ một nguồn không được xác thực rồi cài đặt chỉ vì tên CA có vẻ quen thuộc. Cần xác minh fingerprint, nguồn phát hành và thẩm quyền phê duyệt trước khi đưa nó vào kho tin cậy.

### Phân tách môi trường

Tổ chức nên cân nhắc các trust domain riêng cho môi trường phát triển, kiểm thử, tiền sản xuất và sản xuất. Chứng chỉ tự ký phục vụ thử nghiệm không nên được đưa vào kho tin cậy sản xuất nếu không qua quy trình đánh giá và phê duyệt. Việc phân tách giúp giảm nguy cơ một khóa hoặc CA thử nghiệm được dùng để giả mạo danh tính trong môi trường quan trọng.

## 11. Chứng chỉ tự ký trong môi trường phát triển và kiểm thử

Chứng chỉ tự ký thường thuận tiện trong môi trường phát triển vì có thể tạo nhanh mà không cần phụ thuộc CA công khai. Chúng có thể dùng để kiểm tra cấu hình giao thức, thử nghiệm quy trình xác minh hoặc mô phỏng thiết bị.

Tuy nhiên, cần phân biệt ba cách sử dụng:

| Cách sử dụng | Đặc điểm | Điều kiện chấp nhận |
|---|---|---|
| Chỉ dùng trong kiểm thử cô lập | Không đại diện cho danh tính sản xuất | Môi trường phải cô lập và dữ liệu thử nghiệm không được coi là tin cậy sản xuất |
| Cài CA thử nghiệm vào trust store riêng | Nhiều chứng chỉ thử nghiệm có thể được CA nội bộ ký | Trust store chỉ áp dụng cho môi trường thử nghiệm; khóa CA được quản lý |
| Tin trực tiếp chứng chỉ đầu cuối tự ký | Bên xác minh chấp nhận một chứng chỉ hoặc khóa cụ thể | Phải xác minh fingerprint/khóa qua kênh độc lập và có kế hoạch thay thế |

Một rủi ro phổ biến là bỏ qua lỗi xác minh chứng chỉ trong môi trường thử nghiệm rồi vô tình giữ nguyên cấu hình đó khi triển khai. Điều này làm mất khả năng phát hiện máy chủ giả mạo hoặc kết nối sai danh tính. Quy trình phát hành cần kiểm tra rằng các xác minh bảo mật được bật và trust store sản xuất chỉ chứa các điểm neo được phê duyệt.

## 12. Các kiểm tra cần thực hiện trước khi tin cậy

Trước khi đưa một chứng chỉ tự ký vào chính sách tin cậy, cần đánh giá cả nguồn gốc khóa, nội dung chứng chỉ và mục đích sử dụng.

| Hạng mục | Câu hỏi cần trả lời |
|---|---|
| Nguồn gốc | Ai tạo chứng chỉ và ai có quyền phê duyệt việc tin cậy? |
| Fingerprint | Giá trị fingerprint được xác nhận qua kênh độc lập nào? |
| Subject | Danh tính trong chứng chỉ có đúng với thực thể mong đợi không? |
| Issuer | Chứng chỉ tự ký hay chỉ self-issued? Khóa ký có đúng là khóa trong chứng chỉ không? |
| Khóa công khai | Thuật toán, tham số và kích thước khóa có đáp ứng chính sách không? |
| Thời hạn | notBefore và notAfter có phù hợp với vòng đời dự kiến không? |
| Basic Constraints | Chứng chỉ có được phép làm CA không? |
| Key Usage và EKU | Khóa có được phép dùng cho đúng mục đích không? |
| SAN | DNS, IP, URI hoặc email có khớp định danh tham chiếu không? |
| Chuỗi tin cậy | Có trust anchor được cấu hình và đường dẫn phù hợp không? |
| Thu hồi | Có cơ chế xử lý khi khóa hoặc chứng chỉ bị lộ hay cần hủy không? |
| Quản trị | Ai được cài, thay thế hoặc xóa trust anchor? |

Một chứng chỉ có thể tự xác minh chữ ký nhưng vẫn phải bị từ chối nếu sai danh tính, sai mục đích, dùng thuật toán không được chấp nhận hoặc không có nguồn gốc tin cậy. Việc đánh giá phải dựa trên toàn bộ chính sách, không dựa trên một chỉ báo đơn lẻ.

## 13. Thu hồi và thay thế điểm neo tin cậy

Niềm tin đã thiết lập cần được quản lý trong suốt vòng đời. Một CA gốc hoặc khóa được pin có thể phải bị loại bỏ khi:

- Khóa riêng bị lộ hoặc nghi ngờ bị lộ.
- Thuật toán hoặc kích thước khóa không còn đáp ứng chính sách.
- CA không còn được phép phát hành chứng chỉ.
- Tổ chức thay đổi miền tin cậy hoặc cơ cấu quản trị.
- Chứng chỉ gốc hết hạn hoặc cần thay thế theo kế hoạch.
- Có sai sót trong quy trình cấp phát hoặc xác minh danh tính.

Thu hồi một chứng chỉ đầu cuối và loại bỏ một trust anchor là hai hoạt động khác nhau. CRL hoặc OCSP thường cung cấp trạng thái thu hồi của chứng chỉ theo cơ chế PKI. Trust anchor lại được quản lý qua kho tin cậy và chính sách của bên xác minh. Không nên giả định rằng một CA gốc bị xóa khỏi kho tin cậy sẽ tự động được xử lý chỉ bằng cách phát hành CRL.

Quy trình thay thế trust anchor nên có giai đoạn chuyển tiếp:

1. Tạo và bảo vệ khóa gốc mới.
2. Xác minh fingerprint và phê duyệt khóa mới.
3. Phân phối trust anchor mới qua kênh tin cậy.
4. Cấu hình các bên xác minh chấp nhận khóa mới.
5. Chuyển dần việc cấp phát chứng chỉ sang chuỗi mới.
6. Theo dõi việc chuyển đổi và xử lý thiết bị chưa cập nhật.
7. Loại bỏ trust anchor cũ theo kế hoạch, hoặc khẩn cấp nếu có sự cố.

Khi nghi ngờ khóa gốc bị xâm phạm, việc chuyển đổi cần ưu tiên ngăn chứng chỉ giả được chấp nhận. Tổ chức phải đánh giá phạm vi ảnh hưởng, xác định các chứng chỉ và hệ thống phụ thuộc, thu hồi hoặc thay thế khóa theo chính sách và lưu lại bằng chứng phục vụ điều tra.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Coi chữ ký tự ký hợp lệ là bằng chứng danh tính | Chấp nhận khóa do bất kỳ ai tạo ra | Xác minh danh tính và fingerprint qua kênh độc lập |
| Cài mọi chứng chỉ tự ký vào trust store | Mở rộng miền tin cậy ngoài kiểm soát | Chỉ cài trust anchor được phê duyệt |
| Nhầm self-issued với self-signed | Đọc sai quan hệ khóa ký và đường dẫn | Kiểm tra chữ ký thực tế bằng khóa tương ứng |
| Coi chứng chỉ đầu cuối tự ký là CA | Cho phép sử dụng sai mục đích hoặc xây dựng chuỗi sai | Kiểm tra Basic Constraints và Key Usage |
| Tin root vì Subject và Issuer giống nhau | Tin một chứng chỉ tự tạo có tên giống CA | Xác minh khóa gốc ngoài băng và quản trị trust store |
| Lấy fingerprint cùng kênh với chứng chỉ | Kẻ tấn công có thể thay cả hai | Dùng kênh xác thực độc lập |
| Bỏ qua tên SAN vì đã pin chứng chỉ | Có thể gắn khóa đúng với ngữ cảnh định danh sai | Quy định rõ pin xác thực khóa nào và mục đích nào |
| Dùng TOFU mà không bảo vệ lần đầu | Ghi nhớ khóa của kẻ tấn công | Xác minh lần đầu qua kênh độc lập |
| Không có kế hoạch luân chuyển | Thay khóa gây gián đoạn hoặc giữ khóa lộ quá lâu | Lập kế hoạch chuyển tiếp và khôi phục |
| Dùng CA thử nghiệm trong sản xuất | Mở rộng niềm tin từ môi trường thử nghiệm | Tách trust store và quy trình phê duyệt |

## 15. Tình huống luyện tập

**Tình huống 1: Chứng chỉ tự ký có Subject là tên miền của tổ chức**

Một máy chủ gửi chứng chỉ tự ký có Subject là `portal.example.invalid`. Chữ ký trên chứng chỉ tự xác minh thành công. Người dùng có thể kết luận máy chủ thuộc tổ chức sở hữu tên miền đó không?

Không. Chữ ký chỉ cho biết chứng chỉ phù hợp với khóa đã dùng để ký. Người dùng cần một cơ chế tin cậy độc lập để xác minh khóa đó thuộc về máy chủ mong đợi, đồng thời phải kiểm tra tên định danh và mục đích sử dụng.

**Tình huống 2: CA gốc tự ký được phân phối qua kênh không xác thực**

Một quản trị viên tải chứng chỉ CA gốc và fingerprint từ cùng một máy chủ chưa xác thực rồi cài chứng chỉ vào kho tin cậy. Việc fingerprint khớp có đủ an toàn không?

Không. Nếu kẻ tấn công thay cả chứng chỉ và fingerprint, phép so sánh vẫn khớp. Fingerprint cần được xác nhận qua kênh độc lập, có xác thực và được phê duyệt trước khi cài trust anchor.

**Tình huống 3: Chứng chỉ đầu cuối tự ký được pin**

Một thiết bị được cấu hình sẵn fingerprint của chứng chỉ máy chủ. Khi kết nối, chứng chỉ nhận được có fingerprint trùng với giá trị đã cấu hình. Điều đó có thể thiết lập niềm tin không?

Có thể, nếu fingerprint đã được xác minh và phân phối an toàn, chính sách pinning xác định rõ danh tính/mục đích, và các kiểm tra bổ sung cần thiết được thực hiện. Đây là tin cậy trực tiếp vào khóa hoặc chứng chỉ cụ thể, không biến chứng chỉ đầu cuối thành CA.

**Tình huống 4: Chứng chỉ self-issued nhưng không self-signed**

Một chứng chỉ có Subject và Issuer giống nhau, nhưng chữ ký xác minh được bằng khóa công khai của một CA khác. Có thể gọi nó là chứng chỉ tự ký không?

Không. Tên Subject và Issuer giống nhau cho thấy nó self-issued. Để là self-signed, chữ ký phải được tạo bằng khóa riêng tương ứng với khóa công khai trong chính chứng chỉ.

**Tình huống 5: Chứng chỉ tự ký dùng trong môi trường thử nghiệm**

Một nhóm phát triển cài chứng chỉ tự ký vào kho tin cậy riêng của môi trường kiểm thử. Sau đó họ triển khai cùng cấu hình sang môi trường sản xuất. Có vấn đề gì?

Có. Trust anchor thử nghiệm có thể mở rộng miền tin cậy sản xuất ngoài chính sách. Cần tách trust store theo môi trường, kiểm tra cấu hình trước triển khai và chỉ đưa CA hoặc khóa đã được phê duyệt vào môi trường sản xuất.

**Tình huống 6: Khóa được pin đã bị thay thế**

Một máy chủ thay chứng chỉ tự ký vì khóa cũ hết hạn. Thiết bị khách thấy fingerprint mới và tự động chấp nhận để tránh gián đoạn. Đây có phải cách xử lý phù hợp không?

Không nên tự động chấp nhận. Thay khóa là một thay đổi về danh tính mật mã. Cần xác minh fingerprint mới qua kênh tin cậy hoặc quy trình luân chuyển khóa đã được phê duyệt, sau đó cập nhật pin theo kế hoạch.

## 16. Quy trình ra quyết định

Khi gặp một chứng chỉ tự ký, hãy đi theo trình tự:

1. **Xác định loại chứng chỉ:** đây là CA gốc, CA trung gian hay chứng chỉ đầu cuối?
2. **Kiểm tra chữ ký:** chữ ký có tự xác minh bằng khóa trong chứng chỉ hay được ký bởi một khóa khác?
3. **Xác định nguồn tin cậy:** khóa công khai hoặc fingerprint được nhận qua kênh nào?
4. **Xác minh danh tính:** Subject, SAN và định danh tham chiếu có khớp với thực thể cần xác thực không?
5. **Kiểm tra mục đích:** Basic Constraints, Key Usage, EKU và các extension có cho phép cách sử dụng dự kiến không?
6. **Kiểm tra thời hạn và thuật toán:** chứng chỉ và khóa có đáp ứng chính sách hiện hành không?
7. **Chọn mô hình tin cậy:** PKI phân cấp, trust anchor được quản trị, pinning hoặc TOFU có xác minh lần đầu.
8. **Cấu hình đúng phạm vi:** chỉ cài hoặc pin khóa đã được phê duyệt, giới hạn quyền thay đổi và ghi lại bằng chứng.
9. **Quản lý vòng đời:** có kế hoạch giám sát, thu hồi, luân chuyển và thay thế khóa.

Chứng chỉ tự ký không tự động trở thành điểm neo tin cậy. Chữ ký tự xác minh chỉ kiểm tra mối liên hệ mật mã giữa nội dung chứng chỉ và khóa công khai bên trong. Để tin cậy một danh tính, bên xác minh cần thiết lập nguồn gốc khóa qua một kênh đáng tin cậy, áp dụng chính sách phù hợp và quản lý điểm neo tin cậy trong suốt vòng đời.
