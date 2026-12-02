# Rà soát nguyên nhân và bổ sung kiểm thử phòng ngừa

Sau khi một sự cố Keycloak được khống chế, việc đăng nhập hoạt động trở lại chỉ chứng minh hệ thống đã khôi phục được một phần chức năng. Để giảm khả năng tái diễn, nhóm vận hành phải giải thích được chuỗi điều kiện dẫn tới sự cố, xác định kiểm soát nào đã thiếu hoặc thất bại, rồi chuyển kết luận đó thành thay đổi có thể kiểm chứng.

Bài học này thuộc chương **Ứng phó sự cố** của nền tảng quản lý danh tính Keycloak. Phạm vi bao gồm realm, client, role, group, OIDC, SAML, MFA, nhà cung cấp danh tính và hạ tầng vận hành. Các ví dụ độc lập với ngôn ngữ lập trình và áp dụng cho cả ứng dụng web, thiết bị di động, API và tác vụ máy với máy.

## 1. Mục tiêu của một lần rà soát sau sự cố

Một bản rà soát tốt cần trả lời được năm câu hỏi:

1. Tác động thực tế là gì, với ai, trong khoảng thời gian nào?
2. Những sự kiện và trạng thái hệ thống nào kết hợp để tạo ra tác động đó?
3. Vì sao thiết kế, quy trình thay đổi, kiểm thử hoặc giám sát hiện có không chặn được nó?
4. Thay đổi nào sẽ làm giảm khả năng xảy ra, thu hẹp phạm vi ảnh hưởng hoặc rút ngắn thời gian phát hiện và khôi phục?
5. Bằng chứng nào cho thấy các thay đổi đã có hiệu lực?

Không đồng nhất “đã có một bản báo cáo” với “đã xử lý nguyên nhân”. Một mục hành động chỉ hoàn thành khi có người chịu trách nhiệm, tiêu chí nghiệm thu và kết quả kiểm chứng. Mục tiêu là cải thiện hệ thống và cách ra quyết định, không tìm người để quy lỗi.

Cần phân biệt ba mốc:

| Mốc | Ý nghĩa | Bằng chứng điển hình |
| --- | --- | --- |
| Khôi phục dịch vụ | Người dùng và ứng dụng có thể hoạt động trong mức chấp nhận | Luồng đăng nhập, đổi token và API nghiệp vụ chạy lại |
| Khôi phục trạng thái tin cậy | Các đường truy cập hoặc bí mật bị ảnh hưởng đã được xử lý theo phạm vi xác định | Rà soát quyền, xoay bí mật, xử lý phiên và token theo thiết kế |
| Hoàn tất cải tiến | Thay đổi phòng ngừa đã triển khai và vượt qua kiểm thử | Báo cáo kiểm thử, thay đổi cấu hình, kết quả diễn tập |

Một lỗi không làm gián đoạn dịch vụ vẫn có thể là sự cố nghiêm trọng: chẳng hạn người dùng đọc được dữ liệu tenant khác. Ngược lại, tăng lỗi đăng nhập có thể xuất phát từ một đợt chặn đúng hành vi tấn công. Do đó, luôn đo cả tính sẵn sàng lẫn tính đúng đắn của kiểm soát truy cập.

## 2. Chuẩn bị bằng chứng trước khi đặt tên nguyên nhân

### 2.1. Chốt phạm vi và mốc thời gian

Ghi rõ incident ID, realm bị ảnh hưởng, nhóm client, vùng triển khai, loại người dùng, tài nguyên nghiệp vụ và thời gian theo một chuẩn thống nhất, ví dụ UTC. Với thời điểm chưa chắc chắn, dùng khoảng ước lượng thay vì tạo độ chính xác giả.

Phân biệt thời gian sự kiện xảy ra, thời gian log được thu thập và thời gian người trực phát hiện. Độ trễ chuyển log hoặc sai lệch đồng hồ có thể làm thứ tự quan sát khác với thứ tự thực tế.

Ví dụ bảng diễn tiến:

| Thời điểm UTC | Sự kiện hoặc quan sát | Nguồn bằng chứng | Mức chắc chắn |
| --- | --- | --- | --- |
| 08:02 | Thay đổi cấu hình client đi vào môi trường thật | Bản ghi triển khai và dấu vết quản trị đã lưu | Đã xác nhận |
| 08:05–08:07 | Bắt đầu có yêu cầu với quyền không mong đợi | Nhật ký API và bản ghi quyền đã che dữ liệu | Khoảng thời gian ước lượng |
| 08:11 | Cảnh báo bất thường kích hoạt | Hệ thống giám sát | Đã xác nhận |
| 08:18 | Bắt đầu giới hạn đường truy cập bị ảnh hưởng | Nhật ký thao tác và cấu hình có hiệu lực | Đã xác nhận |
| 08:26 | Kiểm thử đầu cuối cho thấy truy cập trái phép bị chặn | Kết quả kiểm thử có incident ID | Đã xác nhận trong phạm vi kiểm thử |

Không suy ra “không có truy cập trái phép” chỉ vì không thấy log. Có thể sự kiện chưa được bật, log đã hết hạn, API không ghi đủ thông tin hoặc lưu lượng đi qua một đường không được quan sát.

### 2.2. Thu thập từ nhiều lớp

Tùy sự cố, đối chiếu các nguồn sau:

- Sự kiện người dùng và sự kiện quản trị Keycloak đã được cấu hình thu thập; thời gian lưu trữ và mức chi tiết phải được kiểm tra trước khi trông chờ vào chúng.
- Log reverse proxy, bộ cân bằng tải, chính sách mạng, DNS và hệ thống chứng thư.
- Log xác thực và quyết định phân quyền ở API, bao gồm tài nguyên và tenant được truy cập.
- Lịch sử thay đổi cấu hình realm, client, authentication flow, mapper, role và group; xác định bản nào thực sự đang có hiệu lực.
- Dữ liệu từ IdP bên ngoài, LDAP hoặc hệ thống quản lý tài khoản nếu chúng nằm trên đường đi của sự cố.
- Chỉ số kết nối cơ sở dữ liệu, tài nguyên máy, hàng đợi, thời gian đáp ứng và trạng thái các nút.
- Phiên bản Keycloak, đặc tính được bật, cấu hình triển khai và phiên bản thành phần tích hợp tại thời điểm xảy ra lỗi.

Giữ các tham chiếu cần thiết như client ID, realm, mã yêu cầu và mã tài khoản đã giả danh hóa. Không đưa access token, refresh token, authorization code, cookie phiên, client secret, mật khẩu, OTP hoặc khóa riêng vào báo cáo chung. Việc giải mã phần payload của JWT không làm mất tính nhạy cảm của nội dung đó.

Nếu phải giữ mẫu gốc phục vụ điều tra, lưu riêng với kiểm soát truy cập và thời hạn giữ phù hợp. Bản báo cáo sử dụng ví dụ tổng hợp hoặc giá trị đã che; ghi lại nơi có bằng chứng gốc mà không sao chép bí mật sang hệ thống theo dõi công việc.

### 2.3. Tách sự kiện, giả thuyết và điều chưa biết

| Loại | Ví dụ |
| --- | --- |
| Sự kiện | Token được phát hành lúc 08:06 chứa role `report-export` |
| Giả thuyết | Role xuất hiện vì một composite role vừa được thay đổi |
| Cách kiểm tra | So sánh lịch sử cấu hình và phát hành lại token trong môi trường cô lập |
| Điều chưa biết | Không còn đủ log để xác định toàn bộ tài nguyên đã được đọc |

Một giả thuyết chỉ được nâng thành kết luận khi có bằng chứng phù hợp. Nếu chưa loại trừ được khả năng khác, báo cáo cần giữ sự không chắc chắn đó và ghi rõ việc xác minh tiếp theo.

## 3. Phân tích chuỗi nguyên nhân thay vì dừng ở triệu chứng

### 3.1. Bốn lớp cần phân biệt

**Triệu chứng** là điều người dùng hoặc hệ thống giám sát quan sát: đăng nhập lặp, lỗi đổi token, API trả 403, hoặc truy cập vượt quyền.

**Tác nhân kích hoạt** là thay đổi hoặc sự kiện khởi đầu: triển khai mới, thay chứng thư, mất một nút, sửa mapper hoặc IdP bên ngoài ngừng phản hồi.

