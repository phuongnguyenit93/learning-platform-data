# Điểm neo tin cậy và kho chứng chỉ tin cậy

Trong hạ tầng khóa công khai (PKI), một chứng chỉ có chữ ký hợp lệ chưa đủ để hệ thống chấp nhận danh tính được ghi trong chứng chỉ. Bên xác thực cần một cơ sở tin cậy để quyết định khóa của tổ chức phát hành nào được phép xác nhận danh tính, và cần áp dụng chính sách phù hợp với mục đích đang xác thực. **Điểm neo tin cậy (trust anchor)** và **kho chứng chỉ tin cậy (trust store)** cung cấp cơ sở đó.

Điểm neo tin cậy là thông tin khóa và chính sách mà bên xác thực chấp nhận làm điểm bắt đầu của một đường dẫn tin cậy. Kho tin cậy là nơi quản lý các điểm neo cùng thông tin và quy tắc liên quan. Cách lựa chọn, phân phối, cập nhật và thu hồi các điểm neo ảnh hưởng trực tiếp đến những danh tính mà hệ thống có thể chấp nhận. Nếu một CA không phù hợp được thêm vào kho tin cậy, chứng chỉ do CA đó phát hành có thể được chấp nhận ngoài dự kiến. Nếu một điểm neo hợp lệ bị xóa hoặc cấu hình sai, các kết nối hợp pháp có thể thất bại.

Bài học trình bày các khái niệm và nguyên tắc quản trị chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai. Các thuật ngữ như hệ điều hành, ứng dụng, thiết bị hay tổ chức được dùng để mô tả phạm vi quản lý; mỗi môi trường có thể tổ chức kho tin cậy theo cách khác nhau.

## 1. Điểm neo tin cậy là gì?

Điểm neo tin cậy là một đầu vào mà bên xác thực đã chấp nhận trước khi kiểm tra chuỗi chứng chỉ. Nó thường bao gồm khóa công khai của CA gốc hoặc chứng chỉ CA gốc, kèm các thuộc tính và ràng buộc cần thiết để áp dụng chính sách. Trong một số mô hình, điểm neo có thể là khóa công khai và tên định danh được cấu hình riêng, thay vì một chứng chỉ gốc đầy đủ.

Điểm neo không tự trở nên đáng tin chỉ vì nó có chữ ký hợp lệ hoặc tự ký. Một chứng chỉ gốc thường tự ký để thể hiện cấu trúc và kiểm tra tính nhất quán, nhưng chữ ký tự ký không chứng minh ai đã xác minh CA đó hoặc vì sao CA được phép phát hành chứng chỉ. Niềm tin đến từ quyết định quản trị: tổ chức hoặc người vận hành đã xác minh nguồn gốc, phạm vi, chính sách và phân phối điểm neo qua một kênh được bảo vệ.

Một điểm neo có thể được xem như lời tuyên bố của bên xác thực: “Trong phạm vi chính sách này, tôi chấp nhận khóa này làm cơ sở để xác minh các đường dẫn chứng chỉ phù hợp.” Lời tuyên bố đó cần giới hạn rõ mục đích, phạm vi danh tính, môi trường và điều kiện áp dụng. Không nên mặc định mọi CA trong kho tin cậy đều có quyền xác thực mọi loại danh tính.

### Điểm neo không nhất thiết là toàn bộ chuỗi chứng chỉ

Một đường dẫn chứng chỉ thường gồm chứng chỉ chủ thể, một hoặc nhiều CA trung gian và điểm neo. Điểm neo là cơ sở tin cậy được cấu hình cục bộ; nó có thể được dùng như điểm kết thúc logic của quá trình xác minh mà không nhất thiết phải được truyền như một chứng chỉ thông thường trong chuỗi.

```text
Chứng chỉ chủ thể (leaf)
          |
          v
CA trung gian
          |
          v
CA cấp cao hơn (nếu có)
          |
          v
Điểm neo tin cậy đã được cấu hình
          |
          v
Chính sách chấp nhận đường dẫn
```

