# Khóa công khai của chủ thể và chữ ký của tổ chức phát hành

Một chứng chỉ số cần trả lời hai câu hỏi khác nhau: **khóa công khai nào được gắn với chủ thể?** và **ai xác nhận nội dung liên kết đó?** Trong chứng chỉ X.509, trường Subject Public Key Info (SPKI) chứa khóa công khai của chủ thể cùng thông tin thuật toán. Chữ ký số của tổ chức phát hành (issuer) bảo vệ phần nội dung chứng chỉ đã được ký, qua đó cho phép bên nhận kiểm tra rằng nội dung không bị thay đổi kể từ khi issuer ký.

Hai thành phần này phối hợp để tạo bằng chứng có thể kiểm tra độc lập. Khóa công khai của chủ thể được dùng theo mục đích ghi trong chứng chỉ; chữ ký issuer được xác minh bằng khóa công khai của issuer. Chữ ký hợp lệ là một bước quan trọng, nhưng vẫn cần kiểm tra đường dẫn tin cậy, danh tính, thời hạn, mục đích sử dụng và trạng thái chứng chỉ trước khi chấp nhận.

## 1. Hai vai trò cần phân biệt trong chứng chỉ

Xét một chứng chỉ cấp cho máy chủ, người dùng hoặc thiết bị. Trong chứng chỉ có ít nhất hai vai trò khóa công khai:

- **Khóa công khai của chủ thể (subject public key):** khóa được chứng chỉ gắn với danh tính trong trường Subject và các thuộc tính liên quan. Khóa riêng tương ứng được chủ thể kiểm soát và phải được bảo vệ.
- **Khóa công khai của issuer:** khóa nằm trong chứng chỉ của tổ chức phát hành hoặc CA cấp trên. Khóa này được dùng để xác minh chữ ký mà issuer tạo trên chứng chỉ đang xét.

Ví dụ về quan hệ:

~~~text
Chứng chỉ của chủ thể
    |
    +-- Subject
    |      Danh tính được chứng chỉ mô tả
    |
    +-- Subject Public Key Info
    |      Khóa công khai của chủ thể
    |
    +-- Issuer
    |      Tên tổ chức phát hành
    |
    +-- Signature Algorithm
    |      Thuật toán dùng để ký chứng chỉ
    |
    +-- Signature Value
           Chữ ký do issuer tạo

Chứng chỉ của issuer
    |
    +-- Subject Public Key Info
           Khóa công khai dùng để kiểm tra
           chữ ký trên chứng chỉ chủ thể
~~~

Không được nhầm khóa công khai của chủ thể với khóa công khai dùng xác minh chữ ký issuer. Chúng thuộc về hai vai trò khác nhau, thường nằm trong hai chứng chỉ khác nhau và phục vụ hai phép kiểm tra khác nhau.

## 2. Subject Public Key Info chứa những gì?

Trong cấu trúc X.509, trường `subjectPublicKeyInfo` (SPKI) chứa:

1. **algorithm:** một cấu trúc AlgorithmIdentifier xác định loại thuật toán khóa công khai và các tham số liên quan nếu có.
2. **subjectPublicKey:** một BIT STRING chứa biểu diễn khóa công khai theo quy tắc của thuật toán đó.

Có thể hình dung cấu trúc ở mức khái niệm:

~~~text
SubjectPublicKeyInfo
    |
    +-- algorithm
    |      +-- algorithm identifier
    |      +-- algorithm parameters (nếu có)
    |
    +-- subjectPublicKey
           +-- BIT STRING chứa dữ liệu khóa
~~~

SPKI không chỉ là một dãy byte khóa công khai. Phần định danh thuật toán giúp bên nhận biết cách diễn giải dữ liệu trong BIT STRING và những phép toán nào có thể áp dụng.

Ví dụ ở mức khái niệm:

| Loại khóa | Thông tin được SPKI mô tả | Cách dùng thường gặp |
|---|---|---|
| Khóa RSA | Các thành phần công khai của khóa RSA và định danh thuật toán | Xác minh chữ ký hoặc các phép toán khóa công khai được chính sách cho phép |
| Khóa elliptic-curve | Đường cong và điểm công khai theo biểu diễn được quy định | Xác minh chữ ký hoặc thiết lập khóa theo thuật toán phù hợp |
| Khóa EdDSA | Định danh thuật toán và dữ liệu khóa công khai tương ứng | Xác minh chữ ký theo thuật toán đó |

