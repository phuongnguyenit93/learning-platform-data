# Remember Me và tác động đến thời gian phiên

Remember Me trong Keycloak cho phép thiết kế trải nghiệm duy trì đăng nhập qua các lần mở trình duyệt, kết hợp cookie và chính sách thời hạn SSO phù hợp. Nó không phải cơ chế lưu mật khẩu để ứng dụng đọc lại, không tự cấp offline access và không làm access token trở thành token vô thời hạn.

Khi bật tính năng này, cần hiểu cả hai lớp: **trình duyệt còn giữ trạng thái gì** và **Keycloak còn chấp nhận phiên đó không**. Một cookie tồn tại lâu không thể thay thế một user session đã hết hạn hoặc bị kết thúc ở máy chủ.

Bài học thuộc chương **Token và phiên**, tập trung vào Remember Me, timeout SSO và trải nghiệm đăng nhập trở lại. Nội dung áp dụng cho nền tảng danh tính tập trung và nhiều loại ứng dụng, không phụ thuộc ngôn ngữ hay framework bảo mật.

## 1. Remember Me thay đổi điều gì?

Trong luồng đăng nhập có hỗ trợ tính năng, người dùng có thể chọn ghi nhớ đăng nhập. Keycloak có thể dùng cookie bền hơn qua lần đóng/mở trình duyệt và áp dụng chính sách phiên dành cho Remember Me nếu được cấu hình.

So sánh khái niệm:

| Ngữ cảnh | Điều thường được mong đợi | Điều vẫn phải kiểm tra |
|---|---|---|
| Không chọn Remember Me | Dùng chính sách phiên thông thường, cookie theo hành vi cấu hình | Phiên phía máy chủ, cookie và cách trình duyệt khôi phục phiên |
| Có chọn Remember Me | Có thể duy trì ngữ cảnh SSO qua lần mở lại trình duyệt trong giới hạn cho phép | Cookie còn hợp lệ, user session chưa hết hạn, chính sách vẫn được đáp ứng |
| User session đã bị kết thúc | Không tiếp tục dùng phiên SSO đó | Ứng dụng hoặc IdP khác có thể còn trạng thái riêng |

Không nên hứa rằng chỉ đóng trình duyệt sẽ luôn đăng xuất hoàn toàn khi không chọn Remember Me. Trình duyệt có thể có cơ chế khôi phục phiên, còn ứng dụng có cookie riêng. Đóng cửa sổ không phải một giao thức logout đáng tin cậy.

## 2. Hai điều kiện cùng phải hợp lệ

Để phiên được tái sử dụng theo thiết kế, cần có cả:

```text
Trình duyệt gửi trạng thái/cookie phù hợp
                     +
Keycloak còn chấp nhận user session và các điều kiện liên quan
```

Nếu cookie bị xóa, Keycloak có thể không nhận diện lại cùng ngữ cảnh qua trình duyệt. Nếu user session đã hết hạn hoặc bị kết thúc, giữ cookie cũ không làm phiên sống lại.

```mermaid
flowchart TD
    O[Mở lại ứng dụng] --> R[Ứng dụng yêu cầu xác thực theo thiết kế]
    R --> C{Có trạng thái trình duyệt phù hợp?}
    C -->|Không| I[Đi vào luồng xác thực cần thiết]
    C -->|Có| S{Phiên Keycloak còn hợp lệ?}
    S -->|Không| I
    S -->|Có| P{Đáp ứng yêu cầu client và chính sách?}
    P -->|Không| I
    P -->|Có| A[Tiếp tục SSO theo giao thức]
```

Đây là mô hình khái niệm. Client còn có phiên riêng và có thể quyết định khi nào cần liên hệ lại Keycloak.

## 3. SSO Idle và SSO Max có vai trò khác nhau

### 3.1. SSO Session Idle

Idle là giới hạn không hoạt động theo cách Keycloak ghi nhận hoạt động phiên. Nếu phiên không được cập nhật trong khoảng cho phép, nó không còn được tiếp tục theo chính sách.

Không đồng nhất hoạt động ở giao diện với hoạt động IAM. Người dùng có thể đọc tài liệu trên ứng dụng trong thời gian dài mà ứng dụng không gọi Keycloak theo cách cập nhật phiên.

### 3.2. SSO Session Max

Max là giới hạn tổng thời gian của user session theo chính sách. Ngay cả khi có hoạt động đều đặn, phiên không nên được hiểu là có thể tiếp tục vượt mọi giới hạn tối đa.

