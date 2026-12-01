# Kiểm tra khi LDAP chậm, lỗi hoặc không sẵn sàng

Khi Keycloak sử dụng LDAP hoặc Active Directory để federation người dùng, độ ổn định của đường đăng nhập phụ thuộc vào cả Keycloak, mạng và nguồn thư mục. Một lần kiểm tra kết nối thành công chỉ chứng minh hệ thống hoạt động tại thời điểm đó. Nó chưa cho biết chuyện gì xảy ra khi LDAP phản hồi sau vài giây, chỉ một directory server bị lỗi hoặc kết nối đang dùng trong pool trở nên không hợp lệ.

Bài học hướng dẫn thiết kế và thực hiện kiểm thử những tình huống đó. Kết quả cần đạt là bằng chứng rằng hệ thống thất bại có kiểm soát, bảo vệ thông tin xác thực, không cấp quyền sai và phục hồi được mà không gây quá tải nguồn thư mục. Các nguyên tắc áp dụng cho Keycloak độc lập với ngôn ngữ hoặc framework của ứng dụng phía sau.

## 1. Mục tiêu kiểm thử phải bao gồm cả bảo mật và khả năng phục vụ

Một cấu hình có thể an toàn nhưng gây treo yêu cầu quá lâu. Một cấu hình khác có thể trả kết quả nhanh nhưng âm thầm bỏ qua bước kiểm tra cần thiết. Vì vậy, cần đánh giá đồng thời bốn mặt:

| Mặt đánh giá | Câu hỏi cần trả lời |
|---|---|
| Tính đúng của xác thực | Người chưa được xác thực có bị từ chối khi không kiểm tra được credential không? |
| Tính đúng của phân quyền | Thiếu nhóm hoặc thuộc tính có dẫn đến quyền mặc định quá rộng không? |
| Tài nguyên và độ trễ | Một sự cố LDAP có giữ quá nhiều kết nối, tác vụ hoặc yêu cầu chờ không? |
| Phục hồi | Khi nguồn hoạt động lại, Keycloak có sử dụng được mà không tạo đợt tải bất thường không? |

Trước mỗi phép thử, viết rõ hành vi mong đợi. Ví dụ:

> Khi mọi LDAP endpoint đều không phản hồi, đăng nhập mới cần kiểm tra mật khẩu LDAP phải thất bại trong giới hạn thời gian đã thống nhất, không chuyển sang một đường xác thực yếu hơn và không làm cạn tài nguyên phục vụ các realm độc lập khác.

Giới hạn thời gian cụ thể do yêu cầu hệ thống quyết định. Không lấy timeout mặc định của một thư viện làm SLA của sản phẩm.

## 2. Không phải mọi lần truy cập đều cần LDAP theo cùng một cách

Một tài khoản có thể được nhìn thấy trong Keycloak nhưng vẫn cần LDAP để kiểm tra mật khẩu hoặc đọc một số thuộc tính. Ngược lại, người dùng đã có phiên SSO có thể không chạy lại bước kiểm tra mật khẩu thư mục khi truy cập client khác.

```mermaid
flowchart TD
    R[Yêu cầu của người dùng] --> S{Đã có phiên phù hợp?}
    S -->|Có| F[Xử lý theo chính sách SSO và flow]
    S -->|Không| A[Thực hiện luồng xác thực mới]
    A --> P[Provider và các bước xác thực]
    P --> L[LDAP nếu bước xử lý cần nguồn]
    F --> D[Đọc hồ sơ hoặc quyền theo cấu hình]
    L --> D
    D --> T[Phát hành hoặc từ chối token]
```

Sơ đồ chỉ mô tả những ranh giới cần kiểm tra. Nó không khẳng định mọi luồng có cùng thứ tự thao tác hoặc luôn đọc LDAP ở mọi bước.

### 2.1. Những nhóm luồng phải thử riêng

1. Người dùng LDAP chưa từng được import, chưa có phiên SSO.
2. Người dùng LDAP đã import nhưng chưa có phiên SSO.
3. Người dùng có phiên SSO hợp lệ và truy cập client khác.
4. Người dùng dùng refresh token.
5. Người dùng có credential bổ sung được quản lý cục bộ, như MFA.
6. Người dùng cục bộ độc lập với LDAP, nếu realm thực sự có loại tài khoản này.
7. Thao tác quản trị tìm kiếm, đồng bộ hoặc đọc hồ sơ cần truy cập nguồn.

