# Chẩn đoán lỗi định danh, mục đích, thời hạn và trạng thái thu hồi

Khi xác thực bằng chứng chỉ thất bại, thông báo tổng quát như “certificate invalid” thường chưa đủ để xác định nguyên nhân. Một chứng chỉ có thể có chữ ký hợp lệ nhưng tên không khớp dịch vụ, có thể còn trong thời hạn nhưng không được phép dùng cho mục đích hiện tại, hoặc có thể xây dựng được đường dẫn tin cậy nhưng đã bị thu hồi. Ngược lại, một lỗi truy vấn OCSP hay tải CRL không đồng nghĩa chứng chỉ đã bị thu hồi.

Để xử lý đúng, cần tách riêng bốn nhóm kiểm tra: **định danh (identity), mục đích sử dụng (purpose), thời hạn hiệu lực (validity period) và trạng thái thu hồi (revocation status)**. Trước các bước đó, hệ thống còn phải xây dựng và xác minh đường dẫn tới trust anchor được chấp nhận. Trong mTLS, mỗi bên có thể xác thực chứng chỉ của đối tác theo vai trò riêng, vì vậy phải xác định rõ bên nào đang từ chối chứng chỉ nào.

Bài học này đưa ra quy trình chẩn đoán theo lớp, cách đọc các dấu hiệu thường gặp, cách phân biệt lỗi dữ liệu với lỗi môi trường và cách thu thập bằng chứng để xử lý sự cố. Nội dung áp dụng cho xác thực chứng chỉ số nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Bắt đầu bằng cách xác định bên nào đang xác minh chứng chỉ nào

Trước khi đọc log, hãy xác định vai trò của kết nối:

- Với TLS một chiều, máy khách thường xác minh chứng chỉ máy chủ. Máy chủ có thể không xác minh danh tính máy khách ở tầng TLS.
- Với mutual TLS (mTLS), máy khách xác minh máy chủ và máy chủ xác minh máy khách. Hai hướng có thể dùng trust store, CA, mục đích và chính sách khác nhau.
- Khi TLS kết thúc tại proxy, proxy có thể là bên trực tiếp xác minh chứng chỉ máy khách; backend nhận assertion danh tính từ proxy theo một ranh giới tin cậy riêng.

Một lỗi “certificate rejected” ở máy khách thường liên quan đến chứng chỉ máy chủ. Một lỗi ở máy chủ trong mTLS thường liên quan đến chứng chỉ máy khách. Không nên thay trust store hoặc cấp lại chứng chỉ cho sai phía trước khi xác định được bên xác minh và chứng chỉ bị từ chối.

Ghi lại tối thiểu:

1. Thành phần ghi nhận lỗi: máy khách, máy chủ, proxy, gateway hay backend.
2. Vai trò của thành phần đó trong phiên TLS.
3. Chứng chỉ nào bị từ chối: máy chủ, máy khách hay CA trung gian.
4. Thời điểm xảy ra lỗi và liệu lỗi có xảy ra với mọi kết nối hay chỉ một số nút/máy khách.
5. Phiên bản TLS, phương thức xác thực và endpoint liên quan.
6. Sự kiện thay đổi gần nhất: gia hạn, thay khóa, thay CA, thay trust store, thu hồi hoặc thay cấu hình kiểm tra.

## 2. Quy trình xác thực chứng chỉ theo từng lớp

Một quy trình chẩn đoán hiệu quả cần giữ đúng thứ tự logic. Nếu đường dẫn không được tin cậy, chưa cần kết luận về tên hoặc quyền sử dụng. Khi đường dẫn đã đạt, mới phân tích các điều kiện tiếp theo.

```text
Chứng chỉ được trình trong kết nối
              │
              ▼
1. Xây dựng đường dẫn tới trust anchor
              │
              ├─ Không đạt → kiểm tra issuer, intermediate, trust store
              │
              ▼
2. Kiểm tra định danh mong đợi
              │
              ├─ Không khớp → kiểm tra SAN và tên đích
              │
              ▼
3. Kiểm tra mục đích và ràng buộc
              │
              ├─ Không phù hợp → kiểm tra KU, EKU, Basic Constraints
              │
              ▼
4. Kiểm tra thời hạn hiệu lực
              │
              ├─ Không hợp lệ → kiểm tra notBefore, notAfter và đồng hồ
              │
              ▼
5. Kiểm tra trạng thái thu hồi
              │
              ├─ Revoked → từ chối
              ├─ Unknown/unavailable → xử lý theo chính sách
              │
              ▼
6. Hoàn tất xác thực và tiếp tục kiểm tra cấp quyền
```

Đây là thứ tự chẩn đoán khái quát. Một thư viện có thể thực hiện một số kiểm tra theo thứ tự nội bộ khác hoặc gộp nhiều lỗi thành một mã lỗi. Điều quan trọng là thu thập đủ bằng chứng để phân loại nguyên nhân, không suy luận chỉ từ một thông báo chung.

## 3. Trước hết kiểm tra đường dẫn tin cậy

Trước khi chẩn đoán SAN, EKU, thời hạn hoặc thu hồi, xác nhận chứng chỉ có thể nối tới một trust anchor mà bên xác minh đã chấp nhận.

Kiểm tra:

- Chứng chỉ đích có đúng chứng chỉ dự kiến được trình không?
- Các chứng chỉ CA trung gian cần thiết có sẵn và đúng issuer không?
- Subject/Issuer và AKI/SKI có giúp xác định đúng CA phát hành không?
- Chữ ký trên từng chứng chỉ cấp dưới có xác minh được bằng khóa công khai của issuer tương ứng không?
- CA trung gian có `Basic Constraints` và `Key Usage` phù hợp với vai trò phát hành không?
- Trust anchor có nằm trong kho tin cậy được cấu hình cho đúng ứng dụng và đúng vai trò không?
- Có nhiều đường dẫn hoặc chứng chỉ cross-sign khiến các nút chọn kết quả khác nhau không?

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `unable to get issuer` hoặc thiếu CA trung gian | Thiếu chứng chỉ issuer hoặc nguồn phân phối không khả dụng | Kiểm tra chuỗi được gửi, kho intermediate và nguồn AIA được phép |
| `unknown CA` hoặc `untrusted root` | Trust anchor không có trong kho hoặc sai miền tin cậy | Kiểm tra trust store của đúng thành phần xác minh và chính sách CA |
| Chữ ký chứng chỉ không hợp lệ | Chứng chỉ sai, bị thay đổi hoặc dùng sai issuer | Kiểm tra chữ ký, AKI/SKI và nguồn phát hành |
| Chỉ một số nút gặp lỗi | Trust store, cache hoặc chuỗi chứng chỉ giữa các nút không đồng nhất | So sánh cấu hình và phiên bản dữ liệu tin cậy trên các nút |

Không thêm một root CA vào trust store chỉ để làm lỗi biến mất. Trước khi thay đổi điểm neo tin cậy, cần xác minh nguồn gốc CA, phạm vi phát hành và phê duyệt của miền quản trị.

## 4. Chẩn đoán lỗi định danh

Lỗi định danh xảy ra khi chứng chỉ đã được chấp nhận về mặt đường dẫn nhưng danh tính trong chứng chỉ không khớp với đối tượng mà bên xác minh mong đợi. Với chứng chỉ máy chủ TLS, danh tính mong đợi thường là tên DNS hoặc địa chỉ IP mà máy khách đang kết nối. Với chứng chỉ máy khách mTLS, danh tính có thể là một định danh dịch vụ, thiết bị hoặc principal theo hồ sơ của tổ chức.

### 4.1. Kiểm tra Subject Alternative Name

Subject Alternative Name (SAN) chứa các định danh có kiểu như `dNSName`, `iPAddress`, `rfc822Name` hoặc URI. Đối với xác minh danh tính dịch vụ TLS hiện đại, cần kiểm tra SAN phù hợp với loại tên đang xác minh.

Ví dụ:

| Đối tượng được xác minh | Loại SAN cần đối chiếu | Ví dụ giá trị |
|---|---|---|
| Tên máy chủ | `dNSName` | `api.example.org` |
| Địa chỉ IP | `iPAddress` | `192.0.2.10` |
| Định danh dịch vụ theo hồ sơ nội bộ | URI SAN hoặc loại định danh được quy định | `spiffe://example.org/ns/payments/sa/ledger` |
| Địa chỉ email | `rfc822Name` | `operator@example.org` |

Không so sánh một địa chỉ IP với `dNSName` chỉ vì chuỗi trông giống địa chỉ IP. Không dùng URI SAN thay cho DNS SAN khi giao thức yêu cầu xác minh tên DNS. Loại GeneralName phải phù hợp với loại danh tính đang được kiểm tra.

### 4.2. Kiểm tra tên đích thực tế

Một lỗi phổ biến là so sánh chứng chỉ với tên nội bộ hoặc địa chỉ của máy chủ backend trong khi máy khách kết nối tới tên công khai của proxy/load balancer. Cần xác định đúng reference identity mà ứng dụng dự định kết nối, sau đó so sánh theo quy tắc của giao thức.

Kiểm tra:

- Tên được người dùng hoặc cấu hình ứng dụng yêu cầu.
- Tên SNI được gửi trong TLS, nếu có.
- Tên endpoint mà ứng dụng dùng để xác minh chứng chỉ.
- Chứng chỉ được chọn bởi proxy hoặc máy chủ cho đúng virtual host.
- SAN có chứa đúng tên đích và đúng loại tên không.
- Quy tắc wildcard có được áp dụng đúng phạm vi không.

Wildcard không phải ký tự đại diện tùy ý cho mọi cấp tên miền. Cần tuân theo quy tắc so khớp tên được giao thức và hồ sơ chứng chỉ quy định; không tự mở rộng wildcard để chấp nhận tên nằm ngoài phạm vi.

### 4.3. Không dựa vào CN làm phương án cứu lỗi SAN

CN trong Subject DN từng được sử dụng rộng rãi cho tên máy chủ, nhưng không nên dùng CN làm phương án dự phòng khi SAN thiếu hoặc không khớp trong các triển khai xác minh dịch vụ hiện đại. Nếu SAN không đáp ứng reference identity, cần sửa chứng chỉ hoặc cấu hình tên đích theo thiết kế được phê duyệt.

