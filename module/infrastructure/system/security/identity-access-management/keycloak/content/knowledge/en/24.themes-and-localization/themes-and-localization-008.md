# Triển khai theme và kiểm tra sau nâng cấp

## 1. Theme là một thành phần phát hành của hệ thống xác thực

Một theme Keycloak gồm template, message và tài nguyên trình duyệt. Nó có thể làm thay đổi cách người dùng đăng nhập, hoàn thành MFA, khôi phục tài khoản hoặc đọc email hành động.

Vì vậy, triển khai theme cần có phiên bản, bằng chứng kiểm thử và đường quay lại. Việc sao chép một file CSS vào một node rồi thấy trang đầu hiển thị đúng chưa chứng minh bản phát hành đã hoàn tất.

Cần quản lý hai thay đổi riêng:

| Thay đổi | Nội dung |
| --- | --- |
| Phân phối artifact | Đưa đúng file theme tới những instance phục vụ request |
| Chọn theme | Cấu hình realm hoặc thành phần dùng đúng tên và loại theme |

Một artifact có sẵn trên máy chủ chưa tự được realm sử dụng. Ngược lại, cấu hình realm trỏ tới một tên theme chưa có trên mọi node có thể gây lỗi không ổn định.

Bài học áp dụng cho việc phát hành theme và kiểm tra tương thích sau nâng cấp Keycloak, không phụ thuộc framework ứng dụng.

## 2. Ghi nhận hợp đồng tương thích

Mỗi bản theme nên biết nó được kiểm thử với những điều kiện nào:

```text
Theme name và phiên bản
Loại theme: login, email hoặc loại khác được hỗ trợ
Keycloak version đã kiểm thử
Parent và các tài nguyên kế thừa
Template hoặc fragment ghi đè
Locale được hỗ trợ
Tài nguyên hoặc dịch vụ bên ngoài nếu có
Cách đóng gói và phân phối
```

Tên parent như `keycloak` hoặc `keycloak.v2` phải phù hợp với loại theme và bản phân phối. Không giả định parent, selector CSS hay biến template ổn định qua mọi phiên bản.

Login, email, Account Console và Admin Console có cấu trúc và cơ chế tùy biến khác nhau theo thế hệ. Kiểm thử một login theme không chứng minh một theme khác cũng tương thích.

Dùng phiên bản base image hoặc bản phân phối được xác định rõ. Một artifact xây dựng dựa trên phiên bản không cố định khó tái tạo khi xuất hiện lỗi.

## 3. Hai cách phân phối tài nguyên thường gặp

### Thư mục theme

Cấu trúc minh họa:

```text
<KEYCLOAK_HOME>/themes/acme-r12/
  login/
    theme.properties
    resources/
      css/
        brand.css
      img/
        logo.svg
    messages/
      messages_vi.properties
```

Có thể đóng gói thư mục trong image hoặc phân phối bằng một cơ chế mount có phiên bản và quyền phù hợp. Đường dẫn thật phụ thuộc bản phân phối và cách triển khai.

### Archive tài nguyên theme

Keycloak cũng có cơ chế đóng gói theme bằng archive được hỗ trợ. Một cấu trúc thường gặp có dạng:

```text
META-INF/
  keycloak-themes.json
theme/
  acme-r12/
    login/
      theme.properties
      resources/
      messages/
```

Ví dụ metadata cho artifact chỉ cung cấp login theme:

```json
{
  "themes": [
    {
      "name": "acme-r12",
      "types": ["login"]
    }
  ]
}
```

Archive theo cơ chế này thường được phân phối dưới dạng `.jar` tài nguyên; điều đó không yêu cầu viết mã ứng dụng bằng Java. Cần tuân thủ cấu trúc đóng gói của phiên bản và đặt artifact vào vị trí provider được hỗ trợ.

Với server chạy từ image đã tối ưu hóa, thực hiện bước chuẩn bị hoặc build image theo quy trình bản phân phối khi thêm provider artifact. Không mặc định copy thêm vào một container đang chạy luôn đủ để server phát hiện và sử dụng đúng.

Chọn cách phân phối phù hợp quy trình vận hành, nhưng giữ cùng nguyên tắc: artifact xác định được, có thể tái tạo và nhất quán trên các node.

