# So khớp tên DNS, địa chỉ IP và wildcard theo quy tắc giao thức

Khi xác minh chứng chỉ của một dịch vụ, bên kết nối cần kiểm tra chứng chỉ có đại diện đúng tên hoặc địa chỉ mà nó định truy cập hay không. Chữ ký chứng chỉ hợp lệ và chuỗi tin cậy hợp lệ vẫn chưa đủ nếu chứng chỉ được cấp cho một máy chủ khác. Việc so khớp danh tính phải dựa trên loại định danh thực tế: tên DNS, địa chỉ IP hoặc một định danh khác được giao thức quy định.

Trong chứng chỉ X.509, Subject Alternative Name (SAN) là nơi thể hiện các định danh thay thế. Tên DNS được biểu diễn bằng `dNSName`; địa chỉ IP được biểu diễn bằng `iPAddress`. Hai loại này có cách biểu diễn và quy tắc so khớp khác nhau. Wildcard có thể được dùng trong một số DNS-ID theo quy tắc giới hạn của giao thức, nhưng không phải ký tự đại diện tùy ý cho mọi loại định danh.

Bài học này tập trung vào các nguyên tắc xác minh danh tính dịch vụ ở mức giao thức, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Xác định danh tính tham chiếu trước khi kiểm tra chứng chỉ

Trước khi so khớp, bên xác minh cần xác định **reference identity** (danh tính tham chiếu): tên hoặc địa chỉ mà người dùng, ứng dụng hay cấu hình kết nối dự định truy cập. Đây là giá trị cần được chứng chỉ đại diện.

Ví dụ:

- Truy cập `https://api.example.org/v1/status`: danh tính máy chủ cần xác minh là tên DNS `api.example.org`.
- Truy cập `https://192.0.2.40/health`: danh tính cần xác minh là địa chỉ IP `192.0.2.40`.
- Truy cập dịch vụ qua tên `payments.example.org` nhưng DNS trả về địa chỉ của một máy chủ có tên nội bộ khác: danh tính cần xác minh vẫn là `payments.example.org`.

Reference identity phải được lấy từ đích kết nối đã được xác định theo ngữ cảnh ứng dụng hoặc giao thức. Không được thay nó bằng một giá trị tùy tiện do máy chủ cung cấp trong chứng chỉ. Nếu bên được xác thực có thể tự chọn tên mà bên xác minh sẽ kiểm tra, cơ chế xác minh sẽ mất ý nghĩa.

### 1.1. Tách tên máy chủ khỏi các thành phần URL khác

Đối với kết nối HTTPS thông thường, tên máy chủ trong URL là phần được dùng để xác minh danh tính máy chủ. Scheme như `https`, cổng như `443`, đường dẫn `/v1/status` và query không phải thành phần của DNS-ID trong SAN.

Ví dụ, các URL sau có cùng hostname nên dùng cùng reference identity cho việc so khớp DNS:

```text
https://api.example.org/
https://api.example.org:8443/v1/status
```

Khác biệt về cổng có thể ảnh hưởng đến dịch vụ hoặc chính sách kết nối, nhưng không làm thay đổi tên DNS được xác minh trong chứng chỉ. Một giao thức chuyên biệt có thể định nghĩa loại định danh khác; khi đó phải tuân theo hồ sơ giao thức tương ứng.

### 1.2. Không suy ra danh tính từ DNS resolution

DNS resolution giúp tìm địa chỉ mạng của một tên, nhưng địa chỉ được phân giải không tự thay thế danh tính tham chiếu. Nếu người dùng kết nối đến `api.example.org`, bên xác minh cần kiểm tra chứng chỉ đại diện cho `api.example.org`, kể cả khi tên đó được phân giải qua CNAME hoặc trả về một địa chỉ IP dùng chung.

Tương tự, tra cứu ngược địa chỉ IP (PTR) không chứng minh tên mà dịch vụ được cấp chứng chỉ. Không nên lấy tên PTR làm tên tham chiếu thay cho tên đích ban đầu. Nếu dịch vụ được truy cập qua một bí danh, chứng chỉ cần chứa bí danh đó trong SAN hoặc ứng dụng cần có một quy tắc định danh được cấu hình và tin cậy rõ ràng.