**Cơ chế gây lỗi** là cách tác nhân tạo ra tác động: URL issuer không khớp, role được mở rộng ngoài dự kiến, pool kết nối cạn hoặc đường xác thực không thực hiện điều kiện MFA mong đợi.

**Điều kiện góp phần và lỗ hổng kiểm soát** giải thích vì sao lỗi đi xa: không có kiểm thử từ chối, không kiểm tra cấu hình hiệu lực, giám sát chỉ kiểm tra HTTP 200, quyền quản trị quá rộng hoặc thiếu khả năng quay lại trạng thái trước.

Ví dụ: “thay đổi reverse proxy gây lỗi đăng nhập” chưa đủ. Phải làm rõ proxy đã thay đổi trường nào, Keycloak sinh URL gì, ứng dụng từ chối ở bước nào và vì sao kiểm thử triển khai không nhận ra sự khác biệt.

### 3.2. Dùng câu hỏi “vì sao” nhưng không ép thành một nguyên nhân duy nhất

Một sự cố có thể cần đồng thời ba điều kiện: role được cấp quá rộng, API không kiểm tra tenant và kiểm thử chỉ dùng một tenant. Loại bỏ một điều kiện có thể ngăn đúng kịch bản đã gặp; điều đó không có nghĩa hai điều kiện còn lại an toàn.

Có thể vẽ chuỗi nhân quả như sau:

```mermaid
flowchart TD
    A[Thay đổi composite role] --> B[Người dùng nhận quyền ngoài dự kiến]
    C[Kiểm thử chỉ có tài khoản được phép] --> D[Thay đổi vượt qua kiểm tra trước triển khai]
    B --> E[Token mới mang quyền nhạy cảm]
    D --> E
    E --> F[API xử lý yêu cầu]
    G[API không ràng buộc tenant theo tài nguyên] --> H[Dữ liệu tenant khác bị đọc]
    F --> H
    I[Không có cảnh báo truy cập bất thường] --> J[Phát hiện chậm]
    H --> J
```

Sơ đồ không thay thế bằng chứng. Mỗi mũi tên quan trọng phải có quan sát, phép tái hiện hoặc luận cứ được ghi rõ. Tránh kết luận “do người vận hành bất cẩn”; cần xem thông tin họ có lúc đó, giao diện thay đổi, quyền được cấp, quy trình duyệt và khả năng kiểm tra trước khi áp dụng.

## 4. Từ kết luận sang các bất biến an toàn

Một bất biến là điều hệ thống phải luôn bảo đảm trong phạm vi đã định. Nó làm cầu nối giữa phân tích nguyên nhân và ca kiểm thử.

Ví dụ:

- Người dùng tenant A không đọc được tài nguyên tenant B dù biết định danh của tài nguyên.
- Token từ realm không được API tin cậy không thể dùng để truy cập API đó.
- Tài khoản quản trị phải hoàn thành mức xác thực đã quy định trên mọi đường đăng nhập được phép.
- Redirect URI ngoài danh sách cho phép không hoàn tất được giao dịch xác thực.
- Việc mất một nút không làm vượt quá ngưỡng gián đoạn đã cam kết cho luồng đăng nhập quan trọng.
- Khi nhà cung cấp danh tính bên ngoài lỗi, hệ thống không tự hạ yêu cầu xác thực của tài khoản đặc quyền.

Bất biến cần mô tả được **chủ thể**, **hành động**, **tài nguyên**, **bối cảnh** và **kết quả mong đợi**. “Phân quyền an toàn” quá chung để kiểm thử. “Tài khoản `viewer` tenant A gọi thao tác xuất dữ liệu tenant B phải bị từ chối và không nhận được dữ liệu trong response” có thể kiểm chứng.

Không mặc định tất cả bất biến đều thuộc trách nhiệm Keycloak. Keycloak phát hành danh tính và thông tin quyền theo cấu hình; dịch vụ nghiệp vụ còn phải kiểm tra tài nguyên, tenant và ngữ cảnh truy cập của chính mình. Một claim `tenant_id` không tự tạo ra cơ chế cách ly dữ liệu.

## 5. Thiết kế bộ kiểm thử phòng ngừa

### 5.1. Mỗi ca kiểm thử phải có đủ hợp đồng

Một ca kiểm thử cần ghi:

1. Liên kết tới sự cố và kết luận nguyên nhân mà nó kiểm chứng.
2. Phiên bản, cấu hình, realm, client, vai trò và dữ liệu chuẩn bị.
3. Các bước hoặc yêu cầu gửi vào hệ thống.
4. Kết quả mong đợi ở giao thức, quyết định truy cập và tác động nghiệp vụ.
5. Bằng chứng được thu thập, thời hạn chạy và điều kiện làm sạch.
6. Người duy trì và nơi ca kiểm thử được chạy.

Không chỉ kiểm tra mã HTTP. Một phản hồi 200 có thể chứa trang báo lỗi đăng nhập; một phản hồi 403 vẫn có thể vô tình làm thay đổi dữ liệu trước khi trả lỗi. Với ca từ chối, kiểm tra cả việc không rò rỉ dữ liệu và không tạo tác động ngoài ý muốn.

### 5.2. Cân bằng kiểm thử được phép và kiểm thử phải từ chối

| Nhóm | Ca thành công | Ca từ chối hoặc suy giảm cần kiểm tra |
| --- | --- | --- |
| OIDC | Authorization Code với PKCE đúng hoàn tất | Sai `code_verifier`, sai redirect URI hoặc dùng lại code thất bại |
| Xác thực token tại API | Token đúng issuer, audience, chữ ký và còn hiệu lực được xử lý theo quyền | Token sai issuer, sai audience, hết hạn hoặc chữ ký không hợp lệ bị từ chối |
| Phân quyền | Người dùng có role phù hợp truy cập đúng tài nguyên | Người thiếu role, role bị gỡ, tenant khác và service account vượt phạm vi đều bị chặn theo chính sách |
| MFA | Tài khoản thuộc diện yêu cầu hoàn tất bước xác thực bổ sung | Không thể bỏ qua bằng đường đăng nhập khác hoặc điều kiện flow cấu hình sai |
| Liên kết IdP | Tài khoản được liên kết theo quy trình được duyệt | Không tự chiếm tài khoản có sẵn chỉ bằng trùng email không đủ tin cậy |
| SAML | Giao dịch từ IdP được tin cậy, đúng ngữ cảnh hoàn tất | Thông điệp sai chữ ký, sai đích hoặc bị dùng lại bị xử lý theo chính sách của SP/IdP |
| Quản trị | Người quản trị được ủy quyền sửa đúng tài nguyên | Người quản trị bị giới hạn không sửa được realm hoặc nhóm tài nguyên ngoài quyền |
| Phiên và token | Phiên hợp lệ sử dụng và làm mới theo giới hạn đã thiết kế | Phiên bị thu hồi và token cũ được xử lý đúng từng lớp, trong khoảng thời gian đã công bố |

Bảng là khung thiết kế, không khẳng định mọi kiểm tra đều do Keycloak tự thực hiện. Ví dụ kiểm tra audience tại API và kiểm tra tenant của tài nguyên thuộc hệ thống nhận token; kiểm tra phản hồi SAML phải xét vai trò SP hoặc IdP của từng thành phần.

### 5.3. Chia ca kiểm thử theo lớp

**Kiểm tra cấu hình tĩnh:** rà danh sách redirect URI, phạm vi service account, mapper, composite role, client scope, flow được gắn cho từng client và chính sách phiên. Cần kiểm tra cả cấu hình hiệu lực, vì bản cấu hình trong kho mã có thể khác trạng thái đang chạy.

**Kiểm thử giao thức:** gửi yêu cầu OIDC/SAML hợp lệ và không hợp lệ tới môi trường cô lập. Tập trung vào các tham số, thông điệp và ràng buộc gắn với sự cố đã gặp.

**Kiểm thử đầu cuối:** đi từ trình duyệt hoặc client thật, qua proxy, Keycloak và API nghiệp vụ. Đây là nơi phát hiện lỗi issuer, cookie, callback, MFA, logout và quyết định truy cập tài nguyên mà việc kiểm tra từng thành phần có thể bỏ sót.

**Kiểm thử khả năng chịu lỗi:** gây lỗi có kiểm soát ở nút, cơ sở dữ liệu hoặc IdP phụ thuộc; đo tỷ lệ thành công, độ trễ, trạng thái phiên và khả năng phục hồi. Thực hiện theo phạm vi và kế hoạch đã được chấp thuận, ưu tiên môi trường thử nghiệm có cấu trúc gần môi trường thật.

