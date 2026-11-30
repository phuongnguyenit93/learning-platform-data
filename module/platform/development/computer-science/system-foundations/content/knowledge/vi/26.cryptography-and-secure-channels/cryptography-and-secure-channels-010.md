# Vòng đời khóa, luân chuyển, thu hồi và giới hạn của mã hóa đường truyền

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học kết nối cách máy tính lưu trữ, xử lý và truyền dữ liệu với những yêu cầu về độ tin cậy và an toàn của hệ thống. Mật mã giúp bảo vệ dữ liệu khi lưu trữ và khi truyền qua mạng, nhưng hiệu quả của thuật toán phụ thuộc vào cách hệ thống tạo, phân phối, sử dụng, luân chuyển và thu hồi khóa. Một thuật toán mạnh vẫn có thể bị vô hiệu hóa nếu khóa bị lộ, được cấp quyền quá rộng, lưu trữ không an toàn hoặc tiếp tục được dùng sau khi đã bị xâm phạm.

Bài học trình bày vòng đời của khóa mật mã, cách tổ chức việc luân chuyển và thu hồi, cách quản lý chứng thư số trong các kênh TLS, cùng những giới hạn cần hiểu khi nói rằng dữ liệu đã được mã hóa trên đường truyền.

## 1. Khóa mật mã là tài sản cần quản lý

Thuật toán mật mã quy định phép biến đổi; khóa cung cấp bí mật hoặc quyền kiểm soát cần thiết để thực hiện phép biến đổi đó. Với mã hóa đối xứng, cùng một khóa bí mật được dùng để mã hóa và giải mã. Với mật mã khóa công khai, một cặp khóa gồm khóa riêng và khóa công khai được dùng theo các vai trò liên quan: khóa riêng phải được bảo vệ, còn khóa công khai có thể được phân phối nhưng cần được gắn với đúng chủ thể.

Khóa thường được dùng cho những mục đích khác nhau:

- **Mã hóa và giải mã:** bảo vệ tính bí mật của dữ liệu.
- **Tạo và kiểm tra chữ ký số:** hỗ trợ xác thực nguồn gốc và phát hiện thay đổi.
- **Trao đổi hoặc thiết lập bí mật phiên:** giúp hai bên tạo khóa dùng cho một phiên giao tiếp.
- **Xác thực:** chứng minh một dịch vụ hoặc người dùng nắm giữ khóa tương ứng với danh tính đã được xác nhận.
- **Bảo vệ khóa khác:** một khóa có thể dùng để mã hóa hoặc bọc (wrap) khóa dữ liệu khác.

Không nên dùng một khóa tùy tiện cho nhiều mục đích. Khóa mã hóa dữ liệu, khóa ký và khóa xác thực có yêu cầu sử dụng, quyền truy cập và cách xử lý khi bị lộ khác nhau. Tách khóa theo mục đích giúp giới hạn ảnh hưởng khi một khóa gặp sự cố và làm cho chính sách quản lý dễ kiểm tra hơn.

### 1.1. Khóa, dữ liệu và danh tính

Một hệ thống cần biết không chỉ giá trị khóa mà còn cả ngữ cảnh của khóa:

- Khóa thuộc về dịch vụ, người dùng, thiết bị hay môi trường nào?
- Khóa dùng cho mã hóa, ký, xác thực hay bảo vệ khóa khác?
- Phiên bản nào đang hoạt động và phiên bản nào chỉ còn dùng để giải mã hoặc xác minh?
- Ai hoặc thành phần nào được phép sử dụng khóa?
- Khóa được tạo ở đâu, lưu ở đâu và có thể được sao lưu theo cách nào?
- Khi nào khóa hết hạn, bị thu hồi hoặc được phép hủy?

Thông tin định danh và trạng thái có thể được lưu trong metadata của hệ thống quản lý khóa. Mã định danh khóa (key ID) thường được lưu cùng bản mã hoặc chữ ký để hệ thống chọn đúng phiên bản khi giải mã hoặc xác minh. Key ID không phải bí mật; nó là thông tin tham chiếu để tra cứu khóa phù hợp.

## 2. Các giai đoạn trong vòng đời khóa

Vòng đời khóa bắt đầu từ lúc tạo và chỉ kết thúc khi khóa được hủy an toàn hoặc được giữ lại theo chính sách lưu trữ. Các giai đoạn thường gặp gồm:

1. **Tạo khóa:** sinh khóa bằng bộ sinh số ngẫu nhiên mật mã phù hợp với thuật toán và độ dài cần dùng.
2. **Đăng ký và gắn danh tính:** ghi nhận mục đích, chủ sở hữu, phiên bản, thời điểm tạo và trạng thái.
3. **Phân phối hoặc cấp quyền sử dụng:** đưa khóa tới thành phần cần dùng qua kênh được bảo vệ hoặc cho phép thành phần gọi dịch vụ mật mã từ xa.
4. **Lưu trữ:** bảo vệ khóa khỏi đọc trái phép, sao chép không kiểm soát và sửa đổi.
5. **Sử dụng:** giới hạn thao tác và chủ thể có thể yêu cầu mã hóa, giải mã, ký hoặc xác minh.
6. **Luân chuyển:** thay khóa đang hoạt động bằng một phiên bản mới theo lịch hoặc khi có sự kiện.
7. **Thu hồi hoặc ngừng sử dụng:** ngăn khóa tiếp tục được dùng cho mục đích không còn được phép.
8. **Lưu giữ hoặc hủy:** giữ khóa cũ khi cần đọc dữ liệu lịch sử, hoặc hủy vật liệu khóa khi không còn nhu cầu và đã đáp ứng chính sách lưu trữ.

