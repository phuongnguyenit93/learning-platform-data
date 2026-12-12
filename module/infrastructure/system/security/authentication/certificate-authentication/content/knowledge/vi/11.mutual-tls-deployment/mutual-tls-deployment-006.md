# Danh sách CA gợi ý chọn chứng chỉ không thay thế chính sách cấp quyền

Trong xác thực TLS hai chiều (mutual TLS, mTLS), máy chủ có thể yêu cầu client trình chứng chỉ để chứng minh danh tính. Một client có thể quản lý nhiều chứng chỉ: chứng chỉ do CA công cộng cấp, chứng chỉ nội bộ, chứng chỉ dành cho thiết bị hoặc chứng chỉ thuộc các môi trường khác nhau. Để giúp client chọn chứng chỉ phù hợp, máy chủ có thể gửi danh sách tên CA được chấp nhận trong thông điệp yêu cầu chứng chỉ.

Danh sách này thường được biểu diễn qua phần mở rộng `certificate_authorities` trong `CertificateRequest`. Nó giúp client lọc và lựa chọn chứng chỉ có chuỗi phát hành phù hợp với yêu cầu của máy chủ. Tuy nhiên, việc một CA xuất hiện trong danh sách không chứng minh một chứng chỉ cụ thể hợp lệ, không xác minh danh tính chủ thể và không cấp quyền truy cập tài nguyên. Sau khi nhận chứng chỉ, máy chủ vẫn phải xác minh chuỗi, danh tính, trạng thái chủ thể và áp dụng chính sách cấp quyền riêng.

Bài học trình bày vai trò của danh sách CA trong mTLS, cách client sử dụng nó khi chọn chứng chỉ, cách máy chủ xác minh chứng chỉ nhận được và lý do phải tách xác thực khỏi cấp quyền. Nội dung thuộc phạm vi bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Bối cảnh: client có thể có nhiều chứng chỉ

Một client có thể đại diện cho nhiều danh tính hoặc mục đích. Ví dụ, cùng một thực thể có thể có:

- Chứng chỉ xác thực người dùng trong tổ chức.
- Chứng chỉ xác thực workload trong một namespace nội bộ.
- Chứng chỉ thiết bị được cấp bởi hệ thống quản lý thiết bị.
- Chứng chỉ dùng trong môi trường thử nghiệm.
- Chứng chỉ dùng cho một giao thức hoặc mục đích mật mã khác.

Khi máy chủ yêu cầu xác thực client, client cần chọn chứng chỉ phù hợp với yêu cầu hiện tại. Nếu gửi nhầm chứng chỉ, handshake có thể thất bại vì chứng chỉ không có mục đích phù hợp, chuỗi CA không được chấp nhận hoặc danh tính không khớp với chính sách máy chủ.

Máy chủ có thể gửi danh sách CA để chỉ ra những nhà phát hành mà nó dự kiến chấp nhận. Client dùng thông tin đó như một tín hiệu lựa chọn trước khi gửi `Certificate`. Danh sách giúp giảm khả năng client gửi chứng chỉ từ một miền PKI không liên quan, đặc biệt khi client có nhiều chứng chỉ.

### Luồng khái quát trong mTLS

```text
Client                                      Server
------                                      ------
ClientHello  ------------------------------->
                         <------------------- ServerHello
                         <------------------- Certificate (server)
                         <------------------- CertificateVerify
                         <------------------- Finished
                         <------------------- CertificateRequest

Certificate (client)  ---------------------->
CertificateVerify     ---------------------->
Finished              ---------------------->

Server xác minh chuỗi và danh tính client
Server kiểm tra trạng thái và chính sách cấp quyền
```

Sơ đồ chỉ minh họa vai trò của các thông điệp; thứ tự và các thông điệp cụ thể phụ thuộc phiên bản TLS, luồng xác thực và việc client authentication được yêu cầu ở thời điểm nào. Trong TLS 1.3, `CertificateRequest` được gửi trong handshake hoặc trong ngữ cảnh xác thực sau handshake được giao thức hỗ trợ. Điểm cốt lõi là danh sách CA được gửi trước khi client chọn và trình chứng chỉ.

## 2. `certificate_authorities` là gì?

Trong TLS, phần mở rộng `certificate_authorities` mang danh sách tên phân biệt (Distinguished Name, DN) của các CA mà bên yêu cầu chứng chỉ cho biết có thể chấp nhận. Trong mTLS, máy chủ có thể đưa phần mở rộng này vào `CertificateRequest` để client biết những CA nào phù hợp với chính sách xác thực của máy chủ.

Các tên CA trong danh sách thường được dùng để hỗ trợ lựa chọn chứng chỉ dựa trên quan hệ phát hành. Client có thể xem xét CA phát hành trực tiếp hoặc CA trong chuỗi chứng chỉ mà nó có thể gửi. Cách khớp chính xác phụ thuộc vào cấu trúc chuỗi, chứng chỉ sẵn có và quy tắc của giao thức.

