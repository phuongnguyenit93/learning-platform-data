# Thực thi ràng buộc CA, độ dài đường dẫn, tên và phần mở rộng critical

Xác minh một chứng chỉ X.509 không chỉ là kiểm tra chữ ký của CA và thời hạn. Bên xác minh còn phải kiểm tra xem mỗi CA trong đường dẫn có được phép phát hành chứng chỉ hay không, đường dẫn có vượt quá độ dài cho phép không, danh tính trong các chứng chỉ có nằm trong phạm vi tên được phép không và mọi phần mở rộng được đánh dấu **critical** đã được xử lý đúng hay chưa.

Các kiểm tra này ngăn một CA cấp chứng chỉ vượt quá thẩm quyền, ngăn chứng chỉ đi qua quá nhiều cấp CA, giới hạn danh tính được phép xuất hiện bên dưới một CA và bảo đảm bên xác minh không bỏ qua một quy tắc mà chứng chỉ yêu cầu phải hiểu. Một chứng chỉ có chữ ký hợp lệ vẫn có thể bị từ chối nếu vi phạm bất kỳ ràng buộc nào trong đường dẫn.

Bài học trình bày các quy tắc ở mức bảo mật hệ thống nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích vai trò của Basic Constraints và Key Usage khi xác định chứng chỉ CA.
- Tính và diễn giải pathLenConstraint trong một đường dẫn chứng nhận.
- Mô tả cách Name Constraints giới hạn tên trong các chứng chỉ cấp dưới.
- Phân biệt phần mở rộng critical và non-critical, đồng thời nêu cách xử lý phần mở rộng critical không được hỗ trợ.
- Phân tích các nguyên nhân khiến một đường dẫn bị từ chối dù chữ ký và thời hạn của chứng chỉ đều hợp lệ.

## 1. Ràng buộc được kiểm tra trong đường dẫn chứng nhận

Một đường dẫn chứng nhận (certification path) thường liên kết chứng chỉ của chủ thể cần xác minh với một điểm tin cậy (trust anchor). Trong đường dẫn có thể có một hoặc nhiều CA trung gian. Bên xác minh phải kiểm tra chữ ký, quan hệ issuer/subject, thời hạn, mục đích sử dụng và các ràng buộc được truyền từ CA cấp trên xuống.

Có thể hình dung đường dẫn theo thứ tự từ điểm tin cậy tới chứng chỉ đích:

~~~text
Điểm tin cậy
    |
    v
CA trung gian cấp trên
    |
    v
CA trung gian cấp dưới
    |
    v
Chứng chỉ đích (ví dụ: máy chủ hoặc thiết bị)
~~~

Đường dẫn có thể chứa ít hoặc nhiều CA trung gian. Mỗi CA chỉ được phép phát hành chứng chỉ trong phạm vi được trao. Bên xác minh cần kiểm tra ít nhất các nhóm điều kiện sau:

- Chứng chỉ CA có được đánh dấu là CA và được phép ký chứng chỉ không?
- Số lượng CA trung gian bên dưới có nằm trong giới hạn pathLenConstraint không?
- Tên trong chứng chỉ cấp dưới có đáp ứng Name Constraints của các CA phía trên không?
- Các phần mở rộng critical có được bên xác minh nhận biết và thực thi không?

**Xây dựng đường dẫn** (path building) là tìm một chuỗi chứng chỉ có thể nối từ chứng chỉ đích tới điểm tin cậy. **Xác minh đường dẫn** (path validation) là kiểm tra chuỗi đó có đáp ứng các quy tắc mật mã và chính sách hay không. Tìm được một chuỗi có chữ ký nối tiếp nhau chưa có nghĩa chuỗi đó hợp lệ.

Điểm tin cậy có thể được cấu hình dưới dạng chứng chỉ gốc hoặc thông tin tin cậy được quản lý riêng. Cách xử lý điểm tin cậy phụ thuộc mô hình xác minh và chính sách của hệ thống; không nên mặc định mọi chứng chỉ được trình trong đường dẫn đều có cùng vai trò.

