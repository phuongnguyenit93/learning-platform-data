# Health check khác với kiểm tra trải nghiệm đăng nhập hoàn chỉnh

Một cụm Keycloak có thể báo healthy trong khi người dùng vẫn không đăng nhập được. Cơ sở dữ liệu còn kết nối, tiến trình vẫn xử lý yêu cầu, nhưng hostname công khai sai, IdP ngoài lỗi, theme làm hỏng form hoặc API không còn chấp nhận token. Các lớp kiểm tra này trả lời những câu hỏi khác nhau và cần được vận hành cùng nhau.

**Health check** giúp quyết định một thành phần đã khởi động, còn hoạt động hoặc có nên nhận lưu lượng hay không. **Kiểm tra đăng nhập hoàn chỉnh** đi qua một hành trình xác thực đại diện để chứng minh người dùng hoặc client có thể nhận được kết quả và sử dụng nó đúng chính sách.

Mục tiêu của bài này là thiết kế hai loại kiểm tra theo đúng vai trò, tránh dùng tín hiệu hạ tầng thay cho trải nghiệm danh tính và tránh dùng một hành trình đăng nhập nặng làm điều kiện khởi động lại tiến trình.

## 1. Một hành trình đăng nhập đi qua nhiều lớp

Một luồng OIDC điển hình có thể gồm:

```text
Trình duyệt hoặc ứng dụng
→ DNS và TLS của hostname công khai
→ proxy/cân bằng tải
→ Keycloak và cấu hình client
→ flow đăng nhập, theme, MFA
→ cơ sở dữ liệu hoặc nguồn người dùng ngoài
→ IdP liên kết nếu có
→ callback của ứng dụng
→ đổi code và xác minh token
→ tài nguyên được bảo vệ
```

Không phải mọi bước đều xảy ra trong mọi lần đăng nhập. Một phiên SSO sẵn có có thể bỏ qua màn hình nhập thông tin xác thực. Một người dùng đã được lưu tạm có thể không đi qua cùng đường tra cứu với người dùng mới. Client máy đến máy không dùng theme hoặc trình duyệt.

Một endpoint health nội bộ thường chỉ nhìn thấy một phần của chuỗi trên, tùy những kiểm tra được bật trong phiên bản và cấu hình triển khai. Nó không tự vận hành trình duyệt, hoàn thành MFA và kiểm tra quyền tại API của ứng dụng.

## 2. Ba vai trò của probe hạ tầng

### 2.1. Startup: đã hoàn thành khởi động chưa?

Startup probe giúp phân biệt tiến trình đang khởi động hợp lệ với tiến trình bị treo. Khởi động có thể lâu hơn bình thường do chuẩn bị tài nguyên, kết nối phụ thuộc hoặc các công việc triển khai được thiết kế.

Một thời hạn quá ngắn có thể khiến nền tảng liên tục giết tiến trình trước khi nó khởi động xong. Một thời hạn quá dài lại trì hoãn phát hiện lỗi thật. Thời hạn nên dựa trên số đo của đúng quy mô và kịch bản khởi động, có dự phòng hợp lý.

Không kéo dài startup probe để che một chuyển đổi cơ sở dữ liệu chưa có runbook hoặc một lỗi cấu hình lặp lại.

### 2.2. Liveness: tiến trình có còn khả năng hoạt động không?

Liveness probe phục vụ quyết định có cần khởi động lại một instance hay không. Tín hiệu này nên gắn với tình trạng mà việc khởi động lại instance có khả năng khắc phục.

Nếu liveness phụ thuộc trực tiếp vào một LDAP ngoài đang lỗi, mọi node có thể bị khởi động lại liên tục trong khi LDAP vẫn không hoạt động. Chuỗi khởi động lại làm mất năng lực còn lại, tăng tải và khiến điều tra khó hơn.

Cần đánh giá cẩn thận những phụ thuộc nào thuộc liveness. Không mặc định mọi lỗi đăng nhập là bằng chứng tiến trình Keycloak phải bị thay thế.

### 2.3. Readiness: instance có nên nhận lưu lượng lúc này không?

