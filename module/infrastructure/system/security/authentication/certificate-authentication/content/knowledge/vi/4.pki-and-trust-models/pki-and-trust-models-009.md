# Chuỗi do máy khách cung cấp và điểm neo do bên xác minh quản lý

Trong xác thực bằng chứng chỉ số, bên được xác thực thường gửi chứng chỉ của mình cùng một số chứng chỉ CA trung gian để bên kia có thể kiểm tra đường dẫn chứng chỉ. Tuy nhiên, việc nhận được một chuỗi chứng chỉ không có nghĩa là phải tin chuỗi đó. Bên xác minh cần tự quyết định điểm neo tin cậy (trust anchor) nào được chấp nhận, thường thông qua kho tin cậy hoặc cấu hình chính sách do tổ chức quản lý.

Sự phân chia trách nhiệm này là cốt lõi của mô hình PKI: bên gửi cung cấp thông tin cần thiết để xây dựng đường dẫn, còn bên xác minh dùng các điểm neo mà mình đã tin cậy để xác định liệu chứng chỉ có thể được chấp nhận hay không. Một chứng chỉ gốc do đối tác gửi kèm không tự trở thành đáng tin cậy chỉ vì nó xuất hiện trong chuỗi.

Bài học trình bày các nguyên tắc PKI ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Chuỗi chứng chỉ và đường dẫn chứng chỉ

Một chứng chỉ đầu cuối (end-entity certificate), chẳng hạn chứng chỉ máy chủ hoặc chứng chỉ người dùng, thường được ký bởi một CA trung gian (intermediate CA). CA trung gian có thể được ký bởi một CA cấp cao hơn. Đường dẫn này tiếp tục cho đến khi gặp một điểm neo tin cậy mà bên xác minh đã chấp nhận.

Ví dụ đơn giản:

```text
Chứng chỉ máy chủ
       |
       | được ký bởi
       v
CA trung gian
       |
       | được ký bởi
       v
CA gốc (root CA)
       |
       | được bên xác minh cấu hình làm điểm neo tin cậy
       v
Chính sách / kho tin cậy của bên xác minh
```

Trong thực tế, đường dẫn có thể có nhiều CA trung gian, có thể kết thúc tại một root CA hoặc một điểm neo được cấu hình riêng. Cũng có thể tồn tại nhiều đường dẫn hợp lệ khác nhau cho cùng một chứng chỉ đầu cuối, ví dụ khi CA trung gian được ký chéo bởi nhiều CA khác nhau.

Các thuật ngữ cần phân biệt:

- **Certificate chain:** tập chứng chỉ được dùng để hỗ trợ việc xây dựng đường dẫn xác minh.
- **Certification path:** đường dẫn có thứ tự từ chứng chỉ cần xác minh qua các chứng chỉ CA phát hành đến một điểm neo tin cậy.
- **Trust anchor:** thông tin khóa công khai và danh tính CA hoặc một cấu hình tin cậy tương đương mà bên xác minh chấp nhận làm điểm bắt đầu tin cậy cho việc xác minh đường dẫn.

Trust anchor thường được biểu diễn bằng chứng chỉ root tự ký, nhưng khái niệm điểm neo tin cậy không chỉ là “một chứng chỉ có chữ ký tự ký”. Nó là một thông tin tin cậy được bên xác minh cài đặt hoặc chấp nhận thông qua quy trình quản trị.

## 2. Bên gửi cung cấp chuỗi nào?

Trong một phiên xác thực, bên được xác thực thường gửi:

1. Chứng chỉ đầu cuối của chính mình.
2. Các chứng chỉ CA trung gian cần thiết để nối chứng chỉ đầu cuối với một CA cấp cao hơn.
3. Có thể có thêm chứng chỉ hỗ trợ đường dẫn thay thế, tùy giao thức và cách triển khai.

Thông thường, bên gửi không cần gửi root CA đã được bên nhận tin cậy sẵn. Root CA thường nằm trong kho tin cậy được quản lý bởi hệ điều hành, tổ chức, thiết bị hoặc ứng dụng. Một số giao thức hoặc môi trường có thể truyền thêm chứng chỉ root, nhưng bên nhận vẫn phải áp dụng chính sách tin cậy của mình.

Ví dụ, một dịch vụ có thể gửi:

```text
Chứng chỉ: api.example.org
Chứng chỉ: Example Issuing CA 02
```

