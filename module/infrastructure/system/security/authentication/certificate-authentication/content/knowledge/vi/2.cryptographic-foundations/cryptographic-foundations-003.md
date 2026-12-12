# Phân biệt ký số, mã hóa và thỏa thuận khóa

Ký số, mã hóa và thỏa thuận khóa đều sử dụng kỹ thuật mật mã khóa công khai, nhưng phục vụ những mục tiêu khác nhau. **Ký số** tạo bằng chứng có thể kiểm tra về tính toàn vẹn và việc sử dụng khóa riêng tương ứng. **Mã hóa** biến dữ liệu thành dạng chỉ bên có khóa phù hợp mới đọc được. **Thỏa thuận khóa** giúp hai hoặc nhiều bên tạo ra một bí mật chung để dùng trong các cơ chế bảo vệ phiên liên lạc.

Ba hoạt động này không thể thay thế cho nhau. Chữ ký số không tự che giấu nội dung. Mã hóa bằng khóa công khai không tự chứng minh người gửi là ai. Thỏa thuận khóa không tự xác thực bên đang tham gia. Một hệ thống an toàn thường kết hợp chúng cùng chứng chỉ số, cơ chế xác thực và giao thức được thiết kế đúng.

Bài học trình bày các nguyên lý ở mức bảo mật hệ thống nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## Mục tiêu

Sau bài học, người học có thể:

- Nêu mục tiêu bảo mật chính của chữ ký số, mã hóa và thỏa thuận khóa.
- Giải thích vai trò của khóa công khai và khóa riêng trong từng hoạt động.
- Phân biệt mã hóa khóa công khai với mã hóa khóa bí mật và mô tả cách mã hóa lai thường được sử dụng.
- Giải thích vì sao thỏa thuận khóa cần được xác thực để chống tấn công xen giữa.
- Nhận diện những hiểu lầm như xem chữ ký là mã hóa, xem khóa chung là khóa xác thực, hoặc dùng lại bí mật phiên không qua hàm dẫn xuất khóa.

## 1. Nền tảng: cặp khóa và mục tiêu bảo mật

### Khóa công khai và khóa riêng

Trong mật mã khóa công khai, một chủ thể có thể sở hữu một cặp khóa toán học liên quan với nhau:

- **Khóa công khai:** có thể phân phối cho bên khác. Người nhận có thể dùng khóa này để kiểm tra chữ ký hoặc thực hiện thao tác mã hóa theo thuật toán tương ứng.
- **Khóa riêng:** phải được bảo vệ và chỉ chủ thể được phép mới có quyền sử dụng. Khóa này có thể dùng để tạo chữ ký hoặc giải mã, tùy loại thuật toán và mục đích của cặp khóa.

Hai khóa có quan hệ toán học, nhưng biết khóa công khai không nên giúp tính ra khóa riêng trong điều kiện an toàn của thuật toán. Không phải mọi cặp khóa đều dùng được cho mọi mục đích: một khóa hoặc chứng chỉ có thể bị giới hạn cho ký, mã hóa, trao đổi hay thỏa thuận khóa.

Khóa công khai thường được phân phối cùng chứng chỉ số. Chứng chỉ do tổ chức phát hành ký để liên kết khóa công khai với thông tin chủ thể và các giới hạn sử dụng. Bên kiểm tra cần xác minh chuỗi tin cậy, danh tính, thời hạn, mục đích sử dụng và trạng thái chứng chỉ theo chính sách. Chứng chỉ giúp đánh giá khóa công khai thuộc về ai hoặc dịch vụ nào; nó không thay thế việc chứng minh chủ thể đang kiểm soát khóa riêng.

### Ba mục tiêu bảo mật thường gặp

| Mục tiêu | Câu hỏi | Cơ chế thường liên quan |
|---|---|---|
| Tính bí mật (confidentiality) | Người không có quyền có đọc được nội dung không? | Mã hóa |
| Tính toàn vẹn (integrity) | Dữ liệu có bị sửa đổi mà không bị phát hiện không? | Chữ ký số, mã xác thực thông điệp hoặc cơ chế toàn vẹn phù hợp |
| Xác thực nguồn gốc (origin authentication) | Dữ liệu có được tạo bởi chủ thể kiểm soát khóa xác thực tương ứng không? | Chữ ký số hoặc mã xác thực thông điệp trong ngữ cảnh khóa tin cậy |

