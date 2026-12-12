# Chẩn đoán thiếu chứng chỉ trung gian, sai chuỗi và CA không được tin cậy

Khi một kết nối sử dụng chứng chỉ số thất bại, nguyên nhân thường không nằm ở một trường duy nhất. Bên xác minh phải xây dựng đường dẫn từ chứng chỉ đầu cuối đến một điểm neo tin cậy đã được cấu hình, sau đó kiểm tra chữ ký, thời hạn, ràng buộc CA, mục đích sử dụng, danh tính và chính sách liên quan. Một chứng chỉ đầu cuối có chữ ký hợp lệ vẫn có thể bị từ chối nếu thiếu chứng chỉ trung gian, chuỗi được xây dựng qua một CA không phù hợp hoặc CA gốc không nằm trong miền tin cậy của bên xác minh.

Chẩn đoán hiệu quả cần phân biệt ba nhóm lỗi thường bị nhầm lẫn: **thiếu dữ liệu để xây dựng chuỗi**, **đường dẫn chứng chỉ không hợp lệ**, và **đường dẫn hợp lệ về mặt mật mã nhưng không kết thúc tại CA được tin cậy**. Ngoài ra, lỗi tên máy chủ, mục đích sử dụng hoặc trạng thái thu hồi cũng có thể xuất hiện cùng lúc nhưng là các bước kiểm tra riêng. Sửa đúng nguyên nhân giúp khôi phục kết nối mà không mở rộng trust store hoặc bỏ qua xác minh.

Bài học này trình bày quy trình vận hành và xử lý sự cố xác thực chứng chỉ ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Hiểu chuỗi chứng chỉ và đường dẫn tin cậy

Chứng chỉ đầu cuối (end-entity certificate hoặc leaf certificate) thường đại diện cho máy chủ, máy khách, người dùng, thiết bị hoặc workload. Chứng chỉ này được CA phát hành và ký. CA phát hành có thể là CA trung gian; CA trung gian lại được một CA cấp cao hơn ký, cho đến khi đường dẫn kết thúc tại một trust anchor mà bên xác minh đã chấp nhận.

Ví dụ một đường dẫn đơn giản:

```text
Chứng chỉ dịch vụ (leaf)
        |
        | được ký bởi
        v
CA trung gian (Intermediate CA)
        |
        | được ký bởi
        v
CA gốc (Root CA / Trust Anchor)
        |
        v
Trust store của bên xác minh
```

Trong ví dụ này, leaf chứng minh khóa công khai của dịch vụ được CA trung gian chứng nhận. Chứng chỉ trung gian chứng minh CA trung gian được CA gốc cấp quyền phát hành. Bên xác minh cần có hoặc có cách lấy được intermediate phù hợp, đồng thời phải tin cậy root theo chính sách của mình.

### 1.1. Chain certificate và certification path

Hai khái niệm cần phân biệt:

- **Certificate chain** thường được dùng để chỉ tập chứng chỉ được cung cấp hoặc liên kết với nhau, chẳng hạn leaf và một hay nhiều intermediate.
- **Certification path** là đường dẫn mà bên xác minh xây dựng và kiểm tra từ chứng chỉ mục tiêu đến trust anchor, bao gồm việc đánh giá chữ ký, thời hạn, ràng buộc CA và chính sách.

Một danh sách chứng chỉ được gửi lên không tự động trở thành đường dẫn hợp lệ. Bên xác minh phải xác định quan hệ issuer/subject, kiểm tra chữ ký và áp dụng các ràng buộc. Cũng có thể có nhiều đường dẫn ứng viên do CA cross-sign hoặc do cùng một CA có nhiều chứng chỉ.

### 1.2. Trust anchor là cấu hình tin cậy cục bộ

Root CA không được tin cậy chỉ vì nó xuất hiện trong chuỗi do peer gửi. Trust anchor là điểm neo mà bên xác minh đã chấp nhận qua cấu hình, chính sách hoặc quy trình quản trị riêng. Nó thường được lưu trong trust store của hệ thống, ứng dụng hoặc miền xác thực.

Trong nhiều triển khai, bên trình chứng chỉ gửi leaf cùng các intermediate cần thiết, nhưng không gửi root. Bên nhận đã có root phù hợp trong trust store. Việc gửi kèm một root không quen thuộc không buộc bên nhận phải tin root đó.

## 2. Phân biệt ba nhóm lỗi chính