Trong khi đó, bên xác minh đã có điểm neo:

```text
Điểm neo tin cậy cục bộ:
Example Root CA
```

Bên xác minh kết hợp chứng chỉ nhận được với điểm neo cục bộ để xây dựng và xác minh đường dẫn. Nếu dịch vụ gửi kèm một chứng chỉ `Example Root CA` khác mà bên xác minh chưa tin cậy, việc gửi thêm đó không làm thay đổi chính sách tin cậy.

## 3. Vì sao trust anchor phải do bên xác minh quản lý?

Nếu bên gửi có thể tự chọn điểm neo tin cậy cho bên nhận, kẻ tấn công có thể tạo CA riêng, ký một chứng chỉ giả mạo danh tính và gửi cả chuỗi của CA đó. Nếu bên nhận tự động tin mọi root được gửi đến, bất kỳ ai cũng có thể tự tạo một hệ thống tin cậy riêng và yêu cầu bên nhận chấp nhận.

Vì vậy, bên xác minh phải kiểm soát nguồn gốc của trust anchor. Các nguồn tin cậy thường gặp gồm:

- Kho root CA được phân phối và quản lý bởi hệ điều hành hoặc nhà cung cấp nền tảng.
- Kho tin cậy nội bộ do tổ chức quản trị để xác thực dịch vụ, người dùng hoặc thiết bị trong phạm vi riêng.
- Điểm neo được cấu hình rõ cho một ứng dụng, một miền nghiệp vụ hoặc một quan hệ đối tác.
- Khóa công khai hoặc dấu vân tay được trao đổi qua một kênh tin cậy và được chấp nhận theo quy trình quản trị.

Việc thêm hoặc loại bỏ trust anchor là thay đổi bảo mật có ảnh hưởng rộng. Thêm một root CA có thể làm cho nhiều chứng chỉ do CA đó phát hành được xem xét chấp nhận; loại bỏ một root có thể làm gián đoạn nhiều kết nối. Vì vậy, cần có chủ sở hữu, phê duyệt, kiểm tra nguồn gốc, ghi nhận thay đổi và quy trình phân phối an toàn.

## 4. Chứng chỉ do đối tác gửi không tự tạo ra niềm tin

Chữ ký hợp lệ chỉ cho biết chứng chỉ được ký bằng khóa riêng tương ứng với khóa công khai của bên phát hành được nêu. Nó không tự chứng minh bên phát hành là đáng tin cậy đối với người nhận.

Hãy xét tình huống sau:

1. Một máy chủ giả mạo tạo cặp khóa riêng/công khai của riêng nó.
2. Máy chủ tạo một CA tự ký và dùng CA đó ký chứng chỉ có tên giống một dịch vụ hợp lệ.
3. Máy chủ gửi chứng chỉ đầu cuối, chứng chỉ CA và chứng chỉ root tự ký đến bên xác minh.
4. Chữ ký trong chuỗi có thể đều hợp lệ về mặt toán học.

Nếu bên xác minh chỉ kiểm tra rằng các chữ ký khớp nhau mà không kiểm tra điểm neo tin cậy, nó có thể chấp nhận danh tính giả. Quy trình đúng phải kiểm tra xem đường dẫn có kết thúc tại trust anchor được chấp nhận hay không, đồng thời kiểm tra tên, thời hạn, mục đích sử dụng, giới hạn CA và các chính sách liên quan.

Do đó, cần phân biệt **tính hợp lệ mật mã của chữ ký** với **tính tin cậy của đường dẫn chứng chỉ**. Hai yếu tố này liên quan nhưng không đồng nghĩa.

## 5. Xây dựng và xác minh đường dẫn

Bên xác minh thường thực hiện hai công việc có liên quan:

- **Path building:** tìm các chứng chỉ có thể nối từ chứng chỉ đầu cuối qua các CA phát hành đến một điểm neo tin cậy phù hợp.
- **Path validation:** kiểm tra đường dẫn đã chọn có đáp ứng các quy tắc và chính sách xác minh hay không.

Quá trình xây dựng đường dẫn có thể dùng chứng chỉ do đối tác gửi, chứng chỉ đã lưu trong bộ nhớ đệm hoặc chứng chỉ trung gian được lấy từ nguồn phân phối được chấp nhận. Quá trình xác minh sau đó phải kiểm tra các thuộc tính của từng chứng chỉ và điểm neo tin cậy.