Các mục tiêu này liên quan nhưng không đồng nhất. Ví dụ, một tệp đã được mã hóa có thể giữ bí mật nội dung nhưng chưa chắc người nhận biết ai đã tạo tệp. Một chữ ký có thể giúp kiểm tra nguồn gốc khóa và tính toàn vẹn nhưng nội dung vẫn có thể được đọc công khai.

## 2. Ký số: tạo bằng chứng có thể kiểm tra

Chữ ký số (digital signature) là kết quả của một thuật toán dùng khóa riêng của bên ký để tạo bằng chứng gắn với dữ liệu. Bên kiểm tra dùng khóa công khai tương ứng để xác minh chữ ký.

Quy trình khái quát:

1. Bên ký chuẩn bị thông điệp hoặc tài liệu.
2. Thuật toán chữ ký xử lý dữ liệu, thường thông qua hàm băm mật mã, rồi dùng khóa riêng để tạo chữ ký.
3. Bên ký gửi dữ liệu cùng chữ ký cho bên nhận.
4. Bên nhận lấy khóa công khai đáng tin cậy của bên ký và xác minh chữ ký trên đúng dữ liệu nhận được.
5. Nếu xác minh thành công, bên nhận có bằng chứng mật mã rằng chữ ký phù hợp với dữ liệu và khóa công khai đã dùng để kiểm tra.

~~~text
BÊN KÝ                                  BÊN KIỂM TRA
Thông điệp                              Nhận thông điệp + chữ ký
    |                                           |
    v                                           v
Tạo chữ ký bằng khóa riêng             Lấy khóa công khai đáng tin cậy
    |                                           |
    v                                           v
Gửi thông điệp + chữ ký                 Xác minh chữ ký trên thông điệp
                                                |
                                                v
                                      Hợp lệ / Không hợp lệ
~~~

### Chữ ký số cung cấp điều gì?

- **Phát hiện thay đổi:** nếu dữ liệu bị thay đổi sau khi ký, việc xác minh chữ ký trên dữ liệu mới sẽ thất bại, với giả định thuật toán và hàm băm an toàn.
- **Bằng chứng sử dụng khóa:** chữ ký hợp lệ cho thấy chữ ký được tạo bằng khóa riêng tương ứng với khóa công khai đã kiểm tra, hoặc bởi một bên có quyền sử dụng khóa đó.
- **Hỗ trợ xác thực nguồn gốc:** nếu khóa công khai được liên kết đáng tin cậy với danh tính của chủ thể, chữ ký hỗ trợ xác định nguồn gốc dữ liệu trong ngữ cảnh đó.

### Chữ ký số không cung cấp điều gì?

Chữ ký số không che giấu nội dung. Người có bản thông điệp và chữ ký vẫn có thể đọc thông điệp nếu nó không được mã hóa riêng.

Chữ ký hợp lệ cũng không tự chứng minh rằng nội dung là đúng, người ký đã đọc nội dung, hay người ký là một cá nhân cụ thể đang trực tiếp thao tác. Chữ ký cho thấy khóa riêng tương ứng đã được sử dụng. Việc gắn khóa với danh tính, kiểm soát người được phép dùng khóa, bảo vệ khóa và quản lý vòng đời chứng chỉ là các phần khác của hệ thống tin cậy.

Khái niệm không thể chối bỏ (non-repudiation) đôi khi được nhắc đến cùng chữ ký số. Tuy nhiên, chữ ký không tự động tạo ra kết luận pháp lý hoặc bằng chứng tuyệt đối rằng một cá nhân đã ký. Muốn đánh giá trách nhiệm cần xem xét việc quản lý khóa, xác minh danh tính, quy trình phê duyệt, thời điểm, nhật ký và quy định áp dụng.

### Ví dụ: xác minh một tài liệu được phát hành

Một tổ chức phát hành tài liệu điện tử và ký bằng khóa riêng của tổ chức. Người nhận lấy chứng chỉ hoặc khóa công khai đáng tin cậy, kiểm tra trạng thái chứng chỉ rồi xác minh chữ ký trên đúng nội dung tài liệu. Nếu chữ ký hợp lệ, người nhận có cơ sở tin rằng dữ liệu chưa bị thay đổi kể từ khi được ký và chữ ký gắn với khóa công khai của tổ chức theo chuỗi tin cậy đã kiểm tra.

Nếu tài liệu bị sửa dù chỉ một phần, chữ ký trên bản đã sửa không còn xác minh hợp lệ. Nếu chứng chỉ đã hết hạn, bị thu hồi hoặc không phù hợp mục đích ký tài liệu, người nhận cũng không nên kết luận rằng chữ ký có thể được tin cậy chỉ dựa trên phép xác minh toán học.