### Danh sách này giúp client làm gì?

- Loại bỏ chứng chỉ có chuỗi phát hành không phù hợp với CA mà máy chủ nêu.
- Ưu tiên chứng chỉ thuộc miền PKI mà máy chủ dự kiến chấp nhận.
- Tránh gửi chứng chỉ không liên quan đến dịch vụ hoặc môi trường hiện tại.
- Giảm các lần thử handshake thất bại do chọn sai chứng chỉ.
- Hạn chế việc tiết lộ nhiều chứng chỉ không cần thiết trong một kết nối.

Danh sách là thông tin định hướng lựa chọn trong giao thức. Nó không phải là bằng chứng mật mã rằng CA có quyền xác thực mọi danh tính, cũng không phải một quyết định cấp quyền cho client.

### Danh sách chứa tên CA, không phải danh sách tài khoản được phép

Một Distinguished Name xác định tên của một CA trong cấu trúc chứng chỉ. Nó không liệt kê người dùng, workload, thiết bị hoặc vai trò được phép truy cập. Nếu một CA phát hành chứng chỉ cho nhiều nhóm chủ thể, chỉ dựa vào tên CA sẽ không phân biệt được các nhóm đó.

Ví dụ, một CA nội bộ có thể phát hành chứng chỉ cho cả nhân viên và máy chủ. Việc CA xuất hiện trong `certificate_authorities` không có nghĩa mọi nhân viên và mọi máy chủ do CA đó cấp đều được phép gọi một API quản trị. Máy chủ phải kiểm tra định danh cụ thể trong chứng chỉ, ánh xạ đến hồ sơ chủ thể và đánh giá quyền của hồ sơ đó.

## 3. Danh sách CA là tín hiệu lựa chọn, không phải Trust Store

Client nhận danh sách CA trong `CertificateRequest` không nên coi danh sách đó là một kho tin cậy mới để tự động cài đặt hoặc chấp nhận. Danh sách do peer gửi chỉ mô tả CA mà peer nêu trong yêu cầu. Client cần tiếp tục dùng chính sách tin cậy và kho chứng chỉ của mình để đánh giá chứng chỉ mà nó định trình.

Tương tự, máy chủ không thể dựa vào việc một CA có tên trong danh sách mà bỏ qua xác minh đường dẫn chứng chỉ. Máy chủ cần có trust anchor và chính sách xác thực được quản trị độc lập. Tên CA trong yêu cầu không thay thế khóa công khai của CA, chữ ký chứng chỉ, ràng buộc CA hoặc quy trình phân phối điểm neo tin cậy.

| Thành phần | Mục đích | Điều nó không chứng minh |
|---|---|---|
| Danh sách CA trong `CertificateRequest` | Hướng dẫn client chọn chứng chỉ có nhà phát hành/chuỗi phù hợp | Không chứng minh chứng chỉ cụ thể hợp lệ hoặc client có quyền truy cập |
| Trust Store của máy chủ | Chứa điểm neo và cơ sở tin cậy dùng để xác minh đường dẫn | Không xác định một mình tài khoản hoặc quyền nghiệp vụ của chủ thể |
| Chuỗi chứng chỉ client | Liên kết khóa công khai của client với CA trong đường dẫn | Không tự chứng minh client đang kiểm soát khóa riêng hoặc được cấp quyền |
| CertificateVerify | Chứng minh quyền sử dụng khóa riêng và ràng buộc với transcript handshake | Không tự chứng minh tài khoản còn hoạt động hoặc hành động được phép |
| Chính sách cấp quyền | Quyết định chủ thể được làm gì với tài nguyên nào | Không thay thế các bước xác minh mật mã trước đó |

### Tên CA không phải định danh mật mã duy nhất

DN là tên có cấu trúc, không phải bằng chứng chữ ký. Có thể tồn tại các CA khác nhau có tên DN giống nhau trong các miền PKI khác nhau. Vì vậy, không nên dùng một chuỗi DN đơn lẻ làm căn cứ duy nhất để tin cậy một CA. Việc xác minh phải dựa trên đường dẫn, khóa công khai, chữ ký, trust anchor và chính sách đã cấu hình.

Tên CA cũng có thể xuất hiện ở nhiều cấp trong đường dẫn. Client cần xem xét chuỗi chứng chỉ thực tế và khả năng xây dựng đường dẫn, thay vì chỉ tìm một trường tên trùng khớp rồi mặc định chứng chỉ phù hợp.

## 4. Cách client chọn chứng chỉ

Khi nhận `CertificateRequest`, client có thể có nhiều chứng chỉ và nhiều khóa riêng. Việc lựa chọn cần cân nhắc toàn bộ yêu cầu, không chỉ tên CA trong danh sách.

Các yếu tố thường cần xem xét:

1. Chứng chỉ có mục đích sử dụng phù hợp với xác thực client không?
2. Chứng chỉ có còn hiệu lực và không bị client biết là đã thu hồi không?
3. Chuỗi chứng chỉ có thể nối đến một CA được máy chủ nêu hoặc được chính sách xác định không?
4. Khóa công khai có tương thích với các signature scheme mà máy chủ hỗ trợ không?
5. Chứng chỉ có Key Usage và Extended Key Usage phù hợp không?
6. Danh tính trong chứng chỉ có thuộc đúng tổ chức, tenant, môi trường hoặc dịch vụ không?
7. Client có quyền sử dụng khóa riêng tương ứng trong phiên hiện tại không?
8. Chính sách cục bộ có cho phép tiết lộ chứng chỉ này cho máy chủ đang kết nối không?

### Ví dụ lựa chọn

Một client quản lý ba chứng chỉ:

| Chứng chỉ | Nhà phát hành | Mục đích | Phạm vi |
|---|---|---|---|
| C1 | CA nhân sự nội bộ | Xác thực người dùng | Nhân viên |
| C2 | CA workload nội bộ | Xác thực workload | Dịch vụ và workload |
| C3 | CA thử nghiệm | Kiểm thử | Môi trường cô lập |

Máy chủ dành cho workload gửi danh sách CA phù hợp với CA workload nội bộ. Client nên ưu tiên C2 nếu chứng chỉ, khóa và danh tính đều đáp ứng các điều kiện khác. C1 có thể có chuỗi đến một CA nội bộ khác và C3 thuộc môi trường thử nghiệm; chúng không nên được gửi chỉ vì cùng tồn tại trong kho chứng chỉ.

Nếu client không có chứng chỉ phù hợp, nó có thể gửi thông điệp `Certificate` rỗng trong các luồng mà giao thức cho phép. Máy chủ phải xử lý kết quả theo chính sách: có thể cho phép tiếp tục nếu xác thực client là tùy chọn, hoặc kết thúc handshake/không cấp quyền nếu xác thực là bắt buộc. Không được diễn giải việc không gửi chứng chỉ như một danh tính đã được xác thực.

## 5. Máy chủ phải xác minh gì sau khi nhận chứng chỉ?

Danh sách CA chỉ hỗ trợ lựa chọn trước khi client gửi chứng chỉ. Khi nhận được chứng chỉ, máy chủ phải thực hiện xác minh độc lập theo chính sách của mình.

### Xác minh chuỗi chứng chỉ

- Xác minh chữ ký của chứng chỉ client và từng CA trung gian.
- Xây dựng đường dẫn đến trust anchor được máy chủ chấp nhận.
- Kiểm tra thời hạn hiệu lực của các chứng chỉ liên quan.
- Kiểm tra Basic Constraints, Key Usage, Name Constraints và các ràng buộc khác.
- Kiểm tra thuật toán, loại khóa và độ mạnh theo chính sách.
- Kiểm tra trạng thái thu hồi theo yêu cầu.
- Xác minh mục đích sử dụng chứng chỉ phù hợp với client authentication.

Máy chủ không nên coi CA có tên trong danh sách là tự động đáng tin nếu đường dẫn thực tế không hợp lệ hoặc không kết thúc ở trust anchor được cấu hình. Nếu tổ chức muốn giới hạn chứng chỉ vào một tập CA cụ thể, giới hạn đó cần được thực thi trong cấu hình xác minh đường dẫn hoặc chính sách riêng.

### Xác minh CertificateVerify

Trong TLS, client cần chứng minh quyền sử dụng khóa riêng tương ứng với khóa công khai trong chứng chỉ. Máy chủ xác minh thông điệp `CertificateVerify` theo transcript handshake và signature scheme đã thương lượng. Việc client gửi được một chứng chỉ có chữ ký CA hợp lệ không chứng minh client đang giữ khóa riêng.

Nếu CertificateVerify sai hoặc không xuất hiện trong một luồng mà nó được yêu cầu, máy chủ không được coi client đã chứng minh quyền kiểm soát khóa. Việc kiểm tra chứng chỉ và việc kiểm tra CertificateVerify là hai bước khác nhau.

### Xác minh danh tính client

Sau khi xác minh chuỗi và quyền kiểm soát khóa, máy chủ cần đọc thuộc tính định danh theo profile, chẳng hạn URI, SAN hoặc mã định danh được tổ chức quản lý. Thuộc tính phải được ánh xạ đến một danh tính nội bộ duy nhất trong đúng tenant hoặc miền quản trị.

Không nên suy ra danh tính từ tên CA hoặc chỉ từ trường Subject. Cùng một CA có thể cấp chứng chỉ cho nhiều chủ thể; tên hiển thị có thể trùng hoặc thay đổi. Chính sách cần xác định thuộc tính nào là định danh chính, nguồn nào xác minh thuộc tính và cách xử lý khi thiếu hoặc có nhiều giá trị.