Đây là các ví dụ về họ thuật toán, không phải danh sách đầy đủ. Việc một loại khóa có xuất hiện trong SPKI không có nghĩa mọi mục đích sử dụng đều được cho phép. Bên xác thực phải xét Key Usage, Extended Key Usage, chính sách mật mã và ngữ cảnh giao thức.

### Vì sao thuật toán và tham số phải được diễn giải chính xác?

Một bên nhận không thể tùy ý chọn cách giải mã BIT STRING. Nó phải diễn giải theo định danh thuật toán và các tham số của SPKI. Nếu định danh hoặc tham số không được hỗ trợ, không hợp lệ hoặc trái chính sách, chứng chỉ cần bị từ chối theo quy tắc của hệ thống.

Một số thuật toán có tham số cần được biểu diễn tường minh; một số khác yêu cầu tham số vắng mặt hoặc tuân theo quy tắc cụ thể. Không nên tự chuẩn hóa, bỏ qua hoặc thay thế tham số theo phỏng đoán vì điều đó có thể khiến hai bên diễn giải khóa khác nhau hoặc chấp nhận cấu trúc không hợp lệ.

## 3. Khóa công khai của chủ thể được dùng để làm gì?

Khóa công khai trong SPKI là khóa mà bên xác thực có thể sử dụng để kiểm tra một thao tác mật mã được tạo bằng khóa riêng tương ứng. Tùy loại khóa và mục đích được chứng chỉ cho phép, thao tác đó có thể là:

- Xác minh chữ ký số của chủ thể.
- Xác minh bằng chứng sở hữu khóa riêng trong một giao thức xác thực.
- Tham gia vào cơ chế thiết lập khóa hoặc bảo vệ khóa theo giao thức được chỉ định.

Ví dụ, trong xác thực máy chủ, chứng chỉ có thể chứa khóa công khai gắn với tên máy chủ. Máy chủ cần chứng minh mình kiểm soát khóa riêng tương ứng trong phiên kết nối. Bên nhận dùng khóa công khai trong SPKI để kiểm tra bằng chứng do máy chủ tạo.

Điểm quan trọng là **có chứng chỉ không đồng nghĩa với việc đã chứng minh quyền kiểm soát khóa riêng**. Chứng chỉ có thể được sao chép và gửi cho bất kỳ ai vì nó không phải dữ liệu bí mật. Kẻ tấn công có thể lấy một bản sao chứng chỉ công khai; nếu không có khóa riêng, họ vẫn không thể tạo được bằng chứng hợp lệ trong một giao thức được thiết kế đúng.

## 4. Chữ ký của issuer bảo vệ phần nào?

Một chứng chỉ X.509 có cấu trúc ngoài gồm ba phần chính:

~~~text
Certificate
    |
    +-- tbsCertificate
    |
    +-- signatureAlgorithm
    |
    +-- signatureValue
~~~

- **tbsCertificate** là phần nội dung chứng chỉ được ký. Tên trường này viết tắt của “to be signed certificate”.
- **signatureAlgorithm** xác định thuật toán chữ ký được dùng ở lớp ngoài của chứng chỉ.
- **signatureValue** chứa giá trị chữ ký số do issuer tạo.

Phần `tbsCertificate` thường chứa version, serial number, signature algorithm được khai báo bên trong, issuer, validity, subject, subjectPublicKeyInfo và các extension. Vì SPKI nằm bên trong tbsCertificate, chữ ký issuer bảo vệ cả khóa công khai của chủ thể và các thuộc tính được ký cùng nó.

Ở dạng khái niệm, quy trình ký là:

~~~text
Issuer chuẩn bị tbsCertificate
             |
             v
Mã hóa theo DER
             |
             v
Tính chữ ký bằng khóa riêng của issuer
             |
             v
Tạo Certificate gồm:
  tbsCertificate
  signatureAlgorithm
  signatureValue
~~~

Trong X.509, dữ liệu được ký là biểu diễn DER của cấu trúc TBSCertificate. DER là quy tắc mã hóa phân biệt để cùng một cấu trúc ASN.1 có một biểu diễn byte chuẩn. Bên xác minh cần kiểm tra chữ ký trên đúng dữ liệu được mã hóa theo quy tắc này, không phải trên văn bản hiển thị hoặc một bản dựng lại tùy ý.

