# Thử sai SAN, sai EKU, hết hạn và chưa có hiệu lực

Kiểm thử âm tính (negative testing) xác minh rằng hệ thống từ chối chứng chỉ khi một điều kiện bảo mật bắt buộc không được đáp ứng. Với xác thực bằng chứng chỉ, các trường hợp quan trọng gồm danh tính trong Subject Alternative Name (SAN) không khớp, Extended Key Usage (EKU) không phù hợp, chứng chỉ đã hết hạn hoặc thời điểm xác minh còn trước `notBefore`. Những kiểm thử này giúp phát hiện cấu hình xác minh quá lỏng, chẳng hạn chỉ kiểm tra chữ ký mà bỏ qua danh tính hoặc mục đích sử dụng.

Một ca kiểm thử tốt cần tạo chứng chỉ có thể xây dựng đến CA thử nghiệm được tin cậy, sau đó cố ý làm sai đúng một thuộc tính đang kiểm tra. Nếu chứng chỉ đồng thời có chữ ký sai, thiếu intermediate hoặc bị thu hồi, kết quả thất bại không chứng minh hệ thống đã kiểm tra SAN, EKU hay thời hạn. Vì vậy, cần có ca đối chứng hợp lệ, kiểm soát thời gian, giữ nguyên các điều kiện khác và xác nhận lý do từ chối cụ thể.

Bài học này trình bày cách thiết kế và đánh giá các phép thử chứng chỉ ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Mục tiêu của kiểm thử âm tính

Xác minh chứng chỉ có nhiều lớp. Một hệ thống có thể xác minh chữ ký và chuỗi CA thành công nhưng vẫn phải từ chối chứng chỉ vì nó đại diện cho sai máy chủ, sai người dùng, sai thiết bị hoặc sai mục đích.

Các nhóm kiểm tra cần phân biệt:

| Nhóm | Câu hỏi | Ví dụ cần từ chối |
| --- | --- | --- |
| Đường dẫn tin cậy | Chứng chỉ có nối đến trust anchor được chấp nhận không? | CA không được tin cậy hoặc chữ ký không hợp lệ. |
| Danh tính | SAN có đại diện đúng peer mà bên xác minh mong đợi không? | Client kết nối `api.example.org` nhưng chứng chỉ chỉ có SAN của `admin.example.org`. |
| Mục đích sử dụng | EKU và Key Usage có cho phép vai trò đang thực hiện không? | Chứng chỉ chỉ dành cho `serverAuth` được dùng làm chứng chỉ máy khách. |
| Thời hạn | Thời điểm xác minh có nằm trong khoảng hiệu lực của mọi chứng chỉ trong đường dẫn không? | Chứng chỉ đã hết hạn hoặc chưa đến `notBefore`. |
| Trạng thái | Chứng chỉ có bị thu hồi hoặc không xác định trạng thái theo chính sách không? | OCSP xác nhận `revoked`. |

Trong bài này, trọng tâm là SAN, EKU và thời hạn. Kiểm tra đường dẫn và trạng thái vẫn cần được giữ ổn định trong các ca thử để không làm nhiễu kết quả.

### 1.1. Phân biệt xác minh đường dẫn với xác minh chứng chỉ cho một mục đích

Path validation xác minh chuỗi từ chứng chỉ mục tiêu đến trust anchor, bao gồm chữ ký, thời hạn và ràng buộc CA. Sau đó, ứng dụng còn phải xác minh chứng chỉ có phù hợp với mục đích và danh tính mong đợi hay không.

Ví dụ, một chứng chỉ có thể nối đến CA đáng tin cậy và có chữ ký hợp lệ, nhưng SAN không khớp hostname. Khi đó, đường dẫn có thể hợp lệ trong khi xác minh danh tính máy chủ thất bại. Không nên gộp mọi lỗi thành “certificate invalid” trong bộ kiểm thử nếu mục tiêu là chứng minh từng điều kiện được thực thi.

## 2. Nguyên tắc thiết kế bộ kiểm thử

Để một kết quả có ý nghĩa, hãy bắt đầu bằng một chứng chỉ đối chứng hợp lệ và tạo từng biến thể chỉ sai một điều kiện.

### 2.1. Giữ các điều kiện khác không đổi

Với mỗi phép thử, cố gắng giữ nguyên:

- CA phát hành và trust anchor.
- Chữ ký, cấu trúc chứng chỉ và đường dẫn intermediate.
- Thuật toán, loại khóa và độ mạnh khóa.
- Thời hạn, trừ khi chính thời hạn là biến cần thử.
- Trạng thái thu hồi.
- Danh tính tham chiếu, trừ khi đang thử SAN.
- Cấu hình TLS và chính sách của bên xác minh.

Ví dụ, để kiểm tra EKU, hãy dùng một chứng chỉ được ký bởi CA thử nghiệm tin cậy, có SAN đúng, còn hiệu lực và trạng thái chưa bị thu hồi; chỉ thay EKU để nó không cho phép mục đích đang thử. Nếu chứng chỉ cũng hết hạn, hệ thống có thể từ chối vì thời hạn trước khi đánh giá EKU.

### 2.2. Có ca dương tính làm đối chứng

Mỗi nhóm kiểm thử cần ít nhất một chứng chỉ hợp lệ cho đúng vai trò. Ca dương tính xác nhận rằng cấu hình test, trust store, đồng hồ và kết nối cơ bản hoạt động.

Nếu tất cả ca đều thất bại, chưa thể kết luận hệ thống đã từ chối đúng. Có thể CA thử nghiệm chưa được tin cậy, thiếu intermediate, sai hostname cấu hình hoặc đồng hồ môi trường kiểm thử không chính xác.

### 2.3. Tạo chứng chỉ thử nghiệm có kiểm soát

Nên dùng CA và danh tính dành riêng cho môi trường kiểm thử. Chứng chỉ âm tính phải được CA thử nghiệm ký hợp lệ để phép thử tập trung vào thuộc tính dự định. Không sửa trực tiếp byte của một chứng chỉ đã ký để thay SAN, EKU hoặc thời hạn: việc thay đổi nội dung sẽ làm chữ ký không còn hợp lệ và tạo ra một lỗi khác.

Mỗi chứng chỉ thử nên có mã định danh, mục đích, ngày tạo, CA phát hành và thuộc tính được cố ý đặt sai. Khóa riêng thử nghiệm phải được bảo vệ và không được dùng làm danh tính sản xuất.

### 2.4. Xác định trước kết quả mong đợi

Trước khi chạy, ghi rõ:

1. Điều kiện đang được kiểm tra.
2. Các điều kiện khác phải hợp lệ.
3. Kết quả mong đợi: chấp nhận hoặc từ chối.
4. Lý do từ chối dự kiến.
5. Bằng chứng sẽ thu thập để xác nhận kết quả.

Không nên thay đổi chính sách sau khi thấy kết quả không mong muốn chỉ để làm bài kiểm thử “pass”. Nếu hệ thống chấp nhận một chứng chỉ đáng lẽ phải bị từ chối, đó là phát hiện cần ghi nhận và xử lý.

## 3. Kiểm thử SAN không khớp

Subject Alternative Name là extension chứa các định danh mà chứng chỉ đại diện. Với TLS, bên xác minh cần so khớp danh tính tham chiếu với loại SAN phù hợp. Không nên mặc định rằng Subject Common Name (CN) có thể thay thế SAN trong mọi trường hợp.

### 3.1. Kiểm thử DNS SAN

Giả sử client kết nối đến `api.example.org`. Chứng chỉ hợp lệ cho máy chủ cần có DNS SAN phù hợp với tên đó theo quy tắc so khớp của giao thức và chính sách.

Các ca thử:

| Danh tính tham chiếu | DNS SAN trong chứng chỉ | Kết quả mong đợi |
| --- | --- | --- |
| `api.example.org` | `api.example.org` | Chấp nhận nếu các kiểm tra khác đều đạt. |
| `api.example.org` | `admin.example.org` | Từ chối do tên không khớp. |
| `api.example.org` | `api.other.example` | Từ chối do khác miền. |
| `api.example.org` | Chỉ có CN `api.example.org`, không có DNS SAN | Xử lý theo chính sách và chuẩn áp dụng; không được âm thầm dựa vào CN nếu chính sách yêu cầu SAN. |
| `api.example.org` | Không có SAN phù hợp | Từ chối. |

Kiểm thử cần xác nhận hệ thống dùng đúng hostname mà client dự định kết nối làm reference identity. Nếu hệ thống kết nối qua địa chỉ IP nhưng xác minh theo một hostname logic, phải ghi rõ hostname đó trong cấu hình và kiểm thử nhất quán.

### 3.2. Kiểm thử wildcard DNS