Các chứng chỉ trung gian giúp nối khóa của chủ thể với điểm neo. Bên xác thực cần kiểm tra chữ ký, thời hạn, giới hạn CA, mục đích sử dụng, ràng buộc tên và các chính sách liên quan trên đường dẫn. Việc tìm thấy một chuỗi chữ ký có thể nối đến một chứng chỉ trong kho chưa tự động có nghĩa đường dẫn đó được phép.

## 2. Kho chứng chỉ tin cậy là gì?

Kho chứng chỉ tin cậy (trust store) là tập hợp được quản lý của các điểm neo và thông tin chính sách mà một bên xác thực dùng để đưa ra quyết định. Tùy môi trường, kho có thể chứa chứng chỉ CA gốc, khóa công khai, thông tin nhận diện CA, phạm vi sử dụng, trạng thái tin cậy hoặc danh sách các CA bị cấm.

Kho tin cậy không nhất thiết là một tệp đơn lẻ. Nó có thể là một dịch vụ quản trị, một kho dữ liệu được bảo vệ, cấu hình của thiết bị, danh mục của tổ chức hoặc một phần của môi trường thực thi. Điều quan trọng là xác định được nguồn dữ liệu nào có thẩm quyền, thành phần nào đọc dữ liệu đó và quy tắc nào quyết định một điểm neo có hiệu lực.

### Các phạm vi kho tin cậy thường gặp

| Phạm vi | Mục đích điển hình | Rủi ro cần quản lý |
|---|---|---|
| Toàn môi trường hoặc thiết bị | Dùng chung cho nhiều dịch vụ và ứng dụng | Một thay đổi có thể ảnh hưởng đến nhiều thành phần |
| Riêng ứng dụng hoặc dịch vụ | Giới hạn CA được chấp nhận cho một mục đích cụ thể | Cần duy trì cấu hình và cập nhật riêng |
| Tổ chức hoặc miền quản trị | Tin cậy CA nội bộ cho người dùng, thiết bị hoặc workload | Cần quản trị cấp phát, quyền thêm CA và phạm vi tổ chức |
| Môi trường thử nghiệm hoặc phát triển | Phục vụ kiểm thử trong phạm vi cô lập | Tránh đưa điểm neo thử nghiệm vào môi trường thật |
| Danh mục hoặc dịch vụ tin cậy tập trung | Phân phối chính sách thống nhất cho nhiều bên xác thực | Cần bảo vệ kênh phân phối, tính toàn vẹn và khả năng sẵn sàng |

Một bên xác thực có thể tham chiếu nhiều kho cùng lúc. Ví dụ, một ứng dụng có thể dùng tập CA công cộng cho danh tính máy chủ Internet và tập CA riêng cho danh tính dịch vụ nội bộ. Chính sách phải xác định thứ tự, phạm vi và điều kiện khi các nguồn tin cậy khác nhau cùng có thể áp dụng.

### Trust store không phải kho lưu mọi chứng chỉ đã gặp

Một hệ thống có thể lưu chứng chỉ chủ thể hoặc chứng chỉ trung gian để hỗ trợ xây dựng đường dẫn, nhưng việc lưu trữ không đồng nghĩa với tin cậy. Chứng chỉ được tải từ một kết nối, nhận trong email hoặc tìm thấy trong bộ nhớ đệm không tự trở thành điểm neo. Cần phân biệt rõ:

- **Kho tin cậy:** chứa các điểm neo và chính sách được chấp nhận.
- **Bộ nhớ đệm chứng chỉ:** giữ chứng chỉ đã nhận hoặc đã sử dụng để hỗ trợ xử lý, không tự cấp quyền tin cậy.
- **Kho chứng chỉ cá nhân hoặc kho khóa:** lưu chứng chỉ và có thể cả khóa riêng của một chủ thể, với mục đích quản lý danh tính và sử dụng khóa.
- **Danh sách thu hồi hoặc trạng thái thu hồi:** cho biết chứng chỉ cụ thể có bị thu hồi hay không; đây không phải danh sách CA gốc được tin cậy.