## 2. SAN và các loại định danh

SAN là extension X.509 có thể chứa nhiều giá trị `GeneralName`. Bên xác minh phải chọn đúng loại SAN tương ứng với reference identity.

| Reference identity | Loại SAN cần đối chiếu | Cách hiểu |
| --- | --- | --- |
| Tên DNS | `dNSName` | So khớp tên DNS theo quy tắc giao thức. |
| Địa chỉ IPv4 | `iPAddress` | So khớp địa chỉ IP dưới dạng octet nhị phân. |
| Địa chỉ IPv6 | `iPAddress` | So khớp địa chỉ IPv6 dưới dạng 16 octet. |
| URI hoặc định danh chuyên biệt | Loại SAN và quy tắc được giao thức định nghĩa | Không tự diễn giải thành DNS-ID nếu giao thức yêu cầu loại định danh khác. |

Một chứng chỉ có thể chứa cả DNS SAN và IP SAN. Việc có một giá trị ở loại này không thay thế cho giá trị ở loại kia. Chuỗi ký tự `192.0.2.40` trong `dNSName` không tương đương với SAN kiểu `iPAddress` chứa địa chỉ đó.

### 2.1. DNS SAN (`dNSName`)

`dNSName` biểu diễn tên miền DNS. Với chứng chỉ máy chủ, SAN có thể chứa một hoặc nhiều tên mà dịch vụ được phép đại diện:

```text
Subject Alternative Name:
  DNS:api.example.org
  DNS:payments.example.org
```

Nếu ứng dụng kết nối đến `payments.example.org`, giá trị đó phải khớp với một DNS SAN được chấp nhận. Việc chứng chỉ có `api.example.org` không làm cho nó hợp lệ với `payments.example.org`, dù hai tên cùng thuộc một miền tổ chức.

### 2.2. IP SAN (`iPAddress`)

Địa chỉ IP trong SAN được mã hóa theo dạng nhị phân: IPv4 có 4 octet và IPv6 có 16 octet. Bên xác minh so sánh giá trị địa chỉ đã phân tích với giá trị `iPAddress` trong chứng chỉ.

Ví dụ minh họa:

```text
Subject Alternative Name:
  IP Address: 192.0.2.40
  IP Address: 2001:db8::40
```

Nếu kết nối trực tiếp bằng địa chỉ IP, chứng chỉ phải có IP SAN khớp với địa chỉ đó theo cách biểu diễn chuẩn của giao thức. Một `dNSName` chứa chuỗi trông giống địa chỉ IP không đáp ứng yêu cầu này. Wildcard cũng không được dùng để đại diện cho một địa chỉ IP.

Với IPv6, nhiều cách viết văn bản có thể biểu diễn cùng một địa chỉ, chẳng hạn dạng rút gọn có hoặc không có các nhóm số 0 được lược bỏ. Vì vậy, không nên so sánh hai chuỗi văn bản tùy tiện. Hãy phân tích chúng thành địa chỉ IPv6 và so sánh giá trị nhị phân theo quy tắc của giao thức.

### 2.3. Subject Common Name không phải phương án dự phòng mặc định

Trong các triển khai TLS hiện đại, danh tính dịch vụ cần được thể hiện trong SAN. Việc chỉ đặt tên máy chủ trong Subject Common Name (CN) không nên được xem là cách thay thế SAN. Các quy tắc xác minh dịch vụ hiện đại như RFC 9525 không cho phép dùng CN-ID làm định danh thay thế cho DNS-ID hoặc IP-ID.

Một chứng chỉ cũ có thể chứa CN trông giống hostname nhưng không có SAN phù hợp. Bên xác minh cần áp dụng đúng hồ sơ và chính sách của mình; không tự động bỏ qua việc thiếu SAN rồi chấp nhận CN, vì điều đó tạo ra cách xác minh không nhất quán và có thể mở rộng phạm vi chấp nhận ngoài dự kiến.

## 3. Quy tắc so khớp tên DNS