## 3. Mã hóa: bảo vệ tính bí mật của dữ liệu

Mã hóa (encryption) biến dữ liệu rõ thành dữ liệu mã hóa bằng một thuật toán và khóa. Bên có khóa giải mã phù hợp có thể khôi phục nội dung. Mục tiêu chính của mã hóa là giữ bí mật dữ liệu trước những người không có quyền giải mã.

### Mã hóa khóa bí mật

Mã hóa khóa bí mật (symmetric encryption) dùng cùng một khóa bí mật cho quá trình mã hóa và giải mã, hoặc dùng các khóa được suy ra từ cùng bí mật. Hai bên cần có cách phân phối và bảo vệ khóa trước khi trao đổi dữ liệu.

~~~text
Dữ liệu rõ + Khóa bí mật
          |
          v
       Mã hóa
          |
          v
       Bản mã
          |
          v
Giải mã + cùng khóa bí mật
          |
          v
       Dữ liệu rõ
~~~

Ưu điểm của mã hóa khóa bí mật là hiệu quả và phù hợp để bảo vệ lượng dữ liệu lớn. Thách thức chính là phân phối khóa an toàn, kiểm soát ai được biết khóa và thay khóa khi cần.

### Mã hóa khóa công khai

Trong mô hình mã hóa khóa công khai, người gửi có thể dùng khóa công khai của người nhận để mã hóa dữ liệu hoặc một bí mật. Người nhận dùng khóa riêng tương ứng để giải mã.

~~~text
NGƯỜI GỬI                              NGƯỜI NHẬN
Dữ liệu hoặc bí mật
      |
      v
Mã hóa bằng khóa công khai  -------->  Bản mã
                                           |
                                           v
                                Giải mã bằng khóa riêng
                                           |
                                           v
                                      Nội dung gốc
~~~

Chỉ chủ thể kiểm soát khóa riêng phù hợp mới có thể giải mã theo thiết kế của thuật toán. Tuy vậy, mã hóa bằng khóa công khai không tự chứng minh ai đã tạo bản mã. Bất kỳ ai có khóa công khai của người nhận đều có thể tạo dữ liệu mã hóa gửi tới người nhận đó. Vì vậy, nếu cần xác thực nguồn gửi, hệ thống phải bổ sung chữ ký số hoặc cơ chế xác thực thông điệp phù hợp.

### Mã hóa lai trong thực tế

Mã hóa khóa công khai thường có chi phí tính toán cao hơn các thuật toán mã hóa đối xứng và không phải cách tối ưu để mã hóa trực tiếp dữ liệu lớn. Nhiều giao thức dùng mô hình mã hóa lai:

1. Tạo một khóa phiên ngẫu nhiên.
2. Dùng thuật toán đối xứng để mã hóa nội dung bằng khóa phiên.
3. Dùng cơ chế khóa công khai phù hợp để bảo vệ hoặc thiết lập khóa phiên cho người nhận.
4. Người nhận khôi phục khóa phiên rồi dùng nó giải mã nội dung.

Trong các giao thức hiện đại, việc thiết lập khóa phiên thường được thực hiện bằng thỏa thuận khóa và hàm dẫn xuất khóa, thay vì đơn giản mã hóa trực tiếp khóa phiên. Dù dùng cơ chế nào, khóa phiên phải được tạo, sử dụng, giới hạn phạm vi và hủy theo thiết kế an toàn.

### Mã hóa không tự bảo đảm tính toàn vẹn

Mã hóa chỉ nhằm giữ bí mật nếu dùng một chế độ chỉ cung cấp tính bí mật. Một số dạng mã hóa có thể cho phép kẻ tấn công sửa đổi bản mã hoặc gây ra hành vi không mong muốn mà bên nhận không phát hiện đầy đủ.

Với dữ liệu cần cả bí mật và toàn vẹn, nên dùng cơ chế mã hóa có xác thực (authenticated encryption), thường được gọi là AEAD. Cơ chế này tạo bản mã cùng thẻ xác thực để bên nhận kiểm tra dữ liệu và thông tin phụ đã được bảo vệ. Bên nhận cần xác minh thẻ trước khi sử dụng nội dung giải mã. Không nên tự ghép thuật toán mã hóa và kiểm tra toàn vẹn theo một thứ tự tùy ý nếu chưa có thiết kế mật mã được đánh giá.