## 4. Kiểm tra artifact trước khi triển khai

Một bước kiểm tra phát hành nên xác nhận:

- Tên theme, loại theme và metadata khớp cấu trúc file.
- Parent có mặt trong bản Keycloak đích.
- Các file được tham chiếu thật sự tồn tại, với đúng chữ hoa/thường.
- Message bundle có encoding và placeholder đúng.
- Danh sách style hoặc script không vô tình làm mất tài nguyên nền cần thiết.
- Không có client secret, token, khóa riêng, file cấu hình môi trường hoặc dữ liệu thử nghiệm nhạy cảm trong artifact.
- Những template ghi đè có nguồn và phần chênh lệch được nhận diện.
- Quyền đọc và ghi phù hợp với tiến trình chạy Keycloak.

Tài nguyên theme được gửi tới trình duyệt không phải kho bí mật. Đồng thời, template được server xử lý là nội dung triển khai đáng tin cậy; không nhận một template tùy ý từ khách hàng rồi coi nó như ảnh hoặc CSS không có rủi ro.

Có thể lưu checksum hoặc định danh artifact trong thông tin phát hành để đối chiếu file đang chạy với file đã kiểm thử. Không dựa duy nhất vào tên file nếu cùng tên đó có thể bị ghi đè nhiều lần.

## 5. Ưu tiên image hoặc artifact bất biến

Sửa trực tiếp trong container đang chạy tạo ra trạng thái khó tái hiện:

```text
Node A có bản sửa tay
Node B có artifact cũ
Node mới khởi động từ image không có bản sửa
```

Thay vào đó, xây dựng bản phát hành có theme trong image hoặc dùng nguồn phân phối tài nguyên đã được đánh phiên bản. Sau triển khai, có thể xác định instance nào đang dùng artifact nào.

Một mount thư mục không tự làm nội dung bất biến. Nếu nguồn mount bị sửa tại chỗ, các node có thể đọc khác thời điểm hoặc cache khác nhau. Cần kiểm soát phiên bản, quyền ghi và chiến lược cập nhật.

Không để tiến trình ứng dụng hoặc một endpoint upload công khai tùy ý sửa theme sản xuất. Thay theme nên đi qua đường phát hành được quản lý.

## 6. Triển khai hai giai đoạn trên cluster

Một trình tự có thể là:

```mermaid
flowchart LR
    BUILD[Xây artifact và kiểm thử] --> DIST[Phân phối tới mọi node cần thiết]
    DIST --> CHECK[Xác nhận tên theme và asset khả dụng]
    CHECK --> SELECT[Chọn theme cho realm thử nghiệm hoặc canary]
    SELECT --> SMOKE[Kiểm tra luồng thật]
    SMOKE --> ROLLOUT[Áp dụng phạm vi dự kiến]
    ROLLOUT --> WATCH[Theo dõi và giữ đường rollback]
```

Trước khi đổi lựa chọn theme của realm, bảo đảm các instance có thể nhận request đã có tài nguyên cần thiết. Cấu hình realm thường là dữ liệu dùng chung, trong khi file theme có thể là dữ liệu cục bộ của từng node.

Nếu chỉ cập nhật một node rồi đổi realm ngay, request qua load balancer có thể thành công hoặc thất bại tùy node.

Một theme có tên phiên bản mới, chẳng hạn `acme-r12`, giúp tách tài nguyên mới với bản cũ. Giữ bản cũ trong giai đoạn chuyển đổi nếu cần phục vụ những trang, cache hoặc đường rollback còn sử dụng nó.

Việc triển khai rolling theme không tự cho phép nâng cấp rolling mọi phiên bản server. Khả năng chạy lẫn các phiên bản Keycloak còn phụ thuộc hỗ trợ nâng cấp, schema và quy trình của sản phẩm.

## 7. Chọn theme theo đúng loại và đọc lại cấu hình

Realm có thể có những lựa chọn riêng cho login và email theo khả năng được hỗ trợ. Chọn login theme không tự đổi email theme hoặc mọi giao diện khác.

Có thể thực hiện qua Admin Console hoặc Admin REST API theo hợp đồng phiên bản. Các field cấu hình có thể gồm những tên như `loginTheme` và `emailTheme` trong representation tương ứng.