Không phải mọi loại khóa đều đi qua các giai đoạn giống nhau. Khóa ký, khóa mã hóa dữ liệu, khóa phiên TLS và khóa gốc của một hệ thống có thời gian sống, cách phân phối và yêu cầu lưu trữ khác nhau. Chính sách cần xác định rõ từng loại thay vì áp dụng một lịch duy nhất cho tất cả.

### 2.1. Tạo khóa an toàn

Khóa phải được sinh từ nguồn ngẫu nhiên phù hợp với mục đích mật mã. Bộ sinh số giả ngẫu nhiên thông thường dùng cho mô phỏng, trò chơi hoặc tác vụ thống kê không mặc nhiên phù hợp để sinh khóa. Nếu đầu ra có thể dự đoán, kẻ tấn công có thể thử một tập giá trị nhỏ hơn nhiều so với không gian khóa dự kiến.

Không tự tạo khóa bằng cách ghép tên dịch vụ, ngày tháng, mã người dùng hoặc chuỗi dễ đoán. Cũng không nên tự thiết kế thuật toán sinh khóa. Hãy dùng thư viện mật mã và dịch vụ quản lý khóa được duy trì, có cấu hình phù hợp với tiêu chuẩn của hệ thống.

Sau khi tạo, khóa cần được gắn với mục đích và thuật toán dự kiến. Một khóa được tạo cho chữ ký không nên được tái sử dụng cho mã hóa dữ liệu chỉ vì cả hai đều sử dụng khóa có cùng độ dài.

### 2.2. Phân phối và cấp quyền

Phân phối khóa là một trong những điểm rủi ro lớn nhất. Nếu khóa bí mật được gửi qua kênh không bảo vệ, người quan sát có thể lấy được khóa và đọc dữ liệu. Nếu khóa riêng được đưa vào mã nguồn, ảnh container hoặc tệp cấu hình có quyền truy cập rộng, nhiều thành phần không cần thiết có thể sao chép nó.

Các cách giảm rủi ro gồm:

- Dùng kênh quản trị đã xác thực và mã hóa khi cấp khóa.
- Dùng dịch vụ quản lý khóa (KMS) hoặc phần cứng bảo mật (HSM) để kiểm soát thao tác với khóa.
- Cấp quyền tối thiểu cho từng dịch vụ hoặc workload.
- Ưu tiên danh tính workload và quyền truy cập ngắn hạn thay cho một bí mật tĩnh dùng chung.
- Tránh ghi khóa vào log, thông báo lỗi, ảnh container, kho mã nguồn hoặc hệ thống phân tích.
- Ghi lại ai hoặc thành phần nào đã yêu cầu sử dụng khóa, theo chính sách kiểm toán phù hợp.

Một ứng dụng không nhất thiết phải đọc được toàn bộ giá trị khóa. Ví dụ, ứng dụng có thể gửi yêu cầu mã hóa tới KMS; dịch vụ thực hiện thao tác bên trong vùng bảo vệ và trả về bản mã. Cách này giảm số nơi phải giữ khóa ở dạng có thể đọc được.

### 2.3. Lưu trữ và bảo vệ

Khóa riêng và khóa đối xứng cần được bảo vệ khỏi truy cập trái phép. Mức bảo vệ phụ thuộc vào mức độ nhạy cảm của dữ liệu, mô hình đe dọa và hậu quả nếu khóa bị lộ.

HSM là thiết bị hoặc môi trường phần cứng được thiết kế để bảo vệ vật liệu khóa và thực hiện thao tác mật mã trong ranh giới kiểm soát. KMS cung cấp giao diện quản lý khóa, quyền truy cập, phiên bản và nhật ký sử dụng; một KMS có thể dựa vào HSM để bảo vệ khóa gốc. HSM hoặc KMS không tự động làm cho toàn bộ hệ thống an toàn: danh tính gọi API, chính sách quyền, cấu hình mạng, quy trình vận hành và khả năng phục hồi vẫn phải được quản lý.

Sao lưu khóa cũng cần được kiểm soát. Nếu mất khóa giải mã, dữ liệu đã mã hóa có thể trở nên không thể khôi phục. Nếu bản sao lưu khóa bị lộ, kẻ tấn công có thể giải mã dữ liệu được bảo vệ bằng khóa đó. Bản sao lưu nên được mã hóa, giới hạn quyền truy cập, kiểm tra khả năng phục hồi và lưu tách biệt theo chính sách. Không phải mọi khóa đều nên sao lưu: khóa phiên ngắn hạn thường được tạo lại, trong khi khóa giải mã dữ liệu lưu trữ lâu dài có thể cần chiến lược phục hồi rõ ràng.

## 3. Phân cấp khóa và mã hóa phong bì