Tên DNS không phân biệt chữ hoa và chữ thường. Vì vậy, `API.EXAMPLE.ORG` và `api.example.org` biểu diễn cùng tên DNS theo quy tắc so sánh thông thường. Tuy nhiên, việc chuẩn hóa tên cần tuân theo quy tắc DNS và IDNA, không nên dùng các phép biến đổi văn bản tùy tiện.

Các nguyên tắc cơ bản:

1. So sánh toàn bộ tên theo ranh giới nhãn DNS (label), không chỉ so sánh hậu tố chuỗi.
2. So sánh DNS không phân biệt chữ hoa/chữ thường.
3. Xử lý tên quốc tế hóa theo IDNA và dạng A-label phù hợp trước khi so khớp.
4. Không bỏ qua, thêm hoặc sửa nhãn chỉ để làm cho tên khớp với chứng chỉ.
5. Không thay tên tham chiếu bằng địa chỉ IP hoặc tên PTR sau khi phân giải DNS.
6. Tuân thủ quy tắc wildcard của giao thức nếu SAN có wildcard.

Ví dụ:

| DNS SAN | Reference identity | Kết quả so khớp chính xác |
| --- | --- | --- |
| `api.example.org` | `api.example.org` | Khớp. |
| `API.EXAMPLE.ORG` | `api.example.org` | Khớp do DNS không phân biệt hoa/thường. |
| `api.example.org` | `admin.example.org` | Không khớp. |
| `api.example.org` | `api.other.example.org` | Không khớp. |
| `example.org` | `api.example.org` | Không khớp; tên miền gốc và tên con là hai định danh khác nhau. |

### 3.1. Tên quốc tế hóa và IDNA

Tên miền có thể chứa ký tự Unicode trong cách hiển thị cho người dùng. Trong DNS và chứng chỉ, tên quốc tế hóa thường được biểu diễn bằng dạng ASCII-compatible encoding (A-label), chẳng hạn nhãn bắt đầu bằng `xn--` theo IDNA.

Bên xác minh cần sử dụng cùng quy tắc IDNA được giao thức hoặc ứng dụng quy định để chuyển đổi và so sánh. Không nên tự thực hiện chuẩn hóa Unicode, loại bỏ dấu hoặc thay thế ký tự tương tự về hình dạng. Các tên có ký tự nhìn giống nhau nhưng mã ký tự khác nhau có thể là những định danh khác nhau và tạo rủi ro giả mạo trực quan.

Nếu tên không hợp lệ theo quy tắc IDNA hoặc không thể chuẩn hóa an toàn, cần từ chối xác minh thay vì đoán ý định của tên.

## 4. Wildcard trong DNS SAN

Wildcard là ký tự `*` được dùng trong một số DNS SAN để đại diện cho một nhãn DNS. Nó có thể giúp một chứng chỉ phục vụ nhiều tên con cùng một cấp, nhưng chỉ an toàn khi được giới hạn theo quy tắc giao thức và phạm vi quản trị.

Theo quy tắc wildcard hiện đại cho DNS-ID, wildcard phải là toàn bộ nhãn ngoài cùng bên trái (left-most label). Wildcard không được thay thế nhiều nhãn và không được xuất hiện một phần trong nhãn.

Ví dụ SAN:

```text
DNS:*.example.org
```

Wildcard này có thể khớp `api.example.org` hoặc `shop.example.org`, nhưng không khớp `example.org` và không khớp `v2.api.example.org`, vì hai trường hợp sau không có đúng một nhãn ở vị trí được wildcard đại diện.

### 4.1. Ví dụ wildcard hợp lệ và không hợp lệ

| Mẫu trong SAN | Đánh giá | Lý do |
| --- | --- | --- |
| `*.example.org` | Có thể được chấp nhận theo chính sách | Wildcard là toàn bộ nhãn trái nhất. |
| `api*.example.org` | Không hợp lệ theo quy tắc wildcard hiện đại | Wildcard chỉ là một phần của nhãn. |
| `*api.example.org` | Không hợp lệ | Wildcard không đứng một mình trong nhãn trái nhất. |
| `api.*.example.org` | Không hợp lệ | Wildcard không nằm ở nhãn trái nhất. |
| `*.*.example.org` | Không hợp lệ | Có nhiều nhãn wildcard. |
| `api.example.*` | Không hợp lệ | Wildcard nằm ở nhãn ngoài cùng bên phải. |