Nhập nhằng các loại kho này có thể dẫn đến lỗi nghiêm trọng. Ví dụ, tự động thêm mọi chứng chỉ trung gian nhận được vào danh sách CA tin cậy sẽ mở rộng miền tin cậy mà không có phê duyệt.

## 3. Cách một điểm neo tham gia xác minh chuỗi

Quá trình xác minh thường có hai công việc liên quan: **xây dựng đường dẫn** và **xác thực đường dẫn**. Xây dựng đường dẫn tìm một chuỗi chứng chỉ có quan hệ phát hành phù hợp. Xác thực đường dẫn kiểm tra xem chuỗi đó có đáp ứng các quy tắc mật mã, thời gian, mục đích, ràng buộc và chính sách để kết thúc ở một điểm neo được chấp nhận hay không.

Một quy trình khái quát:

1. Nhận chứng chỉ của chủ thể cần xác thực.
2. Tìm chứng chỉ phát hành tương ứng cho từng mắt xích, có thể từ chứng chỉ được cung cấp, nguồn đã biết hoặc kho chứng chỉ trung gian.
3. Xây dựng một hoặc nhiều đường dẫn ứng viên đến các điểm neo có thể áp dụng.
4. Kiểm tra chữ ký và các ràng buộc của từng chứng chỉ trong đường dẫn.
5. Kiểm tra thời hạn hiệu lực, mục đích, giới hạn CA, chính sách chứng chỉ và các điều kiện liên quan.
6. Áp dụng chính sách tin cậy của điểm neo và mục tiêu xác thực.
7. Chấp nhận đường dẫn phù hợp hoặc từ chối nếu không có đường dẫn nào đạt yêu cầu.

```text
Chứng chỉ chủ thể
      |
      v
Tìm chứng chỉ phát hành
      |
      v
Tạo đường dẫn ứng viên
      |
      v
Kiểm tra chữ ký và ràng buộc
      |
      v
Kiểm tra thời hạn, mục đích, tên và chính sách
      |
      v
Đối chiếu điểm neo và phạm vi tin cậy
      |
  +---+---+
  |       |
  v       v
Đạt     Không đạt
  |       |
  v       v
Tiếp tục  Từ chối
 xác thực
```

Một chứng chỉ có thể nối chữ ký đến CA gốc nhưng vẫn bị từ chối do CA không được phép phát hành loại chứng chỉ đó, chứng chỉ chủ thể không đúng mục đích, tên không khớp, chứng chỉ hết hạn hoặc chính sách của điểm neo không cho phép. Điểm neo là điều kiện cần của đường dẫn, không phải sự thay thế cho các kiểm tra còn lại.

### Một điểm neo, nhiều đường dẫn

Trong một PKI có nhiều CA trung gian, cùng một chứng chỉ chủ thể có thể có nhiều đường dẫn hợp lệ về mặt cấu trúc. Một CA trung gian có thể được ký chéo bởi nhiều CA cấp cao, hoặc các chứng chỉ trung gian có thể được phân phối khác nhau ở các môi trường. Bên xác thực phải chọn đường dẫn phù hợp với điểm neo và chính sách được phép; không nên chọn đường dẫn chỉ vì nó là đường đầu tiên tìm thấy.

Đường dẫn khác nhau có thể tạo ra kết quả khác nhau về thời hạn, thuật toán, giới hạn tên hoặc chính sách. Vì vậy, cần kiểm tra chính đường dẫn được chọn, không chỉ kiểm tra rằng “có một chứng chỉ gốc nào đó” trong kho.

## 4. Phạm vi và mục đích tin cậy

Một kho tin cậy rộng có thể giúp nhiều dịch vụ hoạt động thuận tiện, nhưng cũng mở rộng số tổ chức có khả năng xác nhận danh tính cho bên xác thực. Khi thêm một CA, cần hiểu CA đó có thể phát hành chứng chỉ cho ai, loại danh tính nào, trong phạm vi nào và theo quy trình kiểm soát nào.