| Nhóm lỗi | Điều gì xảy ra? | Dấu hiệu thường gặp | Hướng xử lý đầu tiên |
| --- | --- | --- | --- |
| Thiếu chứng chỉ trung gian | Không có đủ chứng chỉ để nối leaf đến CA cao hơn. | Không tìm được issuer phù hợp; đường dẫn dừng ở intermediate chưa biết. | Kiểm tra chuỗi được gửi và nguồn intermediate được quản lý. |
| Sai hoặc không hợp lệ về cấu trúc/quan hệ | Có chứng chỉ nhưng chữ ký, ràng buộc CA, thời hạn hoặc quan hệ issuer không hợp lệ. | Chữ ký không xác minh, chứng chỉ không được phép ký CA con, path length hoặc name constraints vi phạm. | Xác định chứng chỉ và điều kiện cụ thể làm đường dẫn thất bại. |
| CA không được tin cậy | Đường dẫn có thể nối và chữ ký hợp lệ nhưng không kết thúc tại trust anchor được chấp nhận. | Unknown CA, untrusted issuer hoặc unable to get local issuer/trust anchor. | Kiểm tra miền tin cậy và quy trình phê duyệt CA. |

Thông báo lỗi từ thư viện hoặc thiết bị có thể dùng thuật ngữ khác nhau. Không nên chỉ dựa vào một chuỗi lỗi; cần kiểm tra chứng chỉ mục tiêu, các intermediate, trust store và chính sách đang áp dụng.

## 3. Chẩn đoán thiếu chứng chỉ trung gian

Thiếu intermediate là lỗi phổ biến khi dịch vụ chỉ gửi leaf certificate. Máy khách nhận leaf nhưng không có chứng chỉ CA phát hành tương ứng trong kho cục bộ hoặc cache. Khi đó, nó không thể xây dựng đường dẫn đến trust anchor dù leaf và CA có thể hoàn toàn hợp lệ.

### 3.1. Dấu hiệu nhận biết

Các dấu hiệu thường gặp:

- Leaf có trường Issuer chỉ đến một CA trung gian, nhưng bên nhận không có chứng chỉ CA đó.
- Đường dẫn dừng ở leaf hoặc intermediate chưa thể xác minh.
- Một số máy khách kết nối được vì đã có intermediate trong cache; máy khác thất bại.
- Kết nối hoạt động sau khi cài đặt intermediate thủ công, nhưng thất bại trên môi trường sạch.
- Lỗi xuất hiện sau khi thay chứng chỉ máy chủ hoặc chuyển sang CA phát hành mới.

Khả năng kết nối khác nhau giữa các máy khách có thể chỉ ra sự khác biệt về cache hoặc trust store. Tuy nhiên, không nên mặc định cache là nguyên nhân; cần xác minh chính xác intermediate nào đang thiếu và nguồn phát hành của nó.

### 3.2. Kiểm tra danh sách chứng chỉ được gửi

Ở phía dịch vụ trình chứng chỉ, kiểm tra danh sách chứng chỉ gửi trong bắt tay:

1. Có đúng leaf certificate đang được cấu hình không?
2. Issuer của leaf là CA nào?
3. Có intermediate tương ứng với issuer đó không?
4. Nếu có nhiều tầng CA, các intermediate cần thiết có đủ không?
5. Thứ tự và quan hệ giữa các chứng chỉ có hợp lý không?
6. Có gửi nhầm chứng chỉ CA không liên quan hoặc một intermediate đã hết hạn không?

Trong TLS, thông thường máy chủ gửi chứng chỉ đầu cuối và các intermediate cần thiết để máy khách xây dựng đường dẫn. Root thường được lấy từ trust store của máy khách và không cần gửi. Một số cấu hình hoặc giao thức có thể có quy tắc riêng, nhưng không được coi việc gửi root là cách tạo niềm tin.

### 3.3. Lấy intermediate từ nguồn được kiểm soát

Intermediate có thể được phân phối cùng cấu hình dịch vụ, qua kho chứng chỉ nội bộ hoặc được lấy từ nguồn AIA nếu chính sách cho phép. Bất kể nguồn nào, chứng chỉ nhận được vẫn phải được xác minh chữ ký và quan hệ với issuer. Tải được một chứng chỉ từ URL không biến nó thành CA đáng tin.

Không nên tải intermediate từ một nguồn không được kiểm soát rồi cài trực tiếp vào trust store. Intermediate là một chứng chỉ CA có thể phát hành chứng chỉ con; việc thêm hoặc tin cậy sai intermediate có thể mở rộng quyền phát hành ngoài dự kiến.

