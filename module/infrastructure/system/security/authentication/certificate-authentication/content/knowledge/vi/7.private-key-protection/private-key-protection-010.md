# Giới hạn của khóa không thể xuất khi thiết bị vẫn bị lạm dụng thao tác ký

Khóa riêng được bảo vệ trong phần cứng hoặc kho khóa cách ly thường có thuộc tính **không thể xuất (non-exportable)**. Thuộc tính này làm giảm nguy cơ đối thủ lấy được bản sao khóa riêng để mang sang một thiết bị khác. Tuy nhiên, khóa không thể xuất không đồng nghĩa với việc không thể bị sử dụng trái phép. Nếu thiết bị, phiên đăng nhập hoặc thành phần được phép yêu cầu thao tác ký bị chiếm quyền, đối thủ vẫn có thể yêu cầu chính thiết bị thực hiện thao tác bằng khóa mà họ không đọc được.

Đây là khác biệt quan trọng giữa **bảo vệ bí mật của khóa** và **bảo vệ quyền sử dụng khóa**. Phần cứng có thể giữ khóa bên trong ranh giới bảo vệ và chỉ trả về chữ ký, nhưng nếu giao diện sử dụng khóa chấp nhận yêu cầu từ một tiến trình hoặc người dùng đã bị xâm nhập, thiết bị có thể tạo ra chữ ký hợp lệ cho thông điệp do đối thủ lựa chọn. Khi đó, khóa vẫn không bị trích xuất nhưng chức năng xác thực hoặc ký đã bị lạm dụng.

Bài học này phân tích giới hạn của khóa không thể xuất theo nguyên tắc bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng. Nội dung áp dụng cho thiết bị cá nhân, máy chủ, thiết bị bảo mật phần cứng, kho khóa tập trung và các hệ thống dùng khóa riêng để xác thực hoặc ký dữ liệu.

## 1. Không thể xuất bảo vệ điều gì?

Một khóa riêng không thể xuất được tạo hoặc nhập vào một miền bảo vệ có kiểm soát. Chính sách của miền đó ngăn việc đọc hoặc đưa vật liệu khóa thô ra ngoài qua các giao diện được hỗ trợ. Các thao tác mật mã được thực hiện bên trong miền bảo vệ; bên gọi chỉ nhận kết quả như chữ ký hoặc kết quả xác thực.

Mô hình đơn giản:

```text
Ứng dụng hoặc thiết bị chủ thể
          |
          | Yêu cầu ký dữ liệu M
          v
Giao diện sử dụng khóa
          |
          v
Miền bảo vệ khóa
  - Giữ khóa riêng
  - Thực hiện thao tác ký
  - Không trả khóa thô ra ngoài
          |
          | Trả chữ ký S
          v
Ứng dụng gửi M và S đến bên xác minh
```

Đối thủ có thể không đọc được khóa riêng từ miền bảo vệ. Điều đó làm giảm một số đường tấn công như sao chép tệp khóa, trích xuất bộ nhớ khóa hoặc lấy bản sao để sử dụng ngoại tuyến. Nhưng thiết kế này vẫn cần một giao diện để bên được phép yêu cầu ký. Giao diện đó trở thành một ranh giới bảo mật cần bảo vệ.

### Phân biệt ba khả năng

| Khả năng của đối thủ | Ý nghĩa | Khóa không thể xuất giúp gì? |
|---|---|---|
| Đọc hoặc sao chép khóa riêng | Lấy vật liệu khóa thô để sử dụng ở nơi khác | Có thể ngăn hoặc làm khó đáng kể nếu ranh giới bảo vệ hoạt động đúng |
| Gọi thiết bị thực hiện thao tác ký | Gửi dữ liệu đến giao diện ký và nhận chữ ký | Không tự ngăn được; cần kiểm soát quyền gọi, dữ liệu và ngữ cảnh |
| Lạm dụng ứng dụng hoặc phiên hợp lệ | Điều khiển tiến trình, phiên đăng nhập hoặc luồng phê duyệt vốn có quyền sử dụng khóa | Không tự phân biệt yêu cầu hợp lệ với yêu cầu do đối thủ điều khiển |

Do đó, đánh giá bảo vệ khóa cần xem xét cả khả năng trích xuất lẫn khả năng sử dụng. Một khóa được bảo vệ tốt nhưng có thể ký bất kỳ dữ liệu nào theo yêu cầu của một tiến trình đã bị xâm nhập vẫn có thể gây ra hậu quả nghiêm trọng.

## 2. Lạm dụng thao tác ký là gì?

Lạm dụng thao tác ký xảy ra khi một đối thủ không cần lấy khóa riêng nhưng điều khiển được một thành phần có quyền yêu cầu ký. Thành phần bảo vệ nhận yêu cầu, thực hiện đúng phép toán mật mã và trả chữ ký hợp lệ. Bên xác minh thấy chữ ký đúng với khóa công khai nên có thể tin rằng thông điệp đã được chủ thể có thẩm quyền ký.

Một luồng tấn công khái quát:

```text
Ứng dụng hoặc phiên hợp lệ bị chiếm quyền
                 |
                 v
Đối thủ tạo hoặc thay đổi dữ liệu cần ký
                 |
                 v
Gửi yêu cầu qua giao diện được phép
                 |
                 v
Thiết bị bảo vệ dùng khóa không thể xuất
                 |
                 v
Trả về chữ ký hợp lệ
                 |
                 v
Đối thủ sử dụng chữ ký để giả mạo hành động
```

Thiết bị có thể đã làm đúng chức năng được thiết kế: không xuất khóa và chỉ trả chữ ký. Vấn đề nằm ở chỗ nó không biết yêu cầu ký có phản ánh ý định thật của chủ thể hay không. Nếu thiết bị chỉ nhận một chuỗi byte tùy ý và không có chính sách về người gọi, nội dung, mục đích hoặc giao dịch, nó không thể tự quyết định yêu cầu có hợp lệ về mặt nghiệp vụ.

### Ví dụ: khóa ký của một dịch vụ

Một dịch vụ giữ khóa riêng trong phần cứng bảo vệ để ký thông điệp xác thực. Một tiến trình được phép gọi giao diện ký. Kẻ tấn công chiếm quyền tiến trình đó và gửi yêu cầu ký dữ liệu do mình tạo. Phần cứng không tiết lộ khóa riêng, nhưng vẫn tạo chữ ký. Bên nhận xác minh chữ ký thành công và có thể chấp nhận thông điệp như được phát hành bởi dịch vụ.

### Ví dụ: thiết bị xác thực của người dùng

Một người dùng có khóa riêng không thể xuất được trên thiết bị xác thực. Một ứng dụng độc hại điều khiển phiên đã đăng nhập và kích hoạt thao tác ký cho một giao dịch mà người dùng không dự định thực hiện. Nếu thiết bị chỉ kiểm tra rằng ứng dụng đang có quyền gọi khóa, thao tác ký có thể thành công mà người dùng không hiểu nội dung thực tế được ký.

Trong cả hai ví dụ, bí mật khóa vẫn được giữ nguyên. Quyền điều khiển chức năng ký mới là tài sản bị lạm dụng.

## 3. Mô hình đe dọa: bảo vệ khóa và bảo vệ thao tác

Khi thiết kế, cần xác định đối thủ có thể kiểm soát thành phần nào và giao diện nào vẫn hoạt động khi thành phần đó bị xâm nhập.

### Tài sản cần bảo vệ

- Khóa riêng và khả năng chỉ sử dụng khóa trong miền được phép.
- Quyền yêu cầu ký hoặc xác thực bằng khóa.
- Ý nghĩa của thông điệp, giao dịch hoặc thử thách được ký.
- Danh tính của người hoặc tiến trình yêu cầu thao tác.
- Sự đồng ý của chủ thể đối với hành động cần ký.
- Tính toàn vẹn của phần mềm, cấu hình và chính sách kiểm soát khóa.
- Bằng chứng kiểm toán về việc sử dụng khóa.

### Các năng lực đối thủ có thể có

- Chiếm quyền một tiến trình đã được cấp quyền sử dụng khóa.
- Đánh cắp phiên đăng nhập hoặc thông tin xác thực của người gọi.
- Chèn hoặc thay đổi dữ liệu trước khi ứng dụng gửi yêu cầu ký.
- Gửi yêu cầu lặp lại hoặc số lượng lớn qua một giao diện hợp lệ.
- Lừa người dùng phê duyệt một nội dung khác với nội dung họ nghĩ đang xác nhận.
- Thay đổi cấu hình, chính sách hoặc danh sách ứng dụng được phép gọi khóa.
- Lạm dụng quyền quản trị để thay đổi quyền sử dụng, dù không đọc được khóa riêng.

### Ranh giới tin cậy

Một hệ thống thường có ít nhất bốn lớp:

1. **Miền giữ khóa:** bảo vệ vật liệu khóa và thực hiện phép toán mật mã.
2. **Giao diện yêu cầu thao tác:** nhận lệnh ký từ ứng dụng, dịch vụ hoặc người dùng.
3. **Lớp quyết định cho phép:** xác định ai được gọi, ký loại dữ liệu nào và trong ngữ cảnh nào.
4. **Bên xác minh hoặc hệ thống nghiệp vụ:** quyết định chữ ký có hợp lệ và hành động có được phép hay không.

Nếu lớp quyết định cho phép nằm hoàn toàn trong một tiến trình đã bị chiếm quyền, đối thủ có thể qua mặt nó. Nếu bên xác minh chỉ kiểm tra chữ ký mật mã mà không kiểm tra danh tính, mục đích và trạng thái, chữ ký hợp lệ có thể được dùng vượt phạm vi dự kiến.

## 4. Signing oracle: thiết bị trở thành công cụ ký cho đối thủ