Chính sách tin cậy có thể giới hạn theo:

- **Mục đích:** xác thực máy chủ, xác thực máy khách, ký tài liệu, ký mã, xác thực thiết bị hoặc mục đích khác.
- **Namespace danh tính:** tên miền, tên dịch vụ, URI, tổ chức, tenant hoặc nhóm thiết bị được phép.
- **Môi trường:** sản xuất, thử nghiệm, quản trị nội bộ hoặc mạng đối tác.
- **Loại chủ thể:** người dùng, máy chủ, workload, thiết bị hoặc CA trung gian.
- **Thuật toán và độ mạnh:** loại khóa, tham số và thuật toán chữ ký được chấp nhận.
- **Thời gian và trạng thái:** thời hạn, thu hồi, thời điểm bắt đầu hoặc kết thúc tin cậy.
- **Ràng buộc phát hành:** CA được phép phát hành loại chứng chỉ nào và qua những CA trung gian nào.

Ví dụ, tổ chức có thể chấp nhận một CA nội bộ để xác thực workload thuộc namespace `service.internal`, nhưng không chấp nhận CA đó cho tên miền công cộng. Một CA phục vụ ký tài liệu có thể không được chấp nhận để xác thực máy chủ. Cùng một khóa CA không nên được mặc định có quyền trên mọi mục đích chỉ vì nó nằm trong kho.

### Phân biệt tin cậy CA và tin cậy một chứng chỉ cụ thể

Tin cậy một CA thường có nghĩa là chấp nhận các chứng chỉ đáp ứng chính sách được CA đó hoặc chuỗi CA được phép phát hành. Đây là phạm vi rộng hơn việc tin cậy một chứng chỉ cụ thể. Trong một số tình huống, hệ thống có thể ghim khóa hoặc chứng chỉ của một dịch vụ cụ thể để giới hạn danh tính được chấp nhận. Cách ghim đó cần có quy trình thay đổi và dự phòng khi khóa được luân chuyển; nếu không, việc thay khóa hợp lệ có thể làm dịch vụ gián đoạn.

Ghim chứng chỉ hoặc khóa có thể bổ sung một ràng buộc hẹp cho một kết nối, nhưng không tự thay thế việc quản trị trust anchor trong PKI rộng. Phải xác định rõ ghim áp dụng cho danh tính nào, trong bao lâu, ai cập nhật và cách khôi phục khi khóa bị lộ.

## 5. Nguồn gốc và phân phối điểm neo

Điểm neo chỉ đáng tin khi bên xác thực có căn cứ tin rằng dữ liệu nhận được chính là điểm neo đã được phê duyệt. Kẻ tấn công có thể đạt mục tiêu mà không cần phá thuật toán chữ ký: chỉ cần thêm khóa của họ vào kho tin cậy hoặc thay khóa CA hợp lệ bằng khóa khác.

Các nguồn phân phối có thể gồm:

- Cài đặt và cấu hình ban đầu được kiểm soát bởi tổ chức.
- Cập nhật bảo mật hoặc gói cấu hình được xác minh nguồn phát hành.
- Hệ thống quản trị thiết bị hoặc danh mục tin cậy tập trung.
- Quy trình đăng ký và cấp phát có xác minh danh tính của quản trị viên.
- Kênh phân phối ngoài băng có xác minh dấu vân tay khóa hoặc thông tin xác thực tương đương.

Kênh phân phối cần bảo đảm tính xác thực và toàn vẹn; trong nhiều trường hợp cần cả tính bí mật để tránh lộ cấu hình nhạy cảm. Người nhận phải xác minh nguồn phát hành và tính toàn vẹn trước khi áp dụng. Nếu một bản cập nhật kho tin cậy có thể được cài đặt mà không kiểm tra chữ ký, đối thủ kiểm soát kênh cập nhật có thể thay đổi cơ sở tin cậy của hệ thống.