Readiness probe phục vụ quyết định đưa instance vào hoặc ra khỏi tập nhận lưu lượng. Một tiến trình có thể còn sống nhưng chưa sẵn sàng phục vụ theo các điều kiện đã định.

Readiness cần phản ánh những điều kiện có ý nghĩa với việc chuyển lưu lượng. Nhưng nếu phụ thuộc chung của toàn cụm hỏng, loại mọi instance khỏi cân bằng tải không làm phụ thuộc đó phục hồi. Cần biết cơ chế cân bằng tải, hành vi khi không còn backend và cách thông báo sự cố.

Không dùng readiness như một cam kết rằng mọi realm, client và IdP ngoài đều đang hoạt động đúng.

### 2.4. Bảng so sánh

| Kiểm tra | Câu hỏi chính | Hành động thường liên quan |
|---|---|---|
| Startup | Instance đã hoàn tất giai đoạn khởi động chưa? | Cho thêm thời gian hoặc xử lý khởi động thất bại |
| Liveness | Instance còn hoạt động theo điều kiện được kiểm tra không? | Có thể thay thế/khởi động lại instance theo chính sách |
| Readiness | Instance có nên nhận lưu lượng không? | Điều chỉnh thành viên của tập backend |
| Synthetic đăng nhập | Một hành trình xác thực đại diện có hoàn tất không? | Cảnh báo, định vị lỗi, đánh giá tác động người dùng |
| Quan sát lưu lượng thật | Người dùng thực đang thành công hay thất bại thế nào? | Đánh giá phạm vi, xu hướng và ưu tiên ứng phó |

## 3. Đọc đúng kết quả health của Keycloak

Keycloak có khả năng cung cấp health endpoint khi được bật theo cơ chế của phiên bản đang triển khai. Các đường như `/health/live` và `/health/ready` là những ví dụ thường gặp; cổng, giao diện phục vụ, đường dẫn và các kiểm tra thành phần phải được xác nhận với đúng cấu hình thực tế.

Không mặc định endpoint health nằm cùng cổng với giao diện người dùng hoặc được proxy công khai chuyển tiếp. Cũng không công khai giao diện quản lý chỉ để thuận tiện cho hệ thống giám sát nếu có thể truy cập qua mạng vận hành phù hợp.

### 3.1. Trạng thái tổng hợp chỉ bao phủ các kiểm tra đang có

Khi nhận kết quả health, cần hiểu:

- Những kiểm tra nào thực sự được bật và xuất hiện.
- Mỗi kiểm tra đo điều gì và có điều kiện phụ thuộc nào.
- Timeout và tần suất lấy mẫu ra sao.
- Phiên bản hoặc tính năng nào ảnh hưởng đến sự hiện diện của kiểm tra.
- Endpoint đang đại diện cho một node, một proxy hay toàn bộ dịch vụ.

Một trạng thái tổng hợp tốt không chứng minh những kiểm tra không tồn tại. Nếu không có kiểm tra cho IdP bên ngoài, không thể diễn giải kết quả đó thành IdP ngoài đang hoạt động.

### 3.2. Phân biệt kiểm tra từng node và kiểm tra đường công khai

Kiểm tra trực tiếp node giúp nhận diện instance lỗi. Kiểm tra qua cân bằng tải giúp nhận diện đường vào dịch vụ. Hai góc nhìn bổ sung cho nhau.

Ví dụ:

```text
Health từng node: đều đạt
Health qua đường công khai: không truy cập được

Hướng điều tra:
  DNS, TLS, proxy, định tuyến, firewall hoặc cân bằng tải
```

Ngược lại, nếu kiểm tra công khai luôn rơi vào node tốt, một node lỗi trong cụm có thể bị che. Cần giữ quan sát theo từng instance và quan sát toàn dịch vụ với mục đích rõ ràng.

### 3.3. HTTP thành công chưa phải đăng nhập thành công

Trang đăng nhập trả về HTML với mã thành công chỉ chứng minh một tài nguyên được tải. Nó chưa chứng minh form gửi được, MFA hoạt động hay callback được ứng dụng chấp nhận.