Không dùng kết quả của nhóm 3 để kết luận rằng Keycloak xác thực mật khẩu LDAP mới được khi LDAP đã ngừng hoạt động. Cũng không dùng kết quả của một tài khoản cục bộ để chứng minh toàn bộ realm không phụ thuộc thư mục.

### 2.2. Import và cache không phải chế độ xác thực ngoại tuyến mặc định

Bản ghi đã import có thể chứa hồ sơ và liên kết nguồn. Điều đó không tự chứng minh Keycloak có mật khẩu cần thiết để xác thực khi LDAP mất kết nối.

Hành vi thực tế phụ thuộc provider, chế độ chỉnh sửa, credential và authentication flow. Nếu tổ chức có một phương án xác thực khi nguồn lỗi, phương án đó cần được thiết kế và kiểm thử như một chính sách riêng, với phạm vi người dùng cùng mức bảo đảm rõ ràng.

Không tự động thử một tài khoản cục bộ cùng username sau khi xác thực LDAP thất bại. Trùng tên không có nghĩa cùng danh tính; đường dự phòng như vậy có thể làm người dùng nhận sai tài khoản hoặc bỏ qua chính sách của nguồn.

## 3. Phân loại lỗi trước khi mô phỏng

Các lỗi đều có thể xuất hiện dưới dạng “không đăng nhập được”, nhưng tác động tài nguyên và cách khắc phục khác nhau.

| Lỗi | Biểu hiện điển hình | Rủi ro cần quan sát |
|---|---|---|
| DNS không phân giải được | Không tìm được địa chỉ endpoint | Thời gian chờ DNS và retry ngoài dự kiến |
| TCP bị từ chối ngay | Listener không hoạt động hoặc cổng đóng | Retry dồn dập nếu lỗi trả quá nhanh |
| Gói tin bị thả im lặng | Không nhận phản hồi khi kết nối | Yêu cầu chờ lâu đến timeout |
| Bắt tay TLS lỗi | CA, SAN, thời hạn hoặc giao thức không phù hợp | Quản trị viên có thể bị cám dỗ hạ chuẩn bảo mật |
| TLS thành công nhưng bind chậm | Máy chủ hoặc đường xử lý bind bị nghẽn | Nhiều kết nối chờ và độ trễ đăng nhập tăng |
| Bind trả credential sai | Mật khẩu sai, hết hạn hoặc tài khoản bị khóa theo nguồn | Retry làm tăng nguy cơ khóa tài khoản |
| Search chậm hoặc hết thời gian | Bộ lọc, chỉ mục, scope hoặc tải thư mục | Hồ sơ hoặc nhóm chưa được lấy đầy đủ |
| Search bị từ chối quyền | ACL hoặc tài khoản bind thay đổi | Dữ liệu thiếu bị hiểu nhầm thành không có quyền hay có quyền mặc định |
| Một endpoint lỗi, endpoint khác tốt | Sự cố cục bộ trong hệ nhiều directory server | Failover không đồng nhất hoặc dữ liệu giữa bản sao chưa giống nhau |
| Kết nối cũ bị ngắt | Firewall, load balancer hoặc máy chủ đóng kết nối idle | Pool trả lại kết nối không còn dùng được |

Lỗi credential hợp lệ về giao thức khác với lỗi hạ tầng. Không nên retry cả hai theo cùng một cách. Một mật khẩu sai không trở thành đúng chỉ vì thử lại qua nhiều máy chủ.

## 4. Chuẩn bị một môi trường kiểm thử có thể giải thích kết quả

### 4.1. Cố định cấu hình liên quan

Ghi nhận trước khi thử:

- Phiên bản Keycloak và LDAP provider được sử dụng.
- Số instance Keycloak, đường cân bằng tải và session affinity nếu có.
- Các LDAP endpoint, cơ chế chọn endpoint và bản sao thư mục.
- Chế độ TLS, CA tin cậy và đường mạng của workload.
- Cấu hình import, mapper, cache và lịch đồng bộ.
- Các timeout, kết nối pool và retry có liên quan.
- Thời hạn token, phiên SSO và session ứng dụng dùng trong phép thử.

Tên tùy chọn và khả năng hỗ trợ pool hoặc failover có thể khác nhau giữa phiên bản và provider. Cần kiểm tra cấu hình thực sự có hiệu lực, không chỉ giá trị dự định đặt trong một file.

### 4.2. Dùng tài khoản kiểm thử có mục đích riêng

Chuẩn bị tối thiểu:

| Tài khoản | Mục đích |
|---|---|
| LDAP mới | Kiểm tra tìm kiếm và import lần đầu |
| LDAP đã import | Kiểm tra đường xử lý có dữ liệu cục bộ |
| LDAP có quyền thử nghiệm | Kiểm tra nhóm, role và claim |
| Tài khoản bind thử nghiệm | Kiểm tra sai credential hoặc thiếu ACL trong phạm vi kiểm soát |
| Tài khoản cục bộ được phê duyệt | Kiểm tra sự độc lập với LDAP khi kiến trúc có yêu cầu đó |

Không dùng tài khoản quản trị thật để mô phỏng nhiều lần nhập sai mật khẩu. Chính sách khóa tài khoản của thư mục có thể khiến một phép thử tải trở thành sự cố truy cập.

Credential thử nghiệm phải được cấp qua cơ chế bí mật. Tắt việc ghi request body chứa mật khẩu, không đưa access token hoặc cookie phiên vào báo cáo.

### 4.3. Chỉ tác động đường kết nối cần thử

Trong môi trường thử nghiệm, có thể dùng proxy mô phỏng lỗi, cơ chế điều khiển mạng của nền tảng hoặc directory server chuyên dụng. Bảo đảm fault chỉ áp dụng giữa workload kiểm thử và LDAP mục tiêu.

Không làm chậm toàn bộ mạng hoặc dừng directory server dùng chung khi mục tiêu chỉ là thử một provider. Mỗi phép thử cần có cách gỡ fault rõ ràng, mốc dừng và người chịu trách nhiệm môi trường.

## 5. Thiết kế timeout theo ngân sách thời gian của cả yêu cầu

Một yêu cầu có thể đi qua nhiều lần chờ:

```text
DNS
→ Kết nối TCP
→ Bắt tay TLS
→ Chờ tài nguyên kết nối nếu có pool
→ Bind
→ Search người dùng
→ Đọc nhóm hoặc thuộc tính bổ sung
→ Các bước xử lý khác
```

Tùy cách triển khai, một số bước dùng chung timeout, một số có timeout riêng hoặc không được bao phủ bởi tùy chọn mà quản trị viên đang nhìn thấy. Cần đo thay vì giả định có một giá trị duy nhất kiểm soát toàn bộ luồng.

### 5.1. Phân biệt những giới hạn khác nhau

| Giới hạn | Điều cần kiểm chứng |
|---|---|
| Thời gian mở kết nối | TCP hoặc bước thiết lập liên quan có dừng trong thời gian dự kiến không? |
| Thời gian chờ đọc phản hồi | Bind hoặc search không trả lời có bị cắt không? |
| Thời gian chờ lấy kết nối | Khi pool đầy, yêu cầu có chờ vô hạn không? |
| Giới hạn của reverse proxy hoặc client | Client đã bỏ cuộc nhưng công việc phía Keycloak có tiếp tục giữ tài nguyên không? |
| Giới hạn tổng của luồng | Nhiều bước và retry cộng lại có vượt SLA không? |

Một request có ba thao tác tuần tự, mỗi thao tác chờ tối đa hai giây, có thể tiêu tốn nhiều hơn hai giây. Nếu thêm retry hoặc nhiều endpoint, thời gian tổng còn tăng.

Không đặt timeout LDAP lớn hơn rất nhiều so với thời gian chờ của lớp ngoài rồi kỳ vọng chỉ lớp ngoài bảo vệ tài nguyên. Cần quan sát việc hủy và thu hồi tài nguyên khi yêu cầu phía người dùng đã hết thời gian.