## 6. Vì sao danh sách CA không thay thế chính sách cấp quyền?

Xác thực trả lời “bên đang kết nối là ai và bằng chứng có đáng tin không?”. Cấp quyền trả lời “chủ thể này được phép thực hiện hành động nào trên tài nguyên nào?”. Hai câu hỏi phải được xử lý riêng.

Một client có thể:

- Có chứng chỉ được phát hành bởi CA nằm trong danh sách.
- Có chuỗi chứng chỉ hợp lệ đến trust anchor.
- Chứng minh quyền sử dụng khóa riêng bằng CertificateVerify.
- Có danh tính được ánh xạ chính xác.
- Có tài khoản đang hoạt động.

Nhưng client vẫn có thể không có quyền gọi một API, đọc dữ liệu của tenant khác hoặc thực hiện hành động quản trị. Việc có mặt trong danh sách CA không cấp vai trò, nhóm, quyền hoặc đặc quyền.

### Luồng quyết định đầy đủ

```text
Máy chủ gửi CertificateRequest
          |
          v
Danh sách CA hỗ trợ client chọn chứng chỉ
          |
          v
Client gửi Certificate và CertificateVerify
          |
          v
Máy chủ xác minh chuỗi và trust anchor
          |
          v
Máy chủ xác minh CertificateVerify
          |
          v
Máy chủ so khớp danh tính client
          |
          v
Kiểm tra trạng thái tài khoản/chủ thể
          |
          v
Chính sách cấp quyền đánh giá hành động/tài nguyên
          |
          v
Cho phép hoặc từ chối
```

Nếu bất kỳ bước xác thực bắt buộc nào thất bại, kết nối không được coi là đã xác thực bằng chứng chỉ. Nếu xác thực thành công nhưng chính sách cấp quyền từ chối, client vẫn không được phép thực hiện hành động.

## 7. Thiết kế chính sách cấp quyền sau mTLS

Sau khi xác thực client, máy chủ cần ánh xạ danh tính sang quyền theo chính sách hiện hành. Quyền có thể phụ thuộc vào:

- Định danh ổn định của người dùng, thiết bị hoặc workload.
- Tổ chức, tenant, namespace hoặc môi trường.
- Vai trò và nhóm được quản trị ở nguồn có thẩm quyền.
- Tài nguyên và hành động cụ thể đang được yêu cầu.
- Trạng thái tài khoản, thiết bị hoặc workload.
- Ngữ cảnh phiên, mức bảo đảm xác thực và điều kiện rủi ro.
- Thời hạn, phạm vi và mục đích của chứng chỉ.

### Nguyên tắc quyền tối thiểu

Chỉ cấp những quyền cần thiết cho nhiệm vụ. Một chứng chỉ workload được CA nội bộ cấp không nên mặc nhiên nhận quyền quản trị toàn bộ hệ thống. Một chứng chỉ người dùng hợp lệ không nên tự động được coi là thành viên của mọi nhóm. Quyền cần đến từ chính sách cấp quyền và dữ liệu danh tính có thẩm quyền.

### Ánh xạ danh tính không đồng nghĩa cấp quyền

Ánh xạ chứng chỉ đến một tài khoản chỉ xác định chủ thể nội bộ tương ứng. Sau đó, hệ thống vẫn cần kiểm tra tài khoản đang hoạt động và quyền cụ thể. Nếu ánh xạ dựa trên một thuộc tính không duy nhất hoặc một tên CA quá rộng, có thể gán nhầm chứng chỉ cho tài khoản khác.

Ví dụ, hai workload ở hai tenant cùng được một CA cấp chứng chỉ. Máy chủ cần xác minh namespace và tenant trong định danh, sau đó áp dụng quyền theo tenant. Không được cấp quyền chỉ vì CA phát hành là CA nội bộ đã được chấp nhận.

## 8. Quan hệ giữa danh sách CA và trust store của máy chủ

Danh sách CA gửi cho client và trust store dùng để xác minh ở máy chủ nên được quản lý nhất quán nhưng có chức năng khác nhau.

| Khía cạnh | Danh sách CA trong yêu cầu | Trust Store / chính sách xác minh máy chủ |
|---|---|---|
| Người sử dụng trực tiếp | Client chọn chứng chỉ | Máy chủ xác minh chuỗi client |
| Dữ liệu thường thể hiện | Tên DN của CA được nêu là chấp nhận | Điểm neo tin cậy và cấu hình xác minh |
| Thời điểm tác động | Trước khi client gửi chứng chỉ | Sau khi máy chủ nhận chứng chỉ và trong quá trình xác thực |
| Vai trò | Gợi ý hoặc biểu đạt CA mà máy chủ dự kiến chấp nhận | Quyết định đường dẫn nào thực sự được tin cậy |
| Có cấp quyền nghiệp vụ không? | Không | Không; cấp quyền là bước riêng |