Một luồng đăng nhập hợp lệ có thể dùng nhiều redirect. Một ca từ chối an toàn có thể trả lỗi theo giao thức và vẫn là kết quả kiểm thử đạt. Vì vậy, không dùng quy tắc “mọi phản hồi phải là 200” cho hành trình xác thực.

## 4. Kiểm tra đăng nhập hoàn chỉnh cần đi đến đâu?

Ranh giới kết thúc nên được chọn theo điều cần bảo đảm. Có thể chia thành các mức:

| Mức | Điểm kết thúc | Chứng minh được |
|---|---|---|
| Khả năng truy cập | Tải được hostname và tài nguyên cần thiết | DNS/TLS/định tuyến và một phần giao diện |
| Khởi tạo giao thức | Discovery hoặc bắt đầu yêu cầu xác thực đúng | Endpoint và một phần cấu hình client |
| Hoàn thành xác thực | Hoàn tất flow theo chính sách | Đường xác thực đại diện hoạt động |
| Ứng dụng nhận danh tính | Callback, đổi code và xác minh token thành công | Hợp đồng giữa client và Keycloak hoạt động |
| Sử dụng tài nguyên | Thao tác đọc thử nghiệm đúng quyền thành công | Token và quyền được ứng dụng/API thực thi |
| Kiểm tra từ chối | Thao tác ngoài quyền bị chặn | Không mở rộng truy cập ngoài chính sách trong ca đại diện |

Một synthetic quan trọng nên kết thúc ở một dấu hiệu nghiệp vụ rõ ràng, chẳng hạn ứng dụng nhận đúng người dùng tổng hợp và API cho phép một thao tác chỉ đọc đã thiết kế cho kiểm tra.

Không gọi là “đăng nhập đầu cuối” nếu bài kiểm tra chỉ tải discovery hoặc chỉ lấy được access token mà không kiểm tra phía ứng dụng sử dụng nó.

## 5. Thiết kế một synthetic OIDC đại diện

### 5.1. Chọn client và tài khoản kiểm thử

Dùng client và người dùng tổng hợp được quản lý riêng, có quyền tối thiểu. Client phải đại diện cho cơ chế mà người dùng thật sử dụng, bao gồm chính sách PKCE, scope, mapper và flow liên quan.

Một client kiểm thử có thể dùng đường xác thực đơn giản hơn để chẩn đoán một phần hệ thống. Tuy nhiên, kết quả đó không được dùng thay cho một client thật có MFA, IdP ngoài hoặc flow riêng mà nó đã bỏ qua.

### 5.2. Chuỗi kiểm tra mẫu

```text
1. Mở một ngữ cảnh trình duyệt sạch theo mục đích bài kiểm tra.
2. Bắt đầu đăng nhập từ ứng dụng kiểm thử.
3. Gửi yêu cầu authorization với các biện pháp bảo vệ theo luồng.
4. Hoàn tất thông tin xác thực và MFA nếu nằm trong ca.
5. Nhận callback tại URI đã đăng ký.
6. Xác nhận state và các ràng buộc của luồng.
7. Đổi authorization code theo cơ chế của client, gồm PKCE khi áp dụng.
8. Xác minh ID token và các điều kiện OIDC cần thiết, gồm nonce khi dùng.
9. Gọi một tài nguyên chỉ đọc bằng access token phù hợp.
10. Kiểm tra danh tính và quyền mong đợi; kết thúc phiên theo kế hoạch.
```

Bước xác minh phải sử dụng thư viện hoặc cơ chế chuẩn của phía kiểm thử, không chỉ giải mã payload rồi tin nội dung. API vẫn cần kiểm tra token theo chính sách của chính nó, bao gồm issuer, audience và chữ ký.

### 5.3. Tách đăng nhập mới khỏi sử dụng SSO

Nếu lần kiểm tra tiếp theo dùng cookie cũ, nó có thể luôn thành công mà không đi qua mật khẩu, MFA hoặc IdP ngoài. Khi đó, một đường xác thực bị hỏng có thể bị che trong nhiều giờ.

Nên có ít nhất hai kiểu ca khi có nhu cầu:

- **Đăng nhập mới**: chủ động tạo trạng thái sạch để đi qua các bước cần xác minh.
- **Phiên sẵn có**: kiểm tra trải nghiệm SSO, refresh hoặc tiếp tục phiên theo hợp đồng.