### Xác minh trước khi thêm

Trước khi thêm một điểm neo mới, cần xác minh ít nhất:

1. Danh tính và thẩm quyền của bên yêu cầu thêm điểm neo.
2. Nguồn gốc khóa hoặc chứng chỉ CA qua một kênh độc lập đáng tin cậy.
3. Dấu vân tay hoặc định danh mật mã của khóa nhận được khớp với thông tin đã xác nhận.
4. Phạm vi phát hành, chính sách chứng chỉ và mục đích mà CA được phép phục vụ.
5. Thời hạn, thuật toán, độ mạnh khóa và các ràng buộc áp dụng.
6. Chủ sở hữu vận hành, người phê duyệt, thời hạn xem xét và kế hoạch loại bỏ.

Không nên chấp nhận một CA chỉ vì một kết nối báo lỗi “không tin cậy” hoặc vì một tài liệu hướng dẫn yêu cầu tắt kiểm tra chứng chỉ. Cần tìm nguyên nhân chuỗi không hợp lệ và xác minh liệu điểm neo có thực sự thuộc miền tin cậy dự kiến hay không.

## 6. Quản trị vòng đời điểm neo

Điểm neo cần được quản lý từ lúc đề xuất đến khi loại bỏ. Một quy trình chỉ tập trung vào cài đặt ban đầu sẽ bỏ qua các rủi ro phát sinh khi CA thay khóa, hết hạn, bị xâm phạm hoặc không còn được tổ chức chấp nhận.

| Giai đoạn | Hoạt động cần thực hiện | Bằng chứng quản trị nên lưu |
|---|---|---|
| Đề xuất | Xác định nhu cầu, phạm vi danh tính và mục đích | Yêu cầu, chủ sở hữu, lý do và phạm vi |
| Thẩm định | Xác minh CA, quy trình phát hành, khóa, thuật toán và rủi ro | Kết quả thẩm định, dấu vân tay, người phê duyệt |
| Phê duyệt | Chấp thuận phạm vi và điều kiện tin cậy | Quyết định, thời hạn và ngoại lệ được phép |
| Phân phối | Cài đặt qua kênh quản trị có xác minh | Phiên bản cấu hình, nguồn phát hành và nhật ký áp dụng |
| Giám sát | Theo dõi thay đổi, chứng chỉ phát hành, sự cố và trạng thái CA | Nhật ký, cảnh báo và kết quả rà soát |
| Luân chuyển | Chuẩn bị điểm neo hoặc khóa mới, cập nhật các bên liên quan | Kế hoạch chuyển đổi và kết quả kiểm tra |
| Loại bỏ | Ngừng chấp nhận, xóa hoặc đánh dấu không tin cậy theo chính sách | Thời điểm, lý do và xác nhận các bên đã cập nhật |

### Thêm mới và luân chuyển CA

Khi thay CA hoặc khóa gốc, có thể cần giai đoạn chuyển tiếp để các bên cập nhật trước khi CA cũ ngừng hoạt động. Trong thời gian này, cả điểm neo cũ và mới có thể được chấp nhận theo phạm vi có giới hạn. Kế hoạch cần xác định thời điểm bắt đầu, thời điểm kết thúc, chứng chỉ nào được phát hành dưới mỗi CA và cách kiểm tra các đường dẫn trước khi chuyển hoàn toàn.

Không nên để giai đoạn chuyển tiếp kéo dài vô thời hạn. Khi kết thúc, điểm neo cũ phải bị loại khỏi các kho liên quan hoặc được đánh dấu không còn được chấp nhận cho mục đích đó. Việc chỉ ngừng phát hành chứng chỉ mới dưới CA cũ không ngăn các chứng chỉ cũ tiếp tục được chấp nhận nếu điểm neo vẫn còn hiệu lực.

### Khi điểm neo hoặc khóa CA bị xâm phạm