Nếu một trường được ký bị thay đổi, chẳng hạn subject, SPKI, thời hạn hoặc extension, dữ liệu DER tương ứng thay đổi và chữ ký ban đầu sẽ không còn xác minh được với khóa công khai issuer.

### Chữ ký không mã hóa chứng chỉ

Chữ ký issuer cung cấp khả năng kiểm tra tính toàn vẹn và nguồn phát hành trong chuỗi tin cậy. Nó không che giấu nội dung chứng chỉ. Người nhận có thể đọc subject, SPKI, issuer, thời hạn và các extension công khai mà không cần khóa bí mật.

Chữ ký cũng không tự khẳng định issuer là một tổ chức đáng tin. Bên nhận cần xác minh khóa công khai dùng kiểm tra chữ ký thuộc về issuer nào và issuer đó có nằm trong đường dẫn kết thúc ở trust anchor được chấp nhận hay không.

## 5. Issuer ký bằng khóa nào và bên nhận xác minh bằng khóa nào?

Issuer tạo chữ ký bằng **khóa riêng của issuer**. Bên nhận xác minh chữ ký bằng **khóa công khai tương ứng của issuer**, thường được lấy từ chứng chỉ issuer trong đường dẫn chứng chỉ.

~~~text
Khi phát hành:

Issuer
  khóa riêng của issuer
          |
          v
  Ký tbsCertificate
          |
          v
  signatureValue

Khi xác minh:

Bên nhận
  khóa công khai của issuer
          |
          v
  Kiểm tra chữ ký trên tbsCertificate
          |
          v
  Chữ ký hợp lệ hoặc không hợp lệ
~~~

Khóa riêng của chủ thể không tham gia vào việc issuer ký chứng chỉ. Khóa công khai của chủ thể nằm trong dữ liệu được issuer ký, nhưng việc ký chứng chỉ do issuer thực hiện bằng khóa riêng của chính issuer.

Điều này tạo ra một chuỗi hai lớp bằng chứng:

1. Chữ ký issuer xác nhận rằng issuer đã ký nội dung chứa danh tính và khóa công khai của chủ thể.
2. Một giao thức xác thực riêng chứng minh bên đang kết nối kiểm soát khóa riêng tương ứng với khóa công khai của chủ thể.

Nếu chỉ có lớp thứ nhất, bên nhận biết chứng chỉ đã được ký nhưng chưa biết người gửi có khóa riêng hay không. Nếu chỉ có lớp thứ hai mà không có liên kết danh tính đáng tin, bên nhận chỉ biết phía bên kia kiểm soát một khóa nào đó, chưa biết khóa đó thuộc về ai.

## 6. Thuật toán chữ ký và tính nhất quán của định danh

Trong cấu trúc chứng chỉ, thuật toán chữ ký được thể hiện trong trường signature bên trong tbsCertificate và trường signatureAlgorithm ở lớp Certificate bên ngoài. Các định danh này cần tuân theo quy tắc của chuẩn và chính sách xác minh.

Bên nhận cần kiểm tra:

- Thuật toán chữ ký có được hỗ trợ và cho phép không.
- Tham số thuật toán có hợp lệ và được diễn giải đúng không.
- Trường signature bên trong tbsCertificate và signatureAlgorithm bên ngoài có nhất quán theo yêu cầu của định dạng không.
- Chữ ký có xác minh thành công trên đúng dữ liệu TBSCertificate được mã hóa DER không.

Định danh thuật toán khóa trong SPKI và định danh thuật toán chữ ký issuer là hai thông tin khác nhau. Ví dụ, chủ thể có thể dùng một loại khóa để xác thực, trong khi issuer dùng một loại khóa khác để ký chứng chỉ. Không nên suy ra thuật toán ký chứng chỉ từ loại khóa của chủ thể.

### Lỗi thường gặp khi diễn giải thuật toán

| Nhầm lẫn | Vì sao sai | Cách kiểm tra |
|---|---|---|
| Cho rằng thuật toán SPKI cũng là thuật toán ký chứng chỉ | SPKI mô tả khóa của chủ thể; signatureAlgorithm mô tả cách issuer ký | Đọc và kiểm tra hai định danh riêng biệt |
| Bỏ qua tham số thuật toán | Một số thuật toán yêu cầu tham số cụ thể hoặc quy tắc vắng mặt | Kiểm tra theo định nghĩa thuật toán và chính sách |
| Chấp nhận thuật toán yếu vì chữ ký vẫn hợp lệ | Chữ ký có thể đúng về toán học nhưng không còn đáp ứng chính sách an toàn | Áp dụng danh sách thuật toán và tham số được phép |
| Xác minh trên nội dung đã được chuyển đổi tùy ý | Byte đầu vào không còn là dữ liệu TBSCertificate DER ban đầu | Dùng đúng cấu trúc được phân tích và biểu diễn chuẩn |