## 2. Basic Constraints: chứng chỉ có được phép làm CA?

Phần mở rộng Basic Constraints cho biết chứng chỉ có đại diện cho một CA hay không. Trường quan trọng là cA:

- cA = TRUE: chứng chỉ đại diện cho CA và có thể được xem xét để ký chứng chỉ cấp dưới, nếu các điều kiện khác cũng đáp ứng.
- cA = FALSE hoặc không có giá trị CA theo quy tắc áp dụng: chứng chỉ không được dùng như một CA để phát hành chứng chỉ cấp dưới.

Trong chứng chỉ CA theo hồ sơ X.509 phổ biến, Basic Constraints phải được đánh dấu critical khi cA = TRUE. Điều này yêu cầu bên xác minh phải hiểu và áp dụng ràng buộc CA. Nếu một bên xác minh không xử lý được phần mở rộng critical này, nó không được tiếp tục chấp nhận đường dẫn như thể ràng buộc không tồn tại.

### Kết hợp với Key Usage

Key Usage xác định những hoạt động mật mã được phép thực hiện bằng khóa công khai trong chứng chỉ. Nếu chứng chỉ CA có phần mở rộng Key Usage, bit keyCertSign phải được bật để khóa đó được dùng xác minh chữ ký trên chứng chỉ cấp dưới theo vai trò CA. Bit cRLSign liên quan đến việc ký danh sách thu hồi chứng chỉ.

Basic Constraints và Key Usage trả lời hai câu hỏi khác nhau:

| Phần mở rộng | Câu hỏi |
|---|---|
| Basic Constraints | Chủ thể có được chỉ định là CA không? |
| Key Usage | Khóa có được phép dùng cho hoạt động ký chứng chỉ không? |

Ví dụ, một chứng chỉ có cA = TRUE nhưng Key Usage hiện diện và không bật keyCertSign không đáp ứng điều kiện để dùng khóa đó ký chứng chỉ cấp dưới. Ngược lại, chỉ bật keyCertSign không biến một chứng chỉ có cA = FALSE thành chứng chỉ CA hợp lệ.

Không nên suy ra quyền CA chỉ từ tên chủ thể, tổ chức phát hành hoặc việc chữ ký chứng chỉ hợp lệ. Các ràng buộc trong chứng chỉ và chính sách xác minh mới quyết định vai trò được chấp nhận.

## 3. pathLenConstraint: giới hạn số CA trung gian

Basic Constraints có thể chứa trường pathLenConstraint. Trường này giới hạn số lượng chứng chỉ CA trung gian không phải self-issued được phép xuất hiện bên dưới CA đang xét trong một đường dẫn hợp lệ tới chứng chỉ đích.

Một số điểm cần nhớ:

- pathLenConstraint chỉ có ý nghĩa khi cA = TRUE.
- Giá trị là số nguyên không âm.
- Chứng chỉ đích dạng end-entity không được tính là CA trung gian.
- Các CA trung gian self-issued được xử lý theo ngoại lệ của quy tắc đường dẫn và không được tính vào giới hạn này.
- Mỗi CA có ràng buộc riêng; đường dẫn phải đáp ứng tất cả giới hạn áp dụng.

**Self-issued** có nghĩa tên issuer và subject của chứng chỉ giống nhau. Khái niệm này không đồng nghĩa với **self-signed**: self-signed nói về chữ ký được tạo bằng khóa tương ứng với khóa công khai trong chính chứng chỉ. Một chứng chỉ có thể self-issued mà không self-signed, chẳng hạn trong một số quy trình chuyển đổi khóa hoặc gia hạn CA.

### Ví dụ về cách đếm

Giả sử đường dẫn có một CA trung gian cấp trên, một CA trung gian cấp dưới và một chứng chỉ máy chủ:

~~~text
CA cấp trên (pathLenConstraint = 1)
       |
       v
CA cấp dưới
       |
       v
