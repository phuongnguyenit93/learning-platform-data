# Cấp phát, phân phối và đối chiếu chứng chỉ với khóa cùng chuỗi CA

Một chứng chỉ số chỉ có ích khi nó được cấp cho đúng danh tính, chứa đúng khóa công khai, được phân phối đến đúng chủ thể và có thể được xác minh qua một chuỗi CA được chấp nhận. Các bước này liên kết với nhau nhưng có trách nhiệm khác nhau. CA xác minh yêu cầu và ký chứng chỉ; chủ thể giữ khóa riêng tương ứng; bên sử dụng kiểm tra chứng chỉ và chuỗi phát hành; hệ thống vận hành bảo đảm chứng chỉ, khóa và cấu hình được cài đặt đồng bộ.

Một lỗi ở bất kỳ bước nào cũng có thể làm xác thực thất bại hoặc tạo ra rủi ro giả mạo. Ví dụ, chứng chỉ có thể được CA ký hợp lệ nhưng chứa khóa công khai không tương ứng với khóa riêng mà máy chủ đang sử dụng. Một chứng chỉ có thể khớp khóa nhưng thiếu CA trung gian cần thiết để xây dựng đường dẫn. Một chuỗi có thể kết thúc ở CA gốc hợp lệ nhưng chứng chỉ vẫn sai tên, sai mục đích hoặc đã hết hạn.

Bài học trình bày quy trình cấp phát, phân phối và đối chiếu theo nguyên tắc PKI tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai. Nội dung áp dụng cho chứng chỉ máy chủ, người dùng, thiết bị, workload và các danh tính khác.

## 1. Phân biệt chứng chỉ, khóa riêng và chuỗi CA

Trước khi triển khai quy trình, cần phân biệt ba thành phần thường được truyền hoặc lưu cùng nhau nhưng có vai trò khác nhau.

**Chứng chỉ chủ thể (end-entity certificate)** là dữ liệu được CA ký, liên kết một danh tính hoặc tập thuộc tính với khóa công khai. Chứng chỉ thường chứa tên chủ thể, khóa công khai, thông tin bên phát hành, thời hạn hiệu lực, số sê-ri và các phần mở rộng như SAN, Key Usage, Extended Key Usage. Chứng chỉ không chứa khóa riêng của chủ thể.

**Khóa riêng (private key)** là bí mật cho phép chủ thể thực hiện thao tác mật mã tương ứng với khóa công khai trong chứng chỉ. Chủ thể phải giữ quyền kiểm soát khóa riêng theo chính sách. Khóa riêng có thể được bảo vệ trong kho khóa, phần cứng bảo mật hoặc cơ chế quản lý phù hợp; việc phân phối chứng chỉ không phải là lý do để gửi khóa riêng cho CA hoặc bên xác thực.

**Chuỗi chứng chỉ (certificate chain/path)** gồm chứng chỉ chủ thể và các chứng chỉ CA trung gian cần thiết để nối đến một điểm neo tin cậy được bên xác thực chấp nhận. Chuỗi cung cấp các liên kết chữ ký giữa khóa công khai của chủ thể và cơ sở tin cậy. Chứng chỉ CA gốc hoặc trust anchor thường được cấu hình riêng trong kho tin cậy của bên xác thực.

| Thành phần | Nội dung chính | Vai trò | Có cần giữ bí mật? |
|---|---|---|---|
| Chứng chỉ chủ thể | Danh tính, khóa công khai, chữ ký CA và thuộc tính | Liên kết danh tính với khóa công khai | Thường không; tính xác thực và toàn vẹn cần được bảo vệ |
| Khóa riêng chủ thể | Bí mật mật mã tương ứng với khóa công khai | Chứng minh quyền kiểm soát khóa, ký hoặc thực hiện thao tác được phép | Có, phải được bảo vệ nghiêm ngặt |
| Chứng chỉ CA trung gian | Khóa công khai và thông tin CA được CA cấp cao hơn ký | Nối chứng chỉ chủ thể lên cấp CA cao hơn | Thường không; cần xác minh chữ ký và phạm vi |
| Điểm neo tin cậy | Khóa hoặc chứng chỉ gốc được cấu hình làm cơ sở tin cậy | Kết thúc đường dẫn xác minh theo chính sách | Thông tin có thể công khai, nhưng việc phân phối và cấu hình phải được bảo vệ |

Không nên gọi toàn bộ các tệp được cài cùng nhau là “chứng chỉ” rồi bỏ qua vai trò riêng của từng thành phần. Việc xác định chính xác thành phần nào đang thiếu giúp chẩn đoán lỗi và tránh khắc phục bằng cách nới lỏng kiểm tra bảo mật.

## 2. Vòng đời cấp phát ở mức tổng quát

Quy trình thường bắt đầu từ một nhu cầu danh tính và kết thúc khi chứng chỉ được cài đặt, kiểm tra và quản lý trong suốt thời hạn sử dụng.