Một hệ thống lưu trữ lượng dữ liệu lớn thường không dùng một khóa gốc trực tiếp để mã hóa mọi bản ghi. Thay vào đó, nó dùng phân cấp khóa.

Một mô hình phổ biến là **mã hóa phong bì (envelope encryption)**:

- Sinh một khóa dữ liệu (Data Encryption Key, DEK) để mã hóa dữ liệu.
- Dùng khóa mã hóa khóa (Key Encryption Key, KEK) trong KMS/HSM để bọc hoặc mã hóa DEK.
- Lưu bản mã dữ liệu cùng DEK đã được bọc và metadata cần thiết.
- Khi đọc, yêu cầu KMS mở DEK bằng KEK được phép, sau đó dùng DEK để giải mã dữ liệu.

~~~text
Dữ liệu gốc
    |
    | mã hóa bằng DEK
    v
Bản mã dữ liệu  ----------------------+
                                      |
DEK -- bọc bằng KEK trong KMS/HSM --> DEK đã bọc
                                      |
                                      v
                           Lưu bản mã + DEK đã bọc
~~~

Cách này giảm số lượng thao tác mã hóa dữ liệu lớn mà KEK phải thực hiện. KEK có thể được quản lý tập trung, trong khi mỗi đối tượng hoặc nhóm dữ liệu có DEK riêng. Nếu cần luân chuyển KEK, hệ thống có thể mở DEK đã bọc bằng KEK cũ rồi bọc lại bằng KEK mới. Khi đó, không nhất thiết phải giải mã và mã hóa lại toàn bộ dữ liệu gốc.

Cần phân biệt **luân chuyển KEK** với **luân chuyển DEK**. Đổi KEK có thể chỉ cần bọc lại các DEK; đổi DEK thường đòi hỏi giải mã dữ liệu bằng DEK cũ và mã hóa lại bằng DEK mới, trừ khi kiến trúc có cơ chế chuyển đổi khác. Metadata cần ghi rõ phiên bản KEK và DEK để dữ liệu cũ vẫn có thể được giải mã trong thời gian lưu giữ.

## 4. Luân chuyển khóa (key rotation)

**Luân chuyển khóa** là thay khóa đang được dùng bằng một khóa mới theo quy trình có kiểm soát. Mục tiêu là giới hạn thời gian sử dụng của mỗi khóa, giảm lượng dữ liệu hoặc số phiên giao tiếp phụ thuộc vào một khóa và giúp ứng phó khi có dấu hiệu rủi ro.

Có hai nhóm lý do chính để luân chuyển:

- **Theo lịch hoặc chính sách:** khóa đã đến tuổi tối đa, chứng thư sắp hết hạn, yêu cầu tuân thủ hoặc lịch vận hành quy định.
- **Theo sự kiện:** nghi ngờ khóa bị lộ, nhân sự hoặc workload thay đổi quyền, phát hiện cấu hình yếu, thiết bị lưu khóa bị xâm nhập hoặc nhà cung cấp yêu cầu thay khóa.

Luân chuyển định kỳ không thể thay thế ứng phó sự cố. Nếu khóa bị xâm phạm, cần thu hồi hoặc vô hiệu hóa theo mức độ rủi ro ngay khi có thể, thay vì chờ tới kỳ luân chuyển tiếp theo.

### 4.1. Quy trình luân chuyển an toàn

Một quy trình điển hình có thể gồm:

1. **Tạo phiên bản mới:** sinh khóa mới trong KMS/HSM hoặc môi trường tạo khóa được kiểm soát.
2. **Đăng ký metadata:** cấp key ID, mục đích, thuật toán, thời điểm kích hoạt và trạng thái.
3. **Phân phối hoặc cấp quyền:** bảo đảm các thành phần cần dùng có thể truy cập phiên bản mới.
4. **Chuyển ghi sang khóa mới:** ứng dụng bắt đầu mã hóa hoặc ký bằng khóa mới.
5. **Duy trì đọc bằng khóa cũ:** trong giai đoạn chuyển tiếp, hệ thống vẫn có thể cần khóa cũ để giải mã dữ liệu đã lưu hoặc xác minh chữ ký lịch sử.
6. **Kiểm tra và theo dõi:** xác nhận dữ liệu mới dùng phiên bản mới, các dịch vụ đều cập nhật và không còn luồng phụ thuộc ngoài dự kiến.
7. **Ngừng khóa cũ:** loại khóa cũ khỏi đường ghi hoặc xác thực mới khi đã đáp ứng điều kiện.
8. **Lưu giữ hoặc hủy:** giữ khóa cũ ở trạng thái chỉ đọc/giải mã nếu cần cho dữ liệu lịch sử; hủy khi hết thời hạn lưu giữ và đã kiểm tra khả năng phục hồi.

Không nên đổi tất cả thành phần cùng lúc nếu hệ thống có nhiều dịch vụ, worker hoặc bản sao dữ liệu. Trong thời gian triển khai, một số thành phần có thể vẫn dùng phiên bản cũ. Cần có giai đoạn tương thích để producer và consumer không bị lệch phiên bản.

### 4.2. Ví dụ chuyển phiên bản khóa mã hóa

Giả sử hệ thống đang dùng khóa `K1` để mã hóa bản ghi. Hệ thống tạo `K2` và bắt đầu ghi dữ liệu mới bằng `K2`.

