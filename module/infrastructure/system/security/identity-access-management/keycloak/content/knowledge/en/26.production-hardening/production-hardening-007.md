# Brute-force protection, giới hạn tải và chống tự động hóa lạm dụng

## Mục tiêu và phạm vi

Máy chủ danh tính phải cho phép người dùng đăng nhập, ứng dụng refresh token và dịch vụ tự động xác thực. Cũng chính các endpoint đó có thể bị lợi dụng để đoán mật khẩu, thử credential bị lộ, tạo tài khoản rác, gửi email hàng loạt hoặc làm cạn tài nguyên.

Trong chương **Bảo vệ sản xuất**, bài học này giúp bạn:

- Phân biệt brute force, password spraying, credential stuffing và quá tải dịch vụ.
- Cấu hình brute-force protection của realm với sự cân bằng giữa an ninh và khả năng truy cập của người dùng thật.
- Thiết kế giới hạn theo nguồn, endpoint và ngân sách hệ thống, đồng thời hiểu giới hạn của mỗi cách phân loại.
- Dùng load shedding để tránh hàng đợi tăng không kiểm soát.
- Kiểm thử, quan sát và ứng phó với tự động hóa lạm dụng mà vẫn duy trì luồng OIDC/SAML hợp lệ.

Ví dụ sử dụng Keycloak cho cổng học tập, API và dịch vụ báo cáo. Nội dung áp dụng cho hạ tầng bảo mật chung, không phụ thuộc ngôn ngữ hay framework ứng dụng. Các ngưỡng số trong ví dụ là dữ liệu để phân tích, không phải giá trị mặc định hoặc khuyến nghị áp dụng nguyên trạng.

## 1. Xác định hành vi cần ngăn chặn

### 1.1. Các kiểu tấn công không giống nhau

| Hành vi | Mẫu quan sát điển hình | Vì sao một ngưỡng đơn lẻ chưa đủ? |
|---|---|---|
| Brute force một tài khoản | Nhiều lần thử sai với cùng danh tính | Khóa tài khoản có thể hạn chế đoán nhưng bị lợi dụng để chặn chủ tài khoản |
| Password spraying | Thử ít mật khẩu phổ biến trên nhiều tài khoản | Mỗi tài khoản có thể chưa chạm ngưỡng khóa |
| Credential stuffing | Thử các cặp tên/mật khẩu bị lộ từ nơi khác | Một số lần thử thành công, không chỉ tăng lỗi đăng nhập |
| Đoán OTP hoặc recovery code | Thử nhiều mã ngắn trong bước xác thực | Có thể diễn ra sau khi mật khẩu đã đúng |
| Tự động đăng ký/khôi phục | Tạo tài khoản rác hoặc gửi email liên tục | Không nhất thiết tạo lỗi mật khẩu để detector phát hiện |
| Flood endpoint | Nhiều request gây CPU, I/O hoặc hàng đợi lớn | Có thể không gắn với tài khoản có thật |
| Lạm dụng client hợp lệ | Một ứng dụng tạo quá nhiều token/refresh | Có thông tin xác thực đúng nhưng vẫn dùng quá nhiều tài nguyên |

Credential stuffing không phải bài toán chỉ giải bằng giới hạn mật khẩu sai. Nếu kẻ tấn công có credential đúng, cần MFA/phương thức chống phishing, kiểm soát phiên và phát hiện hành vi bất thường phù hợp.

### 1.2. Request không đồng nghĩa một lần đăng nhập

Một lần đăng nhập bằng trình duyệt có thể gồm discovery, tải trang, tài nguyên giao diện, gửi form, chuyển hướng IdP và callback. Một tác vụ máy có thể gọi token endpoint nhiều lần mà không mở trang đăng nhập.

Vì vậy, câu “cho phép 10 request mỗi phút” chưa đủ để đánh giá trải nghiệm hoặc mức bảo vệ. Phải nêu rõ:

```text
Endpoint hoặc loại thao tác nào?
Đếm theo IP, tài khoản, client, realm hay toàn hệ thống?
Cửa sổ thời gian và burst là bao nhiêu?
Từ chối ở đâu, trả kết quả gì?
Lưu trạng thái ở đâu và có dùng chung giữa các node không?
```

## 2. Tách bốn lớp kiểm soát