```text
Xác định danh tính và mục đích
             |
             v
Chọn hồ sơ chứng chỉ được phép
             |
             v
Tạo cặp khóa và giữ khóa riêng
             |
             v
Tạo yêu cầu cấp chứng chỉ (CSR)
             |
             v
CA xác minh yêu cầu và quyền cấp phát
             |
             v
CA phát hành chứng chỉ đã ký
             |
             v
Phân phối chứng chỉ và CA trung gian
             |
             v
Đối chiếu chứng chỉ với khóa riêng
             |
             v
Xác minh chuỗi CA và chính sách
             |
             v
Cài đặt, kiểm thử và ghi nhận vòng đời
```

Mỗi bước cần có đầu vào, đầu ra và bên chịu trách nhiệm. Việc chia nhỏ giúp phát hiện lỗi trước khi chứng chỉ được đưa vào sử dụng và giúp điều tra khi xác thực không thành công.

## 3. Tạo cặp khóa và bảo vệ khóa riêng

Thông thường, chủ thể hoặc hệ thống quản lý khóa tạo cặp khóa trước khi gửi yêu cầu cấp chứng chỉ. Khóa riêng được giữ trong miền kiểm soát của chủ thể; khóa công khai được đưa vào yêu cầu cấp chứng chỉ. CA không cần nhận khóa riêng để phát hành chứng chỉ.

### Tạo khóa trong miền kiểm soát của chủ thể

Việc tạo khóa cần sử dụng cơ chế ngẫu nhiên mật mã và loại khóa, tham số đáp ứng chính sách hiện hành. Khóa riêng phải được bảo vệ ngay từ thời điểm tạo. Tùy mức rủi ro, khóa có thể được tạo và giữ trong kho khóa được kiểm soát, thiết bị bảo mật phần cứng hoặc môi trường bảo vệ tương đương.

Các quyết định cần được xác định trước:

- Ai hoặc thành phần nào được phép yêu cầu thao tác ký hay xác thực bằng khóa?
- Khóa có được phép xuất ra khỏi môi trường bảo vệ hay không?
- Có cần sao lưu hoặc cơ chế khôi phục không, và ai được quyền thực hiện?
- Khóa được dùng cho một mục đích hay nhiều mục đích?
- Khi chủ thể thay đổi, thiết bị bị mất hoặc khóa bị nghi ngờ lộ, ai có thể vô hiệu hóa quyền sử dụng?
- Thời hạn và chu kỳ luân chuyển khóa được xác định theo rủi ro nào?

Không đưa khóa riêng vào yêu cầu cấp chứng chỉ, email, kho mã nguồn, nhật ký, hệ thống hỗ trợ hoặc kênh phân phối chứng chỉ. Nếu khóa riêng bị gửi nhầm cho CA hoặc bên thứ ba, cần xem đó là sự cố bảo mật và đánh giá việc thay khóa, không tiếp tục coi khóa là bí mật chỉ vì người nhận cam kết không sử dụng.

### Tái sử dụng hay tạo khóa mới

Một yêu cầu gia hạn có thể dùng lại cặp khóa hiện tại hoặc tạo cặp khóa mới. Lựa chọn phụ thuộc vào hồ sơ, mức rủi ro, khả năng vận hành và chính sách mật mã. Tạo khóa mới giúp giảm thời gian sử dụng của khóa cũ và hỗ trợ ứng phó khi khóa có nguy cơ bị lộ; dùng lại khóa có thể đơn giản hóa chuyển đổi nhưng kéo dài mức phụ thuộc vào bí mật hiện tại.

Không nên tự động tái sử dụng khóa chỉ vì chứng chỉ mới có cùng danh tính. Cũng không nên luân chuyển khóa mà không có kế hoạch cập nhật mọi thành phần đang sử dụng khóa đó. Quyết định cần được ghi nhận để chứng chỉ, khóa và cấu hình cài đặt luôn được liên kết đúng.

## 4. CSR và bằng chứng kiểm soát khóa

Yêu cầu ký chứng chỉ (Certificate Signing Request, CSR) là dữ liệu do chủ thể gửi cho CA để đề nghị phát hành chứng chỉ. CSR thường chứa khóa công khai, thông tin chủ thể hoặc thuộc tính được yêu cầu, cùng chữ ký tạo bằng khóa riêng tương ứng.

Chữ ký trên CSR giúp CA kiểm tra rằng người tạo yêu cầu có khả năng sử dụng khóa riêng tương ứng với khóa công khai được gửi trong CSR tại thời điểm tạo yêu cầu. Đây là **bằng chứng kiểm soát khóa (proof of possession)**. Nó không tự chứng minh người yêu cầu là chủ sở hữu hợp pháp của tên miền, tài khoản, thiết bị hoặc tổ chức ghi trong yêu cầu.