Nếu khóa riêng của CA bị lộ hoặc CA bị phát hiện phát hành sai, phải đánh giá phạm vi chứng chỉ bị ảnh hưởng, thời điểm xâm phạm có thể xảy ra, các hệ thống tin cậy CA đó và hành động cần thực hiện. Tùy mức độ, có thể cần ngừng chấp nhận điểm neo, cập nhật trust store, thu hồi chứng chỉ liên quan, cấp lại danh tính và điều tra các phiên hoặc giao dịch đã được xác thực.

Loại bỏ một CA khỏi kho có thể gây gián đoạn dịch vụ, nhưng tiếp tục tin cậy một CA bị xâm phạm có thể cho phép đối thủ giả mạo danh tính. Quyết định ứng phó phải dựa trên mức độ rủi ro và phạm vi ảnh hưởng, có thông báo và kế hoạch cập nhật cho các bên liên quan.

## 7. Kho tin cậy và trạng thái thu hồi là hai lớp khác nhau

Điểm neo trả lời câu hỏi “tôi chấp nhận cơ sở phát hành nào?”. Trạng thái thu hồi trả lời câu hỏi “chứng chỉ cụ thể này còn được chấp nhận hay đã bị thu hồi?”. Hai lớp kiểm tra bổ sung cho nhau.

Một CA vẫn có thể là điểm neo hợp lệ trong khi một chứng chỉ do CA đó phát hành đã bị thu hồi. Ngược lại, một chứng chỉ chưa bị thu hồi vẫn không được chấp nhận nếu chuỗi của nó không kết thúc ở điểm neo được phép hoặc danh tính không khớp. Các cơ chế như danh sách thu hồi chứng chỉ (CRL) và giao thức kiểm tra trạng thái chứng chỉ trực tuyến (OCSP) cung cấp thông tin về chứng chỉ; chúng không tự quyết định CA nào được tin cậy.

Khi trạng thái thu hồi không thể truy cập, hệ thống cần có chính sách rõ ràng: từ chối, dùng trạng thái đã lưu trong giới hạn thời gian, hoặc tiếp tục theo một ngoại lệ có kiểm soát. Chính sách này phải phù hợp với độ nhạy của tài nguyên và khả năng vận hành. Không nên nhầm việc không truy cập được dịch vụ thu hồi với bằng chứng rằng chứng chỉ vẫn hợp lệ.

## 8. Rủi ro khi quản lý kho tin cậy không đúng

| Lỗi quản trị | Tác động có thể xảy ra | Biện pháp kiểm soát |
|---|---|---|
| Thêm CA không được thẩm định | Mở rộng miền danh tính mà hệ thống chấp nhận | Phê duyệt, xác minh nguồn gốc và giới hạn phạm vi |
| Tin cậy quá rộng cho toàn môi trường | Một CA có thể xác thực danh tính ngoài mục đích dự kiến | Phân tách kho theo ứng dụng, mục đích hoặc namespace |
| Phân phối trust store qua kênh không xác thực | Đối thủ thay hoặc thêm điểm neo | Xác minh chữ ký, nguồn phát hành và tính toàn vẹn cập nhật |
| Không rà soát điểm neo cũ | CA không còn phù hợp tiếp tục được chấp nhận | Kiểm kê, chủ sở hữu và lịch rà soát định kỳ |
| Loại bỏ điểm neo quá sớm | Kết nối hợp pháp thất bại, hệ thống gián đoạn | Lập kế hoạch luân chuyển và kiểm tra phụ thuộc |
| Chỉ kiểm tra chữ ký CA | Chứng chỉ sai tên, sai mục đích hoặc hết hạn vẫn có thể bị chấp nhận | Xác thực đầy đủ đường dẫn và danh tính |
| Nhầm kho chứng chỉ với kho tin cậy | Chứng chỉ nhận từ bên ngoài bị tin cậy ngoài ý muốn | Phân biệt lưu trữ, bộ nhớ đệm và điểm neo |
| Không ghi nhận thay đổi | Khó điều tra nguồn gốc một quyết định tin cậy | Nhật ký, kiểm toán và kiểm soát thay đổi |
| Không xử lý CA bị xâm phạm | Chứng chỉ giả tiếp tục được chấp nhận | Kế hoạch ứng phó, loại bỏ điểm neo và cấp lại chứng chỉ |