Wildcard SAN có thể được dùng cho một phạm vi tên nhất định, nhưng không nên được diễn giải rộng hơn quy tắc chuẩn hoặc chính sách. Trong cách so khớp TLS phổ biến, wildcard nằm ở nhãn ngoài cùng bên trái và chỉ đại diện cho một nhãn DNS.

Ví dụ kiểm thử:

| DNS SAN | Reference identity | Kết quả mong đợi |
| --- | --- | --- |
| `*.example.org` | `api.example.org` | Có thể khớp theo quy tắc wildcard được hỗ trợ. |
| `*.example.org` | `a.b.example.org` | Không khớp nếu wildcard chỉ đại diện một nhãn. |
| `*.example.org` | `example.org` | Không khớp. |
| `api*.example.org` | `api.example.org` | Không nên chấp nhận nếu chính sách chỉ cho wildcard toàn bộ nhãn. |
| `*.example.org` | `api.other.org` | Không khớp. |

Không nên tự viết quy tắc wildcard lỏng lẻo như so khớp hậu tố chuỗi. Phải kiểm tra ranh giới nhãn DNS, chuẩn hóa tên theo quy tắc phù hợp và giới hạn wildcard đúng phạm vi.

### 3.3. Kiểm thử IP SAN

Khi kết nối đến một địa chỉ IP và xác minh theo IP, chứng chỉ cần có SAN loại `iPAddress` với giá trị địa chỉ tương ứng. Một chuỗi văn bản trông giống địa chỉ IP trong DNS SAN không tương đương với IP SAN.

| Danh tính tham chiếu | SAN | Kết quả mong đợi |
| --- | --- | --- |
| `192.0.2.10` | IP SAN `192.0.2.10` | Chấp nhận nếu các kiểm tra khác đạt. |
| `192.0.2.10` | IP SAN `192.0.2.11` | Từ chối. |
| `192.0.2.10` | DNS SAN `192.0.2.10` | Từ chối khi đang xác minh IP identity. |
| `192.0.2.10` | Không có IP SAN | Từ chối. |

Nên có ca thử cho cả địa chỉ IPv4 và IPv6 nếu hệ thống hỗ trợ. So sánh địa chỉ phải dựa trên biểu diễn địa chỉ chuẩn, không dựa vào chuỗi tùy ý.

### 3.4. Kiểm thử URI SAN và định danh máy khách

Trong một số hệ thống, URI SAN đại diện cho workload, thiết bị hoặc principal. Bên xác minh cần so khớp theo quy tắc định danh của ứng dụng, gồm scheme, trust domain, path và các thành phần có ý nghĩa.

Ví dụ, nếu principal mong đợi là `spiffe://org-a.example/services/payments`, một chứng chỉ có URI SAN `spiffe://org-b.example/services/payments` không được ánh xạ thành cùng principal chỉ vì path giống nhau. Cần kiểm thử sai trust domain, sai namespace, sai service name và URI không hợp lệ.

Không nên chuẩn hóa URI bằng cách viết thường hoặc loại bỏ thành phần tùy tiện. Quy tắc so sánh phải dựa trên loại định danh và profile được công bố.

### 3.5. Kiểm thử nhiều SAN

Chứng chỉ có thể chứa nhiều SAN. Hệ thống cần xác định rõ điều kiện chấp nhận: có một SAN phù hợp hay phải có một định danh chính cụ thể theo profile. Không được vô tình chọn SAN đầu tiên hoặc hợp nhất nhiều danh tính thành quyền rộng hơn.

Các ca thử nên gồm:

- Một SAN đúng và một SAN khác không liên quan.
- Không có SAN nào khớp.
- Nhiều SAN thuộc các tenant hoặc namespace khác nhau.
- SAN trùng lặp hoặc không hợp lệ theo profile.
- SAN đúng cú pháp nhưng không có bản ghi principal tương ứng.

Kết quả phải tuân theo chính sách ánh xạ đã định nghĩa, không phụ thuộc thứ tự SAN trong chứng chỉ.

## 4. Kiểm thử EKU sai mục đích

Extended Key Usage giới hạn các mục đích mà chứng chỉ có thể được dùng. Extension EKU có thể chứa một hoặc nhiều object identifier (OID) chỉ ra mục đích, chẳng hạn:

| Mục đích | OID |
| --- | --- |
| TLS Web Server Authentication (`serverAuth`) | `1.3.6.1.5.5.7.3.1` |
| TLS Web Client Authentication (`clientAuth`) | `1.3.6.1.5.5.7.3.2` |