Không xóa cookie một cách ngẫu nhiên rồi vẫn gọi đó là kiểm tra phiên sẵn có. Tiền điều kiện của ca phải được kiểm soát và ghi rõ.

## 6. MFA, federation và SAML cần ca riêng

### 6.1. Kiểm tra MFA có kiểm soát

Nếu MFA là yêu cầu của người dùng quan trọng, phải có ca chứng minh yêu cầu đó được thực thi. Tài khoản tổng hợp dùng để kiểm tra MFA cần được bảo vệ; bí mật hoặc thiết bị liên quan không được xuất hiện trong log và báo cáo.

Không thêm đường bỏ qua MFA toàn cục để dễ chạy synthetic. Một ca dùng tài khoản miễn MFA chỉ chứng minh đường được miễn đó hoạt động.

Một số phương thức xác thực cần thiết bị hoặc tương tác khó tự động hóa hoàn toàn. Có thể kết hợp synthetic thường xuyên cho phần tự động được với kiểm tra thiết bị có người thực hiện theo lịch và sau thay đổi. Báo cáo phải nói rõ phần nào chưa được kiểm tra trong mỗi lần chạy.

Cũng nên có kiểm tra định kỳ cho trường hợp mã sai, thao tác bị hủy hoặc yếu tố không đáp ứng. Các ca từ chối cần giới hạn an toàn để không tự gây khóa fixture hoặc tạo nhiễu tấn công.

### 6.2. Kiểm tra federation và IdP ngoài

Một người dùng đã được nhập hoặc có dữ liệu lưu tạm có thể đi qua đường khác với người dùng mới. Để phát hiện lỗi nguồn danh tính:

- Chọn fixture buộc đi qua đường kết nối cần kiểm tra theo cấu hình.
- Có ca cho người dùng đã tồn tại và ca cho tìm kiếm/đăng nhập mới khi phù hợp.
- Kiểm tra lỗi kết nối, timeout và trạng thái nguồn ngoài theo kế hoạch diễn tập.
- Không tự ý đồng bộ hoặc ghi vào thư mục production chỉ để làm mới fixture.

Khi Keycloak liên kết IdP ngoài, synthetic phải thực sự đi đến IdP và quay lại nếu mục tiêu là bảo đảm toàn bộ đường đó. Một phiên sẵn ở IdP có thể bỏ qua một phần kiểm tra tương tự như phiên SSO ở Keycloak.

### 6.3. Kiểm tra SAML tại service provider

Với SAML, điểm kết thúc phù hợp là service provider chấp nhận response/assertion theo hợp đồng và mở đúng danh tính thử nghiệm. Kiểm tra các ràng buộc cần thiết như chữ ký, entity ID, audience, điểm nhận, định danh người dùng và thời hạn theo luồng đang dùng.

Tải được metadata không chứng minh service provider đang giữ đúng chứng chỉ hoặc chấp nhận assertion mới. Nếu có chức năng đăng xuất liên kết được cam kết, nó cần một ca riêng.

## 7. Giới hạn quyền và tác động của synthetic

Synthetic dùng production là một hoạt động có thật: nó có thể tạo phiên, sự kiện, email hoặc dữ liệu ứng dụng. Cần thiết kế để hoạt động đó an toàn và dễ nhận biết.

Các nguyên tắc thực hành:

- Tài khoản tổng hợp có quyền tối thiểu và không gắn với tài nguyên người dùng thật.
- Thao tác tại ứng dụng là chỉ đọc hoặc có khả năng dọn rõ ràng.
- Giới hạn tần suất, số lần thử lại và số phiên đồng thời.
- Lưu thông tin xác thực trong kho phù hợp; có quy trình luân chuyển và thu hồi.
- Che mật khẩu, OTP, token, cookie và code khỏi log, video hoặc ảnh kiểm thử.
- Giới hạn quyền truy cập hệ thống chạy trình duyệt và artifact của nó.
- Phân biệt lưu lượng synthetic trong phân tích mà không loại nó khỏi mọi cơ chế bảo vệ.