| Giai đoạn | Khóa dùng để mã hóa dữ liệu mới | Khóa dùng để giải mã dữ liệu cũ |
| --- | --- | --- |
| Trước luân chuyển | `K1` | `K1` |
| Chuyển tiếp | `K2` | `K1` và `K2` |
| Sau chuyển tiếp | `K2` | `K1` và `K2` nếu còn dữ liệu cũ |
| Sau di chuyển dữ liệu và hết lưu giữ | `K2` | `K2`; `K1` có thể được hủy theo chính sách |

Bảng này mô tả một tình huống mã hóa dữ liệu lưu trữ. Với khóa ký số, quy tắc khác: hệ thống có thể dùng khóa riêng mới để ký, nhưng cần giữ khóa công khai cũ để xác minh chữ ký đã tạo trước đó. Việc thu hồi khóa ký cần được xử lý theo chính sách tin cậy và thời điểm chữ ký được tạo.

### 4.3. Luân chuyển không đồng nghĩa với mã hóa lại toàn bộ dữ liệu

Khi thay khóa, cần xác định dữ liệu nào được bảo vệ bởi khóa đó:

- Với dữ liệu đã mã hóa trực tiếp bằng khóa cũ, muốn chuyển sang khóa mới có thể phải giải mã rồi mã hóa lại.
- Với mã hóa phong bì, có thể chỉ cần mở DEK đã bọc và bọc lại bằng KEK mới.
- Với chữ ký số, thường không sửa chữ ký cũ; hệ thống giữ khóa công khai phù hợp để xác minh, đồng thời dùng khóa mới cho chữ ký mới.
- Với khóa phiên TLS, mỗi phiên hoặc lần bắt tay mới có thể thiết lập khóa phiên mới; không nhất thiết phải xử lý lại dữ liệu đã truyền trước đó.

Nếu dữ liệu cũ cần được đọc trong nhiều năm, việc giữ khóa giải mã cũ có thể là yêu cầu nghiệp vụ. Khi đó, khóa cũ phải được đưa vào trạng thái chỉ dùng cho giải mã, được bảo vệ và kiểm toán chặt chẽ, không tiếp tục dùng để mã hóa dữ liệu mới.

## 5. Thu hồi, vô hiệu hóa và hủy khóa

Các thuật ngữ này có liên quan nhưng không giống nhau:

- **Thu hồi (revocation):** tuyên bố khóa hoặc chứng thư không còn đáng tin cậy cho một mục đích nhất định.
- **Vô hiệu hóa (disable):** ngăn hệ thống thực hiện một số thao tác bằng khóa, chẳng hạn ngừng mã hóa hoặc ký.
- **Ngừng sử dụng (retirement):** khóa không còn được dùng cho hoạt động mới nhưng có thể được giữ để giải mã hoặc xác minh dữ liệu lịch sử.
- **Hủy (destruction):** loại bỏ vật liệu khóa theo cách khiến nó không thể tiếp tục được sử dụng trong hệ thống.

Không phải trường hợp nào cũng nên hủy khóa ngay lập tức. Nếu xóa khóa giải mã duy nhất trước khi dữ liệu hết thời hạn lưu giữ, dữ liệu có thể mất vĩnh viễn. Ngược lại, giữ khóa đã bị xâm phạm ở nơi nhiều người có thể truy cập sẽ duy trì rủi ro. Chính sách cần phân biệt khóa bị lộ, khóa hết hạn, khóa không còn dùng và khóa cần giữ để phục hồi dữ liệu.

### 5.1. Khi khóa bị nghi ngờ hoặc xác nhận xâm phạm

Khi có dấu hiệu khóa bị lộ, quy trình ứng phó thường cần:

1. Xác định loại khóa, key ID, chủ sở hữu, dịch vụ và dữ liệu phụ thuộc.
2. Hạn chế hoặc vô hiệu hóa quyền sử dụng khóa bị ảnh hưởng.
3. Thu hồi chứng thư hoặc thông tin xác thực liên quan nếu khóa được dùng để xác thực.
4. Tạo khóa mới và cập nhật các dịch vụ, workload, thiết bị hoặc đối tác liên quan.
5. Đánh giá dữ liệu đã được mã hóa, ký hoặc xác thực bằng khóa bị lộ.
6. Xem xét việc mã hóa lại dữ liệu lưu trữ, phát hành lại chữ ký hoặc thu hồi token và phiên đăng nhập phụ thuộc.
7. Kiểm tra log, phạm vi truy cập và khả năng kẻ tấn công đã sao chép dữ liệu hoặc sử dụng khóa.
8. Ghi nhận nguyên nhân, thời điểm, phạm vi ảnh hưởng và biện pháp khắc phục.

Luân chuyển khóa không thể làm cho dữ liệu đã bị giải mã hoặc sao chép bởi kẻ tấn công trở lại bí mật. Nếu kẻ tấn công đã có cả bản mã và khóa cũ, thay khóa mới chỉ bảo vệ dữ liệu được mã hóa sau khi chuyển đổi. Dữ liệu lịch sử cần được đánh giá riêng.

### 5.2. Thu hồi chứng thư số