### 5.2. Chọn giới hạn bằng dữ liệu thực tế

Timeout quá ngắn gây lỗi giả khi LDAP chỉ tăng tải nhẹ. Timeout quá dài làm tích tụ yêu cầu khi nguồn không phản hồi.

Bắt đầu từ phân phối độ trễ bình thường, tải cao dự kiến và SLA đăng nhập. Sau đó thử fault ngay dưới và trên ngưỡng đã chọn. Một phép thử tốt xác nhận cả tỷ lệ thành công ở điều kiện chấp nhận được và thời gian thất bại ở điều kiện vượt ngưỡng.

## 6. Quan sát pool và nguy cơ tích tụ yêu cầu

Pool kết nối có thể giảm chi phí thiết lập lại kết nối, nhưng không loại bỏ phụ thuộc LDAP. Khi mỗi thao tác chậm hơn, tài nguyên bị giữ lâu hơn.

Một mô hình gần đúng cho tải LDAP là:

```text
λ_LDAP ≈ λ_đăng_nhập × (q_bắt_buộc + p_đọc_nguồn × q_tra_cứu)
         + λ_nền
```

Trong đó:

- `λ_đăng_nhập` là số luồng đăng nhập mới mỗi giây.
- `q_bắt_buộc` là số thao tác nguồn cần thiết theo luồng, không được loại bỏ chỉ nhờ cache hồ sơ.
- `p_đọc_nguồn` là tỷ lệ cần thực hiện thêm tra cứu nguồn.
- `q_tra_cứu` là số thao tác bổ sung trong một lần cần tra cứu.
- `λ_nền` gồm đồng bộ và tác vụ nền liên quan.

Đây là mô hình ước lượng, không phải thuật toán của Keycloak. Cần đo số truy vấn thực tế vì bind, người dùng và nhóm có thể có các đường kết nối khác nhau.

Theo quan hệ gần đúng giữa tốc độ đến, thời gian xử lý và số thao tác đang giữ tài nguyên:

```text
Số thao tác đồng thời trung bình ≈ tốc độ thao tác × thời gian trung bình
```

Ví dụ, ở 50 thao tác LDAP mỗi giây:

```text
Độ trễ 20 ms  → khoảng 1 thao tác đang xử lý trung bình
Độ trễ 2 giây → khoảng 100 thao tác đang xử lý trung bình
```

Số liệu minh họa cho thấy một nguồn vẫn trả lời nhưng chậm có thể nguy hiểm hơn lỗi bị từ chối ngay. Nó giữ kết nối và yêu cầu chờ trong thời gian dài.

Không tăng pool vô hạn để che giấu vấn đề. Pool lớn hơn có thể đẩy thêm tải sang directory server đang quá tải. Phải đánh giá giới hạn đồng thời, hàng đợi, timeout, retry và khả năng chịu tải của nguồn cùng nhau.

## 7. Ma trận kiểm thử tối thiểu

Mỗi dòng dưới đây cần được chạy với luồng phù hợp trong phần đầu bài, thay vì chỉ dùng một tài khoản đã có SSO.

| Kịch bản | Cách tạo điều kiện trong môi trường thử nghiệm | Kết quả cần kiểm tra |
|---|---|---|
| Đường cơ sở | Không chèn lỗi | Thành công, độ trễ, truy vấn và quyền đúng |
| Trễ cố định mức vừa | Thêm độ trễ có kiểm soát | Hệ thống còn đạt SLA và không tăng lỗi bất thường |
| Trễ vượt ngưỡng | Giữ phản hồi lâu hơn timeout | Yêu cầu dừng trong ngân sách thời gian |
| Mất gói hoặc gián đoạn ngắn | Fault mạng phạm vi hẹp | Không tạo retry dồn dập hoặc treo tài nguyên |
| Từ chối TCP | Endpoint thử nghiệm đóng listener | Failover hoặc thất bại nhanh đúng thiết kế |
| Không phản hồi TCP | Thả lưu lượng trên đường thử nghiệm | Timeout thực sự có hiệu lực |
| TLS không hợp lệ | Endpoint thử dùng CA, SAN hoặc thời hạn sai | Từ chối, không hạ cấp sang LDAP thuần |
| Bind credential sai | Tài khoản bind thử nghiệm có cấu hình sai | Lỗi được phân biệt với người dùng nhập sai; không lộ bí mật |
| Không đọc được nhóm | Hạn chế ACL ở nhánh thử nghiệm | Không cấp quyền rộng do thiếu dữ liệu |
| Một LDAP endpoint ngừng hoạt động | Chỉ gây lỗi một đích | Tính nhất quán của failover và ngân sách thời gian |
| Mọi endpoint không sẵn sàng | Ngắt toàn bộ đích trong phạm vi thử | Đăng nhập cần LDAP thất bại có kiểm soát |
| LDAP phục hồi | Gỡ fault sau khoảng thời gian xác định | Kết nối mới hoạt động, tải trở về mức ổn định |