Nếu EKU hiện diện, bên xác minh cần kiểm tra mục đích yêu cầu có được extension cho phép theo chuẩn và profile áp dụng hay không. Một chứng chỉ chỉ có `serverAuth` không nên được dùng làm chứng chỉ client khi chính sách yêu cầu `clientAuth`, và ngược lại.

### 4.1. Ma trận EKU cơ bản

| Vai trò đang xác minh | EKU trong chứng chỉ | Kết quả mong đợi theo profile tương ứng |
| --- | --- | --- |
| TLS server | Chỉ `serverAuth` | Chấp nhận nếu các điều kiện khác đạt. |
| TLS server | Chỉ `clientAuth` | Từ chối do sai mục đích. |
| TLS client | Chỉ `clientAuth` | Chấp nhận nếu các điều kiện khác đạt. |
| TLS client | Chỉ `serverAuth` | Từ chối do sai mục đích. |
| TLS server | EKU chứa `serverAuth` và mục đích khác được phép | Chấp nhận nếu profile cho phép các mục đích đó. |
| TLS client | EKU chứa `clientAuth` và mục đích khác được phép | Chấp nhận nếu profile cho phép các mục đích đó. |

### 4.2. EKU vắng mặt

Không nên giả định rằng mọi chứng chỉ không có EKU đều tự động hợp lệ hoặc tự động không hợp lệ. Ý nghĩa của extension vắng mặt phụ thuộc quy tắc PKI, chuẩn áp dụng và certificate profile của tổ chức.

Nếu profile yêu cầu EKU cụ thể, hãy tạo ca thử không có EKU và kỳ vọng hệ thống từ chối. Nếu profile cho phép chứng chỉ không có EKU theo quy tắc được xác định, hãy kiểm thử đúng hành vi đó. Điều quan trọng là chính sách phải rõ ràng và nhất quán giữa CA phát hành với bên xác minh.

### 4.3. Any Extended Key Usage

OID `anyExtendedKeyUsage` không nên được hiểu là quyền vượt qua mọi giới hạn trong mọi ứng dụng. Cách xử lý phụ thuộc chuẩn, profile và chính sách của bên xác minh. Nếu tổ chức yêu cầu EKU chuyên biệt, cần kiểm thử chứng chỉ chỉ có `anyExtendedKeyUsage` để xác nhận hệ thống có thực thi yêu cầu chuyên biệt hay không.

### 4.4. Phân biệt EKU và Key Usage

EKU nêu mục đích sử dụng; Key Usage (KU) nêu các thao tác khóa được phép. Hai extension bổ sung cho nhau và cần được đánh giá đồng thời khi có mặt hoặc khi profile yêu cầu.

Ví dụ, xác thực TLS bằng chữ ký thường cần thao tác chữ ký phù hợp như `digitalSignature`. Một chứng chỉ có EKU `clientAuth` nhưng KU không cho phép thao tác cần thiết vẫn có thể bị từ chối. Với các kiểu trao đổi khóa cũ hoặc profile khác, KU có thể có yêu cầu khác; không nên dùng một bộ KU chung cho mọi loại chứng chỉ.

Ca thử nên tách riêng:

- EKU đúng, KU sai.
- EKU sai, KU đúng.
- Cả EKU và KU đúng.
- EKU hoặc KU vắng mặt khi profile có yêu cầu rõ.

## 5. Kiểm thử chứng chỉ đã hết hạn

Trường `notAfter` xác định thời điểm kết thúc hiệu lực của chứng chỉ. Nếu thời điểm xác minh nằm sau giới hạn này, chứng chỉ không còn hiệu lực theo quy tắc thời gian áp dụng.

Để kiểm thử, tạo chứng chỉ thử nghiệm có `notAfter` nằm trong quá khứ so với thời điểm xác minh. Giữ SAN, EKU, chữ ký và đường dẫn hợp lệ để hệ thống phải từ chối do thời hạn.

### 5.1. Các trường hợp cần thử

| Trường hợp | Thời điểm xác minh | Kết quả mong đợi |
| --- | --- | --- |
| Chứng chỉ còn hiệu lực | Nằm giữa `notBefore` và `notAfter` | Chấp nhận nếu các kiểm tra khác đạt. |
| Chứng chỉ vừa hết hạn | Sau `notAfter` | Từ chối. |
| Chứng chỉ đã hết hạn lâu | Cách xa `notAfter` | Từ chối. |
| Leaf còn hạn nhưng intermediate hết hạn | Intermediate nằm ngoài thời hạn | Từ chối đường dẫn theo quy tắc xác minh. |
| Leaf hết hạn nhưng CA còn hạn | Leaf nằm ngoài thời hạn | Từ chối. |