### 3.4. Ví dụ thiếu intermediate

Giả sử dịch vụ gửi:

```text
Leaf: api.example.org
Issuer của leaf: Example Issuing CA 02
```

Nhưng dịch vụ không gửi chứng chỉ `Example Issuing CA 02`, và máy khách chưa có chứng chỉ này. Máy khách không thể kiểm tra chữ ký leaf bằng khóa công khai của CA phát hành. Nếu tổ chức có intermediate chính xác, đã được xác minh và có đường dẫn đến root tin cậy, biện pháp đúng là cấu hình dịch vụ gửi intermediate đó hoặc phân phối nó qua kênh quản trị.

Thêm một root không liên quan vào trust store sẽ không giải quyết được việc thiếu chứng chỉ CA phát hành. Cần xác định đúng mắt xích bị thiếu.

## 4. Chẩn đoán chuỗi sai hoặc đường dẫn không hợp lệ

Có đủ số lượng chứng chỉ không có nghĩa chuỗi đúng. Một intermediate có thể không phải issuer của leaf; chứng chỉ CA có thể thiếu quyền ký CA con; chữ ký có thể sai; hoặc các ràng buộc của đường dẫn có thể bị vi phạm.

### 4.1. Issuer và Subject không tạo thành quan hệ hợp lệ

Thông thường, Subject của chứng chỉ CA phát hành phải tương ứng với Issuer của chứng chỉ con. Tuy nhiên, chỉ so sánh tên chưa đủ. Bên xác minh còn phải kiểm tra chữ ký chứng chỉ con bằng khóa công khai của CA và sử dụng các định danh khóa như Authority Key Identifier (AKI) và Subject Key Identifier (SKI) khi có để lựa chọn ứng viên phù hợp.

Tên issuer giống nhau không chứng minh hai chứng chỉ dùng cùng khóa hoặc cùng CA. CA có thể được cấp lại chứng chỉ, thay khóa hoặc có nhiều phiên bản cross-signed. Vì vậy, không nên ghép chuỗi chỉ dựa trên tên hiển thị.

### 4.2. Chữ ký chứng chỉ không hợp lệ

Mỗi chứng chỉ trong đường dẫn, ngoại trừ cách xử lý trust anchor theo mô hình tin cậy, cần có chữ ký hợp lệ từ issuer tương ứng. Chữ ký sai có thể do:

- Chứng chỉ bị hỏng hoặc thay đổi sau khi phát hành.
- Ghép leaf với nhầm intermediate.
- Chứng chỉ được ký bằng khóa khác với khóa công khai trong intermediate đang dùng.
- Thuật toán hoặc tham số chữ ký không được hỗ trợ hoặc không được chính sách chấp nhận.
- Dữ liệu chứng chỉ không được mã hóa đúng định dạng.

Không nên bỏ qua lỗi chữ ký hoặc thay bằng một CA có tên gần giống. Cần lấy lại chứng chỉ đúng từ nguồn phát hành có thẩm quyền hoặc xác minh quy trình cấp phát.

### 4.3. Intermediate không được phép phát hành chứng chỉ con

Một chứng chỉ CA trung gian cần đáp ứng các ràng buộc CA theo X.509. Các kiểm tra quan trọng gồm:

- `BasicConstraints` cho biết chứng chỉ có `CA:TRUE` khi được dùng làm CA.
- `KeyUsage`, nếu được chỉ định, cho phép `keyCertSign` để ký chứng chỉ.
- `pathLenConstraint`, nếu có, không bị vi phạm bởi số CA trung gian nằm dưới CA đó.
- `NameConstraints`, nếu có, không bị vi phạm bởi tên trong chứng chỉ con.
- Các ràng buộc chính sách chứng chỉ và giới hạn khác được áp dụng theo đường dẫn.

Một chứng chỉ có tên chứa từ “CA” nhưng thiếu `CA:TRUE` không trở thành CA hợp lệ. Tương tự, có `CA:TRUE` nhưng Key Usage không cho phép ký chứng chỉ vẫn có thể khiến đường dẫn bị từ chối theo quy tắc áp dụng.

### 4.4. Đường dẫn hết hạn hoặc chưa có hiệu lực