Một lỗi phổ biến là thêm chứng chỉ của máy chủ vào danh sách CA tin cậy để khắc phục nhanh lỗi kết nối. Hành động đó có thể biến một ngoại lệ cho một máy chủ thành một quyết định tin cậy rộng hơn mức cần thiết. Nếu cần tin cậy một dịch vụ cụ thể, hãy dùng cơ chế giới hạn danh tính phù hợp và có kế hoạch thay đổi, thay vì vô tình cấp quyền phát hành cho một chứng chỉ chủ thể.

## 9. Thiết kế chính sách kho tin cậy

Một chính sách kho tin cậy tốt cần trả lời các câu hỏi sau:

- Ai có quyền đề xuất, phê duyệt, phân phối và loại bỏ điểm neo?
- Mỗi điểm neo phục vụ danh tính và mục đích nào?
- Phạm vi tin cậy là toàn tổ chức, một môi trường, một ứng dụng hay một namespace?
- Cơ chế nào xác minh nguồn gốc và tính toàn vẹn của bản cập nhật?
- Làm sao phát hiện điểm neo bị thêm, xóa hoặc thay đổi ngoài quy trình?
- Thời hạn rà soát và điều kiện hết hiệu lực của một điểm neo là gì?
- Khi CA thay khóa hoặc bị xâm phạm, hệ thống cập nhật và ứng phó như thế nào?
- Những bên nào phụ thuộc vào điểm neo trước khi có thể loại bỏ nó?
- Có chính sách riêng cho CA công cộng, CA nội bộ, đối tác và môi trường thử nghiệm không?
- Bằng chứng kiểm toán nào cần được lưu và trong bao lâu?

### Nguyên tắc tối thiểu cần duy trì

1. Chỉ thêm điểm neo khi có nhu cầu và phê duyệt rõ ràng.
2. Xác minh khóa hoặc chứng chỉ qua nguồn độc lập đáng tin cậy.
3. Giới hạn phạm vi theo mục đích, danh tính và môi trường.
4. Phân biệt trust store với kho chứng chỉ và trạng thái thu hồi.
5. Bảo vệ kênh phân phối, quyền quản trị và tính toàn vẹn cấu hình.
6. Kiểm kê, rà soát và loại bỏ điểm neo không còn cần thiết.
7. Chuẩn bị quy trình luân chuyển và ứng phó khi CA bị xâm phạm.
8. Ghi nhận quyết định và thay đổi để có thể kiểm toán.

## 10. Ví dụ về quyết định tin cậy

Một tổ chức có hai nhóm dịch vụ: dịch vụ công khai cho khách hàng và dịch vụ nội bộ giữa các workload. Nhóm dịch vụ công khai cần xác thực tên máy chủ theo hệ thống CA công cộng. Nhóm nội bộ dùng danh tính workload được phát hành bởi CA riêng của tổ chức.

Nếu mọi CA công cộng và CA nội bộ được đặt trong một kho chung không có giới hạn mục đích, một chứng chỉ từ miền này có thể được ứng dụng ở miền kia chấp nhận ngoài ý muốn nếu các kiểm tra danh tính và chính sách không được cấu hình đầy đủ. Thiết kế tốt hơn phân tách hoặc giới hạn các tập tin cậy theo mục đích: thành phần xác thực máy chủ công khai chỉ sử dụng chính sách CA công cộng cần thiết; thành phần xác thực workload nội bộ chỉ chấp nhận CA nội bộ và namespace đã đăng ký.