Nếu hệ thống phát hiện tự động hóa hoặc chặn một địa chỉ kiểm thử, phải đánh giá mục đích bài kiểm tra. Một ngoại lệ có thể cần thiết trong phạm vi hẹp, nhưng synthetic đã bỏ qua WAF hoặc chính sách rủi ro không còn đại diện đầy đủ cho người dùng đi qua các kiểm soát đó.

## 8. Chọn tần suất, vị trí và timeout

### 8.1. Không dùng cùng tần suất cho mọi lớp

Health probe thường nhẹ và phục vụ phản ứng nhanh ở cấp instance. Hành trình đăng nhập có thể tiêu thụ tài nguyên, liên quan IdP ngoài và tạo dữ liệu nên cần tần suất khác.

Một thiết kế minh họa:

| Lớp | Tần suất ví dụ | Mục đích |
|---|---|---|
| Probe instance | Theo chu kỳ ngắn phù hợp nền tảng | Điều khiển vòng đời và tập nhận lưu lượng |
| Kiểm tra đường công khai nhẹ | Mỗi phút | Phát hiện DNS/TLS/định tuyến lỗi |
| Đăng nhập OIDC tổng hợp | Mỗi vài phút | Kiểm tra đường quan trọng đến ứng dụng |
| Ca MFA/federation bổ sung | Theo chu kỳ phù hợp chi phí và rủi ro | Bao phủ các phụ thuộc đặc biệt |
| Kiểm tra thiết bị hoặc trải nghiệm thủ công | Theo lịch và sau thay đổi liên quan | Bao phủ tương tác không tự động hóa đủ sát |

Các giá trị này chỉ minh họa. Tần suất thực phải dựa trên thời gian phát hiện mong muốn, tác động, hạn mức và khả năng vận hành.

### 8.2. Đo từ nơi người dùng và client sử dụng

Kiểm tra từ cùng mạng nội bộ với Keycloak không phát hiện hết lỗi Internet, DNS của khu vực, tuyến đối tác hoặc proxy doanh nghiệp. Với dịch vụ quan trọng, cân nhắc nhiều vị trí quan sát đại diện.

Phân biệt lỗi chỉ xuất hiện ở một vị trí với lỗi toàn dịch vụ. Đồng thời kiểm tra sức khỏe của hệ thống chạy synthetic; một runner mất mạng không đồng nghĩa Keycloak đã hỏng với mọi người dùng.

### 8.3. Timeout phải giúp định vị lỗi

Đặt giới hạn theo từng bước và cho toàn hành trình. Nếu chỉ có một timeout tổng dài, báo cáo khó phân biệt chờ IdP với chờ callback của ứng dụng.

Ghi các thời lượng như phân giải tên, kết nối TLS, tải trang, hoàn tất bước xác thực, đổi code và gọi API trong phạm vi công cụ hỗ trợ. Không đưa thời gian người thử nghiệm chủ động chờ nhiều phút vào chỉ số độ trễ tự động mà không giải thích.

## 9. Định nghĩa chỉ số thành công một cách trung thực

Với một loại synthetic đã định:

```text
Tỷ lệ thành công
  = số lần chạy hoàn tất mọi điều kiện bắt buộc
    / số lần chạy đủ điều kiện đánh giá
```

Phải công khai cách xác định “đủ điều kiện đánh giá”. Một lần không chạy vì runner lỗi nên được ghi là không có dữ liệu hoặc lỗi hệ thống kiểm tra, không tự động trở thành thành công. Một ca đang tắt cũng không cung cấp bằng chứng dịch vụ hoạt động.

Tách kết quả ít nhất thành:

- Đạt toàn bộ điều kiện.
- Không đạt, có bước lỗi xác định.
- Không thể kết luận do công cụ, fixture hoặc thiếu dữ liệu.

Không gộp tùy tiện các ca khác nhau thành một tỷ lệ duy nhất. Nếu một client quan trọng luôn lỗi còn nhiều client thử nghiệm khác thành công, tỷ lệ trung bình có thể che tác động nghiêm trọng.

Synthetic cũng không tự thay thế chỉ số trải nghiệm người dùng thật. Nó lấy mẫu một số hành trình có điều kiện kiểm soát; lưu lượng thật cho thấy quy mô ảnh hưởng, nhóm thiết bị và hành vi ngoài những ca đó. Hai nguồn cần được xem cạnh nhau.