Với mTLS, Subject DN hoặc CN có thể là dữ liệu mô tả, nhưng việc ánh xạ sang principal nên dựa trên định danh được CA xác minh và hồ sơ phát hành quy định rõ. Không dùng CN trùng lặp làm căn cứ duy nhất để gán quyền.

### 4.4. Phân biệt lỗi định danh với lỗi tin cậy

Một chứng chỉ có thể có SAN khớp nhưng vẫn bị từ chối vì CA không được tin cậy. Ngược lại, chứng chỉ có thể được CA tin cậy ký nhưng SAN không khớp tên đích. Hai tình huống này cần cách khắc phục khác nhau.

| Kết quả | Kết luận phù hợp |
|---|---|
| Đường dẫn hợp lệ, SAN không khớp | Lỗi định danh; cấp chứng chỉ đúng tên hoặc sửa cấu hình endpoint nếu cấu hình sai |
| SAN khớp, đường dẫn không tới trust anchor được chấp nhận | Lỗi tin cậy/đường dẫn; kiểm tra CA và trust store |
| SAN khớp, đường dẫn hợp lệ, EKU không phù hợp | Lỗi mục đích sử dụng |
| SAN khớp, đường dẫn hợp lệ, chứng chỉ hết hạn | Lỗi thời hạn |

## 5. Chẩn đoán lỗi mục đích sử dụng

Một chứng chỉ có thể hợp lệ về chữ ký và danh tính nhưng không được phép dùng cho thao tác hiện tại. Mục đích được xác định từ hồ sơ chứng chỉ, đặc biệt là Key Usage (KU), Extended Key Usage (EKU), Basic Constraints và chính sách của ứng dụng.

### 5.1. Key Usage

Key Usage giới hạn các thao tác được phép với khóa công khai. Các bit thường gặp gồm:

- `digitalSignature`: dùng cho chữ ký số theo phạm vi được phép.
- `keyEncipherment`: dùng trong một số cơ chế vận chuyển khóa theo giao thức.
- `keyAgreement`: dùng cho thỏa thuận khóa.
- `keyCertSign`: dùng để ký chứng chỉ cấp dưới khi chứng chỉ đóng vai trò CA.
- `cRLSign`: dùng để ký CRL.

Khi kiểm tra lỗi, cần đối chiếu thao tác thực tế với bit KU được đặt. Ví dụ, chứng chỉ CA được dùng để xác minh chứng chỉ cấp dưới cần quyền ký chứng chỉ phù hợp. Chứng chỉ máy khách dùng cho xác thực TLS thường cần khả năng ký số theo cơ chế xác thực được thương lượng.

Không nên kết luận một bit cụ thể luôn bắt buộc cho mọi phiên bản TLS và mọi bộ mật mã. Hãy đối chiếu với giao thức, thuật toán, hồ sơ cấp chứng chỉ và yêu cầu của thư viện đang dùng.

### 5.2. Extended Key Usage

EKU xác định các mục đích sử dụng mở rộng, thường gặp:

| EKU | OID | Ý nghĩa |
|---|---|---|
| `serverAuth` | `1.3.6.1.5.5.7.3.1` | Xác thực máy chủ TLS |
| `clientAuth` | `1.3.6.1.5.5.7.3.2` | Xác thực máy khách TLS |
| `codeSigning` | `1.3.6.1.5.5.7.3.3` | Ký mã |
| `emailProtection` | `1.3.6.1.5.5.7.3.4` | Bảo vệ email |

Nếu chứng chỉ được cấp cho `serverAuth` nhưng bị dùng làm chứng chỉ máy khách trong mTLS, hệ thống có thể từ chối do mục đích không phù hợp. Tương tự, chứng chỉ chỉ dành cho `clientAuth` không nên được dùng làm chứng chỉ máy chủ nếu hồ sơ và chính sách yêu cầu EKU máy chủ.

Khi EKU không xuất hiện, cách diễn giải phụ thuộc hồ sơ và chính sách áp dụng; không nên tự suy luận rằng mọi mục đích đều được phép hoặc mọi mục đích đều bị cấm. Hãy kiểm tra quy tắc cấp chứng chỉ và chính sách xác thực cụ thể.

### 5.3. Basic Constraints và mục đích CA

Nếu chứng chỉ đang được dùng như CA để xác minh chứng chỉ cấp dưới, kiểm tra `Basic Constraints` (`cA`) và KU `keyCertSign` cùng các ràng buộc liên quan. Chứng chỉ cuối (end-entity) không được dùng làm CA chỉ vì nó có chữ ký hợp lệ.

### 5.4. Kiểm tra hồ sơ phát hành và cấu hình ứng dụng

Lỗi mục đích có thể xuất phát từ:

- CA cấp nhầm profile chứng chỉ.
- Yêu cầu cấp chứng chỉ chọn sai loại template hoặc policy.
- Máy chủ đang dùng chứng chỉ máy khách thay vì chứng chỉ máy chủ.
- Proxy hoặc gateway chọn nhầm chứng chỉ khi có nhiều certificate/key pair.
- Ứng dụng yêu cầu mục đích khác với mục đích ghi trong chứng chỉ.
- EKU hoặc KU bị thiếu do cấu hình phát hành không đúng.