Chứng chỉ máy chủ
~~~

Từ CA cấp trên tới chứng chỉ máy chủ có một CA trung gian không phải self-issued nằm bên dưới. Giới hạn bằng 1 cho phép đường dẫn này.

Nếu thêm một CA trung gian khác:

~~~text
CA cấp trên (pathLenConstraint = 1)
       |
       v
CA trung gian A
       |
       v
CA trung gian B
       |
       v
Chứng chỉ máy chủ
~~~

Đường dẫn có hai CA trung gian không phải self-issued bên dưới CA cấp trên. Nó vượt quá giới hạn bằng 1 và phải bị từ chối theo ràng buộc đó.

| pathLenConstraint của CA đang xét | Số CA trung gian không phải self-issued bên dưới | Kết quả |
|---:|---:|---|
| 0 | 0 | Đạt giới hạn |
| 0 | 1 | Vượt giới hạn |
| 1 | 1 | Đạt giới hạn |
| 1 | 2 | Vượt giới hạn |
| 2 | 2 | Đạt giới hạn |

Không cộng chứng chỉ end-entity vào số CA trung gian. Nếu đường dẫn có chứng chỉ máy chủ ngay dưới CA, số CA trung gian bên dưới là 0.

### Vì sao cần giới hạn độ dài?

pathLenConstraint giúp tổ chức kiểm soát cấu trúc phân cấp CA. Ví dụ, một CA trung gian được giao quyền cấp chứng chỉ máy chủ có thể không được phép tạo thêm các CA trung gian mới. Đặt giới hạn bằng 0 giúp thể hiện ràng buộc đó trong đường dẫn.

Giới hạn độ dài không thay thế việc kiểm tra danh tính, mục đích sử dụng hoặc Name Constraints. Một đường dẫn có số CA trung gian nằm trong giới hạn vẫn có thể bị từ chối vì CA cấp dưới không được phép cấp tên hoặc mục đích đang yêu cầu.

## 4. Name Constraints: giới hạn danh tính được cấp bên dưới

Name Constraints là phần mở rộng cho phép CA giới hạn các tên xuất hiện trong chứng chỉ cấp dưới. Nó thường được dùng để ràng buộc một CA trung gian chỉ được phát hành chứng chỉ cho một miền tên hoặc một phạm vi danh tính nhất định.

Phần mở rộng có hai nhóm:

- **permittedSubtrees:** các phạm vi tên được phép. Tên trong chứng chỉ cấp dưới phải khớp ít nhất một phạm vi được phép tương ứng với loại tên đó.
- **excludedSubtrees:** các phạm vi tên bị loại trừ. Tên khớp với bất kỳ phạm vi bị loại trừ nào đều không được chấp nhận.

Name Constraints được đặt trong chứng chỉ CA và theo RFC 5280 phải được đánh dấu critical. Bên xác minh phải xử lý ràng buộc này khi đánh giá các chứng chỉ nằm bên dưới CA trong đường dẫn.

### Ví dụ giới hạn tên DNS

Giả sử CA trung gian được phép cấp chứng chỉ cho một vùng tên của tổ chức. Chính sách có thể cho phép tên thuộc phạm vi corp.example và loại trừ một vùng nhạy cảm như admin.corp.example.

| Tên trong chứng chỉ đích | Kết quả theo ví dụ chính sách |
|---|---|
| portal.corp.example | Có thể được phép nếu khớp permittedSubtrees và không bị loại trừ |
| service.corp.example | Có thể được phép nếu đáp ứng các kiểm tra khác |
| admin.corp.example | Bị từ chối do thuộc excludedSubtrees |
| portal.other.example | Bị từ chối do nằm ngoài phạm vi được phép |

Đây là ví dụ khái niệm. Quy tắc khớp chính xác phụ thuộc loại GeneralName và cách biểu diễn subtree trong chứng chỉ. Không nên dùng so sánh chuỗi hậu tố đơn giản thay cho quy tắc tên của X.509.

### Các dạng tên có thể bị ràng buộc