## 10. Thiết kế cảnh báo theo lớp

Một chiến lược cảnh báo có thể kết hợp:

- Probe một node lỗi: xử lý ở cấp instance, theo chính sách nền tảng.
- Nhiều node không sẵn sàng: cảnh báo hạ tầng và năng lực phục vụ.
- Synthetic quan trọng lỗi liên tiếp hoặc lỗi từ nhiều vị trí: cảnh báo trải nghiệm dịch vụ.
- Lưu lượng thật có tỷ lệ lỗi hoặc độ trễ vượt ngưỡng: đánh giá ảnh hưởng người dùng.
- Không có kết quả synthetic đúng lịch: cảnh báo hệ thống quan sát.

Số lần lỗi liên tiếp và ngưỡng thời gian phải được chọn theo yêu cầu phát hiện và mức nhiễu chấp nhận được. Ví dụ, yêu cầu nhiều lần xác nhận giảm báo động do lỗi thoáng qua nhưng làm chậm phát hiện; không có một ngưỡng đúng cho mọi hệ thống.

Thông báo nên có client/realm, vị trí chạy, bước thất bại, thời điểm bắt đầu, đường dẫn bằng chứng đã che dữ liệu và runbook. Không đính kèm token hoặc ảnh màn hình chứa thông tin xác thực.

### Không dùng synthetic để kích hoạt khởi động lại toàn cụm

Một synthetic thất bại có thể do DNS, chứng chỉ, client, theme, IdP ngoài hoặc ứng dụng đích. Khởi động lại mọi node không giải quyết nhiều nguyên nhân này và có thể gây thêm gián đoạn.

Synthetic phù hợp để kích hoạt điều tra, dừng mở rộng một bản triển khai hoặc yêu cầu quyết định vận hành theo quy trình. Các hành động tự động mạnh hơn cần được thiết kế dựa trên nguyên nhân đủ xác định và mức hỗ trợ, thay vì liên kết trực tiếp “đăng nhập lỗi → restart”.

## 11. Ma trận định vị một số lỗi điển hình

| Health nội bộ | Synthetic | Dấu hiệu bổ sung | Hướng điều tra ban đầu |
|---|---|---|---|
| Đạt | Không tải được URL | DNS/TLS lỗi | Hostname, chứng chỉ, mạng và proxy |
| Đạt | Trang hiện nhưng form lỗi | Lỗi trình duyệt hoặc trường bị thiếu | Theme, script, form và chính sách nội dung |
| Đạt | Người dùng nội bộ được, IdP ngoài lỗi | Timeout hoặc lỗi broker | Kết nối IdP, callback, metadata và liên kết |
| Đạt | MFA không hoàn tất | Chỉ ca MFA lỗi | Chính sách flow, thiết bị, thời gian và fixture |
| Đạt | Callback hoặc đổi code lỗi | Client/redirect/PKCE báo lỗi | Cấu hình client và xử lý giao thức tại ứng dụng |
| Đạt | API từ chối token | Sai issuer/audience/khóa/quyền | Hợp đồng token, JWKS, mapper và cấu hình API |
| Không đạt | Lỗi diện rộng | Nhiều instance cùng lỗi phụ thuộc | Cơ sở dữ liệu, tài nguyên hoặc phụ thuộc chung |
| Đạt | Chỉ một runner lỗi | Runner không đến được nhiều dịch vụ | Hệ thống kiểm tra và tuyến mạng của runner |
| Đạt | Synthetic đạt, người dùng thật lỗi | Chỉ một nhóm thiết bị/tenant bị ảnh hưởng | Độ bao phủ fixture, trình duyệt, realm và đường truy cập |

Bảng chỉ định hướng điều tra; nó không đủ để kết luận nguyên nhân nếu thiếu bằng chứng. Giữ log kỹ thuật, user/admin events và số đo ứng dụng trong cùng khoảng thời gian để đối chiếu.

## 12. Ví dụ chính sách kiểm tra nhiều lớp