### 3.3. Hai thiết lập dành cho Remember Me

Realm có thể cung cấp:

- SSO Session Idle Remember Me.
- SSO Session Max Remember Me.

Chúng cho phép đặt chính sách riêng cho những phiên được thiết lập theo lựa chọn Remember Me. Cần xem mô tả của phiên bản đang dùng về giá trị không đặt hoặc bằng 0; không mặc định 0 có nghĩa là vô hạn. Một cấu hình có thể dùng giá trị chung khi không có giá trị ghi đè riêng.

Cookie bền và timeout dài là hai thành phần liên quan, không phải cùng một con số duy nhất. Hành vi tiếp tục phiên phải được kiểm chứng ở cả trình duyệt và máy chủ.

## 4. Ví dụ chính sách thời hạn

Giả sử tổ chức chọn các giá trị minh họa:

```text
Phiên thông thường:
  SSO idle: 30 phút
  SSO max: 8 giờ

Phiên Remember Me:
  SSO idle: 7 ngày
  SSO max: 30 ngày
```

Các con số chỉ là ví dụ để hiểu cơ chế, không phải khuyến nghị áp dụng cho mọi hệ thống.

### 4.1. Không có hoạt động trong hơn giới hạn idle

Người dùng chọn Remember Me, sau đó không có hoạt động được ghi nhận trong khoảng vượt idle. Cookie có thể vẫn còn trên thiết bị, nhưng phiên không vì thế tiếp tục được chấp nhận ngoài giới hạn máy chủ.

### 4.2. Có hoạt động đều đặn

Nếu hoạt động hợp lệ liên tục cập nhật phiên, idle có thể chưa hết. Tuy nhiên, max vẫn giới hạn tổng vòng đời theo chính sách.

Không diễn giải `idle 7 ngày` thành chắc chắn đăng xuất đúng ngày thứ bảy kể từ lúc đăng nhập. Mốc idle gắn với hoạt động được ghi nhận, còn max gắn với vòng đời tối đa của phiên.

### 4.3. Không hứa chính xác từng giây từ một sơ đồ

Thời điểm quan sát còn phụ thuộc cơ chế kiểm tra, cache, luồng và phiên bản. Dùng các ngưỡng cùng tiêu chí kiểm thử phù hợp thay vì suy ra một cam kết thời gian chi tiết từ một bảng cấu hình.

## 5. Cấu hình trong Keycloak

### 5.1. Bật khả năng trên giao diện đăng nhập

Trong cấu hình realm, bật Remember Me nếu chính sách cho phép. Luồng và theme cần hiển thị và xử lý lựa chọn tương ứng.

Không mặc định mọi phương thức đăng nhập, theme tùy biến hoặc luồng qua IdP ngoài sẽ cung cấp trải nghiệm giống form đăng nhập cục bộ. Kiểm tra cách lựa chọn được đưa vào kết quả phiên thực tế.

### 5.2. Đặt timeout theo mục đích

Xác định thời hạn thông thường và thời hạn Remember Me, đồng thời đối chiếu client session timeout và phiên riêng của ứng dụng.

Ví dụ một phần representation realm theo cấu trúc được phiên bản hỗ trợ:

```json
{
  "rememberMe": true,
  "ssoSessionIdleTimeout": 1800,
  "ssoSessionMaxLifespan": 28800,
  "ssoSessionIdleTimeoutRememberMe": 604800,
  "ssoSessionMaxLifespanRememberMe": 2592000
}
```

Các giá trị thời gian trong ví dụ dùng giây. Đây là đoạn minh họa các field liên quan, không phải toàn bộ cấu hình realm để ghi đè lên hệ thống.

Công cụ tự động hóa phải hiểu hành vi cập nhật của API/công cụ và đọc lại cấu hình sau thay đổi. Không suy ra một payload rút gọn luôn có ngữ nghĩa patch theo từng field.

### 5.3. Rà tác động tới phiên hiện có

Đổi policy hoặc tắt checkbox không phải một thao tác logout mọi người dùng. Tác động tới phiên đang tồn tại cần được xác nhận theo phiên bản và thiết kế vận hành.

Nếu yêu cầu là chấm dứt các phiên hiện tại, phải có tác vụ xử lý phiên riêng với phạm vi đã xác định, không chỉ thay một thiết lập giao diện.

## 6. Remember Me không tăng trực tiếp mọi thời hạn token

### 6.1. Access token

Access token có thời hạn được phát theo chính sách token và các giới hạn liên quan. Remember Me không nên được coi là công tắc biến access token ngắn hạn thành credential tồn tại hàng tuần.