Name Constraints có thể áp dụng cho nhiều dạng GeneralName, chẳng hạn:

- dNSName: tên DNS.
- rfc822Name: địa chỉ thư điện tử hoặc phạm vi tên miền thư điện tử.
- uniformResourceIdentifier: URI, với quy tắc ràng buộc dựa trên thành phần host theo dạng tên được định nghĩa.
- iPAddress: địa chỉ IP và mặt nạ mạng trong biểu diễn ràng buộc.
- directoryName: tên phân biệt theo cấu trúc thư mục.
- Một số dạng tên khác được định nghĩa trong X.509.

Bên xác minh cần xử lý đúng dạng tên tương ứng. Ví dụ, ràng buộc DNS không thể thay thế ràng buộc địa chỉ IP; tên máy chủ trong URI cũng cần được diễn giải theo quy tắc URI thay vì coi toàn bộ URI là một chuỗi tên DNS.

### Cách kết hợp các ràng buộc từ nhiều CA

Các ràng buộc từ nhiều CA trong đường dẫn được áp dụng tích lũy:

- Tên phải thỏa mãn tất cả các giới hạn permittedSubtrees có liên quan trên đường dẫn.
- Tên không được khớp bất kỳ excludedSubtrees nào áp dụng.
- Nếu một CA phía trên giới hạn miền tên, CA phía dưới không thể mở rộng quyền đó bằng cách tự khai báo một phạm vi rộng hơn.

Có thể hình dung permittedSubtrees từ nhiều CA tạo thành phần giao của các phạm vi được cho phép. ExcludedSubtrees tạo thành tập các tên phải loại bỏ khỏi kết quả.

### Ngoại lệ self-issued khi chuyển đổi CA

Trong xử lý Name Constraints theo RFC 5280, chứng chỉ self-issued trung gian thường được miễn áp dụng ràng buộc tên như một chứng chỉ cấp dưới thông thường, ngoại trừ chứng chỉ đích cuối cùng trong đường dẫn. Quy tắc này hỗ trợ một số tình huống chuyển đổi hoặc gia hạn CA mà tên CA giữ nguyên nhưng khóa thay đổi.

Ngoại lệ này không có nghĩa mọi chứng chỉ self-issued đều được bỏ qua. Bên xác minh vẫn phải xử lý chữ ký, Basic Constraints, path length và các điều kiện khác theo quy tắc áp dụng. Chứng chỉ đích cuối cùng vẫn phải đáp ứng Name Constraints có hiệu lực.

## 5. Phần mở rộng critical và non-critical

Mỗi extension trong chứng chỉ X.509 có một cờ critical. Cờ này cho bên xác minh biết liệu phần mở rộng có chứa quy tắc bắt buộc phải hiểu để chấp nhận chứng chỉ hay không.

- **Critical:** nếu bên xác minh không nhận biết hoặc không thể xử lý đúng phần mở rộng, chứng chỉ phải bị từ chối.
- **Non-critical:** bên xác minh có thể bỏ qua phần mở rộng không nhận biết trong quá trình xác minh đường dẫn chung, trừ khi chính sách ứng dụng yêu cầu xử lý nó.

Critical không có nghĩa nội dung phần mở rộng luôn là "quan trọng hơn" về mặt nghiệp vụ. Nó là chỉ thị xử lý: không được âm thầm bỏ qua semantics mà tổ chức phát hành yêu cầu bên xác minh phải thực thi.

### Ví dụ các phần mở rộng liên quan

