# Chuỗi chữ ký hợp lệ và quyết định tin cậy

Trong hạ tầng khóa công khai (Public Key Infrastructure, PKI), một chứng chỉ có chữ ký số hợp lệ chưa đủ để kết luận danh tính trong chứng chỉ đáng tin cậy. Chữ ký hợp lệ chỉ cho biết dữ liệu chứng chỉ đã được ký bởi khóa riêng tương ứng với khóa công khai dùng để kiểm tra chữ ký và chưa bị thay đổi theo cách làm sai chữ ký. Bên xác minh còn phải xác định khóa ký đó thuộc về ai, có được tin cậy cho mục đích đang xét hay không, và chứng chỉ có đáp ứng chính sách áp dụng hay không.

Để đưa ra quyết định, bên xác minh thường xây dựng và kiểm tra một đường dẫn chứng chỉ (certification path) từ chứng chỉ chủ thể đến một điểm tin cậy đã được cấu hình. Quá trình này kết hợp kiểm tra mật mã, cấu trúc chứng chỉ, thời hạn, mục đích sử dụng, danh tính, trạng thái thu hồi và chính sách của bên dựa vào chứng chỉ (relying party).

## 1. Phân biệt chữ ký hợp lệ với quyết định tin cậy

Chữ ký số trên chứng chỉ được tạo bởi khóa riêng của tổ chức hoặc chủ thể phát hành. Bên nhận dùng khóa công khai của bên phát hành để kiểm tra chữ ký. Nếu phép kiểm tra thành công, chữ ký phù hợp với dữ liệu đã ký và khóa công khai được sử dụng để xác minh.

Kết quả này không tự trả lời các câu hỏi sau:

- Khóa công khai dùng để kiểm tra có thực sự thuộc về một tổ chức phát hành đáng tin cậy không?
- Tổ chức phát hành có được phép cấp loại chứng chỉ này không?
- Chứng chỉ có còn hiệu lực tại thời điểm cần xác minh không?
- Chứng chỉ có được phép dùng cho vai trò đang yêu cầu không?
- Danh tính ghi trong chứng chỉ có đúng là danh tính mà bên xác minh muốn kết nối không?
- Chứng chỉ có bị thu hồi hoặc vi phạm chính sách tin cậy không?

Ví dụ, một người có thể tự tạo một cặp khóa, phát hành chứng chỉ cho tên `portal.example`, rồi ký chứng chỉ bằng khóa riêng của chính mình. Chữ ký trên chứng chỉ đó có thể kiểm tra thành công bằng khóa công khai tự tạo. Tuy nhiên, nếu bên truy cập không tin cậy khóa hoặc tổ chức phát hành này, chứng chỉ không tạo thành một danh tính được chấp nhận. Tính hợp lệ về mật mã và quyết định tin cậy là hai lớp đánh giá khác nhau.

## 2. Chuỗi chứng chỉ và đường dẫn chứng nhận

Một chứng chỉ đầu cuối (end-entity certificate), chẳng hạn chứng chỉ máy chủ hoặc người dùng, thường được phát hành bởi một CA trung gian (intermediate CA). Chứng chỉ CA trung gian lại được một CA cấp cao hơn ký, cho đến khi đường dẫn kết thúc tại một trust anchor được bên xác minh cấu hình tin cậy.

Một đường dẫn đơn giản có thể được hình dung như sau:

```text
Trust anchor: Root CA được cấu hình tin cậy
                 |
                 | ký chứng chỉ CA trung gian
                 v
Intermediate CA
                 |
                 | ký chứng chỉ chủ thể
                 v
End-entity certificate
                 |
                 | xác minh danh tính và mục đích sử dụng
                 v
Chấp nhận hoặc từ chối theo chính sách
```

Trong một đường dẫn điển hình:

1. Chứng chỉ đầu cuối chứa khóa công khai và thông tin nhận diện của chủ thể cần xác minh.
2. Chứng chỉ CA trung gian xác nhận khóa công khai của CA đã ký chứng chỉ đầu cuối.
3. Chứng chỉ CA cấp cao hơn có thể xác nhận CA trung gian tiếp theo.
4. Đường dẫn được kết thúc tại trust anchor mà bên xác minh đã tin cậy từ trước.