Một *signing oracle* là một giao diện cho phép người gọi đưa dữ liệu vào và nhận chữ ký tương ứng. Giao diện này có thể là một chức năng hợp lệ của hệ thống. Nó trở thành rủi ro khi người gọi không bị giới hạn đúng mức hoặc khi dữ liệu được ký không được ràng buộc với một mục đích đã được xác minh.

Nếu thiết bị ký mọi dữ liệu mà một ứng dụng được phép gửi, ứng dụng bị xâm nhập có thể biến thiết bị thành công cụ tạo chữ ký cho đối thủ. Khóa không thể xuất vẫn không bị lộ, nhưng đối thủ có thể tạo ra nhiều chữ ký hợp lệ trong phạm vi mà giao diện cho phép.

### Vì sao chỉ kiểm tra quyền truy cập tiến trình là chưa đủ?

Một ứng dụng hợp lệ có thể bị khai thác sau khi đã được cấp quyền. Mã độc chạy bên trong ứng dụng, thư viện bị xâm nhập, phiên bị đánh cắp hoặc lỗi kiểm soát truy cập có thể khiến yêu cầu độc hại xuất phát từ đúng danh tính tiến trình mà thiết bị đang tin cậy.

Kiểm tra danh tính người gọi vẫn cần thiết, nhưng nó chỉ trả lời “ai đang gọi theo cơ chế nhận diện hiện có?”. Nó không nhất thiết trả lời “nội dung này có được chủ thể cho phép ký không?”. Cần kết hợp danh tính người gọi với chính sách nội dung, ngữ cảnh, quyền nghiệp vụ và bằng chứng đồng ý khi cần.

### Dữ liệu tùy ý và dữ liệu có ngữ nghĩa

Một giao diện ký dữ liệu tùy ý thường không hiểu nội dung là gì. Nó có thể ký một chuỗi byte mà bên nhận diễn giải thành lệnh chuyển tiền, thay đổi quyền, phát hành chứng chỉ hoặc thông điệp xác thực. Nếu thiết bị không biết loại hành động và các trường quan trọng, nó không thể áp dụng giới hạn nghiệp vụ tương ứng.

Với thao tác nhạy cảm, nên xác định cấu trúc thông điệp và mục đích trước khi ký. Hệ thống có thể chỉ cho phép ký các loại đối tượng được định nghĩa, kiểm tra các trường bắt buộc và ràng buộc chữ ký với người nhận, phiên, số giao dịch hoặc miền giao thức. Việc ký một biểu diễn có cấu trúc giúp giảm nguy cơ một chữ ký hợp lệ bị diễn giải trong ngữ cảnh khác.

## 5. Giới hạn quyền sử dụng khóa

Một nguyên tắc quan trọng là chỉ cấp quyền gọi thao tác khóa cho thành phần cần thiết, trong phạm vi nhỏ nhất. Quyền sử dụng cần được kiểm tra tại ranh giới bảo vệ hoặc một lớp quyết định độc lập đủ tin cậy, thay vì chỉ dựa vào quy ước trong ứng dụng.

### Quyền tối thiểu

- Chỉ định danh hoặc tiến trình cần thiết mới được yêu cầu thao tác khóa.
- Tách quyền quản trị cấu hình khóa khỏi quyền sử dụng khóa hằng ngày.
- Tách quyền ký cho các mục đích khác nhau bằng khóa hoặc chính sách riêng khi phù hợp.
- Hạn chế số lượng và loại thao tác được phép.
- Thu hồi quyền ngay khi tài khoản, thiết bị, tiến trình hoặc workload không còn đủ điều kiện.
- Tránh chia sẻ một khóa có quyền rộng cho nhiều ứng dụng không cùng mức tin cậy.

Quyền tối thiểu làm giảm số đường đi mà đối thủ có thể lạm dụng, nhưng không loại bỏ rủi ro khi một thành phần được phép bị chiếm quyền. Vì vậy, cần thêm giới hạn theo dữ liệu và ngữ cảnh.

### Chính sách sử dụng khóa

Chính sách có thể giới hạn:

| Thuộc tính | Ví dụ giới hạn |
|---|---|
| Thuật toán và tham số | Chỉ chấp nhận thuật toán và tham số đã được phê duyệt |
| Mục đích | Chỉ ký xác thực, ký tài liệu hoặc ký giao dịch theo một mục đích xác định |
| Người gọi | Chỉ tiến trình, workload hoặc vai trò đã được xác thực |
| Dữ liệu đầu vào | Chỉ loại thông điệp có cấu trúc và trường bắt buộc |
| Ngữ cảnh | Ràng buộc với phiên, người nhận, giao thức hoặc môi trường |
| Số lượng | Giới hạn tần suất, tổng số hoặc giá trị thao tác trong một khoảng thời gian |
| Thời gian | Chỉ cho phép trong khoảng hiệu lực hoặc khi điều kiện phiên còn đúng |
| Phê duyệt | Yêu cầu xác nhận của người dùng hoặc nhiều vai trò cho hành động nhạy cảm |

Một số giới hạn có thể được thực thi trực tiếp trong phần cứng; các giới hạn khác phải được thực hiện bởi dịch vụ kiểm soát hoặc hệ thống nghiệp vụ. Cần xác định ranh giới thực thi và không giả định phần cứng tự hiểu mọi chính sách ứng dụng.