Việc một chuỗi chứa `*` không có nghĩa nó là wildcard hợp lệ. Bên xác minh phải áp dụng đúng quy tắc của giao thức, không tự mở rộng wildcard thành phép so khớp chuỗi tổng quát.

### 4.2. Wildcard chỉ đại diện một nhãn

Với SAN `*.example.org`:

| Reference identity | Kết quả | Giải thích |
| --- | --- | --- |
| `api.example.org` | Khớp | `api` là đúng một nhãn được thay thế. |
| `shop.example.org` | Khớp | `shop` là đúng một nhãn được thay thế. |
| `example.org` | Không khớp | Không có nhãn con ở vị trí wildcard. |
| `v2.api.example.org` | Không khớp | Có hai nhãn trước `example.org`. |
| `api.internal.example.org` | Không khớp | Wildcard không bao phủ nhiều cấp DNS. |
| `api.example.net` | Không khớp | Hậu tố miền khác. |

Quy tắc một nhãn ngăn wildcard ở miền cha vô tình bao phủ các dịch vụ sâu hơn hoặc các miền con có chủ sở hữu khác nhau. Nếu cần phục vụ nhiều cấp, cần thiết kế định danh và chứng chỉ rõ ràng thay vì giả định wildcard có thể bao phủ toàn bộ cây DNS.

### 4.3. Giới hạn wildcard theo chính sách

Ngay cả wildcard có cú pháp hợp lệ cũng không phải lúc nào nên được cấp hoặc chấp nhận. Ví dụ `*.example.org` có thể đại diện cho nhiều dịch vụ độc lập, mỗi dịch vụ có mức độ nhạy cảm và chủ sở hữu khác nhau. Nếu tất cả cùng dùng một khóa riêng, sự cố ở một dịch vụ có thể ảnh hưởng các dịch vụ còn lại.

CA và tổ chức cần quyết định:

- Chủ thể có quyền kiểm soát toàn bộ phạm vi tên mà wildcard bao phủ không?
- Các dịch vụ trong phạm vi có cùng chủ sở hữu và mức độ tin cậy không?
- Khóa riêng có được chia sẻ giữa nhiều hệ thống không?
- Có thể dùng chứng chỉ riêng cho từng tên để giới hạn phạm vi ảnh hưởng không?
- Bên xác minh có chính sách hạn chế wildcard hoặc cấm wildcard ở một số miền không?

Wildcard không được áp dụng cho IP SAN. Nếu dịch vụ được truy cập bằng địa chỉ IP, cần một IP SAN chính xác.

## 5. Tên DNS, bí danh CNAME và cân bằng tải

Một tên DNS có thể trỏ qua CNAME hoặc phân giải đến nhiều địa chỉ IP do cân bằng tải, CDN hoặc kiến trúc dịch vụ phân tán. Những thay đổi ở tầng phân giải không tự thay đổi danh tính mà người dùng yêu cầu.

Ví dụ:

```text
Reference identity: api.example.org
       |
       v
DNS CNAME: edge.provider.example
       |
       v
Địa chỉ mạng của một nút phục vụ
```

Trong trường hợp này, chứng chỉ cần đại diện cho `api.example.org` nếu đó là tên mà khách hàng dùng để truy cập. Chứng chỉ chỉ có `edge.provider.example` không tự động khớp với tên ban đầu. Nhà cung cấp có thể cấp chứng chỉ chứa tên khách hàng được ủy quyền hoặc sử dụng một cơ chế định danh khác được giao thức và các bên thống nhất.

Với cân bằng tải, mọi nút có thể phục vụ cùng hostname cần trình chứng chỉ đáp ứng cùng quy tắc xác minh. Nếu một nút được cấu hình sai, kết nối đến nút đó phải thất bại; bên xác minh không nên bỏ qua kiểm tra chỉ vì những nút khác có chứng chỉ hợp lệ.

## 6. SNI và kiểm tra danh tính là hai bước khác nhau

Trong TLS, Server Name Indication (SNI) cho phép máy khách thông báo tên máy chủ dự định truy cập trong quá trình bắt tay, giúp máy chủ chọn chứng chỉ phù hợp khi phục vụ nhiều hostname trên cùng địa chỉ mạng.