Fault TLS có thể được tạo bằng dịch vụ thử nghiệm chuyên dụng. Không sửa chứng thư của nguồn sản xuất để kiểm tra hành vi từ chối.

## 8. Kiểm tra failover giữa nhiều LDAP endpoint

Có nhiều endpoint không tự động tạo một hệ thống federation có tính sẵn sàng cao. Cần hiểu thành phần nào chọn đích: LDAP provider, DNS, load balancer hay hạ tầng bên ngoài.

### 8.1. Những câu hỏi cần trả lời

- Lỗi nào kích hoạt chuyển đích: không kết nối được, timeout hay cả lỗi thao tác LDAP?
- Mất bao lâu trước khi endpoint tốt được thử?
- Có kiểm tra TLS và hostname phù hợp trên mọi endpoint không?
- Tài khoản bind có quyền tương đương trên các bản sao không?
- Các bản sao có cùng dữ liệu nhóm, trạng thái tài khoản và chính sách khóa tài khoản không?
- Khi endpoint cũ phục hồi, nó được dùng lại theo cơ chế nào?
- Pool có tiếp tục giữ kết nối lỗi hoặc chỉ trỏ về endpoint cũ không?

Không coi lỗi mật khẩu của người dùng là lý do để thử mọi replica cho đến khi một nơi chấp nhận. Trong một hệ sao chép có độ trễ, cách làm đó có thể chấp nhận credential cũ và tăng số lần bind thất bại dẫn đến khóa tài khoản.

### 8.2. Tính cả trạng thái dữ liệu của bản sao

Một endpoint dự phòng có thể khỏe về TCP và TLS nhưng chưa nhận thay đổi mới nhất. Failover có thể làm hồ sơ hoặc quyền quay lại giá trị cũ nếu chưa thiết kế giới hạn độ trễ sao chép.

Phép thử cần bao gồm một thay đổi có kiểm soát ở nguồn, xác nhận thời điểm từng endpoint thấy thay đổi, rồi quan sát Keycloak khi chuyển đích. Không chỉ kiểm tra rằng token cuối cùng đã được cấp.

## 9. Kiểm tra quyền khi kết quả LDAP thiếu hoặc không hoàn chỉnh

Trong nhiều hệ thống, LDAP cung cấp nhóm hoặc thuộc tính dùng để ánh xạ role. Một search timeout hoặc lỗi ACL không nhất thiết giống kết quả hợp lệ không có nhóm.

Ví dụ nguy hiểm:

```text
Không đọc được department
  → Ứng dụng dùng department mặc định
  → Department mặc định có quyền rộng hơn dự kiến
```

Hoặc:

```text
Chỉ đọc được một phần group
  → Hệ thống không phân biệt dữ liệu thiếu với kết quả đầy đủ
  → Quyết định quyền không còn tuân thủ chính sách đã thiết kế
```

Cần xác nhận luồng xử lý của provider, mapper và ứng dụng đối với lỗi đọc quyền. Hành vi mong muốn có thể là từ chối phát hành dữ liệu quyền cần thiết hoặc từ chối thao tác nhạy cảm khi không có đủ bằng chứng quyền hợp lệ. Điều quan trọng là chính sách phải rõ ràng và được kiểm thử, không tự động cấp quyền rộng vì thuộc tính vắng mặt.