Không chỉ kiểm tra leaf. Mọi chứng chỉ trong đường dẫn cần được đánh giá theo thời điểm xác minh và quy tắc áp dụng. Một intermediate hết hạn có thể làm nhiều chứng chỉ leaf cùng thất bại.

### 5.2. Kiểm thử sát ranh giới thời gian

Để phát hiện lỗi xử lý thời gian, nên có các ca tại và xung quanh ranh giới `notAfter`:

- Thời điểm ngay trước giới hạn.
- Thời điểm đúng tại giới hạn biểu diễn được.
- Thời điểm ngay sau giới hạn.

Kết quả phải nhất quán với quy tắc thời gian của định dạng chứng chỉ, độ chính xác timestamp và chính sách được công bố. Không nên tự thêm khoảng gia hạn tùy ý sau khi chứng chỉ hết hạn.

## 6. Kiểm thử chứng chỉ chưa có hiệu lực

Trường `notBefore` xác định thời điểm bắt đầu hiệu lực. Nếu thời điểm xác minh sớm hơn `notBefore`, chứng chỉ chưa có hiệu lực và phải bị xử lý theo quy tắc xác minh.

Các ca thử:

| Trường hợp | Thời điểm xác minh | Kết quả mong đợi |
| --- | --- | --- |
| Chứng chỉ đã đến thời điểm hiệu lực | Nằm trong khoảng hiệu lực | Chấp nhận nếu các kiểm tra khác đạt. |
| Chưa đến `notBefore` | Trước `notBefore` | Từ chối. |
| Chỉ mới vài giây trước `notBefore` | Ngay trước giới hạn | Từ chối theo quy tắc thời gian. |
| Leaf đã có hiệu lực nhưng intermediate chưa có hiệu lực | Intermediate nằm trước `notBefore` | Từ chối đường dẫn. |
| Intermediate hợp lệ nhưng leaf chưa có hiệu lực | Leaf nằm trước `notBefore` | Từ chối. |

### 6.1. Đồng hồ hệ thống và clock skew

Sai lệch đồng hồ có thể khiến chứng chỉ hợp lệ bị xem là chưa có hiệu lực hoặc đã hết hạn. Hệ thống cần đồng bộ thời gian từ nguồn đáng tin cậy và giám sát độ lệch.

Nếu chính sách cho phép clock skew tolerance, giới hạn đó phải được xác định, ghi nhận và kiểm thử. Không nên tự nới rộng dung sai chỉ để kết nối hoạt động. Kiểm thử cần phân biệt lỗi đồng hồ với lỗi chứng chỉ thực tế.

### 6.2. Dùng thời điểm kiểm thử có kiểm soát

Để kiểm thử chứng chỉ chưa có hiệu lực hoặc đã hết hạn, nên sử dụng môi trường thử nghiệm với thời điểm xác minh có thể kiểm soát theo cách được thành phần xác minh hỗ trợ. Tránh thay đổi đồng hồ của máy dùng chung hoặc hệ thống sản xuất vì có thể ảnh hưởng xác thực, log, token, giao dịch và các dịch vụ khác.

Ghi rõ thời điểm được dùng để đánh giá, múi giờ, độ chính xác và nguồn thời gian. Nếu dùng một bộ kiểm thử có tham số validation time, phải xác nhận toàn bộ bước xác minh dùng cùng thời điểm đó.

## 7. Ma trận kiểm thử kết hợp

Sau khi kiểm thử từng điều kiện riêng, có thể kiểm thử kết hợp để xác nhận thứ tự và khả năng báo cáo lỗi. Tuy nhiên, ca kết hợp không thay thế các ca cô lập.