CA phải xác minh danh tính và quyền yêu cầu độc lập theo chính sách đăng ký. Ví dụ, một CSR có thể được ký đúng bằng khóa riêng nhưng yêu cầu tên DNS mà người gửi không kiểm soát. Chữ ký CSR không cấp quyền sở hữu tên đó.

### Các bước xử lý CSR

1. Chủ thể tạo hoặc chọn cặp khóa phù hợp với hồ sơ.
2. Chủ thể tạo CSR chứa khóa công khai và các thuộc tính được phép yêu cầu.
3. CSR được ký bằng khóa riêng tương ứng.
4. CA xác minh chữ ký CSR và kiểm tra cấu trúc, thuật toán, độ mạnh khóa.
5. CA xác minh danh tính, quyền đối với tên hoặc tài sản, và thẩm quyền của người yêu cầu.
6. CA áp dụng hồ sơ chứng chỉ, loại bỏ hoặc thay thế các thuộc tính không được phép.
7. CA phát hành chứng chỉ chứa khóa công khai đã được chấp nhận và các thuộc tính được phê duyệt.

Không nên mặc định CA phải sao chép nguyên trạng mọi trường trong CSR. CA có trách nhiệm quyết định những thuộc tính nào được phép xuất hiện trong chứng chỉ theo hồ sơ và bằng chứng xác minh. Những trường do người yêu cầu tự khai có thể cần được kiểm tra, chuẩn hóa hoặc bỏ qua.

## 5. CA xác minh và phát hành chứng chỉ

CA là thành phần có thẩm quyền ký chứng chỉ trong phạm vi chính sách được giao. Trước khi phát hành, CA hoặc quy trình đăng ký liên quan cần kiểm tra rằng yêu cầu phù hợp với hồ sơ và người yêu cầu có quyền nhận danh tính được đề nghị.

### Xác minh danh tính và quyền yêu cầu

Mức xác minh phụ thuộc vào loại chủ thể và hậu quả nếu cấp sai:

- Với tên miền hoặc máy chủ, cần kiểm tra quyền kiểm soát tên hoặc thẩm quyền quản lý dịch vụ.
- Với người dùng, cần liên kết yêu cầu với danh tính đã được xác minh và tài khoản đủ điều kiện.
- Với thiết bị, cần xác nhận thiết bị thuộc danh mục hoặc miền quản trị được phép.
- Với workload, cần xác minh workload đã được đăng ký và người hoặc hệ thống yêu cầu có quyền đại diện cho nó.
- Với CA trung gian, cần có phê duyệt riêng và kiểm tra phạm vi phát hành, khả năng bảo vệ khóa cùng các ràng buộc.

CA cần kiểm tra loại chứng chỉ, tên, namespace, mục đích, khóa và thời hạn theo hồ sơ. Các yêu cầu đặc quyền hoặc có phạm vi rộng có thể cần phê duyệt nhiều bên hoặc quy trình xác minh tăng cường.

### Nội dung chứng chỉ được phát hành

Chứng chỉ được CA tạo ra thường chứa khóa công khai từ CSR đã được xác minh, danh tính được phê duyệt, thông tin CA phát hành, số sê-ri duy nhất trong phạm vi CA, thời hạn hiệu lực, thuật toán chữ ký và các phần mở rộng theo hồ sơ.

CA ký phần nội dung chứng chỉ cần được bảo vệ. Bên nhận sau này sẽ kiểm tra chữ ký bằng khóa công khai của CA phát hành. Nếu nội dung chứng chỉ bị sửa đổi sau khi ký, chữ ký phải không còn hợp lệ theo giả định an toàn của thuật toán.

Các thông tin như Authority Key Identifier (AKI), Subject Key Identifier (SKI), điểm phân phối CRL hoặc thông tin truy cập CA có thể hỗ trợ xây dựng đường dẫn và kiểm tra trạng thái. Chúng là thông tin hỗ trợ; bản thân một định danh AKI/SKI không chứng minh CA được tin cậy. Trust anchor và chính sách của bên xác thực vẫn phải được kiểm tra riêng.

### Kiểm tra sau phát hành

Sau khi tạo chứng chỉ, CA hoặc hệ thống cấp phát cần đối chiếu chứng chỉ thực tế với yêu cầu và hồ sơ:

- Khóa công khai trong chứng chỉ đúng là khóa đã được phê duyệt từ CSR.
- Danh tính và SAN không bị thêm, thiếu hoặc thay đổi ngoài quyết định phê duyệt.
- KU, EKU, Basic Constraints và các phần mở rộng khác đúng hồ sơ.
- Thời hạn và số sê-ri hợp lệ theo chính sách.
- Chứng chỉ được ký bởi CA dự kiến và thuật toán đáp ứng chính sách.
- Thông tin trạng thái và đường dẫn phát hành được công bố theo yêu cầu.