Một phiên SSO dài có thể cho phép client tiếp tục nhận token mới khi đáp ứng điều kiện, trong khi từng access token vẫn có vòng đời riêng.

```text
Phiên SSO có thể kéo dài theo chính sách
├── access token lần 1
├── access token lần 2
└── access token lần 3
```

Không phải một access token duy nhất tự được kéo dài thời gian bằng cách người dùng chọn Remember Me.

### 6.2. Refresh token

Khả năng refresh phụ thuộc luồng, phiên, client, thời hạn và chính sách refresh. Remember Me có thể liên quan tới vòng đời phiên nền bên dưới, nhưng không loại bỏ các ràng buộc refresh token.

Client vẫn phải cập nhật token theo cơ chế rotation/reuse nếu được cấu hình, bảo vệ token và xử lý khi không thể refresh.

### 6.3. Offline access

Remember Me không tự cấp `offline_access` hoặc tạo offline token. Truy cập ngoại tuyến là khả năng riêng với chính sách, thời hạn và thu hồi riêng.

Nếu hệ thống có cả hai, phải kiểm tra cả phiên trực tuyến Remember Me và phiên ngoại tuyến, thay vì suy rằng kết thúc một bên đã chấm dứt mọi truy cập nền.

## 7. Remember Me không tự điều khiển phiên riêng của ứng dụng

Một backend có thể tạo cookie phiên chỉ tồn tại trong ngữ cảnh trình duyệt, dù người dùng đã chọn Remember Me tại Keycloak. Khi mở lại ứng dụng:

1. Cookie ứng dụng không còn hoặc không hợp lệ.
2. Ứng dụng khởi tạo authorization request mới.
3. Keycloak có thể tái sử dụng phiên Remember Me còn hợp lệ.
4. Ứng dụng thiết lập lại phiên theo giao thức.

Người dùng có thể thấy được vào lại nhanh mà không nhập mật khẩu, nhưng đó không có nghĩa cookie ứng dụng cũ sống suốt thời gian đó.

Ngược lại, một ứng dụng tự giữ cookie lâu có thể trông như vẫn đăng nhập dù Keycloak đã hết phiên. Cần kiểm tra khi ứng dụng liên hệ IAM và cách nó xử lý kết quả.

| Trạng thái | Có phải Remember Me ở Keycloak tự quyết định không? |
|---|---|
| Cookie ứng dụng bền hay ngắn hạn | Không |
| App session idle/max | Không |
| Token được lưu ở frontend hay backend | Không |
| Phiên SSO theo lựa chọn và policy Remember Me | Có liên quan trực tiếp |
| Quyền trên một tài nguyên | Không |

## 8. Phiên được khôi phục không đồng nghĩa xác thực vừa diễn ra

Một user session còn hợp lệ có thể giúp đăng nhập vào client mà không yêu cầu nhập lại thông tin. Điều đó không tự chứng minh người đang thao tác vừa xác thực trong vài phút gần đây.

Đối với hành động nhạy cảm như đổi phương thức xác thực, xuất dữ liệu hoặc phê duyệt giao dịch, hệ thống có thể cần:

- Yêu cầu xác thực gần đây theo chính sách.
- Mức xác thực phù hợp hoặc step-up được cấu hình.
- Kiểm tra kết quả OIDC tương ứng tại client.

Các cơ chế như yêu cầu thời điểm xác thực qua `max_age` hoặc yêu cầu mức xác thực cần được triển khai và kiểm chứng với Keycloak/IdP thật. Chỉ nhìn thấy màn hình consent hoặc mở lại ứng dụng không thay thế bước xác thực mới.

Nếu có IdP ngoài, còn phải xem upstream xử lý yêu cầu xác thực thế nào. Không tự cam kết người dùng chắc chắn nhập lại mật khẩu ở mọi nguồn chỉ từ một tham số phía client.

Remember Me có thể cải thiện sự thuận tiện cho truy cập thông thường trong khi thao tác nhạy cảm vẫn được bảo vệ bằng điều kiện riêng.

## 9. Thiết bị dùng chung và người dùng có thể chọn gì?

Một lựa chọn duy trì phiên lâu phù hợp hơn khi người dùng hiểu mình đang dùng thiết bị nào. Với máy công cộng hoặc thiết bị dùng chung, phiên bền có thể cho người sử dụng tiếp theo hưởng lợi từ trạng thái còn tồn tại nếu không có biện pháp bảo vệ phù hợp.