SNI hỗ trợ chọn chứng chỉ, nhưng không chứng minh chứng chỉ được chọn là đúng. Sau khi nhận chứng chỉ, máy khách vẫn phải xác minh chuỗi tin cậy, thời hạn, mục đích và danh tính tham chiếu. Máy chủ gửi đúng chứng chỉ theo SNI nhưng chứng chỉ đó không có SAN khớp tên vẫn phải bị từ chối.

Không nên dùng giá trị SNI do bên kia gửi để thay thế tên tham chiếu mà ứng dụng đã quyết định. Bên xác minh cần giữ ngữ cảnh kết nối ban đầu và kiểm tra chứng chỉ đối với chính hostname mà nó định truy cập.

## 7. Trình tự xác minh danh tính dịch vụ

Một quy trình tổng quát có thể thực hiện theo thứ tự:

1. Xác định đích kết nối và reference identity từ cấu hình hoặc yêu cầu của ứng dụng.
2. Phân loại reference identity là DNS name hay địa chỉ IP; không trộn hai loại.
3. Nhận chứng chỉ và xây dựng đường dẫn đến trust anchor được chấp nhận.
4. Xác minh chữ ký, thời hạn, giới hạn CA, mục đích sử dụng, trạng thái thu hồi và chính sách liên quan.
5. Tìm SAN có đúng loại `dNSName` hoặc `iPAddress`.
6. So khớp tên theo quy tắc DNS/IDNA hoặc so sánh địa chỉ IP theo giá trị nhị phân.
7. Nếu SAN DNS dùng wildcard, kiểm tra cú pháp, vị trí và giới hạn một nhãn theo quy tắc giao thức.
8. Chỉ chấp nhận kết nối khi cả xác minh đường dẫn và xác minh danh tính đều thành công.

Có thể mô tả quyết định cuối cùng như sau:

```text
Chứng chỉ được chấp nhận
    = Đường dẫn tin cậy hợp lệ
    AND Chứng chỉ còn hiệu lực và đúng mục đích
    AND Danh tính tham chiếu khớp SAN đúng loại
    AND Các chính sách xác minh khác đều đạt
```

Không được coi việc tên khớp là đủ để tin chứng chỉ. Một chứng chỉ tự ký có SAN đúng hostname vẫn không được chấp nhận trong một hệ thống yêu cầu chuỗi tin cậy đến CA đã cấu hình. Ngược lại, chứng chỉ có chuỗi tin cậy hợp lệ nhưng SAN sai tên cũng phải bị từ chối.

## 8. Ví dụ kiểm tra theo từng loại kết nối

### 8.1. Kết nối bằng tên DNS

Người dùng truy cập `https://portal.example.org`. Chứng chỉ có SAN `DNS:portal.example.org` và chuỗi tin cậy hợp lệ. Tên DNS khớp nên bước xác minh danh tính đạt, với điều kiện các kiểm tra còn lại cũng thành công.

Nếu chứng chỉ chỉ có `DNS:login.example.org`, việc hai tên cùng thuộc `example.org` không làm chúng khớp. Bên xác minh phải từ chối.

### 8.2. Kết nối bằng địa chỉ IPv4

Ứng dụng kết nối trực tiếp đến `192.0.2.40`. Chứng chỉ cần có SAN kiểu `iPAddress` chứa đúng địa chỉ IPv4 đó. SAN kiểu `dNSName` có nội dung văn bản `192.0.2.40` không đáp ứng yêu cầu IP-ID.

### 8.3. Kết nối bằng địa chỉ IPv6

Ứng dụng kết nối đến địa chỉ IPv6 `2001:db8::40`. Bên xác minh phân tích địa chỉ thành giá trị IPv6 và so sánh với IP SAN 16 octet. Cách viết văn bản khác nhau nhưng cùng giá trị nhị phân có thể biểu diễn cùng địa chỉ; một địa chỉ khác dù có chuỗi ký tự gần giống vẫn không khớp.

### 8.4. Kết nối bằng wildcard