Kiểm tra sau phát hành giúp phát hiện sai cấu hình CA, sai ánh xạ yêu cầu hoặc lỗi trong quy trình phát hành trước khi chứng chỉ được cài đặt.

## 6. Phân phối chứng chỉ và chuỗi CA

Sau khi phát hành, chứng chỉ cần được chuyển đến đúng chủ thể hoặc hệ thống sử dụng. Chứng chỉ và khóa riêng có yêu cầu phân phối khác nhau: chứng chỉ chứa khóa công khai và thường có thể được chia sẻ; khóa riêng phải được bảo vệ và ở lại trong miền kiểm soát của chủ thể.

### Thành phần thường cần phân phối

| Thành phần | Nơi nhận điển hình | Cách xử lý |
|---|---|---|
| Chứng chỉ chủ thể | Máy chủ, người dùng, thiết bị hoặc workload được cấp | Phân phối qua kênh có xác thực và kiểm tra tính toàn vẹn |
| Chứng chỉ CA trung gian | Chủ thể cài đặt hoặc bên xác thực cần xây dựng đường dẫn | Cung cấp đủ chứng chỉ trung gian cần thiết theo chuỗi phát hành |
| Điểm neo gốc | Bên xác thực hoặc hệ thống quản trị kho tin cậy | Phân phối và phê duyệt qua kênh quản trị tin cậy; không tự tin cậy chỉ vì nhận kèm chứng chỉ |
| Khóa riêng | Không phân phối cùng chứng chỉ; được giữ trong kho khóa của chủ thể | Bảo vệ, giới hạn quyền sử dụng và không gửi cho CA |
| Thông tin thu hồi | Bên xác thực hoặc thành phần kiểm tra trạng thái | Công bố và cập nhật qua cơ chế trạng thái phù hợp |

Một máy chủ có thể cần chứng chỉ chủ thể cùng các CA trung gian để gửi cho bên kết nối. Bên kết nối thường đã có điểm neo gốc trong kho tin cậy. Không nên dựa vào việc máy chủ gửi kèm chứng chỉ gốc để tạo niềm tin; bên xác thực phải có cơ sở tin cậy được cấu hình độc lập.

### Bảo vệ kênh phân phối

Kênh phân phối cần xác thực người gửi, bảo vệ tính toàn vẹn và bảo đảm chứng chỉ đến đúng đối tượng. Chứng chỉ thường không cần giữ bí mật, nhưng việc gửi nhầm chứng chỉ hoặc thay thế chứng chỉ có thể gây lỗi hoặc làm thay đổi danh tính được sử dụng. Với khóa riêng, nếu có quy trình cấp phát tập trung đặc biệt cần chuyển khóa, phải có thiết kế bảo vệ, xác thực, kiểm soát quyền và kiểm toán riêng; không xem đó là bước mặc định của việc phát hành chứng chỉ.

Đối với thiết bị hoặc workload, phân phối có thể gắn với quy trình đăng ký và cấp quyền quản lý. Với người dùng, chứng chỉ có thể được cài qua kênh quản trị danh tính hoặc thiết bị đã xác thực. Với dịch vụ, cấu hình cần xác định rõ chứng chỉ, khóa và chuỗi CA thuộc đúng môi trường, đúng tên dịch vụ và đúng phiên bản.

## 7. Đối chiếu chứng chỉ với khóa riêng

Đây là bước quan trọng để chắc chắn chủ thể đang sử dụng đúng khóa riêng tương ứng với khóa công khai được CA chứng nhận. Một chứng chỉ được ký hợp lệ vẫn không thể dùng để chứng minh quyền kiểm soát nếu hệ thống cài nhầm khóa riêng.

### Đối chiếu bằng khóa công khai

Từ khóa riêng, hệ thống có thể xác định khóa công khai tương ứng theo cơ chế mật mã. Khóa công khai đó phải khớp với Subject Public Key Info (SPKI) trong chứng chỉ. Việc so khớp cần sử dụng biểu diễn khóa được chuẩn hóa hoặc dấu vân tay mật mã trên cùng một biểu diễn, không so sánh tên tệp, tên bí danh hoặc chuỗi hiển thị tùy ý.

Về mặt khái niệm:

```text
Khóa riêng đang được cài đặt
          |
          v
Xác định khóa công khai tương ứng
          |
          v
Đọc khóa công khai trong chứng chỉ
          |
          v
So sánh hai khóa công khai
          |
     +----+----+
     |         |
     v         v
   Khớp     Không khớp
     |         |
     v         v
Có thể dùng  Dừng cài đặt và điều tra
đúng cặp khóa  nguồn chứng chỉ/khóa
```

Nếu khóa công khai khớp, điều đó cho thấy chứng chỉ và khóa riêng thuộc cùng một cặp khóa theo quan hệ mật mã. Bước này chưa chứng minh chứng chỉ được tin cậy, danh tính đúng hoặc khóa riêng chưa bị lộ; các điều kiện đó cần được kiểm tra riêng.