Những kiểm tra quan trọng thường gồm:

1. Chữ ký của từng CA trên chứng chỉ cấp dưới có hợp lệ không?
2. Đường dẫn có kết thúc tại trust anchor được bên xác minh chấp nhận không?
3. Chứng chỉ có nằm trong thời hạn hiệu lực tại thời điểm đánh giá không?
4. Chứng chỉ đầu cuối có xác định đúng danh tính hoặc tên mà bên xác minh đang cần không?
5. Key Usage và Extended Key Usage có cho phép mục đích đang sử dụng không?
6. Basic Constraints, giới hạn độ sâu đường dẫn và Name Constraints có được tuân thủ không?
7. Chính sách chứng chỉ có đáp ứng yêu cầu của bên xác minh không?
8. Trạng thái thu hồi có được kiểm tra theo chính sách áp dụng không?
9. Thuật toán và độ mạnh khóa có nằm trong cấu hình được chấp nhận không?

Một đường dẫn có chữ ký hợp lệ nhưng vi phạm giới hạn CA hoặc không khớp tên dịch vụ vẫn phải bị từ chối. Việc xây dựng được đường dẫn chỉ là bước tìm ứng viên; việc xác minh chính sách mới quyết định đường dẫn có được chấp nhận.

## 6. Xử lý khi bên gửi thiếu chứng chỉ trung gian

Một lỗi vận hành phổ biến là máy chủ chỉ gửi chứng chỉ đầu cuối mà bỏ qua một hoặc nhiều chứng chỉ trung gian cần thiết. Bên xác minh có thể không xây dựng được đường dẫn, dù chứng chỉ đầu cuối và CA phát hành đều hợp lệ.

Trong một số môi trường, chứng chỉ trung gian có thể đã có trong bộ nhớ đệm hoặc được lấy từ một địa chỉ phân phối chứng chỉ được công bố trong phần mở rộng phù hợp. Tuy nhiên:

- Chứng chỉ lấy từ mạng chỉ là dữ liệu hỗ trợ xây dựng đường dẫn, không tự trở thành trust anchor.
- Nguồn tải chứng chỉ cần được xử lý theo chính sách an toàn; việc tải được chứng chỉ không thay thế xác minh chữ ký và đường dẫn.
- Hệ thống không nên bỏ qua xác minh chỉ vì không lấy được chứng chỉ trung gian.
- Bên phát hành nên cấu hình chuỗi gửi đi đầy đủ theo yêu cầu của giao thức và nhóm khách hàng dự kiến.

Nếu không thể xây dựng đường dẫn hợp lệ bằng thông tin sẵn có, bên xác minh có thể từ chối xác thực và ghi nhận nguyên nhân. Đây là lỗi cấu hình chuỗi hoặc thiếu dữ liệu cần thiết, không phải lý do để tự động tin chứng chỉ đầu cuối.

## 7. Nhiều đường dẫn và chứng chỉ ký chéo

Một CA trung gian có thể có nhiều chứng chỉ mang cùng khóa công khai nhưng được ký bởi các CA cấp cao khác nhau. Đây là trường hợp thường gặp trong mô hình cross-signing. Một chứng chỉ đầu cuối vì thế có thể được nối đến nhiều trust anchor khác nhau tùy tập chứng chỉ có sẵn và chính sách của bên xác minh.

Ví dụ:

```text
                    +--> CA trung gian (được CA gốc A ký)
Chứng chỉ đầu cuối -|
                    +--> CA trung gian (được CA gốc B ký)

CA gốc A: được bên xác minh tin cậy
CA gốc B: không có trong kho tin cậy của bên xác minh
```

Trong tình huống này, bên xác minh có thể chọn đường dẫn đi qua CA gốc A nếu mọi điều kiện khác đều hợp lệ. Việc đối tác gửi cả chứng chỉ theo đường dẫn B không buộc bên nhận phải chọn đường dẫn đó.

Path building có thể phụ thuộc vào chứng chỉ trung gian sẵn có, thứ tự tìm kiếm, chính sách, thời điểm hiệu lực và các giới hạn đường dẫn. Một đường dẫn thất bại không nhất thiết có nghĩa mọi đường dẫn khác cũng thất bại. Tuy nhiên, hệ thống chỉ được chấp nhận một đường dẫn nếu chính đường dẫn đó đáp ứng đầy đủ chính sách.