Trong TLS, chứng thư số liên kết danh tính dịch vụ với khóa công khai và được ký bởi một CA (Certificate Authority) hoặc chuỗi CA được tin cậy. Nếu khóa riêng của chứng thư bị lộ hoặc chứng thư được cấp sai, bên phát hành có thể thu hồi chứng thư.

Hai cơ chế thường gặp:

- **CRL (Certificate Revocation List):** danh sách chứng thư bị thu hồi được CA phát hành và cập nhật theo chu kỳ.
- **OCSP (Online Certificate Status Protocol):** cho phép bên kiểm tra truy vấn trạng thái của một chứng thư. OCSP stapling cho phép máy chủ gửi kèm phản hồi OCSP còn hiệu lực trong quá trình bắt tay TLS, giảm nhu cầu để từng máy khách tự truy vấn CA.

Việc kiểm tra trạng thái thu hồi phụ thuộc vào client, trình duyệt, thư viện TLS, chính sách lỗi khi không truy cập được dịch vụ kiểm tra và thời gian cache. Vì vậy, thu hồi không phải lúc nào cũng được mọi máy khách nhận biết ngay lập tức. Chứng thư ngắn hạn và tự động gia hạn giúp giảm khoảng thời gian phụ thuộc vào một chứng thư, nhưng không loại bỏ yêu cầu ứng phó khi khóa riêng bị xâm phạm.

## 6. Vòng đời chứng thư và khóa trong TLS

TLS bảo vệ một kênh giao tiếp giữa hai điểm kết thúc TLS. Trong mô hình HTTPS thông thường, máy khách xác thực máy chủ bằng chứng thư số và hai bên thiết lập khóa phiên để mã hóa, kiểm tra tính toàn vẹn của dữ liệu truyền.

Vòng đời chứng thư máy chủ thường gồm:

1. Tạo cặp khóa riêng/công khai trong môi trường được kiểm soát.
2. Tạo yêu cầu cấp chứng thư (CSR) chứa khóa công khai và thông tin tên miền hoặc danh tính.
3. CA xác minh yêu cầu theo chính sách và phát hành chứng thư.
4. Cài chứng thư cùng chuỗi chứng thư cần thiết vào máy chủ hoặc thiết bị kết thúc TLS.
5. Cấu hình máy chủ chọn đúng chứng thư và khóa riêng cho tên miền/dịch vụ.
6. Theo dõi ngày hết hạn, gia hạn và triển khai chứng thư mới.
7. Thu hồi chứng thư cũ nếu khóa bị lộ, chứng thư cấp sai hoặc không còn được tin cậy.
8. Loại bỏ khóa riêng cũ khỏi nơi không còn cần dùng, sau khi xác định ảnh hưởng và hoàn tất chuyển đổi.

Chứng thư mới cần có tên dịch vụ phù hợp với tên máy khách truy cập, chuỗi CA hợp lệ và thời hạn còn hiệu lực. Máy khách cần kiểm tra chứng thư theo đúng tên máy chủ và chuỗi tin cậy. Bỏ qua xác minh chứng thư hoặc chấp nhận mọi chứng thư sẽ làm suy yếu khả năng chống giả mạo máy chủ.

### 6.1. Gia hạn trước khi hết hạn

Hết hạn chứng thư có thể làm kết nối TLS mới thất bại nếu máy khách kiểm tra thời hạn như thông thường. Do đó, nên tự động hóa việc cấp và gia hạn chứng thư, theo dõi lỗi gia hạn, và cảnh báo trước ngày hết hạn đủ lâu để xử lý sự cố.

Quy trình triển khai nên cho phép chứng thư cũ và mới cùng tồn tại trong một khoảng chuyển tiếp. Cần kiểm tra máy chủ thực sự đang trình bày chứng thư mới, chuỗi chứng thư đầy đủ và các máy chủ phía sau load balancer hoặc CDN đều được cập nhật.

### 6.2. Luân chuyển khóa riêng và chứng thư

Gia hạn chứng thư không nhất thiết đồng nghĩa đã tạo khóa riêng mới. Một hệ thống có thể yêu cầu chứng thư mới nhưng tiếp tục dùng khóa cũ; nếu mục tiêu là giới hạn rủi ro từ khóa riêng, cần có chính sách tạo và triển khai cặp khóa mới khi luân chuyển.

Khi chuyển sang khóa mới, máy chủ phải sử dụng đúng cặp chứng thư và khóa riêng tương ứng. Nếu chứng thư chứa khóa công khai khác với khóa riêng được cấu hình, bắt tay TLS sẽ thất bại. Sau khi xác minh các điểm kết thúc đã dùng khóa mới, khóa riêng cũ có thể được ngừng sử dụng hoặc thu hồi theo chính sách.

## 7. Mã hóa đường truyền bảo vệ điều gì?

Mã hóa đường truyền (encryption in transit) bảo vệ dữ liệu khi dữ liệu đi qua mạng giữa các điểm kết thúc của kênh mã hóa. Với TLS được cấu hình đúng, các bên trung gian trên đường truyền không thể đọc nội dung ứng dụng hoặc sửa đổi dữ liệu mà không bị phát hiện, theo các giả định mật mã và mô hình tin cậy của giao thức.

TLS thường cung cấp:

- **Tính bí mật:** người quan sát trên đường truyền không đọc được nội dung đã mã hóa nếu không có khóa phù hợp.
- **Tính toàn vẹn:** thay đổi trái phép trong dữ liệu truyền được phát hiện.
- **Xác thực đối tác:** máy khách có thể xác minh máy chủ dựa trên chứng thư; xác thực hai chiều có thể được dùng khi cả hai phía cần chứng minh danh tính bằng chứng thư.

Trong TLS, các khóa phiên được thiết lập cho kết nối và dùng để bảo vệ dữ liệu sau bắt tay. Khóa phiên thường có thời gian sống ngắn hơn khóa chứng thư. Việc thay chứng thư máy chủ bảo vệ các lần bắt tay mới; các kết nối TLS đã tồn tại có thể tiếp tục dùng khóa phiên hiện tại cho đến khi kết thúc hoặc bị đóng theo chính sách.

### 7.1. Mã hóa từng chặng và mã hóa đầu cuối

Không phải mọi hệ thống đều có một kênh TLS duy nhất từ ứng dụng người dùng tới dịch vụ cuối cùng. Một kiến trúc phổ biến là TLS kết thúc tại load balancer, reverse proxy hoặc API gateway:

~~~text
Client
  |
  | TLS connection A
  v
Load balancer / TLS termination
  |
  | TLS connection B hoặc mạng nội bộ
  v
Application service
  |
  v
Database
~~~

Tại điểm kết thúc TLS, dữ liệu được giải mã để thiết bị trung gian xử lý. Nếu thiết bị đó tạo một kết nối TLS mới tới backend, dữ liệu được mã hóa lại trên chặng tiếp theo. Mỗi chặng có phiên TLS, khóa phiên và ranh giới tin cậy riêng.

Điều này thường được gọi là mã hóa từng chặng (hop-by-hop). Nó bảo vệ dữ liệu trên từng đoạn mạng nhưng cho phép điểm kết thúc trung gian nhìn thấy nội dung rõ. **Mã hóa đầu cuối (end-to-end encryption)** có nghĩa nội dung chỉ được giải mã tại các đầu cuối dự định, trong khi các relay hoặc máy chủ trung gian không nắm khóa giải mã nội dung. TLS giữa trình duyệt và reverse proxy không tự động tạo ra mã hóa đầu cuối giữa người dùng và một thiết bị khác ở phía sau proxy.

### 7.2. Forward secrecy

Forward secrecy (tính bí mật chuyển tiếp) nhằm hạn chế hậu quả khi khóa riêng dài hạn bị lộ trong tương lai. Với một phiên TLS sử dụng trao đổi khóa tạm thời phù hợp, hai bên tạo bí mật phiên từ các giá trị tạm thời; bản ghi đã thu thập trước đó không thể bị giải mã chỉ bằng khóa riêng chứng thư bị lộ sau này, theo giả định của thuật toán và triển khai.

Tính chất này không có trong mọi kiểu bắt tay hoặc mọi cấu hình. Chẳng hạn, một số chế độ nối lại phiên dựa trên PSK có thể không cung cấp forward secrecy nếu không kết hợp trao đổi khóa tạm thời. Cần xem xét phiên bản TLS, bộ mã hóa và chế độ bắt tay thực tế thay vì suy ra tính chất chỉ từ việc hệ thống dùng HTTPS.

Forward secrecy cũng không bảo vệ dữ liệu sau khi nó được giải mã tại đầu cuối, không ngăn mã độc lấy dữ liệu từ bộ nhớ, và không thay thế quản lý khóa phiên hoặc bảo vệ thiết bị.

## 8. Những giới hạn của mã hóa đường truyền

Mã hóa đường truyền là lớp bảo vệ quan trọng nhưng chỉ giải quyết một phần mô hình đe dọa. Hệ thống vẫn có thể gặp các rủi ro sau:

### 8.1. Điểm kết thúc có thể bị xâm nhập

Dữ liệu phải được giải mã tại điểm kết thúc để ứng dụng sử dụng. Nếu máy khách, máy chủ, proxy hoặc thiết bị kết thúc TLS bị xâm nhập, kẻ tấn công có thể lấy dữ liệu ở dạng rõ hoặc truy cập khóa phiên trong bộ nhớ. TLS không thể bảo vệ dữ liệu khỏi chính thiết bị đang xử lý dữ liệu đó.

### 8.2. Mã hóa đường truyền không bảo vệ dữ liệu lưu trữ

Sau khi nhận dữ liệu, dịch vụ có thể ghi dữ liệu vào cơ sở dữ liệu, log, cache, hàng đợi hoặc bản sao lưu. TLS không tự mã hóa các bản lưu này. Cần dùng mã hóa dữ liệu lưu trữ, kiểm soát quyền truy cập, bảo vệ bản sao lưu và quản lý khóa tương ứng.

### 8.3. Metadata và mẫu lưu lượng vẫn có thể bị quan sát

Ngay cả khi payload được mã hóa, người quan sát có thể vẫn thấy địa chỉ IP, cổng, thời điểm, kích thước gói, tần suất trao đổi và một số metadata của kết nối. DNS truy vấn tên miền cũng có thể lộ thông tin nếu không được bảo vệ bằng cơ chế phù hợp. Mã hóa nội dung không đồng nghĩa che giấu toàn bộ hoạt động mạng.