### Đối chiếu bằng thử thách mật mã

Một cách khác là yêu cầu chủ thể thực hiện một thao tác ký hoặc xác thực trên dữ liệu thử thách mới, rồi xác minh bằng khóa công khai trong chứng chỉ. Dữ liệu thử thách cần gắn với phiên hoặc ngữ cảnh hiện tại và không được tái sử dụng để tránh phát lại. Cơ chế này chứng minh bên thực hiện có khả năng sử dụng khóa riêng tương ứng tại thời điểm kiểm tra.

Thử thách cần được thiết kế theo giao thức chuẩn. Không nên tự tạo một chuỗi cố định rồi dùng lại lâu dài, vì chữ ký cũ có thể bị phát lại hoặc chuyển sang ngữ cảnh khác. Trong nhiều giao thức xác thực, việc chứng minh quyền kiểm soát khóa đã là một phần của quá trình bắt tay; không cần tạo thêm một cơ chế riêng nếu giao thức hiện tại đã cung cấp bằng chứng phù hợp.

### Các dấu hiệu cho thấy cặp khóa không khớp

- Chứng chỉ được phát hành từ CSR của một khóa khác với khóa đang được cài đặt.
- Quá trình gia hạn tạo khóa mới nhưng hệ thống vẫn giữ khóa cũ.
- Một chứng chỉ từ môi trường thử nghiệm bị đưa vào môi trường sản xuất.
- Nhiều chứng chỉ hoặc khóa có tên hiển thị tương tự và bị chọn nhầm.
- Khóa được khôi phục từ bản sao lưu không tương ứng với chứng chỉ hiện tại.
- Quy trình triển khai cập nhật chứng chỉ nhưng không cập nhật tham chiếu đến khóa phù hợp.

Không nên khắc phục lỗi không khớp bằng cách bỏ qua xác minh khóa hoặc thay chứng chỉ cho đến khi một kết nối tình cờ hoạt động. Cần xác định cặp khóa nào đã được dùng để tạo CSR, chứng chỉ nào được CA phát hành và khóa nào đang được cấu hình ở chủ thể.

## 8. Xác minh chuỗi CA sau khi nhận chứng chỉ

Sau khi xác nhận chứng chỉ khớp với khóa, bên sử dụng hoặc bên xác thực cần kiểm tra đường dẫn chứng chỉ. Việc này xác định chứng chỉ có được phát hành trong một miền tin cậy được chấp nhận hay không.

Các kiểm tra thường gồm:

1. Chứng chỉ chủ thể có chữ ký hợp lệ từ CA phát hành.
2. Chứng chỉ CA trung gian có chữ ký hợp lệ từ CA cấp cao hơn.
3. Đường dẫn kết thúc tại trust anchor được bên xác thực chấp nhận cho mục đích hiện tại.
4. Các CA trung gian có Basic Constraints và quyền phát hành phù hợp.
5. Name Constraints, giới hạn đường dẫn và Certificate Policies được tuân thủ nếu có.
6. Tất cả chứng chỉ liên quan còn trong thời hạn hiệu lực theo thời điểm kiểm tra.
7. KU, EKU và thuật toán đáp ứng chính sách xác thực.
8. Danh tính trong chứng chỉ khớp với mục tiêu kết nối hoặc chủ thể được yêu cầu.
9. Trạng thái thu hồi được xử lý theo chính sách.

### Phân biệt đường dẫn với điểm neo

Chứng chỉ trung gian có thể được gửi kèm để bên nhận xây dựng đường dẫn. Tuy nhiên, việc có đủ chứng chỉ trong một tệp hoặc gói phân phối không đồng nghĩa điểm neo đã được tin cậy. Bên nhận phải có trust anchor được cài đặt hoặc cấu hình qua một quy trình tin cậy độc lập.

Một CA có thể có nhiều chứng chỉ trung gian hoặc nhiều đường dẫn do ký chéo. Bên xác thực cần xây dựng và kiểm tra đường dẫn phù hợp với chính sách, thay vì chỉ tìm một chứng chỉ có tên CA giống với trường Issuer. Tên Issuer, AKI hoặc SKI giúp tìm ứng viên; chữ ký và chính sách mới xác định đường dẫn có hợp lệ.

### Khi thiếu chứng chỉ trung gian

Nếu chứng chỉ chủ thể hợp lệ nhưng bên xác thực không tìm thấy CA trung gian cần thiết, đường dẫn có thể không được xây dựng. Hướng xử lý là lấy chứng chỉ trung gian đúng từ nguồn phát hành đáng tin cậy hoặc cấu hình phân phối đầy đủ theo quy trình. Không nên thêm một CA không rõ nguồn gốc vào trust store để giải quyết lỗi thiếu trung gian.

### Khi chuỗi CA không hợp lệ