Không khắc phục bằng cách bỏ qua kiểm tra EKU/KU trong ứng dụng nếu chứng chỉ thực sự không được cấp cho mục đích đó. Cần cấp lại chứng chỉ theo profile đúng hoặc sửa cấu hình sử dụng nếu ứng dụng chọn sai vai trò.

## 6. Chẩn đoán lỗi thời hạn hiệu lực

Chứng chỉ X.509 có hai mốc thời gian chính:

- `notBefore`: thời điểm bắt đầu có hiệu lực.
- `notAfter`: thời điểm kết thúc hiệu lực.

Chứng chỉ chỉ nằm trong khoảng hiệu lực khi thời điểm xác minh đáp ứng các điều kiện theo chuẩn và chính sách. Một chứng chỉ chưa tới `notBefore` hoặc đã qua `notAfter` có thể bị từ chối dù chữ ký và tên đều đúng.

### 6.1. Kiểm tra đồng hồ của các thành phần

Đồng hồ sai là nguyên nhân phổ biến của lỗi “not yet valid” hoặc “expired”. Cần kiểm tra:

- Thời gian hệ thống trên máy khách.
- Thời gian hệ thống trên máy chủ hoặc proxy thực hiện xác minh.
- Đồng bộ thời gian với nguồn tin cậy và trạng thái đồng bộ gần nhất.
- Múi giờ và cách hiển thị thời gian trong log.
- Độ lệch đồng hồ giữa các nút trong cụm.
- Thời điểm thực tế của sự kiện so với `notBefore` và `notAfter`.

X.509 biểu diễn thời gian theo định dạng chuẩn UTC; log có thể hiển thị theo múi giờ địa phương. Khi so sánh, cần chuyển về cùng mốc thời gian thay vì so chuỗi hiển thị.

### 6.2. Kiểm tra toàn bộ chứng chỉ trên đường dẫn

Không chỉ kiểm tra chứng chỉ đích. Một CA trung gian hết hạn hoặc chưa có hiệu lực cũng có thể làm đường dẫn bị từ chối. Cần ghi nhận thời hạn của từng chứng chỉ trong đường dẫn và phân biệt chứng chỉ nào gây lỗi.

Trust anchor là đầu vào tin cậy được cấu hình và cách xử lý thời hạn của chứng chỉ root có thể phụ thuộc mô hình trust anchor và triển khai. Không nên áp dụng máy móc cùng một quy tắc cho mọi chứng chỉ root; hãy xem chính sách trust anchor và hành vi của bộ xác thực.

### 6.3. Lỗi do gia hạn và triển khai không đồng bộ

Một số nguyên nhân thường gặp:

- Chứng chỉ mới đã được cấp nhưng chưa được triển khai trên tất cả proxy hoặc máy chủ.
- Một nút vẫn trình chứng chỉ cũ đã hết hạn.
- Chứng chỉ mới có `notBefore` ở tương lai so với đồng hồ của một số máy khách.
- CA trung gian mới chưa được phân phối cùng chuỗi.
- Bộ nhớ đệm hoặc session resumption tiếp tục sử dụng trạng thái xác thực cũ theo chính sách.
- Hệ thống dùng nhiều kho chứng chỉ và chỉ một kho được cập nhật.

Hãy kiểm tra chứng chỉ thực tế được trình trên từng điểm kết thúc TLS thay vì chỉ kiểm tra tệp đã cài đặt trên một máy.

## 7. Chẩn đoán trạng thái thu hồi

Thu hồi là cơ chế để CA hoặc cơ quan phát hành đánh dấu chứng chỉ không còn được chấp nhận trước thời điểm `notAfter`. Một chứng chỉ có thể còn thời hạn nhưng đã bị thu hồi vì khóa riêng bị lộ, cấp sai, thay đổi quyền hoặc lý do khác.

Các cơ chế phổ biến:

- **CRL (Certificate Revocation List):** danh sách chứng chỉ bị thu hồi do CA phát hành và ký.
- **OCSP (Online Certificate Status Protocol):** truy vấn trạng thái của một chứng chỉ cụ thể tới responder.
- **OCSP stapling:** bên trình chứng chỉ chuyển kèm phản hồi OCSP được responder ký để bên xác minh kiểm tra.

Trạng thái cần phân biệt:

| Trạng thái | Ý nghĩa | Cách xử lý khái quát |
|---|---|---|
| `good` | Responder cho biết chứng chỉ không bị thu hồi trong phạm vi phản hồi | Tiếp tục các kiểm tra khác; `good` không thay thế xác minh chuỗi, tên, mục đích và thời hạn |
| `revoked` | Chứng chỉ đã bị thu hồi | Từ chối theo chính sách; điều tra nguyên nhân và phạm vi ảnh hưởng |
| `unknown` | Responder không xác định được trạng thái chứng chỉ | Xử lý theo chính sách; không diễn giải thành `good` |
| Không truy cập được responder/CRL | Không lấy được bằng chứng trạng thái do lỗi mạng, DNS, timeout hoặc nguồn dữ liệu | Phân biệt lỗi khả dụng với trạng thái thu hồi; áp dụng fail-open/fail-closed chỉ theo chính sách đã phê duyệt |

Không được gộp `unknown`, timeout hoặc không có dữ liệu thành `good`. Cũng không được diễn giải `revoked` thành lỗi mạng có thể bỏ qua.

## 8. Kiểm tra OCSP