### Phân tách khóa theo mục đích

Nếu một khóa được dùng cho nhiều mục đích, một giao diện bị lạm dụng có thể ảnh hưởng đến tất cả mục đích đó. Tách khóa theo vai trò và miền giao thức giúp giới hạn phạm vi. Việc dẫn xuất hoặc tạo khóa riêng cho từng mục đích phải tuân thủ cơ chế chuẩn và chính sách quản lý khóa; không tự tái sử dụng một khóa chỉ vì cùng một chủ thể sở hữu.

Phần mở rộng Key Usage hoặc Extended Key Usage trong chứng chỉ có thể giới hạn cách bên xác thực chấp nhận chứng chỉ, nhưng không nên xem chúng là cơ chế duy nhất ngăn giao diện thiết bị ký dữ liệu tùy ý. Bên sử dụng khóa và bên xác minh đều cần thực thi chính sách phù hợp.

## 6. Ràng buộc chữ ký với ý định và nội dung giao dịch

Đối với thao tác có ý nghĩa nghiệp vụ, hệ thống cần xác minh nội dung được ký là nội dung mà chủ thể thực sự định phê duyệt. Đây là vấn đề quan trọng khi ứng dụng hiển thị một thông tin nhưng gửi dữ liệu khác đến thiết bị ký.

### Hiển thị đúng nội dung sẽ ký

Nếu người dùng được yêu cầu xác nhận, giao diện đáng tin cậy cần trình bày các trường quan trọng từ chính dữ liệu sẽ được ký: bên nhận, số tiền, tài nguyên, hành động, thời hạn hoặc phạm vi quyền. Không nên chỉ hiển thị một nhãn chung như “Xác nhận” trong khi dữ liệu ký có thể đã bị thay đổi.

Luồng xác nhận cần bảo đảm:

1. Dữ liệu giao dịch được tạo và kiểm tra trước khi yêu cầu ký.
2. Thông tin người dùng nhìn thấy được lấy từ cùng một đối tượng dữ liệu sẽ được ký.
3. Sau khi người dùng xác nhận, dữ liệu không thể bị thay thế âm thầm trước thao tác ký.
4. Chữ ký ràng buộc chính xác nội dung đã được hiển thị và phê duyệt.
5. Bên nhận kiểm tra chữ ký và các trường ngữ cảnh trước khi thực hiện hành động.

Nếu ứng dụng đã bị chiếm quyền và có thể thay đổi cả dữ liệu lẫn giao diện hiển thị, việc hiển thị trong cùng ứng dụng không tạo ra một đường xác nhận độc lập. Với thao tác có hậu quả lớn, cần một kênh xác nhận tách biệt hoặc được bảo vệ tốt hơn, nơi chủ thể có thể kiểm tra nội dung thực tế trước khi phê duyệt.

### Xác nhận sự hiện diện và xác minh chủ thể

Một số cơ chế yêu cầu người dùng hiện diện, mở khóa thiết bị hoặc xác minh lại trước khi sử dụng khóa. Những điều kiện này có thể giảm nguy cơ thao tác tự động trong nền, nhưng không tự bảo đảm người dùng hiểu đúng nội dung đang ký. Một yêu cầu xác nhận chung có thể bị lạm dụng nếu người dùng bị lừa phê duyệt liên tục hoặc không thấy thông tin giao dịch.

Vì vậy, cần phân biệt:

- **Sự hiện diện của người dùng:** có hành động vật lý hoặc tương tác được yêu cầu.
- **Xác minh người dùng:** hệ thống xác nhận chủ thể đã mở khóa hoặc đáp ứng một yếu tố xác thực.
- **Sự đồng ý đối với giao dịch cụ thể:** chủ thể hiểu và phê duyệt chính nội dung đang được ký.

Ba điều kiện có liên quan nhưng không thay thế lẫn nhau. Với giao dịch nhạy cảm, sự đồng ý phải gắn với nội dung và ngữ cảnh cụ thể.

## 7. Ràng buộc ngữ cảnh, chống phát lại và chống chuyển đổi mục đích

Một chữ ký có thể hợp lệ nhưng bị dùng lại trong phiên khác, bởi người nhận khác hoặc cho một giao thức khác nếu dữ liệu được ký không bao gồm các thông tin ràng buộc cần thiết.

Thông điệp ký nên bao gồm hoặc được liên kết mật mã với các trường ngữ cảnh phù hợp:

- Danh tính người gửi và người nhận.
- Mục đích hoặc loại hành động.
- Mã giao dịch hoặc mã phiên duy nhất.
- Nonce hoặc số thứ tự để chống phát lại.
- Thời điểm tạo và giới hạn hiệu lực nếu phù hợp.
- Phiên bản giao thức và miền sử dụng.
- Các tham số hoặc dữ liệu quan trọng khác quyết định ý nghĩa của chữ ký.

### Domain separation