Mẫu sau là chính sách tự định nghĩa, không phải cấu hình Keycloak hay cấu hình sẵn của một nền tảng điều phối:

```yaml
identity_monitoring:
  instance_probes:
    startup:
      purpose: allow-supported-startup-to-complete
    liveness:
      purpose: detect-instance-failure-recoverable-by-restart
    readiness:
      purpose: control-traffic-admission
  journeys:
    - id: customer-fresh-login
      entry_point: public-application-url
      initial_state: clean-browser-context
      protocol: oidc-code-with-pkce
      fixture_reference: customer-synthetic-user
      required_end_conditions:
        - callback-accepted
        - identity-validated
        - read-only-resource-access-succeeds
        - unrelated-admin-access-denied
    - id: workforce-external-idp-mfa
      entry_point: public-workforce-application-url
      initial_state: explicitly-defined-session-state
      required_end_conditions:
        - external-idp-path-completes
        - required-mfa-policy-enforced
        - expected-workforce-identity-received
  evidence:
    keep: [step-timings, redacted-error, deployment-reference]
    exclude: [password, otp, token, cookie, authorization-code]
  unknown_results:
    classify_separately: true
    alert_on_missing-scheduled-results: true
```

Chính sách thật cần bổ sung tần suất, timeout, ngưỡng cảnh báo, chủ sở hữu và quy trình quản lý fixture. Mọi ca phải có cách xác nhận tiền điều kiện, tránh chạy dưới một phiên ngẫu nhiên rồi kết luận đường xác thực mới đã đạt.

## 13. Kiểm chứng hệ thống giám sát bằng diễn tập

Một hệ thống giám sát cũng cần được kiểm tra. Trong môi trường phù hợp, thử các lỗi có kiểm soát như:

- Node chưa sẵn sàng hoặc tiến trình ngừng đáp ứng.
- Lỗi DNS hoặc TLS trên đường kiểm tra thử nghiệm.
- Client có redirect URI hoặc mapper sai.
- IdP/LDAP thử nghiệm mất kết nối.
- Theme thử nghiệm không hoàn tất được một bước.
- API thử nghiệm từ chối audience hoặc khóa không đúng.
- Runner dừng gửi kết quả.

Với mỗi lỗi, xác nhận lớp nào phát hiện, thời gian phát hiện, cảnh báo đến đâu, dữ liệu chẩn đoán có đủ và có bị tự động khởi động lại sai thành phần không.

Sau nâng cấp, di trú hostname, thay flow/MFA, đổi IdP hoặc luân chuyển khóa, chạy lại các hành trình chịu tác động. Một health check đạt sau thay đổi là tín hiệu cần thiết trong nhiều thiết kế, nhưng quyết định mở dịch vụ phải có thêm bằng chứng ở đúng lớp trải nghiệm.

## 14. Tiêu chí của một thiết kế kiểm tra đầy đủ

Một thiết kế phù hợp cần đáp ứng:

- Startup, liveness và readiness có vai trò cùng hành động rõ ràng.
- Nội dung health thực tế đã được xác minh với phiên bản và cấu hình đang chạy.
- Có kiểm tra đường công khai và từng instance theo mục đích riêng.
- Các hành trình quan trọng đi đến ứng dụng hoặc tài nguyên được bảo vệ.
- Đăng nhập mới, SSO, MFA, federation và SAML được bao phủ theo phạm vi sử dụng.
- Tài khoản, bí mật, artifact và tác động của synthetic được kiểm soát.
- Kết quả không xác định và dữ liệu mất được theo dõi riêng.
- Cảnh báo hỗ trợ định vị lỗi và không biến mọi lỗi đăng nhập thành lệnh restart.
- Dữ liệu tổng hợp được đối chiếu với trải nghiệm thật của người dùng.

Health check cho biết một phần hệ thống đang ở trạng thái nào. Kiểm tra đăng nhập hoàn chỉnh cho biết một hành trình danh tính có thực hiện được hay không. Khi hai nguồn được thiết kế và diễn giải đúng, đội vận hành có thể phản ứng ở cấp instance mà vẫn nhìn thấy những lỗi chỉ xuất hiện ở điểm giao giữa Keycloak, người dùng và ứng dụng.