| Lớp | Mục tiêu chính | Ví dụ | Không thay thế được |
|---|---|---|---|
| Brute-force protection | Hạn chế thử credential đối với danh tính | Khóa tạm sau chuỗi xác thực sai | Giới hạn toàn bộ traffic hoặc chống bot phân tán |
| Rate limiting | Hạn chế tốc độ/thể tích thao tác theo một khóa phân loại | Ngân sách cho nguồn hoặc nhóm endpoint | Xác thực danh tính và phát hiện credential đúng bị đánh cắp |
| Load shedding | Từ chối sớm khi hệ thống không thể xử lý đúng hạn | Giới hạn hàng đợi | Chọn công bằng ai được dùng tài nguyên hoặc phân biệt người/bot |
| Chống tự động hóa lạm dụng | Tăng chi phí lạm dụng, đánh giá rủi ro và giảm bề mặt | Challenge, chống tài khoản rác, MFA, quan sát hành vi | Năng lực xử lý cơ bản và kiểm soát giao thức |

```mermaid
flowchart LR
    C[Client / Người dùng] --> E[Biên mạng: giới hạn nguồn và endpoint]
    E --> K[Keycloak: xác thực và brute-force protection]
    K --> R[Chính sách phiên, MFA và quyền]
    E --> O[Quan sát tập trung]
    K --> O
    R --> O
```

Load shedding có thể tồn tại ở cả biên và node Keycloak. Nó bảo vệ khả năng phục hồi khi lưu lượng vượt dự kiến, kể cả lúc nguyên nhân là người dùng thật hoặc một client bị lỗi.

## 3. Brute-force protection của Keycloak

### 3.1. Bật và xác minh theo realm