Nếu danh sách CA và trust store không đồng bộ, client có thể chọn chứng chỉ mà máy chủ không xác minh được, hoặc bỏ qua chứng chỉ mà máy chủ thực tế có thể chấp nhận. Điều này gây lỗi tương thích, tăng số lần thử kết nối và tạo khó khăn khi chẩn đoán.

### Đồng bộ có kiểm soát

- Xác định các trust anchor được phép cho từng loại client và mục đích.
- Tạo danh sách CA phù hợp với tập chứng chỉ mà máy chủ thực sự có thể xác minh.
- Cập nhật danh sách khi CA được luân chuyển, thêm mới hoặc loại bỏ.
- Kiểm thử các chứng chỉ hợp lệ và không hợp lệ sau mỗi thay đổi.
- Theo dõi lỗi client không tìm được chứng chỉ phù hợp và lỗi máy chủ không xây dựng được đường dẫn.
- Không dùng danh sách CA để thay thế quy trình phê duyệt trust anchor.

Một danh sách CA có thể không thể hiện toàn bộ chính sách chi tiết như namespace, loại chủ thể, trạng thái tài khoản hoặc quyền nghiệp vụ. Những điều kiện đó cần được kiểm tra ở các lớp tương ứng.

## 9. CA trung gian, CA gốc và chuỗi chứng chỉ

Khi client chọn chứng chỉ, nó cần xem xét chuỗi có thể gửi và đường dẫn mà máy chủ có thể xây dựng. Một CA được liệt kê có thể là CA gốc hoặc một CA trung gian tùy cấu hình và cách tổ chức PKI. Client không nên chỉ kiểm tra Issuer của chứng chỉ chủ thể rồi bỏ qua các CA phía trên.

### Ví dụ chuỗi

```text
Chứng chỉ client
       |
       v
CA trung gian: Workload Issuing CA
       |
       v
CA gốc: Organization Root CA
       |
       v
Trust anchor được máy chủ cấu hình
```

Máy chủ có thể công bố tên CA mà nó chấp nhận để client chọn chứng chỉ có đường dẫn tương ứng. Tuy nhiên, máy chủ vẫn cần kiểm tra chữ ký và ràng buộc của từng chứng chỉ. Tên CA trùng trong danh sách không thay thế kiểm tra khóa công khai hoặc đường dẫn thực tế.

### Ký chéo và nhiều đường dẫn

Một CA trung gian có thể có nhiều chứng chỉ hoặc được ký chéo bởi các CA khác nhau. Cùng một chứng chỉ chủ thể có thể có nhiều đường dẫn ứng viên. Danh sách CA giúp client chọn chuỗi phù hợp với môi trường, nhưng máy chủ phải xác minh đường dẫn được chọn theo trust anchor và chính sách hiện tại.

Không nên chấp nhận một đường dẫn chỉ vì nó chứa tên DN xuất hiện trong danh sách. Cần kiểm tra đúng chữ ký, giới hạn CA, thời hạn, thuật toán, mục đích và điểm kết thúc tin cậy.

## 10. Danh sách CA có thể bị bỏ trống hoặc không được gửi

Không phải mọi yêu cầu chứng chỉ đều cung cấp danh sách CA cụ thể. Tùy phiên bản TLS và cấu hình, phần mở rộng có thể không xuất hiện hoặc danh sách có thể không cung cấp một bộ lọc hữu ích cho client.

Trong trường hợp không có danh sách:

- Client vẫn cần chọn chứng chỉ theo yêu cầu xác thực, signature scheme, mục đích và chính sách cục bộ.
- Máy chủ vẫn phải xác minh chứng chỉ theo trust store và chính sách của mình.
- Không được hiểu việc thiếu danh sách là máy chủ chấp nhận mọi CA.
- Không được hiểu việc client gửi chứng chỉ ngoài danh sách (nếu có danh sách) là tự động được cấp quyền.

Chính sách máy chủ cần xác định xác thực client có bắt buộc hay tùy chọn. Nếu bắt buộc mà client không trình chứng chỉ phù hợp, máy chủ phải từ chối hoàn tất xác thực hoặc từ chối hành động yêu cầu danh tính đã xác thực. Nếu tùy chọn, máy chủ có thể tiếp tục với một trạng thái chưa xác thực, nhưng không được cấp các quyền yêu cầu mTLS.

## 11. Khả năng tương thích và lựa chọn chứng chỉ

Danh sách CA chỉ là một yếu tố trong lựa chọn chứng chỉ. Một client có thể có chứng chỉ từ CA được nêu nhưng không dùng được vì khóa không tương thích với signature scheme, chứng chỉ không có EKU phù hợp, khóa riêng không khả dụng hoặc profile không đáp ứng yêu cầu.

Các nguyên nhân phổ biến khiến không có chứng chỉ phù hợp:

- Không có chứng chỉ từ CA hoặc chuỗi được máy chủ nêu.
- Chứng chỉ đã hết hạn hoặc client biết nó đã bị thu hồi.
- Chứng chỉ không cho phép xác thực client theo Key Usage/EKU.
- Loại khóa hoặc thuật toán chữ ký không tương thích với các scheme được hỗ trợ.
- Client không có quyền sử dụng khóa riêng hoặc thiết bị bảo vệ khóa không khả dụng.
- Chứng chỉ thuộc tenant, môi trường hoặc mục đích khác.
- Client không có đủ CA trung gian để tạo chuỗi mà máy chủ cần.

Máy chủ và client nên có quy trình chẩn đoán phân biệt các trường hợp này. Không nên giải quyết lỗi bằng cách chấp nhận mọi chứng chỉ hoặc tắt kiểm tra chuỗi.

## 12. Rủi ro khi dùng danh sách CA sai cách

| Lỗi thiết kế | Hậu quả có thể xảy ra | Biện pháp kiểm soát |
|---|---|---|
| Coi CA trong danh sách là quyền truy cập | Mọi chủ thể do CA đó cấp có thể bị gán quyền quá rộng | Ánh xạ danh tính và cấp quyền riêng |
| Chỉ kiểm tra tên DN của CA | CA khác có DN giống nhau có thể bị nhầm | Xác minh đường dẫn, chữ ký và trust anchor |
| Danh sách không khớp trust store | Client chọn chứng chỉ máy chủ không xác minh được hoặc bỏ lỡ chứng chỉ phù hợp | Đồng bộ cấu hình và kiểm thử hai phía |
| Đưa quá nhiều CA vào danh sách | Client có thể chọn chứng chỉ không đúng miền hoặc lộ thêm thông tin | Giới hạn theo dịch vụ, mục đích và môi trường |
| Danh sách quá hẹp hoặc lỗi thời | Client không tìm được chứng chỉ sau khi CA luân chuyển | Quản lý phiên bản và kế hoạch chuyển đổi CA |
| Bỏ qua EKU/KU | Chứng chỉ sai mục đích vẫn được sử dụng | Kiểm tra profile ở client và máy chủ |
| Không xác minh CertificateVerify | Chứng chỉ bị sao chép có thể được trình mà không có khóa riêng | Xác minh bằng chứng kiểm soát khóa trong handshake |
| Chỉ xác thực mà không cấp quyền | Chủ thể hợp lệ có thể truy cập tài nguyên ngoài phạm vi | Áp dụng authorization theo hành động và tài nguyên |
| Dùng một CA cho nhiều loại chủ thể mà không phân biệt | Người dùng, thiết bị và workload có thể bị gộp quyền | Ánh xạ theo định danh, namespace và loại chủ thể |
| Không xử lý chứng chỉ rỗng | Kết nối chưa xác thực bị xem như đã xác thực | Quy định rõ client authentication bắt buộc hay tùy chọn |

### Rủi ro tiết lộ thông tin nội bộ

Danh sách CA có thể tiết lộ tên tổ chức, cấu trúc CA nội bộ hoặc các miền PKI mà máy chủ sử dụng. Trong một số môi trường, thông tin này giúp người ngoài suy đoán cách tổ chức quản lý danh tính. Chỉ công bố những CA cần thiết cho mục đích lựa chọn chứng chỉ và cân nhắc tác động thông tin trước khi gửi danh sách rộng.

Danh sách lớn cũng làm tăng kích thước thông điệp và có thể ảnh hưởng đến tương thích hoặc hiệu năng. Cần giới hạn danh sách ở mức cần thiết, tránh đưa mọi CA trong toàn tổ chức vào mọi `CertificateRequest`.

## 13. Quản lý thay đổi khi CA được luân chuyển

Khi tổ chức thay CA, thêm CA mới hoặc loại bỏ CA cũ, cả danh sách CA gửi cho client và chính sách xác minh phía máy chủ cần được cập nhật theo kế hoạch.

Quy trình thay đổi có thể gồm:

1. Xác định dịch vụ, nhóm client và chứng chỉ phụ thuộc vào CA hiện tại.
2. Thẩm định và phê duyệt trust anchor hoặc CA mới theo quy trình quản trị PKI.
3. Cập nhật trust store và chính sách xác minh của máy chủ.
4. Cập nhật danh sách CA trong `CertificateRequest` để client có thể chọn chứng chỉ mới.
5. Phân phối chứng chỉ hoặc chuỗi mới đến các client qua kênh được kiểm soát.
6. Kiểm thử chứng chỉ mới, đường dẫn mới và các trường hợp chứng chỉ cũ.
7. Theo dõi tỷ lệ client đã chuyển đổi và lỗi lựa chọn chứng chỉ.
8. Kết thúc giai đoạn chuyển tiếp, loại bỏ CA cũ khỏi danh sách và trust store theo chính sách.