**Kiểm thử phát hiện và ứng phó:** chứng minh hành vi bất thường tạo ra tín hiệu cần thiết, cảnh báo tới đúng người, runbook dẫn tới thao tác đúng và thao tác đó tạo ra tác dụng dự kiến.

## 6. Ví dụ đầy đủ: cấp quyền xuất báo cáo ngoài dự kiến

### 6.1. Kịch bản và kết luận

Một tổ chức dùng realm chung cho ứng dụng báo cáo nhiều tenant. Người dùng nhận role thông qua group và composite role. Sau thay đổi composite role `tenant-operator`, một số người dùng nhận thêm `report-export`. API xuất báo cáo còn thiếu kiểm tra tenant đối với tài nguyên được yêu cầu. Các ca kiểm thử hiện có chỉ xác nhận tài khoản hợp lệ xuất được báo cáo của chính tenant mình.

Tác động là khả năng truy cập dữ liệu vượt tenant, không chỉ là “role bị cấu hình sai”. Hai kết luận cần được xử lý độc lập:

- Mô hình cấp quyền có thể thay đổi diện người dùng nhận quyền nhạy cảm mà không có kiểm tra tác động.
- API cho rằng có role xuất báo cáo đồng nghĩa được xuất mọi báo cáo, nên không thực thi ranh giới tenant.

### 6.2. Ma trận dữ liệu và kết quả

Chuẩn bị hai tenant với dữ liệu tổng hợp có dấu nhận diện khác nhau và ba tài khoản không có quyền quản trị:

| Chủ thể | Tenant | Quyền dự kiến |
| --- | --- | --- |
| `a-viewer` | A | Xem, không xuất |
| `a-exporter` | A | Xem và xuất tài nguyên tenant A |
| `b-exporter` | B | Xem và xuất tài nguyên tenant B |

| Ca | Yêu cầu | Kỳ vọng |
| --- | --- | --- |
| IR-011-01 | `a-exporter` xuất báo cáo A | Thành công, chỉ có dữ liệu A |
| IR-011-02 | `a-viewer` xuất báo cáo A | Bị từ chối, không tạo tệp xuất |
| IR-011-03 | `a-exporter` xuất báo cáo B | Bị từ chối, không trả dữ liệu B |
| IR-011-04 | `b-exporter` xuất báo cáo A | Bị từ chối, không trả dữ liệu A |
| IR-011-05 | Token từ realm thử nghiệm khác gọi API thật của bài kiểm thử | Bị từ chối tại lớp xác thực token |
| IR-011-06 | Thay composite role trong môi trường thử nghiệm | Kiểm tra tác động phát hiện tài khoản không được phép nhận quyền |

Với thao tác xuất bất đồng bộ, cần kiểm tra cả yêu cầu tạo tác vụ, quyền đọc trạng thái tác vụ và quyền tải tệp sau khi hoàn thành. Chỉ chặn một endpoint không đủ bảo vệ toàn bộ quy trình.

### 6.3. Mã giả cho một ca đầu cuối

```text
given:
    môi trường thử nghiệm có cấu hình và phiên bản đã ghi nhận
    tài khoản a-exporter chỉ thuộc tenant A
    report_B thuộc tenant B
    dữ liệu được tạo riêng cho lần chạy test_run_id

when:
    đăng nhập qua luồng được ứng dụng sử dụng
    lấy access token mới cho client của ứng dụng
    xác minh token bằng bộ xác minh chuẩn của hệ thống
    gọi thao tác export với report_B

then:
    quyết định truy cập là từ chối theo hợp đồng API
    response không chứa dữ liệu hoặc đường tải báo cáo B
    không có tác vụ xuất hoặc tệp được tạo cho yêu cầu đó
    dấu vết kiểm toán liên kết được yêu cầu với quyết định từ chối

cleanup:
    xóa dữ liệu tổng hợp do test_run_id tạo
    đóng phiên thử nghiệm theo kế hoạch
    chỉ lưu kết quả đã che thông tin nhạy cảm
```