Khi tự động hóa:

1. Xác định đúng realm và môi trường.
2. Đọc lựa chọn hiện tại và lưu thông tin cần cho rollback.
3. Chỉ thay những field được giao quản lý.
4. Đọc lại cấu hình để xác nhận tên đã được lưu.
5. Mở một giao dịch xác thực mới để kiểm tra theme hiệu lực.

Không gửi lại một representation toàn realm chưa được kiểm soát chỉ để thay một field theme. Việc cập nhật cần giữ những cấu hình ngoài phạm vi theo đúng ngữ nghĩa endpoint.

Một trang trông giống theme gốc có thể là do fallback, cache hoặc lựa chọn chưa hiệu lực; không kết luận triển khai thành công chỉ vì trang vẫn mở được.

## 8. Cache có nhiều lớp khác nhau

| Lớp | Dữ liệu có thể được giữ |
| --- | --- |
| Keycloak | Theme, template và tài nguyên theo cấu hình |
| Reverse proxy hoặc CDN | Response tài nguyên tĩnh |
| Trình duyệt | CSS, JavaScript, font, ảnh và các response được phép cache |

Xử lý cache ở một lớp không tự xóa dữ liệu ở những lớp khác. “Xóa cache rồi thử lại” cần nói rõ cache nào và phạm vi nào.

Trong phát triển, có thể điều chỉnh cache bằng option đúng phiên bản để tăng tốc vòng sửa. Trong sản xuất, giữ chính sách phù hợp với cách đánh phiên bản tài nguyên; không mang mọi cấu hình debug hoặc tắt cache từ máy phát triển sang mặc định vận hành.

Khi dùng file có content hash hoặc cơ chế hỗ trợ rolling theme của phiên bản, kiểm tra template và cấu hình tham chiếu đúng tài nguyên. Đổi tên file mà không đổi đường tham chiếu không giải quyết cache.

Không thêm query ngẫu nhiên vào mọi URL như một cách thay thế cho quản lý bản phát hành. Cần biết những asset nào đã thay và phiên bản nào còn cần được giữ.

## 9. URL tài nguyên, proxy và chính sách nội dung

Tài nguyên nên được tham chiếu theo cơ chế mà theme engine và parent cung cấp, thay vì hardcode một đường dẫn tài nguyên nội bộ đã quan sát trên một node.

Ví dụ trong template login có thể gặp cách tham chiếu dựa trên biến tài nguyên được cung cấp:

```ftl
${url.resourcesPath}/css/brand.css
```

Cần dùng đúng ngữ cảnh và cách escaping của template. Trong `theme.properties`, các thuộc tính style cũng có cơ chế phân giải riêng; không trộn cú pháp giữa hai nơi.

Kiểm tra ở địa chỉ công khai thật sau reverse proxy:

- Scheme và hostname không trỏ về địa chỉ nội bộ.
- Tiền tố đường dẫn được xử lý đúng.
- CSS, script, font và ảnh trả về nội dung cùng MIME type phù hợp.
- Không có mixed content.
- Content Security Policy không chặn một phụ thuộc cần thiết.
- CORS hoặc quy tắc CDN, nếu có, đúng phạm vi.

Không nới chính sách nội dung rộng để che việc một script không được thiết kế phù hợp. Với trang đăng nhập, phụ thuộc bên ngoài còn liên quan tính riêng tư và khả dụng của luồng xác thực.

## 10. Kiểm tra tương thích template sau nâng cấp

Nâng cấp Keycloak có thể thay parent, biến template, markup, CSS class, script hoặc màn hình mới. Những file không ghi đè sẽ lấy từ parent mới theo cơ chế kế thừa, nhưng những file đã ghi đè cần được xem xét riêng.

Quy trình so sánh:

```text
Parent cũ
    + phần tùy chỉnh đã giữ
    so với
Parent mới
```

Với từng file ghi đè, xác định:

- Tùy chỉnh nào vẫn cần?
- Upstream đã thay hợp đồng, field hoặc điều kiện nào?
- Có thể bỏ file ghi đè và trở lại kế thừa không?
- Có script hoặc selector cũ không còn phù hợp?
- Có thông tin trợ năng hoặc phương thức xác thực mới cần được giữ?