OCSP cho phép bên xác minh hỏi responder về trạng thái chứng chỉ. Để chẩn đoán lỗi, cần kiểm tra cả chứng chỉ được hỏi lẫn phản hồi nhận được.

Các bước:

1. Xác định OCSP responder được chỉ ra trong thông tin AIA của chứng chỉ, nếu có.
2. Kiểm tra thành phần xác minh có thể phân giải tên và kết nối tới responder không.
3. Kiểm tra phản hồi có tương ứng đúng issuer và serial của chứng chỉ đang xác minh không.
4. Xác minh chữ ký phản hồi bằng chứng chỉ responder được tin cậy theo quy tắc OCSP.
5. Kiểm tra thời điểm `thisUpdate`, `nextUpdate` và các điều kiện thời gian liên quan.
6. Kiểm tra trạng thái trả về là `good`, `revoked` hay `unknown`.
7. Nếu có OCSP stapling, kiểm tra phản hồi được gửi kèm có còn hợp lệ và đúng chứng chỉ không.

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không kết nối được responder | DNS, firewall, proxy, route hoặc responder ngừng hoạt động | Kiểm tra đường mạng từ đúng thành phần xác minh và trạng thái dịch vụ responder |
| Timeout ngẫu nhiên | Tải cao, độ trễ, giới hạn kết nối hoặc lỗi mạng | Đối chiếu thời điểm, tần suất và tình trạng responder; tránh tăng timeout vô hạn |
| Chữ ký phản hồi không hợp lệ | Phản hồi giả, chứng chỉ responder sai hoặc chuỗi responder không được chấp nhận | Xác minh chữ ký, issuer của responder và quyền ký OCSP |
| Phản hồi không khớp serial/issuer | Cache sai, truy vấn sai chứng chỉ hoặc lỗi ghép dữ liệu | Kiểm tra CertID và ánh xạ request-response |
| `unknown` | Responder không có dữ liệu hoặc không quản lý issuer/chứng chỉ đó | Kiểm tra CA, kho trạng thái và cấu hình phát hành |
| Phản hồi quá cũ | Cache hoặc responder không cập nhật | Kiểm tra `thisUpdate`, `nextUpdate`, cache và đồng hồ |
| Stapling bị từ chối | Phản hồi hết hạn, sai chứng chỉ hoặc không xác minh được | Kiểm tra quá trình lấy, làm mới và gắn phản hồi với chứng chỉ máy chủ |

Không nên bỏ qua xác minh chữ ký OCSP chỉ vì responder nằm trong mạng nội bộ. Phản hồi trạng thái là dữ liệu mật mã cần xác minh nguồn gốc và tính mới.

## 9. Kiểm tra CRL

CRL là danh sách được CA ký, chứa serial của các chứng chỉ bị thu hồi và thông tin liên quan. Khi kiểm tra CRL, cần xác minh:

- CRL được phát hành bởi đúng CA có thẩm quyền.
- Chữ ký CRL hợp lệ theo khóa công khai được chấp nhận.
- CRL phù hợp với issuer và phạm vi chứng chỉ cần kiểm tra.
- `thisUpdate` và `nextUpdate` phù hợp với thời điểm xác minh.
- Serial của chứng chỉ có xuất hiện trong danh sách thu hồi không.
- Nếu có phân mảnh, delta CRL hoặc indirect CRL, bộ xác minh có hỗ trợ và kết hợp đúng theo chính sách không.

Một số dấu hiệu vận hành:

| Dấu hiệu | Nguyên nhân có thể |
|---|---|
| Không tải được CRL | URL phân phối, DNS, firewall hoặc máy chủ phân phối có vấn đề |
| CRL đã hết hạn | Lịch phát hành hoặc cập nhật không đáp ứng; cache giữ bản cũ |
| Chữ ký CRL sai | Tải nhầm CRL, dữ liệu bị thay đổi hoặc dùng sai issuer |
| Serial bị đánh dấu thu hồi | Chứng chỉ đã bị thu hồi; cần xem lý do và thời điểm thu hồi |
| CRL quá lớn hoặc xử lý chậm | Phạm vi CA lớn, phân phối không phù hợp hoặc thiếu hỗ trợ cấu trúc CRL |
| Các nút có kết quả khác nhau | Cache CRL, thời điểm tải hoặc cấu hình nguồn không đồng nhất |

Không sửa CRL, loại bỏ serial hoặc thay nguồn CRL bằng dữ liệu không được CA ký để làm cho chứng chỉ được chấp nhận. Nếu CRL bị lỗi, cần khôi phục nguồn phân phối hoặc quy trình phát hành hợp lệ.

## 10. Phân biệt `revoked` với `unknown` và lỗi không truy cập được

Đây là một trong những phân biệt quan trọng nhất khi xử lý sự cố:

- `revoked` là kết quả trạng thái phủ định rõ ràng. Chứng chỉ không được tiếp tục chấp nhận theo chính sách.
- `unknown` nghĩa là nguồn trạng thái không xác định được chứng chỉ. Đây không phải xác nhận chứng chỉ tốt.
- Timeout hoặc lỗi mạng nghĩa là hệ thống chưa lấy được dữ liệu trạng thái. Nó không chứng minh chứng chỉ tốt hay bị thu hồi.