| Phần mở rộng | Vai trò | Quy tắc critical thường gặp |
|---|---|---|
| Basic Constraints | Xác định chứng chỉ CA và giới hạn path length | Phải critical khi cA = TRUE |
| Name Constraints | Giới hạn tên trong chứng chỉ cấp dưới | Phải critical |
| Key Usage | Giới hạn hoạt động được phép của khóa | Có thể critical hoặc non-critical; vẫn phải xử lý khi hiện diện |
| Extended Key Usage | Giới hạn mục đích ứng dụng của khóa | Có thể critical hoặc non-critical; vẫn phải xử lý khi hiện diện |
| Certificate Policies | Nêu chính sách chứng chỉ áp dụng | Criticality phụ thuộc hồ sơ và chính sách; nếu critical phải được xử lý |
| Policy Constraints | Điều khiển việc xử lý chính sách chứng chỉ | Phải critical theo hồ sơ RFC 5280 |
| Subject Alternative Name | Chứa tên thay thế của chủ thể | Phải critical nếu Subject rỗng theo quy tắc X.509 áp dụng |

Bảng trên nêu các trường hợp thường gặp, không thay thế việc kiểm tra hồ sơ chuẩn và chính sách của hệ thống. Một extension được đánh dấu non-critical vẫn có thể là điều kiện bắt buộc ở cấp ứng dụng hoặc nghiệp vụ.

### Không nhận biết critical extension

Giả sử chứng chỉ chứa một extension được đánh dấu critical mà bên xác minh không hiểu:

1. Bên xác minh đọc danh sách extension.
2. Bên xác minh không có bộ xử lý phù hợp cho extension critical đó.
3. Bên xác minh không thể bảo đảm các ràng buộc mà extension biểu đạt đã được áp dụng.
4. Chứng chỉ hoặc đường dẫn phải bị từ chối.

Không được bỏ qua extension chỉ vì chữ ký của chứng chỉ hợp lệ hoặc vì phần còn lại của đường dẫn trông đúng. Nếu bỏ qua, bên xác minh có thể chấp nhận một CA hoặc chủ thể vượt quá phạm vi mà tổ chức phát hành đã cho phép.

### Critical nhưng xử lý sai cũng phải từ chối

Nhận biết tên extension là chưa đủ. Bên xác minh phải xử lý nội dung đúng chuẩn và kiểm tra kết quả. Ví dụ, nếu Name Constraints được nhận biết nhưng tên trong chứng chỉ đích nằm trong vùng bị loại trừ, đường dẫn vẫn phải bị từ chối.

Tương tự, nếu Basic Constraints cho biết chứng chỉ không phải CA nhưng đường dẫn lại dùng chứng chỉ đó làm CA trung gian, đường dẫn không hợp lệ. Việc parser đọc được extension không đồng nghĩa ràng buộc đã được đáp ứng.

## 6. Cách các ràng buộc phối hợp trong một lần xác minh

Hãy xét một đường dẫn gồm điểm tin cậy, CA trung gian và chứng chỉ máy chủ. CA trung gian có:

- cA = TRUE.
- pathLenConstraint = 0.
- Name Constraints chỉ cho phép tên dưới corp.example.
- Một số extension critical cần bên xác minh xử lý.

Để chấp nhận chứng chỉ máy chủ, bên xác minh cần kiểm tra:

1. Chữ ký và đường dẫn tới điểm tin cậy có hợp lệ không?
2. Chứng chỉ trung gian có được xác định là CA không?
3. Nếu Key Usage hiện diện, keyCertSign có được bật không?
4. Có CA trung gian không phải self-issued nào khác nằm bên dưới CA này không? Nếu có, pathLenConstraint bằng 0 bị vi phạm.
5. Tên trong chứng chỉ máy chủ có nằm trong permittedSubtrees và không nằm trong excludedSubtrees không?
6. Tất cả extension critical có được nhận biết và xử lý không?
7. Các kiểm tra còn lại như thời hạn, danh tính, mục đích sử dụng và trạng thái thu hồi có đạt không?

Một chứng chỉ máy chủ có tên hợp lệ vẫn bị từ chối nếu đường dẫn có thêm CA trung gian vượt quá pathLenConstraint. Một đường dẫn có đúng độ dài vẫn bị từ chối nếu tên máy chủ nằm ngoài Name Constraints. Một đường dẫn thỏa hai điều kiện đó vẫn bị từ chối nếu bên xác minh không xử lý được một extension critical.