Không nên xóa CA cũ khỏi danh sách trước khi các client cần thiết đã có chứng chỉ mới, trừ khi CA cũ bị xâm phạm và phải bị ngừng tin cậy khẩn cấp. Ngược lại, cũng không nên giữ CA cũ vô thời hạn chỉ để tránh lỗi tương thích. Thời gian chuyển tiếp cần có giới hạn và người chịu trách nhiệm.

## 14. Ví dụ: API nội bộ dùng mTLS cho workload

Một API nội bộ chỉ cho phép workload đã đăng ký kết nối bằng mTLS. Tổ chức có CA dành cho workload và một CA khác dành cho người dùng. Máy chủ API gửi `CertificateRequest` với danh sách CA phù hợp với miền workload.

Client quản lý cả chứng chỉ workload và chứng chỉ người dùng. Dựa trên danh sách CA, client chọn chứng chỉ workload có EKU phù hợp và chuỗi phát hành tương ứng. Client gửi chứng chỉ cùng chuỗi trung gian cần thiết và tạo CertificateVerify bằng khóa riêng tương ứng.

Máy chủ thực hiện các bước:

1. Xác minh đường dẫn chứng chỉ đến trust anchor được phê duyệt cho workload.
2. Kiểm tra thời hạn, trạng thái thu hồi, KU/EKU và thuật toán.
3. Xác minh CertificateVerify để chứng minh client sử dụng được khóa riêng.
4. Đọc URI định danh workload và ánh xạ đến hồ sơ đăng ký.
5. Kiểm tra workload còn hoạt động và thuộc tenant được phép.
6. Đánh giá workload có quyền gọi API và hành động cụ thể hay không.

Nếu client gửi một chứng chỉ khác do CA workload cấp nhưng thuộc một workload không có quyền gọi API, máy chủ vẫn phải từ chối hành động. Nếu client gửi chứng chỉ người dùng từ CA không phù hợp, handshake có thể thất bại ở bước xác minh chuỗi hoặc mục đích. Nếu danh sách CA bị cấu hình quá rộng, client có thể chọn nhầm chứng chỉ; tuy nhiên, máy chủ vẫn phải từ chối nếu chứng chỉ không đạt các kiểm tra độc lập.

Ví dụ này cho thấy danh sách CA giúp client chọn đúng loại chứng chỉ, còn quyết định cuối cùng dựa trên chuỗi tin cậy, bằng chứng khóa, danh tính, trạng thái và quyền.

## 15. Quy trình chẩn đoán khi client không chọn được chứng chỉ

Khi client không gửi chứng chỉ hoặc gửi chứng chỉ không phù hợp, cần kiểm tra từng lớp:

1. Máy chủ có gửi `CertificateRequest` trong đúng luồng xác thực không?
2. `certificate_authorities` có xuất hiện không, và các DN trong danh sách có đúng với cấu hình dự kiến không?
3. Client có chứng chỉ nào thuộc chuỗi hoặc CA phù hợp không?
4. Chứng chỉ có còn hạn và có mục đích xác thực client phù hợp không?
5. Loại khóa và signature scheme có tương thích không?
6. Client có quyền sử dụng khóa riêng và có thể tạo CertificateVerify không?
7. Chuỗi chứng chỉ client gửi có đủ CA trung gian không?
8. Trust store và chính sách xác minh phía máy chủ có đồng bộ với danh sách CA không?
9. Máy chủ có đang yêu cầu xác thực bắt buộc hay tùy chọn?
10. Nếu chứng chỉ được chấp nhận ở TLS, ánh xạ danh tính và chính sách cấp quyền có từ chối vì lý do riêng không?

Thông báo lỗi cho người dùng có thể được tổng quát hóa, nhưng log quản trị nên phân biệt lỗi không có chứng chỉ phù hợp, lỗi chuỗi, lỗi CertificateVerify, sai danh tính và không đủ quyền. Không nên nới lỏng trust store hoặc cấp quyền rộng để che lỗi chọn chứng chỉ.

## 16. Ma trận kiểm thử

Kiểm thử cần chứng minh danh sách CA hỗ trợ lựa chọn nhưng không làm thay đổi các kiểm tra xác thực và cấp quyền bắt buộc.