Không chỉ leaf cần còn hiệu lực. Các chứng chỉ CA trung gian trong đường dẫn cũng phải đáp ứng điều kiện thời hạn theo quy tắc xác minh tại thời điểm đánh giá. Một intermediate hết hạn có thể làm nhiều chứng chỉ con cùng thất bại.

Kiểm tra:

- Đồng hồ của bên xác minh có chính xác không?
- `notBefore` và `notAfter` của leaf có phù hợp không?
- Intermediate nào hết hạn hoặc chưa có hiệu lực?
- Có chứng chỉ CA thay thế hợp lệ cùng issuer/key nhưng thời hạn khác không?
- Thời điểm đánh giá có được áp dụng đúng múi giờ và định dạng không?

Không nên kéo dài thời hạn chấp nhận bằng cách nới lỏng kiểm tra đồng hồ tùy tiện. Cần sửa đồng hồ hoặc thay chứng chỉ theo quy trình phát hành.

### 4.5. Name Constraints và Certificate Policies

CA có thể bị giới hạn về namespace hoặc loại định danh mà nó được phép chứng nhận. `NameConstraints` có thể giới hạn DNS, IP, email hoặc các dạng tên khác. `CertificatePolicies` và policy constraints có thể giới hạn chính sách được phép trong đường dẫn.

Một leaf có chữ ký đúng vẫn có thể không hợp lệ nếu tên hoặc policy vi phạm ràng buộc của CA trung gian. Khi chẩn đoán, cần xem cả extension của CA và leaf, không chỉ kiểm tra chữ ký.

## 5. Chẩn đoán CA không được tin cậy

Lỗi CA không được tin cậy khác với thiếu intermediate. Có thể bên xác minh đã có đủ chứng chỉ và xác minh được mọi chữ ký, nhưng root hoặc CA cuối cùng không nằm trong trust store được áp dụng cho kết nối đó.

### 5.1. Kiểm tra đúng trust store

Một hệ thống có thể có nhiều trust store:

- Trust store cấp hệ điều hành.
- Trust store riêng của ứng dụng hoặc thư viện TLS.
- Trust store riêng cho xác thực máy khách.
- Trust store dành cho một tenant, môi trường hoặc dịch vụ.
- Trust store được cấu hình trong một thiết bị mạng hoặc gateway.

Không nên giả định ứng dụng đang dùng cùng trust store với hệ điều hành. Cần xác định thành phần nào thực hiện xác minh và trust store nào được nạp vào thời điểm bắt tay.

### 5.2. Phân biệt CA đã biết với CA được tin cậy

Một chứng chỉ CA có thể được tìm thấy trong kho chứng chỉ hoặc được gửi kèm trong chuỗi nhưng chưa được đánh dấu là trust anchor. “Có chứng chỉ” và “tin cậy chứng chỉ” là hai trạng thái khác nhau.

Để thêm CA vào trust store, cần xác minh:

- Chủ sở hữu CA và miền quản trị.
- Dấu vân tay hoặc khóa công khai qua kênh độc lập đáng tin cậy.
- Mục đích và phạm vi chứng chỉ được CA phép phát hành.
- Profile, chính sách và quy trình vận hành của CA.
- Phạm vi hệ thống, tenant và môi trường sẽ chấp nhận CA.
- Cơ chế giám sát, thu hồi và loại bỏ trust anchor khi cần.

Không thêm CA chỉ vì một kết nối đang thất bại hoặc vì chứng chỉ được gửi kèm trong handshake. Việc thêm trust anchor là thay đổi miền tin cậy, cần phê duyệt và kiểm toán.

### 5.3. Trust store sai môi trường hoặc sai miền

Một CA dành cho development có thể không được phép phát hành danh tính production. Nếu máy chủ production dùng trust store chung quá rộng, chứng chỉ development có thể xây dựng được đường dẫn nhưng vẫn không nên được chấp nhận cho tài nguyên production.

Kiểm tra cả trust anchor lẫn profile, namespace, policy OID và quy tắc ánh xạ danh tính. Nếu CA được tin cậy ở một môi trường nhưng không được phép ở môi trường khác, hãy sửa trust configuration hoặc policy theo đúng ranh giới; không mở rộng trust toàn cục.

## 6. Cross-signing và nhiều đường dẫn chứng chỉ

Trong PKI, một CA có thể có nhiều chứng chỉ CA mang cùng khóa công khai hoặc được ký bởi các root khác nhau. Cách phát hành này thường được gọi là cross-signing. Nó hỗ trợ khả năng tương thích giữa các miền tin cậy, nhưng có thể khiến bên xác minh tìm thấy nhiều đường dẫn ứng viên.