Đường dẫn không nhất thiết chứa chứng chỉ gốc tự ký. Trust anchor là dữ liệu tin cậy đầu vào của quá trình xác minh, thường được biểu diễn bằng chứng chỉ CA gốc hoặc thông tin khóa và danh tính tương ứng. Việc một chứng chỉ tự ký hợp lệ không tự biến nó thành trust anchor. Điểm tin cậy phải được thiết lập bằng một kênh quản trị hoặc quy trình phân phối tin cậy riêng.

Tên `Issuer` của một chứng chỉ thường được đối chiếu với tên `Subject` của chứng chỉ phát hành, nhưng việc hai tên khớp nhau không chứng minh chữ ký hợp lệ hoặc quan hệ phát hành đáng tin cậy. Bên xác minh còn phải kiểm tra chữ ký bằng khóa công khai thích hợp và các ràng buộc CA.

## 3. Xây dựng đường dẫn và xác minh đường dẫn

Hai công việc thường được thực hiện cùng nhau nhưng cần phân biệt:

- **Xây dựng đường dẫn (path building):** tìm các chứng chỉ phát hành có thể nối chứng chỉ đầu cuối với một trust anchor đã biết. Nguồn chứng chỉ có thể gồm các chứng chỉ được gửi kèm, kho chứng chỉ cục bộ hoặc nguồn phân phối được cho phép.
- **Xác minh đường dẫn (path validation):** kiểm tra đường dẫn đã chọn có tuân thủ các yêu cầu mật mã và chính sách chứng chỉ hay không.

Một hệ thống có thể tìm được nhiều đường dẫn ứng viên, chẳng hạn khi CA trung gian được ký chéo (cross-signing) bởi nhiều CA gốc. Một đường dẫn có thể kết thúc ở trust anchor được chấp nhận, trong khi đường dẫn khác kết thúc ở một gốc không được cấu hình tin cậy. Vì vậy, việc tìm thấy một chuỗi chứng chỉ liên kết được về mặt tên gọi không có nghĩa mọi đường dẫn đều được chấp nhận.

Nếu không tìm được chứng chỉ phát hành phù hợp, không thể hoàn tất đường dẫn đến trust anchor theo chính sách. Nếu tìm được đường dẫn nhưng một chứng chỉ vi phạm ràng buộc, đường dẫn đó vẫn không hợp lệ. Bên xác minh có thể thử một đường dẫn ứng viên khác nếu chính sách và dữ liệu cho phép.

## 4. Những điều kiện quan trọng khi xác minh đường dẫn

Quá trình xác minh không chỉ kiểm tra chữ ký của từng chứng chỉ. Các điều kiện phổ biến bao gồm:

### Chữ ký và quan hệ phát hành

- Chữ ký của từng chứng chỉ trong đường dẫn phải xác minh được bằng khóa công khai của bên phát hành tương ứng.
- Quan hệ `Issuer`/`Subject` phải phù hợp với đường dẫn được xây dựng.
- Chứng chỉ CA phát hành phải đáp ứng điều kiện CA, bao gồm `Basic Constraints` với `CA:TRUE` khi áp dụng.
- Nếu Key Usage được áp dụng cho chứng chỉ CA, khóa phải có `keyCertSign` để xác minh chữ ký chứng chỉ cấp dưới.

### Thời hạn và thời điểm đánh giá

Chứng chỉ có các mốc `Not Before` và `Not After`. Bên xác minh phải đánh giá hiệu lực tại thời điểm được quy định cho giao dịch hoặc chính sách. Chứng chỉ chưa đến thời điểm bắt đầu hoặc đã hết hạn không được chấp nhận cho thời điểm đó, dù chữ ký vẫn có thể kiểm tra thành công.

### Ràng buộc CA và đường dẫn

- `Basic Constraints` xác định chứng chỉ có thể đóng vai trò CA hay không.
- `pathLenConstraint` có thể giới hạn số lượng CA trung gian được phép xuất hiện bên dưới một CA trong đường dẫn.
- `Name Constraints` có thể giới hạn không gian tên mà CA được phép cấp chứng chỉ.
- Các ràng buộc chính sách chứng chỉ có thể giới hạn những chính sách được chấp nhận trong đường dẫn.

Các ràng buộc này giúp hạn chế phạm vi quyền của CA. Một chứng chỉ có chữ ký hợp lệ nhưng vi phạm giới hạn đường dẫn hoặc không gian tên vẫn phải bị từ chối.

### Mục đích sử dụng và danh tính chủ thể