Lỗi có thể xuất phát từ chữ ký không khớp, chứng chỉ trung gian hết hạn, giới hạn CA bị vi phạm, thuật toán không được chấp nhận, trust anchor không có trong kho hoặc đường dẫn được chọn không phù hợp. Cần đọc nguyên nhân cụ thể và kiểm tra từng mắt xích. Không tắt xác minh chuỗi hoặc chấp nhận mọi CA để né lỗi.

## 9. Cài đặt chứng chỉ, khóa và chuỗi theo một đơn vị nhất quán

Khi đưa chứng chỉ vào sử dụng, cần bảo đảm chứng chỉ, khóa riêng và chuỗi CA được tham chiếu đúng cùng một danh tính và môi trường. Việc cập nhật riêng lẻ có thể tạo ra trạng thái nửa cũ nửa mới.

Một quy trình triển khai có kiểm soát nên:

1. Xác định chính xác danh tính, mục đích và môi trường của chứng chỉ.
2. Xác nhận khóa riêng đang có trong kho khóa và quyền sử dụng khóa đúng.
3. Xác minh chứng chỉ khớp với khóa riêng.
4. Xác minh chuỗi CA và điểm neo theo chính sách.
5. Kiểm tra tên, thời hạn, mục đích và trạng thái thu hồi.
6. Cài đặt hoặc cập nhật các tham chiếu chứng chỉ, khóa và chuỗi như một thay đổi nhất quán.
7. Kiểm thử xác thực thực tế và ghi nhận phiên bản đang hoạt động.
8. Giữ khả năng quay lui có kiểm soát nếu thay đổi gây lỗi, đồng thời không khôi phục một khóa đã bị thu hồi hoặc nghi ngờ bị lộ.

Nếu cần chuyển đổi không gián đoạn, có thể chuẩn bị chứng chỉ và khóa mới song song, xác minh đầy đủ trước khi chuyển tham chiếu dịch vụ. Sau khi xác nhận phiên bản mới hoạt động, loại bỏ hoặc vô hiệu hóa tham chiếu cũ theo kế hoạch. Không xóa khóa cũ trước khi biết chắc không còn thành phần hợp lệ nào phụ thuộc vào nó, trừ trường hợp khóa phải bị vô hiệu hóa ngay do sự cố.

## 10. Gia hạn, thay khóa và thu hồi

Chứng chỉ có thời hạn hiệu lực. Trước khi hết hạn, chủ thể cần thực hiện quy trình gia hạn theo chính sách. Gia hạn không chỉ là thay ngày kết thúc; nó có thể yêu cầu xác minh lại danh tính, quyền yêu cầu, trạng thái chủ thể, khóa và hồ sơ.

### Gia hạn với cùng khóa

Nếu chính sách cho phép giữ khóa, chủ thể có thể tạo CSR mới sử dụng khóa công khai hiện tại. CA vẫn cần kiểm tra quyền cấp phát và hồ sơ. Sau khi nhận chứng chỉ mới, cần đối chiếu lại khóa và chuỗi như với chứng chỉ lần đầu. Việc dùng cùng khóa không làm mất yêu cầu kiểm tra thời hạn, mục đích và trạng thái.

### Gia hạn cùng lúc luân chuyển khóa

Nếu tạo cặp khóa mới, CSR mới phải chứa khóa công khai mới và được ký bằng khóa riêng tương ứng. Chứng chỉ mới phải được đối chiếu với khóa mới trước khi cài đặt. Các bên phụ thuộc cần chuyển sang cặp mới theo kế hoạch, và khóa cũ phải được xử lý theo chính sách lưu giữ hoặc vô hiệu hóa.

### Thu hồi

Chứng chỉ cần được thu hồi khi khóa riêng bị lộ hoặc nghi ngờ bị lộ, danh tính không còn hợp lệ, thiết bị bị mất, quyền yêu cầu bị chấm dứt, chứng chỉ được cấp sai hoặc có lý do chính sách khác. CA công bố trạng thái thu hồi qua cơ chế phù hợp như CRL hoặc OCSP. Bên xác thực cần áp dụng chính sách khi không thể truy cập trạng thái, thay vì giả định chứng chỉ vẫn được chấp nhận.

Thu hồi chứng chỉ không tự xóa bản sao khóa riêng đã bị lộ. Cần thay khóa, cập nhật cấu hình, loại bỏ bản sao không còn được phép và đánh giá những phiên hoặc giao dịch có thể bị ảnh hưởng. Nếu chỉ thu hồi chứng chỉ nhưng vẫn tiếp tục sử dụng cùng khóa riêng trong chứng chỉ mới, rủi ro khóa bị lộ vẫn tồn tại.

## 11. Kiểm thử và chẩn đoán các lỗi thường gặp

Kiểm thử cần xác minh không chỉ chứng chỉ được cài đặt mà còn cả quan hệ giữa khóa, chứng chỉ và chuỗi CA.