Ví dụ:

```text
                         +--> Root A (được tin cậy)
Leaf --> Intermediate ---|
                         +--> Intermediate cross-signed --> Root B
```

Tùy chứng chỉ có sẵn và trust store, bên xác minh có thể chọn đường dẫn khác nhau. Một máy khách có Root A nhưng không có Root B có thể thành công qua đường dẫn thứ nhất và thất bại nếu chỉ nhận hoặc chọn đường dẫn thứ hai.

### 6.1. Dấu hiệu lỗi do alternate chain

- Một số hệ điều hành hoặc ứng dụng kết nối thành công, số khác thất bại.
- Cùng leaf nhưng kết quả xác minh khác nhau theo trust store hoặc cache.
- Có nhiều intermediate cùng Subject nhưng khác issuer, serial hoặc khóa.
- Thay đổi thứ tự chứng chỉ được gửi làm thay đổi đường dẫn được chọn.
- Một root cũ hết hạn hoặc bị loại khỏi trust store khiến đường dẫn trước đây không còn hợp lệ.

### 6.2. Cách xử lý

1. Thu thập chính xác leaf và các intermediate được gửi.
2. Xác định khóa công khai và issuer của từng chứng chỉ ứng viên.
3. Kiểm tra các đường dẫn có thể xây dựng đến trust anchor được chấp nhận.
4. Xác định trust store và phiên bản chính sách của các máy khách bị ảnh hưởng.
5. Chọn chuỗi phát hành phù hợp với tập máy khách được hỗ trợ.
6. Loại bỏ intermediate không cần thiết hoặc đã hết hạn khỏi cấu hình gửi.
7. Kiểm thử trên môi trường sạch, không phụ thuộc cache cũ.

Không nên gửi tất cả chứng chỉ CA mà hệ thống có thể tìm thấy. Một danh sách dài, trùng lặp hoặc chứa chứng chỉ hết hạn có thể làm tăng độ phức tạp và gây kết quả không nhất quán.

## 7. Phân biệt lỗi chuỗi với lỗi tên và mục đích sử dụng

Một đường dẫn tin cậy hợp lệ chưa đủ để chấp nhận chứng chỉ cho một kết nối cụ thể. Sau khi xây dựng đường dẫn, bên xác minh còn phải kiểm tra danh tính và mục đích sử dụng.

| Lỗi | Ý nghĩa | Cách kiểm tra |
| --- | --- | --- |
| Missing intermediate | Không đủ chứng chỉ để nối đường dẫn. | Kiểm tra issuer của leaf và intermediate tương ứng. |
| Unknown/untrusted CA | Không có trust anchor được chấp nhận. | Kiểm tra trust store, miền và chính sách CA. |
| Invalid signature | Chữ ký một chứng chỉ trong đường dẫn không hợp lệ. | Xác định issuer/key thực tế và chứng chỉ bị lỗi. |
| CA constraint violation | Intermediate không được phép ký hoặc đường dẫn vi phạm ràng buộc. | Kiểm tra BasicConstraints, KU, pathLen, NameConstraints và policy. |
| Hostname/IP mismatch | Chứng chỉ không đại diện đúng đích kết nối. | So khớp reference identity với SAN đúng loại. |
| EKU/KU mismatch | Chứng chỉ không phù hợp mục đích xác thực. | Kiểm tra profile, EKU và Key Usage. |
| Expired/not yet valid | Một chứng chỉ trong đường dẫn không nằm trong thời hạn hợp lệ. | Kiểm tra đồng hồ và thời hạn từng chứng chỉ. |
| Revoked | Chứng chỉ bị thu hồi theo nguồn trạng thái đã xác minh. | Kiểm tra CRL/OCSP, issuer và độ mới. |

Ví dụ, nếu chứng chỉ máy chủ có SAN sai hostname, thêm intermediate còn thiếu có thể làm đường dẫn thành công nhưng kết nối vẫn phải bị từ chối ở bước xác minh danh tính. Tương tự, một chứng chỉ client có chuỗi tin cậy hợp lệ nhưng EKU không cho phép client authentication không nên được chấp nhận cho mục đích đó.

## 8. Quy trình chẩn đoán có thứ tự

Một quy trình nhất quán giúp tránh thay đổi trust store hoặc chứng chỉ sai chỗ:

1. **Xác định bên thực hiện xác minh:** client, server, proxy, gateway hay dịch vụ AAA.
2. **Thu thập ngữ cảnh kết nối:** hostname hoặc định danh mục tiêu, phiên bản TLS, thời điểm, môi trường và loại xác thực.
3. **Lấy chuỗi thực tế được trình:** ghi nhận leaf và từng intermediate theo thứ tự, không chỉ dựa trên cấu hình dự kiến.
4. **Kiểm tra leaf:** Subject/SAN, Issuer, serial, thời hạn, KU/EKU và dấu vân tay.
5. **Nối từng mắt xích:** đối chiếu Issuer/Subject, AKI/SKI khi có và xác minh chữ ký bằng khóa công khai issuer.
6. **Kiểm tra CA constraints:** BasicConstraints, keyCertSign, pathLenConstraint, NameConstraints và CertificatePolicies.
7. **Xác định trust anchor:** kiểm tra đúng trust store đang được dùng và lý do CA cuối cùng được hoặc không được chấp nhận.
8. **Kiểm tra danh tính:** so khớp DNS/IP/URI reference identity với SAN theo quy tắc phù hợp.
9. **Kiểm tra trạng thái:** CRL/OCSP, chữ ký phản hồi, CertID và freshness nếu chính sách yêu cầu.
10. **So sánh môi trường:** trust store, intermediate cache, đồng hồ và phiên bản chính sách giữa máy khách thành công và thất bại.
11. **Sửa đúng thành phần:** cập nhật chain gửi, phân phối intermediate hoặc thay đổi trust anchor qua quy trình phê duyệt.
12. **Kiểm thử lại:** dùng môi trường sạch, kiểm tra kết nối hợp lệ và các trường hợp phải bị từ chối.

### 8.1. Cây quyết định rút gọn

```text
Không xác minh được chứng chỉ
          |
          v
Có đủ chứng chỉ để xây dựng đường dẫn?
       /                 \
     Không                Có
      |                   |
Kiểm tra intermediate     v
thiếu và nguồn lấy     Chữ ký và CA constraints hợp lệ?
                         /          \
                       Không         Có
                        |             |
                 Sửa chuỗi/CA         v
                              Đường dẫn tới trust anchor?
                                  /          \
                                Không         Có
                                 |             |
                          Kiểm tra trust      v
                          store/chính sách  Kiểm tra SAN,
                                           EKU, thời hạn,
                                           trạng thái và policy
```

## 9. Ví dụ xử lý các tình huống thường gặp

### 9.1. Dịch vụ quên gửi intermediate

Một máy khách mới không kết nối được đến dịch vụ. Leaf có issuer là `Example Issuing CA 02`; máy khách không có intermediate đó trong cache. Các máy khách cũ vẫn kết nối do đã từng nhận intermediate qua một kết nối trước.

Hướng xử lý:

1. Xác nhận intermediate bị thiếu bằng cách kiểm tra chuỗi thực tế.
2. Lấy intermediate chính xác từ CA hoặc kho quản trị.
3. Xác minh chữ ký và đường dẫn của intermediate đến root được tin cậy.
4. Cấu hình dịch vụ gửi leaf cùng intermediate cần thiết.
5. Kiểm thử trên máy khách sạch không có cache cũ.

### 9.2. Đã gửi đủ intermediate nhưng CA vẫn không được tin

Máy chủ gửi leaf và intermediate đúng. Chữ ký từng mắt xích hợp lệ, nhưng client không có root tương ứng trong trust store ứng dụng.

Hướng xử lý:

1. Xác định ứng dụng đang dùng trust store nào.
2. Xác minh danh tính và khóa công khai của root qua kênh độc lập.
3. Kiểm tra CA có thuộc miền tin cậy và profile được phép không.
4. Nếu được phê duyệt, phân phối trust anchor vào đúng trust store hoặc cấu hình đúng miền tin cậy.
5. Kiểm thử cả trường hợp chứng chỉ do CA khác phát hành phải bị từ chối.

Không nên thêm root chỉ vì nó được gửi trong handshake.

### 9.3. Intermediate có cùng Subject nhưng khác khóa

Một CA đã thay khóa và có hai chứng chỉ intermediate cùng Subject. Leaf được ký bằng khóa mới, nhưng dịch vụ gửi intermediate cũ. Tên issuer và subject có thể giống nhau, nhưng chữ ký leaf không xác minh bằng khóa công khai cũ.