Không chỉ xem trang render có exception hay không. Một template cũ có thể vẫn render nhưng thiếu field hoặc điều kiện cần cho một luồng ít dùng.

Giữ nguyên form action động, dữ liệu giao dịch và các thành phần cần cho phương thức xác thực. Không sửa nhanh bằng cách bỏ điều kiện hoặc hidden field mà chưa hiểu chức năng.

## 11. Ma trận server và theme cần được kiểm chứng

Có thể lập một bảng tương thích:

| Server | Theme | Mục tiêu |
| --- | --- | --- |
| Phiên bản hiện tại | Theme hiện tại | Baseline trước thay đổi |
| Phiên bản đích | Theme ứng viên | Bản phát hành cần đạt |
| Phiên bản đích | Theme dự phòng | Kiểm tra đường rollback theme nếu dự kiến dùng |
| Tập phiên bản đang cùng phục vụ request, nếu được hỗ trợ | Artifact tương ứng | Chứng minh giai đoạn chuyển tiếp thực tế |

Một theme cũ không tự tương thích server mới chỉ vì tên parent vẫn tồn tại. Nếu rollback bằng cách đổi theme về bản cũ, bản cũ đó phải được kiểm thử trên server đang chạy.

Rollback theme và rollback server là hai việc khác nhau. Đổi theme không yêu cầu mặc định restore database; còn quay lại server sau thay đổi schema phải theo kế hoạch nâng cấp và khôi phục đã được hỗ trợ.

Không dùng một quy trình rollback chưa diễn tập làm bằng chứng rằng thay đổi có thể quay lại an toàn.

## 12. Kiểm thử chức năng theo các luồng được hỗ trợ

| Nhóm | Ca cần xem xét |
| --- | --- |
| Đăng nhập | Thành công, sai credential, tài khoản không được phép theo chính sách |
| MFA | OTP, passkey, WebAuthn hoặc phương thức thực tế đang dùng |
| Required action | Đổi mật khẩu, xác minh email, cập nhật dữ liệu theo cấu hình |
| Liên kết IdP | Nút lựa chọn, chuyển hướng, callback và lỗi upstream |
| Organization nếu dùng | Bước nhận diện, chọn ngữ cảnh và thông báo không đủ membership |
| Phiên | Hết hạn, thao tác back, bắt đầu lại và logout |
| Ngôn ngữ | Tiếng Việt, locale dự phòng, placeholder và ký tự đặc biệt |
| Trợ năng | Label, focus, bàn phím, thông báo lỗi và trình đọc màn hình |
| Thiết bị | Màn hình nhỏ, zoom và những chế độ hiển thị hỗ trợ |

Ảnh so sánh có ích cho bố cục nhưng không thay kiểm tra tương tác. Cần hoàn thành các bước thực tế và xác nhận form gửi đúng, không chỉ mở từng URL rồi thấy HTML.

Nếu thay email theme, kiểm tra riêng nội dung HTML và văn bản, link hành động, hostname công khai, locale và hành vi khi hình bị chặn. Không để link chứa dữ liệu nhạy cảm xuất hiện trong artifact hoặc log kiểm thử không được bảo vệ.

## 13. Smoke test sau triển khai

Một bộ smoke test ngắn nên xác nhận:

1. Realm đang chọn đúng tên và loại theme.
2. Request qua đường công khai tải được asset cần thiết.
3. Không có lỗi template hoặc script liên quan trong log và trình duyệt.
4. Đăng nhập bằng tài khoản thử nghiệm hoàn tất.
5. Một ca lỗi hiển thị đúng và có cách tiếp tục.
6. Một bước MFA hoặc required action quan trọng hoạt động.
7. Ngôn ngữ và focus bàn phím cơ bản còn đúng.
8. Các node thực sự phục vụ cùng bản đã kiểm thử.

Với thay đổi ảnh hưởng master hoặc đường đăng nhập quản trị, phải có đường quản trị và khôi phục đã được xác minh trước đó. Một theme đăng nhập hỏng có thể làm người vận hành không hoàn tất đăng nhập, dù server vẫn chạy.