## 8. Trust anchor không nhất thiết là một chứng chỉ root thông thường

Trong nhiều hệ thống, trust anchor được lưu dưới dạng chứng chỉ root tự ký. Nhưng về mặt khái niệm, trust anchor là thông tin tin cậy được cấu hình cho thuật toán xác minh, thường gồm tên CA và khóa công khai cùng các ràng buộc liên quan. Một hệ thống có thể quản lý một điểm neo tin cậy theo dạng khác với chứng chỉ X.509 hoàn chỉnh.

Điều quan trọng là bên xác minh có một cơ sở tin cậy được thiết lập ngoài chuỗi không đáng tin do đối tác cung cấp. Nếu điểm neo được tạo hoặc cập nhật dựa trên chính chứng chỉ đang cần xác minh mà không có kênh xác nhận độc lập, quy trình có nguy cơ rơi vào vòng lặp tin cậy.

Ví dụ, tải một root certificate từ cùng máy chủ chưa được xác thực rồi tự động thêm nó vào kho tin cậy không tạo ra một cơ chế xác thực an toàn. Kênh phân phối trust anchor cần có tính xác thực và toàn vẹn độc lập, chẳng hạn thông qua quy trình quản trị thiết bị, gói cấu hình được ký bởi tổ chức hoặc xác minh dấu vân tay qua một kênh tin cậy đã thiết lập.

## 9. Quản lý kho tin cậy và thay đổi trust anchor

Kho tin cậy (trust store) là tập hợp các điểm neo hoặc chứng chỉ được chấp nhận làm cơ sở xác minh. Phạm vi kho tin cậy có thể là toàn hệ thống, một tổ chức, một ứng dụng, một miền nghiệp vụ hoặc một quan hệ đối tác cụ thể.

Quản lý kho tin cậy cần bao gồm:

- **Nguồn gốc:** ghi rõ ai phê duyệt điểm neo và nó được phân phối qua kênh nào.
- **Phạm vi:** xác định điểm neo áp dụng cho loại chủ thể, dịch vụ hoặc miền nào.
- **Thời hạn và chính sách:** xác định điều kiện sử dụng, giới hạn và yêu cầu rà soát định kỳ.
- **Thay thế:** lập kế hoạch khi CA thay khóa, thay chứng chỉ root hoặc chuyển sang CA khác.
- **Thu hồi niềm tin:** có quy trình loại bỏ điểm neo khi CA bị xâm phạm, không còn được chấp nhận hoặc không còn cần thiết.
- **Kiểm toán:** ghi nhận thay đổi, người phê duyệt, thời điểm và hệ thống nhận cấu hình.

Khi thay root CA, tổ chức có thể cần giai đoạn chuyển tiếp để các hệ thống nhận được điểm neo mới và các chứng chỉ mới. Nếu gỡ điểm neo cũ quá sớm, kết nối còn phụ thuộc vào CA cũ có thể bị gián đoạn. Nếu giữ điểm neo cũ quá lâu, hệ thống tiếp tục chấp nhận những đường dẫn không còn phù hợp. Cần có kế hoạch theo dõi mức sử dụng và mốc loại bỏ rõ ràng.

## 10. Ví dụ: xác minh chứng chỉ máy chủ

Giả sử một bên xác minh muốn kết nối đến `service.example.org`. Máy chủ gửi chứng chỉ đầu cuối và chứng chỉ CA trung gian. Bên xác minh có một kho tin cậy được quản lý trước đó.

Quy trình khái quát:

1. Nhận chứng chỉ máy chủ và các chứng chỉ trung gian được gửi kèm.
2. Xác định tên dịch vụ dự kiến và kiểm tra tên đó khớp với danh tính trong chứng chỉ đầu cuối, thường qua Subject Alternative Name.
3. Tìm đường dẫn từ chứng chỉ đầu cuối qua các CA trung gian đến một trust anchor có trong kho tin cậy.
4. Xác minh chữ ký và các ràng buộc trên từng chứng chỉ trong đường dẫn.
5. Kiểm tra thời hạn, mục đích sử dụng, giới hạn CA, chính sách và trạng thái thu hồi theo yêu cầu.
6. Trong quá trình bắt tay, xác minh bằng chứng máy chủ kiểm soát khóa riêng tương ứng với khóa công khai trong chứng chỉ.
7. Chỉ hoàn tất xác thực khi mọi điều kiện cần thiết đều đạt.