Các ràng buộc không thay thế nhau; chúng được áp dụng đồng thời.

## 7. Ví dụ phân tích các đường dẫn

### Trường hợp A: CA cấp dưới không được đánh dấu là CA

Một chứng chỉ trung gian có chữ ký hợp lệ nhưng Basic Constraints chỉ ra cA = FALSE. Chứng chỉ đó được dùng để ký chứng chỉ máy chủ.

**Kết quả:** đường dẫn bị từ chối. Chữ ký hợp lệ không trao quyền CA cho chứng chỉ. Chứng chỉ trung gian không đáp ứng ràng buộc Basic Constraints cho vai trò đang được sử dụng.

### Trường hợp B: vượt pathLenConstraint

CA cấp trên đặt pathLenConstraint bằng 0. Đường dẫn được xây dựng qua một CA trung gian không phải self-issued khác trước khi tới chứng chỉ máy chủ.

**Kết quả:** đường dẫn bị từ chối vì có một CA trung gian bên dưới trong khi giới hạn cho phép là 0.

### Trường hợp C: tên nằm ngoài phạm vi

CA trung gian chỉ được cấp chứng chỉ cho một miền tên được phép. Chứng chỉ máy chủ yêu cầu xác minh một tên thuộc miền khác.

**Kết quả:** đường dẫn bị từ chối vì tên không thỏa Name Constraints, dù chứng chỉ máy chủ được CA đó ký đúng.

### Trường hợp D: extension critical không được hỗ trợ

Chứng chỉ có một extension critical mà bên xác minh không thể diễn giải.

**Kết quả:** chứng chỉ bị từ chối. Bên xác minh không được tiếp tục bằng cách bỏ qua extension.

### Trường hợp E: Key Usage không cho phép ký chứng chỉ

Chứng chỉ CA có cA = TRUE, nhưng Key Usage hiện diện và không bật keyCertSign.

**Kết quả:** không thể sử dụng khóa đó để xác minh chữ ký trên chứng chỉ cấp dưới theo vai trò CA. Đường dẫn không đáp ứng ràng buộc sử dụng khóa.

## 8. Quy trình kiểm tra và chẩn đoán

Khi một đường dẫn bị từ chối, nên xác định điều kiện cụ thể thất bại thay vì chỉ ghi nhận "chứng chỉ không hợp lệ".

1. Xác định chứng chỉ đích và đường dẫn mà bên xác minh đã xây dựng.
2. Xác định CA trung gian nào trong đường dẫn và vai trò của từng chứng chỉ.
3. Kiểm tra Basic Constraints của từng CA: cA và pathLenConstraint nếu có.
4. Kiểm tra Key Usage của CA, đặc biệt keyCertSign khi extension hiện diện.
5. Đếm CA trung gian không phải self-issued bên dưới từng CA có pathLenConstraint.
6. Thu thập tên trong Subject và Subject Alternative Name của chứng chỉ cấp dưới.
7. Áp dụng Name Constraints từ từng CA phía trên cho đúng dạng GeneralName.
8. Liệt kê extension critical trong các chứng chỉ và xác nhận bộ xác minh xử lý được từng extension.
9. Kiểm tra thêm thời hạn, chữ ký, tên đích, chính sách, mục đích sử dụng và trạng thái thu hồi.
10. Ghi nhận chứng chỉ và ràng buộc gây lỗi để CA hoặc chủ sở hữu chứng chỉ có thể sửa đúng nguyên nhân.

Không nên giải quyết lỗi bằng cách tắt toàn bộ xác minh chứng chỉ hoặc bỏ qua extension critical. Nếu cấu hình CA sai, cần phát hành lại chứng chỉ hoặc sửa cấu trúc phân cấp theo quy trình được kiểm soát.

## 9. Những lỗi thường gặp