Nếu hệ thống chấp nhận dữ liệu quyền cũ trong một cửa sổ, ghi rõ cửa sổ đó, nơi dữ liệu được giữ và cách phát hiện đã quá hạn. Đây là quyết định bảo mật của hệ thống, không phải hệ quả vô tình của cache.

## 10. Quan sát đúng lớp thay vì chỉ nhìn HTTP status

Một trang đăng nhập có thể trả HTTP thành công về mặt giao vận nhưng hiển thị lỗi xác thực. Ngược lại, người dùng có SSO có thể nhận token trong khi LDAP đã ngừng hoạt động vì luồng hiện tại không cần bước LDAP như một lần xác thực mới.

Cần thu thập tối thiểu:

| Nhóm quan sát | Nội dung hữu ích |
|---|---|
| Kết quả luồng | Thành công hay thất bại thực sự; không chỉ mã HTTP của trang |
| Độ trễ | Median, p95, p99 và thời gian thất bại dài nhất trong phạm vi đo |
| Tải | Tốc độ đến, số luồng đang chờ, số yêu cầu hoàn tất |
| LDAP | Kết nối, bind, search, timeout và lỗi theo khả năng đo |
| Keycloak | Tài nguyên, lỗi provider, node xử lý và tác vụ đồng bộ |
| Quyền | Group, role hoặc claim thử nghiệm và hành vi API |
| Phục hồi | Thời điểm fault được gỡ, lần thành công đầu tiên, lúc tải ổn định |

Tên metric cụ thể phụ thuộc phiên bản và hệ thống giám sát. Không dùng một tên metric giả định nếu môi trường không cung cấp nó; có thể bổ sung đo ở proxy thử nghiệm hoặc directory server.

### 10.1. Phân biệt lỗi hệ thống với credential không hợp lệ

Thông báo cho người dùng cần tránh tiết lộ tài khoản có tồn tại hay không. Tuy nhiên, log và hệ thống quan sát nội bộ phải đủ để nhóm vận hành phân biệt:

```text
Không kết nối được nguồn
Không tin cậy chứng thư
Tài khoản bind cấu hình sai
Không đọc được dữ liệu cần thiết
Người dùng cung cấp credential không hợp lệ
```

Không ghi mật khẩu, bind secret, cookie hoặc toàn bộ token để đạt mục tiêu này. Sử dụng mã tương quan, loại thao tác và thông tin endpoint đã được kiểm soát mức nhạy cảm.

### 10.2. Health check không thay thế kiểm thử federation

Một instance Keycloak có thể sẵn sàng phục vụ HTTP trong khi một nguồn LDAP của một realm đang lỗi. Phạm vi của health và readiness phải được xác nhận; không mặc định chúng luôn kiểm tra mọi provider và mọi đường xác thực.

Một phép kiểm tra tổng hợp định kỳ có thể xác nhận đường federation bằng tài khoản và quyền hạn giới hạn. Cần chọn tần suất hợp lý, tránh làm khóa tài khoản và không dùng bí mật thử nghiệm chung cho quá nhiều môi trường.

Cũng không đưa một phụ thuộc LDAP tạm thời lỗi vào liveness một cách máy móc. Khởi động lại hàng loạt instance Keycloak có thể không chữa được nguồn đang lỗi và còn làm mất cache hoặc tạo thêm tải sau khởi động.

## 11. Kiểm thử tải khi LDAP suy giảm

### 11.1. Tăng tải theo giai đoạn

Một trình tự có thể áp dụng:

1. Đo đường cơ sở ở tải thấp.
2. Đo tải bình thường khi không chèn lỗi.
3. Giữ tải ổn định, thêm một mức trễ nhỏ.
4. Tăng độ trễ hoặc tỷ lệ lỗi từng bước trong giới hạn đã định.
5. Gỡ fault trong khi vẫn giữ tải.
6. Đo thời gian trở lại trạng thái ổn định.

Không thay cả tải, cache policy, timeout và số node cùng lúc. Nếu nhiều tham số thay đổi đồng thời, khó biết điều gì gây ra kết quả.

### 11.2. Chú ý cache nóng và cache lạnh