Giao diện có thể diễn đạt rõ:

```text
Duy trì đăng nhập trên trình duyệt này theo chính sách của tổ chức.
Chỉ sử dụng trên thiết bị bạn kiểm soát.
```

Nội dung cần khớp hành vi thật. Không gọi Remember Me là `Lưu mật khẩu` nếu hệ thống không làm việc đó. Không hứa `Đăng nhập mãi mãi` khi có idle/max.

Tổ chức cần quyết định có cung cấp lựa chọn này cho từng ngữ cảnh không, giá trị mặc định ra sao và hành động logout nào được cung cấp. Theme tùy biến phải giữ ngữ nghĩa đúng, không tự đánh dấu lựa chọn ngoài chủ đích chính sách.

## 10. Logout vẫn là một hành động riêng

Chọn Remember Me không được hiểu là bỏ qua logout chủ động. Khi người dùng đăng xuất, sản phẩm cần xác định đang:

- Xóa phiên cục bộ của ứng dụng.
- Kết thúc ngữ cảnh SSO liên quan.
- Đăng xuất mọi session của tài khoản trong phạm vi yêu cầu.
- Thu hồi các khả năng truy cập khác nếu chính sách cần.

Nếu chỉ xóa cookie ứng dụng, phiên Remember Me ở Keycloak có thể vẫn hỗ trợ đăng nhập lại nhanh. Đây không nhất thiết là lỗi của cookie bền; có thể sản phẩm chỉ thực hiện logout cục bộ nhưng mô tả chưa đúng.

Kết thúc SSO cũng không viết lại JWT đã cấp. API xác minh token cục bộ cần cơ chế thời hạn/thu hồi phù hợp để đáp ứng yêu cầu chấm dứt truy cập.

Khi thiết bị bị mất hoặc tài khoản có dấu hiệu bị sử dụng trái phép, cần xử lý các session liên quan theo quy trình. Tắt Remember Me cho các lần đăng nhập sau không tự thay tác vụ đó.

## 11. Nhiều thiết bị và IdP ngoài

### 11.1. Lựa chọn ở một ngữ cảnh không đại diện mọi thiết bị

Một tài khoản có thể có nhiều user session. Việc người dùng chọn Remember Me trên laptop không nên được suy thành mọi điện thoại và trình duyệt đều có cùng trạng thái.

Khi rà soát, xem từng session, thời điểm và ngữ cảnh. Nhãn thiết bị hoặc địa chỉ IP chỉ là dấu hiệu hỗ trợ, không phải định danh phần cứng chắc chắn.

### 11.2. IdP có cookie riêng

Trong identity brokering, Keycloak và IdP ngoài có thể cùng giữ phiên. Ngay cả khi một lớp không còn nhớ người dùng, lớp còn lại có thể làm quá trình xác thực tiếp theo diễn ra nhanh theo chính sách.

Cần phân biệt:

```text
Phiên ứng dụng
Phiên Keycloak
Phiên của IdP ngoài
```

Remember Me của Keycloak không tự đổi chính sách cookie của IdP hoặc bảo đảm logout upstream. Kiểm thử toàn chuỗi trước khi viết hướng dẫn cho người dùng.

### 11.3. Native app và browser hệ thống

Ứng dụng native có thể dùng trình duyệt hệ thống để đăng nhập, nên trạng thái trình duyệt ảnh hưởng trải nghiệm xác thực tiếp theo. Token lưu trong ứng dụng native lại có vòng đời riêng.

Không suy từ việc ứng dụng mobile vẫn refresh được token rằng cookie Remember Me trong trình duyệt chắc chắn còn, hoặc ngược lại.

## 12. Rủi ro và quyết định vận hành

Chính sách dài hơn làm tăng thời gian thuận tiện, đồng thời tăng thời gian một ngữ cảnh trình duyệt được tái sử dụng nếu thiết bị không được bảo vệ.

Cần đánh giá theo ứng dụng:

| Yếu tố | Ý nghĩa đối với policy |
|---|---|
| Dữ liệu và thao tác nhạy cảm | Có thể cần xác thực gần đây/step-up cho từng hành động |
| Thiết bị dùng chung | Cần trải nghiệm và lựa chọn phù hợp, tránh duy trì phiên ngoài ý muốn |
| Khả năng người dùng quản lý session | Hỗ trợ xem/kết thúc phiên theo chức năng được cung cấp |
| Kiểm soát thiết bị và trình duyệt | Ảnh hưởng mức tin cậy của phiên bền |
| Offline access hoặc tác vụ nền | Cần quản trị riêng, không nhập chung với Remember Me |
| Tích hợp IdP | Cần xem chính sách phiên cả upstream |