## 7. Vì sao chữ ký hợp lệ chưa đủ để tin chứng chỉ?

Giả sử chữ ký của một chứng chỉ xác minh thành công. Điều đó chứng minh chữ ký khớp với dữ liệu được ký khi dùng khóa công khai đã chọn. Nhưng bên nhận vẫn phải trả lời: khóa công khai đó có thực sự thuộc về một issuer được tin cậy không?

Quy trình tin cậy cần đánh giá toàn bộ đường dẫn:

1. Xác định issuer của chứng chỉ đang xét và tìm chứng chỉ issuer phù hợp.
2. Xác minh chữ ký chứng chỉ bằng khóa công khai của issuer.
3. Kiểm tra chứng chỉ issuer có được cấp bởi một CA cấp trên hợp lệ không.
4. Tiếp tục kiểm tra đến khi đường dẫn kết thúc ở trust anchor được cấu hình tin cậy.
5. Kiểm tra Basic Constraints, Key Usage và các giới hạn phát hành của CA trung gian.
6. Kiểm tra thời hạn, trạng thái thu hồi, thuật toán, danh tính và mục đích sử dụng của chứng chỉ cuối.

Trường Issuer hoặc Authority Key Identifier có thể giúp tìm chứng chỉ cấp trên phù hợp. Chúng là thông tin hỗ trợ xây dựng đường dẫn; bản thân chúng không tạo ra niềm tin và không thay thế xác minh chữ ký.

Một chứng chỉ tự ký có thể có chữ ký kiểm tra được bằng khóa công khai của chính nó. Điều đó chỉ cho thấy chữ ký tự nhất quán; nó không khiến chứng chỉ tự động trở thành trust anchor. Niềm tin phải đến từ một cấu hình hoặc quyết định độc lập của bên xác thực.

## 8. Tách xác minh chữ ký chứng chỉ và chứng minh sở hữu khóa riêng

Hai phép kiểm tra này thường xuất hiện gần nhau nhưng mục đích khác nhau:

| Phép kiểm tra | Dữ liệu được xác minh | Khóa dùng để kiểm tra | Điều được chứng minh |
|---|---|---|---|
| Xác minh chữ ký chứng chỉ | TBSCertificate đã mã hóa DER | Khóa công khai của issuer | Nội dung chứng chỉ đã được issuer ký và chưa bị thay đổi |
| Chứng minh sở hữu khóa của chủ thể | Thử thách hoặc dữ liệu gắn với phiên xác thực | Khóa công khai của chủ thể trong SPKI | Phía kết nối kiểm soát khóa riêng tương ứng |

Ví dụ trong một phiên TLS:

- Máy chủ gửi chứng chỉ để máy khách kiểm tra đường dẫn tin cậy, danh tính và các thuộc tính.
- Máy chủ dùng khóa riêng của chủ thể để tạo chữ ký trên dữ liệu bắt tay theo giao thức.
- Máy khách dùng khóa công khai của chủ thể trong SPKI để xác minh chữ ký bắt tay.

Chữ ký trên chứng chỉ do CA tạo trước đó; chữ ký trên dữ liệu bắt tay do máy chủ tạo trong phiên hiện tại. Không được nhầm hai chữ ký này, cũng không được dùng chữ ký CA thay cho bằng chứng sở hữu khóa riêng của máy chủ.

## 9. Tình huống minh họa: thay đổi khóa công khai trong chứng chỉ

Giả sử CA phát hành chứng chỉ cho một dịch vụ với SPKI chứa khóa công khai K1. CA ký dữ liệu TBSCertificate bằng khóa riêng của CA. Khi dịch vụ kết nối, nó chứng minh quyền kiểm soát khóa riêng tương ứng với K1.

Nếu một người thay K1 bằng K2 nhưng giữ nguyên chữ ký cũ:

1. Nội dung TBSCertificate thay đổi.
2. Biểu diễn DER của TBSCertificate thay đổi.
3. Chữ ký cũ không còn khớp với dữ liệu mới khi xác minh bằng khóa công khai của CA.
4. Bên xác thực từ chối chứng chỉ vì chữ ký không hợp lệ.