Chứng chỉ đầu cuối phải phù hợp với mục đích đang yêu cầu. Bên xác minh có thể cần kiểm tra `Key Usage`, `Extended Key Usage`, tên máy chủ hoặc danh tính chủ thể, cùng các thuộc tính khác theo hồ sơ chứng chỉ. Ví dụ, chứng chỉ được cấp cho xác thực máy chủ cần khớp tên máy chủ đích và có mục đích sử dụng phù hợp. Một đường dẫn CA hợp lệ không thể bù cho việc tên máy chủ không khớp.

### Thu hồi và chính sách thuật toán

Chứng chỉ có thể bị thu hồi trước ngày hết hạn. Bên xác minh cần áp dụng chính sách kiểm tra trạng thái thu hồi, chẳng hạn dùng CRL hoặc OCSP nếu hệ thống hỗ trợ. Cách xử lý khi không thể lấy được thông tin thu hồi (fail-open hay fail-closed, hoặc trạng thái chưa xác định) phải được quy định rõ theo mức độ rủi ro.

Thuật toán chữ ký, hàm băm và độ dài khóa cũng phải đáp ứng chính sách an toàn hiện hành. Một chữ ký có thể hợp lệ về mặt toán học nhưng sử dụng thuật toán đã bị chính sách của bên xác minh loại bỏ.

## 5. Trust anchor: điểm bắt đầu của quyết định tin cậy

Trust anchor là một đầu vào tin cậy được bên xác minh cấu hình trước khi kiểm tra đường dẫn. Trong nhiều hệ thống, trust anchor là chứng chỉ CA gốc được cài đặt hoặc phân phối qua một quy trình quản trị đáng tin cậy. Nó có thể bao gồm tên và khóa công khai được chấp nhận làm điểm tin cậy.

Không nên đồng nhất trust anchor với chứng chỉ gốc tự ký:

- Một chứng chỉ gốc tự ký chỉ chứng minh chữ ký của nó có thể được kiểm tra bằng khóa công khai nằm trong chính chứng chỉ đó.
- Một trust anchor được tin cậy vì bên xác minh đã thiết lập sự tin cậy đối với nó qua cấu hình, quản trị hoặc kênh phân phối phù hợp.
- Chứng chỉ gốc có thể được dùng để biểu diễn trust anchor, nhưng niềm tin không phát sinh chỉ từ việc chứng chỉ tự ký.

Quản lý trust anchor là một quyết định bảo mật quan trọng. Thêm một CA gốc mới vào kho tin cậy có thể mở rộng tập chủ thể mà hệ thống chấp nhận. Xóa hoặc thay thế một trust anchor có thể làm gián đoạn các đường dẫn trước đây được chấp nhận. Vì vậy, thay đổi kho tin cậy cần có kiểm soát, rà soát nguồn gốc và kế hoạch triển khai.

## 6. Quyết định tin cậy phụ thuộc vào ngữ cảnh

Một đường dẫn chứng chỉ có thể hợp lệ theo một chính sách nhưng không được chấp nhận trong ngữ cảnh khác. Bên dựa vào chứng chỉ cần xác định rõ:

- Trust anchor nào được phép sử dụng cho hệ thống hoặc miền quản trị này?
- Chứng chỉ đang được kiểm tra cho mục đích gì: xác thực máy chủ, xác thực máy khách, ký mã hay một mục đích khác?
- Danh tính nào được mong đợi và cần so khớp với trường nào trong chứng chỉ?
- Thời điểm nào được dùng để đánh giá hiệu lực?
- Chính sách thu hồi, thuật toán, độ dài khóa và các ràng buộc CA nào đang áp dụng?
- Khi thiếu thông tin hoặc trạng thái chưa xác định, hệ thống phải xử lý thế nào?

Ví dụ, một chứng chỉ máy chủ có thể được ký bởi CA gốc tin cậy của tổ chức và có đường dẫn hợp lệ. Tuy nhiên, nếu chứng chỉ chỉ được cấp cho `api.internal.example` mà bên gọi kết nối tới `billing.internal.example`, danh tính không khớp và kết nối phải bị từ chối. Tương tự, một chứng chỉ ký mã có đường dẫn hợp lệ không vì thế được chấp nhận làm chứng chỉ xác thực máy chủ nếu mục đích sử dụng không phù hợp.

Quyết định tin cậy do đó không phải một thuộc tính tuyệt đối chỉ nằm trong chứng chỉ. Nó là kết quả của việc đánh giá chứng chỉ, đường dẫn, trust anchor, mục đích sử dụng và chính sách của bên xác minh tại một thời điểm cụ thể.