Domain separation là cách phân biệt dữ liệu ký cho các mục đích hoặc giao thức khác nhau. Một chữ ký được tạo cho mục đích A không nên được chấp nhận như bằng chứng cho mục đích B chỉ vì cả hai dùng cùng một khóa và cùng kiểu chữ ký. Có thể ràng buộc chữ ký với nhãn miền, loại thông điệp, phiên bản hoặc cấu trúc được chuẩn hóa theo giao thức.

Việc ràng buộc phải được thực hiện nhất quán ở bên tạo và bên xác minh. Chỉ thêm một trường mô tả nhưng không đưa trường đó vào dữ liệu được bảo vệ thì không tạo ra ràng buộc mật mã.

### Chống phát lại

Một yêu cầu ký hoặc chữ ký đã hợp lệ không nên được phép thực hiện lại vô hạn. Bên xác minh cần kiểm tra nonce, số thứ tự, mã giao dịch hoặc trạng thái đã sử dụng. Timestamp đơn lẻ không đủ nếu hệ thống không kiểm tra khoảng thời gian và không có cách phát hiện thông điệp đã được xử lý.

Nếu đối thủ đánh cắp một chữ ký hợp lệ, ràng buộc phiên và trạng thái chống phát lại giúp ngăn chữ ký đó được chuyển sang phiên khác. Tuy nhiên, nếu đối thủ có thể tiếp tục yêu cầu thiết bị tạo chữ ký mới cho phiên mới, cần thêm kiểm soát quyền gọi và nội dung.

## 8. Giới hạn tốc độ, hạn mức và giám sát

Ngay cả khi chỉ có một giao diện ký hợp lệ, số lượng thao tác không giới hạn có thể cho phép đối thủ gây thiệt hại lớn. Hạn mức và giám sát giúp phát hiện hoặc giới hạn lạm dụng.

Các kiểm soát có thể bao gồm:

- Giới hạn số lần ký trong một khoảng thời gian.
- Giới hạn theo người gọi, danh tính, khóa, loại thông điệp hoặc tài nguyên.
- Giới hạn số lượng hoặc giá trị giao dịch được ký.
- Tạm dừng hoặc yêu cầu xác minh tăng cường khi có mẫu sử dụng bất thường.
- Yêu cầu phê duyệt bổ sung cho hành động vượt ngưỡng.
- Phát hiện các yêu cầu lặp lại, đột biến hoặc không phù hợp với lịch sử hoạt động.
- Có khả năng vô hiệu hóa quyền gọi khóa mà không cần trích xuất hoặc phá hủy khóa.

Hạn mức cần cân bằng giữa an toàn và tính sẵn sàng. Nếu giới hạn quá thấp, hoạt động hợp lệ có thể bị gián đoạn; nếu quá rộng, đối thủ có nhiều thời gian và cơ hội lạm dụng. Ngưỡng cần dựa trên nhu cầu thực tế, phân loại rủi ro và cơ chế phản ứng khi vượt ngưỡng.

### Nhật ký sử dụng khóa

Nhật ký nên ghi nhận thông tin đủ để điều tra:

- Định danh khóa hoặc chứng chỉ, không ghi giá trị khóa riêng.
- Danh tính người gọi và nguồn yêu cầu theo mức tin cậy có thể xác minh.
- Thời điểm, loại thao tác và mục đích.
- Loại dữ liệu hoặc mã giao dịch đã ký ở dạng không tiết lộ nội dung nhạy cảm không cần thiết.
- Kết quả cho phép, từ chối hoặc lỗi.
- Yêu cầu xác minh hoặc phê duyệt bổ sung.
- Tín hiệu bất thường và hành động phản ứng.

Log phải được bảo vệ khỏi sửa đổi trái phép và quyền truy cập cần được giới hạn. Không ghi khóa riêng, bí mật phiên hoặc dữ liệu nhạy cảm đầy đủ nếu không có nhu cầu được phê duyệt. Nhật ký chỉ có giá trị khi đồng hồ, định danh người gọi và nguồn sự kiện đủ đáng tin để hỗ trợ điều tra.

## 9. Attestation và giới hạn của bằng chứng trạng thái thiết bị

Một số môi trường có thể cung cấp bằng chứng attestation để mô tả trạng thái thiết bị, phần cứng hoặc phần mềm liên quan đến khóa. Attestation có thể giúp bên kiểm tra đánh giá khóa được tạo trong môi trường nào, thiết bị có đáp ứng một tập điều kiện hay không và khóa có thuộc miền bảo vệ dự kiến không.

Attestation có ích nhưng cần hiểu đúng giới hạn:

- Nó phản ánh các thuộc tính được đo hoặc được chứng thực theo cơ chế cụ thể, không chứng minh toàn bộ thiết bị không thể bị xâm nhập.
- Một thiết bị có thể có trạng thái khởi động đáng tin nhưng sau đó vẫn bị khai thác ở lớp ứng dụng.
- Attestation không tự chứng minh người dùng đã đồng ý với nội dung cụ thể được ký.
- Bằng chứng có thể cũ hoặc bị phát lại nếu thiếu nonce, thời điểm và ràng buộc phiên.
- Bên xác minh cần kiểm tra nguồn chứng thực, chuỗi tin cậy, chính sách và thời hạn của bằng chứng.
- Một kết quả attestation tốt không thay thế việc kiểm soát quyền gọi thao tác khóa.