Nếu máy chủ gửi một root CA lạ, bên xác minh không thêm root đó vào kho tin cậy chỉ vì máy chủ cung cấp. Nếu máy chủ thiếu chứng chỉ trung gian, bên xác minh có thể tìm chứng chỉ từ nguồn được chấp nhận hoặc từ chối nếu không xây dựng được đường dẫn. Nếu có nhiều đường dẫn, bên xác minh chọn đường dẫn phù hợp với điểm neo và chính sách của mình.

Trong xác thực hai chiều, các nguyên tắc tương tự áp dụng khi máy chủ xác minh chứng chỉ máy khách. Máy chủ có thể dùng một kho tin cậy riêng dành cho danh tính người dùng, thiết bị hoặc workload được phép kết nối. Kho này có thể khác kho dùng để xác minh máy chủ công cộng.

## 11. Những lỗi thường gặp

| Lỗi | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| Tin root CA do đối tác gửi mà không xác minh độc lập | Đối tác có thể tự đưa CA do mình kiểm soát vào miền tin cậy. | Chỉ dùng trust anchor được bên xác minh phê duyệt và phân phối qua kênh tin cậy. |
| Chỉ kiểm tra chữ ký mà không kiểm tra điểm neo | Chuỗi giả mạo tự ký vẫn có thể được chấp nhận. | Xác minh đường dẫn kết thúc tại trust anchor được chấp nhận. |
| Chỉ lưu số sê-ri hoặc subject để xác định CA | Có thể nhầm lẫn giữa CA khác nhau hoặc CA thay khóa. | Xét ngữ cảnh issuer, khóa phát hành và chuỗi tin cậy. |
| Máy chủ bỏ thiếu intermediate | Bên nhận không xây dựng được đường dẫn. | Gửi đầy đủ các chứng chỉ trung gian cần thiết. |
| Tự động tin chứng chỉ tải từ mạng | Kẻ tấn công có thể cung cấp dữ liệu không đáng tin hoặc gây sai lệch đường dẫn. | Chỉ dùng chứng chỉ tải về để hỗ trợ path building; vẫn xác minh đầy đủ. |
| Chọn bất kỳ đường dẫn nào tìm được | Có thể đi qua CA không được phép hoặc vi phạm chính sách. | Kiểm tra từng đường dẫn và chỉ chấp nhận đường dẫn đạt chính sách. |
| Không quản lý vòng đời trust store | Điểm neo lỗi thời hoặc bị xâm phạm tiếp tục được chấp nhận. | Kiểm kê, phê duyệt, giám sát và thu hồi điểm neo có quy trình. |

## 12. Danh sách kiểm tra cho bên xác minh

Khi thiết kế hoặc rà soát một quy trình xác thực chứng chỉ, hãy xác nhận:

1. Trust anchor được thiết lập qua nguồn độc lập và đáng tin cậy.
2. Bên gửi chỉ cung cấp chứng chỉ hỗ trợ đường dẫn; việc gửi root không tự cấp niềm tin.
3. Kho tin cậy có phạm vi, chủ sở hữu và chính sách rõ ràng.
4. Hệ thống phân biệt path building với path validation.
5. Đường dẫn được kiểm tra chữ ký, thời hạn, danh tính, mục đích, giới hạn CA và chính sách.
6. Chứng chỉ trung gian thiếu được xử lý theo chính sách; dữ liệu tải về không tự trở thành trust anchor.
7. Nhiều đường dẫn hoặc chứng chỉ ký chéo được đánh giá theo điểm neo mà bên xác minh chấp nhận.
8. Thay đổi, bổ sung và loại bỏ trust anchor được phê duyệt, ghi nhận và giám sát.
9. Bằng chứng kiểm soát khóa riêng được xác minh trong phiên giao tiếp.

Chuỗi do bên được xác thực cung cấp giúp bên xác minh có dữ liệu để xây dựng đường dẫn. Điểm neo do bên xác minh quản lý xác định cơ sở tin cậy của đường dẫn đó. Khi hai trách nhiệm được phân biệt rõ, hệ thống tránh việc đối tác tự áp đặt CA mà mình muốn bên nhận tin tưởng, đồng thời vẫn hỗ trợ nhiều CA, nhiều đường dẫn và quá trình thay đổi chứng chỉ trong suốt vòng đời PKI.