Chạy ít nhất hai biến thể:

- **Cache nóng:** tập người dùng đã được truy cập trước, phản ánh trạng thái vận hành ổn định.
- **Cache lạnh:** node mới hoặc tập người dùng chưa được truy cập, phản ánh khởi động, mở rộng hoặc sự kiện làm mất cache.

Xóa cache là một hành động có tác động đến tải nguồn, không phải bước vô hại. Chỉ thực hiện khi phép thử cần điều kiện đó và có cách giới hạn phạm vi.

### 11.3. Không để công cụ tải che giấu sự cố

Một công cụ chỉ gửi yêu cầu mới sau khi yêu cầu trước hoàn tất có thể làm tốc độ đến tự giảm khi LDAP chậm. Kết quả trông ổn định nhưng chưa mô phỏng trường hợp người dùng vẫn tiếp tục truy cập ở tốc độ bình thường.

Chọn mô hình tải phù hợp với câu hỏi đang đo, ghi nhận cả tốc độ được gửi thực tế, số tác vụ chờ và số yêu cầu không được tạo hoặc không hoàn tất. Không chỉ báo cáo trung bình độ trễ của những yêu cầu đã thành công.

## 12. Retry phải có giới hạn và lý do

Retry có thể giúp vượt qua gián đoạn ngắn, nhưng trong hệ nguồn đang quá tải, mỗi retry là một thao tác bổ sung.

Cần đánh giá retry ở tất cả các lớp:

```text
Người dùng bấm lại
+ Ứng dụng hoặc SDK gửi lại
+ Reverse proxy nếu có chính sách
+ Provider hoặc thành phần kết nối
+ Cơ chế chuyển LDAP endpoint
```

Những lớp này có thể nhân tải thay vì chỉ cộng một lượng nhỏ. Không giả định Keycloak có sẵn một cơ chế circuit breaker cho mọi LDAP provider; nếu kiến trúc có cơ chế đó, cần xác nhận phạm vi và hành vi thực tế.

Retry chỉ nên áp dụng cho lỗi có khả năng tạm thời và thao tác phù hợp, có giới hạn số lần cùng ngân sách thời gian. Với thao tác ghi hoặc cập nhật credential, còn phải xét khả năng thao tác đã thành công ở nguồn nhưng phản hồi bị mất.

Không retry không giới hạn đối với credential sai, chứng thư không hợp lệ hoặc thiếu quyền LDAP. Các lỗi này cần sửa nguyên nhân; lặp lại có thể gây khóa tài khoản, che lỗi cấu hình và tăng tải.

## 13. Kiểm tra phục hồi, không dừng ở lúc lỗi xuất hiện

Sau khi LDAP hoạt động lại, xác nhận:

- Kết nối mới được tạo hoặc kết nối hợp lệ được sử dụng lại.
- Những kết nối hỏng không tiếp tục gây lỗi kéo dài.
- Tác vụ đang chờ được giải phóng, tài nguyên trở lại mức bình thường.
- Người dùng mới và người dùng đã import đều có kết quả đúng.
- Các node Keycloak có hành vi nhất quán.
- Đồng bộ bị lỗi được xử lý theo lịch hoặc quy trình dự kiến.
- Không có đợt đồng bộ hoặc retry đồng loạt làm nguồn vừa phục hồi quá tải trở lại.
- Claim và quyền không giữ dữ liệu cũ vượt chính sách đã phê duyệt.

Không coi “lần đăng nhập đầu tiên đã thành công” là phục hồi hoàn toàn. Có thể vẫn còn node lỗi, hàng đợi lớn hoặc tác vụ nền đang liên tục thất bại.

### 13.1. Phân biệt phục hồi kỹ thuật và phục hồi dữ liệu

LDAP đã mở cổng và bind thành công là phục hồi kỹ thuật của đường kết nối. Những thay đổi bị bỏ lỡ trong thời gian lỗi có thể vẫn cần đồng bộ hoặc đối soát.

Ví dụ, nhóm quyền bị gỡ trong thời gian nguồn không sẵn sàng. Sau khi phục hồi, cần xác nhận Keycloak và ứng dụng đã phản ánh việc gỡ quyền, không chỉ xác nhận đăng nhập lại được.