- **Chỉ kiểm tra chữ ký:** chữ ký CA hợp lệ không chứng minh CA có quyền phát hành loại chứng chỉ hoặc tên đang yêu cầu.
- **Nhầm cA = TRUE với quyền không giới hạn:** CA vẫn chịu Key Usage, pathLenConstraint, Name Constraints và chính sách khác.
- **Đếm chứng chỉ đích vào pathLenConstraint:** pathLenConstraint giới hạn CA trung gian, không tính chứng chỉ end-entity.
- **Đếm self-issued CA như CA trung gian thông thường:** cần áp dụng ngoại lệ self-issued theo quy tắc đường dẫn.
- **Cho rằng pathLenConstraint bằng 0 cấm mọi chứng chỉ cấp dưới:** nó cấm CA trung gian không phải self-issued nằm bên dưới, nhưng vẫn có thể cho phép chứng chỉ end-entity trực tiếp.
- **Chỉ kiểm tra tên Subject:** các tên thay thế trong Subject Alternative Name cũng cần được xem xét theo Name Constraints và quy tắc xác minh tên.
- **Dùng phép so sánh chuỗi đơn giản cho tên DNS hoặc URI:** mỗi dạng GeneralName có quy tắc khớp riêng.
- **Bỏ qua extension critical không nhận biết:** điều này có thể bỏ qua ràng buộc mà bên phát hành yêu cầu thực thi.
- **Cho rằng non-critical nghĩa là không cần xử lý:** extension non-critical vẫn có thể ảnh hưởng tới chính sách ứng dụng và mục đích sử dụng.
- **Chỉ kiểm tra CA gần chứng chỉ đích:** các ràng buộc từ CA cấp cao hơn vẫn có thể áp dụng và phải được đáp ứng.

## 10. Bài tập tự kiểm tra

1. Một CA có cA = TRUE, pathLenConstraint bằng 1. Đường dẫn có hai CA trung gian không phải self-issued bên dưới CA đó và một chứng chỉ máy chủ. Đường dẫn có đáp ứng giới hạn không? Giải thích cách đếm.
2. Một CA có pathLenConstraint bằng 0 ký trực tiếp chứng chỉ máy chủ. Vì sao trường hợp này có thể hợp lệ về độ dài đường dẫn?
3. Một chứng chỉ trung gian có Basic Constraints với cA = FALSE, nhưng Key Usage bật keyCertSign. Có thể dùng nó làm CA trung gian không? Vì sao?
4. Một CA giới hạn permittedSubtrees cho miền corp.example và loại trừ admin.corp.example. Phân tích các tên portal.corp.example, admin.corp.example và portal.other.example theo chính sách ví dụ; nêu vì sao cần áp dụng đúng quy tắc khớp tên của X.509.
5. Hai CA trong cùng đường dẫn có Name Constraints khác nhau. Một tên chỉ đáp ứng ràng buộc của CA gần chứng chỉ đích nhưng vi phạm ràng buộc của CA phía trên. Kết quả phải là gì?
6. Một chứng chỉ chứa extension critical mà bên xác minh không hỗ trợ. Có được bỏ qua extension để tiếp tục xác minh chữ ký không? Giải thích.
7. Một CA được gia hạn bằng chứng chỉ self-issued mới trong quá trình chuyển đổi khóa. Nêu sự khác nhau giữa self-issued và self-signed, và vì sao ngoại lệ self-issued cần được hiểu đúng khi xử lý path length và Name Constraints.

## Kết luận

Xác minh đường dẫn chứng nhận cần thực thi đồng thời ràng buộc CA, Key Usage, pathLenConstraint, Name Constraints và quy tắc xử lý extension critical. Basic Constraints xác định chứng chỉ có vai trò CA; pathLenConstraint giới hạn số CA trung gian không phải self-issued; Name Constraints giới hạn danh tính được phép xuất hiện bên dưới CA; cờ critical buộc bên xác minh phải hiểu và áp dụng extension tương ứng. Một đường dẫn chỉ được chấp nhận khi tất cả các điều kiện này cùng đáp ứng, bên cạnh kiểm tra chữ ký, thời hạn, danh tính, mục đích và trạng thái thu hồi.