## 4. Thỏa thuận khóa: cùng thiết lập một bí mật

Thỏa thuận khóa (key agreement) là quá trình trong đó các bên trao đổi thông tin công khai để cùng tính ra một bí mật chung mà người quan sát chỉ biết thông tin trao đổi không thể dễ dàng suy ra. Các bên sau đó dùng hàm dẫn xuất khóa (KDF) để tạo khóa phiên phục vụ mã hóa, xác thực thông điệp hoặc những mục đích đã định.

Một ví dụ phổ biến về nguyên lý là Diffie–Hellman. Mỗi bên tạo một giá trị bí mật riêng, trao đổi giá trị công khai được tính từ bí mật đó và tham số chung, rồi kết hợp giá trị công khai của bên kia với bí mật của mình để tính ra cùng một bí mật chung.

~~~text
BÊN A                                  BÊN B
Bí mật riêng a                         Bí mật riêng b
      |                                      |
      v                                      v
Tính giá trị công khai A             Tính giá trị công khai B
      |                                      |
      +------------ Trao đổi --------------->+
      |<----------- Giá trị công khai -------+
      |                                      |
      v                                      v
Kết hợp B với a                      Kết hợp A với b
      |                                      |
      v                                      v
Bí mật chung S                       Bí mật chung S
~~~

Hai bên tính ra cùng một bí mật chung dù không truyền bí mật riêng qua mạng. Người nghe lén có thể quan sát các giá trị công khai nhưng, với tham số và thuật toán an toàn, không thể suy ra bí mật chung trong thực tế.

### Thỏa thuận khóa không phải là mã hóa

Thỏa thuận khóa tạo bí mật chung. Nó không tự mã hóa thông điệp ứng dụng. Sau khi có bí mật chung, các bên thường đưa nó qua KDF để tạo khóa đối xứng rồi dùng khóa đó với cơ chế mã hóa phù hợp.

### Thỏa thuận khóa không tự xác thực bên kia

Nếu một giao thức thỏa thuận khóa không xác thực danh tính các bên, kẻ tấn công có thể đứng giữa hai kết nối và tự thỏa thuận một khóa với mỗi bên. Mỗi bên tưởng rằng mình đang chia sẻ khóa với bên kia, trong khi thực tế đang chia sẻ khóa với kẻ tấn công. Đây là tấn công xen giữa (man-in-the-middle).

Để chống kiểu tấn công này, giao thức cần ràng buộc quá trình thỏa thuận khóa với danh tính đã xác thực, chẳng hạn dùng chữ ký số trên dữ liệu bắt tay, chứng chỉ số, mã xác thực thông điệp với khóa đã tin cậy hoặc một cơ chế xác thực được thiết kế phù hợp. Việc xác minh danh tính cần bao gồm kiểm tra chứng chỉ và mục đích sử dụng, không chỉ đọc tên chủ thể.

### Khóa tạm thời và tính bí mật chuyển tiếp

Một số giao thức dùng khóa tạm thời (ephemeral key) được tạo riêng cho một phiên hoặc một khoảng thời gian ngắn. Khi kết hợp với giao thức xác thực và dẫn xuất khóa đúng cách, việc dùng khóa tạm thời có thể hỗ trợ tính bí mật chuyển tiếp (forward secrecy): nếu khóa dài hạn của một bên bị lộ về sau, kẻ tấn công không vì thế mà tự động giải mã được các phiên cũ đã ghi lại.

Tính bí mật chuyển tiếp phụ thuộc vào giao thức, cách tạo và hủy bí mật tạm thời, cũng như cách bảo vệ khóa phiên. Chỉ gọi một giá trị là "tạm thời" không đủ tạo ra thuộc tính này.

## 5. Vai trò của hàm dẫn xuất khóa

Bí mật chung thu được từ thỏa thuận khóa không nên được dùng trực tiếp như khóa mã hóa cho mọi mục đích. Hàm dẫn xuất khóa (Key Derivation Function, KDF) chuyển bí mật đầu vào thành một hoặc nhiều khóa có kích thước và mục đích xác định.

KDF có thể kết hợp thêm thông tin ngữ cảnh, chẳng hạn:

- Danh tính hoặc vai trò của các bên.
- Thông tin phân biệt chiều gửi và chiều nhận.
- Mã định danh phiên hoặc tham số bắt tay.
- Mục đích sử dụng của khóa.
- Giá trị ngẫu nhiên công khai hoặc salt theo thiết kế giao thức.