## 7. Ví dụ phân tích một chuỗi chứng chỉ

Giả sử một dịch vụ cần xác minh chứng chỉ máy chủ có tên `catalog.example`. Dịch vụ nhận được chứng chỉ đầu cuối cùng hai chứng chỉ CA trung gian. Kho tin cậy của dịch vụ chứa CA gốc `Example Root CA`.

| Thành phần | Nội dung giả định | Điều cần kiểm tra |
| --- | --- | --- |
| Chứng chỉ đầu cuối | Subject/SAN chứa `catalog.example`; EKU có `serverAuth` | Chữ ký, tên máy chủ, thời hạn, KU/EKU, trạng thái thu hồi và bằng chứng kiểm soát khóa riêng trong giao thức |
| CA trung gian 1 | Phát hành chứng chỉ đầu cuối | Chữ ký bằng khóa CA; `CA:TRUE`; `keyCertSign`; thời hạn và các ràng buộc |
| CA trung gian 2 | Phát hành chứng chỉ cho CA trung gian 1 | Chữ ký, điều kiện CA, giới hạn đường dẫn và không gian tên |
| Trust anchor | `Example Root CA` đã được cấu hình tin cậy | Nguồn gốc cấu hình, khóa công khai và chính sách tin cậy áp dụng |

Nếu tất cả chữ ký đều hợp lệ, các chứng chỉ còn hiệu lực, ràng buộc CA phù hợp, trạng thái thu hồi đạt chính sách, tên `catalog.example` khớp và mục đích `serverAuth` được chấp nhận, hệ thống có thể chấp nhận chứng chỉ cho phiên xác thực máy chủ.

Thay đổi một điều kiện có thể làm quyết định thay đổi:

- Nếu CA gốc không có trong kho tin cậy, đường dẫn không kết thúc tại trust anchor được chấp nhận.
- Nếu một CA trung gian không có `CA:TRUE` hoặc không được phép ký chứng chỉ cấp dưới theo KU, đường dẫn không đáp ứng điều kiện phát hành.
- Nếu chứng chỉ đầu cuối đã hết hạn hoặc bị thu hồi theo chính sách, không chấp nhận chứng chỉ.
- Nếu SAN không chứa tên máy chủ được yêu cầu, không chấp nhận danh tính máy chủ đó.
- Nếu EKU không phù hợp với xác thực máy chủ, không dùng chứng chỉ cho mục đích này.

## 8. Quy trình ra quyết định tin cậy

Một quy trình tổng quát có thể được tổ chức theo các bước sau:

1. **Xác định yêu cầu:** thu thập chứng chỉ cần kiểm tra, danh tính mong đợi, mục đích sử dụng và thời điểm đánh giá.
2. **Xây dựng đường dẫn:** tìm các chứng chỉ phát hành và nối đường dẫn tới trust anchor được cấu hình.
3. **Kiểm tra chữ ký:** xác minh chữ ký trên từng chứng chỉ theo khóa công khai của bên phát hành tương ứng.
4. **Kiểm tra ràng buộc:** đánh giá Basic Constraints, Key Usage, path length, Name Constraints, chính sách chứng chỉ và phần mở rộng critical.
5. **Kiểm tra hiệu lực:** xác minh thời hạn, trạng thái thu hồi và thuật toán theo chính sách.
6. **Kiểm tra chứng chỉ đầu cuối:** xác minh danh tính, mục đích sử dụng và các điều kiện riêng của giao thức hoặc nghiệp vụ.
7. **Đưa ra quyết định:** chỉ chấp nhận khi toàn bộ điều kiện bắt buộc đều đạt; nếu không, từ chối hoặc trả về trạng thái chưa xác định theo chính sách đã định.
8. **Ghi nhận kết quả:** lưu lý do chấp nhận hoặc từ chối đủ để kiểm toán, đồng thời tránh ghi thông tin bí mật.

Trong thực tế, các thư viện và dịch vụ xác minh có thể kết hợp xây dựng đường dẫn và xác minh trong cùng một thao tác. Dù cách triển khai ra sao, hệ thống vẫn cần cấu hình trust anchor, mục đích sử dụng và chính sách rõ ràng.

## 9. Các lỗi thường gặp