| Tình huống | Kết quả mong đợi | Hướng điều tra |
|---|---|---|
| Chứng chỉ và khóa riêng thuộc cùng cặp | Đối chiếu khóa thành công | Kiểm tra khóa công khai tương ứng hoặc bằng chứng kiểm soát khóa |
| Chứng chỉ được ghép với khóa riêng khác | Bị phát hiện trước khi sử dụng | Xác định CSR, khóa đã cài và chứng chỉ đúng |
| Thiếu CA trung gian | Không xây dựng được đường dẫn đầy đủ nếu không có nguồn thay thế hợp lệ | Lấy đúng chứng chỉ trung gian từ nguồn phát hành |
| CA gốc không nằm trong kho tin cậy | Đường dẫn không kết thúc ở điểm neo được chấp nhận | Xác minh và phân phối trust anchor theo quy trình |
| Chứng chỉ sai tên hoặc namespace | Từ chối dù chữ ký CA hợp lệ | Kiểm tra SAN và danh tính mục tiêu |
| EKU hoặc KU không phù hợp | Từ chối theo chính sách mục đích | Kiểm tra hồ sơ và phần mở rộng |
| Chứng chỉ hết hạn hoặc đã thu hồi | Từ chối theo chính sách | Kiểm tra đồng hồ, thời hạn và trạng thái thu hồi |
| Chứng chỉ mới được cài nhưng dịch vụ vẫn tham chiếu khóa cũ | Xác thực bằng cặp không khớp hoặc thất bại | Kiểm tra cấu hình tham chiếu và trình tự triển khai |
| Chứng chỉ trung gian sai hoặc hết hạn | Đường dẫn không hợp lệ | Kiểm tra từng chữ ký và thời hạn trong đường dẫn |
| CSR hợp lệ nhưng yêu cầu tên không có quyền | CA từ chối hoặc loại bỏ thuộc tính không được phép | Kiểm tra bằng chứng quyền đối với danh tính |

### Bộ kiểm tra tối thiểu trước khi đưa vào hoạt động

- Chứng chỉ có đúng danh tính và khóa công khai được phê duyệt.
- Khóa riêng tương ứng có thể được sử dụng bởi chủ thể được phép.
- Khóa riêng không bị gửi hoặc lưu trữ ở nơi không được phép.
- Chuỗi có đủ CA trung gian và kết thúc ở trust anchor phù hợp.
- Chữ ký, thời hạn, mục đích, thuật toán và ràng buộc đều đạt yêu cầu.
- Trạng thái thu hồi được kiểm tra theo chính sách.
- Bên xác thực thực sự kiểm tra danh tính mục tiêu và bằng chứng kiểm soát khóa.
- Cấu hình đang hoạt động trỏ đến đúng cặp khóa và chứng chỉ.
- Có nhật ký cấp phát, phân phối, cài đặt và kế hoạch gia hạn hoặc thu hồi.

## 12. Ví dụ quy trình cho một dịch vụ

Một dịch vụ cần chứng chỉ để chứng minh danh tính máy chủ với các bên kết nối. Chủ sở hữu dịch vụ xác định tên DNS và mục đích, sau đó chọn hồ sơ máy chủ được phê duyệt. Hệ thống quản lý khóa tạo cặp khóa trong môi trường được bảo vệ và giữ khóa riêng tại đó. Một CSR chứa khóa công khai và tên được yêu cầu được tạo, rồi gửi đến CA.

CA kiểm tra chữ ký CSR để xác minh quyền kiểm soát khóa tại thời điểm yêu cầu. CA cũng xác minh quyền đối với tên DNS qua quy trình riêng, kiểm tra hồ sơ và phê duyệt yêu cầu. Sau đó, CA phát hành chứng chỉ chứa khóa công khai đã duyệt, SAN đúng tên, KU/EKU phù hợp và thời hạn theo chính sách.

Chứng chỉ chủ thể và chứng chỉ CA trung gian được phân phối đến dịch vụ. Điểm neo gốc đã được cấu hình trong các bên xác thực qua kênh quản trị tin cậy. Dịch vụ đối chiếu chứng chỉ với khóa riêng bằng khóa công khai tương ứng, kiểm tra chuỗi CA, tên, thời hạn và mục đích. Sau khi kiểm thử thành công, dịch vụ cập nhật tham chiếu chứng chỉ và khóa như một đơn vị nhất quán.

Khi đến kỳ gia hạn, dịch vụ có thể tạo khóa mới nếu chính sách yêu cầu luân chuyển. Chứng chỉ mới được cấp và kiểm tra trước khi chuyển lưu lượng hoặc tham chiếu hoạt động. Sau khi xác nhận phiên bản mới, khóa cũ được vô hiệu hóa hoặc lưu giữ theo chính sách. Nếu khóa cũ bị nghi ngờ lộ, chứng chỉ cũ cần được thu hồi và mọi thành phần liên quan phải chuyển sang khóa mới mà không chờ đến ngày hết hạn.