Nếu dịch vụ cần đổi khóa từ K1 sang K2, CA phải phát hành chứng chỉ mới có SPKI chứa K2 và ký lại phần TBSCertificate mới. Chủ thể cũng phải chứng minh quyền kiểm soát khóa riêng tương ứng với K2 khi thực hiện xác thực.

Tình huống này cho thấy chữ ký issuer bảo vệ mối liên kết giữa danh tính, khóa công khai và các thuộc tính được ký. Nó ngăn một bên trung gian âm thầm thay khóa công khai trong chứng chỉ mà vẫn giữ được chữ ký ban đầu.

## 10. Các lỗi thiết kế và vận hành cần tránh

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Nhầm khóa công khai của chủ thể với khóa công khai issuer | Xác minh sai chữ ký hoặc dùng sai khóa trong giao thức | Xác định rõ vai trò khóa trong từng chứng chỉ |
| Nghĩ SPKI chỉ chứa byte khóa | Diễn giải sai khóa hoặc thuật toán | Kiểm tra cả AlgorithmIdentifier, tham số và BIT STRING |
| Nghĩ chữ ký issuer chứng minh chủ thể đang giữ khóa riêng | Có thể chấp nhận người chỉ sao chép được chứng chỉ | Yêu cầu bằng chứng sở hữu khóa riêng trong giao thức |
| Nghĩ chữ ký hợp lệ đồng nghĩa chứng chỉ đáng tin | Có thể chấp nhận chữ ký từ CA không được tin cậy | Xây dựng và xác minh đường dẫn đến trust anchor |
| Bỏ qua phần dữ liệu TBSCertificate được ký | Có thể không phát hiện nội dung chứng chỉ bị thay đổi | Xác minh chữ ký trên đúng dữ liệu DER |
| Nhầm thuật toán SPKI với thuật toán chữ ký issuer | Áp dụng sai chính sách hoặc kiểm tra thuật toán | Đánh giá hai định danh độc lập |
| Chỉ kiểm tra chữ ký, bỏ qua SAN hoặc mục đích sử dụng | Chấp nhận chứng chỉ đúng chữ ký nhưng sai đối tượng hoặc vai trò | Kiểm tra danh tính và Key Usage/EKU |
| Tin chứng chỉ tự ký chỉ vì chữ ký xác minh được | Tự tạo điểm tin cậy không có căn cứ | Chỉ chấp nhận khi được cấu hình làm trust anchor qua kênh tin cậy |
| Bỏ qua thu hồi và thời hạn | Tiếp tục chấp nhận chứng chỉ không còn hợp lệ | Kiểm tra validity và trạng thái theo chính sách |

## 11. Checklist đọc khóa công khai và chữ ký issuer

Khi xem xét một chứng chỉ X.509, hãy lần lượt trả lời:

- [ ] Subject mô tả danh tính nào?
- [ ] SPKI chứa định danh thuật toán nào?
- [ ] Tham số thuật toán có hợp lệ theo quy tắc tương ứng không?
- [ ] BIT STRING chứa biểu diễn khóa công khai nào?
- [ ] Key Usage và Extended Key Usage cho phép những mục đích nào?
- [ ] Issuer của chứng chỉ là ai?
- [ ] Chữ ký được khai báo bằng thuật toán nào?
- [ ] signatureAlgorithm bên ngoài và định danh chữ ký trong TBSCertificate có nhất quán không?
- [ ] signatureValue có xác minh thành công trên TBSCertificate DER bằng khóa công khai issuer không?
- [ ] Chứng chỉ issuer và đường dẫn của nó có kết thúc ở trust anchor được tin cậy không?
- [ ] Danh tính, thời hạn, trạng thái thu hồi và các ràng buộc khác có đạt chính sách không?
- [ ] Bên đang sử dụng chứng chỉ có chứng minh được quyền kiểm soát khóa riêng của chủ thể trong phiên hiện tại không?

Khóa công khai trong SPKI cho biết khóa nào được liên kết với chủ thể; chữ ký issuer bảo vệ nội dung chứng chỉ chứa liên kết đó. Chỉ khi bên xác thực kiểm tra đúng chữ ký, tin cậy đúng issuer và xác minh chủ thể đang kiểm soát khóa riêng tương ứng, chứng chỉ mới cung cấp nền tảng xác thực có ý nghĩa.