Khi CA nội bộ được thay khóa, tổ chức phân phối điểm neo mới qua kênh quản trị đã xác minh. Trong thời gian chuyển đổi, các workload được cấu hình để xây dựng đường dẫn đến điểm neo mới và kiểm thử trước khi điểm neo cũ bị loại bỏ. Sau thời hạn chuyển đổi, CA cũ không còn được chấp nhận cho danh tính mới. Nhật ký cập nhật cho biết thành phần nào đã nhận cấu hình mới và thành phần nào còn chưa cập nhật.

Ví dụ này cho thấy kho tin cậy không chỉ là nơi lưu chứng chỉ gốc. Nó thể hiện ranh giới tổ chức, mục đích xác thực và quy trình quản trị danh tính trong suốt vòng đời.

## 11. Quy trình rà soát một điểm neo trước khi chấp nhận

Khi nhận đề xuất thêm một CA hoặc khóa gốc, người quản trị có thể thực hiện quy trình sau:

1. **Xác định nhu cầu:** dịch vụ nào cần điểm neo, danh tính nào sẽ được xác thực và vì sao các điểm neo hiện tại không đáp ứng?
2. **Xác minh nguồn gốc:** xác nhận CA và khóa công khai từ một kênh độc lập; đối chiếu dấu vân tay hoặc định danh mật mã.
3. **Đánh giá thẩm quyền:** xem xét quy trình xác minh danh tính, kiểm soát phát hành, bảo vệ khóa CA và năng lực ứng phó sự cố.
4. **Định nghĩa phạm vi:** ghi rõ mục đích, namespace, môi trường, loại chủ thể và các giới hạn cần áp dụng.
5. **Kiểm tra tương thích:** xác minh thuật toán, thời hạn, ràng buộc CA và đường dẫn chứng chỉ phù hợp chính sách.
6. **Phê duyệt và phân phối:** dùng quy trình quản trị có kiểm soát, xác thực nguồn cập nhật và ghi nhận phiên bản.
7. **Kiểm thử quyết định:** xác nhận chứng chỉ đúng được chấp nhận, chứng chỉ sai tên hoặc sai mục đích bị từ chối, và CA ngoài phạm vi không được chấp nhận.
8. **Giám sát và rà soát:** theo dõi thay đổi, sự cố, nhu cầu tiếp tục tin cậy và thời điểm loại bỏ.

Việc kiểm thử cần bao gồm cả trường hợp được phép và trường hợp phải từ chối. Chỉ xác nhận một kết nối hợp lệ hoạt động chưa đủ; cần chứng minh chính sách không mở rộng ngoài ý muốn. Các kiểm thử có thể dùng chứng chỉ thử nghiệm trong môi trường cô lập, không đưa điểm neo thử nghiệm vào kho của môi trường thật.

## 12. Những điều cần ghi nhớ

Điểm neo tin cậy là cơ sở khóa và chính sách mà bên xác thực chấp nhận làm điểm bắt đầu của đường dẫn chứng chỉ. Kho chứng chỉ tin cậy quản lý các điểm neo và quy tắc liên quan. Chữ ký tự ký của CA gốc không tự tạo ra niềm tin; nguồn gốc và thẩm quyền của điểm neo phải được xác minh qua quy trình quản trị đáng tin cậy.

Kho tin cậy cần được giới hạn theo mục đích, danh tính, namespace và môi trường. Nó phải được phân biệt với bộ nhớ đệm chứng chỉ, kho khóa cá nhân và thông tin thu hồi. Xác minh đường dẫn cần kiểm tra chữ ký, ràng buộc, thời hạn, mục đích và danh tính; điểm neo hợp lệ không làm cho mọi chứng chỉ trong chuỗi tự động được chấp nhận.

Cuối cùng, điểm neo là một phần của vòng đời bảo mật. Tổ chức cần có quy trình thẩm định, phê duyệt, phân phối, kiểm kê, rà soát, luân chuyển và loại bỏ; đồng thời chuẩn bị ứng phó khi khóa CA bị xâm phạm. Quản trị kho tin cậy chặt chẽ giúp hệ thống chỉ chấp nhận những danh tính nằm trong ranh giới tin cậy đã được xác định và phê duyệt.