Chính sách có thể định nghĩa fail-closed hoặc fail-open cho tình huống không thể lấy trạng thái, tùy mức rủi ro và yêu cầu nghiệp vụ. Tuy nhiên:

- Fail-closed từ chối khi không thể có bằng chứng trạng thái cần thiết; tăng mức bảo đảm nhưng có thể ảnh hưởng tính sẵn sàng.
- Fail-open có thể cho phép tiếp tục trong điều kiện giới hạn khi nguồn trạng thái không khả dụng; điều này tạo rủi ro chấp nhận chứng chỉ đã bị thu hồi mà chưa biết.
- Một kết quả `revoked` không được biến thành fail-open chỉ vì hệ thống muốn duy trì dịch vụ.
- Nếu dùng fail-open, phải có phạm vi, thời gian, loại giao dịch và kiểm soát bù được phê duyệt rõ ràng.

Không nên thay đổi chế độ fail-open/fail-closed trong lúc sự cố chỉ để loại bỏ cảnh báo. Cần xác định chính sách đã phê duyệt và ghi nhận quyết định vận hành.

## 11. Cache, độ mới dữ liệu và khác biệt giữa các nút

OCSP response và CRL có thể được cache để giảm truy vấn. Cache cải thiện hiệu năng nhưng có thể khiến các nút đưa ra kết quả khác nhau nếu dữ liệu được làm mới không đồng bộ.

Kiểm tra:

- Tuổi của OCSP response hoặc CRL đang được sử dụng.
- Thời điểm `thisUpdate` và `nextUpdate`.
- Chính sách thời gian cache và cách xử lý khi hết hạn.
- Cache có phân biệt issuer, serial, loại phản hồi và môi trường không.
- Các nút có dùng cùng nguồn dữ liệu và cùng trust store không.
- Có sự kiện thu hồi mới nhưng một số nút chưa nhận được bản cập nhật không.
- Session resumption hoặc kết nối TLS đang mở có đang kế thừa trạng thái xác thực cũ theo chính sách không.

Khi một chứng chỉ vừa bị thu hồi, thời gian lan truyền trạng thái phụ thuộc CA, responder, lịch CRL, cache và chính sách xác minh. Nếu cần vô hiệu hóa khẩn cấp, phải xác định cơ chế cập nhật trạng thái và xử lý cả phiên hoặc ticket cũ, không chỉ chờ cache hết hạn một cách không kiểm soát.

## 12. Kiểm tra log và thu thập bằng chứng

Thông báo lỗi từ thư viện có thể khác nhau. Nên thu thập bằng chứng theo nhóm thay vì phụ thuộc vào một chuỗi lỗi cụ thể.

### 12.1. Thông tin chứng chỉ

- Fingerprint của chứng chỉ đang được trình.
- Subject, Issuer, serial number và SAN cần thiết cho chẩn đoán.
- `notBefore` và `notAfter`.
- Key Usage, EKU và Basic Constraints liên quan.
- Chuỗi chứng chỉ thực tế nhận được và đường dẫn được chọn.
- Trust anchor được dùng trong lần xác minh.

### 12.2. Thông tin môi trường

- Thành phần thực hiện xác minh và vai trò TLS của nó.
- Thời gian UTC tại thành phần đó và tình trạng đồng bộ đồng hồ.
- Phiên bản ứng dụng, thư viện xác thực và cấu hình trust store.
- Nút hoặc vùng triển khai xảy ra lỗi.
- SNI, reference identity và endpoint thực tế.
- Kết quả OCSP/CRL, thời điểm cập nhật và lỗi truy cập nguồn trạng thái.

### 12.3. Bảo vệ dữ liệu trong log

Chứng chỉ công khai không chứa khóa riêng, nhưng Subject/SAN có thể chứa thông tin cá nhân hoặc tên nội bộ. Chỉ ghi những trường cần cho điều tra, giới hạn quyền truy cập log và thời hạn lưu giữ. Không ghi khóa riêng, mật khẩu, token bí mật hoặc dữ liệu xác thực có thể tái sử dụng. Nếu cần đối chiếu chứng chỉ, fingerprint thường đủ để tham chiếu chính xác mà không phải sao chép toàn bộ dữ liệu vào log.

## 13. Quy trình chẩn đoán thực tế theo thứ tự

Khi nhận được sự cố xác thực chứng chỉ, có thể thực hiện quy trình sau:

1. **Khoanh vùng vai trò:** xác định ai đang xác minh chứng chỉ của ai và lỗi xuất hiện ở client, server, proxy hay backend.
2. **Thu thập chứng chỉ thực tế:** lấy fingerprint, issuer, serial và chuỗi được trình từ đúng điểm kết thúc TLS.
3. **Kiểm tra đường dẫn:** xác nhận intermediate, chữ ký và trust anchor phù hợp.
4. **Kiểm tra định danh:** so sánh reference identity với SAN đúng loại; xác minh SNI và chứng chỉ được chọn.
5. **Kiểm tra mục đích:** đối chiếu KU, EKU, Basic Constraints và profile chứng chỉ với vai trò đang dùng.
6. **Kiểm tra thời hạn:** so `notBefore`/`notAfter` của từng chứng chỉ liên quan với thời gian UTC của thành phần xác minh.
7. **Kiểm tra thu hồi:** xác định cơ chế OCSP/CRL, trạng thái nhận được, chữ ký phản hồi và độ mới dữ liệu.
8. **Kiểm tra môi trường:** DNS, mạng, proxy, cache, trust store và sự đồng nhất giữa các nút.
9. **Đối chiếu thay đổi:** xem có gia hạn, rekey, chuyển CA, thu hồi hoặc thay cấu hình gần thời điểm lỗi không.
10. **Sửa đúng nguyên nhân:** cấp lại chứng chỉ đúng profile, sửa tên đích, phân phối intermediate, cập nhật trust store hoặc khôi phục dịch vụ trạng thái theo quy trình được phê duyệt.
11. **Kiểm thử lại:** xác minh cả đường thành công và các trường hợp phải bị từ chối.
12. **Theo dõi sau khắc phục:** xác nhận các nút đều dùng cùng cấu hình và không còn kết quả cũ trong cache hoặc phiên ngoài chính sách.

Không tắt xác minh chứng chỉ, bỏ qua lỗi tên, vô hiệu hóa kiểm tra EKU/KU hoặc chấp nhận mọi trạng thái thu hồi để làm kết nối hoạt động trở lại. Nếu cần biện pháp giảm tác động tạm thời, phải theo chính sách ứng phó sự cố được phê duyệt và có giới hạn rõ ràng.

## 14. Bảng tra cứu nhanh theo triệu chứng

| Triệu chứng | Nhóm cần kiểm tra đầu tiên | Bằng chứng nên lấy |
|---|---|---|
| Tên máy chủ không khớp | Định danh | Reference identity, SNI, SAN và chứng chỉ được trình |
| Chứng chỉ hợp lệ nhưng bị từ chối khi dùng cho mTLS | Mục đích | KU, EKU, profile chứng chỉ và chính sách CA cho clientAuth |
| `not yet valid` | Thời hạn/đồng hồ | notBefore và thời gian UTC của bên xác minh |
| `expired` | Thời hạn/triển khai | notAfter của leaf/intermediate và fingerprint trên từng nút |
| `revoked` | Trạng thái thu hồi | Serial, issuer, nguồn OCSP/CRL, thời điểm và reason nếu có |
| `unknown` | Nguồn trạng thái | CertID, issuer quản lý, responder và cấu hình CA |
| OCSP timeout | Mạng/khả dụng | DNS, route, firewall, proxy, thời gian phản hồi và tình trạng responder |
| CRL stale | Cache/phân phối | thisUpdate, nextUpdate, lịch phát hành và cache từng nút |
| Chỉ một số máy khách gặp lỗi | Khác biệt cấu hình | Trust store, đồng hồ, phiên bản thư viện và cache phía máy khách |
| Chỉ một số backend gặp lỗi | Khác biệt triển khai | Chứng chỉ được trình, trust store và trạng thái OCSP/CRL trên từng nút |
| Sau gia hạn vẫn gặp lỗi | Triển khai không đồng bộ | Chứng chỉ mới/cũ trên mọi endpoint, intermediate và ticket phiên |

## 15. Ví dụ chẩn đoán tổng hợp

### 15.1. Chứng chỉ máy chủ được tin cậy nhưng tên không khớp

Máy khách kết nối tới `api.example.org`. Chứng chỉ có đường dẫn hợp lệ tới CA được tin cậy, còn thời hạn và trạng thái thu hồi là `good`, nhưng SAN chỉ chứa `internal-api.example.org`.

Kết luận: đây là lỗi định danh. Không cần thêm CA vào trust store hoặc tắt kiểm tra tên. Cần cấp chứng chỉ có SAN đúng tên dịch vụ mà máy khách xác minh, hoặc sửa cấu hình kết nối nếu máy khách đang dùng nhầm tên.

### 15.2. Chứng chỉ mTLS có chuỗi hợp lệ nhưng EKU không phù hợp

Máy chủ yêu cầu chứng chỉ máy khách. Chứng chỉ được CA nội bộ ký và còn thời hạn, nhưng EKU chỉ cho phép `serverAuth`.

Kết luận: chứng chỉ không phù hợp mục đích xác thực máy khách theo chính sách. Cần cấp chứng chỉ theo profile `clientAuth` thích hợp hoặc sửa cấu hình nếu hệ thống đang trình nhầm chứng chỉ máy chủ.

### 15.3. Chứng chỉ còn hạn nhưng OCSP báo revoked

Chứng chỉ có `notAfter` ở tương lai, SAN và EKU đều phù hợp, nhưng OCSP response hợp lệ chỉ ra trạng thái `revoked`.

Kết luận: từ chối chứng chỉ theo chính sách. Xác định lý do và thời điểm thu hồi, phạm vi hệ thống dùng chứng chỉ, thay khóa nếu cần và triển khai chứng chỉ mới sau khi xử lý nguyên nhân. Không bỏ qua trạng thái thu hồi chỉ vì chứng chỉ chưa hết hạn.

### 15.4. Một số nút báo unknown, một số nút báo good

Các nút dùng cùng chứng chỉ nhưng kết quả OCSP khác nhau. Một nhóm đang dùng response cache cũ, nhóm khác truy vấn responder mới.