Đây là mô tả ca kiểm thử, không phải bộ xác minh JWT. Trong triển khai thật, sử dụng thư viện giao thức được duy trì và cấu hình rõ issuer, audience, thuật toán được chấp nhận cùng nguồn khóa tin cậy. Không dùng việc đọc payload JWT làm bằng chứng token hợp lệ.

### 6.4. Kiểm tra độ nhạy của bài kiểm thử

Chạy ca trên trạng thái cấu hình trước sửa trong môi trường cô lập và xác nhận nó phát hiện được lỗi. Sau đó chạy cùng ca trên trạng thái đã sửa và xác nhận kết quả đạt.

Nếu không thể tái hiện cấu hình cũ an toàn, tạo một biến thể lỗi tương đương trong phạm vi thử nghiệm hoặc ghi rõ giới hạn xác minh. Không khôi phục cấu hình dễ bị khai thác trên môi trường thật chỉ để chứng minh ca kiểm thử có tác dụng.

Một ca luôn vượt qua cả trước và sau sửa có thể đang kiểm tra sai tài khoản, dùng lại token cũ, gọi sai môi trường hoặc chỉ kiểm tra kết quả trung gian.

## 7. Các chi tiết Keycloak dễ làm kết luận sai

### 7.1. Token cũ, phiên và quyền mới không phải cùng một trạng thái

Thay role hoặc group không viết lại nội dung JWT đã phát hành. Phải kiểm tra riêng token cấp trước thay đổi, token cấp mới, yêu cầu refresh, phiên SSO, phiên ở ứng dụng và offline token nếu hệ thống có dùng.

Đăng xuất hoặc chấm dứt phiên không tự bảo đảm mọi API ngừng chấp nhận ngay access token JWT đã cấp. API xác minh cục bộ có thể tiếp tục chấp nhận token tới thời điểm hết hạn nếu không có cơ chế bổ sung. Vì vậy, đặt kỳ vọng theo cách ứng dụng kiểm tra token và truyền tín hiệu thu hồi, rồi đo thời gian thực tế; không ghi một kỳ vọng “thu hồi tức thì” chung cho mọi tích hợp.

Trường hợp role bị gỡ cần có hai bộ kết quả: quyền trong token mới thay đổi ra sao và token cũ còn được chấp nhận tới đâu. Nếu chính sách yêu cầu chặn ngay, thiết kế và kiểm thử thêm cơ chế phù hợp tại hệ thống nhận token, thay vì chỉ rút ngắn thời hạn token rồi coi như đã đáp ứng tức thì.

### 7.2. Cấu hình hostname và proxy phải được kiểm tra từ đường truy cập thật