Chứng chỉ có SAN `DNS:*.example.org`. Kết nối đến `api.example.org` có thể khớp theo quy tắc wildcard một nhãn. Kết nối đến `v2.api.example.org` không khớp. Kết nối đến `example.org` cũng không khớp vì wildcard không đại diện cho miền gốc.

## 9. Các lỗi xác minh thường gặp

| Lỗi | Hệ quả | Cách xử lý đúng |
| --- | --- | --- |
| So khớp DNS SAN với địa chỉ IP | Chấp nhận sai loại định danh. | Dùng `dNSName` cho DNS và `iPAddress` cho IP. |
| Chỉ kiểm tra CN khi SAN thiếu | Chấp nhận chứng chỉ không đáp ứng quy tắc định danh dịch vụ hiện đại. | Yêu cầu SAN phù hợp theo hồ sơ xác minh. |
| So khớp một phần chuỗi tên | Có thể nhầm `api.example.org.evil.test` với tên hợp lệ. | So sánh theo nhãn DNS và ranh giới miền. |
| Dùng wildcard ở giữa nhãn | Mở rộng quy tắc khớp ngoài chuẩn. | Chỉ chấp nhận wildcard đúng vị trí và cú pháp. |
| Cho wildcard khớp nhiều cấp | Một chứng chỉ có thể đại diện cho phạm vi tên quá rộng. | Giới hạn wildcard ở đúng một nhãn. |
| Dùng wildcard cho địa chỉ IP | Diễn giải sai loại SAN và phạm vi định danh. | Yêu cầu IP SAN chính xác. |
| Thay hostname bằng CNAME hoặc PTR | Xác minh một danh tính khác với đích người dùng yêu cầu. | Giữ reference identity ban đầu theo giao thức. |
| Cho rằng SNI đã xác thực máy chủ | Bỏ qua bước kiểm tra chứng chỉ sau khi chọn. | Xác minh SAN và chuỗi tin cậy độc lập với SNI. |
| Chuẩn hóa IDN tùy tiện | Có thể gộp nhầm tên khác nhau hoặc tạo rủi ro giả mạo. | Dùng quy tắc IDNA của giao thức và từ chối tên không hợp lệ. |
| Chấp nhận tên khớp mà bỏ qua trust chain | Chứng chỉ giả hoặc tự ký có thể được chấp nhận. | Bắt buộc cả xác minh đường dẫn và danh tính. |

## 10. Danh sách kiểm tra khi xác minh tên

Trước khi chấp nhận chứng chỉ cho một dịch vụ, hãy xác nhận:

1. Reference identity được lấy từ đúng hostname hoặc địa chỉ đích của yêu cầu.
2. Đã phân biệt DNS name với IP address trước khi chọn loại SAN.
3. Tên DNS được so khớp theo nhãn, không phân biệt hoa/thường và tuân theo quy tắc IDNA.
4. Địa chỉ IP được so sánh với IP SAN theo giá trị địa chỉ, không phải chuỗi trong DNS SAN.
5. SAN là nguồn định danh dịch vụ được sử dụng theo hồ sơ hiện đại; không tự động fallback sang CN.
6. Wildcard, nếu được chấp nhận, là toàn bộ nhãn trái nhất và chỉ đại diện một nhãn.
7. Wildcard không được dùng để xác minh IP hoặc mở rộng qua nhiều cấp DNS.
8. CNAME, DNS resolution, PTR và SNI không làm thay đổi reference identity ban đầu.
9. Mọi SAN được chọn đều phù hợp với mục đích và chính sách của kết nối.
10. Chuỗi tin cậy, thời hạn, mục đích sử dụng, thu hồi và các kiểm tra chứng chỉ khác đều đạt.

So khớp tên DNS, địa chỉ IP và wildcard là một phần bắt buộc của xác thực danh tính dịch vụ. DNS name phải được đối chiếu với DNS SAN, địa chỉ IP phải được đối chiếu với IP SAN, còn wildcard chỉ được áp dụng theo ranh giới nhãn và giới hạn mà giao thức cho phép. Khi bên xác minh giữ nguyên reference identity, chọn đúng loại SAN và kết hợp kiểm tra tên với chuỗi tin cậy, chứng chỉ mới chứng minh được đúng dịch vụ mà kết nối dự định truy cập.