## 13. Trách nhiệm và bằng chứng kiểm toán

Quy trình cấp phát và phân phối có nhiều vai trò. Một tổ chức cần phân công rõ ai chịu trách nhiệm cho từng quyết định để tránh việc một người hoặc hệ thống có thể tự tạo danh tính, tự phê duyệt và tự cấp quyền mà không có kiểm soát phù hợp.

| Vai trò | Trách nhiệm điển hình | Bằng chứng cần lưu |
|---|---|---|
| Chủ thể hoặc chủ sở hữu dịch vụ | Xác định mục đích, yêu cầu danh tính và bảo vệ khóa riêng | Yêu cầu, định danh, xác nhận sở hữu và trạng thái khóa |
| Bên xác minh đăng ký | Xác minh danh tính và quyền yêu cầu | Bằng chứng xác minh, thời điểm và người thực hiện |
| CA hoặc bộ phận cấp phát | Áp dụng hồ sơ, ký và phát hành chứng chỉ | Số sê-ri, hồ sơ, CA ký, thời hạn và nhật ký phát hành |
| Quản trị kho khóa | Bảo vệ, phân quyền, sao lưu hoặc luân chuyển khóa theo chính sách | Nhật ký sử dụng, thay đổi quyền và sự kiện khóa |
| Quản trị triển khai | Phân phối chứng chỉ, chuỗi và cấu hình đến đúng môi trường | Phiên bản cài đặt, kết quả đối chiếu và kiểm thử |
| Bên xác thực | Kiểm tra chuỗi, danh tính, mục đích và trạng thái | Kết quả xác minh, lý do từ chối và sự kiện bất thường |

Nhật ký cần đủ để điều tra nhưng không chứa khóa riêng, bí mật hoặc dữ liệu nhạy cảm không cần thiết. Cần bảo vệ tính toàn vẹn, quyền truy cập và thời hạn lưu giữ của bằng chứng kiểm toán theo chính sách tổ chức.

## 14. Bảng kiểm hoàn tất cấp phát và phân phối

Trước khi đánh dấu một chứng chỉ sẵn sàng sử dụng, hãy xác nhận:

1. Danh tính và mục đích cấp chứng chỉ đã được xác định.
2. Hồ sơ chứng chỉ đúng loại chủ thể và phạm vi tin cậy.
3. Cặp khóa được tạo an toàn; khóa riêng ở trong miền kiểm soát của chủ thể.
4. CSR chứa đúng khóa công khai và có bằng chứng kiểm soát khóa.
5. CA xác minh quyền đối với danh tính và phê duyệt yêu cầu độc lập với chữ ký CSR.
6. Chứng chỉ phát hành khớp với khóa công khai, danh tính, phần mở rộng và thời hạn được phê duyệt.
7. Chứng chỉ chủ thể và CA trung gian được phân phối đúng nơi qua kênh có xác thực và toàn vẹn.
8. Điểm neo gốc đã có trong kho tin cậy theo quy trình quản trị riêng.
9. Chứng chỉ được đối chiếu với khóa riêng và chuỗi CA được xác minh đầy đủ.
10. Tên, mục đích, thời hạn, thuật toán và trạng thái thu hồi đều đạt chính sách.
11. Cấu hình hoạt động tham chiếu đúng cặp khóa và chứng chỉ.
12. Kết quả kiểm thử, người chịu trách nhiệm, lịch gia hạn và quy trình thu hồi đã được ghi nhận.

## 15. Những điều cần ghi nhớ

CA ký chứng chỉ chứa khóa công khai và danh tính đã được phê duyệt; chủ thể giữ khóa riêng tương ứng. CSR có chữ ký giúp chứng minh khả năng sử dụng khóa riêng tại thời điểm yêu cầu, nhưng không tự chứng minh quyền sở hữu danh tính. CA phải xác minh danh tính và quyền yêu cầu theo quy trình riêng trước khi phát hành.

Chứng chỉ chủ thể và CA trung gian có thể được phân phối đến các bên cần chúng; khóa riêng phải được bảo vệ trong miền kiểm soát của chủ thể. Điểm neo gốc được bên xác thực cấu hình qua quy trình tin cậy độc lập. Sau khi nhận chứng chỉ, cần đối chiếu khóa công khai trong chứng chỉ với khóa riêng đang cài đặt, xác minh chuỗi đến trust anchor và kiểm tra tên, mục đích, thời hạn, thuật toán cùng trạng thái thu hồi.

Quy trình chỉ hoàn tất khi chứng chỉ, khóa, chuỗi CA và cấu hình hoạt động được liên kết chính xác, có thể kiểm thử và có chủ sở hữu vòng đời rõ ràng. Gia hạn, luân chuyển khóa và thu hồi phải tiếp tục duy trì mối liên kết đó để hệ thống xác thực đúng danh tính trong suốt thời gian sử dụng.