Hướng xử lý là xác định khóa ký thực tế qua AKI/SKI và xác minh chữ ký, sau đó gửi intermediate đúng. Không nên chọn chứng chỉ chỉ dựa trên tên CA.

### 9.4. Chuỗi hợp lệ nhưng hostname không khớp

Leaf nối đến root tin cậy và mọi chữ ký đều hợp lệ, nhưng client truy cập `api.example.org` trong khi SAN chỉ có `admin.example.org`.

Đây là lỗi danh tính, không phải lỗi thiếu intermediate. Cần cấp chứng chỉ chứa DNS SAN phù hợp hoặc sửa đích kết nối nếu cấu hình ban đầu sai. Không tắt hostname verification để làm kết nối thành công.

### 9.5. Intermediate hết hạn

Một intermediate hết hạn trong khi leaf vẫn còn thời hạn. Tất cả leaf được phát hành qua intermediate đó có thể bị ảnh hưởng tùy thời điểm và chính sách xác minh.

Kiểm tra thời hạn của từng mắt xích, tìm intermediate thay thế hợp lệ và xác định leaf có cần cấp lại hay không. Không kéo dài thời hạn bằng cách sửa đồng hồ hoặc bỏ kiểm tra thời gian.

## 10. Sử dụng công cụ chẩn đoán một cách an toàn

Các công cụ kiểm tra chứng chỉ có thể hiển thị:

- Subject, Issuer, serial và dấu vân tay.
- SAN, KU, EKU và BasicConstraints.
- AKI/SKI và thuật toán chữ ký.
- Thời hạn hiệu lực.
- Chuỗi được gửi và đường dẫn được xây dựng.
- Trust anchor được chọn và lỗi xác minh cụ thể.

Khi thu thập bằng chứng, nên lưu lại:

1. Chứng chỉ leaf và intermediate được gửi trong phiên lỗi.
2. Trust store hoặc danh sách trust anchor mà bên xác minh sử dụng.
3. Thời điểm và đồng hồ của hệ thống.
4. Hostname hoặc danh tính tham chiếu được xác minh.
5. Kết quả kiểm tra từng chứng chỉ và lý do dừng xây dựng đường dẫn.
6. Môi trường, phiên bản thành phần xác minh và chính sách liên quan.

Không chia sẻ khóa riêng, passphrase hoặc dữ liệu bí mật phiên để chẩn đoán. Chứng chỉ công khai có thể được chia sẻ trong quy trình hỗ trợ phù hợp, nhưng cần đánh giá dữ liệu định danh và metadata có trong chứng chỉ.

### 10.1. Tránh thay đổi nhiều yếu tố cùng lúc

Nếu cùng lúc thêm root, thay intermediate, tắt kiểm tra hostname và bỏ kiểm tra thu hồi, kết nối có thể hoạt động nhưng không biết thay đổi nào giải quyết nguyên nhân. Cách này còn có thể che giấu lỗi khác và mở rộng miền tin cậy ngoài ý muốn.

Nên thay đổi một yếu tố có giả thuyết rõ, kiểm tra kết quả và lưu lại bằng chứng. Sau khi sửa, phải kiểm thử cả kết nối hợp lệ và các trường hợp không hợp lệ để bảo đảm chính sách vẫn được thực thi.

## 11. Các biện pháp phòng ngừa lỗi chuỗi

Để giảm sự cố trong vận hành:

- Chuẩn hóa quy trình đóng gói và gửi leaf cùng intermediate cần thiết.
- Duy trì kiểm kê CA, intermediate, root và thời hạn của từng chứng chỉ.
- Theo dõi lịch hết hạn và thay đổi khóa CA trước khi gây gián đoạn.
- Kiểm thử chuỗi trên môi trường sạch, không dựa vào cache đã có.
- Dùng profile phát hành nhất quán và giới hạn quyền CA.
- Phân phối trust anchor qua kênh quản trị có xác minh và phê duyệt.
- Tránh trust store toàn cục quá rộng; phân tách theo ứng dụng, tenant hoặc môi trường khi cần.
- Giám sát lỗi path building, unknown CA, signature failure và hostname mismatch riêng biệt.
- Kiểm tra CRL/OCSP như bước trạng thái độc lập sau khi xác định đúng issuer.
- Có kế hoạch thay CA, cross-sign và loại bỏ root cũ.

## 12. Những lỗi xử lý sự cố thường gặp