Việc đưa ngữ cảnh vào quá trình dẫn xuất giúp tránh dùng nhầm một khóa cho các vai trò hoặc mục đích khác nhau. Ví dụ, hai bên có thể dẫn xuất khóa riêng cho chiều gửi và chiều nhận để mỗi hướng liên lạc có vật liệu khóa độc lập.

Một KDF không sửa được một thỏa thuận khóa yếu hoặc một bí mật đã bị lộ. Chất lượng đầu vào, giao thức, thuật toán, tham số và việc bảo vệ trạng thái đều quan trọng.

## 6. So sánh ba hoạt động

| Khía cạnh | Ký số | Mã hóa | Thỏa thuận khóa |
|---|---|---|---|
| Mục tiêu chính | Toàn vẹn và bằng chứng sử dụng khóa ký | Bí mật nội dung | Cùng thiết lập bí mật |
| Đầu vào chính | Dữ liệu và khóa riêng ký | Dữ liệu và khóa mã hóa | Tham số công khai và bí mật riêng của mỗi bên |
| Vai trò của khóa công khai | Xác minh chữ ký | Có thể mã hóa hoặc bảo vệ bí mật cho người nhận | Có thể tham gia cơ chế trao đổi hoặc xác thực khóa, tùy thuật toán |
| Vai trò của khóa riêng | Tạo chữ ký | Có thể giải mã dữ liệu được mã hóa cho chủ thể | Tạo giá trị tham gia thỏa thuận |
| Kết quả | Chữ ký có thể được xác minh | Bản mã có thể được giải mã bởi bên có khóa | Bí mật chung để dẫn xuất khóa |
| Có tự xác thực danh tính không? | Chỉ khi khóa công khai được liên kết đáng tin cậy với danh tính và quy trình ký được xác minh | Không | Không, trừ khi được kết hợp với cơ chế xác thực |
| Có tự bảo vệ mọi mục tiêu không? | Không cung cấp bí mật | Không nhất thiết cung cấp toàn vẹn hoặc xác thực nguồn gửi | Chưa trực tiếp bảo vệ dữ liệu ứng dụng |

Có thể ghi nhớ theo mục tiêu:

- Cần chứng minh dữ liệu gắn với khóa ký và phát hiện sửa đổi: dùng chữ ký số.
- Cần giữ nội dung bí mật trước người không có quyền: dùng mã hóa.
- Cần thiết lập bí mật phiên chung qua kênh trao đổi: dùng thỏa thuận khóa.
- Cần một kênh liên lạc an toàn: kết hợp thỏa thuận khóa đã xác thực, KDF, mã hóa có xác thực và quản lý khóa theo một giao thức được đánh giá.

## 7. Kết hợp trong một phiên liên lạc an toàn

Một phiên liên lạc bảo mật thường cần nhiều mục tiêu cùng lúc: hai bên cần biết mình đang nói chuyện với ai, thiết lập khóa chung, giữ bí mật nội dung và phát hiện dữ liệu bị sửa đổi.

Một quy trình khái quát có thể gồm:

1. Hai bên trao đổi thông tin bắt tay và các tham số mật mã được hỗ trợ.
2. Mỗi bên xác minh danh tính bên kia qua chứng chỉ và bằng chứng chữ ký trên dữ liệu bắt tay, hoặc qua cơ chế xác thực phù hợp khác.
3. Hai bên thực hiện thỏa thuận khóa để tạo bí mật chung.
4. KDF dẫn xuất các khóa phiên theo ngữ cảnh, chiều truyền và mục đích sử dụng.
5. Dữ liệu ứng dụng được bảo vệ bằng mã hóa có xác thực.
6. Khi phiên kết thúc hoặc đạt giới hạn chính sách, khóa phiên và trạng thái bí mật được hủy hoặc thay mới theo thiết kế.

~~~text
Xác minh danh tính và tham số bắt tay
                 |
                 v
      Thỏa thuận khóa đã xác thực
                 |
                 v
          Bí mật chung
                 |
                 v
        Hàm dẫn xuất khóa
                 |
                 v
        Các khóa phiên riêng
                 |
                 v
       Mã hóa có xác thực dữ liệu
                 |
                 v
      Kiểm tra và giải mã ở bên nhận
~~~