Kết luận: đây là vấn đề độ mới hoặc tính nhất quán trạng thái. So sánh `thisUpdate`, `nextUpdate`, cache và đường mạng. Đồng bộ cơ chế làm mới và xử lý phản hồi theo chính sách thống nhất; không chọn kết quả `good` chỉ vì nó thuận tiện hơn.

## 16. Kiểm thử hồi quy sau khi khắc phục

Sau khi sửa lỗi, cần xác minh cả trường hợp hợp lệ và trường hợp phải từ chối:

| Trường hợp | Kết quả mong đợi |
|---|---|
| SAN khớp đúng reference identity và đường dẫn hợp lệ | Tiếp tục nếu các kiểm tra khác đạt |
| SAN thiếu hoặc không khớp | Từ chối xác thực danh tính |
| Chứng chỉ máy chủ có EKU không phù hợp | Từ chối mục đích sử dụng |
| Chứng chỉ máy khách mTLS có EKU không phù hợp | Từ chối theo chính sách xác thực máy khách |
| Chứng chỉ chưa tới `notBefore` | Từ chối tại thời điểm kiểm tra |
| Chứng chỉ đã qua `notAfter` | Từ chối tại thời điểm kiểm tra |
| Đồng hồ lệch làm sai kết quả thời hạn | Phát hiện và sửa đồng bộ thời gian; không nới kiểm tra vô hạn |
| OCSP trả `revoked` | Từ chối |
| OCSP trả `unknown` | Xử lý theo chính sách unknown, không đổi thành good |
| OCSP responder timeout | Áp dụng chính sách availability đã phê duyệt và ghi nhận lỗi nguồn trạng thái |
| CRL hết hạn hoặc chữ ký không hợp lệ | Không dùng CRL đó làm bằng chứng trạng thái hợp lệ |
| Các nút có cache khác nhau | Đồng bộ dữ liệu và xác minh kết quả nhất quán |
| Chứng chỉ được gia hạn và triển khai đầy đủ | Full handshake dùng chứng chỉ mới và các kiểm tra đều đạt |

Kiểm thử cần chạy từ đúng phía xác minh và trên các nút thực tế. Một kiểm thử thành công tại máy quản trị không chứng minh tất cả máy khách, proxy và backend đang dùng cùng trust store hoặc nguồn trạng thái.

## 17. Danh sách rà soát vận hành

Khi xử lý lỗi định danh, mục đích, thời hạn hoặc thu hồi, hãy xác nhận:

- Đã xác định đúng thành phần xác minh và chứng chỉ bị từ chối.
- Đường dẫn chứng chỉ tới trust anchor được chấp nhận đã được kiểm tra.
- Reference identity và loại SAN cần kiểm tra được xác định rõ.
- Không dùng CN làm phương án dự phòng tùy tiện khi SAN không khớp.
- KU, EKU, Basic Constraints và profile chứng chỉ phù hợp với vai trò.
- notBefore/notAfter của các chứng chỉ liên quan được đối chiếu với đồng hồ UTC đáng tin cậy.
- Chứng chỉ thực tế được trình trên mọi nút đã được xác định bằng fingerprint.
- OCSP/CRL response được xác minh chữ ký, issuer, serial và độ mới.
- `revoked`, `unknown` và lỗi không truy cập được được phân biệt.
- Chính sách fail-open/fail-closed đã được phê duyệt và không bị thay đổi tùy tiện trong sự cố.
- Cache, session resumption và trạng thái giữa các nút được xem xét khi thu hồi hoặc thay chứng chỉ.
- Log đủ để điều tra nhưng không làm lộ khóa riêng hoặc bí mật xác thực.
- Sau khắc phục đã chạy kiểm thử hồi quy cho cả trường hợp chấp nhận và từ chối.

## 18. Nguyên tắc cần ghi nhớ

Lỗi xác thực chứng chỉ cần được phân loại theo đúng lớp. Định danh trả lời chứng chỉ có đại diện cho đúng đối tượng đang kết nối hay không; mục đích trả lời khóa/chứng chỉ có được phép dùng cho vai trò hiện tại hay không; thời hạn xác định chứng chỉ có hiệu lực tại thời điểm kiểm tra hay không; trạng thái thu hồi cho biết CA còn chấp nhận chứng chỉ hay đã vô hiệu hóa nó. Các kiểm tra này diễn ra sau hoặc cùng quá trình xác minh đường dẫn tin cậy, nhưng không thể thay thế lẫn nhau.

Khi chẩn đoán, hãy xác định đúng phía xác minh, thu thập chứng chỉ thực tế, kiểm tra SAN, KU/EKU, thời gian UTC và OCSP/CRL theo thứ tự. Phân biệt `revoked` với `unknown` và lỗi mạng; kiểm tra cache và sự khác biệt giữa các nút; sửa đúng chứng chỉ, cấu hình hoặc nguồn trạng thái. Không bỏ qua xác minh để làm kết nối thành công. Sau cùng, xác thực chứng chỉ chỉ xác nhận danh tính và trạng thái tin cậy; quyền truy cập vẫn cần được đánh giá riêng.

## Tài liệu chuẩn tham khảo

- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
- RFC 6960 — X.509 Internet Public Key Infrastructure Online Certificate Status Protocol (OCSP).
- RFC 9525 — Service Identity in TLS.
- RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3.