| Cách xử lý sai | Vì sao nguy hiểm | Cách xử lý đúng |
| --- | --- | --- |
| Thêm mọi CA được gửi kèm vào trust store | Peer có thể tự mở rộng miền tin cậy của bên nhận. | Chỉ cài trust anchor sau xác minh độc lập và phê duyệt. |
| Tắt xác minh chứng chỉ để kiểm tra nhanh rồi quên bật lại | Cho phép peer giả mạo hoặc chứng chỉ sai danh tính. | Dùng môi trường thử nghiệm cô lập; giữ xác minh trong vận hành. |
| Chỉ so sánh tên Subject/Issuer | Có thể ghép nhầm CA cùng tên nhưng khác khóa. | Kiểm tra chữ ký và AKI/SKI khi có. |
| Gửi toàn bộ root và intermediate có sẵn | Làm chuỗi dài, khó chọn đường dẫn và có thể chứa CA không liên quan. | Chỉ gửi leaf và intermediate cần thiết. |
| Cho rằng thiếu intermediate có thể sửa bằng cách thêm root | Không bổ sung khóa công khai của CA phát hành leaf. | Tìm và phân phối đúng intermediate. |
| Dùng trust store của hệ điều hành để suy ra ứng dụng cũng tin CA | Ứng dụng có thể dùng kho riêng. | Xác định đúng trust store thực tế của thành phần xác minh. |
| Bỏ qua thời hạn của intermediate | Đường dẫn vẫn không hợp lệ dù leaf còn hạn. | Kiểm tra thời hạn tất cả mắt xích. |
| Nhầm lỗi hostname với lỗi chain | Có thể thay CA hoặc chuỗi không cần thiết. | Tách kiểm tra path validation và reference identity. |
| Tin intermediate tải qua AIA mà không xác minh | Có thể đưa chứng chỉ giả hoặc sai vào đường dẫn. | Xác minh chữ ký, issuer và đường dẫn trước khi sử dụng. |
| Chỉ kiểm tra trên máy đã có cache | Che giấu cấu hình chain thiếu. | Kiểm thử trên môi trường sạch và nhiều loại client. |

## 13. Danh sách kiểm tra vận hành

Khi một kết nối xác thực chứng chỉ thất bại, hãy xác nhận:

1. Đã xác định đúng bên thực hiện xác minh và trust store thực tế.
2. Đã thu thập đúng leaf và danh sách intermediate được gửi trong phiên.
3. Issuer của từng chứng chỉ được nối với đúng CA; chữ ký được xác minh bằng đúng khóa công khai.
4. AKI/SKI được xem xét khi có nhiều chứng chỉ CA ứng viên.
5. Intermediate có `CA:TRUE` và Key Usage phù hợp khi được dùng làm CA.
6. `pathLenConstraint`, `NameConstraints` và CertificatePolicies không bị vi phạm.
7. Tất cả chứng chỉ trong đường dẫn còn hiệu lực tại thời điểm xác minh.
8. Đường dẫn kết thúc tại trust anchor được phê duyệt cho đúng ứng dụng, tenant và môi trường.
9. Không coi root được gửi kèm hoặc intermediate tải được là trust anchor tự động.
10. SAN khớp reference identity; lỗi tên được phân biệt với lỗi chuỗi.
11. KU/EKU phù hợp mục đích xác thực máy chủ hoặc máy khách.
12. Trạng thái thu hồi được kiểm tra riêng theo chính sách và nguồn tin cậy.
13. Đã xem xét alternate chain, cross-sign và khác biệt cache giữa các client.
14. Thay đổi khắc phục có phạm vi hẹp, được phê duyệt và có thể kiểm toán.
15. Đã kiểm thử trên môi trường sạch cùng các trường hợp phải bị từ chối.

Thiếu intermediate, sai đường dẫn và CA không được tin cậy là ba nguyên nhân khác nhau và cần cách khắc phục khác nhau. Intermediate bị thiếu cần được bổ sung từ nguồn xác thực; đường dẫn sai cần sửa quan hệ issuer, chữ ký hoặc ràng buộc CA; CA không được tin cậy cần được đánh giá trong đúng trust domain và chỉ thêm trust anchor qua quy trình quản trị. Khi chẩn đoán theo thứ tự, kiểm tra từng mắt xích và giữ riêng xác minh chuỗi với xác minh danh tính, người vận hành có thể khôi phục kết nối mà không làm suy yếu chính sách tin cậy.