Do đó, attestation nên là một tín hiệu trong quyết định tin cậy tổng thể. Hệ thống có thể yêu cầu trạng thái tối thiểu trước khi cấp quyền sử dụng khóa, đồng thời tiếp tục giám sát hành vi sau khi khóa được kích hoạt.

## 10. Bảo vệ các lớp xung quanh thiết bị giữ khóa

Khóa không thể xuất chỉ bảo vệ một phần của hệ thống. Đối thủ thường tìm cách chiếm quyền ở lớp ứng dụng, phiên, hệ điều hành, quy trình quản trị hoặc hệ thống phê duyệt để gọi thao tác ký.

Các lớp cần xem xét:

### Thiết bị và môi trường thực thi

- Duy trì khởi động an toàn và kiểm soát tính toàn vẹn của phần mềm theo khả năng môi trường.
- Cập nhật bản sửa lỗi bảo mật và loại bỏ thành phần không còn cần thiết.
- Giới hạn quyền quản trị và tách biệt tài khoản vận hành với tài khoản sử dụng khóa.
- Cô lập ứng dụng có quyền gọi khóa khỏi các thành phần không cần thiết.
- Bảo vệ kênh giao tiếp giữa ứng dụng và miền giữ khóa.
- Theo dõi thay đổi cấu hình, quyền truy cập và phần mềm có thể gọi khóa.

### Phiên và danh tính người gọi

- Xác thực người gọi tại ranh giới dịch vụ hoặc thiết bị.
- Dùng thông tin xác thực có thời hạn và giới hạn phạm vi.
- Ràng buộc yêu cầu với phiên hiện tại và kiểm tra trạng thái phiên trước khi ký.
- Thu hồi phiên hoặc quyền gọi khi phát hiện xâm nhập.
- Tránh để một phiên quản trị có thể tự cấp quyền ký không giới hạn cho chính nó.

### Quy trình phê duyệt

- Yêu cầu phê duyệt độc lập cho hành động có hậu quả cao.
- Tách người khởi tạo và người phê duyệt khi phù hợp.
- Hiển thị nội dung giao dịch qua kênh đáng tin cậy.
- Giới hạn thời gian và phạm vi của phê duyệt.
- Ghi nhận sự đồng ý gắn với đúng dữ liệu được ký.

Không một lớp đơn lẻ nào đủ để ngăn mọi trường hợp lạm dụng. Mục tiêu là khiến đối thủ phải vượt qua nhiều ranh giới độc lập và giảm thiệt hại nếu một thành phần bị chiếm quyền.

## 11. Khi nào nên yêu cầu nhiều bên phê duyệt?

Với khóa có quyền tạo chữ ký cho hành động nhạy cảm hoặc có tác động lớn, một người gọi duy nhất có thể là điểm lỗi quá tập trung. Chính sách có thể yêu cầu nhiều vai trò độc lập, phê duyệt theo ngưỡng hoặc kiểm soát hai người (dual control).

Ví dụ, một thao tác ký cấu hình tin cậy mới hoặc lệnh phát hành quan trọng có thể cần người khởi tạo và người phê duyệt riêng. Thiết bị hoặc dịch vụ kiểm soát chỉ thực hiện thao tác khi đủ điều kiện phê duyệt. Cơ chế này cần bảo đảm các phê duyệt gắn với cùng một nội dung và cùng một phiên bản; nếu dữ liệu thay đổi sau phê duyệt, cần yêu cầu phê duyệt lại.

Đối với một số hệ thống, có thể sử dụng cơ chế ngưỡng mật mã hoặc nhiều khóa độc lập. Đây là lựa chọn kiến trúc cần được thiết kế và đánh giá riêng; không nên tự ghép nhiều chữ ký theo cách không có đặc tả. Cần cân nhắc tính sẵn sàng, nguy cơ thông đồng, quy trình khẩn cấp và cách khôi phục khi một người phê duyệt không khả dụng.

## 12. Phản ứng khi phát hiện lạm dụng thao tác ký

Khi có dấu hiệu khóa được sử dụng trái phép, không nên chỉ hỏi liệu khóa riêng có bị xuất hay không. Cần đánh giá liệu đối thủ đã gọi được thao tác ký, loại dữ liệu nào đã được ký và bên nhận nào có thể đã chấp nhận chữ ký.

Quy trình phản ứng có thể gồm:

1. **Giới hạn khả năng lạm dụng:** tạm ngừng hoặc thu hẹp quyền gọi khóa, cô lập tiến trình hoặc phiên bị nghi ngờ.
2. **Bảo toàn bằng chứng:** giữ log, thời điểm, định danh người gọi, mã giao dịch và trạng thái thiết bị theo quy trình điều tra.
3. **Xác định phạm vi:** tìm các chữ ký được tạo trong khoảng thời gian nghi ngờ, loại dữ liệu và bên nhận có liên quan.
4. **Đánh giá khóa:** xác định khóa có khả năng bị trích xuất hay chỉ bị lạm dụng qua giao diện; không kết luận an toàn chỉ vì không thấy bản sao khóa.
5. **Ngăn chấp nhận tiếp:** thông báo cho bên xác minh, thu hồi chứng chỉ hoặc thông tin xác thực nếu cần và cập nhật chính sách.
6. **Thay khóa khi cần:** tạo cặp khóa mới trong miền bảo vệ đã được kiểm tra, phát hành chứng chỉ mới và cập nhật ánh xạ danh tính.
7. **Khắc phục nguyên nhân:** sửa quyền người gọi, lỗi ứng dụng, luồng xác nhận, cấu hình hoặc kênh quản trị đã bị khai thác.
8. **Xác minh phục hồi:** kiểm thử rằng yêu cầu trái phép bị từ chối và thao tác hợp lệ vẫn hoạt động trong phạm vi được phép.

Nếu chỉ có bằng chứng rằng giao diện ký bị lạm dụng nhưng chưa có dấu hiệu khóa bị trích xuất, vẫn cần xem xét thay khóa theo mức độ rủi ro. Chữ ký trái phép đã được tạo có thể tiếp tục được bên nhận chấp nhận cho đến khi chứng chỉ bị thu hồi hoặc có biện pháp vô hiệu hóa tương ứng.

### Thu hồi chứng chỉ có giải quyết hết vấn đề không?

Thu hồi làm cho bên xác thực có chính sách kiểm tra trạng thái có thể từ chối chứng chỉ đó. Nhưng thu hồi không xóa chữ ký đã được tạo và không tự thu hồi quyền của ứng dụng gọi khóa. Cần vô hiệu hóa quyền gọi, khắc phục thành phần bị xâm nhập, thay khóa nếu phù hợp và đánh giá các hành động đã được ký.

## 13. Kiểm thử giới hạn của khóa không thể xuất

Kiểm thử cần xác minh cả hai mục tiêu: khóa không bị trích xuất theo chính sách và thao tác ký không thể bị sử dụng vượt phạm vi. Chỉ kiểm tra rằng không đọc được khóa riêng là chưa đủ.

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Người gọi không có quyền yêu cầu ký | Yêu cầu bị từ chối tại ranh giới kiểm soát |
| Tiến trình hợp lệ nhưng yêu cầu mục đích không được phép | Chính sách từ chối thao tác |
| Dữ liệu không đúng cấu trúc hoặc thiếu trường bắt buộc | Không ký dữ liệu không hợp lệ |
| Thay đổi người nhận hoặc giá trị sau khi người dùng xác nhận | Chữ ký không được tạo cho dữ liệu đã thay đổi; yêu cầu xác nhận lại |
| Yêu cầu ký được phát lại | Nonce, số thứ tự hoặc trạng thái giao dịch khiến yêu cầu bị từ chối |
| Yêu cầu vượt hạn mức | Bị giới hạn, tạm dừng hoặc yêu cầu phê duyệt bổ sung |
| Phiên người gọi đã hết hạn hoặc bị thu hồi | Không thể tiếp tục sử dụng khóa qua phiên đó |
| Thiết bị có bằng chứng trạng thái không đạt | Chính sách không cấp hoặc thu hẹp quyền sử dụng khóa |
| Khóa không thể xuất | Không thể lấy vật liệu khóa thô qua giao diện được phép |
| Khóa được dùng qua giao diện hợp lệ | Chỉ các thao tác nằm trong chính sách được chấp nhận |
| Một khóa dùng cho nhiều mục đích | Yêu cầu sai miền hoặc sai mục đích bị từ chối |
| Lạm dụng bị phát hiện | Log đủ để điều tra; có thể vô hiệu hóa quyền gọi và cập nhật trạng thái |

### Kiểm thử đường đi bình thường và đường đi bị xâm nhập

Hãy kiểm tra một thao tác hợp lệ từ đầu đến cuối: người gọi được xác thực, nội dung hợp lệ, ngữ cảnh mới, người dùng hoặc chính sách phê duyệt đúng, thiết bị thực hiện ký và bên nhận xác minh thành công.

Sau đó kiểm tra các biến thể: cùng người gọi nhưng nội dung bị thay đổi; người gọi khác; phiên cũ; mục đích khác; dữ liệu ngoài giới hạn; giao dịch đã được xử lý; và yêu cầu được gửi với tần suất bất thường. Các bài kiểm thử này cho biết hệ thống bảo vệ quyền sử dụng khóa đến đâu, thay vì chỉ chứng minh miền phần cứng giữ được bí mật.

## 14. Ví dụ tổng hợp: khóa ký được bảo vệ nhưng ứng dụng bị chiếm quyền