URL công bố trong OIDC Discovery và URL dùng trong luồng đăng nhập phụ thuộc cách cấu hình hostname và proxy. Header chuyển tiếp chỉ đáng tin khi đường vào và proxy kiểm soát chúng. Ca kiểm thử cần xác minh issuer công khai, scheme HTTPS, callback và cách hệ thống xử lý header giả trên đường truy cập được phép. Tham khảo hướng dẫn [hostname](https://www.keycloak.org/server/hostname) và [reverse proxy](https://www.keycloak.org/server/reverseproxy) của Keycloak.

Không dùng một yêu cầu nội bộ trực tiếp tới nút làm bằng chứng toàn bộ luồng qua bộ cân bằng tải hoạt động đúng. Cũng không coi hostname quản trị riêng là bằng chứng endpoint quản trị đã được cách ly ở mạng; cần kiểm thử quy tắc truy cập thực tế.

### 7.3. Flow và phương thức đăng nhập phải được liệt kê rõ

Chỉ kiểm tra một lần đăng nhập bằng mật khẩu chưa đủ chứng minh MFA được áp dụng. Liệt kê đường đăng nhập có thật: trình duyệt, IdP liên kết, cơ chế khôi phục tài khoản, đăng nhập lại từ phiên còn hiệu lực, yêu cầu nâng mức xác thực và các grant được bật cho client.

Service account không đi qua MFA của người dùng; kiểm thử nó bằng chính sách xác thực client và giới hạn quyền dành cho máy. Nếu một grant không nằm trong thiết kế thì kiểm tra nó bị tắt hoặc bị từ chối. Không bật thêm grant chỉ để thuận tiện viết bài kiểm thử.

### 7.4. Xoay khóa cần xét cả bên phát hành và bên xác minh

Keycloak quản lý trạng thái khóa và có quy trình xoay khóa; ứng dụng nhận token còn có bộ nhớ đệm khóa riêng. Khi sự cố liên quan khóa, lập bảng thời điểm phát hành, `kid`, thời hạn token và thời điểm bên nhận cập nhật tập khóa. Kiểm thử token dùng khóa mới, token hợp lệ trong giai đoạn chuyển tiếp và token không còn được tin cậy theo chính sách đã chọn. Các chi tiết quản trị khóa được mô tả trong [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_realm_keys).

Không mặc định “đổi khóa ký đang hoạt động” đồng nghĩa mọi token ký bằng khóa cũ lập tức bị từ chối. Với khóa bị lộ, tiêu chí an toàn và trình tự xử lý có thể khác quy trình xoay khóa định kỳ; kiểm thử phải phản ánh đúng loại sự cố.

## 8. Chọn hành động sửa chữa theo hiệu quả

Mỗi phát hiện nên dẫn tới một hoặc nhiều lớp cải tiến:

| Lớp | Ví dụ hành động | Bằng chứng nghiệm thu |
| --- | --- | --- |
| Thiết kế | Ràng buộc tenant tại dịch vụ sở hữu tài nguyên | Ca truy cập chéo tenant bị chặn trên các đường đọc và xuất |
| Cấu hình | Giới hạn composite role và quyền quản trị | So sánh cấu hình hiệu lực; kiểm thử danh tính ngoài phạm vi |
| Phòng ngừa thay đổi | Chặn cấu hình client không đáp ứng chính sách trước triển khai | Cấu hình lỗi mẫu làm bước kiểm tra thất bại |
| Phát hiện | Bổ sung quan sát quyết định truy cập nhạy cảm | Sự kiện thử nghiệm tạo cảnh báo đúng và đủ bối cảnh |
| Khôi phục | Bổ sung runbook xử lý bí mật và phiên theo loại tích hợp | Diễn tập chứng minh chặn được đường truy cập mục tiêu |
| Tổ chức | Phân công người duy trì ca kiểm thử và quyền phê duyệt | Có người nhận việc, hạn hoàn thành và tiêu chí đóng |

Ưu tiên theo mức tác động, khả năng xảy ra, khả năng khai thác và độ bao phủ của biện pháp. Một bản hướng dẫn “cẩn thận khi chỉnh role” có thể hữu ích, nhưng không thay thế kiểm tra tự động hoặc giới hạn quyền khi những cơ chế đó khả thi.

Đừng đóng hành động bằng “đã thêm log” nếu chưa chứng minh log có thể trả lời câu hỏi điều tra. Đừng đóng bằng “đã thêm test” nếu chưa xác nhận test phát hiện được trạng thái lỗi.

## 9. Đưa kiểm thử vào vòng đời thay đổi

Một phân bổ thực tế có thể gồm:

- Mỗi thay đổi cấu hình: kiểm tra cấu trúc và chính sách, tính tác động của role/mapper, kiểm thử các điều kiện từ chối liên quan.
- Trước triển khai: thử luồng đăng nhập và nghiệp vụ quan trọng với bản Keycloak, proxy và client tích hợp dự kiến sử dụng.
- Sau triển khai: kiểm tra tổng hợp bằng tài khoản chuyên dụng quyền tối thiểu và dữ liệu tổng hợp; xác nhận cảnh báo không bị mất.
- Định kỳ hoặc trước thay đổi lớn: diễn tập mất nút, lỗi IdP, xoay khóa và khôi phục trong phạm vi đã hoạch định.

Tần suất phụ thuộc rủi ro và chi phí. Không chạy kiểm thử gây tải, khóa tài khoản hoặc gây lỗi hạ tầng như một phép kiểm tra sức khỏe thường xuyên trên tài khoản thật.

Môi trường thử nghiệm cần cố định dữ liệu ban đầu và ghi rõ phiên bản cấu hình. Tránh để các ca cùng sửa một realm, thay khóa hoặc thay chính sách phiên của nhau. Nếu kiểm thử có thay đổi toàn cục, cấp phạm vi riêng hoặc chạy tuần tự với bước phục hồi được kiểm chứng.

Với nâng cấp Keycloak, chạy lại ca hồi quy phát sinh từ sự cố trên phiên bản đích. Tên tùy chọn, mặc định và hành vi tính năng có thể thay đổi giữa các phiên bản; báo cáo phải gắn kết quả với phiên bản thực tế đã chạy.

## 10. Mẫu báo cáo và theo dõi hành động

Có thể dùng cấu trúc ngắn sau:

```text
Incident ID:
Mức độ và phạm vi tác động:
Thời gian xảy ra / phát hiện / khống chế / khôi phục:
Các realm, client và tài nguyên nghiệp vụ liên quan:
Tóm tắt tác động đã xác nhận:
Điều chưa biết và giới hạn của bằng chứng:
Diễn tiến cùng tham chiếu bằng chứng:
Tác nhân kích hoạt:
Cơ chế gây lỗi:
Điều kiện góp phần:
Kiểm soát đã hoạt động và kiểm soát còn thiếu:
Biện pháp đã thực hiện và rủi ro còn lại:
Bất biến cần bảo đảm:
Ca kiểm thử phòng ngừa và nơi chạy:
Hành động / người phụ trách / hạn / tiêu chí nghiệm thu:
Kết quả kiểm chứng, phiên bản và cấu hình sử dụng:
Ngày rà soát hiệu quả tiếp theo:
```

Ví dụ một hành động cụ thể:

> Trong lần phát hành kế tiếp, đội sở hữu API báo cáo bổ sung kiểm tra tenant trên cả tạo tác vụ xuất và tải tệp. Hoàn thành khi IR-011-03 và IR-011-04 thất bại trên trạng thái cũ ở môi trường cô lập, đạt trên bản sửa, đồng thời IR-011-01 vẫn thành công. Kết quả lưu cùng phiên bản API và cấu hình realm đã kiểm tra.

Một hành động khác có thể xử lý mô hình role với người phụ trách riêng. Việc chia trách nhiệm rõ giúp tránh sửa một lớp rồi bỏ quên lớp còn lại.

## 11. Đánh giá hiệu quả sau khi triển khai

Theo dõi số liệu gắn với cơ chế sự cố, chẳng hạn:

- Tỷ lệ các đường truy cập nhạy cảm có ca cho phép và ca từ chối tương ứng.
- Thời gian từ phát sinh hành vi mẫu tới cảnh báo có đủ thông tin điều tra.
- Thời gian thực tế để chặn quyền truy cập theo từng loại phiên và token.
- Tỷ lệ hành động đã nghiệm thu so với các hành động còn quá hạn.
- Số lần kiểm tra cấu hình hoặc kiểm thử đầu cuối chặn được lỗi tương tự trước triển khai.

Không dùng số lượng test hoặc số trang báo cáo làm thước đo chính. Một ca từ chối đúng ranh giới tin cậy có thể giá trị hơn nhiều ca đăng nhập thành công giống nhau.

Không thấy tái diễn trong một thời gian ngắn cũng chưa chứng minh đã loại bỏ nguyên nhân. Cần kết hợp kết quả tái hiện, kiểm thử sau sửa, trạng thái triển khai thực tế và tín hiệu theo dõi đủ đại diện.

## 12. Tự kiểm tra kiến thức

1. Vì sao “proxy mới làm lỗi đăng nhập” là mô tả chưa đủ để đóng rà soát nguyên nhân?
2. Trong sự cố cấp quyền vượt tenant, kiểm thử tại Keycloak và tại API khác nhau ở điểm nào?
3. Vì sao cần chạy cả token cũ và token mới sau khi gỡ role?
4. Một test trả 403 đã đủ chứng minh thao tác xuất báo cáo bị chặn hoàn toàn chưa?
5. Làm thế nào xác nhận test vừa bổ sung thực sự có khả năng phát hiện lỗi cũ?
6. Khi thiếu log, cần diễn đạt phạm vi kết luận như thế nào để không biến “chưa thấy” thành “không xảy ra”?

Sau bài học, người học cần có thể tạo một chuỗi truy vết rõ ràng: **bằng chứng → cơ chế gây lỗi → bất biến an toàn → hành động sửa → ca kiểm thử → kết quả nghiệm thu**. Chuỗi này biến kinh nghiệm ứng phó sự cố thành khả năng phòng ngừa có thể duy trì trong quá trình vận hành Keycloak.