| ID | SAN | EKU | Thời hạn | Kết quả mong đợi |
| --- | --- | --- | --- | --- |
| T01 | Đúng | Đúng | Còn hiệu lực | Chấp nhận (positive control). |
| T02 | Sai | Đúng | Còn hiệu lực | Từ chối do SAN. |
| T03 | Đúng | Sai | Còn hiệu lực | Từ chối do EKU. |
| T04 | Đúng | Đúng | Đã hết hạn | Từ chối do `notAfter`. |
| T05 | Đúng | Đúng | Chưa có hiệu lực | Từ chối do `notBefore`. |
| T06 | Sai | Sai | Còn hiệu lực | Từ chối; ghi nhận quy tắc ưu tiên/lỗi đầu tiên một cách nhất quán. |
| T07 | Sai | Đúng | Đã hết hạn | Từ chối; không dùng ca này thay cho T02 hoặc T04. |
| T08 | Đúng | Sai | Chưa có hiệu lực | Từ chối; không dùng ca này thay cho T03 hoặc T05. |
| T09 | Nhiều SAN, không có SAN phù hợp | Đúng | Còn hiệu lực | Từ chối do danh tính không khớp. |
| T10 | Đúng | EKU vắng mặt | Còn hiệu lực | Theo profile đã xác định trước. |
| T11 | Đúng | Đúng | Leaf còn hạn, intermediate hết hạn | Từ chối đường dẫn. |
| T12 | Đúng | Đúng | Còn hiệu lực nhưng đồng hồ xác minh sai | Kết quả phải phản ánh thời điểm xác minh thực tế; phát hiện lỗi đồng hồ. |

Khi có nhiều lỗi cùng lúc, thư viện có thể báo lỗi đầu tiên theo thứ tự xử lý. Bộ kiểm thử nên kiểm tra rằng chứng chỉ bị từ chối, nhưng chỉ dùng ca cô lập để khẳng định một kiểm tra cụ thể đã chạy và tạo ra lỗi tương ứng.

## 8. Thiết kế bộ fixture và hồ sơ ca kiểm thử

Mỗi fixture chứng chỉ nên có một hồ sơ mô tả, không chỉ một file chứng chỉ. Hồ sơ giúp nhóm vận hành biết biến thể nào đang được thử và vì sao.

Thông tin nên ghi:

| Trường | Nội dung |
| --- | --- |
| Test ID | Mã ca kiểm thử duy nhất. |
| Certificate fingerprint | Dấu vân tay chứng chỉ thử. |
| Issuer / test CA | CA thử nghiệm đã phát hành. |
| Intended role | TLS server, TLS client hoặc vai trò khác. |
| Reference identity | Hostname, IP hoặc principal dự kiến. |
| SAN profile | Các SAN được chứa và loại SAN. |
| EKU / KU | Các mục đích và thao tác khóa được cho phép. |
| Validity | `notBefore`, `notAfter` và thời điểm xác minh. |
| Other conditions | Chain, revocation và thuật toán phải hợp lệ. |
| Expected result | Accept hoặc reject. |
| Expected reason | SAN mismatch, EKU mismatch, expired hoặc not yet valid. |
| Observed result | Kết quả thực tế và mã lỗi. |

Không đưa khóa riêng hoặc bí mật mở khóa vào hồ sơ kiểm thử. Chỉ tham chiếu đến vị trí lưu trữ thử nghiệm được kiểm soát nếu cần tái tạo ca.

## 9. Bằng chứng cần thu thập khi chạy kiểm thử

Kết quả kiểm thử nên có thể giải thích và tái lập. Tùy môi trường, có thể thu thập:

- Test ID và fingerprint chứng chỉ.
- Vai trò đang xác minh và reference identity.
- Kết quả path validation và trust anchor được chọn.
- SAN được so khớp và loại SAN.
- EKU/KU được đánh giá.
- Thời điểm xác minh, `notBefore`, `notAfter` và nguồn đồng hồ.
- Trạng thái thu hồi và độ mới nếu có kiểm tra.
- Kết quả mong đợi và kết quả thực tế.
- Mã lỗi, giai đoạn thất bại và correlation ID.

Không ghi private key, passphrase, session secret hoặc dữ liệu xác thực nhạy cảm. Log cần phân biệt lỗi SAN, EKU, thời hạn, chain và revocation để việc sửa lỗi không làm suy yếu một kiểm tra khác.

## 10. Tránh các kết quả kiểm thử gây hiểu nhầm

Một số lỗi thiết kế bộ kiểm thử thường khiến kết luận không chính xác:

| Lỗi | Vì sao gây hiểu nhầm | Cách khắc phục |
| --- | --- | --- |
| Chứng chỉ sai SAN đồng thời hết hạn | Hệ thống có thể từ chối vì thời hạn trước khi kiểm tra SAN. | Tạo ca riêng chỉ sai SAN. |
| Sửa trực tiếp chứng chỉ đã ký | Chữ ký hỏng, không còn kiểm tra đúng thuộc tính dự định. | Phát hành fixture mới từ CA thử nghiệm. |
| Chỉ dùng chứng chỉ không nối đến CA tin cậy | Không chứng minh được EKU hoặc SAN có được kiểm tra. | Dùng chain hợp lệ và chỉ sai một thuộc tính. |
| Không có positive control | Không biết môi trường thử có cấu hình đúng hay không. | Chạy chứng chỉ hợp lệ trước hoặc song song. |
| Chỉ kiểm tra thông báo lỗi văn bản | Thông báo có thể thay đổi theo thư viện hoặc phiên bản. | Kiểm tra reason code, giai đoạn và kết quả có cấu trúc. |
| Dùng CN thay cho SAN trong ca DNS | Không kiểm tra đúng hành vi SAN mong muốn. | Tạo chứng chỉ với SAN rõ ràng và CN riêng nếu cần. |
| Dùng DNS SAN chứa địa chỉ IP để thử IP identity | Sai loại GeneralName có thể làm ca thử không đúng mục tiêu. | Dùng `iPAddress` SAN cho phép thử IP. |
| Giả định EKU vắng mặt luôn bị từ chối | Không xét profile và quy tắc áp dụng. | Xác định yêu cầu EKU trước khi đặt expected result. |
| Thay đồng hồ của hệ thống dùng chung | Gây tác động ngoài phạm vi kiểm thử. | Dùng validation time có kiểm soát trong môi trường cô lập. |
| Chỉ thử leaf, bỏ qua intermediate | Bỏ sót lỗi thời hạn ở CA trung gian. | Có ca kiểm thử thời hạn cho từng mắt xích. |
| Không khôi phục cấu hình sau thử nghiệm | Có thể để lại trust anchor, policy hoặc đồng hồ sai. | Dùng fixture tách biệt và quy trình cleanup đã kiểm tra. |

## 11. Quy trình thực hiện một vòng kiểm thử

Một quy trình có thể áp dụng cho mỗi nhóm SAN, EKU hoặc validity:

1. Xác định mục đích xác thực: server hay client, cùng danh tính tham chiếu.
2. Xác nhận CA thử nghiệm và trust store được cấu hình đúng.
3. Tạo hoặc chọn positive control có SAN, EKU/KU và thời hạn hợp lệ.
4. Xác nhận positive control được chấp nhận.
5. Tạo một fixture âm tính chỉ sai thuộc tính đang thử.
6. Giữ nguyên các điều kiện khác và ghi metadata fixture.
7. Chạy qua đúng đường xác thực được sử dụng trong vận hành.
8. Xác nhận hệ thống từ chối và ghi nhận đúng nhóm nguyên nhân.
9. Kiểm tra không có fallback bỏ qua xác minh hoặc tiếp tục phiên.
10. Lặp lại với các biến thể và ranh giới thời gian cần thiết.
11. Khôi phục cấu hình thử nghiệm và xác nhận không còn thay đổi ngoài dự kiến.
12. Lưu kết quả, bằng chứng và phát hiện cần khắc phục.

Nếu ca âm tính được chấp nhận, cần xem đây là lỗi kiểm soát bảo mật. Xác định thành phần thực hiện xác minh, cấu hình đang hoạt động, trust store, reference identity và policy version trước khi sửa. Không khắc phục bằng cách thêm mọi CA vào trust store hoặc tắt kiểm tra SAN/EKU/thời hạn.

## 12. Ví dụ một bộ kiểm thử cho dịch vụ TLS

Giả sử dịch vụ có hostname `payments.example.org` và yêu cầu chứng chỉ máy chủ. CA thử nghiệm đã được cài vào trust store của client kiểm thử. Bộ fixture gồm:

| Fixture | SAN | EKU | Thời hạn | Expected |
| --- | --- | --- | --- | --- |
| `server-valid` | DNS `payments.example.org` | `serverAuth` | Còn hiệu lực | Accept |
| `server-wrong-name` | DNS `admin.example.org` | `serverAuth` | Còn hiệu lực | Reject: identity mismatch |
| `server-client-eku` | DNS `payments.example.org` | Chỉ `clientAuth` | Còn hiệu lực | Reject: purpose mismatch |
| `server-expired` | DNS `payments.example.org` | `serverAuth` | `notAfter` trong quá khứ | Reject: expired |
| `server-future` | DNS `payments.example.org` | `serverAuth` | `notBefore` trong tương lai | Reject: not yet valid |