### 8.4. TLS không thay thế xác thực và phân quyền ứng dụng

Chứng thư máy chủ giúp máy khách xác minh máy chủ mà nó đang kết nối theo tên và chuỗi tin cậy. Điều đó không tự chứng minh người dùng cuối có quyền đọc một tài khoản, xem một bản ghi hoặc thực hiện một thao tác. Ứng dụng vẫn cần xác thực người dùng, quản lý phiên, kiểm tra quyền và bảo vệ token.

TLS cũng không ngăn người dùng hợp lệ hoặc tài khoản dịch vụ có quyền quá rộng truy cập dữ liệu ngoài phạm vi cần thiết. Phân quyền tối thiểu và kiểm toán vẫn rất quan trọng.

### 8.5. Cấu hình sai có thể làm mất bảo vệ

Một số cấu hình có thể làm giảm hoặc loại bỏ lợi ích của TLS:

- Chấp nhận chứng thư không hợp lệ hoặc bỏ qua kiểm tra tên máy chủ.
- Dùng phiên bản giao thức hoặc bộ mã hóa không còn phù hợp với chính sách an toàn.
- Để lộ khóa riêng trong mã nguồn, log, ảnh triển khai hoặc tệp có quyền quá rộng.
- Chỉ mã hóa một chặng trong khi giả định toàn bộ đường truyền đã được bảo vệ.
- Không xác minh TLS khi ứng dụng gọi dịch vụ backend.
- Dùng chứng thư hết hạn, sai tên hoặc chuỗi CA không đầy đủ.

Cấu hình an toàn cần được kiểm thử ở cả máy khách và máy chủ, theo dõi khi triển khai và rà soát khi thay đổi kiến trúc.

### 8.6. Mã hóa không bảo đảm tính sẵn sàng

TLS không ngăn được tấn công từ chối dịch vụ, nghẽn mạng, lỗi định tuyến, mất điện hoặc lỗi phần cứng. Một kẻ tấn công có thể làm cạn tài nguyên bắt tay, số kết nối hoặc băng thông mà không cần giải mã dữ liệu. Hệ thống vẫn cần giới hạn tốc độ, quản lý tải, giám sát và cơ chế phục hồi phù hợp.

## 9. Thiết kế chính sách vòng đời khóa

Một chính sách quản lý khóa có thể được xây dựng theo các bước:

1. **Phân loại khóa:** xác định khóa dùng cho mã hóa dữ liệu, ký, xác thực, trao đổi khóa hay bảo vệ khóa khác.
2. **Định nghĩa chủ sở hữu và phạm vi:** xác định dịch vụ, môi trường, dữ liệu và danh tính được phép sử dụng khóa.
3. **Chọn cách tạo và lưu trữ:** dùng nguồn ngẫu nhiên mật mã, KMS/HSM và quyền tối thiểu.
4. **Đặt thời hạn và điều kiện luân chuyển:** xác định thời gian tối đa, ngưỡng sử dụng, sự kiện kích hoạt và trách nhiệm thực hiện.
5. **Thiết kế chuyển tiếp phiên bản:** cho phép đọc hoặc xác minh dữ liệu cũ trong khi dữ liệu mới dùng khóa mới.
6. **Xác định thu hồi và phục hồi:** quy định cách xử lý khóa bị lộ, chứng thư bị thu hồi, mất khóa và lỗi KMS.
7. **Định nghĩa lưu giữ và hủy:** nêu rõ khi nào khóa cũ chỉ còn giải mã, khi nào được hủy và cách kiểm chứng việc hủy.
8. **Kiểm toán:** ghi nhận thao tác tạo, cấp quyền, sử dụng, luân chuyển, thu hồi và hủy theo chính sách.

Không có một chu kỳ luân chuyển phù hợp cho mọi khóa. Thời hạn nên dựa trên mức độ nhạy cảm, khả năng bị lộ, lượng dữ liệu hoặc số phiên được bảo vệ, khả năng thay khóa, yêu cầu lưu giữ và chi phí vận hành. Lịch quá dài kéo dài hậu quả khi khóa bị lộ; lịch quá ngắn có thể tạo lỗi vận hành nếu các dịch vụ không đồng bộ hoặc dữ liệu lịch sử không còn giải mã được.

### 9.1. Kiểm thử quy trình thay khóa

Trước khi áp dụng trên toàn hệ thống, nên kiểm thử ít nhất các tình huống:

- Dịch vụ mới đọc được dữ liệu đã mã hóa bằng phiên bản cũ.
- Dữ liệu mới được mã hóa bằng phiên bản mới và lưu đúng key ID.
- Một thành phần vẫn dùng khóa cũ trong giai đoạn chuyển tiếp được phát hiện.
- Khóa cũ bị vô hiệu hóa thì thao tác không được phép bị từ chối.
- Dữ liệu lịch sử vẫn khôi phục được trong thời gian lưu giữ.
- Quy trình thu hồi chứng thư được quan sát từ các client đại diện.
- Hệ thống có phương án khi KMS/HSM tạm thời không khả dụng.
- Bản sao lưu khóa có thể phục hồi trong môi trường được kiểm soát.