Một tổ chức dùng khóa không thể xuất để ký thông điệp xác thực của dịch vụ. Khóa được giữ trong miền phần cứng bảo vệ và chỉ có một dịch vụ trung gian được phép yêu cầu ký. Ban đầu, dịch vụ trung gian nhận yêu cầu từ nhiều thành phần mà không xác minh đầy đủ quyền và nội dung.

Một thành phần gọi bị xâm nhập. Đối thủ điều khiển phiên của thành phần đó và gửi thông điệp tùy ý đến dịch vụ trung gian. Dịch vụ trung gian chuyển dữ liệu sang phần cứng; phần cứng ký và trả kết quả. Khóa riêng không bị đọc ra, nhưng đối thủ đã có chữ ký hợp lệ.

Để giảm rủi ro, tổ chức bổ sung các lớp kiểm soát:

1. Mỗi thành phần gọi được xác thực riêng và chỉ có quyền cho một loại thông điệp.
2. Dịch vụ trung gian kiểm tra cấu trúc, người nhận, mục đích và mã giao dịch trước khi yêu cầu ký.
3. Yêu cầu được ràng buộc với nonce hoặc phiên hiện tại để chống phát lại.
4. Hạn mức được áp dụng theo danh tính gọi, loại thao tác và mức độ nhạy cảm.
5. Các hành động đặc biệt cần phê duyệt độc lập gắn với chính nội dung sẽ ký.
6. Bên nhận kiểm tra chữ ký, ngữ cảnh và trạng thái giao dịch trước khi thực hiện.
7. Nhật ký sử dụng khóa được giám sát để phát hiện mẫu bất thường.

Khi một thành phần gọi bị xâm nhập, tổ chức có thể thu hồi phiên và quyền của thành phần đó mà không cần ngay lập tức thay toàn bộ khóa. Nếu có chữ ký trái phép hoặc nghi ngờ khóa bị xâm phạm, tổ chức đánh giá phạm vi, thu hồi chứng chỉ khi cần và thực hiện luân chuyển khóa. Thiết kế mới giảm khả năng một thành phần bị xâm nhập có thể biến giao diện ký thành công cụ ký tùy ý.

## 15. Bảng kiểm thiết kế và vận hành

Trước khi dựa vào khóa không thể xuất cho một chức năng xác thực hoặc ký, hãy xác nhận:

1. Đã xác định rõ tài sản, mục đích và hậu quả của thao tác ký.
2. Khóa được tạo và giữ trong miền bảo vệ phù hợp; chính sách không cho xuất khóa được kiểm chứng.
3. Danh tính người gọi được xác minh tại ranh giới sử dụng khóa.
4. Quyền gọi khóa được giới hạn theo chủ thể, tiến trình, mục đích và môi trường.
5. Dữ liệu được ký có cấu trúc, được kiểm tra và gắn với ngữ cảnh cần thiết.
6. Với hành động nhạy cảm, nội dung hiển thị cho người phê duyệt khớp với dữ liệu thực tế sẽ ký.
7. Có biện pháp chống phát lại và chống chuyển chữ ký sang giao thức hoặc mục đích khác.
8. Có hạn mức, giám sát và khả năng thu hồi quyền gọi khóa.
9. Attestation, nếu được dùng, có nguồn tin cậy, tính mới và chính sách đánh giá rõ ràng.
10. Bên xác minh kiểm tra chữ ký, danh tính, mục đích, trạng thái và quyền nghiệp vụ.
11. Nhật ký đủ để điều tra nhưng không làm lộ khóa riêng hoặc bí mật.
12. Có quy trình phản ứng khi giao diện ký bị lạm dụng, kể cả khi khóa chưa bị trích xuất.
13. Đã kiểm thử cả khả năng không xuất khóa và khả năng từ chối yêu cầu ký trái phép.

## 16. Những điều cần ghi nhớ

Khóa không thể xuất làm giảm nguy cơ đối thủ lấy vật liệu khóa riêng ra khỏi miền bảo vệ. Nó không tự ngăn đối thủ sử dụng thiết bị như một công cụ ký nếu họ chiếm được ứng dụng, phiên hoặc quyền gọi thao tác. Vì vậy, bảo vệ khóa phải bao gồm cả bí mật khóa và quyền sử dụng khóa.

Thiết kế cần giới hạn người gọi, mục đích, dữ liệu và ngữ cảnh; ràng buộc chữ ký với phiên và giao dịch; xác nhận đúng nội dung khi cần sự đồng ý của người dùng; áp dụng hạn mức, giám sát và quy trình thu hồi. Attestation và bảo vệ phần cứng là các lớp hỗ trợ, không thay thế kiểm soát quyền và xác minh nghiệp vụ.

Khi đánh giá một thiết bị giữ khóa, câu hỏi không chỉ là “đối thủ có lấy được khóa riêng không?” mà còn là “đối thủ có thể khiến thiết bị ký điều gì, trong ngữ cảnh nào và với quyền của ai?”. Trả lời được câu hỏi thứ hai giúp giới hạn việc lạm dụng ngay cả khi khóa vẫn luôn nằm trong miền bảo vệ.