Mỗi fixture được CA thử nghiệm ký và có đường dẫn hợp lệ. Khi chạy, client kiểm thử dùng cùng hostname tham chiếu, cùng trust store và cùng cấu hình TLS. Nhờ vậy, khác biệt trong kết quả chủ yếu đến từ thuộc tính được cố ý thay đổi.

Với xác thực client, tạo một bộ tương tự nhưng thay vai trò mong đợi thành `clientAuth`, reference identity thành principal hoặc URI SAN của client và cấu hình server yêu cầu client certificate. Không dùng kết quả kiểm thử server certificate để suy ra rằng client certificate validation cũng hoạt động đúng.

## 13. Đánh giá chất lượng kết quả

Một nhóm kiểm thử được xem là có chất lượng khi:

- Có positive control cho từng vai trò xác thực.
- Mỗi ca cô lập một thuộc tính chính.
- Chứng chỉ thử có chữ ký hợp lệ và chain được tin cậy, trừ khi đang thử chain.
- Reference identity được ghi rõ và không thay đổi giữa các ca cùng nhóm.
- EKU/KU được đánh giá theo profile cụ thể.
- Thời điểm xác minh và nguồn đồng hồ có thể tái lập.
- Có kiểm tra leaf và intermediate.
- Kết quả có reason code hoặc bằng chứng đủ để phân biệt nguyên nhân.
- Có kiểm thử ranh giới và trường hợp kết hợp.
- Không dùng môi trường sản xuất hoặc bí mật sản xuất cho fixture âm tính.
- Có quy trình dọn dẹp CA, chứng chỉ, khóa và cấu hình thử.

Không nên đánh giá chỉ bằng tỷ lệ kết nối thành công. Với kiểm thử âm tính, việc từ chối đúng là kết quả thành công của kiểm soát bảo mật; việc chấp nhận chứng chỉ không hợp lệ là phát hiện thất bại cần xử lý.

## 14. Danh sách kiểm tra cuối cùng

Trước khi kết luận hệ thống đã kiểm thử SAN, EKU và thời hạn đầy đủ, hãy xác nhận:

1. Có positive control hợp lệ cho từng vai trò server/client cần hỗ trợ.
2. SAN DNS được kiểm tra bằng hostname tham chiếu và quy tắc wildcard đúng.
3. IP identity được kiểm tra bằng IP SAN, không nhầm với DNS SAN.
4. URI SAN và định danh workload được so khớp theo namespace và profile.
5. Nhiều SAN, SAN không khớp và SAN mơ hồ có expected result rõ ràng.
6. EKU `serverAuth` và `clientAuth` được kiểm thử đúng vai trò.
7. EKU vắng mặt và `anyExtendedKeyUsage` được đánh giá theo profile đã công bố.
8. KU được kiểm thử độc lập và kết hợp với EKU.
9. Chứng chỉ hết hạn và chưa có hiệu lực đều bị từ chối.
10. Có kiểm tra thời hạn của intermediate, không chỉ leaf.
11. Ranh giới `notBefore` và `notAfter` được kiểm thử bằng thời điểm xác minh có kiểm soát.
12. Đồng hồ được đồng bộ; clock skew tolerance nếu có được xác định và kiểm thử.
13. Các ca âm tính chỉ sai một thuộc tính để xác nhận đúng kiểm tra.
14. Chứng chỉ thử được CA thử nghiệm ký hợp lệ; không sửa byte chứng chỉ đã ký.
15. Log phân biệt SAN, EKU, validity và các lỗi chain/revocation khác.
16. Không có fallback tắt xác minh hoặc chấp nhận chứng chỉ khi gặp lỗi.
17. Fixture, khóa và CA thử nghiệm được quản lý, thu hồi và dọn dẹp sau khi dùng.

Kiểm thử SAN, EKU, hết hạn và chưa có hiệu lực chứng minh hệ thống không chỉ xác minh chữ ký mà còn kiểm tra đúng danh tính, mục đích và thời điểm sử dụng chứng chỉ. Cách làm đáng tin cậy là dùng CA thử nghiệm, có positive control, tạo từng biến thể chỉ sai một thuộc tính và ghi nhận lý do từ chối. Khi kiểm thử cả leaf lẫn intermediate, ranh giới thời gian và các loại SAN khác nhau, tổ chức có thể phát hiện cấu hình xác minh quá lỏng mà không làm suy yếu trust store hoặc chính sách sản xuất.