Trong Admin Console, vào **Realm settings → Security defenses → Brute force detection** và chọn chế độ phù hợp. Tài liệu Keycloak mô tả khóa tạm, khóa vĩnh viễn hoặc chuyển từ tạm sang vĩnh viễn. Các cơ chế bảo vệ nhắm vào xác thực dễ bị đoán như mật khẩu, OTP và recovery code; phạm vi cụ thể cần đối chiếu phiên bản và flow đang dùng. Tham khảo [Keycloak: Brute force attacks](https://www.keycloak.org/docs/latest/server_admin/#_brute_force_attacks).

Không giả định các realm đã được bật chỉ vì một realm mẫu có cấu hình. Kiểm kê riêng realm người dùng, realm quản trị và các flow thực sự được cho phép. Với IdP ngoài hoặc LDAP, cần hiểu bên nào xác minh credential và bên nào áp dụng chính sách thất bại.

### 3.2. Đọc ý nghĩa tham số

Các tên thường gặp cần được đối chiếu với giao diện phiên bản triển khai:

| Nhóm tham số | Câu hỏi vận hành |
|---|---|
| Max Login Failures | Bao nhiêu thất bại kích hoạt bước xử lý? |
| Strategy to increase wait time | Thời gian chờ tăng theo chiến lược nào? |
| Wait Increment, Max Wait | Mức tăng và giới hạn chờ là bao nhiêu? |
| Failure Reset Time | Khi nào chuỗi thất bại được đặt lại? |
| Quick Login Check, Minimum Quick Login Wait | Xử lý những lần thử quá sát nhau thế nào? |
| Maximum temporary Lockouts | Nếu dùng chế độ kết hợp, khi nào chuyển khóa vĩnh viễn? |

Đây không phải một bộ đếm request HTTP chung. Đừng suy ra chính xác số lần gọi hoặc thời gian khóa bằng công thức của một phiên bản cũ; xem thuật toán tương ứng trong [hướng dẫn quản trị Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_brute_force_attacks) và thử hành vi thực tế.

Phân biệt giây, mili giây và các khoảng thời gian trong giao diện. Một giá trị sai đơn vị có thể khiến người dùng bị khóa ngoài dự kiến hoặc làm biện pháp gần như không có tác dụng.

### 3.3. Ví dụ lựa chọn chính sách

Giả sử một cổng học tập có nhiều người dùng ít kinh nghiệm. Họ thường nhầm mật khẩu, nhưng đội hỗ trợ có khả năng xử lý tài khoản bị khóa khá hạn chế. Nhóm thiết kế có thể bắt đầu thử **khóa tạm có thời gian tăng và giới hạn trên**, thay vì khóa vĩnh viễn ngay sau vài lỗi.

Trong môi trường thử, tạo một tài khoản chuyên dùng và đo:

1. Người dùng thử sai rải rác có hoàn tất đăng nhập được không?
2. Chuỗi sai liên tục tạo thời gian chờ như thiết kế không?
3. Thử đúng trong lúc bị khóa cho kết quả gì?
4. Sau khi hết thời gian chờ, việc đăng nhập và trạng thái thất bại thay đổi ra sao?
5. Người hỗ trợ có thể xác minh chủ tài khoản và khôi phục an toàn không?

Ngưỡng cuối cùng cần dựa vào tỷ lệ nhầm của người thật, độ mạnh credential, MFA, mức lạm dụng và chi phí hỗ trợ. “Càng ít lần sai càng an toàn” là cách nhìn thiếu phần tác động lên khả năng truy cập.

### 3.4. Khóa tài khoản có thể trở thành công cụ gây DoS

Nếu kẻ tấn công biết username của giảng viên và gửi đủ lần thử sai, họ có thể khiến giảng viên bị khóa. Khóa vĩnh viễn làm tác động kéo dài tới khi có người xử lý.

Biện pháp giảm tác động gồm:

- Hạn chế thử từ nguồn đáng ngờ trước khi request tới lớp xác thực tốn tài nguyên.
- Có thời gian chờ và chính sách khôi phục phù hợp từng nhóm người dùng.
- Theo dõi số tài khoản bị nhắm từ cùng nguồn và một tài khoản bị nhắm từ nhiều nguồn.
- Bảo vệ tài khoản quản trị bằng MFA/phương thức xác thực mạnh và đường truy cập hạn chế.
- Chuẩn bị quy trình hỗ trợ không tiết lộ trạng thái hoặc mở khóa chỉ dựa trên một email tự nhận.

Việc khóa đăng nhập không tự động thu hồi mọi access token hoặc kết thúc mọi phiên đã cấp trước đó. Nếu nghi tài khoản đã bị chiếm, đánh giá xử lý phiên, credential và token theo phạm vi sự cố.

## 4. Giới hạn tốc độ ở biên: khóa phân loại phải đáng tin

### 4.1. Không chỉ dùng địa chỉ IP

IP là tín hiệu hữu ích để chặn một nguồn gửi nhiều request, nhưng có các giới hạn:

- Nhiều học viên có thể dùng chung NAT của trường hoặc doanh nghiệp.
- Mạng di động có thể thay đổi IP và chia sẻ địa chỉ cho nhiều người.
- Botnet có thể phân tán lưu lượng trên nhiều IP.
- Một client máy có thể dùng nhiều kết nối hợp lệ từ cùng địa chỉ.

Vì vậy, chính sách thường kết hợp ngân sách theo nguồn, endpoint, realm và tổng hệ thống. Với tín hiệu tài khoản hoặc client, phải hiểu dữ liệu nào đã được xác thực ở thời điểm đưa ra quyết định.

Một giá trị `client_id` trong request chưa được xác thực không đủ để tạo ngoại lệ không giới hạn. Kẻ tấn công có thể tự gửi tên của client được ưu tiên. Tương tự, không tin một header tự khai `X-Trusted-Client: true` từ Internet.

### 4.2. IP sau reverse proxy

Nếu Keycloak hoặc limiter chỉ nhìn IP của load balancer, mọi người dùng có thể bị gom vào cùng một bucket. Nếu nó tin mọi `X-Forwarded-For`, kẻ tấn công có thể thay giá trị để né giới hạn hoặc đổ lỗi cho người khác.

Cần thiết kế chuỗi proxy rõ ràng:

1. Chỉ cho phép đường truy cập backend từ nguồn đã được quản lý.
2. Proxy xác lập hoặc làm sạch forwarded headers theo chính sách, không giữ nguyên dữ liệu tùy ý.
3. Keycloak chỉ chấp nhận loại header và nguồn proxy cần thiết.
4. Limiter và log dùng cùng cách hiểu địa chỉ nguồn hiệu lực.
5. Thử request có header giả từ bên ngoài và đường truy cập trực tiếp backend.

Tùy chọn proxy và nguồn được tin cần theo phiên bản triển khai; xem [Keycloak: Configuring a reverse proxy](https://www.keycloak.org/server/reverseproxy). Bật TLS giữa proxy và Keycloak không làm một header giả tự trở nên đúng.

### 4.3. Phân nhóm endpoint theo hành vi

| Nhóm thao tác | Đặc tính | Cách cân nhắc giới hạn |
|---|---|---|
| Trang và form đăng nhập | Một flow có nhiều request, có thể tốn xác minh credential | Tách tài nguyên giao diện khỏi thao tác nhạy cảm; theo dõi lỗi và số danh tính |
| Token endpoint | Nhiều grant type, có token exchange/refresh hợp lệ | Theo nhu cầu thực của client và chi phí; tránh một ngưỡng quá thấp cho mọi grant |
| Đăng ký | Có thể tạo người dùng và gửi email | Ngân sách tạo tài khoản, challenge phù hợp, giới hạn email |
| Quên mật khẩu/gửi lại email | Dễ bị lạm dụng gây phiền hoặc tăng chi phí | Kiểm soát nguồn, tài khoản/đích theo thiết kế và ngân sách gửi |
| Discovery/JWKS | Có tính công khai, được nhiều client tự động đọc | Cho phép cache an toàn; tránh giới hạn làm hỏng cập nhật khóa |
| Admin API | Quyền cao và có thể gây thay đổi lớn | Ràng buộc mạng và danh tính; không chỉ dựa vào rate limit |
| Callback/logout/backchannel | Gắn với giao thức và phiên | Thử đầy đủ flow trước khi áp dụng challenge hoặc sửa response |

Các đường dẫn thực tế phụ thuộc context path, realm và loại giao thức. Không chỉ viết rule cho một URL login nhìn thấy trong trình duyệt rồi coi mọi cách xác thực đã được bảo vệ.

Không cache form có trạng thái, token response hoặc trang chứa dữ liệu cá nhân chỉ để giảm tải. Nếu cache discovery/JWKS ở biên, phải giữ đúng cache policy và cơ chế cập nhật khi xoay khóa.

## 5. Mô hình rate limit và trạng thái phân tán

### 5.1. Token bucket minh họa

Một bucket có sức chứa `B` và nạp lại với tốc độ `r` cho phép burst ngắn nhưng giới hạn mức dài hạn. Ví dụ học tập:

```text
B = 20 đơn vị
r = 1 đơn vị/giây
Một thao tác được tính phí 1 đơn vị
```

Khi bucket đầy, có thể thực hiện ngay tối đa 20 đơn vị trong mô hình này. Sau đó ngân sách phục hồi dần. Đây là mô hình khái niệm, không phải bộ cấu hình mặc định của Keycloak hoặc một proxy cụ thể.

Nếu áp dụng theo IP, một lớp học cùng NAT có thể chia nhau 20 đơn vị. Nếu áp dụng theo username chưa xác minh, kẻ tấn công có thể cố làm cạn ngân sách của nạn nhân. Nếu chỉ áp dụng toàn hệ thống, một nguồn có thể chiếm ngân sách của tất cả nguồn khác.

Cần chọn kết hợp các chiều và ưu tiên phù hợp. Không có một khóa bucket giải quyết mọi kiểu lạm dụng.

### 5.2. Limiter cục bộ khác limiter dùng chung

Giả sử ba proxy có mỗi nơi một limiter cục bộ cho cùng mức `r`. Khi request được phân phối qua cả ba, tổng mức cho phép có thể lớn hơn mức dự kiến cho toàn cụm. Ngược lại, sticky routing có thể làm một nhóm người dùng bị chặn trong khi các node khác còn rảnh.

Nếu yêu cầu giới hạn trên toàn cụm, cần cơ chế trạng thái chung hoặc thiết kế phân bổ ngân sách có chứng minh. Cơ chế chung lại có phụ thuộc về độ trễ, tính sẵn sàng và tính nguyên tử.

Phải quyết định hành vi khi nguồn trạng thái limiter bị lỗi:

- Cho qua có thể duy trì truy cập nhưng mở cửa sổ lạm dụng.
- Từ chối có thể bảo vệ tài nguyên nhưng gây gián đoạn diện rộng.
- Chế độ dự phòng giới hạn cục bộ có thể là lựa chọn nếu được thiết kế và thử trước.

Không để quyết định đó xuất hiện tình cờ do timeout của một thành phần. Ghi rõ endpoint nào chịu ảnh hưởng và theo dõi lúc hệ thống đang ở chế độ dự phòng.

### 5.3. Tránh tạo hệ thống lưu trạng thái vô hạn

Nếu mỗi username tùy ý tạo một bản ghi vĩnh viễn, bot có thể làm cạn bộ nhớ của chính limiter. Cần giới hạn thời gian sống, số lượng key, kích thước dữ liệu và chi phí tính toán.

Không đưa plaintext password, OTP, token hoặc client secret vào khóa bucket, log hay nhãn metrics. Danh tính tài khoản dùng để tương quan phải được chuẩn hóa, bảo vệ và có thời hạn lưu phù hợp. Tránh biến đầu vào chưa xác minh thành một nhãn có cardinality không kiểm soát.

## 6. Load shedding: giữ hàng đợi hữu hạn

### 6.1. Hàng đợi dài có thể làm lỗi lan rộng

Khi tốc độ tới lớn hơn tốc độ xử lý, hàng đợi tăng. Request chờ lâu có thể hết timeout ở client, nhưng công việc tại máy chủ vẫn tiếp tục. Client retry ngay làm lưu lượng tăng thêm, database hoặc LDAP chậm hơn và nhiều node cùng mất khả năng phục vụ.

Keycloak cung cấp `http-max-queued-requests` để giới hạn số request HTTP phải chờ. Request vượt giới hạn được trả lỗi 503 sớm. Cần chọn ngưỡng theo môi trường; đây là load shedding, không phải ngưỡng thử mật khẩu hay rate limit theo người dùng. Xem [Keycloak: Configuring Keycloak for production](https://www.keycloak.org/server/configuration-production).

Ví dụ phần cấu hình môi trường:

```ini
# Giá trị minh họa để thử tải, cần đo trước khi dùng thật.
KC_HTTP_MAX_QUEUED_REQUESTS=120
```

Tùy chọn áp dụng tại node được cấu hình; không coi nó là ngân sách công bằng cho từng realm hoặc từng client. Cần triển khai bảo vệ quá tải ở những lớp khác như load balancer và các phụ thuộc phù hợp.

### 6.2. Chọn từ mục tiêu độ trễ và năng lực đo được

Giả sử một node xử lý ổn định khoảng 120 thao tác/giây trong hỗn hợp tải đại diện. Nếu hàng đợi chứa 60 thao tác tương đương, phép tính đơn giản `60 / 120 = 0,5 giây` giúp hình dung độ chờ khi hệ thống tiếp tục phục vụ với cùng tốc độ.

Đây không phải cận trên đảm bảo. Chi phí login, refresh, truy vấn LDAP và request quản trị có thể khác nhau; tốc độ phục vụ có thể giảm khi database chậm. Cần thử tải với phân bố thực tế, độ trễ đuôi và tình huống một phụ thuộc bị chậm.

Không tăng queue vô hạn để làm số 503 biến mất. Bạn có thể chỉ chuyển từ lỗi sớm sang timeout muộn, tăng bộ nhớ và kéo dài thời gian phục hồi. Tương tự, thêm nhiều thread không tự tạo thêm CPU, kết nối database hoặc khả năng xác minh mật khẩu.

### 6.3. Phản ứng của client

Limiter ở biên có thể trả 429 theo thiết kế; load shedding của node có thể trả 503. Phải kiểm tra response thực tế, không mặc định mọi lỗi đều có `Retry-After`.

Client cần:

- Tôn trọng thời gian retry được cung cấp khi phù hợp.
- Dùng backoff, jitter và số lần thử hữu hạn cho lỗi có thể thử lại.
- Không tự lặp lại credential sai hoặc tài khoản bị khóa như một lỗi mạng.
- Tránh mọi client refresh token cùng một thời điểm do lịch đồng bộ.
- Hiểu thao tác nào có thể lặp lại an toàn và thao tác nào cần xử lý trạng thái giao thức.

Một library retry vô hạn tại token endpoint có thể biến sự cố nhỏ thành flood hợp lệ về hình thức. Quan sát client và sửa vòng lặp thường hiệu quả hơn chỉ tăng năng lực máy chủ.

## 7. Chống tự động hóa lạm dụng

### 7.1. Dùng challenge ở đúng luồng

CAPTCHA hoặc đánh giá bot có thể tăng chi phí đăng ký tự động, nhưng không thay thế mật khẩu mạnh, MFA hoặc giới hạn tài nguyên. Keycloak có tích hợp reCAPTCHA cho luồng đăng ký; phạm vi và các kiểu được hỗ trợ cần theo phiên bản. Tham khảo [Keycloak Server Administration Guide: user registration](https://www.keycloak.org/docs/latest/server_admin/).

Không suy từ tích hợp đăng ký rằng mọi trang login, token endpoint và luồng máy đã có CAPTCHA. Nếu dùng WAF/challenge ở biên, phải thử xem nó có làm hỏng callback, token exchange, native app hoặc client máy hay không.

Với challenge bên ngoài, đánh giá khả năng truy cập, độ trễ, tính riêng tư, phụ thuộc mạng và hành vi lúc nhà cung cấp không khả dụng. Site key công khai và secret/API credential của dịch vụ challenge có vai trò khác nhau; credential phía máy chủ phải được quản lý như bí mật.

### 7.2. MFA và phương thức chống phishing

MFA giúp giảm khả năng đăng nhập chỉ bằng một mật khẩu đã lộ. Tuy nhiên:

- OTP và recovery code vẫn cần hạn chế số lần thử và quản lý vòng đời.
- Challenge push có thể bị lạm dụng gây mệt mỏi nếu luồng cho phép gửi dồn dập.
- Luồng khôi phục yếu có thể làm vô hiệu lợi ích của phương thức chính mạnh.
- Passwordless hoặc WebAuthn không làm mọi endpoint hết nguy cơ quá tải hoặc đăng ký rác.

Thiết kế chính sách theo rủi ro của người dùng và tác vụ. Tài khoản quản trị cần mức bảo vệ cao, nhưng phải có phương án truy cập khẩn cấp được kiểm toán khi dịch vụ phụ thuộc gặp sự cố.

### 7.3. Giảm bề mặt có thể lạm dụng

Chỉ bật flow thực sự cần. Ví dụ, nếu ứng dụng không cần một grant hoặc đăng ký công khai, không để nó hoạt động chỉ vì mẫu cấu hình ban đầu có sẵn. Đánh giá thay đổi theo giao thức và client hiện hữu, tránh tắt đột ngột một flow đang được sử dụng.

Bảo vệ email khôi phục và đăng ký bằng ngân sách gửi phù hợp. Duy trì phản hồi không tiết lộ quá mức sự tồn tại của tài khoản; thông điệp, thời gian và status code cần được xem xét cùng nhau. Không trả riêng “tài khoản đã bị khóa” cho nguồn không đáng tin nếu điều đó tiết lộ thông tin nhạy cảm.

Không dựa vào việc ẩn URL đăng nhập. Endpoint OIDC/SAML được ứng dụng sử dụng và thường có metadata công khai; ranh giới an ninh phải nằm ở xác thực, phân quyền và các lớp kiểm soát lưu lượng.

## 8. Quan sát để phát hiện hành vi phân tán

### 8.1. Thu thập tín hiệu theo nhiều chiều

Những dữ liệu hữu ích gồm:

| Tín hiệu | Câu hỏi cần trả lời |
|---|---|
| Thất bại theo tài khoản | Có một danh tính bị nhắm liên tục không? |
| Số tài khoản khác nhau theo nguồn | Có password spraying không? |
| Số nguồn khác nhau theo tài khoản | Có tấn công phân tán hoặc người dùng di chuyển mạng không? |
| Thành công sau chuỗi thất bại | Có khả năng credential stuffing đã thành công không? |
| Số khóa tạm/vĩnh viễn và yêu cầu hỗ trợ | Chính sách có đang gây DoS người dùng thật không? |
| 429, 503 và latency theo nhóm endpoint | Bị giới hạn bởi chính sách hay thật sự quá tải? |
| CPU, bộ nhớ, queue, pool database/LDAP | Nút thắt nằm ở đâu? |
| Email gửi, tài khoản tạo mới, refresh theo client | Có tự động hóa lạm dụng hoặc client lỗi không? |

Không kết luận chỉ từ một IP hoặc một đỉnh lỗi. Đợt khai giảng có thể tạo nhiều đăng nhập hợp lệ từ cùng mạng trường. Một đợt password spraying có thể tạo rất ít lỗi trên từng username nhưng ảnh hưởng hàng nghìn danh tính.

### 8.2. Bảo vệ log và pipeline sự kiện

Cấu hình sự kiện bảo mật, log và retention phù hợp môi trường. Không mặc định mọi sự kiện cần thiết đã được bật hoặc được lưu đủ lâu. Kiểm tra từ đầu đến cuối rằng sự kiện thử tới được hệ thống quan sát cùng thời gian và địa chỉ nguồn đúng.

Log không được chứa mật khẩu, OTP, recovery code, client secret, authorization code hoặc bearer token đầy đủ. Username, email và IP cũng cần được xử lý theo mục đích và quyền đọc thích hợp.

Hệ thống phát hiện phải có giới hạn tải riêng. Một cuộc tấn công không nên làm đầy ổ đĩa bằng log hoặc tạo hàng triệu nhãn metrics. Dùng tổng hợp, lấy mẫu phù hợp cho dữ liệu vận hành nhưng vẫn giữ bằng chứng an ninh theo thiết kế.

## 9. Triển khai và kiểm thử có kiểm soát

### 9.1. Đo đường cơ sở

Trước khi chọn ngưỡng, đo:

- Lưu lượng bình thường và đỉnh hợp lệ, gồm thời điểm khai giảng hoặc các ứng dụng khởi động lại.
- Tỷ lệ đăng nhập sai của người thật và chi phí hỗ trợ.
- Hỗn hợp Browser/OIDC/SAML/refresh/client credentials đang thực sự được dùng.
- Tác động NAT, proxy, nhiều realm và các nhóm người dùng có tính chất riêng.
- Khả năng phục vụ khi một node hoặc phụ thuộc bị chậm.

Một ngưỡng chép từ hệ thống khác có thể quá thấp với trường đông người dùng hoặc quá cao với tài khoản quản trị.

### 9.2. Ma trận kiểm thử

Dùng tài khoản thử, môi trường được phép và tải hữu hạn. Không thử mật khẩu ngẫu nhiên trên tài khoản thật của người dùng.

| Phép thử | Điều cần xác minh |
|---|---|
| Một tài khoản sai liên tục | Thời gian chờ/khóa đúng chính sách, không tiết lộ trạng thái quá mức |
| Sai rải rác rồi đăng nhập đúng | Hành vi reset và trải nghiệm đúng thiết kế |
| Thử trong lúc khóa và sau hết thời gian | Không suy sai bộ đếm; người dùng khôi phục được khi hợp lệ |
| Nhiều tài khoản thử với ít lần sai | Quan sát/phát hiện được mẫu spraying mà không chỉ dựa khóa từng tài khoản |
| Nhiều người thật cùng NAT | Không chặn diện rộng ngoài chủ ý |
| Header IP giả hoặc truy cập vòng proxy | Không né được ranh giới nguồn đã thiết kế |
| Luân chuyển request qua nhiều node/proxy | Biết được ngưỡng và trạng thái cục bộ/toàn cụm thực tế |
| Burst token refresh hợp lệ | Không làm mọi client rơi vào retry storm |
| Quá tải ngắn có giới hạn | Từ chối sớm, không tăng queue vô hạn, phục hồi được |
| Kho trạng thái limiter bị lỗi | Chế độ dự phòng đúng chính sách, có cảnh báo |
| Đăng ký/quên mật khẩu tự động | Giới hạn tạo tài khoản/gửi mail hiệu lực |
| Client máy qua WAF | Không bị challenge trình duyệt làm hỏng giao thức |
| Mở khóa qua hỗ trợ | Xác minh chủ tài khoản, có audit và không tạo đường bypass |

Đối với cụm, không chỉ thử một node rồi mặc định bộ đếm hoặc quota được phối hợp đầy đủ. Kiểm tra cấu hình cache, đường định tuyến và hành vi khi node restart theo kiến trúc được hỗ trợ.

### 9.3. Phát hành từng giai đoạn

Có thể theo dõi ở chế độ chỉ ghi nhận nếu công cụ hỗ trợ, xác định lưu lượng sẽ bị tác động rồi áp dụng trên phạm vi có kiểm soát. Brute-force protection của realm không nhất thiết có cùng cơ chế shadow như WAF; mỗi lớp phải được triển khai theo khả năng riêng.

Ghi lại tiêu chí rollback: tỷ lệ người thật bị chặn, lỗi callback, mất khả năng refresh hoặc độ trễ vượt mục tiêu. Rollback một rule sai không có nghĩa tắt toàn bộ lớp bảo vệ. Cố gắng sửa phạm vi/ngưỡng và giữ biện pháp khác vẫn đang hiệu quả.

## 10. Runbook khi có dấu hiệu tấn công

1. **Xác định mẫu:** tài khoản đơn lẻ, nhiều tài khoản, nhiều IP, flood endpoint hay client hợp lệ bị lỗi.
2. **Kiểm tra độ tin cậy dữ liệu:** IP có bị gom thành proxy, sai thời gian hoặc thiếu sự kiện không?
3. **Giảm tải sớm:** chặn hoặc giảm ngân sách nguồn/nhóm thao tác có bằng chứng, giữ ranh giới mạng và load shedding.
4. **Bảo vệ nạn nhân:** đánh giá khóa, MFA, phiên và credential; không mở khóa hàng loạt khi tấn công vẫn tiếp tục.
5. **Phối hợp phụ thuộc:** LDAP, IdP ngoài, SMTP và ứng dụng client có thể là nguồn lỗi hoặc nơi cũng đang chịu tải.
6. **Theo dõi người thật:** đăng nhập thành công, refresh, hàng đợi hỗ trợ và nhóm NAT lớn.
7. **Đóng thay đổi:** lưu bằng chứng an toàn, đặt thời hạn cho rule khẩn cấp và điều chỉnh chính sách dựa trên kết quả.

Không coi một IP bị chặn là đã kết thúc sự cố. Bot có thể đổi nguồn, và credential đúng có thể đã được dùng trước đó. Nếu có dấu hiệu chiếm tài khoản, cần xử lý phiên và quyền theo một nhánh ứng cứu riêng.

## 11. Bài tập tình huống

Một nền tảng học tập có ba node Keycloak sau hai proxy. Đội vận hành đặt giới hạn theo IP rất thấp và bật khóa vĩnh viễn sau ít lỗi. Đầu học kỳ, sinh viên trong ký túc xá dùng chung NAT bị chặn. Cùng lúc, bot phân tán thử một mật khẩu phổ biến trên nhiều tài khoản nên hầu như không tài khoản nào chạm ngưỡng. Một dịch vụ báo cáo retry refresh ngay khi gặp 503.

**Yêu cầu:** phân biệt ba nguyên nhân và đề xuất thay đổi có thể kiểm chứng.

**Hướng phân tích:**

- Việc sinh viên bị chặn cho thấy bucket theo IP không phản ánh đúng số người dùng. Cần đo burst hợp lệ, tách nhóm endpoint và kết hợp thêm ngân sách khác, đồng thời xác minh IP không bị gom về địa chỉ proxy.
- Password spraying cần phân tích nhiều danh tính trên nhiều nguồn và chính sách xác thực mạnh hơn; giảm ngưỡng khóa vĩnh viễn có thể chỉ giúp bot khóa hàng loạt nạn nhân.
- Dịch vụ báo cáo đang khuếch đại quá tải. Cần backoff/jitter, retry hữu hạn và lịch refresh hợp lý; token endpoint cần chính sách phù hợp client máy.
- Hai proxy dùng limiter cục bộ có thể tạo tổng quota khác thiết kế. Phải xác định giới hạn có tính trên từng proxy hay toàn cụm.
- Load shedding ở node giữ queue hữu hạn nhưng không phân biệt sinh viên với bot. Nó cần đi cùng các biện pháp ở biên, khả năng quan sát và kiểm soát tài khoản.

Bản ghi chính sách sau điều chỉnh có thể chứa:

```text
Realm và nhóm người dùng:
Các flow/endpoint được bảo vệ:
Chế độ brute force và cách khôi phục:
Khóa rate limit, cửa sổ, burst và lý do:
Phạm vi cục bộ/toàn cụm và nơi lưu trạng thái:
Địa chỉ nguồn tin cậy qua chuỗi proxy:
Ngân sách queue và mục tiêu độ trễ:
Chính sách client khi gặp 429/503:
Challenge/MFA và đường khôi phục liên quan:
Bằng chứng thử NAT, spraying, nhiều node và quá tải:
Chủ sở hữu, tiêu chí rollback và thời điểm rà soát:
```

Thiết kế đạt yêu cầu phải giảm được khả năng đoán credential và lạm dụng tài nguyên, đồng thời giữ đường truy cập hợp lệ cho người dùng và ứng dụng. Hiệu quả đến từ nhiều lớp có mục tiêu rõ ràng, ngưỡng được đo, nguồn dữ liệu đáng tin và quy trình khôi phục đã được thử.