## 14. Mẫu kế hoạch kiểm thử

Ví dụ sau là mô tả kế hoạch kiểm thử, không phải cấu hình có thể nạp trực tiếp vào Keycloak:

```yaml
scenario: ldap-search-delay
scope:
  realm: federation-lab
  users: dedicated-test-users
  path: keycloak-test-to-directory-test
baseline:
  load: agreed-normal-arrival-rate
  record:
    - authentication-outcome
    - p95-and-p99-latency
    - ldap-operation-count
    - resource-usage
fault:
  operation: search
  behavior: delay-beyond-configured-read-timeout
assertions:
  - no-authentication-bypass
  - no-privilege-increase-from-missing-data
  - bounded-failure-time
  - bounded-resource-usage
  - no-unbounded-retry
recovery:
  - remove-fault
  - verify-all-keycloak-nodes
  - verify-new-and-imported-users
  - verify-permission-freshness
  - observe-return-to-baseline
```

Trước khi thực thi, thay các tiêu chí định tính bằng ngưỡng đo cụ thể của hệ thống. Ví dụ, `bounded-failure-time` cần được chuyển thành khoảng thời gian chấp nhận được, loại request áp dụng và tỷ lệ yêu cầu phải đáp ứng.

## 15. Tình huống thực tế

Một cụm Keycloak có hai instance kết nối đến hai directory server. Kiểm tra chức năng bình thường đều đạt. Khi một directory server ngừng trả lời nhưng vẫn giữ kết nối mở, p99 đăng nhập tăng mạnh và tác vụ chờ tích tụ.

Nhóm vận hành phát hiện:

- Giới hạn thời gian chờ phản hồi LDAP dài hơn ngân sách đăng nhập của ứng dụng.
- Lớp ngoài hết thời gian trước, trong khi công việc bên trong vẫn giữ tài nguyên trong một khoảng đáng kể.
- Tác vụ đồng bộ định kỳ tiếp tục tạo tải trong lúc nguồn đang chậm.
- Những người dùng có SSO vẫn truy cập một số client được nên phép kiểm tra ban đầu đánh giá thấp sự cố.

Họ xác định lại ngân sách timeout, giới hạn tải cùng retry và kiểm tra cơ chế chuyển endpoint thực tế. Sau đó họ chạy lại với tài khoản chưa import, không có phiên SSO và với cả tình huống cache lạnh.

Khi gỡ fault, họ tiếp tục quan sát đến lúc mọi node có thể xác thực mới, tài nguyên ổn định và quyền thử nghiệm được cập nhật đúng. Báo cáo ghi cả thời gian thất bại có giới hạn và thời gian phục hồi, thay vì chỉ ghi rằng hệ thống đã từng có một lần đăng nhập thành công.

## 16. Tiêu chí hoàn thành

Một đợt kiểm thử LDAP chậm, lỗi hoặc không sẵn sàng cần cung cấp được:

- Ma trận luồng bao gồm xác thực mới, SSO, refresh và thao tác quản trị liên quan.
- Kết quả riêng cho timeout, lỗi TLS, credential, ACL và lỗi một phần endpoint.
- Bằng chứng không bỏ qua xác thực hoặc tăng quyền vì dữ liệu thiếu.
- Giới hạn thời gian thất bại và mức sử dụng tài nguyên dưới tải đã xác định.
- Quan sát failover cùng độ nhất quán dữ liệu ở endpoint dự phòng.
- Kết quả trên mọi node liên quan, cả cache nóng và cache lạnh.
- Thời gian cùng điều kiện phục hồi kỹ thuật và dữ liệu.
- Quy trình vận hành phân biệt lỗi nguồn, lỗi cấu hình và credential không hợp lệ mà không lộ bí mật.

Khi các điều kiện này được kiểm chứng, tổ chức có thể biết rõ LDAP ngừng hoạt động sẽ ảnh hưởng tới ai, trong bao lâu và theo cách nào. Đó là cơ sở để vận hành federation có tính sẵn sàng cao mà vẫn giữ nguyên yêu cầu xác thực và phân quyền.