| Cách hiểu hoặc xử lý sai | Vì sao sai |
| --- | --- |
| Chữ ký chứng chỉ hợp lệ nghĩa là chứng chỉ đáng tin cậy | Khóa dùng xác minh chữ ký có thể không thuộc trust anchor được chấp nhận. |
| Chứng chỉ gốc tự ký luôn đáng tin | Tự ký không chứng minh nguồn gốc tin cậy; trust anchor phải được thiết lập riêng. |
| Chỉ cần kiểm tra chứng chỉ đầu cuối | Chứng chỉ CA trung gian và toàn bộ đường dẫn cũng cần đáp ứng ràng buộc. |
| Tên Issuer khớp Subject là đủ | Cần kiểm tra chữ ký, điều kiện CA và đường dẫn đến trust anchor. |
| Đường dẫn hợp lệ có nghĩa chứng chỉ dùng được cho mọi mục đích | Mục đích sử dụng, danh tính và chính sách của bên dựa vào chứng chỉ vẫn phải được kiểm tra. |
| Chứng chỉ chưa hết hạn thì không thể bị từ chối | Chứng chỉ có thể bị thu hồi hoặc vi phạm ràng buộc, thuật toán và chính sách. |
| Không lấy được thông tin thu hồi thì cứ coi chứng chỉ hợp lệ | Hệ thống phải áp dụng chính sách rõ ràng cho trạng thái không xác định; không được ngầm bỏ qua rủi ro. |
| Chỉ có một đường dẫn chứng chỉ duy nhất | Cross-signing và nhiều CA có thể tạo ra các đường dẫn ứng viên khác nhau với kết quả tin cậy khác nhau. |

## 10. Trường hợp kiểm thử nên có

| Trường hợp | Kết quả cần xác nhận |
| --- | --- |
| Chữ ký hợp lệ và đường dẫn kết thúc ở trust anchor được cấu hình | Có thể tiếp tục đánh giá các điều kiện khác |
| Chữ ký hợp lệ nhưng CA gốc không được tin cậy | Từ chối theo chính sách tin cậy |
| Chứng chỉ phát hành bị sai chữ ký | Từ chối đường dẫn |
| CA trung gian không đáp ứng Basic Constraints hoặc Key Usage | Từ chối đường dẫn |
| Vượt `pathLenConstraint` hoặc vi phạm Name Constraints | Từ chối đường dẫn |
| Chứng chỉ hết hạn hoặc chưa có hiệu lực tại thời điểm đánh giá | Từ chối |
| Chứng chỉ bị thu hồi | Xử lý theo chính sách thu hồi; thông thường từ chối |
| Không lấy được trạng thái thu hồi | Trả về hoặc xử lý trạng thái chưa xác định theo chính sách, không tự coi là hợp lệ |
| Tên máy chủ không khớp SAN | Từ chối xác thực danh tính máy chủ |
| EKU hoặc KU không phù hợp mục đích | Từ chối sử dụng chứng chỉ cho mục đích đó |
| Chứng chỉ có nhiều đường dẫn ứng viên | Chỉ chấp nhận đường dẫn đáp ứng trust anchor và toàn bộ chính sách |
| Thuật toán chữ ký không còn được chính sách cho phép | Từ chối dù chữ ký có thể xác minh về mặt toán học |

Kiểm thử nên thay đổi từng điều kiện một để xác định lý do quyết định thay đổi. Cũng nên kiểm thử cả đường dẫn hợp lệ và các đường dẫn gần đúng nhưng vi phạm một ràng buộc, chẳng hạn cùng chữ ký nhưng khác trust anchor, cùng CA nhưng khác mục đích sử dụng, hoặc cùng danh tính nhưng khác thời hạn.

## Ghi nhớ

- Chữ ký hợp lệ chỉ xác nhận chữ ký kiểm tra được bằng khóa công khai tương ứng; nó không tự tạo ra niềm tin.
- Đường dẫn chứng chỉ nối chứng chỉ đầu cuối với trust anchor được bên xác minh cấu hình tin cậy.
- Trust anchor được thiết lập qua quản trị hoặc kênh phân phối tin cậy; chứng chỉ tự ký không tự trở thành điểm tin cậy.
- Xác minh đường dẫn phải kiểm tra chữ ký, điều kiện CA, thời hạn, ràng buộc, mục đích sử dụng, danh tính, thu hồi và chính sách thuật toán.
- Quyết định tin cậy phụ thuộc vào trust anchor, mục đích và chính sách của bên dựa vào chứng chỉ.