Không sửa thêm thủ công trên một node trong lúc xác nhận rồi bỏ quên sự khác biệt. Nếu cần sửa, tạo artifact mới và lặp lại phạm vi kiểm tra phù hợp.

## 14. Chẩn đoán những lỗi thường gặp

| Triệu chứng | Điểm cần kiểm tra |
| --- | --- |
| Theme không xuất hiện trong lựa chọn | Tên, loại, cấu trúc đóng gói, vị trí phân phối và bước chuẩn bị server |
| Trang về giao diện gốc hoặc không như mong muốn | Lựa chọn realm, fallback, parent và cache |
| Asset trả `404` | Đường dẫn, chữ hoa/thường, đóng gói thiếu file và URL công khai |
| CSS tải nhưng bố cục mất nền | Danh sách style đã thay giá trị kế thừa hoặc sai parent |
| Lúc đúng lúc sai | Các node khác artifact, cache hoặc định tuyến |
| Lỗi biến template sau nâng cấp | Template ghi đè cũ không còn tương thích ngữ cảnh mới |
| Trang đầu đúng nhưng OTP hoặc reset hỏng | Kiểm thử chưa bao phủ template hoặc fragment dùng chung |
| Tiếng Việt lỗi dấu hoặc hiện key | Encoding, message bundle, locale và placeholder |
| Browser báo script bị chặn | CSP, nguồn tài nguyên hoặc phụ thuộc chưa phù hợp |
| Đăng nhập không hoàn tất dù giao diện đẹp | Form action, field, script hoặc dữ liệu giao dịch bị thay sai |

Điều tra bằng request cụ thể, node phục vụ, phiên bản artifact và log phù hợp. Không ghi token, password, OTP, assertion hoặc toàn bộ URL callback vào báo cáo lỗi.

Không coi việc tắt CSP, bỏ kiểm tra hoặc ẩn thông báo lỗi là cách sửa một bản theme chưa tương thích.

## 15. Rollback theo lỗi và phạm vi

Xác định trước những dấu hiệu cần quay lại, chẳng hạn không hoàn tất đăng nhập, một phương thức MFA quan trọng hỏng, lỗi template tăng hoặc control cần thiết không sử dụng được.

Một đường rollback theme có thể gồm:

```text
Dừng mở rộng phạm vi phát hành
Xác định artifact và lựa chọn theme trước đó
Chuyển realm về theme đã kiểm thử tương thích server hiện tại
Xử lý cache đúng phạm vi theo kế hoạch
Chạy lại smoke test
Theo dõi hành vi và ghi nhận kết quả
```

Giữ artifact cũ đủ lâu theo kế hoạch để không mất đường quay lại hoặc làm asset của trang đang mở biến mất.

Nếu lỗi bắt nguồn từ server mới hoặc thay đổi schema, đổi theme có thể chưa đủ. Khi đó dùng quy trình khôi phục server và dữ liệu đã chuẩn bị, không tự suy rằng chỉ cần chạy lại image cũ.

Sau rollback, xử lý bản lỗi trong nguồn và quy trình phát hành. Không để một bản sửa tay trở thành trạng thái vận hành không có phiên bản.

## 16. Hồ sơ phát hành tối thiểu

Một bản ghi có ích gồm:

| Thông tin | Mục đích |
| --- | --- |
| Theme name, artifact và checksum | Xác định đúng nội dung đang chạy |
| Keycloak và parent đã kiểm thử | Tái hiện hợp đồng tương thích |
| Realm và loại theme áp dụng | Giới hạn phạm vi thay đổi |
| Kết quả kiểm thử trước và sau phát hành | Chứng minh chức năng và giao diện |
| Cache cùng chiến lược chuyển tiếp | Giải thích hành vi khi triển khai nhiều node |
| Bản dự phòng và điều kiện rollback | Có hành động rõ khi lỗi |
| Chủ sở hữu | Duy trì sau những lần nâng cấp tiếp theo |

Triển khai theme hoàn tất khi artifact nhất quán, lựa chọn theme đúng và các luồng xác thực quan trọng đã được kiểm chứng trên đường truy cập thật. Một quy trình có phiên bản, kế thừa có kiểm soát và kiểm thử sau nâng cấp giúp giao diện thương hiệu tiếp tục phục vụ đúng chức năng của hệ thống danh tính.