| Tình huống | Kết quả mong đợi |
|---|---|
| Client có chứng chỉ từ CA được nêu, chuỗi hợp lệ và mục đích đúng | Client có thể chọn; máy chủ tiếp tục xác minh đầy đủ |
| CA có tên trong danh sách nhưng chứng chỉ hết hạn | Máy chủ từ chối chứng chỉ |
| CA có tên trong danh sách nhưng chữ ký chuỗi không hợp lệ | Máy chủ từ chối |
| Chứng chỉ đúng CA nhưng sai EKU | Từ chối theo chính sách mục đích |
| Chứng chỉ đúng CA và hợp lệ nhưng danh tính không thuộc tenant dự kiến | Từ chối ánh xạ hoặc xác thực theo chính sách |
| Client có chứng chỉ từ CA không nằm trong danh sách | Client lựa chọn theo tín hiệu và chính sách; máy chủ quyết định theo trust store và chính sách thực tế, không cấp quyền tự động |
| DN của CA trùng nhưng khóa/đường dẫn khác | Chỉ chấp nhận đường dẫn được trust store xác minh |
| Client không có chứng chỉ phù hợp | Xử lý theo chính sách client authentication bắt buộc hay tùy chọn |
| CertificateVerify sai | Từ chối bằng chứng kiểm soát khóa |
| Chứng chỉ hợp lệ và danh tính đúng nhưng tài khoản bị khóa | Từ chối theo trạng thái chủ thể |
| Chứng chỉ hợp lệ và tài khoản hoạt động nhưng không có quyền API | Từ chối ở bước cấp quyền |
| Danh sách CA không đồng bộ sau luân chuyển CA | Phát hiện qua kiểm thử tương thích và log lựa chọn chứng chỉ |
| Danh sách chứa CA thử nghiệm trong môi trường sản xuất | Cấu hình bị phát hiện và điều chỉnh theo chính sách |

### Kiểm thử quyền truy cập riêng biệt

Một bài kiểm thử quan trọng là dùng hai client có chứng chỉ đều được phát hành bởi cùng CA và đều vượt qua xác minh TLS. Client A được cấp quyền đọc một tài nguyên; client B không có quyền đó. Kết quả đúng là cả hai có thể xác thực nếu chứng chỉ và danh tính hợp lệ, nhưng chỉ A được phép thực hiện hành động. Điều này chứng minh hệ thống không dùng tên CA làm quyết định cấp quyền.

## 17. Bảng kiểm thiết kế và vận hành

Trước khi sử dụng danh sách CA trong mTLS, hãy xác nhận:

1. Xác định rõ mục đích của danh sách trong `CertificateRequest` là hỗ trợ client chọn chứng chỉ.
2. Danh sách chỉ chứa CA cần thiết cho dịch vụ, mục đích và môi trường hiện tại.
3. Client không tự thêm CA trong danh sách vào trust store chỉ vì nhận được yêu cầu.
4. Máy chủ có trust anchor và chính sách xác minh được quản lý độc lập.
5. Đường dẫn, chữ ký, thời hạn, thuật toán, KU/EKU và trạng thái thu hồi được kiểm tra.
6. CertificateVerify được xác minh để chứng minh quyền sử dụng khóa riêng.
7. Danh tính trong chứng chỉ được ánh xạ theo thuộc tính và namespace có thẩm quyền.
8. Trạng thái tài khoản, thiết bị hoặc workload được kiểm tra khi chính sách yêu cầu.
9. Quyền truy cập được quyết định riêng theo hành động, tài nguyên và ngữ cảnh.
10. Quy tắc khi không có chứng chỉ phù hợp hoặc chứng chỉ rỗng được xác định rõ.
11. Danh sách CA và trust store được cập nhật đồng bộ khi CA thay đổi.
12. Có kiểm thử trường hợp cùng CA nhưng quyền khác nhau.
13. Có log phân biệt lỗi lựa chọn chứng chỉ, lỗi chuỗi, lỗi danh tính và lỗi cấp quyền.
14. Danh sách không tiết lộ thông tin CA nội bộ vượt quá nhu cầu và không quá lớn.

## 18. Những điều cần ghi nhớ

Danh sách CA trong `CertificateRequest` giúp client xác định chứng chỉ nào có chuỗi phát hành phù hợp với CA mà máy chủ nêu. Nó hỗ trợ lựa chọn chứng chỉ trong mTLS, đặc biệt khi client có nhiều chứng chỉ cho các danh tính hoặc mục đích khác nhau. Danh sách này không phải trust store, không phải bằng chứng chữ ký, không xác minh quyền kiểm soát khóa riêng và không liệt kê tài khoản được phép truy cập.

Máy chủ vẫn phải xác minh đường dẫn đến trust anchor được quản lý độc lập, kiểm tra mục đích, thời hạn, trạng thái thu hồi và CertificateVerify; sau đó so khớp danh tính client với hồ sơ có thẩm quyền. Ngay cả khi tất cả bước xác thực thành công, chính sách cấp quyền vẫn phải quyết định client được phép thực hiện hành động nào trên tài nguyên nào.

Quản lý tốt cần giữ danh sách CA và trust store nhất quán, giới hạn danh sách theo mục đích, cập nhật khi CA luân chuyển và kiểm thử các trường hợp cùng CA nhưng quyền khác nhau. Cách tách biệt lựa chọn chứng chỉ, xác thực và cấp quyền giúp mTLS xác định đúng chủ thể mà không biến một tín hiệu về CA thành quyền truy cập quá rộng.