Đây là mô tả khái niệm, không phải hướng dẫn tự thiết kế giao thức. Trong triển khai thực tế, nên sử dụng giao thức chuẩn đã được đánh giá và cấu hình phù hợp. Tự ghép các thuật toán riêng lẻ có thể bỏ sót xác thực, ràng buộc ngữ cảnh, bảo vệ chống phát lại hoặc xử lý lỗi.

## 8. Những nhầm lẫn và lỗi thiết kế thường gặp

- **Xem ký số là một dạng mã hóa:** chữ ký số tạo bằng chứng có thể xác minh; nó không làm nội dung trở nên bí mật.
- **Dùng khóa công khai để mã hóa rồi nghĩ rằng đã xác thực người gửi:** mọi người có khóa công khai của người nhận đều có thể mã hóa dữ liệu gửi tới họ. Cần thêm cơ chế xác thực nguồn gửi.
- **Nghĩ rằng mã hóa luôn ngăn được sửa đổi:** cơ chế chỉ cung cấp bí mật có thể không phát hiện thay đổi bản mã. Dùng mã hóa có xác thực hoặc cơ chế toàn vẹn phù hợp.
- **Xem thỏa thuận khóa là xác thực:** hai bên có thể tạo khóa chung mà không biết bên kia là ai. Cần xác thực thỏa thuận khóa để chống tấn công xen giữa.
- **Gửi khóa riêng qua kênh liên lạc:** khóa riêng cần được giữ bí mật và bảo vệ. Các giao thức khóa công khai được thiết kế để bên kia có thể xác minh hoặc thiết lập bí mật mà không phải nhận khóa riêng của bạn.
- **Dùng lại một khóa cho nhiều mục đích:** khóa ký, khóa mã hóa và khóa phiên có yêu cầu khác nhau. Dùng khóa theo đúng mục đích, dẫn xuất khóa riêng và tuân thủ giới hạn sử dụng.
- **Bỏ qua xác minh chứng chỉ:** chứng chỉ không đáng tin chỉ vì có chữ ký. Cần xác minh chuỗi tin cậy, danh tính, thời hạn, mục đích và trạng thái.
- **Không ràng buộc dữ liệu bắt tay vào xác thực:** chữ ký hoặc mã xác thực cần bao phủ đúng dữ liệu và ngữ cảnh giao thức để tránh bị chuyển sang phiên hoặc vai trò khác.
- **Tự xây dựng thuật toán hoặc giao thức:** những lỗi nhỏ trong tham số, thứ tự thao tác, xác minh lỗi và quản lý khóa có thể làm mất toàn bộ thuộc tính bảo mật. Ưu tiên giao thức và thư viện mật mã đã được đánh giá.

## 9. Bài tập tự kiểm tra

1. Một tổ chức ký số lên tài liệu và gửi tài liệu cho đối tác. Đối tác có thể đọc nội dung không? Chữ ký giúp đối tác kiểm tra những điều gì?
2. Một người gửi mã hóa dữ liệu bằng khóa công khai của người nhận. Vì sao người nhận chưa thể kết luận ai đã tạo dữ liệu đó?
3. Hai bên thực hiện thỏa thuận khóa nhưng không xác thực danh tính. Mô tả cách kẻ tấn công xen giữa có thể tạo hai bí mật riêng với hai bên.
4. Vì sao không nên dùng trực tiếp cùng một bí mật chung cho cả hai chiều truyền và cho nhiều mục đích? Vai trò của KDF là gì?
5. Một bản mã được giải mã thành nội dung nhưng không có thẻ xác thực hợp lệ. Bên nhận nên xử lý dữ liệu đó như thế nào và vì sao?
6. Với một phiên liên lạc cần xác thực hai bên, giữ bí mật nội dung và phát hiện sửa đổi, hãy xác định phần việc của chứng chỉ, chữ ký số, thỏa thuận khóa, KDF và mã hóa có xác thực.

## Kết luận

Ký số, mã hóa và thỏa thuận khóa là ba hoạt động mật mã với ba vai trò riêng. Ký số hỗ trợ kiểm tra tính toàn vẹn và việc sử dụng khóa ký; mã hóa bảo vệ tính bí mật; thỏa thuận khóa giúp các bên thiết lập bí mật chung để tạo khóa phiên. Chúng cần được kết hợp với xác thực danh tính, chứng chỉ tin cậy, hàm dẫn xuất khóa và quản lý khóa đúng cách. Hiểu đúng ranh giới giữa các hoạt động giúp chọn cơ chế phù hợp và tránh tạo ra cảm giác an toàn giả khi một thuộc tính bảo mật vẫn còn thiếu.