Cần kiểm thử cả trường hợp triển khai dở dang và rollback. Nếu ứng dụng quay lại phiên bản cũ nhưng dữ liệu mới đã được mã hóa bằng khóa mới, phiên bản ứng dụng đó vẫn phải có khả năng đọc dữ liệu hoặc có kế hoạch triển khai tương thích.

## 10. Ví dụ tổng hợp: luân chuyển khóa cho dịch vụ lưu trữ

Một dịch vụ lưu trữ tài liệu dùng mã hóa phong bì. Mỗi tài liệu được mã hóa bằng DEK riêng; KMS dùng KEK để bọc DEK. Dịch vụ API kết nối tới KMS bằng danh tính workload và chỉ có quyền yêu cầu bọc hoặc mở khóa dữ liệu trong phạm vi được cấp.

Khi KEK phiên bản 4 cần được luân chuyển:

1. KMS tạo KEK phiên bản 5 và đánh dấu phiên bản mới sẵn sàng.
2. Dịch vụ bắt đầu dùng phiên bản 5 để bọc DEK của tài liệu mới.
3. Metadata của mỗi tài liệu lưu key ID và phiên bản KEK đã bọc DEK.
4. Tác vụ nền đọc các DEK đã bọc bằng phiên bản 4, mở chúng trong KMS rồi bọc lại bằng phiên bản 5.
5. Dịch vụ kiểm tra số tài liệu còn tham chiếu phiên bản 4 và xử lý lỗi của các tài liệu không chuyển đổi được.
6. Khi không còn dữ liệu cần phiên bản 4 và thời hạn lưu giữ đã đáp ứng, quản trị viên có thể ngừng hoặc hủy phiên bản cũ theo chính sách.

Nếu khóa phiên bản 4 bị nghi ngờ lộ, hệ thống phải đánh giá phạm vi dữ liệu có thể bị giải mã, hạn chế sử dụng khóa và ưu tiên chuyển đổi phù hợp. Việc bọc lại DEK không làm dữ liệu đã bị kẻ tấn công lấy cùng DEK cũ trở lại bí mật; cần đánh giá riêng việc dữ liệu gốc đã bị truy cập hay sao chép hay chưa.

Ở lớp giao tiếp, dịch vụ API dùng TLS để bảo vệ kết nối tới KMS. TLS bảo vệ dữ liệu trong quá trình truyền giữa hai điểm kết thúc TLS, còn KMS kiểm tra danh tính workload và quyền thực hiện thao tác khóa. Hai cơ chế giải quyết hai phần khác nhau: mã hóa đường truyền bảo vệ kênh giao tiếp, còn chính sách KMS giới hạn ai được dùng khóa và dùng cho mục đích nào.

## 11. Những điểm cần ghi nhớ

Khóa mật mã cần có danh tính, mục đích, quyền sử dụng và trạng thái rõ ràng trong suốt vòng đời. Luân chuyển khóa gồm tạo phiên bản mới, chuyển hoạt động sang khóa mới, duy trì khả năng đọc dữ liệu cũ trong thời gian cần thiết rồi mới ngừng hoặc hủy khóa cũ. Thu hồi, vô hiệu hóa, ngừng sử dụng và hủy là các thao tác khác nhau, cần được chọn theo nguyên nhân và yêu cầu lưu giữ.

TLS bảo vệ dữ liệu trên chặng giữa các điểm kết thúc TLS, nhưng không tự bảo vệ dữ liệu sau khi giải mã, dữ liệu lưu trữ, metadata, thiết bị đầu cuối hay quyền truy cập ứng dụng. Khi TLS kết thúc ở proxy, mỗi chặng có ranh giới tin cậy riêng; muốn bảo vệ nội dung xuyên qua các máy chủ trung gian cần thiết kế mã hóa đầu cuối phù hợp. Một hệ thống an toàn cần kết hợp mật mã đúng, quản lý khóa có kiểm soát, xác thực và phân quyền, giám sát, sao lưu và quy trình ứng phó sự cố.

### Câu hỏi tự kiểm tra

1. Vì sao một khóa cần có mục đích và danh tính rõ ràng thay vì được dùng chung cho mọi chức năng mật mã?
2. Trong mã hóa phong bì, DEK và KEK có vai trò gì? Vì sao luân chuyển KEK có thể không cần mã hóa lại toàn bộ dữ liệu?
3. Vì sao khi luân chuyển khóa mã hóa, hệ thống thường cần giữ khóa cũ ở trạng thái chỉ giải mã trong một thời gian?
4. Thu hồi, vô hiệu hóa, ngừng sử dụng và hủy khóa khác nhau như thế nào?
5. Vì sao thu hồi chứng thư không đảm bảo mọi client lập tức ngừng tin cậy chứng thư đó?
6. TLS bảo vệ dữ liệu giữa những điểm nào khi kết nối kết thúc tại reverse proxy?
7. Forward secrecy hạn chế hậu quả nào khi khóa riêng dài hạn bị lộ?
8. Hãy nêu ba loại thông tin hoặc tài sản mà mã hóa đường truyền không tự bảo vệ.
9. Khi khóa bị xâm phạm, vì sao chỉ tạo khóa mới không đủ để kết luận dữ liệu lịch sử đã an toàn?