Không có một số ngày phù hợp cho mọi realm. Quyết định phải gắn với mục tiêu sản phẩm, mức bảo vệ và khả năng thu hồi thực tế.

## 13. Quan sát và chẩn đoán

Khi người dùng báo `đã chọn ghi nhớ nhưng vẫn phải đăng nhập`, kiểm tra:

1. Lựa chọn có thực sự được luồng/theme áp dụng không?
2. Cookie có bị trình duyệt xóa hoặc giới hạn không?
3. Có thay hồ sơ trình duyệt, cửa sổ riêng tư hoặc thiết bị không?
4. User session có hết idle/max hoặc bị kết thúc không?
5. Client có yêu cầu xác thực mới/mức xác thực khác không?
6. Ứng dụng có đang nói về phiên cục bộ thay vì SSO không?
7. IdP ngoài có chính sách hoặc yêu cầu tương tác riêng không?

Khi người dùng báo `đã tắt ghi nhớ nhưng mở lại vẫn vào được`, kiểm tra cookie/phiên của ứng dụng, khả năng khôi phục trình duyệt, SSO hiện có và phiên IdP. Không kết luận ngay rằng Keycloak đã lưu mật khẩu.

Log nên ghi metadata đủ cho đối chiếu, không ghi cookie, token hoặc thông tin credential. Thời điểm và loại session cần được hiểu đúng theo representation của phiên bản.

## 14. Ma trận kiểm thử chính sách

| Tình huống | Điều cần xác nhận |
|---|---|
| Đăng nhập không chọn Remember Me | Dùng chính sách thông thường theo cấu hình |
| Đăng nhập có chọn Remember Me | Trạng thái phiên và cookie khớp lựa chọn/policy |
| Đóng/mở trình duyệt | Hành vi thực tế, có xét chức năng khôi phục của trình duyệt |
| Vượt idle mà không có hoạt động được ghi nhận | Không tiếp tục phiên ngoài chính sách |
| Hoạt động định kỳ trước idle | Chỉ cập nhật theo các tương tác Keycloak thực sự ghi nhận |
| Đạt SSO max | Không coi hoạt động là cách kéo dài vô hạn |
| Client session hết trước SSO | Phân biệt refresh trạng thái cũ với authorization mới dùng SSO |
| Cookie ứng dụng hết nhưng SSO còn | Có thể thiết lập lại phiên ứng dụng theo luồng đúng |
| Yêu cầu xác thực gần đây | Không coi phiên Remember Me cũ là lần xác thực vừa diễn ra |
| Logout cục bộ và logout SSO | Mỗi thao tác có phạm vi rõ ràng |
| Tài khoản có nhiều thiết bị | Không nhầm một session với toàn bộ tài khoản |
| Có offline access/IdP ngoài | Kiểm tra từng lớp riêng |

Các thử nghiệm timeout nên dùng realm thử nghiệm với khoảng ngắn, ghi lại hoạt động thật sự xảy ra. Không dùng việc chỉ chờ một màn hình đứng yên để suy ra toàn bộ cơ chế cập nhật phiên.

## 15. Bài thực hành

Trong môi trường thử nghiệm:

1. Bật Remember Me và đặt idle/max thông thường khác với idle/max Remember Me.
2. Đăng nhập hai ngữ cảnh trình duyệt, một có chọn và một không chọn.
3. Quan sát trạng thái phiên bằng công cụ được hỗ trợ, không sao chép cookie thật vào tài liệu.
4. Đóng/mở trình duyệt và thử lại, có ghi rõ tùy chọn khôi phục phiên của trình duyệt.
5. Để một phiên không có hoạt động IAM và một phiên có tương tác hợp lệ định kỳ.
6. Thử sau giới hạn idle và sau max của môi trường thực hành.
7. Logout cục bộ ứng dụng rồi mở lại; sau đó thử logout SSO theo cấu hình.
8. Quan sát access token đã phát trước logout để phân biệt vòng đời token với phiên.

Kết quả cần đạt là giải thích được sự thuận tiện đến từ cookie nào, giới hạn do máy chủ nào áp dụng và khi nào cần xác thực lại. Remember Me có giá trị khi người dùng hiểu lựa chọn của mình và hệ thống vẫn giữ các giới hạn phiên, quyền và thu hồi đúng với chính sách đã thiết kế.